# Hiểu lệnh chạy riêng một service và phạm vi dependency đi kèm trong Docker Compose

Trong dự án có nhiều container, ta thường chỉ muốn chạy một thành phần: khởi động API để debug, chạy một tác vụ truy vấn database, hoặc cập nhật giao diện quản trị mà không dựng toàn bộ ứng dụng. Lệnh như `docker compose up -d api` trông có vẻ chỉ động đến `api`, nhưng Docker Compose **có thể khởi động các service phụ thuộc mà `api` cần**. Ngược lại, chạy `docker compose up -d db` không có nghĩa Compose tự khởi động mọi service sử dụng database.

Bài học thuộc chương **Vòng đời và lệnh CLI** của module **DEVOPS_DOCKER_COMPOSE**. Trọng tâm là hiểu **phạm vi đối tượng được chọn** và **phạm vi dependency được xử lý** khi dùng `up`, `run`, `exec`, `start` và `--no-deps`. Hiểu điều này giúp triển khai stack phát triển/kiểm thử tích hợp có thể tái tạo, tránh khởi chạy thừa dịch vụ, tránh chạy tác vụ trước khi database sẵn sàng và xử lý sự cố mà không làm ảnh hưởng các container khác.

## 1. Phân biệt service được chỉ định và service phụ thuộc

Giả sử tệp `compose.yaml` có ba service: `web`, `api` và `db`. Khai báo `web` cần `api`; `api` cần `db`:

```mermaid
flowchart LR
    WEB["web"] -->|"depends_on"| API["api"]
    API -->|"depends_on"| DB["db"]
```

Mũi tên đi từ **service phụ thuộc** tới **service mà nó cần**.

Nếu gọi:

```bash
docker compose up -d web
```

Compose xem xét `web` là **đích yêu cầu**, rồi giải quyết cả chuỗi phụ thuộc `web → api → db`. Trong trường hợp các container chưa tồn tại, tập service cần chạy gồm cả ba. Thứ tự phù hợp là chuẩn bị `db` trước `api`, sau đó `web`, tuân theo điều kiện phụ thuộc đã khai báo.

Nếu gọi:

```bash
docker compose up -d db
```

Compose chỉ cần `db` và những dependency mà **chính `db`** khai báo (nếu có). Nó **không đi ngược đồ thị** để tự chọn `api` và `web` chỉ vì hai service đó phụ thuộc vào `db`.

Nếu gọi:

```bash
docker compose up -d --no-deps web
```

Compose chỉ định chạy `web`, **bỏ qua bước tự khởi động các service phụ thuộc**. Các container `api` và `db` đang chạy sẽ không bị lệnh này tự dừng, nhưng nếu chúng chưa chạy thì `web` có thể gặp lỗi kết nối. `--no-deps` thay đổi **phạm vi khởi động của Compose**; nó không xóa cấu hình `depends_on` khỏi tệp và không loại bỏ nhu cầu kết nối ở tầng ứng dụng.

### Bảng định hướng nhanh

| Câu lệnh | Service được yêu cầu trực tiếp | Service phụ thuộc có thể được khởi động tự động? | Khi dùng |
| --- | --- | --- | --- |
| `docker compose up -d` | Các service đang được kích hoạt trong project | Có | Dựng stack để chạy bình thường |
| `docker compose up -d web` | `web` | **Có**, theo quan hệ phụ thuộc của `web` | Chỉ đưa nhánh cần thiết của stack lên |
| `docker compose up -d --no-deps web` | `web` | **Không** | Cập nhật/khởi chạy riêng khi dependency đã sẵn sàng hoặc được quản lý khác |
| `docker compose up -d db` | `db` | Chỉ những dependency của `db` | Bật database trước, không tự bật consumer của nó |
| `docker compose run --rm job ...` | Container một lần của `job` | **Có**, theo dependency, trừ khi dùng `--no-deps` | Tác vụ kiểm thử, migration, quản trị |
| `docker compose exec web ...` | Tiến trình mới trong container `web` **đang chạy** | **Không tạo nhánh service mới** | Debug service đã hoạt động |
| `docker compose start web` | Container `web` đã được tạo trước đó | Không dùng để dựng mới nhánh phụ thuộc | Khởi động lại container đã dừng |

