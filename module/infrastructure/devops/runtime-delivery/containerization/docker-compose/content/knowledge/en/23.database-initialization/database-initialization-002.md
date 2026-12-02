# Truyền thông tin kết nối cho ứng dụng qua tên service và cổng nội bộ

Trong chương **Cơ sở dữ liệu và khởi tạo**, một trong những yêu cầu quan trọng nhất khi dựng stack nhiều container bằng Docker Compose là **để ứng dụng kết nối tới cơ sở dữ liệu bằng đúng địa chỉ trong mạng Compose**, thay vì dùng địa chỉ chỉ có ý nghĩa trên máy host. Khi cùng tham gia một Docker network, các container có thể sử dụng **tên service** như `db` để phân giải IP của container database. Ứng dụng kết nối tới **cổng bên trong container database**, ví dụ PostgreSQL `5432`, chứ không cần một cổng PostgreSQL được publish lên host.

Một cấu hình kết nối điển hình của service ứng dụng:

~~~yaml
environment:
  DB_HOST: "db"
  DB_PORT: "5432"
  DB_NAME: "appdb"
  DB_USER: "app"
  DB_PASSWORD_FILE: "/run/secrets/db_password"
~~~

Ở đây, `db` là **tên service PostgreSQL**, `5432` là **cổng PostgreSQL đang lắng nghe trong container**, và `DB_PASSWORD_FILE` là đường dẫn đến file mật khẩu **bên trong container ứng dụng**. Những giá trị này phải được kết hợp với `networks` và `secrets` để ứng dụng thật sự có quyền truy cập.

Bài này đi từ nguyên lý DNS của Docker Compose tới một lab có thể tái tạo gồm **PostgreSQL, dữ liệu khởi tạo, named volume, healthcheck và một service client sử dụng `psql` để kết nối và ghi dữ liệu thật**. Chúng ta cũng sẽ quan sát các lỗi thường gặp với `localhost`, cổng host, tên service, mật khẩu và vòng đời dữ liệu; từ đó hình thành cách truyền thông tin kết nối phù hợp cho API, worker và kiểm thử tích hợp.

## 1. Mô hình kết nối: ứng dụng gọi database qua mạng nào?

Xét một project Compose chứa hai service:

- `db`: container PostgreSQL nhận kết nối TCP trên cổng **5432**.
- `client`: service đóng vai ứng dụng dạng tác vụ/worker, cần đọc và ghi PostgreSQL.
- `backend`: user-defined Docker network mà cả hai service cùng tham gia.

~~~mermaid
flowchart LR
    subgraph Host["Máy host"]
        CLI["Docker Compose CLI"]
        Local["Ứng dụng host<br/>không tự có DNS tên db"]
    end
    subgraph Net["Docker network backend"]
        C["client<br/>DB_HOST=db<br/>DB_PORT=5432"]
        DNS["Docker DNS<br/>db → IP container"]
        DB["db<br/>PostgreSQL :5432"]
    end
    Volume[("Named volume db_data<br/>Dữ liệu bền vững")]
    CLI -->|"up / run"| C
    CLI -->|"up"| DB
    C -->|"Tra cứu db"| DNS
    DNS -.->|"Phân giải IP hiện tại"| C
    C -->|"TCP db:5432"| DB
    DB --> Volume
    Local -.->|"Không trực tiếp dùng db:5432<br/>nếu ở ngoài Docker network"| DB
~~~

**Cốt lõi:** hostname `db` là một tên được Docker cung cấp trong phạm vi network tương ứng; nó **không phải tên DNS công cộng** và cũng không phải `localhost` của máy phát triển. Container có thể được tạo lại và nhận IP mới, trong khi các service cùng mạng vẫn sử dụng hostname logic `db`.

### Địa chỉ đúng phụ thuộc nơi chạy client

| Client chạy ở đâu? | Hostname nên dùng | Cổng cần dùng | Điều kiện |
| --- | --- | --- | --- |
| Service `client` trong Compose, cùng network với `db` | `db` | `5432` | PostgreSQL lắng nghe TCP và service cùng network. |
| API/worker khác cùng network `backend` | `db` | `5432` | Có cấu hình hostname và credential đúng. |
| Tiến trình chạy **bên trong container `db`** | `localhost` hoặc Unix socket thích hợp | `5432` | Vì đây là chính container PostgreSQL. |
| Ứng dụng chạy trực tiếp trên **host** | `127.0.0.1` hoặc địa chỉ host phù hợp | Ví dụ `5433` nếu đã publish `127.0.0.1:5433:5432` | Host port phải được publish, không mặc định tồn tại. |
| Container `client` muốn gọi PostgreSQL nhưng đặt `localhost` | **Sai trong mô hình hai container** | `5432` | `localhost` trỏ về **container client**, không trỏ tới `db`. |
| Service ở network khác và không có network chung | Không thể mặc định dùng `db` | — | Cần thiết kế network/ủy quyền truy cập phù hợp. |

Một dòng `ports: ["5433:5432"]` **không bắt buộc** để container `client` kết nối tới `db:5432`. Publish port chỉ cần khi client nằm **ngoài** Docker network và phải truy cập qua host.

## 2. Docker DNS phân giải **tên service**, không cần IP cố định

Với một user-defined network của Docker Compose, service `db` được đăng ký trong cơ chế phân giải tên của Docker cho các container được kết nối vào network đó. Ứng dụng có thể mở kết nối tới hostname `db`; Docker DNS trả về địa chỉ phù hợp với trạng thái network hiện tại.

Ví dụ tối giản:

~~~yaml
services:
  db:
    image: postgres:16-alpine
    networks:
      - backend

  app:
    image: example/app:1.0
    environment:
      DB_HOST: db
      DB_PORT: "5432"
    networks:
      - backend

networks:
  backend: {}
~~~

Đây chỉ là **minh họa DNS/network**, không phải một stack PostgreSQL đầy đủ: database thực tế còn cần credential, dữ liệu và chính sách khởi động. Điều quan trọng là hai service khai báo **cùng network `backend`**.

**Không nên hard-code IP container.** Một IP như `172.20.0.3` phụ thuộc network allocator, project, thời điểm tạo container và nhiều yếu tố runtime. Sau `docker compose up --force-recreate` hoặc thay cấu hình network, địa chỉ có thể đổi. Tên service là hợp đồng kết nối ổn định hơn trong phạm vi Compose project.

### Tên service, container name và hostname khác nhau

- **Tên service** (`db`) là tên khai báo trong `services`; đó là lựa chọn mặc định tốt để các service cùng mạng tìm nhau.
- **Container name** có thể mang tiền tố project và hậu tố số, ví dụ một tên được Compose sinh. Không nên buộc ứng dụng phụ thuộc vào chuỗi tên container cụ thể.
- **`container_name`** là tùy chọn đặt tên cố định, nhưng không cần cho kết nối bằng service name và có thể gây va chạm hoặc hạn chế scaling.
- **`hostname`** thay hostname mà container tự nhìn thấy, không phải cách cần thiết để client khác tìm database.
- **Network alias** có thể hữu ích trong trường hợp đặc biệt, nhưng alias thuộc phạm vi network, có thể xung đột và phải được quản lý cẩn thận. Với một database service bình thường, `DB_HOST=db` rõ ràng hơn.

