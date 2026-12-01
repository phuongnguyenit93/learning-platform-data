# Rà soát hạn mức dữ liệu, log, cache build và dung lượng định kỳ

## 1. Vì sao một stack Compose chạy ổn vẫn cần rà soát định kỳ?

Một ứng dụng nội bộ có API, PostgreSQL và Redis được triển khai bằng Docker Compose trên một host. Lần đầu `docker compose up -d --wait` thành công, healthcheck đều xanh. Sau vài tuần, database có thêm dữ liệu, container sinh logs, đội phát triển liên tục build những bản image mới và các bản backup được giữ trên cùng filesystem. Không có thay đổi YAML đáng kể nhưng host bắt đầu báo `No space left on device`, build thất bại hoặc PostgreSQL không thể ghi WAL.

Điểm nguy hiểm là bốn nguồn tiêu thụ khác nhau thường bị gọi chung là “Docker đầy ổ”:

1. **Dữ liệu ứng dụng:** bảng/index, uploads, database WAL, named volumes và bind mounts.
2. **Logs:** stdout/stderr do Docker logging driver giữ, file logs bên trong volume hoặc trên host, logs của scheduler.
3. **Build cache và images:** các layers/intermediate results do BuildKit/builder giữ, image tags/digests cũ, cache của package managers.
4. **Dung lượng host:** filesystem chứa Docker Root Dir, volume driver, thư mục backup, OS logs, inode và các mountpoint riêng.

Một lần chạy `docker system df` không đủ để lập chính sách. Cần **lịch kiểm tra, ngưỡng, người phụ trách, dữ liệu đối chiếu, quyết định giữ/xóa và quy trình thực thi có kiểm soát**.

Bài **“Rà soát hạn mức dữ liệu, log, cache build và dung lượng định kỳ”** nằm trong chương **Bảo trì và nâng cấp**, module **DEVOPS_DOCKER_COMPOSE**. Module sử dụng Docker Compose để khai báo và vận hành nhiều container qua service, network, volume, biến môi trường, healthcheck; dựng stack dev/kiểm thử tích hợp có thể tái tạo và quản lý dependencies, secrets, dữ liệu bền vững, sự cố runtime. Chủ đề này tập trung vào **chu kỳ bảo trì**: không chỉ biết cách xem disk mà còn biết **đánh giá hạn mức và đưa ra quyết định an toàn trước/sau mỗi đợt nâng cấp**.

**Kết quả học tập:**

1. Xác định được từng nhóm dữ liệu: named volume, bind mount, writable layer, image, build cache, Docker stdout logs, application file logs và backups.
2. Giải thích được “giới hạn” khác “giám sát”, khác “retention”, và phân biệt các hạn mức mà Docker Compose có hoặc không có cơ chế portable.
3. Kiểm tra dung lượng bytes và inode đúng trên Docker daemon host, sử dụng `docker system df -v`, `docker volume ls/inspect` và các công cụ filesystem chỉ đọc.
4. Khai báo logging driver `local` hoặc `json-file` với rotation, rồi kiểm tra `HostConfig.LogConfig` của container thực tế.
5. Hiểu BuildKit/buildx builder cache, cách nó khác image đang chạy, khi nào có thể dọn và vì sao không dùng `prune --volumes` như thao tác bảo trì mặc định.
6. Lập capacity budget, ngưỡng cảnh báo, tần suất rà soát, trách nhiệm và checklist bằng chứng.
7. Chạy một lab Compose có API đọc named volume, một job sinh dữ liệu **được giới hạn cứng** và một Dockerfile có build cache, không đụng dữ liệu thật.
8. Phân tích thay đổi qua hai lượt rà soát, dự báo tốc độ tăng và đưa ra quyết định mở rộng hay retention có kiểm soát.
9. Biết cách chặn rollout khi host thiếu headroom và cách ghi nhận kết quả bảo trì sau nâng cấp.

> **Nguyên tắc cốt lõi:** “Reclaimable” không đồng nghĩa “được phép xóa”, “logging rotation” không đồng nghĩa đã giới hạn toàn bộ logs, và “volume tồn tại” không đồng nghĩa đã có backup. Kiểm tra định kỳ phải ưu tiên **tính toàn vẹn dữ liệu và khả năng phục hồi** trước việc lấy lại một vài gigabyte.

## 2. Vẽ sơ đồ tài nguyên trước khi tính hạn mức

```mermaid
flowchart TD
    A["Docker Compose project"] --> B["Containers"]
    A --> C["Named volumes và bind mounts"]
    B --> D["stdout/stderr -> logging driver"]
    B --> E["writable layer + tmpfs"]
    B --> F["Application file logs"]
    A --> G["Images đã deploy"]
    H["BuildKit / Buildx builders"] --> I["Build cache"]
    J["Backup jobs"] --> K["Bản dump/snapshot local"]
    C --> L["Filesystem / storage pool"]
    D --> L
    E --> L
    F --> L
    G --> L
    I --> L
    K --> L
    L --> M["Bytes, inode, IOPS, headroom"]
    M --> N["Số đo + cảnh báo + chính sách"]
```

Trong cùng một host, các nhánh có thể nằm trên **nhiều filesystem khác nhau**. Ví dụ Docker data-root ở một partition, backup ở một mount riêng và uploads ở NFS. Ngược lại, chúng cũng có thể dùng **cùng disk vật lý** và cùng điểm lỗi. Không cộng một bảng tổng rồi cho rằng mọi nguồn đều cạnh tranh một partition giống nhau.

### 2.1. Bảng kiểm kê storage

| Loại | Thường nằm ở đâu | Tồn tại qua container recreate? | Rà soát theo gì? |
| --- | --- | --- | --- |
| Image layers | Docker image store | Có khi chưa bị xóa; có thể pull lại nếu artifact còn | Image đang được dùng, version/digest, lifecycle |
| BuildKit cache | Builder cache store, backend tùy builder | Có thể được giữ sau build, có garbage collection riêng | Age, size, builder ownership, cache policy |
| Container writable layer | Storage của container | Thường mất khi recreate container | Phát hiện ghi state sai chỗ, layer growth |
| Docker stdout/stderr logs | Logging driver/host/remote sink | Phụ thuộc driver và container lifecycle | Rotation, retention, volume log và shipping |
| Named volumes | Docker volume driver/local/remote | Thường có, trừ khi explicit delete | Dataset owner, size trend, backup, filesystem |
| Bind mounts | Source path trên host/daemon | Theo vòng đời host path | Kiểu dữ liệu, quota/permission, retention |
| tmpfs | Memory-backed runtime mount | Không bền qua recreate | Size limit, RAM pressure, dữ liệu tạm |
| App logs trong mounts | Volume/bind mount do app quản lý | Có nếu mount còn | App logrotate/retention, tránh duplicate |
| DB WAL/indexes | Trong DB volume hoặc layout DB riêng | Có nếu data volume còn | DB growth, WAL/archive, vacuum/retention |
| Backups | Host path, volume, off-host/object storage | Phụ thuộc vị trí và policy | Tuổi bản backup, size, off-host, restore test |

**Lưu ý:** `docker system df` chỉ thống kê những tài nguyên Docker Engine nắm được theo backend; nó **không phải bản đồ đầy đủ** của mọi bind mount, external volume, network filesystem, file backup hay remote log store.

### 2.2. Hạn mức của một container không phải hạn mức của host

```yaml
services:
  api:
    image: example/api:1.0
    mem_limit: 256m
    pids_limit: 128
```

Đây là ví dụ các **giới hạn memory/PID** cho service; chúng không tự:

- Đặt quota 256 MiB cho named volume.
- Giới hạn số bytes PostgreSQL có thể ghi vào `/var/lib/postgresql/data`.
- Cắt file backup ở 256 MiB.
- Giới hạn Docker logging driver hay BuildKit cache.

Các field Compose/resource constraints phải được đối chiếu với phiên bản Compose, Docker Engine và cgroup support của host. Một số kiểu giới hạn I/O/quota còn phụ thuộc storage driver và hệ điều hành; không giả định chúng portable từ máy dev sang production.

### 2.3. Phân biệt bốn khái niệm dễ nhầm

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Limit/quota** | Chặn hoặc giới hạn tài nguyên có thể dùng | `tmpfs.size`, `mem_limit`, filesystem quota tùy backend |
| **Rotation** | Chia và xoay vòng file log theo dung lượng/số bản | `logging.max-size` và `max-file` |
| **Retention** | Giữ dữ liệu theo tuổi/số bản/yêu cầu pháp lý | Backup 7 daily + 4 weekly; app logs 30 ngày |
| **Monitoring/alert** | Quan sát xu hướng và báo trước khi vượt ngưỡng | Disk free, inode, DB size, last backup, cache growth |

Một hệ thống cần phối hợp cả bốn. Ví dụ DB volume không có quota portable nhưng vẫn phải có monitoring, retention nghiệp vụ và capacity plan.

## 3. Rà soát hạn mức dữ liệu: không coi named volume là một thư mục tạm

### 3.1. Danh mục dữ liệu phải có owner

Với mỗi service có state, ghi lại ít nhất:

- **Source và mount target thực:** named volume, bind source hoặc external storage.
- **Owner:** ai có quyền quyết định giữ/xóa, ai chịu trách nhiệm backup.
- **Loại dữ liệu:** transaction, cache có thể tạo lại, uploads, logs, queue, database index/WAL.
- **Dữ liệu nào tái tạo được:** build cache có thể xóa với chi phí build lại; DB transactions thì không.
- **Retention:** có cơ chế xóa hợp lệ ở cấp ứng dụng/database không?
- **Hiện trạng:** bytes, inode/file count khi phù hợp, tốc độ tăng, thời điểm đo.
- **Backup/recovery:** RPO/RTO, bản sao off-host, restore drill, tính tương thích khi nâng cấp.

Không lấy tên `cache` làm bằng chứng nội dung bên trong xóa an toàn. Một “cache” ứng dụng có thể chứa dữ liệu không thể tái tạo, hoặc chứa các bản lưu chưa đẩy lên storage bền vững.

### 3.2. Named volume có được quota trực tiếp trong Compose không?

Với Docker local volume driver thông dụng, Compose **không cung cấp một field quota bytes portable** để nói “`db_data` tối đa 20 GiB” trên mọi host. Muốn hạn mức cứng cần đánh giá:

- Filesystem quota hoặc mount riêng được cấu hình bởi host/infra.
- Storage/volume driver có hỗ trợ quota theo volume hoặc storage class tương ứng.
- Quota logic ở cấp database/application, retention hoặc partitioning.
- Dedicated storage filesystem được giám sát riêng.

Các lựa chọn đó phụ thuộc Engine/backend; không bịa `volumes.db_data.size: 20g` như một Compose attribute phổ quát.

### 3.3. Với PostgreSQL, dữ liệu bao gồm nhiều thành phần

Một volume PostgreSQL có thể chứa:

- Heap data và indexes.
- WAL và các phần liên quan transaction/recovery.
- Temporary data, maintenance và extension files theo cấu hình.
- Dữ liệu cũ sau cập nhật/xóa chưa được thu hồi như người dùng tưởng.

**Xóa logs Docker không thu hồi DB WAL**. Tương tự, chạy `VACUUM`/retention và thay file data là công việc database chuyên biệt; không xóa `pg_wal` thủ công hoặc `rm -rf` trong Docker volume vì host gần đầy.

### 3.4. Rà soát application data khác cache tạm

