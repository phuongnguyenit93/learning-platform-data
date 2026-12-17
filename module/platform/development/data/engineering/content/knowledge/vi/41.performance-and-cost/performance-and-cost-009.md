# Đánh giá autoscaling, lịch chạy và tài nguyên nhàn rỗi

Một pipeline Spark xử lý đơn hàng trong hai giờ mỗi đêm nhưng cluster được giữ ở trạng thái hoạt động cả ngày. Một hệ khác tự động thêm worker khi có backlog, song chi phí vẫn tăng vì mỗi lần scale-up mất nhiều phút, rồi scale-down diễn ra quá chậm. Trên warehouse, các job dbt hoàn thành nhanh nhưng một warehouse dành cho thử nghiệm vẫn chạy suốt cuối tuần. Cả ba tình huống đều đặt ra cùng một bài toán: **năng lực tính toán nào thực sự cần có, vào thời điểm nào, với mức chi phí nào mà vẫn đạt cam kết dữ liệu?**

Trong chương **Hiệu năng và chi phí** của module **DATA_ENGINEERING**, việc tối ưu không chỉ là giảm số máy. Cần thiết kế kho dữ liệu/lakehouse và luồng thu thập, biến đổi batch hoặc streaming đáp ứng **độ trễ, throughput, độ tươi, chất lượng và tính sẵn sàng** với tổng chi phí hợp lý. Các quyết định về autoscaling, lịch chạy và tài nguyên nhàn rỗi phải được đo bằng telemetry, kiểm thử trên tải đại diện và quản trị qua quy trình DataOps với dbt, Spark cùng công cụ điều phối.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **autoscaling**, **scheduling**, **auto-suspend/resume**, **right-sizing** và **scale-to-zero**; chỉ ra tầng nào thực sự được điều chỉnh.
2. Đo **mức sử dụng tài nguyên, thời gian nhàn rỗi, hàng đợi, throughput, runtime, freshness và chi phí trên một đơn vị đầu ra** mà không nhầm công suất cấp phát với công suất tiêu thụ.
3. Xây mô hình chi phí đơn giản theo **nút-giờ/compute-second**, đối chiếu với bảng giá và đơn vị tính phí thực tế.
4. Đánh giá tác động của scale-up/scale-down, cold start, giới hạn quota, skew và dynamic allocation đối với SLA pipeline.
5. Lập lịch batch, orchestration và warehouse theo thời điểm dữ liệu sẵn sàng, dependency và deadline của consumer; đánh giá trường hợp streaming cần luôn hoạt động.
6. Phát hiện nguồn chi phí nhàn rỗi, chọn biện pháp xử lý phù hợp và thiết kế thí nghiệm trước/sau có quality gate.
7. Trình bày phương án tối ưu bằng **dữ liệu đo, giả định, rủi ro, khả năng rollback và người chịu trách nhiệm**.

## 2. Ba đòn bẩy khác nhau: kích thước, thời gian và độ co giãn

**Right-sizing** điều chỉnh loại/cỡ máy, số executor, bộ nhớ, mức song song và cấu hình warehouse để giảm tài nguyên dư nhưng không làm thiếu tài nguyên ở điểm nghẽn.

**Scheduling** quyết định **khi nào khởi động, khi nào chạy, khi nào tạm dừng/tắt**. Nó hữu ích với batch, báo cáo định kỳ, môi trường phát triển và job có khoảng nhàn rỗi dài.

**Autoscaling** tự điều chỉnh số đơn vị tài nguyên theo tín hiệu tải và chính sách, trong một phạm vi min/max. Nó hữu ích khi nhu cầu biến thiên hoặc không thể biết chính xác trước. Autoscaling không tự bảo đảm chi phí thấp: cài min quá cao, scale-down muộn hoặc dùng metric không phù hợp có thể làm chi phí tăng.

| Cơ chế | Điều chỉnh gì? | Khi nào hữu ích? | Rủi ro chính |
| --- | --- | --- | --- |
| **Right-sizing** | Cỡ node, bộ nhớ/CPU, executor và concurrency | Tải ổn định, job thiếu hoặc thừa tài nguyên | Giảm cỡ làm tăng thời gian chạy, spill và retry |
| **Schedule start/stop** | Thời gian tồn tại của compute | Batch có lịch và deadline rõ | Dữ liệu đến trễ, start-up lâu, bỏ lỡ lịch |
| **Autoscale compute** | Số node/worker/warehouse capacity | Tải tăng giảm theo giờ, burst | Trễ scale-up, dao động scale, giới hạn quota |
| **Dynamic allocation** | Số Spark executor cho application | Số task biến động giữa các stage | Không cấp được node kịp, mất hiệu quả shuffle |
| **Auto-suspend/resume** | Trạng thái warehouse/session compute | Truy vấn theo đợt, thời gian im lặng dài | Cold start, session state, xung đột nhiều consumer |
| **Scale-to-zero** | Không còn compute tính phí khi không hoạt động, nếu nền tảng hỗ trợ | Workload gián đoạn và chịu được khởi động lại | Không phù hợp yêu cầu phản hồi liên tục hoặc state cần giữ |

**Một hệ thống có thể dùng đồng thời nhiều cơ chế.** Ví dụ, lịch của Airflow khởi tạo cluster lúc 02:00, Spark dynamic allocation tăng/giảm executor trong lúc xử lý, cluster autoscaler bổ sung node khi thiếu chỗ chạy executor, còn chính sách hạ tầng xóa cluster sau khi DAG hoàn tất. Cần đo hiệu quả **toàn chuỗi**, không bật một cờ rồi mặc định tối ưu hoàn tất.

### 2.1. Các tầng co giãn không đồng nghĩa nhau

~~~mermaid
flowchart TD
    A[Tải dữ liệu / backlog / truy vấn] --> B[Orchestrator và chính sách lịch chạy]
    B --> C[Ứng dụng Spark / dbt / ingestion]
    C --> D[Scheduler yêu cầu executor hoặc query slots]
    D --> E[Compute pool / warehouse / cluster autoscaler]
    E --> F[Node, VM, container hoặc capacity tính phí]
    F --> G[Job thực thi và dữ liệu đầu ra]
    G --> H[Run metrics, freshness, cost, quality]
    H --> B
    H --> D
~~~

**Spark dynamic allocation** quyết định bao nhiêu executor mà một Spark application muốn sử dụng. **Node autoscaler** quyết định có bao nhiêu node cho các workload chạy. Nếu thiếu node hoặc quota, yêu cầu executor tăng chưa chắc tạo thêm năng lực xử lý. Ngược lại, node đã cấp nhưng Spark không nhận task có thể vẫn tiếp tục bị tính phí.

Tương tự, một warehouse tự suspend không phải là toàn bộ data platform scale-to-zero: vẫn có thể tồn tại chi phí lưu trữ, dịch vụ quản lý, IP, endpoint, container phụ trợ, cache hoặc capacity cam kết. Không nói “chi phí bằng 0” khi mới dừng một thành phần compute.

## 3. Bắt đầu từ SLO dữ liệu, không phải biểu đồ CPU

Tối ưu chi phí mà không có **yêu cầu dịch vụ** dễ dẫn đến tiết kiệm giả. Một job được giảm từ tám worker xuống hai worker có thể ít tốn tiền theo giờ nhưng chạy quá deadline, khiến dashboard không có số liệu đúng lúc.

Các yêu cầu phải được xác định:

