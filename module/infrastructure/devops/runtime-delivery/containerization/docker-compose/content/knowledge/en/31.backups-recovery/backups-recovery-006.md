# Đối chiếu phiên bản image với định dạng dữ liệu được khôi phục

Một bản sao lưu dữ liệu chỉ hữu ích khi hệ thống **đọc được và phục vụ đúng dữ liệu sau khi khôi phục**. Với Docker Compose, điều đó đòi hỏi đối chiếu ít nhất hai thứ thường bị nhầm với nhau: **phiên bản phần mềm nằm trong container image** và **định dạng dữ liệu được lưu trong backup hoặc named volume**. Ví dụ, đổi `image: postgres:16-alpine` thành `postgres:17-alpine` rồi chạy `docker compose up -d` **không** tự chuyển một PostgreSQL data directory phiên bản 16 thành định dạng phiên bản 17. Container mới có thể từ chối khởi động vì dữ liệu trên disk thuộc major version khác.

Chiều ngược lại cũng có bẫy: bạn lưu một bản dump logic bằng `pg_dump -Fc`, sau đó dùng `pg_restore` quá cũ để đọc archive mới, hoặc khôi phục SQL có extension/collation không tương thích trên image khác. Cả hai trường hợp đều có thể xảy ra dù Compose file hợp lệ, image pull thành công, volume mount đúng và database container có lúc ở trạng thái `running`.

Bài thuộc chương **Sao lưu và phục hồi** của module **DEVOPS_DOCKER_COMPOSE**. Bạn sẽ học cách **ghi nhận phiên bản thực của image, server, client backup tool và định dạng dữ liệu**, chọn chiến lược restore phù hợp, kiểm tra dữ liệu bằng SQL thay vì chỉ nhìn healthcheck, và dùng Compose để dựng **hai project độc lập** phục vụ thử khôi phục an toàn. Mục tiêu phù hợp với việc dựng stack phát triển/kiểm thử tích hợp có thể tái tạo gồm service, network, named volume, environment, secret và healthcheck.

> **Nguyên tắc an toàn:** Lab dùng hai database hoàn toàn dành cho thử nghiệm và không đụng dữ liệu production. Không đổi major image trên **volume PostgreSQL thật**, không dùng `down --volumes` để chữa lỗi phiên bản, không sao chép thư mục PGDATA đang hoạt động bằng `cp`/`tar` rồi coi đó là backup hợp lệ. Các lệnh minh họa là tài liệu hướng dẫn, **chưa được chạy Docker runtime trong STEP 4**.

## 1. Ba lớp phiên bản phải khớp về mặt ngữ nghĩa

Trong một Compose stack, `image` chỉ mô tả nguồn phần mềm dùng để tạo container, còn named volume giữ dữ liệu **ngoài vòng đời writable layer của container**.

```text
                 compose.yaml
               image: postgres:16-alpine
                        │
                  Docker Engine
                        ▼
           ┌────────────────────────┐
           │ container PostgreSQL    │
           │ server binary 16.x      │
           │ pg_dump / pg_restore    │
           └────────────┬───────────┘
                        │ đọc/ghi PGDATA
                        ▼
           ┌────────────────────────┐
           │ named volume pgdata    │
           │ PG_VERSION = 16        │
           │ data files + WAL       │
           └────────────────────────┘

               Backup độc lập:
           pg_dump -Fc → archive file
                           │
                pg_restore tương thích
                           ▼
                    DB đích mới
```

Ba lớp cần ghi nhận riêng:

1. **Image và runtime:** tên/tag image, image ID/digest nếu có, hệ điều hành/architecture, bản PostgreSQL server và các extension thực được cài.
2. **Dữ liệu vật lý:** PGDATA trong named volume hoặc physical base backup, major version qua `PG_VERSION` và metadata control/WAL phù hợp.
3. **Dữ liệu logic:** file SQL hoặc archive `pg_dump`, định dạng archive, phiên bản `pg_dump` đã tạo, phiên bản `pg_restore` dùng để đọc, và SQL/extension/role/collation cần có ở đích.

**Đổi image không tự chuyển đổi dữ liệu.** Compose có thể recreate container từ image mới nhưng tiếp tục mount **cùng volume**. Nếu major PostgreSQL thay đổi, server mới thường từ chối đọc cluster cũ; việc sửa `PG_VERSION` bằng tay cũng **không** biến đổi hệ thống file nội bộ, catalog, WAL hay cấu trúc index.

### Câu hỏi cần trả lời trước mọi lần restore

| Câu hỏi | Bằng chứng phải có | Tại sao quan trọng? |
| --- | --- | --- |
| Image đang chạy thật là gì? | `docker inspect` container, image ID và tag/digest đã ghi nhận | File YAML có thể đã sửa nhưng container chưa recreate |
| Server PostgreSQL thực là phiên bản nào? | `SHOW server_version`, `SHOW server_version_num` | Tag image không thay câu trả lời từ server đang chạy |
| Volume có định dạng major nào? | `PGDATA/PG_VERSION`, metadata PostgreSQL | Image major mới không đọc được tự động major data cũ |
| Backup thuộc loại gì? | Physical base backup/PGDATA hay logical SQL/custom archive | Quy tắc tương thích và cách restore khác nhau hoàn toàn |
| Ai đã tạo dump logic? | `pg_dump --version`, archive header | Client backup quá cũ không phù hợp với server mới |
| Công cụ đọc archive là bản nào? | `pg_restore --version`, thử `--list` | Công cụ cũ có thể không hiểu archive do bản mới tạo |
| DB đích đã có dữ liệu chưa? | Inventory/project/volume/schema và phê duyệt ghi | Restore có thể tạo, ghi đè hoặc xóa object |
| Đích có role, extension, locale phù hợp không? | Catalog/configuration của server đích | Restore đúng file vẫn có thể fail hoặc thay đổi semantics |

## 2. Phân biệt tag image, image digest, server version và PG_VERSION

### Image tag là tên tham chiếu, không phải bằng chứng phiên bản đủ mạnh

Ví dụ:

```yaml
services:
  db:
    image: postgres:16-alpine
```

`postgres:16-alpine` nói bạn muốn dòng PostgreSQL **major 16** trên một biến thể Alpine, nhưng tag này có thể được cập nhật theo thời gian để trỏ đến bản minor mới hoặc base image mới. Hai người pull cùng tag ở hai thời điểm có thể có **image ID/digest khác nhau**. Tag `latest` hoặc `postgres:alpine` còn dễ thay đổi major hơn, không thích hợp làm căn cứ phục hồi một volume có dữ liệu bền vững.

Trong môi trường cần khả năng tái tạo nghiêm ngặt, dùng tag có chính sách nâng cấp rõ ràng và có thể **pin image digest**, đồng thời lưu manifest/release record được phê duyệt. Pin digest giúp tái lập artifact image, nhưng **không tự chứng minh** extension tương thích hoặc dữ liệu đã restore chính xác.

### Bốn cách nhìn một phiên bản cụ thể

```bash
# (1) Image container được tạo từ gì? Lấy ID thực từ ps -q db.
docker compose -p restore-src -f compose.yaml ps -q db

# Thay CONTAINER_ID bằng giá trị đã đọc; không chạy chữ placeholder.
docker inspect CONTAINER_ID \
  --format 'configured={{.Config.Image}} image_id={{.Image}}'

# (2) Image trong daemon có metadata gì?
docker image inspect postgres:16-alpine \
  --format 'os={{.Os}} arch={{.Architecture}} digests={{json .RepoDigests}}'

# (3) Phiên bản binary trong container thật
docker compose -p restore-src -f compose.yaml exec -T db \
  postgres --version

# (4) Phiên bản server trả qua SQL
docker compose -p restore-src -f compose.yaml exec -T db \
  psql -U lab_admin -d appdb \
  -c 'SHOW server_version;'
```

