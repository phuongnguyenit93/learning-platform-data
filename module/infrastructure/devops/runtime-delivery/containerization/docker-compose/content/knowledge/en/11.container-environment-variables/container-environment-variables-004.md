# Kết hợp nhiều `env_file` và kiểm tra thứ tự ghi đè

## Mục tiêu và tình huống sử dụng

Trong chương **Biến môi trường container** của module **DEVOPS_DOCKER_COMPOSE**, một stack gồm nhiều service thường cần các nhóm cấu hình khác nhau: mặc định dùng chung, thay đổi theo môi trường dev/test, và điều chỉnh riêng trên từng máy. Nếu lặp lại toàn bộ biến ở từng service hoặc tạo một file khổng lồ, bạn dễ sửa sót, khó kiểm soát giá trị cuối cùng và khó tái tạo kết quả kiểm thử.

Docker Compose cho phép một service đọc **nhiều file biến môi trường** bằng `env_file:`. Các file được xử lý **theo thứ tự từ trên xuống dưới**; nếu một khóa xuất hiện nhiều lần, **giá trị từ file xuất hiện sau cùng thắng**. Sau đó, trường `environment:` của service vẫn có thể ghi đè giá trị đã đọc từ `env_file`.

Sau bài học, bạn có thể:

- Phân biệt `env_file:` của **service** với `--env-file` trên CLI và file `.env` dùng cho **nội suy Compose**.
- Xây dựng cấu hình nhiều tầng: `common.env` → `dev.env` → `local.env`.
- Dự đoán giá trị cuối của biến khi **trùng khóa**, khi file sau đặt biến rỗng, hoặc khi `environment:` ghi đè.
- Sử dụng `required: false` cho file tùy chọn, và biết khi nào cần `format: raw`.
- Kiểm tra cấu hình bằng `docker compose config` rồi kiểm chứng môi trường thực tế bằng `docker compose exec` hoặc `run -e`.
- Tránh lộ secrets qua file, log, đầu ra `config` và lệnh kiểm tra biến.

**Quy tắc cốt lõi:** Với các `env_file` của **cùng một service**, file nằm **sau** có ưu tiên cao hơn file trước. Nhưng `environment:` khai báo trực tiếp trên service **cao hơn toàn bộ danh sách `env_file`**, ngay cả khi giá trị ở `environment:` rỗng hoặc không được giải quyết.

## 1. Có ba cơ chế dễ bị nhầm

Xét ba đoạn cấu hình khác nhau:

~~~yaml
# Trong compose.yaml
services:
  worker:
    image: python:3.12-alpine
    env_file:
      - ./env/common.env
      - ./env/dev.env
    environment:
      APP_ROLE: worker
~~~

~~~bash
# Tùy chọn CLI: cung cấp giá trị cho Compose nội suy
docker compose --env-file .env.compose config
~~~

~~~dotenv
# File .env.compose nằm ở phía host
WEB_PORT=18093
~~~

Ý nghĩa:

| Cơ chế | Nơi khai báo | Tác dụng chính |
| --- | --- | --- |
| `services.worker.env_file:` | Trong `compose.yaml` | Đọc một hoặc nhiều file và đưa biến vào **môi trường container worker** |
| `services.worker.environment:` | Trong `compose.yaml` | Gán/ghi đè các biến môi trường **trong container worker** |
| `docker compose --env-file .env.compose` | Tùy chọn của lệnh Compose | Cung cấp biến để Compose **nội suy** biểu thức như `${WEB_PORT}` trong mô hình cấu hình |
| File `.env` mặc định | Được Compose nạp theo quy tắc thư mục/ngữ cảnh nếu không chỉ định nguồn thay thế | Chủ yếu là nguồn cho **nội suy** và cấu hình CLI |
| `docker compose run -e KEY=VALUE` | Tùy chọn lúc chạy container một lần | Ghi đè biến môi trường của **container chạy theo lệnh `run`** |

Một biến chỉ có trong file `.env` dùng cho nội suy **không tự động có mặt trong container**. Để đưa vào container, bạn phải dùng `env_file:`, `environment:` hoặc một cách truyền biến phù hợp.

Ngược lại, `env_file:` của service **không phải** cách tổng quát để nạp tất cả biến cho những trường như `ports:`, `image:` và `name:` của Compose. Khi các trường đó có `${VAR}`, hãy cung cấp biến qua shell, `.env` hoặc `--env-file` trên CLI.

### Sơ đồ hai luồng

~~~mermaid
flowchart TD
    A["Shell / .env / CLI --env-file"] --> B["Compose nội suy YAML"]
    C["compose.yaml: image, ports, environment"] --> B
    B --> D["Model Compose đã xử lý"]
    E["Service env_file:<br/>common.env → dev.env → local.env"] --> F["Hợp nhất các biến của container"]
    D --> F
    F --> G["Docker Engine tạo container<br/>với môi trường cuối"]
    G --> H["Ứng dụng tự đọc biến cần thiết"]
