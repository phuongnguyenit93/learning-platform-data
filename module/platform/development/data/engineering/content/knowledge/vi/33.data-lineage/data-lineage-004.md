# Kết nối run ID, phiên bản mã và dữ liệu đầu vào đầu ra

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **job**, **lần chạy (run)**, **attempt**, **phiên bản mã nguồn**, **artifact triển khai**, **dataset** và **phiên bản dữ liệu**.
2. Biểu diễn lineage ở cấp lần chạy dưới dạng quan hệ: **phiên bản đầu vào → lần chạy với mã/cấu hình xác định → phiên bản đầu ra**.
3. Thiết kế cách phát sinh, truyền, lưu và tra cứu run ID xuyên suốt công cụ điều phối, dbt, Spark, kho dữ liệu và hệ thống quan sát.
4. Ghi nhận các bằng chứng thực tế của một lần thực thi: commit mã, artifact, tham số, snapshot/offset được đọc, partition và phiên bản đã ghi.
5. Điều tra nguồn gốc của một bảng hoặc phiên bản báo cáo, phân biệt thay đổi dữ liệu, thay đổi mã và chạy lại.
6. Xử lý lineage trong retry, backfill, chạy đồng thời, streaming, dữ liệu đến muộn và các lần chạy thất bại.

Trong module **DATA_ENGINEERING**, một hệ thống có thể kết hợp kho dữ liệu và lakehouse, xử lý theo lô hoặc thời gian thực, điều phối tác vụ, kiểm tra chất lượng và vận hành bằng dbt, Spark cùng công cụ DataOps. Khi một bảng phục vụ báo cáo thay đổi, chỉ biết “bảng A phụ thuộc bảng B” là chưa đủ. Người vận hành cần biết **chính xác lần chạy nào**, sử dụng **phiên bản nào của mã** và **dữ liệu nào đã đi vào để tạo kết quả đang xem**. Đây là trọng tâm của **run-level lineage** hay **execution lineage**.

## 1. Vì sao lineage ở mức bảng chưa đủ?

Giả sử có pipeline tạo bảng ngày **gold.booking_daily**:

~~~text
silver.booking_events ──┐
                        ├── job booking_daily ──> gold.booking_daily
silver.listings       ──┘
~~~

Sơ đồ này cho biết **quan hệ phụ thuộc tĩnh** giữa các tài sản dữ liệu. Nhưng nếu kết quả của ngày 30/11 thay đổi vào lần chạy sáng hôm sau, sơ đồ chưa trả lời được:

- Lần chạy nào đã tạo ra snapshot mà dashboard đang đọc?
- Khi chạy, job sử dụng commit Git mới hay cũ? File cấu hình và package dbt có đổi không?
- Job thực sự đọc phiên bản nào của silver.booking_events và silver.listings?
- Lần chạy là định kỳ, retry hay backfill? Nó có ghi đè partition cũ không?
- Hai lần chạy cùng mã nhưng khác dữ liệu nguồn, hay cùng dữ liệu nhưng khác mã?
- Có thể đọc lại đúng các input để tái lập kết quả không?

Muốn trả lời, cần thêm một nút **lần chạy có danh tính ổn định** và các phiên bản thực tế của input/output:

~~~mermaid
flowchart LR
    A["booking_events<br/>Delta version 217"] --> R["Run R-001<br/>booking_daily"]
    B["listings<br/>Delta version 73"] --> R
    C["Git commit 9fe0ac2<br/>image digest sha256:…"] -. "mã và môi trường" .-> R
    D["Cấu hình + ngày xử lý"] -. "tham số" .-> R
    R --> E["booking_daily<br/>Delta version 95"]
~~~

Ở đây, **dataset version 95** là kết quả được tạo bởi **R-001**, còn R-001 đã đọc chính các version 217 và 73. Một lần chạy khác có thể tạo version 96 từ những đầu vào hoặc mã khác nhau. Nhờ vậy lineage chuyển từ khẳng định “A thường tạo B” thành **bằng chứng thực thi**: “phiên bản B này được tạo như thế nào”.

## 2. Những định danh bắt buộc phân biệt

| Khái niệm | Vai trò | Ví dụ minh họa |
| --- | --- | --- |
| **Job ID** | Định danh tác vụ logic, ổn định qua nhiều lần chạy | prod.booking/booking_daily |
| **Orchestrator run ID** | Định danh một lần kích hoạt DAG/workflow trong công cụ điều phối | scheduled__2026-12-01T02:00:00Z |
| **Execution run ID** | Định danh duy nhất của một lần thực thi cần truy vết | 73f4d7cf-73cb-4e0b-8b2c-e5d75f594b71 |
| **Attempt** | Số lần thử thực thi trong cùng ngữ cảnh điều phối | 1, 2, 3 |
| **Code revision** | Commit hoặc revision mã chạy, nên dùng ID bất biến | Git SHA 9fe0ac2… |
| **Artifact revision** | Phiên bản gói đã triển khai | Container image digest sha256:… |
| **Dataset ID** | Định danh logic của tài sản dữ liệu trong một namespace | lake://prod/silver/booking_events |
| **Dataset version** | Trạng thái dữ liệu cụ thể đã được đọc/ghi | Delta version 217, Iceberg snapshot ID |
| **Partition / window** | Phạm vi bản ghi được tiêu thụ hoặc xuất bản | event_date = 2026-11-30 |
| **Correlation/trace ID** | Liên kết log, trace và các hoạt động con | trace_id từ observability |

