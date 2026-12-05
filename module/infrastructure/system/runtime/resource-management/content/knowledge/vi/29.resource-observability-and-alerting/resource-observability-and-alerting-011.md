# Kết hợp metrics, log và trace theo dòng xử lý

Một request đi qua nhiều thành phần có thể chậm vì nhiều nguyên nhân khác nhau: chờ queue, chờ thread, lấy connection, chạy query, gọi HTTP, retry hoặc xử lý response. Metrics, log và trace cung cấp ba góc nhìn bổ sung để tìm nguyên nhân. Metrics cho biết xu hướng và mức độ ảnh hưởng trên toàn hệ thống; log ghi lại sự kiện cụ thể với ngữ cảnh; trace thể hiện đường đi, quan hệ nhân quả và thời gian của từng bước trong một request.

Không công cụ nào thay thế được hai công cụ còn lại. Một dashboard có thể cho thấy acquisition latency tăng nhưng không chỉ ra request cụ thể nào bị ảnh hưởng. Log có thể ghi timeout nhưng không cho biết request đã chờ ở queue hay database. Trace có thể chỉ ra một span chậm nhưng không đủ để đánh giá toàn bộ hệ thống đang suy giảm đến mức nào. Trong module **RUNTIME_RESOURCE_MANAGEMENT**, kết hợp ba tín hiệu giúp liên hệ triệu chứng với việc sử dụng CPU, heap, thread, file, socket, connection pool và buffer.

## 1. Ba tín hiệu trả lời ba nhóm câu hỏi

| Tín hiệu | Câu hỏi chính | Dữ liệu điển hình |
|---|---|---|
| Metrics | Điều gì đang thay đổi trên toàn service? | Request rate, error rate, latency, active threads, pool pending, heap usage |
| Logs | Sự kiện cụ thể nào đã xảy ra và với ngữ cảnh gì? | Timeout, rejection, connection failure, cleanup error |
| Traces | Một request đã đi qua những bước nào và chậm ở đâu? | Span duration, parent-child relationship, queue wait, DB call, retry |

Metrics thường được tổng hợp theo thời gian và dimension có giới hạn. Logs là các sự kiện riêng lẻ, có thể chứa nhiều trường hơn. Traces nhóm các span thành một đường xử lý có trace ID chung.

## 2. Bắt đầu từ một dòng xử lý end-to-end

Ví dụ một request tạo đơn hàng:

1. API gateway nhận request.
2. Service xác thực và kiểm tra tenant.
3. Request chờ executor hoặc admission permit.
4. Service lấy JDBC connection.
5. Service chạy query và ghi transaction.
6. Service gọi payment service qua HTTP.
7. Nếu lỗi transient, service retry theo deadline và retry budget.
8. Service serialize response và trả về caller.

Mỗi bước có thể tiêu thụ thread, CPU, heap, socket hoặc connection. Đặt tên phase nhất quán trong metrics, logs và spans để có thể nối cùng một hiện tượng qua các tầng.

Một trace hữu ích sẽ cho biết thời gian ở từng bước. Metrics cho biết có bao nhiêu request gặp tình trạng đó. Logs cung cấp chi tiết exception, policy và trạng thái cleanup của một request cụ thể.

## 3. Dùng metrics để phát hiện triệu chứng trên diện rộng

Metrics thích hợp để theo dõi xu hướng, saturation và SLO:

- Request rate và throughput.
- Error rate theo loại lỗi.
- Latency histogram p50/p95/p99.
- Executor active threads, queue depth và rejection.
- Connection pool active, idle, pending và acquisition latency.
- Heap used, allocation rate, GC pause và old-generation occupancy.
- Direct memory và buffer usage nếu instrumentation có.
- Open file descriptors, socket count và connection count.
- CPU usage, throttling và container memory pressure.
- Timeout, cancellation, retry và load shedding counters.

Metrics nên trả lời được câu hỏi service có đang tiến gần giới hạn tài nguyên hay không, và thay đổi bắt đầu vào thời điểm nào.

## 4. Dùng logs để hiểu một sự kiện cụ thể

Logs hữu ích khi cần biết một operation cụ thể đã thất bại ra sao:

- Request bị từ chối do hết admission capacity.
- Connection acquisition timeout.
- JDBC query timeout hoặc transaction rollback.
- HTTP downstream trả lỗi hoặc đóng socket.
- Task bị cancel hoặc executor shutdown.
- Buffer release hoặc temp-file cleanup thất bại.
- Retry bị dừng do hết deadline hoặc retry budget.

Log cần có event name, severity, timestamp, service, environment, dependency, outcome và trace context. Không ghi toàn bộ payload hoặc credential để có thêm ngữ cảnh; hãy ghi các thuộc tính đã được chọn lọc.

## 5. Dùng traces để thấy thời gian và quan hệ nhân quả

Distributed trace gồm một trace và nhiều span. Trace đại diện cho một logical operation; span đại diện cho một phase hoặc operation cụ thể.

Một span thường có:

- Operation name.
- Start time và duration.
- Parent span hoặc link.
- Attributes có giới hạn.
- Events tại các mốc quan trọng.
- Status/error.
- Trace ID và Span ID.

Trace cho biết request chờ 400 ms ở connection pool hay mất 400 ms trong query. Nó cũng cho thấy downstream call nào tạo ra phần lớn latency và retry nào đã xảy ra.

## 6. Trace ID và Span ID

Trace ID nhận diện một trace xuyên qua các service. Span ID nhận diện một span trong trace đó.

Một trace có thể có nhiều span:

~~~text
Trace ID: 4bf92f3577b34da6a3ce929d0e0e4736

  Span A: HTTP server request
    Span B: executor queue wait
    Span C: JDBC connection acquire
    Span D: database query
    Span E: HTTP client request
      Span F: retry attempt 2
~~~

Log event của một span có thể ghi trace_id và span_id để mở đúng trace. Trace ID không phải request payload hoặc secret; tuy nhiên, nó có thể liên kết dữ liệu giữa nhiều hệ thống nên vẫn cần quyền truy cập và retention phù hợp.

## 7. Propagate trace context qua service boundary

Để các service cùng ghi vào một trace, caller phải truyền trace context qua network. Chuẩn W3C Trace Context thường dùng các header:

- traceparent: trace ID, parent span ID và trace flags.
- tracestate: thông tin vendor-specific theo contract của chuẩn.

HTTP client instrumentation thường tự inject context nếu được cấu hình đúng. Server instrumentation trích xuất context từ request headers để tạo server span liên kết với caller.

Không tự tạo trace ID mới ở mỗi service nếu request vẫn thuộc cùng một logical trace. Nếu context bị mất ở một hop, trace sẽ bị tách thành nhiều trace rời và khó theo dõi toàn tuyến.

## 8. Propagate context qua thread và executor

Context thường được gắn với execution scope hiện tại. Khi submit task sang thread khác, context không phải lúc nào cũng tự truyền nếu executor hoặc instrumentation không hỗ trợ.

Ví dụ dùng OpenTelemetry Context để capture context hiện tại và wrap Runnable:

~~~java
Context parentContext = Context.current();

executor.execute(parentContext.wrap(() -> {
    Span span = tracer.spanBuilder("inventory.lookup")
            .startSpan();

    try (Scope scope = span.makeCurrent()) {
        lookupInventory();
    } catch (RuntimeException error) {
        span.recordException(error);
        span.setStatus(StatusCode.ERROR);
        throw error;
    } finally {
        span.end();
    }
}));
~~~

Ví dụ giả định tracer đã được cấu hình và executor có lifecycle riêng. parentContext.wrap() khôi phục context khi task chạy. Scope đóng trong try-with-resources để context của worker không rò sang task tiếp theo.

## 9. Context propagation trong CompletableFuture

Một async callback có thể chạy trên thread khác. Nếu context không được truyền, log và span bên trong callback có thể thiếu trace ID hoặc tạo trace không liên quan.

Có thể capture context trước khi submit và wrap Runnable/Supplier bằng API context propagation của instrumentation. Với OpenTelemetry Java, có thể dùng Context.wrap cho Runnable hoặc executor wrapper phù hợp phiên bản.

Không dựa vào ThreadLocal thủ công mà không có cleanup. Worker thread được tái sử dụng; context cũ còn sót có thể gắn nhầm trace vào request tiếp theo.

