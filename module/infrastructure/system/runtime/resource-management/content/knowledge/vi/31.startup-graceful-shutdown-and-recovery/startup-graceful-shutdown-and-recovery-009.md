# Quản lý shutdown hook và thứ tự với lifecycle của framework

Khi JVM dừng, ứng dụng phải ngừng nhận công việc mới, hoàn tất hoặc hủy công việc đang chạy, rồi đóng các tài nguyên theo thứ tự phù hợp. Một ứng dụng Java thường có nhiều lớp lifecycle: JVM shutdown hooks, lifecycle của framework, bean destruction callbacks, server listener, executor, scheduler, connection pool, HTTP client và telemetry exporter. Nếu mỗi thành phần tự đăng ký một shutdown hook, thứ tự đóng có thể trở nên khó dự đoán và một resource có thể bị đóng trong khi component khác vẫn cần dùng nó.

Nguyên tắc quan trọng là **JVM shutdown hook khởi phát việc dừng process; framework lifecycle điều phối thứ tự dừng các thành phần thuộc application context**. Trong module **RUNTIME_RESOURCE_MANAGEMENT**, quản lý đúng thứ tự này giúp tránh task bị bỏ dở, connection bị đóng quá sớm, thread bị treo và resource leak trong lúc shutdown.

## 1. Các lớp lifecycle trong một ứng dụng Java

Một process Java có thể có nhiều lớp lifecycle khác nhau:

| Lớp | Vai trò | Ví dụ |
|---|---|---|
| JVM lifecycle | Bắt đầu quá trình shutdown của process | Shutdown hooks |
| Framework context | Điều phối dừng component trong application | Spring ApplicationContext |
| Component lifecycle | Ngừng nhận việc và hoàn tất công việc đang chạy | Server, listener, consumer |
| Resource destruction | Giải phóng resource được component sở hữu | DataSource, HTTP client, executor |
| Process/container lifecycle | Áp deadline và kết thúc process | Kubernetes, systemd, container runtime |

Mỗi lớp có contract riêng. Không nên dùng JVM hook để thay thế framework lifecycle nếu framework đã cung cấp cơ chế đóng context.

## 2. JVM shutdown hook là gì?

JVM shutdown hook là một thread được đăng ký với Runtime để chạy khi JVM bắt đầu quá trình shutdown bình thường.

Ví dụ:

~~~java
Thread hook = new Thread(
        () -> System.out.println("JVM is shutting down"),
        "application-shutdown"
);

Runtime.getRuntime().addShutdownHook(hook);
~~~

Khi shutdown bắt đầu, JVM khởi chạy các hook đã đăng ký. Hook chạy trong thread riêng và cần hoàn tất trước khi JVM kết thúc bình thường.

Shutdown hook phù hợp cho một thao tác cấp process cần thực hiện khi JVM dừng, hoặc làm điểm nối tới một lifecycle coordinator. Hook không phải scheduler để quản lý thứ tự đóng mọi bean và resource.

## 3. Thứ tự chạy nhiều shutdown hook không được bảo đảm

Nếu đăng ký nhiều hook, JVM không bảo đảm thứ tự chúng bắt đầu hoặc hoàn tất. Các hook có thể được khởi chạy đồng thời.

Ví dụ không an toàn:

~~~java
Runtime.getRuntime().addShutdownHook(
        new Thread(dataSource::close, "close-database")
);

Runtime.getRuntime().addShutdownHook(
        new Thread(workerExecutor::shutdown, "stop-workers")
);
~~~

Không thể giả định executor luôn dừng trước DataSource chỉ vì hook được đăng ký sau hoặc trước. Nếu DataSource đóng trong khi worker vẫn chạy query, worker có thể thất bại hoặc giữ trạng thái dở dang.

Nếu các thao tác có dependency, hãy đặt thứ tự trong một coordinator duy nhất hoặc giao việc cho framework lifecycle có semantics rõ ràng.

## 4. Shutdown hook không phải cơ chế đảm bảo cleanup tuyệt đối

Shutdown hooks chỉ chạy trong những đường shutdown mà JVM có thể thực hiện shutdown sequence. Chúng không bảo đảm chạy trong mọi tình huống:

- Process bị kill cưỡng bức.
- Máy hoặc node mất điện.
- Kernel crash.
- Container runtime hoặc host dừng đột ngột.
- Runtime gọi halt thay vì shutdown bình thường.
- JVM bị crash ở trạng thái không thể thực thi hook.

Trong Kubernetes, SIGTERM thường cho JVM cơ hội bắt đầu shutdown bình thường; SIGKILL khi hết grace period sẽ không cho hook chạy. Vì vậy, dữ liệu và resource cần an toàn trước crash, không dựa duy nhất vào shutdown hook để commit dữ liệu hoặc cleanup bắt buộc.

## 5. Shutdown hook không nên gọi System.exit()