| Yêu cầu | Ví dụ minh họa | Vì sao quan trọng? |
| --- | --- | --- |
| **Freshness** | Silver chậm không quá 15 phút so với sự kiện nguồn | Streaming không thể tắt tùy ý suốt một giờ |
| **Completion deadline** | Bảng sales_daily cho ngày trước sẵn sàng trước 07:00 | Quyết định giờ chạy và khoảng dự phòng |
| **Throughput** | Xử lý 60 triệu sự kiện trong cửa sổ 2 giờ | Giới hạn năng lực tối thiểu |
| **Latency** | p95 end-to-end dưới 3 phút | Autoscaler phải phản ứng trước khi backlog vượt ngưỡng |
| **Reliability** | Khả năng retry và xử lý spike theo chính sách | Compute tối thiểu phải chịu được tình huống lỗi |
| **Quality** | Đối soát đủ khóa, không mất/trùng, contract đúng | Không được tăng tốc bằng cách bỏ validation |
| **Recovery** | Backfill 3 ngày lịch sử không cản pipeline live | Cần capacity, isolation và quota riêng |
| **Budget** | Ngân sách compute trong một kỳ | Là ràng buộc chi phí, không phải lý do bỏ SLO |

**Mọi ngưỡng trên là ví dụ**, cần được data product owner xác nhận. Với một pipeline có deadline cố định, phải tính ngược:

\[
t_{latest\_start}
=t_{deadline}-t_{startup}-t_{process,p95}-t_{validation}-t_{publish}-t_{buffer}
\]

Nếu dữ liệu nguồn chỉ sẵn sàng sau mốc tính được, không thể chỉ “chọn lịch tốt hơn” để đạt deadline; cần cải thiện xử lý, thay đổi thời điểm nguồn đến hoặc đàm phán lại SLA.

### 3.1. Dùng đúng phân vị, tránh chỉ dựa vào trung bình

Giả sử runtime trung bình của job là 75 phút nhưng các lần có dữ liệu lớn mất 140 phút. Nếu bắt đầu 05:30 cho deadline 07:00, trung bình có vẻ đạt nhưng các ngày cao điểm sẽ trễ. Nên nhìn **p50, p95, p99, tail latency**, đặc biệt với lịch có thời gian dự phòng nhỏ. Phân vị cần dựa trên tập chạy đại diện và được cập nhật khi khối lượng/tính chất dữ liệu đổi.

**Run duration = thời gian chờ tài nguyên + khởi động + chạy xử lý + ghi dữ liệu + validation + publish** trong phạm vi đo đã định. Nếu bỏ thời gian queue và provision khỏi metric, đánh giá autoscaling sẽ lạc quan.

## 4. Những metric cần thu thập để quyết định

Một dashboard hiệu năng/chi phí cần đủ cả **capacity, nhu cầu, thực thi, chất lượng và giá**.

| Metric | Đơn vị/phạm vi | Cách diễn giải |
| --- | --- | --- |
| **Provisioned node-hours** | Nút × giờ có tính phí | Chi phí compute cấp phát theo thời gian |
| **Executor/core-hours allocated** | Executor hoặc core × giờ cấp cho app | Cho biết mức cấp phát, chưa chắc là mức dùng |
| **CPU utilization** | % CPU được sử dụng trên capacity đã cấp | Thấp có thể do idle, I/O wait hoặc cấu hình task |
| **Memory used và peak** | GiB, tỷ lệ memory pressure | Dùng thấp kéo dài có thể dư; peak cao đe dọa OOM |
| **Task queue / pending executors** | Số task hoặc yêu cầu đang chờ, thời gian chờ | Cần scale-up hoặc điều chỉnh scheduler |
| **Input/output throughput** | Records/s, bytes/s, partitions/run | So với mục tiêu xử lý |
| **Job duration** | Phút, p50/p95/p99 | Có đạt deadline không? |
| **Startup/scale latency** | Giây hoặc phút | Cold start có ăn hết buffer? |
| **Shuffle spill, skew, retry** | Bytes, tỷ lệ task, retry count | Thêm node có thể không giải quyết đúng bottleneck |
| **Freshness và quality gates** | Phút trễ, tỷ lệ hợp lệ, PASS/FAIL | Tiết kiệm không được đánh đổi dữ liệu đúng |
| **Compute cost** | Đơn vị tiền/kỳ | Phải tách chi phí fixed, variable và dịch vụ phụ trợ |
| **Cost per successful output** | Tiền / triệu bản ghi hợp lệ, / data product hoặc / run | So cùng mức hạt, phiên bản logic và độ tin cậy |

### 4.1. Phân biệt allocated, used, billable và idle

Giả sử một cluster được cấp **100 core-giờ** trong kỳ, nhưng tổng CPU chạy thực chỉ **25 core-giờ**. **Mức sử dụng CPU trung bình trên capacity cấp phát** là 25%. Điều đó chỉ ra khả năng có dư tài nguyên, **không tự chứng minh 75 core-giờ có thể cắt đi**: job có thể đợi mạng/ổ đĩa, CPU đạt 100% trong khoảng ngắn, các task lệch nhau, hoặc bộ nhớ là giới hạn chính.

Một định nghĩa quản trị thường dùng:

\[
\operatorname{AllocatedCPUUtilization}
=\frac{\operatorname{UsedCPUCoreSeconds}}
{\operatorname{AllocatedCPUCoreSeconds}}\times100\%
\]

Với điều kiện cả tử và mẫu được tính trên **cùng khoảng thời gian và phạm vi**, không bao gồm tài nguyên được chia sẻ với tenant khác nếu chưa phân bổ rõ.

**Billable idle time** nên định nghĩa theo trạng thái năng lực có tính phí nhưng **không thực hiện công việc hữu ích** theo tiêu chí đã duyệt. Đây là metric cần kết hợp nhiều tín hiệu: ít hoặc không có task/query, queue rỗng, CPU/disk/network thấp, và hoạt động đó không thuộc **warm capacity** cần giữ vì SLO. Chỉ nhìn CPU dưới 10% rồi kết luận máy nhàn rỗi là quá đơn giản.

### 4.2. “Cluster đang chạy” chưa chắc “job đang chạy”

Các trạng thái cần tách:

1. **Provisioning:** node/warehouse khởi tạo, có thể bắt đầu bị tính phí.
2. **Warm but available:** đã sẵn sàng xử lý nhưng không có task, có thể có chủ đích để tránh cold start.
3. **Queued:** có task chờ nhưng capacity chưa sẵn sàng hoặc chưa được phân phối.
4. **Running:** task đang thực thi.
5. **Blocked/I/O-bound:** task đang chạy nhưng chờ shuffle, network, lock, metadata hoặc external API.
6. **Draining:** đợi task/commit hoàn tất trước khi thu nhỏ hoặc tắt.
7. **Stopped/suspended:** compute đã dừng; cần xác minh phần nào còn bị tính phí.

Phân loại đúng trạng thái giúp đề xuất khác nhau: **scale-down** cho warm dư; **tune shuffle** cho I/O-bound; **tăng concurrency hoặc scale-up** cho queue dài; **sửa lỗi pipeline** cho task retry liên tục.

## 5. Mô hình chi phí và đơn vị so sánh

Với node đồng giá và cách tính phí đơn giản theo thời gian:

\[
\operatorname{ComputeCost}
=\int_{t_0}^{t_1} n(t)\,p(t)\,dt
\]

Trong đó \(n(t)\) là số node đang bị tính phí tại thời điểm \(t\); \(p(t)\) là giá mỗi node-giờ. Nếu giá và số node cố định:

\[
\operatorname{ComputeCost}
=\operatorname{NodeHours}\times\operatorname{PricePerNodeHour}
\]

**Node-hours = tổng thời gian tính phí của từng node**, không phải chỉ số giờ đồng hồ. Tám node chạy hai giờ là **16 node-giờ**. Với máy có cỡ/giá khác nhau, cộng chi phí theo từng loại máy; với warehouse tính theo credits hoặc slot, dùng đơn vị giá đúng của nền tảng đó.

