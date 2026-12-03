# Phân biệt log, số đo, dấu vết và sự kiện runtime

Khi một chương trình chậm, treo, tăng memory bất thường hoặc thất bại ở một bước khởi tạo, người vận hành cần biết điều gì đã xảy ra, xảy ra ở đâu, kéo dài bao lâu và ảnh hưởng tới thành phần nào. Một dòng log có thể cho biết một request gặp lỗi; một metric cho thấy latency tăng trên toàn service; một trace cho thấy request đã chờ lâu ở dependency nào; một event cho biết worker vừa restart hoặc runtime vừa chuyển trạng thái.

Bốn loại dữ liệu này thường được gọi là **logs (nhật ký)**, **metrics (số đo)**, **traces (dấu vết)** và **events (sự kiện)**. Chúng cùng phục vụ observability nhưng trả lời những câu hỏi khác nhau. Không loại nào thay thế hoàn toàn loại còn lại.

Bài học thuộc chương **Quan sát runtime** của module **RUNTIME_FUNDAMENTALS**. Runtime trong phạm vi này là runtime của **chương trình và phần mềm nói chung**, không gắn với một ngôn ngữ lập trình riêng. Các ví dụ áp dụng cho process, thread, task, worker, service, module loader, memory manager và hệ thống phân tán; API thu thập và định dạng telemetry cụ thể phụ thuộc nền tảng.

## 1. Observability là gì?

**Observability (khả năng quan sát)** là khả năng suy luận trạng thái và hành vi bên trong của một hệ thống từ những dữ liệu mà hệ thống phát ra trong khi hoạt động.

Một hệ thống có observability tốt giúp trả lời:
 
- Nó đang hoạt động bình thường hay không?
- Người dùng hoặc request nào đang bị ảnh hưởng?
- Thành phần nào đang chậm hoặc thất bại?
- Sự cố bắt đầu khi nào và thay đổi sau sự kiện gì?
- Tài nguyên nào đang bão hòa?
- Một request đã đi qua những thành phần nào?
- Lỗi chỉ xảy ra với một nhóm input, một phiên bản hay một worker?
- Sau khi deploy hoặc restart, hành vi có thay đổi không?

Observability không chỉ là thu thập thật nhiều dữ liệu. Dữ liệu phải đủ ngữ cảnh, có thể liên kết và có ý nghĩa để điều tra một câu hỏi cụ thể.

### 1.1. Observability và monitoring

**Monitoring (giám sát)** thường theo dõi các chỉ số và điều kiện đã biết, chẳng hạn CPU cao, disk gần đầy hoặc tỷ lệ lỗi vượt ngưỡng. Nó hữu ích để phát hiện vấn đề đã dự đoán trước.

**Observability** hướng tới việc điều tra cả những vấn đề chưa biết trước. Người vận hành có thể truy vấn, kết hợp log, metric, trace và event để tìm nguyên nhân mà không cần thêm một đợt triển khai chỉ để đoán xem điều gì đã xảy ra.

Hai khái niệm bổ sung cho nhau: monitoring phát hiện và cảnh báo; observability cung cấp dữ liệu để hiểu và giải thích hành vi.

## 2. Bốn loại telemetry trả lời bốn câu hỏi khác nhau

Có thể nhớ theo câu hỏi chính:

| Loại dữ liệu | Câu hỏi thường trả lời | Đơn vị quan sát |
| --- | --- | --- |
| **Log** | Một điều cụ thể đã xảy ra với thông tin gì? | Bản ghi có nội dung và ngữ cảnh |
| **Metric** | Hệ thống đang ở mức nào, thay đổi ra sao? | Giá trị số được đo và tổng hợp theo thời gian |
| **Trace** | Một công việc đã đi qua những bước nào, mất thời gian ở đâu? | Đường đi của một request/operation qua các span |
| **Event** | Một thay đổi hoặc sự kiện rời rạc nào vừa xảy ra? | Một sự kiện có thời điểm, loại và thuộc tính |

Ví dụ, một API bắt đầu trả lỗi chậm:

- Metric cho thấy tỷ lệ lỗi và p95 latency tăng.
- Trace cho thấy phần lớn thời gian nằm ở bước truy vấn database.
- Log của một request cụ thể ghi lại error code và context.
- Event cho biết connection pool vừa đạt trạng thái exhausted hoặc một deployment mới vừa bắt đầu.

~~~mermaid
flowchart TD
    A["Runtime hoạt động"] --> L["Logs: chi tiết từng lần xảy ra"]
    A --> M["Metrics: xu hướng và mức đo"]
    A --> T["Traces: đường đi và thời gian"]
    A --> E["Events: thay đổi / mốc rời rạc"]
    L --> Q["Điều tra sự cố"]
    M --> Q
    T --> Q
    E --> Q
~~~

## 3. Log là gì?

**Log (nhật ký)** là bản ghi mô tả một điều đã xảy ra hoặc một quyết định được đưa ra trong quá trình thực thi.

Một log record thường có:
 
- Timestamp.
- Severity/level.
- Message hoặc event name.
- Thành phần phát log.
- Process, instance hoặc thread context.
- Request/correlation ID nếu có.
- Error code và exception information nếu phù hợp.
- Các thuộc tính có cấu trúc khác.

Ví dụ:
 
~~~json
{
  "timestamp": "2026-12-03T10:15:22.184Z",
  "severity": "ERROR",
  "service": "document-worker",
  "event": "storage_write_failed",
  "request_id": "req-7f31",
  "worker_id": "worker-12",
  "error_code": "DISK_FULL",
  "retryable": false
}
~~~

Log giúp trả lời câu hỏi cụ thể: request nào thất bại, thao tác nào đang chạy, giá trị trạng thái nào được quan sát, lỗi nào được trả về.

### 3.1. Structured log và plain-text log

**Plain-text log** là thông điệp văn bản tự do:
 
~~~text
2026-12-03 10:15:22 ERROR worker-12: write failed: disk full
~~~

Nó dễ đọc trực tiếp nhưng khó truy vấn ổn định nếu format thay đổi.

