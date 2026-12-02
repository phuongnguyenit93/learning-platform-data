# Phân biệt tên service với thuộc tính cấu hình bên trong service

Trong Docker Compose, một dấu cách thụt dòng sai có thể khiến một khóa vốn là **thuộc tính** bị hiểu thành **tên service**, hoặc khiến tên service nằm sai vị trí và bị coi là thuộc tính không hợp lệ. Vì Compose dùng YAML theo cấu trúc lồng nhau, cần hiểu **khóa nào do người viết đặt tên** và **khóa nào thuộc cú pháp đã được Compose định nghĩa**.

Bài học này thuộc chương **Cấu trúc Compose YAML** của module **DEVOPS_DOCKER_COMPOSE**. Ta sẽ đọc và tự viết các khai báo nhiều service, nhận diện các thuộc tính như `image`, `ports`, `environment`, `networks`, `volumes`, `depends_on` và `healthcheck`, rồi kiểm tra bằng lệnh của Compose. Đây là nền tảng để dựng stack phát triển/kiểm thử có thể tái tạo, xử lý phụ thuộc, cấu hình môi trường, dữ liệu bền vững và lỗi khởi động.

## 1. Hai loại khóa khác nhau trong cấu trúc `services`

Xét tệp `compose.yaml` nhỏ nhất sau:

```yaml
name: my-demo

services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8080:80"
```

Trong ví dụ này:

- `name` và `services` là **khóa cấp cao nhất** theo Compose Specification. `my-demo` là giá trị của `name`.
- `web` là **tên service do người viết chọn**. Compose không yêu cầu mọi ứng dụng đều có service tên `web`; có thể dùng `frontend`, `api`, `db` hoặc tên hợp lệ khác.
- `image` và `ports` là **thuộc tính được Compose định nghĩa bên trong service**. Ta không tùy tiện đổi `image` thành `dockerImage` hay `ports` thành `publicPort`.
- `nginx:stable-alpine` là **giá trị của thuộc tính `image`**, không phải tên service.
- Chuỗi `127.0.0.1:8080:80` là **phần tử của danh sách `ports`**, không phải một tên service hay một khóa YAML mới.

Cấu trúc dạng cây:

```text
compose.yaml
├── name: my-demo                 ← khóa cấp cao nhất của Compose
└── services:                     ← khóa cấp cao nhất của Compose
    └── web:                      ← TÊN service tự chọn
        ├── image: ...            ← thuộc tính chuẩn của service
        └── ports:                ← thuộc tính chuẩn của service
            └── - "..."           ← phần tử danh sách
```

**Quy tắc đọc:** Ngay bên dưới `services:`, mỗi khóa là **một tên service**. Ngay bên dưới **từng tên service**, các khóa là **thuộc tính cấu hình** mà Compose biết cách xử lý. Một service có thể có nhiều thuộc tính, nhưng chỉ có một tên ở vị trí khóa con của `services`.

Có thể ghi nhớ bằng đường dẫn khái niệm:

| Đường dẫn | Vai trò |
| --- | --- |
| `services` | Bảng chứa khai báo các service |
| `services.web` | Một service tên `web` |
| `services.web.image` | Thuộc tính `image` của service `web` |
| `services.web.ports` | Thuộc tính `ports` của service `web` |
| `services.web.ports[0]` | Ánh xạ cổng đầu tiên trong danh sách |

Đường dẫn trong bảng chỉ là cách gọi để hình dung cấu trúc; không phải lệnh hoặc biểu thức phải chép vào `compose.yaml`.

## 2. Tên service do người dùng đặt

Ví dụ ứng dụng có hai service:

```yaml
services:
  frontend:
    image: nginx:stable-alpine

  database:
    image: postgres:16-alpine
    environment:
      POSTGRES_PASSWORD: example-local-only
```

