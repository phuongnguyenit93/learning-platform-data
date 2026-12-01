# Hiểu điều kiện chạy script khởi tạo phụ thuộc từng image

## Mục tiêu và tình huống thực tế

Trong chương **Cơ sở dữ liệu và khởi tạo** của module **DEVOPS_DOCKER_COMPOSE**, một stack nhiều container có thể gồm database, API, worker, mạng nội bộ, named volume, secrets và healthcheck. Ta thường muốn lần triển khai đầu tiên tự tạo database, schema và vài bản ghi mẫu để môi trường phát triển hoặc kiểm thử tích hợp chạy được ngay.

Một cách quen thuộc là mount tệp SQL vào `/docker-entrypoint-initdb.d/`. Nhưng khi sửa SQL rồi chạy lại `docker compose up -d`, nhiều người ngạc nhiên vì cấu trúc bảng và dữ liệu **không thay đổi**. Lý do: **Compose không định nghĩa quy tắc tự chạy SQL trong thư mục này**. Cơ chế đó do **entrypoint của từng database image** quyết định, thường chỉ chạy khi **data directory chưa được khởi tạo**.

Những câu hỏi bài học giải quyết:

- Vì sao lần `up` đầu chạy script nhưng lần `up` kế tiếp không chạy?
- Thay image tag, container ID hoặc source SQL có khiến script chạy lại không?
- PostgreSQL, MySQL, MariaDB, MongoDB và Redis có dùng cùng tệp/biến/đường dẫn không?
- Nếu script thứ hai lỗi sau khi database đã được tạo, restart có tự chạy tiếp không?
- `depends_on: condition: service_healthy` có bảo đảm mọi bản ghi seed và migration hoàn thành không?
- Làm thế nào áp dụng **migration** trên database đã có dữ liệu mà không xóa volume?
- Khi nào `down --volumes` giúp reset lab và khi nào là thao tác phá hủy dữ liệu?

Sau bài học, bạn có thể giải thích **cơ chế init image-specific**, phân biệt **bootstrap một lần** với **migration nhiều lần**, quan sát trạng thái thật qua log và SQL, và dựng một lab PostgreSQL trong Docker Compose có named volume, secret file, healthcheck và các service chạy một lần để kiểm tra hoặc nâng cấp schema.

**Nguyên tắc trung tâm:** `docker compose up` tạo/khởi động container; **image entrypoint** quyết định khởi tạo database khi nào. Dữ liệu có tồn tại hay không nằm ở **data directory thật** (thường trên volume), không dựa trên việc container mới hay cũ.

## 1. Phân biệt năm khái niệm dễ bị gộp làm một

| Khái niệm | Ai thực hiện? | Vai trò |
| --- | --- | --- |
| `docker compose up` | Docker Compose | Tạo/start/recreate container, network, volume theo model |
| `ENTRYPOINT`/`CMD` | Docker Engine chạy chương trình image định nghĩa | Khởi động database process và logic chuẩn bị đi kèm image |
| Init scripts `/docker-entrypoint-initdb.d` | **Entrypoint của image hỗ trợ** | Tạo schema/seed trong giai đoạn **khởi tạo data directory mới** |
| Migration của ứng dụng | Công cụ migration hoặc service/job riêng | Thay đổi schema và dữ liệu có kiểm soát **trên database đã tồn tại** |
| `depends_on` + healthcheck | Compose và Docker Engine | Điều phối thứ tự khởi động/chờ health; **không tự chạy lại init SQL** |

Ngoài ra, `init: true` trong Compose là một tính năng **init process/PID 1** giúp xử lý signal và process con. Nó **không phải** cờ chạy `initdb`, SQL seed hoặc migration.

~~~mermaid
flowchart TD
    A["docker compose up -d"] --> B["Docker tạo container và gắn volume"]
    B --> C["Entrypoint của database image"]
    C --> D{"Data directory đã được<br/>image xem là initialized?"}
    D -->|"Chưa"| E["Tạo database cluster / system tables"]
    E --> F["Chạy script được image hỗ trợ<br/>theo thứ tự"]
    F --> G["Khởi động database chính thức"]
    D -->|"Rồi"| G
    G --> H["Healthcheck / ứng dụng kết nối"]
    H --> I["Migration riêng nếu cần"]
~~~

**Mấu chốt:** `/docker-entrypoint-initdb.d` chỉ là **quy ước của những image có hỗ trợ**. Mount một file vào đó không tạo “event hook chung của Compose”.

## 2. Điều kiện chạy init scripts được quyết định bởi từng image

Không thể áp dụng một danh sách phần mở rộng hoặc một điều kiện dữ liệu cho mọi database image. Hãy kiểm tra **tài liệu đúng tên image, tag và entrypoint**.

| Image chính thức / ví dụ | Data path điển hình | Cơ chế khởi tạo và script | Điều cần lưu ý |
| --- | --- | --- | --- |
| `postgres:17-alpine` | `/var/lib/postgresql/data` | Entrypoint chạy `initdb`, rồi xử lý `.sql`, `.sql.gz`, `.sh` tại `/docker-entrypoint-initdb.d` khi cluster chưa có | Chỉ trên data directory mới; `.sh` executable được chạy, non-executable có thể được source |
| `mysql:8.4` | `/var/lib/mysql` | Image MySQL hỗ trợ `.sh`, `.sql` và các định dạng SQL nén theo phiên bản tại cùng thư mục init | Biến `MYSQL_*` để tạo database/user có hiệu lực lúc dữ liệu mới; không mặc định áp dụng vào dữ liệu cũ |
| `mariadb:11` | `/var/lib/mysql` | MariaDB có entrypoint hỗ trợ init SQL/shell với định dạng được tài liệu image nêu | Tên biến `MARIADB_*`, các lựa chọn upgrade và tùy phiên bản khác MySQL |
| `mongo:8` | `/data/db` | Image MongoDB có thể chạy `.sh`, `.js` trong `/docker-entrypoint-initdb.d` khi tạo instance mới | JavaScript chạy bằng `mongosh`; `MONGO_INITDB_DATABASE` chọn DB mặc định cho script JS, không tự tạo collection nếu script không làm |
| `redis:7-alpine` | Thường `/data` khi cấu hình persistence | Không nên giả định có cơ chế SQL/`docker-entrypoint-initdb.d` mặc định giống PostgreSQL | Khởi tạo key bằng Redis CLI hoặc một job có kiểm soát; persistence AOF/RDB là chuyện khác |

**Phạm vi bảng:** Đây là các quy ước của image chính thức đã được đối chiếu tài liệu, **không phải hợp đồng toàn cục cho mọi image mang tên database**. Image của nhà cung cấp khác, image tự build hoặc tag mới có thể thay entrypoint, tệp được chấp nhận, biến môi trường, người dùng mặc định và vị trí lưu data.

### 2.1. PostgreSQL: tạo cluster rồi chạy các file được nhận diện

Với image PostgreSQL chính thức, quy trình điển hình khi data directory chưa được khởi tạo:

1. Entrypoint đọc những biến như `POSTGRES_USER`, `POSTGRES_DB`, `POSTGRES_PASSWORD` hoặc biến `*_FILE` được hỗ trợ.
2. Chạy `initdb` để tạo PostgreSQL cluster.
3. Khởi động một PostgreSQL server tạm để áp dụng khởi tạo.
4. Xử lý các file được hỗ trợ trong `/docker-entrypoint-initdb.d`, theo thứ tự tên.
5. Dừng server tạm và khởi động PostgreSQL server chính.

