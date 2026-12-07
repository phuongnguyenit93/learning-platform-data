# Đánh giá tài nguyên, dung lượng tăng trưởng và kiến trúc triển khai InfluxDB

> **Chương:** Triển khai và mở rộng  
> **Phạm vi:** Lập kế hoạch năng lực cho InfluxDB dựa trên lưu lượng ghi, cardinality, truy vấn, retention và yêu cầu sẵn sàng; lựa chọn kiến trúc phù hợp giữa InfluxDB OSS 1.x/2.x, InfluxDB Enterprise 1.x, InfluxDB 3 Core và InfluxDB 3 Enterprise.  
>
> **Kết quả cần đạt:** Ước lượng được ingest rate và dung lượng lưu trữ; xác định CPU, RAM, IOPS, network và object storage cần thiết; biết khi nào scale-up, scale-out hoặc tách workload; phân biệt single-node với cluster có HA; và triển khai theo từng giai đoạn có benchmark, giám sát, rollback.

## 1. Bắt đầu từ workload, không bắt đầu từ cấu hình máy

Không có một cấu hình CPU/RAM cố định phù hợp cho mọi InfluxDB deployment. Hai hệ thống cùng nhận 10.000 points/second vẫn có thể cần tài nguyên rất khác nhau nếu:
- Một hệ thống có ít measurement và tag values ổn định; hệ thống kia có hàng triệu series.
- Một hệ thống chỉ ghi; hệ thống kia chạy dashboard liên tục và nhiều truy vấn lịch sử.
- Một hệ thống giữ dữ liệu 7 ngày; hệ thống kia giữ nhiều năm.
- Một hệ thống gửi batch lớn; hệ thống kia gửi từng point qua hàng nghìn kết nối nhỏ.
- Một hệ thống dùng SSD local; hệ thống kia phụ thuộc object storage qua mạng.

Vì vậy, sizing phải mô tả workload trước rồi mới chọn máy và topology.

### 1.1. Thu thập các đầu vào cần thiết

| Nhóm | Thông tin cần ghi nhận | Vì sao quan trọng |
| --- | --- | --- |
| Ingest | Thiết bị/agent, points mỗi lần gửi, chu kỳ gửi, peak đồng thời | Quyết định write throughput và request rate |
| Schema | Measurement/table, tag keys, cardinality từng tag, fields mỗi point | Ảnh hưởng index, memory và số series |
| Query | QPS, concurrency, time range, aggregation, group-by, dashboard refresh | Quyết định CPU, RAM và I/O đọc |
| Retention | Thời gian giữ raw data, downsample/rollup, chính sách xóa | Quyết định dung lượng dài hạn |
| Availability | RPO, RTO, thời gian bảo trì, yêu cầu chịu lỗi node/AZ | Quyết định single-node hay HA |
| Growth | Tăng số thiết bị, tần suất, fields, users và dashboards | Xác định thời điểm cần scale |
| Platform | VM/bare metal/container/Kubernetes, cloud, storage class, network | Giới hạn tài nguyên thực tế |
| Operations | Backup, restore drill, upgrade window, monitoring, on-call | Bảo đảm hệ thống có thể vận hành |

Không dùng giá trị trung bình nếu peak có thể cao gấp nhiều lần. Thu thập ít nhất một chu kỳ có giờ cao điểm, batch burst và hoạt động bảo trì/rollup.

### 1.2. Phân biệt points/second, fields/second và requests/second

Các chỉ số này không đồng nghĩa:

- **Points/second:** số point được gửi mỗi giây.
- **Fields/second:** số field values được ghi mỗi giây.
- **Requests/second:** số HTTP write requests mỗi giây.

Ví dụ một point có 5 fields. Nếu ghi 2.000 points/second thì tương đương khoảng 10.000 field values/second. Nếu client gửi batch 500 points/request thì request rate xấp xỉ 4 requests/second, chưa tính retry và nhiều client.

Công thức ước lượng:

~~~text
points_per_second =
  device_count × points_per_device_per_interval
  / interval_seconds

fields_per_second =
  points_per_second × average_fields_per_point

write_requests_per_second =
  points_per_second / average_points_per_batch
~~~

Ví dụ:
- 20.000 thiết bị.
- Mỗi thiết bị gửi 1 point mỗi 10 giây.
- Mỗi point có 4 fields.

~~~text
points_per_second = 20,000 / 10 = 2,000
fields_per_second = 2,000 × 4 = 8,000
~~~

Nếu batch trung bình 400 points, hệ thống có khoảng 5 write requests/second. Khi triển khai thật, phải tính thêm retry, burst, batch size không đều và các nguồn gửi khác.

### 1.3. Cardinality là đặc tính workload

Trong TSM (InfluxDB 1.x/2.x), một series được xác định bởi measurement và tập tag key/value. Số tổ hợp tag khác nhau quyết định series cardinality.

Ví dụ:
- 1.000 hosts.
- 20 interfaces mỗi host.
- 5 states của service.

Nếu các chiều này kết hợp độc lập, số series có thể tiến tới 1.000 × 20 × 5 = 100.000. Cardinality cao làm tăng index memory và chi phí quản lý series.

Tránh đưa giá trị gần như duy nhất cho mỗi event vào tag, ví dụ request ID, trace ID hoặc UUID, trừ khi có lý do và đã benchmark. Với InfluxDB 3, kiến trúc và indexing khác TSM; không áp ngưỡng cardinality của TSM để sizing trực tiếp cho v3.

---

## 2. Ước lượng dung lượng lưu trữ

Dung lượng cần dự trù không chỉ là số point nhân với một kích thước ước đoán. Hãy đo bytes/point sau khi engine đã persist/compact trên workload đại diện.

### 2.1. Công thức capacity cơ bản

~~~text
points_per_day =
  points_per_second × 86,400

base_storage_bytes =
  points_per_day
  × measured_persisted_bytes_per_point
  × retention_days

