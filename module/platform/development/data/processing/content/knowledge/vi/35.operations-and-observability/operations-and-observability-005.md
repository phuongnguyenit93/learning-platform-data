# Gắn log, chỉ số và trace với cùng ngữ cảnh xử lý

Một pipeline có thể đọc dữ liệu thành công nhưng lại sinh báo cáo sai, chậm bất thường hoặc mắc kẹt tại bước ghi kết quả. Khi đó, từng loại tín hiệu quan sát chỉ trả lời một phần câu hỏi: **log** cho biết sự kiện gì đã xảy ra, **metric (chỉ số)** cho biết tần suất và mức độ ảnh hưởng, còn **distributed trace** cho biết thời gian và quan hệ giữa các bước xử lý. Nếu ba tín hiệu không chia sẻ ngữ cảnh, người vận hành rất khó xác định chúng đang nói về cùng một batch, cửa sổ hay lần xử lý.

Bài học thuộc chương **Quan sát và vận hành** trong module **DATA_PROCESSING**. Ta sẽ gắn log, metric và trace cho các bước chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp bằng Java Collections/Stream API, đồng thời xem xét **batch, streaming, xử lý phân tán, checkpoint, backpressure, retry và kiểm chứng kết quả**.

Mục tiêu là thiết kế ngữ cảnh nhất quán, truyền nó qua các ranh giới xử lý và kiểm chứng rằng người vận hành có thể đi từ triệu chứng tổng quan đến đúng bước gặp vấn đề mà không phải ghi lại dữ liệu nghiệp vụ nhạy cảm.

## 1. Ba tín hiệu quan sát bổ sung cho nhau

| Tín hiệu | Câu hỏi chính | Ví dụ tại bước `join` | Giới hạn cần nhớ |
|---|---|---|---|
| **Log** | Điều gì xảy ra, trong tình huống nào? | `run_id=... stage=join error_code=KEY_MISMATCH` | Sự kiện có thể thiếu, trùng hoặc bị lấy mẫu |
| **Metric** | Có bao nhiêu lần, tốc độ/độ trễ ra sao, có vượt ngưỡng không? | Số bản ghi lỗi, p95 latency, consumer lag | Thường tổng hợp theo nhãn; không nên chứa ID riêng của từng bản ghi/run |
| **Trace** | Các thao tác liên hệ và mất thời gian ở đâu? | `read → normalize → join → aggregate → write` | Chỉ các trace được thu thập/lưu trữ mới truy vấn được; có thể lấy mẫu |

Ví dụ: metric cho biết tỉ lệ `join_unmatched` tăng từ 1% lên 18% trong 5 phút. Người vận hành tìm log theo khoảng thời gian và stage để biết version của bảng dimension vừa thay đổi, rồi mở trace có liên quan để thấy thời gian chờ đọc dimension tăng cao. Ba tín hiệu giúp kết luận nhanh hơn khi chúng cùng dùng **tên pipeline, stage, phiên bản và mốc thời gian** theo một quy ước.

**Correlation không nhất thiết là đưa cùng một ID vào mọi nơi.** Log và trace có thể gắn `run_id`/`trace_id` vì từng sự kiện có giới hạn lưu lượng; metric dạng time series phải dùng các nhãn có số lượng giá trị **hữu hạn và ổn định** như `pipeline`, `stage`, `outcome`. Nếu cần từ metric đi tới một trace cụ thể, có thể dùng **exemplar** khi hệ thống hỗ trợ, thay vì biến `trace_id` thành metric label.

## 2. Thiết kế ngữ cảnh xử lý chung

Trước khi thêm thư viện logging/tracing, hãy thống nhất định danh và ý nghĩa của từng trường.

| Trường | Phạm vi | Vai trò |
|---|---|---|
| `pipeline` | Tên logic ổn định, thuộc allowlist | Gom log/metric/trace của một pipeline |
| `stage` | Tên bước ổn định (`read`, `validate`, `join`, `write`…) | Định vị bước lỗi hoặc chậm |
| `run_id` | Một lần chạy logic hoặc một đơn vị công việc được xác định | Tìm log của cùng batch/job hoặc chuỗi cửa sổ |
| `attempt_id` | Một lần thử thực thi, thay đổi sau retry/restart | Phân biệt chạy lại với lần xử lý ban đầu |
| `trace_id` | Một trace của hệ thống phân tán theo chuẩn tracing | Mở cây span hoặc đường đi liên hệ |
| `span_id` | Một thao tác trong trace | Gắn log vào span đang thực thi |
| `partition`, `checkpoint_id` | Phân vùng và mốc tiến độ khi có ý nghĩa | Điều tra replay, lag và ranh giới commit |
| `window_start`, `window_end` | Cửa sổ event-time cụ thể | Điều tra late events, watermark và aggregate |
| `transform_version` | Phiên bản quy tắc/code/schema | So sánh các lần chạy trước/sau thay đổi |

Không phải stage nào cũng cần tất cả trường. Ví dụ, batch toàn file có `run_id` nhưng không nhất thiết có `partition`; streaming có `partition`/`checkpoint_id` hoặc `window` nhưng không phải mọi event đều có một run toàn cục. Với hệ thống liên tục, nên xác định rõ **đơn vị quan sát** (job, partition, micro-batch, window hay event) trước khi gắn ID.

