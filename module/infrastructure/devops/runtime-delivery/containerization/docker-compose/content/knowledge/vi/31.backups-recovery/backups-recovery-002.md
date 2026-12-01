# Phân biệt sao lưu tệp với sao lưu nhất quán của cơ sở dữ liệu trong Docker Compose

Khi một ứng dụng nhiều container lưu dữ liệu trên Docker **named volume** hoặc **bind mount**, câu hỏi “đã sao lưu chưa?” thường được trả lời bằng “đã nén thư mục `/data` thành một file `.tar.gz`”. Câu trả lời ấy có thể **đúng cho tệp tĩnh** nhưng **không đủ** với cơ sở dữ liệu (database) đang hoạt động. PostgreSQL, MySQL, SQLite, Redis hay RabbitMQ có các cơ chế quản lý bộ đệm, giao dịch, log ghi trước, checkpoint và định dạng dữ liệu riêng. Sao chép file bằng `cp` hoặc `tar` trong lúc database liên tục ghi có thể tạo một tập file **không thuộc cùng thời điểm nhất quán**, dù lệnh copy kết thúc thành công và file nén mở được.

Một bản sao lưu đáng tin phải đáp ứng ít nhất hai việc: **được tạo theo cơ chế có bảo đảm phù hợp với loại dữ liệu** và **khôi phục thử thành công**. Với một thư mục chứa ảnh đã ngừng thay đổi, sao lưu file-level bằng `tar` có thể đáp ứng mục tiêu. Với PostgreSQL đang nhận giao dịch, nên dùng **logical backup** như `pg_dump`, **physical backup** được PostgreSQL hỗ trợ như `pg_basebackup`, hoặc một quy trình snapshot có phối hợp database đúng tài liệu. Sự tồn tại của một Docker volume không tự mang đến transaction consistency, backup retention hay khả năng phục hồi khi mất máy chủ.

Bài này thuộc chương **Sao lưu và phục hồi** của module **DEVOPS_DOCKER_COMPOSE**. Ta sẽ phân biệt các mức nhất quán khi sao lưu tệp và database; thực hành stack Docker Compose với **PostgreSQL, worker sinh giao dịch và các công cụ sao lưu/khôi phục file tĩnh**; rồi dùng một Compose project khác để **restore và kiểm tra invariant của dữ liệu**. Những ví dụ phục vụ development/CI và diễn tập, không thay tài liệu backup/restore của phiên bản DB và hạ tầng storage mà bạn thực sự triển khai.

## 1. Mục tiêu học tập

Hoàn thành bài này, bạn có thể:

1. Giải thích khác biệt giữa **bản sao byte của tệp**, **snapshot filesystem**, **crash-consistent backup** và **application/database-consistent backup**.
2. Nêu lý do `docker compose down` giữ named volume nhưng **không phải thao tác tạo backup**.
3. Chọn đúng cách cho **tệp tĩnh**, **file upload đang thay đổi**, **PostgreSQL đang nhận transaction** và **dữ liệu nằm ở nhiều service**.
4. Biết điểm mạnh, hạn chế của `pg_dump`/`pg_restore`, `pg_dumpall`, `pg_basebackup` và sao lưu offline database.
5. Hiểu sơ lược **MVCC, WAL, checkpoint** và tại sao copy các file PostgreSQL đang ghi có thể không nhất quán.
6. Tạo logical dump PostgreSQL khi một worker đang ghi giao dịch và hiểu ý nghĩa của **snapshot nhất quán**.
7. Khôi phục bản dump vào **project/volume mới** thay vì ghi đè dữ liệu gốc, rồi kiểm tra schema, row count và invariant.
8. Thực hiện file-level backup bằng `tar` khi nguồn file **không có writer đang hoạt động**, khôi phục sang volume khác và kiểm tra.
9. Phân biệt RPO, RTO, retention, kiểm tra checksum, mã hóa, backup ngoài host và restore drill.
10. Xây runbook tránh làm lộ credential hoặc xóa nhầm dữ liệu bằng `down -v`, `volume prune` và các thao tác restore.

**Chuẩn bị:** Docker Engine/Docker Desktop chạy Linux containers, Docker Compose plugin v2, quyền dùng image `postgres:16-alpine` và `alpine:3.20`; môi trường POSIX shell (Linux, macOS hoặc WSL) để làm chính xác các ví dụ redirect **binary**. Không cần build Dockerfile hay cài Python trên host. Tất cả dữ liệu, mật khẩu và tên project dưới đây đều là **giả dành riêng cho lab**.

## 2. Trước tiên: “sao lưu” một thư mục có thể mang nhiều nghĩa

Những khái niệm sau **không tương đương**:

| Kiểu | Điều thường được sao chép | Có bảo đảm nhất quán logic của dữ liệu đang ghi? | Ví dụ |
| --- | --- | --- | --- |
| **File copy thông thường** | Byte đọc lần lượt từ các tệp | **Không**, nếu ứng dụng tiếp tục sửa tệp | `cp -a`, `tar -czf` chạy khi writer vẫn hoạt động |
| **Filesystem snapshot** | Trạng thái filesystem/block ở một mốc theo backend | Có thể cho một mốc **crash-consistent**, không mặc nhiên application-consistent | Snapshot của volume/storage theo driver |
| **Cold/offline backup** | File DB sau khi **DB dừng sạch** | Có thể nhất quán nếu copy đầy đủ dữ liệu, WAL/tablespace và đúng cơ chế DB | Sao chép data directory sau shutdown sạch, tuân thủ hướng dẫn DB |
| **Logical database backup** | Schema và dữ liệu do DB xuất qua giao thức SQL/snapshot | **Có theo phạm vi snapshot** của công cụ, nhưng không tự bao trùm mọi dịch vụ ngoài DB | PostgreSQL `pg_dump -Fc` |
| **Online physical database backup** | Data files và WAL theo giao thức DB hỗ trợ | **Có khi tuân thủ công cụ và recovery process** | PostgreSQL `pg_basebackup -X stream` |
| **Application-consistent backup phối hợp nhiều nguồn** | DB và file/object/queue theo một mốc nghiệp vụ | Chỉ có nếu thiết kế điểm nhất quán và phối hợp đúng | Quiesce writer, outbox/checkpoint, snapshot/backup có phối hợp |

**File backup** không hẳn “sai”: nó rất phù hợp với tệp tĩnh, thư mục cấu hình, artifact đã hoàn tất, logs dùng cho điều tra hoặc các file khi ứng dụng đã dừng đúng cách. Điều sai là **suy từ “copy xong” thành “database có thể khôi phục đúng giao dịch”**.

### 2.1. Ví dụ hai file được sửa không nguyên tử

Giả sử một dịch vụ viết hai file cùng đại diện một phiên bản:

```text
/data/order.json       => version=17
/data/order-index.json => version=17
```

Khi chuẩn bị phiên bản 18, nó ghi `order.json` trước và `order-index.json` sau. Một tiến trình `tar` chạy giữa hai bước có thể thu được:

```text
order.json       => version=18
order-index.json => version=17
```

Archive `.tar.gz` vẫn giải nén thành công, nhưng **hai tệp không còn biểu diễn cùng phiên bản logic**. File checksums có thể hoàn toàn hợp lệ cho từng tệp mà vẫn không chứng minh *cross-file consistency*.

### 2.2. Snapshot không phải giao dịch SQL

Một filesystem snapshot “tại cùng một thời điểm” thường được hiểu là một hình ảnh như vừa **mất điện** ở thời điểm đó: những gì còn nằm trong memory buffer của ứng dụng có thể chưa được ghi xuống disk; thứ tự ghi và việc trải dữ liệu qua nhiều volume phải được xét riêng.

- **Crash-consistent:** trạng thái storage tương đương một sự cố đột ngột; database có thể dùng WAL/recovery để phục hồi nếu snapshot đầy đủ và đáp ứng giả định của DB.
- **Application-consistent:** ứng dụng/database được phối hợp để dữ liệu đã flush và các invariant nghiệp vụ cần thiết được bảo toàn theo hợp đồng backup.
- **Transactionally consistent:** dữ liệu đọc qua snapshot DB nhìn một tập giao dịch đã commit phù hợp tại một mốc logic, không có “nửa giao dịch”.

**Không nên khẳng định mọi filesystem snapshot đều hỏng**; nhiều DB có thể recover từ snapshot crash-consistent đúng cách nhờ WAL. Nhưng bạn **không được mặc định** một snapshot của một volume bất kỳ, hoặc copy file tuần tự, có đủ dữ liệu và WAL để restore.

## 3. Tại sao database đang chạy khác thư mục file tĩnh?

### 3.1. Giao dịch không được ghi như một file duy nhất

Một ứng dụng chuyển tiền giữa hai tài khoản:

```sql
BEGIN;
UPDATE accounts SET balance = balance - 100 WHERE name = 'A';
UPDATE accounts SET balance = balance + 100 WHERE name = 'B';
COMMIT;
```

Điều kiện nghiệp vụ là **tổng số dư không thay đổi**. Khi transaction chưa commit, một client bình thường sử dụng snapshot DB phù hợp sẽ không coi “trừ ở A mà chưa cộng ở B” là một giao dịch hoàn tất.

Nhưng khi đọc **các file storage trực tiếp** trong lúc database đang cập nhật pages/index/WAL, `tar` không có kiến thức về transaction boundary. Nó có thể bắt đầu copy một file ở t₁, copy file khác ở t₂ và bỏ qua WAL mới cần thiết cho recovery.

### 3.2. Vai trò của MVCC, WAL và checkpoint trong PostgreSQL

- **MVCC (Multi-Version Concurrency Control):** giúp các truy vấn thấy những phiên bản row phù hợp với snapshot/transaction của chúng khi có cập nhật đồng thời.
- **WAL (Write-Ahead Log):** ghi thông tin cần thiết để phục hồi trạng thái database theo giao thức của PostgreSQL; việc ghi data page và commit không phải là hành vi đơn giản “một file tương ứng một transaction”.
- **Checkpoint:** điểm quản lý mà dirty pages và tiến trình recovery phối hợp; không nên hiểu “chạy CHECKPOINT xong là có thể copy PGDATA nóng bằng tar”.
- **pg_dump:** kết nối qua giao thức DB và lấy một **snapshot nhất quán của một database** trong khi những giao dịch khác vẫn có thể commit.

**Một bài học quan trọng:** không cần dừng mọi writer để dùng `pg_dump` cho backup logic trong phạm vi được PostgreSQL hỗ trợ. Đó là khác biệt lớn với thao tác `cp /var/lib/postgresql/data/...` tùy tiện.

### 3.3. Không copy PGDATA nóng rồi gọi đó là “backup chuẩn”

Ví dụ **KHÔNG CHẠY khi PostgreSQL vẫn đang hoạt động**:

```bash
# MẪU SAI: không dùng để sao lưu database đang ghi.
# docker compose cp db:/var/lib/postgresql/data ./backup-pgdata
# tar -czf pgdata.tar.gz /path/to/live/postgresql/data
```

Dù container có healthcheck `healthy`, điều đó không bảo đảm dữ liệu đang copy thuộc một trạng thái khôi phục được.

Một **cold physical copy** có thể được thiết kế khi PostgreSQL đã dừng sạch và có đầy đủ những thành phần bắt buộc (data directory, WAL, tablespaces ngoài thư mục gốc, quyền/metadata và cấu hình phù hợp). Phải kiểm tra **phiên bản PostgreSQL tương thích**, khôi phục vào đích trống và đọc tài liệu DB trước. Cold copy **khác** với tar chạy khi database vẫn ghi.

### 3.4. “Stop container” và “backup đã nhất quán” không phải một câu

`docker compose stop db` gửi tín hiệu dừng theo cấu hình cho PostgreSQL. Nếu database nhận tín hiệu, hoàn tất shutdown theo quy trình và **đã thật sự stopped**, cold copy có thể là một lựa chọn. Nhưng nếu quá thời gian chờ và tiến trình bị kill, mất điện hoặc có tablespace ngoài volume đang copy, phải đánh giá lại mức nhất quán của bản sao.

Với database production, ưu tiên **công cụ native** hoặc quy trình physical backup/snapshot được vendor hỗ trợ, thay vì mặc định rằng “container dừng” là đủ trong mọi trường hợp.

## 4. Những dạng dữ liệu thường có trong một stack Compose

```mermaid
flowchart LR
    U["Người dùng"] --> A["API"]
    A --> DB[("PostgreSQL\nnguồn dữ liệu")]
    A --> FS[("File uploads\nnamed volume")]
    A --> C[("Redis cache")]
    A --> Q[["RabbitMQ queue"]]
    Q --> W["Worker"]
    W --> DB
```

| Nguồn dữ liệu | Dữ liệu nên được giữ? | Cách backup cần đánh giá | Bẫy thường gặp |
| --- | --- | --- | --- |
| **Static assets từ image** | Có thể tái tạo từ image/repository | Source control, image digest, artifact store | Backup volume không thay source/build |
| **File uploads** | Thường **có** | File backup/snapshot có coordination và versioning; cân nhắc object storage | DB lưu metadata ở thời điểm khác file |
| **PostgreSQL** | **Có** | `pg_dump`, `pg_basebackup`, PITR, snapshot được phối hợp | Tar PGDATA nóng hoặc thiếu WAL/tablespace |
| **Redis cache tái tạo được** | Có thể **không cần** backup dữ liệu cache | Khởi tạo lại từ DB, tùy SLA | Nhầm cache với nguồn dữ liệu |
| **Redis làm nguồn dữ liệu chính** | **Có** | RDB/AOF/replication và backup theo tài liệu Redis | Copy file AOF/RDB đang được ghi không đúng quy trình |
| **RabbitMQ** | Tùy message durability và yêu cầu | Backup/replication/quorum/definitions theo RabbitMQ | Chỉ export definitions **không** giữ lại mọi message |
| **Application config/secrets** | Phải khôi phục được | Git cho config không nhạy cảm; secret manager/backup mã hóa cho secrets | Lưu secret plaintext cùng public artifact |
| **Logs/metrics** | Theo retention và audit policy | Log collector/backup riêng khi cần | Giữ log mà không có DB thì không phục hồi nghiệp vụ |

**Nguyên tắc:** nên có **danh mục nguồn dữ liệu** trước khi viết lệnh backup. Một service có thể sở hữu nhiều loại dữ liệu với yêu cầu RPO/RTO khác nhau.

## 5. Chọn công cụ backup PostgreSQL theo mục đích

| Phương pháp | Loại backup | Có thể backup online khi DB ghi? | Điểm mạnh | Hạn chế chính |
| --- | --- | --- | --- | --- |
| `pg_dump -Fc` | Logical, theo **một database** | **Có** | Snapshot nhất quán; restore linh hoạt, chọn đối tượng, khả năng chuyển phiên bản theo giới hạn | Không tự backup globals/roles/cluster-wide config; restore lớn có thể chậm; không phải PITR |
| `pg_dumpall` | Logical toàn cluster ở mức các database/globals | Có, nhưng **không mặc nhiên một snapshot atomic chung của mọi database** | Hữu ích cho roles, tablespaces, các database | Full logical dump có thể rất lớn; phải xét nhất quán liên-database |
| `pg_basebackup` | Physical online backup của PostgreSQL cluster | **Có**, khi cấu hình đúng | Tạo base backup phù hợp recovery; hỗ trợ WAL đi kèm theo tùy chọn | Ràng buộc phiên bản, quyền replication, storage/retention; riêng base backup chưa tự là hệ thống PITR |
| Snapshot storage được phối hợp | Physical/block-level | **Có thể**, theo quy trình DB/storage | Nhanh ở tầng hạ tầng, hữu ích với volume lớn | Cần đồng bộ WAL/data/tablespace; backend-specific; kiểm chứng restore |
| Cold copy PGDATA đầy đủ | Physical offline | **Không**; yêu cầu DB dừng sạch | Khái niệm đơn giản khi đã shutdown đúng | Có downtime; khó với tablespaces, quyền, version; không có PITR mặc định |
| Tar/cp khi DB đang ghi | File copy không phối hợp | Lệnh chạy được nhưng **không có bảo đảm backup nhất quán** | Không nên coi là phương pháp DB backup | Có thể trả về file không khôi phục được |

### 5.1. pg_dump có snapshot nhất quán nhưng không “đóng băng cả hệ thống”

`pg_dump` sử dụng cơ chế MVCC để lấy một snapshot nhất quán của **database được dump**. Điều đó giúp dữ liệu đã commit phù hợp xuất hiện trong backup, còn transaction chưa commit tại snapshot không bị trộn nửa vời.

Nhưng:

- Những thay đổi **commit sau mốc snapshot** có thể không có trong dump, dù đến lúc `pg_dump` xong ứng dụng đã có thêm hàng nghìn row. Đây là **hành vi đúng**.
- `pg_dump` không tự backup **roles/globals** của cluster, credential tại hệ thống ngoài, file uploads, Redis/queue hay phiên bản image.
- Các thay đổi schema/DDL đồng thời có thể gây xung đột locking hoặc làm dump fail; nên có chính sách migration/backup window phù hợp.
- Một dump một DB không tự cung cấp **point-in-time recovery (PITR)** cho mọi thời điểm.
- Dump có thể chứa dữ liệu cá nhân và bí mật nghiệp vụ; phải bảo vệ như dữ liệu gốc.

