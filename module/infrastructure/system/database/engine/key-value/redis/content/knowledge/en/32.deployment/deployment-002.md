# Volume bền vững, quyền tệp và vòng đời container trong triển khai Redis

Redis chạy trong container vẫn là một hệ thống xử lý dữ liệu có trạng thái. Một image Redis có thể khởi động và trả `PONG` ngay, nhưng sau khi xóa rồi tạo lại container, các key vừa ghi có thể biến mất nếu thư mục persistence chỉ nằm trên **lớp ghi tạm của container**. Ngược lại, đã gắn volume vào `/data` cũng chưa đủ nếu Redis đang ghi RDB/AOF sang một thư mục khác, user trong container không có quyền tạo tệp, storage đầy hoặc pod bị dừng trước khi dữ liệu được lưu bền.

Vì vậy ba câu hỏi vận hành phải được trả lời đồng thời:

1. **Volume bền vững:** những byte nào tồn tại độc lập với vòng đời của container/pod, dữ liệu RDB/AOF thực sự nằm ở đâu, và volume thuộc failure domain nào?
2. **Quyền tệp:** tiến trình Redis chạy bằng UID/GID nào, có quyền đọc/ghi/thay tệp trong thư mục dữ liệu, và ai khác có quyền truy cập dữ liệu lưu trên đĩa?
3. **Vòng đời container:** khi start, restart, SIGTERM, rolling update, node drain hoặc OOM kill, Redis nạp và ghi dữ liệu ra sao, ứng dụng Java có xử lý khoảng gián đoạn đúng không?

Bài thuộc chương **Triển khai** của module `DATABASE_ENGINE_KEY_VALUE_REDIS`. Các ví dụ liên hệ Redis String, Hash, Set, Sorted Set, Streams, TTL, RDB/AOF, cache, replication, Sentinel, Redis Cluster, Java clients và giám sát hiệu năng. Bài chỉ hướng dẫn thực hành trên **môi trường thử nghiệm cô lập**; không cho phép tùy tiện dừng Redis production, xóa PVC, format ổ đĩa hoặc mở port dữ liệu ra Internet.

**Mục tiêu học tập**

- Phân biệt container image, writable layer, bind mount, Docker named volume, Kubernetes PersistentVolume/PersistentVolumeClaim và backup độc lập.
- Cấu hình `dir`, `dbfilename`, `appendonly`, thư mục AOF và mount path đúng với cách Redis lưu dữ liệu.
- Giải thích các lỗi `Permission denied`, UID/GID mismatch, `fsGroup`, mount read-only, đầy disk/inode và ảnh hưởng tới lệnh ghi.
- Thiết kế Docker Compose và Kubernetes StatefulSet có volume, security context, lifecycle và probes phù hợp.
- Phân biệt stop/restart có kiểm soát với process crash, SIGKILL hoặc node loss; xác định giới hạn của AOF `everysec` và snapshot RDB.
- Kiểm tra sau restart bằng **key/value, type, TTL, file và persistence metrics**, không chỉ `PING`.
- Lập runbook backup/restore, migration volume, version upgrade, giám sát và xử lý lỗi khởi động.

## 1. Vì sao container không tự mang lại độ bền dữ liệu?

Một container gồm image read-only và lớp filesystem ghi được trong vòng đời container. Redis có thể chạy `SET` bình thường dù thư mục `/data` đang nằm trong lớp ghi này. Tuy nhiên:

- **Restart cùng container** thường giữ writable layer hiện có.
- **Xóa rồi tạo container mới** thường mất writable layer của container cũ.
- **Tạo lại pod** trong Kubernetes tạo container mới; ephemeral filesystem của container trước không phải nguồn khôi phục được bảo đảm.
- **Named volume/PVC** có thể tồn tại sau khi container bị xóa, nhưng còn phụ thuộc mount, storage lifecycle và các chính sách xóa.
- **Replicas và backup** vẫn cần thiết tùy RPO/RTO; persistent volume không đồng nghĩa có bản sao ngoài lỗi ổ đĩa.

```mermaid
flowchart TD
    IMG["Redis container image (read-only)"] --> CTR["Container runtime"]
    CTR --> RW["Writable layer trong vòng đời container"]
    CTR --> M["Volume mount /data"]
    RW --> E["Mất khi container bị remove/recreate"]
    M --> V["Docker named volume hoặc Kubernetes PVC"]
    V --> P["Dữ liệu còn khi container thay đổi, nếu storage được giữ"]
    P --> B["Backup độc lập và restore test vẫn cần"]
```

**Lưu ý:** "Restart giữ lại dữ liệu" trong bài chỉ nói về lớp filesystem nếu nó còn tồn tại. Redis vẫn phải **đã persist dữ liệu**: với `appendonly no` và RDB chưa chụp, key vừa SET có thể mất sau một lần stop dù volume vẫn còn.

### 1.1. Hai trục độc lập: vòng đời storage và thời điểm persistence

| Tình trạng | Volume vẫn còn? | Redis đã lưu thay đổi mới nhất? | Kết quả có thể xảy ra |
| --- | --- | --- | --- |
| Container restart, không gắn volume | Có thể còn writable layer | Có/không tùy config | Có thể nạp lại, nhưng không phải bảo đảm khi replace |
| Container replace, không gắn volume | Không giữ lớp ghi cũ | Dù file có trong lớp cũ | Container mới không thấy dữ liệu cũ |
| Container replace, có named volume | Thường có, trừ khi bị xóa volume | Có | Nạp lại RDB/AOF từ volume |
| Container replace, có named volume | Có | Không | Key chưa persist vẫn mất |
| Node/ổ vật lý hỏng, PVC cùng miền lỗi | Có thể mất/unavailable | Có thể đã ghi | Cần HA/backup ở miền lỗi khác |
| Cả primary và replica bị xóa key đúng protocol | Volume còn | Xóa có thể đã persist | Không lấy lại key cũ chỉ bằng volume |

### 1.2. Volume giữ byte, không cam kết nghiệp vụ

Một tệp `dump.rdb` hợp lệ vẫn có thể chứa **trạng thái đã bị ghi sai**. Một AOF trên volume vẫn có thể ghi lại lệnh `DEL` hợp lệ nhưng đáng tiếc. Muốn quay về trạng thái trước sự cố, cần **backup độc lập có recovery point và retention**.

## 2. Redis lưu dữ liệu trên đĩa thế nào?

Redis chủ yếu phục vụ dataset từ RAM. Persistence là cách ghi trạng thái/hoạt động ra storage để có thể nạp lại sau restart theo cấu hình. Hai họ cơ chế chính:

- **RDB (Redis Database snapshot):** lưu ảnh chụp dataset theo thời điểm; tạo qua lịch `save` hoặc `BGSAVE`. Một lần write xảy ra sau snapshot có thể chưa nằm trong RDB.
- **AOF (Append Only File):** ghi những thay đổi có tác dụng lên dataset để khôi phục. Tốc độ đồng bộ xuống storage phụ thuộc `appendfsync` và hành vi OS/storage.
- Có thể dùng cả hai. Khi AOF được bật và hợp lệ, Redis thường ưu tiên nạp AOF để khôi phục dữ liệu theo thiết kế persistence tương ứng; xác minh bằng phiên bản và log thực.

### 2.1. Các tham số cốt lõi

```conf
# Minh họa cấu hình, không tự coi là cấu hình production.
dir /data
dbfilename dump.rdb

appendonly yes
appendfilename "appendonly.aof"
appenddirname "appendonlydir"
appendfsync everysec

# Snapshot theo ngưỡng thời gian và số thay đổi, ví dụ.
save 900 1
save 300 10
save 60 10000
```

Ý nghĩa:

| Tham số | Câu hỏi |
| --- | --- |
| `dir /data` | Redis ghi dữ liệu persistence tương đối với thư mục nào? |
| `dbfilename` | RDB snapshot có tên gì? |
| `appendonly yes` | Có bật AOF không? |
| `appendfilename` | Tên nền cho AOF theo cơ chế/version Redis |
| `appenddirname` | Thư mục chứa các phần AOF trong phiên bản hỗ trợ multi-part AOF |
| `appendfsync everysec` | Redis cố đồng bộ AOF theo chu kỳ khoảng một giây, với các giới hạn crash/storage |
| `save ...` | Điều kiện lịch snapshot RDB, không có nghĩa snapshot chụp sau mọi SET |

**Tính tương thích:** tên/semantics chi tiết, đặc biệt `appenddirname` và cách quản lý multi-part AOF, phụ thuộc phiên bản Redis. Ví dụ triển khai nên kiểm tra `redis-server --version` và `redis-cli CONFIG GET ...` trên image **đã pin**.

### 2.2. Thư mục được mount phải khớp `dir`

Nếu gắn volume ở `/data` nhưng cấu hình:

```conf
dir /var/lib/redis
```

thì snapshot/AOF có thể nằm ở `/var/lib/redis` — **không được giữ trong volume `/data`** trừ khi có mount riêng. Khi đó deployment trông như có persistent storage nhưng dữ liệu không đi đúng nơi.

Kiểm tra lúc runtime:

```bash
redis-cli CONFIG GET dir
redis-cli CONFIG GET dbfilename
redis-cli CONFIG GET appendonly
redis-cli CONFIG GET appenddirname
redis-cli INFO persistence
```

Một số managed Redis/ACL không cho `CONFIG GET`. Sử dụng thông tin cấu hình được phép và logs thay vì tự nâng quyền quan sát.

## 3. Phân biệt Docker named volume, bind mount và tmpfs

| Cách lưu | Ví dụ | Khi phù hợp | Nguy cơ |
| --- | --- | --- | --- |
| **Named volume** | `redis-data:/data` | Dữ liệu của container cần giữ khi container được thay | Dễ xóa nhầm với `docker compose down -v` hoặc `docker volume rm` |
| **Bind mount** | `./redis-data:/data` | Cần biết đường dẫn host, có quy trình backup/quản lý ngoài Docker | Quyền UID/GID/SELinux, sai path, host file permissions |
| **tmpfs** | Mount RAM ở đường dẫn | Scratch/temp data không cần bền | Mất sau restart/mất nguồn; không dùng cho RDB/AOF cần giữ |
| **Container writable layer** | Không mount gì | Lab nhất thời, cache tự rebuild, không cần khôi phục | Mất khi container bị remove/recreate |
| **Kubernetes PVC** | `volumeClaimTemplates` / `persistentVolumeClaim` | Pod có state cần tồn tại qua rescheduling | Rủi ro reclaimPolicy, zone affinity, access modes, provisioning |

