# Tệp Compose và vai trò của tên project

## Mục tiêu và bối cảnh

Trong chương **Docker Compose** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`, ta đã biết Docker Engine chạy container, Dockerfile mô tả cách tạo image, BuildKit/Buildx xây dựng artifact và Docker networking/volumes quyết định cách dịch vụ kết nối, lưu dữ liệu. Nhưng một ứng dụng thường gồm **nhiều dịch vụ**: API, database, reverse proxy, worker và công cụ khởi tạo dữ liệu. Nếu chỉ dùng hàng loạt lệnh `docker run`, việc giữ cấu hình nhất quán, tạo network, gắn volume, cập nhật hay dọn ứng dụng sẽ trở nên khó kiểm soát.

**Docker Compose** giải quyết vấn đề bằng một **Compose file** khai báo mô hình ứng dụng. Compose đọc YAML, kết hợp biến và các file cấu hình cần thiết, xác định **tên project (project name)** rồi tạo/quản lý những tài nguyên phù hợp trên Docker Engine. Tên project không chỉ để hiển thị: nó là một **phạm vi quản lý (management scope)**, ảnh hưởng cách đặt tên, gắn nhãn và tìm các container, network, volume của một phiên triển khai.

Sau bài học, bạn có thể:

1. Giải thích vai trò của `compose.yaml`, những file name được hỗ trợ và mô hình khai báo `services`, `networks`, `volumes`, `configs`, `secrets`.
2. Phân biệt **project**, **service**, **container**, **image**, **network** và **volume**; không nhầm tên service `api` với tên project `store_dev`.
3. Xác định chính xác **thứ tự ưu tiên tên project**: `-p` → `COMPOSE_PROJECT_NAME` → `name:` → tên thư mục project → tên thư mục hiện tại trong tình huống phù hợp.
4. Biết các quy tắc tên project hợp lệ, cách dùng `--project-directory`, `-f`, `COMPOSE_FILE` và `compose.override.yaml`.
5. Hiểu tài nguyên được Compose scope theo project, labels `com.docker.compose.project`, tên network/volume/container mặc định và các ngoại lệ như `external`, `name:` riêng của network/volume, `container_name` và host ports.
6. Dùng `docker compose config`, `ls`, `ps`, `up`, `exec`, `logs`, `down` để quan sát đúng project trước khi thay đổi.
7. Chạy hai project độc lập từ **cùng một Compose file** và kiểm chứng container/network/volume được tách biệt theo tên project.
8. Nhận biết nguy cơ khi đổi tên project, chạy nhầm thư mục, dùng `down -v`, khai báo bind mounts hoặc ports trùng nhau.
9. Thiết kế quy ước đặt tên cho dev, CI, staging/production có thể tái tạo và dọn đúng phạm vi.

> **Nguyên tắc:** `docker compose up` không quản lý “tất cả container trên máy” mà quản lý **ứng dụng Compose thuộc project đang chọn**. Cùng một file `compose.yaml`, hai tên project khác nhau thường tạo hai bộ tài nguyên độc lập. Ngược lại, dùng nhầm **cùng một project name** có thể khiến các phiên triển khai can thiệp nhau.

## 1. Compose file là bản mô tả ứng dụng, không phải Dockerfile

**Dockerfile** là các chỉ dẫn xây dựng image: `FROM`, `COPY`, `RUN`, `CMD`, `ENTRYPOINT`… **Compose file** mô tả những thành phần được chạy cùng nhau và quan hệ giữa chúng: service dùng image nào, build context nào, environment, cổng, mạng, volume, dependency, healthcheck, chính sách restart.

Ví dụ `compose.yaml` tối giản:

```yaml
name: demoapp

services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:18080:80"

  checker:
    image: busybox:1.36
    command: ["sh", "-c", "sleep 3600"]
    depends_on:
      - web
```

Đây là một project **`demoapp`**, có **hai services** là `web` và `checker`. Khi thực thi trên Docker Engine phù hợp, Compose tạo các container, gắn chúng vào network mặc định và cấu hình cổng host `127.0.0.1:18080` cho `web`. `checker` có thể tìm `web` bằng tên service qua DNS của network chung. `depends_on` dạng ngắn chỉ hỗ trợ **thứ tự khởi động**, không bảo đảm `web` đã sẵn sàng xử lý mọi HTTP request.

File trên khai báo **mô hình mong muốn**; nó **không** tự chạy khi bạn chỉ lưu vào đĩa. Phải gọi `docker compose up` với đúng Compose file, project, context và môi trường.

### 1.1. Các thành phần chính

| Khái niệm | Ví dụ | Vai trò |
| --- | --- | --- |
| Compose project | `demoapp` | Nhóm logic của phiên triển khai, dùng để quản lý tài nguyên |
| Compose file | `compose.yaml` | Nguồn khai báo application model |
| Service | `web` | Mẫu cấu hình cho một hoặc nhiều container có cùng vai trò |
| Container | Một instance chạy `web` | Tiến trình/container cụ thể do Docker Engine quản lý |
| Image | `nginx:alpine` | Artifact đóng gói filesystem, metadata và executable |
| Network | Mạng default của project | Cho service name DNS và đường kết nối giữa các endpoints |
| Volume | `appdata` | Nguồn lưu trữ do Docker volume driver quản lý |
| Bind mount | `./src:/app/src` | Đường dẫn của host được gắn vào container |
| Published port | `127.0.0.1:18080:80` | Quy tắc đưa cổng container ra địa chỉ/cổng host |

Một service có thể được scale thành nhiều container (`docker compose up --scale worker=3`, nếu cấu hình phù hợp). **Tên service không đồng nghĩa một container duy nhất**, và cũng không đồng nghĩa image name hay project name.

### 1.2. Mô hình khai báo và lệnh thực thi

```mermaid
flowchart TD
    F["compose.yaml và override files"] --> M["Compose CLI đọc, merge,<br/>interpolate, validate"]
    ENV["Shell env / .env / --env-file"] --> M
    P["Project name: -p / ENV / name / folder"] --> M
    M --> CFG["Application model đã chuẩn hóa"]
    CFG --> E["Docker Engine / selected context"]
    E --> C["Project containers"]
    E --> N["Project networks"]
    E --> V["Project volumes"]
```

Compose là một **client/orchestration layer cho ứng dụng Docker**; Docker Engine thực thi các container và quản lý network/volume bên dưới. Không nhầm `docker compose up` với BuildKit build: nếu `services.*.build` được cấu hình, Compose có thể gọi build; còn service chỉ khai báo `image` thường pull/sử dụng image theo chính sách hiện hành.

## 2. Tên file nào được Docker Compose nhận diện?

Tên hiện được khuyến nghị là **`compose.yaml`**. Docker Compose còn hỗ trợ `compose.yml`; các tên **`docker-compose.yaml`** và **`docker-compose.yml`** duy trì tương thích với thế hệ cũ.

| Tên file | Vai trò | Gợi ý |
| --- | --- | --- |
| `compose.yaml` | Tên chuẩn ưu tiên cho Compose file | Nên dùng trong dự án mới |
| `compose.yml` | Tên chuẩn khác được hỗ trợ | Hợp lệ |
| `docker-compose.yaml` | Tên legacy được hỗ trợ | Phù hợp repo cũ khi chưa đổi |
| `docker-compose.yml` | Tên legacy được hỗ trợ | Không bắt buộc đổi ngay |
| `compose.override.yaml` | File override mặc định khi có bên cạnh base file phù hợp | Dành cho phần cấu hình khác biệt tại môi trường dev |
| `compose.prod.yaml` | File tùy chọn do dự án đặt tên | Phải chỉ định bằng `-f` hoặc `COMPOSE_FILE` |

Khi không truyền `-f` hoặc `COMPOSE_FILE`, Compose tìm Compose file theo quy tắc của CLI trong thư mục hiện tại/và thư mục cha. Nếu nhiều tên được hỗ trợ cùng tồn tại, **`compose.yaml` được ưu tiên** so với các tên tương thích cũ; không nên cố tình giữ nhiều base files khác nghĩa trong một thư mục rồi trông chờ CLI chọn theo ý định.

Ví dụ xác định file rõ ràng:

```bash
# Thực thi trong thư mục chứa compose.yaml.
docker compose config

# Dùng file có tên tùy ý và đường dẫn tường minh:
docker compose -f ./compose.yaml config

# Phối hợp base và bản cấu hình production:
docker compose -f ./compose.yaml -f ./compose.prod.yaml config
```

`docker compose config` giúp kiểm tra **mô hình đã được kết hợp và nội suy**, không tạo container. Đó là lệnh nên dùng trước `up`, `down` hoặc `--remove-orphans`.

### 2.1. Không còn cần `version: "3.8"` để chọn schema

Compose Specification hiện dùng các trường top-level theo tính năng mà triển khai Compose hỗ trợ. Trường top-level `version:` được giữ để tương thích nhưng **đã lỗi thời (obsolete)** và chỉ mang tính thông tin; Docker Compose hiện có thể cảnh báo nếu bạn dùng nó.

```yaml
# Không cần version: "3.8" trong một Compose file mới.
name: sample
services:
  web:
    image: nginx:alpine
