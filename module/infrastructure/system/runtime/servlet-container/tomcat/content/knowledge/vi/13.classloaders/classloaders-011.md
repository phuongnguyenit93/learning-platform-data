# Nạp lại ứng dụng và vòng đời Webapp classloader

Khi một ứng dụng Java web trên Apache Tomcat được **reload**, Tomcat không chỉ gọi lại một Servlet hay đọc lại vài file cấu hình. Container dừng vòng đời của web application Context rồi khởi động lại nó, trong đó **Webapp ClassLoader cũ ngừng phục vụ và một Webapp ClassLoader mới thường được tạo** để nạp class, resource và thư viện của ứng dụng. Những `static` field và singleton nằm trong class do loader cũ định nghĩa không tự chuyển sang loader mới.

Cơ chế này cho phép cập nhật code và làm mới trạng thái của một WAR mà không cần restart toàn bộ Tomcat. Nhưng nó đặt ra yêu cầu quản lý tài nguyên: thread, ThreadLocal, driver, callback, cache và các object do classloader cũ tạo phải được giải phóng đúng lúc. Nếu còn tham chiếu từ một đối tượng sống lâu hơn Context, classloader cũ không được thu gom, gây **classloader leak** và tăng bộ nhớ sau nhiều lần reload/redeploy.

## 1. Bối cảnh: Tomcat có nhiều ứng dụng trong cùng JVM

Một instance Tomcat có thể triển khai nhiều Context, ví dụ `/orders`, `/reports` và `/inventory`. Mỗi Context thông thường có Webapp ClassLoader riêng, nạp từ `WEB-INF/classes` và `WEB-INF/lib` của chính ứng dụng đó.

```mermaid
flowchart TB
    COMMON[Common ClassLoader của Tomcat]
    ORDER[Webapp ClassLoader /orders]
    REPORT[Webapp ClassLoader /reports]
    INVENTORY[Webapp ClassLoader /inventory]
    COMMON --> ORDER
    COMMON --> REPORT
    COMMON --> INVENTORY
    ORDER --> A[OrderServlet và thư viện của orders]
    REPORT --> B[ReportServlet và thư viện của reports]
    INVENTORY --> C[InventoryServlet và thư viện của inventory]
```

Sơ đồ thể hiện quan hệ nạp class, không phải khẳng định thứ tự delegation cho mọi package. Tomcat có quy tắc ưu tiên class ứng dụng và các ngoại lệ cho class lõi/Servlet API; chi tiết phụ thuộc phiên bản và cấu hình Loader.

Khi chỉ reload `/orders`, mục tiêu là tái khởi tạo **Context `/orders`**, không ảnh hưởng trực tiếp đến vòng đời của `/reports` hay `/inventory`. Tuy nhiên, các ứng dụng vẫn chia sẻ cùng JVM, nên một memory leak hoặc hoạt động tiêu tốn CPU từ `/orders` vẫn có thể ảnh hưởng toàn instance.

## 2. Phân biệt reload, restart, redeploy và class hotswap

| Thao tác | Phạm vi | Ảnh hưởng chính đến Webapp ClassLoader |
|---|---|---|
| **Reload Context** | Một Context | Dừng web application cũ và khởi tạo lại; thường tạo Webapp ClassLoader mới cho cùng định nghĩa ứng dụng |
| **Stop rồi start Context** | Một Context | Đưa Context qua vòng đời dừng và khởi động; classloader/runtime có thể được tạo lại |
| **Redeploy WAR** | Thay ứng dụng/artifact hoặc deployment definition | Gỡ vòng đời bản cũ rồi khởi tạo Context cho bản mới, thường với classloader mới |
| **Restart Tomcat** | Cả JVM/instance | Mọi Context bị dừng; JVM và các classloader được tạo lại sau khi process mới khởi động |
| **JVM HotSwap / instrumentation** | Những class được công cụ hỗ trợ | Thay đổi class đang nạp theo cơ chế JVM; không đồng nghĩa reload Context của Tomcat |

Reload **không** phải yêu cầu Java “định nghĩa lại class trong classloader cũ”. Trong JVM, class gắn với loader đã định nghĩa nó; để nạp một bản class khác với cùng tên theo cơ chế thông thường, container tạo loader mới và đưa request tới các instance mới.

Reload cũng không đồng nghĩa tự thay WAR. Nếu cần phát hành phiên bản ứng dụng mới, hãy có một quy trình thay artifact/redeploy rõ ràng, thay vì giả định nút `reload` sẽ lấy bản build mới từ một nơi không xác định.

## 3. Webapp ClassLoader sống theo vòng đời Context

Các bước khái quát trong một lần deploy và reload:

1. Tomcat tìm WAR, thư mục ứng dụng hoặc Context descriptor.
2. Container tạo và cấu hình Context, Webapp Loader và các tài nguyên cần thiết.
3. Webapp ClassLoader nạp class và thư viện của web application; container khởi tạo Listener, Filter, Servlet theo hợp đồng Servlet API và cấu hình.
4. Context phục vụ request với các object được định nghĩa bởi loader đang hoạt động.
5. Khi nhận yêu cầu reload, Context được đưa qua vòng đời dừng; request và tác vụ đang chạy phải được xử lý theo chính sách dừng.
6. Các callback hủy/dọn dẹp của ứng dụng và các thành phần container được thực thi theo vòng đời tương ứng.
7. Webapp Loader/classloader cũ được dừng và không còn được dùng làm loader của Context đang hoạt động.
8. Context khởi động trở lại với classloader mới, nạp lại code/resource và khởi tạo object ứng dụng mới.
9. Classloader cũ chỉ thật sự được JVM thu hồi **khi không còn strong reference giữ nó hoặc các class/object của nó** và GC thực hiện thu gom.

```mermaid
flowchart TD
    A[Context đang chạy - Loader A] --> B[Yêu cầu reload]
    B --> C[Dừng nhận và xử lý request theo lifecycle]
    C --> D[Filter, Servlet, Listener và resource cleanup]
    D --> E[Dừng Webapp Loader A]
    E --> F[Khởi tạo Context và Webapp Loader B]
    F --> G[Khởi tạo Servlet, Filter, Listener mới]
    G --> H[Context phục vụ request bằng Loader B]
    E --> I{Loader A còn được tham chiếu?}
    I -->|Không| J[Có thể được GC thu hồi]
    I -->|Có| K[Classloader leak cần điều tra]
```

Đây là mô hình logic, không phải một sơ đồ trạng thái nội bộ chính thức cho tất cả bản Tomcat. Thứ tự chi tiết giữa từng listener, Servlet, Loader, Manager và resource phụ thuộc implementation và phiên bản. Không viết mã nghiệp vụ dựa vào thứ tự nội bộ không được Servlet Specification bảo đảm.

## 4. Những thành phần nào bị khởi tạo lại?

Một lần reload có thể tác động đến nhiều lớp trạng thái hơn chỉ Servlet instance:

| Thành phần | Khi reload cần lưu ý |
|---|---|
| Servlet và Filter | Các instance cũ được đưa qua lifecycle dừng, instance mới được tạo và `init()` được gọi tương ứng |
| `ServletContextListener` | Nhận sự kiện hủy/khởi tạo Context theo lifecycle Servlet |
| Webapp ClassLoader | Loader mới được dùng để định nghĩa class của ứng dụng sau reload |
| Field `static` thuộc class WAR | Trạng thái cũ không tự chuyển sang class tương ứng của loader mới |
| Spring ApplicationContext hoặc framework container | Thường đóng rồi tạo lại bean/context theo cách framework tích hợp Servlet lifecycle |
| Cache trong JVM | Cache thuộc ứng dụng thường được làm mới, nhưng cache cấp Common/global có thể không |
| Executor/thread ứng dụng | Phải chủ động ngừng; thread sống lâu có thể giữ loader cũ |
| Connection pool/JNDI resource | Phụ thuộc resource thuộc ứng dụng hay container; đóng đúng chủ sở hữu |
| `HttpSession` | Có thể mất hoặc được giữ/khôi phục tùy Session Manager, serialization và cấu hình |
| File tạm, file upload, dữ liệu bên ngoài | Không tự biến mất chỉ vì loader đổi; cần chính sách cleanup và persistence |

Không nên dùng reload như phương án mặc định để xóa mọi trạng thái bị lỗi. Dữ liệu ở database, Redis, file system, shared cache hoặc `static` thuộc Common ClassLoader vẫn có thể tồn tại sau khi Context reload.

## 5. Class identity thay đổi sau reload

JVM xác định danh tính runtime của một class từ **tên nhị phân** và **classloader định nghĩa class**. Một class `com.example.Order` được loader A định nghĩa không phải cùng runtime type với `com.example.Order` do loader B định nghĩa sau reload.

```text
Trước reload: (com.example.Order, WebappLoader A)
Sau reload:   (com.example.Order, WebappLoader B)

Hai kiểu có thể có cùng tên và cùng bytecode,
nhưng chúng không đồng nhất trong JVM.
```

Nếu một singleton cấp Common giữ instance `Order` từ loader A và ứng dụng mới cố ép instance đó về `Order` do loader B định nghĩa, có thể xuất hiện `ClassCastException` dù class name giống nhau.

Ví dụ code in loader đã định nghĩa class:

```java
Class<?> type = com.example.Order.class;
System.out.println("Class: " + type.getName());
System.out.println("Defined by: " + type.getClassLoader());
```

Trong môi trường chẩn đoán, so sánh classloader **trước và sau reload** sẽ giúp xác nhận class đã được định nghĩa lại trong loader mới. Không lấy việc in ra cùng package/class name làm bằng chứng ứng dụng đang dùng phiên bản mới.

