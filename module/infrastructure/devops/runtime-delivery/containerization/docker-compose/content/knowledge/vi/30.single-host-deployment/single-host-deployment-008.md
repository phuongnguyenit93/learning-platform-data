# Tổ chức backup, giám sát, luân chuyển log và kiểm tra dung lượng

## 1. Một host vẫn là một hệ thống cần được vận hành

Docker Compose có thể dựng API, database, network, volume, biến môi trường và healthcheck trên **một máy chủ** bằng một bộ file YAML. Nhưng lệnh `docker compose up -d` thành công chỉ chứng minh các thao tác tạo/khởi động ban đầu đã được thực hiện; nó không chứng minh stack sẽ giữ được dữ liệu sau sự cố, đủ dung lượng sau một tháng hoặc có người nhận cảnh báo khi database ngừng phục vụ.

Hãy xem một tình huống vận hành thường gặp:

1. API và PostgreSQL chạy trên một host với Compose; PostgreSQL dùng named volume `db_data`.
2. Log stdout/stderr của các container tăng đều. Ứng dụng còn ghi file log riêng vào một bind mount.
3. Một job backup tạo các file dump lớn **ngay trên cùng ổ đĩa** với database, nhưng không có chính sách giữ/xóa.
4. Disk bắt đầu đầy. PostgreSQL khó ghi WAL, API lỗi kết nối, healthcheck chuyển `unhealthy`.
5. Người trực vận hành chạy `docker compose restart` hoặc `down --volumes` theo thói quen, có thể làm tình trạng tệ hơn.
6. Khi cần phục hồi, nhóm mới phát hiện file dump bị thiếu, không thể đọc hoặc chưa từng được thử restore.

Vấn đề ở đây không chỉ là Compose syntax. Đây là **bài toán quản lý vòng đời dữ liệu và trạng thái của một triển khai trên một host**.

Bài **“Tổ chức backup, giám sát, luân chuyển log và kiểm tra dung lượng”** thuộc chương **Triển khai trên một host** của module **DEVOPS_DOCKER_COMPOSE**. Module tập trung sử dụng Docker Compose để khai báo và vận hành ứng dụng nhiều container với service, network, volume, biến môi trường, healthcheck; dựng stack phát triển/kiểm thử tích hợp có thể tái tạo và xử lý phụ thuộc, secrets, dữ liệu bền vững và sự cố khi chạy. Trong phạm vi này, bạn sẽ thiết kế bốn năng lực vận hành gắn với nhau:

| Năng lực | Câu hỏi cần trả lời | Bằng chứng tối thiểu |
| --- | --- | --- |
| **Backup và restore** | Mất host/volume thì dữ liệu nào khôi phục được, tới mốc nào? | Bản sao độc lập, lịch chạy, checksum/kiểm chứng, restore drill |
| **Giám sát và cảnh báo** | Khi container chạy nhưng ứng dụng lỗi, ai phát hiện và làm gì? | Health, logs, metrics, alerts, runbook và người chịu trách nhiệm |
| **Luân chuyển log** | Log tăng có làm đầy disk? Có còn chứng cứ phục vụ điều tra không? | Logging driver, giới hạn dung lượng/retention, nơi lưu log dài hạn |
| **Kiểm tra dung lượng** | Ổ đĩa, inode, volume, build cache, dump còn bao nhiêu chỗ? | `df`/`du`/`docker system df`, dự báo tăng trưởng, ngưỡng hành động |

**Kết quả học tập:**

1. Phân loại dữ liệu nằm ở image, container writable layer, named volume, bind mount, Docker logs và nơi lưu backup.
2. Chọn đúng chiến lược backup PostgreSQL, phân biệt logical dump, physical backup/snapshot và WAL/PITR.
3. Thực hiện một bản `pg_dump -Fc` và **restore thật vào project Compose khác**, xác minh bằng SQL.
4. Giải thích RPO, RTO, nhất quán dữ liệu, retention, encryption, off-host copy và kiểm tra restore định kỳ.
5. Quan sát `docker compose ps -a`, `logs`, `stats`, health state và events; hiểu giới hạn của restart policy.
6. Khai báo `logging.driver: local` với `max-size`/`max-file` để giới hạn log stdout/stderr của từng container.
7. Điều tra disk bytes/inodes, Docker Root Dir, volumes, log files, images/build cache và backup artifacts mà không xóa dữ liệu bừa bãi.
8. Thiết kế lịch backup, cảnh báo, cảnh báo backup thất bại và runbook khi host gần đầy hoặc service unhealthy.
9. Xây một checklist vận hành Compose trên **một host**, phân biệt yêu cầu production với thực hành disposable lab.

> **Lưu ý an toàn:** Lab sẽ tạo hai Compose projects thử nghiệm, một project nguồn và một project phục hồi. Không chạy trên database production, không dùng mật khẩu thật, không dùng `down --volumes` hoặc `docker volume prune` để “giải phóng chỗ” khi chưa xác minh nguồn dữ liệu và quyền sở hữu.

## 2. Bốn trụ cột vận hành phải hỗ trợ nhau

```mermaid
flowchart TD
    A["Stack Docker Compose trên một host"] --> B["Dữ liệu bền vững"]
    A --> C["Container + health + logs"]
    A --> D["Image + writable layers + volumes"]
    B --> E["Backup nhất quán"]
    E --> F["Bản sao off-host có kiểm soát"]
    F --> G["Restore drill + RPO/RTO"]
    C --> H["Metrics + alerts"]
    C --> I["Log rotation + retention"]
    D --> J["Disk/inode capacity"]
    I --> J
    E --> J
    H --> K["Runbook và phản ứng sự cố"]
    J --> K
    G --> K
```

Không nên triển khai từng trụ cột tách biệt:

- Backup tạo dữ liệu mới trên disk; nếu không tính dung lượng **cả file tạm và bản cuối**, backup có thể làm database cạn chỗ.
- Log rotation giảm tăng trưởng một loại file, nhưng **không** dọn named volume, PostgreSQL WAL hay backup files.
- Một container `healthy` không chứng minh bản backup còn dùng được.
- Một file dump “có tồn tại” không chứng minh restore đạt hoặc đáp ứng RTO.
- Restart policy có thể giúp process khởi động lại sau khi thoát, nhưng **không thay hệ thống alert** và không tự khắc phục disk full.
- Nếu backup chỉ nằm trên host bị hỏng, nó có thể mất **cùng lúc** với dữ liệu gốc.

### 2.1. “Một host” có những điểm lỗi chung

| Rủi ro một host | Ảnh hưởng tiềm tàng | Biện pháp phù hợp |
| --- | --- | --- |
| Hỏng ổ đĩa/VM | Mất database, image cache, local backup và logs | Off-host backup, restore drill, kế hoạch dựng lại host |
| Disk/inode đầy | DB không ghi được, container/log/build lỗi | Capacity monitoring, retention, headroom, xử lý theo runbook |
| Mất điện/reboot | Tất cả service cùng gián đoạn | Restart policy phù hợp, kiểm tra thứ tự/health, recovery test |
| Database corruption | Volume vẫn tồn tại nhưng dữ liệu không hợp lệ | Backup có kiểm tra, PITR khi cần, test restore |
| Lỗi cấu hình/secret | Service chạy sai môi trường hoặc DB không xác thực | Preflight `config`, secret lifecycle, smoke tests |
| Dữ liệu bị xóa nhầm | Mất bảng/rows/volume | Least privilege, backup ngoài host, xác minh trước cleanup |
| Log bùng nổ | Host thiếu dung lượng và mất tín hiệu vận hành | Rotation + aggregation + alert về log rate/disk |
| Host bị xâm nhập | Data và local backup có thể bị xóa/sửa cùng lúc | Bản sao off-host có quyền và retention độc lập, encryption |

Compose không phải hệ thống high-availability nhiều node. Một host vẫn là **single point of failure**; backup/monitoring giúp phục hồi và phản ứng nhưng không bảo đảm zero downtime.

## 3. Trước khi backup: biết dữ liệu đang ở đâu

### 3.1. Bảng phân loại state

| Vị trí | Ví dụ | Tồn tại qua `up --force-recreate`? | Có cần backup? |
| --- | --- | --- | --- |
| Image layer | Code, binary, default config | Image vẫn có thể pull lại nếu registry/artifact còn | Giữ Git, Dockerfile, image digest/artifact |
| Container writable layer | File bị ghi vào `/app`, `/tmp` nếu không mount | **Không** đáng tin qua recreate; thường mất | Không dùng làm nơi chứa state cần backup |
| Named volume | `db_data:/var/lib/postgresql/data` | Thường còn nếu không xóa volume | **Có** nếu chứa database/state quan trọng |
| Bind mount | `./uploads:/srv/uploads` | File host còn theo vòng đời host | Có nếu chứa dữ liệu người dùng |
| Tmpfs | `type: tmpfs` tại `/run/app` | Không; dữ liệu tạm | Không nếu được thiết kế là scratch |
| Docker stdout/stderr logs | Do logging driver lưu/đẩy | Phụ thuộc driver, container lifecycle và retention | Đưa sang log store nếu cần lịch sử lâu dài |
| Backup file trên host | `/srv/backups/appdb-....dump` | Có thể còn nhưng cùng failure domain với host | Cần chuyển bản sao off-host |
| Secrets/config | File secret, nguồn env, config tại host/secret manager | Phụ thuộc nguồn và cấp phát | Cần quy trình tái cấp và version; không tự công khai secrets |

**Không** coi named volume là backup. Volume là **bản dữ liệu đang vận hành**, có thể bị lỗi, bị xóa theo `down --volumes`, hỏng file hoặc chứa thay đổi sai. Backup phải là bản sao độc lập và có khả năng restore.

### 3.2. Một số lệnh chỉ đọc để tìm dữ liệu trên Docker host

```bash
# Chỉ xem danh sách volume thuộc đúng project
docker volume ls --filter label=com.docker.compose.project=ops-demo-lab

# Xem một container đang mount source nào
cid="$(docker compose -p ops-demo-lab ps -q db)"
docker inspect --format '{{json .Mounts}}' "$cid"

# Xem cấu hình Compose cuối cùng, không tạo container
docker compose -p ops-demo-lab -f compose.yaml config
```

`ops-demo-lab` là tên project sẽ dùng **trong lab**, không phải tên production. Với hệ thống thật, thay bằng project chính xác và tránh in `config` nguyên vẹn nếu có environment/secrets nhạy cảm.

Hãy đọc `.Mounts` gồm `Type`, `Source`, `Destination` và `RW`. Một volume có thể mang tên khác khi thay `-p`. Không suy từ tên target trong container rằng đó là đúng volume production.

### 3.3. Những thứ bắt buộc cần thể hiện trong runbook

Với mỗi ứng dụng Compose trên host:

- Repository/commit/Compose files và thứ tự `-f`, `--env-file`, profiles, `-p`, Docker context.
- Docker images/digests, schema migration version.
- Named volumes, bind mounts, host paths, filesystem/disk chứa chúng.
- Nơi lưu secrets và **cách cấp lại** khi dựng một host mới (không chép password vào tài liệu công khai).
- Thành phần nào có trạng thái: DB, object uploads, queue, message broker, certificates, custom app files.
- Backup jobs, lịch chạy, nơi giữ bản backup, retention, người nhận cảnh báo và restore procedure.

Nếu chỉ backup PostgreSQL nhưng bỏ quên file upload, media hoặc encryption key cần để đọc dữ liệu, quá trình restore có thể **không tạo lại được hệ thống có ý nghĩa**.

## 4. Chọn chiến lược backup theo RPO và RTO

### 4.1. Hai mục tiêu bắt buộc định nghĩa

**RPO (Recovery Point Objective)** là khoảng mất dữ liệu tối đa có thể chấp nhận khi phục hồi: ví dụ RPO 1 giờ nghĩa là tổ chức không muốn khôi phục về điểm cũ hơn quá 1 giờ trong phạm vi kịch bản đã định.

**RTO (Recovery Time Objective)** là thời gian mục tiêu để đưa dịch vụ trở lại mức chấp nhận được sau sự cố.

Ví dụ chỉ để học:

| Workload | RPO mục tiêu minh họa | RTO mục tiêu minh họa | Cách tiếp cận cần cân nhắc |
| --- | --- | --- | --- |
| Dev database giả | 24 giờ | 4 giờ | Daily logical dump + restore test định kỳ |
| Internal app ít cập nhật | 4 giờ | 2 giờ | Dump nhiều lần/ngày, off-host, luyện restore |
| Đơn hàng cần ít mất giao dịch | 5 phút hoặc thấp hơn | 30 phút | Physical backup + WAL archiving/PITR, HA/DR riêng |
| File upload quan trọng | Theo chính sách sản phẩm | Theo khối lượng dữ liệu | Object storage backup/versioning, consistency với DB |

Các số trên **không** phải chuẩn chung. Nếu workload thực tế không chấp nhận mất dữ liệu/downtime như vậy, một host Compose có thể chưa đáp ứng yêu cầu và phải đánh giá thêm HA/replication/offsite recovery.

### 4.2. Các kiểu backup PostgreSQL không tương đương