```

Xóa `version:` không đồng nghĩa phiên bản Compose CLI nào cũng hiểu được mọi field mới. Muốn dùng một tính năng như `healthcheck.start_interval`, `depends_on` long syntax, `develop.watch` hoặc options mới, vẫn phải kiểm tra **version Compose CLI/Engine** trong pipeline.

### 2.2. Compose V2 và lệnh cũ

Lệnh được ưu tiên trong Docker Compose V2 là:

```bash
docker compose version
docker compose config
docker compose up -d
```

Trong một số môi trường cũ vẫn gặp executable `docker-compose` (dấu gạch nối) của Compose V1; hướng dẫn này dùng **`docker compose`**. Không suy đoán V1/V2 luôn tương thích tuyệt đối về naming, labels, syntax hay tính năng CLI.

## 3. Project name là gì và thứ tự xác định ra sao?

Compose project là tập các services và tài nguyên liên quan được nhóm dưới **một định danh logic**. Khi bạn chạy `docker compose -p store_dev up -d`, `store_dev` xác định project mà lệnh đó quản lý. Nó không phải namespace bảo mật do kernel cưỡng chế, cũng không phải tên Docker image.

### 3.1. Thứ tự ưu tiên chính thức

Docker Compose xác định tên project theo **thứ tự từ cao xuống thấp**:

| Ưu tiên | Nguồn | Ví dụ | Khi nào áp dụng |
| --- | --- | --- | --- |
| **1 — cao nhất** | Tùy chọn CLI `-p` / `--project-name` | `docker compose -p shop_ci42 up -d` | Có truyền flag |
| **2** | Biến môi trường `COMPOSE_PROJECT_NAME` | `COMPOSE_PROJECT_NAME=shop_dev` | Không có `-p` |
| **3** | Top-level `name:` trong Compose file | `name: shop` | Không có hai nguồn trên |
| **4** | Basename của **project directory** | Thư mục `/work/shop` → `shop` | Không có nguồn trên; project directory được xác định theo file/CLI |
| **5 — thấp nhất** | Basename của **current directory** | `/work/demo` → `demo` | Khi không chỉ rõ Compose file và theo quy tắc fallback tương ứng |

Với **nhiều file `-f`**, giá trị **`name:` cuối cùng** trong các file được kết hợp có hiệu lực nếu không có `-p`/biến môi trường; còn project directory mặc định dựa trên **thư mục của file đầu tiên**. Tùy chọn `--project-directory` có thể thay đổi base/project directory.

Ví dụ:

```yaml
# compose.yaml
name: inventory
services:
  web:
    image: nginx:alpine
```

```bash
# Nếu không có COMPOSE_PROJECT_NAME: tên project từ file là inventory.
docker compose -f compose.yaml config

# Flag -p ghi đè name: inventory.
docker compose -f compose.yaml -p inventory_test config

# Một biến môi trường trong shell có ưu tiên hơn name: inventory
# nếu không có -p (Bash):
COMPOSE_PROJECT_NAME=inventory_ci docker compose -f compose.yaml config
```

**Tránh phụ thuộc shell env ẩn:** Khi debug, kiểm tra `COMPOSE_PROJECT_NAME` đang được truyền trong CI, terminal hoặc `.env`. `docker compose -p ... config` là cách tường minh để kiểm chứng tên mong muốn. `COMPOSE_PROJECT_NAME` cũng được Compose cung cấp cho interpolation `${COMPOSE_PROJECT_NAME}` trong model sau khi tên được xác định.

### 3.2. Quy tắc tên hợp lệ

Theo tài liệu Docker Compose, project name chỉ gồm:

- Chữ cái tiếng Anh **viết thường** `a-z`.
- Chữ số `0-9`.
- Dấu gạch ngang `-` và gạch dưới `_`.
- Ký tự **đầu tiên phải là chữ thường hoặc chữ số**.

Ví dụ:

| Tên | Hợp lệ? | Lý do |
| --- | --- | --- |
| `shop` | Có | Chỉ chữ thường |
| `shop_dev` | Có | Chữ thường và underscore |
| `ci-204` | Có | Chữ thường, dấu gạch và chữ số |
| `1st_release` | Có | Bắt đầu bằng chữ số |
| `ShopDEV` | Không | Có chữ in hoa |
| `my app` | Không | Có khoảng trắng |
| `_temp` | Không | Bắt đầu bằng dấu `_` |
| `api.prod` | Không | Có dấu chấm |
| `dịch_vụ` | Không | Chứa ký tự ngoài tập cho phép |

Nếu thư mục dự án tên `My Project` hoặc bắt đầu bằng `_`, hãy đặt `name:`/`-p` hợp lệ thay vì trông chờ Compose tự chuyển thành tên đúng. Trong CI, nên **chuẩn hóa branch/job ID** trước khi đưa vào tên project; branch `feature/api-v2` có dấu `/` nên không thể dùng nguyên văn. Đồng thời cần giới hạn độ dài tên theo môi trường và tránh tên trùng giữa các jobs cùng daemon.

### 3.3. `name:` top-level khác với tên từng service

```yaml
name: payments_dev
services:
  api:
    image: example/payments-api:1.0
  worker:
    image: example/payments-worker:1.0
```

Trong ví dụ này:

- `payments_dev`: tên **project**, dùng để scope tài nguyên.
- `api` và `worker`: **service keys** để Compose tham chiếu và DNS giữa các container cùng mạng.
- `example/payments-api:1.0`: **image reference**, không đổi chỉ vì đổi project name.
- Tên container, network, volume mặc định được Compose suy từ project và resource type, nhưng đừng dùng chúng như API ổn định trong ứng dụng.

`name:` top-level **không thay đổi hostname DNS service** từ `api` thành `payments_dev_api`. Trong Compose networking, các container cùng network nên gọi nhau bằng **service name** (`http://api:8080`) hoặc network alias được khai báo, không hard-code container ID/IP/naming convention.

### 3.4. Top-level `name:` và biến interpolation

```yaml
name: analytics_dev

services:
  worker:
    image: busybox:1.36
    command: ["sh", "-c", "echo PROJECT=$$PROJECT_NAME; sleep 3600"]
    environment:
      PROJECT_NAME: "${COMPOSE_PROJECT_NAME}"
```

Compose nội suy `${COMPOSE_PROJECT_NAME}` bằng tên project đã được giải quyết. Ở chuỗi command, `$$` được Compose dùng để **giữ lại ký tự `$`** cho shell chạy trong container, thay vì để Compose nội suy ở host. Đây là hai thời điểm khác nhau: Compose xử lý configuration **trước** khi Docker tạo container; shell trong container chỉ thấy environment khi process chạy.

Nếu chạy `docker compose -p analytics_ci config`, `PROJECT_NAME` sẽ nhận `analytics_ci` thay vì `analytics_dev`, vì `-p` có ưu tiên cao hơn top-level `name:`.

## 4. Project name tác động tới Docker resources như thế nào?

Compose sử dụng project name để tổ chức các tài nguyên. Với Compose V2 hiện đại, có thể thấy:

```text
Project: shop_dev

service web:       container shop_dev-web-1
service worker:    container shop_dev-worker-1
default network:   shop_dev_default
named volume data: shop_dev_data
```

**Đây là dạng tên minh họa thường gặp**, không phải hợp đồng tuyệt đối cho mọi runtime/driver/version, nhất là khi người dùng chủ động đặt tên hoặc dùng resource `external`. Dùng **Compose labels và `docker compose -p ... ps`** để xác minh đúng owner thay vì viết script giả định tên container theo ký tự gạch nối/gạch dưới.

### 4.1. Project scope và labels

Compose gắn các labels phục vụ quản lý. Những label tiêu biểu:

| Đối tượng | Nhãn thường dùng | Mục đích |
| --- | --- | --- |
| Container | `com.docker.compose.project` | Project sở hữu container |
| Container | `com.docker.compose.service` | Service trong project |
| Network | `com.docker.compose.project`, `com.docker.compose.network` | Project và network key |
| Named volume | `com.docker.compose.project`, `com.docker.compose.volume` | Project và volume key |

Để quan sát:

```bash
docker ps -a --filter label=com.docker.compose.project=shop_dev
docker network ls --filter label=com.docker.compose.project=shop_dev
docker volume ls --filter label=com.docker.compose.project=shop_dev
```

Các lệnh chỉ **liệt kê** và không sửa tài nguyên. Labels là metadata quản trị, **không phải access control**; một người có quyền Docker daemon vẫn có thể quản lý nhiều project. Không xóa tài nguyên chỉ dựa vào tên substring.

### 4.2. Hai project có thể dùng chung image nhưng khác container/network

```mermaid
flowchart TB
    F["Cùng một compose.yaml<br/>image nginx:alpine"] --> A["-p shop_dev"]
    F --> B["-p shop_test"]
    A --> CA["web, worker containers<br/>project=shop_dev"]
    B --> CB["web, worker containers<br/>project=shop_test"]
    A --> NA["shop_dev_default network"]
    B --> NB["shop_test_default network"]
    A --> VA["shop_dev_data volume"]
    B --> VB["shop_test_data volume"]
```

Đổi project name thường **không rebuild image**; cả hai project có thể dùng `nginx:alpine` từ cùng image store. Nhưng Docker tạo **những instances** riêng và thường tách default networks và project-scoped named volumes. Các khác biệt về external resource, host paths và published ports vẫn cần kiểm tra.

### 4.3. Những ngoại lệ quan trọng của project isolation

| Tài nguyên/cấu hình | Project name có tự tạo isolation không? | Hệ quả |
| --- | --- | --- |
| Default Compose network | **Thường có**, tên theo project | Hai project riêng thường có DNS/network scope riêng |
| Named volume khai báo không có `name:` riêng | **Thường có** | `shop_dev_data` và `shop_test_data` khác nhau |
| Container name mặc định | **Có định danh theo project** | Tránh nhầm instance nếu dùng lệnh Compose đúng project |
| **Host published port** `8080:80` | **Không** | Hai project cùng host có thể tranh cổng 8080 |
| **Bind mount** `./data:/data` | **Không tự tách** | Cùng file/path host có thể được cả hai project truy cập |
| Volume `name: shared_data` | **Không theo project** | Có thể đụng chung Docker volume |
| Network `name: shared_net` | **Không theo project** | Có thể dùng chung đối tượng mạng/collision |
| `external: true` volume/network | **Không được Compose tạo/scope** | Dùng resource tồn tại do bên ngoài quản lý |
| `container_name: global-api` | **Không theo default naming** | Có thể trùng tên khi chạy nhiều project; hạn chế scale |
| Docker image/tag | **Không** | Image là artifact chung trong Docker daemon/registry |

