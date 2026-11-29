# Thời hạn dừng và tác vụ không chịu kết thúc

Một lần dừng Tomcat thành công cần nhiều hơn việc gửi lệnh shutdown. Tomcat phải ngừng nhận traffic mới, cho request đang chạy có cơ hội hoàn tất, dừng từng ứng dụng web, giải phóng tài nguyên và kết thúc JVM. Trong khi đó, hệ điều hành hoặc nền tảng triển khai thường đặt một giới hạn thời gian riêng; nếu tiến trình chưa dừng trước hạn, nó có thể bị kết thúc cưỡng bức.

Sự cố thường xuất hiện khi request bị kẹt ở database hoặc dịch vụ ngoài, tác vụ nền không nhận tín hiệu interrupt, servlet không giải phóng executor, hoặc thời hạn của systemd/Kubernetes ngắn hơn thời gian ứng dụng cần để dọn dẹp. Bài học này giải thích các giai đoạn shutdown, cách phân biệt những loại timeout, cách thiết kế tác vụ có thể dừng và cách điều tra một Tomcat không chịu kết thúc.

## 1. Dừng Tomcat là một chuỗi lifecycle

Tomcat quản lý vòng đời bằng các thành phần Catalina. Server, Service, Engine, Host, Context và Wrapper đều có trạng thái và callback lifecycle. Khi dừng một instance, các thành phần được chuyển từ trạng thái đang chạy sang dừng và giải phóng tài nguyên theo quan hệ cha-con.

Một chuỗi shutdown ở mức khái niệm:

~~~mermaid
flowchart TD
    A["Nhận yêu cầu dừng"] --> B["Đánh dấu instance không nhận traffic mới"]
    B --> C["Drain request và kết nối đang hoạt động"]
    C --> D["Dừng Server / Service / Connector"]
    D --> E["Dừng Host và từng Context"]
    E --> F["Dừng Filter, Servlet, Listener và resource ứng dụng"]
    F --> G["Dừng Executor, thread và tài nguyên nền"]
    G --> H["Đóng JVM"]
    H --> I["Tiến trình thoát"]
~~~

Thứ tự chi tiết giữa các thành phần nội bộ có thể khác theo phiên bản và cách cấu hình. Điều quan trọng là shutdown phải hoàn tất ở cả hai lớp: container Tomcat dừng các thành phần do nó quản lý, còn ứng dụng phải dừng những thread, executor, client và tài nguyên do ứng dụng tạo ra.

### 1.1. Những trạng thái lifecycle thường gặp

Tomcat dùng lifecycle state để thể hiện một thành phần đã khởi tạo, đang khởi động, đang chạy hay đang dừng. Có thể hiểu theo các giai đoạn:

- **NEW / INITIALIZING / INITIALIZED:** đối tượng được tạo và chuẩn bị cấu hình.
- **STARTING / STARTED:** thành phần đang khởi động hoặc đã sẵn sàng.
- **STOPPING / STOPPED:** thành phần đang giải phóng tài nguyên hoặc đã dừng.
- **DESTROYING / DESTROYED:** thành phần được tháo bỏ và giải phóng.
- **FAILED:** lifecycle gặp lỗi và không thể hoàn tất chuyển trạng thái bình thường.

Đây là trạng thái của từng thành phần. Một Context có thể dừng hoặc lỗi trong khi JVM Tomcat vẫn còn sống và các Context khác vẫn phục vụ. Ngược lại, khi JVM bị kill, mọi thành phần trong instance đều mất cơ hội hoàn tất cleanup.

### 1.2. Lệnh shutdown và thời hạn shutdown là hai việc khác nhau

Trong **server.xml**, phần tử Server có thể khai báo cổng và chuỗi lệnh shutdown:

~~~xml
<Server
    port="8105"
    shutdown="SHUTDOWN"
    address="127.0.0.1">
    <!-- Service, Connector và Engine -->
</Server>
~~~

Lệnh **catalina.sh stop** trên Linux/macOS hoặc **catalina.bat stop** trên Windows có thể dùng cơ chế shutdown của instance để yêu cầu Tomcat dừng. Cổng shutdown chỉ là kênh gửi yêu cầu bắt đầu dừng; nó không quy định ứng dụng có bao nhiêu giây để hoàn tất.

Có thể tắt shutdown port bằng **port="-1"** và để service manager gửi tín hiệu dừng tiến trình. Khi chọn cách này, cần xác minh cơ chế quản lý tiến trình và shutdown hook của JVM được cấu hình đúng.

Nếu giữ shutdown port, hãy giới hạn nó ở loopback hoặc mạng quản trị được bảo vệ. Không công khai cổng shutdown ra Internet vì người có thể gửi đúng lệnh sẽ có khả năng yêu cầu dừng instance.

