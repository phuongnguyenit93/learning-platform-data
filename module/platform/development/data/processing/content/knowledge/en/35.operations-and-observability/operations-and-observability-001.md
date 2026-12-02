# Định danh công việc, lần chạy, phân vùng và công đoạn

## 1. Vì sao quan sát pipeline cần hệ thống định danh thống nhất?

Trong module **DATA_PROCESSING**, một pipeline có thể đọc nguồn, chuẩn hóa, lọc, biến đổi, join, gom nhóm, tổng hợp và ghi đích. Với Java Collections và Stream API, các bước thường chạy trong một tiến trình; với batch, streaming hoặc xử lý phân tán, cùng một công việc có thể được lập lịch nhiều lần, chia thành nhiều phân vùng, chạy lại một số tác vụ và phát sinh dữ liệu trễ.

Khi một tổng doanh thu bị lệch hoặc pipeline chậm, câu hỏi đầu tiên của người vận hành thường không phải “log lỗi ở đâu?” mà là:

- **Công việc nào** đang xử lý dữ liệu?
- **Lần thực thi nào** đã sinh ra kết quả này?
- **Công đoạn nào** làm dữ liệu sai, bị nghẽn hoặc phát sinh lỗi?
- **Phân vùng nào** và lần thử nào thực sự xử lý bản ghi?
- Một bản ghi lỗi đến từ sự kiện nguồn nào, thuộc cửa sổ nào, và có được phát lại không?

Nếu log chỉ ghi `Processing failed`, người vận hành không thể truy tìm nguyên nhân trong hàng triệu sự kiện. Nếu mọi metric gắn một ID ngẫu nhiên, hệ thống giám sát có thể bị quá tải vì số chuỗi thời gian quá lớn. Giải pháp là **thiết kế định danh có phạm vi, vòng đời, quan hệ cha–con và quy tắc sử dụng rõ ràng**.

Bài này thuộc phần **Quan sát và vận hành**: tập trung vào cách đặt và liên kết ID để kiểm tra, vận hành và truy vết pipeline DATA_PROCESSING. ID là nền tảng cho log, metric, trace, xử lý lỗi và tái chạy; bản thân việc thêm ID **không tự đảm bảo** tính đúng, chống trùng hay exactly-once.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt `job_id`, `run_id`, `run_attempt`, `stage_id`, `partition_id` và `task_attempt`.
2. Thiết kế định danh sự kiện nguồn, cửa sổ nghiệp vụ, bản ghi đầu ra và dấu vết lineage.
3. Đưa các ID đúng phạm vi vào structured log, metric và distributed trace.
4. Phân tích retry, restart, replay, backfill và thay đổi số partition mà không nhầm sự kiện được xử lý lại với sự kiện mới.
5. Viết Java 17 để mang ngữ cảnh định danh xuyên suốt các bước lọc, biến đổi và tổng hợp.
6. Xây quy tắc kiểm tra giúp điều tra bottleneck, lỗi dữ liệu và sự sai lệch kết quả.

## 2. Cấu trúc định danh của một pipeline

Ví dụ, một hệ thống định kỳ tổng hợp thanh toán theo ngày có tên công việc ổn định là `daily-paid-revenue`. Ngày nghiệp vụ `2026-11-28` có thể được xử lý ở nhiều lần chạy vì chạy thử, backfill hoặc chạy lại khi lỗi.

```text
Job: daily-paid-revenue
|
+-- Run: 1d2f...-a81c              (business_date = 2026-11-28)
|   |
|   +-- Stage: read-orders
|   |   +-- Partition: 0, attempt 1
|   |   +-- Partition: 1, attempt 1
|   |
|   +-- Stage: normalize-orders
|   |   +-- Partition: 0, attempt 1
|   |   +-- Partition: 1, attempt 1 -> attempt 2 (retry)
|   |
|   +-- Stage: aggregate-by-day
|   |   +-- Partition: 0, attempt 1
|   |
|   +-- Stage: write-report
|       +-- Partition: 0, attempt 1
|
+-- Run: 9b40...-57d2              (cùng business_date; backfill)
    +-- Các stage/partition/task attempt tương ứng
```

Cấu trúc trên mang ý nghĩa:

- **Job** nhận diện một công việc logic xuyên nhiều lần chạy.
- **Run** nhận diện một lần thực thi cụ thể của job.
- **Stage** nhận diện một bước xử lý trong sơ đồ công việc.
- **Partition** nhận diện một phần dữ liệu/công việc thuộc stage, theo sơ đồ phân vùng hiện hành.
- **Attempt** nhận diện lần thử lại cùng run hoặc task.
- **Business date** nhận diện **khoảng dữ liệu cần tính**, không phải ID thực thi.

Với streaming chạy dài, “run” có thể tương ứng một phiên thực thi liên tục từ khi khởi động đến khi dừng hoặc một phiên do hệ thống điều phối quản lý. Tùy engine, restart có thể tạo run mới hoặc attempt mới trong run cũ. Hợp đồng ID cần **ghi rõ cách hiểu tại tổ chức**, thay vì giả định mọi framework có cùng quy tắc.

## 3. Từ điển ID và phạm vi duy nhất