## 6. Trạng thái `static` và singleton sau reload

Xét một bộ đếm đơn giản trong `WEB-INF/classes`:

```java
package com.example.orders;

import java.util.concurrent.atomic.AtomicLong;

public final class OrderCounter {
    private static final AtomicLong TOTAL = new AtomicLong();

    private OrderCounter() {
    }

    public static long next() {
        return TOTAL.incrementAndGet();
    }
}
```

Trong một Context đang chạy, nhiều request cùng dùng `OrderCounter.TOTAL` của class do loader hiện tại định nghĩa. Sau reload, nếu class được nạp bởi loader mới, một bản `TOTAL` mới xuất hiện và thường bắt đầu lại từ `0`.

Không lưu số đơn hàng, số dư, job state, idempotency key hay trạng thái nghiệp vụ quan trọng chỉ trong `static` field nếu dữ liệu cần tồn tại qua reload/restart. Hãy dùng database, durable queue hoặc storage có chính sách giao dịch rõ ràng.

Nếu `OrderCounter` nằm trong một JAR ở `CATALINA_BASE/lib` và được Common ClassLoader định nghĩa, reload một WAR không khởi tạo lại class đó. Một `static` singleton cấp Common thậm chí có thể giữ object thuộc WAR cũ, dẫn đến leak. Vì vậy, **nơi class được nạp** quyết định phạm vi state, không phải tên class hoặc tên JAR.

## 7. Khi nào Tomcat tự reload?

Tomcat có thuộc tính `reloadable` của **Context**. Chế độ này cho phép Tomcat theo dõi các thay đổi liên quan đến class và JAR của web application và yêu cầu reload khi phát hiện thay đổi.

Ví dụ Context descriptor với Loader:

```xml
<Context reloadable="true" />
```

Ví dụ chỉ để minh họa cú pháp; các bản Tomcat có quy tắc và mặc định cụ thể. Không mặc định rằng mọi thay đổi file trong WAR đều kích hoạt reload, hoặc watcher sẽ nhận thay đổi tức thời. Với các Context dùng WAR đã đóng gói, thay artifact có thể dẫn tới **redeploy** thay vì chỉ reload, tùy `autoDeploy`, `unpackWARs` và cơ chế Host.

Trong môi trường production, thường nên tắt chế độ tự theo dõi class này và sử dụng quy trình release có kiểm soát:

```xml
<Context reloadable="false" />
```

Lý do: theo dõi thay đổi gây chi phí nền, và một sửa file không được kiểm soát có thể khiến Context reload vào thời điểm đang có traffic. `reloadable="false"` **không** ngăn người vận hành chủ động reload qua Manager hay ngăn các cơ chế Host redeploy khác.

## 8. Khác nhau giữa `reloadable`, `autoDeploy` và Manager reload

| Cơ chế | Đối tượng theo dõi / điều khiển | Rủi ro khi dùng sai |
|---|---|---|
| Context `reloadable` | Biến đổi class/JAR trong phạm vi ứng dụng theo cơ chế giám sát của Context/Loader | Reload bất ngờ khi copy file hoặc thay class |
| Host `autoDeploy` | Artifact và deployment descriptor do Host giám sát lúc runtime | WAR copy chưa hoàn chỉnh hoặc thay đổi ngoài pipeline gây redeploy |
| Host `deployOnStartup` | Artifact hiện diện khi Host khởi động | Bị hiểu nhầm là watcher khi Tomcat đang chạy |
| Manager `/reload` | Lệnh chủ động reload một Context | Bị nhầm là deploy bản WAR mới hoặc cơ chế graceful rollout |
| Manager `/deploy?update=true` | Cập nhật deployment theo cơ chế Manager | Có thể thay artifact và làm mất trạng thái/runtime session ngoài dự kiến |

Trong `server.xml`, Host có thể cấu hình:

```xml
<Host name="localhost"
      appBase="webapps"
      autoDeploy="false"
      deployOnStartup="true"
      unpackWARs="true" />
```

Không có một công tắc duy nhất điều khiển tất cả con đường reload/redeploy. Đội vận hành phải thống nhất phương pháp triển khai, quyền ghi artifact và cơ chế giám sát thay đổi để tránh watcher và CI/CD cùng tác động vào một Context.

## 9. Reload thủ công bằng Tomcat Manager

Tomcat Manager text API cung cấp lệnh reload một Context đang được triển khai:

```bash
curl --fail --user "$TOMCAT_USER:$TOMCAT_PASSWORD" \
  "https://tomcat-admin.example.internal/manager/text/reload?path=/orders"
```