### 3.1. Named volume có ưu điểm nào?

Docker quản lý vị trí storage và lifecycle riêng với container, giúp thay image/container mà giữ directory dữ liệu. Tuy nhiên volume thường vẫn nằm trên **một host/storage backend** và có thể mất khi host/volume bị hỏng. Nó không tự có cross-region copy, immutable versions hay khả năng restore đã được kiểm chứng.

### 3.2. Bind mount cần kiểm tra đường dẫn host

```bash
mkdir -p ./redis-data
```

Trong Docker trên Linux, có thể dùng bind mount:

```bash
docker run --rm \
  --mount type=bind,src="$(pwd)/redis-data",dst=/data \
  redis:7.4 redis-server --dir /data --appendonly yes
```

Đây là cú pháp shell kiểu POSIX minh họa; trên Windows PowerShell, macOS Docker Desktop hoặc remote Docker host, cách xử lý path/UID và mount sharing có thể khác. **Không dùng `--rm` để kiểm thử việc xóa volume**: nó xóa container chứ không tự xóa host bind directory, nhưng việc cấu hình đường dẫn sai vẫn có thể làm mất state.

### 3.3. Tránh tạo bind directory sai ngoài ý muốn

Với mount theo cú pháp ngắn `-v /path:/data`, Docker có các hành vi tạo thư mục trên host khi path không tồn tại; với `--mount type=bind` thường dễ thấy lỗi thiếu path sớm hơn. Trong runbook nên kiểm tra đúng path/case/host trước khi start, không tự sinh một thư mục rỗng rồi kết luận “Redis mất dữ liệu”.

## 4. Lab nền tảng: Docker named volume và AOF

Chỉ chạy trên máy/VM Docker **cô lập** có quyền quản lý, không gắn vào Redis production. Trong ví dụ, tên container/volume riêng để tránh trùng:

```bash
docker volume create redis-deploy-002-data

docker run -d --name redis-deploy-002 \
  -p 127.0.0.1:16379:6379 \
  --mount type=volume,src=redis-deploy-002-data,dst=/data \
  redis:7.4 redis-server \
    --dir /data \
    --appendonly yes \
    --appendfsync everysec \
    --save 900 1
```

`redis:7.4` là image minh họa cho lab, **không phải bản Redis mới nhất mặc định**. Trong production phải dùng image version/digest đã phê duyệt, nguồn image đáng tin và kiểm tra khả năng tương thích.

### 4.1. Ghi đa dạng data types

```bash
redis-cli -p 16379 PING
redis-cli -p 16379 SET lab:deploy:002:state READY
redis-cli -p 16379 HSET lab:deploy:002:cart count 3 amount 150000
redis-cli -p 16379 SADD lab:deploy:002:tags hot durable
redis-cli -p 16379 ZADD lab:deploy:002:scores 10 alice
redis-cli -p 16379 XADD lab:deploy:002:events '*' type CREATED id 42
redis-cli -p 16379 INFO persistence
```

Các lệnh ghi thật vào **Redis lab đang chạy**, không phải minh họa chỉ đọc. Không áp dụng nguyên văn lên production.

### 4.2. Xác minh Redis viết vào mount

```bash
docker inspect redis-deploy-002
docker volume inspect redis-deploy-002-data
docker exec redis-deploy-002 redis-cli CONFIG GET dir
docker exec redis-deploy-002 redis-cli CONFIG GET appendonly
docker exec redis-deploy-002 redis-cli INFO persistence
```

Không cần truy cập trực tiếp đường dẫn internal Docker volume từ host để xác định đúng mount; thông tin mounts, config và phép thử restart/recreate quan trọng hơn.

### 4.3. Kiểm thử thay container, giữ volume

```bash
# Dừng có kiểm soát, đợi Redis hoàn tất đóng.
docker stop -t 60 redis-deploy-002
docker rm redis-deploy-002

# Tạo container mới với CÙNG volume đã có.
docker run -d --name redis-deploy-002 \
  -p 127.0.0.1:16379:6379 \
  --mount type=volume,src=redis-deploy-002-data,dst=/data \
  redis:7.4 redis-server \
    --dir /data --appendonly yes --appendfsync everysec --save 900 1

redis-cli -p 16379 GET lab:deploy:002:state
redis-cli -p 16379 HGETALL lab:deploy:002:cart
redis-cli -p 16379 XLEN lab:deploy:002:events
```

Nếu lệnh `GET` trả `READY` và các cấu trúc còn đúng, lab chứng minh **file persistence đã được tạo và có thể được container mới cùng cấu hình nạp lại**. Một kết quả thành công không chứng minh RPO=0 trong mọi kiểu crash.

### 4.4. Không xóa named volume khi dọn container

```bash
docker stop -t 60 redis-deploy-002
docker rm redis-deploy-002
docker volume inspect redis-deploy-002-data
```

Sau khi xóa container, volume vẫn có thể tồn tại. **Chỉ khi chắc chắn không còn cần dữ liệu lab**, một người được ủy quyền mới cân nhắc xóa volume đúng tên. Không đặt lệnh `docker volume rm` hoặc `docker compose down -v` vào runbook reset production.

## 5. RDB và AOF trên volume: hai câu chuyện khác nhau

### 5.1. Chỉ bật RDB thì có thể mất write gần nhất

Nếu container được cấu hình `appendonly no` và snapshot định kỳ, một `SET` ngay trước crash có thể chưa nằm trong RDB. Volume còn nguyên nhưng RDB gần nhất cũ hơn.

```text
12:00:00   Snapshot RDB thành công
12:03:00   SET order:42 PAID
12:03:01   Container bị kill/crash trước lần BGSAVE kế
12:04:00   Redis được dựng lại từ RDB 12:00
            -> write 12:03 có thể không tồn tại
```

Không nói “có PVC thì không thể mất key” nếu chưa hiểu persistence/RPO.

### 5.2. AOF everysec không phải fsync của mọi command

`appendfsync everysec` hướng tới đồng bộ AOF theo chu kỳ gần một giây trong hoạt động thông thường. OS/storage crash, fsync latency và điều kiện workload có thể làm lượng dữ liệu chưa lưu bền khác kỳ vọng. Nó là **đánh đổi** giữa hiệu năng và nguy cơ mất dữ liệu, không phải bảo đảm zero data loss.

Các chế độ thường thấy:

| Chính sách | Ý tưởng | Đánh đổi |
| --- | --- | --- |
| `appendfsync always` | Cố fsync mỗi chu kỳ write thích hợp | Chi phí I/O/latency cao hơn, vẫn không thay chống lỗi chung |
| `appendfsync everysec` | Fsync theo chu kỳ | Cân bằng phổ biến giữa thông lượng và durability |
| `appendfsync no` | Để OS quyết định flush nhiều hơn | Tăng rủi ro mất write sau crash |

### 5.3. Multi-part AOF cần cả bộ artifact nhất quán

Redis 7.x có thể sử dụng nhiều AOF files (base, incremental và manifest) dưới thư mục AOF. Một job backup chỉ copy `appendonly.aof` theo thói quen cũ **có thể thiếu dữ liệu**. Không copy tùy tiện file live trong lúc Redis đang ghi/rewrite; tạo snapshot nhất quán hoặc sử dụng quy trình backup đã được kiểm chứng.

### 5.4. AOF rewrite và RDB BGSAVE cần khoảng trống

`BGREWRITEAOF`/`BGSAVE` có thể dùng fork và copy-on-write, tạo I/O đột biến và tăng RSS/độ sử dụng disk tạm thời. Volume đủ để chứa dataset hiện tại chưa chắc đủ cho rewrite hoặc các tệp tạm. Cần quan sát space, inodes, fsync, CPU, memory headroom và tốc độ upload backup.

## 6. Quyền tệp: UID/GID mới là danh tính kernel xét

Redis server phải có quyền đọc/ghi thư mục `dir`, tạo tệp RDB/AOF, tạo/rename/replace tệp theo workflow. Quyền Linux không dựa vào **tên user hiển thị** mà dựa vào **UID/GID và mode bits/ACL/SELinux context**.

Ví dụ:

```text
Host directory:
  owner uid=1000, gid=1000
  mode=0700

Redis process in container:
  uid=999, gid=999 (CHỈ minh họa, không phải UID cố định)

Kết quả:
  Redis có thể không được phép ghi /data
```

**Không hardcode UID 999** từ một image/tag khác. UID có thể thay đổi theo image, bản dựng, security context hoặc quy tắc arbitrary UID của nền tảng.

### 6.1. Kiểm tra UID/GID thật

Trên container lab có shell/`id`:

```bash
docker exec redis-deploy-002 id
docker exec redis-deploy-002 redis-cli CONFIG GET dir
```

Trên host Linux được phép quản trị:
 
```bash
ls -ldn ./redis-data
stat ./redis-data
```

Nếu image tối giản không có shell/id, dựa vào securityContext, image metadata và số đo từ quy trình quan sát phù hợp; không cài thêm tool trực tiếp vào image production chỉ để chạy debug.

### 6.2. Redis cần quyền gì ở directory?

Không chỉ có thể ghi nội dung một file. Để tạo, rename, thay RDB/AOF và xóa file tạm, tiến trình cần **quyền phù hợp trên thư mục cha và các thư mục con**. Quyền tệp có thể đúng nhưng parent directory không cho traverse, dẫn tới `Permission denied`.

### 6.3. Đừng chữa lỗi bằng chmod 777

```bash
# KHÔNG dùng như biện pháp mặc định:
chmod -R 777 ./redis-data
```

Quyền quá rộng cho phép tiến trình/người dùng khác trên cùng host đọc hoặc sửa RDB/AOF, nơi có thể chứa PII và secrets. Hãy sửa đúng owner/group, mount options, `fsGroup`, SELinux labels và quyền tối thiểu sau khi đánh giá hệ điều hành/nền tảng.

