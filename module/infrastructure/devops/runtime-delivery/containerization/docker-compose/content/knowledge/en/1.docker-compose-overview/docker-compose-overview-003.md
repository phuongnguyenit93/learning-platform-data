# Mối liên hệ giữa project, service, container, image, network và volume trong Docker Compose

Một ứng dụng có nhiều thành phần thường cần chạy nhiều tiến trình độc lập: ứng dụng web, API, cơ sở dữ liệu và các dịch vụ hỗ trợ. **Docker Compose** cho phép mô tả những thành phần này cùng quan hệ của chúng trong một tệp `compose.yaml`, sau đó dựng và quản lý cả stack bằng lệnh `docker compose`.

Để hiểu đúng Compose, cần phân biệt sáu đối tượng **project, service, container, image, network và volume**. Chúng thuộc những tầng khác nhau: project nhóm ứng dụng; service mô tả thành phần; image là mẫu phần mềm; container là lần chạy cụ thể; network đảm nhận kết nối; volume giữ dữ liệu bền vững.

## 1. Bức tranh tổng thể

| Khái niệm | Trả lời câu hỏi | Ví dụ |
| --- | --- | --- |
| **Project** | “Những tài nguyên nào thuộc cùng một ứng dụng Compose?” | `compose-lab` |
| **Service** | “Ứng dụng cần những thành phần gì và chạy như thế nào?” | `db`, `adminer` |
| **Image** | “Phần mềm được đóng gói theo mẫu nào?” | `postgres:16-alpine` |
| **Container** | “Tiến trình nào đang thực sự chạy?” | `compose-lab-db-1` |
| **Network** | “Các container nào có thể giao tiếp, với tên nào?” | `compose-lab_backend` |
| **Volume** | “Dữ liệu nào phải tồn tại sau khi container bị thay thế?” | `compose-lab_pgdata` |

Sơ đồ minh họa một project có hai service, mỗi service chạy một container:

```mermaid
flowchart TD
    P["Project: compose-lab"] --> S1["Service: adminer"]
    P --> S2["Service: db"]
    S1 --> C1["Container: compose-lab-adminer-1"]
    S2 --> C2["Container: compose-lab-db-1"]
    I1["Image: adminer:4"] --> C1
    I2["Image: postgres:16-alpine"] --> C2
    C1 --- N["Network: compose-lab_backend"]
    C2 --- N
    C2 --- V["Volume: compose-lab_pgdata"]
```

Khi chạy `docker compose up`, Compose đọc khai báo của **project**, chuẩn bị **image**, tạo **container** theo cấu hình từng **service**, gắn chúng vào **network** và mount **volume**. Docker Engine là thành phần trực tiếp tạo và vận hành các tài nguyên đó.

**Phân biệt quan trọng:** project và service là khái niệm khai báo, quản lý; image là mẫu tạo container; container, network và volume là các tài nguyên runtime. Không được xem chúng là sáu tên gọi của cùng một đối tượng.

## 2. Project: đơn vị nhóm và cô lập stack

**Compose project** là phạm vi quản lý chung cho một ứng dụng. Hai nhóm có thể dùng cùng một `compose.yaml`, cùng tên service `db`, nhưng chạy với hai tên project khác nhau để nhận hai bộ tài nguyên tách biệt.

Có thể đặt tên project ngay trong tệp:

```yaml
name: compose-lab
```

Hoặc chọn tên lúc chạy:

```bash
docker compose -p compose-lab up -d
```

Tùy chọn `-p` có độ ưu tiên cao hơn trường `name`. Compose cũng hỗ trợ `COMPOSE_PROJECT_NAME`; nếu không đặt tên tường minh, nó thường lấy tên từ thư mục project.

Với tên `compose-lab`, Compose thường sinh tên tài nguyên theo quy ước:

- Container đầu tiên của `db`: `compose-lab-db-1`.
- Network khai báo `backend`: `compose-lab_backend`.
- Named volume khai báo `pgdata`: `compose-lab_pgdata`.

Đây là ví dụ về tên mặc định, không phải hợp đồng cố định: tên có thể khác nếu cấu hình tài nguyên bằng `name`, `external` hoặc dùng cách triển khai đặc biệt. Ứng dụng nên kết nối qua **tên service** thay vì phụ thuộc vào tên container được tạo tự động.