Ở cùng mức thụt dòng ngay dưới `services`, `frontend` và `database` là **hai tên service**. Cả hai đều có thuộc tính `image` riêng. Compose sẽ hiểu đây là hai bản khai báo thành phần độc lập.

### Tên service có ý nghĩa gì khi vận hành?

Tên service được sử dụng để:

1. **Chỉ định service trong câu lệnh**, chẳng hạn `docker compose logs frontend` hoặc `docker compose exec database ...`.
2. **Tham chiếu phụ thuộc**, chẳng hạn `depends_on: [database]` từ service khác.
3. **Phân giải tên trên network chung**: container cùng network Compose thường truy cập dịch vụ bằng hostname là tên service, ví dụ `database:5432`.
4. **Liên hệ container với service**: một service có thể chạy một hoặc nhiều container; Compose gắn nhãn và quản lý container theo service tương ứng.

Tên service **không đồng nhất** với những tên khác:

| Thành phần | Ví dụ | Ai quyết định? |
| --- | --- | --- |
| Tên Compose project | `my-demo` | `name:`, tùy chọn `-p` hoặc cơ chế chọn tên project |
| Tên service | `database` | Khóa trực tiếp dưới `services:` |
| Tên image | `postgres:16-alpine` | Giá trị thuộc tính `image:` |
| Tên container | Thường dạng `my-demo-database-1` | Compose tự sinh, hoặc cấu hình `container_name:` |
| Hostname dùng giữa service | `database` | Tên service được phân giải trên network chung |

**Đừng dựa vào tên container tự sinh để kết nối các service.** Tên container có thể đổi khi tái tạo hoặc đặt project khác. Tên service là điểm truy cập thích hợp hơn trên network chung; khi một service có nhiều replica, cơ chế phân giải tên và cách cân bằng tải cần được hiểu theo từng môi trường.

`container_name` là **thuộc tính** của service, không phải chỗ để khai báo thêm một service. Việc cố định `container_name` cũng giới hạn khả năng scale service thành nhiều container; bài thực hành này không cần thuộc tính đó.

### Chọn tên sao cho dễ hiểu

Tên như `api`, `web`, `db`, `worker` truyền đạt **vai trò** của thành phần. Nên chọn tên ngắn, rõ, nhất quán và hợp lệ theo quy tắc Compose. Tránh nhầm tên vai trò với giá trị image: service `db` có thể dùng image `postgres:16-alpine`, còn service `web` có thể được xây từ Dockerfile của ứng dụng, không nhất thiết dùng image tên `web`.

Một từ như `image` có ý nghĩa khác nhau theo **vị trí** trong YAML: bên trong một service, `image:` là thuộc tính chuẩn; ngay dưới `services:`, một khóa được diễn giải là tên service. Vì vậy hãy ưu tiên tên service mô tả vai trò thay vì những tên dễ gây hiểu nhầm với thuộc tính cấu hình.

## 3. Thuộc tính cấu hình: từ khóa Compose nhận diện

Sau khi khai báo tên service, mỗi khóa con của service phải phù hợp với cú pháp Compose. Dưới đây là các thuộc tính thường gặp:

| Thuộc tính | Giá trị thường dùng | Tác dụng |
| --- | --- | --- |
| `image` | Chuỗi tên image/tag/digest | Chọn image để tạo container |
| `build` | Đường dẫn hoặc mapping build context | Build image từ mã nguồn/Dockerfile |
| `command` | Chuỗi hoặc danh sách đối số | Ghi đè lệnh mặc định của image |
| `entrypoint` | Chuỗi hoặc danh sách đối số | Ghi đè entrypoint của image |
| `ports` | Danh sách ánh xạ cổng | Công bố cổng container ra host |
| `environment` | Mapping hoặc danh sách `KEY=VALUE` | Truyền biến môi trường vào container |
| `env_file` | Đường dẫn/danh sách file | Nạp biến môi trường vào container |
| `networks` | Danh sách hoặc mapping mạng tham gia | Kết nối container với network |
| `volumes` | Danh sách mount | Gắn named volume hoặc bind mount |
| `depends_on` | Danh sách hoặc mapping phụ thuộc | Mô tả thứ tự/điều kiện khởi động phụ thuộc |
| `healthcheck` | Mapping có `test`, `interval`, ... | Định nghĩa phép kiểm tra sức khỏe |
| `restart` | Giá trị chính sách restart | Chọn hành vi restart container khi tiến trình kết thúc |
| `secrets` | Danh sách hoặc mapping tham chiếu secret | Cấp secret đã khai báo cho service |
| `profiles` | Danh sách tên profile | Chỉ kích hoạt service ở các profile phù hợp |