Trong bảng, “phụ thuộc” chủ yếu là các quan hệ `depends_on` khai báo trong `compose.yaml`. Compose còn nhận biết một số quan hệ qua `links`, `volumes_from` hoặc `network_mode: "service:..."`; tuy nhiên ở dự án mới nên mô tả phụ thuộc rõ ràng bằng `depends_on` khi cần điều phối khởi động.

## 2. Vì sao chỉ định một service vẫn kéo theo dependency?

Docker Compose điều phối **service** như các thành phần của cùng một project. Khi khai báo:

```yaml
services:
  api:
    image: example/api:1.0
    depends_on:
      - db

  db:
    image: postgres:16-alpine
```

`depends_on: [db]` báo rằng `api` cần `db` trước khi khởi động. Nếu chỉ chạy `api`, Compose có thể cần khởi chạy `db` để thỏa mãn quan hệ đã khai báo.

**Điểm cần phân biệt:**

1. **Chỉ cùng network không tạo dependency.** Hai service chia sẻ network để kết nối nhưng Compose không tự suy ra một service phải chạy trước service kia.
2. **Tên hostname trong biến môi trường không tạo dependency.** `DATABASE_URL=postgres://db:5432` không tự động khiến Compose bật `db` nếu thiếu khai báo phụ thuộc.
3. **Dependency có hướng.** `api depends_on db` không có nghĩa `db depends_on api`.
4. **Dependency có thể bắc cầu.** `web depends_on api` và `api depends_on db` thì khi dựng `web`, Compose phải xét cả nhánh `api` và `db`.
5. **Một service có thể phụ thuộc nhiều service.** Ví dụ API cần cả database và Redis; khi khởi động API, Compose xử lý cả hai nhánh nếu được khai báo.

Lệnh chọn service không phải cơ chế cô lập tuyệt đối. Nó chọn **điểm bắt đầu trong đồ thị**, còn Compose quyết định những thành phần liên quan phải được chuẩn bị để đáp ứng khai báo.

## 3. Startup order khác với readiness

Khai báo phụ thuộc ngắn:

```yaml
services:
  api:
    image: example/api:1.0
    depends_on:
      - db
```

Giúp Compose đưa `db` lên trước `api`, nhưng **container “running” chưa chắc database đã tiếp nhận truy vấn**. PostgreSQL có thể mất thời gian khởi tạo kho dữ liệu, trong khi API thử truy cập quá sớm.

Dạng dài giải quyết một số trường hợp:

```yaml
services:
  api:
    image: example/api:1.0
    depends_on:
      db:
        condition: service_healthy

  db:
    image: postgres:16-alpine
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U $$POSTGRES_USER -d $$POSTGRES_DB"]
      interval: 5s
      timeout: 3s
      retries: 12
```

Đây là **đoạn minh họa quan hệ**, chưa phải cấu hình PostgreSQL đầy đủ để chạy; vẫn cần cung cấp các biến khởi tạo database phù hợp.

| Điều kiện | Compose đợi điều gì? | Ví dụ |
| --- | --- | --- |
| `service_started` | Service phụ thuộc đã được khởi động | Cache đơn giản khi chưa có healthcheck |
| `service_healthy` | Service phụ thuộc báo trạng thái healthy theo `healthcheck` | PostgreSQL tiếp nhận kết nối |
| `service_completed_successfully` | Service phụ thuộc đã chạy xong và thoát với mã thành công | Job migration hoàn tất trước API |

**Giới hạn:** `service_healthy` phụ thuộc vào **chất lượng phép kiểm tra**. `pg_isready` xác nhận PostgreSQL đã phản hồi ở mức tiếp nhận kết nối, chưa xác nhận schema hoặc dữ liệu nghiệp vụ đã đúng. Nếu database khởi động lại sau khi API đã chạy, `depends_on` không thay thế timeout, retry và cơ chế phục hồi kết nối của ứng dụng.

Với job migration chỉ chạy một lần, có thể biểu diễn quan hệ:

```yaml
services:
  api:
    image: example/api:1.0
    depends_on:
      migrate:
        condition: service_completed_successfully

  migrate:
    image: example/migrator:1.0
    depends_on:
      db:
        condition: service_healthy

  db:
    image: postgres:16-alpine
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U $$POSTGRES_USER -d $$POSTGRES_DB"]
```

Đồ thị là `api → migrate → db`. Khi nhắm `api` bằng `up`, Compose xử lý nhánh này theo các điều kiện tương ứng. Đây là **mẫu giải thích**, không phải tệp runnable vì các image ví dụ và biến khởi tạo chưa được cung cấp. Trong stack thật, job migration phải idempotent hoặc có cơ chế không chạy nhầm khi triển khai lại.

## 4. up SERVICE và up --no-deps SERVICE

Cú pháp cơ bản:

```bash
docker compose up [OPTIONS] [SERVICE...]
```

`docker compose up` có thể tạo hoặc tạo lại container, network và tài nguyên liên quan theo cấu hình. Khi chọn một service, Compose xử lý chính service đó **và những dependency cần thiết**. Nếu cấu hình/image của service thay đổi, `up` có thể tạo lại container để áp dụng thay đổi và giữ các volume được mount.

**Không phải lúc nào dependency cũng bị tạo lại.** Nếu service phụ thuộc đã chạy với cấu hình phù hợp, Compose có thể giữ container hiện hữu. Vì vậy cần tránh cách hiểu “chạy `up api` là luôn xóa và tạo lại database”.

Tùy chọn `--no-deps` có nghĩa **không tự khởi động các service được khai báo liên quan như dependency**. Ví dụ muốn cập nhật riêng Adminer khi PostgreSQL đã được quản lý và sẵn sàng:

```bash
docker compose up -d --no-deps adminer
```

Nó phù hợp khi:

- Chỉ thay image/cấu hình của một service chạy lâu dài.
- Các dependency đã được khởi chạy và kiểm tra riêng.
- Người vận hành muốn tránh Compose thao tác thêm các dependency trong lượt chạy này.

Nó **không phù hợp** nếu database đang dừng mà Adminer cần kết nối ngay; cũng không tự kiểm tra rằng PostgreSQL healthy. Bỏ dependency startup không làm các lỗi kết nối của ứng dụng biến mất.

Nếu chỉ cần chờ service đạt trạng thái running/healthy, Compose hiện đại cũng hỗ trợ `docker compose up --wait db` (có thể kết hợp `--wait-timeout`). Điều này giúp kiểm tra database trước khi dùng `--no-deps` cho ứng dụng phụ thuộc.

## 5. run SERVICE: một container tác vụ, không thay thế up

Cú pháp:

```bash
docker compose run [OPTIONS] SERVICE [COMMAND] [ARGS...]
```

`run` tạo **một container mới chạy lệnh một lần**, lấy phần lớn cấu hình từ service: image, environment, network và mount. Nó không biến container đang chạy của service thành một tác vụ, cũng không nhất thiết công bố cổng host đã khai báo trong service.

Các điểm khác với `up SERVICE`:

| Khía cạnh | `up -d service` | `run --rm service command` |
| --- | --- | --- |
| Mục tiêu | Duy trì service theo cấu hình | Chạy một lệnh một lần |
| Container chính | Container do Compose quản lý như phiên bản của service | Container **one-off** mới |
| Lệnh khởi chạy | Theo `command`/`entrypoint` đã khai báo | `command` đưa vào CLI ghi đè `command` của service; `entrypoint` vẫn theo cấu hình nếu không ghi đè |
| Dependency | Có thể khởi chạy theo quan hệ | Có thể khởi chạy theo quan hệ; `--no-deps` để bỏ qua |
| `ports` của service | Được áp dụng | **Không tự công bố**, trừ khi dùng `--service-ports` hoặc `-p` |
| Vòng đời | Dùng `up`, `stop`, `start`, `down` | Có thể dùng `--rm` xóa container khi lệnh xong |
| Thường dùng | Web, API, database, worker | Migration, lệnh kiểm thử, CLI quản trị |

Ví dụ mẫu:

```bash
docker compose run --rm cli-tool --version
docker compose run --rm --no-deps cli-tool --version
```

Cả hai đều chọn `cli-tool`, nhưng lệnh thứ nhất có thể chuẩn bị dependency, lệnh thứ hai không. Nếu lệnh CLI cần database mà database chưa chạy, `--no-deps` có thể gây lỗi. Trong CI, có thể thêm `-T` cho `run` để tắt TTY khi không có terminal tương tác.

**Cẩn thận với `--service-ports`:** nếu chạy một container one-off từ service web và công bố cùng cổng host với container web đang chạy, hai container có thể tranh cổng. Compose mặc định không công bố `ports` cho `run` chính để tránh một loại xung đột như vậy.

## 6. exec và start: service đã tồn tại khác với service cần được tạo

`docker compose exec db ...` chạy một **tiến trình mới bên trong container đang chạy** của service `db`. Lệnh này không yêu cầu Compose dựng lại nhánh phụ thuộc:

```bash
docker compose exec db psql -U demo -d demo -c "SELECT 1;"
```

Điều kiện là container `db` đã chạy và có chương trình `psql`. Nếu service chưa chạy, `exec` báo lỗi; nó không tự biến thành `up`.

`docker compose start db` chỉ **khởi chạy lại container đã được tạo trước đó rồi đang dừng**. Nó không tạo container mới và không phải công cụ thay thế `up` khi cấu hình đã thay đổi hoặc chưa từng dựng stack.

`docker compose restart db` **khởi động lại container**, nhưng không áp dụng những thay đổi cấu hình cần tạo lại container. Với quan hệ `depends_on.restart: true`, một số thao tác Compose chủ động lên dependency có thể khiến service phụ thuộc cũng được restart; đó là tính năng riêng và **không đồng nghĩa** với restart policy của container. Khi cần cập nhật cấu hình, nên dùng `docker compose up -d SERVICE` theo phạm vi mong muốn.

Những lệnh như `logs`, `ps`, `config` chỉ dùng quan sát hoặc kiểm tra; chúng không phải lệnh khởi động dependency:

```bash
docker compose config
docker compose ps -a
docker compose logs --tail=50 db
```

## 7. Bài thực hành: PostgreSQL, Adminer và công cụ psql một lần

Bài thực hành dùng ba service để thấy rõ ai được khởi chạy khi ta chỉ định **một tên service**.

- `db`: PostgreSQL 16, có named volume giữ dữ liệu và healthcheck.
- `adminer`: giao diện web quản lý database, phụ thuộc `db` đạt trạng thái healthy.
- `psql`: công cụ CLI dùng image PostgreSQL, phụ thuộc `db`, chỉ chạy khi ta gọi trực tiếp `run`. Dùng `profiles: [tools]` để không tự chạy trong lệnh `up` mặc định.

### 7.1. Tạo hai tệp cấu hình

Cấu trúc thư mục:

```text
dependency-lab/
├── compose.yaml
└── .env
```

**Tệp `compose.yaml`:**

```yaml
name: dependency-lab

services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: demo
      POSTGRES_DB: demo
      POSTGRES_PASSWORD: ${DB_PASSWORD:?Hay tao DB_PASSWORD trong .env}
    volumes:
      - pgdata:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U $$POSTGRES_USER -d $$POSTGRES_DB"]
      interval: 5s
      timeout: 3s
      retries: 12
    networks:
      - backend

  adminer:
    image: adminer:4
    environment:
      ADMINER_DEFAULT_SERVER: db
    depends_on:
      db:
        condition: service_healthy
    ports:
      - "127.0.0.1:8080:8080"
    networks:
      - backend

  psql:
    image: postgres:16-alpine
    entrypoint: ["psql"]
    environment:
      PGHOST: db
      PGUSER: demo
      PGDATABASE: demo
      PGPASSWORD: ${DB_PASSWORD:?Hay tao DB_PASSWORD trong .env}
    depends_on:
      db:
        condition: service_healthy
    profiles:
      - tools
    networks:
      - backend

networks:
  backend:

volumes:
  pgdata:
```