provisioned_capacity =
  base_storage_bytes
  × replica_factor
  × growth_and_operations_headroom
~~~

Trong đó:
- `measured_persisted_bytes_per_point` lấy từ benchmark hoặc dữ liệu production sau compression/compaction.
- `retention_days` là số ngày raw data được giữ.
- `replica_factor` là số bản dữ liệu vật lý nếu kiến trúc tạo replica; không nhân nếu backend đã quản lý redundancy bên dưới và con số capacity đã phản ánh điều đó.
- `growth_and_operations_headroom` là phần dự phòng cho tăng trưởng, compaction tạm thời, WAL, index, backup staging và thời gian mở rộng volume.

Không lấy một bytes/point chung từ blog hoặc ví dụ khác rồi coi là hằng số. Schema, field types, string values, tag cardinality, compression và file layout đều làm thay đổi kết quả.

### 2.2. Ví dụ tính thử

Giả sử benchmark trên dữ liệu thực tế đo được trung bình 20 bytes/point sau khi persist. Đây là số giả định để minh họa, không phải cam kết compression của InfluxDB.

- 5.000 points/second.
- Retention 30 ngày.
- 20 bytes/point theo benchmark.

~~~text
points_per_day = 5,000 × 86,400
               = 432,000,000

base_storage = 432,000,000 × 20 × 30
             = 259,200,000,000 bytes
             ≈ 259.2 GB
~~~

Nếu cần 30% headroom cho tăng trưởng và hoạt động vận hành, capacity sơ bộ khoảng 337 GB trước khi tính replica hoặc backup staging. Khi chạy cluster có replication, tính dung lượng theo chính sách replica của sản phẩm; không giả định load balancer tự tạo bản sao dữ liệu.

### 2.3. Tách các lớp dung lượng

| Thành phần | Cần dự trù | Cách đo |
| --- | --- | --- |
| Persisted data | TSM files hoặc Parquet/object files | Disk usage sau compaction/persistence |
| WAL | Dữ liệu mới chưa được persist hoàn toàn | WAL size và tốc độ tăng |
| Index/metadata | Series index, catalog, file metadata | Theo dõi memory/disk thực tế của engine |
| Compaction workspace | File mới trong lúc file cũ chưa bị xóa | Peak disk usage khi compaction |
| Backup staging | Bản backup đang tạo/copy | Kích thước backup thực tế |
| Logs/config | Log, manifest, config và audit | Theo retention log và deployment |
| Object storage | Data files, catalog và metadata theo engine | Bucket metrics, object count và growth |

Với TSM, WAL và data directory có thể ở hai volume khác nhau. Với InfluxDB 3, dữ liệu có thể nằm trong object store, trong khi node vẫn cần local disk cho cache, WAL hoặc dữ liệu vận hành tùy cấu hình. Đừng cộng/trừ các lớp hai lần.

### 2.4. Dự báo tăng trưởng

Nếu ingest tăng theo tỷ lệ hàng tháng:

~~~text
future_rate =
  current_rate × (1 + monthly_growth_rate) ^ months

future_storage =
  current_storage × (1 + monthly_growth_rate) ^ months
~~~

Ví dụ ingest tăng 8% mỗi tháng thì sau 12 tháng không phải chỉ tăng 96%; tăng trưởng lũy kế theo lãi kép. Dùng forecast để xác định thời điểm mở rộng trước khi volume hoặc object-store budget chạm ngưỡng.

Đối chiếu forecast với:
- Kế hoạch tăng thiết bị và sensor.
- Thay đổi sampling interval.
- Thêm tags/fields.
- Retention dài hơn.
- Số dashboard và truy vấn lịch sử.
- Bản sao/replication.
- Backup và yêu cầu pháp lý.

---

## 3. Sizing CPU, RAM, storage và network

### 3.1. CPU

CPU được dùng cho:
- Parse Line Protocol và validate schema.
- Index/tag lookup trong TSM.
- Compression, snapshot và compaction.
- Query planning, filtering, aggregation và transformation.
- TLS, authentication và request handling.

Workload ingest-heavy thường nhạy với CPU parsing và storage write latency. Workload query-heavy cần CPU cho parallel scan và aggregation. Workload hỗn hợp phải kiểm tra contention giữa query và ingest.

Không chọn CPU chỉ theo tổng vCPU. Benchmark cả single-thread latency, sustained utilization và số core thực sự được cấp cho process/container.

### 3.1.1. Mốc sizing tham khảo riêng cho InfluxDB OSS v1

Hardware sizing guide của InfluxDB OSS v1 đưa ra các khoảng ước lượng sau cho workload moderate. Đây là điểm bắt đầu để lập PoC, không phải giới hạn cứng hay cam kết hiệu năng:

| CPU/vCPU | RAM | IOPS tham khảo | Writes/second | Moderate queries/second | Unique series |
| --- | --- | --- | --- | --- | --- |
| 2–4 cores | 2–4 GB | khoảng 500 | dưới 5.000 | dưới 5 | dưới 100.000 |
| 4–6 cores | 8–32 GB | 500–1.000 | dưới 250.000 | dưới 25 | dưới 1.000.000 |
| 8+ cores | 32+ GB | 1.000+ | trên 250.000 | trên 25 | trên 1.000.000 |

Guide v1 cũng nêu rằng nếu cần vượt khoảng 750.000 field writes/second, 100 moderate queries/second hoặc 10 triệu series cardinality, nên đánh giá InfluxDB Enterprise thay vì mặc định rằng một OSS node sẽ đáp ứng. Các con số này được công bố cho InfluxDB OSS v1 và workload/định nghĩa đo của tài liệu; không chuyển nguyên sang InfluxDB 2.x hay InfluxDB 3.