Lệnh chỉ mang tính ví dụ. Manager cần được triển khai, tài khoản phải có role phù hợp (thường `manager-script` cho text API) và endpoint quản trị phải được bảo vệ bởi HTTPS, mạng nội bộ và chính sách xác thực. Không mở Manager công khai chỉ để hỗ trợ reload.

Trước khi gọi reload cần biết:

1. Context path chính xác và Context đang ở trạng thái nào.
2. WAR hiện đang được Tomcat phục vụ nằm ở `appBase`/`docBase` nào.
3. Request đang xử lý và background task có thể hoàn tất hay cần drain.
4. Session có yêu cầu giữ qua reload hay không.
5. Có rollback hoặc cơ chế mở lại traffic nếu startup thất bại không.

Sau lệnh reload, kiểm tra cả phản hồi API, log Context, health endpoint và **build ID** do ứng dụng trả về. Lệnh trả thành công không có nghĩa mọi dependency bên ngoài đều sẵn sàng hoặc ứng dụng mới đã đáp ứng đầy đủ nghiệp vụ.

## 10. Vòng đời Servlet/Filter/Listener trong một lần reload

Khi Context dừng, container phối hợp gọi các callback lifecycle theo hợp đồng của Servlet API và cách triển khai của Tomcat. Các thành phần thường có trách nhiệm:

- **Servlet:** hoàn tất công việc được phép, giải phóng tài nguyên trong `destroy()`.
- **Filter:** dọn tài nguyên và ngữ cảnh của Filter trong `destroy()`; dữ liệu request không được giữ ở field instance.
- **ServletContextListener:** đóng các đối tượng do ứng dụng tạo trong `contextDestroyed()`.
- **Async task:** dừng nhận việc mới, hoàn tất/hủy an toàn và không dùng response/request sau khi Context đã dừng.
- **JNDI resource:** nếu do Tomcat sở hữu, container quản lý lifecycle; ứng dụng không nên tự đóng toàn cục tài nguyên không thuộc quyền sở hữu của mình.

Không giả định `destroy()` của Servlet hay `contextDestroyed()` là shutdown hook JVM: reload Context **không** kết thúc JVM. Ngược lại, không trông chờ callback được thực thi nếu tiến trình bị `SIGKILL`, crash hoặc mất điện.

Các callback phải có giới hạn thời gian hoặc ít nhất có chính sách thoát rõ ràng. Một thread không chịu dừng có thể làm reload chậm, hoặc sống lâu sau reload và giữ loader cũ.

## 11. Thiết kế cleanup cho tài nguyên do ứng dụng sở hữu

Ví dụ một ứng dụng tự tạo Executor trong `ServletContextListener`:

```java
import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;
import jakarta.servlet.annotation.WebListener;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

@WebListener
public final class JobLifecycle implements ServletContextListener {
    private ExecutorService worker;

    @Override
    public void contextInitialized(ServletContextEvent event) {
        worker = Executors.newFixedThreadPool(4);
        event.getServletContext().setAttribute("jobExecutor", worker);
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        event.getServletContext().removeAttribute("jobExecutor");
        if (worker == null) {
            return;
        }

        worker.shutdown();
        try {
            if (!worker.awaitTermination(20, TimeUnit.SECONDS)) {
                worker.shutdownNow();
            }
        } catch (InterruptedException interrupted) {
            worker.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }
}
```

Ví dụ minh họa vòng đời tài nguyên. Nếu task ghi database hoặc gọi dịch vụ ngoài, `shutdownNow()` chỉ gửi yêu cầu interrupt; nó **không** tự rollback nghiệp vụ hay bảo đảm task đã dừng. Cần idempotency, transaction, retry và chính sách drain phù hợp.

Với Spring hoặc CDI, ưu tiên cơ chế lifecycle của framework và để container tạo/đóng bean. Tránh vừa để framework quản lý Executor vừa tự dừng cùng Executor ở nơi khác; xử lý trùng lặp có thể gây race condition khi reload.

## 12. ThreadLocal và worker thread sống lâu hơn Context

Tomcat sử dụng worker thread để phục vụ nhiều request. Một request có thể đặt dữ liệu vào `ThreadLocal`:

```java
private static final ThreadLocal<String> TENANT = new ThreadLocal<>();

public void handle(String tenant, Runnable task) {
    try {
        TENANT.set(tenant);
        task.run();
    } finally {
        TENANT.remove();
    }
}
```

Vấn đề xuất hiện nếu code quên `remove()`: worker thread thuộc pool container có thể tiếp tục tồn tại sau khi Context reload và bảng ThreadLocal của thread còn giữ object thuộc Webapp ClassLoader cũ. Điều này vừa có thể làm lộ context giữa request, vừa có thể giữ classloader không được GC.

Lưu ý: `ThreadLocal` có quan hệ với **thread hiện tại**, không phải request hay Webapp Context. Gọi `remove()` trên một thread khác **không** xóa entry của worker thread đã dùng trước đó. Vì thế, không thể sửa triệt để bằng cách quét và gọi `remove()` tập trung một lần trong listener shutdown; phải cleanup ngay tại từng ranh giới request/task qua `finally`.