## 2. Shutdown graceful và shutdown cưỡng bức

### 2.1. Graceful shutdown

Graceful shutdown là quy trình cho phép hệ thống hoàn tất công việc đang xử lý trước khi kết thúc. Với một Tomcat đứng sau load balancer, quy trình thường bắt đầu từ lớp ingress:

1. Đánh dấu node không còn readiness hoặc đưa node ra khỏi pool nhận traffic.
2. Dừng việc gửi request mới đến node; dùng cơ chế connection draining của load balancer nếu có.
3. Chờ request đang chạy hoàn tất trong thời hạn đã định.
4. Gửi lệnh dừng Tomcat.
5. Để Context và các thành phần ứng dụng giải phóng tài nguyên.
6. Xác minh JVM đã thoát và log shutdown không có lỗi.

Chỉ xóa node khỏi danh sách backend không nhất thiết đóng các kết nối keep-alive, WebSocket hoặc request đang xử lý. Cần hiểu hành vi drain của proxy/load balancer và chính sách connection timeout.

### 2.2. Shutdown cưỡng bức

Shutdown cưỡng bức xảy ra khi tiến trình bị kết thúc trước khi lifecycle cleanup hoàn tất, ví dụ:

- systemd hết **TimeoutStopSec** và gửi tín hiệu kill cuối cùng.
- Kubernetes hết **terminationGracePeriodSeconds** và kết thúc container.
- Người vận hành gửi **SIGKILL** hoặc dùng thao tác Force Stop.
- Máy chủ bị reboot hoặc mất điện.

Khi JVM nhận SIGKILL, Java shutdown hook không được chạy. Tomcat không thể bảo đảm **Servlet.destroy()**, **ServletContextListener.contextDestroyed()** hay các bước đóng resource được thực hiện.

Shutdown cưỡng bức có thể làm mất request đang xử lý, dữ liệu chưa ghi xong, tác vụ nền và trạng thái session chưa được lưu. Vì vậy đây nên là giới hạn cuối cùng để bảo vệ máy chủ, không phải phương pháp dừng thường ngày.

### 2.3. SIGTERM và SIGKILL

Trên hệ điều hành Unix-like:

- **SIGTERM** yêu cầu tiến trình kết thúc. JVM có cơ hội chạy shutdown hook, và Tomcat có thể thực hiện lifecycle stop nếu được khởi chạy đúng cách.
- **SIGKILL** kết thúc tiến trình ngay lập tức; không thể bắt hoặc xử lý tín hiệu này trong ứng dụng.

Không nên dùng **kill -9** như bước đầu tiên khi Tomcat dừng chậm. Hãy kiểm tra thread dump, log và nguyên nhân chờ trước khi quyết định kết thúc cưỡng bức.

## 3. Có nhiều loại timeout trong một lần dừng

Một trong những nguyên nhân phổ biến của shutdown lỗi là dùng một giá trị timeout cho nhiều lớp khác nhau. Mỗi timeout bảo vệ một giai đoạn và có chủ thể quản lý riêng.

| Timeout | Lớp quản lý | Ý nghĩa |
|---|---|---|
| Request deadline | Ứng dụng, HTTP client hoặc gateway | Giới hạn thời gian một request hoặc một lời gọi downstream |
| Async request timeout | Servlet API | Giới hạn thời gian xử lý bất đồng bộ của một request |
| Connection/query timeout | JDBC driver, database hoặc client mạng | Giới hạn thời gian chờ kết nối, đọc dữ liệu hoặc thực thi query |
| Drain timeout | Load balancer / ingress | Thời gian chờ request và connection đang hoạt động trước khi loại node |
| Servlet unload wait | Tomcat Context/Wrapper | Thời gian container chờ servlet đang xử lý request trước khi unload |
| Application cleanup timeout | Ứng dụng | Thời gian dành cho listener, executor và resource tự quản lý |
| Process stop timeout | systemd, Windows Service hoặc runtime | Thời gian nền tảng chờ tiến trình tự thoát trước khi kill |
| Container termination grace period | Docker/Kubernetes hoặc orchestrator | Cửa sổ tổng thể cho pre-stop, tín hiệu dừng và graceful exit |

Các timeout này không thay thế nhau. Ví dụ, tăng **TimeoutStopSec** không khiến một JDBC query tự kết thúc; nó chỉ cho tiến trình thêm thời gian để chờ. Ngược lại, đặt request timeout ngắn không bảo đảm một executor nền sẽ dừng nếu tác vụ không kiểm tra interrupt.

### 3.1. Timeout của request và lời gọi downstream

