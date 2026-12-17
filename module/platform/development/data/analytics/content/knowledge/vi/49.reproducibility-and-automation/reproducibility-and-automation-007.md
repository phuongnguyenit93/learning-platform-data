# Lưu log, thời gian thực thi và thông tin lỗi của tác vụ

Một pipeline phân tích có thể kết thúc với trạng thái “failed”, nhưng thông báo đó chưa giúp người vận hành biết **bước nào lỗi, input nào bị ảnh hưởng, job đã chạy bao lâu, output nào đã được ghi, có nên retry hay phải dừng để sửa dữ liệu**. Ngược lại, một log ghi toàn bộ dataframe, câu SQL chứa thông tin nhạy cảm và token kết nối có thể khiến việc điều tra sự cố trở thành một rủi ro bảo mật.

Log tốt phải trả lời được câu hỏi vận hành mà không tiết lộ dữ liệu không cần thiết. Cần ghi **sự kiện, thời điểm, thời lượng, ngữ cảnh thực thi, trạng thái, lỗi và mối liên hệ giữa các bước** theo một cấu trúc nhất quán. Thời gian phải được đo đúng; lỗi phải được phân loại; log phải có thể tìm kiếm và liên kết với run, task, dataset, code revision và output.

Bài **“Lưu log, thời gian thực thi và thông tin lỗi của tác vụ”** thuộc chương **Tái lập và tự động hóa**, học phần **DATA_ANALYTICS**. Học phần chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu, dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ. Bài tập trung vào thiết kế logging và execution telemetry cho tác vụ phân tích, từ một script đơn giản đến pipeline nhiều bước.

**Toàn bộ tên tác vụ, dataset, thời gian, số lượng bản ghi, lỗi và log mẫu trong bài là dữ liệu hư cấu phục vụ học tập.** Không có thông tin nào được khẳng định là log, hệ thống, SLO hay quy trình vận hành thật của Rental App. Các tình huống độc lập được ghi rõ và không cộng dồn.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích log tác vụ dùng để trả lời câu hỏi vận hành nào.
2. Phân biệt logs, metrics, traces và audit records.
3. Thiết kế structured logs với timestamp, severity, event, run ID và task ID.
4. Chọn đúng thời điểm UTC và timezone hiển thị.
5. Phân biệt wall-clock duration, CPU time, queue time và I/O wait.
6. Đo thời lượng bằng monotonic clock thay vì lấy hiệu hai wall-clock timestamps.
7. Ghi start, progress, success, failure, retry và cancellation.
8. Liên kết log giữa parent run, child task, attempt và dataset.
9. Phân loại lỗi transient, permanent, data-quality, configuration và permission.
10. Ghi exception/stack trace hữu ích nhưng không làm lộ secrets hoặc PII.
11. Dùng Python logging và context để ghi log nhất quán.
12. Thiết kế log cho SQL, R, notebook và scheduler.
13. Tính duration từng bước và tổng thời gian pipeline.
14. Ghi row counts, bytes, freshness và quality status như telemetry.
15. Thiết kế retry có giới hạn, backoff và phân loại lỗi.
16. Phân biệt lỗi cần retry với lỗi cần dừng ngay.
17. Tạo JSON logs có thể lọc, tổng hợp và tìm kiếm.
18. Xử lý log rotation, retention, volume và concurrent writers.
19. Bảo vệ log khỏi ghi thừa dữ liệu nhạy cảm.
20. Kiểm thử log bằng success, failure và failure injection.
21. Tạo alert dựa trên tác động, không chỉ số lượng lỗi.
22. Viết runbook để điều tra và khôi phục tác vụ.
23. Đánh giá execution time bằng percentile và baseline.
24. Phân biệt job thành công về kỹ thuật với dữ liệu đạt chất lượng.
25. Hoàn thành bài tập và tự đối chiếu đáp án.

## 2. Log là gì và tại sao pipeline cần log?

**Log** là bản ghi các sự kiện xảy ra trong một ứng dụng hoặc tác vụ theo thời gian. Một log entry có thể mô tả một task bắt đầu, đọc một snapshot, phát hiện schema mismatch, retry một request hoặc hoàn tất publish output.

Trong phân tích dữ liệu, log giúp:

- Biết job đã bắt đầu/kết thúc lúc nào.
- Xác định bước nào mất nhiều thời gian.
- Phát hiện tác vụ bị treo hoặc chậm bất thường.
- Điều tra lỗi đọc dữ liệu, schema drift hoặc permission.
- Biết output nào đã được ghi và run có hoàn tất hay không.
- Liên kết sự cố với source snapshot, code commit và config.
- Hỗ trợ on-call/owner khôi phục pipeline.
- Cung cấp bằng chứng vận hành cho review và audit phù hợp.

### 2.1. Log không phải bản sao của dữ liệu

Log không nên chứa toàn bộ rows của dataframe, nội dung event hay bản dump của bảng. Log nên ghi **metadata vừa đủ** như dataset ID, row count, schema version, duration, status và error category.

Ví dụ, thay vì ghi:

~~~text
Loaded dataframe:
[user_id=..., email=..., phone=..., booking_id=...]
...
~~~

hãy ghi:

~~~json
{
  "event": "dataset_read_completed",
  "dataset_id": "bookings_snapshot_20261130_v001",
  "rows_read": 10000,
  "duration_ms": 842,
  "status": "succeeded"
}
~~~

Log mẫu trên là synthetic; không chứa row-level values.

### 2.2. Log giúp trả lời “điều gì đã xảy ra?”

Log thường là nguồn tốt để tái dựng trình tự sự kiện:

- Task nào bắt đầu trước?
- Input nào được chọn?
- Lần retry nào đã xảy ra?
- Exception đầu tiên xuất hiện ở đâu?
- Job dừng trước hay sau khi ghi output?
- Có bước nào bị skip hoặc cancelled?

Log không tự chứng minh **nguyên nhân gốc**. Một exception là dấu hiệu/triệu chứng; điều tra cần kết hợp code, data, config, dependencies và môi trường.

## 3. Phân biệt logs, metrics, traces và audit records

Bốn loại telemetry liên quan nhưng có mục đích khác nhau:

| Loại | Đơn vị ghi nhận | Trả lời câu hỏi | Ví dụ |
|---|---|---|---|
| **Logs** | Sự kiện | Điều gì đã xảy ra? | schema validation failed |
| **Metrics** | Số đo theo thời gian | Bao nhiêu, nhanh/chậm thế nào? | task duration p95 |
| **Traces** | Chuỗi spans liên kết | Request/task đi qua những bước nào? | extract → transform → publish |
| **Audit records** | Hành động cần truy vết | Ai/thành phần nào đã làm gì và được phép không? | access approval, permission change |

### 3.1. Ví dụ cùng một sự cố nhìn từ bốn loại

Giả sử pipeline báo cáo weekly bookings chậm:

- **Log:** task build_weekly_metrics bắt đầu 01:10:02Z, hoàn tất 01:14:22Z.
- **Metric:** duration task là260 giây; p95 lịch sử là90 giây.
- **Trace:** extract mất10 giây, stage mất15 giây, join dimension mất220 giây, publish mất15 giây.
- **Audit:** một thay đổi quyền truy cập hoặc cấu hình nguồn được thực hiện bởi principal có thẩm quyền tại thời điểm liên quan.

Mỗi loại cung cấp một lát cắt khác nhau. Không nên cố dùng một log text dài để thay thế cả metrics, traces và audit.

### 3.2. Khi nào cần distributed tracing?

Một script một tiến trình có thể chỉ cần run ID/task ID và timing logs. Pipeline có nhiều service, queue, worker hoặc API thì trace/span IDs giúp nối các bước phân tán. Không cần triển khai tracing phức tạp nếu một correlation ID đơn giản đã giải quyết nhu cầu.

## 4. Thiết kế một log entry có cấu trúc

Một log record nên có các trường ổn định. Ví dụ:

~~~json
{
  "timestamp": "2026-12-01T01:15:02.481Z",
  "level": "INFO",
  "event": "task_started",
  "service": "booking_analytics",
  "environment": "production",
  "run_id": "booking-weekly-20261201-a1b2",
  "task_id": "build_metrics",
  "attempt": 1,
  "dataset_id": "bookings_processed_202611_v001",
  "message": "Metrics task started"
}
~~~

Các trường nên phân thành:

- **When:** timestamp, duration_ms, started_at, finished_at.
- **Severity:** level.
- **What:** event, message.
- **Where:** service, environment, host/worker nếu phù hợp.
- **Which execution:** run_id, task_id, attempt, trace_id.
- **Which data:** dataset_id, snapshot_id, schema_version.
- **Result:** status, rows_read, rows_written, quality_status.
- **Failure:** error_type, error_code, retryable, exception_class.

Không phải record nào cũng cần mọi trường. Nên có schema tối thiểu chung và trường bổ sung theo event type.

### 4.1. Event name ổn định

Dùng event names có quy ước:

- run_started
- task_started
- dataset_read_completed
- validation_failed
- task_retry_scheduled
- task_completed
- run_failed

Tránh event names thay đổi tùy câu văn như “starting now”, “start job”, “job began”. Event field phục vụ lọc/tổng hợp; message dành cho diễn giải con người.

### 4.2. Structured logs tốt hơn free-form text

Log dạng:

~~~text
Started processing bookings for December
~~~

dễ đọc nhưng khó lọc nếu mỗi người dùng cách viết khác. JSON hoặc key-value fields giúp query theo event, run_id hoặc tổng hợp duration theo task. Có thể vẫn có message tự nhiên, nhưng các trường quan trọng phải tách riêng.

### 4.3. Không tạo schema thay đổi liên tục

