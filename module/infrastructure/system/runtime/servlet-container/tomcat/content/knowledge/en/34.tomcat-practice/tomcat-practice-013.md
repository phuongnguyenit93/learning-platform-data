# Tái hiện lỗi classloader và rò rỉ sau redeploy

Một ứng dụng Tomcat có thể chạy ổn định trong thời gian dài nhưng tăng bộ nhớ sau mỗi lần redeploy. Một nguyên nhân thường gặp là tài nguyên do ứng dụng tạo ra vẫn tồn tại sau khi context dừng: thread nền chưa kết thúc, ThreadLocal chưa được xóa, hoặc một registry dùng chung vẫn giữ đối tượng của ứng dụng cũ. Các tham chiếu đó có thể giữ toàn bộ WebappClassLoader của lần triển khai trước.

Bài thực hành này tạo một lỗi có chủ đích, quan sát classloader cũ sau undeploy, phân biệt lỗi trùng lớp với rò rỉ classloader, rồi sửa vòng đời tài nguyên để redeploy nhiều lần mà không tích lũy thread và classloader cũ.

## Mục tiêu

Sau bài học, bạn có thể:

- Giải thích vì sao cùng tên lớp nhưng được nạp bởi hai classloader khác nhau lại là hai kiểu lớp khác nhau.
- Tạo thread giữ tham chiếu đến WebappClassLoader để tái hiện rò rỉ sau undeploy.
- Nhận diện dấu hiệu trong log Tomcat, classloader statistics và heap dump.
- Tìm đường tham chiếu từ GC Root đến classloader cũ.
- Dừng executor, xóa ThreadLocal và giải phóng registry đúng thời điểm trong vòng đời ứng dụng.
- Kiểm chứng kết quả bằng nhiều lần deploy và undeploy liên tiếp.

## 1. Hiểu classloader trong Tomcat

Tomcat tạo classloader riêng cho từng web application. Cấu trúc thường gặp:

~~~text
Bootstrap ClassLoader
        |
Platform ClassLoader (JDK 9+)
        |
System ClassLoader
        |
Common ClassLoader
        |
        +---------------------------+
        |                           |
WebappClassLoader A           WebappClassLoader B
        |                           |