### 5.1. Tổng chi phí thực tế không chỉ có compute

Tùy nền tảng, tổng chi phí có thể gồm:

- Compute driver/worker hoặc warehouse.
- Storage, snapshot/time travel, checkpoint, backup và logging.
- Network egress/cross-zone/cross-region và external API.
- Dịch vụ quản lý, orchestration, metadata/catalog, streaming broker hoặc message queue.
- Read/write I/O, request count, serverless invocations hoặc truy vấn tính theo bytes processed.
- Tài nguyên cam kết/đã đặt trước, giá gián đoạn (spot/preemptible), thuế/chiết khấu và granularity tính phí.
- Chi phí retry, backfill, test CI/CD và tài nguyên dự phòng phục hồi.

Vì vậy phần trăm tiết kiệm từ ví dụ node-giờ là **tiết kiệm phần compute được mô hình hóa**, không nhất thiết là phần trăm giảm trên hóa đơn cloud tổng.

### 5.2. Chỉ số chi phí theo kết quả

Ví dụ:

\[
\operatorname{CostPerMillionValidRows}
=\frac{\operatorname{TotalAttributedRunCost}}
{\operatorname{ValidRowsPublished}/1{,}000{,}000}
\]

Nếu một run có chi phí 30 USD, xuất đúng 10 triệu bản ghi hợp lệ, thì **3 USD/triệu bản ghi hợp lệ**. Nếu giảm compute xuống 20 USD nhưng chỉ xuất 5 triệu bản ghi và 10% dữ liệu còn thiếu, chỉ số thay đổi phải được nhìn cùng **completeness và quality**; không thể gọi đó là tối ưu thành công chỉ vì chi phí mỗi run giảm.

Với output tổng hợp, số row có thể rất nhỏ dù xử lý lượng dữ liệu khổng lồ. Trong trường hợp đó, chọn đơn vị thích hợp hơn như **chi phí xử lý một TiB đầu vào, một business date đã xác minh, một triệu event hợp lệ hoặc một data product đạt SLO**. Giữ cùng định nghĩa giữa các phương án.

### 5.3. Chi phí nhàn rỗi ước tính

Với các khoảng thời gian đã được phân loại billable idle:

\[
\operatorname{IdleComputeCost}
=\sum_{i}\operatorname{IdleBillableNodeHours}_{i}
\times\operatorname{PricePerNodeHour}_{i}
\]

Metric này khác **tiết kiệm chắc chắn có thể đạt**. Có một phần idle là năng lực dự phòng cần thiết cho tính sẵn sàng, thời gian khởi động hoặc spike. Muốn coi là cơ hội tiết kiệm cần chứng minh **có thể tắt/thu nhỏ mà không vi phạm SLO và không phát sinh chi phí/rủi ro lớn hơn**.

## 6. Thu thập baseline trước khi bật autoscaling

Một đề xuất tốt phải có baseline đo trên nhiều chu kỳ nghiệp vụ:

| Câu hỏi | Bằng chứng cần xem |
| --- | --- |
| Trong ngày/tuần nào tải tăng? | Task timeline, arrival rate, dữ liệu theo giờ/thứ/ngày lễ |
| Bao nhiêu thời gian chỉ giữ node chờ việc? | Worker lifecycle, query/task concurrency, idle intervals |
| Chi phí đang nằm ở đâu? | Billable node-hours, warehouse usage, chargeback theo pipeline |
| Điểm nghẽn là CPU, memory, shuffle hay network? | Spark stage metrics, spill, skew, GC, I/O, retries |
| Có nhiều task cùng cần tài nguyên không? | DAG overlap, job queue, quotas, priority, fairness |
| Cold start và scale-up mất bao lâu? | Provision events, pending executor time, first-task start |
| Có tính sẵn sàng liên tục không? | SLA latency, backlog, hành vi khi restart, state/offset |
| Những ngày thất bại xử lý như thế nào? | Retry/backfill cost, deadline misses, incident logs |

Đừng chỉ đo một ngày bình thường rồi chọn ngưỡng autoscale. Nên có ngày cao điểm, cuối tuần, đầu tháng, những đợt backfill và các tình huống fail/retry nếu phù hợp. **Tách chi phí bình thường và chi phí bất thường nhưng cần được dự trù**, để không “tối ưu” bằng cách loại tất cả trường hợp xấu khỏi mẫu.

### 6.1. Nhìn timeline thay vì một giá trị trung bình

Một cluster có CPU trung bình 20% trong bốn giờ nhưng có thể chạy:

- 60 phút đầu: CPU 80%, queue dài.
- 180 phút còn lại: CPU 0% vì job đã hoàn tất nhưng cluster chưa được tắt.

Giảm số node trong giờ đầu có thể gây trễ; **tắt cluster trong 180 phút sau** mới là cơ hội tiết kiệm an toàn hơn. Trung bình 20% không nói rõ thời điểm cần capacity.

## 7. Đánh giá autoscaling theo vòng điều khiển

Autoscaler có ba thành phần: **tín hiệu quan sát**, **chính sách quyết định** và **hành động cấp/thu hồi tài nguyên**. Đánh giá phải nhìn toàn bộ vòng này và ảnh hưởng tới job.

### 7.1. Các tín hiệu autoscale phổ biến

| Tín hiệu | Phù hợp với | Điểm phải cẩn thận |
| --- | --- | --- |
| **CPU utilization** | Workload compute-bound, phân bố đều | Low CPU có thể là I/O bottleneck; CPU cao do GC |
| **Pending tasks/executors** | Spark application có backlog thực | Node có sẵn? Tài nguyên cần thời gian khởi tạo |
| **Queue depth / oldest message age** | Ingestion/streaming, worker theo hàng đợi | Một event nặng khác một event nhẹ, backlog cần ngữ cảnh |
| **Event-time lag / processing lag** | Stream có SLA freshness | Lag bị ảnh hưởng bởi nguồn, late events, clock skew |
| **Query concurrency/queue wait** | Warehouse, BI/analytics | Thêm capacity có thể bị giới hạn bởi lock/I/O |
| **Memory pressure / spill** | Spark join/aggregate lớn | Tăng số node không tự sửa skew hoặc partition quá lớn |
| **Scheduled demand** | Batch có lịch cố định | Tải thực tế và dữ liệu nguồn có thể trễ |

**CPU-based autoscaling không thay thế load testing.** Nếu một task đơn lẻ bị skew và chạy lâu, tăng hàng chục executor mới có thể không giúp gì vì chỉ một executor xử lý partition nặng. Cần phân biệt bài toán **phân phối công việc** và **số lượng tài nguyên**.

### 7.2. Cấu hình một bộ điều khiển cần rõ ràng

Các tham số nên được ghi vào cấu hình có version và review:

- **min/max capacity:** số node/executor tối thiểu, tối đa, kèm quota và ngân sách.
- **Scale-up trigger:** queue, CPU hoặc lag vượt ngưỡng bao lâu; có dự báo lịch không?
- **Scale-down trigger:** đã nhàn rỗi bao lâu; có work đang chạy/commit/checkpoint không?
- **Evaluation interval:** autoscaler quyết định với tần suất nào?
- **Cooldown/hysteresis:** tránh tăng giảm liên tục gây tốn thời gian khởi tạo.
- **Provisioning lead time:** thời gian từ khi quyết định đến lúc executor thực sự chạy task.
- **Failure behavior:** không cấp thêm được node thì backlog/SLA và cảnh báo xử lý ra sao?
- **Priority/fairness:** batch quan trọng không bị workload thử nghiệm chiếm hết quota.

