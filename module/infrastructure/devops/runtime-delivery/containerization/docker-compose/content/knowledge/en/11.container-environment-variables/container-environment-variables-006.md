# Phân biệt cấu hình lúc build với cấu hình lúc container chạy

## 1. Một ứng dụng, hai thời điểm cấu hình

Trong Docker Compose, **build image** và **chạy container** là hai giai đoạn khác nhau. Cả hai giai đoạn đều có thể dùng những tên biến như `APP_ENV`, `VERSION` hoặc `API_URL`, nhưng thay đổi giá trị ở giai đoạn này **không mặc nhiên** tác động đến giai đoạn kia.

Hãy tưởng tượng bạn phát triển ứng dụng web và muốn thay hai thông số:

- `BUILD_FLAVOR=blue`: quyết định nội dung của một file được **ghi vào image khi build**.
- `APP_ENV=development`: quyết định thông điệp mà ứng dụng đọc **khi container khởi động**.

Nếu chỉ đổi `APP_ENV` trong `compose.yaml` rồi chạy `docker compose up -d`, Compose có thể **tạo lại container** với biến mới mà **không cần build lại image**. Ngược lại, nếu đổi `BUILD_FLAVOR` dùng bởi Dockerfile `RUN`, bạn phải **build image mới** trước; chỉ restart container cũ không làm các file đã ghi bên trong image thay đổi.

Đây là chủ đề của bài **“Phân biệt cấu hình lúc build với cấu hình lúc container chạy”** thuộc chương **Biến môi trường container** trong module **DEVOPS_DOCKER_COMPOSE**. Kỹ năng này giúp tạo stack phát triển, kiểm thử tích hợp và triển khai trên một máy chủ có thể tái tạo, đồng thời tránh lộ secrets, cấu hình sai phụ thuộc hoặc vô tình tác động vào dữ liệu trên volume.

Sau bài học, bạn có thể:

1. Phân biệt `ARG` và `ENV` trong Dockerfile, `build.args` và `environment`/`env_file` trong Compose.
2. Giải thích được **biến nào tồn tại lúc build**, biến nào nằm trong **image metadata**, biến nào được truyền vào **container runtime**.
3. Dự đoán khi thay cấu hình thì cần `docker compose build`, `docker compose up` hay cả hai; hiểu vì sao `restart` không đủ.
4. Kiểm chứng giá trị bằng `docker compose config`, `docker image inspect`, `docker compose exec` và kết quả ứng dụng.
5. Chọn cách cấp biến/secret an toàn hơn cho dev, CI và môi trường triển khai.

> **Phạm vi:** Các ví dụ dùng Docker Compose V2, một Docker Engine và một project lab riêng. Không dùng các lệnh xóa volume hoặc thay image trên stack có dữ liệu thật khi chưa có phương án backup và rollback.

## 2. Bản đồ giai đoạn build và run

```mermaid
flowchart TD
    A["Mã nguồn + Dockerfile"] --> B["docker compose build"]
    C["Compose build.args<br/>và Dockerfile ARG"] --> B
    B --> D["Image: layer + metadata<br/>Dockerfile ENV mặc định"]
    D --> E["docker compose up"]
    F["Compose environment / env_file<br/>và cấu hình runtime"] --> E
    E --> G["Container đang chạy"]
    G --> H["Ứng dụng đọc biến runtime,<br/>truy cập network và volume"]
    I["Build secrets"] -.->|"Chỉ có khi build được cấp quyền"| B
    J["Runtime secrets"] -.->|"Được mount/cấp khi chạy"| G
```

**Một số điểm không được đánh đồng:**

- `build.args` cấu hình **lúc xây image**; nó không tự tạo biến môi trường trong container.
- `environment` và `env_file` của service chủ yếu cấp biến **lúc tạo container**; không tự đưa biến vào các lệnh `RUN` của Dockerfile.
- `ENV` trong Dockerfile có thể ảnh hưởng cả **các bước build tiếp theo** và **môi trường mặc định của container tạo từ image**.
- `docker compose config` hiển thị **mô hình Compose đã được nội suy**, không chứng minh image đã được build hoặc ứng dụng đã dùng giá trị nào.
- Đổi file `.env`/`--env-file` **không tự biến đổi** container đang chạy; cần áp dụng lại cấu hình bằng lệnh phù hợp.

## 3. Bảng so sánh các cơ chế cấu hình

| Cơ chế | Đặt ở đâu? | Tác dụng chính | Có sẵn trong container runtime? |
| --- | --- | --- | --- |
| `ARG NAME=default` | Dockerfile | Khai báo **build argument** dùng bởi Dockerfile trong phạm vi hợp lệ | **Không tự động** |
| `build.args` | `services.<name>.build.args` của Compose | Truyền giá trị cho `ARG` lúc build | **Không tự động** |
| `ENV NAME=value` | Dockerfile | Đặt biến cho các bước build sau và **mặc định** trong image | **Có**, trừ khi bị ghi đè |
| `environment` | `services.<name>.environment` | Cấp hoặc ghi đè biến khi tạo container | **Có** |
| `env_file` | `services.<name>.env_file` | Đọc file để cấp biến vào container | **Có**, theo nội dung file và quy tắc ghi đè |
| `--env-file` | Tùy chọn **CLI Compose** | Cấp dữ liệu để **nội suy cấu hình Compose** | **Không tự động**; phải được đưa vào service |
| `.env` được Compose nạp | File biến cho Compose CLI | Nguồn để nội suy các biểu thức `${VAR}` | **Không tự động** |
| `docker compose run -e` | Khi chạy container one-off | Ghi đè/cấp biến cho lần chạy đó | **Có**, cho container one-off |
| Build secret | `build.secrets` + Dockerfile `RUN --mount=type=secret` | Cấp dữ liệu nhạy cảm trong bước build được chỉ định | **Không**, trừ khi vô tình ghi vào layer/artifact |
| Runtime secret | `services.<name>.secrets` | Cấp secret cho ứng dụng lúc chạy, thường qua file | Có thể đọc từ file được mount; **không mặc nhiên là biến env** |

