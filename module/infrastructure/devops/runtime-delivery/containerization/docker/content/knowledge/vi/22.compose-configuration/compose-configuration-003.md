# Thứ tự ưu tiên của biến môi trường và nguy cơ ghi đè ngoài ý muốn

Một service Docker Compose được cấu hình `APP_MODE=production` trong file `app.env`. Khi triển khai, container lại chạy ở chế độ `development`. Một trường hợp khác: file `.env` chứa đúng tag image `1.8.0`, nhưng lệnh `docker compose up` bất ngờ dùng `latest`. Vấn đề có thể không nằm ở Dockerfile hay Docker Engine, mà là **các nguồn biến môi trường đang ghi đè nhau theo những quy tắc khác nhau**.

Trong Compose, phải phân biệt ít nhất hai việc:

1. **Nội suy (interpolation)**: Compose đọc biến để thay các biểu thức như `${IMAGE_TAG}`, `${HOST_PORT:-8080}` khi **xây dựng cấu hình triển khai**.
2. **Tạo môi trường cho tiến trình container**: Docker nhận các cặp `KEY=value` từ `environment`, `env_file`, tùy chọn CLI hoặc `ENV` trong image để cung cấp cho ứng dụng khi chạy.

Một biến có thể tham gia bước 1 nhưng **không được chuyển vào container ở bước 2**. Ngược lại, biến được định nghĩa trong `env_file` của service có thể tồn tại trong container nhưng không phải nguồn cao nhất để nội suy mọi giá trị Compose.

Bài học thuộc chương **Cấu hình Compose** của module Docker về Docker Engine, image, container, mạng, volume, Dockerfile, BuildKit, Compose và vận hành/bảo mật chuỗi cung ứng. Mục tiêu là đọc được **thứ tự ưu tiên theo từng giai đoạn**, dự đoán giá trị cuối khi nhiều nguồn trùng tên, thực hành kiểm chứng bằng `docker compose config` và `docker compose run`, rồi phòng tránh việc cấu hình development, biến rỗng hoặc bí mật vô tình ghi đè cấu hình production.

## 1. Bản đồ hai giai đoạn: biến nào ảnh hưởng điều gì?

~~~mermaid
flowchart TB
    SHELL["Biến môi trường shell<br/>APP_MODE, IMAGE_TAG"]
    DOTENV[".env / --env-file của Compose CLI<br/>Nguồn cho interpolation"]
    SHELL --> INTERP["Giai đoạn A: Nội suy<br/>Compose model"]
    DOTENV --> INTERP
    YAML["compose.yaml<br/>image, ports, environment, env_file"] --> INTERP
    INTERP --> MODEL["Compose model đã được resolve<br/>docker compose config"]
    FILES["service env_file:<br/>base.env, stage.env"] --> RESOLVE["Giai đoạn B: Môi trường container"]
    MODEL --> RESOLVE
    IMAGE["Dockerfile ENV<br/>trong image"] --> RESOLVE
    RUN["docker compose run -e<br/>override một lần"] --> RESOLVE
    RESOLVE --> CONTAINER["Process container nhận<br/>KEY=value cuối cùng"]
~~~

**Giai đoạn A** xác định các giá trị được đưa vào mô hình Compose, ví dụ:

~~~yaml
services:
  api:
    image: "example/api:${IMAGE_TAG:-dev}"
    ports:
      - "127.0.0.1:${API_PORT:-8080}:8080"
~~~

**Giai đoạn B** xác định môi trường thực sự của process trong container, ví dụ `APP_MODE`, `LOG_LEVEL` và `JAVA_TOOL_OPTIONS`.

Điều cần nhớ:

- File `.env` mặc định của Compose **không đồng nghĩa** với `env_file: .env` trong một service.
- `--env-file` đặt **trước subcommand** (ví dụ `docker compose --env-file ./staging.env config`) cung cấp biến cho **Compose CLI interpolation**. Nó **không tự động bơm tất cả biến của file vào mọi container**.
- `env_file: ./app.env` nằm **trong cấu hình service** đưa biến vào **container của service đó**.
- `docker compose run -e KEY=value` ghi đè biến của **container chạy một lần với `run`**, không phải là cú pháp `-e` được hỗ trợ tương đương cho `docker compose up`.
- `ENV` trong Dockerfile tạo giá trị mặc định **trong image**, có thể bị thay thế khi container được tạo.
- Docker Engine chạy container theo cấu hình nhận được; nó không tự “nhớ nên ưu tiên file production” theo tên file.

Ví dụ file `.env` có `IMAGE_TAG=1.8.0` có thể làm Compose chọn `image: example/api:1.8.0`, nhưng ứng dụng **không tự có biến môi trường `IMAGE_TAG`** trừ khi bạn truyền nó qua `environment`, `env_file` hoặc cơ chế tương ứng.

## 2. Thứ tự ưu tiên khi nội suy Compose model (giai đoạn A)

Với Docker Compose CLI hiện đại, khi cùng một tên biến xuất hiện ở nhiều **nguồn dùng cho interpolation**, thứ tự thông dụng từ cao xuống thấp là:

1. **Biến của shell/environment đang chạy Docker Compose**.
2. **Nguồn được chỉ định bởi `docker compose --env-file ...`**, nếu có.
3. **`.env` mặc định của project** khi không chỉ định `--env-file`.

Với nhiều `--env-file`, Compose đọc theo thứ tự khai báo; file sau có thể ghi đè cùng tên từ file trước. Shell vẫn có độ ưu tiên cao hơn các file đó.

**Chi tiết project directory:** phạm vi tìm `.env` mặc định phụ thuộc `--project-directory`, Compose file được chọn bằng `-f` và thư mục làm việc. Nếu `COMPOSE_FILE` trong một `.env` dẫn tới project directory khác, Compose có thể nạp thêm `.env` ở đó với mức ưu tiên thấp hơn. Không tự giả định “Docker luôn đọc file .env ở thư mục chứa Dockerfile” — Dockerfile hoàn toàn không quyết định nơi Compose tìm `.env`.

### 2.1. Ví dụ shell ghi đè `.env`

File `.env` trong project lab:

~~~dotenv
IMAGE_TAG=1.8.0
API_PORT=18080
COLOR=green
~~~

File `compose.yaml`:

~~~yaml
services:
  api:
    image: "example/api:${IMAGE_TAG:-dev}"
    ports:
      - "127.0.0.1:${API_PORT:-8080}:8080"
    environment:
      COLOR: "${COLOR:-blue}"
~~~

Không có biến trùng tên trong shell, `docker compose config` sẽ nội suy theo `.env`:

~~~text
image: example/api:1.8.0
published port: 18080
COLOR: green
~~~

Dòng output trên chỉ là **giá trị minh họa**; `docker compose config` thực tế in YAML đầy đủ với cấu trúc `ports` chuẩn hóa.

Nếu người vận hành đã export biến:

~~~bash
export IMAGE_TAG=latest
export COLOR=red

docker compose config
~~~

thì Compose dùng `IMAGE_TAG=latest` và `COLOR=red` từ shell, dù `.env` vẫn chứa `1.8.0` và `green`.

**Nguy cơ thực tế:** một shell đang mang biến từ phiên làm việc development có thể thay thế cấu hình deploy mà người vận hành tưởng đã cố định trong file `.env`. Vì vậy production không nên phụ thuộc vào biến shell “tình cờ đang có”; cần quản lý môi trường của CI/job rõ ràng và xác nhận model trước khi triển khai.

### 2.2. `--env-file` chọn nguồn interpolation tường minh