Không đặt toàn bộ `HttpServletRequest`, `HttpSession`, JPA EntityManager hoặc object graph lớn vào ThreadLocal. Chỉ giữ context nhỏ khi thật sự cần, và dùng request attribute hoặc tham số tường minh khi có thể.

## 13. Thread Context ClassLoader (TCCL)

Mỗi thread có một context classloader có thể được thư viện sử dụng để tìm class hoặc provider, chẳng hạn khi dùng `ServiceLoader` và một số framework SPI. Tomcat thường thiết lập TCCL phù hợp khi gọi code thuộc web application.

```java
Thread thread = Thread.currentThread();
ClassLoader current = thread.getContextClassLoader();
System.out.println("TCCL=" + current);
```

Một thread tự tạo hoặc task của pool dùng chung có thể giữ TCCL của Context cũ. Nếu thread sống sau khi ứng dụng dừng, tham chiếu TCCL này đủ để ngăn loader cũ được giải phóng.

Nếu thật sự cần thay TCCL trong một thao tác, khôi phục giá trị cũ trong `finally`:

```java
Thread currentThread = Thread.currentThread();
ClassLoader previous = currentThread.getContextClassLoader();

try {
    currentThread.setContextClassLoader(applicationLoader);
    invokeLibraryThatUsesServiceLoader();
} finally {
    currentThread.setContextClassLoader(previous);
}
```

Đừng lưu `applicationLoader` hoặc TCCL cũ vào singleton cấp Common chỉ để tái sử dụng lâu dài. Nếu logic phải chạy bất đồng bộ, chụp dữ liệu cần thiết và thiết kế vòng đời task rõ ràng; truyền một classloader sống lâu vô hạn là một anti-pattern.

## 14. Những tham chiếu điển hình gây classloader leak

Để loader cũ được GC, không chỉ phải bỏ tham chiếu trực tiếp đến nó: **tất cả đường tham chiếu mạnh từ những đối tượng còn sống tới class/object của loader cũ cũng cần được cắt**.

```mermaid
flowchart TD
    ROOT[GC Root: thread hoặc static Common]
    ROOT --> REF[ThreadLocal / callback / MBean / cache]
    REF --> OBJ[Object được tạo từ WAR cũ]
    OBJ --> CLASS[Class được định nghĩa bởi Loader A]
    CLASS --> LOADER[Webapp ClassLoader A]
```

| Nguồn giữ tham chiếu | Rủi ro | Biện pháp kiểm soát |
|---|---|---|
| Thread ứng dụng tự tạo | Thread hoặc TCCL giữ class của WAR cũ | Dừng thread, cho task kết thúc và kiểm tra termination |
| `ThreadLocal`/MDC | Worker Tomcat giữ value thuộc WAR cũ | `remove()`/clear ở cuối từng request và task |
| Executor/Timer/Scheduler | Queue hoặc callback giữ lambda/classloader cũ | Không nhận việc mới; shutdown và dọn queue theo chính sách |
| `DriverManager` JDBC driver | Driver đăng ký toàn cục có thể giữ loader | Hủy đăng ký driver mà ứng dụng tự đăng ký theo đúng owner |
| JMX MBean hoặc listener JVM | Registry toàn cục giữ object ứng dụng | Unregister trong Context lifecycle |
| Static cache ở thư viện Common | Singleton cấp server giữ object thuộc WAR | Xóa entry lúc undeploy hoặc không cache object webapp |
| Logging framework/handler riêng | Appender, thread hoặc callback còn chạy | Stop logging resource do ứng dụng sở hữu |
| Thread context classloader | Thread sống lâu giữ loader cũ | Khôi phục TCCL và đóng thread ứng dụng |
| Native library / resource | Một phần trạng thái không thuần heap sống qua loader | Tuân thủ cơ chế load/unload và giới hạn của thư viện |

Một object tạm bên trong WAR trỏ tới object khác **cũng thuộc cùng loader** thường không tự gây leak nếu toàn bộ graph không còn reachable từ GC root. Lỗi xảy ra khi có **tham chiếu bên ngoài vòng đời webapp**, không phải vì Java có `static` field bất kỳ.

## 15. JDBC driver và tài nguyên container-managed

Một ứng dụng có thể đặt JDBC driver trong `WEB-INF/lib`, trong khi Tomcat có thể tạo datasource thông qua resource factory ở cấp Common. Hai mô hình có owner khác nhau:

- Driver/datasource được khởi tạo và đăng ký trực tiếp bởi ứng dụng: ứng dụng phải đóng pool và xử lý đăng ký driver do mình tạo khi Context dừng.
- Datasource được tạo và quản lý bởi Tomcat qua JNDI `<Resource>`: lifecycle của resource thuộc container; ứng dụng thường chỉ lookup và sử dụng `DataSource` theo contract, không tự đóng toàn bộ pool do Tomcat sở hữu.

