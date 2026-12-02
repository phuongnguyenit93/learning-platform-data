# Sử dụng `include` để tổ chức nhiều mô hình theo khả năng hỗ trợ

## Mục tiêu và bối cảnh

Trong chương **Ghép và tái sử dụng cấu hình** của module **DEVOPS_DOCKER_COMPOSE**, một hệ thống nhiều container có thể được chia thành các phần do những nhóm khác nhau quản lý: API, cache, database, hàng đợi, worker và công cụ kiểm thử. Mỗi nhóm muốn giữ cấu hình Compose của riêng mình cùng mã nguồn, tệp môi trường, cấu hình dịch vụ và đường dẫn mount; ứng dụng cấp cao hơn cần **sử dụng những mô hình đó như những khối hoàn chỉnh**.

Docker Compose hỗ trợ phần tử **`include:`** ở cấp cao nhất để tham chiếu các Compose file khác. Theo Docker Docs, tính năng này yêu cầu **Docker Compose 2.20.3 trở lên**. Nó khác với việc cung cấp nhiều `-f`: mỗi mục include được nạp như một **mô hình Compose riêng để giải quyết đường dẫn và giá trị mặc định**, sau đó tài nguyên được đưa vào mô hình ứng dụng hiện tại. Điều này giúp các nhóm bảo trì file của mình mà không buộc mọi đường dẫn tương đối phải viết theo thư mục của file Compose gốc.

Bài học này tập trung vào cách dùng `include` **đúng phiên bản, đúng phạm vi và có thể kiểm chứng**, không giả định mọi Docker/Compose cũ hay công cụ Compose tương thích đều hỗ trợ giống nhau.

Sau khi học, bạn có thể:

- Nhận diện khi nào nên chọn `include`, nhiều `-f` hoặc `extends`.
- Khai báo `include` dạng ngắn và dạng dài với `path`, `project_directory`, `env_file`.
- Giải thích **đường dẫn tương đối của mỗi mô hình con**, nguồn biến nội suy và thứ tự xử lý.
- Hiểu cách các service, network, volume, config và secret của mô hình con trở thành tài nguyên của **một ứng dụng Compose kết hợp**.
- Chẩn đoán **trùng tên tài nguyên** mà `include` không tự merge để sửa.
- Dùng `docker compose config` để xác nhận mô hình cuối trước khi tạo container.
- Thực hành stack **API Python + Redis + observer**, trong đó API và Redis thuộc hai thư mục mô hình độc lập, có healthcheck, named volume và file env riêng.
- Đánh giá khả năng hỗ trợ giữa Compose V2, công cụ legacy, CI và những nguồn include từ xa.

**Nguyên tắc quan trọng:** `include` phù hợp cho **ghép các mô hình có phạm vi sở hữu tách biệt**. Nó không tạo một lớp cô lập bảo mật hay Docker project độc lập cho mỗi file được include; tài nguyên cuối cùng vẫn hoạt động trong **một mô hình ứng dụng Compose** mà bạn đem đi `up`.

## 1. Vì sao có `include` khi đã có `-f`?

Một đội phát triển có thể đã có cấu trúc:

~~~text
workspace/
├── compose.yaml
├── teams/
│   ├── api/
│   │   ├── compose.yaml
│   │   └── src/
│   └── data/
│       ├── compose.yaml
│       └── config/
└── tests/
    └── compose.yaml
~~~

Đội API viết:

~~~yaml
# teams/api/compose.yaml
services:
  api:
    build:
      context: ./src
~~~

Đội dữ liệu cũng viết các đường dẫn từ **thư mục của họ**. Nếu root dùng nhiều cờ `-f`:

~~~bash
docker compose -f compose.yaml -f teams/api/compose.yaml -f teams/data/compose.yaml config
~~~

thì theo cơ chế **merge bằng `-f`**, các đường dẫn tương đối của các file được giải quyết theo **file Compose đầu tiên** (hoặc base project directory được chỉ định). Điều này có thể khiến `./src` không trỏ vào `teams/api/src` như tác giả mong đợi.

Với `include`:

~~~yaml
# compose.yaml ở workspace/
include:
  - ./teams/api/compose.yaml
  - ./teams/data/compose.yaml
~~~

mỗi Compose file được include có **project directory riêng** mặc định theo thư mục chứa nó, nên các đường dẫn tương đối trong mô hình API được hiểu theo `teams/api/`, và mô hình dữ liệu được hiểu theo `teams/data/`.

### So sánh ba cơ chế

| Cơ chế | Phù hợp khi | Hành vi cốt lõi |
| --- | --- | --- |
| Nhiều `-f` | Một ứng dụng có base + dev/test/debug override | Các file được **merge theo thứ tự**, có quy tắc ghi đè từng thuộc tính |
| `extends` | Muốn tái sử dụng **cấu hình một service** làm cơ sở | Service kế thừa từ một service khác, có thể override thuộc tính của service đó |
| `include` | Muốn đưa **mô hình con** của một nhóm hoặc một domain vào ứng dụng | Nạp mô hình con với context riêng rồi **sao chép tài nguyên vào model cuối**, không tự merge các tên tài nguyên xung đột |

Cả ba cùng giúp tổ chức YAML nhưng **không thể hoán đổi tùy tiện**. Một file `include` có service tên trùng không phải là cách thay `image` hoặc bổ sung `ports` cho service đó theo kiểu override `-f`.

## 2. Kiểm tra khả năng hỗ trợ trước khi thiết kế

Theo tài liệu Docker về `include`:

- **Docker Compose 2.20.3 trở lên:** hỗ trợ top-level `include` cho mô hình Compose.
- **`docker-compose` V1 legacy:** không nên giả định hỗ trợ `include`; ưu tiên `docker compose` V2 và kiểm tra phiên bản.
- **Docker Engine, Docker Desktop, CI runner, hệ thống dùng Compose-compatible parser khác nhau:** cần **kiểm tra trực tiếp**; một file có thể hợp lệ ở máy tác giả nhưng không được parser ở runner nhận.
- **Include từ Git/OCI hoặc các nguồn từ xa:** có thể được hỗ trợ trong các bản Compose mới, nhưng cú pháp/khả năng truy cập phụ thuộc phiên bản và môi trường. Với bài học này, dùng **đường dẫn local** làm cách triển khai tối thiểu; không coi remote include là tính năng phổ quát cho mọi bản Compose.

Các lệnh kiểm tra:

~~~bash
docker compose version
docker version
docker compose -f compose.yaml config --quiet
~~~

Ở đây `docker compose version` là phép kiểm tra quan trọng nhất cho parser Compose. Nếu báo unknown field `include` hoặc lỗi xử lý file, hãy xác minh **plugin V2 thực sự được gọi**, phiên bản Docker Compose và khả năng hỗ trợ của môi trường.