Giả sử có:

~~~dotenv
# config/interp-staging.env
IMAGE_TAG=1.8.1-rc
API_PORT=18081
COLOR=orange
~~~

Chạy:

~~~bash
docker compose --env-file ./config/interp-staging.env config
~~~

Compose dùng các biến từ file staging, **trừ khi shell đang có biến trùng tên**. Đường dẫn `--env-file` được giải thích tương đối với **thư mục hiện hành khi gọi CLI**, không nhất thiết tương đối với file Compose.

Muốn kiểm tra giá trị đã dùng cho nội suy:

~~~bash
docker compose --env-file ./config/interp-staging.env config --environment
~~~

Lệnh `config --environment` hữu ích để biết nguồn biến nội suy, còn `config` cho thấy model sau khi giải quyết. Cả hai có thể hiển thị **giá trị nhạy cảm** nếu file/biến chứa secret; chỉ thực hiện và lưu output trong môi trường kiểm soát.

### 2.3. Nhiều `--env-file` có thể ghi đè nhau

~~~bash
docker compose \
  --env-file ./config/interp-base.env \
  --env-file ./config/interp-staging.env \
  config
~~~

Nếu cả hai có `IMAGE_TAG`, giá trị ở **file sau** sẽ được áp dụng trong nguồn env-file tổng hợp. Nhưng nếu shell đã có `IMAGE_TAG=latest`, shell lại ghi đè cả hai.

Đừng lẫn thứ tự **nhiều `--env-file` dành cho CLI** với danh sách **`env_file` trong service**. Hai danh sách thuộc hai cơ chế khác nhau và có thể trùng tên nhưng tác động khác nhau.

### 2.4. Vì sao không tìm thấy giá trị trong container?

Xét:

~~~dotenv
# .env
IMAGE_TAG=1.8.0
~~~

~~~yaml
services:
  api:
    image: "example/api:${IMAGE_TAG}"
~~~

Không có `environment: IMAGE_TAG: ...` hoặc `env_file: ...`, nên Compose dùng `IMAGE_TAG` để **chọn image**, nhưng **không tự đưa `IMAGE_TAG=1.8.0` vào môi trường container**.

Muốn app đọc được biến này, phải truyền rõ:

~~~yaml
services:
  api:
    image: "example/api:${IMAGE_TAG}"
    environment:
      IMAGE_TAG: "${IMAGE_TAG}"
~~~

Cách này cho phép app nhận giá trị đã nội suy, nhưng cũng có thể là nguồn ghi đè ngoài ý muốn nếu biến shell thay đổi. Hãy dùng biến này làm release metadata, không phải bảo đảm tuyệt đối về artifact; để pin image chính xác, cần quản lý tag/digest khi phát hành.

## 3. Thứ tự ưu tiên biến **trong container** (giai đoạn B)

Docker Compose quy định thứ tự ưu tiên cho giá trị cuối của **cùng một key môi trường trong container**, từ cao xuống thấp:

| Mức | Nguồn | Ví dụ / ý nghĩa |
|---|---|---|
| **1 — cao nhất** | `docker compose run -e KEY=value` hoặc `--env KEY=value` | Ghi đè cho container chạy qua `run` |
| **2** | Giá trị đặt qua `environment` **hoặc** `env_file` nhưng có **nội suy từ shell/nguồn env của Compose** | Ví dụ `environment: KEY: "${KEY}"` nhận giá trị shell/`.env` |
| **3** | Giá trị đặt trực tiếp bằng `environment` của service | Ví dụ `KEY: from-compose` |
| **4** | Giá trị đặt bằng `env_file` của service | Ví dụ `KEY=from-service-envfile` |
| **5 — thấp nhất** | `ENV KEY=value` trong image/Dockerfile | Giá trị mặc định nếu không có nguồn runtime ghi đè |

Đây là cách tài liệu Docker trình bày **bảng ưu tiên đầy đủ**. Khi áp dụng cấu hình thật, điều quan trọng là:

- `environment` của service **ghi đè** `env_file` **kể cả khi giá trị trong `environment` là rỗng hoặc không được resolve**.
- Dùng `${KEY}` khiến giá trị của `environment` phụ thuộc vào nguồn interpolation ở giai đoạn A; shell có thể làm giá trị này khác đi, **không phải shell tự động ghi đè một `environment: KEY: from-compose` literal**.
- Nếu có nhiều `env_file`, file xuất hiện **sau** ghi đè key trùng trong file trước.
- `ENV` ở image chỉ là fallback; không thắng các giá trị runtime từ Compose.
- `docker compose run -e` có phạm vi cho lần chạy `run`. `docker compose up` không có cơ chế `-e KEY=value` tương đương cho từng service theo cách đó.

### 3.1. Ví dụ đơn giản nhất: `environment` thắng `env_file`

~~~dotenv
# app.env
APP_MODE=testing
LOG_LEVEL=debug
~~~

~~~yaml
services:
  api:
    image: alpine:3.21
    env_file:
      - ./app.env
    environment:
      APP_MODE: production
    command: ["sh", "-c", "env | grep -E '^(APP_MODE|LOG_LEVEL)='"]
~~~

Khi chạy `docker compose run --rm api`, dự kiến:

~~~text
APP_MODE=production
LOG_LEVEL=debug
~~~

`APP_MODE` là literal trong Compose nên không bị file `app.env` thay thế. `LOG_LEVEL` không có trong `environment` nên được lấy từ `env_file`.

### 3.2. Vì sao mức 2 nhắc đến interpolation?

Ví dụ:

~~~dotenv
# .env (dùng cho interpolation)
APP_MODE=staging
~~~

~~~dotenv
# app.env (đưa vào container)
APP_MODE=testing
~~~

~~~yaml
services:
  api:
    image: alpine:3.21
    env_file: ./app.env
    environment:
      APP_MODE: "${APP_MODE}"
    command: ["sh", "-c", "echo APP_MODE=$$APP_MODE"]
~~~

Compose giải quyết `${APP_MODE}` thành `staging` từ `.env` (nếu shell không có cùng key), rồi áp dụng giá trị đó trong `environment`. Vì thế container thấy `APP_MODE=staging`, không phải `testing`.

Nếu shell có `APP_MODE=production`, container nhận `production`. Đó là **gián tiếp qua interpolation và `environment`**, không phải vì mọi biến shell đều được tự động đưa vào container.

Trong `command`, `$$APP_MODE` được Compose biến thành **`$APP_MODE` literal** để shell **bên trong container** thực hiện expansion. Không escape bằng `$$`, Compose có thể nội suy quá sớm từ host khi đọc file Compose.

### 3.3. Đừng suy từ bảng rằng biến trong `.env` luôn thắng mọi literal

Nếu Compose có:

~~~yaml
environment:
  APP_MODE: production
~~~

thì giá trị này không phải `${APP_MODE}` và không lấy từ biến shell/`.env`. Một file `.env` chứa `APP_MODE=dev` **không làm thay literal `production`** chỉ vì `.env` được dùng cho interpolation.

Câu hỏi đầu tiên luôn là: **Compose service đã tham chiếu đến nguồn nào?** Sau đó mới xét thứ tự ưu tiên của nguồn đã tham gia.

## 4. Phân biệt ba tên dễ nhầm: `.env`, `--env-file` và `env_file`

