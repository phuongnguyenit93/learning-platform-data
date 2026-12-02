# Tránh hiểu nhầm .env tự động đưa mọi biến vào container

Trong chương **Nội suy cấu hình**, một lỗi rất dễ gặp khi dùng Docker Compose là nghĩ rằng: “Tôi đặt biến trong file `.env` rồi, vậy tiến trình bên trong mọi container sẽ đọc được biến ấy.” Thực tế, **`.env` chủ yếu là nguồn giá trị để Compose nội suy file cấu hình**. Những biến có trong `.env` **không tự động được đưa vào môi trường của từng container**.

Để container nhận một biến, cần chỉ rõ biến đó qua `services.<service>.environment`, `services.<service>.env_file`, giá trị `ENV` sẵn có từ image hoặc một cơ chế runtime phù hợp. Nhầm lẫn giữa hai bước này dễ dẫn đến trường hợp `docker compose config` đã hiện đúng giá trị, nhưng `docker compose exec` lại không thấy; hoặc sửa `.env` xong mà container vẫn giữ cổng và giá trị cũ.

Bài học dùng một stack phát triển/kiểm thử gồm **Nginx + PostgreSQL** để phân biệt nguồn nội suy, cấu hình runtime và biến trong container. Ví dụ cũng có network, named volume, secret file, healthcheck và quan hệ phụ thuộc, giúp đặt bài toán biến môi trường vào đúng ngữ cảnh vận hành ứng dụng nhiều container.

## 1. Hai bước riêng biệt: Compose nội suy rồi Docker tạo container

Hãy phân biệt hai câu hỏi:

1. **Compose dùng giá trị nào để đọc `compose.yaml`?** Các biến từ môi trường shell, `.env` hoặc nguồn được chọn bằng `--env-file` có thể thay biểu thức như `${WEB_PORT:-8080}` thành một giá trị cụ thể.
2. **Container nhận những biến nào?** Khi tạo container, Compose truyền những biến của service được khai báo rõ qua `environment`/`env_file`, kết hợp với môi trường mặc định có trong image theo quy tắc ưu tiên.

Sơ đồ khái quát:

~~~mermaid
flowchart TD
    A["Biến của shell khi chạy Compose"]
    B[".env hoặc --env-file (nguồn nội suy)"]
    Y["compose.yaml"]
    A --> I["Compose thay thế biểu thức biến trong giá trị YAML"]
    B --> I
    Y --> I
    I --> M["Mô hình Compose đã nội suy"]
    M --> P["ports, image, networks, volumes, ..."]
    M --> E["Trường environment của service"]
    F["Trường env_file của service"] --> C["Môi trường container"]
    E --> C
    D["ENV từ image"] --> C
    C --> R["Ứng dụng đọc biến khi chạy"]
~~~

**Ví dụ nhanh:** file `.env` chứa:

~~~dotenv
WEB_PORT=8080
APP_MODE=development
ONLY_IN_DOTENV=not-exported
~~~

Và `compose.yaml` chứa:

~~~yaml
services:
  web:
    image: nginx:alpine
    environment:
      APP_MODE: "${APP_MODE:-development}"
    ports:
      - "127.0.0.1:${WEB_PORT:-8080}:80"
~~~

Sau nội suy, Compose tạo ánh xạ cổng host `8080` và truyền `APP_MODE=development` vào container `web`. Tuy nhiên, `WEB_PORT` chỉ dùng tạo **port mapping**, còn `ONLY_IN_DOTENV` không được YAML tham chiếu. Hai biến này **không tự trở thành biến môi trường bên trong `web`**.

Đây là lý do phải quan sát **cấu hình mà Compose sẽ áp dụng** bằng `docker compose config` và **môi trường container thực tế** bằng `docker compose exec`, thay vì suy luận chỉ từ nội dung `.env`.

### Bảng phân biệt các nguồn