**Không đồng nhất các ID chỉ vì chúng đều có tên “run_id”.** Airflow có DAG run ID, task instance và try number; dbt có invocation ID; Spark có application ID. Chúng có thể liên kết với nhau nhưng không mặc nhiên cùng ý nghĩa hoặc cùng phạm vi duy nhất.

Một mô hình thực tế:

- **Orchestrator run ID** nhóm toàn bộ workflow được kích hoạt theo lịch hoặc bằng tay.
- **Execution run ID** xác định từng execution mà ta muốn chứng minh input/output. Có thể cấp một ID cho mỗi job/task attempt; luôn định nghĩa rõ ranh giới của ID.
- **Parent run ID** kết nối job con với workflow hoặc job cha.
- **Attempt** phân biệt các lần retry. Nếu một attempt đọc lại dữ liệu hoặc chạy lại mã, tạo **execution run ID mới** và nối về cùng orchestrator run ID để không trộn hai tập bằng chứng.

Ví dụ: một Airflow DAG run khởi động ba task, trong đó task Spark thất bại ở attempt 1 và thành công ở attempt 2. Hai attempt phải có lịch sử input/output và trạng thái riêng, dù vẫn chung một lịch chạy của workflow.

### 2.1. Hai thành phần phải có danh tính riêng: *công thức* và *nguyên liệu*

**Code revision** mô tả logic biến đổi. Không chỉ lưu tên branch như main vì branch có thể dịch chuyển. Nên ghi commit bất biến, đồng thời ghi **artifact đang chạy**, vì một commit có thể được build thành nhiều artifact với dependency hoặc cấu hình khác nhau.

**Dataset version** mô tả trạng thái nguyên liệu. Tên bảng không phải version: đọc bảng hiện tại vào ngày khác có thể trả dữ liệu khác. Các dạng tham chiếu phổ biến:

| Hệ thống | Bằng chứng phiên bản hữu ích | Lưu ý |
| --- | --- | --- |
| Delta Lake | Phiên bản commit của transaction log trên bảng | Phiên bản chỉ có ý nghĩa khi đi kèm danh tính bảng |
| Apache Iceberg | Snapshot ID của bảng | Snapshot có thể bị hết hạn theo chính sách retention |
| Hudi | Commit/instant thích hợp của timeline | Cần thống nhất ngữ nghĩa snapshot/incremental |
| File object storage | Object version ID hoặc checksum và đường dẫn | Đường dẫn cố định một mình không đảm bảo nội dung bất biến |
| Kafka/stream | Topic, partition, offset đầu/cuối và phạm vi event time | Offset chỉ có nghĩa trong đúng topic/partition/cluster |
| CDC từ cơ sở dữ liệu | Log sequence position/LSN hoặc watermark đáng tin cậy | Cần ghi nguồn, transaction boundary và quy tắc replay |
| REST API | Request window, cursor, ETag/version nếu nhà cung cấp hỗ trợ | API bên ngoài có thể không cho tái dựng chính xác dữ liệu cũ |

Nếu nguồn không hỗ trợ snapshot bền vững, phải ghi rõ **giới hạn tái lập** và có thể lưu input extract bất biến trong khu vực lưu trữ do mình kiểm soát.

## 3. Mô hình dữ liệu cho lineage ở cấp run

Trục chính của một bản ghi là:

~~~text
(job_id, execution_run_id, attempt)
       + code_revision + artifact_digest + config_hash
       + input_dataset_id@observed_version [partition/window]
       -> output_dataset_id@committed_version [partition/window]
       + trạng thái + thời gian + bằng chứng
~~~

Có thể hình dung mỗi run là nút xử lý trong đồ thị:

- **Input edge:** (dataset, version, window) **được lần chạy đọc**.
- **Process node:** (job, run, code, cấu hình, môi trường).
- **Output edge:** (dataset, version, window) **được lần chạy tạo hoặc thay đổi**.

Lineage này cần chứa **sự kiện đã quan sát**, không chỉ kế hoạch từ lịch điều phối. Job có thể định đọc snapshot 217 nhưng thực tế đọc snapshot 218 khi bảng nguồn được cập nhật; bản ghi cuối phải phản ánh version **đã đọc thực sự**.

### 3.1. Hồ sơ lineage ví dụ

Giả sử job sản xuất gold.booking_daily cho dữ liệu ngày 30/11/2026. Đây là **schema minh họa nội bộ**, không phải schema bắt buộc của OpenLineage, DataHub hay một công cụ cụ thể.