Từ bảng, ta rút ra quy tắc thực hành: **nếu một giá trị quyết định nội dung image, hãy quản lý nó trong quy trình build; nếu giá trị phụ thuộc môi trường chạy, hãy truyền khi tạo container**. Không đưa mật khẩu/token vào build args hoặc image chỉ để tiện cấu hình.

## 4. `ARG` trong Dockerfile và `build.args` của Compose

### 4.1. `ARG` có ý nghĩa gì?

Dockerfile đơn giản:

```dockerfile
FROM alpine:3.20

ARG BUILD_FLAVOR=local
RUN printf 'flavor=%s\n' "$BUILD_FLAVOR" > /build-info.txt

CMD ["cat", "/build-info.txt"]
```

Ở bước `RUN`, shell dùng giá trị `BUILD_FLAVOR` để tạo file `/build-info.txt`. Giá trị mặc định là `local`; người build có thể ghi đè:

```bash
docker build --build-arg BUILD_FLAVOR=ci -t arg-demo:ci .
```

Khi tạo container từ image ấy, file `/build-info.txt` mang nội dung `flavor=ci`. Nhưng `BUILD_FLAVOR` **không tự tồn tại như một biến runtime** chỉ vì Dockerfile đã khai báo `ARG`.

`ARG` là một **đầu vào cho quy trình build**. Kết quả của nó có thể được ghi vào file hoặc tác động đến layer, nhãn, nội dung artifact và lựa chọn package. Do vậy, nói “ARG không tồn tại ở runtime” **không đồng nghĩa** “giá trị ARG không để lại dấu vết trong image”.

### 4.2. Compose chuyển `build.args` vào Dockerfile

```yaml
services:
  tool:
    build:
      context: .
      args:
        BUILD_FLAVOR: ci
    image: arg-demo:ci
```

Compose truyền `BUILD_FLAVOR=ci` cho Dockerfile khi thực hiện build. Nếu bạn sửa:

```diff
     args:
-      BUILD_FLAVOR: ci
+      BUILD_FLAVOR: release
```

thì **cấu hình nguồn build đã đổi**, nhưng image hiện có không tự biến đổi. Cần thực hiện build lại (ví dụ `docker compose build tool` hoặc `docker compose up -d --build tool` khi phù hợp), sau đó dùng `up` để chạy container từ image mới.

### 4.3. Phạm vi của `ARG` và multi-stage build

Một `ARG` được khai báo **trước `FROM`** có thể dùng để tạo tham chiếu image của `FROM`. Nếu muốn dùng giá trị đó trong lệnh `RUN` của một stage, bạn thường phải khai báo `ARG` lại bên trong stage:

```dockerfile
ARG BASE_TAG=3.20
FROM alpine:$BASE_TAG

ARG BASE_TAG
RUN printf 'base=%s\n' "$BASE_TAG" > /base-tag.txt
```

Ngoài ra, `ARG` có phạm vi theo stage; đừng giả định mọi stage độc lập trong multi-stage build đều tự có mọi biến. Khi một giá trị cần thiết ở nhiều stage, hãy khai báo/tiêu thụ rõ trong các stage tương ứng.

### 4.4. `ARG` không phải nơi cất secrets

Build args có thể để lại dấu vết qua lịch sử image, metadata, build provenance, cache hoặc log build. **Không** truyền database password, token registry, khóa API hay private key thật bằng `ARG` hoặc `--build-arg`. Phần 10 giới thiệu BuildKit secrets phù hợp hơn.

## 5. `ENV` trong Dockerfile: mặc định tồn tại lâu hơn `ARG`

Ví dụ:

```dockerfile
FROM alpine:3.20

ENV APP_ENV=from-image
RUN printf 'build-sees=%s\n' "$APP_ENV" > /build-default.txt

CMD ["sh", "-c", "printf 'runtime=%s\n' \"$APP_ENV\""]
```

Tại bước `RUN`, `APP_ENV` đã tồn tại nên file `/build-default.txt` chứa `build-sees=from-image`. Khi container khởi động mà **không có cấu hình runtime ghi đè**, tiến trình cũng thấy `APP_ENV=from-image`.

Nếu Compose khai báo:

```yaml
services:
  app:
    image: app-with-default-env:local
    environment:
      APP_ENV: production
```

thì ứng dụng trong container nhận `APP_ENV=production`. **Giá trị mặc định ghi trong image không biến mất khỏi image**, nhưng runtime đã ghi đè nó.

### Nếu thực sự muốn chuyển ARG thành ENV?

Bạn phải yêu cầu tường minh:

```dockerfile
FROM alpine:3.20

ARG BUILD_FLAVOR=local
ENV BAKED_BUILD_FLAVOR=$BUILD_FLAVOR
```

Lúc này `BAKED_BUILD_FLAVOR` trở thành metadata môi trường **trong image**, có thể xuất hiện ở container và `docker image inspect`. Mẫu này có thể có ích với **metadata không nhạy cảm** như nhãn build hoặc cấu hình mặc định, nhưng không phù hợp để nhúng secrets.

**So sánh nhanh:**

- `ARG`: chỉ cung cấp giá trị cho giai đoạn build theo phạm vi của nó; không tự lưu trong môi trường image.
- `ENV`: gắn mặc định vào image và tồn tại khi container chạy, trừ khi runtime ghi đè.
- `ARG` được dùng trong `RUN` tạo artifact: **artifact** vẫn có trong image dù biến ARG không được truyền vào runtime.

## 6. `environment` và `env_file`: cấu hình lúc tạo container

### 6.1. `environment` ở service

```yaml
services:
  api:
    image: example/api:1.0  # Chỉ minh họa; không phải image của lab
    environment:
      APP_ENV: development
      LOG_LEVEL: debug
      FEATURE_LABEL: ""
```

`environment` tạo/ghi đè những biến mà tiến trình trong container được nhận. Ở đây `FEATURE_LABEL` được **đặt thành chuỗi rỗng**; nó không giống trường hợp không khai báo biến. Các giá trị như `"false"`, `"3"` hoặc `""` là **chuỗi** trong môi trường container; ứng dụng phải diễn giải chúng đúng kiểu dữ liệu.