Một request có thể giữ worker thread trong lúc chờ database, HTTP service, file system hoặc lock. Nếu không đặt deadline, request có thể kéo dài rất lâu và làm shutdown phải chờ.

Cần đặt giới hạn ở đúng nơi:

- HTTP client: connect timeout, response/read timeout và deadline tổng.
- JDBC: connection acquisition timeout, query timeout và network/socket timeout theo driver.
- Database: statement timeout hoặc giới hạn truy vấn phù hợp.
- Lock: dùng timed wait hoặc cơ chế có thể hủy khi thiết kế cho phép.
- Request tổng thể: deadline ở gateway hoặc tầng ứng dụng.

Timeout ở từng lời gọi nên nằm trong ngân sách tổng của request. Không đặt timeout riêng lẻ quá lớn khiến tổng thời gian có thể vượt thời hạn drain.

### 3.2. Async request timeout

Servlet hỗ trợ asynchronous processing thông qua **AsyncContext**. Ứng dụng có thể đặt thời hạn cho request bằng **AsyncContext.setTimeout(...)** và xử lý callback timeout bằng **AsyncListener**.

Async timeout là giới hạn của request bất đồng bộ. Nó không tự động dừng mọi tác vụ nền mà ứng dụng đã khởi tạo. Khi timeout xảy ra, ứng dụng vẫn cần hoàn tất hoặc dispatch request đúng cách, hủy công việc không còn cần thiết và đóng resource liên quan.

Không nên giữ một AsyncContext vô thời hạn nếu client đã ngắt kết nối hoặc kết quả không còn cần thiết.

### 3.3. Thời gian chờ unload servlet

Trong lúc Context dừng, Tomcat phải xử lý servlet instance đang phục vụ request. Một số cấu hình/phiên bản có thuộc tính **unloadDelay** để giới hạn thời gian container chờ servlet hoàn tất trước khi unload.

Đây là thời gian chờ ở cấp servlet, không phải timeout tổng cho cả JVM. Nó không thể buộc một thread đang kẹt trong native call, I/O không timeout hoặc deadlock phải kết thúc. Hãy đối chiếu ý nghĩa và phạm vi thuộc tính với tài liệu của phiên bản Tomcat đang chạy trước khi điều chỉnh.

Nếu đặt thời gian chờ quá ngắn, request hợp lệ có thể bị gián đoạn. Nếu đặt quá dài, Context có thể mất nhiều thời gian dừng và đẩy toàn bộ quy trình vượt quá giới hạn của service manager.

### 3.4. Timeout của service manager và container runtime

Đối với systemd, **TimeoutStopSec** là thời gian service manager chờ thao tác stop. Nếu hết hạn mà tiến trình vẫn còn, systemd có thể gửi tín hiệu kết thúc cưỡng bức theo cấu hình như **SendSIGKILL** và **KillMode**.

Với Kubernetes, **terminationGracePeriodSeconds** là cửa sổ để pod dừng. **preStop** hook, thời gian drain và quá trình xử lý SIGTERM đều tiêu thụ ngân sách này. Hết thời hạn, runtime có thể gửi SIGKILL đến tiến trình còn sống.

Các giá trị phải được thiết kế cùng nhau. Nếu ứng dụng cần 40 giây cleanup nhưng nền tảng chỉ cho 20 giây, cleanup sẽ bị cắt giữa chừng dù Tomcat hoạt động đúng.

## 4. Tính ngân sách thời gian dừng

Hãy thiết kế thời hạn từ trong ra ngoài. Một mô hình tham khảo:

~~~text
Tổng thời gian dừng
  >= thời gian drain traffic
   + thời gian request còn lại
   + thời gian cleanup của Context
   + thời gian dừng executor và resource
   + thời gian JVM thoát
   + khoảng dự phòng
~~~

Các giai đoạn có thể chồng lấn một phần trong triển khai cụ thể, nhưng không nên dựa vào điều đó để đặt timeout sát nút. Hãy đo thời gian thực tế dưới tải và trong tình huống downstream chậm.

Ví dụ ngân sách minh họa:

| Giai đoạn | Ngân sách thử nghiệm |
|---|---:|
| Drain request mới và connection | 15 giây |
| Request đang xử lý hoàn tất | 20 giây |
| Context listener và resource cleanup | 10 giây |
| Executor và JVM exit | 5 giây |
| Khoảng dự phòng | 10 giây |
| Tổng thời gian dự kiến | 60 giây |

Đây không phải cấu hình khuyến nghị chung. Mỗi hệ thống phải đo theo latency, loại tác vụ, số Context, thời gian đóng connection và SLA thực tế.

Nguyên tắc là thời hạn ở lớp ngoài phải lớn hơn thời hạn của các bước bên trong:

- Request deadline phải kết thúc trước khi hết drain window.
- Cleanup của Context phải có đủ thời gian trước khi Tomcat được yêu cầu thoát.
- Thời hạn của Tomcat stop phải nằm trong **TimeoutStopSec** hoặc termination grace period.
- Orchestrator phải dành thêm khoảng dự phòng để ghi log, kết thúc JVM và xử lý sai lệch.

## 5. Vì sao một tác vụ không chịu kết thúc?

Tomcat có thể đã yêu cầu ứng dụng dừng nhưng một hoặc nhiều thread vẫn còn hoạt động. Các nguyên nhân thường gặp:

| Nguyên nhân | Biểu hiện | Vì sao shutdown bị giữ lại |
|---|---|---|
| Request chờ database | Stack trace của thread đang nằm trong JDBC hoặc socket I/O; trạng thái có thể là RUNNABLE hoặc trạng thái chờ | Worker thread chưa hoàn tất |
| HTTP call không timeout | Stack trace nằm trong client I/O | Lời gọi downstream không trả kết quả |
| Deadlock | Hai hoặc nhiều thread chờ lock của nhau | Không thread nào tiến tiếp |
| Executor không shutdown | Thread pool vẫn có worker sống | Non-daemon thread có thể giữ JVM |
| Scheduled task chạy vô hạn | Một task tiếp tục lặp sau khi Context dừng | Không có cờ dừng hoặc interrupt handling |
| Timer hoặc thread tự tạo | Thread còn sống sau contextDestroyed() | Ứng dụng không giữ handle để dừng |
| Async request không hoàn tất | AsyncContext không complete/dispatch | Request vẫn tồn tại sau timeout hoặc callback |
| Shutdown hook bị kẹt | JVM đã bắt đầu shutdown nhưng không thoát | Hook đang chờ I/O, lock hoặc task khác |
| Cleanup chờ vô hạn | destroy() hoặc listener block | Container không thể hoàn tất lifecycle |
| ThreadLocal/static reference | Classloader cũ còn được giữ | Context reload gây rò rỉ classloader và tài nguyên |

### 5.1. Thread daemon không phải giải pháp cleanup

Thread daemon không giữ JVM sống khi các non-daemon thread đã kết thúc. Tuy nhiên, daemon thread có thể bị dừng đột ngột khi JVM thoát, nên dữ liệu hoặc resource nó đang xử lý có thể bị bỏ dở.

Không biến mọi worker thành daemon chỉ để Tomcat thoát nhanh. Hãy xác định công việc có cần hoàn tất hay không, quản lý vòng đời rõ ràng và có cơ chế hủy phù hợp.

### 5.2. Interrupt không phải lệnh kill thread

**Thread.interrupt()** gửi tín hiệu yêu cầu thread dừng. Thread phải hợp tác bằng cách kiểm tra trạng thái interrupt hoặc xử lý **InterruptedException**.

Interrupt có thể đánh thức một số thao tác chờ có khả năng interruptible, nhưng không bảo đảm kết thúc mọi native call, I/O không timeout, deadlock hoặc đoạn mã bỏ qua interrupt.

**ExecutorService.shutdownNow()** thường yêu cầu các task đang chạy dừng bằng interrupt và trả về các task chưa bắt đầu. Nó không giết cưỡng bức thread đang chạy.

Không dùng **Thread.stop()** để kết thúc task. Cách này có thể làm object ở trạng thái không nhất quán và gây lỗi dữ liệu.

## 6. Thiết kế tác vụ nền có thể dừng

### 6.1. Sở hữu vòng đời executor

Mọi executor, scheduler hoặc thread do ứng dụng tạo phải có nơi sở hữu rõ ràng. Nếu vòng đời của tác vụ gắn với web application, hãy khởi tạo khi Context start và dừng khi Context stop, thường thông qua **ServletContextListener**.

Ví dụ listener quản lý executor:

~~~java
import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;
import jakarta.servlet.annotation.WebListener;

import java.util.List;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

@WebListener
public class WorkerLifecycleListener implements ServletContextListener {

    private ExecutorService workers;

