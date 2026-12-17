# Thiết kế tài nguyên tính toán theo workload batch và streaming

## 1. Vì sao cùng một nền tảng dữ liệu cần nhiều kiểu tài nguyên tính toán?

Trong một nền tảng **Data Engineering**, các pipeline thường chia sẻ hệ sinh thái nguồn, lưu trữ, catalog, điều phối và giám sát, nhưng nhu cầu tính toán rất khác nhau. Một công việc Spark chạy hằng đêm có thể cần hàng trăm CPU trong một khoảng ngắn rồi dừng hoàn toàn. Ngược lại, một pipeline đọc Kafka và cập nhật bảng lakehouse hoặc kho phục vụ dữ liệu theo thời gian thực phải duy trì tiến độ liên tục, có trạng thái và khôi phục an toàn sau sự cố.

Nếu cấp phát một cluster lớn chạy 24/7 cho mọi pipeline, phần lớn tài nguyên của công việc batch có thể nằm nhàn rỗi. Nếu ép toàn bộ công việc vào một cluster nhỏ dùng chung, batch có thể chiếm hết CPU/bộ nhớ làm streaming tăng độ trễ, không đạt freshness SLO. Nếu tăng số executor mà không đo database nguồn, mạng, broker hoặc sink, chi phí tăng nhưng throughput không đổi.

**Thiết kế tài nguyên tính toán theo workload batch và streaming** là quyết định về năng lực CPU, bộ nhớ, I/O, mạng, mức song song, khả năng co giãn, khả dụng, cô lập và vận hành để từng lớp pipeline đạt mục tiêu về **tính đúng dữ liệu, độ trễ, thông lượng, phục hồi và chi phí**.

Bài thuộc chương **Hạ tầng nền tảng** của module `DATA_ENGINEERING`. Bối cảnh thực hành bao gồm kiến trúc warehouse/lakehouse, ingestion batch và streaming, Spark, dbt, điều phối tác vụ, data quality, lineage và các quy trình DataOps. Sau bài học, người học có thể:

1. Lập hồ sơ workload và chuyển SLO thành các yêu cầu capacity có đơn vị rõ ràng.
2. Phân biệt nhu cầu hạ tầng của batch, streaming không trạng thái và streaming có trạng thái.
3. Đặt điểm xuất phát cho số worker, CPU, RAM, partition, concurrency và giới hạn nguồn/sink.
4. Chọn cách cô lập, autoscaling và kiến trúc tính toán theo SLA và khả năng phục hồi.
5. Đo hiệu năng, chi phí, backpressure và failure mode trước khi phát hành production.
6. Xây thử nghiệm, chính sách CI/CD và runbook cho thay đổi năng lực tính toán.

## 2. Bắt đầu từ data product và mục tiêu phục vụ

Sizing không nên bắt đầu bằng “dùng mấy máy?” mà bằng “dữ liệu nào phải có mặt, đúng đến mức nào, khi nào và với chi phí nào?”.

| Mục tiêu | Batch | Streaming |
| --- | --- | --- |
| Kết quả phục vụ | Bảng/partition được xuất bản sau mỗi lần chạy | Trạng thái/dữ liệu được cập nhật liên tục hoặc theo micro-batch |
| SLO thời gian | Hoàn tất trước deadline, ví dụ 06:00 UTC | P95/P99 end-to-end lag hoặc freshness không vượt giới hạn |
| Đơn vị năng lực | GiB/đợt, số partition, bản ghi/giờ | Events/s, MiB/s, backlog, state size |
| Kiểu tải | Có thể tạo đỉnh lớn theo lịch hoặc backfill | Tải nền liên tục và burst khó dự đoán |
| Khả năng dừng | Có thể xếp hàng nếu vẫn đạt deadline | Dừng kéo dài tạo backlog, có nguy cơ hết retention |
| Khả năng co giãn | Thường scale-up khi chạy, scale-down về 0 khi xong | Cần cân nhắc độ trễ autoscale, offset/state và sink |
| Recovery | Retry task, idempotent partition publish, backfill | Resume từ checkpoint/offset, state recovery, replay |
| Cấu phần chi phí | CPU/worker-hours, khởi động, shuffle, lưu trữ | 24/7 baseline, state/checkpoint, broker, online sink |
| Rủi ro khác | Chậm đóng sổ, ảnh hưởng tài nguyên nguồn | Staleness, mất/trùng event, backlog không thể xả |

**Streaming không tự có nghĩa latency vài mili-giây.** Micro-batch xử lý mỗi 30 giây vẫn là streaming khi nguồn được tiếp nhận liên tục. Ngược lại, chạy batch mỗi phút cũng không tự bảo đảm thời gian thực nếu dữ liệu nguồn bị trễ hoặc job liên tục xếp hàng.

### Câu hỏi bắt buộc với owner

- Dữ liệu phải **đúng theo contract** nào (grain, key, schema, watermark, đơn vị, timezone)?
- Freshness đo từ **event time**, thời điểm hệ thống nguồn ghi nhận hay thời điểm ingestion?
- Deadline là cố định theo lịch kinh doanh hay tương đối từ lúc sự kiện xảy ra?
- Có thể tạm dừng xử lý trong bao lâu? Nguồn giữ dữ liệu trong bao lâu?
- Khi thất bại, được phép mất tối đa bao nhiêu dữ liệu (RPO) và cần khôi phục trong bao lâu (RTO)?
- Có giờ cao điểm, batch đóng sổ, report trọng yếu, mức tải ngày lễ hoặc cơ chế replay không?
- Trần chi phí và tác động chấp nhận được lên database nguồn, BI và ứng dụng giao dịch là gì?

Nếu không có mục tiêu rõ, việc dùng nhiều tài nguyên hơn không thể được đánh giá là thành công.

## 3. Thu thập hồ sơ workload trước khi chọn hạ tầng

Một bản **workload profile** tối thiểu nên gồm:

| Chiều | Thông tin cần đo | Nguồn bằng chứng |
| --- | --- | --- |
| Dung lượng | GiB/ngày, bytes/event, số dòng, tốc độ thay đổi theo giờ | Storage metrics, source statistics, broker |
| Độ biến thiên | Baseline, P95/P99 burst, ngày cao điểm, backfill | Lịch sử ingestion và queue metrics |
| Phức tạp tính toán | Filter/map, sort, join, window, aggregation, UDF, ML | Spark physical plan, SQL query profile |
| Độ nghiêng (skew) | Key nóng, phân phối partition/task, file lớn/nhỏ | Spark UI, histogram, storage layout |
| I/O | Source throughput, read connections, network, sink commit rate | Database, object store, sink monitoring |
| Bộ nhớ | Working set, join build size, state size, shuffle spill, GC | Executor/worker/state metrics |
| Concurrency | Số DAG/job/query/consumer cùng hoạt động | Orchestrator, scheduler, warehouse |
| State | Checkpoint, offset, TTL, watermark, replay horizon | Stream processing metadata |
| Độ tin cậy | Error rate, retry, timeout, OOM, restart duration | Incident/run logs |
| Governance | Dữ liệu nhạy cảm, khu vực xử lý, role, network boundary | IAM, data catalog, policy |
| Chi phí | Compute billed time, storage, I/O, network, broker, observability | Billing và resource attribution |

Không dùng chỉ một giá trị **trung bình ngày** để sizing streaming nếu trong 10 phút cao điểm lưu lượng gấp ba lần. Với batch, cần tính cả window xử lý bị thu hẹp khi upstream giao dữ liệu trễ.

### Đơn vị phải nhất quán

- 1 KiB = 1.024 bytes; 1 MiB = 1.024 KiB; 1 GiB = 1.024 MiB.
- 1 MB theo hệ thập phân = 1.000.000 bytes.
- “100 MiB/s dữ liệu nén trên object store” khác “100 MiB/s dữ liệu giải nén trong RAM”.
- CPU time, wall-clock time và **billed worker-hours** là ba đại lượng khác nhau.
- “10.000 events/s” không cho biết băng thông nếu event size phân phối rất lệch; phải đo cả bytes/s.

Ví dụ một nguồn streaming phát **12.000 events/s**, kích thước trung bình **2 KiB/event**:

```text
12.000 × 2 KiB/s = 24.000 KiB/s ≈ 23,44 MiB/s
```