### 7.3. Trễ scale-up và hiện tượng dao động

Giả sử backlog tăng lúc 02:00, nhưng VM cần 8 phút để sẵn sàng. Nếu job chỉ được phép hoàn tất sau 12 phút, autoscaling phản ứng sau khi backlog xuất hiện có thể quá muộn. Các hướng xử lý:

1. **Pre-warm theo lịch** trước đỉnh tải đã biết.
2. Duy trì **minimum capacity** đủ xử lý ban đầu khi yêu cầu latency rất gắt.
3. Sử dụng pool khởi tạo nhanh hơn hoặc cơ chế capacity reservation nếu phù hợp.
4. Điều chỉnh checkpoint/queue, backlog threshold và scale-up lead time theo dữ liệu quan sát.

Ngược lại, nếu scale-down sau 30 giây không có task nhưng job thường có khoảng nghỉ 45 giây giữa các stage, cluster có thể thu nhỏ rồi lại mở rộng liên tục (**thrashing**). Tiết kiệm không đến từ tối đa hóa số lần scale mà từ **mức sử dụng hiệu quả qua cả chu kỳ tải**.

### 7.4. Cluster autoscaler và Spark Dynamic Allocation

Ví dụ cấu hình Spark theo hướng minh họa:

~~~properties
spark.dynamicAllocation.enabled=true
spark.dynamicAllocation.minExecutors=1
spark.dynamicAllocation.initialExecutors=2
spark.dynamicAllocation.maxExecutors=12
spark.dynamicAllocation.schedulerBacklogTimeout=10s
spark.dynamicAllocation.executorIdleTimeout=120s
spark.dynamicAllocation.shuffleTracking.enabled=true
~~~

Ý nghĩa:

- Khi có công việc chờ đủ lâu, Spark có thể yêu cầu tăng executor đến ngưỡng cho phép.
- Executor không còn dùng đến có thể được thu hồi sau idle timeout, tùy trạng thái và cơ chế bảo toàn shuffle.
- **Shuffle tracking** là một trong những cơ chế hỗ trợ dynamic allocation; khả năng áp dụng, giá trị cấu hình và yêu cầu bảo toàn shuffle phụ thuộc **phiên bản Spark, cluster manager và môi trường triển khai**. Các hệ thống khác có thể dùng external shuffle service hoặc cơ chế decommission phù hợp.

**Cấu hình trên không phải khuyến nghị copy vào production.** Nếu autoscaler node không thể bổ sung capacity, executor yêu cầu tăng có thể tiếp tục pending. Nếu driver/node nền vẫn hoạt động, thu hồi executor cũng không có nghĩa toàn bộ cluster ngừng bị tính phí. Cần kiểm tra metrics và việc node được trả về nhà cung cấp thực tế.

### 7.5. Autoscale cho streaming có trạng thái

Với Structured Streaming, không chỉ nhìn input rate. Cần giám sát:

- **Input rate** và **processed rate** trong các micro-batch, backlog, end-to-end lag.
- **Trigger duration**, state store size, shuffle, watermark và late data.
- Áp lực checkpoint/commit và khả năng phát sinh duplicate khi retry.
- Khả năng tương thích giữa thay đổi số executor, phân vùng và stateful operations trên phiên bản Spark đang dùng.

Không dừng streaming job chỉ vì trong vài phút không có sự kiện nếu nó cần đáp ứng sự kiện đến bất kỳ lúc nào hoặc phải giữ kết nối/trạng thái. Nếu nguồn phát theo đợt và hệ thống cho phép **available-now/trigger theo lịch**, cân nhắc chuyển sang mô hình xử lý theo đợt; cần xác nhận SLA và khả năng khôi phục state trước.

## 8. Thiết kế lịch chạy để giảm khoảng chờ

Với batch, **lịch chạy** thường tạo tiết kiệm rõ ràng hơn autoscaling phức tạp khi chỉ có một vài cửa sổ xử lý ngắn.

### 8.1. Lập lịch từ data availability và deadline

Một bảng báo cáo cho ngày trước cần sẵn sàng lúc 07:00. Luồng phụ thuộc:

~~~mermaid
flowchart LR
    A[Producer chốt dữ liệu 01:30] --> B[Ingest 30 phút]
    B --> C[Spark transform 70 phút]
    C --> D[dbt build + tests 35 phút]
    D --> E[Validate/publish 15 phút]
    E --> F[Dashboard sẵn sàng trước 07:00]
~~~

Tổng thời gian xử lý dự kiến trong ví dụ là **150 phút (2 giờ 30 phút)** từ khi ingest bắt đầu, chưa tính cluster startup, chờ tài nguyên và buffer. Nếu nguồn hoàn tất 01:30, lịch chạy quá sớm có thể chỉ tạo cluster nhàn rỗi; lịch quá muộn làm giảm vùng đệm trước deadline.

Khi lập lịch, cần:

1. Xác định **data interval** được xử lý, không nhầm logical date với ngày thật job chạy.
2. Chờ tín hiệu **nguồn đủ dữ liệu** (dataset/event/partition readiness), thay vì chỉ dựa vào đồng hồ.
3. Tính **startup time, p95 runtime, validation, publish và buffer**.
4. Dùng **max active runs**, concurrency và dependency để tránh hai run cùng ghi một partition.
5. Xử lý **retry và catch-up**: backfill lịch sử cần pool/quota riêng hoặc thứ tự ưu tiên rõ.
6. Ghi timezone có định nghĩa, xử lý ngày đổi giờ ở khu vực có DST nếu có.
7. Tắt/auto-suspend compute sau run nếu kiến trúc và SLO cho phép, có cleanup khi task lỗi.

### 8.2. Schedule không đồng nghĩa cron thuần túy

Một lịch kiểu “02:00 mỗi ngày” chỉ nói thời điểm gọi job. Nó không chứng minh nguồn đã có đủ sự kiện của ngày trước, không tự xử lý retry, idempotency, kiểm tra data contract hoặc ràng buộc publish trước consumer deadline. Nên kết hợp **time-based trigger** và **data readiness/event-based dependency**.

Một mô tả workflow độc lập công cụ:

~~~yaml
pipeline: sales_daily
timezone: Asia/Ho_Chi_Minh
schedule: "02:00 daily"
data_interval: previous_business_day
dependencies:
  - orders_source_partition_ready
  - exchange_rate_snapshot_available
compute:
  mode: ephemeral_cluster
  startup_lead_minutes: 15
  autoscale:
    min_nodes: 2
    max_nodes: 8
  auto_terminate_after_success_or_failure: true
quality_gate:
  require_reconciled_order_count: true
  require_currency_contract: true
service_goal:
  publish_by_local: "07:00"
~~~

Đây là **pseudo-YAML minh họa**, không phải cú pháp hợp lệ của một orchestrator cụ thể. Các tham số như startup lead, min/max, auto-terminate phải được hiện thực trong khả năng của nền tảng và kiểm thử khi task bị hủy, thất bại hoặc retry.

### 8.3. Gộp job để giảm cold start hay tách job để tăng song song?

Gộp năm job nhỏ lên một warehouse vừa khởi động có thể giảm số lần resume và thời gian idle. Nhưng nếu gộp làm **xung đột tài nguyên, kéo dài critical path, giảm isolation hoặc tăng wait**, tổng chi phí và SLA có thể tệ hơn. Cần đo:

- Tỷ lệ phần trăm thời gian chờ khởi động, thời gian thực chạy và thời gian chờ giữa job.
- Tổng nút-giờ/warehouse credits và mức concurrency.
- Thời gian đến lúc data product được publish, đặc biệt ở p95.
- Khả năng tách lỗi và rollback giữa nhóm pipeline.

