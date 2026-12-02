# Khôi phục dữ liệu vào môi trường cô lập để kiểm chứng

## 1. Bài toán: “có file backup” chưa chứng minh “phục hồi được”

Một nhóm vận hành ứng dụng đa container bằng **Docker Compose**: API nhận yêu cầu, PostgreSQL chứa dữ liệu giao dịch, Redis giữ cache, worker xử lý hàng đợi. Một tác vụ đã tạo file `labdb.dump` mỗi đêm; dashboard backup báo xanh. Nhưng khi sự cố xóa nhầm bảng xảy ra, nhóm mới phát hiện file dump không đọc được, thiếu schema, không có quyền restore hoặc phải thử khôi phục ngay trên database đang phục vụ người dùng.

Để tránh trường hợp này, cần **diễn tập khôi phục (restore drill)** trên một **môi trường đích cô lập** trước khi phụ thuộc vào bản backup:

1. Xác định rõ bản backup, nguồn gốc, thời điểm, phiên bản PostgreSQL và phạm vi dữ liệu.
2. Tạo môi trường khôi phục riêng, không chia sẻ dữ liệu, credential và endpoint với nguồn.
3. Kiểm tra file dump/metadata và restore vào một database đích mới.
4. Chạy phép thử cấu trúc, ràng buộc, dữ liệu và khả năng khởi động ứng dụng.
5. Ghi kết quả, thời gian khôi phục, giới hạn và cách xử lý thất bại.
6. Dọn riêng tài nguyên diễn tập, **không đụng dữ liệu nguồn**.

Bài học này thuộc chương **Sao lưu và phục hồi** của module **DEVOPS_DOCKER_COMPOSE**. Trọng tâm không chỉ là chạy `pg_restore`, mà là **chứng minh một bản sao lưu có thể dùng được trong ranh giới Compose kiểm soát**, bao gồm project, network, named volume, secrets, healthcheck, quyền và quy trình kiểm chứng.

> **Nguyên tắc:** Không chạy thử restore lên production, không trỏ công cụ restore vào database nguồn, không dùng `--clean`/`dropdb` tùy tiện, và không xóa named volume để “làm lại”. Một bản backup chỉ đáng tin hơn sau khi đã **khôi phục thành công ở nơi tách biệt và kiểm chứng được bằng dữ liệu thật**.

## 2. Các khái niệm: backup, restore, recovery và verification

| Khái niệm | Câu hỏi trả lời | Ví dụ |
|---|---|---|
| **Backup** | Có tạo và lưu bản sao dữ liệu hay không? | `pg_dump -Fc` xuất logical archive |
| **Restore** | Có tái tạo dữ liệu từ bản sao vào đích không? | `pg_restore` vào DB đích mới |
| **Recovery** | Hệ thống có quay lại trạng thái phục vụ mục tiêu được không? | DB + schema + roles + ứng dụng + kết nối hoạt động |
| **Verification** | Có bằng chứng dữ liệu và tính năng đúng không? | Số bản ghi, tổng tiền, constraints, smoke test |
| **Restore drill** | Quy trình phục hồi có lặp lại được và được đo không? | CI/test định kỳ, ghi thời gian và kết quả |
| **Isolation** | Khôi phục thử có thể ảnh hưởng nguồn/production không? | Project/Engine/network/credential/dữ liệu tách biệt |

**Backup thành công** chỉ chứng minh công cụ đã tạo một artifact tại thời điểm nào đó. `pg_restore` trả exit code 0 chỉ là **bước đầu**. Bạn còn cần đối chiếu dữ liệu, schema, quyền, phiên bản và đường đi từ ứng dụng đến DB.

### 2.1. RPO và RTO cần được đặt trước khi diễn tập

- **RPO (Recovery Point Objective):** mức mất mát dữ liệu tối đa có thể chấp nhận, thường thể hiện theo độ cũ của điểm phục hồi. Ví dụ RPO 1 giờ nghĩa là cần phương án khôi phục đủ gần sự cố, không phải chỉ có file dump đêm qua.
- **RTO (Recovery Time Objective):** thời gian tối đa được phép để dịch vụ quay lại mức hoạt động đã định nghĩa sau sự cố.
- **Restore duration:** khoảng từ khi bắt đầu dựng đích đến khi dữ liệu được khôi phục; đây chỉ là **một phần** của RTO.
- **Verification duration:** thời gian kiểm tra dữ liệu, schema, quyền và ứng dụng; phải tính vào bài diễn tập.

Ví dụ giả định: một dump hoàn thành lúc 02:00, sự cố lúc 11:00; nếu không có WAL/PITR hoặc các backup bổ sung, không thể tự tuyên bố RPO 1 giờ chỉ vì dump còn nguyên. Nếu restore mất 15 phút nhưng ứng dụng cần 45 phút để kiểm chứng và mở traffic, không thể quảng cáo RTO 15 phút.

**Bài lab dưới đây là diễn tập với dữ liệu giả**, không đo SLA thật. Người học có thể tự bấm giờ; không coi con số ví dụ thành cam kết production.

### 2.2. Chọn đúng mức kiểm chứng

```mermaid
flowchart TD
    B["Bản backup được nhận"]
    Meta["Provenance, checksum,<br/>PostgreSQL version, phạm vi"]
    Iso["Môi trường đích cô lập:<br/>Engine/project/network/volume/secret"]
    Load["Khôi phục bằng pg_restore<br/>vào DB trống"]
    SQL["Schema, row count, tổng,<br/>constraints, sequences"]
    App["App smoke test, logs,<br/>integrations được vô hiệu hóa"]
    Report["Biên bản PASS/FAIL,<br/>RPO/RTO đo được"]
    B --> Meta --> Iso --> Load --> SQL --> App --> Report
```

Một phép `pg_restore --list` chỉ xác nhận có thể đọc **mục lục archive**, **không** xác nhận toàn bộ dữ liệu đã khôi phục hay ứng dụng dùng được. Ngược lại, một endpoint HTTP trả 200 sau restore **không** chứng minh mọi bản ghi/constraint đều đúng.

## 3. “Môi trường cô lập” nghĩa là gì trong Docker Compose?

### 3.1. Ba ranh giới kỹ thuật trong lab

Hai project được khởi tạo bằng cùng `compose.yaml` nhưng dùng `-p` khác nhau:

```text
Docker Engine thử nghiệm (cùng máy hoặc VM lab)
│
├── Compose project: dr-source
│   ├── db (postgres:17-alpine)
│   ├── network: dr-source_isolated (internal)
│   ├── volume: dr-source_db_data
│   └── secret source: secrets/source_password.txt
│
└── Compose project: dr-verify
    ├── db (postgres:17-alpine)
    ├── network: dr-verify_isolated (internal)
    ├── volume: dr-verify_db_data
    └── secret source: secrets/recovery_password.txt

Host CLI workspace
└── backups/labdb.dump  (binary archive, có checksum)
```

**Project name** giúp Compose tách tên container, network và named volume theo project. **Mạng `internal: true`** hạn chế kết nối ra ngoài qua mạng Compose đó. **Không khai báo `ports`** nên PostgreSQL không được publish ra host.

Ngoài ra, secret file cho nguồn và đích là **hai file khác nhau**. Công cụ restore hoạt động trên container **đích `dr-verify`**, không kết nối production endpoint nào.

### 3.2. Project riêng không phải ranh giới bảo mật tuyệt đối

| Cơ chế | Giúp gì? | Không bảo đảm điều gì? |
|---|---|---|
| `-p dr-source` / `-p dr-verify` | Tách tên và tài nguyên do Compose tạo | Không ngăn người có quyền Docker Engine điều khiển cả hai |
| Named volume không khai báo `name` cố định | Mỗi project có dữ liệu DB riêng | Không bảo vệ nếu operator cố ý mount volume khác |
| Network `internal: true` | Ngăn external connectivity từ network đó theo Docker network model | Không thay firewall/host hardening hoặc kiểm soát Engine |
| Không khai báo `ports` | Không mở cổng DB trực tiếp trên host | Không ngăn container cùng network truy cập DB |
| Secret source riêng | Không tái sử dụng credential nguồn ở đích | Không tự quản lý rotation, ACL hay quyền xem daemon |
| Image/tag riêng | Có thể chốt phiên bản tương thích khi diễn tập | Không tự bảo đảm image an toàn hoặc đầy đủ extension |

**Đối với backup production có dữ liệu nhạy cảm, mức an toàn cao hơn thường là một Docker Engine/VM/VPC hoặc tài khoản hạ tầng riêng**, network egress bị chặn, credential chỉ có quyền cần thiết, truy cập có audit, retention giới hạn và dữ liệu được masking/anonymization theo chính sách.

Đừng diễn giải hai project trên **cùng một Engine** là “air gap” thực sự. Một người có quyền Docker daemon thường có khả năng rất mạnh với container, network và volume.

### 3.3. Những cấu hình làm mất cô lập

Các lựa chọn cần đánh giá hoặc tránh trong môi trường phục hồi:

```yaml
# PHẢN VÍ DỤ: không đưa nguyên vào bài lab.
services:
  db:
    container_name: shared-db
    network_mode: host
    ports:
      - "5432:5432"
    volumes:
      - /production/pgdata:/var/lib/postgresql/data
```

Các vấn đề:

- `container_name` cố định có thể va chạm giữa project.
- `network_mode: host` dùng network host, phá giả định network project.
- `ports: "5432:5432"` công bố DB trên host.
- Bind mount vào `/production/pgdata` có thể ghi trực tiếp vào dữ liệu nguồn.
- `external: true` hoặc `name: shared-volume` ở volume/network có thể khiến tài nguyên được dùng chung ngoài ý muốn.

Khi làm recovery drill, kiểm tra **resolved Compose model** và mounts thật trước khi chạy restore, không chỉ nhìn tệp YAML gốc.

## 4. Hiểu loại backup trước khi chọn công cụ restore

### 4.1. Logical dump PostgreSQL

Các công cụ liên quan:

| Công cụ | Đầu ra/đích | Vai trò |
|---|---|---|
| `pg_dump -Fc` | File archive custom format | Xuất một database theo snapshot nhất quán, có mục lục, dùng với `pg_restore` |
| `pg_restore -l` | Mục lục archive | Xem object entries; không thực thi restore |
| `pg_restore -d targetdb` | Database đích | Tái tạo schema và data từ archive |
| `psql -f script.sql` | Database đích | Chạy SQL script, dùng với plain SQL dump hoặc verification |
| `pg_dumpall --globals-only` | SQL script | Sao lưu global objects như roles/tablespaces khi cần |
| Base backup + WAL | Tập dữ liệu physical/WAL | Phục hồi instance/PITR, khác logical dump một DB |

Bài lab dùng **PostgreSQL 17** ở cả nguồn và đích, cùng logical archive `-Fc`. Cách này giúp tránh một lớp rủi ro tương thích phiên bản.

### 4.2. Những gì logical dump một DB không bao phủ

`pg_dump` **không phải** backup toàn bộ Docker Compose project. Tùy hệ thống, bạn còn phải có:

- Roles, quyền global, tablespaces và cấu hình cluster.
- Database khác cùng instance.
- File upload/object storage và dữ liệu ngoài PostgreSQL.
- Redis persistence, queue messages, cache/session hoặc external services.
- Image, Compose files, biến môi trường, secret references, phiên bản migration.
- WAL/PITR nếu RPO yêu cầu khôi phục tới một thời điểm gần sự cố.
- Encryption keys, certificate và quy trình rotation.
- Metadata backup: provenance, UTC timestamp, checksum, retention.

Không thể lấy một dump duy nhất rồi khẳng định toàn bộ stack đã được backup và có thể khôi phục nguyên trạng.

### 4.3. Không copy trực tiếp PGDATA đang ghi để làm backup tùy tiện

Một thao tác kiểu:

```bash
# PHẢN VÍ DỤ — không dùng để backup PostgreSQL đang hoạt động:
docker cp some-running-db:/var/lib/postgresql/data ./pgdata-copy
```

không tự tạo snapshot nhất quán của database đang ghi. Với physical backup, cần công cụ/snapshot/quiesce/WAL và quy trình được PostgreSQL/storage hỗ trợ. Bài này dùng `pg_dump` và kiểm chứng `pg_restore`.

### 4.4. Cẩn thận với phiên bản pg_dump/pg_restore và extensions

- Dùng client dump/restore tương thích với phiên bản PostgreSQL nguồn và đích.
- Không giả định có thể restore dump từ phiên bản PostgreSQL **mới** vào server **cũ** mà không có điều chỉnh.
- Extension, collation, encoding, locale và hệ điều hành có thể gây khác biệt hành vi dù SQL restore không báo lỗi.
- Custom archive giúp xem mục lục và chọn nội dung restore; vẫn cần SQL/app verification.
- Nếu đổi major version khi diễn tập, lập thêm test cho migrations, index/extension behavior và query compatibility.

Trong lab, dùng cùng image tag `postgres:17-alpine` cho hai project để tập trung vào cơ chế cô lập và kiểm chứng.

## 5. Những lớp bằng chứng của một restore drill có thể tin cậy

### 5.1. Bảng acceptance criteria

| Lớp | Kiểm tra | Điều kiện PASS mẫu |
|---|---|---|
| File | Artifact tồn tại, kích thước hợp lý, checksum được ghi nhận | SHA-256 của file được kiểm tra trùng manifest |
| Format | `pg_restore --list` đọc archive | Exit code 0; có TABLE và TABLE DATA mong đợi |
| Đích | Context/project/volume/secret/network cô lập | `dr-verify` không dùng volume của `dr-source` |
| Restore | `pg_restore` trả 0 trong DB đích mới | Không có lỗi SQL; transaction được commit |
| Schema | Table, primary key, unique/check constraints và indexes | Query catalog/insert test theo mục đích |
| Dữ liệu | Record count, tập key và tổng tiền | So khớp baseline do nguồn ghi lúc backup |
| Sequence | ID tiếp theo không va chạm | Insert thử có thể thành công theo transaction rollback |
| Quyền | App role đọc/ghi đúng phạm vi | Không dựa vào superuser của lab trong production |
| Ứng dụng | Health/readiness và nghiệp vụ đọc mẫu | Pass trong môi trường **không gửi side effects** |
| Cô lập | Không có email/webhook/payment/queue outbound thật | Egress bị kiểm soát; job gây tác dụng phụ bị tắt |
| Thời gian | Đo restore + verify và so với mục tiêu | Có số liệu thật, không chỉ ước lượng |
| Kết quả | Báo cáo PASS/FAIL và người xác nhận | Artifact và runbook có traceability |

Trong lab, chúng ta thực hiện những lớp có thể chứng minh bằng SQL, checksum, Docker Inspect và Compose. Kiểm thử quyền ứng dụng/side effect của production cần runbook riêng.

### 5.2. Baseline phải gắn với điểm backup

Nếu nguồn tiếp tục ghi sau khi dump được tạo, **số dòng hiện tại của nguồn** có thể khác dump mà không có lỗi. Hãy dùng:

- Dữ liệu baseline được tạo cố định trước backup trong lab.
- Timestamp/snapshot và manifest của bản backup thật.
- Test nghiệp vụ được đo tại thời điểm tương ứng.
- Các tiêu chí chấp nhận theo RPO, thay vì ép backup phải bằng dữ liệu nguồn **hiện tại**.

Đừng kết luận khôi phục sai chỉ vì production tiếp tục nhận đơn hàng sau thời điểm backup.

## 6. Quy trình an toàn trước khi bắt đầu restore

### 6.1. Preflight sáu câu hỏi

1. **Nguồn là gì?** Tên DB, Engine, project, phiên bản và dữ liệu nào được phép sao lưu?
2. **Đích là gì?** Engine/project/DB mới, volume nào, secret nào, có thực sự tách nguồn không?
3. **Artifact ở đâu?** Được cấp quyền đọc, có checksum/provenance, có bị hỏng không?
4. **Dữ liệu có nhạy cảm không?** Có quyền đưa vào test/DR workspace và chính sách hủy/ẩn danh không?
5. **Lệnh có phá dữ liệu không?** Có `--clean`, `--create`, `dropdb`, `down -v`, mounts external hay không?
6. **Khi nào coi là PASS?** Có assertions dữ liệu, schema và application smoke test nào?

### 6.2. Tách quyền đọc từ nguồn và quyền ghi ở đích

Một mô hình production đúng hướng:

```mermaid
flowchart LR
    Prod["Nguồn production<br/>read-only backup account"]
    Artifact["Backup repository<br/>checksum + encryption"]
    Staging["DR isolated Engine<br/>restore account/DB mới"]
    Verify["Verification SQL + app smoke<br/>network egress disabled"]
    Report["Biên bản + đo RTO/RPO"]
    Prod -->|"backup có audit"| Artifact
    Artifact -->|"artifact được phê duyệt"| Staging
    Staging --> Verify
    Verify --> Report
```

Nguồn và đích phải có quyền riêng. Trong lab để đơn giản, thao tác `pg_dump` và `pg_restore` qua local Unix socket của database container bằng role `labuser`, **không phải** mẫu cấp quyền production. Trong triển khai thật, tạo account backup hạn chế và account restore riêng; hạn chế quyền superuser, kiểm tra owner/ACL và tin cậy archive trước khi thực thi.

### 6.3. Mặc định chọn đích mới, không restore đè

Để phòng sai phạm vi:

- Tạo database/cluster target **mới và rỗng**.
- Không dùng `--clean` trong lab.
- Không sử dụng `--create` kèm hành vi drop/create DB trên môi trường chưa xác minh.
- Dùng `--single-transaction --exit-on-error` cho restore nhỏ khi phù hợp.
- Kiểm tra `psql` đích có table trước restore hay không.
- **Không chạy “thử” restore trên nguồn** rồi dựa vào rollback như phương án bảo vệ.

Với tập dữ liệu lớn, `--single-transaction` có thể giữ nhiều lock và tốn tài nguyên; cần thiết kế transaction/chunk/validation riêng, không nhân bản cứng cấu hình lab.

## 7. Lab tự chứa: tạo backup và khôi phục vào project cô lập

### 7.1. Phạm vi lab

Lab có một database demo chứa ba đơn hàng **giả**, không có dữ liệu cá nhân. Ta sẽ:

1. Dựng `dr-source`, seed ba bản ghi, kiểm tra nguồn.
2. Tạo custom-format dump bằng `pg_dump -Fc` **trong container nguồn**.
3. Copy file nhị phân ra host bằng `docker cp`, ghi checksum.
4. Tạo **project riêng** `dr-verify` với password khác và named volume khác.
5. Copy archive vào container **đích**, xem mục lục, restore vào DB trống.
6. Chạy script SQL có assertions, xác minh ràng buộc và nguồn không bị thay đổi.
7. Dọn `dr-verify` an toàn, giữ `dr-source` và bản backup.

