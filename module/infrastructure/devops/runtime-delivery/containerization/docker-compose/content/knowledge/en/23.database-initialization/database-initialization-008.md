# Thay đổi tài khoản hoặc cấu hình mà không nhầm với tái khởi tạo dữ liệu

Trong Docker Compose, đổi một dòng `POSTGRES_PASSWORD` hoặc `POSTGRES_USER` trong `compose.yaml` rồi chạy `docker compose up -d` **không có nghĩa PostgreSQL sẽ tự sửa mật khẩu hay tạo lại tài khoản trong database đang có dữ liệu**. Các biến của image PostgreSQL chính thức chủ yếu được dùng trong **lần khởi tạo cụm dữ liệu (database cluster) đầu tiên**. Khi thư mục dữ liệu đã chứa một cluster hợp lệ, lần start tiếp theo thường **bỏ qua khởi tạo**, bất kể container đã bị restart hay recreate.

Đây là một nguồn lỗi thường gặp: người vận hành thấy biến môi trường mới trong `docker compose config` hoặc `docker inspect`, nhưng ứng dụng vẫn đăng nhập bằng mật khẩu cũ; hoặc họ đổi `POSTGRES_DB`, không thấy database mới, rồi nghĩ phải xóa volume để “reset”. Xóa dữ liệu để áp dụng thay đổi tài khoản là giải pháp sai và có thể gây mất dữ liệu không thể phục hồi.

Bài thuộc chương **Cơ sở dữ liệu và khởi tạo** trong module **DEVOPS_DOCKER_COMPOSE**. Ta sẽ phân biệt **cấu hình bootstrap, trạng thái bền vững trong volume và cấu hình runtime**, thực hành đổi mật khẩu qua PostgreSQL thay vì qua biến khởi tạo, tạo thêm role với quyền tối thiểu, kiểm chứng thay đổi tham số server mà vẫn giữ bảng dữ liệu, và chuẩn bị quy trình an toàn cho stack nhiều container có service, network, volumes, biến môi trường, healthcheck và secrets.

> Phạm vi minh họa: image `postgres:16-alpine` chính thức, Docker Compose V2, môi trường phát triển/kiểm thử tích hợp. Những câu lệnh có mật khẩu mẫu chỉ dùng trong lab cô lập. Không áp dụng trực tiếp cho database production, không sao chép password thật vào YAML, shell history hoặc log CI.

## 1. Ba lớp thường bị nhầm khi quản trị database trong Compose

Một service database có ít nhất ba lớp trạng thái:

```text
           compose.yaml / .env / secrets
             │          │          │
             └────── cấu hình container ───────┐
                                              │
                    docker compose up -d       │
                              │               │
                              ▼               ▼
                      PostgreSQL container
                       entrypoint/startup
                              │
                  Kiểm tra PGDATA có cluster?
                        │              │
                       Chưa            Có
                        │              │
                        ▼              ▼
                 initdb + role/db      Bỏ qua initdb
                 + init scripts        và init scripts
                        │              │
                        └──────┬───────┘
                               ▼
                      Dùng cluster trong
                       named volume pgdata
                               │
                               ▼
                     PostgreSQL runtime:
                 roles, grants, DB, tables,
                   server parameters, logs
```

**Lớp 1 — cấu hình container:** `environment`, `env_file`, `command`, `volumes` và `secrets` do Compose dùng để tạo container. Các giá trị có thể thay đổi khi Compose áp dụng cấu hình mới và recreate container.

**Lớp 2 — trạng thái PostgreSQL bền vững:** role, mật khẩu được lưu dưới dạng verifier, database, bảng, dữ liệu, quyền truy cập và các tệp cấu hình trong data directory. Khi gắn một **named volume** đúng đường dẫn, trạng thái này vẫn tồn tại qua việc thay container.

**Lớp 3 — tham số đang hoạt động:** ví dụ `max_connections`, mức log, timeout, `pg_hba.conf`, cấu hình lấy từ dòng lệnh server hay từ tệp. Một số tham số thay được bằng reload/SQL; một số cần restart tiến trình PostgreSQL. Thay đổi runtime không đồng nghĩa xóa cluster.

| Bạn thay đổi gì? | Cơ chế đúng để có hiệu lực | Có cần init lại cluster không? |
| --- | --- | --- |
| Mật khẩu của role hiện có | `\password <role>` trong `psql` hoặc `ALTER ROLE` theo quy trình bảo mật | **Không** |
| Tên role, tạo role mới, quyền truy cập | `CREATE ROLE`, `ALTER ROLE`, `GRANT`/`REVOKE` | **Không** |
| Tạo database bổ sung | `CREATE DATABASE` và cấp quyền | **Không** |
| Biến `POSTGRES_PASSWORD` sau khi đã có PGDATA | Chỉ đổi env của container; **không tự đổi password database** | **Không**, và đổi env riêng là chưa đủ |
| Biến `POSTGRES_USER`, `POSTGRES_DB` sau lần init đầu | Không tự tạo/đổi role hoặc database cũ | **Không**, hãy dùng SQL |
| Log level, giới hạn connection, một số runtime parameters | Thay `postgres -c ...`, tệp cấu hình hoặc SQL; reload hay restart tùy tham số | **Không** |
| Locale/encoding của cluster, tham số `initdb` | Cần phân tích ràng buộc và có thể cần **cluster mới + migration/restore có kế hoạch** | Không được “reset” tùy tiện |
| Major version PostgreSQL | Theo quy trình nâng cấp tương thích như `pg_upgrade` hoặc dump/restore | Không chỉ sửa tag image rồi chạy |

## 2. Cách image PostgreSQL chính thức khởi tạo dữ liệu lần đầu

Ví dụ:

```yaml
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: postgres
      POSTGRES_PASSWORD: "lab-first-boot-1"
      POSTGRES_DB: appdb
    volumes:
      - pgdata:/var/lib/postgresql/data

volumes:
  pgdata:
```

Với image `postgres:16-alpine`, data directory mặc định tương ứng `/var/lib/postgresql/data`. Trên một named volume **mới, chưa có cluster**, entrypoint sẽ chuẩn bị PostgreSQL cluster, thiết lập role quản trị/database ban đầu theo các biến và thực thi các init scripts nếu có. Vai trò các biến:

- `POSTGRES_USER`: tên superuser được tạo lúc **bootstrap**; nếu bỏ qua thường là `postgres`. Không phải khai báo người dùng ứng dụng mới mỗi lần start.
- `POSTGRES_PASSWORD`: mật khẩu ban đầu cho role `POSTGRES_USER` khi cluster mới được tạo. Không phải bộ quản lý mật khẩu chạy liên tục.
- `POSTGRES_DB`: database ban đầu được tạo trong giai đoạn bootstrap (nếu bỏ qua, mặc định dựa trên `POSTGRES_USER`). Không phải danh sách database được đồng bộ mỗi lần recreate.
- `POSTGRES_INITDB_ARGS`: cờ cho `initdb`, chỉ có ý nghĩa với quá trình khởi tạo một cluster mới; có thể ảnh hưởng những thuộc tính không đổi đơn giản về sau.
- `POSTGRES_HOST_AUTH_METHOD`: ảnh hưởng cấu hình xác thực host ban đầu do entrypoint tạo; không nên đặt `trust` cho môi trường thật để bỏ qua mật khẩu.

Khi volume đã chứa cluster, entrypoint thông thường nhận ra và thông báo tương tự:

```text
PostgreSQL Database directory appears to contain a database; Skipping initialization
```

Nó **không** chạy lại `initdb`, không tạo lại database mặc định và không áp mật khẩu mới chỉ vì môi trường thay đổi. Bởi vậy:

```text
Lần đầu:   PGDATA trống → bootstrap → appdb + role + password ban đầu
Lần sau:   PGDATA có dữ liệu → start cluster hiện có → giữ trạng thái đã lưu
```

### Các tệp `/docker-entrypoint-initdb.d` cũng chỉ dành cho bootstrap

Image PostgreSQL chính thức có thể chạy các file `*.sql`, `*.sql.gz` và script shell được hỗ trợ trong thư mục `/docker-entrypoint-initdb.d/` **khi cluster lần đầu được khởi tạo**.

Ví dụ một mount cấu hình mẫu:

```yaml
services:
  db:
    image: postgres:16-alpine
    volumes:
      - pgdata:/var/lib/postgresql/data
      - ./init-sql:/docker-entrypoint-initdb.d:ro
```

Đây là **đoạn minh họa**, cần cung cấp đầy đủ environment, định nghĩa volume và thư mục `./init-sql` khi dùng trong project. Thêm file SQL mới vào `init-sql` sau khi volume đã chứa cluster **không làm file đó tự chạy ở lần `up` tiếp theo**. Với dữ liệu đã tồn tại, hãy dùng công cụ migration có version và cơ chế chạy có kiểm soát.

Nếu một init script lỗi khi bootstrap và entrypoint dừng giữa chừng, lần start sau có thể thấy data directory không còn trống rồi bỏ qua các script chưa chạy. Không khắc phục bằng cách xóa volume đang chứa dữ liệu; hãy kiểm tra log, trạng thái schema và đưa phần cần thiết thành migration có thể chạy lại an toàn.

## 3. Phân biệt Compose restart, recreate và “khởi tạo lại”

| Lệnh hoặc thao tác | Điều thường thay đổi | Điều **không tự xảy ra** |
| --- | --- | --- |
| `docker compose restart db` | Dừng rồi start container hiện có | Không nạp lại YAML/env/mount mới, không xóa named volume |
| `docker compose up -d db` | Đối chiếu cấu hình, có thể recreate nếu cần | Không xóa/khởi tạo lại database đã lưu trong volume |
| `docker compose up -d --force-recreate db` | Buộc tạo container mới theo cấu hình hiện tại | Không mặc định xóa named volume |
| `docker compose down` rồi `up -d` | Xóa/tạo container và project network | Không xóa named volume managed thông thường |
| `docker compose down --volumes` | Có thể xóa named volume managed và anonymous volumes | **Không phải** cách đổi password an toàn |
| Sửa `POSTGRES_PASSWORD` trong Compose | Chỉ làm thay đổi nguồn env cho container được recreate | **Không** sửa verifier của role đã lưu trong PostgreSQL |
| Sửa file dưới `/docker-entrypoint-initdb.d` | Thay đổi nguồn init scripts trên host | **Không** chạy lại script nếu cluster đã tồn tại |
| `ALTER ROLE` trong PostgreSQL | Thay metadata/credential của role trong database | Không tự sửa env/secret của ứng dụng client |

**Named volume** thường có tên thực gắn với Compose project, ví dụ project `db-lifecycle-lab` với volume logic `pgdata` sẽ dùng `db-lifecycle-lab_pgdata`. Nếu đổi `-p`, chạy qua Docker context khác, đổi tên volume hoặc đổi vị trí mount, bạn có thể thấy một cluster mới vì **đang dùng một nơi lưu khác**, không phải PostgreSQL “tự xóa dữ liệu”.

Muốn biết mình đang dùng volume nào, phải kiểm tra cả cấu hình hiệu lực và mount thực tế của container, không chỉ nhìn lệnh `docker compose ps`.

## 4. Phòng lab: đổi environment nhưng giữ nguyên cluster PostgreSQL

Lab này có hai service trong một project riêng:

- `db`: PostgreSQL 16, lưu dữ liệu vào named volume `pgdata`, không publish database ra host.
- `probe`: container chứa `psql` để thử kết nối **qua TCP từ service khác** trên cùng network. Nó không giữ dữ liệu PostgreSQL và không cần password ở environment.

Trong lab, chúng ta sẽ tạo bảng đánh dấu và role đọc, sửa mật khẩu của role quản trị, thay tham số log của PostgreSQL rồi chứng minh dữ liệu vẫn còn sau recreate. Tất cả password dạng `lab-*` chỉ là giá trị huấn luyện, **không dùng với dữ liệu thật**.

### Bước 1 — Tạo `compose.yaml`

Tạo một thư mục mới dành riêng cho bài học, lưu:

```yaml
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: postgres
      POSTGRES_PASSWORD: "lab-first-boot-1"
      POSTGRES_DB: appdb
    command: ["postgres", "-c", "log_min_messages=warning"]
    volumes:
      - pgdata:/var/lib/postgresql/data
    networks:
      - backend
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U postgres -d appdb"]
      interval: 5s
      timeout: 3s
      retries: 15
      start_period: 15s

  probe:
    image: postgres:16-alpine
    command: ["sh", "-c", "exec sleep 3600"]
    networks:
      - backend
    depends_on:
      db:
        condition: service_healthy

networks:
  backend: {}

volumes:
  pgdata: {}
```

Một số điểm cần hiểu trước khi chạy:

1. `postgres:16-alpine` là image cố định theo major version trong lab. Khi thay major version cho database thật phải làm kế hoạch nâng cấp riêng, **không chỉ tăng số tag**.
2. `pgdata` là **named volume**, không phải thư mục `./pgdata` trong project. Việc gắn vào `/var/lib/postgresql/data` khớp với data directory của PostgreSQL 16 image này.
3. `probe` dùng cùng image chỉ vì image có sẵn công cụ `psql`; command của nó là `sh -c exec sleep`, **không chạy database server** và không được cấp data volume.
4. Cả hai ở network `backend` nên `probe` có thể gọi hostname `db` và cổng container `5432`. Không cần `ports:` để làm việc này.
5. Healthcheck `pg_isready` kiểm tra PostgreSQL có đang nhận yêu cầu kết nối; **không chứng minh mật khẩu ứng dụng đúng, schema hợp lệ hay role có đủ GRANT**.
6. Không đưa password vào log ứng dụng hay chạy những lệnh `docker compose config` đầy đủ trong pipeline công khai. Lab có password minh họa; dự án thật nên cấp qua secret store.

### Bước 2 — Xem cấu hình và dựng stack

Từ thư mục chứa `compose.yaml`:

```bash
docker context show
docker compose version
docker compose -p db-lifecycle-lab -f compose.yaml config --quiet
docker compose -p db-lifecycle-lab -f compose.yaml up -d
docker compose -p db-lifecycle-lab -f compose.yaml ps
```

Kỳ vọng `db` được khởi tạo, sau đó đạt healthy; `probe` được khởi động sau healthcheck. Nếu image chưa có sẵn, Docker có thể phải pull. Nếu `db` không healthy, dùng:

```bash
docker compose -p db-lifecycle-lab -f compose.yaml ps -a
docker compose -p db-lifecycle-lab -f compose.yaml logs --tail=80 db
```

Với volume mới, log thường có dấu mốc của `initdb` và hoàn tất bootstrap. Log có thể chứa thông tin vận hành nhạy cảm; không công khai nguyên log của database thật.

### Bước 3 — Tạo dữ liệu sẽ được giữ qua recreate

Ở PostgreSQL trong container `db`, dùng `psql` qua Unix socket cho thao tác quản trị **của lab**. Với image này và cấu hình bootstrap mặc định, kết nối local qua socket thường có thể sử dụng mà không phải truyền password trên CLI. Nếu bạn đổi `pg_hba.conf` hoặc chính sách xác thực, phải dùng cách quản trị phù hợp với môi trường đó.

```bash
docker compose -p db-lifecycle-lab -f compose.yaml exec -T db \
  psql -U postgres -d appdb -v ON_ERROR_STOP=1 \
  -c 'CREATE TABLE IF NOT EXISTS public.lab_marker (id integer PRIMARY KEY, note text NOT NULL);'

docker compose -p db-lifecycle-lab -f compose.yaml exec -T db \
  psql -U postgres -d appdb -v ON_ERROR_STOP=1 \
  -c "INSERT INTO public.lab_marker (id,note) VALUES (1,'persisted') ON CONFLICT (id) DO UPDATE SET note=EXCLUDED.note;"

docker compose -p db-lifecycle-lab -f compose.yaml exec -T db \
  psql -U postgres -d appdb -c 'TABLE public.lab_marker;'
```

Kỳ vọng có bản ghi `id=1` với `note=persisted`. `ON CONFLICT` giúp phép ghi lặp lại trong cùng lab không tạo bản ghi trùng. Hãy nhìn kết quả SQL thật; exit code `0` của `up -d` không chứng minh đã ghi dữ liệu thành công.

Nếu đang dùng PowerShell, cú pháp xuống dòng `\` trong các khối `bash` không áp dụng nguyên vẹn; hãy đặt lệnh trên một dòng hoặc sử dụng cú pháp tiếp dòng của PowerShell. Các câu SQL vẫn có thể dùng như nội dung văn bản.

### Bước 4 — Xác minh credential ban đầu qua TCP từ `probe`

Chạy lệnh có prompt nhập mật khẩu (không ghi mật khẩu vào câu lệnh):

```bash
docker compose -p db-lifecycle-lab -f compose.yaml exec probe \
  psql -h db -p 5432 -U postgres -d appdb -W \
  -c 'SELECT current_user, current_database();'
```

Nhập password lab `lab-first-boot-1` tại prompt. Kỳ vọng kết nối thành công và trả `postgres`, `appdb`. Tùy terminal, password không hiển thị khi gõ.

**Vì sao phải có `-h db` và `-W`?** `-h db` buộc client kết nối **TCP tới service db**, mô phỏng cách app container gọi database. `-W` yêu cầu `psql` hỏi password. Nếu chỉ chạy `psql` qua Unix socket ngay trong container database, cấu hình local authentication có thể cho phép kết nối khác cách client bên ngoài xác thực, khiến bài kiểm tra password sai kết luận.

### Bước 5 — Chỉ đổi `POSTGRES_PASSWORD` trong Compose file

Trong `compose.yaml`, thay đúng dòng:

```yaml
POSTGRES_PASSWORD: "lab-first-boot-2"
```

Không đổi `volumes`, tên project, image hay `POSTGRES_DB`. Áp dụng thay đổi cho container `db` bằng recreate có kiểm soát:

```bash
docker compose -p db-lifecycle-lab -f compose.yaml config --quiet
docker compose -p db-lifecycle-lab -f compose.yaml \
  up -d --no-deps --force-recreate db
docker compose -p db-lifecycle-lab -f compose.yaml ps -a
docker compose -p db-lifecycle-lab -f compose.yaml logs --tail=50 db
```

**Kỳ vọng quan trọng:** entrypoint nhận ra data directory đã có cluster, nên **không chạy lại khởi tạo**. Bảng `lab_marker` vẫn còn và PostgreSQL **vẫn giữ mật khẩu thật của role `postgres` từ trước**.

Kiểm tra bảng:

```bash
docker compose -p db-lifecycle-lab -f compose.yaml exec -T db \
  psql -U postgres -d appdb -c 'TABLE public.lab_marker;'
