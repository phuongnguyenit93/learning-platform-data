# Chia nhỏ tác vụ dài và bảo đảm cơ hội xử lý công bằng

## Vì sao tác vụ CPU dài có thể làm các request khác phải chờ?

Một ứng dụng runtime thường xử lý nhiều loại công việc cùng lúc: tính toán báo cáo, nén dữ liệu, chuyển đổi ảnh, phân tích batch, tính điểm, xử lý request tương tác và các tác vụ nền. Nếu một tác vụ CPU-bound chạy liên tục trong thời gian dài trên worker thread, các công việc khác có thể phải chờ trong hàng đợi của executor hoặc chờ một worker rảnh.

Hệ điều hành có scheduler để phân chia CPU giữa các thread có thể chạy. Tuy nhiên, việc hệ điều hành luân phiên thread không tự bảo đảm rằng các **request, tenant hoặc job** trong ứng dụng được phục vụ công bằng. Một worker thread có thể liên tục xử lý một job lớn trong khi hàng chục job nhỏ đang nằm sau nó. Nếu một tenant gửi rất nhiều job, tenant đó có thể chiếm phần lớn worker và hàng đợi ngay cả khi các thread vẫn được hệ điều hành lập lịch bình thường.

Giải pháp là chia công việc lớn thành những đơn vị nhỏ có thể tạm dừng và tiếp tục. Sau mỗi đơn vị, scheduler của ứng dụng có cơ hội chọn công việc khác. Kết hợp với hàng đợi có giới hạn, quota theo tenant, deadline và đo lường thời gian chờ, cách làm này giúp giảm thời gian chờ của job ngắn, hạn chế starvation và kiểm soát độ trễ khi tải tăng.

Trong quản lý tài nguyên runtime, đây là cách sử dụng CPU có kiểm soát: giới hạn thời gian một tác vụ chiếm worker, bảo đảm các tác vụ khác có cơ hội tiến triển và không tạo thêm backlog vượt ngân sách.

## 1. Công bằng CPU có nhiều lớp

Trước khi chọn thuật toán, cần xác định lớp nào đang cần công bằng.

| Lớp | Thành phần lập lịch | Đơn vị được chia cơ hội | Ví dụ giới hạn |
|---|---|---|---|
| Phần cứng / hệ điều hành | CPU scheduler | Thread có thể chạy | Scheduling policy, priority, CPU affinity |
| Container / cgroup | Kernel và runtime container | Nhóm process trong cgroup | CPU quota, period, CPU weight/shares |
| JVM / executor | Thread pool hoặc ForkJoinPool | Runnable task | Worker count, queue capacity, rejection policy |
| Ứng dụng | Task scheduler | Chunk, job hoặc request | Time slice, max items, deadline, cancellation |
| Đa tenant | Tenant-aware scheduler | Tenant hoặc customer | Round-robin, weighted fair queue, per-tenant quota |

Các lớp này phối hợp nhưng không thay thế nhau. Container có CPU limit giúp ngăn workload vượt ngân sách CPU của container; nó không bảo đảm tenant A và tenant B trong cùng ứng dụng được chia CPU theo tỷ lệ mong muốn. Một executor có số worker hữu hạn bảo vệ số thread; nó cũng không bảo đảm job ngắn không bị kẹt sau một job dài.

### 1.1. Thread scheduling không đồng nghĩa task fairness

Trên hệ điều hành phổ biến, thread đang chạy có thể bị preempt để thread khác được chạy. Điều đó giới hạn việc một thread chiếm CPU liên tục ở mức hệ điều hành, nhưng nếu một thread thực hiện vòng lặp dài thì worker đó vẫn đang bị chiếm bởi cùng một task. Các task khác trong queue của executor không thể chạy trên worker ấy cho đến khi task hiện tại trả quyền điều khiển.

Ví dụ, một pool có bốn worker. Bốn job lớn bắt đầu trước và mỗi job chạy tính toán trong 30 giây. Một request mới cần 20 ms CPU có thể phải chờ gần hết thời gian của một job lớn nếu không còn worker rảnh và ứng dụng không chia nhỏ job.

### 1.2. Throughput và fairness là hai mục tiêu khác nhau