Đây là băng thông payload ước lượng. Request overhead, replication, compression, metadata và chuyển đổi dữ liệu có thể làm lưu lượng thực ở từng tầng khác đi.

## 4. Phân rã đường đi của dữ liệu và xác định critical path

Một pipeline Data Engineering điển hình:

```mermaid
flowchart LR
    A["PostgreSQL / API / CDC"] --> B["Ingestion / Kafka"]
    B --> C["Object storage / Raw lake"]
    C --> D["Spark batch / Structured Streaming"]
    D --> E["Lakehouse silver/gold"]
    E --> F["dbt / Warehouse"]
    F --> G["Dashboard / Data serving"]
    D --> H["Checkpoint / State store"]
    D --> I["Metrics / Logs / Lineage"]
```

**Tăng năng lực ở tầng compute chỉ có ích khi compute là điểm nghẽn.**

Giả sử một batch phải đi qua các giới hạn throughput có cùng đơn vị dữ liệu:

- Source: 120 MiB/s.
- Transform hữu hiệu: 180 MiB/s.
- Sink: 90 MiB/s.

Trong mô hình pipeline có khả năng overlap hoàn hảo, thông lượng bền vững **không thể vượt khoảng 90 MiB/s** khi không có cơ chế thay đổi volume dữ liệu hoặc giới hạn khác. Nâng số core để transform đạt 300 MiB/s sẽ không làm sink có khả năng ghi lớn hơn.

Cần phân biệt **giới hạn throughput** với **runtime của một pipeline nhiều stage**: các stage phải chờ nhau, startup, planning, shuffle và commit có thể làm tổng thời gian lớn hơn lower bound theo bottleneck. Một bước lọc làm giảm 80% byte sau transform cũng khiến throughput các tầng phải được đo trên các đại lượng khác nhau, không thể lấy min tùy tiện.

### Bảng nhận diện bottleneck

| Biểu hiện | Khả năng | Kiểm tra tiếp |
| --- | --- | --- |
| CPU thấp, task chờ nhiều | I/O, nguồn, mạng hoặc sink | Connection, throughput, throttling, queue |
| CPU cao đồng đều, ít spill | CPU-bound | CPU seconds, task efficiency, vectorization |
| GC lớn, disk spill liên tục | Thiếu working memory/skew | Task peak memory, shuffle, join plan |
| Một vài task chậm bất thường | Partition skew/straggler | Kích cỡ/key distribution từng task |
| Worker nhàn rỗi dù nhiều dữ liệu | Không đủ task, stage serial hoặc source partitions | Physical plan, task timeline |
| Streaming lag tăng, CPU thấp | Broker read limit, state store, sink hoặc cấu hình source | Consumer lag, commit duration, source partitions |
| Tăng workers nhưng runtime không đổi | Không scale ở tầng nút thắt | Benchmark throughput theo tài nguyên |
| Cluster sẵn nhưng job chưa chạy | Scheduler/queue limit | Pool quotas, job admission, cluster startup |

## 5. Tài nguyên compute gồm những gì?

Một “worker” không phải đơn vị năng lực chuẩn giữa các nền tảng. Cần xem cấu hình chi tiết.

**CPU/vCPU:** hỗ trợ tính toán, compression, expression evaluation, parse JSON, serialization, join và aggregation. Nhiều task cùng chạy trên quá ít CPU có thể tăng context switching và GC.

**RAM:** chứa DataFrame, hash table, cache, metadata, stateful aggregation, serializer, execution buffers và JVM overhead. Một file Parquet nén 256 MiB có thể giải nén thành working set lớn hơn nhiều; không lấy file size làm RAM requirement trực tiếp.

**Local disk / ephemeral storage:** chứa shuffle, spill, cache, tệp tạm, state local. Hết disk có thể làm job lỗi dù còn CPU/RAM. Ephemeral disk không thay durable checkpoint hoặc data lake.

**Network:** chuyển dữ liệu nguồn, shuffle giữa executors, truyền broker–consumer và ghi object store. Khi fan-out nhiều worker, băng thông và egress có thể thành giới hạn.

**Tài nguyên control plane:** scheduler, driver, metadata/catalog, coordinator, API server, KMS/secrets. Driver thiếu bộ nhớ khi lập kế hoạch hàng trăm nghìn file có thể làm job chậm hoặc chết dù executors khỏe.

**Task slots và partition:** tổng số CPU không có nghĩa có đủ task độc lập. Kafka partitions và Spark execution plan đặt các giới hạn song song khác nhau.

### Phân biệt requests, limits và mức sử dụng thực

Trên Kubernetes, **resource requests** ảnh hưởng việc xếp lịch và bảo đảm tài nguyên tương đối; **limits** giới hạn tiêu thụ theo cơ chế CPU throttling/memory enforcement. Đặt CPU limit quá thấp có thể throttling, đặt memory limit sát heap không tính off-heap/JVM overhead có thể OOMKilled.

Trong Spark, cần cân nhắc riêng driver, executor cores, executor memory, memory overhead, local disk và giới hạn pod/container. Một job 4 executor × 4 cores tạo tối đa khoảng **16 task slots CPU** trong nhiều stage Spark, nhưng không bảo đảm 16 task luôn chạy hoặc tận dụng CPU tối đa.

## 6. Mô hình sizing sơ bộ cho batch

Batch thường có **lượng công việc hữu hạn** và deadline. Một phép tính đầu tiên:

\[
R_{\mathrm{required}} =
\frac{D_{\mathrm{input}}}{T_{\mathrm{budget}}}
\]

Trong đó:

- `D_input`: lượng dữ liệu cần xử lý theo **cùng đơn vị đo** tại tầng đang xét.
- `T_budget`: số giây khả dụng cho công việc sau khi trừ thời gian upstream trễ, startup, quality check và publish.
- `R_required`: throughput cần đạt ở tầng đó.

Ví dụ pipeline xử lý **720 GiB/ngày**, được dành **3 giờ thực thi**:

```text
720 GiB = 737.280 MiB
3 giờ = 10.800 giây
Throughput tối thiểu theo byte đầu vào ≈ 68,27 MiB/s
```

Đây chỉ là lower bound trung bình. Nếu cần thêm 20 phút cho start, data quality và publish, thời gian compute thực tế còn **160 phút = 9.600 giây**, khi ấy yêu cầu tăng lên **76,80 MiB/s**.

### Dùng CPU time từ benchmark

Giả sử một benchmark trên dữ liệu đại diện ước lượng mỗi GiB cần **150 core-seconds** để biến đổi. Tổng lượng CPU:

\[
U_{\mathrm{CPU}} = 720 \times 150
=108{,}000\ \text{core-seconds}
=30\ \text{core-hours}
\]

Nếu hệ có 24 vCPU, mức hiệu dụng khi chạy workload là 60% (một **giả định đo từ benchmark**), thời gian CPU lower bound:

\[
T_{\mathrm{CPU}} \approx
\frac{108{,}000}{24\times0.60}
=7{,}500\ \mathrm{s}
=125\ \text{phút}
\]

125 phút không phải runtime cuối: source/sink, shuffle, stragglers và commit vẫn có thể kéo dài job. Mặt khác, các hoạt động I/O và CPU có thể overlap; không nên cộng máy móc mọi lower bound rồi tuyên bố đó là dự báo chính xác.

### Tính task count và số wave

Với 720 GiB, mục tiêu input split 256 MiB:

\[
P\approx\left\lceil\frac{720\times1024}{256}\right\rceil
=2{,}880\ \text{partitions}
\]

Nếu chỉ có 24 task slots, mô hình cân bằng đơn giản ước tính **120 waves** cho stage đó. Nhiều waves không tự đồng nghĩa chậm: task cần đủ nhỏ để tránh spill nhưng đủ lớn để giảm overhead. AQE, file splits, skew, dynamic allocation và stage boundaries khiến số task thực tế khác phép ước lượng.

### Điểm xuất phát và kiểm nghiệm

1. Chọn workload đại diện, bao gồm ngày cao điểm và backfill.
2. Ước lượng CPU seconds/GiB, memory peak, input/output MiB/s và data skew.
3. Đặt capacity ban đầu có dư địa; chạy benchmark với 2–3 mức worker/partition.
4. Đo runtime cuối cùng từ khi bắt đầu đến **dữ liệu được publish và quality pass**.
5. Giữ phương án đạt deadline với chi phí và rủi ro nhỏ hơn; xem giới hạn nguồn/sink.
6. Cấu hình cluster tự dừng khi hoàn thành nếu mô hình vận hành cho phép.

