# ScheduledExecutorService và vòng đời tác vụ định kỳ

## 1. Tác vụ định kỳ là tài nguyên sống lâu

Ứng dụng thường cần chạy công việc theo chu kỳ: làm mới cache, kiểm tra health, dọn file tạm, đồng bộ trạng thái, phát báo cáo hoặc quét dữ liệu hết hạn. Java cung cấp ScheduledExecutorService để lên lịch công việc chạy một lần sau độ trễ hoặc chạy lặp lại theo chu kỳ.

Một tác vụ định kỳ không chỉ là một đoạn code được gọi lại. Nó có vòng đời riêng, giữ một ScheduledFuture, tham chiếu tới object ứng dụng, chiếm vị trí trong hàng đợi và dùng thread của scheduler khi thực thi. Nếu tạo task mới ở mỗi lần deploy hoặc mỗi request mà không hủy task cũ, hệ thống có thể chạy trùng công việc, giữ ClassLoader cũ, tăng queue và tiêu thụ CPU không cần thiết.

Trong module RUNTIME_RESOURCE_MANAGEMENT, scheduler cần được quản lý cùng thread, queue, heap, connection, file và các tài nguyên native. Bài này tập trung vào cách sử dụng ScheduledExecutorService và quản lý vòng đời tác vụ định kỳ từ lúc đăng ký đến khi hủy hoặc shutdown.

Các câu hỏi quan trọng:

- Công việc cần chạy theo nhịp cố định hay chờ một khoảng sau khi lần trước hoàn tất?
- Điều gì xảy ra khi một lần chạy chậm hơn chu kỳ dự kiến?
- Nếu tác vụ ném exception, những lần chạy tiếp theo có còn diễn ra không?
- Khi cancel, tác vụ đang chạy có bị interrupt không?
- Queue có giữ task đã hủy hoặc task không còn cần thiết không?
- Ai sở hữu scheduler và ai chịu trách nhiệm shutdown?
- Làm sao tránh task định kỳ giữ request, session hoặc ClassLoader cũ?
- Làm sao quan sát độ trễ, thời gian chạy, lỗi và số lần bị bỏ qua?

## 2. ScheduledExecutorService cung cấp những loại lịch nào?

ScheduledExecutorService mở rộng ExecutorService và có bốn phương thức chính:

- schedule(): chạy một lần sau một khoảng delay.
- scheduleAtFixedRate(): chạy định kỳ theo nhịp cố định.
- scheduleWithFixedDelay(): chạy định kỳ với khoảng nghỉ cố định tính từ khi lần trước kết thúc.
- Các overload nhận Runnable hoặc Callable và trả về ScheduledFuture.

Ví dụ tạo scheduler:

    ScheduledExecutorService scheduler =
        Executors.newScheduledThreadPool(2);

    ScheduledFuture<?> future = scheduler.schedule(
        this::refreshOnce,
        10,
        TimeUnit.SECONDS
    );

Tác vụ refreshOnce được lên lịch chạy một lần sau khoảng 10 giây. ScheduledFuture cho phép kiểm tra trạng thái, chờ kết quả với tác vụ một lần hoặc hủy công việc.

Không nên tạo scheduler cho mỗi request. Scheduler thường thuộc application/service scope và sống trong suốt vòng đời thành phần cần các lịch đó.

## 3. scheduleAtFixedRate và scheduleWithFixedDelay

Hai phương thức định kỳ có semantics khác nhau. Chọn sai có thể làm nhịp chạy không đúng kỳ vọng hoặc tạo tải đột biến.

### 3.1. scheduleAtFixedRate: giữ nhịp bắt đầu danh nghĩa

scheduleAtFixedRate(command, initialDelay, period, unit) cố gắng bắt đầu các lần chạy theo lịch danh nghĩa:

    initialDelay
    initialDelay + period
    initialDelay + 2 * period
    initialDelay + 3 * period
    ...

Ví dụ:

    scheduler.scheduleAtFixedRate(
        this::publishMetrics,
        0,
        30,
        TimeUnit.SECONDS
    );

Lịch trên đặt nhịp bắt đầu danh nghĩa mỗi 30 giây. Nếu một lần chạy mất 5 giây, lần kế tiếp vẫn theo nhịp 30 giây tính từ lịch ban đầu. Nếu một lần chạy kéo dài hơn period, lần tiếp theo có thể bắt đầu muộn ngay khi lần trước kết thúc và scheduler có thể tiếp tục bị trễ.

Các lần thực thi của cùng một periodic task không chạy đồng thời. Nếu một lần chạy chưa kết thúc, lần tiếp theo không được chạy chồng lên nó. Tuy nhiên, khi công việc kéo dài hơn period, lịch có thể không còn giữ được nhịp mong muốn.