Theo tài liệu image PostgreSQL, `.sql` được chạy với `psql`; `.sql.gz` được giải nén rồi chạy; `.sh` executable được gọi như script, còn `.sh` không có execute bit có thể được **source** bởi shell entrypoint. Vì thế quyền file và loại script thực sự quan trọng.

**Lưu ý phiên bản PostgreSQL:** Trong lab này cố ý dùng `postgres:17-alpine` và mount data tại `/var/lib/postgresql/data`. Các tag PostgreSQL đời mới, đặc biệt **PostgreSQL 18+**, có thay đổi đáng chú ý về cách bố trí đường dẫn volume/PGDATA trong image chính thức. **Không sao chép nguyên mount path của tag 17 sang tag 18 mà chưa đọc tài liệu image/tag.**

### 2.2. MySQL: cũng có init directory nhưng không đồng nhất với PostgreSQL

Image MySQL chính thức hỗ trợ khởi tạo database/user từ các biến như:

~~~yaml
environment:
  MYSQL_DATABASE: appdb
  MYSQL_USER: appuser
  MYSQL_PASSWORD_FILE: /run/secrets/mysql_password
  MYSQL_ROOT_PASSWORD_FILE: /run/secrets/mysql_root_password
~~~

Đây chỉ là **mẫu cú pháp liên quan đến image MySQL**, không phải một Compose stack hoàn chỉnh. Những tên `MYSQL_*` không thể thay bằng `POSTGRES_*` khi dùng PostgreSQL.

Theo tài liệu MySQL image, một instance mới có thể xử lý file `.sh`, `.sql`, `.sql.gz`, `.sql.bz2`, `.sql.xz` và `.sql.zst` ở `/docker-entrypoint-initdb.d` (khả năng hỗ trợ thực tế phải đối chiếu đúng tag). Data directory đã chứa database thì các biến khởi tạo như `MYSQL_DATABASE` thường **không tự chỉnh sửa** database cũ.

### 2.3. MariaDB: gần giống MySQL nhưng vẫn phải xem docs của MariaDB

MariaDB dùng image riêng và có các biến `MARIADB_*`. Tài liệu MariaDB mô tả khởi tạo database mới, chạy script trong `/docker-entrypoint-initdb.d` với các phần mở rộng đã hỗ trợ như `.sh`, `.sql`, `.sql.gz`, `.sql.xz` và `.sql.zst`.

Không suy rằng hai image MySQL/MariaDB có **cùng mọi biến**, **cùng logic upgrade**, **cùng bản đồ quyền** hay **cùng tất cả phần mở rộng** chỉ vì dùng lệnh SQL gần nhau.

### 2.4. MongoDB: script JavaScript khác SQL

Với image MongoDB chính thức, các file `.sh` và `.js` trong `/docker-entrypoint-initdb.d` được xử lý khi khởi tạo instance mới. File `.js` chạy qua `mongosh` trên các phiên bản hiện đại; `MONGO_INITDB_DATABASE` lựa chọn database mặc định cho script JS (nếu không đặt thì theo tài liệu thường dùng `test`).

Ví dụ chỉ để minh họa cách MongoDB script tạo dữ liệu:

~~~javascript
db.createCollection("bootstrap");
db.bootstrap.insertOne({ key: "seed", state: "v1" });
~~~

Đây **không phải SQL PostgreSQL/MySQL**. Khai báo `MONGO_INITDB_DATABASE=appdb` không tự bảo đảm có collection và document mong muốn khi không có lệnh thực hiện việc đó.

### 2.5. Redis: phải tự chọn cơ chế seed phù hợp

Redis không hỗ trợ SQL. Với image Redis chính thức, đừng tự mount `seed.sql` vào `/docker-entrypoint-initdb.d` rồi kỳ vọng tự chạy. Nếu muốn seed Redis, cần chọn một workflow cụ thể: job gọi `redis-cli` qua network sau khi Redis ready, tải snapshot có kiểm soát, hoặc logic khởi tạo idempotent của ứng dụng.

**Tóm lại:** điều kiện “chạy một lần” là **do image entrypoint kiểm tra trạng thái dữ liệu**, không phải do Docker Compose tự nhận biết file tên `01_init.sql`.

## 3. “Lần đầu” nghĩa là lần đầu với **data directory**, không phải container

Giả sử một Compose service PostgreSQL:

~~~yaml
services:
  db:
    image: postgres:17-alpine
    volumes:
      - db_data:/var/lib/postgresql/data
      - ./initdb:/docker-entrypoint-initdb.d:ro

volumes:
  db_data:
~~~

Nếu named volume `db_data` còn tồn tại với cluster PostgreSQL đã được init, tạo một **container mới** vẫn gắn **data directory cũ**.

| Hành động | Container | Named volume / cluster | Init scripts tự chạy lại? |
| --- | --- | --- | --- |
| `docker compose up -d` với volume chưa có cluster | Mới | Mới | **Có**, nếu image nhận diện trạng thái cần init |
| `docker compose restart db` | Restart cùng container | Vẫn dữ liệu cũ | **Không**, nếu cluster đã tồn tại |
| `docker compose up -d --force-recreate db` | Container mới | Vẫn mount named volume cũ | **Không** |
| `docker compose down`, rồi `up -d` | Container mới | Named volume mặc định còn | **Không** |
| Thay hoặc thêm file `./initdb/*.sql`, rồi `up` | Có thể giữ/tạo lại container | Cluster cũ vẫn còn | **Không** chỉ vì file đổi |
| `docker compose down --volumes`, rồi `up` | Container mới | Named volume Compose có thể bị xóa và tạo lại | **Có** nếu data directory thật sự mới |
| Đổi `-p` project hoặc tên volume | Container của project khác | Có thể dùng **volume khác** | Có thể init ở volume mới |
| Dùng `external: true` với volume đã có cluster | Tùy | Data ngoài project được giữ | Không nếu cluster đã tồn tại |

**Không nên phát biểu “`down -v` luôn làm mọi init script chạy lại”**: external volume không bị xóa, bind mount host không bị `down -v` xóa, volume có thể đang được container khác dùng, và image có thể có tiêu chí nhận diện data riêng.

### PostgreSQL nhận biết cluster bằng gì?

Trong cơ chế entrypoint của image PostgreSQL chính thức, trạng thái cluster đã có liên quan đến các dấu hiệu trong `PGDATA`, đặc biệt file `PG_VERSION`. Vì vậy, một thư mục **không hoàn toàn trống** nhưng **chưa có cluster hợp lệ** có thể gây lỗi init, thay vì được coi là data cũ khỏe mạnh.

**Không tự xóa `PG_VERSION` để ép chạy init script.** Đó không phải thao tác migration an toàn; làm như vậy có thể phá cluster và khiến lần khởi động kế tiếp thất bại.

### `docker compose up -V` là một chuyện khác

`up -V`/`--renew-anon-volumes` yêu cầu làm mới **anonymous volumes**, không có nghĩa xóa named volume của database. Nếu dữ liệu PostgreSQL nằm trong **named volume**, `up -V` không phải cách reset schema.

## 4. Điều kiện init còn phụ thuộc vào entrypoint, command và mount

Ngoài việc có dữ liệu cũ hay không, cần kiểm tra **image thật sự đang chạy chương trình khởi tạo nào**.

### 4.1. Không vô tình thay entrypoint chuẩn của image

Cấu hình:

~~~yaml
services:
  db:
    image: postgres:17-alpine
    entrypoint: ["sh", "-c", "exec postgres"]
~~~