### 6.2. `env_file` ở service

File `runtime.env`:

```dotenv
APP_ENV=from-service-file
LOG_LEVEL=info
RUNTIME_LABEL=from-file
```

Compose:

```yaml
services:
  api:
    image: example/api:1.0
    env_file:
      - runtime.env
    environment:
      APP_ENV: from-compose
```

Container nhận `APP_ENV=from-compose` vì **`environment` ghi đè `env_file`**, ngay cả khi giá trị ở `environment` là chuỗi rỗng. `LOG_LEVEL=info` và `RUNTIME_LABEL=from-file` vẫn được đưa vào container từ `runtime.env`.

### 6.3. Thứ tự nguồn trong ví dụ thông thường

Với một tên biến xuất hiện ở nhiều chỗ:

1. Biến được chỉ định tường minh cho container one-off qua `docker compose run -e NAME=value` có thể ghi đè cấu hình runtime của lần chạy đó.
2. `environment` của service ghi đè `env_file` của service.
3. `env_file` của service ghi đè mặc định `ENV` đóng trong image.
4. `ENV` của Dockerfile là giá trị mặc định khi không có nguồn runtime mạnh hơn.

**Lưu ý:** Các giá trị trong `environment` hoặc `env_file` có thể lại được **nội suy từ shell/`.env`/`--env-file`** trước đó. Vì vậy muốn tìm nguồn cuối cùng, cần phân biệt **quy tắc nội suy** và **quy tắc truyền biến vào container**; đừng coi bảng trên là lời giải cho mọi trường hợp biến được kế thừa khi chạy one-off.

### 6.4. Runtime environment không sửa layer đã build

Giả sử Dockerfile đã chạy:

```dockerfile
ARG PUBLIC_LABEL=blue
RUN printf '%s\n' "$PUBLIC_LABEL" > /srv/site/index.html
```

Thêm `environment: {PUBLIC_LABEL: green}` ở Compose **không** tự sửa `/srv/site/index.html` đang nằm trong image. Nếu ứng dụng đọc lại `PUBLIC_LABEL` tại thời điểm xử lý request thì nó **có thể** đổi hành vi runtime; nhưng file được tạo sẵn trong `RUN` là artifact build và vẫn giữ giá trị cũ cho tới khi build lại.

Ngược lại, biến dùng bởi runtime không nhất thiết phải có trong Dockerfile. Bạn có thể cấp các biến như `DATABASE_HOST=database`, `LOG_LEVEL=info` hoặc `HTTP_PORT=8080` chỉ tại môi trường chạy, nếu ứng dụng hỗ trợ.

## 7. Nội suy Compose: `--env-file` khác `env_file`

Giả sử có file `vars.dev.env`:

```dotenv
BUILD_FLAVOR=blue
APP_ENV=development
```

Compose có thể tham chiếu:

```yaml
services:
  web:
    build:
      context: .
      args:
        BUILD_FLAVOR: "${BUILD_FLAVOR:-local}"
    environment:
      APP_ENV: "${APP_ENV:-development}"
```

Lệnh:

```bash
docker compose --env-file vars.dev.env config
```

cho Compose nguồn dữ liệu để thay `${BUILD_FLAVOR:-local}` và `${APP_ENV:-development}`. Việc biến nào **được truyền vào build** và biến nào **được truyền vào runtime** vẫn do **vị trí tham chiếu trong YAML** quyết định:

- `build.args.BUILD_FLAVOR` → Dockerfile `ARG BUILD_FLAVOR` khi build.
- `environment.APP_ENV` → môi trường container khi tạo.
- Nếu chỉ có `APP_ENV` trong `vars.dev.env` mà Compose **không khai báo** nó trong `environment`/`env_file`, container không mặc nhiên nhận biến.

**Nguồn nội suy và thứ tự ưu tiên:** biến của shell chạy lệnh Compose có thể ghi đè giá trị cùng tên từ `--env-file`; biến được đặt rỗng ở shell cũng có thể ghi đè một giá trị trong file. `${VAR:-default}` dùng default nếu biến **unset hoặc rỗng**; `${VAR-default}` chỉ dùng default khi **unset**. Điều này áp dụng như nhau cho biểu thức nằm trong `build.args` và `environment`.

> **Cẩn trọng:** `docker compose config` thường in được giá trị đã nội suy của build args và runtime environment. Chỉ chạy/ghi log toàn bộ output này khi chắc chắn không chứa secrets hoặc dữ liệu nhạy cảm.

## 8. Lab: đối chiếu ba lần chạy trên cùng một service

Lab này dùng một image Python để phục vụ file HTML và in thông tin runtime khi khởi động. Bạn sẽ quan sát sự khác nhau giữa **artifact được ghi khi build** và **biến được đọc khi container chạy**.

### 8.1. Yêu cầu

- Docker Engine hoạt động, Docker Compose V2 đã cài.
- Có thể tải image `python:3.12-alpine` ở lần build đầu.
- Cổng host `127.0.0.1:8096` còn trống; nếu không, chọn cổng khác và sửa nhất quán.
- Tạo thư mục lab riêng, ví dụ `build-vs-run-lab/`. Không chạy các lệnh này trong project dùng dữ liệu thật.

Tất cả lệnh dùng project `build-run-lab` qua `-p` để không tác động stack khác. Bạn sẽ tạo **sáu file** trong thư mục lab: `Dockerfile`, `compose.yaml`, `runtime.env`, `vars.v1.env`, `vars.runtime.env` và `vars.build.env`.

### 8.2. `Dockerfile` — file được tạo lúc build, biến được đọc lúc run

```dockerfile
FROM python:3.12-alpine

# Chỉ dành cho quá trình build
ARG BUILD_FLAVOR=from-dockerfile

WORKDIR /srv/site
RUN printf 'Artifact BUILD_FLAVOR=%s\n' "$BUILD_FLAVOR" > index.html

# Giá trị mặc định ở image; runtime có thể ghi đè
ENV APP_ENV=from-image

EXPOSE 8000
CMD ["sh", "-c", "echo \"Startup APP_ENV=$APP_ENV RUNTIME_LABEL=$RUNTIME_LABEL\"; exec python -m http.server 8000 --bind 0.0.0.0"]
```

