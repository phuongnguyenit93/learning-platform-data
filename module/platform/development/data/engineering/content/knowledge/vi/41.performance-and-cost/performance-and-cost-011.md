# Theo dõi hồi quy sau thay đổi schema, dữ liệu hoặc engine

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **hồi quy (regression)** là gì trong pipeline dữ liệu và phân biệt hồi quy **hiệu năng, chi phí, tính đúng đắn, độ mới và độ ổn định**.
2. Thiết kế **baseline** và các nhóm so sánh phù hợp để phát hiện thay đổi bất lợi sau khi cập nhật **schema**, phân bố/dung lượng **dữ liệu** hoặc phiên bản/cấu hình **engine**.
3. Gắn kết một đợt thay đổi với các chỉ số về **thời gian xử lý, throughput, byte quét, shuffle, spill, tài nguyên cấp phát, tiền thực trả và data-quality SLO**.
4. Sử dụng log có cấu trúc, run lineage, query plan, snapshot dữ liệu và bản ghi triển khai để điều tra nguyên nhân; không kết luận vội khi workload hoặc giá dịch vụ đồng thời thay đổi.
5. Xây dựng vòng **thử nghiệm → phát hành giới hạn → theo dõi → cảnh báo → khắc phục/khôi phục** với ngưỡng và chủ sở hữu rõ ràng.

Bài thuộc chương **Hiệu năng và chi phí** của module **DATA_ENGINEERING**, nơi kỹ sư thiết kế kho dữ liệu/lakehouse, phát triển pipeline batch/streaming, điều phối tác vụ, bảo đảm chất lượng và lineage, rồi vận hành với dbt, Spark cùng các công cụ DataOps.

Trọng tâm ở đây không phải tối ưu một truy vấn đơn lẻ, mà là **duy trì khả năng phát hiện sự xuống cấp sau thay đổi**. Một lần deploy thành công không chứng minh dữ liệu vẫn đúng hạn, các mô hình downstream còn tương thích hoặc chi phí trên mỗi đơn vị dữ liệu không tăng.

> Các bảng số liệu, ID, mốc ngày và ngưỡng trong bài là **giả định đào tạo**, không phải dữ liệu production hay ngưỡng SLO chuẩn áp dụng cho mọi doanh nghiệp.

## 1. Hồi quy trong hệ thống dữ liệu là gì?

**Hồi quy** là việc một đặc tính quan trọng của hệ thống xấu đi so với trạng thái tham chiếu phù hợp sau một thay đổi, ví dụ:

- Pipeline xử lý cùng khối lượng dữ liệu **lâu hơn**, làm tăng nguy cơ trễ báo cáo.
- Cùng câu truy vấn, warehouse đọc nhiều byte hơn hoặc tiêu thụ nhiều credit hơn.
- Mô hình dbt chạy thành công nhưng kết quả bị **nhân dòng**, sai tổng hoặc mất bản ghi vì khóa join/schema đổi.
- Job Spark có shuffle/spill tăng, retry nhiều hơn sau khi thay đổi cấu hình hoặc engine.
- Streaming job bị backlog lớn dần, watermark chậm và kết quả đến trễ.
- Chi phí lưu trữ tăng vì schema thêm dữ liệu lớn, file nhỏ, snapshot hoặc vòng đời cleanup thay đổi.
- Một bước dùng ít tài nguyên hơn nhưng làm tăng scan/egress ở consumer downstream, khiến **tổng chi phí sản phẩm dữ liệu** tăng.

Hồi quy là một nhận định **so sánh có ngữ cảnh**. Nếu thời gian chạy tăng 30% nhưng dữ liệu đầu vào tăng gấp đôi, chưa thể khẳng định hiệu suất xử lý kém đi. Ngược lại, thời gian chạy giữ nguyên khi input giảm một nửa cũng có thể là dấu hiệu hiệu năng trên mỗi đơn vị dữ liệu xấu hơn.

### 1.1. Các lớp hồi quy cần theo dõi đồng thời

| Lớp | Triệu chứng | Thước đo tiêu biểu | Hậu quả |
| --- | --- | --- | --- |
| **Độ trễ/throughput** | Chạy chậm, đuôi P95/P99 dài | Runtime, records/s, bytes/s | Trễ hạn công bố |
| **Tài nguyên** | CPU nhàn rỗi, GC/spill/shuffle tăng | vCPU-hour, peak memory, spill bytes | Chi phí hoặc mất ổn định |
| **Chi phí** | Credit/billed scan/egress tăng | USD/run, USD/TB xử lý, GB egress | Vượt ngân sách |
| **Tính đúng đắn** | Duplicate, thiếu sự kiện, tổng tiền lệch | Uniqueness, completeness, reconciliation | Báo cáo sai |
| **Độ mới** | Dữ liệu đến muộn hoặc publish trễ | Freshness lag, watermark lag, publish lag | Consumer dùng dữ liệu cũ |
| **Độ tin cậy** | Task retry, timeout, lỗi schema | Failure rate, retries/run, recovery time | Phát hành khó dự đoán |
| **Tác động downstream** | Dashboard/query/API chậm hoặc lỗi | Query latency, contract failures, SLA | Người dùng không khai thác được |

**Không chấp nhận hồi quy tính đúng đắn chỉ để đổi lấy một mức giảm chi phí nhỏ.** Các chỉ số chất lượng, bảo mật, retention và khả năng khôi phục là **guardrail**, không chỉ là số đo bổ sung.

## 2. Ba nguồn thay đổi thường làm phát sinh hồi quy

### 2.1. Thay đổi schema

Schema không chỉ là tên cột. Nó bao gồm kiểu dữ liệu, nullability, precision/scale, khóa, phân vùng, tính tương thích và đôi khi cả cấu trúc lồng nhau.

| Thay đổi schema | Nguy cơ hiệu năng hoặc chi phí | Nguy cơ chất lượng/vận hành |
| --- | --- | --- |
| Thêm cột JSON/string lớn | Tăng lưu trữ, scan với `SELECT *`, serialization | Lộ dữ liệu nhạy cảm trong log/export |
| `INT → BIGINT`, `DECIMAL(12,2) → DECIMAL(38,8)` | Bộ nhớ/serialization khác, engine chọn plan khác | Sai ép kiểu, precision, overflow |
| Đổi khóa join hoặc uniqueness | Cardinality join tăng, shuffle lớn | Nhân bản doanh thu, trùng hàng |
| Đổi partition key/chiến lược phân vùng | Pruning kém, nhiều file nhỏ | Query đọc sai kỳ hoặc full scan |
| Thêm trường nullable/giá trị mới | Dictionary compression, thống kê cột đổi | Consumer strict schema, validation có thể hỏng |
| Schema evolution của stream | State migration và serialization tốn thêm | Checkpoint/state không tương thích |

Ví dụ mô hình dbt trước đây join theo `order_id` duy nhất. Sau khi nguồn chuyển sang một-nhiều bản ghi lịch sử, phép join cũ làm số hàng tăng ba lần. **Thời gian chạy và doanh thu đều tăng**, nhưng nguyên nhân chính có thể là **thay đổi ngữ nghĩa khóa**, không phải engine yếu đi.