### Phân biệt run, attempt và trace

- **`run_id`** xác định đơn vị xử lý logic. Khi replay cùng một batch vì lỗi, giữ nguyên `run_id` để tìm tất cả lần thử. ID phải là chuỗi opaque sinh độc lập với dữ liệu nhạy cảm.
- **`attempt_id`** tạo mới cho mỗi lần thử; có thể nhìn thấy lỗi ở attempt 1, thành công ở attempt 2.
- **`trace_id`** do hệ thống tracing cấp và quản lý theo quan hệ các span. Một replay sau nhiều giờ **có thể là trace mới**, nhưng vẫn gắn cùng `run_id`; có thể lưu tham chiếu hoặc span link giữa các lần nếu cần. Không cố ép mọi retry thuộc một trace duy nhất trong thời gian dài.
- **`span_id`** thay đổi theo thao tác; không tự tạo bằng cách cắt chuỗi `run_id`.

Trace ID, span ID theo chuẩn W3C Trace Context thường có dạng hex tương ứng **32** và **16** ký tự. Hệ thống phải sử dụng thư viện tracing/propagation để sinh và xác minh định danh hợp lệ, không tự dựng ID từ email, khóa nghiệp vụ hoặc offset.

Một sự kiện log cấu trúc có thể trông như sau:

```json
{
  "timestamp": "2026-11-29T03:00:08.120Z",
  "level": "INFO",
  "pipeline": "orders_daily",
  "stage": "join_catalog",
  "run_id": "c45eab80-5fad-4b11-a207-ff308b6b19c1",
  "attempt_id": "2",
  "trace_id": "7b00dfc36eae4573aa137bf451241c2e",
  "span_id": "e82ba756a35b710e",
  "transform_version": "v4",
  "input_rows": 10000,
  "output_rows": 9930,
  "unmatched_rows": 70,
  "event": "stage_completed"
}
```

Đây là **ví dụ dữ liệu giả lập**. Trong thực tế, `trace_id` và `span_id` phải được lấy từ span context hợp lệ đang hoạt động, và logger phải được cấu hình xuất trường dạng JSON hoặc định dạng có cấu trúc tương đương. Chỉ thêm key vào đối tượng ngữ cảnh mà không cấu hình backend log thì chưa chắc chúng xuất hiện trong hệ thống quan sát.

## 3. Mô hình lan truyền ngữ cảnh qua pipeline

```mermaid
flowchart TD
    A[Nhận input / batch / message] --> B[Tạo hoặc trích xuất ProcessingContext]
    B --> C[Span: read]
    C --> D[Span: validate / normalize]
    D --> E[Span: join]
    E --> F[Span: aggregate]
    F --> G[Span: write]
    G --> H[Commit kết quả và checkpoint]
    D -. log theo run và stage .-> L[(Kho log)]
    E -. metrics theo nhãn hữu hạn .-> M[(Kho metric)]
    F -. span và thuộc tính an toàn .-> T[(Kho trace)]
    G -. log + metric + span .-> L
    G -. counter / histogram .-> M
    G -. duration, status .-> T
```

Một cách triển khai hiệu quả là tạo **ProcessingContext bất biến**, rồi truyền nó tường minh qua các hàm cần biết lần xử lý:

```java
import java.util.Objects;
import java.util.UUID;

record ProcessingContext(
        String pipeline,
        UUID runId,
        UUID attemptId,
        String transformVersion) {
    ProcessingContext {
        Objects.requireNonNull(pipeline);
        Objects.requireNonNull(runId);
        Objects.requireNonNull(attemptId);
        Objects.requireNonNull(transformVersion);
    }
}
```

Ngữ cảnh này chứa định danh nghiệp vụ vận hành **được phép lưu**, không chứa bản ghi gốc, token, email hoặc mật khẩu. Các giá trị `pipeline` và `transformVersion` nên được lấy từ danh mục cấu hình/phiên bản đã duyệt, không trực tiếp từ request ngoài hệ thống.

`ProcessingContext` có thể được truyền qua:

1. Tham số hàm của các bước `normalize`, `filter`, `join`, `aggregate`.
2. Metadata của công việc trong queue hoặc header của message, có schema, giới hạn độ dài và kiểm tra nguồn.
3. Context tracing của thư viện quan sát (thường thông qua scope/context propagation).
4. Thông tin checkpoint/run được lưu bền vững khi một lần xử lý có thể bị khởi động lại.

Các cơ chế khác nhau phục vụ các phạm vi khác nhau. **Không nên dựa hoàn toàn vào `ThreadLocal` hoặc MDC** để truyền ngữ cảnh: chúng chỉ theo thread hiện tại và có thể bị mất khi công việc chuyển sang thread khác hoặc một worker khác.

## 4. Ghi log có cấu trúc theo ngữ cảnh

Với pipeline batch, nên log theo **sự kiện cấp stage** thay vì ghi toàn bộ bản ghi sau mỗi `map` hoặc `filter`.

