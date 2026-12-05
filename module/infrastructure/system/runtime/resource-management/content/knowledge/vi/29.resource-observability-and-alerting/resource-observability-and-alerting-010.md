# Theo dõi request đang xử lý, timeout, cancellation và rejection

Một dashboard chỉ hiển thị số request thành công và latency trung bình sẽ bỏ sót nhiều dạng nghẽn tài nguyên. Request có thể đang nằm trong queue, chờ connection, chạy trên worker, đã timeout ở caller nhưng operation phía sau vẫn hoạt động, hoặc bị từ chối trước khi được nhận. Mỗi trạng thái tiêu thụ tài nguyên khác nhau và cần được quan sát riêng.

Điểm quan trọng là tách **vòng đời request** khỏi **vòng đời operation**. Request HTTP có thể kết thúc khi trả 504 hoặc khi client disconnect, trong khi database query, HTTP call hoặc task đã submit vẫn chưa dừng. Nếu giảm gauge in-flight ngay khi caller timeout, dashboard sẽ báo hệ thống đã rảnh dù thread, socket và connection vẫn bị giữ.

Bài học thuộc module **RUNTIME_RESOURCE_MANAGEMENT**: học quản lý tài nguyên runtime của ứng dụng gồm CPU, heap và off-heap, thread, file, socket, connection pool và bộ đệm. Người học kiểm soát vòng đời cấp phát, đặt timeout, giới hạn tải, theo dõi chỉ số JVM/container và xử lý nghẽn hoặc rò rỉ. Trọng tâm là đo đúng request đang chờ/chạy, phân biệt timeout với cancellation thực tế, nhận diện rejection và liên kết các sự kiện đó với tài nguyên runtime.

## 1. Quan sát toàn bộ vòng đời request

Một request thường đi qua các trạng thái:

~~~text
OFFERED
   |
   +---- admission denied ----------------> REJECTED
   |
   v
ADMITTED
   |
   v
QUEUED / WAITING FOR RESOURCE
   |
   v
RUNNING
   |
   +---- normal result -------------------> COMPLETED
   |
   +---- error ---------------------------> FAILED
   |
   +---- deadline exceeded --------------> TIMED_OUT
   |
   +---- client disconnect/cancel -------> CANCEL_REQUESTED
                                              |
                                              v
                                      TERMINATED or STILL_RUNNING
~~~

Đây là mô hình quan sát khái niệm. Một request có thể bị timeout trong lúc queue, chờ pool hoặc đang chạy; cancellation có thể đến từ client disconnect, deadline, shutdown hoặc operator. Nhánh từ CANCEL_REQUESTED mô tả vòng đời operation bị hủy; request HTTP có thể đã terminal ở timeout/disconnect trong khi operation vẫn ở trạng thái STILL_RUNNING. CANCEL_REQUESTED là một sự kiện/trạng thái chuyển tiếp, không tự chứng minh công việc đã kết thúc.

### 1.1. Các mốc cần ghi nhận

| Mốc | Ý nghĩa | Tài nguyên liên quan |
|---|---|---|
| Offered | Request tới hệ thống | Ingress/network |
| Admitted | Request được chấp nhận | Admission slot |
| Queued | Đang chờ worker hoặc resource | Queue memory, request context |
| Started | Bắt đầu thực thi | Worker/thread, CPU |
| Waiting for pool | Đang chờ connection/resource | Pending borrower, deadline |
| Dependency started | Gửi operation xuống dependency | Socket, connection, downstream concurrency |
| Timeout observed | Caller/request hết deadline | Có thể vẫn còn operation |
| Cancellation requested | Đã gửi tín hiệu dừng | Cancellation coordinator |
| Operation terminated | Operation thật sự kết thúc/abort an toàn | Cho phép cleanup resource |
| Response completed | Caller nhận kết quả hoặc lỗi | Request lifecycle kết thúc |

Không phải ứng dụng nào cũng cần metric riêng cho mọi mốc. Nhưng phải xác định rõ điểm bắt đầu và kết thúc của từng timer/gauge, nếu không số liệu giữa các service sẽ không thể so sánh.

### 1.2. Phân biệt request in-flight và operation in-flight

- **Request in-flight:** request đã được nhận và chưa kết thúc ở tầng server.
- **Operation in-flight:** công việc thực tế đang chạy hoặc đang chờ completion, kể cả khi caller đã timeout.
- **Queued request/task:** đã được nhận nhưng chưa bắt đầu xử lý.
- **Orphan operation:** operation còn chạy nhưng không còn caller nào chờ kết quả.

Một request có thể tạo nhiều operation, ví dụ gọi song song catalog, inventory và payment. Một operation cũng có thể được nhiều caller cùng chờ nếu dùng shared cache/load. Vì vậy không nên giả định hai gauge request và operation luôn bằng nhau.

Ví dụ:

~~~text
HTTP request --------------------> 504 response / request ended
       |
       +---- DB query ------------------------------> still running
       |
       +---- HTTP call ------> cancellation requested ----> terminated
~~~