| Mục | Nó nằm ở đâu? | Vai trò chính | Có tự đưa mọi key vào container không? |
|---|---|---|---|
| `.env` mặc định của project | File trên máy chạy Compose | Nguồn **interpolation** và một số biến điều khiển Compose | **Không** |
| `docker compose --env-file ./stage.env` | **Tùy chọn toàn cục Compose CLI** | Chọn file nguồn **interpolation** thay mặc định | **Không** |
| `services.api.env_file: ./app.env` | Thuộc tính trong `compose.yaml` | Nạp key/value vào **environment của container service** | **Có, cho service tương ứng** |
| `services.api.environment` | Thuộc tính trong `compose.yaml` | Đặt/override environment container | Có |
| `docker compose run -e KEY=value api` | Tùy chọn lệnh `run` | Override cho một lần tạo container qua `run` | Có, cho container `run` |
| Dockerfile `ENV` | Metadata trong image | Giá trị default khi không override runtime | Có mặc định |

**Đường dẫn cũng khác:** `--env-file ./stage.env` tính theo **working directory của lệnh CLI**. Còn đường dẫn của `env_file: ./app.env` cho service được giải quyết tương đối với **thư mục file Compose tương ứng**, với các quy tắc mở rộng khi dùng nhiều file/include; nên kiểm tra kết quả `docker compose config`.

### 4.1. Dùng `env_file` để tổ chức nhiều biến runtime

~~~yaml
services:
  api:
    image: alpine:3.21
    env_file:
      - ./base.env
      - ./runtime.staging.env
~~~

Nếu `base.env` có `LOG_LEVEL=info` và `runtime.staging.env` có `LOG_LEVEL=debug`, container nhận `debug` từ file sau.

Đây là cách tổ chức runtime configuration. Không để các file chứa secret thực trong repository và không mặc định file ở một thư mục khác sẽ tự được nạp vì có tên `.env`.

### 4.2. File vắng mặt: bắt buộc hay tùy chọn?

Trong Compose phiên bản hỗ trợ (từ Docker Compose 2.24.0), mỗi `env_file` có thể có thuộc tính `required`:

~~~yaml
services:
  api:
    image: alpine:3.21
    env_file:
      - path: ./base.env
        required: true
      - path: ./local-override.env
        required: false
~~~

Nếu file `local-override.env` không tồn tại, Compose **bỏ qua** khi `required: false`; nếu file bắt buộc thiếu, sẽ báo lỗi. Tính năng này tiện cho local development nhưng có thể che giấu việc **file override quan trọng của production không được nạp** nếu lạm dụng `required: false`.

Chọn `required: true` đối với cấu hình bắt buộc. Chỉ dùng optional file cho override thật sự tùy chọn, và kiểm tra phiên bản Compose đang triển khai.

### 4.3. `env_file.format: raw` khi cần ký tự đặc biệt

Một số giá trị chứa ký tự `$`, dấu nháy hoặc chuỗi giống interpolation. Với Docker Compose 2.30.0 trở lên, `env_file` hỗ trợ định dạng `raw`:

~~~yaml
services:
  api:
    image: alpine:3.21
    env_file:
      - path: ./literal-values.env
        format: raw
~~~

Chế độ này cho phép truyền giá trị theo dạng raw thay vì áp dụng quy tắc nội suy/parse thông thường của Compose lên nội dung file đó. Phải kiểm tra phiên bản và nội dung file; **raw không làm một file chứa bí mật trở thành nơi lưu secret an toàn**.

## 5. Giá trị rỗng, chưa đặt và unset: rủi ro ghi đè khó nhận biết

Đây là nhóm lỗi quan trọng vì “không có giá trị” có thể mang **nhiều nghĩa**.

### 5.1. Ba trường hợp khác nhau

~~~yaml
services:
  api:
    image: alpine:3.21
    environment:
      EXPLICIT_EMPTY: ""
      INHERITED:
      HAS_DEFAULT: "${HAS_DEFAULT:-safe}"
~~~

- **`EXPLICIT_EMPTY: ""`:** biến **có tồn tại** trong container với chuỗi rỗng.
- **`INHERITED:`** (không ghi giá trị): yêu cầu Compose resolve từ môi trường có sẵn theo quy tắc áp dụng; nếu không resolve được, biến có thể bị **unset/loại khỏi environment của container**.
- **`HAS_DEFAULT: "${HAS_DEFAULT:-safe}"`:** nếu biến chưa đặt hoặc là chuỗi rỗng ở nguồn interpolation, Compose dùng `safe`.

**Đừng nhầm biến rỗng với biến chưa tồn tại.** Một ứng dụng có thể phân biệt hai tình trạng qua API môi trường; nhiều thư viện cũng có chính sách default khác nhau giữa empty và unset.

### 5.2. `environment` có thể xóa giá trị từ `env_file`

Giả sử `app.env` chứa:

~~~dotenv
IMPORTANT_MODE=production
~~~

và Compose có:

~~~yaml
services:
  app:
    image: alpine:3.21
    env_file: ./app.env
    environment:
      IMPORTANT_MODE:
~~~

Nếu giá trị `IMPORTANT_MODE` không được resolve theo nguồn có sẵn, cấu hình `environment` có thể khiến biến **bị unset**, **không rơi về** `production` của `env_file`. Tài liệu Compose nêu `environment` có ưu tiên ngay cả khi rỗng hoặc undefined.

Đây là lỗi rất khó nhận biết: nhìn file `app.env` thấy đúng production, nhưng Compose đã áp dụng một định nghĩa cùng key ở nơi ưu tiên cao hơn.

**Cách phòng tránh:** nếu một key bắt buộc, đừng để dạng thiếu value; dùng interpolation có kiểm tra required hoặc cấu hình nguồn cấp biến minh bạch, rồi xác minh model và runtime.

### 5.3. `${VAR}` khi chưa đặt có thể thành chuỗi rỗng

~~~yaml
services:
  api:
    image: alpine:3.21
    environment:
      REQUIRED_URL: "${REQUIRED_URL}"
~~~

Nếu `REQUIRED_URL` không được cung cấp từ nguồn interpolation, Compose thường cảnh báo và thay phần thiếu bằng chuỗi rỗng. App nhận `REQUIRED_URL=`, thay vì URL mong muốn.

Với biến thật sự bắt buộc, dùng:

~~~yaml
environment:
  REQUIRED_URL: "${REQUIRED_URL:?REQUIRED_URL must be set and non-empty}"
~~~

Cách này giúp **Compose từ chối tạo model/deploy** khi biến thiếu hoặc rỗng. Nó không kiểm tra URL có hợp lệ hay reachability của dịch vụ; ứng dụng vẫn cần validate runtime.

## 6. Cú pháp interpolation: `:-`, `-`, `:?` và `?`

Compose hỗ trợ cú pháp kiểu shell trong các giá trị cần nội suy:

| Biểu thức | Ý nghĩa | Nếu `VAR` unset | Nếu `VAR=""` |
|---|---|---|---|
| `${VAR}` | Giá trị hiện có | Thường nội suy rỗng/cảnh báo | Chuỗi rỗng |
| `${VAR:-default}` | Default khi **unset hoặc empty** | `default` | `default` |
| `${VAR-default}` | Default chỉ khi **unset** | `default` | **Rỗng** |
| `${VAR:?error}` | Bắt buộc **set và non-empty** | Lỗi | Lỗi |
| `${VAR?error}` | Bắt buộc **đã được set**, chấp nhận rỗng | Lỗi | Rỗng |
| `${VAR:+alt}` | Dùng `alt` khi set và non-empty | Rỗng | Rỗng |
| `${VAR+alt}` | Dùng `alt` khi đã set, kể cả rỗng | Rỗng | `alt` |

