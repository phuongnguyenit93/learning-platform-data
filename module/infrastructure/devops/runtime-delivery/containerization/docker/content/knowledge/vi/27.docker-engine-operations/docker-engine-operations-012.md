# Sao lưu cấu hình, dữ liệu ứng dụng và kiểm tra phương án khôi phục

## 1. Bài toán: có image chưa chắc khôi phục được hệ thống

Một ứng dụng chạy trên Docker Engine có thể được triển khai bằng Docker Compose với ba service: API, PostgreSQL và Redis. Một ngày host gặp lỗi ổ đĩa. Nhóm vận hành dựng host khác, kéo lại image và chạy `docker compose up -d`. Các container đã xuất hiện, nhưng database không có dữ liệu người dùng, khóa kết nối cũ không còn, volume được tạo mới và cấu hình reverse proxy không đúng. **Các container running không có nghĩa hệ thống đã được khôi phục.**

Docker khiến việc đóng gói tiến trình và tái tạo môi trường dễ hơn, nhưng dữ liệu và trạng thái được lưu ở **nhiều nơi khác nhau**:

- Tệp khai báo: `compose.yaml`, Dockerfile, tệp override, proxy config, scripts và runtime configuration.
- Các giá trị nhạy cảm: database credentials, TLS keys, API tokens, registry credentials hoặc tham chiếu tới secret manager.
- Image artifacts: source commit, lockfile, image digest, SBOM và provenance.
- Dữ liệu trên **named volumes, bind mounts, storage drivers bên ngoài, database và object storage**.
- Trạng thái ngoài Docker: DNS, load balancer, certificates, firewall, host network, cloud resources.
- Thông tin khôi phục: backup manifests, checksum, retention, encryption keys và runbook.

Nếu chỉ chạy `docker save` cho image, bạn **không có database backup**. Nếu chỉ lưu thư mục `/var/lib/docker` theo kiểu copy khi Engine đang chạy, bạn **không có một bản backup ứng dụng nhất quán được bảo đảm**. Nếu lưu bản dump mà chưa từng restore thử, bạn chưa chứng minh backup đó có thể đáp ứng thời gian phục hồi.

Bài thuộc chương **Vận hành Docker Engine** của module **DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER**: nắm Docker Engine, image, container, network, volume, Dockerfile, BuildKit, Compose, quản lý tài nguyên, bảo mật chuỗi cung ứng và xử lý lỗi khi triển khai/vận hành.

Sau bài học, bạn có thể:

1. Phân loại **cấu hình, artifact, dữ liệu bền vững, secrets và trạng thái hệ thống** cần khôi phục.
2. Đặt **RPO/RTO** phù hợp thay vì chỉ chọn một lịch chạy `tar`.
3. Phân biệt **named volume, bind mount, container writable layer, database dump, snapshot filesystem và backup của provider**.
4. Hiểu tính nhất quán của dữ liệu đang ghi; biết khi nào cần **quiesce**, snapshot hoặc cơ chế backup chuyên dụng của ứng dụng.
5. Sao lưu cấu hình Compose/Engine an toàn mà không đưa credential vào Git, file resolved config hoặc log.
6. Tạo backup tar cho một volume stateless đã dừng ghi và khôi phục vào **volume mới** để kiểm tra.
7. Dùng PostgreSQL `pg_dump`/`pg_restore` trên dữ liệu thử nghiệm và giải thích khác biệt với PITR/WAL backup.
8. Bảo vệ backup bằng **encryption, kiểm soát truy cập, checksum, retention, offsite/immutable copies**.
9. Thiết kế **restore drill** từ môi trường sạch, đối chiếu dữ liệu, health/readiness và lỗi nghiệp vụ.
10. Lập runbook ứng phó khi backup thất bại, thiếu khóa giải mã, volume không gắn đúng hoặc dữ liệu phục hồi không nhất quán.

## 2. Phục hồi là một quy trình, không phải một tập lệnh copy

### 2.1 RPO và RTO trả lời hai câu hỏi khác nhau

**Recovery Point Objective (RPO)** là mức mất dữ liệu tối đa có thể chấp nhận tính theo thời gian. Nếu RPO là 15 phút, tổ chức cần cơ chế backup/replication phù hợp để khi xảy ra sự cố có thể khôi phục đến một mốc không quá xa mục tiêu đã đặt, tùy kịch bản sự cố và bảo đảm thực tế.

**Recovery Time Objective (RTO)** là mục tiêu thời gian khôi phục dịch vụ sau sự cố đến mức phục vụ được yêu cầu. RTO gồm thời gian phát hiện, quyết định, chuẩn bị hạ tầng, giải mã/tải backup, restore, kiểm tra và chuyển traffic; không chỉ thời gian giải nén dữ liệu.

Ví dụ mục tiêu minh họa:

| Workload | RPO mục tiêu | RTO mục tiêu | Chiến lược cần đánh giá |
| --- | --- | --- | --- |
| API stateless | Gần như 0 đối với code/config đã quản lý | Phút đến giờ theo SLO | Git/config version, registry digest, tự động deploy |
| Database đơn lẻ dùng cho lab | 24 giờ | Vài giờ | Daily logical dump, restore test định kỳ |
| Dữ liệu giao dịch quan trọng | 15 phút hoặc chặt hơn | 30–60 phút hoặc theo yêu cầu | Backup liên tục/WAL/PITR, HA, thực hành restore, giám sát |
| Cache có thể tái dựng | Có thể chấp nhận mất cache | Theo thời gian warm-up | Restart/repopulate, không nhất thiết backup cache |
| Uploads/object storage | Theo nhu cầu dữ liệu người dùng | Theo SLO ứng dụng | Versioning, backup/snapshot phía provider, kiểm tra object |

Những con số chỉ là **ví dụ lựa chọn**, không phải tiêu chuẩn bắt buộc. Nếu backup database chạy mỗi đêm nhưng RPO yêu cầu 15 phút, **lịch backup đó chưa đáp ứng mục tiêu**. Nếu một bản dump mất nhiều giờ mới giải nén/restore được, RTO vài phút cũng chưa thực tế.

### 2.2 Xác định phạm vi sự cố

| Kịch bản | Những gì có thể mất | Phương án phục hồi |
| --- | --- | --- |
| Một container bị xóa | Writable layer, metadata container; volumes có thể còn | Recreate từ image/config; xác minh dữ liệu mount |
| Named volume bị xóa/corrupt | Dữ liệu trong volume | Restore volume/database từ backup hợp lệ |
| Host Docker hỏng | Local images, containers, networks, volumes, daemon config | Host mới + config + registry + data backups |
| Registry hoặc CI không truy cập được | Không pull được artifact cần triển khai | Registry resilience, verified artifact retention/export theo policy |
| Database ghi sai logic | Dữ liệu bị sửa/xóa hợp lệ về mặt kỹ thuật | PITR/versioning/backup theo thời điểm, reconciliation nghiệp vụ |
| Credentials bị mất/lộ | Không kết nối hoặc bị truy cập trái phép | Secret recovery/rotation, key custody và audit |
| Region/provider gặp sự cố | Nhiều host, object store hoặc backup cùng bị ảnh hưởng | Offsite/cross-region copies và kiểm tra khả năng khôi phục |

**Backup không thay high availability.** HA giảm downtime khi thành phần hỏng; backup giúp phục hồi dữ liệu hoặc cấu hình khi đã mất/corrupt. Replication có thể **sao chép cả thao tác xóa nhầm hoặc dữ liệu hỏng**, vì vậy không được coi replica đồng bộ là bản backup độc lập.

### 2.3 Mô hình phục hồi nhiều lớp

```mermaid
flowchart TD
    INCIDENT["Host/data outage"] --> PLAN["Chọn restore point theo RPO và runbook"]
    PLAN --> HOST["Host/Engine/network mới và quyền"]
    HOST --> CONF["Cấu hình Compose, daemon, proxy, TLS references"]
    CONF --> ART["Pull/rebuild image theo digest đã duyệt"]
    ART --> DATA["Khôi phục volume/DB/object data"]
    DATA --> SECRETS["Cấp lại secrets qua kênh an toàn"]
    SECRETS --> START["Start services theo phụ thuộc"]
    START --> CHECK["Health, integrity, business smoke tests"]
    CHECK --> CUTOVER["Cutover traffic + monitor"]
```

Thứ tự thực tế có thể thay đổi theo workload; ví dụ DB phải được phục hồi trước khi API nhận traffic. **Điều quan trọng là mỗi lớp có nguồn khôi phục và bước xác minh riêng.**

## 3. Lập bản đồ tài sản trước khi chọn phương pháp backup

### 3.1 Container filesystem gồm những khu vực khác nhau

Một container Docker thường có:

- **Read-only image layers:** đến từ Dockerfile/registry, nên có thể rebuild/pull từ artifact được quản lý.
- **Writable container layer:** những file thay đổi ngoài mounts; thường mất khi container bị xóa.
- **Named volumes:** do Engine/volume driver quản lý, tồn tại độc lập với container.
- **Bind mounts:** trỏ tới đường dẫn filesystem của host/daemon.
- **tmpfs:** chỉ ở bộ nhớ, thường không được coi là durable backup source.
- **External storage:** NFS/cloud block/file volumes, database service, object storage, secret manager.

```mermaid
flowchart LR
    IMAGE["Image read-only layers"] --> CONT["Container runtime"]
    WR["Writable layer"] --> CONT
    VOLUME["Named volume"] --> CONT
    BIND["Bind mount host path"] --> CONT
    TEMP["tmpfs"] --> CONT
    EXT["External DB/object store"] --> APP["Ứng dụng"]
    CONT --> APP
    GIT["Git + deployment manifests"] -.->|"Tái tạo"| CONT
    BACKUP["Backup sets"] -.->|"Phục hồi riêng"| VOLUME
    BACKUP -.-> BIND
    BACKUP -.-> EXT
```

Không phải cứ thấy file trong container là có thể xác định nó nằm ở đâu. Một đường dẫn như `/var/lib/postgresql/data` có thể là volume, bind mount hoặc writable layer tùy cấu hình. Phải xem **mounts thực tế**.

### 3.2 Bảng kiểm kê tối thiểu

