# Theo dõi cơ sở dữ liệu, dung lượng và độ trễ blob store

## 1. Mục tiêu và bối cảnh

Sonatype Nexus Repository là dịch vụ quản lý artifact có trạng thái. Một request tải package có thể đi qua nhiều thành phần: reverse proxy, Nexus application, repository format handler, metadata/database, blob store và network. Vì vậy, khi download chậm hoặc upload thất bại, chỉ nhìn CPU hoặc HTTP status của Nexus thường không đủ để xác định nguyên nhân.

Ba khu vực cần quan sát liên tục:
- **Cơ sở dữ liệu (database):** trạng thái kết nối, pool, truy vấn, lock/wait, transaction, dung lượng và backup.
- **Blob store:** dung lượng đã dùng/còn lại, tốc độ tăng, I/O, lỗi đọc/ghi, thao tác cleanup/compaction và độ trễ truy xuất blob.
- **Độ trễ dịch vụ:** request latency, error rate, task duration, queue/backlog và thời gian hoàn tất các thao tác repository.

Bài này hướng dẫn thiết kế observability cho Nexus Repository, tập trung theo dõi database, dung lượng và độ trễ blob store. Nội dung thuộc module **Sonatype Nexus Repository**: vận hành hosted/proxy/group repositories, Maven, npm, Docker registry, retention, CI/CD, backup và troubleshooting.

**Phạm vi:** Tên metric, endpoint metrics, log field, database engine/driver, task và blob store behavior phụ thuộc Nexus Repository version/edition và cách triển khai. Không giả định có quyền truy cập trực tiếp vào database nội bộ hoặc mọi metric đều được expose mặc định. Ưu tiên metric/API/log được sản phẩm và nền tảng triển khai công bố; xác minh tài liệu của đúng version trước khi cấu hình collector.

## 2. Mô hình quan sát end-to-end

Một thao tác tải artifact có thể đi qua các lớp sau:

```mermaid
flowchart LR
    C["Client / CI"] --> P["Proxy / Load balancer"]
    P --> N["Nexus application"]
    N --> D["Database / metadata"]
    N --> B["Blob store"]
    N --> U["Upstream repository"]
    N --> M["Logs / metrics / audit"]
    D --> O["Observability platform"]
    B --> O
    N --> O
    P --> O
    O --> A["Dashboard / alert / runbook"]
```

Mỗi lớp trả lời một nhóm câu hỏi:
- Proxy: request có tới Nexus không, TLS/route có ổn định không, upstream response chậm bao lâu?
- Nexus: request latency, status code, format, repository và task có bất thường không?
- Database: connection pool còn khả năng phục vụ không, truy vấn/transaction có bị chờ không?
- Blob store: có đủ chỗ ghi không, read/write latency và error rate ra sao?
- Upstream: proxy repository chậm do Nexus hay do remote registry?
- Observability: metric/log có đủ nhãn để liên hệ nhưng không làm lộ credential hoặc tạo cardinality quá lớn không?

Không kết luận database là nguyên nhân chỉ vì request chậm. Cần đối chiếu timestamp, request ID, repository, operation và metric của các lớp.

## 3. Xác định nguồn dữ liệu trước khi dựng dashboard

Dữ liệu quan sát có thể đến từ:
- Metric endpoint hoặc telemetry được Nexus version hỗ trợ.
- Nexus application logs, request/access logs, task logs và audit logs.
- Reverse proxy/load balancer metrics và access logs.
- OS/container/VM metrics: CPU, memory, filesystem, network, disk IOPS.
- Database monitoring do nền tảng/DB service cung cấp.
- Blob store backend metrics, ví dụ object storage service hoặc storage appliance.
- CI/client telemetry để đối chiếu thời gian restore/publish.

