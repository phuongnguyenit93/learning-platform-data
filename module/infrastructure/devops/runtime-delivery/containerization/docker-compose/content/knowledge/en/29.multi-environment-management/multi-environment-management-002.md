# Kết hợp tệp override, biến đầu vào và profile đúng vai trò

Trong chương **Quản lý nhiều môi trường** thuộc module **DEVOPS_DOCKER_COMPOSE**, cùng một ứng dụng nhiều container có thể cần chạy trên máy lập trình viên, trong CI và ở staging. Các service lõi như web, database/cache, network, volume và healthcheck khá giống nhau, nhưng cổng host, image, biến môi trường, công cụ chẩn đoán và vòng đời dữ liệu lại khác. Sao chép toàn bộ một file Compose thành ba bản lớn độc lập dễ gây lệch cấu hình, khó nhận biết một bản có thêm cổng quản trị hoặc dùng nhầm volume của môi trường khác.

Docker Compose hỗ trợ một cách phân tách rõ ràng:

- **Tệp cơ sở và tệp override (`-f`)** mô tả *những thuộc tính của mô hình ứng dụng thay đổi theo môi trường*: cổng host, image, mount, tài nguyên, command, service mở rộng.
- **Biến đầu vào (`--env-file`, `.env`, shell environment)** cung cấp *giá trị* để Compose nội suy cấu hình như `${WEB_PORT}`, `${WEB_IMAGE}` và `${APP_ENV}`.
- **Profile (`profiles`, `--profile`, `COMPOSE_PROFILES`)** quyết định *những service tùy chọn nào được chọn*: debug toolbox, smoke test, admin UI, mock server.
- **Project name (`-p`)** quyết định *phạm vi tài nguyên Compose* trên Docker Engine, giúp hai môi trường chạy song song mà không cùng container/network/named volume theo mặc định.

Bốn yếu tố này **không thay thế nhau**. Bài học sẽ hướng dẫn xây dựng một stack Nginx + Redis với công cụ debug và smoke test một lần, chạy bằng các tổ hợp cấu hình **dev, CI và staging giả lập**. Bạn sẽ học cách kiểm tra `docker compose config` trước khi `up`, xác minh environment/port/container thật, tránh lộ secrets và dọn đúng project mà không xóa nhầm dữ liệu.

> **Phạm vi môi trường:** “Staging” trong lab chỉ là **mô phỏng một môi trường khác trên cùng Docker Engine**. Lab dùng bind mount HTML và image tag thuận tiện, chưa phải mẫu triển khai production an toàn. Hệ thống thật cần image được phát hành và pin digest, TLS, secrets, kiểm soát quyền, backup, giám sát và kế hoạch cập nhật/rollback.

## 1. Chọn đúng cơ chế cho từng câu hỏi

| Điều cần giải quyết | Cơ chế đúng vai trò | Ví dụ |
|---|---|---|
| Dev cần mở HTTP trên localhost nhưng CI không nên publish cổng | **Override** | `overlays/dev.yaml` có `ports`; `overlays/ci.yaml` không có. |
| Hai developer dùng host port khác nhau | **Biến nội suy** | `WEB_PORT=8094` hoặc `WEB_PORT=8104`. |
| Chỉ khi chẩn đoán mới cần Redis client | **Profile** | `profiles: ["debug"]` của inspector. |
| CI chỉ chạy smoke test khi được yêu cầu | **Profile + run** | `--profile test run --rm smoke`. |
| Dev và staging không được dùng chung dữ liệu Redis | **Project name** | `-p demo-dev` khác `-p demo-stage`. |
| Chờ Redis sẵn sàng trước khi chạy công cụ | **Healthcheck + depends_on** | `condition: service_healthy`. |
| Truyền mật khẩu runtime | **Secret manager/Compose secrets phù hợp** | Không dùng profile hoặc tên project để bảo vệ secret. |
| Phân quyền truy cập giữa các service | **Network + auth + least privilege** | Redis chỉ ở backend network, không publish host port. |

```mermaid
flowchart TD
    BASE["compose.yaml: topology chung"] --> MERGE["Merge mô hình"]
    OV["overlays/dev.yaml / ci.yaml / stage.yaml"] --> MERGE
    ENV["Shell hoặc --env-file: giá trị nội suy"] --> INTERP["Nội suy từng file trước merge"]
    INTERP --> MERGE
    MERGE --> SELECT["Lọc service theo profile"]
    PROF["--profile debug / test"] --> SELECT
    SELECT --> SCOPE["-p: project cụ thể"]
    SCOPE --> RUN["Docker Engine: container, network, volume"]
    RUN --> VERIFY["config, ps, port, exec, logs"]
```

**Quy tắc nhớ nhanh:** override trả lời “cấu hình khác gì?”, biến đầu vào trả lời “giá trị nào?”, profile trả lời “cần chạy service nào?”, `-p` trả lời “tập tài nguyên này thuộc môi trường nào?”.

## 2. Ghép file -f: cấu hình không phải phép thay toàn bộ

Ví dụ:

```bash
docker compose -f compose.yaml -f overlays/dev.yaml config
```

Compose dùng `compose.yaml` làm cơ sở, sau đó áp dụng các phần bổ sung/ghi đè từ `overlays/dev.yaml` theo **quy tắc merge của Compose**.

- **Scalar** như một giá trị `image` hoặc `command` có thể được thay bằng giá trị tương ứng ở file sau.
- **Mapping** như `environment` được merge theo key: key trùng được thay; key không trùng thường được giữ.
- **Danh sách** như `ports`, `volumes` và một số trường đặc biệt có quy tắc merge/unique riêng. Không mặc định rằng file sau sẽ xóa sạch mọi phần tử từ file trước.
- **Service** có cùng tên được ghép thành một định nghĩa hiệu lực. Nếu tên service khác, đó thường là service bổ sung.

Một sai lầm dễ gặp:

```yaml
# compose.yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - "8080:80"
```

```yaml
# overlays/ci.yaml
services:
  web:
    environment:
      APP_ENV: ci
```

File CI **không xóa mapping 8080:80** của base chỉ bằng cách không nhắc tới `ports`. CI có thể vẫn publish cổng host, gây va chạm giữa các job và mở bề mặt truy cập không cần thiết.

**Mẫu giảm rủi ro:** đặt network, volume, healthcheck và các thành phần core trong base; **không publish port ở base nếu một số môi trường không cần**. Chỉ thêm mapping host trong override dev/stage có chủ đích.

### 2.1. Thứ tự -f có ảnh hưởng

Đảo lệnh thành:

```bash
docker compose -f overlays/dev.yaml -f compose.yaml config
```

