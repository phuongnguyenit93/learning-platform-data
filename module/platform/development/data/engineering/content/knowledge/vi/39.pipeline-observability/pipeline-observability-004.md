# Theo dõi tài nguyên driver, executor, broker và kho dữ liệu

Một pipeline có thể báo `SUCCESS` trong hệ thống điều phối nhưng vẫn phát sinh chậm dữ liệu: Spark xử lý lâu vì executor bị thiếu bộ nhớ, Kafka tích tụ bản ghi vì consumer không theo kịp, hoặc truy vấn trong kho dữ liệu xếp hàng quá lâu khiến bảng Gold phát hành trễ. Để xác định nguyên nhân, người vận hành phải nhìn được **tài nguyên ở từng thành phần** và nối chúng với **độ trễ, chất lượng cùng trạng thái dữ liệu đầu ra**.

Bài học thuộc chương **Quan sát pipeline** của module **DATA_ENGINEERING**. Phạm vi bao gồm warehouse và lakehouse, thu thập dữ liệu theo lô hoặc thời gian thực, Spark, broker truyền sự kiện, điều phối, dbt và các thực hành DataOps. Ví dụ dùng Spark, Kafka và một kho dữ liệu giả định; tên metric và cách thu thập cụ thể thay đổi theo bản phân phối, nền tảng cloud, phiên bản công cụ và nhà cung cấp dịch vụ.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Xác định vai trò của Spark **driver**, **executor**, broker và kho dữ liệu trong một pipeline batch/stream.
2. Lựa chọn chỉ số tài nguyên, hàng đợi, lỗi, thông lượng và độ trễ ở từng lớp; phân biệt chỉ số **nguyên nhân khả dĩ** với chỉ số **ảnh hưởng tới người dùng dữ liệu**.
3. Đọc được các dấu hiệu CPU bão hòa, thiếu bộ nhớ, garbage collection, shuffle spill, partition skew, broker lag và warehouse queueing.
4. Thiết kế dashboard, nhãn telemetry, ngưỡng cảnh báo và SLO kết nối tài nguyên với chất lượng, freshness và timeliness.
5. Khoanh vùng sự cố theo chuỗi producer → broker → Spark → Bronze/Silver → warehouse/Gold → consumer.
6. Lập runbook và kế hoạch kiểm thử để chứng minh hệ thống quan sát đủ dữ liệu trước khi đưa pipeline vào production.

## 2. Đặt tài nguyên vào đúng luồng dữ liệu

Trong hệ thống ví dụ, sự kiện `orders.completed` được đẩy vào Kafka, Spark Streaming tiếp nhận và chuẩn hóa, một job dbt tạo bảng Gold phục vụ dashboard:

```mermaid
flowchart LR
    A["Producer<br/>orders.completed"] --> B["Kafka brokers<br/>topic + partitions"]
    B --> C["Spark driver<br/>điều phối job/query"]
    C --> D["Spark executors<br/>đọc, biến đổi, shuffle"]
    B -->|"đọc theo partition"| D
    D --> E["Bronze/Silver<br/>storage và table"]
    E --> F["Warehouse / dbt<br/>xếp hàng + chạy truy vấn"]
    F --> G["Gold / BI consumer"]
    H["Telemetry<br/>metrics, logs, traces"] -.-> B
    H -.-> C
    H -.-> D
    H -.-> E
    H -.-> F
    I["Catalog / Lineage / Quality"] -.-> G
```

Sơ đồ mang tính khái niệm: trong Spark Structured Streaming, driver lập kế hoạch và điều phối, còn executors thực thi các tác vụ đọc/xử lý; driver có thể tham gia một số hoạt động quản lý nguồn và sink tùy engine. Với pipeline batch, nguồn cũng có thể là object storage hoặc database; lúc đó không tồn tại broker hay consumer lag.

**Một pipeline khỏe ở cấp tài nguyên chưa chắc đã tạo dữ liệu đúng.** Ví dụ CPU chỉ 30% nhưng producer không gửi sự kiện, hoặc bộ nhớ bình thường nhưng phép chuyển đổi làm rơi bản ghi. Vì vậy, phải thu thập cả:

| Lớp | Câu hỏi | Loại telemetry |
|---|---|---|
| **Hạ tầng** | Tài nguyên CPU, RAM, disk, network có bão hòa hay lỗi? | Metrics ở node/pod/cluster/service |
| **Ứng dụng / tác vụ** | Job có bị retry, GC, spill, fail, queue hay xử lý chậm? | Spark metrics, streaming progress, broker/client metrics, query history |
| **Dữ liệu** | Có đủ dữ liệu đúng kỳ, đúng schema, đúng chất lượng? | Row counts, watermark, reconciliation, dbt tests, freshness |
| **Nghiệp vụ / consumer** | Dashboard có dữ liệu đúng hạn và đúng ý nghĩa? | Data SLI/SLO, lần publish hợp lệ, contract/lineage |

## 3. Theo dõi Spark driver

**Driver** điều phối Spark application: xây dựng execution plan, quản lý SparkContext/SparkSession, lên lịch task, tổng hợp trạng thái và tương tác với tài nguyên cluster. Driver lỗi có thể khiến toàn bộ application dừng, dù các executor chưa hết CPU hoặc RAM.