## 10. Baggage khác trace context

Baggage là các key-value metadata có thể được truyền theo trace context giữa service. Ví dụ có thể dùng tenant tier hoặc workload class nếu policy cho phép.

Baggage không phải nơi chứa toàn bộ request context:

- Mỗi key/value làm tăng kích thước header.
- Metadata được propagate qua nhiều service.
- Giá trị có thể đến từ caller nếu không kiểm soát.
- Baggage có thể làm lộ thông tin nội bộ hoặc nhạy cảm.
- Giá trị cardinality cao có thể làm backend khó xử lý nếu được dùng sai làm metric dimension.

Chỉ truyền các trường cần thiết, có giới hạn kích thước và nguồn đáng tin cậy. Không đưa access token, email, nội dung payload hoặc dữ liệu cá nhân vào baggage.

## 11. Structured logging giúp truy vấn chính xác

Structured log lưu sự kiện dưới dạng các trường có tên thay vì chỉ một chuỗi văn bản tự do.

Ví dụ JSON minh họa:

~~~json
{
  "timestamp": "2026-12-04T10:15:30.125Z",
  "level": "WARN",
  "event": "connection_acquire_timeout",
  "service": "order-service",
  "pool": "orders-db",
  "timeout_ms": 250,
  "active": 30,
  "idle": 0,
  "pending": 18,
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "outcome": "rejected"
}
~~~

Các trường phải có kiểu dữ liệu và tên ổn định. Dùng timestamp chuẩn UTC, số cho duration/count và boolean cho trạng thái. Không parse các con số từ câu log tự do nếu có thể ghi trực tiếp thành field.

## 12. Đưa trace context vào log

Khi log nằm trong một span đang active, ghi trace_id và span_id giúp người vận hành nhảy từ log tới trace.

Có thể dùng OpenTelemetry logging instrumentation hoặc tích hợp MDC của logging framework. Nếu tự đưa giá trị vào MDC, phải lưu và khôi phục giá trị cũ trong finally vì thread pool tái sử dụng worker.

Ví dụ khái niệm:

~~~java
SpanContext spanContext = Span.current().getSpanContext();
String previousTraceId = MDC.get("trace_id");
String previousSpanId = MDC.get("span_id");

if (spanContext.isValid()) {
    MDC.put("trace_id", spanContext.getTraceId());
    MDC.put("span_id", spanContext.getSpanId());
}

try {
    logger.info("Inventory lookup started");
    lookupInventory();
} finally {
    if (previousTraceId == null) {
        MDC.remove("trace_id");
    } else {
        MDC.put("trace_id", previousTraceId);
    }
    if (previousSpanId == null) {
        MDC.remove("span_id");
    } else {
        MDC.put("span_id", previousSpanId);
    }
}
~~~

Ví dụ lưu và khôi phục giá trị MDC trước đó để không xóa context của scope bên ngoài. Trong ứng dụng thực tế, ưu tiên logging integration hỗ trợ OpenTelemetry context scope và restoration an toàn; nếu tự quản lý MDC, luôn khôi phục trong finally.

## 13. Không đưa trace ID thành metric label

Trace ID và span ID có cardinality gần như mỗi request một giá trị. Nếu dùng chúng làm metric label, mỗi request có thể tạo time series mới và làm backend metrics tăng mạnh.

Dùng trace ID trong log và trace. Metrics nên dùng dimension có tập giá trị giới hạn như:

- service.
- environment.
- route template, không phải full URL.
- dependency name.
- pool name.
- operation type.
- status class.
- error category.
- workload class.

Nếu cần nối metric sample tới một trace cụ thể, dùng exemplars khi metrics backend hỗ trợ thay vì tạo label trace_id.

## 14. Exemplars nối histogram với trace

Exemplar là metadata mẫu gắn với một observation trong metric, thường chứa trace ID hoặc tham chiếu tới trace. Nó cho phép người vận hành nhìn thấy histogram latency tăng rồi mở một trace đại diện.

Exemplar không thay metric label và không lưu mọi trace ID trong mọi sample. Nó là liên kết có chọn lọc giữa metric observation và trace.