~~~json
{
  "schema_version": "1.0",
  "run": {
    "run_id": "73f4d7cf-73cb-4e0b-8b2c-e5d75f594b71",
    "parent_run_id": "workflow-20261201-0200",
    "job_id": "prod.booking/booking_daily",
    "attempt": 1,
    "trigger": "SCHEDULED",
    "status": "SUCCEEDED",
    "started_at": "2026-12-01T02:00:00Z",
    "finished_at": "2026-12-01T02:08:00Z"
  },
  "execution": {
    "git_commit": "9fe0ac2",
    "image_digest": "sha256:example-image-digest",
    "config_hash": "sha256:example-config-hash",
    "transformation_engine": "Spark",
    "logical_date": "2026-11-30",
    "timezone": "Asia/Ho_Chi_Minh"
  },
  "inputs": [
    {
      "dataset_id": "lake://prod/silver/booking_events",
      "format": "delta",
      "version": "217",
      "filter": "event_date = '2026-11-30'",
      "evidence": "read_snapshot"
    },
    {
      "dataset_id": "lake://prod/silver/listings",
      "format": "delta",
      "version": "73",
      "filter": "all_active_listings_as_of_run",
      "evidence": "read_snapshot"
    }
  ],
  "outputs": [
    {
      "dataset_id": "lake://prod/gold/booking_daily",
      "format": "delta",
      "version": "95",
      "partition": "booking_date=2026-11-30",
      "evidence": "committed_transaction"
    }
  ],
  "lineage_status": "OBSERVED",
  "quality_check": "PASSED"
}
~~~

Các chuỗi digest được viết ngắn để dễ đọc; khi ghi thật cần dùng **đúng mã đầy đủ do hệ thống tạo ra**. Thời gian bắt đầu và kết thúc là UTC, còn ngày logic xử lý dùng Asia/Ho_Chi_Minh theo hợp đồng báo cáo. Version 95 là một trạng thái toàn bảng; filter/partition cho biết phạm vi run thao tác trong version đó.

Nên ghi thêm khi phù hợp: phiên bản package dbt và checksum manifest, Spark application ID, phiên bản UDF, schema version, seed ngẫu nhiên, feature flag có ảnh hưởng, watermark, input row count, output row count, kiểm thử data quality và địa chỉ log/trace. Không phải hệ thống nào cũng cần mọi trường, nhưng thông tin ảnh hưởng tới tái lập phải có bằng chứng.

### 3.2. Tính đầy đủ và mức tin cậy

Không phải mọi lineage đều có độ chi tiết như nhau:

- **Declared lineage:** Phụ thuộc do lập trình viên khai báo, hoặc do phân tích SQL suy ra; hữu ích cho đánh giá tác động trước khi chạy.
- **Observed lineage:** Quan sát trực tiếp dataset được đọc và phiên bản được ghi trong lần chạy; phù hợp điều tra kết quả thực tế.
- **Inferred lineage:** Hệ thống suy ra từ tên bảng, truy vấn hoặc log không đầy đủ; cần đánh dấu mức tin cậy.
- **Column-level lineage:** Ghi đầu ra cột nào chịu tác động từ cột nào hoặc phép biến đổi nào; hữu ích khi thay schema nhưng không thay thế run-level lineage.

Nên có trường **capture_method**, **capture_time**, **completeness** và ghi các lỗ hổng quan sát. Ví dụ job có UDF đọc thêm API bên ngoài nhưng collector chỉ thấy bảng Delta: không được gắn nhãn “đầy đủ” nếu thiếu input API.

## 4. Thu thập, truyền và kết nối ID xuyên suốt pipeline

Một pipeline điển hình có nhiều lớp:

~~~mermaid
sequenceDiagram
    participant O as Orchestrator
    participant T as Transform (dbt/Spark)
    participant L as Lakehouse
    participant M as Lineage/Observability
    O->>O: Tạo execution run ID
    O->>M: START(run ID, job, commit, config)
    O->>T: Truyền run ID + ngày logic + tham số
    T->>L: Đọc input snapshot có phiên bản
    T->>M: Ghi input đã thực sự đọc
    T->>L: Ghi output, commit transaction
    L-->>T: Output commit/version
    T->>M: Ghi output version + kết quả kiểm thử
    T-->>O: Trạng thái và bằng chứng
    O->>M: COMPLETE hoặc FAIL theo run ID
~~~

### 4.1. Tại lúc khởi chạy

1. Tạo execution run ID **duy nhất**, sử dụng định dạng có phạm vi toàn hệ thống như UUID. Tách riêng job namespace, orchestrator run ID, task ID và attempt.
2. Chụp danh tính mã **được triển khai**: Git commit, image digest, manifest/dependency lock và checksum cấu hình có ảnh hưởng đến kết quả. Không dựa vào “commit hiện tại” của repository sau khi job chạy.
3. Ghi logical date, trigger (scheduled/manual/backfill), phạm vi dữ liệu và múi giờ; ghi rõ chúng là **tham số dự kiến**, chưa phải input snapshot đã được đọc.
4. Phát sự kiện START hoặc tạo hồ sơ run ở trạng thái RUNNING, truyền correlation ID tới các hệ thống con.

