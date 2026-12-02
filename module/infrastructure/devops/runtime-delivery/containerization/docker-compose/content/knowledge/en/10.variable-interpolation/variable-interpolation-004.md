# Khai báo giá trị mặc định và yêu cầu biến bắt buộc

## Mục tiêu bài học

Trong chương **Nội suy cấu hình** của module **DEVOPS_DOCKER_COMPOSE**, một tệp `compose.yaml` thường được tái sử dụng cho nhiều môi trường phát triển và kiểm thử tích hợp. Những giá trị như image tag, cổng host, tên instance hoặc chế độ ghi log không nên phải sửa trực tiếp trong YAML mỗi lần chạy. Docker Compose cho phép **nội suy biến** để điền các giá trị đó trước khi tạo container.

Tuy nhiên, không phải biến nào cũng nên có giá trị dự phòng. Một cổng thử nghiệm có thể dùng mặc định, nhưng một định danh bắt buộc hoặc đường dẫn quan trọng nếu bị thiếu có thể khiến stack chạy nhầm cấu hình. Compose hỗ trợ hai nhóm toán tử đặc biệt:

- **Giá trị mặc định:** `${VAR:-default}` hoặc `${VAR-default}`.
- **Biến bắt buộc:** `${VAR:?message}` hoặc `${VAR?message}`.

Điểm khác nhau quan trọng nhất là **biến chưa được đặt** (*unset*) và **biến đã được đặt nhưng có chuỗi rỗng** (*set but empty*).

Sau bài học, bạn có thể chọn đúng toán tử, dự đoán kết quả trong từng trường hợp, hiểu nguồn giá trị nội suy từ shell và tệp `.env`, sử dụng `docker compose config` để xác minh cấu hình, đồng thời tránh nhầm nội suy biến với việc truyền biến môi trường vào ứng dụng bên trong container.

## 1. Nội suy xảy ra ở đâu trong vòng đời Compose?

Một tệp Compose có thể chứa:

~~~yaml
services:
  web:
    image: "nginx:${NGINX_TAG:-alpine}"
    ports:
      - "127.0.0.1:${WEB_PORT:-18089}:80"
~~~

Nếu `NGINX_TAG` và `WEB_PORT` đều không được đặt, Compose hiểu phần tương ứng như:

~~~yaml
services:
  web:
    image: "nginx:alpine"
    ports:
      - "127.0.0.1:18089:80"
~~~

Nội suy được thực hiện khi Compose **đọc và xây dựng mô hình cấu hình**, trước khi tạo container. Đây không phải việc Nginx tự đọc `NGINX_TAG` hoặc `WEB_PORT` từ môi trường bên trong container.

~~~mermaid
flowchart TD
    A["compose.yaml<br/>image: nginx:${NGINX_TAG:-alpine}"] --> C["Docker Compose nội suy"]
    B["Shell / --env-file / .env<br/>các giá trị đầu vào"] --> C
    C --> D["Mô hình sau nội suy<br/>image: nginx:alpine"]
    D --> E["Docker Engine tạo container"]
    E --> F["Ứng dụng chạy với cấu hình được cấp"]
~~~

Lệnh kiểm tra quan trọng nhất:

~~~bash
docker compose config
~~~

Lệnh trên in mô hình Compose đã được diễn giải (bao gồm nội suy và chuẩn hóa). Khi có nhiều file, `docker compose config` cũng hợp nhất cấu hình theo các tùy chọn `-f` đang sử dụng. **Không cần chạy `up`** mới biết biểu thức mặc định đã được giải quyết thành giá trị nào.

## 2. Cú pháp nội suy cơ bản

Compose chấp nhận `$VAR` và `${VAR}` ở các giá trị YAML có hỗ trợ nội suy. Với các tình huống cần mặc định hoặc bắt buộc, hãy dùng **dấu ngoặc nhọn** để chỉ rõ ranh giới tên biến và toán tử.

| Cú pháp | Ý nghĩa |
| --- | --- |
| `${VAR}` | Dùng giá trị `VAR`; nếu không xác định, Compose thường cảnh báo rồi thay bằng chuỗi rỗng |
| `${VAR:-default}` | Dùng `default` nếu biến **chưa đặt hoặc rỗng** |
| `${VAR-default}` | Dùng `default` chỉ khi biến **chưa đặt**; nếu đã đặt rỗng thì giữ rỗng |
| `${VAR:?message}` | **Báo lỗi và dừng xử lý cấu hình** nếu biến **chưa đặt hoặc rỗng** |
| `${VAR?message}` | **Báo lỗi và dừng xử lý cấu hình** chỉ khi biến **chưa đặt** |
| `${VAR:+replacement}` | Dùng `replacement` nếu biến **đã đặt và không rỗng**, ngược lại trả chuỗi rỗng |
| `${VAR+replacement}` | Dùng `replacement` nếu biến **đã đặt**, kể cả rỗng; chưa đặt thì trả chuỗi rỗng |