Đối với query, guide phân loại simple query là truy vấn time-bounded ngắn và ít function; moderate query có thể có nhiều function, regex, GROUP BY hoặc time range nhiều tuần; complex query có nhiều aggregation/transformation hoặc time range nhiều tháng/năm. Vì một query phức tạp có thể tốn tài nguyên hơn nhiều query đơn giản, hãy benchmark theo query mix thay vì chỉ đếm QPS.

### 3.2. RAM

RAM được dùng cho:
- TSM series index/cache (v1/v2).
- Write buffer và query cache.
- Query execution và intermediate aggregation.
- InfluxDB 3 DataFusion memory pool.
- File cache, metadata cache và operating system page cache.
- Runtime, network buffers và background tasks.

Cardinality lớn trong TSM có thể làm series index chiếm RAM đáng kể dù dung lượng TSM trên disk chưa lớn. Trong InfluxDB 3, query execution, Parquet persistence và file cache chia sẻ memory budget; tăng cache mà không chừa execution memory có thể làm query hoặc write chậm hơn.

Cần theo dõi RSS, working set, memory pressure, swap/page faults và OOM events. Không coi memory limit trong container là RAM sẵn có nếu process còn cạnh tranh với sidecars hoặc các pod khác.

### 3.3. Storage latency và IOPS

TSM v1/v2 nhạy với random I/O của WAL/index và sequential I/O của compaction. InfluxData khuyến nghị SSD local; hardware sizing guide v1 đưa ra mốc tối thiểu khoảng 1.000 IOPS và khuyến nghị 2.000 IOPS để phục hồi cluster data node nhanh hơn. Đây là mốc tham khảo của tài liệu v1, không phải benchmark đảm bảo cho mọi phiên bản hoặc workload.

Trong production TSM, tách WAL và data sang thiết bị/volume riêng có thể giảm contention khi write load biến động mạnh. Không áp dụng máy móc nếu storage backend đã có isolation/IOPS guarantee riêng.

Với InfluxDB 3 dùng object storage, đo thêm:
- GET/PUT/LIST latency.
- Request throttling và retry.
- Network throughput giữa node và object store.
- Số file/object query phải truy cập.
- Cache hit/miss.
- Object store connection limit.

Một object store có dung lượng lớn nhưng latency hoặc consistency không phù hợp vẫn có thể làm query, catalog hoặc persistence thất bại.

### 3.4. Network

Tính network theo cả ingest và query:
- Ingest bandwidth = points/s × bytes trung bình mỗi point trên wire.
- Query bandwidth = số client × kết quả trung bình mỗi query × query rate.
- Replication/cluster traffic nếu sản phẩm dùng.
- Object-store traffic cho Parquet, WAL và compaction.
- Backup/restore transfer.

Cần dự phòng burst, TLS overhead, retry và traffic giữa availability zones. Khi dùng load balancer, bảo đảm health checks và timeout đủ cho query thực tế; không để proxy timeout thấp hơn thời gian query hợp lệ.

---

## 4. Chọn kiến trúc theo thế hệ InfluxDB

Các thế hệ InfluxDB có mô hình mở rộng và HA khác nhau. Đây là quyết định kiến trúc trước khi sizing từng node.

| Sản phẩm | Storage/kiến trúc | Scale và HA |
| --- | --- | --- |
| InfluxDB OSS 1.x | TSM, local data/WAL, single node | Scale-up; OSS 1.13 không hỗ trợ clustering |
| InfluxDB Enterprise 1.x | TSM, meta nodes và data nodes | Cluster, replication và HA |
| InfluxDB OSS 2.x | TSM, single node | Scale-up; không tự có multi-node HA |
| InfluxDB 3 Core | Parquet, local filesystem hoặc object storage | Open-source single-node; không có Enterprise HA/read replicas |
| InfluxDB 3 Enterprise | Shared object store, cluster node roles | Multi-node, HA, read replicas và workload isolation |

### 4.1. InfluxDB OSS 1.x

InfluxDB OSS 1.x chạy trên một node. Khi node dừng, write và query không có node OSS khác tự động tiếp nhận. Có thể scale-up CPU/RAM/SSD và tối ưu schema/query, nhưng đặt thêm load balancer trước hai OSS node độc lập không tạo cluster đồng bộ.

Chọn OSS 1.x single-node khi:
- Workload nằm trong khả năng một máy đã benchmark.
- Chấp nhận downtime khi node hoặc volume lỗi.
- Có backup/restore và thời gian phục hồi phù hợp RTO.
- Không cần replication/HA ở tầng InfluxDB.

Nếu yêu cầu HA hoặc horizontal scaling vượt khả năng single-node, đánh giá Enterprise 1.x hoặc kế hoạch chuyển sang thế hệ phù hợp hơn.

### 4.2. InfluxDB Enterprise 1.x

Enterprise 1.x bổ sung clustering trên nền TSM. Kiến trúc gồm:
- **Meta nodes:** quản lý metadata và consensus.
- **Data nodes:** nhận write, lưu shard và phục vụ query.

Tài liệu triển khai khuyến nghị ba meta nodes cho HA quorum. Các node phải phân giải được hostname/IP và giao tiếp trên các port cluster được cấu hình; đồng bộ thời gian bằng NTP; dùng block storage/SSD với IOPS ổn định; tránh NFS/NFS-based storage theo yêu cầu sản phẩm.

Replication factor quyết định số bản shard được lưu trong cluster. Tăng replication cải thiện khả năng chịu lỗi nhưng làm tăng dung lượng và write/network overhead. Chọn replication theo số data nodes, failure domain và SLA; không đặt replication factor cao hơn khả năng topology hỗ trợ.

Không triển khai một Enterprise node duy nhất rồi gọi đó là HA. Một node không có redundancy.

### 4.3. InfluxDB OSS 2.x

InfluxDB OSS 2.x dùng TSM nhưng vẫn là mô hình single-node. Có thể tăng CPU/RAM, chuyển sang SSD tốt hơn, tối ưu write batching, retention và query concurrency. Tuy nhiên, một load balancer hoặc nhiều application replicas không làm database trở thành multi-node cluster.