Do đó **project name không phải hộp cát an ninh độc lập**. Hai project được tách về mặt quản lý, nhưng cùng chia sẻ Docker daemon, host kernel/network interfaces, port range và có thể cùng bind mount/storage. Khi chạy code không tin cậy, cần isolation/least privilege ở mức daemon, host, credentials, network và filesystem riêng.

### 4.4. Không lạm dụng `container_name`

```yaml
services:
  api:
    image: nginx:alpine
    container_name: global-api
```

`container_name` ép tên một container cụ thể, làm mất naming mặc định theo project và có thể trùng với container khác trên cùng Docker daemon. Theo Compose Specification, một service có `container_name` **không thể scale lớn hơn một container** bằng Compose. Hạn chế dùng tùy chọn này cho service ứng dụng thường; thay vào đó dùng:

```bash
docker compose -p shop_dev ps
docker compose -p shop_dev exec api sh
docker compose -p shop_dev logs api
```

Ứng dụng trong cùng network nên truy cập service thông qua `api` chứ không phụ thuộc `global-api`. Đây là lý do quan trọng để đặt project name hợp lý và dùng abstractions của Compose.

## 5. `-f`, các file override và thư mục gốc của project

Trong thực tế, một ứng dụng có thể có một file cơ sở và các phần cấu hình riêng cho development, CI hoặc production. Docker Compose hỗ trợ **merge nhiều Compose files** thành một application model trước khi tạo tài nguyên.

### 5.1. File cơ sở và file override mặc định

Ví dụ cấu trúc thư mục:

```text
shop/
├── compose.yaml
├── compose.override.yaml
├── compose.prod.yaml
└── src/
    └── ...
```

Một cách tổ chức:

```yaml
# compose.yaml
name: shop
services:
  api:
    image: example/shop-api:1.0
    environment:
      LOG_LEVEL: info
```

```yaml
# compose.override.yaml (dùng cho phát triển)
services:
  api:
    environment:
      LOG_LEVEL: debug
```

Docker Compose tự tìm file override mặc định phù hợp cùng file cơ sở khi bạn chạy theo cách mặc định và có file này; còn muốn chọn rõ một biến thể:

```bash
# Nạp rõ base và production file; không tự lấy override dev ở lệnh này.
docker compose -f compose.yaml -f compose.prod.yaml config
```

**Thứ tự file rất quan trọng:** file sau có thể bổ sung hoặc ghi đè cấu hình file trước. Rules merge phụ thuộc loại trường; các đối tượng map/scalar/list không phải lúc nào cũng “thay thế toàn bộ”. Đặc biệt `ports`, `volumes`, `networks`, `command`, `entrypoint` có quy tắc Compose Specification riêng. Trước `up`, hãy xem **kết quả cuối** với `docker compose config`.

### 5.2. `name:` cuối cùng trong các file được kết hợp

```yaml
# compose.yaml
name: shop_base
services:
  worker:
    image: busybox:1.36
    command: ["sh", "-c", "sleep 3600"]
```

```yaml
# compose.ci.yaml
name: shop_ci
services:
  worker:
    environment:
      TEST_MODE: "1"
```

Với lệnh:

```bash
docker compose -f compose.yaml -f compose.ci.yaml config
```

Nếu không có nguồn tên ưu tiên cao hơn, project name sẽ là `shop_ci`, vì **`name:` từ file cuối** thắng. Tuy nhiên:

```bash
docker compose -p shop_job42 -f compose.yaml -f compose.ci.yaml config
```

Project name là `shop_job42`, vì `-p` có ưu tiên cao nhất. Hai file vẫn được merge theo thứ tự không thay đổi chỉ vì `-p`.

### 5.3. Relative paths dựa trên Compose file đầu tiên

Giả sử dùng:

```bash
docker compose -f ./compose.yaml -f ./deploy/compose.prod.yaml config
```

Đối với cơ chế merge các Compose files thông thường, **đường dẫn tương đối trong các file được giải quyết dựa trên thư mục của Compose file đầu tiên**, không tự động theo thư mục riêng của từng override file. Có thể dùng `--project-directory` để thay đổi base path theo nhu cầu.

Ví dụ:

```yaml
# deploy/compose.prod.yaml
services:
  api:
    build:
      context: ./backend
    volumes:
      - ./config:/etc/api:ro
```

Trong ví dụ nếu base Compose file là `./compose.yaml` ở root, `./backend` và `./config` được hiểu trong ngữ cảnh của **thư mục base**, không phải `./deploy/backend` và `./deploy/config`. Cần xem `docker compose config` để kiểm chứng path đã chuẩn hóa và tránh mount nhầm dữ liệu.

**Lưu ý:** Relative bind mount paths không được mọi non-local runtime hỗ trợ. Nếu Docker CLI/Compose điều khiển backend ở xa, source thực sự thuộc host daemon hoặc có thể bị triển khai từ chối theo platform; Compose không tự copy thư mục laptop sang daemon remote.

### 5.4. `--project-directory` không đồng nghĩa project name

```bash
docker compose \
  --project-directory /path/to/shop \
  -f /path/to/shop/compose.yaml \
  config
```

`--project-directory` cho biết thư mục cơ sở của project để phục vụ cách xác định tên mặc định và xử lý paths tương đối. Nó **không nhất thiết đặt một tên project cụ thể** nếu `-p`, `COMPOSE_PROJECT_NAME` hoặc top-level `name:` đã được cung cấp. Muốn xác định identity ổn định trong CI, đặt `-p` rõ ràng.

Đường dẫn `/path/to/shop` là placeholder cho Linux/Bash; trên Windows hoặc Docker Desktop phải dùng đường dẫn phù hợp shell và cơ chế file sharing.

### 5.5. `COMPOSE_FILE` thay cho việc truyền `-f`

Bạn có thể dùng biến môi trường `COMPOSE_FILE` để chỉ định các Compose files mà không viết `-f` mỗi lần. Trong shell Bash, separator mặc định khi truyền nhiều file thường là `:`; trên Windows thường là `;`. Có thể điều chỉnh bằng `COMPOSE_PATH_SEPARATOR`.

```bash
# Minh họa Bash:
COMPOSE_FILE=compose.yaml:compose.ci.yaml docker compose config

# Tương đương nêu rõ bằng flags, dễ review hơn trong CI:
docker compose -f compose.yaml -f compose.ci.yaml config
```

**Trong CI cần tránh nguồn cấu hình ngầm:** Một biến `COMPOSE_FILE` cũ hoặc `COMPOSE_PROJECT_NAME` có sẵn trong runner có thể làm lệnh chạy vào file/project khác. Ưu tiên flag tường minh, kiểm tra `config` trước khi thay đổi tài nguyên.

## 6. Biến môi trường: `.env`, `environment`, `env_file` và tên project

Compose thường có hai nhóm hành vi cần tách biệt:

1. **Interpolation**: Compose đọc các biến từ shell/.env/`--env-file` theo quy tắc precedence rồi thay `${VAR}` trong Compose model.
2. **Container environment**: `services.*.environment` và `services.*.env_file` xác định những biến **được truyền vào container**.

Một biến có sẵn để nội suy trong Compose file **không có nghĩa tự xuất hiện trong process container**, trừ khi được đưa vào `environment`/`env_file` hoặc bằng một cơ chế runtime khác.

### 6.1. Ví dụ nội suy project name và tag

```yaml
name: "${APP_PROJECT:-catalog_dev}"

services:
  api:
    image: "example/catalog:${IMAGE_TAG:-1.0}"
    environment:
      APP_ENV: "${APP_ENV:-development}"
      PROJECT_LABEL: "${COMPOSE_PROJECT_NAME}"
```

Đây là **ví dụ cấu hình**, image `example/catalog:1.0` chưa được xác nhận tồn tại. Compose sẽ nội suy `APP_PROJECT`, `IMAGE_TAG`, `APP_ENV` từ các nguồn hỗ trợ và dùng default theo toán tử `:-` nếu biến thiếu hoặc rỗng. Project name sau cùng vẫn chịu quy tắc ưu tiên mục 3; `-p` có thể ghi đè top-level `name:`.

### 6.2. `.env` ảnh hưởng tới Compose CLI, không phải secret store

Ví dụ file `.env` bên cạnh Compose file:

```dotenv
APP_PROJECT=catalog_local
IMAGE_TAG=1.2.3
APP_ENV=development
```

Khi chạy trong môi trường tương thích:

```bash
docker compose config
docker compose config --environment
```

`config --environment` (nếu phiên bản CLI hỗ trợ) hiển thị các biến phục vụ interpolation; có thể **lộ giá trị nhạy cảm** nếu bạn đưa secrets vào môi trường. Chỉ dùng trên workspace đáng tin cậy, không đăng nguyên output lên issue tracker/CI logs công khai.

File `.env` thường được dùng cho **cấu hình không nhạy cảm và biến nội suy**. Nó **không phải** kho secret đã mã hóa. Tránh commit credential, token và password trong `.env` chỉ vì đã thêm file đó vào `.gitignore`.

### 6.3. `env_file:` của một service khác với `--env-file` của CLI

```yaml
services:
  api:
    image: example/api:1.0
    env_file:
      - ./api.env
    environment:
      APP_MODE: test
```