có thể **bỏ qua logic entrypoint chính thức** vốn chuẩn bị `PGDATA`, tạo user/database và chạy init scripts. Đây là ví dụ **không nên sử dụng** để khởi tạo PostgreSQL mới. Trong khi đó, truyền các tham số được image hỗ trợ qua `command:` thường vẫn đi qua entrypoint chuẩn nếu không override nó.

Khi init scripts không chạy, hãy kiểm tra:

~~~bash
docker compose config
docker inspect --format '{{json .Config.Entrypoint}}' <DB_CONTAINER_ID>
docker inspect --format '{{json .Config.Cmd}}' <DB_CONTAINER_ID>
~~~

Lấy ID thật từ `docker compose ps -q db`; không chạy `inspect` với placeholder. Cần đối chiếu với image/tag đang sử dụng.

### 4.2. Mount sai một trong hai đường dẫn

- `./initdb:/docker-entrypoint-initdb.d:ro`: file SQL từ host đi vào **thư mục script** của image.
- `db_data:/var/lib/postgresql/data`: PostgreSQL ghi dữ liệu thật vào **data directory** của image/tag lab.

Nếu mount init scripts vào `/tmp/initdb`, image không tự chạy chúng khi entrypoint chỉ tìm ở `/docker-entrypoint-initdb.d`. Nếu mount volume vào **đường không phải `PGDATA` thực tế**, bạn có thể tưởng dữ liệu đang bền vững nhưng dữ liệu lại nằm ở chỗ khác.

Sử dụng:

~~~bash
docker compose config --quiet
docker compose config
docker compose ps -q db
~~~

rồi `docker inspect` trên container thật để xác định `Mounts[].Source`, `Mounts[].Destination` và `Type`.

### 4.3. Loại file, tên file và quyền đọc

Đặt file:

~~~text
initdb/
├── 01_schema.sql
├── 02_seed.sql
└── 03_optional.sh
~~~

Tên có tiền tố số giúp xác định thứ tự khi image xử lý các file có tên khác nhau. Script `.sh` cần cẩn trọng với:

- Execute bit và cách image chạy hoặc source script.
- Shebang/interpreter tồn tại trong image.
- Quyền đọc của file bind mount.
- Dòng kết thúc LF/CRLF, nhất là khi viết shell script trên Windows.
- Exit code: script thất bại có thể làm entrypoint thoát giữa giai đoạn init.

**Không suy rằng mọi image xử lý `.sql.bz2` hay `.js` như nhau**. Hãy tra phần tài liệu **Initializing a fresh instance / Initialization scripts** của image cụ thể.

### 4.4. Biến môi trường khởi tạo không phải migration

Với PostgreSQL chính thức, các biến:

~~~yaml
environment:
  POSTGRES_USER: labapp
  POSTGRES_DB: labdb
  POSTGRES_PASSWORD_FILE: /run/secrets/db_password
~~~

được entrypoint sử dụng để thiết lập cluster và tài khoản/database **trong lần init đầu**. Khi database đã tồn tại, sửa `POSTGRES_USER`, `POSTGRES_DB` hoặc nội dung secret password **không tự đổi user/database/password đang có**.

Nếu muốn đổi mật khẩu thật phải thực hiện quy trình quản trị SQL an toàn, phối hợp client và rotation secret. Nếu muốn thêm schema, dùng migration hoặc thao tác SQL có kiểm soát — không reset volume.

## 5. Lỗi init giữa chừng: vì sao restart không phải “resume”?

Một nguy cơ lớn khi bootstrap bằng nhiều script:

~~~text
01_schema.sql    -> thành công, đã tạo cluster/bảng
02_seed.sql      -> lỗi cú pháp
03_grants.sql    -> chưa chạy
~~~

Với PostgreSQL official image, entrypoint có thể **thoát ngay khi script lỗi**. Tuy nhiên, trước đó cluster PostgreSQL và một phần đối tượng SQL đã được tạo trên volume. Lần restart sau phát hiện cluster đã tồn tại, nên **bỏ qua toàn bộ thư mục init** thay vì tiếp tục từ `02_seed.sql`.

~~~mermaid
flowchart TD
    A["Named volume mới"] --> B["initdb tạo cluster"]
    B --> C["01_schema.sql thành công"]
    C --> D["02_seed.sql thất bại"]
    D --> E["Entrypoint exit / container lỗi"]
    E --> F["restart / up lại cùng named volume"]
    F --> G["Cluster đã có: bỏ qua init scripts"]
    G --> H["Database có thể chạy<br/>nhưng schema/seed chưa đầy đủ"]
~~~

Điểm cần nhớ:

- **Thành công của `initdb` không có nghĩa toàn bộ script SQL đã thành công.**
- SQL nhiều file không tự là một transaction nguyên tử; trước lỗi có thể đã có commit.
- Nếu image có restart policy, nó có thể khởi động lại container, nhưng không tự phục hồi script đã bỏ dở.
- Healthcheck như `pg_isready` có thể cho biết PostgreSQL chấp nhận kết nối **nhưng không chứng minh schema/seed đúng**.
- Đừng tự xóa data directory để chữa script lỗi nếu đã có dữ liệu thật hoặc không có backup.

### Khi phát hiện partial initialization

1. **Ngừng các dependent** cần schema chưa hoàn chỉnh để tránh ghi dữ liệu sai.
2. **Thu thập log** entrypoint, tên script lỗi và bằng chứng database thật có những object nào.
3. **Phân loại môi trường:** lab hoàn toàn có thể tái tạo hay database đã chứa dữ liệu cần giữ?
4. **Lab mới, được phép hủy dữ liệu:** sửa script, xác nhận đúng project/volume, rồi reset volume có chủ đích.
5. **Dữ liệu thật/cần giữ:** backup nhất quán, sửa bằng migration hoặc SQL quản trị có kiểm soát, xác minh sau khi sửa.
6. **Ngăn tái diễn:** dùng script có báo lỗi ngay, kiểm tra idempotency, kiểm thử trên volume mới trong CI và có chiến lược migration.

## 6. Healthcheck và phụ thuộc: cần đo đúng mức sẵn sàng

Ví dụ:

~~~yaml
services:
  api:
    image: alpine:3.21
    command: ["sleep", "3600"]
    depends_on:
      db:
        condition: service_healthy

  db:
    image: postgres:17-alpine
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -h 127.0.0.1 -U labapp -d labdb"]
      interval: 5s
      timeout: 3s
      retries: 10
~~~

`service_healthy` giúp API **không được Compose khởi động trước khi DB đạt healthcheck**. Nhưng phải phân biệt:

- `pg_isready` kiểm tra server có chấp nhận kết nối hay không; nó **không chạy `SELECT` xác minh bảng/seed**.
- Trong PostgreSQL image, server tạm phục vụ init scripts qua **Unix socket**. Vì vậy lab chọn `-h 127.0.0.1` để kiểm tra **TCP trên loopback**, giúp tránh nhầm server tạm với server chính. Đây vẫn không thay cho kiểm tra schema.
- Healthcheck quá nghiêm ngặt hoặc truy vấn seed phức tạp mỗi vài giây có thể tạo tải và báo lỗi dây chuyền.
- Với database đã có cluster nhưng init thất bại giữa chừng trước đó, PostgreSQL có thể khởi động bình thường và `pg_isready` báo healthy dù một bảng chưa có.

Nếu API bắt buộc schema version cụ thể, phải có **migration được kiểm soát** và/hoặc một bước kiểm chứng schema/seed riêng. Compose còn có:

~~~yaml
depends_on:
  migrate:
    condition: service_completed_successfully
~~~