Nếu project có nhiều network, hãy kiểm tra service ứng dụng và database có **ít nhất một network chung**. Một hostname hợp lệ trong network này không mặc nhiên được phân giải bởi container chỉ tham gia network khác.

## 3. Phân biệt cổng nội bộ với cổng publish ra host

PostgreSQL thường lắng nghe cổng TCP **5432** trong container. Nếu không khai báo `ports`, các container cùng network vẫn có thể kết nối tới cổng này.

~~~yaml
services:
  db:
    image: postgres:16-alpine
    # Không có ports:
    networks:
      - backend
~~~

Khi cần cho một công cụ PostgreSQL cài trên **host** kết nối vào DB lab, có thể bổ sung **tùy chọn**:

~~~yaml
services:
  db:
    ports:
      - "127.0.0.1:5433:5432"
~~~

Cách đọc:

| Thành phần | Ý nghĩa |
| --- | --- |
| `127.0.0.1` | Địa chỉ bind **trên host**; dự kiến chỉ dùng từ máy host trong điều kiện Docker hoạt động thông thường. |
| `5433` | **Cổng host** mà công cụ chạy trên host sẽ truy cập. |
| `5432` | **Cổng PostgreSQL bên trong container** mà Docker chuyển tiếp tới. |

Sau khi publish như ví dụ, hai cách kết nối tồn tại song song:

~~~text
Client container:   db:5432
Client trên host:   127.0.0.1:5433
~~~

**Không đổi `DB_PORT` của ứng dụng trong container thành `5433`** chỉ vì host đã publish `5433`. Từ client container, endpoint logic vẫn là `db:5432`. Địa chỉ `0.0.0.0` trong cấu hình listen/bind cũng không phải hostname để client gõ; nó là wildcard bind phù hợp tại phía máy chủ.

Vì bài lab dùng client nằm trong Compose network, chúng ta **không publish PostgreSQL port**. Điều này giảm bề mặt truy cập từ host/LAN, dù vẫn phải áp dụng xác thực và phân quyền database. Nếu cần publish trên hệ thống thật, đánh giá firewall, TLS, route, địa chỉ bind và chính sách an toàn; không dùng database không được bảo vệ trên mạng công cộng.

## 4. Một bộ thông tin kết nối gồm những gì?

Đối với PostgreSQL, ứng dụng thường cần:

| Trường | Ví dụ | Tác dụng |
| --- | --- | --- |
| `DB_HOST` | `db` | Tên service để phân giải IP database trong network. |
| `DB_PORT` | `5432` | Cổng TCP của database trong container. |
| `DB_NAME` | `appdb` | Database logic ứng dụng truy cập. |
| `DB_USER` | `app` | Vai trò/user PostgreSQL mà ứng dụng đăng nhập. |
| Mật khẩu | Đọc từ `/run/secrets/db_password` | Xác thực với PostgreSQL, không cần viết trực tiếp vào YAML. |
| `DB_PASSWORD_FILE` | `/run/secrets/db_password` | Đường dẫn file secret mà **code ứng dụng** phải chủ động đọc. |
| SSL/TLS mode | Tùy chính sách | Xác định có yêu cầu bảo mật kết nối bằng TLS hay không. |
| Connect timeout | Ví dụ 5 giây | Tránh treo vô hạn khi DNS/database không sẵn sàng. |

Trong Compose:

~~~yaml
services:
  client:
    environment:
      DB_HOST: "db"
      DB_PORT: "5432"
      DB_NAME: "appdb"
      DB_USER: "app"
      DB_PASSWORD_FILE: "/run/secrets/db_password"
    secrets:
      - db_password

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

Có hai khái niệm tách biệt:

1. `environment` truyền **các giá trị không nhạy cảm hoặc đường dẫn** cho tiến trình. Một biến `DB_PASSWORD_FILE` không tự làm ứng dụng đọc password.
2. `secrets` cấp một file secret tại `/run/secrets/db_password` bên trong container client. Ứng dụng phải đọc file đó và đưa giá trị tới driver database theo giao diện driver hỗ trợ.

Không nên nhét mật khẩu thật vào `DATABASE_URL=postgresql://user:password@db:5432/appdb` trong Compose YAML hoặc command line nếu không có yêu cầu/biện pháp bảo vệ thích hợp. Connection URI phải encode ký tự đặc biệt của password và rất dễ bị lộ khi in config, inspect hoặc log. Trong bài lab này, ta tách host/port/user/database và mật khẩu thành file secret để thấy rõ trách nhiệm từng phần.

### PostgreSQL image và ứng dụng dùng mật khẩu khác mục đích

Khi khởi tạo official PostgreSQL image:

~~~yaml
environment:
  POSTGRES_USER: app
  POSTGRES_DB: appdb
  POSTGRES_PASSWORD_FILE: /run/secrets/db_password
~~~

`POSTGRES_PASSWORD_FILE` là **quy ước được entrypoint của image PostgreSQL hỗ trợ**. Nó được dùng trong quá trình khởi tạo/thiết lập instance theo cách image quy định.

Nhưng `DB_PASSWORD_FILE` của client là **quy ước do chính ứng dụng client của chúng ta định nghĩa**. Driver PostgreSQL không tự động đọc một biến tên `DB_PASSWORD_FILE` nếu mã ứng dụng không thực hiện. Điều này rất quan trọng khi chuyển sang framework khác: tên biến và cách nạp credential phải khớp với ứng dụng/driver thực tế.

## 5. Kết nối đúng khác với database “đã healthy”

Khi chạy `docker compose up`, database phải đi qua các giai đoạn: container start, tiến trình PostgreSQL start, data directory được khởi tạo khi cần, các init scripts được thực thi ở lần khởi tạo mới, sau đó dịch vụ đáp ứng kết nối. Ứng dụng chạy ngay khi container DB vừa được tạo có thể gặp `Connection refused` hoặc lỗi tạm thời.

Compose cho phép:

~~~yaml
depends_on:
  db:
    condition: service_healthy
~~~

và service DB có healthcheck:

~~~yaml
healthcheck:
  test: ["CMD-SHELL", 'pg_isready -h 127.0.0.1 -p 5432 -U "$$POSTGRES_USER" -d "$$POSTGRES_DB"']
  interval: 5s
  timeout: 3s
  retries: 12
  start_period: 10s
~~~

Điều kiện `service_healthy` giúp Compose **chờ healthcheck của database báo healthy** trước khi khởi động service phụ thuộc trong quá trình startup được điều phối. Nó hữu ích để giảm lỗi race condition nhưng **không thay thế khả năng retry/reconnect ở lớp ứng dụng** khi DB tạm ngắt về sau.

**`pg_isready` không xác thực một giao dịch SQL với user/password ứng dụng.** Nó chủ yếu cho biết server có đáp ứng trạng thái kết nối hay không, và có thể báo “accepting connections” mà không chứng minh mật khẩu client đúng. Để kiểm tra toàn diện, cần **một client thật dùng đúng host, port, database, user và password**, rồi thực hiện SQL có kết quả quan sát được.

