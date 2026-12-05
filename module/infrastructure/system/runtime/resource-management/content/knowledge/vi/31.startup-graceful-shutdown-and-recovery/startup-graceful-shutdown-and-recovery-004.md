# Ngừng nhận công việc mới trước khi thu hồi tài nguyên

Trong module **RUNTIME_RESOURCE_MANAGEMENT – Quản lý tài nguyên runtime**, người học quản lý CPU, heap và off-heap, thread, file, socket, connection pool và bộ đệm; kiểm soát vòng đời cấp phát, thu hồi, timeout và giới hạn tải; đồng thời theo dõi chỉ số JVM/container để xử lý nghẽn hoặc rò rỉ. Một service không thể đóng tài nguyên an toàn nếu vẫn nhận request mới hoặc vẫn tạo task nền trong lúc shutdown. Graceful shutdown bắt đầu bằng việc ngừng admission, sau đó hoàn tất hoặc hủy có kiểm soát công việc đã nhận, rồi mới giải phóng resource mà chúng đang sử dụng.

Trình tự này bảo vệ request đang chạy, tránh lỗi connection/stream bị đóng giữa chừng, tránh task enqueue vào executor đã dừng và giảm lượng công việc bị mất khi rolling deploy hoặc node termination. Nó cũng cần một deadline hữu hạn: nếu drain vô thời hạn, orchestrator cuối cùng sẽ buộc process dừng.

## 1. Vì sao phải ngừng nhận việc trước khi close resource?

Giả sử một request đang đọc response từ database connection pool. Nếu shutdown đóng pool trước khi ngừng nhận request, request mới có thể vẫn vào service nhưng không mượn được connection; request cũ có thể bị lỗi giữa transaction. Tương tự, đóng HTTP client khi executor còn task sẽ khiến task đang chạy thất bại hoặc giữ resource trong trạng thái không rõ.

Nguyên tắc ownership:

- Không cấp phát lease mới sau khi admission gate đã đóng.
- Không thu hồi resource mà operation đang chạy vẫn còn quyền sử dụng.
- Ngừng producer trước khi shutdown queue/executor mà producer gửi task vào.
- Giữ dependency client/pool mở trong lúc request đã nhận còn cần chúng.
- Khi drain hết hoặc hết deadline, cancel phần còn lại, cleanup đúng owner rồi mới close shared resources.

## 2. Lifecycle state của service

Một service có thể mô hình hóa lifecycle bằng các trạng thái:

| State | Ý nghĩa | Admission |
|---|---|---|
| STARTING | Đang khởi tạo config, client, pool, listener và warm-up | Chưa nhận traffic production |
| READY | Dependency và handler sẵn sàng | Nhận công việc mới theo quota |
| DRAINING | Đang rút khỏi traffic và dừng producer mới | Từ chối root operation mới |
| STOPPING | Đang kết thúc task còn lại và đóng resource | Không nhận công việc mới |
| TERMINATED | Resource đã đóng, process chuẩn bị thoát/đã thoát | Không nhận |

Transition phải đơn hướng và idempotent. Nhiều tín hiệu có thể cùng kích hoạt shutdown như SIGTERM, admin drain endpoint, health controller hoặc test harness; chỉ một coordinator được quyền thực hiện transition đầu tiên.

## 3. Trình tự shutdown tổng thể

```text
READY
  |
  v
Mark readiness = NOT_READY
  |
  v
Close local admission gate / stop accepting ingress
  |
  v
Deregister from load balancer / service discovery
  |
  v
Stop schedulers, producers and new broker intake
  |
  v
Drain in-flight requests and accepted child tasks
  |
  v
Stop executor submissions and drain bounded queues
  |
  v
Cancel/cleanup work that exceeds drain deadline
  |
  v
Close downstream clients, pools, files and buffers
  |
  v
Flush telemetry/logs and terminate
```

Đây là thứ tự logic; một số bước có thể chạy song song nếu ownership không phụ thuộc nhau. Điểm quan trọng là mọi nguồn tạo công việc mới phải được chặn trước khi resource mà chúng cần bị đóng.

## 4. Readiness và liveness có vai trò khác nhau

Readiness trả lời service có nên nhận traffic mới hay không. Khi bắt đầu drain, readiness nên chuyển sang NOT_READY để endpoint controller/load balancer dần ngừng routing traffic tới instance.

Liveness trả lời process có còn sống và có khả năng tự phục hồi hay không. Trong giai đoạn drain, thường giữ liveness healthy để orchestrator không restart process khi nó đang hoàn tất request hợp lệ. Khi shutdown đã tiến tới kết thúc, process tự thoát theo lifecycle.