```text
timestamp=... level=INFO  pipeline=orders_daily stage=read
run_id=R1 attempt_id=A1 event=stage_completed input_rows=10000

timestamp=... level=INFO  pipeline=orders_daily stage=validate
run_id=R1 attempt_id=A1 event=stage_completed
input_rows=10000 valid_rows=9900 rejected_rows=100

timestamp=... level=ERROR pipeline=orders_daily stage=write
run_id=R1 attempt_id=A1 error_code=SINK_TIMEOUT event=stage_failed

timestamp=... level=INFO  pipeline=orders_daily stage=write
run_id=R1 attempt_id=A2 event=stage_completed output_rows=9900
```

Trong ví dụ, `R1` là cùng một run nhưng `A1` và `A2` là hai attempt. Việc log lại stage ở attempt 2 không có nghĩa dữ liệu nghiệp vụ đã được ghi hai lần; **độ đúng đắn vẫn phải xác minh ở sink và checkpoint**.

### Chọn trường log và mức log

| Tình huống | Trường nên ghi | Không ghi mặc định |
|---|---|---|
| Bắt đầu/kết thúc stage | Run, attempt, stage, phiên bản, status, số lượng, thời gian | Toàn bộ input/output |
| Lỗi validation | Mã quy tắc, số dòng bị loại, số lỗi theo loại | Email, thông tin tài chính, bản ghi lỗi |
| Lỗi join | Mã lỗi, nguồn/đích logic, số unmatched | Khóa join chứa dữ liệu cá nhân |
| Lỗi sink/retry | Mã lỗi cố định, attempt, retry count, trạng thái commit nếu biết | Chuỗi kết nối, token, query có tham số |
| Hoàn tất checkpoint | Checkpoint ID, partition, tiến độ được xác nhận | Payload được checkpoint |

Chú ý xử lý message của exception: các exception từ database/HTTP có thể chứa URL, SQL parameter, header hoặc nội dung phản hồi. Nếu chưa bảo đảm an toàn, ghi **mã lỗi và phân loại** thay vì đưa nguyên `exception.getMessage()` hoặc toàn bộ stack trace ra hệ thống log công khai. Có thể lưu dữ liệu chẩn đoán sâu hơn ở kênh hạn chế với quy trình cấp quyền riêng.

Log cần giới hạn tốc độ, kích thước mỗi sự kiện và thời gian lưu. Khi một input xấu gây hàng triệu lỗi giống nhau, nên tổng hợp số lần xảy ra theo thời gian, tránh tạo ra chính một sự cố do hệ thống quan sát.

## 5. Metric: cùng ngữ nghĩa nhưng không gắn ID có cardinality cao

Trong metric, mỗi tổ hợp nhãn có thể tạo một chuỗi thời gian. Nếu một metric có nhãn `run_id` và mỗi ngày có 100.000 run, số series có thể tăng rất nhanh; nếu thêm `event_id` hoặc `customer_id`, vấn đề còn nghiêm trọng hơn.

Chọn một bộ nhãn thấp và ổn định:

```text
pipeline = orders_daily
stage    = validate | join | aggregate | write
outcome  = success | error
error_code = MISSING_FIELD | JOIN_MISS | SINK_TIMEOUT  # nếu số mã có hạn
```

| Nhóm metric | Mô tả | Ví dụ sử dụng |
|---|---|---|
| Counter bản ghi đã đọc/xử lý | Tăng theo số bản ghi đi qua mỗi stage | Phát hiện throughput giảm |
| Counter lỗi theo loại | Tăng khi có lỗi được phân loại | Phát hiện validation/retry bùng phát |
| Histogram thời gian stage | Phân bố thời gian xử lý | Tìm p95/p99 và stage chậm |
| Gauge/histogram queue hoặc in-flight | Mức tồn đọng tức thời | Phát hiện backpressure |
| Consumer lag/checkpoint age | Độ trễ so với tiến độ nguồn | Tìm partition chậm hoặc worker kẹt |
| Watermark lag/late events | Mức trễ theo event-time | Tìm vấn đề xử lý cửa sổ |
| Telemetry dropped/export failure | Mất tín hiệu quan sát | Biết khi nào dashboard không còn đủ bằng chứng |

Tùy công cụ, metric có thể có tên, đơn vị và hậu tố khác nhau. Quan trọng hơn tên chính xác là **định nghĩa rõ**: count tính theo record đã đọc, record đã thử xử lý, record đã ghi bền vững, hay record được xác nhận sau checkpoint? Không thể dùng chung một tên `processed_total` cho bốn ý nghĩa.

### Metric khi có retry hoặc replay

Một sự kiện có thể được xử lý lại sau lỗi giữa ghi kết quả và checkpoint. Vì vậy:

- Counter `attempted_rows` có thể tăng **mỗi lần thử**, kể cả cùng sự kiện được replay.
- Counter `rejected_rows` chỉ nên theo đúng quy tắc đếm đã công bố; nếu tính mỗi attempt, phải nói rõ.
- Counter `committed_rows` đo các thao tác đã được công bố thành công ở sink, nhưng metric quan sát vẫn không tự bảo đảm “exactly once” vì exporter có thể trễ/mất dữ liệu và mã instrumentation có thể chạy lại.
- **Doanh thu chính xác hoặc số dòng cuối cùng** phải lấy từ sink/đối soát bền vững, không dùng tổng metric như sổ cái nghiệp vụ.