Khi request kết thúc ở 504, giảm request in-flight. DB operation chỉ được giảm operation in-flight khi query thực sự hoàn tất hoặc được abort an toàn. Khoảng thời gian còn lại là orphan work cần quan sát.

## 2. Định nghĩa metric trước khi triển khai

Metric cần có đơn vị, phạm vi và semantics rõ ràng:

- Counter chỉ tăng; dùng để đếm sự kiện tích lũy.
- Gauge tăng/giảm; dùng cho số lượng hiện tại như in-flight hoặc queue depth.
- Histogram ghi nhận phân phối thời gian/kích thước; dùng để tính percentile và SLO.
- Summary có thể cung cấp quantile tại process nhưng khó tổng hợp quantile giữa nhiều replica; ưu tiên histogram khi cần aggregate.

Không dùng một counter duy nhất để đại diện cho trạng thái hiện tại. Ví dụ app_requests_started_total tăng liên tục không cho biết hiện có bao nhiêu request đang chạy.

### 2.1. Bộ metric tối thiểu

| Metric gợi ý | Loại | Ý nghĩa |
|---|---|---|
| app_requests_offered_total | Counter | Request tới ingress |
| app_requests_admitted_total | Counter | Request được nhận vào xử lý |
| app_requests_in_flight | Gauge | Request đã nhận nhưng chưa terminal |
| app_requests_queued | Gauge | Request đang chờ xử lý |
| app_request_concurrency_limit | Gauge | Giới hạn concurrency áp dụng cùng scope với request in-flight |
| app_request_oldest_in_flight_seconds | Gauge | Tuổi của request in-flight lâu nhất |
| app_requests_started_total | Counter | Request bắt đầu thực thi |
| app_requests_terminal_total | Counter | Request kết thúc, phân loại outcome |
| app_requests_rejected_total | Counter | Request bị từ chối |
| app_request_duration_seconds | Histogram | Thời gian từ admission tới terminal |
| app_request_queue_wait_seconds | Histogram | Thời gian chờ trước khi bắt đầu |
| app_request_timeouts_total | Counter | Request kết thúc do timeout, chỉ tăng một lần/request |
| app_dependency_timeouts_total | Counter | Timeout của từng dependency attempt, phân loại phase |
| app_request_cancellations_requested_total | Counter | Số lần gửi yêu cầu cancellation |
| app_operations_in_flight | Gauge | Operation thực tế còn hoạt động |
| app_operations_running_after_timeout | Gauge | Operation vẫn chạy sau caller timeout |
| app_operations_without_waiters | Gauge | Operation vẫn chạy nhưng không còn caller chờ |
| app_operation_oldest_in_flight_seconds | Gauge | Tuổi của operation in-flight lâu nhất |
| app_operation_duration_seconds | Histogram | Lifetime thực tế của operation |
| app_cancellation_latency_seconds | Histogram | Từ cancellation request tới termination |

Đây là tên metric minh họa; có thể dùng naming convention hiện tại của hệ thống. Điều bắt buộc là định nghĩa và điểm cập nhật phải nhất quán.

### 2.2. Tính in-flight bằng lifecycle, không suy ra từ latency

Với request đã admitted:

\[
\text{in\_flight}=\text{admitted}-\text{terminal}
\]

Đây là quan hệ kiểm tra giữa counter, không phải cách triển khai gauge duy nhất. Gauge nên được tăng đúng một lần khi admission thành công và giảm đúng một lần khi request terminal.

Request bị reject trước admission không làm tăng request in-flight. Nếu hệ thống nhận request vào queue rồi mới reject do worker pool, phải định nghĩa admission boundary nhất quán: request đó đã được nhận ở lớp nào và rejection xảy ra ở lớp nào.

Với operation:

\[
\text{operations\_in\_flight}=
\text{operations\_started}-\text{operations\_terminated}
\]

Một operation timeout ở caller nhưng vẫn chạy phải còn trong operation in-flight. Đây là phép đối chiếu hữu ích để phát hiện counter bị giảm quá sớm hoặc thiếu terminal event.

Đặt mốc operation started tại lúc operation owner nhận trách nhiệm và bắt đầu dispatch/đợi resource theo contract đã chọn; terminal chỉ ghi khi operation hoàn tất hoặc abort an toàn. Nếu cần tách thời gian chờ pool khỏi thời gian query thực thi, dùng metric riêng cho pool wait và query duration.

## 3. Đo request đang xử lý

Gauge in-flight cho biết số request đang được giữ bởi server tại thời điểm scrape. Nên tách thêm:

- Request đang chờ admission hoặc queue.
- Request đang thực thi.
- Request đang chờ dependency/pool.
- Request đang chạy sau khi deadline caller đã hết.

Nếu chỉ có một gauge tổng, hệ thống khó biết bottleneck nằm ở queue, worker hay downstream.

### 3.1. Queue wait và service time

Tách latency:

\[
T_{request}=T_{queue}+T_{execution}+T_{response}
\]

Trong đó execution có thể gồm thời gian chờ pool, network, database và CPU processing. Đo riêng:

- Queue wait: từ admitted tới started.
- Pool wait: từ lúc xin resource tới lúc nhận được.
- Dependency latency: từ dispatch tới completion của dependency.
- Handler execution: thời gian handler thực thi.
- End-to-end duration: từ admission tới response terminal.

Nếu p95 request latency tăng nhưng execution time ổn định, queue wait có thể đang tăng. Nếu pool wait tăng, tăng worker có thể làm tình trạng tệ hơn vì nhiều task cùng chờ connection.

### 3.2. Đo tuổi request lâu nhất

Queue depth không nói được request cũ nhất đã chờ bao lâu. Một queue 20 task có thể bình thường nếu task mới, nhưng nguy hiểm nếu task đầu đã chờ 30 giây trong khi deadline chỉ 2 giây.

Có thể theo dõi:

- Tuổi item lâu nhất trong queue.
- Tuổi request in-flight lâu nhất.
- Số request vượt deadline nhưng chưa terminal.
- Số operation giữ resource quá thời gian dự kiến.

Không tạo metric label theo request ID. Nếu cần điều tra một request cụ thể, dùng trace/log có sampling và correlation ID.

## 4. Timeout phải được phân loại theo phase

Một timeout tổng hợp không cho biết tài nguyên nào đang nghẽn. Ghi nhận phase timeout:

| Phase | Điều đang chờ | Metric/correlation |
|---|---|---|
| Admission | Slot để nhận request | Admission wait/reject |
| Queue | Worker hoặc consumer | Queue wait, queue age |
| Connection pool | JDBC/HTTP connection | Pool pending, acquire timeout |
| DNS/connect | Phân giải/kết nối | Connect timeout |
| TLS | Handshake | TLS timeout |
| Read/write | I/O progress | Socket/client timeout |
| Database query | Statement execution | Query timeout, active session |
| Downstream response | Service khác | Dependency latency/timeout |
| Overall deadline | Toàn request | Deadline exceeded |

Mỗi timeout event nên có dependency hoặc phase label với tập giá trị hữu hạn. Tránh gắn raw exception message hoặc URL đầy đủ làm label.

Phân biệt timeout của một dependency attempt với timeout terminal của request. Một lần query timeout có thể được retry trong khi request vẫn còn deadline; sự kiện đó tăng dependency timeout, còn request timeout chỉ tăng nếu toàn request thực sự kết thúc vì timeout. Giữ semantics này để tỷ lệ request timeout không bị đếm nhiều lần.

### 4.1. Timeout không phải bằng chứng operation đã dừng

Caller timeout chỉ nói caller không còn chờ. Sau timeout:

1. Ghi timeout event và phase.
2. Gửi cancellation nếu policy yêu cầu.
3. Giữ operation in-flight cho tới khi có completion/termination.
4. Cleanup resource từ owner của operation.
5. Ghi cancellation latency và late completion nếu operation kết thúc muộn.

Nếu caller timeout ở 500 ms nhưng query kết thúc ở 4 giây, request duration và operation duration là hai số khác nhau. Khoảng 3,5 giây còn lại cần được phản ánh trong orphan work hoặc running-after-timeout metric.

## 5. Theo dõi cancellation request và cancellation thành công

Cancellation có ít nhất ba mốc:

- **Requested:** gửi tín hiệu dừng.
- **Acknowledged:** component nhận biết tín hiệu hoặc API báo cancel.
- **Terminated:** operation thực sự dừng và không còn dùng resource.

API Future.cancel(true) có thể làm future báo cancelled sau khi gửi interrupt; task vẫn có thể chạy nếu bỏ qua interrupt. CompletableFuture.orTimeout() hoàn tất future theo timeout nhưng không tự chứng minh supplier đã dừng. HTTP client cancel cũng không thể rollback side effect đã commit ở server.

Metric cần tách:

| Metric | Câu hỏi |
|---|---|
| Cancellation requested | Có bao nhiêu lần gửi yêu cầu hủy? |
| Cancellation acknowledged | Component có nhận tín hiệu không? |
| Cancellation terminated | Bao nhiêu operation thật sự dừng? |
| Cancellation latency | Mất bao lâu từ request tới termination? |
| Running after timeout | Bao nhiêu operation vẫn chạy sau caller timeout? |
| Late completion | Bao nhiêu operation hoàn tất sau khi caller đã rời đi? |

Không gọi cancelled_total là số operation đã dừng nếu metric chỉ đếm lời gọi cancel().

### 5.1. Cancellation cause

Ghi cause theo enum có cardinality thấp:

- Deadline exceeded.
- Client disconnected.
- Parent request cancelled.
- Application shutdown.
- Operator intervention.
- Superseded by newer work.

Cause giúp biết cancellation do SLA, người dùng rời đi hay shutdown. Không đưa nội dung exception tùy ý vào metric label.

### 5.2. Cancellation latency

Histogram cancellation latency cho biết operation có phản ứng nhanh với tín hiệu dừng không. P95/p99 cao có thể chỉ ra:

- Task không kiểm tra interrupt.
- Blocking I/O không có timeout hoặc abort handle.
- Driver không phản hồi cancel.
- Cleanup bị chặn bởi lock hoặc callback.
- Queue task đã cancel nhưng payload vẫn còn trong queue.

