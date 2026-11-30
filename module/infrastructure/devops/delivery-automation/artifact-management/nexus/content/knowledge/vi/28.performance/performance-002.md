# Phân biệt nghẽn CPU, bộ nhớ, cơ sở dữ liệu và lưu trữ

## 1. Mục tiêu và phạm vi

Khi Nexus Repository chậm, tăng CPU hoặc cấp thêm RAM ngay lập tức thường không giải quyết được nguyên nhân. Một request tải artifact có thể bị chậm do CPU xử lý metadata, JVM garbage collection, PostgreSQL query, ổ đĩa/blob store, object storage hoặc mạng giữa các thành phần. Nếu chẩn đoán sai, việc tăng tài nguyên có thể làm chi phí tăng mà throughput không cải thiện.

Bài học thuộc chương **Hiệu năng**, tập trung **phân biệt nghẽn CPU, bộ nhớ, cơ sở dữ liệu và lưu trữ**. Nội dung hướng dẫn xây baseline, dùng metrics của Nexus và hệ điều hành, đọc dấu hiệu CPU/heap/GC/database/disk/network, liên kết latency với workload, tìm bottleneck theo từng request path và tối ưu có kiểm chứng.

Sau bài học, bạn có thể:

1. Phân biệt CPU saturation với I/O wait và request thread saturation.
2. Nhận diện heap pressure, GC pause, native memory pressure và host memory exhaustion.
3. Phân biệt database latency/connection contention với vấn đề ở Nexus application.
4. Nhận diện blob store, disk IOPS/latency, object storage và network là nút thắt.
5. Dùng Nexus metrics endpoint, Usage Center, Status Checks và công cụ hạ tầng đúng mục đích.
6. Phân loại chậm ở upload, download, search, browse và background tasks.
7. Thực hiện thay đổi nhỏ, đo trước/sau và rollback khi kết quả xấu.
8. Xác định lúc cần scale phần cứng, tách workload hoặc nâng cấp deployment profile.

> **Phạm vi:** hướng dẫn cho Nexus Repository 3 self-hosted và các nguyên tắc quan sát áp dụng cho deployment có PostgreSQL, filesystem hoặc cloud blob store. Nexus Cloud có chỉ số và giới hạn vận hành riêng; không áp dụng trực tiếp cấu hình OS/JVM của self-hosted.

## 2. Mô hình đường đi của request

Một request repository thường đi qua reverse proxy/network, web container, ứng dụng Nexus, database metadata và blob store. Không phải request nào cũng dùng tất cả thành phần ở cùng mức độ.

~~~mermaid
flowchart LR
    C["Maven / npm / Docker / Browser"] --> P["Proxy / Load Balancer"]
    P --> J["Nexus HTTP / Jetty"]
    J --> A["Nexus application"]
    A --> D["PostgreSQL / H2"]
    A --> B["Blob store"]
    B --> S["Disk / NAS / Object storage"]
    A --> U["Remote upstream"]
    U --> N["Network / DNS / TLS"]
~~~

| Workload | Thành phần thường nổi bật |
|---|---|
| Download artifact đã cache | Network, blob store read, proxy, client bandwidth |
| Proxy fetch lần đầu | DNS/TLS, outbound network, upstream, database metadata, blob write |
| Maven/npm search | Database/index, CPU, heap và serialization |
| Upload artifact lớn | Client network, proxy buffering, blob write, database metadata |
| Docker pull nhiều layer | Network, blob store throughput, file/object concurrency |
| Cleanup/compact/index task | Database, blob store, disk I/O, CPU và heap |

Đường đi này giúp đặt câu hỏi đúng: latency xuất hiện ở hop nào, và tài nguyên nào tăng đồng thời với latency?

## 3. Đo baseline trước khi tối ưu

Không kết luận từ một lần kiểm tra hoặc biểu đồ CPU tại một thời điểm. Chọn cửa sổ bình thường và cửa sổ peak có workload tương đồng.

### 3.1. Xác định workload

Ghi lại requests/second, số client đồng thời và giờ cao điểm; tỷ lệ GET/HEAD so với PUT/POST; kích thước artifact trung bình, p95 và lớn nhất; tỷ lệ cache hit/miss của Proxy repository; số component, asset, repository và blob store; tỷ lệ Search/Browse/UI/API so với download/upload; background task đang chạy; top repositories và top formats theo request/bytes.