Ví dụ lookup chuẩn:

```java
import javax.naming.InitialContext;
import javax.sql.DataSource;

DataSource dataSource = (DataSource) new InitialContext()
        .lookup("java:comp/env/jdbc/Orders");
```

Khi cần xử lý memory leak, không tự deregister mọi JDBC driver toàn JVM hoặc đóng tất cả datasource: thao tác đó có thể phá ứng dụng khác trên cùng Tomcat. Chỉ dọn tài nguyên mà Context của mình thực sự sở hữu và xác minh vị trí classloader của driver/factory.

## 16. Session có được giữ khi reload không?

Servlet API định nghĩa `HttpSession`, nhưng không bảo đảm mọi lần reload/redeploy sẽ giữ nguyên session attribute. Tomcat có nhiều cấu hình Manager, persistence và clustering; hành vi cụ thể phụ thuộc phiên bản, cấu hình, khả năng serialize attribute và Context path.

Điều cần đánh giá:

1. Session được giữ trong RAM của Context hay trong storage ngoài JVM?
2. Session Manager có cơ chế lưu và khôi phục ở vòng đời reload hay không?
3. Attribute có thể serialize/deserialize giữa classloader A và B không?
4. Bản code mới có còn class và `serialVersionUID` tương thích không?
5. Trong cluster, request có thể chuyển sang node khác sau khi Context dừng không?

Nếu `Cart` được lưu trong session bằng một class của WAR cũ, sau reload bản mới có thể không đọc được dữ liệu đã serialize nếu class đã thay đổi không tương thích. Đối với dữ liệu quan trọng, ưu tiên database, distributed cache hoặc mô hình session có versioning. Đừng dùng thành công của một lần reload ở staging làm cam kết mọi session sẽ luôn sống qua tất cả lần phát hành.

## 17. Request đang xử lý khi reload: cần drain traffic

Reload không phải một cơ chế zero-downtime mặc định. Trong khoảng Context dừng và khởi động lại, request có thể bị gián đoạn, trả lỗi hoặc không có ứng dụng sẵn sàng để phục vụ. Các request dài, Servlet async, WebSocket, SSE, upload file và background task cần chính sách riêng.

Quy trình production khi có nhiều instance:

1. Đánh dấu một instance không ready hoặc deregister nó khỏi load balancer.
2. Chờ proxy/ingress ngừng gửi request mới và cho request đang chạy drain theo timeout.
3. Thực hiện reload hoặc redeploy Context trên instance vừa được rút traffic.
4. Kiểm tra log, health endpoint, classloader mới và dependency đã sẵn sàng.
5. Đưa instance trở lại pool, rồi lặp lại trên instance tiếp theo.

Nếu dùng một instance Tomcat duy nhất, reload có thể tạo downtime ngắn. Hãy thông báo hoặc bố trí cửa sổ bảo trì nếu không có cách chuyển traffic. Để đạt khả năng rollback an toàn và không gián đoạn dịch vụ, thường nên deploy phiên bản mới vào instance/nhóm instance khác rồi chuyển traffic hơn là reload ngay trên instance duy nhất.

## 18. Cách quan sát classloader trong ứng dụng

Trong môi trường test, có thể log classloader identity và phiên bản build tại thời điểm application startup:

```java
import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;
import jakarta.servlet.annotation.WebListener;

@WebListener
public final class LoaderDiagnostic implements ServletContextListener {
    @Override
    public void contextInitialized(ServletContextEvent event) {
        ClassLoader loader = getClass().getClassLoader();
        event.getServletContext().log("Webapp loader=" + loader);
        event.getServletContext().log("Build=" +
                event.getServletContext().getInitParameter("buildId"));
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        event.getServletContext().log("Stopping loader=" +
                getClass().getClassLoader());
    }
}
```

Nếu sau reload log ghi một loader mới, điều đó phù hợp với việc Context đã được khởi tạo lại. Cần kết hợp với build ID và artifact checksum để biết **code phiên bản nào** đang chạy; loader mới có thể vẫn nạp cùng phiên bản WAR cũ.

Không log secret, credential hoặc toàn bộ system property. Không công khai endpoint trả nội dung classpath/loader ra Internet vì chúng có thể tiết lộ cấu trúc nội bộ hệ thống.

## 19. Quan sát từ JVM: class unload, thread và metaspace

Trong JDK/HotSpot hiện đại, có thể dùng công cụ chẩn đoán JVM để hiểu class loading và class unloading. Ví dụ (chạy trên môi trường được phép):