| Thành phần | Vị trí nguồn | Cần backup? | Phương án |
| --- | --- | --- | --- |
| `compose.yaml`, override, Dockerfile | Repository quản lý version | Có: config history + bản deploy đã duyệt | Git và bản snapshot cấu hình |
| Lockfiles, migration scripts | Repository/artifact | Có | Git/tag/commit, artifact integrity |
| Image production | Registry theo digest | Duy trì khả năng khôi phục | Registry retention/replication, rebuild từ source, export khi cần |
| PostgreSQL data | Named volume hoặc dịch vụ DB | **Có** | DB-aware dump/physical backup/PITR |
| User uploads | Bind mount, volume hoặc object store | **Có** | File backup/versioning/snapshot theo khả năng |
| Redis cache | Cache hoặc persistence theo nghiệp vụ | Tùy yêu cầu | Rebuild cache hoặc app-aware backup |
| TLS private keys | Secret store/certificate system | **Có hoặc tái cấp an toàn** | Encrypted secret backup/reissue |
| Docker daemon config | Host/automation | Có nếu custom | Versioned infra config + file permissions |
| Container writable layer | Container local | **Không nên lưu dữ liệu quan trọng ở đây** | Chuyển data sang volume rồi backup |
| Docker networks | Engine/project runtime | Thường tái tạo | Compose/infra config, địa chỉ/quyền tham chiếu |
| Logs/audit | Log store, host volumes | Theo compliance/forensic | Central logs + retention riêng |

### 3.3 Đừng chỉ dựa vào tên volume

Compose thường tạo tên tài nguyên có tiền tố project, trừ khi dùng `name:` hoặc `external: true`. Ví dụ `db_data` trong YAML có thể tồn tại thực tế dưới tên `orders-prod_db_data`, nhưng việc suy đoán theo tên là rủi ro khi có nhiều environments hoặc project name khác nhau.

Trong phạm vi đã được cấp quyền, kiểm tra:

```bash
docker context show
docker compose config --services
docker compose ps -a
docker volume ls
```

Với container ID đã xác minh:

```bash
docker inspect --format '{{json .Mounts}}' <verified-container-id>
```

`<verified-container-id>` là placeholder, không gõ nguyên dấu ngoặc vào shell. Output mounts có thể chứa host paths nhạy cảm. **Không in raw `docker inspect` hoặc `docker compose config` đầy đủ lên kênh công khai**, vì container environment và Compose interpolation có thể chứa secrets.

### 3.4 Phải biết dữ liệu đang được ghi ở đâu

Một danh sách mount đẹp chưa đủ. Ví dụ ứng dụng có thể:

- Ghi file upload vào `/app/uploads` nhưng chưa mount volume, nên file nằm trong writable layer.
- Ghi migration logs hoặc database WAL vào path khác so với PGDATA.
- Lưu session vào Redis không bật persistence.
- Đặt secrets trong `/run/secrets` từ host file, không nằm trong backup dữ liệu ứng dụng.
- Tạo temporary files ở `/tmp` không cần phục hồi.
- Viết dữ liệu ngoài Docker tới SaaS hoặc managed database.

**Lập dữ liệu cần bảo vệ theo chức năng nghiệp vụ, rồi đối chiếu mounts**. Không bắt đầu bằng việc backup tất cả directory trong container mà không hiểu nội dung.

## 4. Tính nhất quán: backup tệp đang thay đổi là việc khác với copy tệp

### 4.1 Crash-consistent và application-consistent

**Crash-consistent backup** phản ánh trạng thái tương tự khi một hệ thống bị ngắt đột ngột tại một thời điểm. Một filesystem snapshot atomic có thể hỗ trợ khôi phục crash-consistent, nhưng ứng dụng có thể vẫn cần cơ chế recovery từ WAL/journal.

**Application-consistent backup** là dữ liệu được chụp theo cơ chế phối hợp với ứng dụng để đáp ứng invariants của nó: giao dịch đã commit, journal được flush, các file liên quan khớp nhau hoặc backup tool tạo một snapshot logic nhất quán.

Ví dụ:

- Một thư mục ảnh upload đã **ngừng mọi ghi** có thể sao lưu theo file.
- Một PostgreSQL instance đang xử lý giao dịch cần **`pg_dump`, physical backup tool, PITR/WAL hoặc snapshot phối hợp với DB**.
- Một SQLite database dùng WAL có thể có nhiều file liên quan; copy một file `.db` đang chạy có thể không phản ánh các transaction mới. Ưu tiên SQLite backup API hoặc checkpoint/stop writer có kiểm soát.
- Một ứng dụng ghi nhiều file và một DB cùng lúc cần xác định **điểm nhất quán liên hệ giữa hai nguồn**.

### 4.2 Tại sao `tar` khi container đang ghi chưa đủ?

Giả sử container liên tục thay file `orders.json` trong named volume. Lệnh:

```bash
# Chỉ là minh họa, KHÔNG bảo đảm backup ứng dụng nhất quán.
tar -czf backup.tar.gz /path/to/live-data
```

có thể đọc các file ở **nhiều thời điểm khác nhau**: file A trước transaction, file B sau transaction. Khi file thay đổi trong lúc `tar` đang đọc, archive có thể không đại diện cho trạng thái hợp lệ nào của ứng dụng.

Cần chọn một trong các phương pháp phù hợp:

1. **Quiesce:** dừng writers và flush dữ liệu, rồi backup.
2. **Ứng dụng cung cấp backup API:** tạo snapshot/dump nhất quán trong khi nó vẫn chạy.
3. **Snapshot filesystem/storage được phối hợp:** atomic ở mức volume/LUN, cùng kế hoạch consistency cho DB và multi-volume.
4. **Replication/WAL/PITR:** phục hồi có kiểm soát tới thời điểm phù hợp.
5. **Workload-level export:** backup các bản ghi hoặc objects qua API có bảo đảm nhất quán đã định nghĩa.

### 4.3 Dừng container không tự chứng minh mọi dữ liệu đã flush

`docker compose stop` gửi tín hiệu dừng theo cơ chế Engine, cho tiến trình một khoảng grace period rồi có thể bị buộc dừng nếu quá hạn. Nếu ứng dụng không xử lý SIGTERM, còn write queue hoặc dùng async flush, dữ liệu có thể chưa ổn định.

Trước backup file-based:

- Ngừng nhận request/job mới, pause consumers nếu cần.
- Đợi in-flight transactions/queue jobs hoàn tất.
- Flush và đóng file/DB theo cơ chế ứng dụng.
- Xác minh process đã dừng sạch hoặc snapshot đúng trạng thái.
- Ghi thời điểm backup và số lượng/phiên bản dữ liệu đã xác nhận.

Không dùng `docker kill` làm cách thường lệ để “đảm bảo file không còn thay đổi”.

### 4.4 Multi-volume và multi-service nhất quán

Một ứng dụng có thể lưu metadata vào PostgreSQL và file upload vào object storage/bind volume. Nếu backup metadata lúc 10:00 và uploads lúc 10:15, kết quả restore có thể chứa DB record tham chiếu file chưa backup hoặc ngược lại.

Cần:

- Quản lý transaction/cutover hoặc write freeze ở cả hai nguồn nếu yêu cầu.
- Chụp snapshot nhất quán theo bộ nếu storage hỗ trợ.
- Tạo backup set có metadata về **restore point** cho từng nguồn.
- Thiết kế reconciliation: đối chiếu DB records với object keys/file checksums.
- Định nghĩa chấp nhận sai lệch theo RPO và nghiệp vụ.

**Một backup set chỉ hữu ích nếu các nguồn dữ liệu liên quan có thể ghép lại thành trạng thái hợp lệ.**

## 5. Sao lưu cấu hình Compose, Dockerfile và nguồn triển khai

### 5.1 Nên lưu những gì?

Để dựng lại ứng dụng, nên quản lý version:

- `compose.yaml` và các `compose.*.yaml` đã dùng cho môi trường.
- Dockerfile, `.dockerignore`, build scripts, dependency manifests/lockfiles.
- Reverse proxy, app non-secret config, monitoring/alerting rules.
- Danh sách image refs **theo digest**, platforms, source commit và release tag.
- Tham chiếu tới các named/external volumes, networks, host paths.
- `healthcheck`, resource limits, restart policies, users/capabilities.
- Pipeline/IaC scripts cấu hình host, firewall, DNS, storage, scheduler.
- Database schema migrations và quy trình release.
- Khả năng truy cập registry, certificate authority và secret manager.

**Git + bản tag/commit đã duyệt** là nguồn lý tưởng cho nhiều file khai báo, nhưng không thay lưu trạng thái **đã triển khai ở môi trường thật**: có thể có override, biến môi trường hoặc hotfix tạm chưa phản ánh trong repo.

### 5.2 Không in cấu hình đã nội suy chứa credentials

Lệnh:

```bash
# Không khuyến nghị lưu output này trên kênh không an toàn.
docker compose config > resolved-compose.yaml
```

có thể đưa environment values từ `environment`, `env_file` hoặc interpolation vào file, tùy cách dùng Compose. Bản sao này có thể chứa mật khẩu/token hoặc nội bộ topology.

Khi chỉ cần validation:

```bash
docker compose config --quiet
```

Chỉ sử dụng output đầy đủ trong môi trường được cấp quyền, khi có quy trình xử lý/tái mã hóa dữ liệu nhạy cảm phù hợp. **Đừng coi việc backup cấu hình là lý do ghi secret plaintext ra artifact không được bảo vệ.**

### 5.3 Cách lưu secret khác với cách lưu cấu hình

Secrets có thể nằm ở:

- Secret manager/KMS/HSM được quản trị.
- File-backed Compose secrets trên host.
- Docker Engine/Swarm hoặc storage backend khác.
- Environment của CI/CD hoặc cơ chế cấp runtime identity.

Runbook cần ghi **cách tái cấp/quay vòng secret**, quyền truy cập và nơi lưu khóa giải mã, nhưng **không dán nguyên giá trị** vào Markdown/README hoặc file manifest.

Nếu file-backed secret cần backup, phải **mã hóa và hạn chế người đọc**. Một backup đã được mã hóa nhưng mất key decryption/recovery cũng **không khôi phục được**. Ngược lại, sao lưu khóa cùng dữ liệu mà không tách quyền có thể làm mất ý nghĩa của encryption.

### 5.4 Mẫu manifest cấu hình (không chứa bí mật)

```yaml
service: orders-api
environment: production
source_revision: <verified-git-commit>
compose_files:
  - compose.yaml
  - compose.prod.yaml
compose_project: orders-prod
images:
  api: registry.example.invalid/team/api@sha256:<verified-digest>
  db: postgres:17@sha256:<verified-digest>
platforms:
  - linux/amd64
volumes:
  - logical: db_data
    actual_volume: orders-prod_db_data
backup_policy:
  rpo: "<approved-objective>"
  rto: "<approved-objective>"
secret_sources:
  - "managed-secret-reference-only"
last_restore_drill: "<verified-date>"
```

Các digest/tên hệ thống trên là **placeholder minh họa**, không phải bản deployment chạy được. Manifest nên chứa **tham chiếu và phiên bản**, không chứa khóa/password. Các thông tin như tên registry/host/project có thể vẫn nhạy cảm, nên cần quản lý access.

