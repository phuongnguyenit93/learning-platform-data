# Đánh giá khả năng chia sẻ volume và xung đột khi nhiều replica cùng ghi trong Docker Compose

Khi một service xử lý nhiều request, người vận hành có thể tăng số container bằng `docker compose up -d --scale web=3`. Thao tác đó tạo thêm **replica của cùng một service**, nhưng không tự biến dữ liệu trên filesystem thành một hệ thống lưu trữ phân tán. Nếu cả ba replica cùng gắn `shared-data:/data`, chúng có thể **nhìn cùng một nguồn dữ liệu** và đồng thời thay đổi cùng một file.

Điều này đôi khi đúng ý định: nhiều worker đọc một bộ dữ liệu chung hoặc một writer xuất tệp cho các reader. Nhưng nếu hai replica cùng thực hiện thao tác “đọc bộ đếm → cộng 1 → ghi lại”, kết quả có thể mất cập nhật. Nếu hai PostgreSQL server cùng mở **một PGDATA**, hậu quả nghiêm trọng hơn nhiều: database có thể từ chối khởi động hoặc dữ liệu bị đặt vào trạng thái nguy hiểm. **Volume dùng chung chỉ giải quyết nơi lưu dữ liệu, không cung cấp khóa, transaction hay tính nhất quán khi ghi đồng thời.**

Bài học thuộc chương **Quy mô và tài nguyên** của module **DEVOPS_DOCKER_COMPOSE**. Ta sẽ nhận diện khi nào các replica thực sự chia sẻ một volume, phân biệt named/anonymous/bind/external volumes, đánh giá rủi ro theo workload, thực hành tái hiện **lost update** bằng hai writer Python và minh họa cách **khóa file** tuần tự hóa thao tác trên một Docker Engine Linux. Từ đó, người học biết khi nào phải chuyển sang database transaction, hàng đợi, single-writer hoặc cơ chế lưu trữ được thiết kế cho multi-writer.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích `--scale SERVICE=N` tạo nhiều container như thế nào và ảnh hưởng tới mount đã khai trong một service.
2. Phân biệt **cùng tên logical volume** với **một nguồn dữ liệu vật lý**, nhất là khi đổi project, driver hoặc Docker host.
3. Dự đoán trường hợp replica **cùng mount một named volume** và trường hợp **mỗi container có anonymous volume riêng**.
4. Đánh giá các rủi ro **lost update**, ghi đè tệp, đọc dữ liệu dở dang, race condition, metadata/permission và filesystem locking.
5. Biết rằng `read_only: true` bảo vệ một mount khỏi ghi từ container đó, nhưng không tạo snapshot hay cô lập các writer khác.
6. Hiểu vì sao `external: true` hoặc volume driver bên ngoài **không mặc nhiên** có khả năng multi-host, multi-writer an toàn.
7. Phân tích riêng các workload PostgreSQL, SQLite, Redis, RabbitMQ, file upload, cache, log và thư mục build.
8. Chạy lab hai writer tranh chấp cùng `counter.txt`, quan sát mất cập nhật rồi so với `fcntl.flock`.
9. Đề xuất kiến trúc an toàn hơn: **một owner ghi**, database transaction, optimistic locking, queue/worker, sharding hoặc storage có giao thức phối hợp.
10. Kiểm tra mount/replica, giới hạn tài nguyên và dọn stack mà không xóa dữ liệu cần giữ.

**Chuẩn bị:** Docker Engine hoặc Docker Desktop chạy Linux containers, Docker Compose plugin v2 và quyền truy cập daemon. Lab dùng `python:3.12-alpine`, không cần build Dockerfile, không cần cổng host và không có credential. Cần tải image lần đầu. Nội dung lab chỉ dành cho **volume dữ liệu giả có thể xóa**, không áp dụng trực tiếp cho dữ liệu production.

## 2. “Scale” trong Compose thay đổi những gì?

Ví dụ:

```yaml
services:
  worker:
    image: python:3.12-alpine
    command: ["python", "-c", "import time; time.sleep(3600)"]
```

Khởi động hai replica:

```bash
docker compose up -d --scale worker=2 worker
docker compose ps
```

Compose quản lý **hai container thuộc cùng service `worker`**, sử dụng cùng cấu hình image, command, environment, networks và khai báo mounts. Các container có PID, filesystem layer, network endpoint/IP và vòng đời **riêng**.

Tuy nhiên, **mount source trong service là cấu hình được lặp lại**. Nếu `worker.volumes` trỏ tới cùng một named volume, hai container dùng cùng nguồn volume. Nếu cấu hình dùng anonymous volume không chỉ định source, mỗi container có thể nhận một volume riêng.

### 2.1. Sơ đồ: scale service không tự chia dữ liệu

```mermaid
flowchart TB
    C["docker compose up --scale writer=2"] --> W1["writer replica 1"]
    C --> W2["writer replica 2"]
    W1 -->|"RW: /data"| V[("Named volume: project_shared-data")]
    W2 -->|"RW: /data"| V
    V --> F["counter.txt chung"]
```

Hai mũi tên đến volume là **hai mount**, không phải hai bản sao dữ liệu. Việc nhiều container có thể mount một volume trên cùng Docker Engine **không có nghĩa** phần mềm được phép ghi đồng thời vào cùng một file một cách an toàn.

### 2.2. Những giới hạn thường gặp khi scale

| Cấu hình | Vấn đề khi tăng replica | Hướng xử lý |
| --- | --- | --- |
| `container_name: fixed-name` | Compose không thể scale service vượt một container với tên cố định | Bỏ `container_name`; dùng service name/label/Compose CLI |
| `ports: ["8080:8000"]` | Mỗi replica cố bind cùng **host port 8080** | Không publish trên service worker; dùng proxy hoặc host port động có kiểm soát |
| `volumes: ["shared:/data"]` | Các replica cùng truy cập một named volume | Đánh giá quyền ghi, workload và đồng bộ hóa |
| `volumes: ["/data"]` | Anonymous volume có thể khác nhau ở từng container | Không dựa vào nó để chia sẻ dữ liệu giữa replica |
| `environment` giống nhau | Mọi replica có thể cùng key/role/định danh ứng dụng | Tách instance identity và quyền khi thực sự cần |
| `depends_on` | Hỗ trợ startup dependency, **không** điều phối thứ tự ghi của các replica | Dùng khóa/transaction/queue tại tầng dữ liệu |
| `restart` | Quản lý tiến trình container, không giải quyết ghi đồng thời | Sửa data ownership và error handling |
| CPU/RAM/đĩa | N replica làm tổng tải trên Engine tăng | Giới hạn tài nguyên, theo dõi I/O và capacity |

**Không nên dùng `container_name` để tạo “tên dễ nhớ” nếu bạn cần scale.** Docker service DNS trên network và lệnh `docker compose ps -q SERVICE` thường đủ để tìm container.

## 3. Phân biệt các loại mount khi có nhiều replica

Trong Compose, hình thức khai báo mount quyết định **nguồn dữ liệu nào** được mỗi container nhìn thấy.

### 3.1. Named volume: cùng một source logic trong project

```yaml
services:
  writer:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    volumes:
      - shared-data:/data

volumes:
  shared-data:
```

Nếu project name là `volume-scale-demo`, Compose thường tạo một volume thật với tên dạng `volume-scale-demo_shared-data`. Khi `writer` scale lên 3 trên **cùng Docker Engine**, cả ba mount nguồn này vào `/data`.

- **Có thể chia sẻ file** giữa container vì cùng nguồn.
- **Không có tự động phân quyền chỉ một writer**.
- **Không có transaction cho file tùy ý**.
- Named volume tồn tại độc lập với container; `docker compose down` thông thường **không xóa** volume đó.
- Nếu đổi project name, Compose thường tạo **volume có tên khác**, không mặc nhiên chia sẻ dữ liệu cũ.

Top-level `volumes.shared-data` mô tả tài nguyên logic; `services.writer.volumes` mô tả việc mount vào container. Không nhầm hai vị trí YAML có tên `volumes`.

### 3.2. Anonymous volume: mỗi container có nguồn riêng

```yaml
services:
  worker:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    volumes:
      - /data
```

Ở cú pháp trên không có `source` phía trái; Docker tạo một **anonymous volume** cho mount `/data`. Khi scale, các container thường có anonymous volume **riêng biệt**, không phải một kho chia sẻ chung.