### 6.4. Mount read-only không thích hợp với dữ liệu đang được persist

Nếu gắn `/data` read-only trong khi Redis bật RDB/AOF, các lần write vào dataset trong RAM có thể tạm thành công nhưng persistence không thể tạo/thay file, hoặc Redis kích hoạt chính sách ngăn write khi background save fail. Cần phân biệt **filesystem read-only** với Redis ACL user read-only.

## 7. File permissions không thay thế backup security

Ngay cả khi Redis chạy dưới non-root UID và `/data` có quyền tối thiểu, các bên có quyền vào host, CSI backend, snapshot store hoặc backup account vẫn có thể đọc tệp.

- Redis RDB/AOF có thể chứa key/value nhạy cảm.
- TLS cho client không mã hóa tự động các file trên volume.
- Snapshot PVC có thể tạo bản sao dataset ngoài Redis ACL.
- Backup jobs cần IAM/secret riêng và hạn chế quyền xóa/restore.
- Redis user nội bộ không phải người có quyền ở mức cloud storage.

Hãy bảo vệ **đường mạng, file storage, volume snapshots, backup artifacts và quyền người vận hành** như các trust boundaries riêng.

## 8. Khi chạy non-root và rootless container

Chạy tiến trình Redis không phải root giúp giảm nguy cơ của một số sự cố ở runtime. Tuy nhiên điều này chỉ hoạt động khi image, mount và thư mục cần ghi **đều tương thích với UID/GID đã chọn**.

### 8.1. Quyền với Docker bind mount

Một tình huống điển hình:

1. Admin tạo `/srv/redis-data` trên host với owner root và mode 0700.
2. Redis process trong container chạy UID không phải root.
3. Bind mount vào `/data`.
4. Redis khởi động nhưng không ghi được AOF/RDB.

Sửa đúng là xác định UID/GID của workload, ủy quyền thư mục có kiểm soát, thử trên staging và áp dụng principle of least privilege. Không tự đổi owner **toàn bộ** `/srv` hoặc mount shared volume đang chứa dữ liệu ứng dụng khác.

### 8.2. Docker rootless khác với Redis process non-root

**Rootless Docker** thay cơ chế đặc quyền của daemon/container runtime. **Redis process non-root** giới hạn UID trong container. Hai lựa chọn liên quan nhưng không phải đồng nghĩa; host UID mapping và khả năng mount có thể khác. Cần thử trên chính môi trường runtime.

### 8.3. readOnlyRootFilesystem và /data

Với Kubernetes, có thể dùng `readOnlyRootFilesystem: true` khi image/config không cần ghi vào root filesystem, đồng thời mount `/data` writable và cung cấp những writable paths khác nếu Redis/entrypoint cần. Không bật cờ mà chưa thử:

- Redis có tạo tệp tạm/rewrite ở vị trí ngoài `/data` không?
- TLS/ACL config/secret có nằm trên read-only mount không?
- Script entrypoint có cần đổi owner khi container start không?
- Logging đi stdout/stderr hay cố ghi vào thư mục không writable?

## 9. Docker Compose: giữ volume qua container recreation

Một mẫu lab Compose có thể thể hiện rõ data dir, AOF và lifecycle:

```yaml
services:
  redis:
    image: redis:7.4
    container_name: redis-deploy-002-compose
    command:
      - redis-server
      - --dir
      - /data
      - --appendonly
      - "yes"
      - --appendfsync
      - everysec
      - --save
      - "900"
      - "1"
    ports:
      - "127.0.0.1:16379:6379"
    volumes:
      - redis_deploy_data:/data
    stop_grace_period: 60s
    healthcheck:
      test: ["CMD", "redis-cli", "PING"]
      interval: 10s
      timeout: 3s
      retries: 5

volumes:
  redis_deploy_data:
```

**Đây là mẫu lab, không phải deployment production hoàn chỉnh**: chưa có TLS/ACL, network segmentation, quotas hay monitoring, và `redis-cli PING` chỉ là health check cơ bản.

### 9.1. Hành vi các lệnh Compose dễ nhầm

| Thao tác | Tác động thường gặp |
| --- | --- |
| `docker compose up -d` | Khởi động service, có thể recreate container nếu config/image đổi |
| `docker compose restart redis` | Restart service container, thường không xóa named volume |
| `docker compose stop redis` | Dừng container, giữ tài nguyên liên quan |
| `docker compose down` | Xóa containers/networks thuộc project, thường giữ named volume |
| `docker compose down -v` | **Có thể xóa named volumes của project** và làm mất dữ liệu |
| `docker volume rm ...` | Xóa volume chỉ định nếu điều kiện cho phép; hành động phá hủy dữ liệu |

Trong mọi trường hợp, cần kiểm tra tên Compose project/volume **thực tế** để không nhầm dữ liệu. Không chạy `down -v` như thói quen cleanup trên production.

### 9.2. Thay image không tương đương backup

Một file Compose chỉ định `image: redis:7.4` có thể được cập nhật sang image khác khi deployment chạy. Volume vẫn còn, nhưng **tính tương thích dữ liệu/RDB/AOF, modules, ACL, config và Java client** phải được thử trước. Khôi phục binary cũ không tự bảo đảm đọc được persistence format mới.

## 10. Đường đi khi container được dừng có kiểm soát

Trong môi trường container, runtime thường gửi **SIGTERM** tới PID1, đợi grace period, rồi có thể gửi **SIGKILL** nếu process vẫn chưa thoát.

```mermaid
sequenceDiagram
    participant O as Orchestrator/Docker
    participant R as Redis process (PID 1)
    participant F as Persistent volume
    participant C as Java client
    O->>R: SIGTERM
    Note over R: Redis thực hiện shutdown theo config/trạng thái
    R->>F: Hoàn tất công việc persistence liên quan nếu có thể
    R-->>O: Process exit
    O-->>C: Endpoint không còn nhận lệnh
    Note over C: Reconnect/backoff/topology refresh
```

**Cần phân biệt** Redis có thể cố hoàn tất công việc lưu bền khi shutdown bình thường tùy cấu hình, nhưng **không cam kết** mọi write/backup sẽ chắc chắn an toàn nếu grace period hết, disk hỏng hoặc SIGKILL đến. Hãy đo thời gian Redis cần cho shutdown trên dataset thực, thay vì giả sử 10 giây luôn đủ.

### 10.1. PID1 phải nhận signal

Các cách gọi entrypoint qua shell sai có thể khiến shell là PID1 mà không chuyển tiếp tín hiệu đúng. Ưu tiên lệnh dạng exec hoặc entrypoint có cơ chế `exec redis-server ...` để Redis nhận SIGTERM.

### 10.2. Khi nào Redis bị kill không kịp flush?

- Grace period quá ngắn.
- Background persistence đang tốn thời gian và disk I/O nghẽn.
- Process/container bị OOM kill.
- Host/container runtime mất nguồn hoặc crash.
- Volume/network storage không phản hồi.
- Cấu hình shutdown/persistence có chủ đích không snapshot.

**Grace period là ngân sách thời gian dừng**, không phải cam kết RPO=0.

### 10.3. Java có thể thấy outcome UNKNOWN

Nếu Java gửi `INCR`/`XADD` rồi connection đứt lúc Redis đang shutdown, client không nhận reply **không biết chắc lệnh đã thực thi hay chưa**. Không retry mù operations có side effects; dùng idempotency/operation ID và reconciliation.

## 11. Lỗi SIGKILL, OOM kill và container crash khác graceful stop

| Tình huống | Có signal/quy trình shutdown hợp lệ? | Rủi ro |
| --- | --- | --- |
| Docker stop đủ grace period | Có thể | Cần xác minh Redis exit/persistence hoàn tất |
| Kubernetes Pod termination có grace period | Có thể | Endpoint draining, preStop và PID1 phải phối hợp |
| `kill -9` / SIGKILL | Không | Chỉ còn những dữ liệu đã persist trước đó |
| Container bị kernel OOM killer | Không đảm bảo | Mất thay đổi chưa fsync, gián đoạn dịch vụ |
| Node/VM mất điện | Không | Phụ thuộc fsync, storage và RPO |
| Volume bị detach/IO error | Dừng bình thường cũng có thể thất bại | RDB/AOF không ghi được hoặc khởi động lại lỗi |

### 11.1. Docker stop timeout không nên được chọn tùy tiện

Với Redis dataset lớn, điều kiện RDB/AOF và tốc độ disk khác nhau, thời gian graceful shutdown có thể thay đổi đáng kể. Đặt timeout dựa trên **số đo thời gian shutdown trên staging**, không copy một giá trị số học theo cảm giác.

### 11.2. Đừng cố cứu dữ liệu bằng cách xóa container rồi chạy lại

Khi Redis có lỗi AOF corruption hoặc `Permission denied`, xóa container và tạo cái mới với volume rỗng có thể che mất nguyên nhân, đồng thời mất cơ hội khôi phục. Trước khi thao tác, chụp metadata/logs và bảo toàn volume/backup theo runbook.

## 12. Health check: PING không đủ làm readiness

`PING` trả `PONG` là tín hiệu Redis process/protocol hoạt động. Nhưng ứng dụng có thể vẫn chưa sẵn sàng:

- Node là replica và service cần ghi.
- Replica chưa sync xong hoặc lag vượt ngân sách.
- Redis Cluster thiếu slot coverage hoặc client chưa cập nhật topology.
- Redis đang nạp dataset, hoặc module/function/index bắt buộc chưa sẵn sàng.
- ACL user của ứng dụng không có quyền truy cập lệnh/key cần thiết.
- Redis có connection nhưng write bị OOM hoặc persistence đang lỗi.

### 12.1. Liveness, startup và readiness

| Probe | Mục đích | Điều không nên làm |
| --- | --- | --- |
| Startup probe | Cho Redis có thời gian nạp RDB/AOF lớn trước khi liveness tác động | Restart liên tục khi recovery cần thời gian |
| Liveness probe | Phát hiện process mắc kẹt nghiêm trọng | Dùng các lệnh tốn CPU/đổi dataset |
| Readiness probe | Chỉ nhận traffic khi đúng role/dữ liệu/sync/topology phù hợp | Dựa vào PONG duy nhất cho service ghi dữ liệu quan trọng |

