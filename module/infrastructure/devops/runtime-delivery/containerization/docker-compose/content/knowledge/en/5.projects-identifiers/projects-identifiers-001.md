# Hiểu project là ranh giới nhóm tài nguyên của một lần chạy ứng dụng

## 1. Vì sao Docker Compose cần khái niệm project?

Giả sử cùng một Docker Engine phục vụ ba môi trường: ứng dụng bán hàng của nhóm A, ứng dụng báo cáo của nhóm B và một bản kiểm thử tích hợp. Cả ba đều có service tên `web`, `db`, thậm chí cùng dùng image PostgreSQL. Nếu chỉ dựa vào tên service, Compose không thể biết container, network và volume nào thuộc môi trường nào khi chạy `up`, xem log hoặc dọn dẹp.

Docker Compose giải quyết việc này bằng **project**: một **nhóm tài nguyên cùng thuộc về một lần triển khai logic của ứng dụng Compose trên một nền tảng/Engine**. Project có **tên định danh**; từ tên đó, Compose nhóm các service và tài nguyên liên quan, đặt tên mặc định cho nhiều tài nguyên và gắn nhãn để quản lý vòng đời của cả nhóm.

Trong chương **Project và định danh** của module **DEVOPS_DOCKER_COMPOSE**, bạn sẽ học cách nhận diện ranh giới này khi dựng ứng dụng nhiều container có service, network, volume, biến môi trường và healthcheck; cách chạy nhiều bản dev/test song song; và các ngoại lệ phải chú ý để tránh đè dữ liệu, nhầm secrets hoặc gỡ nhầm stack.

> **Điểm cần hiểu đúng:** “Một lần chạy ứng dụng” ở đây là **một instance triển khai được xác định bởi project name trên một Engine**, không phải mỗi lần gõ `docker compose up`. Chạy `up` lần thứ hai với **cùng project** thường cập nhật/đối chiếu stack hiện có; nó không tự tạo một project mới. Muốn tạo bản ứng dụng thứ hai trên cùng Engine, cần tên project khác và giải quyết các tài nguyên có phạm vi host.

## 2. Project, service, container và Engine khác nhau thế nào?

| Khái niệm | Vai trò | Ví dụ |
|---|---|---|
| **Docker Engine** | Daemon quản lý toàn bộ container, network, image và volume của một Docker endpoint | Engine trên laptop hoặc máy CI |
| **Docker context** | Chỉ ra Docker Engine/endpoint mà CLI gửi lệnh tới | `desktop-linux`, `staging` |
| **Compose project** | Định danh và nhóm tài nguyên của **một instance ứng dụng** trên Engine đã chọn | `store-dev`, `store-it` |
| **Compose service** | Định nghĩa một loại workload trong project | `api`, `db`, `redis` |
| **Container** | Một thực thể được tạo từ image theo cấu hình service | `store-dev-db-1` |
| **Image** | Khuôn mẫu filesystem/cấu hình để tạo container; có thể được nhiều project dùng chung | `postgres:17-alpine` |

Một project có thể có nhiều service; một service có thể có một hoặc nhiều container khi scale phù hợp. Cùng tên service `db` có thể xuất hiện trong nhiều project mà không tự gây xung đột, vì chúng được quản lý trong những nhóm tài nguyên riêng.

```mermaid
flowchart TD
    Engine["Một Docker Engine"]
    PDev["Project: store-dev"]
    PIT["Project: store-it"]
    DWeb["Service adminer<br/>container store-dev-adminer-1"]
    DDB["Service db<br/>container store-dev-db-1"]
    IWeb["Service adminer<br/>container store-it-adminer-1"]
    IDB["Service db<br/>container store-it-db-1"]
    DN["Network store-dev_default<br/>Volume store-dev_pg_data"]
    IN["Network store-it_default<br/>Volume store-it_pg_data"]
    Images["Image cache của Engine<br/>adminer:4 / postgres:17-alpine"]

    Engine --> PDev
    Engine --> PIT
    Engine --> Images
    PDev --> DWeb
    PDev --> DDB
    PDev --> DN
    PIT --> IWeb
    PIT --> IDB
    PIT --> IN
```

Sơ đồ thể hiện cách đặt tên thường gặp trong **Docker Compose V2**. Tên container thực tế có thể khác khi dùng `container_name`, chế độ tương thích hoặc phiên bản triển khai khác; **project name và nhãn của tài nguyên** đáng tin hơn một quy tắc đoán tên.

### Project là ranh giới quản lý, không phải tường bảo mật tuyệt đối