**Không chữa lỗi tương thích bằng cách lặng lẽ bỏ `include`:** việc đó có thể loại mất cache, secrets, volumes hoặc service được ứng dụng phụ thuộc vào, khiến model không tương đương. Khi runner chưa hỗ trợ, cần **nâng Compose** hoặc thiết kế phương án tương thích riêng đã được kiểm thử, chẳng hạn một Compose file được tổng hợp trước bằng quy trình được kiểm soát.

## 3. Cú pháp ngắn: include một hoặc nhiều mô hình con

Ví dụ root:

~~~yaml
name: demo-app

include:
  - ./components/cache/compose.yaml
  - ./components/api/compose.yaml

services:
  worker:
    image: alpine:3.21
    command: ["sleep", "3600"]
    depends_on:
      - api
~~~

`include:` nằm ở **cấp cao nhất**, cùng cấp với `services:`, `networks:`, `volumes:`, `configs:` và `secrets:`, không phải nằm bên trong service `worker`.

Tác dụng:

1. Compose phân tích `components/cache/compose.yaml` như một mô hình con.
2. Compose phân tích `components/api/compose.yaml` như một mô hình con khác.
3. Các tài nguyên của hai mô hình con được đưa vào ứng dụng `demo-app`.
4. Service `worker` có thể tham chiếu `api` qua `depends_on` dù `api` được định nghĩa ở file được include.

Đây là **tham chiếu chéo giữa các service** trong mô hình cuối. Bạn không cần tạo network external chỉ để `worker` tìm thấy `api` nếu tất cả cùng dùng mạng mặc định của ứng dụng và không có cấu hình cô lập khác.

### Một mô hình ứng dụng, không phải ba lần `up`

~~~mermaid
flowchart TD
    R["Root compose.yaml<br/>name: demo-app"] --> I["include mô hình cache"]
    R --> J["include mô hình api"]
    I --> C["Service cache<br/>Volume cache_data"]
    J --> A["Service api"]
    R --> W["Service worker"]
    C --> M["Model Compose cuối<br/>demo-app"]
    A --> M
    W --> M
    M --> U["docker compose up -d"]
~~~

Việc mỗi include được nạp như một mô hình riêng **phục vụ parsing, đường dẫn và môi trường**, không có nghĩa Compose tự tạo các project `cache_project`, `api_project` và `demo-app` độc lập. Khi chạy `docker compose up -d` ở root, các service thuộc model cuối được tạo và quản lý theo project hiện tại.

**Hệ quả:** `docker compose down` từ root có thể gỡ container/network của những service lấy từ include; named volumes thông thường được giữ trừ khi dùng `--volumes`. Đừng chạy `down -v` ở root khi các mô hình con chứa dữ liệu database cần bảo toàn.

## 4. Quy tắc đường dẫn của mô hình được include

Đây là lợi ích nổi bật nhất khi chia file theo team/domain.

Giả sử:

~~~text
workspace/
├── compose.yaml
└── components/
    └── api/
        ├── compose.yaml
        ├── app.py
        ├── api.env
        └── .env
~~~

Trong `components/api/compose.yaml`:

~~~yaml
services:
  api:
    image: python:3.12-alpine
    command: ["python", "/opt/app/app.py"]
    volumes:
      - ./app.py:/opt/app/app.py:ro
    env_file:
      - ./api.env
~~~

Khi root include `./components/api/compose.yaml`, những đường dẫn `./app.py`, `./api.env` trong file API được giải quyết theo thư mục **`components/api/`**, không theo `workspace/`.

Cơ chế này giúp file API **tự đứng vững về đường dẫn** khi nhóm API bảo trì code và cấu hình của mình.

| Nguồn đường dẫn | Với nhiều `-f` | Với `include` |
| --- | --- | --- |
| File base ở root | Dựa trên base project directory của file đầu tiên | Root dùng project directory của root |
| File API ở `components/api/` | Các path trong override thường dựa trên **thư mục file đầu tiên** | Path trong mô hình API dựa trên **project directory của API** |
| Bind mount `./app.py` trong file API | Có nguy cơ trỏ nhầm root `app.py` | Trỏ `components/api/app.py` theo mặc định |
| Service `env_file: ./api.env` | Giải quyết theo base của tập `-f` | Giải quyết theo thư mục mô hình được include |
| Build context `./src` trong file API | Cần tính lại theo base của tập `-f` | Mặc định nằm trong thư mục API |

**Lưu ý:** Nếu mô hình con dùng đường dẫn tuyệt đối, symlink, Docker context khác hoặc long syntax đặt `project_directory` tường minh, cần xem lại đường dẫn thực tế. Không nên suy đoán từ vị trí terminal hiện tại.

Kiểm tra đường dẫn bằng:

~~~bash
docker compose -f compose.yaml config
~~~

Đầu ra chuẩn hóa có thể hiển thị các nguồn bind, `env_file` hoặc build context đã được giải quyết. Khi đã `up`, có thể dùng `docker inspect` trên container thật để xác minh mount source. Đừng tự sửa đường dẫn chỉ vì file được include “nằm sâu hơn”.

## 5. Cú pháp dài: `path`, `project_directory`, `env_file`

Khi cần tùy biến cách phân tích một mô hình con, có thể dùng dạng mapping:

~~~yaml
include:
  - path: ./components/api/compose.yaml
    project_directory: ./components/api
    env_file: ./components/api/.env
~~~

Ý nghĩa:

- `path` **bắt buộc trong cú pháp dài**, chỉ ra file Compose hoặc danh sách file cần đưa vào.
- `project_directory` đặt base directory để xử lý đường dẫn tương đối trong mô hình con; mặc định là thư mục của Compose file được include.
- `env_file` cung cấp giá trị mặc định cho **nội suy biến trong mô hình con**, mặc định có thể là `.env` trong project directory của mô hình đó.

Trong ví dụ, cả hai trường `project_directory` và `env_file` được viết tường minh để người bảo trì hiểu nguồn đường dẫn và giá trị. Khi thực hành hãy kiểm tra bằng `config` trên phiên bản Compose đang dùng, nhất là khi dùng các tệp ở nhiều thư mục.

### 5.1. `path` có thể là danh sách file

Một mô hình con tự có biến thể dev:

~~~text
workspace/
├── compose.yaml
└── components/
    └── api/
        ├── compose.yaml
        ├── compose.dev.yaml
        └── .env
~~~

Root có thể include **một mô hình API được merge từ nhiều file**:

~~~yaml
include:
  - path:
      - ./components/api/compose.yaml
      - ./components/api/compose.dev.yaml
    project_directory: ./components/api
~~~