~~~

Trong thực tế, Compose cũng có thể nội suy **giá trị bên trong file `env_file`** theo cú pháp của nó; vì vậy các nguồn biến này có tương tác. Dù vậy, cần luôn phân biệt: **nguồn biến phục vụ phân tích cấu hình** và **danh sách biến cuối được truyền vào container** là hai câu hỏi khác nhau.

## 2. Cú pháp nhiều `env_file`: thứ tự từ trên xuống

Cấu hình tối giản:

~~~yaml
services:
  worker:
    image: alpine:3.21
    command: ["sh", "-c", "env; sleep 3600"]
    env_file:
      - ./env/common.env
      - ./env/dev.env
      - ./env/local.env
~~~

Compose đọc ba file theo thứ tự. Nếu cùng có khóa `LOG_LEVEL`:

~~~dotenv
# env/common.env
LOG_LEVEL=info
RETRY_COUNT=2
APP_MODE=base
~~~

~~~dotenv
# env/dev.env
LOG_LEVEL=debug
RETRY_COUNT=5
~~~

~~~dotenv
# env/local.env
LOG_LEVEL=trace
~~~

Giá trị cuối của container là:

| Biến | `common.env` | `dev.env` | `local.env` | Giá trị cuối |
| --- | --- | --- | --- | --- |
| `LOG_LEVEL` | `info` | `debug` | `trace` | **`trace`** |
| `RETRY_COUNT` | `2` | `5` | Không khai báo | **`5`** |
| `APP_MODE` | `base` | Không khai báo | Không khai báo | **`base`** |

**Nguyên tắc “file sau thắng” áp dụng theo từng khóa**, không có nghĩa file sau thay thế toàn bộ nội dung của file trước. Những biến chỉ có trong `common.env` vẫn tồn tại nếu file sau không khai báo lại chúng.

Cũng cần tránh viết lặp chính một khóa **nhiều lần trong một file**, vì dễ gây nhầm và không phải cách cấu hình minh bạch. Hãy để mỗi file chứa một lần khai báo cho mỗi khóa; dùng **nhiều file có thứ tự rõ ràng** khi cần ghi đè có chủ đích.

## 3. Trường `environment:` cao hơn `env_file:`

Giả sử file môi trường đã hợp nhất có `LOG_LEVEL=trace`, nhưng service khai báo:

~~~yaml
services:
  worker:
    image: alpine:3.21
    command: ["sleep", "3600"]
    env_file:
      - ./env/common.env
      - ./env/dev.env
      - ./env/local.env
    environment:
      LOG_LEVEL: "warning"
      APP_ROLE: "worker"
~~~

Kết quả cuối:

- `LOG_LEVEL=warning` vì `environment:` **ghi đè** `LOG_LEVEL=trace` từ file cuối.
- `APP_ROLE=worker` được bổ sung bởi `environment:`.
- `RETRY_COUNT=5`, `APP_MODE=base` vẫn do các `env_file` cung cấp nếu không có ghi đè khác.

### Giá trị rỗng cũng là ghi đè

~~~yaml
environment:
  LOG_LEVEL: ""
~~~

Giá trị cuối là **chuỗi rỗng**, không quay về `LOG_LEVEL=trace` từ `local.env`. Điều này hữu ích khi bạn cố ý tắt một tùy chọn, nhưng cũng là nguyên nhân gây lỗi nếu ứng dụng thực sự yêu cầu giá trị không rỗng.

### Không ghi giá trị có thể làm biến bị unset

~~~yaml
environment:
  LOG_LEVEL:
~~~

Trong dạng này, Compose cố tìm giá trị `LOG_LEVEL` ở nguồn thích hợp để giải quyết. Nếu không thể giải quyết, biến có thể bị **loại khỏi môi trường container**, ngay cả khi `env_file` có giá trị trước đó. Không xem `LOG_LEVEL:` tương đương với “không ghi đè”. Khi muốn giữ giá trị từ các file, hãy **bỏ hẳn khóa** `LOG_LEVEL` khỏi `environment:`.

Vì trường hợp này còn phụ thuộc môi trường shell/`.env`, hãy kiểm tra kết quả `docker compose config` và `docker compose exec worker ...` thay vì suy đoán.

## 4. Thứ tự ưu tiên đầy đủ trong môi trường container

Đối với các nguồn thường gặp trong Docker Compose, tài liệu Docker nêu thứ tự ưu tiên từ cao đến thấp:

1. `docker compose run -e KEY=VALUE`: ghi đè tạm thời trên **container một lần** do `run` tạo ra.
2. Giá trị đưa vào `environment:` hoặc `env_file:` **thông qua nội suy** từ shell/`.env` hoặc `--env-file`.
3. Giá trị được đặt trực tiếp ở `environment:` trong Compose file.
4. Giá trị từ `env_file:` ở cấp service (hợp nhất **từ trên xuống dưới**).
5. `ENV` được định nghĩa sẵn trong image (Dockerfile) khi không bị các nguồn trên ghi đè.

