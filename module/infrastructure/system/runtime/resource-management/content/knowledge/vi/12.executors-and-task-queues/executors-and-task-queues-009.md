# Tác vụ định kỳ chạy chậm, ném lỗi và chồng lấn lịch thực thi

## Mục tiêu

Tác vụ định kỳ thường dùng để làm mới cache, đồng bộ dữ liệu, kiểm tra trạng thái phụ thuộc, dọn dữ liệu hết hạn hoặc tổng hợp metric. Khi tác vụ chạy lâu hơn chu kỳ, ném exception hoặc được đăng ký nhiều lần, hệ thống có thể bị trễ lịch, bỏ lỡ lần chạy, tích lũy công việc hoặc thực hiện cùng một nghiệp vụ nhiều lần.

Java cung cấp ScheduledExecutorService để lập lịch tác vụ một lần hoặc lặp lại. Hai chế độ định kỳ quan trọng là scheduleAtFixedRate() và scheduleWithFixedDelay(). Chọn sai chế độ hoặc không quản lý lỗi có thể khiến tác vụ ngừng chạy mà không được phát hiện.

Sau bài học, người học có thể:

- Phân biệt fixed-rate và fixed-delay.
- Dự đoán hành vi khi thời gian chạy dài hơn chu kỳ.
- Hiểu vì sao exception thoát khỏi periodic task làm các lần chạy sau bị hủy.
- Phân biệt việc một periodic task tự chồng lấn với các nguồn overlap do đăng ký trùng hoặc handoff bất đồng bộ.
- Thiết kế xử lý lỗi, cancellation, timeout và shutdown cho tác vụ định kỳ.
- Theo dõi task duration, schedule lag, failure và số lần chạy bị bỏ lỡ.
- Bảo đảm tác vụ an toàn khi retry hoặc chạy trên nhiều instance ứng dụng.

Các đoạn Java dưới đây tập trung vào cơ chế lập lịch và xử lý lỗi. Những hàm như refreshCache(), recordFailure() hoặc log.warn() đại diện cho logic và hệ thống metric của ứng dụng; cần thay bằng implementation thực tế. Các import không liên quan trực tiếp tới điểm đang giải thích có thể được lược bỏ.

## 1. ScheduledExecutorService và periodic task

ScheduledExecutorService mở rộng ExecutorService, cung cấp các phương thức lập lịch theo thời gian:

- schedule() chạy một lần sau một khoảng delay.
- scheduleAtFixedRate() chạy lặp theo nhịp cố định.
- scheduleWithFixedDelay() chạy lặp với một khoảng delay tính từ lúc lần chạy trước kết thúc.

Ví dụ tạo scheduler:

~~~java
ScheduledExecutorService scheduler =
    Executors.newScheduledThreadPool(2);
~~~

Scheduler có hai worker thread để thực thi các task đã đến hạn. Số worker quyết định bao nhiêu task độc lập có thể chạy đồng thời; nó không làm một periodic task duy nhất tự chạy song song với chính nó.

ScheduledThreadPoolExecutor là implementation phổ biến. Nó dùng hàng đợi delay để giữ các task chưa đến thời điểm chạy. Nếu một task đang chạy lâu, task khác có thể phải chờ worker trống dù thời điểm đến hạn đã qua.

## 2. Fixed-rate: giữ nhịp theo thời điểm dự kiến

scheduleAtFixedRate(task, initialDelay, period, unit) lập lịch lần chạy đầu sau initialDelay, sau đó dùng nhịp period tính từ thời điểm dự kiến của lần chạy trước.

Ví dụ:

~~~java
scheduler.scheduleAtFixedRate(
    this::refreshMetrics,
    0,
    10,
    TimeUnit.SECONDS
);
~~~

Ý nghĩa: lần đầu được lên lịch ngay sau delay 0; các lần tiếp theo có nhịp mục tiêu 10 giây.

Giả sử task bắt đầu ở giây 0, 10, 20, 30. Nếu lần chạy tại giây 10 mất 14 giây, lần chạy kế tiếp không thể bắt đầu tại giây 20 vì lần trước vẫn đang chạy. Nó sẽ bắt đầu muộn ngay khi lần trước kết thúc và worker có thể thực thi, rồi tiếp tục theo lịch cố định.

### Task chậm hơn period