Nếu cancellation không thể kết thúc operation, hãy theo dõi tuổi orphan và resource đang bị giữ. Đừng giảm gauge operation chỉ vì cancellation API đã return.

Với shared operation, một caller timeout không có nghĩa operation đã thành orphan nếu caller khác vẫn đang chờ. Chỉ gửi cancellation theo policy khi không còn waiter hoặc khi owner quyết định hủy toàn bộ operation; metric without-waiters phản ánh đúng trường hợp không còn consumer.

## 6. Theo dõi rejection ở đúng lớp

Rejection có nghĩa hệ thống từ chối nhận thêm công việc vì policy hoặc capacity. Nó khác timeout và cancellation:

- Timeout: công việc đã được nhận hoặc caller đang chờ nhưng hết thời gian.
- Cancellation: yêu cầu dừng một công việc đã tồn tại.
- Rejection: không nhận công việc mới vào một lớp xử lý.

Các nguồn rejection thường gặp:

| Lớp | Nguyên nhân | Tài nguyên cần quan sát |
|---|---|---|
| Ingress/admission | Rate/concurrency cap | Offered, admitted, rejected |
| Executor | Queue đầy hoặc shutdown | Active workers, queue depth, rejection |
| Bulkhead | Hết permit | In-flight, available permits |
| Connection pool | Không còn connection/queue slot | Active, idle, pending, acquire timeout |
| Message consumer | Không còn downstream demand | Pause duration, lag, pending |
| Memory budget | Không reserve được byte credit | Retained bytes, buffer usage |
| File/socket limit | Hết descriptor hoặc socket capacity | Open FD, socket state, accept errors |

Ghi rejection_reason theo enum ổn định. Ví dụ executor_queue_full, bulkhead_full, pool_acquire_timeout, rate_limited, shutdown hoặc byte_budget_exhausted.

### 6.1. Rejection có thể xảy ra sau một admission thành công

Một HTTP request có thể đã được server nhận, nhưng khi handler submit task vào executor thì executor reject. Ở tầng ingress, request đã admitted; ở tầng executor, task bị reject. Cần ghi cả hai boundary:

- app_requests_admitted_total tăng.
- app_executor_tasks_rejected_total với reason queue_full tăng.
- Request terminal outcome có thể là overload/rejected.
- Không tăng operation in-flight nếu task chưa bắt đầu chạy.

Đừng cộng số request reject ở ingress với số task reject ở executor rồi gọi đó là tổng số request bị từ chối; một request có thể xuất hiện ở nhiều lớp.

## 7. Resource metrics phải đi cùng request metrics

Request metrics cho biết triệu chứng. Resource metrics giúp tìm nguyên nhân:

| Resource | Metric gợi ý | Dấu hiệu |
|---|---|---|
| Platform threads | Live/daemon/peak thread, runnable/blocked | Thread growth, lock contention |
| Virtual threads | Created/active, pinned/blocking behavior theo runtime | Nhiều task chờ hoặc pin carrier |
| Executor | Active, queue depth, completed, rejected | Worker saturation/backlog |
| JDBC pool | Active, idle, pending, acquire latency | Connection exhaustion |
| HTTP pool | Leased/available/pending, connect failures | Socket/connection saturation |
| Heap | Used, committed, max, GC pause | Retention hoặc allocation pressure |
| Direct/off-heap | Buffer count/capacity/used | Native memory growth |
| File descriptors | Open/max, failed open | FD exhaustion |
| Socket | Established, time-wait, accept backlog, errors | Network resource pressure |
| Queue/buffer | Item count, retained bytes, oldest age | Backlog và memory pressure |
| Container | CPU throttling, memory current/max, OOM events | Cgroup resource limit |

Khi timeout tăng, so sánh theo thời gian với pool pending, executor queue, thread states, CPU throttling và memory pressure. Một correlation đơn lẻ không chứng minh quan hệ nhân quả; kiểm tra theo phase và thử tái hiện trong load test.

## 8. Instrumentation tại các boundary

Instrument ở nơi trạng thái thực sự thay đổi:

1. HTTP server middleware: offered, admitted, request start và terminal.
2. Admission controller: accept/reject và lý do.
3. Queue/executor wrapper: enqueue, dequeue, start, reject, cancel-before-start.
4. Dependency client: attempt start, timeout, completion, cancellation.
5. Pool listener: acquire wait, acquired, release và timeout.
6. Operation owner: actual termination và resource cleanup.
7. Shutdown coordinator: drain, cancel, remaining work.

Không chỉ đo ở controller HTTP. Nếu chỉ có server filter, bạn không nhìn thấy executor task đã được nhận nhưng chưa chạy, hoặc query còn chạy sau khi request đã kết thúc.

### 8.1. Exactly-once terminal accounting

Mỗi lifecycle handle chỉ được kết thúc một lần dù callback có thể đến từ nhiều đường:

- Response hoàn tất.
- Timeout callback.
- Client disconnect.
- Async completion.
- Cancellation callback.
- Shutdown.

