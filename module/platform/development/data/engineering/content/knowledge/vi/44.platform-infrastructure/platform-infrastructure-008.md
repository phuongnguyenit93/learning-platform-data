# Thiết lập quota, lịch bảo trì và theo dõi khả năng mở rộng

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Phân biệt **capacity**, **quota**, **reservation**, **request**, **limit**, **rate limit**, **concurrency limit** và **autoscaling**, tránh coi tất cả là một giới hạn tài nguyên.
2. Thiết lập chính sách quota theo môi trường, domain, data product và lớp workload, bảo vệ pipeline quan trọng khỏi tải backfill, query tùy ý hoặc retry hàng loạt.
3. Lập kế hoạch bảo trì hạ tầng data platform có **cửa sổ thay đổi, người phụ trách, biện pháp an toàn, đường quay lui và kiểm thử sau bảo trì**.
4. Ước lượng backlog khi dừng ingestion/streaming, tốc độ bắt kịp sau phục hồi và điều kiện lưu log đủ dài để không mất dữ liệu.
5. Theo dõi **khả năng mở rộng** qua throughput, queue wait, CPU/memory, storage I/O, Kafka lag, query concurrency, chất lượng dữ liệu và chi phí; thiết lập cảnh báo có hành động.
6. Đề xuất scale-up, scale-out, autoscale hoặc điều chỉnh lịch khi dung lượng và concurrency tăng, đồng thời tôn trọng giới hạn từ cloud/on-prem, SLO và ngân sách.
7. Kiểm chứng bằng bài thực hành phân chia slot Spark, lên lịch bảo trì và tính thời gian replay.

Trong module **DATA_ENGINEERING**, nền tảng xây dựng kho dữ liệu/lakehouse, thu thập dữ liệu theo lô hoặc thời gian thực, xử lý bằng **Spark, dbt**, điều phối tác vụ và thực hành DataOps. Khi nhiều nhóm chia sẻ cluster, warehouse, broker hoặc object storage, hạ tầng có thể hết tài nguyên **trước khi** job báo lỗi. Quota giúp quản lý việc sử dụng công bằng; bảo trì giúp duy trì khả năng vận hành an toàn; quan sát năng lực phục vụ giúp dự báo khi nào phải mở rộng. Cả ba phải được thiết kế cùng **SLO chất lượng, độ tươi dữ liệu, ngân sách và phương án phục hồi**.

> **Lưu ý phạm vi:** Các quota, tốc độ xử lý, thời lượng, mức cảnh báo và số liệu trong bài đều là **ví dụ giả định**, không phải giới hạn mặc định của Kubernetes, Spark, Kafka, Delta Lake, một SQL warehouse hoặc nhà cung cấp cloud. Cú pháp cấu hình được đánh dấu là minh họa khi không phải cấu hình thực thi trực tiếp. Phải kiểm chứng giới hạn/khả năng của phiên bản dịch vụ và workload thực tế trước khi áp dụng production.

## 1. Từ tài nguyên vật lý đến cam kết dữ liệu

Một data product không chỉ “dùng CPU”. Đường đi phổ biến:

~~~mermaid
flowchart LR
    S["Nguồn Booking / CDC"] --> K["Broker / Connector"]
    K --> BR[("Bronze raw")]
    BR --> SP["Spark batch / stream"]
    SP --> SI[("Silver")]
    SI --> DB["dbt / SQL transform"]
    DB --> GO[("Gold")]
    GO --> BI["SQL Serving / BI"]
    OR["Orchestrator + queue"] -. "điều phối" .-> SP
    OR -. "điều phối" .-> DB
    CAT["Catalog + IAM"] -. "metadata/quyền" .-> SI
    MON["Observability + Cost"] -. "SLI / capacity" .-> OR
    MON -. "SLI / capacity" .-> BI
~~~

Một job Gold có thể chậm vì:

- Spark không có executor slot để được xếp lịch.
- CPU còn rảnh nhưng **shuffle disk, network hoặc memory** là điểm nghẽn.
- Object storage có quá nhiều file nhỏ làm tăng request, metadata operations hoặc listing latency.
- SQL warehouse đang có quá nhiều truy vấn đồng thời; query nằm chờ trong hàng đợi.
- Ingestion đủ compute nhưng CDC log bị đầy hoặc connector nhận giới hạn API.
- Catalog hoặc IAM bị throttle; thao tác đọc metadata thất bại.
- Job bị retry do upstream schema lỗi; scale-out chỉ tạo thêm lần thất bại.

**Khả năng mở rộng là thuộc tính end-to-end**, không phải số máy đang bật. Một Spark cluster tăng từ 10 lên 20 executors chưa chắc làm Gold nhanh gấp đôi khi khối lượng bị skew hoặc giới hạn bởi nguồn đọc.

### 1.1. Thuật ngữ nền tảng

| Thuật ngữ | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Capacity** | Mức tài nguyên/dịch vụ có thể cung cấp trong điều kiện xác định | 12 worker slots hoặc 2.000 events/s duy trì |
| **Quota** | Phần tối đa một tenant/workload có thể yêu cầu/sử dụng | Product A tối đa 5 worker slots |
| **Reservation** | Phần được dành hoặc bảo vệ cho nhu cầu ưu tiên | Dành 3 slots để ingestion không bị backfill lấn |
| **Request** | Tài nguyên workload đề nghị scheduler cấp | Một executor yêu cầu 2 CPU và 8 GiB RAM |
| **Limit** | Mức tài nguyên được phép tiêu thụ tối đa | Capping CPU/memory/container hoặc query timeout |
| **Concurrency limit** | Số tác vụ hoặc truy vấn chạy đồng thời tối đa | Tối đa 4 job backfill |
| **Rate limit** | Số thao tác/bytes trong một đơn vị thời gian | 500 API requests/s |
| **Burst allowance** | Cho phép vượt ngưỡng nền trong thời gian có kiểm soát | Batch ưu tiên mượn slots đang rảnh |
| **Fair share** | Cơ chế phân bổ khi nhiều nhóm cạnh tranh | Phân chia compute theo trọng số/priority |
| **Autoscaling** | Thay tài nguyên theo tín hiệu và policy | Tăng worker khi queue chờ dài |
| **Backpressure** | Giảm tốc/điều tiết đầu vào khi downstream không theo kịp | Consumer giảm tốc, nguồn lưu buffer hợp lệ |

**Quota không đảm bảo tài nguyên đã sẵn có.** Một project được phép tối đa 20 executors vẫn có thể chỉ được cấp 6 nếu toàn cluster thiếu capacity. Ngược lại, **reservation** muốn có ý nghĩa phải được scheduler hoặc cơ chế cấp phát thực thi, không chỉ là con số trong bảng kế hoạch.

### 1.2. Bốn tầng giới hạn có thể cùng chặn một job

1. **Quota nhà cung cấp/vùng:** giới hạn instance, vCPU, network, API hoặc warehouse capacity theo account/region.
2. **Capacity cluster/pool:** số node và tài nguyên CPU, RAM, disk, network thực sự có.
3. **Quota namespace/team:** quyền sử dụng của môi trường hoặc nhóm trong scheduler.
4. **Quota workload/job:** executor count, task concurrency, query max time, retry count hoặc admission policy.

Một job chỉ chạy được khi **tất cả tầng liên quan đều cho phép**. Khi scale thất bại cần biết tầng nào chặn thay vì tăng cấu hình ở nơi không có tác dụng.

## 2. Thiết kế quota theo dịch vụ và mục đích