```

Sau khi `db` sẵn sàng, chạy lại lệnh `psql -h db ... -W` ở bước 4 hai lần: nhập mật khẩu **mới chỉ có trong YAML** (`lab-first-boot-2`) sẽ **không được chấp nhận** trong điều kiện lab này, còn mật khẩu cũ (`lab-first-boot-1`) vẫn hợp lệ. Khi đánh giá một lần đăng nhập thất bại, xác nhận database đã healthy và bạn đang kết nối tới đúng service, để không nhầm `connection refused` với `password authentication failed`.

Đây là bằng chứng trực tiếp rằng **thay environment không đồng nghĩa thay account trong cluster**. `docker compose restart db` còn không áp dụng env mới; `--force-recreate` áp dụng env cho container nhưng **không thay trạng thái lưu trong volume**.

### Bước 6 — Đổi mật khẩu đúng cách ở PostgreSQL

Để đồng bộ mật khẩu PostgreSQL với giá trị test mới, mở `psql` tương tác trong container `db`:

```bash
docker compose -p db-lifecycle-lab -f compose.yaml exec db \
  psql -U postgres -d appdb
```

Tại prompt `psql`, gõ:

```psql
\password postgres
```

Nhập `lab-first-boot-2` hai lần khi được yêu cầu, rồi thoát:

```psql
\q
```

`\password` là **meta-command của psql** giúp đổi password của role thông qua tương tác thay vì đưa plaintext vào câu SQL nằm trong shell history/process arguments. Trong production, vẫn cần bảo vệ terminal, kênh kết nối, quyền role, audit và secret store; việc không echo password tại prompt không tự giải quyết mọi rủi ro.

Thử lại từ `probe` bằng TCP:

```bash
docker compose -p db-lifecycle-lab -f compose.yaml exec probe \
  psql -h db -p 5432 -U postgres -d appdb -W \
  -c 'SELECT current_user, current_database();'
```

Bây giờ nhập `lab-first-boot-2` sẽ thành công, còn password cũ phải bị từ chối với kết nối mới theo chính sách password authentication của lab. Database, bảng và bản ghi vẫn còn; không có thao tác `initdb` hoặc xóa volume nào.

**Không làm thao tác này trên superuser của database thật như một bước copy/paste.** Với hệ thống production, hãy lên lịch thay đổi credential, kiểm kê client sử dụng role, chuẩn bị secret mới, xử lý connection pool và có phương án khôi phục truy cập quản trị.

## 5. Tạo hoặc sửa tài khoản ứng dụng sau khi database đã có dữ liệu

### Đổi tên `POSTGRES_USER` không tạo role mới

Giả sử database ban đầu được khởi tạo với `POSTGRES_USER: postgres`. Sau đó bạn sửa:

```yaml
environment:
  POSTGRES_USER: app_user
```

Khi named volume đã có cluster, entrypoint **không chạy lại** lệnh tạo superuser để tạo `app_user`. Hơn nữa, sửa biến này còn có thể khiến healthcheck hoặc script vận hành đang giả định role `postgres` hoạt động sai, dù database server vẫn chạy. Không coi việc đổi biến này là một phương thức cấp tài khoản cho ứng dụng.

Thay vào đó, dùng SQL quản trị role. Một ví dụ nguyên tắc:

```sql
CREATE ROLE report_user LOGIN;
GRANT CONNECT ON DATABASE appdb TO report_user;
GRANT USAGE ON SCHEMA public TO report_user;
GRANT SELECT ON TABLE public.lab_marker TO report_user;
```

Đây là các câu lệnh **tạo role ít quyền cho bài lab**, không dùng quyền superuser cho mọi ứng dụng. Trước khi chạy, cần xác nhận role chưa tồn tại; `CREATE ROLE` sẽ lỗi nếu tên đã có. Với môi trường automation, dùng công cụ migration/provisioning có kiểm tra trạng thái và lịch sử thực thi, thay vì chạy SQL thủ công lặp lại không có kiểm soát.

### Bài thực hành tạo role đọc với mật khẩu riêng

Mở `psql` vào database `appdb` bằng role quản trị lab:

```bash
docker compose -p db-lifecycle-lab -f compose.yaml exec db \
  psql -U postgres -d appdb
```

Trong `psql`, thực thi:

```psql
CREATE ROLE report_user LOGIN;
\password report_user
GRANT CONNECT ON DATABASE appdb TO report_user;
GRANT USAGE ON SCHEMA public TO report_user;
GRANT SELECT ON TABLE public.lab_marker TO report_user;
\du
\q
```

`\password report_user` sẽ hỏi mật khẩu thử nghiệm do bạn tự chọn (khác với tài khoản superuser). Sau đó thử kết nối TCP từ `probe`:

```bash
docker compose -p db-lifecycle-lab -f compose.yaml exec probe \
  psql -h db -U report_user -d appdb -W \
  -c 'SELECT id, note FROM public.lab_marker;'
```

Kỳ vọng role đọc được bản ghi `persisted` nhưng không có quyền viết nếu bạn không cấp thêm quyền. Trên một database mới, các quyền mặc định có thể khác tùy version/chính sách của cluster; cần kiểm tra role thực sự bằng các câu SQL yêu cầu và rà soát `PUBLIC` grants nếu quan trọng cho bảo mật.

**Chú ý:** `GRANT SELECT ON TABLE public.lab_marker` chỉ áp dụng cho bảng hiện tại. Nếu ứng dụng cần đọc cả các bảng được tạo trong tương lai, phải thiết kế `ALTER DEFAULT PRIVILEGES` theo **role tạo bảng** và schema tương ứng, không mặc định một GRANT hiện tại tự lan sang mọi bảng sau này.

### Đổi mật khẩu role mà không tạo lại cluster

Nếu `report_user` đã tồn tại, không cần thay `POSTGRES_USER` hay tạo volume mới. Chạy `\password report_user` từ phiên `psql` có quyền thích hợp, sau đó cập nhật secret/client configuration của những ứng dụng đang dùng role đó và kiểm chứng kết nối mới.

Đổi password **không nhất thiết hủy các session đã xác thực đang mở**. Connection pool có thể tiếp tục dùng session hiện tại cho đến khi reconnect; vì vậy hãy kiểm thử cả **kết nối mới** và hành vi sau khi pool làm mới connection. Tránh đánh giá thành công chỉ vì một request cũ vẫn chạy qua một kết nối giữ lâu.

## 6. Thay `POSTGRES_DB`, tạo database mới hoặc thay cấu hình bootstrap

### Thay `POSTGRES_DB` không tự sinh database thứ hai

Giả sử bạn sửa `POSTGRES_DB: new_appdb` trong service `db` sau khi `appdb` đã có dữ liệu. Thay đổi đó không yêu cầu PostgreSQL tạo `new_appdb` trên volume đang tồn tại. Nếu ứng dụng chuyển URL sang `new_appdb` trước khi database được tạo, có thể gặp lỗi:

```text
FATAL:  database "new_appdb" does not exist
```

Nếu thật sự cần database mới, dùng SQL quản trị ở một phiên `psql` **kết nối tới database khác**, ví dụ:

```bash
docker compose -p db-lifecycle-lab -f compose.yaml exec -T db \
  psql -U postgres -d postgres \
  -c 'CREATE DATABASE new_appdb;'
