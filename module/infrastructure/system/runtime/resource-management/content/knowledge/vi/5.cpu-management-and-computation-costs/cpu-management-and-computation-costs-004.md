# Busy waiting, polling và vòng lặp không có điểm dừng

## 1. Vì sao vòng lặp chờ có thể trở thành sự cố CPU?

Ứng dụng thường phải chờ một điều kiện: dữ liệu xuất hiện trong queue, một worker hoàn tất, trạng thái đơn hàng thay đổi, kết nối sẵn sàng hoặc một dịch vụ bên ngoài phản hồi. Cách chờ ảnh hưởng trực tiếp tới chi phí CPU, độ trễ, khả năng mở rộng và mức tiêu thụ năng lượng của ứng dụng.

Một vòng lặp liên tục kiểm tra điều kiện mà không nhường CPU có thể tiêu thụ gần trọn một lõi xử lý dù không tạo ra tiến triển hữu ích. Nếu nhiều thread cùng làm như vậy, chúng có thể chiếm hết CPU quota của container, làm chậm request thật sự và khiến các tác vụ cần CPU không có đủ thời gian chạy.

Trong module **RUNTIME_RESOURCE_MANAGEMENT**, chi phí tính toán cần được quản lý cùng với thread, bộ nhớ, file, socket và pool. Bài này tập trung vào ba kiểu hành vi thường gặp:

- **Busy waiting (chờ bận):** thread liên tục kiểm tra một điều kiện trong vòng lặp và tiếp tục chạy khi điều kiện chưa thỏa.
- **Polling (thăm dò):** ứng dụng kiểm tra trạng thái theo từng lần, thường có khoảng nghỉ giữa các lần kiểm tra.
- **Vòng lặp không có điểm dừng:** vòng lặp không có điều kiện kết thúc khả thi, không phản hồi cancellation hoặc không thể thoát khi hệ thống shutdown.

Ba khái niệm có thể chồng lấp. Một vòng polling không có giới hạn có thể trở thành busy waiting nếu không có khoảng nghỉ. Một vòng lặp vô hạn có thể hợp lệ trong event loop hoặc worker service nếu nó có cơ chế chờ, shutdown và xử lý lỗi rõ ràng. Điều cần đánh giá là vòng lặp có tạo tiến triển, tiêu thụ CPU hợp lý và có thể kết thúc đúng lúc hay không.

## 2. Busy waiting hoạt động như thế nào?

Busy waiting là cách chờ bằng cách lặp đi lặp lại một phép kiểm tra:

    while (!condition) {
        // tiếp tục kiểm tra
    }

Trong thời gian condition chưa đúng, thread vẫn ở trạng thái thực thi. CPU liên tục đọc trạng thái, thực hiện nhánh rẽ và quay lại đầu vòng lặp. Nếu điều kiện chỉ thay đổi sau một thao tác I/O hoặc do thread khác cập nhật, phần lớn chu kỳ CPU có thể bị tiêu tốn vào việc kiểm tra lặp lại.

Ví dụ:

    while (!dataReady) {
        // không có công việc hữu ích
    }

Nếu dataReady không đổi trong một giây, vòng lặp có thể chạy hàng triệu lần tùy CPU và JIT. Việc đọc một biến đơn giản không có nghĩa là chi phí bằng không: còn có instruction, cache coherence, branch và cạnh tranh tài nguyên với thread khác.

### 2.1. Tác động lên CPU và các thread khác

Busy waiting gây ra một số hệ quả:

1. **Chiếm CPU:** thread chờ vẫn được scheduler cấp thời gian chạy.
2. **Giảm throughput:** thread xử lý request hoặc tác vụ thực sự phải cạnh tranh CPU.
3. **Tăng latency:** công việc quan trọng có thể phải chờ được scheduler phân bổ thời gian.
4. **Tăng điện năng và nhiệt:** CPU hoạt động liên tục dù không có tiến triển.
5. **Tăng cạnh tranh cache và memory bus:** nhiều core cùng đọc/ghi trạng thái có thể làm cache line di chuyển giữa core.
6. **Gây hiệu ứng dây chuyền:** khi CPU bị chiếm, GC, I/O completion, health check và tác vụ quản trị cũng có thể chậm.