`services.api.env_file` nạp biến vào **container `api`**. Còn:

```bash
docker compose --env-file ./ci.env config
```

`--env-file` là **tùy chọn CLI** để cung cấp nguồn biến cho quá trình Compose interpolation. Những trường hợp env/file precedence và biến trùng tên cần xem Docker Docs và đối chiếu model thực tế; không giả định `--env-file` tự động truyền toàn bộ biến vào mọi container.

### 6.4. Quy tắc giữ literal `$` và yêu cầu giá trị bắt buộc

```yaml
services:
  worker:
    image: busybox:1.36
    environment:
      SERVICE_URL: "${SERVICE_URL:?SERVICE_URL is required}"
    command:
      - sh
      - -c
      - 'echo "service URL configured"; sleep 3600'
```

`${SERVICE_URL:?message}` giúp Compose **fail fast** nếu biến thiếu hoặc rỗng, thay vì tạo ứng dụng với URL không mong muốn. Nhưng trong ví dụ này, `SERVICE_URL` vẫn được đưa vào container environment; tránh dùng pattern cho secret nếu bạn không muốn secret xuất hiện qua runtime inspection. `docker compose config` mặc định có thể hiển thị những biến đã nội suy; cẩn trọng khi chụp/log.

Để giữ `$VAR` cho shell **bên trong container**, dùng `$$VAR` trong chuỗi Compose khi cần. Ngoài ra, biến trong **unquoted/double-quoted YAML values** có thể được Compose interpolation, còn hành vi với single-quoted values phụ thuộc quy tắc format/interpolation được hỗ trợ; luôn kiểm tra output cuối thay vì dựa vào thói quen Bash.

## 7. Lệnh Compose: luôn xác định đúng project trước khi thao tác

Những lệnh Compose đều thực thi trên Docker daemon theo Docker context đang chọn. Chạy `docker compose up` ở máy local không tự bảo đảm daemon cũng chạy local; cần xem `docker context show`, `docker version` và biến `DOCKER_HOST`/`DOCKER_CONTEXT` nếu môi trường có override.

### 7.1. Chuỗi lệnh quan sát an toàn

```bash
# Phiên bản Docker/Compose và context.
docker version
docker compose version
docker context show

# Kiểm tra model; KHÔNG tạo container.
docker compose -p myproject -f compose.yaml config

# Liệt kê các project mà Compose đang nhận diện.
docker compose ls --all

# Liệt kê container thuộc project đã chọn.
docker compose -p myproject -f compose.yaml ps -a
```

`myproject` là ví dụ tên hợp lệ; cần thay bằng tên thật. `docker compose ls` nhìn theo **project** (tùy lệnh/phiên bản có thể hiển thị stopped projects khi dùng `--all`); `docker compose ps` nhìn theo **containers/services trong một project**. `docker ps -a` không tự lọc project, nên nếu dùng phải truyền label filter thích hợp.

### 7.2. `config` giúp tránh thay đổi nhầm tài nguyên

```bash
docker compose -p myproject -f compose.yaml config

# Một số flags hữu ích trên Compose CLI hỗ trợ chúng:
docker compose -p myproject -f compose.yaml config --services
docker compose -p myproject -f compose.yaml config --networks
docker compose -p myproject -f compose.yaml config --volumes
```

`config` chuẩn hóa các nguồn cấu hình Compose, kiểm tra syntax, merge và interpolation. Trong output hiện đại thường có top-level `name:` biểu thị tên project cuối cùng và có thể thấy các bind source paths đã được chuẩn hóa. Tuy nhiên **`config` không kiểm chứng** image tồn tại, host port còn trống, secret đã được cấp đủ, volume external thật sự tồn tại hoặc service có thể khởi động thành công.

Nếu CLI có `--quiet`/`-q`, có thể dùng để kiểm tra cấu hình không in model; đây không phải cách kiểm chứng runtime. Một số giá trị config có thể nhạy cảm, nên không chia sẻ toàn bộ output khi chứa environment/secrets đã nội suy.

### 7.3. `up`, `ps`, `logs`, `exec`, `stop`, `down`

| Lệnh | Tác động chính | Rủi ro khi chọn sai project |
| --- | --- | --- |
| `docker compose -p X up -d` | Tạo/reconcile và chạy các service của project X | Tạo nhầm stack, thay cấu hình/recreate resources trong project X |
| `docker compose -p X ps` | Quan sát containers trong project X | Có thể hiểu sai nếu đang xem project khác |
| `docker compose -p X logs --tail 50` | Xem logs của project/service | Có thể làm lộ thông tin nhạy cảm nếu share logs |
| `docker compose -p X exec service cmd` | Chạy lệnh trong một container đang chạy | Có thể làm thay đổi dữ liệu khi dùng lệnh ghi |
| `docker compose -p X stop` | Dừng container của project X | Gây gián đoạn nếu nhầm project |
| `docker compose -p X start` | Khởi động container đã tạo trước đó | Không thực hiện đầy đủ reconciliation như `up` |
| `docker compose -p X down` | Dừng/xóa containers và networks được Compose quản lý theo phạm vi lệnh | Có thể làm gián đoạn/loại project khác nếu trùng tên |
| `docker compose -p X down -v` | Ngoài `down`, còn yêu cầu xóa volumes thuộc phạm vi tùy chọn | **Có thể làm mất dữ liệu**; không dùng như thao tác mặc định |

Để tìm một container bất kể tên generated:

```bash
docker compose -p myproject -f compose.yaml ps -q worker
```

Kết quả là ID các containers của `worker` trong project tương ứng (nếu có). Thao tác Docker raw nên dựa vào ID/labels có kiểm chứng, không suy đoán tên container từ `<project>-<service>-1` rồi sửa bừa.

### 7.4. Cùng file nhưng project khác = phiên triển khai khác

```bash
docker compose -p appdev -f compose.yaml config
docker compose -p apptest -f compose.yaml config
```

Hai lệnh không tạo container, nhưng bạn có thể so sánh tên project trong output. Nếu chạy `up` với hai tên, Compose thường tạo hai bộ container/network/volume tương ứng, miễn là **không có collision trên host port, container_name, tên tài nguyên cố định hoặc source bind mount**.

### 7.5. Project name là scope cho cả `down`

Giả sử bạn đã chạy:

```bash
docker compose -p appdev up -d
docker compose -p apptest up -d
```

Sau đó:

```bash
docker compose -p appdev down
```

Lệnh này được thiết kế để dừng và dọn những resources của **project `appdev`** mà Compose quản lý, không phải tự động xóa `apptest`. Tuy nhiên các tài nguyên **được chia sẻ ngoài project** hoặc những lệnh vận hành sai (như `container_name` trùng, `external`, bind mounts, logic ứng dụng thao tác dữ liệu chung) có thể gây tác động chéo. Và lệnh `down` vẫn nguy hiểm nếu vô tình chọn project name đang là production.

**Quy ước an toàn:** Luôn dùng cùng các flags `-p` và `-f` ở mọi lệnh `config`, `up`, `ps`, `logs`, `down`. Khi có nhiều file, giữ đúng **thứ tự `-f`** giống nhau xuyên suốt deployment.

## 8. Bài thực hành: cùng một Compose file, hai project độc lập

Bài lab này giúp kiểm chứng trực tiếp: service cùng tên, image giống nhau nhưng container/network/volume mặc định **được scope theo project**. Đồng thời ta cố tình **không publish host ports** để tránh xung đột giữa hai bản chạy.

### 8.1. Điều kiện và quy tắc an toàn

- Docker Engine local/lab đang chạy Linux containers, Docker Compose V2, quyền pull `nginx:alpine` và `busybox:1.36`.
- Môi trường thử nghiệm **không phải production daemon**; có quyền tạo container, network và named volumes.
- Dùng **một thư mục mới** `compose04-lab/` do bạn sở hữu; không ghi đè Compose file đang có.
- Các tên project `compose04a` và `compose04b` phải chưa được dùng bởi dự án nào khác trên Docker daemon đang chọn.
- Chỉ thực hiện cleanup đối với tài nguyên đã xác nhận là tạo bởi lab. Không chạy `docker system prune`/`volume prune` để dọn nhanh.

Trước khi tạo, kiểm tra:

```bash
docker context show
docker compose version
docker compose ls --all

docker ps -a --filter label=com.docker.compose.project=compose04a
docker ps -a --filter label=com.docker.compose.project=compose04b
docker network ls --filter label=com.docker.compose.project=compose04a
docker network ls --filter label=com.docker.compose.project=compose04b
docker volume ls --filter label=com.docker.compose.project=compose04a
docker volume ls --filter label=com.docker.compose.project=compose04b
```

Nếu một project/resource tương ứng đã tồn tại, **dừng bài và chọn tên project khác**. Đừng tiếp quản hoặc xóa resource chỉ vì nó có tên giống mẫu.

### 8.2. Tạo `compose.yaml`

Trong `compose04-lab/`:

```yaml
name: compose04base

services:
  web:
    image: nginx:alpine

  worker:
    image: busybox:1.36
    command: ["sh", "-c", "sleep 3600"]
    volumes:
      - appdata:/data

volumes:
  appdata: {}
```

**Điểm cần quan sát:**

- `name: compose04base` là tên mặc định từ file, **nhưng ta sẽ ghi đè bằng `-p`**.
- Hai services `web` và `worker` sẽ có tên giống nhau trong cả hai project.
- Không khai báo `networks`, vì Compose thường tạo default bridge network cho mỗi project.
- `appdata` là **named volume key**, không phải thư mục `./appdata` của host; nếu không đặt `name:` riêng, Docker Compose thường tạo volume `<project>_appdata`.
- Không có `ports`, nên không có host port 80 được publish. `worker` vẫn có thể gọi `http://web:80/` qua Compose DNS.