Dùng fixed-rate khi thời điểm bắt đầu có ý nghĩa, ví dụ lấy mẫu định kỳ, phát heartbeat hoặc cập nhật metric theo nhịp. Cần đo thời gian chạy để biết task có thường xuyên vượt period hay không.

### 3.2. scheduleWithFixedDelay: chờ sau khi lần trước hoàn tất

scheduleWithFixedDelay(command, initialDelay, delay, unit) đặt khoảng nghỉ giữa thời điểm kết thúc một lần chạy và thời điểm bắt đầu lần tiếp theo:

    lần chạy kết thúc
        |
        v
    chờ delay
        |
        v
    bắt đầu lần tiếp theo

Ví dụ:

    scheduler.scheduleWithFixedDelay(
        this::cleanupExpiredFiles,
        5,
        60,
        TimeUnit.SECONDS
    );

Nếu cleanup mất 20 giây và delay là 60 giây, lần tiếp theo bắt đầu sau khoảng 60 giây kể từ khi lần trước kết thúc. Chu kỳ start-to-start vì thế xấp xỉ 80 giây.

Dùng fixed-delay khi cần nghỉ một khoảng sau mỗi lần xử lý, ví dụ quét thư mục, đồng bộ dữ liệu hoặc công việc có thời gian chạy biến động. Nó tránh việc lịch cố bám một nhịp start-time cố định khi công việc thường xuyên kéo dài.

### 3.3. Bảng so sánh

| Tiêu chí | Fixed-rate | Fixed-delay |
|---|---|---|
| Mốc tính lịch | Các thời điểm bắt đầu danh nghĩa | Thời điểm kết thúc lần trước |
| Nhịp mong muốn | Start-to-start theo period | End-to-start theo delay |
| Khi task chạy lâu | Các lần sau bị trễ; có thể chạy lại sớm sau khi lần trước kết thúc | Luôn chờ đủ delay sau khi kết thúc |
| Chồng lấn cùng periodic task | Không | Không |
| Phù hợp | Heartbeat, lấy mẫu, nhịp cập nhật | Cleanup, polling có nghỉ sau mỗi lần |
| Rủi ro | Trễ lịch kéo dài khi task vượt period | Chu kỳ thực tế dài hơn nếu task chậm |

Cả hai đều chịu ảnh hưởng của scheduler saturation, GC pause, CPU throttling và thời gian các task khác chiếm worker. Đây là lịch thực thi tương đối, không phải bộ định thời real-time.

### 3.4. ScheduledExecutorService không phải lịch theo giờ dân sự

Các phương thức định kỳ dùng delay/period tương đối. Chúng phù hợp với khoảng thời gian như mỗi 30 giây hoặc mỗi 5 phút, nhưng không diễn đạt trực tiếp yêu cầu “mỗi ngày lúc 09:00 theo múi giờ Việt Nam”.

Nếu cần chạy theo lịch lịch pháp, có xét timezone và daylight saving time, dùng scheduler hỗ trợ cron hoặc tính lần chạy kế tiếp từ ZonedDateTime và reschedule. Không quy đổi “mỗi ngày lúc 9 giờ” thành delay cố định 24 giờ nếu yêu cầu phải bám giờ địa phương qua thay đổi múi giờ hoặc DST.

## 4. Điều gì xảy ra khi một lần chạy ném exception?

Đây là một đặc điểm rất quan trọng của ScheduledExecutorService: nếu một lần thực thi của periodic task kết thúc bằng exception, các lần thực thi tiếp theo của task đó bị suppressed, tức không tiếp tục được lên lịch.

Ví dụ:

    scheduler.scheduleAtFixedRate(
        () -> {
            refreshCache();
            validateCache();
        },
        0,
        1,
        TimeUnit.MINUTES
    );

Nếu refreshCache hoặc validateCache ném exception thoát khỏi Runnable, periodic future hoàn tất bất thường và lịch lặp bị dừng. Những lần chạy sau không diễn ra.

Điều này có thể khiến hệ thống âm thầm ngừng cleanup hoặc đồng bộ sau một lỗi tạm thời.

### 4.1. ScheduledFuture thể hiện lỗi

Với periodic task, get() không trả kết quả bình thường khi lịch vẫn đang hoạt động. Nếu task bị lỗi, get() có thể ném ExecutionException; nếu bị hủy, có thể ném CancellationException. Có thể kiểm tra isDone() và isCancelled(), hoặc có một cơ chế giám sát riêng để phát hiện lịch đã dừng bất thường.