Ví dụ giả mã độc lập công cụ:

~~~python
# Pseudocode: các hàm emit/read/write/get_* do hệ thống triển khai.
run_id = new_uuid()
code_sha = deployed_git_commit()
image_digest = deployed_image_digest()
config_hash = effective_config_hash()

emit("START", run_id=run_id, code_sha=code_sha,
     image_digest=image_digest, config_hash=config_hash)

input_a, version_a = read_pinned_snapshot("silver.booking_events")
input_b, version_b = read_pinned_snapshot("silver.listings")
emit("INPUT", run_id=run_id, dataset="silver.booking_events",
     version=version_a)
emit("INPUT", run_id=run_id, dataset="silver.listings",
     version=version_b)

result = transform(input_a, input_b)
commit = commit_output_with_run_id("gold.booking_daily", result, run_id)
version_out = version_from_successful_commit(commit)
emit("OUTPUT", run_id=run_id, dataset="gold.booking_daily",
     version=version_out)

assert_quality(result)
emit("COMPLETE", run_id=run_id, output_version=version_out)
~~~

Đoạn trên mô tả **thứ tự bắt bằng chứng**, không phải API có sẵn: tính bất biến của input snapshot, tương quan transaction commit với run ID và phát sự kiện phải được hiện thực theo công cụ thực tế. Nếu kiểm thử sau commit thất bại, không phát COMPLETE; trạng thái output đã commit cần được ghi lại và chặn xuất bản hoặc thực hiện rollback/phương án bù trừ tùy công nghệ.

### 4.2. Tại lúc đọc đầu vào

Cần ghi **dataset identity + version + phạm vi đọc**. Chẳng hạn với Delta Lake, nếu đã xác định đúng version 217:

~~~python
# PySpark minh họa việc cố định snapshot khi đọc Delta.
booking_events = (
    spark.read.format("delta")
    .option("versionAsOf", 217)
    .load("/lake/prod/silver/booking_events")
)
~~~

Hãy lấy version từ đối tượng đọc/transaction hoặc cơ chế pin snapshot đáng tin cậy. Tránh đọc bảng ở version hiện tại rồi sau đó hỏi “latest version” và cho rằng đó là version đã đọc: bảng có thể bị cập nhật trong khoảng giữa hai thao tác.

Nếu đọc nhiều bảng, mỗi bảng phải có version riêng. Nếu đọc bảng theo partition, lưu cả partition predicate hoặc window. Nếu pipeline chạy incremental, nên lưu phạm vi thay đổi hoặc cursor/offset đã tiêu thụ, và giải thích liệu hệ thống đã đọc snapshot đầy đủ hay chỉ phần thay đổi.

### 4.3. Tại lúc ghi đầu ra

Bằng chứng output phải được nối với **transaction đã commit thành công**, không phải giá trị “latest version” truy vấn một cách tùy ý sau khi ghi. Trong môi trường chạy đồng thời, một job khác có thể ghi bảng trước lúc truy vấn lịch sử.

Nếu công nghệ hỗ trợ, gắn run ID/job ID vào **commit metadata** hoặc transaction audit. Sau commit, truy xuất đúng commit liên quan run ID để nhận version đầu ra. Nếu job xuất nhiều bảng, ghi **từng output riêng** và trạng thái transaction tương ứng. Nếu chỉ có commit một phần, lineage cần phản ánh tình trạng này.

Ví dụ kết quả mong muốn:

~~~text
Run R-001
  READ  silver.booking_events  @delta:217  [event_date=2026-11-30]
  READ  silver.listings        @delta:73   [snapshot]
  WRITE gold.booking_daily    @delta:95   [booking_date=2026-11-30]
  CODE  git:9fe0ac2 / image:sha256:...
  STATE SUCCEEDED / data quality PASSED
~~~

### 4.4. Kết nối các công cụ

| Thành phần | ID có sẵn hoặc thông tin cần thu | Cách nối |
| --- | --- | --- |
| **Airflow/điều phối** | DAG ID, DAG run ID, task ID, try number, logical date | Truyền execution run ID và tham số sang task; lưu ID gốc để quay về lịch chạy |
| **dbt** | Invocation ID, model unique ID, manifest, compiled SQL, source và exposures | Liên kết invocation với parent run; lấy revision từ dự án/macros/packages và tập model thực thi |
| **Spark** | Application ID, job/stage/task metrics, input/output thực tế | Đính kèm correlation ID vào ngữ cảnh job/log; thu dataset phiên bản, operation/commit ID |
| **Lakehouse** | Delta version, Iceberg snapshot, Hudi instant, partition, metadata transaction | Lưu danh tính bảng và commit/snapshot thực tế |
| **OpenLineage collector / catalog** | Event theo run/job, input/output datasets, facets, lineage graph | Đồng bộ từ các emitter và giữ liên hệ run ↔ dataset version |
| **Observability** | Trace ID, logs, checkpoint, alerts, chất lượng | Dùng run ID làm trường truy vấn chung trong log, metric, trace và incident |