WEB-INF/classes              WEB-INF/classes
WEB-INF/lib/*.jar            WEB-INF/lib/*.jar
~~~

Common ClassLoader cung cấp thư viện dùng chung cho Tomcat và các ứng dụng. Mỗi web application có WebappClassLoader riêng để cô lập lớp và thư viện trong WAR. Cấu hình Tomcat có thể bổ sung Shared hoặc Server ClassLoader, nhưng nguyên tắc mỗi ứng dụng có classloader riêng vẫn là điểm cần nhớ.

Trên JDK 8, vị trí Platform ClassLoader trong sơ đồ tương ứng với Extension ClassLoader.

Theo mặc định, WebappClassLoader thường ưu tiên tìm lớp ứng dụng trong web application trước rồi mới hỏi parent; một số nhóm lớp của nền tảng và API container tuân theo quy tắc bảo vệ riêng. Thuộc tính delegate có thể thay đổi thứ tự delegation. Khi điều tra một lớp cụ thể, hãy kiểm tra cả vị trí JAR và classloader thực sự đã định nghĩa lớp đó.

**Danh tính của một lớp Java gồm tên nhị phân và classloader định nghĩa lớp.** Nếu hai WebappClassLoader cùng nạp lớp **com.example.dto.Customer**, JVM xem đó là hai kiểu khác nhau dù tên gói và tên lớp giống hệt nhau. Điều này có thể gây lỗi dạng:

~~~text
ClassCastException: com.example.dto.Customer cannot be cast to
com.example.dto.Customer
~~~

Trên JDK mới, thông báo đầy đủ thường hiển thị hai classloader khác nhau ở phần mô tả. Lỗi có thể xuất hiện khi một thư viện dùng chung giữ hoặc trả về đối tượng được tạo bởi lần triển khai cũ, trong khi mã mới ép kiểu đối tượng đó sang lớp cùng tên do WebappClassLoader mới định nghĩa.

Khi redeploy, Tomcat dừng context cũ và tạo môi trường classloading mới cho context được triển khai lại. Các lớp của lần triển khai cũ chỉ được thu hồi khi classloader cũ và mọi đối tượng do nó định nghĩa không còn đường tham chiếu mạnh từ các GC Root. Việc dừng context tự nó không bảo đảm điều đó.

### Rò rỉ classloader khác gì rò rỉ bộ nhớ thông thường?

Một classloader cũ bị giữ lại có thể giữ theo:

- Các đối tượng được tạo từ lớp của ứng dụng cũ.
- Các lớp đã nạp và metadata tương ứng trong Metaspace.
- Thread, Runnable, proxy, listener, cache hoặc registry tham chiếu đến lớp và đối tượng của ứng dụng.
- Tài nguyên ngoài heap như socket, file handle, timer hoặc kết nối nếu ứng dụng không đóng chúng.

Heap chứa các đối tượng Java. Metaspace lưu metadata của lớp trong vùng nhớ native của JVM. Nếu classloader cũ không thể được thu hồi, metadata lớp của nó cũng không thể được giải phóng. Vì vậy, số lớp đang nạp và mức dùng Metaspace có thể tăng sau nhiều lần redeploy. Tuy nhiên, Metaspace tăng chưa đủ để kết luận có classloader leak; cần tìm đường tham chiếu giữ loader.

Một vòng tham chiếu chỉ nằm bên trong chính classloader không nhất thiết gây rò rỉ. Ví dụ, static field của một lớp ứng dụng tham chiếu đến một đối tượng khác cũng thuộc cùng ứng dụng thường vẫn được thu hồi cùng classloader nếu không có tham chiếu từ bên ngoài. Vấn đề xuất hiện khi một đối tượng còn sống bên ngoài vòng đời ứng dụng giữ lớp, instance hoặc classloader của ứng dụng.

## 2. Chuẩn bị môi trường thực hành

Dùng một Tomcat cài riêng trong môi trường thử nghiệm và một JDK có công cụ jcmd. Không chạy bài tái hiện cố ý rò rỉ trên production.

Ví dụ dưới đây dùng Tomcat 10.1 trở lên và Jakarta Servlet 6.0. Nếu dùng Tomcat 9, thay package jakarta.servlet.* bằng javax.servlet.* và dùng Servlet API tương ứng với phiên bản Tomcat đó.

Cấu trúc mã nguồn tối thiểu:

~~~text
classloader-lab/
  pom.xml
  src/
    main/
      java/
        lab/
          LeakyLifecycleListener.java
      webapp/
        WEB-INF/
          web.xml
~~~

Khai báo Servlet API là dependency do Tomcat cung cấp, không đóng gói API này vào WAR:

~~~xml
<dependency>
    <groupId>jakarta.servlet</groupId>
    <artifactId>jakarta.servlet-api</artifactId>
    <version>6.0.0</version>
    <scope>provided</scope>
</dependency>
~~~

Có thể dùng Maven WAR Plugin theo cấu hình dự án hiện tại. Phần quan trọng của lab là listener được nạp bởi WebappClassLoader và được gọi khi context khởi động hoặc dừng.

## 3. Tái hiện thread giữ WebappClassLoader

Tạo listener sau. Đoạn mã cố ý tạo một thread nền nhưng không dừng thread khi context bị undeploy.

~~~java
package lab;

import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;

public final class LeakyLifecycleListener
        implements ServletContextListener {

    private Thread worker;

    @Override
    public void contextInitialized(ServletContextEvent event) {
        ClassLoader appLoader = getClass().getClassLoader();
        String contextPath = event.getServletContext().getContextPath();

        worker = new Thread(new Runnable() {
            @Override
            public void run() {
                while (!Thread.currentThread().isInterrupted()) {
                    try {
                        Thread.sleep(1000L);
                    } catch (InterruptedException ex) {
                        Thread.currentThread().interrupt();
                    }
                }
            }
        }, "lab-leak-" + contextPath);

        worker.setDaemon(true);

        // Cố ý giữ classloader của web application trong thread.
        worker.setContextClassLoader(appLoader);
        worker.start();

        System.out.println(
            "LAB_START context=" + contextPath
            + " loader=" + appLoader
            + " loaderId=" + System.identityHashCode(appLoader)
            + " thread=" + worker.getName()
        );
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        System.out.println(
            "LAB_STOP context="
            + event.getServletContext().getContextPath()
            + " - thread is intentionally left running"
        );

        // LỖI CỐ Ý: không interrupt và không chờ worker kết thúc.
    }
}
~~~

Đăng ký listener trong **WEB-INF/web.xml**:

~~~xml
<listener>
    <listener-class>lab.LeakyLifecycleListener</listener-class>
</listener>
~~~

Thread đang chạy có tham chiếu đến Runnable do ứng dụng định nghĩa. Thread cũng có Context ClassLoader được đặt trực tiếp thành WebappClassLoader. Một thread còn sống có thể được JVM giữ từ các GC Root; trường contextClassLoader và Runnable của nó tạo đường tham chiếu đến classloader của ứng dụng cũ.

Đặt thread ở chế độ daemon không giải quyết được vấn đề. Daemon thread không ngăn JVM tắt, nhưng vẫn có thể sống qua thời điểm undeploy và giữ classloader cũ.

### Các bước tái hiện

1. Build WAR và triển khai vào Tomcat với context path, ví dụ **/classloader-lab**.
2. Đọc log, ghi lại dòng **LAB_START**, loader identity và tên thread.
3. Dùng Tomcat Manager undeploy context hoặc thao tác deploy/undeploy tương đương trong môi trường lab.
4. Đọc log để xác nhận **contextDestroyed** đã chạy.
5. Triển khai lại cùng WAR. Ghi lại loader identity mới và tên thread mới.
6. Lặp lại chu kỳ undeploy/deploy vài lần.