### Startup dependency không phải runtime dependency

| Tình huống | `depends_on: service_healthy` có giúp gì? | Ứng dụng còn phải làm gì? |
| --- | --- | --- |
| DB chưa start khi lần đầu chạy Compose | Đợi DB healthy trước khi start client theo điều kiện. | Có thể retry có giới hạn nếu startup race còn xảy ra. |
| DB mất mạng sau khi app đã chạy | Không tự tái khởi động/khôi phục kết nối cho app. | Timeout, reconnect, retry với backoff, error handling. |
| Password của client sai | `pg_isready` vẫn có thể healthy. | Kiểm tra authentication thực; fail fast và báo lỗi an toàn. |
| Database đúng nhưng schema còn thiếu | Healthcheck mức DB không chứng minh table tồn tại. | Migration/validation schema trước khi xử lý nghiệp vụ. |
| DB bị restart và IP container đổi | Service DNS có thể trỏ tới IP mới. | Tạo kết nối mới, tránh cache IP/connection chết vô thời hạn. |

## 6. Lab: PostgreSQL + service client thực hiện truy vấn SQL qua `db:5432`

Lab dùng **hai service chính**:

- **`db`** chạy PostgreSQL 16, khởi tạo một bảng qua script SQL **chỉ khi data directory mới/rỗng**, giữ dữ liệu trong named volume và nhận password từ secret file.
- **`client`** đóng vai ứng dụng dạng batch/worker. Nó nhận `DB_HOST=db`, `DB_PORT=5432`, `DB_NAME=appdb`, `DB_USER=app` cùng đường dẫn file password. Service sử dụng **`psql` qua TCP** để thực hiện `SELECT` và `INSERT` thật, sau đó thoát.
- **`backend`** là network chung; không cần publish cổng DB ra host.

Để tập trung vào mạng và thông tin kết nối, service client sử dụng image `postgres:16-alpine` **chỉ để có sẵn công cụ `psql`**. Một ứng dụng production thực tế nên dùng runtime/ngôn ngữ và thư viện database thích hợp, không cần đóng gói toàn bộ image PostgreSQL vào API chỉ để có client.

### 6.1. Cấu trúc project

Tạo thư mục:

~~~text
compose-db-connection-lab/
├── compose.yaml
├── app/
│   └── run.sh
├── db/
│   └── init/
│       └── 001_schema.sql
└── secrets/
    └── db_password.txt
~~~

Tạo cả ba thư mục `app`, `db/init` và `secrets` trước khi chạy Compose. Dùng file mã hóa UTF-8; riêng script shell nên dùng line ending **LF** để tránh lỗi trên Linux container. File `db_password.txt` do người vận hành tạo, chứa **một mật khẩu lab mạnh ở một dòng**, không phải password thật của production. Thêm `secrets/` vào `.gitignore` của repository để không vô tình commit.

### 6.2. SQL khởi tạo bảng

Nội dung `db/init/001_schema.sql`:

~~~sql
CREATE TABLE IF NOT EXISTS public.demo_messages (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source text NOT NULL,
    content text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);

INSERT INTO public.demo_messages (source, content)
VALUES ('bootstrap', 'created by initial database setup');
~~~

Official PostgreSQL image có thể thực thi các file `.sql` và một số loại script phù hợp trong `/docker-entrypoint-initdb.d` **khi khởi tạo data directory mới**. Vì vậy bản ghi `source='bootstrap'` trong lab minh họa **seed lần đầu**. Khi named volume đã có PostgreSQL cluster, chỉ `stop`/`start` hoặc tạo lại container **không chạy lại init SQL theo mặc định**.

Dòng `CREATE TABLE IF NOT EXISTS` làm thao tác tạo bảng dễ hiểu, nhưng nó **không biến cả init script thành cơ chế migration**. Các câu lệnh khác trong file vẫn có thể không idempotent nếu được chạy lại thủ công.

### 6.3. Script của client/ứng dụng

Nội dung `app/run.sh`:

~~~sh
#!/bin/sh
set -eu

: "${DB_HOST:?DB_HOST is required}"
: "${DB_PORT:?DB_PORT is required}"
: "${DB_NAME:?DB_NAME is required}"
: "${DB_USER:?DB_USER is required}"
: "${DB_PASSWORD_FILE:?DB_PASSWORD_FILE is required}"

case "$DB_PORT" in
  ""|*[!0-9]*)
    echo "DB_PORT must be a numeric TCP port" >&2
    exit 64
    ;;
esac

if [ "$DB_PORT" -lt 1 ] || [ "$DB_PORT" -gt 65535 ]; then
  echo "DB_PORT is outside range 1..65535" >&2
  exit 64
fi

if [ ! -r "$DB_PASSWORD_FILE" ] || [ ! -s "$DB_PASSWORD_FILE" ]; then
  echo "Database password file is missing, empty or unreadable" >&2
  exit 64
fi

# Chỉ phục vụ lab: psql đọc PGPASSWORD từ environment
# trong phạm vi tiến trình ngắn. Không in giá trị lên stdout/log.
PGPASSWORD=$(cat "$DB_PASSWORD_FILE")
export PGPASSWORD
PGCONNECT_TIMEOUT=5
export PGCONNECT_TIMEOUT
trap 'unset PGPASSWORD' EXIT

echo "Connecting to database host=$DB_HOST port=$DB_PORT name=$DB_NAME user=$DB_USER"

psql -X -v ON_ERROR_STOP=1 \
  -h "$DB_HOST" \
  -p "$DB_PORT" \
  -U "$DB_USER" \
  -d "$DB_NAME" \
  -c 'SELECT current_database(), current_user, inet_server_addr(), inet_server_port();'

psql -X -v ON_ERROR_STOP=1 \
  -h "$DB_HOST" \
  -p "$DB_PORT" \
  -U "$DB_USER" \
  -d "$DB_NAME" \
  -c "INSERT INTO public.demo_messages (source, content)
      VALUES ('client', 'connected from Compose service')
      RETURNING id, source, content;"

psql -X -v ON_ERROR_STOP=1 \
  -h "$DB_HOST" \
  -p "$DB_PORT" \
  -U "$DB_USER" \
  -d "$DB_NAME" \
  -c 'SELECT id, source, content FROM public.demo_messages ORDER BY id;'

echo "Client completed SQL operations successfully"
~~~

Chương trình có một số đặc điểm cố ý:

1. `set -eu` khiến script dừng khi lệnh quan trọng trả mã lỗi khác 0 hoặc biến bắt buộc chưa được đặt.
2. `: "${DB_HOST:?...}"` kiểm tra biến bắt buộc **ngay ở đầu**. Script không ngầm dùng `localhost` khi thiếu `DB_HOST`.
3. `DB_PASSWORD_FILE` được kiểm tra về quyền đọc và kích thước; file chỉ chứa khoảng trắng vẫn cần kiểm tra ngữ nghĩa/password thực ở tầng database.
4. `psql -h "$DB_HOST" -p "$DB_PORT"` buộc truy cập **TCP tới service khác**, thay vì kết nối Unix socket bên trong database container.
5. `psql -v ON_ERROR_STOP=1` đảm bảo SQL error làm lệnh thất bại; pipeline/Compose có thể quan sát exit code.
6. `-X` yêu cầu psql không đọc cấu hình startup `.psqlrc` có thể làm kết quả lab khác nhau.
7. `current_database()`, `current_user` và `inet_server_port()` giúp chứng minh endpoint SQL **thực tế** đang phục vụ.
8. Kết quả `INSERT ... RETURNING` chứng minh ứng dụng **có quyền ghi** vào schema, không chỉ mở được socket.

**Lưu ý bảo mật của lab:** `PGPASSWORD` là biến môi trường tạm được `psql` hỗ trợ nhưng có thể bị quan sát qua cơ chế kiểm tra process/môi trường trên một số hệ thống; nó không phải phương án bảo vệ password tối ưu cho production. Ở ứng dụng thật, dùng driver đọc secret qua cơ chế an toàn, secret manager, cấu hình xác thực của nền tảng hoặc file credential được bảo vệ, tránh in mật khẩu hay connection URI chứa password ra log. Script này không bao giờ in giá trị mật khẩu.

### 6.4. `compose.yaml` hoàn chỉnh

~~~yaml
name: db-connection-lab

services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: "app"
      POSTGRES_DB: "appdb"
      POSTGRES_PASSWORD_FILE: "/run/secrets/db_password"
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
      - ./db/init:/docker-entrypoint-initdb.d:ro
    networks:
      - backend
    healthcheck:
      test:
        - CMD-SHELL
        - 'pg_isready -h 127.0.0.1 -p 5432 -U "$$POSTGRES_USER" -d "$$POSTGRES_DB"'
      interval: 5s
      timeout: 3s
      retries: 12
      start_period: 10s

  client:
    image: postgres:16-alpine
    entrypoint: ["/bin/sh", "/app/run.sh"]
    environment:
      DB_HOST: "db"
      DB_PORT: "5432"
      DB_NAME: "appdb"
      DB_USER: "app"
      DB_PASSWORD_FILE: "/run/secrets/db_password"
    secrets:
      - db_password
    volumes:
      - ./app/run.sh:/app/run.sh:ro
    networks:
      - backend
    depends_on:
      db:
        condition: service_healthy
    profiles:
      - test
    restart: "no"

networks:
  backend: {}

volumes:
  db_data: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

Đây là file runnable cho lab **sau khi bạn đã tạo đủ các file nguồn**. Phần client là một task kết thúc sau khi chạy SQL, không phải một web server luôn chạy.

| Khai báo | Vì sao cần? |
| --- | --- |
| `name: db-connection-lab` | Đặt tên project giúp nhận diện network/volume do Compose tạo. |
| `db.image: postgres:16-alpine` | Có PostgreSQL server và entrypoint khởi tạo database. |
| `POSTGRES_PASSWORD_FILE` | Database đọc password khởi tạo từ file secret. |
| `./db/init:/docker-entrypoint-initdb.d:ro` | Mount SQL seed/init vào đường dẫn entrypoint xử lý ở lần init mới. |
| `db_data:/var/lib/postgresql/data` | Lưu PostgreSQL cluster qua tạo lại container. |
| `backend` ở cả hai service | Cho phép tên `db` được phân giải trong client và kết nối qua TCP. |
| `DB_HOST: db` | Đưa tên service database vào cấu hình ứng dụng. |
| `DB_PORT: "5432"` | Đưa **cổng nội bộ** của database, không phải host port. |
| `DB_NAME/DB_USER` | Khai báo database/user cần cho kết nối SQL. |
| `DB_PASSWORD_FILE` + `client.secrets` | Client có đúng file credential để mở kết nối. |
| `depends_on.condition: service_healthy` | Giảm startup race; không thay app retry khi DB đứt giữa chừng. |
| `profiles: [test]` | Service client không chạy mặc định với `up db`; chỉ chạy khi test được yêu cầu. |
| `client.restart: "no"` | Task SQL hoàn tất rồi thoát; không muốn Docker tự chạy lặp insert. |
| Không có `db.ports` | Client ở cùng network nên **không cần publish 5432** ra host. |

### 6.5. Sự khác biệt giữa source password và target password

Đường dẫn `./secrets/db_password.txt` trong top-level `secrets` là **source file** tại project/host; Compose/Engine phải truy cập được nó. Trong cả `db` và `client`, secret được cấp qua `secrets: - db_password` và đường dẫn target Linux mặc định là `/run/secrets/db_password`.

Không nên viết:

~~~yaml
environment:
  DB_PASSWORD_FILE: "./secrets/db_password.txt"
~~~

rồi giả định application tìm thấy file: đây là đường dẫn **của host/project**, không phải target mà service đã nhận trong container. Tương tự, một dòng `DB_PASSWORD_FILE` chỉ đặt biến; **không cấp** secret nếu service chưa khai báo grant.

Đối với file-backed secrets trong Docker Compose local, implementation có thể dựa trên bind mount; quyền trên source host/UID mapping cần được bảo vệ và kiểm tra ở runtime. Không khẳng định mọi secret Compose local được mã hóa trên ổ đĩa. Nếu chạy image với UID không đặc quyền, phải bảo đảm process đọc được file target mà không phải mở quyền host quá rộng.

## 7. Preflight: nguồn đúng trước khi khởi động

Tại thư mục chứa `compose.yaml`, kiểm tra:

~~~bash
test -f ./app/run.sh
test -f ./db/init/001_schema.sql
test -s ./secrets/db_password.txt
docker compose version
docker compose config -q
docker compose config
~~~

Nếu một lệnh `test` chạy trong shell tương tác bị lỗi, các lệnh sau **không tự dừng** nếu bạn tiếp tục gõ. Trong CI hoặc script, hãy dùng kiểm tra exit code hay shell `set -e`; không chạy `up` khi thiếu file bắt buộc.

Với PowerShell:

~~~powershell
Test-Path -LiteralPath .\app\run.sh -PathType Leaf
Test-Path -LiteralPath .\db\init\001_schema.sql -PathType Leaf
(Test-Path -LiteralPath .\secrets\db_password.txt -PathType Leaf) -and
  ((Get-Item -LiteralPath .\secrets\db_password.txt).Length -gt 0)
docker compose config -q
~~~

PowerShell ở trên dùng để **quan sát**. Nếu muốn tự động fail pipeline, hãy kiểm tra từng kết quả và `$LASTEXITCODE` thay vì chỉ xem dòng `True/False`.

`docker compose config -q` giúp kiểm tra mô hình Compose; nó **không chứng minh** server PostgreSQL khởi tạo DB thành công hay người dùng client đăng nhập được. Việc này cần kiểm tra runtime ở phần sau.

Một số lưu ý:

- File `run.sh` phải là file thường, không phải một thư mục bị tạo nhầm do bind mount source không tồn tại.
- Nếu source script có CRLF từ Windows, `/bin/sh` bên trong Linux container có thể gặp lỗi với ký tự `\r`; lưu dưới dạng LF.
- Password secret nên do người vận hành/CI cấp, không lưu plaintext vào Git và không hiển thị nội dung khi kiểm tra.
- Với Docker Desktop/remote Engine, đường dẫn source và file sharing phụ thuộc nơi daemon thực sự chạy; kiểm tra Docker context và quyền file tương ứng.
- Đừng dùng dấu `$` trong câu lệnh Compose healthcheck mà quên escape: `$$POSTGRES_USER` trong YAML làm biến được mở rộng **bên trong container**, không phải lấy nhầm từ môi trường host.

## 8. Chạy database rồi chạy client thực hiện SQL

### 8.1. Khởi động database

~~~bash
docker compose up -d --wait db
docker compose ps -a
docker compose logs --tail=80 db
~~~

Lần đầu, Docker có thể cần pull image; PostgreSQL tạo data directory, user/database, chạy init SQL rồi trở thành service sẵn sàng. `--wait` dùng trên phiên bản Compose hỗ trợ để chờ running/healthy; nếu CLI không hỗ trợ, dùng `docker compose up -d db` và theo dõi `ps`/`logs`.

Trong log database lần khởi tạo đầu, bạn có thể thấy thông tin entrypoint xử lý file `001_schema.sql`. Đừng tìm một dòng log chính xác cố định vì image version có thể thay đổi cách in. Khi dùng named volume đã tồn tại, không thấy init SQL chạy lại là **hành vi bình thường**, không nhất thiết là lỗi.

### 8.2. Chạy client trong Compose network

~~~bash
docker compose --profile test run --rm client
~~~

Compose tạo một container `client` tạm thời, gắn `./app/run.sh` và secret, kết nối nó vào network `backend`, rồi chạy script. Vì `client` có `depends_on: db.condition=service_healthy`, Compose kiểm tra dependency ở quá trình chạy theo hỗ trợ của CLI.

Nếu kết nối thành công, stdout dự kiến chứa:

~~~text
Connecting to database host=db port=5432 name=appdb user=app
...
 current_database | current_user | inet_server_addr | inet_server_port
------------------+--------------+------------------+-----------------
 appdb             | app          | ...              | 5432
...
 client completed SQL operations successfully
~~~

Giá trị IP từ `inet_server_addr()` phụ thuộc Docker network nên không cần trùng với ví dụ hay được hard-code. Điều cần xác minh là:

1. Host in ra `db`.
2. Port in ra `5432`.
3. `current_database()` là `appdb`.
4. `current_user` là `app`.
5. Câu lệnh `INSERT ... RETURNING` thành công và `SELECT` thấy dữ liệu mới.

**Đây là bài kiểm tra SQL/authentication thật**, khác hoàn toàn việc chỉ dùng `pg_isready` hoặc mở TCP socket. Client đang truy cập PostgreSQL server trong container khác qua Docker network bằng đúng credential.

### 8.3. Kiểm tra từ trong database container

Có thể kiểm tra nội dung bảng:

~~~bash
docker compose exec db psql -U app -d appdb -c "SELECT id, source, content FROM public.demo_messages ORDER BY id;"
~~~

Kết quả có thể gồm bản ghi `bootstrap` và `client`. Nhưng chú ý: `docker compose exec db psql ...` **có thể dùng Unix socket nội bộ và phương thức xác thực khác**, nên kết quả của nó **không thay thế** phép thử client `db:5432` có password qua TCP. Hai lệnh có mục đích bổ sung cho nhau.

### 8.4. Chạy client lần nữa

~~~bash
docker compose --profile test run --rm client
~~~

Lần thứ hai client lại thêm một bản ghi `source='client'`. Nhưng seed `source='bootstrap'` từ `001_schema.sql` **không được tạo thêm chỉ vì client chạy lần hai**; init script thuộc vòng đời khởi tạo PGDATA, không phụ thuộc số lần chạy client.

Nếu muốn tác vụ client thực tế không thêm dữ liệu lặp, cần thiết kế idempotency/unique key và kiểm tra trước khi insert. Demo này cố ý để thấy SQL được thực thi mỗi lần, còn database initialization chỉ thực hiện một lần trên volume mới.

## 9. Chứng minh `localhost` sai khi client và DB là hai container

Trong lab, ép client dùng sai hostname:

~~~bash
docker compose --profile test run --rm --no-deps -e DB_HOST=localhost client
~~~

Đây là **phép thử cố ý thất bại**. `localhost` trong client trỏ đến **chính container client**. Container client không chạy PostgreSQL server tại `127.0.0.1:5432`, nên `psql` thường báo `Connection refused` (hoặc lỗi tương đương). Không nên sửa bằng cách publish database lên host một cách máy móc.

Quay về cấu hình đúng:

~~~bash
docker compose --profile test run --rm --no-deps -e DB_HOST=db client
~~~

Vì `db` đang chạy trên network chung, client trở lại kết nối bằng Docker DNS. Tham số `--no-deps` trong thử nghiệm chỉ ngăn lệnh `run` tự khởi động service phụ thuộc; nó **không** tạo thêm network riêng hay bỏ cấu hình kết nối của client.

### Trường hợp `host.docker.internal`

`host.docker.internal` thường được dùng trong một số môi trường Docker Desktop để container truy cập **một service chạy trên host**, không phải tên mặc định của PostgreSQL service `db` trong cùng Compose project. Trên Linux Engine, hỗ trợ tên đó có thể cần cấu hình bổ sung như `host-gateway`. Với lab này, dùng `DB_HOST=db` thay vì vòng ra host; không tạo đường đi không cần thiết qua port mapping.

## 10. Chứng minh host port không phải container port

Cố tình đặt sai cổng:

~~~bash
docker compose --profile test run --rm --no-deps -e DB_PORT=5433 client
~~~

Lệnh thường thất bại vì PostgreSQL `db` trong lab vẫn lắng nghe **5432**. `5433` là một ví dụ về cổng mà bạn **có thể** publish trên host nếu cần, nhưng trong Compose network nó không trở thành cổng DB tự động.

Chạy đúng:

~~~bash
docker compose --profile test run --rm --no-deps -e DB_PORT=5432 client
~~~

### Tình huống host cần dùng công cụ SQL

Nếu thật sự muốn kết nối bằng `psql` chạy trên laptop (không phải trong container), có thể thêm vào service `db`:

~~~yaml
ports:
  - "127.0.0.1:5433:5432"
~~~

Áp dụng thay đổi bằng `docker compose up -d db` để Compose có thể tạo lại container với port mapping mới; `docker compose restart db` không đảm bảo thay mapping khi container đã được tạo. Công cụ `psql` trên **host** sử dụng host `127.0.0.1`, port `5433`, user `app` và database `appdb`. Trong khi đó client Compose vẫn dùng `db:5432`.