**OpenLineage** là một tiêu chuẩn mở cho việc biểu diễn sự kiện lineage theo khái niệm **Run, Job, Dataset** và các metadata facet. Các tích hợp có thể thu thập run và input/output tự động, nhưng cần kiểm tra collector hỗ trợ phiên bản dữ liệu và code revision tới mức nào. Không mặc định mọi tích hợp đều tạo được lineage chính xác tới snapshot/version. Hồ sơ JSON ở mục 3.1 là thiết kế minh họa, không được đưa nguyên văn vào OpenLineage API như một payload chuẩn.

Với **dbt**, invocation ID giúp truy vết lần gọi dbt; nếu cùng workflow có cả Spark và dbt, một workflow ID cha có thể bao trùm hai run con. Với **Spark**, application ID xác định ứng dụng Spark, nhưng một ứng dụng có thể xử lý nhiều microbatch; khi cần truy vết kết quả từng microbatch, phải bổ sung batch/checkpoint identity.

## 5. Thiết kế lưu trữ để tra cứu và kiểm toán

Mô hình tối thiểu có thể gồm hai bảng. Tên cột là gợi ý thiết kế, không phải quy định của một sản phẩm:

**ops.run_registry** — một dòng trên mỗi execution run:

| Cột | Ý nghĩa |
| --- | --- |
| run_id (PK) | UUID bất biến của run |
| job_id, parent_run_id | Job và workflow/run cha |
| attempt, trigger_type | Lần thử và cách kích hoạt |
| git_commit, artifact_digest, config_hash | Danh tính logic, gói triển khai và cấu hình |
| logical_date, timezone | Ngày nghiệp vụ và cách diễn giải |
| started_at, finished_at, status | Vòng đời; có thể ghi RUNNING, SUCCEEDED, FAILED, CANCELLED |
| lineage_completeness | complete, partial, unknown hoặc chính sách tương đương |
| log_ref, trace_id | Liên kết đến bằng chứng vận hành |

**ops.run_dataset** — nhiều dòng input/output trên mỗi run:

| Cột | Ý nghĩa |
| --- | --- |
| run_id (FK) | Run tiêu thụ hoặc tạo dataset |
| direction | INPUT hoặc OUTPUT |
| dataset_id | Tên chuẩn có namespace môi trường |
| version_id | Ví dụ delta:217, iceberg:snapshot-… |
| partition_spec | Phân vùng/cửa sổ/điều kiện đọc-ghi |
| evidence_source | Read snapshot, commit log, observer, SQL inference… |
| observed_at | Thời điểm thu thập bằng chứng |
| status | Committed, staged, consumed, unknown… nếu cần |

Ràng buộc uniqueness phải cân nhắc trường hợp một run đọc **nhiều phiên bản hoặc nhiều phần** của cùng một bảng; không ép một cặp (run_id, dataset_id) chỉ có một dòng. Nếu dữ liệu được thu từ event bất đồng bộ, dùng **event_id** hoặc khóa idempotency để xử lý sự kiện lặp và giữ thứ tự chuyển trạng thái hợp lệ.

### 5.1. Truy vết từ một output cụ thể

Giả sử người dùng hỏi: “Ai tạo ra gold.booking_daily version 95, mã nào đã chạy, input là gì?” Truy vấn:

~~~sql
WITH producers AS (
    SELECT DISTINCT run_id
    FROM ops.run_dataset
    WHERE direction = 'OUTPUT'
      AND dataset_id = 'lake://prod/gold/booking_daily'
      AND version_id = 'delta:95'
      AND status = 'COMMITTED'
)
SELECT
    r.run_id,
    r.job_id,
    r.git_commit,
    r.artifact_digest,
    r.config_hash,
    r.status AS run_status,
    d.direction,
    d.dataset_id,
    d.version_id,
    d.partition_spec,
    d.evidence_source
FROM producers p
JOIN ops.run_registry r
  ON r.run_id = p.run_id
JOIN ops.run_dataset d
  ON d.run_id = r.run_id
ORDER BY r.run_id, d.direction, d.dataset_id;
~~~

Kết quả là **run đã tạo version 95**, cùng danh sách dataset/version đọc và ghi trong run đó. Tiếp tục lần ngược nếu một input version được sản xuất bởi một run khác. Với một lịch sử lớn, truy vết trở thành thao tác duyệt đồ thị các cạnh producer/consumer thay vì chỉ một phép JOIN.

### 5.2. Truy vết khi incident xảy ra

Một quy trình điều tra có thể tiến hành theo thứ tự:

1. Chốt **đối tượng bị ảnh hưởng**: dataset ID, version/snapshot hoặc output partition, dashboard/query đang đọc phiên bản nào, thời điểm phát hiện.
2. Từ output version, tìm **producer run**; xác nhận evidence ở trạng thái committed và không nhầm với lần chạy thất bại.
3. Từ run, đọc **code commit, artifact digest, config, input version, window** và trạng thái kiểm thử.
4. So với version tốt gần nhất: phân tách thay đổi **mã/cấu hình**, **dữ liệu đầu vào**, **môi trường**, **lịch chạy**.
5. Mở log/trace và so sánh thực tế trên các snapshot có thể tái đọc; xác định giả thuyết nào được chứng minh bằng dữ liệu.
6. Gắn incident, quyết định rollback/forward-fix/backfill, theo dõi output mới và liên hệ các dashboard/downstream đã tiêu thụ version lỗi.