Cần phân biệt:

- Anonymous volume **không phải ephemeral RAM**. Nó vẫn lưu trên nơi lưu trữ volume của Docker và có vòng đời riêng.
- Khi recreate, Docker/Compose có thể giữ anonymous volume cũ trong một số trường hợp, hoặc tạo mới nếu bạn dùng cơ chế renew; nhưng sau `down` rồi `up` không có tên ổn định để tự tham chiếu lại như named volume.
- Anonymous volume không phù hợp để làm **kho dữ liệu chung** giữa nhiều replica; cũng không nên dựa vào nó cho dữ liệu cần truy xuất lâu dài.

### 3.3. Bind mount: cùng host path có nghĩa có thể cùng sửa file host

```yaml
services:
  worker:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    volumes:
      - ./output:/data
```

Mỗi replica trên cùng Docker host/Compose project sẽ mount **cùng thư mục `./output` trên host** vào `/data`, nên có khả năng cùng ghi các file đó. Bind mount không cung cấp lock hoặc transaction tự động.

Tác động phụ thường gặp:

- Container có thể thay đổi/xóa tệp source code hoặc artifact trên host nếu mount RW.
- UID/GID, quyền Windows/macOS/Linux và Docker Desktop file sharing có thể làm hành vi khác nhau.
- Hai CI job dùng chung bind path vẫn có thể xung đột **dù project name khác nhau**.
- Một bind mount sai nguồn có thể che nội dung vốn có trong thư mục tương ứng của image.

Với dữ liệu chỉ cần đọc, nên khai rõ `read_only: true`. Với thư mục output cần ghi, cân nhắc **đường dẫn riêng theo job/replica** và bước tổng hợp kết quả sau khi kết thúc.

### 3.4. External volume: chính sách vòng đời khác, không phải “multi-writer”

```yaml
services:
  worker:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    volumes:
      - shared-existing:/data

volumes:
  shared-existing:
    external: true
    name: company-test-assets
```

Compose **không tự tạo** volume external nếu nó chưa tồn tại và không xóa nó khi `down -v`. Nhưng `external: true` chỉ nói về **nguồn tài nguyên đã tồn tại và vòng đời quản lý**, không cam kết rằng:

- Volume có thể mount trên nhiều Docker host.
- Mọi writer đều thấy dữ liệu với cùng latency/độ nhất quán.
- File locks có hiệu lực xuyên host.
- Database có thể mở cùng data directory từ nhiều instance.

Những điều đó phụ thuộc **storage backend/driver, filesystem, giao thức, quyền và phần mềm sử dụng**. Không đánh đồng `external` với tính năng “ReadWriteMany” hay khả năng file locking phân tán.

### 3.5. Bảng so sánh theo mục đích scale

| Kiểu | Nguồn giữa replica trên một Engine | Cấp quyền RW có an toàn khi ghi cùng file? | Vòng đời/đánh đổi |
| --- | --- | --- | --- |
| Named volume cùng source | **Chung** | **Không mặc định** | Định danh ổn định theo project; dữ liệu còn sau `down` |
| Anonymous volume `- /data` | **Thường riêng theo container** | Không chia sẻ trực tiếp nên không phải bài toán same-file, nhưng khó tổng hợp | Khó tái gắn ổn định sau `down/up` |
| Bind `./output:/data` | **Chung host path** | **Không mặc định** | Thấy file trên host; dễ xung đột CI và permission |
| External volume cùng tên | **Cùng resource được tham chiếu** nếu driver hỗ trợ mount | **Không mặc định** | Có thể chia sẻ giữa project; vòng đời ngoài Compose |
| Tmpfs | **Riêng từng container** | Không dùng làm shared storage | Dữ liệu trong RAM, mất khi container dừng |
| Data qua API/database/queue | Chia sẻ **dịch vụ** thay vì filesystem | Theo giao thức/transaction của hệ thống | Có điểm quản lý dữ liệu rõ, phù hợp hơn cho nhiều writer |

**Ghi nhớ:** câu hỏi đầu tiên là **“cùng một volume nào?”**, câu thứ hai là **“cùng đường dẫn/file nào?”**, câu thứ ba là **“ai bảo đảm tính đúng đắn khi ghi đồng thời?”**. Trả lời được cả ba mới đánh giá được rủi ro.

## 4. Ba dạng xung đột thường xảy ra khi nhiều writer cùng mount

### 4.1. Lost update: đọc – sửa – ghi không nguyên tử

Giả sử tệp `/data/counter.txt` chứa:

```text
0
```

Hai replica chạy cùng một đoạn logic:

```text
Replica A: READ 0
Replica B: READ 0
Replica A: WRITE 1
Replica B: WRITE 1
```

Giá trị cuối là `1`, dù đã có **hai lần tăng**. Một lượt cập nhật đã bị mất vì thao tác **đọc rồi ghi lại** không được bảo vệ như một transaction.

```mermaid
sequenceDiagram
    participant A as Writer A
    participant F as counter.txt
    participant B as Writer B
    A->>F: Read 0
    B->>F: Read 0
    A->>F: Write 1
    B->>F: Write 1
    Note over F: Kết quả 1; đúng ra phải 2
```

Ngay cả khi **mỗi lần ghi riêng lẻ** được filesystem thực hiện nguyên tử ở một giới hạn nhất định, **toàn bộ chu trình READ → MODIFY → WRITE** vẫn có thể bị interleave và làm mất cập nhật.

### 4.2. Ghi đè, truncate và đọc trạng thái dở dang

Giả sử hai container cùng xuất báo cáo:

```text
/data/report.json
```

Writer A mở file để ghi JSON phiên bản A; writer B cũng mở file với chế độ truncate/ghi đè. Reader có thể bắt gặp file rỗng, file mới chỉ ghi một phần, hoặc một phiên bản không đúng kỳ vọng.

**Mẫu cải thiện cho xuất một file hoàn chỉnh:** ghi ra tệp tạm **cùng filesystem**, flush dữ liệu theo yêu cầu và rename thay thế tên đích. Trên filesystem có ngữ nghĩa POSIX phù hợp, rename trong cùng filesystem giúp reader thấy tên cũ hoặc tên mới thay vì một chuỗi byte đang ghi dở. Nhưng:

- Rename **không** làm cho hai writer đồng thời trở thành một transaction duy nhất.
- Nếu hai writer cùng replace tên đích, thường vẫn có tình huống “last writer wins”.
- Durability khi mất điện còn liên quan `fsync` file và directory.
- Backend NFS/object-store gateway/Windows/bind mount có thể có những ngữ nghĩa khác nhau.

Vì vậy rename chỉ giải quyết **một phần** vấn đề publish artifact, không phải một cơ chế multi-writer tổng quát.

### 4.3. Tranh chấp metadata, quyền và lock

Các writer có thể:

- Tạo file/trùng tên cùng lúc.
- Đổi owner/permission khiến replica khác không đọc được.
- Xóa file mà worker khác đang mở.
- Mở cùng SQLite database có file WAL/SHM trên storage không hỗ trợ locking như ứng dụng yêu cầu.
- Dùng chung thư mục database đang được quản lý bởi **một server** và làm hỏng giả định độc quyền của server đó.

Một named volume được mount RW không tự cung cấp **distributed mutex** hoặc thứ tự ghi toàn cục. Dù filesystem có cơ chế khóa, **các tiến trình phải phối hợp sử dụng khóa đúng cách**.

## 5. Đánh giá theo workload: điều gì được phép chia sẻ?