| Trường | Chỉ cái gì? | Phạm vi duy nhất/vòng đời | Ví dụ |
|---|---|---|---|
| `environment` | Môi trường thực thi | Theo hệ thống/cluster | `prod` |
| `job_id` | Công việc logic ổn định | Duy nhất trong namespace phù hợp | `daily-paid-revenue` |
| `run_id` | Một lần thực thi của job | Duy nhất qua các lần chạy trong phạm vi hệ thống | UUID |
| `run_attempt` | Lần thử lại ở cấp run | Trong cùng `run_id` theo quy ước điều phối | `1`, `2` |
| `pipeline_version` | Phiên bản mã/cấu hình quy tắc xử lý | Theo bản phát hành hoặc artifact | `git:4e9a0d2` |
| `stage_id` | Bước trong DAG/kế hoạch xử lý | Ổn định trong định nghĩa pipeline/version | `normalize` |
| `partition_id` | Một phần công việc của stage | Chỉ có nghĩa trong run + stage + sơ đồ partition | `3` |
| `partition_epoch` | Phiên bản sơ đồ phân vùng khi có resharding | Theo hệ thống điều phối | `2` |
| `task_attempt` | Lần thử xử lý một task/partition | Trong run + stage + partition + epoch | `2` |
| `task_execution_id` | Một lượt thực thi vật lý của task | Duy nhất để phân biệt worker/retry | UUID |
| `source_event_id` | Sự kiện logic nguồn | Theo hợp đồng định danh nguồn | `evt-000128` |
| `source_partition`, `source_offset` | Vị trí trong log nguồn | Theo topic/stream và partition của nguồn | `orders/2/804` |
| `logical_date` hoặc `window_id` | Khoảng dữ liệu nghiệp vụ | Theo lịch/cửa sổ định nghĩa rõ timezone | `2026-11-28` |
| `trace_id`, `span_id` | Luồng và đoạn quan sát trong distributed tracing | Theo trace/span, thường phát sinh khi quan sát | ID do tracer tạo |

**Không phải tất cả ID đều cần xuất hiện trong mọi bản ghi.** Một chương trình Java chạy tuần tự có thể chỉ cần `job_id`, `run_id`, `stage_id` và `source_event_id`; partition/task ID có thể là `0` hoặc không áp dụng. Với worker phân tán, thiếu partition và attempt khiến điều tra lệch tải hoặc lỗi retry rất khó.

### 3.1. Phân biệt identity ổn định và identity của lần thực thi

Ví dụ `daily-paid-revenue` là **job logic**. Khi nâng code từ `v1` lên `v2`, thường giữ nguyên `job_id` và ghi `pipeline_version` riêng. Nếu đổi tên job ở mỗi lần deploy, dashboard và lịch sử vận hành khó ghép nối.

`run_id` đổi khi tạo một lần chạy mới. Cùng ngày nghiệp vụ có thể có nhiều `run_id`:

| `job_id` | `logical_date` | `run_id` | `run_attempt` | Lý do |
|---|---|---|---:|---|
| daily-paid-revenue | 2026-11-28 | run-A | 1 | Lịch hằng ngày |
| daily-paid-revenue | 2026-11-28 | run-A | 2 | Retry trong cùng run theo quy ước |
| daily-paid-revenue | 2026-11-28 | run-B | 1 | Backfill để sửa báo cáo |

Nếu công cụ lập lịch luôn tạo run mới khi retry, ghi thêm `parent_run_id`, `retry_of_run_id` hoặc `execution_group_id` để giữ quan hệ. **Không ép công cụ ngoài tuân theo ID model tưởng tượng**; xây một lớp ánh xạ rõ ràng từ ID của scheduler về quy ước nội bộ.

### 3.2. Khóa định danh tổng hợp phải bao gồm phạm vi

`partition_id=3` tự nó không định danh được một tác vụ. Một task cần phân biệt ít nhất:

```text
(environment, job_id, run_id, run_attempt,
 stage_id, partition_epoch, partition_id, task_attempt)
```

Nếu scheduler sinh `task_execution_id` duy nhất toàn cục, có thể dùng nó làm khóa truy vấn trực tiếp, còn các trường trên dùng để xác định ngữ cảnh. ID dạng UUID giúp giảm nguy cơ trùng, nhưng vẫn phải lưu và validate quan hệ: **UUID ngẫu nhiên không cho biết task thuộc job nào**.

Nên tách **ID logic** khỏi **vị trí vật lý**. Worker `worker-7`, hostname hoặc container ID có thể thay đổi sau restart hoặc autoscaling. Chúng là thông tin triển khai hữu ích để chẩn đoán, không nên được sử dụng làm danh tính ổn định của một phần dữ liệu.

## 4. Quy tắc sinh và truyền ID

### 4.1. Sinh ID ở ranh giới thích hợp

- `job_id`: cấp khi định nghĩa công việc, giữ ổn định trong namespace.
- `run_id`: cấp một lần khi lịch chạy được khởi tạo; ghi vào metadata run trước khi bắt đầu phân phối task.
- `run_attempt`: tăng khi chạy lại phiên theo chính sách điều phối, không tự tạo run mới trong từng method.
- `stage_id`: đặt tên theo bước có ý nghĩa như `read-orders`, `normalize`, `join-catalog`, `aggregate-revenue`, `write-report`.
- `partition_id`: do kế hoạch chia việc cấp; được hiểu cùng `stage_id` và `partition_epoch`.
- `task_attempt`: tăng khi retry cùng task; một attempt cần có trạng thái thành công/thất bại.
- `source_event_id`: lấy từ hợp đồng nguồn hoặc định danh sự kiện ổn định; không thay bằng UUID mới mỗi lần đọc lại cùng sự kiện.