Với cùng một periodic task được đăng ký một lần, các lần thực thi liên tiếp không chồng lấn. Nếu một lần chạy lâu hơn period:

- Lần tiếp theo bị trễ so với thời điểm dự kiến.
- Khi task hoàn tất, lần đến hạn tiếp theo có thể chạy sớm ngay sau đó để bắt kịp nhịp.
- Không có nhiều bản sao của cùng periodic task được chạy đồng thời bởi scheduler.

Đây là hành vi quan trọng của ScheduledThreadPoolExecutor và hợp đồng ScheduledExecutorService: các lần thực thi liên tiếp của cùng periodic task không overlap; tác động bộ nhớ của lần trước được đảm bảo nhìn thấy ở lần sau theo quan hệ happens-before.

Fixed-rate phù hợp khi nhịp thời gian mục tiêu quan trọng, chẳng hạn lấy mẫu metric mỗi 10 giây. Tuy nhiên, nếu task thường xuyên chạy lâu hơn period, nó có thể chạy gần như liên tục và không còn khoảng nghỉ giữa các lần.

## 3. Fixed-delay: chờ sau khi lần trước hoàn tất

scheduleWithFixedDelay(task, initialDelay, delay, unit) lập lịch lần chạy tiếp theo sau khi lần chạy trước kết thúc và đã qua một khoảng delay.

Ví dụ:

~~~java
scheduler.scheduleWithFixedDelay(
    this::refreshCache,
    0,
    10,
    TimeUnit.SECONDS
);
~~~

Nếu refreshCache() mất 14 giây và delay là 10 giây, lần tiếp theo bắt đầu khoảng 10 giây sau khi lần trước kết thúc. Khoảng cách giữa thời điểm bắt đầu hai lần chạy sẽ xấp xỉ 24 giây.

Fixed-delay phù hợp khi:

- Mỗi lần chạy cần hoàn tất trước khi bắt đầu lần kế tiếp.
- Thời gian xử lý biến động và cần có khoảng nghỉ sau mỗi lần.
- Không cần giữ nhịp theo đồng hồ cố định.
- Muốn tránh chạy dồn liên tiếp sau một lần bị trễ dài.

### So sánh nhanh

| Tiêu chí | Fixed-rate | Fixed-delay |
| --- | --- | --- |
| Mốc tính lần tiếp theo | Nhịp dự kiến từ lần chạy trước | Thời điểm kết thúc lần trước |
| Khi task lâu hơn chu kỳ | Lần sau trễ; có thể chạy sớm để bắt nhịp | Lần sau chờ đủ delay sau khi task kết thúc |
| Khoảng nghỉ sau task | Có thể gần 0 khi đang trễ lịch | Bằng delay đã cấu hình |
| Phù hợp | Công việc cần nhịp định kỳ ổn định | Công việc cần thời gian nghỉ sau mỗi lần |

Không có chế độ nào tự giải quyết task chạy vô hạn. Cả hai đều cần timeout, cancellation và chính sách shutdown phù hợp.

## 4. Một periodic task không tự chồng lấn chính nó

Một hiểu nhầm phổ biến là nếu dùng pool có nhiều thread và period ngắn hơn thời gian chạy, scheduleAtFixedRate() sẽ khởi chạy bản sao mới trên thread khác trước khi bản trước kết thúc.

Điều này không xảy ra với cùng một periodic task được đăng ký một lần qua ScheduledExecutorService: các lần chạy liên tiếp không overlap. Scheduler có thể dùng worker khác cho lần sau, nhưng chỉ sau khi lần trước đã hoàn tất.

Ví dụ:

~~~java
ScheduledExecutorService scheduler =
    Executors.newScheduledThreadPool(4);

ScheduledFuture<?> future =
    scheduler.scheduleAtFixedRate(
        this::reconcile,
        0,
        1,
        TimeUnit.SECONDS
    );
~~~

Dù pool có bốn worker, reconcile trong cùng future không chạy đồng thời với chính nó. Ba worker còn lại có thể thực thi các task khác đã đến hạn.

### Khi nào overlap vẫn xảy ra?

Overlap có thể xuất hiện nếu:

1. Cùng một nghiệp vụ được đăng ký nhiều lần, ví dụ mỗi lần khởi tạo component lại gọi scheduleAtFixedRate().
2. Có nhiều scheduler hoặc nhiều instance ứng dụng cùng lập lịch một công việc.
3. Periodic task chỉ submit công việc sang executor khác rồi trả về; scheduler thấy lần chạy đã kết thúc trong khi công việc thật vẫn đang chạy.
4. Một lần chạy tạo các child task bất đồng bộ và lần định kỳ sau bắt đầu trước khi child task hoàn tất.
5. Nhiều entry hoặc trigger độc lập gọi cùng một method nghiệp vụ.

Phải phân biệt thời gian chạy của Runnable do scheduler quản lý với thời gian sống của công việc bất đồng bộ mà Runnable khởi tạo.

## 5. Handoff bất đồng bộ có thể tạo overlap

Ví dụ sau không bảo đảm các lần refreshAsync() hoàn tất tuần tự:

~~~java
scheduler.scheduleAtFixedRate(
    () -> workerExecutor.submit(this::refreshData),
    0,
    5,
    TimeUnit.SECONDS
);
~~~

Runnable của scheduler chỉ submit task rồi kết thúc nhanh. Nếu refreshData() mất 12 giây trong khi lịch lặp mỗi 5 giây, worker executor có thể nhận nhiều task refresh cùng lúc hoặc xếp chúng trong queue. Đây là overlap của công việc thực tế, dù periodic Runnable không overlap.

### Cách 1: chạy trực tiếp trong periodic task

Nếu công việc có thể chạy trên scheduler worker, gọi trực tiếp:

~~~java
scheduler.scheduleWithFixedDelay(
    this::refreshData,
    0,
    5,
    TimeUnit.SECONDS
);
~~~

Scheduler chỉ lên lịch lần tiếp theo sau khi refreshData() kết thúc và đã qua delay.

### Cách 2: dùng guard khi cần handoff

Nếu phải submit sang executor khác, dùng trạng thái để bảo đảm chỉ có một lần đang chạy:

~~~java
private final AtomicBoolean running = new AtomicBoolean();

private void triggerRefresh() {
    if (!running.compareAndSet(false, true)) {
        recordSkippedRun();
        return;
    }

    try {
        workerExecutor.submit(() -> {
            try {
                refreshData();
            } finally {
                running.set(false);
            }
        });
    } catch (RejectedExecutionException e) {
        running.set(false);
        recordRejectedRun(e);
    }
}
~~~

Guard phải được nhả trong finally của task thực tế, không phải ngay sau submit(). Nếu executor từ chối task, trạng thái cũng phải được khôi phục. Trong hệ thống phức tạp hơn, nên quản lý trạng thái bằng một abstraction có ownership và cancellation rõ ràng.

Ví dụ trên giả định task được phép bắt đầu và đi tới finally. Nếu task có thể bị cancel hoặc bị loại khỏi queue trước khi chạy, finally bên trong Runnable sẽ không được thực thi; owner phải xử lý đường cancellation đó để giải phóng guard và các tài nguyên đã giữ.

### Bỏ qua hay xếp hàng lần chạy bị trễ?

Khi một lần chạy đang hoạt động, lần trigger tiếp theo có thể:

- Bỏ qua và ghi metric skipped.
- Gộp nhiều trigger thành một lần chạy mới nhất.
- Xếp hàng một lần chạy, nhưng phải giới hạn queue.
- Đợi theo một timeout có giới hạn.

Không xếp hàng vô hạn các lần refresh giống nhau. Nếu công việc chỉ cần trạng thái mới nhất, bỏ qua hoặc coalesce trigger thường tốt hơn chạy bù mọi lần đã trễ.

## 6. Exception làm periodic execution bị dừng

Đây là quy tắc dễ bị bỏ sót nhất: nếu một lần thực thi của periodic task kết thúc bằng exception, các lần thực thi tiếp theo của task đó bị suppressed.

Ví dụ:

~~~java
scheduler.scheduleAtFixedRate(
    () -> {
        refreshCache(); // Nếu ném RuntimeException, lịch lặp dừng.
    },
    0,
    30,
    TimeUnit.SECONDS
);
~~~

Nếu refreshCache() ném exception thoát ra ngoài Runnable, ScheduledFuture hoàn tất ở trạng thái exceptional. Scheduler không tự thử lại lần định kỳ tiếp theo.

