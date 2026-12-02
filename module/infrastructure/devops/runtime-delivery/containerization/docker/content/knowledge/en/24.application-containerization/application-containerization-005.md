# Kết nối cơ sở dữ liệu qua mạng và giữ dữ liệu ngoài lớp ghi

## Mục tiêu và bối cảnh

Khi **container hóa ứng dụng** bằng Docker, hai câu hỏi phải được giải quyết cùng lúc:

1. **Ứng dụng tìm được cơ sở dữ liệu bằng cách nào?** Ví dụ một API chạy trong container `api` cần kết nối PostgreSQL ở container `db` qua địa chỉ, cổng, thông tin xác thực và network phù hợp.
2. **Dữ liệu còn ở đâu sau khi container database bị xóa hoặc tạo lại?** PostgreSQL liên tục ghi data files, WAL, metadata và indexes. Nếu những file đó chỉ nằm trong **lớp ghi của container** (*container writable layer*), vòng đời dữ liệu có thể bị buộc chặt vào vòng đời container thay vì được quản lý như tài sản độc lập.

Trong chương **Container hóa ứng dụng** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`, chúng ta vận dụng kiến thức Docker Engine, Dockerfile, image, network, volumes, BuildKit và Compose để xây mô hình **application stateless + database stateful**. Mục tiêu không phải thuộc lòng một lệnh `docker run -p`, mà hiểu các ranh giới: tên/địa chỉ của container có thể thay đổi, host port khác container port, một process `running` chưa chắc `ready`, và **volume tồn tại độc lập với lớp ghi của container nhưng không thay thế backup**.

### Sau bài học, bạn có thể

1. Phân biệt **ứng dụng stateless** với phần dữ liệu có trạng thái của database, và nhận diện những thư mục bắt buộc phải persist.
2. Giải thích **user-defined bridge network, Compose service DNS, cổng container, published host port, `localhost` và network scope**.
3. Kết nối ứng dụng tới database bằng `DB_HOST=db`, `DB_PORT=5432` trong cùng Compose network, không hard-code container IP.
4. Dùng `depends_on: condition: service_healthy` như một hỗ trợ startup ordering, đồng thời thiết kế **retry/backoff/reconnect** khi database khởi động chậm hoặc gián đoạn lúc runtime.
5. Giữ dữ liệu PostgreSQL **ngoài container writable layer** bằng Docker named volume, hiểu điểm khác với bind mount.
6. Biết ảnh hưởng của `docker compose stop`, `up --force-recreate`, `down`, `down -v`, `volume rm`, đổi tên project và Docker host.
7. Tự chạy bài lab PostgreSQL 17 và container client, **ghi rồi đọc lại một hàng dữ liệu sau `down`/`up`**.
8. Bảo vệ credential bằng Compose secrets (với hiểu biết về giới hạn mã hóa của Compose local), tách các quyền DB, không publish cổng DB không cần thiết.
9. Lập kế hoạch backup/restore có kiểm thử, migration, upgrade database và giám sát disk/I/O/WAL.
10. Chẩn đoán DNS failure, connection refused, timeout, sai listener, lỗi authentication, volume permissions và “mất dữ liệu” do chọn sai volume/project.

> **Hai nguyên tắc trọng tâm:** Kết nối tới database bằng **tên service + container port trên một network được kiểm soát**. Dữ liệu database phải nằm trên **persistent volume hoặc storage có vòng đời riêng**, không phụ thuộc việc giữ nguyên container writable layer.

## 1. Container ứng dụng và cơ sở dữ liệu có vòng đời khác nhau

Một API thường có thể được tái tạo từ cùng một image và cấu hình; trạng thái nghiệp vụ quan trọng cần nằm trong database, object storage, queue hoặc hệ thống tương đương. Database thì khác: bên cạnh process và image, nó quản lý **dữ liệu thay đổi theo thời gian** và metadata phải được duy trì nhất quán.

```mermaid
flowchart LR
    C["Client / reverse proxy"] --> A["API container<br/>stateless process"]
    A -->|"db:5432 trên Compose network"| D["PostgreSQL container"]
    D -->|"data directory"| V[("Docker named volume<br/>dbdata")]
    A -. "có thể recreate<br/>từ image" .-> A
    D -. "có thể recreate<br/>nhưng giữ volume" .-> V
```

Sơ đồ chỉ mô tả **một Docker Engine host**. Khi chuyển workload sang host khác, Docker local named volume không tự theo container tới máy mới; storage migration, replication hoặc backup/restore là một bước **riêng**.

### 1.1. Phân biệt các đối tượng

| Đối tượng | Ví dụ | Vòng đời và lưu ý |
| --- | --- | --- |
| Image | `postgres:17-alpine` | Artifact được kéo từ registry; không tự chứa dữ liệu người dùng phát sinh sau khi chạy |
| Container | Service `db` trong Compose | Chạy process PostgreSQL và có lớp ghi riêng |
| Container writable layer | File chưa nằm trên mounted volume | Tồn tại cùng container; thường mất khi container bị xóa |
| Named volume | `app05_lab_dbdata` | Docker quản lý storage riêng, có thể tái gắn khi container bị recreate |
| Bind mount | `/srv/postgres-data:/var/lib/postgresql/data` | Docker gắn directory của host, quyền và lifecycle do host/operator quản lý |
| Network | `app05_lab_backend` | Liên kết containers; có service-name DNS trên user-defined bridge |
| Database credentials | DB user/password, certificate | Không nên bake vào image; quản lý cấp phát, rotation và quyền độc lập |
| Backup | `pg_dump`/physical backup + WAL theo nhu cầu | Bản dữ liệu có thể phục hồi; **không đồng nghĩa** volume đang còn tồn tại |

### 1.2. “Lớp ghi” là gì?

Docker image thường gồm nhiều **read-only image layers**. Khi chạy container, storage driver cung cấp một **writable layer** ở phía trên, để process có thể thay đổi những path không bị mount đè. Với một số backend như `overlay2`, thao tác sửa file từ layer dưới có thể phát sinh **copy-up**; chi tiết tùy storage driver.

```text
Container view (ví dụ):
  /app/...                      image layers + writable layer
  /tmp/...                      thường là writable layer / tmpfs tùy mount
  /var/lib/postgresql/data/...  Docker volume khi được mount đúng

                  ┌───────────────────────────┐
                  │ Container writable layer  │  ← gắn với container
                  ├───────────────────────────┤
                  │ Read-only image layers    │  ← gắn với image
                  └───────────────────────────┘

  dbdata volume  ────────────────> /var/lib/postgresql/data
               (storage riêng, không ở writable layer)
```

**Dừng container không làm mọi file trong writable layer biến mất ngay.** Nếu container vẫn tồn tại, layer ghi vẫn gắn với nó. Rủi ro xuất hiện khi **xóa/recreate** container hoặc dọn storage: writable layer bị loại bỏ cùng container. Trái lại, named volume được giữ độc lập trừ khi có thao tác xóa/tái cấu hình storage tương ứng.

Đừng kết luận “Docker luôn xóa mọi dữ liệu khi restart”; phải phân biệt **restart**, **remove**, **recreate**, **volume lifecycle** và **host failure**.

### 1.3. Vì sao database cần filesystem phù hợp?

PostgreSQL không chỉ ghi `table.csv`: nó có heap/index pages, transaction logs (**WAL**), catalog, checkpoint và metadata. Database dùng cơ chế fsync/flush và thứ tự ghi để đảm bảo độ bền và khả năng phục hồi sau crash trong phạm vi cấu hình/hạ tầng phù hợp.

Đối với database thực, cần xem xét **latency I/O, filesystem semantics, durability, quota, free space, backup, crash consistency và cơ chế snapshot**. Một volume lưu trong host filesystem kém tin cậy hoặc bị đầy không trở thành production-grade chỉ vì khai báo `volumes:`.

## 2. Kết nối database qua mạng Docker: dùng đúng tên và cổng

Với Docker Compose trên một Docker Engine chạy Linux containers, project thường có user-defined bridge network. Mỗi service được gắn vào network có thể **phân giải tên service** của các service khác **cùng network** qua Docker embedded DNS.

Ví dụ ứng dụng ở service `api` gọi PostgreSQL:

```text
api container:
    DB_HOST=db
    DB_PORT=5432
    DB_NAME=appdb
    DB_USER=appuser

    DNS: "db" -> IP hiện tại của endpoint database trong network
    TCP: db:5432
    Auth: PostgreSQL protocol + credential
```

Docker tự chọn IP endpoint trên mạng bridge theo IPAM; **không hard-code** IP như `172.24.0.3` vì IP có thể thay khi container được recreate. Compose **service name `db`** là tham chiếu logic thuận tiện khi các services chia sẻ network.

### 2.1. `localhost` có nhiều nghĩa tùy network namespace

Nếu API chạy trong container riêng:

```text
127.0.0.1 trong container api → chính api
127.0.0.1 trong container db  → chính db
127.0.0.1 trên Docker host    → host network namespace
```

Vì vậy `DB_HOST=localhost` bên trong API **không trỏ tới container PostgreSQL** trong một Compose network bình thường. Dùng `DB_HOST=db` (hoặc một network alias/FQDN được thiết kế rõ ràng). Tên `host.docker.internal` là cơ chế khác để truy cập **host** trong một số môi trường, không thay thế service DNS cho database cùng project.

### 2.2. Container port không phải published host port

Giả sử PostgreSQL lắng nghe `5432/tcp`:

| Ai kết nối? | Địa chỉ/cổng được dùng | Có cần `ports:` của database? |
| --- | --- | --- |
| Service `api` cùng network | `db:5432` | **Không** |
| Container test cùng network | `db:5432` | **Không** |
| `docker compose exec db` dùng Unix socket | Local socket trong DB container | **Không** |
| Công cụ trên **host** | `127.0.0.1:15432` nếu cấu hình `ports: ["127.0.0.1:15432:5432"]` | **Có**, nếu chủ đích đi qua host port |
| Máy ở LAN/Internet | Tùy ingress/proxy, firewall và chính sách | **Không nên công khai DB** khi không thật sự cần |

Khi client container kết nối `db:5432`, nó không sử dụng `15432` của host. Lệnh `EXPOSE 5432` trong image chỉ là metadata; không tự publish host port. Với ứng dụng cùng bridge, **không cần công bố cổng database ra host** để giao tiếp nội bộ.

### 2.3. Tạo và kiểm tra network

Trong Compose có thể đặt mạng riêng:

```yaml
services:
  api:
    image: example/api:1.0
    networks: [backend]
  db:
    image: postgres:17-alpine
    networks: [backend]

networks:
  backend:
    driver: bridge
```

`example/api:1.0` là image **minh họa**, không yêu cầu pull nguyên văn. Khi chạy, Compose thường tạo network tên dạng `<project>_backend`. Service name `db` phân giải **trong phạm vi network được chia sẻ**. Tên project giúp quản lý network khác nhau nhưng **không tự thay thế segmentation bảo mật, xác thực DB hoặc firewall**.

Lệnh quan sát:

```bash
docker compose ps
docker network ls
docker network inspect <project>_backend
docker inspect <api-container-id> --format '{{json .NetworkSettings.Networks}}'
```

`<project>` và `<api-container-id>` là placeholders; dùng giá trị thật từ `docker compose` và Docker labels. Network inspect cho biết endpoints, driver, IPAM và aliases, nhưng **không chứng minh** PostgreSQL process đã lắng nghe hoặc thông tin xác thực đúng.

### 2.4. Không đồng nhất “nối chung network” với “được phép truy cập DB”

Network membership tạo khả năng định tuyến/DNS, còn PostgreSQL **tự thực thi authentication và database privileges**. Database còn có `pg_hba.conf`, TLS settings, binding address và role permissions. Một container cùng network nhưng không có credential hợp lệ hoặc bị ACL từ chối vẫn không nên truy cập được dữ liệu.

Thiết kế production nên phân vùng service network theo nhu cầu và dùng **database role ít đặc quyền** cho ứng dụng: không mặc định cấp `SUPERUSER`, `CREATEDB`, `CREATEROLE` hoặc toàn quyền schema. Không cho workload bất kỳ điều khiển Docker socket để “giải quyết network”.

## 3. Startup ordering, healthcheck và khả năng phục hồi kết nối

Đặt `depends_on: [db]` trong Compose **không tự bảo đảm** PostgreSQL đã sẵn sàng xử lý câu SQL khi API bắt đầu chạy. Docker có thể báo container database `running` khi PostgreSQL đang init data directory, áp dụng WAL, chạy initialization scripts hoặc chuẩn bị nhận kết nối.

### 3.1. Tiến trình `running` khác database `ready`

```text
t0  Compose tạo DB container
t1  PostgreSQL entrypoint kiểm tra dữ liệu/init database
t2  Docker process state = running
t3  PostgreSQL mở listener TCP, bắt đầu nhận kết nối
t4  DB xử lý được SQL cần thiết cho ứng dụng
t5  Application khởi động đầy đủ và sẵn sàng nhận traffic
```

Các mốc là **minh họa**, không phải thứ tự thời gian tuyệt đối ở mọi triển khai. Một database đã nhận TCP connection có thể vẫn thiếu schema mới hoặc quyền cần thiết; `pg_isready` chỉ kiểm tra mức **accepting connections**, không chứng minh tất cả truy vấn nghiệp vụ thành công.

### 3.2. Compose `depends_on.condition: service_healthy`

```yaml
services:
  db:
    image: postgres:17-alpine
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -h 127.0.0.1 -p 5432 -U labowner -d labdb"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 20s

  api:
    image: example/api:1.0
    depends_on:
      db:
        condition: service_healthy
