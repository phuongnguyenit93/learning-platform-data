# Luồng ứng dụng tự tạo và trách nhiệm quản lý vòng đời

Tomcat sử dụng thread để xử lý request, quản lý connector và thực hiện công việc nền của container. Ứng dụng web cũng có thể cần chạy tác vụ bất đồng bộ, gửi thông báo, xử lý lịch hoặc tạo báo cáo. Khi ứng dụng tự tạo thread hay thread pool, ứng dụng phải chịu trách nhiệm quản lý toàn bộ vòng đời của chúng.

Nếu thread tiếp tục chạy sau khi ứng dụng bị undeploy hoặc reload, nó có thể giữ class loader của ứng dụng trong bộ nhớ, tiếp tục truy cập tài nguyên đã đóng hoặc làm Tomcat không dừng sạch. Vì vậy, quản lý thread là một phần của vòng đời ứng dụng web, không chỉ là lựa chọn kỹ thuật để chạy song song.

## 1. Thread trong một ứng dụng chạy trên Tomcat

### 1.1. Tomcat đã có thread pool xử lý request

Với HTTP Connector, Tomcat tiếp nhận kết nối và phân phối công việc xử lý request tới worker thread. Thread pool của container được cấu hình qua Connector hoặc Executor. Ví dụ:

~~~xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    maxThreads="200"
    minSpareThreads="10"
    acceptCount="100" />
~~~

Trong cấu hình đơn giản này, Tomcat dùng thread pool của Connector để xử lý request. Mỗi request đồng bộ thường chiếm một worker thread trong thời gian servlet và các filter xử lý request đó.

Với NIO, một socket keep-alive đang idle không nhất thiết chiếm worker thread trong toàn bộ thời gian chờ. Thread pool chủ yếu phục vụ công việc xử lý request, trong khi connector quản lý socket và sự kiện I/O.

Ứng dụng không sở hữu các worker thread này. Không tự ý dừng, đổi tên, thay đổi priority, thay context class loader hoặc lưu tham chiếu lâu dài tới thread xử lý request của Tomcat.

### 1.2. Khi nào ứng dụng cần thread riêng?

Một ứng dụng có thể cần xử lý công việc ngoài request hiện tại, chẳng hạn:

- Tạo báo cáo lớn sau khi người dùng gửi yêu cầu.
- Gửi email hoặc thông báo sau khi lưu dữ liệu.
- Xử lý một batch nhỏ theo lịch.
- Nhận và xử lý sự kiện nội bộ.
- Thực hiện tác vụ I/O độc lập với vòng đời response.
- Chạy tác vụ nền có chu kỳ như đồng bộ dữ liệu hoặc dọn dữ liệu hết hạn.

Ví dụ, endpoint nhận yêu cầu tạo báo cáo. Nếu xử lý đồng bộ, client phải giữ request mở trong toàn bộ thời gian tạo báo cáo. Ứng dụng có thể chuyển công việc sang executor và trả trạng thái đã tiếp nhận. Tuy nhiên, nếu công việc cần đảm bảo không mất khi JVM dừng, hàng đợi bền vững hoặc job scheduler bên ngoài thường phù hợp hơn một thread trong bộ nhớ.

### 1.3. Thread ứng dụng và thread container

| Loại thread | Ai tạo và quản lý | Vòng đời |
|---|---|---|
| Worker thread của Connector | Tomcat | Theo vòng đời Connector/Executor |
| Thread của Catalina hoặc thành phần Tomcat | Tomcat | Theo vòng đời container |
| Thread do ứng dụng tạo bằng new Thread | Ứng dụng | Ứng dụng phải dừng và giải phóng |
| Worker của ExecutorService do ứng dụng tạo | Ứng dụng | Ứng dụng phải shutdown khi Context dừng |
| Thread do thư viện bên thứ ba tạo | Phụ thuộc thư viện và cách tích hợp | Cần xác định rõ API start/close của thư viện |
| Thread được cấp bởi một managed runtime bên ngoài | Runtime quản lý | Theo hợp đồng của runtime đó |

Ranh giới sở hữu rất quan trọng. Ứng dụng chỉ nên quản lý thread hoặc executor do chính ứng dụng tạo, hoặc tài nguyên mà hợp đồng của thư viện giao cho ứng dụng quản lý.

## 2. Vì sao thread tự tạo phải gắn với vòng đời web application?

### 2.1. WAR có thể bị reload hoặc undeploy

Tomcat có thể dừng một Context để undeploy, deploy lại WAR hoặc reload ứng dụng. Trong quá trình đó, class loader của ứng dụng có thể được giải phóng sau khi các thành phần liên quan đã dừng và không còn tham chiếu.

Nếu ứng dụng tạo một thread chạy vô hạn mà không dừng nó, thread vẫn tồn tại sau khi Context dừng. Thread có thể tiếp tục giữ:

- Class loader của web application.
- Các class và object được nạp từ WEB-INF/classes hoặc WEB-INF/lib.
- ServletContext, service, cache hoặc datasource đã bị đóng.
- ThreadLocal chứa dữ liệu gắn với request hoặc người dùng.
- Các tài nguyên hệ thống như socket, file, scheduler hoặc connection.

