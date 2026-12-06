# Shutdown hook, thứ tự không bảo đảm và giới hạn thời gian dừng

Khi một tiến trình Java kết thúc, JVM có thể thực hiện một chuỗi công việc dọn dẹp trước khi thoát. Java cung cấp shutdown hook để ứng dụng đăng ký những thread sẽ chạy khi JVM bắt đầu quá trình shutdown. Đây là cơ hội cuối để dừng nhận yêu cầu, hoàn tất công việc đang xử lý, ghi dữ liệu cần thiết và đóng tài nguyên.

Các shutdown hook có ba đặc điểm quan trọng: JVM không bảo đảm thứ tự chạy giữa nhiều hook, các hook có thể chạy đồng thời, và JVM chờ các hook kết thúc trước khi hoàn tất quá trình shutdown bình thường. Vì vậy, một hook bị treo có thể giữ tiến trình sống lâu hơn dự kiến. Java API không đặt timeout riêng cho từng hook; giới hạn thời gian thực tế thường đến từ service manager, container runtime hoặc hệ thống điều phối đang quản lý tiến trình.

Bài học này giải thích vòng đời shutdown, cách đăng ký và tổ chức hook, lý do thứ tự không được bảo đảm, cách thiết kế dọn dẹp có giới hạn thời gian và cách phối hợp với cơ chế dừng của môi trường triển khai.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Mô tả các tình huống khiến JVM bắt đầu shutdown bình thường.
2. Đăng ký, gỡ bỏ và triển khai một shutdown hook đúng cách.
3. Giải thích vì sao thứ tự giữa nhiều hook không được bảo đảm và chúng có thể chạy đồng thời.
4. Nhận diện deadlock, race condition và phụ thuộc tài nguyên trong quá trình shutdown.
5. Thiết kế quy trình dừng theo các bước quiesce, drain, flush và close.
6. Phân biệt timeout của ứng dụng với grace period do hệ điều hành hoặc nền tảng điều phối đặt ra.
7. Viết cleanup có deadline, timeout cho I/O và chiến lược xử lý khi công việc không hoàn tất.
8. Điều tra một tiến trình Java dừng chậm hoặc bị buộc kết thúc.

## 1. JVM bắt đầu shutdown khi nào?

### 1.1. Shutdown bình thường

JVM bắt đầu shutdown khi một trong các điều kiện chính sau xảy ra:

- Tất cả thread không phải daemon đã kết thúc.
- Ứng dụng gọi System.exit(status), trực tiếp hoặc thông qua Runtime.exit(status).
- Môi trường hệ điều hành gửi một tín hiệu hoặc sự kiện mà JVM xử lý như yêu cầu shutdown bình thường, tùy nền tảng và cách triển khai.

Khi shutdown bình thường bắt đầu, JVM chuyển sang trạng thái không tiếp nhận đăng ký hook mới. JVM khởi chạy các shutdown hook đã đăng ký, chờ chúng kết thúc, sau đó hoàn tất quá trình thoát.

Ví dụ:

~~~java
public class ShutdownDemo {
    public static void main(String[] args) {
        System.out.println("Application is running");
        System.exit(0);
    }
}
~~~

Lệnh System.exit(0) yêu cầu JVM bắt đầu shutdown bình thường. Nếu có shutdown hook đã đăng ký, các hook đó được chạy trong quá trình này.

Việc thread main kết thúc không nhất thiết làm JVM thoát ngay. Nếu vẫn còn thread không phải daemon đang hoạt động, tiến trình tiếp tục chạy. Đây là lý do một ứng dụng Java có thể vẫn tồn tại sau khi main đã trả về.

### 1.2. Shutdown hook không chạy trong mọi cách kết thúc tiến trình

Shutdown hook chỉ là cơ chế dọn dẹp trong quá trình shutdown bình thường. Không thể dựa vào nó cho mọi tình huống kết thúc.

| Tình huống | Shutdown hook có được bảo đảm chạy? | Giải thích |
|---|---|---|
| System.exit(status) | Có, nếu JVM có thể thực hiện shutdown bình thường | JVM bắt đầu chuỗi shutdown và chạy các hook đã đăng ký. |
| Tất cả non-daemon thread kết thúc | Có | JVM bắt đầu shutdown bình thường. |
| SIGTERM hoặc sự kiện dừng tương đương | Thông thường có trên JVM hỗ trợ xử lý tín hiệu đó | Hành vi cụ thể phụ thuộc nền tảng và JVM. |
| Runtime.halt(status) | Không | halt dừng JVM ngay mà bỏ qua chuỗi shutdown bình thường. |
| SIGKILL trên hệ Unix | Không | Tiến trình bị hệ điều hành kết thúc cưỡng bức; không có cơ hội chạy hook. |
| JVM crash, lỗi tiến trình nghiêm trọng hoặc mất điện | Không được bảo đảm | JVM có thể không còn khả năng thực thi mã Java để dọn dẹp. |

Trên hệ Unix, SIGTERM thường được dùng để yêu cầu tiến trình kết thúc có trật tự. SIGKILL (ví dụ lệnh kill -9) không thể bị tiến trình bắt hoặc xử lý. Với Windows, cách hệ điều hành gửi sự kiện dừng và cách JVM phản ứng phụ thuộc loại tiến trình và môi trường chạy.