```

Đây chỉ là **đoạn minh họa timing**: database còn cần credential hợp lệ và data volume để chạy. `example/api:1.0` không phải image đã kiểm chứng. Nếu healthcheck của `db` chuyển `healthy`, Compose mới cho dependent service thỏa điều kiện startup tương ứng. Nhưng:

- Điều kiện này không buộc `api` phải hiểu schema đã được migrate đúng.
- Nó **không giám sát và chặn mọi request** của API khi DB sau đó bị unhealthy.
- Nó không đảm bảo database mãi còn reachable từ network của API.
- Nó không sửa được lỗi `DB_HOST=localhost` hoặc credential sai.

### 3.3. Retry và reconnect là bắt buộc ở runtime

Ngay cả một DB khỏe tại thời điểm start có thể mất kết nối do restart, failover, DNS/network thay đổi, host I/O, hết session hoặc timeout. API cần:

1. **Connection timeout** hữu hạn, không treo một request vô thời hạn.
2. **Bounded retries** với exponential backoff và jitter khi lỗi được phân loại là transient.
3. **Pool management**: đóng/loại các connections hỏng, thiết lập lại pool khi backend thay đổi.
4. **Transaction semantics**: không retry mù quáng những thao tác ghi không idempotent vì có thể lặp thanh toán hoặc ghi trùng.
5. **Readiness logic**: service không nhận traffic mới khi không thể đáp ứng chức năng bắt buộc; liveness không nhất thiết fail chỉ vì DB tạm thời lỗi.
6. **Alerting và observability** cho lỗi connection, query latency, saturation, số connection đang hoạt động.

Ví dụ pseudocode có backoff:

```python
# Minh họa thuật toán, không phải chương trình hoàn chỉnh.
import random
import time

max_attempts = 5
for attempt in range(max_attempts):
    try:
        db = connect_to_database(timeout_seconds=3)
        break
    except TransientConnectionError:
        if attempt == max_attempts - 1:
            raise
        delay = min(0.5 * (2 ** attempt), 8.0)
        time.sleep(delay + random.uniform(0.0, 0.2))
```

`connect_to_database` và `TransientConnectionError` là **placeholders**, cần thay bằng driver/exception classes thật. Chỉ retry lỗi **được chứng minh có thể phục hồi**; lỗi mật khẩu sai, role không đủ quyền, migration không tương thích hoặc TLS certificate mismatch thường cần sửa cấu hình chứ không nên retry liên tục.

### 3.4. `restart: unless-stopped` không sửa sai kết nối

Restart policy quản lý vòng đời container khi process kết thúc và các tình huống daemon/container restart theo rules. Nó **không** tự giải quyết DB chưa ready, không tự rotate password và không tự restart khi Docker healthcheck chuyển `unhealthy`. Nếu ứng dụng crash do sai `DB_HOST` rồi được restart liên tục, bạn chỉ tạo crash loop.

Xem logs/health, sửa config, đảm bảo retry trong ứng dụng và đặt startup budget phù hợp trước khi thay restart policy.

## 4. Giữ dữ liệu PostgreSQL ngoài container writable layer

Docker cung cấp hai kiểu storage mount thường gặp cho dữ liệu bền vững:

- **Named volume**: Docker quản lý volume object và vị trí lưu, thường phù hợp để chạy database local/lab/single-host với volume driver phù hợp.
- **Bind mount**: gắn directory/path host đã xác định vào container; hữu ích khi operator muốn kiểm soát host path, nhưng có thêm rủi ro permissions, filesystem và đường dẫn theo daemon host.

`tmpfs` là một loại mount khác dùng **bộ nhớ** trên Linux; phù hợp với dữ liệu tạm nhạy cảm hoặc cache không cần giữ sau khi container dừng, **không phù hợp để lưu database bền vững**.

### 4.1. Khai báo named volume

Với **Docker Official PostgreSQL image 17**, một ví dụ volume mount:

```yaml
services:
  db:
    image: postgres:17-alpine
    volumes:
      - dbdata:/var/lib/postgresql/data

volumes:
  dbdata: {}
```

Ở đây `dbdata` là **volume key** trong Compose. Tên Docker volume thực thường có dạng `<project>_dbdata`, phụ thuộc project name và các cài đặt resource `name:`/`external`. Destination `/var/lib/postgresql/data` là path data directory thích hợp cho **image PostgreSQL 17 được chọn trong ví dụ này**.

**Chú ý theo major version:** PostgreSQL Official Docker image có thể thay đổi quy ước `PGDATA`, `VOLUME` và đường dẫn đề xuất giữa các major versions (đáng chú ý từ phiên bản 18). Đừng tự thay `postgres:17-alpine` bằng `postgres:18` hoặc `latest` rồi giữ nguyên mount path mà không đọc hướng dẫn migration/mount path của image version mới.

### 4.2. Named volume không phải “ổ đĩa nằm bên ngoài Docker host”

Volume nằm ngoài **writable layer của container**, nhưng với driver `local`, dữ liệu vẫn thường nằm **trên filesystem của Docker daemon host** (hoặc Linux VM mà Docker Desktop sử dụng). Điều này có nghĩa:

- Xóa/recreate container thường **không xóa** named volume đang được giữ.
- Mất disk/host hoặc xóa volume vẫn có thể làm mất dữ liệu.
- Hai Docker daemons khác nhau **không tự chia sẻ** một named volume trùng tên.
- `docker compose down` thường giữ named volumes; `down -v` có thể xóa volumes thuộc phạm vi Compose được yêu cầu.
- Volume không tự cung cấp replication, encryption, snapshot nhất quán hay backup.

**Từ “persistent” nghĩa là tồn tại độc lập với container lifecycle trong phạm vi storage được thiết kế**, không phải “bất tử và không bao giờ mất dữ liệu”.

### 4.3. So sánh named volume, bind mount, writable layer và tmpfs

| Tiêu chí | Container writable layer | Named volume | Bind mount | tmpfs |
| --- | --- | --- | --- | --- |
| Gắn với vòng đời container? | **Có** | **Không trực tiếp** | **Không trực tiếp** | Dữ liệu tạm trong RAM |
| Giữ dữ liệu sau `docker rm`? | **Không**, với file chỉ ở layer | Thường **có** nếu chưa xóa volume | Có nếu host path vẫn còn | Không |
| Đường dẫn storage | Docker storage driver quản lý | Docker volume driver quản lý | Operator chọn source path host | RAM và cơ chế swap/host tùy cấu hình |
| Dùng cho database data dir? | Không khuyến nghị | Thường hợp lý với driver/storage phù hợp | Có thể, cần quản trị filesystem/permissions | **Không** cho dữ liệu cần bền vững |
| Di chuyển sang host khác | Không tự mang theo | Cần backup/restore hoặc shared driver có chủ đích | Cần di chuyển host path/storage | Không |
| Rủi ro thường gặp | Mất dữ liệu khi recreate | Xóa nhầm volume, host disk failure | UID/GID, SELinux, path không tồn tại, thiếu fsync semantics | Mất ngay khi dừng/crash |

Việc đổi từ volume sang bind mount không tự giải quyết performance hay quyền. Storage cần được đánh giá theo **durability semantics, IOPS, fsync, capacity, ownership, backup** và hỗ trợ của Docker Engine, VM/host/platform.

### 4.4. Ví dụ bind mount có chủ đích

```yaml
services:
  db:
    image: postgres:17-alpine
    volumes:
      - type: bind
        source: /srv/postgres/appdb-data
        target: /var/lib/postgresql/data
```

**Đây là ví dụ cấu hình, không phải lệnh chạy ngay:** source phải tồn tại trên **Docker daemon host**, có filesystem phù hợp, quyền UID/GID tương thích với Postgres process, đủ dung lượng và backup policy. Trên Docker Desktop, source có thể nằm trên host được chia sẻ vào Linux VM với đặc tính performance khác Linux native; trên remote context không tự copy path local từ laptop sang server.

Đối với database có yêu cầu I/O cao, tránh tùy tiện đặt data dir lên network file sharing hoặc host bind path không có bảo đảm POSIX/fsync cần thiết. Đừng sửa SELinux bằng cách tắt policy toàn host; cần chọn mount labeling/context chính xác theo tài liệu Docker và OS.

### 4.5. Image `VOLUME` không thay cho volume được quản lý rõ ràng

Một số database images khai báo `VOLUME` trong Dockerfile. Nếu người dùng không gắn persistent source rõ ràng đúng path, Docker có thể tạo **anonymous volume** cho path đó. Dữ liệu có thể vẫn tồn tại sau khi container bị xóa ở một số thao tác, nhưng dễ trở thành **orphan volume** khó nhận diện, khó tái gắn và có thể bị prune khi không còn reference.

Với production và lab có kiểm thử persistence, **khai báo named volume tường minh** cùng đúng data directory là cách dễ kiểm soát hơn. Trong Compose, cần phân biệt `volumes` service mount và top-level `volumes` resource.

## 5. Thiết kế Compose: mạng riêng, volume và thông tin xác thực

Mô hình cần ít nhất ba ranh giới:

1. **Network:** chỉ các containers cần DB mới tham gia backend network.
2. **Storage:** `/var/lib/postgresql/data` của PostgreSQL 17 được gắn vào named volume, không dùng container writable layer.
3. **Credentials:** mật khẩu không được ghi trực tiếp trong image, Dockerfile, Compose YAML hoặc logs.

### 5.1. Không publish database port nếu không cần

Mô hình an toàn hơn cho một project nhỏ:

```mermaid
flowchart LR
    LB["Client / ingress"] --> API["API service<br/>frontend + backend"]
    API -->|"db:5432 / TCP"| DB["PostgreSQL service<br/>backend only"]
    DB --> V[("Named volume<br/>persistent data")]
    DEV["Operator"] -. "docker compose exec<br/>trong môi trường được phép" .-> DB
```

Database không khai báo `ports:` ở Compose thì ứng dụng cùng network **vẫn dùng được `db:5432`**. Để chạy `psql` từ host, ưu tiên `docker compose exec`/client container có quyền. Nếu business workflow thật sự cần host connectivity, có thể cân nhắc một **loopback port binding** giới hạn với xác thực và chính sách firewall phù hợp:

```yaml
# Chỉ ví dụ cho môi trường development kiểm soát được.
ports:
  - "127.0.0.1:15432:5432"
```

**Không thêm** `5432:5432` vô điều kiện: không ghi host IP có thể khiến Docker publish trên nhiều host interfaces, làm database trở nên reachable ngoài dự kiến. Bind loopback cũng không thay thế việc kiểm tra phiên bản Docker/IPv6/direct routing/firewall thực tế.

### 5.2. Compose `secrets` để không đưa password vào environment trực tiếp

Ví dụ:

```yaml
services:
  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