Tomcat thường ghi cảnh báo tương tự khi phát hiện thread do web application khởi tạo vẫn còn chạy sau khi context dừng:

~~~text
The web application [...] appears to have started a thread named
[...] but has failed to stop it. This is very likely to create a memory leak.
~~~

Câu chữ và mức độ phát hiện có thể khác theo phiên bản Tomcat. Cảnh báo là bằng chứng cần điều tra, nhưng không tự cho biết toàn bộ đường tham chiếu đang giữ classloader. Nếu lặp lại lab, bạn có thể thấy nhiều thread có cùng tiền tố tên và nhiều WebappClassLoader cũ cùng tồn tại.

Không kết luận chỉ từ một lần kiểm tra ngay sau undeploy. Một số đối tượng cần thời gian mới trở nên không còn tham chiếu; GC cũng không chạy theo thời điểm cố định. Hãy quan sát xu hướng qua nhiều chu kỳ và dùng heap dump khi cần tìm nguyên nhân.

## 4. Tái hiện lỗi cùng tên lớp nhưng khác classloader

Rò rỉ classloader và lỗi trùng lớp có liên quan nhưng là hai hiện tượng khác nhau:

- **Classloader leak:** classloader cũ vẫn được giữ sống sau khi ứng dụng đã undeploy.
- **Class identity conflict:** cùng tên lớp được định nghĩa bởi hai classloader khác nhau, khiến việc ép kiểu hoặc trao đổi đối tượng thất bại.

Một tình huống thường gặp là một JAR API được đặt đồng thời trong thư viện dùng chung của Tomcat và trong **WEB-INF/lib**. Thư viện dùng chung có thể tạo hoặc trả về đối tượng dùng kiểu do Common ClassLoader định nghĩa, trong khi mã web application lại nạp bản sao của kiểu đó từ WebappClassLoader.