Một thread busy waiting không nhất thiết làm CPU toàn hệ thống đạt 100% nếu máy có nhiều core. Tuy nhiên, nó vẫn có thể chiếm một phần đáng kể capacity. Trong container chỉ được cấp một hoặc hai vCPU, một vòng chờ bận có thể chiếm phần lớn ngân sách CPU được phép dùng.

### 2.2. Busy waiting và vòng lặp không có tiến triển

Một vòng lặp có thể chạy rất nhanh nhưng không làm thay đổi trạng thái hệ thống:

    while (queue.isEmpty()) {
        // không nhận việc, không block, không nghỉ
    }

Nếu queue rỗng trong thời gian dài, thread chỉ tiêu thụ CPU để kiểm tra lại. Đây là busy waiting điển hình.

Một vòng lặp khác có thể làm một ít công việc nhưng không có điều kiện thoát:

    while (true) {
        refreshStatus();
    }

Nếu refreshStatus() gọi dịch vụ bên ngoài liên tục, vòng lặp không chỉ tiêu thụ CPU mà còn tạo tải mạng và tải cho dependency. Nếu hàm phát sinh exception mà không được xử lý đúng, worker có thể chết hoặc lặp lỗi với tốc độ cao.

Vòng lặp có while (true) không tự động là sai. Worker daemon, event loop hoặc message consumer có thể cần chạy suốt vòng đời service. Nhưng vòng lặp đó phải có điểm chờ, điều kiện shutdown, giới hạn lỗi và cơ chế dừng tác vụ đang chạy.

## 3. Polling: kiểm tra định kỳ có chi phí

Polling là cách kiểm tra trạng thái theo chu kỳ. Thay vì giữ CPU chạy liên tục, ứng dụng chờ một khoảng thời gian rồi kiểm tra lại.

Ví dụ:

    while (!isReady()) {
        Thread.sleep(100);
    }

Cách này giảm CPU so với busy waiting, nhưng vẫn có các chi phí:

- Mỗi lần polling đều gọi hàm kiểm tra, đọc trạng thái hoặc gửi request.
- Trạng thái có thể thay đổi ngay sau một lần kiểm tra, khiến ứng dụng chờ tới chu kỳ kế tiếp mới phát hiện.
- Khoảng polling ngắn làm tăng số lần kiểm tra và tải dependency.
- Khoảng polling dài làm tăng độ trễ phát hiện.
- Nhiều client polling cùng chu kỳ có thể tạo ra đợt tải đồng thời (thundering herd).

### 3.1. Độ trễ và tần suất polling

Giả sử một worker kiểm tra trạng thái mỗi 100 ms. Nếu trạng thái thay đổi ngay sau lần kiểm tra, worker có thể mất gần 100 ms mới phát hiện. Nếu kiểm tra mỗi 1 giây, số lần gọi giảm nhưng độ trễ phát hiện có thể gần một giây.

Với trạng thái thay đổi ngẫu nhiên và thời điểm thay đổi không tương quan với chu kỳ polling, độ trễ phát hiện trung bình thường xấp xỉ một nửa chu kỳ. Đây là mô hình gần đúng; tải hệ thống, scheduler và thời gian xử lý mỗi lần kiểm tra có thể làm kết quả khác đi.

| Chu kỳ kiểm tra | Số lần kiểm tra mỗi giây trên một worker | Độ trễ phát hiện tối đa do chu kỳ (xấp xỉ) |
|---:|---:|---:|
| 1 ms | 1.000 | 1 ms |
| 10 ms | 100 | 10 ms |
| 100 ms | 10 | 100 ms |
| 1 giây | 1 | 1 giây |
| 5 giây | 0,2 | 5 giây |

Bảng chỉ thể hiện chi phí và độ trễ do chu kỳ. Nó không tính thời gian gọi dependency, scheduler delay, timeout hoặc jitter.

### 3.2. Polling nội bộ và polling qua mạng

Polling một biến trong bộ nhớ có chi phí thấp hơn một HTTP request, nhưng vẫn cần tính đến số thread và tần suất kiểm tra. Polling qua mạng còn tạo tải lên socket, connection pool, server và hệ thống lưu trữ.