### 8.3. Xem model của hai project trước khi chạy

Từ thư mục chứa `compose.yaml`:

```bash
docker compose -p compose04a -f compose.yaml config
docker compose -p compose04b -f compose.yaml config
```

Hai output phải có cùng service definitions, nhưng **tên project hiệu lực** khác nhau: `compose04a` và `compose04b`. Điều này xác nhận `-p` đã vượt ưu tiên so với `name: compose04base`.

Nếu CLI có hỗ trợ JSON output:

```bash
docker compose -p compose04a -f compose.yaml config --format json
```

Trong model JSON, trường `name` tương ứng project name đã được giải quyết. Không cần đọc mọi trường; mục tiêu là nhận ra project identity và service/volume/network definitions trước khi thay đổi tài nguyên.

### 8.4. Tạo hai bộ container từ cùng file

```bash
docker compose -p compose04a -f compose.yaml up -d
docker compose -p compose04b -f compose.yaml up -d

docker compose -p compose04a -f compose.yaml ps
docker compose -p compose04b -f compose.yaml ps
docker compose ls --all
```

Kỳ vọng cả hai project đều có `web` và `worker` đang chạy; mỗi project có default network và named volume tương ứng. Nếu image chưa có trên host, Compose có thể pull qua registry; nếu không pull được, hãy kiểm tra Docker context/network/registry credentials, không tắt TLS hoặc thêm privileged flags để chữa.

### 8.5. Kiểm tra service DNS trong từng project

```bash
# Container worker của project A gọi web trong project A:
docker compose -p compose04a -f compose.yaml \
  exec worker nslookup web
docker compose -p compose04a -f compose.yaml \
  exec worker wget -T 5 -qO- http://web:80/

# Container worker của project B gọi web trong project B:
docker compose -p compose04b -f compose.yaml \
  exec worker nslookup web
docker compose -p compose04b -f compose.yaml \
  exec worker wget -T 5 -qO- http://web:80/
```

Hai lệnh `wget` dự kiến trả về HTML mặc định của Nginx. Có thể web mới tạo chưa kịp mở listener trong vài giây đầu; thử lại sau khi xem `docker compose ps/logs`. Thành công của DNS/HTTP chứng minh service-name routing trong **mỗi project network**, không chứng minh hai project đã được phép truy cập lẫn nhau.

### 8.6. Kiểm tra network/volume tách biệt bằng labels

```bash
docker network ls --filter label=com.docker.compose.project=compose04a
docker network ls --filter label=com.docker.compose.project=compose04b

docker volume ls --filter label=com.docker.compose.project=compose04a
docker volume ls --filter label=com.docker.compose.project=compose04b

docker ps -a --filter label=com.docker.compose.project=compose04a
docker ps -a --filter label=com.docker.compose.project=compose04b
```

Thông thường sẽ thấy `compose04a_default`/`compose04b_default` và `compose04a_appdata`/`compose04b_appdata`. Đây là kết quả **dự kiến trên Compose V2**, nhưng kết luận cuối dựa vào labels và `docker network inspect`/`docker volume inspect` nếu cần, không chỉ dựa vào hậu tố tên.

Để xem containers đang có mặt trong network:

```bash
docker network inspect compose04a_default \
  --format '{{json .Containers}}'
docker network inspect compose04b_default \
  --format '{{json .Containers}}'
```

Chỉ chạy hai lệnh network inspect khi đã xác nhận tên network thật qua `docker network ls`. Project names không áp đặt một IP cố định; IP endpoint của container có thể thay sau khi recreate.

### 8.7. Ghi dữ liệu khác nhau vào hai named volumes

`worker` được mount `/data` từ named volume. Viết một file marker riêng trong mỗi project:

```bash
# Project A:
docker compose -p compose04a -f compose.yaml \
  exec -T worker sh -c 'printf "from-project-A\n" > /data/state.txt'

# Project B:
docker compose -p compose04b -f compose.yaml \
  exec -T worker sh -c 'printf "from-project-B\n" > /data/state.txt'
```

`-T` vô hiệu hóa cấp phát pseudo-TTY cho `exec`, phù hợp trong script hoặc CI. Không ghi file vào volume ứng dụng thật: đường dẫn `/data/state.txt` chỉ được dùng trong volume lab đã tạo.

Đọc lại từng volume qua container thuộc project:

```bash
docker compose -p compose04a -f compose.yaml \
  exec -T worker cat /data/state.txt

docker compose -p compose04b -f compose.yaml \
  exec -T worker cat /data/state.txt
```

**Kết quả mong đợi:**

```text
Project compose04a → from-project-A
Project compose04b → from-project-B
```

Hai volume khác nhau dù đều được khai báo bằng key `appdata` trong YAML. Chúng thuộc hai project riêng. Nếu kết quả giống nhau bất ngờ, kiểm tra `docker volume inspect` và `.Mounts` của từng container: có thể đã chủ động cấu hình volume `name:` cố định, `external` hoặc sử dụng nhầm project.

### 8.8. Chứng minh `down` một project không dừng project còn lại

Trước khi chạy, xác minh các containers đúng là tài nguyên demo vừa tạo:

```bash
docker compose -p compose04a -f compose.yaml ps -a
docker compose -p compose04b -f compose.yaml ps -a
```

Sau đó:

```bash
# Chỉ dừng/xóa containers và networks do Compose quản lý cho project A.
# Không thêm -v.
docker compose -p compose04a -f compose.yaml down

# Project B vẫn tồn tại:
docker compose -p compose04b -f compose.yaml ps
docker compose -p compose04b -f compose.yaml \
  exec -T worker cat /data/state.txt
```

Kỳ vọng project B vẫn chạy và in `from-project-B`. Named volume của project A **thường vẫn tồn tại** sau `down` mặc định, trừ khi có thao tác/xử lý storage khác do người vận hành chủ động thực hiện; đó là lý do không nên suy nghĩ rằng xóa container là xóa dữ liệu.

Kiểm tra volume A:

```bash
docker volume ls --filter label=com.docker.compose.project=compose04a
```

Nếu vẫn thấy `compose04a_appdata`, đó là hành vi dự kiến: Compose `down` bình thường không xóa **named volumes** do file khai báo, trừ khi dùng tùy chọn xóa volume. Mục đích là hỗ trợ giữ dữ liệu qua recreate; tuy nhiên retention không tự thay cho backup.

### 8.9. Tạo lại project A và đọc dữ liệu cũ

```bash
docker compose -p compose04a -f compose.yaml up -d

docker compose -p compose04a -f compose.yaml \
  exec -T worker cat /data/state.txt
```

Nếu named volume A còn tồn tại và không bị thay đổi, file `state.txt` thường vẫn chứa `from-project-A`. Các containers có thể có ID/IP mới, nhưng storage được dùng lại do project name và volume key vẫn khớp.

Nếu bạn vô tình đổi project name từ `compose04a` thành `compose04c`, Compose có thể dùng **volume `compose04c_appdata` khác**. Lúc đó ứng dụng thấy “dữ liệu mất” dù volume cũ có thể còn nguyên trên Docker daemon. Cần **kiểm tra danh sách volumes trước**, không kết luận dữ liệu đã bị Docker xóa.

### 8.10. Dọn đúng project và giữ hoặc hủy dữ liệu có chủ đích

Chạy sau khi hoàn tất tất cả các phép thử:

```bash
# Kiểm tra trước khi dọn.
docker compose -p compose04a -f compose.yaml ps -a
docker compose -p compose04b -f compose.yaml ps -a

# Dừng/xóa hai project lab, giữ named volumes.
docker compose -p compose04a -f compose.yaml down
docker compose -p compose04b -f compose.yaml down

# Xem các volumes lab vẫn còn trên Docker Engine.
docker volume ls --filter label=com.docker.compose.project=compose04a
docker volume ls --filter label=com.docker.compose.project=compose04b
```

**Không thêm `-v` theo thói quen.** Nếu người học thật sự muốn xóa **chính hai volume được bài lab tạo**, hãy đối chiếu ID, labels, tên và nội dung trước, chắc chắn không còn container khác sử dụng; khi đó có thể xóa theo danh sách chính xác:

```bash
# CHỈ CHẠY NẾU ĐÃ XÁC NHẬN đây là hai volume lab không cần giữ.
docker volume inspect compose04a_appdata
docker volume inspect compose04b_appdata

# Các lệnh xóa được để dạng comment nhằm tránh xóa dữ liệu ngoài ý muốn.
# docker volume rm compose04a_appdata compose04b_appdata
```

`docker volume rm` là thao tác xóa dữ liệu có thể không khôi phục được nếu thiếu backup. Đừng dùng `docker volume prune` hoặc `docker system prune -a --volumes` như cách dọn bài học trên daemon chia sẻ.

### 8.11. Kết luận thu được từ bài lab

| Phép thử | Điều được chứng minh | Điều **không** được chứng minh |
| --- | --- | --- |
| Cùng một Compose file, khác `-p` | Project name là một biến định danh phiên triển khai | Hai project được cô lập về security ở mọi lớp |
| Hai service `web`/`worker` trùng tên | Service keys có scope theo project/network | `web` là một hostname duy nhất toàn Docker daemon |
| Hai default networks khác nhau | Network resources thường scope theo project | Không có đường giao tiếp nào khác giữa hai project |
| Hai named volumes khác nhau | Volume mặc định được đặt tên theo project | Dữ liệu được backup hoặc mã hóa tự động |
| `down compose04a` | Dừng/dọn resources được Compose quản lý của A | Có thể tùy ý dùng `down -v` mà không mất dữ liệu |
| Recreate A với cùng tên | Named volume còn lại có thể được dùng lại | Đổi project name sẽ tự migrate dữ liệu |

