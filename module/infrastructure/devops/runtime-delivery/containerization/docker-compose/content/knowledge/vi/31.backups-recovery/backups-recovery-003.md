# Thiết lập thời điểm, phạm vi và quyền truy cập bản sao lưu

## Mục tiêu và tình huống vận hành

Trong chương **Sao lưu và phục hồi** thuộc module **DEVOPS_DOCKER_COMPOSE**, một stack Docker Compose có thể gồm API, PostgreSQL, Redis, worker, named volumes, configs, secrets và các dịch vụ bên ngoài. Compose giúp tạo và vận hành containers, nhưng **không tự quyết định lịch sao lưu, dữ liệu nào phải nằm trong cùng một bản phục hồi hay ai được phép đọc/xóa dữ liệu sao lưu**.

Giả sử API ghi metadata đơn hàng vào PostgreSQL và tệp đính kèm vào volume `uploads_data`. Nếu chỉ `pg_dump` database, sau restore sẽ có bản ghi trỏ vào file không còn. Nếu copy thô thư mục PostgreSQL đang ghi, dữ liệu có thể không nhất quán. Nếu backup ở cùng host với source, sự cố disk có thể xóa cả hai. Nếu mọi developer đều tải được archive, backup là một điểm rò rỉ dữ liệu nhạy cảm.

Bài học này giải quyết ba quyết định liên quan trực tiếp tới **phạm vi, thời điểm và quyền**:

1. **Khi nào backup?** Xác định RPO, RTO, cửa sổ ghi dữ liệu, backup cadence, consistency point và sự kiện cần trigger.
2. **Backup những gì?** Lập inventory toàn bộ dữ liệu nghiệp vụ, file, DB metadata, cấu hình, dependency ngoài Compose; xác định những thứ chủ đích **không** đưa vào archive.
3. **Ai được làm gì?** Phân tách quyền xem dữ liệu nguồn, chạy backup, ghi repository, decrypt, restore, thay retention và xóa bản sao.

Sau bài học, bạn có thể lập ma trận backup policy cho một ứng dụng đa container; vận hành một backup set PostgreSQL + uploads; kiểm tra checksum, quyền DB reader và khôi phục cô lập; và biết giới hạn của bản sao lưu chỉ nằm trên Docker host.

**Phạm vi bài lab:** Docker Compose V2 trên Docker Engine Linux, PostgreSQL 17 và Alpine. Chỉ sử dụng credential/data giả. Không khởi động Docker hay thao tác hệ thống thật chỉ từ ví dụ đọc được ở đây.

## 1. RPO, RTO và điểm dữ liệu được bảo vệ

**RPO — Recovery Point Objective** là độ cũ tối đa của dữ liệu có thể chấp nhận khi khôi phục. **RTO — Recovery Time Objective** là thời gian tối đa đưa dịch vụ trở lại trạng thái hoạt động được chấp nhận.

Ví dụ mục tiêu giả định:

| Tài sản | RPO tham khảo | RTO tham khảo | Chiến lược cần đánh giá |
| --- | --- | --- | --- |
| Đơn hàng trong PostgreSQL | 15 phút | 60 phút | Physical base backup + WAL/PITR, hoặc managed DB backup tương đương |
| File upload | 60 phút | 2 giờ | Versioned object storage/snapshot hoặc file backup đồng bộ với metadata DB |
| Redis chỉ lưu cache có thể tạo lại | Có thể mất hết key | 15 phút nạp lại | Không nhất thiết backup cache; vẫn lưu cấu hình |
| Redis lưu queue/session quan trọng | Theo nhu cầu nghiệp vụ | Theo SLA | RDB/AOF, queue acknowledgement, replay, backup riêng |
| Compose YAML và non-secret configs | Mỗi release | 30 phút | Git, image digests, artifact registry, release metadata |
| Secrets | Theo vòng đời credential | Theo quy trình key recovery | Vault/KMS, rotation, lưu tham chiếu phiên bản thay vì plaintext |

Các số chỉ để minh họa. Backup hàng ngày lúc 02:00 **không tự đáp ứng RPO 15 phút**. Ngay cả backup mỗi 15 phút vẫn có thể vi phạm nếu job chạy lâu, fail, chưa upload off-host hoặc điểm restore thực tế cũ hơn dự kiến.

### Bốn thời điểm cần ghi rõ trong một bản sao

~~~mermaid
flowchart LR
    A["Bắt đầu job"] --> B["Consistency point / DB snapshot"]
    B --> C["Tạo archive hoàn tất"]
    C --> D["Checksum, upload off-host hoàn tất"]
    D --> E["Có thể restore theo policy"]
~~~

Phân biệt:

- `started_at`: scheduler khởi chạy.
- `consistency_at`: thời điểm hoặc transaction snapshot mà dữ liệu phản ánh.
- `finished_at`: archive local đã tạo xong.
- `available_off_host_at`: bản sao đã tới failure domain khác và được xác nhận.

**Đừng ghi “backup lúc 02:30” nếu dữ liệu trong bản sao thực sự tương ứng điểm 02:00.** Nhãn file dùng timestamp không bảo đảm đó là consistency point.

### Mục tiêu thiết kế lịch

- Chọn cadence thấp hơn ngưỡng RPO và có chỗ cho job failure/retry.
- Đo thời gian đọc source, nén, upload, checksum và restore thực tế.
- Tránh lúc tải giao dịch cao nếu việc backup làm ảnh hưởng latency.
- Cân nhắc lịch full/incremental, WAL/binlog, versioned snapshots theo engine.
- Kiểm soát backup jobs chồng nhau bằng lock và tên bộ artifact duy nhất.
- Lập cảnh báo khi **bản sao cuối đã được verify và off-host** quá hạn, không chỉ khi cron không chạy.
- Đồng bộ UTC/timezone, retention và lịch maintenance.

## 2. Phạm vi backup: không đồng nghĩa “sao chép mọi volume”

~~~mermaid
flowchart TD
    A["Ứng dụng Compose nhiều tầng"] --> D["PostgreSQL: giao dịch + metadata"]
    A --> U["uploads_data: file gốc"]
    A --> R["Redis: cache / queue"]
    A --> C["Compose model, cấu hình, image digest"]
    A --> S["Secrets trong vault"]
    D --> B["Backup DB theo engine"]
    U --> F["Backup file / object version"]
    R --> P["Chính sách riêng theo loại dữ liệu"]
    C --> V["Git / release artifact"]
    S --> K["Vault/KMS reference + key recovery"]
    B --> M["Backup set, manifest, kiểm chứng restore"]
    F --> M
~~~

| Tài nguyên | Cần bảo vệ gì? | Phương pháp phù hợp | Lỗ hổng thường gặp |
| --- | --- | --- | --- |
| PostgreSQL | Schema, records, sequences, extensions, large objects nếu dùng | `pg_dump` logical; physical backup + WAL/PITR khi cần | `pg_dump` một DB không tự có cluster roles/tablespaces |
| MySQL/MariaDB | Transactions, schema, routines/events/triggers | Backup công cụ đúng engine, binlog nếu cần | Dump không có transaction consistency hoặc thiếu flags |
| Redis | Xác định cache tái tạo hay dữ liệu duy nhất | Cache có thể bỏ; queue/session cần RDB/AOF/backup phù hợp | Gọi tất cả Redis là “cache có thể xóa” |
| File upload | Tệp gốc, cấu trúc đường dẫn, ACL/xattrs nếu cần | Versioned object store hoặc backup/snapshot files | DB còn metadata nhưng file không còn |
| Bind mounts | Data/config từ host | Backup host path hoặc quản lý cấu hình | Thư mục nằm ngoài project root không được liệt kê |
| Named volumes | Dữ liệu theo owner từng service | Tool ứng dụng và backup theo format phù hợp | `tar` trực tiếp PGDATA khi DB đang ghi |
| External volumes / managed DB | Assets nằm ngoài quyền sở hữu Compose | Backup từ dịch vụ/storage provider | Tưởng `docker compose down` quản lý được mọi tài nguyên |
| Compose YAML, overrides | Model, profiles, deploy config, digest | Source control và release artifacts | File cuối khác base vì `-f`/interpolation |
| Docker images | Code cần deploy đúng version | Registry/digest, reproducible builds | Dựa vào tag mutable |
| Secrets | Credential, private keys | Vault/KMS backup và rotation riêng | Đưa giá trị plaintext vào zip backup |
| Logs/audit | Sự kiện cần giữ để điều tra/tuân thủ | Central logging/retention | Container logs mất sau remove |
| Networking/ports | Cấu hình kết nối và exposure | IaC/Compose + inventory | Không nằm trong database dump |