| Dataset | Hạn mức/retention phù hợp | Điều tuyệt đối tránh |
| --- | --- | --- |
| PostgreSQL DB | Capacity plan, DB retention/migration, backups | Prune volume khi DB stopped |
| File uploads | Object lifecycle policy hoặc host quota có kiểm tra | Xóa files “cũ” khi DB vẫn tham chiếu |
| Queue/spool | Backpressure, TTL đã xác nhận, dead-letter handling | Xóa queue đang chứa công việc chưa xử lý |
| Package cache | Cache expiry/size policy theo owner | Gộp với DB data rồi dọn cùng lúc |
| Scratch files | tmpfs/quota/TTL, cleanup khi service kết thúc | Lưu business state ở tmpfs |
| Data exports | TTL theo yêu cầu nghiệp vụ và privacy | Giữ vô hạn trong container layer |

**Quy trình trước thay đổi:** đọc effective model `docker compose config`, xem mount thực tế bằng `docker inspect` và xác minh backup. Đổi project name `-p` cũng có thể đổi tên named volume mặc định; thấy một DB mới rỗng không đồng nghĩa dữ liệu cũ đã mất.

## 4. Rà soát log: rotation cục bộ và retention dài hạn là hai vấn đề

### 4.1. Chia log thành các nguồn khác nhau

```text
Application stdout/stderr
    -> Docker logging driver (local/json-file/journald/remote...)

Application file logs
    -> /var/log/app.log trong bind mount/volume hoặc writable layer

PostgreSQL WAL
    -> database storage (KHÔNG phải Docker logging)

Host/backup scheduler logs
    -> journald/syslog/file host hoặc log collector
```

Nếu một service có `logging.max-size` nhưng disk tiếp tục tăng, cần biết **nhánh nào** đang tăng. Hạn mức của stdout logger không giới hạn `pg_wal`, dumps, package caches hay file logger riêng.

### 4.2. Dùng Docker `local` logging driver với rotation

Ví dụ:

```yaml
services:
  api:
    image: example/api:1.0
    logging:
      driver: "local"
      options:
        max-size: "10m"
        max-file: "3"
```

Với Engine/Compose hỗ trợ:

- `max-size: "10m"` xác định ngưỡng file log theo driver.
- `max-file: "3"` xác định số log files giữ lại theo rotation.
- Các option nên để chuỗi YAML.

Đừng coi đây là “quota chính xác 30 MiB cho mọi logs của project”. Đây là chính sách **theo container/driver**; metadata, compression, active files, số replicas và log sinks khác vẫn có chi phí. Việc lưu logs dài hạn nên dùng log collector/store với retention và quyền truy cập riêng.

### 4.3. `json-file`, `local` và driver khác

```yaml
logging:
  driver: "json-file"
  options:
    max-size: "10m"
    max-file: "3"
```

`json-file` có thể xoay vòng khi được cấu hình phù hợp. `local` được Docker thiết kế cho logging cục bộ có rotation và dung lượng quản lý thuận tiện. Với `journald`, `syslog` hoặc logging remote, **phải** kiểm tra hỗ trợ và retention/rotation của backend đích thay vì copy nguyên options trên.

Driver logging cấu hình trong Compose áp dụng khi **container được tạo**. Nếu sửa YAML rồi chỉ chạy `docker compose restart`, container cũ có thể vẫn dùng log driver/options cũ. Dùng `docker inspect .HostConfig.LogConfig` để xác minh runtime, thực hiện recreate theo change window khi cần.

### 4.4. Kiểm tra hiệu lực runtime

```bash
docker compose -p myproject -f compose.yaml config --quiet
docker compose -p myproject -f compose.yaml config

cid="$(docker compose -p myproject -f compose.yaml ps -q api)"
docker inspect --format '{{json .HostConfig.LogConfig}}' "$cid"
```

`myproject` và `api` chỉ là tên minh họa. **Không** chạy với project thật chưa xác minh; và không in nguyên `config` nếu có secret values trong môi trường.

### 4.5. Log volume còn là vấn đề về chất lượng tín hiệu

Trước khi tăng `max-file`, hỏi:

- App đang log access request ở mức nào, có log payload nhạy cảm không?
- Có crash loop tạo hàng nghìn stacktraces/giây?
- Có đang ghi trùng stdout và file log?
- Có log shipping thất bại khiến queue/buffer tích tụ?
- Có cần sampling, suppression hoặc cấu trúc JSON logs?
- Có quy định lưu logs phục vụ điều tra/audit lâu hơn retention cục bộ?

**Không sửa trực tiếp hoặc truncate file do Docker logging driver quản lý** dưới `DockerRootDir` khi đang hoạt động. Đây là rủi ro mất chứng cứ và có thể làm daemon xử lý log không đúng như mong đợi.

## 5. Rà soát build cache: tài nguyên có thể tái tạo, nhưng không được dọn mù

### 5.1. Phân biệt image, cache, container và volume

| Đối tượng | Vai trò | Dọn đi có thể gây gì? |
| --- | --- | --- |
| Image đã deploy | Artifact chứa code/runtime | Lần start/recreate sau phải pull/build, có rủi ro không còn artifact |
| Dangling/unused images | Image không còn được container tham chiếu theo một số tiêu chí | Có thể vẫn cần rollback hoặc audit |
| BuildKit cache | Cache của các bước build, layers/intermediate results | Build lần sau chậm hơn, tốn network/CPU |
| Container writable layer | Files thay đổi của container | Mất state nếu có thứ đã lưu sai chỗ |
| Named volume | Database, app state, caches | Có thể mất dữ liệu không thể tái tạo nếu xóa |
| Registry cache | Cache remote của CI/registry | Chính sách/chi phí khác cache trên host |

Một image “không chạy hiện tại” có thể vẫn là **artifact rollback cần giữ**. Ngược lại, một BuildKit cache đã lâu không dùng thường có thể tạo lại nhưng việc xóa nó có thể làm build chậm hoặc fail nếu môi trường offline.

### 5.2. BuildKit và buildx có phạm vi cache riêng

Docker BuildKit/Buildx có thể sử dụng các builders khác nhau (driver `docker`, `docker-container`, remote builders...). Bộ cache quan sát bằng:

```bash
docker system df
docker system df -v
docker buildx ls
```

Nếu Docker version/builder hỗ trợ:

```bash
docker buildx du
```

`docker buildx du` hiển thị dung lượng cache của builder được chọn trong phiên bản hỗ trợ; nó **không mặc nhiên liệt kê mọi cache ở mọi remote builder**. Một số tài nguyên cache có thể không hiển thị đầy đủ trong `docker system df` tùy builder backend.

**Không nhầm hai vị trí:**

- `~/.cache` hoặc `node_modules/.cache` trong bind mount/container/CI workspace là **cache ứng dụng/toolchain**.
- BuildKit cache là **cache hệ thống build**, được quản lý theo builder/driver.

Chúng có lifecycle khác nhau; lệnh prune build cache không nhất thiết xóa cache npm/Pip nằm trong named volume hoặc cache folder của người dùng.

### 5.3. Chính sách cache nên ưu tiên kiểm kê rồi mới dọn

Một quyết định hợp lệ có thể dùng các tiêu chí:

- Builder nào, owner/team nào đang dùng?
- Loại cache nào có thể tái tạo, có source registry và internet không?
- Age/last-used, size, cache share giữa nhiều project.
- Có buổi release/rollback/build ngay sau maintenance window?
- Host có vấn đề disk thật hay chỉ muốn “dọn cho sạch”?
- Có tối thiểu dung lượng cache cần giữ để build không bị suy giảm nghiêm trọng?

Lệnh như `docker builder prune`, `docker buildx prune`, `docker image prune` hoặc `docker system prune` đều có khả năng **xóa tài nguyên**; không dùng như bước đầu của báo cáo định kỳ. Một số lệnh có filters, keep-storage và prompts, nhưng semantics thay đổi theo phiên bản/driver và không phải luôn có “dry-run” portable đáng tin.

### 5.4. Không dùng `docker system prune --volumes` mặc định

```text
KHÔNG CHẠY NHƯ LỆNH BẢO TRÌ ĐỊNH KỲ:
docker system prune -a --volumes
docker volume prune
docker compose down --volumes
```

Những lệnh này có thể xóa images/volumes hoặc state của các project đang không chạy. “Unused” theo Docker metadata không phải “không còn giá trị nghiệp vụ”. Đặc biệt một database volume có thể đang **tạm ngừng container để bảo trì**, nhưng vẫn cần giữ dữ liệu để khởi động lại.

Nếu có chiến dịch dọn được phê duyệt, cần inventory, allowlist, backup, thời gian và scope cụ thể, rồi kiểm tra lại sau dọn. Với dữ liệu bền vững, ưu tiên quy trình lifecycle ở cấp owner thay vì prune toàn Engine.

## 6. Kiểm tra filesystem host: bytes, inode, đường mount và Docker Root Dir

### 6.1. Bắt đầu từ host chính xác

```bash
docker context show
docker info --format '{{.DockerRootDir}}'
docker system df -v
```

`DockerRootDir` là đường dữ liệu mà Docker Engine báo, không phải giấy phép truy cập/xóa file nội bộ. Với Docker Desktop/WSL2 hoặc remote daemon, `df` trên máy chạy CLI **không nhất thiết** phản ánh filesystem đang giữ Docker volumes. Cần đo đúng Engine host/VM và storage backend.

Trên Linux Docker host có quyền:

```bash
df -h
df -i
```

- `df -h`: filesystem bytes còn lại/đã dùng.
- `df -i`: inode còn lại/đã dùng; rất nhiều file nhỏ có thể làm cạn inode dù còn dung lượng bytes.
- Nếu Docker data-root, backup và app bind mounts nằm trên những partitions khác nhau, phải đánh giá từng partition.

### 6.2. Đọc `docker system df -v` đúng cách

```bash
docker system df
docker system df -v
```

Lệnh cung cấp góc nhìn Engine về image/container/volume/build cache tùy backend. Nhưng:

- Docker có thể dùng shared image layers; cộng kích thước của mọi image dễ **đếm trùng**.
- “Reclaimable” là ước tính kỹ thuật, **không** xác nhận tài nguyên an toàn về nghiệp vụ để xóa.
- Bind mounts và off-host storage có thể không được đếm trong phạm vi mong đợi.
- Disk bị đầy bởi OS files/backup dumps/Windows VM disk khác có thể không hiện trong Docker breakdown.

Do đó phải kết hợp với filesystem metrics và inventory.

### 6.3. Dùng `volume ls/inspect` nhưng không sửa raw mountpoint

```bash
docker volume ls --filter label=com.docker.compose.project=example-project
docker volume inspect example-project_db_data
```

`example-project_db_data` chỉ minh họa một tên volume; tên thực có thể khác do `-p`, `name:` hoặc external volume. Dùng `docker volume ls` và `docker inspect .Mounts` để xác minh source/owner trước khi dự báo/xóa.

Đối với local volume, `volume inspect` thường cho biết driver/mountpoint nhưng không nhất thiết trả tổng bytes của dataset. Với database, có thể dùng SQL metrics (`pg_database_size`, kích thước bảng/index) bên cạnh host filesystem metrics. Không dùng raw filesystem copy/delete với PGDATA đang chạy.

### 6.4. Đừng bỏ sót inode, quota và filesystems đã tách