Dùng một bản `compose.yaml` được điều khiển bằng `-p` và `--env-file`:

```text
restore-validation-lab/
├── compose.yaml
├── .gitignore
├── config/
│   ├── source.env
│   └── recovery.env
├── secrets/
│   ├── source_password.txt       # local only
│   └── recovery_password.txt     # local only
├── sql/
│   ├── seed.sql
│   └── verify.sql
└── backups/
    └── labdb.dump               # tạo sau, binary artifact
```

**Không chạy lab trên Docker context production.** Chỉ thực hành trên Engine thử nghiệm với đủ quyền và bộ nhớ, disk. Không tự thay đường dẫn `backups` bằng thư mục chứa backup production có dữ liệu nhạy cảm nếu chưa có phê duyệt.

### 7.2. Tạo workspace và file password demo

Trên Bash/Zsh (đứng ở root `restore-validation-lab`):

```bash
mkdir -p config secrets sql backups
printf '%s' 'source-lab-only-password' > secrets/source_password.txt
printf '%s' 'recovery-lab-only-password' > secrets/recovery_password.txt
```

Trên Windows PowerShell:

```powershell
New-Item -ItemType Directory -Force -Path config, secrets, sql, backups
Set-Content -Path secrets/source_password.txt -Value 'source-lab-only-password' -Encoding Ascii -NoNewline
Set-Content -Path secrets/recovery_password.txt -Value 'recovery-lab-only-password' -Encoding Ascii -NoNewline
```

Hai mật khẩu khác nhau giúp người học thấy **project không cần dùng chung credential**. Giá trị chỉ dành cho bài thực hành, không dùng lại trong môi trường thực.

**Về file permissions:** kiểm tra quyền file nguồn trên host, đặc biệt khi Docker Engine rootless hoặc chạy trên Linux không cùng UID/GID. Với Compose file-backed secrets, thuộc tính owner/mode có thể chịu giới hạn của cơ chế bind mount. Không dùng `chmod 777` cho secret và không commit file này lên Git.

### 7.3. config/source.env

```dotenv
# File chỉ chứa đường dẫn secret cho lần chạy SOURCE.
DB_PASSWORD_SOURCE=./secrets/source_password.txt
```

### 7.4. config/recovery.env

```dotenv
# File chỉ chứa đường dẫn secret cho lần chạy RECOVERY.
DB_PASSWORD_SOURCE=./secrets/recovery_password.txt
```

`--env-file` cấp giá trị **Compose interpolation**, ở đây chỉ là đường dẫn. Nó **không** tự đưa mọi biến từ file vào container environment. Secret thật được mount theo khai báo `secrets:`.

### 7.5. .gitignore

```gitignore
secrets/
backups/
.env
.env.*
*.dump
*.backup
*.log
```

Trong repo thật, `.gitignore` không xóa lịch sử một secret/backup đã commit. Nếu dữ liệu nhạy cảm bị lộ, phải xử lý incident và rotation thay vì chỉ thêm pattern.

### 7.6. compose.yaml — database chỉ dùng network internal

```yaml
services:
  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_DB: labdb
      POSTGRES_USER: labuser
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
      - type: bind
        source: ./sql
        target: /lab/sql
        read_only: true
        bind:
          create_host_path: false
    networks:
      - isolated
    healthcheck:
      test:
        - CMD-SHELL
        - 'pg_isready -h 127.0.0.1 -U "$$POSTGRES_USER" -d "$$POSTGRES_DB" -t 2'
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 20s

networks:
  isolated:
    internal: true

volumes:
  db_data: {}

secrets:
  db_password:
    file: "${DB_PASSWORD_SOURCE:?Choose the environment-specific secret source}"
```

**Quan sát các giới hạn thiết kế:**

| Phần | Điều kiện |
|---|---|
| Không có top-level `name` | `-p` của CLI quyết định project rõ ràng |
| Không có `container_name` | Không ràng một tên container cố định giữa project |
| Không có `ports` | Không publish cổng 5432 trên host |
| `networks.isolated.internal: true` | Network của container hạn chế external connectivity |
| `volumes.db_data: {}` | Compose tạo named volume riêng theo project |
| `POSTGRES_PASSWORD_FILE` | PostgreSQL nhận password qua file secret |
| `db_password.file` có interpolation | Mỗi lần chọn nguồn secret riêng bằng `--env-file` |
| `./sql` bind read-only | Chỉ seed/verify SQL mẫu, không mount dữ liệu DB host |
| `pg_isready` | Đo DB nhận kết nối lúc startup; không thay test SQL nghiệp vụ |

**Quan trọng:** một project riêng **không ngăn** người có quyền Docker Engine điều khiển cả hai database. Không chạy thêm container với `network_mode: host`, `privileged: true`, external network hoặc mount `docker.sock` để bỏ qua mạng cô lập.

### 7.7. sql/seed.sql — dữ liệu giả có expected output

```sql
\set ON_ERROR_STOP on

BEGIN;

CREATE TABLE IF NOT EXISTS public.orders (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_code TEXT NOT NULL UNIQUE,
    amount_cents INTEGER NOT NULL CHECK (amount_cents > 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

INSERT INTO public.orders (order_code, amount_cents)
VALUES
    ('ORD-001', 1250),
    ('ORD-002', 4999),
    ('ORD-003', 1499)
ON CONFLICT (order_code) DO NOTHING;

COMMIT;

SELECT COUNT(*) AS row_count,
       SUM(amount_cents) AS total_cents
FROM public.orders;
```

Kết quả dự kiến cho lần seed đầu:

```text
row_count = 3
total_cents = 7748
```

`ON CONFLICT DO NOTHING` giúp chạy lại script trên **nguồn demo** không tạo thêm bản ghi có cùng `order_code`. Điều đó không thay thế migration/versioning cho hệ thống thật.

### 7.8. sql/verify.sql — phép kiểm chứng có exit code thất bại

Không chỉ in số liệu rồi yêu cầu người học tự đoán. Script verification chủ động **RAISE EXCEPTION** nếu dữ liệu không khớp:

```sql
\set ON_ERROR_STOP on

DO $verify$
DECLARE
    v_count BIGINT;
    v_total BIGINT;
    v_fingerprint TEXT;
BEGIN
    SELECT COUNT(*),
           COALESCE(SUM(amount_cents), 0),
           STRING_AGG(
               order_code || ':' || amount_cents::TEXT,
               ',' ORDER BY order_code
           )
      INTO v_count, v_total, v_fingerprint
      FROM public.orders;

    IF v_count <> 3 OR v_total <> 7748 THEN
        RAISE EXCEPTION
            'data mismatch: count %, total %', v_count, v_total;
    END IF;

    IF v_fingerprint IS DISTINCT FROM
       'ORD-001:1250,ORD-002:4999,ORD-003:1499' THEN
        RAISE EXCEPTION
            'logical fingerprint mismatch: %', v_fingerprint;
    END IF;

    IF NOT EXISTS (
        SELECT 1
        FROM pg_constraint c
        JOIN pg_class t ON t.oid = c.conrelid
        WHERE t.relname = 'orders'
          AND c.contype = 'p'
    ) THEN
        RAISE EXCEPTION 'orders primary key missing';
    END IF;

    RAISE NOTICE
        'VERIFY PASS: rows %, total %, fingerprint %',
        v_count, v_total, v_fingerprint;
END
$verify$;
```

`-v ON_ERROR_STOP=1` với `psql` bảo đảm một SQL error khiến command trả exit code khác 0, phù hợp để fail CI.

**Giới hạn:** kiểm tra ba bản ghi giả là deterministic nhưng **không đại diện cho dữ liệu production**. Ở hệ thống thật, xây assertions từ các bất biến nghiệp vụ, bảng/quy mô, đối chiếu hệ thống nguồn tại điểm backup, constraint/index/sequence và quyền. Không đặt một fingerprint chứa dữ liệu cá nhân vào log công khai.

## 8. Bước 1 — Preflight: nhận diện đúng Engine, project và secret

### 8.1. Kiểm tra Docker context trước khi thay đổi state

```bash
docker compose version
docker context show
docker info --format 'Engine={{.Name}}'
docker compose -p dr-source --env-file ./config/source.env \
  -f compose.yaml config --quiet
docker compose -p dr-verify --env-file ./config/recovery.env \
  -f compose.yaml config --quiet
```

Trên PowerShell, dùng lệnh một dòng tương đương:

```powershell
docker compose -p dr-source --env-file ./config/source.env -f compose.yaml config --quiet
docker compose -p dr-verify --env-file ./config/recovery.env -f compose.yaml config --quiet
```

`config --quiet` xác minh cú pháp/nội suy/model, nhưng **không** khẳng định restore không chạm production nếu bạn đang chọn nhầm Docker context hoặc mount volume external. Kiểm tra nguồn secret, network và volume trong model; **không chia sẻ public output `config`** nếu có secrets/giá trị nhạy cảm.

### 8.2. Thêm một kiểm tra thủ công trước lệnh quan trọng

Trước các lệnh `up`, `pg_dump` và `pg_restore`, xác nhận:

```text
Docker Engine: thử nghiệm, không phải production
Working directory: restore-validation-lab
Source project: dr-source
Recovery project: dr-verify
Source secret path: ./secrets/source_password.txt
Recovery secret path: ./secrets/recovery_password.txt
DB name: labdb
DB service name: db
Host DB port: KHÔNG CÓ
Named volumes: dự kiến có tên project riêng
Network: internal: true
```