| Nguồn/trường | Chức năng | Có tự truyền mọi biến cho container? |
| --- | --- | --- |
| `.env` cạnh project Compose | Nguồn nội suy mặc định trong cách gọi thông thường; cũng có thể đặt một số biến điều khiển CLI `COMPOSE_*` | **Không** |
| Biến trong shell chạy `docker compose` | Tham gia nội suy; thường ưu tiên hơn giá trị trùng tên ở `.env` | **Không**, trừ khi được khai báo qua cấu hình runtime |
| `docker compose --env-file ./test.env ...` | Chọn file để Compose nội suy giá trị | **Không** |
| `services.web.env_file` | Nạp những biến trong file vào service `web` | **Có**, cho service đó |
| `services.web.environment` | Khai báo/ghi đè biến dành cho service `web` | **Có**, cho các biến được khai báo |
| `ENV` trong Dockerfile/image | Giá trị môi trường mặc định của image | Có, nếu không bị cấu hình runtime ghi đè |
| `build.args` | Cấp build argument cho Dockerfile khi xây image | Không tự chuyển thành biến runtime |
| `secrets` | Cấp nội dung nhạy cảm dưới dạng file mount | Không tự chuyển nội dung secret thành biến môi trường |

Một tệp tên `.env` hoàn toàn có thể **được khai báo chủ động** làm `env_file`. Khi đó service nhận các biến từ file ấy là **vì đã khai báo `env_file`**, không phải vì Compose tự đưa mọi biến từ `.env` vào mọi container.

## 2. Các biểu thức nội suy Compose cần biết

Compose hỗ trợ `$VAR` và `${VAR}`, trong đó dạng có ngoặc nhọn thường dễ đọc hơn khi nối chuỗi và dùng toán tử. Sự khác nhau giữa biến **chưa được đặt** và biến **đã được đặt nhưng có giá trị rỗng** ảnh hưởng trực tiếp đến kết quả.

| Cú pháp | Cách hoạt động |
| --- | --- |
| `${VAR}` | Dùng giá trị biến; khi thiếu và không có mặc định, Compose có thể cảnh báo và thay bằng chuỗi rỗng. |
| `${VAR:-default}` | Dùng `default` nếu biến chưa được đặt **hoặc rỗng**. |
| `${VAR-default}` | Chỉ dùng `default` nếu biến **chưa được đặt**; giá trị rỗng vẫn giữ nguyên. |
| `${VAR:?message}` | Báo lỗi nếu biến chưa được đặt **hoặc rỗng**. |
| `${VAR?message}` | Báo lỗi nếu biến **chưa được đặt**; giá trị rỗng được chấp nhận. |
| `${VAR:+replacement}` | Dùng `replacement` nếu biến đã được đặt và không rỗng; ngược lại là chuỗi rỗng. |
| `${VAR+replacement}` | Dùng `replacement` nếu biến đã được đặt, kể cả rỗng; ngược lại là chuỗi rỗng. |
| `$$` | Chuyển thành dấu `$` literal, tránh Compose nội suy quá sớm. |

Ví dụ:

~~~yaml
services:
  web:
    image: "nginx:${NGINX_TAG:-alpine}"
    ports:
      - "127.0.0.1:${WEB_PORT:-8080}:80"
    environment:
      APP_ENV: "${APP_ENV:-development}"
      REQUIRED_ENDPOINT: "${REQUIRED_ENDPOINT:?Can dat REQUIRED_ENDPOINT}"
~~~

Nếu `REQUIRED_ENDPOINT` không có hoặc rỗng, Compose có thể báo lỗi ngay tại bước đọc cấu hình. Điều đó rất hữu ích cho các tham số bắt buộc; tuy nhiên, kiểm tra một biến đã được khai báo **không bảo đảm** endpoint thật đang hoạt động.

### Biến thiếu khác biến rỗng

Khi tệp `.env` có:

~~~dotenv
APP_ENV=
~~~

thì `${APP_ENV:-development}` trở thành `development`, còn `${APP_ENV-development}` trở thành **chuỗi rỗng**. Tương tự, `:?` từ chối chuỗi rỗng, trong khi `?` chỉ từ chối biến chưa được đặt. Sự khác biệt này đặc biệt quan trọng trong CI, nơi một biến có thể tồn tại nhưng chưa được cấp giá trị.

### Escape `$$` trong lệnh chạy bên trong container

Khi viết healthcheck PostgreSQL, cần phân biệt biến của **host** và biến do shell **trong container** mở rộng:

~~~yaml
healthcheck:
  test:
    - CMD-SHELL
    - 'pg_isready -U "$$POSTGRES_USER" -d "$$POSTGRES_DB"'
~~~

`$$POSTGRES_USER` được Compose chuyển thành `$POSTGRES_USER` để shell trong container đọc lúc healthcheck chạy. Nếu viết `$POSTGRES_USER`, Compose có thể cố thay bằng giá trị của máy chạy lệnh; khi máy không có biến đó, nội dung lệnh có thể bị thay thành rỗng.

Nội suy Compose tập trung vào **giá trị YAML** được hỗ trợ, không phải mọi key hoặc cấu trúc tùy ý. Với các key động như label, bạn có thể dùng dạng danh sách `KEY=VALUE` để nội suy phần giá trị:

~~~yaml
labels:
  - "training.example.mode=${APP_ENV:-development}"
~~~

## 3. `.env` và `env_file` khác nhau về phạm vi

Giả sử thư mục dự án có ba tệp:

~~~text
project/
├── compose.yaml
├── .env
└── runtime.env
~~~

`.env`:

~~~dotenv
APP_MODE=local
WEB_PORT=8080
INTERPOLATION_ONLY=not_for_containers
~~~

`runtime.env`:

~~~dotenv
APP_MODE=from-runtime-file
LOG_LEVEL=debug
FEATURE_FLAG=true
~~~

Trong Compose:

~~~yaml
services:
  web:
    image: nginx:alpine
    env_file:
      - ./runtime.env
    environment:
      APP_MODE: "${APP_MODE:-development}"
      LOG_LEVEL: "warn"
    ports:
      - "127.0.0.1:${WEB_PORT:-8080}:80"
~~~

Kết quả mong đợi trong container `web`:

| Biến | Giá trị trong container | Giải thích |
| --- | --- | --- |
| `APP_MODE` | `local` | `.env` nội suy vào `environment.APP_MODE`, ghi đè `APP_MODE=from-runtime-file`. |
| `LOG_LEVEL` | `warn` | `environment` ghi đè `LOG_LEVEL=debug` từ `env_file`. |
| `FEATURE_FLAG` | `true` | Được cấp bởi `env_file`. |
| `WEB_PORT` | Không tự có | Chỉ được dùng nội suy `ports`. |
| `INTERPOLATION_ONLY` | Không tự có | Chỉ nằm trong `.env`, không được khai báo cho container. |

Nếu thêm `env_file: ./.env` vào service, các biến từ `.env` sẽ được truyền vào **service ấy** theo cơ chế `env_file`. Hãy cân nhắc trước khi làm vậy: biến chỉ dùng để chọn project, port hoặc build không nhất thiết nên có trong môi trường ứng dụng.

### Dùng `environment` dạng mapping hay list

Hai cách sau đều hợp lệ:

~~~yaml
environment:
  APP_MODE: "development"
  FEATURE_FLAG: "false"
  RETRY_COUNT: "3"
~~~

~~~yaml
environment:
  - "APP_MODE=development"
  - "FEATURE_FLAG=false"
  - "RETRY_COUNT=3"
~~~

Biến môi trường của tiến trình là **giá trị văn bản**. Khi dùng mapping, hãy quote những giá trị trông như boolean hoặc số để tránh YAML suy kiểu không mong muốn, đặc biệt khi di chuyển giữa các parser.

Nếu service khai báo nhiều `env_file`, những file sau có thể ghi đè các giá trị trùng tên ở file trước. Giá trị khai báo trong `environment` của service tiếp tục có ưu tiên cao hơn `env_file` với tên biến tương ứng.

## 4. Lab: Nginx + PostgreSQL để kiểm chứng trực tiếp

Lab dùng hai service:

- `web` chạy Nginx, nhận biến từ `runtime.env` và `environment`. Cổng host được nội suy từ `.env`. Đây là Nginx tĩnh; biến `DB_HOST` chỉ dùng để minh họa việc truyền cấu hình, **không tự khiến Nginx kết nối database**.
- `db` chạy PostgreSQL; tên user/database được nội suy rồi truyền qua `environment`. Secret file chứa mật khẩu, named volume giữ dữ liệu và healthcheck kiểm tra PostgreSQL chấp nhận kết nối.