Lineage cho phép **khoanh vùng nguyên nhân**; nó không tự chứng minh mọi khác biệt là do một commit cụ thể. Ngay cả khi đầu vào và mã trùng nhau, kết quả vẫn có thể bị ảnh hưởng bởi UDF không xác định, current_timestamp, thứ tự xử lý, dependency, hệ thống ngoài hoặc điều kiện chạy song song.

## 6. Retry, backfill, chạy đồng thời và streaming

### 6.1. Retry phải giữ dấu vết các attempt

Giả sử workflow xử lý ngày 30/11 chạy thất bại ở attempt 1. Attempt 2 được retry sau khi bảng silver đã có snapshot mới. Nếu gộp hai attempt vào cùng một hồ sơ và chỉ lưu “input mới nhất”, lịch sử attempt 1 sẽ mất.

Thực hành an toàn:

- Dùng execution run ID riêng cho mỗi attempt khi attempt có thể đọc/ghi độc lập, cùng trỏ về parent orchestrator run ID.
- Ghi trạng thái và input/output quan sát được của **từng attempt**; attempt lỗi vẫn cần log và bằng chứng dữ liệu đã tiêu thụ.
- Ghi output nào đã commit và output nào chỉ mới staged. Không diễn giải một run FAILED là “chắc chắn chưa ảnh hưởng dữ liệu”.
- Thiết kế ghi dữ liệu **idempotent** theo target partition/merge key và giao thức publish, nhưng không sử dụng idempotency để xóa lịch sử lineage của attempt.

### 6.2. Backfill và chạy lại phiên bản cũ

Backfill phải chỉ rõ:

| Thành phần | Ví dụ quyết định |
| --- | --- |
| **Phạm vi** | Tính lại 2026-11-01 đến 2026-11-30 |
| **Mục đích** | Sửa lỗi business rule hay nạp event đến muộn? |
| **Mã chạy** | Dùng Git SHA hiện tại hay revision đúng thời điểm lịch sử? |
| **Input** | Đọc snapshot hiện tại hay snapshot đã có tại as-of lịch sử? |
| **Output** | Append version mới, thay partition, hoặc sản xuất dataset song song? |
| **Công bố** | Thay thế số công khai ngay, đưa qua staging, hay duyệt trước? |
| **Truy vết** | Lưu backfill request ID, run ID mới, reason và output version mới |

**Chạy lại đúng logic cũ trên dữ liệu mới** và **chạy lại dữ liệu cũ bằng logic mới** là hai thí nghiệm khác nhau. Cần lưu riêng code version và input version để phân biệt.

Ví dụ, một chỉ số booking trong báo cáo có thể được viết lại vì giao dịch đến muộn. Bảng Gold mới là **version 96**, vẫn liên kết được với version 95 và nêu rõ lý do xuất bản lại. Không gắn version 96 nhầm vào run đã xuất bản version 95.

### 6.3. Chạy đồng thời

Khi R-011 và R-012 cùng ghi vào một bảng, việc hỏi “latest version” sau cùng có thể trả về commit của run còn lại. Cần gắn transaction/commit ID với run ID, ghi chính xác output commit version và xử lý optimistic concurrency/transaction conflict theo công nghệ lưu trữ.

Nếu R-011 đọc version 217 trong khi R-012 nâng bảng nguồn lên 218, R-011 vẫn phải lưu **217** nếu đó là snapshot thực tế. Timestamp hoặc lịch chạy không thay thế version do engine quan sát.

### 6.4. Streaming và microbatch

Lineage stream thường không gói gọn trong một input snapshot:

- **Run cha** có thể là Spark Structured Streaming application dài hạn.
- **Run con/batch identity** nên nêu checkpoint và microbatch ID nếu mỗi microbatch sinh ra output riêng.
- Input từ Kafka cần ghi **topic, partition, [start_offset, end_offset)**; event-time watermark là thuộc tính xử lý, không thay thế offset.
- Output có thể là một commit Delta mỗi microbatch, hoặc nhiều commit theo sink; ghi tương quan chính xác giữa microbatch và commit.
- Nếu replay cùng dải offset, phân biệt attempt/replay run, chiến lược dedup và output commit mới; đừng giả định Kafka offset là định danh toàn cục ngoài cluster/topic/partition.
- Nếu event trễ cập nhật partition của ngày cũ, phải ghi cả phạm vi event time được sửa và version output mới.

Ví dụ:

~~~text
stream_run = stream-20261201-01
microbatch_id = 418
input  = kafka://prod/booking-events
         partition 0 offsets [120000,120400)
         partition 1 offsets [88200,88510)