Ngược lại, tách job có thể cho phép scale-to-zero mỗi nhóm khi không dùng, nhưng tăng startup và số lượng endpoint/cluster. Không có lựa chọn tối ưu cố định cho mọi hệ thống.

### 8.4. Streaming cần lịch khác batch

Với event stream phục vụ SLA 1–3 phút, việc dừng consumer giữa ngày thường không phù hợp nếu chưa chuyển sang kiến trúc xử lý theo đợt được chấp thuận. Tối ưu có thể đến từ:

- Quy định **min capacity** theo tải nền và autoscale khi spike.
- Giảm chi phí xử lý mỗi record nhờ partitioning, batching, format hiệu quả.
- Tối ưu state store, checkpoint interval, shuffle, network egress và cách ghi sink.
- Tách đường **near-real-time** bắt buộc khỏi sản phẩm **daily batch** không cần độ trễ thấp.

**Chuyển từ stream liên tục sang batch không chỉ là thay lịch chạy**; độ trễ, ordering, idempotency, schema và consumer contract phải được đánh giá lại.

## 9. Phân loại tài nguyên nhàn rỗi để xử lý đúng cách

| Nguồn idle hoặc lãng phí | Bằng chứng | Hành động cân nhắc | Rủi ro |
| --- | --- | --- | --- |
| **Cluster batch chạy sau giờ hoàn tất** | Không còn task/query, không còn backlog, node vẫn billable | Auto-terminate với grace period | Job retry, log flush, commit hoặc consumer còn sử dụng |
| **Warehouse dev/test chạy qua đêm/cuối tuần** | Không có query, session từ người dùng đã kết thúc | Auto-suspend, lịch tắt, TTL môi trường | Cần khởi động lại, session mất trạng thái |
| **Min nodes quá cao** | Tải nền thấp, backlog ngắn, nhiều worker rảnh | Giảm min và đo latency p95 | Cold start, spike không kịp đáp ứng |
| **Max nodes quá cao** | Scale-out tốn tiền nhưng throughput không tăng tương ứng | Cap capacity, sửa bottleneck | Hạ quá thấp khiến queue tăng |
| **Job bị skew** | Một task rất lâu, đa số executor rảnh | Repartition, salting/join plan, AQE khi phù hợp | Thay logic/plan có thể ảnh hưởng kết quả và chi phí shuffle |
| **Shuffle/spill cao** | Disk I/O và GC lớn, CPU không tương xứng | Tune partition, join strategy, memory/instance | Node nhỏ rẻ hơn nhưng nhiều spill có thể đắt hơn |
| **Compute phục vụ notebook bị bỏ quên** | Không có query/task nhưng session/cluster còn sống | Idle timeout, quota, ownership | Người dùng mất state chưa lưu |
| **Pool dự phòng vượt nhu cầu** | Warm capacity không dùng trong nhiều kỳ | Điều chỉnh buffer hoặc dự báo | Khả năng phục vụ spike giảm |
| **Backfill và CI trùng giờ cao điểm** | Queue live tăng, cluster bị chiếm, retry nhiều | Tách pool/đổi lịch, áp quota | Backfill kéo dài hơn |
| **Storage/log/backup tồn lâu** | Tăng GB-tháng, snapshot không còn phục vụ retention | Lifecycle/retention review | Xóa nhầm dữ liệu cần phục hồi/tuân thủ |

**Không xóa checkpoint, snapshot hay log chỉ vì chúng không có CPU activity.** Đây là tài sản phục hồi và kiểm toán, cần retention và owner được phê duyệt. Idle compute và lưu trữ hợp lệ là hai bài toán khác nhau.

### 9.1. Nhận diện “idle có lý do”

Một warehouse cho API quan trọng có thể cần giữ sẵn 5 phút để phục vụ đỉnh truy vấn; một cluster streaming có thể chờ sự kiện nhưng phải đáp ứng trong vài giây; một hệ thống dùng reserved capacity có thể đã trả tiền theo cam kết dù tắt giờ cao điểm không làm giảm chi phí kỳ hiện tại. Vì vậy cần phân loại:

- **Eliminable idle:** có thể tắt mà không ảnh hưởng SLO hoặc trách nhiệm.
- **Buffer idle:** chủ đích để đáp ứng spike/cold-start, có giới hạn và chủ sở hữu.
- **Blocked idle:** đang chờ tài nguyên khác; cần sửa nguyên nhân.
- **Committed idle:** capacity đã cam kết; vẫn cần tối ưu cơ hội sử dụng hoặc thay đổi hợp đồng ở kỳ sau.
- **Unknown:** thiếu telemetry; phải đo thêm trước khi quyết định.

## 10. Ví dụ theo dõi chi phí compute bằng SQL

Giả sử một bảng telemetry do nền tảng quản lý cung cấp các khoảng thời gian **không trùng nhau** cho từng compute pool: **interval_start, interval_seconds, node_count, price_usd_per_node_hour, pool_id, environment**. Mỗi hàng biểu thị số node có tính phí không đổi trong toàn khoảng. Truy vấn SQL mẫu:

~~~sql
SELECT
    pool_id,
    environment,
    SUM(
        node_count * interval_seconds / 3600.0
    ) AS billable_node_hours,
    SUM(
        node_count * interval_seconds / 3600.0
        * price_usd_per_node_hour
    ) AS estimated_compute_usd
FROM telemetry.compute_intervals
WHERE interval_start >= TIMESTAMP '2026-12-01 00:00:00'
  AND interval_start <  TIMESTAMP '2026-12-31 00:00:00'
GROUP BY pool_id, environment;
~~~

**Giới hạn quan trọng:** nếu một khoảng tính phí kéo dài qua ranh giới đầu/cuối kỳ, điều kiện trên sẽ tính toàn bộ khoảng theo thời điểm bắt đầu, **không cắt chính xác** sang hai kỳ. Trong production cần **split/clamp interval tại biên kỳ**, xét timezone billing, mức làm tròn và discount của nhà cung cấp. Truy vấn cũng không phân bổ chi phí của cluster dùng chung cho từng job; việc phân bổ cần một phương pháp attribution riêng.

Một schema metric cho việc phân loại idle có thể bao gồm:

~~~yaml
compute_interval_observation:
  pool_id: spark-orders-prod
  environment: prod
  observed_from: "2026-12-16T10:00:00Z"
  observed_to: "2026-12-16T10:05:00Z"
  billable_nodes: 4
  running_tasks: 0
  pending_tasks: 0
  input_backlog: 0
  avg_cpu_utilization_pct: 2
  expected_warm_pool: false
  state: candidate_idle
  owner: data-platform
  run_id: null
  evidence_ref: "restricted-metrics://spark-orders-prod/20261216-1000"
~~~

**candidate_idle** chỉ là nhãn nghi vấn để kiểm tra, chưa phải phán quyết tự động tắt cluster. Hệ thống còn cần xem task commit/checkpoint, khoảng chờ giữa stage, kết nối consumer, lịch sắp tới và tài nguyên dùng chung.

### 10.1. Tính chi phí nhàn rỗi theo cửa sổ

Với một cluster tám node, 30 phút hoàn toàn không có workload và bị tính phí ở **0,50 USD/node-giờ**, chi phí compute của cửa sổ là:

\[
8 \times 0{,}5 \times 0{,}50 = 2{,}00\ \text{USD}
\]

Tuy nhiên chưa chắc **tiết kiệm 2 USD** nếu tắt: lần khởi động lại có thể tốn tiền, tài nguyên đã được cam kết hoặc có yêu cầu readiness khiến phải giữ capacity. Cần xét cả kỳ hoạt động kế tiếp.