Trong mục include đó, `compose.yaml` và `compose.dev.yaml` của API được ghép **với nhau** thành mô hình con theo quy tắc nhiều file. Sau đó tài nguyên của mô hình con mới được đưa vào model root.

Điều này **khác** với việc hai mô hình con cùng khai báo `services.api` độc lập rồi chờ Compose tự merge. Nếu cần override của cùng một service, hãy dùng **danh sách `path` trong cùng một mục include** hoặc một chiến lược override đã được hỗ trợ/kiểm chứng.

### 5.2. `env_file` có thể là danh sách

~~~yaml
include:
  - path: ./components/api/compose.yaml
    project_directory: ./components/api
    env_file:
      - ./components/api/.env
      - ./components/api/dev.env
~~~

Các env file ở đây cung cấp **giá trị cho nội suy** của mô hình con. Chúng không tự đặt mọi khóa thành biến môi trường trong container.

Phân biệt ba hình thức:

| Vị trí | Tác dụng |
| --- | --- |
| `include[].env_file` | Giá trị mặc định cho **nội suy mô hình được include** |
| `services.api.env_file` | Đưa các `KEY=VALUE` vào **môi trường container api** |
| `docker compose --env-file FILE` | Cung cấp biến cho **CLI/project nội suy**; có thể ghi đè các giá trị mặc định của mô hình con theo quy tắc nguồn |

Nếu định dùng env file chứa token thật, nhớ rằng **nội suy không phải cơ chế bảo mật secrets**. `docker compose config` và thông tin container có thể hiển thị giá trị được nội suy vào environment/command. Với bí mật, xem xét `secrets` và hệ thống quản lý credential phù hợp.

## 6. Biến nội suy giữa root và mô hình con

Theo Docker Docs, một file được include có thể lấy giá trị mặc định từ `.env` trong thư mục mô hình con. **Môi trường của project gọi include có thể ghi đè những giá trị mặc định đó.**

Ví dụ mô hình API có:

~~~dotenv
# components/api/.env
API_HOST_PORT=18195
APP_LABEL=team-api
~~~

Và file `components/api/compose.yaml`:

~~~yaml
services:
  api:
    image: python:3.12-alpine
    environment:
      APP_LABEL: "${APP_LABEL:-api-default}"
    ports:
      - "127.0.0.1:${API_HOST_PORT:-18195}:8000"
~~~

Khi root include mô hình, các biến này được dùng để nội suy. Nếu có nguồn ở project/shell gọi Compose với giá trị cao hơn, giá trị từ mô hình API có thể bị override.

**Không nhầm điều này với service `env_file`:** file `.env` dùng cho nội suy không tự đặt `API_HOST_PORT` thành một biến trong container. Trong ví dụ, `APP_LABEL` có mặt trong container vì nó được khai báo qua `services.api.environment`.

### Cách kiểm tra thay vì suy đoán

~~~bash
docker compose -f compose.yaml config
docker compose -f compose.yaml config --environment
~~~

Lệnh `config` cho thấy host port và `APP_LABEL` sau nội suy. `config --environment` cung cấp góc nhìn về các biến dùng để nội suy Compose; nó **không phải** danh sách đầy đủ environment cuối cùng của mọi container.

Nếu truyền biến từ shell hoặc `--env-file`, hãy ghi nhận chính xác nguồn dùng trong CI. **Không in các giá trị nhạy cảm** vào terminal ghi log công khai.

### Biến bắt buộc nên báo lỗi rõ ràng

Khi mô hình con bắt buộc một giá trị:

~~~yaml
services:
  api:
    environment:
      API_BASE_URL: "${API_BASE_URL:?Set API_BASE_URL}"
~~~

Nếu giá trị thiếu, Compose có thể báo lỗi ngay ở giai đoạn nội suy. Đây là hành vi hữu ích để tránh dựng stack sai. Nhưng khi nhiều nhóm cùng tham gia, đừng bắt buộc những biến không cần thiết ở mọi môi trường.

Giá trị nội suy được giải quyết trong khi Compose phân tích từng mô hình; không thể giả định file root sẽ “sửa” mọi lỗi thiếu biến trong mô hình con sau khi đã bắt đầu include.

## 7. Xung đột tên tài nguyên: `include` không phải cơ chế merge override

Theo Compose Specification, sau khi xử lý mô hình chính, Compose đưa tài nguyên từ từng mô hình include vào. **Nếu tên tài nguyên xung đột, Compose không cố tự merge những định nghĩa đó như nhiều `-f`.** Tùy phiên bản, bạn có thể thấy cảnh báo hoặc lỗi; tuyệt đối không xem kết quả xung đột là cơ chế ghi đè có bảo đảm.

Ví dụ không nên làm:

~~~yaml
# Root compose.yaml
include:
  - ./components/cache/compose.yaml

services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--save", ""]
~~~

Nếu `components/cache/compose.yaml` đã định nghĩa `services.cache`, root lại khai báo `services.cache`, hai nguồn tranh cùng tên tài nguyên. Đừng kỳ vọng `command` trong root tự override an toàn cho file cache.

Thay vào đó:

- **Phương án 1:** sửa chính mô hình cache thuộc quyền sở hữu của nhóm cache.
- **Phương án 2:** tạo một **file override dành riêng cho mô hình con** rồi dùng `include.path` dạng danh sách để merge trước khi include.
- **Phương án 3:** khi phù hợp với phiên bản Compose, dùng cơ chế override tổng thể đã được tài liệu hóa và kiểm tra model cuối; không dựa vào một trường trùng tên không chủ đích.

### Các kiểu trùng tên cần đánh giá

| Loại tài nguyên | Ví dụ xung đột | Cách phòng tránh |
| --- | --- | --- |
| Service | Hai nhóm cùng khai báo `services.api` | Đặt tên theo domain, ví dụ `payments-api`, `catalog-api` |
| Network | Hai include đều khai báo `networks.backend` với cấu hình khác | Quy ước tên network thuộc đúng domain hoặc thống nhất một nguồn sở hữu |
| Volume | Hai include cùng khai báo `volumes.data` | Tên logical riêng, cân nhắc tài nguyên dùng chung được quản lý rõ |
| Config/secret | Hai include cùng khai báo `secrets.db_password` | Tách quyền sở hữu, không nhân bản khai báo secret tùy tiện |
| Published host port | Hai service khác tên cùng dùng host port `18195` | Đây là **xung đột runtime**; `config` có thể hợp lệ nhưng `up` lỗi bind |

**Hai lớp xung đột khác nhau:**

1. **Xung đột tên tài nguyên khi nạp include** có thể được phát hiện khi `docker compose config`.
2. **Xung đột host port, container name hoặc tài nguyên runtime** có thể chỉ xuất hiện khi `up`.