`docker inspect .Config.Image` cho biết tên image được lưu khi tạo container; `.Image` là image ID cụ thể. `RepoDigests` có thể rỗng với image build local hoặc khi metadata không có sẵn, nên không được bịa một digest. `ServerVersion` của Docker Engine từ `docker info` **không phải** phiên bản PostgreSQL trong container.

Muốn biết dữ liệu vật lý trong cluster hiện có:

```bash
docker compose -p restore-src -f compose.yaml exec -T db \
  cat /var/lib/postgresql/data/PG_VERSION
```

Với PostgreSQL 16 mới khởi tạo và mount target đúng như lab bên dưới, kỳ vọng nội dung:

```text
16
```

**Cực kỳ quan trọng:** `PG_VERSION` chỉ là một dấu hiệu nhận biết major data format, **không phải công cụ chuyển đổi version**. Không mở file và sửa `16` thành `17` để “sửa lỗi”. Một restore đáng tin phải làm đúng phương pháp database hỗ trợ.

## 3. Hai nhóm backup có quy tắc tương thích hoàn toàn khác nhau

| Thuộc tính | Physical backup / PGDATA / WAL | Logical backup qua `pg_dump` |
| --- | --- | --- |
| Nội dung | Tệp nội bộ của cluster, catalog, WAL theo phương pháp snapshot/base backup | Schema, data, SQL/database objects được dump |
| Bản chất định dạng | Gắn chặt với PostgreSQL major và môi trường vật lý | Biểu diễn ở mức SQL/archive, dùng cho restore/migration logic |
| Công cụ thường dùng | `pg_basebackup`, PITR/WAL archive, snapshot storage **nhất quán** | `pg_dump`, `pg_dumpall`, `pg_restore`, `psql` |
| Cách phục hồi | Tạo/khôi phục data directory cho binary tương thích, replay WAL khi cần | Tạo DB đích rồi chạy SQL hoặc `pg_restore` để xây lại object |
| Đổi major PostgreSQL | **Không** chỉ gắn PGDATA cũ vào image mới | Thường là một chiến lược chuyển major lên phiên bản mới, cần kiểm tra SQL/extension |
| Tính nhất quán khi server đang chạy | Phải dùng phương pháp backup/snapshot PostgreSQL hỗ trợ | `pg_dump` tạo snapshot logic nhất quán trong phạm vi DB được dump |
| Roles / tablespaces toàn cluster | Có thể thuộc physical cluster | Một file `pg_dump` của DB **không tự bao gồm toàn bộ global roles/tablespaces** |
| Backup chọn một schema | Không phù hợp để trích schema riêng | Có thể dùng `pg_dump -n lab_data`, với lưu ý dependency ngoài schema |
| Xem trước nội dung | Công cụ PostgreSQL/backup metadata | `pg_restore --list` cho custom/tar/directory archive |
| Khôi phục thử an toàn | Dùng cluster/volume/host test cô lập | Dùng database mới, project/volume riêng và xác minh SQL |

### Physical: tương thích major và yêu cầu nhất quán nghiêm ngặt

Đường dẫn `/var/lib/postgresql/data` trong official image PostgreSQL 16 chứa cluster vật lý. Nếu backup là một bản physical hợp lệ của PostgreSQL 16, khôi phục thường cần binary PostgreSQL 16 tương thích, đủ thành phần WAL và điều kiện platform/filesystem/extension phù hợp. Bản minor mới **trong cùng major** thường là hướng cập nhật được PostgreSQL hỗ trợ, nhưng vẫn cần xem release notes và kiểm thử; không xem việc downgrade minor hoặc đổi libc/architecture tùy tiện là an toàn.

**Không** chạy một lệnh `tar -czf data.tar.gz /var/lib/postgresql/data` trên **database đang hoạt động** và coi đó là physical backup nhất quán. Copy các file trong nhiều thời điểm khác nhau có thể tạo ảnh dữ liệu không phục hồi được. Hãy dùng `pg_basebackup`, WAL archiving/PITR, backup tool PostgreSQL chuyên dụng hoặc snapshot có quy trình nhất quán được database hỗ trợ. Một lần `docker compose stop db` cho phép thao tác cold copy nếu thực sự đã dừng sạch và quy trình được phê duyệt, nhưng vẫn cần xử lý quyền sở hữu, metadata, WAL và xác minh restore.

### Logical: tương thích tool và SQL/DDL mới là trọng tâm

Một bản `pg_dump -Fc` là **custom archive**, không phải thư mục PGDATA. `pg_restore` đọc archive rồi phát SQL hoặc kết nối đến server để tạo lại object/data. Theo hướng nâng cấp thông thường, logical dump từ server cũ có thể được restore trên server mới hơn; **không được mặc định hỗ trợ chiều ngược từ server mới xuống server cũ**.

Quy tắc quan trọng: `pg_dump` **không thể dump một server có major mới hơn chính nó**. Vì vậy dùng `pg_dump` cùng major hoặc mới hơn server nguồn theo ma trận được PostgreSQL hỗ trợ. Với `pg_restore`, phiên bản tool phải hiểu định dạng archive do bản `pg_dump` đã tạo; tool quá cũ có thể báo `unsupported version in file header`.

Ngay cả khi tool đọc archive thành công, câu SQL có thể phụ thuộc vào **extension version, role, collation, encoding, privileges, kiểu dữ liệu, object ngoài schema hoặc tính năng PostgreSQL**. Do đó, `pg_restore --list` thành công **chưa phải** bằng chứng restore thành công.

## 4. Ma trận quyết định image–backup–restore

| Nguồn dữ liệu | Đích / công cụ | Đánh giá ban đầu | Hành động an toàn |
| --- | --- | --- | --- |
| PGDATA major `16` | Image PostgreSQL `16.x` tương thích | Cùng major, thường là đường in-place phù hợp | Xem release notes, backup, test trên clone trước khi đổi minor |
| PGDATA major `16` | Image PostgreSQL `17.x` mount **cùng volume** | **Không tương thích trực tiếp** | Giữ nguyên volume 16, dùng `pg_upgrade` theo runbook hoặc logical dump → DB 17 **mới** |
| PGDATA major `17` | Image PostgreSQL `16.x` | **Không hỗ trợ đọc trực tiếp** | Khôi phục bằng backup đúng major hoặc kế hoạch rollback thích hợp |
| Custom archive do `pg_dump 16` tạo | `pg_restore 16` → server 16 | Lộ trình lab đơn giản | Restore vào DB mới, assert schema/data/permissions |
| Custom archive do `pg_dump 16` tạo | `pg_restore 17` → server 17 | Hướng nâng major có thể áp dụng | Kiểm tra extension, DDL, locale, integration test |
| Custom archive do `pg_dump 17` tạo | `pg_restore 16` | Tool cũ có thể không đọc archive hoặc SQL không tương thích | Không coi đây là rollback; dùng backup/phương án chuyển đổi được hỗ trợ |
| Server nguồn major 17 | `pg_dump 16` | Client backup **quá cũ** | Dùng `pg_dump 17` hoặc client mới hơn được hỗ trợ |
| Dump SQL plain text | `psql` vào server khác major | Không có rào cản archive header nhưng vẫn có rủi ro SQL | Review DDL/extensions, thử trên DB mới và kiểm chứng kết quả |
| Bản backup PostgreSQL logical | Image MySQL/MariaDB | **Khác hệ database/định dạng** | Cần giải pháp migration chuyên biệt, không đổi image trực tiếp |

Bảng trên thể hiện **chiều tương thích điển hình**, không phải tuyên bố mọi cặp minor/platform/extension sẽ chạy được. Một quy trình nâng cấp đáng tin phải có **bảng tương thích của sản phẩm và extension đang sử dụng**, release notes, kế hoạch thử restore và rollback.

### Ba cặp khái niệm rất dễ nhầm