| Workload | Có nên share một volume giữa nhiều replica? | Khuyến nghị |
| --- | --- | --- |
| **Static assets** chỉ đọc | Có thể, nếu backend hỗ trợ và dữ liệu được xuất bản nhất quán | Mount `read_only: true`; ưu tiên image/immutable assets khi phù hợp |
| **File upload cùng thư mục** | Có thể nhưng dễ trùng tên, partial file và tranh chấp metadata | Định danh duy nhất, service upload một owner, object storage hoặc quy trình atomic publish |
| **Nhiều worker ghi mỗi file riêng** | Thường khả thi nếu file paths tách biệt hoàn toàn | Gắn namespace theo job/replica; không ghi manifest/index chung không khóa |
| **Nhiều worker tăng một counter trong text file** | **Không an toàn** theo cách read-modify-write thường gặp | Database atomic UPDATE hoặc khóa hợp tác đúng backend |
| **Log nhiều replica vào một file** | Dễ trộn dòng, rotation và permission | Ghi stdout/stderr; để Docker log driver/collector xử lý |
| **SQLite cùng một DB file** | Cần hiểu locking/WAL và giới hạn filesystem; rủi ro tăng khi nhiều writer | Tải ghi cao hoặc multi-host → dùng DB server tập trung |
| **PostgreSQL nhiều server cùng PGDATA** | **Không được làm** | Một PostgreSQL server sở hữu data directory; client khác kết nối qua TCP |
| **Redis nhiều process cùng data directory** | **Không nên** để tạo “cluster” | Dùng giao thức Redis replication/Sentinel/Cluster với data dir riêng |
| **RabbitMQ nhiều node cùng Mnesia/data directory** | **Không** coi share directory là clustering | Mỗi node có data directory/node identity riêng; dùng cơ chế cluster chính thức |
| **Cache có thể tái tạo** | Thường không cần share filesystem | Redis service/memory cache riêng hoặc cache phân tán qua giao thức |
| **Build artifacts trong CI song song** | Có thể nhưng phải tránh ghi đè/cùng output path | Per-job output directory, artifact store và bước merge sau khi hoàn thành |

**Kết luận:** với những hệ thống có **engine quản lý dữ liệu** như PostgreSQL, Redis hoặc RabbitMQ, hãy **chia sẻ kết nối đến service** chứ không chia sẻ trực tiếp **data directory** giữa nhiều server instance. Scale client/worker thường dễ hơn scale database bằng cách mount chung file.

## 6. Trường hợp đặc biệt: volume của PostgreSQL, SQLite và broker

### 6.1. PostgreSQL: cùng database qua network, không cùng PGDATA qua nhiều server

**Mẫu sai nghiêm trọng:**

```yaml
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: demo
      POSTGRES_PASSWORD: training-only
      POSTGRES_DB: demo
    volumes:
      - pgdata:/var/lib/postgresql/data

volumes:
  pgdata:
```

Nếu cố:

```bash
# KHÔNG THỰC HIỆN TRÊN DỮ LIỆU THẬT:
docker compose up -d --scale db=2
```

thì **hai PostgreSQL server sẽ được cấu hình để dùng cùng một data directory**. PostgreSQL yêu cầu bảo đảm độc quyền/nhất quán của cluster; hệ thống có thể từ chối khởi động instance thứ hai hoặc gặp rủi ro rất nghiêm trọng nếu giả định này bị phá vỡ. Không dùng scale Compose như một cơ chế HA PostgreSQL.

**Cách tư duy đúng:**

```text
api-1 ─┐
api-2 ─┼── TCP db:5432 ── [một PostgreSQL server] ── [pgdata]
api-3 ─┘
```

Các API replica chia sẻ **dịch vụ DB qua mạng**, còn DB server duy nhất chịu trách nhiệm lock/transaction và ghi file. Muốn PostgreSQL replication/HA phải thiết kế node, storage, WAL, failover và các thành phần điều phối đúng với tài liệu PostgreSQL; **mỗi instance có data directory riêng**.

### 6.2. SQLite: nhiều kết nối có thể có writer lock, nhưng không phải vô điều kiện

SQLite thường hỗ trợ nhiều reader và điều phối writer trên filesystem có **locking semantics tương thích**. Tuy nhiên:

- SQLite cho phép mức song song của writer khác PostgreSQL, và có thể trả `database is locked` nếu không đặt busy timeout/transaction đúng.
- WAL mode có những yêu cầu đối với shared memory và filesystem; **không mặc định WAL hoạt động an toàn qua network filesystem/multi-host**.
- Bind mount Docker Desktop, NFS hoặc volume plugin có thể cho hành vi khác filesystem cục bộ.
- Không dùng một file SQLite giữa nhiều replica chỉ vì mount được; phải đọc tài liệu SQLite và **thử concurrency thật trên storage backend cuối cùng**.

Nếu bạn cần nhiều API/worker ghi thường xuyên hoặc nhiều host cùng truy cập, một DB server tập trung thường hợp lý hơn so với cố chia một file SQLite qua volume.

### 6.3. Redis và RabbitMQ: dùng giao thức cluster/replication đúng sản phẩm

Redis cache có thể được triển khai bằng service riêng và API replicas kết nối tới `cache:6379`. Không scale Redis rồi gắn mọi container vào cùng một `redis-data:/data` để “chia sẻ cache”. Dữ liệu, snapshot/AOF, node identity và clustering phải được thiết kế theo cơ chế Redis.

RabbitMQ worker replicas có thể **cùng tiêu thụ từ một queue** (theo giao thức AMQP và cơ chế ack), nhưng **RabbitMQ server replicas không được tạo thành cluster bằng cách mount cùng directory**. Mỗi node broker cần identity và storage riêng, sau đó mới dùng chức năng clustering/quorum queue/replication phù hợp.

**Phân biệt:** scale **worker consumers** để tăng công suất xử lý khác hoàn toàn scale **database/broker servers** để tăng khả năng phục vụ và độ sẵn sàng.

## 7. Scale cần xét tài nguyên và xung đột cổng

Một bài toán volume dễ bị che bởi lỗi khác khiến container không start được.

### 7.1. container_name làm không thể scale

```yaml
services:
  worker:
    image: alpine:3.20
    container_name: fixed-worker
    command: ["sh", "-c", "sleep 3600"]
```

Khi muốn scale lên 2, Compose không thể tạo hai container cùng tên cố định. **Bỏ `container_name`** để Compose tự quản lý tên và label theo project/service/replica.

### 7.2. Host port cố định không nhân bản cùng IP

```yaml
services:
  api:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8080:80"
```

Nếu scale `api=2` trên **cùng host**, hai container cố bind host port 8080 và có thể xung đột. Điều này độc lập với volume.

**Giải pháp:** đặt reverse proxy/load balancer ở service riêng có published port; replicas backend giao tiếp qua Docker network mà không publish host port cố định. Nếu cần nhiều host ports, phải cấp chúng khác nhau hoặc dùng cơ chế publish động theo thiết kế và tra cứu giá trị thực.

### 7.3. Tải và giới hạn tài nguyên tăng theo replica

Ví dụ các worker chủ động đặt giới hạn:

```yaml
services:
  worker:
    image: python:3.12-alpine
    command: ["python", "-c", "import time; time.sleep(3600)"]
    mem_limit: 256m
    cpus: 0.50
```

Nếu tạo ba container, về mặt cấu hình bạn có **ba giới hạn 256 MiB** và hạn mức CPU theo mỗi container, chứ không phải một ngân sách chung 256 MiB cho toàn service. Bộ nhớ thực tế, overhead và I/O phụ thuộc tải; tổng mức cho phép có thể vượt khả năng host.

Ngoài CPU/RAM, nhiều writer cùng truy cập một volume có thể:

- Tranh chấp IOPS/throughput.
- Làm latency `fsync` tăng.
- Gây timeouts/healthcheck flapping.
- Tăng thời gian hold lock và queue depth.
- Làm hết dung lượng/ inode trên filesystem.

Với cấu hình Compose dùng `deploy.resources` hoặc thông số giới hạn khác, cần xác minh hỗ trợ của phiên bản Engine/Compose và **giá trị thực qua Docker inspect/stats**; không suy luận mọi môi trường đều thi hành resource reservations/limits như nhau.

## 8. Lab: tái hiện lost update giữa hai replica cùng named volume

Lab được cố ý thiết kế **deterministic hơn** bằng một hàng rào (*barrier*): mỗi writer **đọc giá trị trước**, ghi marker “đã đọc”, rồi đợi có đủ **hai marker** mới cùng ghi kết quả. Vì vậy chúng thực sự sử dụng **cùng giá trị cũ** để cập nhật. Ta so sánh hai cách:

1. **unsafe:** đọc trước rồi ghi mà không bảo vệ thao tác read-modify-write → dự kiến mất một lượt tăng.
2. **locked:** sử dụng `fcntl.flock` giữ một lock file trên cùng named volume trong toàn bộ lúc đọc/sửa/ghi → tuần tự hóa hai lượt tăng trên **Docker Engine Linux + local volume**.

