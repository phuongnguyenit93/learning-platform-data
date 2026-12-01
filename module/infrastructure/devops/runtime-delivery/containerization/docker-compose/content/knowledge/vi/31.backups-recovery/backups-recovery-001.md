# Kiểm kê dữ liệu cần giữ trong volume, bind mount và dịch vụ bên ngoài

> **Module:** `DEVOPS_DOCKER_COMPOSE`  
> **Chương:** Sao lưu và phục hồi  
> **Bài học:** Kiểm kê dữ liệu cần giữ trong volume, bind mount và dịch vụ bên ngoài

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Lập **bản đồ dữ liệu** của một ứng dụng Docker Compose nhiều container: dữ liệu nào được tạo, nằm ở đâu, ai ghi/đọc và điều gì xảy ra khi container, host hoặc project đổi.
2. Phân biệt **named volume, anonymous volume, external volume, bind mount, tmpfs, writable container layer** với dịch vụ dữ liệu nằm ngoài Compose.
3. Đối chiếu `docker compose config` với `docker container inspect .Mounts` và `docker volume inspect` để xác nhận tên resource, nguồn/đích mount và Docker Engine thực tế.
4. Phân loại dữ liệu **không thể tái tạo** (record nghiệp vụ, file upload) với dữ liệu **có thể tái tạo** (cache, file tạm), không suy từ tên thư mục.
5. Xây data inventory có owner, mức độ nhạy cảm, nguồn sự thật, RPO, RTO, mức nhất quán, retention, backup destination và bằng chứng restore test.
6. Tìm những dataset không xuất hiện trong `volumes:`: managed database, object storage, message queue, SaaS, secret manager/KMS và registry.
7. Giải thích vì sao persistence của named volume không phải backup; vì sao tar raw PostgreSQL volume khi DB đang ghi không tự tạo backup nhất quán.
8. Thực hành stack PostgreSQL 17 + Python API với **named volume DB, bind uploads, bind config read-only, tmpfs**, file secret và healthcheck.
9. Tạo dấu mốc SQL và file upload, thử recreate để xem thứ gì còn, thứ gì mất; xuất bản dump logic `pg_dump` mà không lẫn lộn artifact local với offsite backup.
10. Lập runbook thay host/đổi project/restore thử nghiệm không xóa nhầm dữ liệu bằng `down -v`.

## 1. Kiểm kê đi trước backup

Câu hỏi “**phải sao lưu volume nào?**” thường quá hẹp. Một ứng dụng Compose có thể lưu PostgreSQL trong named volume, file upload qua bind mount, file object trong cloud bucket, message chưa xử lý tại managed queue và khóa mã hóa trong secret manager.

Chỉ sao lưu một named volume có thể tạo ra kết quả khôi phục **không sử dụng được**:

- DB có record `attachment_id=42` nhưng file hợp đồng gốc đã mất.
- File upload còn nhưng DB/schema/role không có nên ứng dụng không tìm thấy.
- Bản backup được mã hóa nhưng encryption key/KMS bị mất.
- Các order đã ghi DB được khôi phục nhưng event backlog ngoài Compose không còn, tạo lệch trạng thái giữa các hệ thống.
- Có dump local trên cùng ổ đĩa và cả dữ liệu lẫn dump mất khi host hỏng.
- Không ai biết account nào có quyền lấy bản sao từ nhà cung cấp và restore vào môi trường tách biệt.

**Kiểm kê dữ liệu** là quá trình xác định **nguồn sự thật, nơi lưu, owner và nhu cầu khôi phục** trước khi chọn kỹ thuật sao lưu. Đây là phần của module `DEVOPS_DOCKER_COMPOSE` kết hợp service, network, volume, biến môi trường, secrets, healthcheck và môi trường dev/test có thể tái tạo.

~~~mermaid
flowchart LR
    A["Service và luồng ghi dữ liệu"] --> B["Data inventory"]
    B --> C["Giữ hay tái tạo?"]
    C --> D["RPO / RTO / consistency"]
    D --> E["Backup strategy"]
    E --> F["Bản sao tách failure domain"]
    F --> G["Restore drill + đối chiếu nghiệp vụ"]
~~~

**Tệp backup được tạo thành công chưa phải bằng chứng có thể phục hồi.** Cần kiểm tra restore, dữ liệu nghiệp vụ, quyền truy cập và thời gian đạt mục tiêu.

## 2. Phân loại dữ liệu theo giá trị, không theo tên thư mục

| Dataset | Ví dụ | Phân loại ban đầu | Điều cần xác minh |
| --- | --- | --- | --- |
| Business records | Order, invoice, user data | **Cần giữ** | DB nào là source of truth? |
| User uploads | Ảnh, tài liệu, báo cáo | **Cần giữ** | Bind, volume hay object storage? |
| Configuration | Policy, Nginx config, migrations | Giữ/tái tạo qua Git/IaC | Runtime có sửa ngoài Git không? |
| Credentials / keys | DB password, signing key, KMS key | Phải **phục hồi khả năng truy cập** | Owner, rotation, escrow, không lưu raw value vào manifest |
| Durable queue/DLQ | Message chưa ack, job lỗi | Có thể rất quan trọng | Durability, retention, replay/idempotency |
| Cache | HTTP cache tái xây từ DB | Thường tái tạo | Chi phí/thời gian rebuild? |
| File tạm | Scratch, file giải nén | Thường bỏ được | Có chứa công việc chưa commit? |
| Logs/audit | Evidence, event history | Tùy mục tiêu và quy định | Retention, external sink, khả năng truy xuất |
| Image/artifact | Build và package | Tái tạo nếu source/registry còn | Digest, provenance, registry lifecycle |
| Metrics/traces | Observability data | Tùy sự cố/SLO | Có yêu cầu audit/incident retention? |

Đừng tự kết luận một thư mục tên `cache` là vô giá trị. Nó có thể chứa phiên làm việc chưa đồng bộ hoặc job chưa xử lý. Cũng đừng sao lưu vô thời hạn toàn bộ `/tmp` nếu dữ liệu chỉ là file dẫn xuất có thể tạo lại.

### Các câu hỏi dành cho business owner

1. Nếu dataset mất hoàn toàn, tổ chức có thể tái tạo từ nguồn khác không?
2. Tái tạo mất bao lâu và cần credentials/quota/bandwidth nào?
3. Có record nào đã được xác nhận với khách hàng hoặc bên thứ ba?
4. Ứng dụng ghi ở một nơi rồi đồng bộ sang nơi khác hay hai nơi đều có thể ghi?
5. Có dữ liệu nhạy cảm, yêu cầu retention/xóa hoặc phạm vi địa lý phải tuân thủ không?
6. Tốc độ thay đổi và khả năng kiểm tra lại dữ liệu thế nào?

Phân loại là quyết định **nghiệp vụ + kỹ thuật**. Output từ Compose parser chỉ mô tả mount, không thể tự trả lời những câu hỏi trên.

## 3. Bản đồ nơi dữ liệu có thể nằm

~~~mermaid
flowchart TD
    S["Service ghi data"] --> W{"Write target"}
    W --> V["Docker volume"]
    W --> B["Host bind mount"]
    W --> T["tmpfs"]
    W --> L["Container writable layer"]
    W --> X["External API/service"]
    V --> Q["Named / anonymous / external?"]
    B --> H["Host path / filesystem / ACL"]
    T --> E["Ephemeral, có state chưa commit không?"]
    L --> R["Di chuyển state cần giữ sang store bền"]
    X --> O["Provider / tenant / account / region / export"]
~~~

**Bốn điểm dễ bị bỏ sót:**

- Docker image có thể khai báo `VOLUME` và tạo anonymous volume dù Compose YAML không liệt kê rõ.
- Writable layer của container có thể chứa file bị mất khi recreate.
- Bind mount có **source path trên host chạy Engine**, không nhất thiết trên laptop có Docker CLI.
- Dữ liệu gửi tới cloud/SaaS qua SDK/HTTP/TCP **không xuất hiện** trong `volumes:` của Compose.

## 4. Named volume: logical key khác tên volume Docker thực

Ví dụ:

~~~yaml
services:
  db:
    image: postgres:17-alpine
    volumes:
      - pg_data:/var/lib/postgresql/data

volumes:
  pg_data: {}
~~~

- `pg_data` là tên logic trong Compose.
- `/var/lib/postgresql/data` là đường mount dữ liệu phù hợp với **PostgreSQL 17** trong lab; kiểm tra lại layout khi đổi major image.
- Docker Engine thường tạo resource với project prefix, ví dụ `inventory_data_lab_pg_data`.
- Container recreate với cùng volume giữ data; container restart **không phải** phép kiểm thử backup.
- `docker compose down` thường giữ named volume, nhưng `down -v` có thể xóa.

### Kiểm tra cả Compose model và runtime

~~~bash
docker context show
docker compose config
docker volume ls --filter "label=com.docker.compose.project=inventory_data_lab"
docker volume inspect inventory_data_lab_pg_data
~~~

