# Phân tích chuỗi chờ giữa request, executor và connection pool

## 1. Vì sao phải phân tích cả chuỗi chờ?

Một request thường đi qua nhiều hàng chờ trước khi trả response. Nó có thể chờ server worker, chờ executor nhận task, chờ một worker rảnh, chờ connection từ pool, rồi chờ database hoặc dịch vụ downstream hoàn tất. Mỗi thành phần riêng lẻ có thể trông vẫn hoạt động, nhưng thời gian chờ cộng dồn làm request giữ thread, context, socket và buffer lâu hơn dự kiến.

Một chuỗi điển hình:

    Client
      |
      v
    Server admission / request queue
      |
      v
    Request handler
      |
      | submit task
      v
    Executor queue
      |
      | worker starts
      v
    Application task
      |
      | acquire connection
      v
    Connection pool waiters
      |
      | connection granted
      v
    Database execution
      |
      | release connection
      v
    Task completion -> response

Điều tra chỉ nhìn database latency có thể bỏ sót executor queue; chỉ nhìn executor active count có thể bỏ sót worker đang đứng chờ connection; chỉ nhìn connection pool active count có thể bỏ sót request đã chờ rất lâu trước khi tới pool.

Trong module RUNTIME_RESOURCE_MANAGEMENT, mục tiêu là tìm đúng ranh giới giữ tài nguyên, xác định request đang chờ ai và vì sao, rồi khôi phục throughput mà không làm cạn thêm thread, heap, socket hoặc connection pool.

## 2. Phân biệt các loại thời gian

Một request có thể có các khoảng thời gian sau:

- Admission wait: chờ được hệ thống nhận vào.
- Server queue wait: chờ request worker hoặc event loop xử lý.
- Executor queue wait: từ lúc submit task tới lúc worker bắt đầu.
- Connection acquisition wait: từ lúc yêu cầu connection tới lúc pool cấp connection.
- Database service time: thời gian query/transaction thực sự chạy.
- Connection hold time: từ lúc connection được cấp tới lúc trả về pool.
- Application processing time: thời gian task chạy, bao gồm CPU và các dependency khác.
- Response/write time: thời gian tạo và gửi response.
- End-to-end latency: từ lúc request bắt đầu tới khi caller nhận kết quả.

Với các bước tuần tự, end-to-end latency gần bằng tổng các khoảng thời gian cộng overhead. Với các nhánh chạy song song, tổng latency phụ thuộc critical path; không cộng tất cả span song song như thể chúng nối tiếp nhau.

Không gọi tất cả các khoảng trên là "request time". Nếu metric không có boundary rõ, dashboard khó chỉ ra request đang chờ executor, connection pool hay database.

## 3. Ghi timestamp tại từng boundary

Để phân tích chuỗi chờ, cần ghi timestamp có ý nghĩa tại các điểm chuyển trạng thái. Ví dụ:

| Mốc | Sự kiện | Dùng để tính |
|---|---|---|
| t0 | Request được server nhận | Điểm bắt đầu |
| t1 | Handler bắt đầu | Server queue wait = t1 - t0 |
| t2 | Task được submit vào executor | Executor enqueue |
| t3 | Worker bắt đầu task | Executor queue wait = t3 - t2 |
| t4 | Bắt đầu yêu cầu connection | Pool acquire start |
| t5 | Connection được cấp | Pool acquisition wait = t5 - t4 |
| t6 | Query bắt đầu/kết thúc | Database service time |
| t7 | Connection được trả về pool | Connection hold time = t7 - t5 |
| t8 | Task hoàn tất | Executor task duration = t8 - t3 |
| t9 | Response hoàn tất | End-to-end latency = t9 - t0 |

Các mốc cần được ghi ở đúng nơi sự kiện thực sự xảy ra. Không dùng thời điểm submit làm thời điểm worker start; không dùng thời điểm connection được yêu cầu làm thời điểm query bắt đầu.

Trong cùng process, dùng monotonic clock như System.nanoTime() để tính duration. Với trace xuyên service, dùng timestamp UTC đồng bộ và chấp nhận sai lệch clock nhỏ; duration local vẫn nên đo bằng monotonic clock.

## 4. Trace phải nối được request, task và connection acquisition