Không dùng liveness failure để báo draining nếu điều đó khiến orchestrator kill instance ngay lập tức. Readiness là tín hiệu rút traffic; local admission gate mới là hàng rào cuối cùng vì propagation của load balancer/service discovery có độ trễ.

## 5. Đóng admission tại process để xử lý race

Chỉ đổi readiness chưa đủ. Trong lúc endpoint controller cập nhật routing, request vẫn có thể đến instance. Vì vậy handler cần kiểm tra một admission gate cục bộ trước khi nhận ownership của operation.

Gate phải kết hợp kiểm tra state và tăng in-flight counter trong cùng một critical section. Nếu chỉ kiểm tra cờ accepting rồi tăng counter riêng, shutdown có thể đóng gate giữa hai thao tác và bỏ sót request vừa được nhận.

### Ví dụ AdmissionGate

```java
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

final class AdmissionGate {
    private boolean accepting = true;
    private int activeOperations;

    synchronized Lease tryEnter() {
        if (!accepting) return null;
        activeOperations++;
        return new Lease(this);
    }

    synchronized void stopAccepting() {
        accepting = false;
        notifyAll();
    }

    synchronized boolean awaitEmpty(Duration timeout)
            throws InterruptedException {
        long timeoutNanos;
        try {
            timeoutNanos = timeout.toNanos();
        } catch (ArithmeticException tooLarge) {
            throw new IllegalArgumentException("drain timeout is too large", tooLarge);
        }
        if (timeoutNanos < 0 || timeoutNanos > TimeUnit.HOURS.toNanos(1)) {
            throw new IllegalArgumentException("invalid drain timeout");
        }
        long deadline = System.nanoTime() + timeoutNanos;
        while (activeOperations > 0) {
            long remaining = deadline - System.nanoTime();
            if (remaining <= 0) return false;
            TimeUnit.NANOSECONDS.timedWait(this, remaining);
        }
        return true;
    }

    private synchronized void leave() {
        if (activeOperations <= 0) {
            throw new IllegalStateException("admission lease underflow");
        }
        activeOperations--;
        if (activeOperations == 0) notifyAll();
    }

    static final class Lease implements AutoCloseable {
        private final AdmissionGate owner;
        private final AtomicBoolean closed = new AtomicBoolean();

        private Lease(AdmissionGate owner) { this.owner = owner; }

        @Override
        public void close() {
            if (closed.compareAndSet(false, true)) owner.leave();
        }
    }
}
```

Handler lấy lease trước khi bắt đầu root operation và đóng lease trong finally hoặc try-with-resources. Nếu root operation tạo child task bất đồng bộ, ownership của operation scope phải được giữ tới khi mọi child task kết thúc; có thể cấp child lease từ scope đang hoạt động và chỉ release root scope khi cả cây công việc đã hoàn tất. `stopAccepting()` và `tryEnter()` cùng dùng monitor nên có một điểm tuyến tính hóa: operation hoặc được nhận trước khi gate đóng, hoặc bị từ chối sau đó.

Ví dụ giới hạn timeout một giờ để phép tính deadline monotonic không bị overflow trong mẫu minh họa. Production code cần validate timeout theo shutdown budget thực tế và xử lý Duration overflow.

## 6. Root operation và child task

Đóng admission không có nghĩa mọi task nội bộ đang phục vụ request cũ đều phải bị từ chối. Một request đã được nhận có thể cần tạo child task để hoàn tất công việc, ví dụ đọc nhiều shard hoặc xử lý response.

Phân biệt:

- **Root operation:** request/event/job mới từ bên ngoài; bị từ chối sau khi drain bắt đầu.
- **Child operation:** công việc được tạo bởi root operation đã được nhận; có thể tiếp tục nếu còn deadline và resource budget.
- **Background producer:** scheduler, polling loop hoặc consumer intake tạo root work mới; phải dừng tạo việc mới.

Child task cần được gắn với operation context/lease để coordinator biết chúng còn tồn tại. Không cho child task tạo chuỗi công việc vô hạn trong drain; deadline và child-task budget vẫn áp dụng.

## 7. Readiness propagation và load balancer drain

Quy trình rút instance khỏi traffic thường gồm:

1. Chuyển readiness sang NOT_READY.
2. Ngừng accept root request tại process để xử lý request đến muộn.
3. Cập nhật service discovery/endpoint registration theo cơ chế nền tảng.
4. Chờ một khoảng propagation hữu hạn nếu hạ tầng cần thời gian cập nhật.
5. Tiếp tục phục vụ request đã nhận cho tới khi drain xong hoặc deadline hết.

Không giả định mọi load balancer dừng routing ngay khi readiness đổi. Có thể còn connection keep-alive, HTTP/2 streams, proxy retries hoặc client cache endpoint. Admission gate phải trả response phù hợp cho request mới đến muộn.