**Đây là lab minh họa, không phải thư viện khóa phân tán production.** `flock` là advisory lock, phụ thuộc các writer hợp tác và filesystem hỗ trợ semantics phù hợp.

### 8.1. Cấu trúc tệp thực hành

Tạo thư mục:

```text
volume-replica-lab/
├── compose.yaml
└── lab.py
```

Chỉ hai file. Volume được Docker Compose tạo tự động, **không** tạo thư mục dữ liệu thật trên host. Đứng trong `volume-replica-lab` khi thực hiện các lệnh tiếp theo.

### 8.2. File lab.py — khởi tạo, ghi tranh chấp, ghi có lock, đọc

```python
import fcntl
import socket
import sys
import time
from pathlib import Path

DATA = Path("/data")
COUNTER = DATA / "counter.txt"
BARRIER = DATA / "barrier"
LOCK = DATA / "counter.lock"


def init():
    DATA.mkdir(exist_ok=True)
    BARRIER.mkdir(exist_ok=True)
    # Chỉ xóa marker thử nghiệm, KHÔNG xóa toàn bộ volume.
    for marker in BARRIER.glob("ready-*"):
        marker.unlink()
    COUNTER.write_text("0\n", encoding="utf-8")
    print("initialized: counter=0", flush=True)


def read():
    value = int(COUNTER.read_text(encoding="utf-8").strip())
    print(f"counter={value}", flush=True)


def unsafe():
    # Đọc trước barrier để cả hai replica giữ một snapshot cũ.
    before = int(COUNTER.read_text(encoding="utf-8").strip())
    replica = socket.gethostname()
    BARRIER.mkdir(exist_ok=True)
    (BARRIER / f"ready-{replica}").write_text(
        str(before), encoding="utf-8"
    )
    print(f"{replica}: read {before}", flush=True)

    deadline = time.monotonic() + 30
    while len(list(BARRIER.glob("ready-*"))) < 2:
        if time.monotonic() > deadline:
            raise SystemExit(
                "Barrier timeout: expected two writer replicas"
            )
        time.sleep(0.1)

    # Không có lock; cả hai sẽ ghi cùng before + 1.
    time.sleep(0.3)
    COUNTER.write_text(f"{before + 1}\n", encoding="utf-8")
    print(f"{replica}: wrote {before + 1}", flush=True)


def locked():
    replica = socket.gethostname()
    # LOCK tồn tại trong chính shared named volume.
    # Không xóa/recreate LOCK trong khi các writer đang giữ khóa.
    with LOCK.open("a+") as lock_file:
        fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)
        try:
            before = int(
                COUNTER.read_text(encoding="utf-8").strip()
            )
            print(f"{replica}: locked, read {before}", flush=True)
            time.sleep(0.4)
            COUNTER.write_text(
                f"{before + 1}\n", encoding="utf-8"
            )
            print(f"{replica}: wrote {before + 1}", flush=True)
        finally:
            fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: lab.py init|read|unsafe|locked")

    action = sys.argv[1]
    actions = {
        "init": init,
        "read": read,
        "unsafe": unsafe,
        "locked": locked,
    }
    if action not in actions:
        raise SystemExit("Unknown action: " + action)
    actions[action]()
```

**Giải thích thiết kế:**

- `COUNTER` và `LOCK` nằm trong `/data`, cùng shared named volume của tất cả service trong lab.
- `unsafe` đọc `counter.txt` **trước khi báo ready**, nên khi có đủ hai marker, cả hai đã giữ một giá trị `before`.
- `BARRIER` không phải một distributed lock; nó chỉ phối hợp thời điểm để **tạo điều kiện xảy ra lost update**.
- `locked` giữ exclusive `flock` trong suốt **READ → MODIFY → WRITE**. Hai tiến trình hợp tác sẽ lần lượt tăng bộ đếm.
- `init` có chủ đích đặt lại bộ đếm về 0 và xóa marker cũ. **Không chạy `init` cùng lúc writer còn hoạt động.**
- Các câu lệnh chạy trong Linux container nên `fcntl` có sẵn trong Python standard library; trên Windows containers cần cơ chế khác.

Không nên sử dụng phương pháp `COUNTER.write_text` làm kho lưu trạng thái có độ bền cao: nó là phương tiện học về concurrency, không có transaction/durability giống database.

### 8.3. File compose.yaml đầy đủ

```yaml
name: volume-replica-lab

x-lab-common: &lab-common
  image: python:3.12-alpine
  volumes:
    - type: volume
      source: counter-data
      target: /data
    - type: bind
      source: ./lab.py
      target: /app/lab.py
      read_only: true
      bind:
        create_host_path: false

services:
  init:
    <<: *lab-common
    profiles: ["tools"]
    command: ["python", "-u", "/app/lab.py", "init"]

  writer:
    <<: *lab-common
    command: ["python", "-u", "/app/lab.py", "unsafe"]

  writer-locked:
    <<: *lab-common
    profiles: ["safe"]
    command: ["python", "-u", "/app/lab.py", "locked"]

  reader:
    <<: *lab-common
    profiles: ["tools"]
    command: ["python", "-u", "/app/lab.py", "read"]

volumes:
  counter-data:
```

**Những điểm cần quan sát:**

1. Cả bốn service đều có **cùng source `counter-data` và target `/data`**, nên khi được tạo trên cùng Engine, chúng dùng một named volume.
2. Tệp `lab.py` là **bind mount read-only**: mọi replica dùng cùng code nhưng không sửa code từ container.
3. `&lab-common` và `*lab-common` là **YAML anchor/alias trong cùng file**, chỉ giảm lặp cấu hình, không nhân bản volume thành các bản sao độc lập.
4. `writer` và `writer-locked` là **hai service khác nhau**, nhưng sẽ không chạy đồng thời trong hướng dẫn để kết quả rõ ràng.
5. Không khai `container_name` và không publish `ports`, nên hai replica có thể được tạo mà không tranh nhau tên container/host port.
6. Các service `init`, `reader`, `writer-locked` gắn profile để không vô tình chạy khi `up` toàn project theo mặc định.
7. `docker compose run --rm init` hoặc `reader` gọi đích danh service dù nó thuộc profile `tools`; `writer-locked` được bật bằng `--profile safe` khi cần.

### 8.4. Kiểm tra cấu hình và khởi tạo dữ liệu

Trong thư mục lab:

```bash
docker compose version
docker compose config --quiet
docker compose config --services
docker compose run --rm init
docker compose run --rm reader
```

Kết quả mong đợi:

```text
initialized: counter=0
counter=0
```

Nếu `./lab.py` không tồn tại, bind mount sẽ báo lỗi nhờ `create_host_path: false`; tạo file đúng vị trí thay vì để Compose âm thầm sinh một thư mục trống.

**Quan trọng:** Chỉ khởi tạo lại khi không còn writer đang chạy. Nếu chạy `init` cùng lúc với một writer, bạn đang thêm một writer thứ ba, khiến kết quả lab không còn có ý nghĩa.

### 8.5. Scale writer không có lock lên hai replica

Chạy:

```bash
docker compose up -d --scale writer=2 writer
docker compose ps -a
docker compose logs writer
docker compose run --rm reader
```

Các container `writer` là **job ngắn**, nên có thể xuất hiện `Exited (0)` trong `ps -a` khi hoàn thành. Nếu thấy `running`, đợi các tiến trình writer chạy xong rồi xem lại `ps -a` và `logs`. Không đọc kết quả cuối quá sớm.

**Log ví dụ (hostname thực tế khác):**

```text
writer-1: read 0
writer-2: read 0
writer-1: wrote 1
writer-2: wrote 1
```

Kết quả mong đợi từ reader, **sau khi cả hai writer đã thoát thành công**:

```text
counter=1
```

Tại sao không phải 2? Cả hai đều tính toán từ cùng giá trị ban đầu `0` rồi ghi `1`. Không có cơ chế serialization/transaction. **Đây là lost update**, không phải Docker “không lưu lần ghi thứ hai”.

Nếu reader báo `counter=1` nhưng chỉ có **một** writer chạy, đó **không đủ bằng chứng lost update**. Phải kiểm tra log của **hai replica**, trạng thái exit và các marker barrier. Nếu một replica timeout, hãy khởi tạo lại và chạy đúng `--scale writer=2`.

### 8.6. Kiểm tra hai container có cùng mount source

Lấy ID các container writer (kể cả đã exited):