Nếu cần HA, xác định rõ lớp nào đang cung cấp HA:
- Database engine.
- Storage volume.
- VM/host failover.
- Backup/restore.
- Application retry/failover.

Snapshot volume hoặc filesystem copy không thay thế InfluxDB backup/restore được hỗ trợ và cần tính nhất quán khi database đang chạy.

### 4.4. InfluxDB 3 Core

InfluxDB 3 Core là bản open-source của InfluxDB 3, dùng Parquet storage engine. Core chạy single-node và có thể lưu dữ liệu trên filesystem hoặc object storage như S3, GCS, Azure Blob hoặc MinIO tương thích.

Kiến trúc object storage giúp tách dữ liệu lâu dài khỏi local disk, nhưng không tự biến Core thành cluster HA. Nếu cần multi-node high availability và read replicas, đánh giá InfluxDB 3 Enterprise.

Core vẫn cần CPU/RAM local cho ingest, query, WAL processing, Parquet persistence và cache. Khi dùng object storage, capacity planning phải tính cả request latency, throughput, consistency semantics và network cost.

### 4.5. InfluxDB 3 Enterprise

Enterprise hỗ trợ multi-node cluster dùng chung object store. Các node có thể được phân vai:
- `ingest`: nhận write và parse Line Protocol.
- `query`: thực thi query.
- `compact`: chạy compaction.
- `process`: chạy Processing Engine plugins.
- `all`: tất cả mode cho deployment single-node; không dùng làm cấu hình mặc định của multi-node cluster.

Một cluster có thể tách ingest nodes và query nodes để query analytics không chiếm hết tài nguyên của write path. Query nodes có thể scale ngang vì cùng truy cập object store. Ingest nodes có thể chạy sau load balancer để phân phối writer load.

**Compactor phải theo đúng engine/version.** Với Parquet engine, tài liệu clustering yêu cầu chỉ định đúng một node chạy compaction trong cluster để tránh nhiều writer compact cùng dữ liệu. Upgraded storage engine có lease và distributed compaction behavior khác; kiểm tra tài liệu của version/engine thay vì sao chép số lượng compactor của Parquet engine.

Object store là thành phần nền tảng của cluster, không chỉ là nơi để đẩy file. Nó phải đáp ứng strong read-after-write, strong list-after-write và conditional PUT semantics mà catalog yêu cầu. Backend không tương thích có thể gây stale reads hoặc catalog split-brain.

---

## 5. Thiết kế topology triển khai

### 5.1. Single-node cho development, edge hoặc workload nhỏ

~~~text
Telegraf / Applications
          |
          v
   InfluxDB single node
    - ingest
    - storage
    - query
          |
          v
   Local SSD / configured storage
~~~

Ưu điểm:
- Đơn giản, ít thành phần.
- Dễ triển khai và nâng cấp.
- Chi phí vận hành thấp.
- Phù hợp edge/site nhỏ hoặc workload đã benchmark.

Giới hạn:
- Database là single point of failure.
- CPU/RAM/I/O dùng chung cho write, query và compaction.
- Scale chủ yếu theo chiều dọc.
- Cần backup và restore plan rõ ràng.

### 5.2. TSM Enterprise cluster

~~~text
                 Applications
                      |
                Load balancer
                      |
          +-----------+-----------+
          |                       |
      Data node 1             Data node N
          |                       |
          +-----------+-----------+
                      |
              Replicated shards
                      |
             Meta node quorum
             (3 meta nodes)
~~~

Sơ đồ khái niệm: data nodes lưu shard replicas; meta nodes duy trì metadata/cluster coordination. Topology cụ thể phải theo hướng dẫn Enterprise version và failure domains. Không đặt toàn bộ meta/data nodes trên cùng một host hoặc một storage failure domain rồi coi đó là HA.

### 5.3. InfluxDB 3 Enterprise cluster

~~~text
                    Writers
                       |
                 Writer endpoint
                       |
              +--------+--------+
              |                 |
           Ingest 1          Ingest 2
              |                 |
              +--------+--------+
                       |
                Shared object store
                       |
              +--------+--------+
              |        |        |
           Query 1  Query 2  Query N
              |
          Reader endpoint

             Compactor node
             Process node(s)
~~~

Đây là mô hình logic. InfluxDB Enterprise cluster có thể cấu hình hai node vừa ingest vừa query cho HA cơ bản, hoặc tách node role theo tải. Shared object store phải đáp ứng consistency contract; các node cần cùng cluster identity và cấu hình phù hợp.

### 5.4. Load balancer và client design

Load balancer chỉ phân phối request đến các node có khả năng xử lý request đó. Cần:
- Writer endpoint trỏ đến ingest-capable nodes.
- Reader endpoint trỏ đến query-capable nodes.
- Health check không chỉ kiểm tra TCP open; phải phản ánh node còn nhận được request.
- Client retry có backoff và jitter.
- Write retry phải hiểu idempotency và timestamp/series identity để tránh tạo dữ liệu trùng ngoài ý muốn.
- Query timeout phù hợp với query profile.
- Giới hạn connection pool và concurrency theo năng lực backend.

Không route query đến ingest-only node hoặc write đến query-only node nếu node mode không hỗ trợ hành động đó.

---

## 6. Tính tài nguyên theo từng workload

### 6.1. Workload ingest-heavy

Dấu hiệu:
- Nhiều writer đồng thời.
- Points/second cao.
- Write latency tăng khi peak.
- WAL/object-store writes và persistence tăng.
- Query ít hoặc chạy trên hệ thống khác.

Ưu tiên:
- CPU đủ cho parse/validation.
- RAM đủ cho buffer và persistence.
- SSD/IOPS ổn định với TSM.
- Network throughput và object-store request capacity với v3.
- Batch size hợp lý để giảm HTTP overhead.
- InfluxDB 3 Enterprise ingest nodes nếu cần scale ngang.