### 2.1. Ma trận quota phù hợp data platform

| Dịch vụ/lớp | Quota cần cân nhắc | Điều xảy ra khi chạm ngưỡng |
| --- | --- | --- |
| **Spark batch** | Concurrent jobs, executors, vCPU, memory, max runtime | Chờ scheduler, bị từ chối, bị kill hoặc chậm tùy cơ chế |
| **Spark streaming** | Reserved executors, state-store disk, trigger interval, max ingestion rate | Lag tăng, backlog và nguy cơ hết source retention |
| **Kafka/CDC** | Broker quotas, partitions, retention, connector concurrency, producer/consumer rate | Throttle, lag, lỗi publish hoặc nguy cơ gap |
| **Object storage/lakehouse** | Dung lượng/quota nội bộ, request throughput, file count, API rate | I/O chậm, request throttling, metadata operations tăng |
| **SQL warehouse** | Max queries, concurrent slots, per-user/group cost/run time | Query queue dài, timeout hoặc bill tăng |
| **Orchestrator** | Active DAG runs, pool slots, retries, parallelism | Task chờ, vượt deadline, scheduler overload |
| **Catalog/metastore** | API rate, connections, transactions, metadata size | Bảng không load được hoặc DDL/commit chậm |
| **Logs/monitoring** | Ingestion rate, retention, cardinality, sampling theo policy | Tăng phí hoặc mất khả năng quan sát |
| **Backup/maintenance** | I/O budget, concurrent copy, số tác vụ compaction | Tranh chấp tài nguyên với pipeline production |

Không áp dụng cùng một quota máy móc cho mọi môi trường. **Development sandbox** có thể được đặt hard cap để kiểm soát chi phí; **production CDC** cần ưu tiên đảm bảo lưu lượng và kế hoạch khi chạm giới hạn, không tùy ý dừng mà làm mất dữ liệu do log hết retention.

### 2.2. Tạo lớp ưu tiên bảo vệ dịch vụ

Một chính sách minh họa:

| Lớp | Workload | Ưu tiên | Hành động khi thiếu capacity |
| --- | --- | --- | --- |
| **P0** | CDC/streaming ingestion trọng yếu, control/audit theo nghĩa vụ | Rất cao | Giữ reservation, điều tra nghẽn ngay |
| **P1** | Gold theo giờ phát hành, transform cần cho SLA | Cao | Dùng phần capacity đã bảo vệ, hoãn tác vụ không thiết yếu |
| **P2** | Backfill, compaction, rebuild, batch không có deadline gần | Trung bình | Xếp hàng, chia partition, chạy ngoài peak |
| **P3** | Notebook, ad hoc query, thực nghiệm, môi trường dev | Thấp | Throttle, quota nhỏ, có thể tạm dừng |

Đây là **chính sách quy hoạch**, không phải bảo đảm scheduler sẽ tự preempt task. Preemption có thể làm mất tiến độ Spark stage hoặc kích hoạt retry tốn kém. Cần cấu hình và kiểm thử fairness, priority và việc dừng tác vụ **an toàn, có checkpoint/idempotency**, đặc biệt với streaming.

### 2.3. Công thức ngân sách capacity

Nếu một slot xử lý bền vững \(q\) GB/giờ trong benchmark đại diện, workload cần xử lý \(D\) GB trong \(T\) giờ và muốn không vượt mức sử dụng mục tiêu \(u\), số slot tối thiểu ước lượng là:

\[
N_{\min}=\left\lceil\frac{D}{T \times q\times u}\right\rceil,\qquad
0<u\leq 1.
\]

**Ví dụ:** một Spark worker slot đo được 200 GB/giờ ở tải benchmark; job cần xử lý 900 GB trong 2 giờ, chọn mục tiêu sử dụng tối đa 75%.

\[
N_{\min}=\left\lceil\frac{900}{2\times200\times0{,}75}\right\rceil
=\lceil3\rceil=3\ \text{slots}.
\]

Đây chỉ là **ước lượng thô** nếu throughput gần tuyến tính và không có bottleneck mới. Với 3 slots, năng lực theo mục tiêu 75% là \(3\times200\times0{,}75=450\) GB/giờ, vừa đủ 900 GB trong hai giờ theo lý thuyết. Trong production nên thử thêm skew, shuffle, startup delay, retries, job overlap và capacity bị giảm trong bảo trì; “vừa bằng ngưỡng” thường không phải mức dự phòng thoải mái.

### 2.4. Quota cứng, mềm và khả năng mượn tài nguyên

- **Hard quota:** workload vượt quota bị từ chối/đưa vào hàng chờ hoặc giới hạn theo engine. Phù hợp bảo vệ cluster, ngăn một nhóm chiếm hết tài nguyên.
- **Soft quota:** ngưỡng hoạt động bình thường; có thể được cho mượn capacity khi rảnh. Cần quy tắc thu hồi khi workload ưu tiên cao xuất hiện.
- **Reservation/minimum guarantee:** phần bảo đảm nếu nền tảng đủ sức cung cấp; cần kiểm chứng cơ chế thực tế.
- **Burst quota:** mở rộng tạm theo khung thời gian hoặc có phê duyệt, có thể kèm budget cap và alert.

Nên thể hiện **cả minimum/reservation và maximum**, không chỉ maximum. Nếu cứ “ai đến trước dùng trước”, một backfill P2 có thể giữ toàn bộ executors đúng giờ job Gold P1 cần chạy.

### 2.5. Chính sách quota dạng khai báo

Ví dụ sau là **hợp đồng chính sách nội bộ minh họa**, không phải cấu hình chạy trực tiếp của Kubernetes, YARN, Databricks, Airflow hay nhà cung cấp nào:

~~~yaml
policy_id: data-platform-capacity-prod
version: 3
environment: prod
capacity_pool: shared-spark-east
capacity:
  total_worker_slots: 20
  reserved_for_platform_critical: 4
workload_classes:
  critical_ingestion:
    priority: P0
    reserved_slots: 4
    max_concurrent_jobs: 6
    protection: no_opportunistic_preemption
  gold_scheduled:
    priority: P1
    max_worker_slots: 10
    admission_deadline_minutes: 15
  backfill:
    priority: P2
    max_worker_slots: 4
    max_concurrent_jobs: 2
    allowed_windows:
      - low_traffic
  development:
    priority: P3
    max_worker_slots: 2
    idle_shutdown_minutes: 30
owner: data-platform-capacity
alerts:
  queue_wait_p95_minutes: 10
  worker_slots_used_percent: 85
  ingestion_lag_minutes: 5
~~~

Để áp dụng thật phải ánh xạ policy này thành cấu hình của **scheduler**, **compute pool**, **orchestrator**, **broker** và **IAM/budget** tương ứng; nên kiểm tra admission và recovery bằng một workload thử. Tổng các mức `max_worker_slots` có thể cao hơn capacity nếu chúng là **giới hạn cho các lớp có thể không đồng thời**, nhưng tổng reservation bắt buộc phải được kiểm tra với số tài nguyên khả dụng.

### 2.6. Ví dụ ResourceQuota của Kubernetes

Nếu dùng Spark on Kubernetes, một giới hạn Kubernetes theo namespace có thể được biểu diễn như sau. Đây là **ví dụ API ResourceQuota** mang tính minh họa, phải kiểm tra đơn vị và hỗ trợ của cluster:

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: analytics-batch-quota
  namespace: analytics-batch
spec:
  hard:
    requests.cpu: "80"
    limits.cpu: "160"
    requests.memory: 256Gi
    limits.memory: 512Gi
    pods: "120"