Phân loại theo format vì Maven metadata/search, npm metadata, Docker manifest/layer và raw file có profile I/O khác nhau.

### 3.2. Bộ chỉ số tối thiểu

| Lớp | Chỉ số | Câu hỏi |
|---|---|---|
| Service | Request rate, p50/p95/p99 latency, status 4xx/5xx | Người dùng đang chậm ở đâu? |
| CPU | Process CPU, system CPU, run queue, CPU throttling | Có hết năng lực xử lý không? |
| Memory | JVM heap used/committed, GC pause, process RSS, swap | Có áp lực heap hoặc host memory? |
| Database | Query latency, active/idle connections, locks, transaction retries | Metadata có phản hồi kịp không? |
| Storage | Read/write latency, IOPS, throughput, queue depth, free space | Blob/data directory có bị chờ I/O? |
| Network | RTT, retransmits, throughput, DNS/TLS/connect time | Có chậm giữa các node/hop? |
| Nexus tasks | Task duration, failures, overlap với peak | Background job có tranh tài nguyên? |

Đo theo cùng timestamp và timezone để liên kết log Nexus, reverse proxy, database và OS metrics. Dùng p95/p99 và phân vị theo repository/operation; average có thể che giấu một nhóm request chậm.

### 3.3. Baseline worksheet

| Hạng mục | Normal window | Peak window | Cảnh báo nội bộ |
|---|---:|---:|---:|
| Requests/sec | Ghi nhận | Ghi nhận | Theo workload |
| p95 download latency | Ghi nhận | Ghi nhận | Theo SLA |
| p95 search latency | Ghi nhận | Ghi nhận | Theo SLA |
| Process CPU | Ghi nhận | Ghi nhận | Không chỉ nhìn CPU trung bình |
| JVM heap after GC | Ghi nhận | Ghi nhận | Không tăng dần liên tục |
| GC pause p95 | Ghi nhận | Ghi nhận | Theo GC/SLO |
| DB query p95 | Ghi nhận | Ghi nhận | Theo DB SLO |
| Disk read/write latency | Ghi nhận | Ghi nhận | Theo storage SLA |
| Disk free space | Ghi nhận | Ghi nhận | Không chạm critical reserve |
| Blob throughput | Ghi nhận | Ghi nhận | So với capacity |

Điền bằng dữ liệu thật của deployment. Không có một ngưỡng CPU, heap hoặc disk latency duy nhất phù hợp mọi Nexus instance.

## 4. Phân biệt bốn nhóm bottleneck

### 4.1. Cây quyết định ban đầu

~~~mermaid
flowchart TD
    A["Latency p95/p99 tăng"] --> B{"CPU process bị bão hòa?"}
    B -->|Có| C["CPU hot path, GC, compression, indexing, thread contention"]
    B -->|Không| D{"GC pause / heap pressure tăng?"}
    D -->|Có| E["Heap, allocation, memory pressure"]
    D -->|Không| F{"DB query / connection latency tăng?"}
    F -->|Có| G["PostgreSQL, locks, pool, network DB"]
    F -->|Không| H{"Disk/blob/network latency tăng?"}
    H -->|Có| I["Storage, object store, network, I/O queue"]
    H -->|Không| J["Proxy, client, upstream, thread pool, DNS/TLS, task contention"]
~~~

Cây này chỉ để khoanh vùng. Một workload có thể đồng thời nghẽn database và storage, hoặc GC pause làm CPU tăng. Phải đối chiếu nhiều chỉ số và log trước khi đổi cấu hình.

### 4.2. Bảng nhận dạng nhanh

| Dấu hiệu | CPU | Memory/JVM | Database | Storage/I/O |
|---|---|---|---|---|
| CPU process | Cao kéo dài | Có thể spike khi GC | Có thể thấp | Có thể thấp dù latency cao |
| Heap sau GC | Có thể ổn | Cao dần hoặc sát max | Có thể ổn | Có thể ổn |
| GC pause | Bình thường hoặc tăng do CPU | Tăng rõ, Full GC | Không phải nguyên nhân trực tiếp | Có thể kéo dài do I/O |
| DB query latency | Có thể tăng do CPU host | Có thể tăng khi GC pause | Tăng rõ | Tăng nếu DB data disk nghẽn |
| Disk await/queue | Có thể bình thường | Swap có thể tăng I/O | DB storage có thể cao | Tăng rõ |
| Network | Bình thường nếu CPU thuần | Bình thường nếu memory thuần | Có thể tăng tới DB | Có thể retransmit/RTT cao |
| Kiểu request | Search/index/serialization | Nhiều object/metadata lớn | Search/browse/write metadata | Upload/download/large blobs |