Với HTTP API, thường trả lỗi overload/shutdown có thể retry như 503 và đóng/không tái sử dụng connection theo server contract. Chỉ gửi `Retry-After` khi có thời điểm retry hợp lý; client vẫn cần backoff và jitter. Với protocol streaming, gửi close/drain signal phù hợp thay vì giả định một HTTP response thông thường.

## 8. HTTP keep-alive, HTTP/2 và WebSocket

Ngừng nhận connection mới không đồng nghĩa mọi request đã dừng:

- HTTP/1.1 keep-alive connection có thể gửi request tiếp theo trên socket hiện tại.
- HTTP/2 có thể mở stream mới trên connection đã thiết lập.
- WebSocket có thể giữ session lâu và tiếp tục gửi message.
- gRPC stream có thể đang truyền dữ liệu hoặc chờ message tiếp theo.

Server cần cơ chế ngừng nhận request/stream mới, gửi tín hiệu close/drain theo protocol khi được hỗ trợ, đồng thời cho stream đang chạy hoàn tất trong deadline. Với WebSocket hoặc stream vô hạn, cần policy riêng: gửi close frame/status, deadline đóng session và reconnect tới instance khác.

## 9. Stop producers trước khi drain consumer queues

Producer có thể là:

- Scheduled job và periodic refresh.
- Message broker consumer/poller.
- Internal event listener.
- Retry scheduler và delayed task publisher.
- Cache refresh, prefetch hoặc background maintenance.
- HTTP request handler tạo child task.

Trước khi shutdown executor nhận các task đó, dừng trigger mới từ scheduler/poller/producer. Nếu producer tiếp tục submit trong lúc executor shutdown, sẽ phát sinh rejection; nếu queue vẫn nhận task, drain có thể không bao giờ kết thúc.

Với request đã nhận, cho phép các continuation cần thiết hoàn tất. Khi tất cả root operations đã kết thúc hoặc deadline đã hết, đóng khả năng tạo child task mới.

## 10. Message broker: pause intake, xử lý và ack đúng thời điểm

Với consumer, shutdown nên:

1. Pause/stop fetch hoặc giảm prefetch để không nhận message mới.
2. Theo dõi message đã fetch và đang xử lý.
3. Hoàn tất processing trong drain deadline nếu có thể.
4. Ack chỉ sau khi công việc đạt durable completion theo delivery contract.
5. Message chưa hoàn tất khi process bị dừng phải được redeliver/requeue theo broker semantics.

Không ack trước khi commit chỉ để giảm backlog. Điều đó có thể làm mất message nếu process bị kill trước khi side effect bền vững. Ngược lại, không giữ message in-flight vô hạn; timeout và redelivery policy phải tránh poison-message loop.

## 11. Executor shutdown: ngừng submit rồi mới drain

Executor cần một lifecycle owner rõ ràng. Sau khi producers đã dừng:

```java
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.TimeUnit;

executor.shutdown();
boolean drained = executor.awaitTermination(remainingNanos,
    TimeUnit.NANOSECONDS);

if (!drained) {
    List<Runnable> neverStarted = executor.shutdownNow();
    for (Runnable task : neverStarted) {
        if (task instanceof DiscardableTask) {
            ((DiscardableTask) task).discard();
        }
    }
}
```

`shutdown()` từ chối task mới nhưng cho task đã submit tiếp tục chạy. `awaitTermination()` chờ trong giới hạn thời gian. `shutdownNow()` yêu cầu interrupt worker và trả về các task chưa bắt đầu; nó không bảo đảm task đang chạy dừng ngay.

Task bị trả về từ queue cần cleanup payload, byte reservation, timer hoặc permit theo ownership contract. Task đã được worker lấy ra phải tự cleanup trong finally khi thật sự dừng. Không release buffer của task đang chạy từ thread shutdown.

## 12. Queue ephemeral và durable queue

Không phải queue nào cũng có cùng chính sách drain:

| Loại queue | Khi shutdown |
|---|---|
| In-memory ephemeral | Drain trong budget; task hết hạn có thể discard với cleanup |
| In-memory queue có thể tái tạo | Drop/coalesce theo semantics và ghi metric |
| Durable broker queue | Dừng fetch mới; giữ message chưa ack để redelivery |
| Persistent job store | Đánh dấu trạng thái/requeue theo transaction và lease |
| Retry/delay queue | Dừng schedule mới; giữ hoặc cancel retry theo deadline/idempotency |

Không chuyển backlog sang memory khác bằng cách serialize toàn bộ khi container đang thiếu memory. Nếu cần handoff, dùng durable storage có quota và cơ chế ownership/lease rõ.