Đây là **thuộc tính**, vì vậy chúng luôn nằm dưới một tên service trong phần `services`. Không phải mọi thuộc tính đều bắt buộc; ví dụ Nginx đơn giản chỉ cần `image` và có thể thêm `ports` khi muốn truy cập từ host.

**Đừng nhầm thuộc tính với giá trị của thuộc tính.** Trong ví dụ:

```yaml
services:
  api:
    image: mycompany/api:1.0
    environment:
      APP_ENV: development
      LOG_LEVEL: info
    ports:
      - "127.0.0.1:8080:8080"
```

- `api`: tên service.
- `image`, `environment`, `ports`: thuộc tính được Compose hiểu.
- `APP_ENV`, `LOG_LEVEL`: **tên biến môi trường của ứng dụng**, không phải tên service và cũng không phải thuộc tính cùng cấp với `image`.
- `development`, `info`: giá trị biến; `mycompany/api:1.0`: giá trị image.

**Phân biệt nội suy và truyền biến:** Một tệp `.env` thường là nguồn giá trị để Compose nội suy biểu thức `${VAR}` khi xử lý khai báo. Nó không tự động chuyển mọi biến vào container. Muốn tiến trình nhận biến, dùng `environment` hoặc `env_file` thích hợp. Với dữ liệu nhạy cảm, tránh hard-code mật khẩu/token trong `compose.yaml` hoặc commit `.env` chứa secrets thật; nên thiết kế cấp secrets riêng cho môi trường triển khai.

## 4. Nhìn vào vị trí thụt dòng để phân biệt

YAML dùng khoảng trắng để biểu diễn cấp lồng nhau. Hai dấu cách mỗi cấp là **quy ước dễ đọc**, không phải yêu cầu bắt buộc phải đúng hai; điều quan trọng là thụt dòng nhất quán và đúng cấp.

### Đúng: hai service nằm cùng cấp

```yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8080:80"

  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_PASSWORD: example-local-only
```

`web` và `db` đều nằm trực tiếp dưới `services`, mỗi service sở hữu thuộc tính `image` và các thuộc tính riêng.

### Sai 1: đưa tên service xuống bên trong service khác

```yaml
# SAI: db đang nằm trong cấu hình của web
services:
  web:
    image: nginx:stable-alpine
    db:
      image: postgres:16-alpine
```

`services.web.db` bị hiểu là **một thuộc tính tên `db` của `web`**, không phải service thứ hai. Compose không định nghĩa thuộc tính service `db` như vậy và có thể báo lỗi thuộc tính bổ sung không hợp lệ.

**Sửa:** đưa `db:` ra cùng cấp thụt dòng với `web:`.

### Sai 2: đưa thuộc tính lên ngang hàng với tên service

```yaml
# SAI: image không còn là thuộc tính bên trong web
services:
  web:
  image: nginx:stable-alpine
```

Ở đây, `image` nằm ngay dưới `services`. Compose có thể đọc nó như **một tên service**, trong khi giá trị là chuỗi thay vì mapping cấu hình service; đồng thời `web` không chứa thuộc tính hợp lệ để chạy Nginx.

**Sửa:** thụt `image:` vào sâu hơn `web:`.