Nếu hệ thống hỗ trợ **exemplar**, một mẫu quan sát histogram có thể gắn tham chiếu đến `trace_id` để từ biểu đồ độ trễ mở trace tương ứng. Exemplar khác với nhãn time series: nó không yêu cầu tạo chuỗi riêng cho mọi trace.

## 6. Trace: thấy ranh giới và thời gian xử lý

Một trace mô tả các **span** có quan hệ. Tùy quy mô và chính sách lấy mẫu, đơn vị trace có thể là một request, micro-batch hoặc job ngắn; không nên tạo một span riêng cho từng bản ghi trong luồng hàng triệu sự kiện/giây nếu điều đó làm nghẽn hệ thống.

```text
trace: batch orders_daily run=R1 attempt=A1
  read_source                   42 ms
  validate                    110 ms
  join_dimension              280 ms
    fetch_dimension           230 ms
  aggregate                    70 ms
  write_sink                  410 ms
    database_commit           350 ms
```

Mục đích của trace ở đây là cho biết tổng thời gian xử lý và stage nào chậm. Không gắn dữ liệu nguyên bản, email hay toàn bộ SQL vào span attribute/event.

**Đường đi không phải lúc nào cũng là một cây thẳng.** Với join hai nguồn, một output có thể phụ thuộc vào hai input/trace khác nhau. Khi phù hợp, dùng **span links** để mô tả quan hệ với nhiều ngữ cảnh nguồn, thay vì tự nhận một parent duy nhất chứa mọi nhân quả. Trong streaming liên tục, không nên giữ một root span hoạt động nhiều ngày; chia trace theo đơn vị công việc hữu hạn, rồi liên kết bằng run/checkpoint/window context.

### Sampling và mức độ đầy đủ

Sampling thường áp dụng cho trace chi tiết vì khối lượng có thể rất lớn. Có thể chọn:

- Lấy mẫu theo tỉ lệ ở đầu nguồn (head sampling) cho các lần xử lý thông thường.
- Ưu tiên giữ trace lỗi/chậm bằng cơ chế chọn sau khi quan sát kết quả (tail sampling), nếu hạ tầng hỗ trợ và có đủ ngân sách.
- Giữ metric tổng hợp và log trạng thái trọng yếu theo chính sách riêng; **không dựa vào trace đã sample** để tính chính xác số bản ghi hoặc tỉ lệ lỗi toàn pipeline.

Không có trace trong kho lưu trữ **không có nghĩa** stage không chạy; trace có thể không được lấy mẫu hoặc chưa xuất thành công. Phải hiển thị/giám sát tình trạng exporter và sampling để tránh suy luận sai khi điều tra.

## 7. Ví dụ Java 17: log, counter, histogram và span trong một stage

Ví dụ dùng **SLF4J MDC** và **OpenTelemetry API** để minh họa cách thu ba tín hiệu cho một bước `validate`. Cần bổ sung thư viện SLF4J, OpenTelemetry API/context, cấu hình SDK/exporter và backend log trong ứng dụng thực. Đoạn mã trình bày hợp đồng instrumentation, chưa phải một chương trình tự chạy độc lập.