1. **Phiên bản image tag ≠ phiên bản server đang chạy.** `compose.yaml` sửa rồi nhưng container chưa recreate vẫn có thể chạy binary cũ.
2. **Có một named volume ≠ có một physical backup hợp lệ.** Named volume đang được dùng chỉ là nơi dữ liệu sống; cần bản sao nhất quán và nằm ngoài miền lỗi nếu muốn khôi phục khi mất host.
3. **Archive đọc được ≠ ứng dụng dùng đúng dữ liệu.** Restore có thể thành công về mặt lệnh nhưng thiếu role, extension, index, collation phù hợp, hoặc client đang kết nối nhầm DB/project.

## 5. Lab an toàn: hai Compose project và hai volume độc lập

Chúng ta sẽ dùng **một Compose file** để dựng hai PostgreSQL 16 cluster **riêng biệt trên Docker Engine test**, sau đó dùng stream dump ở máy chạy CLI để chuyển dữ liệu từ source sang target:

```text
                       Máy chạy Docker CLI
                    backups/lab_data.dump
                       ▲             │
                pg_dump -Fc          │ pg_restore
                       │             ▼
   ┌────────────────────┐      ┌────────────────────┐
   │ project restore-src│      │ project restore-dst│
   │ db: PostgreSQL 16  │      │ db: PostgreSQL 16  │
   │ pgdata (nguồn)     │      │ pgdata (đích mới)  │
   │ isolated network   │      │ isolated network   │
   └────────────────────┘      └────────────────────┘

  Không dùng chung volume; không publish host port.
  Source không bị ghi đè trong quá trình thử restore.
```

**Điều kiện chạy lab:** Docker Compose V2/Engine ở môi trường dành riêng cho học hoặc QA; có thể pull `postgres:16-alpine`; shell Bash/Zsh/WSL2 để giữ nguyên byte của file backup nhị phân khi dùng redirection; có đủ dung lượng tạo hai named volume. Trên Windows PowerShell 5.1, redirection output của chương trình native **có thể làm thay đổi byte nhị phân**; dùng Bash/WSL2 hoặc cơ chế stream binary an toàn của nền tảng thay vì sao chép nguyên các lệnh `>`/`<` ở đây.

### 5.1. Cấu trúc file thực hành

```text
image-restore-lab/
├── compose.yaml
├── backups/
│   ├── lab_data.dump          # xuất hiện sau pg_dump
│   └── lab_data.dump.sha256   # xuất hiện sau kiểm tra checksum
└── secrets/
    └── db_password.txt
```

Từ thư mục lab mới, với Bash/Zsh/WSL2:

```bash
mkdir -p backups secrets
printf 'restore-lab-password-only\n' > secrets/db_password.txt
```

**Không commit** password thật hoặc backup chứa dữ liệu thật vào Git. Trong lab, chuỗi mật khẩu cố định này chỉ là ví dụ học tập. Với backup production cần phân loại dữ liệu, mã hóa, giới hạn quyền đọc, retention và kiểm soát bản sao ngoài host.

### 5.2. Viết `compose.yaml` hoàn chỉnh

```yaml
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: lab_admin
      POSTGRES_DB: appdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - pgdata:/var/lib/postgresql/data
    networks:
      - data_net
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -h 127.0.0.1 -U lab_admin -d appdb"]
      interval: 5s
      timeout: 3s
      retries: 15
      start_period: 15s

  client:
    image: postgres:16-alpine
    profiles: ["tools"]
    environment:
      PGHOST: db
      PGPORT: "5432"
      PGDATABASE: appdb
      PGUSER: lab_admin
    secrets:
      - db_password
    networks:
      - data_net
    depends_on:
      db:
        condition: service_healthy
    command: ["psql", "--version"]

networks:
  data_net:
    internal: true

volumes:
  pgdata: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

**Vì sao cấu hình này phục vụ đúng mục tiêu restore:**

- `db` và `client` đều dùng image PostgreSQL major `16` để tránh client tool không hiểu server/archive của lab.
- `client` chỉ xuất hiện khi được target rõ; profile `tools` không làm service tự chạy trong `up -d db`.
- Không có `ports`, nên hai DB của hai project có thể cùng nghe container port `5432` trên **những network riêng** mà không tranh host port.
- `pgdata` là named volume do **từng project** quản lý. Project `restore-src` và `restore-dst` bình thường tạo `restore-src_pgdata` và `restore-dst_pgdata` riêng; không dùng `external: true` hoặc `volumes.name` cố định.
- `data_net.internal: true` hỗ trợ mạng chỉ phục vụ trao đổi giữa service trong project. Đây không phải sandbox hoàn chỉnh nếu daemon/credentials có quyền khác.
- `POSTGRES_PASSWORD_FILE` chỉ dùng để bootstrap credential khi PostgreSQL khởi tạo **cluster mới**; thay file secret trên cluster cũ không tự đổi mật khẩu role.
- Healthcheck `pg_isready` chỉ kiểm tra server nhận kết nối, **không xác minh bảng đã restore, password app hay dữ liệu đúng**. Bài sẽ dùng SQL assertion riêng.

**Quan trọng:** `POSTGRES_USER=lab_admin` tạo role bootstrap có quyền quản trị cluster cho lab. Trong môi trường thật cần tách quản trị và role ứng dụng ít quyền, và lưu globals/GRANT theo chiến lược backup phù hợp.

### 5.3. Preflight trước khi tạo hai volume

```bash
docker context show
docker compose version
docker compose -p restore-src -f compose.yaml config --quiet
docker compose -p restore-dst -f compose.yaml config --quiet
docker compose ls --all
```

Trước khi chạy, xác nhận Docker context/daemon thực sự là **máy lab**, và project names `restore-src`/`restore-dst` chưa thuộc người hay ứng dụng khác trên daemon đó. `config --quiet` kiểm tra mô hình Compose, **không** xác thực quyền sở hữu volume hoặc kết luận môi trường là test.

### 5.4. Dựng source và tạo dữ liệu ví dụ

```bash
docker compose -p restore-src -f compose.yaml up -d db
docker compose -p restore-src -f compose.yaml ps -a
```

Đợi DB healthy. Sau đó tạo **schema riêng `lab_data`** để bản dump logic của lab không phụ thuộc vào việc restore toàn bộ globals, owner hoặc object trong schema `public`:

```bash
docker compose -p restore-src -f compose.yaml exec -T db \
  psql -U lab_admin -d appdb -v ON_ERROR_STOP=1 \
  -c 'CREATE SCHEMA IF NOT EXISTS lab_data;'

docker compose -p restore-src -f compose.yaml exec -T db \
  psql -U lab_admin -d appdb -v ON_ERROR_STOP=1 \
  -c 'CREATE TABLE IF NOT EXISTS lab_data.restore_probe (id integer PRIMARY KEY, marker text NOT NULL);'

docker compose -p restore-src -f compose.yaml exec -T db \
  psql -U lab_admin -d appdb -v ON_ERROR_STOP=1 \
  -c "INSERT INTO lab_data.restore_probe (id, marker) VALUES (1, 'source-row-A'), (2, 'source-row-B') ON CONFLICT (id) DO UPDATE SET marker = EXCLUDED.marker;"
```

Kiểm tra dữ liệu nguồn:

```bash
docker compose -p restore-src -f compose.yaml exec -T db \
  psql -U lab_admin -d appdb -v ON_ERROR_STOP=1 \
  -c 'SELECT id, marker FROM lab_data.restore_probe ORDER BY id;'
```

Kỳ vọng:

```text
 id |    marker
----+--------------
  1 | source-row-A
  2 | source-row-B
```

Đây là **fixture lab**, không phải dữ liệu nhạy cảm. Nếu đang dùng volume cũ, dữ liệu khác có thể tồn tại; không xóa volume chỉ vì test sai tiền điều kiện. Dùng project test mới hoặc xác minh được phép reset dữ liệu thử nghiệm.

## 6. Chụp “hồ sơ phiên bản” trước khi xuất backup

Trước khi tạo bản backup, phải lưu metadata đủ để người khác biết **cần binary nào để khôi phục**. Các lệnh sau dùng chính container `db` của `restore-src`:

```bash
# Phiên bản PostgreSQL server thực
docker compose -p restore-src -f compose.yaml exec -T db \
  psql -U lab_admin -d appdb -At \
  -c "SELECT current_setting('server_version'), current_setting('server_version_num');"