không tương đương với lệnh ban đầu: file sau có thể ghi đè nhiều giá trị khác, và **cơ sở giải quyết đường dẫn tương đối** có thể thay đổi. Quy trình phát triển/CI nên chuẩn hóa một thứ tự **base trước, override sau** trong mọi lệnh `config`, `up`, `exec`, `logs` và `down`.

### 2.2. Cơ sở của đường dẫn tương đối

Với **nhiều file -f**, đường dẫn nguồn như `./site`, `./config/app.env` hoặc `./secrets/file` trong mô hình ghép thường được tính từ **thư mục của Compose file đầu tiên** (trừ khi có cách đặt project directory khác). Một file `overlays/dev.yaml` chứa:

```yaml
services:
  web:
    volumes:
      - "./site:/usr/share/nginx/html:ro"
```

không có nghĩa source là `multi-env-lab/overlays/site`. Nếu file đầu là `multi-env-lab/compose.yaml`, source tương đối là `multi-env-lab/site`. Không tự thêm `../site` chỉ vì override nằm trong thư mục con.

**Ngoại lệ phải phân biệt:** `build.dockerfile` tương đối với `build.context`; đường dẫn đối số CLI `--env-file` tương đối với **working directory** khi gọi lệnh; `include` có quy tắc project directory riêng, không đơn giản là một `-f` bổ sung.

## 3. Nội suy biến xảy ra trước merge, không đọc ngược container environment

Trong Compose, biến trong từng file được nội suy **trước khi các file được merge**. Vì thế `${WEB_PORT}` trong override cần nguồn biến của **Compose CLI**, không thể chờ service được tạo rồi đọc environment từ container.

Đây là ý tưởng **sai** nếu muốn cấu hình port host:

```yaml
# Trong compose.yaml — minh họa lỗi suy luận
services:
  web:
    image: nginx:stable-alpine
    environment:
      WEB_PORT: "8094"
```

```yaml
# Trong overlays/dev.yaml
services:
  web:
    ports:
      - "127.0.0.1:${WEB_PORT}:80"
```

`environment.WEB_PORT` ở đây là biến **sẽ được cấp cho tiến trình bên trong container**, không phải nguồn nội suy giá trị `${WEB_PORT}` của Compose YAML. Giá trị host port phải được truyền qua shell, `.env` hoặc `--env-file` của CLI.

### 3.1. Ba nguồn môi trường thường bị trộn

| Nguồn | Mục đích | Điều cần nhớ |
|---|---|---|
| **Shell** chứa `export WEB_PORT=...` | Compose CLI dùng để nội suy khi nó chạy. | Có thể ưu tiên hơn giá trị cùng tên trong file CLI. |
| **`.env` hoặc `docker compose --env-file ./env/dev.interp.env`** | Nguồn biến đầu vào cho Compose CLI. | Không tự cấp mọi biến cho container nếu service không tham chiếu. |
| **`env_file: ./env/toolbox.container.env` dưới service** | Nạp environment **vào container của service đó**. | Không phải nguồn nội suy toàn cục và không tự bật profile. |
| **`environment:` dưới service** | Đặt/ghi đè biến runtime của container. | Key trùng có thể ghi đè giá trị từ `env_file` của service. |
| **`secrets:`** | Cấp dữ liệu nhạy cảm qua cơ chế runtime phù hợp. | Không coi file nội suy thường là secret store. |

Trong bài, mọi lệnh dùng `--env-file` tường minh, tránh phụ thuộc vào cách Compose tự tìm `.env` trong những thư mục làm việc khác nhau.

### 3.2. Giá trị mặc định, giá trị bắt buộc và escape dấu $

```yaml
services:
  web:
    image: ${WEB_IMAGE:-nginx:stable-alpine}
    environment:
      APP_ENV: ${APP_ENV:-local}
    ports:
      - "127.0.0.1:${WEB_PORT:?WEB_PORT_is_required}:80"
```

- `${VAR:-default}` dùng mặc định nếu biến không được đặt hoặc rỗng.
- `${VAR:?message}` yêu cầu giá trị không rỗng; nếu thiếu sẽ báo lỗi sớm.
- `$$` trì hoãn dấu `$` cho tiến trình **bên trong container**.

Ví dụ:

```yaml
services:
  smoke:
    image: alpine:3.20
    environment:
      WEB_URL: http://web:80
    command: ["sh", "-c", "wget -q -O /dev/null $${WEB_URL}"]
```

Khi Compose xử lý `$${WEB_URL}`, shell trong container mới nhận `${WEB_URL}` để nội suy biến runtime. Nếu viết một dấu `$` trong YAML, Compose có thể cố nội suy `WEB_URL` bằng môi trường **host** và tạo lệnh sai.

### 3.3. Ưu tiên shell so với file đầu vào

Nếu shell đang có:

```bash
export WEB_PORT=9000
```

nhưng `env/dev.interp.env` ghi `WEB_PORT=8094`, biểu thức `${WEB_PORT}` khi chạy Compose có thể dùng **9000** theo quy tắc ưu tiên nguồn nội suy. Chỉ định `--env-file` **không bảo đảm ghi đè một biến shell ưu tiên cao hơn**.

Để tìm nguyên nhân, xem cấu hình hiệu lực bằng `docker compose config`; trên bản CLI hỗ trợ, `config --environment` có thể hiển thị nguồn biến được dùng để nội suy. **Không in output đó vào log công khai** khi chứa password, token hoặc thông tin nhạy cảm.

### 3.4. COMPOSE_PROFILES là biến của CLI

`COMPOSE_PROFILES=debug,test` đặt trong môi trường shell hoặc file đầu vào CLI có thể bật hai profile. Đặt cùng key đó ở **`environment` của một container** không bật profile; lúc container nhận biến, Compose đã chọn xong service.

Đừng dùng `APP_ENV=production` như một phép thay thế cho `--profile`. Một nhãn môi trường chỉ là một biến string; nó không tự cô lập data, secrets hoặc network.

## 4. Profiles chọn service, project name chọn phạm vi

Một project có service mặc định và service tùy chọn:

```yaml
services:
  web:
    image: nginx:stable-alpine

  inspector:
    image: redis:7-alpine
    profiles: ["debug"]
    command: ["sh", "-c", "sleep 3600"]

  smoke:
    image: alpine:3.20
    profiles: ["test"]
    command: ["sh", "-c", "echo SMOKE"]
```

| Tình huống | Service mặc định `web` | `inspector` | `smoke` |
|---|---|---|---|
| Không bật profile | Được chọn | Không chọn | Không chọn |
| `--profile debug` | Được chọn | Được chọn | Không chọn |
| `--profile test` | Được chọn | Không chọn | Được chọn |
| Bật cả `debug` và `test` | Được chọn | Được chọn | Được chọn |