Mặc định, mỗi project có một default network riêng để service trong project tìm nhau qua DNS nội bộ, và nhiều tài nguyên được đặt tên theo project. Tuy nhiên, project **không phải cơ chế cách ly bảo mật độc lập**:

- Các container vẫn chạy dưới cùng Docker Engine và chia sẻ năng lực hạ tầng của host.
- Hai project có thể dùng chung image; image không được sao chép chỉ vì tên project khác.
- Cổng publish trên host (ví dụ `8080:80`) thuộc **không gian cổng của host/Engine**, nên hai project có thể tranh nhau cùng một cổng.
- Bind mount có thể trỏ tới cùng một thư mục trên host; tài nguyên khai báo `external: true` hoặc có `name:` tường minh cũng có thể được dùng chung.
- Nếu chủ động kết nối service của hai project vào cùng external network, chúng có thể giao tiếp với nhau qua mạng đó.

Vì vậy, **định danh project tách việc quản lý stack**, còn mức độ cô lập thực tế phụ thuộc thêm vào network, volume, quyền, port, secret và cấu hình runtime.

## 3. Project name được xác định bằng cách nào?

Compose cần một tên project hợp lệ. Theo thứ tự **ưu tiên từ cao xuống thấp** trong Docker Compose:

1. Tùy chọn dòng lệnh `-p` hoặc `--project-name`.
2. Biến môi trường `COMPOSE_PROJECT_NAME`.
3. Thuộc tính `name:` ở cấp cao nhất của `compose.yaml`; nếu dùng nhiều tệp `-f`, giá trị `name` cuối cùng sau khi hợp nhất có thể được chọn.
4. Tên thư mục project chứa tệp Compose (hoặc thư mục của tệp đầu tiên nếu dùng nhiều `-f`).
5. Tên thư mục làm việc hiện tại nếu không chỉ định tệp cấu hình.

Ví dụ:

```yaml
# compose.yaml
name: catalog

services:
  web:
    image: nginx:alpine
```

| Cách chạy | Project name hiệu lực | Giải thích |
|---|---|---|
| `docker compose up -d` | `catalog` | Dùng `name: catalog` nếu không có ghi đè. |
| `COMPOSE_PROJECT_NAME=preview docker compose up -d` | `preview` | Ví dụ cú pháp một dòng trên Bash; biến môi trường ưu tiên hơn `name`. |
| `docker compose -p catalog-it up -d` | `catalog-it` | Tùy chọn `-p` có ưu tiên cao nhất trong các cách chọn project. |
| `docker compose -p catalog-dev config --quiet` | `catalog-dev` | Lệnh kiểm tra model dùng tên project được chọn; không tạo container. |

**Quy tắc tên:** project name chỉ được chứa chữ cái thường `a–z`, chữ số `0–9`, dấu gạch ngang `-` và dấu gạch dưới `_`; ký tự đầu tiên phải là chữ cái thường hoặc chữ số. Vì vậy, các tên `shop-dev`, `ci_1042` hợp lệ; tên `Shop.Dev` không hợp lệ theo quy tắc này.

Có thể kiểm tra tên project đã được giải quyết bằng:

```bash
docker compose config --format json
```

Trong đầu ra JSON, thuộc tính `name` biểu diễn tên project của Compose model đã được chuẩn hóa. Nếu cần kiểm tra mà không in các giá trị nội suy có thể nhạy cảm, dùng:

```bash
docker compose config --quiet
```

Lệnh `--quiet` chỉ xác nhận cấu hình có thể đọc được, **không in project name**. Để kiểm tra project thực tế đang chạy, kết hợp `docker compose ls`, `docker compose ps` và các nhãn tài nguyên.

### Hai ý nghĩa khác nhau của `name`

```yaml
name: shop-dev                  # Tên project

services:
  db:
    image: postgres:17-alpine
    volumes:
      - db_data:/var/lib/postgresql/data

volumes:
  db_data:
    name: shared-db-data         # Tên volume THỰC TẾ trên Engine
```

`name: shop-dev` ở root là định danh project. Trái lại, `volumes.db_data.name` là **tên vật lý của volume** và được dùng nguyên văn; nó **không** tự nhận tiền tố `shop-dev_`. Điều này có thể làm hai project vô tình cùng trỏ tới `shared-db-data`. Với network, khóa `networks.<key>.name` cũng có tính chất tương tự.

Khi cần nhiều instance độc lập, ưu tiên để Compose tự đặt tên network/volume, trừ khi có lý do rõ ràng phải tham chiếu tài nguyên bên ngoài.

## 4. Compose nhóm tài nguyên bằng tên và nhãn ra sao?