## 9. Những trường hợp project name không bảo vệ khỏi xung đột

### 9.1. Host ports là tài nguyên chung của Docker host

Giả sử hai project cùng khai báo:

```yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:18080:80"
```

Project A đã chiếm `127.0.0.1:18080`, khi project B cố publish cùng host address/port/protocol sẽ thường bị lỗi kiểu **`port is already allocated`**. Project name khác **không biến cổng 18080 thành hai cổng riêng**. Trước khi chạy nhiều bản trên một host, cần:

- Dùng các host ports khác nhau và kiểm tra exposure.
- Hoặc **không publish** service nội bộ; đưa traffic qua một reverse proxy duy nhất có route theo hostname.
- Hoặc dùng dynamic port mapping và discover published ports bằng `docker compose port`/`docker port` khi công cụ và version hỗ trợ.

Không gỡ container cũ hay chuyển ngay sang publish toàn bộ `0.0.0.0` chỉ để tránh lỗi cổng. Đó có thể là production service hoặc làm lộ cổng ngoài dự định.

### 9.2. Bind mounts không mang project prefix

```yaml
services:
  worker:
    image: busybox:1.36
    command: ["sh", "-c", "sleep 3600"]
    volumes:
      - ./runtime-data:/data
```

Nếu hai project dùng **cùng thư mục Compose file / cùng base path**, `./runtime-data` được giải quyết tới **cùng host directory**, dù project names khác nhau. Cả hai có thể đọc/ghi chung file và gây mất dữ liệu nếu không có cơ chế đồng bộ.

Muốn cô lập dữ liệu, chọn named volume có scope theo project hoặc gắn mỗi project vào host path riêng đã được quản lý. Đừng coi bind source là “volume được Docker đổi tên theo project”.

### 9.3. `volumes.<key>.name` bỏ project prefix

```yaml
services:
  worker:
    image: busybox:1.36
    command: ["sh", "-c", "sleep 3600"]
    volumes:
      - appdata:/data

volumes:
  appdata:
    name: organization-shared-data
```

`organization-shared-data` là tên Docker volume thực, **được dùng nguyên văn** thay vì `<project>_appdata`. Chạy hai project cùng cấu hình có thể khiến cả hai tham chiếu cùng volume, hoặc gặp cảnh báo/conflict ownership và lifecycle tùy trạng thái resource/Compose version.

Chỉ dùng tên cố định khi bạn **cố ý quản lý chia sẻ** hoặc tích hợp tài nguyên do hệ thống khác cung cấp. Với storage thực sự được quản lý ngoài project, khai báo `external: true` và yêu cầu tài nguyên đã tồn tại:

```yaml
volumes:
  appdata:
    external: true
    name: organization-shared-data
```

Compose **không tạo** external volume khi chưa tồn tại, và không tự xóa nó trong `down`; quyền và backup phải được quản lý riêng. Không sử dụng tên giống production resource trong lab.

### 9.4. `networks.<key>.name` và `external: true`

```yaml
services:
  proxy:
    image: nginx:alpine
    networks: [shared]

networks:
  shared:
    external: true
    name: organization-shared-network
```

`organization-shared-network` phải tồn tại trên **Docker daemon được chọn**. Hai project cùng attach vào network external có thể phân giải/giao tiếp theo topology và aliases của network đó. **Project boundaries không tự tách tài nguyên này**. Hãy kiểm tra network membership, access controls và service aliases; trùng DNS aliases có thể dẫn đến hành vi phân giải không như dự kiến.

Nếu bỏ `external: true` nhưng đặt `networks.shared.name` cố định, tên Docker network vẫn không được Compose scope bằng project prefix; có thể xuất hiện collisions/ownership warnings. Đừng dùng network name chung một cách vô tình.

### 9.5. `container_name` tạo xung đột và giới hạn scaling

Với `container_name: my-app`, hai project dùng cùng file có thể tranh tên container `my-app`, vì Docker container names thuộc phạm vi Docker daemon chứ không có namespace tự động theo project. Dùng tên mặc định do Compose quản lý và dựa vào `docker compose -p X exec <service>` hoặc service DNS.

### 9.6. External secrets/configs và security boundaries

Compose file có thể khai báo `secrets` và `configs`, nhưng khả năng quản lý/lifecycle/permission thực tế phụ thuộc nền tảng triển khai. **Project name khác không đủ để đảm bảo secrets tách biệt** nếu các services cùng đọc một host file hoặc external resource.

Đừng để password trong `name:`, `COMPOSE_PROJECT_NAME`, Docker labels hoặc host volume names. Chúng có thể xuất hiện trong `docker compose config`, resource names, audit logs hoặc quản trị cloud. Dùng tên không chứa dữ liệu nhạy cảm và secret management đúng mục đích.

## 10. Chiến lược đặt project name khi phát triển, CI/CD và production

Mục tiêu là **tên rõ ràng, ổn định trong phạm vi cần quản lý và khác biệt giữa các phiên triển khai phải độc lập**. Đừng để CI vô tình dùng cùng một project name với dev hay production trên một Docker daemon dùng chung.

### 10.1. Quy ước ví dụ

| Môi trường | Gợi ý project name | Mục tiêu |
| --- | --- | --- |
| Dev cá nhân | `payments_dev_alice` | Tránh đè dự án của đồng nghiệp trên shared host |
| Dev nhánh A | `payments_feature42` | Có bản chạy độc lập để review |
| Integration test job | `payments_ci_10428` | Tách CI jobs chạy song song |
| Staging cố định | `payments_staging` | Project ID ổn định qua nhiều lần deploy |
| Production trên daemon cụ thể | `payments_prod` | Quản lý nhất quán trên host được phân quyền |

Ví dụ chỉ là **gợi ý đặt tên**, không chứng minh môi trường được cô lập bảo mật. Tên dễ đoán không phải credentials, ACL hay authentication. Nếu mỗi môi trường nằm trên một Docker daemon khác nhau, project names có thể trùng mà không phải cùng Docker resources; tuy nhiên vẫn nên đặt tên dễ audit.

### 10.2. Quy trình một job CI

Một CI job có quyền chạy Docker trên **runner/daemon thử nghiệm riêng** có thể:

```bash
# Chỉ minh họa Bash. CI_JOB_ID phải do CI cấp và có ký tự được phép.
: "${CI_JOB_ID:?missing CI_JOB_ID}"
case "$CI_JOB_ID" in
  *[!0-9]*) echo "CI_JOB_ID must be numeric" >&2; exit 1 ;;
esac

PROJECT="payments_ci_${CI_JOB_ID}"

docker context show
docker compose -p "$PROJECT" -f compose.yaml config
docker compose -p "$PROJECT" -f compose.yaml up -d
docker compose -p "$PROJECT" -f compose.yaml ps
```

Đây chỉ là **phác thảo một workflow**, không phải toàn bộ pipeline. Trước `up`, CI nên xác nhận project tương ứng chưa thuộc một job khác và host ports/shared resources không đụng nhau; sau `up` nên chạy health/readiness và integration tests có deadline.

Sau thử nghiệm, cần có bước cleanup rõ ràng trong cùng job, dùng cùng `-p`/`-f` và kiểm soát mức xóa storage. Đối với runner tạm thời có storage hoàn toàn dành riêng cho job và không có dữ liệu cần giữ, có thể áp dụng chính sách xóa volumes **sau khi xác minh tài nguyên chỉ thuộc job**; không áp dụng một quy tắc `down -v` chung cho tất cả CI và production.

### 10.3. Branch names cần chuẩn hóa

CI/CD thường muốn dùng branch name:

```text
feature/payment-ui
release/2.0
Fix-API
```

Chúng **không hợp lệ nguyên văn** làm Compose project names do dấu `/`, dấu chấm hoặc chữ hoa. Pipeline nên tạo một slug hợp lệ, ví dụ kết hợp mã nhánh được chuẩn hóa với job ID:

```text
payments_feature_payment_ui_10428
payments_release_2_0_10429
```

Cần xử lý độ dài, ký tự khác, collision do chuẩn hóa và concurrent jobs. Dùng một ID ổn định/duy nhất do CI cấp giúp giảm đụng tên; đặt chính sách retention để không để hàng nghìn volumes/networks dư trên shared daemon.

### 10.4. Vì sao production project name cần ổn định?

Trên một Docker daemon, dự án production đã tạo `payments_prod` với named volume `payments_prod_dbdata`. Nếu lần deploy sau dùng nhầm `payments_production`, Compose có thể tạo một **project mới** và một volume mới, khiến dịch vụ nhìn như mất dữ liệu hoặc trùng host port với phiên bản trước.

Để tránh:

1. Ghi project name vào deployment manifest/config có version control.
2. Đặt `-p payments_prod` trong pipeline và kiểm tra `docker compose config`.
3. Cố định đúng danh sách `-f`, `--project-directory` và Docker context.
4. Kiểm tra labels, volumes và network resources trước khi `up/down`.
5. Backup và chuẩn bị migration có chủ đích nếu thực sự cần đổi project identity.
6. Không đổi top-level `name:` qua một bản merge mà không nhận biết tác động của `-p`/`COMPOSE_PROJECT_NAME`.

Compose không tự chuyển data từ `payments_prod_dbdata` sang `payments_production_dbdata`. Nếu thực sự đổi tên project trên production, cần **kế hoạch migration tài nguyên** riêng (volume mapping, backup/restore, DNS/port routing), không chỉ sửa tên YAML rồi chạy `up -d`.

### 10.5. Orphan containers là dấu hiệu cần điều tra