## 13. In-flight requests cần deadline drain

Không đợi request hoàn tất vô thời hạn. Khi bắt đầu drain, mỗi operation cần biết thời gian còn lại:

- Không bắt đầu downstream call mới nếu deadline không đủ.
- Cho phép transaction/response đang gần hoàn tất có thời gian cleanup.
- Hủy optional fan-out hoặc enrichment khi cần giữ SLO cho phần cốt lõi.
- Khi hết drain budget, cancel operation theo contract.
- Không trả resource khi worker hoặc transport vẫn đang dùng.

Drain deadline tổng phải nhỏ hơn termination grace period của orchestrator để còn thời gian cleanup và process exit.

## 14. Tính shutdown budget

Một budget tuần tự có thể ước lượng:

\[
T_{shutdown} = T_{deregister} + T_{producerStop} + T_{inflight} + T_{queue} + T_{cleanup} + T_{safety}
\]

Ví dụ grace period 45 giây:

| Giai đoạn | Budget minh họa |
|---|---:|
| Readiness/deregistration propagation | 5 s |
| Stop producers and consumers intake | 3 s |
| Drain requests and accepted child tasks | 20 s |
| Drain executor queues | 8 s |
| Close pools/files and flush telemetry | 5 s |
| Safety margin | 4 s |
| **Tổng** | **45 s** |

Đây là ví dụ lập kế hoạch. Nếu các phase chạy song song, tính critical path và resource dependency thay vì cộng tất cả một cách máy móc. Luôn chừa safety margin cho scheduling jitter, hook execution và process exit.

## 15. Dùng monotonic time cho drain deadline

Trong một process, dùng `System.nanoTime()` để đo elapsed time và tính remaining budget. Không dùng `currentTimeMillis()` cho timeout vì wall clock có thể nhảy.

Không truyền giá trị nanoTime sang process khác. Khi drain qua nhiều service, truyền relative timeout hoặc absolute deadline theo protocol contract; mỗi process tạo monotonic deadline cục bộ.

## 16. Khi hết drain deadline

Khi hết thời gian, coordinator cần quyết định theo workload semantics:

- Cancel request/future/RPC còn chạy.
- Interrupt worker nếu task hỗ trợ cooperative interruption.
- Gọi cancellation API của HTTP/database client nếu có.
- Dừng consumer và để message chưa ack được redeliver.
- Discard task chưa chạy trong in-memory queue và release reservation.
- Đợi cleanup ngắn có giới hạn cho resource đang được worker sử dụng.
- Sau safety deadline, để orchestrator buộc process dừng theo policy.

Interrupt không đảm bảo native call hoặc mọi blocking I/O dừng ngay. Task phải kiểm tra interruption/cancellation; connection/stream cần API cancel/close phù hợp. Không release resource trong khi consumer vẫn có thể truy cập nó.

## 17. Đóng downstream pools sau khi users của chúng đã dừng

HTTP client, JDBC pool, Redis client, broker producer và object-storage client thường là shared resources. Chỉ đóng chúng sau khi:

- Ingress đã ngừng nhận root work.
- Producer/scheduler đã dừng.
- In-flight request/child task đã drain hoặc cancel.
- Executor không còn task có thể sử dụng client.
- Message consumer đã dừng processing theo contract.

Nếu đóng pool trước, request đang chạy có thể nhận lỗi connection closed, transaction rollback hoặc callback thất bại. Nếu client có background event loop riêng, đóng nó sau khi các operation đã kết thúc và trước khi process exit.

## 18. Thu hồi tài nguyên theo dependency order

Resource graph thường có quan hệ phụ thuộc:

```text
HTTP ingress / broker intake / scheduler
              |
              v
       Request handlers
              |
              v
       Executors / workers
          |         |
          v         v
      JDBC pool   HTTP client
          |         |
          v         v
       Database  Downstream APIs

Logs / metrics / tracing remain available until work and cleanup finish.
```

Shutdown thường đi ngược thứ tự khởi tạo: dừng ingress/producers trước, drain handlers/workers, rồi đóng client/pools và cuối cùng flush telemetry/logging. Nếu resource A phụ thuộc B, không đóng B khi A vẫn có thể gọi nó.

## 19. Cleanup ownership và idempotency

Mỗi resource cần một owner duy nhất hoặc một contract chia sẻ rõ:

- Admission lease được đóng đúng một lần.
- Connection lease được trả pool sau khi query/request thực sự dừng.
- Stream/channel/file được đóng bởi component sở hữu lifecycle.
- Direct buffer được release theo reference-count contract.
- Timer/future/callback được cancel hoặc detach.
- Temporary file được xóa hoặc chuyển ownership theo durability policy.