Chọn tên trường, type và semantics ổn định. duration_ms luôn là milliseconds; không có lúc là giây. timestamp luôn theo ISO 8601 UTC; không có record dùng local time thiếu offset. Nếu đổi schema, version và migrate consumer.

## 5. Severity levels: INFO, WARNING, ERROR và CRITICAL

Severity mô tả mức độ quan trọng của sự kiện, không phải mức cảm xúc của người viết.

| Level | Khi dùng | Ví dụ |
|---|---|---|
| **DEBUG** | Chi tiết hỗ trợ chẩn đoán, thường tắt ở production | Chọn partition nào |
| **INFO** | Tiến trình bình thường, mốc quan trọng | Run started/completed |
| **WARNING** | Bất thường cần chú ý nhưng chưa làm task thất bại | Retry thành công, lag tăng gần ngưỡng |
| **ERROR** | Một task/action thất bại | Schema validation failed |
| **CRITICAL** | Sự cố nghiêm trọng ảnh hưởng lớn, cần escalation ngay | Nhiều pipeline trọng yếu dừng, dữ liệu nhạy cảm bị lộ |

### 5.1. Severity không phải status

Một WARNING có thể xuất hiện trong run cuối cùng succeeded sau khi retry. Một ERROR ở task có thể làm parent run failed. Không suy status của run chỉ từ level của một log entry.

### 5.2. Không ghi mọi thứ là ERROR

Nếu retry thành công, record retry_succeeded có thể là WARNING hoặc INFO tùy policy; không cần log một ERROR mới cho mỗi lần thử vô hại. Ngược lại, đừng hạ lỗi làm hỏng dữ liệu thành INFO để dashboard trông xanh.

### 5.3. DEBUG cần kiểm soát

DEBUG có thể tạo log volume lớn. Chỉ bật tạm thời, giới hạn scope/thời gian và kiểm tra không chứa PII/secrets. Cấu hình log level không được cho phép người dùng không có quyền bật verbose logging trên dữ liệu nhạy cảm.

## 6. Timestamp: thời điểm sự kiện và timezone

Timestamp phải đủ rõ để so sánh các máy/worker khác nhau.

### 6.1. Dùng UTC trong telemetry

Một log timestamp nên có timezone rõ, thường chuẩn hóa UTC:

~~~text
2026-12-01T01:15:02.481Z
~~~

Z chỉ UTC. Khi hiển thị cho người vận hành tại một địa phương, chuyển sang timezone phù hợp ở lớp trình bày; không bỏ offset trong dữ liệu gốc.

### 6.2. Phân biệt các mốc thời gian

| Field | Ý nghĩa |
|---|---|
| event_timestamp | Lúc sự kiện log được phát sinh |
| task_started_at | Thời điểm task bắt đầu |
| task_finished_at | Thời điểm task kết thúc |
| source_as_of | Mốc dữ liệu nguồn được xem là đầy đủ |
| extracted_at | Lúc snapshot được trích |
| event_time | Thời điểm sự kiện nghiệp vụ xảy ra |
| logged_at | Lúc hệ thống logging nhận record, nếu khác event timestamp |

Không dùng logged_at thay event_time. Một event có thể đến trễ; log ingestion có thể đến sau task event.

### 6.3. Đồng hồ hệ thống có thể bị điều chỉnh

Wall clock có thể nhảy do NTP correction, VM clock hoặc cấu hình máy. Vì vậy:

- Dùng UTC wall-clock cho timestamp có ý nghĩa lịch.
- Dùng monotonic clock cho elapsed duration.
- Không lấy timestamp của hai máy khác nhau rồi giả định đồng hồ đồng bộ tuyệt đối.
- Trong distributed tracing, ghi clock skew/trace context khi nền tảng hỗ trợ.

## 7. Đo thời gian thực thi đúng cách

### 7.1. Wall-clock duration

Wall-clock duration là khoảng thời gian người dùng chờ từ lúc bắt đầu đến lúc hoàn thành. Nó bao gồm CPU, I/O wait, network, queueing, sleep/retry và các thời gian chờ khác.

Đây thường là số đo quan trọng nhất khi nói “job chạy mất bao lâu”.

### 7.2. CPU time

CPU time là thời gian CPU thực sự thực thi tiến trình/thread. Một task mất300 giây wall-clock nhưng chỉ dùng20 giây CPU có thể đang chờ network, disk, lock hoặc queue.

### 7.3. Queue time

Queue time là thời gian từ lúc task sẵn sàng đến lúc worker thực sự bắt đầu. Nếu queue time cao, tối ưu code task có thể không giải quyết vấn đề; cần xem worker capacity, concurrency và scheduler backlog.

### 7.4. I/O wait và network time

Tác vụ đọc warehouse/object storage có thể chủ yếu chờ I/O hoặc network. Ghi riêng các phase khi cần để biết bottleneck ở extract, transform hay publish.

### 7.5. Dùng monotonic clock để đo duration

Trong Python, dùng time.perf_counter() hoặc time.monotonic() cho elapsed time:

~~~python
import time

started = time.perf_counter()

# Perform a task here.

duration_seconds = (
    time.perf_counter() - started
)

duration_ms = duration_seconds * 1000
~~~

Không dùng datetime.now() - start_datetime làm phép đo duration chính xác nếu có thể dùng monotonic clock. Wall clock có thể được điều chỉnh trong khi tác vụ đang chạy.

### 7.6. Đừng chỉ log tổng duration

Một pipeline 12 phút không cho biết bước nào chậm. Ghi duration cho từng stage và cả tổng run:

| Stage | Duration giả định |
|---|---:|
| Queue wait | 30 giây |
| Extract | 45 giây |
| Validate raw | 8 giây |
| Transform | 240 giây |
| Aggregate | 75 giây |
| Publish | 22 giây |
| Tổng task execution | 390 giây |
| Tổng từ scheduled đến done | 420 giây |

Các con số trên chỉ là ví dụ; cần phân biệt tổng execution390 giây và queue+execution420 giây. Không cộng duration các task chạy song song rồi gọi đó là wall-clock duration của pipeline.

## 8. Ghi start, progress, completion và failure

Một task nên có các mốc sự kiện có thể đối chiếu:

1. task_queued — đã được đưa vào queue.
2. task_started — worker bắt đầu thực thi.
3. task_progress — mốc tiến trình có ý nghĩa, không spam.
4. task_completed — hoàn tất thành công.
5. task_failed — kết thúc thất bại.
6. task_retry_scheduled — sẽ thử lại.
7. task_cancelled — bị hủy có chủ đích.

### 8.1. Start event

Nên ghi run/task IDs, attempt, snapshot/config reference và timestamp. Không log toàn bộ config nếu có secrets hoặc quá nhiều trường không liên quan.

### 8.2. Progress event

Progress nên có ý nghĩa và tần suất kiểm soát. Ví dụ “processed partition 3/12” hoặc “validated 8/10 datasets”. Không log mỗi row hoặc mỗi vòng lặp triệu lần.

### 8.3. Completion event

Ghi status, duration, row counts/bytes khi hữu ích, output IDs và validation result. Nếu task thành công nhưng quality status warning, cần thể hiện riêng.

### 8.4. Failure event

Ghi failure stage, error category/code, exception class, retryability, attempt, elapsed time và tác động tới output. Stack trace nên được giữ ở nơi kiểm soát và đã loại secrets/PII nếu cần.

### 8.5. Không tạo event completion giả

Nếu task dừng trước publish, không ghi task_completed như thể đã tạo output hoàn chỉnh. Dùng task_failed hoặc task_partial, ghi rõ output nào tồn tại và consumer có được phép dùng không.

## 9. Run ID, task ID, attempt và correlation

Một pipeline gồm nhiều task cần các định danh chung để tìm toàn bộ log của cùng một lần chạy.

| ID | Phạm vi | Ví dụ |
|---|---|---|
| run_id | Một lần chạy toàn pipeline | booking-weekly-20261201-a1b2 |
| task_id | Một bước logic trong pipeline | build_metrics |
| attempt | Lần thử của task | 1, 2, 3 |
| parent_task_id | Task gọi hoặc phụ thuộc | transform_events |
| trace_id | Chuỗi xử lý phân tán | trace của một run/request |
| span_id | Một đoạn xử lý trong trace | span của query |
| dataset_id | Dataset logic | bookings_processed_v001 |
| snapshot_id | Bản dữ liệu cụ thể | bookings_asof_20261130_v001 |

### 9.1. Vì sao cần attempt?

Một task retry ba lần có ba lần thực thi, nhưng vẫn thuộc cùng một task logic và run. Log phải phân biệt attempt để biết:

- Lần nào thất bại?
- Lỗi nào xảy ra trước khi retry?
- Lần nào thành công?
- Tổng thời gian task bao gồm cả retry là bao nhiêu?
- Có bao nhiêu thời gian chờ backoff?

Không tạo run ID mới cho mỗi retry nếu đó chỉ là lần thử lại của cùng một task/run.

### 9.2. Truyền context xuống child tasks

Khi parent tạo child tasks, cần truyền run_id, trace_id và các metadata liên quan qua context/arguments của orchestrator. Không dựa vào global variable không an toàn trong môi trường concurrent.

### 9.3. Correlation ID không phải dữ liệu cá nhân

Dùng identifier ngẫu nhiên hoặc ID nội bộ đã được phê duyệt. Không tạo correlation ID từ email, phone, access token hoặc raw customer identifiers. Nếu cần liên kết với entity, dùng reference được kiểm soát và không log trực tiếp PII.

## 10. Python logging: dùng logger thay cho print

print phù hợp với ví dụ nhỏ, nhưng không cung cấp severity, handler, structured fields, filtering hoặc exception handling. Python có module logging trong standard library.

### 10.1. Cấu hình logger cơ bản

~~~python
import logging
import sys

logger = logging.getLogger("booking_analytics")
logger.setLevel(logging.INFO)
logger.propagate = False