| Triệu chứng | Kiểm tra | Điều cần tránh |
| --- | --- | --- |
| `No space left on device` nhưng `df -h` còn free | `df -i`, quota, mount type, namespace | Kết luận Docker báo sai |
| `docker system df` không lớn, host vẫn đầy | OS logs, backups, bind mounts, journal, other apps | Chạy prune toàn Engine |
| Volume DB lớn nhưng số record ít | WAL/index/bloat/maintenance | Xóa WAL thủ công |
| Image pulls thất bại | Docker Root Dir filesystem, inode/registry/network | Đổi image ngẫu nhiên |
| Build cache tăng sau CI | Builder store + image store + CI workspace | Dọn mọi shared builder không thông báo |
| Backups đầy partition | Backup staging/retention/off-host status | Xóa bản còn restore được cuối cùng |

## 7. Quy trình kiểm tra định kỳ: đo → so hạn mức → quyết định → ghi bằng chứng

Đây là quy trình chính của bài; **khác** một lần xử lý sự cố khi disk đã đầy.

### 7.1. Lịch đề xuất theo mức ảnh hưởng

| Chu kỳ | Việc rà soát | Kết quả |
| --- | --- | --- |
| Hằng ngày/tự động | Disk free bytes/inodes, container health, backup age, log/DB growth | Metrics + cảnh báo khi vượt ngưỡng |
| Hằng tuần | Docker system df, builder cache size, growth của logs/volumes, jobs lỗi | Danh sách nguồn tăng trưởng và owner |
| Hằng tháng | Capacity forecast 30–90 ngày, quota/retention, audit mounts, image/build cache policy | Quyết định mở rộng/dọn có phê duyệt |
| Trước nâng cấp | Disk headroom cho image mới, migration, temp files, rollback; bản backup gần nhất | GO/NO-GO checklist |
| Sau nâng cấp | Actual disk delta, log rate, images/cache mới, DB growth, health/backup | Biên bản chênh lệch và follow-up |
| Theo quý | Restore drill, retention compliance, xu hướng cost/storage, cải tiến cảnh báo | Bằng chứng khả năng phục hồi và chính sách mới |

Các chu kỳ chỉ là **khung khởi đầu**. Workload ghi dữ liệu nhanh có thể cần cảnh báo theo phút, còn lab nhỏ có thể rà ít hơn. Lịch phải bám tốc độ tăng, thời gian mở rộng storage và yêu cầu RPO/RTO.

### 7.2. Dữ liệu tối thiểu của mỗi biên bản

| Field | Ý nghĩa |
| --- | --- |
| `observed_at` | Thời điểm, timezone, khoảng số đo |
| `host/context` | Docker daemon/host identity, không chỉ máy CLI |
| `compose_project` | Project/service liên quan |
| `filesystem` | Mountpoint/volume driver và capacity |
| `bytes_free / inodes_free` | Headroom có thể sử dụng |
| `data_bytes` | Dataset/volume/DB size và nguồn đo |
| `docker_log_policy` | Driver/rotation/retention thực tế |
| `build_cache_bytes` | Builder đã chọn và phạm vi số đo |
| `backup_age/status` | Last validated backup/off-host copy/restore status |
| `growth_rate` | Chênh lệch so với kỳ trước, có ghi nguồn dữ liệu |
| `forecast/threshold` | Ngày dự báo chạm ngưỡng, điều kiện cảnh báo |
| `decision/owner` | Giữ nguyên, tối ưu, mở rộng, dọn theo approval |

Không đưa secrets, raw `docker inspect .Config.Env` hoặc dữ liệu riêng tư vào báo cáo công khai. Khi cần so sánh JSON effective config, trích **field không nhạy cảm**.

### 7.3. Capacity forecast đơn giản

Giả sử filesystem còn \(F\) GiB; muốn dành \(H\) GiB cho spike/backup/maintenance; tốc độ tăng trưởng trung bình \(g\) GiB/ngày và \(g>0\):

\[
T_{\mathrm{days}} \approx \frac{F-H}{g}
\]

Ví dụ **minh họa**, chưa phải số đo: còn 52 GiB, cần headroom 20 GiB và tăng 2 GiB/ngày, thì khoảng 16 ngày đến ngưỡng dự phòng. Nếu cần 10 ngày để nâng cấp ổ, phải bắt đầu hành động **trước** khi forecast xuống 10 ngày.

Nhưng tăng trưởng không luôn tuyến tính: PostgreSQL WAL, backup full, migration rebuild indexes và image pull có thể tạo đỉnh đột biến. Vì vậy phải thêm **peak reserve** theo workload, không chỉ dựa vào average.

### 7.4. Số đo có thể “giảm” nhưng rủi ro vẫn tăng

Một cache prune có thể làm `docker system df` đẹp hơn nhưng:

- Build sau đó phải tải lại dependencies, tốn thời gian/traffic.
- Rollback artifact image không còn local khi registry gặp sự cố.
- Database disk không giảm vì nằm ở filesystem khác.
- Backup vẫn chưa được chuyển off-host.

Review thành công được đánh giá bằng **rủi ro, khả năng tái tạo và headroom** chứ không phải số GB vừa xóa.

## 8. Lab: một stack có log rotation, dữ liệu tăng có giới hạn và build cache

Lab dùng **Python HTTP** để đọc số lượng file trong một named volume, một one-shot service `seed` để tạo một lượng dữ liệu giả cố định và một Dockerfile để minh họa cache build. Nó không cần PostgreSQL, vì mục đích là **đo và rà soát hạn mức**, không kiểm chứng SQL hoặc WAL. Sau khi nắm được phương pháp, bạn có thể áp dụng cho Compose stack thật có DB, API, Redis và worker.

### 8.1. Phạm vi an toàn

- **Chỉ dùng Docker Engine thử nghiệm** được phép tạo container, image và named volume.
- Project name `capacity-review-lab` phải chưa thuộc ứng dụng hoặc dữ liệu thật. Nếu đã có tài nguyên, hãy chọn tên riêng khác và thay nhất quán trong toàn bộ lab.
- Web chỉ bind `127.0.0.1:18085:8000` trên host; không publish Docker socket, DB port hoặc mount toàn filesystem host.
- Seed chỉ ghi vào named volume của lab, mỗi batch sinh **4 file × 256 KiB = 1 MiB** dữ liệu. Cần kiểm tra dung lượng trống trước khi chạy.
- Không chạy `docker system prune`, `docker builder prune` hay `down --volumes` để hoàn thành lab.
- Image `python:3.12-alpine` cần được pull; lần chạy đầu có thể tốn network và image disk.
- Lab không dùng password/secret thật, không sửa Docker daemon config, không đổi global logging driver.

Trước khi bắt đầu:

```bash
docker context show
docker compose version
docker system df

docker ps -a --filter label=com.docker.compose.project=capacity-review-lab
docker volume ls --filter label=com.docker.compose.project=capacity-review-lab
```

Nếu context đang trỏ remote/production Engine hoặc có tài nguyên mang project label này mà không rõ chủ sở hữu, **dừng lại**. `docker system df` chỉ đọc, còn `up`/`run` sẽ tạo tài nguyên; phải chọn đúng host trước.

### 8.2. Cây thư mục

Tạo một thư mục thử nghiệm rỗng, ví dụ `capacity-review-lab/`:

```text
capacity-review-lab/
├── compose.yaml
├── Dockerfile
└── app.py
```

Không cần thư mục dữ liệu host: named volume sẽ được Docker tạo và quản lý. Điều này giúp không viết nhầm vào `./data` của một repository thực.

## 9. File `app.py`: HTTP probe với số file và dung lượng

Tạo `app.py`:

```python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

DATA_DIR = Path("/data")


class Handler(BaseHTTPRequestHandler):
    def send_text(self, status: int, message: str) -> None:
        body = message.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        if self.path == "/healthz":
            self.send_text(200, "healthy\n")
            return

        if self.path == "/stats":
            files = sorted(DATA_DIR.glob("*.dat"))
            total = sum(path.stat().st_size for path in files)
            self.send_text(
                200, f"files={len(files)} bytes={total}\n"
            )
            return

        self.send_text(404, "not-found\n")

    def log_message(self, fmt: str, *args: object) -> None:
        print("ACCESS " + (fmt % args), flush=True)


print("web listening on 0.0.0.0:8000", flush=True)
ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

Hai điểm cần hiểu:

- `/stats` chỉ báo **số byte của các file `*.dat` ở một directory**. Nó **không** thay `df` hoặc quota filesystem và không đếm image cache, Docker log hay backup.
- `log_message` ghi access log ra stdout. Đây là nguồn được Docker `logging` thu thập; ta sẽ kiểm tra rotation metadata mà **không** cố tạo hàng gigabyte log.

Ứng dụng này không có xác thực và chỉ dành cho lab trên loopback. Không biến endpoint trả thông tin filesystem thành API production công khai.

## 10. Dockerfile: tạo image thử nghiệm và một điểm thay đổi cache

Tạo `Dockerfile`:

```dockerfile
FROM python:3.12-alpine

ARG BUILD_MARK=initial
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /opt/app
COPY app.py /opt/app/app.py

RUN mkdir -p /data \
    && printf '%s\n' "$BUILD_MARK" > /opt/app/build-mark.txt

USER 10001:10001
EXPOSE 8000
CMD ["python", "-u", "/opt/app/app.py"]
```

Đặc điểm:

- `ARG BUILD_MARK` tham gia một bước `RUN` trong quá trình build. Khi đổi mark và build lại, builder có thể tạo kết quả/cache khác.
- `PYTHONDONTWRITEBYTECODE=1` ngăn Python tạo `__pycache__`; thuận tiện với rootfs read-only.
- `/data` được tạo trước trong image, sau đó gắn một named volume read-only cho service `web`.
- Web chạy với UID 10001, chỉ **đọc** dữ liệu của lab; job `seed` là container riêng thực hiện thao tác ghi vào volume.
- Lệnh build cần image/base và network phù hợp. Một layer mới có thể chỉ rất nhỏ; đừng mong cache tăng đúng một kích thước cố định sau mỗi mark.

Trong pipeline sản xuất, image cần được build/test/push/pin theo digest hoặc release artifact được quản lý; tag và build arg này chỉ phục vụ lab.

## 11. `compose.yaml` đầy đủ: service web và seed theo profile

```yaml
services:
  web:
    build:
      context: .
      dockerfile: Dockerfile
    image: capacity-review-web:lab
    ports:
      - "127.0.0.1:18085:8000"
    read_only: true
    user: "10001:10001"
    mem_limit: 128m
    pids_limit: 64
    tmpfs:
      - /tmp:size=16m
    volumes:
      - type: volume
        source: review_data
        target: /data
        read_only: true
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
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 3s
    logging:
      driver: "local"
      options:
        max-size: "2m"
        max-file: "2"
    restart: "no"

  seed:
    profiles: ["maintenance"]
    image: python:3.12-alpine
    environment:
      BATCH_ID: "${BATCH_ID:-round-a}"
    volumes:
      - type: volume
        source: review_data
        target: /data
    read_only: true
    tmpfs:
      - /tmp:size=16m
    command:
      - python
      - -u
      - -c
      - |
        import os
        import re
        from pathlib import Path

        batch = os.environ.get("BATCH_ID", "round-a")
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,24}", batch):
            raise SystemExit("BATCH_ID must be 1-24 safe characters")

        folder = Path("/data")
        per_file = 256 * 1024
        count = 4
        for number in range(count):
            target = folder / f"{batch}-{number:02d}.dat"
            try:
                with target.open("xb") as output:
                    output.write(b"x" * per_file)
                print(f"CREATED {target.name} {per_file}", flush=True)
            except FileExistsError:
                print(f"EXISTS {target.name}; left unchanged", flush=True)
        print("SEED_COMPLETE", flush=True)
    logging:
      driver: "local"
      options:
        max-size: "2m"
        max-file: "2"
    restart: "no"

volumes:
  review_data:
```

### 11.1. Tại sao thiết kế như vậy?

| Thành phần | Mục đích |
| --- | --- |
| `web` | API đọc volume và phát logs để quan sát |
| `seed` với profile `maintenance` | Job thủ công, không tự khởi động cùng `up web` |
| `BATCH_ID` được kiểm tra regex | Không cho dữ liệu đầu vào trở thành path traversal hoặc tên file dài tùy ý |
| `4 × 256 KiB` | Giới hạn số byte mới mỗi batch, tránh tạo file khổng lồ |
| `open("xb")` | Chỉ tạo file chưa tồn tại; không ghi đè file có tên trùng |
| Named volume `review_data` | Tách dữ liệu lab khỏi project source và container writable layer |
| `web.volumes.read_only` | Web chỉ đọc, seed có nhiệm vụ ghi |
| `read_only` + `tmpfs` | Không dùng writable container layer làm nơi lưu business data |
| `local` log driver | Có rotation cho stdout/stderr của hai service |
| `mem_limit`/`pids_limit` | Minh họa resource limits **không phải** disk quota |

Lệnh `seed` vẫn có khả năng thay đổi dữ liệu trong **named volume của lab**; bạn chỉ được chạy sau khi xác minh project name và volume owner. `read_only: true` của container `seed` khóa rootfs, nhưng **không** làm mount `/data` thành read-only.

Đoạn code chỉ giới hạn **dữ liệu mà script này sinh ra**. Nó không đặt hard quota lên volume: những process khác có quyền ghi vẫn có thể thêm dữ liệu. Không dùng nó làm cơ chế kiểm soát upload production.

### 11.2. `profiles` không phải bảo vệ quyền truy cập

Profile `maintenance` giúp `seed` không được khởi động trong `up web` thông thường. Nhưng một người có quyền Docker daemon vẫn có thể gọi service theo tên hoặc mở profile.

Đừng xem profiles là role-based access control. Với production, job tạo/xóa dữ liệu cần quyền hạn, review, audit và cơ chế identity riêng.

## 12. Lab A — kiểm tra mô hình rồi dựng web

### 12.1. Kiểm tra YAML và config hiệu lực

Trong thư mục `capacity-review-lab`:

```bash
docker compose -p capacity-review-lab -f compose.yaml config --quiet
docker compose -p capacity-review-lab -f compose.yaml config
```

Khi đọc output, xác minh:

- `web` có đúng một published port `127.0.0.1:18085:8000`.
- `review_data` là named volume, không có bind source `./data` trên host.
- `web` mount `/data` read-only; `seed` có mount writable.
- `logging.driver=local`, `max-size=2m`, `max-file=2`.
- `web.mem_limit=128m` và `pids_limit=64`; **chúng không giới hạn disk**.
- `seed` có profile `maintenance`, không tham gia `up web` theo mặc định.

Lệnh `config --quiet` không tự tạo volume, image hay container, không chứng minh host port đang rảnh hoặc filesystem còn chỗ; kiểm tra host/context và project owner ở phần 8 trước.

### 12.2. Build với mark đầu tiên

```bash
docker compose -p capacity-review-lab -f compose.yaml \
  build --build-arg BUILD_MARK=round-a web

docker system df -v
```

Kỳ vọng image `capacity-review-web:lab` được tạo từ Dockerfile của lab; cache build có thể xuất hiện/tăng theo BuildKit backend, lần build trước đó và trạng thái cache. **Không** yêu cầu cache tăng chính xác 1 MiB hoặc bất kỳ con số cố định nào.

### 12.3. Khởi động và kiểm tra web

```bash
docker compose -p capacity-review-lab -f compose.yaml \
  up -d --wait --wait-timeout 90 web

docker compose -p capacity-review-lab -f compose.yaml ps -a

curl -fsS http://127.0.0.1:18085/healthz
curl -fsS http://127.0.0.1:18085/stats
```

Đầu tiên `/stats` thường trả:

```text
files=0 bytes=0
```

với một named volume hoàn toàn mới. Nếu khác, dừng và xác minh ownership của volume/project; có thể đây không phải lab rỗng.

`--wait` chờ trạng thái running/healthy theo Compose healthcheck; không phải kiểm tra tính chính xác của dữ liệu trong volume. Trên PowerShell, dùng `curl.exe` nếu `curl` là alias. Nếu CLI chưa hỗ trợ `--wait`, có thể dùng `up -d web` rồi theo dõi `ps`/health, không giả định ngủ một số giây là đủ.

### 12.4. Đối chiếu cấu hình runtime với YAML

Bash/zsh:

```bash
web_id="$(docker compose -p capacity-review-lab \
  -f compose.yaml ps -q web)"

docker inspect --format '{{json .HostConfig.LogConfig}}' "$web_id"
docker inspect --format '{{json .Mounts}}' "$web_id"
docker inspect --format '{{.HostConfig.Memory}}' "$web_id"
docker inspect --format '{{.HostConfig.PidsLimit}}' "$web_id"
docker inspect --format '{{.HostConfig.ReadonlyRootfs}}' "$web_id"
```

Trên PowerShell 5.1, chạy `docker compose -p capacity-review-lab -f compose.yaml ps -q web` để lấy container ID, gán bằng `$webId = ...` rồi dùng `docker inspect --format ... $webId`.

Đọc:

- `HostConfig.LogConfig.Type` và `Config`: driver `local` cùng options.
- `Mounts`: `Type=volume`, `Destination=/data`, mount cho `web` có `RW=false`.
- `HostConfig.Memory` là bytes memory limit đã áp, không phải dung lượng volume.
- `HostConfig.PidsLimit` và `ReadonlyRootfs` đúng thiết kế.

**Nếu `config` đúng nhưng inspect sai**, container có thể chưa recreate, dùng Engine context khác hoặc project name/file set không nhất quán. `restart` không phải giải pháp mặc định để cập nhật cấu hình logging/mount.

## 13. Lab B — thực hiện hai kỳ rà soát dữ liệu cách nhau một batch

### 13.1. Kỳ 0: ghi baseline trước thay đổi

Trong terminal:

```bash
docker system df
docker system df -v
docker volume ls \
  --filter label=com.docker.compose.project=capacity-review-lab

curl -fsS http://127.0.0.1:18085/stats
```

Trong biên bản, ghi thời điểm, tên Engine context, tên volume thật, các mốc Docker Engine báo và endpoint `/stats`. Các số `docker system df` là **tổng Engine**: nếu host có project khác hoạt động, nó không tự biểu diễn chính xác chi phí riêng của lab.

### 13.2. Kỳ 1: sinh dữ liệu vòng A

Chạy job one-shot với profile:

```bash
docker compose -p capacity-review-lab \
  --profile maintenance -f compose.yaml \
  run --rm --no-deps seed

curl -fsS http://127.0.0.1:18085/stats
```

Vì `BATCH_ID` mặc định là `round-a`, một volume mới phải có 4 file, mỗi file 262.144 bytes:

```text
files=4 bytes=1048576
```

Nếu số khác, kiểm tra output `CREATED`/`EXISTS`, named volume thực sự, quyền và file cũ. Đừng xóa cả volume để “đưa báo cáo về số đẹp”.

### 13.3. Kỳ 2: chỉ thêm một batch có tên mới

```bash
docker compose -p capacity-review-lab \
  --profile maintenance -f compose.yaml \
  run --rm --no-deps -e BATCH_ID=round-b seed

curl -fsS http://127.0.0.1:18085/stats
```

Khi cả hai batch mới và không có files khác:

```text
files=8 bytes=2097152
```

Chênh lệch dữ liệu logic của lab là **1 MiB**. Nhưng dung lượng filesystem thực có thể thay đổi khác vì filesystem blocks, metadata, Docker volume overhead và các process khác. Chỉ so `/stats` với chính định nghĩa của nó, không lấy đó làm tổng Disk Usage.

### 13.4. Lặp lại batch không tạo thêm dữ liệu

```bash
docker compose -p capacity-review-lab \
  --profile maintenance -f compose.yaml \
  run --rm --no-deps -e BATCH_ID=round-b seed

curl -fsS http://127.0.0.1:18085/stats
```

Job dùng `open("xb")` nên in `EXISTS` cho file cũ và không ghi đè. Khi lặp lại, `/stats` lý tưởng không tăng nếu không có thay đổi ngoài ý muốn.

Mẫu này chỉ minh họa **idempotency cho file generator**; sản phẩm thực cần xử lý concurrency, atomic writes, quota, rollback, failure mid-batch và consistency ở cấp nghiệp vụ.

### 13.5. Tạo bảng biên bản hai kỳ

| Field | Baseline | Sau vòng A | Sau vòng B |
| --- | --- | --- | --- |
| Project/context | Điền theo host | Giữ nguyên | Giữ nguyên |
| `/stats files` | 0 (mới) | 4 | 8 |
| `/stats bytes` | 0 (mới) | 1.048.576 | 2.097.152 |
| Engine Docker bytes used | Tự đo | Tự đo | Tự đo |
| Disk free bytes/inodes | Tự đo đúng host | Tự đo | Tự đo |
| Logging driver/options | `local / 2m / 2` | Không đổi | Không đổi |
| Cache build size | Đo theo builder | Không cần đổi | Đo lại |
| Quyết định | Baseline | Mức tăng có chủ đích | Giữ dữ liệu, không cần prune |

Đây là bảng **đối chứng cho một workload có giới hạn cứng**, không phải ngưỡng production. Nếu một hệ thống thật tăng 1 MiB nhưng số giao dịch tăng bất thường hoặc backup thất bại, vẫn cần điều tra.

## 14. Lab C — tạo logs ở mức an toàn, kiểm tra rotation mà không làm đầy host

### 14.1. Phát sinh vài access logs

```bash
curl -fsS http://127.0.0.1:18085/healthz
curl -fsS http://127.0.0.1:18085/stats
curl -fsS http://127.0.0.1:18085/stats

docker compose -p capacity-review-lab -f compose.yaml \
  logs --timestamps --tail=30 web
```

Kỳ vọng thấy một số dòng `ACCESS ...` từ ứng dụng Python. Không cần cố tạo hơn 2 MiB logs để “thấy rotation diễn ra”: trong bài này **đọc đúng model và runtime LogConfig** đã là bằng chứng cấu hình. Kiểm tra hành vi rotation dưới tải cao chỉ nên làm trên Engine sandbox riêng có quota/disk monitoring.

### 14.2. Ranh giới của kết quả

`docker compose logs` chỉ cho thấy logs Docker có thể truy cập qua driver. Nó không đo:

- File logs riêng ứng dụng có thể ghi ra volume.
- PostgreSQL WAL hoặc database transaction logs.
- Logs trên host của cron/systemd timer.
- Logs đã ship tới hệ thống ngoài host.

Nếu Docker container bị xóa hoặc log driver rotate files cũ, lịch sử local có thể mất. Thiết kế production cần log shipping/retention theo chính sách.

### 14.3. Điều gì xảy ra khi sửa logging trong YAML?

Giả sử đổi `max-size` từ `2m` lên `4m` và chỉ chạy `docker compose restart web`. `inspect HostConfig.LogConfig` có thể vẫn phản ánh container cũ. Thay đổi logging cần **tạo lại container theo đúng Compose model** khi được phép, không chỉ restart.

Đừng thực hiện recreate trên service production chỉ để thí nghiệm rotation; lên lịch maintenance window/rollout theo chính sách nếu có ảnh hưởng.

## 15. Lab D — xem BuildKit cache và image sau hai lượt build

### 15.1. Chụp thông tin builder trước khi đổi build argument

```bash
docker buildx ls
docker system df
docker system df -v