Không gọi get() trên periodic future từ thread giám sát nếu không muốn block vô hạn trong khi task vẫn đang chạy bình thường.

### 4.2. Bắt lỗi tại ranh giới tác vụ

Nếu tác vụ được phép tiếp tục ở lần kế tiếp sau một lỗi có thể phục hồi, hãy xử lý exception tại ranh giới Runnable:

    Runnable guardedTask = () -> {
        try {
            refreshCache();
        } catch (RecoverableRefreshException error) {
            recordFailure(error);
        }
    };

    scheduler.scheduleWithFixedDelay(
        guardedTask,
        0,
        1,
        TimeUnit.MINUTES
    );

Ví dụ này chỉ bắt loại lỗi được xác định là có thể phục hồi. Có thể ghi log, tăng metric, áp dụng backoff hoặc đánh dấu trạng thái degraded. Không nên bắt mọi Throwable rồi bỏ qua; các lỗi nghiêm trọng như OutOfMemoryError hoặc lỗi VM có thể khiến tiếp tục chạy không an toàn.

### 4.3. Phân biệt tiếp tục lịch và retry thao tác

Giữ lịch định kỳ hoạt động không có nghĩa phải retry thao tác lỗi ngay lập tức. Nếu dependency đang lỗi, mỗi chu kỳ có thể tạo thêm tải. Cần phân loại lỗi, đặt timeout, backoff và retry budget.

Ví dụ: job đồng bộ chạy mỗi phút. Nếu một lần gọi remote service thất bại, lần tiếp theo có thể thử lại ở chu kỳ kế tiếp. Nếu cần retry nhanh hơn, thiết kế retry riêng với số lần tối đa và deadline; không tạo vòng retry vô hạn bên trong scheduler thread.

### 4.4. Không để một task lỗi làm mất toàn bộ lịch quan trọng

Nếu nhiều công việc độc lập dùng chung scheduler, exception của một periodic future thường làm dừng chính lịch đó, không tự động hủy mọi task khác. Tuy nhiên, một task có thể chiếm worker, làm trễ task khác hoặc gây lỗi lặp trong log.

Nên có metric riêng cho từng job: lần thành công gần nhất, lần thất bại gần nhất, số lỗi liên tiếp và trạng thái lịch. Một scheduler vẫn có thread sống không chứng minh mọi periodic job vẫn hoạt động.

## 5. Hủy tác vụ và ý nghĩa của cancel

scheduleAtFixedRate và scheduleWithFixedDelay trả về ScheduledFuture. Caller có thể gọi cancel:

    boolean cancelled = future.cancel(false);

cancel(false) ngăn các lần chạy tiếp theo và không yêu cầu interrupt lần đang chạy. Nếu task hiện đang thực thi, nó thường được phép chạy tới khi kết thúc.

    boolean cancelled = future.cancel(true);

cancel(true) yêu cầu interrupt thread đang chạy nếu có thể. Đây chỉ là tín hiệu hợp tác; task phải kiểm tra interrupt hoặc gọi API có phản hồi interrupt. Native call, I/O hoặc thư viện không hỗ trợ interrupt có thể vẫn tiếp tục.

### 5.1. Cancellation không đồng nghĩa task đã dừng ngay

Giá trị trả về của cancel cho biết việc hủy future có thành công theo trạng thái future hay không. Nó không bảo đảm mọi side effect đã dừng tức thì.

Nếu task đang ghi file, cập nhật database hoặc gọi native library, cần thiết kế cancellation an toàn:

- Kiểm tra interrupt tại các điểm hợp lý.
- Dùng timeout cho I/O và dependency.
- Đóng resource thuộc owner khi cancellation được xác nhận.
- Tránh để task tiếp tục ghi sau khi owner đã đóng context.
- Nếu operation không thể dừng an toàn, chờ completion theo deadline trước khi cleanup.

### 5.2. Xử lý InterruptedException đúng cách

Nếu task dùng API interruptible như sleep, take hoặc await, InterruptedException có thể được ném. Tùy hợp đồng, task có thể thoát hoặc khôi phục cờ interrupt khi không ném tiếp:

    try {
        performInterruptibleWork();
    } catch (InterruptedException interrupted) {
        Thread.currentThread().interrupt();
        return;
    }

Không bắt InterruptedException rồi tiếp tục vòng lặp như chưa có chuyện gì xảy ra. Làm vậy khiến shutdownNow hoặc cancel(true) không thể dừng task đúng cách.

### 5.3. Hủy khi job không còn cần thiết

Khi cấu hình thay đổi, tenant bị xóa hoặc ứng dụng reload, phải cancel lịch cũ trước khi đăng ký lịch mới. Nếu không, hai phiên bản có thể cùng chạy và tạo side effect trùng.