### Sai 3: tưởng cấu hình service là danh sách

```yaml
# SAI: mỗi phần tử là một mapping trong danh sách
services:
  - web:
      image: nginx:stable-alpine
  - db:
      image: postgres:16-alpine
```

`services` cần là **mapping tên service → cấu hình service**, không phải danh sách các phần tử có dấu `-`.

**Sửa:** xóa dấu `-` trước `web:` và `db:`, đặt hai khóa cùng cấp dưới `services:`.

### Sai 4: đặt thuộc tính `ports` ở cấp cao nhất

```yaml
# SAI: ports nằm ngoài service
services:
  web:
    image: nginx:stable-alpine

ports:
  - "127.0.0.1:8080:80"
```

Compose không dùng khóa `ports` cấp cao nhất để công bố cổng cho tất cả service. `ports` là thuộc tính **của một service cụ thể**.

**Sửa:** chuyển `ports:` vào trong `services.web`.

Một cách kiểm tra bằng mắt: xác định vị trí `services:`, tìm các tên service ngay bên dưới, rồi kiểm tra rằng `image`/`ports`/`environment`/`healthcheck` đều là **con trực tiếp** của tên service tương ứng.

## 5. Cùng một từ có thể xuất hiện ở nhiều cấp

Hai từ `networks` và `volumes` dễ gây nhầm vì chúng có thể xuất hiện cả bên trong service lẫn ở cấp cao nhất. Tuy cùng cách viết, **vai trò khác nhau tùy vị trí**.

```yaml
services:
  db:
    image: postgres:16-alpine
    volumes:
      - dbdata:/var/lib/postgresql/data
    networks:
      - backend

networks:
  backend:

volumes:
  dbdata:
```

Đọc cấu trúc:

- `services.db.volumes`: danh sách **mount** của service `db`; dòng `dbdata:/var/lib/postgresql/data` nói container dùng volume nào, tại đâu.
- `volumes.dbdata`: **khai báo named volume** có tên logic `dbdata` ở cấp project.
- `services.db.networks`: danh sách **network mà container `db` tham gia**.
- `networks.backend`: **khai báo network** `backend` ở cấp project.

Sơ đồ giúp nhìn cấp:

```mermaid
flowchart TB
    C["compose.yaml"] --> S["services"]
    C --> NN["networks (cấp cao nhất)"]
    C --> VV["volumes (cấp cao nhất)"]
    S --> DB["db (tên service)"]
    DB --> IM["image (thuộc tính)"]
    DB --> SN["networks (service tham gia)"]
    DB --> SV["volumes (mount vào container)"]
    SN --> BN["backend"]
    NN --> ND["backend: khai báo network"]
    SV --> DN["dbdata:/var/lib/postgresql/data"]
    VV --> VD["dbdata: khai báo volume"]
```

Các tên `backend` và `dbdata` là **tên tài nguyên do người viết chọn**, không phải tên service. Dùng cùng tên ở vị trí tham chiếu và khai báo để Compose nối đúng tài nguyên.

Tương tự, với thuộc tính `depends_on`:

```yaml
services:
  api:
    image: example/api:1.0
    depends_on:
      db:
        condition: service_healthy
```

`db` ở `services.api.depends_on.db` là **tên service được tham chiếu trong bản đồ phụ thuộc**, không phải lời khai báo service mới. Muốn khai báo `db` thực sự, phải có một khóa `db:` ngay dưới `services:`. Ví dụ này chỉ minh họa cấu trúc; một tệp thực tế phải bổ sung khai báo service `db` và healthcheck phù hợp.

## 6. Ví dụ hoàn chỉnh: hai service với các thuộc tính khác nhau

Ví dụ dưới đây cho thấy rõ **tên service** (`db`, `adminer`), **thuộc tính** (`image`, `ports`, `environment`, `healthcheck`, `depends_on`, `volumes`, `networks`) và **khóa lồng bên trong thuộc tính**. Hai service thực sự liên hệ với nhau: Adminer là giao diện web để kết nối PostgreSQL.