Để hiểu đúng bảng này:

- **Trong cùng một service**, hãy bắt đầu từ quy tắc thực dụng: `env_file` sau thắng file trước; `environment` thắng `env_file`.
- Vị trí thứ 2 mô tả **trường hợp giá trị được lấy bằng nội suy** từ một nguồn khác, không có nghĩa một biến chỉ tồn tại trong shell thì tự động lọt vào container.
- `run -e` chỉ tác động đến **container do lệnh `run` tạo**, không tự thay môi trường của một container đã chạy từ `docker compose up -d`.
- `ENV` trong image là nền mặc định; ghi đè bằng Compose không sửa nội dung image.

Ví dụ:

~~~yaml
services:
  worker:
    image: alpine:3.21
    command: ["sleep", "3600"]
    env_file:
      - ./env/common.env
      - ./env/dev.env
    environment:
      LOG_LEVEL: "${LOG_LEVEL_OVERRIDE:-warning}"
~~~

Nếu nguồn nội suy không có `LOG_LEVEL_OVERRIDE`, Compose dùng `warning`; nếu shell hoặc `--env-file` cấp `LOG_LEVEL_OVERRIDE=error`, container nhận `LOG_LEVEL=error`. Chú ý: `LOG_LEVEL_OVERRIDE` chỉ là **biến nguồn để nội suy**; container nhận `LOG_LEVEL` do `environment:` quyết định.

## 5. File bắt buộc và file tùy chọn: `required`

Theo mặc định, file được chỉ định trong `env_file` **phải tồn tại**. Nếu file thiếu, Compose báo lỗi; nó không tự dùng file trống.

Với Docker Compose **2.24.0 trở lên**, bạn có thể dùng cú pháp dài:

~~~yaml
services:
  worker:
    image: alpine:3.21
    command: ["sleep", "3600"]
    env_file:
      - path: ./env/common.env
        required: true
      - path: ./env/dev.env
        required: true
      - path: ./env/local.env
        required: false
~~~

Ở đây:

- `common.env` và `dev.env` là file **bắt buộc**, tương ứng hành vi mặc định `required: true`.
- `local.env` là file **tùy chọn**; nếu không tồn tại, Compose **bỏ qua mục này** và tiếp tục.
- Nếu `local.env` tồn tại, các biến trong đó được xử lý như một file ở **vị trí cuối danh sách**, nên có thể ghi đè khóa từ hai file trước.

Đây là cách làm phù hợp khi nhóm phát triển có cấu hình chung trong Git, còn mỗi người được phép tùy biến ở file local không commit. Nếu dùng Compose cũ hơn **2.24.0**, cần nâng cấp Compose hoặc tạm thời bỏ khai báo file tùy chọn trong mô hình; đừng mong `required: false` hoạt động trên mọi phiên bản.

**Đường dẫn tương đối** của `env_file:` được tính từ **thư mục chứa tệp Compose**, không nhất thiết là thư mục bạn đang đứng khi gọi lệnh. Nên tránh đường dẫn tuyệt đối phụ thuộc máy, vì Compose có thể cảnh báo và file khó mang sang CI/máy khác.

## 6. Định dạng file `env_file` và các trường hợp dễ nhầm

Một file môi trường cho service thường có mỗi dòng dạng `KEY=VALUE`:

~~~dotenv
APP_MODE=development
LOG_LEVEL=info
RETRY_COUNT=3
FEATURE_ENABLED=true
OPTIONAL_MESSAGE=
# Dòng bắt đầu bằng # là chú thích
~~~

Bảng dưới trình bày những dạng quan trọng:

| Dòng trong `env_file` | Ý nghĩa |
| --- | --- |
| `KEY=value` | Đặt `KEY` thành chuỗi `value` |
| `KEY=` | Đặt `KEY` thành **chuỗi rỗng** |
| `KEY` | Biến được xem là **unset**, không tương đương `KEY=` |
| `KEY="a b"` | Giá trị có khoảng trắng, dấu nháy được phân tích theo quy tắc Compose |
| `KEY='literal $NAME'` | Dấu nháy đơn giúp giữ nguyên giá trị literal |
| `KEY=${SOURCE:-fallback}` | Trong chế độ phân tích Compose mặc định, có thể **nội suy** từ nguồn biến thích hợp |
| `KEY=value # ghi chú` | Phần sau dấu cách và `#` là chú thích |
| `KEY=value#not-comment` | Dấu `#` liền giá trị là một phần của giá trị |

**Phân biệt rỗng và unset khi file sau ghi đè:**

~~~dotenv
# env/common.env
EMPTY_CASE=from-common
UNSET_CASE=from-common
~~~

~~~dotenv
# env/dev.env
EMPTY_CASE=
UNSET_CASE
~~~