Có thể bật nhiều profile:

```bash
docker compose --profile debug --profile test up -d
```

Hoặc trên Bash:

```bash
export COMPOSE_PROFILES=debug,test
docker compose up -d
unset COMPOSE_PROFILES
```

Nếu một service gắn `profiles: ["debug","test"]`, chỉ cần **một trong hai** profile active để được chọn. Điều đó là quan hệ **OR**, không phải yêu cầu đồng thời cả hai.

**Gọi đích danh một service thuộc profile** bằng `docker compose run --rm inspector ...` có thể khiến Compose chạy service đó dù chưa bật toàn nhóm debug. Gọi riêng một service **không tự bật mọi service khác cùng profile**.

### 4.1. Profile không phải cơ chế bảo mật

- Service debug đã start và mở host port sẽ vẫn có thể lộ port dù chỉ được bật trong 10 phút.
- Bỏ `COMPOSE_PROFILES` hoặc cờ `--profile` ở lần gọi tiếp theo **không đảm bảo xóa container đang chạy từ lần trước**.
- Nếu container debug được nối vào network có database, nó có thể kết nối database theo quyền network, bất kể profile.
- Không mount Docker socket, secrets hoặc bật `privileged` cho debug tool nếu không có nhu cầu và kiểm soát nghiêm ngặt.

### 4.2. Project name mới tách tài nguyên

Hai lệnh:

```bash
docker compose -p demo-dev up -d
docker compose -p demo-stage up -d
```

tạo hai Compose project khác nhau trên cùng Docker Engine. Với network/volume được quản lý theo project và không có `name:` cố định ở tài nguyên, tên container, network và named volume thường được namespace theo project.

Nhưng `-p` **không cô lập host ports hoặc CPU/RAM/disk**; hai project cùng publish `127.0.0.1:8094` vẫn xung đột. Cũng cần kiểm tra `container_name`, `external: true` và `name:` do người viết cấu hình đặt cố định, vì chúng có thể tạo tài nguyên dùng chung ngoài ý muốn.

## 5. Thiết kế lab: dev, CI và staging giả lập từ một base

Cấu trúc đầy đủ:

```text
multi-env-lab/
├── compose.yaml
├── overlays/
│   ├── dev.yaml
│   ├── ci.yaml
│   └── stage.yaml
├── env/
│   ├── dev.interp.env
│   ├── ci.interp.env
│   ├── stage.interp.env
│   └── toolbox.container.env
└── site/
    └── index.html
```

Ba chế độ:

1. **Dev:** Nginx publish HTTP trên loopback host, có thể gọi inspector debug một lần.
2. **CI:** không publish HTTP port; smoke test chạy **trong Docker network**, trả exit code cho pipeline.
3. **Staging giả lập:** dùng port loopback khác và project khác để quan sát độc lập dữ liệu Redis.

`compose.yaml` giữ service/network/volume/healthcheck dùng chung. Override chỉ chứa khác biệt cần thiết. File `*.interp.env` chỉ có thông số **không nhạy cảm** cho Compose CLI; file `toolbox.container.env` dành riêng cho environment của inspector.

### 5.1. Trang HTML

Nội dung `site/index.html`:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Compose multi environment</title>
</head>
<body>
  <h1>MULTI_ENV_OK</h1>
  <p>Mot source, nhieu cau hinh Compose.</p>
</body>
</html>
```

Trang HTML dùng bind mount read-only trong lab để đơn giản. Ở production, nên đóng gói static asset vào image có version thay vì phụ thuộc một thư mục source trên Docker host.

### 5.2. Các file đầu vào nội suy

`env/dev.interp.env`:

```dotenv
APP_ENV=development
WEB_PORT=8094
WEB_IMAGE=nginx:stable-alpine
```

`env/ci.interp.env`:

```dotenv
APP_ENV=ci
WEB_IMAGE=nginx:stable-alpine
```

`env/stage.interp.env`:

```dotenv
APP_ENV=staging
WEB_PORT=8095
WEB_IMAGE=nginx:stable-alpine
```

File CI không khai báo `WEB_PORT` vì override CI không yêu cầu host port. Các file này chỉ chứa nhãn môi trường, image và port cho lab; không đặt database password, SSH private key, API token hoặc credential registry vào đây.

`env/toolbox.container.env`:

```dotenv
TOOLBOX_LABEL=from-service-env-file
APP_ENV=from-service-env-file
```

Ta cố ý có hai nguồn `APP_ENV` cho inspector để nhìn thấy **`environment` của service ghi đè `env_file` khi trùng key**, chứ không phải do Compose tùy ý chọn một file.

## 6. compose.yaml — topology chung

Đặt file sau **ngay thư mục gốc `multi-env-lab`**:

```yaml
name: multi-env-lab

services:
  web:
    image: ${WEB_IMAGE:-nginx:stable-alpine}
    environment:
      APP_ENV: ${APP_ENV:-local}
    volumes:
      - type: bind
        source: ./site
        target: /usr/share/nginx/html
        read_only: true
        bind:
          create_host_path: false
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1:80/ || exit 1"]
      interval: 5s
      timeout: 3s
      retries: 10
    networks:
      - frontend_net

  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - redis_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "PING"]
      interval: 5s
      timeout: 3s
      retries: 10
    networks:
      - backend_net

  inspector:
    image: redis:7-alpine
    profiles: ["debug"]
    command: ["sh", "-c", "while true; do sleep 3600; done"]
    env_file:
      - ./env/toolbox.container.env
    environment:
      APP_ENV: ${APP_ENV:-local}
    depends_on:
      cache:
        condition: service_healthy
    networks:
      - backend_net

  smoke:
    image: alpine:3.20
    profiles: ["test"]
    environment:
      WEB_URL: http://web:80
      TARGET_ENV: ${APP_ENV:-local}
    depends_on:
      web:
        condition: service_healthy
    command:
      - /bin/sh
      - -ec
      - |
        wget -q -O /dev/null "$${WEB_URL}"
        echo "SMOKE_PASS target_env=$${TARGET_ENV}"
    networks:
      - frontend_net

volumes:
  redis_data:

networks:
  frontend_net:
  backend_net:
    internal: true