# Phiên bản công cụ tạo/đọc dump trong container
docker compose -p restore-src -f compose.yaml exec -T db \
  pg_dump --version

docker compose -p restore-src -f compose.yaml exec -T db \
  pg_restore --version

# Nhận diện format cluster vật lý hiện tại
docker compose -p restore-src -f compose.yaml exec -T db \
  cat /var/lib/postgresql/data/PG_VERSION
```

Kỳ vọng server và tool đều thuộc dòng `16.x`, còn `PG_VERSION` in `16`. Kiểm tra thêm image ID thật bằng `docker compose ps -q db` rồi `docker inspect` như phần 2. Nếu tag image đã được cập nhật giữa các lần pull, minor version có thể khác nhưng major vẫn là 16 trong lab.

### Metadata nên đi kèm backup trong vận hành thật

| Thuộc tính | Ví dụ lab | Có ý nghĩa gì khi restore? |
| --- | --- | --- |
| Thời điểm snapshot | Timestamp lúc dump thành công | Ước tính tuổi dữ liệu/RPO |
| Nguồn | Docker context + project `restore-src` + DB `appdb` | Tránh restore nhầm DB |
| Image | `postgres:16-alpine` + image ID/digest | Tái tạo tool/runtime tương thích |
| PostgreSQL server major/minor | `16.x` / `PG_VERSION=16` | Chọn physical restore hoặc logical migration |
| Dump tool | `pg_dump 16.x` | Đánh giá archive format và source server compatibility |
| Archive format | PostgreSQL `custom` | Chọn `pg_restore` thay vì `psql -f` |
| Phạm vi dump | Schema `lab_data`, không có globals | Biết có cần roles/extension/schema khác |
| Encoding, locale, collation | Lấy từ catalog/database config | Tác động so sánh/sắp xếp/index |
| Extensions và phiên bản | `pg_extension` | Đích cần package/extension phù hợp |
| Hash của backup | SHA-256 file dump | Phát hiện bản copy bị thay đổi |
| Kết quả restore test | Job ID, DB đích, assertions | Chứng minh bản backup dùng được |

**Không lưu thông tin nhạy cảm** như password hoặc private key trong metadata/report; chỉ lưu các định danh kỹ thuật cần thiết và bảo vệ đường dẫn, log theo chính sách.

## 7. Xuất logical backup bằng `pg_dump -Fc` và kiểm tra archive

### 7.1. Dump schema lab thành một custom archive

Từ thư mục có `compose.yaml`, trong **Bash/Zsh/WSL2**:

```bash
docker compose -p restore-src -f compose.yaml exec -T db \
  pg_dump -U lab_admin -d appdb \
  --format=custom --schema=lab_data \
  --no-owner --no-acl > backups/lab_data.dump
```

Giải thích từng thành phần:

- `exec -T` không cấp pseudo-TTY, để **binary archive không bị biến dạng** khi stream qua stdout.
- `pg_dump` chạy **bên trong container DB nguồn**, cùng major với server nguồn. Kết nối bằng local Unix socket của image lab; với quy tắc xác thực khác, phải cung cấp credential hợp lệ.
- `--format=custom` tương đương `-Fc`; đích đọc bằng `pg_restore`, **không** chạy trực tiếp file đó bằng `psql -f`.
- `--schema=lab_data` chỉ đưa schema này và đối tượng/data phù hợp vào archive. Dependency ngoài schema (extension, role, foreign object…) **có thể không được bao gồm**.
- `--no-owner --no-acl` giúp lab restore vào role `lab_admin` trên target mới, không yêu cầu các owner/GRANT ở nguồn. **Không dùng tùy chọn này một cách vô thức trên production** nếu quyền sở hữu/ACL phải được bảo toàn.
- `> backups/lab_data.dump` do **shell máy đang gọi CLI** xử lý. Nếu Docker daemon ở xa, file backup vẫn được ghi ở máy client/runner thực thi redirect, không phải tự động ở host PostgreSQL.

**Bẫy quan trọng:** Nếu `pg_dump` lỗi nhưng shell vẫn đã tạo file đích 0 byte hoặc không hoàn chỉnh, **không coi tên file tồn tại là backup thành công**. Cần kiểm tra exit code của lệnh, dung lượng hợp lý, header và tốt nhất là restore thử. Khi viết script CI, bật `set -e`/kiểm soát mã thoát và lưu lỗi trong log bảo vệ mà không làm lộ dữ liệu.

### 7.2. Dùng `pg_restore --list` xem metadata

Ta có service `client` dùng cùng major 16. Gọi một one-off container và đưa archive qua stdin:

```bash
docker compose -p restore-src -f compose.yaml \
  run --rm -T --no-deps client pg_restore --list \
  < backups/lab_data.dump
```

Đầu ra thông thường có thông tin tương tự:

```text
;
; Archive created at ...
;     dbname: appdb
;     TOC Entries: ...
;     Format: CUSTOM
;     Dumped from database version: 16.x
;     Dumped by pg_dump version: 16.x
;
; ... SCHEMA - lab_data ...
; ... TABLE lab_data restore_probe ...
; ... TABLE DATA lab_data restore_probe ...
```

**Không hard-code toàn bộ output**: version, thời gian, số TOC entries và cách trình bày tùy bản PostgreSQL. Nhưng phải nhận ra **custom format**, phiên bản nguồn/tool và object/table data mong đợi.

`pg_restore --list` cho biết archive đủ hợp lệ để đọc **mục lục**; nó **không xác nhận toàn bộ payload không hỏng**, không kết nối target và chưa chứng minh dữ liệu có thể được truy vấn sau restore. Đây là bước preflight tốt, **không thay thế restore drill**.

### 7.3. Ghi checksum và xác minh khi chuyển file

```bash
sha256sum backups/lab_data.dump > backups/lab_data.dump.sha256
sha256sum -c backups/lab_data.dump.sha256
```

Kỳ vọng `OK` nếu file giữ nguyên byte. Khi gửi qua object storage/backup server, tính hash ở nguồn và đối chiếu trên bản nhận để phát hiện thay đổi ngoài ý định. SHA-256 không chứng minh PostgreSQL archive **nhất quán về mặt nghiệp vụ**, và hash nằm cạnh backup **không tự chống sửa đổi ác ý**; cần quyền truy cập, integrity/signature và retention phù hợp.

## 8. Khôi phục sang Compose project và volume **mới**

### 8.1. Tạo target tách biệt

Để tránh restore đè dữ liệu nguồn, sử dụng **cùng file Compose** nhưng tên project khác:

```bash
docker compose -p restore-dst -f compose.yaml up -d db
docker compose -p restore-src -f compose.yaml ps -a
docker compose -p restore-dst -f compose.yaml ps -a
```

Kỳ vọng hai database đều `healthy` và dùng hai named volume khác nhau. Có thể kiểm tra:

```bash
docker volume inspect restore-src_pgdata
docker volume inspect restore-dst_pgdata
```

Không có `ports` nên chúng không tranh host port `5432`. Mỗi project có network riêng theo project name; source và target **không** tự thấy nhau qua service DNS `db`. Đây là cách tạo môi trường thử restore mà **không sửa/ghi đè source**.

**Điểm an toàn:** Trước khi chạy restore, xác nhận project `restore-dst` thuộc lab và target database **chưa chứa dữ liệu cần giữ**. `-p restore-dst` không phải bằng chứng tuyệt đối nếu context/daemon sai hoặc một job khác đã sử dụng project đó.

### 8.2. Đối chiếu server target và chọn tool tương thích

```bash
docker compose -p restore-dst -f compose.yaml exec -T db \
  postgres --version

docker compose -p restore-dst -f compose.yaml exec -T db \
  cat /var/lib/postgresql/data/PG_VERSION