## 7. Mô hình sizing sơ bộ cho streaming

Streaming có tải đến liên tục. Gọi:

- `λ`: tốc độ sự kiện đến, events/s.
- `μ`: tốc độ **xử lý thành công tới sink** bền vững, events/s.
- `L`: số event backlog.
- `t`: thời gian tính theo giây.

Điều kiện cần để backlog không tăng dài hạn trong tải ổn định là:

\[
\mu > \lambda
\]

Khi tải đến vượt công suất:

\[
\Delta L \approx
\max(0,\lambda-\mu)\times\Delta t
\]

Ví dụ tải nền là **12.000 events/s**, pipeline đo được công suất bền vững **18.000 events/s**. Độ dư theo capacity:

\[
H=\frac{18{,}000-12{,}000}{18{,}000}
\approx33.3\%
\]

Nếu burst lên **24.000 events/s trong 15 phút** và capacity không thay đổi:

```text
15 phút = 900 giây
Backlog tăng ≈ (24.000 - 18.000) × 900
              = 5.400.000 events
```

Sau burst, tải trở về 12.000 events/s. Công suất dư là 6.000 events/s; theo mô hình lý tưởng, thời gian **xả riêng backlog này**:

\[
T_{\mathrm{drain}} =
\frac{5{,}400{,}000}{18{,}000-12{,}000}
=900\ \mathrm{s}
=15\ \text{phút}
\]

Nếu pipeline có 30 phút downtime ở tải nền 12.000 events/s thì backlog tích thêm **21,6 triệu events**. Với spare capacity 6.000 events/s, xả lượng đó cần tối thiểu **60 phút** kể từ khi phục hồi, giả sử không có burst mới và source vẫn giữ được các event.

Những con số trên là **mô hình lý tưởng**: không tính restart state, commit/checkpoint, batching, skew, sink throttling hoặc autoscale lag. Phải đo năng lực **sau khi ghi thành công tới sink**, không chỉ tốc độ poll từ Kafka.

## 8. Headroom, peak và cơ chế backpressure

**Headroom** là phần năng lực còn dư để hấp thụ burst, sự cố một worker, lệch phân phối hoặc khởi động lại. Streaming không nên được thiết kế để luôn dùng 100% năng lực đã benchmark; khi lỗi xảy ra sẽ không còn khả năng xả backlog.

Các cách bảo vệ:

| Công cụ | Tác dụng | Giới hạn |
| --- | --- | --- |
| Source rate limiter | Tránh nhận quá nhiều dữ liệu một lần | Không làm giảm lượng event nghiệp vụ phát sinh |
| Kafka consumer lag | Cho biết khối lượng chưa xử lý | Phải kết hợp retention, event-time freshness |
| Spark `maxOffsetsPerTrigger` | Giới hạn lượng offset Spark Kafka source lấy mỗi trigger nếu phiên bản hỗ trợ | Đặt quá thấp làm backlog tăng |
| Trigger interval | Điều chỉnh nhịp lập micro-batch | Trigger nhanh không làm compute/sink mạnh hơn |
| Queue/buffer bền vững | Chịu burst hoặc downtime | Có chi phí, giới hạn retention/dung lượng |
| Autoscaling | Bổ sung năng lực khi tải tăng | Có độ trễ, workload stateful không luôn scale tuyến tính |
| Circuit breaker/backpressure | Bảo vệ sink không bị quá tải | Cần kiểm soát freshness và cảnh báo |
| DLQ/quarantine | Cô lập event không hợp lệ | Không được coi DLQ là đã xử lý thành công về nghiệp vụ |

Một nguồn Kafka có 12 partitions thường chỉ cho tối đa 12 consumer active trong **một consumer group** theo cơ chế phân phối partition thông thường. Tăng 24 consumer trong cùng group không làm tăng active partitions lên 24. Tuy nhiên, Spark downstream vẫn có thể repartition để chạy nhiều tasks biến đổi hơn; giới hạn số partition nguồn không phải giới hạn mọi stage compute.

## 9. Phân loại workload batch, streaming và tương tác

Một nền tảng thường phải quản lý **nhiều loại công việc cùng lúc**:

| Workload | Tính chất | Hướng triển khai gợi ý |
| --- | --- | --- |
| Ingestion batch theo lịch | Thời điểm chạy dự đoán được, có thể scale về 0 | Ephemeral job cluster hoặc serverless job phù hợp |
| Backfill nặng | Tải lớn nhưng không phải hoạt động hằng ngày | Pool riêng, quota/throttle và phê duyệt phạm vi |
| dbt/warehouse transform | DAG SQL, concurrency phụ thuộc model/query | Warehouse/workgroup có hạn mức và lịch |
| Stateless streaming | CPU/I/O ổn định, phục hồi đơn giản hơn | Service lâu dài, autoscale có đo tải |
| Stateful streaming | Checkpoint, window, join, aggregation, watermark | Compute ổn định hơn, scale theo kế hoạch state/repartition |
| ML feature materialization | Yêu cầu freshness, cache, key-value sink | Cô lập khỏi backfill và workload ad hoc |
| Interactive notebook/query | Tải khó dự đoán, yêu cầu phản hồi nhanh | Pool/warehouse riêng, giới hạn quota |
| Maintenance/compaction | I/O và commit nặng, có thể chạy nền | Scheduling và resource cap riêng |

**Không phải cứ dùng batch thì scale-to-zero luôn tối ưu.** Nếu job chạy mỗi 5 phút nhưng cluster mất 4 phút để khởi động, cold start có thể thống trị latency. Cần cân bằng startup cost, warm pool và giá giữ tài nguyên nhàn rỗi.

Ngược lại, “streaming” không tự bắt buộc cluster luôn đủ công suất peak. Có thể dùng broker giữ buffer, autoscale có điều kiện và chấp nhận một phần lag trong giới hạn SLO khi burst.

## 10. Thiết kế topology để tránh tranh chấp tài nguyên

### 10.1. Cluster dùng chung

Ưu điểm: tận dụng tài nguyên khi nhiều workload có đỉnh tải không trùng, ít cluster cần quản lý. Nhược điểm: batch backfill có thể gây CPU, RAM, disk I/O hoặc network contention; một tenant không đáng tin có thể ảnh hưởng streaming trọng yếu.

### 10.2. Cluster tách theo lớp workload

Ví dụ:

```mermaid
flowchart TB
    ORCH["Orchestrator / CI/CD / Policy"] --> B["Batch jobs pool (ephemeral)"]
    ORCH --> S["Streaming pool (long-lived)"]
    ORCH --> M["Maintenance/backfill pool"]
    B --> LAKE["Lakehouse / Object storage"]
    S --> LAKE
    M --> LAKE
    B --> WH["Warehouse / dbt compute"]
    S --> SERVE["Online serving / Low-latency sink"]
    ORCH --> OBS["Observability / cost / audit"]
    B --> OBS
    S --> OBS
    M --> OBS
```

Ưu điểm: dễ bảo đảm tính ổn định và quyền truy cập cho streaming, tách blast radius của backfill. Chi phí: nhiều pool/cluster, có thể có tài nguyên nhàn rỗi, quản lý phức tạp hơn.

### 10.3. Cô lập theo môi trường, sản phẩm và độ nhạy

Có thể cần tách:

- **dev/staging/prod**: danh tính, cluster hoặc namespace, bucket/checkpoint, secret và quota.
- **Critical vs best-effort**: job thanh toán, báo cáo đóng sổ khác notebook ad hoc.
- **Sensitive vs public/internal**: mạng, chính sách IAM, encryption, audit và khu vực lưu dữ liệu.
- **Heavy backfill vs steady stream**: tránh memory/disk contention và cluster shutdown ngoài ý muốn.

Kubernetes namespaces, quotas và priorities giúp tổ chức tài nguyên, nhưng **namespace không phải ranh giới bảo mật tuyệt đối**. Cần phối hợp IAM/workload identity, network policy, pod security và tách cluster/account nếu mức rủi ro yêu cầu.

## 11. Spark batch: driver, executor và cấu hình ban đầu

Spark batch có driver quản lý job/stage và executors xử lý task. Các tham số cơ bản:

| Tham số/cấu phần | Ảnh hưởng | Cẩn trọng |
| --- | --- | --- |
| Driver CPU/RAM | Lập kế hoạch, DAG, metadata, kết quả nhỏ | Driver OOM với metadata nhiều file, `collect()` quá lớn |
| Executor instances | Số process thực thi | Cạnh tranh CPU/RAM/network của cluster |
| Executor cores | Mức task chạy song song mỗi executor | Task quá nhiều/cùng JVM có thể tăng memory pressure |
| Executor memory + overhead | Heap, off-heap, JVM/container overhead | Limit pod cần đủ cho tổng memory |
| Dynamic allocation | Co giãn số executors theo trạng thái job khi được hỗ trợ | Có độ trễ, cần shuffle tracking/service thích hợp |
| `spark.sql.shuffle.partitions` | Task count mặc định ở nhiều shuffle stages | AQE có thể coalesce/split |
| AQE | Tối ưu plan runtime trong trường hợp hỗ trợ | Không thay thế kiểm tra skew và correctness |
| Executor local disk | Shuffle/spill | Ephemeral disk hết gây task failures |

### Ví dụ profile vận hành (giá trị minh họa)

```yaml
# config/spark-batch-prod.yml (schema nội bộ, không tự áp dụng)
workload_id: orders-daily-batch
environment: prod
compute:
  mode: ephemeral
  executor_initial: 6
  executor_min: 4
  executor_max: 12
  cores_per_executor: 4
  executor_memory_gib: 12
  memory_overhead_gib: 3
  driver_memory_gib: 4
spark:
  shuffle_partitions: 256
  adaptive_query_execution: true
limits:
  max_source_jdbc_connections: 4
  max_concurrent_job_runs: 1
policy:
  data_contract_tests_required: true
  max_run_duration_minutes: 180
  terminate_when_completed: true
```

Đây là mô hình **profile chung**, không phải cấu hình trực tiếp mà Spark, Kubernetes hay Airflow hiểu. Bộ triển khai phải xác nhận version/driver và chuyển các trường sang Spark submit arguments, deployment manifest và policy. Ví dụ 12 GiB heap + 3 GiB overhead/executor cần dự trù **ít nhất 15 GiB container memory/executor**, chưa tính lớp hạ tầng khác; không lấy 12 GiB làm RAM cấp cho pod.

Không dùng `executor_max=12` nếu cluster quota, source hoặc sink thực sự chỉ cho phép ít hơn; việc tăng task song song trên Spark không mở rộng quyền truy cập và giới hạn an toàn của nguồn.

### Số executor không thay thế thiết kế phân vùng

Một stage có 6 task lớn trên cluster 48 slots vẫn chỉ chạy tối đa 6 task một thời điểm. Một stage khác có 10.000 task cực nhỏ chịu scheduling overhead. Phải đo input splits, shuffle count và độ skew; `repartition` không nên được gọi mù quáng chỉ để dùng hết cores.

## 12. Spark Structured Streaming: compute, state và checkpoint

Structured Streaming có thể chạy micro-batches, duy trì offset tiến độ và state phục vụ join/window/dedup. Khi thiết kế hạ tầng, không chỉ tính tốc độ parse event mà còn phải xét:

- **Peak input rate** theo event và byte.
- **State cardinality**: số khóa đang hoạt động trong cửa sổ, kích thước mỗi state entry.
- **Watermark/TTL**: state giữ bao lâu, event đến muộn được xử lý thế nào.
- **Checkpoint I/O**: tốc độ và độ ổn định ghi state/offset lên storage bền vững.
- **Sink commit**: thời gian materialize/merge và ranh giới idempotency.
- **Restart time**: thời gian restore state trước khi bắt đầu xả backlog.
- **Replay horizon**: broker/source giữ event lâu hơn outage + recovery hay không.
- **Compatibility**: thay state schema, operator, key hoặc source có thể làm checkpoint không tương thích.

### Ước lượng state memory

Giả định có **5 triệu active keys** và mỗi khóa tiêu tốn trung bình **200 bytes trạng thái logic**:

```text
5.000.000 × 200 = 1.000.000.000 bytes
                ≈ 953,7 MiB dữ liệu logic
```

Đây là **số liệu logic thấp hơn** working set thực tế. Hash/index overhead, serializer, state-store backend, cache, RocksDB hoặc JVM, compaction và metadata có thể làm RAM/disk cần thiết lớn hơn nhiều. Kích thước trung bình 200 bytes cũng phải được đo, không suy từ schema đơn thuần.

Nếu window dài hơn làm active keys tăng gấp bốn, state có thể tăng đáng kể dù events/s không đổi. **Scaling CPU không tự sửa áp lực state/memory.**

### Quy tắc checkpoint

- Mỗi query/environment có checkpoint path riêng, truy cập được bằng workload identity phù hợp.
- Lưu trên storage bền vững với policy bảo vệ và giám sát latency/throttling.
- Không dùng local ephemeral disk làm **bản duy nhất** của checkpoint có giá trị khôi phục.
- Không xóa checkpoint để “khắc phục lag” nếu chưa có kế hoạch replay/idempotency.
- Nâng cấp stateful query cần thử tính tương thích với checkpoint hiện có.
- Với sink ngoài engine, checkpoint không tự bảo đảm hiệu ứng exactly-once end-to-end.

Đối với streaming trọng yếu, có thể chủ động giữ **capacity nền ổn định** và autoscale trong biên độ được kiểm thử thay vì co giãn liên tục làm restart state hoặc tăng checkpoint latency.

## 13. Kafka và giới hạn song song thực tế

Một topic Kafka có nhiều partition để phân phối tải, nhưng **partition count là quyết định dữ liệu và vận hành**, không đơn thuần một “nút tăng CPU”.

Giả sử topic có 12 partitions, consumer group có 8 consumer active: có thể phân phối nhiều partition cho một số consumer. Nếu tăng lên 16 consumer, trong mô hình đọc một consumer/partition của cùng group, có thể có tối đa **12 consumer nhận partition**, phần còn lại nhàn rỗi. Các framework có cách tổ chức task riêng, nhưng giới hạn cấp partition nguồn vẫn tồn tại.

Khi tăng partitions:

- Producer partitioning/key mapping có thể đổi; thứ tự chỉ được bảo đảm trong **một partition** theo semantics Kafka.
- Một key có thể chuyển partition nếu thuật toán phân phối thay đổi, cần xem ảnh hưởng ordering/state.
- Tải broker/network/storage và chi phí metadata tăng.
- Không thể tự giảm partitions ở mọi hệ/cấu hình như thay một thông số vô hại.
- Stateful processing có thể cần migration/repartition và kiểm tra khôi phục.

Broker capacity cần tính riêng: ingest bytes/s, retention, replication, số partitions, disk I/O, network và broker count. Ví dụ payload 23,44 MiB/s không đồng nghĩa broker chỉ cần 23,44 MiB/s disk bandwidth nếu có replication và consumer traffic. Đừng cộng nhân replication vào mọi thành phần mà không hiểu lưu lượng đã đo là logical hay physical.

### Khi nào nên tăng số partition?

Chỉ khi có bằng chứng partition/source parallelism là bottleneck, key distribution phù hợp, broker còn năng lực và có kế hoạch kiểm chứng ordering/consumer/checkpoint. Nếu sink warehouse chỉ commit 5.000 events/s, tăng Kafka partitions không làm toàn bộ pipeline vượt giới hạn sink.

## 14. Kubernetes hoặc cluster manager: requests, limits, quota và ưu tiên

Một tổ chức có thể chạy Spark trên Kubernetes, YARN hoặc nền tảng managed. Các cơ chế xếp lịch khác nhau, nhưng mục tiêu chung là **không để một pipeline giành hết tài nguyên**.

Ví dụ ResourceQuota cho một Kubernetes namespace của workload batch (**chỉ minh họa, cần phù hợp capacity thực tế**):

```yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: batch-resource-budget
  namespace: data-batch-prod
spec:
  hard:
    requests.cpu: "32"
    requests.memory: 128Gi
    limits.cpu: "64"
    limits.memory: 256Gi
    pods: "40"
```