```

Giải thích:

| Thành phần | Vai trò trong bài |
|---|---|
| `web` | Service mặc định, Nginx đọc HTML từ bind mount; **không có `ports` ở base**. |
| `cache` | Redis dùng AOF và named volume; có healthcheck, không publish port 6379. |
| `inspector` | Client `redis-cli` tùy chọn qua profile `debug`, chỉ nối backend network. |
| `smoke` | One-shot test Alpine tùy chọn qua profile `test`, gọi `web:80`. |
| `APP_ENV: ${APP_ENV:-local}` | Giá trị được Compose CLI nội suy và cấp cho web/inspector. |
| `env_file: ./env/toolbox.container.env` | Chỉ cấp biến runtime của inspector; không điều khiển host port hoặc profile. |
| `frontend_net` | Cho web và smoke giao tiếp theo tên service. |
| `backend_net.internal: true` | Hạn chế khả năng đi ra mạng ngoài của nhóm backend theo backend Docker; **không thay auth**. |
| `redis_data:/data` | Dữ liệu Redis bền vững qua recreate/down thông thường, được scope theo project. |

**Không có database password trong lab:** Redis không publish port và được dùng trong một môi trường thực hành cô lập. Trong hệ thống thật, cần cơ chế xác thực, phân quyền, TLS/network phù hợp, secrets và backup. Không xem `internal: true` là bảo vệ tuyệt đối.

**Lưu ý về Nginx:** Nó không tự đọc `APP_ENV` để đổi HTML. Việc xem `printenv APP_ENV` chứng minh Compose cấp biến đúng, không chứng minh một ứng dụng sẽ tự hiểu hoặc vận hành theo tên môi trường.

## 7. Các override nhỏ, có một nhiệm vụ rõ ràng

### 7.1. overlays/dev.yaml

```yaml
services:
  web:
    ports:
      - "127.0.0.1:${WEB_PORT:?WEB_PORT_is_required}:80"
    environment:
      RELEASE_CHANNEL: dev

  inspector:
    environment:
      TOOLBOX_MODE: interactive
```

Override dev chỉ thêm:

- Host port trên **loopback** của Docker host.
- Biến `RELEASE_CHANNEL=dev` cho web.
- Biến `TOOLBOX_MODE=interactive` cho inspector (chỉ có tác dụng khi inspector được chạy).

Nó **không** tự bật profile debug. `inspector` vẫn nằm sau `profiles: ["debug"]` từ base.

### 7.2. overlays/ci.yaml

```yaml
services:
  web:
    environment:
      RELEASE_CHANNEL: ci

  smoke:
    environment:
      SMOKE_KIND: integration
```

Không có `ports` ở đây, nên web không publish cổng host. Smoke gọi HTTP bằng `http://web:80` trong `frontend_net`; CI không cần truy cập web từ bên ngoài Docker host chỉ để chạy test.

### 7.3. overlays/stage.yaml

```yaml
services:
  web:
    ports:
      - "127.0.0.1:${WEB_PORT:?WEB_PORT_is_required}:80"
    environment:
      RELEASE_CHANNEL: stage
```

File này phục vụ staging **giả lập** trên cùng Engine, cổng host `8095` và project khác. Nó **không phải** cấu hình production hoàn chỉnh: vẫn dùng bind source host và Nginx tag có thể thay đổi.

### 7.4. Bảng dự đoán đầu ra

| Yếu tố | Dev | CI | Stage giả lập |
|---|---|---|---|
| File override | `overlays/dev.yaml` | `overlays/ci.yaml` | `overlays/stage.yaml` |
| File input CLI | `env/dev.interp.env` | `env/ci.interp.env` | `env/stage.interp.env` |
| Project name | `demo-dev` | `demo-ci` hoặc ID job duy nhất | `demo-stage` |
| `APP_ENV` trong web | `development` | `ci` | `staging` |
| `RELEASE_CHANNEL` | `dev` | `ci` | `stage` |
| Web host port | `127.0.0.1:8094` | **Không publish** | `127.0.0.1:8095` |
| Service core | `web`, `cache` | `web`, `cache` | `web`, `cache` |
| Tool tùy chọn | `debug` khi cần | `test` cho smoke one-shot | Theo nhu cầu, không bật mặc định |
| Named volume Redis | Của project `demo-dev` | Của project CI | Của project `demo-stage` |

Cột môi trường chỉ là kết quả kỳ vọng **khi shell không có biến cùng tên ưu tiên cao hơn**. Chứng cứ cuối cùng là `docker compose config` và runtime container.

## 8. Dev workflow: ghép file, nội suy, chạy và kiểm tra

Các lệnh từ đây giả định terminal ở **`multi-env-lab`**. Nếu shell còn `APP_ENV`, `WEB_PORT`, `WEB_IMAGE` hoặc `COMPOSE_PROFILES` từ bài khác, cần xóa/điều chỉnh chủ đích; một biến shell có thể làm kết quả khác file `--env-file`.

### 8.1. Xem cấu hình hiệu lực trước khi start

```bash
docker compose --env-file ./env/dev.interp.env \
  -p demo-dev -f compose.yaml -f overlays/dev.yaml \
  config --quiet

docker compose --env-file ./env/dev.interp.env \
  -p demo-dev -f compose.yaml -f overlays/dev.yaml \
  config
```

Những điểm cần nhìn:

1. `web.ports` có mapping host IP `127.0.0.1` và port 8094.
2. `web.environment.APP_ENV` là `development`, `RELEASE_CHANNEL` là `dev`.
3. `web.volumes` có source tương ứng `multi-env-lab/site`, **không** phải `overlays/site`.
4. `cache` không có `ports` và có healthcheck/volume.
5. `inspector` có profile debug, `smoke` có profile test.
6. `inspector.env_file` được giải quyết theo base Compose root.

`config --quiet` chỉ kiểm tra cấu hình có thể phân tích/nội suy; nó **không** chứng minh image đã pull, source mount có quyền, container đã healthy hoặc browser đã truy cập được. Trong dự án thật, `config` có thể làm lộ biến môi trường đã nội suy nên không tùy tiện đăng output lên CI logs.

### 8.2. Start dev và xem cổng

```bash
docker compose --env-file ./env/dev.interp.env \
  -p demo-dev -f compose.yaml -f overlays/dev.yaml \
  up -d

docker compose --env-file ./env/dev.interp.env \
  -p demo-dev -f compose.yaml -f overlays/dev.yaml \
  ps --all

docker compose --env-file ./env/dev.interp.env \
  -p demo-dev -f compose.yaml -f overlays/dev.yaml \
  port web 80
```

Trên project mới, chỉ `web` và `cache` được start. `docker compose port web 80` cần cho thấy mapping trên loopback host. Nếu Engine ở xa qua Docker context, `127.0.0.1` trong mapping là **Docker host**, không mặc định laptop của người gọi CLI.

Kiểm tra web từ Docker host:

```bash
curl http://127.0.0.1:8094/
```

Response chứa:

```text
MULTI_ENV_OK
```

Xác nhận environment đã cấp cho container:

```bash
docker compose --env-file ./env/dev.interp.env \
  -p demo-dev -f compose.yaml -f overlays/dev.yaml \
  exec web printenv APP_ENV

docker compose --env-file ./env/dev.interp.env \
  -p demo-dev -f compose.yaml -f overlays/dev.yaml \
  exec web printenv RELEASE_CHANNEL
```

Kết quả kỳ vọng lần lượt: `development` và `dev`. Chúng là biến không nhạy cảm; **không dùng `printenv` để in mọi secrets của container**.

### 8.3. Debug tool chỉ cần chạy một lần

Chạy lệnh từ một container inspector tạm:

```bash
docker compose --env-file ./env/dev.interp.env \
  -p demo-dev -f compose.yaml -f overlays/dev.yaml \
  --profile debug run --rm inspector redis-cli -h cache PING
```

Kết quả kỳ vọng: `PONG`. Redis không cần publish cổng 6379 trên host vì inspector cùng `backend_net`.

Kiểm tra sự khác nhau giữa `env_file` và `environment`:

```bash
docker compose --env-file ./env/dev.interp.env \
  -p demo-dev -f compose.yaml -f overlays/dev.yaml \
  --profile debug run --rm inspector printenv TOOLBOX_LABEL

docker compose --env-file ./env/dev.interp.env \
  -p demo-dev -f compose.yaml -f overlays/dev.yaml \
  --profile debug run --rm inspector printenv APP_ENV
```

Kết quả mong đợi:

- `TOOLBOX_LABEL` là `from-service-env-file`: lấy từ file `env/toolbox.container.env` của inspector.
- `APP_ENV` là `development`: `environment` trong base dùng giá trị nội suy CLI và ghi đè key trùng từ service `env_file`.

`run --rm` không giữ container debug chạy sau khi command hoàn tất. Nếu bạn chọn `--profile debug up -d`, tool có thể tiếp tục chạy; **bỏ profile ở lệnh sau không tự kết thúc container đang tồn tại**.

## 9. CI workflow: test trong network, không mở host port

Dùng override và file biến riêng:

```bash
docker compose --env-file ./env/ci.interp.env \
  -p demo-ci -f compose.yaml -f overlays/ci.yaml \
  config --quiet

docker compose --env-file ./env/ci.interp.env \
  -p demo-ci -f compose.yaml -f overlays/ci.yaml \
  up -d

docker compose --env-file ./env/ci.interp.env \
  -p demo-ci -f compose.yaml -f overlays/ci.yaml \
  ps --all
```

`demo-ci` có network/volume/container của riêng nó; không tự dùng Redis data của `demo-dev`. Không có host port của web được publish bởi mô hình CI này.

### 9.1. Chạy smoke test one-shot

```bash
docker compose --env-file ./env/ci.interp.env \
  -p demo-ci -f compose.yaml -f overlays/ci.yaml \
  --profile test run --rm smoke
```

Smoke chạy `wget` từ container trong `frontend_net` tới `web:80`. Nếu web sẵn sàng và trang HTTP trả thành công, command in:

```text
SMOKE_PASS target_env=ci
```

và thoát mã 0. Nếu `wget` thất bại, shell `-e` làm test exit khác 0. **CI phải kiểm tra exit code**, không chỉ nhìn `up -d` chạy xong hay container đã ở trạng thái `running`.

Container smoke dùng `--rm` sẽ được xóa sau một lần thực thi, trong khi `web` và `cache` vẫn chạy. Một hệ thống thật nên có integration tests sâu hơn về API, database, migration, authorization và timeout hữu hạn; kiểm tra trang Nginx chỉ là phép thử ngắn minh họa nguyên lý.

### 9.2. Vì sao không dùng localhost trong smoke?

`localhost` từ container smoke là **chính container smoke**. Nó không phải Nginx, không phải Docker host. Dùng `http://web:80` là đúng vì hai container cùng `frontend_net` và Docker DNS nhận diện service `web`. Host port 8094 chỉ dành cho truy cập từ Docker host ở chế độ dev, không phục vụ service-to-service.

### 9.3. Không đồng nhất target một service với bật cả profile

Lệnh `docker compose run --rm smoke` có thể chạy service thuộc profile test khi **service được nhắm trực tiếp**, dù chưa bật profile cho toàn project. Nhưng để pipeline dễ đọc và nhất quán, dùng `--profile test run --rm smoke`.

Đừng dùng `--profile test up -d` làm phương pháp đánh giá pass/fail của một test job: service one-shot có thể kết thúc và exit 0, trong khi exit code của lệnh `up -d` không phải là assertion nghiệp vụ bạn muốn thu từ job.

## 10. Staging giả lập: project khác, port khác, data khác

Khởi chạy:

```bash
docker compose --env-file ./env/stage.interp.env \
  -p demo-stage -f compose.yaml -f overlays/stage.yaml \
  config --quiet

docker compose --env-file ./env/stage.interp.env \
  -p demo-stage -f compose.yaml -f overlays/stage.yaml \
  up -d

docker compose --env-file ./env/stage.interp.env \
  -p demo-stage -f compose.yaml -f overlays/stage.yaml \
  ps --all
```

Kiểm tra trên Docker host:

```bash
curl http://127.0.0.1:8095/
```

Xem environment của web stage:

```bash
docker compose --env-file ./env/stage.interp.env \
  -p demo-stage -f compose.yaml -f overlays/stage.yaml \
  exec web printenv APP_ENV

docker compose --env-file ./env/stage.interp.env \
  -p demo-stage -f compose.yaml -f overlays/stage.yaml \
  exec web printenv RELEASE_CHANNEL
```

Giá trị mong đợi là `staging` và `stage` nếu không có biến shell ghi đè. Hai web có thể chạy song song ở `127.0.0.1:8094` và `127.0.0.1:8095` trên cùng Engine khi các cổng trống.

### 10.1. Kiểm chứng tách volume bằng dữ liệu vô hại

Ghi một key vào Redis dev:

```bash
docker compose --env-file ./env/dev.interp.env \
  -p demo-dev -f compose.yaml -f overlays/dev.yaml \
  exec cache redis-cli SET lesson:env dev-only
```

Đọc từ Redis stage:

```bash
docker compose --env-file ./env/stage.interp.env \
  -p demo-stage -f compose.yaml -f overlays/stage.yaml \
  exec cache redis-cli GET lesson:env
```

Trong hai project mới và độc lập, stage trả `(nil)` vì key chỉ tồn tại ở volume của dev. Nếu stage đã được sử dụng trước và chứa key cũ, hãy xem project và volume thực tế, không tự xóa dữ liệu để “ép” kết quả.

**Project name không thay đổi tên service trong giao tiếp nội bộ:** cả dev và stage vẫn có service DNS `cache` và `web` bên trong network của từng project, nhưng các network đó khác nhau.