Khi đó, redeploy nhiều lần có thể làm tăng số thread và bộ nhớ theo thời gian. Đây là một dạng resource leak và có thể dẫn tới memory leak của web application class loader.

### 2.2. Thread còn sống không đồng nghĩa ứng dụng còn hoạt động hợp lệ

Sau khi ứng dụng bị dừng, một thread cũ có thể vẫn chạy nhưng các tài nguyên nó sử dụng đã được giải phóng. Hậu quả thường gặp:

- Ghi log hoặc cập nhật database sau khi ứng dụng đã shutdown.
- Gọi một service singleton đã bị đóng.
- Dùng class từ class loader cũ.
- Giữ socket hoặc file descriptor.
- Gửi task mới vào executor đã shutdown.
- Tạo thêm thread con khiến việc cleanup không bao giờ hoàn tất.

Tomcat có thể phát hiện và ghi log một số thread do web application tạo mà vẫn còn hoạt động khi Context dừng. Một số cơ chế bảo vệ có thể cố gắng giảm tác động của thread leak, nhưng không thay thế trách nhiệm cleanup của ứng dụng.

Không dựa vào việc Tomcat tự dừng thread. Java không cung cấp cách an toàn để buộc dừng tùy ý một thread đang thực hiện nghiệp vụ.

### 2.3. Không dùng Thread.stop()

Thread.stop() đã bị deprecated vì nó có thể dừng thread tại thời điểm bất kỳ, kể cả khi thread đang giữ lock hoặc đang cập nhật cấu trúc dữ liệu. Điều này có thể để lại trạng thái không nhất quán và gây lỗi khó tái hiện.

Cách dừng chuẩn là yêu cầu thread kết thúc một cách hợp tác:

1. Gọi shutdown() hoặc gửi tín hiệu dừng.
2. Thread kiểm tra trạng thái hoặc phản ứng với interrupt.
3. Thread kết thúc vòng lặp và giải phóng tài nguyên trong finally.
4. Chủ sở hữu chờ trong một khoảng thời gian hữu hạn.
5. Nếu quá hạn, gửi shutdownNow() hoặc interrupt() như một yêu cầu hủy mạnh hơn.
6. Ghi nhận nếu thread vẫn không kết thúc.

Interrupt là tín hiệu yêu cầu dừng, không phải lệnh cưỡng chế. Code của tác vụ phải chủ động hỗ trợ interrupt.

## 3. Những rủi ro khi tạo thread trực tiếp

### 3.1. Tạo một thread cho mỗi request

Ví dụ sau có vấn đề trong ứng dụng có tải:

~~~java
protected void doPost(
        HttpServletRequest request,
        HttpServletResponse response) throws IOException {

    Thread thread = new Thread(() -> {
        generateReport();
    });

    thread.start();
    response.setStatus(HttpServletResponse.SC_ACCEPTED);
}
~~~

Mỗi request tạo một thread mới. Nếu có nhiều request đồng thời, số thread có thể tăng không giới hạn. Mỗi thread cần stack, bộ nhớ và tài nguyên lập lịch của hệ điều hành. Một lượng lớn thread có thể gây context switching, tăng memory footprint và làm hệ thống mất khả năng đáp ứng.

Đoạn code cũng không lưu tham chiếu tới thread để quản lý shutdown. Khi ứng dụng bị reload, thread có thể tiếp tục chạy và giữ class loader cũ.

### 3.2. Thread chạy vô hạn mà không có điều kiện dừng

Một vòng lặp nền kiểu sau sẽ không tự kết thúc khi Context dừng:

~~~java
new Thread(() -> {
    while (true) {
        pollQueue();
        sleepForAWhile();
    }
}).start();
~~~

Nếu không có cờ dừng, interrupt handling và cleanup, thread có thể chạy suốt vòng đời JVM. Cần có một chủ sở hữu quản lý thread và một tín hiệu shutdown rõ ràng.

### 3.3. Thread daemon không giải quyết lifecycle

Gọi setDaemon(true) không phải cách thay thế cho shutdown. Daemon thread có thể không ngăn JVM thoát, nhưng vẫn có thể tồn tại trong suốt thời gian web application bị reload và tiếp tục giữ class loader hoặc tài nguyên.

Daemon chỉ ảnh hưởng tới quy tắc JVM kết thúc khi không còn non-daemon thread. Nó không tự giải phóng datasource, socket, file, ThreadLocal hoặc tham chiếu tới ứng dụng.

### 3.4. Không dùng static executor sống qua nhiều lần reload

Một executor static trong class của web application vẫn gắn với class loader đã nạp class đó. Nếu một thread hoặc một thành phần ở cấp server giữ tham chiếu tới executor, class loader cũ có thể không được thu hồi.

Khi Context reload, class mới có thể tạo một executor khác trong khi executor cũ vẫn còn hoạt động. Sau nhiều lần reload, số pool và thread có thể tăng lên.

Tốt hơn là tạo executor trong vòng đời ứng dụng và đóng nó khi ServletContext bị hủy. Tránh lưu executor của ứng dụng vào static registry toàn cục ở cấp server nếu không có cơ chế đăng ký, deregister và cleanup rõ ràng.

## 4. Quản lý thread pool bằng ExecutorService

### 4.1. Vì sao nên dùng ExecutorService?