```java
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.metrics.DoubleHistogram;
import io.opentelemetry.api.metrics.LongCounter;
import io.opentelemetry.api.metrics.Meter;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanContext;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.slf4j.MDC;

import java.util.List;
import java.util.Map;
import java.util.Objects;
import static io.opentelemetry.api.common.AttributeKey.stringKey;

record Order(String id, String region, long amountCents,
             boolean valid) {}

public final class ValidationTelemetry {
    private static final Logger LOG =
            LoggerFactory.getLogger(ValidationTelemetry.class);

    private final Tracer tracer;
    private final LongCounter acceptedRows;
    private final DoubleHistogram durationMs;

    public ValidationTelemetry(Tracer tracer, Meter meter) {
        this.tracer = Objects.requireNonNull(tracer);
        Objects.requireNonNull(meter);
        this.acceptedRows = meter.counterBuilder("processing_accepted_rows")
                .setUnit("{row}")
                .build();
        this.durationMs = meter.histogramBuilder("processing_stage_duration")
                .setUnit("ms")
                .build();
    }

    public long validate(
            List<Order> batch, ProcessingContext context) {
        Objects.requireNonNull(batch);
        Objects.requireNonNull(context);

        final String stage = "validate";
        final long started = System.nanoTime();
        String outcome = "error";
        Map<String, String> previousMdc = MDC.getCopyOfContextMap();

        Span span = tracer.spanBuilder("pipeline.validate")
                .setAttribute("pipeline.name", context.pipeline())
                .setAttribute("stage.name", stage)
                .startSpan();

        try (Scope scope = span.makeCurrent()) {
            MDC.put("pipeline", context.pipeline());
            MDC.put("stage", stage);
            MDC.put("run_id", context.runId().toString());
            MDC.put("attempt_id", context.attemptId().toString());

            SpanContext spanContext = Span.current().getSpanContext();
            if (spanContext.isValid()) {
                MDC.put("trace_id", spanContext.getTraceId());
                MDC.put("span_id", spanContext.getSpanId());
            } else {
                MDC.remove("trace_id");
                MDC.remove("span_id");
            }

            long validRows = batch.stream()
                    .filter(order -> order != null
                            && order.valid()
                            && order.region() != null
                            && order.amountCents() >= 0)
                    .count();

            // Nhãn metric chỉ sử dụng giá trị ít biến động.
            Attributes labels = Attributes.of(
                    stringKey("pipeline"), context.pipeline(),
                    stringKey("stage"), stage,
                    stringKey("outcome"), "success");
            acceptedRows.add(validRows, labels);

            LOG.info("stage_completed input_rows={} accepted_rows={} " +
                     "rejected_rows={}",
                    batch.size(), validRows, batch.size() - validRows);
            outcome = "success";
            return validRows;
        } catch (RuntimeException ex) {
            // Ghi mã lỗi ổn định; không đưa nội dung exception
            // hoặc dữ liệu bản ghi chưa duyệt vào telemetry.
            span.setStatus(StatusCode.ERROR, "VALIDATION_FAILED");
            LOG.error("stage_failed error_code=VALIDATION_FAILED");
            throw ex;
        } finally {
            Attributes labels = Attributes.of(
                    stringKey("pipeline"), context.pipeline(),
                    stringKey("stage"), stage,
                    stringKey("outcome"), outcome);
            durationMs.record(
                    (System.nanoTime() - started) / 1_000_000.0, labels);
            span.end();
            if (previousMdc == null) MDC.clear();
            else MDC.setContextMap(previousMdc);
        }
    }
}
```

Những điểm cần hiểu từ ví dụ:

1. **Cùng stage:** log, metric và span cùng dùng `pipeline`/`stage` và quy ước kết quả `success/error`. Người vận hành có thể lọc metric theo stage rồi tìm log theo thời gian.
2. **Định danh chi tiết:** `run_id` và `attempt_id` nằm trong log, `trace_id` và `span_id` lấy từ span đang hoạt động; **không** thêm các ID này vào metric labels.
3. **Thời lượng:** dùng `System.nanoTime()` để đo khoảng thời gian, còn timestamp log dùng đồng hồ thời gian thực. Không lấy hiệu hai timestamp `Instant.now()` để đo latency cần độ ổn định cao.
4. **MDC là trạng thái theo thread:** lưu/khôi phục map cũ trong `finally` để tránh rò ngữ cảnh sang công việc khác khi thread pool tái sử dụng thread. Khi dùng auto-instrumentation đã thêm trace ID vào log, tránh cài thêm cơ chế gây trùng/ghi đè sai.
5. **Ngữ nghĩa của counter:** `acceptedRows` ở ví dụ chỉ đếm số bản ghi qua bước validate **mỗi lần gọi hàm**. Nó không chứng minh dữ liệu đã commit tại sink. Nếu retry cùng batch, counter có thể tăng lại.
6. **Phần chẩn đoán:** demo chỉ ghi error code an toàn. Ở production, mã lỗi cần phân loại cụ thể; xử lý ngoại lệ/rollback và retry thuộc hợp đồng riêng của pipeline.

Trong hệ thống dùng `groupingBy`/`join`, có thể đặt span cho stage và ghi số `input_rows`, `output_rows`, `unmatched_rows`, `group_count` sau khi kết thúc. Không nên tạo log/span trong từng lời gọi `map` hoặc trong collector chạy song song nếu lưu lượng rất lớn.

## 8. Lan truyền context qua async, stream và worker phân tán

### 8.1. Java Executor và CompletableFuture

`MDC` dựa trên thread-local. Khi gọi `CompletableFuture.supplyAsync` hoặc submit task vào `ExecutorService`, ngữ cảnh log có thể không đi theo. Tracing context cũng cần được **capture và activate** đúng cách, trừ khi auto-instrumentation đã xử lý.

Ví dụ tạo wrapper để giữ cả OpenTelemetry context và MDC:

```java
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;
import org.slf4j.MDC;
import java.util.Map;
import java.util.Objects;
import java.util.concurrent.Executor;

final class ContextAwareTasks {
    private ContextAwareTasks() {}

    static Runnable wrap(Runnable task) {
        Objects.requireNonNull(task);

        Context capturedTraceContext = Context.current();
        Map<String, String> capturedMdc = MDC.getCopyOfContextMap();

        return () -> {
            Map<String, String> previous = MDC.getCopyOfContextMap();
            try (Scope scope = capturedTraceContext.makeCurrent()) {
                if (capturedMdc == null) MDC.clear();
                else MDC.setContextMap(capturedMdc);
                task.run();
            } finally {
                if (previous == null) MDC.clear();
                else MDC.setContextMap(previous);
            }
        };
    }

    static void submit(Executor executor, Runnable task) {
        executor.execute(wrap(task)); // Capture ở thread gửi.
    }
}
```