Shutdown có thể bị gọi nhiều lần hoặc bị interrupt giữa chừng. Cleanup nên idempotent: đóng resource đã đóng không làm hỏng trạng thái; lỗi cleanup được ghi nhận nhưng không ngăn các resource độc lập khác được đóng.

Không dùng một catch-all nuốt mọi exception mà không metric/log. Ghi lỗi cleanup theo resource class và tiếp tục phần cleanup an toàn còn lại.

## 20. JVM shutdown hooks

Java cho phép đăng ký hook:

```java
Runtime.getRuntime().addShutdownHook(new Thread(() -> {
    lifecycleCoordinator.beginDrain();
}, "graceful-shutdown"));
```

Shutdown hook chạy khi JVM bắt đầu shutdown theo cơ chế hỗ trợ như SIGTERM/SIGINT hoặc `System.exit()`. Các hook có thể chạy đồng thời; thứ tự giữa nhiều hook không được bảo đảm. Vì vậy, đăng ký một coordinator có thứ tự rõ thay vì nhiều hook độc lập cùng đóng dependency.

Hook không chạy khi process bị SIGKILL, `Runtime.halt()`, crash nghiêm trọng hoặc host mất điện. Hook phải có deadline và không được chờ vô hạn. Tránh gọi `System.exit()` bên trong hook và tránh phụ thuộc vào thread pool đã bị shutdown trước đó.

Nếu hook chỉ gọi một hàm bắt đầu drain bất đồng bộ rồi return ngay, JVM có thể kết thúc khi drain chưa xong. Hook/coordinator phải chờ completion trong giới hạn thời gian đã dành cho shutdown, hoặc framework lifecycle phải đảm bảo JVM chờ phase đó.

## 21. Framework lifecycle và thứ tự bean/component

Framework như Spring, servlet container, Netty hoặc gRPC server có lifecycle callback riêng. Cần cấu hình và kiểm tra thứ tự:

- Server ngừng nhận connection/request mới.
- Readiness chuyển not-ready.
- Message listener container pause/stop.
- Scheduler dừng trigger.
- Executor drain task.
- Client/pool đóng sau cùng.

Không giả định mọi framework tự phối hợp các resource theo dependency graph của ứng dụng. Xác định lifecycle owner, phase/order và timeout thực tế bằng integration test. Không để hai component cùng sở hữu và close một shared client theo hai thứ tự khác nhau.

## 22. Kubernetes termination lifecycle

Trong Kubernetes, khi Pod bị terminate, kubelet thực hiện termination flow có grace period. `preStop` hook nếu cấu hình sẽ chạy trước khi container nhận stop signal và thời gian hook được tính vào termination grace period. Sau đó runtime gửi stop signal (thường là SIGTERM theo cấu hình image/runtime); khi hết grace period, process còn lại có thể bị SIGKILL.

Thiết kế:

- Đặt `terminationGracePeriodSeconds` lớn hơn tổng drain/cleanup budget đã đo.
- Dùng readiness để rút Pod khỏi Service endpoints.
- Ứng dụng vẫn phải đóng local admission gate vì routing propagation không tức thời.
- `preStop` có thể gọi drain endpoint nếu cần phối hợp, nhưng không dùng sleep tùy tiện thay cho state transition có thể quan sát.
- Chừa thời gian cho `preStop`, endpoint propagation, drain, cleanup và exit.
- Kiểm tra sidecar/container lifecycle nếu proxy cần thời gian drain riêng.

Không giả định readiness false lập tức chấm dứt mọi traffic trên connection hiện có. HTTP/2, keep-alive và proxy connection có thể cần drain protocol riêng.

## 23. Docker và systemd

Docker stop thường gửi stop signal tới process trong container và chờ timeout trước khi force kill; cấu hình stop timeout phải phù hợp với app drain budget. Process PID 1 cần nhận và chuyển signal đúng cách; shell wrapper không `exec` ứng dụng có thể làm signal handling sai.

Với systemd, `TimeoutStopSec` giới hạn thời gian stop; `KillSignal` và policy kill cuối cùng quyết định hành vi khi service không dừng kịp. Kiểm tra service unit và process tree để bảo đảm JVM nhận SIGTERM.

Trong mọi môi trường, timeout của orchestrator phải dài hơn application drain deadline cộng cleanup/safety margin. Nếu orchestrator kill trước khi app hoàn tất, shutdown hook không thể cứu process.

## 24. Graceful shutdown không phải chờ vô hạn

Drain vô hạn gây các vấn đề:

- Deployment rollout bị treo.
- Pod/VM không được giải phóng.
- Request dài hoặc stream vô hạn giữ connection/pool.
- Retry/background task tiếp tục sinh việc.
- Orchestrator cuối cùng vẫn kill process nhưng không có cleanup plan.