Hai toán tử `:+` và `+` được nêu để nhận diện đầy đủ cú pháp, nhưng trọng tâm bài này là **mặc định (`:-`, `-`)** và **bắt buộc (`:?`, `?`)**.

### Bảng kết quả khi unset, rỗng và có giá trị

Giả sử giá trị mặc định là `guest`, thông báo lỗi là `required`.

| Trạng thái của `USER_NAME` | `${USER_NAME:-guest}` | `${USER_NAME-guest}` | `${USER_NAME:?required}` | `${USER_NAME?required}` |
| --- | --- | --- | --- | --- |
| **Unset**: không tồn tại | `guest` | `guest` | **Lỗi** | **Lỗi** |
| **Set nhưng rỗng**: `USER_NAME=` | `guest` | Chuỗi rỗng | **Lỗi** | Chuỗi rỗng |
| **Set và có giá trị**: `USER_NAME=alice` | `alice` | `alice` | `alice` | `alice` |

**Mẹo nhớ:** dấu hai chấm `:` làm toán tử coi **chuỗi rỗng** tương tự **biến chưa được đặt**. Không có dấu hai chấm thì chỉ kiểm tra biến có tồn tại hay chưa.

## 3. Giá trị mặc định: chọn `:-` hay `-`?

### 3.1. `${VAR:-default}` — phổ biến cho cấu hình tùy chọn

~~~yaml
services:
  web:
    image: "nginx:${NGINX_TAG:-alpine}"
    ports:
      - "127.0.0.1:${WEB_PORT:-18089}:80"
    environment:
      LOG_LEVEL: "${LOG_LEVEL:-info}"
~~~

Nếu không cung cấp giá trị:

- `NGINX_TAG` lấy `alpine`;
- `WEB_PORT` lấy `18089`;
- `LOG_LEVEL` lấy `info`.

Nếu đặt `WEB_PORT=` (rỗng), `${WEB_PORT:-18089}` **vẫn dùng 18089**. Hành vi này thường hợp lý với cổng dev hoặc tùy chọn có mặc định an toàn.

Đặt giá trị mặc định **đúng kiểu và có ý nghĩa** cho từng trường. Ví dụ nếu cổng host trống mà Compose sinh ra một biểu thức port không hợp lệ, lỗi sẽ khó chẩn đoán hơn so với có fallback rõ ràng. Nếu định danh hoặc đường dẫn không có lựa chọn thay thế hợp lệ, dùng toán tử bắt buộc.

### 3.2. `${VAR-default}` — cần phân biệt rỗng với không có

~~~yaml
services:
  web:
    image: nginx:alpine
    environment:
      DISPLAY_BANNER: "${DISPLAY_BANNER-Welcome}"
~~~

Các kết quả:

- Chưa đặt `DISPLAY_BANNER` → `Welcome`.
- Đặt `DISPLAY_BANNER=` → chuỗi rỗng (có chủ đích tắt banner).
- Đặt `DISPLAY_BANNER=Hello` → `Hello`.

Hãy chọn dạng **không có dấu hai chấm** khi chuỗi rỗng có **ý nghĩa nghiệp vụ riêng**, chẳng hạn cho phép tắt một thông điệp hoặc bỏ trống tiền tố tùy chọn. Dĩ nhiên, việc đặt biến vào `environment:` chỉ truyền biến vào container; ứng dụng phải có logic đọc biến đó thì mới thể hiện thay đổi.

### 3.3. Có thể lồng mặc định

Compose hỗ trợ một số biểu thức lồng nhau:

~~~yaml
services:
  app:
    image: "example/app:${IMAGE_TAG:-${DEFAULT_TAG:-dev}}"
~~~

Diễn giải:

1. Nếu `IMAGE_TAG` có giá trị không rỗng, dùng giá trị đó.
2. Nếu `IMAGE_TAG` thiếu hoặc rỗng, xét `DEFAULT_TAG`.
3. Nếu `DEFAULT_TAG` cũng thiếu hoặc rỗng, dùng `dev`.