Nếu dùng thư viện hoặc agent đã tự động propagate context, cần tránh bọc hai lần một cách không cần thiết. Với tác vụ bất đồng bộ, span cha phải được quản lý theo **thời gian sống thực** của công việc; nếu kết thúc span ngay khi submit nhưng công việc còn đang chạy, cây trace có thể gây hiểu nhầm. Có thể tạo một span riêng cho công việc trong worker và nối quan hệ bằng context được capture.

**Parallel Stream:** `parallelStream()` có thể chạy công việc trên nhiều worker thread của ForkJoinPool. Không mặc định MDC/ThreadLocal của thread gọi sẽ có mặt trên từng phần tử. Hãy tránh side effect/log từng item trong `map`/`filter`, truyền ngữ cảnh tường minh khi cần và instrument ở ranh giới stage hoặc tác vụ phân vùng. Nếu thật sự phải truy vết từng task, cần cơ chế quản lý context/thread an toàn và ngân sách telemetry.

### 8.2. Message broker, checkpoint và replay

Khi công việc đi qua Kafka hoặc broker khác, context không tự di chuyển từ tiến trình gửi sang tiến trình nhận. Cần **inject/extract** ngữ cảnh tracing qua message header theo cơ chế propagation được chuẩn hóa (ví dụ W3C `traceparent` và `tracestate`) và chỉ truyền metadata nghiệp vụ đã duyệt.

Quy trình khái quát:

```text
producer:
    create / use current tracing Context
    inject trace headers via configured propagator
    add validated run_id, schema_version if needed
    publish message

consumer:
    extract trace headers using configured propagator
    validate business context and trust boundary
    start consume/process span with extracted context
    log stage + run/attempt, record low-cardinality metrics
    write durable result
    confirm checkpoint only as allowed by processing contract
```

Không tự sửa chuỗi `traceparent` bằng phép nối thủ công; dùng thư viện propagation để kiểm tra format và xử lý sampled flag. Header từ nguồn bên ngoài phải coi là dữ liệu **không đáng tin cậy**, có giới hạn kích thước và chính sách chấp nhận/bỏ qua rõ ràng; không dùng nó để quyết định phân quyền.

Sau khi crash/replay, `run_id` của cùng đơn vị logic có thể giữ nguyên, còn `attempt_id` thay đổi. Nếu một message được xử lý lại dưới một trace mới, log vẫn có thể nhóm các attempt theo `run_id`. Việc broker đã giao lại một message không chứng minh sink đã hoặc chưa commit; telemetry phải phân biệt **attempted**, **written** và **confirmed**.

### 8.3. Join nhiều nguồn và cửa sổ thời gian

Với streaming join hai nguồn, dữ liệu đầu ra có thể là kết quả kết hợp nhiều sự kiện đầu vào. Không nên lưu danh sách hàng nghìn trace ID đầu vào trong một span. Có thể:

- Gắn `window_start`/`window_end` và stage thống nhất vào log, checkpoint và sự kiện chất lượng.
- Sử dụng span links có giới hạn hoặc lấy mẫu các quan hệ nhân quả khi cần điều tra.
- Quan sát số `unmatched`, số late events, độ trễ watermark và kích thước state dưới dạng metric ít nhãn.
- Với sink cập nhật lại kết quả cửa sổ, gắn `output_version` hoặc `checkpoint_id` khi cần đối soát, tránh coi hai lần ghi là hai kết quả cuối.

Một số stage xử lý song song có thể hoàn thành không đúng thứ tự. Timestamp của log trên nhiều máy cũng có thể lệch nhau; quan hệ parent/link của span và checkpoint/event-time đáng tin cậy hơn việc suy luận thứ tự chỉ từ wall clock.

## 9. Gắn tín hiệu với vòng đời ghi kết quả và tiến độ

Trong pipeline có checkpoint, ba trạng thái quan trọng cần nhìn rõ là:

1. **`processed`:** phép tính đã chạy xong trong worker.
2. **`persisted`:** sink đã xác nhận kết quả bền vững theo hợp đồng.
3. **`confirmed`:** tiến độ được xác nhận để nguồn có thể chuyển qua phần tiếp theo.

Nếu worker chết sau khi sink commit nhưng trước checkpoint, sự kiện có thể được phát lại. Log ở attempt đầu tiên có thể ghi `persisted`, log ở attempt thứ hai ghi `replayed`; cả hai không có nghĩa nghiệp vụ bị cộng hai lần nếu sink có cơ chế idempotency.

Một bộ log/checkpoint hữu ích:

```text
run=R1 attempt=A1 stage=write event=sink_commit_ok rows=1500
run=R1 attempt=A1 stage=checkpoint event=checkpoint_failed code=TIMEOUT
run=R1 attempt=A2 stage=read event=replay_detected count=1500
run=R1 attempt=A2 stage=write event=deduplicated rows=1500
run=R1 attempt=A2 stage=checkpoint event=checkpoint_confirmed id=C42
```

Metric tương ứng có thể theo dõi `checkpoint_failures_total`, `replays_total`, `deduplicated_rows_total` và `checkpoint_age_seconds` với nhãn pipeline/stage/partition được giới hạn. Trace thể hiện thời gian sink commit hoặc checkpoint chậm.