Runtime.halt(status) là API kết thúc JVM ngay lập tức. Nó hữu ích trong một số tình huống khẩn cấp ở cấp runtime, nhưng không phải cách dừng ứng dụng thông thường vì các hook và nhiều bước cleanup khác bị bỏ qua.

**Không đặt tính đúng đắn hoặc tính bền vững của dữ liệu vào giả định rằng shutdown hook chắc chắn sẽ chạy.** Dữ liệu quan trọng cần được ghi nhận và commit trong quá trình xử lý bình thường, có transaction, checkpoint hoặc cơ chế phục hồi phù hợp.

### 1.3. Các bước tổng quát của shutdown

Một shutdown bình thường có thể hình dung như sau:

~~~mermaid
flowchart TD
    A["JVM đang chạy"] --> B{"Điều kiện shutdown?"}
    B -->|"System.exit / hết non-daemon thread / tín hiệu phù hợp"| C["Bắt đầu shutdown"]
    C --> D["Không nhận đăng ký hook mới"]
    D --> E["Khởi chạy các shutdown hook"]
    E --> F["Các hook chạy đồng thời, thứ tự không xác định"]
    F --> G{"Tất cả hook đã kết thúc?"}
    G -->|Chưa| F
    G -->|Rồi| H["JVM hoàn tất shutdown"]
    B -->|"Runtime.halt hoặc kết thúc cưỡng bức"| I["Dừng ngay, không bảo đảm hook"]
~~~

Sơ đồ mô tả khái niệm. Các chi tiết nội bộ và cách xử lý tín hiệu có thể khác theo JVM và hệ điều hành.

## 2. Đăng ký và gỡ bỏ shutdown hook

### 2.1. Đăng ký bằng Runtime.addShutdownHook

Java cho phép đăng ký một Thread làm shutdown hook:

~~~java
public class HookExample {
    public static void main(String[] args) {
        Runtime.getRuntime().addShutdownHook(
            new Thread(() -> {
                System.out.println("Closing application resources");
            }, "application-shutdown")
        );

        System.out.println("Application started");
    }
}
~~~

Một số điểm cần nhớ:

- Đối số truyền vào addShutdownHook là một Thread mới ở trạng thái NEW.
- Không tự gọi start() cho hook trước khi đăng ký.
- Mỗi hook cần là một Thread instance riêng; không đăng ký lại cùng một thread.
- JVM khởi chạy hook khi quá trình shutdown bắt đầu.
- Hook phải tự hoàn thành công việc và kết thúc thread.

Tên thread như application-shutdown giúp nhận diện nó trong thread dump. Tên có ý nghĩa cũng giúp phân biệt hook với thread nghiệp vụ và thread nền của thư viện.

### 2.2. Gỡ bỏ hook bằng removeShutdownHook

Nếu ứng dụng cần hủy đăng ký một hook trước khi shutdown, có thể gọi:

~~~java
Thread hook = new Thread(this::cleanup, "application-shutdown");
Runtime runtime = Runtime.getRuntime();

runtime.addShutdownHook(hook);

// Khi ứng dụng còn đang chạy và không còn cần hook:
boolean removed = runtime.removeShutdownHook(hook);
~~~

Kết quả true cho biết hook đã được gỡ bỏ. Kết quả false cho biết thread đó không được đăng ký tại thời điểm gọi.

Một khi shutdown đã bắt đầu, việc thêm hoặc gỡ hook sẽ gây IllegalStateException. Vì vậy, không nên thiết kế quy trình shutdown dựa trên việc một hook khác sẽ gỡ hook của mình vào phút cuối.

### 2.3. Các lỗi khi đăng ký

| Trường hợp | Kết quả thường gặp |
|---|---|
| Đăng ký cùng một Thread instance nhiều lần | IllegalArgumentException. |
| Đăng ký một thread đã được start | IllegalArgumentException. |
| Đăng ký hook sau khi shutdown bắt đầu | IllegalStateException. |
| Gỡ hook sau khi shutdown đã bắt đầu | IllegalStateException. |
| Đăng ký hook là null | NullPointerException. |

Các điều kiện lỗi được định nghĩa trong Java API của Runtime. Khi đọc tài liệu cho JDK cụ thể, hãy đối chiếu phiên bản đang chạy vì các quy định về SecurityManager và kiểm soát quyền đã thay đổi qua các phiên bản Java.

### 2.4. Shutdown hook là thread do JVM khởi chạy

Ứng dụng không tự điều khiển thứ tự gọi run() của hook. JVM khởi chạy hook như các thread khi shutdown bắt đầu. Do đó, phần thân hook cần tuân theo các nguyên tắc đồng thời giống các thread khác:

- Bảo vệ trạng thái dùng chung bằng cơ chế đồng bộ phù hợp.
- Tránh giữ khóa trong khi chờ I/O hoặc chờ một thread khác.
- Không giả định thread nghiệp vụ đã dừng trước khi hook chạy.
- Không giả định logging, metrics hoặc connection pool vẫn hoạt động đầy đủ.
- Có giới hạn thời gian cho thao tác có thể chặn.

## 3. Vì sao thứ tự shutdown hook không được bảo đảm?

### 3.1. Nhiều hook có thể chạy đồng thời

Giả sử ứng dụng đăng ký ba hook:

~~~java
Runtime runtime = Runtime.getRuntime();

runtime.addShutdownHook(new Thread(database::close, "close-database"));
runtime.addShutdownHook(new Thread(metrics::flush, "flush-metrics"));
runtime.addShutdownHook(new Thread(server::stop, "stop-server"));
~~~