Sau khi xử lý file sau, `EMPTY_CASE` trở thành **chuỗi rỗng**, còn `UNSET_CASE` được coi là **không được đặt**. Không dùng dòng không có `=` khi bạn muốn chuỗi rỗng có thể quan sát bằng `printenv`; hãy viết `KEY=`.

### Nội suy trong file có thể ảnh hưởng kết quả

Giả sử `dev.env` có:

~~~dotenv
LOG_LEVEL=${LOG_LEVEL_SOURCE:-debug}
~~~

Giá trị không nhất thiết là chuỗi literal `${LOG_LEVEL_SOURCE:-debug}`: Compose có thể xử lý nội suy trước khi đưa biến vào container. Nếu `LOG_LEVEL_SOURCE=warning` ở nguồn có ưu tiên phù hợp, `LOG_LEVEL` có thể thành `warning`.

Khi muốn giữ nguyên những ký tự như `$`, `${...}`, hoặc dấu nháy, hãy phân biệt **dấu nháy đơn** trong file và tùy chọn `format: raw` (phần tiếp theo). Không xem `env_file` là một file văn bản được chuyển nguyên byte trong mọi trường hợp.

## 7. `format: raw`: tránh xử lý giá trị theo quy tắc thông thường

Từ Docker Compose **2.30.0**, cú pháp dài của `env_file` hỗ trợ thuộc tính `format: raw`:

~~~yaml
services:
  worker:
    image: alpine:3.21
    command: ["sleep", "3600"]
    env_file:
      - path: ./env/literal.env
        format: raw
~~~

Ở chế độ `raw`, Compose vẫn đọc các mục `KEY=VALUE`, nhưng không cố diễn giải **giá trị** theo cơ chế nội suy thông thường. Nó có thể chuyển các giá trị có dấu `$` và dấu nháy một cách nguyên dạng hơn, hữu ích khi giá trị được một chương trình khác diễn giải sau này.

Ví dụ nội dung được chọn có chủ đích:

~~~dotenv
TEMPLATE_TEXT=${UNRESOLVED_VAR}
QUOTED_PAYLOAD="hello"
~~~

Với `format: raw`, các ký tự trong phần giá trị được giữ nguyên theo chế độ raw (bao gồm ký hiệu `$` và dấu nháy), thay vì được Compose nội suy/tách dấu nháy như chế độ mặc định.

**Cần lưu ý:**

- `format: raw` **không phải mã hóa**, và không phải cách quản lý secrets.
- Nó áp dụng cho **file được khai báo**, không tự biến toàn bộ file Compose thành chế độ raw.
- Máy sử dụng Compose cũ hơn **2.30.0** cần nâng cấp hoặc dùng cách biểu diễn tương thích.
- Kiểm tra bằng `docker compose config` và môi trường trong container để bảo đảm ứng dụng nhận đúng giá trị literal mong muốn.

## 8. Lab: theo dõi ghi đè từng tầng với Python worker và Redis

Lab này sử dụng một Compose stack có:

- **`worker`** chạy Python, in ra **chỉ các biến mẫu không nhạy cảm** rồi giữ tiến trình hoạt động để quan sát bằng `exec`.
- **`cache`** chạy Redis có healthcheck; `worker` được điều phối khởi động sau khi Redis healthy.
- Ba file **`common.env` → `dev.env` → `local.env`** của service `worker`, trong đó `local.env` là tùy chọn.
- Named volume Redis để giữ dữ liệu giữa các lần tạo lại container.

**Điều kiện:** Docker Engine/Desktop đang chạy, `docker compose version` cho biết **Compose 2.24.0 trở lên** để dùng `required: false`, có thể tải image lần đầu. Tạo một thư mục lab riêng để không ảnh hưởng stack khác. Các file hướng dẫn dưới đây do bạn tự tạo trong thư mục lab, không chứa mật khẩu thật.

### Bước 1: Chuẩn bị cấu trúc file

~~~text
env-layer-lab/
├── compose.yaml
└── env/
    ├── common.env
    └── dev.env
    # local.env chưa tồn tại ở giai đoạn đầu
~~~

Tạo file `env/common.env`:

~~~dotenv
APP_MODE=development
LOG_LEVEL=info
RETRY_COUNT=2
SHARED_FLAG=common
EMPTY_CASE=from-common
UNCHANGED_FROM_COMMON=yes
~~~

Tạo file `env/dev.env`:

~~~dotenv
LOG_LEVEL=debug
RETRY_COUNT=5
EMPTY_CASE=
NEW_KEY=from-dev
~~~

**Chưa tạo** `env/local.env`. Mục đích là kiểm tra cách Compose xử lý `required: false` và thứ tự hai file đầu tiên.

### Bước 2: Tạo `compose.yaml`

~~~yaml
name: env-layer-lab