Đây là một đối tượng Kubernetes hợp lệ về mặt cấu trúc phổ biến, **không phải** cấu hình trực tiếp cho từng Spark executor. Quota chỉ có hiệu lực khi được áp vào cluster và namespace phù hợp; phải thiết kế cùng LimitRange, priority/preemption, node capacity và workload identity. Quota không tự khiến cluster có thêm 32 vCPU để cấp.

### Lưu ý về limits

- CPU limits có thể gây throttling, nhất là với các burst cần tốc độ cao.
- Memory limit bị vượt có thể gây OOM kill; đặc biệt với Spark JVM/off-heap hoặc state store.
- Không đặt requests quá thấp chỉ để scheduler nhận nhiều pod rồi để job giành RAM ngoài dự kiến.
- Nếu cluster autoscaler được dùng, cần tính thời gian tạo node, ranh giới quota, giới hạn zone và khả năng giữ checkpoint.
- Control plane, daemonsets, log/metric collectors và các service hệ thống cũng cần tài nguyên, không dùng 100% node allocatable cho executor.

Đối với streaming có SLO nghiêm ngặt, dùng node pool hoặc priority phù hợp để backfill không preempt workload trọng yếu một cách bất ngờ.

## 15. Orchestrator: tính concurrency ở cấp toàn nền tảng

Một DAG/job có thể được giới hạn riêng nhưng **tổng đồng thời của nhiều DAG** mới quyết định tải lên nguồn/sink. Ví dụ ba pipeline cùng truy vấn PostgreSQL:

| Job | Connection đọc tối đa/run | Max active runs | Tải có thể tạo |
| --- | ---: | ---: | ---: |
| `ingest_orders` | 3 | 1 | 3 |
| `ingest_customers` | 2 | 1 | 2 |
| `backfill_orders` | 4 | 1 | 4 |
| **Tổng nếu chạy cùng lúc** | | | **9** |

Nếu database chỉ cho phép **6 kết nối đọc nặng** đồng thời, scheduler phải ngăn ba job cùng đạt mức trên. Có thể dùng Airflow pools, concurrency limits, workload queue hoặc hệ token/quota chia sẻ.

**Không giả định pool slots tự bằng JDBC connection.** Nếu mỗi task khi chạy mở 3 connections, pool cần được cấu hình theo “trọng số” tương ứng hoặc thiết kế lại tác vụ để tổng connection không vượt hạn mức. Kiểm tra phiên bản orchestrator hỗ trợ pool weights và hành vi retry.

### Retry và backfill cũng tiêu thụ capacity

- Một task thất bại đang retry có thể còn giữ kết nối/lock ở nguồn trong thời gian timeout.
- Một DAG backfill 30 ngày có thể tạo 30 runs đồng thời nếu không giới hạn.
- Một job hoàn tất phần lớn nhưng publish lỗi có thể được chạy lại và chiếm compute thêm lần nữa.
- Khi streaming lag tăng, nên ưu tiên compute/quota phục hồi thay vì để các task backfill giành tài nguyên.

Hãy đặt **resource budget theo tenant/product**, không chỉ `max_active_runs` ở từng DAG.

## 16. Chọn managed compute, serverless hay tự vận hành

Các hình thức có ưu nhược điểm, không có một lựa chọn tốt nhất cho mọi workload.

| Hình thức | Ưu điểm | Đánh đổi |
| --- | --- | --- |
| Cluster tự vận hành | Toàn quyền cấu hình runtime, mạng, storage, version | Quản lý node/patch/HA/observability, chi phí trực |
| Managed Spark cluster | Giảm công việc quản trị, thường tích hợp autoscale | Ràng buộc dịch vụ, cold start và tính năng theo phiên bản |
| Per-job ephemeral cluster | Cô lập batch, trả phí theo cửa sổ chạy | Startup overhead, cần bảo đảm bootstrap/dependency |
| Serverless batch/SQL | Không trực tiếp quản node, linh hoạt theo query/job | Billing/quota đặc thù, giới hạn cấu hình, khó kiểm soát concurrency |
| Dedicated streaming compute | Capacity ổn định, độ trễ dễ dự báo hơn | Tốn chi phí nền khi lưu lượng thấp |
| Shared warehouse/workgroup | Tận dụng capacity nhiều model/report | Contention, queueing, khả năng ảnh hưởng BI |
| Hybrid | Batch ephemeral, streaming reserved, warehouse theo nhu cầu | Nhiều boundary, cần cost và lineage xuyên hệ thống |

Lựa chọn nên dựa trên **benchmark cùng workload và SLO**, so sánh total cost of ownership (bao gồm công vận hành, giám sát, networking, support và rủi ro downtime), không chỉ giá VM/giờ.

### Dữ liệu nhạy cảm và mạng

Một dịch vụ rẻ hơn có thể không phù hợp nếu không đáp ứng khu vực lưu trữ, network isolation, IAM, KMS, audit hoặc chính sách dữ liệu. Không đưa dữ liệu production ra môi trường thử không được phê duyệt để đo hiệu năng.

## 17. Tối ưu chi phí của batch và streaming

Một mô hình tổng chi phí:

\[
C_{\mathrm{total}}=
C_{\mathrm{compute}}+
C_{\mathrm{storage}}+
C_{\mathrm{network}}+
C_{\mathrm{requests}}+
C_{\mathrm{operations}}
\]

Giá thực tế phụ thuộc nhà cung cấp, vùng, loại instance, tính phí theo giây/phút/giờ, storage class, broker/warehouse credits và chính sách sử dụng. Các số dưới đây **hoàn toàn giả định phục vụ học tập**.

### So sánh hai cấu hình batch

Cùng một input và business contract:

| Cấu hình | Workers | Thời gian tính phí | Giá giả định/worker-giờ | Compute cost |
| --- | ---: | ---: | ---: | ---: |
| B1 | 6 | 2 giờ | 0,75 USD | 9,00 USD |
| B2 | 12 | 1,35 giờ | 0,75 USD | 12,15 USD |

B2 chạy nhanh hơn nhưng compute cost cao hơn **35%**:

```text
B1: 6 × 2,00 × 0,75 = 9,00 USD
B2: 12 × 1,35 × 0,75 = 12,15 USD
(12,15 - 9,00) / 9,00 = 35%
```

Nếu cả hai đạt deadline và chất lượng như nhau, B1 có lợi thế chi phí compute. Nếu B1 không đạt deadline hoặc tạo incident, B2 có thể phù hợp hơn. Cần cộng startup, idle, storage/network và chi phí vận hành nếu được tính phí.

### Chi phí nền của streaming

Một service cần 4 workers liên tục, mỗi worker giả định 0,75 USD/giờ:

```text
4 × 24 × 0,75 = 72 USD/ngày
Trong 30 ngày: 72 × 30 = 2.160 USD
```

Nếu luôn tăng lên 6 workers, phần compute giả định trở thành **108 USD/ngày**, hay **3.240 USD/30 ngày**. Tăng capacity có thể cần thiết để đạt latency/recovery, nhưng không nên chỉ dựa trên một spike hiếm để cố định peak compute suốt tháng nếu hệ có buffer và SLO cho phép.

### Các cơ hội tối ưu chi phí

- Scale-to-zero cho job batch thật sự chạy thưa.
- Dùng file layout/partition pruning/incremental processing để giảm byte đọc.
- Giảm retry vô ích và small-file compaction không cần thiết.
- Điều chỉnh concurrency có phối hợp với nguồn/sink thay vì cấp thêm worker.
- Dùng tier tài nguyên khác nhau cho interactive, backfill và critical stream.
- Đo “chi phí trên GiB xử lý đúng” hoặc “chi phí trên một triệu event đã commit” thay vì chỉ “chi phí cluster”.
- Kiểm tra sự phù hợp của spot/preemptible cho batch có checkpoint và khả năng retry; cân nhắc kỹ với stateful streaming có recovery dài.

Không nên tối ưu chi phí bằng cách giảm retention nguồn dưới thời hạn cần replay hoặc tắt data quality, logging, encryption và quyền kiểm soát.

## 18. Availability, failover và phục hồi

Tài nguyên tính toán là một phần của độ tin cậy, không chỉ là thông lượng.

### Batch

- Job thất bại có thể retry theo partition nếu writer idempotent.
- Đầu vào cần snapshot/cursor hoặc logic cố định để chạy lại mà không lấy nhầm dữ liệu.
- Scheduler cần biết khi nào job vượt deadline, retry budget, số backfill runs.
- Có phương án chuyển node/zone và khởi động lại ở worker khác nếu một máy chết.
- Sink phải có commit/publish an toàn; job báo SUCCESS không đủ nếu data tests chưa đạt.