Với project `store-dev`, service `db` và volume `pg_data`, Docker Compose V2 thường tạo những tên như:

| Loại tài nguyên | Định danh logic trong Compose | Tên vật lý thường gặp trên Engine |
|---|---|---|
| Project | `store-dev` | Được biểu diễn qua nhãn/quy ước quản lý |
| Container của service `db` | `services.db` | `store-dev-db-1` |
| Container của service `adminer` | `services.adminer` | `store-dev-adminer-1` |
| Default network | `default` | `store-dev_default` |
| Named volume | `volumes.pg_data` | `store-dev_pg_data` |

Compose còn gắn các nhãn (labels) nhận diện trên tài nguyên nó tạo, tiêu biểu là:

- `com.docker.compose.project=store-dev`: tài nguyên thuộc project `store-dev`.
- `com.docker.compose.service=db`: container là instance của service `db`.
- `com.docker.compose.network=default` hoặc `com.docker.compose.volume=pg_data`: nhận diện network/volume tương ứng.

Các nhãn `com.docker.compose.*` thuộc không gian tên mà Compose quản lý; không tự khai báo/chỉnh sửa tùy ý các nhãn dự trữ này. Khi điều tra sự cố, **lọc theo nhãn** thường vững hơn đoán tiền tố tên container.

Ví dụ trên **Engine hiện đang được Docker CLI chọn**:

```bash
docker container ls -a --filter label=com.docker.compose.project=store-dev
docker network ls --filter label=com.docker.compose.project=store-dev
docker volume ls --filter label=com.docker.compose.project=store-dev
```

Để xem thông tin một container cụ thể:

```bash
docker inspect store-dev-db-1
```

Lưu ý tên container ở đây chỉ minh họa. Trong thực tế hãy lấy container ID từ `docker compose -p store-dev ps -a` hoặc từ lệnh lọc nhãn, tránh phụ thuộc vào chuỗi tên được tạo tự động.

## 5. Thực hành: hai project từ cùng một compose.yaml

Ta sẽ triển khai **hai bản độc lập** của cùng một ứng dụng nhỏ trên cùng Docker Engine: `store-dev` để phát triển và `store-it` để kiểm thử tích hợp. Mỗi bản có Adminer và PostgreSQL, có network và named volume riêng, healthcheck cho database và cổng host khác nhau.

### 5.1. Bố cục ví dụ

```text
compose-project-lab/
├── compose.yaml
├── .env.dev
└── .env.it
```

Các tệp là **ví dụ cho người học thực hành**; không cần tạo chúng trong thư mục bài Markdown này.

### 5.2. Nội dung compose.yaml

```yaml
name: store-base

services:
  adminer:
    image: adminer:4
    ports:
      - "127.0.0.1:${ADMINER_PORT:?Set ADMINER_PORT}:8080"
    environment:
      ADMINER_DEFAULT_SERVER: db
    depends_on:
      db:
        condition: service_healthy

  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_DB: demo
      POSTGRES_USER: demo
      POSTGRES_PASSWORD: "${DB_PASSWORD:?Set DB_PASSWORD}"
    volumes:
      - pg_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U demo -d demo"]
      interval: 5s
      timeout: 3s
      retries: 10

volumes:
  pg_data: {}
```

Cấu hình trên không khai báo network riêng, vì Compose tự tạo **default network cho từng project**. Trong mỗi bản, Adminer phân giải hostname `db` thành container PostgreSQL **cùng project**. `depends_on: condition: service_healthy` giúp Adminer đợi cơ sở dữ liệu báo healthy lúc khởi động; ứng dụng thực tế vẫn cần xử lý kết nối gián đoạn về sau.

Tạo `.env.dev`:

```dotenv
ADMINER_PORT=8080
DB_PASSWORD=local-dev-change-me
```

Tạo `.env.it`:

```dotenv
ADMINER_PORT=8081
DB_PASSWORD=local-it-change-me
```

Đây là các mật khẩu giả cho **thử nghiệm cục bộ**. Không lưu mật khẩu thật trong Git hoặc dùng `.env` làm kho secrets sản xuất. Biến từ `--env-file` ở đây dùng để **nội suy tệp Compose**; giá trị `POSTGRES_PASSWORD` được truyền vào container vì có mục `environment` tương ứng. Với hệ thống thật, nên thiết kế cách cấp secret qua file hoặc secret manager và hạn chế tiết lộ giá trị khi xem cấu hình.

### 5.3. Xác minh Engine và cấu hình trước khi chạy

Đứng trong thư mục `compose-project-lab`, chạy:

```bash
docker context show
docker info --format 'Engine={{.Name}} | OS={{.OperatingSystem}}'

docker compose --env-file .env.dev -p store-dev config --quiet
docker compose --env-file .env.it -p store-it config --quiet
```

`docker context show` cho biết context được chọn; cần kiểm tra thêm `DOCKER_HOST`, `DOCKER_CONTEXT` hoặc tùy chọn `--context` nếu có ghi đè endpoint. `docker info` xác minh server thực sự trả lời.

Trong các lệnh Compose, `-p store-dev` hoặc `-p store-it` ghi đè `name: store-base`. Hai lệnh `config --quiet` kiểm tra cấu hình và biến bắt buộc; chúng **chưa tạo tài nguyên**. Để quan sát khác biệt cổng mà không chạy stack, có thể dùng `docker compose ... config`, nhưng tránh chia sẻ kết quả vì có thể chứa mật khẩu đã nội suy.

### 5.4. Tạo hai instance ứng dụng trên một Engine

```bash
docker compose --env-file .env.dev -p store-dev up -d
docker compose --env-file .env.it -p store-it up -d

docker compose ls
docker compose --env-file .env.dev -p store-dev ps
docker compose --env-file .env.it -p store-it ps
```

Nếu thành công, cả hai project đều có service `adminer` và `db` nhưng khác tên container/network/volume. Trên host Engine cục bộ, giao diện Adminer sẽ truy cập qua:

- **`http://127.0.0.1:8080`** → project `store-dev`.
- **`http://127.0.0.1:8081`** → project `store-it`.

Dùng Adminer với server `db`, user `demo`, database `demo` và mật khẩu lấy từ file môi trường tương ứng. Không cần publish cổng PostgreSQL ra host: Adminer kết nối đến PostgreSQL bằng hostname `db` và cổng container `5432` trên default network của từng project.

Nếu Docker Engine đang chạy trên server từ xa, cổng 8080/8081 là cổng **trên host Engine đó**, không mặc nhiên là `localhost` của laptop đang chạy CLI.

Dự kiến các tài nguyên do Compose đặt tên:

| Project | Container DB (thường gặp) | Default network | Named volume | Cổng Adminer trên host |
|---|---|---|---|---|
| `store-dev` | `store-dev-db-1` | `store-dev_default` | `store-dev_pg_data` | `127.0.0.1:8080` |
| `store-it` | `store-it-db-1` | `store-it_default` | `store-it_pg_data` | `127.0.0.1:8081` |

Hai project có thể dùng cùng image `postgres:17-alpine` và `adminer:4` từ kho image của **một Engine**. Sự trùng image không làm hai database dùng chung volume.

### 5.5. Kiểm tra ranh giới dữ liệu

Tạo một bảng **chỉ trong database của project dev**:

```bash
docker compose --env-file .env.dev -p store-dev exec -T db \
  psql -U demo -d demo -c "CREATE TABLE project_marker (note TEXT);"
```

Lệnh được trình bày theo cú pháp **Bash** với dấu `\` để xuống dòng. Trên PowerShell, hãy đặt toàn bộ câu lệnh trên một dòng hoặc dùng ký tự nối dòng phù hợp của PowerShell:

```powershell
docker compose --env-file .env.dev -p store-dev exec -T db psql -U demo -d demo -c "CREATE TABLE project_marker (note TEXT);"
```

Kiểm tra trong database của project kiểm thử:

```bash
docker compose --env-file .env.it -p store-it exec -T db \
  psql -U demo -d demo -c "SELECT to_regclass('public.project_marker');"
```

Nếu `store-it` dùng volume mới sạch, cột `to_regclass` trả về giá trị rỗng (NULL): bảng chỉ tồn tại ở `store-dev`. Hai project dùng chung định nghĩa `services.db` nhưng có **container, network và named volume khác nhau**.

Nếu lệnh tạo bảng ở dev báo “already exists”, nghĩa là database dev có dữ liệu từ lần thực hành trước. Điều này cũng minh họa tính bền vững của named volume: chạy `up` lại với cùng project không xóa sạch dữ liệu cũ.

### 5.6. Dừng đúng project và giữ dữ liệu

```bash
docker compose --env-file .env.dev -p store-dev down