### 2.2. Thay đổi dữ liệu

Ngay cả khi code và schema giữ nguyên, dữ liệu đầu vào có thể thay đổi:

- Số sự kiện/ngày tăng theo mùa hoặc sản phẩm mới.
- Tỷ lệ bản ghi có null, loại trạng thái, khóa trùng, bản ghi sửa đổi và late arrival tăng.
- Phân bố khóa join lệch: một `customer_region` chiếm phần lớn dữ liệu.
- Tỷ lệ nén hoặc độ dài chuỗi thay đổi; số file nhỏ tăng vì ingest micro-batch.
- Nhiều khách hàng có lịch sử lớn, tạo state/window dài hơn.
- Nguồn gửi lại snapshot hoặc phát CDC duplicate, khiến pipeline xử lý nhiều dữ liệu trùng.

Ở trường hợp này, hệ thống có thể suy giảm **vì workload thay đổi** chứ không có deployment nào gây ra. Vì vậy các bộ giám sát cần bắt được **data drift và workload drift** bên cạnh regression sau release.

### 2.3. Thay đổi engine, runtime hoặc cấu hình

Một lần nâng phiên bản Spark, adapter dbt, warehouse runtime hoặc table format có thể thay đổi:

- Optimizer và execution plan, join strategy, predicate pushdown, partition pruning.
- Runtime code generation, vectorization, cách đọc Parquet/ORC, adaptive execution.
- Garbage collection, scheduler, serialization, network/shuffle, dynamic allocation.
- Cách xử lý schema evolution, timestamp, decimal hoặc null.
- Quy tắc caching, file listing và commit.
- Quota, sizing, concurrency, autosuspend/autoscaling hoặc vùng chạy.

**Cùng SQL không bảo đảm cùng execution plan** trên hai engine hoặc khi statistics thay đổi. Ngược lại, execution plan khác không mặc nhiên gây hồi quy; cần đo kết quả thực.

## 3. Tư duy so sánh: baseline, candidate và yếu tố gây nhiễu

### 3.1. Định nghĩa baseline

**Baseline** là tập số liệu/phiên chạy tham chiếu đại diện cho trạng thái đã chấp nhận trước thay đổi. Không nên chọn **một run nhanh nhất** rồi dùng nó làm chuẩn, vì run có thể được cache, gặp ít dữ liệu hoặc chạy khi cụm rảnh.

Với một pipeline ngày, baseline tốt nên lưu:

| Nhóm thông tin | Trường gợi ý | Vì sao quan trọng |
| --- | --- | --- |
| Thay đổi | `git_sha`, `dbt_invocation_id`, `spark_app_id`, `engine_version` | Phân biệt code/engine |
| Dữ liệu | `input_snapshot_id`, `partition`, `input_rows`, `input_bytes` | Chọn workload tương đồng |
| Tài nguyên | `cluster_profile`, `allocated_vcpu_hours`, `warehouse_size` | Tránh so máy khác cấu hình |
| Thực thi | `run_id`, `start/end_utc`, `duration_ms`, `retry_count` | Tính runtime và độ tin cậy |
| I/O | `billable_scanned_bytes`, `shuffle_bytes`, `spill_bytes`, `files_read` | Tìm bottleneck |
| Kết quả | `output_commit_id`, `row_count`, `quality_status` | Chỉ so bản đúng |
| Kinh tế | `billed_credits`, `billed_cost_usd`, `price_version` | So chi phí thực |
| Môi trường | `environment`, `region`, `concurrency`, `cache_state` | Kiểm soát nhiễu |

Baseline cần bao phủ chu kỳ tải thực: các ngày bình thường, cao điểm, cuối tháng, backfill, phân vùng nhỏ và lớn nếu chúng thuộc cùng SLA. Khi phân bố workload thay đổi liên tục, có thể dùng **baseline động theo nhóm tương đương**, nhưng cần tránh để đường baseline “trôi theo” một hồi quy kéo dài mà không phát hiện.

### 3.2. Ba cách so sánh và mức tin cậy

1. **Trước–sau theo thời gian:** dễ thực hiện, phù hợp theo dõi liên tục nhưng dễ bị nhiễu bởi seasonality, input volume và lịch chạy.
2. **Paired comparison trên cùng snapshot:** chạy baseline và candidate với cùng dữ liệu đầu vào, cùng nhóm tài nguyên/cấu hình gần nhất có thể. Cách này tốt để cô lập thay đổi code/engine; cần bảo đảm không công bố kết quả thử nghiệm thành dữ liệu chính thức.
3. **Canary/control chạy song song:** một nhóm tài sản/partition/workload giữ phiên bản cũ, nhóm khác dùng phiên bản mới. Phải xét khác biệt nhóm và chi phí chạy song song; không được tự động dùng canary cho các biến đổi có side effect gây dữ liệu trùng.

Khi nâng engine, paired benchmark trên snapshot cố định có thể hỗ trợ xác định tác động của engine. Khi dữ liệu production tự tăng 50%, nên đồng thời theo dõi **cost trên mỗi GiB input** và **thời gian xử lý trên mỗi GiB**, nhưng các tỷ số đơn giản vẫn có thể gây hiểu lầm nếu workload có chi phí cố định lớn, join skew hoặc phân bố dữ liệu thay đổi.

### 3.3. Thế nào là một phép so sánh công bằng?

Giả sử baseline dùng 500 GiB input, cluster `C1`, cache lạnh và không retry; candidate cũng dùng đúng 500 GiB, cùng snapshot, cùng tài nguyên nhưng bật cache nóng. Candidate nhanh hơn có thể nhờ cache, **không chứng minh engine mới nhanh hơn**.

Cần ghi và kiểm soát các yếu tố sau:

- **Input:** snapshot và dữ liệu cần đọc, partition, số file, thống kê cột.
- **Code:** Git revision, compiled SQL, dependency versions, data contract.
- **Compute:** machine type, số executors/slots, memory, region, concurrency.
- **Cache:** cold/warm; có chạy warm-up hay không.
- **Nguồn dữ liệu phụ trợ:** dimension, exchange rate, reference table, API.
- **Thời điểm:** giờ cao điểm, tài nguyên chia sẻ, sự kiện bảo trì và network.
- **Đích ghi:** table format, location, commit protocol, validation/publish gate.
- **Chi phí:** version đơn giá, discount, cơ chế tính billable hours/bytes.

Nếu không thể cố định hết, hãy **ghi rõ giới hạn**, dùng nhiều run và phân tầng so sánh; không gắn kết luận nhân quả quá mức.

## 4. Bộ chỉ số đủ để phát hiện hồi quy

### 4.1. Metrics về thời gian và throughput

