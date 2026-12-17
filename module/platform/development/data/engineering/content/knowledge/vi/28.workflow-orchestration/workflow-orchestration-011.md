# Thiết kế điều phối giữa batch, streaming, dbt và Spark

## 1. Phối hợp các vòng đời, không chỉ nối các lệnh

Một pipeline có thể nhận dữ liệu liên tục, chuẩn hóa bằng Spark theo lô, xây mô hình SQL bằng dbt rồi công bố báo cáo. Bốn thành phần này không cùng khái niệm “chạy xong”:

```text
Streaming service:
  tiếp tục xử lý dữ liệu, thường không có một thời điểm success cuối cùng

Batch job:
  hoàn tất một phạm vi input hữu hạn

Spark application:
  compute runtime có job/query identity và trạng thái riêng

dbt invocation:
  thực thi tập resources được chọn trên một compute/adapter cụ thể

Orchestrator:
  quản lý dependencies, lịch, retry, admission và bằng chứng bàn giao
```

Spark có thể chạy batch lẫn streaming. dbt có thể dùng engine/adapter phù hợp để chạy transformations, nên chúng không phải bốn sản phẩm ở bốn lớp hoàn toàn tách nhau. Thiết kế phải nêu ai sở hữu transform nào, engine nào thực thi, bảng/snapshot nào là ranh giới.

Trong module **DATA_ENGINEERING**, kết quả mong muốn là một chuỗi thu thập, biến đổi, kiểm tra và công bố dữ liệu có thể tái lập, theo dõi nguồn gốc và phục hồi khi lỗi. “Lệnh spark-submit exit 0 rồi lệnh dbt exit 0” chưa đủ nếu cả hai đã đọc các phiên bản input khác nhau.

Bài dùng một tình huống học tập tự chứa, không phải dữ kiện của một hệ thống thật. Các chương trình/mẫu cấu hình chưa được thực thi khi soạn. Code Python thuần là mô hình contract, không mô phỏng scheduler hoặc chạy Spark/dbt.

## 2. Phân công trách nhiệm trước khi vẽ DAG

### 2.1. Một kiến trúc tham chiếu

```text
Nguồn journal
    │
    ▼
Streaming ingestion ─────────────── chạy dài hạn
    │ durable commits + progress evidence
    ▼
Bronze snapshots / source-position registry
    │
    ├─ readiness notification
    │
    ▼
Batch run theo interval và cut đã pin
    │
    ├─ Spark: chuẩn hóa, dedup, tạo silver generation
    │
    ├─ dbt: models SQL + tests được chọn trên silver đó
    │
    ├─ reconciliation/quality gate
    │
    ▼
Gold generation đã kiểm tra
    │
    ▼
Publication pointer/view ────────── dữ liệu consumer đang đọc
```

Các tên bronze/silver/gold chỉ mô tả vai trò trong ví dụ: journal đầu vào, tập orders chuẩn hóa và báo cáo tổng hợp. Không bắt mọi tổ chức dùng đúng tên hoặc đúng số tầng này.

Registry và snapshot semantics cần triển khai bằng storage/catalog/transaction phù hợp. Sơ đồ không tự tạo atomicity giữa nhiều hệ.

### 2.2. Trách nhiệm cụ thể

| Thành phần | Sở hữu | Không được suy từ trạng thái riêng |
|---|---|---|
| Streaming ingestion | Đọc nguồn, checkpoint/progress, sink commits, recovery service | Đang chạy không có nghĩa kỳ báo cáo đủ dữ liệu |
| Batch Spark | Input snapshot cụ thể, dedup/normalization, output silver | Job success không tự chứng minh business quality |
| dbt project | Model graph SQL, selection, tests/config trong invocation | Build pass không tự chứng minh nguồn không thiếu lịch sử |
| Quality/reconcile layer | Đối soát scope/count/lineage và policy readiness | Row count đúng không tự chứng minh mọi nội dung đúng |
| Orchestrator | Run request, dependencies, retries, resource admission, external tracking | Task success không tự làm remote side effects exactly-once |
| Publication layer | Generation được công nhận, version/cutover, stale writer handling | Files đã tồn tại không tự là output được consumer phép đọc |

Nếu Spark đã tạo gold metrics, không cho một nhánh dbt khác cùng ghi bảng gold đó mà không có ownership/version protocol. Nếu dbt tạo silver trên Spark engine, điều chỉnh boundary và identity theo triển khai; không nhân đôi cùng phép tính chỉ vì có hai tên công cụ.

### 2.3. Tách service lifecycle và data-run lifecycle

Streaming service có deployment/restart/health lifecycle. Daily batch có interval/generation lifecycle. Hai vòng đời liên hệ bằng committed data và progress evidence, không bằng “đợi stream kết thúc”.

Một daily DAG không nên khởi động thêm một streaming query dài hạn mỗi ngày rồi chờ success của nó mới chạy dbt. Nếu mỗi query không kết thúc, downstream mắc kẹt và nhiều queries có thể tranh checkpoint/sink.

Có thể dùng một controller/deployment workflow quản lý stream, và một workflow dữ liệu riêng chờ cut sẵn sàng. Nếu chọn ingestion hữu hạn theo lịch, phải gọi đúng kiểu bounded run và định nghĩa dữ liệu nó xử lý.

## 3. Tình huống học tập: hai cuts của cùng kỳ orders

### 3.1. Nhật ký nguồn đầy đủ

Giả sử một nguồn chỉ có **một partition p0**, bắt đầu ở position 100. Bảng dưới là toàn bộ journal của ví dụ theo thứ tự nguồn:

| offset | order_id | event_at UTC | amount |
|---:|---|---|---:|
| 100 | O1 | 2026-01-01T10:00:00Z | 30 |
| 101 | O2 | 2026-01-01T11:00:00Z | 40 |
| 102 | O3 | 2026-01-02T00:00:00Z | 50 |
| 103 | O4 | 2026-01-01T12:00:00Z | 20 |
| 104 | O2 | 2026-01-01T11:00:00Z | 40 |

Amount giữ nguyên đơn vị giá trị của tình huống, không tự gán loại tiền.

O2 ở offset 104 là duplicate cùng identity/payload. O4 xuất hiện ở source position sau O3 nhưng event time thuộc ngày trước; gọi là arrival muộn so với cut đầu. Bài không áp một policy window lateness để loại O4 khỏi bronze: ingestion giữ mọi journal rows hợp lệ của các positions.

Offset chỉ là vị trí nguồn giả lập. Không lấy các số này làm Spark batchId, Kafka timestamp, watermark hoặc table version.

### 3.2. Hai snapshots đã chốt

```text
C103:
  source range [100,103)
  next_offset = 103
  bronze_snapshot = bronze_s1
  rows = offsets100,101,102

C105:
  source range [100,105)
  next_offset = 105
  bronze_snapshot = bronze_s2
  rows = offsets100,101,102,103,104
```

`next_offset` là exclusive boundary của mô hình. C103 chứa ba source deliveries, không chứa offset 103. C105 chứa năm deliveries, kể cả duplicate.

Các snapshot bất biến phải thực sự đọc được đúng rows tương ứng. Không đủ ghi một record registry `next_offset=105` nếu sink chưa commit toàn phạm vi.

Trong production nhiều partitions, cut thường là vector theo topic/partition hoặc snapshot/change version của nguồn. Một số nguyên global như ví dụ không đại diện tự nhiên cho mọi connector.

### 3.3. Interval báo cáo

Batch muốn xử lý:

```text
dataset = orders_daily
interval = [2026-01-01T00:00:00Z, 2026-01-02T00:00:00Z)
Spark transform version = normalize_v1
dbt project/model version = daily_v1
required reference snapshot = ref_v1 nếu model cần reference data
```

Ví dụ tính tổng không dùng dimension/reference join; field ref_v1 chỉ cần khi mở rộng model có dependency đó. Không tự dựng thêm bảng để tính các con số trong bài.

O3 đúng cuối interval nên không vào báo cáo ngày 01. Cùng cut có thể chứa dữ liệu thuộc nhiều ngày; nguồn đã tiến tới ngày 02 không có nghĩa ngày 01 đã hoàn toàn không còn arrivals muộn.

### 3.4. Hai generation cho cùng interval