docker compose --env-file .env.it -p store-it ps
docker volume ls --filter label=com.docker.compose.project=store-dev
```

Sau `down`, container/network của `store-dev` đã bị dừng/xóa theo hành vi mặc định; `store-it` vẫn hoạt động vì thuộc project khác. Named volume `store-dev_pg_data` vẫn còn và có thể dùng lại khi chạy `up -d` cho `store-dev`.

Khi hoàn tất bài thực hành, có thể dừng project còn lại bằng:

```bash
docker compose --env-file .env.it -p store-it down
```

**Cẩn thận với `down -v`:** tùy chọn `-v` xóa cả named volume khai báo trong Compose project và anonymous volume gắn với container; dữ liệu PostgreSQL trong volume có thể mất. Chỉ dùng khi có chủ đích hủy dữ liệu thử nghiệm và đã xác minh đúng project/Engine.

## 6. Chạy `up` nhiều lần có tạo thêm project không?

**Không**, nếu Engine và project name không đổi. Compose nhìn vào định danh project và trạng thái tài nguyên hiện có để quyết định việc khởi động, tạo mới hoặc tái tạo các container cần thiết.

Ví dụ:

```bash
docker compose --env-file .env.dev -p store-dev up -d
docker compose --env-file .env.dev -p store-dev up -d
```

Lần thứ hai thường thấy container hiện tại đã chạy và không cần tạo lại nếu cấu hình/image không đổi. Khi cấu hình hoặc image thay đổi, Compose có thể **recreate** container tương ứng. Named volume được mount đúng cách vẫn giữ dữ liệu qua việc tái tạo container, trừ khi người vận hành chủ động xóa/thay thế dữ liệu.

Ngược lại:

```bash
docker compose --env-file .env.dev -p store-dev up -d
docker compose --env-file .env.it -p store-it up -d
```

hai tên project khác nhau biểu diễn **hai instance** và Compose tạo hai nhóm tài nguyên được định danh riêng.

### Cùng project name nhưng dùng tệp Compose khác

Một tình huống dễ gây nhầm: bạn giữ `-p store-dev` nhưng chạy từ một tệp Compose khác có tập service thay đổi. Compose vẫn coi đây là **cùng project** trên Engine đó. Container thuộc project nhưng không còn trong mô hình hiện hành có thể được báo là **orphan** (container của service không còn được khai báo).

Tùy chọn `--remove-orphans` của `up`/`down` có thể xóa các container orphan đó. Trên host chia sẻ, **không dùng tùy chọn này trước khi chắc chắn đang sở hữu đúng project**, vì container của luồng làm việc khác nhưng trùng project name cũng có thể bị ảnh hưởng.

Tương tự, chạy `docker compose down` với project name khác sẽ không “tìm và dừng mọi container tạo từ tệp này”; nó nhắm đến project được xác định bởi tên và model đã chọn trên Engine.

## 7. Những gì nằm trong và ngoài ranh giới project

Ranh giới project là **quy ước định danh, nhóm và quản lý tài nguyên**, nhưng một số tài nguyên được xác định ngoài quy ước tên mặc định.

| Đối tượng | Quan hệ với project | Hệ quả |
|---|---|---|
| Container tạo từ `services` | Thường có tên/nhãn gắn với project | Có thể lọc, xem log, điều phối theo project |
| Default network | Thường mang tên `<project>_default` | Hai project tách network mặc định |
| Named volume do Compose quản lý | Thường có tên `<project>_<volume>` | Dữ liệu của hai project tách nhau nếu không ghi đè tên |
| Image | Kho image thuộc Engine, có thể dùng chung | Project khác nhau không tạo bản sao image bắt buộc |
| Cổng publish ra host | Phạm vi host/Engine | Phải chọn host port không xung đột |
| Bind mount | Đường dẫn filesystem của host/runtime | Hai project có thể cùng đọc/ghi một thư mục |
| Network/volume `external: true` | Do bên ngoài project quản lý | Có thể được nhiều project chia sẻ; Compose không xóa tài nguyên external |
| `networks.*.name` / `volumes.*.name` | Tên vật lý tường minh, không tự thêm project prefix | Có nguy cơ trùng tên hoặc chia sẻ ngoài ý định |
| `container_name` | Tên container cố định trên Engine | Dễ va chạm giữa hai project; hạn chế scale service |
| Secret/config khai báo qua file | Nguồn file và quyền cấp riêng cho service | Project khác nhau không tự bảo vệ file nguồn nếu cùng dùng chung một file |
| Docker context | Chọn Engine/endpoint | Project name giống nhau trên hai Engine vẫn là hai nhóm tài nguyên khác nhau |

### 7.1. Shared network/volume là ngoại lệ có chủ đích

Ví dụ dùng network đã được tạo từ bên ngoài:

```yaml
services:
  api:
    image: nginx:alpine
    networks:
      - shared