Không gọi System.exit() bên trong shutdown hook. Khi shutdown sequence đã được khởi chạy, một lời gọi exit tiếp theo có thể chờ vô hạn trong lúc các hook đang chạy và tạo deadlock.

Cũng không dùng Runtime.halt() để ép kết thúc một hook khác. halt bỏ qua shutdown sequence và có thể bỏ qua các cleanup còn lại.

Hook nên gọi một phương thức đóng có contract rõ, chờ trong một thời gian hữu hạn và ghi nhận kết quả.

## 6. Hook có thể làm JVM shutdown bị treo

JVM chờ các shutdown hook hoàn tất trong shutdown sequence bình thường. Nếu một hook chờ vô hạn, process có thể không kết thúc.

Các nguyên nhân thường gặp:

- Gọi network API không có timeout.
- Chờ executor không có deadline.
- Chờ lock do thread khác giữ nhưng thread đó không còn tiến triển.
- Hook chờ một hook khác theo thứ tự không được bảo đảm.
- Flush telemetry hoặc log exporter vô thời hạn.
- Tạo thread mới rồi chờ thread đó kết thúc nhưng không có timeout.

Mọi thao tác shutdown cần có deadline hoặc timeout hữu hạn. Khi hết ngân sách, ghi nhận phần cleanup chưa hoàn tất và để supervisor kết thúc process theo policy.

## 7. Framework lifecycle và JVM hook có vai trò khác nhau

Framework lifecycle hiểu các component thuộc application context và dependency giữa chúng. JVM hook chỉ biết một thread cần được gọi khi process shutdown.

Một framework có thể tự đăng ký một JVM shutdown hook để đóng context. Khi hook đó chạy, framework lần lượt dừng lifecycle component và gọi destruction callback theo quy tắc của nó.

Nếu ứng dụng tự thêm một hook khác để đóng từng bean, hai luồng shutdown có thể chạy song song và phá vỡ dependency ordering. Hãy dùng một lifecycle owner cho mỗi resource.

## 8. Spring ApplicationContext và shutdown integration

Trong ứng dụng Spring, đóng ApplicationContext sẽ kích hoạt lifecycle shutdown và destruction callbacks. Spring Boot thường quản lý việc đóng application context khi JVM shutdown; Spring Framework cũng cung cấp registerShutdownHook() cho context khi ứng dụng cần đăng ký rõ ràng.

Cần kiểm tra cách context được tạo và quản lý trong phiên bản/framework cụ thể. Nếu Spring Boot đã quản lý shutdown hook, không đăng ký thêm hook chỉ để gọi close() lần nữa.

Đối với context được tạo thủ công, có thể dùng try-with-resources hoặc gọi close() ở owner lifecycle phù hợp. Tránh để nhiều component cùng nghĩ mình là owner của cùng một context.

## 9. Thứ tự stop của SmartLifecycle

Spring cung cấp Lifecycle và SmartLifecycle để component tham gia start/stop của ApplicationContext.

SmartLifecycle có phase. Các component có phase cao hơn được start sau các component phase thấp hơn và được stop trước các component phase thấp hơn.

Ví dụ về ý tưởng ordering:

| Component | Phase minh họa | Ý định |
|---|---:|---|
| Inbound listener/server | 300 | Dừng nhận request sớm |
| Message consumer | 250 | Dừng nhận message mới |
| Worker/drain coordinator | 200 | Hoàn tất công việc đang chạy |
| Internal scheduler | 100 | Dừng lịch tạo việc mới |
| Shared dependency/resource | 0 | Đóng sau khi consumer đã dừng |

Giá trị phase chỉ là ví dụ. Cần chọn theo dependency thực tế và semantics của framework. Không gán phase chỉ để tạo thứ tự số đẹp.

## 10. Stop phase và destruction callback là hai bước khác nhau

Khi Spring context đóng, lifecycle processor dừng các bean tham gia Lifecycle/SmartLifecycle. Sau đó framework thực hiện bean destruction callbacks như @PreDestroy, DisposableBean.destroy() hoặc configured destroy method.

Vì vậy, stop và destroy không phải một callback duy nhất:

- Stop: ngừng nhận việc, ngừng hoạt động và drain component.
- Destroy: giải phóng resource và kết thúc vòng đời bean.

Ví dụ server có thể ngừng accept request trong stop phase, chờ request đang xử lý kết thúc, rồi đóng socket và executor trong destruction phase. Nếu đóng socket hoặc pool quá sớm, component khác có thể còn cần chúng trong lúc drain.

## 11. @PreDestroy dùng cho cleanup của bean

Jakarta @PreDestroy hoặc annotation tương ứng trong framework có thể đánh dấu phương thức cleanup khi bean bị destroy.

~~~java
@Component
final class LocalCache {

    @PreDestroy
    void close() {
        clearTemporaryState();
    }
}
~~~