ExecutorService tách việc gửi task khỏi việc tạo và quản lý thread. Ứng dụng có thể giới hạn số worker, giới hạn hàng đợi, theo dõi trạng thái và shutdown tập trung.

Ví dụ:

~~~java
ExecutorService executor = Executors.newFixedThreadPool(4);

executor.submit(() -> {
    generateReport();
});
~~~

Đoạn code ngắn này phù hợp để minh họa API, nhưng Executors.newFixedThreadPool() sử dụng hàng đợi không giới hạn. Nếu task được gửi nhanh hơn tốc độ xử lý, hàng đợi có thể tăng liên tục và tiêu thụ bộ nhớ.

Với ứng dụng production, thường nên cấu hình ThreadPoolExecutor với hàng đợi có giới hạn và chính sách từ chối rõ ràng.

### 4.2. Cấu hình pool có giới hạn

Ví dụ:

~~~java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
        4,
        8,
        60,
        TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(100),
        threadFactory,
        new ThreadPoolExecutor.AbortPolicy()
);
~~~

Ý nghĩa:

| Tham số | Giá trị | Ý nghĩa |
|---|---:|---|
| corePoolSize | 4 | Số worker cơ bản |
| maximumPoolSize | 8 | Số worker tối đa |
| keepAliveTime | 60 giây | Thời gian worker vượt core có thể idle trước khi được thu hồi |
| workQueue | 100 task | Hàng đợi có giới hạn |
| RejectedExecutionHandler | AbortPolicy | Ném RejectedExecutionException khi không thể nhận task |

Hàng đợi hữu hạn tạo ra một giới hạn rõ ràng cho lượng công việc chờ. Khi pool và hàng đợi đều đầy, ứng dụng phải quyết định từ chối, chạy task ở caller hoặc áp dụng một chính sách khác.

CallerRunsPolicy có thể tạo backpressure bằng cách buộc thread gửi task thực hiện công việc. Tuy nhiên, nếu thread gửi là request worker của Tomcat, request đó sẽ bị giữ lâu hơn. Hãy chọn chính sách dựa trên yêu cầu latency và khả năng chịu tải; không dùng một rejection policy mà không hiểu thread nào sẽ thực thi task.

### 4.3. Đặt tên thread và xử lý lỗi

Thread factory tùy chỉnh giúp nhận diện thread trong thread dump và log:

~~~java
AtomicInteger sequence = new AtomicInteger(1);

ThreadFactory threadFactory = task -> {
    Thread thread = new Thread(
            task,
            "orders-worker-" + sequence.getAndIncrement());

    thread.setDaemon(false);
    thread.setUncaughtExceptionHandler((t, error) ->
            LOGGER.log(Level.SEVERE,
                    "Uncaught error on " + t.getName(), error));

    return thread;
};
~~~

Tên thread nên chứa chức năng hoặc tên ứng dụng, tránh tên chung như Thread-1. Khi có nhiều instance Tomcat, có thể thêm mã định danh instance để phân biệt.

UncaughtExceptionHandler chỉ nhận exception thoát khỏi run() của thread. Với task gửi qua submit(), exception thường được lưu trong Future; ứng dụng phải đọc Future.get() hoặc tự xử lý lỗi bên trong task. Đừng giả định handler sẽ ghi nhận mọi lỗi task.

### 4.4. Chọn số worker theo loại công việc

Không nên đặt số thread bằng số CPU một cách máy móc:

- Tác vụ CPU-bound thường bị giới hạn bởi số lõi xử lý và chi phí context switching.
- Tác vụ I/O-bound có thể cần nhiều worker hơn vì một phần thời gian chờ I/O.
- Tác vụ gọi dịch vụ bên ngoài cần timeout, giới hạn concurrency và cơ chế retry.
- Tác vụ có thể chạy lâu cần hàng đợi và backpressure phù hợp.

Một pool quá lớn có thể gây tranh chấp CPU, tăng memory footprint và tạo tải dồn lên database hoặc API downstream. Một pool quá nhỏ có thể làm hàng đợi tăng và tăng latency. Hãy đo thời gian xử lý, queue depth, active thread và rejection count để điều chỉnh.

## 5. Gắn vòng đời executor với ServletContext

### 5.1. Dùng ServletContextListener

ServletContextListener nhận callback khi một web application khởi tạo và khi nó bị hủy. Đây là nơi phù hợp để tạo và đóng tài nguyên dùng chung trong phạm vi ứng dụng, bao gồm executor do ứng dụng sở hữu.

Ví dụ dưới đây tạo một pool có hàng đợi giới hạn khi ứng dụng khởi động và đóng pool khi ứng dụng dừng:

~~~java
package com.example.web;

import jakarta.servlet.ServletContext;
import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;
import jakarta.servlet.annotation.WebListener;

import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.logging.Level;
import java.util.logging.Logger;