### 6.1. Lựa chọn dấu hai chấm là quyết định nghiệp vụ

Giả sử pipeline cung cấp `WORKER_COUNT=` (đã set nhưng rỗng):

~~~yaml
environment:
  WORKER_A: "${WORKER_COUNT:-4}"
  WORKER_B: "${WORKER_COUNT-4}"
~~~

Kết quả dự kiến:

~~~text
WORKER_A=4
WORKER_B=
~~~

Nếu ứng dụng parse `WORKER_B` thành integer, nó có thể lỗi ở runtime. Với cấu hình số cần hợp lệ, dùng required/non-empty và validate phạm vi số thay vì dựa vào default chung.

### 6.2. Kiểm tra trước khi triển khai

~~~bash
docker compose config --quiet
docker compose config --environment
docker compose config
~~~

- `config --quiet` kiểm tra/resolve cấu hình và báo lỗi, giảm output khi thành công.
- `config --environment` cho biết môi trường được dùng cho **interpolation**, không phải là danh sách container env chắc chắn.
- `config` hiển thị Compose model sau khi nội suy/merge và có thể resolve `env_file` theo bản Compose hiện đại.

**Đừng in output config chứa secret lên CI log công khai.** Với production, chạy kiểm tra trong job có kiểm soát và tránh lưu các giá trị cần giữ kín.

### 6.3. `$$` để giữ dấu dollar cho shell trong container

Ví dụ muốn shell **bên trong container** mở rộng `$HOSTNAME`:

~~~yaml
services:
  app:
    image: alpine:3.21
    command: ["sh", "-c", "echo container-hostname=$$HOSTNAME"]
~~~

Trong cú pháp Compose, `$$` đại diện cho dấu `$` literal trong command chuyển tới container. Nếu viết một dấu `$`, Compose có thể cố nội suy `HOSTNAME` bằng biến trên **host** trước khi container chạy, dẫn đến kết quả sai hoặc rỗng.

### 6.4. Dấu nháy và YAML boolean

Trong Compose YAML:

~~~yaml
environment:
  DEBUG: "false"
  FEATURE_ENABLED: "true"
  RETRY_COUNT: "0"
~~~

Nên quote boolean và giá trị đặc biệt để tránh YAML parser chuyển kiểu ngoài ý muốn. Môi trường process sau cùng vẫn là các **chuỗi**.

Đối với file `.env`, single-quoted values là literal theo quy tắc Compose dotenv, ví dụ `REGEX='${RAW_TEXT}'` sẽ giữ dạng ký tự thay vì được expand theo kiểu unquoted/double-quoted. **Đừng suy rằng quy tắc quote trong file dotenv và quy tắc quote trong YAML giống nhau hoàn toàn**; khi muốn giữ dollar literal trong Compose YAML, dùng `$$` và xác minh bằng config.

## 7. Lab A — Chứng minh toàn bộ thứ tự ưu tiên trên một service

Lab này dùng image Alpine nhỏ, không cần database, tài khoản registry riêng hoặc secret thật. Bạn sẽ tạo các file **trong một thư mục thực hành mới**, chạy Compose, so sánh kết quả và dọn đúng đối tượng.

**Điều kiện:** Docker Engine hoạt động, Docker Compose plugin hiện đại, có khả năng tải `alpine:3.21` nếu chưa có. Các ví dụ lệnh shell dùng Bash/WSL/macOS; PowerShell khác cách set biến, xem mục 9. Không đưa tên/dữ liệu production vào bài lab.

### 7.1. Tạo cấu trúc thư mục

~~~text
compose-env-lab/
├── Dockerfile
├── compose.yaml
├── .env
├── base.env
├── override.env
└── interp-stage.env
~~~

Trong thực tế, hãy tạo folder này tách biệt với repository đang chứa ứng dụng khác. Những file `.env`/`*.env` ở đây chứa **giá trị minh họa không nhạy cảm**.

### 7.2. Dockerfile: đặt các giá trị fallback trong image

~~~dockerfile
FROM alpine:3.21

ENV ORIGIN=from-image
ENV IMAGE_ONLY=from-image

CMD ["sh", "-c", "env | sort | grep -E '^(ORIGIN|IMAGE_ONLY|FILE_ONLY|STAGE_ONLY|COLOR|EMPTY)='"]
~~~

`ENV ORIGIN=from-image` là fallback. Khi Compose cung cấp `ORIGIN` ở runtime, giá trị từ image sẽ bị override.

### 7.3. `.env`: nguồn interpolation mặc định

~~~dotenv
# .env
TAG=1.0
COLOR=green
ORIGIN=from-dotenv-only
~~~

`ORIGIN` trong file này dùng để kiểm tra một hiểu lầm thường gặp: vì Compose không tham chiếu đến `${ORIGIN}`, giá trị `from-dotenv-only` **không tự đi vào container** và không tự thay thế literal của service.

### 7.4. `base.env` và `override.env`: file environment runtime

~~~dotenv
# base.env
ORIGIN=from-base
FILE_ONLY=from-base
STAGE_ONLY=from-base
~~~

~~~dotenv
# override.env
ORIGIN=from-last-file
FILE_ONLY=from-last-file
STAGE_ONLY=from-last-file
~~~

Hai file đều định nghĩa `FILE_ONLY` và `STAGE_ONLY`. Vì `override.env` đứng **sau** trong danh sách `env_file` của service, giá trị từ file này sẽ thắng.

### 7.5. `compose.yaml`: service environment ghi đè

~~~yaml
services:
  demo:
    build: .
    image: "compose-env-lab:${TAG:-local}"
    env_file:
      - ./base.env
      - ./override.env
    environment:
      ORIGIN: from-compose
      COLOR: "${COLOR:-blue}"
      EMPTY: ""
~~~

Ở đây:

- `ORIGIN`: image ENV và hai `env_file` đều có, nhưng `environment: ORIGIN: from-compose` thắng.
- `FILE_ONLY` và `STAGE_ONLY`: không có `environment`, lấy từ `override.env`.
- `IMAGE_ONLY`: chỉ có trong image, vẫn giữ `from-image`.
- `COLOR`: được nội suy từ `.env` hoặc shell, sau đó đưa vào container qua `environment`.
- `EMPTY`: tồn tại trong container với giá trị **chuỗi rỗng**.

### 7.6. Build và chạy trong thư mục lab

Đảm bảo shell **không còn** `TAG`, `COLOR`, `ORIGIN` từ các phiên khác, nếu bạn muốn quan sát kết quả chính xác của `.env`:

~~~bash
unset TAG COLOR ORIGIN

docker compose config --quiet
docker compose config --environment
docker compose build demo
docker compose run --rm demo
~~~

Kết quả dự kiến (thứ tự được sắp bởi `sort`):

~~~text
COLOR=green
EMPTY=
FILE_ONLY=from-last-file
IMAGE_ONLY=from-image
ORIGIN=from-compose
STAGE_ONLY=from-last-file
~~~

Đây là minh chứng trực tiếp rằng:

1. `.env` đưa `COLOR=green` vào **interpolation**.
2. `environment` có quyền cao hơn `env_file` cho `ORIGIN`.
3. File thứ hai trong `env_file` thắng file thứ nhất.
4. `ENV` trong image chỉ làm default cho `IMAGE_ONLY`.
5. `EMPTY` là một biến tồn tại nhưng rỗng.

### 7.7. Override cao nhất bằng `docker compose run -e`

~~~bash
docker compose run --rm -e ORIGIN=from-cli demo
~~~