Điều kiện `service_completed_successfully` phù hợp cho **service migration một lần** trong mô hình đã thiết kế đúng, nếu service đó chạy và thoát exit code 0 sau migration. Đây là **quy trình ứng dụng**, khác với init scripts do database image tự xử lý.

**Đừng đặt service migration chỉ trong một profile tùy chọn nhưng lại bắt API luôn active phải phụ thuộc bắt buộc vào nó**: khi profile không bật, mô hình có thể thiếu dependency.

## 7. Lab: PostgreSQL init script chỉ chạy trên named volume mới

Lab sử dụng **PostgreSQL 17** để mô tả hành vi ổn định của đường mount data và các script `.sql`:

- **`db`**: PostgreSQL có named volume `pg_data`, nhận password bằng Compose secret file, nạp SQL khi dữ liệu mới, healthcheck.
- **`verify`**: container dùng PostgreSQL client chạy kiểm tra seed qua Docker network rồi thoát (profile `test`).
- **`migrate`**: container PostgreSQL client chạy SQL migration **theo yêu cầu**, không nằm trong init directory (profile `maintenance`).

Hai client `verify` và `migrate` được cấp secret file để xác thực với database; không publish cổng PostgreSQL ra host.

### Điều kiện và giới hạn

- Docker Engine/Desktop đang hoạt động, `docker compose version` chạy được, có thể pull `postgres:17-alpine`.
- Không dùng database production, không dùng credential thật, không dùng tên project/volume đang phục vụ ứng dụng khác.
- Thực hành trong thư mục riêng `image-init-lab/`.
- Các lệnh `mkdir`/`printf` trong ví dụ hướng tới shell POSIX (Linux/macOS/WSL). Trên Windows PowerShell, có thể tạo file bằng editor, bảo đảm UTF-8.
- Các service `verify` và `migrate` là **one-off jobs**; chạy bằng `docker compose run --rm` để lấy exit code và dọn container tạm sau khi xong.

### Bước 1: Tạo các file nguồn

Cấu trúc:

~~~text
image-init-lab/
├── compose.yaml
├── .gitignore
├── .private/
│   └── db_password
├── initdb/
│   ├── 01_schema.sql
│   └── 02_seed.sql
└── migrations/
    └── 001_post_init.sql
~~~

Có thể tạo thư mục trên POSIX:

~~~bash
mkdir -p .private initdb migrations
printf '%s\n' 'local-lab-password-only' > .private/db_password
~~~

Giá trị trên là **mật khẩu giả lập chỉ dành cho lab**, không dùng lại ở môi trường thật.

`.gitignore`:

~~~gitignore
.private/
.env.local
.env.production
~~~

**`.gitignore` không bảo vệ secret đã từng commit** và không thay thế quyền host. Với production, phải dùng nguồn bí mật và chính sách rotation phù hợp.

### Bước 2: Viết script đầu tiên `initdb/01_schema.sql`

~~~sql
CREATE SCHEMA IF NOT EXISTS demo;