### 12.2. TCP probe còn yếu hơn authenticated Redis PING

TCP socket mở **không** chứng minh TLS/ACL/Redis command hoạt động. Nếu K8s probe chỉ dùng TCP, xem đó là mức connectivity cơ bản; phải kết hợp monitoring/driver readiness riêng khi yêu cầu mạnh hơn.

## 13. Dung lượng disk, inode và fsync latency

Persistent volume có giới hạn dung lượng và số inode/file. Redis có thể lỗi ghi snapshot/AOF khi:

- **Disk đầy**: `No space left on device`.
- **Inode cạn**: vẫn còn byte trống nhưng không tạo được file mới.
- **Read-only filesystem**: backend storage bị remount read-only hoặc mount sai.
- **Permission denied**: UID/GID/mode/SELinux không đúng.
- **Disk I/O chậm**: `fsync` hoặc rewrite làm tăng latency.
- **PVC detach**: volume không mount được sau node failover.
- **Quota/project limits**: giới hạn khác với dung lượng thiết bị tổng.

### 13.1. Dấu hiệu Redis khi persistence gặp lỗi

```bash
redis-cli INFO persistence
redis-cli INFO memory
redis-cli INFO stats
```

Quan sát các trường phù hợp phiên bản như `rdb_last_bgsave_status`, `aof_last_write_status`, `aof_last_bgrewrite_status`, `aof_rewrite_in_progress` và log Redis.

### 13.2. stop-writes-on-bgsave-error

Redis có cấu hình `stop-writes-on-bgsave-error` liên quan việc **từ chối những write gây thay đổi dataset** khi RDB snapshot không thành công trong những điều kiện phù hợp. Đây là một biện pháp tránh hệ thống tiếp tục ghi mà không có độ bền kỳ vọng, nhưng không áp dụng như nhau cho mọi cấu hình AOF/RDB.

Đừng tắt tùy chọn này chỉ để API báo thành công trở lại khi disk bị lỗi mà chưa đánh giá hậu quả mất dữ liệu. Sửa nguyên nhân persistence và khôi phục monitoring/backup.

## 14. Memory cgroup và maxmemory phải có headroom

Docker/Kubernetes có thể đặt giới hạn RAM ở cấp container; Redis có `maxmemory` ở cấp engine. Hai giới hạn **không giống nhau**.

```text
Container memory limit  : ví dụ 1 GiB
Redis maxmemory         : ví dụ 650 MiB
Khoảng còn lại           : runtime, fragmentation, clients,
                           replication buffers, fork/COW, hệ thống
```

Các con số chỉ để minh họa, **không phải tỷ lệ mặc định khuyến nghị**. Headroom phải dựa trên dataset, snapshot frequency, write rate, client buffers, modules, kernel/cgroup metrics và thử tải.

### 14.1. Redis eviction không cứu được mọi kiểu OOM

`allkeys-lru` có thể thu hồi một số keys khi `maxmemory` bị áp lực, nhưng nó không làm **mọi RSS/process allocation** biến mất. Redis có thể bị OOM killer trong khi server vẫn áp dụng eviction policy, chẳng hạn do copy-on-write, buffers hoặc memory pressure khác.

### 14.2. Đo memory per node trong Cluster

Một Redis Cluster có tổng RAM lớn nhưng một primary nóng vẫn có thể OOM. Storage/PVC và memory limits cũng **theo pod/node**, không cộng chung để tự động cứu một shard. Resharding cần kế hoạch, không thể chuyển slot để sửa sai khi node đã mất khả năng ghi mà không đánh giá topology.

## 15. Vòng đời volume khác vòng đời container

```mermaid
flowchart TD
    CREATE["Tạo volume / PVC"] --> ATTACH["Mount vào container/pod"]
    ATTACH --> RUN["Redis chạy, lưu persistence"]
    RUN --> STOP["Container dừng/recreate"]
    STOP --> KEEP{"Volume vẫn được giữ?"}
    KEEP -->|"Có"| ATTACH
    KEEP -->|"Không"| LOSS["Dữ liệu ở volume có thể mất"]
    RUN --> BK["Backup snapshot độc lập"]
    BK --> STORE["Kho lưu/retention/restore test"]
    STORE --> RECV["Khôi phục nếu volume bị mất/hỏng"]
```

### 15.1. Các thao tác có tác động khác nhau

- `docker restart`: tác động đến process/container, không mặc nhiên xóa named volume.
- `docker rm`: xóa container, không mặc nhiên xóa named volume.
- `docker volume rm`: thao tác xóa volume và dữ liệu tương ứng khi có hiệu lực.
- `docker compose down -v`: có thể xóa named volumes được định nghĩa bởi project.
- Xóa Pod Kubernetes: không mặc nhiên xóa PVC được quản lý riêng.
- Xóa PVC Kubernetes: có thể dẫn đến **xóa PV/storage** tùy reclaim policy và storage provider.
- Đổi StorageClass/volume type: không tự động chuyển dữ liệu cũ sang volume mới.

### 15.2. Tên tài nguyên rất quan trọng

Compose project name và StatefulSet ordinal/name quyết định volume/PVC nào được mount. Một deployment có thể tình cờ chạy Redis với volume **mới trống** sau khi rename resource, dù volume cũ còn nằm đâu đó. Trước upgrade/rename, ghi lại identity và mapping cụ thể.

## 16. Nền tảng cho Kubernetes: PV, PVC, StorageClass

Kubernetes có các lớp:

| Khái niệm | Vai trò | Chú ý |
| --- | --- | --- |
| `PersistentVolume` (PV) | Đối tượng đại diện tài nguyên storage | Có capacity, access mode, reclaim policy, node affinity |
| `PersistentVolumeClaim` (PVC) | Yêu cầu cấp storage của workload | Bind tới PV/provision theo StorageClass |
| `StorageClass` | Mô tả cơ chế provision/storage policy | Performance, zone, expansion, reclaim default tùy provider |
| CSI driver | Tích hợp storage backend | Phải thử mount, snapshot, resize, permissions |
| `volumeClaimTemplates` | Tạo PVC riêng cho từng ordinal của StatefulSet | Tên và retention policy quan trọng |
| `VolumeSnapshot` | Snapshot qua CSI API khi được hỗ trợ | Không tự bảo đảm consistency/backup độc lập |

### 16.1. ReadWriteOnce không có nghĩa chỉ một pod luôn luôn

`ReadWriteOnce` (RWO) thường giới hạn việc mount read-write vào một **node**, nhưng không phải lúc nào cũng bảo đảm chỉ đúng một pod sử dụng volume. `ReadWriteOncePod` (khi supported) có semantics mạnh hơn về một pod độc quyền. Cần đánh giá CSI driver/version và Redis deployment để tránh **hai Redis processes cùng sửa một data directory**.

### 16.2. PV reclaimPolicy và PVC retention là hai tầng

- `persistentVolumeReclaimPolicy` như `Delete` hoặc `Retain` ảnh hưởng số phận volume backend sau khi PVC bị xóa/release.
- StatefulSet có thể có `persistentVolumeClaimRetentionPolicy` theo phiên bản Kubernetes, chi phối việc xóa PVC của template khi StatefulSet xóa hoặc scale down.
- Một policy `Retain` không tự giữ được data nếu admin xóa backend disk trực tiếp.

Không suy “đã dùng StatefulSet thì PVC không bao giờ bị xóa”. Phải kiểm tra policy **trên môi trường thật**.

## 17. StatefulSet thay vì Deployment khi Redis cần identity ổn định

Một Redis standalone có PVC vẫn có thể chạy bằng Deployment được thiết kế cẩn thận, nhưng StatefulSet thường thích hợp hơn khi cần:

- Tên pod ổn định theo ordinal.
- Mỗi pod/ordinal có PVC riêng.
- Thứ tự khởi tạo/xóa phù hợp với topology có state.
- Liên kết DNS/service discovery với từng node.
- Quy trình rescheduling kiểm soát volume attach/detach.

```text
redis-0 --> data-redis-0 (PVC riêng)
redis-1 --> data-redis-1 (PVC riêng)
redis-2 --> data-redis-2 (PVC riêng)
```

**Đừng hiểu ba pods của một StatefulSet có nghĩa đã có Redis replication.** Redis replication, Sentinel, Cluster slot ownership, ACL/TLS và readiness phải được cấu hình riêng. Không chỉ tăng `replicas: 3` rồi cho cả ba process cùng đọc một thư mục hay tự coi chúng là một cluster.

## 18. Tại sao không share một PVC ghi giữa nhiều Redis primaries?

Nếu Redis A và Redis B cùng ghi `dump.rdb`/AOF trong một thư mục, các tệp tạm, manifest và rename operations có thể tranh chấp. Redis **không** được thiết kế như một shared-disk database để hai primaries tự điều phối cùng data dir bằng RWX.

```text
SAI:
  Pod redis-A ---> RWX PVC /data <--- Pod redis-B
  (cả hai redis-server ghi cùng các file persistence)

ĐÚNG VỀ NGUYÊN TẮC:
  Pod redis-A ---> PVC-A /data
  Pod redis-B ---> PVC-B /data
  Redis replication/Cluster protocol quản lý sao chép/tính nhất quán
```

Nếu cần nhiều replicas, mỗi Redis process phải có storage độc lập theo topology và replication protocol; đừng dùng cùng PVC như một cách “tiết kiệm” storage.

## 19. Mẫu ConfigMap, Service và StatefulSet có PVC

Ví dụ dưới đây minh họa **một Redis standalone** chạy với PVC riêng và cấu hình từ ConfigMap. Không triển khai nguyên mẫu trên production: nó chưa có TLS/NetworkPolicy, lưu secret riêng, chính sách backup, HA và probe readiness theo nghiệp vụ.

**Điều kiện trước:** namespace đã tồn tại; có StorageClass mặc định hỗ trợ PVC; Secret tên `redis-deploy-002-acl` với key `users.acl` đã được tạo an toàn theo quy trình; image/UID/GID và quyền mount đã được kiểm tra trên cluster thử nghiệm.

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: redis-deploy-002-config
data:
  redis.conf: |
    port 6379
    bind 0.0.0.0
    protected-mode yes
    dir /data
    dbfilename dump.rdb
    appendonly yes
    appendfsync everysec
    save 900 1
    aclfile /run/redis-acl/users.acl