Đo cả average và peak writer concurrency. Với InfluxDB 3 Enterprise, tài liệu clustering nêu mỗi concurrent writer có thể tận dụng khoảng một IO thread cho parsing; đây là hướng dẫn tuning cho Parquet engine và phải xác minh engine/version trước khi áp dụng.

### 6.2. Workload query-heavy

Dấu hiệu:
- Dashboard refresh liên tục.
- Nhiều truy vấn time range dài.
- Group-by/high-cardinality filters.
- Aggregation và transformation phức tạp.
- Query concurrency cao.

Ưu tiên:
- CPU/DataFusion threads.
- Execution memory và query concurrency limits.
- File cache/OS page cache.
- Object-store latency và file layout với v3.
- Tách query nodes khỏi ingest nodes khi dùng Enterprise 3.
- Downsampling/rollup để giảm scan dữ liệu thô.

Không chỉ tăng RAM nếu query đang đọc hàng trăm triệu rows do time predicate thiếu hoặc tag filter không chọn lọc. Tối ưu query/schema thường rẻ hơn nâng máy.

### 6.3. Workload mixed

Nếu write và query cùng peak vào một thời điểm:
- Benchmark write latency khi dashboard refresh.
- Benchmark query p95/p99 khi ingest burst.
- Kiểm tra compaction có cạnh tranh I/O với write/query.
- Giới hạn query concurrency nếu cần bảo vệ ingest.
- Tách node roles nếu Enterprise hỗ trợ và tải đủ lớn.

### 6.4. Workload retention dài hạn

Nếu raw data giữ lâu:
- Ước lượng storage theo ngày và retention.
- Đánh giá downsampling/rollup.
- Xác định query lịch sử có thường xuyên không.
- Dùng object storage phù hợp cho InfluxDB 3 nếu kiến trúc cho phép.
- Dự trù backup/restore transfer và chi phí lưu trữ.
- Đặt lifecycle/retention theo semantics của database; không tự xóa object mà engine còn tham chiếu.

---

## 7. Scale-up, scale-out và tách workload

### 7.1. Khi nào scale-up?

Scale-up tăng tài nguyên của node hiện tại:
- Nhiều CPU cores hơn khi CPU bão hòa.
- RAM cao hơn khi index/cache/query memory gây pressure.
- SSD nhanh hơn hoặc IOPS/throughput cao hơn khi disk latency là bottleneck.
- Network tốt hơn khi object store hoặc replication bị giới hạn.

Scale-up thường ít thay đổi topology, nhưng có giới hạn của instance type, licensing, single-node availability và downtime khi resize.

### 7.2. Khi nào scale-out?

Scale-out thêm node để phân phối tải. Chỉ thực hiện khi sản phẩm và edition hỗ trợ cluster cho workload đó.

| Nhu cầu | Hướng scale |
| --- | --- |
| TSM OSS v1/v2 single-node chạm giới hạn | Scale-up hoặc đánh giá sản phẩm cluster phù hợp |
| InfluxDB Enterprise 1.x write/query scale và HA | Thêm data nodes theo shard/replication architecture |
| InfluxDB 3 Core chạm giới hạn một node | Scale-up hoặc đánh giá Enterprise cluster |
| InfluxDB 3 Enterprise write saturation | Thêm ingest nodes và phân phối writers |
| InfluxDB 3 Enterprise query saturation | Thêm query nodes |
| Compaction backlog | Điều chỉnh compactor resources/engine config; không thêm compactor tùy tiện |
| Plugin processing saturation | Tách hoặc thêm process capacity theo giới hạn cluster/version |

Thêm node không phải lúc nào cũng tăng throughput tuyến tính. Shared object store, network, metadata/catalog, hot partitions, compaction và query concurrency vẫn có thể trở thành bottleneck chung.

### 7.3. Scale-out không thay thế schema design

Trước khi thêm node:
- Đếm series cardinality và tag value growth.
- Tìm tag có giá trị gần như duy nhất.
- Kiểm tra write batch size và concurrent writers.
- Tối ưu time range và projection.
- Downsample dữ liệu lịch sử nếu query lặp lại trên raw data.
- Kiểm tra retention/shard duration (TSM) và file layout (Parquet).

Nếu bottleneck do schema hoặc query scan, thêm node có thể chỉ tăng chi phí và độ phức tạp.

---

## 8. Dựng baseline và benchmark trước production

### 8.1. Tạo workload đại diện

Một benchmark có ích cần đại diện cho:
- Schema thật: measurement/table, tag keys, fields và cardinality.
- Ingest thật: points/second, fields/point, batch size, writer count.
- Query thật: dashboard queries, ad hoc queries, time range, aggregation.
- Retention thật: thời gian dữ liệu tồn tại và xóa.
- Peak thật: ingest burst, dashboard refresh và compaction cùng lúc.

Không benchmark chỉ với một measurement, một tag value và query `SELECT *` trên vài phút rồi suy ra production capacity.

### 8.2. Các bước benchmark

1. Ghi version, edition, storage engine, OS, CPU/RAM/storage/network.
2. Nạp dataset có cardinality và phân bố giống production.
3. Warm-up hệ thống trước khi đo.
4. Chạy ingest ở mức trung bình và peak.
5. Chạy query concurrency đại diện đồng thời với ingest.
6. Đo p50/p95/p99 write và query latency.
7. Đo CPU, RSS, IOPS, disk latency, network và object-store requests.
8. Kiểm tra WAL/cache/compaction backlog hoặc Parquet persistence.
9. Chạy ít nhất một chu kỳ retention/compaction đại diện nếu có thể.
10. Tăng tải theo bậc để xác định saturation point.

### 8.3. Tiêu chí chấp nhận