Đoạn kiểm tra sau minh họa cách so sánh hai định nghĩa lớp. Kết quả chỉ khác nhau khi hai loader thực sự định nghĩa riêng lớp đó; nếu một loader ủy quyền và cả hai cùng nhận lớp từ parent thì kết quả có thể giống nhau.

~~~java
Class<?> fromLoaderA =
    Class.forName("com.example.dto.Customer", true, loaderA);

Class<?> fromLoaderB =
    Class.forName("com.example.dto.Customer", true, loaderB);

System.out.println(fromLoaderA == fromLoaderB);
System.out.println(fromLoaderA.getClassLoader());
System.out.println(fromLoaderB.getClassLoader());
~~~

Nếu hai classloader định nghĩa hai bản sao, phép so sánh trả về **false**. Một instance của bản thứ nhất không thể được ép kiểu thành bản thứ hai.

### Cách sửa

- Chọn một nơi duy nhất để định nghĩa API hoặc DTO được chia sẻ giữa các thành phần.
- Nếu thư viện dùng chung của Tomcat cần API đó, loại bản sao tương ứng khỏi **WEB-INF/lib** để các bên dùng cùng định nghĩa từ parent loader.
- Nếu các web application không cần chia sẻ đối tượng, đóng gói thư viện riêng trong từng WAR và không truyền instance qua ranh giới classloader.
- Không giữ instance, Class, Method, proxy hoặc callback của ứng dụng trong static cache của thư viện dùng chung sau khi context dừng.
- Xóa dữ liệu của ứng dụng cũ khỏi registry và cache khi kết thúc vòng đời context.

Đừng chỉ dựa vào tên lớp khi điều tra lỗi. Hãy ghi nhận classloader của đối tượng và classloader của kiểu đích. Hai tên lớp giống nhau không chứng minh hai kiểu có cùng danh tính.

## 5. Tìm tham chiếu giữ classloader cũ

Bắt đầu bằng log Tomcat và số liệu JVM. Với HotSpot JVM, xác định PID của Tomcat rồi chạy:

~~~bash
jcmd -l
jcmd <PID> VM.classloader_stats
jcmd <PID> GC.class_histogram
~~~

**VM.classloader_stats** giúp xem thống kê classloader và số lớp được nạp theo loader. **GC.class_histogram** cho biết phân bố instance theo lớp tại thời điểm lấy thống kê. Các lệnh và trường hiển thị phụ thuộc JDK; chạy **jcmd <PID> help** nếu JVM không hỗ trợ một lệnh cụ thể.

Nếu cần phân tích đường tham chiếu, tạo heap dump trong môi trường lab:

~~~bash
jcmd <PID> GC.heap_dump /tmp/tomcat-classloader-lab.hprof
~~~

Heap dump có thể gây pause, tiêu tốn dung lượng đĩa và ảnh hưởng đáng kể đến tiến trình. Chỉ thực hiện khi đã chuẩn bị đủ dung lượng và chấp nhận tác động trong môi trường thử nghiệm.

Mở heap dump bằng Eclipse Memory Analyzer Tool (MAT), tìm các instance **org.apache.catalina.loader.ParallelWebappClassLoader** hoặc lớp cơ sở WebappClassLoader tương ứng với phiên bản Tomcat. Chọn **Path to GC Roots** để xác định đối tượng nào giữ loader sống. Các đường tham chiếu thường gặp:

| Đường tham chiếu trong heap | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Thread → contextClassLoader → WebappClassLoader | Thread nền chưa dừng | Dừng executor hoặc thread trong contextDestroyed |
| Thread → target/Runnable → lớp ứng dụng | Tác vụ nền vẫn chạy hoặc thread bị giữ | Kết thúc tác vụ và giải phóng tham chiếu |
| Thread → ThreadLocalMap → Entry.value → đối tượng ứng dụng | ThreadLocal trên thread sống lâu chưa được xóa | Gọi remove trong finally |
| Common-loaded singleton → cache → đối tượng ứng dụng | Thư viện dùng chung giữ instance của WAR | Xóa cache khi context dừng |
| DriverManager → JDBC Driver → lớp ứng dụng | Driver do web application đăng ký chưa được deregister | Đóng pool và deregister driver thuộc ứng dụng |
| MBeanServer → MBean hoặc listener → lớp ứng dụng | MBean/listener chưa unregister | Hủy đăng ký trong vòng đời dừng |
| Runtime → shutdown hook → lớp ứng dụng | Shutdown hook còn đăng ký | Gỡ hook đã đăng ký khi context dừng |