```

Câu SQL này sẽ lỗi nếu database đã tồn tại; cần rà soát `\l` hoặc truy vấn catalog trước khi chạy lại. `CREATE DATABASE` tạo database **rỗng mới**, không tự di chuyển bảng/dữ liệu từ `appdb`. Nếu cần đổi tên, có `ALTER DATABASE ... RENAME TO ...` với điều kiện role, session và phụ thuộc; nếu cần di chuyển dữ liệu, phải lập kế hoạch migration/backup/restore riêng.

### Những thuộc tính initdb không đổi chỉ bằng environment

Một số thuộc tính cluster như encoding/locale và các lựa chọn khởi tạo dữ liệu được quyết định trong `initdb`. Thay `POSTGRES_INITDB_ARGS` khi cluster đã tồn tại không tự áp lại chúng vào các database đã có. Với thay đổi liên quan cấu trúc dữ liệu, collation, extension hoặc major version, phải xem khả năng hỗ trợ trực tiếp của PostgreSQL và lập kế hoạch nâng cấp/migration. **Không xóa PGDATA để mong “cấu hình mới tự áp”, vì đó chính là xóa cluster cũ.**

## 7. Đổi tham số runtime mà vẫn giữ nguyên dữ liệu

Khác với biến bootstrap, PostgreSQL có các **server parameters** được đọc khi server start hoặc reload. Trong lab, `command` của `db` là:

```yaml
command: ["postgres", "-c", "log_min_messages=warning"]
```

Kiểm tra giá trị đang hiệu lực bằng SQL:

```bash
docker compose -p db-lifecycle-lab -f compose.yaml exec -T db \
  psql -U postgres -d appdb -c 'SHOW log_min_messages;'
```

Sau đó, sửa `command` thành:

```yaml
command: ["postgres", "-c", "log_min_messages=notice"]
```

Áp dụng thay đổi bằng cách recreate riêng database trong lab:

```bash
docker compose -p db-lifecycle-lab -f compose.yaml config --quiet
docker compose -p db-lifecycle-lab -f compose.yaml \
  up -d --force-recreate --no-deps db
docker compose -p db-lifecycle-lab -f compose.yaml exec -T db \
  psql -U postgres -d appdb -c 'SHOW log_min_messages;'
docker compose -p db-lifecycle-lab -f compose.yaml exec -T db \
  psql -U postgres -d appdb -c 'TABLE public.lab_marker;'
```

Kỳ vọng `SHOW log_min_messages` đổi từ `warning` sang `notice`, nhưng bảng `lab_marker` và bản ghi `persisted` vẫn còn. Đây là **thay đổi cấu hình server qua lệnh khởi động**, không phải bootstrap lại database.

### Không phải mọi tham số đều có cùng cách áp dụng

PostgreSQL có nhiều nhóm ngữ nghĩa:

| Kiểu thay đổi | Ví dụ | Cách áp dụng cần cân nhắc |
| --- | --- | --- |
| Thiết lập trong một session | `SET statement_timeout = '5s';` | Áp dụng cho session hiện tại theo phạm vi SQL; không đổi global bootstrap. |
| Ghi mặc định theo role/database | `ALTER ROLE app_user SET ...` / `ALTER DATABASE ... SET ...` | Thường ảnh hưởng session mới hoặc khi session áp dụng lại setting theo ngữ nghĩa cụ thể. |
| Tham số reloadable trong file | Một số log settings, client authentication rules | Sửa nguồn rồi `SELECT pg_reload_conf();` hoặc gửi reload theo quy trình. |
| Tham số yêu cầu restart | Ví dụ `max_connections` | Cần restart PostgreSQL có kiểm soát; reload đơn thuần không đủ. |
| Cấu hình `postgres -c` từ Compose | Ví dụ `log_min_messages=notice` trong lab | Cần áp dụng thay đổi `command` tới container/server mới; `docker compose restart` không đọc lại YAML. |
| Tham số initdb/cluster storage | Locale/encoding hoặc cluster layout cụ thể | Không sửa bằng reload/restart đơn giản; cần đánh giá và migration riêng. |

Để xem một tham số do nguồn nào cung cấp và có cần restart không:

```sql
SELECT name, setting, context, source, pending_restart
FROM pg_settings
WHERE name IN ('log_min_messages', 'max_connections', 'statement_timeout')
ORDER BY name;
```

Trường `context` giúp phân biệt phạm vi áp dụng (`postmaster`, `sighup`, `user`, ...); `source` cho thấy giá trị đang lấy từ mặc định, file, command-line hay thiết lập khác. `pending_restart` cho biết có thay đổi cấu hình đang đợi restart trong những tình huống áp dụng. Xem **giá trị hiệu lực trong database**, không chỉ nhìn file `postgresql.conf` hoặc `docker compose config`.

`ALTER SYSTEM` có thể ghi tham số vào `postgresql.auto.conf` bên trong PGDATA; thay đổi này có thể tồn tại qua recreate vì data directory bền vững. Nhưng nếu cùng tham số được chỉ định bằng `postgres -c` trên command line, **giá trị command-line có ưu tiên**. Khi cấu hình không đổi như mong đợi, kiểm tra nguồn `pg_settings.source`, tệp config và command thực tế trước khi chỉnh sửa tiếp.

## 8. Xác minh volume và tránh lỗi “database mất” giả

Khi thấy app báo không có bảng hoặc role, đừng mặc định PostgreSQL đã tự xóa dữ liệu. Hãy xác minh có đang dùng **đúng volume và đúng cluster**:

```bash
docker context show
docker compose -p db-lifecycle-lab -f compose.yaml ps -a
docker volume inspect db-lifecycle-lab_pgdata
docker compose -p db-lifecycle-lab -f compose.yaml ps -q db
```

Lấy container ID thật ở lệnh cuối, rồi thay vào:

```bash
docker inspect CONTAINER_ID --format '{{json .Mounts}}'
```

Tìm mount có `Destination=/var/lib/postgresql/data` và `Name`/`Source` tương ứng với named volume `db-lifecycle-lab_pgdata`. `CONTAINER_ID` là placeholder, không chạy nguyên văn. Trên Docker Desktop, mountpoint do Docker Engine trả về có thể nằm bên trong VM; **không cần và không nên sửa trực tiếp thư mục dữ liệu nội bộ của daemon**.

Kiểm tra trạng thái SQL:

```bash
docker compose -p db-lifecycle-lab -f compose.yaml exec -T db \
  psql -U postgres -d appdb \
  -c 'SELECT current_database(), current_user;'