handler = logging.StreamHandler(sys.stdout)
handler.setFormatter(
    logging.Formatter(
        "%(asctime)s %(levelname)s %(name)s %(message)s"
    )
)

logger.handlers.clear()
logger.addHandler(handler)

logger.info("run_started")
logger.warning("source_lag_above_warning_threshold")
~~~

Đây là text logging đơn giản. Với hệ thống cần query theo run_id/task_id, dùng structured formatter hoặc logging platform nhận fields riêng.

### 10.2. JSON formatter có cấu trúc

~~~python
import json
import logging
from datetime import datetime, timezone

class JsonFormatter(logging.Formatter):
    FIELDS = (
        "event",
        "service",
        "environment",
        "run_id",
        "task_id",
        "attempt",
        "dataset_id",
        "duration_ms",
        "status",
        "error_code",
    )

    def format(self, record):
        payload = {
            "timestamp": datetime.fromtimestamp(
                record.created,
                tz=timezone.utc,
            ).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }

        for field in self.FIELDS:
            value = getattr(record, field, None)
            if value is not None:
                payload[field] = value

        if record.exc_info:
            payload["exception"] = self.formatException(
                record.exc_info
            )

        return json.dumps(
            payload,
            ensure_ascii=False,
            default=str,
        )

logger = logging.getLogger("booking_analytics")
logger.setLevel(logging.INFO)
logger.propagate = False

handler = logging.StreamHandler()
handler.setFormatter(JsonFormatter())
logger.handlers.clear()
logger.addHandler(handler)

logger.info(
    "Metrics task started",
    extra={
        "event": "task_started",
        "service": "booking_analytics",
        "environment": "training",
        "run_id": "run-20261201-a1b2",
        "task_id": "build_metrics",
        "attempt": 1,
    },
)
~~~

Formatter trên là ví dụ tối thiểu. Trong production cần giới hạn exception output, thêm schema version và kiểm trường nào được phép log. Không đưa raw configuration hoặc dataframe vào extra.

### 10.3. Dùng context để không lặp run ID ở mọi dòng

Có thể dùng contextvars hoặc filter để bổ sung run/task metadata cho mọi log trong một execution context. Với thread/process/async tasks, phải kiểm propagation semantics của framework.

~~~python
from contextvars import ContextVar
import logging

run_context = ContextVar("run_context", default={})

class ContextFilter(logging.Filter):
    def filter(self, record):
        context = run_context.get()
        record.run_id = context.get("run_id", "unknown")
        record.task_id = context.get("task_id", "unknown")
        record.attempt = context.get("attempt", 0)
        return True

context_filter = ContextFilter()
handler.addFilter(context_filter)

token = run_context.set({
    "run_id": "run-20261201-a1b2",
    "task_id": "build_metrics",
    "attempt": 1,
})

try:
    logger.info(
        "Task is processing",
        extra={"event": "task_progress"},
    )
finally:
    run_context.reset(token)
~~~

Nếu dùng formatter ở ví dụ trước, các trường context phải nằm trong danh sách FIELDS. Mẫu context không tự bảo đảm context truyền qua process boundary; khi tạo worker mới, truyền IDs tường minh.

## 11. Đo và log duration bằng context manager

Một context manager giúp mọi task đo thời gian nhất quán, kể cả khi exception xảy ra.

~~~python
from contextlib import contextmanager
from time import perf_counter
import logging

@contextmanager
def log_duration(
    logger,
    task_name,
    extra=None,
):
    fields = dict(extra or {})
    started = perf_counter()

    logger.info(
        "Task started",
        extra={
            **fields,
            "event": "task_started",
            "task_id": task_name,
        },
    )

    try:
        yield
    except Exception:
        duration_ms = (
            perf_counter() - started
        ) * 1000

        logger.exception(
            "Task failed",
            extra={
                **fields,
                "event": "task_failed",
                "task_id": task_name,
                "duration_ms": round(duration_ms, 2),
                "status": "failed",
            },
        )
        raise
    else:
        duration_ms = (
            perf_counter() - started
        ) * 1000

        logger.info(
            "Task completed",
            extra={
                **fields,
                "event": "task_completed",
                "task_id": task_name,
                "duration_ms": round(duration_ms, 2),
                "status": "succeeded",
            },
        )

with log_duration(
    logger,
    "validate_snapshot",
    extra={"run_id": "run-20261201-a1b2"},
):
    validate_snapshot()
~~~

validate_snapshot() là function minh họa cần được định nghĩa ở dự án thực. Context manager đo elapsed time ngay cả khi task lỗi, log failure rồi re-raise để orchestration nhận đúng trạng thái.

### 11.1. Đừng nuốt exception

Mẫu lỗi:

~~~python
try:
    build_metrics()
except Exception as exc:
    logger.error(str(exc))
    # Pipeline continues as if the step succeeded.
~~~

Nếu không raise lại hoặc trả trạng thái failure rõ ràng, scheduler có thể đánh dấu run thành công dù bước quan trọng đã lỗi.

### 11.2. Exception logging

Dùng logger.exception() bên trong except block để giữ traceback phục vụ debugging. Nhưng exception message/traceback có thể chứa file paths, query text, token hoặc input values. Cần kiểm và redact trước khi gửi tới log sink có phạm vi truy cập rộng.

## 12. Phân loại lỗi trước khi quyết định retry

Không phải mọi exception đều có thể giải quyết bằng retry.

| Nhóm lỗi | Ví dụ | Hướng xử lý thường gặp |
|---|---|---|
| **Transient** | Network timeout, temporary service unavailable | Retry có giới hạn và backoff |
| **Rate limit** | API trả 429 | Tuân thủ Retry-After/backoff |
| **Permanent input** | File không tồn tại, schema sai | Fail fast, báo owner/source |
| **Data quality** | Duplicate vượt ngưỡng, denominator bất hợp lệ | Quarantine/dừng publish |
| **Configuration** | Date range sai, thiếu parameter bắt buộc | Dừng và sửa config |
| **Permission** | Access denied, expired credential | Dừng, yêu cầu access/credential đúng quy trình |
| **Resource** | Out of memory, disk full | Kiểm capacity/query/partition |
| **Code defect** | Type error, assertion failure | Dừng, sửa code và regression test |
| **Cancelled** | Người vận hành hủy có chủ đích | Ghi cancelled, không retry tự động |

### 12.1. Error code ổn định

Nên có error_code như:

- DATA_SCHEMA_MISMATCH
- DATA_DUPLICATE_KEY
- SOURCE_TIMEOUT
- SOURCE_RATE_LIMITED
- CONFIG_INVALID
- ACCESS_DENIED
- OUTPUT_WRITE_FAILED
- QUALITY_GATE_FAILED
- RESOURCE_EXHAUSTED

Code giúp alert và thống kê không phụ thuộc message wording. Message vẫn nên giải thích ngắn gọn và có bước khắc phục.

### 12.2. Retryability là thuộc tính có quy tắc

Một lỗi có retryable=true khi nguyên nhân có khả năng tạm thời và retry không gây side effects. Không gắn retryable=true cho mọi exception. Data-quality failure thường cần dừng; permission failure không nên retry liên tục; lỗi write output cần kiểm tính idempotent trước khi thử lại.

## 13. Retry có giới hạn và backoff

Retry hữu ích khi lỗi có khả năng tạm thời, nhưng retry vô hạn làm tăng tải, trì hoãn phát hiện lỗi và có thể nhân đôi side effects.

### 13.1. Exponential backoff

Một lịch backoff cơ bản:

\[
delay_k = \min(delay_{max},\ base \times 2^{k-1})
\]

Có thể thêm **jitter** ngẫu nhiên để nhiều worker không retry cùng lúc. Nếu service trả Retry-After, tuân thủ giá trị đó theo policy và giới hạn hợp lý.

### 13.2. Python retry minh họa

~~~python
import logging
import random
import time

class TransientSourceError(Exception):
    pass

def run_with_retry(
    operation,
    *,
    logger,
    run_id,
    task_id,
    max_attempts=4,
    base_delay_seconds=1.0,
    max_delay_seconds=20.0,
):
    for attempt in range(1, max_attempts + 1):
        started = time.perf_counter()

        try:
            result = operation()
        except TransientSourceError:
            elapsed_ms = (
                time.perf_counter() - started
            ) * 1000

            if attempt >= max_attempts:
                logger.exception(
                    "Retry attempts exhausted",
                    extra={
                        "event": "task_failed",
                        "run_id": run_id,
                        "task_id": task_id,
                        "attempt": attempt,
                        "duration_ms": round(elapsed_ms, 2),
                        "error_code": "SOURCE_UNAVAILABLE",
                        "status": "failed",
                    },
                )
                raise

            ceiling = min(
                max_delay_seconds,
                base_delay_seconds * (2 ** (attempt - 1)),
            )
            delay = random.uniform(0, ceiling)

            logger.warning(
                "Transient failure; retry scheduled",
                extra={
                    "event": "task_retry_scheduled",
                    "run_id": run_id,
                    "task_id": task_id,
                    "attempt": attempt,
                    "retry_in_seconds": round(delay, 2),
                    "error_code": "SOURCE_UNAVAILABLE",
                    "retryable": True,
                },
            )
            time.sleep(delay)
        else:
            return result

    raise RuntimeError("Unreachable retry state")
~~~

Trong production, nên có timeout cho từng attempt và tổng deadline. Hàm trên chỉ retry TransientSourceError; lỗi schema, permission hay invalid config sẽ đi thẳng ra caller. operation phải an toàn khi chạy lại hoặc có idempotency key.

### 13.3. Ghi cả thời gian chờ retry và tổng elapsed time

Nếu mỗi attempt chạy20 giây và backoff lần lượt1,2,4 giây, tổng thời gian task lớn hơn thời gian thực thi attempt. Cần phân biệt:

- attempt_duration_ms.
- retry_delay_ms.
- total_task_duration_ms.
- queue_wait_ms.
- end_to_end_run_duration_ms.

Nếu chỉ ghi duration của lần thành công cuối cùng, dashboard sẽ đánh giá thấp thời gian người dùng thực sự chờ.

### 13.4. Giới hạn retry

Chốt max attempts, maximum delay, total deadline và loại exception được retry. Không retry permanent errors. Không retry write operation có side effect nếu chưa có idempotency/transaction. Khi hết retry, log error cuối cùng và phát tín hiệu failure cho orchestrator.

## 14. Ghi exception và thông tin lỗi an toàn

Một failure event hữu ích thường có:

| Trường | Ý nghĩa |
|---|---|
| error_code | Mã lỗi ổn định |
| error_category | Nhóm lỗi |
| exception_class | Loại exception |
| failed_step | Bước xảy ra lỗi |
| retryable | Có thể retry theo policy không |
| attempt | Lần thử |
| duration_ms | Thời gian đến lúc lỗi |
| source/dataset_id | Nguồn bị ảnh hưởng |
| impact | Output/consumer nào bị ảnh hưởng |
| remediation_hint | Bước xử lý được phê duyệt |

### 14.1. Message không nên chứa raw input

Không log nguyên văn API response, query parameters có PII, full file path chứa tên người dùng hoặc exception message không được kiểm. Thay vào đó ghi error_code, exception class, dataset ID và reference tới secure diagnostic store nếu có.

### 14.2. Stack trace có thể nhạy cảm

Stack trace hữu ích để xác định dòng code, nhưng có thể chứa:

- SQL text và bound parameters.
- Local variable values trong diagnostic dump.
- File paths hoặc usernames.
- URL/query string có token.
- Raw record values.
- Secret trong exception message.

Chỉ giữ stack trace ở sink có quyền truy cập phù hợp; redaction cần được kiểm thử. Không giả định formatter JSON tự động xóa thông tin nhạy cảm.

### 14.3. Safe error payload

~~~python
def safe_error_payload(exc, error_code):
    # Do not include str(exc) unless it has been reviewed
    # and sanitized for the target log destination.
    return {
        "error_code": error_code,
        "exception_class": type(exc).__name__,
        "error_category": "source_access",
        "retryable": False,
    }

try:
    read_authorized_snapshot()
except PermissionError as exc:
    logger.error(
        "Snapshot access denied",
        extra={
            "event": "task_failed",
            "task_id": "read_snapshot",
            **safe_error_payload(
                exc,
                "ACCESS_DENIED",
            ),
        },
    )
    raise
~~~

read_authorized_snapshot() là interface minh họa. Trong một ứng dụng thật, có thể lưu traceback đã redact ở một diagnostic sink riêng; record gửi tới log tập trung rộng hơn chỉ chứa safe fields.

### 14.4. Đừng log và rồi bỏ qua lỗi

Nếu caller cần biết task thất bại, sau khi log phải re-raise hoặc trả một trạng thái failure rõ ràng. Không dùng except Exception: pass. Nếu một lỗi được xử lý có chủ đích, log event đã xử lý và ghi rõ output/decision tiếp theo.

## 15. Logging dữ liệu: counts, bytes và quality status

Tác vụ phân tích cần ghi telemetry dữ liệu để giải thích thời gian và phát hiện thay đổi đầu vào.

Các trường có thể hữu ích:

- rows_read, rows_written, rows_rejected.
- bytes_read, bytes_written.
- partitions_read, partitions_written.
- schema_version.
- duplicate_count hoặc duplicate_rate.
- null_count/null_rate theo field quan trọng.
- min_event_time, max_event_time.
- source_watermark và freshness_lag_seconds.
- validation_status và failed_check_count.
- output_dataset_id và output_version.

### 15.1. Chọn số đo không tiết lộ dữ liệu

Row count tổng có thể phù hợp, nhưng count của nhóm nhỏ hoặc segment hiếm có thể tiết lộ thông tin. Không log values cá nhân hoặc raw IDs. Với dữ liệu nhạy cảm, áp dụng suppression/aggregation và access policy cho telemetry.

### 15.2. Ghi cả expected và actual

Ví dụ:

~~~json
{
  "event": "row_count_validation",
  "dataset_id": "booking_starts_v001",
  "expected_min_rows": 9000,
  "actual_rows": 9850,
  "status": "passed",
  "duration_ms": 14
}
~~~

Các ngưỡng chỉ là ví dụ. Nếu source thay đổi hợp lệ, expected count cố định có thể tạo false alarms; dùng rule phù hợp như range, comparison với baseline hoặc partition completeness.

### 15.3. Freshness không phải duration của job

Một job chạy nhanh vẫn có thể đọc source stale. Log riêng source_as_of, watermark, extraction timestamp và freshness lag. Tính freshness theo semantics đã thống nhất; không lấy thời điểm log ingestion thay cho event time.

## 16. SQL, R và notebook: giữ chung quy ước telemetry

### 16.1. SQL

SQL engine thường có query ID, start/end time, bytes scanned, rows returned và error code. Ghi query ID và metadata đã được phép; tránh log nguyên văn query có literal nhạy cảm.

Ví dụ record client-side:

~~~json
{
  "event": "sql_query_completed",
  "run_id": "run-20261201-a1b2",
  "task_id": "extract_bookings",
  "query_id": "query-7f31",
  "duration_ms": 18420,
  "rows_returned": 10000,
  "bytes_scanned": 48210000,
  "status": "succeeded"
}
~~~

Nếu query chạy async, phân biệt thời gian submit, queue, execution và fetch. Query ID giúp tra cứu trong engine khi người dùng có quyền.

### 16.2. R

R base cung cấp message, warning, stop và các hàm đo thời gian. Ví dụ:

~~~r
started_at <- Sys.time()
elapsed_start <- proc.time()[["elapsed"]]

message("event=task_started task_id=build_metrics")

result <- tryCatch(
  {
    build_metrics()
  },
  error = function(e) {
    elapsed_ms <- (
      proc.time()[["elapsed"]] - elapsed_start
    ) * 1000

    message(
      sprintf(
        "event=task_failed task_id=build_metrics duration_ms=%.1f error_class=%s",
        elapsed_ms,
        class(e)[1]
      )
    )

    stop(e)
  }
)

elapsed_ms <- (
  proc.time()[["elapsed"]] - elapsed_start
) * 1000

message(
  sprintf(
    "event=task_completed task_id=build_metrics duration_ms=%.1f",
    elapsed_ms
  )
)
~~~

Đây là ví dụ cơ bản, không phải structured logging framework. Sys.time() ghi mốc wall-clock; proc.time()[["elapsed"]] đo elapsed process time. Trong pipeline R lớn, dùng logger package/structured sink và context chung với scheduler.

### 16.3. Notebook

Notebook có thể log run ID, snapshot, start/end và duration. Không dựa vào output cell cũ làm bằng chứng job đã chạy thành công. Khi chạy notebook bằng scheduler, capture exit status và execution metadata; xóa outputs nhạy cảm trước khi chia sẻ.

## 17. Phân tích thời gian: average, median và percentile

Một duration đơn lẻ ít có ý nghĩa nếu không biết baseline và phân phối các lần chạy.

### 17.1. Vì sao average có thể gây hiểu nhầm?

Giả sử thời gian của năm lần chạy (giây) là **40, 42, 43, 45 và220**. Mean là78 giây, trong khi median là43 giây. Một lần chậm bất thường kéo mean lên cao; median mô tả run điển hình tốt hơn.

Nên theo dõi:

- **p50/median:** một nửa lần chạy nhanh hơn hoặc bằng giá trị này.
- **p90:** 90% lần chạy có duration không vượt giá trị này.
- **p95/p99:** tail latency, hữu ích với tác vụ quan trọng hoặc chạy nhiều lần.
- **min/max:** phạm vi quan sát, cần cẩn trọng với outliers.
- **failure rate:** tỷ lệ run/task thất bại.
- **throughput:** số tasks/records/partitions xử lý trong một khoảng.
- **queue time:** thời gian chờ worker.

### 17.2. Tính percentile bằng pandas

~~~python
import pandas as pd

durations = pd.Series(
    [40, 42, 43, 45, 220],
    dtype="float64",
)

summary = durations.quantile(
    [0.50, 0.90, 0.95, 0.99]
)

print(summary)
~~~

Với sample nhỏ, p95/p99 không ổn định. Không báo percentile như thể nó chính xác khi chỉ có vài lần chạy. Cần ghi số quan sát và khoảng thời gian tổng hợp.

### 17.3. So sánh công bằng

So duration giữa các run cần xem:

- Cùng task definition/code version hay không?
- Cùng input volume/partition count?
- Cùng resource allocation và concurrency?
- Source latency có tương đương?
- Có retry/backfill hay queue backlog?
- Cùng thời điểm và loại workload?

Một run xử lý gấp đôi số rows không nên bị gọi là regression chỉ vì duration tăng.

### 17.4. Normalize theo lượng công việc

Có thể theo dõi seconds per million rows, bytes/sec hoặc partitions/minute để hiểu throughput. Nhưng metric này không thay wall-clock duration; hai lần chạy có throughput tương tự vẫn có thể ảnh hưởng khác tới deadline do input volume khác nhau.

## 18. Thời gian của task song song và pipeline

Trong DAG, tổng thời lượng của các task không nhất thiết bằng wall-clock duration của pipeline.

~~~mermaid
flowchart TD
    A["Run queued"] --> B["Extract A: 60s"]
    A --> C["Extract B: 90s"]
    B --> D["Join and metrics: 80s"]
    C --> D
    D --> E["Publish: 20s"]
~~~