## 11. Quy trình thí nghiệm tối ưu: chứng minh tiết kiệm và an toàn

Một thay đổi hiệu năng/chi phí nên được vận hành như một thay đổi DataOps có thể rollback:

~~~mermaid
flowchart TD
    A[Chọn data product và SLO] --> B[Baseline tải, cost và quality]
    B --> C[Giả thuyết tối ưu có kiểm chứng]
    C --> D[Thiết kế candidate cấu hình / lịch / autoscaling]
    D --> E[Chạy thử tải đại diện và canary]
    E --> F{SLO, quality, cost đạt?}
    F -- Không --> G[Rollback / điều chỉnh giả thuyết]
    F -- Có --> H[Rollout có giới hạn]
    H --> I[Theo dõi p95, cost, idle, lag, quality]
    I --> J[So với baseline và ghi quyết định]
~~~

### 11.1. Giả thuyết phải đo được

Ví dụ: “Nếu bật auto-terminate 20 phút sau khi job cuối cùng hoàn tất và không còn workload chờ, compute node-hours của pipeline batch sẽ giảm ít nhất 30%, trong khi **p95 publish time vẫn trước 07:00**, không tăng số run thất bại, không bỏ dữ liệu và không làm tăng thời gian phục hồi vượt ngưỡng.”

Giả thuyết này tốt hơn “giảm node để tiết kiệm”, vì có **baseline, target, SLO, quality và điều kiện đảo ngược**.

### 11.2. Giữ điều kiện so sánh tương đương

Để A/B hoặc before/after có ý nghĩa:

- Cùng **logic xử lý, schema và quality checks**; nếu logic thay đổi, ghi tách tác động.
- Cùng **loại ngày/giờ và quy mô dữ liệu**, hoặc chuẩn hóa theo lượng dữ liệu hữu ích.
- Ghi **artifact digest, Spark/dbt version, config, node type, input snapshot**, giá tính phí và khoảng thời gian.
- So **p50/p95 runtime, queue wait, start-up, failure/retry, output completeness**, không chỉ chi phí.
- Xem số ngày cao điểm, sự kiện đến muộn, quyền quota và khả năng phục hồi sau gián đoạn.
- Có thời gian theo dõi đủ để tránh kết luận từ một lần chạy may mắn.

Không mặc định bật autoscaling rồi so hóa đơn tháng này với tháng trước nếu volume, lịch, chương trình khuyến mãi và giá cloud đều đã thay đổi. Cần tách nguyên nhân bằng telemetry có cấu trúc.

### 11.3. Canary và rollback

Trước khi áp dụng toàn bộ:

1. Chạy một nhóm job không quan trọng hoặc một số ngày dữ liệu đại diện trên pool riêng.
2. Đo wait time, scale-up lag, data quality, backlog, runtime p95, cost per run.
3. Kiểm tra tình huống **failure**, **retry**, **nguồn đến trễ**, **backfill cạnh tranh** và **quota cạn**.
4. Đặt điều kiện tự động dừng/rollback cấu hình nếu queue, freshness hoặc miss deadline vượt ngưỡng.
5. Ghi lại thay đổi cấu hình trong Git/registry, approval, kết quả và người chịu trách nhiệm.

Rollback cấu hình compute không đồng nghĩa rollback dữ liệu. Nếu job tối ưu sai làm mất/trùng bản ghi, phải có quy trình **replay/backfill và đối soát dữ liệu** riêng.

## 12. Chi phí và hiệu năng của dbt, warehouse và orchestration

### 12.1. Warehouse không giống Spark cluster

Với warehouse có auto-suspend, nhiều yếu tố chi phối chi phí:

- Thời gian warehouse hoạt động và cơ chế tính phí tối thiểu sau resume.
- Query concurrency, queue wait và query duration.
- Kích thước warehouse, pruning, bytes scanned, intermediate spill và cache.
- Số lần khởi động lại khi nhiều truy vấn cách nhau ngắn; thời gian suspend sau idle.
- Lịch chạy dbt incremental, full-refresh, test, snapshot và serving BI.

Một **warehouse lớn chạy 10 phút** có thể rẻ hoặc đắt hơn warehouse nhỏ chạy 45 phút, tùy giá, khả năng song song, mức tối thiểu tính phí và dữ liệu quét. Không suy từ kích thước rằng phương án lớn chắc chắn đắt hơn trên mỗi data product.

### 12.2. dbt: giảm thời gian tính phí nhưng giữ tính đúng

Cân nhắc:

1. **Incremental models** thay cho full rebuild thường xuyên khi dữ liệu hỗ trợ và có chiến lược backfill/correction rõ.
2. **Chọn mô hình materialization** theo tần suất đọc và chi phí xử lý lặp; ephemeral model không tự miễn phí nếu SQL được biên dịch nhiều lần vào các truy vấn lớn.
3. **Kiểm tra DAG dependencies** để không tạo nhiều bước chờ warehouse nhàn rỗi.
4. **Chọn concurrency hợp lý**: tăng quá cao có thể gây tranh tài nguyên và chạy chậm; quá thấp kéo dài cửa sổ hoạt động.
5. **Chạy tests ở thời điểm phù hợp** và gắn với publish gate; không bỏ data tests để có thời gian chạy ngắn.
6. **Tách dev/CI workloads** khỏi production BI hoặc dùng lịch riêng khi không cần chia sẻ năng lực.

Nếu warehouse dùng chung cho BI tương tác, không tự suspend sau khi dbt hoàn tất nếu người dùng đang truy vấn. Điều kiện idle phải xem toàn bộ consumer cùng chia sẻ warehouse.

### 12.3. Orchestrator có thể làm tăng idle gián tiếp

Một DAG có nhiều bước tuần tự có thể giữ cluster sống trong khi chờ API hoặc chờ manual approval. Có thể:

- Tách **sensor/waiting tasks** khỏi compute đắt tiền.
- Cho job compute chạy trên cluster ephemeral, trả tài nguyên trước khi bước thông báo/approval tiếp tục.
- Đặt timeout, cancellation cleanup và auto-termination cho các run lỗi.
- Đồng bộ lịch để dùng chung compute khi có lợi, nhưng không ép job không liên quan chia cùng tài nguyên nếu tạo contention.

Tuy nhiên không được cắt cluster giữa một transaction, checkpoint hoặc bước ghi bảng quan trọng. Cần phân biệt **DAG chờ** với **compute có nhiệm vụ đang chạy**.

## 13. Quản trị chi phí và khả năng giải thích

Một bài toán chi phí chỉ bền vững nếu có người chịu trách nhiệm và cơ chế theo dõi định kỳ.

### 13.1. Phân bổ chi phí

Gắn các nhãn hoặc metadata được phê duyệt: **environment**, **team**, **data_product**, **pipeline**, **run_id**, **cost_center**, **resource_pool**, **artifact/config version**. Với pool dùng chung, cần quy tắc phân bổ rõ: theo executor-core-hours, slots consumed, bytes processed hay trọng số sử dụng; tránh gán toàn bộ chi phí cho job cuối cùng sử dụng pool.

Chi phí **shared baseline/idle** có thể được chia theo chính sách tổ chức, nhưng báo cáo nên tách khỏi chi phí phát sinh trực tiếp để các nhóm không bị khuyến khích che giấu nhu cầu warm capacity.

### 13.2. Dashboard khuyến nghị