    @Override
    public void contextInitialized(ServletContextEvent event) {
        workers = new ThreadPoolExecutor(
            2,
            4,
            30,
            TimeUnit.SECONDS,
            new ArrayBlockingQueue<>(100),
            new ThreadPoolExecutor.AbortPolicy()
        );
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        if (workers == null) {
            return;
        }

        workers.shutdown();

        try {
            if (!workers.awaitTermination(20, TimeUnit.SECONDS)) {
                List<Runnable> pending = workers.shutdownNow();
                event.getServletContext().log(
                    "Worker shutdown requested; pending tasks=" + pending.size()
                );

                if (!workers.awaitTermination(5, TimeUnit.SECONDS)) {
                    event.getServletContext().log(
                        "Worker executor did not terminate within the cleanup deadline"
                    );
                }
            }
        } catch (InterruptedException ex) {
            workers.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }
}
~~~

Ví dụ này minh họa cách quản lý executor có queue giới hạn. Trong ứng dụng thực tế, cần thêm thread naming, metrics, logging và chính sách xử lý task bị từ chối phù hợp. **shutdownNow()** chỉ gửi yêu cầu interrupt; task phải hợp tác để dừng.

Nếu executor do framework hoặc container quản lý, hãy dùng lifecycle integration của framework thay vì tự tạo thêm pool không có chủ sở hữu.

### 6.2. Viết task có thể nhận interrupt

Một worker dài hạn nên kiểm tra cờ interrupt và thoát có trật tự:

~~~java
public void runWorker() {
    while (!Thread.currentThread().isInterrupted()) {
        try {
            processNextItem();
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            break;
        } catch (Exception ex) {
            logFailure(ex);
        }
    }
}
~~~

Không nuốt **InterruptedException** rồi tiếp tục vòng lặp như chưa có gì xảy ra. Nếu cần hoàn tất một bước cleanup ngắn, hãy làm trong **finally** và giới hạn thời gian.

Với task đang gọi dịch vụ ngoài, phải cấu hình timeout cho client. Interrupt có thể không hủy được mọi lời gọi mạng; deadline ở client mới là hàng rào bổ sung để task thoát.

### 6.3. Không tạo thread tùy tiện trong request

Các pattern dễ gây rò rỉ:

- Mỗi request tự tạo một thread và không giữ tham chiếu để quản lý.
- Mỗi lần gọi endpoint lại tạo một ScheduledExecutorService mới.
- Dùng Timer nhưng không gọi cancel().
- Tạo thread trong static initializer và không có lifecycle stop.
- Đăng ký callback hoặc listener toàn cục giữ tham chiếu đến classloader của ứng dụng.

Hãy dùng executor có giới hạn, quản lý tập trung và gắn vòng đời với Context hoặc một dịch vụ bên ngoài Tomcat nếu công việc cần tồn tại độc lập với ứng dụng web.

### 6.4. Cleanup phải hữu hạn và có thể lặp lại an toàn

Các phương thức **destroy()** và **contextDestroyed()** nên:

- Ngừng nhận công việc mới.
- Yêu cầu task đang chạy hoàn tất hoặc hủy.
- Đóng client, connection, scheduler và resource do ứng dụng sở hữu.
- Chờ trong một thời hạn hữu hạn.
- Ghi log nếu task không kết thúc.
- Có thể được gọi trong trạng thái một phần khởi tạo mà không gây lỗi.

Không thực hiện truy vấn không giới hạn, chờ lock vô hạn hoặc gọi dịch vụ ngoài không timeout trong cleanup. Tránh giả định mọi tài nguyên đều đã được tạo thành công trước khi callback dừng được gọi.

## 7. Request đang chạy và Servlet asynchronous processing

### 7.1. Request đồng bộ

Với request đồng bộ, worker thread thường ở trong chuỗi Filter/Servlet cho đến khi response hoàn tất. Nếu servlet gọi database hoặc HTTP service mà không có timeout, thread có thể giữ lại lâu hơn thời gian drain.

Để shutdown có thể dự đoán:

- Đặt deadline cho toàn request.
- Dùng timeout riêng cho database và HTTP client.
- Không chờ Future vô hạn; dùng get(timeout, unit) nếu phù hợp.
- Giải phóng connection và lock trong finally hoặc try-with-resources.
- Hạn chế số request đồng thời để tránh shutdown phải đợi một lượng thread quá lớn.

### 7.2. AsyncContext

Async servlet tách thời gian xử lý request khỏi worker thread ban đầu, nhưng request vẫn còn tồn tại cho đến khi được complete, dispatch hoặc timeout.

Khi dùng async:

1. Gọi startAsync() chỉ khi chuỗi xử lý hỗ trợ async.
2. Đặt timeout phù hợp bằng AsyncContext.setTimeout(...).
3. Đăng ký AsyncListener để xử lý onTimeout, onError và onComplete.
4. Khi Context dừng, hủy tác vụ nền tương ứng và complete/dispatch request theo thiết kế.
5. Không để callback giữ tham chiếu đến Context đã bị unload.

Async request timeout không tự thay thế timeout của tác vụ nền. Cần liên kết việc hủy request với việc hủy hoặc bỏ kết quả của task khi client không còn chờ.

### 7.3. WebSocket và kết nối dài hạn

WebSocket, streaming response và long polling có thể tồn tại lâu hơn request HTTP thông thường. Khi drain node:

- Ngừng tạo session/kết nối mới.
- Thông báo cho client về thời điểm đóng nếu giao thức và ứng dụng hỗ trợ.
- Đóng session có kiểm soát và để client reconnect sang node khác.
- Giới hạn thời gian chờ trước khi force close.

Nếu ứng dụng cần giữ kết nối liên tục qua deploy, phải thiết kế reconnect và khôi phục trạng thái ở tầng ứng dụng.

## 8. Cấu hình shutdown ở từng môi trường

### 8.1. Tomcat độc lập

Với Tomcat standalone, cần xác định:

- Cổng shutdown có bật hay không.
- Lệnh stop được gửi bằng script, service manager hay tín hiệu hệ điều hành.
- Connector có nhận request mới trong thời gian drain không.
- Context có servlet hoặc task nền cần cleanup lâu không.
- JVM có shutdown hook hoặc non-daemon thread nào còn giữ tiến trình không.

Có thể kiểm tra trạng thái tiến trình và log trước/sau lệnh stop. Nếu lệnh stop trả về nhưng JVM vẫn còn, cần tìm thread hoặc hook đang giữ tiến trình thay vì lặp lệnh shutdown liên tục.

### 8.2. systemd trên Linux

Một service unit có thể khai báo cơ chế stop và thời hạn:

~~~ini
[Service]
Type=simple
User=tomcat
Group=tomcat
Environment=JAVA_HOME=/usr/lib/jvm/java-21
Environment=CATALINA_HOME=/opt/tomcat
Environment=CATALINA_BASE=/srv/tomcat/orders
ExecStart=/opt/tomcat/bin/catalina.sh run
TimeoutStopSec=90
KillSignal=SIGTERM
SendSIGKILL=yes
~~~

Ví dụ này chạy Tomcat ở foreground để systemd theo dõi trực tiếp tiến trình Java. Đường dẫn, tài khoản và phiên bản Java phải khớp môi trường thực tế. Nếu dùng kiểu service forking với startup/shutdown script, cần cấu hình PID file và cơ chế theo dõi tiến trình tương ứng.

**TimeoutStopSec** là giới hạn của systemd, không phải timeout của Servlet hay Context. Nếu hết hạn và **SendSIGKILL** được bật, tiến trình có thể bị kill dù cleanup chưa hoàn tất. Hãy đo thời gian stop và dành khoảng dự phòng.

### 8.3. Docker và Kubernetes

Trong container, shutdown có thể đi theo chuỗi:

~~~mermaid
sequenceDiagram
    participant LB as Load balancer
    participant K as Kubernetes
    participant C as Container
    participant T as Tomcat
    participant A as Application