`docker volume inspect` cho biết tên, driver, mountpoint và labels khi được hỗ trợ. Chú ý:

- `Mountpoint` ở Docker Desktop có thể nằm **trong VM**, không phải host path trực tiếp của laptop.
- Với remote Docker Engine, volume ở **remote host**.
- Non-local volume drivers có thể lưu dữ liệu tại backend khác.
- Không truy cập/xóa trực tiếp thư mục `/var/lib/docker/volumes` khi chưa hiểu driver/runtime.

### Named volume không phải bản sao phục hồi

Nếu volume và file dump cùng ổ đĩa của Docker host, host disk failure có thể phá **cả hai**. Cần bản sao ở failure domain khác, có encryption, retention và restore procedure.

### Volume có `name:` cố định

~~~yaml
volumes:
  pg_data:
    name: shared_postgres_data
~~~

Khi đặt tên Docker volume cố định, khả năng cô lập theo project name thay đổi. Hai Compose projects có thể trỏ cùng một volume. **Không chạy hai PostgreSQL server writers trên cùng data directory**: đó không phải replication hay HA. Inventory phải ghi **tên Docker volume thực và owner**, không chỉ logical key.

## 5. Anonymous volume và external volume

### 5.1. Anonymous volume

~~~yaml
services:
  worker:
    image: example/worker:lab
    volumes:
      - /var/lib/worker-state
~~~

Image là placeholder minh họa, không thuộc lab chạy được ở dưới. Docker có thể tạo anonymous volume với tên do Engine sinh. Khi container bị xóa/tạo lại trong một số workflow, volume cũ có thể không tự được reattach; `--renew-anon-volumes` còn chủ động thay anonymous volumes theo lệnh Compose hỗ trợ.

Nếu `/var/lib/worker-state` là dữ liệu quan trọng, cần đặt **named volume có ownership rõ** và quy trình sao lưu. Đừng dựa vào may mắn reattach container.

### 5.2. Dockerfile `VOLUME` có thể tạo mount mà Compose không khai báo

Một image có `VOLUME /path` có thể khiến Docker tạo anonymous volume nếu không có mount khác bao phủ đường đó. Vì vậy phải xem **runtime mounts**:

~~~bash
docker container inspect CONTAINER_ID --format '{{json .Mounts}}'
~~~

Không suy rằng mọi mount thật đều được nhìn thấy chỉ bằng file YAML.

### 5.3. External volume

~~~yaml
volumes:
  shared_assets:
    external: true
    name: approved_shared_assets
~~~

External volume đã tồn tại và do một owner bên ngoài Compose project quản lý. Compose không mặc định tạo hoặc xóa nó trong lifecycle của project; `down -v` không được kỳ vọng xóa external volumes. Nhưng owner/automation khác **có thể** xóa nó.

Inventory cần ghi external volume name, driver, vị trí thực, danh sách writers, backup owner, retention và quyền restore. Nếu nhiều service ghi chung, phải có chiến lược consistency.

## 6. Bind mount: kiểm cả source path và target

~~~yaml
services:
  api:
    volumes:
      - type: bind
        source: ./uploads
        target: /srv/uploads
        read_only: false
        bind:
          create_host_path: false
~~~

| Trường | Cần xác minh |
| --- | --- |
| `source` | Đường dẫn host **đã resolve** theo Compose, filesystem và owner |
| `target` | Ứng dụng thực tế đọc/ghi ở đâu trong container |
| `read_only` | Container được ghi hay chỉ đọc |
| `bind.create_host_path` | Có tránh tạo nhầm thư mục source khi sai path không |
| UID/GID/ACL | Process container và user host nào được phép sửa |
| Concurrent writers | Ngoài API còn container/host process nào ghi không |
| Backup workflow | Snapshot/copy cần quiesce hoặc kiểm consistency? |

### Bind file khác bind directory

~~~yaml
volumes:
  - ./config/app.json:/etc/inventory/app.json:ro
  - ./uploads:/srv/uploads:rw
~~~

- `app.json` có thể được tái tạo từ Git/IaC nếu phiên bản thực được ghi nhận.
- `uploads` chứa file do người dùng tạo và có thể là nguồn sự thật.
- Cả hai là bind mount nhưng **không có cùng data retention và backup policy**.

### Quyền và path trên hệ điều hành

Trên Linux, UID/GID, group và ACL quyết định quyền; với SELinux cần xét labels/policy. Docker Desktop/WSL có cơ chế chia sẻ file và mapping quyền khác. **Không sửa hàng loạt thành `chmod -R 777`** chỉ để một container ghi được.

Với remote Docker context, source path thuộc filesystem khả dụng cho Docker daemon/runtime ở **remote Engine**, không phải thư mục local của laptop. Đó là lý do inventory có cột `engine_host`/`filesystem`.

### Merge nhiều Compose files

Khi có nhiều `-f`, đường dẫn tương đối/merge theo quy tắc Compose và project directory. Hãy đọc `docker compose ... config` sau interpolation, sau đó đối chiếu `docker inspect .Mounts.Source` để không backup nhầm folder trông “cùng tên”.

## 7. tmpfs và writable container layer không phải persistence

### 7.1. tmpfs

~~~yaml
services:
  api:
    tmpfs:
      - /tmp
~~~

Dữ liệu ở tmpfs được thiết kế cho thời gian sống ngắn và không giữ qua container recreate. Nếu người dùng đưa một file chưa commit vào `/tmp` rồi nghĩ “đã lưu”, đó là lỗi thiết kế ứng dụng.

### 7.2. Writable layer

Nếu API ghi `/app/state.json` mà không có mount bao phủ, file có thể tồn tại qua restart của cùng container nhưng mất khi container bị remove/recreate. **Đừng coi restart pass là persistence test.**

### 7.3. Cache có thể trở thành state quan trọng

| Trường hợp | Quyết định khuyến nghị |
| --- | --- |
| CDN cache có thể tái tạo từ DB/object store | Không cần backup riêng nếu rebuild chấp nhận được |
| Temp image resize có bản gốc đầy đủ | Có thể bỏ nếu pipeline tái tạo được |
| Queue in-memory chứa task chưa commit | Cần bảo vệ theo durability/ack semantics |
| Session trong Redis chỉ có một nguồn | Cần policy persistence/restore hoặc thiết kế khác |
| Build cache của CI | Thường bỏ được, tùy chi phí khởi tạo |
| Audit log phục vụ pháp lý | Có retention/bảo vệ riêng, không gọi là “log tạm” |

Inventory phải có chủ sở hữu xác nhận dữ liệu nào **có thể tạo lại** và từ nguồn nào.

## 8. Secrets và configs: phục hồi quyền truy cập mà không ghi giá trị bí mật

~~~yaml
services:
  db:
    environment:
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

Inventory nên lưu:

~~~text
secret_id: db_password
consumer: db và backup client được cấp quyền
source: secret provider/đường dẫn nguồn được quản lý
owner: database/platform
recovery: cấp lại quyền, rotate, audit
~~~

**Không ghi password/key raw** vào inventory, spreadsheet dùng chung hoặc CI logs. KMS/encryption key có thể quan trọng ngang backup data: không có key thì bản sao mã hóa có thể không đọc được.

`POSTGRES_PASSWORD_FILE` chỉ chứa **đường dẫn tới file**, không có nghĩa password đã được backup. Với PostgreSQL Official Image, password từ file được dùng trong **lần init cluster đầu**; thay file sau khi volume đã có cluster không tự đổi password DB role.

File config read-only có thể tái tạo qua Git/IaC, nhưng vẫn cần version/commit/digest, môi trường, owner và dữ liệu cấu hình nào nằm ngoài repo. Không quên certificate private key, registry credentials, external IdP apps và secret manager policies.

## 9. Dịch vụ bên ngoài Compose: phần dễ bỏ sót nhất

Một service có thể không có writable volume nhưng vẫn lưu dữ liệu ở:

- Managed PostgreSQL/MySQL, cloud database.
- Object storage bucket, cloud file shares, CDN origin.
- Durable message broker, Kafka topic, dead-letter queue.
- Identity provider, customer management SaaS, payment/reporting service.
- Monitoring/logging SaaS có audit/history.
- Secret manager/KMS, DNS provider, certificate manager, registry/artifact repository.
- Search/analytics service hoặc workflow engine.

**Danh sách `docker volume ls` không cho bạn biết những dữ liệu này.** Cần xem kiến trúc, các endpoint/secret references được quản lý, SDK integration và phỏng vấn owner. Không giả định mỗi biến `S3_BUCKET` là một bucket thật khi chưa được xác minh.

### Shared-responsibility questions