~~~

**Điểm quan trọng:**

- `ResourceQuota` là trần theo namespace, **không cấp sẵn** 80 CPU hoặc bảo đảm pod được schedule.
- `requests.cpu` và `limits.cpu` là tổng các request/limit bị quản lý theo namespace; kube-scheduler vẫn phụ thuộc node capacity, taints/tolerations, topology và tài nguyên đã dùng.
- Quota namespace không thay thế **Spark dynamic allocation**, memory overhead, executor lifecycle, các giới hạn pool của orchestrator hay chính sách ưu tiên.
- Thêm quota thường cần `LimitRange` hoặc quy tắc default requests/limits để mọi workload có giá trị nhất quán.
- Container có thể bị CPU throttling hoặc OOM nếu cấu hình limit/overhead không phù hợp; tăng quota namespace không sửa lỗi skew hay memory leak.

## 3. Phân bổ quota công bằng và tránh “noisy neighbor”

### 3.1. Một nhóm không được chặn toàn bộ nhóm khác

“Noisy neighbor” xảy ra khi một workload tiêu thụ tài nguyên chung vượt phần hợp lý khiến consumer khác suy giảm. Với data platform, biểu hiện có thể là:

- Job backfill đọc hàng TB cùng lúc, khiến SQL warehouse phục vụ dashboard tăng p95 latency.
- Một nhóm tạo hàng nghìn file nhỏ/partitions làm catalog hoặc object listing chậm cho cả cluster.
- Notebook chạy Spark executors nhàn rỗi nhiều giờ trong khi batch có deadline phải xếp hàng.
- Truy vấn BI không có giới hạn scan hoặc timeout sử dụng slot của các báo cáo quan trọng.
- Job lỗi retry liên tục làm nghẽn scheduler, log storage và traffic egress.

Biện pháp nên phối hợp **giới hạn, reservation, admission và cơ chế đo đúng nguồn gây tải**:

| Tình huống | Giới hạn nên cân nhắc | Tín hiệu kiểm chứng |
| --- | --- | --- |
| Backfill chèn giờ Gold | Pool priority P1/P2, concurrent jobs, allowed window | Gold lateness, queue wait, P2 backlog |
| SQL chạy rất lâu | Query timeout/scan policy, warehouse workgroups, cost controls | Query p95/p99, rejected/throttled count |
| Streaming bị đói executor | P0 reservation, stream-specific pool | Input lag, watermark delay, event loss risk |
| Notebook/cluster nhàn rỗi | Idle shutdown, ephemeral cluster policy, per-user quota | Idle compute-hours, cost, chạy lại thành công |
| Log quá nhiều | Controlled log level, cardinality guard và retention | GB/day, alert loss, audit integrity |
| Catalog bị quá tải | DDL concurrency, metastore rate controls | Catalog p99, failed commit, lock waits |

**Không giảm tài nguyên ngẫu nhiên để đạt chi phí thấp** nếu điều đó khiến CDC mất retention, phá SLO hoặc làm đội khác không thể truy vấn dữ liệu. Quota phải có owner có thể điều chỉnh khi workload/mục tiêu thay đổi.

### 3.2. Quản lý burst và yêu cầu ngoại lệ

Một quy trình yêu cầu tăng quota nên có:

1. **Ai yêu cầu:** nhóm và data product, liên hệ khi sự cố.
2. **Vì sao:** sự kiện kinh doanh, backfill, phát hành hoặc lưu lượng tăng thực.
3. **Mức cần tăng:** resource và đơn vị rõ ràng; từ bao nhiêu lên bao nhiêu.
4. **Thời hạn:** bắt đầu, kết thúc, tự thu hồi, timezone.
5. **Ảnh hưởng:** chi phí dự báo, tác động lên P0/P1, khả năng broker/storage và SLO.
6. **Kết quả thử:** dữ liệu benchmark, kiểm thử retry/rollback và monitoring.
7. **Phê duyệt:** platform/cost owner và data product owner theo chính sách.

Nếu workload mới cần quota lâu dài, không nên mãi sử dụng “temporary override”. Hãy cập nhật **capacity plan**, benchmark, bản đồ phụ thuộc và policy version.

## 4. Thiết lập lịch bảo trì không phá cam kết dữ liệu

Bảo trì là thay đổi chủ động nhằm vá lỗi, nâng cấp, thay phần cứng, thay quota hoặc dọn dữ liệu. Một **maintenance window** là khoảng thời gian được phê duyệt để thực hiện thay đổi; nó **không** có nghĩa có thể bỏ qua yêu cầu đúng dữ liệu, riêng tư hoặc phục hồi.

### 4.1. Các loại bảo trì data platform

| Loại | Ví dụ | Rủi ro chính |
| --- | --- | --- |
| **Hạ tầng** | OS/kernel patch, nâng Kubernetes/node, thay ổ, update network | Mất node, mất đường kết nối hoặc gián đoạn scheduler |
| **Compute/data engine** | Nâng Spark/runtime, SQL warehouse, connector | Không tương thích checkpoint, thư viện, serializer hoặc SQL |
| **Streaming/CDC** | Broker patch, partition migration, connector restart | Lag tăng, mất offset hoặc lỗi replay |
| **Lakehouse/storage** | Compaction, snapshot expiration, vacuum/cleaner theo định dạng | I/O tranh chấp, mất lịch sử cần restore/time travel |
| **Catalog/IAM** | Upgrade metastore, policy, token/key rotation | Không đọc được bảng/metadata hoặc quyền bị lệch |
| **Orchestration** | DAG/scheduler migration, retry policy, worker upgrade | Chạy trùng, chạy thiếu, lệch cron/timezone |
| **Backup/DR** | Copy dữ liệu, rotation, restore drill | Tranh chấp I/O, nguy cơ dùng bản backup chưa hợp lệ |
| **Security** | Patch khẩn, thay certificate, chặn credential | Cần thời gian xử lý nhanh nhưng vẫn phải có backout |

Đối với Delta/Iceberg/Hudi, compaction và dọn lịch sử phiên bản có semantics riêng. Không dùng một lệnh **VACUUM/expire snapshots** như giải pháp chung; phải xét reader đang chạy, checkpoint, retention, rollback window và quyền riêng tư.

### 4.2. Chọn cửa sổ dựa vào luồng dữ liệu, không chỉ giờ ít người dùng

Ví dụ giả định:

~~~text
00:00–03:00  Nguồn Booking tiếp tục phát CDC
03:00–04:00  Spark Silver transform
04:00–05:00  dbt Gold model
05:00–06:00  DQ validation + publish
08:00        Dashboard ngày trước phải sẵn sàng
~~~

Một khung giờ 02:00–03:00 có vẻ ít truy vấn BI nhưng **CDC vẫn hoạt động** và Silver cần input trước 03:00. Nếu bảo trì broker/connector 02:00–03:00, phải đánh giá khả năng catch-up, log retention và thời điểm Silver bắt đầu. Nếu không thể bắt kịp, nên chọn kỹ thuật rolling maintenance hoặc sửa lịch dependency đã được duyệt; không mặc định rạng sáng là “an toàn”.

**Cần xem lịch của cả producer, platform và consumer**, bao gồm:

- Mốc chốt số liệu và timezone của dashboard, báo cáo tài chính, ML feature publishing.
- Thời điểm nguồn có batch lớn, CDC peak, partner export và nightly backup.
- Công việc có hạn lưu log/checkpoint ngắn hoặc phụ thuộc một nguồn không replay được.
- Lịch cao điểm, mùa vụ, blackout window và mốc phát hành sản phẩm.
- Các công tác bảo trì khác trong cùng miền lỗi; tránh nâng cấp **hai** đường dự phòng đồng thời.

### 4.3. Không phải bảo trì nào cũng cần dừng dịch vụ

- **Rolling upgrade:** lần lượt bảo trì node/broker/worker khi hệ thống hỗ trợ và có quorum/capacity dự phòng; kiểm thử leader election, availability và rebalance.
- **Blue/green:** dựng môi trường/pool mới, chạy thử, chuyển lưu lượng có kiểm soát, giữ đường quay lại.
- **Drain/quiesce:** ngừng nhận job mới, để job đang chạy kết thúc hoặc checkpoint và commit an toàn.
- **Maintenance không cần downtime:** một số thay đổi storage/catalog có thể thực hiện khi dịch vụ vẫn chạy nhưng có thể gây tăng latency; cần đo SLO chứ không suy từ “online change”.
- **Hard stop có kế hoạch:** chỉ khi cần và đã dự liệu backlog, replay, ảnh hưởng consumer và thông báo.

Trong streaming, **dừng job không đồng nghĩa dừng nguồn**. Nếu nguồn vẫn publish, backlog phải được lưu ở broker/source theo retention được kiểm chứng. Nếu nguồn không thể buffer đầy đủ, phương án dừng có thể gây mất dữ liệu.

## 5. Tính backlog và cửa sổ bắt kịp sau bảo trì

Giả sử:

- Nguồn tiếp tục phát với tốc độ \(r_{\mathrm{in}}\) event/giây trong lúc consumer dừng.
- Consumer dừng trong \(D\) giây.
- Sau khi chạy lại, tốc độ tiêu thụ duy trì \(r_{\mathrm{out}}\) event/giây, trong khi nguồn vẫn phát \(r_{\mathrm{in}}\).

Backlog hình thành:

\[
B=r_{\mathrm{in}}\times D.
\]

Khi \(r_{\mathrm{out}}>r_{\mathrm{in}}\), thời gian bắt kịp xấp xỉ:

\[
T_{\mathrm{catchup}}=\frac{B}{r_{\mathrm{out}}-r_{\mathrm{in}}}.
\]

Nếu \(r_{\mathrm{out}}\le r_{\mathrm{in}}\), backlog **không giảm bền vững** theo mô hình ổn định này: phải tăng capacity, giảm tốc nguồn nếu được phép hoặc thay đổi kế hoạch. Công thức giả định event gần như đồng đều và một consumer xử lý sự kiện có chi phí tương đương; trong hệ thống thực cần xét partition skew, log compaction, duplicate, retry và per-partition offsets.

### 5.1. Ví dụ số liệu

Nguồn phát **2.500 event/giây**. Consumer dừng **90 phút** (5.400 giây). Sau bảo trì, hệ thống có thể xử lý ổn định **7.000 event/giây** trong khi nguồn vẫn phát 2.500 event/giây.

\[
B=2500\times5400=\mathbf{13.500.000\ events}.
\]

\[
r_{\mathrm{net}}=7000-2500=4500\ \mathrm{events/s}.
\]

\[
T_{\mathrm{catchup}}=13.500.000/4500=3000\ \mathrm{s}
=\mathbf{50\ phút}.
\]

Tổng thời gian kể từ lúc dừng đến khi bắt kịp theo mô hình lý tưởng là **90 + 50 = 140 phút (2 giờ 20 phút)**. Nếu log nguồn/broker giữ **8 giờ**, thời lượng này dưới 8 giờ, nhưng **không tự chứng minh đủ an toàn**: retention có thể tính theo thời điểm tạo từng bản ghi, dung lượng cũng có giới hạn, cần headroom cho phát hiện lỗi, tái cân bằng, retry và tình huống consumer chậm hơn dự kiến.

**Phân biệt:** Dữ liệu có thể không bị mất vì log còn đầy đủ (RPO thực tế sau phục hồi có thể rất tốt), nhưng **freshness SLO** vẫn có thể bị vi phạm trong 140 phút. Không báo “không downtime” chỉ vì dashboard cũ vẫn truy vấn được.

### 5.2. Cửa sổ giữ log và độ an toàn

Một giới hạn bảo thủ để quy hoạch:

\[
\mathrm{Retention\ safety\ budget} >
D + T_{\mathrm{catchup}} + T_{\mathrm{detection/retry}} + \mathrm{margin}.
\]

Đây là **cách kiểm tra sơ bộ có biên an toàn**, không phải điều kiện đủ cho mọi Kafka/CDC system. Retention có thể bị chi phối bởi **thời gian, dung lượng hoặc compaction**; với CDC source, log gốc có thể bị dọn độc lập với broker. Cần kiểm tra **offset/LSN sớm nhất còn truy cập** đối với mọi partition tại thời điểm chạy lại, đặc biệt những partition bị lệch tải.

### 5.3. Bảo trì gần lịch chạy Gold

Nếu Gold phải publish lúc 08:00, một cửa sổ bảo trì dẫn tới catch-up kết thúc 07:45 chỉ còn **15 phút** cho Silver transform, dbt Gold, DQ và cutover; thường không thể chấp nhận nếu các bước này cần hơn 15 phút. Cần lập **critical path thực tế**:

~~~text
Source log available
  -> CDC replay / lag về ngưỡng
  -> Silver commit
  -> dbt/Spark Gold build
  -> DQ + metric regression
  -> Serving refresh / consumer smoke test
  -> Khẳng định dashboard đạt SLO
~~~

Kế hoạch tốt phải tính **deadline ở cuối chuỗi**, không chỉ thời điểm broker trở lại hoạt động.

## 6. Quy trình bảo trì: trước, trong và sau

### 6.1. Preflight – trước khi chạm hệ thống

1. Xác định **change ID**, phạm vi, lý do, owner/on-call, các hệ thống và consumer chịu ảnh hưởng.
2. Ghi phiên bản hiện tại: code/connector/runtime/catalog, quota, topology, configuration, run ID và dashboard baseline.
3. Chọn maintenance window, **cửa sổ cấm thay đổi (blackout)** và phương pháp rolling/blue-green/drain.
4. Thử **khả năng quay lui**: artifact cũ, DDL, snapshot, checkpoint/offset audit, backup có thể restore, retention còn đủ.
5. Tính backlog, catch-up time, headroom và tác động tới mốc publish; có kế hoạch nếu SLO không đạt.
6. Dừng/hoãn các P2/P3 job không cần thiết, nhưng giữ P0/P1 hoặc chuẩn bị cơ chế buffer/replay đã chứng minh.
7. Chuẩn bị **acceptance tests**: sample event, truy vấn Silver/Gold, data quality, IAM, BI và latency.
8. Có phê duyệt của owner dữ liệu và đội vận hành; thông báo chính xác phạm vi ảnh hưởng và các giới hạn.

### 6.2. Execute – thực hiện có chốt chặn

1. Đặt hệ thống vào chế độ bảo trì phù hợp: **khóa job mới**, drain tasks, checkpoint và xác nhận transaction đã commit.
2. Ghi **watermark/offset/LSN** trước thay đổi theo từng source/partition, không chỉ một số tổng.
3. Thực hiện thay đổi theo từng đợt nhỏ nếu có thể; ghi thời điểm/version và theo dõi quorum, node health, broker lag, job failures.
4. Sau từng đợt, chạy smoke tests và so sánh chỉ số baseline; nếu vượt rollback threshold thì **dừng mở rộng rollout**.
5. Không xóa checkpoint, reset offset hoặc dọn snapshot chỉ vì job không khởi động; phải điều tra trạng thái nguồn–checkpoint–sink.
6. Nếu cần rollback, dựa vào manifest và runbook đã thử, tránh chuyển về cấu hình cũ **không còn đọc được state mới**.