## 11. Kiểm chứng config và runtime theo cùng bộ tham số

Một nguyên nhân rất phổ biến của lỗi “dev chạy đúng, CI sai” là **xem cấu hình theo bộ cờ A nhưng chạy/up/down bằng bộ cờ B**.

Tập tham số cần giữ nhất quán:

```text
--env-file <file biến nội suy>
-p <project name>
-f <file base> -f <override đúng môi trường>
--profile <tên>  # chỉ khi cần service tùy chọn
<operation>       # config, up, run, logs, ps, exec, down ...
```

### 11.1. Audit cấu hình

```bash
docker compose --env-file ./env/dev.interp.env \
  -p demo-dev -f compose.yaml -f overlays/dev.yaml \
  config --quiet

docker compose --env-file ./env/dev.interp.env \
  -p demo-dev -f compose.yaml -f overlays/dev.yaml \
  config

docker compose --env-file ./env/dev.interp.env \
  -p demo-dev -f compose.yaml -f overlays/dev.yaml \
  config --profiles
```

- `config --quiet` giúp kiểm tra YAML/merge/nội suy có hợp lệ.
- `config` cho thấy image, host port, environment, volume source và service model sau merge. **Chỉ in đầy đủ nếu không có secret**.
- `config --profiles` hiển thị **tên profile đã được định nghĩa**, không phải sự thật rằng các container profile đang chạy.

### 11.2. Audit container/cổng thật

```bash
docker compose --env-file ./env/dev.interp.env \
  -p demo-dev -f compose.yaml -f overlays/dev.yaml \
  ps --all

docker compose --env-file ./env/dev.interp.env \
  -p demo-dev -f compose.yaml -f overlays/dev.yaml \
  port web 80
```

`ps --all` phản ánh runtime state, giúp phát hiện inspector từ lần trước vẫn còn. `port web 80` phản ánh mapping host hiện hành. Nếu Docker Engine ở xa, cần biết `docker context show` và host đang publish cổng — kết nối tới laptop localhost không phải lúc nào cũng đúng.

### 11.3. Thay YAML/env phải recreate khi cần

Nếu thay `WEB_PORT` từ 8094 sang 8104 hoặc sửa environment của service, `docker compose restart web` **không đảm bảo cập nhật port hoặc environment trong container đã tạo**. Dùng `docker compose up -d` với cùng file/biến/project để Compose áp thay đổi, recreate khi cần, rồi xác minh bằng `port`, `ps` và `exec printenv`.

Nếu muốn xem sự khác nhau mà không tự thử trên hệ thống dữ liệu thật, dùng hai project lab riêng như `demo-dev` và `demo-stage`.

## 12. Mẫu pipeline CI với project duy nhất và teardown

Trong CI, cố gắng tạo một wrapper giữ nguyên bộ tham số. Ví dụ **Bash script minh họa** dưới đây giả định CI cung cấp `CI_JOB_ID` đã được chuẩn hóa thành chữ thường, số và dấu gạch ngang:

```bash
#!/usr/bin/env bash
set -euo pipefail

: "${CI_JOB_ID:?CI_JOB_ID_is_required}"
PROJECT="ci-${CI_JOB_ID}"

compose() {
  docker compose \
    --env-file ./env/ci.interp.env \
    -p "$PROJECT" \
    -f compose.yaml -f overlays/ci.yaml \
    "$@"
}

cleanup() {
  result=$?
  compose --profile test ps --all || true
  compose --profile test logs --no-color --tail=100 web cache smoke || true
  compose --profile test down || true
  exit "$result"
}
trap cleanup EXIT

compose config --quiet
compose up -d
compose --profile test run --rm smoke

echo "Integration smoke passed for project: $PROJECT"
```

Điểm quan trọng:

1. `compose()` cố định file nội suy, file Compose và project, tránh việc `down` dọn một project khác với `up`.
2. `PROJECT` riêng theo CI job giảm xung đột container/network/volume. Job ID phải được chuẩn hóa theo quy tắc Compose project name, không dùng dữ liệu tùy ý chưa kiểm tra.
3. `smoke` chạy có exit code rõ ràng; khi test fail, `set -e` ngăn script tiếp tục như thể pass.
4. `trap cleanup EXIT` giúp thu thập trạng thái/log và teardown ngay cả khi một bước thất bại; biến `result=$?` giữ kết quả job. Nếu runner bị kill cưỡng bức, trap có thể không chạy — cần cleanup vòng đời runner/hạ tầng bổ sung.
5. `down` mặc định **giữ named volume Redis**. CI test thuần túy có thể chủ động xóa volume của **đúng job** sau khi chắc chắn không cần giữ dữ liệu, nhưng không dùng `down --volumes` bừa bãi trên môi trường chia sẻ.

Nếu nhiều CI jobs dùng chung Docker Engine, chúng vẫn có thể tranh CPU/RAM/disk và các tài nguyên external dù có project name riêng. CI override không publish cổng host web để giảm va chạm, nhưng đó không thay resource limits, isolation/security policy của runner.

## 13. Secrets, image, network và storage: những khác biệt không chỉ là APP_ENV

### 13.1. Secrets không phải file biến chung

`--env-file` dành cho nội suy Compose CLI và có thể hiện giá trị trong `docker compose config` hoặc metadata. `env_file` dưới service cấp environment cho container, nhưng **cũng không tự mã hóa mật khẩu** và có thể lộ trong introspection/log nếu không kiểm soát.

Đối với môi trường thật:

- Dùng CI secret store hoặc secret manager phù hợp, phân quyền môi trường.
- Chỉ cấp secret cho service cần, không đưa password vào `Dockerfile`, image layer, Git hoặc output `config` công khai.
- Không dùng password production trong dev/CI chỉ vì source Compose giống nhau.
- Nếu dùng file-backed `secrets:`, bảo vệ file gốc trên host, đường dẫn và quyền đọc; Compose local không tự biến mọi file thành kho mã hóa.
- Khi secret đã bị lộ trong Git/log, cần thu hồi/rotate và xử lý sự cố, không chỉ thêm `.gitignore`.

### 13.2. Image và build chính xác theo môi trường

Lab dùng `nginx:stable-alpine` để dễ thực hành. Đối với staging/production thật:

- Build image ứng dụng trong pipeline tin cậy, chạy tests rồi publish theo commit/digest.
- Chọn artifact đã kiểm thử để triển khai; tránh tag `latest` hoặc tag mutable như bảo đảm duy nhất.
- Phân biệt `docker compose build`, `pull`, `up --no-build` và `push`. Nếu service có cả `build`/`image`, xác minh chính sách pull/build của phiên bản Compose CLI.
- Khi rollout, giữ compatibility schema/job payload giữa version cũ/mới.