output = delta://prod/silver/booking_events @ version 218
code   = git:9fe0ac2
checkpoint = s3://.../booking-events/checkpoints
~~~

Các offset là **khoảng nửa mở**: có bản ghi ở start, không có bản ghi ở end. Điều đó giúp hai batch liên tiếp không bị chồng biên khi kiểm tra phạm vi tiêu thụ.

## 7. Gắn lineage với chất lượng, quan sát và catalog

Các trường provenance chỉ hữu ích trong vận hành khi có thể dùng để:

- **Liên kết log, trace, cảnh báo:** log/metric có job_id, run_id, parent_run_id, partition để tra xuyên hệ thống; tránh chỉ tìm bằng timestamp.
- **Gắn kết quả chất lượng:** mỗi check có test ID, run ID, phiên bản dataset kiểm thử, kết quả, ngưỡng và thời điểm. Một phiên bản output có thể đã commit nhưng **chưa được duyệt xuất bản** nếu chất lượng chưa đạt.
- **Phân tích ảnh hưởng:** từ source dataset/version hoặc commit bị lỗi, tìm downstream run đã tiêu thụ nó rồi tìm output và dashboard liên quan.
- **Dùng catalog:** hiển thị quan hệ tĩnh ở mức bảng để khám phá và hỗ trợ drill-down đến run/version để điều tra chính xác.
- **Đo độ tươi và SLA:** so logical_date, watermark, commit time, validation time và publish time thay vì đồng nhất mọi thời điểm với thời gian run kết thúc.
- **Kiểm toán/thay đổi:** truy vết vì sao một số liệu thay đổi, ai/phương thức nào kích hoạt backfill và artifact nào thực thi.

### 7.1. Kiểm thử tính nhất quán của lineage

Tối thiểu cần kiểm tra:

1. **Identity:** run ID không bị tái sử dụng cho hai execution khác nhau; job ID và namespace có tên ổn định.
2. **Coverage:** mỗi output commit quan trọng có producer run hoặc được gắn rõ trạng thái missing provenance.
3. **Version validity:** input/output version có thể đối chiếu với transaction log hoặc metadata của hệ thống nguồn.
4. **Chronology:** START trước COMPLETE/FAIL; không có COMPLETE trước commit dự kiến; retry có attempt rõ ràng.
5. **Correlation:** run ID từ orchestrator nối được với log/trace và metadata của job dbt/Spark.
6. **Completeness:** job đa nguồn ghi đủ các input đã đọc, không chỉ input được khai báo.
7. **Security:** event lineage không chứa mật khẩu, token hoặc dữ liệu cá nhân thô; dùng tên dataset/ID, metadata quyền truy cập và che thông tin nhạy cảm.
8. **Retention:** snapshot, log, manifest và run metadata còn được lưu trong khoảng thời gian cần điều tra; lưu ID nhưng xóa hết snapshot thì chỉ còn khả năng giải thích, không còn khả năng replay.

### 7.2. Lỗi thường gặp

| Dấu hiệu | Sai lầm | Hậu quả và cách sửa |
| --- | --- | --- |
| Chỉ lưu branch main | Branch dịch chuyển | Không biết mã thực tế; ghi full Git SHA/artifact digest |
| Chỉ lưu dataset name | Không có phiên bản dữ liệu | Không tái dựng input; pin và ghi snapshot/offset |
| Lưu latest output version sau khi job kết thúc | Có writer khác chạy đồng thời | Gắn run ID với transaction commit rồi truy vấn đúng commit |
| Dùng DAG run ID cho mọi task retry | Các attempt bị gộp | Phân tách parent/orchestrator run và execution run/attempt |
| Ghi declared input như observed input | Collector không nhìn thấy dynamic input | Ghi capture method và completeness; instrument đường đọc thực tế |
| Run FAILED không ghi lineage | Có thể đã commit một phần | Lưu mọi commit thành công và trạng thái publish riêng |
| Hash commit đủ nhưng input là API động | Nguồn ngoài không replay được | Lưu extract/version/cursor hoặc ghi rõ giới hạn |
| Có lineage nhưng không thấy chất lượng | Không liên kết test với version | Gắn quality run/test result với dataset version cụ thể |

## 8. Bài thực hành: điều tra ba phiên bản báo cáo

### Dữ kiện

Một nhóm dữ liệu sử dụng bảng **gold.booking_daily** trên lakehouse Delta. Bảng này lấy dữ liệu từ **silver.booking_events** và **silver.listings**. Mỗi run có một mã riêng; tất cả thời gian trong bảng dưới đây là thời gian thực thi đã được ghi nhận, không thay thế dataset version.

| Execution run | Kích hoạt | Git commit | booking_events đọc | listings đọc | booking_daily ghi | Kết quả |
| --- | --- | --- | --- | --- | --- | --- |
| R-201 | Scheduled | a1b2c3 | delta:206 | delta:81 | delta:91 | SUCCEEDED |
| R-202 | Retry attempt 1 | a1b2c3 | delta:206 | delta:82 | Không commit | FAILED |
| R-203 | Retry attempt 2 | a1b2c3 | delta:206 | delta:82 | delta:92 | SUCCEEDED |
| R-204 | Backfill | d4e5f6 | delta:207 | delta:82 | delta:93 | SUCCEEDED |