## 6. Sao lưu cấu hình Docker Engine và host

### 6.1 Những cấu hình có thể thay đổi giữa các host

Ở Linux Docker Engine, những khu vực cần kiểm kê tùy cách cài đặt:

- `/etc/docker/daemon.json` nếu được dùng.
- Các systemd unit/drop-in để cấu hình Docker daemon/service.
- Rootless Docker daemon config và user-level service settings nếu chạy rootless.
- Docker contexts và endpoint/certificates do CLI quản lý theo quyền.
- Registry trust certificates, proxies, firewall rules và network policies.
- Cấu hình volume plugins, storage/NFS mounts, cloud credentials qua secret manager.
- Host OS/kernel, cgroup mode, filesystem driver, disk layout.
- DNS, load balancer, port publishing và external networks.
- Backup agent, log rotation, monitoring, security policy và automatic updates.

Các đường dẫn thay đổi theo OS, cách đóng gói và Docker Desktop. **Không mặc định mọi cài đặt có thể được khôi phục bằng cách copy một thư mục duy nhất.**

### 6.2 `/var/lib/docker` không phải lối tắt cho backup an toàn

Ở nhiều Docker Engine Linux rootful, `/var/lib/docker` là data-root mặc định, nhưng nó có thể khác khi cấu hình `data-root`, rootless mode hoặc khi Docker Desktop dùng VM backend. Thư mục này có thể chứa nhiều state nội bộ liên quan storage driver, image metadata, container state, build cache và volumes.

**Không thực hiện `cp -a /var/lib/docker` hay `tar` trên data-root khi daemon/container đang hoạt động rồi coi đó là backup nhất quán, portable và đã được hỗ trợ.** Metadata có thể đang cập nhật; các filesystem drivers, mountpoints, kernel/OS versions và plugin state có quy tắc riêng.

Khi cần bảo vệ toàn host, hãy dùng **host/VM/image backup hoặc snapshot theo tài liệu của provider/storage** với quy trình dừng/quiesce phù hợp. Dù có system snapshot, vẫn nên có **backup ứng dụng độc lập** để phục hồi logic data và kiểm tra restore.

### 6.3 Điều tra cấu hình ở host đích

Các lệnh mang tính quan sát, trong môi trường được cấp quyền:

```bash
docker context show
docker version
docker info
docker volume ls
docker network ls
```

`docker info` có thể cho biết data-root, storage driver, cgroup và rootless settings tùy phiên bản. Output chứa thông tin hạ tầng nội bộ, không nên đăng công khai nguyên văn.

Không dựa duy nhất vào tên network/volume hiện hành: runbook phải biết cách **tái tạo hoặc gắn lại đúng các tài nguyên**, bao gồm filesystem permissions, SELinux labeling, UID/GID và storage encryption/mount options.

### 6.4 Khôi phục host không chỉ là cài lại daemon

Một host mới có thể có:

- CPU architecture khác (amd64 so với arm64).
- Kernel/cgroups/storage driver khác.
- Docker Engine và Compose phiên bản không tương thích.
- Host file paths chưa có hoặc quyền khác.
- Firewall, proxy, DNS và registry trust chưa được cấu hình.
- Data disks chưa mount đúng.
- Chưa có khóa TLS, secret manager access hoặc registry pull permissions.

Restore drill cần đo toàn bộ thời gian **từ host sạch đến ứng dụng phục vụ được**, không chỉ thời gian cài Docker package.

## 7. Named volumes và bind mounts: cách backup phải phụ thuộc workload

### 7.1 Named volume do Engine/driver quản lý

Ví dụ:

```yaml
services:
  api:
    image: example/api:dev
    volumes:
      - app_data:/var/lib/app

volumes:
  app_data: {}
```

`app_data` là **logical volume name** trong Compose. Engine có thể tạo volume có tên chứa project prefix. Với `external: true`, vòng đời và quyền sở hữu volume nằm ngoài Compose project.

Named volume tiếp tục tồn tại khi xóa một container thông thường, **nhưng không miễn nhiễm với `down --volumes`, `docker volume rm`, storage corruption hoặc host loss**.

Không suy luận volume tồn tại nghĩa là backup đã có.

### 7.2 Bind mount là path của host Docker daemon

Ví dụ:

```yaml
services:
  api:
    image: example/api:dev
    volumes:
      - type: bind
        source: ./uploads
        target: /srv/uploads
```

Trên máy local, relative source path được giải quyết theo các quy tắc Compose; với Docker Engine từ xa, path gắn vào **host phía daemon**. Một backup script chạy từ laptop có thể đang backup thư mục **khác** với host lưu dữ liệu thực.

Cần ghi lại:

- Path đã resolve trên host thực.
- Quyền truy cập/owner/ACL và SELinux labels nếu có.
- Filesystem type và snapshot capabilities.
- Có symlink, mount lồng nhau hoặc sparse files không.
- Có writer đang hoạt động không.
- Backup tool có giữ metadata phù hợp và xử lý file đang đổi an toàn không.

### 7.3 Docker volume driver bên ngoài

Một volume có thể được cấp bởi NFS/cloud block storage hoặc plugin. Trong trường hợp đó:

- Backup có thể cần thực hiện qua **provider snapshot/API**.
- Docker helper container đọc dữ liệu qua mount chưa chắc chụp được snapshot đồng bộ hoặc tối ưu.
- Storage backend có thể yêu cầu unmount/freeze/quiesce.
- Volume ID/provider metadata phải được lưu trong backup manifest.
- Khôi phục có thể cần tạo lại volume ở region/zone tương thích.
- Encryption keys/quyền attach volume là một phần không thể thiếu.

Không tự xóa hoặc format volume khi Docker báo lỗi mount; đó có thể là dữ liệu production chưa được attach đúng.

### 7.4 Không dùng writable layer làm nơi lưu state quan trọng

Nếu ứng dụng ghi vào `/app/data` mà Dockerfile/Compose không mount volume ở đó, dữ liệu nằm trong writable layer của container và dễ mất khi recreate.

`docker commit` có thể ghi lại một phần thay đổi filesystem của container thành image mới, nhưng **không bao gồm nội dung của mounted volumes** và không phải cách backup database/live application được khuyến nghị. Nó cũng gây khó tái lập, có thể lưu nhầm secret và không tạo restore point nhất quán.

**Thiết kế đúng:** dữ liệu bền vững đặt ở storage được xác định, backup bằng cơ chế phù hợp; image vẫn là artifact có thể rebuild/pull.

## 8. Backup database cần công cụ hiểu database

### 8.1 PostgreSQL: logical dump và physical backup khác nhau

**Logical dump** bằng `pg_dump` tạo bản xuất schema và dữ liệu của **một database** theo cơ chế consistency snapshot của PostgreSQL. Nó phù hợp cho nhiều tình huống sao lưu/di chuyển dữ liệu, nhưng:

- Không tự backup toàn bộ cluster roles và global objects.
- Không tự cho phép point-in-time recovery giữa các lần dump.
- Khôi phục lượng dữ liệu lớn có thể chậm.
- Extension/role/ownership/privileges có thể cần chuẩn bị trước.
- Restore version và client/server compatibility cần được thử.
- Những thay đổi schema/DDL chạy đồng thời vẫn cần được đánh giá và điều phối.

**Physical backup + continuous WAL archiving/PITR** giúp khôi phục database ở mức cluster tới một mốc thời gian đã đạt điều kiện, phù hợp RPO ngắn hơn. Nó cần cấu hình riêng cho base backups, WAL retention, restore commands và kiểm tra recovery; không thể thay bằng một file `pg_dump` chạy hằng đêm nếu mục tiêu là phục hồi tới vài phút trước sự cố.

### 8.2 Không sao chép thô PGDATA khi PostgreSQL đang ghi

Ví dụ chống chỉ định:

```bash
# KHÔNG xem là phương pháp backup PostgreSQL nhất quán khi DB đang chạy.
docker run --rm -v db_data:/data -v "$PWD:/backup" busybox \
  tar -czf /backup/pgdata.tar.gz -C /data .
```

Archive có thể chứa dữ liệu ở nhiều thời điểm khác nhau, WAL/checkpoint không khớp hoặc file đang được ghi. **Không dùng ví dụ này để khôi phục database production**.

Nếu muốn physical backup, dùng cơ chế PostgreSQL được hỗ trợ như `pg_basebackup`/backup tool chuyên dụng hoặc snapshot được phối hợp theo hướng dẫn DB và storage provider.

### 8.3 Backup phải bao gồm hơn các tables

Với database quan trọng, lập danh sách:

- Database/schema/tables, indexes và sequences.
- Roles, grants, ownership, extensions, tablespaces nếu cần.
- WAL/transaction logs và timeline phục hồi nếu có PITR.
- DB server config/tuning và connection restrictions.
- Certificate/secret references, encryption keys.
- Replication topology, backup tool config và retention.
- Điều kiện nghiệp vụ: số bản ghi, đối soát, foreign-key/reference integrity.
- Tương thích giữa database version và application schema migration.

`pg_dumpall --globals-only` có thể hỗ trợ xuất roles/globals trong một số mô hình PostgreSQL, nhưng output **có thể chứa thông tin nhạy cảm như password hashes**; cần bảo vệ nghiêm ngặt. Không đưa bản này vào Git hoặc log công khai.

### 8.4 Cơ sở dữ liệu khác cần cách riêng

- **MySQL/MariaDB:** logical dump hoặc hot backup tool có cơ chế consistent snapshot/transaction phù hợp.
- **MongoDB:** backup của replica set/cluster cần hiểu oplog/consistency, topology và version.
- **SQLite:** dùng backup API hoặc quy trình stop/checkpoint đúng, không chỉ copy một file đang ghi ở WAL mode.
- **Redis:** nếu dữ liệu quan trọng, cần xác định RDB/AOF persistence, backup và consistency theo phiên bản/thiết kế.
- **Managed DB:** backup/PITR của provider với quyền và retention được xác minh; không coi việc bật cờ “automatic backups” là đủ nếu chưa thử restore.

**Không dùng một lệnh `tar` chung cho mọi database chỉ vì chúng đều nằm trong Docker volumes.**

## 9. Lưu trữ backup: có bản sao nhưng phải đọc được và còn an toàn

### 9.1 Quy tắc 3-2-1 là điểm khởi đầu

Một nguyên tắc thường dùng:

- **3 bản sao dữ liệu** tổng cộng (bao gồm bản đang dùng).
- Trên **2 loại phương tiện hoặc môi trường lưu trữ** khác nhau tùy điều kiện.
- Ít nhất **1 bản sao ngoài địa điểm/miền lỗi chính**.