| Tín hiệu driver | Dấu hiệu bất thường | Hướng kiểm tra |
|---|---|---|
| CPU sử dụng và load | CPU cao kéo dài, task scheduling chậm | Phân tích lập kế hoạch, số lượng task/stage, thao tác xử lý chạy trên driver |
| Heap, non-heap, GC time/pause | GC dày, pause dài, `OutOfMemoryError` | Heap dump/GC log theo chính sách, thu thập dữ liệu về driver, cache hoặc plan quá lớn |
| Bộ nhớ container/pod, OOM kill | Process chết dù heap Java chưa vượt ngưỡng | Memory overhead, native memory, Python process và giới hạn cgroup |
| Task scheduling delay | Nhiều task đợi dù executor đang rảnh | Scheduler, số task, dynamic allocation, nghẽn RPC hoặc driver quá tải |
| Job/stage failure, application restart | Nhiều lần restart, đứt tiến trình Streaming | Log lỗi, cấu hình retry, tính tương thích checkpoint và state |
| Network/RPC, lỗi kết nối executor | Mất heartbeat hoặc task thất bại | Mạng, driver endpoint, timeout, node bị quá tải |

**Phân biệt các mức lỗi:** driver Java `OutOfMemoryError`, pod bị hệ điều hành `OOMKilled` và job bị kill do giới hạn tài nguyên là các tình huống có dấu vết và cách xử lý khác nhau. Chỉ nhìn một biểu đồ heap thấp tại thời điểm cuối có thể bỏ qua sự kiện OOM xảy ra rất nhanh. Với runtime có giới hạn container, cần ghép log application với trạng thái pod/node.

### 3.1. Những nguyên nhân phổ biến của driver quá tải

- Dùng `collect()`, `toPandas()` hoặc thao tác khác kéo quá nhiều dòng từ distributed DataFrame về bộ nhớ driver.
- Tạo quá nhiều task hoặc partition rất nhỏ khiến scheduling và metadata trở thành nút thắt.
- Có quá nhiều query/job đồng thời với số tài nguyên quản lý không phù hợp.
- Dùng thao tác mô tả, ghi log hoặc hiển thị dữ liệu quá lớn trên driver.
- Driver không được cấp đủ CPU/memory overhead hoặc liên tục mất kết nối với executor.

**Cách xử lý:** sửa thiết kế xử lý phân tán, giảm số lượng tác vụ không cần thiết, chỉ lấy mẫu có giới hạn hoặc thay đổi tài nguyên khi có bằng chứng. Tăng `spark.driver.memory` không giải quyết được việc `collect()` toàn bộ bảng nhiều terabyte và có thể đẩy lỗi sang nơi khác.

## 4. Theo dõi Spark executor

**Executor** là tiến trình xử lý task trên worker node; một application có thể có nhiều executor và số lượng thay đổi khi bật dynamic allocation/autoscaling. Vì vậy, phải xem **cả phân phối theo executor** và tổng toàn application.

| Nhóm chỉ số | Ví dụ telemetry | Câu hỏi cần trả lời |
|---|---|---|
| CPU và slot | CPU utilization, active tasks, số core, task wait | Có dùng hết slot hay chờ tài nguyên? |
| Bộ nhớ | JVM heap, non-heap, off-heap, container memory, GC | Có áp lực heap hoặc vượt tổng bộ nhớ process? |
| Shuffle | Shuffle read/write bytes, fetch wait time, remote blocks, spill | Có trao đổi dữ liệu lớn, chậm mạng hay ghi tràn đĩa? |
| Task/stage | Duration p50/p95/p99, failed tasks, retry, speculative tasks | Có task kéo dài bất thường, skew hoặc lỗi phân tán? |
| Lưu trữ/cache | Cache hit/miss khi quan sát được, cached partitions, disk spill | Có cache thiếu chỗ hoặc dữ liệu bị tính lại nhiều? |
| Dynamic allocation | Số executor requested/running, pending pods, scale-up/down | Cluster còn thiếu quota hay allocator tăng không kịp? |
| Network và disk | Throughput, lỗi I/O, disk utilization, local storage | Shuffle hoặc output bị nghẽn bởi I/O? |

### 4.1. Nhận diện skew và spill

Giả sử stage có 100 task; 95 task hoàn thành trong 10–15 giây nhưng 5 task còn lại mất 3 phút và tạo nhiều `shuffle spill`. Tổng CPU trung bình có thể giảm vào cuối stage vì phần lớn task đã xong, nhưng job vẫn bị chặn bởi vài task lớn.

Hai nhóm giả thuyết cần phân biệt:

1. **Data skew:** một vài khóa join/aggregation có quá nhiều dòng, khiến một số partition lớn hơn phần còn lại. Dấu hiệu: task duration, input bytes và shuffle read phân phối rất lệch.
2. **Thiếu bộ nhớ/shuffle I/O:** nhiều task đọc lớn, spill ra disk, GC và fetch wait tăng. Dấu hiệu: disk bytes spill, memory bytes spill, disk latency, GC time và network wait.

Hướng xử lý là xem **Spark UI hoặc event log** theo stage/task, xác định nguồn skew và thao tác join/aggregation. Có thể cân nhắc repartition, điều chỉnh shuffle, adaptive query execution, broadcast join phù hợp hoặc xử lý key lệch; chỉ tăng executor memory mà không sửa dữ liệu skew thường không loại bỏ nguyên nhân.

### 4.2. Theo dõi ở cấp executor khi autoscaling