Có hai bằng chứng độc lập:

1. `/srv/site/index.html` được tạo bởi `RUN` **trong quá trình build**, lấy giá trị `ARG BUILD_FLAVOR`. Sau khi build xong, file này là một phần của image.
2. Lệnh `CMD` chạy khi container khởi động. Nó in `APP_ENV` và `RUNTIME_LABEL` từ **môi trường container**, rồi thực thi HTTP server. `ENV APP_ENV=from-image` là mặc định nếu Compose không ghi đè.

`EXPOSE 8000` là metadata về cổng container, không tự publish cổng ra host. Compose sẽ dùng `ports` để ánh xạ cổng trong lab.

### 8.3. `compose.yaml` — hai kênh cấu hình tách biệt

```yaml
services:
  web:
    build:
      context: .
      args:
        BUILD_FLAVOR: "${BUILD_FLAVOR:-from-compose}"
    image: build-run-demo:web
    env_file:
      - runtime.env
    environment:
      APP_ENV: "${APP_ENV:-from-compose}"
    ports:
      - "127.0.0.1:8096:8000"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/', timeout=2).read()"
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 5s
```

`image: build-run-demo:web` là tag local do build tạo ra. Không có registry riêng trong lab và không có thao tác push. `build.context: .` cho phép Docker dùng `Dockerfile` ở thư mục hiện tại. Healthcheck thực sự gọi HTTP nội bộ qua Python, tránh nhầm trạng thái `running` với việc web đã sẵn sàng.

### 8.4. File runtime và ba bộ đầu vào để so sánh

**`runtime.env`** (cấp biến cho container của service `web`):

```dotenv
APP_ENV=from-service-env-file
RUNTIME_LABEL=from-runtime-file
```

**`vars.v1.env`** (lần đầu):

```dotenv
BUILD_FLAVOR=blue
APP_ENV=development
```

**`vars.runtime.env`** (chỉ đổi giá trị runtime):

```dotenv
BUILD_FLAVOR=blue
APP_ENV=integration
```

**`vars.build.env`** (đổi giá trị build, giữ runtime):

```dotenv
BUILD_FLAVOR=green
APP_ENV=integration
```

Ở đây `runtime.env` là `env_file:` **của service**, còn ba file `vars.*.env` là đầu vào của tùy chọn **CLI** `--env-file`. Compose đưa `APP_ENV` từ `vars.*.env` vào `environment.APP_ENV`, nên giá trị ấy ghi đè `APP_ENV=from-service-env-file` khi container được tạo. Trong khi đó `RUNTIME_LABEL` chỉ có trong `runtime.env`, nên vẫn có giá trị `from-runtime-file`.

**Trước khi thực hành:** Nếu shell của bạn đã định nghĩa `BUILD_FLAVOR` hoặc `APP_ENV`, các biến ấy có thể ưu tiên hơn file được truyền qua `--env-file`. Hãy bỏ chúng khỏi **terminal lab** hoặc dùng một terminal sạch. Với bash/zsh:

```bash
unset BUILD_FLAVOR APP_ENV
```

Với PowerShell, chỉ dùng trong terminal riêng và khôi phục biến cũ nếu đang cần chúng:

```powershell
Remove-Item Env:BUILD_FLAVOR -ErrorAction SilentlyContinue
Remove-Item Env:APP_ENV -ErrorAction SilentlyContinue
```

### 8.5. Lần A — build `blue` và chạy `development`

Thực hiện tại thư mục lab:

```bash
# Xem cấu hình hiệu lực trước khi tạo tài nguyên
docker compose --env-file vars.v1.env -p build-run-lab -f compose.yaml config --quiet

# Build image với ARG BUILD_FLAVOR=blue
docker compose --env-file vars.v1.env -p build-run-lab -f compose.yaml build web

# Tạo/chạy container từ image đã build, KHÔNG build lại trong lệnh up này
docker compose --env-file vars.v1.env -p build-run-lab -f compose.yaml up -d --no-build --wait web

# Quan sát URL, log và container
curl -sS http://127.0.0.1:8096/
docker compose --env-file vars.v1.env -p build-run-lab -f compose.yaml logs --tail=20 web
docker compose --env-file vars.v1.env -p build-run-lab -f compose.yaml ps -q web
```

Kết quả mong đợi:

- HTTP trả `Artifact BUILD_FLAVOR=blue` — do `RUN` trong Dockerfile đã ghi file.
- Log lúc khởi động có `Startup APP_ENV=development RUNTIME_LABEL=from-runtime-file`.
- Container có một ID cụ thể; ghi lại là **C1**.
- Healthcheck báo healthy khi HTTP server đáp ứng.

Nếu môi trường dùng Windows PowerShell 5.1, `curl` có thể là alias của `Invoke-WebRequest`; dùng `curl.exe` khi muốn output theo cú pháp curl chuẩn. Nếu phiên bản Compose chưa hỗ trợ `--wait`, chạy `up -d --no-build` rồi kiểm tra `ps`/`logs` đến khi service healthy.

Kiểm tra một biến `ARG` **không tự xuất hiện trong runtime**:

```bash
docker compose --env-file vars.v1.env -p build-run-lab -f compose.yaml \
  exec -T web sh -c 'printf "BUILD_FLAVOR runtime=<%s>\n" "${BUILD_FLAVOR-unset}"'
```

Lệnh được đặt trong shell **bên trong container**. Vì Dockerfile chỉ dùng `ARG BUILD_FLAVOR` mà không dùng `ENV BUILD_FLAVOR` và Compose không có `environment.BUILD_FLAVOR`, kết quả mong đợi là `BUILD_FLAVOR runtime=<unset>`. Ký hiệu `<unset>` là chuỗi sentinel do phép mở rộng biến shell của container tạo ra; nó không phải một giá trị đặc biệt của Docker.