Dùng state transition nguyên tử hoặc một owner duy nhất. Terminal counter chỉ tăng và in-flight gauge chỉ giảm đúng một lần. Late callback phải nhận biết handle đã terminal.

### 8.2. Ví dụ tracker với Micrometer

Ví dụ sau minh họa metric cho request đã admitted. Route phải là route template, outcome là enum cố định. Đây là ví dụ đồng bộ; với request async, gọi finish tại callback terminal thực tế.

~~~java
final class RequestTracker {
    private final MeterRegistry registry;
    private final AtomicInteger inFlight = new AtomicInteger();

    RequestTracker(MeterRegistry registry) {
        this.registry = registry;
        Gauge.builder("app_requests_in_flight", inFlight, AtomicInteger::get)
                .register(registry);
    }

    RequestScope begin(String route) {
        inFlight.incrementAndGet();
        Counter.builder("app_requests_admitted_total")
                .tag("route", route)
                .register(registry)
                .increment();

        return new RequestScope(registry, inFlight, route);
    }
}

enum RequestOutcome {
    SUCCESS, ERROR, TIMEOUT, CANCELLED, OVERLOAD
}

final class RequestScope {
    private final MeterRegistry registry;
    private final AtomicInteger inFlight;
    private final String route;
    private final Timer.Sample sample;
    private final AtomicBoolean terminal = new AtomicBoolean();

    RequestScope(
            MeterRegistry registry,
            AtomicInteger inFlight,
            String route) {
        this.registry = registry;
        this.inFlight = inFlight;
        this.route = route;
        this.sample = Timer.start(registry);
    }

    void finish(RequestOutcome outcome) {
        if (!terminal.compareAndSet(false, true)) {
            return;
        }

        String outcomeTag = outcome.name().toLowerCase(Locale.ROOT);
        inFlight.decrementAndGet();
        sample.stop(Timer.builder("app_request_duration_seconds")
                .tag("route", route)
                .tag("outcome", outcomeTag)
                .register(registry));
        Counter.builder("app_requests_terminal_total")
                .tag("route", route)
                .tag("outcome", outcomeTag)
                .register(registry)
                .increment();
    }
}
~~~

Đây là skeleton minh họa; cần import các type Micrometer, Locale và Java concurrency tương ứng. route phải là giá trị template có tập hữu hạn, ví dụ /orders/{id}, không phải path chứa ID thật. outcome là enum để giữ cardinality ổn định.

Với async handler, không gọi finish khi method chỉ mới trả về một future. Gọi khi response/request lifecycle thật sự terminal. Tạo một operation scope riêng để đo công việc downstream nếu nó có thể sống lâu hơn request.

### 8.3. Đo operation riêng với request

Operation tracker có gauge riêng và terminal callback riêng. Ví dụ DB query:

~~~java
OperationScope operation = operationTracker.start("inventory-db-query");
try {
    Result result = executeQuery();
    operation.finish("success");
    return result;
} catch (Exception failure) {
    operation.finish("error");
    throw failure;
}
~~~

Trong ứng dụng thực, executeQuery() có thể trả về trước khi driver hoặc async operation kết thúc. Khi đó operation scope phải gắn với callback/handle xác nhận completion hoặc abort an toàn. Không đặt finish ở finally của caller nếu operation còn chạy ở background.

## 9. Trace request và operation xuyên qua async boundary

Metric cho biết xu hướng tổng hợp; trace giúp điều tra một request cụ thể. Một trace có thể gồm:

~~~text
HTTP server span
  |
  +-- admission event
  |
  +-- queue wait span
  |
  +-- handler span
       |
       +-- JDBC acquire span
       +-- DB query span
       +-- HTTP dependency span
  |
  +-- response completed
~~~

Các event hữu ích:

- request.admitted
- request.rejected
- request.queue.entered
- request.execution.started
- request.deadline.exceeded
- cancellation.requested
- cancellation.acknowledged
- operation.terminated
- resource.released
- request.response.completed

Nếu operation tiếp tục sau khi server span đã kết thúc, đừng giữ span cha mở vô hạn chỉ để biểu diễn orphan work. Có thể tạo span operation riêng và dùng span link/correlation context để nối quan hệ. Đặt giới hạn lifetime và sampling.

### 9.1. Thuộc tính trace

Thuộc tính có ích:

- Route template và method.
- Dependency/service name.
- Operation class.
- Queue name hoặc pool name.
- Timeout phase và cancellation cause.
- Rejection reason.
- Attempt number.
- Resource wait duration.

Không ghi token, credential, request body nhạy cảm hoặc PII không cần thiết. Không dùng raw request ID làm metric label; correlation ID trong log/trace cần có policy bảo vệ và retention phù hợp.

## 10. Cardinality và chi phí observability

Một metric với label request_id, user_id, raw URL hoặc exception message có thể tạo hàng triệu time series. Điều này tiêu memory của monitoring backend, tăng scrape/ingest cost và làm dashboard chậm.

Ưu tiên label có tập giá trị hữu hạn:

- service
- route theo template
- method
- dependency
- operation
- phase
- outcome
- rejection_reason
- cancellation_cause