Dùng biểu thức lồng vừa phải; nếu quá nhiều tầng sẽ khó đọc và khó truy vết nguồn. Compose **không** hỗ trợ mọi phép mở rộng của Bash, ví dụ biến đổi chuỗi kiểu `${VAR/foo/bar}`. Đừng bê nguyên cú pháp shell phức tạp vào `compose.yaml`.

## 4. Biến bắt buộc: chọn `:?` hay `?`?

Giá trị mặc định phù hợp khi việc thiếu biến không nguy hiểm. Với định danh môi trường, tên release hoặc cấu hình cần truyền tường minh, hãy **fail fast** trước khi tạo container.

### 4.1. `${VAR:?message}` — bắt buộc có giá trị không rỗng

~~~yaml
services:
  web:
    image: nginx:alpine
    environment:
      INSTANCE_ID: "${INSTANCE_ID:?INSTANCE_ID must be set and non-empty}"
~~~

Nếu `INSTANCE_ID` thiếu **hoặc** rỗng, ngay cả:

~~~bash
docker compose config --quiet
~~~

cũng sẽ thất bại với thông báo có ý nghĩa tương tự `INSTANCE_ID must be set and non-empty`. Compose không cần tạo container mới phát hiện lỗi này.

Đây là lựa chọn mặc định tốt cho giá trị **bắt buộc thực sự**, ví dụ:

- `INSTANCE_ID` để phân biệt các bản sao trong kiểm thử tích hợp.
- `RELEASE_ID` khi pipeline cần truy vết chính xác bản phát hành.
- `PUBLIC_HOST` nếu chạy với một hostname không được phép để trống.

Đừng đưa bí mật vào **nội dung thông báo lỗi**. Một thông báo như `Set API_TOKEN securely` đủ rõ, không cần in giá trị token.

### 4.2. `${VAR?message}` — yêu cầu khai báo, nhưng cho phép rỗng

~~~yaml
services:
  web:
    image: nginx:alpine
    environment:
      OPTIONAL_PREFIX: "${OPTIONAL_PREFIX?Declare OPTIONAL_PREFIX, empty is allowed}"
~~~

Nếu `OPTIONAL_PREFIX` chưa được đặt, Compose báo lỗi. Nhưng khi đã khai báo `OPTIONAL_PREFIX=`, biểu thức **thành công** và cho giá trị chuỗi rỗng.

Kiểu này phù hợp khi người dùng **phải chủ động xác nhận một lựa chọn**, song rỗng vẫn là một giá trị hợp lệ. Không dùng `?` thay `:?` khi ứng dụng tuyệt đối cần giá trị không rỗng, chẳng hạn địa chỉ máy chủ bắt buộc hoặc ID phải dùng để phân vùng tài nguyên.

### 4.3. So sánh bốn trường hợp trong môi trường thực

Giả sử shell không chứa `DEMO_VAR`, và file được chỉ định có dòng tương ứng:

~~~dotenv
# Trường hợp A: bỏ hẳn DEMO_VAR -> unset

# Trường hợp B: có dòng này -> set nhưng rỗng
DEMO_VAR=

# Trường hợp C: có dòng này -> set và khác rỗng
DEMO_VAR=release-42
~~~

Không đặt **cả ba trường hợp** vào cùng một file; dùng từng file hoặc chỉnh sửa lần lượt. Sau đó chạy `docker compose --env-file ... config` để quan sát kết quả đúng theo bảng ở phần 2.

**Lưu ý nguồn khác:** nếu biến đã tồn tại trong **shell** của bạn, nó có thể ghi đè giá trị từ `--env-file`. Khi muốn kiểm chứng trạng thái unset hoặc rỗng, hãy xác nhận không có `DEMO_VAR` đang được export trong terminal.

## 5. Nguồn biến nội suy và thứ tự ưu tiên

Compose có thể tìm biến từ nhiều nguồn. Theo tài liệu Docker Compose hiện hành, nguồn thường được ưu tiên như sau:

1. **Biến môi trường của shell** đang gọi `docker compose`.
2. Các file truyền bằng `--env-file`, nếu có. Khi truyền **nhiều file** `--env-file`, file **phía sau** có thể ghi đè giá trị từ file phía trước.
3. Nếu không có `--env-file`, Compose dùng file `.env` mặc định theo ngữ cảnh project/working directory được xác định bởi CLI.