**Đừng dùng log hoặc trace làm bằng chứng duy nhất để quyết định retry và chính xác một lần.** Các quyết định về commit/replay cần dựa vào trạng thái bền vững ở nguồn, sink, checkpoint và cơ chế dedup. Telemetry dùng để giải thích và cảnh báo, không thay thế giao thức xử lý dữ liệu.

## 10. Bảo mật và kiểm soát chi phí của ngữ cảnh quan sát

Ngữ cảnh xử lý phải giúp liên kết sự kiện mà không vô tình thành kho chứa bản sao dữ liệu nhạy cảm.

| Rủi ro | Cách phòng tránh |
|---|---|
| `customerId`, email hoặc order payload đi vào span/log | Chỉ cho phép trường từ schema đã duyệt; không serialize toàn bộ object |
| SQL, lỗi parse hoặc stack trace tiết lộ giá trị nhạy cảm | Dùng error code, thông báo đã kiểm duyệt; kiểm soát quyền truy cập |
| `run_id`/`trace_id` trở thành nhãn metric | Dùng nhãn ít cardinality, exemplar nếu được hỗ trợ |
| Tạo span/log trên từng phần tử của `Stream` | Ghi ở cấp stage, micro-batch hoặc cửa sổ; giới hạn sampling |
| Tích lũy MDC sai giữa các task của thread pool | Capture/restore đúng, xóa trong `finally` |
| Trace header bị giả mạo hoặc quá lớn | Kiểm tra nguồn, format, độ dài, không coi trace ID là chứng thực |
| Logging/exporter chặn luồng xử lý | Buffer hữu hạn, export bất đồng bộ, timeout và theo dõi dropped telemetry |
| Giữ log/trace vô hạn | TTL theo loại tín hiệu, phân quyền, kiểm tra vòng đời xóa |

Từ góc nhìn vận hành, **telemetry cũng là một hệ thống cần quan sát**. Theo dõi số log/trace bị drop, exporter queue, độ trễ xuất, sampling rate, mức sử dụng bộ nhớ, số series metric và chi phí lưu trữ. Khi exporter thất bại, cần biết dữ liệu quan sát có thiếu hay không để không đánh giá sai tình trạng pipeline.

## 11. Điều tra sự cố bằng chuỗi câu hỏi nhất quán

Giả sử dashboard báo cáo độ trễ tăng đột biến trong pipeline `orders_daily`.

| Bước điều tra | Công cụ/tín hiệu | Câu trả lời tìm kiếm |
|---|---|---|
| 1. Xác định phạm vi | Metric `stage_duration`, lag, lỗi | Stage nào chậm, từ thời điểm nào, bao nhiêu partition bị ảnh hưởng? |
| 2. Khoanh vùng lần chạy | Log theo `pipeline`, `stage`, khoảng thời gian | Có run, attempt, error code, version nào liên quan? |
| 3. Đi theo đường thực thi | Trace/span tương ứng | Độ trễ nằm ở join, I/O sink, checkpoint hay chờ queue? |
| 4. Phân biệt lỗi dữ liệu với lỗi vận hành | Counter lỗi/row count, log đã chuẩn hóa | Dữ liệu bị reject tăng hay tài nguyên/sink chậm? |
| 5. Kiểm chứng hậu quả | Trạng thái sink, checkpoint, bảng đối soát | Có mất/trùng kết quả hoặc backlog chưa được xử lý không? |
| 6. Đánh giá phục hồi | Metric sau khắc phục và log attempt mới | Lag, throughput, lỗi và kết quả đã về mức chấp nhận chưa? |

Ví dụ một lệnh truy vấn mang tính minh họa trong hệ thống metric kiểu Prometheus:

```promql
sum by (stage) (
  rate(processing_stage_failures_total{pipeline="orders_daily"}[5m])
)
```

Tên metric phải theo hệ thống thực tế; câu truy vấn này chỉ minh họa việc phát hiện stage lỗi mà **không chứa run ID**. Sau đó có thể lọc log theo `pipeline=orders_daily`, `stage=write`, khoảng thời gian xảy ra lỗi rồi dùng `trace_id` (nếu trace được thu thập) để mở đường thực thi cụ thể.

Với windowed aggregation, bổ sung metric watermark lag, số late events và số cửa sổ đang mở. Với join phân tán, quan sát thêm số cặp join sinh ra, skew giữa các partition, số byte shuffle và độ trễ đọc dimension. Chỉ xem CPU toàn cụm có thể che khuất một partition bị dồn nhiều dữ liệu.

## 12. Kiểm thử việc liên kết log, metric và trace

Không thể kết luận hệ thống “có observability” chỉ vì code gọi logger hoặc API tracing. Cần kiểm chứng dữ liệu thật sự được xuất, có đúng ngữ cảnh, không gây chi phí bất thường và giúp truy ra sự cố.

### Bộ kịch bản nên có