| Run | Input đã pin | Silver unique trong interval | Gold kỳ vọng |
|---|---|---|---:|
| g1 | bronze_s1 / C103 | O1=30, O2=40 | 70 |
| g2 | bronze_s2 / C105 | O1=30, O2=40, O4=20 | 90 |

Mỗi gold row còn có order_count: g1=2, g2=3.

Ở C105, raw amount toàn journal là180; loại duplicate 40 còn 140; unique gồm ngày 01=90 và ngày 02=50. Không cộng tất cả 180 vào báo cáo ngày 01.

g2 thay giá trị công bố của cùng interval từ 70 thành 90 nếu được quality/cutover chấp nhận. Không append một khoản tổng90 rồi SUM với70 thành160.

### 3.5. Biết cut đã xử lý khác biết ngày đã đầy đủ

C103 chứng minh hệ đã chốt snapshot với source positions [100,103), nếu commit evidence hợp lệ. Nó không chứng minh không còn O4 trong tương lai.

Muốn nói “đầy đủ nghiệp vụ cho ngày 01”, cần một contract khác: upstream close signal, reconciliation totals, độ trễ được chấp nhận cùng correction policy, hoặc bằng chứng domain phù hợp.

Trong ví dụ, g1/g2 là kết quả **as of một cut**. Không gọi g1 sai phép tính chỉ vì g2 biết thêm 20; cũng không gọi g2 final forever nếu nguồn vẫn có thể bổ sung.

## 4. Readiness contract: khi nào downstream được chạy?

### 4.1. Bốn thuộc tính độc lập

| Thuộc tính | Câu hỏi kiểm tra |
|---|---|
| Liveness | Stream/process có sống và heartbeat không? |
| Progress | Đã đi qua source positions nào? |
| Durability/readability | Output của cut đó đã commit và reader có đọc đúng snapshot không? |
| Quality/completeness policy | Dữ liệu có đạt checks và scope đủ cho mục tiêu công bố không? |

Một stream khỏe có thể lag nhiều giờ. Một stream đã dừng có thể vẫn để lại snapshot hợp lệ cho batch. Một table vừa update có thể thiếu dữ liệu ngày trước.

Freshness dựa trên timestamp mới nhất không tự chứng minh đủ tất cả partitions/events. O3 có event time ngày 02 xuất hiện trước O4 của ngày 01 ngay trong fixture.

### 4.2. Readiness record minh họa

```json
{
  "contract_version": 1,
  "dataset": "orders_bronze",
  "source_partition": "p0",
  "source_start": 100,
  "next_offset": 103,
  "snapshot_id": "bronze_s1",
  "status": "COMMITTED",
  "schema_version": 1,
  "query_deployment": "ingest_v1",
  "commit_evidence_id": "commit_c103"
}
```

Đây là metadata do hệ thống bài thiết kế, không là JSON native tự có trong mọi Spark query. Cần adapter lấy source/sink evidence và ghi record đúng.

Batch request pin record này cùng interval, code versions và output generation. Nếu stream tiếp tục tới C105 sau đó, retry g1 vẫn đọc bronze_s1 chứ không tự nâng input lên bronze_s2.

### 4.3. Readiness predicate có thể đánh giá lại

Một predicate phù hợp với ví dụ:

```text
đúng dataset/source partition
AND cut có status COMMITTED
AND next_offset >= required progress
AND snapshot được chọn có identity chính xác
AND snapshot readable với schema được hỗ trợ
AND commit evidence khớp progress của snapshot
AND checks/gates cần trước transform đạt
```

`next_offset>=required` là điều kiện tiến độ, không là phép đọc “mọi thứ mới nhất”. Sau khi chọn snapshot đáp ứng, pin identity và dùng nó cho run. Nếu cần một cut chính xác, enforce exact boundary; snapshot mới hơn chỉ dùng khi contract cho phép và request được chốt tương ứng.

Multi-source join cần pin mọi input snapshots/reference versions cùng consistency policy. “Mỗi bảng đã có một update” chưa chứng minh chúng cùng business period hoặc cùng hiệu lực dimension.

### 4.4. Notification chỉ đánh thức workflow

Một event “bronze updated” giúp workflow biết nên đánh giá readiness. Nó không tự mang bằng chứng đủ của mọi điều kiện trên.

Notification có thể trùng, đến lệch thứ tự hoặc bị lỡ. Consumer cần idempotency theo cut/logical operation, kiểm tra registry và có reconciliation/polling để bắt missed work.

Không yêu cầu event bus cung cấp exactly-once end-to-end chỉ để pipeline không trùng. Idempotent scheduling/publication và durable registry mới là một phần của giải pháp.

### 4.5. Không dùng sleep cố định thay dependency

```text
00:10 chạy batch
sleep5 phút
chạy dbt
```

Lịch này không chứng minh Spark đã commit output. Hôm nhanh thì chờ vô ích; hôm chậm thì dbt đọc dữ liệu chưa ready.

Wait/sensor phải kiểm tra output cụ thể với timeout/deadline, không chờ process chung chung. Nếu chưa sẵn sàng khi hết budget, ghi run blocked/failed theo policy và giữ nguyên publication đang tốt; không tự công bố empty report.


## 5. Chọn ranh giới streaming → batch

### 5.1. Phương án A: stream chạy dài hạn, batch đọc snapshot

Đây là kiến trúc tham chiếu của tình huống:

```text
service ingest_v1 tiếp tục ghi bronze
    → cut C103 commit thành bronze_s1
    → registry/notification
    → g1 pin bronze_s1
    → stream tiếp tục tới bronze_s2
    → g1 vẫn đọc bronze_s1
```

Batch không cần dừng stream để đọc một snapshot bất biến nếu storage/reader hỗ trợ ranh giới đó. Nếu storage không có snapshot isolation, cần materialize input generation hoặc cơ chế consistency khác trước khi hứa input ổn định.

Orchestrator điều khiển bounded work downstream. Stream deployment có controller/health/restart policy riêng, cùng external identity và checkpoint ownership rõ.

### 5.2. Phương án B: ingestion hữu hạn theo lịch