### Manifest phạm vi là một contract

Một mẫu *chỉ minh họa*:

~~~yaml
backup_set: "20261130T020000Z"
project: "orders-staging"
source:
  postgres:
    service: db
    scope: "application databases/schemas"
    method: "logical-or-physical"
  uploads:
    logical_volume: uploads_data
    method: "snapshot-or-file-archive"
excluded:
  - ephemeral_cache
  - container_writable_layers
secret_policy:
  plaintext_values_in_archive: false
  references_recorded_separately: true
requires:
  - db_artifact
  - uploads_artifact
  - checksums
  - recovery_test
~~~

Đây **không phải** manifest của backup thực. Trong production, phải bổ sung tool/database version, thời điểm consistency, archive checksum, vị trí off-host, encryption key reference, retention/legal hold, kiểm tra restore, schema version và người/automation đã tạo.

### Những thứ không nên gộp tùy tiện

- Không copy trực tiếp directory `/var/lib/postgresql/data` khi Postgres đang chạy rồi gọi đó là logical/consistent backup.
- Không dùng `docker commit` làm backup named volume; mounted volume data không được lưu vào image theo cách thay backup.
- Không đính kèm `.private/`, `.env.production`, SSH keys hoặc Kubernetes/cloud credentials vào cùng artifact mà developer được download.
- Không mặc định logs/image/cache có cùng retention như dữ liệu cá nhân.
- Không tự động xóa source volumes để “thử quy trình restore”.

## 3. Tính nhất quán: dữ liệu DB và file khác transaction domain

PostgreSQL có thể dùng transaction snapshot khi `pg_dump` đang đọc. Nhưng files trên `uploads_data` **không tham gia** transaction đó.

~~~text
DB snapshot:       02:00:00 UTC
DB dump finished:  02:06:00 UTC
Files tar started: 02:06:10 UTC
Files tar ended:   02:10:00 UTC
~~~

Nếu ứng dụng ghi hoặc xóa file giữa các thời điểm, hai archive có thể mâu thuẫn. **Gắn cùng tên backup set không khiến hai job thành một snapshot atomic.**

Những chiến lược thực tế:

1. **Quiesce writes có kiểm soát:** chặn request ghi mới, cho phép request/job đang xử lý kết thúc, đợi DB commit và filesystem flush, rồi tạo bộ artifact.
2. **Snapshot ứng dụng/storage được điều phối:** dùng API snapshot/freeze theo khả năng DB + filesystem, kiểm tra consistency point.
3. **Versioned immutable objects:** DB lưu object version, backup chọn cùng version range và có thể đối chiếu.
4. **Transactional outbox/reconciliation:** đủ metadata để tìm file mồ côi hoặc DB references thiếu file sau restore.
5. **Chọn phương pháp PITR** nếu cần khôi phục tới thời điểm gần sự cố hơn full dump định kỳ.

Không dừng Postgres rồi tiếp tục `pg_dump -h db` tới container đã dừng. Nếu dùng logical dump online, Postgres phải phục vụ kết nối; cần quiesce **application writers**, không phải tắt database trước khi dump.

### `pg_dump` làm được gì và không làm được gì?

~~~bash
pg_dump -h db -U backup_reader -d appdb \
  --format=custom --no-owner --no-acl \
  -f /backup/appdb.dump
~~~

`pg_dump` có thể tạo bản dump nhất quán của một database theo phạm vi đã chọn; custom format hỗ trợ `pg_restore`, xem TOC, restore chọn lọc. Nhưng:

- Không tự dump mọi database trong cluster.
- Không tự lưu cluster-global roles/tablespaces (cần chính sách riêng, `pg_dumpall --globals-only` trong trường hợp phù hợp).
- Dùng `--schema=lab` chỉ sao lưu schema đó, không đảm bảo mọi bảng, functions, large objects hoặc extension dependencies khác.
- RLS và quyền `SELECT` có thể ảnh hưởng thành công/độ đầy đủ của dump.
- `--no-owner --no-acl` giúp restore sandbox dễ hơn nhưng cần tái tạo quyền production ở bước khác.
- Không thay thế WAL/PITR khi RPO yêu cầu thời điểm chi tiết.

Với file volume, `tar -czf` chỉ nên dùng khi có snapshot/đã ngừng writer hoặc ứng dụng cho phép nhất quán; cần kiểm tra ownership, metadata, symlink và ACL nếu nghiệp vụ phụ thuộc chúng.

## 4. Quyền truy cập bản sao: read, create, decrypt, restore, delete phải tách

| Vai trò | DB nguồn | Uploads nguồn | Staging backup | Kho off-host | DB đích restore | Delete/retention |
| --- | --- | --- | --- | --- | --- | --- |
| Backup DB job | `CONNECT/USAGE/SELECT` đúng scope | Không | Ghi artifact mới | Không trực tiếp, trừ khi cần | Không | Không |
| Backup files job | Không | Read-only mount | Ghi artifact mới | Không trực tiếp | Không | Không |
| Uploader | Không cần | Không cần | Đọc artifacts cần upload | Put new object/prefix đúng ENV | Không | Không |
| Restore operator | Không cần | Không cần | Đọc bản đã duyệt | Get/decrypt theo approval | Ghi vào đích đã duyệt | Không |
| Retention operator | Không cần | Không cần | Không cần | Policy/delete theo vai trò | Không | Có, theo legal hold |
| Key/security admin | Không mặc định | Không mặc định | Không cần | Quản lý key/identity | Không mặc định | Quyền riêng |
| Developer/test | Chỉ tài nguyên test | Test | Test-only | Test-only | Test-only | Test-only |

**Compose local không tự cung cấp toàn bộ hệ thống IAM này.** Cần quyền PostgreSQL, permissions/ACL của host, user của container, object storage policy, encryption/KMS, CI identity và Docker daemon permissions.

### Quyền PostgreSQL hẹp hơn SUPERUSER

Ví dụ cho schema application:

~~~sql
GRANT CONNECT ON DATABASE appdb TO backup_reader;
GRANT USAGE ON SCHEMA app TO backup_reader;
GRANT SELECT ON ALL TABLES IN SCHEMA app TO backup_reader;
GRANT SELECT ON ALL SEQUENCES IN SCHEMA app TO backup_reader;
~~~

Với objects tạo trong tương lai, cần `ALTER DEFAULT PRIVILEGES` cho **role thực tế tạo bảng**, không mặc định một câu lệnh áp cho toàn bộ database.

Backup reader có thể đọc dữ liệu nhạy cảm trong scope được cấp. **Không** cấp superuser để “chắc chắn dump chạy được” khi chưa biết vì sao thiếu quyền.

### Quyền filesystem và backup repository

Trên host POSIX trong lab:

~~~bash
mkdir -p .private backups
chmod 700 .private backups
~~~

Trong backup job:

~~~sh
umask 077
# Tạo file mới trong staging directory đã được bảo vệ
~~~

Nhưng cần hiểu:

- Một container rootful ghi vào bind mount có thể tạo file owner root trên host; Docker Desktop/rootless/Windows ACL có semantics khác.
- `read_only: true` ở rootfs không tự khiến bind mount `/backup-out` read-only.
- Backup job vẫn có thể xóa archive trong staging nếu được cấp write; **staging không phải immutable storage**.
- Mount `/var/run/docker.sock` có thể trao quyền rất cao tới Docker daemon; backup jobs không cần nó.
- SHA-256 phát hiện corruption khi checksum lấy từ nguồn tin cậy, nhưng attacker có thể sửa **cả file và checksum**; cần signed manifest/immutability/chính sách key riêng nếu yêu cầu chống giả mạo.

### Bản sao ngoài host, encryption và retention

Một bản backup đủ cho production thường cần:

1. Kho **off-host/off-site hoặc khác failure domain**, không nằm trên cùng ổ đĩa với source.
2. TLS/encryption in transit và encryption at rest; key không nằm cùng archive plaintext.
3. Account upload chỉ có quyền put theo prefix/project, không có quyền xóa history nếu nền tảng cho phép.
4. Object Lock/WORM/immutable copy hoặc bản offline khi threat model có ransomware.
5. Quyền đọc/decrypt thuộc restore operator theo approval; quyền delete/retention độc lập.
6. Audit mọi truy cập và lần restore; không đưa secret value vào log.
7. Kiểm tra restore với key hiện còn truy cập được; một bản mã hóa mất key là không thể khôi phục.
8. Retention/legal hold phù hợp quy định và backup chain; không xóa incremental base còn đang được tham chiếu.