### Streaming

- Checkpoint bền vững và tương thích với query/state đang chạy.
- Source retention ≥ outage + thời gian recovery/replay cần thiết, cộng headroom an toàn.
- Có kế hoạch restart sau node/process loss, state restore, rebalance và catch-up.
- Không cho event đến muộn ghi đè dữ liệu hiện hành nếu contract có version order.
- Sink idempotent để replay không tạo duplicate effect.
- Giám sát trực tiếp consumer lag, state store health, checkpoint age và sink commit.

**RPO** (*Recovery Point Objective*) là lượng/thời gian mất dữ liệu chấp nhận được theo mục tiêu; **RTO** (*Recovery Time Objective*) là thời gian khôi phục dịch vụ mục tiêu. Cả hai cần diễn tập thực tế. Có checkpoint không tự bảo đảm RPO = 0 nếu source xóa event, checkpoint hỏng hoặc sink không thể khôi phục.

### Recovery capacity

Sizing streaming chỉ đủ chạy kịp tải nền là chưa đủ để **xả backlog sau outage**. Nếu `μ=λ` khi phục hồi, backlog sẽ không giảm. Cần một mức capacity `μ_recovery > λ` trong thời gian chấp nhận được.

Ví dụ 21,6 triệu event tồn sau downtime, muốn xả trong **30 phút** khi nguồn tiếp tục tới 12.000 events/s:

\[
\mu_{\mathrm{required}} =
12{,}000 + \frac{21{,}600{,}000}{1{,}800}
=24{,}000\ \text{events/s}
\]

Nếu baseline compute chỉ cho 18.000 events/s, phải có khả năng tăng năng lực tới mức đo được 24.000 events/s hoặc chấp nhận thời gian catch-up dài hơn, đồng thời kiểm tra giới hạn Kafka partitions/state và sink.

## 19. Mạng, storage và metadata là giới hạn của compute

### Network và egress

Khi Spark executors đọc dữ liệu từ object storage hoặc truyền shuffle giữa node/zone, network throughput và chi phí chuyển vùng có thể trở thành nút thắt. Thiết kế cần xét:

- Compute–storage có cùng region hoặc locality phù hợp không.
- Cross-zone traffic có đáng kể khi shuffle hoặc broker replication không.
- Throughput của connector, gateway, NAT, private endpoint và DNS.
- Chính sách mạng có chặn data exfiltration và tách môi trường không.
- KMS/token calls có bị throttling khi hàng nghìn tasks đồng thời không.

### Storage và state

- Object store có thể mở rộng tốt cho batch, nhưng nhiều object nhỏ làm planning/listing và metadata tốn kém.
- Streaming state/checkpoint có pattern ghi nhỏ, lặp lại và nhạy với latency khác scan file lớn.
- Local SSD hỗ trợ shuffle/spill nhưng không thay durable lakehouse hoặc checkpoint.
- Compaction/vacuum cần tài nguyên riêng và tôn trọng snapshot/retention.
- Metadata catalog/metastore có thể nghẽn khi job tạo quá nhiều partition/file/table commits.

Tăng CPU khi bottleneck nằm ở catalog API hoặc commit serialization không giải quyết vấn đề; phải đo latency per operation và xem có thể thay layout, batch commit hay cơ chế publication không.

## 20. Bảo mật, phân quyền và chi phí quản trị

Đưa compute lên nhiều node hơn làm tăng số workload identities, kết nối và đường truy cập dữ liệu. Cần kiểm soát:

1. **Environment isolation:** dev/staging/prod có namespace/cluster/role/bucket/checkpoint riêng.
2. **Least privilege:** batch ingestion chỉ đọc nguồn cần thiết, streaming chỉ ghi sink được cấp; không dùng một admin token chung cho mọi job.
3. **Secret management:** password/token được inject từ backend an toàn, không hard-code trong YAML/notebook/Spark logs.
4. **Encryption:** dữ liệu in-transit/at-rest, quyền KMS và nơi lưu checkpoint/state.
5. **Audit:** ai thay cluster size, resource quotas, IAM, checkpoint path, retention hoặc policy scale.
6. **Data classification:** PII hoặc dữ liệu hạn chế có thể yêu cầu account/network/region isolation.
7. **Cost attribution:** tag bằng `service`, `team`, `environment`, `workload_id`, `job_run_id` nếu nền tảng hỗ trợ.
8. **Quota và approval:** workload nhạy cảm hoặc batch lớn cần giới hạn trước khi cấp thêm concurrency.

Tách cluster không thay thế data governance; quyền truy cập ở warehouse, object storage và catalog vẫn phải được kiểm soát độc lập.

## 21. Quan sát tài nguyên và SLO trong runtime

| Lớp | Chỉ số cần theo dõi | Dấu hiệu cần điều tra |
| --- | --- | --- |
| Cluster | Allocated/used CPU, memory, node pressure, pod pending | Vừa tốn phí vừa không tận dụng; thiếu capacity thực |
| Spark | Active tasks, stage duration, skew, shuffle read/write, spill, GC | Một số task chậm hoặc memory-bound |
| Storage | Read/write throughput, file count/size, object request errors | Small files, throttling, commit chậm |
| Source DB/API | QPS, active connections, p95 latency, 429/5xx | Quá tải nguồn do tăng concurrency |
| Kafka | Bytes/s, partition lag, broker disk/network, under-replicated partitions | Khó giữ retention, broker quá tải |
| Streaming engine | Processing rate, batch duration, input rate, state size, checkpoint age | Backlog tăng, state memory/commit nghẽn |
| Sink | Commit latency, retries, conflicts, data correctness | Ghi không kịp dù engine đọc nhanh |
| Data product | Freshness, completeness, uniqueness, business totals, lineage | Job xanh nhưng dữ liệu thiếu/sai |
| Chi phí | Billed worker-hours, cost/GiB, cost/million events | Đội tài nguyên nhưng thông lượng không tăng |
| Reliability | Restart duration, replay success, RTO/RPO, DLQ | Kế hoạch phục hồi không đáp ứng mục tiêu |

### Ba loại độ trễ nên đo riêng

- **Source-to-sink lag:** thời gian từ nguồn phát/ghi nhận đến khi dữ liệu commit và có thể đọc tại sink.
- **Processing time:** thời gian engine xử lý và ghi một batch/micro-batch.
- **Queueing/waiting time:** job đợi scheduler/cluster, hoặc event đợi trong broker.

Nếu freshness tăng do queueing 15 phút, tối ưu CPU task nhanh thêm 5% có thể ít giá trị. Cần xác định đúng phần đóng góp độ trễ.

### Alert có hành động

Một cảnh báo hữu ích nên nói “consumer lag liên tục tăng trong 10 phút, nguồn 14.000 events/s, sink commit chỉ 10.000, checkpoint vẫn cập nhật nhưng state memory đang đạt ngưỡng”, thay vì chỉ “CPU > 80%”. Ngưỡng phải xuất phát từ baseline/SLO, không tự coi CPU cao là lỗi nếu workload vốn CPU-bound và vẫn đạt mục tiêu.

## 22. CI/CD và Infrastructure as Code cho tài nguyên compute

Tài nguyên phải được quản lý như **cấu hình có phiên bản** thay vì thay thủ công ngoài quy trình.

```mermaid
flowchart TD
    A["PR: workload profile + IaC + Spark config"] --> B["Schema validation / secret scan / policy"]
    B --> C["Ước lượng quota, capacity và chi phí"]
    C --> D["Test logic/data contract + retry"]
    D --> E["Staging benchmark, load/soak/failure tests"]
    E --> F{"Approval theo mức tác động?"}
    F -- "Không" --> A
    F -- "Có" --> G["Deploy batch/streaming profile"]
    G --> H["Post-deploy resource + freshness + quality"]
    H --> I{"Đạt guardrail?"}
    I -- "Không" --> J["Rollback/correct state có kiểm soát"]
    I -- "Có" --> K["Chốt config và baseline mới"]
```

### Profile kiểm soát theo workload