Điều này khác với một task một lần được lập lịch bằng schedule(): task một lần kết thúc bằng exception vẫn chỉ là một lần chạy thất bại; không có chu kỳ tiếp theo để bị suppressed.

### Vì sao lỗi có thể khó phát hiện?

Periodic task không nhất thiết in exception ra console theo cách ứng dụng mong đợi. ScheduledFuture lưu exception và trạng thái hoàn tất. Nếu ứng dụng không giữ future, không quan sát failure và không có metric, tác vụ có thể ngừng chạy âm thầm.

Một dấu hiệu thường gặp là log của lần chạy cuối xuất hiện bình thường, sau đó không còn log thành công hoặc thất bại nữa. Cần theo dõi last-start, last-success, last-failure và trạng thái future.

### Quan sát lỗi qua ScheduledFuture

~~~java
ScheduledFuture<?> future =
    scheduler.scheduleAtFixedRate(
        this::refreshCache,
        0,
        30,
        TimeUnit.SECONDS
    );
~~~

Với periodic future, isDone() trở thành true khi task bị cancel hoặc kết thúc exceptional. Gọi get() trước khi future kết thúc sẽ chờ; khi task kết thúc exceptional, get() ném ExecutionException với cause là exception gốc. Không gọi get() trên periodic future đang hoạt động từ thread cần tiếp tục xử lý vì lời gọi có thể block vô thời hạn.

Có thể kiểm tra future từ health monitor hoặc một thread giám sát riêng:

~~~java
if (future.isDone() && !future.isCancelled()) {
    try {
        future.get();
    } catch (ExecutionException e) {
        reportPeriodicFailure(e.getCause());
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
    }
}
~~~

Nếu ứng dụng muốn tự phục hồi bằng cách đăng ký lại task, cần tránh tạo lịch trùng và phải áp dụng backoff, giới hạn retry cùng lifecycle cleanup.

## 7. Xử lý exception theo chính sách rõ ràng

Không phải exception nào cũng nên được xử lý giống nhau. Phân loại:

- **Lỗi tạm thời**: timeout downstream, kết nối tạm mất hoặc rate limit. Có thể ghi nhận, áp dụng backoff và tiếp tục chu kỳ sau nếu nghiệp vụ cho phép.
- **Lỗi dữ liệu hoặc cấu hình**: dữ liệu không hợp lệ, thiếu credential hoặc cấu hình sai. Có thể cần dừng task và cảnh báo thay vì lặp lỗi liên tục.
- **Lỗi lập trình**: invariant bị vi phạm hoặc NullPointerException ngoài dự kiến. Nên làm failure hiển thị rõ, tránh nuốt lỗi để hệ thống tiếp tục ở trạng thái không đúng.
- **Interrupt/cancellation**: tín hiệu dừng phải được tôn trọng và truyền tiếp theo hợp đồng.

### Bắt lỗi có chọn lọc

Ví dụ giữ periodic task tiếp tục chạy khi gặp lỗi tạm thời:

~~~java
private void refreshSafely() {
    try {
        refreshCache();
    } catch (TransientRefreshException e) {
        recordFailure(e);
        log.warn("Cache refresh failed; next cycle may retry", e);
    }
}
~~~

Khi exception được xử lý bên trong Runnable và phương thức trả về bình thường, scheduler xem lần chạy đã hoàn tất bình thường và tiếp tục chu kỳ sau.

Chỉ bắt các loại lỗi mà ứng dụng biết cách xử lý. Không bắt Throwable hoặc nuốt mọi RuntimeException mà không log, metric hay chuyển trạng thái; điều đó có thể che lỗi nghiêm trọng và để dữ liệu sai tiếp tục lan truyền.

### Xử lý interruption

Nếu tác vụ bị interrupt trong lúc chờ:

~~~java
private void refreshSafely() {
    try {
        refreshFromRemote();
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
        throw new IllegalStateException(
            "Refresh interrupted during shutdown", e
        );
    } catch (TransientRefreshException e) {
        recordFailure(e);
    }
}
~~~

Ví dụ này coi interruption là tín hiệu dừng: khôi phục interrupt flag rồi để exception thoát ra, khiến periodic future kết thúc. Nếu ứng dụng cần một cơ chế cancellation khác, hãy biểu diễn rõ trạng thái dừng và hủy future theo owner; không tiếp tục chu kỳ như thể task thành công.