```bash
docker compose ps -aq writer
```

Với từng ID thực tế, xem mount vào `/data`:

```bash
docker inspect <WRITER_ID_1> \
  --format '{{range .Mounts}}{{if eq .Destination "/data"}}{{.Name}} {{.Source}}{{end}}{{end}}'

docker inspect <WRITER_ID_2> \
  --format '{{range .Mounts}}{{if eq .Destination "/data"}}{{.Name}} {{.Source}}{{end}}{{end}}'
```

Nếu cả hai cùng dựa vào một named volume, bạn sẽ thấy **cùng volume name/source** cho mount tại `/data`. Trong PowerShell, viết từng lệnh trên một dòng nếu không dùng cú pháp xuống dòng tương thích.

Không hard-code tên container như `volume-replica-lab-writer-1` vào script CI; Compose có thể thay quy tắc đặt tên. Dùng `docker compose ps -q`/Docker labels và ID thật.

### 8.7. Reset dữ liệu test và chạy writer có lock

Trước tiên đảm bảo các writer không còn chạy. Có thể kiểm tra và gỡ container writer đã hoàn tất:

```bash
docker compose ps -a
docker compose rm -f writer
```

Lệnh `rm -f` dành cho **container service `writer` đã dừng** trong lab; không dùng trên job còn đang thực thi. Sau đó:

```bash
docker compose run --rm init
docker compose --profile safe up -d --scale writer-locked=2 writer-locked
docker compose --profile safe ps -a
docker compose --profile safe logs writer-locked
docker compose run --rm reader
```

**Kỳ vọng khi cả hai writer-locked đã hoàn tất thành công:**

```text
initialized: counter=0
writer-A: locked, read 0
writer-A: wrote 1
writer-B: locked, read 1
writer-B: wrote 2
counter=2
```

Thứ tự tên replica có thể đảo. Điều quan trọng là **một writer phải lấy khóa, đọc, ghi và nhả khóa trước khi writer kia hoàn tất chu trình read-modify-write**. Giá trị cuối là `2` sau đúng hai lượt tăng.

Nếu còn một container `writer-locked` chạy hoặc thất bại, chờ/điều tra trước khi kết luận. Trên một local Docker named volume/Linux Engine, `fcntl.flock` thường làm ví dụ này có kết quả như mong đợi khi **mọi writer đều dùng cùng lock file**.

### 8.8. Vì sao flock không phải “giải pháp tổng quát”?

Trong lab, hai Python process hợp tác dùng `flock` trên cùng local filesystem. Nhưng:

- `flock` là **advisory**: một process bỏ qua lock vẫn có thể ghi vào file.
- Một thư viện/database có thể dùng kiểu locking khác; khóa file do ta tạo không thay hợp đồng concurrency của phần mềm đó.
- Một volume plugin, network filesystem hoặc nhiều Docker hosts có thể có cơ chế khóa khác/không bảo đảm đúng semantics.
- Với distributed lock có lease, nếu client mất mạng hoặc bị pause, phải nghĩ về **fencing token** để ngăn writer cũ tiếp tục ghi; chỉ có “giữ khóa” đơn giản không đủ.
- Lock toàn vùng dữ liệu có thể biến nhiều replica thành **một writer tại một thời điểm**, không cải thiện throughput ghi.

**Hãy dùng khóa file chỉ khi có yêu cầu rõ, backend đáp ứng và tất cả writer đều hợp tác.** Với state nghiệp vụ, giao thức DB/queue thường là lựa chọn mạnh hơn.

### 8.9. Dọn lab mà không xóa dữ liệu ngoài ý muốn

Để dừng/gỡ container và network nhưng **giữ named volume**:

```bash
docker compose --profile tools --profile safe down
```

Muốn kiểm tra volume vẫn tồn tại:

```bash
docker volume ls
```

Chỉ khi hoàn toàn chắc chắn đây là volume dữ liệu giả của **project lab** và không cần giữ:

```bash
# CẢNH BÁO: xóa dữ liệu named volume thuộc project lab.
docker compose --profile tools --profile safe down -v
```

`down -v` có thể xóa `counter-data` do Compose quản lý. Không đưa lệnh này vào cleanup của ứng dụng thật có database, upload hay kết quả test cần lưu.

## 9. Read-only sharing: giảm quyền ghi, không tạo snapshot

Nhiều replica chỉ cần đọc một bộ ảnh, model machine learning hoặc file cấu hình không nhạy cảm. Khi đó bạn có thể mount **cùng nguồn** dưới dạng read-only:

```yaml
services:
  frontend:
    image: nginx:stable-alpine
    volumes:
      - type: volume
        source: assets
        target: /usr/share/nginx/html/assets
        read_only: true

volumes:
  assets:
```

Nếu scale `frontend` và tất cả replica chỉ đọc, bạn tránh được rủi ro **chính chúng ghi đè** vào shared source. Nhưng:

- `read_only: true` áp dụng cho **mount ở container đó**. Một writer khác có mount RW vẫn có thể thay nội dung nguồn.
- Reader không mặc nhiên có **snapshot nhất quán** nếu writer đang thay nhiều file.
- Cần quy trình cập nhật nội dung: build immutable assets vào image, publish phiên bản thư mục mới rồi chuyển pointer, hoặc dùng manifest/versioning.
- Không dùng shared volume để truyền secret tùy tiện; Compose secrets/configs có cơ chế cấp phát và phân quyền rõ hơn cho nhiều trường hợp.

**Phân biệt an toàn quyền ghi với nhất quán phiên bản:** “không thể ghi từ reader” chưa đủ bảo đảm reader nhìn một bộ file thuộc cùng một release.

### 9.1. Mô hình một writer và nhiều reader

```mermaid
flowchart LR
    W["asset-publisher (1 writer)"] --> V[("shared assets volume")]
    V -->|"RO"| R1["web replica 1"]
    V -->|"RO"| R2["web replica 2"]
    V -->|"RO"| R3["web replica 3"]
```

Đây có thể là mô hình hợp lý trên một Docker host nếu publisher đảm bảo **phát hành phiên bản nhất quán** và reader reload đúng lúc. Nếu cần chia sẻ giữa nhiều host, phải thiết kế storage/replication phù hợp; chỉ dùng tên `assets` trong Compose trên hai host **không tự tạo một shared volume xuyên host**.

## 10. Cách thay thế chia sẻ filesystem bằng giao thức có transaction

Khi dữ liệu là trạng thái nghiệp vụ, hãy đặt câu hỏi: **“Có cần mount chung thư mục để làm việc này không?”** Phần lớn trường hợp, câu trả lời là **không**.

### 10.1. Dùng atomic update trong database

Thay vì mỗi replica đọc file `counter.txt`, dùng PostgreSQL:

```sql
BEGIN;

UPDATE counters
SET value = value + 1
WHERE name = 'orders'
RETURNING value;

COMMIT;
```

Nếu hai transaction cùng cập nhật một row, PostgreSQL điều phối thông qua transaction và locking của database. Ứng dụng phải xử lý transaction error/retry theo loại lỗi và mức isolation phù hợp. Nhưng điều quan trọng là **các replica API không mở data directory của PostgreSQL**; chúng **gửi SQL tới một DB service**.

Khi cập nhật có điều kiện theo version, có thể dùng optimistic concurrency:

```sql
UPDATE documents
SET body = 'new-body', version = version + 1
WHERE id = 42 AND version = 7;
```

Ứng dụng kiểm tra **số row bị ảnh hưởng**; nếu bằng 0 thì dữ liệu đã đổi hoặc điều kiện không còn phù hợp, cần xử lý conflict/retry. Đây là cách rõ ràng hơn so với ghi đè file mà không biết một replica khác đã thay dữ liệu.

### 10.2. Dùng queue và worker pool

```mermaid
flowchart LR
    A1["API replica 1"] --> Q[["Queue: jobs"]]
    A2["API replica 2"] --> Q
    A3["API replica 3"] --> Q
    Q --> W1["worker replica 1"]
    Q --> W2["worker replica 2"]
    W1 --> DB[("Database")]
    W2 --> DB
```

API replicas **không cùng sửa một file state**; chúng publish job. Worker pool nhận nhiệm vụ theo cơ chế broker, database quản lý transaction. Tuy vậy:

- Hai worker vẫn có thể xử lý job cùng đối tượng nghiệp vụ, nên cần **idempotency, khóa ở tầng dữ liệu hoặc phân vùng theo key**.
- Broker có thể redeliver message khi chưa ACK, vì thế phải thiết kế chịu được at-least-once.
- Tăng số worker không tự bảo đảm thứ tự xử lý toàn cục.
- Nếu workload thực sự cần một writer tại mọi thời điểm, dùng **single consumer** hoặc cơ chế phân vùng/leader election có bảo đảm phù hợp.

**Điểm chính:** queue là công cụ điều phối công việc, **không** là giấy phép cho nhiều process ghi cùng file database không kiểm soát.

### 10.3. Chia dữ liệu theo replica/job để tránh cạnh tranh

Với artifact có thể tạo độc lập, bố trí mỗi replica ghi một tên đích duy nhất:

```text
/output/
  job-101/result.json
  job-102/result.json
  job-103/result.json
```

Như vậy không có hai writer ghi cùng `result.json`. Một bước tổng hợp sau đó có thể tạo index/manifest từ các kết quả đã hoàn tất. Nếu manifest chung cũng bị ghi đồng thời, phải bảo vệ riêng bước tổng hợp.

Dùng **job ID ổn định, không nhạy cảm** thay vì chỉ dựa vào thứ tự replica, vì scale up/down và recreate có thể thay instance identity.

### 10.4. Object storage hoặc database thay cho shared mount

Đối với file upload trên nhiều host, object storage với key duy nhất, versioning và điều kiện ghi có thể hợp lý hơn một thư mục NFS dùng chung. Nhưng cần kiểm tra **semantics thực tế** của dịch vụ được chọn: overwrite conditions, read-after-write consistency, multipart upload, ACL, giới hạn và xử lý lỗi.

Không chuyển dữ liệu từ volume sang object storage chỉ để “né lỗi” mà bỏ qua vấn đề định danh, transaction hay quyền truy cập. **Chọn giao thức có hợp đồng nhất quán phù hợp với nghiệp vụ**.

## 11. Scale và filesystem đa host: chỗ dễ suy luận quá mức

Docker Compose trong workflow thường gặp quản lý container trên **Docker Engine mà CLI đang nói chuyện**. Named volume dùng driver `local` có phạm vi lưu trữ gắn với Engine/host đó. Trên hai Engine khác nhau:

```text
Host A: project_data  -> /var/lib/docker/volumes/... trên Host A
Host B: project_data  -> /var/lib/docker/volumes/... trên Host B
```

Hai volume **cùng tên chữ** không nhất thiết dùng chung dữ liệu vật lý. Khi dùng plugin NFS, CIFS hoặc hệ thống storage phân tán, hai host **có thể** nhìn cùng backend, nhưng khả năng mount/ghi/khóa/durability phải được bảo đảm bởi sản phẩm storage và ứng dụng.

### 11.1. Ba tầng bảo đảm cần tách

| Câu hỏi | Ai chịu trách nhiệm? |
| --- | --- |
| Container có mount được nguồn dữ liệu không? | Docker Engine, volume driver, filesystem, credentials |
| Các host/container có nhìn cùng byte dữ liệu không? | Storage topology, driver, coherence/cache semantics |
| Nhiều tiến trình ghi đồng thời có cho kết quả đúng không? | Application concurrency model, transaction/locking và backend semantics |

Một câu trả lời “mount được” **không** trả lời hai câu sau.

**Đừng tự gán các access mode như `ReadWriteMany`/`ReadWriteOnce` cho Compose volume rồi cho rằng Compose sẽ kiểm tra chúng.** Những khái niệm quen thuộc ở một số orchestrator/storage API không tự động trở thành bảo đảm của `volumes:` trong Compose. Cần đọc tài liệu chính thức của driver/orchestrator đang dùng.

### 11.2. Fencing quan trọng khi có leader cũ

Giả sử hai service dùng distributed lock với thời hạn lease để đảm bảo chỉ một writer đang hoạt động. Writer A lấy lock, tạm dừng lâu; lease hết hạn và writer B lấy lock. Nếu writer A tỉnh lại và **vẫn ghi**, dữ liệu có thể hỏng dù “tại một thời điểm” chỉ có một lease hợp lệ.

Hệ thống cần khả năng từ chối lệnh ghi của **writer cũ** bằng một dạng fencing token/epoch hoặc giao thức điều phối thích hợp. Đây là lý do không nên tự xây HA database bằng một lock file đơn giản trên shared NFS volume.

## 12. Kiểm thử concurrency có phương pháp

Một test chỉ scale lên N rồi thấy container `running` **không chứng minh** dữ liệu đúng. Cần có tiêu chí kiểm tra nội dung sau khi tất cả worker hoàn thành.

### 12.1. Ma trận test đề xuất

| Kịch bản | Cách tạo điều kiện | Điều kiểm tra |
| --- | --- | --- |
| 1 writer | `--scale writer=1`, bỏ barrier 2 writer hoặc dùng chế độ phù hợp | Baseline không có cạnh tranh |
| 2 writer đọc chung giá trị cũ | Lab `unsafe` có barrier | Có thể mất cập nhật: cuối 1 thay vì 2 |
| 2 writer có lock hợp tác | Lab `locked` | Cuối 2 nếu cả hai job thành công |
| Một writer không dùng lock | Trộn writer có lock và writer bỏ lock (trong lab riêng) | Advisory locking không bảo vệ người không tuân thủ |
| Reader đọc khi writer đang ghi | Writer ghi tệp lớn không atomic publish | Có thể thấy dữ liệu dở dang |
| Recreate một replica | Giữ source volume, recreate container | Data source còn, cần tránh ghi trùng khi job retry |
| Đổi project name | Dùng project mới với named volume thường | Data khác do volume theo project |
| Host storage hết dung lượng | Môi trường thử nghiệm cô lập, có quota | Ứng dụng có báo lỗi ghi và giữ tính nhất quán không? |
| Replica crash giữa thao tác | Kill tiến trình lab disposable có chủ đích | Recovery, retry, idempotency, lock release |
| Chạy trên volume driver khác | Thử staging với backend thực | Locking, latency, rename, fsync, quota semantics |

**An toàn test:** không thử crash, hết dung lượng, truncate hoặc xóa file trên volume production. Các bài thử phá dữ liệu phải dùng project/volume hoàn toàn disposable và có quyền sở hữu rõ ràng.

### 12.2. Theo dõi cả log lẫn kết quả

Các tín hiệu cần thu:

- Mỗi replica **đã bắt đầu/đã hoàn thành/exit code gì**.
- Bao nhiêu lần thao tác được yêu cầu, bao nhiêu lần thành công thật.
- Giá trị cuối trong nguồn dữ liệu và invariant của nghiệp vụ.
- Thời gian chờ lock, số lần retry và lỗi timeout.
- I/O latency, memory/CPU pressure, log OOM và healthcheck failures.

Với lab, `counter=1` chỉ có ý nghĩa sau khi thấy **cả hai writer exit 0**. Với hệ thống thật, một invariant như “số job completed bằng số job acked thành công” có thể còn cần phân tích các trường hợp duplicate/retry.

### 12.3. CI song song cũng cần tách volume theo project

Nếu hai CI job độc lập cùng dùng:

```yaml
volumes:
  test-data:
```

và mỗi job có `docker compose -p ci-job-a`, `docker compose -p ci-job-b`, chúng thường có hai named volume khác nhau do Compose quản lý. Nhưng nếu đổi thành:

```yaml
volumes:
  test-data:
    external: true
    name: shared-test-data
```

thì hai project có thể truy cập một volume ngoài cùng tên và làm hỏng tính độc lập của test. Tương tự, bind mount một thư mục host chung cũng phá tính tách biệt.

**Project name riêng chỉ là bước đầu.** Cần rà soát `external`, `name`, bind host path, published ports và image tags để xác nhận CI không xung đột.

## 13. Chẩn đoán khi scale replica và volume gây lỗi