Bạn cũng có thể xem giá trị mặc định của image:

```bash
docker image inspect --format '{{json .Config.Env}}' build-run-demo:web
```

Trong metadata của image có `APP_ENV=from-image`, dù container hiện tại nhận `APP_ENV=development` do Compose ghi đè. Lệnh inspect này không chứng minh image có chứa `BUILD_FLAVOR` như biến runtime; **artifact HTML** mới là bằng chứng build arg đã được sử dụng.

### 8.6. Lần B — chỉ thay runtime, không build lại image

Lần này dùng `vars.runtime.env`: `BUILD_FLAVOR` vẫn là `blue`, chỉ `APP_ENV` đổi từ `development` sang `integration`.

```bash
# Kiểm tra cấu hình mới
docker compose --env-file vars.runtime.env -p build-run-lab -f compose.yaml config --quiet

# Không build lại image; để up áp dụng environment mới
docker compose --env-file vars.runtime.env -p build-run-lab -f compose.yaml up -d --no-build --wait web

curl -sS http://127.0.0.1:8096/
docker compose --env-file vars.runtime.env -p build-run-lab -f compose.yaml logs --tail=20 web
docker compose --env-file vars.runtime.env -p build-run-lab -f compose.yaml ps -q web
```

Kết quả cần đối chiếu:

| Chỉ báo | Lần A | Lần B |
| --- | --- | --- |
| `build.args.BUILD_FLAVOR` | `blue` | `blue` |
| `environment.APP_ENV` | `development` | **`integration`** |
| HTTP từ file có sẵn trong image | `Artifact BUILD_FLAVOR=blue` | **Vẫn là `blue`** |
| Log lúc khởi động | `APP_ENV=development` | **`APP_ENV=integration`** |
| Container ID | C1 | Thường là **C2**, khác C1 |
| Image ID | I1 | **Vẫn là I1** nếu không có build hoặc thao tác thay image khác |

Compose thông thường tạo lại container `web` để áp dụng thay đổi môi trường runtime. Cấu hình `environment` không tự sửa file được tạo lúc build. `up --no-build` ở đây khiến quy trình **không build lại image**. Đừng cố kết luận từ tên container có đổi hay không; **container ID** là bằng chứng rõ hơn.

**So sánh với `restart`:** Nếu chỉ chạy `docker compose restart web` sau khi đổi file đầu vào, container cũ sẽ được khởi động lại với **môi trường đã được cấp lúc tạo container**. `restart` không tạo lại container để áp dụng `environment` mới. Cần `up` với cấu hình hiệu lực mới.

### 8.7. Lần C — thay đầu vào build và build lại image

Lần này dùng `vars.build.env`: `APP_ENV` vẫn là `integration` nhưng `BUILD_FLAVOR` đổi từ `blue` sang `green`.

```bash
# Build lại image với giá trị ARG BUILD_FLAVOR=green
docker compose --env-file vars.build.env -p build-run-lab -f compose.yaml build web

# Áp dụng image mới vào container
docker compose --env-file vars.build.env -p build-run-lab -f compose.yaml up -d --no-build --wait web

curl -sS http://127.0.0.1:8096/
docker compose --env-file vars.build.env -p build-run-lab -f compose.yaml logs --tail=20 web
docker compose --env-file vars.build.env -p build-run-lab -f compose.yaml ps -q web
```

Kết quả mong đợi:

- HTTP trả `Artifact BUILD_FLAVOR=green`, vì layer `RUN` sử dụng giá trị build mới.
- Log vẫn ghi `APP_ENV=integration` vì cấu hình runtime không thay đổi so với lần B.
- Image ID có thể đổi từ I1 thành **I2** khi nội dung file do `RUN` sinh ra đổi; container mới được tạo lại từ image mới.
- Cấu hình service dùng cùng tag `build-run-demo:web` nhưng **tag đã trỏ đến image build mới**. Tag không phải bằng chứng nội dung bất biến.

Một cách viết tắt khác cho mục đích build và áp dụng trong một lệnh là:

```bash
docker compose --env-file vars.build.env -p build-run-lab -f compose.yaml up -d --build --wait web
```

Ở lab, ta tách `build` và `up` thành hai bước để thấy ranh giới. Với Dockerfile đơn giản, BuildKit có thể tái sử dụng những layer không phụ thuộc build arg; việc đổi `BUILD_FLAVOR` làm bước `RUN` liên quan phải tạo output mới. Nếu image mới vẫn có cùng nội dung và metadata hiệu lực, kết quả tạo lại container có thể khác dự đoán; **hãy đo bằng image/container ID** thay vì đoán chỉ từ số lần chạy lệnh.

### 8.8. Tổng kết ba lượt chạy

| Lượt | Đầu vào build | Đầu vào runtime | Có build image mới? | Kết quả HTTP | Kết quả log |
| --- | --- | --- | --- | --- | --- |
| A | `blue` | `development` | Có, build đầu | `Artifact BUILD_FLAVOR=blue` | `APP_ENV=development` |
| B | `blue` | `integration` | **Không** | `Artifact BUILD_FLAVOR=blue` | `APP_ENV=integration` |
| C | `green` | `integration` | **Có, build lại** | `Artifact BUILD_FLAVOR=green` | `APP_ENV=integration` |

**Luồng tư duy:** *“Giá trị có được dùng để tạo image không?”* Nếu có, kiểm tra build. *“Giá trị chỉ được ứng dụng đọc khi container chạy không?”* Nếu có, kiểm tra runtime environment và recreate.

### 8.9. Dọn lab

Sau khi đã thu đủ bằng chứng, dừng đúng project:

```bash
docker compose --env-file vars.build.env -p build-run-lab -f compose.yaml down
```

Lab không tạo named volume nên không cần `down --volumes`. Image `build-run-demo:web` có thể vẫn nằm trong image store cục bộ sau `down`; đây là hành vi khác với việc gỡ container/network. Nếu mở rộng lab thành database có `volumes:`, dữ liệu bền vững cần được giữ hoặc xóa bằng quyết định riêng và có backup khi thích hợp.