Tránh label:

- Request/trace ID.
- User/customer/tenant ID không được giới hạn.
- Raw URL/path/query string.
- Exception message hoặc stack trace.
- SQL statement động.

Nếu cần tenant-level debugging, dùng logs/traces hoặc top-k aggregation có giới hạn thay vì tạo một series cho từng tenant.

### 10.1. Histogram buckets

Chọn bucket theo SLA và đặc điểm latency. Ví dụ request có deadline 1 giây có thể cần bucket dày quanh 100 ms, 250 ms, 500 ms, 750 ms và 1 giây, cùng một số bucket lớn hơn để nhìn late completion. Không chọn bucket quá nhiều khiến series tăng mạnh.

Dùng histogram cho queue wait, pool acquisition, request duration, operation duration và cancellation latency nếu các phân phối đó có giá trị vận hành. Không cần tạo histogram cho mọi method nhỏ.

## 11. Prometheus query mẫu

Các query dưới đây giả định metric names trong bài đã được export theo Prometheus naming convention. Cần điều chỉnh label và metric thực tế của hệ thống.

### 11.1. Tỷ lệ timeout trên request được offer

~~~promql
sum(rate(app_request_timeouts_total[5m]))
/
clamp_min(sum(rate(app_requests_offered_total[5m])), 0.001)
~~~

Query này đo timeout trên traffic đi vào ingress, gồm cả timeout xảy ra trước khi handler bắt đầu. Nếu chỉ muốn đo timeout trong execution, lọc phase tương ứng và dùng started làm denominator. Giữ cùng scope service/route/dependency ở tử số và mẫu số.

### 11.2. Tỷ lệ rejection trên request được offer

~~~promql
sum(rate(app_requests_rejected_total[5m]))
/
clamp_min(sum(rate(app_requests_offered_total[5m])), 0.001)
~~~

Query này chỉ có ý nghĩa nếu counter được giới hạn ở ingress rejection. Nếu metric ghi nhận rejection tại nhiều lớp, thêm label boundary và lọc ingress, hoặc dùng counter riêng cho từng boundary để không cộng trùng một logical request.

### 11.3. P95 request duration theo route

~~~promql
histogram_quantile(
  0.95,
  sum by (le, route) (
    rate(app_request_duration_seconds_bucket[5m])
  )
)
~~~

### 11.4. Mức sử dụng concurrency

~~~promql
app_requests_in_flight
/
clamp_min(app_request_concurrency_limit, 1)
~~~

Giới hạn phải cùng scope với gauge in-flight. Nếu limit khác nhau theo replica hoặc route, aggregate theo đúng dimension trước khi chia.

### 11.5. Queue wait p95

~~~promql
histogram_quantile(
  0.95,
  sum by (le, queue) (
    rate(app_request_queue_wait_seconds_bucket[5m])
  )
)
~~~

### 11.6. Operation vẫn chạy sau timeout

~~~promql
sum by (dependency) (app_operations_running_after_timeout)
~~~

Metric trên đếm operation còn chạy sau khi caller gốc timeout; shared operation vẫn có thể có caller khác. Dùng app_operations_without_waiters để đếm orphan thực sự, rồi theo dõi cả số lượng và tuổi lớn nhất. Một gauge lớn nhưng giảm nhanh có ý nghĩa khác với vài operation tồn tại hàng phút và giữ connection.

## 12. Thiết kế alert theo triệu chứng và tác động

Alert tốt trả lời ba câu hỏi:

1. Người dùng hoặc workload đang bị ảnh hưởng gì?
2. Tài nguyên nào đang cạn hoặc bị giữ?
3. Người trực cần kiểm tra bước nào đầu tiên?

Không alert chỉ vì một counter tích lũy lớn. Dùng rate, ratio, histogram percentile, duration và mức sử dụng so với capacity.

### 12.1. Các alert hữu ích

| Alert | Điều kiện gợi ý | Hướng điều tra |
|---|---|---|
| Request timeout elevated | Timeout ratio vượt SLO trong cửa sổ liên tục | Timeout phase, dependency latency |
| Request rejection elevated | Rejection ratio tăng trên traffic đủ lớn | Admission, executor, bulkhead, pool |
| Concurrency saturation | In-flight gần limit kéo dài và queue age tăng | Worker, downstream, admission cap |
| Queue delay elevated | Queue wait p95 vượt ngân sách | Executor capacity và consumer rate |
| Cancellation not terminating | Operation sau timeout tồn tại quá lâu | Interrupt/abort support, driver/client |
| Pool acquisition pressure | Pending borrower và acquire latency tăng | Pool sizing, query duration, leaks |
| Orphan work accumulation | Operation without-waiters tăng và không drain | Cancellation propagation, late I/O |
| FD/socket pressure | Open descriptors gần limit hoặc accept errors | Close lifecycle, connection churn |

Các ngưỡng cần lấy từ SLO, capacity test và baseline của service. Ví dụ 90% concurrency trong 5 phút chỉ là tín hiệu tham khảo; cần ghép với queue age, rejection hoặc latency để tránh cảnh báo khi hệ thống đang sử dụng capacity cao nhưng vẫn khỏe.