| Câu hỏi | Vì sao quan trọng |
| --- | --- |
| Provider/tenant/account/region nào? | Xác định data residency, ownership và DR |
| Data nào là authoritative? | Không restore từ bản replica lỗi thời |
| Provider có backup gì, retention ra sao? | Backup nội bộ của provider có thể không cho customer tự restore |
| Ai có quyền export và restore? | Chuẩn bị trước incident |
| Có point-in-time restore không? | Phục hồi xóa nhầm/ransomware |
| Encryption/KMS key ở đâu? | Khả năng giải mã |
| Versioning/replication có lan truyền delete không? | Replication không luôn là backup |
| Snapshot có cross-account/region không? | Giảm shared failure domain |
| API quota/export format/chi phí? | Tính RTO thực tế |
| Có restore drill và checksum/assertions chưa? | Không tin đơn thuần vào nhãn “backup enabled” |

### Managed DB

Ghi cluster ID, engine version, backup/PITR configuration, encryption key reference, account/region, roles, schema migrations và thời gian thực tế thử restore vào instance riêng.

### Object storage

Ghi bucket/prefix, versioning, lifecycle, access owner, replication policy, checksum/object versions và khả năng xuất/khôi phục. **Versioning/replication hữu ích nhưng không tự bằng immutable independent backup**; xóa nhầm có thể lan theo chính sách.

### Queue và event stream

Ghi durability, retention, ack/commit offset, DLQ, schema registry, khả năng replay và idempotency. Không “backup” queue bằng cách tar một Docker volume nếu broker ngoài hệ thống có API/protocol phục hồi riêng.

### SaaS/third-party data

Phân biệt dữ liệu tổ chức sở hữu, dữ liệu chỉ được truy cập theo hợp đồng, metadata integration và quyền export hợp lệ. Inventory không được trở thành nơi phát tán PII hoặc credentials.

## 10. RPO, RTO và mức nhất quán cần được xác nhận

### RPO (Recovery Point Objective)

RPO là **mức mất dữ liệu theo thời gian tối đa được chấp nhận** cho một failure scenario. Ví dụ RPO 15 phút nghĩa là thiết kế phục hồi cần nhắm mức mất tối đa 15 phút; không thể chỉ nói “backup mỗi ngày” rồi coi như đạt.

### RTO (Recovery Time Objective)

RTO là **thời gian tối đa mục tiêu để khôi phục dịch vụ/chức năng** sau sự cố. Nó bao gồm tìm artifact, giải mã, dựng network/host, restore DB/files, cấp credentials, kiểm thử và mở traffic an toàn. Giải nén mất 10 phút không đồng nghĩa RTO 10 phút.

### Consistency

| Loại bản sao | Mức bảo đảm/cảnh báo |
| --- | --- |
| Copy file từng chiếc khi app đang ghi | Có thể copy file dở hoặc không cùng logical point |
| Crash-consistent filesystem snapshot | Giống trạng thái sau mất điện; không tự application-consistent |
| PostgreSQL `pg_dump` | Logical snapshot nhất quán trong phạm vi database theo công cụ |
| PostgreSQL physical backup + WAL | Có thể phục hồi vật lý/PITR nếu theo đúng quy trình |
| Cross-system checkpoint | Cần DB/file/object version mapping và reconciliation |

Không gọi một bản `tar` raw PostgreSQL data directory đang live là **backup nhất quán** chỉ vì tar trả exit code 0. Cần dùng cơ chế PostgreSQL hỗ trợ hoặc snapshot được phối hợp đúng.

### RPO/RTO là mục tiêu do owner duyệt

Đừng tự gán các con số trong ví dụ thành SLO thực. Mỗi dataset/môi trường có thể có retention, point-in-time recovery và thời gian khôi phục khác nhau.

## 11. Data inventory manifest: các trường nên có

| Trường | Ví dụ minh họa |
| --- | --- |
| `dataset_id` | `orders-db` |
| `business_owner` / `technical_owner` | `order-team` / `db-platform` |
| `environment` | `prod` |
| `storage_type` | `named-volume`, `bind`, `external-managed-db` |
| `logical_location` | `db:/var/lib/postgresql/data` |
| `actual_location` | `inventory_data_lab_pg_data` |
| `engine_or_provider` | `engine-01 / provider account + region` |
| `writers/readers` | `db`, `api`, import worker |
| `source_of_truth` | Primary DB / object store / derived |
| `data_classification` | Business, PII, public, ephemeral |
| `consistency_method` | `pg_dump`/PITR/quiesce/snapshot |
| `backup_owner` | Platform team |
| `backup_destination` | Encrypted off-host copy |
| `RPO/RTO` | Owner-approved targets |
| `retention` | Theo policy và legal requirements |
| `key_reference` | KMS/secret ID, **không có value** |
| `restore_proof` | Drill timestamp, ID và status |
| `dependency_order` | DB → API → ingress |

### Ma trận minh họa cho bài lab

| Dataset | Physical store | Giữ hay tái tạo? | Ghi chú |
| --- | --- | --- | --- |
| `postgres-primary` | Named volume `pg_data` | **Giữ** | SQL/physical backup theo database |
| `user-uploads` | Bind `./uploads` | **Giữ** | Phối hợp DB references nếu có |
| `app-config` | Read-only bind `./config/app.json` | Tái tạo từ source đã versioned | Ghi commit/version |
| `api-scratch` | tmpfs `/tmp` | Tái tạo | Không được là state độc nhất |
| `db-password` | File-backed secret | Giữ bằng secret provider + rotation | Không ghi raw password |
| `external-object-store` | Bucket **nếu app thật có dùng** | Cần provider owner xác nhận | Không được tự coi lab đã backup cloud |

**Không lưu dữ liệu nhạy cảm trực tiếp trong manifest.** Dùng resource IDs/references với quyền truy cập phù hợp và để raw secret tại secret provider.

## 12. Quy trình kiểm kê thực tế theo sáu bước

### Bước 1 — Chốt ranh giới môi trường

Ghi Docker context, Compose project name, danh sách file `-f`, profiles, image version/digest, tên service, nơi chạy Engine và owner. Đừng sửa production khi bạn đang tưởng là dev.

### Bước 2 — Xem model cuối

~~~bash
docker context show
docker compose version
docker compose config --quiet
docker compose config --format json
~~~

`config` xử lý interpolation và merge; nó là bằng chứng cấu hình dự kiến, **không phải runtime data location**. Không đưa full JSON lên CI artifact công khai vì có thể chứa env/host paths nhạy cảm.

### Bước 3 — Xem resources trong project

~~~bash
docker compose ps -a
docker compose ps -q
docker volume ls --filter "label=com.docker.compose.project=inventory_data_lab"
docker network ls --filter "label=com.docker.compose.project=inventory_data_lab"
~~~

External volume và bind host folder có thể không xuất hiện trong volume label filter. Không kết luận “không có data” từ bộ lọc rỗng.

### Bước 4 — Inspect runtime mounts

Bash:

~~~bash
DB_CID="$(docker compose ps -q db)"
API_CID="$(docker compose ps -q api)"
docker container inspect "$DB_CID" --format '{{json .Mounts}}'
docker container inspect "$API_CID" --format '{{json .Mounts}}'
~~~

PowerShell:

~~~powershell
$dbCid = docker compose ps -q db
$apiCid = docker compose ps -q api
docker container inspect $dbCid --format '{{json .Mounts}}'
docker container inspect $apiCid --format '{{json .Mounts}}'
~~~

Đối chiếu `Type`, `Name`, `Source`, `Destination`, `RW` và driver. Với tmpfs, tùy Engine có thể cần xem thêm `.HostConfig.Tmpfs`. Các ID container có thể đổi sau recreate; lấy mới từ `ps -q`.

### Bước 5 — Đi tìm dữ liệu ngoài mounts

Hỏi app owner về writable layer, files trong `/tmp`, scheduled jobs, SaaS/API/managed databases, bucket, DLQ, search index, registry, config/IdP/secrets. Kiểm writers ngoài Compose và những hệ thống sync hai chiều.

### Bước 6 — Xác nhận owner và mục tiêu phục hồi

Một danh sách mount tự động **chưa phải** bản inventory hoàn tất nếu thiếu business meaning, owner, RPO/RTO, backup/restore test và quyền truy cập. Nhận xác nhận người chịu trách nhiệm và cập nhật khi thay release.

## 13. Lab: PostgreSQL named volume, uploads bind, config read-only và tmpfs

Lab tạo các loại datastore có **vòng đời khác nhau** để đối chiếu với inventory. Không kết nối tới bucket/SaaS thật; external systems sẽ được lập register và giao owner xác minh, chứ không giả định “đã backup cloud” khi chỉ chạy Docker.

| Service | Dataset | Nơi lưu | Bài học |
| --- | --- | --- | --- |
| `db` | PostgreSQL 17 | Named volume `pg_data` | Dữ liệu DB còn sau recreate |
| `api` | File upload text | Bind `./uploads:/srv/uploads` | Host path cần backup riêng |
| `api` | `app.json` | Bind read-only | Config có thể tái tạo từ source |
| `api` | Scratch marker | tmpfs `/tmp` | Không tồn tại sau recreate |
| `db-client` | SQL marker | Ghi qua network `db:5432` | Xác minh DB thật sự có record |
| `pg-backup` | Logical dump | Bind `./backups:/backup` | Dump local **chưa phải backup offsite** |