Không có hợp đồng rằng server sẽ dừng trước, metrics flush tiếp theo và database đóng cuối cùng. JVM có thể bắt đầu các hook theo thứ tự khác nhau và chúng có thể chạy đồng thời.

Thứ tự đăng ký không phải thứ tự thực thi. Việc đổi thứ tự các lệnh addShutdownHook không tạo ra một bảo đảm về thứ tự dừng.

### 3.2. Race condition giữa các hook

Khi nhiều hook cùng thao tác trên tài nguyên dùng chung, có thể xuất hiện race condition:

- Hook đóng database trong khi hook khác đang ghi dữ liệu metrics vào database.
- Hook đóng logging appender trong khi hook khác vẫn ghi log.
- Hook dừng executor trong khi hook khác đang gửi tác vụ vào executor.
- Hook đóng HTTP client trong khi hook khác đang gửi yêu cầu cuối cùng.
- Hai hook cùng đóng một tài nguyên mà API close không hỗ trợ gọi đồng thời.

Một số thư viện có close() idempotent, tức gọi nhiều lần vẫn an toàn. Một số thư viện khác không hỗ trợ điều đó. Không nên giả định mọi thao tác cleanup đều có thể gọi lặp hoặc gọi đồng thời.

### 3.3. Deadlock giữa hook và thread ứng dụng

Shutdown hook có thể chờ một khóa đang được giữ bởi thread nghiệp vụ. Nếu thread nghiệp vụ lại chờ hook hoàn thành hoặc chờ một tài nguyên mà hook đang giữ, tiến trình có thể deadlock.

Ví dụ về chuỗi phụ thuộc nguy hiểm:

~~~text
Thread nghiệp vụ:
    giữ lock L
    chờ tín hiệu shutdown hoàn tất

Shutdown hook:
    chờ lock L
    chỉ gửi tín hiệu sau khi lấy được lock L
~~~

Hai bên chờ nhau vô thời hạn. Khi đó JVM không thể hoàn tất shutdown vì hook chưa kết thúc.

Để tránh tình huống này:

- Không giữ khóa dài hạn trong khi chờ hook hoặc thread khác.
- Không gọi callback tùy ý trong lúc giữ khóa cleanup.
- Tránh dùng chung một monitor lớn cho cả hoạt động nghiệp vụ và cleanup.
- Thiết kế trạng thái shutdown bằng cờ hoặc cơ chế phối hợp rõ ràng.
- Giới hạn thời gian chờ lock nếu thư viện cho phép.

### 3.4. Hook lỗi không tạo ra thứ tự mới

Nếu một hook ném exception và kết thúc bất thường, JVM vẫn tiếp tục xử lý các hook còn lại. Exception không làm cho JVM tự động chạy hook tiếp theo theo một thứ tự được xác định trước.

Tuy nhiên, một hook bị block hoặc lặp vô hạn có thể không bao giờ kết thúc. JVM chờ các hook hoàn thành trong quá trình shutdown bình thường, vì vậy một hook treo có thể giữ tiến trình sống.

Không nên coi việc một hook ném exception là cơ chế timeout. Exception chỉ kết thúc luồng thực thi của hook đó nếu nó không bị xử lý; nó không hủy những hook khác và không buộc JVM kết thúc ngay.

## 4. Khi cleanup có phụ thuộc, hãy điều phối trong một hook

### 4.1. Một hook điều phối có trình tự rõ ràng

Nếu các bước cleanup có phụ thuộc, ví dụ worker cần database để hoàn tất request đang xử lý, hãy dùng một hook điều phối để gọi các bước theo thứ tự mong muốn.

Một trình tự thường gặp:

~~~mermaid
flowchart TD
    A["Shutdown bắt đầu"] --> B["Quiesce: ngừng nhận công việc mới"]
    B --> C["Drain: chờ công việc đang chạy"]
    C --> D["Stop: dừng executor và worker"]
    D --> E["Flush: ghi metrics và log cuối"]
    E --> F["Close: đóng database và client"]
    F --> G["Hook kết thúc"]
~~~

Ý nghĩa từng bước:

1. **Quiesce:** ngừng nhận request hoặc message mới để số lượng công việc không tiếp tục tăng.
2. **Drain:** cho request đang xử lý hoàn thành trong khoảng thời gian cho phép.
3. **Stop:** yêu cầu executor và worker dừng nhận task, rồi chờ chúng kết thúc.
4. **Flush:** ghi dữ liệu metrics, buffer log hoặc trạng thái cần thiết.
5. **Close:** đóng database pool, HTTP client, socket, file handle và tài nguyên khác.

Thứ tự thực tế phụ thuộc quan hệ tài nguyên. Nếu metrics cần database để flush, phải flush trước khi đóng database. Nếu worker cần database để hoàn thành công việc, cần chờ worker trước khi đóng database.

### 4.2. Ví dụ về một shutdown coordinator

Ví dụ dưới đây minh họa cấu trúc điều phối. Các interface Server, Metrics và Database đại diện cho adapter của ứng dụng; các thao tác flush/close phải thực sự tôn trọng timeout mà ứng dụng truyền vào.

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.TimeUnit;

final class ApplicationShutdown {
    private static final long BUDGET_SECONDS = 20;

    private final Server server;
    private final ExecutorService workers;
    private final Metrics metrics;
    private final Database database;