### 5.2. pg_basebackup và WAL cho physical recovery

Một ví dụ **minh họa khái niệm, KHÔNG runnable từ lab nếu chưa cấu hình replication user và pg_hba**:

```bash
pg_basebackup \
  -h db \
  -U replication_user \
  -D /secure-backups/base \
  -F p \
  -X stream \
  -P
```

Công cụ PostgreSQL sẽ sao lưu cluster vật lý theo giao thức được hỗ trợ và với `-X stream` có thể mang WAL cần thiết theo cách tương ứng. Vận hành thực tế còn cần:

- Replication role và phương thức xác thực phù hợp.
- Đủ quyền đọc/ghi nơi lưu backup, dung lượng, băng thông và cấu hình WAL.
- Tính đúng đắn của archive/retention, điểm bắt đầu/điểm kết thúc backup.
- Phiên bản tương thích khi restore.
- Diễn tập recover vào cluster **riêng**.

Nếu cần **PITR**, phải có **base backup + WAL archive/retention + cấu hình recovery** thích hợp. Không được hứa “backup mỗi đêm với pg_dump là có thể khôi phục đến từng giây”.

### 5.3. Vai trò và metadata ngoài một database

Với `pg_dump -Fc -d appdb`, dữ liệu ứng dụng nằm trong archive. Nhưng **role definitions** và một số globals của cluster nằm ngoài phạm vi đó.

Một quy trình đầy đủ có thể sao lưu globals riêng:

```bash
# Minh họa trên một cluster có đủ quyền.
docker compose exec -T db pg_dumpall -U lab --globals-only \
  > backups/globals.sql
```

Tệp này có thể chứa **role metadata và password hashes**; phải mã hóa, phân quyền và xử lý đúng chính sách. Khi restore vào cluster mới, cần cân nhắc thứ tự tạo roles/extensions/tablespaces cùng quyền sở hữu. Lab bên dưới dùng `--no-owner --no-acl` để đơn giản hóa restore vào user test, **không đại diện đầy đủ cho quyền production**.

## 6. Quy tắc an toàn trước khi làm lab

Lab sẽ có:

- Một `db` PostgreSQL 16 với **named volume `pg-data`**.
- Một service `writer` dùng cùng PostgreSQL qua **TCP/service DNS**, chạy các transaction chuyển số dư và ghi event; **không** mount PGDATA.
- Một named volume `assets-data` chứa tệp tĩnh để thực hành file backup bằng `tar`.
- Một named volume `assets-restored` để kiểm tra giải nén **vào nguồn khác**.
- Một thư mục host `./backups` để chứa archive file và logical dump DB.
- **Một Compose project thứ hai** cho restore validation PostgreSQL.

**Không** đọc/chép trực tiếp `/var/lib/postgresql/data` khi DB đang chạy. Không dùng file backup thật của công ty, không dùng credential production. Chỉ dọn `down -v` trên **project test chắc chắn được phép xóa**.

### 6.1. Cấu trúc tệp

```text
backup-consistency-lab/
├── compose.yaml
├── .gitignore
├── secrets/
│   └── db_password.txt
└── backups/
    ├── assets.tar.gz        # được tạo sau
    └── labdb.dump           # được tạo sau
```

Tạo thư mục và secret giả. Ví dụ trên **POSIX shell**:

```bash
mkdir -p secrets backups
printf 'backup-lab-password-not-real\n' > secrets/db_password.txt
chmod 600 secrets/db_password.txt
```

Tạo `.gitignore`:

```gitignore
secrets/
backups/
.env
__pycache__/
```

**Lưu ý:** `.gitignore` chỉ ngăn commit file chưa được Git theo dõi. Nếu secret hoặc backup thật đã bị commit/publish, cần thu hồi/rotation credential, xử lý lịch sử/ACL và đánh giá data exposure.

## 7. compose.yaml hoàn chỉnh cho bài thực hành

Tạo `compose.yaml`:

```yaml
name: backup-consistency-lab

services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_DB: labdb
      POSTGRES_USER: lab
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - pg-data:/var/lib/postgresql/data
    networks:
      - backend
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U $$POSTGRES_USER -d $$POSTGRES_DB"]
      interval: 5s
      timeout: 3s
      retries: 15
      start_period: 10s
    stop_grace_period: 30s

  writer:
    image: postgres:16-alpine
    profiles: ["load"]
    depends_on:
      db:
        condition: service_healthy
    networks:
      - backend
    secrets:
      - db_password
    environment:
      PGHOST: db
      PGDATABASE: labdb
      PGUSER: lab
    entrypoint: ["/bin/sh", "-ec"]
    command:
      - |
        export PGPASSWORD="$$(cat /run/secrets/db_password)"
        i=0
        while [ "$$i" -lt 60 ]; do
          psql -v ON_ERROR_STOP=1 -c "
            BEGIN;
            UPDATE accounts SET balance = balance - 1 WHERE name = 'A';
            UPDATE accounts SET balance = balance + 1 WHERE name = 'B';
            INSERT INTO events (note) VALUES ('transfer');
            COMMIT;
          " > /dev/null
          i=$$((i + 1))
          sleep 0.25
        done
        echo "writer-completed: 60 committed transfers"

  files-seed:
    image: alpine:3.20
    profiles: ["files"]
    volumes:
      - assets-data:/data
    command:
      - sh
      - -ec
      - |
        mkdir -p /data/public
        printf 'release-v1\n' > /data/public/version.txt
        printf 'immutable-asset\n' > /data/public/banner.txt
        echo "file-seed: PASS"

  files-backup:
    image: alpine:3.20
    profiles: ["files"]
    volumes:
      - assets-data:/source:ro
      - ./backups:/backup
    command:
      - sh
      - -ec
      - |
        tar -C /source -czf /backup/assets.tar.gz .
        tar -tzf /backup/assets.tar.gz
        echo "file-backup: PASS"

  files-restore:
    image: alpine:3.20
    profiles: ["files"]
    volumes:
      - assets-restored:/target
      - ./backups:/backup:ro
    command:
      - sh
      - -ec
      - |
        tar -C /target -xzf /backup/assets.tar.gz
        test "$(cat /target/public/version.txt)" = "release-v1"
        echo "file-restore: PASS"

networks:
  backend:
    internal: true

volumes:
  pg-data:
  assets-data:
  assets-restored:

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

### 7.1. Đọc các service và volume

| Phần | Nhiệm vụ | Điều cần nhớ |
| --- | --- | --- |
| `db` | PostgreSQL giữ database nghiệp vụ | Chỉ có một PostgreSQL server sở hữu PGDATA |
| `pg-data` | Named volume cho PostgreSQL | Không phải backup, không tự nhân bản qua host |
| `writer` | Client transaction qua `db:5432` | Không mount PGDATA trực tiếp |
| `files-seed` | Viết **tệp tĩnh mẫu** vào `assets-data` | Chạy và kết thúc trước lúc backup |
| `files-backup` | Mount source `assets-data` read-only và tar vào host | Đúng khi **không còn writer** sửa file nguồn |
| `files-restore` | Giải nén vào **named volume khác** | Kiểm chứng file archive độc lập |
| `backend.internal` | Kết nối nội bộ giữa db và writer | Không thay xác thực/trust boundary của Docker Engine |
| `secrets.db_password` | Mount secret file cho DB và writer | File gốc còn trên host, không tự rotation |
| Profiles `load/files` | Không chạy job một lần trong startup mặc định | Gọi target bằng `run --rm` hoặc bật profile rõ ràng |

Các file archive trong `./backups` được ghi lên **host của lab**, không tự thành bản backup ngoài host. Trên máy thật, phải chuyển chúng sang nơi lưu độc lập, bảo vệ quyền và có lịch retention.

### 7.2. Tại sao sử dụng `$$` trong shell script nằm trong Compose?

Trong `compose.yaml`, Compose xử lý nội suy biến trước khi container chạy. Ví dụ:

```yaml
export PGPASSWORD="$$(cat /run/secrets/db_password)"
i=$$((i + 1))
```

Dấu `$$` trong Compose YAML tạo ra **một dấu `$`** được chuyển nguyên cho shell ở **bên trong container**, nhờ đó `$()` và `$((...))` được đánh giá khi writer thực thi, không bị Compose hiểu nhầm là nội suy trên host.

Trong file shell script thông thường **không đi qua Compose interpolation**, ta sẽ dùng một dấu `$`. Không sao chép cú pháp `$$` này một cách máy móc vào script shell chạy trên host.

### 7.3. Giới hạn an toàn của file secret trong lab

Writer đọc file secret rồi đưa mật khẩu vào biến `PGPASSWORD` của process đang chạy. Đó là **cách tiện cho bài lab với mật khẩu giả**, không phải mô hình quản lý secret lý tưởng cho production: process environment và log/debug tools có thể mang rủi ro lộ giá trị. Khi triển khai thật, cân nhắc libpq password file, secret manager, quyền tối thiểu và chính sách rotation.

## 8. Phần A — Backup file tĩnh bằng tar rồi restore sang volume khác

### 8.1. Preflight

Đứng trong thư mục `backup-consistency-lab` và chạy:

```bash
docker compose version
docker compose config --quiet
```

Nếu Compose không truy cập Docker Engine, sửa runtime/permissions trước. Nếu `config --quiet` báo thiếu `secrets/db_password.txt` hoặc thư mục cấu hình, tạo file đúng vị trí; không dùng `down -v` để che lỗi.

### 8.2. Khởi tạo assets, backup và restore

Chạy **theo thứ tự**:

```bash
docker compose run --rm files-seed
docker compose run --rm files-backup
docker compose run --rm files-restore
```

Kết quả mong đợi:

```text
file-seed: PASS
./
./public/
./public/version.txt
./public/banner.txt
file-backup: PASS
file-restore: PASS
```

Thứ tự/định dạng các dòng `tar -tzf` có thể khác nhau. Điều cần xác nhận là:

1. `files-seed` đã hoàn tất và không còn writer thay đổi tệp.
2. `files-backup` tạo `backups/assets.tar.gz` từ một source read-only mount.
3. `files-restore` đọc archive và giải nén vào `assets-restored`, **khác** `assets-data`.
4. Giá trị `version.txt` khôi phục đúng `release-v1`.

**Đây là file-level backup có cơ sở** vì ta biết dữ liệu file **đã ổn định trước khi copy**, không phải vì tar tự hiểu tính nhất quán của ứng dụng.

### 8.3. Những gì tar không đảm bảo

- Nếu `files-seed` chạy lại hoặc một writer khác thay `assets-data` trong lúc tar, tính nhất quán liên-file **không tự được bảo đảm**.
- `:ro` chỉ ngăn **container backup** ghi vào nguồn; container khác có mount RW vẫn có thể sửa.
- Tar archive có thể cần bảo toàn owner, permission, symlink, xattrs/ACL tùy hệ thống và tùy phiên bản `tar`; không giả định mọi metadata đặc biệt đều được lưu mặc định.
- Việc giải nén vào volume **không trống** có thể để lại tệp cũ không có trong backup. Bài lab kỳ vọng target mới.
- Tệp backup nằm trên host cùng máy với nguồn; nếu host mất, cả hai có thể mất.

**Nếu dữ liệu là file upload thay đổi liên tục**, phải thiết kế quiesce writer, versioning/immutable object keys, snapshot phù hợp hoặc phối hợp với DB metadata. Không áp dụng “tar liên tục và hy vọng” cho nguồn dữ liệu quan trọng.

## 9. Phần B — Tạo transaction trong PostgreSQL rồi backup logic

### 9.1. Khởi động database

Chạy:

```bash
docker compose up -d --wait db
docker compose ps
```

Kỳ vọng `db` chạy và báo `healthy`. Nếu Compose CLI chưa hỗ trợ `--wait`, dùng `up -d db` và xem `ps`/health/log. `pg_isready` chỉ chứng minh PostgreSQL sẵn sàng nhận kết nối theo phép thử; nó **không chứng minh schema đã được tạo**.

### 9.2. Tạo schema và dữ liệu ban đầu

Từ **POSIX shell**, nhập SQL qua STDIN vào container database:

```bash
docker compose exec -T db psql -U lab -d labdb -v ON_ERROR_STOP=1 <<'SQL'
CREATE TABLE accounts (
    name TEXT PRIMARY KEY,
    balance BIGINT NOT NULL CHECK (balance >= 0)
);