@WebListener
public class AppExecutorLifecycleListener
        implements ServletContextListener {

    public static final String EXECUTOR_ATTRIBUTE =
            AppExecutorLifecycleListener.class.getName() + ".executor";

    private static final Logger LOGGER =
            Logger.getLogger(AppExecutorLifecycleListener.class.getName());

    @Override
    public void contextInitialized(ServletContextEvent event) {
        ServletContext context = event.getServletContext();

        AtomicInteger sequence = new AtomicInteger(1);
        ThreadFactory threadFactory = task -> {
            Thread thread = new Thread(
                    task,
                    "shop-worker-" + sequence.getAndIncrement());

            thread.setDaemon(false);
            thread.setUncaughtExceptionHandler((t, error) ->
                    LOGGER.log(Level.SEVERE,
                            "Uncaught error on " + t.getName(), error));
            return thread;
        };

        ExecutorService executor = new ThreadPoolExecutor(
                4,
                8,
                60,
                TimeUnit.SECONDS,
                new ArrayBlockingQueue<>(100),
                threadFactory,
                new ThreadPoolExecutor.AbortPolicy());

        context.setAttribute(EXECUTOR_ATTRIBUTE, executor);
        LOGGER.info("Application executor initialized");
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        ServletContext context = event.getServletContext();

        Object value = context.getAttribute(EXECUTOR_ATTRIBUTE);
        context.removeAttribute(EXECUTOR_ATTRIBUTE);

        if (!(value instanceof ExecutorService)) {
            return;
        }

        ExecutorService executor = (ExecutorService) value;
        executor.shutdown();

        try {
            if (!executor.awaitTermination(30, TimeUnit.SECONDS)) {
                LOGGER.warning("Executor did not stop in 30 seconds; interrupting tasks");
                executor.shutdownNow();

                if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
                    LOGGER.severe("Executor still has running tasks after shutdownNow");
                }
            }
        } catch (InterruptedException ex) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
        }

        LOGGER.info("Application executor shutdown sequence finished");
    }
}
~~~

Ví dụ dùng namespace jakarta.servlet, phù hợp với Tomcat 10 trở lên. Tomcat 9 sử dụng Servlet API javax.servlet, do đó import và dependency phải theo namespace cũ.

Listener tạo đúng một executor cho mỗi lần khởi tạo Context. Khi ứng dụng bị reload, contextDestroyed() được gọi để yêu cầu pool dừng trước khi class loader cũ được giải phóng.

### 5.2. Tại sao cần shutdown và awaitTermination?

- shutdown() ngừng nhận task mới nhưng cho phép task đã gửi tiếp tục hoàn tất.
- awaitTermination() chờ pool kết thúc trong một khoảng thời gian hữu hạn.
- shutdownNow() yêu cầu dừng các task đang chạy bằng interrupt và trả về các task còn nằm trong hàng đợi.
- Thread.currentThread().interrupt() khôi phục trạng thái interrupt khi chính thread cleanup bị interrupt.

Không nên chờ vô hạn trong contextDestroyed(), vì việc shutdown một ứng dụng không được phép treo Tomcat vô thời hạn. Khoảng chờ cần phù hợp với SLA shutdown và thời gian tối đa của tác vụ.

shutdownNow() không bảo đảm mọi task dừng ngay. Task phải kiểm tra interrupt hoặc sử dụng API có khả năng phản ứng với interrupt. Nếu task mắc kẹt trong I/O không có timeout, nó có thể không kết thúc trong khoảng chờ. Các task đang nằm trong hàng đợi và chưa bắt đầu được trả về từ shutdownNow() sẽ không tự chạy lại; nếu cần tiếp tục hoặc retry sau shutdown, trạng thái job phải được lưu ở nơi bền vững.

### 5.3. Đọc executor từ servlet

Servlet có thể lấy executor từ ServletContext và gửi task:

~~~java
ExecutorService executor = (ExecutorService) getServletContext()
        .getAttribute(AppExecutorLifecycleListener.EXECUTOR_ATTRIBUTE);

if (executor == null || executor.isShutdown()) {
    response.sendError(HttpServletResponse.SC_SERVICE_UNAVAILABLE);
    return;
}

try {
    executor.execute(() -> {
        try {
            reportService.generate(reportId);
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            LOGGER.log(Level.INFO, "Report task interrupted");
        } catch (Exception ex) {
            LOGGER.log(Level.SEVERE, "Report generation failed", ex);
        }
    });

    response.setStatus(HttpServletResponse.SC_ACCEPTED);
} catch (RejectedExecutionException ex) {
    response.sendError(HttpServletResponse.SC_SERVICE_UNAVAILABLE,
            "Background task capacity is full");
}
~~~

Đây là ví dụ minh họa; reportService, reportId, logger và các import liên quan thuộc ứng dụng cụ thể. Trước khi gửi task, cần xác thực dữ liệu và sao chép các giá trị cần thiết từ request.

Không truyền HttpServletRequest, HttpServletResponse, request-scoped object hoặc dữ liệu mutable không an toàn sang task nền. Vòng đời request có thể kết thúc ngay sau khi servlet trả response. Task nên nhận DTO hoặc ID bất biến rồi tự tải dữ liệu cần thiết bằng service phù hợp.

### 5.4. HTTP 202 không có nghĩa tác vụ đã hoàn thành

Khi servlet trả 202 Accepted, nó chỉ thông báo rằng yêu cầu đã được tiếp nhận để xử lý. Ứng dụng cần có cách để client tra cứu trạng thái, ví dụ job ID và endpoint trạng thái.