## 8. Đo duration, lag và skipped runs

Một periodic task cần được quan sát như một thành phần vận hành độc lập. Chỉ ghi log khi bắt đầu là chưa đủ để biết lịch có đang bị trễ hoặc đã ngừng chạy.

Các chỉ số nên theo dõi:

| Metric | Ý nghĩa |
| --- | --- |
| Run count | Tổng số lần bắt đầu thực thi |
| Success count | Số lần hoàn tất thành công |
| Failure count | Số lần thất bại |
| Duration | Thời gian thực thi mỗi lần |
| Schedule lag | Độ trễ so với thời điểm dự kiến |
| Last success timestamp | Thời điểm thành công gần nhất |
| Consecutive failures | Số lần lỗi liên tiếp |
| Skipped/coalesced count | Số trigger bị bỏ qua hoặc gộp |
| In-progress | Có tác vụ đang chạy hay không |
| Queue depth | Số task đang chờ trong executor |

Với fixed-rate, schedule lag có thể tính từ thời điểm bắt đầu thực tế trừ thời điểm bắt đầu dự kiến. Với fixed-delay, theo dõi khoảng nghỉ thực tế và thời điểm hoàn tất lần trước. Dùng đồng hồ monotonic như System.nanoTime() để đo duration; dùng wall clock cho timestamp hiển thị và tương quan log.

### Ví dụ đo thời gian thực thi

~~~java
private void runMeasured() {
    long start = System.nanoTime();
    recordStarted();
    try {
        refreshCache();
        recordSuccess();
    } catch (TransientRefreshException e) {
        recordFailure(e);
        log.warn("Transient refresh failure", e);
    } finally {
        long elapsed = System.nanoTime() - start;
        recordDurationNanos(elapsed);
    }
}
~~~

Đoạn mã chỉ xử lý exception tạm thời đã xác định. Lỗi không được xử lý sẽ thoát ra và dừng periodic future; duration vẫn được ghi trong finally.

### Cảnh báo khi task ngừng chạy

Đặt cảnh báo khi:

- Last success vượt quá ngưỡng cho phép.
- Consecutive failures tăng liên tục.
- Duration gần hoặc vượt period trong nhiều chu kỳ.
- Schedule lag tăng dần.
- Queue depth hoặc số task đang chạy vượt ngưỡng.
- ScheduledFuture chuyển sang done ngoài dự kiến.

Với tác vụ quan trọng, health check nên kiểm tra thời điểm thành công gần nhất, không chỉ kiểm tra scheduler thread còn sống.

## 9. Pool size và tác vụ định kỳ chặn nhau

ScheduledThreadPoolExecutor dùng corePoolSize để điều khiển số worker. Nếu pool chỉ có một thread và một task chạy lâu hoặc bị block, các task định kỳ khác có thể bị trễ dù chúng đã đến hạn.

Ví dụ:

~~~java
ScheduledExecutorService scheduler =
    Executors.newScheduledThreadPool(1);

scheduler.scheduleAtFixedRate(
    this::slowHealthCheck,
    0,
    5,
    TimeUnit.SECONDS
);

scheduler.scheduleAtFixedRate(
    this::publishMetrics,
    0,
    5,
    TimeUnit.SECONDS
);
~~~

Nếu slowHealthCheck chiếm worker trong 20 giây, publishMetrics có thể phải chờ. Cả hai task đều không overlap với chính periodic execution tương ứng, nhưng chúng cạnh tranh cùng một worker.

### Tách scheduler và worker

Có thể dùng scheduler nhỏ để kích hoạt công việc và executor khác để chạy phần nặng. Khi làm vậy, phải có guard, bounded queue hoặc coalescing để ngăn công việc bất đồng bộ chồng lấn như phần trước.

Không tạo một scheduler thread cho mỗi tác vụ nếu số lượng task lớn. Cân nhắc nhóm theo yêu cầu latency và isolation: task ngắn, task có I/O dài và task nặng CPU có thể cần executor khác nhau.

### Giới hạn của ScheduledThreadPoolExecutor