Docker Official PostgreSQL image hỗ trợ biến **`POSTGRES_PASSWORD_FILE`** ở entrypoint. Container đọc password qua file `/run/secrets/db_password`, còn Compose source là `./secrets/db_password.txt` trên host. `secrets:` của Compose local thường cấp một **read-only file mount**; nó **không tự mã hóa** host source file. Với production, provision secret từ secret manager/encrypted storage với quyền hẹp, audit và rotation.

Khi thiết kế container ứng dụng, phải bảo đảm **ứng dụng biết đọc secret từ file**. Không phải mọi framework/database driver tự động đọc biến kết thúc `_FILE`; một số image hỗ trợ convention này qua entrypoint, nhưng app tự viết cần đọc file hoặc một integration tương ứng.

### 5.3. Không dùng root/superuser cho ứng dụng production

Trong Docker Official PostgreSQL image, `POSTGRES_USER` dùng để tạo **database superuser ban đầu** nếu database chưa có dữ liệu (và thiết lập theo entrypoint). Đặt `POSTGRES_USER=appuser` trong lab **không khiến role `appuser` tự trở thành một role ít đặc quyền**. Vì vậy:

- Lab có thể dùng một role khởi tạo đơn giản để dễ quan sát.
- Production phải tạo **role ứng dụng riêng** với quyền `CONNECT`, `USAGE`, `SELECT/INSERT/UPDATE/...` đúng schema/table và revoke quyền không cần thiết.
- Role migration/schema owner có thể cần quyền rộng hơn nhưng nên tách khỏi runtime API role.
- Password DB admin và runtime application password phải có vòng đời riêng; không dùng một tài khoản admin chung cho mọi service.

Đây là điểm cần review khi “container hóa ứng dụng đã chạy được” chuyển thành “deploy đủ an toàn”.

### 5.4. Secret path trong Compose không phải mã hóa at-rest

Một file `./secrets/db_password.txt` trên host có thể vẫn tồn tại sau `docker compose down`. Khi bạn sao lưu thư mục source hoặc cho nó vào Git/build context, nó có thể bị lộ. Cần:

- Không commit plaintext credentials vào Git.
- Dùng `.gitignore` **và** kiểm soát secret scanning; `.gitignore` không xóa lịch sử đã commit.
- Đặt path nguồn ngoài Docker build context nếu có thể, hoặc loại trừ bằng `.dockerignore`.
- Không log `cat /run/secrets/db_password`, biến shell chứa password, connection strings có credential.
- Nhận thức rằng người có quyền cao trên host hoặc Docker socket có thể tiếp cận dữ liệu được mount.
- Xây quy trình revoke/rotate tại issuer/database chứ không chỉ thay file nguồn.

**Không nhầm bí mật runtime với BuildKit secrets:** `RUN --mount=type=secret` cấp credential tạm cho **bước build**, còn `services.<service>.secrets` cấp file cho **container đang chạy**. Không dùng `ARG DB_PASSWORD`/`ENV DB_PASSWORD` để bake credential vào image.

## 6. Bài thực hành A — Kết nối PostgreSQL qua service name

Bài thực hành có một **PostgreSQL server** và một **PostgreSQL client** chạy trong hai containers riêng trên cùng user-defined bridge network. Client sẽ truy vấn `db:5432`, không cần host port. Sau đó tạo bảng, ghi một dòng và chứng minh dữ liệu vẫn còn sau khi project containers bị xóa rồi tạo lại cùng named volume.

**Tại sao không dùng một API thực trong lab?** Mục tiêu của bài là quan sát chính xác **đường mạng và storage lifecycle**. Image `postgres:17-alpine` có sẵn công cụ `psql`, nên dùng một container client riêng giúp kiểm chứng TCP/DNS mà không phải thêm package manager hoặc credentials vào image API mẫu. Phần ứng dụng kết nối qua driver thực được trình bày ở mục 8.

### 6.1. Điều kiện và cảnh báo

- Có Docker Engine chạy **Linux containers**, Docker Compose V2 hỗ trợ `depends_on.condition: service_healthy` và `docker compose up --wait` (nếu dùng tùy chọn `--wait`).
- Docker daemon **test/local**, có thể pull `postgres:17-alpine`; đủ RAM, disk và quyền tạo volume/network.
- Bash shell trên Linux/macOS/WSL để thực hiện ví dụ heredoc; PowerShell cần điều chỉnh cú pháp multiline.
- Thư mục bài lab mới `app05-lab/`, project name `app05_lab` **chưa thuộc về ứng dụng khác**.
- File password chứa **dummy credential**, không dùng credential công ty hay database thật.
- Không sử dụng `down -v`, `volume rm`, `prune` hoặc xóa host files trong các bước kiểm tra persistence.

Trước khi tạo tài nguyên:

```bash
docker context show
docker version
docker compose version
docker compose ls --all

docker ps -a --filter label=com.docker.compose.project=app05_lab
docker volume ls --filter label=com.docker.compose.project=app05_lab
docker network ls --filter label=com.docker.compose.project=app05_lab
```

Nếu tài nguyên/project `app05_lab` đã tồn tại, **dừng và chọn tên riêng khác**. Không chạy `docker compose down` để dọn project chưa xác định owner.

### 6.2. Chuẩn bị nguồn secret giả

Tạo thư mục **mới** `app05-lab/`, đổi thư mục làm việc vào đó, rồi tạo file:

```bash
umask 077
mkdir -p ./secrets
printf 'local-demo-password-only-do-not-reuse\n' > ./secrets/db_password.txt
chmod 600 ./secrets/db_password.txt

test -s ./secrets/db_password.txt
ls -l ./secrets/db_password.txt
```

Chỉ dùng chuỗi demo vô hại ở trên. `chmod 600` là quyền filesystem, **không phải mã hóa**; người có quyền cao trên host vẫn có thể đọc. Không in nội dung file trong logs/terminal và không commit thư mục `secrets` vào Git.

### 6.3. Tạo `compose.yaml` hoàn chỉnh

Đặt file `compose.yaml` trong cùng thư mục `app05-lab/`:

```yaml
name: app05_default

services:
  db:
    image: postgres:17-alpine
    restart: unless-stopped
    environment:
      POSTGRES_USER: labowner
      POSTGRES_DB: labdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - dbdata:/var/lib/postgresql/data
    networks:
      - backend
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -h 127.0.0.1 -p 5432 -U labowner -d labdb"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 20s

  client:
    image: postgres:17-alpine
    # Client chỉ để có sẵn psql và giữ container chạy phục vụ thao tác exec.
    entrypoint: ["sh", "-c", "sleep 3600"]
    depends_on:
      db:
        condition: service_healthy
    networks:
      - backend
    secrets:
      - db_password

networks:
  backend:
    driver: bridge

volumes:
  dbdata: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

**Đọc đúng các quyết định của file:**

| Cấu hình | Vai trò |
| --- | --- |
| `name: app05_default` | Tên dự phòng từ file; bài lab dùng `-p app05_lab` ghi đè |
| `db.image: postgres:17-alpine` | Cố định major version để mount đúng data directory cho ví dụ |
| `POSTGRES_PASSWORD_FILE` | DB entrypoint đọc password từ secret file, không cần YAML chứa password |
| `dbdata:/var/lib/postgresql/data` | Gắn PostgreSQL 17 data dir vào named volume |
| `backend` | Cả client và DB cùng user-defined bridge, DNS name `db` |
| Không có `ports:` | Không công bố port `5432` ra host |
| `pg_isready ...` | Healthcheck kết nối tới PostgreSQL listener qua loopback DB container |
| `depends_on: service_healthy` | Đợi DB đạt health status khi tạo `client` |
| `client.entrypoint` | Giữ client tồn tại để chạy `psql` bằng `docker compose exec` |
| `client.secrets` | Cấp quyền đọc dummy password cho client; app production nên dùng secret riêng/quyền hẹp |

`POSTGRES_USER=labowner` tạo **role bootstrap có đặc quyền lớn** trong môi trường demo, không phải khuôn mẫu cấp quyền cho application production. File này cũng **không có API thật**; client chỉ dùng `psql` để chứng minh network/auth/persistence.

### 6.4. Kiểm tra cấu hình trước khi `up`

```bash
docker compose -p app05_lab -f compose.yaml config
docker compose -p app05_lab -f compose.yaml config --services
```

`config` xác nhận mô hình Compose có hai services và mount đúng đường dẫn nguồn file. Tuy nhiên, nó **không chứng minh** source storage bền vững, app process đã sẵn sàng hay mật khẩu đúng tại backend. Trên ứng dụng thực, output config còn có thể tiết lộ paths/metadata nhạy cảm, không đăng công khai khi chưa rà.

### 6.5. Khởi động và kiểm tra health

```bash
# Dùng trên Compose V2 hỗ trợ --wait:
docker compose -p app05_lab -f compose.yaml \
  up -d --wait --wait-timeout 120

docker compose -p app05_lab -f compose.yaml ps
docker compose -p app05_lab -f compose.yaml logs --tail 50 db
```

Nếu phiên bản Compose không hỗ trợ `--wait`, chạy `up -d`, quan sát `docker compose ps` và đọc `.State.Health` của container `db` trước khi truy vấn. Không thêm `sleep 10` cố định rồi coi là đảm bảo readiness.

Kỳ vọng `db` **healthy** và `client` **running**. Vì client chỉ chạy `sleep`, nó không có healthcheck riêng và `running` **không chứng minh** truy vấn SQL thành công. Bước sau sẽ kiểm chứng thực tế.

### 6.6. Xác minh client nhìn thấy database qua DNS và TCP

```bash
# Kiểm tra PostgreSQL đang chấp nhận TCP connections trên tên service.
docker compose -p app05_lab -f compose.yaml \
  exec -T client pg_isready -h db -p 5432 -U labowner -d labdb

# Kiểm tra network endpoint mà Compose đã tạo.
docker network ls --filter label=com.docker.compose.project=app05_lab
docker network inspect app05_lab_backend \
  --format '{{json .Containers}}'
```

Tên network thực có thể khác nếu project/resource được cấu hình `name:` hoặc `external`, nên trước khi inspect, **xác nhận tên từ `docker network ls`**. Kết quả `pg_isready` dự kiến là `accepting connections`; công cụ này **không xác thực giao dịch SQL với password đúng**, do đó còn bước `psql` ngay sau đây.

Thử kiểm tra vì sao `localhost` là sai nếu dùng từ client container:

```bash
# Đây là TCP loopback của chính client, không phải container db.
docker compose -p app05_lab -f compose.yaml \
  exec -T client sh -c \
  'if pg_isready -h 127.0.0.1 -p 5432 -U labowner -d labdb; then echo "UNEXPECTED: investigate listener"; else echo "EXPECTED: no PostgreSQL listener inside client"; fi'
```

Thông thường `client` không chạy PostgreSQL server, nên `127.0.0.1:5432` sẽ không sẵn sàng. Nếu test bất ngờ thành công, kiểm tra đang chạy đúng container/context hay có process khác trong client. **Không nhầm loopback container với loopback Docker host**.

### 6.7. Chạy một truy vấn thực tế qua TCP `db:5432`

Trong lab, để tránh in dummy password ra terminal, câu lệnh bên dưới đọc nội dung file secret **bên trong client**, cấp `PGPASSWORD` tạm cho tiến trình `psql` và thực hiện `SELECT` qua hostname `db`.

```bash
docker compose -p app05_lab -f compose.yaml \
  exec -T client sh -c \
  'PGPASSWORD="$(cat /run/secrets/db_password)" exec psql -h db -p 5432 -U labowner -d labdb -v ON_ERROR_STOP=1 -tAc "SELECT current_database(), current_user, inet_server_port();"' 
```

**Chỉ dùng phương pháp `PGPASSWORD` này với dummy credential trong lab.** Giá trị được biến thành environment variable của tiến trình `psql` trong thời gian thực thi; trên production, cần quản lý thông tin xác thực bằng cơ chế được phê duyệt (libpq passfile có permissions thích hợp, workload identity, proxy/secret agent, hoặc driver đọc file/manager), vì process environment có thể bị introspect bởi chủ thể có quyền.

Kỳ vọng tên database là `labdb`, user `labowner` và server port `5432` (dạng hiển thị cột tùy `psql`). Đây là bằng chứng rằng **DNS, TCP reachability, authentication và SQL execution** đã hoạt động từ container client sang container database.

### 6.8. Tạo bảng và một dòng dữ liệu trong volume

Với Bash, dùng **heredoc** gửi SQL vào stdin của `psql`; không cần `docker cp`, không cài công cụ vào container đang chạy và không cần mở cổng DB ra host:

```bash
docker compose -p app05_lab -f compose.yaml \
  exec -T client sh -c \
  'PGPASSWORD="$(cat /run/secrets/db_password)" exec psql -h db -p 5432 -U labowner -d labdb -v ON_ERROR_STOP=1' <<'SQL'