Throughput đo lượng công việc hoàn thành trong một khoảng thời gian. Fairness xem xét cơ hội hoặc tỷ lệ phục vụ giữa các nhóm. Một scheduler tối ưu throughput có thể ưu tiên task lớn để giảm overhead chuyển đổi, nhưng điều đó có thể làm job ngắn chờ lâu. Một scheduler round-robin có thể tăng fairness nhưng thêm chi phí quản lý và chuyển tiếp task.

Thiết kế cần cân bằng:

- **Throughput**: số job hoặc work unit hoàn tất mỗi giây.
- **Latency**: thời gian từ lúc nhận đến lúc hoàn tất, đặc biệt p95/p99.
- **Fairness**: mỗi tenant hoặc lớp ưu tiên nhận được phần phục vụ tương xứng.
- **Utilization**: worker có việc để làm nhưng không bị tạo quá nhiều runnable task.
- **Overhead**: chi phí chia nhỏ, enqueue/dequeue, lưu checkpoint và chuyển tiếp.

Không có một thuật toán phù hợp mọi workload. Tác vụ CPU thuần, batch lớn, request tương tác và tenant có hạn mức khác nhau có thể cần chính sách riêng.

## 2. Chia nhỏ tác vụ (task chunking)

Chunking chia một công việc lớn thành nhiều đơn vị nhỏ. Mỗi chunk xử lý một phần dữ liệu hoặc một lượng công việc giới hạn, sau đó trả quyền điều khiển cho scheduler.

```mermaid
flowchart TD
    A[Nhận job dài] --> B[Tạo trạng thái tiếp tục / cursor]
    B --> C[Chạy một chunk có giới hạn]
    C --> D{Đã hoàn tất?}
    D -->|Có| E[Hoàn tất job và giải phóng trạng thái]
    D -->|Chưa| F[Đưa continuation về cuối hàng đợi]
    F --> G[Scheduler chọn job hoặc tenant khác]
    G --> C
```

Trạng thái tiếp tục có thể là chỉ số phần tử kế tiếp, offset file, cursor, partition đang xử lý hoặc một đối tượng giữ tiến độ. Chunk cần đủ độc lập để có thể dừng ở ranh giới an toàn mà không làm mất dữ liệu hoặc cập nhật một phần không nhất quán.

### 2.1. Chọn kích thước chunk

Có hai cách giới hạn phổ biến:

- **Giới hạn số lượng**: mỗi lượt xử lý tối đa N phần tử, record, pixel, message hoặc node.
- **Giới hạn thời gian**: mỗi lượt chạy đến khi hết một ngân sách thời gian, ví dụ vài mili giây, rồi tạo continuation.

Có thể kết hợp cả hai để tránh một phần tử đơn lẻ quá đắt làm chunk kéo dài quá mức và tránh vòng lặp xử lý các phần tử rất rẻ nhưng số lượng quá lớn.

Không có giá trị chunk cố định cho mọi hệ thống. Chunk quá lớn làm tăng thời gian chờ của job khác. Chunk quá nhỏ làm tăng chi phí enqueue/dequeue, scheduling, lưu/khôi phục trạng thái continuation và thao tác queue. Hãy đo thời gian chunk thực tế dưới tải đại diện, rồi điều chỉnh theo mục tiêu latency.

Một điểm bắt đầu thực nghiệm có thể là ngân sách khoảng 5–20 ms cho mỗi lượt CPU-bound, nhưng đây chỉ là khoảng thử nghiệm ban đầu, không phải quy tắc. Workload có chi phí mỗi phần tử biến động lớn nên dùng cả giới hạn thời gian và giới hạn số phần tử.

### 2.2. Ví dụ xử lý batch theo lát thời gian

Ví dụ sau minh họa một công việc có thể tiếp tục từ cursor. `scheduleContinuation` cần đưa lượt tiếp theo vào hàng đợi scheduler dùng chung; không chạy continuation đệ quy trên cùng stack.

```java
import java.util.concurrent.Executor;

final class BatchJob {
    private final Executor executor;
    private final long sliceNanos;
    private int cursor;
    private final int total;
    private volatile boolean cancelled;

    BatchJob(Executor executor, int total, long sliceNanos) {
        this.executor = executor;
        this.total = total;
        this.sliceNanos = sliceNanos;
    }

    void start() {
        executor.execute(this::runSlice);
    }

    void cancel() {
        cancelled = true;
    }

    private void runSlice() {
        long deadline = System.nanoTime() + sliceNanos;
        int processed = 0;
        int maxItemsPerSlice = 500;

        while (cursor < total && !cancelled
                && processed < maxItemsPerSlice
                && System.nanoTime() < deadline) {
            processItem(cursor);
            cursor++;
            processed++;
        }

        if (cancelled) {
            onCancelled();
        } else if (cursor < total) {
            scheduleContinuation();
        } else {
            onCompleted();
        }
    }

    private void scheduleContinuation() {
        executor.execute(this::runSlice);
    }

    private void processItem(int index) {
        // Thực hiện một đơn vị tính toán có thể hoàn tất độc lập.
    }

    private void onCompleted() { }
    private void onCancelled() { }
}
```