### 13.1. Cấu trúc thư mục

~~~text
inventory-lab/
├── compose.yaml
├── .gitignore
├── api/
│   ├── Dockerfile
│   ├── .dockerignore
│   └── app.py
├── config/
│   └── app.json
├── uploads/
├── backups/
├── scripts/
│   └── inventory_model.py
└── secrets/
    └── db_password.txt
~~~

### 13.2. Chuẩn bị trên Bash/Zsh

~~~bash
mkdir -p inventory-lab/api inventory-lab/config
mkdir -p inventory-lab/uploads inventory-lab/backups
mkdir -p inventory-lab/scripts inventory-lab/secrets
cd inventory-lab

umask 077
printf '%s' 'lab-only-change-this-password' > secrets/db_password.txt

# Chỉ trong lab file-backed secret: directory 0700, file 0644.
chmod 0700 secrets
chmod 0644 secrets/db_password.txt

# Linux native: API có thể ghi thư mục uploads của host user.
export APP_UID="$(id -u)"
export APP_GID="$(id -g)"
~~~

Tại sao file secret lại là `0644` trong demo? Docker Compose local có thể mount secret từ file host; nếu process đọc secret là non-root với UID khác owner của file `0600`, có thể bị `Permission denied`. Folder host `0700` bảo vệ khả năng traverse nguồn theo DAC, nhưng file `0644` **không phải chính sách production tốt nhất** vì khi mount vào container, những UID khác có thể đọc được. Sản phẩm thật cần secret provider hoặc group/ACL/UID mapping có kiểm chứng.

### 13.3. Chuẩn bị bằng Windows PowerShell

~~~powershell
New-Item -ItemType Directory -Force inventory-lab\api | Out-Null
New-Item -ItemType Directory -Force inventory-lab\config | Out-Null
New-Item -ItemType Directory -Force inventory-lab\uploads | Out-Null
New-Item -ItemType Directory -Force inventory-lab\backups | Out-Null
New-Item -ItemType Directory -Force inventory-lab\scripts | Out-Null
New-Item -ItemType Directory -Force inventory-lab\secrets | Out-Null
Set-Location inventory-lab

[System.IO.File]::WriteAllText(
  (Join-Path (Get-Location) 'secrets/db_password.txt'),
  'lab-only-change-this-password',
  (New-Object System.Text.UTF8Encoding($false))
)

$env:APP_UID = '1000'
$env:APP_GID = '1000'
~~~

Windows và Docker Desktop có NTFS ACL/file-sharing semantics khác Linux native. Nếu không ghi được uploads, kiểm tra quyền trong container và trên host, không nới `Everyone:FullControl` cho dữ liệu thật.

Tệp `.gitignore`:

~~~gitignore
secrets/
uploads/
backups/
.env
__pycache__/
*.pyc
~~~

Tệp `config/app.json`:

~~~json
{
  "application": "inventory-demo",
  "retentionHint": "lab-only",
  "uploadFormat": "UTF-8 text"
}
~~~

Config không có credential, có thể lưu trong Git như một phần build/release artifact. Không commit dữ liệu upload hoặc database dump thật.

### 13.4. API Dockerfile và .dockerignore

`api/Dockerfile`:

~~~dockerfile
FROM python:3.12-alpine

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app
RUN mkdir -p /etc/inventory
COPY app.py /app/app.py

USER 10001:10001
EXPOSE 8000

CMD ["python", "-u", "/app/app.py"]
~~~

`api/.dockerignore`:

~~~dockerignore
.git
.env
secrets/
uploads/
backups/
__pycache__/
*.pyc
~~~

Image chạy non-root theo mặc định, còn Compose cho phép override `user` runtime bằng `APP_UID`/`APP_GID` để phù hợp bind host folder ở Linux. Không đưa file dữ liệu hoặc secret vào image.

### 13.5. Python API `api/app.py`

~~~python
import json
import os
import re
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

UPLOADS = Path("/srv/uploads")
CONFIG = json.loads(Path("/etc/inventory/app.json").read_text("utf-8"))
SCRATCH = Path("/tmp/inventory-scratch.txt")
DB_HOST = os.getenv("DB_HOST", "db")
DB_PORT = int(os.getenv("DB_PORT", "5432"))


def safe_name(raw):
    name = unquote(raw)
    if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}", name):
        return name
    return None


def db_tcp_ready():
    try:
        with socket.create_connection((DB_HOST, DB_PORT), timeout=1.5):
            return True
    except OSError:
        return False


class Handler(BaseHTTPRequestHandler):
    def reply(self, code, payload):
        raw = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == "/live":
            return self.reply(200, {"live": True})
        if path == "/ready":
            db_ok = db_tcp_ready()
            writable = os.access(UPLOADS, os.W_OK)
            return self.reply(
                200 if db_ok and writable else 503,
                {"ready": db_ok and writable,
                 "dbTcpReachable": db_ok,
                 "uploadsWritable": writable},
            )
        if path == "/status":
            files = sorted(p.name for p in UPLOADS.iterdir() if p.is_file())
            return self.reply(
                200,
                {"configName": CONFIG.get("application"),
                 "uploads": files,
                 "scratchExists": SCRATCH.exists()},
            )
        if path.startswith("/files/"):
            name = safe_name(path[len("/files/"):])
            if name is None:
                return self.reply(400, {"error": "bad filename"})
            target = UPLOADS / name
            if not target.is_file():
                return self.reply(404, {"error": "missing"})
            return self.reply(
                200, {"name": name, "content": target.read_text("utf-8")}
            )
        return self.reply(404, {"error": "not found"})

    def do_POST(self):
        path = urlsplit(self.path).path
        if path == "/scratch":
            SCRATCH.write_text("temporary marker", encoding="utf-8")
            return self.reply(200, {"scratchCreated": True})
        if not path.startswith("/files/"):
            return self.reply(404, {"error": "not found"})
        name = safe_name(path[len("/files/"):])
        if name is None:
            return self.reply(400, {"error": "bad filename"})
        try:
            length = int(self.headers.get("Content-Length", "-1"))
        except ValueError:
            length = -1
        if length < 0 or length > 65536:
            return self.reply(413, {"error": "size not allowed"})
        data = self.rfile.read(length)
        try:
            data.decode("utf-8")
        except UnicodeDecodeError:
            return self.reply(400, {"error": "UTF-8 text only"})
        (UPLOADS / name).write_bytes(data)
        return self.reply(201, {"stored": name, "bytes": length})


if __name__ == "__main__":
    print("Inventory lab API listening on 0.0.0.0:8000", flush=True)
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

Đây là API **chỉ dùng local demo**: chưa có auth, TLS, antivirus, quota thực tế, atomic uploads, symlink defense, multi-tenant isolation hay audit. Nó thử TCP PostgreSQL trong readiness nhưng **không dùng SQL driver**; SQL được kiểm bằng `db-client`. Vì vậy `/ready` không chứng minh credential/schema đã đúng.

### 13.6. File `compose.yaml` hoàn chỉnh

~~~yaml
name: inventory_data_lab

services:
  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_USER: app
      POSTGRES_DB: appdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - pg_data:/var/lib/postgresql/data
    networks:
      - backend
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -h 127.0.0.1 -U app -d appdb"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 20s

  api:
    build:
      context: ./api
      dockerfile: Dockerfile
    image: inventory-api:dev
    user: "${APP_UID:-1000}:${APP_GID:-1000}"
    read_only: true
    environment:
      DB_HOST: db
      DB_PORT: "5432"
    ports:
      - "127.0.0.1:${APP_PORT:-8091}:8000"
    volumes:
      - type: bind
        source: ./uploads
        target: /srv/uploads
        read_only: false
        bind:
          create_host_path: false
      - type: bind
        source: ./config/app.json
        target: /etc/inventory/app.json
        read_only: true
        bind:
          create_host_path: false
    tmpfs:
      - /tmp
    networks:
      - frontend
      - backend
    depends_on:
      db:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/ready', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 10s

  db-client:
    profiles: ["tools"]
    image: postgres:17-alpine
    restart: "no"
    entrypoint: ["/bin/sh", "-ec"]
    command:
      - |
        export PGPASSWORD="$$(cat /run/secrets/db_password)"
        psql -X -v ON_ERROR_STOP=1 -h db -U app -d appdb \
          -c "CREATE TABLE IF NOT EXISTS inventory_marker (name text PRIMARY KEY, value text NOT NULL);"
        psql -X -v ON_ERROR_STOP=1 -h db -U app -d appdb \
          -c "INSERT INTO inventory_marker (name,value) VALUES ('backup-lab','retained') ON CONFLICT (name) DO UPDATE SET value=EXCLUDED.value;"
        result="$$(psql -X -At -v ON_ERROR_STOP=1 -h db -U app -d appdb \
          -c "SELECT value FROM inventory_marker WHERE name='backup-lab';")"
        test "$$result" = "retained"
        echo "PASS database marker retained"
    secrets:
      - db_password
    networks:
      - backend
    depends_on:
      db:
        condition: service_healthy

  pg-backup:
    profiles: ["tools"]
    image: postgres:17-alpine
    user: "${APP_UID:-1000}:${APP_GID:-1000}"
    restart: "no"
    entrypoint: ["/bin/sh", "-ec"]
    command:
      - |
        umask 077
        export PGPASSWORD="$$(cat /run/secrets/db_password)"
        pg_dump -h db -U app -d appdb -Fc -f /backup/appdb-lab.dump
        test -s /backup/appdb-lab.dump
        echo "PASS pg_dump artifact created"
    volumes:
      - type: bind
        source: ./backups
        target: /backup
        read_only: false
        bind:
          create_host_path: false
    secrets:
      - db_password
    networks:
      - backend
    depends_on:
      db:
        condition: service_healthy