**Structured log** lưu các field riêng biệt:
 
~~~json
{
  "timestamp": "2026-12-03T10:15:22Z",
  "level": "ERROR",
  "component": "worker-12",
  "operation": "write",
  "result": "failed",
  "reason": "disk_full"
}
~~~

Structured log giúp lọc theo field, nhóm lỗi, đếm số lần xuất hiện và liên kết với trace hoặc event. Message vẫn có thể có phần văn bản, nhưng dữ liệu quan trọng nên được biểu diễn bằng field ổn định.

### 3.2. Log level

Các hệ thống thường dùng một số mức:
 
- **TRACE:** chi tiết rất sâu, thường chỉ bật khi điều tra.
- **DEBUG:** thông tin hỗ trợ phát triển và chẩn đoán.
- **INFO:** mốc hoạt động bình thường đáng ghi nhận.
- **WARN:** tình huống bất thường nhưng hệ thống vẫn tiếp tục.
- **ERROR:** một operation thất bại hoặc cần xử lý.
- **FATAL/CRITICAL:** lỗi nghiêm trọng có thể khiến thành phần không thể tiếp tục.

Tên và ý nghĩa chính xác tùy logging framework. Điều quan trọng là định nghĩa nhất quán, tránh ghi mọi thứ ở ERROR hoặc dùng WARN cho tình huống thực sự làm mất dữ liệu.

### 3.3. Log theo sự kiện, không chỉ theo câu văn

Một log tốt nên ghi sự kiện có ý nghĩa:
 
- request_rejected
- worker_started
- module_load_failed
- connection_pool_exhausted
- transaction_committed
- runtime_shutdown_started

Tên sự kiện ổn định giúp truy vấn và tổng hợp tốt hơn. Không nên nhúng mọi giá trị động vào tên event; hãy để giá trị nằm trong field.

### 3.4. Log lỗi cần có ngữ cảnh

Một log operation failed thường không đủ. Nên có:
 
- Operation hoặc component.
- Resource/request ID.
- Error class/code.
- Thời điểm.
- Retryability hoặc trạng thái.
- Trace/correlation ID.
- Phiên bản phần mềm khi cần.

Không cần ghi toàn bộ payload để có ngữ cảnh. Có thể ghi kích thước, loại dữ liệu, identifier đã được phép hoặc một bản mô tả đã loại bỏ dữ liệu nhạy cảm.

## 4. Metric là gì?

**Metric (số đo)** là dữ liệu số được thu thập theo thời gian để mô tả trạng thái, lượng công việc hoặc hiệu năng của hệ thống.

Metric thường được tổng hợp theo chu kỳ hoặc cập nhật khi có thay đổi. Ví dụ:
 
- CPU utilization.
- Memory usage.
- Số thread đang hoạt động.
- Số request hoàn thành mỗi giây.
- Request error rate.
- Queue depth.
- Connection pool occupancy.
- Garbage collection pause duration.
- Số lần module load thất bại.

Metric hữu ích để nhận biết xu hướng, so sánh trước/sau deployment, đặt alert và xác định thời điểm sự cố bắt đầu.

### 4.1. Counter, gauge và histogram

Ba dạng metric thường gặp:

**Counter** là bộ đếm chỉ tăng (hoặc reset khi process khởi động lại), ví dụ tổng số request, lỗi hoặc retry. Khi phân tích tốc độ, hệ thống thường tính rate hoặc delta giữa các lần đọc.

**Gauge** là giá trị có thể tăng hoặc giảm, ví dụ memory hiện dùng, queue depth, số worker đang hoạt động hoặc số connection đang mở.

**Histogram** ghi nhận phân phối của các quan sát, ví dụ thời gian xử lý request hoặc kích thước payload. Nó hỗ trợ tính percentile gần đúng theo bucket hoặc cách biểu diễn mà backend hỗ trợ.

~~~text
Counter:
    requests_completed_total = 12000
    requests_completed_total = 12045

Gauge:
    active_workers = 8
    active_workers = 6

Histogram:
    request_duration_seconds:
        observations = 2500
        buckets = counts by duration boundary
~~~

Không nên dùng counter để biểu diễn giá trị có thể giảm như current memory; cũng không nên chỉ dùng average latency nếu cần phát hiện tail latency.

### 4.2. Units và semantics

Metric cần có đơn vị và ý nghĩa rõ:
 
- Byte, MiB hoặc GiB cho memory.
- Seconds hoặc milliseconds cho duration.
- Request/second cho throughput.
- Bytes/second cho bandwidth.
- Count cho số lượng object hoặc handle.
- Ratio hoặc percentage cho tỷ lệ.

Trộn đơn vị hoặc đổi semantics giữa phiên bản làm dashboard và alert dễ sai. Nên dùng tên metric và unit nhất quán.

### 4.3. Rate, average và percentile

- **Rate:** tốc độ thay đổi counter trong một khoảng thời gian.
- **Average:** giá trị trung bình; có thể che khuất các request rất chậm.
- **Percentile:** ngưỡng mà một tỷ lệ quan sát nằm dưới nó, ví dụ p95.
 
Nếu p95 latency là 800 ms, điều đó có nghĩa khoảng 95% quan sát nằm ở hoặc dưới ngưỡng đó theo cửa sổ và cách tính tương ứng; phần còn lại có thể chậm hơn.

Metric histogram cho latency thường hữu ích hơn chỉ lưu tổng và trung bình, vì nó giúp theo dõi phân phối.

## 5. Trace là gì?

**Trace (dấu vết)** mô tả đường đi của một request hoặc operation qua một hoặc nhiều thành phần. Trace thường gồm nhiều **span**.

Một span đại diện cho một đơn vị công việc có:
 
- Tên operation.
- Start time và duration.
- Parent/child relationship.
- Trace ID và Span ID.
- Status.
- Attributes.
- Events hoặc links gắn với span.

Ví dụ một request đi qua:
 
1. API ingress.
2. Authentication.
3. Business logic.
4. Database query.
5. External service.
6. Response serialization.