Nếu task đang chạy hoặc đang chờ bị mất khi JVM dừng, ứng dụng redeploy hoặc executor shutdown, executor trong bộ nhớ không thể bảo đảm khôi phục. Với công việc quan trọng về nghiệp vụ, nên ghi job vào database hoặc message broker trước khi trả 202, rồi dùng worker có cơ chế retry và idempotency.

## 6. Hủy task và xử lý interrupt đúng cách

### 6.1. Interrupt là tín hiệu hợp tác

Một task có thể chờ bằng Thread.sleep(), BlockingQueue.take() hoặc Future.get(). Những phương thức này thường ném InterruptedException khi thread bị interrupt.

Cách xử lý phổ biến:

~~~java
try {
    while (!Thread.currentThread().isInterrupted()) {
        processNextItem();
    }
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
} finally {
    closeResources();
}
~~~

Nếu bắt InterruptedException mà không khôi phục trạng thái interrupt hoặc không kết thúc công việc, task có thể bỏ qua yêu cầu shutdown.

Khi API cho phép ném lại InterruptedException, hãy truyền exception lên caller. Nếu không thể ném lại, hãy khôi phục trạng thái interrupt bằng Thread.currentThread().interrupt() và kết thúc hoặc chuyển sang đường xử lý phù hợp.

### 6.2. Không nuốt interrupt

Ví dụ không tốt:

~~~java
try {
    Thread.sleep(1000);
} catch (InterruptedException ex) {
    LOGGER.warning("Interrupted");
}
~~~

Sau khi catch, trạng thái interrupt đã bị xóa bởi thao tác ném exception. Nếu code tiếp tục vòng lặp, thread có thể không nhận ra yêu cầu dừng.

Cách tốt hơn:

~~~java
try {
    Thread.sleep(1000);
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    return;
}
~~~

### 6.3. Dùng timeout cho I/O

Interrupt không phải lúc nào cũng hủy được một lời gọi I/O đang chặn. Khi gọi HTTP client, JDBC, socket hoặc dịch vụ ngoài, cần cấu hình connect timeout, read timeout và timeout tổng phù hợp.

Không để task nền chờ một dịch vụ bên ngoài vô thời hạn. Một task không thoát sẽ giữ worker thread và có thể làm quá trình shutdown kéo dài.

### 6.4. Hủy Future khi cần

Nếu ứng dụng lưu Future của task, có thể gọi:

~~~java
future.cancel(true);
~~~

Tham số true yêu cầu interrupt thread đang chạy task nếu có. Task vẫn phải hỗ trợ interrupt để kết thúc. cancel(true) không hoàn tác các side effect đã xảy ra và không đảm bảo transaction nghiệp vụ được rollback.

Với tác vụ có trạng thái, cần thiết kế idempotency và cơ chế xác định task đã hoàn thành tới bước nào.

## 7. ScheduledExecutorService và tác vụ định kỳ

### 7.1. Lên lịch bằng executor

Ứng dụng có thể dùng ScheduledExecutorService cho công việc định kỳ trong phạm vi một instance:

~~~java
ScheduledExecutorService scheduler =
        Executors.newSingleThreadScheduledExecutor();

ScheduledFuture<?> future = scheduler.scheduleWithFixedDelay(
        this::refreshCache,
        10,
        60,
        TimeUnit.SECONDS);
~~~

Ví dụ chạy refreshCache sau 10 giây, rồi chờ 60 giây sau khi mỗi lần chạy hoàn tất trước khi chạy tiếp.

ScheduledExecutorService là tài nguyên do ứng dụng tạo nên cũng phải được shutdown khi Context dừng. Nếu task định kỳ ném exception thoát ra ngoài, các lần thực thi tiếp theo của tác vụ định kỳ có thể bị ngừng. Hãy xử lý lỗi bên trong task và ghi log phù hợp.

### 7.2. fixedRate và fixedDelay

| API | Cách tính lịch | Phù hợp |
|---|---|---|
| scheduleAtFixedRate | Các lần chạy theo mốc thời gian định kỳ | Công việc cần nhịp lịch tương đối ổn định |
| scheduleWithFixedDelay | Chờ một khoảng sau khi lần chạy trước kết thúc | Công việc không nên chồng lấn và cần thời gian nghỉ giữa các lần chạy |

Nếu một lần chạy lâu hơn chu kỳ fixed-rate, các lần chạy tiếp theo không nhất thiết chạy song song trên cùng periodic task; chúng có thể bắt đầu muộn hơn lịch dự kiến. Với fixed-delay, khoảng chờ được tính sau khi lần chạy trước hoàn tất.

Không dùng scheduler trong bộ nhớ làm hệ thống lập lịch phân tán. Nếu chạy nhiều Tomcat instance, mỗi instance có thể tạo một scheduler và thực hiện cùng một job. Muốn bảo đảm chỉ một nơi thực hiện, cần distributed lock, leader election, job store hoặc scheduler tập trung có cơ chế cluster.

### 7.3. Dừng scheduler

Khi Context dừng, hủy tác vụ đã lên lịch và shutdown scheduler:

~~~java
future.cancel(true);
scheduler.shutdown();

if (!scheduler.awaitTermination(10, TimeUnit.SECONDS)) {
    scheduler.shutdownNow();
}
~~~