    ApplicationShutdown(
            Server server,
            ExecutorService workers,
            Metrics metrics,
            Database database) {
        this.server = server;
        this.workers = workers;
        this.metrics = metrics;
        this.database = database;
    }

    void register() {
        Runtime.getRuntime().addShutdownHook(
            new Thread(this::stop, "application-shutdown")
        );
    }

    private void stop() {
        long deadline = System.nanoTime()
                + TimeUnit.SECONDS.toNanos(BUDGET_SECONDS);

        // 1. Ngừng nhận request mới.
        server.stopAcceptingRequests();

        // 2. Ngừng nhận task mới và chờ task đang chạy.
        workers.shutdown();

        try {
            if (!awaitUntil(deadline)) {
                // Yêu cầu các task đang chạy phản hồi interrupt.
                workers.shutdownNow();

                if (!awaitUntil(deadline)) {
                    // Không đóng database khi worker vẫn có thể đang dùng nó.
                    reportIncompleteShutdown();
                    return;
                }
            }
        } catch (InterruptedException e) {
            workers.shutdownNow();
            Thread.currentThread().interrupt();
            reportInterruptedShutdown();
            return;
        }

        // 3. Worker đã dừng, có thể flush và đóng dependency.
        try {
            metrics.flush(remainingNanos(deadline), TimeUnit.NANOSECONDS);
        } catch (Exception e) {
            reportCleanupFailure("metrics", e);
        }

        try {
            database.close(
                remainingNanos(deadline),
                TimeUnit.NANOSECONDS
            );
        } catch (Exception e) {
            reportCleanupFailure("database", e);
        }
    }

    private boolean awaitUntil(long deadline)
            throws InterruptedException {
        long remaining = remainingNanos(deadline);
        return remaining > 0
                && workers.awaitTermination(
                    remaining, TimeUnit.NANOSECONDS
                );
    }

    private static long remainingNanos(long deadline) {
        return Math.max(0L, deadline - System.nanoTime());
    }

    private void reportIncompleteShutdown() {
        // Ghi nhận tối thiểu, không thực hiện I/O không giới hạn.
    }

    private void reportInterruptedShutdown() {
        // Ghi nhận tối thiểu, giữ trạng thái interrupt.
    }

    private void reportCleanupFailure(String resource, Exception error) {
        // Diagnostic phải ngắn gọn và có giới hạn thời gian.
    }

    interface Server {
        void stopAcceptingRequests();
    }

    interface Metrics {
        void flush(long timeout, TimeUnit unit) throws Exception;
    }

    interface Database {
        void close(long timeout, TimeUnit unit) throws Exception;
    }
}
~~~

Điểm cần chú ý:

- Chỉ có một hook điều phối các bước phụ thuộc.
- Deadline tổng được tạo một lần bằng System.nanoTime(), đồng hồ đơn điệu phù hợp để đo khoảng thời gian.
- Mỗi thao tác nhận phần thời gian còn lại, không được cộng dồn một timeout mới cho từng bước.
- Executor được shutdown trước; nếu hết thời gian thì shutdownNow() yêu cầu task phản hồi interrupt.
- Database chỉ được đóng sau khi worker đã dừng, tránh đóng tài nguyên mà task vẫn đang dùng.
- Adapter của metrics và database phải thực hiện timeout thực sự. Chỉ truyền tham số timeout mà bỏ qua nó không tạo ra giới hạn thời gian.

Ví dụ là khung kiến trúc; các interface và phương thức report cần được triển khai theo thư viện ứng dụng. Nếu worker không dừng được trong deadline, coordinator ghi nhận trạng thái và kết thúc hook. Nền tảng triển khai có thể tiếp tục đếm thời gian grace period và buộc kết thúc tiến trình sau đó.

### 4.3. Vì sao không đăng ký một hook cho mỗi tài nguyên?

Một hook riêng cho mỗi tài nguyên có vẻ dễ tổ chức, nhưng nếu tài nguyên có quan hệ phụ thuộc thì JVM không bảo đảm thứ tự chạy giữa chúng.

Ví dụ:

~~~text
Metrics flush cần Database
Worker cần Database
Server cần Worker dừng trước khi đóng

Hook A: close Database
Hook B: flush Metrics
Hook C: stop Worker
Hook D: stop Server
~~~

Bốn hook trên có thể chạy đồng thời. Database có thể bị đóng trước khi metrics flush hoặc worker hoàn tất.

Có thể chia hook theo nhóm độc lập nếu chúng không có tài nguyên chung hoặc phụ thuộc lẫn nhau. Với một quy trình shutdown có thứ tự, một hook điều phối thường dễ hiểu và kiểm soát hơn.

## 5. Thiết kế cleanup có giới hạn thời gian

### 5.1. Java không đặt timeout riêng cho shutdown hook

Runtime.addShutdownHook() không nhận tham số timeout. Java API cũng không cung cấp thuộc tính tiêu chuẩn để nói rằng mỗi hook chỉ được chạy tối đa một số giây.

Nếu hook chờ network vô thời hạn, đợi một thread không kết thúc hoặc gọi close() có thể block, JVM có thể tiếp tục chờ hook đó. Do đó, timeout phải được thiết kế trong ứng dụng và phối hợp với deadline của nền tảng.

Không nên nhầm lẫn:

- **Timeout của thao tác:** giới hạn thời gian một kết nối, truy vấn, flush hoặc chờ thread.
- **Deadline tổng của ứng dụng:** thời điểm cuối cùng mà ứng dụng dự kiến hoàn thành cleanup.
- **Grace period của nền tảng:** khoảng thời gian service manager/container cho tiến trình dừng trước khi gửi tín hiệu kết thúc cưỡng bức.

### 5.2. Dùng một deadline tổng thay vì nhiều timeout độc lập

Giả sử nền tảng cho ứng dụng 30 giây để dừng. Nếu mỗi bước cleanup đều được cấp timeout 30 giây, năm bước có thể mất đến 150 giây.

Thay vào đó, tạo một deadline chung:

~~~java
long deadline = System.nanoTime()
        + TimeUnit.SECONDS.toNanos(25);
~~~

Trước mỗi bước, tính phần thời gian còn lại:

~~~java
long remaining = Math.max(0L, deadline - System.nanoTime());

if (remaining > 0) {
    resource.flush(remaining, TimeUnit.NANOSECONDS);
}
~~~

Dùng System.nanoTime() để đo khoảng thời gian thay vì System.currentTimeMillis(), vì đồng hồ lịch có thể thay đổi do đồng bộ thời gian hoặc điều chỉnh hệ thống.

Nên dành một phần grace period làm khoảng dự phòng cho JVM thoát, tiến trình ghi log cuối cùng hoặc nền tảng thực hiện bước kết thúc. Không nên dùng toàn bộ thời gian cho một thao tác cleanup duy nhất.

### 5.3. Giới hạn timeout cho I/O

Các thao tác dễ khiến hook bị treo gồm:

- Kết nối tới database hoặc dịch vụ bên ngoài.
- Gửi request HTTP cuối cùng.
- Flush log qua mạng.
- Ghi file trên filesystem chậm hoặc bị lỗi.
- Chờ message broker xác nhận.
- Chờ lock do thread khác giữ.

Hãy dùng timeout cụ thể ở từng tầng:

| Thao tác | Cơ chế cần giới hạn |
|---|---|
| Kết nối database | Connection timeout |
| Truy vấn cuối | Query timeout |
| Gửi HTTP | Connect timeout, request timeout và read timeout |
| Flush message | Publish timeout hoặc bounded wait |
| Chờ executor | awaitTermination(timeout, unit) |
| Chờ thread | join(timeout) |
| Lấy lock | tryLock(timeout, unit) nếu dùng Lock hỗ trợ timeout |
| Flush metrics/log | Timeout do thư viện hoặc adapter cung cấp |

Nếu thư viện không có timeout cho thao tác có thể block, cần cân nhắc adapter hoặc API khác. Chạy thao tác không giới hạn trong hook có thể khiến tiến trình vượt grace period và bị hệ thống kết thúc cưỡng bức.

### 5.4. ExecutorService.shutdown và shutdownNow

ExecutorService cung cấp hai cách yêu cầu dừng:

~~~java
executor.shutdown();
~~~

shutdown() ngừng nhận task mới nhưng cho phép task đã được submit tiếp tục chạy.

~~~java
executor.shutdownNow();
~~~

shutdownNow() yêu cầu ngắt các task đang chạy bằng interrupt và trả về danh sách task đang chờ chưa được bắt đầu. Đây là yêu cầu dừng, không phải cưỡng chế giết thread.

Task cần hợp tác với cơ chế interrupt:

~~~java
void process() {
    try {
        while (!Thread.currentThread().isInterrupted()) {
            doOneUnitOfWork();
        }
    } finally {
        releaseLocalResources();
    }
}
~~~

Nếu task bắt interrupt và bỏ qua, hoặc đang ở trong một API không phản hồi interrupt, shutdownNow() không bảo đảm nó kết thúc. Vì vậy cần:

1. Gọi shutdown().
2. Chờ awaitTermination() trong thời gian giới hạn.
3. Nếu chưa kết thúc, gọi shutdownNow().
4. Chờ thêm trong phần thời gian còn lại.
5. Nếu task vẫn chưa dừng, ghi nhận trạng thái và áp dụng chính sách fallback.

Không nên chờ vô hạn bằng awaitTermination() với timeout quá lớn hoặc lặp polling không có deadline.

### 5.5. Timeout không đồng nghĩa với dừng cưỡng bức thread

Java không cung cấp cách an toàn để giết tùy ý một thread đang chạy. Thread.stop() đã bị deprecated từ lâu vì có thể làm hỏng invariant của đối tượng và trạng thái đồng bộ.

Khi một task không phản hồi interrupt, ứng dụng có thể:

- Bỏ qua phần cleanup phụ thuộc vào task đó nếu đóng tài nguyên sẽ gây hỏng dữ liệu.
- Ghi nhận tài nguyên chưa đóng và để hệ điều hành thu hồi tài nguyên cấp tiến trình khi tiến trình kết thúc.
- Để service manager thực hiện kết thúc cưỡng bức sau grace period.
- Thiết kế task theo đơn vị công việc nhỏ, có checkpoint và có thể tiếp tục hoặc phục hồi sau restart.

Một deadline tốt giúp ứng dụng biết khi nào nên dừng chờ. Nó không thể biến một thao tác không hợp tác thành thao tác có thể bị hủy an toàn.

## 6. Phối hợp với service manager và container

### 6.1. Grace period thuộc về môi trường quản lý tiến trình

Trong môi trường production, tiến trình Java thường được một thành phần bên ngoài quản lý:

- Docker hoặc container runtime.
- Kubernetes hoặc nền tảng điều phối container.
- systemd hoặc service manager của hệ điều hành.
- Process supervisor hoặc hệ thống triển khai nội bộ.

Các thành phần này có thể gửi yêu cầu dừng, chờ trong một khoảng thời gian, rồi gửi tín hiệu cưỡng bức nếu tiến trình chưa thoát.

JVM không tự quyết định toàn bộ grace period của container hoặc service. Ứng dụng cần biết deadline do môi trường triển khai đặt ra và hoàn tất cleanup trong khoảng thời gian đó.

### 6.2. Ví dụ với Docker

Khi dừng một container bằng lệnh docker stop, container runtime thường gửi tín hiệu dừng đến tiến trình chính (PID 1), chờ trong stop timeout, rồi gửi SIGKILL nếu tiến trình chưa kết thúc.

Với ứng dụng Java, luồng điển hình là:

~~~text
docker stop
    |
    v
Gửi SIGTERM tới tiến trình Java
    |
    v
JVM bắt đầu shutdown bình thường
    |
    v
Shutdown hook chạy
    |
    +---- Hook kết thúc kịp thời ----> JVM thoát
    |
    +---- Quá thời gian -------------> SIGKILL
                                      |
                                      v
                                 Hook bị cắt ngang
~~~

Stop timeout có thể cấu hình theo lệnh hoặc môi trường triển khai. Cần bảo đảm tiến trình Java nhận được tín hiệu đúng. Nếu shell script hoặc init process là PID 1 và không chuyển tiếp tín hiệu tới Java process, shutdown hook có thể không được kích hoạt như dự kiến.

### 6.3. Ví dụ với Kubernetes

Khi Pod được yêu cầu kết thúc, kubelet thực hiện quy trình termination theo grace period đã cấu hình. Nếu có lifecycle hook preStop, bước đó cũng nằm trong thời gian dừng của Pod. Sau đó container nhận tín hiệu kết thúc (thông thường là SIGTERM). Khi grace period hết mà container vẫn chạy, runtime có thể gửi SIGKILL.

Các yếu tố cần phối hợp:

- terminationGracePeriodSeconds của Pod.
- Thời gian thực hiện preStop.
- Thời gian JVM cần để chạy shutdown hook.
- Thời gian drain request và hoàn tất tác vụ.
- Khoảng dự phòng cho JVM thoát và container runtime.

Ví dụ, nếu Pod có grace period 40 giây và preStop đã tiêu tốn 8 giây, ứng dụng còn ít hơn 32 giây cho phần shutdown sau đó. Không nên giả định Java hook có nguyên vẹn toàn bộ 40 giây.

Một ứng dụng web nên ngừng nhận traffic mới khi bắt đầu termination, đồng thời readiness và cơ chế load balancer phải phản ánh trạng thái sắp dừng. Nếu vẫn nhận request mới trong khi đang drain, ứng dụng có thể không bao giờ hoàn tất.

### 6.4. Ví dụ với systemd

systemd quản lý thời gian dừng service qua các cấu hình như TimeoutStopSec. Khi service dừng, systemd có thể gửi tín hiệu kết thúc và chờ trong khoảng cấu hình. Nếu quá thời gian, systemd áp dụng chính sách kill của unit.

Cần kiểm tra:

- Java có phải MainPID của service không.
- ExecStop có chạy một script chờ hoặc thực hiện cleanup riêng không.
- KillSignal và KillMode có phù hợp với cách ứng dụng tạo process con không.
- TimeoutStopSec có đủ cho deadline shutdown của ứng dụng không.

Nếu có script wrapper, script cần chuyển tiếp tín hiệu và chờ tiến trình Java kết thúc. Nếu wrapper thoát quá sớm hoặc không forward signal, hệ thống có thể đánh giá service đã dừng trong khi JVM vẫn còn hoạt động.

### 6.5. Đồng bộ deadline giữa ứng dụng và nền tảng

Ví dụ một nền tảng cho tổng cộng 45 giây để dừng:

| Khoảng thời gian dự kiến | Công việc |
|---|---|
| 0–3 giây | Ngừng nhận request và message mới. |
| 3–25 giây | Drain request đang xử lý và dừng worker. |
| 25–34 giây | Flush metrics, log và trạng thái cần thiết. |
| 34–39 giây | Đóng database pool, HTTP client và tài nguyên khác. |
| 39–45 giây | Khoảng dự phòng để JVM thoát và nền tảng hoàn tất termination. |

Đây là ví dụ phân bổ, không phải giá trị mặc định. Thời gian cần được đo bằng telemetry và thử nghiệm với workload thực tế. Nếu request có thể chạy lâu hơn grace period, cần có chính sách hủy, checkpoint hoặc từ chối công việc mới sớm hơn.

## 7. Các mẫu thiết kế an toàn cho shutdown

### 7.1. Dừng nhận công việc trước khi đóng dependency

Đóng database trước khi dừng worker có thể làm request đang chạy thất bại. Ngược lại, nếu không dừng nhận request mới, worker có thể tiếp tục nhận công việc và không bao giờ drain xong.

Thứ tự thường hợp lý:

1. Đánh dấu ứng dụng đang shutting down.
2. Ngừng nhận request hoặc message mới.
3. Chờ request đang chạy hoàn thành trong deadline.
4. Dừng worker và scheduler.
5. Flush buffer hoặc dữ liệu cần thiết.
6. Đóng dependency theo thứ tự phụ thuộc.
7. Kết thúc hook.