Với Metaspace, có thể xem thống kê native memory nếu JVM được khởi động cùng Native Memory Tracking:

~~~bash
jcmd <PID> VM.native_memory summary
~~~

Lệnh này yêu cầu bật Native Memory Tracking từ lúc khởi động JVM, ví dụ bằng tùy chọn **-XX:NativeMemoryTracking=summary**. Nó hữu ích để xem xu hướng vùng nhớ native, nhưng không thay thế heap dump khi cần tìm đối tượng đang giữ classloader.

Có thể theo dõi thêm các thuộc tính JMX của **java.lang:type=ClassLoading**, gồm số lớp đang được nạp, tổng số lớp đã nạp và số lớp đã unload. Phân biệt số lớp đang sống với bộ đếm tích lũy. Chỉ số tổng số lớp đã nạp không giảm sau GC vì đó là bộ đếm lịch sử; hãy xem số lớp hiện đang được nạp và số lớp đã unload theo thời gian. Không dùng một chỉ số đơn lẻ để kết luận leak.

## 6. Các nguồn giữ classloader thường gặp

### Thread và executor

Ứng dụng tự tạo thread nhưng không dừng khi context kết thúc là nguyên nhân dễ tái hiện nhất. Các thread được tạo bởi Timer, ScheduledExecutorService, ExecutorService hoặc thư viện chạy nền cũng cần được quản lý.

Thread có thể giữ classloader qua Context ClassLoader, Runnable, Callable, thread-local value hoặc stack frame của tác vụ đang chạy. Thread daemon không thay thế việc dừng thread. Interrupt cũng chỉ là yêu cầu hợp tác; tác vụ phải xử lý InterruptedException và thoát đúng cách.

### ThreadLocal

ThreadLocal thường được dùng để giữ request context, user context hoặc dữ liệu tracing. Thread của Tomcat có thể được tái sử dụng cho nhiều request. Nếu ứng dụng đặt dữ liệu vào ThreadLocal nhưng không xóa, giá trị cũ có thể tồn tại trên thread lâu hơn request.

ThreadLocalMap dùng weak reference cho key, nhưng value vẫn là tham chiếu mạnh. Khi key bị thu hồi, entry cũ có thể còn giữ value cho đến khi map dọn entry đó. Nếu value chứa lớp do WebappClassLoader định nghĩa, classloader có thể bị giữ lại.

Dùng try/finally để bảo đảm xóa giá trị:

~~~java
package lab;

import java.io.IOException;

import jakarta.servlet.Filter;
import jakarta.servlet.FilterChain;
import jakarta.servlet.FilterConfig;
import jakarta.servlet.ServletException;
import jakarta.servlet.ServletRequest;
import jakarta.servlet.ServletResponse;

public final class RequestContextFilter implements Filter {

    private static final ThreadLocal<RequestContext> CURRENT =
        new ThreadLocal<>();

    private static final class RequestContext {
        private final String remoteAddress;

        private RequestContext(String remoteAddress) {
            this.remoteAddress = remoteAddress;
        }
    }

    @Override
    public void init(FilterConfig config) {
    }

    @Override
    public void doFilter(ServletRequest request, ServletResponse response,
                         FilterChain chain)
            throws IOException, ServletException {
        try {
            CURRENT.set(new RequestContext(request.getRemoteAddr()));
            chain.doFilter(request, response);
        } finally {
            CURRENT.remove();
        }
    }

    @Override
    public void destroy() {
    }
}
~~~