~~~mermaid
flowchart TD
    A["Trace: process request"] --> B["Span: ingress"]
    B --> C["Span: authentication"]
    C --> D["Span: business logic"]
    D --> E["Span: database query"]
    D --> F["Span: external service"]
    E --> G["Span: serialize response"]
    F --> G
~~~

Trace giúp trả lời: request cụ thể này đi qua đâu, bước nào chậm, dependency nào lỗi, thời gian được phân bổ như thế nào?

### 5.1. Trace ID và Span ID

- **Trace ID:** định danh một trace, thường dùng để nối các span thuộc cùng một operation xuyên nhiều thành phần.
- **Span ID:** định danh một span cụ thể trong cùng trace.
- **Parent Span ID:** cho biết span được tạo từ span nào trong cùng trace.

Log có thể mang Trace ID/Span ID để người điều tra chuyển từ trace sang log chi tiết của đúng request.

### 5.2. Distributed tracing

Khi request đi qua nhiều process hoặc service, trace context cần được truyền qua boundary. Thành phần nhận đọc context, tạo span con hoặc span liên kết và truyền context tiếp cho dependency.

Nếu context bị mất ở một bước, trace có thể bị chia thành nhiều phần không liên kết. Cần propagate context qua:
 
- HTTP hoặc RPC metadata.
- Message header.
- Queue envelope.
- Async task context.
- Callback hoặc scheduler boundary.
 
Không nên chỉ dựa vào thread-local context nếu công việc có thể chuyển thread, process hoặc queue.

### 5.3. Trace không phải call stack

Call stack mô tả các frame đang hoạt động tại một thời điểm trong một thread. Trace mô tả chuỗi operation theo thời gian, có thể đi qua nhiều thread, process và service.

Một trace có thể tồn tại sau khi các stack frame đã kết thúc. Ngược lại, một stack snapshot chỉ cho biết trạng thái tại thời điểm chụp, không mô tả toàn bộ hành trình request.

### 5.4. Span event và span link

Một span có thể chứa event đánh dấu mốc bên trong, ví dụ retry bắt đầu hoặc buffer được cấp. Span link có thể liên kết hai span không nằm trong quan hệ parent-child trực tiếp, hữu ích cho batch, fan-in/fan-out hoặc xử lý bất đồng bộ.

Không nên tạo một span cho mọi thao tác rất nhỏ nếu overhead và lượng dữ liệu vượt lợi ích điều tra. Cần chọn granularity phù hợp.

## 6. Event runtime là gì?

**Runtime event (sự kiện runtime)** là một bản ghi về một thay đổi hoặc mốc rời rạc trong vòng đời thực thi. Event thường mô tả một điều đã xảy ra tại một thời điểm, không nhất thiết là một lỗi.

Ví dụ:
 
- Process started hoặc stopped.
- Runtime initialized.
- Module loaded hoặc unloaded.
- Thread created hoặc terminated.
- Worker entered READY hoặc STOPPING.
- Garbage collection cycle started/completed.
- Memory pressure threshold crossed.
- Connection pool became exhausted.
- Configuration changed.
- Dependency invalidated.
- Runtime switched execution tier.
- Device context lost.
 
Event giúp tái dựng timeline và giải thích vì sao trạng thái hệ thống thay đổi.

### 6.1. Event khác log như thế nào?

Một event có thể được ghi vào log, nhưng hai khái niệm không đồng nhất:
 
- **Event** là mô hình biểu diễn một sự kiện có tên, thời điểm và thuộc tính.
- **Log** là cách ghi lại thông tin theo dạng record hoặc stream.
 
Một log text có thể không có schema event rõ. Một event có cấu trúc có thể được gửi tới event bus, telemetry collector hoặc audit store thay vì chỉ ghi vào file log.

### 6.2. Event khác metric như thế nào?

Event ghi một lần chuyển trạng thái cụ thể; metric tổng hợp số liệu qua thời gian.

Ví dụ:
 
- Event: worker_pool_scaled với from=4, to=8.
- Metric: active_workers=8.
- Event: memory_pressure_started.
- Metric: memory_used_bytes hoặc memory_pressure_level.
 
Event giúp biết thay đổi xảy ra lúc nào và vì sao; metric cho biết trạng thái và xu hướng trước/sau thay đổi.

### 6.3. Event có thể là nguồn tạo metric

Một hệ thống có thể nhận event request_completed rồi cập nhật counter và histogram. Nhưng nếu chỉ lưu metric tổng hợp, chi tiết từng event có thể không còn. Nếu chỉ lưu event thô, việc truy vấn xu hướng có thể tốn hơn. Pipeline có thể tạo cả hai dạng từ cùng một điểm instrumentation.

## 7. So sánh log, metric, trace và event

| Đặc điểm | Log | Metric | Trace | Event |
| --- | --- | --- | --- | --- |
| Dạng chính | Record có nội dung/field | Số đo | Tập span có quan hệ | Record sự kiện |
| Phạm vi thường gặp | Một thao tác hoặc mốc | Toàn service/component/nhóm | Một request/operation | Một lần chuyển trạng thái |
| Tốt nhất để | Chi tiết lỗi và ngữ cảnh | Xu hướng, saturation, alert | Đường đi và latency breakdown | Timeline và state transition |
| Dữ liệu thường có | Message, severity, attributes | Value, unit, labels | IDs, duration, parent, attributes | Event name, time, attributes |
| Aggregation | Có thể nhóm/truy vấn | Thường là trọng tâm | Có thể aggregate theo span/trace | Có thể đếm và nhóm |
| Cardinality | Có thể cao | Labels cần kiểm soát chặt | Trace IDs có cardinality cao | Phụ thuộc event attributes |
| Lưu trữ | Log store | Time-series store | Trace store | Event/log store hoặc stream |
| Câu hỏi điển hình | Lỗi cụ thể nói gì? | Có bao nhiêu lỗi? | Bước nào làm request chậm? | Worker chuyển sang trạng thái nào? |

Không cần ép mọi dữ liệu vào một backend. Quan trọng là có thể liên kết chúng qua timestamp, resource identity, request ID, trace context và version.