Trong ScheduledThreadPoolExecutor, maximumPoolSize không phải cơ chế tăng worker hữu ích như ở ThreadPoolExecutor với queue có giới hạn, vì executor dùng delayed work queue không giới hạn. Điều chỉnh corePoolSize và số scheduler phù hợp với số task độc lập cần chạy đồng thời.

Nếu task có thể block lâu, tách phần I/O hoặc xử lý nặng sang executor được quản lý riêng. Luôn giới hạn queue và concurrency ở executor nhận phần việc đó.

## 10. Calendar schedule và misfire

scheduleAtFixedRate() dùng khoảng thời gian tương đối. Nó phù hợp với chu kỳ như mỗi 10 giây hoặc mỗi 5 phút, nhưng không trực tiếp diễn đạt lịch theo giờ địa phương như 9:00 sáng mỗi ngày.

Với lịch theo ngày/tuần, cần tính lần chạy tiếp theo từ clock và timezone, xử lý thay đổi giờ mùa hè (DST) nếu vùng có áp dụng, và xác định chính sách khi ứng dụng ngừng hoạt động qua thời điểm chạy.

Các tình huống cần có chính sách:

- Ứng dụng khởi động lại sau thời điểm dự kiến.
- Tác vụ chạy lâu vượt qua lần lịch tiếp theo.
- Máy tạm mất kết nối hoặc scheduler bị dừng.
- Hai instance cùng tính ra một lần chạy.
- Thời gian địa phương nhảy hoặc lặp do DST.

Misfire là lần chạy theo lịch đã bị bỏ lỡ hoặc không thể bắt đầu đúng thời điểm dự kiến. Không có một chính sách chung cho mọi nghiệp vụ:

- Chạy bù mọi lần bị lỡ.
- Chỉ chạy một lần để cập nhật trạng thái mới nhất.
- Bỏ qua lần cũ và chờ lịch tiếp theo.
- Đưa công việc vào durable queue để xử lý sau.

Chạy bù mọi lần có thể tạo burst tải sau khi hệ thống phục hồi. Với công việc chỉ cần trạng thái hiện tại, coalesce nhiều lần bị lỡ thành một lần thường phù hợp hơn.

## 11. Nhiều instance ứng dụng và distributed overlap

Một scheduler trong JVM chỉ kiểm soát task bên trong process đó. Nếu dịch vụ chạy ba replica, mỗi replica có thể đăng ký cùng một periodic task và cả ba cùng thực hiện nghiệp vụ.

~~~text
Replica A: scheduler -> refresh
Replica B: scheduler -> refresh
Replica C: scheduler -> refresh
~~~

Đây là overlap giữa các instance, không liên quan tới quy tắc không overlap của một periodic future trong cùng ScheduledThreadPoolExecutor.

Nếu công việc chỉ được chạy một lần cho toàn hệ thống, cần cơ chế phối hợp phân tán:

- Leader election hoặc distributed lock có lease.
- Durable scheduler hoặc job queue có cơ chế claim.
- Database lock/lease có thời hạn và gia hạn.
- Idempotency key để xử lý retry an toàn.

Lock phân tán cần xử lý trường hợp lease hết hạn trong khi worker cũ vẫn chạy. Fencing token hoặc version tăng dần có thể giúp hệ thống đích từ chối thao tác từ owner cũ. Không dựa vào một boolean trong bộ nhớ JVM để bảo đảm chỉ một replica chạy.

Nếu tác vụ có thể chạy nhiều lần mà kết quả giống nhau, thiết kế idempotent thường đơn giản và bền vững hơn cố gắng bảo đảm exactly-once bằng một lock đơn lẻ.

## 12. Cancellation và lifecycle của periodic task

scheduleAtFixedRate() và scheduleWithFixedDelay() trả về ScheduledFuture. Giữ handle này để hủy lịch khi component hoặc ứng dụng kết thúc:

~~~java
ScheduledFuture<?> refreshFuture =
    scheduler.scheduleWithFixedDelay(
        this::refreshCache,
        0,
        30,
        TimeUnit.SECONDS
    );

// Khi component dừng:
refreshFuture.cancel(false);
~~~

cancel(false) ngăn các lần chạy tương lai nhưng không interrupt lần chạy đang hoạt động. Task hiện tại được phép hoàn tất.