| Triệu chứng | Nguyên nhân có thể | Cách điều tra / xử lý |
| --- | --- | --- |
| Compose từ chối scale lên 2 | Có `container_name` cố định | Bỏ tên container cố định; dùng service DNS/labels |
| Replica thứ hai lỗi `port is already allocated` | Hai replica publish cùng host port | Bỏ port trên worker/backend, thêm proxy hoặc cổng động |
| Hai writer cùng ghi nhưng counter thấp hơn số lượt | Lost update, thiếu transaction/lock | Reproduce với barrier; dùng DB atomic update hoặc lock phù hợp |
| Tệp JSON đôi lúc rỗng hoặc hỏng | Concurrent truncate/partial write | Một writer hoặc atomic publish + versioning |
| Replica B không thấy file của A | Anonymous volume riêng, sai project/host hoặc mount path | Inspect `.Mounts`, đối chiếu source/target |
| Replica ở host khác không thấy dữ liệu | Named volume `local` nằm trên hai Engine khác nhau | Thiết kế shared backend/driver hoặc dùng data API |
| Volume external được mount nhưng nhiều writer lỗi | Backend không hỗ trợ locking/consistency cần thiết | Kiểm tra tài liệu storage; không suy từ mount success |
| PostgreSQL replica thứ hai không lên | Cùng PGDATA hoặc volume/port xung đột | **Không scale PostgreSQL trên cùng PGDATA** |
| SQLite báo `database is locked` | Writer contention, timeout hoặc filesystem không phù hợp | Kiểm tra transaction/WAL/busy timeout, cân nhắc server DB |
| Redis snapshot/AOF có hành vi lạ | Nhiều Redis instance ghi chung directory | Tách data dir, dùng Redis HA/cluster đúng thiết kế |
| RabbitMQ node ID/data directory xung đột | Scale broker nhưng dùng chung volume | Dùng identity và storage riêng cho từng broker node |
| Dùng `:ro` nhưng reader thấy dữ liệu đổi | Writer khác có mount RW | Read-only mount không cung cấp snapshot |
| File lock hoạt động local nhưng lỗi trên NFS | Lock/coherence semantics khác | Đọc tài liệu driver, test trên backend thực, dùng distributed coordination |
| Tăng replica nhưng throughput không tăng | Tranh chấp lock/disk/DB, CPU throttling | Đo IOPS, lock wait, resource saturation; sharding/single-writer |
| Đổi project name khiến DB “trống” | Tạo volume mới theo project | Kiểm tra volume cũ; không xóa dữ liệu vội |
| `down -v` xóa mất dữ liệu | Named volume thuộc project bị xóa | Backup/restore; không dùng `-v` để debug concurrency |
| `docker compose restart` không đổi mount | Restart không áp dụng định nghĩa container mới | Dùng `docker compose up -d SERVICE` để recreate khi cần |
| Kết quả CI lúc pass lúc fail | Race điều kiện chạy, external/shared host path, test thiếu barrier | Isolate project/volume và thiết kế stress test có invariant |

### 13.1. Trình tự chẩn đoán an toàn

1. **Đúng project chưa?** Kiểm tra `docker compose -p NAME ps -a` và tên project thực tế.
2. **Bao nhiêu replica thật?** Kiểm tra `docker compose ps -a SERVICE`, trạng thái và exit code, không chỉ cấu hình mong muốn.
3. **Mount cùng nguồn nào?** Dùng Docker inspect vào `.Mounts`, phân biệt `Type`, `Name`, `Source`, `Destination` và `RW`.
4. **Bên nào đang ghi?** Tìm tiến trình/application owner, file path, thao tác truncate/rename/delete.
5. **Nguồn dữ liệu có được bảo vệ không?** Có transaction, advisory lock, lease hay optimistic versioning phù hợp?
6. **Backend volume nào?** Driver local, bind, NFS, CIFS, plugin khác; các bảo đảm locking/rename/durability là gì?
7. **Thao tác nào tái hiện lỗi?** Dùng dữ liệu giả và barrier/stress test riêng, không phá volume thật.
8. **Thời gian và tài nguyên?** Xem latency, IOPS, CPU/mem, network, retry và healthcheck.
9. **Sửa theo data model:** quyết định một writer, DB server, queue, sharding hoặc storage được hỗ trợ; không chỉ tăng retries.
10. **Dọn có kiểm soát:** không chạy `docker system prune`/`volume prune` hoặc `down -v` cho dữ liệu chưa kiểm kê.

### 13.2. Các lệnh quan sát có ích

```bash
docker compose config --quiet
docker compose ps -a
docker compose logs --tail=100 writer
docker compose ps -aq writer
docker volume ls
docker stats --no-stream
```

Để xem mount một container cụ thể:

```bash
docker inspect <CONTAINER_ID> \
  --format '{{range .Mounts}}{{println .Type .Name .Source .Destination .RW}}{{end}}'
```

Không dán output Docker inspect/config đầy đủ vào kênh không kiểm soát khi stack có secrets. Metadata và environment có thể chứa dữ liệu nhạy cảm; chỉ chia sẻ phần mount/trạng thái đã được rà soát.

## 14. Checklist thiết kế trước khi scale service ghi dữ liệu

- [ ] Tôi biết service nào là **stateless**, service nào đang sở hữu dữ liệu bền vững.
- [ ] Tôi đã xác định `--scale` tạo nhiều container nhưng **không** tự phân chia volume theo replica.
- [ ] Mount nào cùng source/target và mount nào là anonymous riêng theo container?
- [ ] Nếu dùng named volume, project name và storage driver có đúng như thiết kế không?
- [ ] Nếu dùng external volume/bind, nhiều project/host có vô tình chia sẻ một nguồn không?
- [ ] Tất cả writer có thể ghi **cùng file, manifest, index, DB directory** hay không?
- [ ] Nếu cùng ghi, tôi có transaction/locking/atomic operation với semantics phù hợp không?
- [ ] Nếu dùng `flock`, mọi writer có hợp tác và filesystem thật sự hỗ trợ không?
- [ ] Nếu cần HA multi-host, tôi có cơ chế storage/replication/fencing đúng sản phẩm không?
- [ ] Tôi **không** scale PostgreSQL trên cùng PGDATA hoặc broker Redis/RabbitMQ trên cùng data directory.
- [ ] Các client API/worker sử dụng giao thức DB/queue qua service DNS thay vì mount data directory.
- [ ] Service được scale không khai `container_name` cố định hay host port cố định gây collision.
- [ ] Reader read-only có kế hoạch cập nhật snapshot/version của dữ liệu chung.
- [ ] Dữ liệu log/artifact của replica có đường dẫn riêng hoặc cơ chế thu thập tập trung.
- [ ] Có kiểm thử ít nhất hai writer với invariant rõ và xác nhận **cả hai hoàn thành**.
- [ ] Đã kiểm tra IOPS, tài nguyên CPU/RAM, latency và giới hạn concurrency/replica.
- [ ] Named volumes quan trọng được backup; không dùng `down -v` để sửa lỗi ghi đồng thời.
- [ ] CI có project/volume riêng, không dùng cố ý chung bind path/external volume ngoài mong muốn.
- [ ] Dữ liệu nhạy cảm không nằm trong logs/mount mở rộng hoặc user-supplied code không tin cậy.

## 15. Bài tập tự kiểm tra và đáp án

**Câu 1.** Khi chạy `docker compose up -d --scale worker=3 worker` và service khai `volumes: ["shared:/data"]`, Compose có tạo ba named volume `shared` khác nhau theo replica không?

**Đáp án:** Không. Trên cùng Compose project và Docker Engine, ba replica thường mount **cùng named volume logical source** `shared` vào `/data`. Volume không tự được nhân bản theo replica.

**Câu 2.** Nếu thay bằng `volumes: ["/data"]` thì có tác dụng gì?

**Đáp án:** Docker tạo anonymous volume cho mount `/data` của từng container, nên các replica thường có nguồn dữ liệu riêng. Nó không phù hợp cho dữ liệu chung và không có tên ổn định để tự gắn lại sau `down/up`.

**Câu 3.** Tại sao hai writer cùng `read 0` rồi `write 1` làm kết quả mất một lần tăng?

**Đáp án:** Vì thao tác read-modify-write không nguyên tử và không được tuần tự hóa. Hai writer tính từ cùng snapshot cũ; kết quả cuối là 1 thay vì 2.

**Câu 4.** `read_only: true` cho ba web replica có bảo đảm các web replica đều nhìn một snapshot bất biến không?

**Đáp án:** Không. Nó chỉ cấm ghi từ mount của các reader. Một writer khác có quyền RW vẫn có thể thay nguồn dữ liệu; cần versioning/atomic publish/snapshot theo yêu cầu.