Hai service dùng network `backend`. `web` có `depends_on` đợi `db` healthy khi khởi động, minh họa một loại phụ thuộc Compose. Việc đổi biến môi trường không tự sửa lỗi kết nối runtime hoặc dữ liệu đã tạo trong database.

**Điều kiện:** Docker Engine/Docker Desktop và Docker Compose CLI v2. Kiểm tra bằng `docker compose version`. Tạo thư mục:

~~~text
dotenv-lab/
├── compose.yaml
├── .env
├── runtime.env
└── secrets/
    └── db_password.txt
~~~

### 4.1. File `.env`

~~~dotenv
WEB_PORT=8080
APP_MODE=from-project-dotenv
DB_USER=lesson
DB_NAME=lesson_db
LESSON_ONLY_DOTENV=should_not_appear
~~~

`LESSON_ONLY_DOTENV` được thêm cố ý để quan sát **biến chỉ có trong `.env` không tự xuất hiện trong container**.

### 4.2. File `runtime.env`

~~~dotenv
LESSON_FROM_ENV_FILE=runtime-file-value
APP_MODE=from-runtime-file
LOG_LEVEL=debug
~~~

### 4.3. File secret PostgreSQL

Tạo `secrets/db_password.txt` chứa một mật khẩu mạnh trên một dòng, dành riêng cho lab. Không commit file này vào Git; thêm `secrets/` vào `.gitignore` và quản lý quyền đọc file phù hợp. Secret từ file được Compose mount cho service được cấp quyền; cơ chế này không tự mã hóa file nguồn trên đĩa.

### 4.4. File `compose.yaml`

~~~yaml
name: dotenv-lab

services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: "${DB_USER:-lesson}"
      POSTGRES_DB: "${DB_NAME:-lesson_db}"
      POSTGRES_PASSWORD_FILE: "/run/secrets/db_password"
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    networks:
      - backend
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U \"$$POSTGRES_USER\" -d \"$$POSTGRES_DB\""]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 10s

  web:
    image: nginx:alpine
    env_file:
      - ./runtime.env
    environment:
      APP_MODE: "${APP_MODE:-development}"
      LOG_LEVEL: "warn"
      DB_HOST: "db"
    ports:
      - "127.0.0.1:${WEB_PORT:-8080}:80"
    depends_on:
      db:
        condition: service_healthy
    networks:
      - backend

networks:
  backend: {}

volumes:
  db_data: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

Một số điểm cần đọc kỹ:

1. `POSTGRES_USER` lấy giá trị **`DB_USER` của Compose**, nhưng tên biến **trong container** là `POSTGRES_USER`. Vì thế `DB_USER` không mặc nhiên có trong `db`.
2. `APP_MODE` của `web` được khai báo trong `environment` bằng giá trị nội suy từ `.env`, nên ghi đè `APP_MODE` trong `runtime.env`.
3. `LOG_LEVEL: "warn"` trực tiếp ghi đè `LOG_LEVEL=debug` từ `runtime.env`.
4. `LESSON_FROM_ENV_FILE` chỉ nằm trong `runtime.env` nhưng được service `web` nhận vì `env_file`.
5. `LESSON_ONLY_DOTENV` chỉ nằm trong `.env`, không được YAML tham chiếu hoặc cấp qua `env_file`, nên **không xuất hiện** trong `web`.
6. `WEB_PORT` chọn cổng xuất bản trên host. Biến đó không tự trở thành environment variable của Nginx.
7. `POSTGRES_PASSWORD_FILE` là **đường dẫn tới file secret** trong container; nội dung mật khẩu nằm trong file mount.
8. `db_data` là named volume giữ dữ liệu PostgreSQL qua lần tạo lại container. Các biến khởi tạo PostgreSQL không tự thay đổi dữ liệu cũ.

## 5. Quan sát cấu hình Compose trước khi chạy

Trong thư mục `dotenv-lab`:

~~~bash
docker compose version
docker compose config -q
docker compose config
~~~

`config -q` kiểm tra cú pháp/schema cơ bản mà không in toàn bộ cấu hình. `config` hiển thị mô hình đã nội suy và chuẩn hóa. Ví dụ, phần `environment` của `web` sau khi xử lý có ý nghĩa tương đương:

~~~yaml
environment:
  APP_MODE: from-project-dotenv
  DB_HOST: db
  LESSON_FROM_ENV_FILE: runtime-file-value
  LOG_LEVEL: warn
~~~

Đây là **trích đoạn minh họa**, vì thứ tự khóa, đường dẫn và cấu trúc đầu ra đầy đủ có thể khác theo phiên bản Compose. `LESSON_FROM_ENV_FILE` có mặt vì service khai báo `env_file`; không phải vì `.env` tự đưa toàn bộ biến vào container.

Ở bản Compose hỗ trợ, có thể dùng:

~~~bash
docker compose config --environment
~~~

Lệnh này cho biết các biến mà Compose dùng cho nội suy cấu hình. **Nó có thể hiển thị biến không được truyền vào bất kỳ container nào.** Không chia sẻ đầu ra `config` hoặc `config --environment` nếu có thể chứa giá trị nhạy cảm.

**Ghi nhớ:** `docker compose config` cho thấy Compose **dự định áp dụng gì**. Nó chưa khởi động container và chưa chứng minh ứng dụng bên trong đang thấy những giá trị đó.

## 6. Chạy stack và kiểm tra môi trường thật

Khởi động:

~~~bash
docker compose up -d --wait
docker compose ps
~~~

`up -d --wait` tạo/khởi động project, đợi running hoặc healthy tùy healthcheck. Nếu Compose CLI không hỗ trợ `--wait`, dùng `docker compose up -d` và kiểm tra `ps`/`logs`. PostgreSQL cần thời gian khởi tạo database lần đầu; `depends_on` khiến `web` đợi DB healthy ở giai đoạn khởi động.

Kiểm tra các biến trong container `web`:

~~~bash
docker compose exec web printenv APP_MODE
docker compose exec web printenv LOG_LEVEL
docker compose exec web printenv LESSON_FROM_ENV_FILE
docker compose exec web sh -c 'if printenv LESSON_ONLY_DOTENV >/dev/null; then echo present; else echo absent; fi'
docker compose exec web sh -c 'if printenv WEB_PORT >/dev/null; then echo present; else echo absent; fi'
~~~

Kết quả mong đợi theo thứ tự:

~~~text
from-project-dotenv
warn
runtime-file-value
absent
absent
~~~

Hai kết quả `absent` cuối là **bằng chứng thực hành** rằng biến `LESSON_ONLY_DOTENV` và `WEB_PORT` trong `.env` không tự đi vào container. Tuy thế, trình duyệt trên máy chạy Docker vẫn mở được **http://localhost:8080**, bởi Compose đã nội suy `WEB_PORT` để cấu hình port mapping.

Kiểm tra service `db`:

~~~bash
docker compose exec db printenv POSTGRES_USER
docker compose exec db printenv POSTGRES_DB
docker compose exec db sh -c 'test -f /run/secrets/db_password && echo secret-file-present'
docker compose exec db pg_isready -U lesson -d lesson_db
~~~

Dự kiến `POSTGRES_USER=lesson` và `POSTGRES_DB=lesson_db`, secret file tồn tại, PostgreSQL chấp nhận kết nối khi khỏe mạnh. **Không dùng `cat` để in mật khẩu secret** trong terminal chia sẻ. Nếu `pg_isready` thất bại, xem `docker compose logs db`, healthcheck và volume trước khi kết luận do nội suy.

Biến `DB_HOST=db` trong `web` chỉ là thông tin cấu hình; ứng dụng thực phải chủ động đọc và dùng nó. Image Nginx tĩnh trong lab sẽ không tự kết nối PostgreSQL.

## 7. Sửa `.env` rồi `restart` có cập nhật container không?

Thử đổi:

~~~dotenv
WEB_PORT=8081
APP_MODE=changed-in-dotenv
DB_USER=lesson
DB_NAME=lesson_db
LESSON_ONLY_DOTENV=should_not_appear
~~~

Chạy `docker compose config`: mô hình dự kiến sẽ có cổng host `8081` và `environment.APP_MODE=changed-in-dotenv`. Nhưng nếu chỉ chạy:

~~~bash
docker compose restart web
docker compose exec web printenv APP_MODE
docker compose ps
~~~

Container `web` cũ thường vẫn dùng cổng `8080` và `APP_MODE=from-project-dotenv`. **`restart` khởi động lại container hiện có, không áp dụng giá trị mới đòi hỏi tạo lại container.**

Áp dụng thay đổi:

~~~bash
docker compose up -d
docker compose exec web printenv APP_MODE
docker compose ps
~~~

Compose đối chiếu cấu hình service đã nội suy với container hiện có rồi tạo lại `web` khi cần để cập nhật biến môi trường/port mapping. Sau đó `APP_MODE` là `changed-in-dotenv` và cổng host dự kiến là `8081`. Container ID có thể đổi khi được tạo lại. Có thể mở **http://localhost:8081** để quan sát.

Với PostgreSQL, **không nên** đổi `DB_USER` hoặc `DB_NAME` rồi kỳ vọng `up` tự đổi database/user đã khởi tạo trước đó. Official PostgreSQL image thường chỉ sử dụng các biến khởi tạo khi thư mục dữ liệu còn trống; named volume `db_data` giữ dữ liệu cũ. Muốn sửa trạng thái trong DB cần SQL/migration hoặc quy trình quản trị, không xóa volume có dữ liệu cần giữ.

## 8. Hai loại ưu tiên: nguồn nội suy và môi trường container

### 8.1. Ưu tiên giá trị dùng để nội suy Compose

Trong cách gọi thông thường, biến từ **shell** nơi chạy Compose có ưu tiên cao hơn giá trị cùng tên trong `.env`. Ví dụ Bash:

~~~bash
APP_MODE=from-shell docker compose config
~~~

Với Windows PowerShell:

~~~powershell
$env:APP_MODE = "from-shell"
docker compose config
Remove-Item Env:\APP_MODE
~~~

Lúc này `environment.APP_MODE` của `web` được nội suy thành `from-shell` khi xem `config`. Điều đó chưa làm container đang chạy đổi giá trị; vẫn cần `up` để áp dụng.

Có thể chỉ định nguồn nội suy khác:

~~~bash
docker compose --env-file ./test.env config
docker compose --env-file ./test.env up -d
~~~

Tùy chọn `--env-file` là **tùy chọn Compose CLI**, khác với `env_file` ở bên trong một service. Vị trí file được tìm có thể phụ thuộc thư mục làm việc và cách chỉ định file Compose; hãy chạy `config` với đúng bộ tùy chọn dự kiến dùng cho `up`.

Compose còn có một số biến `COMPOSE_*` mang ý nghĩa điều khiển CLI, ví dụ tên project hoặc profiles. Đừng coi chúng là biến runtime ứng dụng nếu không truyền rõ vào service.

### 8.2. Ưu tiên biến môi trường trong container

Khi cùng một biến xuất hiện từ nhiều nguồn:

| Nguồn | Vai trò khi trùng tên |
| --- | --- |
| `services.<service>.environment` | Ghi đè giá trị cùng tên từ `env_file` và `ENV` của image. |
| `services.<service>.env_file` | Cấp biến cho service; file sau có thể ghi đè file trước nếu danh sách có nhiều file. |
| Dockerfile/image `ENV` | Giá trị mặc định nếu không có giá trị runtime ghi đè. |
| `docker compose run -e KEY=value service` | Có thể ghi đè môi trường cho **container tác vụ một lần** được tạo bởi `run`. |

Chẳng hạn `LOG_LEVEL=debug` trong `runtime.env`, nhưng `environment.LOG_LEVEL: "warn"`: container nhận `warn`. Nếu bỏ trường này khỏi `environment` rồi `up -d` để áp dụng, giá trị từ `env_file` có thể trở thành `debug`. Quy tắc đúng là **`environment` ghi đè `env_file`**, không phải “file `.env` luôn thắng file `runtime.env`”.

### Phân biệt null với chuỗi rỗng

~~~yaml
environment:
  EXPLICIT_EMPTY: ""
  TEXT_NULL: "null"
  FROM_HOST:
~~~