## 8. Ví dụ: điều tra một request chậm

Giả sử người dùng báo thao tác lưu tài liệu mất 8 giây.

**Metric** cho thấy:
 
- p95 latency của endpoint tăng từ 400 ms lên 6 giây.
- Database connection pool occupancy đạt 100%.
- Queue wait tăng.
- Error rate bắt đầu tăng sau một deployment.

**Trace** của request cụ thể cho thấy:
 
- Ingress: 10 ms.
- Authentication: 15 ms.
- Business logic: 40 ms.
- Chờ connection: 5.2 giây.
- Database write: 1.8 giây.
- Response: 20 ms.

**Log** của request ghi:
 
- request_id.
- Endpoint.
- Database timeout/retry.
- Worker ID.
- Error code nếu thất bại.

**Event** cho thấy:
 
- Deployment mới được kích hoạt.
- Connection pool configuration thay đổi.
- Pool đạt trạng thái saturated.
- Một số worker restart.

Kết hợp bốn loại dữ liệu giúp xác định mối liên hệ giữa thay đổi cấu hình, pool saturation và latency. Chỉ nhìn một log lỗi hoặc một metric CPU có thể không đủ.

## 9. Runtime signals và những gì nên quan sát

Runtime phát ra nhiều tín hiệu quan trọng ngoài request-level telemetry.

### 9.1. Process và service lifecycle

Theo dõi:
 
- Process start/stop/restart.
- Startup duration.
- Readiness và health state.
- Exit code hoặc termination reason.
- Configuration version.
- Build/release version.
- Uptime.
 
Các event lifecycle giúp nối sự cố với deployment, restart hoặc cấu hình mới.

### 9.2. Thread, task và scheduler

Theo dõi:
 
- Thread count.
- Runnable/blocked/waiting thread count nếu nền tảng cung cấp.
- Worker pool size và active count.
- Queue depth.
- Task wait duration.
- Scheduling delay.
- Task cancellation và failure.
 
Metric cho thấy xu hướng; event ghi worker được tạo/dừng; trace thể hiện thời gian một task chờ hoặc thực thi; log mô tả lý do task thất bại.

### 9.3. Memory và garbage collection

Theo dõi:
 
- Heap và native memory usage.
- Allocation rate.
- Live object/heap size nếu runtime cung cấp.
- GC count và pause duration.
- Memory pressure.
- Allocation failure/OOM.
- Cache size và eviction.
 
Không phải mọi runtime đều có garbage collector. Với runtime không dùng GC, vẫn cần quan sát allocation, free, fragmentation hoặc memory pool theo cơ chế của nền tảng.

### 9.4. Module và dependency

Theo dõi:
 
- Module load/unload.
- Load duration và failure reason.
- Dependency version.
- Symbol resolution failure.
- Plugin initialization/shutdown.
- Code cache và JIT compilation nếu có.
- Dependency invalidation.
 
Các event load/unload có thể giúp giải thích vì sao một component xuất hiện hoặc biến mất; metric có thể theo dõi số lần lỗi load; log ghi chi tiết dependency.

### 9.5. I/O và external resources

Theo dõi:
 
- File/socket handle count.
- Connection pool occupancy.
- I/O wait và throughput.
- Request tới external service.
- Timeout, retry và circuit breaker transition.
- Disk free space và write failure.
- Network error và retransmission nếu có metric.
 
Trace giúp phân bổ latency cho từng dependency; metric cho biết tình trạng tổng thể; log và event hỗ trợ điều tra một lần lỗi cụ thể.

## 10. Instrumentation: tạo telemetry ở đâu?

**Instrumentation** là việc thêm khả năng phát telemetry vào runtime hoặc ứng dụng. Có thể chia thành ba nhóm:

- **Code instrumentation:** developer thêm log, metric, span hoặc event tại điểm có ý nghĩa trong logic.
- **Library/runtime instrumentation:** thư viện hoặc runtime tự phát telemetry về hoạt động nội bộ.
- **Platform/agent instrumentation:** hệ điều hành, agent hoặc collector thu thập process, host, network và container signals.

### 10.1. Instrumentation thủ công

Developer biết rõ semantics của nghiệp vụ nên có thể ghi:
 
- Operation bắt đầu/kết thúc.
- Kết quả và error class.
- Queue admission/rejection.
- Transaction commit/rollback.
- Resource acquire/release.
- State transition.
 
Điểm instrumentation nên thể hiện mốc có ý nghĩa, không ghi log ở mọi dòng code.

### 10.2. Auto-instrumentation

Agent hoặc runtime hook có thể tự động tạo span cho HTTP client/server, database, messaging hoặc framework phổ biến. Điều này giúp có telemetry nhanh mà không sửa nhiều code.

Tuy nhiên, auto-instrumentation có thể:
 
- Không hiểu semantics nghiệp vụ.
- Tạo quá nhiều span.
- Bỏ sót context qua custom async boundary.
- Ghi attribute không mong muốn.
- Tăng overhead hoặc xung đột với manual instrumentation.
 
Nên kiểm tra output, sampling và privacy trước khi bật rộng.

### 10.3. Instrumentation tại boundary

Các boundary có giá trị quan sát cao:
 
- Ingress/egress.
- Queue enqueue/dequeue.
- Worker dispatch/completion.
- Database transaction.
- External RPC.
- File/network I/O.
- Module load/unload.
- Resource acquire/release.
- Cancellation và timeout.
 
Boundary giúp đo thời gian chờ, thời gian thực thi và lỗi theo từng giai đoạn.

## 11. Telemetry pipeline

Telemetry thường đi qua một pipeline trước khi được truy vấn:
 
1. Runtime/app tạo log, metric, trace hoặc event.
2. SDK/agent thu nhận và chuẩn hóa.
3. Processor thêm resource attributes, filter, redact hoặc batch.
4. Exporter gửi dữ liệu tới collector/backend.
5. Backend lưu trữ, index, aggregate và cung cấp query.
6. Dashboard, alert và trace/log explorer hiển thị dữ liệu.