Tạo thư mục trống, trong đó có hai tệp:

**`compose.yaml`**

```yaml
name: structure-demo

services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: demo
      POSTGRES_DB: demo
      POSTGRES_PASSWORD: ${DB_PASSWORD:?Can cung cap DB_PASSWORD}
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U $$POSTGRES_USER -d $$POSTGRES_DB"]
      interval: 5s
      timeout: 3s
      retries: 12
    volumes:
      - dbdata:/var/lib/postgresql/data
    networks:
      - backend

  adminer:
    image: adminer:4
    environment:
      ADMINER_DEFAULT_SERVER: db
    ports:
      - "127.0.0.1:8080:8080"
    depends_on:
      db:
        condition: service_healthy
    networks:
      - backend

networks:
  backend:

volumes:
  dbdata:
```

**`.env`** (chỉ dùng cho môi trường học tập cục bộ):

```dotenv
DB_PASSWORD=demo-change-me
```

### Phân tích theo các cấp, không theo tên gọi bề ngoài

| Vị trí | Loại | Ý nghĩa |
| --- | --- | --- |
| `services.db` | Tên service | Khai báo thành phần PostgreSQL |
| `services.adminer` | Tên service | Khai báo thành phần giao diện Adminer |
| `services.db.image` | Thuộc tính service | Chọn image PostgreSQL |
| `services.db.environment.POSTGRES_DB` | Tên biến môi trường | Đặt tên database ban đầu khi tạo kho dữ liệu rỗng |
| `services.db.healthcheck.test` | Thuộc tính con của `healthcheck` | Lệnh kiểm tra khả năng kết nối của PostgreSQL |
| `services.adminer.depends_on.db` | Tham chiếu tên service | Adminer phụ thuộc vào service `db` |
| `services.adminer.depends_on.db.condition` | Thuộc tính con của phụ thuộc | Chờ `db` healthy trước khi khởi chạy Adminer |
| `services.adminer.environment.ADMINER_DEFAULT_SERVER` | Biến môi trường | Cấu hình mặc định tên máy chủ database cho Adminer |
| `services.db.volumes[0]` | Mount của service | Gắn `dbdata` vào thư mục dữ liệu PostgreSQL |
| `volumes.dbdata` | Khai báo tài nguyên | Định nghĩa named volume ở cấp project |
| `networks.backend` | Khai báo tài nguyên | Định nghĩa network `backend` ở cấp project |

Lệnh healthcheck dùng `$$POSTGRES_USER` và `$$POSTGRES_DB` để **tránh Compose nội suy biến ở máy host**; dấu `$` được giữ lại để shell trong container đọc biến môi trường. Với `${DB_PASSWORD:?...}`, Compose yêu cầu người chạy cung cấp giá trị qua môi trường hoặc tệp `.env` trước khi triển khai.

**Lưu ý vận hành:** `depends_on: condition: service_healthy` hỗ trợ chờ điều kiện healthcheck khi khởi động, không bảo đảm database đã có schema nghiệp vụ và không thay thế retry nếu dịch vụ mất kết nối sau đó. Named volume `dbdata` giúp dữ liệu tồn tại khi container `db` bị thay thế; `docker compose down -v` có thể xóa dữ liệu nếu volume này không thuộc loại external. Không sử dụng mật khẩu thật trong ví dụ hoặc commit `.env` chứa secret; `docker compose config` có thể in các giá trị đã nội suy.

### Thực hành nhận diện service bằng CLI

Từ thư mục chứa `compose.yaml` và `.env`:

```bash
docker compose config --quiet
docker compose config --services
docker compose config
```

Kết quả mong đợi của `docker compose config --services` gồm **hai tên service**:

```text
adminer
db
```