Nếu cần ID dạng UUID, Java 17 có `UUID.randomUUID()`. Với ID cần sắp xếp theo thời gian như ULID/UUID phiên bản hỗ trợ, phải chọn thư viện/chuẩn có triển khai và kiểm tra thật, không tự tạo chuỗi bằng cách nối timestamp và counter chưa được đồng bộ.

### 4.2. Truyền context qua API rõ ràng

Truyền đối tượng context bất biến qua các stage giúp code dễ kiểm thử và giảm nguy cơ quên ID. Trong xử lý bất đồng bộ, không nên chỉ dựa vào biến toàn cục hay `ThreadLocal`: cùng một event có thể được tiếp tục ở thread khác; thread pool còn tái sử dụng thread giữa các job.

Ví dụ cấu trúc:

```text
RunContext(jobId, runId, runAttempt, pipelineVersion, logicalDate)
     |
     +-- TaskContext(stageId, partitionEpoch, partitionId, taskAttempt)
           |
           +-- RecordContext(sourceEventId, sourcePosition)
```

Khi chuyển từ `normalize` sang `aggregate`, giữ `run_id` nhưng thay `stage_id` và có thể thay `partition_id` vì dữ liệu được shuffle/repartition. Khi retry task, giữ `run_id`/`stage_id`/partition logic và đổi `task_attempt`. Khi backfill tạo run mới, giữ ngày nghiệp vụ nhưng đổi `run_id`.

## 5. Định danh phân vùng: đừng nhầm phân vùng nguồn với phân vùng tính toán

Trong pipeline phân tán có thể đồng thời tồn tại:

1. **Source partition:** phân vùng Kafka/topic, file shard hoặc bucket đầu vào; thường đi kèm offset, file path và vị trí record.
2. **Compute partition:** phần việc do engine giao cho task xử lý ở stage cụ thể; sau `groupBy` hoặc join có thể được phân vùng lại.
3. **Sink partition:** phân đoạn lưu đầu ra, chẳng hạn `business_date=2026-11-28` hoặc bucket/partition bảng.

Các ID này **không nhất thiết bằng nhau**.

Ví dụ:

```text
Nguồn:
  topic=orders, source_partition=2, offset=804, event_id=evt-128

Stage normalize:
  partition_epoch=1, compute_partition=3, task_attempt=1

Stage aggregate-by-customer:
  repartition theo customer_id
  partition_epoch=2, compute_partition=11, task_attempt=2

Đích:
  table=revenue_daily, business_date=2026-11-28
```

Nếu người vận hành chỉ hỏi “partition 2 bị lỗi”, câu hỏi vẫn mơ hồ: là phân vùng topic nguồn, phân vùng tính toán hay phân vùng bảng? Nên dùng tên đầy đủ `source_partition`, `compute_partition`, `sink_partition`.

### 5.1. Resharding, autoscaling và retry

Khi tăng số partition từ 8 lên 16, cùng một khóa có thể đổi sang partition khác. Không dùng `(stage_id, partition_id)` làm định danh **vĩnh viễn** của một khách hàng hay sự kiện. Cần metadata về phiên bản kế hoạch, quy tắc hash, khóa phân vùng và thời điểm thay đổi. Các phép đối soát nên dựa trên ID nguồn/khóa nghiệp vụ, không dựa trên giả định partition không bao giờ đổi.

Nếu task `aggregate/partition=11` lỗi và chạy lại trên worker mới, log có thể xuất hiện hai attempt cho cùng một logical partition. Đây là hành vi vận hành bình thường khi hệ thống hỗ trợ retry. Để biết attempt nào được commit, cần trạng thái/commit token hoặc thông tin xác nhận của sink; **thời điểm kết thúc task không tự chứng minh dữ liệu đã commit**.

## 6. Định danh công đoạn: stage logic và bước vật lý

**Stage logic** gắn với mục đích nghiệp vụ: `read`, `normalize`, `filter`, `join`, `aggregate`, `write`. Một stage logic có thể được engine triển khai thành nhiều bước vật lý hoặc gộp nhiều phép toán lại.

| Khái niệm | Định nghĩa | Dùng để làm gì? |
|---|---|---|
| `stage_id` | Tên bước xử lý có ý nghĩa và có quản lý phiên bản | Dashboard, tìm lỗi, thống kê theo bước |
| `operator_id` | Định danh phép toán vật lý trong engine nếu có | Phân tích CPU, shuffle, backpressure |
| `task_execution_id` | Lượt thực thi task trên một worker | Chẩn đoán retry và worker failure |
| `stage_version` | Phiên bản hợp đồng/logic của bước | So sánh kết quả giữa các đợt triển khai |

Ví dụ thay `join-catalog` từ join trong bộ nhớ sang lookup từ database có thể giữ `stage_id` nếu trách nhiệm nghiệp vụ không đổi, đồng thời ghi `pipeline_version` và `operator_id` khác. Ngược lại, nếu tách một bước `normalize` thành hai bước riêng, nên cập nhật sơ đồ stage và ánh xạ lịch sử quan sát.

**Đừng biến stage ID thành tên method Java.** Refactor method không nhất thiết thay đổi ý nghĩa của công đoạn; stage ID nên phản ánh bước có ích để truy vết và đối soát.

## 7. Structured logs: đọc được chuỗi xử lý và retry

### 7.1. Trường tối thiểu trong log

Một dòng log cho task hoàn thành có thể có dạng JSON:

```json
{
  "timestamp": "2026-11-29T02:15:18Z",
  "level": "INFO",
  "event": "stage_task_completed",
  "environment": "prod",
  "job_id": "daily-paid-revenue",
  "run_id": "1d2f7c62-9f48-4c93-a13e-7a7e676f4c10",
  "run_attempt": 1,
  "pipeline_version": "git:4e9a0d2",
  "logical_date": "2026-11-28",
  "stage_id": "normalize",
  "partition_epoch": 1,
  "partition_id": 3,
  "task_attempt": 2,
  "input_records": 12000,
  "output_records": 11850,
  "invalid_records": 150,
  "duration_ms": 820,
  "status": "SUCCEEDED"
}
```

Kết quả này cho phép đặt câu hỏi chính xác: “Tại sao `normalize` partition 3 của run X cần attempt 2?”, rồi tìm log `stage_task_failed` ở attempt 1. Đồng thời thấy rõ tỷ lệ record bị loại là `150 / 12.000 = 1,25%`.

Các nguyên tắc ghi log:

- Dùng **cùng tên field và kiểu dữ liệu** giữa các stage; `partition_id` là số hoặc chuỗi theo một contract nhất quán.
- Đặt tên event theo trạng thái `started`, `completed`, `failed`, `retried`, `checkpoint_committed`; giữ cả `error_code` và thông điệp gọn khi lỗi.
- Ghi `start_time`, `end_time`, `duration_ms` với ngữ nghĩa rõ. Dùng đồng hồ monotonic như `System.nanoTime()` để đo elapsed trong JVM; dùng `Instant` để ghi thời điểm.
- Không log tràn toàn bộ payload người dùng, token, bí mật hoặc thông tin nhạy cảm. Với record lỗi, ưu tiên `source_event_id`, `source_position`, loại lỗi và dấu vết đủ để tra về kho dữ liệu có phân quyền.
- Tránh ghi một log cho từng record ở mức tải lớn nếu không cần; dùng log theo batch/task/cửa sổ, sampling có chủ đích và dead-letter record phù hợp.
- Ghi rõ schema/version của log nếu đội vận hành cần bảo đảm khả năng truy vấn lâu dài.

### 7.2. Log bổ sung khi có lỗi

Ví dụ log lỗi có thể chứa:

```json
{
  "event": "stage_task_failed",
  "job_id": "daily-paid-revenue",
  "run_id": "1d2f7c62-9f48-4c93-a13e-7a7e676f4c10",
  "stage_id": "normalize",
  "partition_epoch": 1,
  "partition_id": 3,
  "task_attempt": 1,
  "source_event_id": "evt-128",
  "source_stream": "orders",
  "source_partition": 2,
  "source_offset": 804,
  "error_code": "INVALID_UNIT",
  "retryable": false
}
```

Một record bị lỗi dữ liệu như `INVALID_UNIT` thường cần xử lý theo hợp đồng chất lượng dữ liệu, có thể đưa vào vùng cách ly. Nếu lỗi do dịch vụ phụ thuộc timeout, `retryable` có thể là true theo chính sách đã công bố. **Không dựa vào retry của toàn partition để “sửa” dữ liệu sai schema** nếu kết quả chỉ là xử lý lại mãi cùng record.

## 8. Metric: gắn nhãn sao cho quan sát được mà không nổ cardinality

Log và trace có thể mang ID cụ thể; **metric không nên gắn mọi ID làm label**.

| Metric | Nhãn phù hợp (ví dụ) | Nhãn thường gây nổ cardinality |
|---|---|---|
| `pipeline_events_total` | `job_id`, `stage_id`, `result` | `event_id`, `run_id` |
| `stage_duration_seconds` | `job_id`, `stage_id`, `result` | `task_execution_id` |
| `pipeline_queue_depth` | `job_id`, `stage_id` | ID từng record |
| `pipeline_retries_total` | `job_id`, `stage_id`, `error_class` | Toàn bộ exception message |
| `pipeline_lag_seconds` | `job_id`, `source_stream`, nhóm partition **có kiểm soát** | Partition động không giới hạn, ID request |

Với hệ thống có nhiều job khác nhau, ngay cả `job_id` cũng cần quản lý số lượng; các nhãn `run_id`, `source_event_id`, `customer_id` tăng gần như không giới hạn theo thời gian. Một metric có 6 nhãn, mỗi nhãn hàng nghìn giá trị, có thể tạo lượng chuỗi thời gian vượt ngân sách lưu trữ/truy vấn.

Cách sử dụng:

- Dashboard và alert dùng **metric tổng hợp, nhãn cardinality thấp**.
- Khi có alert, chuyển sang **log theo `run_id`, `stage_id`, `partition_id`** hoặc trace liên quan để tìm nguyên nhân.
- Truy vấn một run đặc biệt nên dùng log store hoặc hệ thống quản lý run; không tạo một time series mới cho mỗi run.
- Nếu cần theo dõi partition, biết rõ số partition, churn và ngân sách cardinality; có thể chọn top partition nóng, histogram hoặc bảng trạng thái vận hành riêng.

Ví dụ các công thức:

\[
\text{invalid\_rate} =
\frac{\text{invalid\_records}}{\text{input\_records}}
\]

\[
\text{retry\_rate} =
\frac{\text{retry\_attempts}}{\text{logical\_tasks}}
\]

Cần ghi rõ tử/mẫu số: tần suất retry tính theo **attempt** khác số task có ít nhất một lần retry. Counter task thành công cũng khác số bản ghi đã commit ở đích.

## 9. Trace: kết nối các công đoạn khi xử lý không đồng bộ

Một trace có thể liên kết các span:

```text
trace_id = a234...
|
+-- span: consume(source=orders)
    +-- span: normalize(stage=normalize)
    +-- span: lookup-reference(stage=join-catalog)
    +-- span: aggregate(stage=aggregate-revenue)
    +-- span: sink-commit(stage=write-report)
```

Các thuộc tính span hữu ích: `job_id`, `run_id`, `stage_id`, `task_execution_id`, `partition_id`, `source_stream` và số lượng dữ liệu. `trace_id` **không thay thế `run_id`**: một run có thể gồm hàng triệu event và nhiều trace; một trace có thể đại diện một batch nhỏ, một event được lấy mẫu hoặc một lần ghi sink.

Với xử lý qua broker/queue, cần chuyển trace context nếu giao thức hỗ trợ. Quan hệ giữa event được phát trước đó và event được tiêu thụ sau có thể được biểu diễn bằng parent-child hoặc **span link**, tùy topology và ngữ nghĩa batch. Không nên ép hàng triệu event vào một trace khổng lồ chỉ vì chúng cùng thuộc run.

Traces thường có sampling để kiểm soát chi phí; **không thể coi thiếu span là bằng chứng event không được xử lý**. Những phép xác nhận bắt buộc cho số lượng/tính đúng nên dựa trên log trạng thái, metadata run, checksum và đối soát dữ liệu.

## 10. Java 17: mang RunContext và TaskContext xuyên pipeline

Ví dụ Java sau dùng các `record` bất biến để truyền context. Đầu vào gồm 5 event (trong đó một event bị phát lại), được chuẩn hóa và cộng tiền theo khách hàng bằng Java Collections. Log theo task giúp quan sát **công đoạn nào**, **partition nào**, **attempt nào** đã xử lý bao nhiêu record.

Ví dụ chỉ chạy trong một JVM và một partition logic để dễ theo dõi. Việc chống ghi trùng qua restart và nhiều worker phải được xử lý ở ranh giới state/sink bền vững; `HashSet` trong bộ nhớ chỉ loại bản phát lại **trong lần gọi hiện tại**.

```java
import java.time.Instant;
import java.time.LocalDate;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.UUID;

public class PipelineIdentityDemo {
    record RunContext(
            String jobId,
            String runId,
            int runAttempt,
            String pipelineVersion,
            LocalDate logicalDate) {}

    record TaskContext(
            RunContext run,
            String stageId,
            int partitionEpoch,
            int partitionId,
            int taskAttempt) {}

    record SourceEvent(
            String eventId,
            String customerId,
            long amountCents,
            int sourcePartition,
            long sourceOffset) {}

    record StageResult(
            long input,
            long accepted,
            long duplicates,
            long totalCents,
            Map<String, Long> byCustomer) {}

    static void log(
            TaskContext context, String event,
            long input, long output, long duplicates) {
        RunContext run = context.run();
        System.out.printf(Locale.ROOT,
                "time=%s event=%s job_id=%s run_id=%s "
                + "run_attempt=%d version=%s logical_date=%s "
                + "stage_id=%s partition_epoch=%d partition_id=%d "
                + "task_attempt=%d input=%d output=%d duplicates=%d%n",
                Instant.now(), event, run.jobId(), run.runId(),
                run.runAttempt(), run.pipelineVersion(), run.logicalDate(),
                context.stageId(), context.partitionEpoch(),
                context.partitionId(), context.taskAttempt(),
                input, output, duplicates);
    }

    static StageResult process(
            List<SourceEvent> events, TaskContext task) {
        log(task, "task_started", events.size(), 0, 0);

        Set<String> seenEventIds = new HashSet<>();
        Map<String, Long> totals = new HashMap<>();
        long accepted = 0;
        long duplicateCount = 0;
        long sum = 0;

        for (SourceEvent source : events) {
            if (!seenEventIds.add(source.eventId())) {
                duplicateCount++;
                continue;
            }
            if (source.amountCents() < 0) {
                throw new IllegalArgumentException(
                        "Negative amount for event " + source.eventId());
            }
            accepted = Math.addExact(accepted, 1);
            sum = Math.addExact(sum, source.amountCents());
            totals.merge(source.customerId(),
                    source.amountCents(), Math::addExact);
        }

        StageResult result = new StageResult(
                events.size(), accepted, duplicateCount, sum,
                Map.copyOf(totals));
        log(task, "task_completed", result.input(),
                result.accepted(), result.duplicates());
        return result;
    }

    public static void main(String[] args) {
        RunContext run = new RunContext(
                "daily-paid-revenue",
                UUID.randomUUID().toString(),
                1,
                "example-v1",
                LocalDate.parse("2026-11-28"));

        // Một lượt chạy: cùng run_id, stage/partition/attempt cụ thể.
        TaskContext aggregateTask = new TaskContext(
                run, "aggregate-by-customer", 1, 0, 1);

        List<SourceEvent> source = List.of(
                new SourceEvent("evt-1", "C1", 1000, 0, 10),
                new SourceEvent("evt-2", "C1", 500, 0, 11),
                new SourceEvent("evt-3", "C2", 700, 0, 12),
                new SourceEvent("evt-4", "C2", 300, 0, 13),
                new SourceEvent("evt-3", "C2", 700, 0, 12));

        StageResult result = process(source, aggregateTask);

        if (result.input() != 5 || result.accepted() != 4
                || result.duplicates() != 1 || result.totalCents() != 2500
                || !result.byCustomer().equals(Map.of(
                        "C1", 1500L, "C2", 1000L))) {
            throw new AssertionError("Unexpected aggregation result");
        }

        // Giả lập retry cùng logical task.
        TaskContext retry = new TaskContext(
                run, "aggregate-by-customer", 1, 0, 2);
        log(retry, "task_retry_scheduled", 0, 0, 0);
        // Không chạy process() lần nữa để ghi ra sink:
        // retry thực tế phải đi kèm chính sách commit/idempotency.

        System.out.println("PASS: context and aggregation verified");
    }
}
```