Ví dụ, 2.000 client polling một endpoint mỗi giây tạo khoảng 2.000 request mỗi giây ngay cả khi không có trạng thái mới. Nếu mỗi client polling 10 lần mỗi giây, lượng request tăng lên khoảng 20.000 mỗi giây. Một thay đổi nhỏ trong chu kỳ có thể nhân tải lên nhiều lần.

Khi cần theo dõi trạng thái từ xa, hãy xem xét webhook, event stream, message broker, long polling hoặc subscription nếu hệ thống hỗ trợ. Nếu bắt buộc polling, cần đặt tần suất, giới hạn concurrency, timeout và backoff.

### 3.3. Polling không giới hạn có thể làm quá tải dependency

Một vòng lặp kiểm tra trạng thái ngay sau khi nhận kết quả chưa hoàn tất có thể gọi dependency liên tục:

    while (!remoteJob.isComplete()) {
        remoteJob.fetchStatus();
    }

Trong ví dụ này, mỗi lần kiểm tra có thể mở request mạng, dùng connection và nhận response. Nếu job chạy trong nhiều phút, client có thể tạo lượng lớn request thừa. Khi nhiều job cùng chạy, tải sẽ tăng theo số job nhân với tần suất polling.

Cần đặt khoảng nghỉ hoặc chuyển sang cơ chế thông báo. Nếu trạng thái không thể thay đổi nhanh hơn một lần mỗi giây, polling hàng nghìn lần mỗi giây không tạo thêm thông tin hữu ích.

## 4. Vòng lặp không có điểm dừng

Một vòng lặp không có điểm dừng là vòng lặp mà điều kiện thoát không tồn tại, không thể đạt tới hoặc không được kiểm tra đúng cách. Lỗi có thể đến từ logic, trạng thái dùng chung, exception, hoặc thiếu cơ chế shutdown.

### 4.1. Điều kiện thoát không bao giờ thay đổi

Ví dụ:

    boolean stopped = false;

    Thread worker = new Thread(() -> {
        while (!stopped) {
            doWork();
        }
    });

Nếu stopped không đổi thì vòng lặp không thể kết thúc. Trong code thực tế, trạng thái thường nằm trong field hoặc object dùng chung; khi đó cần bảo đảm thread đọc được cập nhật từ thread khác.

### 4.2. Lỗi visibility làm thread không thấy tín hiệu dừng

Java Memory Model cho phép compiler và CPU tối ưu việc đọc/ghi bộ nhớ. Nếu một thread ghi biến trong khi thread khác đọc mà không có quan hệ happens-before, thread đọc không được bảo đảm sẽ thấy giá trị mới.

Ví dụ sai:

    class Worker {
        private boolean stopped;

        void stop() {
            stopped = true;
        }

        void run() {
            while (!stopped) {
                doWork();
            }
        }
    }

Nếu stop() chạy trên thread khác, việc đọc stopped không có đồng bộ hóa là data race. Worker có thể tiếp tục đọc giá trị cũ lâu hơn dự kiến; JIT cũng có thể tối ưu vòng lặp theo cách khiến cập nhật không được quan sát.

Có thể dùng volatile cho cờ đơn giản:

    class Worker {
        private volatile boolean stopped;

        void stop() {
            stopped = true;
        }

        void run() {
            while (!stopped) {
                doWork();
            }
        }
    }

volatile bảo đảm tính visibility và thứ tự bộ nhớ cần thiết cho biến cờ. Nó không làm các thao tác phức hợp trở thành atomic, không tự đánh thức thread đang block trong I/O, và không thay thế việc cleanup tài nguyên.

Với trạng thái cần cập nhật nguyên tử hoặc nhiều thao tác phối hợp, dùng AtomicBoolean, lock, condition hoặc cơ chế đồng bộ phù hợp.

### 4.3. Vòng lặp có điều kiện nhưng không có tiến triển

Một vòng lặp có thể có điều kiện thoát về mặt cú pháp nhưng không bao giờ cập nhật dữ liệu khiến điều kiện thay đổi:

    int index = 0;

    while (index < items.size()) {
        process(items.get(index));
        // quên tăng index
    }