---
apiVersion: v1
kind: Service
metadata:
  name: redis-deploy-002-headless
spec:
  clusterIP: None
  selector:
    app: redis-deploy-002
  ports:
    - name: redis
      port: 6379
      targetPort: redis
---
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: redis-deploy-002
spec:
  serviceName: redis-deploy-002-headless
  replicas: 1
  selector:
    matchLabels:
      app: redis-deploy-002
  template:
    metadata:
      labels:
        app: redis-deploy-002
    spec:
      terminationGracePeriodSeconds: 60
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        fsGroup: 10001
        fsGroupChangePolicy: OnRootMismatch
      containers:
        - name: redis
          image: redis:7.4
          command: ["redis-server"]
          args: ["/etc/redis/redis.conf"]
          ports:
            - name: redis
              containerPort: 6379
          resources:
            requests:
              cpu: 250m
              memory: 512Mi
            limits:
              memory: 1Gi
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          startupProbe:
            tcpSocket:
              port: redis
            periodSeconds: 5
            failureThreshold: 30
          readinessProbe:
            tcpSocket:
              port: redis
            periodSeconds: 5
          livenessProbe:
            tcpSocket:
              port: redis
            periodSeconds: 10
          volumeMounts:
            - name: data
              mountPath: /data
            - name: config
              mountPath: /etc/redis
              readOnly: true
            - name: acl
              mountPath: /run/redis-acl
              readOnly: true
            - name: temp
              mountPath: /tmp
      volumes:
        - name: config
          configMap:
            name: redis-deploy-002-config
        - name: acl
          secret:
            secretName: redis-deploy-002-acl
        - name: temp
          emptyDir: {}
  volumeClaimTemplates:
    - metadata:
        name: data
      spec:
        accessModes: ["ReadWriteOnce"]
        resources:
          requests:
            storage: 8Gi
```

### 19.1. Đây là ví dụ cấu trúc, không phải cách bật Redis public

`bind 0.0.0.0` cho Redis lắng nghe trong network namespace pod để Service có thể kết nối. Nó **không kiểm soát ai được truy cập Service**. Phải bổ sung Kubernetes NetworkPolicy, hạn chế nguồn pod/namespace, dùng TLS/mTLS theo kiến trúc, Redis ACL hợp lệ và service account RBAC. Không expose NodePort/LoadBalancer ra Internet cho Redis data port.

### 19.2. Secret users.acl phải được quản lý riêng

Định dạng ACL (chỉ minh họa, **không chứa password thật**):

```text
user default off
user app on >REPLACE_WITH_STRONG_SECRET ~cache:* +ping +get +set +del +expire
```

Trên môi trường thật, credential phải được tạo/lưu bằng secret manager hoặc Kubernetes Secret theo chính sách của tổ chức, không đặt plaintext trong ConfigMap hay Git repository. Khả năng ghi `ACL SAVE` khi ACL file được mount read-only không phù hợp; cập nhật ACL qua quy trình quản lý Secret/config và rollout có kiểm soát.

### 19.3. Vì sao chọn TCP probes ở ví dụ?

Để giữ manifest ngắn và không nhúng secret vào script probe, mẫu dùng TCP socket. Đây chỉ kiểm tra **listener**; không chứng minh Redis đã xác thực thành công, là primary, có quyền ghi hoặc có dữ liệu đúng. Với production, cần xây readiness/observability phù hợp ACL/TLS và mode Redis, tránh in password trong `exec` args/process list.

### 19.4. Vì sao securityContext có thể không chạy ngay?

UID `10001` chỉ là ví dụ, image Redis đã chọn có thể có entrypoint/path behavior khác. `fsGroup`/`fsGroupChangePolicy` còn phụ thuộc CSI driver và mount semantics; PVC mới hoặc volumes đã có file cũ có thể gặp ownership mismatch. **Kiểm thử khởi động và việc tạo RDB/AOF** trước khi áp dụng. Với CSI không hỗ trợ đổi ownership theo cách mong muốn, cần provision volume đúng UID/GID hoặc init job được cấp quyền, không bật root vĩnh viễn một cách tùy tiện.

### 19.5. Cập nhật version và PVC retention

Mẫu không định nghĩa `persistentVolumeClaimRetentionPolicy`; hành vi retention thực tế phải kiểm tra theo Kubernetes version, StatefulSet/policy và PV reclaimPolicy. Khi vận hành, pin image digest, chọn StorageClass rõ ràng và ghi lại mapping PVC/PV/zone trước rolling update.

## 20. fsGroup, supplemental groups và CSI drivers

Một lỗi triển khai thường gặp:

```text
StatefulSet pod bắt đầu với uid=10001
PVC được mount /data nhưng owner root:root mode 0700
Redis: Can't open /data/appendonlydir/... Permission denied
```

### 20.1. fsGroup làm gì?

Trong Kubernetes, `fsGroup` chỉ định group dùng cho filesystem access của pod trên những volume/driver phù hợp. Kubernetes hoặc CSI có thể điều chỉnh quyền group của volume để process trong pod truy cập. Nhưng:

- Không phải mọi loại volume/CSI đều hỗ trợ ownership management giống nhau.
- Việc quét/chown/chgrp trên volume nhiều file có thể làm startup lâu.
- `fsGroupChangePolicy: OnRootMismatch` có thể giảm một số thao tác khi quyền thư mục gốc đã đúng, nhưng không tự sửa mọi file sâu bên trong nếu trạng thái đã mâu thuẫn.
- `runAsUser` xác định UID process; `runAsGroup` xác định primary GID; `fsGroup` có vai trò khác.
- Driver có thể dùng chính sách `fsGroupPolicy` hoặc cơ chế mount groups riêng.

### 20.2. Cách chẩn đoán

Trong pod lab có quyền phù hợp:

```bash
kubectl describe pod redis-deploy-002-0
kubectl get pvc
kubectl get pv
kubectl logs redis-deploy-002-0
```

Nếu image chứa công cụ:

```bash
kubectl exec redis-deploy-002-0 -- id
kubectl exec redis-deploy-002-0 -- ls -ldn /data
```

Đây là các lệnh **quan sát**, không đảm bảo tất cả được phép bởi RBAC hoặc pod image. Nếu `kubectl exec` không thể chạy shell/id, dùng debug pod có quyền được kiểm soát hoặc job staging; không tự chmod/chown toàn volume production.

### 20.3. Init container chown có rủi ro gì?

Một số triển khai dùng init container có quyền root để chỉnh owner của mount trước khi Redis start. Nếu volume rất lớn, đệ quy đổi owner có thể mất nhiều thời gian, tăng load và gây rủi ro quyền truy cập; Pod Security Admission có thể cấm root. Ưu tiên **provision quyền đúng từ đầu**, test CSI behavior và chỉ dùng migration/init job sau khi được phê duyệt.

## 21. PVC có thể còn nhưng pod không chạy

PVC tồn tại chưa đủ để mount thành công. Các trạng thái cần phân biệt:

| Tín hiệu | Khả năng |
| --- | --- |
| `PVC Pending` | StorageClass/provisioner/capacity/zone binding chưa đáp ứng |
| `Pod Pending` | Scheduler không tìm được node phù hợp với volume/node affinity/resource requests |
| `ContainerCreating` kéo dài | Mount attach/detach, volume permissions, CSI driver |
| `CrashLoopBackOff` | Redis startup fail: config/ACL/path/persistence/format/permissions |
| `Multi-Attach error` | Volume đang gắn vào node khác hoặc attach chưa kết thúc |
| `Read-only file system` | Mount backend hoặc option sai, snapshot mounted read-only |
| `No space left on device` | Disk bytes/inodes/quota cạn |
| Startup lâu | Redis đang load AOF/RDB lớn hoặc ownership adjustment |

### 21.1. Volume zone affinity

Một block volume được provision trong availability zone A có thể không được attach vào node của zone B. StatefulSet có node/pod scheduling và storage affinity; không giả định Kubernetes có thể chuyển volume sang bất kỳ node/zone nào.

### 21.2. Force delete pod không chữa lỗi lưu trữ

`kubectl delete pod --force --grace-period=0` có thể phá quá trình dừng đúng và dẫn đến hai node cùng tin còn process đang hoạt động nếu storage/cluster đang phân vùng. Không dùng như bước đầu khi PVC không attach; cần xác định node cũ thực sự không ghi, bảo đảm fencing và xử lý theo runbook storage.

## 22. Redis primary/replica trong Kubernetes: storage phải tách riêng

Một topology HA có primary và replicas thường cần mỗi Redis process một data directory/PVC độc lập:

```mermaid
flowchart TD
    APP["Java services"] --> P["Redis primary / PVC-P"]
    P -->|"Redis replication protocol"| R1["Replica 1 / PVC-R1"]
    P -->|"Redis replication protocol"| R2["Replica 2 / PVC-R2"]
    S["Sentinel hoặc Cluster control plane"] --> P
    S --> R1
    S --> R2
    R1 -->|"Tạo RDB đã xác minh"| BK["Kho backup độc lập"]