| Chỉ số | Định nghĩa | Cảnh báo |
| --- | --- | --- |
| `end_to_end_duration_seconds` | Thời gian từ run start đến dữ liệu đã được publish theo định nghĩa | Không trộn với riêng thời gian tính toán |
| `compute_duration_seconds` | Thời gian task/compute hoạt động trong phạm vi đo | Đừng cộng thời gian các task chạy song song để thành wall time |
| `queue_wait_seconds` | Thời gian chờ runner/cluster/warehouse slot | Tách nghẽn tài nguyên khỏi xử lý logic |
| `throughput_rows_per_second` | Rows xử lý/giây, với định nghĩa “rows” nhất quán | Duplicates/filtered rows làm méo |
| `input_bytes_per_second` | Byte input hữu ích trên thời gian tương ứng | Nén, định dạng và scan khác nhau |
| `publish_lag_seconds` | Độ trễ so với thời hạn dữ liệu phải sẵn sàng | Là SLO phía consumer, thường là guardrail |

Nên xem **P50, P90/P95 và đuôi xấu nhất** theo cohort, không chỉ giá trị trung bình. P95 trên 5 run không ổn định: kích thước mẫu nhỏ khiến một run bất thường chi phối. Khi chọn cửa sổ đo, phải nói rõ số run và cách xử lý retries/cancelled runs.

### 4.2. Metrics compute, scan và storage

- **Compute:** allocated/billed vCPU-hours hoặc credits, CPU utilization, memory pressure, GC time, task skew, executor failures.
- **Spark I/O:** shuffle read/write, spill, số partition, max/median task time, remote reads, serialization.
- **Warehouse:** bytes/partitions scanned, scan **billable** nếu có, cache hit, slot/credit consumption, query plan changes, queue time.
- **Lakehouse storage:** physical bytes, file count, kích thước file, snapshot/reference overhead, số tệp staging hoặc orphan được xác minh.
- **Network:** GB egress thực tế và cross-region theo đường truyền; đừng tự lấy Spark shuffle bytes làm dữ liệu egress bị tính phí.

**Giữ ranh giới kế toán rõ ràng:** Một số warehouse tính tiền theo compute credits, một số tính billable scan. `bytes_scanned` có thể là chẩn đoán rất tốt nhưng không phải khoản hóa đơn cộng thêm ở mọi mô hình giá.

### 4.3. Guardrail chất lượng, độ mới và ổn định

Không nên thông qua candidate chỉ dựa vào “runtime giảm”.

| Guardrail | Ví dụ đo | Điều cần bảo đảm |
| --- | --- | --- |
| Schema/data contract | Tên/kiểu/nullability/enum | Consumer vẫn tương thích hoặc đã chuyển đổi |
| Row count và completeness | Đủ partition, đủ ngày và lượng dữ liệu | Không bỏ sự kiện để tăng tốc |
| Uniqueness và join cardinality | Duplicate keys, quan hệ một–nhiều | Không nhân bản dòng |
| Business reconciliation | Tổng doanh thu, số đơn, số tiền theo trạng thái | Logic nghiệp vụ không đổi ngoài phạm vi đã duyệt |
| Freshness SLO | Bản đã kiểm tra publish trước thời hạn | Không đánh đồng task success với publish |
| Reliability | Task retries, job failures, timeout | Không tăng lỗi ẩn |
| Retention và privacy | Không tái sinh dữ liệu đã hết hạn/xóa, không log PII | Không đánh đổi tuân thủ lấy hiệu năng |

**Hồi quy dữ liệu là một dạng nghiêm trọng**, kể cả khi mọi metric compute đều cải thiện. Ví dụ thêm filter quá mạnh làm scan giảm 80% nhưng bỏ 10% sự kiện hợp lệ thì đó là lỗi, không phải tối ưu.

## 5. Tình huống xuyên suốt: nâng phiên bản engine Spark

Giả sử pipeline `orders_daily` đọc Parquet từ bronze, join với dimension khách hàng và thanh toán, rồi ghi `silver.orders_daily` để dbt tạo `mart.daily_revenue`. Đội kỹ thuật muốn nâng runtime Spark và thay cấu hình adaptive execution.

Trong 20 run trước cập nhật, input thay đổi theo ngày:

| Chỉ số quan sát | Baseline 20 run | Candidate sau nâng 15 run | Diễn giải ban đầu |
| --- | ---: | ---: | --- |
| Input trung bình | 400 GiB/run | 600 GiB/run | Workload tăng 50% |
| P50 end-to-end runtime | 24 phút | 39 phút | Tăng 62,5% |
| P95 end-to-end runtime | 30 phút | 55 phút | Đuôi chậm hơn |
| Credits tính phí trung bình/run | 8 | 14 | Tăng 75% |
| Shuffle trung bình/run | 120 GiB | 360 GiB | Tăng 200% |
| Bytes scanned trung bình/run | 1,2 TiB | 1,8 TiB | Tăng 50% |
| Chất lượng đầu ra | PASS | PASS | Chưa thấy lỗi kiểm tra bắt buộc |

**Không được kết luận** engine mới làm runtime tăng 62,5% chỉ dựa vào bảng trên. Input đã tăng đáng kể; đồng thời, tỷ lệ skew, số file, concurrency hoặc logic join có thể thay đổi.

### 5.1. Chuẩn hóa có điều kiện

Nếu chỉ dùng tỷ lệ trên số input trung bình để **gợi ý điều tra**:

- Baseline: `24 phút / 400 GiB × 100 = 6,0 phút/100 GiB`.
- Candidate: `39 / 600 × 100 = 6,5 phút/100 GiB`.
- Tăng khoảng **8,3% thời gian/100 GiB** (cách chuẩn hóa thô).

Compute credits:

- Baseline: `8 / 400 × 100 = 2,0 credits/100 GiB`.
- Candidate: `14 / 600 × 100 ≈ 2,33 credits/100 GiB`.
- Tăng khoảng **16,7% credits/100 GiB**.

Shuffle trên mỗi GiB input:

- Baseline: `120/400 = 0,30 GiB shuffle/GiB input`.
- Candidate: `360/600 = 0,60 GiB/GiB`, **tăng 100%**.

Các con số trên là **tỷ số giữa thống kê tổng hợp**; đặc biệt, lấy median runtime chia cho input trung bình không bằng median của “runtime/input” từng run. Chúng chỉ là tín hiệu để đặt giả thuyết. Muốn đánh giá công bằng phải tính metric **theo từng run**, phân nhóm theo workload và dùng cùng điều kiện.

### 5.2. Chạy paired benchmark trên cùng input

Đội chọn một snapshot input **500 GiB**, cố định các dimension, compiled logic và cluster profile tương ứng, chạy lại nhiều lượt với version cũ và mới; bên dưới trình bày **một cặp kết quả đại diện giả định**:

| Chỉ số với cùng input 500 GiB | Spark cũ | Spark mới | Mức thay đổi |
| --- | ---: | ---: | ---: |
| Runtime | 32 phút | 46 phút | +43,75% |
| Compute được tính phí | 10 credits | 15 credits | +50% |
| Shuffle | 125 GiB | 300 GiB | +140% |
| Bytes scanned | 1,1 TiB | 1,1 TiB | Không đổi |
| Row count và reconciliation | PASS | PASS | Tương đương theo test |
| Sản phẩm dữ liệu | Bản shadow, chưa publish | Bản shadow, chưa publish | Không tác động consumer |