## 9. Khi nào cần build lại, recreate hay chỉ restart?

| Thay đổi | Cần build image lại? | Cần áp dụng container mới? | Lý do |
| --- | --- | --- | --- |
| `build.args.BUILD_FLAVOR` dùng trong Dockerfile `RUN` | **Có** | **Có**, để dùng image mới | Artifact được tạo lúc build |
| Dockerfile `ENV APP_ENV=...` | **Có** | Thường **có** | Mặc định môi trường nằm trong image |
| `environment.APP_ENV` của Compose | **Không** | Thường **có**, qua `up` | Thay đổi cấu hình lúc tạo container |
| File `env_file: runtime.env` thay giá trị | **Không** | Thường **có**, qua `up` | Runtime env mới cần được đưa vào container |
| `--env-file` thay biến chỉ được dùng ở `build.args` | **Có** nếu muốn áp dụng build | **Có** sau khi image thay đổi | Nguồn nội suy đổi, nhưng image cũ không tự build |
| `--env-file` thay biến chỉ được dùng ở `environment` | **Không** | Thường **có** | Chỉ tác động runtime |
| `image:` trỏ đến phiên bản khác | Không nếu dùng image phát hành sẵn | **Có**, sau khi pull/chọn image | Container phải chạy từ image mới |
| Chỉ muốn khởi động lại tiến trình với môi trường container hiện hành | **Không** | **Không cần recreate**; `restart` đủ | Không đổi cấu hình container |
| File bind mount thay đổi trên host | **Không nhất thiết** | **Không nhất thiết** | File có thể được cập nhật qua mount; ứng dụng có thể phải reload |
| Nội dung named volume database thay đổi | **Không** | Không nhất thiết | Dữ liệu runtime tách biệt với image |

Hãy phân biệt **cấu hình đã thay đổi** và **cấu hình đã được áp dụng**. `docker compose config` kiểm tra điều đầu, còn việc quan sát image ID, container ID, log, HTTP/healthcheck và dữ liệu volume mới giúp xác minh điều sau.

## 10. Secrets ở build và runtime: hai cơ chế khác nhau

### 10.1. Không truyền password qua `ARG` hoặc `ENV`

Ví dụ **không nên làm**:

```dockerfile
FROM alpine:3.20
ARG PRIVATE_TOKEN
ENV PRIVATE_TOKEN=$PRIVATE_TOKEN
```

Ở đây, token có nguy cơ bị lưu trong metadata image, cache, history, provenance hoặc log. Xóa lệnh sau khi build xong cũng không bảo đảm loại bỏ nội dung đã đi vào image layer cũ.

Đối với build cần tạm truy cập registry hoặc kho dependency riêng, dùng cơ chế secret được hỗ trợ thay vì `ARG`.

### 10.2. BuildKit secret mount

Ví dụ tách riêng (không thay Dockerfile của lab):

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.20

RUN --mount=type=secret,id=build_token \
    test -s /run/secrets/build_token
```

Compose khai báo:

```yaml
services:
  tool:
    build:
      context: .
      secrets:
        - build_token

secrets:
  build_token:
    file: ./build-token.txt
```

Secret được cấp **cho bước build có mount**; nó không tự trở thành biến runtime, không nên ghi vào artifact, và file nguồn phải có quyền truy cập phù hợp. Đây là ví dụ minh họa, không phải hướng dẫn đặt token thật vào repository. Với hệ thống CI, sử dụng secret manager hoặc cơ chế cấp credentials an toàn của nền tảng.

### 10.3. Secret dành cho container runtime

Nếu chương trình cần password trong lúc chạy, có thể dùng runtime secret:

```yaml
services:
  api:
    image: example/api:1.0  # Image minh họa
    secrets:
      - db_password

secrets:
  db_password:
    file: ./db-password.txt
```

Ứng dụng phải đọc từ đường dẫn secret được mount (thường là `/run/secrets/db_password`), hoặc có cơ chế chuyển đổi phù hợp. Việc khai báo runtime `secrets:` **không tự cho phép** Dockerfile `RUN` đọc secret ấy; khi cần build secret phải cấu hình `build.secrets` riêng.

Docker Compose trên một host không tự mã hóa nội dung file plaintext gốc. Cần quản lý quyền file, tránh đưa secret vào Git/log, và thiết kế xoay vòng/reload. `healthcheck` cũng không nên in nội dung secret.

## 11. Áp dụng theo môi trường phát triển, CI và triển khai

### 11.1. Phát triển cục bộ

Trong dev, image có thể được build từ source với một vài tham số build **không nhạy cảm** như chế độ tạo frontend artifact. Cấu hình thay đổi hằng ngày như `DATABASE_HOST`, `LOG_LEVEL` hoặc cổng chạy nên nằm ở runtime khi ứng dụng hỗ trợ.

Ví dụ, nếu cần thay hostname database từ `db` sang `db-test`, việc rebuild toàn bộ image có thể tốn thời gian không cần thiết. Hãy dùng:

```yaml
services:
  api:
    build: ./api
    environment:
      DATABASE_HOST: db
      LOG_LEVEL: debug