```

PVC-P, PVC-R1 và PVC-R2 có thể cùng storage platform, nhưng phải là **các volume khác nhau** có quy tắc ownership/snapshot riêng. Phân bố vùng lỗi nếu yêu cầu HA, giám sát replication lag và storage performance.

### 22.1. Volume không tự biến standalone thành Sentinel/Cluster

Kubernetes sẽ cố đưa pod trở lại theo controller, nhưng nó không tự bầu Redis primary mới theo semantics Redis. Muốn auto failover cần Redis Sentinel/Cluster hoặc giải pháp operator/managed service đúng topology. Một Redis standalone với một PVC có thể cần nhiều phút attach ở node khác; đó là **restart/recovery**, không phải replication HA.

### 22.2. Replica cùng storage platform chưa là backup

Nếu ứng dụng ghi sai hoặc xóa key, các thay đổi có thể được replicate sang tất cả replicas. PVC của replica không giữ recovery point cũ. Backup cần **snapshot có mốc, lưu ngoài failure domain, retention và restore test**.

### 22.3. Sentinel cũng cần quản lý config/writable paths

Sentinel có state/config và cơ chế cập nhật file config trong vận hành. Không mount Sentinel configuration chỉ đọc một cách máy móc nếu phiên bản/kiến trúc cần nó tự ghi trạng thái. Hãy phân biệt **Redis dataset persistence** với **Sentinel config state**, bảo vệ cả hai nhưng không chia sẻ cùng thư mục dữ liệu với primary.

## 23. Redis Cluster: PVC theo node và hash slots

Redis Cluster có nhiều primaries, mỗi primary giữ các hash slots của nó. Storage cần tương ứng với **node identity, dataset shard và slot ownership**.

- Không copy một PVC snapshot từ node A lên node B rồi cho cả hai dùng cùng Redis Cluster node identity.
- Không khởi chạy hai Redis processes trên một thư mục cấu hình node/appendonly.
- Migrate/reshard cần xem source/destination memory/disk và backlog của replicas.
- Khi PVC A bị mất, backup của shard B không chứa dữ liệu shard A.
- PVC snapshot từng node có thời điểm khác nhau: không mặc nhiên là một **global consistent snapshot**.
- Backup Cluster cần đủ shards, topology manifest và kịch bản restore riêng.

### 23.1. Đừng “mở nhiều replicas” bằng cách dùng chung volume

Khi Redis Cluster node ID/slot config được lưu trên cùng volume và mount cho nhiều pods, các node có thể tạo xung đột identity/topology, dữ liệu và persistence files. Thiết kế đúng là **mỗi ordinal một PVC**, Redis replication/Cluster protocol quản lý dữ liệu giữa chúng.

### 23.2. Cần kiểm tra sau storage migration

```bash
redis-cli -c -p 7000 CLUSTER INFO
redis-cli -c -p 7000 CLUSTER SHARDS
redis-cli -c -p 7000 INFO replication
```

Port chỉ minh họa. Cần xác minh slot coverage, primary/replica relationships, Redis node identities, AOF/RDB trạng thái tốt và Java client routing; không chỉ xem đủ số pods Ready.

## 24. Backup và VolumeSnapshot: hai phương thức phục hồi khác nhau

Một snapshot PVC/block volume là **ảnh chụp storage**; tính nhất quán của Redis dataset phụ thuộc driver, filesystem, trạng thái Redis và cách phối hợp lúc chụp. Redis RDB là **artifact logic của Redis** được tạo theo cơ chế Redis.

| Cơ chế | Mức bảo đảm mặc định | Kiểm tra bổ sung |
| --- | --- | --- |
| RDB qua BGSAVE | Dataset snapshot của Redis process khi BGSAVE hoàn tất | Copy khỏi node, checksum, metadata, restore |
| AOF files | Persistence log của Redis theo cấu hình | Nhất quán multi-part manifest/fsync/rewrite |
| Kubernetes VolumeSnapshot | Ảnh chụp storage theo CSI | Application consistency, volume availability, portability, restore drill |
| Copy live `/data` | Sao chép file theo thời điểm copy | Có thể thiếu tính nhất quán, không tự an toàn |
| Backup immutable/offsite | Recovery point ngoài miền lỗi đã chọn | Credentials, retention, checksum, restore và RPO/RTO |

### 24.1. Vì sao VolumeSnapshot chưa phải backup độc lập?

VolumeSnapshot có thể được lưu trên cùng storage backend/region hoặc chịu chung quyền xóa. Nếu backend mất hoặc account bị xâm nhập, snapshot cũng có thể mất. Muốn chống **host/AZ/region/account-wide failure**, cần thiết kế tách biệt phù hợp và kiểm tra khả năng phục hồi.

### 24.2. Restore không phải luôn copy RDB vào đang chạy

Không thay `dump.rdb`/AOF của Redis process đang ghi bằng file từ backup rồi kỳ vọng server tự đọc ngay và an toàn. Quy trình thông thường là dựng instance **cô lập**, stop Redis có kiểm soát, khôi phục file hợp lệ đúng config/path, startup và kiểm tra dữ liệu trước khi cutover.

### 24.3. Redis ACL không bảo vệ file backup

Nếu người vận hành có quyền đọc snapshot PVC hoặc object storage, họ có thể lấy nội dung Redis dù không có ACL `GET`. Phải bảo vệ volume/snapshot/backup bằng IAM, encryption, network controls và audit riêng.

## 25. Vòng đời khi nâng cấp Redis image

Quy trình rolling upgrade một workload Redis có state cần xét:

1. Chọn Redis target version và xác minh khả năng đọc RDB/AOF, modules/functions, config/ACL và Java client.
2. Tạo backup artifact độc lập đã verify/restore trước khi đổi image.
3. Ghi lại PVC/PV mapping, Redis node identities, topology và failure domains.
4. Kiểm tra memory/disk headroom trong AOF rewrite, RDB load và resync.
5. Thiết kế thứ tự upgrade theo standalone, Sentinel hay Cluster mode.
6. Đo time-to-ready, replication lag, error rate, p99 và failover behavior.
7. Không cho hai Redis processes cùng mount một data dir để “giảm downtime”.
8. Giữ plan rollback dựa trên **backup/version compatibility**, không chỉ pin image cũ.

### 25.1. Downgrade binary có thể không đọc file mới

Nếu image Redis mới ghi persistence format hoặc cấu trúc/module data không được binary cũ hỗ trợ, lệnh “đổi image về phiên bản cũ” **không bảo đảm phục hồi được**. Cần thử restore/rollback trên staging với dữ liệu tương đương trước khi quyết định.

### 25.2. Không sửa trực tiếp image running

Một container đang chạy không phải nơi duy trì thay đổi cấu hình bằng tay. Sử dụng declarative config, image digest và quy trình thay thế có kiểm soát. Mọi thay đổi thuộc config file/Secret/ACL phải có cách triển khai/rollback rõ ràng.

## 26. Java Lettuce/Jedis: reconnect không bằng tính bền vững

Một Java service có thể kết nối lại Redis mới rất nhanh nhưng dữ liệu cache/state vẫn khác trước:

- Nếu Redis nạp RDB cũ, một số key mới có thể mất.
- Nếu AOF thiếu phần cuối sau crash, write đã ACK có thể chưa persist.
- Nếu node được promote từ replica lag, Redis role thay đổi và state có thể thiếu write gần nhất.
- Nếu dữ liệu cũ không tương thích serializer mới, `GET` có thể trả byte nhưng ứng dụng deserialize lỗi.
- Nếu Redis Cluster node address/slot mapping thay đổi, client phải refresh topology.

### 26.1. Không retry mù với operation có side effect

```java
// Pseudocode Java: không suy lệnh chưa chạy chỉ vì timeout.
try {
    incrementStockReservationCounter();
} catch (RedisConnectionException ex) {
    // Outcome có thể UNKNOWN nếu command đã được gửi.
    // Ghi operation ID và đối soát trước khi retry.
    markOperationForReconciliation();
}
```

`RedisConnectionException` ở đây là tên minh họa theo API/Lettuce; exception cụ thể phụ thuộc client/phiên bản. Mục tiêu là tách **confirmed error** với **unknown outcome** sau disconnect.

### 26.2. Probe ứng dụng phải đo đúng nghiệp vụ

Một probe Java/HTTP có thể:

- Kiểm tra Redis connectivity/auth/TLS.
- Xác minh đúng primary/Cluster slot routing cho command write.
- Đo cache hit/miss, serialization, Redis command p95/p99.
- Kiểm tra replica read lag/consistency policy nếu đọc từ replica.
- Giám sát health của Stream consumer/group và nhiệm vụ còn pending.

`PING=PONG` chỉ chứng minh một phần. Đừng viết health probe ghi key mỗi giây vào production mà không có lifecycle/TTL/cleanup phù hợp.

## 27. Metrics tối thiểu cho container có persistent Redis

| Nhóm | Metric/tín hiệu | Điều tra gì? |
| --- | --- | --- |
| Container | Restarts, termination reason, exit code, OOMKilled | Vì sao Redis rời tiến trình? |
| Volume | PVC bound, mount errors, attach/detach latency | Storage có sẵn sàng? |
| Filesystem | Capacity used/free, inode usage, fs errors | Disk/inode có sắp đầy? |
| I/O | fsync latency, disk IOPS/latency, throttling | Persistence có gây tail latency? |
| Redis persistence | `rdb_last_bgsave_status`, `aof_last_write_status` | RDB/AOF có lỗi? |
| Redis memory | `used_memory`, `used_memory_rss`, maxmemory | RAM/cgroup có dư cho COW? |
| Redis replication | Link/lag/offset, full sync | Replica có theo kịp và sẵn sàng failover? |
| Redis availability | Client connection/timeout/reconnect | Java có phục vụ được không? |
| Backup | Last verified artifact, restore drill time, RPO | Có thể khôi phục nếu volume mất? |
| Security | ACL/TLS failures, volume/snapshot IAM changes | Có thay đổi không được phép? |

### 27.1. Cảnh báo theo kết quả, không chỉ tín hiệu đơn lẻ

`PVC Bound` không chứng minh Redis đã nạp AOF xong. `rdb_last_bgsave_status=ok` không chứng minh bản sao đã có trên storage ngoài node. `container restart count=0` không chứng minh dữ liệu đang được backup.

Một cảnh báo đáng hành động thường kết hợp **persistence error + số write bị từ chối + disk headroom**, hoặc **replication link down + thiếu backup recoverable**.

### 27.2. Đọc log với giới hạn bảo mật

Log Redis có thể chứa đường dẫn config, tên client, address, command detail và đôi khi key-related metadata. Không dump ACL secrets, TLS keys hoặc toàn bộ `/data` vào hệ thống log không có quyền truy cập phù hợp.

## 28. Runbook: Redis startup thất bại vì Permission denied

**Triệu chứng:** Pod lặp CrashLoopBackOff; log nhắc `/data/appendonlydir`, `dump.rdb` hoặc lỗi không thể mở/rename file.

1. Ghi lại namespace/pod/ordinal/image digest/securityContext.
2. Xác định PVC/PV đang gắn và mount path trong container.
3. Đọc Redis config `dir`/`appenddirname`, log và quyền file/parent directories.
4. Xác minh process UID/GID, `fsGroup`, CSI behavior, SELinux/AppArmor nếu có.
5. Chọn cách sửa quyền **đúng owner/group** trên volume theo quy trình change control; không `chmod -R 777`.
6. Nếu volume đang read-only, điều tra storage/backend trước khi remount hoặc ghi.
7. Khởi động canary/staging cùng cấu hình, kiểm tra Redis tạo AOF/RDB mới.
8. Kiểm tra file/persistence metrics và data readback sau rollout.
9. Bảo toàn volume/copy nếu nghi artifact hỏng; không xóa PVC để pod Ready giả.

**Không thực hiện:** đổi sang một `emptyDir` để bỏ lỗi rồi báo production đã phục hồi; khi đó Redis có thể chỉ chạy với **dataset mới rỗng**.

## 29. Runbook: container restart nhưng mất dữ liệu

**Triệu chứng:** Redis trở lại trạng thái Ready/PONG, nhưng key/Stream quan trọng biến mất.

1. Phân biệt **restart cùng container**, **recreate** và **Pod được reschedule**.
2. Kiểm tra mounts thực tế: đúng named volume/PVC chưa, data dir khớp `CONFIG GET dir` chưa?
3. Kiểm tra image/version/config có bật persistence không: `appendonly`, RDB `save` và logs startup.
4. Kiểm tra volume mapping trước/sau: có đổi tên Compose project/StatefulSet/PVC không?
5. Xem Redis load RDB/AOF nào, có lỗi/corruption và fallback không?
6. Đánh giá write có thực sự được persist trước SIGTERM/SIGKILL/host failure không.
7. Kiểm tra TTL expiration/eviction và liệu key bị `DEL` hợp lệ từ ứng dụng không.
8. Nếu cần khôi phục, xác định backup recovery point và restore vào instance cô lập.
9. Đối soát Java/DB/Streams và chọn rebuild/selective restore hoặc full recovery có phê duyệt.
10. Thêm test regression cho lần recreate mới và cảnh báo missing backup/mount drift.

### 29.1. Không lấy PING làm bằng chứng dữ liệu đã trở lại

Một Redis mới trống vẫn trả PONG. Test nên bao gồm `TYPE`, `GET`, `HGETALL`, `XLEN` hoặc sample queries được thiết kế và so với kỳ vọng nghiệp vụ.

## 30. Runbook: disk đầy hoặc AOF rewrite thất bại

1. Đọc events của pod/volume, `INFO persistence` và logs.
2. Xác định thiếu **bytes**, **inodes**, quota hay backend I/O errors.
3. Kiểm tra kích thước AOF base/incremental/manifest và các file rewrite/tạm; không xóa thủ công file khi Redis đang dùng.
4. Đánh giá Redis có từ chối write do RDB/AOF lỗi hay không, và tác động đến SLA.
5. Xác định nguyên nhân dataset tăng: key cardinality, TTL thiếu, Streams retention, payload lớn, client buffers.
6. Nếu StorageClass hỗ trợ expansion, lập kế hoạch tăng PVC có giám sát filesystem resize và capacity; không assume tất cả backends resize online.
7. Nếu cần giảm dataset, chỉ xóa **namespace có quyền và kế hoạch rebuild**, không `FLUSHALL` để dọn disk.
8. Nếu persistence corrupt, bảo toàn artifact/logs và dùng recovery procedure tương thích phiên bản.
9. Xác minh `INFO persistence`, write success, replication và backup resume sau xử lý.

### 30.1. Redis AOF rewrite có thể cần thêm disk

Ngay cả khi AOF hiện tại nhỏ hơn capacity, rewrite có thể tạo temporary/base files và tăng usage trong khi hoạt động. Capacity phải tính peak trong quá trình rewrite và retention của backup nội bộ nếu có.

## 31. Runbook: PVC không attach được sau node failure

1. Đọc `kubectl describe pod`/`pvc` và CSI events; xác định node cũ/new node, zone affinity.
2. Xác minh node cũ thực sự đã ngừng ghi và không còn Redis process đang giữ volume.
3. Đối chiếu access mode RWO/ReadWriteOncePod và attach controller/driver trạng thái.
4. Không force detach/delete khi có nguy cơ **hai writers**.
5. Nếu volume không thể chuyển zone, chọn đường HA replica/restore từ backup thay vì ép scheduler.
6. Dựng Redis trên volume được phép và kiểm tra persistence file, version, ownership.
7. Kiểm tra role/slot/replication trước khi mở Java traffic.
8. Ghi nhận thời gian service thực sự sẵn sàng để đo RTO, không lấy thời gian Pod Scheduled làm RTO.

## 32. Runbook: rolling update bị kẹt ở startup

- Container crash vì image không còn đọc được RDB/AOF phiên bản trước?
- `/data` bị đổi sang path khác và Redis startup với dataset trống?
- `fsGroup` đang thay quyền quá lâu?
- Startup probe thiếu ngân sách khi loading AOF lớn?
- ACL Secret/ConfigMap không mount được hoặc định dạng sai?
- Không đủ RAM để load dataset/copy-on-write?
- PVC ở zone không có node hợp lệ?
- Redis Sentinel/Cluster role/topology chưa sẵn sàng?
- Java client đang dùng endpoint cũ hoặc TLS cert cũ?

**Quy trình:** đọc trạng thái/bằng chứng, tạm dừng rollout theo cơ chế controller, bảo toàn dữ liệu, thử image/config tương thích với volume trong staging, có recovery checkpoint và chỉ tiếp tục khi data/HA probes đạt. Không xóa StatefulSet/PVC để ép rollout thành công.

## 33. Bảng quyết định: loại dữ liệu nào cần volume và backup?

| Tình huống | Volume bền vững | Replica/HA | Backup độc lập |
| --- | --- | --- | --- |
| Cache tạm, có thể rebuild nhanh | Có thể không bắt buộc | Theo latency/availability SLO | Có thể không cần cache backup |
| Cache warmup đắt, dữ liệu lớn | Có ích để warm-start | Tùy yêu cầu | Cân nhắc backup/restore để giảm chi phí |
| Session xác thực | Cần xét TTL và yêu cầu bảo mật | Thường cần HA | Không nên hồi sinh session cũ mù |
| Rate limiter/idempotency | Cần độ bền phù hợp correctness | Có thể cần | Nguồn đối soát quan trọng hơn chỉ backup |
| Redis Streams nghiệp vụ | Cần retention/persistence rõ | Cần HA theo RTO | Có, nếu events không thể rebuild |
| Inventory/state quan trọng | Persistence với RPO được định nghĩa | HA phù hợp | Backup/versioned + nguồn sự thật giao dịch |
| Redis Cluster đa shard | PVC riêng per shard/node | Replicas theo topology | Backup đủ shard và manifest |
| Stateless cache chỉ thử local | Có thể dùng container layer | Không | Không nếu mất dữ liệu được chấp nhận |

**Không có quy tắc “Redis phải luôn có PVC” áp dụng cho mọi cache**, cũng không có quy tắc “có PVC thì không cần backup”. Quyết định dựa trên **RPO, RTO, khả năng rebuild, giá trị dữ liệu và failure domains**.

## 34. Các hiểu nhầm phổ biến

| Nhận định sai | Cách hiểu đúng |
| --- | --- |
| “Container restart luôn xóa dữ liệu.” | Restart cùng container có thể giữ writable layer, nhưng replace thì khác |
| “Docker image chứa dataset mới nhất.” | Image chủ yếu chứa binary/config, không tự chứa writes runtime |
| “Named volume là backup.” | Volume có thể mất/corrupt; backup cần recovery point độc lập |
| “Đã mount /data thì Redis chắc chắn ghi vào đó.” | Phải kiểm tra `dir` và AOF directory thực |
| “RDB/AOF lưu ra disk nghĩa mọi write đã bền.” | Phụ thuộc snapshot/fsync/crash model |
| “appendfsync everysec đảm bảo tối đa chính xác 1 giây mất dữ liệu.” | Crash/storage stall có thể làm kết quả khác kỳ vọng |
| “Copy một AOF file khi Redis đang chạy là đủ.” | Multi-part AOF và rewrite cần backup nhất quán |
| “chmod 777 là giải pháp tốt cho Permission denied.” | Tạo lỗ hổng file/data; sửa owner, group, CSI, mount đúng |
| “UID 999 đúng cho mọi Redis image.” | UID/GID phụ thuộc image/version/runtime |
| “fsGroup tự sửa mọi filesystem permissions.” | Phụ thuộc driver và trạng thái volume |
| “ReadWriteOnce nghĩa tuyệt đối một pod.” | Semantics thường theo node; xem ReadWriteOncePod |
| “Hai Redis pods có thể ghi chung một PVC RWX.” | Không an toàn nếu cùng data dir |
| “StatefulSet 3 replicas là Redis Cluster.” | Cần Redis replication/slot protocol cấu hình riêng |
| “PVC Bound nghĩa Redis dữ liệu đã nạp xong.” | Bound chỉ nói storage claim đã liên kết |
| “Pod Ready vì TCP probe nghĩa Redis primary nhận write.” | TCP không xác minh role/ACL/dataset |
| “Có volume nên không cần graceful shutdown.” | Vẫn có dữ liệu chưa fsync/snapshot |
| “SIGKILL tương đương SIGTERM.” | SIGKILL không cho tiến trình cleanup |
| “CPU/RAM limit cũng chính là maxmemory.” | Cgroup và Redis memory accounting khác nhau |
| “Eviction bảo đảm chống mọi container OOM.” | Fork/COW và buffers vẫn tiêu tốn RAM |
| “docker compose down -v chỉ dọn container.” | Có thể xóa dữ liệu named volume |
| “Xóa Pod Kubernetes sẽ xóa PVC.” | Không mặc định; phụ thuộc lifecycle và policies |
| “Xóa PVC luôn chỉ xóa một Kubernetes object vô hại.” | PV reclaim policy có thể xóa storage backend |
| “PV reclaim Retain nghĩa backup offsite có sẵn.” | Retain không tạo recovery point ngoài backend |
| “VolumeSnapshot luôn application-consistent.” | Phụ thuộc CSI và phối hợp Redis |
| “Replica có PVC riêng chính là backup.” | Delete/write lỗi cũng replicate |
| “Cluster có 3 primary, backup 1 PVC đủ cả data.” | Cần đủ các shards và manifest |
| “Rollback image sẽ đọc được mọi format AOF/RDB mới.” | Phải test downgrade compatibility |
| “Redis PONG là hoàn thành restore.” | Cần kiểm tra key/value, TTL, Stream và ứng dụng |
| “Tăng maxmemory bằng giới hạn container là an toàn.” | Không còn headroom cho RSS/overhead/COW |
| “Bật readOnlyRootFilesystem nghĩa /data phải read-only.” | Có thể mount writable volume riêng tại /data |

## 35. Bài lab kiểm chứng tổng hợp

Hãy dùng **Redis lab riêng** để trả lời các câu hỏi sau bằng bằng chứng:

1. Tạo named volume và Redis AOF, ghi một `SET`, một `HSET`, một `XADD`.
2. Xem `CONFIG GET dir` và `INFO persistence` rồi đối chiếu mounts của container.
3. Dừng container bằng `docker stop -t 60`, xóa container (không xóa volume), tạo lại cùng volume.
4. Đọc lại key, Hash fields và Stream length; ghi nhận điều kiện nào được bảo toàn.
5. Lặp lại bằng container **không gắn volume** và remove/recreate: điều gì khác?
6. Thử mô hình bind mount chỉ trên thư mục host lab, ghi nhận UID/GID trước khi sửa quyền.
7. Dựng một YAML StatefulSet giả lập với PVC, `fsGroup` và những nguồn cấu hình/Secret tách biệt.
8. Giải thích vì sao TCP startup probe vẫn có thể PASS khi ACL user Java không ghi được.
9. Đề xuất headroom RAM/disk cho RDB/AOF rewrite; nêu những metric cần đo để kiểm chứng.
10. Thiết kế backup RDB độc lập và cách restore vào Redis lab cô lập, không overwrite production.

**Tiêu chí PASS:** câu trả lời chỉ rõ Redis version/image, các mount paths, mode persistence, dữ liệu trước/sau recreate, UID/GID, file/persistence status và các bước phục hồi thực tế. Không cần chạy thử lỗi destructive trên production để hoàn thành.

## 36. Câu hỏi ôn tập và bài tập thiết kế

1. Phân biệt container image, writable layer và persistent volume theo vòng đời.
2. Vì sao xóa rồi tạo container mới có thể làm mất dữ liệu dù `docker restart` giữ được?
3. Cấu hình `dir` khác gì `dbfilename` và `appenddirname`?
4. Redis chỉ bật RDB, vừa SET xong thì SIGKILL: tại sao key có thể mất dù volume còn?
5. `appendfsync everysec` khác `appendfsync always` ở rủi ro và chi phí nào?
6. Khi copy AOF trong Redis 7.x, vì sao phải xét manifest/base/incremental files?
7. So sánh Docker named volume, bind mount và tmpfs.
8. Một bind mount không tồn tại trên host tạo ra rủi ro gì?
9. Tại sao kiểm tra mount và `CONFIG GET dir` phải làm cùng nhau?
10. UID/GID khác nhau giữa host và Redis process dẫn tới lỗi gì?
11. Vì sao quyền thư mục cha quan trọng khi Redis rename RDB/AOF?
12. `chmod -R 777` tạo rủi ro nào cho backup và dữ liệu Redis?
13. Khi nào rootless Docker khác `runAsNonRoot` trong Kubernetes?
14. `fsGroup` được áp dụng theo những điều kiện nào và có giới hạn gì?
15. Vì sao `fsGroupChangePolicy: OnRootMismatch` không luôn sửa mọi quyền bên trong?
16. Khi nào init container chown có thể làm startup chậm?
17. Vì sao `readOnlyRootFilesystem` vẫn có thể dùng cùng writable `/data`?
18. `docker compose down -v` khác `docker compose down` thế nào?
19. Redis container nhận SIGTERM như thế nào và vì sao PID1 quan trọng?
20. SIGKILL hoặc node failure tác động RPO thế nào?
21. Grace period 60 giây có bảo đảm Redis luôn lưu đủ mọi write không?
22. Java client timeout khi `XADD` trong lúc restart có thể có outcome gì?
23. Vì sao `PING` không chứng minh AOF đã khôi phục toàn bộ dataset?
24. Startup probe khác readiness probe và liveness probe ra sao?
25. Một TCP probe thành công có kiểm chứng Redis TLS/ACL không?
26. `maxmemory` khác giới hạn RAM container/cgroup thế nào?
27. Vì sao AOF rewrite/RDB BGSAVE có thể đẩy RSS hoặc disk usage vượt mức dự kiến?
28. Khi volume báo full nhưng `df -h` còn chỗ, nên kiểm tra gì về inode/quota?
29. `stop-writes-on-bgsave-error` tác động thế nào khi RDB lỗi?
30. StatefulSet giúp gì hơn Deployment đối với Redis có state?
31. `volumeClaimTemplates` và PVC theo ordinal có ý nghĩa gì?
32. Phân biệt `ReadWriteOnce` và `ReadWriteOncePod`.
33. Vì sao không gắn cùng PVC RWX cho hai Redis primaries?
34. PV reclaimPolicy `Delete` và `Retain` khác nhau thế nào?
35. Vì sao xóa PVC có thể làm mất disk thật, dù không xóa Pod?
36. StorageClass/CSI ảnh hưởng volume attachment, snapshot và quyền tệp như thế nào?
37. Pod chuyển sang zone khác nhưng PVC nằm zone cũ sẽ gặp gì?
38. Redis Sentinel/Cluster có được tạo tự động chỉ bằng `replicas: 3` không?
39. Vì sao một replica với PVC riêng vẫn chưa là backup?
40. Redis Cluster cần những dữ liệu backup nào từ các shards?
41. VolumeSnapshot có bảo đảm consistency của Redis application không?
42. Nâng cấp image Redis cần kiểm tra tính tương thích nào với RDB/AOF?
43. Vì sao rollback binary không chắc phục hồi được dataset?
44. Một `CrashLoopBackOff` với Permission denied cần runbook kiểm tra những gì?
45. Một pod Ready nhưng key biến mất sau rollout: hãy liệt kê ít nhất năm giả thuyết.
46. Khi PVC bị Multi-Attach, tại sao không force detach/delete ngay?
47. Đề xuất dashboard cho disk, inode, fsync latency, Redis persistence và pod restarts.
48. Vì sao backup độc lập phải tách khỏi host/storage account hiện tại?
49. Thiết kế kế hoạch migrate Redis standalone sang StatefulSet có RPO/RTO rõ ràng.
50. Nêu acceptance criteria để tuyên bố “container được tạo lại nhưng Redis data vẫn khôi phục đúng”.

## 37. Checklist trước khi triển khai production

- [ ] Đã phân loại dữ liệu Redis: cache có thể rebuild hay state không thể mất.
- [ ] Có RPO/RTO rõ cho restart, host loss, failover và khôi phục từ backup.
- [ ] `dir`, `appenddirname`, `dbfilename` trùng với thư mục được mount.
- [ ] Cấu hình RDB/AOF và fsync policy đã kiểm thử với workload.
- [ ] Không dùng writable layer hoặc `emptyDir` cho dữ liệu bắt buộc phải bền.
- [ ] Named volume/PVC identity được quản lý ổn định qua recreate/upgrade.
- [ ] Không chia sẻ một writable data dir cho nhiều Redis processes.
- [ ] UID/GID/group/SELinux/CSI permission được xác minh trên thực tế.
- [ ] Không dựa vào `chmod 777` để xử lý mount permission.
- [ ] Có startup/readiness/liveness probes phù hợp và timeout có kiểm soát.
- [ ] Graceful termination và PID1 signaling được kiểm thử với dataset lớn.
- [ ] `maxmemory` chừa headroom cho Redis RSS, buffers và fork/COW.
- [ ] PVC capacity, inode, storage IOPS và disk latency có monitoring/alert.
- [ ] PV/PVC reclaim/retention policies được đọc và ghi vào runbook.
- [ ] StatefulSet/PVC scheduling phù hợp node/zone affinity và storage backend.
- [ ] Redis Sentinel/Cluster/replication được cấu hình riêng, không dựa vào replicas count.
- [ ] TLS, ACL, Secrets và network isolation áp dụng theo security policy.
- [ ] Backup ngoài failure domain hiện tại và restore drill đã PASS.
- [ ] Đã kiểm chứng Redis image/version và RDB/AOF compatibility trước upgrade.
- [ ] Có runbook khi volume missing, Permission denied, disk full, crash và rollback.
- [ ] Có test dữ liệu sau container recreate bằng key/value/TTL/Streams và Java API.
- [ ] Không có lệnh `down -v`, xóa PVC hay force delete trong automation cleanup production thiếu phê duyệt.

**Ghi nhớ:** Container chỉ là **môi trường chạy Redis**, không phải đơn vị bảo đảm độ bền của dữ liệu. Named volume, bind mount hoặc PVC giữ **tệp RDB/AOF ngoài vòng đời container**, nhưng chỉ hữu ích khi Redis thực sự ghi đúng `dir`, có quyền UID/GID, còn dung lượng/I/O và đã persist thay đổi theo RPO cho phép. `fsGroup`, StatefulSet và PV reclaim policies phải được kiểm chứng với CSI/version; **mỗi Redis node cần data directory riêng**. Khi SIGTERM, crash, OOM kill hoặc rolling update, cần kế hoạch graceful shutdown, startup/readiness theo nghiệp vụ, Java reconnect và xử lý outcome UNKNOWN. Volume không thay replica/HA và càng không thay **backup độc lập có restore test**. Thành công của triển khai được đo bằng **khả năng đọc lại dữ liệu đúng sau recreate/failover cùng thời gian phục hồi chấp nhận được**, không chỉ Pod Running hay Redis PONG.