Vì vậy, phải kiểm tra **model** và **runtime**; việc `config --quiet` thành công không có nghĩa mọi cổng sẽ trống.

## 8. Include đệ quy và quản lý phụ thuộc theo nhóm

Một file được include có thể tiếp tục có `include`:

~~~text
workspace/
├── compose.yaml
└── components/
    ├── api/
    │   ├── compose.yaml
    │   └── tracing/
    │       └── compose.yaml
    └── cache/
        └── compose.yaml
~~~

Ví dụ:

~~~yaml
# workspace/compose.yaml
include:
  - ./components/api/compose.yaml
  - ./components/cache/compose.yaml
~~~

~~~yaml
# components/api/compose.yaml
include:
  - ./tracing/compose.yaml

services:
  api:
    image: python:3.12-alpine
~~~

Compose xử lý `include` **đệ quy** để nạp các thành phần sâu hơn. Mỗi file có thể tiếp tục dựa trên thư mục/project directory của chính mô hình được include.

**Không tạo vòng include:** A include B, B include A. Dù Compose có thể phát hiện hoặc báo lỗi khác nhau theo phiên bản, vòng phụ thuộc file không có ý nghĩa triển khai và gây khó quản lý. Cũng tránh include cùng một mô hình theo nhiều đường dẫn gây trùng tên tài nguyên.

### Quy ước sở hữu hợp lý

- Mỗi nhóm sở hữu Compose file của domain mình cùng các tệp source, env/config và hướng dẫn kiểm tra.
- Root chỉ quyết định **chọn domain nào** và điều phối các quan hệ cần thiết, không sao chép định nghĩa service.
- Service name nên có quy ước tránh va chạm ở model cuối.
- Network/volume dùng chung cần có **chủ sở hữu rõ ràng**.
- Mỗi include phải có đường dẫn tương đối mang tính portable; không gắn cố định đường dẫn tuyệt đối máy cá nhân.

**Cần nhớ:** include đệ quy không biến mỗi nhánh thành vùng bảo mật riêng. Những service cùng một network vẫn có thể liên lạc; khi muốn phân tách mạng, phải khai báo `networks` cụ thể. Một root model có thể đưa các service từ nhiều nhóm vào **cùng default network**.

## 9. Lab: root include API, Redis và kiểm tra chéo từ observer

Bài lab dựng ba service, được tổ chức trong **ba phạm vi nguồn file**:

- **Root:** khai báo `include` cho hai nhóm và service `observer` để kiểm tra startup.
- **Nhóm cache:** khai báo Redis, healthcheck và named volume `cache_data`.
- **Nhóm API:** khai báo Python HTTP server, file `app.py`, service `env_file` và `.env` dành cho nội suy, healthcheck và published port.

Khi root `up`, cả ba service thuộc một project tên **`include-lab`**. API được phép dùng hostname `cache` qua Docker network; observer có thể phụ thuộc vào API dù hai service nằm ở Compose file khác nhau.

**Điều kiện:** Docker Engine/Desktop và Docker Compose **2.20.3+**, có thể pull `redis:7-alpine`, `python:3.12-alpine`; cổng TCP `18195` trên Docker host đang trống. Làm trong thư mục lab riêng, không dùng dữ liệu thật hoặc secrets thật.

### Bước 1: Tạo cấu trúc thư mục

~~~text
include-lab/
├── compose.yaml
└── components/
    ├── cache/
    │   └── compose.yaml
    └── api/
        ├── compose.yaml
        ├── .env
        ├── api.env
        └── app.py
~~~

Mỗi file nguồn nằm **bên cạnh Compose file của domain** tương ứng. Đặc biệt, `./app.py` và `./api.env` trong mô hình API sẽ được giải quyết tại `components/api/`, không phải thư mục root.

### Bước 2: Tạo `components/cache/compose.yaml`

~~~yaml
services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - cache_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 6

volumes:
  cache_data:
~~~

Redis dùng named volume để giữ dữ liệu qua các lần container được tạo lại. Mô hình cache **không publish port 6379 ra host**; API sẽ dùng hostname `cache` và container port `6379`.

### Bước 3: Tạo môi trường của mô hình API

File **`components/api/.env`** (mặc định phục vụ nội suy trong mô hình include):

~~~dotenv
API_HOST_PORT=18195
APP_LABEL=team-api
~~~

File **`components/api/api.env`** (được service nạp vào môi trường container):

~~~dotenv
APP_MODE=development
~~~

Phân biệt:

- `APP_LABEL` được nội suy qua `environment:` của service API.
- `API_HOST_PORT` chỉ điều khiển **host port** trong Compose, không tự xuất hiện trong container.
- `APP_MODE` được đưa vào container do `services.api.env_file`.
- Cả ba giá trị trong bài đều **không nhạy cảm**; không đưa token/password thật vào các file demo.

### Bước 4: Tạo `components/api/app.py`

~~~python
import os
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        # Không in headers hoặc dữ liệu nhạy cảm trong lab.
        pass

    def send_text(self, code, body):
        payload = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        if self.path == "/healthz":
            self.send_text(200, "alive\n")
            return

        if self.path not in ("/", "/readyz"):
            self.send_text(404, "not-found\n")
            return

        try:
            with socket.create_connection(
                (os.environ.get("CACHE_HOST", "cache"), 6379),
                timeout=2
            ) as connection:
                connection.sendall(b"PING\r\n")
                reply = connection.recv(64)
            ready = reply.startswith(b"+PONG")
        except OSError:
            ready = False

        if not ready:
            self.send_text(503, "cache-unavailable\n")
            return

        if self.path == "/readyz":
            self.send_text(200, "ready\n")
            return

        label = os.environ.get("APP_LABEL", "missing")
        mode = os.environ.get("APP_MODE", "missing")
        self.send_text(
            200,
            f"label={label}\nmode={mode}\ncache=+PONG\n"
        )

print("api: listening on 8000", flush=True)
ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

Ứng dụng có **hai mức kiểm tra**:

- `/healthz`: chỉ kiểm tra Python HTTP server còn trả lời.
- `/readyz`: kiểm tra Redis phản hồi `PING` với timeout; phù hợp với lab có API phụ thuộc Redis.

API không dùng credential thật. Endpoint `/` chỉ in biến demo và kết quả Redis PING; với hệ thống thực tế, không xuất thông tin cấu hình nội bộ hoặc secret ra HTTP response.

### Bước 5: Tạo `components/api/compose.yaml`

~~~yaml
services:
  api:
    image: python:3.12-alpine
    command: ["python", "-u", "/opt/demo/app.py"]
    volumes:
      - ./app.py:/opt/demo/app.py:ro
    env_file:
      - ./api.env
    environment:
      CACHE_HOST: cache
      APP_LABEL: "${APP_LABEL:-api-default}"
    ports:
      - "127.0.0.1:${API_HOST_PORT:-18195}:8000"
    depends_on:
      cache:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/readyz', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 5