Trong điều kiện đối chứng này, sự tăng shuffle và runtime **ủng hộ giả thuyết** runtime/optimizer mới chọn join plan hoặc partitioning bất lợi. Nhưng **một cặp chạy** chưa đủ để kết luận chắc chắn: cần lặp trên nhiều snapshot/cohort, đánh giá biến động và so execution plan.

Cũng cần nhớ “PASS” chỉ nói các test đã khai báo không phát hiện sai lệch; không chứng minh hai engine có kết quả hoàn toàn tương đương nếu còn vùng logic chưa được kiểm thử.

## 6. Tìm nguyên nhân từ execution plan và lineage

### 6.1. Quy trình truy vết một hồi quy

~~~mermaid
flowchart TD
    CH["Thay đổi schema / data / engine"] --> BL["Gắn version, run ID và snapshot"]
    BL --> MT["Đo latency, cost, quality, freshness"]
    MT --> REG{"Vượt guardrail hoặc ngưỡng?"}
    REG -- "Không" --> OBS["Theo dõi tiếp theo cohort"]
    REG -- "Có" --> PAIR["So baseline với candidate tương đồng"]
    PAIR --> PLAN["So query plan, shuffle, scan, retry"]
    PLAN --> ROOT["Lập giả thuyết và thử một yếu tố"]
    ROOT --> VERIFY["Benchmark + regression tests"]
    VERIFY --> DEC{"Đạt điều kiện?"}
    DEC -- "Có" --> SHIP["Phát hành giới hạn và giám sát"]
    DEC -- "Không" --> FIX["Điều chỉnh, rollback/forward fix"]
    FIX --> PAIR
~~~

Đầu tiên, **xác định sự kiện thay đổi**: thay source schema, PR dbt, Git commit, Spark version, warehouse resize, retention, file compaction hay backfill. Nếu không có timeline thay đổi, rất khó quy kết nguyên nhân.

Tiếp theo, nối:

`change_id → commit SHA / engine version → orchestrator_run_id → Spark application ID / dbt invocation ID → input snapshot → output commit → quality results → data product published`.

Lineage cho biết **đường dữ liệu và những run liên quan**. Tuy nhiên lineage không tự giải thích vì sao Spark bị shuffle lớn; cần Spark event log, physical plan và dữ liệu thống kê để chẩn đoán.

### 6.2. Đọc dấu hiệu trong Spark

Với cùng SQL/DataFrame logic, kiểm tra:

1. **Join strategy:** broadcast hash join, sort-merge join hay nested-loop; bảng nào được broadcast?
2. **Partitioning:** số partitions, coalesce, AQE skew optimization có hoạt động như dự kiến không?
3. **Shuffle:** số byte read/write, remote fetch, spill, phân bố độ dài task.
4. **Statistics:** cardinality và size estimate có còn đúng sau khi schema/data đổi không?
5. **Skew:** một số keys có nhiều hàng hơn hẳn khiến stage đợi task cuối.
6. **Memory/GC:** executor có phải spill hoặc retry vì memory pressure?
7. **I/O và storage:** file nhỏ, partition pruning, metadata listing, read format, compression.
8. **Concurrency:** cluster có job khác tranh tài nguyên, autoscaling có giảm executor đột ngột?

Ví dụ PySpark kiểm tra plan:

~~~python
# Minh họa; chạy trên DataFrame không chứa dữ liệu nhạy cảm trong output.
# explain() có thể in tên bảng, biểu thức và đôi khi literal SQL;
# chỉ đưa plan vào môi trường log đã được phân quyền/phê duyệt.
fact_df.explain(mode="formatted")
~~~

Không dùng `df.show()` hoặc `collect()` trên dữ liệu cá nhân để “so hiệu năng”. Bản execution plan cũng có thể chứa literal nhạy cảm và tên asset; bảo vệ artifact theo chính sách log.

Nếu paired benchmark cho thấy physical plan mới đổi sang sort-merge join và shuffle tăng từ 125 lên 300 GiB, tiếp theo có thể thử cập nhật statistics, kiểm tra broadcast eligibility hoặc cấu hình AQE; **không tự bật/tắt một cấu hình trên toàn cluster** trước khi kiểm thử các pipeline khác.

### 6.3. Điều tra hồi quy dbt/warehouse

Với dbt model, phân biệt:

- **Compiled SQL** có đổi do macro/adapter/schema source không?
- `source()`/`ref()` có dẫn sang dataset khác phiên bản không?
- Model incremental có bị chuyển thành **full-refresh** hoặc mở rộng lookback không?
- Cột partition/filter có bị thay/ép kiểu làm mất pruning không?
- Query plan có tăng số scan, sort, hash join hoặc dữ liệu intermediate không?
- Bảng có thêm cột rộng làm `SELECT *` hoặc materialization tốn tài nguyên?
- Test chạy sau materialization có gây thêm thời gian/chi phí không?

Ví dụ một truy vấn báo cáo ngày chỉ cần dữ liệu ngày `2026-12-15`. Sau schema migration, filter bị sửa thành dạng không khai thác partition; query scan toàn lịch sử.

~~~sql
-- Minh họa bảng được partition bởi event_date (DATE).
SELECT
    product_id,
    COUNT(*) AS view_count
FROM silver.customer_events
WHERE event_date = DATE '2026-12-15'
  AND event_type = 'VIEW'
GROUP BY product_id;
~~~

Điều kiện trên chỉ làm giảm scan khi storage/layout và optimizer có hỗ trợ pruning tương ứng. **Cần đo billed bytes hoặc execution plan**, không dựa duy nhất vào vẻ đẹp SQL.

## 7. Đo chi phí và hiệu năng cùng một đơn vị công việc

### 7.1. Phân biệt các loại chi phí

Một phép thay đổi engine có thể làm:

- Compute credits/run tăng nhưng runtime giảm.
- Scan bytes giảm nhưng materialization/storage tăng.
- Streaming throughput tăng nhưng cluster chạy liên tục, làm billable hours tăng.
- Network nội bộ shuffle tăng nhưng **không nhất thiết** tạo phí Internet egress.
- File compaction làm các query sau nhanh hơn nhưng bản thân compaction tốn compute và storage tạm.

Vì vậy nên xây hai lớp chỉ số:

**Lớp vận hành:** runtime, allocated vCPU-hours, bytes scanned, shuffle/spill, rows written, publish lag, retry.

**Lớp hóa đơn:** billed compute, billed scan nếu có, storage vật lý/retention, transfer có đơn giá và phí dịch vụ liên quan. **Không cộng đồng thời billed compute với “scan cost ước tính” khi cùng một warehouse đã tính giá theo compute cho truy vấn đó.**

### 7.2. Chi phí/đơn vị công việc

Một vài phép chuẩn hóa:

\[
\text{Cost per successful run}
=\frac{\text{total billed cost of eligible runs}}
{\text{number of successful eligible runs}}.
\]

\[
\text{Cost per 100 GiB input}
=\frac{\text{billed cost}}{\text{input GiB}}\times100.
\]

\[
\text{Compute hours per million valid records}
=\frac{\text{billed compute hours}}{\text{valid records}/10^6}.
\]

Điểm cần kiểm soát:

- **Successful run** cần định nghĩa có publish và quality gate hay không; run lỗi/retry cũng tạo chi phí, không được bỏ hết khỏi tử số khi tính TCO của một sản phẩm dữ liệu.
- Nếu output giảm do filter sai, “cost trên một triệu record hợp lệ” phải dựa trên định nghĩa **record hợp lệ được nghiệm thu**, không chỉ đếm những gì job tình cờ trả ra.
- Với workload có phần chi phí cố định, cost/input có thể giảm khi volume tăng dù năng lực kỹ thuật không đổi; sử dụng thêm mô hình chi phí cố định + chi phí biên hoặc phân nhóm dung lượng.
- Nếu đơn giá, discount hoặc SKU thay đổi, báo riêng tác động **giá** và tác động **lượng sử dụng**.

### 7.3. Tách hồi quy chi phí do giá và do sử dụng

Ví dụ trước thay đổi, chạy trung bình **10 credits/run** với giá giả định **0,50 USD/credit**, thành **5 USD/run**. Sau thay đổi, thành **15 credits/run** nhưng giá giảm còn **0,40 USD/credit**, thành **6 USD/run**.

- Compute consumption tăng **50%**.
- Billable cost tăng từ 5 lên 6 USD, tức **20%**.
- Nếu chỉ xem hóa đơn, ta có thể đánh giá thấp mức tăng tài nguyên.
- Nếu chỉ xem credits, ta có thể phóng đại mức tăng tiền hiện tại.

Để xác định ảnh hưởng từ thay đổi runtime, cần so tiêu thụ cùng workload/capacity. Để lập ngân sách, dùng đơn giá và mô hình billing thực.

## 8. Xây ngưỡng cảnh báo và guardrail sau phát hành

### 8.1. Không dùng một ngưỡng cho mọi pipeline

Một batch job mỗi ngày có biến động theo số giao dịch; một streaming job cần đáp ứng backlog và watermark gần thời gian thực. Vì vậy threshold nên tùy:

- **Criticality:** báo cáo tài chính, vận hành, phân tích thử nghiệm.
- **Workload cohort:** ngày trong tuần, mùa cao điểm, size bin, loại job batch/backfill.
- **SLO:** thời hạn dữ liệu mới và ràng buộc data contract.
- **Độ biến động baseline:** P95, dải biến thiên và số mẫu.
- **Nguy cơ chi phí:** rate of spend và projected run/month cost.

Một tập ngưỡng **minh họa**, chỉ dùng khi đã thống nhất với owner:

| Tín hiệu | Điều kiện cảnh báo giả định | Cách tránh cảnh báo giả |
| --- | --- | --- |
| End-to-end runtime | P95 cao hơn baseline cohort ≥20% qua ≥3 cohort có đủ mẫu | So data volume, retries và concurrency |
| Cost/100 GiB | Tăng ≥15% trong 5 run cùng khoảng input | Tách giá và tài nguyên sử dụng |
| Shuffle/input | Tăng ≥50% sau thay đổi engine | Kiểm tra join cardinality và skew |
| Publish time | Vượt data product freshness SLO | Báo ngay theo mức nghiêm trọng; không chờ đủ 5 run |
| Row-count mismatch | Sai lệch ngoài hợp đồng cho phép | Gate theo data contract và đặc tính nghiệp vụ |
| Unique key violation | >0 hàng vi phạm khi hợp đồng yêu cầu duy nhất | Chặn publish, điều tra nguồn/join |
| Streaming backlog | Tăng liên tục và không bắt kịp trong cửa sổ đã định | So input arrival rate và consumer capacity |

Một số SLO/chất lượng đòi hỏi **phản ứng tức thì theo mỗi run**, trong khi nhiễu hiệu năng chỉ cần điều tra khi xu hướng lặp lại. Không dùng quy tắc “phải qua ba run mới cảnh báo” cho một lần báo cáo doanh thu đã quá hạn cam kết nghiêm trọng.

### 8.2. Phân biệt ngưỡng tương đối và tuyệt đối

Ví dụ runtime từ 2 lên 3 phút là **tăng 50%** nhưng vẫn trước SLO 60 phút; ngược lại, tăng từ 55 lên 57 phút chỉ **3,6%** nhưng có thể đáng lo vì gần ngưỡng 60 phút.

Kết hợp:

- **Threshold tương đối:** so với baseline đã chia cohort.
- **Threshold tuyệt đối:** deadline, ngân sách/credits, SLA và sức chứa.
- **Chỉ số chất lượng bắt buộc:** luôn ưu tiên đánh giá riêng.

### 8.3. Cảnh báo phải có thông tin xử lý

Một alert hữu ích nên chứa:

~~~json
{
  "alert_type": "PIPELINE_PERFORMANCE_REGRESSION",
  "pipeline_id": "orders_daily",
  "environment": "prod",
  "candidate_engine": "spark-new",
  "baseline_engine": "spark-old",
  "cohort": "input_400_to_600_GiB",
  "metric": "billed_credits_per_100GiB",
  "observed": 3.0,
  "baseline": 2.0,
  "relative_change_pct": 50.0,
  "run_id": "run-canary-20261216-03",
  "input_snapshot_ref": "snapshot-500gib-02",
  "quality_gate": "PASS",
  "response_owner": "data-platform-oncall",
  "action": "TRIAGE"
}
~~~

JSON trên là **định dạng khái niệm**, không phải API mặc định. Giá trị trong alert dùng để minh họa ngưỡng, không đại diện cho bảng số liệu ở mục 5. Hệ thống phải tính `baseline`, `observed` và tỷ lệ theo một metric/cửa sổ nhất quán. Không đính kèm payload đơn hàng, email hoặc SQL chứa literal nhạy cảm trong alert.

## 9. Triển khai theo canary và bảo toàn dữ liệu chính thức

### 9.1. Trình tự an toàn

~~~mermaid
flowchart LR
    A["Đề xuất thay đổi schema/data/engine"] --> B["Đóng băng baseline + scope"]
    B --> C["Chạy tests chức năng và contract"]
    C --> D["Paired benchmark / shadow run"]
    D --> E["Canary một phần workload"]
    E --> G{"Hiệu năng, chi phí,<br/>quality, SLO đạt?"}
    G -- "Đạt" --> H["Mở rộng rollout + giám sát"]
    G -- "Không" --> I["Dừng mở rộng, điều tra,<br/>rollback/forward fix"]
    I --> D
    H --> J["Chốt quan sát và ghi nhận quyết định"]
~~~