Thứ tự in ra có thể phụ thuộc phiên bản hoặc cách chuẩn hóa; điều cốt yếu là **không xuất hiện** `image`, `environment`, `healthcheck`, `networks` hoặc `volumes` trong danh sách service. Những từ đó là **thuộc tính hoặc khóa cấp tài nguyên**, không phải service.

Nếu máy có Docker Engine đang chạy và cổng `8080` còn trống, có thể triển khai:

```bash
docker compose up -d
docker compose ps
docker compose logs --tail=30 db
```

Truy cập `http://localhost:8080` trên máy chạy Docker, chọn PostgreSQL và đăng nhập với server `db`, user `demo`, password `demo-change-me`, database `demo`. Adminer tìm `db` bằng tên service trên network `backend`; không cần biết tên container tự sinh hay công bố cổng database ra host.

Thử xác định service qua `exec`:

```bash
docker compose exec db psql -U demo -d demo -c "SELECT current_database();"
```

Lệnh nhận đối số `db` là **tên service**, không phải tên image `postgres:16-alpine` và không phải một trong các thuộc tính như `environment`.

Dọn các container/network:

```bash
docker compose down
```

Lệnh trên mặc định giữ named volume `dbdata` để dùng lại khi `up` lần sau. Với image PostgreSQL, khi volume đã được khởi tạo, đổi `POSTGRES_DB` hoặc `POSTGRES_USER` không tự thay đổi database/user cũ; chúng phục vụ bước khởi tạo vùng dữ liệu rỗng.

## 7. Cách phát hiện sai tên service và thuộc tính khi sửa YAML

Khi Compose báo lỗi hoặc không chạy như mong muốn, hãy kiểm tra lần lượt:

1. **Có khóa `services:` đúng cấp cao nhất không?** Các tên service nằm ngay bên dưới hay bị đặt thành danh sách?
2. **Mỗi tên service có mapping cấu hình bên dưới không?** Không viết `services: web: nginx:stable-alpine` dưới dạng chuỗi thay cho mapping có khóa `image:`.
3. **Các khóa `image`, `ports`, `environment`, `depends_on` đã thụt vào đúng service chưa?** Nhầm cấp khiến chúng bị hiểu thành tên service hoặc thành thuộc tính của service khác.
4. **Tên xuất hiện trong `depends_on` có được khai báo dưới `services` chưa?** Nếu không có, Compose không tìm được phụ thuộc tương ứng.
5. **Tên network/volume được tham chiếu trong service có khai báo tương ứng ở cấp cao nhất khi cần không?** Không nhầm `services.db.volumes` với `volumes.dbdata`.
6. **Các giá trị biến đã được nội suy chưa?** Kiểm tra `docker compose config`; lưu ý lệnh này có thể hiện cả dữ liệu cấu hình nhạy cảm.

Các lệnh có ích:

```bash
docker compose config --quiet
docker compose config --services
docker compose config
docker compose ps
docker compose logs --tail=50 db
```

**Ví dụ đọc thông báo lỗi:** Nếu Compose nói service `web` có thuộc tính `db` không hợp lệ, hãy kiểm tra xem bạn có vô tình đặt `db:` sâu dưới `web:` hay không. Nếu thông báo lỗi đề cập đến `services.image` hoặc cấu hình của service `image`, nhiều khả năng thuộc tính `image:` đã bị đưa lên cùng cấp với tên service; khi đó cần sửa thụt dòng trước khi chạy lại lệnh liệt kê service.

Lỗi có thể được phát hiện ngay khi phân tích YAML, khi kiểm tra schema Compose, hoặc khi Docker Engine tạo container. Việc `docker compose config --quiet` chạy thành công xác minh được **cấu trúc khai báo**, nhưng không chứng minh image tải được, cổng host còn trống hay chương trình bên trong container đã khỏe mạnh.

## 8. Bài tập nhận diện nhanh