```

Với network Compose chung, `DATABASE_HOST=db` được phân giải theo tên service `db`. Nếu DB chưa sẵn sàng, thêm healthcheck và `depends_on: condition: service_healthy` khi phù hợp; ứng dụng vẫn cần retry khi kết nối mất về sau. Biến runtime đúng không thay thế kiểm tra DNS, quyền truy cập, mật khẩu hoặc schema database.

### 11.2. Kiểm thử tích hợp và CI

Trong CI, cần bảo đảm image được build từ **đúng commit**, sau đó test chính image đó thay vì một tag `latest` đã được ghi đè. Những giá trị quyết định artifact build nên được lưu cùng metadata build/test; các giá trị như URL service, tenant thử nghiệm, chế độ log và credentials tạm nên được cấp lúc runtime và quản lý riêng.

Một quy trình điển hình:

1. Chọn project Compose duy nhất, ví dụ `-p ci-4821`, tránh dùng chung container/network/volume.
2. Build image từ commit đã chọn, đưa các build args **không nhạy cảm** cần thiết vào builder.
3. Dựng database/cache với healthcheck; đợi phụ thuộc sẵn sàng.
4. Chạy container test với runtime environment tương ứng và thu **exit code** của bài kiểm thử.
5. Lưu artifact/log phục vụ phân tích rồi dọn đúng project; chỉ xóa volume **test tạm** nếu dữ liệu được phép bỏ.

Đừng để hai job song song cùng build đè một tag local cố định trên **cùng Docker Engine** rồi xem tag đó là bất biến. Có thể dùng tag gắn với commit/job hoặc image digest phù hợp quy trình CI.

### 11.3. Triển khai trên một máy chủ

Với production, nên phân phối **image đã build và kiểm thử** qua registry, sau đó chỉ đưa cấu hình môi trường vào lúc container chạy nếu ứng dụng hỗ trợ. Ví dụ:

```yaml
services:
  api:
    image: "${APP_IMAGE:?Phai_cung_cap_APP_IMAGE}"
    environment:
      APP_ENV: production
      DATABASE_HOST: db
    restart: unless-stopped
```

Ở đây `APP_IMAGE` là biến nội suy chọn **image đã phát hành**, không phải một `ARG` để build lại ứng dụng trên host triển khai. Quy trình phải kiểm soát version/digest, quyền pull registry, healthcheck, kế hoạch rollback và backup database.

**Không nhúng thông tin riêng của môi trường sản xuất vào image nếu có thể để runtime cấp một cách an toàn.** Điều này làm image dễ tái sử dụng giữa staging và production. Tuy nhiên một số frontend bundle hoặc trình biên dịch tĩnh đọc biến lúc build và nhúng giá trị vào asset; các giá trị này **không đổi** chỉ vì container nhận biến runtime mới. Phải thiết kế runtime config riêng hoặc build artifact theo môi trường và kiểm soát phiên bản một cách rõ ràng.

## 12. Chẩn đoán khi thay biến mà ứng dụng không đổi

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
| --- | --- | --- |
| Sửa `build.args` nhưng nội dung HTTP vẫn là bản trước | Chưa build lại image, hoặc container chưa được tạo lại | `docker compose build` rồi `up -d`; so image ID và artifact |
| Sửa `environment` nhưng `restart` vẫn in giá trị cũ | Restart không tạo container với environment mới | `docker compose config`, `up -d`, so container ID và log |
| Dockerfile `ARG BUILD_FLAVOR` có giá trị nhưng `printenv BUILD_FLAVOR` không thấy | `ARG` không tự thành biến runtime | Dùng `ENV` nếu thực sự cần mặc định trong image hoặc `environment` nếu là runtime |
| Dockerfile có `ENV APP_ENV=from-image` nhưng app thấy `production` | Runtime `environment`/`env_file` ghi đè mặc định | Kiểm tra model Compose và biến thật trong container |
| Sửa `runtime.env` mà giá trị `APP_ENV` vẫn không đổi | `environment.APP_ENV` có ưu tiên hơn `env_file` | Xem giá trị trong `environment`, bỏ ghi đè nếu cần |
| `--env-file vars.v1.env` không đổi được `BUILD_FLAVOR` | Shell có biến cùng tên với ưu tiên cao hơn | Kiểm tra shell; dùng terminal sạch và `config` |
| Container chạy bản image không như mong đợi | Tag trỏ đến image khác; quên pull/build; dùng sai Engine | `docker image inspect`, `docker context show`, kiểm tra container và image ID |
| Biến có trong container nhưng giao diện web không đổi | Giá trị đã được biên dịch/bake vào asset lúc build | Kiểm tra Dockerfile/asset pipeline; rebuild hoặc thiết kế runtime injection |
| `up --wait` báo service unhealthy | App chưa sẵn sàng, healthcheck sai hoặc chạy sai port | Xem `ps`, `logs`, kiểm tra endpoint/cổng và dependency |
| Log/`config` làm lộ password | Secret được đặt trực tiếp trong ARG/ENV hoặc in ra output | Chuyển sang secrets đúng giai đoạn, giảm log, xoay credentials nếu đã lộ |
| Deploy image mới làm mất tương thích DB | Schema/volume bền vững không theo đúng migration | Backup trước, quản lý migration riêng, kiểm tra rollback |

### Bộ lệnh kiểm tra theo từng tầng

```bash
# Mô hình cấu hình cuối cùng; cẩn trọng vì có thể in giá trị nhạy cảm
docker compose -p build-run-lab -f compose.yaml config

# Image và container của service
docker compose -p build-run-lab -f compose.yaml images
docker compose -p build-run-lab -f compose.yaml ps -a
docker compose -p build-run-lab -f compose.yaml ps -q web

# Biến thật trong container đang chạy
docker compose -p build-run-lab -f compose.yaml exec -T web printenv APP_ENV

# Mặc định ENV đã lưu trong metadata image
docker image inspect --format '{{json .Config.Env}}' build-run-demo:web

# Log của tiến trình runtime
docker compose -p build-run-lab -f compose.yaml logs --tail=50 web
```

Lệnh `config` trong bảng trên không có `--env-file` nên chỉ mang tính nhắc cú pháp. **Trong lab thật phải thêm `--env-file vars.build.env` hoặc file đầu vào tương ứng** để quan sát đúng cấu hình mà bạn đã dùng khi `up`; đồng thời giữ đúng Docker context và project. Đọc `.Config.Env` có thể lộ biến nhạy cảm nếu image được xây dựng sai cách.

## 13. Bài tập tự kiểm tra

### Bài 1. Phân loại biến

Cho Dockerfile:

```dockerfile
FROM alpine:3.20
ARG BUILD_MODE=dev
ENV LOG_LEVEL=info
RUN printf '%s\n' "$BUILD_MODE" > /mode.txt
CMD ["sh", "-c", "echo \"$LOG_LEVEL\"; cat /mode.txt"]
```

Compose:

```yaml
services:
  app:
    build:
      context: .
      args:
        BUILD_MODE: optimized
    environment:
      LOG_LEVEL: debug