Cần xác minh exporter, Prometheus version, metrics backend và tracing backend có hỗ trợ exemplar end-to-end. Nếu pipeline loại bỏ exemplar, dashboard có thể không có link dù ứng dụng đã tạo trace context.

## 15. Tổ chức span theo phase có ý nghĩa

Một trace không nên tạo span cho mọi dòng code. Tạo span cho các operation có ý nghĩa về latency, dependency hoặc ownership:

- HTTP server request.
- Queue wait hoặc task execution.
- Semaphore/admission wait.
- JDBC connection acquisition nếu instrumentation hỗ trợ.
- Database query.
- HTTP client request.
- Retry attempt.
- File upload/download.
- Buffer processing hoặc external call có latency đáng kể.

Tên span nên mô tả operation, không chứa ID động hoặc payload. Span quá nhỏ làm trace lớn và tăng overhead; span quá lớn thì không chỉ ra phase gây chậm.

## 16. Dùng span events cho mốc bên trong operation

Không phải mọi sự kiện đều cần span riêng. Span event phù hợp cho mốc quan trọng bên trong một operation:

- Retry scheduled.
- Deadline nearly exhausted.
- Response body consumption started.
- Cancellation requested.
- Resource cleanup completed.
- Queue task expired before start.

Event nên có timestamp và một số attribute hữu ích, không chứa payload lớn hoặc dữ liệu nhạy cảm. Với sự kiện lặp lại rất nhiều, metrics/counters thường phù hợp hơn span event.

## 17. Đo queue wait và execution riêng

Nếu một task mất tổng cộng 900 ms, cần biết nó chờ queue bao lâu và thực thi bao lâu.

Tách hai phase:

- Queue wait: từ lúc task được nhận vào queue tới khi worker bắt đầu.
- Execution: từ lúc worker bắt đầu tới khi task kết thúc.

Metrics có thể gồm queue_wait_seconds, task_execution_seconds, queue_depth và rejected_total. Trace có thể biểu diễn queue wait thành span/event hoặc attribute duration tùy instrumentation.

Không gọi queue wait là execution time. Hai loại thời gian có nguyên nhân và cách xử lý khác nhau.

## 18. Đo connection pool trong cùng trace

Khi request dùng JDBC, cần liên hệ:

1. Request span.
2. Connection acquisition duration.
3. Query span hoặc database client span.
4. Transaction duration nếu instrumentation có.
5. Connection return/cleanup event nếu cần điều tra leak.

Acquisition time dài nhưng query span ngắn gợi ý pool wait hoặc connection creation. Query span dài gợi ý database execution/network. Connection usage dài hơn query span có thể cho thấy application giữ connection trong xử lý khác.

Không phải JDBC instrumentation nào cũng tạo span riêng cho pool acquisition. Có thể cần đo timer tại DataSource boundary và dùng span event/attribute có giới hạn.

## 19. Đo resource lifecycle qua metrics và trace

Các resource runtime có thể được quan sát bằng những cặp tín hiệu:

| Resource | Metrics | Trace/log |
|---|---|---|
| Thread/executor | active, queue depth, rejection | queue wait, task execution, cancellation |
| Connection pool | active, idle, pending, acquire latency | acquire timeout, query span, usage duration |
| Heap | used, committed, allocation, GC pause | request phase gây allocation hoặc dump sự cố |
| Direct buffer | bytes/count, allocation failures | buffer ownership và cleanup event |
| Socket | open connections, errors, timeout | connect, TLS, request/response span |
| File | open FD, temp bytes, cleanup failures | file operation và cleanup event |
| CPU/container | usage, throttling, pressure | span dài, task CPU-heavy, scheduling delay |

Metrics thể hiện mức sử dụng tổng thể. Trace và log giúp xác định request hoặc operation nào tạo ra thời gian giữ resource.

## 20. Correlate retry attempts trong cùng logical request

Retry là nhiều attempt của cùng một logical operation. Trace nên giữ quan hệ với request gốc và phân biệt từng attempt.

Một mô hình:

~~~text
order.create (root)
  ├─ inventory.call attempt=1 (error)
  ├─ retry.backoff (event)
  ├─ inventory.call attempt=2 (timeout)
  └─ inventory.call attempt=3 (success)