Lỗi này thường xuất hiện khi cập nhật biến điều khiển nằm trong nhánh hiếm hoặc nhánh lỗi. Khi review, hãy xác định điều gì làm vòng lặp tiến tới trạng thái kết thúc và liệu mọi nhánh có thể bỏ qua bước tiến triển đó không.

Một dạng khác là retry vô hạn khi lỗi không thể phục hồi:

    while (true) {
        try {
            connect();
            break;
        } catch (IOException error) {
            log(error);
        }
    }

Nếu dịch vụ đích ngừng hoạt động, vòng lặp có thể liên tục thử kết nối, ghi log và chiếm CPU/network. Retry cần giới hạn số lần, deadline, backoff và phân loại lỗi có thể retry.

### 4.4. Event loop chạy liên tục vẫn cần điểm chờ

Event loop có thể chạy trong toàn bộ vòng đời ứng dụng. Tuy nhiên, khi không có event, nó cần block hoặc park để CPU được dùng cho công việc khác. Một event loop liên tục kiểm tra queue rỗng là busy waiting.

Các thư viện event loop thường cung cấp selector, poller hoặc cơ chế chờ native. Khi dùng framework, cần tuân thủ mô hình event loop của framework, tránh thêm một vòng spin riêng để chờ kết quả.

## 5. Thay busy waiting bằng cơ chế chờ phù hợp

Cơ chế chờ nên dựa trên nguồn tín hiệu, yêu cầu độ trễ, mức tải và khả năng hủy.

### 5.1. BlockingQueue cho producer-consumer

Nếu thread chờ công việc, BlockingQueue.take() sẽ block khi queue rỗng và được đánh thức khi có phần tử hoặc khi thread bị interrupt.

    void consume(BlockingQueue<Job> queue) {
        try {
            while (!Thread.currentThread().isInterrupted()) {
                Job job = queue.take();
                process(job);
            }
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
        }
    }

Producer thêm công việc:

    queue.put(job);

Queue quản lý việc đồng bộ giữa producer và consumer. Consumer không phải liên tục gọi isEmpty(). Với shutdown, cần có chính sách rõ ràng: interrupt consumer, dùng poison pill, hoặc cơ chế lifecycle của framework. Nếu dùng poison pill, phải tính số consumer và bảo đảm tín hiệu dừng không bị kẹt sau các tác vụ chưa xử lý.

### 5.2. wait/notify với điều kiện được bảo vệ

Khi dùng monitor, thread chờ bên trong synchronized và gọi wait(). wait() giải phóng monitor trong lúc chờ và được đánh thức khi thread khác gọi notify/notifyAll, hoặc khi có spurious wakeup.

    synchronized (monitor) {
        while (!ready && !stopped) {
            monitor.wait();
        }

        if (stopped) {
            return;
        }

        consumeReadyData();
    }

Thread cập nhật trạng thái phải dùng cùng monitor:

    synchronized (monitor) {
        ready = true;
        monitor.notifyAll();
    }

Luôn kiểm tra điều kiện trong while, không dùng if, vì thread có thể thức dậy mà điều kiện vẫn chưa đúng. Cập nhật predicate và notify trong cùng vùng đồng bộ hóa giúp tránh lost notification. notifyAll() thường phù hợp hơn khi nhiều waiter có thể chờ các điều kiện khác nhau trên cùng monitor; sau khi thức dậy, từng waiter tự kiểm tra predicate.

### 5.3. Condition với Lock

Condition cung cấp cơ chế chờ và đánh thức gắn với Lock:

    lock.lock();
    try {
        while (!ready && !stopped) {
            condition.await();
        }

        if (stopped) {
            return;
        }

        consumeReadyData();
    } finally {
        lock.unlock();
    }

Thread cập nhật trạng thái:

    lock.lock();
    try {
        ready = true;
        condition.signalAll();
    } finally {
        lock.unlock();
    }

await() nhả lock khi chờ và lấy lại lock trước khi trả về. Cần dùng vòng while để kiểm tra lại predicate sau spurious wakeup. Khi shutdown, cập nhật stopped rồi signal waiter để họ có thể thoát.

### 5.4. Semaphore và CountDownLatch