| Chỉ số | Tiêu chí cần đặt |
| --- | --- |
| Write latency | p95/p99 nằm trong SLA khi peak |
| Write errors | Không tăng theo tải hợp lệ |
| Query latency | p95/p99 đạt mục tiêu cho từng nhóm query |
| CPU | Còn headroom cho burst và background jobs |
| RAM | Không swap/OOM; cache và execution pool không tranh chấp |
| Storage | IOPS/latency ổn định; compaction/persistence theo kịp |
| Network | Không nghẽn ở node-to-node hoặc object store |
| Backlog | WAL, compaction hoặc persistence không tăng không kiểm soát |
| Capacity | Đạt retention và growth forecast có headroom |
| Recovery | Restore drill đạt RTO và RPO |

Đừng chỉ lấy average latency. Một hệ thống có average 10 ms nhưng p99 vài giây vẫn có thể làm dashboard và ứng dụng timeout.

### 8.4. Thử ở 1.5 lần peak dự kiến

Một cách đặt mục tiêu là benchmark tại mức tải peak dự kiến và tăng lên khoảng 1,5 lần để quan sát headroom. Đây là phương pháp kiểm thử nội bộ, không phải hệ số sizing do InfluxData bảo đảm. Nếu không thể chạy 1,5 lần peak, ghi rõ giới hạn thử nghiệm và phần rủi ro còn lại.

---

## 9. Cấu hình triển khai và vận hành nền tảng

### 9.1. Bare metal hoặc VM

- Dùng CPU/RAM được reserve đủ cho database.
- Dùng SSD/block storage có IOPS/throughput được cam kết.
- Theo dõi disk free, inode, latency và queue depth.
- Tách WAL/data nếu kiến trúc TSM và workload được lợi.
- Đồng bộ NTP.
- Giới hạn quyền filesystem của service account.
- Tách backup volume khỏi data volume và failure domain.

Không dùng NFS hoặc shared filesystem cho TSM cluster nếu tài liệu sản phẩm không hỗ trợ.

### 9.2. Container và Kubernetes

Khi chạy InfluxDB trong container:
- Dùng persistent volume cho dữ liệu cần giữ.
- Không lưu database data trên ephemeral container filesystem.
- Đặt CPU/memory requests và limits phù hợp benchmark.
- Kiểm tra storage class có latency/IOPS phù hợp.
- Dùng anti-affinity/topology spread cho các node cluster để tránh cùng host/AZ nếu kiến trúc HA yêu cầu.
- Dùng readiness/liveness probes phù hợp; tránh probe quá gắt khiến node bị restart liên tục khi query dài.
- Quản lý secret bằng Kubernetes Secret/secret manager, không bake token vào image.
- Đặt disruption budget và rolling update strategy theo cluster design.
- Kiểm thử upgrade/rollback trong staging.

Với TSM, đảm bảo volume không bị detach hoặc mount read-write bởi nhiều server process cùng lúc. Với InfluxDB 3 Enterprise, các node cần cùng shared object store và cấu hình cluster đúng; persistent local path vẫn có vai trò riêng tùy engine/version.

### 9.3. Multi-zone và failure domain

HA cần bảo vệ trước lỗi độc lập:
- Host failure.
- Storage volume failure.
- Rack/zone outage.
- Network partition.
- Credential/object-store outage.

Đặt các replica/node ở failure domain khác nhau khi sản phẩm hỗ trợ. Nếu tất cả node và object store endpoint phụ thuộc cùng một zone hoặc credential, topology vẫn có điểm lỗi chung.

Đừng coi multi-zone tự động là HA nếu quorum, replication factor, object store consistency và routing chưa được thiết kế.

---

## 10. Kế hoạch triển khai theo giai đoạn

### Giai đoạn 1 — Discovery

- Đo ingest rate và peak.
- Thống kê cardinality và schema.
- Phân loại query workload.
- Chốt retention, RPO, RTO và availability.
- Chọn version/edition dựa trên yêu cầu.

### Giai đoạn 2 — Capacity model

- Benchmark bytes/point.
- Tính daily/monthly storage.
- Tính WAL/index/cache/compaction headroom.
- Dự báo 6–12 tháng.
- Tính replica factor và backup storage riêng.
- Chọn CPU/RAM/IOPS/network/object-store budget.

### Giai đoạn 3 — Proof of concept

- Dựng topology nhỏ.
- Replay workload đại diện.
- Kiểm tra query/write SLA.
- Thử node restart và storage interruption.
- Thử backup/restore.
- Xác minh monitoring và alert.

### Giai đoạn 4 — Production rollout

- Tạo persistent storage và object store.
- Triển khai node/cluster theo đúng roles.
- Cấu hình secrets, TLS, firewall và load balancer.
- Thiết lập monitoring.
- Chạy smoke test.
- Chuyển một phần ingest traffic.
- Theo dõi error, latency và backlog trước khi tăng traffic.

### Giai đoạn 5 — Growth review

Hàng tháng hoặc theo tốc độ tăng:
- So sánh actual growth với forecast.
- Kiểm tra p95/p99 và resource headroom.
- Xem series cardinality và query patterns.
- Xem disk/object storage runway.
- Kiểm tra backup age và restore drill.
- Mở rộng trước khi chạm saturation.

---

## 11. Ví dụ kiến trúc theo quy mô

Các ví dụ sau là mẫu topology để suy nghĩ, không phải cấu hình production có thể sao chép nguyên trạng.

### 11.1. Edge hoặc lab

- Một InfluxDB OSS 2.x hoặc InfluxDB 3 Core node.
- Persistent SSD/local disk.
- Telegraf gửi batch.
- Backup định kỳ ra thiết bị/remote storage khác.
- Dashboard và alert đơn giản.

Chỉ phù hợp khi downtime của node nằm trong RTO và có thể khôi phục từ backup.

### 11.2. Workload TSM lớn cần HA