Kết quả dự kiến thay đổi duy nhất giá trị `ORIGIN` trong những key bài lab in ra:

~~~text
ORIGIN=from-cli
~~~

Các key còn lại giữ cấu hình tương ứng. `-e` này là override dành cho **một lần `run`**; chạy lại `docker compose run --rm demo` mà không có `-e` sẽ cho `ORIGIN=from-compose`.

### 7.8. Shell ghi đè giá trị dùng cho interpolation

~~~bash
export COLOR=red
docker compose config --environment
docker compose run --rm demo
~~~

Giờ `COLOR` trong container dự kiến là `red`, dù `.env` vẫn ghi `green`, vì `environment: COLOR: "${COLOR:-blue}"` tham chiếu tới biến nguồn interpolation từ shell.

Nhưng `ORIGIN` vẫn là `from-compose` vì Compose dùng literal cho key này, không dùng `${ORIGIN}`.

Dọn biến trong shell sau lab:

~~~bash
unset COLOR
~~~

Không thay đổi file production chỉ để quan sát precedence; lab này hoạt động độc lập.

## 8. Lab B — `--env-file` cho interpolation không thay `env_file` của service

### 8.1. Tạo file interpolation riêng

~~~dotenv
# interp-stage.env
TAG=2.0
COLOR=orange
ORIGIN=from-interpolation-file
~~~

Đứng trong thư mục lab mục 7, chạy:

~~~bash
docker compose --env-file ./interp-stage.env config --environment
docker compose --env-file ./interp-stage.env config
docker compose --env-file ./interp-stage.env build demo
docker compose --env-file ./interp-stage.env run --rm demo
~~~

Dự kiến:

- Tag image sau nội suy là `compose-env-lab:2.0`, không phải tag từ `.env` mặc định.
- `COLOR=orange` trong container do `environment: COLOR: "${COLOR:-blue}"`.
- `ORIGIN=from-compose` **không thay đổi**: `ORIGIN` trong interp-stage.env không được Compose service tham chiếu.
- `FILE_ONLY=from-last-file` **không thay đổi** vì `env_file` của service vẫn gồm `base.env` và `override.env`.

Đây là ví dụ mạnh nhất cho sự khác nhau giữa **`--env-file` của CLI** và **`env_file` của service**.

Nếu shell vẫn có `COLOR=red`, nó tiếp tục thắng file interpolation. Để lab cho đúng kết quả trên, hãy `unset COLOR TAG ORIGIN` trước khi chạy trên Bash.

### 8.2. Thứ tự nhiều file interpolation

Bạn có thể tạo thêm file `interp-hotfix.env`:

~~~dotenv
COLOR=purple
~~~

Rồi chạy:

~~~bash
docker compose \
  --env-file ./interp-stage.env \
  --env-file ./interp-hotfix.env \
  config --environment
~~~

Nếu không có `COLOR` trong shell, màu nội suy cuối là `purple` do file sau override. Tag vẫn là `2.0` từ `interp-stage.env` vì `interp-hotfix.env` không định nghĩa `TAG`.

### 8.3. Một thay đổi cần cẩn trọng: giá trị env-file không tự được app nhận

Nếu một key chỉ xuất hiện trong `interp-stage.env` và **không được Compose service truyền xuống container**, đừng hy vọng app thấy nó. Muốn có mặt ở runtime, hãy khai báo tường minh:

~~~yaml
environment:
  RELEASE_CHANNEL: "${RELEASE_CHANNEL:?set a release channel}"
~~~

Hoặc đưa nó vào `env_file` của service nếu file đó được quản lý riêng và đã kiểm tra. Hai phương án có mục tiêu khác nhau: một cái gắn việc tạo môi trường với interpolation; một cái nạp runtime env trực tiếp.

## 9. Lab C — Khác biệt Bash và PowerShell khi đặt biến shell

Một lỗi thực tế khác là dùng **cú pháp shell không tương thích**, khiến người dùng tưởng đã override một biến mà Compose vẫn đọc giá trị cũ.

### 9.1. Bash, zsh, WSL

~~~bash
export COLOR=red
docker compose config --environment
docker compose run --rm demo

unset COLOR
~~~

`export` đưa biến vào **môi trường của process con**, nên Docker Compose nhìn thấy `COLOR=red`.

Trong Bash, lệnh:

~~~bash
COLOR=red docker compose config --environment
~~~

chỉ đặt biến cho **một lần gọi lệnh**. Đây là cách thử precedence mà không làm bẩn môi trường của cả phiên shell.

### 9.2. PowerShell trên Windows

Trong PowerShell:

~~~powershell
$env:COLOR = "red"
docker compose config --environment
docker compose run --rm demo

Remove-Item Env:COLOR
~~~

`$env:COLOR` mới là biến môi trường mà Docker Compose CLI nhận được. Một biến PowerShell thông thường `$COLOR = "red"` không mặc nhiên có cùng tác dụng.

Nếu cần giữ giá trị ban đầu thay vì xóa:

~~~powershell
$oldColor = $env:COLOR
$env:COLOR = "red"
docker compose config --environment
$env:COLOR = $oldColor
~~~

Đoạn này minh họa lưu/khôi phục; cần phân biệt một biến **ban đầu không tồn tại** với biến tồn tại nhưng rỗng. Trong automation thực, khôi phục môi trường theo trạng thái ban đầu chính xác, không giả định mọi biến luôn có giá trị.

### 9.3. CI runner và shell profile

Biến có thể đến từ:

- Pipeline/job environment và secret manager.
- Shell profile, IDE terminal, tool như `direnv`.
- File env do automation nạp trước khi gọi Compose.
- Matrix build, environment-specific variables, pipeline parameter.
- Môi trường của process cha khác với terminal bạn đang quan sát.

Khi CI log cho thấy file `.env` đúng nhưng giá trị cuối sai, trước hết xác định **biến shell/job đang ghi đè nó**; đừng thử sửa Dockerfile hoặc registry trước khi xem `docker compose config --environment` trong đúng job/context.

## 10. Merge nhiều Compose file: một nguồn ghi đè khác

Ngoài shell, `.env`, `environment` và `env_file`, Compose có thể kết hợp **nhiều file YAML**:

~~~bash
docker compose -f compose.yaml -f compose.staging.yaml config
~~~

Những file thêm ở cuối có thể **override** nhiều thuộc tính của model trước theo các quy tắc merge Compose. Với cùng key của mapping `environment`, cấu hình được merge/override theo semantics của Compose; một biến ở file staging có thể ghi đè cấu hình base, dù file base trông “rất rõ ràng”.

### 10.1. Ví dụ base và override

`compose.yaml`:

~~~yaml
services:
  api:
    image: alpine:3.21
    environment:
      APP_MODE: production
      LOG_LEVEL: info
    command: ["sh", "-c", "env | grep -E '^(APP_MODE|LOG_LEVEL)='"]
~~~

`compose.staging.yaml`:

~~~yaml
services:
  api:
    environment:
      APP_MODE: staging
~~~

Chạy:

~~~bash
docker compose -f compose.yaml -f compose.staging.yaml config
~~~

Giá trị cuối dự kiến `APP_MODE=staging`, còn `LOG_LEVEL=info` được giữ nếu không có override khác.

### 10.2. Nội suy xảy ra trước khi merge ở từng file

Một chi tiết quan trọng: Compose có thể áp dụng **interpolation cho từng file trước khi merge**. Vì vậy, một biểu thức `${VAR}` trong file base có thể đã được resolve từ shell/`.env` trước khi file override được merge vào.