**Tệp `.env`** (chỉ để thực hành cục bộ):

```dotenv
DB_PASSWORD=local-demo-change-me
```

Trong ví dụ, `DB_PASSWORD` được Compose nội suy từ biến môi trường hoặc tệp `.env`. PostgreSQL đọc `POSTGRES_PASSWORD` lúc khởi tạo dữ liệu rỗng; service `psql` dùng `PGPASSWORD` để đăng nhập. Không commit mật khẩu thật vào Git, cũng không coi `.env` là cơ chế lưu secrets an toàn. Với hệ thống thật hãy quản lý secrets bằng giải pháp phù hợp; `docker compose config` có thể hiển thị giá trị môi trường đã nội suy.

Không khai báo `ports` trên `db`, vì `adminer` và `psql` liên lạc với PostgreSQL qua hostname `db`, cổng nội bộ `5432` trên network `backend`. Cổng `8080` của Adminer chỉ được công bố ở loopback của host.

### 7.2. Dự đoán đồ thị trước khi chạy

```mermaid
flowchart TD
    A["adminer (web UI)"] -->|"service_healthy"| DB["db (PostgreSQL)"]
    P["psql (profile tools)"] -->|"service_healthy"| DB
    DB --- V["pgdata (named volume)"]
```

Tập service cần thiết theo mỗi lệnh:

| Lệnh | Nhánh Compose phải xét | Mong đợi sau khi chạy từ trạng thái chưa có container |
| --- | --- | --- |
| `up -d adminer` | `adminer → db` | `db` healthy rồi `adminer` chạy; `psql` không chạy |
| `up -d db` | `db` | Chỉ database (không tự bật Adminer) |
| `up -d --no-deps adminer` | Chỉ `adminer` | Không tự dựng database; giao diện có thể chạy nhưng không đăng nhập DB được |
| `run --rm psql -c "SELECT 1;"` | `psql → db` | Khởi động `db` nếu cần, rồi chạy một container psql và xóa nó khi xong |
| `run --rm --no-deps psql -c "SELECT 1;"` | Chỉ container psql one-off | Chỉ kết nối được nếu `db` đã được chuẩn bị và sẵn sàng bằng cách khác |

Tùy trạng thái hiện tại và phiên bản Compose, có thể thấy các bước pull, create, start hoặc recreate khác nhau. Điều quan trọng là **phạm vi dịch vụ** và **điều kiện phụ thuộc**, không phải số dòng output.

### 7.3. Kiểm tra và chạy riêng Adminer

Mở terminal trong thư mục `dependency-lab`:

```bash
docker compose config --quiet
docker compose config
docker compose up -d adminer
docker compose ps
```

Quan sát: `db` và `adminer` được tạo/chạy; `psql` không chạy vì không được chọn và thuộc profile `tools`. Compose chờ healthcheck của `db` trước khi bắt đầu `adminer` do `depends_on.condition: service_healthy`.

Mở `http://localhost:8080` trên máy đang chạy Docker, chọn PostgreSQL và đăng nhập với:

| Trường Adminer | Giá trị |
| --- | --- |
| System | PostgreSQL |
| Server | `db` |
| Username | `demo` |
| Password | `local-demo-change-me` |
| Database | `demo` |

Nếu đăng nhập được, Adminer truy cập database qua tên service trên network nội bộ, không phụ thuộc tên container do Compose tự sinh.

### 7.4. Chạy lệnh psql một lần

Sau khi `db` đã sẵn sàng, chạy:

```bash
docker compose run --rm psql -c "SELECT current_database();"
```

`psql` có `profiles: [tools]` nhưng khi gọi **đích danh** service qua `run`, Compose có thể sử dụng service đó mà không cần bật profile cho toàn bộ stack. Vì `psql depends_on db`, lệnh cũng xem xét dependency `db` trước khi thực thi tác vụ.

Khi lệnh SQL hoàn thành, container one-off của `psql` được xóa nhờ `--rm`. Container `db` và `adminer` vẫn có thể tiếp tục chạy. Kiểm tra:

```bash
docker compose ps
docker compose logs --tail=30 db
```