Trong ví dụ này, RequestContext là lớp do WebappClassLoader định nghĩa. Nếu value còn nằm trong ThreadLocalMap của thread Tomcat sau khi request kết thúc, value có thể giữ classloader cũ. Luôn đặt remove trong finally để cả đường thành công lẫn đường ném exception đều dọn dữ liệu.

### JDBC Driver và connection pool

Driver được đăng ký toàn cục qua DriverManager có thể giữ classloader đã nạp driver. Nếu ứng dụng tự đóng gói JDBC driver, hãy đóng connection pool và các kết nối do ứng dụng sở hữu, sau đó deregister những driver do chính ứng dụng đăng ký.

Ví dụ minh họa trong context listener:

~~~java
ClassLoader appLoader = getClass().getClassLoader();
Enumeration<Driver> drivers = DriverManager.getDrivers();

while (drivers.hasMoreElements()) {
    Driver driver = drivers.nextElement();

    if (driver.getClass().getClassLoader() == appLoader) {
        DriverManager.deregisterDriver(driver);
    }
}
~~~

Đoạn mã trên chỉ minh họa cách lọc driver được định nghĩa bởi classloader của ứng dụng. Hãy gọi nó trong quá trình dừng context, xử lý SQLException phù hợp và đóng pool trước khi deregister. Không deregister driver do Tomcat hoặc thành phần dùng chung quản lý.

### Registry, MBean và cache dùng chung

Một thư viện đặt trong Common ClassLoader có thể sống lâu hơn web application. Nếu singleton của thư viện giữ một listener, callback, Class, proxy hoặc instance từ WAR, classloader của WAR sẽ tiếp tục được giữ.

Khi đăng ký MBean, listener, JDBC driver hoặc callback với một thành phần dùng chung, hãy ghi lại thông tin đăng ký để có thể hủy đúng đối tượng trong contextDestroyed. Cache cần có API remove/clear theo application hoặc context. Không xóa toàn bộ cache dùng chung nếu các ứng dụng khác vẫn đang sử dụng nó.

### Timer và shutdown hook

Timer tạo thread riêng. Hãy gọi cancel và purge khi ứng dụng kết thúc. Shutdown hook đăng ký với Runtime tồn tại đến khi JVM tắt; hook tham chiếu đến lớp ứng dụng có thể giữ classloader suốt thời gian Tomcat còn chạy. Nếu buộc phải đăng ký hook, lưu đúng instance Thread và gỡ hook khi context dừng, đồng thời xử lý trường hợp JVM đã bắt đầu shutdown.

## 7. Sửa lab bằng quản lý vòng đời executor

Thay listener lỗi bằng listener quản lý executor. Ví dụ sau tạo một scheduler cho ứng dụng và yêu cầu dừng nó khi context kết thúc.

~~~java
package lab;

import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;

import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.TimeUnit;