services:
  worker:
    image: python:3.12-alpine
    env_file:
      - path: ./env/common.env
        required: true
      - path: ./env/dev.env
        required: true
      - path: ./env/local.env
        required: false
    environment:
      APP_ROLE: "worker"
      CACHE_HOST: "cache"
    depends_on:
      cache:
        condition: service_healthy
    command:
      - python
      - -u
      - -c
      - |
        import os
        import time

        keys = (
            "APP_MODE", "LOG_LEVEL", "RETRY_COUNT",
            "SHARED_FLAG", "EMPTY_CASE",
            "UNCHANGED_FROM_COMMON", "NEW_KEY", "ONLY_LOCAL",
            "APP_ROLE", "CACHE_HOST"
        )
        for key in keys:
            if key in os.environ:
                print(f"{key}={os.environ[key]!r}", flush=True)
            else:
                print(f"{key}=<UNSET>", flush=True)
        time.sleep(3600)

  cache:
    image: redis:7-alpine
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

`worker` chỉ **in và giữ tiến trình**, chưa kết nối Redis dù có `CACHE_HOST=cache`. `depends_on` và healthcheck chỉ minh họa điều phối khởi động. Đây là điểm khác nhau giữa **Compose cấp cấu hình** và **ứng dụng tự sử dụng cấu hình**.

### Bước 3: Kiểm tra khi chỉ có `common.env` và `dev.env`

Trong thư mục chứa `compose.yaml`, chạy:

~~~bash
docker compose config --quiet
docker compose config
docker compose config --services
~~~

`config --quiet` kiểm tra tính hợp lệ. `docker compose config` mặc định có thể **giải quyết các biến của service `env_file`** thành môi trường service cuối cùng. Nếu muốn xem mô hình mà chưa giải quyết `env_file` của service:

~~~bash
docker compose config --no-env-resolution
~~~

Kết quả dự kiến của `worker`:

| Biến | Kết quả | Nguồn thắng |
| --- | --- | --- |
| `APP_MODE` | `development` | `common.env` |
| `LOG_LEVEL` | `debug` | `dev.env` ghi đè `info` |
| `RETRY_COUNT` | `5` | `dev.env` ghi đè `2` |
| `SHARED_FLAG` | `common` | `common.env` |
| `EMPTY_CASE` | Chuỗi rỗng | `dev.env` ghi đè `from-common` bằng `KEY=` |
| `UNCHANGED_FROM_COMMON` | `yes` | Chỉ có trong `common.env` |
| `NEW_KEY` | `from-dev` | Chỉ có trong `dev.env` |
| `ONLY_LOCAL` | Không được đặt | `local.env` chưa tồn tại |
| `APP_ROLE` | `worker` | `environment:` |
| `CACHE_HOST` | `cache` | `environment:` |

Việc **không có `local.env`** không làm `config` lỗi vì mục này được khai báo `required: false`.

### Bước 4: Khởi động và xác minh trong container

~~~bash
docker compose up -d
docker compose ps
docker compose logs --tail=30 worker
docker compose exec worker python -c "import os; print(repr(os.getenv('LOG_LEVEL')))"
docker compose exec worker python -c "import os; print(repr(os.getenv('EMPTY_CASE')))"
docker compose exec cache redis-cli PING
~~~

Kết quả kỳ vọng:

- Log `worker` có `LOG_LEVEL='debug'`, `RETRY_COUNT='5'` và `EMPTY_CASE=''`.
- `os.getenv('LOG_LEVEL')` cho `'debug'`.
- `os.getenv('EMPTY_CASE')` cho `''` (chuỗi rỗng), **không phải `None`**.
- Redis trả `PONG`.

Việc in `repr` ở lab giúp nhận diện **chuỗi rỗng** rõ hơn so với `printenv`, vốn chỉ in một dòng trống. Chỉ dùng cách in giá trị khi đang kiểm thử những biến **không nhạy cảm**.

### Bước 5: Thêm `local.env` để thay thứ tự ưu tiên

Tạo file `env/local.env`:

~~~dotenv
LOG_LEVEL=trace
SHARED_FLAG=local
ONLY_LOCAL=enabled
~~~

Không sửa `compose.yaml`. Chạy:

~~~bash
docker compose config
docker compose up -d --force-recreate worker
docker compose logs --tail=30 worker
docker compose exec worker python -c "import os; print(repr(os.getenv('LOG_LEVEL')))"
~~~

Vì `local.env` đứng **cuối** danh sách:

- `LOG_LEVEL` đổi từ `debug` thành `trace`.
- `SHARED_FLAG` đổi từ `common` thành `local`.
- `ONLY_LOCAL` mới xuất hiện với `enabled`.
- `RETRY_COUNT` vẫn bằng `5`; file local không có khóa này.

`--force-recreate worker` giúp chắc chắn container `worker` mới nhận bộ biến đã thay đổi. Chỉ sửa file env rồi chạy `docker compose restart` hoặc `start` **không phải cách đáng tin để cập nhật môi trường của container đã được tạo**: environment được thiết lập khi tạo container.