Cần giữ ScheduledFuture theo owner và key của job. Khi thay thế lịch, thực hiện cancel future cũ, cập nhật registry rồi schedule future mới theo trình tự đồng bộ phù hợp.

## 6. Queue và memory retention của ScheduledThreadPoolExecutor

Executors.newScheduledThreadPool tạo ScheduledThreadPoolExecutor. Bên trong, các tác vụ chờ được quản lý bằng delayed work queue. Queue này không phải bounded queue theo cách của ThreadPoolExecutor với ArrayBlockingQueue.

### 6.1. Tác vụ đã hủy có thể còn nằm trong queue

Theo mặc định, một tác vụ định kỳ đã cancel có thể không bị xóa ngay khỏi delayed queue. Nó có thể tiếp tục giữ Runnable, closure và object graph cho tới khi được lấy ra hoặc queue được dọn theo cơ chế của executor.

ScheduledThreadPoolExecutor cung cấp remove-on-cancel policy:

    ScheduledThreadPoolExecutor scheduler =
        new ScheduledThreadPoolExecutor(2);

    scheduler.setRemoveOnCancelPolicy(true);

Bật chính sách này giúp task đã hủy được loại khỏi queue sớm hơn, giảm retention khi ứng dụng thường xuyên thay lịch hoặc hủy nhiều task dài hạn.

Không nên giữ hàng nghìn ScheduledFuture đã hủy trong một registry của ứng dụng. Xóa reference tới future sau khi hoàn tất cleanup nếu không còn cần theo dõi.

### 6.2. Queue không giới hạn làm tăng rủi ro đăng ký quá nhiều lịch

Mỗi schedule tạo một task được giữ trong scheduler. Nếu ứng dụng tạo lịch theo từng request hoặc theo từng user mà không có giới hạn, số task có thể tăng theo traffic hoặc số người dùng.

Trước khi đăng ký lịch, cần giới hạn số job, chống tạo trùng theo key và có cơ chế cancel khi đối tượng nghiệp vụ hết hiệu lực. Nếu số lịch lớn, cân nhắc một scheduler trung tâm quét các deadline hoặc dùng hệ thống job chuyên dụng có persistence và admission control.

### 6.3. Core pool size quyết định concurrency của scheduler

ScheduledThreadPoolExecutor chủ yếu dùng corePoolSize để điều khiển số thread thực thi. maximumPoolSize không có tác dụng tăng capacity theo cách nhiều người kỳ vọng vì delayed queue là unbounded.

Nếu có nhiều task dài chạy trên một scheduler nhỏ, task khác có thể bị trễ. Tăng số thread có thể giúp concurrency nhưng cũng tăng stack memory, context switching và mức tải đồng thời lên dependency.

Không nên dùng scheduler như một worker pool không giới hạn. Cần đặt số thread dựa trên số job có thể chạy đồng thời và thời gian chạy thực tế.

## 7. Tách việc lên lịch khỏi công việc nặng

Scheduler thread nên chủ yếu quyết định khi nào một công việc cần bắt đầu. Nếu task làm I/O dài, xử lý CPU nặng hoặc chờ dependency, nó có thể chiếm worker của scheduler và làm trễ các lịch khác.

Một mô hình là scheduler dispatch công việc sang executor riêng:

    ScheduledExecutorService scheduler =
        Executors.newScheduledThreadPool(1);

    ExecutorService workers =
        new ThreadPoolExecutor(
            4,
            4,
            0L,
            TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<>(100),
            new ThreadPoolExecutor.AbortPolicy()
        );

    scheduler.scheduleWithFixedDelay(
        () -> workers.execute(this::runHeavyJob),
        0,
        1,
        TimeUnit.MINUTES
    );

Worker executor có queue hữu hạn để tạo giới hạn tải. Tuy nhiên, đoạn code này có thể submit một job mới mỗi phút trong khi job cũ vẫn đang chạy. Nếu thời gian xử lý dài hơn chu kỳ, nhiều job cùng loại có thể chồng lấn ở worker pool.

### 7.1. Chống overlap khi dispatch bất đồng bộ

Có thể dùng AtomicBoolean để chỉ cho phép một lần chạy của job tồn tại tại một thời điểm:

    AtomicBoolean running = new AtomicBoolean();

    Runnable trigger = () -> {
        if (!running.compareAndSet(false, true)) {
            recordSkippedRun();
            return;
        }

        try {
            workers.execute(() -> {
                try {
                    runHeavyJob();
                } finally {
                    running.set(false);
                }
            });
        } catch (RejectedExecutionException rejected) {
            running.set(false);
            recordRejectedRun(rejected);
        }
    };