**Không cần thêm port chỉ để làm lab.** Mở cổng host có thể làm lộ DB rộng hơn dự kiến nếu bỏ host bind IP; với database chứa dữ liệu thật, cần kiểm soát mạng và xác thực phù hợp. Để kiểm tra nhanh từ host mà không publish, có thể dùng `docker compose exec db psql ...`, nhưng nhớ khác biệt giữa local socket và TCP authenticated client.

## 11. Khi service không phân giải được `db`

Service name DNS có **phạm vi network**. Giả sử một service `isolated` chỉ tham gia network `frontend`, còn `db` chỉ thuộc `backend`:

~~~yaml
services:
  isolated:
    image: postgres:16-alpine
    command: ["pg_isready", "-h", "db", "-p", "5432"]
    networks:
      - frontend

networks:
  frontend: {}
~~~

Đây là **đoạn minh họa**, không phải service có sẵn trong file lab. Nếu chỉ có `frontend` và không chia sẻ network với `db`, việc gọi `db` thường không được Docker DNS của network này phân giải thành địa chỉ DB. Kết nối thất bại có thể báo không tìm được hostname thay vì `Connection refused`.

Để ứng dụng được phép kết nối, hãy kết nối nó vào network phù hợp một cách **có chủ đích**, không mở mọi network hoặc publish port một cách tùy tiện.

Một nguyên tắc thiết kế:

- `backend`: database, API, worker có nhu cầu truy cập DB.
- `frontend`: reverse proxy/web edge nếu không cần truy cập DB trực tiếp.
- API có thể tham gia cả hai network khi cần nhận request từ edge và nói chuyện với DB.
- Database chỉ tham gia network phục vụ các client được phép; **không phải container nào trong cùng project cũng phải thấy DB**.

**Cùng project không luôn đồng nghĩa cùng network** nếu YAML đã phân mạng riêng. Hãy đọc `docker compose config` và `docker network inspect` khi nghi ngờ.

## 12. Database initialization và kết nối ứng dụng có vòng đời khác nhau

Bài lab đặt SQL trong `/docker-entrypoint-initdb.d` và dữ liệu trong `db_data`. Cần tách hai khái niệm:

**Initialization** (lần đầu tạo data directory):

- Official PostgreSQL entrypoint dùng các biến `POSTGRES_USER`, `POSTGRES_DB`, `POSTGRES_PASSWORD_FILE` để chuẩn bị cluster/database theo quy ước của image.
- Các script trong `/docker-entrypoint-initdb.d` được chạy **khi PGDATA chưa được khởi tạo** theo logic entrypoint.
- Nếu init script lỗi, container có thể dừng. Khi data directory đã bị tạo một phần, lần start sau **không đảm bảo init script tự chạy lại**; phải xem log/trạng thái và có kế hoạch phục hồi phù hợp.

**Application connection** (mỗi lần ứng dụng cần dùng DB):

- Client đọc `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER` và password từ secret.
- Client kết nối tới PostgreSQL đã chạy, thực hiện authentication/SQL.
- Database user/schema có thể đã tồn tại từ lâu; kết nối không làm init script chạy lại.
- Khi DB restart hoặc mạng thay đổi, client đang chạy cần retry/reconnect trong giới hạn hợp lý.

### Đừng thay password file rồi mong password SQL đổi theo

Nếu volume `db_data` đã có cluster, thay nội dung `./secrets/db_password.txt` không tự đổi password của role `app` bên trong PostgreSQL. Biến `POSTGRES_PASSWORD_FILE` chủ yếu liên quan quá trình setup ban đầu. Do đó, khi chạy client với secret mới mà password DB vẫn cũ, SQL authentication có thể thất bại.

Với hệ thống thật, luân chuyển credential cần thao tác quản trị DB phù hợp, đồng bộ client/secret và có phương án rollback. **Không xóa volume** để ép PostgreSQL khởi tạo lại password khi database chứa dữ liệu quan trọng.

### Init SQL không phải hệ thống migration

Một thay đổi schema sau khi ứng dụng đã chạy cần được quản lý bằng **migration versioned** (chẳng hạn một công cụ migration phù hợp với ngôn ngữ/framework). Chỉ sửa `001_schema.sql` trong source project rồi `docker compose restart db` **không** khiến script này được phát lại trên database đã khởi tạo.

Đây là khác biệt rất quan trọng khi phát triển:

| Tác vụ | Cách phù hợp |
| --- | --- |
| Tạo DB mới cho lab lần đầu | PostgreSQL init entrypoint với data directory rỗng. |
| Thay schema của DB đã có dữ liệu | Migration có kiểm soát, backup/rollback. |
| Đổi hostname/port ứng dụng | Cập nhật `DB_HOST`/`DB_PORT`, áp dụng cấu hình container mới khi cần. |
| Đổi password cho role DB đã tồn tại | Quản trị password SQL và cập nhật secret/clients đồng bộ. |
| Xem dữ liệu đã ghi | Truy vấn qua `psql` hoặc driver với quyền thích hợp. |
| Xóa toàn bộ dữ liệu demo | Chỉ thực hiện sau khi đã xác nhận volume lab không chứa dữ liệu cần giữ. |

## 13. Named volume giữ dữ liệu qua tạo lại container

Sau khi đã có các record:

~~~bash
docker compose down
docker volume ls --filter "label=com.docker.compose.project=db-connection-lab"
docker compose up -d --wait db
docker compose exec db psql -U app -d appdb -c "SELECT id, source, content FROM public.demo_messages ORDER BY id;"
~~~

Với tên project mặc định trong lab, Compose thường tạo named volume `db-connection-lab_db_data`. `docker compose down` **không xóa named volume theo mặc định**, nên cluster và các record đã commit vẫn còn khi `db` được tạo lại. Không có lý do tự chạy init SQL thêm lần nữa.

Để xem volume:

~~~bash
docker volume inspect db-connection-lab_db_data
~~~

Kiểm tra `Name`, `Mountpoint`, `Driver` và labels. Trên Docker Desktop, mountpoint thường nằm trong môi trường Linux VM của Docker, không phải một thư mục có thể sửa tùy ý từ file explorer host.

**Cảnh báo:** `docker compose down --volumes` xóa named volume khai báo trong project và anonymous volumes có liên quan theo phạm vi lệnh. Với lab mới không có dữ liệu cần giữ, đó có thể là cách reset **có chủ đích**; với database thật, thao tác có thể gây mất dữ liệu không thể khôi phục. Đừng dùng nó để “sửa lỗi DB_HOST” hoặc “làm cho healthcheck xanh” mà không hiểu nguyên nhân.

Nếu đổi `-p`, `name:` hoặc tên volume, ứng dụng có thể dùng một volume khác. Dữ liệu cũ chưa chắc bị xóa; cần kiểm tra project/volume trước khi kết luận dữ liệu đã mất.

## 14. Thử sai thông tin kết nối và đọc thông báo có ý nghĩa

Một ứng dụng có thể fail do DNS, port, password, database name, quyền SQL hoặc DB chưa sẵn sàng. Đọc dấu hiệu để chọn đúng lớp sửa.