networks:
  shared:
    external: true
    name: team-shared-network
```

`team-shared-network` phải tồn tại trước trên **Engine đích**. Hai project cùng tham gia network này có thể giao tiếp qua các kết nối được network cho phép; vì vậy đây **không còn là network riêng của mỗi project**. Compose không quản lý vòng đời network external như network tự tạo của project.

Tương tự, volume:

```yaml
services:
  db:
    image: postgres:17-alpine
    volumes:
      - shared_data:/var/lib/postgresql/data

volumes:
  shared_data:
    external: true
    name: existing-postgres-data
```

Nếu hai project cùng mount volume `existing-postgres-data` vào PostgreSQL, chúng có nguy cơ truy cập/ghi vào cùng dữ liệu. **Không chạy hai PostgreSQL độc lập cùng ghi một PGDATA** chỉ để thử khả năng chia sẻ volume; dữ liệu có thể hỏng hoặc service từ chối khởi động. Chỉ chia sẻ volume khi workload và thiết kế lưu trữ thực sự hỗ trợ.

### 7.2. `container_name` làm mất lợi ích đặt tên theo project

```yaml
services:
  worker:
    image: busybox:stable
    command: ["sh", "-c", "sleep 3600"]
    container_name: fixed-worker
```

Nếu triển khai cùng cấu hình này thành hai project trên cùng Engine, cả hai đều muốn một container tên `fixed-worker`, dẫn đến xung đột tên. Ngoài ra, Compose không scale service có `container_name` tường minh lên nhiều replica.

Thông thường hãy để Compose tự tạo tên container, dùng **service name** để service gọi nhau và dùng **project/service labels** khi cần thao tác quản trị.

### 7.3. Network riêng không giải quyết xung đột cổng host

Hai project đều có:

```yaml
ports:
  - "8080:80"