docker compose -p restore-dst -f compose.yaml exec -T db \
  pg_restore --version
```

Với volume mới và image lab đúng, kỳ vọng target major `16` ở cả binary, archive reader và PGDATA. Nếu `PG_VERSION` khác `16` hoặc target là volume có dữ liệu không rõ nguồn, **không ép restore**, hãy đối chiếu project, mount và inventory.

### 8.3. Restore archive vào database `appdb` đích

Vì `POSTGRES_DB: appdb` đã tạo database trống trên target lúc bootstrap, restore schema `lab_data` vào đó:

```bash
docker compose -p restore-dst -f compose.yaml exec -T db \
  pg_restore -U lab_admin -d appdb \
  --no-owner --no-acl --exit-on-error \
  < backups/lab_data.dump
```

Trong bài lab, đây là lần restore **đầu tiên vào target mới**, nên không cần `--clean`. Lệnh phải trả exit code `0`. `--exit-on-error` giúp dừng sớm khi có lỗi SQL thay vì để log nhiều lỗi rồi trả kết quả khó diễn giải.

**Không chạy lại nguyên lệnh vô điều kiện trên DB đã có schema:** Lần restore thứ hai có thể gặp lỗi object đã tồn tại. `pg_restore --clean --if-exists` sẽ chủ động drop một số object thuộc archive, nguy hiểm nếu target không thực sự disposable. Cách học an toàn nhất là **mỗi lượt restore dùng project/volume đích mới** hoặc chủ động xóa/recreate **database test sở hữu** sau khi xác minh phạm vi.

### 8.4. Kiểm chứng dữ liệu sau restore, không chỉ healthcheck

```bash
docker compose -p restore-dst -f compose.yaml exec -T db \
  psql -U lab_admin -d appdb -v ON_ERROR_STOP=1 \
  -c 'SELECT id, marker FROM lab_data.restore_probe ORDER BY id;'

docker compose -p restore-dst -f compose.yaml exec -T db \
  psql -U lab_admin -d appdb -v ON_ERROR_STOP=1 \
  -c 'SELECT count(*) AS restored_rows FROM lab_data.restore_probe;'
```

Kỳ vọng đúng hai marker `source-row-A` và `source-row-B`, `restored_rows=2`. So sánh với cùng truy vấn từ source:

```bash
docker compose -p restore-src -f compose.yaml exec -T db \
  psql -U lab_admin -d appdb -v ON_ERROR_STOP=1 \
  -c 'SELECT id, marker FROM lab_data.restore_probe ORDER BY id;'
```

Nếu target chứa hai hàng đúng, đã có **bằng chứng restore được dữ liệu của schema lab**. Tuy nhiên đó vẫn chưa phải phục hồi production đầy đủ: lab không backup toàn bộ cluster, roles, tablespaces, extension dependencies, WAL hoặc ứng dụng. Nếu thực tế có nhiều DB/service/queue, cần một kế hoạch nhất quán giữa các thành phần.

### 8.5. Kiểm chứng persistence của target qua vòng đời container

```bash
docker compose -p restore-dst -f compose.yaml down
docker volume inspect restore-dst_pgdata
docker compose -p restore-dst -f compose.yaml up -d db

docker compose -p restore-dst -f compose.yaml exec -T db \
  psql -U lab_admin -d appdb -v ON_ERROR_STOP=1 \
  -c 'SELECT id, marker FROM lab_data.restore_probe ORDER BY id;'
```

Kỳ vọng marker vẫn còn vì named volume không bị xóa bởi `down` thông thường. Thao tác này chứng minh **persistent data trong volume của cùng daemon**, không chứng minh backup đang được giữ ở máy khác hoặc chịu được hỏng ổ cứng.

## 9. Khi cần nâng major: logical restore sang PostgreSQL 17 mới

Giả sử mục tiêu là chuyển ứng dụng từ PostgreSQL 16 lên 17. **Không** thay `db.image` trong project `restore-src` thành `postgres:17-alpine` rồi mount **`restore-src_pgdata`** đang lưu cluster 16. PostgreSQL 17 không tự biến directory 16 thành 17; lỗi version mismatch là hành vi bảo vệ dữ liệu đúng.

### Kịch bản lab nâng major có thể kiểm soát

1. Giữ nguyên source project `restore-src` với PostgreSQL 16 và volume của nó.
2. Tạo **bản sao** của `compose.yaml` cho target thử nghiệm, ví dụ `compose.pg17.yaml`.
3. Trong bản sao, đổi **cả** `db.image` và `client.image` thành `postgres:17-alpine`. Giữ lại network/volume/secret structure nhưng dùng project name **mới** `restore-v17`.
4. Khởi động database đích mới, kiểm tra `postgres --version` và `PG_VERSION=17`.
5. Dùng `pg_restore` phiên bản 17 trên target để đọc archive do `pg_dump` 16 tạo.
6. Kiểm tra schema, row counts, query plan/index behavior, extension/locale/collation và test ứng dụng.
7. Chỉ cutover sau khi có backup được xác nhận và kế hoạch rollback phù hợp. Không xóa volume 16 trước khi nghiệm thu.

Đoạn thay đổi chỉ minh họa **hai giá trị image** trong bản sao file, không phải Compose file hoàn chỉnh:

```yaml
services:
  db:
    image: postgres:17-alpine
  client:
    image: postgres:17-alpine
```

Sau khi tạo **`compose.pg17.yaml` hoàn chỉnh** theo cách trên:

```bash
docker compose -p restore-v17 -f compose.pg17.yaml config --quiet
docker compose -p restore-v17 -f compose.pg17.yaml up -d db
docker compose -p restore-v17 -f compose.pg17.yaml exec -T db \
  cat /var/lib/postgresql/data/PG_VERSION

docker compose -p restore-v17 -f compose.pg17.yaml exec -T db \
  pg_restore -U lab_admin -d appdb \
  --no-owner --no-acl --exit-on-error \
  < backups/lab_data.dump

docker compose -p restore-v17 -f compose.pg17.yaml exec -T db \
  psql -U lab_admin -d appdb -v ON_ERROR_STOP=1 \
  -c 'SELECT id, marker FROM lab_data.restore_probe ORDER BY id;'
```

Trong một hệ đơn giản không dùng extension đặc biệt, restore 16 → 17 vào DB mới là hướng **hợp lý để thử nâng cấp logic**. Nhưng không mặc định mọi schema nghiệp vụ sẽ khôi phục hoàn hảo: object sử dụng extension cũ, hàm nội bộ, locale/collation hoặc behavior thay đổi giữa major có thể cần migration.

### `pg_upgrade` là một lộ trình khác, không phải thay tag

PostgreSQL có công cụ `pg_upgrade` để nâng major bằng cách dùng cả old/new binaries và thực hiện kiểm tra/biến đổi phù hợp theo hướng dẫn sản phẩm. Quy trình thực tế còn có kiểm tra extension, phiên bản cluster, nơi lưu data, dung lượng, downtime/cutover và rollback. Nó **khác hoàn toàn** với chạy image mới trực tiếp trên cùng PGDATA cũ. Trong bài này ta chọn **logical dump/restore sang volume mới** vì dễ quan sát và có ranh giới an toàn rõ hơn cho người học.

Đặc biệt, rollback sau khi ứng dụng **đã ghi dữ liệu lên server 17** không chỉ đơn giản chạy lại PostgreSQL 16 và trỏ vào volume 17. Muốn rollback phải có chiến lược dữ liệu phù hợp: giữ snapshot/backup nguồn, hạn chế writes trong thời điểm cutover, đối soát thay đổi hoặc kế hoạch chuyển đổi ngược được sản phẩm hỗ trợ. Không hứa “đổi tag về 16” là rollback an toàn.

## 10. Extension, collation, encoding và kiến trúc cũng là dữ liệu tương thích

Ngay cả khi source/target cùng major, có những lớp khác làm khôi phục lỗi hoặc tạo kết quả khác kỳ vọng.

### Extensions và shared libraries

Một dump có thể chứa `CREATE EXTENSION`, type, function hoặc operator phụ thuộc extension. Ở đích:

- Package extension và shared library có thể **không có** trong image `postgres:16-alpine` mới hoặc custom image.
- Extension version có thể khác; bản mới có thể cần `ALTER EXTENSION ... UPDATE` theo hướng dẫn tương thích.
- Extension có thể phụ thuộc vào distro/libc, CPU architecture hoặc PostgreSQL major ABI.
- Một extension cũ có thể không hỗ trợ major mới, khiến nâng cấp dù đúng định dạng archive vẫn thất bại.

Có thể xem extension nguồn bằng SQL:

```bash
docker compose -p restore-src -f compose.yaml exec -T db \
  psql -U lab_admin -d appdb \
  -c 'SELECT extname, extversion FROM pg_extension ORDER BY extname;'