Project hỗ trợ chạy hai stack song song, quản lý log và dọn tài nguyên theo nhóm. Tuy vậy, nó không cô lập những thứ ở bên ngoài như **cổng host**: hai project cùng xuất cổng `8080` trên cùng địa chỉ host vẫn xung đột.

## 3. Service khác image và container như thế nào?

### 3.1. Service là một bản khai báo

Trong Compose:

```yaml
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_DB: demo
    volumes:
      - pgdata:/var/lib/postgresql/data
    networks:
      - backend
```

`db` là **tên service**. Nó mô tả image được dùng, biến môi trường cung cấp cho chương trình, dữ liệu được mount ở đâu và container phải tham gia network nào. Service chưa phải tiến trình chạy.

Một service có thể tạo một hoặc nhiều **container**. Mặc định ví dụ đơn giản chạy một container, nhưng các service phù hợp có thể chạy nhiều replica. Do đó không thể khẳng định “một service luôn bằng một container”. Với dịch vụ stateful như PostgreSQL, nhân replica bằng scale không tự tạo replication hay bảo đảm nhất quán dữ liệu.

### 3.2. Image là mẫu; container là thực thể

**Image** là bản đóng gói có các lớp hệ thống tệp và metadata cần thiết để khởi tạo tiến trình. Image có thể được lấy qua khóa `image` hoặc build từ Dockerfile bằng khóa `build`:

```yaml
services:
  api:
    build: ./api
    # Cần Dockerfile và mã nguồn tại ./api
```

**Container** được tạo từ một image rồi thực thi chương trình với cấu hình riêng: môi trường, tiến trình, network, mount và trạng thái chạy/dừng. Hai container có thể dùng cùng image nhưng khác biến môi trường, network hoặc volume.

Khi container bị xóa và tạo lại, phần ghi tạm vào lớp filesystem của container cũ không còn. Chạy image mới cũng không tự chuyển dữ liệu từ container cũ. Vì vậy dữ liệu quan trọng cần được đưa ra ngoài vòng đời container, chẳng hạn bằng named volume.

Mối quan hệ có thể tóm tắt như sau:

```text
service db --tham chiếu--> image postgres:16-alpine
          --Compose tạo--> container db (đang chạy)
                             |-- tham gia network
                             |-- mount volume
```

Trong Compose, đổi cấu hình của service có thể khiến Compose tạo lại container; tên service vẫn có thể giữ nguyên.

## 4. Network: kết nối bằng tên service

Nếu không khai báo network riêng, Compose thường tạo một **default network** cho project và gắn các service vào đó. Khi khai báo network riêng, ta chủ động quyết định những service nào có thể giao tiếp trong cùng một mạng Docker.

```yaml
services:
  db:
    image: postgres:16-alpine
    networks:
      - backend

  adminer:
    image: adminer:4
    networks:
      - backend

networks:
  backend:
```

Hai container tham gia `backend` có thể phân giải tên service qua DNS do Docker cung cấp. Từ container `adminer`, ứng dụng kết nối PostgreSQL qua **`db:5432`**:

- `db` là **tên service** trên network chung.
- `5432` là **cổng PostgreSQL bên trong container**.

**Không dùng `localhost` trong container Adminer để gọi database**, vì `localhost` ở đây trỏ đến chính container Adminer. IP container có thể thay đổi khi tái tạo; hostname theo service giúp cấu hình ổn định hơn.

### Kết nối giữa container và từ máy host là hai đường khác nhau

Ví dụ, khi service Adminer khai báo:

```yaml
ports:
  - "127.0.0.1:8080:8080"
```

trình duyệt trên máy chạy Docker truy cập Adminer tại `http://localhost:8080`. Trong khi đó, Adminer vẫn truy cập PostgreSQL qua `db:5432` trên network nội bộ.

**Service-to-service trên cùng network không cần `ports`.** Ta có thể không công bố cổng PostgreSQL ra host mà Adminer vẫn kết nối được. `ports` chủ yếu quyết định việc xuất cổng container ra host.

Một container có thể nối vào nhiều network. Hai service không chia sẻ network thích hợp sẽ không tự phân giải và giao tiếp với nhau qua tên service trên mạng riêng kia. Network giúp phân chia đường kết nối nhưng không thay thế xác thực và phân quyền của dịch vụ.