## 5. Chẩn đoán nghẽn CPU

### 5.1. Triệu chứng

- CPU process Nexus cao trong khi latency tăng.
- Run queue dài, CPU idle thấp và không có tương ứng disk I/O wait.
- Nhiều request đồng thời làm throughput không tăng thêm.
- Search, metadata processing, checksum, compression, indexing hoặc task cụ thể tiêu tốn CPU.
- Một hoặc vài core full trong khi các core khác rảnh có thể cho thấy hot thread/lock contention.

CPU cao không tự chứng minh Nexus cần thêm vCPU. GC, lock contention, thread count quá lớn, retry loop hoặc upstream response parsing cũng có thể tạo CPU pressure.

### 5.2. Thu thập bằng chứng

Trên Linux, các lệnh tham khảo:

~~~bash
top -H -p "$(pgrep -f org.sonatype.nexus.karaf.NexusMain | head -1)"
pidstat -u -r -d -p ALL 1
vmstat 1
mpstat -P ALL 1
~~~

Lệnh process match phụ thuộc cách start Nexus; xác định PID thực tế trước khi dùng. Windows Server có thể dùng Performance Monitor/Process Explorer và counters tương ứng.

Kiểm tra CPU user/system/steal/iowait, run queue/context switches, CPU theo thread/process, CPU throttling trong container/Kubernetes, request type và task tại thời điểm CPU tăng.

### 5.3. Hướng xử lý

1. Xác định request/task tạo CPU thay vì tăng vCPU ngay.
2. Giảm concurrency hoặc schedule heavy tasks ngoài peak.
3. Kiểm tra retry loop, search rộng, metadata-heavy workload và client polling quá dày.
4. Kiểm tra JVM/GC logs nếu CPU spike trùng GC.
5. Kiểm tra thread contention trước khi thay thread pool.
6. Scale CPU hoặc số node theo reference architecture khi CPU thực sự là bottleneck.

**Không tăng Jetty thread pool như giải pháp mặc định.** Nhiều thread hơn có thể làm nhiều request cùng tranh database, blob store và heap, khiến tổng tải nặng hơn. Sonatype khuyến nghị thận trọng vì mỗi thread request đồng thời có thể tăng workload bên trong Nexus Repository.

## 6. Chẩn đoán nghẽn bộ nhớ

### 6.1. Phân biệt heap, native memory và host RAM

Nexus chạy trên JVM, nhưng heap chỉ là một phần memory footprint:

- **JVM heap:** object ứng dụng, metadata/cache; được GC quản lý.
- **Metaspace/code cache:** class metadata và compiled code.
- **Direct/native buffers:** network, NIO và thư viện native.
- **Thread stacks:** mỗi thread chiếm vùng stack riêng.
- **Process RSS:** tổng bộ nhớ resident của process.
- **OS cache/buffers:** cache filesystem giúp I/O.

Heap còn trống không có nghĩa host còn đủ RAM. Ngược lại, heap gần max có thể vẫn bình thường nếu GC thu hồi ổn định và latency đáp ứng SLA.

### 6.2. Triệu chứng heap pressure

- Heap used liên tục tăng và không giảm sau GC.
- Old generation tăng qua từng chu kỳ.
- GC pause dài hoặc Full GC lặp lại.
- Allocation rate cao và throughput giảm.
- OutOfMemoryError hoặc process bị OOM killer dừng.
- Search/index/cleanup hoặc request burst tạo object lớn.

### 6.3. Triệu chứng host memory pressure

- Process RSS và tổng RAM gần giới hạn.
- Swap-in/swap-out hoặc major page faults tăng.
- Kernel/container OOM event.
- Direct buffer/native allocation thất bại dù heap chưa đầy.
- Disk I/O tăng vì swap; latency Nexus tăng theo.

### 6.4. Quan sát JVM và cấu hình heap

Thu thập GC log theo cấu hình/runtime được Nexus hỗ trợ; kiểm tra heap used/committed/max, pause duration, allocation rate, Full GC count và post-GC occupancy. Có thể dùng jcmd/JFR khi được hỗ trợ và có quy trình bảo mật phù hợp.