~~~

Mỗi attempt nên có attempt number, dependency và outcome dưới dạng attribute có giới hạn. Không tạo root trace mới cho mỗi retry nếu chúng cùng một logical request.

Nếu retry được schedule rất lâu hoặc chạy trong một workflow nền độc lập, span link có thể phù hợp hơn parent-child thông thường. Chọn quan hệ theo semantics và khả năng backend hiển thị.

## 21. Correlate timeout, cancellation và cleanup

Timeout có thể làm caller ngừng chờ trước khi operation thực sự dừng. Observability cần phân biệt:

- Deadline exceeded.
- Cancellation requested.
- Cancellation acknowledged/operation ended.
- Resource released.
- Cleanup failed.

Ghi các mốc này dưới dạng metric, log hoặc span event phù hợp. Ví dụ cancellation_lag đo khoảng từ lúc yêu cầu hủy tới lúc operation thực sự kết thúc.

Không ghi cleanup completed ngay khi Future wrapper hoàn tất timeout nếu worker hoặc transport vẫn đang dùng resource. Sự kiện phải phản ánh lifecycle thật của owner.

## 22. Correlate logs theo trace và request

Một log record có thể có:

- trace_id và span_id.
- request_id nếu hệ thống có ID riêng với contract rõ.
- service và instance.
- route template hoặc operation name.
- dependency/pool.
- outcome/error category.
- attempt number.
- duration và deadline remaining.
- resource state liên quan.

Request ID và trace ID có mục đích khác nhau. Request ID có thể do gateway hoặc application tạo cho một request boundary; trace ID theo chuẩn tracing và có thể bao gồm nhiều service/span.

Không dùng một giá trị do caller tùy ý cung cấp làm định danh tin cậy nếu nó có thể gây log injection hoặc giả mạo correlation.

## 23. RED và USE cho dashboard

Hai cách nhóm dashboard hữu ích:

**RED** cho request/service:

- Rate: số request mỗi giây.
- Errors: tỷ lệ request lỗi.
- Duration: latency phân phối.

**USE** cho resource:

- Utilization: mức sử dụng.
- Saturation: mức xếp hàng hoặc chờ.
- Errors: lỗi liên quan resource.

Ví dụ với connection pool: utilization là active/maximum; saturation là pending/acquisition wait; errors là acquisition timeout hoặc creation failure.

Với executor: utilization là active workers; saturation là queue depth/wait; errors là rejected tasks hoặc task failure.

## 24. Chọn metric dimensions có cardinality hữu hạn

Mỗi tổ hợp label tạo time series. Label động như user ID, request ID, trace ID, SQL text hoặc full URL có thể tạo cardinality rất lớn.

Nên dùng:

- route template như /orders/{id}.
- dependency name có danh sách cấu hình.
- pool name cố định.
- status class như 2xx/4xx/5xx.
- error type đã chuẩn hóa.
- workload class hoặc tenant tier có tập hữu hạn.

Nếu cần tenant-level diagnosis, dùng sampled logs/traces, top-N aggregation hoặc bounded cohort. Không xuất metric time series riêng cho mọi tenant mà không có cardinality budget.

## 25. Sampling trace có chủ đích

Trace sampling giảm chi phí lưu trữ và truyền dữ liệu. Có thể dùng:

- Head sampling: quyết định sớm khi trace bắt đầu.
- Tail sampling: quyết định sau khi quan sát trace, ví dụ giữ trace lỗi hoặc latency cao.

Head sampling đơn giản và giảm overhead sớm, nhưng có thể bỏ lỡ trace chỉ trở nên chậm ở cuối. Tail sampling giữ được trace đáng chú ý hơn nhưng cần collector giữ buffer và có capacity.

Nếu tail sampling, cấu hình memory, decision wait và overflow policy cho collector. Sampling phải nhất quán đủ để trace xuyên nhiều service không bị đứt theo cách khó hiểu; dùng trace-aware sampling hoặc cơ chế propagation phù hợp.

## 26. Giữ trace lỗi và latency cao

Một policy có thể ưu tiên giữ:

- Trace có status error.
- Trace vượt latency threshold.
- Trace có exception hoặc timeout.
- Trace có retry count cao.
- Trace từ một workload class quan trọng.

Không nên giữ mọi trace lỗi với payload đầy đủ nếu có dữ liệu nhạy cảm. Sampling policy và retention phải tuân thủ quyền truy cập, dung lượng và privacy requirements.

Trace sampling không thay thế error counters. Dù trace bị sample out, metrics vẫn phải ghi nhận lỗi và timeout.

## 27. Logs cũng cần sampling và rate limiting

Một dependency lỗi có thể làm hàng nghìn request ghi cùng stack trace mỗi giây. Log volume có thể làm đầy disk, tăng network ingestion và làm backend logging chậm.

Dùng:

- Rate limit cho log lặp.
- Sampling cho success events có tần suất cao.
- Aggregated counter cho số lần xảy ra.
- Một số log mẫu có trace ID để điều tra.
- Full detail cho các lỗi hiếm hoặc trạng thái cần audit.

Không sampling các audit event bắt buộc theo policy. Phân biệt operational logs với audit/security logs vì retention và completeness khác nhau.

## 28. Không log dữ liệu nhạy cảm

Trace attributes, baggage và logs có thể được export qua nhiều service và hệ thống lưu trữ. Không ghi:

- Access token, password hoặc secret.
- Authorization/Cookie headers.
- Full request/response body mặc định.
- Dữ liệu cá nhân không cần thiết.
- SQL parameter chứa thông tin nhạy cảm.
- Nội dung file hoặc buffer.

Dùng allowlist cho attributes và log fields. Nếu cần chẩn đoán payload, ghi kích thước, content type, checksum hoặc loại dữ liệu thay vì nội dung; chỉ thu thập dữ liệu chi tiết theo quy trình được phê duyệt.

## 29. Resource attributes và service identity

OpenTelemetry resource attributes mô tả nguồn phát telemetry, ví dụ service.name, service.version, deployment.environment.name, service.instance.id và cloud/container attributes.

Các thuộc tính này giúp lọc metrics/logs/traces theo service, version, environment và instance. Dùng giá trị ổn định, nhất quán qua các tín hiệu.

Không đưa request-specific data vào resource attributes vì chúng mô tả process/service instance, không phải một request. Request attributes thuộc span hoặc log event; metrics chỉ dùng dimension có cardinality kiểm soát.

## 30. Correlation giữa metric và trace trong incident

Một quy trình thực tế:

1. Dashboard báo connection acquisition p99 tăng.
2. Kiểm tra active, idle, pending và timeout rate.
3. Mở exemplar hoặc trace đại diện trong khoảng thời gian đó.
4. Xem span connection acquisition, query và downstream call.
5. Lấy trace_id/span_id từ trace để tìm structured logs tương ứng.
6. Đọc log timeout, pool state và transaction outcome.
7. So sánh với database latency, lock wait và CPU.
8. Xác định phase giữ connection lâu hoặc tạo connection chậm.
9. Kiểm tra cleanup và recovery sau khi tải giảm.

Metrics giúp xác định cửa sổ và mức độ ảnh hưởng; trace tìm phase; logs cung cấp sự kiện cụ thể và trạng thái.

## 31. Ví dụ một request bị chậm ở pool

Giả sử request latency p99 tăng lên 1,8 giây:

- Metrics: pool active = maximum, idle = 0, pending tăng, acquisition p99 = 700 ms.
- Trace: một request mẫu chờ connection 680 ms, query chỉ chạy 40 ms, sau đó gọi HTTP downstream 500 ms.
- Logs: acquisition timeout xuất hiện ở một số request khác; usage time cao ở batch transaction.
- Database metrics: query latency bình thường nhưng lock wait tăng trong một nhóm transaction.

Kết luận ban đầu không nên là “database cần thêm connection”. Trace và metrics cho thấy connection đang bị giữ lâu ở một workload; cần xem transaction scope, lock và batch concurrency trước khi tăng pool.

## 32. Ví dụ structured log cho resource rejection