Semaphore phù hợp khi cần chờ một số lượng permit hoặc giới hạn concurrency. acquire() block khi không còn permit; release() trả permit. Cần bảo đảm permit được release trong finally nếu thao tác thất bại.

CountDownLatch phù hợp khi một nhóm công việc cần hoàn tất trước khi thread tiếp tục. await() chờ counter về 0. Latch không thể reset; nếu cần chu kỳ lặp, dùng cơ chế khác như Phaser hoặc Condition.

Các primitive này giúp chuyển trạng thái chờ từ vòng lặp CPU sang cơ chế đồng bộ được runtime quản lý.

### 5.5. Selector cho I/O nhiều socket

Với NIO, Selector cho phép một thread chờ sự kiện trên nhiều channel. Thay vì tạo một thread spin cho mỗi socket, event loop có thể block trong select() tới khi channel sẵn sàng hoặc có tín hiệu đánh thức.

Khi dùng selector, cần xử lý timeout, wakeup(), đóng channel và shutdown event loop. Không nên gọi selectNow() liên tục trong vòng lặp không có khoảng chờ nếu không có lý do về latency; cách đó có thể tạo busy polling ở tầng I/O.

### 5.6. Future và callback

Nếu công việc bất đồng bộ, có thể đăng ký callback để nhận kết quả khi hoàn tất thay vì polling trạng thái future liên tục.

    CompletableFuture<Result> future = startAsyncWork();

    future.whenComplete((result, error) -> {
        if (error != null) {
            handleFailure(error);
        } else {
            handleResult(result);
        }
    });

Callback cần xử lý exception và ownership của resource. Không giữ connection, file hoặc buffer trong lúc chờ future nếu không cần. Nếu caller có deadline, phải có cơ chế timeout và cancellation phù hợp; callback không tự bảo đảm tác vụ bên dưới đã dừng.

## 6. Khi polling là lựa chọn hợp lý

Polling không phải lúc nào cũng sai. Nó có thể phù hợp khi nguồn dữ liệu không hỗ trợ push notification, trạng thái thay đổi chậm, mỗi lần kiểm tra rẻ và độ trễ phát hiện có thể dự đoán được.

Polling nên có các đặc điểm:

- Chu kỳ phù hợp với tốc độ thay đổi thực tế của trạng thái.
- Có khoảng nghỉ giữa các lần kiểm tra.
- Có deadline hoặc số lần thử tối đa.
- Có cancellation và shutdown.
- Có giới hạn concurrency để không tạo tải vượt năng lực dependency.
- Có backoff khi lỗi hoặc khi trạng thái ít thay đổi.
- Có jitter khi nhiều client có thể đồng bộ chu kỳ.
- Có metric về số lần kiểm tra, lỗi, thời gian chờ và thời điểm hoàn tất.

### 6.1. Exponential backoff

Khi một thao tác chưa sẵn sàng hoặc thất bại tạm thời, có thể tăng khoảng nghỉ theo cấp số nhân cho tới một giới hạn:

    delay = min(initialDelay * 2^attempt, maxDelay)

Ví dụ, các khoảng nghỉ có thể tăng từ 100 ms lên 200 ms, 400 ms, 800 ms rồi dừng ở 2 giây. Cách này giảm số lần thử khi dependency chậm hoặc không sẵn sàng.

Không nên để delay tăng vô hạn hoặc vượt request deadline. Khi trạng thái có thể trở nên sẵn sàng nhanh, maxDelay cần cân bằng giữa tải và độ trễ phát hiện.

### 6.2. Jitter tránh nhiều client polling cùng lúc

Nếu hàng nghìn client bắt đầu polling cùng thời điểm, backoff giống nhau có thể khiến chúng tiếp tục gọi server theo từng đợt đồng bộ. Jitter thêm một độ lệch ngẫu nhiên vào delay để phân tán request theo thời gian.

Một cách đơn giản là chọn delay thực tế trong khoảng 50% đến 100% của backoff đã tính. Với retry, có thể dùng full jitter hoặc equal jitter theo chính sách của hệ thống. Mục tiêu là giảm đỉnh tải đồng bộ, không phải tạo độ trễ ngẫu nhiên không giới hạn.