Tài liệu Sonatype hiện hành khuyến nghị:

- Xms và Xmx nên được đặt bằng nhau.
- Không tăng heap vượt khuyến nghị của deployment profile.
- Nếu heap vượt 8 GiB, cần đủ RAM cho phần còn lại và G1GC phải được bật theo guidance.
- Nexus cần RAM cho native memory, thread stack, OS và filesystem cache ngoài heap.
- Ở mức tổng quan, Sonatype khuyến nghị phân bổ tối đa khoảng hai phần ba RAM khả dụng cho Nexus và giữ khoảng một phần ba cho system process/buffers.

Đây là guidance sizing, không phải công thức thay cho profile/architecture. Không tăng heap chỉ để giảm GC frequency nếu host RAM không đủ. Heap quá lớn có thể kéo dài Full GC và lấy mất page cache mà blob storage cần.

Không tạo heap dump khi production thiếu disk hoặc tải cao nếu chưa dự tính dung lượng và impact; dump có thể rất lớn.

## 7. Chẩn đoán nghẽn cơ sở dữ liệu

Nexus lưu metadata/component state trong database; request có thể chậm dù CPU Nexus không cao khi query chờ database, lock hoặc connection. Database latency cũng có thể bị ảnh hưởng bởi storage của chính database.

### 7.1. Triệu chứng

- p95/p99 của search, browse, list components hoặc upload metadata tăng.
- Nexus request threads chờ database nhưng CPU process không bão hòa.
- Connection count sát limit hoặc connection acquire time tăng.
- PostgreSQL query chậm, lock wait hoặc deadlock.
- Transaction retries/status check cảnh báo tăng.
- Nexus node và database ở xa nhau, RTT biến động.

### 7.2. Chỉ số PostgreSQL

Theo dõi active/idle connections và pool saturation; query latency, slow queries và query rate; lock wait, deadlocks và long-running transactions; transaction commits/rollbacks/retries; buffer cache hit, disk read/write và WAL/checkpoint behavior; CPU/RAM/storage latency của DB host; network RTT từ Nexus tới PostgreSQL.

Khi cần query sâu, dùng pg_stat_activity, pg_stat_database, pg_stat_statements nếu extension được bật và quyền DBA cho phép. Không chạy truy vấn phân tích nặng trên database production khi đang sự cố nếu chưa đánh giá impact.

### 7.3. H2 hay PostgreSQL?

Sonatype hiện khuyến nghị external PostgreSQL cho deployment production cần concurrency/scale. H2 embedded có giới hạn use case; tài liệu system requirements hiện nêu H2 hỗ trợ tới 200.000 requests/ngày hoặc 100.000 components, và container deployment không được hỗ trợ trên H2. Với HA, cần external PostgreSQL; không dùng embedded database.

Nếu workload vượt scope H2, việc chỉnh heap hoặc CPU không giải quyết được vấn đề kiến trúc database. Đánh giá migration sang PostgreSQL theo đúng migration guide và support matrix.

### 7.4. Database network và placement

Sonatype khuyến nghị kết nối độ trễ thấp giữa Nexus và PostgreSQL; nếu dùng cloud database, node Nexus nên nằm cùng region. RTT cao làm tăng thời gian của thao tác phụ thuộc metadata.

Kiểm tra DNS, packet loss, TLS, connection setup và firewall. Đừng chỉ đo ping; đo thời gian kết nối/query thực tế trong workload.

### 7.5. Hướng xử lý

1. Xác nhận database latency tăng cùng request latency.
2. Xác định slow query, lock hoặc connection saturation.
3. Kiểm tra database storage, CPU và pool trước khi tăng pool size.
4. Rà soát search/filter rộng và scheduled tasks gây spike.
5. Đưa DB gần Nexus hơn nếu network latency là nguyên nhân.
6. Tối ưu database theo hướng dẫn version và DBA review.
7. Chọn PostgreSQL/external DB khi quy mô hoặc concurrency vượt giới hạn deployment hiện tại.

## 8. Chẩn đoán nghẽn lưu trữ và I/O

### 8.1. Hai nhóm storage của Nexus

Nexus cần lưu dữ liệu ứng dụng/database và blob content. Blob store chứa file artifact cùng metadata/hash/index liên quan; Nexus đổi tên/obfuscate nội dung blob. Không tự di chuyển, rename, xóa hoặc sửa file bên trong blob store bằng filesystem tool.