Nếu không chắc một trong các dòng trên, **dừng thao tác có thay đổi state** và xác minh lại. Cảnh báo này đặc biệt quan trọng với lệnh `docker cp` và `pg_restore` vì chúng xử lý artifact có thể chứa dữ liệu nhạy cảm.

## 9. Bước 2 — Khởi tạo database nguồn và seed dữ liệu

### 9.1. Start source project

Trên Bash/Zsh:

```bash
docker compose -p dr-source --env-file ./config/source.env \
  -f compose.yaml up -d --wait --wait-timeout 120 db
```

Trên PowerShell:

```powershell
docker compose -p dr-source --env-file ./config/source.env -f compose.yaml up -d --wait --wait-timeout 120 db
```

Tùy chọn `--wait` yêu cầu phiên bản Docker Compose hỗ trợ; nếu CLI cũ, bỏ `--wait --wait-timeout 120` và quan sát `docker compose ps` cho đến khi DB healthy.

### 9.2. Chạy seed từ file SQL read-only đã mount

```bash
docker compose -p dr-source --env-file ./config/source.env \
  -f compose.yaml exec -T db \
  psql -U labuser -d labdb -v ON_ERROR_STOP=1 -f /lab/sql/seed.sql
```

PowerShell:

```powershell
docker compose -p dr-source --env-file ./config/source.env -f compose.yaml exec -T db psql -U labuser -d labdb -v ON_ERROR_STOP=1 -f /lab/sql/seed.sql
```

Lệnh `psql` ở đây chạy **bên trong DB container** qua Unix-domain socket theo cấu hình local của official image trong lab. Nó **không** mở cổng PostgreSQL lên host. Mô hình production phải sử dụng phương thức xác thực/role được kiểm soát, không coi cách này là một mẫu cấp quyền ngoài môi trường demo.

### 9.3. Xác minh nguồn trước backup

```bash
docker compose -p dr-source --env-file ./config/source.env \
  -f compose.yaml exec -T db \
  psql -U labuser -d labdb -v ON_ERROR_STOP=1 -f /lab/sql/verify.sql
```

Phép thử phải hiện một `NOTICE` `VERIFY PASS` và exit code 0. Nếu không pass, **không tạo backup để rồi cố restore**: sửa seed/test trên nguồn demo trước.

Xem trạng thái nguồn:

```bash
docker compose -p dr-source --env-file ./config/source.env \
  -f compose.yaml ps
```

Đọc log có giới hạn nếu cần:

```bash
docker compose -p dr-source --env-file ./config/source.env \
  -f compose.yaml logs --tail=50 db
```

## 10. Bước 3 — Tạo custom archive mà không làm hỏng binary

### 10.1. Dump vào file tạm bên trong DB container

```bash
docker compose -p dr-source --env-file ./config/source.env \
  -f compose.yaml exec -T db \
  pg_dump -U labuser -d labdb -Fc -f /tmp/labdb.dump
```

- `-Fc`: custom-format archive dùng với `pg_restore`.
- `-f /tmp/labdb.dump`: ghi file trong container demo, **không** đưa binary qua stdout.
- `pg_dump` sử dụng snapshot nhất quán ở mức database theo cơ chế PostgreSQL, không tự bao gồm globals/external storage.
- `/tmp` ở đây là vị trí **tạm** trong container. Khi container bị recreate, file này có thể mất. Vì vậy cần copy ra nơi lưu backup trước khi làm việc tiếp.

### 10.2. Xem mục lục archive ngay tại nguồn

```bash
docker compose -p dr-source --env-file ./config/source.env \
  -f compose.yaml exec -T db \
  pg_restore --list /tmp/labdb.dump
```

Bạn nên thấy các entry liên quan bảng `public.orders`, TABLE DATA, constraints/sequence. Mục lục này giúp xác nhận archive có cấu trúc mong đợi, nhưng **không chứng minh mọi byte dữ liệu và mọi permission đều phục hồi được**.

Nếu `pg_dump` hoặc `pg_restore --list` trả mã khác 0, **dừng** và sửa nguyên nhân. Đừng copy file hỏng sang nơi phục hồi rồi thử `--clean`.

### 10.3. Copy binary từ Docker container sang host bằng docker cp

**Bash/Zsh:**

```bash
source_id="$(docker compose -p dr-source --env-file ./config/source.env \
  -f compose.yaml ps -q db)"

# Xác nhận source_id không rỗng trước khi copy.
printf 'Source container id: %s\n' "$source_id"

docker cp "${source_id}:/tmp/labdb.dump" ./backups/labdb.dump
```

**PowerShell:**

```powershell
$sourceId = docker compose -p dr-source --env-file ./config/source.env -f compose.yaml ps -q db
Write-Output "Source container id: $sourceId"
docker cp "${sourceId}:/tmp/labdb.dump" "./backups/labdb.dump"
```

Thay giá trị container ID bằng kết quả thật; nếu biến rỗng, **không chạy `docker cp`**.

**Vì sao không dùng `pg_dump -Fc > backup.dump` làm bước chính?** Trong một số môi trường, đặc biệt PowerShell 5.1, chuyển hướng đầu ra binary qua PowerShell có thể thay đổi encoding/bytes và gây hỏng archive. `docker cp` chép file nhị phân trực tiếp qua Docker API mà không phải đi qua text pipeline.

Sau khi file đã được copy và kiểm tra, có thể dọn file tạm **trong container nguồn demo** nếu không còn cần:

```bash
docker compose -p dr-source --env-file ./config/source.env \
  -f compose.yaml exec -T db rm -f /tmp/labdb.dump
```

**Không** xóa `./backups/labdb.dump` chỉ vì đã xóa temp trong container. Trong production, backup nên được gửi tới kho lưu **mã hóa, kiểm soát truy cập, có retention và bản sao ngoài vị trí nguồn**.

### 10.4. Kiểm tra checksum và ghi manifest

Trên Linux/macOS Bash:

```bash
sha256sum ./backups/labdb.dump
```

Trên PowerShell:

```powershell
Get-FileHash -Path ./backups/labdb.dump -Algorithm SHA256
```

Ghi kết quả vào biên bản diễn tập hoặc manifest được bảo vệ, ví dụ:

```text
artifact: backups/labdb.dump
format: pg_dump custom (-Fc)
source_project: dr-source
source_database: labdb
postgres_major: 17
backup_completed_utc: <thời điểm đo thực>
sha256: <giá trị lấy từ công cụ SHA-256>
size_bytes: <kích thước file thực>
dump_exit_code: 0
catalog_check: pg_restore --list exit 0
data_classification: synthetic
operator: <người thực hiện>
```

Đây là **mẫu cần điền giá trị thật**, không phải kết quả được đo sẵn. Hash giúp phát hiện file thay đổi/hỏng khi lưu hoặc di chuyển; **không** chứng minh nội dung SQL đúng hoặc dump không có dữ liệu nhạy cảm.

**Quy tắc:** nếu nhận backup từ người khác, phải so sánh checksum với manifest có nguồn đáng tin cậy. Tính hash của một file rồi tự xác nhận “hash khớp với chính nó” không chứng minh provenance hay tính toàn vẹn trong đường vận chuyển.

## 11. Bước 4 — Khởi tạo recovery project với volume mới

### 11.1. Khởi động đích riêng

**Bash/Zsh:**

```bash
docker compose -p dr-verify --env-file ./config/recovery.env \
  -f compose.yaml up -d --wait --wait-timeout 120 db
```

**PowerShell:**

```powershell
docker compose -p dr-verify --env-file ./config/recovery.env -f compose.yaml up -d --wait --wait-timeout 120 db
```

Cả source và recovery dùng service name `db` bên trong project của mình, nhưng Compose tạo container/network/volume **khác nhau**. Mật khẩu recovery khác source và DB không có host port.

### 11.2. So sánh đúng cả hai project trước restore

```bash
docker compose -p dr-source --env-file ./config/source.env \
  -f compose.yaml ps

docker compose -p dr-verify --env-file ./config/recovery.env \
  -f compose.yaml ps
```

Lấy container ID để tránh copy nhầm:

**Bash/Zsh:**

```bash
source_id="$(docker compose -p dr-source --env-file ./config/source.env \
  -f compose.yaml ps -q db)"
target_id="$(docker compose -p dr-verify --env-file ./config/recovery.env \
  -f compose.yaml ps -q db)"
printf 'source=%s\ntarget=%s\n' "$source_id" "$target_id"
```

**PowerShell:**

```powershell
$sourceId = docker compose -p dr-source --env-file ./config/source.env -f compose.yaml ps -q db
$targetId = docker compose -p dr-verify --env-file ./config/recovery.env -f compose.yaml ps -q db
Write-Output "source=$sourceId"
Write-Output "target=$targetId"
```

Nếu hai ID giống nhau, rỗng hoặc bạn không xác minh được Engine/project đúng, **không restore**. Đó là lỗi trong quy trình lựa chọn đích.

### 11.3. Kiểm tra volume và network cô lập

```bash
docker volume ls --filter label=com.docker.compose.project=dr-source
docker volume ls --filter label=com.docker.compose.project=dr-verify

docker network ls --filter label=com.docker.compose.project=dr-source
docker network ls --filter label=com.docker.compose.project=dr-verify
```

Những tên thường gặp:

```text
dr-source_db_data       dr-source_isolated
dr-verify_db_data       dr-verify_isolated
```