~~~

**Điểm quan trọng về path:** file Compose của API đang viết `./app.py` và `./api.env`, không viết `./components/api/app.py`. Với `include`, cả hai sẽ trỏ vào đúng thư mục API nhờ context riêng của mô hình con.

**Điểm quan trọng về `depends_on`:** dù `cache` được định nghĩa trong một Compose file khác, service API có thể khai báo quan hệ phụ thuộc với `cache` trong **mô hình kết hợp cuối cùng**.

### Bước 6: Tạo `compose.yaml` ở root

~~~yaml
name: include-lab

include:
  - ./components/cache/compose.yaml
  - ./components/api/compose.yaml

services:
  observer:
    image: python:3.12-alpine
    command:
      - python
      - -u
      - -c
      - |
        import time
        print("observer: api healthy", flush=True)
        time.sleep(3600)
    depends_on:
      api:
        condition: service_healthy
~~~

Root không khai báo lại `cache` hoặc `api`. Nó **chọn hai mô hình con**, rồi bổ sung service `observer` có dependency tới API.

Không cần đặt `networks:` trong ví dụ vì ba service dùng mạng mặc định của ứng dụng kết hợp, nhưng một hệ thống thật có thể cần `frontend`/`backend` tách biệt. Nếu tách mạng, phải kiểm tra các service cần liên lạc có mạng dùng chung.

### Bước 7: Dùng `config` kiểm tra model trước khi chạy

Trong thư mục `include-lab/`:

~~~bash
docker compose version
docker compose -f compose.yaml config --quiet
docker compose -f compose.yaml config --services
docker compose -f compose.yaml config --volumes
docker compose -f compose.yaml config
~~~

Kỳ vọng:

| Điều cần kiểm chứng | Kết quả mong đợi |
| --- | --- |
| `config --services` | Có `cache`, `api`, `observer` |
| `config --volumes` | Có `cache_data` |
| Image cache | `redis:7-alpine` |
| Image API và observer | `python:3.12-alpine` |
| API volume source | **`components/api/app.py`** |
| API service `env_file` | **`components/api/api.env`** |
| API environment `APP_LABEL` | `team-api` theo included `.env`, nếu không có nguồn ưu tiên cao hơn |
| API published port | Host loopback `18195` → container `8000` |
| API dependency | `cache` healthy |
| Observer dependency | `api` healthy |

**Đừng chạy `up` ngay nếu đường dẫn `app.py` bị giải quyết về root**, nếu thiếu service hoặc port khác mong đợi. `config` là bước quan trọng để kiểm tra sự khác nhau giữa `include` và `-f`.

Nếu shell/project đang có `API_HOST_PORT` hoặc `APP_LABEL` đã được đặt, giá trị đó có thể có ưu tiên cao hơn file `.env` của mô hình con. Kiểm tra biến môi trường gọi Compose và kết quả `config` trước khi quy kết đây là lỗi `include`.

### Bước 8: Khởi động và xác minh giao tiếp liên service

~~~bash
docker compose -f compose.yaml up -d
docker compose -f compose.yaml ps
docker compose -f compose.yaml logs --tail=25 cache api observer
docker compose -f compose.yaml exec cache redis-cli PING
~~~

Kết quả:

- Redis healthy khi `redis-cli ping` trả thành công.
- API được start sau khi cache healthy; healthcheck API gọi `/readyz`.
- Observer được start sau khi API healthy, log có `observer: api healthy`.
- Redis không publish host port; API dùng Docker DNS `cache:6379` để gọi.

Kiểm tra từ Docker host:

~~~bash
curl -i http://127.0.0.1:18195/healthz
curl -i http://127.0.0.1:18195/readyz
curl -i http://127.0.0.1:18195/
~~~

Kỳ vọng response `/` có dạng:

~~~text
label=team-api
mode=development
cache=+PONG
~~~

Đây là dữ liệu demo không nhạy cảm. Nếu máy đang dùng Docker context remote hoặc cổng được override, phải sử dụng địa chỉ/port đã kiểm tra bằng `docker compose port api 8000` ở đúng host.

### Bước 9: Chứng minh bind mount được giải quyết theo thư mục API

Lấy container ID của API:

~~~bash
docker compose -f compose.yaml ps -q api
~~~

Dùng **ID thực tế** từ lệnh trên:

~~~bash
docker inspect --format '{{range .Mounts}}{{println .Type .Source .Destination}}{{end}}' <API_CONTAINER_ID>
~~~

Kết quả dự kiến có mount kiểu `bind` với:

~~~text
.../include-lab/components/api/app.py   /opt/demo/app.py
~~~

Đường dẫn host cụ thể khác nhau theo OS và Docker context, nhưng **nó phải kết thúc ở `components/api/app.py`**, không phải `include-lab/app.py`.

Có thể kiểm tra biến ứng dụng **không nhạy cảm** trong API:

~~~bash
docker compose -f compose.yaml exec api python -c "import os; print(os.getenv('APP_MODE'), os.getenv('APP_LABEL'))"
~~~

Kết quả thông thường là `development team-api`. Không thực hiện kiểu `printenv` toàn bộ đối với ứng dụng thật có thông tin xác thực.

### Bước 10: Thử thay đổi biến nội suy của mô hình con

Không sửa đường dẫn; điều chỉnh nguồn biến nội suy **ở môi trường gọi Compose** hoặc dùng `--env-file` root có chủ đích.

Ví dụ với shell POSIX, chỉ để **xem config**:

~~~bash
API_HOST_PORT=18196 APP_LABEL=api-from-root docker compose -f compose.yaml config
~~~

Trong model in ra, `api` có thể đổi thành `APP_LABEL=api-from-root`, published host port `18196` do môi trường gọi Compose ưu tiên cao hơn giá trị mặc định của mô hình include.

**Không chạy `up` với cùng project và port khác mà không xem trước tác động**: khi port mapping đổi, Compose có thể recreate API. Với PowerShell, cách đặt biến môi trường có cú pháp khác; hãy đặt biến ở scope phiên shell phù hợp rồi gỡ sau kiểm thử.

Nếu muốn thử đường dài, có thể thay root include bằng dạng:

~~~yaml
include:
  - path: ./components/cache/compose.yaml
  - path: ./components/api/compose.yaml
    project_directory: ./components/api
    env_file: ./components/api/.env
~~~

Sau đó chạy `config --quiet` và `config` để kiểm tra lại. Vì lab vốn có `.env` trong thư mục API, không bắt buộc phải dùng cú pháp dài nếu không cần thay đổi project directory hoặc nguồn biến.

