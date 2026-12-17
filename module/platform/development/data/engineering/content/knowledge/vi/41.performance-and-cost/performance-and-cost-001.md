# Lập đường cơ sở về thời gian, tài nguyên và chi phí mỗi pipeline

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **đường cơ sở (baseline)** của pipeline Data Engineering là gì, phân biệt baseline đo được với mục tiêu SLO và với cấu hình mặc định của công cụ.
2. Xác định phạm vi và các mốc đo **thời gian đầu-cuối, thời gian từng công đoạn, độ trễ hàng đợi, độ mới dữ liệu**, thông lượng và tỉ lệ xử lý thành công.
3. Đo và tính **tài nguyên sử dụng/được cấp phát** như vCPU-hour, GiB-hour, I/O, shuffle, spill, dung lượng lưu trữ và mức sử dụng kho SQL.
4. Quy đổi số đo thành **chi phí trên một lần chạy, mỗi GiB đầu vào, mỗi triệu bản ghi hợp lệ và mỗi sản phẩm dữ liệu**, có đối soát với hóa đơn và phân bổ tài nguyên chia sẻ.
5. Thiết kế cách thu thập mẫu, lập dashboard và thử nghiệm tối ưu để so sánh công bằng, cảnh báo hồi quy mà không đánh đổi tính đúng, an toàn hoặc SLO.

Trong **Data Engineering**, cùng một pipeline có thể xử lý batch hằng đêm, một luồng Spark Structured Streaming liên tục và các mô hình dbt xây Gold trong lakehouse. Khi chạy chậm hoặc chi phí tăng, không thể tối ưu bằng cảm giác “Spark tốn nhiều CPU” hay “dbt lâu hơn hôm qua”. Cần có đường cơ sở ghi lại **khối lượng công việc, kết quả dữ liệu, thời gian, tài nguyên, chi phí và bối cảnh vận hành** để biết sự thay đổi đến từ mã, dữ liệu, tài nguyên, giá dịch vụ hay hệ thống bên ngoài.

> Các mức giá, số liệu, tên asset, số lượng executors, ngưỡng và tình huống trong bài đều là **giả định đào tạo**, không phải bảng giá của nhà cung cấp. Công thức và phép đo phải được đối chiếu với cách tính phí thực tế, cách hoạt động của Spark, dbt adapter, warehouse, cloud và nền tảng orchestration của tổ chức.

## 1. Baseline là gì và không phải là gì?

**Baseline** là tập quan sát được chuẩn hóa và gắn ngữ cảnh từ một giai đoạn vận hành đại diện, dùng làm điểm tham chiếu khi điều tra, lập kế hoạch tài nguyên và đánh giá thay đổi.

| Khái niệm | Câu hỏi trả lời | Ví dụ minh họa |
| --- | --- | --- |
| **Baseline quan sát** | Hệ thống thông thường đã hoạt động như thế nào? | Batch 100 GiB có thời gian đầu-cuối p50 khoảng 70 phút |
| **SLO / cam kết vận hành** | Hệ thống **cần** đạt điều gì? | Snapshot Gold phải sẵn sàng trước 08:00 mỗi ngày |
| **Budget** | Được phép tiêu bao nhiêu? | Ngân sách xử lý 1 tháng được phê duyệt |
| **Benchmark** | Thử nghiệm có kiểm soát cho thấy phiên bản/cấu hình nào tốt hơn? | So Spark 8 executors với 12 executors trên cùng snapshot |
| **Forecast** | Nếu lưu lượng hoặc cách vận hành thay đổi, có thể tiêu bao nhiêu? | Dự báo gấp đôi GiB đầu vào và kiểm tra bottleneck |

Baseline **không phải** giá trị thấp nhất trong một lần chạy may mắn, không phải SLO và cũng không phải lý do để chấp nhận hệ thống đang vi phạm mục tiêu. Nếu p95 hiện tại là 95 phút nhưng SLO yêu cầu 60 phút, baseline vẫn cần ghi đúng 95 phút để thể hiện **khoảng cách cần khắc phục**.

### 1.1. Cần lập đường cơ sở ở mức nào?

| Mức độ | Đơn vị phân tích | Dùng để làm gì? |
| --- | --- | --- |
| **Data product** | Dataset/API/BI mà consumer nhìn thấy | Biết sản phẩm nào chậm, tốn tiền và ảnh hưởng người dùng |
| **Pipeline đầu-cuối** | Nguồn → ingest → transform → Gold → publish | Biết tổng thời gian, chi phí và chất lượng toàn tuyến |
| **Stage/job** | CDC, Spark batch, dbt model, quality gate | Tìm nút nghẽn và nơi nên tối ưu |
| **Compute/storage resource** | Cluster, executor, warehouse, bucket, network | Phân tích tài nguyên được cấp phát, sử dụng và hóa đơn |
| **Workload cohort** | Cùng mode, vùng dữ liệu, quy mô, cấu hình và mùa vụ | So sánh có ý nghĩa giữa các lần chạy |

Đối tượng chính của bài là **mỗi pipeline**, nhưng phép đo ở mức job/stage và hóa đơn cấp tài khoản là dữ liệu đầu vào để tạo được con số đầu-cuối có thể kiểm chứng.

## 2. Chốt phạm vi và các mốc thời gian đầu-cuối

Giả sử hệ thống xử lý đơn hàng:

~~~mermaid
flowchart LR
    SRC["Nguồn orders<br/>CDC / batch export"] --> ING["Ingest + broker<br/>landing / Bronze"]
    ING --> Q["Đợi lịch / tài nguyên"]
    Q --> SP["Spark<br/>Silver / lakehouse"]
    SP --> DBT["dbt + warehouse<br/>Gold"]
    DBT --> PUB["Quality gate<br/>publish + BI"]
    OBS["Run metadata + metrics<br/>logs + billing + lineage"] -.-> ING
    OBS -.-> SP
    OBS -.-> DBT
    OBS -.-> PUB
~~~

Các mốc cần ghi:

| Timestamp | Sự kiện | Ý nghĩa đối với baseline |
| --- | --- | --- |
| `source_cutoff_at` | Cửa sổ nguồn đã chốt theo policy | Dữ liệu đầu vào nào đủ điều kiện được xử lý |
| `scheduled_at` | Thời điểm job được dự kiến khởi chạy | Biết độ trễ so với lịch |
| `queued_at` | Yêu cầu được đưa vào hàng đợi | Tách thời gian chờ tài nguyên |
| `started_at` | Job thực sự bắt đầu xử lý | Mốc đo runtime |
| `input_snapshot_at` | Đã cố định hoặc chọn input/offset | Biết mã đã xử lý phiên bản dữ liệu nào |
| `stage_finished_at` | Stage đã commit hoặc hoàn thành | Tính runtime của từng bước |
| `gold_committed_at` | Bảng đầu ra đã ghi xong | Chưa chắc chất lượng đạt hoặc consumer nhìn thấy |
| `verified_at` | Quality tests trên snapshot đã commit đạt | Phân biệt job thành công và dữ liệu đủ điều kiện |
| `consumer_visible_at` | Consumer/BI nhìn thấy phiên bản sản phẩm | Mốc kết thúc thực tế của cam kết đầu-cuối |

Thống nhất **UTC** trong telemetry và chỉ chuyển sang `Asia/Ho_Chi_Minh` để diễn giải lịch kinh doanh. Với batch theo ngày, ghi rõ business date; với streaming, ghi event time, processing time, watermark và thông tin late arrival. Các phép đo mang ý nghĩa khác nhau:

\[
\text{Queue wait} = t_{\mathrm{started}} - t_{\mathrm{queued}}
\]

\[
\text{Job runtime} = t_{\mathrm{finished}} - t_{\mathrm{started}}
\]

\[
\text{End-to-end delivery time} =
t_{\mathrm{consumer\ visible}} - t_{\mathrm{source\ cutoff}}
\]

Nếu cần đo từ lúc dữ liệu phát sinh đến BI, phải đo riêng **event-to-consumer latency** từ `event_time` hoặc `source_committed_at`. Không dùng tên `latency` chung chung khi các nhóm đang dùng mốc nguồn khác nhau.

### 2.1. Thời gian tuần tự, chạy song song và critical path

Với năm công đoạn chạy **tuần tự**, tổng thời gian có thể cộng:

\[
T_{\mathrm{E2E}} = T_{\mathrm{ingest}} + T_{\mathrm{queue}}
+ T_{\mathrm{Spark}} + T_{\mathrm{dbt}} + T_{\mathrm{verify/publish}}.
\]

Nếu Spark và một job dimension chạy song song, **không** cộng toàn bộ duration của hai nhánh. Thời gian đầu-cuối được đo bằng mốc bắt đầu–kết thúc của đồ thị tác vụ; phần lớn ảnh hưởng bởi **critical path** (đường phụ thuộc kéo dài nhất), hàng đợi và các lần retry. Tổng **tài nguyên/chi phí** của các nhánh vẫn cần tính cả hai, kể cả khi chúng chạy đồng thời.

Ví dụ hai job song song A = 25 phút, B = 40 phút, sau đó Gold = 10 phút: thời gian đường tới Gold là **50 phút**, không phải 75 phút, nếu không có thêm delay khác.

### 2.2. Không đánh đồng runtime với freshness

Một job chạy 12 phút nhưng bắt đầu trễ 90 phút có thể gây chậm sản phẩm hơn job chạy 40 phút đúng giờ. Với data product, cần đo cả:

- **Delivery timeliness:** dữ liệu của cửa sổ đã đến hạn được phát hành trước deadline?
- **Consumer-visible freshness:** thời điểm/cửa sổ mới nhất mà BI/API thực sự phục vụ.
- **Completeness & quality:** cửa sổ đã đủ bản ghi kỳ vọng và qua kiểm tra chưa?
- **Processing duration:** Spark/dbt thực sự dùng bao lâu?

Tối ưu thời gian Spark không có giá trị nghiệp vụ nếu hệ thống vẫn tắc nghẽn do CDC, warehouse queue hoặc cache BI không refresh.

## 3. Bộ chỉ số đường cơ sở theo ba trục

### 3.1. Trục thời gian

| Metric | Đơn vị | Diễn giải |
| --- | --- | --- |
| E2E elapsed time | phút/giờ | Từ mốc nguồn đến consumer thấy phiên bản mới |
| Stage runtime | phút/giây | Chặng nào chậm; cần tách queue khỏi execution |
| Queue/scheduling delay | phút | Tài nguyên hoặc điều phối khiến job phải đợi |
| p50, p95, p99 duration | phút | Mô tả phân phối; cần đủ số mẫu và quy ước percentile |
| Retry count & retry delay | lần, phút | Chi phí thời gian do lỗi tạm thời hoặc thiết kế retry |
| Throughput | event/s, GiB/h | Năng lực xử lý; cần nói rõ input/output và điều kiện đếm |
| SLA/SLO miss count | lần | Tác động lên deadline chứ không chỉ runtime |
| Data-product age | phút | Độ cũ phiên bản consumer đang thấy |

Trong Spark Structured Streaming, **micro-batch duration**, **trigger interval** và **input rows per second/processed rows per second** phải được đọc cùng state, backlog và sink commit. Một batch xử lý nhanh không chứng minh luồng đang theo kịp nguồn nếu backlog tăng.

### 3.2. Trục tài nguyên

| Metric | Đơn vị | Cần đo từ đâu/vì sao |
| --- | --- | --- |
| vCPU-hours được cấp phát | vCPU·h | Số vCPU được giữ theo thời gian, có xét autoscale |
| CPU time thực dùng | CPU·s hoặc core·h | Cho biết mức bận tính toán so với đã cấp phát |
| Memory-hours được cấp phát | GiB·h | Số GiB được giữ theo thời gian, liên quan giá/khả năng chạy |
| Peak memory / GC time | GiB, giây | Phát hiện áp lực bộ nhớ, OOM, chi phí dọn rác |
| Input / output read–write | GiB hoặc bytes | Dung lượng thực đọc/ghi sau nén và hiệu ứng pushdown |
| Shuffle read/write và spill | GiB | Phát hiện join/groupBy đắt, skew, dữ liệu bị tràn xuống đĩa |
| Scan/slot/credit usage | bytes scanned, slot-ms, credits | Đặc thù SQL warehouse/dbt, không mặc định là vCPU |
| Network transfer / egress | GiB | Chi phí mạng có thể cao khi liên vùng/đối tác |
| Storage occupancy | GiB·day hoặc GiB·month | Chi phí tồn trữ bản gốc, output, checkpoint, snapshot, backup |
| Worker/node utilization | % và phân phối | Tài nguyên cấp thừa, thiếu hoặc skew |

**vCPU-hour được cấp phát không bằng CPU-hour thực dùng.** Ví dụ giữ 32 vCPU trong 45 phút là 24 vCPU-hour **cấp phát**, kể cả CPU chỉ bận một nửa thời gian. Một nền tảng tính tiền theo tài nguyên cấp phát, một nền tảng tính theo DBU/credit/slot hoặc thời gian VM; muốn tính tiền phải theo **đơn vị billing thực**.

Tương tự, mức **memory peak** không thể nhân trực tiếp với thời gian để ra memory-hours chính xác nếu autoscale hoặc thay đổi cấp phát liên tục. Trong hệ thống thay đổi theo thời gian:

\[
\text{Allocated vCPU-hours}
= \sum_i \text{vCPU}_i \times \Delta t_i\;(\mathrm{hours}),
\]

\[
\text{Allocated GiB-hours}
= \sum_i \text{GiB}_i \times \Delta t_i\;(\mathrm{hours}).
\]

Nếu cluster có driver, coordinator hoặc node quản lý được tính phí, phải tính theo billing thực tế hoặc tách dòng chi phí đó. Không cộng đôi worker cost đã được bao trong đơn giá compute khác.

### 3.3. Trục chi phí và giá trị

| Metric | Công thức ý nghĩa | Lưu ý |
| --- | --- | --- |
| Cost per run | Tổng chi phí được phân bổ cho lần chạy | Phải nói rõ scope bao gồm Spark, dbt, storage request, orchestration... |
| Cost per GiB input | Cost per run / GiB đầu vào đã định nghĩa | Không so GiB nén với GiB giải nén khi không ghi rõ |
| Cost per million accepted records | Cost per run / (accepted records / 1.000.000) | Không được giảm cost bằng cách loại âm thầm bản ghi |
| Cost per delivered data product | Chi phí cho bản cập nhật được consumer sử dụng | Có thể gồm nhiều pipeline và tài nguyên chia sẻ |
| Monthly spend | Chi phí cộng dồn của kỳ hóa đơn | Cần tách chi phí cố định, idle và chi phí theo workload |
| Cost of retry/failure | Chi phí lãng phí của attempt lỗi + tái chạy | Phân biệt retry hợp lệ với nhiều lần ghi trùng |
| Cost-to-SLO | Chi phí để đạt deadline, freshness, quality | Không tối ưu giá rẻ nếu vi phạm cam kết |