public final class ManagedLifecycleListener
        implements ServletContextListener {

    private ScheduledExecutorService scheduler;

    @Override
    public void contextInitialized(ServletContextEvent event) {
        ThreadFactory factory = new ThreadFactory() {
            @Override
            public Thread newThread(Runnable task) {
                Thread thread = new Thread(task, "lab-managed-worker");
                thread.setDaemon(true);
                return thread;
            }
        };

        scheduler = Executors.newSingleThreadScheduledExecutor(factory);

        scheduler.scheduleWithFixedDelay(new Runnable() {
            @Override
            public void run() {
                try {
                    // Thay bằng công việc định kỳ của ứng dụng.
                    Thread.sleep(250L);
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                }
            }
        }, 0L, 1L, TimeUnit.SECONDS);
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        if (scheduler == null) {
            return;
        }

        scheduler.shutdownNow();

        try {
            if (!scheduler.awaitTermination(5L, TimeUnit.SECONDS)) {
                System.err.println(
                    "Managed worker did not terminate within timeout"
                );
            }
        } catch (InterruptedException ex) {
            scheduler.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }
}
~~~

Trong ứng dụng thật, thay phần sleep bằng công việc có thể dừng hợp tác. Nếu tác vụ đang chờ I/O, đóng tài nguyên hoặc dùng timeout để nó có thể thoát. Nếu tác vụ bỏ qua interrupt hoặc bị kẹt trong lời gọi không thể hủy, shutdownNow không bảo đảm thread đã kết thúc. Khi đó cần xử lý nguyên nhân khiến tác vụ không dừng và ghi log đủ thông tin để điều tra.

ThreadFactory trong ví dụ không cố chuyển Context ClassLoader sang một loader khác. Thread được tạo để phục vụ riêng ứng dụng, vì vậy điều quan trọng là kết thúc thread khi ứng dụng dừng. Chỉ đổi Context ClassLoader không giải phóng Runnable, stack frame hoặc các đối tượng ứng dụng mà thread còn tham chiếu.

Áp dụng cùng nguyên tắc cho mọi tài nguyên có vòng đời dài hơn một request:

- Lưu tham chiếu đến executor, scheduler, Timer, listener và hook mà ứng dụng tạo.
- Dừng nhận tác vụ mới khi context bắt đầu dừng.
- Hủy hoặc hoàn tất tác vụ đang chạy, đóng kết nối và tài nguyên ngoài.
- Xóa ThreadLocal trong finally ở mỗi request hoặc tác vụ.
- Xóa đăng ký trong registry dùng chung và đóng pool thuộc ứng dụng.
- Chờ thread kết thúc trong một khoảng thời gian hữu hạn, rồi ghi log nếu vẫn còn thread sống.

## 8. Kiểm chứng sau khi sửa

Build WAR đã sửa và triển khai lại vào Tomcat lab. Thực hiện nhiều chu kỳ deploy/undeploy liên tiếp, giữ lại log và số liệu ở từng chu kỳ.

Một lần kiểm chứng tốt cần có các dấu hiệu sau:

1. Mỗi lần deploy tạo classloader mới, có thể nhận diện qua log identity.
2. Khi undeploy, listener dừng scheduler và các thread do ứng dụng tạo kết thúc trong thời gian chờ.
3. Tomcat không còn cảnh báo thread nền của lab bị bỏ lại sau khi context dừng.
4. Sau GC và khi không còn tham chiếu hợp lệ, heap dump không còn đường GC Root giữ WebappClassLoader của các lần triển khai cũ.
5. Số classloader cũ và mức dùng Metaspace không tăng đều theo mỗi chu kỳ redeploy.

Không yêu cầu số lớp đang nạp phải trở về đúng con số ban đầu ngay lập tức. Tomcat, JVM và các thư viện dùng chung có thể nạp thêm lớp theo hoạt động bình thường. Điều cần xác nhận là classloader của ứng dụng cũ không còn bị giữ bởi thread hoặc registry sau khi mọi tài nguyên của ứng dụng đã dừng.

Nếu vẫn thấy loader cũ trong heap dump, đừng thêm lệnh gọi System.gc hoặc tăng heap ngay lập tức. Mở **Path to GC Roots**, lần theo tham chiếu mạnh đầu tiên nằm ngoài WebappClassLoader, rồi sửa thành phần sở hữu tham chiếu đó. Tăng heap chỉ kéo dài thời gian trước khi triệu chứng xuất hiện nếu nguyên nhân giữ loader vẫn còn.

## 9. Quy trình điều tra khi gặp lỗi ở môi trường thật

Khi người dùng báo lỗi sau deploy hoặc hệ thống tăng Metaspace theo từng lần release, thực hiện theo thứ tự:

1. Ghi nhận phiên bản Tomcat, JDK, cách deploy và số lần reload/undeploy đã diễn ra.
2. Đọc log quanh thời điểm context dừng, chú ý cảnh báo thread, JDBC driver, ThreadLocal và tài nguyên chưa được đóng.
3. So sánh classloader statistics trước và sau một chu kỳ deploy trong điều kiện tải tương đương.
4. Nếu xu hướng bất thường còn tồn tại, lấy heap dump trong cửa sổ bảo trì phù hợp và phân tích đường GC Root.
5. Xác định thành phần tạo tham chiếu mạnh: thread, executor, ThreadLocal, registry, driver, MBean hoặc cache.
6. Sửa nơi sở hữu tài nguyên, bổ sung cleanup đúng vòng đời và triển khai lại.
7. Lặp lại kiểm chứng qua nhiều chu kỳ, đồng thời theo dõi request, thread count, heap và Metaspace.

Tomcat có một số cơ chế phát hiện và dọn dẹp best-effort khi web application dừng. Những cơ chế này giúp phát hiện lỗi và xử lý một số trường hợp phổ biến, nhưng không thể bảo đảm dừng an toàn mọi thread hoặc hiểu cách giải phóng mọi registry do thư viện bên thứ ba tạo ra. Ứng dụng vẫn phải chịu trách nhiệm quản lý tài nguyên mà nó khởi tạo.

Không dùng Thread.stop để ép thread kết thúc. Không dựa vào việc Tomcat tự sửa mọi ThreadLocal hoặc deregister mọi tài nguyên. Cũng không dùng việc tăng heap, tăng Metaspace hay gọi System.gc làm cách sửa gốc. Hãy tìm và loại bỏ tham chiếu giữ classloader cũ.

## 10. Bài tập thực hành

**Bài 1 — Xác định class identity**

Đặt cùng một JAR chứa DTO vào hai web application khác nhau. Ghi lại classloader của DTO ở mỗi ứng dụng. Giải thích vì sao hai instance không thể trao đổi trực tiếp qua một API yêu cầu kiểu DTO được định nghĩa bởi loader còn lại.

**Bài 2 — Tái hiện ThreadLocal leak**

Tạo một Filter đặt một đối tượng do ứng dụng định nghĩa vào ThreadLocal nhưng không gọi remove. Gửi nhiều request, undeploy ứng dụng và phân tích heap dump. Sau đó thêm finally/remove và so sánh đường GC Root.

**Bài 3 — Tái hiện registry leak**

Tạo một registry dùng chung hoặc mô phỏng bằng một singleton được nạp từ parent loader. Đăng ký callback do web application định nghĩa, undeploy mà không hủy đăng ký, rồi kiểm tra heap dump. Bổ sung API unregister và xác minh classloader cũ được giải phóng.

**Bài 4 — Lập báo cáo kiểm chứng**

Thực hiện ít nhất năm chu kỳ deploy/undeploy cho bản lỗi và bản đã sửa. Ghi lại số thread lab còn sống, số WebappClassLoader quan sát được, số lớp đang nạp và mức dùng Metaspace. Giải thích giới hạn của từng chỉ số và kết luận dựa trên đường tham chiếu trong heap dump.

## 11. Câu hỏi tự kiểm tra

1. Vì sao hai lớp có cùng fully qualified name vẫn có thể gây ClassCastException?
2. Một thread còn sống giữ WebappClassLoader qua những tham chiếu nào?
3. Vì sao daemon thread vẫn có thể gây classloader leak?
4. Vì sao ThreadLocalMap có weak key nhưng value vẫn có thể giữ classloader?
5. Khi nào static cache thực sự giữ được classloader của web application?
6. Tại sao số lớp đã nạp tích lũy không phải chỉ số phù hợp để xác nhận lớp cũ đã unload?
7. Heap dump và Path to GC Roots giúp trả lời câu hỏi nào mà log Tomcat không trả lời được?
8. Vì sao shutdownNow cần đi cùng xử lý interrupt và kiểm tra awaitTermination?
9. Tài nguyên nào cần được đóng hoặc deregister trong contextDestroyed?
10. Vì sao tăng Metaspace không sửa được nguyên nhân của classloader leak?

Một ứng dụng Tomcat có thể redeploy an toàn khi mọi thread, tác vụ, ThreadLocal và đăng ký do ứng dụng tạo đều kết thúc hoặc được gỡ bỏ theo vòng đời context. Khi cần chứng minh điều đó, hãy kết hợp log Tomcat, classloader statistics và đường tham chiếu từ GC Root trong heap dump.