~~~mermaid
flowchart LR
    A["Application / Runtime"] --> I["Instrumentation / SDK"]
    I --> P["Processor / Collector"]
    P --> F["Filter / redact / batch"]
    F --> B["Telemetry backend"]
    B --> D["Dashboard / query"]
    B --> R["Alert / investigation"]
~~~

Một số hệ thống gửi trực tiếp từ SDK tới backend; hệ thống khác dùng collector trung gian. Kiến trúc nên phù hợp với reliability, security, network topology và chi phí vận hành.

### 11.1. Resource attributes

Resource attributes mô tả nơi telemetry được phát ra:
 
- Service/component name.
- Service version.
- Environment.
- Host hoặc node identity.
- Process ID.
- Container/pod identity nếu có.
- Region/zone.
- Runtime name/version.
 
Những thuộc tính này giúp phân biệt cùng một metric hoặc log từ nhiều instance.

### 11.2. Instrumentation scope

Instrumentation scope mô tả thư viện hoặc module đã tạo telemetry, ví dụ tên và version của instrumentation package. Nó khác resource identity: resource nói telemetry đến từ đâu; scope nói ai đã instrument.

### 11.3. Timestamp và clock

Timestamp giúp nối dữ liệu giữa các hệ thống. Trong distributed tracing, clock của các máy có thể lệch nhau. Parent-child relationship và duration cục bộ của span thường đáng tin hơn việc suy luận thứ tự chỉ từ timestamp tuyệt đối giữa các host.

Nên đồng bộ clock theo cơ chế nền tảng và ghi nhận các giới hạn khi phân tích timeline phân tán.

## 12. Correlation và context propagation

Để nối log, metric, trace và event, cần các định danh và thuộc tính nhất quán:
 
- Request ID.
- Correlation ID.
- Trace ID.
- Span ID.
- Operation/job ID.
- Tenant hoặc account identifier đã được phép.
- Process/worker/instance identity.
- Deployment/version identity.

### 12.1. Correlation ID

Correlation ID là định danh chung cho một operation hoặc chuỗi công việc. Nó hữu ích ngay cả khi hệ thống không triển khai distributed tracing đầy đủ.

Ví dụ:
 
~~~text
request_id = req-7f31

log:
    request_id = req-7f31

event:
    request_id = req-7f31

trace:
    trace_id = 4bf92f...
    request_id = req-7f31
~~~

Không nên dùng một ID duy nhất cho mọi request. ID phải đủ phân biệt các operation và không chứa dữ liệu bí mật.

### 12.2. Context qua asynchronous boundary

Khi task được đưa vào queue, chạy trên worker khác hoặc xử lý sau một callback, context có thể bị mất nếu không được truyền rõ.

Cần truyền:
 
- Trace context.
- Correlation ID.
- Deadline.
- Baggage/attributes được phép.
- Tenant/security context theo contract.
 
Không nên truyền toàn bộ context nhạy cảm vào message chỉ để phục vụ tracing. Chỉ truyền trường thực sự cần thiết.

## 13. Sampling và volume control

Trace và log chi tiết có thể tạo lượng dữ liệu rất lớn. **Sampling** chọn một phần telemetry để lưu hoặc gửi, theo policy.

Các cách phổ biến:
 
- Head-based sampling: quyết định từ đầu trace.
- Tail-based sampling: quyết định sau khi đã quan sát trace, ví dụ giữ trace lỗi hoặc latency cao.
- Probabilistic sampling: chọn theo xác suất.
- Rate-limited sampling: giới hạn số lượng theo thời gian.
- Error-biased sampling: ưu tiên giữ trace có lỗi hoặc bất thường.
 
Sampling giúp giảm chi phí nhưng có thể làm mất một số trường hợp hiếm. Nếu chỉ sample ngẫu nhiên tỷ lệ thấp, một lỗi rất hiếm có thể không có trace được lưu.

### 13.1. Metrics và sampling

Metric thường được tổng hợp thay vì lưu từng observation. Nếu drop dữ liệu quá sớm, rate hoặc histogram có thể sai. Cần hiểu sampling diễn ra ở đâu và metric có được cập nhật trước khi sampling hay không.

### 13.2. Log sampling

Có thể sample log lặp lại rất nhiều, nhưng cần giữ:
 
- Lỗi nghiêm trọng.
- Log đầu/cuối của operation quan trọng.
- Một số mẫu đại diện.
- Các event phục vụ audit hoặc security.
 
Không nên sample tùy tiện audit record mà chính sách yêu cầu lưu đầy đủ.

## 14. Cardinality và label design

**Cardinality** là số lượng giá trị khác nhau của một thuộc tính hoặc tổ hợp labels.

Ví dụ label có cardinality thấp:
 
- service=api
- environment=production
- result=success|failure
 
Label có cardinality cao:
 
- request_id
- user_id
- full_url_with_query
- file_path
- exception_message
 
Nếu dùng ID riêng cho từng request làm metric label, số time series có thể tăng rất lớn, làm tăng chi phí và ảnh hưởng hiệu năng backend.

### 14.1. Metric labels nên ổn định và có giới hạn

Nên dùng:
 
- Operation name đã chuẩn hóa.
- Status class.
- Error category.
- Worker pool name.
- Region/environment.
 
Tránh dùng giá trị tùy ý từ user input làm label.

### 14.2. Dùng log/trace cho chi tiết có cardinality cao

Request ID hoặc user ID thường phù hợp hơn trong log hoặc trace attributes có policy retention/sampling, thay vì metric label. Có thể dùng exemplars để liên kết một quan sát metric với trace đại diện nếu backend hỗ trợ.

## 15. Retention, storage và chi phí

Không phải telemetry nào cũng cần giữ cùng thời gian:
 
- Metrics tổng hợp có thể cần lưu dài để phân tích xu hướng.
- Trace chi tiết có thể giữ ngắn hơn vì volume cao.
- Debug logs có thể chỉ bật tạm thời.
- Audit events có thể có yêu cầu retention riêng.
- Security events có thể cần integrity và access policy nghiêm ngặt.

Cần xác định:
 