### Bước 6: Ghi đè bằng `environment:` ở cấp service

Giữ nguyên ba file env, sửa **chỉ** phần `environment:` của `worker` thành:

~~~yaml
environment:
  APP_ROLE: "worker"
  CACHE_HOST: "cache"
  LOG_LEVEL: "warning"
~~~

Kiểm tra và tạo lại:

~~~bash
docker compose config
docker compose up -d --force-recreate worker
docker compose exec worker python -c "import os; print(repr(os.getenv('LOG_LEVEL')))"
~~~

Giá trị dự kiến là `'warning'`, **không phải `'trace'`**. `environment:` của service có ưu tiên cao hơn `env_file` dù file local được đặt ở cuối.

Tiếp tục thử thay dòng `LOG_LEVEL: "warning"` thành `LOG_LEVEL: ""`, rồi `config` và `up -d --force-recreate worker`. Kết quả là **chuỗi rỗng**, không quay về `trace`. Khi xong phép thử, có thể trả lại `LOG_LEVEL: "warning"`.

### Bước 7: `docker compose run -e` ghi đè cho một lần chạy

Với phần `environment:` hiện đặt `LOG_LEVEL: "warning"`, chạy một container một lần:

~~~bash
docker compose run --rm --no-deps -e LOG_LEVEL=cli worker python -c "import os; print(os.getenv('LOG_LEVEL'))"
~~~

Kết quả dự kiến là `cli`. `--rm` xóa container một lần sau khi lệnh hoàn tất; `--no-deps` tránh khởi động thêm dependency cho phép thử này.

Kiểm tra **container `worker` đang chạy từ `up -d`**:

~~~bash
docker compose exec worker python -c "import os; print(os.getenv('LOG_LEVEL'))"
~~~

Giá trị vẫn là `warning` (hoặc `''` nếu bạn chưa khôi phục thử nghiệm rỗng). Lệnh `run -e` **không thay đổi environment của container hiện có**.

### Bước 8: Kiểm tra dữ liệu volume và dọn lab

Có thể ghi một khóa Redis kiểm thử:

~~~bash
docker compose exec cache redis-cli SET lesson_env_file "layered"
docker compose exec cache redis-cli GET lesson_env_file
~~~

Cuối cùng:

~~~bash
docker compose down
~~~

`down` gỡ container và network của project nhưng **giữ named volume** `cache_data` theo mặc định. Nếu đây thực sự là môi trường lab, xác nhận không còn cần dữ liệu rồi mới chạy:

~~~bash
docker compose down -v
~~~

`-v` có thể xóa named volume và dữ liệu trong đó. **Thứ tự `env_file` không thay đổi quy tắc bảo toàn volume**; đó là hai phần độc lập của Compose.

## 9. Kiểm tra theo đúng tầng: tránh đọc sai đầu ra

Khi cần giải thích vì sao một biến nhận giá trị bất ngờ, hãy xác định mình đang kiểm tra tầng nào:

| Lệnh | Kiểm tra điều gì? | Không chứng minh điều gì? |
| --- | --- | --- |
| `docker compose config` | Cấu hình sau xử lý Compose, gồm các giá trị env file được giải quyết theo mặc định | Không chứng minh container hiện tại đã được tạo lại |
| `docker compose config --no-env-resolution` | Mô hình trước khi giải quyết các `env_file` của service | Không cho thấy toàn bộ môi trường cuối cùng |
| `docker compose config --environment` | Các biến Compose dùng cho **nội suy cấu hình** | Không phải danh sách đầy đủ các biến bên trong container |
| `docker compose ps` | Trạng thái, container và dịch vụ của project | Không hiển thị đầy đủ các giá trị biến môi trường |
| `docker compose logs worker` | Log chương trình, nếu chương trình có ghi thông tin cần kiểm tra | Không chứng minh mọi biến đều đã được ứng dụng sử dụng |
| `docker compose exec worker printenv LOG_LEVEL` | Giá trị trong **container đang chạy** | Không chứng minh ứng dụng tự đọc hoặc áp dụng biến đó |
| `docker compose run --rm -e ...` | Môi trường của **container dùng một lần**, có override riêng | Không thay đổi container đã chạy trước đó |
| `docker inspect` | Cấu hình runtime của container; có thể chứa env | Không phải nơi an toàn để xuất/chia sẻ secrets |

**Cảnh báo:** `config`, `inspect`, `printenv` và log có thể làm lộ nội dung biến. Khi xử lý dữ liệu thật, chỉ kiểm tra **tên khóa**, trạng thái có/không hoặc giá trị đã che; tránh chia sẻ output thô.

## 10. Thực tiễn cho dev, CI và kiểm thử tích hợp

Một quy ước dễ quản lý:

~~~text
env/
  common.env      # Cấu hình không nhạy cảm dùng chung
  development.env # Ghi đè theo môi trường
  test.env        # Ghi đè cho kiểm thử tích hợp
  local.env       # Cá nhân, tùy chọn và không commit nếu có thông tin nội bộ
~~~

Mẫu service:

~~~yaml
services:
  worker:
    image: python:3.12-alpine
    command: ["sleep", "3600"]
    env_file:
      - path: ./env/common.env
      - path: ./env/development.env
      - path: ./env/local.env
        required: false
    environment:
      APP_ROLE: worker
~~~

Áp dụng các nguyên tắc:

1. **Tạo một thứ tự cố định và có lý do:** `common` → môi trường cụ thể → điều chỉnh local. Không đặt file ưu tiên thấp ở cuối.
2. **Mỗi khóa có chủ sở hữu rõ ràng:** ví dụ `LOG_LEVEL` có thể ghi đè theo môi trường, còn `DATABASE_HOST` có thể phải được kiểm soát cẩn thận.
3. **Tránh ghi lặp trong file:** giữ một khai báo cho mỗi khóa trong từng file.
4. **Fail fast khi file cần thiết bị thiếu:** dùng mặc định `required: true`; chỉ đánh dấu `required: false` cho file thực sự tùy chọn.
5. **Kiểm tra trên CI:** chạy `docker compose config --quiet` và xác minh một tập biến **không nhạy cảm** đã nhận đúng giá trị trước khi kiểm thử.
6. **Tạo lại container khi thay env:** `docker compose up -d` để áp dụng cấu hình mới; có thể dùng `--force-recreate` nếu cần chắc chắn tạo mới. `restart` không cập nhật env của container đã tạo.
7. **Không dùng `env_file` làm secret store:** biến môi trường có thể xuất hiện trong inspect, log, crash report. Dùng Compose `secrets` và quản lý credential thích hợp khi có mật khẩu hoặc token thật.
8. **Tài liệu hóa cách khởi động:** ghi rõ `-p`, `-f`, profile, file env dùng cho nội suy và các file `env_file` của từng service; không dựa vào trạng thái shell ngoài dự kiến.

**Quan trọng với dữ liệu bền vững:** việc thay biến môi trường có thể làm ứng dụng **đổi nơi kết nối database hoặc ghi dữ liệu**. Dù Compose không xóa volume, ứng dụng có thể khởi tạo dữ liệu mới hoặc truy cập sai backend nếu một biến như `DB_HOST` hay `DATA_DIR` bị ghi đè. Vì vậy nên kiểm thử cả hành vi ứng dụng, healthcheck và dữ liệu sau khi đổi file env.

## 11. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Biến trong container không giống `common.env` | Có file `env_file` phía sau ghi đè | Đọc từ trên xuống; tra cùng khóa ở mọi file |
| Có `LOG_LEVEL=trace` trong local nhưng container là `warning` | `environment:` ghi đè giá trị file | Kiểm tra cả `environment:` và `env_file:` |
| File local thiếu làm `config` lỗi | Không khai báo `required: false` hoặc Compose quá cũ | Nâng Compose 2.24+ hoặc bỏ mục tùy chọn |
| `env_file` trỏ `./env/dev.env` nhưng báo không thấy | Nhầm đường dẫn tương đối với thư mục chạy CLI | Xác định đường dẫn từ **thư mục chứa Compose file** |
| Biến trong `.env` CLI không thấy ở container | `.env` được dùng để nội suy, chưa được cấp vào container | Thêm service `env_file` hoặc `environment` |
| `docker compose config --environment` không liệt kê biến từ service env file | Đang xem nguồn nội suy Compose, không phải tất cả env container | Dùng `config` và `exec` để đối chiếu |
| File sau viết `KEY=` và ứng dụng nhận chuỗi rỗng | File sau ghi đè bằng rỗng | Xem lại ý định; bỏ khóa khỏi file sau nếu muốn giữ giá trị trước |
| File sau viết `KEY` không có `=`, biến mất | Dòng không có giá trị được hiểu là unset | Dùng `KEY=` nếu cần giữ biến với chuỗi rỗng |
| Thay file env nhưng `exec` vẫn thấy giá trị cũ | Container hiện tại chưa được tạo lại | Dùng `up -d --force-recreate worker` khi muốn xác minh chắc chắn |
| Có dấu `$` trong giá trị nhưng bị thay | Compose nội suy giá trị file theo chế độ thường | Dùng dấu nháy đơn phù hợp hoặc `format: raw` (Compose 2.30+) |
| Có dấu nháy trong payload và ứng dụng nhận khác | Quy tắc parse file bỏ/giải nghĩa dấu nháy | Kiểm tra cách quote; cân nhắc `format: raw` |
| `run -e` in giá trị mới nhưng `exec` vẫn in giá trị cũ | `run` tạo container một lần độc lập | Hiểu đúng phạm vi; sửa service config và tạo lại để đổi container chính |
| Bản dev dùng đúng biến nhưng CI dùng giá trị khác | File/biến shell hoặc tổ hợp `-f` khác nhau | Ghi nhận đầu vào của từng job; kiểm tra `config` trong CI |
| Giá trị token xuất hiện trong log hoặc `inspect` | Dùng env variable cho secret và in thẳng output | Thu hồi token nếu đã lộ; chuyển sang cơ chế secrets và giới hạn quyền xem |