Có thể nâng mức bảo vệ bằng **immutable/air-gapped copies**, object lock, kiểm soát ransomware và kiểm tra định kỳ. Quy tắc 3-2-1 **không tự bảo đảm** RPO/RTO; lịch sao lưu, độ trễ replication và tốc độ restore vẫn cần đo.

### 9.2 Sao lưu vào đúng miền lỗi

Nếu Docker host và thư mục `/backup` nằm trên **cùng ổ đĩa vật lý**, lỗi ổ đĩa có thể làm mất cả dữ liệu lẫn bản backup. Nếu cả hai ở cùng cloud account với quyền xóa rộng, một credential bị compromise có thể xóa mọi bản sao.

Chọn vị trí lưu theo threat model:

- Backup local nhanh để restore một lỗi nhỏ.
- Copy offsite/cross-account/cross-region để giảm rủi ro mất host/site.
- Immutable retention hoặc tách quyền delete khỏi backup writer.
- Mã hóa khi lưu trữ và truyền tải.
- Giám sát backup jobs, xác minh checksums và restore drills.

### 9.3 Bảo vệ bí mật trong backup

Backup database hoặc volume có thể chứa mật khẩu băm, token, PII, private keys và dữ liệu khách hàng. Do đó:

- Dùng encryption at rest với key management được kiểm soát.
- Dùng TLS/kênh an toàn khi chuyển backup.
- Áp RBAC/least privilege cho backup writer, reader, restore operator và audit.
- Không in secrets ra console hoặc CI logs.
- Không sao chép backups vào repository/chat/ticket công khai.
- Đặt retention và xóa theo chính sách dữ liệu.
- Quản lý khóa giải mã **tách khỏi backup data** và có recovery plan khi mất operator.

**Checksum chứng minh tệp không đổi ngoài ý muốn**, còn **mã hóa và quyền truy cập** bảo vệ tính bí mật. Chữ ký/authenticated encryption và nguồn tin cậy giúp kiểm tra tính xác thực; checksum không tự ngăn attacker thay cả archive và checksum.

### 9.4 Backup manifest phải đi cùng artifact

Một backup set có thể ghi metadata:

```yaml
backup_id: "orders-prod-<timestamp>-<unique-id>"
source_engine_context: "<recorded-context>"
compose_project: orders-prod
application_revision: "<git-commit>"
image_digests:
  api: "<verified-registry-digest>"
data_sources:
  - name: postgresql
    mode: "logical-pg-dump"
    restore_point: "<verified-snapshot-time>"
  - name: uploads
    mode: "quiesced-file-backup"
    restore_point: "<verified-snapshot-time>"
checksums:
  - file: "appdb.dump"
    sha256: "<recorded-sha256>"
encryption:
  method: "<approved-method>"
  key_reference: "<secure-key-reference-not-key-material>"
rpo_target: "<approved-RPO>"
rto_target: "<approved-RTO>"
verification: "<result-and-date>"
```

Không coi manifest này là đủ nếu file backup bị hỏng hoặc khóa giải mã không còn. Mỗi trường là một bằng chứng cần kiểm tra khi lập restore plan.

## 10. Các mức kiểm tra backup: file tồn tại chưa phải khôi phục được

### 10.1 Bốn mức xác minh

| Mức | Kiểm tra | Điều chưa chứng minh |
| --- | --- | --- |
| **Job succeeded** | Backup process exit code 0, object được tạo | Nội dung có đầy đủ và nhất quán không |
| **Artifact integrity** | Checksum/signature, kích thước, khả năng đọc archive | App/DB có restore được không |
| **Technical restore** | Restore vào volume/database/host cách ly, process khởi động | Dữ liệu có đúng logic nghiệp vụ không |
| **Business restore** | Query, data invariants, API/worker smoke tests, đối soát | RTO/RPO và hiệu quả trong mọi kịch bản chưa thử |

Một chương trình backup có chất lượng nên tăng dần độ tin cậy qua các mức, đặc biệt phải có **restore drills** định kỳ.

### 10.2 Kiểm tra integrity theo cách an toàn

Ví dụ archive có tên `lab-data.tar.gz`:

```bash
sha256sum backups/lab-data.tar.gz > backups/lab-data.tar.gz.sha256
sha256sum -c backups/lab-data.tar.gz.sha256
tar -tzf backups/lab-data.tar.gz
```

Các lệnh này giúp phát hiện file hỏng và xem archive có thể liệt kê. **Không trực tiếp giải nén một archive không đáng tin lên filesystem quan trọng**, vì tar có thể chứa symlinks hoặc đường dẫn không mong muốn. Khi restore, cần kiểm tra nguồn tin cậy, signature/checksum, cấu trúc entries và thực hiện trên volume mới/cách ly.

### 10.3 Restore vào môi trường khác mới là bằng chứng mạnh

**Restore in-place** có thể phá mất dữ liệu gốc. Với thử nghiệm, nên:

- Tạo **volume mới** với tên khác.
- Tạo **database mới** hoặc DB instance riêng.
- Dùng network/ports khác production.
- Không cấp production credentials cho app test nếu không cần.
- Kiểm tra số bản ghi, các giá trị mẫu và quyền truy cập.
- Ghi thời gian restore thực tế và lý do thất bại.

## 11. Lab A — Sao lưu named volume stateless rồi restore vào volume mới

**Mục tiêu:** chứng minh việc backup một volume với dữ liệu **không còn writer** và khôi phục **vào volume riêng**, không ghi đè bản gốc. Lab không dùng database hay secret.

**Điều kiện:** Docker Engine chạy Linux containers và Compose CLI plugin hoạt động; có thể pull `busybox:1.36`; dùng POSIX shell trên host chạy Docker Engine **local**; có quyền tạo volume/container và ghi thư mục `backups`. Với Docker Desktop, đường bind mount do Desktop/VM cung cấp, cần quyền file sharing. Nếu CLI đang trỏ Engine remote, đường dẫn bind mount thuộc **host daemon**, không mặc nhiên là laptop.

### 11.1 Tạo project lab riêng

Cấu trúc:

```text
engine-backup-lab-012/
├── compose.yaml
├── .gitignore
└── backups/
```

Trước khi tạo, kiểm tra **không có project/volume** trùng `engine-backup-lab-012` hoặc `engine-backup-lab-012_data` trên Engine. Nếu trùng, đổi sang tên riêng chưa dùng và cập nhật toàn bộ lệnh lab. Không thao tác trên Docker production hoặc xóa dữ liệu đang có.

Tạo `compose.yaml`:

```yaml
name: engine-backup-lab-012

services:
  writer:
    image: busybox:1.36
    command: ["sh", "-c", "sleep 3600"]
    volumes:
      - lab_data:/data
    restart: "no"

volumes:
  lab_data:
    name: engine-backup-lab-012_data
```

Volume dùng tên cố định **chỉ để lab dễ kiểm tra**. Trong production/shared Engine, tên volume phải được quản lý theo project/owner và tránh collision.

Tạo `.gitignore`:

```gitignore
backups/
.env
.env.*
secrets/
*.dump
*.tar.gz
*.sha256
```

Lệnh `mkdir` thực hiện ở thư mục lab:

```bash
mkdir -p backups
docker context show
docker compose version
docker compose config --quiet
docker volume inspect engine-backup-lab-012_data
```

Trước lần `up`, `docker volume inspect` dự kiến báo **not found** nếu đây là lab mới. Kết quả không tồn tại là **kiểm tra chống trùng tên**, không phải lỗi cần sửa bằng cách xóa bất kỳ volume nào.

### 11.2 Tạo dữ liệu giả trong volume

```bash
docker compose up -d writer
docker compose ps
docker compose exec -T writer sh -c \
  'printf "%s\n" "record-001:fixture" "record-002:fixture" > /data/records.txt'
```

`writer` không chạy database; nó chỉ giữ container sống để có thể ghi file qua `exec`. Khi lệnh ghi kết thúc, dữ liệu đang nằm trong named volume.

Có thể xác minh bằng cách chỉ đọc dữ liệu lab không nhạy cảm:

```bash
docker compose exec -T writer cat /data/records.txt
```

Kết quả mong đợi:

```text
record-001:fixture
record-002:fixture
```

Đây là output minh họa; bài học không tự chạy Docker.

### 11.3 Ngừng writer trước backup

```bash
docker compose stop writer
docker compose ps -a
```

Đây là bước quan trọng: **không có process lab còn ghi vào volume**. Với workload thực, stop container không nhất thiết chứng minh app-consistency nếu dữ liệu thuộc một DB có journal/flush đặc thù; phải dùng chiến lược dành riêng cho nó.

### 11.4 Backup volume qua helper container có mount read-only

Từ **thư mục lab**, trên POSIX shell và Engine local:

```bash
docker run --rm \
  --mount type=volume,source=engine-backup-lab-012_data,target=/data,readonly \
  --mount "type=bind,source=$PWD/backups,target=/backup" \
  busybox:1.36 \
  sh -ec 'cd /data && tar -czf /backup/lab-data.tar.gz .'
```

Giải thích:

- Helper container mới mount volume nguồn **read-only** tại `/data`.
- Thư mục host `backups` được mount để nhận file archive.
- `tar` chạy khi writer đã dừng.
- `--rm` chỉ xóa helper container khi xong, **không xóa volume**.
- Archive chứa file từ root của volume, không tự mang manifest/checksum ngoài những gì ta tạo thêm.
- Không thêm `--privileged` và không mount Docker socket để backup file đơn giản.

Nếu host/path có dấu phẩy hoặc Docker bind-mount syntax/version khác, phải điều chỉnh quoting/mount config; không dùng một đường dẫn đoán khi CLI trỏ remote Docker Engine.

### 11.5 Xác minh artifact trước restore

```bash
test -s backups/lab-data.tar.gz
tar -tzf backups/lab-data.tar.gz
sha256sum backups/lab-data.tar.gz > backups/lab-data.tar.gz.sha256
sha256sum -c backups/lab-data.tar.gz.sha256
```

`test -s` xác nhận file có kích thước lớn hơn 0. `tar -tzf` kiểm tra archive có thể liệt kê. `sha256sum -c` so nội dung với checksum đã ghi. Những kiểm tra này không tự chứng minh dữ liệu đúng, nên cần **khôi phục thử**.

Trong thực tế nên mã hóa/đưa artifact ra offsite backup storage, ghi manifest và giới hạn quyền đọc; ở lab chỉ có dữ liệu giả.

### 11.6 Tạo volume khôi phục mới