`EXPLICIT_EMPTY` là chuỗi rỗng; `TEXT_NULL` là bốn ký tự `null`; `FROM_HOST:` là trường không có giá trị tường minh. Với `environment`, Compose có thể phân giải `FROM_HOST` từ nguồn phù hợp; nếu không phân giải được, biến có thể bị bỏ khỏi môi trường container. Đây là những trường hợp khác nhau, cần kiểm tra bằng `config` và `exec` khi chúng ảnh hưởng ứng dụng.

## 9. Bảo mật và ranh giới của `.env`

File có tên `.env` vẫn là **văn bản trên ổ đĩa**; nó không tự trở thành secret được mã hóa. Nếu ghi mật khẩu vào `.env` rồi truyền qua `environment`, giá trị có thể xuất hiện trong đầu ra `docker compose config` hoặc metadata mà người có quyền inspect Docker Engine xem được.

Với dữ liệu nhạy cảm, hãy dùng secret manager hoặc cơ chế secret file phù hợp. Trong lab, `POSTGRES_PASSWORD_FILE` chỉ giữ **đường dẫn**, còn mật khẩu nằm trong file mount `/run/secrets/db_password`. Điều này tránh in mật khẩu trực tiếp trong YAML/runtime environment, nhưng vẫn cần bảo vệ file nguồn và quyền truy cập Docker Engine.

Ngoài ra:

- Không commit `.env` chứa giá trị bí mật hoặc các file secret vào Git.
- Tách file nội suy, file env dành cho từng service và secret theo đúng nhu cầu, để tránh cấp dữ liệu không cần thiết.
- Không dùng `build.args` hoặc Dockerfile `ENV` làm nơi giấu token/mật khẩu cho bước build; dùng BuildKit secret mount khi cần.
- Không sao chép toàn bộ output `config` hoặc `docker inspect` vào nơi công khai nếu có biến nhạy cảm.
- Một container nhận biến thành công không bảo đảm ứng dụng sử dụng đúng biến hoặc giữ được kết nối khi phụ thuộc gặp sự cố.

## 10. Chẩn đoán sai lệch từ nguồn đến runtime

Khi biến không đúng, hãy kiểm tra theo thứ tự **nguồn → mô hình → container → ứng dụng**:

~~~bash
docker compose config -q
docker compose config
docker compose ps -a
docker compose exec web printenv APP_MODE
docker compose exec web printenv LESSON_FROM_ENV_FILE
docker compose logs --tail=100 web
docker compose logs --tail=100 db
~~~

| Triệu chứng | Khả năng chính | Kiểm tra và xử lý |
| --- | --- | --- |
| `.env` có `MY_VAR` nhưng container không có | Không khai báo `environment`/`env_file` cho biến ấy | Đưa biến vào service rõ ràng, rồi `up -d`. |
| `config` có cổng `8081` nhưng `ps` còn `8080` | Đã sửa `.env` nhưng container chưa tạo lại | Dùng `docker compose up -d` để áp dụng, thay vì chỉ `restart`. |
| Biến lấy giá trị khác `.env` | Shell hoặc file nội suy khác đang ghi đè | Đọc đúng nguồn, chạy `config` với cùng tham số CLI. |
| `LOG_LEVEL` là `warn` thay vì `debug` | `environment` ghi đè `env_file` | So hai trường cấu hình, bỏ override nếu không cần. |
| `env_file` báo thiếu | Sai đường dẫn hoặc file chưa được tạo | Xác nhận đường dẫn tương đối theo file Compose. |
| `${MISSING}` thành rỗng | Biến chưa xác định và không có mặc định | Dùng `:-` cho mặc định hoặc `:?` để bắt buộc. |
| Biến đã đúng nhưng app vẫn báo sai | Ứng dụng không đọc biến, đọc lúc khởi động hoặc lỗi logic | Xem log, code và thời điểm khởi động ứng dụng. |
| PostgreSQL không có user/database mới | Named volume đã có data khởi tạo cũ | Thực hiện SQL/migration thay vì kỳ vọng nội suy thay dữ liệu. |
| DB running nhưng unhealthy | Healthcheck hoặc DB chưa sẵn sàng | Xem `ps`/`logs db`, secret, mount, tài nguyên. |
| `config`/`inspect` lộ mật khẩu | Đang truyền secret qua biến có thể bị hiển thị | Dùng cơ chế cấp secret phù hợp và bảo vệ output. |