Một distributed trace hữu ích nên có span hoặc event cho:
- HTTP/server request.
- Executor submit và worker start.
- Connection pool acquire.
- Database query/transaction.
- Downstream HTTP call.
- Response completion.

Propagate trace context khi submit task. Nếu worker tạo span mới mà không giữ parent context, trace sẽ bị đứt tại executor và không thể nối thời gian chờ với request gốc.

Ghi các thuộc tính có cardinality kiểm soát:
- Executor name.
- Pool name.
- Database/route.
- Operation class.
- Tenant tier hoặc workload class nếu cần.

Không dùng request ID, SQL đầy đủ, raw URL có tham số hoặc user ID làm metric label. Các định danh riêng lẻ phù hợp hơn trong trace/log có access control và sampling.

### 4.1. Ghi cả queue wait và execution span

Một span task đơn lẻ từ submit tới finish có thể cho biết tổng duration nhưng chưa phân biệt queue wait với processing. Ghi enqueue timestamp và start event riêng; khi task bắt đầu, phát event chứa wait duration.

Tương tự, connection acquire span phải tách khỏi query span. Nếu pool acquire chiếm 800 ms còn query chỉ chạy 20 ms, vấn đề nằm ở pool capacity hoặc connection hold, không phải database execution time.

## 5. Wait-for chain và resource ownership

Một wait-for chain mô tả thread/task đang chờ tài nguyên nào và ai đang giữ tài nguyên đó.

Ví dụ:
- Request thread R1 đang chờ Future do executor E xử lý.
- Worker E1 đang chờ connection từ pool P.
- Connection P1 đang được transaction T1 giữ.
- T1 đang chờ lock hoặc query trên database.

Request R1 không trực tiếp chờ database, nhưng latency của nó phụ thuộc toàn bộ chuỗi E1 -> P -> T1 -> DB.

Khi điều tra, vẽ quan hệ:
1. Ai đang chờ?
2. Đang chờ resource/permit/queue nào?
3. Ai đang giữ resource đó?
4. Điều gì khiến owner chưa release?
5. Có vòng chờ hay chỉ là bottleneck một chiều?

Không chỉ hỏi "thread đang WAITING ở đâu". Cần nối stack trace với task ID/trace ID, executor và connection lease nếu hệ thống có thể instrument.

## 6. Executor queue và worker saturation

Executor có hai nhóm trạng thái quan trọng:
- Queued: task đã được nhận nhưng chưa có worker chạy.
- Active/running: worker đang thực thi task.

Các metric cơ bản:
- Queue depth/capacity/utilization.
- Oldest task age.
- Queue wait p50/p95/p99.
- Active threads và maximum pool size.
- Started/completed/failed/cancelled/rejected rate.
- Task processing duration.
- Executor lifecycle state.

Nếu queue tăng và active count chạm max, executor có thể bão hòa. Nhưng cần xác định worker đang dùng CPU, chờ lock, chờ connection hay chờ remote I/O.

### 6.1. Active thread cao không đồng nghĩa CPU cao

Worker có thể được tính active trong khi đang block ở getConnection(), socket read hoặc lock. CPU usage thấp cùng active count cao thường gợi ý worker đang chờ I/O/resource, nhưng phải xác minh bằng thread dump và trace.

Nếu CPU cao và processing duration tăng, bottleneck có thể là computation, serialization, GC hoặc contention. Nếu CPU thấp, pool wait cao và thread ở WAITING/TIMED_WAITING, tập trung vào dependency/resource wait.

### 6.2. Queue depth thấp không loại trừ nghẽn

Nếu mọi worker đã nhận task và đang chờ connection, queue depth có thể thấp hoặc bằng 0 trong khi request latency rất cao. Active worker và pool pending acquisition sẽ cho thấy phần chờ đã chuyển từ executor queue sang connection pool.

## 7. Connection pool: active, idle và pending

Một connection pool thường có:
- Active connections: connection đang được borrower sử dụng.
- Idle connections: connection sẵn sàng cho borrower.
- Pending/waiting borrowers: task đang chờ connection.
- Maximum pool size: giới hạn connection đồng thời.
- Acquisition timeout: thời gian tối đa chờ cấp connection.
- Connection usage/hold duration: thời gian borrower giữ connection.
- Connection creation/validation/close rate.