Đây là mẫu tốt cho các thao tác quản trị và bài kiểm thử chạy một lần. Nếu cần chạy lệnh SQL **bên trong container database hiện hữu** thay vì tạo container one-off, sử dụng:

```bash
docker compose exec db psql -U demo -d demo -c "SELECT current_database();"
```

Sự khác biệt: `run` tạo container mới theo service `psql`; `exec` chạy một tiến trình trong container đã chạy của service `db`.

### 7.5. Thử --no-deps khi database đã sẵn sàng

Gỡ container/network của stack sau khi kết thúc các bước trước:

```bash
docker compose down
```

Named volume `pgdata` được giữ theo mặc định. Ta dựng riêng database và **đợi database healthy** bằng tùy chọn `--wait`:

```bash
docker compose up --wait db
docker compose ps
```

Sau đó chạy riêng Adminer và bỏ qua bước tự khởi động dependency:

```bash
docker compose up -d --no-deps adminer
docker compose ps
```

Adminer vẫn có thể truy cập database vì `db` đã chạy và sẵn sàng **từ bước trước**. Đây là lúc dùng `--no-deps` có chủ đích: ta đã chủ động quản lý trạng thái dependency.

Tiếp tục thử psql mà không tự khởi động dependency:

```bash
docker compose run --rm --no-deps psql -c "SELECT 1;"
```

Lệnh hoàn thành nếu `db` vẫn sẵn sàng và thông tin kết nối đúng. Nếu dừng `db` rồi gọi lại, Compose sẽ **không** tự bật `db` khi có `--no-deps`; lệnh psql có thể lỗi DNS, timeout hoặc connection refused tùy trạng thái container/network. Đây là hậu quả tự nhiên của việc bỏ bước chuẩn bị dependency, không phải lỗi cú pháp của Compose.

### 7.6. Dọn môi trường thực hành

```bash
docker compose down
```

`down` dừng/xóa các container và network do project quản lý nhưng mặc định giữ named volume `pgdata`. **Không dùng `docker compose down -v` trừ khi chủ động muốn xóa cả volume và dữ liệu PostgreSQL thực hành.** Lưu ý đổi tên project sẽ có thể dẫn đến một named volume thực tế khác mang tiền tố project mới.

## 8. Phạm vi ảnh hưởng trong thực tế

Chọn đúng command cần dựa vào mục đích, không chỉ dựa vào “muốn ít container hơn”.

| Bạn muốn | Lệnh phù hợp | Giới hạn cần biết |
| --- | --- | --- |
| Dựng nhánh ứng dụng cần để chạy UI | `docker compose up -d adminer` | Thường bao gồm dependency `db`; không bao gồm service không liên quan |
| Dựng chỉ PostgreSQL | `docker compose up -d db` | Không tự bật service phụ thuộc vào DB như Adminer |
| Cập nhật Adminer khi DB đã healthy | `docker compose up -d --no-deps adminer` | Nếu DB đang dừng sẽ không tự khởi động |
| Chạy câu SQL bằng container tạm | `docker compose run --rm psql -c "SELECT 1;"` | One-off container, dependencies vẫn được xét |
| Chạy SQL không động vào dependency startup | `docker compose run --rm --no-deps psql -c "SELECT 1;"` | Phải bảo đảm DB sẵn sàng từ trước |
| Xem trạng thái | `docker compose ps` | Chỉ quan sát, không khởi chạy |
| Debug PostgreSQL đang chạy | `docker compose exec db sh` | Không chạy được nếu container db chưa chạy |
| Khởi động container đã stop | `docker compose start db` | Không tạo mới khi chưa có container |
| Áp dụng image/config mới của một service | `docker compose up -d SERVICE` | Có thể tái tạo container khi cần, khác `restart` |
| Xem cấu hình sau nội suy | `docker compose config` | Không xác minh image tải được, network/cổng host hoạt động |

Trong CI, có thể tách các bước “dựng dependency”, “chờ healthy”, “chạy tác vụ”, “đọc exit code”, “dọn stack” để dễ phân tích lỗi. Với môi trường phát triển, dùng `up -d <service>` và dependency khai báo đúng thường ít rủi ro hơn so với bật `--no-deps` theo thói quen.