### 6.3. Verify – hoàn tất theo tiêu chí dịch vụ

- **Control plane:** scheduler, catalog, IAM, secrets, API/quota hoạt động và có quyền đúng.
- **Data plane:** event ingestion tiếp tục, backlog giảm với tốc độ dự kiến, không có gap/lặp bất thường; Spark/dbt chạy được.
- **Data quality:** schema, not-null, uniqueness, metric reconciliation và output versions đúng.
- **Serving:** BI/API truy vấn thành công, cache/materialized view được làm mới khi cần.
- **Performance:** queue wait, p95 query latency và job runtime không vượt ngưỡng đã duyệt.
- **Security:** negative permission tests, audit và dữ liệu nhạy cảm không bị lộ qua log/tác vụ bảo trì.
- **Capacity:** quota/reservation sau đổi vẫn phù hợp; workload ưu tiên cao không bị starvation.
- **Recovery:** backup/restore point và đường rollback còn dùng được sau khi thay đổi.

Chỉ đóng change khi đã có bằng chứng, người duyệt và trạng thái của phần còn nợ. Nếu service vẫn hoạt động nhưng performance chưa đạt, nên ghi **PARTIAL/DEGRADED** chứ không tự coi bảo trì đã hoàn tất trọn vẹn.

### 6.4. Runbook tối thiểu

~~~yaml
# Hợp đồng bảo trì minh họa, không phải cấu hình chạy tự động.
change_id: CHG-DATA-2026-018
environment: prod
affected_services:
  - spark-compute-pool
  - cdc-consumers
owner_group: data-platform-oncall
maintenance:
  start_at_utc: "2026-12-18T01:00:00Z"
  end_at_utc: "2026-12-18T02:30:00Z"
  method: rolling_with_drain
  blackout_conflict_checked: true
guardrails:
  max_ingestion_lag_minutes: 5
  gold_deadline_at_utc: "2026-12-18T08:00:00Z"
  minimum_log_retention_hours: 8
  rollback_on:
    - source_log_gap
    - consumer_contract_failure
    - unbounded_backlog_growth
preflight:
  last_good_artifact_ref: restricted://releases/spark-last-good
  checkpoint_manifest_ref: restricted://ops/checkpoints/pre-change
  rollback_runbook_ref: restricted://runbooks/spark-rollback
verification:
  owner_signoff_required: true
  incident_if_deadline_missed: true
status: PLANNED
~~~

Mốc thời gian, ngưỡng và URI đều là **ví dụ**. Nếu cửa sổ bảo trì dự kiến làm ingestion lag >5 phút, đây là **vi phạm SLO đã dự báo**, cần được phê duyệt/ghi nhận và có cơ chế thông báo theo quy định; không nên đặt giá trị 5 phút như thể bảo trì tự động được miễn ngưỡng. Trong trường hợp có yêu cầu vận hành nghiêm ngặt, phải thiết kế rolling hoặc active standby để duy trì lag.

## 7. Theo dõi khả năng mở rộng: đo nơi bị nghẽn trước khi mua thêm tài nguyên

### 7.1. Các chỉ số nhiều tầng

| Lớp | SLI/metric | Dấu hiệu cần chú ý |
| --- | --- | --- |
| **Business/consumer** | Gold freshness, dashboard p95, tỷ lệ báo cáo đúng hạn | Người dùng đã chịu ảnh hưởng |
| **Scheduler** | Pending/running jobs, queue wait p95/p99, deadline misses | Admission/capacity không đủ |
| **Spark compute** | Executor CPU/memory, GC, shuffle read/write, spill, skew, task retries | Cần tối ưu job hoặc tăng compute |
| **Streaming/CDC** | Event lag, source offset gap, watermark delay, throughput, consumer restarts | Bắt kịp không kịp nguồn |
| **SQL/BI** | Query concurrency, queue time, p95/p99 latency, bytes scanned, failed queries | Warehouse/slot hoặc query plan nghẽn |
| **Storage/lakehouse** | GB thực tế, file count/size, IOPS/API errors, commit latency, compaction backlog | I/O hoặc metadata bottleneck |
| **Network** | Throughput, saturation, retransmission, egress, cross-zone latency | WAN/network giới hạn workload |
| **Catalog/IAM** | Metadata API latency, throttle, failed auth và lock waits | Control plane chặn data plane |
| **Reliability** | RPO/RTO drill, error budget, rollback time | Mở rộng nhưng thiếu resilience |
| **FinOps** | USD/job, USD/GB xử lý, idle hours, forecast budget | Tài nguyên tăng nhanh hơn giá trị |

**Không đánh giá capacity chỉ qua CPU%.** CPU thấp nhưng số job pending cao có thể do quota thấp, memory requests lớn, scheduler constraints hoặc thiếu disk; CPU cao nhưng latency/SLO vẫn đạt và cluster có headroom ổn định chưa chắc đòi hỏi mở rộng ngay.

### 7.2. Tách nguyên nhân bão hòa

| Triệu chứng | Kiểm tra trước tiên | Hành động có thể phù hợp |
| --- | --- | --- |
| Queue chờ lâu nhưng CPU nhàn | Quota namespace, reservation, node selectors, task dependency | Sửa admission/quota/priority |
| CPU cao, throughput không tăng khi thêm executor | Skew, serial tasks, source limits, shuffle/network | Tối ưu partition/join, giảm data movement |
| Memory OOM hoặc spill lớn | Dataset size, executor memory, shuffle/aggregation plan | Tối ưu query, memory/partition sizing |
| Stream lag tăng dần | Arrival rate, max consumer throughput, partition skew | Scale consumer nếu partition cho phép; xử lý bottleneck |
| Gold trễ dù Silver đúng hạn | dbt/SQL concurrency, warehouse queue và model regressions | Query optimization, incremental model, warehouse capacity |
| Object storage I/O chậm | File size/count, API rate, prefix contention, compaction | Quản lý file nhỏ, điều chỉnh layout/throughput |
| Query p95 tăng khi có backfill | Shared warehouse/compute isolation, cache churn | Tách pool, quota P2, lịch off-peak |
| Chi phí tăng mà số event không đổi | Idle clusters, retry, log volume, duplicate scans | Tối ưu, tag owner, kiểm soát retry |

Một metric có thể có nhiều nguyên nhân. Cần **truy vết input versions, code revision, run ID, lịch deploy và thay đổi quota** trước khi đưa ra quyết định tăng tài nguyên.

### 7.3. Mô hình sức chứa và headroom

Với năng lực \(C\) và nhu cầu \(L\) cùng đơn vị trong cùng khoảng thời gian:

\[
\text{Utilization}=\frac{L}{C}\times100\%,\qquad
\text{Headroom}=\frac{C-L}{C}\times100\%.
\]

Ví dụ workload trung bình 600 GB/giờ trên pool đạt 800 GB/giờ trong benchmark tương ứng thì utilization **75%**, headroom **25%** theo throughput.

Không hiểu 25% headroom này là bảo đảm có thể tăng 25% lưu lượng *mà vẫn giữ cùng mục tiêu utilization*. Để tiếp tục không vượt 75%, capacity mới khi tải tăng 25% lên 750 GB/giờ phải là \(750/0{,}75=1000\) GB/giờ.