Đây là skeleton để giải thích chunking, không phải scheduler production hoàn chỉnh. Khi triển khai thật, cần bảo đảm chỉ có một lượt `runSlice()` của cùng job chạy tại một thời điểm; cursor phải được lưu/đọc an toàn; lỗi xử lý phải có chính sách retry hoặc fail; cancellation cần giải phóng trạng thái và tài nguyên; và `RejectedExecutionException` khi enqueue continuation phải được xử lý theo backpressure thay vì bỏ job.

Nếu nhiều worker chạy song song, continuation được enqueue ở cuối queue có thể cho task khác chạy trước. Đây là lợi ích của chunking, nhưng chỉ có hiệu quả nếu queue và scheduler không để một nhóm job liên tục đẩy task vào trước các nhóm khác.

### 2.3. Chunk phải có ranh giới nhất quán

Không phải công việc nào cũng có thể dừng ở bất kỳ lệnh nào. Hãy chọn checkpoint mà trạng thái có thể được lưu an toàn:

- Sau khi xử lý xong một record hoặc một batch record.
- Sau khi hoàn tất một partition hoặc một đoạn file.
- Sau khi commit một transaction nhỏ.
- Sau khi cập nhật cursor/checkpoint bền vững.
- Sau khi giải phóng buffer, lock hoặc connection lease của chunk hiện tại.

Không giữ connection database, lock hoặc direct buffer trong suốt một job dài nếu chunk hiện tại đã xong và công việc có thể tiếp tục sau đó. Giữ tài nguyên qua nhiều lượt làm giảm lợi ích của việc nhường worker và có thể gây cạn pool.

## 3. Cơ hội xử lý công bằng giữa các job

### 3.1. FIFO đơn thuần có giới hạn

FIFO xử lý theo thứ tự đến. Nó đơn giản và dễ dự đoán, nhưng không phải lúc nào cũng công bằng:

- Một tenant có thể gửi hàng nghìn job trước khi tenant khác gửi job.
- Một job dài ở đầu queue có thể tạo head-of-line blocking nếu nó không được chia nhỏ.
- Một nhóm job có thể chiếm queue capacity khiến nhóm khác bị reject.

Chunking giảm head-of-line blocking vì mỗi job trả quyền điều khiển sau một lát. Để bảo đảm công bằng giữa tenant, cần tổ chức queue theo tenant hoặc lớp dịch vụ, rồi chọn tenant theo chính sách rõ ràng.

### 3.2. Round-robin theo tenant

Round-robin duy trì một queue cho mỗi tenant và một danh sách tenant đang sẵn sàng. Mỗi lượt, scheduler lấy một chunk từ tenant hiện tại rồi đưa tenant đó về cuối danh sách nếu còn việc.

```mermaid
flowchart LR
    A[Queue tenant A] --> S[Scheduler]
    B[Queue tenant B] --> S
    C[Queue tenant C] --> S
    S --> W[Chạy một chunk]
    W --> R{Tenant còn việc?}
    R -->|Có| T[Đưa tenant về cuối vòng]
    R -->|Không| U[Đưa tenant khỏi danh sách sẵn sàng]
    T --> S
    U --> S
```

Ví dụ: A có 100 chunk, B có 2 chunk và C có 5 chunk. Nếu mỗi lượt phục vụ một chunk và tenant được quay vòng, B và C vẫn nhận cơ hội trong khi A còn nhiều việc. Khi B hết việc, scheduler chỉ quay giữa A và C.

Round-robin theo tenant khác với round-robin theo job. Nếu tenant A có 100 job và tenant B chỉ có một job, xếp mọi job vào một queue chung vẫn có thể khiến A chiếm nhiều lượt. Queue tenant giúp gom tải của cùng tenant vào một lượt chia sẻ.