Ngoài các trường hợp phổ biến trên, Compose có quy tắc xử lý `COMPOSE_FILE` và project directory khi `.env` làm thay đổi vị trí file Compose. Với dự án phức tạp, hãy chỉ định rõ `-f`, `--env-file` và kiểm tra kết quả cuối cùng thay vì dựa vào suy đoán về thư mục hiện hành.

Ví dụ:

~~~dotenv
# .env.dev
WEB_PORT=18089
LOG_LEVEL=debug
INSTANCE_ID=dev-one
~~~

~~~bash
docker compose --env-file .env.dev config
~~~

Nếu shell đã đặt `WEB_PORT=19000`, giá trị nội suy có thể là `19000` dù `.env.dev` ghi `18089`, bởi **shell có ưu tiên cao hơn file**.

### Kiểm tra nguồn biến bằng CLI

~~~bash
# In biến được Compose dùng cho nội suy.
docker compose --env-file .env.dev config --environment

# Liệt kê biến trong model và các giá trị mặc định khai báo.
docker compose --env-file .env.dev config --variables

# Kiểm tra cấu hình hợp lệ; không in mô hình nếu thành công.
docker compose --env-file .env.dev config --quiet

# Xem các giá trị đã được nội suy trong mô hình.
docker compose --env-file .env.dev config
~~~

`config --environment` và `config` có thể in các giá trị nhạy cảm đã được thay vào. **Không dán nguyên đầu ra vào issue công khai, log CI công khai hoặc tin nhắn không kiểm soát quyền truy cập** nếu dự án có credential trong các nguồn biến.

### `--env-file` khác `env_file:`

| Cấu hình | Nó dùng để làm gì? | Ví dụ |
| --- | --- | --- |
| `docker compose --env-file .env.dev ...` | Cung cấp giá trị **cho Compose nội suy** | `${WEB_PORT:-18089}` |
| File `.env` mặc định | Nguồn biến cho Compose, thường đặt gần project | `IMAGE_TAG=alpine` |
| `services.web.env_file: ./web.env` | Đưa các biến trong file vào **môi trường container** của service `web` | `APP_MODE=dev` |
| `services.web.environment:` | Gán biến môi trường cụ thể cho container | `APP_MODE: "${APP_MODE:-dev}"` |

Một biến chỉ có trong file `.env` **không tự xuất hiện trong môi trường container**. Nó chỉ được đưa vào container khi được tham chiếu trong `environment:` hoặc cấu hình `env_file:` ở cấp service (hoặc cơ chế cấp biến tương đương).

Ngược lại, `env_file:` cấp service không phải cách chung để xác định toàn bộ biến dùng nội suy các trường khác như `image:` và `ports:`. Đừng thay thế `--env-file` bằng `env_file:` theo thói quen.

## 6. Cú pháp YAML, dấu nháy và ký tự `$`

Compose nội suy các **giá trị YAML không có dấu nháy hoặc có dấu nháy kép**. Dấu nháy đơn trong YAML được dùng khi bạn cần một chuỗi literal mà Compose không nội suy như giá trị thông thường.

~~~yaml
services:
  demo:
    image: alpine:3.21
    environment:
      VALUE_A: "${NAME:-alice}"
      VALUE_B: ${NAME:-alice}
      VALUE_C: '${NAME:-alice}'
~~~

Khi `NAME` thiếu, `VALUE_A` và `VALUE_B` thường trở thành `alice`; `VALUE_C` giữ chuỗi có dấu `$` theo cách viết literal. Trong file `.env`, **giá trị được đặt trong dấu nháy đơn** cũng được giữ literal theo quy tắc phân tích `.env` của Compose.

Các biểu thức có dấu `$` còn xuất hiện trong shell command chạy **bên trong container**. Nếu bạn muốn **container shell** xử lý biến tại runtime, dùng `$$` trong Compose YAML để tránh Compose nội suy trước:

~~~yaml
services:
  demo:
    image: alpine:3.21
    environment:
      RUNTIME_VALUE: "hello-inside-container"
    command: ["sh", "-c", "echo $$RUNTIME_VALUE"]
~~~

Ở đây Compose chuyển `$$` thành ký tự `$` dành cho lệnh thực thi. Shell bên trong container sẽ đọc `RUNTIME_VALUE` và in `hello-inside-container`.

**Giới hạn khác:** nội suy Compose áp dụng cho **giá trị**, không tự áp dụng cho **khóa YAML**. Với trường có khóa tùy ý như `labels` hoặc `environment`, khi cần nội suy tên khóa, dạng danh sách `KEY=VALUE` có thể phù hợp hơn dạng mapping:

~~~yaml
services:
  web:
    image: nginx:alpine
    labels:
      - "${LABEL_KEY:-app.role}=web"
~~~

Tránh dùng biến để thay tên trường cấu trúc như `services`, `image` hoặc `volumes`; những trường đó là phần cố định của Compose Specification.

### Nội suy và nhiều file Compose

Khi dùng `-f compose.yaml -f compose.override.yaml`, Compose thực hiện nội suy **trên từng file trước khi merge** mô hình. Vì vậy đặt giá trị mặc định trong một biểu thức của file base không nhất thiết có tác dụng với mọi biểu thức trong file override. Hãy dùng `docker compose -f ... -f ... config` để nhìn kết quả cuối cùng và kiểm tra đầy đủ các biến.

## 7. Thực hành: khai báo mặc định và biến bắt buộc cho stack Nginx–Redis

Bài thực hành dựng một stack gồm `web` (Nginx) và `cache` (Redis). Mục tiêu là thấy ba loại cấu hình:

- `WEB_PORT`, `NGINX_TAG`, `REDIS_TAG` và `APP_ENV` có **giá trị mặc định**.
- `INSTANCE_ID` là **biến bắt buộc không được rỗng**.
- `DISPLAY_BANNER` là biến **có thể rỗng**, với `-` để phân biệt rỗng và unset.

Service `cache` có healthcheck và named volume để minh họa cách các giá trị được nội suy trong một stack nhiều container. Nginx chỉ nhận các biến môi trường để quan sát; image Nginx mặc định **không tự thay giao diện** theo `DISPLAY_BANNER`.

**Điều kiện:** Docker Engine/Desktop và Docker Compose đã cài; có thể pull image, cổng host `18089` còn trống. Dùng thư mục thực hành riêng. Việc thử toán tử bằng `docker compose config` **không cần Docker Engine đang chạy**, nhưng các bước `up` và `exec` thì cần.

### Bước 1: Tạo `compose.yaml`

~~~yaml
name: "${PROJECT_NAME:-variable-interpolation-lab}"

services:
  web:
    image: "nginx:${NGINX_TAG:-alpine}"
    ports:
      - "127.0.0.1:${WEB_PORT:-18089}:80"
    environment:
      INSTANCE_ID: "${INSTANCE_ID:?INSTANCE_ID is required and cannot be empty}"
      APP_ENV: "${APP_ENV:-development}"
      DISPLAY_BANNER: "${DISPLAY_BANNER-Welcome}"
      CACHE_HOST: cache
    depends_on:
      cache:
        condition: service_healthy

  cache:
    image: "redis:${REDIS_TAG:-7-alpine}"
    command: ["redis-server", "--appendonly", "yes"]
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5
    volumes:
      - cache_data:/data

volumes:
  cache_data:
~~~

Ý nghĩa các biểu thức:

| Trường | Cách khai báo | Nếu biến unset | Nếu biến rỗng |
| --- | --- | --- | --- |
| `name` | `${PROJECT_NAME:-variable-interpolation-lab}` | Dùng tên mặc định | Dùng tên mặc định |
| Image web | `nginx:${NGINX_TAG:-alpine}` | `nginx:alpine` | `nginx:alpine` |
| Host port | `${WEB_PORT:-18089}` | `18089` | `18089` |
| Image Redis | `redis:${REDIS_TAG:-7-alpine}` | `redis:7-alpine` | `redis:7-alpine` |
| `APP_ENV` | `${APP_ENV:-development}` | `development` | `development` |
| `DISPLAY_BANNER` | `${DISPLAY_BANNER-Welcome}` | `Welcome` | Chuỗi rỗng |
| `INSTANCE_ID` | `${INSTANCE_ID:?error}` | **Báo lỗi** | **Báo lỗi** |

Các biến như `NGINX_TAG` và `WEB_PORT` chỉ ảnh hưởng đến **cấu hình Compose**. Các biến nằm trong `environment:` được truyền vào container, nhưng hành vi sử dụng chúng phụ thuộc ứng dụng.

### Bước 2: Thử trường hợp thiếu biến bắt buộc

Tạo file `.env.missing`:

~~~dotenv
WEB_PORT=18089
APP_ENV=development
# Chưa đặt INSTANCE_ID
~~~

Chạy:

~~~bash
docker compose --env-file .env.missing config --quiet
~~~