Điều này có nghĩa **không thể chỉ nhìn file cuối cùng** và suy ra mọi biến đã được resolve sau khi cộng các file. Thứ tự file, nguồn interpolation và quy tắc merge cùng tham gia tạo kết quả.

Khi có nhiều `-f` hoặc `include`, đường dẫn tương đối và vị trí `.env`/`env_file` cũng cần xác minh theo cách Compose giải quyết project directory. Cách an toàn nhất là xem **model được resolve bởi đúng câu lệnh deploy**, không chỉ mở từng file để đọc bằng mắt.

### 10.3. Profile và project name

Các biến điều khiển Compose như `COMPOSE_PROFILES`, `COMPOSE_PROJECT_NAME` hoặc `COMPOSE_FILE` có thể thay đổi **service nào được kích hoạt, tên network/volume/container và những file được nạp**. Đây không phải tất cả là biến môi trường bên trong container.

Ví dụ:

~~~bash
docker compose --profile debug config
docker compose -p example-staging config
~~~

Cần kiểm tra những lựa chọn này khi một container “không chạy đúng cấu hình” hoặc một named volume khác tên xuất hiện sau deploy. **Đừng ghi lại `COMPOSE_PROJECT_NAME` như một secret; nó là cấu hình định danh dự án**, còn secret phải dùng cơ chế khác.

## 11. Build-time ARG/ENV không giống runtime env

Một biến được dùng trong **Dockerfile khi build** có thể khác giá trị được truyền vào container khi chạy Compose.

### 11.1. Dockerfile `ARG` và `ENV`

~~~dockerfile
FROM alpine:3.21
ARG BUILD_FLAVOR=standard
ENV APP_MODE=from-image
RUN printf 'build flavor=%s\n' "$BUILD_FLAVOR"
CMD ["sh", "-c", "echo APP_MODE=$APP_MODE"]
~~~

- `ARG BUILD_FLAVOR` dùng cho **build** theo phạm vi Dockerfile.
- `ENV APP_MODE` là metadata/default environment trong image, có thể tồn tại khi chạy container.
- `RUN` thực thi **trong quá trình build**, không phải mỗi lần start container.
- Một runtime override `environment: APP_MODE: production` không tự chạy lại `RUN` hoặc biên dịch image.

Trong Compose:

~~~yaml
services:
  api:
    build:
      context: .
      args:
        BUILD_FLAVOR: "${BUILD_FLAVOR:-standard}"
    environment:
      APP_MODE: production
~~~

Compose nội suy `BUILD_FLAVOR` để gửi cho BuildKit/build, còn `APP_MODE` được cung cấp ở runtime. Nếu thay `BUILD_FLAVOR`, có thể cần build lại image; nếu thay `APP_MODE`, cần recreate container để nhận môi trường mới.

### 11.2. Không đưa password/token qua `ARG` hoặc `ENV`

`ARG` và `ENV` không phải kho bí mật. Giá trị có thể xuất hiện trong build history, image metadata, provenance/attestation, logs hoặc container inspect tùy đường sử dụng. **Đừng đưa secret vào Dockerfile ARG/ENV chỉ vì tiện nội suy**.

Khi build bằng BuildKit và cần secret tạm cho tải dependency, dùng **secret mount** phù hợp. Khi ứng dụng chạy với Docker Compose, ưu tiên **Compose secrets** hoặc giải pháp secret manager thích hợp thay vì file `.env` chứa mật khẩu được đưa vào environment.

## 12. Rủi ro bảo mật của biến môi trường và cách giảm thiểu

### 12.1. Vì sao dùng `.env` cho secret không tự an toàn?

Ngay cả khi `.env` được liệt kê trong `.gitignore`, secret có thể bị lộ qua:

- Terminal history hoặc CI log nếu in lệnh/value.
- `docker compose config` hoặc `config --environment` trong quá trình debug.
- Container metadata như `docker inspect .Config.Env`, khi value thực sự được truyền vào runtime environment.
- Crash dump, error output, tool support bundle hoặc script vô tình in `env`.
- File backup/log trên host hoặc cấu hình CI lưu bí mật.
- Quyền truy cập Docker API trên host: người có quyền cao có thể đọc cấu hình và file mount.

**Không gửi output `docker compose config` hoặc `docker inspect` chứa token/password vào ticket công khai.** Nếu nghi bí mật đã lộ, thu hồi/rotate token theo quy trình bảo mật.

### 12.2. Sử dụng Compose secrets khi phù hợp

Ví dụ cấu hình định hướng cho một ứng dụng hỗ trợ đọc password từ file:

~~~yaml
services:
  api:
    image: your-application-image:version
    secrets:
      - db_password
    environment:
      DB_PASSWORD_FILE: /run/secrets/db_password

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

Trong ví dụ này:

- `DB_PASSWORD_FILE` chỉ chứa **đường dẫn đến file secret**, không chứa password.
- Docker Compose cấp secret cho service tại đường dẫn phù hợp, thường dưới `/run/secrets`.
- App phải **có khả năng đọc file** và dùng giá trị trong đó; Docker không tự khiến mọi ứng dụng hiểu biến `DB_PASSWORD_FILE`.
- File nguồn `./secrets/db_password.txt` trên host vẫn cần quyền truy cập, quy trình cấp phát và bảo vệ riêng; Compose secrets ở local không tự biến host file thành một hệ thống quản lý khóa bí mật hoàn chỉnh.

Trong hạ tầng production, cân nhắc tích hợp secret store/vault có cấp quyền tối thiểu, rotate và audit. Không trộn tên file mô phỏng vào cấu hình thật nếu không có secret được cấp phát phù hợp.

### 12.3. Quy tắc an toàn cho configuration

- Dùng `.env.example` chứa placeholder **không nhạy cảm** để mô tả biến bắt buộc.
- Tách file cấu hình của dev/staging/prod và quản lý người được phép sửa.
- Với biến bắt buộc, dùng `${VAR:?error}` để thất bại sớm khi thiếu/rỗng.
- Không để `APP_MODE=development` thành fallback production nếu thiếu biến.
- Không truyền shell environment nguyên khối vào mọi service chỉ vì tiện.
- Dùng version/tag/digest có chủ đích, kiểm tra artifact được deploy.
- Tránh log mọi biến môi trường của container ở hệ thống thật.
- Luôn kiểm chứng Compose model ngay trước deployment bằng **cùng tập `-f`, `--env-file`, profile và context**.

## 13. Nguy cơ ghi đè ngoài ý muốn: sáu tình huống điển hình