| Storage | Vai trò | Đặc điểm hiệu năng |
|---|---|---|
| Application/data + DB storage | Database, metadata, cấu hình và runtime data | Cần latency thấp và phản hồi ổn định |
| Blob store | JAR, layer, package, raw assets | Cần throughput và capacity cao |
| Object storage | S3 hoặc S3-compatible backend | Phụ thuộc network, request latency, multipart/chunk behavior |

### 8.2. Dấu hiệu storage bottleneck

- CPU Nexus không cao nhưng request download/upload chậm.
- Disk await/latency, queue depth hoặc I/O wait tăng.
- Throughput đạt trần của volume/NAS/object store.
- Storage free space thấp hoặc I/O error.
- Database query latency tăng cùng lúc disk data volume chậm.
- Docker pull/download lớn chậm hơn metadata/search.

### 8.3. Linux storage diagnostics

~~~bash
iostat -xz 1
pidstat -d -p ALL 1
df -h
df -i
lsblk
~~~

Đọc await/r_await/w_await là thời gian hoàn thành I/O; aqu-sz là queue trung bình; throughput và IOPS so với provisioned capacity; filesystem free space và inode. %util không đơn độc chứng minh storage hiện đại/RAID đã đạt trần.

Trên Windows, dùng Performance Monitor counters như Disk sec/Read, Disk sec/Write, Current Disk Queue Length và throughput. Trên cloud, kiểm tra volume IOPS/throughput limit, burst balance, throttling và storage service latency.

### 8.4. Blob store và object storage

Sonatype khuyến nghị blob store đặt ở vị trí có độ trễ thấp. Tài liệu Storage Planning ghi object storage có thể chậm hơn filesystem blob store tới khoảng ba lần trong một số workload; cloud object store nên ở cùng region với Nexus vì network speed/latency ảnh hưởng mạnh.

Đây là cảnh báo để benchmark trên workload thật, không phải cam kết mọi object store đều chậm đúng ba lần. Đo GET/HEAD/PUT latency theo kích thước blob, request rate và concurrency, multipart/chunk behavior, network RTT/retransmit/throughput và object-store throttling/429/5xx.

Blob store group có thể trải trên nhiều storage location; kiểm tra member chậm/unreachable và tác động lên group. Nhiều blob store có thể làm query, cleanup và indexing task tốn thêm công việc; tránh tạo số lượng lớn không có lý do.

### 8.5. Dung lượng thấp cũng là sự cố hiệu năng

Sonatype system requirements yêu cầu duy trì ít nhất 4 GB disk free; dưới mức này database có thể chuyển read-only. Theo dõi dung lượng data directory, DB volume, temp/work directory và blob store riêng.

Tăng volume hoặc cleanup phải theo kế hoạch retention/backup. Không xóa trực tiếp blob files để giải phóng disk.

## 9. Chẩn đoán nghẽn network và upstream

Nhiều lỗi bị hiểu nhầm là CPU hoặc storage:

- Reverse proxy buffering hoặc body-size limit ảnh hưởng upload.
- DNS lookup, TLS handshake hoặc certificate validation làm tăng connect time.
- Network RTT giữa Nexus và PostgreSQL/object store tăng.
- Packet loss/retransmissions làm download throughput giảm.
- Proxy repository chờ upstream Maven/npm/container registry.
- Client giới hạn concurrency hoặc tốc độ download.

So sánh cùng một artifact qua network nội bộ và public path; dùng proxy access log để phân rã request duration nếu log format có upstream timing. Kiểm tra connect time, time-to-first-byte và total response time.

Proxy repository chậm chỉ khi cache miss có thể do upstream chứ không phải blob store. Hosted download chậm trong giờ peak có thể là blob store/network egress.

## 10. Metrics của Nexus và giới hạn của Status API

### 10.1. Metrics endpoint

Sonatype cho phép xem telemetry/metrics qua endpoint yêu cầu authentication và privilege nexus:metrics:read:

~~~text
Nexus Repository 3.81.0 trở lên:
GET /service/rest/metrics/data

Trước 3.81.0:
GET /service/metrics/data
~~~

Metrics cũng có thể có trong metrics.json của Support ZIP. Chỉ cấp privilege metrics cho monitoring principal; bảo vệ endpoint khỏi public access và không đưa dump metrics/support data ra nơi công khai nếu có metadata nội bộ.