INSERT INTO accounts (name, balance)
VALUES ('A', 1000), ('B', 1000);

CREATE TABLE events (
    id BIGSERIAL PRIMARY KEY,
    note TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
SQL
```

**Chỉ chạy block này một lần trên database mới.** Nếu bạn đã chạy rồi, `CREATE TABLE accounts` sẽ báo trùng; không dùng `down -v` để “sửa nhanh” khi đang có dữ liệu cần giữ.

Kiểm tra:

```bash
docker compose exec db psql -U lab -d labdb \
  -c "SELECT name, balance FROM accounts ORDER BY name;"

docker compose exec db psql -U lab -d labdb \
  -c "SELECT sum(balance) AS total_balance FROM accounts;"
```

Kỳ vọng ban đầu:

```text
A = 1000, B = 1000
total_balance = 2000
```

Tổng số dư là một **invariant** hữu ích để kiểm tra sau restore; nếu chỉ so file size, ta không chứng minh được tính đúng đắn của transaction.

### 9.3. Cho writer ghi 60 transaction trong nền

```bash
docker compose --profile load up -d writer
docker compose --profile load ps -a
docker compose --profile load logs --tail=20 writer
```

Worker thực hiện 60 transaction, mỗi transaction:

1. Trừ 1 từ tài khoản A.
2. Cộng 1 vào tài khoản B.
3. Ghi một event.
4. Commit.
5. Ngủ ngắn rồi tiếp tục.

Bởi vì cả ba câu lệnh nằm trong một transaction, **cơ sở dữ liệu duy trì invariant tổng số dư = 2000** ở các trạng thái đã commit. Worker hoàn tất sau một khoảng thời gian; `ps -a` có thể hiển thị `Exited (0)` khi xong.

**Lưu ý về timing:** bài không bắt buộc `pg_dump` phải bắt đầu đúng vào một transaction nhất định. Nếu worker đã xong trước khi dump, snapshot vẫn nhất quán nhưng bạn chưa quan sát concurrency thật. Để thử dưới tải, bắt đầu dump ngay sau `up -d writer` hoặc chạy lại với một project disposable mới/thiết kế writer dài hơn.

### 9.4. Tạo bản dump nhất quán trong khi writer có thể còn ghi

Dùng lệnh **binary-safe trên POSIX shell**, lưu vào file tạm rồi đổi tên khi dump thành công:

```bash
set -e

docker compose exec -T db \
  pg_dump -U lab -d labdb --format=custom \
  > backups/labdb.dump.partial

test -s backups/labdb.dump.partial
mv backups/labdb.dump.partial backups/labdb.dump
```

**Vì sao đây là backup database đúng cơ chế?**

- `pg_dump` truy vấn PostgreSQL qua giao thức DB và dùng snapshot logic nhất quán.
- `-Fc` (custom format) phù hợp cho `pg_restore` và chọn đối tượng khi cần.
- `docker compose exec -T` **tắt pseudo-TTY**: output binary không bị TTY định dạng hoặc làm hỏng.
- Redirection `> backups/labdb.dump.partial` ghi byte vào file **trên host**, không phải volume PGDATA.
- `test -s` chỉ xác minh tệp có dữ liệu. **Nó chưa chứng minh có thể restore**; phần sau mới kiểm tra điều đó.
- `mv` sau lệnh thành công giúp không để bản dump lỗi dở dang mang tên chính thức `labdb.dump`.

**Windows:** Windows PowerShell 5.1 không phải môi trường phù hợp để mặc định redirect một binary stream từ native command ra file vì có nguy cơ biến đổi bytes. Hãy dùng WSL/Linux/terminal đã kiểm chứng chuyển byte nguyên vẹn, hoặc một quy trình backup đã được kiểm thử riêng. PowerShell 7 có hành vi redirection khác theo phiên bản; đừng suy luận mọi phiên bản đều binary-safe.

### 9.5. Kiểm tra archive ở mức cấu trúc

```bash
docker compose exec -T db pg_restore --list \
  < backups/labdb.dump
```

Danh sách cần chứa các đối tượng tương ứng `accounts` và `events` (và các metadata liên quan). Lệnh liệt kê TOC này giúp phát hiện file format không đọc được nhưng **chưa chứng minh schema/dữ liệu có thể restore và chạy ứng dụng**.

Để xem worker đã hoàn tất và dữ liệu nguồn hiện tại:

```bash
docker compose --profile load ps -a
docker compose --profile load logs --tail=30 writer

docker compose exec db psql -U lab -d labdb \
  -c "SELECT sum(balance) AS total_balance FROM accounts;"

docker compose exec db psql -U lab -d labdb \
  -c "SELECT count(*) AS event_count FROM events;"
```

Sau đủ 60 transaction thành công, dữ liệu nguồn dự kiến:

```text
A = 940, B = 1060, total_balance = 2000
event_count = 60
```

Nếu dump được tạo giữa lúc writer còn làm việc, bản backup có thể chứa **ít hơn 60 events**. Đây là điều **đúng và dự kiến**: snapshot được chốt trước khi worker hoàn thành. Không dùng chênh lệch row count giữa bản dump và DB nguồn **sau vài giây** như bằng chứng dump hỏng.

## 10. Phần C — Restore vào một Compose project hoàn toàn khác

**Đây là bước quan trọng nhất của bài lab.** Thay vì ghi đè database gốc, ta tạo project `backup-restore-check` từ **cùng file `compose.yaml`** nhưng sử dụng **project name khác**. Named volume `pg-data` của project mới được Compose tạo riêng; DB nguồn ở project mặc định vẫn còn nguyên.

### 10.1. Tạo database đích trống

```bash
docker compose -p backup-restore-check config --quiet
docker compose -p backup-restore-check up -d --wait db
docker compose -p backup-restore-check ps
```

Kỳ vọng PostgreSQL đích khỏe mạnh. File `compose.yaml` không có `ports` cho db, nên **hai PostgreSQL containers** có thể cùng nghe cổng **5432 nội bộ** trên hai project networks khác nhau mà không xung đột host port.

**Không nhầm hai database:** muốn thao tác nguồn dùng `docker compose ...` (project `backup-consistency-lab`); muốn thao tác đích luôn dùng `docker compose -p backup-restore-check ...`. Nếu đổi tên project giữa restore và cleanup, có thể xóa sai volume hoặc để lại dữ liệu cần dọn.

### 10.2. Khôi phục custom-format dump

Trên POSIX shell:

```bash
docker compose -p backup-restore-check exec -T db \
  pg_restore -U lab -d labdb \
  --no-owner --no-acl --exit-on-error \
  < backups/labdb.dump
```

Giải thích:

- `pg_restore` đọc binary archive từ **STDIN** và thực thi các lệnh tạo schema/nạp dữ liệu vào database đích.
- `--no-owner --no-acl` đơn giản hóa quyền khi restore vào cluster test; **không** mang lại đầy đủ quyền/roles của production.
- `--exit-on-error` giúp phát hiện vấn đề ngay, không lờ các lỗi SQL.
- **Đích phải là database mới/trống trong lab.** Nếu chạy lại lệnh khi schema đã tồn tại, có thể báo lỗi trùng đối tượng; đừng thêm `--clean` lên production theo thói quen.

Không sử dụng lệnh này với project nguồn trừ khi bạn chủ động thiết kế một kịch bản restore có backup và quyền sở hữu rõ. **Thực hành backup/restore không được phá dữ liệu nguồn.**

### 10.3. Kiểm tra logic và invariant sau restore

```bash
docker compose -p backup-restore-check exec db \
  psql -U lab -d labdb \
  -c "SELECT name, balance FROM accounts ORDER BY name;"

docker compose -p backup-restore-check exec db \
  psql -U lab -d labdb \
  -c "SELECT sum(balance) AS total_balance FROM accounts;"

docker compose -p backup-restore-check exec db \
  psql -U lab -d labdb \
  -c "SELECT count(*) AS event_count FROM events;"
```

**Kết quả cần có:**

1. Có đúng các bảng `accounts` và `events`.
2. Hai tài khoản tồn tại với số dư không âm.
3. **`sum(balance) = 2000`**, dù dump có thể bắt đầu giữa quá trình chuyển khoản.
4. Số event được restore phản ánh **một mốc snapshot hợp lệ**, có thể nhỏ hơn số event cuối cùng ở nguồn.
5. Các ID/khóa, constraints và sequence cần thiết tồn tại; trong lab có `events.id` kiểu `BIGSERIAL`.

Kiểm tra invariant là bằng chứng tốt hơn kiểm tra `ls -lh backups/labdb.dump`. Với hệ thống thật, cần kiểm tra thêm **khóa ngoại, unique constraints, row count theo bảng quan trọng, application smoke test và quyền**.

### 10.4. Dọn project restore-test, không động đến nguồn

Chỉ sau khi xác minh **project `backup-restore-check` là môi trường disposable**:

```bash
docker compose -p backup-restore-check down -v
```

Lệnh này xóa named volumes thuộc **project kiểm chứng**. Nó **không phải** lệnh cleanup chung cho project nguồn; đặc biệt không copy/paste thiếu `-p backup-restore-check`.

Muốn dừng nguồn nhưng **giữ dữ liệu và file backup**:

```bash
docker compose --profile load --profile files down
```

Nếu sau khi kết thúc lab muốn xóa **tất cả dữ liệu giả của project nguồn**, chỉ thực hiện khi biết đúng project, volume được phép xóa và archive đã được chuyển ra nơi lưu mong muốn:

```bash
# CẢNH BÁO: có thể xóa pg-data, assets-data, assets-restored của nguồn.
# Chỉ dùng cho dữ liệu giả ở project lab.
docker compose --profile load --profile files down -v
```

**Không nhầm `down -v` với sao lưu:** lệnh đó có thể **xóa dữ liệu**, không tạo bản backup.

## 11. Mức bảo đảm của ví dụ và giới hạn cần nhận biết

### 11.1. Tại sao restore đạt invariant nhưng vẫn không bảo đảm mọi thứ?

Trong lab, invariant `sum(balance)=2000` có thể chứng minh một phần tính nhất quán transaction. Nhưng nó **không chứng minh**:

- Mọi bảng, extension, role, tablespace hoặc file upload đã được backup.
- Quy trình phục hồi đầy đủ dưới sự cố mất cả host đạt RTO.
- Dữ liệu đích nhận được mọi transaction sau thời điểm dump bắt đầu.
- Quyền production, firewall/TLS, credential rotation hay kết nối ứng dụng hoạt động.
- Một Redis/RabbitMQ bên ngoài cũng có snapshot tương ứng thời điểm DB.

**Đánh giá backup theo tập yêu cầu đầy đủ**, không theo duy nhất một truy vấn SQL thành công.

### 11.2. Tại sao file backup có thể rất nhanh nhưng restore chậm?

File copy hoặc storage snapshot có thể ít phải parse dữ liệu hơn logical dump. Nhưng **RTO** phụ thuộc vào:

- Kích thước dữ liệu và băng thông tải backup.
- Tốc độ giải mã/giải nén, ghi disk/IOPS.
- Lượng WAL cần replay.
- Thời gian tạo lại indexes/constraints trong logical restore.
- Cài hệ điều hành/Engine, kéo image đúng version.
- DNS, secrets, quyền truy cập, migration và application verification.

Bản backup nhanh nhất chưa chắc giúp **khôi phục dịch vụ nhanh nhất**. Hãy đo bằng restore drill, không bằng thời gian tạo archive đơn lẻ.

### 11.3. “DB online” và “backup không làm chậm ứng dụng” là hai chuyện

`pg_dump` có thể chạy khi ứng dụng vẫn ghi, nhưng nó vẫn sử dụng CPU, disk I/O, bandwidth, lock và các tài nguyên của database. Một dump dài hoặc tải nặng có thể ảnh hưởng latency, retention của old row versions và hành vi maintenance. Hãy chọn cửa sổ, giới hạn tải và quan sát tác động ở hệ thống thật.

## 12. Nhiều nguồn dữ liệu: consistency vượt ra ngoài một PostgreSQL

Giả sử một job gồm:

1. API nhận file và lưu vào named volume `uploads`.
2. API ghi metadata file vào PostgreSQL.
3. API publish message sang RabbitMQ để worker xử lý.

Một `pg_dump` của PostgreSQL là nhất quán **trong database**, nhưng một file copy của `uploads` tại thời điểm khác và export RabbitMQ definitions không tạo ra **snapshot nhất quán cho toàn bộ ứng dụng**.

```mermaid
sequenceDiagram
    participant A as API
    participant F as Upload volume
    participant D as PostgreSQL
    participant Q as RabbitMQ
    A->>F: Ghi file X
    A->>D: INSERT metadata X
    Note over F,D: Backup file và DB có thể ở hai mốc khác nhau
    A->>Q: Publish job X
```

Những trạng thái lỗi có thể gặp sau restore:

- DB có row trỏ đến file X nhưng file X chưa nằm trong backup.
- File X có trong backup nhưng metadata DB chưa commit ở mốc snapshot.
- DB đánh dấu job `queued` nhưng message không tồn tại trong broker được phục hồi.
- Worker đã xử lý message trước khi sự cố nhưng sau restore có thể nhận lại → cần **idempotency**.

### 12.1. Hướng phối hợp application-consistent backup

Tùy mức RPO/RTO, tổ chức có thể:

1. **Quiesce write path:** tạm ngừng tạo/cập nhật dữ liệu có liên quan, chờ các giao dịch còn dang dở hoàn tất.
2. **Chốt một mốc logic:** transaction ID, application checkpoint, message offset hoặc cơ chế tương đương.
3. **Backup đồng bộ:** DB snapshot và file/object metadata theo cùng quy trình đã thiết kế.
4. **Đảm bảo dữ liệu ngoài DB có thể đối chiếu:** immutable object keys, versioning, transaction outbox hoặc event log.
5. **Khởi động lại writer**, theo dõi lỗi sau thời gian freeze.
6. **Restore thử toàn hệ thống**, không chỉ riêng DB.
7. Ghi thời điểm, phạm vi, backup ID, image/schema version và dữ liệu nào chưa bao gồm.

Không có một lệnh `docker compose pause` hay `docker compose stop` duy nhất có thể tự tạo transaction phân tán cho mọi service. Hãy thiết kế quiesce/checkpoint theo **ngữ nghĩa ứng dụng**.

### 12.2. Phân biệt cache với nguồn sự thật

Nếu Redis chỉ cache dữ liệu có thể tính lại từ PostgreSQL, thường có thể **khởi động với cache trống** sau restore. Nhưng nếu Redis là nguồn state quan trọng (session, queue, rate-limit, counters không lưu nơi khác), phải có phương án persistence/backup phù hợp.

Tương tự, **RabbitMQ definitions export** chỉ lưu cấu hình/tài nguyên broker tương ứng; không coi nó là bản backup đầy đủ của mọi message. Cơ chế backup RabbitMQ cần đọc tài liệu version và queue type, đồng thời lên kế hoạch message durability/replication/replay.

## 13. RPO, RTO và lịch sao lưu: thiết kế từ mục tiêu ngược về công cụ

- **RPO (Recovery Point Objective):** lượng dữ liệu theo **thời gian** có thể chấp nhận mất khi restore.
- **RTO (Recovery Time Objective):** thời gian tối đa mục tiêu để dịch vụ trở lại hoạt động sau sự cố.
- **Retention:** bao lâu giữ mỗi mốc backup; không đồng nghĩa RPO.
- **Recovery verification:** cách chứng minh dữ liệu/ứng dụng sau restore đáp ứng mục tiêu.

Ví dụ minh họa, **không phải SLA chung**:

| Nhu cầu | Phương án nên cân nhắc | Câu hỏi kiểm tra |
| --- | --- | --- |
| Data demo có thể tạo lại | Backup file tùy nhu cầu hoặc không backup | Chấp nhận mất gì? Ai sẽ tái tạo? |
| Công cụ nội bộ cần restore về đêm trước | Logical dump định kỳ + lưu off-host | Khoảng mất dữ liệu từ dump cuối có được chấp nhận? |
| DB giao dịch cần RPO ngắn | Physical base backup + WAL archiving/PITR hoặc managed DB | Đã thử recovery tới mốc chỉ định chưa? |
| Nhiều file upload kèm metadata DB | Quiesce/versioning và đồng bộ backup DB-file | Có row mồ côi/file mồ côi sau restore không? |
| Cần phục hồi trong ít phút | HA/standby hoặc managed service và DR workflow | Cấp host, restore và chuyển traffic thực tế mất bao lâu? |

### 13.1. Vì sao backup mỗi ngày chưa chắc đáp ứng RPO một giờ?

Nếu backup lúc 00:00, sự cố xảy ra lúc 23:59 và chỉ có bản sao lúc 00:00, lượng dữ liệu có thể mất gần một ngày. **RPO phải dựa trên lịch backup/WAL và dữ liệu đã kiểm tra**, không dựa trên cảm giác rằng “ngày nào cũng có backup”.

### 13.2. 3-2-1 như một nguyên tắc thiết kế

Có thể xem **3-2-1** là nguyên tắc tham khảo: nhiều bản sao, không đặt tất cả ở cùng phương tiện/miền sự cố và có ít nhất một bản sao độc lập vị trí. Cần điều chỉnh theo chính sách tổ chức, mã hóa, immutability, quyền xóa và khả năng lấy lại khi mất credential/host.

Trong Compose:

- Named volume **không phải** một bản sao độc lập nếu nó chứa dữ liệu gốc.
- File `backups/labdb.dump` nằm trên **cùng host** cũng không độc lập trước lỗi host.
- Object storage khác vùng/tài khoản hoặc kho backup được bảo vệ có thể phù hợp hơn nếu được cấu hình đúng.
- Quyền xóa của tài khoản vận hành không nên tự động xóa được mọi bản backup mà không có kiểm soát, nếu rủi ro ransomware/xóa nhầm là quan trọng.

## 14. Bảo mật cho dữ liệu backup và secrets

Backup có thể chứa **toàn bộ dữ liệu nhạy cảm của ứng dụng**, đôi khi còn nhạy cảm hơn vì nó chứa lịch sử/metadata trên diện rộng. Cần:

- **Mã hóa khi lưu và khi truyền**, quản lý khóa riêng theo policy; không lưu password mã hóa chung chỗ với archive mà ai cũng truy cập được.
- Quyền đọc/ghi/xóa tối thiểu. Một account dùng ghi backup không nhất thiết phải có quyền xóa mọi phiên bản.
- Retention và deletion có audit; backup hết hạn phải được hủy theo chính sách dữ liệu.
- Không upload dump DB vào public CI artifact, ticket/chat hoặc thư mục repository.
- Không hard-code password DB vào shell command, Compose YAML, `env_file` được commit hoặc tên archive.
- Không chia sẻ `docker compose config`/`docker inspect` thô khi có thông tin nhạy cảm.
- Kiểm tra máy restore **tách biệt quyền**, không dùng production secrets trên môi trường test thiếu bảo vệ.
- Có chính sách **restore access** và ghi ai đã truy xuất/khôi phục backup.

**Compose secrets không tự backup/rotation:** nếu `secrets/db_password.txt` chỉ nằm trên host hỏng, bạn có thể mất khả năng khôi phục kết nối dù có dump. Secret manager/kho backup secrets phải được thiết kế riêng; khôi phục DB ở môi trường mới cũng có thể cần tạo credential/role phù hợp thay vì sao chép mọi secret cũ.

## 15. Kiểm chứng backup: từ “có file” đến “khôi phục được nghiệp vụ”

Một chuỗi kiểm chứng mạnh hơn nên đi theo cấp độ:

```mermaid
flowchart TD
    A["Backup job kết thúc exit=0"] --> B["Archive tồn tại, kích thước hợp lý"]
    B --> C["Kiểm tra checksum/TOC và lưu metadata"]
    C --> D["Restore sang môi trường riêng"]
    D --> E["Kiểm tra schema, constraints, invariant"]
    E --> F["Chạy app smoke/integration test"]
    F --> G["Đo RTO/RPO thực tế và lưu biên bản"]
```

### 15.1. Bảng bằng chứng

| Bằng chứng | Có thể kết luận | Chưa thể kết luận |
| --- | --- | --- |
| Lệnh tar/pg_dump exit 0 | Công cụ không phát hiện lỗi trong lần chạy | Archive chắc chắn restore được |
| File backup khác 0 byte | Có dữ liệu được ghi | Dữ liệu đầy đủ hoặc đúng mốc |
| Checksum khớp | Byte archive không bị đổi trong quá trình lưu/truyền đã kiểm tra | Dữ liệu gốc lúc backup nhất quán |
| `pg_restore --list` đọc được | TOC format nhận diện được | Khôi phục thực tế không lỗi và ứng dụng chạy |
| Restore vào DB mới thành công | Schema/data được nạp theo quy trình test | Tất cả business invariants/permissions hợp lệ |
| SQL invariant + smoke pass | Những luồng đã kiểm thử hoạt động | Mọi nghiệp vụ, mọi edge case hoặc DR mục tiêu được đáp ứng |
| Restore drill đo thời gian | Có số liệu RTO thử nghiệm | Tự động bảo đảm mọi sự cố đều nằm trong RTO |

### 15.2. Checksum và manifest

Trên POSIX shell có công cụ hỗ trợ, ví dụ:

```bash
sha256sum backups/labdb.dump > backups/labdb.dump.sha256
sha256sum -c backups/labdb.dump.sha256
```

Trên macOS có thể dùng `shasum -a 256` hoặc công cụ phù hợp; một số hệ thống thiếu `sha256sum`. Giữ **manifest** với backup ID, mốc thời gian, DB version, application schema version, image digest, kết quả công cụ, checksum, nơi lưu, retention và kết quả restore drill.

**Checksum không thay kiểm tra nhất quán.** Nó giúp phát hiện thay đổi byte của archive, không chứng minh những file được lấy từ một transaction snapshot hợp lệ.

### 15.3. Những điều cần thử trong restore drill production

1. Host mới, Docker Engine/Compose và network có được cấp lại đúng cách?
2. Backup và khóa giải mã có lấy được khi host cũ không còn?
3. PostgreSQL version/extension/tablespace/encoding có tương thích?
4. Restore có đủ roles, privileges, schema, sequences, constraints?
5. Dữ liệu liên quan ngoài DB (uploads, Redis/RabbitMQ state) có khớp?
6. API và các service phụ thuộc có kết nối và vượt smoke/integration tests?
7. Người dùng truy cập qua DNS/TLS/ingress mới có thành công?
8. Thời gian và thời điểm dữ liệu cuối được phục hồi là bao nhiêu?
9. Ai xác nhận tính đúng đắn và cho phép chuyển traffic?
10. Có audit, báo cáo và khắc phục các điểm chưa đạt RTO/RPO?

Một bài kiểm tra restore chỉ trên database không phủ nhận giá trị của nó, nhưng **chưa thể gọi là phục hồi toàn ứng dụng**.

## 16. Troubleshooting: lỗi thường gặp khi backup/restore Compose

| Triệu chứng | Nguyên nhân hay gặp | Cách xử lý đúng |
| --- | --- | --- |
| `docker compose config --quiet` fail | Thiếu secret file, sai YAML hoặc path | Sửa file/đường dẫn; không xóa volume |
| `pg_dump` kết thúc với lỗi nhưng có file output | Redirection tạo file trước khi command fail | Ghi `.partial`, kiểm tra exit code và `pg_restore --list` |
| Custom dump bị hỏng trên Windows | PowerShell/TTY thay byte của stream nhị phân | Dùng `exec -T` và POSIX/WSL hoặc công cụ byte-safe đã thử |
| `pg_restore` báo không nhận archive | File sai format, bị truncate hoặc biến đổi bytes | Kiểm tra `pg_restore --list`, checksum và nguồn archive |
| Restore báo `relation already exists` | Target không trống | Tạo project/DB mới; đừng dùng `--clean` vào production vô tình |
| Restore thiếu role/quyền | `pg_dump` không chứa globals | Backup/restore roles và ACL theo quy trình; lab dùng `--no-owner` |
| Đếm events sau restore ít hơn nguồn hiện tại | Dump bắt đầu khi writer chưa hoàn thành | Đây có thể là snapshot đúng; so mốc backup, không so DB ở thời điểm khác |
| Invariant tổng tiền sai | Dữ liệu/logic lỗi, backup không nhất quán hoặc restore hỏng | Chặn cutover; kiểm tra transaction và bản backup khác |
| `tar` file backup thành công nhưng metadata lệch | Writer thay file giữa lúc archive | Quiesce writer, versioning/snapshot phù hợp |
| File khôi phục thiếu nhưng DB có metadata | Mốc file backup và DB backup khác nhau | Backup coordinated, đối chiếu manifest/outbox |
| Copy PGDATA live làm DB không lên | Sao chép các file ở nhiều thời điểm không hỗ trợ | Dùng backup native hoặc cold physical copy đúng quy trình |
| `down -v` làm mất DB | Xóa named volume thuộc project | Chỉ reset data disposable; phục hồi từ backup đã xác minh |
| Project restore trông có dữ liệu nguồn | Dùng nhầm `-p` hoặc external volume chung | Xác minh project name và volume source/labels |
| Dữ liệu trông mất sau đổi project | Named volume được namespace theo project | Kiểm tra volume cũ, không vội xóa |
| Backup và nguồn mất cùng lúc | Backup chỉ lưu trên cùng host | Lưu bản sao ngoài host/một miền sự cố khác |
| Backup job đột ngột chậm | CPU/IOPS, lock/DDL, dung lượng, network | Quan sát logs, tài nguyên, thời gian và window |
| DB restore xong nhưng API fail | Sai credentials/schema/migration/host/service DNS | Xem logs, smoke test, extensions và quyền |
| Secret đổi nhưng DB role password không đổi | Init DB/password file không tự rotate cluster cũ | Thực hiện rotation tại DB và cập nhật client |
| Backup kiểm tra checksum PASS nhưng restore fail | Checksum chỉ kiểm byte, không kiểm restore | Thực hiện restore drill và application tests |
| Restore trên cùng DB nguồn làm mất dữ liệu | Nhầm target/project khi chạy `pg_restore` | Luôn restore test vào DB/project mới, xét owner trước khi thao tác |

### 16.1. Runbook điều tra ngắn

```bash
docker compose config --quiet
docker compose ps -a
docker compose logs --tail=100 db
docker volume ls
docker compose exec db pg_isready -U lab -d labdb
```

Khi kiểm tra file archive:

```bash
ls -lh backups/
docker compose exec -T db pg_restore --list < backups/labdb.dump
```

Không dán nguyên output environment/secret/DB dump lên kênh hỗ trợ không được phép. Với production, hãy kiểm tra backup destination, DB hostname và Docker context trước mọi lệnh `restore` hoặc `down`.

## 17. Checklist thiết kế backup cho dịch vụ Compose

### Xác định dữ liệu và phạm vi

- [ ] Tôi đã liệt kê mọi nguồn dữ liệu: database, upload, object, cache, queue, config, secrets.
- [ ] Biết dữ liệu nào là **nguồn sự thật**, dữ liệu nào có thể dựng lại.
- [ ] Biết file nào đang có writer thay đổi và cần quiesce/snapshot/versioning.
- [ ] Không xem Docker named volume là backup.
- [ ] Không copy PGDATA nóng bằng `cp`/`tar` rồi gọi là consistent backup.
- [ ] Với PostgreSQL, chọn công cụ native phù hợp: logical, physical/PITR hoặc snapshot có phối hợp.

### Tính nhất quán

- [ ] Backup DB có transaction snapshot/physical recovery theo công cụ đã chọn.
- [ ] Nếu cần nhiều DB/file/queue, đã thiết kế **mốc phối hợp** giữa các nguồn.
- [ ] Đã hiểu rằng snapshot crash-consistent khác application-consistent.
- [ ] Đã bao gồm WAL/tablespaces/cluster metadata nếu phương pháp physical backup yêu cầu.
- [ ] Có kế hoạch với schema migration, role/ACL, extension và version compatibility.
- [ ] Có cách kiểm tra business invariants và không so snapshot cũ với DB đang tiến lên như thể chúng phải bằng nhau.

### Vòng đời và bảo mật

- [ ] Backup có bản sao **ngoài host** hoặc miền sự cố độc lập.
- [ ] Có lịch/retention phù hợp RPO và đường restore đáp ứng RTO đã được thử.
- [ ] Có encryption, IAM/least privilege, rotation key và audit.
- [ ] Không lưu dump/secret thật trong Git hoặc public CI artifact.
- [ ] Lệnh backup có kiểm tra exit code, file partial và checksum.
- [ ] Không cho backup từ project này ghi đè volume/DB của project khác.
- [ ] Không dùng `down -v` hoặc `volume prune` trong runbook backup thường xuyên.

### Phục hồi và thử nghiệm

- [ ] Restore đã được chạy ở **môi trường khác**, dùng đúng project ID/volume riêng.
- [ ] `pg_restore --list` và restore thực tế thành công.
- [ ] Đã kiểm tra schema, constraints, row count/invariants và application smoke test.
- [ ] Đã đo thời gian restore thật, khối lượng dữ liệu và mức dữ liệu mất tối đa.
- [ ] Có owner/on-call, checklist cutover DNS/TLS và báo cáo sau diễn tập.
- [ ] Có kế hoạch xử lý backup fail, thiếu WAL, thiếu secret key hoặc host mất hoàn toàn.

## 18. Bài tập tự kiểm tra kèm đáp án

**Câu 1.** Sao lưu file `nginx.conf` không thay đổi và sao lưu PostgreSQL PGDATA đang ghi có thể dùng cùng lệnh `tar` mà bảo đảm như nhau không?

**Đáp án:** Không. File tĩnh đã ổn định có thể phù hợp với tar; PGDATA đang được PostgreSQL cập nhật cần cơ chế backup database/snapshot đúng ngữ nghĩa.

**Câu 2.** Vì sao `tar -czf data.tar.gz /data` thành công chưa đủ chứng minh ứng dụng khôi phục được?

**Đáp án:** Tar sao chép các file qua một khoảng thời gian; có thể chụp các file ở nhiều trạng thái khác nhau. Phải kiểm tra business invariants và restore thực tế.

**Câu 3.** Crash-consistent và application-consistent backup khác gì?

**Đáp án:** Crash-consistent phản ánh trạng thái giống mất điện ở mốc snapshot và có thể cần recovery; application-consistent có sự phối hợp từ ứng dụng/database để bảo đảm dữ liệu đã ở trạng thái phù hợp theo hợp đồng.

**Câu 4.** PostgreSQL có WAL, vậy có thể copy một file PGDATA bất kỳ khi DB đang ghi rồi restore được chắc chắn không?

**Đáp án:** Không. WAL hỗ trợ recovery trong những điều kiện nhất định; vẫn cần một phương pháp backup vật lý hợp lệ với đầy đủ WAL/tablespaces và dữ liệu nhất quán theo tài liệu PostgreSQL.

**Câu 5.** Ưu điểm quan trọng của `pg_dump` khi ứng dụng còn đang INSERT/UPDATE là gì?

**Đáp án:** Nó dùng snapshot nhất quán của database, nên các row đã commit phù hợp tại mốc snapshot được xuất mà không trộn nửa transaction.

**Câu 6.** Vì sao dump bắt đầu giữa 60 giao dịch có thể chứa ít hơn 60 event mà vẫn hợp lệ?

**Đáp án:** Những giao dịch commit sau snapshot không thuộc dump. Bản backup đại diện một mốc logic, không phải trạng thái DB tại thời điểm dump hoàn tất.

**Câu 7.** `pg_dump -Fc` có tự sao lưu role definitions và tất cả database của cluster không?

**Đáp án:** Không. Nó xuất một database. Cluster globals/roles có thể cần `pg_dumpall --globals-only` và các phương án bổ sung tùy nhu cầu.

**Câu 8.** Khi nào nên cân nhắc `pg_basebackup` thay vì chỉ `pg_dump`?

**Đáp án:** Khi cần physical backup toàn cluster, phục hồi vật lý hoặc thiết kế PITR cùng WAL archiving; phải cấu hình replication/permissions/storage đúng và thử restore.

**Câu 9.** `docker compose down` có phải là backup named volume không?

**Đáp án:** Không. Nó chỉ dọn container/network và thường giữ named volume. Dữ liệu vẫn có thể mất nếu host/volume hỏng hoặc bị xóa sau đó.

**Câu 10.** `down -v` khác `down` ra sao đối với PostgreSQL named volume?

**Đáp án:** `down -v` có thể xóa named volumes thuộc project, kể cả volume giữ PGDATA; chỉ dùng khi chủ động reset dữ liệu disposable.

**Câu 11.** Vì sao `docker compose exec -T` quan trọng khi redirect `pg_dump -Fc` ra file trên host?

**Đáp án:** `-T` tắt pseudo-TTY để stream binary không bị biến đổi bởi TTY.

**Câu 12.** Vì sao không nên dùng Windows PowerShell 5.1 redirection mặc định cho custom-format dump?

**Đáp án:** Nó có thể biến đổi byte/encoding của output native, gây hỏng archive. Dùng đường byte-safe đã kiểm thử như POSIX/WSL hoặc công cụ phù hợp.

**Câu 13.** Tại sao restore kiểm tra phải dùng project mới?

**Đáp án:** Để tránh ghi đè hoặc làm hỏng database nguồn và kiểm tra backup có thể phục hồi khi dữ liệu/container gốc không tồn tại.

**Câu 14.** Sau restore, invariant `sum(balance)=2000` có ý nghĩa gì?

**Đáp án:** Nó giúp xác nhận một phần tính nguyên vẹn giao dịch trong dữ liệu restored, tốt hơn chỉ kiểm tra file tồn tại.

**Câu 15.** Nếu file upload và metadata PostgreSQL được sao lưu ở hai thời điểm khác nhau, chuyện gì có thể xảy ra?

**Đáp án:** Có row trỏ tới file không tồn tại hoặc file thiếu metadata. Cần phối hợp snapshot/backup ở tầng ứng dụng hoặc versioning và reconciliation.

**Câu 16.** Có thể backup Redis cache trống và gọi đó là mất dữ liệu nghiệp vụ không?

**Đáp án:** Tùy thiết kế. Nếu Redis chỉ lưu cache có thể tái tạo từ DB, mất cache không đồng nghĩa mất dữ liệu nguồn. Nếu Redis là source of truth, cần phương pháp persistence/backup riêng.

**Câu 17.** Vì sao export RabbitMQ definitions không thay backup messages?

**Đáp án:** Definitions chủ yếu mô tả cấu hình/đối tượng broker; trạng thái message và cơ chế durability/replication có yêu cầu riêng.

**Câu 18.** File backup có checksum SHA-256 đúng thì đã đủ khẳng định transaction consistency chưa?

**Đáp án:** Chưa. Checksum chứng minh bytes archive không bị thay đổi so với mốc checksum, không chứng minh nội dung được lấy từ một transaction snapshot hợp lệ.

**Câu 19.** Một backup SQL đặt trên cùng ổ đĩa host PostgreSQL có bảo vệ khi ổ đĩa hỏng không?

**Đáp án:** Không. Cần lưu bản sao ở miền sự cố độc lập/off-host theo RPO/RTO và quyền dữ liệu.

**Câu 20.** Vì sao RTO không thể đo chỉ bằng thời gian chạy `pg_dump`?

**Đáp án:** RTO là thời gian **khôi phục dịch vụ**; còn gồm cấp host, lấy/giải mã backup, restore, migration, kiểm tra dữ liệu, kết nối ứng dụng và chuyển traffic.

## 19. Tổng kết

- **File-level backup** phù hợp khi file đã ổn định hoặc khi writer được phối hợp đúng; `cp`/`tar` **không tự tạo transaction snapshot** cho dữ liệu đang thay đổi.
- **Snapshot filesystem**, **crash-consistent** và **application-consistent** là các mức bảo đảm khác nhau; cần hiểu WAL, filesystem và storage backend trước khi dùng để backup database.
- **PostgreSQL đang ghi** nên dùng công cụ backup database được hỗ trợ, ví dụ `pg_dump` cho logical snapshot hoặc `pg_basebackup`/PITR cho phục hồi vật lý; không copy PGDATA nóng tùy tiện.
- **pg_dump có thể nhất quán tại mốc snapshot dù writer tiếp tục commit**; vì thế số row restored có thể ít hơn DB nguồn tại thời điểm kiểm tra sau.
- **Backup đúng phải có restore drill.** Kiểm tra archive mở được chỉ là bước đầu; phải kiểm tra schema, business invariants, quyền và ứng dụng.
- **Dùng Compose project/volume riêng cho restore-test** để không phá nguồn. Project name là một phần của phạm vi tài nguyên và cleanup.
- **Named volume không phải bản sao ngoài host**; `docker compose down` giữ dữ liệu theo mặc định còn `down -v` có thể xóa nó.
- **Consistency liên-service** (database + uploads + queue/cache) cần coordination, versioning, outbox hoặc reconciliation. Một `pg_dump` không tự tạo snapshot của cả hệ thống.
- **RPO/RTO, retention, encryption, quyền và off-host storage** phải được thiết kế và kiểm tra bằng dữ liệu/sự cố thực tế, không chỉ bằng câu lệnh backup.
- **Không dùng backup để che lỗi logic concurrency, schema migration hoặc thiếu bảo mật**. Định nghĩa ownership, phương án rollback và quy trình recovery trước khi hệ thống gặp sự cố.

### Tài liệu chính thức để tham khảo

- [Docker Docs — Persisting data with volumes](https://docs.docker.com/engine/storage/volumes/)
- [Docker Docs — docker compose exec](https://docs.docker.com/reference/cli/docker/compose/exec/)
- [Docker Docs — docker compose down](https://docs.docker.com/reference/cli/docker/compose/down/)
- [Docker Docs — Compose secrets](https://docs.docker.com/compose/how-tos/use-secrets/)
- [Docker Docs — Networking in Compose](https://docs.docker.com/compose/how-tos/networking/)
- [PostgreSQL — Backup and Restore](https://www.postgresql.org/docs/current/backup.html)
- [PostgreSQL — SQL Dump](https://www.postgresql.org/docs/current/backup-dump.html)
- [PostgreSQL — File System Level Backup](https://www.postgresql.org/docs/current/backup-file.html)
- [PostgreSQL — Continuous Archiving and Point-in-Time Recovery](https://www.postgresql.org/docs/current/continuous-archiving.html)
- [PostgreSQL — pg_dump](https://www.postgresql.org/docs/current/app-pgdump.html)
- [PostgreSQL — pg_restore](https://www.postgresql.org/docs/current/app-pgrestore.html)
- [PostgreSQL — pg_basebackup](https://www.postgresql.org/docs/current/app-pgbasebackup.html)
- [PostgreSQL — pg_dumpall](https://www.postgresql.org/docs/current/app-pg-dumpall.html)
- [Redis — Persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/)
- [RabbitMQ — Backup and Restore](https://www.rabbitmq.com/docs/backup)

Khi nghe câu **“đã có file backup”**, hãy hỏi tiếp: **file đó được tạo lúc nguồn có đang ghi không, công cụ có hiểu giao dịch của database không, có bao gồm dữ liệu ở những service liên quan không, và đã restore thử trên môi trường độc lập chưa?** Chỉ khi các câu hỏi đó có bằng chứng rõ ràng, một bản sao dữ liệu mới thực sự trở thành phương án phục hồi đáng tin cậy.