Mô hình “3-2-1” có thể hữu ích như một điểm bắt đầu, nhưng chỉ số lượng bản sao không chứng minh RPO/RTO, immutability hoặc khả năng restore.

## 5. Lab: hai nguồn dữ liệu, hai job backup, hai đích restore riêng

Lab này tạo:

- `db`: PostgreSQL 17, một database `labdb` có schema `lab` và table `orders`; volume `postgres_data`.
- `file_writer`: one-off tool tạo file trên `uploads_data`.
- `backup_db`: one-off job dùng user PostgreSQL `backup_reader` chỉ có SELECT/USAGE trong schema `lab`, xuất custom-format dump.
- `backup_files`: one-off job mount source uploads **read-only**, nén `tar.gz`.
- `restore_db`: PostgreSQL riêng trên volume `restore_pgdata`, **không dùng** volume source.
- `restore_files`: giải nén vào `restore_uploads_data` riêng, **không đè** source uploads.

Hai artifacts cùng có `BACKUP_SET` dạng UTC timestamp; đó là **nhãn nhóm**, không phải bằng chứng snapshot atomic. Trong lab không có API/worker liên tục ghi, ta sẽ **chủ động không ghi thêm** trong thời gian chạy hai backup jobs.

### 5.1. Thư mục và secret demo

Cần Docker Compose V2 và Linux containers, có thể pull `postgres:17-alpine` và `alpine:3.21`, cùng Python 3 trên host để tạo demo passwords. Không publish port DB lên host.

~~~text
backup-scope-lab/
├── compose.yaml
├── initdb/
│   └── 01_setup.sh
├── .private/
│   ├── db_admin_password
│   ├── backup_reader_password
│   └── restore_password
├── backups/
└── .gitignore
~~~

~~~bash
mkdir -p initdb .private backups
chmod 700 .private backups
~~~

`.gitignore`:

~~~gitignore
.private/
backups/
*.dump
*.tar.gz
*.sha256
~~~

Sinh **ba password khác nhau** mà không in giá trị:

~~~bash
python3 - <<'PY'
from pathlib import Path
import secrets

root = Path(".private")
root.mkdir(exist_ok=True)
for name in ("db_admin_password", "backup_reader_password", "restore_password"):
    path = root / name
    if path.exists():
        raise SystemExit(f"Refusing to overwrite: {name}")
    path.write_text(secrets.token_urlsafe(36) + "\n", encoding="utf-8")
    # Lab Compose local: PostgreSQL entrypoint hạ quyền sang user postgres,
    # nên file bind-backed secret phải đọc được bên trong container.
    # Thư mục cha .private vẫn bị khóa 0700 trên host POSIX.
    path.chmod(0o644)
    print(f"Created {name}: [REDACTED]")
PY
~~~

Lab dùng password được sinh từ tập ký tự URL-safe hẹp để bootstrap SQL dưới đây. Với **Compose local file-backed secrets**, file nguồn có thể được bind mount với permission của host, trong khi PostgreSQL entrypoint hạ quyền từ root sang user `postgres`. Vì vậy lab đặt file nguồn `0644` **bên trong thư mục host `.private` được khóa `0700`** để process PostgreSQL không phải root vẫn đọc được file secret đã cấp. Đây chỉ là lựa chọn tương thích cho lab trên host POSIX một người dùng: không dùng file `0644` rải rác ngoài thư mục riêng tư trong production. Trong môi trường thật, ưu tiên secret manager hoặc ownership/ACL/UID/GID được kiểm chứng, file có mode hạn chế phù hợp và host permissions riêng; không tùy tiện `chmod 777` để chữa lỗi. `.gitignore` không mã hóa dữ liệu và không xóa secrets đã từng được commit; nếu secret bị lộ phải rotate/thu hồi.

### 5.2. Bootstrap PostgreSQL và quyền chỉ đọc

Tạo `initdb/01_setup.sh`:

~~~sh
#!/bin/sh
set -eu
backup_pw="$(cat /run/secrets/backup_reader_password)"

# Chỉ chấp nhận ký tự token_urlsafe của lab trước khi đặt vào SQL.
case "$backup_pw" in
  ""|*[!A-Za-z0-9_-]*)
    echo "Invalid lab backup password format" >&2
    exit 1
    ;;
esac

psql -X -v ON_ERROR_STOP=1 \
  --username "$POSTGRES_USER" \
  --dbname "$POSTGRES_DB" <<SQL