CREATE TABLE IF NOT EXISTS demo.bootstrap_events (
    event_key TEXT PRIMARY KEY,
    note TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
~~~

Schema `demo` và bảng `bootstrap_events` là đối tượng nghiệp vụ của lab. `IF NOT EXISTS` giúp thao tác tạo đối tượng dễ lặp trong trường hợp cần thiết, nhưng **không biến toàn bộ quy trình init thành migration tự động**.

### Bước 3: Viết `initdb/02_seed.sql`

~~~sql
INSERT INTO demo.bootstrap_events (event_key, note)
VALUES ('seed', 'seed-v1')
ON CONFLICT (event_key) DO NOTHING;
~~~

Script được đặt sau `01_schema.sql` theo tên file để bảng đã tồn tại trước khi seed.

**Tại sao dùng `ON CONFLICT DO NOTHING`?** Nó tránh tạo bản ghi trùng nếu người quản trị **chủ động** chạy lại SQL. Nhưng khi named volume cũ đã có cluster, **entrypoint vẫn bỏ qua init directory**; SQL idempotent không làm các file tự được chạy lần nữa.

### Bước 4: Viết migration riêng `migrations/001_post_init.sql`

~~~sql
BEGIN;

INSERT INTO demo.bootstrap_events (event_key, note)
VALUES ('migration', 'applied-v1')
ON CONFLICT (event_key)
DO UPDATE SET note = EXCLUDED.note;

COMMIT;
~~~

Đây là một **migration demo cực nhỏ** để so sánh cách chạy theo yêu cầu với init script “chỉ chạy trên dữ liệu mới”. Trong hệ thống thật, nên dùng công cụ quản lý version migration (Flyway, Liquibase, Alembic, Django, Rails, v.v.) hoặc quy trình DDL được kiểm soát, có backup, giao dịch và chiến lược rollback.

### Bước 5: Tạo `compose.yaml`

~~~yaml
name: image-init-lab

services:
  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_USER: labapp
      POSTGRES_DB: labdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - pg_data:/var/lib/postgresql/data
      - ./initdb:/docker-entrypoint-initdb.d:ro
    healthcheck:
      test:
        - CMD-SHELL
        - "pg_isready -h 127.0.0.1 -U labapp -d labdb"
      interval: 5s
      timeout: 3s
      retries: 12
      start_period: 30s

  verify:
    image: postgres:17-alpine
    profiles: [test]
    secrets:
      - db_password
    depends_on:
      db:
        condition: service_healthy
    command:
      - sh
      - -ec
      - |
        export PGPASSWORD="$$(cat /run/secrets/db_password)"
        actual="$$(psql -X -v ON_ERROR_STOP=1 -h db -U labapp -d labdb -Atc "SELECT note FROM demo.bootstrap_events WHERE event_key='seed';")"
        if [ "$$actual" != "seed-v1" ]; then
          echo "seed verification failed" >&2
          exit 1
        fi
        echo "seed-ok"

  migrate:
    image: postgres:17-alpine
    profiles: [maintenance]
    secrets:
      - db_password
    depends_on:
      db:
        condition: service_healthy
    volumes:
      - ./migrations:/migrations:ro
    command:
      - sh
      - -ec
      - |
        export PGPASSWORD="$$(cat /run/secrets/db_password)"
        exec psql -X -v ON_ERROR_STOP=1 -h db -U labapp -d labdb -f /migrations/001_post_init.sql

secrets:
  db_password:
    file: ./.private/db_password

volumes:
  pg_data:
~~~

**Đọc cấu hình theo lớp:**

| Nơi khai báo | Ý nghĩa |
| --- | --- |
| `db.image: postgres:17-alpine` | Chọn **entrypoint và cơ chế init của PostgreSQL 17** |
| `db.volumes: pg_data:/var/lib/postgresql/data` | Giữ cluster trên **named volume** qua recreate/down thường |
| `db.volumes: ./initdb:/docker-entrypoint-initdb.d:ro` | Cấp tệp SQL seed từ host ở đường dẫn entrypoint quét khi init |
| `POSTGRES_USER`, `POSTGRES_DB` | User/database tạo ở **lần khởi tạo cluster đầu** |
| `POSTGRES_PASSWORD_FILE` | Entrypoint đọc password từ secret file theo quy ước image hỗ trợ |
| `db.healthcheck` | Kiểm tra PostgreSQL chấp nhận TCP trên loopback; không thay kiểm tra schema |
| `verify.profiles: [test]` | Không chạy trong `up` mặc định; target bằng `run --rm verify` |
| `migrate.profiles: [maintenance]` | Migration chỉ chạy khi người vận hành chủ động target/chọn profile |
| `depends_on.condition: service_healthy` | Chờ DB healthy trước khi khởi động one-off client |
| `secrets.db_password.file` | File trên host, Compose cấp cho những service liệt kê nó |

**Giải thích `$$`:** Trong Compose YAML, `$$(...)` và `$$actual` giữ dấu `$` đến lúc **shell bên trong container** chạy. Nếu ghi `${VAR}` trực tiếp ở một string Compose, Compose có thể nội suy biến từ host quá sớm; ký pháp `$$` tránh nhầm hai tầng nội suy.

**Bảo mật:** `labapp` trong image PostgreSQL là user được tạo theo biến `POSTGRES_USER`, có đặc quyền quản trị trong cluster lúc init. Đây là lựa chọn demo để giảm bước thiết lập, **không phải mẫu phân quyền production cho một ứng dụng bình thường**. Production nên có user ứng dụng quyền tối thiểu và tách quyền migration.

### Bước 6: Kiểm tra model và source mount

Trong thư mục lab:

~~~bash
docker compose version
docker compose config --quiet
docker compose config --services
docker compose config --profiles
docker compose config
~~~

`config --services` trong ngữ cảnh không profile thường có `db`; `config --profiles` có `test`, `maintenance`. Nếu máy đang đặt `COMPOSE_PROFILES`, kiểm tra để tránh tự bật hai job ở những lệnh vận hành không mong muốn.

Xem lại:

- `./initdb` thực sự chứa **hai** file SQL.
- `./migrations` chứa script chạy **sau init**.
- File `.private/db_password` tồn tại và được Docker đọc được.
- Image là `postgres:17-alpine`, data mount đúng `/var/lib/postgresql/data`.
- Không có host published port 5432, nên database không bị công khai không cần thiết.

**Không đăng toàn bộ `docker compose config` vào CI log công khai** nếu dự án thật có credentials nội suy; lab dùng secret file nên mô hình chứa đường dẫn chứ không cần chứa giá trị mật khẩu.

### Bước 7: Chạy lần đầu trên volume mới

~~~bash
docker compose up -d
docker compose ps
docker compose logs --tail=100 db
~~~

Với **named volume `image-init-lab_pg_data` chưa có cluster**, entrypoint PostgreSQL sẽ tạo database, chạy `01_schema.sql` rồi `02_seed.sql`, và khởi động PostgreSQL chính.

Đầu ra log có thể chứa thông báo đang chạy script `/docker-entrypoint-initdb.d/01_schema.sql`, `02_seed.sql`, cùng thông báo kết thúc khởi tạo. Không dùng log làm bằng chứng duy nhất: kiểm tra dữ liệu trong database mới là bước đáng tin hơn.

Nếu bạn đã từng chạy lab cùng project/volume name, đây **không còn là lần đầu về dữ liệu** dù thư mục source mới. Hãy kiểm tra tên volume và dữ liệu thật, đừng tự dùng `down -v` trước khi chắc chắn không có dữ liệu cần giữ.

### Bước 8: Xác minh schema và seed thực sự tồn tại

Trực tiếp trong container DB (lab có kết nối Unix socket local):

~~~bash
docker compose exec db psql -U labapp -d labdb -c "SELECT event_key, note FROM demo.bootstrap_events ORDER BY event_key;"
~~~

Kết quả kỳ vọng có một bản ghi:

~~~text
 event_key |  note
-----------+---------
 seed      | seed-v1
~~~

Dùng container client từ một service khác:

~~~bash
docker compose run --rm verify
~~~

Vì `verify` được target trực tiếp, có thể chạy dù profile `test` chưa được bật riêng. Nó chờ `db` healthy và kết nối qua service name `db`. Lệnh in **`seed-ok`** rồi thoát exit code 0; nếu bảng không có hoặc seed sai, nó trả lỗi non-zero.

Đây là bài kiểm tra tích hợp tối thiểu để phân biệt **PostgreSQL đã ready** với **schema/seed đúng theo kỳ vọng**.

### Bước 9: Chứng minh `down → up` không chạy lại script

Dừng project **không có `--volumes`**:

~~~bash
docker compose down
docker volume ls --filter "label=com.docker.compose.project=image-init-lab"
~~~

Named volume của PostgreSQL vẫn được giữ theo mặc định. Dựng lại:

~~~bash
docker compose up -d
docker compose run --rm verify
docker compose logs --tail=40 db
~~~

Kỳ vọng `verify` vẫn in `seed-ok`. Nhưng đó là **dữ liệu cũ được giữ**, không phải bằng chứng `02_seed.sql` vừa được chạy lại. Nếu cần, xem các thông báo trong log cho thấy image nhận diện database đã tồn tại và bỏ qua bước initialization.

### Bước 10: Thêm script mới nhưng không xóa data directory

Tạo file **`initdb/03_late.sql`** sau khi database đã được init:

~~~sql
INSERT INTO demo.bootstrap_events (event_key, note)
VALUES ('late-init', 'should-not-run-on-old-volume')
ON CONFLICT (event_key) DO NOTHING;
~~~

Xác nhận file nằm trong thư mục đã bind vào `/docker-entrypoint-initdb.d`. Sau đó **cố ý tạo lại container**:

~~~bash
docker compose up -d --force-recreate db
docker compose ps
~~~

Kiểm tra:

~~~bash
docker compose exec db psql -U labapp -d labdb -Atc   "SELECT COUNT(*) FROM demo.bootstrap_events WHERE event_key='late-init';"
~~~

**Kỳ vọng `0`.** Dù container mới và có thêm `03_late.sql`, named volume cũ vẫn có cluster; image không chạy lại `/docker-entrypoint-initdb.d`.

Nếu bạn thấy `1`, cần kiểm tra volume có thực sự là volume cũ không, có ai đã chạy SQL thủ công hoặc project name đã đổi không. Không nên kết luận chỉ từ việc `up` in “Recreated”.

### Bước 11: Áp dụng migration một cách tường minh trên database cũ

Ta muốn thêm dữ liệu vào database đã tồn tại **mà không xóa volume**. Chạy one-off service `migrate`:

~~~bash
docker compose run --rm migrate
~~~

Lệnh này dùng client `psql`, secret được cấp cho service `migrate` và SQL tại `/migrations/001_post_init.sql`.

Kiểm tra:

~~~bash
docker compose exec db psql -U labapp -d labdb -c "SELECT event_key, note FROM demo.bootstrap_events ORDER BY event_key;"
~~~

Kỳ vọng có:

~~~text
 event_key |    note
-----------+------------
 migration | applied-v1
 seed      | seed-v1
~~~

Không có `late-init` vì script thêm vào **thư mục init** chưa tự chạy lại. Có `migration` vì ta **chủ động chạy** migration.

**Lưu ý:** script migration lab có `ON CONFLICT DO UPDATE` nên chạy lại lệnh `docker compose run --rm migrate` thường không tạo bản ghi trùng. Không suy rằng mọi SQL migration production đều idempotent; dùng version tracking và kiểm soát concurrent execution khi có nhiều phiên triển khai.

### Bước 12: Kiểm tra “đã có data” khác “đang dùng dữ liệu mới”

Ghi nhận tên volume:

~~~bash
docker volume ls
docker volume inspect image-init-lab_pg_data
~~~

Nếu đổi project name:

~~~bash
docker compose -p image_init_other config --volumes
~~~

đây mới chỉ là **phép xem tên logical volume** trong model; nếu chạy project `image_init_other`, named volume của project đó thường có tên vật lý khác và database có thể khởi tạo từ đầu. Vì vậy “SQL tự chạy lại sau `up`” đôi khi thực chất là **đang dùng volume mới**.

Không chạy thêm một project chỉ để quan sát nếu chưa kiểm tra host ports, volume name, external resources và chính sách dữ liệu.

### Bước 13: Reset **chỉ lab**, xem init script chạy ở volume mới

Đến đây file `initdb/03_late.sql` đã tồn tại nhưng không chạy trên volume cũ. Khi **chắc chắn có thể xóa tất cả dữ liệu lab**, thực hiện:

~~~bash
docker compose down --volumes
docker compose up -d
~~~

Nếu không có volume external hoặc mount host dữ liệu khác trong lab, Compose tạo named volume mới; PostgreSQL init lại và lần này có **ba script**:

~~~text
01_schema.sql
02_seed.sql
03_late.sql
~~~

Xác minh:

~~~bash
docker compose exec db psql -U labapp -d labdb -Atc   "SELECT event_key FROM demo.bootstrap_events ORDER BY event_key;"
~~~

Kết quả dự kiến:

~~~text
late-init
seed
~~~

Bản ghi `migration` **không có** trong cluster mới, vì file migration nằm trong `./migrations` và không được entrypoint tự quét. Nếu muốn có migration này, phải **chạy lại job một cách chủ động**:

~~~bash
docker compose run --rm migrate
~~~

Đó là bằng chứng trực tiếp cho khác biệt giữa **bootstrap theo image** và **migration theo quy trình ứng dụng**.

**Cảnh báo quan trọng:** `down --volumes` có thể xóa named volume `pg_data` và làm mất schema/dữ liệu đã ghi. Chỉ dùng trong lab có thể tái tạo; không dùng như thao tác sửa lỗi init hoặc nâng schema ở production.

### Bước 14: Dọn môi trường

Nếu muốn giữ PostgreSQL data để thực hành tiếp:

~~~bash
docker compose down
~~~

Nếu muốn hủy riêng dữ liệu lab, sau khi xác minh đúng Docker context, project name và volume:

~~~bash
docker compose down --volumes
~~~

File host `initdb/*.sql`, `migrations/*.sql` và `.private/db_password` **không tự bị `down -v` xóa**. Dữ liệu credential trên host cần được dọn/thu hồi theo chính sách riêng; không coi cleanup Docker volume là xử lý secret.

## 8. Những bẫy quan trọng khi đổi image hoặc tag

### 8.1. Đường dẫn data directory có thể thay đổi theo major version

Cùng tên `postgres` nhưng tag 17 và 18 có quy ước image/data mount cần đối chiếu. Nếu nâng tag mà giữ mount path không phù hợp, database có thể tạo cluster ở vị trí ngoài volume mong muốn hoặc không khởi động như dự kiến.

Không chỉ sửa:

~~~yaml
image: postgres:18
~~~

rồi giả định mọi thứ khác vẫn đúng. Hãy đọc **docs tag 18**, kế hoạch PostgreSQL upgrade, đường dẫn volume, backup/restore hoặc `pg_upgrade` và kiểm tra quyền file. **Đổi image tag không phải quy trình nâng phiên bản database tự động**.

### 8.2. File SQL được mount không có nghĩa sẽ được thực thi

Kiểm tra ba lớp:

1. File có **thật sự nằm trong container** đúng init path?
2. Image/tag có **hỗ trợ phần mở rộng** và quyền đọc file?
3. Data directory có đang ở trạng thái **được entrypoint coi là chưa init**?

Ngay cả khi cả ba đúng, script cũng có thể lỗi SQL hoặc thoát giữa chừng. Cần kiểm tra log và kết quả truy vấn.

### 8.3. Bind mount file SQL không thay thế volume database

Một file `./initdb/01_schema.sql` trên host có thể vẫn tồn tại qua mọi lần `down`; điều đó **không liên quan** đến việc dữ liệu PostgreSQL nằm ở `pg_data` hay bị xóa. Hai mount có vòng đời khác nhau:

- **Bind mount script:** chỉ là nguồn lệnh để seed khi init.
- **Named volume DB:** chứa cluster thực; quyết định dữ liệu sống qua create/recreate.

### 8.4. Không sử dụng init script để “migrate khi khởi động”

Nếu thêm cột `users.status` vào file `01_schema.sql` trong repository, những môi trường mới sẽ tạo bảng mới, nhưng các môi trường **đã có database** vẫn giữ schema cũ. Điều này dẫn đến lệch schema giữa dev, CI và production.

Hãy tạo **migration có version**, chạy trước ứng dụng cần schema đó và kiểm tra migration hoàn tất. Đừng chỉnh sửa file init của phiên bản cũ rồi giả định nó được chạy trên dữ liệu đang hoạt động.

## 9. Thiết kế migration riêng an toàn hơn cho production

Một luồng khởi động có thể là:

~~~mermaid
flowchart LR
    D["Database chạy/healthy"] --> M["Migration one-off"]
    M -->|Exit 0| A["API / worker"]
    M -->|Exit khác 0| F["Dừng deploy, điều tra"]
~~~

Ví dụ **mang tính sơ đồ**, không phải file thay thế lab:

~~~yaml
services:
  db:
    image: postgres:17-alpine
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -h 127.0.0.1 -U labapp -d labdb"]

  migrate:
    image: example/application-with-migrations:1.0
    command: ["./manage.py", "migrate"]
    depends_on:
      db:
        condition: service_healthy

  api:
    image: example/application-with-migrations:1.0
    depends_on:
      migrate:
        condition: service_completed_successfully
~~~

`example/application-with-migrations:1.0` là tên **minh họa**, không phải image có thể dùng ngay. Cơ chế `migrate` thực tế phụ thuộc ngôn ngữ, framework, công cụ quản lý schema, credentials và lịch triển khai.

Các điểm cần chuẩn bị:

- Migration chạy một lần theo kế hoạch, có **version tracking**, chống thực thi đồng thời không an toàn.
- Dùng tài khoản DB có quyền phù hợp; không dùng superuser của image chỉ vì tiện.
- Có backup/restore đã được kiểm thử trước thay đổi phá vỡ dữ liệu.
- Không đặt migration ở profile tùy chọn nếu API luôn phụ thuộc bắt buộc vào nó mà profile đó có thể bị lọc.
- Không in password/connection string nhạy cảm ra CI logs.
- Ứng dụng vẫn cần retry kết nối; healthcheck/depends_on không đảm bảo dependency không gián đoạn sau startup.
- Thiết kế rollback có thể cần migration tiến (forward-fix), không phải lúc nào cũng đảo ngược DDL được.
- Với dữ liệu lớn, xem xét lock, downtime, khả năng tương thích phiên bản cũ/mới và thời gian thực thi.

**Seed phát triển, migration và dữ liệu nghiệp vụ là ba phạm vi khác nhau.** Seed demo thường chỉ dành cho môi trường mới; migration phải làm việc trên database đã có dữ liệu; dữ liệu nghiệp vụ phải được bảo toàn dù container/image thay đổi.

## 10. Bảo mật khi khởi tạo database

### 10.1. Không hard-code credential thật vào Compose/SQL

Tránh:

~~~yaml
environment:
  POSTGRES_PASSWORD: "my-production-password"
~~~

Giá trị thật có thể xuất hiện trong Git, Compose config, container inspect hoặc log. Lab dùng:

~~~yaml
environment:
  POSTGRES_PASSWORD_FILE: /run/secrets/db_password
secrets:
  - db_password
~~~

Với `secrets.db_password.file` ở top-level, `db` và các service client được cấp secret theo nhu cầu.

Tuy nhiên, **Compose local file-backed secret không tự tạo kho mã hóa**. Bảo vệ file nguồn, quyền host, quyền quản trị Docker Engine và pipeline CI vẫn là việc phải làm.

### 10.2. Init SQL có thể chạy bằng quyền rất cao

Trong PostgreSQL image chính thức, SQL init thường được thực thi bằng `POSTGRES_USER`, một tài khoản có đặc quyền mạnh khi tạo cluster. Vì thế đừng đưa SQL không tin cậy từ người ngoài vào `/docker-entrypoint-initdb.d`.

Hãy review file seed/migration như **mã có quyền thay đổi dữ liệu và cấu trúc DB**. Mount chỉ đọc bảo vệ file source khỏi container ghi ngược, **không ngăn SQL bên trong thay đổi database**.

### 10.3. Đừng để dữ liệu test và production dùng chung volume

Project name, volume name và cấu hình `external:` quyết định nơi dữ liệu thực sự được lưu. Nếu dùng một volume named có `name:` cố định ở nhiều project, `down -v` của một project có thể gây nguy cơ cho môi trường khác.

Kiểm tra:

~~~bash
docker context show
docker compose ls --all
docker compose config --volumes
docker volume ls
docker volume inspect <TEN_VOLUME_THAT>
~~~

Chỉ thay placeholder bằng volume được xác minh. **Không xóa volume theo tên dự đoán**, không dùng prune phạm vi Engine để chữa một lỗi init.

### 10.4. Không log secrets hoặc dữ liệu nhạy cảm khi debug

`docker compose logs db` có thể chứa SQL được in ra, lỗi database và output shell script. Đừng để script `.sh` dùng `set -x` rồi in biến môi trường chứa password. Khi dùng `psql`, bật báo lỗi SQL nhưng tránh nhúng password vào `-c` hoặc tham số CLI.

Lỗi init nên được ghi nhận bằng tên file, mã lỗi, câu SQL **đã rà soát** hoặc trạng thái schema, không bằng cách in credential và toàn bộ data dump vào log công khai.

## 11. Khắc phục sự cố thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xác minh và xử lý |
| --- | --- | --- |
| Thêm `03_late.sql` rồi `up` nhưng không thấy bản ghi | Data directory đã có cluster; entrypoint bỏ qua init scripts | `docker compose logs db`, xem named volume và query; dùng migration cho DB cũ |
| `--force-recreate db` vẫn không chạy lại SQL | Chỉ recreate container; named volume được giữ | Kiểm tra `docker volume inspect` và `Mounts`; không xóa volume production |
| `down` rồi `up` dữ liệu seed vẫn còn | Named volume vẫn tồn tại | Hành vi mong đợi, không phải script được rerun |
| `down --volumes` làm mất bảng/dữ liệu | Volume DB đã bị xóa | Khôi phục backup nếu có; chỉ reset lab khi được phép |
| Init script chạy lần đầu rồi DB không start | SQL/shell script lỗi, quyền/định dạng file sai | Đọc entrypoint logs và lỗi thật; có thể partial init |
| Sửa SQL lỗi rồi restart, vẫn thiếu bảng | Data directory đã được tạo trước khi script lỗi | Không có resume tự động; migration sửa dữ liệu thật hoặc reset lab |
| File `.sql` không được thấy trong container | Bind mount sai nguồn/đích hoặc dùng nhầm thư mục Compose | Kiểm tra `docker compose config`, `inspect .Mounts` |
| File `.sql` có mặt nhưng không chạy ngay cả trên volume mới | Image không hỗ trợ init directory/extension hoặc entrypoint đã bị override | Xem docs của image/tag và `Entrypoint` thực |
| File shell bị permission denied | Quyền đọc/execute, shebang hoặc CRLF không phù hợp | Chỉnh quyền và line endings; đối chiếu quy tắc source/execute của image |
| `POSTGRES_DB` đổi nhưng DB mới không xuất hiện | Biến init không sửa cluster đã có | `CREATE DATABASE` hoặc migration/quy trình quản trị có kiểm soát |
| Đổi `POSTGRES_PASSWORD_FILE` nhưng client không đăng nhập | Secret đổi trên host không tự đổi password role trong DB đã có | Rotation DB bằng SQL an toàn, phối hợp secret/client |
| `pg_isready` healthy nhưng API báo thiếu bảng | Healthcheck không chứng minh schema seed đúng | Chạy kiểm chứng SQL; quản lý migration trước API |
| API lỗi lúc init dù DB container running | Chưa ready, điều kiện `depends_on` chỉ started | Dùng `service_healthy`, timeout/retry và kiểm tra schema nếu cần |
| Đổi PostgreSQL tag làm mount không đúng | Khác biệt PGDATA/volume layout giữa các major tag | Tra docs đúng tag; backup và kế hoạch nâng DB |
| `docker compose exec db psql` thất bại | Container chưa running, sai user/db hoặc quyền xác thực | `ps`, `logs`, `pg_isready`, `POSTGRES_*`, secret |
| Chạy migration hai lần gây duplicate key | SQL migration không idempotent/không có version tracking | Dùng migration tool, transaction và khóa chống chạy đồng thời |
| `verify` không chạy trong `up -d` mặc định | Service ở profile `test` | Target `docker compose run --rm verify` hoặc chọn profile |
| Script của MongoDB `.js` không dùng như `.sql` | Image MongoDB dùng JavaScript/`mongosh` | Dùng cú pháp JS và `MONGO_INITDB_DATABASE` theo docs |
| Seed Redis không chạy từ `initdb.d` | Redis image không có hook SQL tương đương mặc định | Dùng init job/redis-cli hoặc load snapshot phù hợp |
| CI báo thành công nhưng database có schema sai | Chỉ kiểm tra container healthy, không kiểm tra dữ liệu | Thêm service verify kiểm tra schema/seed và exit code |

### Trình tự chẩn đoán không phá hủy dữ liệu

~~~bash
# 1. Đúng Docker context/project và model?
docker context show
docker compose ls --all
docker compose config --quiet
docker compose config

# 2. DB đang chạy hay lỗi khởi tạo?
docker compose ps -a
docker compose logs --tail=100 db

# 3. Named volume nào đang có?
docker compose config --volumes
docker volume ls

# 4. DB có trả lời và đúng schema không?
docker compose exec db pg_isready -h 127.0.0.1 -U labapp -d labdb
docker compose exec db psql -U labapp -d labdb -c "SELECT event_key, note FROM demo.bootstrap_events ORDER BY event_key;"

# 5. One-off verifier có exit code thành công?
docker compose run --rm verify
~~~

Các lệnh ở bước 4/5 dùng đúng user, DB và bảng của **lab PostgreSQL**. Nếu truy vấn lỗi “relation does not exist”, đó có thể chính là triệu chứng **init chưa hoàn tất**, không nên chạy `down -v` ngay.

## 12. Checklist khi thiết kế bootstrap cho một database image mới

1. **Xác định image/tag** và đọc tài liệu entrypoint đúng phiên bản.
2. **Xác định data directory thật**, mount named volume/bind mount đúng path; lưu ý khác biệt khi nâng major version.
3. **Xác định điều kiện init**: file/dấu hiệu nào khiến image coi database đã tồn tại?
4. **Xác định init directory và định dạng file được hỗ trợ**; đừng suy từ PostgreSQL sang Redis/MongoDB.
5. **Đặt thứ tự script minh bạch** bằng prefix `01_`, `02_`; kiểm tra quyền, interpreter, line ending.
6. **Dùng credential demo/secret file phù hợp**, không hard-code mật khẩu thật.
7. **Kiểm thử trên data mới** và dùng query/assertion xác nhận schema/seed, không chỉ xem container running.
8. **Kiểm thử trên data đã có**: recreate/down/up không được ngẫu nhiên reset schema.
9. **Mô phỏng lỗi init** trong một lab riêng và xác định cách xử lý trạng thái partial.
10. **Tách migration khỏi init**, có version, idempotency/rollback và cơ chế chạy theo yêu cầu.
11. **Thiết kế healthcheck đúng mục tiêu**: database nhận kết nối chưa đồng nghĩa schema đã đúng.
12. **Kiểm tra project/volume trước cleanup**; chỉ dùng `down --volumes` khi được phép phá hủy dữ liệu.
13. **Giữ log và secrets an toàn**, không in token/password/SQL dữ liệu khách hàng.
14. **Ghi rõ bước restore** và trách nhiệm sở hữu dữ liệu cho dev/test/staging/production.

## 13. Tự kiểm tra kiến thức

**Câu 1.** Compose có tự hiểu và chạy mọi file ở `/docker-entrypoint-initdb.d` không?  
**Đáp án:** Không. Image entrypoint quyết định có hỗ trợ thư mục đó, loại file nào và chạy lúc nào.

**Câu 2.** Với `postgres:17-alpine`, tại sao `docker compose up -d --force-recreate db` có thể không chạy lại SQL?  
**Đáp án:** Container được tạo lại nhưng vẫn gắn named volume có PostgreSQL cluster đã khởi tạo.

**Câu 3.** `docker compose down` mặc định có xóa named volume PostgreSQL không?  
**Đáp án:** Không. Dữ liệu vẫn còn, nên init thường không chạy lại ở lần `up` kế tiếp.

**Câu 4.** Thêm `03_late.sql` sau lần init đầu có làm PostgreSQL tự chạy file mới khi restart không?  
**Đáp án:** Không. Phải dùng migration/thao tác SQL tường minh cho database đã có.

**Câu 5.** PostgreSQL script `02_seed.sql` lỗi sau khi `01_schema.sql` thành công. Restart có chắc tự chạy lại `02_seed.sql` không?  
**Đáp án:** Không. Data directory có thể đã nhận diện là initialized, nên entrypoint bỏ qua toàn bộ init scripts; cần kiểm tra partial state.

**Câu 6.** `pg_isready` trả thành công có chứng minh bảng `demo.bootstrap_events` đã được tạo và seed không?  
**Đáp án:** Không. Nó cho biết server chấp nhận kết nối; cần truy vấn kiểm tra schema và dữ liệu.

**Câu 7.** Thay `POSTGRES_DB` hoặc password secret rồi restart có tự tạo database mới/rotate password trên cluster cũ không?  
**Đáp án:** Không. Đó là các thông số phục vụ init; thay đổi trên DB đã tồn tại cần thao tác quản trị/migration phù hợp.

**Câu 8.** Có thể dùng file `.js` MongoDB như một script `.sql` PostgreSQL không?  
**Đáp án:** Không. MongoDB hỗ trợ JavaScript/`mongosh` theo entrypoint của chính image nó.

**Câu 9.** Redis official image có tự chạy `seed.sql` trong `/docker-entrypoint-initdb.d` như PostgreSQL không?  
**Đáp án:** Không nên giả định như vậy. Redis cần cơ chế seed riêng như `redis-cli`, job hoặc snapshot.

**Câu 10.** Khi nào dùng `service_completed_successfully` trong Compose?  
**Đáp án:** Khi dependent cần chờ một job một lần như migration hoàn thành thành công, theo mô hình được thiết kế đúng.

**Câu 11.** `POSTGRES_PASSWORD_FILE` có nghĩa Compose mã hóa file nguồn trên host không?  
**Đáp án:** Không. Đây là quy ước của image để đọc password từ file; vẫn phải bảo vệ file host/secret và quyền Docker Engine.

**Câu 12.** Vì sao lab cố ý dùng `postgres:17-alpine` thay vì một tag không ghim major version?  
**Đáp án:** Để gắn đường dẫn data mount vào ngữ nghĩa của tag cụ thể; quy ước lưu data/PGDATA có thể thay đổi giữa major versions.

**Câu 13.** `down --volumes` có phải cách nâng schema trên production an toàn không?  
**Đáp án:** Không. Nó có thể xóa database volume và toàn bộ dữ liệu; dùng migration có kiểm soát.

**Câu 14.** Trong lab, vì sao `docker compose run --rm migrate` thêm bản ghi `migration` lên data cũ?  
**Đáp án:** Vì đây là service client chạy SQL **theo yêu cầu**, không phụ thuộc điều kiện data directory mới của image PostgreSQL.

**Câu 15.** Khi sau `down -v` và `up` file `03_late.sql` được chạy, nó chứng minh điều gì?  
**Đáp án:** Với cluster mới, image lại vào nhánh init và xử lý các script hiện có; điều kiện là **trạng thái dữ liệu**, không phải thời gian file được tạo.

**Câu 16.** Nếu `config --quiet` hợp lệ, đã đủ khẳng định SQL init thành công không?  
**Đáp án:** Không. Lệnh kiểm tra mô hình Compose, không chạy database; phải đọc logs và truy vấn thực tế.

**Ghi nhớ:** **Script khởi tạo là hành vi của database image**, thường chỉ chạy khi data directory chưa có database. Named volume khiến dữ liệu được giữ qua restart/recreate/down bình thường; đổi SQL không làm init tự chạy lại. **Migration là quy trình riêng trên database đã tồn tại**, cần version, quyền, kiểm thử và backup.

## Tài liệu tham khảo

- Docker Official Image — [PostgreSQL: Initialization scripts](https://github.com/docker-library/docs/blob/master/postgres/README.md): `/docker-entrypoint-initdb.d`, SQL/shell, điều kiện data directory trống và rủi ro init lỗi giữa chừng.
- Docker Docs — [PostgreSQL guide: initialization and data persistence](https://docs.docker.com/guides/postgresql/): script init, mount, storage, lưu ý đường dẫn dữ liệu theo tag.
- Docker Official Image — [MySQL](https://github.com/docker-library/docs/blob/master/mysql/README.md): biến `MYSQL_*`, init script formats và chỉ khởi tạo instance mới.
- Docker Official Image — [MariaDB](https://github.com/docker-library/docs/blob/master/mariadb/README.md): biến `MARIADB_*`, entrypoint và thư mục init.
- Docker Official Image — [MongoDB](https://github.com/docker-library/docs/blob/master/mongo/README.md): `.js`, `.sh`, `MONGO_INITDB_DATABASE`, fresh instance.
- Docker Official Image — [Redis](https://hub.docker.com/_/redis): Redis configuration, persistence và entrypoint; không coi là SQL-init image.
- Docker Docs — [Control startup and shutdown order in Compose](https://docs.docker.com/compose/how-tos/startup-order/): `depends_on.condition: service_healthy`, thứ tự chạy.
- Docker Docs — [Compose Workload Specification](https://docs.docker.com/reference/compose-file/workload-spec/#depends_on): `service_completed_successfully` cho job migration.
- Docker Docs — [Use secrets in Docker Compose](https://docs.docker.com/compose/how-tos/use-secrets/): cấp credential theo service.
- Docker Docs — [`docker compose down`](https://docs.docker.com/reference/cli/docker/compose/down/) và [`docker volume ls`](https://docs.docker.com/reference/cli/docker/volume/ls/): vòng đời dữ liệu và xóa volume có kiểm soát.