Nếu executor tăng/giảm liên tục, biểu đồ `CPU toàn cluster` có thể không phản ánh một ứng dụng cụ thể. Dashboard nên gắn `application_id`, `environment` và `workload`; phân biệt **executor đang chạy**, **executor được yêu cầu**, **pending do quota** và **executor bị mất**. Với cụm chạy nhiều job, phải tách số liệu theo workload để tránh quy nhầm nghẽn của job A cho job B.

## 5. Theo dõi broker và consumer của luồng streaming

Với Kafka, **broker** lưu và phục vụ dữ liệu của các partition; **producer** ghi sự kiện; **consumer group** đọc và commit tiến độ. Một cluster broker khỏe về CPU vẫn có thể không đáp ứng luồng dữ liệu nếu disk, network, request queue, replication hoặc consumer gặp vấn đề.

### 5.1. Chỉ số quan trọng phía broker

| Nhóm | Chỉ số thường được thu thập | Ý nghĩa khi xấu đi |
|---|---|---|
| Disk và storage | Disk usage, tốc độ tăng dữ liệu, free space, I/O latency | Có thể gần đầy, giảm thông lượng ghi/đọc hoặc ảnh hưởng retention |
| Replication | Under-replicated partitions, offline partitions, ISR shrink/expand | Bản sao chưa bắt kịp, partition không sẵn sàng hoặc suy giảm an toàn dữ liệu |
| Request | Produce/fetch request latency, request queue, lỗi/throttling | Client bị chậm, broker xử lý không kịp hoặc quota giới hạn |
| Network | Bytes in/out, packet errors, network utilization | Nghẽn băng thông, bất cân bằng traffic giữa broker |
| Broker process | CPU, memory, GC, connection count, uptime/restarts | Quá tải hoặc broker không ổn định |
| Topic/partition | Log size, partition distribution, leader balance | Một số partition/broker nóng hơn phần còn lại |

**Under-replicated partitions** không đồng nghĩa có dữ liệu đã mất; đó là tín hiệu số bản sao đồng bộ thấp hơn yêu cầu, cần điều tra. **Offline partitions** có thể trực tiếp làm mất tính sẵn sàng với producer/consumer. Cảnh báo cần xét quy mô cluster, replication factor, maintenance/rebalance và mức ưu tiên dữ liệu.

### 5.2. Consumer lag không phải thời gian trễ trực tiếp

Một định nghĩa hữu ích ở một partition là:

```text
consumer_lag(partition) = end_offset(partition) - committed_offset(partition)
```

Khi các offset đã được thu thập với cùng thời điểm/ngữ nghĩa và consumer commit tương ứng, lag biểu thị **khoảng cách offset** mà consumer group chưa xác nhận, không nhất thiết là số sự kiện hợp lệ còn phải xử lý. Log compacted, giao dịch, control records, cách commit và thời điểm lấy mẫu đều có thể ảnh hưởng cách diễn giải.

Trong thực hành:

- Theo dõi **lag theo consumer group và partition**, cùng tổng/số partition có lag tăng; tổng lag có thể che một partition bị nghẽn.
- Ghép lag với **producer input rate**, **consumer processing rate**, **thời gian xử lý batch**, số lần rebalance, poll/commit errors và throttle.
- Đo **event-time freshness** riêng để biết dữ liệu đã hoàn thành ở Gold tới thời điểm nào; lag bằng 0 chưa chắc dữ liệu nguồn mới.
- Xem **end-to-end latency** từ `event_time` tới thời điểm bản ghi được kiểm tra và xuất bản; phải thống nhất timezone, đồng hồ, watermark và xử lý sự kiện đến muộn.

Ví dụ, một consumer chỉ đọc các sự kiện cũ nhưng producer không gửi bản ghi mới thì lag gần 0 vẫn không chứng minh dashboard đã cập nhật dữ liệu của hôm nay. Ngược lại, lag tăng trong một đợt backfill có thể được chấp nhận trong cửa sổ đã thống nhất, nếu SLO vẫn được đáp ứng.

### 5.3. Những nguyên nhân khi lag tăng

| Kết hợp tín hiệu | Giả thuyết ưu tiên kiểm tra |
|---|---|
| Broker request latency tăng, disk gần đầy, nhiều partition under-replicated | Nghẽn hoặc sự cố ở broker/storage/replication |
| Broker bình thường, Spark executor CPU cao, batch duration dài | Consumer/transform không theo kịp, cần phân tích job Spark |
| Broker bình thường, executors ít active nhưng pending pods tăng | Scheduler/quota/cluster provisioning thiếu tài nguyên |
| Consumer thường xuyên rebalance, offset commit lỗi, xử lý gián đoạn | Bất ổn group membership hoặc cấu hình client |
| Producer rate tăng đột ngột, capacity consumer không đổi | Thông lượng đầu vào vượt năng lực xử lý |
| Sink warehouse quá chậm, checkpoint tiến chậm | Backpressure từ nơi ghi, cần kiểm tra warehouse và commit |

**Không bắt đầu bằng việc tự ý reset offset hoặc xóa checkpoint.** Những hành động này có thể làm mất khả năng phục hồi, đọc lại hoặc bỏ qua dữ liệu, và gây tính toán trùng. Phải có kế hoạch replay, idempotency và bằng chứng đối soát.

## 6. Theo dõi kho dữ liệu và vùng lakehouse

Kho dữ liệu có hai phần cần xem: **tài nguyên compute để truy vấn/biến đổi** và **tài nguyên lưu trữ/metadata**. Một số dịch vụ tách compute–storage; một số dùng cụm kết hợp. Mô hình giám sát vì thế cần điều chỉnh theo engine.