### 10.2. Usage Center

Usage Center cung cấp thông tin scale như component count và request metrics, phụ thuộc edition. Hầu hết metric cập nhật trong vòng một giờ; monthly request cập nhật mỗi ngày. Đây không phải dashboard latency realtime.

Community Edition có hard limits theo tài liệu hiện hành: 40.000 components hoặc 100.000 requests/day; vượt giới hạn có thể chặn add component tới khi usage trở lại dưới giới hạn. Pro có cách hiển thị usage khác. Luôn kiểm tra edition/license hiện tại.

### 10.3. Status API không phải hardware health check

~~~text
GET /service/rest/v1/status
GET /service/rest/v1/status/writable
~~~

Endpoint status xác minh server đáp ứng read request; writable xác minh read và write request hoặc instance không ở read-only mode.

Hai endpoint này chỉ phản ánh trạng thái nội bộ Nexus, không xác thực phần cứng, external database hoặc disk access. Phải dùng monitoring riêng cho PostgreSQL, filesystem, network, object store, CPU, RAM và cloud volume. HTTP 200 ở status không chứng minh toàn bộ đường đi upload/download khỏe mạnh.

## 11. Chẩn đoán theo loại request

| Triệu chứng | Kiểm tra trước | Bottleneck có thể |
|---|---|---|
| Search chậm, download nhanh | DB query/locks, heap, indexing, filter breadth | Database/CPU/memory |
| Download Hosted chậm | Blob read latency, network egress, proxy timing | Blob store/network |
| Proxy cache miss chậm, cache hit nhanh | DNS/TLS/upstream RTT, remote registry latency | Upstream/network |
| Upload lớn chậm | Request buffering, proxy timeout, blob write, DB metadata | Network/storage |
| Docker pull chậm theo layer | Blob read, object store concurrency, network | Storage/network |
| UI chậm nhưng repository download ổn | Browser path, UI APIs, DB search, CPU | Application/database |
| Mọi request chậm theo đợt | GC pauses, DB, storage queue, scheduled tasks | Shared resource |
| Background cleanup kéo dài | Blob store count, DB, I/O, concurrent tasks | Storage/database |

Đối chiếu cùng request ID/timestamp giữa reverse proxy, Nexus, PostgreSQL và host metrics. Không chỉ nhìn tổng CPU hoặc tổng RAM rồi gán nguyên nhân cho ứng dụng.

## 12. Quy trình điều tra có kiểm soát

1. **Xác nhận triệu chứng:** ghi start time, user impact, endpoint/format/repository, p50/p95/p99, throughput, error codes và phạm vi node.
2. **Xác định tầng có latency:** tách DNS/connect/TLS, proxy upstream time, Nexus processing, DB query và blob read/write.
3. **So với tài nguyên:** trong cùng cửa sổ, so CPU/run queue, heap/GC/RSS/swap, DB query/locks/connections, disk latency/queue, network RTT/retransmits và task schedule.
4. **Hình thành giả thuyết:** search p99 tăng cùng DB lock wait là nghiêng về DB; download tăng cùng blob disk await là nghiêng về storage; mọi endpoint chậm cùng GC pause là nghiêng về memory; CPU cao trên hot thread với DB/storage ổn là nghiêng về application CPU.
5. **Thay một biến:** chọn thay đổi có thể đảo ngược như giảm task concurrency, đổi schedule, cải thiện DB placement hoặc tăng storage IOPS theo kiến trúc.
6. **Đo lại và rollback:** so p95/p99, throughput, errors, CPU/heap/GC/DB/storage/network cùng workload; hoàn nguyên nếu latency không cải thiện hoặc lớp khác xấu đi.

Không đổi heap, thread pool, database pool và storage cùng lúc.

## 13. Tối ưu theo nhóm bottleneck