```yaml
# Ví dụ schema nội bộ, chưa tự có tác dụng trên cloud.
service: DATA_ENGINEERING
environment: prod
workload_id: orders-stream
workload_type: stateful_streaming
slo:
  max_p95_freshness_seconds: 60
  recovery_target_minutes: 30
capacity:
  min_workers: 4
  max_workers: 8
  cores_per_worker: 4
  memory_gib_per_worker: 16
  target_sustained_events_per_second: 18000
  source_partitions: 12
  max_source_read_connections: null
safety:
  checkpoint_namespace: "s3a://lake-prod/checkpoints/orders-stream-v1"
  require_idempotent_sink: true
  allow_checkpoint_reset: false
  allow_cross_environment_access: false
evidence:
  benchmark_id: "bench-orders-stream-example"
  contract_version: "orders-events-v1"
  recovery_test_id: "recovery-example-01"
```

Các giá trị chỉ mang tính minh họa, **không bảo đảm min_workers=4 đạt 18.000 events/s**. CI và deployment phải kiểm tra benchmark, nguồn/sink, quotas và ánh xạ profile tới API thực. Ngưỡng freshness 60 giây cũng phải được kiểm chứng trong cả tải nền lẫn burst phù hợp SLO.

### Các gate có thể tự động hóa

- Kiểm tra kiểu, min/max, workload/environment và khoảng giá trị tài nguyên.
- Phát hiện source/sink/checkpoint từ môi trường khác.
- Kiểm tra quota CPU, RAM, disk, connections, namespace và ngân sách tháng.
- Phát hiện thay đổi nhạy cảm: checkpoint, state schema, Kafka partitions, IAM, retention.
- Đảm bảo logic SQL/Spark và data contract test không bị tắt khi tăng tốc.
- Chạy load test, soak test, failure injection, restart và replay trên staging.
- Lưu commit/config SHA, artifact digest, workload owner, approvals.
- So sánh runtime thực với khai báo (drift detection) và tạo cảnh báo.
- Đặt rollback threshold dựa trên data quality, latency, error rate và cost.

**Thay đổi tài nguyên không hoàn toàn “không ảnh hưởng dữ liệu”.** Việc tăng writer concurrency hoặc thay streaming checkpoint có thể làm khác hành vi commit, ordering và idempotency; phải đánh giá mức ảnh hưởng tương ứng.

## 23. Benchmark batch và streaming sao cho có thể so sánh

### Quy trình chung

1. Chọn input snapshot hoặc event stream test có phân phối đại diện.
2. Ghi chính xác version Spark/connector/SQL, config, resource quota và dữ liệu.
3. Xác định 1–2 biến muốn thử: số executor, memory, partitions hoặc source rate.
4. Chạy nhiều lần và đo median/P95 khi có ý nghĩa; kiểm soát cache, warm-up và contention.
5. Kiểm tra output schema, business metrics, duplicate, missing và idempotency.
6. Đo source/sink impact, startup, cost và event-time freshness, không chỉ task runtime.
7. Đặt thử nghiệm dưới burst/backfill và một lỗi thực tế: worker kill, source throttling hoặc sink timeout.
8. Lưu benchmark report và ra quyết định dựa trên SLO, cost và recovery.

### Batch benchmark cần thêm

- Tổng thời gian bao gồm start-up và publish.
- Tổng GiB/records input, physical bytes scan và bytes shuffle.
- CPU seconds, task time p95/max, spill, GC và số file output.
- Time để quality tests hoàn tất và consumer nhận data.
- Tác động khi backfill nhiều ngày và khi source database bị giới hạn.

### Streaming benchmark cần thêm

- Tải nền ổn định đủ lâu để phát hiện memory leak/state growth.
- Burst và thời gian xả backlog.
- State size, checkpoint latency, state-store disk/compaction.
- Restart từ checkpoint cũ và kiểm tra offset/replay.
- End-to-end P95/P99 lag, không chỉ records pulled.
- Tỷ lệ missing/trùng và consumer behavior sau failover.

**Không suy từ một lần thử nhỏ rằng throughput sẽ tăng tuyến tính** khi số workers tăng gấp đôi. Skew, broker partitions, sink commits, driver và network thường tạo diminishing returns.

## 24. Một số anti-pattern cần tránh

| Anti-pattern | Tác hại | Khắc phục |
| --- | --- | --- |
| Một cluster 24/7 phục vụ mọi batch và stream | Tốn baseline, noisy neighbor | Pool riêng hoặc quota/priority phù hợp |
| Chọn worker theo số dòng mà không đo byte/CPU/state | Sizing thiếu RAM/I/O | Workload profile và benchmark |
| Tăng Spark executors khi JDBC source nghẽn | DB bị quá tải, runtime không giảm | Giới hạn connection và tách ingestion khỏi compute |
| Dùng Kafka partitions bằng số CPU cluster | Không dựa trên key/ordering/broker capacity | Thiết kế partition theo throughput và state semantics |
| Autoscale streaming quá mạnh | Khởi động/rebalance/state restore làm lag tăng | Benchmark scaling bounds và giữ capacity nền |
| Lưu checkpoint chỉ ở local disk worker | Restart mất tiến độ/state | Durable storage có quyền kiểm soát |
| Xóa checkpoint để xả backlog | Replay sai, mất/trùng dữ liệu | Runbook migration/recovery |
| Gộp batch và backfill vào pool critical stream | Stream tăng lag khi backfill lớn | Isolation, pools, budgets |
| Requests/limits không tính memory overhead | OOMKilled hoặc CPU throttling | Sizing heap/off-heap/JVM và node |
| Benchmark chỉ tốc độ đọc Kafka | Sink chưa commit, lag sai | Đo source-to-sink và data quality |
| Chạy nhiều job với mỗi job tự giữ quota nguồn | Tổng tải vượt DB/API limit | Quota/pool toàn nền tảng |
| Dùng dữ liệu dev để suy ra skew prod | Thiếu hot keys, size distribution | Staging có dữ liệu đại diện/an toàn |
| Chỉ xem giá/giờ của instance | Bỏ phí startup, storage, egress, ops | Total cost và chi phí/đơn vị dữ liệu đúng |
| Tăng parallelism làm lỗi dữ liệu | Ghi trùng/lost update khi retry | Transaction, idempotent writer, correctness tests |
| Tắt logging hoặc quality để benchmark nhanh | Đánh giá workload khác production | Giữ guardrails và nêu chênh lệch thí nghiệm |
| Không có thời gian recovery trong sizing | Stream xử lý tải nền nhưng không xả được backlog | Capacity phục hồi và retention đủ dài |

## 25. Bài thực hành: chọn hạ tầng cho hai workload độc lập

### Bối cảnh

Một đội Data Engineering dùng lakehouse và Spark, có Kafka phục vụ dòng sự kiện. Họ cần thiết kế **hai workload độc lập**, không cộng dồn throughput hoặc dữ liệu giữa hai bài toán; giả định quyền truy cập và data contracts đã được phê duyệt.

**Workload A – batch:** Đọc **480 GiB/ngày** từ object storage, biến đổi và publish bảng fact. Deadline xử lý toàn bộ **120 phút**. Benchmark đo các giới hạn trong điều kiện hiện tại:

- Source read throughput: **90 MiB/s**.
- Spark transformation throughput: **100 MiB/s**.
- Lakehouse sink commit/write throughput: **75 MiB/s**.
- Startup, validation và publish overhead: **15 phút** ngoài thời gian luồng dữ liệu (giả định không overlap).
- Cấu hình thử: **6 workers**, mỗi worker **0,75 USD/giờ** nếu được tính phí xuyên suốt runtime.
- Dữ liệu đầu vào/đầu ra được giả định cùng volume cho phép tính throughput sơ bộ; phép biến đổi bảo toàn lượng byte tương đương theo mục đích mô hình.

**Workload B – streaming:** Kafka có **12 partitions**, tải nền **10.000 events/s**, năng lực xử lý và commit sink đã benchmark là **14.000 events/s**. Trong 10 phút, nguồn tăng lên **18.000 events/s**, sau đó trở về nền. Giả định tốc độ duy trì ổn định và stream có idempotent sink, checkpoint bền vững, source giữ dữ liệu đủ lâu để replay. Tài nguyên streaming chạy 24/7 với **4 workers**, giá giả định **0,75 USD/giờ/worker**.