Đừng suy đoán chỉ từ một lệnh. `docker compose config` mô tả **đầu vào đã nội suy**, còn `docker compose exec` phản ánh **container đang chạy**. Nếu hai kết quả khác nhau, hãy xác định container có được tạo lại từ mô hình mới hay chưa.

## 11. Bài tập thực hành

1. **Dự đoán biến:** Với lab ở mục 4, hãy lập bảng cho `WEB_PORT`, `APP_MODE`, `LESSON_FROM_ENV_FILE`, `LESSON_ONLY_DOTENV`, `LOG_LEVEL` và `POSTGRES_USER`: biến đến từ file nào, có đi vào container nào không và mang giá trị nào?
2. **Chứng minh `.env` không tự inject:** Thêm `NEW_ONLY_DOTENV=hello` vào `.env` nhưng không sửa YAML. Chạy `docker compose exec web sh -c 'printenv NEW_ONLY_DOTENV || true'`. Sau đó khai báo `environment.NEW_ONLY_DOTENV: "${NEW_ONLY_DOTENV}"`, dùng `up -d` rồi kiểm tra lại.
3. **Thử ghi đè:** Đổi `LOG_LEVEL=trace` trong `runtime.env` nhưng giữ `LOG_LEVEL: "warn"` của `environment`. Giá trị trong container là gì? Điều gì thay đổi khi xóa override rồi chạy `up -d`?
4. **So sánh shell và `.env`:** Giữ `APP_MODE=from-project-dotenv` trong `.env`, chạy `APP_MODE=from-shell docker compose config` ở Bash hoặc biến tương ứng trong PowerShell. Vì sao `config` thay đổi trước khi container được cập nhật?
5. **Phân biệt thiếu/rỗng:** Với `VALUE` không được đặt và `VALUE=`, so kết quả của `${VALUE:-fallback}`, `${VALUE-fallback}`, `${VALUE:?error}` và `${VALUE?error}`.
6. **Kiểm tra secret:** Xác minh biến `POSTGRES_PASSWORD_FILE` và sự tồn tại của file `/run/secrets/db_password` mà không in mật khẩu. Giải thích vì sao secret file khác với giá trị env thông thường.
7. **Thay cổng:** Đổi `WEB_PORT=8081`, thử `restart web` và kiểm tra cổng, sau đó dùng `up -d`. Hãy giải thích việc Compose nội suy lại cấu hình khác với việc thay đổi container hiện hữu.
8. **Giữ dữ liệu:** Tạo một bản ghi PostgreSQL, chạy `down` rồi `up` và xác minh volume `db_data` được giữ. Vì sao đổi `DB_NAME` trong `.env` không tự migration database cũ?
9. **Tình huống CI:** Một pipeline đặt `APP_MODE=production` trong `.env`, nhưng ứng dụng chạy `staging`. Hãy kiểm tra theo thứ tự shell CI, `--env-file`, mô hình `config`, `environment`/`env_file`, container ID và logic ứng dụng.

**Tiêu chí đạt:** bạn phân biệt được nội suy Compose với môi trường runtime; hiểu `.env`, `--env-file`, `env_file` và `environment`; áp dụng đúng ưu tiên, escape `$$` và toán tử mặc định/bắt buộc; quan sát bằng `config` và `exec`; bảo vệ secret và không làm mất dữ liệu khi cập nhật stack.

## Ghi nhớ

**`.env` không tự động đưa mọi biến vào container.** Nó chủ yếu cung cấp giá trị để Compose thay thế biểu thức trong YAML. Những biến ứng dụng nhận được phải đi qua `environment`, `env_file`, môi trường mặc định của image hoặc cơ chế runtime đã khai báo. Nguồn shell/`.env`/`--env-file` quyết định giá trị nội suy, còn `environment`/`env_file` quyết định biến container theo một trật tự ưu tiên khác. Khi gặp vấn đề, hãy so `docker compose config` với `docker compose exec`, chạy lại `up -d` để áp dụng cấu hình thay đổi và quản lý secret, network, healthcheck, named volume theo đúng chức năng của từng thành phần.