**Bước 1 — Bản mô tả thay đổi.** Ghi rõ schema diff, data contract version, code SHA, Spark/warehouse version, các cấu hình mới và phạm vi pipeline/consumer.

**Bước 2 — Baseline hợp lệ.** Chốt dữ liệu tham chiếu, run IDs, input snapshots, phân bố dung lượng, thời gian đo, giá dịch vụ và guardrails.

**Bước 3 — Test trước rollout.** Chạy schema/quality/unit/integration trên dữ liệu giả và snapshot được phép sử dụng. Với thay đổi engine, kiểm tra cả những cột dễ có khác biệt (decimal, timestamp, null, JSON, UDF).

**Bước 4 — Shadow hoặc paired benchmark.** Candidate ghi vào **bảng hoặc namespace riêng**, không trỏ dashboard production vào dữ liệu ứng viên. So result sets, aggregate checksums và execution metrics.

**Bước 5 — Canary có kiểm soát.** Chọn phân vùng/nhóm workload phù hợp, theo dõi kết quả. Nếu cần chạy hai phiên bản đồng thời, phải bảo đảm không gây **double writes**, duplicate side effects hoặc tăng chi phí không được dự toán.

**Bước 6 — Quyết định phát hành.** Chỉ mở rộng khi test đạt và hiệu năng/chi phí nằm trong mức chấp thuận. Nếu có regression, dừng mở rộng, xử lý lỗi hoặc khôi phục theo runbook.

**Bước 7 — Theo dõi sau phát hành.** Tiếp tục đo cả kỳ cao điểm/chu kỳ báo cáo; regression có thể chỉ xuất hiện khi late data, backfill hoặc bảng dimension đủ lớn.

### 9.2. Điểm khó của streaming và data lakehouse

Với Spark Structured Streaming, việc rollback engine/schema có thể vướng **state/checkpoint không tương thích**. Không được tự xóa checkpoint và phát lại nguồn mà không kiểm soát tính chính xác đầu ra. Cần:

- Xác định version/state migration compatibility.
- Có cơ chế sink idempotent và chiến lược xử lý offsets.
- Dùng một output canary riêng hoặc cách so sánh không tạo side effects trùng.
- Theo dõi watermark lag, input rate, processing rate, state size, retry và thời gian micro-batch.
- Kiểm thử restore/replay theo phạm vi cho phép.

Với lakehouse, có thể dùng snapshot và bảng shadow để đối chiếu, nhưng **một commit bảng không đồng nghĩa toàn bộ nhiều bảng được publish nguyên tử**. Nếu dashboard đọc nhiều mart, cần đánh giá tác động trên bộ phiên bản đã được consumer công bố, không chỉ bảng trung gian.

### 9.3. Điều kiện rollback hoặc forward fix

- **Rollback** cấu hình/code khi có khả năng tương thích với trạng thái dữ liệu và checkpoint hiện tại; xác minh dữ liệu sản phẩm đã được phục hồi theo yêu cầu.
- **Forward fix** khi rollback làm hỏng state/schema hoặc dữ liệu đã xuất bản cần sửa bằng một phiên bản mới có kiểm chứng.
- **Giữ nguyên** khi regression nhỏ, đã hiểu nguyên nhân và owner chấp thuận trade-off để đạt mục tiêu nghiệp vụ khác, có quyết định ghi nhận cùng thời hạn xem lại.

**Rollback code không tự rollback dữ liệu hoặc external side effects**. Mọi phương án cần làm rõ run nào ghi snapshot nào, consumer đã nhận gì và dữ liệu nào phải tính lại.

## 10. Thiết kế dữ liệu quan sát và truy vấn so sánh

### 10.1. Bảng fact run metrics

Có thể chuẩn hóa dữ liệu thành bảng **giả định** `observability.pipeline_run_metrics`, mỗi dòng đại diện cho **một lần chạy đã hoàn tất/đã xác định trạng thái**:

~~~text
pipeline_id
run_id
business_date
run_type             -- scheduled / backfill / canary
run_status
quality_status
published_status
code_sha
engine_version
schema_version
data_contract_version
input_snapshot_id
input_gib
output_rows
duration_seconds
queue_seconds
billed_credits
billed_cost_usd
billable_scan_gib
shuffle_gib
spill_gib
retry_count
started_at_utc
completed_at_utc
~~~

Không tự coi **task success** là `published_status=SUCCEEDED`; publish còn phụ thuộc data-quality gate và metadata commit. Với retry, nên có một record per attempt ở bảng riêng và một record tổng hợp per logical run; không nhập nhiều attempts thành nhiều lần phát hành thành công.

Nếu tính `output_checksum`, hash phải được thiết kế cho schema, null, kiểu decimal/timestamp và sự phụ thuộc thứ tự (hoặc tính theo thứ tự chuẩn tắc). Một hash tổng hợp trùng nhau **không chứng minh** tuyệt đối không có sai lệch; dùng cùng row count, phân nhóm và kiểm tra invariant.

### 10.2. SQL phân tích theo engine và size cohort

Giả sử metric table có trường `input_gib` là lượng input chuẩn hóa, `duration_seconds` và `billed_credits`. Query dưới dùng cú pháp SQL phổ biến, các hàm percentiles có thể khác theo engine:

~~~sql
SELECT
    pipeline_id,
    engine_version,
    CASE
        WHEN input_gib < 400 THEN 'under_400GiB'
        WHEN input_gib < 600 THEN '400_to_600GiB'
        ELSE 'at_least_600GiB'
    END AS size_cohort,
    COUNT(*) AS successful_runs,
    AVG(duration_seconds) AS avg_runtime_seconds,
    AVG(100.0 * duration_seconds / NULLIF(input_gib, 0))
        AS avg_seconds_per_100gib,
    AVG(100.0 * billed_credits / NULLIF(input_gib, 0))
        AS avg_credits_per_100gib,
    AVG(shuffle_gib / NULLIF(input_gib, 0))
        AS avg_shuffle_per_input_gib
FROM observability.pipeline_run_metrics
WHERE pipeline_id = 'orders_daily'
  AND run_status = 'SUCCEEDED'
  AND quality_status = 'PASS'
  AND published_status = 'SUCCEEDED'
  AND started_at_utc >= TIMESTAMP '2026-11-01 00:00:00'
  AND started_at_utc <  TIMESTAMP '2027-01-01 00:00:00'
  AND input_gib > 0
GROUP BY
    pipeline_id,
    engine_version,
    CASE
        WHEN input_gib < 400 THEN 'under_400GiB'
        WHEN input_gib < 600 THEN '400_to_600GiB'
        ELSE 'at_least_600GiB'
    END;
~~~

Lưu ý:

- `AVG(metric/input)` tính trung bình **tỷ suất theo từng run**, khác với `AVG(metric)/AVG(input)` khi kích thước input thay đổi.
- `AVG` không thay thế P95; cần dùng hàm percentile tương ứng hệ quản trị và ghi số mẫu.
- Lọc thành công và quality PASS giúp so hiệu suất **trên thành phẩm**, nhưng có thể bỏ qua chi phí run thất bại. Một dashboard TCO cần **thêm** bảng costs/retries của tất cả attempts, tránh một phiên bản lỗi nhiều lần trông “rẻ” vì loại run lỗi.
- Khoảng thời gian tháng trước–sau có thể bao gồm thay đổi seasonality; phân nhóm và paired benchmarks cần được xem cùng.
- Nếu một job xử lý input 0 GiB theo lịch, nên báo riêng nhóm không có input, tránh phép chia cho 0.

### 10.3. Ví dụ kiểm tra tự động hồi quy

Ví dụ Python nhận **số liệu đã đối sánh hợp lệ** cho cùng metric/unit/workload và so với ngưỡng cảnh báo. Nó không tự xác định hai run có tương đương hay không:

~~~python
from dataclasses import dataclass


@dataclass(frozen=True)
class ComparableRun:
    run_id: str
    input_snapshot_id: str
    cluster_profile: str
    runtime_seconds: float
    billed_credits: float
    quality_passed: bool


def regression_guard(
    baseline: ComparableRun,
    candidate: ComparableRun,
) -> dict:
    if baseline.input_snapshot_id != candidate.input_snapshot_id:
        raise ValueError("INPUT_SNAPSHOT_MISMATCH")

    if baseline.cluster_profile != candidate.cluster_profile:
        raise ValueError("COMPUTE_PROFILE_MISMATCH")

    if baseline.runtime_seconds <= 0 or baseline.billed_credits <= 0:
        raise ValueError("INVALID_BASELINE")

    runtime_change = (
        candidate.runtime_seconds / baseline.runtime_seconds - 1.0
    )
    credit_change = (
        candidate.billed_credits / baseline.billed_credits - 1.0
    )

    return {
        "runtime_regression_pct": round(runtime_change * 100, 2),
        "credits_regression_pct": round(credit_change * 100, 2),
        "quality_passed": candidate.quality_passed,
        "block_publish": (
            not candidate.quality_passed
            or runtime_change > 0.20
            or credit_change > 0.15
        ),
    }
~~~

Đoạn này là **gợi ý cho một phép kiểm tra cặp đơn giản**, chưa phải quality gate production. Nó chưa xác minh cùng code logic, input dimension, cache, giá, nạp dữ liệu, dữ liệu đầu ra hoặc phân phối nhiều run. Các ngưỡng 20% và 15% chỉ là số minh họa; owner phải chốt ngưỡng và cách xử lý sự kiện vượt ngưỡng.

Để chạy thật, cần thêm validation cho giá trị không hữu hạn, metadata quality, lựa chọn cohort, đủ số mẫu, xử lý runtime/cost của run lỗi và cơ chế phê duyệt khi có ngoại lệ.

## 11. Điều tra hồi quy trong môi trường production

### 11.1. Runbook phản ứng

Khi cảnh báo hồi quy được kích hoạt:

1. **Xác nhận phạm vi ảnh hưởng:** pipeline nào, asset nào, consumer nào, từ thời điểm nào, SLA bị tác động chưa.
2. **Phân loại:** dữ liệu sai/thiếu, chỉ chậm, chỉ tốn tiền, hay đồng thời nhiều vấn đề. Nếu dữ liệu sai đã publish, ưu tiên cô lập/khắc phục theo quy trình incident.
3. **Đóng băng bằng chứng:** run IDs, snapshot, code revision, engine config, query plan, quality report, cost/billing data. Không in bản ghi nhạy cảm vào log.
4. **Dựng timeline thay đổi:** schema diff, mã dbt/Spark, cluster/warehouse sizing, data distribution, nguồn mới, backfill hoặc maintenance.
5. **So với cohort phù hợp:** cùng dữ liệu, cùng tài nguyên hoặc chuẩn hóa thận trọng; kiểm tra sample count.
6. **Tìm điểm nghẽn:** stage Spark, plan warehouse, scan, shuffle, spill, retry, partition/file count, queue time, cache.
7. **Thử một giả thuyết:** ví dụ “thống kê cardinality cũ làm optimizer chọn join không phù hợp”, rồi chạy paired benchmark để đánh giá.
8. **Quyết định khắc phục:** rollback/forward fix/cấu hình giới hạn, với owner và phê duyệt tương ứng.
9. **Xác minh phục hồi:** cả metric hiệu năng, hóa đơn, chất lượng, freshness và phiên dữ liệu consumer đang dùng.
10. **Ghi postmortem:** nguyên nhân, dấu hiệu phát hiện, thời gian phản hồi, test/alert cần bổ sung và ngày theo dõi lại.

### 11.2. Bảng hướng từ triệu chứng đến giả thuyết

| Triệu chứng | Giả thuyết đầu tiên | Bằng chứng phải tìm | Cẩn trọng |
| --- | --- | --- | --- |
| Runtime và shuffle cùng tăng | Join strategy thay đổi, skew hoặc cardinality nở | Physical plan, rows before/after join, max task time | Không quy chụp engine khi data distribution đã đổi |
| Bytes scanned tăng mạnh | Mất partition pruning, full refresh, `SELECT *` | Query plan, billable bytes, partition filters | Schema mới có thể làm data rộng hơn |
| Credits tăng nhưng runtime giảm | Dùng cluster/warehouse lớn hơn | Allocated hours, size/SKU, chargeback | Đánh đổi latency và chi phí có thể được phê duyệt |
| Job nhanh hơn nhưng output count thấp | Filter sai, bản ghi bị loại, lỗi partition | Reconciliation, completeness, source snapshots | Không coi là tối ưu thành công |
| P95 tăng, P50 không đổi | Skew, contention, retries hoặc input extreme | Per-task/run distribution, concurrency | Có thể là mùa cao điểm hoặc input drift |
| Streaming backlog tăng | Processing rate dưới arrival rate | Input/output rate, state size, watermark | Đổi engine không phải nguyên nhân duy nhất |
| Storage tăng dù row count ổn | File nhỏ, version retention, orphan hoặc thêm cột | Physical bytes, file count, snapshot references | Không xóa file cũ khi chưa kiểm tra references |
| Consumer dashboard chậm, ETL vẫn nhanh | Query plan/caching/schema phía mart | Consumer query history, materialization | Phải đo toàn sản phẩm, không riêng job ETL |

### 11.3. Phân biệt anomaly, regression và incident

- **Anomaly:** giá trị khác thường, chưa biết là lỗi hay xu hướng hợp lệ.
- **Regression:** có bằng chứng một thuộc tính xấu đi so với baseline/guardrail có ý nghĩa.
- **Incident:** đã hoặc có nguy cơ ảnh hưởng thực sự tới SLO, sản phẩm dữ liệu hoặc consumer theo mức độ được tổ chức định nghĩa.

Không phải anomaly nào cũng là incident; nhưng dữ liệu tài chính đã bị nhân đôi phải được xử lý như sự cố dù runtime và cost không đổi.

## 12. Thực hành tình huống

### Đề bài