### 12.2. Alert theo SLO burn rate

Nếu request latency/availability có SLO, dùng error budget burn rate để phát hiện vi phạm có ý nghĩa thay vì một threshold timeout tùy ý. Có thể dùng cửa sổ ngắn để phát hiện sự cố nhanh và cửa sổ dài để tránh alert do burst ngắn.

Alert cần có traffic floor: khi chỉ có một request trong cửa sổ, một timeout tạo tỷ lệ 100% nhưng không nhất thiết là sự cố diện rộng. Kết hợp số lượng tuyệt đối với tỷ lệ và duration.

### 12.3. Warning và critical

- **Warning:** queue age hoặc pool wait tăng, capacity headroom giảm, cancellation latency xấu dần.
- **Critical:** user-facing timeout/rejection vượt SLO, cgroup OOM event, pool/executor cạn kéo dài hoặc orphan work tích lũy và giữ resource.

Mỗi alert nên có owner, runbook, dashboard liên quan và điều kiện resolve. Không gửi page cho từng timeout đơn lẻ nếu retry/circuit breaker đã xử lý trong ngưỡng SLO.

## 13. Dashboard theo tầng

Một dashboard vận hành nên có các hàng:

1. **Traffic:** offered, admitted, started, completed, rejected.
2. **Request state:** in-flight, queued, running, oldest age.
3. **Latency:** queue wait, pool wait, handler, dependency và end-to-end p50/p95/p99.
4. **Timeout/cancellation:** timeout theo phase, cancellation requested/terminated, cancellation latency, orphan work.
5. **Rejection:** theo ingress, executor, bulkhead, pool và byte budget.
6. **Resources:** threads, executor queue, connection pool, file descriptors, sockets, heap, direct memory.
7. **Container:** CPU throttling, memory current/max, PSI và OOM events.
8. **Dependencies:** latency, error rate, concurrency và circuit state.

Đặt cùng time range và cùng deployment/replica filters. Hiển thị limit bên cạnh current usage; gauge 80 threads khó diễn giải nếu không biết pool limit là 100 hay 1.000.

## 14. Phân tích một số mẫu sự cố

### 14.1. In-flight tăng, queue wait tăng, CPU thấp

Khả năng:

- Worker đang block chờ I/O.
- Connection pool hết slot.
- Dependency chậm.
- Lock contention hoặc semaphore wait.

Kiểm tra pool pending, thread dump, blocked/waiting thread và downstream latency. Tăng worker có thể chỉ làm nhiều thread chờ cùng một resource.

### 14.2. In-flight thấp nhưng rejection cao

Khả năng:

- Admission limit thấp hơn traffic bình thường.
- Executor queue quá nhỏ hoặc bị shutdown.
- Bulkhead permit không được release.
- Rejection ở tầng downstream trước khi request được ghi vào gauge.

Kiểm tra boundary và định nghĩa in-flight; rejection có thể xảy ra trước khi request được admitted.

### 14.3. Timeout tăng nhưng operation in-flight không giảm

Đây là dấu hiệu caller timeout trong khi work còn chạy. Kiểm tra:

- Future.cancel(true) có thực sự làm task dừng không.
- Driver/client có cancellation handle không.
- Socket/query timeout có được áp dụng ở dependency không.
- Operation có giữ JDBC connection, buffer hoặc permit không.
- Retry có tạo attempt mới trước khi attempt cũ kết thúc không.

Không tăng concurrency limit khi orphan work đang tích lũy; việc đó có thể làm tổng tài nguyên bị giữ tăng thêm.

### 14.4. Cancellation requested tăng nhưng terminated không tăng

Có thể task bỏ qua interrupt, I/O không interruptible hoặc cleanup đang bị block. Xem cancellation latency histogram, thread dump, operation age và resource owner. Thêm alert khi operation vượt grace period thay vì chỉ đếm lời gọi cancel.

### 14.5. Rejection tăng cùng pool pending và timeout

Downstream capacity có thể là bottleneck. Xem connection active/idle/pending, query duration và pool acquisition timeout. Kiểm tra leak hoặc transaction giữ connection lâu. Nếu pool đã đạt capacity backend, tăng max pool có thể làm database quá tải hơn.

## 15. Quy trình điều tra từ alert tới nguyên nhân

1. Xác định route, dependency, replica và khoảng thời gian bị ảnh hưởng.
2. So sánh offered, admitted, started, terminal và rejected.
3. Kiểm tra request in-flight, operation in-flight và queue age.
4. Phân loại timeout theo phase.
5. Đối chiếu cancellation requested với actual termination.
6. Kiểm tra orphan operation có giữ resource sau caller timeout không.
7. Xem executor active/queue/rejected và thread states.
8. Xem connection pool active/idle/pending/acquire latency.
9. Kiểm tra heap, direct memory, FD/socket và cgroup CPU/memory pressure.
10. Đọc trace/log cho một số request đại diện; giữ cardinality thấp trong metric.
11. Xác định bottleneck và áp dụng admission/load shedding nếu cần.
12. Sửa timeout propagation, cancellation, pool usage hoặc capacity theo nguyên nhân.
13. Chạy lại load test và xác nhận gauge drain, rejection/timeout giảm và resource trở về baseline.