**Đơn giá** chỉ là một thành phần. Phải gắn kết quả với **đầu ra hữu dụng**: dữ liệu đạt test, không trùng, đến đúng hạn, được consumer dùng. Một pipeline rẻ hơn nhưng bỏ lọt kiểm tra schema hoặc bỏ 20% sự kiện không phải tối ưu thành công.

## 4. Lập baseline công bằng: đo cùng một loại công việc

### 4.1. Cohort là điều kiện tiên quyết

Đừng trộn các lần chạy không tương đương:

| Nhóm nên tách | Lý do |
| --- | --- |
| Daily batch, hourly batch, streaming, backfill | Khác lịch, trạng thái, quyền ưu tiên, cách billing và SLA |
| Input 10–20 GiB, 90–110 GiB, trên 500 GiB | Phần cố định và phần biến thiên theo dữ liệu không giống nhau |
| Có/không join dimension lớn hoặc dữ liệu bị skew | Tài nguyên shuffle/CPU thay đổi mạnh |
| Các phiên bản code/schema/contract khác nhau | Đầu ra và số phép biến đổi có thể đổi |
| Cold cache/warm cache, shared/dedicated compute | Thời gian đọc và chi phí không so trực tiếp |
| Ngày thường, cuối tuần, cao điểm/tháng/quý | Thông lượng nguồn và độ trễ có mùa vụ |
| Thành công, lỗi, retry, partial publish | Không dùng run lỗi để suy ra runtime chuẩn của run thành công |

Mỗi quan sát cần kèm **input bytes, số event, số partition, mức skew, cấu hình cluster, code version, data quality, warehouse load và giá áp dụng**. Nếu bỏ thông tin này, việc p95 tăng từ 60 lên 90 phút có thể chỉ vì đầu vào tăng gấp đôi chứ không phải code hồi quy.

### 4.2. Cách thu thập mẫu

1. Chọn data product và ranh giới pipeline, định nghĩa điều kiện **một run hoàn tất hợp lệ**.
2. Ghi dữ liệu vận hành trong khoảng đại diện: ví dụ **2–4 tuần** bao gồm ngày thường/cuối tuần và các cửa sổ cao điểm của workload. Độ dài thực tế tùy tần suất job và biến động.
3. Tách `processing_mode=regular` khỏi `backfill` và `replay`, tách các cohort theo input volume, môi trường, phiên bản code và tài nguyên.
4. Đối soát metrics với run metadata, transaction/snapshot của output và billing record. Ghi rõ khoảng bị mất telemetry; không âm thầm bỏ các lỗi khỏi báo cáo.
5. Với mỗi cohort, lưu **số mẫu, min/max, p50/p95 (khi đủ mẫu), phạm vi input, mean/median cost, số lần lỗi/retry và ngày có hiệu lực**.
6. Duyệt baseline với data owner/DataOps; phát hành phiên bản có thể truy vết để so sánh về sau.

**Không xem p95 của 3–5 lần chạy là ổn định.** Với batch chạy hằng ngày, thậm chí 14–30 quan sát cũng có thể quá ít để đánh giá đuôi phân phối khi tải biến động; nên công bố số mẫu, phương pháp tính phân vị và độ bất định, tiếp tục bổ sung dữ liệu. Cảnh báo có thể dùng ngưỡng vận hành hoặc so với nhóm có đủ dữ liệu thay vì một percentile ít mẫu.

### 4.3. Chuẩn hóa theo khối lượng nhưng không xóa mất rủi ro

Một cách đầu tiên:

\[
\text{Runtime per GiB} = \frac{\text{stage runtime in minutes}}{\text{input GiB}},
\]

\[
\text{Cost per GiB} = \frac{\text{attributed run cost}}{\text{input GiB}}.
\]

Đây là **chỉ số chuẩn hóa**, không phải mô hình dự báo tuyến tính. Với Spark, 100 GiB có thể chạy gần bằng 20 GiB vì chi phí khởi tạo cố định, hoặc chạy lâu hơn dự đoán do skew, shuffle, số file nhỏ, giới hạn I/O và autoscaling. Nên giữ cả **runtime tuyệt đối** và **chỉ số chuẩn hóa**; khi đủ dữ liệu mới xây mô hình theo input size, file count, skew và concurrency.

### 4.4. Phiên bản baseline

~~~yaml
# Cấu trúc mô tả, không phải schema mặc định của công cụ nào.
baselineId: baseline-orders-daily-prod-v1
pipelineId: orders-daily-e2e
dataProduct: lakehouse.prod.gold.daily_order_sales
environment: prod
processingMode: regular_batch
windowDefinition: daily_business_date_Asia_Ho_Chi_Minh
observation:
  startUtc: "2026-11-16T00:00:00Z"
  endUtc: "2026-12-14T00:00:00Z"
  successfulRunCount: 28
  failedRunCount: 1
cohort:
  inputCompressedGiBMin: 90
  inputCompressedGiBMax: 115
  codeVersion: orders-transform-v3
  executorProfile: "8 executors x 4 vCPU x 16 GiB"
  cacheMode: recorded_per_run
measurements:
  e2eP50Minutes: 70
  e2eP95Minutes: 88
  costPerRunMedianUsd: 2.70
  runFailureRate: "1/29"
  freshnessDefinition: "consumer visible after source cutoff"
evidence:
  runManifestRef: "ops://orders-baseline-v1/runs"
  billingAllocationRef: "ops://orders-baseline-v1/cost"
  owner: orders-data-platform
~~~

Ở đây p50/p95, số lần chạy và tiền là **các ví dụ gán sẵn** để minh họa cấu trúc; chúng không được suy ra từ hồ sơ chạy thực tế trong bài. Trong dự án thật, phải lưu danh sách 29 run và phương pháp tính để người khác có thể tái tạo thống kê. `costPerRunMedianUsd` không đồng nghĩa chi phí của **mọi** run là 2,70 USD.

## 5. Từ tài nguyên đến tiền: mô hình tính và phân bổ chi phí

### 5.1. Xác định phạm vi tính tiền

Một pipeline đầu-cuối có thể phát sinh:

| Lớp | Đơn vị tính có thể gặp | Nguồn bằng chứng |
| --- | --- | --- |
| Spark compute | VM/node time, vCPU·h, GiB·h, engine credits/DBU | Cluster metrics, autoscale log, billing export |
| SQL warehouse chạy dbt | Query credits, slot-ms, warehouse runtime hoặc dung lượng quét | Warehouse query history, billing export |
| Orchestrator | Task execution, compute hoặc service fee | Run metadata và bảng giá/hóa đơn |
| Object storage | GiB-month, requests, retrieval, lifecycle operations | Object metrics, billing |
| Network | GiB egress, chuyển vùng, endpoint hoặc NAT | Network transfer logs, billing |
| Ingest/broker | Broker nodes, partitions, storage, read/write bytes | Service metrics và cost export |
| Monitoring/metadata | Logs ingest, metrics cardinality, traces, storage, catalog | Telemetry platform billing |
| Failure/retry/backfill | Repeated compute, quét lại, ghi lại, snapshot mới | Run/attempt IDs và billing |