Ví dụ cần được đặt trong cleanup có xử lý InterruptedException, khôi phục interrupt và bảo đảm shutdown được gọi cả khi một bước cleanup thất bại.

Với nhiều scheduled task, hãy lưu các ScheduledFuture hoặc dùng chính sách shutdown của ScheduledThreadPoolExecutor phù hợp. Đừng bỏ mất tham chiếu tới scheduler nếu không còn cách dừng nó.

## 8. Servlet asynchronous processing và thread của container

### 8.1. Khi nào dùng async Servlet?

Servlet asynchronous processing cho phép request không giữ worker thread xử lý trong toàn bộ thời gian chờ. Ứng dụng gọi request.startAsync(), sau đó hoàn tất response bằng AsyncContext.complete() hoặc dispatch sang một servlet khác.

Điều kiện:

- Servlet và các filter liên quan phải hỗ trợ async.
- Ứng dụng phải quản lý timeout, lỗi và hoàn tất AsyncContext.
- Không được ghi response sau khi async context đã hoàn tất hoặc hết hiệu lực.

Ví dụ khai báo:

~~~java
@WebServlet(value = "/status", asyncSupported = true)
public class StatusServlet extends HttpServlet {
    // ...
}
~~~

### 8.2. AsyncContext.start()

Servlet API cung cấp AsyncContext.start(Runnable) để yêu cầu container thực thi task async. Container quản lý thread thực thi theo cơ chế của Servlet runtime:

~~~java
protected void doGet(
        HttpServletRequest request,
        HttpServletResponse response) {

    AsyncContext async = request.startAsync();
    async.setTimeout(30_000);

    async.start(() -> {
        try {
            HttpServletResponse asyncResponse =
                    (HttpServletResponse) async.getResponse();

            asyncResponse.setContentType("text/plain;charset=UTF-8");
            asyncResponse.getWriter().write("Async work completed");
        } catch (IOException ex) {
            LOGGER.log(Level.WARNING, "Async response failed", ex);
        } finally {
            async.complete();
        }
    });
}
~~~

Đây là ví dụ tối giản để minh họa API. Ứng dụng thực tế nên đăng ký AsyncListener để xử lý timeout, error và complete; đồng thời tránh gọi complete() nhiều lần khi callback timeout/error có thể xảy ra đồng thời.

### 8.3. Async không đồng nghĩa với công việc bền vững

Async Servlet giúp giải phóng request worker trong khi chờ một kết quả, nhưng task vẫn thuộc tiến trình Tomcat. Khi JVM dừng, task đang chạy không tự được lưu lại để tiếp tục.

Nếu công việc cần sống qua redeploy, restart hoặc lỗi máy chủ, hãy đưa công việc vào một hệ thống bền vững như message broker hoặc job store. Dùng async Servlet cho request/response có thời gian xử lý kéo dài nhưng vẫn nằm trong vòng đời của tiến trình.

## 9. Context ClassLoader và ThreadLocal

### 9.1. Context ClassLoader

Mỗi Java thread có một context class loader (TCCL). Nhiều thư viện dùng TCCL để tìm class, resource hoặc service provider.

Thread được tạo từ request thread có thể kế thừa TCCL của thread cha, thường là web application class loader. Nếu thread đó tiếp tục sống sau khi ứng dụng bị reload, nó có thể giữ class loader cũ trong bộ nhớ.

Biện pháp quan trọng nhất là dừng và giải phóng thread đúng lúc. Không nên chỉ đổi TCCL để che giấu thread leak.

Nếu tạo thread sống lâu ở một phạm vi khác, hãy xác định rõ TCCL mà thư viện cần và đặt lại theo hợp đồng sử dụng. Việc đặt TCCL thành system class loader một cách máy móc có thể làm hỏng việc tìm resource hoặc service provider của thư viện.

### 9.2. ThreadLocal trên worker thread tái sử dụng

ThreadLocal lưu dữ liệu gắn với thread, không tự gắn với vòng đời request. Vì Tomcat tái sử dụng worker thread cho nhiều request, giá trị ThreadLocal có thể bị request sau nhìn thấy nếu ứng dụng không xóa.

Ví dụ:

~~~java
private static final ThreadLocal<String> CURRENT_USER =
        new ThreadLocal<>();

public void doFilter(
        ServletRequest request,
        ServletResponse response,
        FilterChain chain) throws IOException, ServletException {

    try {
        CURRENT_USER.set(resolveUser(request));
        chain.doFilter(request, response);
    } finally {
        CURRENT_USER.remove();
    }
}
~~~

Luôn xóa ThreadLocal trong finally, kể cả khi filter hoặc servlet ném exception. Với thread do ứng dụng tự tạo, cũng phải dọn dữ liệu ThreadLocal khi task kết thúc nếu thread được tái sử dụng cho task khác.

ThreadLocal giữ object từ web application có thể tạo đường tham chiếu khiến class loader cũ không được thu hồi.

### 9.3. Không giữ request-scoped object trong task nền

Không nên lưu HttpServletRequest, HttpSession, request attribute hoặc object được tạo trong request vào một queue để xử lý sau khi request hoàn tất.

Thay vào đó, hãy trích xuất dữ liệu cần thiết thành DTO bất biến hoặc ID. Task nền nên tải lại dữ liệu từ service hoặc repository theo transaction và security context riêng của nó.