Khi active chạm max và pending tăng, request đang xếp hàng ở pool. Nếu active thấp nhưng pending vẫn tăng, kiểm tra connection creation, pool suspension, validation, leak hoặc metric không cùng scope.

Không suy ra database đang quá tải chỉ vì pool active bằng max. Có thể ứng dụng giữ connection quá lâu, mở transaction quá rộng hoặc không trả connection đúng lifecycle.

## 8. Connection hold time khác query duration

Connection hold time là thời gian từ lúc pool cấp connection tới lúc ứng dụng trả connection. Nó có thể bao gồm:
- Bắt đầu transaction.
- Nhiều query liên tiếp.
- Chờ lock.
- Gọi service khác trong khi transaction vẫn mở.
- Xử lý dữ liệu trong application.
- Commit/rollback.
- Chờ network hoặc cursor/result set.

Query duration chỉ đo thời gian database thực thi một query. Một transaction giữ connection 3 giây nhưng mỗi query chỉ mất 20 ms vẫn có thể làm pool cạn nếu concurrency đủ cao.

Đo acquisition wait, hold duration và query duration riêng. Nếu hold time lớn hơn nhiều so với tổng query time, xem application có giữ connection trong lúc làm việc không cần DB hay không.

### 8.1. Transaction quá rộng

Một anti-pattern là mở transaction, đọc dữ liệu, gọi HTTP service mất 2 giây, xử lý CPU rồi mới commit. Trong toàn bộ thời gian đó connection có thể vẫn bị giữ.

Giữ transaction quanh phần DB atomicity cần thiết. Không gọi remote service hoặc chờ user trong transaction nếu không có lý do rõ. Nếu workflow cần nhiều hệ thống, cân nhắc outbox/saga thay vì giữ connection trong suốt workflow.

## 9. Chuỗi chờ phổ biến: executor worker chờ connection

Giả sử:
- Executor có 40 worker.
- Connection pool có tối đa 12 connection.
- 40 task cùng bắt đầu và tất cả cần database.
- 12 task lấy được connection; 28 task còn lại block khi acquire.

Lúc này executor active count có thể là 40, nhưng chỉ 12 task có thể sử dụng connection. 28 worker bị giữ chỉ để chờ pool. Request mới tiếp tục vào executor queue; latency tăng và thread budget bị tiêu thụ.

Tăng executor lên 100 worker không tăng DB capacity. Nó có thể làm thêm 88 worker chờ connection và tăng stack/context memory.

Một lựa chọn là giới hạn concurrency của DB task gần với connection budget, hoặc tách executor/bulkhead cho workload DB và workload không cần DB. Capacity phải tính theo toàn bộ replica, không chỉ một process.

## 10. Chuỗi chờ phổ biến: request thread chờ Future

Một lỗi khác:

    void handle(Request request) {
        Future<Result> future = executor.submit(
            () -> repository.load(request.id())
        );
        Result result = future.get();
        writeResponse(result);
    }

Nếu request handler và executor dùng cùng pool, hoặc request worker pool bị giữ bởi các lời gọi chờ Future, hệ thống có thể rơi vào thread starvation.

Ví dụ 20 request thread đều submit child task rồi block trên get(). Nếu child task cũng cần chính 20 thread đó để chạy, không còn worker rảnh để thực thi child task. Request thread chờ Future; Future chờ worker; worker không còn.

Dùng composition bất đồng bộ, callback hoặc pool riêng với bounded concurrency. Không block event loop hoặc request worker chỉ để chờ task mà chính hệ thống cần worker khác thực thi.

## 11. Chuỗi chờ phổ biến: connection bị giữ bởi task không còn hữu ích

Một request có thể timeout ở caller nhưng worker vẫn tiếp tục query hoặc giữ transaction. Caller đã trả lỗi nhưng connection vẫn active. Retry mới tới, lấy thêm connection và tạo thêm load.

Timeout ở Future.get() chỉ giới hạn thời gian caller chờ Future; nó không nhất thiết dừng task. Cần timeout tại JDBC/driver/query, cancellation semantics phù hợp và cleanup khi operation thực sự kết thúc.