# Tùy Docker/Buildx version, có thể hỗ trợ:
docker buildx du
```

Nếu lệnh `docker buildx du` không được CLI hỗ trợ hoặc builder driver không cung cấp dữ liệu theo cách dự kiến, ghi nhận **không khả dụng** thay vì bịa cache size. Nên phân biệt:

- **Builder hiện đang được chọn**, được đánh dấu trong `docker buildx ls`.
- Cache records được builder hiện tại giữ.
- Images mà `docker images`/Engine nhìn thấy.
- Named volumes và Docker logs của container đã tạo.

Build cache có thể nằm trong một builder container/volume riêng, ở Docker Engine store hoặc trong hệ thống remote. Không coi cache của một builder là toàn bộ build storage của host.

### 15.2. Rebuild cùng Dockerfile với mark B

```bash
docker compose -p capacity-review-lab -f compose.yaml \
  build --build-arg BUILD_MARK=round-b web

docker system df -v
docker buildx ls
```

Bạn đã thay một input của lệnh `RUN`, vì vậy builder có thể phải tính lại một phần cache/layer. Nhưng:

- Số GB tăng có thể rất nhỏ hoặc không rõ trong output do cache shared/deduplicated/garbage-collected.
- Tag `capacity-review-web:lab` có thể được cập nhật sang image vừa build.
- **Container `web` đang chạy không tự đổi image** chỉ vì `docker compose build` tạo image mới.
- `docker buildx du` chỉ phản ánh builder được chọn; nếu build command dùng backend khác, số đo có thể khác.

Để hiểu trạng thái đang chạy, kiểm tra:

```bash
web_id="$(docker compose -p capacity-review-lab \
  -f compose.yaml ps -q web)"

docker inspect --format '{{.Config.Image}}' "$web_id"
docker inspect --format '{{.Image}}' "$web_id"
docker image inspect capacity-review-web:lab \
  --format '{{.Id}}'
```

`Config.Image` là tên tham chiếu trong container, `.Image` là image ID tại lúc container được tạo. Image tag hiện tại có thể trỏ tới ID mới. Nếu hai ID khác nhau, đó không phải lỗi storage: nó cho thấy **image artifact đã đổi trong khi container chưa recreate**.

### 15.3. Có nên prune để thấy số lượng cache giảm?

**Không cần.** Bài chỉ yêu cầu quan sát và ghi chi phí/ảnh hưởng của build. Không chạy `docker builder prune` hoặc `docker system prune` trên host dùng chung để tạo một con số “trước/sau” đẹp.

Nếu nhóm thực sự cần dọn cache theo kế hoạch:

1. Xác định builder và owner.
2. Chụp hiện trạng image/cache/rollback artifacts.
3. Kiểm tra disk pressure, thời gian build lại và registry/network.
4. Chỉ chọn phạm vi tài nguyên đã được phê duyệt, có biện pháp phục hồi build cache nếu cần.
5. Theo dõi thời gian build, disk headroom và lỗi sau dọn.

Một builder cache có thể vô hại khi host còn chỗ và phục vụ build thường xuyên. Ngược lại, cache giữ quá nhiều trên disk áp lực cao nên được giới hạn/GC theo policy, không phải bằng lệnh xóa toàn Engine không có ownership.

## 16. Lab E — đo filesystem và nhận diện volume thật

### 16.1. Xem Docker volume theo project label

```bash
docker volume ls \
  --filter label=com.docker.compose.project=capacity-review-lab

web_id="$(docker compose -p capacity-review-lab \
  -f compose.yaml ps -q web)"

docker inspect --format '{{json .Mounts}}' "$web_id"
```

Bạn cần tìm mount:

```text
Type:        volume
Destination: /data
RW:          false       (đối với service web)
Source:      Docker-managed volume mountpoint
```

Volume tên thực thường là `capacity-review-lab_review_data`, nhưng cần dựa trên danh sách Engine, không tự suy với những project có `name:`, `external: true` hoặc Docker context khác.

Với local volume:

```bash
docker volume inspect capacity-review-lab_review_data
```

Lệnh `inspect` cho metadata như driver/mountpoint/labels, **không đảm bảo trả số byte dữ liệu do ứng dụng đang lưu**. Trong lab, `/stats` cho một số byte chính xác trong phạm vi `*.dat` mà app định nghĩa.

### 16.2. Xem dung lượng Engine

```bash
docker system df
docker system df -v
docker info --format '{{.DockerRootDir}}'
```

Đừng lấy `docker system df -v` là số đo **riêng** của named volume lab khi Engine còn các project khác. Ghi rõ đây là **Engine-wide observation**.

### 16.3. Xem bytes và inode trên Linux Docker host

Nếu đang trực tiếp trên **Linux host chạy daemon**:

```bash
df -h
df -i
```

Với Docker Desktop, Docker Engine có thể chạy trong VM; các lệnh này ở host OS/WSL terminal có thể hiển thị filesystem **khác** nơi Docker volume thực sự nằm. Nếu không có quyền xem VM/host filesystem, ghi rõ giới hạn quan sát; không khẳng định `df` trên laptop là disk capacity của daemon.

Trên Windows/WSL, bạn có thể cần dashboard của Docker Desktop/WSL VM/host monitoring. Không tự sửa VHDX hoặc thư mục Docker data-root để lấy dung lượng trong lab.

### 16.4. So các số đo trước và sau

| Số liệu | Có thể thay đổi khi seed? | Có thể thay đổi khi build? | Đọc đúng phạm vi |
| --- | --- | --- | --- |
| `/stats bytes` | Có, +1 MiB/batch mới | Không đáng kể do không đổi data | Chỉ file `*.dat` trong `/data` |
| `docker system df` local volumes | Có thể tăng | Thường không từ seed khác builder | Docker-managed volumes trên Engine |
| `docker system df` images | Không nhất thiết | Có thể tăng/giảm do image/layer | Images/shared layers |
| Builder cache | Không trực tiếp | Có thể thay đổi | Builder được chọn/backend |
| Host `df -h` | Có thể giảm free | Có thể giảm free | Filesystem cụ thể, gồm các tác nhân khác |
| Host `df -i` | Có thể giảm inode free | Có thể đổi | Inode theo filesystem |
| Docker stdout log usage | Có ít logs khi gọi HTTP/job | Có thể có logs build khác location | Driver logs và retention riêng |

Số đo “giảm free 2 MiB” trong khi app ghi 1 MiB không nhất thiết là bug: filesystem allocation, container metadata, image changes hoặc process khác có thể đóng góp. Dùng thời điểm đo, phạm vi và trend; không cố làm các cột bằng nhau.

## 17. Từ phép đo đến hạn mức vận hành cho dữ liệu, logs và cache

### 17.1. Định nghĩa capacity budget theo nhóm

Ví dụ **giả định** cho một host ứng dụng nội bộ:

| Nhóm | Hiện trạng | Budget/retention minh họa | Owner | Hành động khi chạm ngưỡng |
| --- | ---: | --- | --- | --- |
| PostgreSQL DB/WAL | 18 GiB | Cần dự báo growth, reserve cho WAL/migrations | DBA/app owner | Review query/retention/backup và mở rộng |
| Uploads | 8 GiB | Lifecycle theo nghiệp vụ, không tự xóa | Product owner | Chuyển object storage/retention có đồng bộ DB |
| Docker stdout logs | 0,8 GiB | Rotation mỗi container và central retention | Platform | Giảm log rate/kiểm tra collector |
| BuildKit cache | 12 GiB | GC theo age/size và lịch build | CI/platform | Review builder, chỉ dọn cache đã phê duyệt |
| Images rollback | 6 GiB | Giữ số phiên đã duyệt cho rollback | Release owner | Xóa artifact thật sự ngoài policy |
| Local backups | 15 GiB | Tạm giữ theo bản off-host đã xác minh | Backup owner | Chuyển off-host, retention an toàn |
| Filesystem headroom | 20 GiB | Reserve peak migration/backup và tăng trưởng | Infra owner | Bổ sung storage trước khi đủ thấp |

Số trên **không phải thông số Docker Compose** và không tự được Docker thực thi. Nó là **tài liệu budget** để quyết định chính sách/logging/GC/filesystem quota và alert, phải hiệu chỉnh theo workload.

### 17.2. Đặt chính sách báo động hai chiều

Không chỉ cảnh báo “đã vượt 90%”. Nên có:

- **Ngưỡng hiện tại:** disk free bytes, inode free, log disk share, builder cache size.
- **Tốc độ tăng:** bytes/ngày hoặc tuần, file count tăng, WAL generation.
- **Lead time:** mất bao lâu để tăng disk, mở rộng volume, chuyển backup, xử lý incident.
- **Peak reserve:** dung lượng tạm cho image pull, DB migration/restore, backup archive và rollback.
- **Điều kiện hết alert:** có headroom an toàn và nguồn tăng trưởng đã được xử lý, không chỉ xóa vài file để xuống dưới ngưỡng tức thời.

Ví dụ dự báo 14 ngày tới ngưỡng nhưng cần 10 ngày để có storage mới → đây đã là **cảnh báo hành động**, dù free capacity hiện tại chưa thấp.

### 17.3. Giới hạn dữ liệu định kỳ phải gắn với quy tắc nghiệp vụ

Đối với dữ liệu sử dụng lâu dài:

1. Chỉ định nguồn sự thật và phân loại dữ liệu.
2. Kiểm tra retention/compliance.
3. Định nghĩa archive/export, backup và restore trước khi delete.
4. Chạy dry-run báo số bản ghi/files dự kiến ảnh hưởng nếu công cụ hỗ trợ.
5. Có approval của data owner.
6. Sau retention job, kiểm tra app behavior, backup freshness và space reclaimed thực tế.

Một lệnh `find ... -mtime +N -delete` có thể phá ứng dụng nếu thư mục chứa cả references chưa được cập nhật. Hãy áp cleanup tại lớp hiểu dữ liệu, không dùng Docker prune để làm retention nghiệp vụ.

## 18. Rà soát trước nâng cấp: dự toán chỗ trống cho rollback và migration

### 18.1. Nâng cấp image cần nhiều chỗ hơn kích thước image mới

Khi pull image mới, host có thể tạm giữ:

- Image đang chạy để rollback.
- Image mới, các layers chỉ chia sẻ được một phần.
- Build cache mới do CI hoặc build tại host.
- Application logs tăng trong lúc rollout.
- Các file temporary/migrations.
- Snapshot/backup staging hoặc export để có đường phục hồi.

Nếu team chỉ tính “image mới thêm 500 MiB” nhưng migration build index tạm cần 10 GiB, deployment có thể fail dù `docker compose config --quiet` đạt.

### 18.2. Preflight GO/NO-GO

| Điều kiện | GO khi | NO-GO khi |
| --- | --- | --- |
| Image/artifact | Digest/release đã kiểm thử và có nguồn pull | Registry unavailable/tag chưa phê duyệt |
| Docker model | Đúng `-f`, env, project, mounts, limits/log policy | Service trỏ nhầm volume/path hoặc port |
| Disk headroom | Đủ peak theo kế hoạch cộng reserve | Dự báo không đủ chỗ cho backup/migration |
| Inodes | Đủ cho workload và files tạm | Inode pressure, không giải quyết được kịp |
| Database | Backup gần nhất, migration plan, compatibility | Không có rollback/backup tương thích |
| Build cache | Hiểu builder, không phụ thuộc cache duy nhất | Dọn cache khiến rebuild không khả thi |
| Logs/monitoring | Có alert và lưu evidence | Không phát hiện được failure hoặc log volume bùng nổ |
| Owner/approval | Người chịu trách nhiệm ký duyệt | Không xác nhận được ownership resource |

**Không dọn DB volumes hoặc rollback images chỉ để đủ chỗ cho image mới mà chưa có kế hoạch phục hồi.** Nếu không đủ headroom, mở rộng storage hoặc đổi thời điểm/kiến trúc triển khai.

### 18.3. Sau nâng cấp cần kiểm tra chênh lệch

Với cùng Docker context và project:

```bash
docker compose -p myproject -f compose.yaml ps -a
docker compose -p myproject -f compose.yaml logs --tail=50
docker system df -v
```

Chỉ là ví dụ lệnh; logs có thể chứa dữ liệu nhạy cảm. Trong báo cáo thật, chỉ lưu các field đã redacted:

- Image ID/digest trước–sau.
- Kích thước image/cache changes theo phạm vi builder.
- Disk free/inodes trước–sau và vài giờ sau khi ổn định.
- Data volume size/DB WAL growth.
- Restart/health/error rate và log volume.
- Backup status và khả năng rollback.

Nếu sau nâng cấp log rate tăng mạnh, đừng chỉ tăng `max-file`. Có thể một lỗi ứng dụng sinh log liên tục và sử dụng hết disk trong vài giờ.

## 19. Chu trình bảo trì mẫu cho một host Compose đang phục vụ ứng dụng

### 19.1. Chuẩn bị

Xác định:

1. Host/context, đúng project và danh sách Compose files.
2. Các volume và bind sources có giá trị nghiệp vụ.
3. Người nhận báo cáo và quyền quyết định cleanup.
4. Backup freshness/restore evidence, change window và traffic.
5. Các alert hiện có, filesystem capacity, peak reserve.

Không dùng một script trên Engine chia sẻ để quét/xóa resources của tất cả teams mà chưa có quyền.

### 19.2. Chỉ đọc, xác minh và ghi nhận

```bash
docker context show
docker system df -v
docker buildx ls
docker volume ls
docker ps -a
```

Đây là mẫu **inventory toàn Engine** nên có thể hiện tên project của các teams khác; hãy tuân thủ quyền truy cập và giới hạn phạm vi chia sẻ báo cáo. Sau đó scoped theo project:

```bash
docker ps -a --filter label=com.docker.compose.project=myproject
docker volume ls --filter label=com.docker.compose.project=myproject
```

`myproject` là placeholder; cần thay bằng project được xác minh. Với service cụ thể, kiểm tra effective `config` và `inspect` của container.

### 19.3. Review theo loại nguồn

| Câu hỏi | Nếu “Không biết” thì |
| --- | --- |
| Volume nào giữ dữ liệu người dùng? | Không xóa volume, lập inventory và owner |
| Logger nào đang active trên container? | Inspect LogConfig, không sửa raw log files |
| Build cache có thuộc shared builder? | Không prune, xác định team và job owner |
| Backup gần nhất off-host và restore được? | Chặn delete/upgrade dữ liệu rủi ro |
| Disk nào đang bị áp lực? | Kiểm tra đúng mountpoint/Engine host, không dọn nhầm |
| Rollback image có còn tại registry không? | Giữ image/local artifact theo policy |
| Nếu cleanup thất bại thì hoàn nguyên bằng gì? | Chưa đủ điều kiện thực hiện cleanup |

### 19.4. Phê duyệt và thực thi

Một yêu cầu cleanup hợp lệ nên ghi:

- Phạm vi resource cụ thể và owner.
- Dung lượng dự kiến thu hồi, cách đo sau khi xong.
- Tiêu chí chọn resource (age/usage/labels), ngoại lệ phải giữ.
- Backup và khả năng tái tạo.
- Người thực thi, thời gian, phê duyệt.
- Cách phát hiện tác động và rollback/built-from-source.

**Đừng tự động hóa prune toàn Engine chỉ vì cron cho phép chạy theo giờ.** Tự động GC cache có thể phù hợp nhưng cần cấu hình một builder riêng, ngưỡng giữ và kiểm tra định kỳ.

### 19.5. Đóng vòng phản hồi

Sau bảo trì:

1. Thu số đo mới trên **cùng host/filesystem/builder**.
2. Kiểm tra containers, health và integration smoke tests.
3. Xác minh backup jobs tiếp tục chạy và không mất credential/artifact.
4. Ghi dung lượng thực sự được giải phóng hoặc lý do không có thay đổi.
5. Cập nhật forecast và lịch kiểm tra tiếp theo.
6. Rà lại nguyên nhân tăng trưởng nếu sự cố lặp.

Thành công là **cải thiện headroom mà không đánh đổi dữ liệu, phục hồi hay tính tái tạo**.

## 20. Tự động hóa báo cáo chỉ đọc, không tự chạy prune

### 20.1. Vì sao nên tách báo cáo khỏi hành động xóa?

Một job rà soát định kỳ thường cần đọc status, dung lượng và cảnh báo. Nếu cùng job tự xóa image, cache và volume khi qua ngưỡng, một lỗi lựa chọn project hoặc một phiên container tạm dừng có thể làm mất resource cần phục hồi.

Mô hình an toàn:

```text
Collector / scheduler
  -> Đọc metrics, inventory và capacity trend
  -> Tạo báo cáo + cảnh báo
  -> Owner phân loại dữ liệu cần giữ/dọn
  -> Approval + runbook có phạm vi
  -> Thực thi bảo trì riêng
  -> Đo lại và lưu biên bản