- Retention theo loại dữ liệu.
- Sampling và downsampling.
- Compression.
- Indexing strategy.
- Storage tier.
- Quyền truy cập.
- Data deletion policy.
- Chi phí ingest và query.

Không nên bật debug log toàn hệ thống vô thời hạn. Khi cần tăng mức chi tiết để điều tra, hãy giới hạn phạm vi, thời gian và loại dữ liệu.

## 16. Alerting, SLI và SLO

Telemetry giúp xây dựng các chỉ số phản ánh trải nghiệm hoặc độ tin cậy.

- **SLI (Service Level Indicator):** chỉ số đo một khía cạnh dịch vụ, ví dụ tỷ lệ request thành công hoặc latency.
- **SLO (Service Level Objective):** mục tiêu mong muốn cho SLI trong một khoảng thời gian.
- **Alert:** thông báo khi một điều kiện cần hành động được thỏa mãn.

Ví dụ:
 
- SLI: tỷ lệ request thành công trong 5 phút.
- SLO: 99.9% request thành công trong cửa sổ 30 ngày.
- Alert: error budget burn rate tăng nhanh trong production.

### 16.1. Alert theo triệu chứng

Alert nên ưu tiên triệu chứng ảnh hưởng dịch vụ:
 
- Error rate tăng.
- p95/p99 latency vượt ngưỡng.
- Request không hoàn thành trước deadline.
- Queue wait vượt mức cho phép.
- Worker pool không đủ capacity.
 
CPU cao có thể là nguyên nhân hoặc chỉ là dấu hiệu. Alert theo CPU đơn lẻ có thể gây nhiễu nếu service vẫn đáp ứng tốt.

### 16.2. Alert theo nguyên nhân và resource

Một số alert hữu ích cho vận hành:
 
- Disk free space thấp.
- Memory pressure.
- File handle gần limit.
- Connection pool saturated.
- GC pause tăng.
- Module load failure tăng.
 
Nên kết hợp threshold, duration, trend và ảnh hưởng tới service. Alert quá nhạy có thể gây fatigue; alert quá chậm có thể bỏ lỡ sự cố.

## 17. Profiling và telemetry liên quan

**Profiling** đo cách chương trình sử dụng tài nguyên ở mức chi tiết hơn, ví dụ CPU samples, allocation hot spots, lock contention hoặc I/O wait. Profiling thường phục vụ phân tích hiệu năng sâu.

Nó có quan hệ với observability nhưng không đồng nhất với bốn loại dữ liệu chính:
 
- Metric cho biết hệ thống đang có triệu chứng gì.
- Trace chỉ ra request hoặc operation chậm ở đâu.
- Log/event cung cấp ngữ cảnh và mốc thay đổi.
- Profile cho biết code hoặc resource activity nào tiêu thụ thời gian/tài nguyên.

Có thể dùng metric để phát hiện CPU tăng, trace để chọn operation bị chậm và profiler để tìm function hoặc code path chiếm CPU.

### 17.1. Snapshot và dump

Thread dump, heap dump, core dump hoặc runtime snapshot là artifact chẩn đoán tại một thời điểm. Chúng không phải log/metric/trace thông thường nhưng có thể bổ sung dữ liệu khi hệ thống treo, memory tăng hoặc crash.

Dump có thể chứa dữ liệu nhạy cảm, pointer, nội dung memory hoặc credential; cần kiểm soát quyền và retention chặt chẽ.

## 18. Logging và telemetry không được làm hỏng runtime

Instrumentation cũng tiêu thụ tài nguyên:
 
- CPU để format và serialize.
- Memory cho buffer và queue.
- Thread hoặc worker để export.
- Network bandwidth.
- Disk và backend capacity.
- Lock hoặc synchronization.
 
Nếu log đồng bộ trên đường request, backend chậm có thể làm request chậm theo. Nếu telemetry queue không giới hạn, chính hệ thống observability có thể gây memory exhaustion.

### 18.1. Asynchronous export và bounded buffer

Có thể dùng buffer/queue giới hạn để tách application thread khỏi exporter. Khi buffer đầy, cần policy:
 
- Block trong thời gian rất ngắn nếu phù hợp.
- Drop telemetry ưu tiên thấp.
- Giữ error/security event theo policy.
- Tăng metric cho số record bị drop.
- Không làm request nghiệp vụ treo vô hạn vì telemetry.

Telemetry loss cần được quan sát. Nếu exporter drop dữ liệu mà không phát metric/event, người vận hành có thể tưởng rằng hệ thống không có lỗi.

### 18.2. Fail-open hay fail-closed?

Với telemetry thông thường, nhiều hệ thống chọn fail-open: backend observability lỗi không làm ứng dụng chính dừng. Tuy nhiên, audit/security record có thể có yêu cầu khác, ví dụ không cho phép một thao tác nhạy cảm tiếp tục nếu không ghi được audit.

Quyết định cần theo loại dữ liệu và policy. Không nên áp dụng một quy tắc cho mọi log, metric, trace và event.

## 19. Privacy và bảo mật telemetry

Telemetry có thể chứa:
 
- Personal data.
- Access token hoặc secret.
- Request payload.
- Đường dẫn file.
- Query parameter.
- Email hoặc identifier.
- Nội dung exception có dữ liệu đầu vào.
 
Cần:
 
- Data minimization: chỉ thu thập trường cần thiết.
- Redaction: loại bỏ hoặc che dữ liệu nhạy cảm.
- Access control theo role.
- Encryption khi truyền và lưu.
- Retention phù hợp.
- Audit việc truy cập telemetry.
- Tách audit/security stream khi cần.
- Tránh đưa secret vào label hoặc trace baggage.

Không nên dùng hash đơn giản để ẩn dữ liệu nhạy cảm có miền giá trị nhỏ; kẻ khác có thể dò ngược bằng cách thử các giá trị có thể đoán.

## 20. Runtime events và state transition

Một event hữu ích thường phản ánh chuyển trạng thái:
 
~~~text
component_state:
    NEW -> INITIALIZING -> READY -> STOPPING -> CLOSED
~~~