CREATE TABLE IF NOT EXISTS public.lab_notes (
    id INTEGER PRIMARY KEY,
    note TEXT NOT NULL
);

INSERT INTO public.lab_notes (id, note)
VALUES (1, 'persisted-in-named-volume')
ON CONFLICT (id) DO NOTHING;

SELECT id, note FROM public.lab_notes ORDER BY id;
SQL
```

Nếu dùng PowerShell, có thể lưu **chỉ đoạn SQL không nhạy cảm** vào một file thử nghiệm do bạn quản lý rồi pipe nội dung vào `docker compose exec -T client ...`; không đưa password thật vào tệp đó. Trong ví dụ, `ON CONFLICT DO NOTHING` giúp chạy lại phần INSERT mà không tạo dòng trùng ID=1. `ON_ERROR_STOP=1` làm `psql` trả lỗi khi SQL thất bại thay vì tiếp tục im lặng.

Kỳ vọng `SELECT` in hàng:

```text
 id |            note
----+-----------------------------
  1 | persisted-in-named-volume
```

Điều vừa chứng minh: process `psql` chạy trong container `client`, trao đổi SQL với `db:5432`, còn PostgreSQL ghi dữ liệu qua mount `dbdata`. Không có thao tác ghi trực tiếp vào image hay container writable layer tại data directory đã mount.

### 6.9. Quan sát chính xác named volume và mount

```bash
docker volume ls --filter label=com.docker.compose.project=app05_lab

db_id="$(docker compose -p app05_lab -f compose.yaml ps -q db)"
test -n "$db_id"
docker inspect "$db_id" \
  --format '{{json .Mounts}}'

docker inspect "$db_id" \
  --format '{{json .NetworkSettings.Networks}}'
```

Kỳ vọng `.Mounts` có mount kiểu `volume`, `Destination=/var/lib/postgresql/data` và `Name` thường là `app05_lab_dbdata`; network endpoint thuộc `app05_lab_backend`. Phải dựa trên output thực tế thay vì suy ra ID/IP, đặc biệt nếu có cấu hình network/volume name override.

**Không dùng** `docker volume inspect` để tuyên bố có backup. Nó chỉ hiển thị metadata của storage object, không chứng minh dữ liệu được đồng bộ sang host khác hay có điểm phục hồi nhất quán.

### 6.10. Dừng và xóa containers, giữ volume

Sau khi đã ghi dữ liệu và xác minh volume:

```bash
docker compose -p app05_lab -f compose.yaml ps

# Xóa containers và network của project, KHÔNG thêm -v.
docker compose -p app05_lab -f compose.yaml down

# Kiểm tra named volume vẫn tồn tại.
docker volume ls --filter label=com.docker.compose.project=app05_lab
```

Với `down` mặc định, Docker Compose thông thường **không xóa named volumes** khai báo trong file. Container `db` và `client` có thể đã bị xóa, network được dọn, nhưng `dbdata` vẫn còn. Trong khi `docker compose stop` chỉ dừng containers, `down` là một thử nghiệm mạnh hơn vì tạo lại container ở bước kế tiếp.

**Không thử `down -v` để “so sánh” khi muốn chứng minh persistence**: lệnh đó có thể xóa chính dữ liệu đang kiểm tra. Đây là thao tác destructive chỉ dùng khi chắc chắn muốn hủy storage thử nghiệm.

### 6.11. Khởi động lại cùng project và xác minh dữ liệu còn

```bash
docker compose -p app05_lab -f compose.yaml \
  up -d --wait --wait-timeout 120

docker compose -p app05_lab -f compose.yaml ps

printf 'SELECT id, note FROM public.lab_notes ORDER BY id;\n' |
  docker compose -p app05_lab -f compose.yaml \
    exec -T client sh -c \
    'PGPASSWORD="$(cat /run/secrets/db_password)" exec psql -h db -p 5432 -U labowner -d labdb -v ON_ERROR_STOP=1'
```

**Kết quả mong đợi:** dòng `id=1, note='persisted-in-named-volume'` vẫn còn. Compose đã tạo lại containers (có thể có ID/IP mới), nhưng PostgreSQL gắn lại **cùng named volume** nhờ project name và volume key không đổi. Dữ liệu không đến từ image hoặc `docker cp`; nó tồn tại trong storage object độc lập với container.

### 6.12. Hai phép so sánh để hiểu persistence đúng nghĩa

| Thao tác | Dữ liệu trong named volume | Lớp ghi/container |
| --- | --- | --- |
| `docker compose restart db` | Giữ nguyên | Container không bị xóa, process restart |
| `docker compose stop` rồi `start` | Giữ nguyên | Containers được giữ, start process trở lại |
| `docker compose up -d --force-recreate db` | Thường giữ nếu cùng mount/volume | DB container bị recreate; writable layer cũ không còn |
| `docker compose down` | **Thường giữ** named volume | Containers bị xóa |
| `docker compose down -v` | **Có thể xóa named volumes của project** | Containers bị xóa |
| Đổi `-p` từ `app05_lab` sang `other_lab` | Có thể dùng **volume mới**, dữ liệu cũ vẫn ở tên cũ | Containers/resources theo project mới |
| `docker volume rm <volume>` | **Xóa dữ liệu volume** nếu lệnh thực sự xóa thành công | Khác thao tác xóa container |
| Chuyển sang một Docker host khác | **Không tự mang theo local volume** | Cần triển khai mới và migration storage |

Vì thế “database trông như mất dữ liệu sau khi đổi Compose project name” không nhất thiết chứng minh volume đã bị xóa. Có thể DB đang dùng **volume khác còn rỗng**. Luôn kiểm tra `docker volume ls` và Docker labels/volume mount trước mọi thao tác restore hay xóa.

### 6.13. Dọn bài lab có kiểm soát

Sau khi kết thúc:

```bash
docker compose -p app05_lab -f compose.yaml ps -a
docker compose -p app05_lab -f compose.yaml down

# Kiểm tra lại volume/metadata của bài lab.
docker volume ls --filter label=com.docker.compose.project=app05_lab
docker volume inspect app05_lab_dbdata
```

Chỉ thực hiện `docker volume inspect app05_lab_dbdata` nếu đó là **tên thật đã xác minh** từ output. Để tránh xóa nhầm dữ liệu khi còn muốn xem lại bài, hãy **giữ volume**; nếu muốn hủy hẳn dummy data, phải xác minh đúng owner, tên và backup policy rồi thực hiện một thao tác xóa riêng. Ví dụ lệnh destructive được để **dạng comment**:

```bash
# Chỉ sau khi xác minh đây là volume demo, không có dữ liệu cần giữ:
# docker volume rm app05_lab_dbdata
```

File `./secrets/db_password.txt` vẫn nằm trên host và không được xóa bởi `down`; cần cleanup/revoke theo chính sách. Dummy password trong lab không có giá trị, nhưng với credential thật, việc xóa file **không** tự revoke password của database.

### 6.14. Lưu ý về độ dài phiên lab

Client trong ví dụ chạy `sleep 3600` (một giờ) để phục vụ thao tác `exec`. Nếu thực hành lâu hơn và client tự thoát, Compose sẽ báo container không running; có thể khởi động lại service `client` sau khi xác nhận đúng project, không cần xóa database/volume. Trong hệ thống thật, không dùng một process `sleep` làm ứng dụng: đây chỉ là container debug có `psql` để tách rõ kết nối qua mạng.

## 7. Khởi tạo database và giữ đúng volume khi redeploy

### 7.1. Các biến `POSTGRES_*` có phạm vi khởi tạo

PostgreSQL Official Image hỗ trợ những biến như `POSTGRES_USER`, `POSTGRES_PASSWORD`/`POSTGRES_PASSWORD_FILE`, `POSTGRES_DB` và các script ở `/docker-entrypoint-initdb.d/` để **khởi tạo cluster khi data directory chưa được initialize**.

Khi mount vào data directory một volume đã chứa database cluster hợp lệ, entrypoint thường **bỏ qua khởi tạo ban đầu**. Do đó:

- Đổi `POSTGRES_DB=another_db` trong Compose **không tự tạo hoặc đổi tên** database đã có.
- Đổi `POSTGRES_USER` **không tự đổi role/superuser** trong cluster đã init.
- Đổi file `POSTGRES_PASSWORD_FILE` **không tự rotate password** của database role hiện hữu.
- Chỉnh SQL script trong `/docker-entrypoint-initdb.d/` rồi restart container **không tự chạy lại script** nếu data dir đã initialized.
- Đổi image major version **không tự migrate database data format**.

Nếu ứng dụng cần schema mới, hãy dùng **database migration có versioning**, có thể là job riêng với quyền/schema owner thích hợp, không dựa vào init script để chạy lại mỗi deploy. Nếu cần đổi credential, cập nhật role password tại PostgreSQL theo quy trình an toàn rồi phân phối phiên bản mới đến ứng dụng.

### 7.2. Init script chỉ chạy khi phù hợp giai đoạn bootstrap

Ví dụ (minh họa, không chạy trên database có dữ liệu):

```yaml
services:
  db:
    image: postgres:17-alpine
    volumes:
      - dbdata:/var/lib/postgresql/data
      - ./init:/docker-entrypoint-initdb.d:ro
```

File SQL hoặc shell scripts trong `./init` có thể chạy trong quá trình **bootstrap lần đầu** khi image entrypoint nhận ra data directory chưa init. Cần xem thứ tự và hành vi cụ thể từ tài liệu của image, tránh scripts chứa secrets hoặc lệnh không idempotent.

Nếu SQL init fail, startup có thể dừng sau khi cluster đã tạo một phần; khi restart, không nhất thiết mọi script còn được chạy lại. Đừng xóa volume có dữ liệu production để “chạy init scripts thêm lần nữa”; điều đó có thể làm mất database. Dùng migration tool, backups và repair plan đúng tình huống.

### 7.3. Đổi Compose project name có thể tạo một database “trống” mới

Ví dụ trước chạy:

```bash
docker compose -p app05_lab -f compose.yaml up -d
```

thường tạo volume `app05_lab_dbdata`. Nếu lần sau operator quên `-p` và top-level name trong file là `app05_default`, Compose có thể tạo `app05_default_dbdata` thay vì dùng volume cũ. PostgreSQL nhận data directory trống và chạy bootstrap như lần đầu.

Kết quả dễ gây hiểu nhầm: “database của tôi đã biến mất sau khi deploy!”. Thực chất **volume cũ có thể vẫn tồn tại**, nhưng application đang truy cập một cluster khác.

Điều tra **chỉ đọc** trước khi sửa:

```bash
docker compose ls --all
docker volume ls
docker volume ls --filter label=com.docker.compose.project=app05_lab
docker volume ls --filter label=com.docker.compose.project=app05_default
```

Kiểm tra tên và mount source trong `docker inspect`, xác định đúng owner/data và có backup trước khi gắn/migrate. Không chạy `docker volume prune` vì tưởng những volumes cũ “không dùng nên thừa”.

### 7.4. `volumes.<key>.name` và `external` thay đổi naming/lifecycle

```yaml
volumes:
  dbdata:
    name: organization-dbdata
```

Khi đặt `name:` ở top-level volume, Docker resource name có thể được dùng nguyên văn **không thêm project prefix**. Hai projects dùng cùng resource có thể vô tình chia sẻ một database data directory, gây rủi ro **hỏng dữ liệu** nếu hai PostgreSQL servers mở cùng một cluster đồng thời.

Nếu volume được provision/quản lý bên ngoài:

```yaml
volumes:
  dbdata:
    external: true
    name: organization-dbdata