```

Việc thu thập thông tin có thể tự động; quyết định xóa dữ liệu hoặc thay logging/volume/daemon config cần kiểm soát quyền riêng.

### 20.2. Mẫu script báo cáo cho Linux host

Đoạn dưới **chỉ đọc** và có thể lưu thành `review-capacity.sh` trong môi trường thực hành được phép. Nó không tạo, dừng hay xóa container:

```bash
#!/usr/bin/env bash
set -Eeuo pipefail

project="${1:-capacity-review-lab}"

# Tránh chuỗi rỗng/cú pháp project name bất thường trong báo cáo.
if ! [[ "$project" =~ ^[a-z0-9][a-z0-9_-]{0,62}$ ]]; then
  echo "Invalid Compose project name" >&2
  exit 2
fi

printf 'review_utc=%s\n' "$(date -u +%FT%TZ)"
printf 'docker_context=%s\n' "$(docker context show)"
printf 'compose_project=%s\n' "$project"

echo '--- Docker server identity ---'
docker info --format 'engine={{.ServerVersion}} os={{.OperatingSystem}} root={{.DockerRootDir}}'

echo '--- Docker disk summary (Engine-wide) ---'
docker system df
docker system df -v

echo '--- Builders (Engine/builder scope may differ) ---'
docker buildx ls

echo '--- Scoped containers ---'
docker ps -a --filter "label=com.docker.compose.project=$project"

echo '--- Scoped volumes ---'
docker volume ls --filter "label=com.docker.compose.project=$project"

echo '--- CLI host filesystem (may differ from Docker daemon host) ---'
df -h
df -i

echo 'REVIEW_READ_ONLY_COMPLETE'
```

**Hạn chế cần được ghi ngay trong báo cáo:**

- `docker system df` và `buildx ls` có thể hiển thị tài nguyên **toàn Engine** hoặc builder không chỉ thuộc một project. Không dùng chúng như số GB riêng của project.
- `df -h`/`df -i` chạy ở **máy chạy script**. Nếu Docker Engine remote hoặc Docker Desktop VM, số đo này **không nhất thiết là filesystem chứa Docker Root Dir**.
- Job chỉ ghi trạng thái/số đo, **không tính trend nếu chưa có báo cáo kỳ trước** và không xác minh backup. Phải nối với monitoring/storage inventory thực tế nếu dùng production.
- `docker info` có thể lộ một số metadata hạ tầng; cần kiểm soát vị trí lưu report, quyền đọc, thời gian giữ.
- Nếu `docker buildx ls` không có trên phiên Docker CLI, cần xử lý tương thích riêng, không giả định script tự động chạy trên mọi bản Docker.

### 20.3. Chạy script theo lịch

Với Linux host scheduler, có thể dùng cron hoặc systemd timer đã được phê duyệt; ví dụ một lịch chạy mỗi tuần:

```cron
0 7 * * 1 /usr/local/sbin/review-capacity.sh capacity-review-lab
```

Lịch trên chỉ là **ví dụ**, không tự có mặt trên host và không tự tạo báo cáo lưu dài hạn. Một job production cần PATH, Docker context/credentials và quyền đọc Engine xác định; output được gửi tới metrics store/báo cáo an toàn; exit code và “last successful run” có cảnh báo; kiểm soát chạy trùng, retry và thời gian thực thi.

Với Windows host, công cụ scheduler và lệnh `df` khác; có thể dùng monitoring Docker Desktop/Windows hoặc collector ở đúng Linux Engine/VM theo chính sách.

### 20.4. Dùng JSON config để rà soát policy, không dump secrets

Nếu CI có `jq` và muốn xác minh logger trên **bài lab**:

```bash
docker compose -p capacity-review-lab \
  -f compose.yaml config --format json |
  jq -e '
    .services.web.logging.driver == "local"
    and .services.web.logging.options["max-size"] == "2m"
    and .services.web.logging.options["max-file"] == "2"
    and .services.web.read_only == true
    and (.services.web.mem_limit != null)
    and ((.services.web.volumes // []) | any(
      .type == "volume" and
      .target == "/data" and
      .read_only == true
    ))
  ' >/dev/null