Không bắt đầu bằng cách tăng mọi pool/worker. Trước hết xác định request đang chờ ở đâu và resource nào thực sự là giới hạn.

## 16. Load test và fault injection

Kiểm thử tối thiểu:

1. Traffic bình thường với request duration khác nhau.
2. Burst vượt admission limit.
3. Executor queue đầy và task bị reject.
4. Connection pool hết slot và acquire timeout.
5. Dependency chậm nhưng không lỗi.
6. Caller timeout trong khi operation tiếp tục chạy.
7. Cancellation được xử lý nhanh và cancellation bị bỏ qua.
8. Client disconnect trong synchronous và asynchronous handler.
9. Completion callback tới sau timeout callback.
10. Shutdown khi queue còn task và I/O còn pending.
11. Retry tạo overlap với attempt cũ.
12. File descriptor, socket hoặc direct buffer gần giới hạn.
13. CPU throttling hoặc memory pressure trong container.
14. Một replica lỗi trong khi các replica khác khỏe.

Xác minh:

- Mỗi request admitted chỉ có một terminal transition.
- Mỗi operation started chỉ có một termination transition.
- Request in-flight về baseline sau khi request kết thúc.
- Operation in-flight chỉ giảm sau completion/abort thực tế.
- Rejection không bị tính trùng giữa các tầng.
- Cancellation latency và orphan age nằm trong giới hạn thiết kế.
- Queue, pool pending, FD và memory không tăng vô hạn.
- Alert kích hoạt đúng khi có tác động và tự resolve sau phục hồi.

## 17. Những sai lầm thường gặp

1. **Chỉ đếm request thành công:** bỏ qua request đang chờ, timeout và reject.
2. **Dùng một gauge cho request và operation:** che khuất orphan work sau caller timeout.
3. **Giảm in-flight ngay khi gọi cancel:** cancellation request không phải termination.
4. **Coi timeout là cancellation:** caller hết thời gian chờ nhưng resource có thể vẫn bị giữ.
5. **Coi Future.isDone() luôn là worker đã dừng:** future có thể đã cancelled trong khi task vẫn chạy.
6. **Cộng rejection ở nhiều tầng:** một logical request có thể bị ghi ở ingress và executor.
7. **Không đo queue age:** queue nhỏ vẫn có thể chứa task đã quá deadline.
8. **Chỉ đo latency trung bình:** tail latency và pool wait có thể bị che khuất.
9. **Dùng request ID làm metric label:** cardinality tăng không kiểm soát.
10. **Dùng exception message làm label:** series bùng nổ và có thể lộ dữ liệu.
11. **Alert trên counter tuyệt đối:** counter tăng theo thời gian ngay cả khi service khỏe.
12. **Alert chỉ theo CPU:** thread có thể bị block ở pool/network khi CPU thấp.
13. **Tăng worker khi pool đã cạn:** tạo thêm waiter và tăng memory/thread pressure.
14. **Không tách timeout phase:** khó tìm resource đang chờ.
15. **Không theo dõi late completion:** operation mồ côi tiêu thụ tài nguyên sau khi caller rời đi.
16. **Không gắn runbook cho alert:** người trực thấy triệu chứng nhưng không biết kiểm tra gì.

## 18. Checklist request observability

- Định nghĩa rõ offered, admitted, queued, started và terminal.
- Có gauge riêng cho request in-flight và operation in-flight.
- Đo queue wait, pool wait, execution và end-to-end duration.
- Đo tuổi request/operation lâu nhất.
- Timeout được phân loại theo phase và dependency.
- Cancellation requested, acknowledged và terminated được tách riêng.
- Có cancellation latency và running-after-timeout/orphan metric.
- Rejection có reason và boundary rõ.
- Mỗi lifecycle chỉ có một terminal transition.
- Resource metrics đi cùng request metrics: thread, executor, pool, FD, socket, heap, direct memory và cgroup.
- Trace có event tại admission, queue, timeout, cancellation, termination và resource release.
- Metric labels có cardinality thấp, không chứa request/user ID hoặc raw URL.
- Histogram buckets phản ánh SLA và latency thực tế.
- Alert dùng rate/ratio/percentile/duration cùng traffic floor.
- Dashboard hiển thị current usage cùng configured limit.
- Load/fault test bao gồm timeout, cancellation race, rejection và late completion.
- Runbook chỉ rõ hành động điều tra theo từng loại alert.

Theo dõi request đang xử lý chỉ có ý nghĩa khi trạng thái request và operation được đo riêng. Khi instrument đúng admission, queue, execution, timeout, cancellation thực tế và rejection; liên kết chúng với thread, pool, socket, buffer và container metrics; đội vận hành có thể tìm đúng resource đang bị giữ, phát hiện orphan work sớm và đặt alert dựa trên tác động thay vì chỉ nhìn số request hoặc CPU.