Phương thức này phù hợp với cleanup đồng bộ, ngắn và thuộc ownership của bean. Không nên dùng nó để tự điều phối toàn bộ application shutdown hoặc chờ lâu cho các tác vụ bất đồng bộ.

Nếu cleanup cần thứ tự giữa nhiều component, dùng lifecycle phase hoặc dependency graph thay vì dựa vào thứ tự ngẫu nhiên của các callback độc lập.

## 12. DisposableBean và destroy method

Spring hỗ trợ các contract như DisposableBean.destroy() và destroy method được cấu hình trên bean. Chúng là những cách khai báo destruction callback.

Không nên triển khai nhiều cơ chế cleanup trùng nhau cho cùng một resource nếu chúng có thể gọi close nhiều lần. Chọn một owner và làm close idempotent nếu nhiều đường gọi vẫn có thể xảy ra.

Khi một bean cần đóng resource do chính nó tạo, destruction callback là nơi phù hợp. Khi cần dừng traffic hoặc drain task, thực hiện ở lifecycle stop phase trước đó.

## 13. Dependency ordering khi destroy bean

Spring container theo dõi dependency giữa bean. Bean phụ thuộc thường được destroy trước bean mà nó phụ thuộc, để dependency còn sống trong lúc dependent bean cleanup.

Ví dụ service phụ thuộc DataSource: service phải được dừng/destroy trước DataSource để không còn gọi database khi pool đóng.

Không dựa vào thứ tự khai báo bean trong source file để suy ra destruction order. Khai báo dependency thực sự bằng constructor injection hoặc dependency metadata để framework biết quan hệ ownership.

## 14. @Order không phải cơ chế tổng quát cho shutdown ordering

@Order có thể ảnh hưởng thứ tự của một số collection injection, filter, interceptor hoặc callback theo contract tương ứng. Nó không phải cơ chế tổng quát để sắp xếp mọi bean destruction callback.

Với Spring SmartLifecycle, dùng phase. Với bean dependency, khai báo dependency. Với một chuỗi cleanup riêng, dùng coordinator có thứ tự rõ ràng.

Luôn xác minh semantics của annotation/API cụ thể; không suy ra thứ tự shutdown chỉ từ một annotation tên Order.

## 15. Mô hình shutdown theo dependency graph

Hãy mô tả resource dependency trước khi chọn thứ tự đóng.

Ví dụ:

~~~text
Inbound traffic
      |
      v
Request handlers -----> JDBC DataSource
      |                         ^
      v                         |
Worker executor ---------------+
      |
      v
HTTP client -----> Remote service

Telemetry exporter receives events from all components
      |
      v
Telemetry backend
~~~

Inbound traffic phải dừng trước để không tạo thêm request. Worker cần hoàn tất trước khi DataSource và HTTP client đóng. Telemetry exporter nên flush sau khi các component phát sinh telemetry đã dừng, nhưng trước khi process hết shutdown budget.

Đây là dependency graph khái niệm; hệ thống thực tế có thể cần nhiều phase hoặc coordinator hơn.

## 16. Thứ tự shutdown điển hình

Một trình tự thường dùng:

1. Đánh dấu instance không còn ready.
2. Ngừng nhận request, message và scheduled work mới.
3. Ngừng admission vào queue hoặc semaphore.
4. Drain request/task đang chạy trong deadline.
5. Hủy task pending đã hết hạn hoặc không còn giá trị.
6. Đóng transaction và trả connection/buffer/file handle.
7. Hoàn tất shutdown executor, scheduler và consumer sau khi intake đã dừng và công việc được drain.
8. Đóng HTTP client, DataSource và resource pool.
9. Flush log/trace/metric exporter với timeout.
10. Hoàn tất context close và cho process kết thúc.

Thứ tự cụ thể phụ thuộc component ownership. Ví dụ executor có thể cần sống trong lúc drain; connection pool phải sống cho tới khi worker cuối cùng trả connection.

## 17. Ngừng nhận việc trước khi drain

Graceful shutdown bắt đầu bằng việc chặn công việc mới. Nếu chỉ chờ executor rỗng nhưng server vẫn nhận request, queue có thể tiếp tục được nạp và drain không bao giờ hoàn tất.

Các bước thường gồm:

- Readiness chuyển sang false.
- Load balancer/service discovery ngừng route request mới.
- Server ngừng accept connection mới hoặc ngừng nhận request mới theo framework.
- Message consumer pause/stop polling.
- Scheduler ngừng tạo job mới.
- Admission gate từ chối operation mới.
- Queue không nhận task mới ngoài policy đã định.

Lưu ý readiness propagation có độ trễ. Server có thể cần tiếp tục giữ connection hiện tại trong lúc ngừng accept request mới.

## 18. Drain in-flight request và task

Drain là chờ các operation đã được nhận hoàn tất trong một khoảng thời gian hữu hạn.

Cần biết chính xác thế nào là in-flight:

- Request đã vào handler.
- Task đã submit nhưng chưa chạy.
- Task đang chạy trong executor.
- Message đã nhận nhưng chưa ack.
- Future đang chờ downstream.
- Transaction đang mở.
- Stream hoặc response body chưa được consume/close.

Không chỉ đếm active thread. Một task có thể đã submit và đang nằm trong queue; một async operation có thể tiếp tục sau khi thread submit đã return.

Dùng lifecycle tracker hoặc framework/server metrics để xác định số operation còn sống.

## 19. Bounded drain deadline

Không chờ vô hạn để mọi request hoàn tất. Đặt một drain deadline nhỏ hơn tổng shutdown grace period để còn thời gian cleanup.

Ví dụ:

~~~java
long deadline = System.nanoTime()
        + TimeUnit.SECONDS.toNanos(20);

while (inFlight.get() > 0) {
    long remaining = deadline - System.nanoTime();

    if (remaining <= 0) {
        break;
    }

    TimeUnit.NANOSECONDS.sleep(
            Math.min(remaining, TimeUnit.MILLISECONDS.toNanos(100))
    );
}
~~~

Ví dụ minh họa polling; production nên dùng Condition, CountDownLatch, Phaser hoặc lifecycle callback để tránh polling không cần thiết. Dùng System.nanoTime() cho elapsed time và deadline nội bộ.

Khi deadline hết, áp dụng policy rõ: cancel task còn lại, ghi số lượng chưa hoàn tất và tiếp tục đóng resource theo contract.

## 20. Executor shutdown và task pending

Với ExecutorService, shutdown() ngừng nhận task mới nhưng cho task đã submit tiếp tục chạy. awaitTermination() chờ trong thời gian giới hạn. shutdownNow() yêu cầu interrupt các task đang chạy và trả về các task chưa bắt đầu theo implementation contract.

~~~java
executor.shutdown();

try {
    if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
        List<Runnable> neverStarted = executor.shutdownNow();
        recordPendingTasks(neverStarted.size());

        if (!executor.awaitTermination(2, TimeUnit.SECONDS)) {
            recordExecutorDidNotTerminate();
        }
    }
} catch (InterruptedException interrupted) {
    List<Runnable> neverStarted = executor.shutdownNow();
    recordPendingTasks(neverStarted.size());
    Thread.currentThread().interrupt();
}
~~~

shutdownNow() không bảo đảm task đang chạy dừng ngay. Task phải phản ứng với interruption hoặc cancellation. Task chưa chạy có thể cần cleanup lease/permit đã acquire trước khi submit.

## 21. Không đóng dependency khi worker vẫn còn sử dụng

Nếu worker còn chạy query, không đóng DataSource trước worker. Nếu callback còn gửi HTTP, không đóng HTTP client trước callback. Nếu task còn giữ ByteBuf, không dispose allocator hoặc pool trước khi ownership kết thúc.

Một quy tắc hữu ích là đóng theo chiều ngược dependency: component sử dụng resource dừng trước, resource được sử dụng đóng sau.

Khi shutdown deadline hết nhưng worker không dừng, cần policy cuối cùng. Có thể đóng resource để buộc operation fail, nhưng phải hiểu đây là forced shutdown và ghi nhận task/transaction có thể bị gián đoạn.

## 22. Đóng connection pool sau transaction và worker

Một trình tự database thường là:

1. Ngừng nhận request/job mới.
2. Chờ transaction hiện tại commit/rollback.
3. Chờ worker không còn dùng DataSource.
4. Đóng DataSource/pool.
5. Đóng database-related scheduler/maintenance component nếu pool không tự quản lý.

Không gọi DataSource.close() từ nhiều bean độc lập. Xác định bean sở hữu pool và một lifecycle path duy nhất để đóng.

Connection leak hoặc transaction treo có thể làm drain không hoàn tất. Theo dõi active connection, transaction age và shutdown remaining time.

## 23. Đóng HTTP client và socket

HTTP client có thể quản lý connection pool, selector/event loop, timer và response body. Trước khi close:

- Ngừng gửi request mới.
- Hủy hoặc hoàn tất request đang chờ theo policy.
- Đọc hoặc đóng response body.
- Chờ transport hoàn tất cleanup.
- Đóng client và event loop.
- Giải phóng buffer/native resource nếu API yêu cầu.

Không chỉ đóng client rồi giả định mọi future đã hoàn tất. Kiểm tra semantics close của client library và cancellation của request.

## 24. Scheduler phải dừng tạo việc mới

ScheduledExecutorService hoặc framework scheduler có thể tiếp tục trigger task trong lúc shutdown. Dừng scheduler sớm trong quá trình ngừng nhận việc.

Phân biệt task đang chạy với task đã schedule nhưng chưa chạy. Chính sách có thể:

- Không chạy delayed task sau shutdown.
- Cho periodic task hiện tại hoàn tất.
- Cancel scheduled future.
- Ghi nhận task bị bỏ.
- Cleanup resource/lease được giữ bởi task pending.