```

Nếu biểu diễn JSON options khác theo Compose version, cần đối chiếu `docker compose config --format json` trên phiên đó. Đây là **mẫu policy** cho service lab, không thay validate filesystem hoặc metric disk. Một số service thật có environment values nhạy cảm; tránh in nguyên model JSON vào CI logs.

## 21. Kịch bản vận hành: host gần đầy sau nhiều đợt release

### 21.1. Tình huống

Host A có API và database. Các release images được push hằng ngày, CI đôi khi build trực tiếp trên host, logs API tăng do debug và database WAL có thời gian tăng nhanh do một job đồng bộ lỗi. Bảng điều khiển báo:

```text
Disk used: 84% (tăng 3% trong 24 giờ)
Inodes:    64%
DB health: healthy
Backup:    có bản local mới, off-host transfer chậm
BuildKit:  cache có nhiều records cũ
Logs:      API tăng mạnh sau release gần nhất
```

**Chỉ là tình huống giả định**, không phải số đo thật từ công ty hoặc máy người đọc.

### 21.2. Cách điều tra sai

- Chạy `docker system prune -a --volumes` để “thu hồi nhanh nhất”.
- Xóa thủ công `pg_wal` vì trông rất lớn.
- Tăng `max-file` để lưu nhiều logs hơn mà không hiểu nguồn log tăng.
- Xóa bản backup local duy nhất trước khi xác minh off-host upload hoàn tất.
- Xóa mọi image không đang chạy, trong đó có bản rollback gần nhất.

Những cách này có thể làm giảm disk tức thời nhưng tăng khả năng **không thể phục hồi**.

### 21.3. Cách điều tra đúng

1. **Xác nhận failure domain:** Docker Root Dir, PostgreSQL volume, backup staging và OS logs có nằm trên cùng filesystem đang 84% không?
2. **Phân loại nguồn tăng trưởng:** DB/WAL, logging, build cache, image, backup.
3. **Chụp dữ liệu:** disk free bytes/inodes, builder cache size, log config/runtime, backups và last successful off-host.
4. **Giảm tốc độ tăng trước khi quá muộn:** chẩn đoán job đồng bộ tạo WAL và API debug log, phối hợp application/DB owner.
5. **Bảo vệ recovery:** đảm bảo bản backup có thể restore, image rollback còn truy cập được.
6. **Đánh giá cleanup được phép:** cache thật sự cũ/không dùng, logs có retention ở store ngoài, artifact đã qua lifecycle. Mỗi loại cần approval.
7. **Lập capacity forecast:** 84% tự nó chưa đủ; tốc độ tăng 3%/ngày và lead time mở rộng mới quyết định mức khẩn cấp.
8. **Sau can thiệp:** đo lại và xác minh DB writes, backup jobs, API health, error rate.

### 21.4. Những điều cần ghi vào postmortem

| Câu hỏi | Kết luận cần ghi |
| --- | --- |
| Nguồn tăng chính là gì? | WAL retention do archive fail, hay API logs, hay cache? |
| Alert có đến đủ sớm? | Ngưỡng theo % có bỏ qua tốc độ tăng/lead time? |
| Lệnh nào đã chạy? | Có xóa tài nguyên nào, ai phê duyệt? |
| Backup/rollback được bảo vệ? | Bản off-host nào đã xác minh restore được? |
| Dung lượng thu hồi là bao nhiêu? | So trên đúng filesystem, không cộng trùng image size |
| Cần cải tiến gì? | Retention, alert, storage expansion, DB/application bug fix |

Postmortem tốt cập nhật **chính sách và vòng rà soát**, không chỉ ghi “đã xóa cache, hết lỗi”.

## 22. Bảng troubleshooting: tìm đúng nguồn tăng trưởng

| Triệu chứng | Giả thuyết cần phân biệt | Hướng xử lý an toàn |
| --- | --- | --- |
| `No space left on device` | Disk bytes, inode, quota, mount read-only | `df -h`, `df -i` đúng host; không prune phản xạ |
| `docker system df` nhỏ nhưng host đầy | Bind mounts, backups, OS logs, filesystem khác | Host storage inventory và mountpoint |
| Local volume lớn đột ngột | Database WAL/index, uploads, application data | App/DB metrics, source inspect, owner review |
| Database khỏe nhưng disk tăng | WAL archiving/long transactions/retention lỗi | DBA điều tra và xử lý DB-native |
| Container log đầy nhanh | Debug level, crash loop, access logging tăng | Logs/rate, LogConfig, giảm nguồn spam |
| `local.max-size` áp dụng mà disk vẫn tăng | App file logs hoặc DB WAL/backup ngoài stdout | Xác định storage category đúng |
| LogConfig trong inspect khác Compose | Container cũ chưa recreate | Lên lịch recreate có kiểm soát |
| `docker compose logs` thiếu sự kiện cũ | Rotation, container removed, remote driver | Central log retention, collect trước cleanup |
| Build cache tăng sau release | Builder tạo layer mới, cache chưa GC | Buildx builder inventory, age/size/owner |
| `docker system df` không thấy hết cache | Buildx container/remote builder khác | `docker buildx ls/du` theo backend |
| Dọn builder cache làm build chậm | Cache còn hữu ích | Đánh giá lại GC threshold và rebuild cost |
| Xóa image cũ làm rollback fail | Artifact rollback chưa được bảo vệ | Retention theo release policy, registry digest |
| `docker volume prune` đề xuất xóa volume | Volume chưa gắn container nhưng vẫn có giá trị | Kiểm tra labels/owner/backup, không áp dụng |
| App ghi file vào container rootfs | Không có writable mount phù hợp | Chuyển state vào volume hoặc tmpfs theo semantics |
| `docker volume inspect` không có size | Metadata khác disk usage | File/DB metrics đúng source, host monitoring |
| `df -h` ở WSL khác Dashboard Docker Desktop | CLI host khác daemon VM | Xác minh Docker context/daemon disk |
| Disk free còn ít trước migration | DB temp/index rebuild và image mới cần peak | Chặn rollout, mở rộng hoặc đổi kế hoạch |
| Job backup tạo dump lớn hơn dự báo | Data compressibility và staging copies khác | Đo size/tốc độ, reserve, streaming/off-host |
| Backup mới nhưng off-host chưa xong | Local file không đáp ứng failure-domain policy | Alert và hoàn tất transfer/checksum |
| Có log rotation nhưng compliance giữ 90 ngày | Local files quá ngắn | Central retention/encrypted log store |
| `mem_limit` có mà volume vẫn lớn | Memory quota khác disk quota | Filesystem/storage quota/retention riêng |
| `tmpfs` đầy trước disk | tmpfs size/RAM cap | Điều chỉnh scratch workload/quota có kiểm soát |
| `seed` chạy lại nhưng dữ liệu không tăng | Batch ID trùng, file dùng exclusive-create | Đọc `EXISTS`, đổi ID lab mới nếu cần |
| `seed` không ghi được | Volume mount RO, permission, disk full | Model/inspect/mount/host metrics; không chmod toàn volume |
| `web /stats` và system df khác | Hai metrics khác phạm vi, shared layers/metadata | Ghi rõ scope; không “điều chỉnh” bằng xóa dữ liệu |
| Lịch kiểm tra không chạy | Cron/timer/agent lỗi hoặc quyền Engine thay đổi | Alert last-success, kiểm tra job exit/log |
| Cleanup xong disk vẫn 90% | Dọn nhầm filesystem/builder, growth khác | Xác minh mount/source và nguồn tăng trưởng |

### 22.1. Cách dùng bảng

Đừng bắt đầu bằng “chạy lệnh gì để giải phóng dung lượng?”. Hãy hỏi:

1. **Filesystem/Engine nào** có vấn đề?
2. **Ai sở hữu** dữ liệu?
3. Có phải dữ liệu **có thể tái tạo** không?
4. **Backup/rollback** bảo vệ điều gì?
5. **Lệnh nào chỉ đọc** xác minh giả thuyết?
6. Nếu dọn, đâu là **phạm vi nhỏ nhất được phê duyệt**?

Tất cả thay đổi trạng thái nên theo change/runbook riêng, không nằm trong script đo định kỳ.

## 23. Câu hỏi ôn tập có đáp án

### Câu 1. Vì sao `docker system df` chưa đủ cho báo cáo capacity?

**Đáp án:** Nó chỉ nhìn tài nguyên Docker theo Engine/backend; bind mount, host backups, OS logs, external storage và cache builder khác có thể không được thể hiện đầy đủ. Cần filesystem/inode metrics và inventory.

### Câu 2. `mem_limit: 128m` có giới hạn named volume 128 MiB không?

**Đáp án:** Không. Đây là hạn mức bộ nhớ của container. Named volume không có quota disk portable trong Compose local volume thông thường.

### Câu 3. Vì sao không lấy “Reclaimable 20 GiB” làm lệnh xóa tự động?

**Đáp án:** Docker định nghĩa khả năng thu hồi về kỹ thuật, không hiểu image rollback hoặc volume có dữ liệu nghiệp vụ. Cần xác minh ownership/retention/backup.

### Câu 4. `logging.max-size` có xoay vòng PostgreSQL WAL không?

**Đáp án:** Không. Logger Docker điều khiển stdout/stderr theo driver hỗ trợ; PostgreSQL WAL là dữ liệu DB.

### Câu 5. Vì sao `docker compose restart` không áp logging mới?

**Đáp án:** Restart chỉ khởi động lại container đã tạo; HostConfig logging options được thiết lập khi tạo container. Cần recreate theo model được phê duyệt.

### Câu 6. `json-file` có rotation mặc định trong mọi setup không?

**Đáp án:** Không được giả định. Với `json-file` cần kiểm tra options `max-size`/`max-file` và daemon policy; driver khác có cơ chế riêng. Xác minh runtime LogConfig.

### Câu 7. `docker buildx du` đo những gì?

**Đáp án:** Cache usage của builder được chọn trong môi trường hỗ trợ; không mặc nhiên tổng hợp mọi builder/registry/remote cache. Ghi builder/backend cùng số đo.

### Câu 8. Vì sao build cache có thể đáng giữ?

**Đáp án:** Nó rút ngắn build và giảm network/CPU; xóa cache khiến build chậm, đặc biệt nếu registry/network không sẵn. Dọn theo policy age/size/owner và resource pressure.

### Câu 9. Named volume `review_data` có thể giới hạn cứng 2 MiB chỉ bằng field `size` trong Compose không?

**Đáp án:** Không có một field byte quota portable chung cho mọi Docker local named volume. Lab generator chỉ tự giới hạn lượng dữ liệu nó tạo; cần filesystem/volume driver/application quota nếu muốn giới hạn tổng.

### Câu 10. Lặp `seed` với cùng `BATCH_ID` sẽ làm gì?

**Đáp án:** Với file đã tồn tại, chế độ `open("xb")` làm phát sinh `FileExistsError` được bắt để in `EXISTS` và không ghi đè. Đây là idempotency đơn giản cho lab.

### Câu 11. Hai batch mới của lab tăng bao nhiêu?

**Đáp án:** Mỗi batch có 4 × 256 KiB = 1.048.576 bytes; hai batch mới có 2.097.152 bytes file payload. File system allocated bytes có thể khác.

### Câu 12. Vì sao host còn 15% disk free chưa chắc đủ cho upgrade?

**Đáp án:** Image pull, DB migrations, backups và rollback cần peak headroom tuyệt đối; với disk nhỏ hoặc growth nhanh 15% có thể thiếu. Cần đo bytes, peak reserve và thời gian mở rộng.

### Câu 13. Vì sao theo dõi inode khi bytes còn trống?

**Đáp án:** Mỗi file thường cần inode; khi inode cạn, hệ thống không tạo file mới dù còn disk bytes. Workload nhiều file nhỏ có thể gây tình trạng đó.

### Câu 14. Dọn image không dùng có thể ảnh hưởng rollback như thế nào?

**Đáp án:** Image cũ có thể là artifact rollback; nếu registry không còn hoặc mạng lỗi, không có image để start phiên cũ. Retention theo release policy/digest.

### Câu 15. Cache build và `node_modules` có phải một không?

**Đáp án:** Không. BuildKit cache là hệ thống builder; `node_modules` trong volume/bind mount là data của toolchain/app. Chúng có lifecycle và công cụ quản lý riêng.

### Câu 16. Một bản backup local thành công có đủ bảo vệ khi host hỏng không?

**Đáp án:** Không. Nếu ở cùng failure domain, cả dữ liệu và backup có thể mất cùng lúc. Cần off-host copy và restore drill.

### Câu 17. Tại sao không dùng `down --volumes` để giảm disk khi database đang dừng?

**Đáp án:** Nó có thể xóa named volume của project dù database chỉ tạm ngừng bảo trì. State vẫn có giá trị và cần được bảo vệ.

### Câu 18. Vì sao metadata của `volume inspect` không thay số liệu DB?

**Đáp án:** Volume inspect chủ yếu trả driver, mountpoint và labels; nó không luôn tính dữ liệu app/DB size. Dùng metrics của filesystem/DB cùng inventory.

### Câu 19. Chu kỳ tuần và tháng khác nhau thế nào?

**Đáp án:** Hằng tuần thường xử lý tín hiệu thay đổi gần hạn: cache/log/volume growth. Hằng tháng review budget, forecast, retention, capacity và quyền/owner. Cần điều chỉnh theo tốc độ tăng.

### Câu 20. Một job review ghi log “PASS” nhưng không có số đo từ Docker daemon host, đã đủ chưa?

**Đáp án:** Chưa. Có thể script đang đo CLI host/WSL chứ không phải daemon filesystem. Báo cáo phải ghi source/mountpoint và giới hạn quan sát.

### Câu 21. Có nên tự động xóa backups cũ theo tuổi khi ba lần backup gần nhất đều fail?

**Đáp án:** Không. Bản cũ có thể là bản restore được cuối cùng. Retention phải có guard theo backup success, off-host validation và minimum recoverable copies.

### Câu 22. Vì sao không tạo log khổng lồ để chứng minh rotation trên host dùng chung?

**Đáp án:** Nó tiêu tốn disk/I/O và có thể ảnh hưởng project khác. Kiểm tra config/runtime LogConfig đủ cho lab; stress test chỉ thực hiện trong sandbox có quota và monitoring.

### Câu 23. `docker image inspect` trả image ID khác `docker inspect .Image` của container sau khi build lại, vì sao?

**Đáp án:** Tag có thể đã trỏ sang image mới, còn container đang chạy vẫn dùng image ID tại thời điểm tạo. Đó là runtime drift cần quản lý khi triển khai, không phải lý do xóa cache.

### Câu 24. Review định kỳ kết thúc khi nào?

**Đáp án:** Khi số đo đã được gắn đúng host/builder/project, so với threshold/retention, có quyết định và owner, và các cảnh báo/follow-up được ghi nhận. Không nhất thiết phải xóa gì ở mỗi kỳ.

## 24. Checklist rà soát theo chu kỳ, trước và sau nâng cấp

### 24.1. Trước khi thu số liệu

- [ ] Tôi biết Docker Engine đang đo là host/context nào; CLI ở laptop khác Engine host đã được phân biệt.
- [ ] Tôi ghi thời điểm, timezone, Compose CLI/Engine version khi cần so qua các đợt.
- [ ] Tôi xác nhận project name, Compose files, thứ tự `-f` và nguồn biến/`--env-file` phù hợp.
- [ ] Tôi xác nhận quyền đọc host/builder và không đọc/ghi vào hệ thống ngoài phạm vi được giao.
- [ ] Tôi biết filesystem/mountpoint chứa Docker Root Dir, data volumes, bind sources và backup staging.
- [ ] Tôi không chia sẻ secret values, dump database hay `docker inspect .Config.Env` nguyên vẹn trong báo cáo.

### 24.2. Dữ liệu và volume

- [ ] Named volume và bind mounts có owner, loại dữ liệu, backup policy và retention.
- [ ] Tôi xem cả source/target/driver của mounts, không chỉ tên volume trong YAML.
- [ ] Tôi không nhầm `./data` bind mount với `data` named volume hoặc `-p` khác làm xuất hiện volume mới.
- [ ] Tôi theo dõi DB size/index/WAL và uploads theo cấp ứng dụng, không chỉ Docker system df.
- [ ] Tôi biết cache nào tái tạo được và dataset nào không được xóa.
- [ ] Những data retention jobs có test/dry-run/backup và approval phù hợp.
- [ ] Volume dữ liệu có kế hoạch off-host backup và restore drill khi yêu cầu.
- [ ] Tôi không dùng `down --volumes`/`volume prune` làm thao tác bảo trì phản xạ.

### 24.3. Logs

- [ ] Tôi đã phân loại stdout logs, application file logs, DB WAL và logs của scheduler.
- [ ] Container runtime dùng đúng `HostConfig.LogConfig` theo model đã được phê duyệt.
- [ ] Driver có rotation/retention phù hợp; tôi không áp options của `local` bừa cho driver khác.
- [ ] Log volume/rate/error spike được giám sát; logs tăng đột ngột có owner điều tra.
- [ ] Có chính sách central log storage khi cần lịch sử dài hơn local rotation.
- [ ] Không có secrets/PII nhạy cảm bị in vào logs hoặc report công khai.
- [ ] Tôi không truncate/xóa raw Docker log files đang do daemon quản lý.

### 24.4. Images và build cache

- [ ] Tôi phân biệt image đang chạy, image rollback, builder cache và package/application cache.
- [ ] Buildx builder hiện tại và backend được ghi khi đo cache.
- [ ] Tôi không lấy build cache size của một builder làm tổng mọi builder.
- [ ] Tôi biết cache nào shared với CI hoặc team khác và chi phí build lại khi dọn.
- [ ] Trước prune có scope, owner, phê duyệt, retention và ngoại lệ rollback.
- [ ] Việc dọn cache được đo qua disk headroom/CI build time sau bảo trì, không chỉ số GB thu hồi.

### 24.5. Dung lượng, quota và dự báo

- [ ] Tôi theo dõi free bytes và free inodes đúng filesystem của Docker daemon host.
- [ ] Tôi đã kiểm tra filesystem khác nếu DB volumes/backup/logs nằm trên mount riêng.
- [ ] Tôi biết `mem_limit`/`pids_limit` không giới hạn dung lượng named volume.
- [ ] Tôi chỉ dùng disk quota khi storage backend/filesystem hỗ trợ và đã kiểm chứng.
- [ ] Tôi đo trend qua các kỳ, đánh dấu peak workloads, backup/migration headroom.
- [ ] Tôi có ngưỡng alert tính cả tốc độ tăng và lead time mở rộng storage.
- [ ] Không dùng `docker system df` như nguồn duy nhất của capacity budget.

### 24.6. Trước/sau rollout

- [ ] Có enough headroom cho image mới, artifact rollback, migration và temporary data.
- [ ] Backup gần nhất đã xác minh, còn khả năng restore theo RPO/RTO.
- [ ] Có kế hoạch GO/NO-GO nếu thiếu disk/inode hoặc image pull fail.
- [ ] Tôi không xóa image/volume phục vụ rollback chỉ để tạo chỗ cho release mới.
- [ ] Sau rollout, tôi so image IDs, logs/rate, data volume growth, disk delta, health và test nghiệp vụ.
- [ ] Biên bản bảo trì có owner, decision, follow-up, lịch check tiếp theo.
- [ ] Script monitoring chỉ đọc; lệnh thay đổi/xóa có change process riêng.

## 25. Dọn lab có kiểm soát: không đụng dữ liệu của project khác

### 25.1. Thu bằng chứng trước khi dừng

Trong thư mục `capacity-review-lab`:

```bash
docker compose -p capacity-review-lab -f compose.yaml ps -a
docker compose -p capacity-review-lab -f compose.yaml \
  logs --timestamps --tail=40 web