### Vì sao code truyền đủ ngữ cảnh?

1. `RunContext` được tạo một lần, có `job_id` ổn định và `run_id` mới cho lần thực thi. `logicalDate` được lưu riêng vì cùng ngày có thể được backfill nhiều lần.
2. `TaskContext` chứa `stage_id`, `partition_epoch`, `partition_id`, `task_attempt`, giúp tìm một task cụ thể.
3. `SourceEvent` giữ `eventId` và vị trí nguồn. Hai lần xuất hiện `evt-3` có cùng `sourceOffset` trong ví dụ, nên có thể nhận diện đây là bản phát lại.
4. `HashSet` loại bản phát lại trong **một lần gọi process**, còn `Math.addExact` tránh tràn số khi cộng tiền.
5. Log `task_started`/`task_completed` có cùng khóa ngữ cảnh nên có thể ghép thành một vòng đời thực thi; mã có thể bổ sung `task_failed` trong `catch` tại ranh giới điều phối.
6. `taskAttempt=2` minh họa retry: giữ nguyên `run_id`, thay attempt. Nếu chạy lại và commit kết quả lần nữa không kiểm tra, có thể bị **ghi đôi** dù log phân biệt được hai attempt.

Đây là ví dụ nhận diện và quan sát; code chưa xử lý dữ liệu thiếu ID, xung đột ID với payload khác nhau, nhiều partition đồng thời, transaction ở sink hoặc khôi phục state. Khi mở rộng, cần validate dữ liệu nguồn và ID trước khi cho vào tập `seenEventIds`, thêm trạng thái run/task và chính sách commit.

## 11. Retry, replay, backfill: ID nào giữ và ID nào đổi?

| Tình huống | ID nên giữ | ID có thể đổi | Điều cần kiểm chứng |
|---|---|---|---|
| Retry task sau timeout | Job, run, stage, partition logic, ID nguồn | `task_attempt`, worker, `task_execution_id` | Không commit đôi |
| Restart process streaming trong cùng phiên điều phối | Job, các ID nguồn và khóa nghiệp vụ | Process/worker ID, có thể run/attempt theo engine | Khôi phục offset/state đúng |
| Tạo run backfill cho một ngày cũ | Job, logical date, ID sự kiện nguồn | `run_id`, version, thời điểm chạy | Đầu ra không thành hai bản ghi nghiệp vụ |
| Repartition sau scale | Job, run, ID nguồn | `partition_id`, `partition_epoch`, worker | Không mất/double count dữ liệu |
| Source phát lại cùng event | `source_event_id` hoặc vị trí source ổn định | ID của lần giao nhận/log/trace | Dedup/idempotency theo hợp đồng |
| Cập nhật một sự kiện đã phát | Khóa thực thể/ID sự kiện logic theo hợp đồng | Version event, offset, thời điểm cập nhật | Xử lý upsert/retraction chính xác |

### 11.1. Phân biệt khóa idempotency với ID của lần chạy

Giả sử một event thanh toán được xử lý ở run A, rồi lại xuất hiện trong run B vì backfill. Nếu tạo khóa ghi đích là `(run_id, event_id)`, cùng một sự kiện được phép ghi hai lần vì `run_id` khác nhau. Điều này có thể đúng cho **bảng lịch sử chạy**, nhưng thường sai cho **bảng trạng thái nghiệp vụ hiện tại**.

Thiết kế phụ thuộc loại đầu ra:

- **Run history:** khóa gồm `run_id` để giữ kết quả của từng lần chạy phục vụ audit.
- **Business projection:** khóa ổn định theo thực thể/metric/ngày nghiệp vụ và version quy tắc đã định, ví dụ `(customer_id, business_date)`; ghi theo upsert/replace nguyên tử hoặc kiểm soát revision.
- **Event deduplication:** dùng `source_event_id` đủ mạnh trong namespace nguồn, hoặc khóa vị trí `(source_stream, source_partition, source_offset)` khi semantics của connector bảo đảm tính duy nhất phù hợp.

Khóa vị trí log chỉ nhận diện một **lần ghi vào log**: cùng nghiệp vụ có thể được producer ghi lại ở offset mới. Nếu cần chống trùng **sự kiện nghiệp vụ**, phải có event/business ID ổn định hoặc chính sách suy luận tương đương.

**Exactly-once không xuất hiện chỉ vì có ID.** Cần cam kết tại các ranh giới nguồn/state/sink: transaction, idempotent write, checkpoint, offset commit, hoặc cơ chế bù trừ phù hợp. ID giúp xác định trùng lặp và đối soát; cơ chế lưu trữ/xử lý mới quyết định side effect có được áp dụng đúng một lần hay không.

### 11.2. Khi nào cần parent_run_id?

Nếu một job được chạy lại để chữa lỗi ở báo cáo, nên lưu quan hệ `parent_run_id` hoặc `backfill_of_run_id`. Khi điều tra, có thể trả lời:

- Run nào đã tạo bản công bố ban đầu?
- Run nào là bản sửa dữ liệu?
- Bộ kết quả nào đang được xem là bản có hiệu lực?
- Cả hai dùng cùng nguồn và cùng phiên bản transform hay không?