### 7.2. Cleanup phải idempotent

Một tài nguyên có thể được đóng trong đường dừng bình thường trước khi hook chạy. Hook cũng có thể chạy trong lúc một phần ứng dụng đang cleanup. Vì vậy, cleanup nên an toàn khi được gọi nhiều lần.

Ví dụ:

~~~java
import java.util.concurrent.atomic.AtomicBoolean;

final class ResourceOwner implements AutoCloseable {
    private final AtomicBoolean closed = new AtomicBoolean();

    @Override
    public void close() {
        if (!closed.compareAndSet(false, true)) {
            return;
        }

        closeUnderlyingResource();
    }

    private void closeUnderlyingResource() {
        // Đóng tài nguyên thực tế.
    }
}
~~~

AtomicBoolean bảo đảm chỉ một luồng thực hiện phần đóng tài nguyên trong ví dụ này. Trong ứng dụng thực tế, cần xử lý trường hợp closeUnderlyingResource() thất bại: có thể cần lưu trạng thái FAILED hoặc cho phép retry có kiểm soát thay vì đánh dấu đóng thành công trước khi biết kết quả.

### 7.3. Dùng một trạng thái lifecycle rõ ràng

Có thể biểu diễn trạng thái ứng dụng:

~~~text
RUNNING
   |
   v
QUIESCING
   |
   v
DRAINING
   |
   v
STOPPING
   |
   v
CLOSED
~~~

Mọi thành phần nên biết trạng thái hiện tại và hành vi được phép:

| Trạng thái | Hành vi |
|---|---|
| RUNNING | Nhận và xử lý công việc bình thường. |
| QUIESCING | Từ chối hoặc không nhận công việc mới. |
| DRAINING | Hoàn tất công việc đang chạy, không nhận thêm. |
| STOPPING | Đóng worker và dependency theo trình tự. |
| CLOSED | Không còn nhận hoặc xử lý công việc. |

State machine giúp tránh các hook độc lập tự suy đoán trạng thái của thành phần khác.

### 7.4. Tránh phụ thuộc vào daemon thread

Daemon thread không giữ JVM sống khi các non-daemon thread đã kết thúc. Khi JVM hoàn tất shutdown, daemon thread có thể bị dừng mà không có cơ hội hoàn tất cleanup.

Nếu một tác vụ là bắt buộc để dừng có trật tự, không nên chỉ giao nó cho daemon thread rồi giả định JVM sẽ chờ. Hook phải tự chờ tác vụ đó bằng một cơ chế có deadline.

### 7.5. Dùng try-with-resources và close bình thường

Shutdown hook nên là lớp bảo vệ cuối cùng, không phải cơ chế quản lý tài nguyên duy nhất. Với tài nguyên có phạm vi rõ ràng, ưu tiên try-with-resources:

~~~java
try (var input = Files.newInputStream(path)) {
    process(input);
}
~~~

Tài nguyên được đóng ngay khi khối sử dụng kết thúc, kể cả khi có exception. Hook chỉ xử lý các tài nguyên có vòng đời gắn với toàn bộ ứng dụng như server, worker pool hoặc connection pool.

## 8. Các lỗi shutdown thường gặp và cách điều tra

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Tiến trình còn sống sau System.exit | Một shutdown hook chưa kết thúc | Lấy thread dump, tìm thread có tên hook và stack trace. |
| Shutdown chậm ngẫu nhiên | Hook chờ network, lock hoặc executor | JFR, thread dump và log thời gian từng bước cleanup. |
| Lỗi ghi log cuối cùng | Logging appender đã bị hook khác đóng trước | Kiểm tra thứ tự phụ thuộc; gom cleanup vào coordinator. |
| Lỗi database trong lúc dừng | Database bị đóng khi worker vẫn xử lý request | Kiểm tra thứ tự drain worker và close connection pool. |
| Container bị SIGKILL | Ứng dụng vượt termination grace period | So sánh thời gian hook với stop timeout của nền tảng. |
| Một số message bị mất | Chưa flush hoặc commit trước khi tiến trình bị dừng | Kiểm tra acknowledgement, transaction, retry và checkpoint. |
| Hook không chạy | Kết thúc bằng halt, SIGKILL hoặc crash | Kiểm tra exit signal, container event và JVM fatal log. |
| Shutdown deadlock | Hook và thread nghiệp vụ chờ khóa hoặc tín hiệu của nhau | Thread dump, deadlock detection và lock ownership. |
| Hook đóng tài nguyên hai lần | Cleanup không idempotent hoặc nhiều hook cùng sở hữu | Kiểm tra quyền sở hữu tài nguyên và trạng thái close. |

### 8.1. Lấy thread dump khi shutdown bị treo

Nếu tiến trình còn sống sau khi shutdown bắt đầu, thread dump có thể cho thấy hook đang chờ ở đâu:

~~~bash
jcmd <pid> Thread.print
~~~

Tìm các thread có tên như application-shutdown hoặc tên hook do ứng dụng đặt. Kiểm tra:

- Thread đang RUNNABLE, WAITING, TIMED_WAITING hay BLOCKED.
- Stack trace đang ở lời gọi network, close, flush, join hoặc awaitTermination nào.
- Thread có đang chờ monitor hoặc lock do thread khác giữ không.
- Thread giữ lock đó có đang chờ chính shutdown hook không.