Chỉ ghi phí ở phạm vi bài toán đã chọn. Nếu định nghĩa “cost per pipeline execution” là chi phí biến đổi khi chạy, **đừng lẫn chi phí lưu trữ tồn tại 24/7 hoặc phí platform chung** vào một lần chạy mà không có quy tắc phân bổ. Muốn tính **total cost of ownership (TCO)**, phải bổ sung chi phí nền tảng chung, vận hành, dự phòng, bảo trì và các chi phí không trực tiếp theo từng run; đó là phép đo khác.

### 5.2. Phân biệt hóa đơn thật và ước tính

| Loại số | Cách hiểu | Giới hạn |
| --- | --- | --- |
| **Observed usage** | Số CPU/GB/bytes/slot thực quan sát | Không tự có đơn giá, chưa chắc trùng với đơn vị billing |
| **Estimated run cost** | Usage nhân đơn giá giả định/hợp đồng | Có thể bỏ qua discount, rounding, minimum charge, idle cost |
| **Attributed billed cost** | Chi phí hóa đơn được gắn hoặc phân bổ cho pipeline | Cần xử lý tài nguyên chia sẻ, tags và các khoản chưa gắn |
| **Budget/forecast** | Dự tính chi phí tương lai theo giả định | Không phải số tiền đã phát sinh |

Với dịch vụ tính phí theo phút/giờ được làm tròn, theo mức tài nguyên cấp phát tối thiểu hoặc theo credit/slot, phép nhân `CPU usage × đơn giá` có thể lệch đáng kể so với hóa đơn. Khi báo “cost thực tế”, phải đối soát với số billed có nguồn, kỳ kế toán và currency rõ ràng.

### 5.3. Công thức phân bổ

Nếu hệ thống tính theo vCPU và GiB được cấp phát, một ước tính có thể là:

\[
C_{\mathrm{compute}}
= H_{\mathrm{vCPU}}\times P_{\mathrm{vCPUh}}
+ H_{\mathrm{mem}}\times P_{\mathrm{GiBh}}.
\]

\[
C_{\mathrm{pipeline}}
= C_{\mathrm{compute}} + C_{\mathrm{warehouse}}
+ C_{\mathrm{storage/IO}} + C_{\mathrm{network}}
+ C_{\mathrm{orchestration}} + C_{\mathrm{allocated\ shared}}.
\]

Đây là **mô hình minh họa**, không phải công thức áp dụng cho mọi provider. Nếu giá VM đã bao gồm CPU và RAM, không được tính thêm memory lần nữa. Nếu warehouse đã tính tiền theo credits, không cộng tiếp vCPU-hour của chính warehouse đó như hai khoản riêng biệt.

Với cụm **dùng chung**, có thể phân bổ:

\[
C_{\mathrm{pipeline,\ shared}}
= C_{\mathrm{shared\ pool}}\times
\frac{\mathrm{attribution\ weight\ of\ pipeline}}
{\sum \mathrm{weights\ of\ all\ users}}.
\]

Trọng số có thể là billed query credits, slot-ms, reserved capacity, normalized compute consumption hoặc quy tắc chargeback đã được phê duyệt. Phải giữ **phần idle/unallocated** trong báo cáo tổng, không làm biến mất tiền thực tế chỉ vì không gắn được run ID.

### 5.4. Quy tắc đặt nhãn và quản trị

Các nhãn gợi ý: `service=data-engineering`, `environment=prod`, `cost_center`, `pipeline_id`, `data_product`, `team_owner`, `processing_mode`. Ở dịch vụ tính tiền theo node/cluster thay vì theo task, nhãn cluster chỉ đủ phân bổ trực tiếp nếu cluster chạy một pipeline; cluster dùng chung phải có cơ chế chia phí bổ sung.

Không đưa email, customer ID, order ID hoặc `run_id` không giới hạn vào các nhãn metrics có cardinality cao. Run ID dùng trong metadata và cost allocation record có kiểm soát; tag trên cloud billing phải theo khả năng và giới hạn của nhà cung cấp.

## 6. Ví dụ tính baseline hoàn chỉnh cho một pipeline

### 6.1. Dữ liệu và điều kiện giả định

Xét một lần chạy batch **đại diện** của `orders-daily-e2e`:

- Đầu vào là **100 GiB** file nén tại Bronze; sau kiểm tra có **12 triệu bản ghi hợp lệ** ở phạm vi đầu ra.
- Dòng xử lý theo thứ tự **ingest → queue → Spark → dbt/warehouse → verification/publish/BI**; trong ví dụ đơn giản **không có công đoạn chạy song song**.
- Spark dùng ổn định **8 executors**, mỗi executor có **4 vCPU và 16 GiB RAM**, trong **45 phút**. Giả sử đơn vị tính phí chỉ gồm các executors này; overhead driver nếu có đã được đưa vào khoản chi phí riêng hoặc không phát sinh theo giả định.
- Đơn giá **giả định**: 0,05 USD/vCPU-hour; 0,005 USD/GiB-hour. Phí SQL warehouse dùng cho model dbt phân bổ cho run là **0,60 USD**; object storage request/I/O **0,27 USD**; network **0,10 USD**; orchestration **0,05 USD**.
- Không có discount, tax, rounding, tài nguyên dùng chung, backup lâu dài hoặc khoản phát sinh khác trong phép tính này.

### 6.2. Thời gian của từng chặng

| Công đoạn | Duration | Ghi chú |
| --- | ---: | --- |
| Ingest dữ liệu nguồn | 6 phút | Từ source cutoff đến Bronze ready |
| Đợi lịch/cấp phát tài nguyên | 4 phút | Không phải thời gian Spark tính toán |
| Spark Bronze → Silver | 45 phút | Execution time |
| dbt → Gold | 12 phút | Execution + thời gian warehouse theo giả định |
| Quality, publish và consumer visibility | 3 phút | Kết thúc khi consumer thấy snapshot |
| **Tổng đầu-cuối** | **70 phút** | Vì các stage nối tuần tự |

\[
T_{\mathrm{E2E}}=6+4+45+12+3=70\ \mathrm{phút}.
\]

Nếu source cutoff lúc **06:00 giờ Việt Nam**, product được nhìn thấy lúc **07:10** theo giả định không phát sinh retry. Với SLO nội bộ là **trước 08:00**, lần chạy này còn **50 phút khoảng đệm**; cần thêm phân phối nhiều ngày để biết nguy cơ trễ ở p95/p99.

### 6.3. Tính tài nguyên cấp phát của Spark

\[
\text{vCPU provisioned} = 8\times4 = 32.
\]

\[
\text{Memory provisioned} = 8\times16 = 128\ \mathrm{GiB}.
\]

Vì 45 phút = 0,75 giờ:

\[
\text{vCPU-hours} = 32\times0.75 = 24\ \mathrm{vCPUh},
\]

\[
\text{Memory-hours} = 128\times0.75 = 96\ \mathrm{GiBh}.
\]

Đây là **tài nguyên được cấp phát**, không phải mức CPU thực tiêu thụ; muốn đánh giá lãng phí cần thêm actual CPU usage, peak memory, GC, shuffle/spill, I/O wait và hành vi autoscaling.

### 6.4. Tính tiền và đơn giá trên đầu ra