CREATE SCHEMA lab;
CREATE TABLE lab.orders (
    id BIGSERIAL PRIMARY KEY,
    note TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
INSERT INTO lab.orders(note) VALUES ('before-backup');

CREATE ROLE backup_reader LOGIN PASSWORD '$backup_pw';
GRANT CONNECT ON DATABASE labdb TO backup_reader;
GRANT USAGE ON SCHEMA lab TO backup_reader;
GRANT SELECT ON ALL TABLES IN SCHEMA lab TO backup_reader;
GRANT SELECT ON ALL SEQUENCES IN SCHEMA lab TO backup_reader;
ALTER DEFAULT PRIVILEGES FOR ROLE lab_admin IN SCHEMA lab
    GRANT SELECT ON TABLES TO backup_reader;
ALTER DEFAULT PRIVILEGES FOR ROLE lab_admin IN SCHEMA lab
    GRANT SELECT ON SEQUENCES TO backup_reader;
SQL

unset backup_pw
echo "Lab schema and restricted backup_reader provisioned"
~~~

Official PostgreSQL image xử lý `/docker-entrypoint-initdb.d/*.sh` khi **khởi tạo cluster mới**. Khi `postgres_data` đã chứa cluster, sửa bootstrap script hoặc secret file không khiến script tự chạy lại. Đảm bảo file dùng LF line endings; trên POSIX có thể `chmod +x initdb/01_setup.sh` để chạy như shell script, hoặc để entrypoint source file theo quy tắc của official image.

**Giới hạn bảo mật:** Script lab xác thực password chỉ chứa ký tự do `token_urlsafe` sinh rồi nội suy vào SQL qua stdin; **không áp dụng cách nối SQL string này với dữ liệu bất kỳ**. Production cần quy trình provisioning/secret rotation được review, tránh ghi SQL statement có password vào log/argv. Role này không được cấp superuser hay quyền ghi, nhưng vẫn có thể đọc dữ liệu trong schema `lab`.

### 5.3. Cấu hình Compose: dịch vụ nguồn và one-off backup

Tạo `compose.yaml`:

~~~yaml
name: backup-scope-lab

services:
  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_USER: lab_admin
      POSTGRES_DB: labdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_admin_password
    secrets:
      - db_admin_password
      - backup_reader_password
    volumes:
      - postgres_data:/var/lib/postgresql/data
      - ./initdb:/docker-entrypoint-initdb.d:ro
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -h 127.0.0.1 -U lab_admin -d labdb"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 20s
    stop_grace_period: 20s

  file_writer:
    image: alpine:3.21
    profiles: [tools]
    volumes:
      - uploads_data:/uploads
    entrypoint: ["/bin/sh", "-ec"]
    command: ["echo before-backup > /uploads/report.txt"]
    restart: "no"

  backup_db:
    image: postgres:17-alpine
    profiles: [backup]
    depends_on:
      db:
        condition: service_healthy
    secrets:
      - backup_reader_password
    volumes:
      - ./backups:/backup-out
    read_only: true
    tmpfs:
      - /tmp:mode=1777
    cap_drop: [ALL]
    security_opt: ["no-new-privileges:true"]
    environment:
      PGCONNECT_TIMEOUT: "5"
    entrypoint: ["/bin/sh", "-ec"]
    command:
      - |
        set -eu
        umask 077
        printf '%s' "$${BACKUP_SET:-}" |
          grep -Eq '^[0-9]{8}T[0-9]{6}Z$' ||
          { echo "Invalid BACKUP_SET" >&2; exit 64; }
        export PGPASSWORD="$$(cat /run/secrets/backup_reader_password)"
        name="labdb-lab-$${BACKUP_SET}.dump"
        final="/backup-out/$${name}"
        part="$${final}.part"
        test ! -e "$${final}" ||
          { echo "Archive exists; no overwrite" >&2; exit 73; }
        trap 'rm -f "$${part}"' EXIT
        pg_dump -h db -U backup_reader -d labdb \
          --schema=lab --format=custom \
          --no-owner --no-acl --file="$${part}"
        pg_restore --list "$${part}" >/dev/null
        mv "$${part}" "$${final}"
        (cd /backup-out && sha256sum "$${name}" > "$${name}.sha256")
        echo "DB backup created: $${name}"
    restart: "no"

  backup_files:
    image: alpine:3.21
    profiles: [backup]
    network_mode: "none"
    volumes:
      - uploads_data:/source:ro
      - ./backups:/backup-out
    read_only: true
    tmpfs:
      - /tmp:mode=1777
    cap_drop: [ALL]
    security_opt: ["no-new-privileges:true"]
    entrypoint: ["/bin/sh", "-ec"]
    command:
      - |
        set -eu
        umask 077
        printf '%s' "$${BACKUP_SET:-}" |
          grep -Eq '^[0-9]{8}T[0-9]{6}Z$' ||
          { echo "Invalid BACKUP_SET" >&2; exit 64; }
        name="uploads-$${BACKUP_SET}.tar.gz"
        final="/backup-out/$${name}"
        part="$${final}.part"
        test ! -e "$${final}" ||
          { echo "Archive exists; no overwrite" >&2; exit 73; }
        trap 'rm -f "$${part}"' EXIT
        tar -czf "$${part}" -C /source .
        mv "$${part}" "$${final}"
        (cd /backup-out && sha256sum "$${name}" > "$${name}.sha256")
        echo "Uploads backup created: $${name}"
    restart: "no"

  restore_db:
    image: postgres:17-alpine
    profiles: [restore]
    environment:
      POSTGRES_USER: restore_admin
      POSTGRES_DB: restorelab
      POSTGRES_PASSWORD_FILE: /run/secrets/restore_password
    secrets:
      - restore_password
    volumes:
      - restore_pgdata:/var/lib/postgresql/data
      - ./backups:/backup-in:ro
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -h 127.0.0.1 -U restore_admin -d restorelab"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 20s

  restore_files:
    image: alpine:3.21
    profiles: [restore]
    network_mode: "none"
    volumes:
      - ./backups:/backup-in:ro
      - restore_uploads_data:/restore
    cap_drop: [ALL]
    security_opt: ["no-new-privileges:true"]
    entrypoint: ["/bin/sh", "-ec"]
    command:
      - |
        set -eu
        printf '%s' "$${BACKUP_SET:-}" |
          grep -Eq '^[0-9]{8}T[0-9]{6}Z$' ||
          { echo "Invalid BACKUP_SET" >&2; exit 64; }
        archive="/backup-in/uploads-$${BACKUP_SET}.tar.gz"
        test -r "$${archive}" ||
          { echo "Archive missing" >&2; exit 66; }
        tar -xzf "$${archive}" -C /restore
        echo "Restored file content:"
        cat /restore/report.txt
    restart: "no"

volumes:
  postgres_data:
  uploads_data:
  restore_pgdata:
  restore_uploads_data:

secrets:
  db_admin_password:
    file: ./.private/db_admin_password
  backup_reader_password:
    file: ./.private/backup_reader_password
  restore_password:
    file: ./.private/restore_password
~~~

**Ký tự `$` trong Compose:** Shell ở container cần nhận `${BACKUP_SET}`, nhưng Compose nội suy biến có `$` trong YAML trước khi tạo container. Vì vậy ở phần `command` của job, phải viết **`$${BACKUP_SET}`** để chuyển thành `${BACKUP_SET}` ở shell. Tương tự, `$$(...)` giữ command substitution chạy trong container. Tránh đưa secrets vào biến nội suy để không lộ qua `docker compose config`.

**Giới hạn scope và quyền:**

- `backup_db` chỉ nhận `backup_reader_password`, kết nối DB qua network, **không** mount `postgres_data`.
- `backup_files` chỉ mount `uploads_data:/source:ro`, không được cấp DB password và không có network.
- `restore_db` dùng volume `restore_pgdata` độc lập; admin password **khác** source.
- `restore_files` giải nén vào `restore_uploads_data`, không đè source uploads.
- `./backups` là host staging writable đối với backup jobs, **không phải immutable/off-host**.
- `--schema=lab` tạo **partial logical dump có chủ ý**, không phải toàn bộ DB/cluster.
- Các service backup/restore có profiles để không chạy cùng core `db` trong lần `up -d` mặc định.

### 5.4. Preflight Compose trước khi ghi dữ liệu

~~~bash
docker compose version
docker context show
docker compose config --quiet
docker compose config --profiles
docker compose config --services
docker compose config --volumes
~~~

Xác nhận đúng đường dẫn secret nguồn, source volume và restore volume **khác nhau**, file backup mount như dự kiến, role backup không nhận admin secret, không có published database port. Trong lab có thể xem `docker compose config` đầy đủ; môi trường thật phải tránh in model nội suy chứa credentials/path nhạy cảm.

`config --quiet` không chứng minh backup job có quyền đọc secret, kết nối được PostgreSQL hoặc tạo archive hợp lệ; phải đọc log và kiểm thử runtime.
### 5.5. Chạy database và tạo dữ liệu mẫu

Trong đúng thư mục `backup-scope-lab`:

~~~bash
docker compose up -d db
docker compose ps --all
docker compose logs --tail=50 db
~~~

PostgreSQL tạo cluster và chạy `01_setup.sh` trong lần init đầu. Đợi DB healthy, rồi đọc bảng:

~~~bash
docker compose exec db psql -U lab_admin -d labdb -Atc \
  "SELECT id, note FROM lab.orders ORDER BY id;"
~~~

Kỳ vọng:

~~~text
1|before-backup
~~~

Tạo file demo vào named volume uploads:

~~~bash
docker compose --profile tools run --rm --no-deps file_writer
docker compose --profile tools run --rm --no-deps \
  file_writer "cat /uploads/report.txt"
~~~

Kỳ vọng `before-backup`.

**Điều kiện tính nhất quán của lab:** Từ đây đến khi hai archive được tạo xong, không có ứng dụng hay người dùng nào khác ghi vào PostgreSQL hoặc uploads. Nếu có writer khác, bạn phải dừng/điều phối writer trước, không chỉ tin rằng hai lệnh backup chạy nhanh.

### 5.6. Kiểm tra backup reader trước khi tạo bản sao

Đọc thuộc tính role (không in password):

~~~bash
docker compose exec db psql -U lab_admin -d labdb -c \
  "SELECT rolname, rolsuper, rolcreatedb, rolcreaterole
   FROM pg_roles WHERE rolname = 'backup_reader';"
~~~

Kỳ vọng role tồn tại và các cột `rolsuper`, `rolcreatedb`, `rolcreaterole` đều `f`.

Một kiểm tra quyền đọc:

~~~bash
docker compose exec db psql -U lab_admin -d labdb -Atc \
  "SELECT has_table_privilege(
    'backup_reader', 'lab.orders', 'SELECT'
   );"
~~~

Kỳ vọng `t`. Đừng coi một câu SELECT đủ chứng minh role có thể backup toàn bộ production database. Bài lab chỉ dùng schema đơn giản, không bật RLS và không có large objects ngoài scope.

### 5.7. Đặt ID và chạy một bộ backup

Trên shell POSIX, sinh một timestamp UTC:

~~~bash
BACKUP_SET="$(date -u +%Y%m%dT%H%M%SZ)"
printf 'BACKUP_SET=%s\n' "$BACKUP_SET"
~~~

Ví dụ dạng `20261130T020000Z`. Đừng dùng nhãn ví dụ cũ nếu thực tế đang chạy vào ngày khác. Một bộ backup sẽ gồm hai archive có **cùng ID**, nhưng không mặc nhiên là snapshot atomic.

Tạo dump PostgreSQL bằng role `backup_reader`:

~~~bash
docker compose --profile backup run --rm \
  -e BACKUP_SET="$BACKUP_SET" backup_db
~~~

Tạo archive uploads từ source mount read-only:

~~~bash
docker compose --profile backup run --rm --no-deps \
  -e BACKUP_SET="$BACKUP_SET" backup_files
~~~

Ví dụ output:

~~~text
DB backup created: labdb-lab-20261130T020000Z.dump
Uploads backup created: uploads-20261130T020000Z.tar.gz
~~~

Job từ chối ghi đè nếu file đích đã tồn tại. Khi thử lại với **cùng** `BACKUP_SET`, nó có thể báo lỗi; đó là một guardrail có chủ đích. Một lịch tự động thực tế cần lock, unique run ID, retry policy và xử lý backup set failed/partial.