docker volume ls \
  --filter label=com.docker.compose.project=capacity-review-lab
docker system df
```

Nếu cần ghi bài thực hành, lưu các số đo đã loại thông tin riêng tư: số file/bytes ứng dụng, logging driver/options, image IDs, Docker Root Dir/engine scope và thời điểm. Không đính kèm dữ liệu thực hoặc secrets.

### 25.2. Chỉ dừng container/network của project lab

Sau khi xác minh project label và ownership:

```bash
docker compose -p capacity-review-lab -f compose.yaml down
```

Theo mặc định, `down` gỡ container và network do project quản lý nhưng **giữ named volume** `review_data`. Image `capacity-review-web:lab` và BuildKit cache có thể còn trong Engine. Điều này là một bài học quan trọng: **cleanup container không đồng nghĩa xóa tất cả tài nguyên**.

`seed` dùng `run --rm` thường đã được xóa container one-shot sau khi kết thúc, nhưng dữ liệu seed đã ghi trong volume vẫn còn. Nếu trong một lượt `run` bị lỗi/kill, có thể còn container ngừng; kiểm tra bằng project label trước khi dọn.

### 25.3. Nếu muốn giải phóng dữ liệu disposable của lab

Bài **không yêu cầu** xóa volume để đạt kết quả. Nếu sau đó cần lấy lại chỗ, chỉ làm khi:

1. Đã xác nhận volume source/driver/labels và project name **chính xác**.
2. Không có bất kỳ dữ liệu có giá trị hoặc project khác cùng sử dụng.
3. Có quyền xóa resource do lab tạo.
4. Đã thu đủ bằng chứng và không cần restore/persist data của bài.
5. Dùng quy trình dọn **scoped resource** có kiểm soát, không chạy prune toàn Docker Engine.

Không copy lệnh `docker volume prune` hoặc `docker system prune -a --volumes` sang shell vì chúng xuất hiện trong phần cảnh báo của bài. Chúng được nêu như **thao tác phải tránh khi chưa có approval**, không phải bước thực hành.

### 25.4. Những gì lab đã và chưa chứng minh

| Bằng chứng | Kết luận hợp lệ |
| --- | --- |
| `config --quiet` đạt | Model Compose có cấu trúc hợp lệ với ngữ cảnh lab |
| `inspect HostConfig.LogConfig` có `local`, `2m`, `2` | Runtime logger đã được tạo với options dự kiến |
| Web `/stats` tăng từ 0 lên 1 MiB rồi 2 MiB | Ứng dụng ghi thêm hai batch dữ liệu được giới hạn |
| Named volume vẫn tồn tại sau `run --rm` | One-off container lifecycle khác data volume lifecycle |
| Build mark B làm image tag/ID đổi | Build artifact có thể đổi mà container đang chạy chưa recreate |
| `docker system df` và `buildx ls/du` có số đo | Có thể phân biệt một phần Engine resources và builder cache |
| `df -h`, `df -i` trên đúng host | Có thể theo dõi bytes/inodes của filesystem được đo |
| `down` không xóa named volume mặc định | Container/network cleanup khác data cleanup |

Lab **không chứng minh** mỗi filesystem quota hoạt động, không stress-test log rotation đến mức 2 MiB, không benchmark BuildKit toàn bộ backend, không thay thế database backup và không mô phỏng áp lực disk full. Những thứ đó cần test riêng trong sandbox và quy trình vận hành phù hợp.

## 26. Tổng kết và bản ghi nhớ vận hành

Một chu kỳ bảo trì Docker Compose không nên được đánh giá bằng việc “đã chạy prune bao nhiêu lần”. Nó cần trả lời:

- **Dữ liệu:** Volume/bind mount đang giữ gì, owner nào, retention và backup đã được xác minh chưa?
- **Logs:** Driver/rotation thực tế là gì; file logs ngoài Docker và yêu cầu lưu lịch sử đã được quản lý chưa?
- **Build cache:** Builder nào đang giữ cache, có phục vụ CI hoặc rollback không, có thực sự cần GC không?
- **Dung lượng:** Filesystem nào chứa resource, còn bao nhiêu bytes/inodes, tốc độ tăng và peak headroom khi nâng cấp là bao nhiêu?
- **Quy trình:** Có lịch đo, alert, biên bản, người phê duyệt và bước kiểm tra sau can thiệp không?

**Ghi nhớ:** `docker system df -v` là một nguồn quan sát, **không** phải toàn bộ bản đồ capacity và **không** là danh sách được phép xóa. `logging.driver: local` với `max-size`/`max-file` có thể giới hạn logs stdout/stderr cục bộ, **không** giới hạn database WAL, file logs riêng hoặc named volume. BuildKit cache có thể tái tạo nhưng vẫn có giá trị cho CI và rollback; kiểm tra builder/owner trước khi dọn. Compose resource limits như `mem_limit`/`pids_limit` **không phải disk quota**. Hãy rà soát **đúng Docker Engine host**, kết hợp bytes, inodes, growth, backup và peak reserve; hành động xóa phải có scope, approval và xác minh sau bảo trì. **Mục tiêu là một hệ thống còn vận hành và phục hồi được trong kỳ nâng cấp tiếp theo, không phải một biểu đồ disk đẹp nhờ xóa nhầm dữ liệu.**