```

Compose yêu cầu volume external đã tồn tại trên daemon và **không tự quản lý tạo/xóa** nó theo cách named volume nội bộ. Nhưng `external: true` **không đồng nghĩa encrypted, replicated hoặc backed up**. Operator phải quản lý ownership, driver, lifecycle, IAM và disaster recovery.

**Quy tắc:** Không bao giờ chạy hai PostgreSQL servers độc lập cùng lúc trên cùng một **PostgreSQL data directory** chỉ vì hai containers có thể mount chung volume. Đó không phải phương pháp tạo HA/replication; dùng cơ chế replication/failover do PostgreSQL hoặc database platform hỗ trợ.

## 8. Mã ứng dụng kết nối PostgreSQL và đọc credentials đúng cách

Trong một API thật, database driver nhận các tham số: `host`, `port`, `database`, `user`, `password` và (khi triển khai sản xuất) **TLS settings**, connection pool/timeouts và application-specific retry strategy.

### 8.1. Ví dụ Python với `psycopg` (minh họa driver thực)

Ví dụ sau cho thấy pattern **đọc password file, dùng service DNS và kết nối hữu hạn thời gian**. Đây là mã **minh họa**, cần có dependency `psycopg` cài từ một requirements file được pin/audit, database/schema/CA settings phù hợp và error handling trước khi chạy production.

```python
import os
from pathlib import Path

import psycopg


def read_password(path: str) -> str:
    # File source có thể kết thúc bằng một newline do quy trình provision.
    # Chỉ bỏ đúng newline cuối nếu contract của secret source yêu cầu.
    value = Path(path).read_text(encoding="utf-8")
    return value.removesuffix("\n")


def list_notes():
    db_host = os.environ.get("DB_HOST", "db")
    db_port = int(os.environ.get("DB_PORT", "5432"))
    db_name = os.environ["DB_NAME"]
    db_user = os.environ["DB_USER"]
    db_password = read_password(os.environ["DB_PASSWORD_FILE"])

    # Chọn TLS mode theo chính sách thật của môi trường.
    # verify-full chỉ thành công khi server cert, CA và hostname phù hợp.
    sslmode = os.environ["DB_SSLMODE"]

    with psycopg.connect(
        host=db_host,
        port=db_port,
        dbname=db_name,
        user=db_user,
        password=db_password,
        sslmode=sslmode,
        connect_timeout=3,
    ) as connection:
        with connection.cursor() as cursor:
            cursor.execute("SELECT id, note FROM public.lab_notes ORDER BY id")
            return cursor.fetchall()
```

Một Compose service cho app có thể dùng:

```yaml
services:
  api:
    image: example/notes-api:1.0
    environment:
      DB_HOST: db
      DB_PORT: "5432"
      DB_NAME: labdb
      DB_USER: labuser
      DB_PASSWORD_FILE: /run/secrets/app_db_password
      DB_SSLMODE: verify-full
    secrets:
      - app_db_password
    networks:
      - backend
    depends_on:
      db:
        condition: service_healthy
```

`example/notes-api:1.0` là placeholder; `labuser` là **role ứng dụng ít đặc quyền phải được tạo và cấp quyền riêng**, không tự xuất hiện chỉ vì bạn khai báo environment. `DB_SSLMODE=verify-full` là ví dụ về mục tiêu TLS production: cần **PostgreSQL server bật TLS, certificate có SAN phù hợp với hostname `db` và trust root CA được provision an toàn**. Image PostgreSQL của lab chưa cấu hình TLS như vậy; **không copy đoạn app này vào lab mà kỳ vọng chạy ngay**.

Điểm chính là **chuyển cấu hình qua environment, password qua secret file và dùng hostname service**. App phải chủ động đọc biến/file đó. Với nhiều instance, nên dùng connection pooling, readiness và xử lý reconnect; không tạo một connection mới không giới hạn cho mỗi request.

### 8.2. Vì sao TLS vẫn quan trọng trên Docker bridge?

User-defined bridge làm **phân đoạn network**, không tự mã hóa giao thức PostgreSQL. Nếu workload/host bị chiếm quyền hoặc traffic có thể bị quan sát trong vùng mạng, plaintext DB sessions có nguy cơ lộ. Khi cần bảo mật ở lớp truyền dẫn:

- Cấu hình PostgreSQL SSL/TLS, CA, server certificates.
- Client dùng `sslmode=verify-full` và CA phù hợp để **xác thực server identity**, không chỉ “có TLS”.
- Xem xét mTLS/client certificates hoặc DB proxy/IAM nếu môi trường yêu cầu.
- Không dùng `sslmode=disable` cho production chỉ để làm mất lỗi certificate.
- Xác minh DNS name mà client gọi khớp chứng thư; Docker service alias `db` có thể cần được đưa vào SAN của server certificate.

Bài lab dùng network riêng với dummy password và không triển khai TLS PostgreSQL để **tập trung chứng minh DNS, TCP, authentication và volume persistence**. Không mô tả lab như cấu hình production secure-by-default.

### 8.3. Connection pooling và giới hạn tài nguyên

Một API chạy 10 replicas, mỗi replica có 50 connections tối đa, có thể mở tới **500 PostgreSQL connections** nếu không giới hạn/điều phối. PostgreSQL tốn RAM và backend processes cho connections; số lượng lớn có thể khiến startup query hoặc requests thất bại.

Thiết kế pool cần cân nhắc:

- `max_connections`, pool min/max, acquisition timeout và statement timeout.
- Retry có backoff, tránh reconnect storm khi DB restart.
- Giới hạn queries lâu, transactions không commit và row locks.
- Phân biệt probe readiness với truy vấn nghiệp vụ nặng; không để probe mở hàng chục connections.
- Khi nhiều replicas, cân nhắc pooler chuyên dụng như PgBouncer nếu cần và hiểu transaction/session pooling trade-offs.

Đây là lý do một DB `healthy` không đảm bảo nó có thể chịu vô hạn clients vừa được Compose start.

### 8.4. Địa chỉ kết nối theo môi trường

| Môi trường | Host được sử dụng | Điều cần tránh |
| --- | --- | --- |
| API và DB cùng Compose network | `db` | `localhost` hoặc host mapped port |
| Local developer tool trên Docker host | `127.0.0.1:15432` **nếu** đã có loopback port mapping | Cho rằng `5432` tự publish |
| API ở project Compose khác | Cần shared network/hostname hoặc endpoint có ingress được phép | Giả định DNS `db` global trên toàn daemon |
| Application ở host/VM khác | Địa chỉ DB được định tuyến và bảo vệ theo môi trường | Cố dùng IP container bridge private từ host khác |
| Production managed database | Endpoint FQDN của nhà cung cấp + TLS/IAM | Tự dùng tên `db` khi không cùng Compose network |

Trong mô hình nhiều host hoặc cloud managed DB, Docker Compose **không tự tạo** multi-host service discovery hay secure tunnel. DNS, firewall, route, load balancer/proxy, mTLS/IAM và storage lifecycle cần được thiết kế ngoài phạm vi một bridge local.

## 9. Named volume không thay thế backup, restore hay replication

Một volume giúp giữ dữ liệu qua lifecycle container, nhưng không chống được nhiều sự cố: xóa nhầm volume, lỗi SQL `DELETE`, disk failure, ransomware, lỗi filesystem, nâng cấp phiên bản sai hoặc mất nguyên Docker host. Vì thế cần phân biệt:

| Khái niệm | Mục tiêu | Giới hạn |
| --- | --- | --- |
| **Persistent volume** | Giữ dữ liệu ngoài writable layer của container | Không chống host/disk failure, xóa nhầm, corrupted data |
| **Backup** | Có điểm dữ liệu để **phục hồi** khi xảy ra sự cố | Chỉ có ý nghĩa khi restore được và backup có tính nhất quán |
| **Snapshot** | Ghi nhận trạng thái storage tại một thời điểm | Không mặc nhiên transaction-consistent nếu DB còn ghi |
| **Replication** | Tạo một hoặc nhiều bản sao phục vụ HA/read scaling | Có thể nhân bản cả lỗi logic/xóa dữ liệu; không thay backup |
| **WAL archiving / PITR** | Khôi phục PostgreSQL tới mốc thời gian/tình trạng phù hợp | Cần base backup, WAL continuity, retention và tập dượt |
| **Migration** | Thay đổi schema/data có versioning | Không tự backup hoặc bảo đảm rollback |

### 9.1. Bài thực hành: backup logic bằng `pg_dump`

**Chỉ chạy với database dummy `labdb` trong bài lab**; giữ Compose project đang chạy. Trên host Bash:

```bash
# Chạy trong app05-lab/; stdout từ pg_dump -Fc là DỮ LIỆU NHỊ PHÂN.
# Bắt buộc dùng exec -T để không có pseudo-TTY làm biến đổi bytes.
docker compose -p app05_lab -f compose.yaml \
  exec -T db pg_dump -U labowner -d labdb --format=custom \
  > ./labdb-backup.dump

test -s ./labdb-backup.dump
ls -lh ./labdb-backup.dump
```

`pg_dump --format=custom` tạo logical backup phù hợp với `pg_restore`; dùng stdout redirect **trên host** để tạo file backup ở thư mục hiện tại. Với lệnh `docker compose exec -T`, output nhị phân không bị PTY biến đổi. Trên Windows PowerShell 5.1, **binary redirection có thể xử lý bytes khác mong muốn**; hãy dùng shell/tooling hỗ trợ binary streaming đúng hoặc dùng file backup tạo/di chuyển qua quy trình riêng.

PostgreSQL image trong lab có client tools khớp major server và default local authentication cho socket. Trên production, quyền của backup role, TLS/password và nơi thực thi `pg_dump` phải được cấp phát an toàn. `pg_dump` hỗ trợ ảnh chụp logic nhất quán của database theo cơ chế snapshot PostgreSQL, nhưng **không** bao gồm mọi cluster-level roles/tablespaces hoặc PITR/WAL history.

**File backup có thể chứa dữ liệu nhạy cảm!** Bài chỉ có dòng demo, nhưng trong production cần mã hóa file backup, bảo vệ quyền truy cập, đưa bản sao ra storage khác host, định nghĩa retention và kiểm thử restore. Không commit `.dump` thật lên Git.

### 9.2. Thử khôi phục vào database tách biệt, không overwrite nguồn

Ví dụ sau **chỉ trên môi trường test** đang chạy bài lab và chỉ dùng backup do bạn tạo:

```bash
# Tạo database đích mới để kiểm tra restore.
docker compose -p app05_lab -f compose.yaml \
  exec -T db createdb -U labowner restored_labdb

# Đọc binary backup từ host, chuyển tới pg_restore trong container.
docker compose -p app05_lab -f compose.yaml \
  exec -T db pg_restore -U labowner -d restored_labdb \
  --no-owner --no-acl < ./labdb-backup.dump

# Kiểm tra dữ liệu đã restore.
docker compose -p app05_lab -f compose.yaml \
  exec -T db psql -U labowner -d restored_labdb \
  -tAc "SELECT id, note FROM public.lab_notes ORDER BY id;"