Giả định:

- Các version trên đều thuộc đúng dataset trong tiêu đề cột, không bị trùng namespace.
- Run R-202 lỗi trước khi có bất kỳ output commit nào; không có output dataset version được công bố từ run này.
- R-203 là attempt tiếp theo của cùng lịch xử lý như R-202, nhưng được cấp execution run ID mới.
- Cả ba snapshot output 91, 92, 93 đều còn đọc lại được; không có nguồn ngoài hoặc UDF không xác định trong ví dụ.

**Câu hỏi tự làm:**

1. Muốn điều tra bản báo cáo đang đọc **booking_daily @delta:92**, cần mở run nào? Mã và input version của bản đó là gì?
2. Giữa output version 91 và 92, yếu tố nào **được quan sát là thay đổi** và yếu tố nào giữ nguyên? Có thể kết luận ngay lý do số liệu đổi chưa?
3. So với version 92, version 93 đã thay đổi những gì? Nếu chỉ có bảng này, có thể quy sự khác biệt hoàn toàn cho code không?
4. Vì sao R-202 cần có hồ sơ lineage dù không tạo output version?
5. Nếu hệ thống chỉ lưu tên bảng đầu vào mà không lưu version, hai câu hỏi nào ở trên sẽ không thể trả lời chính xác?

### Đáp án tự đối chiếu

1. **R-203** là producer của booking_daily @delta:92. Mã chạy là **a1b2c3**; input là booking_events @delta:206 và listings @delta:82.
2. **Đã quan sát thay đổi listings 81 → 82**; Git commit a1b2c3 và booking_events 206 giữ nguyên. Có thể đặt giả thuyết kết quả đổi do listings nhưng **chưa chứng minh**: cần so nội dung snapshot, thông số thực thi và output diff.
3. **Mã a1b2c3 → d4e5f6** và **booking_events 206 → 207** cùng thay đổi, listings vẫn 82. Không thể quy toàn bộ khác biệt cho commit nếu không làm phép đối chiếu riêng từng yếu tố.
4. **R-202** cho biết attempt lỗi đã đọc version nào và gặp vấn đề ở bước nào; lịch retry và log không bị lẫn với run thành công R-203. Trong bài này R-202 không có committed output nhưng vẫn có input lineage và trạng thái FAILED.
5. Không xác định được R-203 đã dùng **listings 82 hay 81**, và cũng không thể xác định mức thay đổi input giữa R-203 và R-204. Tên bảng chỉ cho biết quan hệ phụ thuộc chung.

### Mở rộng thực hành

Thiết kế một schema lưu hai bảng ops.run_registry và ops.run_dataset cho dữ liệu trên. Sau đó viết truy vấn:

- Từ output **gold.booking_daily @delta:93**, truy ra producer run, mã chạy và toàn bộ version input.
- Tìm các run đã đọc **silver.listings @delta:82**, kể cả run thất bại.
- Tìm các output commit bị ảnh hưởng nếu phát hiện **silver.booking_events @delta:207** chứa lỗi.

Tự đánh giá bằng cách kiểm tra kết quả mong đợi: producer của @delta:93 là **R-204**; các run đã đọc listings 82 là **R-202, R-203, R-204**; với booking_events 207, trong tập dữ kiện chỉ có **R-204** và output **booking_daily @delta:93** là quan hệ tiêu thụ trực tiếp.

## 9. Checklist triển khai run-level lineage

Trước khi coi hệ thống lineage là có thể sử dụng cho phân tích sự cố, cần kiểm tra các câu sau:

- Có **job ID, execution run ID và parent/orchestrator run ID** rõ ràng? Retry được phân biệt?
- Có **Git commit thực thi, artifact digest, dependency/config version** và tham số có ảnh hưởng đến kết quả?
- Có **phiên bản input đã thực sự đọc** (snapshot/offset/LSN) và phạm vi đọc, không nhầm với version dự định?
- Có **phiên bản output gắn với transaction đã commit**, cùng trạng thái xuất bản và chất lượng?
- Có thể tra **output → producer run → input versions**, và từ input version tìm các output downstream?
- Có thể nối run tới log/trace, orchestration, model dbt/Spark, kiểm thử chất lượng và lịch sử backfill?
- Có ghi mức đầy đủ của metadata, giới hạn nguồn ngoài, thời gian lưu snapshot và quyền truy cập?

Lineage ở cấp run trở nên đáng tin cậy khi mỗi kết quả dữ liệu đi kèm một **chuỗi bằng chứng kiểm tra được**: dữ liệu nào đi vào, mã và cấu hình nào xử lý, lần chạy nào thực thi, commit nào được tạo, và kiểm thử nào xác nhận kết quả. Đây là nền tảng để vận hành pipeline batch/stream và kho dữ liệu/lakehouse theo cách có thể điều tra, tái lập và kiểm soát thay đổi.