### 6.3. Polling có deadline và cancellation

Ví dụ sau minh họa polling một trạng thái với deadline, khoảng nghỉ tăng dần và khả năng dừng khi thread bị interrupt:

    Result waitForCompletion(Deadline deadline)
            throws InterruptedException, TimeoutException {

        long delayNanos = TimeUnit.MILLISECONDS.toNanos(20);
        long maxDelayNanos = TimeUnit.SECONDS.toNanos(1);

        while (true) {
            if (Thread.currentThread().isInterrupted()) {
                throw new InterruptedException("Polling cancelled");
            }

            Result result = checkStatus();
            if (result.isComplete()) {
                return result;
            }

            long remaining = deadline.remainingNanos();
            if (remaining <= 0) {
                throw new TimeoutException("Deadline exceeded");
            }

            LockSupport.parkNanos(Math.min(delayNanos, remaining));

            if (Thread.currentThread().isInterrupted()) {
                throw new InterruptedException("Polling cancelled");
            }

            delayNanos = Math.min(delayNanos * 2, maxDelayNanos);
        }
    }

Deadline và checkStatus() là abstraction minh họa, không phải API Java chuẩn. Trong code thực tế, checkStatus() cũng cần timeout nhỏ hơn hoặc bằng thời gian còn lại. LockSupport.parkNanos() có thể trở về sớm do spurious return hoặc interrupt; vì thế vòng lặp phải kiểm tra lại điều kiện, deadline và trạng thái hủy.

Khi bắt InterruptedException ở tầng gọi mà không ném tiếp, khôi phục cờ interrupt nếu hợp đồng yêu cầu. Không bắt rồi tiếp tục polling như chưa có chuyện gì xảy ra.

## 7. Busy spin: trường hợp đặc biệt cần độ trễ rất thấp

Có trường hợp busy spin được dùng có chủ đích, chẳng hạn vòng chờ ngắn trong hệ thống giao dịch độ trễ cực thấp, khi thread dự kiến chỉ phải đợi vài chục hoặc vài trăm nanosecond. Nhưng đây là tối ưu chuyên biệt, cần benchmark và đo trên phần cứng mục tiêu.

Một vòng spin có thể dùng Thread.onSpinWait():

    while (!conditionMet()) {
        Thread.onSpinWait();
    }

Thread.onSpinWait() là gợi ý cho runtime và CPU rằng thread đang trong spin-wait loop. Nó có thể giúp kiến trúc xử lý tối ưu vòng chờ, nhưng không block thread, không nhường CPU và không làm vòng lặp tự kết thúc.

Chỉ cân nhắc busy spin khi:

- Thời gian chờ dự kiến rất ngắn và có phân bố đo được.
- Độ trễ quan trọng hơn throughput hoặc mức tiêu thụ CPU.
- Có core được dành riêng hoặc CPU capacity đủ lớn.
- Không làm starvation các thread quan trọng khác.
- Có timeout, cancellation hoặc điều kiện kết thúc rõ.
- Có benchmark so sánh với park, blocking hoặc cơ chế event-driven.

Không dùng busy spin cho thao tác mạng, truy vấn database, chờ file, chờ người dùng hoặc công việc có thời gian hoàn tất không xác định. Thread.yield() cũng không phải giải pháp chờ đáng tin cậy: scheduler có thể bỏ qua gợi ý và thread vẫn tiếp tục được chạy.

## 8. Retry loop và vòng lặp phục hồi lỗi

Retry là một dạng lặp có mục đích thử lại thao tác. Nếu không giới hạn, retry loop có thể trở thành nguồn overload khi dependency đang lỗi.

### 8.1. Phân loại lỗi trước khi retry

Không phải lỗi nào cũng có thể khôi phục bằng retry. Ví dụ:

- Lỗi tạm thời như connection reset hoặc service unavailable có thể retry theo chính sách.
- Lỗi xác thực hoặc quyền truy cập thường không tự hết khi thử lại.
- Lỗi dữ liệu đầu vào cần sửa dữ liệu, không retry nguyên trạng.
- Timeout không rõ kết quả có thể gây thao tác trùng lặp nếu request trước đã được xử lý ở server.