```

Dù container ở hai default network khác nhau, chỉ một container thường có thể bind cùng địa chỉ IP/cổng TCP `8080` của cùng host tại một thời điểm. Đổi cổng của một project (ví dụ `8081:80`), dùng IP host khác phù hợp hoặc bỏ publish port ở service không cần truy cập từ host.

## 8. Project và Docker context tạo thành hai chiều định danh

Hãy hình dung một bảng hai chiều:

| | Docker Engine local | Docker Engine staging |
|---|---|---|
| Project `store-dev` | Instance `store-dev` trên local | Instance `store-dev` trên staging |
| Project `store-it` | Instance `store-it` trên local | Instance `store-it` trên staging |

Hai ô có cùng tên project nhưng ở **hai Engine khác nhau** là hai instance riêng. Ngược lại, hai project trên cùng Engine sẽ cùng sử dụng những tài nguyên host mang tính toàn cục như kho image và không gian cổng publish.

Khi chạy:

```bash
docker --context staging compose -p store-dev ps
```

`--context staging` chọn **Engine staging**, `-p store-dev` chọn **project store-dev trên Engine staging**. Nếu một trong hai tham số khác với dự kiến, danh sách container trả về có thể khác hoàn toàn.

Với mỗi câu lệnh có tác động thay đổi, nên xác minh cả:

```bash
docker context show
docker info --format 'Engine={{.Name}}'
docker compose -p store-dev ps
```

Nếu terminal có `DOCKER_CONTEXT`, `DOCKER_HOST` hoặc tùy chọn `--host` ghi đè, cần đối chiếu đúng endpoint hiệu lực; `docker context show` một mình chưa phải bằng chứng tuyệt đối về máy chủ nhận lệnh.

## 9. Các lệnh hữu ích để quản lý theo project

| Mục đích | Lệnh mẫu | Ghi chú |
|---|---|---|
| Kiểm tra model cho một project | `docker compose -p store-dev config --quiet` | Không tạo container; thêm `--env-file` khi cấu hình cần biến |
| Liệt kê Compose project trên Engine đang chọn | `docker compose ls` | Không tìm project trên mọi Docker context |
| Liệt kê container của project | `docker compose -p store-dev ps -a` | Giới hạn theo project đã chọn |
| Xem log của project | `docker compose -p store-dev logs --tail=100` | Có thể thêm tên service |
| Thực thi trong service | `docker compose -p store-dev exec db sh` | Nhắm service `db` thuộc project đó |
| Dừng nhưng giữ container | `docker compose -p store-dev stop` | Có thể khởi động lại bằng `start` |
| Tạo/cập nhật stack | `docker compose -p store-dev up -d` | Có thể tái tạo service nếu model/image đổi |
| Hủy container và network của stack | `docker compose -p store-dev down` | Không xóa named volume theo mặc định |
| Lọc container bằng label | `docker ps -a --filter label=com.docker.compose.project=store-dev` | Hoạt động trên Engine hiện chọn |
| Lọc volume bằng label | `docker volume ls --filter label=com.docker.compose.project=store-dev` | Hữu ích để xác minh dữ liệu trước cleanup |

Trong ví dụ thực hành mục 5, các lệnh Compose cần thêm `--env-file .env.dev` hoặc `--env-file .env.it` đúng với project vì `compose.yaml` yêu cầu biến `ADMINER_PORT` và `DB_PASSWORD`.

**Không đồng nhất `stop` và `down`:**

- `stop` dừng container, thường giữ container/network/volume để `start` lại.
- `down` loại bỏ container và network được Compose quản lý cho mô hình, nhưng mặc định giữ named volume.
- `down -v` còn xóa volume do Compose quản lý theo mô hình và anonymous volumes liên quan; nguy cơ mất dữ liệu.
- Tài nguyên được đánh dấu `external: true` không bị Compose xóa khi `down` theo cách xóa tài nguyên nội bộ.

## 10. Những nhầm lẫn phổ biến về project

**“Project là thư mục chứa compose.yaml.”** Tên thư mục chỉ là một nguồn **đặt tên mặc định**. Project thực tế có thể được chọn bằng `-p`, `COMPOSE_PROJECT_NAME` hoặc `name:`.

**“Cứ chạy `docker compose up` lần nữa là có một instance mới.”** Không đúng. Cùng Engine và cùng project name thì Compose nhận diện cùng nhóm tài nguyên để duy trì hoặc cập nhật nó.

**“Hai project khác tên sẽ không bao giờ va chạm.”** Không đúng. Chúng có thể tranh cổng host, trùng `container_name`, cùng bind mount hoặc cùng tham chiếu volume/network đặt tên tường minh hay external.

**“Project name giống nhau nghĩa là cùng một stack ở mọi máy.”** Không đúng. Mỗi Docker Engine có kho tài nguyên riêng. Context/endpoint là chiều định danh cần kiểm tra bên cạnh project name.

**“Một service tên `db` chỉ được tồn tại một lần trên Engine.”** Không đúng. Service name có phạm vi phân giải DNS trong network mà container tham gia; hai project có thể cùng có `db` trên các network riêng.

**“`docker compose down` sẽ xóa toàn bộ dữ liệu dự án.”** Không đúng với named volumes mặc định. Nhưng container filesystem không nằm trong volume có thể bị mất khi container bị xóa/tạo lại; `down -v` làm tăng rủi ro xóa dữ liệu volume.

**“Cùng image nghĩa là dùng chung database.”** Không đúng. Image là nền tảng để tạo container; dữ liệu runtime phụ thuộc volume, mount và cấu hình từng container.

**“Compose project là cơ chế phân quyền bảo mật.”** Không đúng. Project chủ yếu là ranh giới định danh và vòng đời tài nguyên. Cần thêm network policy, quyền Engine, secret management và cấu hình host để đạt mục tiêu bảo mật.

**“Có thể cố định mọi `container_name` để dễ tìm.”** Không nên coi đó là mặc định. Tên cố định dễ xung đột khi chạy nhiều bản và ngăn scale service; nhãn project/service thường thích hợp hơn để nhận diện tài nguyên.

## 11. Áp dụng trong quy trình CI và kiểm thử tích hợp

Project đặc biệt hữu ích khi nhiều pipeline cùng dùng **một Docker Engine**.

Ví dụ hai job kiểm thử được khởi tạo gần nhau:

- Job thứ nhất dùng project `ci_1042`.
- Job thứ hai dùng project `ci_1043`.

Mỗi job có container, network và volume được Compose định danh theo project riêng. Tên service bên trong hai project vẫn có thể cùng là `api`, `db`, `redis`.

Tuy nhiên, để tránh xung đột và dữ liệu bẩn, pipeline nên đáp ứng đồng thời:

1. **Tên project duy nhất và hợp lệ** theo mỗi job/lần chạy đồng thời; ghi nhận tên đó để cleanup đúng.
2. **Port host không trùng**, hoặc không publish port không cần thiết; container kiểm thử có thể truy cập service trong network nội bộ qua tên service.
3. **Volume có vòng đời rõ ràng**: dùng named volume tách theo project; có quy trình xóa riêng cho dữ liệu test sau khi xác nhận không còn cần.
4. **Image và cấu hình tái tạo được**: ghim phiên bản image/digest phù hợp, kiểm soát biến môi trường và nguồn secrets.
5. **Healthcheck và xử lý phụ thuộc**: chờ service cần thiết healthy khi khởi động, đồng thời ứng dụng có retry và timeout.
6. **Cleanup đúng context và project**: tránh `down --remove-orphans` hoặc `down -v` theo tên project dùng chung với job khác.

Khi cần nhiều bản dev/test **trên cùng host**, tên project riêng thường là điều kiện cần nhưng chưa đủ. Khi triển khai **trên Engine khác nhau**, phải kiểm tra Docker context trước khi kiểm tra project name.

## 12. Bài tập tự kiểm tra

### Bài 1. Phân biệt một project với nhiều lần gọi lệnh

Bạn chạy:

```bash
docker compose -p orders-dev up -d
docker compose -p orders-dev up -d
docker compose -p orders-it up -d
```

Hỏi: Trên cùng một Engine, về mặt định danh, có bao nhiêu project? Lệnh thứ hai có tự tạo project mới không?

**Đáp án:** Có **hai project**: `orders-dev` và `orders-it`. Lệnh thứ hai vẫn tác động lên `orders-dev`, thường giữ hoặc cập nhật tài nguyên của project này.

### Bài 2. Tại sao hai bản dùng chung cổng bị lỗi?

Hai project `web-a` và `web-b` có default network riêng, nhưng cả hai đều dùng `ports: ["8080:80"]`. Project thứ hai báo không bind được cổng.

**Đáp án:** Host port `8080` là tài nguyên thuộc host/Engine, không được tự nhân đôi theo project. Đổi một project sang `8081:80` hoặc thiết kế cách truy cập không cần publish trùng cổng.

### Bài 3. Dữ liệu của hai database có độc lập không?

Xét hai cấu hình cùng chạy trên một Engine:

```yaml
volumes:
  db_data:
    name: shared-data