Khi một project đã có container từ service `worker` nhưng Compose model mới không còn service đó, Compose có thể cảnh báo **orphan containers**. Điều này có thể là một service đã đổi tên, file `-f` bị bỏ sót, hoặc một project name được tái sử dụng sai.

Một số CLI hỗ trợ `--remove-orphans` để dọn các containers không còn được xác định trong model hiện hành. **Không bật tùy chọn này mặc định trên shared host** khi chưa so sánh danh sách services cũ/mới: chọn sai `-p` hoặc thiếu override file có thể dẫn đến xóa container vẫn cần dùng.

Thay vì xóa ngay, kiểm tra:

```bash
docker compose -p payments_prod -f compose.yaml config --services
docker compose -p payments_prod -f compose.yaml ps -a
docker ps -a --filter label=com.docker.compose.project=payments_prod
```

Những lệnh trên không xóa resources và giúp xác định mức lệch giữa model và hiện trạng. Sau khi xác nhận container orphan thật sự không cần thiết, mới xử lý trong phạm vi thay đổi được phê duyệt.

### 10.6. Project name không thay thế artifact/version management

`payments_prod` chỉ cho biết **phiên triển khai nào**; nó không xác định phiên bản image chính xác. Trong CI/CD, nên dùng image tags có chính sách và/hoặc digest, giữ được thông tin build, provenance/SBOM và nguồn registry tin cậy khi yêu cầu. Không dùng project name như thay thế cho việc xác minh supply-chain artifacts.

## 11. Điều tra sự cố liên quan Compose file và project name

| Hiện tượng | Giả thuyết cần kiểm tra | Cách xử lý |
| --- | --- | --- |
| `docker compose up` tạo stack mới không mong muốn | Khác `-p`, `name:` hoặc working directory | Xem `config`, `ls`, labels; giữ nguyên dữ liệu cũ trước khi sửa |
| `docker compose ps` không thấy containers đang chạy | Đang chọn project/Compose file khác | `docker compose ls --all`, `docker ps --filter label=...` |
| `down` không dọn được stack vừa tạo | `down` dùng khác project name hoặc khác file set | Dùng đúng `-p`/`-f` như lúc `up`; inspect labels trước |
| Hai CI jobs đè lên nhau | Dùng chung project name trên một daemon | Tạo project name duy nhất; kiểm tra collision trước `up` |
| `invalid project name` | Chữ hoa, dấu `/`, khoảng trắng, ký tự đầu không hợp lệ | Chuẩn hóa tên thành `[a-z0-9][a-z0-9_-]*` |
| Service bị tạo với tên khác dự kiến | Đổi Compose V1→V2, đổi project name hoặc có `container_name` | Dùng Compose `ps`/labels thay vì hard-code tên |
| Network `shop_default` không tồn tại | Project khác, custom network name hoặc external | `docker network ls`, `inspect`, `config` |
| Chạy đúng Compose file nhưng bind mount sai | Relative path dựa trên file đầu tiên/project directory | `docker compose config`, kiểm tra source trên daemon host |
| Một project “mất” dữ liệu sau đổi tên | Named volume cũ vẫn mang project prefix cũ | `docker volume ls`/`inspect`, backup, mapping/migration |
| Hai project dùng chung dữ liệu ngoài ý muốn | Fixed volume `name:`, `external` hoặc cùng host bind path | Xem `.Mounts`, Volume source/name, tách storage |
| `port is already allocated` | Hai project cùng publish host address/port | Chọn host port khác hoặc reverse proxy |
| `Conflict. The container name ... is already in use` | `container_name` cố định ở nhiều projects | Bỏ `container_name`; dùng service DNS/Compose ps |
| `external network ... could not be found` | Resource external chưa tồn tại trên daemon hiện tại | Kiểm tra context/resource; tạo theo quy trình owner |
| `orphan containers` | Đổi service name, thiếu file override hoặc cùng project cho stack khác | So sánh `config --services`, `ps`, labels trước khi remove |
| `services.api.environment` không đúng | Nhầm interpolation `.env` với `env_file:` runtime | Kiểm tra config & biến đang truyền, tránh in secrets |
| Compose file báo `version is obsolete` | Dùng top-level `version:` kiểu cũ | Bỏ `version:` nếu đã dùng Compose Specification hiện đại |
| `depends_on` có nhưng API vẫn lỗi lúc start | Dependency container started nhưng chưa healthy | Thiết kế healthcheck/condition hoặc retry runtime |
| `docker compose config` đúng nhưng `up` fail | Image unavailable, port conflict, bind source, storage quota hoặc quyền Docker | Kiểm tra runtime/daemon/logs; `config` chỉ validate model |

### 11.1. Chuỗi kiểm tra ít rủi ro trước khi thay đổi

```bash
# 1. Xác nhận endpoint Docker và Compose CLI.
docker context show
docker version
docker compose version

# 2. Xác nhận đúng project name và Compose model.
docker compose -p desired_project -f compose.yaml config
docker compose -p desired_project -f compose.yaml config --services

# 3. Xem hiện trạng project và resources có labels.
docker compose ls --all
docker compose -p desired_project -f compose.yaml ps -a
docker ps -a --filter label=com.docker.compose.project=desired_project
docker network ls --filter label=com.docker.compose.project=desired_project
docker volume ls --filter label=com.docker.compose.project=desired_project
```

`desired_project` là placeholder hợp lệ về mặt cú pháp; phải thay bằng tên project thật. Không chạy ngay `docker compose down -v` hoặc `--remove-orphans` trong bước chẩn đoán. Phải phân biệt **trạng thái ứng dụng** với **quyền sở hữu project** trước khi xóa.

### 11.2. Sơ đồ quyết định

```mermaid
flowchart TD
    A["Compose quản lý sai resources?"] --> B["Kiểm tra Docker context/daemon"]
    B --> C["config: effective project name, services, paths"]
    C --> D{"-p, ENV, name:<br/>đúng theo thứ tự ưu tiên?"}
    D -- "Không" --> E["Sửa identity/config<br/>và đánh giá resources cũ"]
    D -- "Có" --> F{"Có explicit name,<br/>external, container_name<br/>hoặc shared host resources?"}
    F -- "Có" --> G["Inspect resource mapping<br/>và ownership/lifecycle"]
    F -- "Không" --> H["Inspect labels, networks,<br/>volumes, containers"]
    E --> I["Backup và kế hoạch reconcile/migration"]
    G --> I
    H --> I
    I --> J["Chạy thử trên project test,<br/>rồi triển khai có kiểm soát"]
```

**Hành động an toàn:** Trước mọi thay đổi trong một project đang có dữ liệu thực, hãy lấy danh sách `docker compose ls/ps`, `docker network ls` và `docker volume ls`, lưu thông tin hiện trạng đã loại secrets và chuẩn bị phương án rollback. Đừng coi `docker compose up` là hành động chỉ đọc: nó có thể tạo mới hoặc recreate containers theo model.

## 12. Bài tập vận dụng

### Bài tập A — Xác định tên project theo thứ tự ưu tiên

Giả sử thư mục làm việc là `/work/MyStore`, trong đó `compose.yaml` có:

```yaml
name: storefront
services:
  web:
    image: nginx:alpine
```

Hãy dự đoán **effective project name** trong từng trường hợp:

1. Chạy `docker compose config`, không có env override.
2. Đã đặt `COMPOSE_PROJECT_NAME=store_dev` trong shell, chạy `docker compose config`.
3. Vẫn có biến trên, nhưng chạy `docker compose -p store_ci42 config`.
4. Xóa top-level `name:`, bỏ env override, thư mục dự án tên `MyStore` (có chữ hoa). Có dùng tên thư mục làm project name nguyên văn được không?
5. Dùng hai file `-f compose.yaml -f compose.test.yaml`, file sau có `name: store_test`. Nếu không có `-p` hoặc env override, tên nào có hiệu lực?

**Đối chiếu:** 1 → `storefront`; 2 → `store_dev`; 3 → `store_ci42`; 4 → tên thư mục không hợp lệ nguyên văn, cần đặt project name hợp lệ; 5 → `store_test`.

### Bài tập B — Phân biệt project, service và container

Compose:

```yaml
name: billing_dev
services:
  api:
    image: example/billing-api:1.0
  worker:
    image: example/billing-worker:1.0
```

Trả lời:

- `billing_dev` là project hay service?
- `api` được dùng để tham chiếu cái gì trong `docker compose exec api ...`?
- Thêm `--scale worker=3` sẽ tạo bao nhiêu instances cho service `worker`, nếu cấu hình cho phép?
- Vì sao không nên hard-code tên container hoặc IP trong API call giữa services?
- Đổi `-p billing_test` có bắt Docker build lại image không?

Các image chỉ mang tính minh họa, không phải yêu cầu chạy được nguyên văn.

### Bài tập C — Network và volume giữa hai project

Một `compose.yaml` có service `app` dùng volume `data` và mạng mặc định, không có `container_name`, `external` hoặc `name:` riêng cho volume/network. Chạy:

```bash
docker compose -p appa up -d
docker compose -p appb up -d
```

Hãy nêu **tên resource thường gặp** của default network và named volume ở hai project, và giải thích vì sao Docker labels đáng tin hơn việc chỉ đoán naming convention. Sau đó, thay:

```yaml
volumes:
  data:
    name: shared_db_data
```

Điều gì thay đổi? Vì sao hai project có thể không còn tách biệt dữ liệu?

### Bài tập D — Không nhầm `ports` và project scope

Hai project dùng cùng service:

```yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:18080:80"
```

Vì sao hai project khác tên vẫn có thể gặp lỗi port collision trên cùng Docker daemon? Hãy đề xuất hai thiết kế tránh collision mà không mở toàn bộ `0.0.0.0`. Nêu cách kiểm tra published port sau khi triển khai.