## 10. Thread do thư viện bên thứ ba tạo

Một số thư viện tự tạo thread khi khởi tạo client, scheduler, connection pool hoặc listener. Ứng dụng cần đọc tài liệu của thư viện để biết:

- Phương thức nào bắt đầu thread hoặc worker.
- Phương thức nào đóng client, pool hoặc scheduler.
- close() có chờ thread kết thúc không.
- Có timeout shutdown không.
- Tài nguyên có thể được chia sẻ giữa nhiều ứng dụng hay không.
- Thư viện có đăng ký MBean, shutdown hook hoặc callback toàn cục không.

Ví dụ, nếu ứng dụng tạo một message consumer hoặc HTTP client có connection pool, phải đóng nó trong quá trình contextDestroyed() hoặc lifecycle manager của framework.

Không nên gọi System.exit() hoặc đăng ký JVM shutdown hook riêng cho mỗi web application. Shutdown hook chỉ chạy khi JVM kết thúc, không chạy khi một WAR được undeploy hoặc reload. Hook có thể giữ tham chiếu tới class loader của ứng dụng và gây leak.

Nếu dùng Spring, CDI implementation hoặc framework khác, hãy dùng lifecycle mechanism của framework để đóng bean và resource mà framework sở hữu. Tránh tạo thêm một listener độc lập quản lý cùng tài nguyên theo cách trùng lặp.

## 11. Jakarta Concurrency và giới hạn của Tomcat

Jakarta Concurrency định nghĩa các dịch vụ như ManagedExecutorService, ManagedScheduledExecutorService và context propagation cho môi trường Jakarta EE tương thích.

Tomcat tập trung vào Servlet container và không cung cấp đầy đủ Jakarta EE Platform. Vì vậy, không thể mặc định rằng một resource như java:comp/DefaultManagedExecutorService luôn có sẵn trong Tomcat thuần.

Nếu ứng dụng cần managed concurrency, hãy xác định runtime hoặc implementation thực sự cung cấp dịch vụ đó và cấu hình tích hợp tương ứng. Nếu chạy trên Tomcat thuần, ứng dụng có thể quản lý ExecutorService riêng theo vòng đời ServletContext hoặc dùng framework cung cấp cơ chế phù hợp.

Không tự khai báo một JNDI name rồi giả định container sẽ tự tạo managed executor. JNDI chỉ là cơ chế tra cứu; resource implementation và lifecycle phải được cung cấp thật.

## 12. Theo dõi thread và phát hiện thread leak

### 12.1. Quan sát bằng thread dump

Khi Tomcat chậm hoặc không dừng, thread dump giúp xác định:

- Thread nào đang chạy và thread nào đang chờ.
- Thread thuộc Connector, executor hay ứng dụng.
- Thread có bị block trên I/O, lock hoặc queue không.
- Thread có tên riêng của ứng dụng không.
- Có nhiều thread cùng tên được tạo qua nhiều lần redeploy không.

Có thể lấy thread dump bằng công cụ JDK:

~~~bash
jcmd <PID> Thread.print
~~~

Hoặc:

~~~bash
jstack <PID>
~~~

Thay PID bằng process ID của Tomcat. Thread dump có thể chứa tên class, đường dẫn và dữ liệu nhạy cảm trong stack hoặc biến cục bộ tùy công cụ; cần xử lý như dữ liệu vận hành nội bộ.

### 12.2. Theo dõi executor

Nên thu thập các chỉ số:

| Chỉ số | Ý nghĩa |
|---|---|
| Pool size | Tổng số worker hiện có |
| Active count | Số worker đang chạy task |
| Queue size | Số task đang chờ |
| Completed task count | Số task đã hoàn thành |
| Rejected task count | Số task bị từ chối |
| Task duration | Thời gian thực thi |
| Shutdown state | Executor đã nhận yêu cầu shutdown hay chưa |

Nếu queue size tăng liên tục, tốc độ gửi task đang vượt tốc độ xử lý. Tăng số thread không phải lúc nào cũng giải quyết được vấn đề; downstream có thể bị quá tải thêm.

### 12.3. Kiểm tra sau redeploy

Trong môi trường thử nghiệm, có thể:

1. Ghi nhận số thread và tên thread trước deploy.
2. Deploy ứng dụng và tạo một số tác vụ nền.
3. Undeploy hoặc reload ứng dụng.
4. Kiểm tra log cleanup và trạng thái executor.
5. Lấy thread dump sau khi Context đã dừng.
6. Xác nhận không còn thread ứng dụng cũ, scheduler cũ hoặc task tiếp tục truy cập tài nguyên đã đóng.
7. Deploy lại nhiều lần và theo dõi thread count cùng heap.

Không chỉ dựa vào tổng thread count của JVM vì Tomcat và các thư viện khác cũng tạo thread. Hãy dùng tên thread, stack trace và class loader để xác định chủ sở hữu.