| Sai ở lớp nào? | Ví dụ | Triệu chứng có thể thấy | Hướng khắc phục |
| --- | --- | --- | --- |
| **Tên service/DNS** | `DB_HOST=localhost` hoặc `postgresql` khi service tên `db` | Connection refused, không phân giải hostname hoặc kết nối nhầm local | Dùng `db`, xác nhận cùng network. |
| **Port** | `DB_PORT=5433` trong khi DB chỉ nghe 5432 | Connection refused/timeout | Dùng port container `5432`, không dùng host published port. |
| **Network** | Client không thuộc `backend` | Hostname `db` không resolve hoặc không route được | Kiểm tra `networks` của cả hai service. |
| **Server chưa sẵn sàng** | App start quá sớm | Refused hoặc server chưa accept | Healthcheck/dependency và retry có giới hạn. |
| **Mật khẩu sai** | Secret client không khớp password SQL | `password authentication failed` | Kiểm tra nguồn/target secret và quy trình rotation; không log password. |
| **Database name sai** | `DB_NAME=otherdb` | `database ... does not exist` | Dùng DB thực đã tạo, quản lý creation/migrations. |
| **User sai** | `DB_USER=missing_role` | Role/login failure | Xác minh role và quyền được cấp. |
| **Thiếu bảng** | `demo_messages` chưa được tạo | `relation ... does not exist` | Kiểm tra init logs, data volume và migrations. |
| **Thiếu quyền ghi** | User chỉ có SELECT | `permission denied for table ...` | Phân quyền DB đúng mức; không cấp superuser vô điều kiện. |
| **File secret không đọc được** | Mount/UID/mode không phù hợp | Script chặn từ đầu, báo missing/empty/unreadable | Kiểm tra file nguồn và quyền runtime; không `chmod 777`. |
| **DB bị restart giữa request** | Connection pool giữ socket cũ | Connection reset/broken pipe | Driver reconnect, timeout, retry/idempotency khi phù hợp. |
| **Thay init SQL sau khi volume đã có** | Bảng mới không xuất hiện | Khởi động bình thường nhưng schema cũ | Migration thay vì giả định init script chạy lại. |

### Bốn câu hỏi ưu tiên

1. **Client thực sự chạy ở đâu?** Trong container khác thì `localhost` là client, còn từ host thì không tự có DNS `db`.
2. **Database lắng nghe cổng nào trong container?** `5432` khác host mapping `5433:5432`.
3. **Hai service có network chung không?** Docker service DNS phụ thuộc network scope.
4. **Đã qua bước SQL authentication và truy vấn chưa?** `pg_isready`/TCP probe không chứng minh credential, role, database hay schema đúng.

### Lệnh chẩn đoán theo lớp

~~~bash
docker compose config -q
docker compose config
docker compose ps -a
docker compose logs --tail=100 db
docker compose --profile test run --rm client
docker compose exec db pg_isready -h 127.0.0.1 -p 5432 -U app -d appdb
docker compose ps -q db
~~~

Nếu cần inspect container:

~~~bash
docker container inspect <DB_CONTAINER_ID>
~~~

Thay `<DB_CONTAINER_ID>` bằng ID thật lấy từ `docker compose ps -q db`. Xem `NetworkSettings.Networks`, `Mounts`, `State` và các trường có liên quan; **không chia sẻ toàn bộ môi trường/metadata chứa đường dẫn hoặc giá trị nhạy cảm** mà không kiểm tra.

`docker compose config` mô tả **cấu hình mong muốn** sau nội suy; `ps`, `logs`, `inspect` và truy vấn `psql` mô tả **những gì thật sự đang chạy**. Nếu YAML mới đã sửa nhưng container cũ chưa được tạo lại, các giá trị environment/runtime có thể chưa thay đổi. Dùng `docker compose up -d db` hoặc lệnh tương ứng để Compose áp dụng thay đổi cần thiết, chứ không chỉ `restart` rồi mặc định container nhận environment mới.

## 15. Thiết kế ứng dụng thật: cấu hình linh hoạt nhưng kết nối có kỷ luật

Một API Python, Node.js, Java hoặc Go đều cần hợp đồng kết nối tương tự:

~~~text
DB_HOST = db
DB_PORT = 5432
DB_NAME = appdb
DB_USER = app
DB_PASSWORD = đọc từ secret manager hoặc file được cấp
~~~

Đoạn trên là mô tả dữ liệu cần thiết, không phải code của một driver cụ thể. Mỗi thư viện có API riêng; ví dụ có thư viện đọc trường riêng, có thư viện nhận DSN/URI, có framework dùng property file. Nếu cần xây connection string, phải encode đúng các thành phần, không nối password chứa ký tự đặc biệt vào URL một cách ngây thơ.

Các nguyên tắc:

- **Đặt tên biến rõ** để ứng dụng biết host, port, database và user đến từ đâu. Không hard-code `localhost` cho database chạy container riêng.
- **Giữ hostname logic** của service; không pin IP container.
- **Tách mật khẩu khỏi mã nguồn/image**, cấp secret đúng service có nhu cầu và bảo vệ file nguồn.
- **Sử dụng cổng nội bộ** khi gọi từ container cùng network; chỉ publish cổng host khi thật sự có client ngoài Compose network.
- **Timeout mọi kết nối** và retry theo chính sách phù hợp; tránh lặp vô hạn làm startup treo.
- **Phân biệt readiness và tính đúng đắn nghiệp vụ**: DB accept connection không có nghĩa migration hoặc quyền SQL đã sẵn.
- **Đặt connection pool hợp lý**: nhiều replica có thể tạo quá nhiều kết nối tới DB; giới hạn pool phù hợp với `max_connections` và năng lực hệ thống.
- **Lập kế hoạch shutdown**: ngừng nhận việc mới, hoàn tất/rollback transaction còn dở và đóng connection trước khi bị Docker buộc dừng.
- **Không log credentials**: có thể log hostname, database, user và port khi cần debug trong phạm vi được phép, nhưng phải che password, token và DSN nhạy cảm.
- **Giữ dữ liệu bền vững có kiểm soát**: named volume và backup/migration là trách nhiệm riêng, không nhầm với config kết nối.

### Dùng nhiều môi trường

Trong dev, PostgreSQL có thể là service `db` trong cùng Compose project. Trong staging/production, DB có thể là managed PostgreSQL ở DNS hostname do nền tảng cấp, và `DB_HOST` phải đổi theo môi trường. Điều đó **không làm thay đổi nguyên tắc**: ứng dụng luôn lấy host/port/credential qua cấu hình thay vì nhúng trực tiếp trong source code.

Với database ngoài Compose, cần kiểm tra DNS, firewall, TLS, service account, network policy và readiness của external service. Đừng tạo một service `db` giả chỉ để giữ nguyên hostname nếu hệ thống thật dùng database managed; cấu hình phải phản ánh topology vận hành.

## 16. Checklist tích hợp trước khi chấp nhận stack

Một checklist hữu ích cho môi trường dev/CI:

~~~text
[ ] DB image/version và data volume được khai báo rõ.
[ ] Source file secret tồn tại, không rỗng, không được commit vào Git.
[ ] Service db được cấp đúng secret và POSTGRES_PASSWORD_FILE.
[ ] Client được cấp secret đúng phạm vi cần đọc.
[ ] Client DB_HOST trùng tên service database hoặc DNS thực.
[ ] Client và db cùng network cho phép kết nối.
[ ] Client DB_PORT dùng cổng DB bên trong container.
[ ] Không publish DB ra host nếu không cần.
[ ] DB có healthcheck phù hợp, client có timeout/retry cần thiết.
[ ] Đã kiểm tra SQL authentication bằng đúng user/password client.
[ ] Đã kiểm tra database name, schema/table và quyền SELECT/INSERT.
[ ] Init SQL chỉ được kỳ vọng trên PGDATA mới; thay schema dùng migration.
[ ] Biết volume nào bị ảnh hưởng khi down / down --volumes.
[ ] Sau sửa Compose environment, đã áp dụng cấu hình và kiểm tra runtime.
[ ] Logs/test output không chứa password hoặc secret.
~~~

Checklist không thay thế kiểm thử integration; nó giúp tránh trường hợp “DB healthy nhưng ứng dụng không thể đăng nhập” hoặc “chạy được trên host nhưng container không kết nối được”.

## 17. Bài tập thực hành

**Bài 1 — Vẽ đường đi.** Với `db` và `client` cùng network, vẽ đường đi `client → Docker DNS → db:5432`. Giải thích tại sao địa chỉ IP của container DB không phải giá trị nên viết cố định trong source.

**Bài 2 — Chỉ ra hostname đúng.** Khi PostgreSQL là service `db` và ứng dụng là service `api`, cùng network `backend`, hãy điền `DB_HOST`/`DB_PORT` chính xác. Điều gì xảy ra nếu điền `localhost:5432` trong API?

**Bài 3 — Phân biệt host và internal port.** Thêm `127.0.0.1:5433:5432` vào `db.ports` trên một lab riêng. So endpoint của client container và công cụ SQL trên host; vì sao `DB_PORT` trong client vẫn là `5432`?

**Bài 4 — Dựng lab và xác minh SQL.** Tạo `compose.yaml`, `run.sh`, `001_schema.sql` và file password. Chạy `docker compose up -d --wait db` và `docker compose --profile test run --rm client`. Ghi lại tên database, user và port thực từ truy vấn SQL.

**Bài 5 — Kiểm tra sai tên.** Dùng `-e DB_HOST=localhost` khi chạy client. Dự đoán loại lỗi, so với trường hợp client không có network chung với `db` và bị lỗi DNS.

**Bài 6 — Kiểm tra sai cổng.** Thử `-e DB_PORT=5433` rồi `DB_PORT=5432`. Vì sao port publish trên host (nếu có) không thay cổng PostgreSQL nội bộ?

**Bài 7 — Secret path.** Chỉ ra source file trên host và target trong `db`/`client` của `db_password`. Nếu chỉ đặt `DB_PASSWORD_FILE` mà bỏ `client.secrets`, script sẽ quan sát lỗi gì?

**Bài 8 — Readiness khác authentication.** DB `pg_isready` healthy nhưng client báo authentication failed. Nêu ba lớp cần kiểm tra và giải thích vì sao không nên coi healthcheck là phép thử password.

**Bài 9 — SQL init một lần.** Sau lần chạy đầu, chỉnh `001_schema.sql` để thêm seed khác rồi `docker compose restart db`. Vì sao seed mới không tự xuất hiện trên volume cũ? Phương án đúng để đổi schema là gì?

**Bài 10 — Giữ dữ liệu qua `down`.** Chạy client tạo vài record, `docker compose down` rồi `up`. Kiểm tra dữ liệu còn không. `down --volumes` có tác động gì và tại sao không nên chạy trên database chứa dữ liệu thật?

**Bài 11 — Tạo lại DB container.** Recreate `db` nhưng giữ named volume. Vì sao IP có thể đổi mà `DB_HOST=db` vẫn là cấu hình hợp lý? Ứng dụng cần xử lý thế nào đối với connection đã bị đóng?

**Bài 12 — Quyền và password rotation.** Người vận hành đổi file `db_password.txt` nhưng database đã khởi tạo trước đó. Giải thích tại sao secret mới có thể làm client thất bại và đưa ra thứ tự rotation password SQL/secret/client an toàn.

**Bài 13 — Network segmentation.** Thiết kế ba service `proxy`, `api` và `db` với mạng frontend/backend để proxy không trực tiếp truy cập DB, còn API kết nối được `db:5432`. Kiểm tra mạng nào mỗi service phải tham gia.

**Bài 14 — Dev và managed database.** Khi chuyển từ PostgreSQL service trong Compose sang database managed, các giá trị `DB_HOST`, `DB_PORT`, secret và TLS cần thay đổi ra sao? Tại sao không nên giữ `DB_HOST=localhost`?

**Bài 15 — Điều tra lỗi lớp mạng và nghiệp vụ.** Viết quy trình chẩn đoán cho năm lỗi: DNS không tìm thấy `db`, connection refused, password authentication failed, database không tồn tại và bảng không tồn tại. Chỉ ra lệnh kiểm tra phù hợp mà không lộ secret.

**Bài 16 — Kiểm thử CI.** Đề xuất bước kiểm tra file nguồn, `docker compose config -q`, `up -d --wait db`, chạy service client bằng profile, xác nhận exit code/SQL và cleanup mà không xóa volume ngoài ý muốn. Nếu test chạy lại, bạn sẽ kiểm soát dữ liệu seed/trùng bản ghi như thế nào?

**Tiêu chí đạt:** bạn xác định được đúng **tên service** và **cổng nội bộ** cho client trong Compose network, phân biệt chúng với hostname/cổng host; cấp credential bằng secret file đúng nơi; kiểm tra healthcheck lẫn SQL thực; hiểu init SQL chỉ chạy trên data directory mới; bảo toàn named volume và biết xử lý lỗi DNS, port, auth, schema, readiness mà không mở port hay xóa dữ liệu tùy tiện.

## Ghi nhớ

**Trong Docker Compose, ứng dụng kết nối database cùng network bằng tên service và cổng mà database lắng nghe bên trong container — ví dụ `db:5432` — không phải `localhost` của container ứng dụng và không phải cổng publish trên host.** Đưa `DB_HOST`, `DB_PORT`, `DB_NAME` và `DB_USER` qua cấu hình runtime; cấp password bằng secret file/secret manager phù hợp, và để ứng dụng thật sự đọc credential. `depends_on: service_healthy` giúp điều phối startup nhưng không chứng minh SQL authentication, không tự retry sau khi DB gián đoạn. PostgreSQL init scripts thuộc **vòng đời dữ liệu mới**, trong khi kết nối ứng dụng xảy ra trong suốt vòng đời vận hành; thay schema dùng migration, thay credential dùng quy trình rotation. Hãy xác minh kết nối bằng truy vấn SQL thật, giữ dữ liệu trong named volume và chỉ mở host port khi có nhu cầu đã được đánh giá.