| Khoản chi phí giả định | Công thức | USD/run |
| --- | --- | ---: |
| Spark vCPU | 24 vCPUh × 0,05 USD/vCPUh | 1,20 |
| Spark memory | 96 GiBh × 0,005 USD/GiBh | 0,48 |
| dbt/SQL warehouse | Chi phí đã phân bổ từ query/warehouse | 0,60 |
| Object storage request và I/O | Phí phát sinh cho lần chạy | 0,27 |
| Network | Phí phát sinh cho lần chạy | 0,10 |
| Orchestration | Phí phát sinh cho lần chạy | 0,05 |
| **Tổng** | **1,20 + 0,48 + 0,60 + 0,27 + 0,10 + 0,05** | **2,70** |

Suy ra:

\[
\text{Cost per input GiB} =
\frac{2.70}{100}=0.027\ \mathrm{USD/GiB}.
\]

\[
\text{Cost per 1M accepted records} =
\frac{2.70}{12}=0.225\ \mathrm{USD/triệu\ bản\ ghi}.
\]

Giả sử chạy một lần/ngày, 30 ngày cùng điều kiện, chi phí biến đổi của các lần chạy là \(30\times2.70=81\) USD/tháng. **Đây không phải tổng bill tháng** nếu còn compute idle, storage tồn trữ, broker, monitoring, chiết khấu, sự cố hoặc backfill. Khi volume và concurrency thay đổi, không mặc định chi phí tăng tuyến tính theo số ngày hoặc GiB.

### 6.5. So sánh cấu hình Spark nhanh hơn nhưng đắt hơn

Giả sử thử dùng **12 executors** cùng kích thước, giúp Spark giảm từ **45 phút xuống 31 phút**, các stage còn lại và chất lượng đầu ra **không đổi**. Với đơn giá vẫn như trên:

| Metric | Cấu hình A: 8 executors | Cấu hình B: 12 executors |
| --- | ---: | ---: |
| vCPU được cấp phát | 32 | 48 |
| Memory được cấp phát | 128 GiB | 192 GiB |
| Spark runtime | 45 phút | 31 phút |
| vCPU-hours | 24 | \(48\times31/60=24,8\) |
| Memory-hours | 96 | \(192\times31/60=99,2\) |
| Spark compute cost | \(1,20+0,48=1,68\) USD | \(1,24+0,496=1,736\) USD |
| Pipeline E2E | 70 phút | 56 phút |
| Pipeline cost nếu khoản khác giữ nguyên | 2,70 USD | 2,756 USD |

Kết quả:

- **Spark nhanh hơn:** \((45-31)/45 \times 100\% \approx 31,11\%\).
- **Pipeline E2E nhanh hơn:** \((70-56)/70\times 100\%=20\%\), vì chỉ một stage được rút ngắn.
- **Spark compute cost tăng:** \((1,736-1,68)/1,68\times100\%\approx3,33\%\).
- **Toàn pipeline tăng chi phí:** 0,056 USD/run, nếu tất cả khoản khác không đổi.

Kết luận đúng là **đổi 0,056 USD/run lấy 14 phút đầu-cuối nhanh hơn trong điều kiện thử nghiệm**. Có thể đáng làm nếu giảm nguy cơ vi phạm SLO hoặc trả dữ liệu sớm có giá trị kinh doanh; cũng có thể không đáng nếu đã có dư nhiều thời gian và chi phí là ưu tiên. Một lần chạy chưa đủ để kết luận chắc chắn; cần benchmark lặp lại trên cùng cohort và xem cả p95, độ ổn định, chi phí tính phí thật.

## 7. Gắn kết quan sát, telemetry và dữ liệu tính phí

### 7.1. Tập thông tin bắt buộc của một run

Một record có thể mang thông tin:

~~~json
{
  "schema_version": "1.0",
  "pipeline_id": "orders-daily-e2e",
  "data_product": "lakehouse.prod.gold.daily_order_sales",
  "environment": "prod",
  "processing_mode": "regular_batch",
  "run_id": "orders-run-20261216",
  "business_date": "2026-12-15",
  "code_version": "orders-transform-v3",
  "input_snapshot": "bronze-120",
  "output_snapshot": "gold-208",
  "input_compressed_gib": 100,
  "accepted_records": 12000000,
  "stage_duration_seconds": {
    "ingest": 360,
    "queue": 240,
    "spark": 2700,
    "dbt": 720,
    "verify_publish": 180
  },
  "e2e_duration_seconds": 4200,
  "spark_allocated_vcpu_hours": 24,
  "spark_allocated_gib_hours": 96,
  "cost_estimate_usd": 2.70,
  "cost_source": "illustrative_rate_card_v1",
  "quality_gate": "passed",
  "status": "success"
}
~~~

Đây là **event schema minh họa**, không phải bản ghi thực tế. Trong triển khai cần thêm timestamp, currency, billing period, owner, resource tags, các attempt/retry và tham chiếu kết quả quality tests. **Không tự suy ra chi phí** từ `cost_estimate_usd` là khoản đã thanh toán; nên có thêm `billed_cost_usd` sau khi reconcile hóa đơn và `allocation_method` nếu dùng tài nguyên chia sẻ.

### 7.2. Ghép các nguồn số liệu

~~~mermaid
flowchart LR
    O["Orchestrator runs<br/>schedule / retry / status"] --> N["Run & cost normalization"]
    S["Spark event logs/metrics<br/>CPU, shuffle, memory, I/O"] --> N
    D["dbt artifacts + SQL history<br/>model/test + query usage"] --> N
    B["Billing export / resource tags<br/>cost + currency + period"] --> N
    L["Catalog/lineage + snapshots<br/>product + code/data version"] --> N
    N --> E["Fact table by run/stage<br/>usage + allocation + DQ"]
    E --> F["Baseline cohorts + distribution"]
    F --> G["Dashboard / regression alerts"]
~~~

Với stage chạy trên hạ tầng chia sẻ, `run_id` có thể không xuất hiện trong hóa đơn. Khi đó cần nối query ID/cluster ID, thời gian sử dụng, billing SKU, tags và quy tắc phân bổ đã công bố. Không được ghép tùy tiện “một SQL query gần thời điểm Spark chạy” nếu không có định danh liên kết đáng tin.

### 7.3. Metric taxonomy gợi ý

| Metric giả định | Kiểu | Nội dung |
| --- | --- | --- |
| `de_pipeline_run_duration_seconds` | Histogram | Phân phối thời gian run hợp lệ, phân tách processing mode |
| `de_pipeline_stage_duration_seconds` | Histogram | Thời gian từng stage |
| `de_pipeline_queue_delay_seconds` | Histogram | Thời gian chờ tài nguyên/lịch |
| `de_pipeline_input_bytes_total` | Counter | Bytes nhận theo stage, có định nghĩa nén/không nén |
| `de_pipeline_records_accepted_total` | Counter | Số bản ghi hợp lệ theo run/window |
| `de_pipeline_runs_total` | Counter | Số run theo result: success/failed/partial |
| `de_pipeline_resource_vcpu_hours` | Metric usage tổng hợp | vCPU-hours cấp phát theo pipeline/cửa sổ |
| `de_pipeline_cost_estimate_usd` | Metric usage tổng hợp | Ước tính phân bổ, có version rate |
| `de_data_product_latest_verified_timestamp_seconds` | Gauge | Mốc phiên bản đã xác minh và consumer thấy |

Tên trên chỉ minh họa. Trong Prometheus, tránh label `run_id`, `order_id`, `input_snapshot` hay `customer_id` có cardinality lớn. Số liệu chi tiết theo run nằm ở fact table/event store, còn histogram/counter có label ổn định như `pipeline`, `stage`, `environment`, `processing_mode`, `result`.