| Góc nhìn | Chỉ số nên có | Hành động khi bất thường |
| --- | --- | --- |
| **Chi phí theo pipeline/run** | Tổng compute, cost per successful run/volume | Tìm job hoặc input bất thường |
| **Tài nguyên cấp phát** | Node-hours, executor/core-hours, min/max | Điều chỉnh right-sizing, policy scale |
| **Idle theo pool** | Billable idle intervals và lý do giữ warm | Auto-terminate/auto-suspend nếu an toàn |
| **Trải nghiệm consumer** | Freshness, publish deadline, queue wait p95 | Tăng dự phòng hoặc sửa lịch/bottleneck |
| **Quality** | Missing/duplicate records, contract violations | Dừng publish, phục hồi nếu cần |
| **Chi phí bất thường** | Runaway job, retry storm, backfill wave | Dừng, đặt quota/limit, điều tra |
| **Tính hiệu quả của autoscale** | Scale events, pending time, cold-start, node return lag | Điều chỉnh ngưỡng/cooldown và capacity |

### 13.3. Guardrail trước rủi ro vượt ngân sách

- **Budget alert** theo team/product, kết hợp metric vận hành.
- Giới hạn **max nodes**, query concurrency, thời gian chạy tối đa và số run đồng thời.
- Chặn hoặc yêu cầu phê duyệt riêng cho **backfill/full-refresh** lớn.
- **TTL môi trường tạm**, cleanup khi run thất bại và cảnh báo orphan cluster.
- Duy trì giới hạn an toàn cho **production SLO và disaster recovery**; không để một rule tự động dừng job quan trọng chỉ vì chạm ngân sách khi chưa có phương án ứng phó.
- Theo dõi **drift cấu hình**: min/max, schedule hoặc auto-suspend bị sửa ngoài quy trình đã version.

## 14. Bài thực hành: so sánh cluster chạy liên tục, theo lịch và autoscaling

**Tình huống giả định:** Nhóm Data Engineering có một pool compute cho pipeline đơn hàng. Trong bài tập, **mọi node có cùng giá 0,50 USD/node-giờ**, không làm tròn theo phút hay giờ và **không có chi phí cố định khác** trong các phép tính. Node-hour phản ánh thời gian tài nguyên bị tính phí, không phải CPU-hour thực dùng. Các ngày đều có hai đợt xử lý:

- **Batch A:** chạy từ 01:00 đến 03:00, thời gian công việc **2 giờ**.
- **Batch B:** chạy từ 13:00 đến 14:00, thời gian công việc **1 giờ**.
- Tổng thời gian xử lý theo hai cửa sổ là **3 giờ/ngày**.
- Consumer yêu cầu batch A hoàn tất trước **04:00**, batch B trước **15:00**, bao gồm validation/publish. Các phương án dưới được giả định **đã xử lý xong đúng các cửa sổ nêu trên** và đạt chất lượng như nhau; bạn vẫn phải đánh giá khả năng đạt SLA ở môi trường thực.

Ba phương án:

| Phương án | Cách cấp tài nguyên |
| --- | --- |
| **P1 — Always-on** | Giữ **8 node × 24 giờ/ngày**, kể cả lúc không có job |
| **P2 — Theo lịch** | **8 node** cho cả 3 giờ chạy job; tổng **1 giờ** bổ sung/ngày để khởi động và chờ tắt ở hai đợt |
| **P3 — Autoscaling kết hợp lịch** | Trong batch A: **2 node nền suốt 2 giờ**, cộng **6 node trong 1 giờ** cao điểm; batch B: **2 node nền suốt 1 giờ**, cộng **6 node trong 0,5 giờ**; ngoài hai batch chỉ có **2 node nền trong tổng 1 giờ khởi động/chờ tắt**. Các node khác đã được thu hồi và không bị tính phí |

Các khoảng trong P3 mô tả **thời gian billable thực tế giả định**; không cộng thêm thời gian scale-up nào khác vào phép tính. Bỏ qua lưu trữ, log, network, orchestrator, cam kết capacity, giảm giá và các chi phí chung. Kỳ phân tích gồm **30 ngày giống nhau**.

### Nhiệm vụ

1. Tính **node-hours và chi phí compute/ngày** cho P1, P2 và P3.
2. Tính **chi phí compute trong 30 ngày** cho từng phương án.
3. Tính **tỷ lệ tiết kiệm của P2 và P3 so với P1**, và tiết kiệm bổ sung của P3 so với P2. Phân biệt phần trăm tiết kiệm với số USD tiết kiệm.
4. Nếu phương án P3 có p95 startup/scale lag **35 phút** trong khi đợt xử lý thực chỉ có **60 phút** và deadline là 15:00, bạn cần xem thêm số liệu nào trước khi khẳng định P3 đạt SLO?
5. Giả sử doanh nghiệp có một consumer cần đọc dữ liệu silver gần thời gian thực với yêu cầu lag tối đa **5 phút** suốt ngày. Có thể tắt toàn bộ compute theo P2/P3 như bài tập không? Nêu cách tách workload.
6. Một người đề nghị tăng **max nodes từ 8 lên 20** vì CPU trung bình chỉ 35%. Đây có phải lý do hợp lệ để tăng không? Hãy nêu các phép đo cần thiết.
7. Hãy soạn một kế hoạch canary và ba điều kiện rollback cho thay đổi autoscaling thực tế.

### Gợi ý tự đối chiếu

**Câu 1.**

- **P1:** \(8\times24=192\) node-giờ/ngày; \(192\times0{,}50=96\) USD/ngày.
- **P2:** \(8\times(3+1)=32\) node-giờ/ngày; \(32\times0{,}50=16\) USD/ngày.
- **P3:** batch A dùng \(2\times2+6\times1=10\) node-giờ; batch B dùng \(2\times1+6\times0{,}5=5\) node-giờ; khởi động/chờ tắt dùng \(2\times1=2\) node-giờ. Tổng **17 node-giờ/ngày**; chi phí **8,50 USD/ngày**.

**Câu 2.** Với 30 ngày: P1 = **2.880 USD**; P2 = **480 USD**; P3 = **255 USD**.

**Câu 3.**

- P2 tiết kiệm \(2.880-480=\) **2.400 USD** (**83,33%**) so với P1.
- P3 tiết kiệm \(2.880-255=\) **2.625 USD** (**91,15%**) so với P1.
- P3 tiết kiệm thêm \(480-255=\) **225 USD** (**46,875%** chi phí compute của P2) trong kỳ giả định.

Đây là **chi phí compute mô phỏng**, chưa phải hóa đơn cloud thực hay kết luận P3 luôn tốt nhất; nếu autoscaling kéo dài batch hoặc gây nhiều retry, số node-giờ thực sẽ thay đổi.

**Câu 4.** Cần biết startup 35 phút xảy ra **trước hay trong cửa sổ xử lý**, đã được bao gồm trong runtime giả định chưa, p95 end-to-end completion, queue wait, validation/publish time, sự kiện đến muộn và tỷ lệ deadline misses. Nếu 35 phút phát sinh thêm sau 13:00 mà công việc vẫn cần trọn 60 phút, kết quả có thể tới **14:35** trước deadline 15:00 trong ngày thường; nhưng phải cộng validation và tail, không được kết luận chỉ từ một giá trị p95.

**Câu 5.** Không thể dùng lịch tắt nguyên hệ thống nếu phá yêu cầu 5 phút. Có thể giữ một ingestion/streaming path vừa đủ capacity và autoscale theo backlog; chuyển phần tổng hợp báo cáo daily sang batch có lịch, bảo vệ nguồn và checkpoint. Cần đo latency của data product thực.

**Câu 6.** CPU trung bình thấp không phải bằng chứng thiếu node; thậm chí có thể là tín hiệu dư công suất hoặc bottleneck I/O/skew. Cần xem **pending tasks, saturation, memory/GC, shuffle/spill, skew, peak CPU, throughput và p95 latency**, cùng cost/node-hour. Chỉ nâng max khi có backlog do thiếu capacity và cải thiện throughput/SLO được chứng minh.