### Bước 11: Kiểm chứng dữ liệu Redis được giữ khi `down` bình thường

Ghi một khóa:

~~~bash
docker compose -f compose.yaml exec cache redis-cli SET include_lesson "persisted"
docker compose -f compose.yaml exec cache redis-cli GET include_lesson
~~~

Dừng và gỡ project:

~~~bash
docker compose -f compose.yaml down
~~~

Root `down` quản lý cả những service có nguồn từ include. Named volume `cache_data` được giữ theo mặc định. Dựng lại:

~~~bash
docker compose -f compose.yaml up -d
docker compose -f compose.yaml exec cache redis-cli GET include_lesson
~~~

Redis thường trả `"persisted"` nhờ AOF và named volume. **Đừng nhầm việc file Compose của Redis ở thư mục riêng với việc dữ liệu Redis được bảo vệ trước mọi lệnh `down -v`.**

Chỉ khi dữ liệu lab đã hoàn toàn có thể xóa, dọn:

~~~bash
docker compose -f compose.yaml down --volumes
~~~

Lệnh có thể xóa named volume của project và dữ liệu Redis. Không dùng `--volumes` trên hệ thống chứa dữ liệu cần bảo toàn.

## 10. Bài thử xung đột và cách sửa đúng

Giả sử bạn thêm vào root (chỉ thử trong file riêng, không sửa mô hình lab đang chạy):

~~~yaml
# compose.conflict.yaml — chỉ dùng để kiểm tra cấu hình
name: include-lab

include:
  - ./components/cache/compose.yaml

services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--save", ""]
~~~

Thử **chỉ `config`**:

~~~bash
docker compose -f compose.conflict.yaml config
~~~

Compose có thể báo xung đột tên `cache` hoặc đưa ra cảnh báo/lỗi tùy bản; **không thể coi nó như một phép override được hỗ trợ**. Đừng chạy `up` với mô hình không rõ kết quả.

Nếu muốn tùy biến Redis trong phạm vi **một mô hình con**, có thể tạo `components/cache/compose.dev.yaml`:

~~~yaml
services:
  cache:
    environment:
      CACHE_MODE: dev
~~~

Sau đó root dùng:

~~~yaml
name: include-lab

include:
  - path:
      - ./components/cache/compose.yaml
      - ./components/cache/compose.dev.yaml
    project_directory: ./components/cache
  - ./components/api/compose.yaml

services:
  observer:
    image: python:3.12-alpine
    command: ["sleep", "3600"]
    depends_on:
      api:
        condition: service_healthy
~~~

Ở đây `cache` được **merge bên trong cùng một mục include** trước khi đưa vào model root, vì vậy `CACHE_MODE` bổ sung vào service cache là một tùy biến có chủ đích. Tuy nhiên biến demo `CACHE_MODE` **không tự làm Redis thay đổi hành vi**; ứng dụng image phải đọc và xử lý biến đó.

Đây là phương pháp đúng hơn việc root lặp lại `services.cache` rồi hy vọng một cơ chế tự hợp nhất không được đảm bảo.

## 11. Include, nhiều `-f` và override của toàn ứng dụng

Một ứng dụng phức tạp có thể kết hợp cả hai ý tưởng:

- **Root `include`** những mô hình con có trách nhiệm sở hữu rõ.
- **`-f` ở cấp root** để tạo cấu hình dùng cho dev/test hoặc debug, khi phiên bản Compose hỗ trợ cơ chế kết hợp đó như tài liệu mô tả.
- **`include.path` là danh sách** khi muốn override trực tiếp một mô hình con **trước khi** sao chép nó vào model root.

Tuy nhiên, cần tách rõ ba thời điểm:

~~~mermaid
flowchart TD
    A["Root compose.yaml + root overrides từ -f"] --> B["Parse, nội suy và merge phần root"]
    C["Include sub-model API<br/>project_directory riêng"] --> D["Parse/merge mô hình API"]
    E["Include sub-model Cache<br/>project_directory riêng"] --> F["Parse/merge mô hình Cache"]
    B --> G["Đưa resource include vào model cuối"]
    D --> G
    F --> G
    G --> H["Kiểm tra trùng tên tài nguyên"]
    H --> I["docker compose config"]
    I --> J["docker compose up"]
~~~

Tài liệu Compose mô tả include được xử lý **sau khi mô hình chính đã được parse/merge**. Các tình huống override service **đến từ include** có hành vi riêng được nêu trong hướng dẫn nhiều file; nếu dựa vào một biến thể override nâng cao, hãy viết test `docker compose config` cho đúng phiên bản bạn triển khai. Không suy đoán mọi tổ hợp của root override, include đệ quy và profiles sẽ hoạt động giống nhau ở mọi parser.

Một quy tắc thiết kế dễ bảo trì là:

- **Dùng `-f`** khi các file thật sự là những lớp **của cùng một model** và cần ghi đè có thứ tự.
- **Dùng `include`** khi các mô hình của team/domain có **đường dẫn, biến mặc định và vòng đời mã nguồn riêng**.
- **Dùng `extends`** khi mục tiêu chỉ là kế thừa/tái sử dụng một service.
- **Không coi include là một cơ chế namespace.** Service/volume/network có thể trùng tên sau khi đưa vào ứng dụng kết hợp.

## 12. Lưu ý về network, volumes và secrets khi include

### 12.1. Network

Nếu các service đều dùng default network trong model cuối, API có thể kết nối Redis qua hostname `cache`. Nhưng nếu các mô hình con tự định nghĩa những network riêng:

~~~yaml
services:
  api:
    networks: [api_private]

networks:
  api_private:
    internal: true
~~~

và cache chỉ ở `cache_private`, API sẽ **không tự liên lạc** được với cache nếu không có network chung. `include` không tự nối những network chỉ vì service có `depends_on`.

Nếu cần frontend/backend rõ ràng, hãy thiết kế các network và service attachments ở một nguồn sở hữu phù hợp; sau đó xác minh model và kết nối thật.

### 12.2. Volume và dữ liệu bền vững

Mô hình cache khai báo:

~~~yaml
volumes:
  cache_data:
~~~

Khi include vào root, `cache_data` trở thành tài nguyên của model kết hợp. Named volume do Compose quản lý thường có tên gắn với **project root**, ví dụ `include-lab_cache_data`, không tự phân biệt theo thư mục `components/cache`.

- `docker compose down`: giữ named volume theo mặc định.
- `docker compose down --volumes`: có thể **xóa** named volume và dữ liệu Redis.
- `external: true`: tài nguyên có vòng đời ngoài project và không được Compose xóa bằng `down -v`, nhưng phải tồn tại và được quản lý riêng.