## 13. Những lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Tomcat log cảnh báo thread chưa dừng khi reload | Thread ứng dụng chạy vô hạn hoặc executor chưa shutdown | Đóng executor trong contextDestroyed() và xử lý interrupt |
| Thread count tăng sau mỗi redeploy | Tạo pool mới nhưng không dừng pool cũ | Gắn pool vào ServletContext và cleanup tập trung |
| Tomcat không shutdown trong thời gian dự kiến | Task chặn I/O hoặc bỏ qua interrupt | Đặt timeout I/O, kiểm tra interrupt và giới hạn thời gian cleanup |
| Heap tăng sau reload | Thread hoặc static registry giữ webapp class loader | Kiểm tra TCCL, ThreadLocal, static reference và shutdown hook |
| Queue tăng liên tục | Producer gửi task nhanh hơn worker xử lý | Giới hạn queue, backpressure, từ chối task hoặc chuyển sang broker |
| Request bị chậm khi gửi task | CallerRunsPolicy chạy task trên request thread | Đánh giá rejection policy và capacity |
| Task lỗi nhưng không thấy UncaughtExceptionHandler | Task được gửi bằng submit() và exception nằm trong Future | Đọc Future hoặc xử lý exception trong task |
| Job chạy lặp trên nhiều instance | Mỗi Tomcat có scheduler riêng | Dùng distributed lock hoặc scheduler/job store tập trung |
| ThreadLocal rò rỉ dữ liệu giữa request | Không gọi remove() trên worker thread tái sử dụng | Xóa trong finally |
| Task dùng object request sau khi response hoàn tất | Truyền request-scoped object vào background task | Trích xuất DTO/ID và tải dữ liệu độc lập |

## 14. Checklist quản lý thread trong production

Trước khi triển khai tác vụ nền, hãy kiểm tra:

1. Thread có thực sự cần thiết hay có thể dùng Servlet async hoặc cơ chế framework?
2. Ai sở hữu thread, executor, scheduler và các tài nguyên mà task sử dụng?
3. Executor có giới hạn worker và hàng đợi không?
4. Chính sách từ chối task có được xử lý thành phản hồi phù hợp không?
5. Task có timeout cho database, HTTP client và I/O không?
6. Task có phản ứng với interrupt và giải phóng resource trong finally không?
7. Executor có được shutdown khi ServletContext bị hủy không?
8. Thời gian chờ shutdown có giới hạn không?
9. Có lưu hoặc truyền request/response/session object sang task nền không?
10. ThreadLocal có được xóa sau mỗi task/request không?
11. TCCL và static reference có giữ class loader cũ sau redeploy không?
12. Thư viện bên thứ ba có API close/shutdown rõ ràng không?
13. Scheduler có chạy trùng khi Tomcat có nhiều instance không?
14. Công việc quan trọng có cần queue/job store bền vững thay vì bộ nhớ tiến trình không?
15. Đã kiểm tra thread dump và số thread sau nhiều lần redeploy chưa?

## 15. Kết luận

Thread do ứng dụng tự tạo thuộc trách nhiệm của ứng dụng. Tomcat quản lý worker thread của Connector và các thread nội bộ của container; ứng dụng không được coi những thread đó là tài nguyên của mình. Với thread pool hoặc scheduler do ứng dụng tạo, cần có chủ sở hữu rõ ràng, giới hạn năng lực, cơ chế xử lý lỗi và quy trình shutdown gắn với vòng đời web application.

ServletContextListener là một điểm phù hợp để khởi tạo và đóng executor thuộc ứng dụng. ExecutorService với hàng đợi hữu hạn giúp kiểm soát lượng công việc, còn interrupt, timeout và cleanup giúp task kết thúc an toàn. Khi cần xử lý bất đồng bộ trong request, hãy cân nhắc Servlet async; khi cần bảo đảm công việc sống qua restart hoặc chạy đúng một lần trên nhiều instance, hãy dùng hàng đợi hoặc scheduler có lưu trữ bền vững.

Quản lý thread đúng cách giúp Tomcat shutdown và redeploy sạch, hạn chế memory leak, tránh quá tải do tạo thread không giới hạn và giữ cho tài nguyên của mỗi web application được giải phóng đúng thời điểm.

## Tài liệu tham khảo

- [Apache Tomcat 11 – Executor Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/executor.html): cấu hình thread pool dùng chung cho Connector.
- [Apache Tomcat 11 – HTTP Connector Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/http.html): các thuộc tính maxThreads, minSpareThreads, maxConnections và acceptCount.
- [Jakarta Servlet Specification](https://jakarta.ee/specifications/servlet/): vòng đời web application, ServletContextListener và asynchronous processing.
- [Jakarta Servlet API – ServletContextListener](https://jakarta.ee/specifications/servlet/6.1/apidocs/jakarta.servlet/jakarta/servlet/servletcontextlistener): callback khởi tạo và hủy ServletContext.
- [Jakarta Servlet API – AsyncContext](https://jakarta.ee/specifications/servlet/6.1/apidocs/jakarta.servlet/jakarta/servlet/asynccontext): thực thi và quản lý request bất đồng bộ.
- [Jakarta Concurrency](https://jakarta.ee/specifications/concurrency/): đặc tả managed executor và concurrency trong môi trường Jakarta EE.
- [Java SE – ExecutorService](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ExecutorService.html): gửi task, shutdown, awaitTermination và quản lý executor.
- [Java SE – Thread](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Thread.html): vòng đời thread, interrupt, daemon và context class loader.