| Nguồn | Dữ liệu tiêu biểu | Câu hỏi vận hành |
| --- | --- | --- |
| Nexus | Request rate, status, task duration, repository activity nếu được expose | Nexus xử lý chậm hay lỗi ở operation nào? |
| Database | Connection usage, wait/lock, query latency, transaction, storage | Metadata operation có bị nghẽn? |
| Blob store | Capacity, read/write latency, throughput, error/timeout | Artifact bytes có đọc/ghi kịp? |
| Host/container | CPU, heap/RSS, GC, disk/network | Tài nguyên compute hoặc host có bão hòa? |
| Proxy/LB | Upstream time, TLS, request size, 4xx/5xx | Độ trễ xuất hiện trước hay sau Nexus? |
| CI/client | Resolve/pull/push duration, retries, checksum errors | Người dùng có thực sự bị ảnh hưởng? |

### 3.1. Không giả định metric name cố định

Tên metric và cách bật telemetry thay đổi theo version/edition và deployment. Kiểm tra tài liệu Nexus, endpoint được hỗ trợ và metric thực tế do instance expose. Nếu một metric không có, dùng log/monitoring của database, storage hoặc proxy tương ứng; không tự tạo tên metric giả định rồi cấu hình dashboard.

Không truy vấn hoặc chỉnh sửa bảng database nội bộ bằng SQL tự viết để lấy observability nếu tài liệu không hỗ trợ. Việc đó có thể gây tải, khóa hoặc hỏng metadata. Dùng API, task, log và công cụ monitoring được nhà cung cấp hỗ trợ.

## 4. Theo dõi sức khỏe database

Database lưu metadata cần để Nexus quản lý component, asset, repository và các quan hệ liên quan. Sự cố database có thể biểu hiện thành login/API chậm, browse lâu, upload không hoàn tất, task backlog hoặc lỗi bất thường ở nhiều repository format cùng lúc.

Các nhóm chỉ số cần quan sát:

| Nhóm | Tín hiệu | Ý nghĩa |
| --- | --- | --- |
| Availability | Database reachable, connection failures | Nexus có kết nối DB ổn định không? |
| Connection pool | Active/idle/max connections, waiters, acquire timeout | Pool có cạn hoặc giữ connection quá lâu không? |
| Query latency | p50/p95/p99, slow query count nếu DB tooling cung cấp | Query có chậm bất thường không? |
| Lock/wait | Lock wait time, deadlock, blocked sessions | Transaction có chặn lẫn nhau không? |
| Transaction | Commit/rollback rate, long-running transaction | Có transaction bất thường kéo dài? |
| Storage | DB data/index size, free space, growth | Database có gần hết dung lượng? |
| Health/replication | Replication lag/role/backup status nếu kiến trúc có | HA/backup có đáp ứng? |

Metric cụ thể cần lấy từ DB engine/service và cấu hình mà Nexus deployment thực sự dùng. Không áp thông số của PostgreSQL, OrientDB hoặc database khác một cách máy móc cho mọi version Nexus; xác minh kiến trúc database được hỗ trợ của instance.

### 4.1. Connection pool

Các tín hiệu quan trọng:
- Active connections tiến gần giới hạn cấu hình.
- Waiters tăng và thời gian acquire connection tăng.
- Connection timeout hoặc connection refused.
- Idle connection thấp bất thường trong giờ tải.
- Connection bị giữ lâu trong khi request/task không hoàn tất.

Nếu pool cạn, request Nexus có thể chờ trước khi thực hiện công việc metadata. Nhưng nguyên nhân có thể là query chậm, lock, DB/network outage hoặc pool configuration không phù hợp, không nhất thiết chỉ cần tăng max connections.

Runbook ban đầu:
1. So active/idle/max connections và waiters.
2. Đối chiếu thời điểm với request latency, task duration và DB query wait.
3. Kiểm DB availability, CPU, memory, storage và network.
4. Kiểm transaction/lock/slow query qua công cụ DB được hỗ trợ.
5. Xác định workload gây tăng connection: browse/search, upload, cleanup, repair hoặc backup.
6. Không tăng giới hạn connection trước khi đánh giá khả năng chịu tải DB.
7. Nếu cần thay pool setting, dùng cấu hình được tài liệu Nexus/DB hỗ trợ và thử staging.

### 4.2. Query latency, lock và transaction