Không để scheduler tự tạo task mới sau khi worker executor hoặc dependency đã đóng.

## 25. Shutdown hook chỉ làm bridge tới framework context

Nếu framework đã sở hữu application context, hook cấp JVM nên gọi đúng một phương thức close/context shutdown do framework quản lý. Không thêm hook riêng cho DataSource, executor, HTTP client và scheduler nếu các resource đã là bean lifecycle-managed.

Một hook đơn giản:

~~~java
Thread hook = new Thread(() -> {
    try {
        applicationContext.close();
    } catch (RuntimeException error) {
        logger.error("Application context shutdown failed", error);
    }
}, "application-context-shutdown");

Runtime.getRuntime().addShutdownHook(hook);
~~~

Ví dụ chỉ dùng khi applicationContext không được framework hoặc launcher quản lý shutdown hook sẵn. Nếu framework đã đăng ký hook tự động, đăng ký thêm hook này có thể tạo hai đường close cạnh tranh.

## 26. Một shutdown coordinator cho ứng dụng tự quản lý

Ứng dụng không dùng framework lifecycle có thể tạo một coordinator duy nhất, với các phase và timeout rõ ràng.

~~~java
final class ShutdownCoordinator {
    private final AtomicBoolean started = new AtomicBoolean();
    private final Server server;
    private final ExecutorService workers;
    private final DataSourceOwner database;
    private final Telemetry telemetry;

    ShutdownCoordinator(
            Server server,
            ExecutorService workers,
            DataSourceOwner database,
            Telemetry telemetry) {
        this.server = server;
        this.workers = workers;
        this.database = database;
        this.telemetry = telemetry;
    }

    void shutdown() {
        if (!started.compareAndSet(false, true)) {
            return;
        }

        server.stopAccepting();

        workers.shutdown();
        boolean workersStopped = awaitWorkersOrCancel();
        if (!workersStopped) {
            recordForcedShutdown();
        }

        database.close();
        server.close();
        telemetry.flushWithTimeout();
    }

    private boolean awaitWorkersOrCancel() {
        try {
            if (workers.awaitTermination(10, TimeUnit.SECONDS)) {
                return true;
            }
            List<Runnable> pending = workers.shutdownNow();
            recordPendingTasks(pending.size());
            boolean stopped = workers.awaitTermination(2, TimeUnit.SECONDS);
            if (!stopped) {
                recordExecutorDidNotTerminate();
            }
            return stopped;
        } catch (InterruptedException interrupted) {
            List<Runnable> pending = workers.shutdownNow();
            recordPendingTasks(pending.size());
            Thread.currentThread().interrupt();
            return false;
        }
    }
}
~~~

Đây là skeleton để minh họa ownership và thứ tự. Production cần tính tổng deadline, xử lý pending task cleanup, xác định thời điểm server close, và bảo đảm telemetry vẫn hoạt động đủ lâu để ghi nhận kết quả shutdown.

## 27. Idempotency khi nhiều tín hiệu shutdown tới cùng lúc

Shutdown có thể được khởi tạo bởi JVM hook, framework event, admin endpoint hoặc orchestrator signal. Nếu nhiều đường cùng gọi close, resource có thể bị đóng lặp hoặc phase bị chạy đồng thời.

Dùng state machine hoặc atomic guard để bảo đảm một owner điều phối:

~~~java
enum State {
    RUNNING,
    STOPPING,
    STOPPED
}
~~~

Chuyển trạng thái bằng atomic compare-and-set. Các lần gọi tiếp theo nên chờ kết quả shutdown đang diễn ra hoặc return theo contract, không bắt đầu một sequence thứ hai.

Close method của từng resource cũng nên idempotent nếu API cho phép, nhưng idempotent close không thay thế ownership rõ ràng.

## 28. Startup và shutdown có thể race

Một signal shutdown có thể tới trong khi application đang startup. Ví dụ listener đã mở nhưng dependency chưa sẵn sàng, hoặc executor đã tạo nhưng scheduler chưa được khởi tạo.

Cần xử lý:

- Chỉ publish readiness sau khi startup phase bắt buộc hoàn tất.
- Shutdown trong startup phải đóng những resource đã tạo.
- Không giả định mọi bean/resource đã tồn tại.
- Đăng ký ownership ngay khi tạo resource thành công.
- Nếu startup thất bại, rollback theo thứ tự ngược với creation.
- Không để background task bắt đầu trước khi lifecycle state là RUNNING.

Một coordinator nên biết resource nào đã khởi tạo để cleanup an toàn khi startup chỉ hoàn tất một phần.

## 29. Spring SmartLifecycle mẫu cho inbound component

Một inbound component có thể dùng SmartLifecycle để dừng sớm theo phase:

~~~java
@Component
final class InboundListenerLifecycle implements SmartLifecycle {
    private volatile boolean running;
    private boolean stopped;