```

Cả hai dùng `db_data` để mount vào database và chỉ khác `-p`. Hỏi: project name khác nhau đã bảo đảm dữ liệu độc lập chưa?

**Đáp án:** **Chưa.** `name: shared-data` ở cấp volume chỉ định tên volume vật lý không được thêm project prefix. Cấu hình có nguy cơ trùng/tham chiếu cùng volume. Với PostgreSQL, không nên cho hai instance ghi chung thư mục dữ liệu. Muốn tách dữ liệu, bỏ tên vật lý cố định và để Compose dùng volume theo project, hoặc cung cấp tên riêng cho từng project.

### Bài 4. Tìm container theo nhãn

Bạn biết project name là `pay-it` nhưng không chắc Compose đã đặt tên container thế nào. Hãy chọn cách tra cứu ít phụ thuộc vào quy ước đặt tên.

**Đáp án gợi ý:**

```bash
docker ps -a --filter label=com.docker.compose.project=pay-it
```

Có thể kết hợp `docker compose -p pay-it ps -a` nếu còn tệp Compose và các biến cấu hình cần thiết. Nhớ xác minh Docker Engine đang chọn.

### Bài 5. Cleanup trong CI

Hai job CI dùng cùng project name `test-stack` trên cùng Engine. Job A chạy `docker compose -p test-stack down --remove-orphans` trong khi job B vẫn còn đang chạy.

**Đáp án:** Đây là thiết kế rủi ro vì các lệnh có thể nhận diện cùng một nhóm tài nguyên và dừng/xóa container mà job khác đang dùng. Mỗi job đồng thời cần tên project riêng; cleanup phải nhắm đúng Engine và đúng project của job đó.

---

## Tài liệu tham khảo

- [Docker Docs — Specify a project name](https://docs.docker.com/compose/how-tos/project-name/)
- [Docker Docs — How Compose works](https://docs.docker.com/compose/intro/compose-application-model/)
- [Docker Docs — Networking in Compose](https://docs.docker.com/compose/how-tos/networking/)
- [Docker Docs — Define and manage volumes](https://docs.docker.com/reference/compose-file/volumes/)
- [Docker Docs — docker compose down](https://docs.docker.com/reference/cli/docker/compose/down/)

**Ghi nhớ:** **Project name là định danh một instance Compose trên Engine đã chọn**, giúp nhóm container, network, volume và các thao tác vòng đời. Đổi project name tạo không gian định danh mới cho phần lớn tài nguyên do Compose quản lý; chạy lại cùng project name thường thao tác lên instance hiện có. Luôn kiểm tra thêm **Docker context**, cổng host, bind mount, tài nguyên external và cách quản lý dữ liệu trước khi vận hành nhiều project song song.