- InfluxDB Enterprise 1.x.
- Ba meta nodes.
- Nhiều data nodes theo ingest, query, shard distribution và replication factor.
- SSD/block storage với IOPS ổn định.
- Load balancer/client retry.
- Monitoring độc lập và backup/restore drill.

Không thay ba meta nodes bằng hai node nếu yêu cầu quorum/HA theo hướng dẫn sản phẩm.

### 11.3. InfluxDB 3 Enterprise tách ingest/query

Ví dụ cluster:
- Hai ingest nodes nhận writer traffic.
- Hai query nodes phục vụ dashboards và analytics.
- Một compactor node theo yêu cầu Parquet engine.
- Shared object store đáp ứng consistency.
- Load balancer riêng cho write và query.

Nếu dùng upgraded storage engine, kiểm tra compaction lease/distributed compaction behavior và version-specific settings trước khi xác định số compact nodes.

### 11.4. Mở rộng từ một Enterprise node sang cluster

Khi chuyển từ single-node `all` mode sang multi-node:
- Lập kế hoạch dừng/chuyển node theo hướng dẫn migration.
- Thay node `all` bằng các node có mode chuyên biệt.
- Dùng node ID/cluster ID theo quy trình chuyển đổi của phiên bản.
- Không để hai compactor Parquet cùng ghi vào cùng cluster.
- Xác minh catalog và object-store state trước khi mở traffic.
- Kiểm thử write/read/HA sau chuyển đổi.

Không đơn giản khởi chạy thêm một node `all` mode rồi cho cả hai cùng ghi vào storage chung.

---

## 12. Sự cố capacity thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Write latency tăng ở peak | CPU parsing, WAL/storage latency hoặc batch quá nhỏ | Đo writer concurrency, IOPS, batch size và CPU |
| RAM tăng theo số series | TSM index/cardinality cao | Kiểm tra tag cardinality và schema |
| Query p99 cao nhưng CPU thấp | Storage/network/object-store latency hoặc query chờ I/O | Đo disk/object-store latency và query plan |
| CPU query node bão hòa | Query concurrency/aggregation quá cao | Giới hạn concurrency, tối ưu query, thêm query nodes nếu Enterprise hỗ trợ |
| WAL backlog tăng | Persist/snapshot chậm hoặc storage đầy/chậm | Kiểm tra WAL, cache, disk free và I/O |
| TSM compaction backlog | Compaction không theo kịp ingest | Đo IOPS, compaction throughput và concurrency |
| Parquet persistence chậm | Memory pool, DataFusion hoặc object store bị giới hạn | Đo memory, persistence latency và object-store metrics |
| Object-store request throttled | Connection/request rate vượt quota | Kiểm tra quota, retry, connection limit và provider metrics |
| Node mới không cải thiện throughput | Bottleneck chung ở storage, network hoặc schema | Đo shared bottleneck trước khi thêm node |
| Disk đầy dù retention đã đặt | Compaction temp space, WAL, backup hoặc retention chưa giải phóng | Phân tích từng thư mục/volume và engine cleanup |
| Failover không hoạt động | OSS single-node bị hiểu nhầm là cluster HA | Chọn sản phẩm/topology có HA và kiểm thử failure |
| Restore quá lâu | Backup lớn, network chậm hoặc target thiếu I/O | Benchmark restore, tăng bandwidth/IOPS và thực hành DR |

---

## 13. Bài thực hành: sizing cho hệ thống sensor

Giả sử:
- 20.000 sensor.
- Mỗi sensor gửi một point mỗi 10 giây.
- Mỗi point có 4 fields.
- Retention raw data 30 ngày.
- Dashboard xem 15 phút và 24 giờ.
- Dự kiến số sensor tăng 8% mỗi tháng.

### Bước 1 — Tính ingest

~~~text
points_per_second = 20,000 / 10 = 2,000
fields_per_second = 2,000 × 4 = 8,000
points_per_day = 2,000 × 86,400 = 172,800,000
~~~

Nếu batch 500 points, write request rate trung bình khoảng 4 requests/second.

### Bước 2 — Đo bytes/point

Tạo dataset có schema và tag distribution giống production. Ghi đủ dữ liệu để TSM compaction hoặc Parquet persistence diễn ra, rồi đo dung lượng tăng thêm.

Giả sử benchmark đo được 18 bytes/point sau persistence:

~~~text
daily_storage = 172,800,000 × 18
              = 3,110,400,000 bytes
              ≈ 3.11 GB/day

30_day_base = 3.11 × 30
            ≈ 93.3 GB
~~~

Đây là dung lượng data cơ sở theo giả định benchmark. Cộng headroom cho WAL, index, compaction, growth và backup theo kiến trúc thật.

### Bước 3 — Ước lượng growth 12 tháng

Với 8% tăng trưởng lũy kế hàng tháng, ingest cuối năm tăng theo hệ số `(1.08)^12`, xấp xỉ 2,52 lần hiện tại. Capacity cần dự trù theo mức peak cuối kỳ và retention, không chỉ theo mức ingest ngày đầu.

### Bước 4 — Chọn kiến trúc

Nếu hệ thống chấp nhận downtime theo RTO:
- Có thể bắt đầu với một node OSS 2.x hoặc InfluxDB 3 Core đã benchmark.
- Dùng persistent SSD hoặc object store phù hợp.
- Có backup off-host và restore drill.

Nếu cần HA và scale ngang:
- Đánh giá Enterprise phù hợp với thế hệ InfluxDB đang dùng.
- Với InfluxDB 3 Enterprise, tách ingest/query roles khi benchmark cho thấy contention.
- Đặt shared object store và failure domains đúng yêu cầu.

### Bước 5 — Kiểm thử

- Chạy 2.000 points/second.
- Tăng lên peak dự kiến và khoảng 1,5 lần peak trong test.
- Chạy dashboard concurrency cùng lúc.
- Đo p95/p99 write/query.
- Theo dõi CPU/RAM/IOPS/network/object-store latency.
- Xác minh retention và disk/object growth.
- Chạy restore drill.