Nếu submit bị reject, phải reset cờ running. Nếu không, job sẽ bị kẹt ở trạng thái running và mọi lần sau đều bị bỏ qua.

Chính sách bỏ qua lần chạy khi lần trước còn hoạt động chỉ là một lựa chọn. Tùy nghiệp vụ, có thể coalesce nhiều trigger thành một lần chạy kế tiếp, giữ một pending flag hoặc lưu job vào durable queue.

### 7.2. Định nghĩa chính sách khi quá tải

Khi worker queue đầy, cần quyết định:

- Bỏ qua lần chạy và ghi metric.
- Gộp nhiều trigger thành một lần chạy.
- Chỉ giữ lần chạy mới nhất.
- Retry submit với backoff và deadline.
- Ghi job vào queue bền vững để xử lý sau.

Không nên dùng CallerRunsPolicy một cách vô thức cho scheduler. Khi queue đầy, policy này có thể chạy công việc nặng ngay trên scheduler thread, làm mọi lịch khác bị chặn.

### 7.3. CPU-bound và I/O-bound

Nếu công việc định kỳ CPU-bound, số worker cần cân bằng với CPU quota và workload request. Nếu I/O-bound, có thể dùng concurrency lớn hơn nhưng phải giới hạn connection, file descriptor và dependency load.

Đừng chỉ dựa vào số core của host khi ứng dụng chạy trong container có quota nhỏ hơn. Theo dõi CPU throttling và latency của request chính khi tăng worker.

## 8. Shutdown policy của ScheduledThreadPoolExecutor

Shutdown là một phần của lifecycle, không phải thao tác tùy chọn khi ứng dụng dừng.

### 8.1. shutdown()

shutdown() ngừng nhận task mới và cho phép các task đã được chấp nhận xử lý theo shutdown policy. Nó không tự động interrupt task đang chạy.

ScheduledThreadPoolExecutor có các policy liên quan:

- executeExistingDelayedTasksAfterShutdownPolicy: có cho phép task one-shot đang chờ tiếp tục chạy sau shutdown hay không.
- continueExistingPeriodicTasksAfterShutdownPolicy: có cho phép periodic task tiếp tục sau shutdown hay không.

Theo mặc định, task delayed one-shot được phép chạy sau shutdown, còn periodic task không tiếp tục. Có thể cấu hình rõ:

    scheduler.setExecuteExistingDelayedTasksAfterShutdownPolicy(false);
    scheduler.setContinueExistingPeriodicTasksAfterShutdownPolicy(false);

Với service cần dừng nhanh và không muốn task trễ tiếp tục chạy trong lúc shutdown, đặt delayed-task policy thành false trước khi shutdown.

### 8.2. shutdownNow()

shutdownNow() cố gắng dừng các task đang chạy bằng interrupt và trả về danh sách task chưa bắt đầu được thực thi. Nó không thể buộc native call hoặc code không hợp tác kết thúc ngay lập tức.

Các task được trả về có thể chứa command object giữ dữ liệu. Nếu ứng dụng sở hữu những task đó, cần cleanup dữ liệu đã chuẩn bị nhưng chưa được xử lý theo hợp đồng nghiệp vụ.

### 8.3. Chờ termination với deadline

Mẫu shutdown:

    scheduler.setExecuteExistingDelayedTasksAfterShutdownPolicy(false);
    scheduler.setContinueExistingPeriodicTasksAfterShutdownPolicy(false);
    scheduler.shutdown();

    try {
        if (!scheduler.awaitTermination(30, TimeUnit.SECONDS)) {
            List<Runnable> neverStarted = scheduler.shutdownNow();
            cleanupUnstartedTasks(neverStarted);

            if (!scheduler.awaitTermination(10, TimeUnit.SECONDS)) {
                recordShutdownTimeout();
            }
        }
    } catch (InterruptedException interrupted) {
        List<Runnable> neverStarted = scheduler.shutdownNow();
        cleanupUnstartedTasks(neverStarted);
        Thread.currentThread().interrupt();
    }

Đây là khung minh họa. cleanupUnstartedTasks phải được thiết kế theo loại command; không giả định mọi Runnable đều có cùng cách cleanup. Deadline chờ cần phù hợp với thời gian dừng của service và orchestration platform.

### 8.4. Đóng theo đúng thứ tự owner

Nếu scheduler dispatch task sang worker executor, cần ngừng trigger trước rồi mới shutdown worker. Nếu shutdown worker trước, scheduler vẫn có thể submit và nhận rejection liên tục.

Một thứ tự thường hợp lý:

1. Ngừng đăng ký lịch mới.
2. Cancel periodic future hoặc shutdown scheduler theo policy.
3. Chờ scheduler ngừng phát trigger.
4. Shutdown worker executor.
5. Chờ worker hoàn tất theo deadline.
6. Hủy/cleanup task chưa chạy và resource liên quan.
7. Xóa registry, callback và reference tới application context.

Thứ tự cụ thể phụ thuộc task và dependency. Không đóng connection pool hoặc client mà worker còn đang sử dụng.

## 9. ThreadFactory và context của scheduler thread

ThreadFactory quyết định cách tạo thread: tên, daemon flag, priority, uncaught exception handler và context classloader.

Ví dụ:

    ThreadFactory factory = runnable -> {
        Thread thread = new Thread(runnable, "cache-refresh");
        thread.setDaemon(false);
        thread.setUncaughtExceptionHandler((t, error) ->
            logSchedulerFailure(t.getName(), error)
        );
        return thread;
    };

    ScheduledThreadPoolExecutor scheduler =
        new ScheduledThreadPoolExecutor(2, factory);

Tên thread có ý nghĩa khi đọc thread dump và profiler. UncaughtExceptionHandler giúp quan sát lỗi thoát khỏi task, nhưng không thay thế xử lý exception trong periodic Runnable.

### 9.1. Daemon thread không thay thế shutdown

Daemon thread không ngăn JVM thoát khi chỉ còn daemon thread. Điều đó không có nghĩa resource được cleanup đúng. Nếu scheduler sở hữu file, socket, native handle hoặc đang ghi dữ liệu, process exit có thể cắt ngang công việc.

Chọn daemon flag theo semantics của service và container. Dù là daemon hay non-daemon, vẫn phải shutdown executor rõ ràng.

### 9.2. Context classloader và ThreadLocal

Thread của scheduler sống lâu có thể giữ context classloader hoặc ThreadLocal value của ứng dụng. Nếu scheduler được tạo trong web application và không shutdown khi undeploy, thread có thể giữ ClassLoader cũ.

Khi chạy task trong context thay đổi, khôi phục TCCL trong finally. Xóa ThreadLocal ở ranh giới task nếu framework hoặc code ứng dụng đặt context trên worker. Khi scheduler thuộc container dùng chung, phải tuân thủ API context propagation và cleanup của container.

## 10. Thiết kế tác vụ định kỳ có timeout và retry

Tác vụ định kỳ thường gọi database, HTTP service, filesystem hoặc cache. Mỗi lần chạy cần giới hạn thời gian và lượng tài nguyên sử dụng.

### 10.1. Timeout cho dependency

Đặt connect timeout, read timeout và deadline tổng cho lời gọi bên trong task. Nếu một lần chạy bị treo vô hạn, scheduler thread có thể không bao giờ thực hiện được lịch tiếp theo.

Với task chạy trực tiếp trên scheduler, một lời gọi I/O không timeout có thể làm các job khác cùng pool bị trễ. Nếu dispatch sang worker, task bị treo vẫn chiếm worker, connection và queue capacity.

### 10.2. Retry có giới hạn

Retry cần có:

- Số lần thử tối đa.
- Backoff tăng dần.
- Jitter khi nhiều instance có thể retry đồng bộ.
- Deadline tổng.
- Phân loại lỗi retryable và non-retryable.
- Idempotency nếu thao tác có side effect.

Không lồng retry vô hạn trong periodic task. Một lỗi có thể khiến mỗi chu kỳ tạo thêm một chuỗi retry, làm dependency quá tải.

### 10.3. Nhiều replica có thể chạy cùng một lịch

Nếu ứng dụng có 10 replica và mỗi replica khởi tạo cùng một periodic task, hệ thống có thể thực hiện 10 lần công việc cho mỗi chu kỳ. Điều này phù hợp với metric cục bộ nhưng nguy hiểm với cleanup toàn cục hoặc gửi báo cáo một lần.

Nếu chỉ một instance được phép chạy job, cần leader election, distributed lock có lease hoặc job scheduler tập trung. Lock cần có thời hạn và fencing token nếu công việc có thể kéo dài quá lease; không chỉ dùng một cờ trong heap của từng replica.

Nếu mỗi replica xử lý một partition riêng, hãy xác định partition ownership để tránh trùng hoặc bỏ sót.

## 11. Quản lý số lượng lịch và thay đổi cấu hình

Một scheduler có thể phục vụ nhiều periodic job, nhưng cần quản lý đăng ký và hủy theo owner.

### 11.1. Đăng ký idempotent theo job key

Nếu cấu hình reload nhiều lần, không nên cứ đăng ký một lịch mới. Dùng registry theo job key:

    Map<String, ScheduledFuture<?>> jobs =
        new ConcurrentHashMap<>();