~~~json
{
  "timestamp": "2026-12-04T10:15:31.250Z",
  "level": "WARN",
  "event": "admission_rejected",
  "service": "order-service",
  "dependency": "payment",
  "workload_class": "interactive",
  "reason": "concurrency_limit",
  "active": 12,
  "capacity": 12,
  "waiter_capacity": 20,
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7"
}
~~~

Log này giải thích vì sao request bị từ chối và cho phép mở trace. Capacity và active là snapshot tại thời điểm log; không dùng chúng như số liệu thay thế metrics time series.

## 33. Observability cho async task và message broker

Một message có thể được nhận ở service A rồi xử lý sau đó bởi worker ở service B. Trace context có thể được truyền qua message headers theo messaging instrumentation.

Cần quan sát:

- Publish latency và publish failures.
- Broker queue depth và oldest message age.
- Consumer lag và in-flight messages.
- Processing duration và retries.
- Ack/nack/dead-letter outcomes.
- Task cancellation và deadline expiration.

Nếu message được xử lý độc lập hoặc sau thời gian dài, span link có thể biểu diễn quan hệ với producer trace. Không giữ một server span mở trong nhiều giờ chỉ để biểu diễn message lifecycle.

## 34. Telemetry pipeline cũng tiêu thụ tài nguyên

Metrics exporter, log appender và trace exporter sử dụng thread, buffer, queue, CPU, network và memory. Khi telemetry backend chậm, queue export có thể tăng và gây áp lực lên application.

Cần đặt:

- Bounded batch/queue.
- Export timeout.
- Retry/backoff có giới hạn.
- Sampling và log rate limit.
- Memory limit cho collector.
- Drop policy có metric khi telemetry bị loại.
- Shutdown flush timeout hữu hạn.

Không để telemetry export block request thread hoặc tạo queue unbounded. Telemetry phải giúp quan sát hệ thống mà không trở thành nguồn overload mới.

## 35. Alerting phải dựa vào triệu chứng và tác động

Không alert chỉ vì một gauge cao trong một scrape. Dùng duration, rate và nhiều tín hiệu:

- Request error rate vượt SLO.
- p95/p99 latency tăng kéo dài.
- Connection acquisition timeout tăng.
- Executor rejection và queue age tăng.
- Heap/old-gen liên tục tăng hoặc GC pause vượt budget.
- CPU throttling cao cùng latency tăng.
- Open file descriptors gần limit.
- Pending tasks hoặc oldest message age tăng.
- Telemetry export drops tăng kéo dài.

Metrics là nguồn chính cho alert vì có thể tổng hợp ổn định. Logs và traces dùng để điều tra sau khi alert kích hoạt, không nên là điều kiện bắt buộc để alert hoạt động.

## 36. Correlation không có nghĩa mọi tín hiệu phải có cùng granularity

Metrics thường aggregate theo service, pool hoặc route template. Logs có thể theo event/request. Traces có thể theo logical operation và span.

Không cố đưa toàn bộ trace attributes vào metrics hoặc toàn bộ metrics vào mỗi log. Chọn các trường nối được nhưng giữ đúng mục đích và cardinality:

- Metric label: bounded dimensions.
- Log field: event context có chọn lọc.
- Span attribute: operation context có giá trị chẩn đoán.
- Resource attribute: service/process identity.
- Baggage: metadata nhỏ, đã kiểm soát và được phép propagate.

## 37. Kiểm tra chất lượng correlation

Một bộ kiểm tra observability nên xác minh:

1. Server request tạo trace/span hợp lệ.
2. Trace context được inject/extract qua HTTP.
3. Async task giữ đúng parent context hoặc link.
4. Log trong span có trace_id/span_id đúng.
5. MDC/context được restore sau khi task kết thúc.
6. Metric labels không chứa trace ID/request ID.
7. Exemplars có link tới trace nếu pipeline hỗ trợ.
8. Retry attempts nằm trong cùng logical trace hoặc có link rõ.
9. Error/timeout logs có outcome và phase.
10. Sampling không làm mất error metrics.
11. Telemetry exporter queue bounded và có drop metrics.
12. PII/secret không xuất hiện trong logs, baggage hoặc span attributes.

Test context propagation với executor tái sử dụng thread để phát hiện context leak giữa hai request liên tiếp.