    LB->>K: Node/pod không còn readiness
    K->>C: Chạy preStop hook
    K->>C: Gửi SIGTERM
    C->>T: Yêu cầu Tomcat dừng
    T->>A: Dừng Context và callback cleanup
    A-->>T: Đóng task và resource
    T-->>C: JVM thoát
    C-->>K: Process exit
    Note over K,C: Hết termination grace period thì runtime có thể gửi SIGKILL
~~~

Cần lưu ý:

- **preStop** hook tiêu thụ thời gian trong termination grace period.
- Readiness false giúp ngừng gửi traffic mới nhưng cần thêm drain connection ở ingress/service mesh nếu có.
- Entry point nên truyền tín hiệu đúng đến tiến trình Java; shell wrapper không exec hoặc không forward signal có thể làm Tomcat không nhận SIGTERM như mong đợi.
- **terminationGracePeriodSeconds** phải lớn hơn tổng thời gian drain và cleanup đã đo.
- Nếu tiến trình không thoát đúng hạn, runtime có thể gửi SIGKILL.

Không đặt grace period quá ngắn chỉ để pod thay nhanh. Cũng không đặt quá dài mà không giới hạn task, vì rollout và scale-down có thể bị kéo dài.

## 9. Điều tra Tomcat không chịu dừng

Khi shutdown vượt thời hạn, cần tìm thread nào còn sống và nó đang chờ điều gì.

### 9.1. Thu thập thread dump

Dùng JDK tools với đúng PID của Tomcat:

~~~bash
jcmd <PID> Thread.print -l
~~~

Hoặc:

~~~bash
jstack -l <PID>
~~~

Nên lấy nhiều thread dump cách nhau một khoảng thời gian trong lúc tiến trình đang bị giữ lại. Một dump đơn lẻ cho biết snapshot; nhiều dump giúp phân biệt thread đang tiến triển với thread bị kẹt lâu dài.

Các trạng thái thường gặp:

| Trạng thái | Ý nghĩa | Cách đọc |
|---|---|---|
| RUNNABLE | Đang chạy hoặc đang thực hiện I/O native tùy stack | Kiểm tra CPU và stack frame |
| BLOCKED | Chờ monitor lock | Tìm thread giữ lock và chuỗi lock |
| WAITING | Chờ vô thời hạn trên monitor/condition/future | Xác định điều kiện đánh thức |
| TIMED_WAITING | Chờ có thời hạn hoặc sleep | Kiểm tra timeout có hợp lý và có tiến triển không |

Không kết luận mọi thread WAITING đều bị treo. Worker pool có thể có thread nhàn rỗi chờ task bình thường. Hãy xem tên thread, stack trace, trạng thái qua nhiều lần dump và log cùng thời điểm.

### 9.2. Nhận diện thread thuộc ứng dụng

Tên thread có thể giúp nhận diện nguồn tạo:

- **http-nio-...-exec-...**: worker xử lý HTTP của Tomcat.
- Thread có prefix do ứng dụng đặt, ví dụ **orders-worker-...**.
- **pool-...-thread-...**: có thể đến từ executor mặc định của Java.
- Thread scheduler, Timer hoặc client library: cần đối chiếu stack trace và dependency.

Tên thread chỉ là manh mối. Đọc stack trace để xác định code đang chờ database, HTTP, lock, queue hay task khác.

### 9.3. Đối chiếu log và metric

Trong lúc shutdown, kiểm tra:

- Log Catalina và log ứng dụng quanh thời điểm nhận lệnh stop.
- Cảnh báo ứng dụng tạo thread nhưng không dừng thread khi Context bị unload.
- Số request đang hoạt động và thời gian xử lý.
- Thread pool busy/current count.
- Database connection đang active và thời gian chờ pool.
- CPU, heap, GC, socket và file descriptor.
- Trạng thái Context, Connector và MBean nếu JMX vẫn truy cập được.

Nếu Context đã dừng nhưng JVM vẫn sống, ưu tiên kiểm tra non-daemon thread, executor, shutdown hook và resource nằm ngoài vòng đời Context.

### 9.4. Phân loại nguyên nhân theo triệu chứng

| Triệu chứng | Nguyên nhân có thể | Hướng điều tra |
|---|---|---|
| Tomcat log đã bắt đầu stop nhưng JVM còn sống | Non-daemon thread hoặc shutdown hook còn hoạt động | Thread dump, tên thread, stack trace |
| Một Context reload bị treo | destroy() hoặc listener cleanup đang chờ | Log lifecycle, thread dump, resource cleanup |
| Thread HTTP chờ rất lâu | Database/HTTP call không timeout | Stack trace, downstream latency và client timeout |
| Thread BLOCKED kéo dài | Deadlock hoặc lock contention | Thread dump nhiều lần, deadlock report |
| Executor còn thread sau Context stop | Executor không được shutdown hoặc task bỏ qua interrupt | Kiểm tra owner, shutdown hook của ứng dụng và task code |
| Cảnh báo memory leak sau reload | ThreadLocal, static reference, timer hoặc driver giữ classloader | Tìm thread/resource giữ tham chiếu đến webapp |
| Pod bị SIGKILL | Grace period nhỏ hơn thời gian cleanup | Đối chiếu event, preStop, SIGTERM và thời gian stop thực tế |
| Service bị timeout dù Tomcat đã ngừng nhận request | Cleanup hoặc JVM exit bị giữ lại | Phân biệt drain, Context stop và process stop |

### 9.5. Khi nào mới dùng force kill?

Chỉ cân nhắc force kill khi:

- Đã xác định PID chính xác.
- Đã thử graceful stop và ghi nhận trạng thái.
- Đã thu thập thread dump/log cần thiết nếu điều kiện cho phép.
- Tiến trình gây ảnh hưởng đến máy chủ hoặc không còn khả năng phục hồi.
- Có kế hoạch kiểm tra dữ liệu và khởi động lại sau đó.

Force kill bỏ qua cleanup. Sau khi khởi động lại, kiểm tra log recovery, trạng thái dữ liệu, transaction chưa hoàn tất, session và các tác vụ cần chạy lại.

## 10. Quy trình shutdown production

Một quy trình chuẩn có thể được áp dụng cho từng node:

### Trước khi dừng

1. Xác định instance, PID, CATALINA_HOME, CATALINA_BASE và node đích.
2. Kiểm tra request đang chạy, thread pool, queue và downstream.
3. Đưa node ra khỏi load balancer hoặc readiness pool.
4. Bật connection draining và ngừng nhận công việc nền mới.
5. Xác nhận backup hoặc cơ chế phục hồi phù hợp với loại dữ liệu đang xử lý.

### Trong khi dừng

1. Gửi yêu cầu graceful stop bằng cơ chế quản lý đã chọn.
2. Theo dõi log lifecycle của Server, Context và ứng dụng.
3. Theo dõi active request, executor, database connection và thời gian cleanup.
4. Nếu vượt ngưỡng, thu thập thread dump và xác định task giữ tiến trình.
5. Chỉ dùng force kill theo quy trình sự cố đã định.

### Sau khi dừng

1. Xác minh PID đã thoát và cổng không còn lắng nghe.
2. Xác minh service manager/container runtime ghi nhận process exit bình thường.
3. Kiểm tra log shutdown và cảnh báo resource/thread leak.
4. Khi khởi động lại, kiểm tra Context readiness, health endpoint và kết nối downstream.
5. Đưa node trở lại load balancer sau khi đã sẵn sàng.
6. Ghi nhận thời gian shutdown thực tế và điều chỉnh timeout nếu số liệu cho thấy ngân sách chưa phù hợp.

Với nhiều node, thực hiện rolling shutdown/restart từng node và giữ đủ capacity cho phần còn lại của cụm. Không dừng đồng thời tất cả node nếu hệ thống cần tiếp tục phục vụ.

## 11. Bài lab: mô phỏng task không chịu kết thúc

Mục tiêu là quan sát sự khác nhau giữa một task hợp tác với interrupt và một task bỏ qua yêu cầu dừng.

### Bước 1: Tạo ứng dụng thử nghiệm

Tạo một web application có ServletContextListener quản lý một executor. Khi Context start, executor chạy một worker có tên rõ ràng. Worker chờ theo chu kỳ và kiểm tra interrupt.

### Bước 2: Kiểm tra graceful cleanup

1. Khởi động Tomcat và deploy ứng dụng.
2. Gọi endpoint để xác nhận ứng dụng hoạt động.
3. Gửi lệnh stop Tomcat.
4. Quan sát contextDestroyed() gọi shutdown().
5. Xác minh worker hoàn tất và JVM thoát trong thời hạn đã định.

### Bước 3: Tạo task chờ downstream

Trong môi trường lab, tạo một task chờ HTTP endpoint thử nghiệm với read timeout dài. Dừng Tomcat trong lúc task đang chờ.

- Thu thập thread dump.
- Xác định stack trace đang chờ I/O.
- Rút ngắn client timeout hoặc bổ sung cancellation.
- Thử lại và so sánh thời gian dừng.

### Bước 4: Mô phỏng task bỏ qua interrupt

Tạo một task kiểm tra cờ interrupt không đúng cách trong môi trường cô lập. Dùng thread dump để quan sát task vẫn sống sau shutdownNow().

Sau thử nghiệm, kết thúc tiến trình lab theo cách có kiểm soát và sửa task để hợp tác với interrupt. Không đưa task lỗi này vào production.

### Bước 5: Đo ngân sách

Ghi lại thời gian từng giai đoạn:

| Giai đoạn | Thời gian đo |
|---|---:|
| Drain traffic | Ghi số đo thực tế |
| Request hoàn tất | Ghi số đo thực tế |
| Context cleanup | Ghi số đo thực tế |
| Executor shutdown | Ghi số đo thực tế |
| JVM exit | Ghi số đo thực tế |

Dùng số liệu để đặt timeout ở ứng dụng, service manager và orchestrator. Kiểm tra lại dưới tải và khi downstream chậm.

## 12. Những nguyên tắc cần nhớ

- Lệnh shutdown chỉ khởi động quá trình dừng; nó không bảo đảm mọi task sẽ tự kết thúc.
- Graceful shutdown cần bắt đầu từ ingress/load balancer để ngừng nhận công việc mới.
- Request, AsyncContext, JDBC, HTTP client và background task cần deadline hoặc cơ chế cancellation riêng.
- shutdownNow() và interrupt là yêu cầu hợp tác; chúng không cưỡng bức giết thread.
- destroy() và contextDestroyed() phải có thời gian chờ hữu hạn và cleanup an toàn.
- Timeout của Tomcat, Context, systemd và Kubernetes thuộc các lớp khác nhau; phải thiết kế theo một ngân sách chung.
- Thread dump nhiều lần là bằng chứng quan trọng để tìm task giữ JVM.
- Chỉ force kill khi đã xác định PID và hiểu hậu quả đối với dữ liệu, request và resource.

Sau bài học, người học cần có thể mô tả chuỗi shutdown của Tomcat, tính ngân sách dừng từ request đến JVM, thiết kế executor và task có thể hủy, phân biệt timeout của ứng dụng với timeout của nền tảng, và điều tra một tiến trình không thoát bằng log, metric và thread dump.