Khi thay lịch, cancel future cũ và cập nhật future mới theo một thao tác đồng bộ. Với nhiều thread cùng thay cấu hình, cần lock hoặc compute/replace logic để không tạo hai lịch cùng key.

### 11.2. Không giữ ScheduledFuture vô thời hạn

Registry chỉ nên giữ future còn cần quản lý. Khi job bị xóa hoặc hoàn tất, gỡ entry. Nếu task đã cancel, bật remove-on-cancel policy và loại bỏ reference tới future để tránh giữ object graph.

### 11.3. Tái tạo lịch sau restart

ScheduledExecutorService là scheduler trong bộ nhớ. Lịch đã đăng ký không tự tồn tại qua process restart. Nếu cần bảo đảm job không mất khi restart, lưu lịch và trạng thái trong durable store hoặc dùng job scheduler chuyên dụng.

Không nhầm periodic task trong JVM với durable workflow. Một task định kỳ trong bộ nhớ có thể bị bỏ lỡ khi process dừng, bị kill hoặc node failover.

## 12. Quan sát scheduler và phát hiện lịch bị trễ

Một scheduler khỏe mạnh cần metric ngoài số thread đang sống.

Nên theo dõi:

- Số periodic job đang đăng ký.
- Số task trong delayed queue.
- Active thread count và pool size.
- Thời gian chạy mỗi lần.
- Scheduled time so với actual start time.
- Task duration và completion time.
- Số lần thành công, thất bại, bị reject, bị skip và bị cancel.
- Thời điểm lần thành công gần nhất.
- Số lỗi liên tiếp và trạng thái job.
- Shutdown duration và task còn sống sau deadline.

### 12.1. Schedule lag

Schedule lag là khoảng chênh giữa thời điểm dự kiến bắt đầu và thời điểm task thực sự bắt đầu. Lag tăng có thể do:

- Scheduler thread pool quá nhỏ.
- Task khác chạy quá lâu.
- CPU quota bị throttling.
- GC pause hoặc safepoint.
- Host thiếu CPU.
- Một periodic task liên tục vượt period.
- Thread bị block trong I/O hoặc lock.

Với fixed-rate, cần giữ mốc dự kiến để đo lag. Với fixed-delay, mốc tiếp theo được tính từ completion time nên cần theo dõi duration và delay riêng.

### 12.2. Queue size không đủ để đánh giá

ScheduledThreadPoolExecutor queue chứa các task có thời điểm thực thi trong tương lai. Queue size cao có thể chỉ phản ánh nhiều lịch hợp lệ, không nhất thiết là backlog đã đến hạn.

Cần xem delay còn lại của task, số task overdue, số lịch theo owner và số lần schedule bị tạo trùng. Queue size một mình không cho biết scheduler có xử lý kịp hay không.

### 12.3. Thread dump

Thread dump giúp xem scheduler thread đang:

- Chạy trong method của job.
- Chờ database/socket.
- Block trên monitor.
- Chờ queue hoặc sleep.
- Bị giữ trong native call.

Lấy nhiều snapshot cách nhau để xác định task có tiến triển hay bị kẹt. Kết hợp với task duration và schedule lag để tìm job gây trễ.

## 13. Ví dụ thiết kế một job định kỳ có lifecycle

Ví dụ sau minh họa một component sở hữu scheduler, một job định kỳ và cleanup khi đóng:

    public final class CacheRefreshService implements AutoCloseable {
        private final ScheduledThreadPoolExecutor scheduler;
        private final AtomicBoolean closed = new AtomicBoolean();
        private ScheduledFuture<?> future;

        public CacheRefreshService() {
            ThreadFactory factory = runnable ->
                new Thread(runnable, "cache-refresh");

            scheduler = new ScheduledThreadPoolExecutor(1, factory);
            scheduler.setRemoveOnCancelPolicy(true);
            scheduler.setExecuteExistingDelayedTasksAfterShutdownPolicy(false);
            scheduler.setContinueExistingPeriodicTasksAfterShutdownPolicy(false);
        }

        public synchronized void start() {
            if (closed.get()) {
                throw new IllegalStateException("Service is closed");
            }
            if (future != null && !future.isCancelled()) {
                return;
            }

            future = scheduler.scheduleWithFixedDelay(
                this::runSafely,
                0,
                1,
                TimeUnit.MINUTES
            );
        }

        private void runSafely() {
            if (closed.get()) {
                return;
            }

            try {
                refreshCacheWithTimeout();
                recordSuccess();
            } catch (RecoverableRefreshException error) {
                recordFailure(error);
            }
        }

        @Override
        public synchronized void close() {
            if (!closed.compareAndSet(false, true)) {
                return;
            }

            if (future != null) {
                future.cancel(true);
                future = null;
            }

            scheduler.shutdown();
            try {
                if (!scheduler.awaitTermination(20, TimeUnit.SECONDS)) {
                    scheduler.shutdownNow();
                }
            } catch (InterruptedException interrupted) {
                scheduler.shutdownNow();
                Thread.currentThread().interrupt();
            }
        }
    }