Extract A và Extract B chạy đồng thời. Cộng60+90 giây thành150 giây là **tổng worker-seconds**, không phải elapsed time của giai đoạn extract; elapsed extract chỉ khoảng90 giây nếu thực sự chạy song song cùng lúc.

### 18.1. Ba cách đo khác nhau

- **Task duration:** elapsed time của một task từ start tới finish.
- **Pipeline wall-clock:** từ thời điểm run bắt đầu tới lúc run kết thúc, có thể gồm queue.
- **Total compute time:** tổng CPU/worker time của tất cả task, có thể lớn hơn wall-clock khi song song.

Tên metric cần thể hiện rõ semantics. Không dùng một trường duration chung cho cả ba.

### 18.2. Parent/child spans

Parent run nên ghi start/end tổng. Mỗi child task ghi start/end và parent_task_id. Khi task chạy song song, traces hoặc span relationships giúp nhìn dependency; không suy quan hệ thời gian chỉ từ thứ tự log ingestion vì logs có thể đến trễ.

### 18.3. Đo queue time riêng

Nếu scheduler tạo task lúc01:00:00 nhưng worker bắt đầu01:00:20, queue wait là20 giây. Nếu chỉ ghi start tại worker, người vận hành có thể không nhìn ra scheduler backlog.

## 19. Log storage, rotation và retention

### 19.1. Chọn nơi ghi log

| Sink | Phù hợp | Lưu ý |
|---|---|---|
| stdout/stderr | Container, job runner | Nền tảng cần thu thập và gắn metadata |
| Local file | Script/VM đơn giản | Cần rotation, permissions, disk monitoring |
| Central log platform | Nhiều jobs/services | Access, cost, retention, query limits |
| Object storage archive | Lưu dài hạn | Không phù hợp tìm kiếm tương tác nếu chưa index |
| Warehouse log table | Phân tích lịch sử run | Cần schema, partition, retention và access |

Không ghi cùng một log vào nhiều sink không kiểm soát, tạo duplicate và khó biết bản nào canonical.

### 19.2. Log rotation

Nếu ghi file local, cần giới hạn dung lượng và tuổi file. Rotation có thể theo size hoặc time; nén archive và xóa theo retention. Cần tính trường hợp tiến trình nhiều worker ghi đồng thời: file handler không phải lúc nào cũng an toàn cho multi-process. Có thể dùng stdout collector hoặc centralized logging queue.

### 19.3. Retention theo mục đích

- DEBUG chi tiết thường giữ ngắn.
- INFO/ERROR vận hành giữ theo nhu cầu điều tra và policy.
- Audit records có retention riêng.
- Trace sampling có thể giữ khác log thường.
- Logs chứa dữ liệu nhạy cảm phải tuân thủ retention/privacy policy.

Không mặc định giữ vô hạn vì “có thể hữu ích”; log volume có thể tăng nhanh và làm lộ thông tin lâu hơn cần thiết.

### 19.4. Kiểm disk và log sink failure

Nếu disk đầy hoặc log collector không khả dụng, pipeline có thể bị ảnh hưởng. Quy định rõ log buffering, fallback, disk quota và behavior khi không ghi được log. Với sự kiện audit bắt buộc, không được âm thầm bỏ qua khi sink thất bại.

## 20. Log volume, sampling và cardinality

### 20.1. Tránh log mỗi row

Một job đọc10 triệu rows không nên tạo10 triệu log entries chỉ để ghi tiến độ. Thay vào đó ghi theo batch/partition, ví dụ mỗi50 partitions hoặc mỗi vài phút, kèm counters.

### 20.2. Sampling phải giữ đúng ý nghĩa

DEBUG logs có thể sampling khi volume lớn, nhưng không sampling indiscriminately các failure/security events cần audit. Nếu sampling, ghi rõ sampling rate và scope. Một lỗi hiếm có thể bị mất nếu chỉ log ngẫu nhiên.

### 20.3. Cardinality cao

Không nên dùng user_id, booking_id hoặc request UUID làm label của metric time series. Số lượng label combinations có thể tăng vô hạn và làm hệ thống metrics quá tải. IDs có thể nằm trong logs/traces có kiểm soát; metric labels nên giới hạn ở service, task, status, error category hoặc dataset class.

### 20.4. Log deduplication

Central collector có thể nhận duplicate do retry/at-least-once delivery. Gắn event_id hoặc stable identity khi cần deduplicate. Không xóa các retry events khác nhau chỉ vì chúng cùng task_id; attempt và event identity cần được giữ.

## 21. Bảo vệ PII, secrets và thông tin nội bộ

Log thường được chia sẻ rộng hơn source database; do đó cần **data minimization và access control**.

Không ghi:

- Passwords, API keys, access tokens, private keys.
- Full connection strings hoặc URL query có credential.
- Email, phone, full names và row-level identifiers không cần thiết.
- Raw SQL parameters có PII.
- Nội dung support ticket hoặc message riêng tư.
- Full dataframe/response body.
- Secrets trong exception message hoặc stack trace.

### 21.1. Redaction theo allowlist

Thiết kế log theo allowlist trường được phép, thay vì ghi tất cả rồi cố xóa trường nhạy cảm. Ví dụ chỉ ghi dataset ID, row count, duration và error code.

### 21.2. Hash không phải cách ẩn danh mặc định

Hash email/phone vẫn có thể bị dò nếu miền giá trị nhỏ hoặc có dictionary. Pseudonymous identifiers vẫn có thể liên kết lại. Không log hashed PII nếu chưa có mục đích, kiểm soát và phê duyệt phù hợp.

### 21.3. Quyền và audit

Log sink cần role-based access, encryption, audit truy cập và retention. Quyền đọc log không tự động nên rộng như quyền xem dashboard. Một log có stack trace/query details có thể tiết lộ thông tin nội bộ.

### 21.4. Nếu log đã chứa secret

Xem như sự cố bảo mật: revoke/rotate secret, giới hạn truy cập, xử lý replicas/exports theo quy trình, thông báo đúng owner và kiểm lịch sử sink. Xóa một file local không có nghĩa log đã bị xóa khỏi collector, backup hoặc archive.

## 22. Alerting dựa trên tác động và SLO

Không phải mỗi ERROR đều cần page on-call. Alert phải liên hệ tới mức độ ảnh hưởng, độ trễ, deadline, số consumer và khả năng phục hồi.

### 22.1. Ví dụ severity của alert

| Alert | Hành động |
|---|---|
| Một task retry rồi thành công | Ghi nhận/monitor, không nhất thiết page |
| Pipeline báo cáo trễ gần deadline | Cảnh báo owner, kiểm queue và source freshness |
| Quality gate fail, output chưa publish | Dừng consumer, báo data owner |
| Nhiều dataset critical không refresh | Escalate theo on-call policy |
| Log chứa credential/PII | Security/privacy incident process |
| Run failed nhưng output cũ vẫn được dùng | Đánh dấu stale, thông báo consumer |

### 22.2. SLO cho pipeline phân tích

SLO có thể định nghĩa:

- Tỷ lệ runs hoàn tất trước deadline.
- Data freshness lag không vượt ngưỡng.
- Tỷ lệ output vượt quality gates.
- Availability của output dataset.
- Time-to-detect/time-to-restore.
- Tỷ lệ task retry thành công trong giới hạn.

SLO phải gắn với nhu cầu quyết định. Dashboard nội bộ dùng hàng tháng có thể có freshness expectation khác với alert operational cần mỗi phút.

### 22.3. Error budget và không che lỗi

Nếu pipeline vượt error budget, cần xem lại release, capacity, source dependency hoặc retry policy. Không tắt alert hoặc hạ log level chỉ để metric vận hành trông tốt hơn.

## 23. Runbook điều tra một tác vụ thất bại

Một trình tự thực tế:

1. Tìm run_id và xác định trạng thái parent run.
2. Tìm task_id thất bại và attempt cuối cùng.
3. Xác định timestamp, queue wait, task duration và step.
4. Đọc error_code/category và stack trace ở nơi có quyền.
5. Kiểm input snapshot, schema, watermark và row counts.
6. So code revision/config/environment với lần chạy thành công gần nhất.
7. Kiểm source/service health, quota, permission và resource.
8. Xác định output nào đã ghi, output nào partial và consumer nào bị ảnh hưởng.
9. Chọn retry, rollback, quarantine hoặc sửa dữ liệu theo policy.
10. Sau recovery, kiểm quality/reconciliation và ghi incident outcome.

### 23.1. Không retry chỉ vì muốn dashboard xanh

Nếu lỗi do schema mismatch, retry cùng code/config sẽ lặp lại lỗi. Nếu output đã append một phần, retry có thể tạo duplicate. Trước retry cần biết lỗi thuộc nhóm nào và tác vụ có idempotent không.

### 23.2. Phân biệt symptom và root cause

“Query timeout” là symptom. Root cause có thể là partition pruning không hiệu quả, source congestion, lock contention hoặc quota. Log phải cung cấp đủ context để điều tra, nhưng root cause thường cần query plan, metrics, traces và domain knowledge.

### 23.3. Post-incident record

Sau sự cố, ghi timeline, affected runs/datasets/outputs, user impact, root cause đã xác minh, recovery action, prevention tasks, owner và due date. Không biến giả thuyết chưa kiểm thành root cause đã xác nhận.

## 24. Kiểm thử logging và execution telemetry

Logging là một phần của behavior vận hành, nên cần test như code khác. Một pipeline có thể tính đúng metric nhưng không log failure, ghi duration sai hoặc để lộ input nhạy cảm.

### 24.1. Các tình huống nên test