Nếu run B lấy dữ liệu từ snapshot khác hoặc code version mới, cần lưu snapshot ID và version. Hai lần chạy cùng ngày nhưng khác dữ liệu vào **không bắt buộc ra cùng kết quả**; đối soát phải xét bối cảnh.

## 12. Liên kết ID với lineage, trạng thái và chất lượng dữ liệu

Một bản ghi kết quả như `revenue_daily(customer_id=C1, business_date=2026-11-28, amount_cents=1500)` có thể kèm:

```text
business_key = (C1, 2026-11-28)
produced_by_run_id = <run_id>
pipeline_version = <version>
source_snapshot_id = <snapshot_id>
source_offset_range = <range hoặc manifest>
stage_id = aggregate-by-customer
committed_at = <Instant>
```

Một bảng metadata run hữu ích:

| Trường | Mục đích |
|---|---|
| `job_id`, `run_id`, `run_attempt` | Định danh thực thi |
| `scheduled_at`, `started_at`, `finished_at` | Dòng thời gian |
| `logical_date` hoặc `window_start/end` | Dữ liệu nghiệp vụ được xử lý |
| `input_snapshot` hoặc offset range | Đầu vào có thể tái dựng |
| `pipeline_version`, config hash | Quy tắc transform có hiệu lực |
| `status` | `QUEUED/RUNNING/SUCCEEDED/FAILED/CANCELLED` |
| `input_count`, `accepted_count`, `invalid_count` | Kiểm tra chất lượng |
| `output_count`, `checksum`/`totals` | Đối soát kết quả |
| `error_code`, `failure_stage` | Điều tra lỗi |
| `parent_run_id` (nếu có) | Liên hệ retry/backfill/repair |

**Dấu vết lineage nên bám theo ranh giới dữ liệu quan trọng**, không chỉ theo run. Một bước join có thể tạo một bản ghi từ nhiều bản ghi nguồn; một bước aggregate có thể gộp hàng triệu sự kiện thành một hàng. Không thể luôn lưu một `source_event_id` duy nhất cho output tổng hợp. Thay vào đó dùng manifest/snapshot/offset range và quy tắc ánh xạ, hoặc lineage ở cấp nhóm khi khả thi.

Các chỉ số đầu vào và đầu ra cũng phải hiểu đúng **grain**. Sau join một-nhiều, `output_count > input_count` không luôn là lỗi; sau filter, `output_count < input_count` có thể là kỳ vọng. Metadata cần lưu **tỷ lệ biến đổi theo contract**, không chỉ yêu cầu số lượng bằng nhau ở mọi stage.

## 13. Điều tra sự cố bằng ID: ví dụ từng bước

Tình huống: dashboard báo doanh thu ngày `2026-11-28` thấp hơn dự kiến.

1. **Tìm job và logical date:** truy vấn metadata `job_id=daily-paid-revenue`, `logical_date=2026-11-28`.
2. **Xác định run đang được công bố:** tránh chọn nhầm run thử nghiệm hoặc backfill cũ; xem trạng thái commit và phiên bản output.
3. **Truy theo run_id:** tìm `input_count`, `invalid_count`, `output_count`, `checksum`, `pipeline_version`; đối soát giữa các stage.
4. **Tìm stage tạo độ lệch:** nếu `normalize` loại nhiều dữ liệu, xem `error_code` và nguồn; nếu join nhân đôi hay thiếu dữ liệu, soát khóa và fan-out.
5. **Khoanh vùng partition:** xem top partition nhiều lỗi/lag và log của `(stage_id, partition_epoch, partition_id)`, rồi so sánh các `task_attempt`.
6. **Truy sự kiện nguồn:** dùng `source_event_id` hoặc `source_stream/partition/offset` trên bản ghi lỗi; đối chiếu payload đúng quyền truy cập và schema version.
7. **Kiểm tra retry/commit:** phân biệt attempt thành công nhưng chưa commit với attempt ghi đích thành công; điều tra duplicate sau replay.
8. **Chọn phương án sửa:** chỉnh dữ liệu/quy tắc rồi tạo run backfill với quan hệ run gốc, giữ lineage và công bố kết quả mới theo cơ chế ghi đè có kiểm soát.
9. **Xác minh:** so sánh checksum/tổng theo nhóm, trạng thái run, số record lỗi và metric trước khi đóng sự cố.

Cùng cách truy vết này áp dụng cho **độ trễ**: từ alert queue/lag, tìm `stage_id` nóng, lọc run/partition, xem thời gian xử lý, GC, kích thước state, watermark, retry và thời gian sink commit. ID giúp nối dữ liệu giữa log, trace, metric và metadata, biến “pipeline chậm” thành vị trí xử lý có thể kiểm chứng.

## 14. Các sai lầm thiết kế thường gặp