Đội phụ trách pipeline `orders_daily` đang nâng Spark runtime. Pipeline nhận dữ liệu đơn hàng để tạo `silver.orders_daily`; dbt đọc kết quả và công bố `mart.daily_revenue`. Thời hạn publish là **07:00** mỗi ngày nghiệp vụ, theo múi giờ được hợp đồng dữ liệu định nghĩa.

Theo quan sát thực tế giả định:

- Baseline 20 run: input trung bình **400 GiB**, P50 runtime **24 phút**, P95 runtime **30 phút**, compute trung bình **8 credits/run**, shuffle trung bình **120 GiB/run**.
- Candidate 15 run: input trung bình **600 GiB**, P50 runtime **39 phút**, P95 runtime **55 phút**, compute trung bình **14 credits/run**, shuffle trung bình **360 GiB/run**.
- Chạy thử một snapshot **500 GiB** với resource profile tương đương: Spark cũ runtime **32 phút**, **10 credits**, shuffle **125 GiB**; Spark mới runtime **46 phút**, **15 credits**, shuffle **300 GiB**. Cả hai báo quality PASS, bytes scanned tương đương.
- Trong một ngày sau rollout, dashboard chỉ hiển thị **95.000** đơn trong khi bước đối soát nguồn kỳ vọng **100.000** đơn hợp lệ.
- Team muốn khắc phục bằng cách tăng gấp đôi executor và nâng ngưỡng runtime alert lên 90 phút.

**Câu hỏi:**

1. Vì sao không thể khẳng định engine mới chậm hơn **62,5%** chỉ từ P50 24 → 39 phút của hai nhóm khác input?
2. Tính thay đổi runtime, credits và shuffle trong cặp benchmark 500 GiB. Chỉ số nào gợi ý điều tra join/partition?
3. Cần bổ sung những metadata nào để khẳng định hai lần benchmark là phép so sánh công bằng?
4. Với 95.000/100.000 đơn hợp lệ, tỷ lệ thiếu là bao nhiêu? Có nên publish chỉ vì runtime vẫn nằm dưới ngưỡng 90 phút?
5. Nêu ít nhất **ba giả thuyết kỹ thuật** và cách kiểm chứng cho shuffle tăng.
6. Tăng gấp đôi executor có thể làm hóa đơn thay đổi như thế nào nếu runtime chỉ giảm 20%? Giả sử tính phí tuyến tính theo executor-hour và không có chi phí khác.
7. Đề xuất **ba guardrail** cho canary và một kế hoạch rollback/forward fix không tạo tác động trùng vào bảng mart.
8. Hãy nêu hai trường hợp chi phí tăng không nhất thiết là lỗi cần rollback ngay.

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. Input candidate trung bình tăng 50%, mùa vụ, skew, retry, cache và concurrency có thể khác; P50 và input trung bình cũng không liên kết trực tiếp từng run. Cần phân nhóm hoặc paired benchmark.
2. Runtime `(46-32)/32×100 = 43,75%`; credits `(15-10)/10×100 = 50%`; shuffle `(300-125)/125×100 = 140%`. Shuffle/input tăng mạnh là tín hiệu tìm join strategy, skew, partitioning và cardinality.
3. Cùng input/dimension snapshots, SQL/logic, code SHA (trừ thay đổi có chủ đích), schema, loại compute, tài nguyên, cache state, concurrency, dữ liệu đích và billing rule; chạy lặp nhiều lần.
4. Thiếu `5.000/100.000 = 5%`. **Không nên publish** khi completeness/reconciliation vi phạm hợp đồng. Nâng alert runtime không sửa dữ liệu sai.
5. Ví dụ: optimizer đổi broadcast join sang sort-merge (so plan); skew khóa join (so partition/task statistics); dữ liệu bị nhân dòng do dimension không duy nhất (so cardinality); AQE config thay đổi (so config và plan).
6. Nếu executor gấp đôi, runtime còn 80%, compute cost xấp xỉ `2 × 0,8 = 1,6` lần, tức tăng **60%**, trong mô hình tuyến tính. Cần đo thực tế nếu autoscaling/SKU khác.
7. Guardrails: completeness và unique keys; reconciliation tổng tiền; runtime/credit/scan theo paired cohort; freshness SLO. Dùng bảng shadow, quality gate, publish con trỏ/snapshot có kiểm soát và đối chiếu commit trước retry. Với stream còn phải xét state/checkpoint compatibility.
8. Ví dụ: input tăng mạnh vì có consumer mới mang giá trị thực; chạy thêm full validation bắt buộc vì thay đổi schema rủi ro cao; trả phí redundancy để đáp ứng SLO hoặc nâng cấp bảo mật theo quyết định đã phê duyệt.

</details>

## 13. Checklist vận hành trước và sau mỗi thay đổi

| Câu hỏi | Bằng chứng mong đợi |
| --- | --- |
| Có change ID, Git SHA, schema version, engine version và thời điểm phát hành? | Change record và deployment metadata |
| Có baseline đủ đại diện, lưu size cohort, số mẫu và SLO? | Baseline report với phân phối |
| Có input snapshot, dimension versions và tài nguyên để paired benchmark? | Run manifest và query/app IDs |
| Có tách data drift, workload drift và change effect? | Phân tích volume, skew, concurrency |
| Có runtime P50/P95, throughput, queue và publish lag? | Dashboard theo pipeline/cohort |
| Có scan, shuffle, spill, memory, vCPU-hours và billed cost? | Execution plan/event log/billing |
| Không cộng trùng compute và scan phí của cùng workload? | Billing attribution theo mô hình giá |
| Có guardrail schema, completeness, uniqueness, reconciliation? | Contract/quality test report |
| Có dữ liệu canary/shadow cách ly với bảng production? | Publish plan và quyền truy cập |
| Có xử lý streaming offset/checkpoint nếu đổi engine? | Test state migration/restart |
| Có ngưỡng cảnh báo tương đối, tuyệt đối và phân tầng workload? | Alert configuration và owner |
| Có liên kết run lineage từ input snapshot đến output commit? | Truy vết và đối soát đầy đủ |
| Có runbook khi cost/latency tăng hoặc chất lượng giảm? | Triage, dừng rollout, rollback/forward fix |
| Có so trước–sau theo cùng tiêu chí và ghi rõ hạn chế dữ liệu? | Experiment record và kết luận |
| Có theo dõi qua kỳ tải cao và consumer downstream? | Báo cáo hậu phát hành và SLO |

**Ghi nhớ:** Hồi quy sau thay đổi schema, dữ liệu hoặc engine cần được **đo trong ngữ cảnh tương đương**, không suy từ một đường biểu đồ tăng. Hãy lưu baseline, input snapshots, phiên bản code/engine, quality gates và billed resources; so theo cohort hoặc paired benchmark; điều tra execution plan, skew, scan và lineage khi có dấu hiệu xấu đi. Cải tiến chỉ thành công khi **dữ liệu đúng, công bố đúng hạn và tổng chi phí phù hợp**, kể cả sau khi workload và consumer thay đổi.