- Success: có start/completed, duration dương, status đúng.
- Failure: có failure event và error code, exception được propagate.
- Retry: attempt tăng đúng, retry delay được ghi, không tạo duplicate output.
- Timeout: task kết thúc trong deadline và status phản ánh timeout.
- Cancellation: ghi cancelled, không phát completion giả.
- Partial output: đánh dấu partial và không publish alias.
- Schema drift: ghi error category và dataset ID, không dump toàn bộ rows.
- Log sink unavailable: behavior phù hợp policy, không làm mất audit bắt buộc.
- Redaction: không có token, email, phone hoặc raw record trong log.
- Concurrent runs: run/task IDs không bị lẫn giữa workers.

### 24.2. Test log fields thay vì so nguyên văn message

Message có thể thay đổi để dễ đọc; event names và schema fields mới là contract cho consumer. Test rằng record có event, run_id, task_id, status và duration_ms phù hợp. Không buộc test phụ thuộc timestamp chính xác hoặc thứ tự log giữa các workers concurrent.

### 24.3. Kiểm tra redaction

Tạo fixture synthetic chứa chuỗi marker nhạy cảm, chạy qua logger, rồi xác minh marker không xuất hiện trong sink. Không dùng PII thật làm test secret. Kiểm cả exception message, stack trace, SQL parameters và nested payload.

### 24.4. Failure injection

Có thể mô phỏng:

- Source timeout.
- HTTP 429 hoặc temporary 503.
- File không tồn tại.
- Schema thiếu cột.
- Output storage hết dung lượng.
- Permission denied.
- Worker bị kill giữa lúc ghi.
- Log collector ngừng nhận.

Mục tiêu không phải tạo lỗi trong production tùy tiện; dùng môi trường test có kiểm soát để xác nhận log, retry, cleanup và alert.

## 25. Case thực hành xuyên suốt: pipeline weekly bookings (hư cấu)

Nhóm phân tích chạy pipeline weekly bookings với các bước:

1. extract source snapshot.
2. validate raw schema.
3. transform events thành booking starts.
4. aggregate metrics theo tuần và vùng.
5. publish table và report.

### 25.1. Run metadata giả định

| Field | Giá trị |
|---|---|
| run_id | booking-weekly-20261201-a1b2 |
| scheduled_at | 2026-12-01 01:00:00Z |
| worker_started_at | 2026-12-01 01:00:30Z |
| run_finished_at | 2026-12-01 01:08:00Z |
| source_as_of | 2026-11-30 23:59:00+07 |
| extracted_at | 2026-12-01 01:15:00+07 |
| code_revision | a1b2c3d |
| config_version | weekly-v003 |
| dataset_id | bookings_raw_20261130_v001 |

Các timestamp trên là một **minicase hư cấu** và không được dùng chung với những con số ở ví dụ duration trước. Mốc extracted_at 01:15+07 tương ứng 18:15Z ngày trước, tức snapshot đã được trích **trước** scheduled_at 01:00Z; do đó snapshot có thể đã sẵn sàng khi worker bắt đầu. Khi so timestamp phải đổi về cùng timezone, không so chuỗi local time với UTC như thể cùng múi giờ.

### 25.2. Timeline task giả định

| Task | Start | Finish | Duration | Status |
|---|---|---|---:|---|
| extract | 01:00:30Z | 01:01:15Z | 45s | succeeded |
| validate_raw | 01:01:16Z | 01:01:24Z | 8s | succeeded |
| transform | 01:01:25Z | 01:04:25Z | 180s | succeeded |
| aggregate | 01:04:26Z | 01:05:41Z | 75s | succeeded |
| publish | 01:05:42Z | 01:06:04Z | 22s | succeeded |
| final checks | 01:06:05Z | 01:08:00Z | 115s | succeeded |

Tổng từ worker start tới finish là450 giây. Nếu scheduled_at01:00:00Z thì queue wait30 giây; scheduled-to-finish là480 giây. Tổng các duration task ở đây là445 giây. Khoảng chênh5 giây có thể là inter-task overhead/transition không tính trong task durations; vì vậy không tự cộng duration rồi coi là pipeline wall-clock.

### 25.3. Tình huống failure độc lập

Một lần chạy khác (không nối tiếp timeline thành công ở trên) gặp lỗi:

~~~json
{
  "timestamp": "2026-12-02T01:04:12.220Z",
  "level": "ERROR",
  "event": "task_failed",
  "run_id": "booking-weekly-20261202-b7c9",
  "task_id": "transform_events",
  "attempt": 1,
  "dataset_id": "bookings_raw_20261201_v001",
  "error_code": "DATA_SCHEMA_MISMATCH",
  "exception_class": "MissingRequiredColumn",
  "retryable": false,
  "duration_ms": 18240,
  "status": "failed",
  "output_status": "not_published"
}
~~~

Thông tin này đủ để định tuyến điều tra mà không lộ row values. Nếu cần traceback chi tiết, tra secure diagnostic reference theo run/task ID và quyền phù hợp.

### 25.4. Cách diễn giải failure

- Task lỗi: transform_events.
- Attempt: 1.
- Loại lỗi: schema mismatch.
- Retryable: false.
- Task duration: 18.240ms.
- Output: chưa publish.
- Hành động: dừng, kiểm schema/source contract và báo data owner; không retry cùng input/code/config.

### 25.5. Ví dụ retry thành công độc lập

Một lần chạy khác gặp SOURCE_TIMEOUT ở attempt1, retry sau backoff và thành công ở attempt2. Cần có ít nhất ba records:

1. attempt1 task_failed với retryable=true.
2. task_retry_scheduled với delay/attempt kế tiếp.
3. attempt2 task_completed với duration và output status.

Parent run có thể succeeded nếu mọi task bắt buộc cuối cùng thành công, nhưng telemetry vẫn phải giữ dấu vết retry và thời gian chờ.

## 26. Ví dụ Python: log task lifecycle có context và duration

Mẫu dưới đây ghép các khái niệm thành một task wrapper đơn giản. Trong production, cần cấu hình sink, schema validation, redaction và context propagation theo framework đang dùng.

~~~python
from contextlib import contextmanager
from time import perf_counter
import logging

def log_event(
    logger,
    level,
    event,
    *,
    run_id,
    task_id,
    attempt,
    **safe_fields,
):
    allowed = {
        "dataset_id",
        "duration_ms",
        "status",
        "error_code",
        "retryable",
        "rows_read",
        "rows_written",
        "quality_status",
    }

    fields = {
        key: value
        for key, value in safe_fields.items()
        if key in allowed
    }

    logger.log(
        level,
        event,
        extra={
            "event": event,
            "run_id": run_id,
            "task_id": task_id,
            "attempt": attempt,
            **fields,
        },
    )

@contextmanager
def tracked_task(
    logger,
    *,
    run_id,
    task_id,
    attempt=1,
    dataset_id=None,
):
    started = perf_counter()

    common = {
        "run_id": run_id,
        "task_id": task_id,
        "attempt": attempt,
    }

    log_event(
        logger,
        logging.INFO,
        "task_started",
        **common,
        dataset_id=dataset_id,
        status="running",
    )

    try:
        yield
    except Exception:
        duration_ms = (
            perf_counter() - started
        ) * 1000

        log_event(
            logger,
            logging.ERROR,
            "task_failed",
            **common,
            dataset_id=dataset_id,
            duration_ms=round(duration_ms, 2),
            status="failed",
            error_code="UNCLASSIFIED_TASK_ERROR",
        )
        # Keep the original failure visible to the caller.
        logger.exception("Task traceback")
        raise
    else:
        duration_ms = (
            perf_counter() - started
        ) * 1000

        log_event(
            logger,
            logging.INFO,
            "task_completed",
            **common,
            dataset_id=dataset_id,
            duration_ms=round(duration_ms, 2),
            status="succeeded",
        )

with tracked_task(
    logger,
    run_id="booking-weekly-20261201-a1b2",
    task_id="validate_raw",
    dataset_id="bookings_raw_20261130_v001",
):
    validate_raw_snapshot()
~~~

validate_raw_snapshot() là function giả định. Ví dụ này minh họa wrapper, không phải một pipeline hoàn chỉnh. Trong production, log_event cần thêm schema version, timestamp và safe error classification; logger.exception phải trỏ tới sink phù hợp và được redaction.

### 26.1. Vì sao allowlist hữu ích?

Hàm log_event chỉ chấp nhận một tập trường được cho phép. Nếu caller vô tình truyền email hoặc raw row, field đó không được đưa vào structured payload. Tuy vậy, message và exception logging vẫn có thể chứa dữ liệu nhạy cảm; allowlist không thay thế redaction review toàn bộ đường đi log.

## 27. Bài tập thực hành

### Quy ước

Câu 1–35 dùng pipeline weekly bookings **hư cấu**: run_id là booking-weekly-20261201-a1b2; scheduled_at 01:00:00Z; worker_started_at 01:00:30Z; run_finished_at 01:08:00Z. Các task duration: extract45s, validate8s, transform180s, aggregate75s, publish22s, final checks115s. Tổng các task durations là445s; elapsed từ worker start tới finish là450s; scheduled-to-finish là480s. Một failure **độc lập** có task transform_events, attempt1, DATA_SCHEMA_MISMATCH, retryable=false, duration **18.240 ms (18,24 giây)** và output not_published. Không gộp failure độc lập này vào run thành công. Mọi thông tin là dữ liệu giả định.