| Bottleneck | Hướng xử lý ưu tiên | Tránh |
|---|---|---|
| CPU | Tìm hot operation/thread, giảm công việc không cần thiết, scale theo profile | Tăng thread pool không đo |
| Memory | Đối chiếu heap và RSS, GC, allocation, host RAM; điều chỉnh theo profile | Cấp toàn bộ RAM cho Xmx |
| Database | Slow query/locks/connections, low-latency placement, PostgreSQL sizing | Tăng pool khi DB đã quá tải |
| Storage | Tách DB/data và blob workload theo thiết kế, tăng IOPS/throughput, storage latency thấp | Sửa/xóa blob trực tiếp |
| Object storage | Cùng region, benchmark GET/PUT/HEAD, concurrency và throttling | Cho Nexus và bucket ở region xa |
| Network | Tối ưu route/DNS/TLS/proxy và băng thông | Quy lỗi cho Nexus khi upstream chậm |
| Task contention | Schedule cleanup/compact/index off-peak, tránh overlap | Chạy nhiều maintenance task đồng thời |

## 14. Những thay đổi cần thận trọng

### 14.1. Thread pool

Thread pool lớn hơn không tạo thêm CPU, IOPS hoặc database capacity. Nếu downstream đang nghẽn, tăng concurrent request có thể làm queue sâu hơn, tăng heap và số connection chờ. Chỉ chỉnh thread pool theo hướng dẫn Sonatype/support sau khi có bằng chứng request threads là giới hạn và downstream đủ năng lực.

### 14.2. JVM heap

Heap không phải buffer storage. Tăng Xmx có thể giảm filesystem cache và native headroom. Đọc memory overview, profile sizing và GC logs trước khi đổi. Giữ Xms/Xmx bằng nhau theo khuyến nghị, không vượt sizing profile.

### 14.3. Database connection pool

Tăng connection pool chỉ có ích khi database còn CPU/IO capacity và workload bị giới hạn bởi pool nhỏ. Nếu query chậm do lock hoặc DB storage, thêm connection làm contention nặng hơn.

### 14.4. Blob store và object storage

Không tự đổi blob store path, di chuyển file hoặc sửa metadata bên ngoài Nexus. Dùng tính năng quản trị storage/task được hỗ trợ và tuân migration procedure. Benchmark cùng kích thước blob và concurrency giống workload production.

## 15. Capacity planning và scaling

Sonatype System Requirements đưa sizing theo profile workload, không phải quy tắc chỉ dựa trên số user:

| Profile | Requests/second sustained | Spike tham khảo |
|---|---:|---:|
| XS | 100 | 150–200 |
| S | 500 | 900–1.200 |
| M | 4.000 | 6.000–8.000 |
| L | 8.000 | 12.000–16.000 |
| XL | 15.000 | tới 50.000 |

Các profile có yêu cầu node/vCPU/RAM khác nhau và giả định reference architecture cụ thể. Không ngoại suy các con số thành SLA cho instance tùy biến; tham khảo profile đầy đủ, HA requirements, database và storage trước khi sizing.

Scale out chỉ có ý nghĩa khi bottleneck là app compute/request processing và topology hỗ trợ. Nếu bottleneck là PostgreSQL writer, storage hoặc network tới object store, thêm Nexus node có thể làm downstream tải nặng hơn.

## 16. Bài thực hành: phân loại bốn incident hiệu năng

**Bối cảnh:** Nexus self-hosted có Maven Hosted/Proxy, Docker Hosted, PostgreSQL và S3-compatible blob store. Trong ngày peak, consumer báo search/download/upload không ổn định.

### Tình huống A — CPU

- Nexus process CPU: 95% kéo dài.
- Heap sau GC: ổn định.
- GC pause: thấp.
- DB p95 và disk await: bình thường.
- Search p99 tăng.

Nhiệm vụ: tìm hot thread/request, phân tích search pattern/index/task và chứng minh CPU là giới hạn trước khi scale.

### Tình huống B — Memory

- Xmx sử dụng gần hết sau mỗi GC.
- Old-gen tăng qua thời gian.
- Full GC lặp lại và request latency spike trùng pause.
- Host còn ít RAM, swap-in tăng.

Nhiệm vụ: tách heap pressure khỏi host memory pressure; kiểm tra allocation/GC log, RSS, swap và thread count; đề xuất sizing nằm trong profile.

### Tình huống C — Database

- CPU Nexus 40%.
- Search p99 tăng.
- PostgreSQL active connections gần pool max, lock wait tăng.
- Database disk latency cao.

Nhiệm vụ: xác định slow query/lock/DB I/O, đo network RTT và xây kế hoạch tối ưu database; không tăng pool ngay.

### Tình huống D — Storage

- DB query p95 bình thường.
- Download Docker layer p99 tăng.
- Blob object store GET latency và network RTT tăng.
- CPU/heap Nexus bình thường.