    @Override
    public synchronized void start() {
        if (running) {
            return;
        }
        startListener();
        running = true;
        stopped = false;
    }

    @Override
    public void stop(Runnable callback) {
        try {
            stopInternal();
        } catch (RuntimeException failure) {
            recordStopFailure(failure);
            throw failure;
        } finally {
            callback.run();
        }
    }

    @Override
    public void stop() {
        stopInternal();
    }

    private synchronized void stopInternal() {
        if (stopped) {
            return;
        }

        try {
            stopAcceptingNewRequests();
            drainCurrentRequests();
        } finally {
            running = false;
            stopped = true;
        }
    }

    @Override
    public boolean isRunning() {
        return running;
    }

    @Override
    public int getPhase() {
        return 300;
    }
}
~~~

Ví dụ lược bỏ API của listener và error policy. Với stop(Runnable), phải gọi callback khi component đã dừng; nếu callback không được gọi, lifecycle processor có thể chờ tới timeout của phase. Nếu stop gặp lỗi, ghi nhận lỗi trước khi hoàn tất callback theo policy để framework không phải chờ vô hạn. Drain phải có deadline riêng và không block vô hạn.

## 30. SmartLifecycle phase cho consumer và dependency

Consumer thường phải ngừng poll/receive trước khi worker hoặc dependency đóng. Một cách tổ chức:

- Consumer có phase cao để dừng sớm.
- Worker/drain component ở phase kế tiếp để hoàn tất message đã nhận.
- DataSource hoặc client dependency ở phase thấp hơn để chỉ đóng sau khi consumer/worker đã dừng.

Kiểm tra chính xác thứ tự stop của framework và phase của các bean. Với cùng phase, framework có thể xử lý nhiều component theo cơ chế riêng; không dựa vào thứ tự khai báo class để tạo dependency.

Nếu hai component cần thứ tự tuyệt đối, thể hiện dependency hoặc dùng coordinator thay vì dựa vào scheduling ngẫu nhiên.

## 31. @PreDestroy không phù hợp cho drain dài

@PreDestroy phù hợp để đóng resource thuộc bean, nhưng không phải nơi tốt để chờ một workflow drain phức tạp kéo dài.

Ví dụ, một bean DataSource có thể đóng pool ở destroy phase sau khi các dependent component đã stop. Một server listener nên dùng lifecycle stop để ngừng accept và drain request trước đó.

Không đặt sleep hoặc polling vô hạn trong @PreDestroy. Nếu framework có timeout cho lifecycle phase, cấu hình nó có chủ đích và giữ mỗi callback trong ngân sách.

## 32. Framework khác cũng có lifecycle contract riêng

Các framework có API shutdown riêng: CDI container có @PreDestroy, Quarkus có shutdown event, Micronaut có bean destruction/lifecycle event, Jakarta EE có application lifecycle callback. Tên API và thứ tự cụ thể khác nhau theo framework và version.

Quy tắc áp dụng chung:

1. Dùng framework-managed lifecycle cho component thuộc container.
2. Dùng JVM hook chỉ ở cấp process khi cần bridge.
3. Không giả định framework callback order giống framework khác.
4. Đọc contract của version đang dùng.
5. Kiểm thử thứ tự thật trong ứng dụng tích hợp.

Không trộn nhiều lifecycle mechanism cho cùng một resource nếu không có một owner điều phối.

## 33. Grace period của Kubernetes và shutdown hook

Khi Kubernetes kết thúc Pod, kubelet bắt đầu termination grace period. Nếu có preStop hook, hook đó chạy trước khi container nhận SIGTERM; thời gian preStop nằm trong grace period tổng.

Sau đó container nhận tín hiệu dừng, JVM có cơ hội chạy shutdown hooks và framework lifecycle. Nếu process chưa kết thúc khi grace period hết, runtime có thể gửi SIGKILL.

Vì vậy, tổng ngân sách phải tính cả:

- preStop duration.
- readiness/load balancer propagation.
- stop accepting traffic.
- drain in-flight requests.
- executor and consumer shutdown.
- resource close.
- telemetry flush.
- safety margin trước SIGKILL.

Không cấu hình drain timeout bằng toàn bộ terminationGracePeriodSeconds; phải chừa thời gian cho các phase còn lại.

## 34. SIGTERM, SIGINT và SIGKILL

SIGTERM thường là yêu cầu kết thúc có thể xử lý. JVM trên môi trường Unix-like thường bắt tín hiệu này để khởi động shutdown sequence.

SIGINT thường tương ứng với interrupt từ terminal và cũng có thể khởi động shutdown sequence.

SIGKILL không thể bị process bắt hoặc xử lý. JVM không thể chạy shutdown hook khi nhận SIGKILL.

Container image cần chạy JVM làm process được nhận signal phù hợp. Nếu shell wrapper hoặc init process đứng trước JVM, cần bảo đảm signal được forward đúng cách; exec form trong container entrypoint thường giúp JVM trở thành process nhận signal trực tiếp.