Kiểm tra tên `engine-backup-lab-012_restored` **chưa tồn tại**. Nếu đã tồn tại và không phải dữ liệu của bạn, dùng tên khác; không xóa hay ghi đè.

```bash
docker volume inspect engine-backup-lab-012_restored
docker volume create engine-backup-lab-012_restored
```

Lệnh inspect dự kiến báo not found với volume hoàn toàn mới. Khi restore, dùng **destination là volume mới** để giảm nguy cơ phá dữ liệu gốc.

### 11.7 Giải nén backup vào volume mới

```bash
docker run --rm \
  --mount type=volume,source=engine-backup-lab-012_restored,target=/restore \
  --mount "type=bind,source=$PWD/backups,target=/backup,readonly" \
  busybox:1.36 \
  sh -ec 'cd /restore && tar -xzf /backup/lab-data.tar.gz'
```

Vì archive do **chính lab** tạo và đã kiểm tra, ta dùng nó để restore. Với backup lấy từ nguồn bên ngoài, cần kiểm tra trust, entries, symlinks, ownership và tránh tar path traversal; chỉ giải nén ở môi trường/volume cách ly.

### 11.8 Đối chiếu dữ liệu từ volume mới

```bash
docker run --rm \
  --mount type=volume,source=engine-backup-lab-012_restored,target=/data,readonly \
  busybox:1.36 \
  sh -ec 'test -s /data/records.txt && cat /data/records.txt'
```

Dự kiến thấy hai dòng fixture. Muốn kiểm tra mạnh hơn, có thể so checksum từng file giữa source và restore khi không có writers:

```bash
docker run --rm \
  --mount type=volume,source=engine-backup-lab-012_restored,target=/data,readonly \
  busybox:1.36 \
  sha256sum /data/records.txt
```

Từ đây, bạn đã chứng minh **archive có thể giải nén vào một volume mới** và file mẫu đọc được. Đây là **technical restore drill của file data**, chưa phải kiểm thử database transaction, quyền ứng dụng thực hoặc RTO production.

### 11.9 Dọn lab mà không xóa nhầm dữ liệu

Nếu kết thúc thí nghiệm và xác minh các tên chỉ thuộc về bạn:

```bash
docker compose down
```

Lệnh mặc định thường giữ named volume nguồn. Nếu muốn xóa volumes lab, phải ghi nhận rõ **nguồn và volume restore** trước khi thực hiện lệnh xóa theo tên chính xác. **Không dùng `docker volume prune` hoặc `docker compose down --volumes` trên Engine chung để “dọn sạch”**, vì chúng có thể đụng dữ liệu cần giữ.

Có thể giữ hai volumes cùng bản backup để tiếp tục thử khôi phục. Không bao giờ xem một lệnh cleanup là bắt buộc nếu chưa có xác nhận ownership.

## 12. Lab B — PostgreSQL logical backup và restore vào database thử nghiệm khác

**Mục tiêu:** thay vì copy thô PGDATA, dùng **`pg_dump -Fc`** khi PostgreSQL đang chạy rồi **`pg_restore`** vào database **mới** để kiểm chứng.

**Phạm vi:** chỉ có PostgreSQL lab với dữ liệu giả. DB được restore nằm **trong cùng PostgreSQL instance của lab** để người học dễ thử; đây **không phải full disaster recovery drill**, vì chưa chứng minh phục hồi khi cả host/PG cluster hỏng.

### 12.1 Cấu trúc tệp

```text
engine-pg-backup-lab-012/
├── compose.pg.yaml
├── backups/
├── secrets/
│   └── db_password.txt
└── .gitignore
```

Tạo fake password, chỉ trong thư mục lab:

```bash
mkdir -p backups secrets
printf '%s\n' 'pg-lab-fixture-not-a-real-password-012' > secrets/db_password.txt
chmod 600 secrets/db_password.txt
```

Không dùng password thật. Tạo `.gitignore`:

```gitignore
backups/
secrets/
.env
.env.*
*.dump
```

### 12.2 Compose file cho PostgreSQL

Tạo `compose.pg.yaml`:

```yaml
name: engine-pg-backup-lab-012

services:
  db:
    image: postgres:17
    environment:
      POSTGRES_USER: appuser
      POSTGRES_DB: appdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - pg_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U appuser -d appdb"]
      interval: 3s
      timeout: 2s
      retries: 15
      start_period: 5s
    restart: "no"
    networks:
      - backend

networks:
  backend: {}

volumes:
  pg_data:
    name: engine-pg-backup-lab-012_data

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

Không publish cổng PostgreSQL ra host. Trong bài lab, `POSTGRES_USER=appuser` tạo user có quyền quản trị trên cluster mới theo hành vi image PostgreSQL chính thức; **production phải phân tách backup/restore/admin roles và quyền database theo least privilege**.

### 12.3 Khởi động DB và chờ health

```bash
docker context show
docker compose -f compose.pg.yaml config --quiet
docker compose -f compose.pg.yaml up -d db
docker compose -f compose.pg.yaml ps
```

Chờ DB báo healthy trước khi nạp dữ liệu. `pg_isready` giúp đánh giá DB có nhận kết nối ở mức probe, **không tự chứng minh app credentials hay mọi schema đều đúng**.

### 12.4 Tạo một bảng và dữ liệu fixture

Dùng `docker compose exec -T` để gửi SQL qua standard input từ shell POSIX:

```bash
docker compose -f compose.pg.yaml exec -T db sh -ec \
  'export PGPASSWORD="$(cat /run/secrets/db_password)"; exec psql -v ON_ERROR_STOP=1 -U appuser -d appdb' <<'SQL'
CREATE TABLE IF NOT EXISTS public.records (
    id integer PRIMARY KEY,
    note text NOT NULL
);
INSERT INTO public.records (id, note)
VALUES (1, 'backup-fixture-012')
ON CONFLICT (id) DO UPDATE SET note = EXCLUDED.note;
SQL
```

- `ON_ERROR_STOP=1` làm client `psql` dừng với mã lỗi khi SQL không thành công.
- Dữ liệu `backup-fixture-012` không nhạy cảm.
- `PGPASSWORD` được đọc từ file secret bên trong container; nó tồn tại trong environment của process trong lúc chạy, nên không phù hợp để in `env`/`docker inspect` hoặc bật shell tracing. Với production, có thể dùng `PGPASSFILE`/secret manager theo cơ chế libpq và quản trị quyền.
- Để hỗ trợ thực hành lặp lại, lệnh INSERT dùng `ON CONFLICT` nhằm tránh tạo thêm record khi chạy lại.

### 12.5 Tạo logical backup custom-format trên host

Trong thư mục lab:

```bash
docker compose -f compose.pg.yaml exec -T db sh -ec \
  'export PGPASSWORD="$(cat /run/secrets/db_password)"; exec pg_dump -U appuser -d appdb -Fc --no-owner --no-acl' \
  > backups/appdb.dump
```

Giải thích:

- `pg_dump -Fc` tạo logical archive định dạng custom.
- `-T` tắt pseudo-TTY của `docker compose exec` để **không làm hỏng binary stdout**.
- `> backups/appdb.dump` ghi stream backup vào file ở host CLI; đây là cách phù hợp cho lab local.
- `--no-owner --no-acl` hỗ trợ restore ví dụ không phụ thuộc ownership/grants của bản gốc; trong production, phải quyết định bảo tồn quyền/owner phù hợp.
- Backup có thể được tạo khi PostgreSQL chạy, dựa vào cơ chế consistency của `pg_dump`.
- Bản dump là dữ liệu cần bảo vệ như database thật; lab chỉ có fixture. **Không đưa backup production vào Git/chat/log.**

Nếu shell/CI gặp lỗi giữa chừng, file backup rỗng hoặc bị cắt vẫn có thể tồn tại. Vì vậy phải kiểm tra **exit code của command** và xác minh archive trước khi ghi nhận backup thành công.

### 12.6 Kiểm tra file và nội dung archive ở mức kỹ thuật

```bash
test -s backups/appdb.dump
sha256sum backups/appdb.dump > backups/appdb.dump.sha256
sha256sum -c backups/appdb.dump.sha256
docker compose -f compose.pg.yaml exec -T db pg_restore --list \
  < backups/appdb.dump
```

`pg_restore --list` đọc danh sách objects trong archive custom format, nhưng chưa thực thi khôi phục. Nó không thay **restore drill**; archive có thể liệt kê được nhưng một số objects vẫn không restore được do permission/extension/compatibility.

### 12.7 Restore sang một database mới

Trước khi chạy, kiểm tra `appdb_restore` chưa tồn tại. Không dùng tên production database hoặc `--clean` xóa dữ liệu gốc trong lab.

Tạo database thử nghiệm:

```bash
docker compose -f compose.pg.yaml exec -T db sh -ec \
  'export PGPASSWORD="$(cat /run/secrets/db_password)"; exec createdb -U appuser appdb_restore'
```

Khôi phục:

```bash
docker compose -f compose.pg.yaml exec -T db sh -ec \
  'export PGPASSWORD="$(cat /run/secrets/db_password)"; exec pg_restore -U appuser -d appdb_restore --no-owner --no-acl --exit-on-error' \
  < backups/appdb.dump
```

`--exit-on-error` làm restore không tiếp tục bỏ qua lỗi SQL; nếu lệnh thất bại, **không coi database đã phục hồi thành công**. Trong một quy trình production, cần thiết lập extension/roles/privileges, xử lý version compatibility và lựa chọn transaction/parallel jobs/owner theo restore plan.

### 12.8 Kiểm tra dữ liệu đã phục hồi

```bash
docker compose -f compose.pg.yaml exec -T db sh -ec \
  'export PGPASSWORD="$(cat /run/secrets/db_password)"; exec psql -U appuser -d appdb_restore -At -c "SELECT id, note FROM public.records ORDER BY id;"'