Đặt deadline theo SLO và workload semantics. Request interactive có deadline ngắn; batch job có thể cần handoff/durable checkpoint; WebSocket cần close/reconnect policy; transaction không thể commit an toàn thì rollback theo contract.

## 25. Background scheduler và periodic jobs

Scheduler cần dừng trigger mới trước khi close executor hoặc resource mà job sử dụng:

1. Tắt scheduling trigger hoặc cancel periodic future.
2. Ngăn lần chạy tiếp theo được enqueue.
3. Cho job đang chạy hoàn tất trong budget hoặc cancel.
4. Persist checkpoint/lease nếu job có thể resume.
5. Đóng scheduler và dependencies sau khi job kết thúc.

Không chỉ gọi `shutdown()` lên scheduler rồi giả định mọi periodic task đã hoàn tất. Kiểm tra semantics của `ScheduledExecutorService`, framework scheduler và task đang chạy.

## 26. Message consumers và offset/ack

Consumer drain cần bảo toàn delivery semantics:

- Pause fetch/poll và giảm prefetch trước khi đóng worker pool.
- Hoàn tất hoặc cancel message đang xử lý.
- Commit offset/ack sau durable side effect theo contract.
- Message chưa commit phải có thể redeliver.
- Idempotency/deduplication xử lý trường hợp side effect thành công nhưng ack chưa kịp gửi.
- Hết deadline thì để broker redeliver hoặc chuyển trạng thái retry/dead-letter theo policy.

Không commit offset cao hơn khi message trước đó chưa hoàn tất nếu broker semantics khiến các message bị coi là đã xử lý. Với partitioned log, phải hiểu commit ordering và in-flight concurrency.

## 27. Task queue và task ownership khi shutdown

Task trong queue có thể giữ payload, buffer reservation, deadline và callback. Khi executor shutdown:

- Task chạy xong: worker release resource trong finally.
- Task chưa chạy nhưng được drain: transfer/requeue hoặc discard theo durability contract.
- Task bị trả về từ `shutdownNow()`: cleanup token/payload nếu không chạy nữa.
- Task đã hết deadline: discard sớm và ghi reason.
- Task có child tasks: chờ child hoàn tất hoặc cancel theo operation scope.

Không xóa queue bằng cách clear trực tiếp nếu mỗi task cần callback cleanup. Cần một abstraction để task tự discard/release ownership.

## 28. Observability cho drain lifecycle

Theo dõi các metric sau:

| Metric | Ý nghĩa |
|---|---|
| Lifecycle state | STARTING/READY/DRAINING/STOPPING/TERMINATED |
| Readiness transition time | Thời điểm ngừng routing traffic mới |
| Admission accepted/rejected | Request đến trong lúc drain |
| In-flight root operations | Request/job còn đang chạy |
| Active child tasks | Continuation còn giữ resource |
| Queue depth/bytes/oldest age | Backlog cần drain hoặc discard |
| Executor active/terminated | Worker đang chạy và trạng thái pool |
| Broker in-flight/unacked | Message đã nhận nhưng chưa commit/ack |
| Pool leases/pending | Resource downstream còn đang được dùng |
| Drain duration by phase | Thời gian từng bước shutdown |
| Forced cancellation count | Task bị hủy khi hết budget |
| Cleanup failures | Resource không đóng/trả được |
| Shutdown deadline remaining | Thời gian còn lại trước hard stop |

Không gắn request ID hoặc tenant ID không giới hạn vào metric label. Dùng workload class, route group và resource type; correlation ID chi tiết để trong log/trace có kiểm soát.

## 29. Log và trace khi shutdown

Log các transition quan trọng:

- Shutdown requested: signal/admin/orchestrator và timestamp.
- Readiness changed và admission gate closed.
- Producers/listeners paused.
- In-flight count và queue size tại thời điểm drain.
- Drain phase started/completed/timed out.
- Task cancellation/discard summary.
- Pool/client close result.
- Final exit reason và elapsed duration.

Không log từng task hoàn tất nếu số lượng lớn. Dùng periodic summary có giới hạn và một final summary. Trace của operation đang chạy có thể được flush trước khi tracer đóng; giữ telemetry exporter hoạt động đến sau khi work drain xong.

## 30. Failure modes phổ biến