```

`createdb` sẽ báo lỗi nếu `restored_labdb` đã tồn tại; không tự `dropdb` hoặc xóa dữ liệu để chạy lại. Với production, luôn restore vào **môi trường/instance độc lập được cô lập** để kiểm tra RTO, integrity và quyền truy cập trước khi công nhận backup hợp lệ.

Đây là phương án **logical backup/restore** của một database, không phải runbook disaster recovery đầy đủ. Các extension, roles/privileges, large objects, encoding, database version và toàn bộ cluster/global objects cần được đưa vào kế hoạch backup theo yêu cầu ứng dụng.

### 9.3. Vì sao không sao chép raw data directory khi DB đang ghi?

PostgreSQL đang hoạt động có thể cập nhật nhiều file theo thứ tự giao dịch khác nhau. Sao chép `docker volume` bằng `tar` hoặc `cp -a` **trực tiếp từ một data directory đang được ghi** mà không dùng cơ chế backup nhất quán có thể tạo bản copy không khôi phục được.

Nếu cần physical backup, dùng PostgreSQL-aware tools/procedures như `pg_basebackup`, WAL archiving, backup software/volume snapshots được phối hợp với DB và quy trình recovery phù hợp. Đừng suy diễn “storage snapshot thành công” nghĩa là **transaction-consistent database backup**.

### 9.4. RPO và RTO phải được đo, không chỉ viết trong SLA

- **RPO (Recovery Point Objective):** có thể chấp nhận mất tối đa bao nhiêu dữ liệu theo thời gian khi cần phục hồi?
- **RTO (Recovery Time Objective):** cần đưa dịch vụ trở lại trong bao lâu?

Một job `pg_dump` mỗi 24 giờ có thể không đáp ứng RPO vài phút; cần WAL/PITR hoặc chiến lược khác. Một backup có dung lượng vài trăm GB có thể mất nhiều giờ để khôi phục, ảnh hưởng RTO. Chỉ khi thực hiện **restore rehearsal** mới đo được khả năng đạt mục tiêu.

### 9.5. Volume local và bài toán HA

Một Docker Compose project trên một host có thể đủ cho dev/POC hoặc một số hệ thống nhỏ với yêu cầu availability đã chấp nhận, nhưng **không tự tạo HA** cho database. Nếu host chết, local volume có thể không truy cập được trên host khác. Production nhiều host cần một trong các chiến lược có hỗ trợ thực:

- Managed database có backup, replication/failover và SLA rõ ràng.
- PostgreSQL replication/failover topology với tool chuyên dụng và fencing/split-brain controls.
- Storage backend có durability/replication semantics phù hợp, phối hợp với DB consistency.
- Recovery plan từ backup/WAL với RPO/RTO đáp ứng yêu cầu.

**Không chạy nhiều PostgreSQL masters trên cùng một volume** và xem đó là HA. Chia sẻ cùng data directory cho nhiều process database độc lập có thể hỏng dữ liệu.

## 10. Upgrade, migration và quy trình phát hành ứng dụng

### 10.1. Nâng version ứng dụng không đồng nghĩa nâng version database

API có thể được recreate từ image mới khi data nằm ở DB. Nhưng khi thay PostgreSQL **major version**, định dạng data directory và các yêu cầu migration có thể không tương thích:

```text
Ứng dụng v1 -> v2: build image mới, chạy migrations phù hợp
Postgres 17 -> 18: cần kế hoạch database upgrade riêng
```

Đừng tự đổi `image: postgres:17-alpine` thành `postgres:18-alpine` hoặc `latest` với cùng volume rồi hy vọng PostgreSQL tự nâng cấp dữ liệu. Tài liệu Docker Official Image và PostgreSQL major upgrade cần được áp dụng cho **đường dẫn PGDATA, data format, extensions, backup và rollback**.

### 10.2. Dùng database migrations có versioning

Một dự án thực thường có migration files kiểu:

```text
V001__create_notes_table.sql
V002__add_status_column.sql
V003__create_index.sql
```

Migration tool (Flyway, Liquibase, Alembic, Rails migrations hoặc công cụ tương đương) theo dõi trạng thái schema đã áp dụng. Nó khác `/docker-entrypoint-initdb.d`, vì migration cần chạy **sau các lần triển khai mới**, không chỉ lần database volume trống.

Quy trình thường:

1. Chụp backup/đánh giá rollback của database.
2. Kiểm tra compatibility giữa app version cũ/mới và schema mục tiêu.
3. Chạy migration bằng một **job/role có quyền phù hợp**, không phải mọi API replica tự chạy cùng lúc.
4. Chỉ đưa API nhận traffic khi migration/ready conditions đáp ứng.
5. Theo dõi lỗi, locks, replication lag, latency sau deploy.
6. Với lỗi nghiêm trọng, thực hiện rollback ứng dụng hoặc kế hoạch rollback schema/data đã chuẩn bị.

Với schema có dữ liệu lớn, cần cân nhắc **expand–migrate–contract** và tránh migration giữ lock gây outage. Thay image API là thao tác dễ hơn việc rollback thay đổi dữ liệu đã xảy ra.

### 10.3. `depends_on` không quản lý một lần migration

Compose có điều kiện `service_completed_successfully` cho dependency kiểu one-shot job khi phiên bản hỗ trợ; ứng dụng có thể chờ migration kết thúc thành công trước khi được start. Nhưng còn cần xử lý chạy đồng thời nhiều deployments, database schema locks, idempotency và retry. `depends_on: service_healthy` của DB **không** thay thế job migration.

### 10.4. Tách runtime role và migration role

Runtime API có thể chỉ cần đọc/ghi bảng trong một schema. Migration job có thể cần `ALTER TABLE`, `CREATE INDEX` hoặc quyền owner. Nếu cấp runtime API user quyền DDL/admin chỉ để thuận tiện, khi API bị chiếm quyền phạm vi phá hoại database sẽ lớn hơn.

Chọn:

- Role bootstrap/admin để quản lý database ở phạm vi rất hẹp.
- Role migration chuyên trách được cấp trong thời gian phát hành.
- Role runtime API có permissions tối thiểu.
- Role backup/read-only/monitoring theo nhiệm vụ.

Mỗi role/token có secret lifecycle và audit riêng; không đặt tất cả password vào một Compose env file.

## 11. Chẩn đoán kết nối: xác định lỗi thuộc DNS, TCP, auth hay database

Một container có thể `Up` nhưng database không reachable. Đường đi thực tế:

```mermaid
flowchart TD
    A["Application không truy vấn DB được"] --> B{"DB_HOST có trỏ tới<br/>đúng service/endpoint?"}
    B -- "Không" --> C["Sửa localhost, tên service,<br/>Docker context/network"]
    B -- "Có" --> D{"DNS phân giải<br/>db được?"}
    D -- "Không" --> E["Kiểm tra Compose networks,<br/>aliases và membership"]
    D -- "Có" --> F{"TCP tới db:5432<br/>kết nối được?"}
    F -- "Không" --> G["PostgreSQL listener, readiness,<br/>route/firewall/port"]
    F -- "Có" --> H{"Authentication<br/>và pg_hba/TLS đúng?"}
    H -- "Không" --> I["Role/password/secret file,<br/>TLS/certificate/pg_hba"]
    H -- "Có" --> J{"SQL/schema/privileges<br/>đúng và dữ liệu tồn tại?"}
    J -- "Không" --> K["Migration, database name,<br/>volume/cluster, grants"]
    J -- "Có" --> L["Connection pool, timeouts,<br/>locks, load và ứng dụng"]
    C --> R["Kiểm chứng lại từ<br/>đúng container client"]
    E --> R
    G --> R
    I --> R
    K --> R
    L --> R
```

Đừng sửa database volume khi evidence đang chỉ ra lỗi DNS. Đừng công bố cổng DB ra Internet để “sửa” kết nối giữa hai containers cùng network.

### 11.1. Bảng triệu chứng và cách kiểm tra

| Hiện tượng | Nguyên nhân thường gặp | Kiểm chứng phù hợp |
| --- | --- | --- |
| API dùng `localhost:5432` và bị `Connection refused` | Loopback trỏ về API container | Dùng `db:5432` trong shared network |
| `could not translate host name "db"` | Không cùng network, service name sai, DNS lỗi | `docker compose config`, `network inspect`, client DNS |
| `pg_isready -h db` báo no response | DB chưa ready, sai network, listener/route/firewall | `docker compose ps/logs`, health, `.NetworkSettings.Networks` |
| DNS `db` resolve nhưng TCP timeout | Network filtering, host path, service chưa nghe, network policy | Kiểm tra listener và route từ đúng client namespace |
| `connection refused` | PostgreSQL chưa nghe trên endpoint/port hoặc reject | DB logs, healthcheck, `pg_isready` với đúng host |
| `password authentication failed` | Sai password/version hoặc role credential không khớp backend | Kiểm tra secret version, role, app config; không in password |
| `no pg_hba.conf entry` | Source address/role/database/TLS mode không khớp policy | PostgreSQL logs/pg_hba và phương thức TLS |
| TLS certificate mismatch | Hostname client không khớp SAN, CA trust sai | Xác minh CA/server cert, DNS và `sslmode` |
| `database "labdb" does not exist` | Sai `POSTGRES_DB`, cluster cũ, chưa bootstrap/migrate | Liệt kê DB trên đúng cluster, volume mounts |
| `relation "lab_notes" does not exist` | Chưa migration, kết nối nhầm database/schema | `SELECT current_database(), current_schema()`, migration history |
| `permission denied for table ...` | Runtime role thiếu grants | Role permissions và migration/schema ownership |
| `remaining connection slots are reserved` | Quá nhiều connections/pool sizing | `pg_stat_activity`, connection limits, pool metrics |
| `could not open file ... Permission denied` | Volume owner/UID, SELinux, rootless, source mount mode | DB logs, `.Mounts`, host filesystem metadata |
| `No space left on device` | Host volume filesystem/quota đầy | Host disk usage, Docker volume mount path, PG logs |
| Postgres từ chối chạy với data dir không hợp lệ | Sai PGDATA/mount path hoặc permissions | Image major/version, mount destination, init logs |
| Data trông trống sau `up` | Project name khác, volume mới, DB name khác | `compose ls`, `volume ls/inspect`, `.Mounts` |
| `down` xong volume vẫn còn | Named volume có lifecycle riêng | `docker volume ls`, hiểu `down` vs `down -v` |
| Dữ liệu biến mất sau `down -v` | Named volume bị xóa theo yêu cầu | Kiểm tra backup và kế hoạch restore; không prune tiếp |
| Data dir có dữ liệu 17 nhưng chạy image 18 | Major version/path/format mismatch | PostgreSQL upgrade docs, image layout, backups |
| DB healthy nhưng API vẫn lỗi | Probe chỉ kiểm tra accepting connections, app/migration/auth sai | SQL test từ application network và role thật |
| PostgreSQL chậm sau load lớn | I/O, checkpoints, locks, WAL, RAM, connection pool | Metrics DB/storage/host và query plans |
| `docker compose exec client` không chạy | Client `sleep` đã hết, container đã stop | `compose ps`, start/recreate client đúng project |
| Host không truy cập `localhost:5432` | DB không publish host port (có chủ đích) | `docker compose exec`/client container; chỉ publish khi cần |

### 11.2. Quy trình quan sát ít rủi ro

```bash
# Bắt đầu bằng context và đúng project.
docker context show
docker compose version
docker compose -p app05_lab -f compose.yaml config
docker compose -p app05_lab -f compose.yaml ps -a

# Phân tích DB logs và health, không in credential.
docker compose -p app05_lab -f compose.yaml logs --tail 100 db
db_id="$(docker compose -p app05_lab -f compose.yaml ps -q db)"
if [ -n "$db_id" ]; then
  docker inspect "$db_id" \
    --format '{{json .State.Health}}'
  docker inspect "$db_id" \
    --format '{{json .Mounts}}'
fi

# Quan sát network và named volumes của project.
docker network ls --filter label=com.docker.compose.project=app05_lab
docker volume ls --filter label=com.docker.compose.project=app05_lab
```

`docker inspect` và logs có thể chứa IP/path/metadata hoặc nội dung nhạy cảm. Không paste nguyên output vào public ticket. Các lệnh này **chủ yếu chỉ đọc**, có thể chạy để điều tra mà không thay đổi dữ liệu DB.

### 11.3. Tách DNS/TCP khỏi quyền database

Theo thứ tự:

```bash
# 1. DB container đang sống và có health status?
docker compose -p app05_lab -f compose.yaml ps

# 2. Từ client container, có thể tới network listener?
docker compose -p app05_lab -f compose.yaml \
  exec -T client pg_isready -h db -p 5432 -U labowner -d labdb

# 3. Qua cùng network, chạy SQL thật với dummy credential trong lab:
docker compose -p app05_lab -f compose.yaml \
  exec -T client sh -c \
  'PGPASSWORD="$(cat /run/secrets/db_password)" exec psql -h db -p 5432 -U labowner -d labdb -v ON_ERROR_STOP=1 -tAc "SELECT 1;"'