```

Lab chỉ dùng PostgreSQL built-ins, nhưng production phải **ghi nhận danh sách extensions** và bảo đảm image đích đã cài đúng version trước khi restore.

### Encoding, locale và collation ảnh hưởng index/sắp xếp

Giữa Alpine (musl), Debian (glibc) hoặc các phiên bản hệ điều hành, hành vi locale/collation có thể khác. Một database được tạo dưới provider/version collation khác có thể trả thứ tự sắp xếp hay hành vi unique index khác mong đợi. Với physical cluster, PostgreSQL có thể cảnh báo version mismatch; tùy tình huống cần **REINDEX** hoặc refresh collation version theo hướng dẫn, **sau khi kiểm chứng tác động**.

Kiểm tra cấu hình database:

```bash
docker compose -p restore-src -f compose.yaml exec -T db \
  psql -U lab_admin -d appdb \
  -c 'SHOW server_encoding;'

docker compose -p restore-src -f compose.yaml exec -T db \
  psql -U lab_admin -d appdb \
  -c "SELECT datname, datcollate, datctype FROM pg_database WHERE datname = 'appdb';"
```

Trong hệ thống thực, còn phải xem provider (`libc`/ICU) và collation version ở những PostgreSQL version hỗ trợ, đặc biệt khi thay OS/image variant hay major. **Đừng tự chạy REINDEX hoặc đổi collation trên production** mà chưa có backup, dự báo downtime/locking và quy trình được phê duyệt.

### CPU architecture, byte order và image platform

Image có thể được pull cho `amd64` hoặc `arm64` tùy host và manifest. SQL logical dump thường là chiến lược linh hoạt hơn khi chuyển kiến trúc, nhưng vẫn phải kiểm thử kiểu dữ liệu, extension và mã hóa. **Physical backup không mặc định portable giữa mọi kiến trúc/endianness/ABI**. Việc Docker hỗ trợ multi-architecture images **không** có nghĩa các file PGDATA từ mọi nền tảng đều có thể gắn qua lại.

Nên lưu cả image digest/platform và kết quả `SELECT version()` khi cần restore giữa developer laptop, CI runner và remote production host.

## 11. Lỗi khôi phục thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân khả dĩ | Hành động an toàn |
| --- | --- | --- |
| Container PostgreSQL mới không start với volume cũ | PGDATA major 16 nhưng image major 17, hoặc cluster data hỏng | **Không sửa PG_VERSION.** Giữ volume cũ, đối chiếu binary/backup và chọn migration hợp lệ |
| `database files are incompatible with server` | Physical cluster sai major/format | Restore với cùng major hoặc thực hiện upgrade có kiểm soát |
| `pg_restore: unsupported version in file header` | `pg_restore` quá cũ hoặc archive hỏng | So version tạo dump/đọc archive, kiểm tra hash, dùng tool tương thích |
| `pg_dump: server version mismatch` và tool từ chối | `pg_dump` major cũ hơn server | Dùng client `pg_dump` cùng major hoặc mới hơn được hỗ trợ |
| `pg_restore --list` PASS nhưng restore fail | Lỗi SQL/role/extension/permission/locale hoặc target không sạch | Xem log SQL đầu tiên với `--exit-on-error`, sửa dependency rồi thử trên DB mới |
| `role "old_owner" does not exist` | Dump có owner/ACL mà target chưa có role | Phục hồi globals/roles hoặc chọn reownership phù hợp **có chủ đích** |
| `extension ... is not available` | Image target thiếu package/extension phù hợp | Chuẩn bị image đích có extension tương thích trước restore |
| `schema "lab_data" already exists` | Restore lần hai vào DB chưa dọn hoặc trùng object | Dừng; xác nhận target disposable, dùng DB đích mới hoặc kế hoạch clean rõ ràng |
| Restore báo hoàn thành nhưng số hàng = 0 | Dump sai DB/schema, dùng `--schema-only` hoặc table filter sai | Xem archive TOC và truy vấn source/target |
| Source và target cùng thấy dữ liệu sau restore nhưng rồi “lẫn” nhau | Project name, external volume hoặc network bị chia sẻ | So Docker context, `-p`, mount source, volume labels và database identity |
| `ps` healthy nhưng app báo thiếu table | Healthcheck chỉ dùng `pg_isready`, restore thiếu schema | Assert table/data bằng SQL, chạy integration test |
| DB mới tự khởi tạo dữ liệu rỗng thay vì đọc backup | Đổi tên volume, path/PGDATA hoặc project/context | Tìm đúng volume/backup và mount metadata, tránh ghi tiếp |
| Sau đổi `postgres:16-alpine` sang variant khác, index/collation cảnh báo | Locale provider/libc/ICU hoặc extension ABI thay đổi | Kiểm tra release notes/collation version và kế hoạch REINDEX |
| Dump file có size 0 hoặc truncate | `pg_dump` lỗi, stream bị ngắt hoặc PowerShell làm đổi bytes | Kiểm tra exit code, byte-safe redirection, hash và restore thử |
| Restore lâu hoặc hết disk | Dữ liệu/index lớn, WAL/temp/space không đủ | Đánh giá capacity và monitoring trước restore, không xóa volume nguồn |
| `down --volumes` đã xóa nhầm data volume | Cleanup sai project hoặc phạm vi | Dừng thao tác, giữ bằng chứng, dùng backup/incident runbook; không tự chạy prune tiếp |

### Quy trình chẩn đoán theo lớp

```text
Archive vật lý hay logic?
   │
   ├── PGDATA / physical backup
   │      ├─ đúng major và binary?
   │      ├─ backup/snapshot nhất quán + WAL đầy đủ?
   │      └─ đúng platform / extension / locale?
   │
   └── pg_dump custom / SQL
          ├─ metadata backup, checksum, TOC đọc được?
          ├─ pg_dump/pg_restore version hiểu archive?
          ├─ target DB/schema/role/extension phù hợp?
          └─ restore exit 0 + SQL assertions + app E2E?