| Tình huống | Vì sao xảy ra? | Dấu hiệu và cách xử lý |
|---|---|---|
| Shell `TAG=latest` thắng file `.env` `TAG=1.8.0` | Shell có ưu tiên cao hơn nguồn file interpolation | `docker compose config --environment` và `config`; làm sạch shell hoặc đặt env job có chủ đích |
| `environment: APP_MODE: dev` thắng `env_file` `APP_MODE=prod` | `environment` cao hơn `env_file` | Xem resolved model, xóa/đổi override không mong muốn |
| File `env_file` thứ hai ghi đè key của file đầu | Danh sách được xử lý theo thứ tự; file sau thắng | Kiểm tra thứ tự file và các key trùng |
| `environment: TOKEN: ""` thay thế giá trị từ `env_file` | Chuỗi rỗng vẫn là override có hiệu lực | Phân biệt empty/unset, không đưa token qua env |
| `${VAR}` thiếu nguồn và biến thành empty | Không có required/default, chỉ warning | Dùng `${VAR:?error}`, kiểm tra config trước deploy |
| File Compose staging override production | Merge nhiều `-f` thay đổi model | Xem lệnh `-f` thực tế, chạy `docker compose ... config` |
| Image `ENV` không còn hiệu lực như dự kiến | Runtime `environment`/`env_file` cao hơn | Inspect model + container env an toàn |
| `--env-file` được tưởng là `env_file` | Nhầm interpolation với runtime env | Thử lab B; truyền biến rõ qua service |
| Docker Compose `run -e` khác `up` | `run -e` chỉ tác động một one-off container | Không dùng kết quả `run -e` làm chứng cứ `up` chạy cùng env |
| Thay `.env` rồi chỉ restart | Container hiện tại giữ environment khi được tạo | Recreate service, kiểm tra version và giá trị thực |
| Thư mục/project khác làm nạp `.env` khác | `--project-directory`/`-f`/`COMPOSE_FILE` thay nguồn | Xác minh project directory và exact CLI args |
| Giá trị thật bị lưu vào CI log khi debug | `config --environment`/`inspect` in secret | Masking/secret store, hạn chế output và rotate khi lộ |

### 13.1. Một mô hình tư duy hữu ích

Khi thấy biến `X` sai giá trị, hỏi theo thứ tự:

1. **X được dùng ở đâu?** `image: ...${X}`, `ports`, `build.args` hay `environment/env_file` trong container?
2. **Nếu là interpolation:** shell có `X` không? `--env-file` nào được truyền? `.env` nào được Compose nạp?
3. **Nếu là container env:** có `run -e X` không? `environment` có key `X` không? Giá trị literal, interpolated, empty hay unset?
4. **Nếu lấy từ `env_file`:** bao nhiêu file, thứ tự thế nào, file sau có ghi đè không?
5. **Nếu lấy từ image:** `Dockerfile ENV` có thực sự là nguồn cuối không, hay bị Compose override?
6. **Sau khi thay nguồn, container có được recreate không?** Restart không nạp lại environment của container đã tạo.

Mô hình này tránh việc sửa ngẫu nhiên tất cả file cho đến khi giá trị “tự nhiên đúng”.

## 14. Kiểm tra trước và sau triển khai

### 14.1. Kiểm tra model mà không tạo container

Trong thư mục project và với đúng nguồn env:

~~~bash
docker compose config --quiet
docker compose config
docker compose config --environment
~~~

Khi deploy thật dùng nhiều file:

~~~bash
docker compose \
  --env-file ./config/interp-prod.env \
  -f compose.yaml \
  -f compose.prod.yaml \
  config --quiet
~~~

Dùng **cùng** tập tùy chọn trong lệnh kiểm tra và lệnh triển khai. Nếu CI deploy dùng `--env-file` khác với lệnh local test, kết quả test không đại diện cho thực tế.

### 14.2. Kiểm tra container đã được tạo

Trên môi trường lab **không chứa bí mật**, có thể quan sát biến:

~~~bash
docker compose run --rm demo
~~~

Trong môi trường thật, đừng chạy `env` in toàn bộ vì có thể lộ credential. Để kiểm tra một key **không nhạy cảm** và biết chắc app hỗ trợ debug:

~~~bash
docker compose exec api sh -c 'printf "APP_MODE=%s\n" "$APP_MODE"'
~~~

`docker compose exec` yêu cầu service `api` đang chạy và image có `sh`; image distroless có thể không có shell. Khi giá trị chứa thông tin nhạy cảm, không in nó; kiểm tra chỉ báo trạng thái hoặc logs được thiết kế để không tiết lộ nội dung.

Có thể dùng `docker inspect` để xem `Config.Env`, nhưng điều này **cũng có thể chứa secrets** và không nên copy toàn bộ output sang log/ticket công khai.

### 14.3. Restart không nạp lại tất cả biến đã đổi

Một container được tạo từ môi trường tại thời điểm tạo container. Việc chỉnh `.env` hay `env_file` trên host **không tự thay environment của container đang chạy**.

- `docker compose restart`: restart container hiện tại, **không bảo đảm nạp lại Compose configuration/environment mới**.
- `docker compose up -d`: có thể recreate khi Compose nhận diện thay đổi service config/image phù hợp.
- Khi cần chắc chắn dùng cấu hình mới, kiểm tra rendered config, lên kế hoạch recreate và xác nhận container sau rollout; tránh `--force-recreate` tùy tiện trên hệ thống cần zero-downtime.

Container có writable layer riêng, named volume và network state. Việc recreate có thể ảnh hưởng dữ liệu nằm trong writable layer; hãy xác nhận ứng dụng dùng volume/database bền vững và có kế hoạch graceful shutdown/healthcheck trước khi thay.

### 14.4. Không đồng nhất `config --environment` và runtime inspection

| Công cụ | Giúp xác minh | Không tự chứng minh |
|---|---|---|
| `docker compose config --environment` | Những giá trị Compose dùng để nội suy | Tất cả key thực sự đi vào mọi container |
| `docker compose config` | Model service sau nội suy/merge, thường cả env được resolve | Process đã được recreate, app đã đọc biến |
| `docker compose run --rm demo` | Runtime của one-off container theo Compose, có thể có `-e` riêng | Container service do `up` trước đó nhận cùng override |
| `docker compose exec api ...` | Giá trị tiến trình/shell nhìn trong container đang chạy | Biến đó đã được app parse và áp dụng đúng nghiệp vụ |
| `docker inspect CONTAINER` | Cấu hình Docker lưu lúc tạo container | Mọi secret đều an toàn khi in ra; app chắc chắn khỏe |
| Healthcheck/log/metrics | Khả năng vận hành của app | Compose source cụ thể nào đã ghi đè giá trị |

## 15. Quy trình CI/CD để tránh phát hành nhầm môi trường

### 15.1. Tách config build, config deploy và runtime secret

Một quy trình hợp lý:

~~~mermaid
flowchart LR
    SRC["Source + Dockerfile"] --> BUILD["Build/test image"]
    BUILD --> REG["Registry: tag/digest"]
    CONFIG["Compose files + env xác định rõ"] --> VALIDATE["Validate exact rendered model"]
    REG --> DEPLOY["Deploy image"]
    VALIDATE --> DEPLOY
    SECRET["Secret manager<br/>quyền tối thiểu"] --> DEPLOY
    DEPLOY --> VERIFY["Check image ID, health, logs<br/>và giá trị không nhạy cảm"]
    VERIFY --> ROLLBACK{"Đạt yêu cầu?"}
    ROLLBACK -->|"Có"| KEEP["Giữ release"]
    ROLLBACK -->|"Không"| RESTORE["Rollback có kiểm soát"]
~~~

### 15.2. Những điểm cần chặn trước deploy production

- Biến **bắt buộc** phải non-empty, dùng `${VAR:?message}` thay vì silently empty.
- Môi trường CI/job không có biến development vô tình vượt lên trên file production.
- Danh sách `--env-file` và `-f` được cố định trong pipeline, không phụ thuộc cwd tình cờ.
- Tên project/network/volume không bị thay ngoài ý muốn bởi `COMPOSE_PROJECT_NAME` hay project directory.
- Các service chỉ nhận những biến thật sự cần, không truyền mọi secret đến mọi container.
- Tag/digest được xác minh: biến nội suy không trỏ nhầm `latest` hay image thử nghiệm.
- `docker compose config` được đánh giá **trong vùng bảo mật**, không in secret.
- Rollout có healthcheck, graceful shutdown và khả năng quay lại cấu hình/image đã kiểm tra.
- Người triển khai biết **ai/cơ chế nào có quyền thay đổi biến production**.