| Cách | Bảo vệ gì? | Tính nhất quán và khôi phục | Lưu ý |
| --- | --- | --- | --- |
| `pg_dump` logic một database | Schema và dữ liệu DB được chọn | Snapshot logic nhất quán của DB tại thời điểm dump; restore SQL/`pg_restore` | Không tự bao gồm globals/roles/tất cả DB; cần extension/role/config |
| `pg_dumpall` | Toàn cluster ở dạng logic, gồm globals khi dùng đúng option | Có thể phục hồi nhiều DB và roles; yêu cầu quy trình thích hợp | Không có cùng semantics như physical continuous backup/PITR |
| Physical base backup (`pg_basebackup`/công cụ tương thích) | Cluster files theo quy trình PostgreSQL hỗ trợ | Dùng với WAL và restore procedure đã kiểm chứng | Phải cấu hình WAL/recovery, storage và version tương thích |
| Filesystem snapshot an toàn | Files tại volume/filesystem | Chỉ nhất quán khi dùng cơ chế DB-aware/quiesce/WAL thích hợp | Copy sống `PGDATA` bằng `cp -r` thường **không** là backup đáng tin |
| WAL archiving/PITR | Các thay đổi sau base backup | Có thể phục hồi đến một thời điểm khi cấu hình/chuỗi WAL đủ | Nhiều thành phần, giám sát archive lag, diễn tập restore |

**Lab chọn `pg_dump -Fc`** vì dễ quan sát và có thể restore sang một PostgreSQL cluster **khác project và khác named volume**. Nó phù hợp diễn tập logic, không thay thế kế hoạch PITR của hệ thống cần RPO rất thấp.

### 4.3. Vì sao không copy thư mục database đang chạy?

PostgreSQL quản lý shared buffers, transaction log/WAL, checkpoints và nhiều file thay đổi đồng thời. Một lệnh tùy tiện:

```bash
cp -r /var/lib/docker/volumes/... /somewhere
```

trong khi DB đang ghi có thể tạo bản sao không nhất quán hoặc bị thiếu WAL cần thiết. Ngoài ra đường Docker Root Dir và quyền host có thể khác giữa Linux, rootless Docker, Docker Desktop và remote daemon.

**Không dùng thao tác copy file thô làm phương án backup production** nếu chưa có quy trình physical backup/snapshot đúng tài liệu PostgreSQL và đã thử recovery.

### 4.4. Backup phải nằm ngoài cùng failure domain

Nếu source volume và `/srv/backups` cùng nằm trên một ổ đĩa/VM, bản backup **không chống được** kịch bản mất cả host. Thiết kế production cần:

- Tạo snapshot/dump nhất quán ở nơi có quyền và dung lượng phù hợp.
- Chuyển bản sao sang storage ngoài host hoặc vùng lỗi độc lập.
- Mã hóa khi truyền/lưu và quản lý keys/permissions.
- Retention/versioning và khi phù hợp, immutable/offline copies chống xóa nhầm/ransomware.
- Kiểm tra file không rỗng/checksum **và** diễn tập restore.
- Theo dõi backup **age**, success/failure, kích thước bất thường và lag so với RPO.

Quy tắc “3-2-1” (nhiều bản sao, nhiều loại phương tiện, ít nhất một bản off-site) là một định hướng tham khảo; chính sách thực tế phải bám RPO/RTO, phân loại dữ liệu, yêu cầu bảo mật và chi phí. Chỉ có checksum không đồng nghĩa dữ liệu sẽ restore được.

## 5. Backup không kết thúc khi lệnh trả exit 0

### 5.1. Sự khác biệt giữa “dump tạo được” và “khôi phục được”

Một job backup có thể trả exit 0 nhưng:

- Chỉ dump nhầm database rỗng vì `-p` hoặc DB name sai.
- Bỏ sót roles, privileges, extensions hoặc cấu hình cần để app truy cập.
- File dump bị cắt/hỏng khi sao chép hoặc ổ đĩa đầy sau khi tạo.
- Có file nhưng retention/off-host transfer chưa hoàn thành.
- Bản backup quá cũ so với RPO.
- Restore cần image/PostgreSQL client version không tương thích hoặc dung lượng gấp nhiều lần file dump.
- Khôi phục schema thành công nhưng thiếu các dữ liệu liên quan ở object storage.

Vì vậy quy trình phải gồm **restore drill vào môi trường riêng**, kiểm tra schema, row counts, tính toàn vẹn và ứng dụng smoke test.

### 5.2. Checklist tối thiểu cho một bản backup

| Kiểm tra | Vì sao cần? |
| --- | --- |
| Database/project/source đúng | Tránh dump nhầm DB hoặc volume |
| Lệnh exit 0 | Biết công cụ không phát hiện lỗi ở bước tạo |
| File có size hợp lý | Phát hiện file rỗng/bất thường, nhưng không chứng minh tính hợp lệ |
| Archive đọc được (`pg_restore -l`) | Kiểm tra format/header và listing, chưa đủ chứng minh đầy đủ |
| Checksum | Phát hiện thay đổi/corruption trên một bản sao được so đúng checksum nguồn |
| Off-host copy thành công | Chống host/disk failure domain |
| Retention đúng | Có các mốc phục hồi phù hợp RPO và quy định |
| Restore drill thành công | Chứng minh có thể đọc archive/tạo schema/data |
| SQL/application checks | Chứng minh dữ liệu có ý nghĩa sau restore |
| Thời gian phục hồi đo được | Kiểm tra tính khả thi của RTO |

**Điểm giới hạn:** `pg_dump` cung cấp snapshot logic cho **một database** trong lúc backup; nó không tự tạo snapshot atomic cùng lúc với file uploads hoặc dữ liệu ngoài PostgreSQL. Nếu hệ thống lưu DB metadata và file binary riêng, phải thiết kế consistency boundary của toàn ứng dụng.

### 5.3. Security và least privilege

- Backup chứa dữ liệu thực, có thể gồm personal data, API keys lưu trong DB hoặc hash nhạy cảm.
- File backup cần quyền đọc hạn chế, encryption/retention, audit và kênh chuyển off-host an toàn.
- Người chạy backup cần quyền tối thiểu phù hợp với dữ liệu cần đọc; không mặc định dùng superuser ở production chỉ vì lab dùng.
- Người/automation có quyền Docker daemon thường có quyền rất rộng; không chia sẻ socket/credential tùy tiện.
- Restore nên chạy trong môi trường cách ly, tránh gửi email/webhook hoặc gây side effect thật từ dữ liệu phục hồi.

**Lab dùng user database có quyền rộng vì official PostgreSQL init đơn giản; production cần thiết kế backup role/restore role riêng và kiểm soát quyền theo nhu cầu.**

## 6. Giám sát Compose theo tầng, không chỉ đếm container đang chạy

### 6.1. Container state, health state và business state

| Tầng | Tín hiệu thường dùng | Điều được chứng minh | Điều chưa được chứng minh |
| --- | --- | --- | --- |
| Docker Engine | Daemon/API reachable | Có thể quản lý container | Ứng dụng đang phục vụ |
| Container state | `running`/`exited`/`restarting` | Trạng thái process/container | Database hoặc API đã ready |
| Healthcheck | `starting`/`healthy`/`unhealthy` | Điều kiện probe đạt/thất bại | Tất cả luồng nghiệp vụ đúng |
| Resource metrics | CPU, memory, I/O, disk, inode | Mức dùng tài nguyên, xu hướng | Dữ liệu đã backup được |
| Application metrics | Error rate, latency, queue, connection pool | Chất lượng dịch vụ | Dữ liệu phục hồi đúng RPO |
| Backup metrics | Last success, file age, restore validation | Tiến độ backup/recovery test | Host sẽ không bị hỏng |

**Một container `running` nhưng `unhealthy` là tình huống hợp lệ.** `healthcheck` không phải một restart manager; Docker Compose/Docker Engine **không tự restart container chỉ vì trạng thái chuyển `unhealthy`** theo cách một số orchestrator chuyên dụng có thể làm.

### 6.2. Nhóm lệnh quan sát tại host

```bash
# Trạng thái, gồm container đã dừng
docker compose -p ops-demo-lab ps -a

# Log ngắn, có timestamp
docker compose -p ops-demo-lab logs --timestamps --tail=100 db web

# Theo dõi log trực tiếp khi đang điều tra
docker compose -p ops-demo-lab logs --follow --tail=50 db web

# Tài nguyên sử dụng tức thời, nếu phiên bản Compose hỗ trợ
docker compose -p ops-demo-lab stats --no-stream

# Một số Docker/Compose version hỗ trợ phát sự kiện theo project
docker compose -p ops-demo-lab events
```

`logs --follow` và `events` là stream có thể chạy liên tục; kết thúc bằng Ctrl+C sau khi đủ dữ liệu. Chúng **không** thay một hệ thống lịch sử/alert nếu terminal giám sát bị đóng.

### 6.3. Healthcheck metadata

Bash/zsh:

```bash
cid="$(docker compose -p ops-demo-lab ps -q db)"

docker inspect --format '{{.State.Status}}' "$cid"
docker inspect --format \
  '{{if .State.Health}}{{.State.Health.Status}}{{else}}no-healthcheck{{end}}' "$cid"
docker inspect --format \
  '{{if .State.Health}}{{.State.Health.FailingStreak}}{{end}}' "$cid"
docker inspect --format \
  '{{if .State.Health}}{{json .State.Health.Log}}{{end}}' "$cid"
docker inspect --format '{{.RestartCount}}' "$cid"
```

Trong `.State.Health.Log`, các lần probe gần đây thường có `Start`, `End`, `ExitCode` và `Output`. Lịch sử này **ngắn và gắn với container ID**; khi recreate, lịch sử cũ không còn trong container mới. Muốn điều tra nhiều tuần, thu health events/log/metrics vào hệ thống lưu trữ ngoài container.

### 6.4. Cảnh báo nên dựa vào cả thời gian và tác động

Các ví dụ:

- `db` unhealthy **liên tục** hơn một khoảng thời gian xác định, kèm tỷ lệ kết nối lỗi.
- `web` restart count tăng liên tiếp hoặc container thoát ngoài maintenance window.
- Disk free xuống thấp và tốc độ tăng trưởng cho thấy sắp đầy trước lịch xử lý.
- Không có backup thành công trong khoảng lâu hơn RPO cho phép.
- File dump mới nhỏ bất thường, checksum/restore check thất bại.
- API error rate/latency vượt SLO dù container vẫn healthy.

Một alert tốt có **mức độ**, **người nhận**, **runbook**, **điều kiện kết thúc** và cơ chế chống spam. Các threshold cụ thể không nên copy từ ví dụ sang production mà chưa đo workload.

### 6.5. Restart policy không phải monitoring

`restart: unless-stopped` thường hữu ích để container được khởi động lại sau process exit hoặc một số tình huống daemon/host restart theo chính sách. Nhưng:

- Nó không thay thế healthcheck, không tự khôi phục dữ liệu hỏng.
- Nó không tự sửa lỗi disk full, credential sai hoặc schema không tương thích.
- Nó không bảo đảm thứ tự startup tương đương lần `docker compose up` có phụ thuộc healthy sau host reboot; app vẫn cần reconnect/retry phù hợp.
- Một crash loop có thể tăng log, khiến disk càng đầy nếu không có rotation.

Giám sát phải phát hiện **sự cố thật** và có kịch bản xử lý, không chỉ bật restart rồi quên.

## 7. Luân chuyển log: đừng để stdout của một container chiếm toàn host

### 7.1. Docker logs, file logs và database WAL là ba loại khác nhau

| Loại | Nằm đâu? | `logging.max-size` có quản lý không? |
| --- | --- | --- |
| stdout/stderr container | Docker logging driver giữ/đẩy log | **Có**, với driver hỗ trợ và options tương ứng |
| File `/var/log/app.log` trong container/volume | Writable layer hoặc mount của app | **Không**; app/file rotation riêng |
| PostgreSQL WAL | Trong PGDATA/volume hoặc vị trí cấu hình | **Không**; do DB/WAL archive/retention quản lý |
| Dump files `/srv/backups/*.dump` | Host, backup volume hoặc remote storage | **Không**; retention/backup policy riêng |
| Host journal/system logs | journald/syslog hoặc log agent | Theo cấu hình host, không phải Compose service logging options |

Một cấu hình `logging` tốt không phải giấy phép bỏ kiểm tra disk. Nó chỉ giới hạn **một dòng dữ liệu vào filesystem**.

### 7.2. Khai báo logging driver trong Compose

Một cấu hình phổ biến với Docker Engine hỗ trợ `local` driver:

```yaml
services:
  web:
    image: example/web:1.0
    logging:
      driver: "local"
      options:
        max-size: "10m"
        max-file: "3"
```

Ý nghĩa:

- `driver: "local"` dùng Docker local logging driver được thiết kế có khả năng rotation.
- `max-size: "10m"` đặt ngưỡng kích thước log file cho mỗi container theo driver.
- `max-file: "3"` đặt số log files tối đa được giữ theo chính sách rotation của driver.
- Giá trị options phải dùng dạng chuỗi khi khai báo YAML để tránh lỗi kiểu.

Đây là **giới hạn xấp xỉ cho log của từng container**, không phải quota 30 MiB cho toàn Compose project. Khi có hàng chục container và nhiều loại logs/file khác, tổng dung lượng vẫn có thể lớn hơn rất nhiều. Driver có thể nén/ghi metadata, nên không lấy phép nhân đơn giản làm số byte chính xác trên disk.