Các file sẽ nằm trong `./backups` của Docker host đã chạy lệnh. Tùy Docker Engine/rootless/Desktop, file bind mount có thể mang owner/permission khác khi nhìn từ host. **Đừng dùng chmod 777**; cần giải quyết đúng ownership hoặc staging integration.

### 5.8. Kiểm tra checksum và catalog

Liệt kê artifacts:

~~~bash
ls -lh backups/
~~~

Kỳ vọng có bốn file với cùng backup ID:

~~~text
labdb-lab-<BACKUP_SET>.dump
labdb-lab-<BACKUP_SET>.dump.sha256
uploads-<BACKUP_SET>.tar.gz
uploads-<BACKUP_SET>.tar.gz.sha256
~~~

Kiểm tra hash trên host:

~~~bash
(cd backups && \
  sha256sum -c "labdb-lab-${BACKUP_SET}.dump.sha256" && \
  sha256sum -c "uploads-${BACKUP_SET}.tar.gz.sha256")
~~~

Kỳ vọng hai dòng `OK`. Checksum được tạo bằng **tên file tương đối** trong `/backup-out`, nên khi kiểm tra trong thư mục `backups` của host, các tên vẫn trỏ đúng file. Trên macOS nếu không có `sha256sum`, có thể dùng `shasum -a 256 -c` cho từng file `.sha256`; hai công cụ nhận định dạng checksum kiểu phổ biến tương thích trong trường hợp lab này.

**Quan trọng:** `pg_restore --list` trong job kiểm tra custom-format catalog có thể đọc được. Checksum phát hiện file bị thay so với hash nguồn tin cậy. **Cả hai không chứng minh backup đã restore thành công.**

Lệnh đọc TOC sẽ dùng `restore_db` ở bước tiếp theo, vì service đó mount `./backups` **read-only**; không chạy lại `backup_db` chỉ để đọc TOC, vì nó là job tạo backup và có chế độ từ chối ghi đè.

### 5.9. Ghi dữ liệu mới **sau** điểm backup

Bây giờ cho phép thay đổi source nhằm chứng minh restore quay về snapshot cũ.

Thêm một hàng vào database nguồn:

~~~bash
docker compose exec db psql -U lab_admin -d labdb -c \
  "INSERT INTO lab.orders(note) VALUES ('after-backup');"
~~~

Thay file nguồn bằng nội dung mới:

~~~bash
docker compose --profile tools run --rm --no-deps \
  file_writer "echo after-backup > /uploads/report.txt"
~~~

Kiểm tra dữ liệu hiện tại:

~~~bash
docker compose exec db psql -U lab_admin -d labdb -Atc \
  "SELECT COUNT(*) FROM lab.orders;"

docker compose --profile tools run --rm --no-deps \
  file_writer "cat /uploads/report.txt"
~~~

Kỳ vọng source database có **2 rows** và file source ghi `after-backup`. Backup artifacts vẫn là trạng thái **trước** hai thay đổi đó.

### 5.10. Restore database vào container/volume khác

Start **riêng** service restore database:

~~~bash
docker compose --profile restore up -d restore_db
docker compose --profile restore ps --all
docker compose --profile restore logs --tail=30 restore_db
~~~

Nhớ rằng `restore_db` có tên database `restorelab` và volume `restore_pgdata`. Nó **không dùng** `labdb` hoặc `postgres_data` của nguồn.

Xem catalog của bản dump:

~~~bash
docker compose --profile restore exec restore_db \
  pg_restore --list "/backup-in/labdb-lab-${BACKUP_SET}.dump"
~~~

Kỳ vọng có objects tương ứng với schema `lab`, table `orders`, table data và sequence.

Restore bản dump vào database `restorelab` mới và trống:

~~~bash
docker compose --profile restore exec -T \
  -e BACKUP_SET="$BACKUP_SET" restore_db sh -ec '
    set -eu
    printf "%s" "$BACKUP_SET" |
      grep -Eq "^[0-9]{8}T[0-9]{6}Z$"
    archive="/backup-in/labdb-lab-${BACKUP_SET}.dump"
    test -r "$archive"
    pg_restore \
      --username=restore_admin \
      --dbname=restorelab \
      --no-owner --no-acl \
      --single-transaction --exit-on-error \
      "$archive"
  '
~~~

Không dùng `--clean` hoặc thao tác xóa database đang hoạt động để “thử restore”. Dữ liệu nguồn phải được bảo toàn. `--single-transaction` và `--exit-on-error` phù hợp để phát hiện/rollback lỗi SQL trong kịch bản restore đơn giản; không đồng nghĩa mọi phương án restore production đều có thể transaction như thế.

Kiểm tra bản khôi phục:

~~~bash
docker compose --profile restore exec restore_db \
  psql -U restore_admin -d restorelab -Atc \
  "SELECT COUNT(*) FROM lab.orders;"
~~~

Kỳ vọng **`1`**. Source `labdb` vẫn có **2 rows**. Nếu restore lỗi “schema already exists”, có thể bạn đang chạy lại trên target **không còn trống**; không vội chạy `--clean` với target chưa được kiểm tra.

### 5.11. Restore uploads vào volume riêng

Với cùng `BACKUP_SET`:

~~~bash
docker compose --profile restore run --rm --no-deps \
  -e BACKUP_SET="$BACKUP_SET" restore_files
~~~

Job giải nén archive đã tạo **chỉ vào `restore_uploads_data`** và in:

~~~text
Restored file content:
before-backup
~~~

Xác minh file nguồn vẫn có nội dung mới:

~~~bash
docker compose --profile tools run --rm --no-deps \
  file_writer "cat /uploads/report.txt"
~~~

Kỳ vọng `after-backup`.

Đây là restore drill tối thiểu theo mục tiêu bài học:

- DB và uploads **cùng backup set** đều khôi phục được vào đích độc lập.
- Source DB/upload **không bị ghi đè**.
- Snapshot cũ không chứa những thay đổi được thực hiện sau thời điểm backup.
- Backup job không cần admin secret của database nguồn.
- Restore operator có credential riêng cho database khôi phục.

**Giới hạn:** Lab không có logic ứng dụng liên kết `orders` tới file path, nên thử nghiệm chưa xác minh cross-asset referential integrity thực sự. Trong production, phải kiểm tra DB references ↔ files, file checksums, quyền đọc, extension/schema compatibility, authentication và ứng dụng sau restore.

### 5.12. Kiểm tra backup_reader không có quyền INSERT

Chỉ trên database lab, có thể thử một lệnh được thiết kế để **bị từ chối**, dùng password secret mà không in ra:

~~~bash
docker compose --profile backup run --rm --no-deps \
  --entrypoint /bin/sh backup_db -ec \
  'export PGPASSWORD="$(cat /run/secrets/backup_reader_password)";
   psql -X -v ON_ERROR_STOP=1 -h db -U backup_reader -d labdb \
   -c "INSERT INTO lab.orders(note) VALUES ('\''not-allowed'\'');"'
~~~

Kỳ vọng `permission denied for table orders`. Lệnh non-zero là kết quả kiểm tra phân quyền thành công; nếu INSERT thật sự thành công, dừng lại và kiểm tra grants, role membership hoặc đối tượng đang dùng.

Không chạy phép thử ghi thất bại này với production data và không đưa admin credential vào backup job chỉ để “dễ kiểm chứng”.

### 5.13. Cleanup đúng phạm vi

Khi đã thu thập kết quả:

~~~bash
docker compose --profile tools --profile backup \
  --profile restore down
~~~

Lệnh `down` gỡ container và network nhưng mặc định **giữ named volumes** `postgres_data`, `uploads_data`, `restore_pgdata` và `restore_uploads_data`.

**Chỉ khi xác nhận toàn bộ là data disposable của lab**, có thể chọn:

~~~bash
docker compose --profile tools --profile backup \
  --profile restore down --volumes
~~~

`down --volumes` có thể xóa cả dữ liệu source và restore, không dùng để “reset” backup ở môi trường thật. Các file `./backups` và `.private` trên host **không tự bị lệnh này xóa**; chúng có vòng đời, retention và credential cleanup **riêng**.

## 6. Đưa backup local thành chính sách production

### 6.1. Lịch chạy và chống overlap

Compose local **không có scheduler backup theo giờ tích hợp**. Có thể dùng cron, systemd timer, cloud scheduler hoặc một pipeline tin cậy gọi các one-off jobs.