| Anti-pattern | Hậu quả | Cách sửa |
|---|---|---|
| Close DB/HTTP pool trước khi stop ingress | Request mới/cũ không lấy được connection | Gate ingress và drain trước, close pool sau |
| Chỉ readiness false, không local gate | Request vẫn đến qua keep-alive/endpoint propagation | Admission gate trong process |
| Shutdown executor trước khi stop producers | Rejection hoặc queue tiếp tục tăng | Dừng producer trước, rồi shutdown executor |
| Chờ in-flight vô hạn | Rollout/termination treo | Deadline hữu hạn và cancellation |
| `shutdownNow()` rồi bỏ qua returned tasks | Reservation/payload bị leak | Discard callback và ownership cleanup |
| Ack broker message trước durable completion | Mất message khi process bị kill | Ack/commit sau completion |
| Đóng shared client từ nhiều hook | Double close/race | Một lifecycle coordinator và idempotent close |
| Dùng liveness failure để báo drain | Orchestrator restart sớm | Dùng readiness cho traffic removal |
| Chỉ dựa vào preStop sleep | Không phản ánh drain state và propagation thực | Explicit drain endpoint/state và bounded wait |
| Không chừa safety margin | Orchestrator SIGKILL giữa cleanup | App deadline ngắn hơn grace period |

## 31. Ví dụ coordinator theo deadline

Đây là pseudocode để thể hiện thứ tự; các API server, broker và framework cần được thay bằng lifecycle API thực tế của ứng dụng:

```java
void shutdown(Duration totalBudget) throws InterruptedException {
    if (!state.compareAndSet(State.READY, State.DRAINING)) return;
    long deadline = System.nanoTime() + totalBudget.toNanos();

    readiness.markNotReady();
    admissionGate.stopAccepting();
    server.stopAcceptingNewRequests();

    scheduler.stopTriggering();
    brokerConsumer.pauseIntake();

    boolean requestsDrained = admissionGate.awaitEmpty(
        remaining(deadline).minus(cleanupReserve));
    boolean messagesDrained = brokerConsumer.awaitInFlight(
        remaining(deadline).minus(cleanupReserve));
    if (!requestsDrained || !messagesDrained) {
        requestRegistry.cancelExpiredOrRemaining();
        brokerConsumer.cancelInFlight();
    }

    executor.shutdown();
    if (!executor.awaitTermination(
            remaining(deadline).toNanos(), TimeUnit.NANOSECONDS)) {
        discardNeverStarted(executor.shutdownNow());
        if (!executor.awaitTermination(
                remaining(deadline).toNanos(), TimeUnit.NANOSECONDS)) {
            recordWorkersStillRunning();
            return; // Không close shared clients khi worker vẫn có thể sử dụng chúng.
        }
    }

    brokerConsumer.finishCompletedAndLeaveOthersUnacked();
    closeDownstreamClients();
    flushTelemetryWithin(remaining(deadline));
    state.set(State.TERMINATED);
}
```

Ví dụ giả định `remaining()`, `cleanupReserve`, `requestRegistry` và các adapter lifecycle đã được triển khai an toàn. Production code phải clamp thời lượng còn lại về không, xử lý Duration overflow, interruption và exception riêng từng phase. `awaitInFlight()` đại diện cho counter riêng của message đã fetch; broker intake đã pause nhưng consumer chỉ được close sau khi message hoàn tất hoặc được để unacked cho redelivery. Nếu bất kỳ drain nào timeout, phải cancel operation trước khi đóng executor/client mà operation đang sử dụng.

Trong thực tế, executor có thể cần tiếp tục chạy child tasks của request đã nhận; chỉ shutdown executor sau khi các root operation đã drain hoặc đã đóng child-task admission. Broker intake và in-flight processing cũng cần state riêng, không chỉ một boolean chung.

Nếu lần chờ sau `shutdownNow()` vẫn hết hạn, coordinator không close các shared client mà worker còn có thể sử dụng. Nó ghi nhận worker chưa dừng và để supervisor áp dụng hard stop tại termination deadline. Process-level exit sẽ khiến hệ điều hành thu hồi handle; không được giả vờ rằng cleanup ứng dụng đã hoàn tất.

## 32. Startup readiness và shutdown đối xứng

Startup nên đảo thứ tự cleanup:

1. Load config và validate limits.
2. Khởi tạo telemetry/logging và resource managers.
3. Tạo HTTP/DB/broker clients và pools.
4. Khởi tạo executors, schedulers và consumers ở trạng thái paused.
5. Warm-up và kiểm tra dependency cần thiết.
6. Mở listener/admission và chuyển readiness sang READY.

Không mark ready trước khi dependency bắt buộc sẵn sàng. Nếu startup thất bại giữa chừng, cleanup các resource đã tạo theo reverse dependency order; không để thread/client tồn tại sau failed initialization.

## 33. Recovery sau shutdown hoặc restart

Trong rolling deployment, instance mới nên ready trước khi instance cũ rời traffic nếu capacity cho phép. Cần phối hợp:

- Readiness/warm-up của instance mới.
- Drain instance cũ theo deadline.
- Replica capacity và surge budget.
- Connection pool warm-up để không tạo connection storm.
- Consumer ownership/partition rebalance.
- Idempotency khi request retry sang instance khác.

Không để toàn fleet cùng shutdown hoặc warm-up cùng lúc nếu dependency không chịu được connection burst. Dùng rollout pacing, jitter và readiness gate.

## 34. Kiểm thử graceful shutdown

Test nên bao gồm:

1. SIGTERM khi không có request in-flight.
2. SIGTERM khi request ngắn đang chạy.
3. SIGTERM khi request gần hết deadline.
4. Request mới đến sau khi local admission gate đóng.
5. Request đến trên keep-alive/HTTP2 connection hiện có.
6. Scheduler tick đúng lúc shutdown bắt đầu.
7. Broker message đang xử lý và message chưa ack.
8. Executor có task queued và task active.
9. `shutdownNow()` trả queued task cần discard cleanup.
10. Child task được tạo bởi root request đã accepted.
11. Downstream client chậm hoặc connection pool đang pending.
12. Cancellation/interruption không được task hỗ trợ ngay.
13. Shutdown được gọi đồng thời từ signal và admin endpoint.
14. Drain deadline hết trước orchestrator grace period.
15. Orchestrator force kill khi process không thoát.
16. Startup failure giữa chừng và reverse-order cleanup.
17. Rolling deployment với replica surge và consumer rebalance.

Đo thời gian từng phase, request hoàn tất/thất bại, message redelivery, queue discard, resource close failures và thời gian process exit. Test xác minh không có task sử dụng pool sau khi pool đóng và không có lease bị release hai lần.

## 35. Checklist review

Khi review shutdown lifecycle, hãy kiểm tra:

1. Readiness chuyển NOT_READY trước khi bắt đầu drain traffic?
2. Local admission gate đóng nguyên tử với in-flight counter?
3. Keep-alive, HTTP/2, gRPC stream và WebSocket có drain policy?
4. Root work mới bị chặn trong khi child work hợp lệ có thể hoàn tất?
5. Scheduler, poller và broker intake dừng tạo công việc mới?
6. In-flight request và child task có deadline?
7. Executor chỉ shutdown sau khi producers đã dừng?
8. Queue task bị discard/requeue có cleanup ownership?
9. Broker ack/offset chỉ commit sau durable completion?
10. Downstream pools còn mở cho tới khi users đã dừng?
11. Resource được đóng theo reverse dependency order?
12. Shutdown idempotent và có một coordinator?
13. Drain deadline ngắn hơn orchestrator grace period và có safety margin?
14. JVM hook không chờ vô hạn và không dựa vào SIGKILL handling?
15. Metrics/logging được flush trước khi telemetry client đóng?
16. Có test force timeout, cancellation, double signal và startup rollback?

## 36. Những điểm cần ghi nhớ

- Ngừng nhận root work mới trước khi thu hồi tài nguyên mà request/task đang dùng.
- Readiness false giúp rút traffic; local admission gate xử lý request đến muộn và race.
- Giữ liveness healthy trong drain nếu process vẫn hoạt động bình thường.
- Dừng scheduler, producer và broker intake trước khi shutdown queue/executor tương ứng.
- Cho request đã nhận hoàn tất continuation cần thiết; child task phải nằm trong operation scope và deadline.
- Drain in-flight/queue trong thời gian hữu hạn; không chờ vô hạn.
- `shutdown()` cho task đã submit chạy tiếp; `shutdownNow()` interrupt worker và trả task chưa bắt đầu nhưng không bảo đảm task đang chạy dừng.
- Task bị discard phải release payload/reservation; task đang chạy tự cleanup khi thực sự kết thúc.
- Chỉ đóng HTTP/JDBC/broker clients sau khi mọi user của chúng đã drain hoặc cancel.
- Ack message sau durable completion; message chưa hoàn tất phải có thể redeliver.
- JVM shutdown hook không chạy khi SIGKILL hoặc crash và thứ tự nhiều hook không được bảo đảm.
- Orchestrator grace period phải lớn hơn drain budget cộng cleanup/safety margin.
- Theo dõi lifecycle state, in-flight count, queue age, pool leases, drain duration và cleanup failures.

Ngừng nhận công việc mới trước khi thu hồi tài nguyên tạo ra một ranh giới rõ giữa operation đã được nhận và operation phải từ chối. Khi readiness, admission gate, producer shutdown, bounded drain và reverse-order cleanup phối hợp theo một deadline chung, service có thể rời traffic mà không đóng connection hoặc buffer dưới chân request đang chạy, đồng thời vẫn kết thúc đúng hạn khi orchestrator yêu cầu.