cancel(true) yêu cầu interrupt thread đang thực thi nếu có. Nó vẫn là yêu cầu hợp tác; task phải kiểm tra interrupt hoặc gọi API phản hồi interrupt. Không dùng cancel(true) như cách cưỡng bức dừng một đoạn code không hợp tác.

### Xóa task đã cancel khỏi queue

Với ScheduledThreadPoolExecutor, có thể bật:

~~~java
ScheduledThreadPoolExecutor scheduler =
    new ScheduledThreadPoolExecutor(2);
scheduler.setRemoveOnCancelPolicy(true);
~~~

Chính sách này giúp task đã cancel được loại khỏi queue ngay thay vì nằm lại cho tới thời điểm delay dự kiến. Điều này hữu ích khi ứng dụng thường xuyên tạo rồi hủy nhiều task có delay dài.

### Chính sách khi shutdown

ScheduledThreadPoolExecutor có các chính sách điều khiển task delayed và periodic sau khi gọi shutdown:

- setContinueExistingPeriodicTasksAfterShutdownPolicy(false) ngăn periodic task tiếp tục sau shutdown; đây là mặc định.
- setExecuteExistingDelayedTasksAfterShutdownPolicy(...) điều khiển task delayed một lần đã được lên lịch có được chạy sau shutdown hay không; mặc định thường là true.

Nếu ứng dụng không muốn chạy các delayed one-shot task còn chờ sau shutdown, có thể đặt chính sách tương ứng thành false. Kiểm tra JDK và implementation thực tế trước khi dựa vào default.

Ví dụ:

~~~java
scheduler.setContinueExistingPeriodicTasksAfterShutdownPolicy(false);
scheduler.setExecuteExistingDelayedTasksAfterShutdownPolicy(false);
scheduler.shutdown();
~~~

Đóng scheduler không tự đóng các tài nguyên mà task đang sử dụng. Task phải có timeout, cancellation và cleanup riêng cho connection, file, buffer hoặc lock.

## 13. Thiết kế periodic task an toàn

Một periodic task vận hành tốt nên có:

**Thời gian thực thi có giới hạn.** Mọi I/O và lock wait cần timeout. Không để task chờ vô hạn khiến các task khác bị đói worker.

**Chính sách lỗi rõ ràng.** Phân loại lỗi tạm thời, lỗi dữ liệu và lỗi lập trình. Chỉ giữ lịch chạy tiếp khi đã xử lý loại lỗi đó an toàn.

**Tính idempotent.** Nếu task có thể retry hoặc chạy trên nhiều instance, thực hiện lại không được nhân đôi side effect ngoài ý muốn.

**Giới hạn concurrency và queue.** Không để trigger tạo vô hạn công việc chờ.

**Cancellation hợp tác.** Task kiểm tra interrupt hoặc token hủy và giải phóng tài nguyên trong finally.

**Metric và alert.** Theo dõi duration, lag, success, failure, skipped và last success.

**Lifecycle rõ ràng.** Lưu ScheduledFuture, hủy khi component dừng và shutdown executor theo deadline.

### Ví dụ một periodic task có guard và đo lường

~~~java
public final class CacheRefreshJob {
    private final AtomicBoolean running = new AtomicBoolean();

    public void trigger() {
        if (!running.compareAndSet(false, true)) {
            recordSkipped();
            return;
        }

        long start = System.nanoTime();
        try {
            refreshCache();
            recordSuccess();
        } catch (TransientRefreshException e) {
            recordFailure(e);
            log.warn("Cache refresh failed", e);
        } finally {
            recordDuration(System.nanoTime() - start);
            running.set(false);
        }
    }
}
~~~

Ví dụ phù hợp khi trigger() được gọi trực tiếp trên scheduler worker và công việc chạy đồng bộ trong lời gọi. Nếu trigger() chỉ submit sang executor khác, phải chuyển việc reset running vào finally của task thực tế. Cũng cần phân biệt exception tạm thời được xử lý với lỗi không dự kiến cần làm lịch dừng và báo động.

## 14. Quy trình điều tra tác vụ định kỳ bị trễ hoặc dừng

Khi một tác vụ không chạy đúng lịch, thực hiện:

1. Xác nhận task có được đăng ký đúng một lần hay không.
2. Kiểm tra ScheduledFuture.isDone() và isCancelled().
3. Nếu future done bất thường, gọi get() từ thread giám sát để đọc cause.
4. Kiểm tra log exception ở lần chạy cuối.
5. Đo duration và schedule lag.
6. Xem scheduler pool size, active worker và queue.
7. Kiểm tra task có block trên network, database, lock hoặc I/O không.
8. Xem có handoff sang executor khác khiến công việc thật overlap không.
9. Kiểm tra số replica và lịch chạy trên từng instance.
10. Kiểm tra cancellation, shutdown policy và lifecycle của scheduler.

### Thread dump

Có thể dùng jcmd <pid> Thread.print để xem scheduler worker đang ở đâu:

- RUNNABLE trong vòng lặp hoặc xử lý CPU lâu.
- BLOCKED khi chờ monitor lock.
- WAITING hoặc TIMED_WAITING khi chờ queue, latch hoặc timer.
- Stack trong JDBC, HTTP client hoặc socket read cho thấy task có thể đang chờ I/O.

Một thread dump là snapshot. Lấy nhiều dump cách nhau một khoảng thời gian để xem stack có tiến triển hay đứng yên. Kết hợp metric task duration và downstream timeout để xác định nguyên nhân.

## 15. Ví dụ chọn fixed-rate hay fixed-delay

| Nghiệp vụ | Gợi ý | Lý do |
| --- | --- | --- |
| Lấy mẫu CPU mỗi 10 giây | Fixed-rate | Muốn giữ nhịp lấy mẫu gần đều |
| Làm mới cache sau khi lần trước hoàn tất | Fixed-delay | Cần khoảng nghỉ sau mỗi lần refresh |
| Dọn dữ liệu hết hạn, thời gian xử lý biến động | Fixed-delay | Không cần chạy bù liên tục |
| Phát heartbeat theo chu kỳ cố định | Fixed-rate, với timeout và metric | Nhịp thời gian là một phần của yêu cầu |
| Đồng bộ dữ liệu có thể mất vài phút | Fixed-delay hoặc durable scheduler | Tránh chạy dồn khi một lần đồng bộ kéo dài |
| Lịch 9 giờ sáng mỗi ngày | Calendar scheduler | Cần timezone, DST và misfire policy |

Các gợi ý này phụ thuộc nghiệp vụ. Ví dụ heartbeat có thể cần deadline nghiêm ngặt; khi đó phải đo schedule lag và cảnh báo nếu scheduler không đáp ứng nhịp.

## 16. Checklist cho periodic task

- [ ] Đã chọn fixed-rate hay fixed-delay theo yêu cầu nghiệp vụ.
- [ ] Đã hiểu task chậm hơn period sẽ làm lịch trễ như thế nào.
- [ ] Không nhầm quy tắc không-overlap của một periodic future với các task được submit bất đồng bộ.
- [ ] Đã ngăn đăng ký trùng trong cùng process.
- [ ] Đã xem xét nhiều replica cùng chạy một lịch.
- [ ] Đã xác định exception nào được xử lý để tiếp tục và exception nào làm task dừng.
- [ ] Đã quan sát ScheduledFuture và phát hiện trạng thái exceptional.
- [ ] Đã đo duration, schedule lag, last success, failure và skipped count.
- [ ] Mọi I/O và lock wait có timeout.
- [ ] Queue và concurrency của executor có giới hạn.
- [ ] Handoff bất đồng bộ có guard hoặc chính sách coalescing rõ ràng.
- [ ] Task có tính idempotent hoặc cơ chế phối hợp phân tán khi cần.
- [ ] ScheduledFuture được giữ và cancel theo lifecycle.
- [ ] Scheduler có shutdown policy và deadline phù hợp.
- [ ] Đã kiểm tra thread dump khi task chậm hoặc scheduler không tiến triển.

ScheduledExecutorService cung cấp hai nhịp lặp khác nhau: fixed-rate bám theo thời điểm dự kiến, còn fixed-delay chờ một khoảng sau khi lần trước kết thúc. Một periodic task không tự overlap với chính nó, nhưng exception thoát ra sẽ suppress các lần chạy sau; đăng ký trùng, handoff bất đồng bộ và nhiều replica vẫn có thể tạo overlap ở cấp nghiệp vụ. Quản lý future, timeout, metric, idempotency và shutdown giúp tác vụ định kỳ tiếp tục hoạt động có thể quan sát và kiểm soát.