Một vài query chậm có thể tăng p99 dù median còn tốt. Quan sát percentile và số lượng request bị ảnh hưởng, không chỉ average. Lock wait/deadlock có thể tạo hiện tượng một nhóm operation chậm trong khi CPU không cao.

Đối chiếu:
- Thời gian request bắt đầu/kết thúc.
- DB query/transaction wait cùng thời điểm.
- Task chạy nền như cleanup, reconciliation hoặc backup.
- Tải tăng đột biến ở search/browse/metadata.
- Thay đổi gần đây về version, index, repository count hoặc workload.

Không kill session hoặc sửa index/schema theo suy đoán. Nếu phải can thiệp DB, làm theo runbook/khuyến nghị nhà cung cấp và có backup/approval.

### 4.3. Database storage và backup

Theo dõi data size, index size nếu có, free disk, growth rate, backup success, backup age và restore test. Database tăng nhanh có thể do component/asset metadata, audit/log retention, task history hoặc workload thay đổi; cần phân tích bằng công cụ được hỗ trợ.

Backup thành công chưa chứng minh có thể phục hồi. Kiểm tra định kỳ:
- Backup job hoàn thành và lưu ở vị trí độc lập.
- Database consistency theo hướng dẫn sản phẩm.
- Backup có tương thích Nexus version và blob store snapshot tương ứng.
- Restore test trong môi trường cô lập đạt.
- RPO/RTO được xác nhận bằng kết quả diễn tập.

Không chỉ backup database riêng lẻ rồi giả định artifact bytes đã được bảo vệ. Metadata và blob storage phải được backup/restore theo quy trình đồng bộ và nhất quán của Nexus.

## 5. Theo dõi dung lượng blob store

Blob store chứa byte của artifact. Một repository có thể trỏ tới blob store riêng hoặc chia sẻ theo kiến trúc. Tăng dung lượng có thể đến từ release mới, snapshot, proxy cache, container layers, package duplicate, metadata/overhead hoặc cleanup chưa reclaim storage.

Nhóm chỉ số:

| Chỉ số | Mục tiêu |
| --- | --- |
| Used bytes | Đã dùng bao nhiêu dung lượng? |
| Free/available bytes | Còn bao nhiêu trước khi chạm quota/full disk? |
| Capacity percentage | Mức lấp đầy so với capacity thực |
| Growth rate | Tốc độ tăng theo ngày/tuần |
| Read/write throughput | Lưu lượng byte đọc/ghi |
| Read/write latency | Độ trễ truy xuất và ghi blob |
| IOPS/queue depth | Áp lực lên storage backend |
| Error/timeout rate | Lỗi read/write, throttling, unavailable |
| Compaction/cleanup status | Tác vụ dọn và reclaim đang ở trạng thái nào? |

Theo dõi từng blob store nếu Nexus có nhiều store. Aggregate toàn hệ thống có thể che khuất một store gần đầy trong khi store khác còn trống.

### 5.1. Capacity percentage và headroom

Tính mức lấp đầy:

```text
capacity_used_percent = used_bytes / total_capacity_bytes * 100
headroom_bytes = total_capacity_bytes - used_bytes
```

Dùng capacity có thể ghi thực tế sau khi trừ reserved/system overhead, không chỉ tổng dung lượng volume danh nghĩa. Nếu backend là object storage, theo dõi quota, request throttling, lifecycle và cost; nếu là block/filesystem, theo dõi free space, inode, latency và I/O saturation.

### 5.2. Growth rate và dự báo

Đo growth theo cửa sổ ổn định:

```text
daily_growth = (used_bytes_today - used_bytes_7_days_ago) / 7
estimated_days_to_full = headroom_bytes / daily_growth
```

Công thức chỉ là ước tính tuyến tính; release cadence, retention và cleanup có thể làm tăng trưởng phi tuyến. Dự báo nên có baseline 30/60/90 ngày, mùa release cao điểm và kịch bản tăng trưởng bất thường.