Nhiệm vụ: đo GET/HEAD throughput, object store latency/throttling, network placement và thử workload cùng kích thước blob.

### Kết quả cần nộp

| Bằng chứng | Yêu cầu |
|---|---|
| Baseline | Normal/peak request profile và latency percentiles |
| Metrics | CPU, heap/GC/RSS, PostgreSQL, disk/blob, network |
| Diagnosis | Một bottleneck chính và bằng chứng loại trừ lớp khác |
| Remediation | Thay đổi ưu tiên, rủi ro và rollback |
| Verification | Cùng workload trước/sau, latency và throughput |
| Runbook | Dashboard, alert và owner cho incident tương tự |

**Tiêu chí đạt:** phân loại đúng CPU, memory, database hoặc storage bằng dữ liệu cùng thời điểm; không chỉnh thread/heap/pool theo phỏng đoán; giải thích được bottleneck và chứng minh cải thiện sau thay đổi.

## 17. Checklist vận hành

- [ ] Có baseline normal/peak theo request rate và p95/p99.
- [ ] Đã phân loại latency theo download/upload/search/proxy cache miss.
- [ ] CPU process, run queue, throttling và I/O wait được theo dõi.
- [ ] JVM heap, GC pause, RSS, native memory và swap được theo dõi riêng.
- [ ] Đã kiểm tra PostgreSQL query, connection, locks, retries và storage.
- [ ] DB nằm trong placement low-latency theo kiến trúc.
- [ ] Blob store GET/PUT latency, IOPS, throughput và queue được theo dõi.
- [ ] Object storage cùng region và đã benchmark với workload thật.
- [ ] Filesystem free space còn trên reserve; data/DB/blob volume đo riêng.
- [ ] Đã phân biệt Status API với hardware/database/disk health checks.
- [ ] Metrics endpoint được bảo vệ bằng metrics-read permission.
- [ ] Heavy tasks không overlap peak nếu có thể tránh.
- [ ] Không tăng thread pool, heap hoặc DB pool nếu chưa có bằng chứng.
- [ ] Mỗi thay đổi có baseline, expected result và rollback path.
- [ ] Scale theo profile và xác định bottleneck downstream trước khi scale out.

## 18. Nguồn tham khảo chính thức

1. [Sonatype — System Requirements](https://help.sonatype.com/en/sonatype-nexus-repository-system-requirements.html): CPU/I/O characteristics, sizing profiles, H2/PostgreSQL, RAM và disk reserve.
2. [Sonatype — Nexus Repository Memory Overview](https://help.sonatype.com/en/nexus-repository-memory-overview.html): JVM heap và các loại memory.
3. [Sonatype — Configuring the Runtime Environment](https://help.sonatype.com/en/configuring-the-runtime-environment.html): runtime properties, Jetty threads và storage-related tuning.
4. [Sonatype — Storage Guide](https://help.sonatype.com/en/storage-guide.html): blob store layout, repository association và storage behavior.
5. [Sonatype — Storage Planning](https://help.sonatype.com/en/storage-planning.html): filesystem/object storage placement và latency.
6. [Sonatype — Metrics/Telemetry](https://help.sonatype.com/en/nexus-repository-telemetry.html): metrics endpoint, permission và metrics.json trong Support ZIP.
7. [Sonatype — Status API](https://help.sonatype.com/en/status-api.html): read/writable status endpoints và giới hạn hardware/DB checks.
8. [Sonatype — Status Checks](https://help.sonatype.com/en/status-checks.html): deadlock, scheduler, transaction retries và system checks.
9. [Sonatype — Usage Metrics](https://help.sonatype.com/en/usage-metrics.html): component/request metrics và update cadence.
10. [Sonatype — Usage Center](https://help.sonatype.com/en/usage-center.html): usage limits và deployment scale signals.

**Ghi nhớ:** CPU cao, heap cao, DB chậm và blob I/O chậm tạo ra những dấu hiệu khác nhau. Đo request latency cùng OS/JVM/database/storage/network trong cùng cửa sổ; tách Status API khỏi health của phần cứng và external services. Nexus thường bị giới hạn bởi I/O, PostgreSQL cần kết nối độ trễ thấp, blob store cần storage phù hợp và heap chỉ là một phần RAM của host. Chỉ thay một biến sau khi có giả thuyết, đo lại cùng workload và giữ đường rollback.