Nếu hai mô hình include cùng khai báo `volumes.data`, hãy sửa **xung đột tên logic** hoặc quy ước ownership; đừng chỉ đổi tên file Compose mà kỳ vọng volume tự tách namespace.

### 12.3. Secrets và configs

Một mô hình API có thể khai báo:

~~~yaml
services:
  api:
    secrets:
      - api_token

secrets:
  api_token:
    file: ./.private/api_token.txt
~~~

Đường dẫn secret file `./.private/api_token.txt` trong mô hình API sẽ được giải quyết theo project directory của API. Nhưng **include không tự mã hóa secret file trên host**, không tự thu hồi token và không hạn chế người có quyền quản trị Docker Engine.

Tương tự, `configs` có thể được copy vào model root và được cấp cho những service phù hợp. Kiểm tra xung đột tên `configs`/`secrets`, không commit secret thật vào Git, và đừng đăng kết quả `config` hoặc `inspect` chứa giá trị nhạy cảm.

## 13. Remote include và rủi ro chuỗi cung ứng

Một số phiên bản Docker Compose mới hỗ trợ tham chiếu Compose file từ **Git hoặc OCI artifacts**. Đây là khả năng hữu ích cho tái sử dụng mô hình có phiên bản, nhưng cần cân nhắc:

1. **Khả năng hỗ trợ:** kiểm tra phiên bản/cú pháp thực tế; không đưa ví dụ remote vào pipeline cũ mà chưa thử `config`.
2. **Nguồn đáng tin cậy:** mô hình remote có thể đề xuất privileged container, mount Docker socket, published port, secrets hoặc quyền truy cập host.
3. **Tính tái tạo:** ưu tiên tham chiếu có version cố định/digest/commit thay vì nhánh thay đổi liên tục, theo cơ chế của nguồn remote hỗ trợ.
4. **Khả năng truy cập:** CI có thể thiếu network hoặc credential để tải nguồn remote.
5. **Thay đổi không báo trước:** file remote bị cập nhật có thể thay đổi service, image, ports và volumes mà root không sửa.
6. **Kiểm tra cấu hình đã nạp:** review source, chạy `config` trong môi trường an toàn và áp dụng chính sách kiểm tra image/secret/mount.

Dùng include từ xa **không phải** một quy tắc bảo mật. Với stack quan trọng, cần quản lý trust, pinning, review và quy trình release tương tự mọi dependency mã nguồn khác.

## 14. Quy trình chẩn đoán khi include không hoạt động

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| `include` bị báo không hỗ trợ/unknown field | Plugin Docker Compose quá cũ hoặc parser khác không hỗ trợ | Xác nhận `docker compose version`, dùng Compose 2.20.3+ |
| Không tìm được file được include | Sai đường dẫn ở root hoặc project directory | Kiểm tra vị trí thực của file; dùng path relative rõ ràng |
| API không tìm thấy `app.py` | Hiểu sai path giữa `-f` và `include`; bind mount sai | Kiểm tra `config`, `inspect .Mounts`, source theo thư mục mô hình con |
| Biến `APP_LABEL` khác file `.env` của API | Môi trường root/shell ghi đè giá trị mặc định | Kiểm tra các nguồn nội suy và `config --environment` |
| API thiếu `APP_MODE` | Nhầm `include[].env_file` với `services.api.env_file` | Cấp biến ở service `env_file` hoặc `environment` |
| Hai include cùng khai báo `services.api` | Trùng tên resource | Đổi tên theo domain hoặc merge override **trong cùng một include.path** |
| Service root không gọi được cache | Không có network dùng chung, Redis chưa healthy hoặc sai service name | Kiểm tra `networks`, `depends_on`, Redis `PING` và Docker DNS |
| `config` thành công nhưng `up` lỗi host port | Tranh published port với container/tiến trình khác | `docker ps`, đổi port host; `config` không giữ chỗ port |
| Mỗi team tưởng có project/volume riêng sau include | Include không tạo project Docker độc lập | Xác định project root, network/volume cuối, chính sách data ownership |
| `down -v` làm mất dữ liệu Redis | Root model bao gồm cả volume cache | Backup/kiểm tra volume và chỉ dùng `-v` khi được phép reset |
| Include đệ quy gây xung đột | Cùng mô hình được nạp nhiều lần hoặc vòng tham chiếu | Loại trùng, chuẩn hóa ownership, tránh vòng include |
| File được include hoạt động local nhưng CI lỗi | Phiên bản Compose, đường dẫn, nguồn env hoặc quyền runner khác | Pin yêu cầu phiên bản, test `config --quiet` trên CI |
| Chuyển từ include sang `-f` làm bind mount sai | `-f` giải quyết path theo file đầu tiên | Điều chỉnh path, hoặc giữ `include` khi domain cần path riêng |
| Remote include không tải được | Thiếu mạng, chứng thực hoặc cú pháp chưa được hỗ trợ | Kiểm tra phiên bản/khả năng truy cập, dùng nguồn local đã pin khi cần |
| Model cuối chứa secret mount không mong đợi | Một mô hình con đã cấp secret hoặc mount quá rộng | Review file include, `config`, runtime mounts; áp dụng least privilege |

### Chuỗi kiểm tra khuyến nghị

~~~bash
# 1. Phiên bản hỗ trợ include?
docker compose version

# 2. Root include những gì, và model cuối hợp lệ không?
docker compose -f compose.yaml config --quiet
docker compose -f compose.yaml config

# 3. Service/network/volume nào đã được đưa vào?
docker compose -f compose.yaml config --services
docker compose -f compose.yaml config --networks
docker compose -f compose.yaml config --volumes

# 4. Nếu đã up, container và trạng thái thật?
docker compose -f compose.yaml ps -a
docker compose -f compose.yaml logs --tail=30
~~~

Nếu output `config` chứa thông tin nhạy cảm đã được nội suy, không dán nguyên output vào issue/chat công khai. Đối với secrets, ưu tiên kiểm tra **đường dẫn và quyền cấp** thay vì in giá trị.

## 15. Quy ước áp dụng trong đội phát triển và CI

Một phương án tổ chức bền vững:

- **Root Compose file:** quyết định tập domain được kích hoạt và những service đặc thù cho tích hợp/quan sát.
- **Compose file mỗi domain:** định nghĩa các service, mount, env/config/secret và healthcheck thuộc sở hữu domain đó.
- **Đường dẫn trong domain:** dùng relative path từ domain để file độc lập có thể tái sử dụng.
- **Tên service và resource:** tuân thủ quy ước tránh trùng sau khi include.
- **Nguồn env:** phân biệt `.env` phục vụ nội suy với service `env_file`; không đưa credential production vào file dev.
- **Version support:** đặt Docker Compose 2.20.3+ trong yêu cầu hệ thống, xác minh trên CI runner.
- **Review cấu hình:** chạy `docker compose config --quiet` trước `up`, kiểm tra ports, network, mounts, volume và phân quyền secrets.
- **Vòng đời dữ liệu:** hiểu root `down` tác động đến tất cả service được include; không tự động `down -v` cho project có database.
- **Tính tái tạo:** ghi rõ Docker context, project name, root file, phiên bản Compose và nguồn include trong tài liệu vận hành.
- **Bảo mật:** chỉ include mô hình được tin cậy, review cấu hình privileged/host mounts/ports và kiểm soát nguồn từ xa.