1. Log là gì? Nêu ba câu hỏi vận hành mà log giúp trả lời.
2. Phân biệt logs, metrics, traces và audit records.
3. Vì sao không nên ghi toàn bộ dataframe vào log?
4. Nêu ít nhất sáu trường nên có trong structured log record.
5. Phân biệt event name và message.
6. Khi nào dùng DEBUG, INFO, WARNING, ERROR và CRITICAL?
7. Một task retry thành công có bắt buộc làm parent run failed không? Vì sao?
8. Vì sao timestamp nên có timezone rõ và thường chuẩn hóa UTC?
9. Phân biệt event_timestamp, event_time, source_as_of và extracted_at.
10. Vì sao dùng monotonic clock để đo elapsed duration?
11. Phân biệt wall-clock duration, CPU time, queue time và I/O wait.
12. Task scheduled 01:00:00Z, worker bắt đầu01:00:30Z. Queue wait là bao nhiêu?
13. Worker start01:00:30Z, run finish01:08:00Z. Elapsed wall-clock là bao nhiêu giây?
14. Scheduled-to-finish là bao nhiêu giây?
15. Tổng task durations là bao nhiêu giây? Vì sao khác elapsed worker-to-finish?
16. Nếu Extract A 60s và Extract B90s chạy song song, elapsed phase xấp xỉ bao nhiêu nếu cùng bắt đầu/kết thúc đúng lịch?
17. Phân biệt run_id, task_id và attempt.
18. Vì sao cần log cả attempt và retry delay?
19. Nêu năm event names nên có trong lifecycle một task.
20. Lỗi DATA_SCHEMA_MISMATCH có retryable=false. Hành động phù hợp là gì?
21. Lỗi SOURCE_TIMEOUT có thể retry. Nêu ba giới hạn cần đặt.
22. Exponential backoff có dạng công thức nào? Jitter giúp gì?
23. Vì sao không nên catch Exception rồi chỉ log và tiếp tục như thành công?
24. Nêu tối thiểu năm trường hữu ích trong failure event.
25. Vì sao exception message và stack trace có thể gây rò rỉ dữ liệu?
26. Nêu bốn trường telemetry dữ liệu có thể log mà không cần row-level PII.
27. Vì sao freshness lag khác task duration?
28. Một query SQL async cần tách những mốc thời gian nào?
29. Trong R, Sys.time() và proc.time()[["elapsed"]] có vai trò gì?
30. Vì sao notebook output cũ không chứng minh task scheduler đã chạy thành công?
31. Duration các lần chạy là40,42,43,45,220 giây. Mean và median lần lượt bao nhiêu?
32. Vì sao p95/p99 không đáng tin khi chỉ có năm quan sát?
33. Vì sao không nên dùng user_id làm label của metrics time series?
34. Khi nào sampling log có thể phù hợp, và event nào không nên sampling tùy tiện?
35. Nêu ít nhất năm điều cần kiểm trước khi retry task có thể đã ghi output một phần.
36. **Tình huống độc lập:** log collector ngừng nhận trong10 phút. Những rủi ro và fallback nào cần xem?
37. **Tình huống độc lập:** log chứa API token. Nêu các hành động xử lý, kể cả khi đã xóa file local.
38. **Tình huống độc lập:** task có duration bình thường nhưng output thiếu một region. Log/metrics nào giúp phát hiện?
39. **Tình huống độc lập:** p95 duration tăng gấp đôi sau release. Nêu một trình tự điều tra có căn cứ.
40. **Tình huống độc lập:** có ERROR nhưng run succeeded. Nêu hai cách giải thích hợp lệ và một điều cần kiểm.
41. Thiết kế một JSON log record cho task bắt đầu, có run_id, task_id, attempt, dataset_id và timestamp.
42. Thiết kế một failure record an toàn cho schema mismatch, không chứa raw row hay credentials.
43. Viết pseudocode cho một task wrapper đo duration bằng monotonic clock và log cả success/failure.
44. Đề xuất event schema chung cho run_started, task_started, task_completed và task_failed.
45. Đề xuất metric dashboard theo dõi task duration, queue wait, failure rate và freshness.
46. Viết rule alert cho một pipeline báo cáo quan trọng bị trễ deadline; nêu điều kiện và người nhận.
47. Viết checklist điều tra SOURCE_TIMEOUT trước khi quyết định retry.
48. Viết checklist kiểm log redaction và quyền truy cập.
49. Đề xuất cách test logging cho success, failure, retry và concurrent runs.
50. Viết một runbook 8–10 bước để xử lý task transform thất bại vì schema mismatch, giữ nguyên dữ liệu nguồn và tránh publish output partial.

## 28. Gợi ý tự đối chiếu và đáp án

Các đáp án dưới đây dùng đúng dữ kiện **hư cấu** trong bài. Với câu thiết kế log/runbook, có thể có nhiều cách làm đúng nếu giữ nguyên semantics, có correlation IDs, duration, status, error classification và bảo vệ dữ liệu.

1. Log là bản ghi sự kiện của ứng dụng/tác vụ. Nó giúp biết **task nào chạy, khi nào chạy, bước nào lỗi, thời lượng bao lâu, output nào bị ảnh hưởng**.
2. **Logs** ghi sự kiện; **metrics** ghi số đo theo thời gian; **traces** nối các spans của một execution; **audit records** lưu hành động/quyền cần truy vết.
3. Có thể lộ PII/secrets, tăng volume và cost, khó tìm kiếm, làm chậm job và khiến log sink trở thành bản sao dữ liệu không được quản trị.
4. Ví dụ: timestamp, level, event, service, environment, run_id, task_id, attempt, dataset_id, duration_ms, status, error_code.
5. **Event name** là mã sự kiện ổn định cho filter/aggregation; **message** là câu mô tả dành cho con người.
6. **DEBUG** chi tiết chẩn đoán; **INFO** tiến trình bình thường; **WARNING** bất thường chưa làm fail; **ERROR** action/task fail; **CRITICAL** sự cố nghiêm trọng cần escalation.
7. Không. Nếu retry thành công và mọi task bắt buộc đạt, parent run có thể succeeded. Cần giữ log attempt lỗi và retry để biết độ tin cậy/thời gian.
8. UTC có offset rõ giúp so sánh worker/máy; timezone hiển thị có thể đổi ở presentation. Timestamp thiếu offset dễ đảo thứ tự hoặc hiểu sai ngày.
9. **event_timestamp** là lúc log event phát sinh; **event_time** là lúc nghiệp vụ xảy ra; **source_as_of** là mốc snapshot dữ liệu; **extracted_at** là lúc tạo/tải extract.
10. Wall clock có thể nhảy do NTP/clock adjustment. Monotonic clock chỉ dùng để đo elapsed time nên phù hợp cho duration.
11. **Wall-clock** là thời gian người dùng chờ; **CPU time** là thời gian CPU thực thi; **queue time** là chờ worker; **I/O wait** là chờ disk/network/storage.
12. \(01{:}00{:}30-01{:}00{:}00=\boxed{30\text{ giây}}\).
13. Từ01:00:30 tới01:08:00 là7 phút30 giây = \(\boxed{450\text{ giây}}\).
14. Từ01:00:00 tới01:08:00 là8 phút = \(\boxed{480\text{ giây}}\).
15. \(45+8+180+75+22+115=\boxed{445\text{ giây}}\). Elapsed worker-to-finish450s lớn hơn5s do inter-task/transition overhead chưa tính trong từng task.
16. Nếu cùng bắt đầu và cùng kết thúc theo lịch, elapsed phase là \(\max(60,90)=\boxed{90\text{ giây}}\), còn worker-seconds tổng150s.
17. **run_id** định danh lần chạy parent; **task_id** định danh bước logic; **attempt** định danh lần thực thi/retry của task đó.
18. Để nhận biết số lần thử, lỗi mỗi attempt, delay, tổng thời gian và lần thành công cuối. Không chỉ log lần cuối vì sẽ mất lịch sử lỗi.
19. Ví dụ: task_queued, task_started, task_progress, task_completed, task_failed; thêm task_retry_scheduled/task_cancelled khi có.
20. Dừng và báo data owner; kiểm schema/contract, source version và downstream impact. retryable=false nên không retry cùng input/code/config.
21. **Max attempts**, **backoff có giới hạn/jitter**, **total deadline/timeout**; thêm idempotency và phân loại exception.
22. \(delay_k=\min(delay_{max},base\times2^{k-1})\). Jitter phân tán thời điểm retry, tránh nhiều workers đồng loạt gọi lại service.
23. Orchestrator có thể nghĩ task thành công, downstream dùng output thiếu/sai. Cần re-raise hoặc trả trạng thái failure rõ.
24. Ví dụ: error_code, error_category, exception_class, failed_step, retryable, attempt, duration_ms, dataset_id, output_status/impact.
25. Traceback có thể chứa SQL parameters, file path, local values, token, URL query, raw rows hoặc exception message từ source.
26. rows_read, rows_written, bytes_read, schema_version, duplicate_count, null_rate, watermark, freshness_lag, quality_status.
27. Task duration đo thời gian chạy tác vụ; freshness lag đo độ trễ của dữ liệu nguồn so với mốc event/as-of. Job nhanh vẫn có thể đọc data stale.
28. Tách submit time, queue time, engine execution time, fetch time và end-to-end client duration; ghi query ID để tra engine.
29. **Sys.time()** lấy wall-clock timestamp; **proc.time()[["elapsed"]]** lấy elapsed process time trong ví dụ R. Có thể dùng hai thứ cho mốc và duration khác nhau.
30. Notebook output có thể còn từ lần chạy trước; scheduler có thể chưa chạy hoặc thất bại. Cần exit status, run ID, timestamp, logs và output manifest của execution hiện tại.
31. Mean \(=(40+42+43+45+220)/5=\boxed{78\text{ giây}}\); median là giá trị giữa sau sort \(=\boxed{43\text{ giây}}\).
32. N=5 quá nhỏ, percentile tail không ổn định; một observation có thể chi phối p95/p99. Cần nhiều runs và ghi sample count/time window.
33. user_id tạo cardinality rất cao, làm metrics backend tốn tài nguyên và khó tổng hợp; ID có thể lưu trong logs/traces có kiểm soát thay vì metric labels.
34. Sampling phù hợp với DEBUG/verbose repetitive events khi volume cao và có ghi sampling rate. Không tùy tiện sampling audit/security events hoặc rare failures cần bảo toàn.
35. Kiểm error category, attempt, output partial, idempotency, duplicate risk, input snapshot, side effects, permission/quota và retry deadline.
36. Rủi ro: logs bị mất/buffer đầy, disk usage tăng, audit gap và không quan sát được lỗi. Fallback: bounded local buffer/stdout queue, alert collector outage, disk quota, retry delivery, durable sink phù hợp; audit-required event phải có policy fail-safe.
37. Revoke/rotate token ngay; giới hạn quyền log sink; xác định run/time/records và replicas; xử lý collector/archive/backup/export theo security process; thông báo security owner; không chỉ xóa file local.
38. Log rows/partitions theo region, rejected rows, schema/quality checks, source watermark và output group counts. Metrics nên có expected-vs-actual partition coverage và completeness.
39. So sánh p95 theo task/code version/input volume; kiểm queue, retries, worker capacity, source latency, bytes scanned, resource, traces và config; xác định stage regression; rollback hoặc tối ưu sau khi có evidence.
40. Có thể một task retry fail nhưng retry sau thành công; hoặc một task optional/warning không chặn parent run. Cần kiểm severity/status mapping, required-task policy và output quality gate.
41. Ví dụ:
   ~~~json
   {
     "timestamp": "2026-12-01T01:00:30Z",
     "level": "INFO",
     "event": "task_started",
     "run_id": "booking-weekly-20261201-a1b2",
     "task_id": "extract",
     "attempt": 1,
     "dataset_id": "bookings_raw_20261130_v001"
   }
   ~~~