Có thể chọn mỗi run xử lý phần nguồn đang sẵn có rồi kết thúc. Trong phạm vi **Spark 3.5.7**, AvailableNow là trigger hữu hạn có thể xử lý dữ liệu available qua nhiều micro-batches rồi dừng; khác với query processing-time chạy tiếp. [DataStreamWriter.trigger](https://spark.apache.org/docs/3.5.7/api/python/reference/pyspark.ss/api/pyspark.sql.streaming.DataStreamWriter.trigger.html).

Mẫu sau là fragment, cần `parsed_stream`, sink adapter và checkpoint scope do dự án triển khai:

```python
query = (
    parsed_stream.writeStream
    .option("checkpointLocation", checkpoint_uri)
    .foreachBatch(write_bronze_batch)
    .trigger(availableNow=True)
    .start()
)
query.awaitTermination()
```

“Available” không tự là “đã đủ ngày 01 theo nghiệp vụ”. Nó chốt phạm vi xử lý theo nguồn/query ở lần chạy; input vẫn có thể thêm O4 sau đó. Sau termination thành công, vẫn cần output commit/snapshot reference và quality gate.

Không cùng lúc cho hai applications ghi/khôi phục cùng checkpoint mà không có ownership protocol. Bounded ingestion runs cũng cần admission tránh overlap ngoài ý muốn.

### 5.3. Processing-time query không có success sau mỗi chu kỳ lịch

Ví dụ fragment khác:

```python
query = (
    parsed_stream.writeStream
    .option("checkpointLocation", checkpoint_uri)
    .foreachBatch(write_bronze_batch)
    .trigger(processingTime="30 seconds")
    .start()
)
query.awaitTermination()
```

Trigger 30 giây là cơ chế chạy micro-batches của engine, không phải một daily DAG task hoàn tất sau 30 giây. `awaitTermination` chờ query kết thúc hoặc lỗi, không chứng minh một interval dữ liệu đã xong. [API awaitTermination](https://spark.apache.org/docs/3.5.7/api/python/reference/pyspark.ss/api/pyspark.sql.streaming.StreamingQuery.awaitTermination.html).

“Service streaming chạy lâu dài” ở bài không đồng nghĩa lựa chọn Spark experimental Continuous Processing mode. Ví dụ dùng micro-batch processing-time; không thay nó bằng `continuous=...` mà giữ nguyên mọi assumptions về sink/operators.

### 5.4. Checkpoint và sink commit phải được đối chiếu

Checkpoint phục vụ khôi phục query/state/progress theo engine. Snapshot/commit evidence phục vụ consumer đọc đúng output. Một checkpoint path không là input dataset reference để dbt đọc.

Nếu dùng custom `foreachBatch`, API cấp batch data cùng batch ID; side effects của writer cần replay-safe. Không lấy batch ID đơn lẻ làm identity toàn cục qua mọi queries/checkpoints. [API foreachBatch 3.5.7](https://spark.apache.org/docs/3.5.7/api/python/reference/pyspark.ss/api/pyspark.sql.streaming.DataStreamWriter.foreachBatch.html).

Spark mô tả foreachBatch mặc định có at-least-once write guarantees; idempotency/dedup cần được writer thực hiện phù hợp. Ghi bronze rồi ghi registry bằng hai thao tác độc lập tạo crash gap cần transaction hoặc reconciliation, không tự thành exactly-once vì callback đã return. [Structured Streaming: foreachBatch](https://spark.apache.org/docs/3.5.7/structured-streaming-programming-guide.html#using-foreach-and-foreachbatch).

Protocol ghi phải xác định:

```text
query/checkpoint identity + source range + sink commit identity
    → duplicate callback trả lại/nhận diện commit đã có
    → registry phản ánh đúng output đã commit
    → event notification có thể phát lại mà không tạo batch g1 thứ hai
```

Nếu sink có transactional connector, dùng semantics được connector/storage bảo đảm. Nếu không, thiết kế durable commit ledger và reconcile, không hứa atomicity chỉ từ pseudocode.

### 5.5. Query progress là tín hiệu quan sát

`lastProgress` cho thông tin tiến độ của query, hữu ích để theo dõi lag/batches. Nó không thay mọi sink transaction/registry checks của ứng dụng. [API lastProgress](https://spark.apache.org/docs/3.5.7/api/python/reference/pyspark.ss/api/pyspark.sql.streaming.StreamingQuery.lastProgress.html).

Adapter cần hiểu cấu trúc source offsets của connector, phân biệt read/processed/committed semantics và mapping sang snapshot. Không parse một max timestamp rồi gọi đó là source-position cut.

Nếu bronze giữ nguyên raw deliveries nhưng silver dedup, source delivery count và unique count phải ghi ở grains khác nhau. C105 có 5 deliveries nhưng chỉ 4 unique IDs trên toàn snapshot.

## 6. Ranh giới Spark → dbt

### 6.1. Spark tạo một output generation có thể đọc

Bounded Spark request cho g1 cần chốt:

```json
{
  "operation": "normalize_orders",
  "interval_start": "2026-01-01T00:00:00Z",
  "interval_end": "2026-01-02T00:00:00Z",
  "input_snapshot": "bronze_s1",
  "source_cut": {"p0": 103},
  "schema_version": 1,
  "transform_version": "normalize_v1",
  "output_generation": "g1"
}
```

Consumer không nhận DataFrame qua orchestrator. Spark đọc data storage trực tiếp bằng identity/connection của application rồi trả metadata nhỏ: external job ID, status, silver artifact/snapshot identity và output stats/report references.

Trong ví dụ, Spark sở hữu dedup order_id và conflict detection. Cùng ID/cùng payload bị suppress; cùng ID/khác payload cần policy correction/version riêng, không tự chọn row cuối. Sau dedup, filter interval theo event_at nửa mở.

Nếu hệ thật dùng CDC updates/deletes, phải xác định operation type/version ordering/tombstone semantics. Dedup cùng ID không đủ thay change application.

### 6.2. Model graph của dbt là graph bên trong bounded step

dbt build thực thi resources được chọn theo graph và tạo artifacts; tests/selection quyết định node nào được chạy hoặc bị chặn. [dbt build command](https://docs.getdbt.com/reference/commands/build).

Orchestrator vẫn cần dependencies bên ngoài dbt: readiness của bronze, Spark application, input version và publication. Không yêu cầu dbt graph tự quản lý deployment service streaming.

Có thể tổ chức theo hai mức:

```text
Orchestrator:
  wait cut → Spark normalize → dbt selected graph → publication gate

dbt:
  staging/ref của silver generation
       → model daily_orders
       → tests của model/dependencies được chọn
```

Không chạy một invocation dbt trên bảng đang được Spark overwrite. Chờ silver generation commit rồi pin đúng relation/snapshot.

### 6.3. Tham số dbt không tự pin dữ liệu

Một command minh họa, không là project chạy độc lập:

```text
dbt build --select tag:daily_orders --vars '{"input_generation":"g1","input_snapshot":"silver_g1","interval_start":"2026-01-01T00:00:00Z","interval_end":"2026-01-02T00:00:00Z","output_generation":"g1"}'
```

Project phải **thực sự dùng** variables để đọc relation/snapshot đúng và lọc interval. Truyền input_snapshot trong CLI nhưng SQL vẫn `SELECT * FROM silver_latest` là sai contract.

Pin dbt engine/core, adapter và project revision theo deployment. Command minh họa không cam kết mọi adapter có cùng table snapshot syntax hoặc atomic swap. Không dùng một macro tự đặt như `read_snapshot` rồi giả nó là built-in.

Logic model có thể được diễn đạt bằng SQL khái niệm:

```sql
-- relation này phải do adapter resolve/authorize thành silver của g1.
-- Cú pháp timestamp/identifier tùy warehouse và project.
select
    report_date,
    count(*) as order_count,
    sum(amount) as amount_total
from resolved_silver_generation
where event_at >= interval_start
  and event_at < interval_end
group by report_date
```

Đây không là SQL copy chạy ngay: `resolved_silver_generation` và interval values là các tham chiếu đã được project resolve/bind. Không string-concatenate runtime input tùy ý vào identifiers hoặc SQL.

### 6.4. Quality gate phải nói về đúng artifact và đúng selection

Một invocation exit0 chưa đủ nếu select sai models/tests hoặc tests được cấu hình warn nhưng policy yêu cầu error. Gate cần xác nhận:

- Project/adapter/code version đã pin.
- Selection đúng tập resources cần thiết.
- Required models được tạo ở generation mong đợi.
- Required tests đã chạy, không bị skip/missing.
- Severity/thresholds đạt publication policy.
- Output lineage trỏ đúng silver artifact/interval/cut của run.

`run_results.json` chứa timing/status của nodes trong invocation; cần lưu cùng manifest/project metadata và run identity, không ghi đè evidence của run trước. [dbt run results artifact](https://docs.getdbt.com/reference/artifacts/run-results-json).

Không nhét toàn bộ artifacts vào XCom nếu lớn; lưu ngoài và truyền references. “Passed” của g1 không là quality evidence cho g2.

### 6.5. Freshness không thay reconciliation

Một source có loaded timestamp rất mới vẫn có thể thiếu O4. Freshness checks giúp đánh giá độ mới theo cấu hình, còn completeness cho ngày 01 cần contract domain hoặc đối soát nguồn.

Trong ví dụ:

```text
C103 đã có O3 của ngày02
    ≠ mọi orders ngày01 đã đến
    ≠ gold70 là final forever
```

Một test sum/count của g1 có thể pass vì nó đúng với bronze_s1. Nó không chứng minh source history đã đóng. Publication metadata nên ghi as-of cut và correction policy để người dùng hiểu phạm vi kết quả.

## 7. DAG hữu hạn quanh một input cut

### 7.1. Các bước có thể quan sát

```text
resolve_run_request
    → wait_for_committed_cut
    → pin_input_snapshot
    → submit_or_find_spark_job
    → wait_for_spark_completion
    → verify_silver_commit
    → run_dbt_selected_graph
    → evaluate_required_evidence
    → reconcile_totals_and_lineage
    → publish_generation
    → record_publication_event
```

Không nhất thiết mỗi bước là một scheduler task. Chọn boundaries theo khả năng retry/commit/đo lường. Submit và wait có thể do một operator provider hỗ trợ; tên bước ở sơ đồ là trách nhiệm, không là API bắt buộc.

Readiness wait cần bounded deadline. Wait external Spark job cần giữ job identity. dbt invocation cần output/artifact paths riêng. Publish cần atomic version/cutover semantics của hệ đích.

### 7.2. Wait hiệu quả nhưng vẫn giữ accounting

Trong Airflow 2.10.5, deferrable operator có thể nhường worker khi chờ và dùng triggerer để resume; pool slots của deferred tasks có cấu hình riêng. [Deferrable operators](https://airflow.apache.org/docs/apache-airflow/2.10.5/authoring-and-scheduling/deferring.html).

Điều đó giảm worker idle, nhưng remote Spark job vẫn có thể chiếm cluster. Không giải phóng mọi remote-job quota chỉ vì task không giữ worker slot.

Một sensor chỉ chờ “job status success” vẫn cần verify output commit/identity. Một sensor chỉ chờ bảng tồn tại có thể thấy output cũ của run trước.

### 7.3. Airflow Dataset event là scheduling signal

Airflow 2.10.5 Dataset là logical data dependency; task success với outlet có thể đánh dấu update và schedule consumer. Airflow không tự kiểm tra nội dung URI đó là đúng snapshot/đủ kỳ báo cáo. [Data-aware scheduling](https://airflow.apache.org/docs/apache-airflow/2.10.5/authoring-and-scheduling/datasets.html).

Một thiết kế hợp lý:

```text
producer publish cut
    → emit orders_bronze update với cut reference nhỏ
    → consumer được đánh thức
    → consumer validate registry/scope/quality và dedup logical run
```

Không phát một event cho mọi row hoặc gọi event đó là watermark. Nếu nhiều inputs cập nhật, phải kiểm tra chúng phù hợp interval/version; scheduling condition không tự cung cấp một consistent join snapshot.

Metadata event không chứa credentials hoặc dataset bulk. URI/extra fields còn có access/retention policy của orchestrator.

### 7.4. Contract của run là metadata nhỏ

Có thể bàn giao:

```text
run/operation key
interval
input snapshot references
source cut vector
schema/project/code versions
output generation + publication revision
external job/invocation IDs
quality/report artifact references
```

Datasets ở data storage/compute engine. Orchestrator không tải bronze rows về chỉ để đưa vào Spark, rồi tải silver về để đưa vào dbt.

Việc tách metadata giúp retries và lineage, nhưng vẫn cần storage permissions, immutable/versioned references và retention đủ cho mọi consumers.


## 8. Lab contract bằng Python thuần

### 8.1. Model làm gì?

Code dưới dùng journal năm deliveries đã cho, snapshots và dictionaries trong bộ nhớ. Nó mô phỏng contract điều phối:

- Chỉ nhận cut COMMITTED có source range khớp snapshot.
- Pin input cho g1/g2.
- Submit-or-find theo operation key, không tạo job mới khi retry cùng request.
- Mô phỏng Spark normalization bằng Python.
- Mô phỏng phép tổng hợp SQL và quality evidence bằng Python.
- Publication có revision và từ chối evidence sai artifact/stale revision.

**Không có Spark application, dbt invocation, Airflow DAG hoặc object storage thật được chạy trong lab này.** Tên các hàm mô tả vai trò để kiểm tra contract; chúng không là adapters production.

### 8.2. Code tự chứa

```python
import copy
import hashlib
import json
from dataclasses import dataclass
from datetime import datetime


def encoded(value):
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")


def fingerprint(value):
    return hashlib.sha256(encoded(value)).hexdigest()


def instant(text):
    return datetime.fromisoformat(text.replace("Z", "+00:00"))


@dataclass(frozen=True)
class Event:
    offset: int
    order_id: str
    event_at: str
    amount: int


@dataclass(frozen=True)
class Cut:
    snapshot_id: str
    next_offset: int
    status: str
    commit_evidence_id: str


JOURNAL = (
    Event(100, "O1", "2026-01-01T10:00:00Z", 30),
    Event(101, "O2", "2026-01-01T11:00:00Z", 40),
    Event(102, "O3", "2026-01-02T00:00:00Z", 50),
    Event(103, "O4", "2026-01-01T12:00:00Z", 20),
    Event(104, "O2", "2026-01-01T11:00:00Z", 40),
)

SNAPSHOTS = {
    "bronze_s1": tuple(row for row in JOURNAL if row.offset < 103),
    "bronze_s2": tuple(row for row in JOURNAL if row.offset < 105),
}

INTERVAL = {
    "start": "2026-01-01T00:00:00Z",
    "end": "2026-01-02T00:00:00Z",
}

ARTIFACTS = {}
JOBS = {}
JOBS_BY_OPERATION = {}
CURRENT = {}


def pin_request(cut, generation, revision, required_next):
    if cut.status != "COMMITTED":
        raise ValueError("Cut is not committed")
    if not cut.commit_evidence_id:
        raise ValueError("Missing commit evidence")
    if cut.next_offset < required_next:
        raise ValueError("Insufficient source progress")
    if cut.snapshot_id not in SNAPSHOTS:
        raise ValueError("Unknown snapshot")
    rows = SNAPSHOTS[cut.snapshot_id]

    # Một partition liên tục trong fixture, không phải luật mọi connector.
    actual_offsets = tuple(row.offset for row in rows)
    if actual_offsets != tuple(range(100, cut.next_offset)):
        raise ValueError("Progress/snapshot mismatch")

    return {
        "dataset": "orders_daily",
        "interval": copy.deepcopy(INTERVAL),
        "input_snapshot": cut.snapshot_id,
        "source_cut": {"p0": cut.next_offset},
        "commit_evidence_id": cut.commit_evidence_id,
        "generation": generation,
        "publication_revision": revision,
        "schema_version": 1,
        "spark_code": "normalize_v1",
        "dbt_project": "daily_v1",
    }


def make_artifact(kind, request, lineage, data, code):
    payload = {
        "kind": kind,
        "dataset": request["dataset"],
        "generation": request["generation"],
        "interval": copy.deepcopy(request["interval"]),
        "schema_version": 1,
        "code": code,
        "lineage": copy.deepcopy(lineage),
        "data": copy.deepcopy(data),
    }
    artifact_id = "sha256:" + fingerprint(payload)
    ARTIFACTS[artifact_id] = copy.deepcopy(payload)

    ref = {
        "artifact_id": artifact_id,
        "kind": kind,
        "generation": request["generation"],
        "interval": copy.deepcopy(request["interval"]),
    }
    # Budget do lab đặt; không là limit của sản phẩm.
    if len(encoded(ref)) > 2048:
        raise ValueError("Reference exceeds lab budget")
    return ref


def resolve(ref, expected_kind):
    artifact = ARTIFACTS[ref["artifact_id"]]
    if "sha256:" + fingerprint(artifact) != ref["artifact_id"]:
        raise ValueError("Artifact integrity mismatch")
    for field in ("kind", "generation", "interval"):
        if artifact[field] != ref[field]:
            raise ValueError("Artifact reference mismatch")
    if artifact["kind"] != expected_kind:
        raise ValueError("Unexpected artifact kind")
    return artifact


def submit_or_find(request):
    # Stable key trong model; attempt ID không nằm trong request.
    key = fingerprint(request)
    if key in JOBS_BY_OPERATION:
        return JOBS_BY_OPERATION[key]

    job_id = f"job-{len(JOBS) + 1}"
    JOBS[job_id] = {
        "operation_key": key,
        "request": copy.deepcopy(request),
        "status": "RUNNING",
        "output_ref": None,
    }
    JOBS_BY_OPERATION[key] = job_id
    return job_id


def complete_spark_in_model(job_id):
    job = JOBS[job_id]
    if job["status"] == "SUCCESS":
        return copy.deepcopy(job["output_ref"])
    if job["status"] != "RUNNING":
        raise ValueError("Unexpected job state")

    request = job["request"]
    raw = SNAPSHOTS[request["input_snapshot"]]
    seen = {}
    duplicate_ids = []

    for event in raw:
        payload = (event.event_at, event.amount)
        if event.order_id in seen:
            if seen[event.order_id] != payload:
                raise ValueError("Conflicting order identity")
            duplicate_ids.append(event.order_id)
        else:
            seen[event.order_id] = payload

    start = instant(request["interval"]["start"])
    end = instant(request["interval"]["end"])
    selected = [
        {
            "order_id": order_id,
            "event_at": event_at,
            "amount": amount,
        }
        for order_id, (event_at, amount) in sorted(seen.items())
        if start <= instant(event_at) < end
    ]

    lineage = {
        "input_snapshot": request["input_snapshot"],
        "source_cut": request["source_cut"],
        "commit_evidence_id": request["commit_evidence_id"],
        "raw_delivery_count": len(raw),
        "unique_count_all_dates": len(seen),
        "duplicate_ids": duplicate_ids,
    }
    ref = make_artifact(
        "silver",
        request,
        lineage,
        selected,
        request["spark_code"],
    )
    job["status"] = "SUCCESS"
    job["output_ref"] = copy.deepcopy(ref)
    return ref


def build_dbt_logic_in_model(request, silver_ref):
    silver = resolve(silver_ref, "silver")
    if (
        silver["generation"] != request["generation"]
        or silver["interval"] != request["interval"]
        or silver["lineage"]["input_snapshot"]
        != request["input_snapshot"]
        or silver["lineage"]["source_cut"] != request["source_cut"]
    ):
        raise ValueError("Silver does not match pinned request")

    rows = silver["data"]
    gold_data = {
        "report_date": "2026-01-01",
        "order_count": len(rows),
        "amount_total": sum(row["amount"] for row in rows),
    }
    gold_ref = make_artifact(
        "gold",
        request,
        {
            "input_snapshot": request["input_snapshot"],
            "source_cut": request["source_cut"],
            "silver_artifact_id": silver_ref["artifact_id"],
        },
        gold_data,
        request["dbt_project"],
    )

    gold = resolve(gold_ref, "gold")
    checks = {
        "model_built": True,
        "unique_order_ids": (
            len({row["order_id"] for row in rows}) == len(rows)
        ),
        "reconciled_gold": (
            gold["data"]["order_count"] == len(rows)
            and gold["data"]["amount_total"]
            == sum(row["amount"] for row in rows)
        ),
    }
    evidence = {
        "project": request["dbt_project"],
        "selection": "daily_orders_required",
        "silver_artifact_id": silver_ref["artifact_id"],
        "gold_artifact_id": gold_ref["artifact_id"],
        "checks": checks,
        "status": "PASSED" if all(checks.values()) else "FAILED",
    }
    return gold_ref, evidence


def publish(request, gold_ref, evidence):
    gold = resolve(gold_ref, "gold")
    required_checks = {
        "model_built", "unique_order_ids", "reconciled_gold",
    }
    if (
        evidence["status"] != "PASSED"
        or evidence["project"] != request["dbt_project"]
        or evidence["selection"] != "daily_orders_required"
        or set(evidence["checks"]) != required_checks
        or not all(
            value is True for value in evidence["checks"].values()
        )
        or evidence["gold_artifact_id"] != gold_ref["artifact_id"]
        or evidence["silver_artifact_id"]
        != gold["lineage"]["silver_artifact_id"]
    ):
        raise ValueError("Quality evidence mismatch")

    if (
        gold["generation"] != request["generation"]
        or gold["interval"] != request["interval"]
        or gold["lineage"]["input_snapshot"]
        != request["input_snapshot"]
        or gold["lineage"]["source_cut"] != request["source_cut"]
        or gold["code"] != request["dbt_project"]
    ):
        raise ValueError("Gold lineage mismatch")

    key = (
        request["dataset"],
        request["interval"]["start"],
        request["interval"]["end"],
    )
    incoming = {
        "revision": request["publication_revision"],
        "generation": request["generation"],
        "artifact_id": gold_ref["artifact_id"],
        "data": copy.deepcopy(gold["data"]),
    }
    old = CURRENT.get(key)
    if old is not None:
        if incoming["revision"] < old["revision"]:
            return "STALE_IGNORED"
        if incoming["revision"] == old["revision"]:
            if incoming != old:
                raise ValueError("Publication revision conflict")
            return "ALREADY_PUBLISHED"

    CURRENT[key] = incoming
    return "PUBLISHED"


def must_reject(label, action):
    try:
        action()
    except ValueError:
        print("REJECTED", label)
    else:
        raise AssertionError(f"Unexpected acceptance: {label}")


if __name__ == "__main__":
    c103 = Cut("bronze_s1", 103, "COMMITTED", "commit_c103")
    c105_staged = Cut("bronze_s2", 105, "STAGED", "commit_c105")

    must_reject(
        "uncommitted-cut",
        lambda: pin_request(c105_staged, "g2", 2, 105),
    )
    must_reject(
        "snapshot-progress-mismatch",
        lambda: pin_request(
            Cut("bronze_s1", 105, "COMMITTED", "bad-evidence"),
            "g2", 2, 105,
        ),
    )

    request1 = pin_request(c103, "g1", 1, 103)
    job1 = submit_or_find(request1)

    # Stream tiếp tục, nhưng request1 không đổi.
    c105 = Cut("bronze_s2", 105, "COMMITTED", "commit_c105")
    request2 = pin_request(c105, "g2", 2, 105)
    assert request1["input_snapshot"] == "bronze_s1"

    silver1 = complete_spark_in_model(job1)

    # Giả lập worker mất phản hồi sau remote completion.
    assert submit_or_find(request1) == job1
    assert len(JOBS) == 1
    assert complete_spark_in_model(job1) == silver1

    gold1, evidence1 = build_dbt_logic_in_model(request1, silver1)
    assert resolve(gold1, "gold")["data"] == {
        "report_date": "2026-01-01",
        "order_count": 2,
        "amount_total": 70,
    }
    assert publish(request1, gold1, evidence1) == "PUBLISHED"
    assert (
        publish(request1, gold1, evidence1)
        == "ALREADY_PUBLISHED"
    )

    job2 = submit_or_find(request2)
    silver2 = complete_spark_in_model(job2)
    assert len(JOBS) == 2
    assert resolve(silver2, "silver")["lineage"][
        "duplicate_ids"
    ] == ["O2"]
    gold2, evidence2 = build_dbt_logic_in_model(request2, silver2)
    assert resolve(gold2, "gold")["data"] == {
        "report_date": "2026-01-01",
        "order_count": 3,
        "amount_total": 90,
    }

    must_reject(
        "old-quality-report",
        lambda: publish(request2, gold2, evidence1),
    )
    assert publish(request2, gold2, evidence2) == "PUBLISHED"
    assert publish(request1, gold1, evidence1) == "STALE_IGNORED"

    assert len(CURRENT) == 1
    current = next(iter(CURRENT.values()))
    assert current["generation"] == "g2"
    assert current["data"]["amount_total"] == 90
    assert current["data"]["amount_total"] != 70 + 90

    print("JOB_COUNT", len(JOBS))
    print("CURRENT", current)
```

### 8.3. Đọc bằng chứng của mô hình

Kết quả kỳ vọng:

| Quan sát | Ý nghĩa |
|---|---|
| STAGED cut bị từ chối | Snapshot bytes có thể tồn tại nhưng chưa sẵn sàng |
| bronze_s1 gắn next_offset 105 bị từ chối | Progress không khớp snapshot thật |
| Retry request1 vẫn job1 | Không tạo remote job thứ hai cho cùng operation |
| g1 vẫn 70 sau khi C105 tồn tại | Input pin không chạy theo latest |
| Silver g2 ghi duplicate O2 | Delivery và unique event không bị lẫn |
| Quality evidence g1 bị từ chối cho g2 | Gate nói về đúng artifacts |
| Current cuối g2 = 90 | Replacement/cutover, không SUM history 160 |
| g1 đến lại không kéo current về 70 | Stale publication bị chặn |

Code dùng dict assignment tuần tự, không có transaction hoặc concurrency thật. Publication revisions1/2 do control plane của model cấp; production cần durable authority/ownership cho revision, không để mỗi worker tự tăng để đè kết quả.

### 8.4. Những giới hạn cần giữ rõ

Code gắn nhãn `build_dbt_logic_in_model` vì phép tổng hợp đang chạy bằng Python, không là dbt SQL. Tests trong model chứng minh consistency của contract nhỏ, không xác minh project dbt, Spark planner, connector, checkpoint hoặc storage transactions.

Snapshots là tuples trong bộ nhớ và chỉ có một partition. Commit evidence ID trong model là metadata giả lập; production phải validate evidence thật, không tin một string tùy ý.

Với dataset lớn, rows ở storage/compute engine, không nằm trong orchestrator dictionaries. Lab chỉ truyền ref giữa các hàm để dễ theo dõi; interfaces production cần authorization, retention, schema compatibility và bounded metadata.


## 9. Phục hồi khi một thành phần lỗi

### 9.1. Retry unit phải theo ranh giới commit

| Nơi lỗi | Bằng chứng cần tìm | Cách tiếp tục phù hợp |
|---|---|---|
| Stream đọc/ghi bronze | Query/checkpoint identity, source range, sink commit | Restart/reconcile theo query ownership |
| Cut registry chưa đồng bộ | Sink commit thật và registry record | Reconcile record, không phát ready giả |
| Spark submit mất phản hồi | Operation key, external application ID/correlation | Find/reattach trước khi submit thêm |
| Spark đã commit silver, task wrapper chết | Output identity/generation và job status | Trả ref đã có sau xác minh |
| dbt invocation lỗi một phần | Run artifacts, selected node states, output generations | Rerun/repair phần có contract an toàn |
| Quality gate fail | Artifact IDs, failed checks, input snapshot | Giữ output chưa publish; sửa nguyên nhân |
| Publish thành công nhưng ACK mất | Publication ledger/revision/current pointer | Nhận diện commit đã có, retry no-op |
| Notification mất | Registry các cuts chưa được xử lý | Reconciliation scheduler bù việc |

Không retry toàn chuỗi bằng cách reset checkpoint, xóa mọi bảng và chạy lại. Mỗi bước cần biết tác động nào đã hoàn tất và identity nào phải giữ.

### 9.2. Timeout của wrapper không hủy remote compute

Orchestrator task timeout có thể dừng caller trong khi Spark application hoặc dbt service job vẫn đang chạy. Nếu retry tạo thêm job, hai writers có thể cùng ghi output generation.

Cần durable external job ID/submission key, status lookup và cancellation/reattach contract. Nếu job chưa dừng, resource accounting phải còn phản ánh nó. “Task failed” và “remote job failed” là hai states khác nhau.

Một SDK submit retry cũng cần idempotency theo API của execution service. String operation_key trong request không tự làm service chống duplicate nếu service không dùng/enforce nó.

### 9.3. Retry dbt không tự là transaction toàn project

Một invocation có thể tạo một số models trước khi lỗi ở model/test sau. Không mặc nhiên có một transaction duy nhất bao trùm mọi model trên mọi adapter.

Cách giảm rủi ro là ghi vào generation/schema tách biệt, kiểm tra required evidence rồi mới cutover consumer. Model incremental, hooks, snapshots và downstream side effects cần retry semantics riêng.

Nếu full rerun cùng generation an toàn, phải do materialization/keys/commit protocol đã thiết kế. Nếu không, cần scoped repair/new generation. Không return success khi có required nodes bị skip chỉ để nối tới publish.

### 9.4. Quality fail khác hạ tầng transient

Một network read timeout có thể retry khi snapshot immutable và operation an toàn. Schema không hỗ trợ hoặc sum/count reconciliation fail với cùng input cần điều tra data/logic, không lặp mù tới hết retry budget.

Ví dụ g2 expected 90 trong fixture. Nếu output 70 vì dbt vẫn đọc silver_g1, tăng retries không sửa sai lineage. Nếu total 180 vì thiếu dedup/interval filter, đó là lỗi transform/contract.

Quality evidence phải được giữ cùng failed artifact để giải thích. Không ghi đè report fail bằng report của một run khác rồi coi đã phục hồi.

### 9.5. Không có atomic transaction tự động qua toàn bộ stack

Nguồn, bronze table, Spark jobs, dbt warehouse và orchestrator thường là các hệ có transaction boundaries riêng.

Thiết kế có thể dùng:

```text
immutable/materialized intermediate generations
+ durable operation/publication ledger
+ idempotent submit/commit where supported
+ reconciliation for crash gaps
+ controlled final cutover
```

Tổ hợp này cần kiểm thử; nó không là một nhãn “exactly-once” được thừa hưởng từ bất kỳ một thành phần.

Nếu cần outbox/event sau publication, thiết kế event replay/dedup và registry reconciliation. Publish gold rồi phát event là hai bước có thể bị ngắt giữa chừng; event consumer không được cộng thêm kết quả mỗi lần event lặp.

## 10. Backfill và dữ liệu muộn

### 10.1. Mở lại interval bằng generation mới

Trong tình huống, O4 làm ngày 01 thay đổi từ 70 sang90. Có thể:

```text
g1: bronze_s1 → silver_g1 → gold_g1=70
g2: bronze_s2 → silver_g2 → gold_g2=90
    → validate
    → publication revision2 thay revision1
```

g1 giữ lineage để audit. Current view trỏ g2 sau cutover, không cộng hai totals.

Nếu policy công bố có nhãn provisional/final, g1 có thể được gắn as-of C103/provisional. “Final” cần contract đóng kỳ; một batch success hoặc max event timestamp mới không tự cho phép nhãn đó.

### 10.2. Replay cùng cut và recompute từ cut mới là hai mục tiêu

| Mục tiêu | Input | Kỳ vọng |
|---|---|---|
| Replay g1 để kiểm tra tái lập | bronze_s1/C103 + code versions cũ | 70 |
| Recompute interval với arrivals mới | bronze_s2/C105 + versions đã chọn | 90 |
| Nâng transform/model version | Snapshot được pin + code mới | Cần expected theo logic mới |
| Reconcile toàn lịch sử fixture | Tất cả unique journal events | Ngày01=90, ngày 02=50 |

Nếu source snapshot đã GC, không còn đủ căn cứ replay g1 đúng như trước. Checkpoint streaming không thay retention của input/output snapshots phục vụ audit/recompute.

Backfill từ nguồn có mutable corrections cũng cần pin hoặc ghi nhận phiên bản đọc. Cùng interval không tự bảo đảm cùng dataset qua nhiều lần chạy.

### 10.3. Tránh hai writers cho cùng partition hiện hành

Streaming và batch không nên đồng thời overwrite cùng gold partition mà không có conflict/version protocol. Một cách đơn giản là streaming sở hữu bronze, batch/dbt sở hữu silver/gold generations, publication layer sở hữu current pointer.

Nếu kiến trúc yêu cầu streaming trực tiếp phục vụ realtime gold và batch sửa lại lịch sử, cần merge/reconciliation contract về keys, revisions, cut coverage và stale writes. Không áp “last writer wins” mà không biết writer nào có input/cut đầy đủ hơn.

g2 revision 2 phải được cấp theo authority đã định. Không để g1 retry tự nâng revision 3 chỉ để vượt g2 rồi ghi70 trở lại.

### 10.4. Không xóa checkpoint để làm backfill nhanh hơn

Checkpoint thuộc query recovery. Xóa hoặc đổi checkpoint có thể tạo một query identity/state mới, khiến source đọc lại hoặc mất state theo config/connector.

Muốn backfill, dùng workflow/output generation và input scope riêng. Nếu cần query mới, thiết kế checkpoint path/state migration/source range/idempotency rõ rồi mới thực hiện.

Schema/stateful query changes cũng cần xem compatibility/recovery constraints của engine và sink. DAG code đổi không tự làm state cũ tương thích với mọi logic mới.

### 10.5. Late policy phải xuất hiện trong lineage

Ở fixture, bronze giữ raw arrivals và batch recompute unique events. Nếu triển khai streaming có aggregate/window/TTL loại quá hạn trước bronze/silver, batch đọc tầng đó có thể không còn O4 để sửa.

Khi đó phải giữ raw journal/audit đủ cho backfill hoặc thừa nhận output chỉ là accepted subset theo late policy. Không hứa “batch luôn sửa đầy đủ” nếu dữ liệu bị loại không còn ở đâu.

Các thông tin cần ghi gồm admission/dedup policy, horizon/TTL nếu có, source cut và nguyên tắc corrections. Chúng là một phần của data semantics, không chỉ tuning runtime.

## 11. Giới hạn tài nguyên và ngân sách thời gian

### 11.1. Tách các loại capacity

| Tài nguyên | Giới hạn nên theo |
|---|---|
| Streaming ingestion | Throughput, lag, executors/state/checkpoint |
| Spark batch cluster | Concurrent applications, cores/memory, IO quota |
| dbt/warehouse | Invocation/model threads, warehouse capacity, query limits |
| Source/API/storage | Request rate/in-flight, scan/load quota |
| Orchestrator | Worker slots, scheduler metadata, runnable tasks |
| Publication | Ownership theo dataset/interval/generation |

Một pool task cap 4 không bảo đảm chỉ có 4 remote Spark applications nếu wrappers timeout hoặc defer trong khi applications vẫn chạy. Remote admission phải bám lifecycle thực của jobs.

dbt threads cũng có thể tạo nhiều warehouse queries trong một invocation. Concurrency invocation và query concurrency là hai grains khác nhau.

### 11.2. Backfill phải chia sẻ capacity với streaming

Backfill quét nhiều ngày có thể làm stream checkpoint/ingestion chậm nếu dùng cùng storage/cluster. Kết quả là batch chờ cut, lag tăng và cùng tài nguyên càng bị tranh.

Có thể dùng pools/queues, quotas, priorities hoặc compute tách biệt theo deployment. Dù tách compute, storage/source limits vẫn có thể dùng chung.

Tăng số daily DAG runs không tạo thêm source quota. Cần đo queue age, source lag, remote application count và warehouse load để quyết định admission.

### 11.3. Deadline tính cả chờ dependency

Một ngân sách giả lập cho bounded run:

```text
wait committed cut        ≤ 10 phút
Spark normalization       ≤ 15 phút
dbt selected build/tests  ≤ 10 phút
reconcile + publication   ≤ 5 phút
tổng envelope             ≤ 40 phút
```

Các con số minh họa, không là SLA được đo. Retry delays, queue/startup và reconcile sau remote timeout cần được tính hoặc cấp reserve rõ; không giả chúng miễn phí.

Per-task execution timeout không tự là deadline 40 phút của toàn run. Deadline phải còn hiệu lực qua retries/requeue, và chừa thời gian quality/publish downstream.

Nếu cut chưa ready khi hết budget, giữ current publication đã tốt và báo missed freshness theo policy. Không tạo report0 vì không có input rồi gọi task success.

### 11.4. Trigger frequency khác data freshness

Chạy DAG mỗi 5 phút không bảo đảm report mới 5 phút. Nếu source lag 30 phút, mọi lần chạy có thể đọc cùng cut cũ hoặc xếp hàng.

Freshness cần đo từ event/source availability/commit tới consumer publication theo định nghĩa sản phẩm. Scheduling delay, compute duration, readiness wait và publication lag nên tách để biết nút thắt.

Không tạo lại cùng g1 mỗi 5 phút khi registry đã xác nhận g1 được xử lý. Dedup run scheduling theo interval/cut/code/generation và policy rõ.

## 12. Quan sát, lineage và kiểm thử tích hợp

### 12.1. Một dòng truy nguyên xuyên các công cụ

```text
logical run / interval
    → source cut + bronze snapshot
    → streaming query deployment/checkpoint identity
    → Spark operation/application + code version
    → silver artifact/snapshot
    → dbt invocation/project/selection
    → required quality artifacts
    → gold generation
    → publication revision/current pointer
```

Không chỉ log task_id và “success”. Khi report90 bị nghi ngờ, cần biết nó từ C105, O2 được dedup ở đâu và quality evidence nào đã được chấp nhận.

Secrets/credentials không nằm trong metadata chia sẻ. Dataset samples/violations có thể nhạy cảm dù dùng cho quality; lưu với access policy phù hợp.

### 12.2. Metrics theo đúng grain

| Metric | Dùng để phân biệt |
|---|---|
| Stream heartbeat/restart count | Sức khỏe service |
| Source position lag | Ingestion có theo kịp nguồn không |
| Latest committed cut age | Data storage đã có output mới chưa |
| Ready-to-start wait | Batch đang đợi dependency hay capacity |
| Spark submit attempts vs applications | Có duplicate remote jobs không |
| dbt required nodes passed/skipped/missing | Selection/gate có thực thi đủ không |
| Published interval freshness | Consumer đang đọc bản nào, mới tới đâu |
| Revision conflicts/stale suppressions | Race/retry có bị chặn không |
| Reconcile backlog/orphan jobs | Crash gaps đã được xử lý chưa |

Không xem source lag nhỏ là bằng chứng complete event-day; source hiện tại vẫn có thể thêm historical corrections. Completeness cần metric/check theo contract riêng.

### 12.3. Failure injection cần bao gồm ranh giới hệ thống

| Ca test | Bằng chứng cần đạt |
|---|---|
| Stream sống nhưng source cut chưa tới yêu cầu | Batch không đọc snapshot thiếu scope |
| Registry nói progress105 nhưng snapshot chỉ có C103 | Validation chặn mismatch |
| Spark submit ACK mất | Retry tìm cùng application thay vì tạo job trùng |
| Silver commit rồi wrapper chết | Resume trả đúng ref, không overwrite bằng input mới |
| dbt đọc nhầm silver_latest | Lineage/expected checks chặn publication |
| Test required bị skip | Gate fail dù có một số nodes pass |
| Quality report g1 đi cùng gold_g2 | Identity mismatch bị từ chối |
| Gold publish thành công, event mất | Reconciler phát lại/schedule idempotent |
| g1 publish tới sau g2 | Current không lùi từ90 về 70 |
| O4 tới muộn | New cut/generation sửa đúng interval, không cộng history |
| Backfill và stream tranh resources | Admission giữ contract/observability rõ |
| Consumer đọc worker khác | References/permissions/snapshot retention hoạt động |

Unit model không thay integration tests với connector, compute service, dbt adapter và storage engine thật. Các tests nên chứng minh output/identity/commit states, không chỉ task colors.

### 12.4. Bản thiết kế trước triển khai cần đủ cụ thể

Một bản reviewable nên có:

- Ai sở hữu streaming deployment, checkpoint và bronze commits.
- Run request/cut/readiness predicate và source completeness policy.
- Snapshot/format/schema/permissions ở mỗi handoff.
- Spark operation key, external tracking và output commit contract.
- dbt project/adapter/selection/required evidence.
- Retry/reconcile/resource/deadline budgets.
- Publication revisions, current view và rollback/cutover policy.
- Backfill/late corrections, retention và tests ở crash gaps.

Các mục này giúp xác định điều chưa có implementation. Không đặt tên một task `verify_ready` rồi coi mọi bằng chứng đã được kiểm tra bên trong nếu chưa có contract và code tương ứng.


## 13. Bài tập tự làm

Dùng duy nhất journal năm deliveries, C103/C105 và interval ngày 01 đã nêu. Không tự thêm watermark, correction hoặc nguồn thứ hai để thay các con số.

### Bài 1 — Phân công và lifecycle

Một daily DAG có task `start_stream` chạy query processing-time rồi `awaitTermination`, sau đó nối `spark_batch >> dbt_build`.

Giải thích điều gì khiến downstream không có điểm hoàn tất hữu hạn. Thiết kế lại trách nhiệm service streaming và bounded run. Nếu chọn AvailableNow thay vì service dài hạn, điều gì vẫn phải xác minh sau termination?

### Bài 2 — Tính theo cut và interval

Với C103/C105, tính:

- Số raw deliveries trong snapshot.
- Các unique order IDs toàn snapshot.
- Orders nằm trong interval ngày 01.
- Gold order_count và amount_total.
- Tổng unique của cả ngày 01 và ngày 02 ở C105.

Tại sao O3 không vào báo cáo ngày 01? Vì sao offset 104 không tạo thêm 40?

### Bài 3 — Viết readiness predicate

Batch g1 yêu cầu progress tối thiểu103. Registry có bronze_s1/C103 COMMITTED, rồi stream tiếp tục tới C105.

Nêu predicate để chọn input và metadata cần pin. Khi retry g1, có được tự đọc bronze_s2 không? Nếu registry ghi next_offset 105 nhưng snapshot chỉ chứa offsets 100–102, phải xử lý ra sao?

### Bài 4 — Liveness, freshness và completeness

Một dashboard cho thấy stream đang chạy, max event_at đã sang ngày 02 và một freshness check pass. Có đủ căn cứ nói ngày 01 không còn arrivals muộn không?

Dùng O4 để giải thích. Nêu contract bổ sung nếu sản phẩm muốn gắn nhãn “đã đóng kỳ” thay vì “as of C103”.

### Bài 5 — Spark submit mất phản hồi

Orchestrator submit job cho g1. Spark hoàn tất silver_g1 nhưng phản hồi về wrapper bị mất. Trong lúc retry, bronze_s2 đã xuất hiện.

Nêu operation identity và cách retry an toàn. Tại sao timeout wrapper, pool slot và checkpoint path không tự giải quyết duplicate application hoặc snapshot drift?

### Bài 6 — dbt gate đúng artifact

Một invocation có một số models pass, một required test bị skip. Một quality report cũ của g1 được gửi kèm gold_g2.

Nêu gate phải kiểm tra gì trước publish. Việc truyền `input_snapshot="silver_g2"` trong --vars có đủ không nếu SQL vẫn đọc silver_latest?

### Bài 7 — Recompute và publication

Current đang là g1 = 70. g2 có gold 90 với quality evidence đúng. Sau cutover g2, một retry g1 đến publish lại.

Thiết kế behavior cho retry cùng revision/payload, stale revision và cùng revision khác payload. Tính sai số nếu consumer SUM cả70 và90. Có nên xóa streaming checkpoint để chạy bù O4 không?

### Bài 8 — Vận hành và failure injection

Thiết kế ngắn các thông tin lineage nối streaming → bronze → Spark → silver → dbt → gold.

Chọn ba metrics giúp phân biệt “source chậm”, “batch đợi capacity” và “quality selection sai”. Chọn ba tests tại crash gaps quan trọng nhất và nêu bằng chứng cần thấy ngoài task success.

## 14. Tự đối chiếu

### Đáp án 1

Query processing-time dài hạn không tự kết thúc sau một daily interval. `awaitTermination` chờ termination của query, nên daily task không có success hữu hạn như dependency downstream mong muốn. Nếu mỗi ngày start thêm query, còn có nguy cơ nhiều writers/checkpoint owners.

Tách streaming service lifecycle khỏi data-run lifecycle:

```text
service tiếp tục ingestion/commit
    → readiness registry cho cut
    → bounded run pin snapshot
    → Spark normalize
    → dbt selected graph/tests
    → reconcile và publish
```

Nếu chọn AvailableNow, run có thể xử lý data available rồi dừng theo trigger/source semantics. Vẫn phải xác nhận termination không lỗi, sink commit/readable snapshot, source range, schema/quality và completeness policy của kỳ báo cáo. Termination không tự chứng minh upstream sẽ không gửi O4 sau đó.

### Đáp án 2

| Chỉ số | C103 / bronze_s1 | C105 / bronze_s2 |
|---|---|---|
| Raw deliveries | 3 | 5 |
| Unique IDs toàn snapshot | O1,O2,O3 | O1,O2,O3,O4 |
| Unique count toàn snapshot | 3 | 4 |
| IDs trong ngày 01 | O1,O2 | O1,O2,O4 |
| Gold order_count | 2 | 3 |
| Gold amount_total | 70 | 90 |

O3 event_at đúng 2026-01-02T00:00:00Z, là end bị loại của interval ngày 01. Offset104 là O2 cùng payload đã thấy, nên dedup không cộng thêm 40.

C105 raw amount:

```text
30 + 40 + 50 + 20 + 40 = 180
```

Loại duplicate 40 còn 140 unique: ngày 01=90, ngày 02=50. Không dùng 180 cho report ngày 01.

### Đáp án 3

Cần kiểm tra đúng dataset/partition nguồn, status COMMITTED, progress đủ yêu cầu, snapshot identity/range khớp commit evidence, schema được hỗ trợ và snapshot đọc được. Sau khi chọn, pin bronze_s1, C103, interval, code/project versions, generation và publication revision.

Retry cùng g1 phải giữ bronze_s1. Tự đọc bronze_s2 làm scope input khác và có thể cho 90 thay vì70, không còn là replay cùng operation.

Registry nói105 trong khi snapshot chỉ có offsets 100–102 là mismatch; không coi ready. Reconcile source/sink/registry evidence, không sửa expected progress bằng một string rồi tiếp tục. g2 có thể dùng C105 riêng sau khi thực sự commit.

### Đáp án 4

Chưa đủ. Liveness nói process sống; max timestamp mới/freshness pass nói một dạng tiến độ/độ mới; chúng không chứng minh đầy đủ lịch sử ngày 01.

O3 thuộc ngày 02 đã có trong C103 nhưng O4 của ngày 01 chỉ xuất hiện sau ở offset 103. Vì vậy g1 = 70 đúng as-of C103 nhưng chưa là final forever.

Nếu cần đóng kỳ, định nghĩa upstream close signal/đối soát domain, accepted delay cùng late correction policy, required source coverage và cách reopen/revise. Nếu không có bằng chứng đó, công bố as-of cut với semantics sửa sau rõ.

### Đáp án 5

Operation identity cần gắn interval, input snapshot/cut, transform version, output generation và các tham số ảnh hưởng kết quả. Attempt ID khác nhưng operation key giữ nguyên.

Retry lookup/reattach cùng remote job hoặc xác minh silver_g1 đã commit; nếu đúng thì trả lại output ref. Không submit application mới chỉ vì wrapper chưa nhận ACK, và không đọc bronze_s2 cho g1.

Wrapper timeout không bảo đảm remote app đã dừng. Pool accounting của task có thể không phản ánh app còn chạy. Checkpoint thuộc recovery/query, không tự là idempotency của submit hoặc snapshot pin của batch.

Cần external ID/correlation, durable operation ledger và sink commit protocol thật. Model lab chỉ minh họa quy tắc đó tuần tự.

### Đáp án 6

Gate kiểm tra project/adapter/code version, selection required, required models/tests đã thực thi đủ, statuses/severity/thresholds theo policy, đúng output generation và input lineage. Required test skip/missing không được coi pass.

Report g1 không làm gate cho gold_g2. Evidence cần gắn đúng silver/gold artifact IDs, interval/cut và invocation identity; nếu không khớp thì từ chối.

--vars chỉ truyền input. Project phải resolve/read đúng snapshot/relation g2. SQL đọc silver_latest có thể đổi input hoặc đọc nhầm version dù command chứa field silver_g2.

Build success với selection sai cũng không chứng minh sản phẩm dữ liệu yêu cầu đã được tạo/kiểm tra.

### Đáp án 7

Protocol trong một publication scope:

```text
same revision + same accepted payload → retry no-op
lower revision → stale, không ghi lùi
same revision + different payload → conflict
higher authorized revision + valid evidence → replace/cutover
```

Revision phải có authority/ownership bền vững. Không tự tăng revision cho payload g1 cũ để qua mặt g2.

Current đúng sau cutover là90. SUM history70+90=160, dư 70 vì cộng một phiên bản tổng cũ. Consumer phải đọc generation/revision được công nhận theo interval, không SUM tất cả publication history.

Không xóa checkpoint để backfill O4. Dùng bronze_s2/C105 và generation g2 với input scope/code/publish protocol riêng. Checkpoint deletion có thể làm thay recovery/query semantics và tạo reread/state loss ngoài ý muốn.

### Đáp án 8

Một lineage chain đủ cụ thể:

```text
run interval/generation
→ stream deployment + checkpoint/query identity
→ source cut + commit evidence + bronze snapshot
→ Spark operation/application/code
→ silver artifact/schema
→ dbt invocation/project/adapter/selection
→ required tests/report identities
→ gold artifact
→ publication revision/current pointer
```

Ba metrics phân biệt nguyên nhân:

- Source position lag/latest committed cut age: ingestion hoặc source progress.
- Ready-to-start queue age cùng remote/pool utilization: admission/capacity.
- Required dbt nodes passed/skipped/missing và selection identity: gate/selection.

Các metrics không thay completeness policy; nguồn có thể cập nhật historical records sau khi lag hiện tại bằng 0.

Ba failure-injection tests quan trọng có thể là:

1. Spark hoàn tất nhưng submit/poll response mất: cùng operation tìm lại đúng application/output, không tạo thêm job hoặc đổi snapshot.
2. Gold commit nhưng publication ACK/event mất: retry no-op hoặc reconciler phục hồi notification, current không bị cộng/lặp.
3. g1/report cũ tới sau g2: quality identity và revision policy chặn evidence sai/stale writer, current vẫn 90.

Bằng chứng cần gồm remote job counts/IDs, commit/registry records, exact input/output artifact lineage, required node results và current publication. Chỉ thấy task xanh chưa đủ kết luận pipeline đúng.