networks:
  frontend: {}
  backend:
    internal: true

volumes:
  pg_data: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

### 13.7. Giải thích cấu hình

- `db` dùng named volume ở target phù hợp với PostgreSQL 17. Không scale DB bằng cách cho nhiều PostgreSQL writers chung data directory.
- `api` có **hai network**: `frontend` dùng cho host published port và `backend` để thử DB TCP. DB chỉ ở `backend`.
- `./uploads` là bind directory **writable**, trong khi `./config/app.json` là bind file **read-only**.
- `tmpfs: /tmp` không giữ file qua recreate.
- `pg-backup` có thêm bind `./backups`, **không được mặc định chạy** trong `up -d` do profile `tools`.
- Secret DB chỉ cấp cho DB/tool cần dùng; không in password ra terminal.
- `backend.internal: true` không thay PostgreSQL auth hoặc firewall giữa các peer cùng network.
- Docker healthcheck và `depends_on.condition: service_healthy` giúp lab đợi DB/API, nhưng test SQL vẫn cần thiết.

## 14. Tạo bản ghi và kiểm tra đúng nguồn lưu

### 14.1. Build, chạy core

~~~bash
docker context show
docker compose version
docker compose config --quiet
docker compose build api
docker compose up -d --wait --wait-timeout 90 db api
docker compose ps -a
~~~

Với Compose plugin cũ không hỗ trợ `--wait`, dùng `up -d` rồi polling `/ready` có deadline và xem DB health/logs. Nếu `uploadsWritable=false`, kiểm:

~~~bash
docker compose exec api id
docker compose exec api ls -ld /srv/uploads
~~~

Khắc phục owner/ACL theo platform, không `chmod 777` cho dữ liệu thật.

### 14.2. Ghi upload vào bind

Bash:

~~~bash
curl -fsS -X POST --data-binary 'business-file-proof' \
  http://127.0.0.1:8091/files/order-001.txt
curl -fsS http://127.0.0.1:8091/files/order-001.txt
ls -l uploads
~~~

PowerShell:

~~~powershell
Invoke-RestMethod -Method Post `
  -Uri http://127.0.0.1:8091/files/order-001.txt `
  -Body 'business-file-proof' `
  -ContentType 'text/plain; charset=utf-8'

Invoke-RestMethod http://127.0.0.1:8091/files/order-001.txt
Get-ChildItem .\uploads
~~~

JSON kỳ vọng:

~~~json
{"name":"order-001.txt","content":"business-file-proof"}
~~~

Dữ liệu xuất hiện ở host folder `uploads/`: đó là **bind source**, không phải file chỉ nằm trong writable layer.

### 14.3. Tạo SQL marker qua PostgreSQL client có secret

~~~bash
docker compose --profile tools run --rm --no-deps db-client
~~~

Kỳ vọng:

~~~text
PASS database marker retained
~~~

`db-client` thực hiện SQL qua `db:5432` và kiểm kết quả, không chỉ probe TCP. `--no-deps` đúng vì DB đã được start/wait trước.

### 14.4. Tạo dữ liệu tạm trong tmpfs

~~~bash
curl -fsS -X POST http://127.0.0.1:8091/scratch
curl -fsS http://127.0.0.1:8091/status
~~~

Kỳ vọng `scratchExists=true`.

## 15. Đối chiếu Compose model với mounts và volume thật

### 15.1. Tên volume thực

~~~bash
docker volume ls --filter "label=com.docker.compose.project=inventory_data_lab"
docker volume inspect inventory_data_lab_pg_data
~~~

Tên `inventory_data_lab_pg_data` là ví dụ khi dùng project mặc định. Nếu dùng `-p` hoặc Compose volume `name`, phải lấy **tên thật** từ Docker.

### 15.2. Inspect mount của DB

Bash:

~~~bash
DB_CID="$(docker compose ps -q db)"
docker container inspect "$DB_CID" --format '{{json .Mounts}}'
~~~

PowerShell:

~~~powershell
$dbCid = docker compose ps -q db
docker container inspect $dbCid --format '{{json .Mounts}}'
~~~

Tìm `Type=volume`, `Name`, `Destination=/var/lib/postgresql/data`; secret mount tại `/run/secrets/db_password`. Không xem nội dung secret.

### 15.3. Inspect mounts của API và tmpfs

Bash:

~~~bash
API_CID="$(docker compose ps -q api)"
docker container inspect "$API_CID" --format '{{json .Mounts}}'
docker container inspect "$API_CID" --format '{{json .HostConfig.Tmpfs}}'
~~~

PowerShell:

~~~powershell
$apiCid = docker compose ps -q api
docker container inspect $apiCid --format '{{json .Mounts}}'
docker container inspect $apiCid --format '{{json .HostConfig.Tmpfs}}'
~~~

Kỳ vọng các mục chính:

~~~text
bind source = <absolute host path>/uploads
bind target = /srv/uploads
RW = true

bind source = <absolute host path>/config/app.json
bind target = /etc/inventory/app.json
RW = false

tmpfs target = /tmp
~~~

Một số phiên bản Engine biểu diễn tmpfs trong `.Mounts` hoặc trường cấu hình khác; kiểm cả hai. Không hardcode source path của laptop nếu Engine là remote/VM.

### 15.4. Quyền và filesystem host

Linux:

~~~bash
stat -c '%a %u:%g %n' uploads config/app.json
~~~

macOS:

~~~bash
stat -f '%Sp %Su:%Sg %N' uploads config/app.json
~~~

Windows PowerShell:

~~~powershell
Get-Item .\uploads, .\config\app.json | Select-Object FullName, Attributes
icacls .\uploads
~~~

Inventory phải ghi owner, filesystem và quyền snapshot/restore ở **host thực sự chứa dữ liệu**.

## 16. Bóc tách metadata bằng script, sau đó vẫn phải review thủ công

### 16.1. File `scripts/inventory_model.py`

~~~python
#!/usr/bin/env python3
"""Read resolved Compose JSON on stdin; never print secret values."""
import json
import sys

try:
    model = json.load(sys.stdin)
except (ValueError, OSError) as exc:
    print(f"ERROR invalid JSON: {exc}", file=sys.stderr)
    sys.exit(2)

services = model.get("services")
if not isinstance(services, dict):
    print("ERROR services mapping missing", file=sys.stderr)
    sys.exit(2)

print("SERVICE | TYPE | SOURCE/KEY | TARGET | ACCESS")

for name, cfg in sorted(services.items()):
    for m in cfg.get("volumes") or []:
        if isinstance(m, dict):
            kind = m.get("type", "unknown")
            source = m.get("source", "")
            target = m.get("target", "")
            access = "RO" if m.get("read_only", False) else "RW"
        else:
            kind = "unnormalized"
            source, target, access = str(m), "review", "review"
        print(f"{name} | {kind} | {source} | {target} | {access}")

    for m in cfg.get("tmpfs") or []:
        target = m.get("target", "") if isinstance(m, dict) else str(m)
        print(f"{name} | tmpfs | - | {target} | ephemeral")

    for s in cfg.get("secrets") or []:
        key = s if isinstance(s, str) else s.get("source", "")
        print(f"{name} | secret | {key} | /run/secrets | scoped")

for key, cfg in sorted((model.get("volumes") or {}).items()):
    cfg = cfg or {}
    print(
        f"VOLUME | {key} | external={bool(cfg.get('external'))} | "
        f"name={cfg.get('name', 'project-scoped')}"
    )

print("MANUAL REVIEW REQUIRED: external stores and business ownership.")
~~~

### 16.2. Chạy từ host

Bash/Zsh:

~~~bash
set -o pipefail
docker compose config --format json | python3 scripts/inventory_model.py
~~~

PowerShell:

~~~powershell
docker compose config --format json | py -3 scripts/inventory_model.py
if ($LASTEXITCODE -ne 0) {
    throw "Inventory parser failed"
}
~~~

Trong CI PowerShell 5.1, phải xác minh **cả producer và consumer exit codes** của native pipeline. Không gửi bản đầy đủ lên log công khai khi có paths/env nhạy cảm.

Script có thể nhận diện `pg_data`, source bind và tên secrets **trong model** nhưng không biết:
- Dữ liệu có phải PII/business record không.
- App đang gọi managed DB, object storage hoặc SaaS nào.
- Dữ liệu trong writable layer/anonymous volume do image tạo.
- Backup có nhất quán, được mã hóa hoặc restore được không.
- Ai được phép truy cập provider/key.

Vì vậy luôn kết hợp **runtime inspect + owner interview + external dependency register**.

## 17. Recreate để chứng minh data gì còn, data gì mất

Chỉ làm trên project lab riêng; không chạy với database production đang có người dùng.

### 17.1. Ghi baseline

~~~bash
curl -fsS http://127.0.0.1:8091/status
curl -fsS http://127.0.0.1:8091/files/order-001.txt
docker compose exec -T db psql -U app -d appdb -At \
  -c "SELECT value FROM inventory_marker WHERE name='backup-lab';"
~~~

Kỳ vọng: upload có text `business-file-proof`, DB marker `retained`, scratch `true`.

### 17.2. Recreate API

~~~bash
docker compose up -d --force-recreate api
docker compose ps -a
curl -fsS http://127.0.0.1:8091/status
curl -fsS http://127.0.0.1:8091/files/order-001.txt
~~~

Kỳ vọng: file upload và config vẫn còn do bind host; `scratchExists=false` do tmpfs là ephemeral.

### 17.3. Recreate DB

~~~bash
docker compose up -d --force-recreate db
docker compose up -d --wait --wait-timeout 90 db api
docker compose exec -T db psql -U app -d appdb -At \
  -c "SELECT value FROM inventory_marker WHERE name='backup-lab';"
~~~

Kỳ vọng `retained` vì named volume `pg_data` tái gắn đúng. **Đây là persistence test, không phải disaster recovery test.**

### 17.4. Bẫy đổi project name

~~~bash
docker compose -p inventory_other_project up -d
~~~

Compose có thể tạo named volume khác theo project name. DB mới có thể trống dù volume cũ chưa bị xóa. Đối chiếu `docker volume ls`, `.Mounts.Name` và owner trước khi kết luận mất dữ liệu.

### 17.5. `down` khác `down -v`

~~~bash
docker compose down
~~~

Thường xóa containers và networks project, **giữ named volumes** và bind source trên host.

~~~bash
docker compose down -v
~~~

Có thể xóa named volumes khai báo và anonymous volumes liên quan tới container trong phạm vi project; external volumes theo Compose semantics không bị xóa. Lệnh này **không xóa bind source files trên host** chỉ vì có mount, nhưng cũng không tạo backup cho chúng. Không dùng `down -v` như một cách sửa lỗi DNS, ports hoặc healthcheck.

## 18. Logical PostgreSQL backup, checksum và restore test

### 18.1. Xuất một dump local

~~~bash
docker compose --profile tools run --rm --no-deps pg-backup
~~~

Kỳ vọng `PASS pg_dump artifact created`; artifact nằm tại `./backups/appdb-lab.dump`.

`pg_dump -Fc` tạo **logical backup** dạng custom format của một database, với snapshot consistency theo cơ chế PostgreSQL. Nó không tự bao gồm cluster-wide roles, global configs, WAL archive hoặc uploads. Nếu cần cluster globals, bổ sung quy trình như `pg_dumpall --globals-only`. Nếu cần PITR, cần physical base backup + WAL archive/recovery được kiểm chứng.

### 18.2. Kiểm artifact

Bash:

~~~bash
ls -lh backups/appdb-lab.dump
~~~

PowerShell:

~~~powershell
Get-Item .\backups\appdb-lab.dump | Select-Object FullName, Length
~~~

**PowerShell 5.1 binary redirection warning:** Đừng viết `pg_dump -Fc > dump` từ native stdout bằng PowerShell 5.1 nếu chưa kiểm chứng binary-safe. Lab dùng `pg_dump -f /backup/appdb-lab.dump` ghi trực tiếp qua bind mount.

File trên `./backups` vẫn ở cùng host với named volume/uploads. Nếu host disk chết, **cả nguồn và dump có thể mất cùng lúc**; cần bản sao off-host, encryption, retention, permissions và kiểm checksum sau copy.

### 18.3. Vì sao raw tar live PGDATA không đủ?

~~~bash
# KHÔNG gọi đây là backup PostgreSQL nhất quán khi DB đang ghi:
tar -czf unsafe-data.tar.gz /var/lib/docker/volumes/.../_data
~~~

Files của PostgreSQL có thể thay đổi trong lúc tar đọc, khiến WAL/control/data không cùng snapshot hợp lệ. Physical backup phải theo cơ chế PostgreSQL hỗ trợ (ví dụ `pg_basebackup` + WAL, hay snapshot được phối hợp đúng) và **được restore thử**.

### 18.4. Restore drill tốt hơn việc kiểm file size

1. Dựng **PostgreSQL target riêng** trên project/volume test, không đè lên primary.
2. Provision roles/extensions/keys/permissions phù hợp.
3. `pg_restore` với logs và exit code, tránh bỏ qua lỗi.
4. Chạy SQL assertions, schema version, kiểm sample rows.
5. Đối chiếu file upload/object references nếu application cần.
6. Đo thời gian thực tế để đánh giá RTO; ghi mốc backup cho RPO.
7. Thu kết quả và cleanup đúng project khi test xong.

Checksum/size chỉ chứng minh artifact tồn tại và bytes có thể không đổi, **không chứng minh khôi phục nghiệp vụ thành công**.

## 19. File uploads và DB: vì sao phải xem tính nhất quán liên hệ?

Giả sử ứng dụng thật ghi hai nơi:

~~~text
Database row:
  attachment_id = 123
  object_key = uploads/order-001.txt

File/object:
  uploads/order-001.txt
~~~

Một bản backup SQL ở thời điểm T1 và một bản copy files ở T2 **không tự là atomic checkpoint**. Sau restore có thể có row chỉ đến file chưa tồn tại, hoặc file không có row.

### 19.1. Chụp bind folder phải hiểu writers

Một ví dụ **chỉ áp dụng lab khi ngừng ghi**:

~~~bash
tar -czf backups/uploads-lab.tar.gz uploads
~~~

PowerShell:

~~~powershell
Compress-Archive -Path .\uploads\* `
  -DestinationPath .\backups\uploads-lab.zip -Force
~~~

`Compress-Archive` và tar thông thường không tạo snapshot ứng dụng, không tự giữ mọi ACL/metadata một cách đầy đủ và có thể đọc file đang bị thay đổi giữa chừng. Trên hệ thống thật cần quiesce writers, snapshot filesystem có phối hợp, backup agent hoặc object storage backup phù hợp.

### 19.2. Cách giảm lệch dữ liệu DB ↔ objects

- Lưu object version ID/checksum trong DB nếu storage hỗ trợ.
- Dùng trạng thái `upload_pending` → `uploaded` → `committed` thay vì coi file và DB transaction là một hành động nguyên tử.
- Có outbox/event log hoặc reconciliation job tìm orphan/missing references.
- Ghi thời điểm checkpoint nhất quán và phạm vi quyền ghi bị tạm dừng.
- Khi restore, kiểm số lượng, ID, checksum và một mẫu nghiệp vụ, không chỉ DB service healthy.
- Thiết kế deletion/retention cho cả DB rows, object versions và backups.

Docker Compose **không cung cấp một nút snapshot nguyên tử** cho PostgreSQL named volume, bind host files và external cloud object store. Cần phối hợp theo business semantics.

### 19.3. Backup data không làm mất yêu cầu bảo mật

File upload có thể chứa PII, tài liệu nhạy cảm và dữ liệu thuộc hợp đồng. Bản backup cần encryption, ACL, audit, retention, cách thu hồi quyền và xử lý chính sách xóa theo quy định áp dụng. Không dùng dữ liệu production thật trong CI restore drill khi chưa có quyền/policy phù hợp.

## 20. Ma trận failure scenario: backup gì để không mất cả hệ thống?

| Tình huống | Dữ liệu có nguy cơ | Kiểm kê/bản sao phải có | Kiểm chứng |
| --- | --- | --- | --- |
| API container bị recreate | Writable layer, tmpfs | Image, bind upload, source config | File còn, scratch mất đúng kỳ vọng |
| DB container bị recreate | Mount sai tên/target | `pg_data` actual volume name | SQL marker còn |
| Thay `-p` project | Named volume mới rỗng | Mapping logical/physical volume | Inspect `.Mounts.Name` |
| Docker host disk mất | Volume, bind, local dump cùng mất | Off-host copies và recovery keys | Restore trên Engine mới |
| Xóa nhầm bảng/rows | Dữ liệu SQL sai | Backup theo thời gian/PITR | Recover isolated target |
| Xóa nhầm bucket | Objects outside Compose | Provider restore/versioning/independent copy | Object checksum/retrieval |
| Managed DB region outage | Không truy cập DB | DR instance/snapshot/cross-region | Timed recovery drill |
| Ransomware/account compromise | Nhiều bản copy trong cùng account bị hủy | Immutable/cross-account copy, separated permissions | Restore với source account không còn tin cậy |
| Mất KMS/secret provider | Không giải mã/kết nối được | Key lifecycle và recovery procedure | Decryption/auth validation |
| Queue mất backlog | Jobs chưa ack | Broker retention, DLQ, replay strategy | Consumer idempotency test |
| CI xóa nhầm DB | `down -v` trên project sai | Project/Engine ownership + backup | Restore test data |
| Provider SaaS ngừng hoặc xóa tenant | Dữ liệu nằm ngoài Docker | Export/contract/access/recovery plan | Provider export/import drill |