```

Kết quả mong đợi:

```text
1|backup-fixture-012
```

Sau restore test, kiểm tra count, schema, indexes, constraints và ứng dụng thật nếu có. Trong lab này chỉ có một bảng/row; **không thể suy ra restore production nhiều TB đáp ứng cùng RTO**.

### 12.9 Tại sao backup này chưa đáp ứng mọi mục tiêu?

- `pg_dump` của `appdb` không tự bao gồm cluster-wide roles/globals theo mọi tình huống.
- Không tự bảo vệ dữ liệu trong object store, volumes khác hoặc secrets.
- Không tạo PITR giữa hai lần dump.
- Test trong cùng instance không mô phỏng mất host/zone.
- Dữ liệu ít nên chưa phản ánh restore throughput, index rebuild và disk requirements production.
- Backup có thể đã được tạo trước một schema migration; app mới có thể không tương thích nếu rollback image không đi kèm recovery plan.

### 12.10 Dọn lab

```bash
docker compose -f compose.pg.yaml down
```

`down` mặc định thường giữ named volume. **Không chạy `down --volumes` nếu còn dữ liệu cần kiểm chứng**. Nếu muốn dọn hoàn toàn một project lab riêng sau khi thử xong, phải xác minh đúng Engine, project name, volume ID, backup artifact và quyền sở hữu trước khi xóa.

## 13. Restore toàn hệ thống theo thứ tự có kiểm soát

### 13.1 Khi host mới hoàn toàn

Một runbook tốt phải hoạt động **không dựa vào bộ nhớ người vận hành**:

1. Xác định incident, mức độ ảnh hưởng, RPO/RTO và điểm restore được phê duyệt.
2. Đóng băng thao tác ghi ở nguồn còn hoạt động nếu cần để không tạo trạng thái chia đôi.
3. Xác minh backup set, manifest, checksum/signature và **khóa giải mã**.
4. Chuẩn bị host/VM/network và Docker Engine được bảo trì, đúng platform/storage.
5. Áp lại daemon/host configuration, registry trust, firewall/proxy/DNS và mounts.
6. Lấy đúng Compose/config version và image digests đã biết tốt.
7. Tạo volumes/external storage đích **mới hoặc đã được xác minh rỗng**.
8. Restore DB bằng công cụ ứng dụng; restore uploads/volumes theo bộ dữ liệu tương thích.
9. Cấp runtime secrets bằng kênh bảo vệ và xác nhận quyền file/process.
10. Start dependencies theo thứ tự, sau đó app/worker; không nhận traffic khi chưa ready.
11. Kiểm tra integrity, schema version, số bản ghi và những giao dịch mẫu được phép.
12. Chuyển traffic/DNS/load balancer khi người chịu trách nhiệm chấp thuận.
13. Giám sát metrics và ghi thời gian thực, data loss window, sự cố và lessons learned.

**Đừng khởi chạy toàn bộ stack và mở port public trước khi DB được phục hồi** nếu app có thể ghi dữ liệu khởi tạo sai vào database trống.

### 13.2 Tái triển khai image cần đúng digest/platform

Nếu registry còn artifact:

```yaml
services:
  api:
    # Placeholder: cần điền digest đã phê duyệt.
    image: registry.example.invalid/team/api@sha256:<approved-manifest-digest>