Tên thực tế do Compose/Engine tạo, có thể khác theo phiên bản/cấu hình. Quan trọng là **không cùng một volume/network resource ID** và không có `external:true`/`name:` cố định vô tình chia sẻ.

Nếu cần xem mounts của target:

**Bash/Zsh:**

```bash
docker inspect "$target_id" --format '{{json .Mounts}}'
```

**PowerShell:**

```powershell
docker inspect $targetId --format '{{json .Mounts}}'
```

Docker Inspect có thể tiết lộ mount paths/metadata nhạy cảm. Không dán nguyên JSON inspect vào tài liệu công khai khi làm việc với backup production.

### 11.4. Xác nhận recovery database đang rỗng

```bash
docker compose -p dr-verify --env-file ./config/recovery.env \
  -f compose.yaml exec -T db \
  psql -U labuser -d labdb -tAc \
  "SELECT COUNT(*) FROM pg_catalog.pg_tables WHERE schemaname='public';"
```

Dự kiến kết quả là `0` vì `dr-verify` dùng volume vừa tạo và chỉ có database `labdb` trống.

Nếu không bằng 0, **không tiếp tục restore** cho tới khi xác định đó có phải dữ liệu hợp lệ cần bảo vệ hay không. Không chạy `dropdb`/`--clean` theo phản xạ. Cần tạo một recovery project/volume **mới có tên riêng**, sau khi xác minh không tác động dữ liệu cũ.

## 12. Bước 5 — Chuyển artifact và restore chỉ vào đích

### 12.1. Copy archive lên container đích, không sửa nguồn

**Bash/Zsh:**

```bash
# target_id được kiểm tra ở bước trước.
docker cp ./backups/labdb.dump "${target_id}:/tmp/labdb.dump"
```

**PowerShell:**

```powershell
docker cp "./backups/labdb.dump" "${targetId}:/tmp/labdb.dump"
```

Không dùng source ID làm đối số đích. File tạm ở `/tmp` của container `dr-verify`; nó không phải volume database.

### 12.2. Đọc mục lục archive trong container đích

```bash
docker compose -p dr-verify --env-file ./config/recovery.env \
  -f compose.yaml exec -T db \
  pg_restore --list /tmp/labdb.dump
```

Nếu lệnh trên lỗi, đừng thử restore. So checksum của artifact host với bản đã được nhận. Trên `postgres:17-alpine`, BusyBox thường cung cấp `sha256sum`:

```bash
docker compose -p dr-verify --env-file ./config/recovery.env \
  -f compose.yaml exec -T db \
  sha256sum /tmp/labdb.dump
```

So sánh hash **bên trong đích** với hash đã ghi ở host. Nếu khác, kiểm tra artifact transfer/quyền/đường dẫn; không tự chấp nhận file chỉ vì `pg_restore --list` đọc được vài entry.

### 12.3. Restore vào labdb của recovery project

```bash
docker compose -p dr-verify --env-file ./config/recovery.env \
  -f compose.yaml exec -T db \
  pg_restore \
    --no-owner \
    --no-privileges \
    --exit-on-error \
    --single-transaction \
    --dbname=labdb \
    --username=labuser \
    /tmp/labdb.dump
```

Trên **PowerShell**, viết toàn bộ lệnh một dòng:

```powershell
docker compose -p dr-verify --env-file ./config/recovery.env -f compose.yaml exec -T db pg_restore --no-owner --no-privileges --exit-on-error --single-transaction --dbname=labdb --username=labuser /tmp/labdb.dump
```

Ý nghĩa chính:

- `pg_restore` thực thi nội dung custom archive trên **database labdb thuộc `dr-verify`**.
- `--no-owner`: không cố áp dụng ownership của nguồn.
- `--no-privileges`: không áp dụng GRANT/REVOKE từ nguồn.
- `--exit-on-error`: không âm thầm tiếp tục khi một SQL statement lỗi.
- `--single-transaction`: với archive/operations tương thích trong lab, restore hoặc commit toàn bộ hoặc rollback nếu có lỗi. Tùy chọn này hàm ý `--exit-on-error`.
- **Không** dùng `--clean`: target được tạo trống, không có lý do xóa object đang tồn tại.
- **Không** dùng `--create`: không đổi database đích ngoài `labdb` đã xác minh.
- **Không** dùng `--jobs` đồng thời với `--single-transaction`, vì PostgreSQL không cho kết hợp.

**Quan trọng:** `--no-owner`/`--no-privileges` **không biến backup thành file vô hại**. Dump từ nguồn không đáng tin có thể chứa function/SQL gây tác dụng phụ; khi restore có thể thực thi code. Chỉ dùng archive được phép và đích tách biệt, không mở egress, không cấp superuser production.

### 12.4. Không lặp lại restore đè nếu lần đầu thất bại

Nếu `pg_restore` trả nonzero:

1. Giữ log, exit code và danh sách lỗi.
2. Kiểm tra archive checksum, PostgreSQL/extension compatibility, quyền và DB trống.
3. Không thêm `--clean` để “cho hết lỗi”.
4. Nếu target đã có thay đổi sau những thao tác khác, tạo project/volume DR **mới**.
5. Chỉ chạy lại sau khi nguyên nhân đã được xử lý và môi trường đích được xác minh rỗng/sạch.

Đặc biệt: không restore lên `dr-source` để “thử xem file có hoạt động không”. Thao tác đó có thể ghi đè dữ liệu nguồn.

## 13. Bước 6 — Kiểm chứng dữ liệu và cấu trúc sau restore

### 13.1. Chạy verify.sql trên recovery

**Bash/Zsh:**

```bash
docker compose -p dr-verify --env-file ./config/recovery.env \
  -f compose.yaml exec -T db \
  psql -U labuser -d labdb -v ON_ERROR_STOP=1 -f /lab/sql/verify.sql
```

**PowerShell:**

```powershell
docker compose -p dr-verify --env-file ./config/recovery.env -f compose.yaml exec -T db psql -U labuser -d labdb -v ON_ERROR_STOP=1 -f /lab/sql/verify.sql
```

Kỳ vọng:

```text
NOTICE: VERIFY PASS: rows 3, total 7748, fingerprint ORD-001:1250,ORD-002:4999,ORD-003:1499
```

Nếu count/total/fingerprint/primary key không khớp, script gây SQL error và `psql` trả khác 0. Với CI, phải coi kết quả đó là **FAIL**, không chỉ tìm chuỗi “3 rows” trong log.

### 13.2. Kiểm chứng sequence không va chạm, không thay đổi dữ liệu đích

Có thể chạy một phép thử insert **trong transaction rồi rollback** trên recovery DB:

```bash
docker compose -p dr-verify --env-file ./config/recovery.env \
  -f compose.yaml exec -T db \
  psql -U labuser -d labdb -v ON_ERROR_STOP=1 \
  -c "BEGIN; INSERT INTO public.orders (order_code, amount_cents) VALUES ('VERIFY-TRANSIENT', 100); ROLLBACK;"
```

Phép thử bảo đảm table/constraint/sequence cho phép insert dữ liệu mới theo điều kiện lab, rồi rollback row đó. **Lưu ý PostgreSQL sequences không rollback giá trị sequence đã cấp**, nên sau test sequence có thể nhảy một số; đây là lý do không làm phép thử kiểu này trên database nguồn/production để “đối chiếu”.

Muốn chỉ đọc tuyệt đối, có thể so sánh `pg_get_serial_sequence`, max(id), thông tin sequence/constraint qua catalog, nhưng **kết quả đọc không thay thế hoàn toàn insert smoke test** ở môi trường được phép ghi.

### 13.3. Kiểm tra dữ liệu nguồn không bị chạm vào

Sau restore, chạy lại verify trên **dr-source**:

```bash
docker compose -p dr-source --env-file ./config/source.env \
  -f compose.yaml exec -T db \
  psql -U labuser -d labdb -v ON_ERROR_STOP=1 -f /lab/sql/verify.sql
```

Bài lab không có tác vụ nào làm thay đổi nguồn trong giai đoạn restore; xác minh lại nguồn và các IDs/volumes khác nhau là bằng chứng cần ghi trong biên bản.

**Không** kiểm tra độc lập bằng cách chỉ gọi `docker compose ps`: container Up không chứng minh bảng/row còn nguyên.

### 13.4. Phân biệt kiểm tra ở từng lớp

```mermaid
flowchart TD
    Archive["Archive SHA-256 + TOC"]
    DB["pg_restore exit 0"]
    Schema["Bảng, ràng buộc, sequence"]
    Data["3 rows, sum=7748,<br/>fingerprint đúng"]
    Source["Source không bị thay đổi"]
    App["Smoke test ứng dụng cô lập"]
    Exit["Báo cáo PASS/FAIL"]
    Archive --> DB --> Schema --> Data --> Source --> App --> Exit
```

**Một bản backup PASS ở lớp DB nhưng FAIL ở app** vẫn cần xử lý. Ví dụ app version mới yêu cầu cột chưa có, extension thiếu, role không đủ quyền, schema migration không tương thích hoặc hệ thống gửi email/webhook ra production.

Trong lab này không chạy app nghiệp vụ đầy đủ, nên **chỉ khẳng định đã kiểm chứng DB logic/metadata**, không khẳng định toàn bộ ứng dụng có RTO production đáp ứng.

## 14. Bước 7 — Ghi biên bản phục hồi có thể lặp lại