Ví dụ ước tính **p95 stage duration trong cửa sổ một ngày** từ histogram Prometheus dạng bucket cổ điển:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, pipeline, stage) (
    rate(de_pipeline_stage_duration_seconds_bucket{
      pipeline="orders-daily-e2e",
      stage="spark"
    }[1d])
  )
)
~~~

Đây chỉ là mẫu query: với **một batch/ngày**, cửa sổ một ngày thường có rất ít observation và `rate` không thể tạo phân vị ổn định. Nên tính phân phối p50/p95 trên **fact table gồm nhiều run đủ đại diện**; histogram phù hợp hơn khi tần suất job đủ cao và các bucket có phân giải thích hợp. Không tính trung bình các p95 nhỏ rồi gọi là p95 toàn hệ thống.

### 7.4. SQL tổng hợp baseline theo run

Pseudocode SQL sau giả định bảng chuẩn hóa `ops.pipeline_run_metrics` đã có **một dòng cho mỗi run hoàn tất**, các khoản phí được đối soát và `processing_mode` được phân loại:

~~~sql
-- Hàm percentile_cont và cú pháp có thể khác theo SQL engine.
SELECT
    pipeline_id,
    processing_mode,
    COUNT(*) AS successful_runs,
    PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY e2e_duration_minutes)
      AS p50_e2e_minutes,
    PERCENTILE_CONT(0.95) WITHIN GROUP (ORDER BY e2e_duration_minutes)
      AS p95_e2e_minutes,
    AVG(attributed_cost_usd) AS avg_cost_usd,
    SUM(attributed_cost_usd) AS total_cost_usd,
    SUM(attributed_cost_usd)
      / NULLIF(SUM(accepted_records) / 1000000.0, 0)
      AS usd_per_million_accepted_records
FROM ops.pipeline_run_metrics
WHERE environment = 'prod'
  AND run_status = 'success'
  AND quality_gate = 'passed'
  AND processing_mode = 'regular_batch'
  AND source_cutoff_at >= :window_start_utc
  AND source_cutoff_at <  :window_end_utc
GROUP BY pipeline_id, processing_mode;
~~~

Cần chú ý:

- **Bảng fact phải chống trùng retry.** Nhiều attempt của cùng một run có thể cùng phát logs; chi phí retry vẫn phải được tính vào cost của run chính nếu thuộc phạm vi billing, nhưng **không** được nhân đôi output records.
- **Không lọc bỏ thất bại khi tính availability.** Truy vấn này chỉ tính phân phối của **run thành công qua gate**; phải có báo cáo riêng số run lỗi, retry, partial và chi phí thất bại.
- **Chi phí bình quân không bằng median.** Đừng đặt nhãn `median cost` cho `AVG`. Với cost per million, lấy **tổng chi phí chia tổng accepted records** khi muốn đơn giá gộp có trọng số, thay vì trung bình các đơn giá từng run.
- **Đầu vào phải cùng định nghĩa.** `source_cutoff_at` khác `started_at`, nên dùng đúng trường để nhóm theo ngày/sản phẩm.

## 8. Thiết kế dashboard baseline và cảnh báo hồi quy

### 8.1. Bố cục ba tầng

~~~text
┌─────────────────────────────────────────────────────────────────────┐
│ Pipeline: orders-daily-e2e | Prod | Owner | Contract | Baseline v1    │
├─────────────────────────────────────────────────────────────────────┤
│ E2E p50/p95   │ SLO met %   │ Median $/run   │ $/1M accepted       │
│ 70m / 88m     │ theo kỳ     │ $2.70          │ tính theo kỳ       │
├─────────────────────────────────────────────────────────────────────┤
│ E2E time trend vs input GiB (cùng cohort) + error/retry timeline     │
│ Stage waterfall: ingest | queue | Spark | dbt | publish             │
├─────────────────────────────────────────────────────────────────────┤
│ Resources: vCPUh, GiBh, CPU use, shuffle/spill, bytes read/write    │
│ Costs: Spark | Warehouse | Storage/IO | Network | Orchestration    │
├─────────────────────────────────────────────────────────────────────┤
│ Run comparison + code/data version + quality + snapshot + billing  │
└─────────────────────────────────────────────────────────────────────┘
~~~

Wireframe này chỉ thể hiện **bố cục logic**, không phải kết quả live. Trang tổng quan nên có:

1. **Product/KPI:** độ mới, deadline và quality, kèm khoảng baseline áp dụng.
2. **Time distribution:** p50/p95, biểu đồ thời gian theo ngày và scatter **duration ↔ input GiB**, đánh dấu deploy và backfill.
3. **Resource profile:** allocated/used CPU, peak memory, shuffle, spill, I/O, GC, skew và queue wait.
4. **Cost attribution:** billed cost/estimated cost, cost per run/GiB/million records, phần chi phí không gắn được và nguồn giá.
5. **Drill-down:** từ một run bất thường đến Spark stage, dbt model/query ID, billing SKU, input/output snapshot, quality test và log.

Cho phép filter `environment`, `pipeline_id`, `processing_mode`, cohort input, code version và billing period. Trên dashboard cũng phải hiện **số mẫu**, timezone, currency, `as_of` và trạng thái `NO DATA/UNKNOWN` khi thiếu số liệu; không mặc định xem mất telemetry là chi phí bằng 0.

### 8.2. Cảnh báo theo ba vấn đề khác nhau

| Loại cảnh báo | Ví dụ điều kiện | Hành động đầu tiên |
| --- | --- | --- |
| **SLO nguy cơ vi phạm** | Ước tính thời gian hoàn thành vượt deadline, backlog/queue tăng | Kiểm tra critical path và dữ liệu đang chờ |
| **Performance regression** | Runtime hoặc GiB/h lệch khỏi baseline theo cùng cohort trong nhiều run | So code/data version, skew, I/O và load cluster |
| **Cost anomaly** | USD/run hoặc USD/1M accepted tăng đáng kể sau đối soát | Phân tách tăng do input, giá, idle, retry, storage hay SQL |
| **Quality-induced false efficiency** | Cost giảm nhưng accepted records hoặc data quality giảm | Dừng kết luận tối ưu, kiểm tra missing/quarantine |
| **Billing/telemetry missing** | Có run thành công nhưng không có cost attribution hoặc usage | Đánh dấu UNKNOWN; sửa collector/join keys trước khi báo cáo |

Ví dụ **ngưỡng đào tạo**: runtime chuẩn hóa tăng trên 20% so với nhóm tương đương qua ba lần chạy liên tiếp, cùng với chất lượng không giảm, thì mở ticket điều tra. Ngưỡng và số lần liên tiếp phải hiệu chỉnh theo biến động lịch sử, SLO và chi phí cảnh báo sai. Không dùng ngưỡng 20% như một tiêu chuẩn chung.

### 8.3. Tách hồi quy do code khỏi tăng workload

Khi cost/run tăng 50%, kiểm tra theo thứ tự:

- **Sản lượng:** input GiB, số bản ghi, số file, partition và kiểu event có tăng?
- **Tính đúng:** số accepted, duplicate/quarantine, schema và rule có thay đổi?
- **Tài nguyên:** số executors, autoscaling, warehouse size, concurrency, idle time có đổi?
- **Tính toán:** Spark task skew, shuffle, spill, GC, scan bytes, join order, full refresh dbt có bất thường?
- **Đơn giá:** billing SKU, region, discounts, hợp đồng, tỷ giá (nếu quy đổi), thời gian làm tròn?
- **Phát sinh phụ:** retry, backfill, retention/snapshot compaction, logs và network egress?