| Thành phần | Chỉ số hữu ích | Nguyên nhân hoặc hệ quả có thể xảy ra |
|---|---|---|
| Query compute/warehouse | CPU, memory, slots/worker utilization, mức scale | Compute quá nhỏ, cạnh tranh tài nguyên, query nặng |
| Queue và concurrency | Query queued time, running queries, admission/rejection/throttle | Nhiều job tranh suất chạy, BI và ETL ảnh hưởng lẫn nhau |
| Query execution | Duration p50/p95/p99, rows scanned/written, bytes scanned, spill, failed query | SQL thiếu filter, join lệch, sort/aggregation lớn, lỗi resource |
| Object storage | Request count/errors, request latency, throughput, chi phí request/bytes | Quá nhiều request nhỏ, lỗi truy cập, nghẽn I/O hoặc quota |
| Data lake metadata | Số file/partition, kích thước file, manifest/log size, snapshot count | Small files, nhiều metadata operations, listing/planning chậm |
| Bảng/transaction | Commit conflict/retry, load failure, compaction backlog | Writer cạnh tranh, ghi thất bại, snapshot không nhất quán |
| Dữ liệu phục vụ | Thời điểm publish, row count, completeness, uniqueness, freshness | Bảng có thể mở và truy vấn được nhưng sai hoặc cũ |

Các chỉ số như `warehouse credits`, `slots` hoặc `execution units` có tên và cách tính khác nhau giữa Snowflake, BigQuery, Redshift, Databricks SQL và các engine khác. Không sao chép ngưỡng “CPU 80%” giữa các dịch vụ mà không biết cơ chế autoscale, giới hạn concurrency và đơn vị đo.

### 6.1. Chẩn đoán warehouse chậm

Ví dụ một job dbt chạy `fct_orders` thường hết 4 phút, nay mất 18 phút. Phân tích theo thứ tự:

1. **Queue time hay execution time tăng?** Nếu chờ 12 phút rồi chạy 6 phút, ưu tiên kiểm tra concurrency/warehouse availability. Nếu chờ 0 nhưng chạy 18 phút, ưu tiên SQL plan, dữ liệu và storage.
2. **Khối lượng input có tăng?** Đo bytes scanned, row count, số partition, phân phối key và dấu hiệu full scan.
3. **Có spill/throttle/commit conflict?** Xem log engine, query profile, tải chung và hoạt động ETL song song.
4. **Có thay đổi SQL/schema/config?** So sánh commit dbt, materialization, incremental predicate, quyền và bản phát hành dữ liệu.
5. **Ảnh hưởng tới consumer?** Dữ liệu Gold được xuất bản trễ bao lâu; các test critical có đạt, dashboard đã đọc phiên bản nào?

**Cải thiện hiệu năng có thể làm đổi tính đúng đắn dữ liệu** nếu sửa logic incremental hoặc xử lý partition không đúng. Sau tối ưu cần đối soát số dòng, khóa và KPI; tránh chỉ kết luận bằng thời gian query giảm.

### 6.2. Chẩn đoán small files trong lakehouse

Một job micro-batch có thể tạo hàng nghìn file rất nhỏ vào bảng Silver. Kết quả là thời gian listing, lập kế hoạch đọc, metadata và chi phí request tăng, dù tổng dung lượng bảng chưa lớn. Dashboard nên lưu **số file mới theo khoảng thời gian, phân phối kích thước file, tốc độ tăng số partition, thời gian planning và thời gian truy vấn**.

Có thể xem xét compaction/OPTIMIZE phù hợp với định dạng bảng; nhưng phải đánh giá khả năng đọc đồng thời, retention/snapshot, chi phí, giới hạn I/O và thay đổi phiên bản bảng. **Xóa thủ công file dữ liệu** để giảm số file có thể làm hỏng transaction log hoặc snapshot.

## 7. Ghép chỉ số tài nguyên với SLI/SLO dữ liệu

**Metric hạ tầng** giúp trả lời “tại sao chậm?”; **SLI dữ liệu** giúp trả lời “người dùng chịu ảnh hưởng gì?”. Một dashboard tốt có cả hai:

| Chỉ số / SLI | Cách đo minh họa | Diễn giải cần thận trọng |
|---|---|---|
| **End-to-end latency** | `publish_time - event_time` cho các bản ghi đã publish, phân phối p95/p99 | Phụ thuộc đồng hồ, late events, thời gian chờ batch và định nghĩa publish |
| **Freshness** | `now - max(event_time)` trên bản phát hành hợp lệ mới nhất | Nguồn phát thưa phải xét lịch; không lẫn với thời điểm ingest |
| **Timeliness** | Số kỳ Gold được publish trước deadline / tổng kỳ phải publish | Chỉ “đạt” sau khi chất lượng bắt buộc đạt |
| **Processing throughput** | Bản ghi được xử lý hoặc bytes xử lý mỗi giây trong cửa sổ | Cần định nghĩa có tính retry/duplicate không |
| **Lag growth** | `lag_end - lag_start` trên cùng consumer group/phạm vi | Số offset tồn đọng tăng/giảm; không đồng nghĩa thời gian chờ |
| **Resource saturation** | Tỷ lệ CPU/memory/slots/queue so với giới hạn được cấp | Mức cao chưa chắc là sự cố nếu latency và error vẫn ổn |
| **Data quality** | Tỷ lệ test critical đạt và số bản ghi lỗi theo quy tắc | Test ở thời điểm cũ không chứng minh bản phát hành mới đạt |