Một thread dump là ảnh chụp tại một thời điểm. Nếu vấn đề không rõ, lấy nhiều dump cách nhau một khoảng ngắn để xem stack có tiến triển hay đứng yên.

### 8.2. Dùng JFR để đo thời gian cleanup

JFR có thể giúp phân tích sự kiện thread, socket, file I/O, lock contention và thời điểm ứng dụng bắt đầu shutdown nếu ứng dụng ghi nhận sự kiện hoặc log tương ứng.

Một cách thực tế là thêm timestamp cho từng bước:

~~~text
shutdown-start
server-quiesced
workers-drained
metrics-flushed
database-closed
shutdown-hook-finished
~~~

Các timestamp nên dùng đồng hồ đơn điệu để đo duration. Log có thể được gửi tới một nơi độc lập hoặc ghi vào buffer an toàn; đừng để chính logging pipeline là dependency bắt buộc cho bước cleanup cuối.

### 8.3. Kiểm tra log của nền tảng

Nếu ứng dụng chạy trong container hoặc service manager, cần đối chiếu:

- Thời điểm yêu cầu dừng được gửi.
- Tín hiệu nào được gửi tới PID nào.
- Thời điểm hook bắt đầu và kết thúc.
- Grace period cấu hình.
- Thời điểm hệ thống gửi SIGKILL hoặc đánh dấu service timeout.
- Container hoặc service có wrapper process hay không.

Nếu JVM kết thúc vì SIGKILL, không thể kỳ vọng thread dump hoặc log cuối từ hook. Cần dựa vào telemetry và log được ghi trước khi shutdown bắt đầu.

## 9. Checklist thiết kế shutdown

Một quy trình shutdown đáng tin cậy cần trả lời được các câu hỏi sau:

- Ứng dụng dừng nhận request/message mới ở đâu?
- Công việc đang chạy được drain trong bao lâu?
- Thành phần nào cần thành phần nào để cleanup?
- Có một hook điều phối các bước phụ thuộc không?
- Tất cả I/O, lock wait và executor wait có timeout không?
- Deadline tổng có nhỏ hơn grace period của nền tảng không?
- Có khoảng dự phòng cho JVM và container thoát không?
- Nếu worker không dừng, ứng dụng có tránh đóng dependency đang được worker sử dụng không?
- Cleanup có idempotent và thread-safe không?
- Dữ liệu quan trọng đã được commit/checkpoint trong quá trình chạy chưa?
- Có thể điều tra shutdown chậm bằng thread dump, JFR và log nền tảng không?
- Ứng dụng có hoạt động đúng khi hook không được chạy hay không?

## 10. Những nhầm lẫn cần tránh

1. **Cho rằng hook chạy theo thứ tự đăng ký.** JVM không bảo đảm thứ tự; các hook có thể chạy đồng thời.
2. **Cho rằng hook là nơi chắc chắn thực hiện mọi cleanup.** halt, SIGKILL, crash hoặc mất điện có thể bỏ qua hook.
3. **Cho rằng JVM tự đặt timeout cho hook.** Runtime API không có timeout riêng; ứng dụng và môi trường triển khai phải phối hợp deadline.
4. **Cho rằng shutdownNow() giết thread ngay lập tức.** Nó gửi yêu cầu interrupt; task phải hợp tác để kết thúc.
5. **Cho rằng đóng tài nguyên nhiều lần luôn an toàn.** Cần thiết kế close idempotent hoặc có quyền sở hữu rõ ràng.
6. **Cho rằng thread main kết thúc là tiến trình Java kết thúc.** Non-daemon thread khác có thể giữ JVM sống.
7. **Cho rằng hook có thể phụ thuộc vào hook khác.** Không có bảo đảm thứ tự, nên phụ thuộc cần được điều phối trong một hook hoặc lifecycle coordinator.
8. **Cho rằng tăng grace period luôn sửa được shutdown treo.** Nếu hook deadlock hoặc chờ vô hạn, tăng timeout chỉ trì hoãn vấn đề.
9. **Cho rằng daemon thread sẽ hoàn tất cleanup.** JVM không cần chờ daemon thread khi hoàn tất shutdown.
10. **Cho rằng dữ liệu quan trọng có thể chỉ ghi lúc shutdown.** Shutdown hook không chạy trong mọi kiểu kết thúc; hãy commit và checkpoint trong quá trình hoạt động bình thường.

## Kết luận

Shutdown hook là cơ chế để JVM gọi mã cleanup khi quá trình shutdown bình thường bắt đầu. JVM chạy các hook theo thứ tự không được bảo đảm và có thể chạy đồng thời, vì vậy nhiều hook độc lập không thể tạo thành một quy trình dừng có thứ tự. Khi cleanup có quan hệ phụ thuộc, hãy gom chúng vào một coordinator và thực hiện quiesce, drain, stop, flush rồi close theo thứ tự rõ ràng.

Java không cung cấp timeout riêng cho shutdown hook. Mỗi thao tác có thể block cần timeout, toàn bộ quy trình cần một deadline đơn điệu, và deadline đó phải nằm trong grace period của service manager hoặc container. Nếu công việc không thể hoàn tất, ứng dụng cần có chính sách fallback rõ ràng và dữ liệu quan trọng phải có cơ chế commit hoặc phục hồi độc lập với shutdown hook.