Ví dụ systemd timer **mang tính khái niệm**:

~~~ini
[Unit]
Description=Schedule backup for Compose application

[Timer]
OnCalendar=*-*-* 02:00:00 UTC
Persistent=true
RandomizedDelaySec=10min

[Install]
WantedBy=timers.target
~~~

Một service unit liên quan:

~~~ini
[Unit]
Description=Run one controlled Compose backup set
Requires=docker.service
After=docker.service

[Service]
Type=oneshot
WorkingDirectory=/srv/approved-project
ExecStart=/usr/local/sbin/backup-stack-with-lock
~~~

**Không copy/enable trên production** khi chưa triển khai script wrapper và phân quyền thật. Wrapper cần:

1. Kiểm tra đúng Docker context, project, Compose files và dữ liệu nguồn.
2. Kiểm tra quyền đọc source và khóa backup không cho chạy đồng thời.
3. Dựng `BACKUP_SET` duy nhất (UTC + run ID nếu cần).
4. Đưa ứng dụng vào consistency window hoặc lấy snapshot theo kế hoạch.
5. Chạy từng job và kiểm tra exit code/size/catalog/hash.
6. Ghi manifest chính xác với begin/end/consistency point.
7. Upload artifacts sang kho **off-host** và xác thực checksum/key policy tại đích.
8. Chỉ đánh dấu `last_successful_backup` khi **mọi artifact bắt buộc** đã có.
9. Gỡ quiesce theo quy trình an toàn ngay cả khi job thất bại.
10. Gửi alert/số liệu; không coi output của scheduler là bằng chứng restore.
11. Dọn staging tạm sau khi bảo đảm kho off-host đã nhận/giữ bản.
12. Định kỳ tổ chức restore drill, không chỉ thử `pg_restore --list`.

`Persistent=true` có thể chạy bù khi host trở lại sau thời gian tắt, **không** khôi phục những dữ liệu đã mất cùng host. Lịch backup phải tính đường lưu trữ và failure domain, không chỉ thời điểm cron.

### 6.2. Backup chain và retention

Retention mẫu để thảo luận:

| Loại bản | Giữ bao lâu (ví dụ) | Mục đích |
| --- | --- | --- |
| Hourly | 48 bản | Phục hồi lỗi được phát hiện sớm |
| Daily | 14 ngày | Phát hiện lỗi trong nhiều ngày |
| Weekly | 8 tuần | Lịch sử vài tháng |
| Monthly | 12 tháng | Yêu cầu dài hạn theo policy |
| Immutable/offline | Theo threat model | Kháng xóa/sửa bởi tài khoản bị chiếm |

Lịch thực tế có thể khác rất nhiều. Không xóa base backup khi incremental/WAL còn phụ thuộc nó. Retention phải xử lý cả **legal hold, data deletion policies và encryption key lifecycle**.

**Đừng cấp quyền `DELETE` trên mọi bản sao cho account upload hàng ngày**. Khi cần prune, dùng principal khác, được audit và bị ràng buộc bởi chính sách retention/immutability. Không chạy `docker volume prune` hay `docker system prune` trên Docker Engine dùng chung như một bước tự động của backup script.

### 6.3. Encryption, checksum và chữ ký không giống nhau

- **SHA-256:** phát hiện file khác so với checksum đã tin cậy; không chống attacker đổi cùng lúc file và checksum.
- **Encryption at rest:** bảo vệ nội dung backup nếu storage bị truy cập trái phép, phụ thuộc key policy.
- **TLS in transit:** bảo vệ khi vận chuyển archive.
- **Signature/authenticated manifest:** giúp phát hiện sửa đổi trái phép nếu signing key được bảo vệ độc lập.
- **Immutable/WORM storage:** hạn chế xóa/sửa trong thời gian retention nếu được nền tảng thực thi.
- **Restore drill:** xác minh rằng backup có thể tạo lại hệ thống và dữ liệu thực tế, không chỉ giải nén được.

Một bản dump được mã hóa tốt nhưng **mất key** là bản backup không thể khôi phục. Ngược lại, bản backup chỉ có checksum nhưng được chia sẻ công khai vẫn tạo rủi ro dữ liệu cá nhân.

### 6.4. Quy trình key và secret không nằm trong zip backup thông thường

Một release manifest có thể ghi:

~~~yaml
backup_set: "20261130T020000Z"
project: "orders-staging"
image_revision: "reviewed-digest"
config_revision: "reviewed-git-commit"
secret_reference: "vault/path/version-permitted-to-log"
backup_key_reference: "kms/key-alias"
plaintext_secret_values: false
restore_test_status: pending
~~~

Không lưu mật khẩu hoặc private key plaintext chỉ vì “để restore cho nhanh”. Nếu khôi phục database cần credentials, thiết kế **kho bí mật có thể khôi phục và quyền cấp token mới** riêng. Đặc biệt đổi `POSTGRES_PASSWORD_FILE` trên host không tự thay password role đã lưu trong database cũ; credential rotation phải có bước server-side.

## 7. Runbook chọn điểm khôi phục và thao tác có kiểm soát

Khi có sự cố:

1. **Phân loại:** lỗi logic ứng dụng, DB bị xóa, file bị mất, ransomware, host disk failure hay deploy sai?
2. **Ngăn phát sinh thêm hại:** dừng ghi/traffic đúng scope khi cần, giữ chứng cứ; đừng chạy `down --volumes`.
3. **Xác định backup set/consistency point:** tìm bản gần nhất trước sự cố, phù hợp RPO.
4. **Kiểm tra artifact và key:** archive, hashes, off-host objects, permission decrypt và tình trạng legal hold.
5. **Xác minh scope:** DB/schema, globals, files, config, image, secrets và external dependencies.
6. **Restore vào sandbox trước** nếu cho phép, tránh ghi đè dữ liệu gốc hoặc external volume dùng chung.
7. **Kiểm chứng nghiệp vụ:** số bản ghi, file tồn tại, kiểm tra DB refs ↔ uploads, checksum, permissions, HTTP/SQL smoke test.
8. **Đo RTO thực tế** từ lúc bắt đầu đến lúc người dùng có thể làm việc.
9. **Lập kế hoạch cutover:** DNS/gateway, application shutdown, connection pools, cache warming, migration compatibility.
10. **Ghi kết quả và audit:** ai duyệt, ai thao tác, artifacts/version, giới hạn dữ liệu mất, rollback.
11. **Không xóa bản gốc** nếu còn cần điều tra hoặc chưa có bản thay thế đạt policy.
12. **Hậu kiểm:** cập nhật lịch/scope/quyền/monitoring/retention từ nguyên nhân thực.

### Những thao tác không được làm khi chưa có quyền và kế hoạch

- Không `pg_restore --clean` vào DB production theo tên service suy đoán.
- Không giải nén `tar.gz` không đáng tin vào volume nguồn; archive có thể chứa path/symlink bất thường.
- Không sửa trực tiếp PGDATA từ container khác.
- Không sao chép production dump vào laptop hoặc CI dev không được phê duyệt.
- Không giải mã toàn bộ backup rồi đăng vào log/ticket.
- Không xóa incremental base hoặc bản duy nhất restore được để lấy dung lượng.
- Không xem một file `.dump` hợp lệ về format là bằng chứng đã phục hồi xong hệ thống.

## 8. Monitoring và bằng chứng thành công

Một backup pipeline tốt có các tín hiệu đo được:

| Tín hiệu | Câu hỏi cần trả lời |
| --- | --- |
| `last_restore_usable_backup_at` | Bản gần nhất thực sự có thể lấy để restore được tạo lúc nào? |
| `consistency_at` | Dữ liệu backup tương ứng thời điểm nào? |
| `archive_complete` | Các artifact bắt buộc đều không còn `.part` và có size hợp lệ? |
| `checksum_verified` | Nguồn và bản off-host có trùng checksum? |
| `off_host_verified` | Đã đọc được object từ failure domain độc lập? |
| `encrypted_and_key_available` | Có thể decrypt và key còn hợp lệ? |
| `retention_lock` | Bản sao đang được bảo vệ khỏi xóa đúng hạn? |
| `restore_drill_result` | Restore và smoke test có pass? |
| `RTO_measurement` | Thời gian phục hồi có đạt mục tiêu? |
| `backup_reader_privileges` | Tài khoản backup chỉ có quyền đúng scope? |
| `source_impact` | Backup làm tăng IO/DB latency tới mức nào? |