## 9. Những hiểu nhầm và lỗi thường gặp

| Hiện tượng / suy luận sai | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| “Chỉ gọi `up -d adminer`, sao DB cũng khởi động?” | `adminer depends_on db`, Compose giải quyết nhánh phụ thuộc | Đây là hành vi theo cấu hình; dùng `--no-deps` **chỉ khi** DB đã được quản lý riêng |
| “Chạy `up -d db` phải kéo Adminer lên” | Quan hệ phụ thuộc có hướng, không chạy ngược | Gọi đích danh `adminer` khi muốn mở UI |
| “Hai service cùng network thì Compose tự bật cả hai” | Network chỉ tạo đường giao tiếp, không mặc định tạo quan hệ khởi động | Khai báo `depends_on` cho thành phần cần điều phối |
| “`depends_on` là bảo đảm database luôn sẵn sàng” | Mặc định chỉ đợi trạng thái chạy; không đảm bảo đủ điều kiện nghiệp vụ | Dùng `service_healthy`, healthcheck phù hợp, và retry trong ứng dụng |
| “`--no-deps` khiến API không cần DB” | Chỉ bỏ bước khởi chạy dependency | Kiểm tra DB bên ngoài hoặc chuẩn bị trước, vẫn giữ kết nối đúng |
| “`run --rm psql` sẽ dùng lại container `db`” | `run` tạo container one-off từ service được chọn | Dùng `exec db ...` khi muốn chạy lệnh bên trong DB hiện có |
| “`run web` phải mở cổng web như `up web`” | `run` không công bố ports của service mặc định | Dùng `--service-ports` khi thực sự cần, tránh xung đột cổng host |
| “`start adminer` chạy được dù chưa từng `up`” | `start` chỉ dùng container đã có | Dùng `up -d adminer` để tạo nếu chưa có |
| “Thay cấu hình rồi `restart` là đủ” | `restart` không áp dụng cập nhật cần tái tạo container | Dùng `up -d` với phạm vi phù hợp |
| “`up -d` mà `psql` không tự chạy là lỗi” | `psql` thuộc `profiles: [tools]`, không phải service chạy nền mặc định | Gọi `docker compose run --rm psql ...` hoặc bật profile có chủ đích |
| “DB healthy đồng nghĩa mọi truy vấn đều chạy được” | Healthcheck `pg_isready` chỉ thử mức sẵn sàng kết nối | Kiểm tra schema/migration và quyền truy cập riêng |
| “Dọn bằng `down -v` không ảnh hưởng dữ liệu” | `-v` xóa named volume do Compose quản lý | Chỉ dùng khi chủ động muốn hủy dữ liệu; sao lưu nếu cần |

Một quy trình chẩn đoán ngắn:

```bash
docker compose config --quiet
docker compose config
docker compose ps -a
docker compose logs --tail=50 db
docker compose logs --tail=50 adminer
```

Nếu lệnh chưa đưa dependency lên, hãy kiểm tra **đồ thị `depends_on`**, các profile đang kích hoạt và có dùng `--no-deps` hay không. Nếu dependency đã chạy nhưng ứng dụng vẫn lỗi, hãy chuyển sang kiểm tra **healthcheck, network, biến môi trường, tên service, dữ liệu và log ứng dụng**. Cùng một hiện tượng “không kết nối được database” có thể đến từ hai lớp hoàn toàn khác nhau: orchestration chưa khởi động DB hoặc DB đã chạy nhưng chưa sẵn sàng.

## 10. Bài tập tự kiểm tra

**Câu 1.** Một stack có `web depends_on api` và `api depends_on db`. Nếu tất cả container chưa có, `docker compose up -d web` cần xét những service nào?

**Đáp án:** `web`, `api` và `db`. Quan hệ được xử lý theo chuỗi phụ thuộc. Còn thứ tự readiness chi tiết tùy điều kiện `depends_on` và healthcheck của mỗi service.

**Câu 2.** Gọi `docker compose up -d db` có làm `web` và `api` chạy theo không?