Nếu cần chịu một node bị mất trong rolling maintenance, đo **capacity N−1** chứ không chỉ capacity lúc mọi node đều hoạt động. Kết quả còn phụ thuộc network, storage, control plane và khả năng rebalance.

## 8. Kế hoạch mở rộng: vertical, horizontal và autoscaling

### 8.1. Scale up, scale out và tối ưu trước khi mở rộng

| Chiến lược | Lợi ích | Giới hạn/rủi ro |
| --- | --- | --- |
| **Scale up** (node lớn hơn) | Có thêm RAM/CPU cho task lớn | Đắt, giới hạn một node, có thể làm tăng blast radius |
| **Scale out** (nhiều node/slot) | Phân tán task, thuận lợi dữ liệu phân vùng | Skew, shuffle, network/catalog có thể giới hạn |
| **Autoscale** | Co giãn theo lịch/tín hiệu, giảm idle | Startup time, thrash, quota/budget/availability giới hạn |
| **Tách pool** | Cách ly streaming/BI với backfill | Tốn base capacity, cần vận hành nhiều pool |
| **Tối ưu logic** | Giảm scan/shuffle, incremental dbt, file compaction | Cần kiểm thử schema/metric, có chi phí thay đổi |
| **Điều chỉnh lịch** | Tránh job chạy trùng peak, tận dụng giờ rảnh | Phải giữ deadline, timezone và nguồn log retention |

Trong Spark, dynamic allocation có thể điều chỉnh số executor nhưng **không tự tăng giới hạn Kubernetes/cloud account**. Trong SQL warehouse, autoscaling có thể chỉ tăng cụm/warehouse theo cách nhà cung cấp hỗ trợ, không tự sửa một truy vấn thiếu partition pruning.

### 8.2. Chọn tín hiệu autoscale có ý nghĩa

Một autoscaling policy nên xét nhiều tín hiệu:

- **Lag/queue wait:** tín hiệu trực tiếp nhu cầu chưa được xử lý.
- **CPU và memory:** giúp biết compute đang bận nhưng không đủ một mình.
- **Throughput và input rate:** tránh scale khi queue tăng do upstream lỗi hoặc số liệu đo sai.
- **Job deadline và priority:** Gold gần SLA cần khác với backfill không gấp.
- **Startup/cooldown:** tránh liên tục thêm/xóa node khi job burst hoặc cơn spike ngắn.
- **Min/max capacity và quota:** bảo đảm P0/P1 có đủ, tránh runaway cost.
- **Cost & budget:** có cảnh báo và phê duyệt cho việc vượt giới hạn.

Ví dụ chính sách **minh họa**:

~~~text
IF queue_wait_p95 > 8 min for 3 successive windows
AND worker_utilization > 75%
AND no known upstream schema incident
AND current_slots < allowed_quota
THEN scale_out_by_2_slots (subject to budget and cooldown)

IF utilization < 35% for 60 min
AND no P0/P1 reservation is endangered
AND active_jobs_can_finish_safely
THEN scale_in_gradually
~~~

Quy tắc trên không tự chạy ở hệ thống nào; cần triển khai bằng autoscaler/orchestrator thực và kiểm thử. Đặc biệt phải chặn **scale-in gây kill job có state**, phá checkpoint hoặc làm mất khả năng đáp ứng spike dự kiến.

### 8.3. Forecast theo nhu cầu và độ lệch

Lưu lượng dữ liệu có thể thay đổi theo ngày, thời điểm, mùa vụ hoặc đợt migration. Một capacity review nên có:

1. Dự báo growth của source (events/s, GB/ngày) và peak-to-average ratio.
2. Kế hoạch product (consumer mới, mô hình BI/ML mới, backfill đột xuất).
3. Thời gian job p95/p99, queue wait, retry, data quality và cost.
4. Ràng buộc hạ tầng: per-region quotas, số node, storage throughput, network và retention.
5. Tình huống N−1, mất một AZ/worker, rolling maintenance và DR.
6. Kịch bản **chuyển giá trị forecast thành yêu cầu capacity**, có biên an toàn và ngân sách.

Không coi xu hướng trung bình là đủ để cấp capacity cho peak. Nếu độ trễ cấp node là 15 phút còn spike kéo dài 5 phút, autoscale phản ứng muộn có thể không cứu được SLO; có thể cần **scheduled pre-scaling** hoặc giữ warm capacity.

## 9. Dashboard và cảnh báo phục vụ quyết định

### 9.1. Một dashboard capacity hữu ích

~~~text
Data platform capacity | prod | last 24h

Business outcomes:
  ingestion_freshness_p95       3.2 min     target <= 5 min
  gold_publish_deadline_miss   0           target = 0
  failed_data_quality_runs     0           target = 0

Capacity:
  worker_slots_total           20
  worker_slots_allocated       17
  p0_reserved_slots             4
  queue_wait_p95                6 min
  spark_shuffle_spill          120 GiB
  cdc_consumer_lag_p95          90 s
  sql_query_latency_p95         4.0 s

Risk and cost:
  quota_denials_last_hour       2
  idle_compute_hours           14 h
  backfill_waiting_tasks       5
  cost_forecast_vs_budget     +4.5%
~~~

Số liệu chỉ là ví dụ. Một dashboard đáng tin cần cùng mốc thời gian, đơn vị, nguồn metric và version cấu hình; gắn nhãn `environment`, `data_product`, `workload_class`, `pool`, `region` ở mức cardinality phù hợp. Không biến từng request ID thành metric label gây bùng nổ series; run ID thích hợp hơn ở trace/log và drill-down.

### 9.2. Cảnh báo có owner và cách xử lý

| Cảnh báo | Điều kiện minh họa | Tác vụ đầu tiên |
| --- | --- | --- |
| **CDC lag** | p95 lag >5 phút trong hai cửa sổ đo liên tiếp | Kiểm tra source/input rate, consumer health và log retention |
| **Gold deadline risk** | P1 job đang chờ và thời gian dự báo vượt deadline | Giải phóng P2/P3, xác nhận capacity và liên hệ owner |
| **Quota denials spike** | Số job bị từ chối tăng nhanh | Xác định quota tầng nào và request được phép |
| **Worker saturation** | >85% trong thời gian kéo dài kèm queue tăng | So bottleneck và demand, chuẩn bị scale |
| **SQL p95 degraded** | p95 >SLO, concurrent queries đang cao | Kiểm tra warehouse queue, query plan, isolate workload |
| **Storage metadata pressure** | File count/commit latency tăng, DQ bắt đầu trễ | Kiểm tra job tạo file nhỏ, compaction window |
| **Maintenance backlog risk** | Ước lượng catch-up vượt log retention hoặc Gold deadline | Dừng thay đổi, mở capacity/replay theo runbook |
| **Cost anomaly** | Forecast vượt budget hoặc compute idle tăng | So lịch chạy, retry, scale policy, thông báo FinOps |

**Cảnh báo chỉ có ích khi có người chịu trách nhiệm, runbook và tiêu chí kết thúc.** Không đặt alert ồ ạt cho mọi spike CPU nếu không gắn với queue, lag, SLO hoặc rủi ro dữ liệu.

### 9.3. Dùng error budget và dữ liệu thực tế để quyết định

Nếu freshness SLO là **99% số phút trong tháng dưới 5 phút** theo định nghĩa đã duyệt, thì với tháng 30 ngày:

\[
30\times24\times60=43200\ \text{phút}.
\]

Phần không đạt cho phép theo tỷ lệ là:

\[
(1-0{,}99)\times43200=432\ \text{phút}.
\]

Đó là **432 phút theo cách đo số phút phù hợp**, không tự động là “được phép dừng toàn bộ pipeline 432 phút”. Cần kiểm tra quy định loại trừ downtime theo hợp đồng, cách aggregate SLI, độ chính xác của mẫu và việc freshness lag có kéo dài sau khi job khôi phục. Nếu một lần bảo trì gây ảnh hưởng lớn, còn phải xét mục tiêu khác như RPO, data loss và deadline Gold.

## 10. Quản trị thay đổi quota và bảo trì theo DataOps

### 10.1. Liên kết policy, manifest và lineage

Một thay đổi quota có thể khiến cùng mã Spark chạy lâu hơn hoặc phân vùng khác do số executors thay đổi. Khi so kết quả giữa các lần chạy, nên lưu:

~~~yaml
# Metadata minh họa; không phải schema của orchestrator.
run_id: booking-gold-20261216-001
data_product: booking_analytics
workload_class: P1
quota_policy_version: 3
compute_pool: shared-spark-east
resource_allocation:
  requested_worker_slots: 5
  allocated_worker_slots: 4
  queue_wait_seconds: 270
code_revision: "<observed-git-sha>"
input_versions:
  - "silver.booking_events@<version>"
output_commit: "gold.booking_daily@<version>"
quality_status: PASSED
sla_deadline_status: PASSED
~~~

Không điền các placeholder thành bằng chứng thực tế. Lưu **quota policy version, requested/allocated resources, run ID và input/output versions** giúp biết một run chậm vì cấu hình hạ tầng hay vì dữ liệu tăng. Không nhất thiết lưu mọi container metric vào manifest; có thể trỏ tới metric/trace retention theo chính sách.

### 10.2. RACI thực hành

| Quyết định/tác vụ | Accountable | Responsible | Consulted/Informed |
| --- | --- | --- | --- |
| Chính sách capacity/quota chung | Platform owner | Platform/SRE | Data product owners, Finance |
| SLO ingestion/Gold | Data product owner | Platform + analytics theo lớp | Producer/domain owner |
| Thay đổi slot/warehouse quota | Platform capacity owner | Platform | Workload owner, FinOps |
| Bảo trì broker/compute/catalog | Platform operations owner | On-call/SRE | Producer, analytics, security |
| Backfill vượt quota bình thường | Data product owner | Data engineering | Platform, consumer chịu ảnh hưởng |
| Incident sau maintenance | Incident commander theo quy trình | Các on-call liên quan | Business/consumer owner |
| Xác nhận metric sau bảo trì | Analytics/business metric owner | Data engineer/analytics | Platform |

Một change ticket nên liên kết:

- **Why:** nguyên nhân tăng quota/bảo trì và mức độ ưu tiên.
- **What:** cấu hình trước/sau, môi trường, impacted assets và policy version.
- **When:** cửa sổ và mốc deadline, timezone.
- **Validation:** dữ liệu thử, SLO, metric regression, RPO/RTO nếu phù hợp.
- **Backout:** đường quay lui, actor, điều kiện kích hoạt và thời gian dự kiến theo diễn tập.
- **Evidence:** run IDs, dashboard links, input/output dataset versions và phê duyệt.

### 10.3. Những sai lầm cần tránh

| Sai lầm | Hậu quả | Biện pháp |
| --- | --- | --- |
| Quota tối đa được hiểu là tài nguyên bảo đảm | Job quan trọng vẫn không schedule được | Đo capacity và dùng reservation thực sự |
| Không phân biệt critical và backfill | P2 chiếm compute làm Gold trễ | Class priority, pool, admission và lịch |
| Tăng executors khi bottleneck là nguồn hoặc shuffle skew | Chi phí tăng nhưng throughput không tăng | Profile job và chỉ số nhiều tầng |
| Bảo trì dựa duy nhất vào giờ ít query | CDC backlog gây mất deadline hoặc hết log | Tính critical path và retention |
| Chỉ kiểm tra “pod/job chạy” sau upgrade | Dữ liệu sai hoặc BI thiếu quyền | End-to-end quality + consumer smoke test |
| Xóa checkpoint để job stream khởi động | Lặp/mất event, lệch sink commit | Offset manifest và replay idempotent |
| Autoscaling không giới hạn | Cost tăng ngoài budget, chiếm tài nguyên P0 | Min/max, quota, cooldown, budget alerts |
| Scale-in bất ngờ khi Spark/stream state còn hoạt động | Retry, mất tiến độ, tăng lag | Graceful drain, checkpoint, policy theo workload |
| Mọi metric đều có label run_id | Cardinality bùng nổ, giám sát quá tải | Label ổn định, trace/run logs riêng |
| Bảo trì xong không đo catch-up | SLO và log retention bị vi phạm âm thầm | Backlog burn-down và gate xác nhận |

## 11. Bài thực hành: quota và bảo trì Spark/CDC cho hai data product

### 11.1. Dữ kiện tình huống

Một nền tảng dữ liệu giả định phục vụ **Booking Analytics** và **Search Analytics**. Cả hai chạy batch Spark trên cùng pool, có CDC ingestion liên tục. Dữ liệu và job thuộc module Data Engineering; không có workload khác ngoài mô tả.

**Pool compute:**

- Bình thường có **12 worker slots**; mỗi slot đo được throughput bền vững **150 GB/giờ** trên loại dữ liệu batch giả định trong bài.
- Để giữ headroom, bài toán dùng mức **75% throughput danh nghĩa** của mỗi slot khi phân bổ cho batch, tức **112,5 GB/giờ/slot**.
- Có **3 slots reserved cho ingestion P0**, không được batch/backfill mượn.
- Mỗi slot chỉ được một workload sử dụng tại một thời điểm; không xét skew/startup overhead trong phép tính tối thiểu.
- **Bảo trì rolling** tạm làm mất **2 slots** của pool trong một cửa sổ 2 giờ. Phần còn lại vẫn hoạt động; reservation P0 = 3 slots không đổi.

**Các workload có thể chạy đồng thời trong hai giờ đầu của cửa sổ:**

| Workload | Lượng dữ liệu | Deadline tính từ khi bắt đầu | Ưu tiên |
| --- | ---: | ---: | --- |
| Booking Gold | 900 GB | 2 giờ | P1 |
| Search Gold | 450 GB | 3 giờ | P1 |
| Rebuild/backfill | 600 GB | 4 giờ, có thể dời | P2 |

**CDC và bảo trì khác:** trong một diễn tập khác không chồng với bài chia slots, CDC consumer dừng **90 phút** trong khi nguồn vẫn phát **2.500 event/giây**. Khi chạy lại, consumer có thể xử lý **7.000 event/giây**, đồng thời nguồn vẫn phát 2.500 event/giây. Log retention được xác minh là **8 giờ theo thời gian** và đủ dung lượng trong tình huống giả định; không có duplicate/retry hoặc partition skew trong phép tính sơ bộ. Quá trình phục hồi không có thêm trễ startup và mốc xử lý không trùng với deadline batch ở bảng trên.

**Yêu cầu người học:**