Có thể phát event tại các điểm:
 
- runtime_initialized
- worker_ready
- plugin_load_rejected
- connection_pool_saturated
- task_cancelled
- memory_pressure_detected
- runtime_shutdown_completed

Event nên có:
 
- Event name ổn định.
- Timestamp.
- Source/component.
- Entity/resource ID.
- State trước và sau nếu phù hợp.
- Reason/cause.
- Version/configuration context.
- Correlation/trace ID nếu liên quan.

### 20.1. Event và audit event

Runtime event mô tả điều đã xảy ra trong lifecycle. **Audit event** ghi nhận hành động có ý nghĩa về trách nhiệm và kiểm soát, ví dụ ai thay đổi cấu hình, ai cài plugin hoặc ai truy cập dữ liệu nhạy cảm.

Audit event thường cần:
 
- Actor identity.
- Action.
- Target resource.
- Result.
- Timestamp.
- Policy/authorization context.
- Integrity và retention controls phù hợp.

Một runtime event không tự động là audit record đủ chuẩn. Cần phân biệt mục đích và yêu cầu lưu trữ.

## 21. Ví dụ: một lỗi runtime qua bốn loại dữ liệu

Giả sử một worker không thể nạp plugin sau khi deploy.

**Metric:**
 
- plugin_load_failures_total tăng.
- worker_ready_duration_seconds tăng.
- Số worker READY giảm.

**Event:**
 
- deployment_started.
- plugin_load_rejected.
- worker_state_changed từ INITIALIZING sang FAILED.

**Trace:**
 
- Span worker_startup.
- Span resolve_plugin.
- Span verify_signature.
- Span load_dependency.
- Span initialize_plugin.

**Log:**
 
- Plugin ID và version.
- Resolved path.
- Dependency name.
- Error category.
- Policy decision.
- Worker/process ID.

Metric giúp phát hiện sự cố; event xác định mốc; trace phân rã startup path; log chứa chi tiết file hoặc dependency cụ thể. Kết hợp chúng giúp phân biệt lỗi signature, thiếu dependency, ABI mismatch hay permission issue.

## 22. Quy ước đặt tên và schema telemetry

Telemetry cần schema ổn định để dashboard, alert và công cụ truy vấn không bị phá khi implementation đổi.

Một schema tốt nên:
 
- Dùng tên nhất quán.
- Có unit và description cho metric.
- Có event name ổn định.
- Có field type rõ.
- Phân biệt timestamp xảy ra và timestamp thu nhận nếu cần.
- Có version khi schema thay đổi.
- Không nhúng dữ liệu động vào tên.
- Tránh field trùng nghĩa hoặc nhiều cách biểu diễn cùng một trạng thái.

### 22.1. Event time và observed time

- **Event time:** thời điểm sự kiện thực sự xảy ra theo nguồn phát.
- **Observed/ingest time:** thời điểm collector hoặc backend nhận dữ liệu.

Hai thời điểm có thể khác nhau do buffering, network delay hoặc clock skew. Khi điều tra, cần biết backend đang sắp xếp theo trường nào.

### 22.2. Schema evolution

Khi thêm field, đổi type hoặc đổi semantics:
 
- Giữ backward compatibility khi có thể.
- Đặt default cho field optional.
- Không tái sử dụng field cũ với ý nghĩa khác.
- Version hóa schema khi cần.
- Cập nhật dashboard và alert theo lộ trình.
- Kiểm tra consumer cũ có xử lý field mới không.

## 23. Sampling, cardinality và mất dữ liệu: các đánh đổi

Telemetry cần cân bằng giữa độ chi tiết, chi phí và độ tin cậy.

| Quyết định | Lợi ích | Rủi ro |
| --- | --- | --- |
| Log mọi request | Có chi tiết từng request | Volume và chi phí lớn |
| Sample trace | Giảm storage và ingest | Có thể bỏ sót trace hiếm |
| Metric label theo request ID | Truy vấn chi tiết | Cardinality bùng nổ |
| Buffer lớn | Chịu được exporter chậm | Memory tăng và dữ liệu có thể stale |
| Drop telemetry khi quá tải | Bảo vệ application | Mất dữ liệu điều tra |
| Giữ mọi debug log | Chi tiết cao | Rủi ro privacy và storage |

Policy nên xác định dữ liệu nào quan trọng nhất khi hệ thống quá tải. Audit/security record có thể cần độ bền cao hơn debug log; metric tổng hợp có thể cần được giữ ngay cả khi trace bị sample.

## 24. Điều tra sự cố theo hướng từ tổng quan tới chi tiết

Một quy trình điều tra có thể:

1. Bắt đầu từ alert hoặc metric cho thấy triệu chứng.
2. Xác định thời điểm, service, instance và phiên bản bị ảnh hưởng.
3. So sánh event gần thời điểm đó: deployment, restart, config change, resource transition.
4. Chọn trace đại diện hoặc trace lỗi để tìm span chậm/thất bại.
5. Mở log theo Trace ID, Request ID hoặc component ID.
6. Nếu cần, lấy profile, thread dump hoặc heap snapshot.
7. Đối chiếu trước/sau thay đổi và xác minh giả thuyết.
8. Ghi lại nguyên nhân, phạm vi ảnh hưởng và hành động khắc phục.

~~~mermaid
flowchart TD
    A["Alert / symptom"] --> B["Metric: phạm vi và thời điểm"]
    B --> C["Event: thay đổi gần thời điểm đó"]
    C --> D["Trace: operation / dependency"]
    D --> E["Log: chi tiết và error context"]
    E --> F["Profile / dump nếu cần"]
    F --> G["Xác minh nguyên nhân và tác động"]
~~~

Đây là một trình tự hữu ích, không phải quy tắc cứng. Nếu có một error log rõ ràng, có thể bắt đầu từ log; nếu người dùng cung cấp trace ID, có thể mở trace trước.

## 25. Những lỗi thiết kế observability thường gặp