```

**Câu hỏi:** Container in gì khi image đã được build từ cấu hình này? `BUILD_MODE` có tự thành biến runtime không?

**Đáp án gợi ý:** In `debug` và nội dung `optimized` của file `/mode.txt`. `BUILD_MODE` không tự trở thành biến môi trường runtime; dữ liệu từ ARG đã được **ghi vào file ở build time**.

### Bài 2. Chỉ dùng `restart`

Bạn chạy container có `APP_ENV=development`, sửa Compose thành `APP_ENV=staging`, sau đó gọi `docker compose restart app`. Vì sao ứng dụng vẫn đọc `development`?

**Đáp án gợi ý:** Environment được cấp **khi container được tạo**. `restart` chỉ restart container hiện có; chạy `docker compose up -d` với đúng project và file để Compose tạo lại container khi cấu hình thay đổi.

### Bài 3. Giá trị nào có ưu tiên?

Dockerfile có `ENV FEATURE_MODE=from-image`, service `env_file: runtime.env` chứa `FEATURE_MODE=from-file`, và `environment.FEATURE_MODE=from-compose`. Container nhận giá trị nào?

**Đáp án gợi ý:** `from-compose`. `environment` của service ghi đè `env_file`, và cả hai đều có thể ghi đè mặc định từ Dockerfile `ENV`.

### Bài 4. Biến trong env file có tự chạy vào Dockerfile?

File `--env-file vars.ci.env` có `BUILD_MODE=ci`. Compose chỉ khai báo:

```yaml
services:
  app:
    build: .
    environment:
      BUILD_MODE: "${BUILD_MODE}"
```

Dockerfile có `ARG BUILD_MODE=local` và dùng nó trong `RUN`. `RUN` có mặc nhiên nhận `ci` không?

**Đáp án gợi ý:** **Không.** `--env-file` chỉ là nguồn nội suy; `environment` cấp runtime, không cấp build. Cần khai báo `build.args.BUILD_MODE: "${BUILD_MODE}"` hoặc dùng `docker build --build-arg`; sau đó build lại.

### Bài 5. Bảo vệ secrets

Một nhóm truyền `NPM_TOKEN` bằng `build.args` để tải package riêng rồi dùng `ENV NPM_TOKEN=$NPM_TOKEN` trong image. Rủi ro và giải pháp là gì?

**Đáp án gợi ý:** Token có thể lộ qua image metadata, history, cache, provenance/log hoặc container. Nên dùng BuildKit secret mount cho bước build cần quyền truy cập, không ghi token vào artifact; runtime secret dùng cơ chế riêng và cần quản lý quyền file, rotation, logs.

### Bài 6. Chọn hành động cập nhật

Hãy chọn giữa **build lại + up**, **chỉ up**, và **restart**:

1. Biến `BUILD_FLAVOR` quyết định HTML được sinh bởi Dockerfile `RUN` và đã đổi.
2. `DATABASE_HOST` được ứng dụng đọc từ `environment` khi khởi động và đã đổi.
3. Muốn khởi động lại tiến trình đang lỗi nhưng **không** thay image hoặc cấu hình container.

**Đáp án gợi ý:** (1) build lại + up; (2) up để recreate theo cấu hình mới; (3) restart khi thực sự muốn giữ nguyên cấu hình container hiện có.

### Bài 7. Cùng image cho staging và production?

Một frontend đã nhúng URL API vào bundle bằng `ARG API_URL` ở bước build. Có thể dùng chính image đó và chỉ đổi `environment.API_URL` để URL trong bundle HTML/JavaScript thay đổi không?

**Đáp án gợi ý:** Thông thường **không** nếu URL đã được bake vào asset. Có thể build artifact riêng có kiểm soát theo môi trường, hoặc thiết kế cơ chế runtime configuration độc lập và để frontend đọc giá trị ở thời điểm chạy.

## 14. Checklist trước khi thay cấu hình Compose

- [ ] Tôi biết giá trị đang được dùng trong **Dockerfile `RUN`** hay trong **tiến trình runtime**.
- [ ] Tôi dùng `ARG`/`build.args` cho build input không nhạy cảm, không dùng ARG để lưu mật khẩu/token.
- [ ] Tôi hiểu `ENV` trong Dockerfile là **mặc định được giữ trong image**.
- [ ] Tôi biết `environment` và `env_file` của service ghi đè hoặc bổ sung biến runtime.
- [ ] Tôi phân biệt `--env-file` dành cho nội suy với `env_file` dành cho container.
- [ ] Tôi không nghĩ thay biến shell hoặc file `.env` là đủ để sửa image/container đã tồn tại.
- [ ] Tôi biết **đổi build input** có thể cần build lại image; **đổi runtime env** cần áp dụng container mới qua `up`.
- [ ] Tôi biết `restart` không áp dụng YAML mới vào container hiện có.
- [ ] Tôi đo bằng image ID, container ID, runtime env, HTTP/log và healthcheck thay vì chỉ nhìn tên tag.
- [ ] Tôi kiểm soát credentials/BuildKit secrets/runtime secrets đúng giai đoạn, không in secrets trong log hay output `config`.
- [ ] Tôi bảo vệ named volume và có quy trình migration/backup khi cập nhật image chứa ứng dụng gắn với dữ liệu thật.
- [ ] Tôi dùng project name và bộ Compose file nhất quán giữa các lệnh build, up, ps, logs và down.

**Ghi nhớ:** `ARG` và `build.args` phục vụ **lúc tạo image**; Dockerfile `ENV` đặt **mặc định lưu trong image**; `environment` và `env_file` phục vụ **lúc tạo container**. Muốn đổi artifact đã được build, hãy build lại image rồi áp dụng; muốn đổi biến runtime, hãy tạo lại container với cấu hình mới; chỉ `restart` thường không đủ. Phân biệt ba tầng này là nền tảng để vận hành Docker Compose an toàn, tái tạo được và dễ chẩn đoán.