Một SLO giả định: “Trong một tháng, ít nhất **99%** các kỳ ngày phải được kiểm thử đạt và có `gold.fct_orders` sẵn sàng trước hoặc đúng **08:00 Asia/Ho_Chi_Minh**”. Cần ghi rõ **mẫu số kỳ dự kiến**, cửa sổ và cách loại trừ kỳ không phát sinh dữ liệu theo hợp đồng. Tài nguyên driver/executor, Kafka và warehouse là các **chỉ số chẩn đoán**, không nên tự động coi CPU thấp là đã đạt SLO.

### 7.1. Dùng rate và phân vị đúng cách

- **Counter:** số lần lỗi, số bytes, số task hoàn thành thường tích lũy; tính tốc độ bằng chênh lệch có xử lý reset counter, không lấy một giá trị tổng làm tốc độ.
- **Gauge:** CPU utilization, queue length, active executors, consumer lag là trạng thái đo tại thời điểm; cần nhìn xu hướng và khoảng thời gian.
- **Histogram/distribution:** query latency và task duration nên xem p50, p95, p99 hoặc histogram; giá trị trung bình có thể che những trường hợp chậm nhất.
- **Cardinality của nhãn:** tránh gắn `order_id`, `event_id`, email hoặc đầy đủ `exception_message` vào label của metric; những giá trị này làm bùng số chuỗi metric và có thể lộ dữ liệu nhạy cảm.
- **Missing telemetry:** không có metric trong một khoảng thời gian có thể do exporter hoặc agent chết; không được diễn giải thành `0 lỗi` hoặc `lag = 0`.

Đối với chỉ số p95 tính từ nhiều nhóm, không nên lấy trung bình p95 của từng executor để đại diện p95 toàn pipeline; cần tổng hợp phân phối hoặc histogram với trọng số và phạm vi phù hợp.

## 8. Thu thập telemetry và tương quan theo lần chạy

Một kiến trúc quan sát thường kết hợp:

- **Metrics:** từ Spark metrics/JMX, broker/client exporter, host/pod, query history/warehouse API và các kiểm thử dữ liệu. Prometheus-compatible monitoring là một lựa chọn phổ biến, không phải điều kiện bắt buộc.
- **Logs:** log driver/executor, Kafka broker/client, orchestrator, dbt run, warehouse query; lưu với retention, quyền truy cập và masking hợp lý.
- **Traces/spans:** cho các bước ingest, parse, transform, write/publish hoặc dịch vụ gọi nhau khi runtime hỗ trợ; không mặc định một trace xuyên suốt mọi engine dữ liệu.
- **Events:** deployment, autoscaling, thay đổi cấu hình, schema version, Kafka rebalance, commit/retry, quality test failure, incident.
- **Metadata/lineage:** định danh dataset, owner, phụ thuộc downstream, contract, classification, thời điểm publish và trạng thái certification.

Để truy vết, nên cố gắng ghép các khóa:

| Định danh | Mục đích |
|---|---|
| `environment`, `region`, `cluster`, `service/workload` | Biết nguồn telemetry ở đâu |
| `spark_application_id`, `query_id`, `run_id`, `batch_id` | Nối job với task và log |
| `topic`, `partition`, `consumer_group` | Xác định luồng và partition bị nghẽn |
| `dataset`, `data_interval`, `snapshot_version` | Nối sự cố tài nguyên với dữ liệu đầu ra |
| `code_commit`, `artifact_digest`, `config_version` | Phát hiện thay đổi vừa triển khai có liên quan |

Không nhất thiết mọi trường đều là **metric labels**. Các ID biến động rất nhanh như `batch_id`, `run_id` có thể phù hợp hơn trong log/event hoặc hệ thống truy vết, còn metric dùng nhãn ổn định như workload và environment. Cần một nơi liên kết để đi từ đồ thị tổng hợp tới lần chạy cụ thể.

### 8.1. Minh họa dữ liệu tiến độ Spark Structured Streaming

Spark Structured Streaming cung cấp thông tin tiến độ cho từng trigger/batch. Dạng rút gọn sau là **ví dụ minh họa**, tên trường và sự hiện diện của từng nhóm metric phụ thuộc nguồn, sink và phiên bản Spark:

```json
{
  "queryName": "orders_to_silver",
  "batchId": 1024,
  "numInputRows": 12000,
  "inputRowsPerSecond": 800.0,
  "processedRowsPerSecond": 600.0,
  "durationMs": {
    "triggerExecution": 20000
  }
}
```

Đây là **một snapshot progress**, không có nghĩa tốc độ xử lý ổn định ở 600 records/s hoặc dữ liệu Gold đã đạt SLO. Cần xem chuỗi nhiều batch, latency sink, số lỗi, watermark, checkpoint, độ trễ end-to-end và mức tiêu thụ tài nguyên. Nếu trigger chồng lấn, bị bỏ qua hoặc nguồn không có dữ liệu đều, hai chỉ số rows/s không đủ để suy ra backlog chính xác.

### 8.2. Event vận hành có cấu trúc

Một thông điệp sự kiện tổng hợp không chứa payload khách hàng có thể là:

```json
{
  "timestamp": "2026-12-16T01:10:00Z",
  "environment": "prod",
  "workload": "orders_to_silver",
  "spark_application_id": "application-example",
  "run_id": "orders-20261216-001",
  "dataset": "silver.orders",
  "data_interval": "2026-12-16T00:00:00Z/2026-12-16T01:00:00Z",
  "status": "quality_failed",
  "failed_rule": "order_id_unique",
  "violation_count": 12,
  "artifact_version": "orders-transform:2.1.0"
}
```

Trong thực tế, nên thêm liên kết tới dashboard/log/lineage và ghi rõ đơn vị, cách tính, thời điểm observation. **Không đưa email, số điện thoại, raw payload hoặc secrets vào log chỉ để tăng khả năng debug**; có thể lưu tham chiếu tới mẫu đã cách ly và kiểm soát quyền.

## 9. Thiết kế dashboard và cảnh báo

### 9.1. Dashboard theo ba tầng

| Tầng | Nội dung cần hiển thị | Người dùng chính |
|---|---|---|
| **Tình trạng dữ liệu / business** | Freshness, lần Gold publish hợp lệ, timeliness, quality critical, consumer impact | Data owner, analytics, on-call |
| **Pipeline / workload** | Run success, batch duration, retry, queue, Kafka lag, Spark stage/task, dbt execution/query queue | Data Engineering, SRE/DataOps |
| **Tài nguyên / infrastructure** | Driver/executor CPU/memory/GC/spill, broker disk/replication/request, warehouse capacity/queue/storage | Platform Engineering, on-call hạ tầng |

Dashboard nên cho phép đi từ **dataset bị trễ** tới **job và hạ tầng liên quan**, rồi quay ngược tới lần triển khai gần nhất. Với mức độ chi tiết đủ, người vận hành không cần dò từng hệ thống bằng tên gọi khác nhau.

### 9.2. Cảnh báo cần ngữ cảnh và mức hành động

| Cảnh báo | Cách cấu hình thực tế | Hành động đầu tiên |
|---|---|---|
| **Critical: Gold chưa publish đúng hạn** | Deadline đã qua + lần publish chưa đạt quality gate | Kiểm tra thứ tự pipeline, xác định bảng/consumer ảnh hưởng |
| **Critical: broker partition offline** | Đủ điều kiện kéo dài và ảnh hưởng topic được bảo vệ | Kiểm tra broker, leader/replication, liên hệ nhóm vận hành |
| **Critical: Spark driver/executor OOM liên tục** | OOM/restart vượt ngưỡng có ảnh hưởng job production | Kiểm tra log/heap/container, kiểm soát retry để tránh vòng lỗi |
| **Warning: lag tăng liên tục** | Tăng trong vài cửa sổ, xét producer rate và thời gian xử lý | Tách vấn đề broker, consumer, Spark và sink |
| **Warning: warehouse query queue tăng** | Queue p95 cao và kéo dài khi gần deadline | Kiểm tra concurrency, compute, truy vấn cạnh tranh |
| **Warning: disk broker sắp đầy** | Dung lượng còn lại, tốc độ tăng và thời gian tới ngưỡng | Kiểm tra retention, traffic, thêm capacity nếu phù hợp |
| **Telemetry missing** | Không có mẫu metric/log/heartbeat quá thời hạn mong đợi | Kiểm tra agent/exporter và trạng thái workload |

Một cảnh báo tốt có **owner, mức nghiêm trọng, thời gian duy trì, dữ liệu tác động, liên kết runbook và điều kiện clear**. Không lấy một ngưỡng CPU cố định áp dụng cho mọi job: Spark có thể đạt CPU cao khi xử lý hiệu quả; vấn đề thực sự là **bão hòa đi cùng lỗi, backlog hoặc vi phạm SLO**.

Tránh gửi nhiều cảnh báo trùng cho cùng nguyên nhân, ví dụ một broker offline kéo theo lag tăng ở hàng chục consumer. Có thể dùng phân nhóm, dependency/incident correlation và cảnh báo theo ảnh hưởng dữ liệu. Tuy nhiên, không che cảnh báo chất lượng nếu nguyên nhân khác chưa được xác nhận.

## 10. Tình huống định lượng: lag tăng trong khi Spark chậm

Xét một luồng đơn hàng giả định, đo trên **cùng một consumer group** và tập partition ổn định:

- Lúc **10:00**, tổng lag được ghi nhận là **100.000 offset**.
- Trong 20 phút tiếp theo, producer ghi trung bình **500 record/s**, consumer xử lý/commit tiến độ tương đương trung bình **400 record/s**.
- Giả định không có rebalance, không có record được bỏ qua hoặc xử lý lại ảnh hưởng cách đếm, các tỷ lệ ổn định trong cửa sổ và mỗi record gắn với một bước offset phù hợp để dùng phép tính xấp xỉ.

Lượng backlog tăng xấp xỉ:

```text
net_backlog_growth = (input_rate - committed_rate) * duration
                   = (500 - 400) record/s * (20 * 60) s
                   = 120.000 record

estimated_lag_at_10_20 = 100.000 + 120.000
                        = 220.000 offset (xấp xỉ)
```

**Diễn giải:** hệ thống đang nhận nhanh hơn xử lý, vì vậy backlog tăng. Số 220.000 chỉ là ước lượng trong giả định bài toán; trong Kafka thật cần đo lag từ offset của từng partition, không quy đổi chính xác record và offset khi còn những cơ chế lưu trữ/commit khác.