### 3.3. Weighted round-robin và Deficit Round Robin

Không phải tenant nào cũng có entitlement bằng nhau. Một tenant trả phí cao hơn hoặc một lớp dịch vụ tương tác có thể được cấp trọng số lớn hơn. Weighted round-robin cấp nhiều lượt hơn cho nhóm có weight cao.

Với chi phí chunk không đồng đều, **Deficit Round Robin (DRR)** là một lựa chọn. Mỗi queue có một deficit counter. Mỗi vòng, scheduler cộng quantum theo weight vào deficit; khi chi phí ước lượng của chunk đầu queue không vượt deficit, chunk được chọn và chi phí bị trừ khỏi deficit. Phần deficit chưa dùng được giữ lại cho vòng sau.

Mô tả đơn giản:

```text
for each tenant in cyclic order:
    deficit[tenant] += quantum * weight[tenant]

    while tenant.queue is not empty:
        cost = estimatedCost(tenant.queue.peek())
        if cost > deficit[tenant]:
            break

        chunk = tenant.queue.remove()
        deficit[tenant] -= cost
        dispatch(chunk)
```

Trong CPU scheduler của ứng dụng, chi phí chunk thường chỉ ước lượng được từ lịch sử. Có thể dùng số record, kích thước input, số pixel hoặc thời gian CPU trung bình làm cost proxy. Nếu chi phí thực tế biến động mạnh, nên giới hạn mỗi lượt bằng time slice và cập nhật estimate dần theo quan sát.

### 3.4. Fairness theo lớp ưu tiên

Một hệ thống có thể chia queue thành interactive, normal và background. Request tương tác thường cần latency thấp; batch có thể chờ lâu hơn. Tuy nhiên, ưu tiên tuyệt đối cho interactive có thể làm background starvation khi tải tương tác luôn cao.

Các cách hạn chế starvation:

- Dành một phần worker hoặc quota tối thiểu cho background.
- Dùng weighted fair scheduling thay vì ưu tiên tuyệt đối.
- Aging: tăng dần effective priority của job khi thời gian chờ tăng.
- Đặt deadline và chính sách bỏ hoặc giảm mức ưu tiên khi job đã quá hạn.
- Giới hạn số job đồng thời của từng tenant hoặc lớp.

Không nên dùng thread priority như cơ chế fairness chính. Priority của Java thread chỉ là gợi ý cho JVM/hệ điều hành và hành vi phụ thuộc nền tảng; nó không thay thế scheduler theo tenant hoặc job.

## 4. Những cơ chế không tự bảo đảm fairness ở cấp ứng dụng

### 4.1. `Thread.yield()`

`Thread.yield()` chỉ là gợi ý cho scheduler rằng thread hiện tại sẵn sàng nhường CPU. JVM hoặc hệ điều hành có thể bỏ qua gợi ý này. Nó không bảo đảm thread khác sẽ chạy, không chuyển task sang cuối queue của executor và không giới hạn thời gian một job chiếm worker.

Vì vậy, không nên sửa vòng lặp CPU dài bằng cách gọi `Thread.yield()` sau mỗi phần tử rồi kỳ vọng fairness giữa request. Hãy chia task thành chunk và đưa continuation về scheduler.

### 4.2. `Thread.sleep()`

`Thread.sleep()` làm thread tạm ngừng chạy trong khoảng thời gian yêu cầu (có thể dài hơn do scheduler). Nó không phải thuật toán phân phối công việc. Dùng sleep để tạo fairness thường làm giảm utilization, tăng latency và khó dự đoán.

Sleep phù hợp cho delay có chủ đích hoặc backoff trong một số luồng điều khiển, không phải thay thế chunking hay queue scheduling.

### 4.3. ForkJoinPool và work stealing

ForkJoinPool hỗ trợ chia nhỏ task và work stealing để tăng khả năng sử dụng worker khi có nhiều công việc độc lập. Đây là công cụ tốt cho nhiều workload parallel computation, nhưng work stealing tối ưu tiến triển và utilization; nó không mặc nhiên bảo đảm mỗi tenant có tỷ lệ CPU hoặc thời gian chờ như nhau.

Nếu cần fairness theo tenant, hãy đặt tenant-aware admission/scheduling ở lớp ứng dụng phía trước pool hoặc thiết kế queue riêng. Cũng cần tránh blocking I/O lâu trên worker của pool tính toán; blocking có thể làm giảm số worker khả dụng nếu không dùng cơ chế phù hợp.