Ví dụ: blob store có headroom 1.2 TB, tăng trung bình 40 GB/ngày thì thời gian đến đầy theo phép chia thô là khoảng 30 ngày. Đây không phải SLA; cần đặt ngưỡng hành động trước khi còn ít ngày.

### 5.3. Phân tích tăng dung lượng

Kết hợp:
- Repository nào tạo bytes nhiều nhất?
- Format nào tăng nhanh: Docker layers, Maven releases, npm packages, Raw bundles?
- Tăng trưởng là release hợp lệ, proxy cache hay CI artifacts tạm?
- Cleanup policy có chạy và chọn đúng candidate không?
- Blob store có reclaim/compaction sau cleanup không?
- Duplicate package/layer có được deduplicate bởi backend không?
- Có upload lặp lại hoặc retry tạo nhiều version không?

Không kết luận cleanup hỏng chỉ vì filesystem không giảm ngay. Cleanup metadata/content và blob store compaction có thể là các bước khác nhau theo backend/version.

## 6. Theo dõi độ trễ blob store

Blob store là nơi đọc/ghi nội dung artifact. Dù database khỏe, request download vẫn có thể chậm nếu storage backend có latency cao, queue depth lớn, network bottleneck hoặc throttling.

Các tín hiệu nên quan sát:
- Blob read latency p50/p95/p99.
- Blob write latency p50/p95/p99.
- Read/write throughput.
- Operation error/timeout/retry.
- IOPS, queue depth và saturation.
- Object storage request latency/throttling nếu dùng object storage.
- Filesystem latency, free space và inode nếu dùng local storage.
- Network RTT/throughput tới storage backend.

Không phải mọi Nexus version đều expose per-blob latency metric. Có thể cần kết hợp Nexus logs/request time với storage backend telemetry hoặc synthetic download/upload probe.

### 6.1. Đọc và ghi cần baseline riêng

Read path thường chịu ảnh hưởng bởi nhiều client pull đồng thời và cache. Write path thường tăng trong giờ CI publish hoặc Docker push. Đo riêng read/write để nhận biết:
- Download chậm nhưng upload bình thường: xem read backend, cache, network egress.
- Upload chậm nhưng download bình thường: xem write latency, quota, backend throttling và request body.
- Cả hai chậm: xem storage saturation, host/network hoặc backend outage.
- Chỉ một repository/format chậm: xem workload, connector và blob mapping.

### 6.2. Synthetic checks

Có thể dùng một repository test riêng với artifact nhỏ, cố định:
1. Upload một payload có checksum đã biết bằng service account giới hạn.
2. Đo thời gian PUT và HTTP status.
3. Download lại từ endpoint consumer.
4. Tính checksum và xác minh.
5. Lặp theo lịch với tần suất thấp.
6. Dọn artifact probe qua chính sách riêng.

Synthetic probe phải tránh ghi vào release repository và không tạo tải đáng kể. Dùng credential read/write dành riêng, giới hạn path và không để secret trong probe log.

## 7. Độ trễ request và tác động đến người dùng

Database/blob store metrics chỉ có ý nghĩa khi liên hệ với user-facing latency. Theo dõi request rate, response code, request duration percentile, payload size, endpoint/operation, repository và client type nếu telemetry hỗ trợ.

Một dashboard cơ bản:
- Request rate theo phút.
- p50/p95/p99 duration.
- 4xx/5xx rate.
- Upload/download throughput.
- Active connections và task backlog.
- Slow operation theo repository/format.
- Proxy upstream latency nếu repository lấy nội dung từ remote.

Không gắn nhãn metric bằng raw path, package version, user ID hoặc request ID với cardinality không giới hạn. Dùng label có tập giá trị kiểm soát như format, operation, status class và repository name; request ID để trong log/trace.

### 7.1. Repository proxy phụ thuộc upstream

Proxy repository có thêm remote request/cache behavior. Nếu chỉ proxy repository chậm:
- So local cache hit/miss nếu metric/log hỗ trợ.
- So upstream response latency và timeout.
- Kiểm DNS/network/TLS tới remote.
- Kiểm connection pool và concurrent outbound requests.
- Phân biệt lần tải đầu (cache miss) với tải lại từ cache.