**Đáp án:** Không chỉ vì chúng phụ thuộc vào `db`. Compose xét dependency theo hướng từ service được chọn đến service nó cần, không tự chạy mọi service phụ thuộc ngược lại.

**Câu 3.** Có cùng network `backend` nhưng không khai báo `depends_on`. Compose có tự phát hiện `api` cần `db` vì API dùng hostname `db` không?

**Đáp án:** Không. Cùng network cung cấp kết nối và phân giải tên; nó không phải khai báo thứ tự khởi động.

**Câu 4.** `docker compose up -d --no-deps api` có xóa các container database đang chạy không?

**Đáp án:** Không. `--no-deps` ngăn Compose **tự khởi động** dependency cho lệnh này; container DB đang chạy không bị nó tự dừng. Nhưng nếu DB chưa chạy thì API vẫn có thể lỗi kết nối.

**Câu 5.** `docker compose run --rm psql -c "SELECT 1;"` khác gì với `docker compose exec db psql -c "SELECT 1;"`?

**Đáp án:** `run` tạo một container one-off theo cấu hình service `psql` rồi xóa sau khi hoàn thành; có thể chuẩn bị dependency. `exec` chạy tiến trình mới bên trong container đang chạy của `db` và không tạo container one-off.

**Câu 6.** Vì sao `docker compose run web` thường không thể truy cập qua cổng host trong `ports:` như khi gọi `up web`?

**Đáp án:** `run` mặc định không công bố mapping `ports` để tránh đụng cổng với service khác. Có thể dùng `--service-ports` hoặc `-p` khi thật sự cần công bố cổng cho container one-off.

**Câu 7.** Nếu `db` có healthcheck và `adminer depends_on db: condition: service_healthy`, liệu Adminer có bảo đảm hoạt động mọi lúc sau khi `up` không?

**Đáp án:** Không. Compose chờ healthy ở giai đoạn tạo/khởi động phụ thuộc. Kết nối vẫn có thể mất hoặc database có thể chưa đủ schema/phân quyền cho thao tác thực tế; ứng dụng phải xử lý lỗi và retry phù hợp.

**Câu 8.** Dùng `docker compose start api` khi chưa từng gọi `up` có đủ để tạo và chạy API cùng DB không?

**Đáp án:** Không. `start` chỉ khởi chạy container đã được tạo trước đó. Dùng `up -d api` để Compose tạo tài nguyên và xử lý các dependency cần thiết.

## 11. Ghi nhớ

1. **Tên service sau lệnh là đích trực tiếp**, nhưng `up SERVICE` và `run SERVICE` có thể khởi chạy **các dependency của đích**.
2. **Dependency có hướng và có thể bắc cầu**. Chạy database không tự kéo các consumer của nó lên.
3. **`--no-deps` giới hạn bước tự khởi động dependency**, không đảm bảo ứng dụng hoạt động khi dependency bị thiếu.
4. **`depends_on` ngắn phục vụ thứ tự**; `service_healthy` và `service_completed_successfully` hỗ trợ đợi điều kiện cụ thể, song không thay thế logic phục hồi của ứng dụng.
5. **`up` phục vụ service lâu dài; `run` phục vụ tác vụ một lần; `exec` chạy lệnh trong container đã chạy; `start` chỉ chạy lại container đã tồn tại.**
6. **Dùng `config`, `ps` và `logs`** để xác minh nhánh được khởi động trước khi điều tra sự cố network, dữ liệu hay secrets.

### Tài liệu chính thức để đối chiếu lệnh

- [Docker Docs — docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/)
- [Docker Docs — docker compose run](https://docs.docker.com/reference/cli/docker/compose/run/)
- [Docker Docs — Control startup and shutdown order](https://docs.docker.com/compose/how-tos/startup-order/)
- [Docker Docs — Using profiles with Compose](https://docs.docker.com/compose/how-tos/profiles/)

Nắm rõ phạm vi dependency khi chọn một service giúp vận hành stack có chủ đích: chỉ chạy nhánh cần thiết nhưng vẫn bảo đảm điều kiện khởi động, hạn chế thao tác thừa và dễ tái tạo quy trình từ máy phát triển đến kiểm thử tích hợp.