Không trả connection về pool trong khi query hoặc transaction còn sử dụng nó. Nếu cancellation không dừng được operation, ghi nhận trạng thái in-flight và cho phép nó kết thúc an toàn hoặc invalidate connection theo driver contract.

## 12. Nhận diện deadlock, starvation và saturation

Ba hiện tượng cần phân biệt:

- **Saturation:** tài nguyên đạt giới hạn và tất cả slot đang bận. Có thể hồi phục khi workload giảm hoặc capacity tăng hợp lý.
- **Starvation:** một task/class không được cấp slot vì task khác liên tục chiếm tài nguyên hoặc scheduling policy không công bằng.
- **Deadlock:** có vòng chờ mà mỗi bên giữ resource cần cho bên khác; không bên nào tự tiến triển.

Ví dụ deadlock tài nguyên:
- Task A giữ connection rồi chờ Future B.
- Task B cần connection từ cùng pool nhưng pool đã hết.
- Task A không release connection cho tới khi Future B hoàn tất.

Đây là vòng chờ: A giữ connection -> chờ B -> B chờ connection. Tăng timeout chỉ làm incident kéo dài; cần đổi thứ tự acquire/release hoặc loại bỏ dependency cycle.

### 12.1. Dùng wait-for graph

Biểu diễn node là thread/task và resource; cạnh A -> R nghĩa A chờ resource R, cạnh R -> B nghĩa B đang giữ resource. Nếu graph có cycle (resource cycle), điều tra deadlock. Nếu không có cycle nhưng nhiều node cùng chờ một resource, có thể là bottleneck/saturation.

## 13. Thread dump và pool diagnostics

Khi sự cố đang diễn ra, lấy thread dump trước khi restart nếu có thể. Tìm:
- Thread trong WAITING/TIMED_WAITING ở connection pool acquire.
- Thread trong socket read hoặc JDBC driver.
- Thread chờ lock (BLOCKED) và owner lock.
- Worker chạy lâu trong cùng method.
- Request thread chờ Future.get()/join().
- Nhiều thread có stack trace giống nhau.

Lấy nhiều dump cách nhau vài giây. Một snapshot không cho biết thread đang tiến triển hay đứng yên. Nếu stack giống nhau qua nhiều dump và task age tăng, khả năng stuck/blocking cao hơn.

Đối chiếu thread name với executor, trace ID hoặc task context. Không dựa duy nhất vào thread state vì một số pool chờ có thể hiển thị WAITING bình thường khi idle.

## 14. Phân tích metric theo tổ hợp

| Quan sát | Diễn giải khả dĩ | Kiểm tra tiếp |
|---|---|---|
| Executor queue tăng, active=max, pool pending=0 | Executor/CPU workload là bottleneck | Task duration, CPU, lock, queue wait |
| Executor active=max, pool pending tăng, DB active=max | Worker đang chờ connection | Hold time, query time, DB capacity |
| Pool active=max, pending tăng, query time thấp | Connection bị giữ ngoài query hoặc transaction rộng | Hold duration, transaction scope |
| Pool active=max, query time cao | Database chậm hoặc query/lock contention | DB wait events, query plan, locks |
| Executor queue thấp, pool pending cao | Nghẽn nằm sau worker start | Acquire wait và active worker stack |
| Request latency cao, executor/pool wait thấp | Bottleneck ở server admission, CPU hoặc downstream khác | Trace critical path, event-loop lag |
| Request timeout nhưng active connection không giảm | Operation tiếp tục sau caller timeout hoặc leak | Cancellation, query timeout, lease tracking |
| Rejection tăng cùng queue full | Admission boundary đã chạm capacity | Producer rate, worker throughput |
| DB pool pending cao nhưng DB CPU thấp | Connection bị giữ, pool misconfigured hoặc lock/wait bên ngoài DB | Hold time, thread dump, transaction |
| Nhiều replica cùng pool saturation | Fleet demand vượt DB connection budget | Tổng pool max, replica count |

Không chẩn đoán chỉ bằng một metric. Cần cùng cửa sổ thời gian, cùng executor/pool identity và cùng request trace.

## 15. Timeout và deadline phải theo toàn chuỗi

Request có một deadline end-to-end. Các tầng con phải dùng phần thời gian còn lại:
- Server admission/queue wait.
- Executor queue wait.
- Connection acquisition.
- Database statement/query.
- Remote HTTP call.
- Serialization và response write.