docker compose -p db-lifecycle-lab -f compose.yaml exec -T db \
  psql -U postgres -d appdb \
  -c 'TABLE public.lab_marker;'
```

Các trường hợp dễ gây ngộ nhận:

- **Đổi `-p`/project name:** `dev_pgdata` và `test_pgdata` là hai named volumes khác nhau theo cơ chế đặt tên mặc định.
- **Đổi volume source/name:** từ `pgdata:/var/lib/postgresql/data` sang `new_pgdata:/var/lib/postgresql/data` làm service nhìn một volume khác.
- **Đổi mount target hoặc `PGDATA`:** entrypoint có thể thấy một đường dẫn không có cluster và khởi tạo nơi mới. Dữ liệu cũ có thể còn nhưng không được mount/đọc ở đường dẫn mới.
- **Dùng Docker context/daemon khác:** cùng `compose.yaml` không tự di chuyển volume giữa laptop, Docker Desktop VM, remote Engine hoặc CI runner.
- **Đổi image major version:** data format có ràng buộc tương thích; không thể coi nâng image là cách chỉnh env thông thường.
- **Đổi database URL ở app:** app có thể kết nối tới database khác trên cùng server, dẫn tới thấy schema rỗng dù cluster cũ vẫn còn.

Nếu dữ liệu dường như mất, **dừng thao tác phá hủy và kiểm kê volume/backup** trước khi chạy lại các lệnh tạo mới. Không thử `docker volume prune` hoặc `down -v` để “sửa dữ liệu không hiện”.

## 9. Healthcheck, service phụ thuộc và xác thực thực tế

Trong Compose, database có thể được gắn healthcheck:

```yaml
healthcheck:
  test: ["CMD-SHELL", "pg_isready -U postgres -d appdb"]
  interval: 5s
  timeout: 3s
  retries: 15
```

`pg_isready` cho biết server có đang chấp nhận kết nối ở mức giao thức, **không** xác minh password mới, quyền role, có bảng/extension cần thiết hay schema đã migrate. Vì vậy `condition: service_healthy` cho phép một app start sau khi server sẵn sàng, nhưng app vẫn có thể gặp:

```text
FATAL:  password authentication failed for user "app_user"
FATAL:  database "appdb" does not exist
ERROR:  permission denied for table ...
ERROR:  relation "..." does not exist
```

Trong kiểm thử tích hợp, sau khi db healthy nên có **truy vấn thật với tài khoản và endpoint của app**, chẳng hạn từ `probe`:

```bash
docker compose -p db-lifecycle-lab -f compose.yaml exec probe \
  psql -h db -U report_user -d appdb -W \
  -v ON_ERROR_STOP=1 -c 'SELECT count(*) FROM public.lab_marker;'
```

Nếu câu này thành công, ta đã kiểm tra được DNS `db`, cổng container `5432`, xác thực role, quyền trên bảng và dữ liệu. Một app production còn cần kiểm tra migration version, transaction và các phụ thuộc khác; nên có retry/reconnect vì database có thể restart hoặc được recreate sau khi app đã chạy.

**Không đưa password vào healthcheck command**, shell history hoặc URI log. Nếu healthcheck thật sự cần xác thực, dùng role giới hạn quyền và cơ chế cấp credential bảo mật phù hợp; chú ý `docker inspect` có thể hiển thị lệnh healthcheck và output của nó.

## 10. Đổi credential trong stack nhiều service và quản lý secrets

### Không dùng biến bootstrap làm API xoay vòng mật khẩu

Image PostgreSQL hỗ trợ dạng file của một số biến bootstrap, ví dụ:

```yaml
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: postgres
      POSTGRES_DB: appdb
      POSTGRES_PASSWORD_FILE: /run/secrets/pg_admin_password
    secrets:
      - pg_admin_password
    volumes:
      - pgdata:/var/lib/postgresql/data

secrets:
  pg_admin_password:
    file: ./local-secrets/pg_admin_password

volumes:
  pgdata:
```

Đây là **mẫu lựa chọn cấp secret**, không phải file thực hành chính: thư mục/tệp `./local-secrets/pg_admin_password` phải được quản lý riêng, không commit vào Git và không đưa lên môi trường không an toàn. Với Docker Compose local, secrets có thể được cấp bằng file mount trên host, nên phải bảo vệ file nguồn; **không mặc định mọi secret đã được mã hóa at-rest chỉ vì được khai báo dưới `secrets:`**.

`POSTGRES_PASSWORD_FILE` giúp tránh đặt mật khẩu bootstrap trực tiếp vào biến env plaintext, nhưng sau khi cluster đã khởi tạo, **thay nội dung secret file không tự đổi password của role**. Cần thao tác SQL/role thích hợp và cập nhật credential của client. Đây là khác biệt giữa **cấp dữ liệu đầu vào** và **thay trạng thái database**.

### Quy trình thay credential khi đã có ứng dụng sử dụng

1. **Kiểm kê role và client:** app nào, worker nào, cron/job nào dùng role; quyền nào cần giữ; có connection pool, backup service hay monitoring phụ thuộc?
2. **Chuẩn bị credential mới trong secret store:** bảo vệ quyền đọc và cơ chế phân phối; không đưa mật khẩu vào Compose YAML hoặc lệnh CI hiển thị công khai.
3. **Thực hiện thay đổi role trong PostgreSQL:** dùng công cụ quản trị, `\password`/SQL được bảo vệ và cơ chế audit phù hợp.
4. **Cập nhật client configuration:** app dùng env/secret mới phải được reload/recreate hoặc restart kết nối theo cách ứng dụng hỗ trợ. `docker compose restart` không tự nạp thay đổi env trong YAML vào container cũ.
5. **Thử kết nối mới với đúng account:** kiểm tra auth, quyền, truy vấn thật và các service phụ thuộc; đừng chỉ dựa vào `pg_isready`.
6. **Theo dõi lỗi và thu hồi đường truy cập cũ:** đảm bảo không còn client phụ thuộc password/role cũ; tránh `DROP ROLE` vội khi còn object ownership hoặc session.

Nếu hệ thống yêu cầu rotation ít gián đoạn, cân nhắc **tạo role mới song song**, cấp quyền cần thiết, chuyển dần client, xác minh rồi mới thu hồi role cũ. Với role chung dùng bởi nhiều ứng dụng, đổi password một bước có thể gây sự cố cho những client chưa được cập nhật. Không tự thêm SUPERUSER cho role ứng dụng chỉ để giải quyết lỗi `permission denied`.

### Có nên dùng `ALTER ROLE ... PASSWORD 'plaintext'`?

PostgreSQL cho phép câu lệnh `ALTER ROLE ... PASSWORD ...`, nhưng password ở dạng literal có thể đi vào shell history, process arguments, SQL audit/log hoặc hệ thống giám sát lệnh. Khi thao tác tương tác với `psql`, ưu tiên `\password role_name` hoặc giải pháp credential-management được bảo vệ. Các ví dụ trong bài tránh nhúng mật khẩu thật vào câu SQL để hạn chế sao chép thói quen không an toàn sang production.

## 11. Giữ dữ liệu qua thay đổi image, cấu hình và môi trường CI

### Backup trước khi thay đổi có rủi ro

Trước nâng cấp lớn, đổi schema, chuyển volume hoặc thay quyền hàng loạt, cần có **bản backup và thử restore**. Ví dụ với PostgreSQL, `pg_dump` tạo bản dump logic ở mức database; dump/restore phải xem version công cụ, extension, quyền, kích thước dữ liệu, RPO/RTO và trạng thái các database/roles khác.

Một ví dụ minh họa xuất dữ liệu **không chứa password trong dòng lệnh** từ kết nối local của lab (Bash/Zsh/WSL2):

```bash
mkdir -p backups
docker compose -p db-lifecycle-lab -f compose.yaml exec -T db \
  pg_dump -U postgres -d appdb -Fc > backups/appdb.dump