```bash
# Danh sách classloader và thống kê liên quan (nếu JVM hỗ trợ).
jcmd <PID> VM.classloader_stats

# Thread dump để tìm thread nền còn giữ code hoặc TCCL cũ.
jcmd <PID> Thread.print

# Heap histogram: một điểm dữ liệu để nhận diện object bất thường.
jcmd <PID> GC.class_histogram
```

Các lệnh phụ thuộc JDK, implementation, quyền attach và cấu hình runtime. Trên một số JVM, lệnh có thể không khả dụng hoặc có chi phí đáng kể; hãy kiểm tra trước khi chạy ở production. Dùng JFR, GC/class loading logging hoặc heap dump khi cần phân tích sâu.

Nếu cần ghi class load/unload từ lúc khởi động trên JDK hỗ trợ unified logging, có thể cân nhắc:

```text
-Xlog:class+load=info,class+unload=info
```

Class unload không bắt buộc xuất hiện ngay sau lệnh reload. Garbage collector quyết định thời điểm thu hồi khi loader đủ điều kiện. Không liên tục gọi `System.gc()` như cách sửa memory leak: nếu còn strong reference, GC không thể thu hồi loader cũ dù có yêu cầu thu gom.

Metaspace tăng sau một vài lần reload có thể phản ánh cache, JIT, tải class hoặc cơ chế GC bình thường; chỉ kết luận leak khi có dấu hiệu **loader cũ vẫn reachable và tăng qua nhiều chu kỳ**, đặc biệt khi retained memory tăng liên tục.

## 20. Quy trình điều tra classloader leak sau reload

Một quy trình thực dụng:

1. Ghi lại thời gian reload, Context path, build ID, số thread và mức sử dụng heap/metaspace trước thử nghiệm.
2. Thực hiện các lần reload có kiểm soát trên staging với traffic đại diện.
3. Kiểm tra log Tomcat tại thời điểm Context dừng: cảnh báo thread chưa kết thúc, ThreadLocal, JDBC driver hoặc tài nguyên chưa giải phóng.
4. Chụp thread dump để tìm thread `Timer`, `pool-*`, `scheduler-*` hoặc thread do ứng dụng tự tạo còn chạy sau khi Context dừng.
5. Khi có bằng chứng bộ nhớ tăng không hồi phục, dùng heap dump/JFR và phân tích đường retained reference từ GC root tới Webapp ClassLoader cũ.
6. Kiểm tra các đường đi phổ biến: Common static cache, ThreadLocalMap, TCCL, JMX registry, callback, datasource và logger.
7. Sửa code cleanup tại đúng vòng đời sở hữu tài nguyên; không xóa bừa object hoặc driver toàn JVM.
8. Chạy lại nhiều chu kỳ deploy/reload và xác nhận số loader cũ không tăng dai dẳng.

Không dùng mỗi số lượng class đã load hoặc heap tăng trong vài giây làm bằng chứng duy nhất. Hãy đối chiếu số loader đã chết, hành vi GC và retained graph. Nếu JVM chạy nhiều ứng dụng, phân loại object theo **Context/classloader** thay vì quy toàn bộ áp lực memory cho Context vừa reload.

## 21. Các lỗi thường gặp và hướng xử lý

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Reload xong vẫn thấy code cũ | Artifact cũ, sai `docBase` hoặc chưa redeploy WAR | Kiểm tra checksum WAR, build ID và Context deployment source |
| `ClassCastException` với cùng class name | Object của loader cũ được đưa sang code loader mới | Truy vết classloader hai kiểu và singleton cấp Common |
| `NoClassDefFoundError` chỉ sau reload | Thread/callback cũ hoạt động khi loader đã ngừng hoặc dependency không được nạp đúng | Dừng task trước khi Context stop; kiểm tra stack trace và classpath |
| Tomcat báo thread app chưa dừng | Executor, scheduler hoặc Timer chưa shutdown | Đưa cleanup vào lifecycle và chờ task dừng có timeout |
| Log có cảnh báo ThreadLocal leak | Worker giữ value từ request cũ | `remove()` trong `finally` trên đúng worker và kiểm tra task decorator |
| Metaspace tăng qua nhiều lần reload | Loader cũ bị giữ hoặc classloading pressure | Kết hợp classloader stats, heap dump và phân tích GC roots |
| Mất session sau reload | Session Manager không persist hoặc attribute không tương thích | Kiểm tra Manager và serialization; lưu dữ liệu bền vững ngoài JVM |
| Reload làm user nhận 503/connection reset | Context gián đoạn trong khi proxy vẫn gửi request | Drain traffic và rolling rollout trên nhiều instance |
| Ứng dụng A lỗi sau khi B reload | Shared library/cache/resource cấp Common hoặc tranh chấp JVM | Kiểm tra common lib, global static state và tài nguyên dùng chung |
| `ClassNotFoundException` trong task nền | TCCL của task sai hoặc thư viện được nạp ở loader khác | Phân tích TCCL, owner của Executor và SPI discovery |