Cần phân loại lỗi, đặt số lần retry tối đa và dùng idempotency key khi thao tác có thể tạo side effect. Nếu không biết request trước đã hoàn tất hay chưa, retry có thể tạo giao dịch trùng.

### 8.2. Kết hợp backoff, jitter và deadline

Một retry policy nên có:

- Số lần thử tối đa.
- Backoff tăng dần.
- Jitter để tránh đồng bộ.
- Deadline tổng.
- Danh sách lỗi được phép retry.
- Giới hạn concurrency hoặc retry budget.
- Metric về retry rate và kết quả cuối cùng.

Không nên để mỗi tầng độc lập retry nhiều lần. Ví dụ, API gateway retry 3 lần, service retry 3 lần và database client retry 3 lần có thể nhân số lần gọi thành 27 lần cho một thao tác ban đầu. Hãy xác định retry ở tầng phù hợp và tính tổng số lần thử xuyên suốt request.

### 8.3. Circuit breaker và backpressure

Khi dependency lỗi liên tục, circuit breaker có thể tạm ngừng gọi để tránh tạo thêm tải. Sau một khoảng chờ, hệ thống cho phép một số request thử lại để xác định dependency đã hồi phục chưa.

Backpressure giới hạn tốc độ producer hoặc số tác vụ đang chờ để tải không vượt capacity. Đây là cách bảo vệ hệ thống tốt hơn việc để vô số retry loop tranh CPU và connection.

## 9. Đo chi phí CPU và nhận diện busy waiting

Không thể kết luận busy waiting chỉ từ việc CPU cao. CPU cao có thể do workload hợp lệ, thuật toán tốn kém, GC, serialization hoặc retry. Cần kết hợp metric và profile.

### 9.1. CPU process và container

Theo dõi:

- CPU usage của process JVM.
- CPU usage và quota của container.
- CPU throttling time hoặc số lần bị throttled nếu nền tảng cung cấp.
- Số vCPU khả dụng cho container.
- Request rate, throughput, latency và error rate.
- Số thread và trạng thái thread.

Nếu CPU container luôn sát quota nhưng throughput không tăng, hãy tìm thread tiêu tốn CPU mà không tạo công việc hữu ích. Nếu container bị throttling, latency có thể tăng ngay cả khi ứng dụng không có thêm request.

### 9.2. CPU time theo thread

Java ThreadMXBean có thể cung cấp CPU time của thread khi JVM và nền tảng hỗ trợ, đồng thời tính năng này được bật. So sánh delta CPU time của thread với delta wall-clock time giúp tìm thread tiêu thụ CPU liên tục.

Ví dụ:

    ThreadMXBean bean = ManagementFactory.getThreadMXBean();

    if (bean.isThreadCpuTimeSupported()) {
        if (!bean.isThreadCpuTimeEnabled()) {
            bean.setThreadCpuTimeEnabled(true);
        }

        long threadId = Thread.currentThread().getId();
        long cpuNanos = bean.getThreadCpuTime(threadId);
    }

Đây là cách đọc CPU time tại một thời điểm; muốn tính tỷ lệ sử dụng cần lấy hai mẫu cách nhau một khoảng và chia delta CPU time cho delta wall-clock time. API hoặc quyền bật CPU time có thể khác theo JVM.

### 9.3. Thread dump và profiler

Thread dump giúp xem thread đang ở trạng thái RUNNABLE, WAITING, TIMED_WAITING hoặc BLOCKED. Tuy nhiên, trạng thái RUNNABLE không chứng minh thread đang sử dụng CPU liên tục; cần đối chiếu CPU time hoặc profiler.

Profiler hoặc Java Flight Recorder (JFR) có thể chỉ ra method nào tiêu tốn CPU và stack trace của hot thread. Với busy waiting, thường thấy một stack lặp lại ở cùng đoạn kiểm tra điều kiện hoặc retry. Nên lấy profile trong lúc sự cố thực sự diễn ra và so sánh với thời điểm bình thường.

### 9.4. Phân biệt các dạng nghẽn