**Câu 7.** Canary trên một subset job hoặc pool riêng, ghim artifact/config/input đại diện; đo trước/sau compute cost, scale latency, runtime p95, freshness, backlog và quality. Điều kiện rollback có thể gồm **p95 publish trễ SLO**, **mức thiếu/trùng bản ghi vượt quality gate**, hoặc **scale thrashing/quota failure làm chi phí hay retry vượt ngưỡng đã duyệt**. Cần phân công người trực, ghi cảnh báo và phương án khôi phục bản cấu hình cũ.

## 15. Tình huống mở rộng: tối ưu nhầm do phép đo chưa đủ

### 15.1. Cluster chỉ 10% CPU nhưng không thể giảm node

Một job có 100 task, trong đó 99 task hoàn thành trong 5 phút còn một task xử lý partition quá lớn mất 45 phút. Sau 5 phút, hầu hết executor nhàn rỗi; CPU trung bình toàn cluster giảm. Nếu giảm số node để đạt CPU cao hơn, **task nặng không nhất thiết nhanh hơn**, trong khi tác vụ đồng thời có thể phải chờ lâu. Cần xử lý skew, kích thước partition, join strategy, phân phối khóa hoặc dữ liệu lỗi trước.

### 15.2. Autoscaler giảm chi phí giờ nhưng làm tăng chi phí mỗi batch

Phương án A dùng 6 node trong 40 phút: **4 node-giờ**. Phương án B dùng 2 node trong 150 phút: **5 node-giờ**. Nếu giá/node bằng nhau và bỏ qua overhead, B dùng ít node hơn nhưng **tốn nhiều node-giờ hơn 25%** và dễ vi phạm deadline. Không đồng nhất **ít worker = rẻ**.

### 15.3. Auto-suspend quá ngắn tạo chi phí khởi động lặp

Một warehouse nhận query mỗi 3 phút; mỗi query mất 10 giây. Nếu cấu hình auto-suspend sau 1 phút và mỗi resume có mức tính phí tối thiểu hoặc startup overhead, warehouse có thể lặp lại hàng trăm lần khởi động trong ngày. Cần đo tổng cost theo cách tính phí của engine, cold start, cache invalidation và độ trễ query. Một grace period dài hơn đôi khi rẻ hơn và đáp ứng SLO tốt hơn.

### 15.4. Tắt cluster khi vẫn có công việc hậu xử lý

Data transform đã xong nhưng quality checks, metadata export hoặc ghi checkpoint chưa hoàn tất. Nếu orchestrator tắt toàn bộ compute ngay sau task Spark, trạng thái data product có thể không được xác minh hoặc để lại giao dịch dở dang. Thiết kế teardown theo **trạng thái toàn workflow và các side effect đã commit**, không theo một task con báo SUCCESS.

## 16. Những sai lầm cần tránh

1. **Xem CPU trung bình thấp là đủ bằng chứng dư máy:** CPU có thể thấp vì I/O, GC, skew, queue hoặc nhu cầu warm capacity. Cần timeline và nhiều metric.
2. **Nhầm dynamic allocation với tự giảm hóa đơn:** executor bị thu hồi chưa chắc node/warehouse cũng bị tắt và ngừng tính phí.
3. **Cho rằng autoscaling càng mạnh càng rẻ:** scale-up/down tốn thời gian, có chi phí chuyển trạng thái và có thể gây thrashing.
4. **Giảm min capacity mà không đo cold start p95:** có thể làm trễ SLA dù trung bình vẫn đẹp.
5. **Chỉ nhìn chi phí một run, không nhìn chất lượng và dữ liệu đã publish:** run rẻ hơn nhưng thiếu dữ liệu không phải tối ưu.
6. **Giữ cluster cả ngày vì job có lịch hàng ngày:** nếu không có consumer liên tục, nên xem lịch tạo/hủy cluster với buffer được đo.
7. **Tắt streaming như batch khi chưa đánh giá lag/state:** có thể phá yêu cầu thời gian thực và gây backlog/duplicate khi khởi động lại.
8. **So thời gian chạy các ngày có volume khác nhau:** thiếu cơ sở khẳng định cải thiện do cấu hình. Chuẩn hóa theo dữ liệu và mùa vụ.
9. **Bỏ qua driver/warehouse baseline, log, storage và egress:** con số tiết kiệm compute không tương đương tiết kiệm hóa đơn tổng.
10. **Không kiểm soát full-refresh, retry storm hoặc backfill:** chi phí đột biến có thể vượt toàn bộ tiết kiệm từ scheduling hàng ngày.
11. **Dùng shared pool nhưng gán tất cả chi phí cho một pipeline:** dẫn đến quyết định sai và xung đột ownership. Có quy tắc phân bổ được công bố.
12. **Chọn autoscale metric không gắn với điểm nghẽn:** queue tăng do khóa database không thể giải quyết chỉ bằng thêm worker.
13. **Tắt tài nguyên khi còn commit/checkpoint:** có thể gây lỗi, retry, dữ liệu chưa publish hoặc trạng thái không nhất quán.
14. **Không version và đo actual configuration:** thay đổi ngoài Git làm staging/prod khác nhau nhưng không có bằng chứng.
15. **Xóa checkpoint/log/snapshot để giảm idle compute:** đây là tài sản dữ liệu và kiểm toán, cần retention policy riêng.
16. **Tắt budget guardrail theo cách làm hỏng sản phẩm dữ liệu quan trọng:** cần đánh đổi có owner, SLO và phương án ứng phó minh bạch.

## 17. Câu hỏi ôn tập

1. Vì sao số node Spark giảm không đồng nghĩa chi phí compute mỗi batch giảm?
2. Dynamic allocation của Spark có thể thu hồi executor nhưng cluster vẫn bị tính tiền vì sao?
3. Khi nào một khoảng không chạy task vẫn nên giữ warm capacity?
4. Cần metric nào ngoài CPU để quyết định tăng max nodes trong một pipeline bị chậm?
5. Tại sao phải đo cả provisioning, queue wait, validation và publish khi so sánh deadline?
6. Nên chọn lịch dựa trên cron hay tín hiệu nguồn sẵn sàng? Khi nào cần kết hợp cả hai?
7. Một stream có SLA freshness 2 phút được đề nghị tắt compute vào ban đêm. Bạn sẽ kiểm tra những điều kiện nào?
8. Khi warehouse có auto-suspend, vì sao thời gian chờ quá ngắn có thể làm chi phí tăng?
9. Khi nào phù hợp nhóm nhiều job lên một warehouse chung; khi nào cần tách isolation theo data product?
10. Cost per million rows có đủ để đánh giá một job tạo bảng tổng hợp gồm 100 hàng không? Nên chọn đơn vị nào?
11. Tại sao dashboard chi phí cần ghi artifact digest, config revision và input interval?
12. Nếu bản tối ưu chạy nhanh hơn nhưng output có 1% đơn hàng bị thiếu, chất lượng dịch vụ và quyết định rollout phải xử lý thế nào?

**Ghi nhớ:** Đánh giá autoscaling, lịch chạy và tài nguyên nhàn rỗi là bài toán **đặt đúng capacity vào đúng thời điểm**, dựa trên **SLO dữ liệu, nhu cầu thực, telemetry, mô hình tính phí và khả năng phục hồi**. Một phương án tốt không chỉ giảm node-giờ mà còn giữ deadline, freshness, tính đầy đủ, chất lượng và chi phí xử lý lại trong giới hạn. Hãy đo baseline, thử nghiệm có đối chứng, version cấu hình, đặt quality gate và theo dõi sau triển khai trước khi kết luận tối ưu DataOps đã thành công.