Nếu ở thời điểm 10:20 ta cải thiện thông lượng tiêu thụ thực tế lên **700 record/s**, trong khi producer tiếp tục **500 record/s**, tốc độ giảm backlog lý thuyết là **200 record/s**:

```text
estimated_catch_up = 220.000 / (700 - 500)
                   = 1.100 s
                   = 18 phút 20 giây
```

Ước tính này chỉ dùng để **lập kế hoạch capacity trong điều kiện giả định ổn định**; không phải cam kết ETA thực tế. Hiệu năng sẽ thay đổi theo phân phối partition, throttle, batch overhead, checkpoint, sink và sự kiện đến muộn.

### 10.1. Khoanh vùng bằng tương quan

Giả sử quan sát thêm:

| Thành phần | Quan sát giả định | Nhận định tiếp theo |
|---|---|---|
| Kafka brokers | Disk còn nhiều chỗ, produce/fetch latency ổn, không có offline partition | Chưa thấy bằng chứng rõ cho nghẽn broker |
| Spark driver | CPU và heap ổn, không có restart | Driver chưa phải nút thắt ưu tiên |
| Spark executors | P95 task duration và disk spill tăng mạnh ở một số executor | Ưu tiên xem skew/shuffle, memory và disk |
| Warehouse | Query queue thấp, write latency ổn | Sink chưa có dấu hiệu bão hòa |
| Silver/Gold | `max(event_time)` tụt dần so với thời gian hiện tại, Gold sắp trễ deadline | Đã có ảnh hưởng tới dữ liệu cần xử lý |

Từ đây, hướng điều tra là Spark stage và phân phối task, kích thước partition, key skew, nguồn dữ liệu mới thay đổi hay không. **Không tăng số broker trước** khi có bằng chứng broker thiếu capacity; cũng không xóa checkpoint chỉ để làm cho lag hiển thị về 0.

## 11. Runbook khi pipeline có dấu hiệu nghẽn

1. **Xác nhận ảnh hưởng:** pipeline/dataset nào, data interval nào, consumer nào, deadline/SLO gì, mức chất lượng nào đang vi phạm. Phân biệt cảnh báo telemetry missing với dữ liệu thật sự chậm.
2. **Đóng khung thời gian:** ghi thời điểm bắt đầu bất thường, deployment, thay đổi schema/config, autoscaling, broker reassignment và truy vấn nặng gần đó.
3. **Đi từ ngoài vào trong:** xem nguồn phát → broker request/disk/replication → consumer lag → driver/executor → storage/warehouse → lần publish Gold.
4. **Kiểm tra tài nguyên và lỗi:** phân biệt bão hòa, mất kết nối, quota, OOM, skew, shuffle spill, throttle, warehouse queue, commit conflict.
5. **Giảm thiểu ảnh hưởng có kiểm soát:** điều chỉnh concurrency/capacity khi có bằng chứng, tách workload cạnh tranh, xử lý query lỗi; không tự bỏ dữ liệu hay reset state.
6. **Đối soát đầu ra:** kiểm tra tiến độ replay, tính duy nhất, độ đầy đủ, chất lượng, watermark, snapshot và khả năng đáp ứng timeliness sau khắc phục.
7. **Ghi nhận sự cố:** lưu dashboard snapshot, log/event, ứng dụng và artifact version, root cause, thay đổi cấu hình, phạm vi dữ liệu và lần xác nhận khôi phục.

### 11.1. Ma trận giả thuyết và hành động

| Tín hiệu chính | Điều nên kiểm tra trước | Điều tránh làm khi chưa xác minh |
|---|---|---|
| Driver OOM / GC dài | `collect`, số task, heap, overhead, logs | Chỉ tăng memory không giới hạn |
| Executor spill và skew | Stage/task distribution, shuffle, join keys, disk | Tăng mọi executor đồng loạt mà không đo |
| Broker under-replication | Broker/node health, disk/network, ISR, controller state | Xóa topic hoặc thay retention tùy tiện |
| Lag tăng nhưng broker ổn | Consumer processing rate, Spark batch, sink, rebalance | Reset group offset/checkpoint để “xóa lag” |
| Warehouse query queue lớn | Query cạnh tranh, capacity, lịch job, admission | Tắt các kiểm thử chất lượng để ra dữ liệu nhanh |
| Object store nhiều file nhỏ | File size, compaction plan, table snapshot, query planning | Xóa thủ công file dữ liệu của table format |
| Gold đã cập nhật nhưng KPI sai | Contract, run metadata, quality tests, lineage | Công bố thành công chỉ vì job `SUCCESS` |

## 12. Bài thực hành: thiết kế giám sát end-to-end

Giả sử hệ thống `orders_pipeline` gồm:

| Thành phần | Cấu hình học tập | Điều kiện vận hành |
|---|---|---|
| Kafka topic `orders.completed` | 8 partition, một consumer group `orders-silver` | Broker phải sẵn sàng, lag không tăng kéo dài |
| Spark Structured Streaming | 1 driver, 4 executor ban đầu, có dynamic allocation | Viết `silver.orders`, có checkpoint được bảo vệ |
| Lakehouse Silver | Bảng có `order_id`, `amount`, `currency`, `event_time` | `order_id` không null, bản ghi không trùng theo grain đã định |
| dbt + warehouse | Build `gold.fct_orders` từ Silver mỗi ngày | Gold kiểm thử đạt và sẵn sàng trước hoặc đúng **08:00 Asia/Ho_Chi_Minh** |
| Dashboard BI | Đọc Gold | Chỉ dùng lần phát hành đã đạt quality gate |