- Chỉ ghi message văn bản, không có field ổn định.
- Không gắn request ID hoặc trace context.
- Dùng user ID hoặc request ID làm metric label.
- Chỉ đo average latency, bỏ qua p95/p99.
- Tạo span quá nhỏ hoặc không có ý nghĩa.
- Log cùng một exception ở mọi tầng, làm tăng volume.
- Ghi secret hoặc payload nhạy cảm.
- Dùng queue telemetry không giới hạn.
- Không có metric cho số telemetry bị drop.
- Không phân biệt event time và ingest time.
- Không ghi service version hoặc deployment identity.
- Sampling trace nhưng không ưu tiên lỗi hoặc latency bất thường.
- Dùng alert theo resource utilization mà không liên hệ với service impact.
- Cho rằng process crash luôn có thể ghi log trước khi thoát.
- Không kiểm thử pipeline khi collector/backend mất kết nối.

## 26. Những ngộ nhận thường gặp

**“Log và event là cùng một thứ.”** Không. Event là sự kiện có semantics; log là bản ghi/stream có thể chứa event, message hoặc thông tin chẩn đoán khác.

**“Metric cho biết chính xác request nào bị lỗi.”** Thường không. Metric tổng hợp theo thời gian và dimensions; cần trace/log để điều tra request cụ thể.

**“Trace chỉ dành cho microservices.”** Không. Trace hữu ích cả trong một process để phân rã operation thành các span và tìm điểm chậm.

**“Một trace chính là call stack.”** Không. Trace theo dõi operation qua thời gian và boundary; call stack là trạng thái frame tại một thời điểm.

**“Có trace thì không cần log.”** Không. Trace cho thấy đường đi và duration; log thường chứa error detail và context cụ thể.

**“Có log thì không cần metric.”** Không. Log chi tiết từng lần xảy ra không thay thế việc tổng hợp xu hướng, rate và saturation.

**“Event luôn là một lỗi.”** Không. Startup, shutdown, worker ready, config change hoặc cache invalidation đều có thể là event bình thường.

**“Thu thập càng nhiều telemetry càng tốt.”** Không. Volume, privacy, cardinality và overhead có thể làm hệ thống kém ổn định hơn.

**“Metric label có thể dùng mọi giá trị động.”** Không. Cardinality cao có thể làm backend tốn bộ nhớ và chi phí lớn.

**“Exporter lỗi thì application nên dừng.”** Không nhất thiết. Telemetry thông thường thường cần fail-open; audit hoặc security workflow có thể có policy khác.

**“Sampling chỉ là bỏ dữ liệu ngẫu nhiên.”** Không. Có thể chọn theo lỗi, latency, priority hoặc policy; quyết định cần được thiết kế để giữ những trace có giá trị điều tra.

**“Alert CPU cao luôn có nghĩa người dùng bị ảnh hưởng.”** Không. Cần kết hợp latency, throughput, queue và error rate.

## 27. Câu hỏi tự kiểm tra

**Tình huống 1.** Tỷ lệ request lỗi tăng trên toàn service. Loại telemetry nào phù hợp để phát hiện xu hướng này?

Metric, vì nó tổng hợp error rate theo thời gian. Sau đó có thể dùng trace và log để điều tra request cụ thể.

**Tình huống 2.** Một request chậm đi qua API, database và dịch vụ ngoài. Cần biết bước nào tiêu tốn thời gian. Nên dùng gì?

Trace với các span liên kết theo parent-child để phân rã thời gian của từng bước.

**Tình huống 3.** Một worker chuyển từ READY sang FAILED sau khi load plugin. Dữ liệu nào ghi nhận mốc chuyển trạng thái?

Runtime event. Log có thể bổ sung nguyên nhân chi tiết; metric có thể đếm số worker thất bại.

**Tình huống 4.** Một error log không thể liên kết với request hoặc trace nào. Thiếu điều gì?

Có thể thiếu request ID, correlation ID hoặc Trace ID/Span ID. Cần propagate context qua các boundary liên quan.

**Tình huống 5.** Dashboard metric tăng hàng triệu time series vì mỗi request có một label riêng. Vấn đề gì đang xảy ra?

Cardinality bùng nổ. Nên chuyển ID riêng sang log/trace và giữ metric labels ở các nhóm giá trị ổn định, có giới hạn.

**Tình huống 6.** Collector ngừng hoạt động và telemetry queue tăng liên tục. Vì sao đây là vấn đề runtime?

Instrumentation và exporter cũng tiêu thụ memory, CPU và thread. Queue cần bounded policy, drop counter và quyết định fail-open/fail-closed phù hợp.

**Tình huống 7.** Một trace không nối được qua worker bất đồng bộ. Có thể thiếu gì?

Trace context hoặc correlation metadata chưa được truyền qua message/queue boundary, hoặc context bị mất khi task chuyển thread.

**Tình huống 8.** Một metric cho thấy memory tăng nhưng không chỉ ra object hoặc code path gây tăng. Nên bổ sung dữ liệu gì?

Trace có thể xác định operation liên quan; allocation profile hoặc heap snapshot có thể tìm nguồn allocation và object retention; log/event giúp liên hệ với lifecycle hoặc deployment.

## Tổng kết

Log ghi chi tiết một điều đã xảy ra; metric đo trạng thái và xu hướng bằng số; trace mô tả đường đi và thời gian của một operation; event ghi nhận mốc hoặc chuyển trạng thái rời rạc. Chúng có thể được tạo từ cùng một điểm instrumentation và liên kết bằng timestamp, resource identity, request ID, trace context và version, nhưng mỗi loại phục vụ một câu hỏi khác nhau.

Một hệ thống observability hữu ích cần instrumentation có semantics rõ, schema ổn định, context propagation, kiểm soát sampling/cardinality/retention và policy bảo vệ privacy. Telemetry cũng tiêu thụ tài nguyên nên phải có buffer giới hạn, drop policy và metric cho chính pipeline thu thập. **Khi log, metric, trace và event bổ sung cho nhau, người vận hành có thể đi từ triệu chứng tổng thể tới request cụ thể, mốc thay đổi và nguyên nhân runtime mà không phải suy đoán từ một nguồn dữ liệu đơn lẻ.**