Không tăng timeout vô hạn khi upstream chậm; ghi nhận error budget và chính sách fallback phù hợp.

## 8. JVM, host và container capacity

Database và blob store có thể chịu áp lực vì Nexus host/container thiếu tài nguyên. Theo dõi:
- JVM heap used/committed/max và old generation.
- Garbage collection pause/frequency.
- Process RSS và container memory limit/OOM events.
- CPU utilization/load và CPU throttling.
- Disk I/O, filesystem free/inodes.
- Network throughput, retransmits và socket errors.
- Thread/worker saturation nếu telemetry hỗ trợ.
- Container restart, node health và orchestration events.

Heap cao không tự động đồng nghĩa memory leak; quan sát xu hướng sau GC và workload. Tăng heap có thể làm giảm memory dành cho page cache/storage hoặc gây host OOM nếu tổng memory không đủ.

Khi Nexus chạy nhiều node, dashboard cần group theo node/instance và so drift. Một node lỗi có thể bị che bởi aggregate cluster average.

## 9. Task, queue và background workload

Nexus có các task nền như cleanup, repair/reconciliation, backup-related integration hoặc repository maintenance tùy version/edition. Task có thể cạnh tranh DB connection, CPU và blob store I/O với request người dùng.

Theo dõi:
- Task status, start/end time và duration.
- Task failure/retry và error category.
- Số task đang chạy/chờ nếu có.
- Cleanup candidate count và item processed.
- Blob maintenance/compaction duration.
- Task overlap với backup, migration và giờ phát hành.

Lập lịch task nặng tránh giờ peak khi có thể. Không chạy nhiều cleanup/repair/compaction đồng thời nếu tài liệu hoặc tải hệ thống không cho phép. Trước khi disable task lâu dài, đánh giá hậu quả cho storage/health và quy trình backup.

## 10. Dashboard đề xuất

Một dashboard điều hành Nexus có thể chia bốn hàng:

| Panel | Biểu đồ/chỉ số | Dùng để phát hiện |
| --- | --- | --- |
| Service | Request rate, p95/p99, 5xx, throughput | User-facing degradation |
| Database | Connections, waiters, query latency, lock, free space | Metadata bottleneck |
| Blob store | Used/free, growth, read/write latency, error, IOPS | Storage capacity/performance |
| Runtime/tasks | Heap/GC/CPU/RSS, task duration/backlog, restarts | Host saturation/background contention |

Dashboard chi tiết theo repository/format/node giúp khoanh vùng. Dashboard tổng quan nên có đường thời gian thống nhất và annotation cho deploy, cleanup, backup, storage migration, Nexus upgrade, certificate rotation.

### 10.1. Baseline và percentile

Lấy baseline ở giờ thấp điểm, giờ cao điểm, ngày release và thời điểm cleanup. Dùng p95/p99 để tìm tail latency; average có thể che một nhóm request rất chậm. So cùng ngày trong tuần nếu workload có chu kỳ.

Đo cả:
- Nexus request duration.
- DB acquire/query/transaction latency.
- Blob read/write latency.
- Proxy upstream latency.
- Client-side pull/push duration.

Phân rã này giúp xác định thời gian bị tiêu tốn ở đâu, thay vì chỉ nhìn tổng request duration.

## 11. Alerting và SLO vận hành

Alert nên phản ánh tác động và xu hướng, tránh gửi cảnh báo cho mọi dao động ngắn. Ngưỡng phải được xác lập từ baseline và capacity thực tế; các mức dưới đây chỉ là ví dụ khởi điểm để thảo luận.

| Alert | Điều kiện minh họa | Mức độ |
| --- | --- | --- |
| Blob store capacity warning | Used trên 75% hoặc projected days-to-full dưới ngưỡng | Warning |
| Blob store critical | Used trên 90% hoặc không đủ headroom cho release | Critical |
| Database connection saturation | Pool waiters/timeout kéo dài | Critical |
| Database latency | p95 tăng vượt baseline trong nhiều cửa sổ | Warning/Critical theo user impact |
| Blob write failures | Write error/timeout tăng liên tục | Critical |
| Blob read latency | p95/p99 vượt SLO, download lỗi/chậm | Warning/Critical |
| Nexus request errors | 5xx rate vượt error budget | Critical |
| Backup stale/failure | Backup không thành công trong RPO | Critical |
| Cleanup/compaction failure | Task fail hoặc backlog kéo dài | Warning/Critical theo capacity |