**Một biến `WEB_IMAGE` khác nhau không tự chứng minh hai môi trường đang chạy đúng artifact**; cần đọc image ID/digest, config, log và kiểm thử đúng image.

### 13.3. Network và publish ports

`cache` chỉ nằm trên `backend_net`, không publish host port 6379. Inspector cùng backend có thể gọi `cache:6379`. Web và smoke cùng `frontend_net` nên smoke gọi `web:80`.

`backend_net.internal: true` là một lớp cách ly mạng, **không phải firewall thay thế xác thực** và không cấm các container cùng mạng gọi nhau. Debug/Admin UI nên không publish port mặc định, không mount Docker socket hoặc bật `privileged` chỉ để chẩn đoán dễ hơn.

Nếu staging thật có reverse proxy/TLS, thiết kế ingress rõ ràng, không mở trực tiếp công cụ debug hoặc database ra LAN/Internet vì file override vô tình thêm `ports`.

### 13.4. Dữ liệu bền vững và dự đoán vòng đời

`redis_data` của dev và stage là hai volume theo project mặc định. Thay file override hoặc biến môi trường **không tự chuyển dữ liệu** từ môi trường này sang môi trường kia.

`docker compose down` mặc định dừng/xóa container/network nhưng **không xóa named volumes**. `down --volumes` có thể xóa dữ liệu, nên không dùng để “reset env” khi source/config đang sai.

Nếu một ứng dụng thật dùng database PostgreSQL, thay biến khởi tạo hoặc password file không mặc nhiên migrate cluster/schema đã tồn tại; cần migration và rotation riêng.

## 14. Khi override trở nên quá phức tạp

Override hữu ích khi các môi trường chia sẻ một topology ổn định. Nhưng nếu file production phải xóa hàng loạt bind mount, host port hoặc tool debug đã được base thêm, có thể đã chọn sai điểm chung.

Một số dấu hiệu:

- Base mang nhiều cấu hình chỉ phù hợp dev, khiến production phải sửa/xóa phức tạp.
- Nhiều file `-f` ghép theo thứ tự khó giải thích hoặc xung đột `ports`/`volumes`.
- Core service phụ thuộc tool nằm sau profile tùy chọn; khi profile tắt mô hình không hợp lệ.
- Biến nội suy làm thay đổi quá nhiều nhánh logic, khó kiểm tra trước khi khởi chạy.
- CI cần build/test artifact, còn production cần rolling deployment/HA/multi-node mà Compose local không hỗ trợ như một orchestrator hoàn chỉnh.

Hướng xử lý:

1. Đưa vào base **chỉ những trường thực sự chung** và an toàn khi chạy mặc định.
2. Dùng override nhỏ, có tên theo mục tiêu (dev, CI, stage) và review kết quả `config`.
3. Dùng profile cho **công cụ/job tùy chọn**, không biến toàn bộ dev/prod thành một mê cung profile.
4. Nếu cần tái sử dụng mô hình con qua `include`/`extends`, kiểm tra quy tắc đường dẫn và hỗ trợ CLI; **`include` không đơn giản giống thêm một `-f`**.
5. Nếu hai stack có lifecycle/scope dữ liệu khác hẳn, tách thành project hoặc pipeline triển khai phù hợp; không ép chung một file bằng mọi giá.

## 15. Bảng xử lý sự cố

| Triệu chứng | Nguyên nhân có thể | Cách xác minh/sửa |
|---|---|---|
| Dev mở nhầm port 9000 thay vì 8094 | Biến shell `WEB_PORT` ghi đè env file. | Kiểm tra nguồn CLI và output `config`/`port`. |
| CI báo thiếu `WEB_PORT` | Đã vô tình nạp `overlays/dev.yaml` hoặc `stage.yaml` thay `ci.yaml`. | Xem đủ thứ tự `-f`, lệnh đang chạy và `config`. |
| CI bất ngờ publish HTTP | Base chứa `ports` hoặc override phụ thêm mapping. | Audit mô hình sau merge, không chỉ đọc file CI riêng. |
| `./site` bị hiểu nhầm từ thư mục `overlays` | Sai cơ sở đường dẫn của nhiều `-f`. | Xem file đầu tiên và đường dẫn host trong `config`. |
| `--env-file` không tìm thấy | Chạy CLI từ working directory khác. | Dùng đúng project root hoặc đối số đường dẫn CLI phù hợp. |
| Inspector có `APP_ENV` không như service env_file | `environment.APP_ENV` ghi đè key của `env_file`. | Kiểm tra hai nguồn, `exec printenv APP_ENV`. |
| Inspector tự chạy khi `up -d` | Có `COMPOSE_PROFILES=debug` hoặc được start từ lần trước. | Xem shell/`.env`, `ps --all` và lệnh đã chạy. |
| Bỏ profile mà inspector vẫn sống | Profile không phải lệnh xóa container cũ. | Dừng/xóa service có chủ đích hoặc `down` đúng project. |
| Smoke gọi localhost không gặp web | `localhost` bên trong smoke không phải Docker host/web. | Dùng `web:80` trên network. |
| Smoke chạy nhưng không thấy `SMOKE_PASS` | Web chưa healthy, network/URL sai hoặc test command lỗi. | `logs smoke web`, healthcheck và exit code. |
| Dev và stage chung Redis key | Dùng chung `-p` hoặc volume có `name`/`external` cố định. | Kiểm tra project/volume thực tế; tránh xóa dữ liệu ngay. |
| Dev và stage xung đột cổng | `-p` không namespace host ports. | Dùng cổng khác hoặc chỉ test trong Docker network. |
| Đổi env mà container giữ giá trị cũ | Chưa recreate; `restart` không cập nhật HostConfig/env. | `up -d` với đúng bộ cờ, rồi `exec printenv`. |
| Local và CI dùng image khác mong đợi | Shell/CI có `WEB_IMAGE` khác hoặc tag mutable. | `config`, image ID/digest, pin release artifact. |
| Password bị in trong log | Dùng biến nội suy chứa secret hoặc dump `config` công khai. | Secret store, rotate credential nếu lộ, hạn chế log. |
| Cleanup không đúng project | Quên `-p`/`--env-file`/`-f` hoặc sai Docker context. | Wrapper giữ bộ cờ nhất quán, `ps --all` trước dọn. |

### Quy trình gỡ lỗi có thứ tự