Kết quả mong đợi: **lỗi do thiếu `INSTANCE_ID`**. Compose không sinh ra container nào chỉ vì kiểm tra `config`.

Để kiểm thử được trạng thái thiếu biến, bảo đảm shell của bạn **không có sẵn `INSTANCE_ID`**. Nếu shell đã export `INSTANCE_ID`, nó có thể được Compose ưu tiên dùng dù file `.env.missing` không ghi biến đó.

Thử trường hợp **đã đặt nhưng rỗng** bằng file `.env.empty`:

~~~dotenv
INSTANCE_ID=
DISPLAY_BANNER=
~~~

~~~bash
docker compose --env-file .env.empty config --quiet
~~~

Vẫn báo lỗi vì `${INSTANCE_ID:?...}` không cho phép giá trị rỗng. Nếu bạn thay trong YAML thành `${INSTANCE_ID?INSTANCE_ID must be declared}`, trường hợp file `.env.empty` này **sẽ vượt qua phép kiểm tra biến bắt buộc**, vì `?` cho phép chuỗi rỗng. Sau thử nghiệm, hãy **giữ lại `:?`** cho `INSTANCE_ID` để tránh một ID rỗng ngoài ý muốn.

### Bước 3: Cấp biến bắt buộc và xem giá trị mặc định

Tạo `.env.dev`:

~~~dotenv
INSTANCE_ID=dev-a
DISPLAY_BANNER=
APP_ENV=development
# WEB_PORT, NGINX_TAG, REDIS_TAG không đặt để dùng mặc định
~~~

~~~bash
docker compose --env-file .env.dev config --quiet
docker compose --env-file .env.dev config
docker compose --env-file .env.dev config --services
~~~

Lúc này `config` phải thành công. Xem cấu hình đã nội suy và xác minh:

- Project name là `variable-interpolation-lab`, trừ khi shell có `PROJECT_NAME`.
- Service `web` dùng image `nginx:alpine`, publish host port `18089`.
- Service `cache` dùng image `redis:7-alpine`, có healthcheck.
- `INSTANCE_ID` là `dev-a`, `APP_ENV` là `development`.
- `DISPLAY_BANNER` là **chuỗi rỗng**; `DISPLAY_BANNER-Welcome` giữ rỗng do biến đã được khai báo.

Nếu máy của bạn đang có biến cùng tên trong shell, kết quả có thể khác dự kiến vì thứ tự ưu tiên. Đọc `docker compose --env-file .env.dev config --environment` để tìm nguồn, đồng thời tránh chia sẻ đầu ra nếu dự án có secret.

### Bước 4: Đổi qua môi trường khác mà không sửa Compose YAML

Tạo `.env.test`:

~~~dotenv
INSTANCE_ID=test-b
WEB_PORT=18090
NGINX_TAG=alpine
REDIS_TAG=7-alpine
APP_ENV=test
DISPLAY_BANNER=Integration-Test
~~~

So sánh:

~~~bash
docker compose --env-file .env.dev config
docker compose --env-file .env.test config
~~~

Cùng một YAML nhưng `web` có host port và giá trị `INSTANCE_ID`, `APP_ENV` khác nhau. Cả hai file cùng dùng **project name mặc định** nếu không thay `PROJECT_NAME`; vì vậy **không dùng chúng để chạy hai stack song song** nếu chưa đổi project name. Để chạy nhiều bản sao đồng thời, bạn còn phải tách định danh project và cổng host, chẳng hạn qua `docker compose -p lab_dev ...` và `-p lab_test ...`.

### Bước 5: Khởi động một stack và quan sát giá trị trong container

Dùng `.env.dev`:

~~~bash
docker compose --env-file .env.dev up -d
docker compose --env-file .env.dev ps
docker compose --env-file .env.dev exec web printenv INSTANCE_ID
docker compose --env-file .env.dev exec web printenv APP_ENV
docker compose --env-file .env.dev exec cache redis-cli PING
~~~

Kết quả kỳ vọng:

- Container web nhận `INSTANCE_ID=dev-a`, `APP_ENV=development`.
- Redis trả `PONG`; service `web` được Compose khởi động khi `cache` đạt trạng thái healthy.
- Truy cập `http://localhost:18089` thấy trang Nginx mặc định (trên host đã publish port).

Vì Nginx không có mã tùy chỉnh đọc `DISPLAY_BANNER`, trang web **không hiển thị thông điệp đó** dù biến xuất hiện trong môi trường container. Điều này minh họa sự khác biệt giữa **nội suy cấu hình**, **truyền biến vào container** và **ứng dụng sử dụng biến**.