Chỉ quy lỗi cho deploy mới khi có bằng chứng tương quan đáng tin (cùng cohort và thay đổi khác được kiểm soát), không dựa vào một đồ thị thời gian duy nhất.

## 9. Phân biệt baseline batch, streaming và dbt/warehouse

### 9.1. Batch theo lịch

Với batch thường ngày, một run thường có đầu và cuối xác định. Baseline cần:

- Duration từng stage và đến consumer; trễ do scheduler/queue.
- Input GiB, rows, file count, partition skew và dữ liệu được công bố.
- CPU/memory-hours, read/write và Spark task runtime.
- Bill/estimated cost theo run và tổng chi phí trong kỳ.
- Số lần fail/retry, reprocess, và cửa sổ có thể so sánh.

Chạy thêm backfill không được nhập chung vào cohort batch thông thường, nhưng **tiền backfill phải vẫn xuất hiện** trong ngân sách tổng.

### 9.2. Streaming chạy liên tục

Một dịch vụ streaming có thể không có “run kết thúc” hằng ngày. Để so sánh:

| Metric | Cách xác định |
| --- | --- |
| Throughput | Record/s hoặc GiB/h trong cửa sổ ổn định |
| End-to-end latency | Phân phối từ source commit/event time đến sink/consumer |
| Consumer/processing lag | Offset backlog, state/watermark lag và khoảng trễ công bố |
| Utilization | CPU, memory, state store, checkpoint, shuffle/network |
| Daily/monthly cost | Billing của tài nguyên luôn bật và các dịch vụ liên quan |
| Cost per million accepted events | Chi phí được phân bổ cho cùng kỳ chia tổng event hợp lệ |
| Reliability | Số lần restart, failed batches, duplicate correction, watermark freshness |

Streaming có thể **tốn tiền ngay cả lúc không có event** vì compute/broker giữ sẵn. Không chia chi phí một ngày rất ít sự kiện rồi so với batch 100 GiB mà không xét **SLO latency, availability và chi phí idle bắt buộc**. Chi phí “per record” trong cửa sổ yên lặng cũng có thể không xác định khi mẫu số bằng 0; phải hiển thị trạng thái và mức chi tuyệt đối.

### 9.3. dbt và query warehouse

Đối với dbt:

- Tách **thời gian dbt invocation** khỏi **thời gian thực thi query trong warehouse** và thời gian xếp hàng.
- Đo theo `model_id`, materialization (table/incremental/view...), query ID, bytes scanned/slot-ms/credits và kết quả tests.
- Kiểm tra việc `full-refresh`, query optimizer, clustering/partition pruning, incremental predicate và concurrency thay đổi chi phí.
- Một model dbt có thể chạy nhiều query/hook và dùng compute chia sẻ; cost attribution phải theo query history và cơ chế billing thực tế.
- Với incremental, baseline phải ghi tỷ lệ rows mới/changed và kích thước lịch sử được quét; một run phát hiện nhiều correction không so trực tiếp với run chỉ thêm một batch nhỏ.

**dbt job success không bảo đảm product quality đạt** nếu các test không chạy/không đạt hoặc Gold chưa được consumer nhìn thấy. Baseline end-to-end cần nối dbt metadata với snapshot publish và consumer visibility.

## 10. Quy trình thử nghiệm tối ưu có thể kiểm chứng

~~~mermaid
flowchart TD
    A["Chốt baseline + cohort + SLO + DQ"] --> H["Nêu giả thuyết bottleneck"]
    H --> C["Thay một hoặc ít biến có kiểm soát"]
    C --> R["Chạy thử nhiều lần + ghi input snapshot"]
    R --> V["Quality + correctness + cost reconciliation"]
    V --> G{"Đạt gate và có cải thiện rõ?"}
    G -->|Không| N["Giữ cấu hình cũ hoặc thử giả thuyết khác"]
    G -->|Có| P["Triển khai có giám sát"]
    P --> O["Quan sát cohort thực tế và cập nhật baseline"]
~~~

### 10.1. Mẫu đề xuất thay đổi

~~~yaml
experimentId: exp-orders-spark-parallelism-001
pipelineId: orders-daily-e2e
baselineVersion: baseline-orders-daily-prod-v1
hypothesis: "Tăng parallelism giảm straggler ở Spark join"
controlledInputs:
  snapshot: bronze-orders-snapshot-120
  inputCompressedGiB: 100
  codeVersion: orders-transform-v3
  qualityContractVersion: orders-contract-v2
  executorMemoryGiB: 16
variants:
  - name: A
    executorCount: 8
    coresPerExecutor: 4
  - name: B
    executorCount: 12
    coresPerExecutor: 4
requiredChecks:
  - exact_output_key_set_or_explained_delta
  - business_metric_reconciliation
  - no_new_quality_violations
  - e2e_p95_within_slo
  - billed_or_attributed_cost_within_budget
decisionEvidence:
  repetitionsPerVariant: "set_by_variability"
  output: "run_metrics + cost_comparison + owner_signoff"
~~~

Khi so A/B:

1. Giữ nguyên input snapshot, logic và data contract nếu đang thử **cấu hình tài nguyên**. Nếu đang thử code, thay đúng phiên bản code cần đánh giá và giữ các biến còn lại tương đương.
2. Luân phiên thứ tự chạy A/B khi có thể; phân biệt cold/warm cache, concurrency, vị trí vùng lưu, scheduler và trạng thái autoscaling.
3. Thu thập **nhiều lần chạy**, phân phối thời gian, chi phí billed/attributed và độ ổn định; không chọn một run nhanh nhất của B so với một run chậm nhất của A.
4. Kiểm chứng cùng **đầu ra dữ liệu và các rule bắt buộc**; lưu snapshot, code/config, run ID, query ID và artifact kiểm tra.
5. Đánh giá trade-off: nhanh hơn bao nhiêu, đắt hơn bao nhiêu, cải thiện p95/SLO và chịu lỗi ra sao. Quyết định dựa trên mục tiêu đã duyệt.
6. Sau khi chuyển production, theo dõi cohort thực tế và **chỉ lập baseline mới khi đã có bằng chứng đủ đại diện**. Giữ baseline cũ để kiểm tra regression.

### 10.2. Những lỗi đánh giá thường gặp

- So run 100 GiB với 500 GiB rồi quy mọi chênh lệch cho code.
- Chỉ nhìn Spark execution time, bỏ queue, ingest và BI publish.
- Kết luận “cost giảm” khi input giảm hoặc bản ghi bị lỗi bị bỏ đi.
- Chỉ nhìn giá VM, không tính warehouse, storage I/O, retry và network có liên quan.
- So CPU utilization của hai cấu hình khác nhau mà không xét **allocated capacity** và throughput.
- Dùng benchmark với cache nóng nhưng production thường cold-cache; hoặc quên concurrency warehouse.
- Tính tổng duration các stage song song thành thời gian đầu-cuối.
- Chia chi phí streaming cho 0 event và hiển thị 0 USD/event như một kết quả tốt.
- Khai báo baseline p95 nhưng không lưu số run, phương pháp percentile hay cohort.
- Thấy pipeline thành công và cho rằng **toàn bộ chi phí đã ghi nhận**, dù billing export đến trễ.