Mục tiêu: sau burst, backlog cần được xả và freshness trở về bình thường; cần xem khả năng xả backlog trong **15 phút**. Trong một tình huống downtime riêng, stream bị dừng **30 phút** ở tải nền và phải khôi phục mà không mất event.

### Yêu cầu

1. Tính throughput tối thiểu của A theo 480 GiB và 120 phút, rồi tính theo **thời gian còn lại sau overhead**.
2. Với giới hạn 90/100/75 MiB/s, chỉ ra nút thắt và **lower bound runtime** nếu các bước stream dữ liệu overlap hoàn hảo; kết luận A có đạt 120 phút không sau overhead.
3. Nếu sink tăng từ 75 lên 100 MiB/s, có thể kết luận chắc chắn A đạt deadline không? Giải thích.
4. Tính compute cost nếu A chạy 120 phút và nếu chạy 135 phút; nêu giả định billing.
5. Với B, tính backlog do burst 18.000 events/s trong 10 phút và thời gian xả sau khi về tải nền.
6. Với B, backlog tăng bao nhiêu sau 30 phút downtime? Cần năng lực xử lý và commit bao nhiêu để xả backlog downtime trong 30 phút tiếp theo?
7. Một kỹ sư muốn tăng Kafka consumers từ 12 lên 24 trong cùng consumer group nhưng không tăng topic partitions. Điều đó có làm active partition consumers thành 24 không?
8. Thiết kế compute topology để batch/backfill không làm streaming chậm và nêu ít nhất hai biện pháp bảo vệ nguồn/sink dùng chung.
9. Đề xuất SLO, metrics và một fault-injection test có thể chứng minh quy trình recovery đáp ứng yêu cầu.
10. Viết các trường cấu hình/metadata phải gắn vào CI/CD, kể cả quota, workload identity, checkpoint và rollback criteria.

### Gợi ý tự đối chiếu

#### Workload A

`480 GiB = 491.520 MiB`.

- Nếu dành toàn bộ 120 phút cho data processing: `491.520 / 7.200 ≈ 68,27 MiB/s`.
- Trừ 15 phút overhead, còn **105 phút = 6.300 giây**, yêu cầu `491.520 / 6.300 ≈ 78,02 MiB/s`.
- Sink hiện chỉ đạt **75 MiB/s** nên bottleneck là sink. Lower bound data processing `491.520 / 75 = 6.553,6 giây ≈ 109,23 phút`.
- Thêm 15 phút overhead không overlap, tổng lower bound khoảng **124,23 phút**. Vì ngay lower bound đã vượt 120 phút, **A không đạt deadline với năng lực/giả định hiện tại**.

Nếu tăng sink lên 100 MiB/s, source 90 MiB/s trở thành bottleneck mới. Lower bound xử lý `491.520 / 90 ≈ 91,02 phút`, cộng 15 phút overhead khoảng **106,02 phút**; có **dư địa lý thuyết**, nhưng chưa thể bảo đảm deadline vì stage boundaries, shuffle, skew, GC, task retries và commit có thể làm runtime cao hơn lower bound. Cần benchmark end-to-end.

Compute cost tính theo 6 workers được tính phí đúng theo thời gian được giả định:

- 120 phút: `6 × 2,00 × 0,75 = 9,00 USD`.
- 135 phút: `6 × 2,25 × 0,75 = 10,125 USD`, tức **10,13 USD nếu làm tròn tới cent**.

Nếu nhà cung cấp làm tròn thời gian hoặc có phí startup/cluster idle, chi phí thực tế khác.

#### Workload B

- Burst kéo dài 600 giây, năng lực thấp hơn tải đến **4.000 events/s** → backlog tăng `4.000 × 600 = 2.400.000 events`.
- Sau burst, năng lực dư `14.000 − 10.000 = 4.000 events/s` → cần `2.400.000 / 4.000 = 600 giây = 10 phút` để xả backlog trong mô hình lý tưởng. **Đạt mục tiêu 15 phút** nếu capacity và sink giữ nguyên, không có overhead khác.
- Downtime 30 phút tại 10.000 events/s → backlog `10.000 × 1.800 = 18.000.000 events`.
- Muốn xả riêng backlog ấy trong 30 phút tiếp theo, trong khi vẫn nhận thêm 10.000 events/s, cần capacity `10.000 + 18.000.000 / 1.800 = 20.000 events/s`. Capacity 14.000 hiện tại không đạt; phải tăng tới mức đã benchmark, đổi giới hạn hệ thống hoặc điều chỉnh RTO/freshness theo policy.
- Kafka có 12 partitions nên tăng consumers cùng một group lên 24 **không làm 24 consumers được gán partition đang hoạt động** theo mô hình phân phối thông thường. Phải kiểm tra bottleneck broker, partition skew và sink trước khi tăng partitions.
- Compute baseline giả định của streaming là `4 × 24 × 0,75 = 72 USD/ngày` hoặc **2.160 USD trong 30 ngày**, chưa gồm Kafka, storage, network và monitoring.

Một topology phù hợp có batch ephemeral pool, streaming pool ổn định và pool backfill riêng, cùng quota tổng cho nguồn/sink, workload identity riêng và checkpoint durable. Sau burst hoặc downtime, xác minh **event được commit**, checkpoint tiến lên, không có duplicate effect, freshness/lag phục hồi và data quality pass; không chỉ đo tốc độ consumer poll.

## 26. Checklist lựa chọn hạ tầng trước production

### Mục tiêu và dữ liệu

- [ ] Workload có owner, contract, freshness/deadline, RPO/RTO và ngân sách.
- [ ] Đã đo volume, bytes/event, peak, skew, state size và retention thực tế.
- [ ] Đã xác định nút thắt nguồn, compute, sink, network và metadata.
- [ ] Biết các nguồn/sink được dùng chung và quota tổng theo giờ cao điểm.

### Kiến trúc và tài nguyên

- [ ] Batch được scale theo job/window, không giữ worker vô ích nếu không cần.
- [ ] Streaming có baseline capacity, headroom, durable checkpoint và kế hoạch xả backlog.
- [ ] Requests/limits CPU/RAM tính cả driver, executor overhead, local disk và dịch vụ hệ thống.
- [ ] Có giới hạn Spark tasks, Kafka partitions, JDBC connections, writer concurrency hợp lý.
- [ ] Backfill/interactive được tách khỏi workload critical hoặc có bảo đảm quota/priority.
- [ ] IAM, namespace, network và checkpoint của dev/staging/prod được cô lập.

### Kiểm thử và vận hành

- [ ] Có benchmark end-to-end với input đại diện, cùng code/contract và quality tests.
- [ ] Có burst/load, soak, restart, replay và backpressure tests trên môi trường an toàn.
- [ ] Ghi commit, config revision, artifact digest, input snapshot/offset, run ID và costs.
- [ ] Có cảnh báo cho queue time, sink lag, checkpoint age, data freshness và data quality.
- [ ] Có runbook rollback/migration state và kiểm tra dữ liệu sau recovery.
- [ ] Có review/approval khi thay checkpoint, Kafka partitions, IAM hoặc capacity lớn.
- [ ] CI/CD kiểm tra quota, cost guardrails, environment isolation và drift.
- [ ] Chi phí được phân bổ theo workload, không chỉ theo cluster chung.

## 27. Tổng kết

Thiết kế compute cho Data Engineering không phải là chọn một cỡ máy cố định, mà là xác định **năng lực cần thiết cho đường dữ liệu từ nguồn đến sink**, đồng thời đáp ứng deadline của batch, freshness và recovery của streaming. Sizing phải dựa trên đơn vị dữ liệu, benchmark, bottleneck, state, nguồn/sink limits và các bất biến chất lượng.

Batch thường hưởng lợi từ tài nguyên co giãn theo phiên chạy, trong khi streaming đòi hỏi capacity nền, checkpoint bền vững, headroom và kế hoạch xả backlog. Spark, Kafka, warehouse, dbt, orchestrator và hạ tầng đều có ranh giới parallelism riêng; tăng tài nguyên ở một tầng chưa chắc tăng throughput toàn hệ.

Khi workload profile, resource quotas, cost attribution, benchmark, bảo mật, DataOps CI/CD và runbook recovery được quản lý thống nhất, nền tảng mới vận hành hiệu quả mà không đánh đổi tính đúng dữ liệu, độ tin cậy hoặc khả năng kiểm soát chi phí.