## 5. Volume: dữ liệu vẫn còn khi container bị thay

Với database, dữ liệu thường phải sống lâu hơn một lần chạy container. **Named volume** là vùng lưu trữ do Docker quản lý, được mount vào một đường dẫn của container:

```yaml
services:
  db:
    image: postgres:16-alpine
    volumes:
      - pgdata:/var/lib/postgresql/data

volumes:
  pgdata:
```

Ở đây, `pgdata` là **tên logic** trong `compose.yaml`; đường dẫn `/var/lib/postgresql/data` là vị trí PostgreSQL 16 lưu dữ liệu **bên trong container**. Với tên project `compose-lab`, volume thực tế thường là `compose-lab_pgdata`.

| Thao tác | Container | Named volume | Dữ liệu |
| --- | --- | --- | --- |
| `docker compose stop` | Dừng, vẫn tồn tại | Giữ lại | Còn |
| `docker compose up -d` | Khởi động hoặc tái tạo khi cần | Được dùng lại | Còn nếu volume không bị xóa |
| `docker compose down` | Xóa container và network Compose | **Mặc định giữ lại** | Có thể dùng lại khi dựng stack |
| `docker compose down -v` | Xóa container và network | Xóa cả named volume do project quản lý, ngoại trừ external volume | **Có nguy cơ mất dữ liệu vĩnh viễn** |

**Named volume và bind mount không giống nhau.** Named volume được Docker quản lý vị trí lưu, thích hợp cho dữ liệu dịch vụ. Bind mount gắn trực tiếp đường dẫn host, ví dụ `./src:/app/src`, tiện cho chỉnh sửa mã nguồn khi phát triển.

Một lỗi dễ gặp với image PostgreSQL: các biến `POSTGRES_USER` và `POSTGRES_DB` được áp dụng khi **khởi tạo thư mục dữ liệu trống**. Đổi chúng rồi khởi động lại container sẽ không tự chuyển đổi một database đã tồn tại trong volume.

## 6. Ví dụ hoàn chỉnh: PostgreSQL + Adminer

Bài thực hành tạo một **project**, hai **service**, hai **image**, hai **container** (mỗi service một replica), một **network** và một **named volume**. Adminer cung cấp giao diện web để truy vấn database PostgreSQL.

Điều kiện: đã cài Docker Engine/Docker Desktop, Docker daemon đang chạy và lệnh `docker compose version` hoạt động. Tạo một thư mục trống chứa các tệp sau.

**`compose.yaml`**

```yaml
name: compose-lab

services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: demo
      POSTGRES_DB: demo
      POSTGRES_PASSWORD: ${DB_PASSWORD:?Thieu DB_PASSWORD trong .env}
    volumes:
      - pgdata:/var/lib/postgresql/data
    networks:
      - backend
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U $$POSTGRES_USER -d $$POSTGRES_DB"]
      interval: 5s
      timeout: 3s
      retries: 12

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

networks:
  backend:

volumes:
  pgdata:
```

**`.env`** (chỉ dùng cho ví dụ trên máy cá nhân)

```dotenv
DB_PASSWORD=local-demo-change-me
```

Giải mã các mối liên hệ:

1. `name: compose-lab` đặt phạm vi project.
2. `services.db` khai báo container PostgreSQL được tạo từ image `postgres:16-alpine`; dữ liệu nằm trên `pgdata`.
3. `services.adminer` khai báo container Adminer được tạo từ image `adminer:4` và nhận yêu cầu từ trình duyệt qua cổng `8080` của host.
4. Cả hai service cùng thuộc `backend`, nên Adminer có thể dùng hostname `db` để kết nối PostgreSQL.
5. `healthcheck` dùng `pg_isready` để kiểm tra PostgreSQL nhận kết nối; `depends_on.condition: service_healthy` khiến Adminer chờ trạng thái healthy trước khi khởi chạy. Điều kiện này không xác nhận schema nghiệp vụ đã sẵn sàng và không xử lý mọi lần mất kết nối sau đó.
6. Cú pháp `${DB_PASSWORD:?...}` yêu cầu Compose lấy biến từ môi trường hoặc `.env`. Trong healthcheck, `$$` ngăn Compose nội suy quá sớm: shell bên trong container mới mở rộng `$POSTGRES_USER` và `$POSTGRES_DB`.