### 15.3. Kiểm tra thay vì tin giả định

Đừng đặt tên file `prod.env` rồi coi mọi key trong đó tự có ưu tiên tuyệt đối. Một shell export `APP_MODE=debug` vẫn có thể thay đổi mọi vị trí Compose tham chiếu đến `${APP_MODE}`.

Tương tự, một file `.env` trong repo không chứng minh production container sẽ có các key ấy. Tài liệu triển khai cần ghi rõ **nguồn interpolation**, **nguồn container environment**, **thứ tự override**, và **cách kiểm chứng kết quả**.

## 16. Bài tập tổng hợp và câu hỏi tự đánh giá

**Tình huống:** đội DevOps dùng Compose triển khai ứng dụng Java API và PostgreSQL. Dockerfile khai báo `ENV LOG_LEVEL=info`. Service `api` có `env_file: [base.env, prod.env]`; `base.env` chứa `LOG_LEVEL=debug`, `prod.env` chứa `LOG_LEVEL=warn`. Tuy nhiên, `compose.yaml` còn có `environment: LOG_LEVEL: "${LOG_LEVEL:-trace}"`. File `.env` đặt `LOG_LEVEL=error`, còn CI job vô tình export `LOG_LEVEL=debug` từ bước test trước. CI chạy `docker compose --env-file ./prod-interpolation.env up -d` và thấy ứng dụng log ở mức debug. Người vận hành muốn chuyển về warn nhưng không được in password DB vào log.

### 16.1. Bài tập có hướng dẫn

| Bước | Minh chứng cần thu thập | Câu hỏi cần giải thích |
|---|---|---|
| 1 | Vẽ hai luồng interpolation và container env | `.env` khác `env_file` như thế nào? |
| 2 | Xác định `LOG_LEVEL` trong shell, `.env` và `--env-file` | Nguồn interpolation nào thắng? |
| 3 | Xác định `LOG_LEVEL` trong Dockerfile, `base.env`, `prod.env` | Nếu không có `environment`, container sẽ nhận giá trị nào? |
| 4 | Xem `environment: LOG_LEVEL: "${LOG_LEVEL:-trace}"` | Vì sao CI export có thể khiến runtime là `debug` dù prod.env là `warn`? |
| 5 | Thử `${LOG_LEVEL-trace}` và `${LOG_LEVEL:-trace}` với giá trị rỗng | Hai cú pháp khác nhau ra sao? |
| 6 | Xóa/đặt lại biến shell trong lab | Giá trị sau interpolation có thay đổi không? |
| 7 | Dùng `docker compose config --environment` | Có nên đưa output nguyên vẹn vào CI log chứa secret không? |
| 8 | Thử `docker compose run -e LOG_LEVEL=critical` | Override có tác động tới `docker compose up` đã chạy trước đó không? |
| 9 | Thêm Compose override file và render lại | Thứ tự `-f` có thể ghi đè mapping environment thế nào? |
| 10 | Thiết kế deploy an toàn và rollback | Cần recreate container, healthcheck và xác minh giá trị runtime ra sao? |

### 16.2. Tự kiểm tra nhanh

- **File `.env` có tự đưa mọi biến vào container không?** Không; đó chủ yếu là nguồn interpolation của Compose CLI.
- **`--env-file` và `env_file` có giống nhau không?** Không; một cái cấp biến nội suy cho CLI, một cái khai báo biến môi trường runtime của service.
- **Biến shell và `.env` trùng tên, khi dùng `${VAR}` nguồn nào thắng?** Shell.
- **`environment` và `env_file` cùng khai báo key, cái nào thắng?** `environment`, kể cả empty hoặc unresolved.
- **Hai file trong danh sách `env_file` cùng key, file nào thắng?** File ở vị trí sau.
- **Dockerfile `ENV` có thắng `environment` không?** Không; nó là default thấp hơn override runtime.
- **`docker compose run -e X=1` có sửa environment của container được tạo bởi `docker compose up` không?** Không; đó là one-off override của `run`.
- **`${X:-foo}` khác `${X-foo}` thế nào?** `:-` dùng default khi unset **hoặc empty**; `-` chỉ khi unset.
- **`${X:?message}` có tác dụng gì?** Chặn Compose model/deploy khi biến bắt buộc thiếu hoặc rỗng.
- **`environment: X: ""` có giữ lại giá trị từ `env_file` không?** Không, giá trị rỗng là override.
- **`environment: X:` nhưng không resolve được có dùng `env_file` làm fallback không?** Không nên giả định vậy; Compose có thể unset/remove key vì `environment` có ưu tiên.
- **`docker compose config --environment` có phải runtime env đầy đủ không?** Không; nó là các biến dùng cho interpolation.
- **Thay `.env` rồi `docker compose restart` có tự nạp lại mọi biến mới không?** Không; cần áp dụng config qua recreate khi phù hợp.
- **Có nên lưu password production trong Compose ENV và in `docker inspect` để kiểm tra không?** Không; dùng secrets và kiểm tra không tiết lộ giá trị.
- **Nếu Compose file override nằm sau, có thể làm đổi giá trị environment không?** Có, theo quy tắc merge; phải render exact model.
- **Nếu app nhận sai biến, có nên sửa ngay Dockerfile không?** Chưa; cần lần theo nguồn interpolation, `environment`, `env_file`, CLI và image theo thứ tự.

**Kết luận:** **Nguồn biến môi trường của Compose có hai lớp ưu tiên khác nhau: nguồn nội suy ra mô hình Compose và nguồn xác định environment của tiến trình container.** Shell có thể ghi đè `.env` trong nội suy; `environment` có thể ghi đè `env_file` và `ENV` trong runtime; `run -e` có ưu tiên cao cho one-off container; giá trị rỗng hoặc unset có thể tạo lỗi âm thầm. Muốn triển khai an toàn, phải quản lý đường đi của từng biến, kiểm tra rendered config trong đúng context, bảo vệ secret và recreate container có kiểm soát khi cấu hình thay đổi.

## Tài liệu tham khảo chính thức

- [Docker Docs — Environment variables precedence in Docker Compose](https://docs.docker.com/compose/how-tos/environment-variables/envvars-precedence/): thứ tự ưu tiên để xác định giá trị biến bên trong container.
- [Docker Docs — Set, use, and manage variables with interpolation](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/): cú pháp `${VAR}`, nguồn shell/`--env-file`/`.env` và cách kiểm tra nội suy.
- [Docker Docs — Set environment variables within a container](https://docs.docker.com/compose/how-tos/environment-variables/set-environment-variables/): `environment`, service `env_file`, `docker compose run -e`.
- [Docker Docs — Compose file reference: env_file and environment](https://docs.docker.com/reference/compose-file/services/): giá trị rỗng/unset, đường dẫn và nhiều file.
- [Docker Docs — Interpolation in Compose Specification](https://docs.docker.com/reference/compose-file/interpolation/): semantics interpolation, `$$` và merge.
- [Docker Docs — Best practices for environment variables](https://docs.docker.com/compose/how-tos/environment-variables/best-practices/): quản lý nguồn môi trường và bảo vệ thông tin nhạy cảm.

Các chi tiết về `env_file.required`, `env_file.format`, `config --environment` và cơ chế merge tùy phiên bản Docker Compose. Khi làm trên hệ thống thật, đối chiếu tài liệu với phiên bản đang cài và xác minh model bằng chính câu lệnh deploy sẽ được sử dụng.