```

Vì redirect `>` do **shell trên host** thực hiện, file `backups/appdb.dump` nằm trên máy chạy CLI. Trên PowerShell phiên bản cũ, redirect stdout của chương trình native có thể không bảo toàn byte nhị phân theo kỳ vọng; không sao chép nguyên lệnh này cho backup nhị phân nếu chưa xác minh đường truyền byte an toàn. Có thể dùng công cụ/bộ lưu trữ backup tương thích platform thay thế.

`pg_dump` một database không mặc định sao lưu toàn bộ cluster roles và global objects; cần chiến lược bổ sung (ví dụ công cụ phù hợp để lưu globals), thử restore sang môi trường khác và kiểm tra dữ liệu. Một bản dump chưa thử restore **không phải đảm bảo khôi phục**. Không đặt backup trong chính named volume đang có nguy cơ bị xóa mà không sao lưu ra ngoài.

### Ranh giới CI/test

Khi chạy CI, nên dùng project name riêng cho từng job và tạo dữ liệu đầu vào rõ ràng. **Named volume chỉ bền vững trong phạm vi Docker daemon/storage backend đang sử dụng**, không phải dữ liệu tự đồng bộ qua mọi runner. Đừng dựa vào việc một role/bảng được tạo thủ công trong laptop của developer để test trong CI thành công.

Đối với migration/seed, ưu tiên job chạy riêng có exit code và lịch sử migration, đợi database healthy, rồi test schema bằng client role thật. Các script dưới `docker-entrypoint-initdb.d` phù hợp bootstrap một cluster **mới**, nhưng không thay thế migration để cập nhật một database **đã có dữ liệu**. CI cần kiểm thử được **cả kịch bản database mới** và **kịch bản upgrade từ dữ liệu cũ** nếu phần mềm có yêu cầu nâng cấp.

## 12. Bảng chẩn đoán sự cố thường gặp

| Triệu chứng | Nguyên nhân có khả năng | Cách kiểm chứng và xử lý |
| --- | --- | --- |
| Sửa `POSTGRES_PASSWORD` nhưng app vẫn báo sai password | Biến chỉ áp dụng bootstrap; role trên volume giữ credential cũ | Thử TCP `psql -h db -W`, đổi password qua `\password`, cập nhật secret client và kết nối mới. |
| `docker compose config` hiện password mới nhưng PostgreSQL vẫn dùng cũ | Cấu hình container khác trạng thái role trong cluster | So sánh môi trường hiệu lực với kết quả xác thực thực tế; không xóa volume. |
| Sửa `POSTGRES_USER` rồi role mới không tồn tại | Entrypoint không tạo role lần nữa khi PGDATA đã có | Dùng `CREATE ROLE`/`ALTER ROLE`, cấp quyền và kiểm tra `\du`. |
| Sửa `POSTGRES_DB` nhưng database mới không xuất hiện | Không chạy lại bước tạo DB mặc định | `\l`/catalog, `CREATE DATABASE` hoặc migration/restore có kế hoạch. |
| Thêm `*.sql` vào `docker-entrypoint-initdb.d` nhưng không có tác dụng | Init scripts chỉ chạy khi cluster mới được tạo | Dùng migration riêng cho dữ liệu cũ, không xóa volume để ép chạy. |
| `pg_isready` báo healthy nhưng app đăng nhập thất bại | Healthcheck không kiểm tra password/quyền như app | Chạy truy vấn TCP với đúng user/database, xem auth và GRANT. |
| Đổi tham số `postgres -c` rồi `restart` không có hiệu lực | Restart giữ container command cũ | `docker compose up -d` để recreate theo command mới; `SHOW` và `pg_settings`. |
| Thay `postgresql.conf` nhưng `SHOW` không đổi | Tham số cần restart, không reload; hoặc bị command-line/`ALTER SYSTEM` ghi đè | Kiểm tra `pg_settings.context/source/pending_restart` và quy trình áp dụng. |
| Bảng “biến mất” sau đổi project name | Named volume mới theo prefix project | `docker volume inspect` và đối chiếu đúng `-p`; tìm volume cũ trước khi xóa. |
| Database trống sau sửa `PGDATA` hoặc mount target | Service đang khởi tạo tại đường dẫn khác | Kiểm tra `.Mounts`, `PGDATA`, volume cũ và log init; không ghi đè/xóa cluster cũ. |
| Đổi image từ PostgreSQL 16 sang major khác rồi container lỗi | Data directory chưa được nâng cấp theo quy trình tương thích | Phân tích đường nâng cấp, backup/restore/`pg_upgrade`; rollback có kế hoạch. |
| Role được tạo nhưng không SELECT được bảng | Chưa cấp `USAGE` schema hoặc quyền bảng | Kiểm tra `\du`, `\dp`, GRANT và chính sách default privileges. |
| Password mới hoạt động ở local socket nhưng thất bại từ app | Cách xác thực Unix socket/TCP khác, `pg_hba.conf` hoặc env client sai | Test từ container caller qua `-h db`, xem logs và pg_hba, không chỉ `exec db psql`. |
| Connection pool vẫn hoạt động dù password đã đổi | Session cũ còn sống, chưa reconnect | Tạo kết nối mới để xác thực; lên kế hoạch làm mới pool. |
| `down --volumes` xóa dữ liệu | Named volume managed bị xóa theo yêu cầu | Dừng các thao tác tiếp theo, tìm backup/restore; tránh lặp lại lệnh phá hủy. |

**Nguyên tắc debug:** đi từ `Docker context/project → config và volume mount thật → logs PostgreSQL → cluster/role/DB/table thực → kết nối TCP bằng tài khoản ứng dụng → runtime parameters`. Không coi mọi lỗi login hoặc schema là lý do cần “khởi tạo lại PostgreSQL”.

## 13. Checklist và câu hỏi tự kiểm tra

- [ ] Biết `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB` của image chính thức chủ yếu phục vụ **khởi tạo lần đầu** với PGDATA chưa có cluster.
- [ ] Phân biệt container được recreate với named volume bị xóa hoặc cluster được `initdb` lại.
- [ ] Hiểu `docker compose restart` không đọc lại thay đổi environment/mount/command trong YAML.
- [ ] Biết `up -d --force-recreate` áp dụng cấu hình container mới nhưng **không** tự đổi account hay password PostgreSQL đã lưu.
- [ ] Biết dùng `\password`, `CREATE ROLE`, `GRANT` và `CREATE DATABASE` đúng mục đích mà không xóa dữ liệu.
- [ ] Phân biệt healthcheck `pg_isready` với kiểm tra xác thực/quyền/query bằng `psql -h db`.
- [ ] Hiểu `/docker-entrypoint-initdb.d` chỉ dùng cho bootstrap cluster mới, không thay migration schema đã tồn tại.
- [ ] Biết kiểm tra `postgresql.conf`, tham số `-c`, `pg_settings.source`, `context` và `pending_restart` trước khi chọn reload/restart.
- [ ] Xác minh đúng project name, named volume, mount destination và PGDATA khi thấy database tưởng như bị mất.
- [ ] Không đưa credential thật vào YAML, SQL history, URL/log hoặc output `docker compose config` không bảo vệ.
- [ ] Có kế hoạch rotation role/secrets với client, connection pool và downtime phù hợp; không dùng superuser cho mọi app.
- [ ] Không dùng `down --volumes`, `docker volume rm` hoặc prune toàn daemon để giải quyết một thay đổi credential.
- [ ] Có backup và thử restore trước khi nâng major version, chuyển cluster hoặc migration phá vỡ tương thích.

**Câu hỏi 1:** Database đã lưu dữ liệu trên `pgdata`. Bạn sửa `POSTGRES_PASSWORD` và dùng `up -d --force-recreate db`. Password của role có tự đổi không? **Không.** Container nhận env mới nhưng entrypoint không chạy lại giai đoạn khởi tạo cluster trên PGDATA có dữ liệu. Phải đổi password bằng cơ chế PostgreSQL và cập nhật client.

**Câu hỏi 2:** Có thể đổi `POSTGRES_USER` từ `postgres` sang `app_user` để tạo account mới trên database đang chạy không? **Không.** Dùng `CREATE ROLE app_user LOGIN`, đặt mật khẩu theo kênh an toàn và cấp GRANT theo nhu cầu; tránh cấp superuser không cần thiết.

**Câu hỏi 3:** Thêm file SQL vào `/docker-entrypoint-initdb.d` rồi `docker compose restart db`. Script có chạy lại không? **Không** trên cluster đã được khởi tạo. Dùng migration được kiểm soát nếu cần thay dữ liệu/schema hiện có.

**Câu hỏi 4:** Bạn đổi `command: ["postgres", "-c", "log_min_messages=notice"]` và recreate `db` nhưng bảng `lab_marker` vẫn còn. Có bất thường không? **Không.** Runtime server parameter đổi khi container mới start, còn dữ liệu bảng nằm trong named volume nên được giữ.

**Câu hỏi 5:** `pg_isready` báo healthy nhưng app không SELECT được bảng. Database có lỗi khởi tạo không? **Chưa đủ bằng chứng.** Cần kết nối bằng đúng role/DB và kiểm tra GRANT, schema/migration và credential; healthcheck mức chấp nhận kết nối không xác nhận quyền truy vấn.

**Câu hỏi 6:** Vì sao sau đổi `-p` từ `dev` sang `test`, service giống hệt nhưng không thấy dữ liệu? **Thông thường hai project dùng hai named volume khác nhau.** Xem tên volume thật và Docker context; không xóa volume cũ khi chưa xác minh.

**Câu hỏi 7:** Mật khẩu đã được cập nhật qua `\password`, nhưng một số kết nối cũ vẫn hoạt động. Có phải thao tác đổi mật khẩu thất bại? **Không nhất thiết.** Các session đã xác thực có thể tiếp tục tồn tại; kiểm tra bằng **kết nối TCP mới**, phối hợp làm mới connection pool và xác minh client đã dùng credential mới.

**Kết luận:** Trong Docker Compose, **bootstrap lần đầu, thay cấu hình container và thay trạng thái database là ba việc khác nhau**. `POSTGRES_*` giúp tạo cluster ban đầu; named volume giữ role, password, database và bảng qua recreate; còn thay tài khoản/quyền phải dùng các thao tác PostgreSQL được kiểm soát, và thay tham số runtime phải áp dụng bằng reload/restart phù hợp. Hãy xác minh từ client thật và dữ liệu thật, quản lý secrets/backup, và tuyệt đối không xóa volume chỉ vì muốn đổi một credential hoặc thông số cấu hình.