## 22. Bài thực hành: nhận diện loader mới và phát hiện leak

Mục tiêu là quan sát vòng đời loader bằng hai lần reload liên tiếp trong môi trường thử nghiệm.

1. Triển khai một WAR chứa `LoaderDiagnostic` ở trên và một endpoint trả `buildId` từ `ServletContext`.
2. Gọi endpoint nhiều lần, ghi lại build ID và dòng log `Webapp loader=...`.
3. Gọi Manager reload cho đúng Context, đợi health check thành công rồi gọi lại endpoint.
4. So sánh loader identifier trước/sau; xác nhận bản WAR được nạp đúng nguồn artifact.
5. Ghi số thread và classloader stats qua JDK tools nếu được hỗ trợ.
6. Thực hiện thêm một vài chu kỳ reload; quan sát cảnh báo leak và xu hướng memory.
7. Tạo một Executor có chủ đích trong test và bảo đảm `contextDestroyed()` shutdown nó; kiểm tra worker dừng trước khi Context mới chạy.
8. Với kịch bản lỗi riêng biệt trên staging, bỏ cleanup để quan sát cảnh báo thread leak, sau đó khôi phục code an toàn và so sánh.

Không chạy kịch bản cố ý gây memory leak ở production, không public endpoint chẩn đoán và không dựa vào thời điểm GC bất định để viết assertion bắt buộc classloader phải biến mất ngay lập tức.

## 23. Checklist reload an toàn trên production

- Xác định lý do reload; nếu cần phiên bản WAR mới, chọn redeploy/rollout phù hợp.
- Xác nhận đúng Host, Context path, `docBase` và build ID hiện tại.
- Không để `reloadable` tự kích hoạt reload ngoài pipeline phát hành nếu không thật sự cần.
- Drain request trước khi reload và đặt timeout hợp lý cho request dài/async.
- Dừng scheduler, consumer, Executor và thread do ứng dụng tạo khi Context stop.
- Xóa ThreadLocal/MDC trong `finally`; không giữ classloader trong thread sống lâu.
- Hủy đăng ký MBean, callback và driver do ứng dụng sở hữu.
- Phân biệt datasource cấp Tomcat với resource do ứng dụng tự tạo trước khi đóng.
- Đánh giá session persistence, serialization và tương thích giữa version.
- Giữ artifact bất biến, kiểm tra checksum/build ID sau reload/redeploy.
- Quan sát log, thread dump, heap/metaspace và classloader stats theo nhiều chu kỳ.
- Có phương án rollback và đủ instance phục vụ nếu yêu cầu không downtime.
- Nếu cần cách ly tài nguyên/bảo mật mạnh, chọn JVM hoặc container riêng thay vì dựa vào reload Webapp ClassLoader.

## 24. Câu hỏi tự kiểm tra

1. Vì sao Tomcat thường dùng Webapp ClassLoader mới khi reload Context thay vì chỉ nạp lại class vào loader cũ?
2. Một `static` field thuộc WAR có còn nguyên giá trị sau reload không? Khi nào nó có thể vẫn tồn tại?
3. Phân biệt Context `reloadable`, Host `autoDeploy` và Tomcat Manager `/reload`.
4. Vì sao class có cùng binary name ở trước và sau reload có thể gây `ClassCastException`?
5. Tại sao `ThreadLocal.remove()` phải chạy trên đúng worker thread đã dùng nó?
6. TCCL có thể giữ Webapp ClassLoader cũ sống sau undeploy như thế nào?
7. Một datasource thuộc Tomcat JNDI Resource nên được đóng bởi thành phần nào?
8. Reload Context có chắc chắn giữ mọi HttpSession không? Những yếu tố nào chi phối?
9. Vì sao Metaspace tăng trong ngắn hạn chưa đủ để kết luận classloader leak?
10. Thiết kế một thử nghiệm staging xác nhận không còn thread của WAR cũ sau ba lần reload.

## 25. Kết luận

Reload Context trong Tomcat thường tạo vòng đời **dừng ứng dụng cũ và khởi tạo ứng dụng mới**, trong đó Webapp ClassLoader mới định nghĩa lại class và trạng thái runtime của WAR. Loader cũ không được thu gom chỉ vì Context đã ngừng; JVM chỉ thu hồi nó khi các tham chiếu từ thread, ThreadLocal, TCCL, cache, callback, driver hoặc resource cấp server đã được giải phóng. Vì vậy, reload an toàn đòi hỏi cleanup đúng chủ sở hữu, kiểm soát session/async task, quan sát classloader và kiểm thử nhiều chu kỳ. Với ứng dụng production, kết hợp quản lý artifact rõ ràng, drain traffic, health check và rollout/rollback thay vì coi lệnh reload là một cơ chế cập nhật không gián đoạn.