## 5. Giới hạn tải để fairness có ý nghĩa

Fair scheduler không thể tạo thêm CPU. Nếu tổng nhu cầu liên tục cao hơn năng lực xử lý, hàng đợi sẽ tăng và mọi tenant đều có thể chờ lâu. Cần kết hợp fairness với admission control và backpressure.

### 5.1. Giới hạn số job và queue capacity

Đặt giới hạn:

- Tổng số job đang chạy.
- Số job đang chờ toàn hệ thống.
- Số job đồng thời và số phần tử queue cho từng tenant.
- Kích thước payload hoặc chi phí ước lượng tối đa.
- Số chunk continuation đang chờ.

Queue không giới hạn chỉ chuyển quá tải thành độ trễ và bộ nhớ tăng dần. Queue có giới hạn buộc hệ thống phải quyết định reject, defer, drop hoặc yêu cầu caller retry.

### 5.2. Backpressure và rejection

Khi queue đầy, có thể:

- Trả lỗi quá tải có thể retry với backoff.
- Trả trạng thái accepted nhưng đưa job vào durable queue có giới hạn.
- Làm chậm producer bằng cơ chế demand/flow control.
- Giảm tốc độ nhận job từ tenant đang vượt quota.
- Hủy hoặc gộp công việc cũ nếu semantics cho phép.

Không dùng caller-runs một cách vô thức. `CallerRunsPolicy` có thể làm thread nhận request thực hiện luôn công việc CPU nặng, gây tăng latency ở tầng HTTP hoặc làm cạn request thread pool. Chỉ dùng nếu đây là một phần của thiết kế backpressure đã được đánh giá.

### 5.3. Deadline và cancellation

Mỗi job tương tác nên có deadline. Khi hết hạn, scheduler có thể ngừng cấp thêm chunk và đánh dấu job canceled/expired. Job CPU-bound cần kiểm tra cancellation tại ranh giới chunk hoặc checkpoint; một cờ cancel không thể tự dừng vòng lặp nếu code không đọc cờ.

Dùng `System.nanoTime()` để đo khoảng thời gian và deadline tương đối trong tiến trình. Không dùng `currentTimeMillis()` để đo thời lượng vì đồng hồ tường có thể bị điều chỉnh.

Ví dụ kiểm tra deadline:

```java
final class WorkContext {
    private final long deadlineNanos;
    private volatile boolean cancelled;

    WorkContext(long timeoutNanos) {
        this.deadlineNanos = System.nanoTime() + timeoutNanos;
    }

    boolean shouldStop() {
        return cancelled || System.nanoTime() >= deadlineNanos
                || Thread.currentThread().isInterrupted();
    }

    void cancel() {
        cancelled = true;
    }
}
```

Đối với timeout rất dài hoặc phép tính có thể vượt giới hạn biểu diễn, cần tính deadline theo cách tránh overflow và xác định semantics khi job bắt đầu sau khi deadline đã qua. Đoạn code trên minh họa trường hợp timeout ngắn trong cùng tiến trình.

## 6. Thiết kế scheduler công bằng theo tenant

Một scheduler tenant-aware có thể được tổ chức thành các thành phần:

1. **Admission controller** kiểm tra quota, queue capacity và deadline trước khi nhận job.
2. **Per-tenant queue** lưu job hoặc chunk của từng tenant.
3. **Ready-tenant ring** chứa tenant có việc đang chờ.
4. **Policy selector** chọn tenant theo round-robin, weighted round-robin hoặc DRR.
5. **Worker pool** chạy chunk trong giới hạn thời gian và số lượng.
6. **Completion coordinator** nhận kết quả, lưu checkpoint, enqueue continuation hoặc kết thúc job.
7. **Metrics** ghi nhận queue wait, CPU time, chunk duration, reject, cancel và tỷ lệ phục vụ.

Ví dụ luồng điều phối:

```mermaid
flowchart TD
    A[Request / Job đến] --> B[Admission control]
    B -->|Vượt quota hoặc queue đầy| C[Reject / defer / backpressure]
    B -->|Được nhận| D[Per-tenant queue]
    D --> E[Fair selector]
    E --> F[Worker chạy một chunk]
    F --> G[Completion coordinator]
    G --> H{Còn việc và chưa hết hạn?}
    H -->|Có| D
    H -->|Không| I[Complete / cancel / fail]
    F --> J[Metrics và checkpoint]
    J --> G
```