```

`pg_isready` chỉ cho biết server đang chấp nhận kết nối theo phép thử, không chứng minh user đã authenticate hoặc schema đúng. Phép thử `psql SELECT 1` kiểm chứng thêm **đăng nhập + thực thi SQL**. Một query nghiệp vụ thật còn có thể phụ thuộc schema/permissions nhiều hơn.

Nếu bước (2) lỗi, tập trung network/listener trước. Nếu bước (2) đúng nhưng (3) lỗi, tập trung credential, role/pg_hba/TLS hoặc database. Nếu (3) đúng nhưng API thật lỗi, tập trung config, schema, query, timeouts, pool và application code.

### 11.4. Phân biệt logs của Docker, PostgreSQL và ứng dụng

| Nguồn | Trả lời câu hỏi gì? |
| --- | --- |
| `docker compose ps` | Containers đã chạy/healthy/exit? |
| `docker compose logs db` | PostgreSQL init/startup, auth errors, checkpoint/logging (theo cấu hình) |
| `docker inspect .State.Health` | Healthcheck chạy và thất bại ở đâu? |
| `docker inspect .Mounts` | DB data dir có gắn đúng source/volume không? |
| `docker volume inspect` | Docker quản lý volume với tên/driver/mountpoint nào? |
| Logs ứng dụng API | Connection URL (đã redacted), timeout, DB driver errors, migration state |
| PostgreSQL views/metrics | Connections, locks, query latency, replication/WAL/storage |

Một dòng log kiểu `database system is ready to accept connections` **không đồng nghĩa** schema của API đã migrate. Tương tự, `docker compose ps` báo DB healthy **không** chứng minh dữ liệu app đã được phục hồi sau đổi project name.

## 12. Bảo mật và vận hành database container

### 12.1. Tách quyền và giảm bề mặt tấn công

- Đặt DB trên **backend network** chỉ có các services thực sự cần kết nối.
- Không publish PostgreSQL port trừ khi có nhu cầu vận hành được phê duyệt; nếu cần, giới hạn địa chỉ host/ACL/TLS.
- Runtime application role phải có quyền tối thiểu; không dùng bootstrap superuser trong production.
- Dùng secrets manager hoặc file secret có bảo vệ, không bake password vào image/Compose YAML/Git.
- Giới hạn quyền Docker API/socket: ai điều khiển rootful Docker daemon thường có quyền rất cao trên host.
- Pin image versions/digests theo release process; kiểm tra nguồn image và lỗ hổng, không dùng `latest` cho database major upgrade mù quáng.
- Chạy process với quyền phù hợp (PostgreSQL image tự tổ chức user startup theo entrypoint); không cấp `--privileged` để vượt lỗi mount.

### 12.2. Giữ tính toàn vẹn dữ liệu

- Không cho **hai DB processes độc lập** ghi cùng một data directory.
- Không đặt `PGDATA` trên `tmpfs` hoặc mount không bền vững.
- Không thay ownership permissions của volume khi chưa hiểu UID/GID, SELinux và quy tắc của image.
- Không tắt `fsync`/synchronous safety settings tùy tiện chỉ để tăng tốc benchmark.
- Backup đúng cơ chế PostgreSQL, restore định kỳ và test recovery với RPO/RTO.
- Giám sát free disk, I/O latency, WAL growth, checkpoints, replication lag và locks.
- Dùng migration có versioning và kiểm soát rollback; không xóa volume để reset schema trên production.

### 12.3. Theo dõi tài nguyên database

```bash
# Docker CPU/memory/net I/O của containers:
docker compose -p app05_lab -f compose.yaml ps
docker stats --no-stream

# Metadata volume; KHÔNG tự cho biết backup hay usable disk quota.
docker volume inspect app05_lab_dbdata
```

`docker stats` cung cấp thông số runtime của container nhưng **không thay thế** việc giám sát disk capacity/latency của volume và PostgreSQL metrics. Với dữ liệu production, cần quan sát filesystem chứa volume từ phía host/VM/storage driver phù hợp.

Trong PostgreSQL, các views như `pg_stat_activity`, `pg_stat_database`, `pg_stat_bgwriter` và hệ thống metrics chuyên biệt có thể hỗ trợ điều tra. Khi dùng một version PostgreSQL cụ thể, kiểm tra các views/fields theo reference của version đó; không copy một query monitoring từ version cũ nếu schema đã thay.

### 12.4. Compose project không phải ranh giới an ninh hoàn chỉnh

Tên project riêng thường giúp tách containers/networks/volumes mặc định, nhưng **host, Docker daemon, cổng publish, bind mounts và external volumes có thể vẫn được chia sẻ**. Một attacker có quyền Docker socket hoặc root trên host có thể vượt nhiều ranh giới Compose service. Môi trường dev/staging/prod nhạy cảm nên có cách ly host/daemon, IAM, secrets và storage ở tầng thích hợp.

### 12.5. Database là stateful component, đừng scale như một web service

`docker compose up --scale db=3` **không tự tạo PostgreSQL replication** hoặc sharding. Nếu các instances dùng cùng volume, có nguy cơ corruption; nếu volumes khác nhau, mỗi instance có **cluster dữ liệu độc lập** trừ khi cấu hình replication đúng. HA Postgres cần primary/replica, leader election, WAL streaming, failover and fencing được thiết kế riêng hoặc dùng managed database.

Ngược lại, API stateless có thể scale nhiều replicas, nhưng khi đó cần quản lý **connection pool**, session state, migrations và load balancing. “Scale container” không đồng nghĩa “scale data consistency”.

## 13. Bài thực hành B — Phân biệt writable layer với named volume

Bài này sử dụng **một container BusyBox không có database thật**, tránh cố ý làm hỏng PostgreSQL. Mục đích là chứng minh file chỉ nằm ở writable layer gắn với **container cụ thể**, còn dữ liệu trong named volume có lifecycle độc lập.

### 13.1. Phép thử file chỉ ở writable layer

Trên daemon lab, kiểm tra tên `app05-layer-demo` chưa tồn tại:

```bash
docker ps -a --filter name=app05-layer-demo
```

Sau đó:

```bash
docker run -d --name app05-layer-demo \
  busybox:1.36 sh -c \
  'printf "only-in-container-layer\n" > /tmp/layer-marker; sleep 3600'

docker exec app05-layer-demo cat /tmp/layer-marker

# Chỉ dừng/start CÙNG container, file ở layer có thể vẫn còn.
docker stop app05-layer-demo
docker start app05-layer-demo
docker exec app05-layer-demo cat /tmp/layer-marker
```

Điều kỳ vọng: `/tmp/layer-marker` vẫn còn khi bạn **stop/start cùng container**. Nếu `/tmp` của môi trường được cấu hình tmpfs mount đặc biệt thì kết quả thay đổi; bài giả định BusyBox container mặc định **không gắn tmpfs** vào `/tmp`.

Xóa container demo (chỉ sau khi xác nhận owner):

```bash
docker rm -f app05-layer-demo
```

Khi tạo một container **mới** từ image `busybox:1.36`, file `layer-marker` trước đây không nằm trong image, nên **không có**:

```bash
docker run --rm busybox:1.36 sh -c \
  'if test -e /tmp/layer-marker; then echo "UNEXPECTED"; else echo "EXPECTED: no old writable layer file"; fi'
```

Điều vừa quan sát không có nghĩa `docker restart` xóa data; chính việc **xóa container và tạo container mới** mới làm layer ghi cũ không còn trong container mới.

### 13.2. Đối chiếu với data volume trong bài PostgreSQL

Trong bài A, `dbdata` có thể còn ngay cả khi containers `db`/`client` bị xóa bởi `docker compose down`. Khi `up` lại với đúng project name và volume key, Postgres dùng **cùng data volume**, nên row SQL vẫn hiện. Đây là khác biệt cốt lõi với file nằm trên writable layer.

Nhưng nếu user xóa named volume bằng `down -v`, `volume rm` hoặc một công cụ prune có phạm vi phù hợp, named volume cũng có thể mất. **Persistent không đồng nghĩa không thể xóa**.

## 14. Checklist khi chuyển một ứng dụng sang Docker Compose

Mỗi hàng cần có **bằng chứng kiểm chứng**, không chỉ đánh dấu có YAML:

| Nhóm | Câu hỏi kiểm tra | Bằng chứng |
| --- | --- | --- |
| Docker daemon | CLI đang trỏ tới đúng host/environment? | `docker context show`, `docker version` |
| Compose project | Effective `-p`/`name:` có đúng với storage đang dùng? | `docker compose config`, `ls`, resource labels |
| Image | Đúng image tag/digest, major DB version đã được phê duyệt? | `docker image inspect`, release metadata |
| Network | API và DB cùng network cần thiết, service DNS đúng? | Compose `networks`, `network inspect`, client DNS |
| Port | API dùng **container port** `5432`, không nhầm host port? | `DB_HOST`, `DB_PORT`, `pg_isready` từ client |
| Ingress | Database có vô tình publish `5432` ra host/Internet không? | Compose `ports`, `docker port`, firewall |
| Credential | Password/API secret không ở image, Git hay logs? | Secret scanning, Compose secrets, runtime inspection có kiểm soát |
| DB roles | App dùng role ít đặc quyền, admin/migration được tách? | Grants/role audit |
| Start readiness | DB healthcheck và app startup wait có phù hợp? | `.State.Health`, `depends_on`, SQL test |
| Runtime resilience | App có reconnect, backoff và bounded timeouts? | Test failover/restart có kiểm soát |
| Data directory | Đúng `PGDATA` và path của database image version? | Image docs + `.Mounts` |
| Persistent storage | DB data directory nằm trên named volume/bind có durability phù hợp? | `docker volume inspect`, container mounts |
| Volume ownership | UID/GID/SELinux/quota/host path hợp lệ? | Logs, filesystem metadata, storage checks |
| Isolation | Project riêng có thật sự dùng volume riêng, không shared path sai? | Labels, `external`/`name:` review |
| Migrations | Schema upgrade có versioning, idempotency và quyền phù hợp? | Migration history, CI verification |
| Backup | Có logical/physical backup nhất quán, off-host và được mã hóa? | Backup inventory & restore report |
| Restore | Đã restore thử vào DB cô lập trong RTO mục tiêu? | Restore rehearsal và SQL verification |
| Capacity | Có cảnh báo disk, WAL growth, DB connections/latency? | Metrics, alert policies |
| Upgrade | Có kế hoạch major version upgrade và rollback riêng? | Change plan, backups, compatibility tests |
| Cleanup | Không dùng `down -v`/prune trên DB có dữ liệu cần giữ? | Dry review project/volume ownership |

### 14.1. Một quy trình deploy có thể kiểm tra lặp lại

```text
1. Xác nhận Docker daemon + project name + Compose file set.
2. Kiểm tra image versions, credentials, network, volume mounts.
3. Sao lưu DB / kiểm tra recovery point phù hợp trước migration.
4. Validate Compose model và ownership của network/volume hiện có.
5. Áp dụng schema migration có kiểm soát (nếu cần).
6. docker compose up theo release plan, chờ DB/app ready.
7. Chạy SQL từ chính application network bằng role phù hợp.
8. Chạy end-to-end request trên API qua đường ingress thật.
9. Theo dõi connection failures, 5xx, locks, disk/WAL, pool saturation.
10. Nếu rollback, giữ nguyên data volume và dùng kế hoạch data compatibility.
```

Trong production, không coi `docker compose up -d` báo exit code 0 là bằng chứng mọi request đã thành công. Cần kiểm chứng **app→DB→query→response** từ đúng nơi phát sinh request, đồng thời thu thập bằng chứng data durability và khả năng recovery.

### 14.2. Khi nào không nên tự vận hành database trong Compose?

Compose là công cụ phù hợp để mô tả một ứng dụng đa container trên Docker Engine, rất hữu ích trong local/dev/integration tests và một số deployment single-host có yêu cầu/kiểm soát phù hợp. Nhưng nếu cần **multi-zone HA, automatic failover, point-in-time recovery, managed patching, encryption key governance, strict RPO/RTO**, một managed database hoặc một nền tảng DB đã được vận hành chuyên nghiệp có thể phù hợp hơn.

Trong mô hình đó, API vẫn có thể chạy bằng Docker/Compose, nhưng `DB_HOST` trỏ tới **endpoint database bên ngoài**, có DNS/TLS/IAM/ACL và retry đúng thiết kế. Nguyên tắc “dữ liệu nằm ngoài container writable layer” vẫn giữ nguyên; chỉ có **data plane** được quản lý bởi một hệ thống khác.

## 15. Bài tập vận dụng và câu hỏi tự kiểm tra

### Bài tập A — Lỗi `localhost` giữa hai containers

Một API và PostgreSQL đều ở Compose network `backend`. API có:

```yaml
environment:
  DB_HOST: localhost
  DB_PORT: "5432"