Ví dụ request có 1.5 giây còn lại khi worker bắt đầu. Không nên chờ connection 2 giây rồi mới query. Pool acquisition timeout phải ngắn hơn remaining deadline; query timeout phải dành thời gian cho commit/cleanup và response.

Timeout không tự động giải phóng resource. Xác nhận Future cancellation, JDBC statement timeout, socket timeout và pool return thực tế.

### 15.1. Timeout theo từng tầng

Đặt timeout riêng để chẩn đoán:
- Executor queue deadline: task quá hạn trước start thì bỏ hoặc trả kết quả expired.
- Connection acquisition timeout: không chờ pool vô hạn.
- Query timeout: giới hạn database operation.
- Transaction timeout: giới hạn toàn transaction.
- Socket/read timeout: giới hạn remote I/O.
- End-to-end deadline: giới hạn toàn request.

Các timeout phải nhất quán. Timeout tầng con dài hơn deadline cha tạo công việc không còn hữu ích nhưng vẫn giữ tài nguyên.

### 15.2. Không retry khi task đã hết deadline

Nếu request đã hết deadline, retry query hoặc submit lại task có thể tăng backlog nhưng không tạo giá trị cho caller. Chỉ tiếp tục nếu operation được chuyển thành durable background workflow với contract riêng và idempotency phù hợp.

## 16. Little's Law và capacity của từng hàng chờ

Little's Law cho một boundary ổn định:

    L = lambda × W

Trong đó:
- L là số item trung bình trong boundary.
- lambda là throughput qua boundary.
- W là thời gian trung bình item ở trong boundary.

Áp dụng riêng:
- Executor queue depth trung bình = worker start throughput × queue wait trung bình.
- Pool pending borrowers trung bình = connection grant throughput × acquisition wait trung bình.
- Active DB operations trung bình = completion throughput × DB service time trung bình, nếu boundary được định nghĩa tương ứng.

Không dùng pool active count chia cho request arrival rate nếu hai metric thuộc boundary khác nhau.

### 16.1. Ví dụ connection pool

Nếu pool cấp 80 connection/giây và acquisition wait trung bình 0.1 giây, pending borrower trung bình gần 8 theo mô hình ổn định. Nếu wait tăng lên 1 giây mà throughput không đổi, pending trung bình gần 80.

Đây là trung bình trong trạng thái ổn định, không phải max waiter hoặc p95. Khi hệ thống đang backlog tăng, cần dùng rate và wait theo cửa sổ thận trọng.

### 16.2. Utilization gần 100% làm wait tăng mạnh

Khi worker hoặc connection pool hoạt động gần toàn bộ capacity, một burst nhỏ hoặc service time biến động có thể làm wait tăng nhanh. Không thiết kế pool luôn chạy 100% utilization trong mọi thời điểm.

Cần headroom cho burst, query chậm, GC pause, deployment và connection churn. Pool quá lớn cũng có thể làm database quá tải; headroom không có nghĩa tăng vô hạn.

## 17. Sizing executor và connection pool cùng nhau

Không sizing từng pool độc lập. Cần xét:
- Số replica.
- Max worker mỗi executor.
- Tỷ lệ task cần database.
- Connection hold time.
- DB max connections dành cho ứng dụng.
- Connection dành cho migration, admin, monitoring và service khác.
- CPU/IO capacity database.
- Queue capacity và deadline.
- Peak arrival rate và retry.

Ví dụ database cấp 300 connection cho ứng dụng. Có 10 replica, mỗi replica đặt pool max 50 thì tổng lý thuyết là 500, vượt budget 300 trước cả khi tính client khác. Pool max per replica phải được phân bổ theo fleet budget.

Nếu executor DB có 100 worker mỗi replica nhưng pool chỉ 20 connection, phần lớn worker có thể chỉ chờ pool. Giới hạn DB task concurrency phù hợp với pool và DB throughput.

### 17.1. Connection pool không phải càng lớn càng tốt

Tăng connection có thể tăng concurrent query và contention trên database. Khi DB CPU, lock hoặc I/O đã bão hòa, thêm connection thường làm latency tệ hơn.