### 11.1. Ví dụ Prometheus-style rule

Tên metric bên dưới là placeholder minh họa. Thay bằng metric thật mà exporter/Nexus/DB/storage đang expose; không copy trực tiếp nếu metric không tồn tại.

```yaml
groups:
  - name: nexus-capacity
    rules:
      - alert: NexusBlobStoreCapacityHigh
        expr: nexus_blobstore_used_bytes / nexus_blobstore_capacity_bytes > 0.85
        for: 15m
        labels:
          severity: warning
        annotations:
          summary: "Nexus blob store capacity is high"
          description: "Check growth rate, cleanup candidates and storage headroom."

      - alert: NexusDatabaseConnectionsSaturated
        expr: nexus_db_pool_waiters > 0
        for: 5m
        labels:
          severity: critical
        annotations:
          summary: "Nexus database connection pool is saturated"
          description: "Check query latency, locks and database availability."
```

Quy tắc cần thêm xử lý chia cho zero, metric missing và grouping theo instance/store. Alert metric missing cũng quan trọng: exporter down không được diễn giải là dung lượng bằng zero.

### 11.2. SLO

SLO có thể định nghĩa theo:
- Tỷ lệ request read thành công.
- Tỷ lệ publish/write thành công.
- p95/p99 latency cho từng operation.
- Availability của endpoint repository.
- Backup freshness và khả năng restore được kiểm chứng.

Tách SLO download khỏi upload nếu workload và mức độ ưu tiên khác nhau. Chọn cửa sổ đo và error budget phù hợp với SLA nội bộ; không lấy ví dụ threshold trong bài làm cam kết dịch vụ.

## 12. Correlation và phân tích nguyên nhân gốc

Ví dụ một chuỗi triệu chứng:
1. CI publish Docker image tăng đột biến.
2. Blob write latency và storage queue depth tăng.
3. Nexus request p99 tăng, upload timeout.
4. Retry của CI làm write load tăng thêm.
5. Database connection waiters tăng do metadata commit chờ.
6. Host network/storage saturation xuất hiện.

Không giải quyết bằng cách tăng timeout trên tất cả client. Cần giảm retry amplification, kiểm tra storage capacity/throughput và điều tiết concurrency theo evidence.

Một số mẫu tương quan:

| Dấu hiệu | Hướng điều tra |
| --- | --- |
| DB wait cao, blob latency bình thường | DB query/lock/connection pool |
| Blob read chậm, DB khỏe | Storage read, network egress, backend throttling |
| Blob write và DB latency cùng tăng | Storage saturation, metadata transaction, workload spike |
| Nexus p99 tăng nhưng DB/blob bình thường | JVM/GC, proxy, thread saturation, upstream |
| Proxy format chậm, hosted bình thường | Remote upstream, cache miss, DNS/TLS |
| Một node chậm, node khác bình thường | Node resource/config/network drift |
| Disk tăng nhanh, request ổn định | Retention/cleanup, release cadence, duplicate upload |
| Cleanup thành công, free space không đổi | Blob store maintenance/compaction, shared data |

Dùng timestamp đồng bộ giữa Nexus, DB, proxy và storage. Nếu clock lệch, correlation có thể dẫn tới kết luận sai.

## 13. Capacity planning

Capacity planning không chỉ là dự đoán disk. Xem đồng thời:
- Artifact ingest bytes/day theo format.
- Retention window và tỷ lệ cleanup.
- Blob deduplication/compression nếu backend hỗ trợ.
- Database metadata growth.
- Backup/snapshot overhead.
- Peak concurrent download/upload.
- Storage IOPS, throughput và latency ở giờ cao điểm.
- Network egress và object storage request quota.
- Replication/HA headroom nếu kiến trúc có.