```

Khi restore, digest từ manifest cần đúng platform và release tương thích với schema database trong backup. Không kéo một tag `latest` chưa biết phiên bản rồi kết nối vào bản database cũ.

Nếu registry mất, có thể cần rebuild từ source/lockfile/base digest hoặc dùng bản image export đã quản trị. `docker image save`/`load` có thể chuyển một số images giữa môi trường, nhưng **không thay backup volumes, Compose config, secrets, attestations hay mọi architecture**. Phải kiểm chứng artifact phù hợp policy và không chỉ tin file tar là đủ.

### 13.3 Phục hồi network và service discovery

Compose có thể tái tạo project networks nếu cấu hình hợp lệ. Tuy nhiên:

- External networks cần tồn tại/tái tạo theo ownership riêng.
- Firewall/load balancer/VPN/DNS host không tự đến từ `compose.yaml`.
- Hardcoded IP dễ sai khi container/network được tạo lại.
- Bind port có thể bị ứng dụng khác chiếm.
- TLS certificates/trust store có thể cần tái cấp.
- Docker context từ laptop có thể trỏ tới Engine khác khi recovery.

Khuyến nghị sử dụng service DNS names trên Docker networks thay vì phụ thuộc IP động, đồng thời lưu host/network IaC.

### 13.4 Khôi phục secret và UID/GID

Sau restore, một file database/upload có thể tồn tại nhưng app non-root không đọc/ghi được vì owner/mode khác host cũ. Ngoài ra, TLS keys và token có thể bị rotate sau thời điểm backup.

Cần:

- Kiểm tra ownership/modes/ACL/SELinux labels của volumes/bind mounts.
- Dùng secret manager làm source of truth cho credentials hiện hành.
- Nếu khôi phục secret cũ, đánh giá expiry/rotation và quyền truy cập.
- Không chỉnh quyền thành `chmod -R 777` chỉ để cho app chạy.
- Kiểm tra process thực đang chạy UID/GID nào, không chỉ tên user trong image.

### 13.5 Restore trước, migrate schema sau theo release plan

Nếu database backup ở schema version cũ nhưng app image mới yêu cầu cột mới, phải có một **bước migration được kiểm soát** sau restore, kèm backup/rollback/safety checks. Không để mọi replicas tự chạy DDL trong startup.

Nếu restore điểm thời gian cũ nhưng hệ thống bên ngoài vẫn chứa object/message mới hơn, cần reconciliation theo nghiệp vụ để tránh xử lý lại hoặc mất liên kết dữ liệu.

## 14. Tự động hóa: backup job phải có giám sát và bằng chứng

### 14.1 Một backup job production cần gì?

Dù dùng cron, systemd timer, CI/CD, Kubernetes CronJob hay managed backup service, cần rõ:

- Định danh nguồn/đích backup, quyền truy cập, Docker context.
- Loại backup: logical/full/incremental/snapshot/WAL.
- Tần suất phù hợp RPO và thời điểm tải thấp.
- Lock/single-run để tránh hai job giành cùng tài nguyên hoặc ghi trùng.
- Timeouts, retries có giới hạn và hành vi khi retry.
- Kiểm tra exit status, artifact integrity và remote upload.
- Encryption, access control, retention, immutable copies.
- Backup manifest, checksum và log không chứa data/secrets.
- Alert khi backup không chạy, không đầy đủ hoặc restore test fail.
- Restore drills và số liệu RTO đo được.

### 14.2 Không dùng exit code 0 làm bằng chứng duy nhất

Ví dụ một pipeline:

```text
01 Preflight: context/owner/storage/DB health
02 Quiesce nếu backup filesystem cần trạng thái không ghi
03 Tạo backup bằng công cụ hiểu workload
04 Xác minh file/manifest và checksums
05 Mã hóa + upload vào backup store được bảo vệ
06 Verify remote object và retention policy
07 Resume writers nếu đã quiesce
08 Log metadata, cập nhật last_good_backup
09 Lên lịch restore drill định kỳ
```

Nếu upload thất bại nhưng step tạo file local thành công, không đánh dấu “backup toàn hệ thống thành công” khi bản offsite vẫn thiếu. Nếu backup job fail sau khi đã dừng writers, phải có quy trình **resume hoặc xử lý incident**, tránh để hệ thống ngừng ghi mãi.

### 14.3 Đo RTO thực thay vì ước đoán bằng dung lượng

Một backup 500 GB có thể được restore nhanh/chậm tùy network throughput, decompression, storage IOPS, database index rebuild, encryption, permission setup và validation. Ngoài ra cần thời gian cấp host/mounts/keys, rồi traffic cutover.

Trong restore drill ghi:

```text
drill_id: <unique-id>
scenario: <host-loss | deleted-volume | logical-corruption>
restore_point_time: <timestamp>
backup_verified: PASS
new_environment_ready: <timestamp>
data_restore_complete: <timestamp>
application_ready: <timestamp>
business_verification: PASS
observed_rpo: <measured-value>
observed_rto: <measured-value>
gaps_found: <list-and-owner>
```

Các trường là template, không phải số liệu đã đo. **Chỉ có một lần diễn tập restore thật mới cung cấp dữ liệu thực tế để so với mục tiêu.**

### 14.4 Retention và vòng đời backup

Chính sách có thể bao gồm daily/weekly/monthly copies, PITR/WAL windows và retention dài hạn theo pháp lý/nghiệp vụ. Cần:

- Xác định điều gì xảy ra nếu backup job không chạy một tuần.
- Bảo đảm WAL retention không đứt chuỗi PITR.
- Kiểm tra backup copy mới và cũ có thể giải mã bằng key đúng.
- Không cho cùng một identity vừa tạo vừa xóa tất cả bản immutable copies nếu tránh được.
- Quản lý delete/tombstone events, audit và chi phí.
- Kiểm tra restore từ nhiều mốc, không chỉ snapshot mới nhất.

## 15. Restore drill: kiểm tra chức năng thay vì chỉ thấy service “Up”

### 15.1 Một phép thử nghiệm thu tối thiểu

| Lớp | Câu hỏi | Bằng chứng |
| --- | --- | --- |
| Host/Engine | Docker daemon chạy và storage mount đúng chưa? | `docker info`, mounts, disk capacity |
| Config | Đúng Compose files/profiles/project/network không? | Versioned config, `config --quiet` |
| Image | Container dùng digest/version phù hợp với restore point không? | Registry digest + runtime image ID |
| Data | Backup archive/DB đã restore đầy đủ và không hỏng? | Checksums, DB queries/integrity checks |
| Secrets | App đọc được credential hiện hành và không in ra logs? | Auth smoke tests, secret manager audit |
| Health | Dependencies/app báo ready trong điều kiện thực? | Health/readiness endpoints |
| Business | User có thể đọc/ghi dữ liệu mẫu mà không mất invariant? | Integration/smoke tests và đối soát |
| Operations | Alerting, logs, backup schedules hoạt động lại chưa? | Monitoring dashboards, test alert |
| RPO/RTO | Data loss/time phục hồi đo được có đạt mục tiêu? | Incident/drill timeline |

`docker compose ps` thấy container `Up` chỉ chứng minh process đang chạy ở mức nào đó. Một DB có thể chạy với **database trống**, app có thể trả `200 /health` nhưng dữ liệu người dùng vẫn không đúng.

### 15.2 Các bài test dữ liệu nên có

- Đếm records và đối chiếu mốc trước sự cố.
- Kiểm tra các objects/file uploads tương ứng record DB.
- Kiểm tra migrations/schema versions, foreign keys/unique constraints.
- Thử một giao dịch ghi/đọc bằng dữ liệu **fixture** trong môi trường cách ly.
- Đối soát queue offsets, idempotency keys, scheduled jobs.
- Kiểm tra timezone, character encoding, collation khi chuyển DB/host.
- Kiểm tra quyền user, ACL và TLS kết nối.
- Kiểm tra ứng dụng có lỗi khi dùng thông tin cache/session cũ không.

Không dùng dữ liệu khách hàng production để làm thử nghiệm công khai hoặc gửi qua logs; restore drill phải tuân thủ chính sách dữ liệu và môi trường kiểm soát.

### 15.3 Chaos/failure injection chỉ trong môi trường được phép

Những tình huống nên thử theo kế hoạch:

- Mất container API trong khi volume dữ liệu vẫn còn.
- Khôi phục database từ dump trong một DB instance mới.
- Một bản archive bị cắt ngắn để xem job validation có fail.
- Backup thiếu một external volume để phát hiện inventory không đầy đủ.
- Khóa giải mã tạm không có sẵn để kiểm tra runbook truy cập backup keys.
- Restore trên host có UID/GID khác để kiểm tra filesystem permission.
- Registry không truy cập được và phải dùng artifact retention plan.
- Data store lớn để đo restore throughput.

**Không xóa volumes/host disks/backup production để thử chaos.** Dùng dữ liệu giả, tài nguyên cách ly và phương án cleanup được phê duyệt.

## 16. Rủi ro bảo mật khi backup và restore

### 16.1 Backup có thể là bản sao dữ liệu nhạy cảm lớn nhất

Một bản dump DB có thể chứa toàn bộ thông tin khách hàng; file archive có thể chứa secrets, sessions hoặc uploaded documents. Khi backup mở rộng quyền đọc, nó có thể trở thành **đường exfiltration** nếu lưu ở bucket công khai hoặc CI artifact không được bảo vệ.

Kiểm soát:

- Encryption với key management tách biệt.
- Backup operator quyền read có giới hạn; restore quyền mạnh được cấp khi cần.
- Credential backup có TTL/rotation; không đặt token vào Dockerfile `ARG`/`ENV`.
- Object storage bucket policy, versioning/immutability và audit.
- Tách retention backup khỏi logs để không vô tình đưa dump vào log store.
- Đánh giá dữ liệu cá nhân/tuân thủ trước khi sao lưu chéo region.

### 16.2 Quyền Docker Engine rất mạnh

Người có quyền điều khiển Docker Engine có thể chạy container mount host paths/volumes, đọc environment hoặc thao tác filesystem theo khả năng host. Do đó backup/restore automation không nên chạy bằng credential Docker socket trên untrusted PR jobs.

Không đưa `/var/run/docker.sock` vào ứng dụng web chỉ để làm backup theo HTTP request. Dùng backup agent/runner tin cậy, audit và phân quyền theo chức năng.

### 16.3 Kiểm tra archive trước khi giải nén

Một archive tar có thể chứa:

- Path traversal như `../...`.
- Symlink tới vị trí ngoài restore directory.
- Ownership/modes không mong muốn.
- Files đặc biệt hoặc dữ liệu được tạo từ nguồn không đáng tin.

Khi restore từ bên ngoài, cần:

1. Xác minh nguồn, chữ ký/checksum và quyền sở hữu backup.
2. Xem manifest và danh sách entries.
3. Dùng môi trường/volume đích **cách ly và rỗng**.
4. Giới hạn quyền helper container, không `--privileged`.
5. Kiểm tra mode/UID/GID và path sau extraction.
6. Chỉ chuyển dữ liệu vào môi trường phục vụ sau verification.

### 16.4 Restore có thể mang lỗ hổng cũ trở lại

Một image hoặc host backup từ sáu tháng trước có thể dùng base, package và Docker Engine version đã hết hỗ trợ hoặc có CVE. **Khôi phục được dịch vụ** và **khôi phục an toàn** là hai yêu cầu cùng tồn tại.

Sau restore, cần xác minh:

- Image digest và provenance, có thể rebuild/pull bản vá tương thích.
- Phiên bản DB/storage provider theo support policy.
- Secrets có cần rotation sau sự cố không.
- OS/Engine packages và firewall policy còn phù hợp không.
- Backup data/schema tương thích với image đã vá.

Không đổi schema hoặc runtime major version tùy tiện ngay giữa sự cố khi chưa xác minh khả năng phục hồi dữ liệu.

## 17. Các sự cố thường gặp và cách chẩn đoán

| Dấu hiệu | Nguyên nhân có thể | Cách xử lý có kiểm soát |
| --- | --- | --- |
| `docker compose up` chạy nhưng database trống | Chỉ phục hồi image/config, không restore DB data | Kiểm tra volume/DB target, restore từ backup phù hợp |
| Backup có file tar nhưng không giải nén được | Archive bị cắt/hỏng, sai công cụ/mã hóa | Verify checksum/signature, thử copy khác và restore drill |
| `pg_dump` trả 0 nhưng restore fail | Thiếu role/extension/privilege hoặc version incompatibility | Restore trên DB mới, xem `pg_restore --exit-on-error` logs |
| Chỉ backup PGDATA khi DB đang chạy, restore lỗi | Snapshot không nhất quán | Dùng DB-aware backup/PITR, không copy raw live files |
| Không đủ dữ liệu dù volume được mount | Backup nhầm volume/project/context | Đối chiếu mounts, project labels và source manifest |
| `docker volume inspect` không tìm thấy volume | Project name thay đổi, volume external hoặc host khác | Xác minh Engine, Compose name và actual volume name |
| Dữ liệu ở writable layer biến mất sau recreate | Không mount volume cho đường dẫn app ghi | Thiết kế lại persistent storage và backup đúng nơi |
| Docker daemon chạy nhưng app không đọc được file | UID/GID, modes, SELinux labels, path khác | Điều tra quyền/mounts; không chmod 777 bừa |
| Restore volume vào đúng tên production bị mất dữ liệu | Restore in-place trước khi xác minh | Dùng volume mới, đối chiếu, cutover sau approval |
| Restore DB thành công nhưng app lỗi | Schema/image phiên bản không tương thích | Xem restore point, schema history, migration plan |
| Ứng dụng 200 /health nhưng nghiệp vụ lỗi | Probe quá nông, thiếu dữ liệu/secret/downstream | Test readiness và business invariants |
| Backup nằm trên cùng ổ host đã hỏng | Không có offsite copy | Xây backup storage khác fault domain, kiểm tra upload |
| Chưa khôi phục được vì mất encryption key | Key custody/recovery plan không được diễn tập | Key management, escrow/rotation và restore drill |
| Backup quá cũ so với RPO | Lịch backup không đủ, job fail không alert | RPO review, backup cadence/PITR và alerting |
| Restore mất quá nhiều thời gian | Network/disk I/O, dung lượng, DB rebuild, thiếu host | Đo RTO thực, tối ưu và pre-provision khi cần |
| `docker compose config` in password vào log | Full resolved config chứa interpolation/env_file | Dùng `config --quiet` để validate, xử lý leak/rotation |
| Backup job log chứa DB connection URL | CLI/script in secret qua argv/xtrace | Giới hạn logs, dùng secret file/manager và rotation |
| Backup có named volume nhưng thiếu uploads | Inventory không bao phủ bind mount/object store | Lập data map và backup set đa nguồn |
| Sau restore hai workers xử lý job trùng | Queue offsets/locks và trạng thái consumer lệch | Drain, reconcile, idempotency và kiểm tra jobs |
| `docker image save` phục hồi xong vẫn mất user data | Image export không bao gồm volumes | Backup data độc lập và dùng DB-aware restore |
| `docker commit` không chứa database | DB nằm trên mounted volume | Không coi commit là data backup |
| `docker compose down --volumes` làm mất dữ liệu | Cờ xóa named/anonymous volumes | Không dùng trên production; backup và restore từ điểm được duyệt |
| Restore archive mang symlink/path bất thường | Backup không được tin cậy hoặc đã bị sửa | Verify signature, kiểm tra entries và giải nén cách ly |
| Backup job chạy trùng và ghi đè artifact | Tên file cố định, thiếu lock/unique ID | Dùng backup IDs duy nhất, atomic publish và job lock |
| Storage snapshot có dữ liệu không nhất quán | Không quiesce/không DB-aware phối hợp | Kế hoạch consistency group, WAL/recovery validation |
| Registry mất nên không pull được image cũ | Không có retention/replication hoặc source build inputs | Image digest inventory, artifact backup và verified rebuild |
| Khôi phục trên arm64 nhưng image chỉ có amd64 | Không có image variant tương ứng | Đối chiếu platform, build/push và test kiến trúc cần dùng |
| File backup có checksum đúng nhưng dữ liệu sai | Backup đã chụp trạng thái sai, checksum ghi sau hỏng | Restore drills và kiểm tra nghiệp vụ, không chỉ hash |
| Logs sau khôi phục mất timeline sự cố | Logging không có retention độc lập | Central logging/audit, lưu bằng chứng theo chính sách |
| Backup từ tháng trước dùng credential đã bị rotate | Secret references cũ hoặc certificate hết hạn | Cấp secret hiện hành, kiểm tra auth và rotation |
| Dọn lab vô tình xóa volumes của nhóm khác | Trùng project/volume name hoặc dùng prune | Xác minh owner, context, IDs; tránh lệnh xóa rộng |

### 17.1 Quy trình điều tra theo thứ tự

1. Xác định **Docker context/host** đang sử dụng.
2. Đối chiếu **Compose project**, file set, profiles và service names.
3. Kiểm tra containers và **actual mounts**.
4. Xác minh backup set ID, timestamp, checksum, encryption key và restore point.
5. Xem nguồn dữ liệu **có được quiesce/backup bằng cơ chế phù hợp** không.
6. Restore vào **target mới**, không ghi đè.
7. Kiểm tra quyền, image/schema version, secrets và network.
8. Thử health/readiness và nghiệp vụ.
9. Đo RPO/RTO thực; ghi lỗi, owner và hành động khắc phục.

Không xóa volumes hoặc dùng `docker system prune` vì thấy một lệnh restore bị lỗi.

## 18. Runbook mẫu cho đội vận hành

### 18.1 Phân công và các cổng quyết định

| Giai đoạn | Owner đề xuất | Bằng chứng đầu ra |
| --- | --- | --- |
| Phát hiện | SRE/On-call | Incident ID, tác động, thời gian bắt đầu |
| Triage dữ liệu | DB/Application owner | Nguồn mất dữ liệu, điểm khôi phục có thể dùng |
| Chọn backup | Backup operator | Manifest, checksum, encryption key access |
| Chuẩn bị môi trường | Platform/Infra | Host/Engine/volumes/networks đã kiểm tra |
| Restore dữ liệu | DB/Storage owner | Restore logs, kết quả integrity tests |
| Khôi phục app | Release owner | Đúng digest, config, secrets, startup order |
| Business verification | Application/QA owner | Smoke tests, đối soát dữ liệu |
| Cutover | Incident commander | Phê duyệt mở traffic |
| Hậu kiểm | Security/SRE | RPO/RTO thực, RCA, follow-up, audit |

### 18.2 Runbook ngắn có thể dùng trong diễn tập

```text
[ ] 1. Xác nhận incident và tuyên bố restore scope
[ ] 2. Xác minh Engine/project/data inventory; ngăn double-writes
[ ] 3. Chọn backup set đã verify, kiểm tra điểm thời gian
[ ] 4. Có quyền giải mã và truy cập offsite artifact
[ ] 5. Tạo môi trường/volume/DB đích cách ly
[ ] 6. Khôi phục DB bằng công cụ chuyên dụng; file volumes theo consistency plan
[ ] 7. Kiểm tra image digest, config version và migrations
[ ] 8. Cấp secrets hiện hành, kiểm tra UID/GID, paths, TLS, DNS
[ ] 9. Start dependencies trước, app/worker sau, không nhận traffic sớm
[ ] 10. Health/readiness + data invariants + business smoke tests PASS
[ ] 11. Được phê duyệt cutover; giám sát và ghi mốc RPO/RTO
[ ] 12. Lập báo cáo nguyên nhân, điểm chưa đạt và kế hoạch cải tiến
```

### 18.3 Khi nào bài diễn tập được xem là đạt?

Đạt khi:

- Đã restore từ **backup thật được quản lý**, không chỉ dữ liệu dựng mới.
- Một host/volume/database **mới hoặc cách ly** sử dụng được bản backup.
- Đã kiểm tra dữ liệu, quyền, schema, image và runtime behavior.
- RPO/RTO đo được phù hợp mục tiêu và được ghi nhận.
- Backup encryption keys/secrets recovery không bị phụ thuộc một cá nhân duy nhất.
- Những điểm sai khác có owner và thời hạn sửa.
- Không làm ảnh hưởng production hoặc để lộ dữ liệu nhạy cảm trong quá trình thử.

**Không đạt** nếu chỉ có log "backup success", restore chưa từng chạy, hoặc service Up nhưng người dùng không truy cập được dữ liệu cần thiết.

## 19. Checklist trước và sau backup

### Thiết kế backup

- [ ] Đã thống nhất RPO/RTO theo từng workload và kịch bản.
- [ ] Có inventory về Compose, Engine/host config, images, volumes, bind mounts, DB, object storage và secrets.
- [ ] Dữ liệu quan trọng không chỉ nằm trong container writable layer.
- [ ] Mỗi data source có phương pháp **application-consistent** hoặc mức consistency đã được phê duyệt.
- [ ] Có kế hoạch multi-source consistency và snapshot point.
- [ ] Backup được mã hóa và tách fault domain với primary storage.
- [ ] Key decryption/recovery được quản lý riêng và có người thay thế.
- [ ] Có backup manifest, checksum, version, retention và immutable copy nếu cần.
- [ ] Không đưa credentials vào image, build args, Git hoặc CI logs.
- [ ] Docker Engine/volume plugin/network config có thể tái lập trên host mới.
- [ ] Image/digest/lockfile/source revision đã được ghi để phục hồi đúng phiên bản.

### Khi backup chạy

- [ ] Job sử dụng đúng Docker context/project/volume ID.
- [ ] Writers được quiesce hoặc backup tool hỗ trợ consistency tương ứng.
- [ ] Không có hai backup jobs ghi đè cùng một artifact.
- [ ] Exit code thành công và file backup không rỗng.
- [ ] Archive/checksum/metadata được xác minh.
- [ ] Remote/offsite upload đã hoàn tất và có bằng chứng.
- [ ] Không in secret/dữ liệu riêng tư ra logs.
- [ ] Writers được resume an toàn nếu đã tạm ngừng.
- [ ] Job thất bại sẽ tạo alert, không tự đánh dấu success.
- [ ] Retention và backup catalog được cập nhật.

### Khi restore

- [ ] Xác minh incident, mục tiêu, điểm khôi phục và người phê duyệt.
- [ ] Kiểm tra tính xác thực của backup trước khi giải mã/giải nén.
- [ ] Restore sang volume/DB/host **mới** trong diễn tập.
- [ ] Không dùng prune/`down --volumes` để sửa lỗi mount một cách mù quáng.
- [ ] DB roles/extensions/schema/global objects đã được xét.
- [ ] UID/GID, ACL, SELinux, bind paths và external networks đúng.
- [ ] Runtime credentials được cấp lại hợp lệ; TLS và registry access hoạt động.
- [ ] Image có platform/digest phù hợp với restored schema.
- [ ] Healthcheck, smoke tests và đối soát dữ liệu đạt.
- [ ] RPO/RTO thực đã đo và ghi lại.
- [ ] Có quyết định mở traffic và monitoring sau cutover.
- [ ] Có postmortem và backlog cải tiến backup/restore.

## 20. Câu hỏi tự kiểm tra

1. **Vì sao `docker image save` không phải backup dữ liệu ứng dụng?** Nó lưu artifact image theo phạm vi lệnh, không lưu named volumes, bind mounts và database state đang thay đổi.
2. **Container bị xóa thì named volume có luôn bị xóa không?** Không, vòng đời thường tách biệt; nhưng volume vẫn có thể bị xóa bởi các thao tác khác hoặc mất do host failure.
3. **Container writable layer có nên chứa dữ liệu người dùng quan trọng?** Không nên; dễ mất khi recreate, khó backup nhất quán.
4. **RPO khác RTO như thế nào?** RPO giới hạn mất dữ liệu theo thời gian, RTO giới hạn thời gian khôi phục dịch vụ.
5. **Một daily backup có đáp ứng RPO 15 phút không?** Thường không nếu không có WAL/PITR/replication/backup bổ sung.
6. **Một file tar tạo thành công có chứng minh restore được không?** Không; cần kiểm tra integrity và restore drill.
7. **Vì sao `tar` trực tiếp volume PostgreSQL đang chạy không đáng tin?** Các files/WAL có thể được đọc ở nhiều thời điểm, không bảo đảm database-consistent snapshot.
8. **Sự khác nhau giữa crash-consistent và application-consistent?** Một bên tương đương trạng thái sau crash, bên kia phối hợp để giữ invariants của ứng dụng.
9. **Khi nào nên dùng `pg_dump`?** Khi cần logical backup PostgreSQL theo các giới hạn của công cụ, đã xét version/roles/size/RPO.
10. **`pg_dump` của một database có tự backup toàn bộ cluster roles không?** Không.
11. **Vì sao PITR cần cơ chế khác với daily `pg_dump`?** Muốn khôi phục tới nhiều thời điểm giữa các dump cần base/physical backup và WAL chain phù hợp.
12. **`pg_restore --exit-on-error` hỗ trợ gì?** Fail rõ khi gặp lỗi SQL thay vì tiếp tục mà người vận hành hiểu nhầm là restore xong.
13. **Vì sao nên restore vào DB/volume mới khi diễn tập?** Tránh phá dữ liệu gốc và có môi trường để so sánh.
14. **`docker compose down --volumes` có nguy hiểm với database không?** Có, có thể xóa volumes dữ liệu theo phạm vi lệnh.
15. **Một volume external có thể cần backup ra sao?** Theo storage provider/plugin với consistency, attach và credentials tương ứng.
16. **Bind mount cần kiểm tra điều gì trước backup?** Host path thật, permissions, symlinks, filesystem, writer status và nguồn daemon.
17. **Vì sao `/var/lib/docker` không nên copy khi daemon đang chạy?** Metadata/layers/volume state thay đổi và phụ thuộc storage driver, không bảo đảm consistency/portability.
18. **Docker Desktop và rootless Engine có luôn dùng `/var/lib/docker` không?** Không; data-root/VM/layout khác nhau.
19. **Vì sao không lưu plaintext `docker compose config` trên CI?** Output đã nội suy có thể chứa secrets.
20. **Tại sao cần lưu image digest trong backup manifest?** Để dựng lại đúng phiên bản tương thích với data/schema.
21. **Một image mới nhất có chắc tương thích backup cũ?** Không; có thể thay runtime/schema/ABI hoặc migrations.
22. **Tại sao có registry mirror hoặc artifact retention?** Để phục hồi khi registry chính hoặc build pipeline không khả dụng.
23. **Checksum có mã hóa dữ liệu không?** Không, nó phục vụ integrity verification.
24. **Backup mã hóa nhưng mất khóa thì sao?** Có thể không giải mã/restore được; cần key recovery plan.
25. **Replication có thay backup không?** Không; xóa/corruption logic có thể được replicate.
26. **Vì sao cần offsite/immutable copy?** Giảm rủi ro host/site failure, ransomware hoặc xóa nhầm cùng miền quản trị.
27. **Một restore drill chỉ lên container Up đã đủ chưa?** Không; cần dữ liệu, schema, secrets, API/logic và RPO/RTO.
28. **Khi backup nhiều nguồn DB và uploads, lỗi gì dễ xảy ra?** Restore points không đồng bộ khiến record và files không khớp.
29. **Vì sao không dùng `chmod -R 777` để sửa lỗi permission sau restore?** Nó mở quyền quá rộng, cần sửa đúng UID/GID/ACL/mount label.
30. **Nếu app xử lý queue, cần xét gì khi restore?** Message offsets, idempotency, active consumers, locks và duplicate processing.
31. **Điều gì khiến backup job exit 0 nhưng backup offsite không đạt?** Upload/verification remote chưa hoàn thành, thiếu artifact hoặc metadata.
32. **Vì sao cần lưu thời gian restore thực tế?** Chỉ thời gian đo thật mới cho biết RTO có khả thi.
33. **Có nên xóa dữ liệu production để diễn tập khôi phục?** Không; dùng môi trường cách ly và resources được phê duyệt.
34. **Vì sao backup có thể là bề mặt lộ dữ liệu lớn?** Nó chứa bản sao tập trung dữ liệu, secrets hoặc thông tin khách hàng.
35. **Runbook phục hồi phải xử lý những gì ngoài Docker?** Host, filesystem, network/DNS, TLS, registry, secrets, provider storage, monitoring và traffic cutover.
36. **Điều quan trọng nhất sau restore là gì?** Chứng minh **dịch vụ hoạt động đúng với dữ liệu nhất quán** tại restore point và mục tiêu RPO/RTO, không chỉ có container running.

**Ghi nhớ:** **Docker image, cấu hình triển khai và dữ liệu ứng dụng là các lớp cần backup/khôi phục riêng.** Hãy kiểm kê mọi nơi dữ liệu được ghi; đặt RPO/RTO; lưu Compose/Dockerfile/host config và image digests; dùng backup hiểu database hoặc snapshot có phối hợp thay vì copy thô volume đang ghi; mã hóa, giữ bản offsite và quản lý khóa; đặc biệt **restore vào môi trường mới và kiểm tra dữ liệu, schema, secrets, quyền, network, health và nghiệp vụ**. Một bản sao lưu chỉ thật sự có giá trị khi **đội vận hành đã chứng minh có thể khôi phục bằng nó trong giới hạn mất dữ liệu và thời gian chấp nhận được**.