Chọn pool size bằng load test và đo throughput/latency tại DB. Xác định điểm throughput không còn tăng nhưng wait/CPU/lock tăng; đó là tín hiệu capacity boundary.

## 18. Đọc connection hold time và tìm leak

Dấu hiệu connection leak hoặc giữ quá lâu:
- Active connections không giảm sau khi traffic giảm.
- Hold duration vượt xa query duration.
- Leak detection log chỉ ra connection mượn quá lâu.
- Thread dump cho thấy borrower đang chờ remote call hoặc lock.
- Pool pending tăng dù DB query throughput thấp.

Kiểm tra:
- Connection/statement/result set có đóng bằng try-with-resources không?
- Transaction có kết thúc trong mọi exception path không?
- Có return connection trong finally hoặc transaction manager không?
- Có stream/cursor mở lâu không?
- Có giữ connection khi gọi HTTP hoặc xử lý CPU không?
- Có async task sử dụng connection sau khi scope ban đầu kết thúc không?

Leak detection threshold chỉ là cảnh báo connection bị giữ lâu, không phải bằng chứng chắc chắn leak. Một transaction hợp lệ nhưng chậm cũng có thể vượt threshold.

## 19. Backpressure ở đúng boundary

Khi một hàng chờ đầy, không chuyển vô hạn công việc sang hàng chờ kế tiếp. Ví dụ executor queue đầy rồi producer tạo thêm thread để chờ; hoặc worker hết connection rồi giữ thêm request trong memory.

Backpressure có thể áp dụng tại:
- Server admission: giới hạn concurrent request.
- Executor submission: bounded queue/rejection.
- Connection pool: pending acquire limit và timeout.
- Database: query concurrency/statement timeout.
- Producer: rate limit, pause/resume hoặc durable queue.
- Tenant: quota/fairness.

Mỗi boundary phải có capacity và policy rõ: accept, wait trong budget, reject, cancel, coalesce hoặc persist. Không block event loop bằng queue put/acquire chờ vô hạn.

## 20. Capacity budget và resource ownership

Một request đang chờ có thể giữ:
- Server/request thread.
- Executor worker hoặc queued Runnable.
- Connection pool waiter slot.
- HTTP socket và response buffer.
- Request body, trace context và application object graph.
- Database connection sau khi được cấp.
- Transaction lock hoặc cursor.

Lập budget theo số lượng và thời gian giữ:
- Max in-flight requests.
- Max executor active/queued.
- Max connection pool active/pending.
- Max queue retained bytes.
- Max connection hold time.
- Max request deadline.
- Max retry attempts.

Khi chuyển task giữa executor, connection pool và callback, ghi rõ owner và thời điểm release. Không để request timeout nhưng worker vẫn giữ connection vô thời hạn.

## 21. Quy trình điều tra khi request latency tăng

Khi có incident, làm theo thứ tự:

1. Chọn một request trace chậm và xác định end-to-end latency.
2. Phân rã thời gian theo server queue, executor queue, pool acquire, DB query và response.
3. Xác định boundary có wait lớn nhất trên critical path.
4. So sánh queue depth, oldest age, active worker và rejection.
5. So sánh pool active/idle/pending, acquire wait và hold duration.
6. Đọc thread dump để xác định worker đang chờ resource nào.
7. Kiểm tra database query latency, lock wait, CPU và connection limit.
8. Xác định timeout/cancellation có dừng operation và release resource không.
9. Kiểm tra retry có khuếch đại tải không.
10. Đối chiếu số replica với tổng executor/connection budget.
11. Áp dụng backpressure hoặc giảm concurrency tại boundary bão hòa.
12. Theo dõi wait time và throughput sau thay đổi; không chỉ nhìn queue depth.

Thu thập bằng chứng trước khi restart hoặc scale nếu có thể. Restart có thể giải phóng connection/thread tạm thời nhưng làm mất stack state và che nguyên nhân.

## 22. Các kịch bản thường gặp và cách xử lý