Một mẫu báo cáo kỹ thuật:

```text
DR exercise id: dr-postgres-demo-001
Operator: <điền người thực hiện>
Executed at UTC: <điền thời gian thật>

SOURCE:
  Compose project: dr-source
  Docker context/Engine: <giá trị đã kiểm tra>
  DB service: db
  Postgres major: 17
  DB name: labdb
  Source logical data baseline: 3 rows, 7748 cents

BACKUP:
  File: backups/labdb.dump
  Format: pg_dump custom (-Fc)
  Created UTC: <thời điểm thực>
  SHA-256: <hash thực>
  Size bytes: <kích thước thực>
  Catalog readable: PASS/FAIL

RESTORE TARGET:
  Compose project: dr-verify
  Docker context/Engine: <giá trị đã kiểm tra>
  Network: internal, separate project
  DB volume ID/name: <giá trị thực>
  Target password source: DIFFERENT FROM SOURCE
  Host port exposure: NONE
  Target empty before restore: PASS/FAIL

VERIFICATION:
  pg_restore exit code: <số thực>
  verify.sql assertions: PASS/FAIL
  Source verified unchanged: PASS/FAIL
  App smoke tests: NOT IN THIS LAB / actual result
  Isolation and side effect review: PASS/FAIL
  Restore duration: <số đo thực>
  Verification duration: <số đo thực>
  RPO/RTO assessment: <dựa trên SLA và artifact age>
  Overall: PASS/FAIL

EVIDENCE:
  Backup manifest/hash location: <đường dẫn được bảo vệ>
  Logs/CI run: <ID được cấp quyền truy cập>
  Known limitations: <extension, roles, external files...>
  Owner/sign-off: <người duyệt>
```

Không tự điền `PASS` nếu chưa chạy kiểm tra. Bản đồ dữ liệu (data classification) và quyền xem biên bản phải được kiểm soát; ngay cả tên bảng, định danh khách hàng hoặc hostnames cũng có thể nhạy cảm trong tổ chức.

### 14.1. Đo bằng đồng hồ thật, không đoán

Khi diễn tập CI hoặc thủ công, ghi:

- Thời điểm bắt đầu chuẩn bị target.
- Thời điểm target healthy.
- Thời điểm `pg_restore` start/end và exit code.
- Thời điểm SQL/app verification hoàn tất.
- Thời điểm môi trường có thể nhận request giả nếu có app.
- Tổng thời gian và nút thắt (image pull, disk I/O, extension install, SQL verify, manual approval).

Thời gian đo từ lab vài KB **không ngoại suy tuyến tính** sang database hàng TB hoặc nhiều external services. Với production, thử trên kích thước/tải/độ phức tạp đại diện.

## 15. Kiểm tra cô lập bằng hành vi, không chỉ bằng tên

### 15.1. Không có host port không nghĩa mọi đường kết nối bị chặn

Không khai báo `ports` nghĩa PostgreSQL không được publish cổng ra host theo Compose service này. Nhưng:

- Container trên cùng network vẫn có thể kết nối DB.
- Docker Engine administrator có thể `exec` vào DB.
- Container khác có đặc quyền có thể gắn thêm network/mount theo quyền.
- Các dịch vụ external/host khác vẫn có ranh giới riêng cần được quản lý.

Mạng `internal: true` giảm external connectivity qua network đó, **không thay thế** firewall, VPC isolation, egress policy, least privilege và audit cho restore production.

### 15.2. Hai project cùng Docker Engine vẫn chia sẻ tài nguyên vật lý

`dr-source` và `dr-verify` có thể tiêu thụ cùng CPU, RAM, disk I/O và dung lượng của một Docker host/VM. Restore nặng có thể gây chậm nguồn dù **không ghi vào volume của nguồn**.

Với production, nên diễn tập restore trên một Engine/VM riêng để tránh cạnh tranh I/O, cgroup memory, disk và network. Nếu buộc chạy cùng host thử nghiệm, cần quota tài nguyên và thời gian cho phép.

### 15.3. Phân biệt network/volume names và IDs

Không chỉ nhìn chuỗi `dr-source_db_data`; khi có cấu hình `external` hoặc `name`, hai service có thể cùng mount một volume được đặt tên khác.

Kiểm tra:

- Compose model có `external:true`, `name:` hay hardcoded bind mount không?
- `docker inspect <containerID> .Mounts`: nguồn mount là gì?
- `docker volume inspect`: labels, name, driver, mountpoint phù hợp không?
- `docker network inspect`: container nào tham gia network?
- Docker context của cả hai project có đúng nơi dự kiến không?

Nếu kết quả có cùng volume ID hoặc cùng raw PGDATA path, **dừng phục hồi** và thiết kế lại đích cô lập.

### 15.4. Credentials và data masking

Dù `dr-verify` dùng password khác source trong lab, **nội dung dump** vẫn là dữ liệu nguồn. Nếu dump là dữ liệu production, nó có thể chứa:

- Email, số điện thoại, địa chỉ hoặc thông tin định danh.
- Payment token, session, API keys lưu nhầm trong DB.
- Dữ liệu nghiệp vụ bị ràng buộc pháp lý/hợp đồng.
- Endpoint callback/webhook cấu hình trong bảng dữ liệu.
- Nội dung có thể kích hoạt job khi app được khởi động.

Một giải pháp an toàn cần **phê duyệt nguồn dữ liệu**, chính sách masking/anonymization và egress isolation **trước** khi cho phép app/worker chạy trên bản khôi phục. Mask sau restore chưa tự biến kho dữ liệu ban đầu thành an toàn nếu môi trường đích có người/đường truyền không được phép.

## 16. Các lỗi thường gặp trong restore drill

| Triệu chứng | Nguyên nhân có thể | Kiểm tra/hành động |
|---|---|---|
| `config --quiet` báo thiếu `DB_PASSWORD_SOURCE` | Quên `--env-file`/sai key | Chọn đúng file nguồn secret theo project |
| Project recovery dùng volume nguồn | Sai `-p`, external/named volume hoặc bind PGDATA | Ngừng restore, inspect Mounts và tạo target mới |
| `docker compose ps` chỉ thấy một DB | Dùng nhầm project/context hoặc chưa start recovery | `ps -a` ở cả `dr-source` và `dr-verify` |
| Recovery DB không healthy | Image pull, password file, init/volume permissions | Logs DB/healthcheck, secret source và Engine |
| `pg_isready` healthy nhưng `psql` lỗi | Probe không xác minh credential/query app đầy đủ | Dùng psql thật và kiểm tra DB/role |
| `pg_dump` trả nonzero | Permission, disk, DB connection, version mismatch | Giữ stderr, sửa nguồn/công cụ, không copy file nửa vời |
| `pg_restore --list` lỗi | Archive hỏng, sai định dạng, bị đổi bytes | So checksum, provenance, format/client version |
| Binary dump bị hỏng sau khi redirect PowerShell | Pipeline text encoding (đặc biệt Windows PowerShell 5.1) | Dùng `pg_dump -f` trong container + `docker cp` |
| Copy lên target không được | Sai container ID, target không chạy, thiếu dung lượng | Xác minh `target_id`, disk và artifact |
| `pg_restore` báo relation already exists | Target không trống hoặc đã restore trước | Không `--clean`, chọn DB/project DR mới |
| `pg_restore` báo role missing | Archive mang owner/ACL role không tồn tại | `--no-owner --no-privileges` khi phù hợp; thiết kế roles riêng |
| Extension missing | Target thiếu extension hoặc version tương thích | Chuẩn bị image/extension và phê duyệt trước restore |
| Restore thành công nhưng verify FAIL | Thiếu data, sai backup timestamp/schema hoặc kỳ vọng | Kiểm tra manifest, baseline và SQL assertions |
| Nguồn có số dòng lớn hơn backup | Có thay đổi sau điểm snapshot | So với thời điểm backup/RPO, không phải nguồn hiện tại |
| Test insert tạo gap sequence | Sequence không rollback | Chỉ thực hiện trên recovery, ghi rõ side effect |
| API sau restore gửi webhook thật | Egress/feature flags chưa bị khóa | Dừng app/worker, tách Engine/network, mask và vô hiệu outbound |
| Lệnh `down -v` làm mất data | Xóa named volume | Chỉ `down` khi cần giữ dữ liệu; áp dụng backup/restore policy |
| Restore chậm ảnh hưởng source | Hai project cùng dùng host CPU/I/O | Dời DR drill sang Engine/VM riêng |
| Checksum có nhưng dữ liệu sai | File nguyên vẹn nhưng backup thiếu scope/đã sai khi tạo | SQL/app verification và backup policy |
| Không có bằng chứng RTO | Chỉ đo thời gian `pg_restore` | Đo cả provisioning, permissions, app smoke, phê duyệt |
| Docker logs biến mất sau dọn | Container bị remove và log không retained | Thu thập logs/manifest trước cleanup |
| PostgreSQL data bị copy raw lúc chạy | Physical copy không nhất quán | Dùng logical dump hoặc physical backup/WAL đúng chuẩn |

### 16.1. Lệnh chẩn đoán ít phá dữ liệu

```bash
docker context show
docker compose -p dr-source --env-file ./config/source.env \
  -f compose.yaml ps -a
docker compose -p dr-verify --env-file ./config/recovery.env \
  -f compose.yaml ps -a
docker compose -p dr-verify --env-file ./config/recovery.env \
  -f compose.yaml logs --tail=100 db
docker volume ls --filter label=com.docker.compose.project=dr-verify
docker network ls --filter label=com.docker.compose.project=dr-verify
```