Trong buổi sáng ngày 16/12/2026, bạn có các quan sát giả định sau:

- Từ **07:20 tới 07:40**, Kafka lag tăng từ **24.000** lên **84.000 offset**.
- Kafka broker request latency ổn định, không có offline partition; broker disk khoảng **45%** dung lượng.
- Driver CPU không tăng bất thường, không restart; một số executor có disk spill cao và các task cuối stage kéo dài.
- Job dbt của Gold chưa bắt đầu vì điều phối yêu cầu Silver cập nhật đủ kỳ và đạt kiểm thử.
- Producer ghi trung bình **300 record/s** trong cửa sổ; giả sử phép tăng lag phản ánh chênh lệch thực giữa lượng ghi và tiến độ commit, không có thay đổi partition/rebalance đáng kể.

**Yêu cầu:**

1. Vẽ luồng và đặt ít nhất **ba chỉ số** cho Spark driver, **năm chỉ số** cho executors, **ba chỉ số** cho Kafka brokers, **ba chỉ số** cho warehouse/lakehouse và **hai SLI dữ liệu**.
2. Tính tốc độ tích lũy lag trung bình từ 07:20 tới 07:40, suy ra tốc độ commit trung bình theo các giả định đã nêu. Nêu rõ đơn vị.
3. Giải thích vì sao chưa nên kết luận Kafka broker là nút thắt và cần kiểm tra thêm những metric nào ở Spark.
4. Đề xuất hai cảnh báo **warning** và hai cảnh báo **critical** với ngưỡng/điều kiện duy trì, owner và runbook.
5. Mô tả các bước xử lý khi deadline 08:00 có nguy cơ bị vi phạm; nêu quy tắc không xuất bản Gold khi test critical chưa đạt.
6. Thiết kế cách nối `spark_application_id`, Kafka `consumer_group`, `data_interval`, `dbt run_id`, snapshot Gold và commit code vào hệ thống telemetry, tránh gắn ID nhiều biến động làm metric label.

### Gợi ý tự đối chiếu

Theo giả định của bài:

```text
lag_growth = 84.000 - 24.000 = 60.000 offset
duration   = 20 * 60 = 1.200 giây
net_rate   = 60.000 / 1.200 = 50 offset/giây (xấp xỉ)
estimated_consumer_commit_rate = 300 - 50
                               = 250 record/giây (xấp xỉ)
```

Phép suy luận `250 record/giây` hợp lệ **chỉ dưới giả định quy đổi offset và record, không có bước commit/replay đặc biệt**. Ngoài bài tập, đo tốc độ consumer thực tế từ ứng dụng và offset theo partition; không mặc định công thức trên cho mọi Kafka workload.

Hướng điều tra hợp lý là xem phân phối thời gian task, shuffle read/spill, GC, memory overhead, input data skew và số executor pending. Khi Silver chưa đạt, dbt Gold bị chặn theo dependency là **hành vi bảo vệ chất lượng**, không phải tự động là lỗi của warehouse. Bản phát hành được coi hoàn tất khi Silver và Gold đạt kiểm thử, đúng data interval, và Gold thực sự được cung cấp đúng hạn.

## 13. Checklist trước khi đưa pipeline vào production

- [ ] Có sơ đồ producer → broker → Spark driver/executor → storage/warehouse → Gold và danh sách owner.
- [ ] Tài nguyên driver, executor, broker, storage và warehouse có metric CPU, memory, disk/network, queue/latency, error phù hợp.
- [ ] Theo dõi Kafka lag theo group/partition, producer/consumer rates và streaming progress, không đánh đồng lag với freshness.
- [ ] Spark có event log, log lỗi, số task/stage, GC, spill, skew và trạng thái autoscaling để điều tra.
- [ ] Warehouse/lakehouse có query queue/execution, errors, table/snapshot metadata, file size và dấu hiệu commit conflict khi phù hợp.
- [ ] Có data SLI/SLO về freshness, timeliness và chất lượng được nối với resource alerts.
- [ ] Định danh môi trường, workload, job, consumer group, dataset, code/config version và data interval có thể truy ngược giữa hệ thống.
- [ ] Metric labels có cardinality được kiểm soát, logs được sàng lọc dữ liệu nhạy cảm, retention và quyền truy cập phù hợp.
- [ ] Cảnh báo phân mức, có điều kiện duy trì, owner, liên kết dashboard và runbook; telemetry missing được xử lý riêng.
- [ ] Runbook đã diễn tập cho OOM, skew, lag tăng, broker lỗi, warehouse queue và dữ liệu Gold trễ/sai chất lượng.
- [ ] Sau sửa lỗi có bước đối soát dữ liệu, xác minh checkpoint/snapshot và ghi lại nguyên nhân gốc cùng bằng chứng khôi phục.

**Điểm cần nhớ:** Driver điều phối, executor xử lý, broker trung chuyển sự kiện và kho dữ liệu lưu/phục vụ kết quả. Theo dõi đúng tài nguyên ở mỗi lớp giúp tìm nguyên nhân nghẽn, nhưng mục tiêu cuối cùng vẫn là **dữ liệu đúng, đủ và sẵn sàng đúng hạn cho consumer**. Quan sát pipeline chỉ có giá trị khi các đồ thị tài nguyên liên kết được với lần chạy, phiên bản mã, chất lượng và tác động thực tế lên dữ liệu.