**Bài 1.** Đoạn YAML sau khai báo bao nhiêu service? Khóa nào là thuộc tính?

```yaml
services:
  api:
    image: sample/api:v1
    ports:
      - "127.0.0.1:9000:9000"

  worker:
    image: sample/api:v1
    command: ["run-worker"]
```

**Đáp án:** Hai service là `api` và `worker`. Các thuộc tính gồm `image`, `ports`, `command`. Hai service có thể cùng một image, nhưng vẫn là hai khai báo service khác nhau; đoạn này minh họa cú pháp và chưa khẳng định các image giả định có tồn tại.

**Bài 2.** Vì sao đoạn sau không khai báo hai service đúng cách?

```yaml
services:
  api:
    image: sample/api:v1
    worker:
      image: sample/worker:v1
```

**Đáp án:** `worker` nằm trong `services.api` và bị coi là thuộc tính không hợp lệ của `api`. Phải đưa `worker:` ra cùng cấp với `api:`.

**Bài 3.** Trong đoạn dưới, hai khóa `db` có cùng vai trò không?

```yaml
services:
  api:
    image: sample/api:v1
    depends_on:
      - db
  db:
    image: postgres:16-alpine
```

**Đáp án:** `db:` trực tiếp dưới `services:` là **khai báo service**. Phần tử `- db` dưới `depends_on` là **tham chiếu đến service đó**. Cùng tên nhưng khác vị trí và vai trò. Không nên dùng ví dụ này để chạy PostgreSQL thật nếu chưa cung cấp biến khởi tạo cần thiết cho image và cách ứng dụng sử dụng database.

**Bài 4.** Hãy chỉ ra vị trí khai báo named volume trong cấu hình:

```yaml
services:
  db:
    image: postgres:16-alpine
    volumes:
      - data:/var/lib/postgresql/data
volumes:
  data:
```

**Đáp án:** `services.db.volumes` là nơi **mount** volume vào container; `volumes.data` ở cấp cao nhất là nơi **khai báo** named volume. Tên `data` không phải tên service.

**Bài 5.** Sau khi đổi tên service từ `db` sang `postgres`, cần kiểm tra những tham chiếu nào?

**Đáp án:** Kiểm tra `depends_on`, các hostname kết nối nội bộ như `db:5432`, cấu hình ứng dụng như `ADMINER_DEFAULT_SERVER`, lệnh vận hành như `docker compose logs db` và những tham chiếu service khác. Đổi tên service có thể dẫn đến thay tên container và ảnh hưởng cách Compose nhận diện tài nguyên đã triển khai.

## 9. Tổng kết

- **Tên service** là khóa do bạn đặt **trực tiếp bên dưới `services:`**, ví dụ `web`, `api` và `db`.
- **Thuộc tính service** là các khóa Compose định nghĩa **bên trong từng service**, ví dụ `image`, `ports`, `environment`, `healthcheck`, `volumes`.
- **Cấp thụt dòng quyết định ý nghĩa**: cùng chữ `db` có thể là tên service hoặc tham chiếu phụ thuộc; cùng chữ `volumes` có thể là danh sách mount của service hoặc nơi khai báo volume cấp project.
- **Không đồng nhất** tên service với tên image, tên project, tên container hay giá trị biến môi trường.
- **`docker compose config --services`** là cách nhanh để thấy Compose đã nhận diện bao nhiêu service và tên chúng là gì; `docker compose config` giúp kiểm tra cấu trúc và giá trị cấu hình thực tế trước khi chạy.

Phân biệt đúng tên và thuộc tính giúp bạn bổ sung service, network, volume, biến môi trường, healthcheck hay phụ thuộc mà không làm hỏng cấu trúc `compose.yaml`. Đây cũng là bước đầu để đọc lỗi Compose theo đúng tầng cấu hình thay vì chỉ thử sửa từng dòng một cách ngẫu nhiên.