### Bước 6: Dọn stack và lưu ý về volume

~~~bash
docker compose --env-file .env.dev down
~~~

Lệnh `down` gỡ container/network của project, **mặc định giữ** named volume Redis. Nếu chỉ đang thực hành và xác nhận không còn cần dữ liệu:

~~~bash
docker compose --env-file .env.dev down -v
~~~

`-v` có thể xóa named volume và dữ liệu trong đó. Không dùng tùy chọn này cho môi trường có database cần bảo tồn.

## 8. Cách chọn toán tử theo từng yêu cầu

| Nhu cầu | Cú pháp khuyến nghị | Ví dụ | Vì sao |
| --- | --- | --- | --- |
| Cổng phát triển có mặc định | `:-` | `${WEB_PORT:-18089}` | Thiếu hoặc rỗng đều về giá trị hợp lệ |
| Tag image dev có mặc định | `:-` | `${NGINX_TAG:-alpine}` | Tránh image reference như `nginx:` |
| Chế độ ứng dụng tùy chọn | `:-` | `${APP_ENV:-development}` | Không cho giá trị trống ngoài ý muốn |
| Chuỗi tùy chọn được phép chủ động để trống | `-` | `${DISPLAY_BANNER-Welcome}` | Phân biệt “không cấu hình” với “chọn rỗng” |
| Định danh instance bắt buộc | `:?` | `${INSTANCE_ID:?Set INSTANCE_ID}` | Fail fast khi unset hoặc rỗng |
| Tên release bắt buộc | `:?` | `${RELEASE_ID:?RELEASE_ID required}` | Tránh chạy nhầm build thiếu định danh |
| Khóa được yêu cầu khai báo, cho phép rỗng | `?` | `${OPTIONAL_PREFIX?Declare OPTIONAL_PREFIX}` | Rỗng là lựa chọn có chủ đích |
| Giá trị thay thế chỉ khi có biến | `:+` hoặc `+` | `${FEATURE:+enabled}` | Diễn đạt hành vi điều kiện từ việc có biến |

Không đặt mặc định “cho tiện” đối với biến **phải do người triển khai cung cấp**. Ngược lại, việc bắt buộc hóa tất cả cổng dev, tag và mức log làm cấu hình khó dùng mà không tăng độ an toàn đáng kể. Mục tiêu là **thiếu biến cần thiết thì thất bại rõ ràng**, còn tùy chọn hợp lệ thì có mặc định có thể đoán trước.

## 9. Các lỗi phổ biến và cách xử lý

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra/khắc phục |
| --- | --- | --- |
| `required variable ... is missing a value` ngay khi `config` | Biến dùng `:?` bị unset hoặc rỗng | Cấp giá trị qua shell hoặc `--env-file`; xem lại tên biến |
| `?` không báo lỗi dù cấu hình rỗng | Toán tử `?` chỉ kiểm tra unset | Dùng `:?` nếu giá trị không được phép rỗng |
| `${VAR-default}` cho chuỗi rỗng thay vì default | `VAR` đã được đặt thành rỗng | Dùng `:-` nếu rỗng cũng phải fallback |
| Cảnh báo biến không được đặt rồi image thành `nginx:` | Dùng `${TAG}` không có default, Compose thay bằng rỗng | Dùng `${TAG:-alpine}` hoặc `${TAG:?Provide tag}` |
| Giá trị từ `.env.dev` không được dùng | Shell có biến cùng tên được ưu tiên | Chạy `config --environment`; kiểm tra biến shell |
| `--env-file .env.dev` báo file không tồn tại | Đường dẫn sai hoặc chạy sai thư mục | Kiểm tra đường dẫn file tương đối với thư mục thực thi |
| Có giá trị trong `.env` nhưng container không thấy | `.env` phục vụ nội suy, không tự truyền toàn bộ biến vào container | Thêm `environment:` hoặc `env_file:` ở service |
| Container có biến nhưng ứng dụng vẫn dùng giá trị cũ | Ứng dụng không đọc biến hoặc container chưa được tạo lại | Kiểm tra mã/app config; dùng `up -d` sau sửa Compose |
| Dấu `$` trong `command` bị thay trước khi vào container | Compose nội suy thay cho shell trong container | Dùng `$$` khi muốn giữ ký tự đô la đến runtime |
| `config` thành công nhưng `up` lỗi port occupied | Nội suy hợp lệ không chứng minh cổng host còn trống | Đổi `WEB_PORT`, kiểm tra port được host sử dụng |
| Có biến giống nhau ở nhiều file env | Thứ tự file và ưu tiên shell khác kỳ vọng | Truyền `--env-file` tường minh và xem `config --environment` |
| Log CI lộ giá trị bí mật trong `config` | Đã đưa secret vào mô hình/biến và in kết quả | Ẩn log, không in dữ liệu nhạy cảm, dùng Compose secrets phù hợp |