### 6.1. Tránh enqueue tenant trùng lặp

Nếu một tenant có nhiều chunk đến cùng lúc, không nên thêm tenant đó vào ready ring nhiều lần. Duy trì trạng thái `scheduled` hoặc `inReadyRing` để bảo đảm mỗi tenant chỉ xuất hiện một lần trong vòng quay. Khi worker lấy chunk cuối cùng và queue rỗng, xóa tenant khỏi ready ring; nếu có chunk mới trong lúc đó, phải đồng bộ việc kiểm tra queue và cập nhật trạng thái.

### 6.2. Chỉ một nơi quyết định lượt tiếp theo

Nếu nhiều worker tự thêm tenant hoặc job vào ready ring mà không có cơ chế đồng bộ, có thể xảy ra mất tín hiệu, tenant bị thêm trùng hoặc queue có việc nhưng không được schedule. Có thể dùng một dispatcher thread, lock ngắn quanh thao tác queue, hoặc cấu trúc concurrent được thiết kế cho state transition này.

Không giữ lock scheduler trong lúc thực thi chunk. Lock chỉ nên bao quanh việc chọn tenant, lấy chunk và cập nhật ready state; phần tính toán chạy ngoài lock.

### 6.3. Một chunk mỗi lượt và giới hạn in-flight

Sau khi chọn tenant, scheduler nên dispatch một chunk hoặc một lượng công việc giới hạn rồi đưa tenant về cuối vòng nếu còn việc. Cần giới hạn số chunk in-flight của mỗi tenant để tenant có nhiều worker không chiếm hết pool.

Nếu cho phép nhiều chunk của cùng tenant chạy đồng thời, fairness phải được tính trên tổng concurrency và CPU time của tenant, không chỉ số lượt scheduler chọn tenant. Một tenant có thể chiếm 8 worker trong khi tenant khác chỉ có một chunk nếu không có per-tenant in-flight limit.

## 7. Công bằng có trọng số và quota

### 7.1. Weighted share

Giả sử ba tenant có weight lần lượt là 1, 2 và 1. Khi cả ba đều liên tục có việc, scheduler có thể hướng tới tỷ lệ lượt hoặc CPU service xấp xỉ 1:2:1. Tỷ lệ thực tế còn phụ thuộc chi phí chunk, số worker, giới hạn container và thời gian chờ I/O.

Không nên nhầm weight với hard quota. Weight là tỷ lệ chia sẻ tương đối khi các queue cùng có việc; hard quota là mức tối đa tenant không được vượt. Một tenant có weight cao nhưng chỉ có ít việc sẽ không cần dùng hết share.

### 7.2. Per-tenant concurrency limit

Giới hạn số chunk chạy đồng thời của từng tenant giúp ngăn một tenant chiếm hết worker. Ví dụ, hệ thống có 16 worker nhưng giới hạn mỗi tenant tối đa 4 chunk in-flight. Với nhiều tenant, worker vẫn có thể được dùng đầy đủ; với một tenant duy nhất, giới hạn 4 có thể làm giảm utilization nếu không có workload khác. Vì vậy, chọn limit dựa trên fairness mục tiêu và mức cô lập mong muốn.

### 7.3. Token bucket cho admission rate

Token bucket giới hạn tốc độ nhận job hoặc CPU work units trong một khoảng thời gian. Tenant được cấp token theo rate và burst capacity. Mỗi job tiêu thụ token dựa trên cost estimate; khi hết token, job phải chờ hoặc bị từ chối.

Token bucket kiểm soát admission rate, không tự phân chia worker công bằng sau khi job đã được nhận. Nên kết hợp với per-tenant queue và fair selector.

## 8. Đo fairness và phát hiện starvation

Không thể đánh giá fairness chỉ bằng CPU usage tổng. Cần thu thập theo job, tenant và lớp dịch vụ:

| Metric | Ý nghĩa |
|---|---|
| Queue wait time | Thời gian từ lúc enqueue đến lúc chunk bắt đầu chạy |
| Chunk duration | Thời gian CPU/elapsed của mỗi lượt chunk |
| CPU time per tenant | Lượng CPU time được phục vụ cho từng tenant |
| Completed work units | Số đơn vị công việc hoàn thành theo tenant |
| In-flight chunks | Số chunk đang chạy đồng thời |
| Queue depth / oldest age | Độ sâu queue và tuổi job chờ lâu nhất |
| Reject / timeout / cancel | Mức quá tải và số job không được phục vụ |
| p95/p99 job latency | Đuôi độ trễ của toàn bộ job theo tenant/lớp |
| Starvation duration | Thời gian tenant/job có việc nhưng không được chọn |