Nếu có lỗi ở `pg_restore`, **không** chạy ngay những lệnh có tác động mạnh như `docker volume rm`, `docker compose down -v` hoặc `pg_restore --clean`. Kiểm tra lỗi trước khi sửa môi trường.

## 17. Thử nghiệm thất bại an toàn

### 17.1. Khi backup bị hỏng

Giả sử archive chuyển qua một công cụ text khiến checksum sai:

1. **Không** restore file đó.
2. So SHA-256 với manifest nguồn.
3. Chạy `pg_restore --list` chỉ để xác định format/readability, không coi nó thay checksum.
4. Lấy lại archive từ nguồn/backup repository được tin cậy.
5. Ghi FAIL vào báo cáo diễn tập nếu không thể có backup hợp lệ trong mục tiêu RTO.

Không sửa trực tiếp archive production hoặc nới `pg_restore` flags để cố bỏ qua lỗi.

### 17.2. Khi target đã có dữ liệu

Nếu truy vấn số public tables của `dr-verify` trả khác 0 trước restore:

1. Kiểm tra bạn có chọn đúng project và volume không.
2. Xác định đó có phải một bản restore cũ cần giữ evidence không.
3. Nếu cần thử mới, dùng **project DR mới có tên riêng** sau khi kiểm tra không dùng chung external resources.
4. Không gọi `--clean` để xóa object chỉ vì muốn nhanh.

Với job CI, fail pipeline khi target không trống thường an toàn hơn việc tự xóa database không kiểm soát.

### 17.3. Khi verify.sql báo sai dữ liệu

Đừng sửa `verify.sql` cho “PASS giả”. Hãy điều tra:

- Backup được tạo trước hay sau seed/migration?
- Dữ liệu test có thay đổi trong lúc dump không?
- Restore có bỏ table/filter schema/data không?
- Có bỏ qua lỗi `pg_restore` do thiếu `--exit-on-error` không?
- Query baseline có phù hợp thời điểm snapshot không?
- Có nhầm project/DB/role không?

Sửa quy trình hoặc test **dựa trên yêu cầu đã phê duyệt**, không tự giảm tiêu chí acceptance sau khi nhìn kết quả thất bại.

## 18. Dọn sạch đích mà không đụng nguồn

### 18.1. Cleanup của project recovery

Khi đã ghi kết quả và giữ những evidence cần thiết:

```bash
docker compose -p dr-verify --env-file ./config/recovery.env \
  -f compose.yaml down
```

Lệnh này dừng/xóa các container/network thuộc `dr-verify`; named volume `dr-verify_db_data` thường vẫn được giữ.

Kiểm tra nguồn:

```bash
docker compose -p dr-source --env-file ./config/source.env \
  -f compose.yaml ps
```

Nguồn `dr-source` và backup artifact trong `./backups` không bị yêu cầu dừng/xóa chỉ vì đã `down` project recovery.

### 18.2. Dữ liệu recovery có thể nhạy cảm — phải có retention/xóa có kế hoạch

`down` giữ named volume nên **không phải phương án xóa sạch dữ liệu nhạy cảm**. Trong production-grade DR test, cần policy để loại bỏ bản sao tạm đúng hạn, có kiểm tra project/volume identity và phê duyệt nếu cần.

Tuy nhiên, **không đưa `down -v` thành lệnh mặc định trong bài học** vì người vận hành có thể đang trỏ nhầm Engine/project hoặc volume chứa dữ liệu còn cần giữ. Nếu phải xóa volume lab, dùng quy trình xác minh volume ID, backup/evidence và phạm vi riêng rồi mới tiến hành với người có quyền.

### 18.3. Không đánh đồng cleanup với rollback

Rollback ứng dụng không phải xóa database. Nếu phục hồi thất bại, việc `down -v` chỉ làm mất bản copy target có thể cần điều tra, không sửa được backup nguồn. Hãy tách ba hành động:

- **Dừng các tiến trình DR** khi có lỗi.
- **Giữ evidence** theo retention và quyền truy cập.
- **Xóa dữ liệu tạm** khi đã được phê duyệt, với đúng target volume.

Trong mọi trường hợp, không xóa volume của `dr-source` để “dọn môi trường khôi phục”.

## 19. Từ lab sang quy trình định kỳ và CI

### 19.1. Tại sao phải diễn tập nhiều lần?

Một restore thành công hôm nay không bảo đảm backup ngày mai còn đủ dữ liệu. Những thay đổi có thể phá quy trình:

- PostgreSQL major version/extension được nâng cấp.
- Dump format, compression, encryption hoặc kho lưu thay đổi.
- Schema/migration có table/role mới.
- Dữ liệu tăng mạnh khiến thời gian phục hồi vượt RTO.
- File secret/roles/permissions hoặc image bị thay đổi.
- Một phụ thuộc ngoài DB như object storage, queue hoặc credentials bị quên.
- CI job dọn sai volume hoặc không giữ đủ logs.

Tần suất diễn tập phụ thuộc độ quan trọng dữ liệu và chính sách tổ chức. Các bài kiểm thử thường kỳ phải có **đích cách ly mới và kiểm tra tự động fail-fast**, không chạy lên production.

### 19.2. Một pipeline DR verification tối thiểu

```mermaid
flowchart TD
    Trigger["Cron/CI được phê duyệt"]
    Fetch["Nhận backup + manifest<br/>từ kho được tin cậy"]
    Check["Check SHA256, version,<br/>policy data classification"]
    New["Tạo isolated Engine/project<br/>target rỗng"]
    Restore["pg_restore --exit-on-error"]
    Assert["SQL constraints + counts<br/>app smoke an toàn"]
    Log["Ghi RPO/RTO/evidence<br/>PASS/FAIL"]
    Clean["Cleanup theo retention<br/>không đụng nguồn"]
    Trigger --> Fetch --> Check --> New --> Restore --> Assert --> Log --> Clean
```

CI cần tách credentials backup-read và restore-write. Artifact có thể phải **giải mã trong môi trường đủ quyền** rồi dọn plaintext theo policy. Nếu dùng snapshot physical/PITR, pipeline khác về công cụ nhưng acceptance logic tương tự: dữ liệu đúng, service phục vụ được, khôi phục trong RTO, không side effects.

### 19.3. Tiêu chí chất lượng cho chính runbook

- Lệnh xác định rõ Docker context/Engine và project.
- Không có production password/token trong YAML, logs hoặc ví dụ.
- Không hardcode volume external hoặc bind PGDATA host.
- Có kiểm tra đích **rỗng và khác nguồn** trước restore.
- Có validation checksum và format trước import.
- Có SQL/app assertions trả exit code có ý nghĩa.
- Có cách thu thập log và thời gian.
- Có cleanup an toàn và chính sách retention.
- Có escalation và kế hoạch khi backup/restore FAIL.
- Có lịch diễn tập phù hợp SLA và nhân sự chịu trách nhiệm.

## 20. Checklist trước và sau mỗi lần restore drill

### Trước khi nhận backup

1. Xác minh nguồn backup, timestamp, checksum và data classification.
2. Xác định RPO/RTO cần đánh giá, không hứa con số chưa đo.
3. Biết archive là logical dump, snapshot hay WAL/PITR.
4. Kiểm tra tương thích phiên bản PostgreSQL và extensions.
5. Đảm bảo quyền xử lý dữ liệu nhạy cảm đã được phê duyệt.

### Trước khi restore

6. Xác nhận Docker context/Engine thử nghiệm; không trỏ production.
7. Xác nhận `-p` project DR **khác nguồn**.
8. Kiểm tra volume/network/secret không được đặt tên chung/external.
9. Không công bố PostgreSQL host port và tách outbound effects.
10. Đảm bảo target mới và rỗng; inspect mounts trước import.
11. Kiểm tra archive SHA-256 với manifest nguồn.
12. Chạy `pg_restore --list`, không coi đó là kiểm chứng toàn bộ.
13. Không dùng `--clean`, `dropdb`, `down -v` tùy tiện.
14. Giữ ID của source/target và ghi lệnh chính xác.

### Sau restore

15. Kiểm tra `pg_restore` exit code, không bỏ qua lỗi SQL.
16. Kiểm tra schema, constraints, row count, tổng và fingerprint.
17. Nếu phù hợp, thử insert/read trên target với rollback có kiểm soát.
18. Kiểm tra ứng dụng khởi động và không gửi side effects.
19. Xác minh DB nguồn không bị chạm vào.
20. Ghi timings, phiên bản, limitations và PASS/FAIL.
21. Lưu evidence an toàn, không in secret/PII.
22. Dọn riêng project DR và xử lý volume theo retention, không xóa nhầm nguồn.
23. Lặp bài diễn tập theo lịch và theo mỗi thay đổi major/schema quan trọng.

## 21. Bài tập tự kiểm tra

### Câu 1 — Có dump tức là đã phục hồi được?

Backup job trả exit 0 và file `labdb.dump` tồn tại. Như vậy đã đủ xác nhận recovery plan không?

**Đáp án:** Chưa. Cần kiểm tra checksum/provenance, restore vào đích cô lập, verify dữ liệu/schema/role và smoke test ứng dụng theo RPO/RTO.

### Câu 2 — Dùng cùng tên service ở hai project có nguy hiểm không?

`dr-source` và `dr-verify` đều có service `db`. Có tự động dùng chung container và named volume không?