### 7.3. Driver `json-file` và những khác biệt vận hành

Một cấu hình khác thường gặp:

```yaml
logging:
  driver: "json-file"
  options:
    max-size: "10m"
    max-file: "3"
```

`json-file` hỗ trợ rotation khi cấu hình các options thích hợp; `local` thường được khuyến nghị cho tình huống giữ logs cục bộ với quản lý dung lượng thuận tiện. Nếu tổ chức dùng `journald`, `syslog`, `fluentd` hoặc logging agent tập trung, cơ chế retention/rotation phải theo **driver và hệ thống đích tương ứng**.

Đừng lấy `max-size`/`max-file` trong ví dụ rồi áp cho mọi driver mà không kiểm tra tài liệu/khả năng hỗ trợ. Và đừng giả định mọi driver đều cho phép `docker compose logs` đọc lại đầy đủ lịch sử theo cách giống nhau.

### 7.4. Đổi logging options chỉ có hiệu lực với container được tạo lại

Khi bạn sửa `logging` trong Compose YAML:

```bash
docker compose -p ops-demo-lab -f compose.yaml config
```

là bước kiểm tra model. Container đang chạy **có thể vẫn dùng logging driver/options cũ** cho đến khi được recreate theo quy trình Compose.

Kiểm tra runtime:

```bash
cid="$(docker compose -p ops-demo-lab ps -q web)"
docker inspect --format '{{json .HostConfig.LogConfig}}' "$cid"
```

`docker compose restart web` không được xem là cách áp một log driver/option mới cho container cũ. Phải dùng `up` theo đúng file/env/project để recreate khi cần và giám sát tác động/ngắt kết nối.

### 7.5. Luân chuyển là giữ chỗ, không phải lưu trữ logs dài hạn

Rotation xóa/ghi đè logs cũ khi đạt giới hạn. Với incident investigation hoặc audit, cần lưu event có cấu trúc vào log store/collector tập trung với retention, quyền truy cập và alert phù hợp.

Một chiến lược thực tế:

1. App ghi **stdout/stderr**; không viết file log lớn vô hạn trong container.
2. Docker local driver giữ một lượng log ngắn để chẩn đoán tại host.
3. Log collector chuyển dữ liệu cần thiết tới storage ngoài host, có buffer/retry và chính sách nhạy cảm.
4. Dùng metrics/alerts nếu log volume tăng bất thường hoặc collector ngừng gửi dữ liệu.
5. Không ghi secrets, SQL chứa PII hoặc dumps vào stdout.

Nếu container bị xóa sau `docker compose down`, log files của container cũ có thể không còn trên Engine. Với yêu cầu điều tra, **thu logs trước cleanup** hoặc có hệ thống lưu logs tập trung.

### 7.6. Không sửa trực tiếp file log do Docker driver quản lý

Tránh kiểu “chữa cháy”:

```text
sudo rm /var/lib/docker/containers/<id>/*-json.log
sudo truncate -s 0 /var/lib/docker/containers/<id>/*-json.log
```

Đây là **anti-pattern, không chạy**. Docker Root Dir có thể khác; xóa/truncate file đang do daemon quản lý có thể gây mất chứng cứ và hành vi không mong đợi. Hãy dùng driver rotation, log collector, phương án giảm log rate và quy trình bảo trì được phép.

## 8. Dung lượng: disk bytes, inodes và tài nguyên Docker

### 8.1. Kiểm tra host filesystem trước

Trên Linux host thực sự chạy Docker Engine:

```bash
df -h
df -i
```

- `df -h`: dung lượng bytes đã dùng/còn lại theo filesystem.
- `df -i`: tình trạng inode; rất nhiều file nhỏ có thể khiến không tạo được file mới **dù còn bytes**.
- Các đường mount khác nhau có thể nằm trên các filesystem khác nhau; không chỉ nhìn `/` rồi suy rằng volume ở `/var/lib/docker` còn chỗ.

Với Docker Desktop hoặc remote Docker Engine, chạy `df` trên laptop **không nhất thiết phản ánh** filesystem/VM đang lưu Docker volumes. Cần kiểm tra trên đúng host/VM hoặc thông qua công cụ quản trị của Docker Engine.

### 8.2. Docker sử dụng bao nhiêu dung lượng?

```bash
docker system df
docker system df -v
docker info --format '{{.DockerRootDir}}'
```

`docker system df` phân nhóm image, containers, local volumes và build cache theo cách Engine tính toán. Dòng “reclaimable” chỉ là gợi ý kỹ thuật về resource Docker có thể dọn; nó **không phải phê duyệt xóa dữ liệu**.

`DockerRootDir` chỉ vị trí dữ liệu Engine nhìn thấy. Không truy cập/chỉnh sửa thô các file nội bộ dưới đó để “dọn nhanh”, đặc biệt với production DB volume.

### 8.3. Kiểm tra riêng source volume và backup directory

```bash
# Chỉ chọn volume của project cụ thể
docker volume ls --filter label=com.docker.compose.project=ops-demo-lab

# Sau khi biết tên volume thực, xem metadata của nó
docker volume inspect ops-demo-lab_db_data

# Nếu backup files nằm dưới thư mục lab trên Linux host
du -sh ./backups
```

`ops-demo-lab_db_data` là tên dự kiến theo project name trong lab; không dùng như một tên volume luôn đúng trên mọi stack. Hãy đọc danh sách trả về từ Engine trước khi gọi `inspect`.

Với nhiều storage drivers, `docker volume inspect` cung cấp thông tin về mountpoint/driver, **không tự in ra chính xác tổng bytes dữ liệu ứng dụng**. Khi cần đo chi tiết, dùng công cụ filesystem/volume có quyền, tránh đọc hoặc ghi trực tiếp vào PGDATA mà không có quy trình.

### 8.4. Bảng nguồn tăng trưởng dung lượng

| Nguồn tăng trưởng | Ví dụ | Biện pháp kiểm soát |
| --- | --- | --- |
| PostgreSQL tables/indexes | Data/indices tăng theo transactions | Capacity planning, partition/retention đúng nghiệp vụ |
| PostgreSQL WAL/archive | WAL tăng do write workload, replication slot, archive fail | DB metrics, WAL/archive lag, policy đúng; **không xóa WAL thủ công** |
| Docker stdout logs | Request log, trace, crash loop | Logging driver rotation, sampling, collector |
| App file logs | Log ra bind mount/named volume | App logrotate/retention riêng hoặc chuyển stdout |
| Backup dumps | Daily/hourly backup nhiều mốc | Off-host transfer, retention, đo size, tránh duplicate |
| Images/layers | Nhiều release tags, pull/build | Inventory, chỉ prune có phê duyệt và hiểu reference |
| Build cache | CI builds trên chính host | Cache policy, scheduled maintenance sau khi đo |
| Container writable layers | Temp/downloads được ghi nhầm trong container | Dùng tmpfs/volume phù hợp, kiểm tra runtime |
| Inodes | Rất nhiều file cache/log nhỏ | Kiểm tra `df -i`, xử lý nguồn tạo file |

### 8.5. Đặt ngưỡng cảnh báo gắn với tốc độ tăng trưởng

Một ví dụ minh họa, **không phải giá trị chuẩn áp dụng cho mọi host**:

| Mức | Điều kiện tham khảo | Hành động |
| --- | --- | --- |
| Theo dõi | Disk 70% và tăng đều | Xác định nguồn growth, dự báo 7 ngày |
| Cảnh báo | Disk 80% hoặc còn ít hơn mức headroom vận hành | Kiểm tra backup/log/DB capacity, chuẩn bị mở rộng |
| Khẩn cấp | Disk 90% hoặc còn dưới dung lượng cần cho WAL/backup một chu kỳ | On-call, giảm nguy cơ ghi thêm, mở rộng/giải phóng đúng nguồn |
| Sự cố | Disk/inode 100%, DB write fail hoặc backup không hoàn thành | Incident response, bảo vệ dữ liệu trước cleanup |

Nếu một disk chỉ có 10 GiB, 10% free có thể không đủ cho backup hoặc PostgreSQL WAL burst; với disk nhiều TiB, phần trăm có thể che xu hướng. Nên cảnh báo cả **bytes free**, **inodes free**, **growth rate** và **thời gian dự báo đến ngưỡng**.

## 9. Runbook ngắn khi disk gần đầy: thu bằng chứng trước cleanup

**Không** bắt đầu bằng `docker system prune --volumes` hay `docker compose down --volumes`. Những lệnh này có thể xóa dữ liệu hoặc tài nguyên đang cần.

Quy trình an toàn hơn:

1. Xác nhận đúng Docker context/host và mức độ ảnh hưởng: application errors, DB WAL/IO, backup đang chạy, disk/inode free.
2. Ghi snapshot thông tin read-only: `df -h`, `df -i`, `docker system df -v`, `docker compose ps -a`, `logs --tail`, `docker volume ls`.
3. Xác định filesystem nào đầy và **loại dữ liệu** đang tăng: DB volume, backup dump, app file logs, stdout driver logs, build cache, image hay temp.
4. Với database, kiểm tra cơ chế backup/WAL/replication slot; **không** tự xóa PostgreSQL `pg_wal` hoặc thay ownership PGDATA.
5. Với backup, ưu tiên xác minh off-host copies và retention trước khi xóa bản local cũ; không xóa bản phục hồi duy nhất.
6. Với logs, giảm mức logging không cần thiết hoặc áp rotation/collector theo quy trình; không sửa file nội bộ của logging driver.
7. Với cache/images không còn dùng, xác định ownership và chính sách; chỉ dọn những resource đã được phê duyệt.
8. Nếu headroom không đủ hoặc workload tăng nhanh, mở rộng storage hoặc thay đổi workload theo playbook trước khi hết chỗ; theo dõi sau can thiệp.
9. Sau sự cố, cập nhật alerts, retention, forecast và restore readiness để tránh tái diễn.

**Nguyên tắc bất biến:** Giải phóng disk phải có bằng chứng resource nào có thể xóa. Không dùng một lệnh dọn chung để xử lý một volume PostgreSQL hoặc dữ liệu app mà chưa xác minh.

## 10. Lab end-to-end: web + PostgreSQL trên một Docker host

Lab có hai mục tiêu: **vận hành** một stack Compose có log rotation và healthcheck; **khôi phục** dữ liệu PostgreSQL bằng bản dump sang một stack thứ hai hoàn toàn độc lập. Các file nhỏ, không có dữ liệu thật và không cần dịch vụ cloud.

### 10.1. Những gì lab sẽ tạo

```text
Docker Engine thử nghiệm
│
├── Compose project: ops-demo-lab
│   ├── web: Python HTTP port 8000
│   │   ├── host 127.0.0.1:18087 -> container 8000
│   │   └── logging driver local, 10m x 3
│   ├── db: PostgreSQL 16
│   │   ├── volume ops-demo-lab_db_data (thường)
│   │   ├── db_password Compose secret
│   │   └── healthcheck pg_isready
│   └── network ops-demo-lab_default (thường)
│
└── Compose project: ops-restore-lab
    ├── db: PostgreSQL 16, không publish host port
    ├── volume ops-restore-lab_db_data (thường)
    └── dữ liệu khôi phục từ backup của ops-demo-lab
```

Project `ops-restore-lab` là **restore test**, không phải bản sao đang nhận giao dịch. Việc dùng khác `-p` tạo volume/network mới với naming mặc định của Compose. Chúng ta không dùng `container_name`, `volumes.name` global hoặc external volume.

### 10.2. Điều kiện an toàn trước khi chạy

- Docker Engine hoạt động; Docker Compose V2 hỗ trợ `up --wait`, `exec -T` và `cp`.
- Máy có thể pull `python:3.12-alpine` và `postgres:16-alpine`.
- Có quyền tạo container, volume và dùng loopback host port `18087` trên **Docker host thử nghiệm**.
- `docker context show` trỏ đúng Engine thử nghiệm; nếu trỏ production/remote host không được phép, **không** chạy lab.
- Hai project names `ops-demo-lab` và `ops-restore-lab` chưa thuộc tài nguyên quan trọng. Nếu đã có, chọn tên lab khác và thay **nhất quán trong mọi lệnh**.
- Có đủ dung lượng cho 2 PostgreSQL clusters nhỏ, image, file dump và temporary copy.
- Không chạy `down --volumes` với bất kỳ project nào trước khi xác minh không có dữ liệu cần giữ.

### 10.3. Cấu trúc tệp

Trong một thư mục mới `compose-backup-ops-lab/`:

```text
compose-backup-ops-lab/
├── compose.yaml
├── .gitignore
├── env/
│   └── lab.env
├── secrets/
│   └── db-password.txt            # Không commit
└── backups/                       # File dump tạo khi thực hành
```

Với bash/zsh:

```bash
mkdir -p env secrets backups
```