42. Ví dụ:
   ~~~json
   {
     "timestamp": "2026-12-02T01:04:12Z",
     "level": "ERROR",
     "event": "task_failed",
     "run_id": "booking-weekly-20261202-b7c9",
     "task_id": "transform_events",
     "attempt": 1,
     "error_code": "DATA_SCHEMA_MISMATCH",
     "exception_class": "MissingRequiredColumn",
     "retryable": false,
     "duration_ms": 18240,
     "status": "failed",
     "output_status": "not_published"
   }
   ~~~
43. Pseudocode: \(start=perf\_counter()\); log task_started; try chạy task; nếu lỗi thì log task_failed + elapsed + error_code rồi raise; nếu thành công log task_completed + elapsed + output status.
44. Schema chung gồm timestamp, schema_version, level, event, service, environment, run_id, task_id, attempt, parent_task_id, dataset/snapshot IDs, status, duration_ms, error_code và message; mỗi event có required fields riêng.
45. Dashboard có p50/p95/p99 duration theo task, queue wait, failure/retry rate theo error category, freshness lag/watermark, rows/bytes và quality status; filter theo service/environment/run.
46. Ví dụ: nếu pipeline critical chưa succeeded trước deadline T−15 phút hoặc source freshness lag vượt threshold đã duyệt, alert owner/on-call và consumer bị ảnh hưởng; kèm run ID, task lỗi, as-of và runbook. Threshold phải do business owner chốt.
47. Kiểm source health/latency, query ID, timeout type, quota/rate limit, network, retry-after, attempt history, deadline, idempotency và output partial trước retry.
48. Allowlist fields; kiểm cả message/exception/traceback/SQL parameters; fixture synthetic marker; quyền sink theo least privilege; retention/encryption/audit; không ghi PII/secrets.
49. Unit test start/success/failure fields; test exception re-raise; fake clock hoặc tolerance cho duration; test retry attempts/backoff; test concurrent contexts không lẫn run IDs; test redaction bằng marker synthetic.
50. Runbook: (1) tìm run/task/attempt; (2) xác định error code và source snapshot; (3) dừng publish/đánh dấu partial; (4) đọc traceback ở secure sink; (5) kiểm schema contract và source change; (6) xác định consumers/outputs bị ảnh hưởng; (7) báo data owner và sửa mapping/schema theo review; (8) chạy lại trên snapshot/version mới hoặc đã xác minh với run ID mới; (9) kiểm schema/row counts/reconciliation; (10) publish sau quality gate và ghi incident outcome. Không sửa raw tại chỗ hoặc retry mù.

## 29. Checklist nghiệm thu logging và execution telemetry

### 29.1. Event schema và correlation

- [ ] Mỗi record có timestamp và timezone rõ, ưu tiên UTC.
- [ ] Event name ổn định, message không phải trường phân loại duy nhất.
- [ ] Level được dùng đúng severity.
- [ ] Có service/environment và schema version khi cần.
- [ ] run_id, task_id, attempt và parent/trace IDs được liên kết.
- [ ] Dataset/snapshot IDs được ghi khi liên quan.
- [ ] Status của task/run được tách khỏi severity của log.
- [ ] Progress events có tần suất kiểm soát.
- [ ] Retry attempts được lưu riêng và không bị gộp mất.

### 29.2. Thời gian và hiệu năng

- [ ] Duration được đo bằng monotonic clock.
- [ ] Wall-clock timestamps chỉ dùng cho mốc thời gian.
- [ ] Queue wait, task execution, retry delay và total elapsed được phân biệt.
- [ ] CPU/I/O/network timing được ghi khi có nhu cầu chẩn đoán.
- [ ] Parent run có start/end và tổng wall-clock.
- [ ] Task song song không bị cộng duration như elapsed time.
- [ ] Duration field dùng một unit thống nhất, ví dụ milliseconds.
- [ ] p50/p95/p99 có sample count và time window.
- [ ] So sánh duration đã xét input volume, concurrency, resource và code version.
- [ ] Freshness lag/watermark không bị nhầm với job duration.

### 29.3. Failure, retry và output status

- [ ] Failure có error_code/category và exception class.
- [ ] Retryability được quyết định theo loại lỗi và side effects.
- [ ] Retry có max attempts, timeout/deadline, backoff và jitter.
- [ ] Lỗi permanent/data-quality/config/permission không retry vô hạn.
- [ ] Exception được propagate hoặc task trả trạng thái failure rõ.
- [ ] Failure log ghi attempt, duration và output impact.
- [ ] Output partial được đánh dấu, không publish như complete.
- [ ] Retry an toàn nhờ idempotency/transaction/concurrency control.
- [ ] Parent run status phản ánh đúng các required tasks.
- [ ] Post-incident record có root cause đã xác minh và owner.

### 29.4. Data telemetry và alerting

- [ ] Row/byte counts có semantics và grain rõ.
- [ ] Có source as-of, watermark và freshness khi cần.
- [ ] Có quality status/rejected rows/schema version.
- [ ] Không log raw rows để giải thích count.
- [ ] Alert dựa trên tác động, deadline, freshness và consumer.
- [ ] Alert có run/task IDs, owner, action và runbook.
- [ ] ERROR không tự động đồng nghĩa phải page; policy severity rõ.
- [ ] Log collector/sink outage có behavior và alert.
- [ ] Sampling không làm mất audit/security/failure events cần bảo toàn.
- [ ] Metric labels tránh high cardinality.

### 29.5. Privacy, storage và testing

- [ ] Log dùng allowlist fields và redaction được test.
- [ ] Không ghi PII, secrets, raw SQL parameters hoặc full payload.
- [ ] Stack traces ở sink có quyền phù hợp.
- [ ] Log access, encryption, retention và audit được cấu hình.
- [ ] Rotation, volume, disk quota và concurrent writers được kiểm.
- [ ] DEBUG logging có scope và thời hạn.
- [ ] Test success, failure, retry, timeout, cancellation và partial output.
- [ ] Test concurrent contexts không lẫn run/task IDs.
- [ ] Failure injection chỉ chạy trong môi trường được kiểm soát.
- [ ] Runbook và owner/on-call được cập nhật.

## 30. Tổng kết

Log tác vụ phải cho người vận hành biết **điều gì đã xảy ra, ở bước nào, vào thời điểm nào, kéo dài bao lâu, lần thử nào và tác động đến output ra sao**. Một thiết kế tốt dùng structured events, severity nhất quán, timestamp UTC, run/task/attempt IDs, error codes và status rõ ràng. Thời gian elapsed cần đo bằng monotonic clock; queue wait, task duration, retry delay và pipeline wall-clock phải có semantics riêng.

Lỗi cần được phân loại trước khi retry. Timeout tạm thời có thể retry có giới hạn và backoff; schema mismatch, permission, invalid config hoặc quality gate failure thường cần dừng và điều tra. Failure record phải giữ đủ ngữ cảnh để tìm nguyên nhân, nhưng không được biến log thành nơi chứa PII, secrets hay raw data. Exception phải được propagate hoặc chuyển thành trạng thái failure rõ ràng; output partial không được publish như hoàn chỉnh.

Trong pipeline weekly bookings **hư cấu**, worker bắt đầu01:00:30Z và run kết thúc01:08:00Z, tương ứng450 giây elapsed; scheduled-to-finish là480 giây do queue wait30 giây. Các task durations cộng lại445 giây, khác elapsed5 giây do overhead/transition. Một failure độc lập với DATA_SCHEMA_MISMATCH, retryable=false và output chưa publish cần dừng để kiểm source contract, không retry mù. Ví dụ cho thấy log chỉ có ích khi **timeline, status, duration và output state được diễn giải đúng**, không phải khi có thật nhiều dòng.

**Ghi nhớ cuối bài:** ghi đúng sự kiện, đo đúng thời gian, phân loại đúng lỗi, nối đúng run/task và bảo vệ thông tin nhạy cảm. Một pipeline dễ vận hành không phải pipeline không bao giờ lỗi; đó là pipeline mà khi lỗi xảy ra, người có trách nhiệm có đủ telemetry để hiểu phạm vi, chọn cách phục hồi an toàn và xác nhận output chỉ được dùng sau khi các kiểm tra cần thiết hoàn tất.