Với bài kiểm thử tích hợp nhiều job dùng chung Docker Engine, hãy dùng project name riêng, ví dụ:

~~~bash
docker compose -p integration_42 -f compose.yaml config --quiet
docker compose -p integration_42 -f compose.yaml up -d
docker compose -p integration_42 -f compose.yaml ps
docker compose -p integration_42 -f compose.yaml down
~~~

**Cảnh báo:** `-p` tách tên container/network/volume thông thường, **không tách host ports**. Nếu hai job đều include API publish `18195`, chúng vẫn có thể tranh cổng host. Với CI song song, dùng cổng động hoặc cách tổ chức test không cần published port cố định.

## 16. Tự kiểm tra kiến thức

**Câu 1.** Từ phiên bản Docker Compose nào có thể dùng top-level `include` theo Docker Docs?  
**Đáp án:** Docker Compose **2.20.3 trở lên**. Cần kiểm tra plugin thực tế trên máy/CI.

**Câu 2.** `include` và nhiều `-f` có cùng quy tắc đường dẫn tương đối không?  
**Đáp án:** Không. `include` mặc định cho mô hình con project directory riêng theo file của nó; nhiều `-f` dùng base directory của file đầu tiên.

**Câu 3.** Khi root include `components/api/compose.yaml`, `./app.py` trong file API được hiểu ở đâu?  
**Đáp án:** Thường ở `components/api/app.py` nếu không thay `project_directory`.

**Câu 4.** Hai mô hình include cùng khai báo `services.api` có được tự merge như override `-f` không?  
**Đáp án:** Không. Compose phát hiện xung đột tài nguyên và không coi đó là phép merge override bảo đảm.

**Câu 5.** Root service `observer` có thể `depends_on` service `api` từ include không?  
**Đáp án:** Có, vì tài nguyên include được đưa vào **mô hình ứng dụng Compose cuối**.

**Câu 6.** `include[].env_file` có tự cấp toàn bộ biến vào container API không?  
**Đáp án:** Không. Nó cung cấp giá trị mặc định cho nội suy mô hình include; muốn cấp biến vào container phải dùng `services.api.env_file` hoặc `environment`.

**Câu 7.** Một include có thể tham chiếu một danh sách Compose file để merge riêng mô hình con không?  
**Đáp án:** Có, dùng `include[].path` dạng danh sách file, sau đó mô hình con đã được ghép mới đưa vào root.

**Câu 8.** `include` có hỗ trợ đệ quy không?  
**Đáp án:** Có. File được include có thể khai báo `include` tiếp; nên tránh vòng tham chiếu/trùng tên.

**Câu 9.** Mỗi file được include có tự tạo Docker project riêng không?  
**Đáp án:** Không. Chúng được nạp riêng để phân tích nhưng tài nguyên cuối là một ứng dụng Compose khi root `up`.

**Câu 10.** Sau root `down --volumes`, volume Redis từ mô hình cache include có thể bị xóa không?  
**Đáp án:** Có, nếu đó là named volume do model cuối quản lý; đường dẫn file Compose riêng không tự bảo vệ dữ liệu.

**Câu 11.** Vì sao `config --quiet` thành công nhưng `up` vẫn có thể lỗi cổng?  
**Đáp án:** Kiểm tra model không đặt chỗ host port; cổng có thể đã bị container/project khác hoặc tiến trình host sử dụng.

**Câu 12.** Khi nào nên dùng `extends` thay vì `include`?  
**Đáp án:** Khi mục tiêu là tái sử dụng/kế thừa cấu hình **một service**, thay vì đưa cả mô hình con vào ứng dụng.

**Câu 13.** Vì sao không nên include mô hình remote không kiểm soát phiên bản?  
**Đáp án:** Nội dung có thể thay đổi service, image, mounts, quyền và ports mà không cần root file đổi; cần kiểm tra nguồn, khả năng hỗ trợ và pin version.

**Câu 14.** Nếu CI dùng Docker Compose quá cũ để đọc `include`, cách xử lý an toàn là gì?  
**Đáp án:** Nâng cấp Compose hoặc cung cấp mô hình tương thích được kiểm thử, không tự lược bỏ include vì có thể làm thiếu dependency/volume/secret.

**Ghi nhớ:** `include` giúp tổ chức các Compose model **theo domain/team với đường dẫn riêng**, sau đó ghép chúng thành **một ứng dụng**. Hãy quản lý phiên bản hỗ trợ, tránh trùng tên resource, phân biệt nguồn env và kiểm tra kết quả bằng `docker compose config` trước khi chạy.

## Tài liệu tham khảo

- Docker Docs — [Use include to modularize Compose files](https://docs.docker.com/reference/compose-file/include/): cú pháp ngắn/dài, `path`, `project_directory`, `env_file`, đệ quy, đường dẫn, trùng tên tài nguyên.
- Docker Docs — [Include](https://docs.docker.com/compose/how-tos/multiple-compose-files/include/): Docker Compose 2.20.3+, tổ chức nhiều mô hình, override và tham chiếu nguồn khác.
- Docker Docs — [Use multiple Compose files](https://docs.docker.com/compose/how-tos/multiple-compose-files/): so sánh merge `-f`, `extends` và `include`.
- Docker Docs — [Merge Compose files](https://docs.docker.com/compose/how-tos/multiple-compose-files/merge/): thứ tự `-f` và quy tắc base path khi merge.
- Docker Docs — [`docker compose` CLI reference](https://docs.docker.com/reference/cli/docker/compose/): `-f`, `-p`, `--project-directory` và nguồn biến.
- Docker Docs — [`docker compose config`](https://docs.docker.com/reference/cli/docker/compose/config/): kiểm tra model cuối, service, network, volume và nội suy.
- Docker Docs — [Environment variable interpolation](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/): nguồn biến nội suy và `--env-file`.
- Docker Docs — [Networking in Compose](https://docs.docker.com/compose/how-tos/networking/): service discovery theo network trong cùng ứng dụng.
- Docker Docs — [`docker compose down`](https://docs.docker.com/reference/cli/docker/compose/down/): tác động khi dọn project và `--volumes`.