## 35. systemd và external supervisor timeout

systemd hoặc supervisor có thể gửi SIGTERM rồi chờ TimeoutStopSec trước khi kết thúc process cưỡng bức theo policy.

Ứng dụng phải đặt shutdown budget nhỏ hơn timeout của supervisor và không giả định hook sẽ được chờ vô hạn.

Nếu nhiều lớp supervisor lồng nhau, hiểu timeout của từng lớp: orchestrator, container runtime, init process và service manager. Deadline hiệu dụng là giới hạn nhỏ nhất mà process thực sự phải tuân theo.

## 36. Telemetry và log phải flush gần cuối

Trong shutdown, log và telemetry giúp ghi nhận phase nào thành công hoặc thất bại. Nhưng exporter cũng là resource có thể block.

Một thứ tự thường dùng:

1. Dừng request/task mới.
2. Drain operation đang chạy.
3. Đóng application resources.
4. Ghi kết quả cleanup và shutdown metrics.
5. Flush telemetry/log exporter với timeout.
6. Đóng exporter.

Không đóng telemetry exporter trước khi các component khác phát ra log cuối cùng. Ngược lại, không để flush exporter chờ vô hạn và làm process bị treo.

## 37. Deadline tổng và ngân sách từng phase

Đặt một deadline tổng khi shutdown bắt đầu, sau đó phân bổ budget cho từng phase. Không reset full timeout ở mỗi phase vì tổng thời gian có thể vượt grace period.

Ví dụ ngân sách minh họa cho grace period 40 giây:

| Phase | Budget |
|---|---:|
| Stop accepting và readiness propagation | 5 giây |
| Drain request/task | 20 giây |
| Cancel và executor termination | 5 giây |
| Close pool/client/resource | 4 giây |
| Flush telemetry/log | 3 giây |
| Safety margin | 3 giây |

Các con số phải dựa trên SLA, workload và supervisor timeout. Dùng monotonic clock để tính remaining time và truyền phần còn lại cho phase tiếp theo.

## 38. Không để shutdown deadlock

Deadlock có thể xảy ra nếu hook giữ lock rồi chờ worker, trong khi worker cần cùng lock để hoàn tất; hoặc framework lifecycle chờ callback mà callback chờ một dependency đã đóng.

Tránh:

- Chờ hook khác theo thứ tự giả định.
- Giữ synchronized lock trong lúc gọi close/network.
- Chờ executor trong khi đang giữ lock mà task cần.
- Đóng dependency trước dependent component.
- Callback stop không gọi completion.
- Gọi close lồng nhau tạo vòng chờ.

Thread dump trong lúc shutdown có thể giúp xác định thread đang chờ ở đâu. Ghi phase và remaining deadline để phân biệt shutdown đang tiến triển với shutdown bị treo.

## 39. Observability cho shutdown

Ghi nhận các metric/log sau:

| Tín hiệu | Ý nghĩa |
|---|---|
| shutdown_started_total | Số lần process bắt đầu shutdown |
| shutdown_phase_duration_seconds | Thời gian từng phase |
| shutdown_phase_timeout_total | Phase hết budget |
| shutdown_inflight_at_start | Số request/task khi bắt đầu |
| shutdown_inflight_remaining | Operation còn lại sau drain |
| shutdown_cancelled_tasks_total | Task bị cancel |
| shutdown_pending_tasks_total | Task chưa bắt đầu bị bỏ |
| shutdown_resource_close_failures_total | Lỗi đóng resource |
| shutdown_hook_duration_seconds | Thời gian JVM hook |
| shutdown_telemetry_flush_seconds | Thời gian flush exporter |

Metric name là gợi ý. Dùng label có cardinality thấp như phase, resource type và outcome. Không dùng request ID hoặc tenant ID làm label.

Structured log nên ghi shutdown reason, signal nếu xác định được, phase, deadline remaining, in-flight count và exception category.

## 40. Kiểm thử shutdown ordering

Test shutdown phải xác minh thứ tự thực tế, không chỉ kiểm tra process exit code.

Một test có thể dùng fake components ghi lại event:

~~~text
stop-inbound
drain-workers
close-database
close-http-client
flush-telemetry
context-closed
~~~

Các kịch bản cần kiểm tra:

1. JVM hook chỉ gọi một context close path.
2. Hai lần gọi shutdown không chạy cleanup hai lần.
3. Inbound listener ngừng nhận việc mới trước drain.
4. Worker hoàn tất trước khi DataSource đóng.
5. Pending task được cancel/cleanup đúng.
6. Async callback không dùng client sau khi client đóng.
7. Stop callback luôn được gọi.
8. Phase timeout không làm shutdown chờ vô hạn.
9. Startup failure vẫn đóng resource đã tạo.
10. SIGTERM cho phép graceful shutdown trong grace period.
11. SIGKILL không được giả định sẽ chạy cleanup.
12. Telemetry flush hoàn tất hoặc timeout theo budget.