| Sai lầm | Hệ quả | Giải pháp |
|---|---|---|
| Chỉ log message, thiếu `run_id`/`stage_id` | Không phân biệt các lần chạy | Chuẩn hóa context khi bắt đầu run |
| Dùng `business_date` làm `run_id` | Không phân biệt run gốc và backfill | Dùng run ID riêng và logical date riêng |
| Dùng `partition_id` độc lập | Nhầm compute partition với source partition | Gắn scope stage/run/epoch |
| Tạo `source_event_id` mới mỗi retry | Không thể nhận ra replay | Giữ ID sự kiện nguồn ổn định |
| Dùng `run_id` trong idempotency key nghiệp vụ | Backfill dễ tạo dữ liệu trùng | Thiết kế business key phù hợp đầu ra |
| Dùng tên host làm task identity | Đứt lineage sau restart | Tách logical task và worker vật lý |
| Đưa `run_id`, `event_id` làm nhãn metric | Cardinality tăng, giám sát quá tải | Đưa ID chi tiết vào log/trace |
| Trộn `trace_id` với `run_id` | Trace quá lớn hoặc bỏ sót event | Dùng trace cho chuỗi/span có phạm vi rõ |
| Không lưu pipeline version và input snapshot | Không tái dựng được kết quả | Gắn version, snapshot, cấu hình |
| Chỉ dựa vào trạng thái `COMPLETED` của task | Có thể chưa commit đích hoặc ghi đôi | Theo dõi commit/transaction riêng |
| Đếm output sau join như số event nguồn | Sai báo cáo chất lượng | Định nghĩa grain tại mỗi stage |
| Dùng `ThreadLocal` mà không truyền qua async | Mất context hoặc rò ID giữa task | Context bất biến, propagation rõ ràng |

## 15. Bài tập thực hành có đáp án

### Đề bài

Một job `inventory-hourly` xử lý cửa sổ nghiệp vụ từ `10:00` đến trước `11:00` UTC. Nó có:

- Run `R-001`, `pipeline_version=v3`.
- Stage `read` chia thành source partitions `0` và `1`.
- Stage `aggregate` phân theo khóa sản phẩm vào compute partitions `0` và `1`.
- Task `aggregate/partition=1` lỗi ở attempt 1, hoàn thành ở attempt 2.
- Cùng source event `E-77` xuất hiện trong cả hai attempt do retry.
- Người vận hành tạo run `R-002` để backfill lại đúng cửa sổ đó.

Hãy trả lời:

1. Trường nào giữ nguyên khi `aggregate/partition=1` chuyển từ attempt 1 sang attempt 2?
2. Backfill có dùng lại `run_id=R-001` hay không?
3. Có thể dùng `(run_id, event_id)` để chống ghi đôi inventory hiện tại không?
4. Alert lag của compute partition 1 cần dùng ID nào để truy log?
5. `source_partition=1` có mặc nhiên bằng `compute_partition=1` không?

### Đáp án và giải thích

1. **Giữ** `job_id=inventory-hourly`, `run_id=R-001`, `stage_id=aggregate`, `partition_id=1` trong cùng `partition_epoch`; **đổi** `task_attempt` từ 1 sang 2, có thể đổi `task_execution_id` và worker. Event `E-77` vẫn là event logic cũ.
2. **Dùng run ID mới** `R-002`; giữ window id/time range. Có thể ghi `parent_run_id=R-001` và snapshot/version liên quan.
3. **Không đủ** cho projection nghiệp vụ: `R-002/E-77` khác `R-001/E-77`. Cần khóa sự kiện logic hoặc business key và cơ chế commit/idempotency phù hợp.
4. Tìm theo `job_id`, `run_id`, `stage_id=aggregate`, `partition_epoch`, `compute_partition=1`; phân biệt `task_attempt` và trạng thái commit. Host/worker là thông tin bổ sung.
5. **Không.** Source partition và compute partition thuộc hai hệ thống phân chia khác nhau; shuffle theo khóa có thể thay đổi vị trí.

### Câu hỏi mở rộng

Nếu tăng số compute partition từ 2 lên 8 giữa chừng, hãy mô tả cách lưu `partition_epoch`, checkpoint, offset nguồn và trạng thái chuyển giao để không đếm trùng hoặc mất dữ liệu. Việc mở rộng phải giữ nguyên danh tính sự kiện nguồn, trong khi identity của task vật lý và phân vùng tính toán có thể đổi.

## 16. Checklist triển khai định danh cho vận hành

- [ ] `job_id` ổn định, có namespace và chủ sở hữu rõ ràng.
- [ ] `run_id` duy nhất cho mỗi lần chạy mới; chính sách retry/run attempt được công bố.
- [ ] `logical_date`/window tách khỏi `run_id`, lưu timezone và ranh giới thời gian.
- [ ] `stage_id` ổn định trong pipeline; có version khi thay đổi logic.
- [ ] `source_partition`, `compute_partition` và `sink_partition` được phân biệt.
- [ ] `task_attempt` và `task_execution_id` giúp xác định retry, resharding và worker.
- [ ] `source_event_id` hoặc vị trí nguồn đủ ổn định để điều tra replay.
- [ ] Structured log dùng cùng tên trường và liên kết được run/stage/task.
- [ ] Metric dùng nhãn cardinality có kiểm soát; trace mang context theo phạm vi hợp lý.
- [ ] Metadata run ghi trạng thái, thời gian, version, snapshot, số lượng và checksum.
- [ ] Side effect ở sink có khóa idempotency/commit theo hợp đồng riêng.
- [ ] Đã thử điều tra một lỗi giả lập, retry, backfill và repartition để chứng minh truy vết được.

**Ghi nhớ:** `job_id` trả lời **làm công việc gì**, `run_id` trả lời **lần thực thi nào**, `stage_id` trả lời **đang ở bước nào**, `partition_id` trả lời **phần việc nào**, và `attempt` trả lời **lần thử thứ mấy**. Kết hợp các ID này với **định danh sự kiện nguồn, cửa sổ nghiệp vụ, version, log, metric, trace và trạng thái commit** giúp pipeline DATA_PROCESSING được quan sát, đối soát và vận hành đáng tin cậy từ Java Stream API đơn giản đến hệ thống batch/streaming phân tán.