| Kịch bản | Dấu hiệu | Hướng xử lý |
|---|---|---|
| DB query chậm | Pool active=max, query time cao | Query plan, lock/index, giảm concurrency có kiểm soát |
| Transaction giữ connection lâu | Hold time cao, query time thấp | Thu hẹp transaction, không gọi remote khi đang giữ connection |
| Executor lớn hơn DB pool | Active worker cao, pool pending cao | Giới hạn DB worker/bulkhead theo pool capacity |
| Request thread block chờ Future | Request pool cạn, child task queued | Async composition hoặc tách pool đúng cách |
| Connection leak | Active không giảm sau tải, lease age cao | Kiểm tra close path, result set, transaction và async ownership |
| Executor queue đầy | Oldest age/rejection tăng | Bounded admission, giảm producer, kiểm tra worker bottleneck |
| Caller timeout nhưng task còn chạy | Connection vẫn active sau response timeout | Query/socket timeout, cancellation và reconciliation |
| Nhiều replica vượt DB budget | Tổng pool max lớn hơn allocation DB | Chia pool budget theo fleet và rollout size |
| Lock convoy | Nhiều thread chờ cùng lock | Giảm critical section, đổi transaction/order và contention |
| Retry storm | Attempt rate tăng khi dependency lỗi | Retry budget, backoff, jitter, idempotency và breaker |

## 23. Kiểm thử chuỗi chờ

Các test nên bao gồm:
- Làm chậm executor worker và xác nhận queue wait/oldest age tăng.
- Làm chậm connection acquisition và xác nhận pool pending wait được đo.
- Giữ connection lâu nhưng query ngắn để phân biệt hold time với query time.
- Làm DB query chậm để quan sát active connection, executor active và request latency.
- Đặt executor worker count lớn hơn pool size để quan sát worker chờ pool.
- Bão hòa executor queue và xác nhận rejection/backpressure hoạt động.
- Bão hòa connection pool và xác nhận acquisition timeout.
- Gây timeout caller nhưng để worker tiếp tục; xác nhận cancellation/resource release semantics.
- Tạo Future.get() starvation scenario trong test để phát hiện pool dependency cycle.
- Scale replica và xác nhận tổng connection không vượt DB budget.
- Chạy burst, steady-state và recovery để kiểm tra wait/depth trở về baseline.
- Kiểm tra trace context xuyên qua executor và metric labels có cardinality kiểm soát.

Dùng latch, fake clock, test database và controllable connection pool để tạo trạng thái xác định. Không dùng sleep ngẫu nhiên làm cơ chế đồng bộ test.

Fault injection nên làm connection pool cạn, kéo dài query/transaction, dừng worker sau khi nhận task và làm caller timeout trong khi worker vẫn chạy. Xác nhận trace chỉ đúng boundary bị chờ, acquisition timeout kết thúc đúng hạn, connection được trả sau khi operation dừng và hệ thống không tạo vòng chờ mới khi retry.

## 24. Checklist vận hành

Trước khi kết luận request bị nghẽn ở executor hoặc connection pool, hãy xác nhận:
- Có timestamp tại request start, handler start, task enqueue/start, pool acquire/grant, query start/end, connection release và response end.
- Trace context được propagate qua executor.
- Queue wait tách khỏi task processing time.
- Pool acquisition wait tách khỏi connection hold time và query duration.
- Executor queue, capacity, active, completed và rejection được đo riêng.
- Connection pool active, idle, pending, max và acquisition timeout được đo.
- Thread dump liên kết được với executor/task/pool.
- Request deadline được truyền qua các tầng.
- Timeout thực sự dừng operation hoặc có reconciliation cho outcome chưa rõ.
- Connection/transaction được release đúng owner và mọi exception path.
- Tổng connection budget được tính theo replica và các client khác.
- Executor concurrency phù hợp với downstream capacity.
- Backpressure được áp dụng tại boundary đang bão hòa.
- Có test worker starvation, pool exhaustion, connection hold, retry và cancellation.

Chuỗi chờ giữa request, executor và connection pool phải được đo tại từng ranh giới. Executor queue cho biết task chưa có worker; pool pending cho biết worker hoặc request đang chờ connection; connection hold time cho biết connection bị giữ bao lâu; query duration cho biết database thực thi mất bao lâu. Ghép các số đo bằng trace và thread dump sẽ chỉ ra nơi tài nguyên bị giữ, tránh tăng thread hoặc connection một cách mù quáng và giúp áp dụng timeout, concurrency limit cùng backpressure đúng chỗ.