**Câu 5.** External volume có tự cho phép chia sẻ giữa nhiều Docker hosts và nhiều writer không?

**Đáp án:** Không. `external: true` chỉ đổi chính sách cấp phát/vòng đời tài nguyên. Multi-host mount và concurrency phụ thuộc storage driver/backend cùng phần mềm.

**Câu 6.** Vì sao không được scale PostgreSQL lên hai server có chung `pgdata:/var/lib/postgresql/data`?

**Đáp án:** PostgreSQL server cần quản lý độc quyền data directory theo cơ chế nhất quán của database. Hai server mở cùng PGDATA không phải replication/HA và có rủi ro từ chối khởi động hoặc hỏng dữ liệu.

**Câu 7.** Nên scale nhiều API server dùng chung PostgreSQL như thế nào?

**Đáp án:** Các API replica kết nối **qua network tới một DB service** và dùng SQL transaction/atomic updates; không mount PGDATA vào API.

**Câu 8.** Lệnh `docker compose up -d --scale api=2` thất bại dù API không ghi file. Có thể do nguyên nhân nào khác?

**Đáp án:** Có thể do `container_name` cố định hoặc `ports` cùng host published port trên hai replica, ngoài ra còn tài nguyên/health/startup.

**Câu 9.** Trong lab, `counter=1` có chứng minh lost update nếu chỉ một container writer chạy không?

**Đáp án:** Không. Phải xác minh cả hai replica chạy và exit 0, cùng đọc 0 và cùng ghi 1. Kết quả cuối đơn độc chưa đủ.

**Câu 10.** Vì sao trong lab `flock` giúp kết quả cuối là 2?

**Đáp án:** Hai writer đều hợp tác lấy **exclusive lock trên cùng một file lock trong shared volume** và giữ khóa qua cả READ/MODIFY/WRITE, nên thao tác không chồng lấn trên local filesystem hỗ trợ locking.

**Câu 11.** `flock` có làm PostgreSQL HA khi hai server cùng mount PGDATA không?

**Đáp án:** Không. Một khóa ngoài do ta thêm không thay giao thức locking, WAL, recovery và replication của PostgreSQL. Không dùng nó để hợp thức hóa chia sẻ PGDATA.

**Câu 12.** Với RabbitMQ, scale worker consumers có đồng nghĩa phải scale broker cùng shared directory không?

**Đáp án:** Không. Nhiều worker kết nối tới queue qua AMQP; broker clustering/storage là một vấn đề độc lập và không nên xây bằng cách cho nhiều broker cùng ghi một data directory.

**Câu 13.** Vì sao hai CI job có `-p` khác nhau vẫn có thể ghi đè artifact?

**Đáp án:** Nếu cả hai cùng bind mount một host path hoặc cùng external volume, chúng vẫn chia sẻ nguồn dữ liệu ngoài project. Project name không cô lập tài nguyên đó.

**Câu 14.** Việc rename tệp tạm lên `report.json` có giải quyết tất cả xung đột hai writer không?

**Đáp án:** Không. Nó có thể giúp người đọc tránh thấy tệp đang ghi dở trên filesystem phù hợp, nhưng hai writer vẫn có thể overwrite kết quả nhau; cần ownership/versioning/transaction/locking.

**Câu 15.** Với bộ đếm PostgreSQL, nên dùng `SELECT value` rồi `UPDATE value=<giá trị cũ + 1>` không khóa hay `UPDATE ... SET value=value+1`?

**Đáp án:** Thao tác UPDATE trực tiếp trong transaction của DB giúp tránh lost update kiểu đọc ngoài transaction rồi ghi từ snapshot cũ. Cần xử lý lỗi giao dịch và retry đúng mức isolation.

**Câu 16.** Khi tăng từ 2 lên 10 replica mà mọi thao tác ghi đều chờ một file lock, throughput ghi có chắc tăng không?

**Đáp án:** Không. Lock có thể trở thành bottleneck, còn 10 replica tăng CPU/memory/I/O overhead. Cần đo và cân nhắc sharding hoặc database/queue theo workload.

**Câu 17.** Named volume driver local có tự đồng bộ dữ liệu qua hai Docker hosts vì cùng tên không?

**Đáp án:** Không. Tên giống nhau trên hai Engine không có nghĩa chung backend; phải có storage topology phù hợp hoặc chuyển qua service/data API.

**Câu 18.** Vì sao `docker compose down -v` là cách xử lý sai khi nghi race condition trong dữ liệu?

**Đáp án:** Lệnh này có thể xóa named volumes, gây mất dữ liệu mà chưa sửa logic concurrency. Cần điều tra mount và bảo vệ thao tác ghi, backup trước khi thay đổi.

## 16. Tổng kết

- **Scale nhân container, không tự nhân hay phân hoạch named volume.** Nếu một service khai cùng source `shared:/data`, các replica trong một project/Engine có thể cùng nhìn và cùng ghi một filesystem.
- **Named volume, bind mount và external volume** đều có thể là **nguồn dữ liệu chung**; anonymous volume thường riêng theo container. Chúng khác vòng đời và cách định danh, **không tự có transaction**.
- **Nhiều mount RW không đồng nghĩa nhiều writer an toàn.** Lỗi lost update, truncate, thay metadata và xung đột lock vẫn do ứng dụng phải giải quyết.
- **Read-only mount** hạn chế quyền ghi của một container, nhưng không tạo snapshot nhất quán nếu writer khác đang thay đổi nguồn.
- **File lock chỉ có giá trị khi tất cả writer hợp tác và backend hỗ trợ.** Không tự suy `flock` local có thể làm khóa phân tán/multi-host.
- **Không cho nhiều PostgreSQL/Redis/RabbitMQ servers ghi cùng data directory.** Scale client/worker qua giao thức dịch vụ; thiết kế database/broker HA đúng sản phẩm.
- **Ưu tiên một owner ghi, database transaction, optimistic versioning hoặc queue** khi dữ liệu là state nghiệp vụ. Phân tách output theo job/replica khi chỉ cần artifact.
- **Đánh giá cả cổng, container_name và tổng tải tài nguyên khi scale**, ngoài rủi ro volume.
- **Kiểm thử phải đo invariant và xác minh mọi replica hoàn thành**, không chỉ thấy container running hoặc một giá trị cuối.
- **Không dùng `down -v` để xử lý race condition.** Named volume chứa dữ liệu cần giữ phải có backup/restore và quyền sở hữu rõ ràng.

### Tài liệu chính thức để tham khảo

- [Docker Docs — Volumes](https://docs.docker.com/engine/storage/volumes/)
- [Docker Docs — Compose services: volumes](https://docs.docker.com/reference/compose-file/services/#volumes)
- [Docker Docs — Compose file: Volumes top-level element](https://docs.docker.com/reference/compose-file/volumes/)
- [Docker Docs — docker compose up, including --scale](https://docs.docker.com/reference/cli/docker/compose/up/)
- [Docker Docs — docker compose down](https://docs.docker.com/reference/cli/docker/compose/down/)
- [Docker Docs — Compose networking](https://docs.docker.com/compose/how-tos/networking/)
- [Docker Docs — Compose services: container_name](https://docs.docker.com/reference/compose-file/services/#container_name)
- [Docker Docs — Compose resource constraints](https://docs.docker.com/reference/compose-file/services/#mem_limit)
- [PostgreSQL — High Availability, Load Balancing, and Replication](https://www.postgresql.org/docs/current/high-availability.html)
- [SQLite — Write-Ahead Logging](https://www.sqlite.org/wal.html)
- [Redis — Documentation](https://redis.io/docs/latest/)
- [RabbitMQ — Clustering](https://www.rabbitmq.com/docs/clustering)

Khi đánh giá một kế hoạch scale, đừng chỉ hỏi **“có tạo được N replica không?”**. Hãy hỏi **“mỗi replica đọc/ghi ở đâu, dữ liệu nào là nguồn sự thật, ai sở hữu quyền cập nhật và cơ chế nào bảo đảm các cập nhật đồng thời không xung đột?”**. Docker Compose cung cấp công cụ tái tạo môi trường để thử những giả định đó; tính đúng đắn khi nhiều writer cùng ghi vẫn phải đến từ mô hình dữ liệu, filesystem/storage backend và giao thức ứng dụng được thiết kế phù hợp.