1. Kiểm tra `docker context show`, thư mục làm việc và project name.
2. Ghi rõ **file base, override và thứ tự `-f`** được sử dụng.
3. Kiểm tra **nguồn biến** từ shell, `--env-file`, `.env`; phân biệt `env_file` của service.
4. Kiểm tra **profile active** từ CLI/`COMPOSE_PROFILES` và service đã được target.
5. Chạy `config --quiet`, xem `config` nếu an toàn.
6. Chạy `ps --all`, `port`, `logs`, kiểm tra healthcheck và file mount thật.
7. Khi đã xác định lỗi, sửa **một nhóm cấu hình mỗi lần**; chạy `up -d` để áp dụng và kiểm chứng lại.
8. Dọn đúng project, bảo vệ named volume và credentials.

## 16. Bài thực hành và câu hỏi tự kiểm tra

**Bài 1 — Bốn cơ chế.** Phân biệt `-f`, `--env-file`, `--profile` và `-p`. Vì sao `APP_ENV=stage` không tự tạo một staging project độc lập?

**Bài 2 — Base và override.** Vì sao base lab không có `ports` trên web? Nếu base publish 8080 và CI override không nhắc `ports`, cổng đó có tự biến mất không?

**Bài 3 — Nội suy trước merge.** `environment.WEB_PORT` nằm trong service có được dùng làm nguồn nội suy `${WEB_PORT}` để chọn host port không? Nếu không, đặt giá trị ở đâu?

**Bài 4 — Biến CLI và service.** `--env-file ./env/dev.interp.env` khác `env_file: ./env/toolbox.container.env` ở điểm nào? Điều gì xảy ra nếu đặt `COMPOSE_PROFILES=debug` trong service env_file?

**Bài 5 — Môi trường shell.** Shell đang `WEB_PORT=9000` còn dev.interp.env là 8094. Cổng nào có thể được dùng và làm sao xác minh thay vì đoán?

**Bài 6 — Đường dẫn.** Trong `-f compose.yaml -f overlays/dev.yaml`, `./site` trỏ tới đâu? Nếu đảo thứ tự file, những điều gì khác ngoài đường dẫn có thể đổi?

**Bài 7 — Profiles.** Trong lab, service nào chạy mặc định và service nào chỉ chạy khi `debug`/`test` active? Nếu nhắm trực tiếp `inspector`, mọi service khác có cùng profile debug có tự start không?

**Bài 8 — Inspector.** Dùng `run --rm inspector redis-cli -h cache PING`. Vì sao không cần publish Redis port 6379? `run --rm` giải quyết vấn đề vòng đời tool ra sao?

**Bài 9 — Ưu tiên service env_file.** Vì sao inspector nhận `APP_ENV=development` thay vì `from-service-env-file`? `TOOLBOX_LABEL` đến từ nguồn nào?

**Bài 10 — CI smoke.** Vì sao CI không publish cổng web mà smoke vẫn gọi `http://web:80`? Tại sao không dùng `localhost:8094` từ container smoke?

**Bài 11 — Test exit code.** So sánh `--profile test up -d` với `--profile test run --rm smoke`. Cách nào thuận tiện hơn để CI quyết định pass/fail của job hữu hạn?

**Bài 12 — Dev và stage song song.** Chạy `-p demo-dev` và `-p demo-stage`. Những tài nguyên nào được namespace theo project? Host ports và CPU/RAM có tự tách không?

**Bài 13 — Dữ liệu Redis.** Ghi `lesson:env=dev-only` vào dev, đọc từ stage. Kết quả kỳ vọng là gì? Khi nào hai project vẫn có thể dùng chung volume?

**Bài 14 — Restart chưa đủ.** Bạn đổi `WEB_PORT` rồi chỉ chạy `docker compose restart web`. Vì sao port/env container có thể không thay? Cần thao tác và xác minh nào?

**Bài 15 — Secrets.** Một team lưu mật khẩu production trong `env/stage.interp.env`, rồi upload output `docker compose config` làm artifact CI. Hãy nhận diện rủi ro và đề xuất cách cấp credential an toàn hơn.

**Bài 16 — Debug tool.** Tại sao profile debug không phải firewall? Nếu tool có Docker socket mount hoặc cổng remote debugger publish ra host, nguy cơ nào xuất hiện?

**Bài 17 — CI song song.** Hai jobs dùng `-p` khác nhau nhưng trên cùng Engine. Vì sao vẫn cần hạn mức CPU/RAM, cổng host riêng và cleanup đáng tin cậy?

**Bài 18 — Thiết kế production.** Khi dev dùng bind mount và staging/prod cần image bất biến, TLS, secrets, database migration, HA, tại sao chỉ đổi `APP_ENV` và một override nhỏ chưa chắc đủ?

### Dọn lab

Tại đúng thư mục `multi-env-lab`, dùng **đúng project name, file đầu vào và bộ `-f`** cho từng môi trường:

```bash
docker compose --env-file ./env/dev.interp.env \
  -p demo-dev -f compose.yaml -f overlays/dev.yaml \
  --profile debug down

docker compose --env-file ./env/ci.interp.env \
  -p demo-ci -f compose.yaml -f overlays/ci.yaml \
  --profile test down

docker compose --env-file ./env/stage.interp.env \
  -p demo-stage -f compose.yaml -f overlays/stage.yaml \
  down
```

`down` mặc định dừng/xóa các container và network thuộc project nhưng **giữ named volume `redis_data`**. Không dùng `--volumes` chỉ để đổi file override, tắt inspector hoặc reset biến môi trường. Nếu thật sự cần xóa dữ liệu test, xác định đúng project và bảo đảm dữ liệu không còn cần đến trước khi thao tác.

## 17. Ghi nhớ

- **Override thay mô hình; biến CLI cấp giá trị nội suy; profile chọn service; `-p` tách phạm vi project.** Không bắt một cơ chế làm nhiệm vụ của cơ chế khác.
- **Giữ thứ tự `-f` ổn định và hiểu đường dẫn tương đối**: phần lớn source path ghép từ file đầu làm base, biến được nội suy **trên từng file trước merge**.
- **`--env-file` của CLI khác `env_file` của service**; shell có thể ghi đè biến trong file CLI, còn service `environment` có thể ghi đè key trong service `env_file`.
- **Profile không phải firewall hay môi trường độc lập**. Tool debug/test được bật có chủ đích, không publish port nhạy cảm và phải được dừng/xóa khi xong.
- **CI nên chạy test trong Docker network nếu có thể**, dùng project riêng cho job, thu exit code của smoke test và cleanup cả khi lỗi.
- **Kiểm tra cả mô hình sau merge và container thực tế** bằng `docker compose config`, `ps`, `port`, `logs`, healthcheck và phép thử nghiệp vụ.
- **Secrets, image và dữ liệu cần vòng đời riêng**: không nhét credential vào file nội suy không được bảo vệ, không dùng tag mutable để chứng minh release, không xóa named volume để sửa cấu hình.