Ví dụ manifest **chỉ mang tính mẫu, chưa phải kết quả lab**:

~~~json
{
  "backup_set": "20261130T020000Z",
  "consistency_point": "application-writers-quiesced",
  "artifacts": [
    "labdb-lab-20261130T020000Z.dump",
    "uploads-20261130T020000Z.tar.gz"
  ],
  "checksum_verified": true,
  "off_host_verified": false,
  "restore_drill": "pending",
  "secret_values_in_archive": false
}
~~~

Đừng đổi `off_host_verified` thành `true` nếu mới có `./backups` trên cùng host. Đừng báo `restore_drill: passed` chỉ vì checksum trùng. Từng trạng thái phải dựa trên hành động đã thực hiện và bằng chứng đã lưu.

## 9. Bảng lỗi và phương pháp chẩn đoán

| Triệu chứng | Nguyên nhân khả dĩ | Cách khắc phục |
| --- | --- | --- |
| Chỉ backup DB, restore thiếu files | Scope chưa bao gồm uploads | Inventory/backup cả volumes/object storage và consistency check |
| `pg_dump` lỗi permission denied | Role thiếu SELECT/USAGE/sequence hoặc RLS | Cấp quyền hẹp theo objects, không mặc định SUPERUSER |
| Backup role INSERT được | Role/grants quá rộng | Thu hồi quyền, kiểm tra role inheritance và backup audit |
| `pg_dump -n lab` thiếu object | Scope chỉ một schema | Cập nhật scope/backup toàn DB khi phù hợp, kiểm tra globals |
| Archive PGDATA tar không phục hồi | Copy raw DB khi đang ghi | Dùng engine-aware backup, snapshot recovery đúng quy trình |
| Hai artifacts cùng ID nhưng dữ liệu lệch | Writers vẫn hoạt động | Quiesce/snapshot/versioned objects, consistency point thực |
| Lịch backup chồng nhau | Job lâu hơn cadence, không lock | Lock/timeout và ID duy nhất; không overwrite |
| Backup file 0 B hoặc `.part` | Job bị ngắt/đầy disk | Exit checks, tmp rename, alert và retry có kiểm soát |
| SHA OK nhưng restore lỗi | Format/schema/version khác hoặc archive thiếu data | Restore drill, catalog/extension/roles audit |
| Dump trên host bị mất cùng disk | Không có bản off-host | Upload sang failure domain khác, test fetch/decrypt |
| Backup operator xóa được lịch sử | IAM không tách write/delete | Append-only/object lock và retention role riêng |
| Không decrypt được backup | KMS key/permission mất | Key recovery, rotation runbook và test định kỳ |
| Backup tự in password | Debug echo/`set -x`/argument | Dùng secrets, tắt tracing, rotate credential lộ |
| Docker context nhầm | CLI đang nối Engine khác | `docker context show`, project labels, approval |
| Redis cache backup nhưng đơn hàng mất | Phân loại nguồn dữ liệu sai | Ưu tiên system of record và dependency mapping |
| File upload restore ghi đè nội dung mới | Restore vào source volume | Restore vào volume mới, diff/cutover có kiểm soát |
| Quên external DB/storage | Chỉ quan sát `docker volume ls` | Inventory tài sản ngoài Compose |
| Backup chạy xong nhưng chưa off-host | Upload hoặc encryption step fail | Chỉ công bố success sau off-host verification |
| `down -v` xóa source data | Nhầm cleanup với backup | Restore từ bản được quản lý, tránh cleanup phá hủy |
| Retention xóa nhầm base backup | Quên chuỗi incremental/WAL | Chain-aware retention, legal hold và restore tests |
| Backup job dùng Docker socket | Trao đặc quyền daemon quá rộng | Orchestrate từ trusted scheduler, không mount socket |
| Host secret file không đọc được | UID/GID/mode của local file-backed secret | Kiểm tra quyền thực, chọn secret provider phù hợp |
| DB role password đổi trong file nhưng không auth | Database role chưa rotate | Rotation tại DB + client credential đồng bộ |
| Backup chậm, ảnh hưởng production | IO, nén, snapshot, full table scan | Stagger, rate limits, performance metrics |
| Job thành công nhưng RPO bị vượt | Đo theo schedule thay vì điểm backup có thể restore | Theo dõi consistency timestamp và off-host status |
| Không ai có quyền restore | Quá tách quyền nhưng thiếu on-call/runbook | Phê duyệt restore access, key recovery và diễn tập |
| Backup quá cũ vẫn giữ dữ liệu nhạy cảm | Retention/delete policy thiếu | Review pháp lý, data lifecycle và secure erasure |

### Bộ lệnh điều tra chỉ đọc

~~~bash
docker context show
docker compose config --quiet
docker compose ps --all
docker compose config --volumes
docker volume ls --filter "label=com.docker.compose.project=backup-scope-lab"
docker compose logs --timestamps --tail=50 db

# Xem role có đặc quyền cao không, không in password.
docker compose exec db psql -U lab_admin -d labdb -c \
  "SELECT rolname, rolsuper, rolcreatedb, rolcreaterole
   FROM pg_roles WHERE rolname = 'backup_reader';"

# Xem artifact local; KHÔNG cat dump hoặc secret.
ls -lh backups/
~~~

Trong production, `docker compose config` đầy đủ hoặc `docker inspect` toàn bộ có thể in paths, env values, mount metadata nhạy cảm. Dùng bộ lọc và quyền phù hợp; không đưa raw output vào kênh công khai.

## 10. Checklist review thời điểm, phạm vi và quyền

1. **Mỗi loại dữ liệu có owner và phân loại rõ**: DB, uploads, cache, queue, configs, secrets.
2. **RPO/RTO được người chịu trách nhiệm phê duyệt**, không chỉ DevOps tự chọn.
3. **Có cadence và consistency point** tương ứng mức thay đổi dữ liệu.
4. **Lịch tính tới off-host verified** chứ không chỉ `pg_dump` exit 0.
5. **Đặt timezone/UTC rõ** trong backup filenames, manifests, logs và scheduler.
6. **Chống overlap** bằng lock, timeout, unique backup ID, retry và alert.
7. **Có danh sách source assets đầy đủ**, gồm volumes/bind mounts/external services.
8. **DB backup dùng công cụ theo engine**, không tar trực tiếp PGDATA đang active.
9. **Chọn full/incremental/WAL/PITR** theo RPO và khả năng khôi phục thực tế.
10. **Đảm bảo DB–uploads consistency** bằng quiesce/snapshot hoặc thiết kế versioned.
11. **Có backup reader quyền hẹp**, kiểm tra thực tế trên schema/table/sequence.
12. **Backup files job mount source read-only**, không có quyền sửa files nguồn.
13. **Không mount Docker socket** vào backup container.
14. **Backup writer không có quyền xóa history** hoặc đổi retention.
15. **Restore operator có quyền target riêng**, không mặc định được quyền production.
16. **Secrets có lifecycle riêng**, không lưu plaintext trong archive/config public.
17. **Staging backup directory bị giới hạn quyền host**, không dùng chmod 777.
18. **Bản sao được chuyển off-host**, tránh chung host/disk failure domain.
19. **Có encryption và key recovery**, không giữ key chung với data plaintext.
20. **Có checksum/signature và immutable/offline copy khi cần**.
21. **Không đánh dấu success khi artifact còn `.part` hoặc thiếu catalog/hash**.
22. **Quản lý retention theo chain và legal hold**, không xóa base backup còn dùng.
23. **Có monitoring last-success và alerts** về độ cũ backup, IO, size, upload failure.
24. **Có restore drill vào môi trường riêng**, so sánh row counts/files/metadata.
25. **Restore drill kiểm tra nghiệp vụ**, không chỉ format/checksum.
26. **Ghi image/config/schema version** để triển khai lại hệ thống đúng phiên bản.
27. **Có kế hoạch rollback/cutover** không ghi đè source vô ý.
28. **Cấp quyền thử production restore theo approval và audit**.
29. **Không dùng `down --volumes`/`prune` trong quy trình backup thường ngày**.
30. **Xem lại scope backup khi thêm service, schema, volume hoặc external dependency**.

## 11. Câu hỏi tự kiểm tra

**Câu 1.** RPO và RTO khác nhau thế nào?  
**Đáp án:** RPO là độ cũ dữ liệu khôi phục được chấp nhận; RTO là thời gian tối đa phục hồi dịch vụ.