1. Tính số slot batch tối thiểu để Booking Gold, Search Gold và backfill đáp ứng deadline của riêng mình nếu chạy đủ thời lượng, với mục tiêu 75%.
2. Khi bình thường còn 9 slots sau reservation, cả ba công việc có thể chạy đồng thời ở mức slot tối thiểu không? Còn mấy slot trống?
3. Trong rolling maintenance còn 10 physical slots và phải giữ 3 slots ingestion. Có thể chạy cả ba workload đồng thời không? Đề xuất một lịch ưu tiên vẫn bảo đảm P1.
4. Trong diễn tập CDC, tính backlog và thời gian catch-up. Tổng thời gian từ lúc consumer dừng đến khi catch-up là bao lâu? Vì sao không được tự tuyên bố “RPO mất 140 phút”?
5. Nêu ít nhất **sáu chỉ số** cho dashboard và ba ngưỡng cảnh báo/điều kiện dừng bảo trì quan trọng.
6. Nếu CPU trung bình chỉ 40% nhưng Booking job chờ 20 phút, hãy nêu ít nhất ba nguyên nhân có thể khác thiếu vCPU và cách kiểm chứng.
7. Viết checklist preflight và post-check, tối thiểu bốn mục mỗi phần, trước khi kết thúc change.

### 11.2. Đáp án tự đối chiếu

**1. Mức batch hiệu dụng mỗi slot:** \(150\times0{,}75=\mathbf{112{,}5\ GB/giờ}\).

\[
N_{\mathrm{Booking}}=\left\lceil\frac{900}{2\times112{,}5}\right\rceil
=\lceil4\rceil=\mathbf{4}.
\]

\[
N_{\mathrm{Search}}=\left\lceil\frac{450}{3\times112{,}5}\right\rceil
=\lceil1{,}333...\rceil=\mathbf{2}.
\]

\[
N_{\mathrm{Backfill}}=\left\lceil\frac{600}{4\times112{,}5}\right\rceil
=\lceil1{,}333...\rceil=\mathbf{2}.
\]

Ba workload cần ít nhất **4 + 2 + 2 = 8 slots** nếu phải đồng thời đáp ứng deadline riêng, không tính thời gian bắt đầu trễ.

**2. Bình thường:** 12 − 3 reservation = **9 batch slots**, chạy 8 slots nên còn **1 slot**. Tuy nhiên Booking dùng 4 slots vừa đủ đúng mức 75%; khi có skew, startup hoặc throughput thấp hơn benchmark, cần thêm headroom hoặc bắt đầu sớm.

**3. Trong maintenance:** 12 − 2 = **10 physical slots**; giữ 3 cho P0, còn **7 batch slots**. Nhu cầu đồng thời 8 > 7, vì vậy không thể cấp cả ba theo mức tính. Giữ **Booking 4 + Search 2 = 6 slots** cho P1, còn 1 slot dự phòng; **hoãn backfill P2** đến sau bảo trì hoặc chạy lại ở cửa sổ được phê duyệt. Với giả định benchmark không đổi, Booking xử lý 900 GB trong 2 giờ; Search cần \(450/(2×112{,}5)=2\) giờ, vẫn trong deadline 3 giờ.

**4. CDC:** 90 phút = 5.400 giây. Backlog = \(2500×5400=\mathbf{13.500.000}\) events; tốc độ giảm backlog là \(7000−2500=4500\) event/giây, nên catch-up \(13.500.000/4500=\mathbf{3.000}\) giây = **50 phút**. Tổng **140 phút = 2 giờ 20 phút**. Không suy ra RPO mất 140 phút: nếu log đầy đủ và replay nhất quán, dữ liệu có thể được bắt kịp không mất vĩnh viễn; **freshness/availability** mới bị gián đoạn hoặc trễ. RPO thực tế phải đo theo điểm dữ liệu nhất quán có thể khôi phục.

**5. Chỉ số:** P0 lag, source retention margin, backlog, backlog burn-down rate, Spark slots total/allocated, queue wait p95, CPU/memory/spill, Gold publish lag, schema/data quality status, query latency p95 và USD/job. Cảnh báo/stop ví dụ: (a) còn ít retention hơn thời gian replay+margin đã duyệt; (b) P1 forecast completion vượt deadline; (c) consumer lag tăng thay vì giảm sau khôi phục hoặc có gap/duplicate phát hiện trong kiểm thử. Ngưỡng cụ thể phải dùng SLO/policy thực tế.

**6. CPU 40% nhưng queue chờ:** quota namespace/per-team bị chặn; memory request lớn không fit node; scheduler pool priority/reservation hoặc node affinity/taints; thiếu disk hoặc cluster quota vùng; task dependency chưa ready. Kiểm tra scheduler events, pending reasons, resource requests/limits, node allocatable, dependency DAG và query/compute metrics. Không tăng CPU mù.

**7. Preflight:** xác nhận change owner/consumer, lịch và blackout; đo P0/P1 workload cùng deadline; kiểm tra log retention/capacity catch-up; lưu artifact, quota policy, offset/checkpoint và backup; chạy dry-run/rollback rehearsal; thông báo và phê duyệt. Post-check: P0 lag giảm, không có gap/duplicate; Spark jobs và Gold đúng schema/metric; BI/API chạy được và freshness đạt; quota/reservation sau bảo trì đúng; kiểm tra IAM/log/cost; lưu run ID, input/output version, kết quả test và người sign-off. Không đóng change chỉ vì node trở lại healthy.

## 12. Checklist vận hành quota, bảo trì và khả năng mở rộng

- [ ] **Inventory:** đã biết pool, compute, streaming, storage, SQL, catalog, orchestration và owner?
- [ ] **SLO:** có mốc freshness/Gold deadline, query latency, data quality và RPO/RTO được duyệt?
- [ ] **Quota đa tầng:** phân biệt giới hạn cloud/cluster/namespace/job; reservation thực sự được scheduler thực thi?
- [ ] **Fairness:** P0/P1 có bảo vệ, P2/P3 có quota và chế độ mượn tài nguyên rõ ràng?
- [ ] **Admission:** giới hạn concurrent jobs, query runtime, retry và burst được kiểm thử?
- [ ] **Capacity forecast:** đo p95/p99, peak, headroom, N−1 và startup time, không chỉ CPU trung bình?
- [ ] **Maintenance:** có lịch theo producer→consumer, blackout, change owner, preflight và rollback?
- [ ] **CDC retention:** đã đo backlog, throughput sau phục hồi, khả năng replay và biên retention?
- [ ] **DataOps evidence:** quota version, code revision, input/output versions, run IDs và test results có thể truy vết?
- [ ] **Observability:** có dashboard đa tầng và alert dẫn đến hành động, tránh metric cardinality quá cao?
- [ ] **Cost:** quota/autoscaling có ngân sách, tag owner, cảnh báo chi phí và kiểm tra SLO sau tối ưu?
- [ ] **Post-change:** có kiểm thử chất lượng, serving, quyền, backlog burn-down, xác nhận của consumer và lịch đánh giá tiếp?

**Kết luận:** Quota tốt **bảo vệ năng lực phục vụ quan trọng và phân bổ tài nguyên công bằng**; bảo trì tốt **thay đổi hạ tầng mà vẫn kiểm soát dữ liệu, backlog và đường phục hồi**; giám sát khả năng mở rộng tốt **chỉ ra giới hạn thật trước khi quyết định tăng máy hoặc tăng ngân sách**. Kết hợp ba năng lực này với Spark, dbt, lakehouse, lineage và DataOps giúp nền tảng dữ liệu tăng trưởng có dự báo mà vẫn giữ được độ tươi, chất lượng và độ tin cậy của những sản phẩm dữ liệu đã có người dùng.