**Đáp án:** Không nếu model không hardcode shared resources. Compose project name giúp tách container/network/volume theo project. Tuy nhiên phải kiểm tra `external`/`name`/bind mounts và Engine thực tế.

### Câu 3 — Vì sao internal network chưa phải air gap?

Network recovery đặt `internal: true`. Có thể coi đó là ranh giới production-security tuyệt đối không?

**Đáp án:** Không. Nó hạn chế external connectivity của network đó, nhưng Docker Engine administrator/host vẫn có quyền mạnh. Với dữ liệu nhạy cảm cần Engine/VM/VPC và access/egress controls riêng.

### Câu 4 — pg_restore --list đã đủ chưa?

`pg_restore --list` hiển thị các bảng đúng mong đợi. Có chứng minh mọi bản ghi đã khôi phục nguyên vẹn không?

**Đáp án:** Không. Nó chỉ đọc mục lục archive; phải thực sự restore và chạy assertions dữ liệu/schema, kiểm tra lỗi SQL.

### Câu 5 — Vì sao dùng docker cp thay cho pipe binary?

Một người dùng Windows PowerShell 5.1 chạy `pg_dump -Fc > backup.dump`, sau đó `pg_restore` báo invalid archive. Nguyên nhân có thể là gì?

**Đáp án:** PowerShell cũ có thể thay đổi bytes khi chuyển hướng output qua text pipeline. Dùng `pg_dump -f` trong container rồi `docker cp` để giữ binary nguyên vẹn.

### Câu 6 — Dump một DB có bao gồm roles toàn instance không?

`pg_dump -Fc -d labdb` có chắc chứa tất cả PostgreSQL roles/global settings không?

**Đáp án:** Không. `pg_dump` một DB không thay `pg_dumpall --globals-only` hoặc backup cluster. Cần inventory rõ phạm vi và cơ chế phục hồi global objects.

### Câu 7 — Có nên copy PGDATA đang chạy?

Bạn muốn `docker cp` thư mục `/var/lib/postgresql/data` từ DB đang ghi và coi đó là physical backup nhất quán. Có đúng không?

**Đáp án:** Không. Cần physical backup/snapshot/WAL được PostgreSQL/storage hỗ trợ, hoặc logical `pg_dump` theo mục tiêu.

### Câu 8 — Target đã có bảng, có nên --clean?

Recovery DB có bảng `orders`, còn `pg_restore` báo duplicate. Cách nhanh nhất là thêm `--clean` phải không?

**Đáp án:** Không. Trước hết xác minh có chọn đúng target/volume không. Dùng DR project/DB mới rỗng, không tự drop đối tượng chưa xác minh.

### Câu 9 — OOM khi restore lớn

Restore 200 GB bị OOM vì hard memory/disk constraints. Có nên tăng RAM cho production DB để phục vụ diễn tập trên cùng host?

**Đáp án:** Không theo phản xạ. Dời DR test sang Engine riêng, tính memory/disk/I/O, restore strategy, compression/parallelism và giới hạn cgroup phù hợp. Không để diễn tập ảnh hưởng nguồn.

### Câu 10 — Vì sao checksum không thay SQL assertions?

File SHA-256 ở target khớp manifest nguồn. Có chắc số tiền trong DB đúng như yêu cầu nghiệp vụ không?

**Đáp án:** Không. Hash chứng minh bytes chuyển/lưu phù hợp với nguồn manifest tin cậy, không chứng minh nội dung archive có đúng data/scope hay app có sử dụng được.

### Câu 11 — Source có 10.100 rows, backup có 10.000

Nguồn đang chạy tiếp nhận 100 đơn sau thời điểm snapshot. Restore ra 10.000 đơn. Có chắc restore lỗi không?

**Đáp án:** Không. So số liệu với **thời điểm backup/RPO** và baseline đúng lúc đó; không so máy móc với source hiện tại.

### Câu 12 — Sequence không rollback

Bạn chèn một bản ghi test trong `BEGIN ... ROLLBACK` tại recovery DB. Row không còn nhưng sequence đã tăng. Có bất thường không?

**Đáp án:** Không. PostgreSQL sequence allocations không rollback theo transaction. Test kiểu này chỉ chạy trên đích cô lập, không dùng làm bằng chứng nguồn không thay đổi.

### Câu 13 — Tại sao không khôi phục production dump vào dev laptop?

Một dump có email, token và dữ liệu khách hàng. Có nên copy thẳng vào laptop cá nhân chỉ để test restore?

**Đáp án:** Không nếu chưa có quyền và kiểm soát dữ liệu. Cần môi trường được phê duyệt, mã hóa, access control, masking/anonymization, egress isolation và retention.

### Câu 14 — Backup thành công nhưng app gửi webhook

Đã restore xong database vào project `dr-verify`, app test tự gửi email/webhook tới endpoint production. Có đạt tiêu chí isolation không?

**Đáp án:** Không. Phải vô hiệu hóa external side effects, dùng mock endpoints/network egress policy, tách credentials và xác minh trước khi start app.

### Câu 15 — Vì sao dùng --no-owner/--no-privileges?

Bạn restore dump nguồn có roles không tồn tại ở target. Hai flags này giúp gì?

**Đáp án:** `--no-owner` không áp ownership nguồn; `--no-privileges` không áp GRANT/REVOKE nguồn. Chúng giúp chuyển dữ liệu vào target role có quyền phù hợp, nhưng không tự làm archive an toàn hay tạo đầy đủ app roles.

### Câu 16 — Dọn `dr-verify` có dừng nguồn không?

Bạn chạy `docker compose -p dr-verify ... down`. Theo model lab, việc này có yêu cầu dừng `dr-source` không?

**Đáp án:** Không. Lệnh nhắm project recovery và không xóa source project; tuy nhiên vẫn cần xác nhận Engine/project đúng và không có shared external resources.

### Câu 17 — down có xóa dữ liệu khôi phục không?

Bạn gọi `docker compose ... down` và thấy các container DR biến mất. Named volume có chắc được xóa không?

**Đáp án:** Không. `down` thường giữ named volume; muốn xử lý dữ liệu nhạy cảm trong volume phải có retention và xóa đúng ID khi được phép. `down -v` có thể xóa volume và không dùng mặc định.

### Câu 18 — Mục tiêu RTO 30 phút

Một restore job mất 18 phút nhưng ứng dụng cần thêm 20 phút để chạy migrations và xác minh, chưa tính approval/traffic. Có chứng minh RTO 30 phút không?

**Đáp án:** Chưa. RTO phải tính đến lúc dịch vụ phục hồi mức đã định nghĩa, không chỉ thời gian `pg_restore`. Tổng các bước đã ít nhất 38 phút.

---

## Tài liệu tham khảo

- [Docker Docs — Project name và cô lập tài nguyên Compose](https://docs.docker.com/compose/how-tos/project-name/)
- [Docker Docs — Compose networks: internal, external và name](https://docs.docker.com/reference/compose-file/networks/)
- [Docker Docs — Networking in Compose](https://docs.docker.com/compose/how-tos/networking/)
- [Docker Docs — Compose secrets](https://docs.docker.com/compose/how-tos/use-secrets/)
- [Docker Docs — Volumes: dữ liệu bền vững và vòng đời](https://docs.docker.com/engine/storage/volumes/)
- [Docker Docs — docker compose up và --wait](https://docs.docker.com/reference/cli/docker/compose/up/)
- [Docker Docs — docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/)
- [Docker Docs — docker cp bảo toàn file qua Docker API](https://docs.docker.com/reference/cli/docker/container/cp/)
- [Docker Docs — docker compose exec](https://docs.docker.com/reference/cli/docker/compose/exec/)
- [PostgreSQL Docs — pg_dump, custom archive và tính nhất quán](https://www.postgresql.org/docs/17/app-pgdump.html)
- [PostgreSQL Docs — pg_restore: --list, --single-transaction, --no-owner, --no-acl](https://www.postgresql.org/docs/17/app-pgrestore.html)
- [PostgreSQL Docs — psql và ON_ERROR_STOP](https://www.postgresql.org/docs/17/app-psql.html)
- [PostgreSQL Docs — pg_dumpall cho global objects](https://www.postgresql.org/docs/17/app-pg-dumpall.html)
- [PostgreSQL Docs — Continuous archiving và point-in-time recovery (PITR)](https://www.postgresql.org/docs/17/continuous-archiving.html)
- [PostgreSQL Docs — SQL functions, constraints và transactions](https://www.postgresql.org/docs/17/sql.html)

**Ghi nhớ:** muốn chứng minh bản backup Docker Compose thật sự hữu ích, hãy **khôi phục thử vào một môi trường được cô lập**, có project/Engine/volume/network/credential khác nguồn. Với PostgreSQL, dùng `pg_dump -Fc` tạo archive, `docker cp` để bảo toàn binary trên các shell khác nhau, kiểm tra SHA-256 và mục lục, rồi `pg_restore --no-owner --no-privileges --exit-on-error --single-transaction` vào DB đích **mới, rỗng**. Đừng coi exit code 0 là đủ: kiểm chứng schema, ràng buộc, dữ liệu, khả năng phục vụ của app và việc nguồn không đổi; ghi RPO/RTO/biên bản thực đo. Với dữ liệu production, phải có phê duyệt, bảo vệ dữ liệu nhạy cảm và ngăn side effects, vì **Compose project và network internal không phải air gap bảo mật tuyệt đối**. Không dùng `--clean` hay `down -v` để chữa sai target.