**Câu 2.** Vì sao backup hàng ngày không tự đáp ứng RPO 15 phút?  
**Đáp án:** Khoảng giữa các điểm backup có thể dài hàng giờ; cần cơ chế incremental/log/PITR hoặc cadence phù hợp.

**Câu 3.** Cùng tên `BACKUP_SET` có tạo atomic snapshot DB và uploads không?  
**Đáp án:** Không. Phải quiesce writers, snapshot có điều phối hoặc cơ chế consistency tương đương.

**Câu 4.** Tại sao `pg_dump` phù hợp hơn `tar` PGDATA đang chạy?  
**Đáp án:** `pg_dump` dùng transaction snapshot được PostgreSQL quản lý, còn raw file copy live không mặc nhiên nhất quán.

**Câu 5.** `pg_dump --schema=lab` có backup toàn bộ cluster không?  
**Đáp án:** Không, chỉ các đối tượng trong scope của một database, không tự bao gồm globals/roles khác.

**Câu 6.** Bản DB backup có đường dẫn upload nhưng không có file thì sao?  
**Đáp án:** Restore có thể có broken references; phải backup files và kiểm tra liên kết.

**Câu 7.** Named volume Docker đã là off-host backup chưa?  
**Đáp án:** Chưa. Đó là live storage, vẫn cùng failure domain nếu dùng driver local.

**Câu 8.** Backup reader có cần superuser không?  
**Đáp án:** Không mặc định; ưu tiên CONNECT/USAGE/SELECT đúng phạm vi, xét ngoại lệ theo RLS/objects.

**Câu 9.** Vì sao nên tách quyền backup writer và delete/retention?  
**Đáp án:** Tài khoản backup bị chiếm quyền sẽ khó xóa/sửa toàn bộ lịch sử bản sao.

**Câu 10.** Mount uploads `:ro` chặn điều gì?  
**Đáp án:** Chặn job ghi vào source mount, không chặn nó sửa staging output được cấp writable.

**Câu 11.** SHA-256 có chứng minh archive không bị giả mạo không?  
**Đáp án:** Không nếu attacker đổi cả archive và checksum; cần authenticated manifest/immutability.

**Câu 12.** Vì sao dùng `.part` rồi `mv`?  
**Đáp án:** Tránh coi file đang được ghi dở là artifact đã hoàn tất.

**Câu 13.** `pg_restore --list` pass đã đủ công bố backup restore-ready chưa?  
**Đáp án:** Chưa, cần thử restore và kiểm tra dữ liệu/nghiệp vụ.

**Câu 14.** Trong lab, source DB có 2 rows sau backup, restore cũ có mấy rows?  
**Đáp án:** 1 row, vì backup được tạo trước lần INSERT tiếp theo.

**Câu 15.** Vì sao restore DB vào `restore_pgdata`?  
**Đáp án:** Để không ghi đè hoặc phá dữ liệu trong `postgres_data` nguồn.

**Câu 16.** Vì sao `restore_files` không mount source uploads làm đích?  
**Đáp án:** Restore có thể ghi đè file mới; dùng volume cô lập rồi kiểm tra và cutover có kiểm soát.

**Câu 17.** `down --volumes` có nguy cơ gì?  
**Đáp án:** Nó có thể xóa named volumes source và restore, kể cả dữ liệu cần giữ.

**Câu 18.** File-backed Compose secret có tự là KMS không?  
**Đáp án:** Không. Phải bảo vệ file nguồn/host, quản trị key/rotation theo hệ thống riêng.

**Câu 19.** Vì sao tránh đưa password vào command-line arguments?  
**Đáp án:** Process inspection/log/automation metadata có thể tiết lộ giá trị.

**Câu 20.** Backup DB trong lab có thể INSERT không?  
**Đáp án:** Không theo grants thiết kế; phép thử INSERT bằng `backup_reader` dự kiến bị permission denied.

**Câu 21.** Tại sao cache Redis có thể không cần backup?  
**Đáp án:** Nếu chỉ là cache có thể tái tạo; queue/session quan trọng phải phân loại lại.

**Câu 22.** Khi host mất ổ đĩa, backup trong thư mục cùng host giúp được gì?  
**Đáp án:** Không bảo đảm, vì backup cùng failure domain; cần bản off-host.

**Câu 23.** Tại sao metadata nên giữ secret reference thay vì secret value?  
**Đáp án:** Tránh tạo một archive/manifest làm lộ credential; vault và rotation cần tách.

**Câu 24.** Ai nên được phép restore vào production?  
**Đáp án:** Restore operator được phê duyệt, có audit và scope target riêng; không mặc định mọi backup writer.

**Câu 25.** `Persistent=true` của systemd timer có đủ bảo đảm RPO không?  
**Đáp án:** Không; nó có thể chạy bù lịch nhưng không phục hồi dữ liệu đã mất hoặc bản chưa off-host.

**Câu 26.** Vì sao phải chống overlap giữa các backup jobs?  
**Đáp án:** Tránh tranh I/O, ghi đè artifact, sai consistency và trạng thái last-success.

**Câu 27.** Bản backup đã mã hóa nhưng mất key có khôi phục được không?  
**Đáp án:** Không. Key recovery phải được thử trong restore drill.

**Câu 28.** Restore SQL thành công đã đủ coi ứng dụng phục hồi chưa?  
**Đáp án:** Chưa; phải kiểm tra file uploads, ACL, schema, secret, health và luồng nghiệp vụ.

**Câu 29.** Vì sao timestamp bắt đầu job và consistency point phải tách?  
**Đáp án:** Backup có thể kéo dài; độ mới dữ liệu phản ánh snapshot, không phải lúc file kết thúc ghi.

**Câu 30.** Có nên đưa production dump vào CI dev để tiện test không?  
**Đáp án:** Không mặc định; dump có thể chứa dữ liệu nhạy cảm, cần môi trường được phép hoặc dữ liệu đã làm giả/ẩn danh.

**Ghi nhớ:** Một bản sao lưu đáng tin là **bộ artifact có consistency point, scope đủ phục hồi nghiệp vụ, quyền đọc/ghi/xóa tách biệt, nguồn ngoài host, integrity/immutability, key recovery và restore drill**. Docker Compose giúp chạy các jobs gắn với đúng service/volume, nhưng không thay thế thiết kế RPO/RTO, IAM, scheduler, backup storage hay kế hoạch phục hồi.

## Tài liệu tham khảo

- Docker Docs — [Use volumes in Compose](https://docs.docker.com/compose/how-tos/volumes/): named volumes, source ownership và vòng đời dữ liệu.
- Docker Docs — [Docker Engine volumes](https://docs.docker.com/engine/storage/volumes/): backup, restore và migration volumes.
- Docker Docs — [Use secrets in Compose](https://docs.docker.com/compose/how-tos/use-secrets/): file-backed secrets và per-service grants.
- Docker Docs — [Compose profiles](https://docs.docker.com/compose/how-tos/profiles/): tách one-off backup/restore jobs khỏi stack mặc định.
- Docker Docs — [`docker compose run`](https://docs.docker.com/reference/cli/docker/compose/run/): chạy one-off container, `--rm` và environment flags.
- Docker Docs — [`docker compose down`](https://docs.docker.com/reference/cli/docker/compose/down/): tác động của `--volumes` và giữ named volume mặc định.
- PostgreSQL Docs — [`pg_dump`](https://www.postgresql.org/docs/current/app-pgdump.html): consistent logical dump, custom format, privileges và schema selection.
- PostgreSQL Docs — [`pg_restore`](https://www.postgresql.org/docs/current/app-pgrestore.html): list catalog, restore, transaction và error handling.
- PostgreSQL Docs — [`pg_dumpall`](https://www.postgresql.org/docs/current/app-pg-dumpall.html): cluster-wide backup và global objects.
- PostgreSQL Docs — [Continuous archiving and PITR](https://www.postgresql.org/docs/current/continuous-archiving.html): base backups, WAL và point-in-time recovery.
- PostgreSQL Docs — [`GRANT`](https://www.postgresql.org/docs/current/sql-grant.html) và [`ALTER DEFAULT PRIVILEGES`](https://www.postgresql.org/docs/current/sql-alterdefaultprivileges.html): quyền đọc tối thiểu.
- Docker Official Image — [PostgreSQL](https://github.com/docker-library/docs/blob/master/postgres/README.md): initialization scripts, `POSTGRES_PASSWORD_FILE` và PGDATA.
- Redis Docs — [Persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/): RDB/AOF và durability.