Tệp `.env` chỉ tiện cho thực hành, **không phải cơ chế bảo vệ secrets**. Không commit mật khẩu thật; hệ thống thực tế nên dùng phương án quản lý secrets phù hợp. `docker compose config` có thể hiển thị giá trị môi trường sau nội suy. Các thẻ image dùng trong bài là thẻ theo nhánh phiên bản, chưa cố định digest; khi yêu cầu tái tạo chính xác môi trường kiểm thử cần khóa phiên bản/digest phù hợp.

### Bước 1: Dựng stack và kiểm tra container

Chạy trong thư mục chứa `compose.yaml`:

```bash
docker compose config
docker compose up -d
docker compose ps
```

- `config` phân tích và hiển thị cấu hình đã nội suy.
- `up -d` lấy image nếu cần, tạo network và volume, rồi chạy các container ở chế độ nền.
- `ps` hiển thị trạng thái container thuộc project và ánh xạ cổng host.

Một service có thể được tạo lại trong quá trình cập nhật; hãy dùng `docker compose ps` để biết trạng thái thực thay vì đoán tên container.

### Bước 2: Quan sát kết nối qua network

Mở `http://localhost:8080` trong trình duyệt trên máy chạy Docker. Đăng nhập Adminer:

| Trường | Giá trị |
| --- | --- |
| System | PostgreSQL |
| Server | `db` |
| Username | `demo` |
| Password | `local-demo-change-me` (giá trị trong `.env`) |
| Database | `demo` |

Nếu đăng nhập thành công, ta đã xác minh hai kết nối: **trình duyệt → host:8080 → Adminer** và **Adminer → network `backend` → db:5432**.

Có thể kiểm tra thêm bằng CLI:

```bash
docker compose logs --tail=40 db
docker compose exec db psql -U demo -d demo -c "SELECT current_database();"
```

`docker compose exec db` tìm container đang chạy của **service `db`**, không yêu cầu nhập tên container tự động do Compose đặt.

### Bước 3: Thử sự bền vững của dữ liệu

Trong giao diện SQL của Adminer, thực thi:

```sql
CREATE TABLE IF NOT EXISTS compose_probe (
    id integer PRIMARY KEY,
    note text NOT NULL
);

INSERT INTO compose_probe (id, note)
VALUES (1, 'volume survives container removal')
ON CONFLICT (id) DO NOTHING;

SELECT * FROM compose_probe;
```

Tiếp theo, trong terminal:

```bash
docker compose down
docker compose up -d
```

Đăng nhập lại Adminer, chạy:

```sql
SELECT * FROM compose_probe;
```

Bản ghi vẫn còn vì PostgreSQL đã lưu nó trên **named volume** được gắn lại, dù container bị gỡ và tạo mới. Đây là khác biệt giữa **vòng đời container** và **vòng đời dữ liệu**.

Khi kết thúc, dùng `docker compose down` để dọn container và network nhưng giữ dữ liệu thực hành. **Chỉ dùng `docker compose down -v` nếu chủ đích xóa volume và dữ liệu trong đó.**

## 7. Khi thay đổi cấu hình, đối tượng nào chịu tác động?

| Thao tác | Đối tượng liên quan | Kết quả cần lường trước |
| --- | --- | --- |
| Thay `image` hoặc `build` | Image → container | Container có thể được tạo lại từ image mới; dữ liệu trong volume tách biệt |
| Đổi `environment` | Service → container | Container cần nhận cấu hình mới; dữ liệu ứng dụng đã tồn tại không tự chuyển đổi |
| Đổi `networks` | Service → network → container | Thay đổi những đường kết nối và tên service có thể phân giải |
| Bỏ `ports` ở service `db` | Kết nối từ host | Không ngăn service khác trên cùng network dùng `db:5432` |
| Đổi tên project | Project → network, volume, container | Tài nguyên được tạo với phạm vi tên mới; named volume cũ có thể không được dùng lại tự động |
| Xóa container, giữ volume | Container và volume | Container có thể tạo lại mà dữ liệu trên volume vẫn còn |
| Scale một service | Service → nhiều container | Không tự giải quyết phân tải, cổng host cố định hay nhất quán dữ liệu cho service stateful |