Dùng latch, fake clock hoặc test hook để điều khiển thứ tự. Không dựa vào Thread.sleep() để suy ra một phase đã hoàn tất.

## 41. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Nhiều JVM hooks đóng từng resource | Hook chạy đồng thời, thứ tự không xác định | Một framework lifecycle owner/coordinator |
| Giả định hook đăng ký trước chạy trước | Dependency đóng sai thứ tự | Không dựa vào registration order |
| Hook chờ vô hạn | JVM shutdown treo | Deadline và timeout hữu hạn |
| Gọi System.exit() trong hook | Shutdown behavior khó kiểm soát | Hook chỉ gọi close coordinator |
| Dùng @PreDestroy để drain toàn hệ thống | Không có ordering/timeout phù hợp | Lifecycle stop phase và coordinator |
| Dựa vào @Order cho bean destruction | Thứ tự không theo contract mong muốn | SmartLifecycle phase/dependency graph |
| Đóng DataSource trước worker | Task đang chạy mất connection | Drain dependent trước dependency |
| Chỉ gọi executor.shutdown() | Task pending hoặc chạy lâu còn tồn tại | Await deadline, cancel và cleanup |
| Đóng telemetry quá sớm | Mất log/metric shutdown | Flush gần cuối |
| Dùng toàn bộ grace period cho drain | Không còn thời gian đóng resource | Chia budget và safety margin |
| Dựa vào hook để xử lý SIGKILL/crash | Cleanup không chạy | Thiết kế crash-safe và recovery |
| Không xử lý shutdown trong startup | Resource đã tạo bị bỏ lại | Track partial initialization và rollback |

## 42. Quy trình thiết kế shutdown lifecycle

1. **Lập bản đồ owner/dependency:** xác định component nào tạo, dùng và đóng từng resource.
2. **Chọn lifecycle owner:** framework context hoặc một coordinator cấp process.
3. **Dùng JVM hook làm bridge:** chỉ khi cần và không trùng hook framework.
4. **Đặt stop order:** inbound, consumer, worker/drain rồi tới dependency.
5. **Đặt destroy order:** đóng resource sau khi dependent component đã dừng.
6. **Đặt deadline tổng:** nhỏ hơn supervisor grace period và có safety margin.
7. **Đặt timeout từng phase:** không chờ vô hạn ở executor, network hoặc telemetry.
8. **Xử lý cancellation:** cleanup task pending, permit, connection và buffer đúng owner.
9. **Bảo đảm idempotency:** nhiều shutdown signal không tạo nhiều sequence.
10. **Kiểm thử:** xác minh ordering, timeout, partial startup và forced termination.

## 43. Checklist review

- [ ] Đã phân biệt JVM shutdown hook với framework lifecycle.
- [ ] Không dựa vào thứ tự đăng ký nhiều shutdown hooks.
- [ ] Chỉ có một owner điều phối context/process shutdown.
- [ ] Framework-managed context không bị đóng qua nhiều hook cạnh tranh.
- [ ] SmartLifecycle phase phản ánh đúng dependency và stop order.
- [ ] Stop phase được phân biệt với @PreDestroy/destroy callback.
- [ ] Bean dependency được khai báo rõ; không dựa vào thứ tự source file.
- [ ] @Order không bị dùng thay cho lifecycle phase.
- [ ] Inbound traffic và consumer dừng nhận việc mới trước drain.
- [ ] In-flight request, task, message và async callback được theo dõi.
- [ ] Executor shutdown có deadline, cancellation và pending-task cleanup.
- [ ] DataSource/HTTP client chỉ đóng sau khi dependent work kết thúc.
- [ ] Scheduler không tạo task mới sau khi shutdown bắt đầu.
- [ ] Close operation có ownership và idempotency rõ.
- [ ] Startup failure và shutdown/startup race có cleanup path.
- [ ] Tổng shutdown budget nhỏ hơn supervisor grace period.
- [ ] Kubernetes preStop được tính trong termination grace period.
- [ ] SIGKILL/crash không được giả định sẽ chạy hook.
- [ ] Telemetry flush có timeout và diễn ra sau application cleanup.
- [ ] Có metrics/logs cho phase duration, timeout và resource close failure.
- [ ] Đã test ordering, timeout, duplicate signal và forced termination.

Shutdown hook là điểm bắt đầu của shutdown ở cấp JVM, còn framework lifecycle mới là nơi phù hợp để điều phối component và resource theo dependency. Hãy dừng nhận việc trước, drain dependent operation khi connection/client còn sống, rồi đóng resource và flush telemetry trong một deadline tổng hữu hạn. Khi hook, stop phase và destruction callback có owner rõ ràng, ứng dụng có thể kết thúc có trật tự mà không phụ thuộc vào thứ tự chạy hook không được JVM bảo đảm.