| Kịch bản | Điều cần kiểm tra |
|---|---|
| Batch thành công | Mỗi stage có log tổng hợp; metric tăng đúng theo định nghĩa; trace có span tương ứng nếu được sample |
| Validation loại 5/100 dòng | Log ghi `valid=95`, `rejected=5`; metric có mã lỗi; không chứa payload bị loại |
| Sink chậm | Histogram/trace phản ánh độ trễ; queue/lag có thể phát hiện; run vẫn truy vấn được từ log |
| Exception tại stage `join` | Log có mã lỗi và context; span lỗi có status an toàn; metric lỗi tăng |
| Retry sau crash | Cùng `run_id`, `attempt_id` mới; không mất context; kết quả sink được đối soát |
| `CompletableFuture`/Executor | Log trong worker vẫn có run/stage; trace parent/link hợp lý, không rò MDC sang task sau |
| Streaming window và late event | Mốc cửa sổ, checkpoint, watermark nhất quán với kết quả cuối |
| Trace không được lấy mẫu | Vẫn có metric/log cốt lõi theo chính sách; không suy ra stage chưa chạy |
| Exporter hỏng/queue đầy | Có cảnh báo dropped telemetry; pipeline xử lý lỗi xuất tín hiệu theo chính sách rõ ràng |
| Nhiều tenant đồng thời | Không lẫn ngữ cảnh, không đưa thông tin nhạy cảm vào nhãn/log |

### Một phép thử end-to-end có thể lặp lại

1. Tạo một batch cố định 100 đơn hàng, trong đó 5 đơn hàng không qua validation, 95 đơn hàng hợp lệ và 2 đơn hàng không ghép được với catalog.
2. Gắn `run_id` và `attempt_id` đã biết, chạy pipeline `read → validate → join → aggregate → write` với tracing bật cho lần thử này.
3. Kiểm tra log có các sự kiện cấp stage và ID liên kết; không có thông tin cá nhân từ bản ghi.
4. Kiểm tra metric theo đúng định nghĩa: validate nhận 100, chấp nhận 95, join unmatched 2; nhãn không chứa `run_id` hoặc `event_id`.
5. Truy vấn trace theo `trace_id` từ log, xác minh span của các bước và điểm chậm do test tiêm vào; không bắt buộc đồng hồ nhiều host hoàn toàn đồng bộ.
6. Tiêm lỗi sau khi ghi sink nhưng trước checkpoint, khởi động lại với cùng `run_id` và attempt mới. Kiểm chứng log cho thấy replay, nhưng kết quả ở sink không bị nhân đôi nhờ cơ chế bảo đảm của pipeline.
7. Giả lập trace exporter không nhận dữ liệu rồi xác minh metric/log cốt lõi và cảnh báo exporter tiếp tục phản ánh hoạt động theo chính sách.

Nếu test sử dụng một hệ thống tracing có sampling, phải **cấu hình sampling xác định cho môi trường test** hoặc chỉ assert có trace trong các case được đánh dấu sampled. Nếu collector/exporter gửi bất đồng bộ, chờ bằng polling có timeout và điều kiện cụ thể; không dựa vào một lần sleep tùy ý.

Ngoài độ đúng, cần đo tác động của instrumentation: độ trễ p95/p99, allocation, throughput, số event/giây, cardinality metric và byte xuất ra. Observability hữu ích phải có **ngân sách tài nguyên** để không tạo thêm backpressure khi pipeline chịu tải cao.

## 13. Bài tập áp dụng

Thiết kế giám sát pipeline streaming nhận sự kiện giao dịch, chuẩn hóa, lọc, join với danh mục sản phẩm, tổng hợp doanh thu theo cửa sổ 5 phút và ghi vào sink. Hệ thống có hai partition, worker sử dụng `CompletableFuture` để gọi dịch vụ dimension, có retry khi sink timeout.

1. Xác định danh sách trường trong `ProcessingContext`, độ bền qua restart, quy tắc tạo mới `attempt_id` và quan hệ với `trace_id`.
2. Thiết kế ba log event (`stage_completed`, `stage_failed`, `checkpoint_confirmed`) có trường an toàn, không chứa bản ghi nhạy cảm.
3. Chọn ít nhất năm metric với đơn vị, tập nhãn hữu hạn và định nghĩa rõ mỗi counter đếm theo attempt hay theo kết quả bền vững.
4. Vẽ các span từ consumer đến validate/join/aggregate/write; chỉ ra nơi cần capture context cho tác vụ async và nơi cần span links cho join hai nguồn.
5. Mô phỏng sink đã ghi thành công nhưng checkpoint thất bại, sau đó replay. Hãy mô tả cách tìm mọi attempt bằng log, quan sát retry qua metric và mở trace của từng attempt.
6. Nêu cách kiểm chứng không có dữ liệu cá nhân trong log/trace, không có run ID trong metric labels và không lẫn MDC giữa các worker thread.

**Tiêu chí hoàn thành:** người vận hành có thể bắt đầu từ một metric bất thường, tìm đúng log của stage/run, mở trace phù hợp khi có và đối chiếu trạng thái sink/checkpoint để kết luận nguyên nhân và ảnh hưởng; ngữ cảnh được lan truyền an toàn qua batch, async và streaming; chi phí quan sát nằm trong giới hạn đã thiết kế.