**Phụ thuộc khởi động và khả năng sẵn sàng là hai chuyện khác nhau.** `depends_on` giúp điều phối thứ tự; healthcheck phản ánh một phép kiểm tra tại thời điểm nhất định. Ứng dụng vẫn cần cơ chế retry kết nối khi database bị restart hoặc mạng tạm gián đoạn.

## 8. Các nhầm lẫn và cách chẩn đoán

| Triệu chứng | Cách hiểu đúng | Hướng kiểm tra |
| --- | --- | --- |
| Adminer báo không kết nối được `localhost:5432` | `localhost` trong Adminer là chính container Adminer | Dùng `db`, kiểm tra network chung |
| Trình duyệt không vào được `localhost:8080` | Cổng host hoặc container Adminer có vấn đề | `docker compose ps` và `docker compose logs adminer` |
| `db` đã chạy nhưng ứng dụng vẫn lỗi SQL | Container chạy không có nghĩa schema nghiệp vụ sẵn sàng | Log DB, healthcheck, migration, retry của ứng dụng |
| Dữ liệu biến mất sau khi tạo lại container | Chưa mount đúng volume hoặc ghi dữ liệu ngoài mount | Đối chiếu đường dẫn dữ liệu của image và khai báo `volumes` |
| Đổi project xong thấy DB rỗng | Có thể đang dùng volume mang prefix project mới | So tên project và các Docker volume hiện có |
| Hai project không chạy đồng thời | Có thể cùng bind một cổng host | Kiểm tra `ports` và thay một cổng host nếu cần |
| Chạy `down` mà volume vẫn còn | `down` mặc định bảo toàn named volume | Dùng `docker volume ls` để quan sát; tránh xóa khi chưa chắc |

Các lệnh chẩn đoán cơ bản:

```bash
docker compose config
docker compose ps
docker compose logs --tail=50 db
docker compose logs --tail=50 adminer
docker network ls
docker volume ls
```

Hãy lần lượt đối chiếu **khai báo service → trạng thái container → log tiến trình → network → volume** để tìm xem mối quan hệ nào đang bị cấu hình sai.

## 9. Câu hỏi tự kiểm tra

**1. Một project có hai service, mỗi service chạy một container. Có nhất thiết phải có hai image khác nhau không?**  
Không. Nhiều service có thể dùng chung một image nhưng khác lệnh chạy, biến môi trường hoặc mount. Trong ví dụ Adminer–PostgreSQL, hai service tham chiếu hai image khác nhau.

**2. Tại sao Adminer kết nối `db:5432`, còn trình duyệt truy cập `localhost:8080`?**  
Kết nối đầu dùng tên service và cổng nội bộ trong network Docker; kết nối sau dùng ánh xạ cổng của container Adminer ra host.

**3. Xóa container PostgreSQL rồi dựng lại có làm mất database không?**  
Không nếu dữ liệu được ghi đúng vào volume được giữ lại. Nếu dữ liệu chỉ ở lớp ghi tạm của container, hoặc volume bị xóa, dữ liệu có thể mất.

**4. Đổi tên project có chắc dùng lại named volume `pgdata` cũ không?**  
Không. Named volume do Compose quản lý thường có prefix tên project; project mới có thể tạo volume mới. Chỉ chia sẻ volume cũ khi chủ động cấu hình tên/`external` và hiểu tác động.

**5. `depends_on` có bảo đảm PostgreSQL luôn sẵn sàng cho mọi truy vấn sau khi Adminer khởi động không?**  
Không. `service_healthy` kiểm tra điều kiện sẵn sàng ban đầu theo healthcheck, không bảo đảm schema hoặc khả năng kết nối liên tục. Ứng dụng thực tế cần retry và xử lý lỗi.

### Ghi nhớ

- **Project** nhóm stack Compose thành đơn vị quản lý.
- **Service** khai báo cách chạy; **image** là mẫu tạo **container**.
- **Network** giúp các container tìm và gọi nhau qua tên service.
- **Volume** bảo toàn dữ liệu qua các lần xóa và tạo lại container.
- Chính những quan hệ này giúp Compose dựng stack phát triển hoặc kiểm thử tích hợp nhất quán và có thể tái tạo.