```

Nếu nghi bản backup không dùng được, **đừng dùng nó để ghi đè database nguồn**. Tạo target clone mới, thu log chẩn đoán theo từng bước và giữ bản backup gốc bất biến.

## 12. Backup RPO/RTO, khả năng tái tạo và giới hạn của image pinning

Để khôi phục một Compose stack thực tế, thường cần ít nhất ba nhóm artifact:

1. **Ứng dụng và cấu hình:** Compose file/overrides, image digest, biến môi trường không nhạy cảm, mapping ports/networks và thông số startup/healthcheck.
2. **Dữ liệu:** backup nhất quán của DB, volumes cần thiết, uploads/object storage, thông tin WAL/PITR nếu có, dữ liệu queue hoặc external service theo nhu cầu.
3. **Định danh và quyền:** secrets, roles, certificates, backup encryption keys, IAM/GRANT và đường phân phối được phê duyệt.

Backup database nhưng mất encryption key hoặc role/extension không tương thích vẫn có thể khiến restore vô ích. Ngược lại, có đầy đủ Compose file/image nhưng không có bản sao dữ liệu ngoài host cũng không giúp khôi phục khi ổ đĩa chứa PGDATA bị mất.

### RPO và RTO trong bài toán phiên bản

- **RPO** là mức mất dữ liệu theo thời gian tối đa tổ chức chấp nhận. Một bản `pg_dump` từ hôm qua không tự bao gồm các transaction phát sinh hôm nay. Nếu cần RPO nhỏ hơn, xem WAL archiving/PITR hoặc replication và các yêu cầu consistency tương ứng.
- **RTO** là thời gian mục tiêu để khôi phục hoạt động. Nó bao gồm tải image đúng, cấp host/volume, dựng network, cấp secrets, restore DB, kiểm tra schema và đưa traffic trở lại. Một lỗi incompatibility giữa image 17 và PGDATA 16 có thể kéo dài RTO dù dữ liệu backup còn nguyên.
- **Restore drill** trên target cô lập phải đo cả thời gian và chất lượng dữ liệu/app, không chỉ ghi `pg_dump completed` trong dashboard.

### Manifest phiên bản nên đi cùng mỗi lần backup

Một bản manifest có thể ghi:

```yaml
# Minh họa thông tin quản trị, KHÔNG phải một Compose file.
backup_type: postgres-custom-archive
source_db: appdb
source_schema: lab_data
source_server_major: 16
dump_tool_major: 16
archive_file: lab_data.dump
restore_test_target_major: 16
restore_test_result: PASS
image_reference: postgres:16-alpine
# Lưu image digest và checksum thực sau khi kiểm tra.
```

Giá trị `PASS` chỉ được ghi nếu một restore drill thực tế đã hoàn thành cùng assertions; trong bài này, manifest là **mẫu minh họa**, không phải kết quả chạy Docker. Ở production phải thêm thời điểm, người/job tạo, digest/checksum thật, backup scope, encryption/retention, server settings và kết quả E2E theo quy trình.

## 13. Quy trình chuyển image an toàn khi có dữ liệu đang tồn tại

Một thay đổi `image:` trên service stateful phải được xem là **thay đổi dữ liệu** chứ không chỉ là thay image ứng dụng:

1. **Inventory trước thay đổi:** image ID/digest, server version, `PG_VERSION`, volume source/size, extensions, database roles, encoding/locale và dung lượng.
2. **Xác định phạm vi nâng cấp:** minor cùng major, major mới, đổi distro/platform hoặc extension. Mỗi loại có rủi ro khác nhau.
3. **Xác định loại backup hợp lệ:** logical archive có thể restore forward, physical backup phải phù hợp binary/major, WAL và platform.
4. **Bảo toàn nguồn:** giữ backup độc lập và trạng thái nguồn đủ lâu để rollback; không sửa PGDATA trực tiếp hoặc dùng `down --volumes`.
5. **Tạo target mới:** Compose project/volume riêng cho restore rehearsal; không dùng external volume production.
6. **Dùng công cụ version phù hợp:** `pg_dump`/`pg_restore`/`pg_upgrade` theo tài liệu sản phẩm và yêu cầu compatibility.
7. **Kiểm tra không chỉ CLI:** data count/hash logic, constraints, indexes, permissions, extension, app queries và traffic smoke test.
8. **Cutover có kiểm soát:** quản lý writes, connection draining, replication/catch-up hoặc downtime; ghi RPO/RTO thực.
9. **Rollback có kế hoạch:** biết bản dữ liệu nào làm nguồn, xử lý writes phát sinh sau cutover; không chỉ đổi tag về version cũ.
10. **Cleanup sau nghiệm thu:** xóa volume/backup thử nghiệm theo retention và ownership, không prune toàn daemon hoặc xóa nguồn sớm.

### Một checklist trước khi sửa `image:`

| Kiểm tra | Câu hỏi cần trả lời |
| --- | --- |
| Image | Tag sẽ đổi minor, major, base distro hay architecture? Digest đã được phê duyệt chưa? |
| Server | `SELECT version()` và `server_version_num` hiện tại là gì? |
| Volume | `PG_VERSION` là bao nhiêu, mount đúng PGDATA không? |
| Extension | Target image có library tương thích, migration script và version yêu cầu không? |
| Backup | Physical hay logical? Có bản ngoài host, hash và restore drill PASS không? |
| Tooling | `pg_dump`/`pg_restore`/`pg_upgrade` có đúng major và hỗ trợ luồng chuyển đổi không? |
| Data | Role, GRANT, encoding, locale, indexes, sequences, schema và global objects đã được tính chưa? |
| Cutover | Ai chặn writes, ai kiểm tra app E2E, ai cho phép rollback? |
| Cleanup | Có lệnh nào đụng `down --volumes` hoặc external volume mà không được phép không? |

## 14. Kiểm thử CI cho restore mà không chạm dữ liệu thật

Một pipeline kiểm thử backup/restore nên:

- Dùng Docker daemon/runner thuộc môi trường test, project name riêng cho mỗi job; không mount PGDATA production hoặc dùng cloud/database credentials production.
- Pull đúng image/tool version từ registry đã phê duyệt; ghi lại image IDs/digests chứ không chỉ tên `latest`.
- Dựng source fixture có schema và dữ liệu xác định, chạy `pg_dump` bằng binary tương thích, xác nhận exit code.
- Tính checksum/kiểm tra archive header, lưu backup tại artifact store được bảo vệ nếu cần kiểm tra nhiều môi trường.
- Dựng target **mới** trên volume riêng, restore bằng tool đúng version và fail sớm khi SQL lỗi.
- Assert kết quả bằng SQL và thử luồng ứng dụng dùng database target; kiểm tra role, extension và quyền phù hợp khi scope có chúng.
- Thử **âm tính**: cố dùng tool quá cũ với bản backup test không tương thích trong sandbox, xác nhận pipeline không báo xanh giả; **không** chạy major mismatch trên PGDATA thật.
- Lưu bằng chứng không chứa secrets, đo thời gian restore và đối chiếu với RTO/RPO đặt ra.
- Cleanup chỉ những volume/project do job sở hữu, không dùng `docker volume prune` trên shared daemon.

### Bộ tiêu chí pass/fail tối thiểu cho lab

| ID | Kiểm tra | Điều kiện PASS |
| --- | --- | --- |
| V-01 | Source binary/version | PostgreSQL server major 16 và `PG_VERSION=16` |
| V-02 | Archive | `pg_dump` exit 0, file không rỗng, `pg_restore --list` đọc được |
| V-03 | Integrity khi chuyển | Hash SHA-256 của file nhận khớp file nguồn |
| V-04 | Target isolation | `restore-src_pgdata` và `restore-dst_pgdata` là volume riêng |
| V-05 | Restore | `pg_restore --exit-on-error` exit 0 trên target mới |
| V-06 | SQL data | Có đúng 2 marker với đúng ID/giá trị |
| V-07 | Persistence | `down/up` target giữ nguyên 2 marker |
| V-08 | Cross-major rehearsal | Target mới 17 đọc archive 16, assertions SQL/app đạt nếu hệ thống hỗ trợ |
| V-09 | Safety | Source không bị xóa, overwrite hoặc đổi PGDATA major ngoài ý muốn |

**Phân biệt kết quả:** `docker compose ps` trả `healthy` chỉ phản ánh healthcheck cấu hình; một PostgreSQL 17 mới và rỗng cũng có thể `healthy`, dù **chưa restore dữ liệu**. `pg_restore` exit `0` mới chứng minh tool không báo lỗi; **SQL và application-level verification** mới giúp kết luận dữ liệu dùng được.

## 15. Khắc phục những ngộ nhận thường gặp

**“Tôi đã pin `postgres:16-alpine`, chắc chắn restore mọi PGDATA 16 ở mọi máy.”** Chưa chắc. Cùng major là điều kiện rất quan trọng, nhưng architecture/OS/libc/collation/extension, WAL và cách tạo backup vẫn có thể khác. Pin digest và kiểm thử restore trên môi trường tương đương target.

**“Image mới là 17, tôi chỉ cần sửa `PG_VERSION` từ 16 thành 17.”** Tuyệt đối không. File đó chỉ đánh dấu major; đổi chữ không sửa catalog/WAL/data format. Dùng `pg_upgrade` hoặc logical migration sang cluster 17 mới theo quy trình được hỗ trợ.

**“Docker named volume đã giữ dữ liệu qua `down`, vậy tôi có backup.”** Không. Volume chỉ giữ dữ liệu khỏi vòng đời container; hỏng disk, xóa nhầm volume hoặc mất host vẫn có thể làm mất dữ liệu. Cần backup độc lập/restore drill.

**“`pg_restore --list` mở được dump là mọi dữ liệu đã an toàn.”** Không. TOC đọc được không kiểm tra toàn payload, quyền, extensions, indexes hoặc ứng dụng. Phải restore thử và đối chiếu dữ liệu.

**“Có thể dùng `pg_dump 15` để dump server 16 rồi restore vào server 17.”** Không theo quy tắc `pg_dump`: client không hỗ trợ dump server có major mới hơn nó. Dùng `pg_dump 16` hoặc phiên bản mới hơn phù hợp.

**“Dump PostgreSQL 17 chắc chắn restore được vào PostgreSQL 16 nếu tôi dùng `pg_restore 17`.”** Không. Tool đọc được file không có nghĩa SQL và data type của server mới tương thích ngược với server cũ. Rollback major phải có chiến lược rõ.

**“Source và target cùng container port 5432, chắc chắn xung đột.”** Không khi hai database không publish cùng host port; mỗi container có network namespace riêng, và hai project có network/service DNS riêng.

**“`--no-owner --no-acl` rất tiện, tôi nên luôn bật khi restore production.”** Không. Nó có thể làm mất semantics ownership/GRANT của hệ thật. Chỉ dùng khi đã xác định được sơ đồ phân quyền đích và có bước cấp quyền lại.

**“Tôi có bản dump nhưng không cần ghi lại image/tool version.”** Điều đó làm tăng thời gian điều tra và nguy cơ thử sai khi khôi phục. Backup hữu ích phải đi kèm thông tin nguồn, format, phiên bản và test compatibility.

## 16. Checklist trước khi công bố “đã khôi phục được dữ liệu”

- [ ] Xác nhận đúng Docker context/daemon và project của cả nguồn lẫn đích.
- [ ] Ghi nhận **image tag, image ID/digest, architecture, PostgreSQL server version** trước khi backup/upgrade.
- [ ] Phân biệt PGDATA/physical backup với SQL/plain/custom archive.
- [ ] Đọc `PG_VERSION` trên volume thật khi xử lý physical data; **không sửa file này bằng tay**.
- [ ] Khi đổi major, không gắn volume PostgreSQL 16 trực tiếp vào image 17 và coi đó là upgrade.
- [ ] Chọn `pg_dump` không cũ hơn server nguồn; `pg_restore` phải đọc được archive.
- [ ] Tính đến extension, roles, ACL, schema dependencies, encoding, collation và platform.
- [ ] Với physical backup, dùng `pg_basebackup`/snapshot nhất quán/WAL đúng phương pháp, không sao chép live PGDATA tùy tiện.
- [ ] Backup logical có exit code thành công, file được giữ nguyên byte và hash được xác minh.
- [ ] `pg_restore --list` đọc được mục lục, nhưng vẫn phải có **restore thử** trên target riêng.
- [ ] Target database/volume là mới hoặc đã được phép ghi đè; không dùng `--clean` trên đích không rõ dữ liệu.
- [ ] Assert SQL/row count/marker sau restore và kiểm thử ứng dụng sử dụng DB đích.
- [ ] Khi đổi major/distro, kiểm tra extension ABI và locale/collation/index semantics.
- [ ] Có bản backup ngoài host và restore drill được đo thời gian, phù hợp mục tiêu RTO/RPO.
- [ ] Có kế hoạch cutover, kiểm soát writes và rollback dữ liệu sau khi chuyển phiên bản.
- [ ] Không dùng `down --volumes`/`prune` để chữa container PostgreSQL không start vì version mismatch.

### Câu hỏi tự kiểm tra

**Câu 1:** Image chạy `postgres:17-alpine` nhưng volume chứa `PG_VERSION=16`. Cách sửa nhanh có phải đổi nội dung `PG_VERSION` thành 17 không? **Không.** Phải giữ volume, chọn lại binary 16 tương thích hoặc dùng quy trình nâng major như logical restore/`pg_upgrade`.

**Câu 2:** Bạn có custom archive tạo bởi `pg_dump 16`. Có thể dùng `pg_restore 15` mà không thử không? **Không nên và có thể thất bại** vì tool cũ không hiểu archive format/SQL mới; chọn tool tương thích, thông thường cùng hoặc mới hơn theo lộ trình được hỗ trợ.

**Câu 3:** Hai Compose project `restore-src` và `restore-dst` dùng cùng `compose.yaml` với volume logic `pgdata`. Dữ liệu có mặc định chung không? **Không.** Volume managed thường có project prefix riêng; kiểm tra tên/mount thật trước khi tin.

**Câu 4:** `pg_restore --list` trả exit `0`, nhưng sau restore bảng không có hai marker. Có được gọi là PASS không? **Không.** Metadata đọc được chỉ là preflight; dữ liệu và schema thực phải được assert trên target.

**Câu 5:** Dùng `pg_dump -n lab_data` có tự lưu mọi role, tablespace và extension ngoài schema không? **Không.** Dump một schema là phạm vi được chọn, không phải backup toàn cluster; lập inventory và kế hoạch restore dependencies riêng.

**Câu 6:** Tại sao file `> backups/lab_data.dump` nằm trên máy chạy CLI khi `docker compose exec -T db pg_dump` trỏ tới remote Engine? **Vì redirection do shell phía client thực hiện**, còn tiến trình `pg_dump` chạy trong container và stream dữ liệu ra stdout.

**Câu 7:** PostgreSQL target `healthy` có đủ chứng minh backup đã restore xong? **Không.** Healthcheck `pg_isready` có thể thành công ngay trên DB rỗng. Cần inspect log restore, SQL assertions và E2E nghiệp vụ.

**Câu 8:** Nếu đã restore dữ liệu từ 16 lên 17 và ứng dụng ghi thêm giao dịch trên 17, có thể rollback bằng cách đổi `image` về 16 không? **Không.** Dữ liệu trên major 17 không tự đọc được bởi major 16; cần chiến lược rollback/cutover và đối soát writes.

**Câu 9:** Backup nằm trên cùng ổ cứng với Docker volume; điều gì xảy ra nếu ổ đó hỏng? **Cả dữ liệu chính và backup đều có thể mất.** Cần lưu backup ngoài host/failure domain và diễn tập restore.

**Câu 10:** Bản dump từ PostgreSQL 16 đọc được trên target PostgreSQL 17, nhưng extension target chưa có. Restore có được coi là tương thích không? **Chưa.** Phải chuẩn bị extension version phù hợp và kiểm thử schema/function/index/ứng dụng trên target.

**Kết luận:** Khôi phục dữ liệu trong Docker Compose không đơn thuần là kéo một image rồi gắn lại named volume. **Phiên bản binary, major định dạng PGDATA, loại backup, công cụ tạo/đọc archive và các dependency dữ liệu** phải được đối chiếu trước khi đưa hệ thống lên. Với PostgreSQL, hãy phân biệt **physical backup cần cluster/binary tương thích** và **logical dump/restore có thể hỗ trợ chuyển major trên một database mới**. Ghi lại image/tool versions và checksum, restore trong Compose project/volume cô lập, xác minh SQL/ứng dụng và chuẩn bị rollback cùng backup ngoài host. **Container healthy không phải bằng chứng dữ liệu đã phục hồi đúng; một restore drill có kết quả kiểm chứng mới là bằng chứng có giá trị.**