### 8.1. So sánh entitlement với mức phục vụ

Nếu mọi tenant có quyền ngang nhau và đều có backlog liên tục, có thể so sánh CPU service hoặc work units giữa tenant. Nếu tenant có weight khác nhau, cần chuẩn hóa mức phục vụ theo entitlement. Không nên so số job hoàn thành trực tiếp khi mỗi job có chi phí CPU khác nhau.

Chỉ số Jain fairness index có thể dùng để quan sát độ cân bằng giữa các nhóm có cùng entitlement:

\[
J(x_1,\ldots,x_n)=\frac{(\sum_{i=1}^{n}x_i)^2}{n\sum_{i=1}^{n}x_i^2}
\]

Giá trị gần 1 biểu thị phân phối tương đối cân bằng; giá trị thấp hơn biểu thị chênh lệch lớn hơn. Với weight khác nhau, hãy chuẩn hóa service theo entitlement trước khi so sánh và chỉ tính trên các tenant có nhu cầu liên tục trong cùng cửa sổ đo. Chỉ số này không thay thế việc kiểm tra latency và starvation của từng job.

### 8.2. Dùng JFR và metric ứng dụng

Java Flight Recorder có thể giúp quan sát CPU sample, thread state, execution hot spot, lock contention và các khoảng thread bị block. Metric ứng dụng cần bổ sung queue wait, chunk duration, tenant id ở dạng nhãn có kiểm soát và số work unit hoàn tất.

Tránh dùng tenant ID có cardinality không giới hạn làm label trong hệ thống metrics nếu số tenant lớn. Có thể dùng nhóm tenant, top-N, histogram tổng hợp hoặc log/trace có sampling để tránh làm chính hệ thống giám sát quá tải.

### 8.3. Phân biệt starvation với CPU throttling

Nếu một tenant không được chọn dù worker còn rảnh hoặc queue của tenant không được schedule, đó có thể là lỗi scheduler. Nếu tất cả tenant đều có queue wait cao, CPU usage chạm quota và cgroup throttling tăng, nguyên nhân có thể là container thiếu CPU budget. Nếu CPU usage thấp nhưng queue wait cao, hãy kiểm tra lock contention, blocking I/O, worker pool cạn hoặc scheduler không dispatch.

## 9. Ví dụ tình huống thực tế

Một dịch vụ xử lý báo cáo cho nhiều khách hàng. Tenant A gửi một báo cáo lớn gồm hàng triệu record; tenant B gửi một báo cáo nhỏ; tenant C gửi các request tương tác ngắn. Nếu mỗi báo cáo chạy trọn vẹn trên một worker, các worker có thể bị chiếm bởi job A trong thời gian dài.

Thiết kế cải thiện:

1. Tách báo cáo thành chunk theo số record và time budget.
2. Mỗi tenant có queue riêng và giới hạn số job/chunk in-flight.
3. Scheduler luân phiên tenant, hoặc dùng weight nếu entitlement khác nhau.
4. Sau mỗi chunk, lưu cursor và enqueue continuation ở cuối lượt tenant.
5. Request tương tác có deadline ngắn và queue riêng có trọng số cao hơn, nhưng vẫn dành share tối thiểu cho batch.
6. Khi queue đầy, admission controller trả overload hoặc làm chậm producer.
7. Theo dõi queue wait, CPU time, p99 latency và starvation duration theo tenant.

Ví dụ minh họa khi cả ba tenant đều có backlog và mỗi lượt là một chunk tương đương:

| Lượt | Tenant được phục vụ | Trạng thái sau lượt |
|---:|---|---|
| 1 | A | A còn nhiều chunk, đưa về cuối vòng |
| 2 | B | B có thể hoàn tất, rời vòng nếu hết việc |
| 3 | C | C còn việc, đưa về cuối vòng |
| 4 | A | A tiếp tục một chunk |
| 5 | C | C tiếp tục nếu còn việc |
| 6 | A | A tiếp tục khi B đã hết backlog |