## 10. Bài tập tự kiểm tra

**Câu 1.** `WEB_PORT` không tồn tại. Kết quả của `${WEB_PORT:-18089}` và `${WEB_PORT-18089}` là gì?  
**Đáp án:** Cả hai đều trả `18089` vì biến chưa được đặt.

**Câu 2.** `WEB_PORT` đã được đặt bằng chuỗi rỗng. Hai biểu thức trên có còn giống nhau không?  
**Đáp án:** Không. `:-` dùng `18089`, còn `-` trả chuỗi rỗng.

**Câu 3.** `RELEASE_ID=` (rỗng). `${RELEASE_ID:?Set RELEASE_ID}` và `${RELEASE_ID?Set RELEASE_ID}` khác gì?  
**Đáp án:** `:?` báo lỗi, còn `?` cho phép chuỗi rỗng.

**Câu 4.** Nếu shell có `WEB_PORT=19000` và `.env.dev` có `WEB_PORT=18089`, Compose dùng cổng nào?  
**Đáp án:** Thông thường dùng `19000` vì biến shell ưu tiên hơn file; xác nhận bằng `docker compose --env-file .env.dev config`.

**Câu 5.** Biến `CACHE_HOST=cache` có trong `.env`. Nó có tự xuất hiện trong container `web` không?  
**Đáp án:** Không. Chỉ có trong nguồn nội suy chưa đủ; cần trường `environment:` hoặc `env_file:` ở service để cấp cho container.

**Câu 6.** Vì sao nên chạy `docker compose config --quiet` trước `up` khi dùng `:?`?  
**Đáp án:** Nó giúp phát hiện biến bắt buộc chưa hợp lệ ngay ở bước phân tích cấu hình, trước khi tạo container/network/volume.

**Câu 7.** Trong `command: ["sh", "-c", "echo $$RUNTIME_VALUE"]`, ai mở rộng biến `RUNTIME_VALUE`?  
**Đáp án:** Shell bên trong container sau khi Compose chuyển `$$` thành `$`.

**Câu 8.** Nếu `DISPLAY_BANNER=` rỗng mà `${DISPLAY_BANNER-Welcome}` cho chuỗi rỗng, đó có phải lỗi Compose không?  
**Đáp án:** Không. Đây là hành vi chủ đích của toán tử `-`; dùng `:-` nếu muốn cả rỗng cũng lấy mặc định.

**Ghi nhớ:** `:-` và `:?` kiểm tra **unset hoặc rỗng**; `-` và `?` chỉ kiểm tra **unset**. Luôn kiểm tra cấu hình đã nội suy trước khi chạy stack và phân biệt rõ nguồn biến của Compose với môi trường thực sự được cấp cho container.

## Tài liệu tham khảo

- Docker Docs — [Interpolation trong Compose Specification](https://docs.docker.com/reference/compose-file/interpolation/): cú pháp `${VAR:-default}`, `${VAR-default}`, `${VAR:?error}`, `${VAR?error}`, `$$` và phạm vi nội suy.
- Docker Docs — [Set, use and manage variables with interpolation](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/): nguồn nội suy, `--env-file`, `.env` và cách kiểm tra.
- Docker Docs — [Set environment variables within a container](https://docs.docker.com/compose/how-tos/environment-variables/set-environment-variables/): sự khác nhau giữa `environment:`, `env_file:` và nội suy.
- Docker Docs — [Environment variables precedence](https://docs.docker.com/compose/how-tos/environment-variables/envvars-precedence/): thứ tự ưu tiên biến môi trường được cấp vào container, khác với nguồn nội suy Compose.
- Docker Docs — [`docker compose config`](https://docs.docker.com/reference/cli/docker/compose/config/): `--environment`, `--variables`, `--quiet`, in mô hình sau nội suy.
- Docker Docs — [Best practices for environment variables](https://docs.docker.com/compose/how-tos/environment-variables/best-practices/): phân tách môi trường, kiểm soát bí mật và cấu hình dễ dự đoán.