## 11. Bài tập tính toán và diễn giải

### Đề bài

Một pipeline batch mỗi ngày xử lý dữ liệu đơn hàng từ Bronze qua Spark, dbt rồi đưa Gold đến BI. Với một lần chạy giả định:

| Thông tin | Giá trị |
| --- | --- |
| Input Bronze đã nén | 80 GiB |
| Bản ghi đầu ra hợp lệ | 9.000.000 |
| Ingest | 5 phút |
| Queue wait | 3 phút |
| Spark execution | 40 phút |
| dbt warehouse | 10 phút |
| Quality/publish/consumer visibility | 2 phút |
| Spark resources | 6 executors × 4 vCPU × 16 GiB |
| Đơn giá Spark giả định | 0,05 USD/vCPUh và 0,005 USD/GiBh |
| dbt warehouse cost phân bổ | 0,40 USD |
| Object I/O + network | 0,20 USD |
| Orchestration | 0,08 USD |

Mọi stage **nối tuần tự**; các khoản phí trên là đầy đủ cho phạm vi bài tập. Lịch nguồn chốt lúc **06:00 giờ Việt Nam**, SLO nội bộ đòi hỏi sản phẩm hiện trên BI trước **07:10**.

Nhóm thử cấu hình B với **8 executors × 4 vCPU × 16 GiB**, giữ nguyên input, logic, output, đơn giá và các chi phí khác; Spark chạy **30 phút**. Giả định kết quả quality hoàn toàn giống A, không có chi phí/thời gian autoscaling bổ sung và không phát sinh retry.

Hãy:

1. Tính **E2E duration** của cấu hình A và thời điểm BI nhìn thấy sản phẩm. A có đạt SLO không?
2. Tính vCPU-hours, GiB-hours và **cost/run** của A. Từ đó tính USD/GiB đầu vào và USD/triệu bản ghi hợp lệ.
3. Tính lại compute cost, E2E duration và tổng pipeline cost của B. Phân biệt **nhanh hơn** với **rẻ hơn**.
4. Giả sử pipeline chạy mỗi ngày trong 30 ngày như bài toán, ước tính chi phí biến đổi 30 lần chạy. Tại sao con số này chưa chắc bằng bill tháng?
5. Nêu ít nhất **sáu trường telemetry** cần thu thập để biết sự cải thiện ở production là đáng tin và một cách phát hiện lỗi cost attribution.

### Gợi ý tự đối chiếu

**1. Thời gian A.** Vì tuần tự:

\[
T_A=5+3+40+10+2=60\ \mathrm{phút}.
\]

BI nhìn thấy sản phẩm lúc **07:00**, trước deadline 07:10, còn **10 phút** khoảng đệm (theo giả định không có độ trễ thêm).

**2. Tài nguyên và chi phí A.** Tổng tài nguyên cấp phát: 24 vCPU, 96 GiB. Chạy 40/60 giờ:

\[
H_{\mathrm{cpu},A}=24\times\frac{40}{60}=16\ \mathrm{vCPUh};
\quad H_{\mathrm{mem},A}=96\times\frac{40}{60}=64\ \mathrm{GiBh}.
\]

Spark cost \(=16\times0.05+64\times0.005=0.80+0.32=1.12\) USD. Toàn pipeline \(=1.12+0.40+0.20+0.08=\mathbf{1.80}\) USD/run. Cost/input \(=1.80/80=\mathbf{0.0225}\) USD/GiB; cost/triệu accepted \(=1.80/9=\mathbf{0.20}\) USD/triệu.

**3. Cấu hình B.** Tổng tài nguyên 32 vCPU, 128 GiB; chạy 30 phút:

\[
H_{\mathrm{cpu},B}=32\times0.5=16\ \mathrm{vCPUh};
\quad H_{\mathrm{mem},B}=128\times0.5=64\ \mathrm{GiBh}.
\]

Spark cost **vẫn 1,12 USD**, pipeline cost **vẫn 1,80 USD** theo các giả định. E2E B \(=5+3+30+10+2=\mathbf{50}\) phút, BI thấy lúc **06:50**. Spark nhanh hơn \((40-30)/40=25\%\), E2E nhanh hơn \((60-50)/60\approx16,67\%\), nhưng **không rẻ hơn** trong mô hình tính phí này.

**4. Chi phí 30 lần chạy.** \(30\times1.80=\mathbf{54}\) USD, chỉ là khoản biến đổi trong giả định. Bill thực có thể thêm storage tồn trữ, idle compute, broker, monitoring, giá theo SKU/discount, backfill, thất bại/retry và billing rounding.

**5. Telemetry và đối soát.** Ví dụ: pipeline/run ID, processing mode, input GiB, số accepted, source cutoff, stage timestamps, code/config version, executor count, vCPU/GiB-hours, SQL query usage, output snapshot, quality tests, billing SKU/allocated cost. Kiểm tra tổng cost đã phân bổ theo pipeline trong kỳ **không vượt quá cost gốc ở cùng phạm vi và không bỏ sót unallocated/idle**, đồng thời so cost estimate với bản billing xuất muộn; nếu mất billing record thì trạng thái phải là **UNKNOWN** chứ không phải 0.

## 12. Checklist triển khai trong DataOps

Trước khi coi baseline là đủ tin cậy:

1. **Phạm vi:** đã xác định pipeline, product, owner, input–output và ranh giới tính chi phí chưa?
2. **Thời gian:** đã tách `scheduled`, `queued`, `running`, `committed`, `verified`, `consumer_visible` chưa?
3. **Đại diện:** có đủ run theo workload cohort, business calendar, phiên bản code và điều kiện tài nguyên không?
4. **Tài nguyên:** đã đo allocated/used CPU, memory, I/O, shuffle, spill, warehouse consumption và autoscale chưa?
5. **Chi phí:** đã phân biệt estimate với billed, biến đổi với cố định, direct với shared/idle và tài khoản bill chưa?
6. **Đơn giá:** các metric USD/run, USD/GiB, USD/triệu accepted có đúng mẫu số và phân loại dữ liệu bị loại hay không?
7. **Chất lượng:** có so sánh đầu ra hợp lệ, correctness, freshness, SLO và consumer-visible version cùng lúc với chi phí không?
8. **Tái lập:** có lưu input snapshot, run ID, job/code version, thông số compute, phân phối duration và kết quả kiểm chứng?
9. **Phát hiện lỗi:** dashboard có hiển thị dữ liệu thiếu, retry, backfill, billing đến trễ và các kỳ có ít sample?
10. **Quản trị:** baseline có version, người phê duyệt, chu kỳ xem lại, alert/runbook và quy trình ra quyết định tối ưu?

**Kết luận:** Đường cơ sở tốt không chỉ là “pipeline chạy 45 phút và tốn bao nhiêu tiền”. Đó là bức tranh **có ngữ cảnh, cùng phạm vi, có thể đối soát** giữa thời gian từ nguồn đến sản phẩm, tài nguyên thực cấp phát/sử dụng, chi phí phát sinh và kết quả dữ liệu đạt cam kết. Khi các phép đo được nối với Spark, dbt, lakehouse, orchestration, billing và telemetry DataOps, đội Data Engineering mới có thể phân biệt hồi quy với tăng tải, chọn phương án tối ưu đúng mục tiêu và chứng minh cải thiện mà không đánh đổi chất lượng hay độ tin cậy.