### Tiêu chí hoàn thành

- [ ] Tính được points/second, fields/second và requests/second.
- [ ] Có số đo cardinality và query concurrency.
- [ ] Đo bytes/point sau persistence/compaction.
- [ ] Ước lượng storage theo retention và growth.
- [ ] Tính WAL/index/cache/compaction/backup headroom.
- [ ] Phân biệt scale-up với scale-out.
- [ ] Phân biệt OSS single-node với Enterprise cluster HA.
- [ ] Hiểu node roles của InfluxDB 3 Enterprise.
- [ ] Xác minh object store consistency nếu dùng cluster v3.
- [ ] Có benchmark workload đại diện.
- [ ] Có baseline p95/p99, error rate và resource headroom.
- [ ] Có monitoring, backup, restore và rollback plan.

---

## 14. Checklist production

### Workload và capacity

- [ ] Ingest rate trung bình và peak đã được đo.
- [ ] Points/s, fields/s, requests/s được phân biệt.
- [ ] Cardinality và tag growth được thống kê.
- [ ] Query types, concurrency và time range được phân loại.
- [ ] Retention và downsampling được xác định.
- [ ] Bytes/point được đo trên dữ liệu đại diện.
- [ ] Growth forecast 6–12 tháng có headroom.

### Hạ tầng

- [ ] CPU đủ cho ingest/query/compaction đồng thời.
- [ ] RAM đủ cho index, buffer, query execution và cache.
- [ ] SSD/IOPS hoặc object-store throughput đáp ứng benchmark.
- [ ] Network đủ cho ingest, query, replication và backup.
- [ ] Data/WAL/object storage có capacity độc lập và được giám sát.
- [ ] Persistent volume và failure domains được thiết kế đúng.
- [ ] NTP, DNS, TLS, firewall và secret management sẵn sàng.

### Kiến trúc và HA

- [ ] Đã xác nhận đúng version/edition/storage engine.
- [ ] Không coi OSS single-node là cluster HA.
- [ ] TSM Enterprise có meta/data topology và replication đúng.
- [ ] InfluxDB 3 Enterprise có shared object store đúng semantics.
- [ ] Ingest/query/compact/process modes đúng với version.
- [ ] Compactor topology đúng engine.
- [ ] Load balancer route đến node có mode phù hợp.
- [ ] Đã thử node/zone failure và client retry.

### Vận hành

- [ ] Có benchmark ở peak và burst.
- [ ] Theo dõi write/query p95/p99.
- [ ] Theo dõi CPU/RAM/IOPS/network và object-store metrics.
- [ ] Theo dõi WAL/compaction/persistence backlog.
- [ ] Có capacity runway và cảnh báo.
- [ ] Có backup off-host và restore drill.
- [ ] Có kế hoạch upgrade/rollback.
- [ ] Có runbook và owner on-call.

**Ghi nhớ:** Sizing tốt bắt đầu từ workload đo được, không từ một cấu hình máy mẫu. InfluxDB OSS 1.x/2.x là single-node; InfluxDB Enterprise 1.x và InfluxDB 3 Enterprise cung cấp kiến trúc cluster theo các cơ chế khác nhau; InfluxDB 3 Core vẫn là lựa chọn single-node. Chỉ scale ngang khi edition và storage architecture hỗ trợ, và luôn benchmark cùng lúc ingest, query, persistence/compaction và recovery.

## Tài liệu tham khảo chính thức

1. [InfluxDB OSS v1 — Hardware sizing guidelines](https://docs.influxdata.com/influxdb/v1/guides/hardware_sizing/) — ước lượng CPU, RAM, IOPS, writes, queries, cardinality và storage.
2. [InfluxDB OSS v1 — High availability](https://docs.influxdata.com/influxdb/v1/high_availability/clusters/) — giới hạn clustering của OSS 1.x và lựa chọn Enterprise.
3. [InfluxDB Enterprise v1 — Installation requirements](https://docs.influxdata.com/enterprise_influxdb/v1/introduction/installation_requirements/) — meta nodes, connectivity, NTP, SSD/IOPS và storage constraints.
4. [InfluxDB OSS v2 — Storage engine](https://docs.influxdata.com/influxdb/v2/reference/internals/storage-engine/) — write path, WAL, cache và TSM.
5. [InfluxDB 3 Core — Performance tuning](https://docs.influxdata.com/influxdb3/core/admin/performance-tuning/) — CPU threads, execution memory, file cache và workload examples.
6. [InfluxDB 3 Core — Configuration options](https://docs.influxdata.com/influxdb3/core/reference/config-options/) — query concurrency và resource limits theo version.
7. [InfluxDB 3 Core — Object storage](https://docs.influxdata.com/influxdb3/core/object-storage/) — S3/GCS/Azure/MinIO và consistency requirements.
8. [InfluxDB 3 Enterprise — Multi-node cluster](https://docs.influxdata.com/influxdb3/enterprise/get-started/multi-server/) — HA, shared object store, node roles và cluster patterns.
9. [InfluxDB 3 Enterprise — Cluster node configuration](https://docs.influxdata.com/influxdb3/enterprise/admin/clustering/) — ingest/query/compact/process modes, thread allocation và scale-out.
10. [InfluxDB 3 Enterprise — Configuration options](https://docs.influxdata.com/influxdb3/enterprise/reference/config-options/) — node modes và configuration reference.
11. [InfluxDB 3 Core — Durability internals](https://docs.influxdata.com/influxdb3/core/reference/internals/durability/) — WAL, queryable buffer, Parquet persistence và cache.
12. [InfluxDB 3 Enterprise — Product capabilities](https://docs.influxdata.com/influxdb3/enterprise/) — HA, read replicas và khác biệt so với Core.