## 12. Tự kiểm tra kiến thức

**Câu 1.** File `base.env` có `TIMEOUT=10`, file `test.env` ở dưới có `TIMEOUT=30`. Nếu không có override khác, container nhận bao nhiêu?  
**Đáp án:** `30`, vì file xuất hiện sau thắng với khóa trùng.

**Câu 2.** File `local.env` ở cuối chỉ có `LOG_LEVEL=trace`. Nó có làm mất `TIMEOUT=30` từ file trước không?  
**Đáp án:** Không. Các khóa không khai báo lại được giữ nguyên.

**Câu 3.** `env_file` cuối cho `LOG_LEVEL=trace`, nhưng `environment: {LOG_LEVEL: "warning"}`. Giá trị cuối là gì?  
**Đáp án:** `warning`, vì `environment:` cao hơn mọi `env_file`.

**Câu 4.** Nếu `environment:` đặt `LOG_LEVEL: ""`, giá trị có tự quay về `trace` không?  
**Đáp án:** Không, nó trở thành chuỗi rỗng.

**Câu 5.** `OPTIONAL_FLAG=` và `OPTIONAL_FLAG` khác nhau như thế nào trong file env?  
**Đáp án:** Dạng có `=` đặt chuỗi rỗng, dạng không có `=` khiến biến unset.

**Câu 6.** File `.env.compose` cấp `WEB_PORT=18093` qua `docker compose --env-file .env.compose`. Biến đó có tự xuất hiện trong `worker` không?  
**Đáp án:** Không. Nó là nguồn cho nội suy Compose; cần service `environment` hoặc `env_file` để đưa vào container.

**Câu 7.** `required: false` giải quyết vấn đề gì và cần phiên bản Compose nào?  
**Đáp án:** Bỏ qua file `env_file` tùy chọn không tồn tại; cần Docker Compose 2.24.0 trở lên.

**Câu 8.** Vì sao sửa `dev.env` rồi chỉ chạy `docker compose restart worker` có thể không cập nhật biến?  
**Đáp án:** Môi trường của container được thiết lập khi tạo container. Cần `up` để tạo lại hoặc `up --force-recreate` khi muốn chắc chắn.

**Câu 9.** Dùng `format: raw` giúp gì? Nó có mã hóa giá trị không?  
**Đáp án:** Giúp giữ giá trị file dưới dạng raw, tránh Compose nội suy/phân tích các ký tự như `$` và dấu nháy; **không mã hóa**, không thay thế secrets.

**Câu 10.** Lệnh nào chứng minh giá trị đã vào **container đang chạy**, thay vì chỉ được Compose giải quyết trên giấy?  
**Đáp án:** `docker compose exec worker printenv TEN_BIEN` hoặc lệnh kiểm tra môi trường an toàn tương tự. Để phân biệt chuỗi rỗng với unset, có thể dùng Python `os.environ` và `repr` với biến không nhạy cảm.

**Kết luận:** Khi có nhiều `env_file`, hãy kiểm tra theo trình tự **file trên → file dưới → `environment` → override tạm thời của `run -e`**. Dùng `docker compose config` để kiểm tra mô hình và `exec` để xác minh môi trường của container thực tế; đừng đồng nhất hai tầng này.

## Tài liệu tham khảo

- Docker Docs — [Compose container specification: `env_file` và `environment`](https://docs.docker.com/reference/compose-file/container-spec/): thứ tự ghi đè, đường dẫn tương đối, giá trị rỗng/unset, `required` và `format: raw`.
- Docker Docs — [Set environment variables within your container](https://docs.docker.com/compose/how-tos/environment-variables/set-environment-variables/): nhiều `env_file`, ưu tiên `environment:`, `run -e` và giới hạn bảo mật.
- Docker Docs — [Environment variables precedence](https://docs.docker.com/compose/how-tos/environment-variables/envvars-precedence/): thứ tự các nguồn biến trong môi trường container.
- Docker Docs — [Variable interpolation](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/): `.env`, `--env-file`, cú pháp nội suy và nguồn giá trị.
- Docker Docs — [`docker compose config`](https://docs.docker.com/reference/cli/docker/compose/config/): `--environment`, `--no-env-resolution`, kiểm tra mô hình sau xử lý.
- Docker Docs — [Use secrets in Compose](https://docs.docker.com/compose/how-tos/use-secrets/): phương thức quản lý bí mật thay vì đưa credential trực tiếp vào env file.