### 20.1. Replication không thay backup

Một database replica hay bucket replication có thể sao chép **cả thao tác xóa hoặc ghi hỏng**. Backup theo thời gian, immutable copies và quyền hạn tách biệt giải quyết failure modes khác replication. Cần biết bản nào là source-of-truth, đồng bộ theo chiều nào, khi restore có nguy cơ overwrite bản mới không.

### 20.2. Không để backup cùng failure domain

Một folder `./backups/` ngay cạnh `./uploads/` trên cùng host thuận tiện cho lab, nhưng không đủ nếu host mất ổ đĩa. Backup cần được lưu **ở nơi có thể tiếp cận khi nguồn chính không còn**, có khóa giải mã/owner khác hoặc tách quyền theo threat model. Công thức 3-2-1 có thể là hướng tham khảo, nhưng phải đánh giá cụ thể về consistency, RPO/RTO và restore accessibility.

## 21. Runbook trước thay image, volume, host và khi khôi phục

### 21.1. Trước thay đổi

1. Xác nhận **Docker context**, Compose project, các file `-f`/profile và image digests.
2. Chạy `docker compose config --quiet`, xem resolved mount paths trong model.
3. Lấy runtime mounts và actual volume names; so manifest.
4. Xác định `PGDATA`/database engine major version và mọi thay đổi data directory khi nâng version.
5. Hỏi có service/job ngoài Compose đang ghi cùng filesystem/database không.
6. Xác minh backup gần nhất, retention, encryption keys và quyền restore.
7. Kiểm consistency giữa database, uploads và external stores theo business semantics.
8. Ghi thời điểm snapshot, mốc RPO, maintenance/quiesce nếu cần.
9. Có kế hoạch rollback phù hợp (không chỉ roll back image khi schema/data đã đổi).
10. Được owner phê duyệt theo mức rủi ro trước khi thực hiện.

### 21.2. Trong thay đổi

- Không dùng `down -v`, `docker volume rm`, prune hoặc chown rộng khi chưa có quyền/backup.
- Không cho hai PostgreSQL processes cùng ghi một data directory.
- Nếu phải move data, copy/snapshot có integrity check và mapping source → target rõ.
- Tránh tiết lộ raw secrets qua command line/logs/`docker inspect` output.
- Đánh dấu trạng thái traffic và ghi event timeline để debug rollback.
- Dừng writers đúng cách khi cần application-consistent snapshot.

### 21.3. Sau thay đổi

- Kiểm mounts thực từ `docker inspect` (volume names, bind Source, RW/RO).
- Chạy healthchecks, SQL authentication assertions và HTTP business tests.
- Đối chiếu file uploads/objects, sample IDs, versions, số bản ghi khi hữu ích.
- Xác nhận queue/worker replay và jobs không bị chạy trùng ngoài dự kiến.
- Ghi backup IDs, operator, timestamp, restore proof và thay đổi owner/resource.
- Cập nhật manifest và alert nếu có dataset mới.

### 21.4. Một thứ tự phục hồi minh họa

~~~text
Engine / network / IAM / secret and key access
                       │
                       ▼
Managed dependencies + external object/queue services
                       │
                       ▼
DB + schema/migrations + file/object stores
                       │
                       ▼
Reconciliation DB records ↔ objects/events
                       │
                       ▼
API + workers + healthchecks
                       │
                       ▼
Ingress / traffic gradual enablement
                       │
                       ▼
Post-restore monitoring + audit evidence
~~~

Đây là ví dụ; business application khác có dependency graph khác. Không chạy migration ngẫu nhiên lên DB phục hồi nếu schema version và rollback plan chưa được xác minh.

## 22. CI và automation: kiểm kê luôn cả dữ liệu test

### 22.1. Project name không tách mọi tài nguyên

~~~bash
docker compose -p inventory_ci_42 config --quiet
docker compose -p inventory_ci_42 up -d --build --wait --wait-timeout 90
~~~

`-p` thường giúp đặt tên riêng cho named volumes và networks. Nhưng nếu các jobs dùng chung host published port 8091, chúng vẫn conflict. Hai project cũng có thể vô tình dùng chung `./uploads` nếu bind source cùng workspace, external volume hoặc secret path.

Trong CI parallel, cần **workspace riêng hoặc override CI** với file upload và volumes/test data riêng, có quyền cleanup theo ownership, và tránh gắn production volume.

### 22.2. Điều kiện sử dụng `down -v`

Chỉ xem xét:

~~~bash
docker compose -p inventory_ci_42 down -v
~~~

nếu đó là **job ephemeral được cô lập**, project/Engine/context đã xác minh, volume chỉ chứa fixture/test data và không có state dùng chung. Đối với dev/prod DB quan trọng, không dùng lệnh này chỉ vì pipeline vốn có bước cleanup như vậy.

### 22.3. Chặn thay đổi mounts chưa kiểm kê

Một guard CI có thể:

- So sánh `docker compose config --format json` trước/sau PR.
- Flag mount mới, thay `source`, thêm `external: true`, đổi DB data path.
- Yêu cầu owner/retention khi xuất hiện writable volume.
- Yêu cầu xác nhận khi thêm biến cấu hình trỏ managed DB/bucket.
- Chặn raw DB password ở Compose YAML và build context.
- Kiểm backup job freshness và lịch restore drill.
- Không cho `down -v` chạy trên context/namespace không phải CI.

Guard tự động **không thể** tự hiểu business meaning của dữ liệu hay external SaaS ngầm trong code; yêu cầu owner review vẫn cần thiết.

### 22.4. Artifacts và logs của CI

Backup dump có thể chứa PII/secret-like data. Không upload backup artifact vào nơi công khai hoặc retention vô hạn. Dùng dữ liệu giả cho restore tests, encryption/ACL/retention phù hợp và lọc logs. Khi export inventory, in dataset references/metadata, không log raw secrets hoặc toàn bộ environment.

## 23. Troubleshooting: những lỗi phát sinh từ kiểm kê thiếu

| Triệu chứng | Nguyên nhân có thể | Bằng chứng nên đọc |
| --- | --- | --- |
| DB “trống” sau đổi project name | Compose dùng named volume mới | `docker volume ls`, `.Mounts.Name` |
| Upload biến mất sau recreate | App đã ghi vào layer, không phải bind target | `.Mounts.Source`, host directory |
| DB vẫn còn nhưng file references hỏng | Backup DB/files không cùng logical point | Reconciliation, object versions |
| Không thấy volume khi filter label | External volume, project khác, label không tồn tại | Volume list/inspect không phụ thuộc một filter |
| Bind source path khác dự kiến | Relative path/Compose merge/context khác | `docker compose config`, `.Mounts.Source` |
| Docker Desktop không mở được Mountpoint | Volume thuộc Engine VM | `docker volume inspect`, Docker context |
| Anonymous volume không còn được reattach | Không có stable name | Runtime `.Mounts`, chuyển sang named volume |
| DB healthy nhưng SQL auth fail | `pg_isready` chưa kiểm credentials/schema | Authenticated `psql`, DB logs |
| Raw tar DB không restore được | Backup không application-consistent | Backup method, PostgreSQL WAL/control logs |
| Custom dump file có nhưng restore fail | Global roles/extensions/permissions/version hoặc dump lỗi | `pg_restore` logs, isolated drill |
| Backup local mất cùng host | Shared disk failure domain | Off-host encrypted copy |
| External object store không có backup | Chỉ backup Compose volumes | Provider owner/retention/export |
| SaaS dữ liệu thiếu trong manifest | Không phỏng vấn app/provider owner | External dependency register |
| Secret file đổi nhưng DB login fail | PostgreSQL role password không tự đổi theo file | DB-specific role rotation |
| CI jobs làm bẩn data nhau | Chung bind path, global volume hoặc context | Project/path mapping |
| `down -v` gây mất DB | Xóa named volume project | Audit lệnh, restore artifact |
| RPO/RTO không đạt | Backup interval/quyền/restore time chưa đúng | Job history, timed restore drill |
| Có data dump nhưng mất KMS key | Key lifecycle thiếu | Key reference, recovery procedure |
| Restore SQL pass nhưng app fail | Thiếu uploads/config/queue/external integrations | HTTP/business tests, dependency map |

### Chuỗi chẩn đoán an toàn

~~~text
1. Dataset nào bị thiếu hoặc không dùng được?
                  │
                  ▼