```

Hãy giải thích vì sao client ở API không thể kết nối database chỉ bằng thông tin trên. Đổi host thành gì? Cần dùng `ports: ["5432:5432"]` để API tới database không? Nêu **hai phép thử** phân biệt lỗi DNS và lỗi authentication.

**Gợi ý:** `localhost` trỏ về chính API container; dùng service name `db` và **container port 5432** trên network chung. `pg_isready -h db` cho biết mức accepting connections, `psql SELECT 1` bổ sung kiểm tra authentication/SQL.

### Bài tập B — Container còn sống nhưng database chưa sẵn sàng

Database cần 35 giây để restore WAL sau restart; API được khởi động sau 2 giây với short-form `depends_on`.

1. Short `depends_on` đảm bảo điều gì và không đảm bảo điều gì?
2. Healthcheck `pg_isready` + `condition: service_healthy` giúp gì?
3. Vì sao API vẫn phải có retry/backoff nếu DB mất kết nối sau 10 phút?
4. Khi nào liveness của API nên khác readiness?
5. `restart: unless-stopped` có giải quyết sai DB password không?

### Bài tập C — Chọn persistent storage

Cho bốn phương án để chứa PostgreSQL data directory:

1. Không khai báo volume, toàn bộ file nằm trong writable layer (nếu image không tạo volume riêng).
2. Named volume `dbdata`.
3. Bind mount `/srv/postgres/data` được cấp filesystem đủ chuẩn và quyền phù hợp.
4. `tmpfs` mount tại data directory.

Hãy so sánh tác động của `docker rm`, rủi ro host failure, permission, backup và performance. Phương án nào **không phù hợp** để giữ dữ liệu bền vững? Vì sao việc chọn named volume **không tự đảm bảo** dữ liệu sống sót nếu host disk bị hỏng?

### Bài tập D — Tại sao `down` và `down -v` khác nhau?

Ứng dụng dùng:

```yaml
services:
  db:
    image: postgres:17-alpine
    volumes:
      - dbdata:/var/lib/postgresql/data
volumes:
  dbdata: {}
```

Trả lời:

- Nếu chạy `docker compose down` rồi `up` với **cùng project name**, named volume thường thế nào?
- Điều gì xảy ra khi dùng `down -v`?
- Nếu đổi từ `-p shop_dev` thành `-p shop_test`, dữ liệu có tự di chuyển không?
- Dùng những lệnh **chỉ đọc** nào để xác định database đang gắn volume nào?
- Vì sao không nên chạy `docker volume prune` khi điều tra dữ liệu “biến mất”?

### Bài tập E — Biến khởi tạo không chạy lại

Database được khởi tạo lần đầu với `POSTGRES_USER=labowner`, `POSTGRES_DB=labdb`; sau đó operator đổi thành `POSTGRES_USER=appuser`, `POSTGRES_DB=appdb` trong Compose rồi recreate container, nhưng PostgreSQL không tạo các object mới như mong muốn.

Giải thích cơ chế entrypoint khi volume đã initialized. Làm thế nào để tạo role/schema/database mới bằng migrations/DB administration an toàn? Vì sao xóa volume để “reset” không phải giải pháp production?

### Bài tập F — Phân quyền DB thật sự

Trong lab, `POSTGRES_USER=labowner` tạo role bootstrap đặc quyền. Một team định dùng chính role đó trong API production vì “đã chạy được”.

Hãy đề xuất mô hình tách bootstrap/admin, migration owner, runtime app role và backup role; chỉ ra hậu quả khi API bị compromise với DB superuser credential. Secret có được cấp qua Compose file mount có thay đổi quyền superuser hay không?

### Bài tập G — Kiểm tra backup có thể khôi phục

Đội vận hành nói: “Data nằm trong Docker volume, vậy đã có backup.” Hãy phản biện:

- Volume khác backup như thế nào?
- `pg_dump -Fc` phù hợp mục tiêu gì, thiếu gì so với physical backup + WAL/PITR?
- Vì sao `tar` một live data directory có thể sai?
- RPO và RTO có nghĩa gì?
- Một restore rehearsal cần thử những bước nào để chứng minh recovery?

### Bài tập H — Đổi image major version

Compose đang dùng `postgres:17-alpine` và volume mount `/var/lib/postgresql/data`. Có đề nghị chuyển thành `postgres:18` mà không đổi gì khác.

Hãy lập kế hoạch preflight: xem release notes/mount/PGDATA path mới, tương thích data format, backup/restore và upgrade procedure, phiên bản driver/extensions, rollback và test staging. Vì sao không được coi một database container như stateless API khi nâng cấp major version?

### Bài tập I — Connection storm và tài nguyên

Một API có 12 replicas; mỗi replica cấu hình connection pool tối đa 40 connections. Hãy tính **giới hạn lý thuyết** tổng connections và mô tả rủi ro với PostgreSQL khi nhiều replicas restart đồng thời. Nêu chiến lược giảm tải: giới hạn pool, timeout, exponential backoff + jitter, PgBouncer, monitoring và failover handling. Vì sao `pg_isready` trả healthy không chứng minh DB còn đủ slot cho mọi replica?

### Bài tập J — Multi-host deployment

Một nhóm chạy Compose project `shop_prod` ở hai Docker hosts và dùng cùng volume key `dbdata`. Họ tin dữ liệu sẽ được chia sẻ giữa hai host chỉ vì tên project và volume trùng.

Giải thích vì sao `local` volume có **phạm vi Docker daemon/host** và không tự replication. Đề xuất những lựa chọn thực tế: managed DB, PostgreSQL replication, storage driver có tính năng phù hợp với consistency, backup/restore. Vì sao không nên đồng thời gắn cùng PostgreSQL data directory cho hai primary servers?

### Bài tập K — Điều tra “mất dữ liệu” sau deploy

Sau một lần deploy, API không thấy row cũ. Dữ kiện:

```text
Trước:
  docker compose -p shop_prod up -d
  volume: shop_prod_dbdata

Sau:
  docker compose -p shop-production up -d
  volume: shop-production_dbdata
```

Đưa ra kế hoạch **không phá hủy** để tìm lại volume cũ: kiểm tra context, project names, resource labels, mount destinations và database identity. Tại sao không nên khôi phục đè vào volume mới, xóa volume cũ hoặc thay secrets trước khi xác định đang kết nối đúng cluster?

### Bài tập L — Thiết kế ứng dụng production có trách nhiệm

Hãy phác thảo một ứng dụng API + PostgreSQL có:

- API trên frontend/backend networks, DB chỉ ở backend.
- Không publish DB host port nếu không có nhu cầu thật.
- DB data trên volume/storage được sao lưu và restore kiểm thử.
- Secrets cấp theo workload role; TLS/certificate validation đúng đường kết nối.
- DB runtime role ít đặc quyền và migration job riêng.
- Health/readiness, retry/backoff, connection pool giới hạn.
- Cơ chế upgrade database và schema có versioning, RPO/RTO và monitoring.

Hãy chỉ ra những khía cạnh **Compose tự giải quyết** và những khía cạnh **cần quy trình/dịch vụ bổ sung** như KMS, DB backup, replication, firewall, cloud IAM hay load balancer.

### Bảng tự đánh giá

| Năng lực | Bằng chứng đạt |
| --- | --- |
| Networking | Từ client trên Compose network, gọi `db:5432` và thực thi `SELECT 1` |
| Namespaces | Giải thích vì sao `localhost` trong API không phải DB |
| Ports | Biết container-to-container không cần `-p` |
| Readiness | Dùng healthcheck/`service_healthy`, vẫn biết cần runtime reconnect |
| Storage | Phân biệt writable layer, named volume, bind mount, tmpfs |
| Persistence | Ghi một row, `down` không kèm `-v`, `up` lại và đọc row |
| Project identity | Không đổi `-p`/volume name khiến app thấy cluster khác |
| Initialization | Hiểu `POSTGRES_*`/init scripts chủ yếu cho data dir mới |
| Security | Không dùng DB superuser cho app, không publish DB port bừa bãi |
| Backup | Tạo logical dump và thử restore vào DB riêng |
| Upgrade | Biết major DB version cần migration khác recreate API |
| Troubleshooting | Tách DNS, TCP, auth, SQL, mount, capacity theo evidence |

## 16. Kết luận

**Container hóa ứng dụng có database** phải giải quyết cả **đường kết nối** và **vòng đời dữ liệu**. Trong Compose network, API dùng tên service `db` cùng **cổng container `5432`**, không dùng `localhost` của API và không cần publish cổng database ra host. `depends_on: service_healthy` giúp tránh một phần startup race, nhưng không thay thế retry/backoff, kiểm soát quyền DB hoặc monitoring ở runtime.

Ở phía storage, PostgreSQL cần data directory nằm trên **named volume/bind mount được thiết kế cho persistence**, không dựa vào container writable layer. Volume cho phép dữ liệu thường sống sót qua `docker compose down`/recreate cùng project và mount, nhưng **không bảo vệ khỏi mất host/disk, xóa volume, lỗi SQL, migration sai hoặc sự cố bảo mật**. Backup nhất quán, restore rehearsal, RPO/RTO, lifecycle management và major version upgrade là các trách nhiệm vận hành độc lập.

Một mô hình đáng tin cậy kết hợp **Docker service DNS → PostgreSQL TCP/auth/TLS → database schema/queries → persistent storage → backup/recovery**, với role ít đặc quyền, cấu hình có versioning và kiểm chứng từ đúng nơi phát sinh request. Đó là khác biệt giữa “container chạy được” và “hệ thống stateful có thể vận hành, nâng cấp và phục hồi”.

## Tài liệu tham khảo

- [Docker Docs — Networking overview](https://docs.docker.com/engine/network/): network namespace, embedded DNS, host published ports.
- [Docker Docs — Bridge network driver](https://docs.docker.com/engine/network/drivers/bridge/): user-defined bridge và service discovery.
- [Docker Docs — Compose networking](https://docs.docker.com/compose/how-tos/networking/): DNS theo service name, default network và khi recreate container.
- [Docker Docs — Compose services reference](https://docs.docker.com/reference/compose-file/services/): `depends_on`, healthchecks, ports, secrets, mounts, restart policies.
- [Docker Docs — Control startup and shutdown order](https://docs.docker.com/compose/how-tos/startup-order/): `service_healthy` và giới hạn startup ordering.
- [Docker Docs — Persist data in containers](https://docs.docker.com/get-started/docker-concepts/running-containers/persisting-container-data/): writable layer và persistent storage.
- [Docker Docs — Docker volumes](https://docs.docker.com/engine/storage/volumes/): named volumes, mount semantics, lifecycle.
- [Docker Docs — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): host source paths, mount behavior và portability.
- [Docker Docs — Compose volumes](https://docs.docker.com/reference/compose-file/volumes/): top-level volume configuration, naming, external resources.
- [Docker Docs — Compose secrets](https://docs.docker.com/compose/how-tos/use-secrets/): file secret delivery, scopes, `_FILE` conventions và security limitations.
- [Docker Official Image — PostgreSQL](https://hub.docker.com/_/postgres): image configuration, environment initialization, data mount path theo major version.
- [docker-library/postgres — Official Image source and documentation](https://github.com/docker-library/docs/blob/master/postgres/README.md): entrypoint initialization scripts, `PGDATA`, ownership và environment variables.
- [PostgreSQL 17 Documentation — Backup and Restore](https://www.postgresql.org/docs/17/backup.html): logical/physical backups, WAL và recovery.
- [PostgreSQL 17 Documentation — pg_dump](https://www.postgresql.org/docs/17/app-pgdump.html): logical backups, consistency và format.
- [PostgreSQL 17 Documentation — pg_restore](https://www.postgresql.org/docs/17/app-pgrestore.html): khôi phục custom-format dump.
- [PostgreSQL 17 Documentation — Upgrading a PostgreSQL Cluster](https://www.postgresql.org/docs/17/upgrading.html): major upgrades và data compatibility.
- [PostgreSQL 17 Documentation — Client Authentication](https://www.postgresql.org/docs/17/client-authentication.html): `pg_hba.conf`, auth methods.
- [PostgreSQL 17 Documentation — SSL Support](https://www.postgresql.org/docs/17/ssl-tcp.html): TLS trên kết nối client/server.
- [PostgreSQL 17 Documentation — Database Roles](https://www.postgresql.org/docs/17/user-manag.html): users, roles và privileges.