Với weighted scheduling, số lượt có thể khác nhưng vẫn phải thể hiện rõ entitlement. Điều quan trọng là tenant A không giữ một worker trong toàn bộ thời gian của báo cáo lớn; B và C có cơ hội được xử lý giữa các chunk của A.

## 10. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Một task CPU chạy vòng lặp hàng chục giây | Job ngắn chờ worker rảnh | Chia thành chunk có checkpoint |
| Gọi `Thread.yield()` trong vòng lặp và kỳ vọng fairness | Không có bảo đảm task khác được chạy | Enqueue continuation qua scheduler |
| Một queue chung cho mọi tenant | Tenant gửi nhiều job chiếm nhiều lượt | Queue theo tenant và fair selector |
| Chunk quá nhỏ | Overhead scheduling lớn | Đo duration và điều chỉnh time slice |
| Chunk quá lớn | Head-of-line blocking và p99 cao | Giới hạn thời gian/số phần tử mỗi chunk |
| Queue không giới hạn | Heap tăng và latency kéo dài | Capacity, reject và backpressure |
| Ưu tiên tuyệt đối cho request tương tác | Batch có thể starvation | Weighted share, aging hoặc minimum service |
| Không giới hạn in-flight theo tenant | Một tenant chiếm nhiều worker | Per-tenant concurrency limit |
| Cancel chỉ đánh dấu cờ nhưng task không kiểm tra | CPU tiếp tục bị tiêu thụ | Check cancellation tại checkpoint |
| Giữ connection/lock qua nhiều chunk | Pool cạn hoặc lock contention | Release resource tại ranh giới chunk |
| Chỉ nhìn CPU usage tổng | Không thấy tenant nào chờ lâu | Metric queue wait và CPU time theo nhóm |
| Nhầm CPU quota với fairness nội bộ | Tenant vẫn tranh chấp trong container | Phối hợp cgroup limit và app scheduler |

## 11. Quy trình triển khai và tinh chỉnh

1. **Đo baseline**: xác định thời gian job, phân phối kích thước job, CPU time, queue wait, p95/p99 và số tenant có backlog.
2. **Xác định đơn vị chunk**: chọn checkpoint có thể dừng an toàn; đo cost trung bình và độ biến động.
3. **Đặt time slice và max items**: bắt đầu với ngân sách nhỏ, kiểm tra overhead và latency dưới tải.
4. **Tổ chức queue**: tách theo tenant hoặc class; thêm ready ring và tránh tenant trùng lặp.
5. **Chọn policy**: round-robin khi entitlement ngang nhau; weighted round-robin/DRR khi cần chia sẻ có trọng số.
6. **Đặt giới hạn**: queue capacity, per-tenant in-flight, admission rate, deadline và cancellation.
7. **Xác định cleanup**: mỗi chunk giải phóng lock, connection, buffer và permit trước khi yield; continuation mang theo trạng thái tối thiểu cần thiết.
8. **Kiểm thử fairness**: chạy một tenant với job cực lớn cùng lúc với nhiều tenant có job nhỏ; xác nhận job nhỏ bắt đầu và hoàn tất trong giới hạn mục tiêu.
9. **Kiểm thử quá tải**: tăng offered load vượt capacity; xác nhận queue không tăng vô hạn, reject/backpressure hoạt động và hệ thống phục hồi sau đỉnh tải.
10. **Theo dõi production**: giám sát queue wait, chunk duration, CPU throttling, p99, reject và starvation; điều chỉnh theo dữ liệu thực tế.

## Kết luận

Chia nhỏ tác vụ dài giúp worker trả quyền điều khiển thường xuyên để scheduler có thể chọn công việc khác. Fairness thực sự cần được thiết kế ở đúng lớp: thread scheduler chia CPU giữa thread; cgroup giới hạn container; executor quản lý worker; scheduler ứng dụng phân phối chunk giữa job và tenant.

Hãy chọn checkpoint an toàn, giới hạn chunk theo thời gian và số lượng, đưa continuation về cuối lượt, tổ chức queue theo tenant khi cần, áp dụng trọng số/quota phù hợp và đặt backpressure cho backlog. Đo queue wait, CPU time, p95/p99 và starvation để xác nhận các nhóm thực sự nhận được cơ hội xử lý công bằng. `Thread.yield()` hoặc CPU limit riêng lẻ không thay thế được một scheduler ở cấp ứng dụng.