2. Named/anonymous/external volume, bind, layer, tmpfs hay SaaS?
                  │
                  ▼
3. Docker context, project, -f model và actual mounts
                  │
                  ▼
4. Kiểm physical source, owner, writer, consistency
                  │
                  ▼
5. Kiểm backup artifact, mốc thời gian, checksum và key
                  │
                  ▼
6. Restore vào isolated target; SQL/file/object tests
                  │
                  ▼
7. RCA + cập nhật manifest và runbook
~~~

Không cố reattach một PostgreSQL volume chưa rõ nguồn vào hai DB writers để “xem thử có data hay không”.

## 24. Checklist hoàn thành kiểm kê

| Câu hỏi | Bằng chứng đạt |
| --- | --- |
| Đúng Compose context/project/file list? | Ghi rõ trong manifest |
| Đã đọc effective Compose model? | `config` có version/metadata |
| Đã đối chiếu runtime mounts? | `docker container inspect .Mounts` |
| Named volume ghi actual name? | Có; không chỉ logical key |
| Anonymous volumes/Dockerfile VOLUME được rà soát? | Có |
| External volume có owner và driver? | Có |
| Bind sources được resolve theo host/Engine? | Có |
| Phân biệt bind file/dir, RO/RW? | Có |
| Có dữ liệu nằm trong writable layer? | Nếu có phải có kế hoạch chuyển |
| tmpfs/cache có tái tạo được? | App owner xác nhận |
| Có dữ liệu ở managed DB/bucket/queue/SaaS? | Có external register |
| Dữ liệu nào là source of truth? | Có ghi rõ |
| Secrets/keys có recovery owner? | Có, không ghi raw value |
| App config/image/schema version được quản lý? | Có |
| Data class/retention/PII được duyệt? | Có |
| Database backup có consistency đúng? | Có tool/phương pháp phù hợp |
| File uploads có phối hợp DB references? | Có manifest/checkpoint/reconcile |
| RPO/RTO đã được business owner xác nhận? | Có |
| Bản sao quan trọng ở failure domain khác? | Có |
| Backup encryption/ACL/retention? | Có |
| Backup freshness/alerts được theo dõi? | Có |
| Restore drill độc lập có log/assertions? | Có |
| Quyền restore và key access được diễn tập? | Có |
| Cleanup CI không đụng production volume? | Có |
| Data inventory có version và owner ký xác nhận? | Có |

## 25. Câu hỏi tự kiểm tra và bài tập thực hành

**Bài 1 — Phạm vi.** Vì sao backup mọi Docker named volumes chưa chắc đủ để khôi phục ứng dụng có uploads và object storage ngoài Compose?

**Bài 2 — Phân loại.** So sánh named, anonymous, external volume, bind, tmpfs và writable layer về persistence, ownership, reattach và xóa dữ liệu.

**Bài 3 — Tên resource.** `pg_data` trong YAML khác gì với `inventory_data_lab_pg_data` ở Docker Engine? Đổi `-p` ảnh hưởng gì?

**Bài 4 — Anonymous.** Một image có `VOLUME /var/lib/work` nhưng Compose không khai báo mount. Tại sao data có thể nằm ngoài writable layer và cách inspect thế nào?

**Bài 5 — Bind path.** Nếu Docker context là remote, thư mục `./uploads` thực sự ở đâu? Làm sao đối chiếu với `.Mounts.Source`?

**Bài 6 — Config.** Vì sao một bind file read-only có thể được khôi phục qua Git, còn file upload người dùng thường cần backup dữ liệu riêng?

**Bài 7 — tmpfs.** Vì sao `/tmp` sau recreate mất dữ liệu? Nêu ngoại lệ khi file tạm chứa state chưa commit, không thể bỏ được.

**Bài 8 — Secrets.** Inventory nên ghi thông tin gì về KMS key/DB password mà không làm lộ giá trị?

**Bài 9 — External.** Liệt kê các trường cần ghi cho bucket, managed DB và queue bên ngoài Compose.

**Bài 10 — Shared responsibility.** Provider nói “backup enabled” đã đủ chưa? Hãy hỏi về quyền restore, retention, PITR, cross-region, data export và drill.

**Bài 11 — RPO/RTO.** Giải thích RPO 15 phút và RTO 2 giờ bằng kịch bản mất Docker host. Vì sao dump hàng ngày chưa đạt RPO 15 phút?

**Bài 12 — Tạo lab.** Chuẩn bị file Compose, API, config/secret, chạy `up --wait` và quan sát DB/API healthcheck.

**Bài 13 — Upload.** Ghi `order-001.txt` qua HTTP rồi xác minh file trên host. Bằng chứng này nói gì về bind source?

**Bài 14 — SQL marker.** Chạy `db-client`, kiểm marker `retained` và named volume đang được gắn vào DB.

**Bài 15 — Scratch.** Tạo scratch marker rồi recreate API. So sánh kết quả `/status` với file upload.

**Bài 16 — DB recreate.** Recreate PostgreSQL và xác minh marker vẫn còn. Vì sao đây là persistence test, không phải backup test?

**Bài 17 — Runtime inspect.** Lấy `.Mounts` của API/DB, ghi Type/Name/Source/Destination/RW và đối chiếu với Compose model.

**Bài 18 — Model parser.** Chạy `inventory_model.py`, liệt kê những nguồn dữ liệu mà script không phát hiện được.

**Bài 19 — Logical backup.** Chạy `pg-backup` tạo file custom format. So sánh với raw tar của live PGDATA.

**Bài 20 — PowerShell.** Vì sao nên tránh redirect binary stdout của `pg_dump -Fc` qua `>` trong PowerShell 5.1? Lab dùng `pg_dump -f` như thế nào?

**Bài 21 — Restore test.** Thiết kế isolated DB restore với `pg_restore`, SQL assertions và kiểm role/extension/schema; tại sao file size/checksum chưa đủ?

**Bài 22 — Cross-system consistency.** Một DB row chứa object key của một file cloud. Thiết kế cách dùng object version, checkpoint và reconciliation sau restore.

**Bài 23 — CI.** Hai jobs có project name khác nhưng cùng bind source `./uploads`. Khi nào chúng vẫn ghi đè dữ liệu nhau?

**Bài 24 — Cleanup.** Phân tích tác động `down -v` lên named, anonymous, external volumes và bind paths. Vì sao không dùng nó để chữa lỗi DNS?

**Bài 25 — Host disaster.** DB volume, bind uploads và local dump cùng trên một ổ. Cần thêm biện pháp nào để sống sót khi ổ đó mất?

**Bài 26 — External register.** Viết ba dòng inventory cho managed DB, object bucket và queue với owner, resource ID, backup/export, RPO/RTO và restore proof.

**Bài 27 — Writable layer.** Phát hiện app đang ghi `/app/state.json` vào container layer. Hãy đề xuất migration sang persistent store và phép test recreate.

**Bài 28 — Runbook.** Lập checklist trước nâng PostgreSQL major version hoặc chuyển Docker Engine, bao gồm mounts, volume name, PGDATA, secrets, backup/restore và rollback.

**Bài 29 — Security.** Vì sao không ghi raw credentials, PII hay full environment dump vào data inventory/logs của CI?

**Bài 30 — Ký xác nhận.** Ai cần review inventory trước production: app owner, DBA, storage, security, compliance, SRE? Mỗi bên xác nhận điều gì?

**Tiêu chí hoàn thành:** Bạn có thể lập inventory từ **Compose model + runtime mounts + external dependency review**, phân biệt data **giữ/tái tạo**, nêu owner và RPO/RTO/consistency, thực hiện demo persistence của DB/Uploads và tính ephemeral của tmpfs, đồng thời hiểu vì sao **restore drill có business assertions** mới là bằng chứng cuối của phương án backup.

## Kết luận

Kiểm kê dữ liệu là bước đầu tiên để sao lưu và phục hồi ứng dụng Docker Compose một cách đáng tin cậy. **Named volume** giữ PostgreSQL qua container recreate nhưng không tự tạo offsite backup; **bind mount** đưa uploads/config ra một host path phải được xác minh; **tmpfs** và writable layer có vòng đời khác; trong khi managed database, object storage, queue, SaaS và secret manager có thể chứa state quan trọng **không xuất hiện trong danh sách Docker volumes**. Bản kiểm kê phải ghép dữ liệu từ `docker compose config`, runtime `docker inspect`, host paths và xác nhận của owner, rồi ghi rõ nguồn sự thật, backup method/consistency, RPO/RTO, retention, encryption key references và restore proof. **Một tệp dump nằm cùng host không phải DR đầy đủ; một raw copy DB đang ghi không bảo đảm nhất quán; một volume còn sau recreate không chứng minh có thể phục hồi khi host chết.** Bảo vệ dữ liệu thành công khi đã biết chính xác thứ cần giữ, ai chịu trách nhiệm và có thể khôi phục/đối chiếu nghiệp vụ trong môi trường cô lập.