Dự báo tối thiểu theo kịch bản:
- Baseline: growth hiện tại và retention như đang áp dụng.
- Growth: số team/repository/build tăng.
- Peak: release lớn, image nhiều layer hoặc incident kéo theo retry.
- Recovery: dung lượng tạm cần trong restore/compaction/migration.

Thiết kế alert theo projected exhaustion, không chờ filesystem 100%. Duy trì headroom đủ để Nexus còn xử lý metadata, log, temp file và backup/maintenance theo kiến trúc.

### 13.1. Capacity theo repository format

Maven/npm thường tạo nhiều component/version/asset nhỏ; Docker tạo blob/layer lớn và có thể chia sẻ; Raw có file kích thước lớn và path do team quản lý. Theo dõi cả số lượng object và bytes. Một triệu asset nhỏ có thể gây metadata/index pressure khác với một số ít image lớn.

## 14. Troubleshooting theo triệu chứng

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Nexus browse/API chậm trên nhiều repository | DB connection/query/lock | Pool, query latency, wait, DB health |
| Download artifact lớn chậm | Blob read, network egress hoặc proxy | Read latency, throughput, queue, client path |
| Upload Docker/npm timeout | Blob write, quota, body size, concurrent CI | Write latency, backend errors, proxy limits |
| 5xx tăng khi cleanup chạy | Task cạnh tranh DB/storage | Task timeline, DB wait, I/O latency |
| Blob store gần đầy | Ingest cao, retention chưa chạy, compaction pending | Growth, policy candidates, maintenance status |
| Cleanup xong free disk không đổi | Blob maintenance chưa hoàn thành | Blob store type/version, compaction task |
| Database pool timeout | DB unavailable, query chậm hoặc pool sizing | Connection, lock, DB CPU/storage |
| p99 tăng nhưng average ổn | Tail latency ở một operation/node | Percentile per endpoint/node/repository |
| Chỉ proxy repository chậm | Remote upstream/cache miss | Upstream latency, DNS, TLS, network |
| Backup hoàn thành nhưng restore lỗi | Backup metadata/blob không đồng bộ hoặc chưa test | Restore runbook, consistency, version compatibility |
| Một node có RSS/GC cao | Workload skew, memory pressure, config drift | Per-node JVM/host metrics |
| Metric biến mất | Exporter/permission/endpoint/config change | Scrape health và version support |

### 14.1. Runbook database latency

1. Xác định thời điểm, operation, repository và request ID đã redaction.
2. Kiểm p95/p99 request latency theo instance.
3. Kiểm DB connection usage, waiters và timeout.
4. Kiểm query latency, lock/wait và DB health qua công cụ được hỗ trợ.
5. Đối chiếu task đang chạy và deployment/config change.
6. Kiểm CPU, memory, storage và network DB.
7. Xác định query/workload gây tải với DBA/vendor tooling.
8. Không chỉnh schema/index hoặc kill session tùy tiện.
9. Thực hiện mitigation theo runbook đã phê duyệt.
10. Xác nhận request latency và DB wait trở về baseline.

### 14.2. Runbook blob capacity/latency

1. Xác định blob store nào có vấn đề.
2. Kiểm used/free, growth rate và projected days-to-full.
3. Kiểm read/write latency, throughput, IOPS, queue depth, error và throttle.
4. Đối chiếu repository/format tạo tải ở thời điểm đó.
5. Kiểm cleanup policy/task result và candidate count.
6. Kiểm compaction/maintenance status theo blob store backend/version.
7. Kiểm deployment inventory và retention hold trước khi xóa thêm.
8. Tăng capacity hoặc điều tiết ingest theo change process nếu headroom thấp.
9. Test upload/download checksum bằng artifact probe.
10. Ghi incident, root cause và capacity action.

## 15. Tình huống thực hành

**Tình huống A.** Nexus UI và REST API đều chậm, nhưng blob read/write latency bình thường.