| Dấu hiệu | Nguyên nhân có thể | Cách xác minh |
|---|---|---|
| CPU cao, thread RUNNABLE nhiều | Busy loop, tính toán nặng hoặc retry | CPU profile và thread CPU time |
| CPU thấp, latency cao | Thread block, chờ I/O hoặc chờ pool | Thread dump, pool metrics và I/O metrics |
| CPU cao nhưng throughput thấp | Spin loop, contention, retry storm hoặc GC | JFR, lock profile, retry rate và GC log |
| CPU container bị throttling | Dùng hết CPU quota | Container CPU throttling metrics |
| Một core cao, các core khác nhàn | Một thread đơn lẻ hoặc event loop nóng | Per-thread CPU time và profiler |
| Request chậm khi polling tăng | Tần suất polling tạo tải lên dependency | Request rate, polling interval và server latency |

## 10. Quy trình xử lý một vòng lặp tiêu tốn CPU

Khi phát hiện CPU cao hoặc worker không dừng, thực hiện theo trình tự:

1. Xác định process/container nào đang tiêu thụ CPU và đối chiếu với quota.
2. Lấy thread dump và xác định thread RUNNABLE có khả năng là hot thread.
3. Dùng CPU profile hoặc ThreadMXBean để xác nhận thread nào thực sự tiêu thụ CPU.
4. Đọc stack trace để tìm vòng lặp, polling, retry hoặc phép kiểm tra lặp lại.
5. Xác định điều kiện chờ có thể được thay bằng BlockingQueue, Condition, Selector, callback hoặc event.
6. Nếu polling bắt buộc, đặt chu kỳ, backoff, jitter, deadline và cancellation.
7. Kiểm tra visibility của cờ dừng và đường shutdown.
8. Xác minh tác vụ thực sự kết thúc và các resource được trả.
9. So sánh CPU, throughput, latency và dependency load trước/sau thay đổi.

Không nên chỉ thêm sleep() vào một vòng lặp rồi coi sự cố đã hết. Cần hiểu vì sao thread phải chờ, nguồn tín hiệu thay đổi nằm ở đâu và cơ chế nào đánh thức thread khi có việc.

## 11. Checklist review vòng lặp và cơ chế chờ

Khi review một worker, retry loop hoặc polling task, hãy hỏi:

- Điều kiện nào làm vòng lặp tiếp tục và điều kiện nào làm nó kết thúc?
- Mỗi vòng có tạo tiến triển hoặc nhận tín hiệu mới không?
- Nếu không có việc, thread có block/park hay vẫn tiêu thụ CPU?
- Có thao tác mạng, file hoặc database nào bị gọi liên tục không?
- Polling interval có phù hợp với tần suất thay đổi trạng thái và SLA không?
- Có deadline, số lần thử tối đa hoặc giới hạn tổng thời gian không?
- Retry có phân loại lỗi, backoff, jitter và idempotency không?
- Cờ dừng có visibility đúng bằng volatile, atomic hoặc lock không?
- Thread đang block có được đánh thức khi shutdown hoặc cancellation không?
- InterruptedException có được xử lý đúng và không bị nuốt không?
- Nhiều client có thể polling đồng bộ và tạo thundering herd không?
- Có metric hoặc profile để phát hiện CPU time không tạo throughput không?
- Có kiểm thử khi dependency chậm, mất kết nối, queue rỗng và shutdown không?

## 12. Kết luận vận hành

Busy waiting hữu ích trong một số vòng spin rất ngắn và có đo đạc, nhưng là lựa chọn đắt đỏ cho phần lớn tác vụ chờ. Polling có thể cần thiết khi hệ thống không hỗ trợ event notification, nhưng phải có chu kỳ hợp lý, deadline, backoff và giới hạn tải. Vòng lặp chạy suốt vòng đời service phải có cơ chế chờ và shutdown rõ ràng.

Khi thấy CPU cao, hãy xác định thread đang làm việc hay chỉ kiểm tra trạng thái. Khi thấy polling, hãy tính tổng request mà tần suất đó tạo ra trên toàn bộ client. Khi thấy vòng lặp vô hạn, hãy xác minh điều kiện dừng, visibility và đường cancellation. Những kiểm tra này giúp kiểm soát chi phí tính toán và giữ CPU cho công việc tạo ra giá trị thực sự.