Trên PowerShell có thể tạo thư mục qua File Explorer hoặc `New-Item -ItemType Directory`. Các code blocks dùng dấu `\` để nối dòng phía sau là cú pháp bash/zsh, **không** phải PowerShell 5.1; với PowerShell hãy viết lệnh trên một dòng.

File `.gitignore`:

```gitignore
secrets/
backups/
*.dump
*.sha256
```

`.gitignore` không mã hóa dữ liệu. Nếu lỡ commit file dump/secret rồi, cần quy trình loại bỏ khỏi lịch sử theo chính sách và cân nhắc rotation/kiểm tra truy cập; chỉ thêm `.gitignore` không tự thu hồi bản đã bị lộ.

### 10.4. Env file chỉ dùng để chọn secret source

Tạo `env/lab.env`:

```dotenv
DB_PASSWORD_FILE=./secrets/db-password.txt
```

Lệnh `--env-file env/lab.env` cung cấp `DB_PASSWORD_FILE` **cho Compose nội suy đường dẫn**. Nó không tự đưa toàn bộ file này vào môi trường của mọi container. Vì vậy cần phân biệt nó với `services.db.environment` và Compose `secrets` bên dưới.

Tạo một mật khẩu giả chỉ dùng cho lab local:

```bash
printf '%s\n' 'lab-only-password-change-me' > secrets/db-password.txt
chmod 600 secrets/db-password.txt
```

Trên Windows dùng text editor lưu file UTF-8 một dòng và cấp ACL phù hợp. Trong hệ thống thực, credential phải được cấp bởi secret store/runner theo quyền cần thiết, không hard-code giá trị ví dụ vào production.

## 11. File `compose.yaml` hoàn chỉnh cho lab

```yaml
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_DB: demoapp
      POSTGRES_USER: demo
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -h 127.0.0.1 -U demo -d demoapp"]
      interval: 3s
      timeout: 3s
      retries: 15
      start_period: 10s
    logging:
      driver: "local"
      options:
        max-size: "10m"
        max-file: "3"
    restart: unless-stopped

  web:
    image: python:3.12-alpine
    environment:
      LAB_ENV: backup-ops-lab
    command:
      - python
      - -u
      - -c
      - |
        import os
        import socket
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

        class Handler(BaseHTTPRequestHandler):
            def reply(self, status, body):
                self.send_response(status)
                self.send_header("Content-Type", "text/plain; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self):
                if self.path == "/healthz":
                    try:
                        with socket.create_connection(("db", 5432), timeout=2):
                            pass
                    except OSError:
                        self.reply(503, b"db-unavailable\n")
                        return
                    self.reply(200, b"healthy\n")
                elif self.path == "/":
                    label = os.environ.get("LAB_ENV", "unset")
                    self.reply(200, ("lab=" + label + "\n").encode("utf-8"))
                else:
                    self.reply(404, b"not-found\n")

            def log_message(self, fmt, *args):
                print("web-access " + (fmt % args), flush=True)

        print("web starting", flush=True)
        ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
    depends_on:
      db:
        condition: service_healthy
    read_only: true
    tmpfs:
      - /tmp
    ports:
      - "127.0.0.1:18087:8000"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - |
          import urllib.request
          urllib.request.urlopen(
              "http://127.0.0.1:8000/healthz", timeout=2
          ).close()
      interval: 3s
      timeout: 3s
      retries: 15
      start_period: 3s
    logging:
      driver: "local"
      options:
        max-size: "10m"
        max-file: "3"
    restart: unless-stopped

volumes:
  db_data:

secrets:
  db_password:
    file: "${DB_PASSWORD_FILE:?DB_PASSWORD_FILE is required}"
```

**Mô hình này phục vụ đúng bốn chủ đề của bài:**

| Thành phần | Thiết kế | Cần quan sát |
| --- | --- | --- |
| `db` | PostgreSQL 16, named volume bền vững | SQL dữ liệu, disk của volume, backup/restore |
| `web` | Python HTTP có access logs stdout | `docker compose logs`, healthcheck |
| `logging` | `local`, `max-size=10m`, `max-file=3` cho cả hai service | Runtime LogConfig, giới hạn log giữ tại host |
| `restart` | `unless-stopped` | Phân biệt restart policy và unhealthy |
| `depends_on` | Web chờ DB healthy khi Compose dựng | Không thay logic reconnect sau host reboot |
| `secrets` | PostgreSQL đọc password file ở `/run/secrets` | Đường source, quyền và vòng đời secret |
| `read_only`/`tmpfs` | Web rootfs RO, `/tmp` chỉ dùng scratch | Không ghi file nghiệp vụ lên container layer |
| `ports` | Chỉ `127.0.0.1:18087` trên host | Không vô ý expose database hoặc web ra mọi interface |

**Giới hạn có chủ đích:**

- API chỉ thử kết nối TCP tới DB, không thực hiện SQL nghiệp vụ. PostgreSQL vẫn cần test SQL riêng.
- `postgres:16-alpine` và `python:3.12-alpine` là tags tiện cho lab; production nên pin digest/version được phê duyệt và cập nhật theo chính sách.
- `read_only: true` của `web` không ảnh hưởng named volume của `db`; DB phải ghi được vào storage của mình.
- `logging` chỉ điều khiển logs Docker thu từ stdout/stderr, không tự xoay vòng `pg_wal` hoặc dump files.
- `restart: unless-stopped` không khiến một container bị đánh dấu `unhealthy` tự được Docker restart chỉ vì healthcheck.

### 11.1. Kiểm tra model trước khi start

```bash
docker context show
docker compose version

docker compose -p ops-demo-lab \
  --env-file env/lab.env \
  -f compose.yaml config --quiet

docker compose -p ops-demo-lab \
  --env-file env/lab.env \
  -f compose.yaml config
```

Kỳ vọng:

1. Có chính xác service `db` và `web`, với `db` không publish port 5432 lên host.
2. `db.volumes` trỏ tới named volume `db_data` ở `/var/lib/postgresql/data`.
3. `web.ports` chỉ publish host `127.0.0.1:18087`.
4. Hai service đều có `logging.driver=local`, `max-size=10m` và `max-file=3`.
5. `db` có secret `db_password` và đường file host trỏ tới `secrets/db-password.txt`.
6. Không có external/global volume name, `container_name` hay bind mount dữ liệu host không được kiểm soát.

Nếu `DB_PASSWORD_FILE` đang được export trong shell, nó có thể có ưu tiên hơn `env/lab.env`. Kiểm tra model cuối nhưng **không in toàn bộ secrets hoặc giá trị nhạy cảm** ra log công khai.

## 12. Lab A — khởi động, tạo dữ liệu và quan sát trạng thái

### 12.1. Chỉ chạy sau preflight

Chắc chắn đang ở Docker host thử nghiệm và project name chưa có tài nguyên thật:

```bash
docker ps -a --filter label=com.docker.compose.project=ops-demo-lab
docker volume ls --filter label=com.docker.compose.project=ops-demo-lab
```

Nếu một project cùng tên đã tồn tại và không nhận diện được chủ sở hữu, **không tiếp tục** và không xóa nó. Chọn project name mới riêng cho lab.

Khởi động:

```bash
docker compose -p ops-demo-lab \
  --env-file env/lab.env \
  -f compose.yaml \
  up -d --wait --wait-timeout 120 db web

docker compose -p ops-demo-lab \
  --env-file env/lab.env \
  -f compose.yaml ps -a
```

Compose tạo network, named volume và containers. `--wait` chờ running/healthy theo healthcheck, không thay SQL/integration test. Nếu image pull thất bại, disk đầy hoặc secret không đọc được, đọc thông báo lỗi và `logs` trước khi chỉnh model.

### 12.2. Kiểm tra HTTP và log

```bash
curl -fsS http://127.0.0.1:18087/healthz
curl -fsS http://127.0.0.1:18087/
curl -fsS http://127.0.0.1:18087/

docker compose -p ops-demo-lab \
  --env-file env/lab.env \
  -f compose.yaml logs --timestamps --tail=30 web
```

Kết quả HTTP dự kiến:

```text
healthy
lab=backup-ops-lab
```

Trong web logs bạn sẽ thấy những dòng request dạng `web-access ...` do Python in ra stdout. Logging driver của Docker tiếp nhận chúng; file `/var/log/web.log` không được tạo bên trong rootfs của `web`.

Với PowerShell, `curl` có thể là alias; dùng `curl.exe -fsS http://127.0.0.1:18087/`. Nếu Docker context trỏ VM remote, `127.0.0.1` thuộc Docker host, không nhất thiết thuộc máy đang mở CLI.

### 12.3. Tạo một bảng và marker dữ liệu

Chạy **chỉ trên DB thuộc project lab**:

```bash
docker compose -p ops-demo-lab \
  --env-file env/lab.env \
  -f compose.yaml \
  exec -T -u postgres db \
  psql -U demo -d demoapp -v ON_ERROR_STOP=1 \
  -c "CREATE TABLE IF NOT EXISTS lab_note (id integer PRIMARY KEY, note text NOT NULL);"

docker compose -p ops-demo-lab \
  --env-file env/lab.env \
  -f compose.yaml \
  exec -T -u postgres db \
  psql -U demo -d demoapp -v ON_ERROR_STOP=1 \
  -c "INSERT INTO lab_note (id, note) VALUES (1, 'before-backup') ON CONFLICT (id) DO UPDATE SET note = EXCLUDED.note;"

docker compose -p ops-demo-lab \
  --env-file env/lab.env \
  -f compose.yaml \
  exec -T -u postgres db \
  psql -U demo -d demoapp -v ON_ERROR_STOP=1 \
  -c "TABLE lab_note;"
```

Mong đợi thấy một dòng `id=1, note=before-backup`. `ON CONFLICT` giúp cập nhật marker nếu lab đã có bảng, nhưng **không reset dữ liệu khác trên volume**. Muốn một bài diễn tập từ đầu, cần project/volume disposable mới thay vì xóa bừa cluster.

### 12.4. Kiểm tra nguồn dữ liệu thực

```bash
cid="$(docker compose -p ops-demo-lab \
  --env-file env/lab.env \
  -f compose.yaml ps -q db)"

docker inspect --format '{{json .Mounts}}' "$cid"
docker volume ls --filter label=com.docker.compose.project=ops-demo-lab
```

Tìm mount có `Destination=/var/lib/postgresql/data` và `Type=volume`; source/volume phải thuộc project `ops-demo-lab`. Đây là nguồn dữ liệu **đang chạy**, không phải backup.

## 13. Lab B — tạo logical backup và xác minh bản dump

### 13.1. Vì sao dùng archive `-Fc`?

`pg_dump -Fc` tạo bản logical backup ở **custom archive format**, đọc bằng `pg_restore`. Nó có thể chứa schema/data của database được chọn với một snapshot nhất quán cho database đó. Archive hỗ trợ liệt kê đối tượng và chọn cách restore linh hoạt hơn plain SQL.

Nó **không** tự backup server-level roles/globals, các database khác, hệ thống file uploads, secret store hay WAL/PITR. Những thành phần đó phải có chiến lược riêng.

### 13.2. Cách làm hỗ trợ Windows PowerShell 5.1: dump trong container, rồi copy

Đối với bản lab rất nhỏ, cách sau tránh redirect **binary stdout qua PowerShell 5.1**, nơi có nguy cơ làm hỏng byte stream:

```bash
# 1. Tạo archive nhỏ bên trong container DB thử nghiệm
docker compose -p ops-demo-lab \
  --env-file env/lab.env \
  -f compose.yaml \
  exec -T -u postgres db \
  pg_dump -U demo -d demoapp -Fc -f /tmp/demoapp-lab.dump

# 2. Copy archive về thư mục backups trên máy có CLI
docker compose -p ops-demo-lab \
  --env-file env/lab.env \
  -f compose.yaml \
  cp db:/tmp/demoapp-lab.dump ./backups/demoapp-lab.dump

# 3. Chỉ xóa file TẠM trong /tmp của container lab sau khi đã copy thành công
docker compose -p ops-demo-lab \
  --env-file env/lab.env \
  -f compose.yaml \
  exec -T -u postgres db rm -f /tmp/demoapp-lab.dump
```

**Quy tắc quan trọng:**

- Sau bước (1), phải xác nhận lệnh `pg_dump` trả exit 0; sau bước (2), xác nhận `cp` thành công và file host thực sự tồn tại/không rỗng. **Đừng chạy bước (3) nếu copy thất bại**, để còn cơ hội điều tra.
- `/tmp/demoapp-lab.dump` nằm trong writable layer của container DB và dùng disk của Engine; cách này phù hợp **chỉ với dump nhỏ của lab**. Với production và backup lớn, không tạo archive trong writable container layer vì có thể làm đầy Docker Root Dir.
- `./backups/demoapp-lab.dump` trên host có CLI chỉ là bản **local**, chưa là off-host disaster recovery.
- File dump có thể chứa dữ liệu nhạy cảm; sau khi tạo, giới hạn quyền và không commit.

Trên Linux/macOS:

```bash
test -s backups/demoapp-lab.dump
chmod 600 backups/demoapp-lab.dump
sha256sum backups/demoapp-lab.dump
```

Trên Windows PowerShell:

```powershell
Get-Item .\backups\demoapp-lab.dump
Get-FileHash .\backups\demoapp-lab.dump -Algorithm SHA256
```

PowerShell 5.1 cần có ACL phù hợp cho file; `Get-FileHash` chỉ cho checksum, **không chứng minh restore thành công**. Khi chuyển archive tới storage khác, kiểm tra checksum **của bản đích** so với checksum nguồn.

### 13.3. Cách thay thế cho Linux/macOS: stream archive trực tiếp ra host

Với bash/zsh và một host path có đủ chỗ:

```bash
umask 077

docker compose -p ops-demo-lab \
  --env-file env/lab.env \
  -f compose.yaml \
  exec -T -u postgres db \
  pg_dump -U demo -d demoapp -Fc \
  > backups/demoapp-stream.dump

test -s backups/demoapp-stream.dump
```

`-T` tắt TTY để tránh thêm ký tự terminal vào binary dump. Đây là cách tránh lưu một bản dump lớn tạm thời trong writable layer của DB container. Nhưng **nó vẫn ghi vào filesystem của máy chạy shell**, cần đủ disk headroom, kiểm tra exit code, kiểm tra checksum và sao chép off-host.

Không dùng cú pháp redirect này trong **Windows PowerShell 5.1** cho archive binary; PowerShell 5.1 có thể mã hóa lại output khi redirect native command, làm bản dump không còn đúng bytes. Dùng cách `pg_dump -f` trong container rồi `docker compose cp` cho lab hoặc một backup tool hỗ trợ binary streaming đúng cách.

### 13.4. Đối chiếu nội dung nguồn trước restore

Sau khi backup đã tạo thành công, chèn một dòng **mới** vào source database:

```bash
docker compose -p ops-demo-lab \
  --env-file env/lab.env \
  -f compose.yaml \
  exec -T -u postgres db \
  psql -U demo -d demoapp -v ON_ERROR_STOP=1 \
  -c "INSERT INTO lab_note (id, note) VALUES (2, 'after-backup') ON CONFLICT (id) DO UPDATE SET note = EXCLUDED.note;"

docker compose -p ops-demo-lab \
  --env-file env/lab.env \
  -f compose.yaml \
  exec -T -u postgres db \
  psql -U demo -d demoapp -v ON_ERROR_STOP=1 \
  -c "TABLE lab_note;"
```

Source database bây giờ có `id=1` và `id=2`, nhưng archive **đã được tạo trước khi thêm `id=2`**. Khi restore archive vào một cluster mới, bạn mong đợi chỉ thấy `id=1` — một minh họa trực quan cho **recovery point**.

## 14. Lab C — restore sang một Compose project hoàn toàn khác

### 14.1. Không restore đè lên source

**Không** gọi `pg_restore` vào `ops-demo-lab` trong bài này. Project nguồn là nơi đang chứa dữ liệu lab hiện tại, còn project `ops-restore-lab` là môi trường phục hồi mới.

Trước tiên kiểm tra project name đích chưa có tài nguyên thật:

```bash
docker ps -a --filter label=com.docker.compose.project=ops-restore-lab
docker volume ls --filter label=com.docker.compose.project=ops-restore-lab
```

Nếu project/volume đã tồn tại mà chưa rõ nguồn gốc, **không chạy**. Chọn một project name restore khác, cập nhật tất cả lệnh bên dưới và xác minh lại; không dùng `down --volumes` để lấy chỗ.

### 14.2. Tạo cluster đích chỉ gồm PostgreSQL

Sử dụng **cùng file Compose nhưng khác project name**:

```bash
docker compose -p ops-restore-lab \
  --env-file env/lab.env \
  -f compose.yaml config --quiet

docker compose -p ops-restore-lab \
  --env-file env/lab.env \
  -f compose.yaml \
  up -d --wait --wait-timeout 120 db
```

Lệnh `up ... db` chỉ tạo service `db` và dependency của nó; service `web` không được chọn để start. PostgreSQL đích dùng named volume mới, thường là `ops-restore-lab_db_data`. Không publish host port 5432 nên có thể chạy song song với nguồn trên Docker Engine thử nghiệm.

### 14.3. Copy archive vào container restore

```bash
docker compose -p ops-restore-lab \
  --env-file env/lab.env \
  -f compose.yaml \
  cp ./backups/demoapp-lab.dump db:/tmp/demoapp-lab.dump

# Docker cp có thể tạo file trong container với owner/root và mode khác.
# Chỉ sửa quyền của file dump TẠM trong container restore LAB.
docker compose -p ops-restore-lab \
  --env-file env/lab.env \
  -f compose.yaml \
  exec -T -u root db \
  sh -c 'chown postgres:postgres /tmp/demoapp-lab.dump && chmod 600 /tmp/demoapp-lab.dump'
```

Đừng `chmod 777` file backup. File dump chứa dữ liệu nhạy cảm trong hệ thống thật; user PostgreSQL trong container restore cần đọc được archive nhưng user khác không cần quyền truy cập.

### 14.4. Kiểm tra archive catalog

```bash
docker compose -p ops-restore-lab \
  --env-file env/lab.env \
  -f compose.yaml \
  exec -T -u postgres db \
  pg_restore -l /tmp/demoapp-lab.dump
```

Lệnh `pg_restore -l` liệt kê archive objects; nó có thể giúp phát hiện file không đúng định dạng/bị hỏng, nhưng **vẫn không thay thử restore đầy đủ**.

### 14.5. Restore vào database rỗng và kiểm tra dữ liệu

Database `demoapp` của project restore mới được official PostgreSQL image tạo khi khởi tạo cluster. Nó đang rỗng về **application schema**; không dùng một DB đã có bảng/data không rõ trạng thái.

```bash
docker compose -p ops-restore-lab \
  --env-file env/lab.env \
  -f compose.yaml \
  exec -T -u postgres db \
  pg_restore -U demo -d demoapp \
  --no-owner --exit-on-error \
  /tmp/demoapp-lab.dump

docker compose -p ops-restore-lab \
  --env-file env/lab.env \
  -f compose.yaml \
  exec -T -u postgres db \
  psql -U demo -d demoapp -v ON_ERROR_STOP=1 \
  -c "TABLE lab_note;"
```

Kết quả dự kiến:

```text
 id |     note
----+---------------
  1 | before-backup
```

Lúc này project nguồn có thêm `id=2, after-backup` nhưng project restore **không** có dòng đó. Đây là một minh họa **mất dữ liệu sau recovery point**, không phải lỗi phục hồi.

Để xác minh rõ:

```bash
docker compose -p ops-restore-lab \
  --env-file env/lab.env \
  -f compose.yaml \
  exec -T -u postgres db \
  psql -U demo -d demoapp -v ON_ERROR_STOP=1 \
  -c "SELECT COUNT(*) AS restored_rows FROM lab_note;"
```

Mong đợi `restored_rows=1`. Với database thật, nên kiểm tra nhiều bảng, constraints, extensions, roles, migrations, consistency với file uploads và ứng dụng smoke tests thay vì một dòng demo.

### 14.6. Điều gì lab đã chứng minh?

- Một bản custom archive có thể được copy, đọc và restore vào một PostgreSQL cluster mới.
- Project name tách biệt giúp nguồn và đích có named volume khác nhau **nếu không dùng global/external volume**.
- Bản backup phản ánh một điểm thời gian: dữ liệu được thêm sau backup không có trong restore.
- Bản dump/restore thử nghiệm **không** chứng minh đầy đủ năng lực phục hồi production: cluster globals, external file storage, network, auth, backup encryption, off-host transport, PITR và RTO còn phải đánh giá riêng.

### 14.7. Đừng để restore drill có tác dụng phụ thật

Với application thực, restore project nên:

- Dùng network riêng và không publish cổng hoặc mở egress không cần.
- Không kết nối tới payment gateway, email/SMS, queue production hay webhook thật.
- Mask/anonymize dữ liệu nhạy cảm theo chính sách khi cần.
- Không dùng cùng secrets production nếu không có sự phê duyệt.
- Bị cô lập và xóa theo retention sau khi thu bằng chứng.

**Restore không phải chỉ là chạy SQL; đó là kiểm chứng một hệ thống có thể sống lại trong phạm vi an toàn.**

## 15. Lab D — kiểm tra log rotation đang áp dụng ở runtime

### 15.1. Đọc cấu hình logger từ container đang chạy

Bash/zsh:

```bash
web_id="$(docker compose -p ops-demo-lab \
  --env-file env/lab.env \
  -f compose.yaml ps -q web)"

db_id="$(docker compose -p ops-demo-lab \
  --env-file env/lab.env \
  -f compose.yaml ps -q db)"

docker inspect --format '{{json .HostConfig.LogConfig}}' "$web_id"
docker inspect --format '{{json .HostConfig.LogConfig}}' "$db_id"
```

PowerShell:

```powershell
$webId = docker compose -p ops-demo-lab --env-file env/lab.env -f compose.yaml ps -q web
$dbId = docker compose -p ops-demo-lab --env-file env/lab.env -f compose.yaml ps -q db
docker inspect --format '{{json .HostConfig.LogConfig}}' $webId
docker inspect --format '{{json .HostConfig.LogConfig}}' $dbId
```

Đối chiếu `Type=local` và options `max-size`/`max-file` với model Compose. Nếu runtime vẫn khác YAML, có thể container chưa recreate hoặc lệnh `up` dùng bộ file khác.

### 15.2. Quan sát dòng log, không cố làm đầy log

```bash
curl -fsS http://127.0.0.1:18087/
curl -fsS http://127.0.0.1:18087/healthz

docker compose -p ops-demo-lab \
  --env-file env/lab.env \
  -f compose.yaml \
  logs --timestamps --tail=30 web
```

Không cần tạo hàng trăm MB log để kiểm tra giới hạn rotation; bạn đã xác minh model và runtime logger options. Nếu thật sự cần performance/load test, chạy trên host thử nghiệm cô lập, có disk/memory quotas và theo dõi; không cố kích hoạt disk full trên host đang phục vụ ứng dụng.

### 15.3. Các trường hợp `logging` không giải quyết

Nếu app viết một file riêng `/var/log/app.log`, hay PostgreSQL WAL phát triển nhanh, chúng **không bị cắt theo `local.max-size`**. Khi disk tăng nhanh dù logger có rotation, hãy tìm loại dữ liệu đang tăng thay vì tăng `max-file` rồi coi như đã chữa.

## 16. Lab E — nhìn dung lượng mà không xóa tài nguyên

### 16.1. Tại Docker Engine thử nghiệm

```bash
docker system df
docker system df -v
docker volume ls --filter label=com.docker.compose.project=ops-demo-lab
docker volume ls --filter label=com.docker.compose.project=ops-restore-lab
```

Kỳ vọng:

- Có hai project với volume DB độc lập.
- Images `python:3.12-alpine`/`postgres:16-alpine` được dùng trên host.
- Docker Root Dir có thể chứa images, containers, volume data và build cache theo layout của Engine.

Đừng kết luận số “reclaimable” có thể xóa vô hại. Với lab, những resources do hai projects tạo vẫn đang cần phục vụ thử nghiệm/restore.

### 16.2. Kiểm tra backup files

Trên bash/Linux/macOS:

```bash
du -sh backups
ls -lh backups
df -h .
df -i .
```

Trên PowerShell có thể xem kích thước file bằng:

```powershell
Get-ChildItem .\backups | Select-Object Name, Length
```

Các lệnh host filesystem cho biết chỗ chứa **file dump trên máy chạy CLI**, chưa chắc là chỗ chứa Docker volume nếu daemon là remote. Với backup production, phân biệt **dung lượng nơi tạo dump**, **dung lượng staging**, **storage off-host** và **disk chứa database**.

### 16.3. Ước lượng headroom cho một vòng backup

Ví dụ minh họa:

| Thành phần | Dung lượng dự kiến |
| --- | ---: |
| Database + WAL hiện tại | 25 GiB |
| Dump custom format ước tính | 6 GiB |
| Bản dump tạm và bản cuối cùng nếu copy trên cùng host | Có thể thêm 12 GiB tại thời điểm cao nhất |
| Logs/cache khác | 2 GiB |
| Headroom cho tăng trưởng/maintenance | Phải dự toán thêm |

Không lấy số `pg_dump` từ một database khác để dự báo chắc chắn dung lượng, vì nén, dữ liệu, indexes và workload khác nhau. Nếu backup streaming trực tiếp ra storage off-host hoặc filesystem riêng, peak local disk có thể giảm; nhưng cần kiểm tra throughput, network interruptions và tính nhất quán khi hoàn thành.

### 16.4. Đừng kiểm chứng “disk full” bằng cách tự tạo file lớn

Bài học về dung lượng yêu cầu **quan sát và dự báo**, không yêu cầu bạn `dd` tạo file khổng lồ để làm đầy disk. Trong môi trường có nhiều containers, một thao tác cố tình làm đầy filesystem có thể làm toàn bộ stack và database ngừng ghi.

Nếu muốn diễn tập sự cố ENOSPC, chỉ làm trong một VM/volume sandbox có quota và phương án reset được duyệt, không trên Docker Root Dir chung của hệ thống làm việc.

## 17. Tổ chức lịch backup và retention trong thực tế

### 17.1. Một job backup phải chạy ngoài vòng đời request

Không nên để API mỗi lần nhận request tự chạy `pg_dump`. Với một host, lịch backup thường được kích hoạt từ **host scheduler** (cron/systemd timer/CI orchestrator) hoặc backup service chuyên dụng, không cần sửa entrypoint database thành một vòng lặp backup thủ công.

Một job tối thiểu cần:

1. Chọn project/Compose files/context đúng.
2. Đảm bảo không có một backup khác đang ghi cùng đích.
3. Xác minh database healthy/backup user có quyền.
4. Tạo archive vào file tạm có quyền hạn chế.
5. Kiểm tra exit status, dung lượng, format và checksum.
6. Chuyển off-host, xác minh bản đích.
7. Chỉ đánh dấu **backup thành công** khi hoàn tất các bước chính sách yêu cầu.
8. Ghi metrics/alert; áp retention sau khi có bản sao đủ điều kiện.

### 17.2. Mẫu script Linux host tạo một bản dump an toàn hơn

Đoạn dưới là **khung dành cho Linux host có bash, `flock` và `sha256sum`**. Nó chỉ tạo **local archive**, chưa thực hiện off-host transfer hay restore check. Không đưa vào cron production trước khi thay tất cả đường dẫn/owner, bổ sung quyền, mã hóa, monitoring và retention.

```bash
#!/usr/bin/env bash
set -Eeuo pipefail
umask 077

# Ví dụ đường dẫn, BẮT BUỘC chỉnh đúng workspace/host được phép.
stack_dir=/srv/compose-backup-ops-lab
backup_dir=/srv/backup-staging
project=ops-demo-lab

cd "$stack_dir"
mkdir -p "$backup_dir"

# Tránh hai lượt backup ghi đè nhau.
exec 9>"$backup_dir/.backup.lock"
if ! flock -n 9; then
  echo "BACKUP_SKIPPED: another backup is running" >&2
  exit 75
fi

stamp="$(date -u +%Y%m%dT%H%M%SZ)"
partial="$(mktemp "$backup_dir/.demoapp-$stamp.XXXXXX.partial")"
archive="$backup_dir/demoapp-$stamp.dump"

cleanup() {
  status=$?
  rm -f -- "$partial"
  exit "$status"
}
trap cleanup EXIT

if [ -e "$archive" ]; then
  echo "BACKUP_FAIL: archive name already exists" >&2
  exit 1
fi

docker compose -p "$project" \
  --env-file env/lab.env -f compose.yaml \
  exec -T -u postgres db \
  pg_dump -U demo -d demoapp -Fc > "$partial"

test -s "$partial"
mv -- "$partial" "$archive"
sha256sum "$archive" > "$archive.sha256"

echo "LOCAL_BACKUP_CREATED: $archive"
echo "OFFHOST_TRANSFER_AND_RESTORE_VERIFICATION_STILL_REQUIRED"
```

**Cách đọc script:**

- `set -Eeuo pipefail` dừng khi lệnh lỗi; redirect binary của `pg_dump` trực tiếp từ container với `-T` tới một file host ở `backup_dir`.
- `umask 077` hạn chế quyền file mới. Backup vẫn cần security controls ở filesystem và nơi truyền.
- `flock -n 9` giúp tránh chạy trùng; cần alert khi job bị skip vì lock, không xem skip như backup thành công.
- `mktemp` tạo file tạm không dùng tên dự đoán dễ va chạm; `mv` đổi sang archive name cuối sau khi dump xong và kiểm tra file không rỗng.
- `trap` xóa file tạm nếu lỗi; **không** xóa archive đã hoàn thành hoặc named volume DB.
- `sha256sum` ghi checksum cho archive. Khi truyền bản đích, phải so checksum với bản nguồn; checksum tự nó không xác nhận logic restore.
- Script **không** xóa old dumps, không tự giải mã/đổi mật khẩu và không chép file off-host. Các bước này cần tool/policy riêng được thử nghiệm.
- `/srv/compose-backup-ops-lab` và `/srv/backup-staging` là đường dẫn giả định; không phải filesystem mà worker đã tạo hoặc xác minh.

**Đặc biệt về host:** Lệnh này phải được chạy tại máy có Docker CLI và được phép truy cập Engine, đồng thời backup file được tạo trên filesystem của **máy chạy script**. Với remote Docker context, khối lượng backup đi qua kết nối tới daemon/container; cần đánh giá hiệu năng, tính an toàn của kết nối và quyền Docker daemon.

### 17.3. Cron/systemd timer và monitoring của job

Một dòng cron minh họa nếu đã đặt script tại host:

```cron
15 2 * * * /usr/local/sbin/backup-demoapp.sh >> /var/log/backup-demoapp-job.log 2>&1
```

Nó có nghĩa job **được gọi** mỗi ngày lúc 02:15 theo timezone của scheduler, **không** có nghĩa backup đã thành công. Cần:

- PATH, Docker context, quyền truy cập Engine và working directory được xác định.
- Cơ chế alert theo exit status, last success timestamp, archive age và off-host transfer.
- Log rotation/retention **cho chính file log của job backup** nếu redirect vào `/var/log`.
- Giải pháp xử lý job chạy dài/đang giữ lock khi lần tiếp theo đến.
- Kiểm tra timezone, DST và khoảng chạy so với RPO.

Systemd timer có thể tích hợp journal/exit status và restart/OnFailure logic theo chính sách host. Không chạy đồng thời cron và systemd timer cho **cùng một backup** nếu không có cơ chế lock và ownership rõ.

### 17.4. Retention không phải “xóa tất cả file cũ hơn N ngày” một cách mù quáng

Ví dụ một chính sách có thể giữ:

- Bản gần nhất mỗi ngày trong 7 ngày.
- Bản hàng tuần trong 4 tuần.
- Bản hàng tháng trong 3–12 tháng.
- Bản off-host có quyền/retention độc lập, phù hợp pháp lý và phân loại dữ liệu.

Các số chỉ là ví dụ. Đừng tự động `find ... -delete` khi chưa xác minh filesystem đích, file naming, bản off-host đã đủ, backup gần nhất thực sự dùng được và lệnh không chạm tới thư mục khác.

Đặc biệt lưu ý **bản backup cuối cùng còn restore được**: không xóa chỉ vì timestamp cũ nếu các job gần đây đều bị lỗi.

## 18. Khung giám sát và cảnh báo cho một host

### 18.1. Đừng để terminal `logs -f` trở thành hệ thống monitoring

Một terminal được mở để xem `docker compose logs --follow` có thể giúp xử lý sự cố trực tiếp, nhưng sẽ bị đóng, mất kết nối hoặc không có người theo dõi. Production cần collector/metrics backend/alerting phù hợp.

Một thiết kế tối thiểu theo bốn lớp:

| Lớp | Metric/event | Cảnh báo cần có |
| --- | --- | --- |
| Host | Disk free, inode free, CPU, RAM, I/O, Docker daemon | Disk forecast, filesystem read-only, daemon unavailable |
| Containers | Up/running, restarts, health, memory/CPU | Exited/restart loop/unhealthy kéo dài |
| Application/DB | HTTP error/latency, DB connections, WAL/archive, query errors | SLO breach, DB unavailable, WAL accumulation |
| Backup/restore | Last success time, RPO lag, off-host transfer, last restore drill | Backup failed/stale, archive unusual size, restore check failed |

Các dashboard có thể được triển khai bằng hệ thống metrics/log hiện có của tổ chức hoặc công cụ phù hợp (Prometheus/exporters, Grafana, log collector, cloud monitoring…). Compose chỉ quản lý container; **nó không tự cấu hình alerting end-to-end**.

### 18.2. Định nghĩa alert có người chịu trách nhiệm

Ví dụ:

```text
ALERT: Database backup stale
  Điều kiện: Không có local+offhost backup thành công trong > 26 giờ
  Phạm vi: stack demoapp, một host
  Người nhận: on-call chính + dự phòng
  Bước đầu: xác minh scheduler/job exit status, disk, secret, DB health
  Cấm: xóa volume hoặc bản backup duy nhất để giải phóng chỗ
  Kết thúc: một backup mới có checksum/off-host và restore check được ghi nhận
```

Điều kiện “26 giờ” chỉ phù hợp ví dụ backup daily với độ trễ cho phép; nếu RPO là 1 giờ, alert như vậy quá chậm. Tùy mục tiêu, alert phải tới trước khi backup age vượt RPO hoặc trước khi disk cạn headroom.

### 18.3. Các metric riêng của PostgreSQL nên xem thêm

Với database bền vững:

- Dung lượng DB và tốc độ tăng tables/indexes.
- Disk free ở filesystem lưu `PGDATA`, WAL và backup staging.
- Số lượng connections, long-running transactions, locks.
- WAL generation/archiving failure và tình trạng replication slots (nếu dùng).
- Checkpoint hoạt động, error logs, timeouts.
- Backup age, backup duration và restore rehearsal kết quả.

Không dựa hoàn toàn vào `pg_isready`: nó có thể báo DB chấp nhận kết nối trong khi ứng dụng vẫn không thể query bảng hoặc dữ liệu thiếu.

### 18.4. Cảnh báo phải có kế hoạch giới hạn tác động

Khi disk pressure hoặc DB lỗi, câu hỏi đầu tiên không phải “restart thử được không?” mà là:

1. Ghi dữ liệu có đang lỗi và có nguy cơ corruption không?
2. Dữ liệu nào có thể giữ nguyên/khôi phục được?
3. Có cần dừng một workload không thiết yếu để giảm tốc độ tăng?
4. Mở rộng storage hay dọn artifact nào **được phép** là bước ít rủi ro nhất?
5. Sau sửa, dữ liệu và ứng dụng phải kiểm chứng bằng gì?

Runbook tốt có bước **không được làm** cũng quan trọng như bước “chạy lệnh”.

## 19. Lập kế hoạch capacity cho database, logs và backup cùng một host

### 19.1. Dung lượng cần dự toán không chỉ là kích thước database hiện tại

Một phép tính capacity thô nên xét:

```text
Tổng dữ liệu cần trên host
  = database (tables + indexes)
  + WAL / temporary DB operations
  + app data và volumes khác
  + container logs và file logs
  + images / build cache / writable layers
  + backup staging và file tạm
  + headroom cho growth, restore/migration và sự cố
```

Không cộng máy móc hai volume trên hai filesystem khác nhau; thay vào đó tính **headroom cho từng filesystem** và đường dữ liệu. Nếu PostgreSQL PGDATA và backup staging cùng ở `/var`, cả hai cạnh tranh dung lượng trên một phân vùng. Nếu backup được streaming ra một mount khác, nơi nhận backup vẫn cần đủ chỗ.

### 19.2. Công thức dự báo đơn giản

Nếu filesystem có dung lượng khả dụng hiện tại \(F\) GiB, tăng trưởng trung bình \(g\) GiB/ngày và cần giữ headroom an toàn \(H\) GiB:

\[
T_{\text{days}} \approx \frac{F-H}{g}
\]

Đây là một **ước lượng tuyến tính**, chỉ có nghĩa khi `g > 0` và tăng trưởng gần tuyến tính. Ví dụ minh họa: còn 60 GiB, muốn dự phòng 20 GiB, tăng 4 GiB/ngày thì khoảng **10 ngày** tới ngưỡng dự phòng. Nhưng batch jobs, backup full và WAL spikes có thể đột ngột dùng nhiều GiB; do đó phải kết hợp baseline/growth với peak headroom.

Không đợi forecast còn 1 ngày mới báo động nếu mở rộng disk, xác nhận backup hoặc bảo trì DB cần nhiều ngày.

### 19.3. Disk free không phải resource duy nhất

- **Inodes:** hàng triệu file nhỏ có thể cạn inode trước khi hết bytes.
- **RAM:** tmpfs và page cache có thể tạo memory pressure; đừng chuyển mọi file log sang tmpfs để “giải phóng disk”.
- **I/O throughput:** Backup đọc nhiều data có thể cạnh tranh I/O với database; chạy ngoài giờ cao điểm nếu RPO cho phép.
- **Network throughput:** Off-host transfers cần bandwidth ổn định, retry và khả năng resume/verify.
- **CPU:** Nén backup, TLS và log collectors tiêu thụ CPU.
- **Restore target:** Khôi phục có thể cần **nhiều disk hơn** dung lượng custom dump vì indexes/database files được tái tạo.

Một dashboard “Disk 50% used” không chứng minh RTO khả thi nếu restore cần 3 giờ nhưng mục tiêu là 30 phút.

### 19.4. Chính sách tăng trưởng và retention nên có owner

| Dữ liệu | Chủ sở hữu chính | Quy tắc cần định nghĩa |
| --- | --- | --- |
| PostgreSQL DB/WAL | DBA hoặc application owner | Growth, partition, vacuum, WAL monitoring, backups |
| Docker stdout logs | Platform/DevOps | Driver, max-size/max-file, central log retention |
| App logs trong volume | Application owner | Rotation ở app/host, nơi lưu, truy cập, thời gian giữ |
| Backup dumps | Backup/operations owner | Off-host, encryption, retention, restore cadence |
| Images/build cache | Platform/CI owner | Cleanup với allowlist/age/policy, không đụng data volume |
| Host storage | Host/infra owner | Capacity planning, alerts, disk upgrades, incident action |

Không áp một job cleanup có quyền root lên mọi category chỉ vì tất cả “chiếm disk”.

## 20. Runbook sự cố cho bốn tình huống

### 20.1. Tình huống A: PostgreSQL `unhealthy`

**Tín hiệu:** `docker compose ps -a` hiển thị DB running/unhealthy; API có thể trả 503.

**Điều tra ban đầu:**

```bash
docker compose -p ops-demo-lab \
  --env-file env/lab.env \
  -f compose.yaml ps -a

docker compose -p ops-demo-lab \
  --env-file env/lab.env \
  -f compose.yaml logs --tail=100 db

cid="$(docker compose -p ops-demo-lab \
  --env-file env/lab.env -f compose.yaml ps -q db)"
docker inspect --format '{{json .State.Health}}' "$cid"
```

**Câu hỏi phân loại:**

- Process DB còn chạy hay đã exit? `ExitCode` là gì?
- Healthcheck `pg_isready` lỗi vì DB chưa start, connection refused, credential hay network?
- Logs có `No space left on device`, data directory permission, WAL/checkpoint hoặc incompatible database files không?
- Filesystem chứa PGDATA/inodes có hết không?
- Volume mount source có đúng project không?

**Không làm:** xóa `pg_wal`, chown đệ quy PGDATA bừa bãi, xóa volume, đổi image major ngẫu nhiên, hoặc chỉ tăng retries để che sự cố. Nếu nghi lỗi data corruption, bảo vệ hiện trạng và dùng quy trình DB recovery/backup chuyên biệt.

### 20.2. Tình huống B: `web` restart liên tục

**Tín hiệu:** Restart count tăng, logs lặp lại, API trả lỗi gián đoạn.

```bash
docker compose -p ops-demo-lab \
  --env-file env/lab.env \
  -f compose.yaml logs --timestamps --tail=100 web

cid="$(docker compose -p ops-demo-lab \
  --env-file env/lab.env -f compose.yaml ps -q web)"

docker inspect --format '{{.RestartCount}}' "$cid"
docker inspect --format '{{.State.Status}} {{.State.ExitCode}}' "$cid"
```

Phân biệt lỗi code/config/secret, DB chưa ready sau reboot, OOM, disk và healthcheck. Trong Compose, `restart: unless-stopped` không có nghĩa “restart do unhealthy”; nếu restart count tăng, cần xem process exit/daemon events.

Nếu container bị recreate thường xuyên, lịch sử logs/health cũ có thể biến mất khỏi host; phải dựa vào hệ thống lưu trữ dài hạn và deployment records nếu có.

### 20.3. Tình huống C: Backup quá hạn

**Tín hiệu:** Last successful backup vượt ngưỡng phù hợp RPO.

**Thứ tự xử lý:**

1. Kiểm tra cron/timer/CI job có thực sự chạy không và exit status.
2. Kiểm tra Docker context/project/database name/backup user.
3. Kiểm tra host disk/inodes, backup directory, dung lượng tmp và quota remote storage.
4. Kiểm tra kết nối off-host/encryption keys và permission/credentials đã hết hạn chưa.
5. Nếu file dump có nhưng transfer thất bại, **chưa** đánh dấu successful theo chính sách off-host.
6. Nếu dump size bất thường, xác minh archive/restore; không tự xóa bản trước đó.
7. Sau khi có bản mới hợp lệ, cập nhật last success metric và nguyên nhân gốc.

**Không làm:** tự động xóa bản backup cũ **duy nhất** vì một job mới failed hoặc file mới có timestamp gần hơn.

### 20.4. Tình huống D: Disk/inodes gần đầy

**Tín hiệu:** Disk 90%, DB WAL tăng mạnh, Docker system df cho biết nhiều images/volumes.

```bash
# Trên Linux Docker host, không phải laptop khác
df -h
df -i
docker system df -v
docker volume ls --filter label=com.docker.compose.project=ops-demo-lab
```

**Thứ tự phân loại:**

- Nếu PGDATA/WAL chiếm chính: điều tra database growth, replication/archive, transactions; không thao tác thô.
- Nếu backup dumps chiếm chính: xác minh off-host/retention, chuyển storage hoặc dọn **những bản đã được phép**.
- Nếu stdout logs chiếm chính: kiểm tra `LogConfig`, log rate và rotation; không xóa file driver đang mở.
- Nếu build cache/images chiếm chính: kiểm kê, xác minh resource không dùng rồi dọn có phê duyệt.
- Nếu inode hết: tìm loại file nhỏ tăng nhanh, không cố chỉ tăng dung lượng bằng cách khác.

Sau khi khôi phục headroom, xem lại alerts và capacity plan. Không chỉ giải phóng 1 GiB tạm thời khi workload dự kiến tăng 5 GiB/ngày.

## 21. Bảng troubleshooting theo triệu chứng

| Triệu chứng | Khả năng nguyên nhân | Kiểm tra và xử lý |
| --- | --- | --- |
| `docker compose up` pass nhưng API lỗi | Container running nhưng app/DB chưa ready | `ps`, health, `logs`, SQL/HTTP smoke tests |
| DB healthy nhưng SQL thiếu bảng | `pg_isready` không đo schema | Migration/seed/schema test, volume source |
| Backup dump có 0 bytes | `pg_dump` fail, redirection tạo file rỗng | Exit code, stderr, DB auth, disk, không publish file |
| `pg_restore` báo invalid archive | File bị hỏng, copy/redirect binary không đúng | Checksum, `pg_restore -l`, kiểm tra cách xuất/copy |
| Dump binary hỏng trên PowerShell 5.1 | Native stdout redirect bị re-encode | Dump ra file qua `-f` rồi `docker compose cp` hoặc công cụ binary-safe |
| Restore báo relation already exists | Database đích đã có schema | Dùng DB/project restore hoàn toàn mới; không xóa source |
| Restore xong thiếu role/privilege | `pg_dump` một DB không gồm globals | Backup/restore roles/grants/extensions theo kế hoạch |
| Restore xong thiếu file upload | Upload nằm ngoài PostgreSQL | Backup object storage/bind volume và consistency boundary |
| Restore đúng nhưng dữ liệu mới hơn thiếu | Backup được tạo trước giao dịch sau đó | So recovery point/RPO, cân nhắc PITR nếu cần |
| Backup lớn làm disk đầy | Tạm ghi backup vào container writable layer/local disk | Dùng streaming/đích storage phù hợp, reserve headroom |
| `docker compose logs` không có lịch sử cũ | Rotation/container removed/driver khác | Central logs/retention, capture trước cleanup |
| Container logs tăng vô hạn | `json-file` chưa có rotation hoặc log rate quá cao | Config driver/options, recreate an toàn, giảm log |
| `logging.max-size` có mà DB disk vẫn đầy | PostgreSQL WAL/volume không thuộc stdout logging | Inspect volume/DB metrics, không xóa WAL |
| `local` driver options không áp dụng | Container chưa recreate sau sửa Compose | `config`, `inspect HostConfig.LogConfig`, `up` đúng model |
| `restart` không giải quyết unhealthy | Healthcheck không kích hoạt restart mặc định | Chẩn đoán app/DB, alerts, runbook |
| `RestartCount` tăng mạnh | Process crash/daemon events | Logs, `ExitCode`, OOM, disk, config |
| `df -h` còn chỗ mà không tạo được file | Inode cạn hoặc filesystem permission | `df -i`, loại file nhiều, quota/ACL |
| `docker system df` báo reclaimable lớn | Image/build cache/volume đang được tính | Kiểm kê owner, tránh prune dữ liệu chưa xác nhận |
| Source/restore dùng chung DB | `-p` trùng hoặc volume có global `name` | `config`/`inspect .Mounts`, tách project/volume |
| Backup ở host nhưng host hỏng mất cả | Bản sao cùng failure domain | Off-host encrypted copy, restore drill |
| Secret file đổi nhưng DB password cũ | PostgreSQL cluster đã khởi tạo | SQL password rotation riêng, không reset volume |
| Job cron chạy nhưng không có file mới | PATH/context, lock, working dir, permissions | Job log/exit status, lock state và environment |
| Logger file trên host quá lớn | App file logging không qua Docker driver | App log rotation/central logging; không nhầm `LogConfig` |
| Image hết dung lượng lúc pull/build | Docker Root Dir / cache/storage pressure | `docker system df -v`, capacity, cache maintenance có kiểm soát |
| Backup có checksum đúng nhưng restore fail | Checksum chỉ xác nhận bytes không thay đổi | Restore drill SQL/app, kiểm tra versions/roles |

### 21.1. Đọc đúng tầng cần điều tra

```text
Stack không create được -> Compose config/Engine/port/mount/secret
Container exited       -> process exit code/logs/restart/OOM
Container unhealthy     -> health probe + service readiness
App trả lỗi nghiệp vụ   -> application metrics, SQL/schema, dependencies
Backup stale/failed     -> scheduler, storage, tool exit, off-host status
Disk full               -> filesystem bytes + inode + source growth
Restore fail            -> archive integrity + target schema/roles/version
```

Không trộn các tầng bằng cách “sửa healthcheck cho xanh” trong khi DB đang không ghi WAL được.

## 22. Bài tập tư duy và câu hỏi ôn tập

### Câu 1. Named volume có phải backup không?

DB chạy với `volumes: ["db_data:/var/lib/postgresql/data"]`. Nhóm cho rằng đã an toàn vì data tồn tại qua container recreate. Nhận định đúng hay sai?

**Đáp án gợi ý:** Sai. Volume là storage đang vận hành, không chống host/disk loss, logical corruption hoặc xóa nhầm. Cần bản sao độc lập, off-host và restore drill.

### Câu 2. Hai bản backup ở cùng một ổ

Nhóm giữ 30 dump trên `/srv/backups`, cùng disk với PostgreSQL. Host mất ổ đĩa. Cần thay đổi chiến lược nào?

**Đáp án:** Off-host backup trên failure domain độc lập, encryption, retention và kiểm thử restore; hai thư mục khác nhau trên cùng disk không phải disaster recovery.

### Câu 3. Backup thành công nhưng không đáp ứng RPO

Job chạy mỗi 24 giờ, hệ thống yêu cầu tối đa mất 1 giờ dữ liệu. Có thể chỉ tăng retention từ 7 lên 30 ngày để đáp ứng không?

**Đáp án:** Không. Retention không thay khoảng cách giữa các recovery points. Cần thay tần suất/loại backup, cân nhắc WAL/PITR và giám sát phù hợp RPO.

### Câu 4. Restore drill trả đúng một dòng, source có hai dòng

Sau dump, source thêm `id=2`. Restore vào project mới chỉ có `id=1`. Đó có phải mất dữ liệu do backup bị hỏng?

**Đáp án:** Không nhất thiết. Bản backup phản ánh thời điểm tạo; giao dịch sau backup không có trong dump. Đây là giới hạn recovery point mà RPO phải xét.

### Câu 5. Vì sao không `cp -r` PGDATA khi DB đang ghi?

Người trực muốn copy nhanh named volume đang active mà không dùng `pg_dump` hoặc physical backup tool. Nguy cơ gì?

**Đáp án:** Copy files thay đổi đồng thời có thể không nhất quán hoặc thiếu WAL, không bảo đảm recovery. Cần logical dump hoặc quy trình physical backup/snapshot database-aware được kiểm chứng.

### Câu 6. `pg_dump` có đủ để phục hồi toàn hệ thống không?

Archive của `demoapp` restore thành công nhưng API không login được vì role và external object storage chưa được cấp.

**Đáp án:** Không. Một database dump không mặc định chứa cluster globals/roles hay uploads/secrets/config ngoài DB. Runbook phải liệt kê toàn bộ phụ thuộc và kiểm tra ứng dụng sau restore.

### Câu 7. `healthy` có nghĩa backup đang mới không?

PostgreSQL healthy suốt một tháng nhưng không có job backup nào thành công. Có được coi hệ thống được bảo vệ không?

**Đáp án:** Không. Healthcheck đo readiness hiện tại; backup freshness/off-host/restore là các tín hiệu độc lập cần theo dõi.

### Câu 8. Healthcheck có restart container không?

Service `web` chuyển unhealthy nhưng process vẫn chạy. `restart: unless-stopped` có tự restart theo health state không?

**Đáp án:** Không theo cơ chế mặc định của Docker Engine/Compose. Restart policy xử lý lifecycle/exit theo chính sách, còn healthcheck cho trạng thái. Cần alert và remediation phù hợp.

### Câu 9. `logging.max-size` có giới hạn PostgreSQL WAL không?

DB có `logging.driver: local`, `max-size: "10m"` nhưng disk chứa `pg_wal` tăng. Có lỗi Compose logging không?

**Đáp án:** Không. WAL là dữ liệu PostgreSQL trong volume, không phải stdout/stderr logs do Docker logging driver xoay vòng. Phải điều tra database WAL/archive/replication slots.

### Câu 10. Log rotation có phải log archival không?

Nhóm giữ `max-file: "3"` và xóa container mỗi deploy; cần điều tra incident tuần trước. Có chắc còn log không?

**Đáp án:** Không. Rotation và container lifecycle giới hạn lịch sử local; cần central log store/retention và capture trước cleanup.

### Câu 11. Disk còn bytes nhưng app không tạo file

`df -h` hiển thị 20 GiB free, nhưng DB báo không thể tạo file. Bạn phải kiểm tra gì thêm?

**Đáp án:** `df -i` cho inodes, quota, filesystem read-only, permissions, đúng mount/daemon host, và logs. Free bytes một mình không đủ.

### Câu 12. Có thể chạy `docker system prune --volumes` cho nhanh?

`docker system df` báo nhiều bytes “reclaimable”, host gần đầy. Có nên xóa mọi unused volume không?

**Đáp án:** Không. Volume “không gắn container đang chạy” vẫn có thể chứa backup/data cần giữ hoặc chờ restore. Phải kiểm kê ownership và retention, chỉ dọn đúng resource được phép.

### Câu 13. Hai restore projects dùng chung volume?

Bạn dùng `-p ops-restore-lab` nhưng YAML có `volumes.db_data.name: global_postgres_data`. Có còn cách ly với source không?

**Đáp án:** Không bảo đảm. Global volume name bỏ prefix project; cả hai có thể trỏ cùng nguồn. Kiểm tra effective config và inspect mount trước khi restore.

### Câu 14. Vì sao PowerShell 5.1 redirect binary không phù hợp?

Bạn dùng `docker compose exec -T db pg_dump -Fc > db.dump` trong Windows PowerShell 5.1, rồi `pg_restore` báo archive lỗi. Có thể do đâu?

**Đáp án:** Native stdout redirect của PowerShell 5.1 có thể encode lại byte stream. Dùng `pg_dump -f` trong container rồi `docker compose cp` cho lab, hoặc công cụ pipeline/backup hỗ trợ binary bytes đúng.

### Câu 15. Mỗi backup đòi hỏi chỗ trống bao nhiêu?

Một dump 6 GiB được tạo tạm trên cùng filesystem, sau đó copy thành file cuối trên filesystem đó trước khi xóa file tạm. Chỉ cần 6 GiB free là đủ không?

**Đáp án:** Không chắc; ở peak có thể cần chỗ cho cả temporary và final copy (xấp xỉ 12 GiB chưa tính overhead), cộng database WAL/ứng dụng headroom. Thiết kế streaming/atomic rename có thể giảm peak nếu phù hợp.

### Câu 16. File backup tồn tại nhưng transfer off-host lỗi

Local dump trả exit 0, file có checksum, nhưng upload tới remote storage thất bại. Dashboard nên đánh dấu backup complete không?

**Đáp án:** Nếu chính sách yêu cầu bản off-host, **không**. Phải theo dõi riêng local dump và off-host validated backup; đánh dấu success theo điều kiện đầy đủ của chiến lược.

### Câu 17. Trước khi dọn backup cũ

Backup gần nhất đã thất bại ba lần, còn bản 5 ngày trước đã restore được. Retention job muốn xóa tất cả file trên 3 ngày. Có nên chạy không?

**Đáp án:** Không. Đó có thể là bản cuối có thể phục hồi. Retention phải có guard theo trạng thái backup, off-host và số bản phục hồi tối thiểu, không chỉ tuổi file.

### Câu 18. Vì sao cần monitoring trước khi disk thật sự đầy?

Disk 70% used nhưng tăng 5 GiB/ngày, mất 3 ngày để cấp thêm storage. Bạn nên làm gì?

**Đáp án:** Dự báo thời gian tới ngưỡng, đặt alert/headroom đủ sớm cho lead time, tìm nguồn growth và chuẩn bị capacity change. Không chờ 100% rồi bắt đầu incident.

### Câu 19. Container mới nhưng log options cũ?

Bạn sửa YAML logger, chạy `docker compose restart web`, inspect vẫn thấy driver/config cũ. Vì sao?

**Đáp án:** Restart không recreate container để áp HostConfig logging mới. Cần `up` đúng config/project/file và kiểm tra runtime; làm trong maintenance plan nếu có tác động.

### Câu 20. Backup và restore drills nên ở cùng project?

Một người muốn `pg_restore` trực tiếp vào DB source để “thử nhanh”. Tại sao cách này nguy hiểm?

**Đáp án:** Có thể ghi đè/conflict schema/data đang chạy. Restore drill nên dùng cluster/volume/project khác, cô lập network/secrets và không có side effects production.

## 23. Checklist vận hành Compose trên một host

### 23.1. Dữ liệu và backup

- [ ] Tôi biết service nào chứa dữ liệu bền vững: named volumes, bind mounts, external storage.
- [ ] Tôi đã xác định Docker context, project name, exact volume source/target và owner dữ liệu.
- [ ] Database data/WAL được đặt ở storage phù hợp, không nằm trong tmpfs hoặc writable layer thiếu kiểm soát.
- [ ] RPO/RTO của workload đã được xác định và đối chiếu với backup cadence/restore time.
- [ ] Tôi phân biệt logical dump một DB với physical backup, toàn cluster globals và WAL/PITR.
- [ ] Backup job kiểm tra exit code, file size, integrity/catalog/checksum và time.
- [ ] Có ít nhất một bản sao đủ điều kiện nằm **ngoài failure domain của host**.
- [ ] File backup có encryption/permissions, rotation/retention và chính sách truy cập riêng.
- [ ] Có restore drill định kỳ vào môi trường cô lập, với SQL và application assertions.
- [ ] Roles, extensions, migrations, secrets và file uploads ngoài DB có kế hoạch khôi phục.
- [ ] Backup success metrics phản ánh cả off-host transfer/restore verification theo policy.
- [ ] Khi backup fail, retention không được xóa bản phục hồi cuối cùng.

### 23.2. Logs và quan sát

- [ ] App ghi logs theo structured stdout/stderr hoặc file logging có policy riêng.
- [ ] Compose `logging.driver`/`max-size`/`max-file` phù hợp và được xác minh qua runtime inspect.
- [ ] Log rotation không bị nhầm với retention dài hạn, DB WAL hoặc backup files.
- [ ] Có central logs/metrics theo yêu cầu điều tra, không chỉ terminal `logs -f`.
- [ ] Có healthchecks có ý nghĩa, thời gian chờ và test nghiệp vụ bổ sung.
- [ ] Tôi không coi `running` đồng nghĩa `healthy`, hoặc `healthy` đồng nghĩa backup mới.
- [ ] Có alert cho container down/restart loop/unhealthy kéo dài và API/DB SLO.
- [ ] Có alert cho last backup success, off-host transfer và kết quả restore rehearsal.
- [ ] Mỗi alert có owner, mức độ, runbook, thời gian phản ứng và điều kiện giải quyết.
- [ ] Restart policy được hiểu đúng; không trông chờ `unhealthy` tự kích hoạt restart.

### 23.3. Dung lượng và an toàn dọn dẹp

- [ ] Tôi đo disk free **trên đúng Docker Engine host**, không nhầm CLI laptop.
- [ ] Tôi theo dõi cả bytes và inodes, tăng trưởng, mức sử dụng volume và WAL.
- [ ] Tôi biết Docker Root Dir, volume mounts, filesystem của backup staging và off-host storage.
- [ ] Tôi dự toán peak disk khi tạo dump, chuyển bản sao và restore/migration.
- [ ] Images/build cache được inventory và dọn theo policy, không prune vô điều kiện.
- [ ] Tôi không xóa trực tiếp files do Docker logging driver quản lý.
- [ ] Tôi không tự xóa PostgreSQL WAL, raw PGDATA hoặc thay ownership DB volume bừa bãi.
- [ ] Tôi hiểu `down` khác `down --volumes`; chỉ xóa volumes disposable khi được phép.
- [ ] Tôi đã thu logs, inspect, checksum và recovery evidence trước khi cleanup.
- [ ] Có capacity forecasts và ngưỡng alert đủ sớm cho thời gian mở rộng storage.

### 23.4. Triển khai và phục hồi

- [ ] `docker compose config --quiet` đạt với đúng `-f`, `-p`, `--env-file`, context.
- [ ] Secrets, database/image version, network/port/volumes được xác minh trước rollout.
- [ ] Có kế hoạch boot/host reboot, DB readiness, API reconnect và rollback.
- [ ] Tôi không dùng `restart` để kỳ vọng áp config/image/logging mới.
- [ ] Khi restore, dùng cluster/project/volume riêng, không đè production database.
- [ ] Restore test được cô lập khỏi email/payment/webhook/queue production.
- [ ] Tôi có thể giải thích recovery point đã chọn và dữ liệu nào sẽ bị mất sau nó.
- [ ] Team đã diễn tập sự cố disk full và backup stale theo runbook mà không phá data.

## 24. Dọn lab đúng phạm vi, vẫn giữ khả năng điều tra

### 24.1. Thu bằng chứng trước khi dừng

Trong thư mục `compose-backup-ops-lab`:

```bash
docker compose -p ops-demo-lab \
  --env-file env/lab.env -f compose.yaml \
  ps -a

docker compose -p ops-demo-lab \
  --env-file env/lab.env -f compose.yaml \
  logs --timestamps --tail=50 db web

docker compose -p ops-restore-lab \
  --env-file env/lab.env -f compose.yaml \
  ps -a

docker volume ls --filter label=com.docker.compose.project=ops-demo-lab
docker volume ls --filter label=com.docker.compose.project=ops-restore-lab
```

Nếu cần chứng minh restore, lưu kết quả SQL test/exit status và checksum/archive catalog trong nơi lưu học tập an toàn. Không lưu secret file vào artifact hoặc upload dump chứa dữ liệu thật lên hệ thống công khai.

### 24.2. Dừng source và restore project, không tự xóa named volumes

Chỉ khi đã xác minh chính xác hai project là **lab thuộc quyền sở hữu của bạn**:

```bash
docker compose -p ops-demo-lab \
  --env-file env/lab.env \
  -f compose.yaml down

docker compose -p ops-restore-lab \
  --env-file env/lab.env \
  -f compose.yaml down
```

Theo mặc định, `down` gỡ container/network nhưng **giữ named volumes**. File dump trong thư mục `backups/` cũng không bị `down` xóa, vì nó nằm trên filesystem của bạn.

Nếu bạn muốn xóa dữ liệu disposable sau bài:

1. Xác minh từng volume có project label đúng và không được dùng/chia sẻ với stack khác.
2. Xác nhận backup/restore evidence không còn cần giữ theo chính sách.
3. Chỉ dùng quy trình xóa scoped resource được phép, với approval tương ứng.

Không đưa một câu lệnh `down --volumes` vào tài liệu dọn dẹp mặc định khi chưa xác nhận sở hữu dữ liệu. Đây là chủ đích an toàn của bài.

### 24.3. Những điều lab đã chứng minh

| Bằng chứng | Kết luận |
| --- | --- |
| `docker compose config` có named volume, secret, health và logger | Model triển khai có bốn cấu phần vận hành cần thiết |
| `up --wait` và `/healthz` đạt | API có thể mở TCP tới DB tại thời điểm kiểm tra |
| `pg_dump -Fc` tạo archive và `pg_restore -l` đọc được | Archive có định dạng phù hợp và catalog có thể đọc |
| Restore sang project `ops-restore-lab` thành công | Có một phục hồi logic thực tế vào volume riêng |
| Restore chỉ thấy dòng trước backup | Có thể quan sát recovery point và dữ liệu sau backup không xuất hiện |
| `inspect HostConfig.LogConfig` có `local` và options | Runtime áp logging rotation settings |
| `docker system df`/`df`/`du` cung cấp các lớp capacity | Có thể phân biệt Docker-managed resources và host backup space |
| `down` giữ named volume | Cleanup container không đồng nghĩa xóa database |

Lab **chưa chứng minh** khả năng khôi phục cả host khi disk/VM hỏng, độ bền của off-host storage, RPO/RTO của workload thực hoặc năng lực PITR. Đó là các phần phải xây và thử riêng trong môi trường phù hợp.

## 25. Tổng kết: backup, monitoring, logs và capacity là một vòng vận hành

Một triển khai Compose trên một host chỉ có thể coi là vận hành có kiểm soát khi nhóm trả lời được bốn câu hỏi:

1. **Nếu hôm nay mất dữ liệu, chúng ta phục hồi từ bản nào, tới điểm thời gian nào và đã thử restore chưa?**
2. **Nếu container không phục vụ hoặc backup thất bại, ai sẽ biết trước khi người dùng báo lỗi?**
3. **Nếu log bùng nổ, có chính sách giới hạn cục bộ và nơi lưu lịch sử cần thiết hay không?**
4. **Nếu disk/inode tiếp tục tăng, chúng ta còn bao lâu để mở rộng hoặc dọn đúng resource mà không làm mất dữ liệu?**

**Ghi nhớ:** Named volume giữ state qua container recreate nhưng **không phải backup**. `pg_dump` tạo recovery point logic nhưng cần **restore drill, off-host copy, RPO/RTO và kiểm soát secrets**. `healthcheck` và `restart` giúp quan sát/lifecycle nhưng không thay monitoring và alerting. `logging.driver: local` cùng `max-size`/`max-file` giúp khống chế stdout/stderr logs, **không** xoay vòng PostgreSQL WAL, app file logs hay dump files. `docker system df`, `df -h`, `df -i` và volume inspection giúp tìm đúng nguồn tiêu thụ dung lượng; **không dùng prune hoặc `down --volumes` như thao tác debug phản xạ**. Một host là failure domain duy nhất, nên hệ thống thực cần kết hợp backup off-host, monitoring, log retention, capacity forecasts và runbook đã diễn tập để có thể phục hồi khi máy chủ hoặc dữ liệu gặp sự cố.