**Đáp án:** Kiểm database connection pool, query latency, lock/wait và transaction; đối chiếu task nền và JVM. Blob store chưa có bằng chứng là bottleneck.

**Tình huống B.** Download JAR nhỏ nhanh, Docker image lớn chậm.

**Đáp án:** So read throughput, blob latency, queue depth và network egress; xem image layers, concurrency và backend throttling. Kiểm client/proxy download path.

**Tình huống C.** Blob store đạt 88% và growth 50 GB/ngày.

**Đáp án:** Dự báo days-to-full, kiểm release cadence, format growth, cleanup candidates và headroom. Lập kế hoạch capacity trước khi critical; không xóa release chỉ để hạ phần trăm.

**Tình huống D.** Cleanup task success nhưng volume free space gần như không tăng.

**Đáp án:** Xác minh cleanup item đã xóa và kiểm blob store compaction/maintenance riêng. Không xóa blob trực tiếp.

**Tình huống E.** CI retry liên tục khi publish timeout.

**Đáp án:** Kiểm write latency, backend errors và proxy timeout. Điều tiết concurrency/backoff; tránh retry storm làm storage/DB quá tải hơn.

**Tình huống F.** Pool waiters tăng mỗi lần chạy cleanup.

**Đáp án:** Correlate task duration với DB query/lock, connection pool và storage. Điều chỉnh lịch/concurrency hoặc tài nguyên sau khi xác định bottleneck; không chỉ tăng pool max.

**Tình huống G.** DB backup xanh nhưng blob store restore không đủ artifact.

**Đáp án:** Backup phải bao phủ metadata và blob content theo quy trình nhất quán Nexus. Kiểm snapshot timing, backup chain và restore test; ghi RPO/RTO thực tế.

## 16. Checklist nghiệm thu observability

- [ ] Có sơ đồ Nexus, proxy, database và blob store.
- [ ] Đã xác minh version/edition và nguồn metric được hỗ trợ.
- [ ] Có dashboard DB availability, connection pool, query latency, lock/wait và storage.
- [ ] Có dashboard blob used/free, growth, read/write latency, throughput và errors.
- [ ] Theo dõi request p50/p95/p99, 4xx/5xx và throughput.
- [ ] Có host/container CPU, memory, GC, disk, network và node-level view.
- [ ] Theo dõi cleanup/compaction/backup task status và duration.
- [ ] Có synthetic upload/download probe với checksum và credential giới hạn.
- [ ] Metric labels tránh cardinality cao và không chứa secret/PII.
- [ ] Clock đồng bộ để correlation giữa các hệ thống chính xác.
- [ ] Alert capacity dựa trên headroom/growth projection, không chờ disk full.
- [ ] Alert DB pool, query/lock và blob I/O liên hệ với user impact.
- [ ] Có runbook DB latency, blob latency/capacity và accidental cleanup.
- [ ] Database và blob store backup/restore được kiểm thử cùng quy trình.
- [ ] Có capacity forecast theo format, retention và release cadence.
- [ ] Có owner/on-call, escalation và review dashboard định kỳ.

## 17. Kết luận

Theo dõi Nexus hiệu quả cần kết hợp database, blob store, ứng dụng, proxy và client. Database phản ánh khả năng xử lý metadata; blob store phản ánh khả năng lưu và phục vụ byte artifact; request latency cho thấy tác động cuối cùng tới developer và CI/CD. Hãy quan sát connection pool, query/lock, dung lượng và growth, blob read/write latency, task duration và host capacity bằng các nguồn metric/log được version hỗ trợ.

Dùng percentile, baseline và correlation theo timestamp để phân biệt DB bottleneck, storage saturation, upstream chậm hay JVM/host pressure. Đặt cảnh báo trước khi hết headroom, thử backup/restore đồng bộ metadata và blob, và vận hành cleanup/compaction theo hướng dẫn sản phẩm. Khi dashboard đi cùng runbook, owner và capacity forecast, đội vận hành có thể phát hiện suy giảm sớm và xử lý sự cố mà vẫn bảo vệ tính toàn vẹn artifact.