### Bài tập E — Relative path trong nhiều Compose files

Repository:

```text
repo/
├── compose.yaml
├── backend/
└── deploy/
    ├── compose.prod.yaml
    └── config/
```

`deploy/compose.prod.yaml` chứa:

```yaml
services:
  api:
    build:
      context: ./backend
    volumes:
      - ./config:/etc/api:ro
```

Chạy từ thư mục `repo`:

```bash
docker compose -f compose.yaml -f deploy/compose.prod.yaml config
```

Theo quy tắc merge thông thường, `./backend` và `./config` được giải quyết tương đối với file nào? Vì sao `./config` **không tự trỏ** tới `deploy/config`? Đề xuất cách sửa đường dẫn hoặc điều chỉnh file base/`--project-directory`, rồi dùng `config` để kiểm chứng.

### Bài tập F — So sánh `.env`, `env_file` và `name:`

```dotenv
# .env
APP_PROJECT=analytics_dev
IMAGE_TAG=2.4
```

```yaml
name: "${APP_PROJECT:-analytics_default}"
services:
  worker:
    image: "example/analytics:${IMAGE_TAG:-latest}"
    env_file:
      - ./worker.env
    environment:
      PROJECT_ID: "${COMPOSE_PROJECT_NAME}"
```

Giải thích tên project và image tag dự kiến khi không có shell override. Nếu thêm `-p analytics_ci`, giá trị `PROJECT_ID` có thể thay đổi ra sao? `.env` có tự truyền mọi biến vào container không? Vì sao không nên lưu token thật vào `.env` chỉ vì file nằm trong `.gitignore`?

### Bài tập G — Một lệnh `down` nhầm project

Operator chạy:

```bash
docker compose -p payments_dev up -d
docker compose -p payments_ci up -d
```

Sau đó quên `-p` và chạy `docker compose down` trong thư mục có top-level `name: payments_dev`. Hãy giải thích project nào **có thể** bị tác động, vì sao dữ liệu named volume vẫn có thể tồn tại sau `down`, và tại sao `down -v` nguy hiểm hơn. Đề xuất quy trình preflight bằng `config`, `ls`, `ps` và labels trước khi dọn.

### Bài tập H — CI có nhiều bản chạy đồng thời

Một runner Docker Engine chung xử lý nhiều Pull Requests. Hãy thiết kế:

- Cách tạo project name hợp lệ và **không trùng** từ job/PR ID.
- Các host ports hoặc reverse proxy routing để tránh collision.
- Quy tắc cô lập volumes/bind paths cho từng job.
- Cách kiểm tra `docker compose config` và project labels sau `up`.
- Cách dọn resources khi test thành công/thất bại mà không xóa dữ liệu của job khác.
- Vì sao sử dụng một tên project riêng **không thay thế** runner sandbox và Docker daemon security.

### Tiêu chí tự đánh giá

| Năng lực | Bằng chứng đạt |
| --- | --- |
| Hiểu Compose file | Phân biệt file application model với Dockerfile |
| Biết tên file | Dùng được `compose.yaml`, biết tên legacy và override |
| Hiểu precedence | Giải thích được `-p` > env > `name:` > project dir |
| Biết project naming rules | Tạo được tên chỉ gồm tập ký tự hợp lệ |
| Hiểu scope | Phân biệt project, service, container, network, volume |
| Nhận biết ngoại lệ | Host ports, bind mounts, `external`, `name:`, `container_name` |
| Biết merge | Kiểm tra `-f` theo đúng thứ tự và relative path base |
| Biết biến môi trường | Tách `.env` interpolation với `env_file` container |
| Biết vận hành | Dùng `config`/`ps`/`ls` và dọn đúng `-p`/`-f` |
| Giữ dữ liệu an toàn | Không xóa nhầm volumes khi đổi tên/down |
| Tự kiểm tra | Chạy hai project từ cùng file và kiểm chứng resources tách biệt |

## 13. Checklist trước khi chạy Compose trên môi trường thật

| Hạng mục | Câu hỏi | Cách kiểm chứng |
| --- | --- | --- |
| Docker daemon | Có đang điều khiển đúng host/context không? | `docker context show`, `docker version` |
| Compose CLI | Version hỗ trợ những fields đang dùng? | `docker compose version` |
| Compose file | Đang dùng đúng base/override files và thứ tự không? | `-f ... config` |
| Effective project | Tên project đến từ `-p`, env, `name:` hay directory? | `docker compose -p ... config` |
| Resource ownership | Có project khác cùng tên trên daemon? | `compose ls --all`, labels |
| Service definitions | Tên service, image/build, command, healthcheck đúng? | `config --services`, full `config` |
| Relative paths | Bind path/build context đã được resolve đúng? | `config` + kiểm tra host source |
| Ports | Có host port collision hoặc exposure ngoài ý muốn? | Compose `ports`, `docker ps`/`port` |
| Networks | Internal/external/custom name có chủ ý không? | `network ls`/`inspect` |
| Volumes | Named volume project-scoped hay shared/external? | `volume ls`/`inspect` |
| Secrets | `.env`, command, config hoặc labels có làm lộ token? | Review có kiểm soát, không share output chứa secret |
| Startup | `depends_on` có phản ánh readiness cần thiết? | Healthcheck, logs và request thật |
| CI isolation | Các jobs có project names unique, storage riêng? | Job ID/label + runner policy |
| Cleanup | `down`/`--remove-orphans`/`-v` có đúng phạm vi? | `ps -a`, labels, backup và approval |
| Rollback | Đã xác định project/resources/image cũ để quay lại? | Change record, digest, backup |

**Đối với shared Docker daemon**, nên thiết lập một bước đối chiếu project identity trước bất kỳ thao tác `up/down` nào. Project name giúp quản lý theo nhóm nhưng không giới hạn người có quyền truy cập Docker socket; cần phân quyền daemon/runner thích hợp.

## 14. Kết luận

**Compose file** mô tả các services và resources của một ứng dụng Docker theo cách khai báo, còn **project name** là định danh nhóm để Compose tạo, tìm và quản lý phiên triển khai đó. Một tên project thường xuất phát từ `-p` (ưu tiên cao nhất), kế đến `COMPOSE_PROJECT_NAME`, top-level `name:` và cuối cùng các tên thư mục theo quy tắc CLI.

Đổi project name không chỉ đổi nhãn hiển thị. Nó có thể tạo **containers, networks, named volumes mới**, hoặc khiến `docker compose ps/down` tác động tới nhóm resource khác. Khi chạy song song, tên project khác thường giúp tách service instances và resources mặc định, **nhưng không tự tách host ports, bind mount paths hay external/fixed-name resources**.

Quy trình đáng tin cậy là xác định **Docker context → Compose files/override → effective project name → cấu hình đã nội suy → labels/resources hiện có → `up`/kiểm thử → cleanup có kiểm soát**. Dùng `docker compose config` và `docker compose ls/ps` trước các thao tác có tác động, ổn định project name ở production, đặt tên duy nhất cho CI jobs và bảo vệ dữ liệu volume bằng backup/migration rõ ràng.

## Tài liệu tham khảo

- [Docker Docs — How Compose works](https://docs.docker.com/compose/intro/compose-application-model/): Compose application model, tên file và vai trò services/networks/volumes.
- [Docker Docs — Specify a project name](https://docs.docker.com/compose/how-tos/project-name/): thứ tự ưu tiên `-p`, `COMPOSE_PROJECT_NAME`, `name:` và directory.
- [Docker Docs — Compose CLI reference](https://docs.docker.com/reference/cli/docker/compose/): `-f`, `-p`, `--project-directory` và các environment variables.
- [Docker Docs — Merge Compose files](https://docs.docker.com/compose/how-tos/multiple-compose-files/merge/): merge/override order và đường dẫn tương đối từ file đầu tiên.
- [Docker Docs — Version and name top-level elements](https://docs.docker.com/reference/compose-file/version-and-name/): `version:` obsolete, top-level `name:` và interpolation.
- [Docker Docs — Compose pre-defined environment variables](https://docs.docker.com/compose/how-tos/environment-variables/envvars/): `COMPOSE_FILE`, `COMPOSE_PROJECT_NAME`, `COMPOSE_PROFILES` và các biến điều khiển.
- [Docker Docs — Variable interpolation](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/): `.env`, biến shell, toán tử `${VAR:-default}`.
- [Docker Docs — Set environment variables](https://docs.docker.com/compose/how-tos/environment-variables/set-environment-variables/): `env_file` của service và `environment`.
- [Docker Docs — Docker Compose config](https://docs.docker.com/reference/cli/docker/compose/config/): kiểm tra/chuẩn hóa model và options quan sát.
- [Docker Docs — Docker Compose up](https://docs.docker.com/reference/cli/docker/compose/up/), [ps](https://docs.docker.com/reference/cli/docker/compose/ps/), [ls](https://docs.docker.com/reference/cli/docker/compose/ls/), [down](https://docs.docker.com/reference/cli/docker/compose/down/): vòng đời và phạm vi project.
- [Docker Docs — Compose networking](https://docs.docker.com/compose/how-tos/networking/): default project network và DNS theo service name.
- [Docker Docs — Compose networks reference](https://docs.docker.com/reference/compose-file/networks/): labels, `name`, `external`, internal.
- [Docker Docs — Compose volumes reference](https://docs.docker.com/reference/compose-file/volumes/): volume naming, lifecycle, labels và `external`.
- [Docker Docs — Compose service reference](https://docs.docker.com/reference/compose-file/services/): `ports`, `volumes`, `container_name`, `depends_on`, `healthcheck`.
- [Docker Docs — Docker object labels](https://docs.docker.com/engine/manage-resources/labels/): kiểm tra labels để quản trị resources.