## 38. Quy trình điều tra từ alert tới nguyên nhân

1. **Xác định tác động:** route, tenant class, dependency và thời điểm.
2. **Đọc RED metrics:** rate, errors và duration.
3. **Đọc USE metrics:** utilization, saturation và resource errors.
4. **Khoanh vùng resource:** thread, heap, pool, socket, file, buffer hoặc CPU.
5. **Mở trace đại diện:** tìm span có duration lớn hoặc lỗi.
6. **Tìm log liên quan:** dùng trace_id/span_id và event name.
7. **So sánh các tầng:** application, dependency, container và database.
8. **Xác định owner:** task nào đang giữ resource và lifecycle của nó.
9. **Kiểm tra recovery:** pending, active, latency và cleanup sau thay đổi.
10. **Ghi nhận bài học:** cập nhật dashboard, alert, runbook và test nếu cần.

Không bắt đầu bằng việc tăng pool hoặc thread count khi chưa xác định resource nào đang bão hòa.

## 39. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ có metrics | Không biết request cụ thể chậm ở đâu | Liên kết log và trace |
| Chỉ có logs | Khó thấy xu hướng và saturation | Metrics dashboard/alerts |
| Chỉ có traces | Sampling có thể bỏ sót, khó biết quy mô | Error/latency metrics |
| Không propagate trace context | Trace bị tách giữa service | W3C Trace Context và instrumentation |
| Async task mất context | Log/span không liên quan | Capture/wrap execution context |
| ThreadLocal không cleanup | Context rò sang request khác | Scope/MDC restoration |
| Trace ID làm metric label | Cardinality bùng nổ | Exemplar hoặc log/trace correlation |
| Span quá chi tiết | Overhead và trace volume lớn | Span theo phase có ý nghĩa |
| Log mọi retry/stack trace | Disk và ingestion bị quá tải | Rate limit, sampling, aggregate |
| Ghi payload/secret vào telemetry | Rò rỉ dữ liệu | Allowlist và redaction |
| Chỉ alert theo gauge | Alert nhiễu hoặc bỏ sót impact | Kết hợp duration, rate và SLO |
| Telemetry queue unbounded | Observability gây memory pressure | Bounded exporter queue và drop metrics |

## 40. Checklist review

- [ ] Metrics, logs và traces có vai trò riêng và được kết hợp.
- [ ] Request có trace ID và span ID hợp lệ.
- [ ] Trace context được propagate qua HTTP và messaging.
- [ ] Async executor/callback giữ đúng context.
- [ ] MDC hoặc ThreadLocal được restore/cleanup.
- [ ] Logs là structured và có timestamp, service, event, outcome.
- [ ] Logs có trace_id/span_id khi đang trong trace.
- [ ] Metrics có RED và USE signals phù hợp.
- [ ] Resource metrics bao phủ thread, heap, pool, socket, file, buffer và CPU.
- [ ] Pending, acquisition, queue wait và execution time được phân biệt.
- [ ] Retry attempts và cancellation/cleanup có correlation.
- [ ] Metric labels có cardinality hữu hạn.
- [ ] Trace ID được nối qua exemplar hoặc log, không làm label.
- [ ] Sampling giữ được error/slow traces theo policy.
- [ ] Logs và traces không chứa secret hoặc payload nhạy cảm.
- [ ] Telemetry exporter có queue, timeout và retry budget hữu hạn.
- [ ] Alert dựa vào tác động và saturation kéo dài.
- [ ] Runbook đi từ metric tới trace/log và resource owner.

Metrics cho biết hệ thống đang chịu áp lực ở đâu và mức độ ảnh hưởng; traces cho biết một request đã tiêu tốn thời gian ở phase nào; logs giải thích sự kiện và trạng thái cụ thể. Hãy propagate trace context xuyên qua service và async boundaries, ghi trace ID vào structured logs, giữ metric dimensions có cardinality hữu hạn và dùng exemplars khi cần nối histogram với trace. Khi ba tín hiệu được đặt cạnh nhau, đội vận hành có thể đi từ alert tới request, từ request tới resource đang bị giữ và từ resource tới owner chịu trách nhiệm cleanup.