Đây là skeleton minh họa; các method refreshCacheWithTimeout, recordSuccess và recordFailure thuộc ứng dụng. Trong code production, cần bảo đảm timeout thực sự áp dụng cho I/O/dependency và cleanup tài nguyên trong finally. Nếu close phải đợi refresh hoàn tất trước khi giải phóng cache/client, cần đồng bộ lifecycle để tránh close resource khi task vẫn đang dùng.

Nếu task được dispatch sang worker executor khác, component phải sở hữu và shutdown cả hai executor theo đúng thứ tự.

## 14. Những lỗi thường gặp

1. Tạo scheduler mới mỗi request hoặc mỗi lần reload mà không shutdown scheduler cũ.
2. Dùng scheduleAtFixedRate cho công việc thường xuyên chạy lâu và kỳ vọng nó luôn bắt đầu đúng nhịp.
3. Dùng scheduleWithFixedDelay nhưng lại kỳ vọng thời điểm bắt đầu cố định theo đồng hồ.
4. Không bắt exception phù hợp ở ranh giới periodic task, khiến các lần chạy sau bị suppressed.
5. Bắt Throwable rồi bỏ qua, che giấu lỗi nghiêm trọng.
6. Gọi cancel(false) rồi giả định task đang chạy đã dừng.
7. Gọi cancel(true) nhưng task không kiểm tra interrupt hoặc dependency không có timeout.
8. Để task đã hủy nằm trong queue và giữ closure/object graph lâu hơn cần thiết.
9. Đăng ký một lịch cho mỗi user mà không giới hạn số lượng.
10. Chạy công việc CPU/I/O dài trực tiếp trên scheduler thread, làm trễ các lịch khác.
11. Dispatch sang worker nhưng không chống overlap, khiến cùng job chạy đồng thời.
12. Dùng CallerRunsPolicy khiến scheduler thread phải chạy công việc nặng khi worker queue đầy.
13. Chỉ shutdown scheduler mà quên worker executor, connection hoặc native context.
14. Không khôi phục TCCL hoặc remove ThreadLocal, gây retention và classloader leak.
15. Cho rằng mỗi replica chỉ có một lịch toàn hệ thống; nhiều replica có thể chạy cùng job.
16. Không đo schedule lag, task duration và last-success time nên lịch dừng có thể bị phát hiện muộn.

## 15. Quy trình review và vận hành

Khi thêm hoặc thay đổi periodic job, hãy xác nhận:

1. Xác định job là one-shot, fixed-rate, fixed-delay hay calendar schedule.
2. Xác định owner của scheduler và vòng đời của owner.
3. Chọn initial delay, period/delay và đơn vị thời gian phù hợp.
4. Đo thời gian chạy và đặt timeout cho dependency.
5. Xác định hành vi khi task ném exception.
6. Định nghĩa retry policy và backoff nếu cần.
7. Quy định cancellation có interrupt hay chỉ ngăn lần chạy sau.
8. Kiểm tra task có thể overlap qua worker dispatch hay không.
9. Đặt giới hạn số job và queue/admission control.
10. Bật remove-on-cancel nếu dùng ScheduledThreadPoolExecutor và thường xuyên hủy lịch.
11. Đặt shutdown policy cho delayed và periodic task.
12. Đóng scheduler, worker pool và resource theo đúng thứ tự.
13. Khôi phục TCCL, xóa ThreadLocal và gỡ callback/registry.
14. Đo queue, active thread, schedule lag, duration, failure và last success.
15. Kiểm thử exception, timeout, cancellation, overload, config reload và shutdown.
16. Với nhiều replica, xác định job chạy trên mỗi node hay chỉ một owner toàn cục.

ScheduledExecutorService phù hợp với các lịch chạy trong bộ nhớ của một process. Để dùng an toàn, hãy chọn fixed-rate hoặc fixed-delay theo semantics nghiệp vụ, xử lý exception để không vô tình làm dừng lịch, hủy task theo owner và shutdown executor bằng deadline. Theo dõi cả queue, thread, task duration và schedule lag giúp phát hiện lịch bị trễ trước khi nó ảnh hưởng đến công việc chính của ứng dụng.

