# Khởi động, chờ và dừng container trong tiến trình chủ

**Embedded Tomcat (Tomcat nhúng)** là cách ứng dụng Java tự tạo và quản lý Apache Tomcat bên trong **cùng JVM** với chương trình chủ, thay vì khởi động một bản Tomcat riêng bằng `catalina.sh` hoặc Windows Service rồi đưa WAR vào `webapps`. Ứng dụng chủ có thể là một service Java, một chương trình dòng lệnh, bộ tích hợp hệ thống, một ứng dụng điều khiển hoặc một bài kiểm thử integration.

Điểm khó không nằm ở một lời gọi `tomcat.start()` mà là **ai sở hữu vòng đời của Tomcat**, **thread nào phải tiếp tục chờ**, **điều gì khiến chương trình dừng**, và **thứ tự giải phóng tài nguyên khi thành công, lỗi khởi động, SIGTERM, redeploy hoặc shutdown**. Nếu chỉ gọi `start()` rồi cho `main()` kết thúc, ứng dụng có thể thoát bất ngờ; nếu gọi `await()` không đúng chỗ, host có thể treo; nếu gọi `stop()` mà quên `destroy()`, socket, executor hoặc temporary files có thể chưa được dọn theo kỳ vọng.

Bài học này thuộc chương **Tomcat nhúng** trong lộ trình kiến trúc và vận hành **Apache Tomcat** như servlet container cho Java web applications. Chúng ta dùng Tomcat 11.x và namespace `jakarta.servlet.*` để phân tích rõ ranh giới **host lifecycle ↔ Tomcat lifecycle**, xây một server HTTP nhỏ có thể chạy và dừng, rồi mở rộng sang thiết kế production có readiness, graceful shutdown, timeout, monitoring và test tái lập.

## 1. Đặt Tomcat nhúng vào kiến trúc tiến trình

### 1.1. So sánh với Tomcat độc lập

| Chủ đề | Tomcat độc lập | Embedded Tomcat |
|---|---|---|
| Ai tạo Server/Service/Connector? | Bootstrap và cấu hình Tomcat | Code Java/framework của host |
| Điểm vào tiến trình | `Bootstrap`/`catalina.sh`/service wrapper | `main` hoặc lifecycle của host |
| Deployment | WAR/exploded directory, config theo instance | Programmatic `Context`, WAR, framework auto-config |
| Ai quyết định lúc JVM sống/chết? | Service manager và bootstrap | Host process, service manager, orchestrator |
| Ai đăng ký shutdown hook? | Bootstrap/runtime tùy cách chạy | Host hoặc framework chịu trách nhiệm |
| Quy tắc shutdown | Theo scripts/config và Catalina lifecycle | Phải được định nghĩa trong host integration |
| Lỗi thường gặp | Service config sai, deploy failure | Host deadlock, await trên sai thread, thiếu cleanup |
| Quan sát | Tomcat logs/JMX/OS | Tomcat metrics **và** host app metrics |

Embedded **không** có nghĩa Tomcat tự trở thành thư viện HTTP đơn giản không cần lifecycle. Các thành phần Catalina, Coyote Connector, Context, Valve, Servlet, filters và classloader vẫn hoạt động và cần dừng đúng thứ tự.

### 1.2. Sơ đồ ownership

~~~mermaid
flowchart TD
    H[Host process / Java main] --> L[Host lifecycle manager]
    L --> T[org.apache.catalina.startup.Tomcat]
    T --> S[Server]
    S --> E[Service + Engine]
    E --> V[Host + Context]
    S --> C[HTTP Connector]
    V --> A[Servlet / Filters / Application]
    L --> Q[Stop signal + shutdown coordination]
    Q -->|stop then destroy| T
~~~

Host phải định nghĩa khi nào tạo Tomcat, khi nào request được chấp nhận, có cho phép phục hồi sau lỗi hay không, và ai gọi `stop()`/`destroy()`. Không nên để hai thành phần độc lập cùng cố dừng một instance.

### 1.3. Ba thao tác không thể bỏ qua

- **Khởi động (`start`)**: khởi tạo và chuyển các components vào trạng thái nhận request nếu cấu hình hợp lệ.
- **Chờ (`await` hoặc host-owned signal)**: giữ thành phần chạy cần thiết tồn tại hoặc đợi một lệnh kết thúc. `await` không phải API để kiểm tra health.
- **Dừng (`stop`, sau đó `destroy`)**: ngừng phục vụ và giải phóng tài nguyên; host kết thúc theo chính sách.

`start()` không mặc định chặn vô hạn để chờ shutdown. `stop()` không đồng nghĩa `System.exit()`. `destroy()` không phải “khởi động lại được ngay” trên chính object đó.

## 2. Các đối tượng và vòng đời cơ bản

### 2.1. Những API quan trọng

| API | Công dụng |
|---|---|
| `org.apache.catalina.startup.Tomcat` | Helper tạo và quản lý Embedded Tomcat |
| `Tomcat.setBaseDir(String)` | Đặt base directory của instance; nên gọi sớm |
| `Tomcat.setPort(int)` | Đặt port của **default HTTP Connector** |
| `Tomcat.getConnector()` | Tạo/lấy default Connector, cần gọi khi muốn chắc chắn Connector hiện hữu |
| `Tomcat.addContext(String, String)` | Tạo Context programmatic, không tự dùng default `web.xml` |
| `Tomcat.addWebapp(String, String)` | Đăng ký webapp đầy đủ, đọc descriptors/initializers theo đường triển khai này |
| `Tomcat.addServlet(...)` | Đăng ký Servlet programmatically |
| `Tomcat.getServer()` | Lấy Catalina Server để quản lý cấu hình/lifecycle |
| `Tomcat.init()` | Khởi tạo server, hoặc được lifecycle khởi động thực hiện khi cần |
| `Tomcat.start()` | Bắt đầu lifecycle server và các thành phần |
| `Server.await()` | Chờ tín hiệu theo **shutdown port/await mode** |
| `Tomcat.stop()` | Dừng Tomcat Server |
| `Tomcat.destroy()` | Hủy server, giải phóng tài nguyên; không tái sử dụng instance |

Tomcat 11.0.x chạy với Java 17 trở lên và sử dụng các API Jakarta. Ví dụ bên dưới chọn Java 17 để dễ học; runtime production phải đối chiếu đúng Tomcat/JDK release.

### 2.2. init, start, stop, destroy khác nhau

~~~text
New Tomcat instance
     |
     | programmatic setup
     v
Configured
     |
     | init() tùy chọn
     v
Initialized
     |
     | start()
     v
Started / Available
     |
     | stop()
     v
Stopped
     |
     | destroy()
     v
Destroyed (không reuse)
~~~

Đây là mô hình rút gọn. Catalina `Lifecycle` có nhiều trạng thái nội bộ hơn (`NEW`, `INITIALIZING`, `INITIALIZED`, `STARTING_PREP`, `STARTED`, `STOPPING_PREP`, `STOPPED`, `DESTROYING`, `DESTROYED`, `FAILED`...). Một lỗi ở bất kỳ bước nào có thể khiến lifecycle đi vào trạng thái failure, cần cleanup phù hợp.

### 2.3. Cách nhận biết Tomcat đã khởi động

~~~java
tomcat.start();
~~~

Nếu lệnh thành công, nó có nghĩa Tomcat đã hoàn thành bước `start` theo lifecycle, **không tự bảo đảm toàn bộ application đã qua readiness checks** như kết nối database, load caches hoặc warmup business dependencies. Ngoài ra, nếu component được cấu hình chỉ log lỗi và tiếp tục (ví dụ một Connector fail khi tùy chọn throw-on-failure không được bật), host cần thêm kiểm tra khả năng phục vụ thực tế.

### 2.4. Dừng là hoạt động có thể lỗi

Cả `stop()` và `destroy()` có thể ném `LifecycleException`. Khi `stop()` thất bại, host **vẫn nên thử destroy trong finally**, không bỏ qua phần cleanup còn lại. Sau `destroy`, muốn chạy mới phải tạo instance mới và kiểm soát state/cấu hình để tránh giữ cũ.

### 2.5. Một process có thể có nhiều Contexts/Connectors

Embedded Tomcat không bắt buộc chỉ có một web application hay một connector. Nhưng nhiều Contexts cùng dùng một Server/Service lifecycle có nghĩa một thao tác `tomcat.stop()` có thể ảnh hưởng toàn bộ ứng dụng được container đó phục vụ.

Khi host quản lý nhiều services, cần phân biệt **dừng một Context**, **dừng cả Tomcat**, và **thoát JVM**. Không dùng `System.exit` trong servlet để “dừng ứng dụng con”: nó sẽ kết thúc cả process host.

## 3. Chuẩn bị môi trường: Java và dependency

### 3.1. Maven dependency

Ví dụ Java 17 và Tomcat 11.0.29:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>embedded-tomcat-lifecycle</artifactId>
    <version>1.0.0</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.apache.tomcat.embed</groupId>
            <artifactId>tomcat-embed-core</artifactId>
            <version>11.0.29</version>
        </dependency>
    </dependencies>
</project>
~~~

`tomcat-embed-core` cung cấp Tomcat embedded core và Jakarta Servlet API phù hợp để học Servlet đơn giản. Với JSP cần xem `tomcat-embed-jasper` và các dependencies liên quan; không thêm Jasper chỉ để chạy một Servlet trả plain text.

Sử dụng **cùng dòng phiên bản** cho các artifact `org.apache.tomcat.embed`. Không trộn Tomcat 9 `javax.servlet.*` với Tomcat 11 `jakarta.servlet.*`, hoặc đóng gói nhiều bản Servlet API xung đột vào một application classpath.

### 3.2. Có nhất thiết phải cài Tomcat server riêng không?

Không cần tải/install một bản Tomcat độc lập để chạy `tomcat-embed-core`. Maven tải JAR dependencies vào classpath của ứng dụng chủ, và mã Java tạo cấu trúc Tomcat cần thiết trong process.

Ngược lại, nếu dùng WAR đang chạy trong một Tomcat ngoài, **không** nên nhét thêm toàn bộ Tomcat embedded runtime vào WAR theo cách tạo hai servlet containers chồng nhau. Đó là một kiến trúc khác với embedded.

### 3.3. Chạy một chương trình host

Với Java program có `main`, host có thể được start bởi:

~~~text
java -cp <application-and-dependencies> com.example.EmbeddedMain
~~~

Đây là cú pháp minh họa vì cách build classpath phụ thuộc Maven packaging/launcher. Một `jar` chỉ chứa class của project **không tự chứa** transitive runtime dependencies nếu không được đóng gói theo cách phù hợp.

Spring Boot executable JAR cũng có embedded Tomcat nhưng được **Spring Boot quản lý lifecycle**; không cần tự gọi các API trong bài trừ khi bạn đang xây một integration tùy chỉnh.

## 4. Chuẩn bị base directory, Context và Connector

### 4.1. Vì sao setBaseDir quan trọng?

~~~java
Tomcat tomcat = new Tomcat();
tomcat.setBaseDir("/srv/app/tomcat-runtime");
~~~

`setBaseDir` đặt thư mục cơ sở để Tomcat suy ra các nơi chứa work files và một số dữ liệu runtime. API hướng dẫn gọi phương thức này **đầu tiên**, trước khi các thành phần khác được tạo.

Nếu không gọi, Tomcat có thể suy từ `catalina.base`, `catalina.home` hoặc `user.dir` và tạo thư mục mang tên gắn với port. Điều đó dễ gây bất ngờ khi host được chạy bởi IDE, systemd hoặc container có working directory khác nhau.

Trong production, dùng một directory có quyền thích hợp với service account, không cho phép đọc/ghi tùy tiện, có dung lượng và chính sách dọn file tạm.

### 4.2. Context path và docBase

~~~java
Context ctx = tomcat.addContext(
        "/shop",
        "/srv/app/empty-webroot");
~~~

`"/shop"` là context path. `docBase` ở trên phải là directory phù hợp có thể truy cập; đường dẫn này ví dụ cho layout của host.

`addContext` được thiết kế cho cấu hình programmatic tối giản, **không tự dùng default web.xml** giống `addWebapp`. Nếu chỉ khai báo Servlet thủ công, nó đủ cho lab. Nếu muốn đưa cả WAR với `web.xml`, listeners, filters và ServletContainerInitializer, dùng `addWebapp` hoặc integration/framework triển khai đầy đủ.

### 4.3. ROOT context

~~~java
Context root = tomcat.addContext("", "/srv/app/webroot");
~~~

`""` biểu thị root context; Servlet mapping `"/health"` sẽ tương ứng URL `http://localhost:8080/health`.

Nếu context path là `"/shop"`, URL tương ứng là `http://localhost:8080/shop/health`. Context path và Servlet mapping là hai cấp khác nhau; không nối lặp `/shop/shop/health`.

### 4.4. setPort chưa chắc tạo HTTP Connector

~~~java
tomcat.setPort(8080);
tomcat.getConnector();
~~~

Theo Javadoc Tomcat 11, default Connector **chỉ được tạo nếu gọi `getConnector()`** (hoặc nếu code đã thêm một Connector theo cách khác). Chỉ đặt `setPort(8080)` không phải cam kết rằng socket HTTP sẽ được mở.

Ví dụ cần lắng nghe chỉ trên loopback:

~~~java
tomcat.setPort(8080);
Connector connector = tomcat.getConnector();
connector.setProperty("address", "127.0.0.1");
~~~

`"address"` là thuộc tính của HTTP Connector. Giới hạn loopback này phù hợp lab hoặc một host có proxy trên cùng máy; nếu chạy Kubernetes container, binding chỉ loopback có thể khiến probe/Service từ Pod network không truy cập được. Hãy chọn binding theo topology và network security policy thực tế.

### 4.5. Không nhầm HTTP port và shutdown port

Có **hai loại port khác nhau**:

- HTTP Connector port, ví dụ `8080`, nhận request HTTP.
- `Server.setPort(...)` kiểm soát **shutdown-command listener** được `Server.await()` sử dụng khi bật chế độ chờ qua socket.

~~~java
tomcat.setPort(8080);           // HTTP
tomcat.getServer().setPort(-1); // Không mở shutdown TCP socket
~~~

Không dùng `tomcat.getServer().setPort(8080)` để đặt HTTP port. Nhầm hai port có thể khiến shutdown listener và Connector xung đột hoặc vô tình lộ cơ chế điều khiển.

## 5. Ví dụ tự chứa: khởi động, chờ và dừng bằng shutdown hook

### 5.1. Đoạn main hoàn chỉnh

Ví dụ dưới đây:

1. Tạo base directory và webroot tạm **chỉ cho lab**.
2. Tạo HTTP Connector ở port 8080, chỉ bind loopback.
3. Không mở shutdown-command TCP port.
4. Đăng ký Servlet `GET /health`.
5. Đăng ký shutdown hook gọi `stop` và `destroy`.
6. Bắt đầu Tomcat và gọi `Server.await()` để giữ host chờ.
7. Dọn lifecycle khi `await` trả về hoặc khi startup gặp lỗi.

~~~java
package com.example;

import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import org.apache.catalina.Context;
import org.apache.catalina.LifecycleException;
import org.apache.catalina.connector.Connector;
import org.apache.catalina.startup.Tomcat;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.logging.Level;
import java.util.logging.Logger;

public final class EmbeddedMain {

    private static final Logger LOG =
            Logger.getLogger(EmbeddedMain.class.getName());

    public static void main(String[] args) throws Exception {
        Path base = Files.createTempDirectory("embedded-base-");
        Path docBase = Files.createDirectories(base.resolve("webroot"));

        Tomcat tomcat = new Tomcat();
        tomcat.setBaseDir(base.toString());
        tomcat.setPort(8080);

        Connector connector = tomcat.getConnector();
        connector.setProperty("address", "127.0.0.1");

        // Không mở cổng TCP dùng để gửi lệnh SHUTDOWN.
        // Server.await() sẽ chờ cho tới khi Server.stopAwait().
        tomcat.getServer().setPort(-1);

        Context ctx = tomcat.addContext("", docBase.toString());

        Tomcat.addServlet(ctx, "health", new HttpServlet() {
            @Override
            protected void doGet(HttpServletRequest request,
                                 HttpServletResponse response)
                    throws IOException {
                response.setContentType("text/plain; charset=UTF-8");
                response.getWriter().println("ok");
            }
        });

        ctx.addServletMappingDecoded("/health", "health");

        AtomicBoolean closing = new AtomicBoolean(false);

        Runnable cleanup = () -> {
            if (!closing.compareAndSet(false, true)) {
                return;
            }

            try {
                tomcat.stop();
            } catch (LifecycleException ex) {
                LOG.log(Level.WARNING, "Tomcat stop failed", ex);
            } finally {
                try {
                    tomcat.destroy();
                } catch (LifecycleException ex) {
                    LOG.log(Level.WARNING,
                            "Tomcat destroy failed", ex);
                }
            }
        };

        Runtime.getRuntime().addShutdownHook(
                new Thread(cleanup, "embedded-tomcat-shutdown"));

        try {
            tomcat.start();
            LOG.info("Embedded Tomcat started on localhost:8080");

            // Chặn main thread; không chặn mọi HTTP worker.
            tomcat.getServer().await();
        } finally {
            // Hữu ích cả khi startup thất bại.
            cleanup.run();
        }
    }
}
~~~

Ví dụ trên minh họa **một instance với một owner**. Trong host thật, cần kiểm soát thêm race giữa shutdown hook và start/stop bằng một lifecycle coordinator có state machine, và chấp nhận rằng cleanup có thể bị rút ngắn nếu OS gửi SIGKILL sau shutdown grace period. Đừng biến shutdown hook thành nơi khởi tạo job dài hoặc phụ thuộc vào các thread mà JVM đang tắt.

### 5.2. Diễn giải timeline

~~~mermaid
sequenceDiagram
    participant O as OS / Operator
    participant M as Main thread
    participant T as Embedded Tomcat
    participant H as JVM shutdown hook
    M->>T: configure base/context/connector
    M->>H: register cleanup hook
    M->>T: start()
    T-->>M: start complete
    M->>T: getServer().await()
    Note over M,T: Main waits, HTTP workers serve requests
    O->>H: SIGTERM / JVM shutdown
    H->>T: stop()
    H->>T: destroy()
    T-->>M: await() can return
    Note over M,H: cleanup guarded against duplicate calls
~~~

Đối với shutdown do signal như SIGTERM trong JVM có shutdown hooks bình thường, JVM sẽ đợi shutdown hook kết thúc (trong giới hạn OS/orchestrator). Main thread **không tự được JVM đợi vô hạn**; vì vậy ví dụ thực hiện stop/destroy **ngay trong hook**, không chỉ `countDown` một latch rồi hy vọng main thread kịp dọn.

### 5.3. Thử GET /health

Khi chạy chương trình:

~~~bash
curl -i http://127.0.0.1:8080/health
~~~

Kết quả kỳ vọng trong lab:

~~~http
HTTP/1.1 200
Content-Type: text/plain;charset=UTF-8

ok
~~~

Header chính xác có thể khác theo Tomcat/JDK/protocol. Không dùng response này để suy ra production readiness; Servlet trên chỉ nói process còn nhận HTTP tại thời điểm đó.

### 5.4. Dừng chương trình

Ở terminal foreground, `Ctrl+C` thường gửi tín hiệu phù hợp để JVM chạy shutdown hooks. Trong systemd/Kubernetes, runtime thường gửi SIGTERM rồi có thể SIGKILL sau grace period.

Không thêm một public endpoint `/shutdown` vào demo để tiện tắt Tomcat: nó tạo đường điều khiển nguy hiểm nếu cấu hình authorization sai.

### 5.5. Temporary directories không tự được xóa

`Files.createTempDirectory` chỉ tạo thư mục. Sau `stop/destroy`, các file trong thư mục lab có thể vẫn còn. Phải có chính sách dọn riêng do host sở hữu, chỉ xóa đường dẫn đã được xác minh là của mình và đã ngừng mọi I/O, không xóa đệ quy một đường dẫn được lấy từ input không tin cậy.

Trong production, dùng base directory/volume rõ ràng, có quyền phù hợp, log retention, phân vùng temp/work và backup policies. Dùng directory tạm trong ví dụ nhằm tránh ghi vào những file cấu hình Tomcat độc lập có sẵn.

## 6. Hiểu chính xác await() trong embedded Tomcat

### 6.1. await() làm gì?

`tomcat.getServer().await()` là lời gọi trên đối tượng `Server`. Implementation `StandardServer.await()` quản lý việc **chờ shutdown signal**, không phải giữ một Java monitor lock để mọi API khác bị block và cũng không phải probe kiểm tra health.

`await()` thường chạy trên main thread của một chương trình Tomcat standalone-style. Nếu host cần tiếp tục vòng lặp event khác, không gọi `await()` trên thread đó.

### 6.2. Ý nghĩa của Server port

Trên StandardServer của Tomcat 11, có các chế độ:

| Server shutdown port | Hành vi của `await()` | Khuyến nghị |
|---|---|---|
| `-1` | Chờ nội bộ, không mở TCP shutdown socket; kết thúc khi `stopAwait()` được gọi trong lifecycle stop | Phù hợp mô hình embedded cần await |
| `-2` | `await()` trả về ngay; **không giữ main thread sống** | Chỉ dùng khi host có cơ chế sống/chờ riêng |
| Số port không âm/hợp lệ | Có thể mở TCP listener và chờ đúng shutdown command | Tránh dùng public socket shutdown trong embedded |
| Port khác không hợp lệ / bind failure | Await có thể thoát/lỗi tùy implementation | Cần log và failure handling |

Mặc định cụ thể của `StandardServer` có thể không khớp giả định của application; vì vậy hãy **đặt tường minh `setPort(-1)`** khi muốn chờ nội bộ mà không mở cổng shutdown. Đây là **port của Server**, không phải HTTP Connector.

### 6.3. Port -1 vẫn cần tín hiệu dừng

Với `setPort(-1)`, `await()` không chờ người dùng gửi chữ `SHUTDOWN` qua socket. Nó tiếp tục chờ cho đến khi lifecycle stop làm cờ stop-await thay đổi và đánh thức thread.

Gọi `Thread.interrupt()` lên await thread **không đồng nghĩa dừng Server**: implementation có thể bắt interrupt rồi tiếp tục đợi nếu cờ `stopAwait` vẫn false. Muốn dừng đúng phải điều khiển lifecycle, không chỉ interrupt.

### 6.4. Port -2 có thể khiến main thoát ngay

Nếu code:

~~~java
tomcat.getServer().setPort(-2);
tomcat.start();
tomcat.getServer().await();
~~~

thì `await()` trả về nhanh và `main()` có thể kết thúc. Không nên dựa vào các request workers của Tomcat để tự giữ JVM sống; phần lớn network worker threads có thể được cấu hình daemon và lifecycle phụ thuộc runtime.

Mô hình `-2` chỉ hợp lý nếu **host đã có vòng chờ hoặc non-daemon lifecycle** riêng, ví dụ service runner hay message loop.

### 6.5. Vì sao không dùng shutdown TCP port?

Server shutdown port truyền thống có thể lắng nghe trên loopback và chờ chuỗi shutdown command. Đó không phải một API quản trị có authentication/TLS đầy đủ. Trên container/hạ tầng hiện đại nên chọn lifecycle được quản lý bởi host/service manager, thay vì mở thêm cổng điều khiển nhạy cảm.

Dù bind `127.0.0.1` cũng chưa phải cơ chế authentication mạnh nếu cùng host/container có process khác không được tin cậy. Đặc biệt, đừng public shutdown port qua LoadBalancer hoặc Docker published ports.

## 7. Tại sao không phải host nào cũng nên gọi await()?

### 7.1. Host có event loop hoặc lifecycle framework riêng

Ví dụ một host quản lý:

- Message broker consumer.
- HTTP server hoặc gRPC server khác.
- Scheduled tasks và background workers.
- Một embedded Tomcat cho admin API.
- Một graphical desktop event loop.
- Spring Boot hoặc một application framework đã quản lý web server.

Nếu gọi `Server.await()` trên main thread trước khi khởi tạo các thành phần còn lại, host sẽ không đi tiếp. Khi đó **Tomcat.start() là một bước**, không phải vòng lặp chính của toàn bộ chương trình.

### 7.2. Hai mô hình hợp lệ

~~~text
Mô hình A — Tomcat giữ vòng chờ:
main -> configure -> start -> Server.await()
                              |
                        stop/destroy từ thread khác/hook

Mô hình B — Host giữ vòng chờ:
main -> configure -> Tomcat.start() -> host event loop / latch
                                |
                     host lifecycle requests stop/destroy
~~~

Không nên gọi đồng thời `Server.await()` và một host latch trên cùng thread một cách thừa thãi. Chỉ có **một thành phần quyết định điểm chờ chính** và một lifecycle owner cho Tomcat.

### 7.3. Không gắn lifecycle vào Servlet request

Một HTTP request handler không phải điểm sở hữu process lifecycle. Đoạn code:

~~~java
@Override
protected void doPost(HttpServletRequest req,
                      HttpServletResponse resp) {
    System.exit(0); // KHÔNG LÀM: kết thúc cả JVM host.
}
~~~

là phản ví dụ. Nếu cần một tác vụ admin, đặt trong control plane bảo mật riêng, truyền shutdown request tới host coordinator, có xác thực/phân quyền/ghi audit và không trực tiếp tắt process trong request worker.

## 8. Cách quản lý dừng từ host: signal và completion

### 8.1. Điều gì được xem là lệnh dừng?

Một host có thể nhận stop từ:

- SIGTERM do systemd, Docker, Kubernetes.
- Explicit application lifecycle signal.
- Đóng console/app UI.
- Điều phối rolling deployment.
- Fatal dependency failure theo policy.
- Supervisor yêu cầu restart.

Các nguồn khác nhau phải đi qua một **đường stop có idempotency**; tránh mỗi nguồn tự gọi `tomcat.stop()` và `destroy()` song song.

### 8.2. CountDownLatch để chờ host signal

Nếu host không muốn dùng `Server.await()`, có thể dùng:

~~~java
CountDownLatch stopSignal = new CountDownLatch(1);

// Thread/host controller đã được ủy quyền:
stopSignal.countDown();

// Thread điều phối:
stopSignal.await();
~~~

Bản thân `CountDownLatch` không dừng Connector và cũng không tự gọi `Tomcat.stop()`. Host phải thực hiện stop/destroy sau khi latch báo hoặc trong owner được chỉ định.

### 8.3. Không chỉ countDown trong shutdown hook

Phản ví dụ:

~~~java
Runtime.getRuntime().addShutdownHook(
    new Thread(stopSignal::countDown));

stopSignal.await();

// Chỉ định dừng Tomcat ở đây là không đủ chắc chắn
// khi JVM đã bắt đầu shutdown.
tomcat.stop();
~~~

Trong JVM shutdown, các hooks được chờ, nhưng JVM **không bảo đảm main thread sẽ kịp hoàn tất cleanup** sau khi được latch đánh thức. Nếu shutdown bắt đầu từ SIGTERM, hook nên trực tiếp thực hiện cleanup cần thiết (có deadline hợp lý) hoặc phối hợp một lifecycle thread mà hook đợi completion.

### 8.4. Tránh shutdown đồng thời

Các nguồn stop cần đi qua primitive như `AtomicBoolean` hoặc state machine `STARTING → RUNNING → STOPPING → STOPPED`. Khi một stop đang chạy, các yêu cầu stop tiếp theo nên **đợi kết quả hoặc trả về một completion signal** tùy giao ước, không âm thầm tạo thêm lần stop.

Ví dụ `AtomicBoolean.compareAndSet` trong phần 5 giúp giảm duplicate calls cho demo, nhưng **không tự bảo đảm caller thứ hai đợi cleanup caller thứ nhất hoàn tất**. Muốn bảo đảm “shutdown hoàn tất”, dùng thêm `CountDownLatch` hoặc `CompletableFuture` completed khi cleanup thực sự kết thúc.

### 8.5. Thread nào thực hiện stop?

Đường stop thường chạy trên host coordinator thread hoặc shutdown hook. Không bắt buộc chạy trên HTTP request thread. Thực thi stop trực tiếp trong request thread đang nằm trong Tomcat có nguy cơ deadlock hoặc tự chờ chính request chưa hoàn tất.

Nếu nghiệp vụ đòi shutdown được khởi xướng qua API, hãy xử lý authorization, trả accepted sớm, và yêu cầu một host coordinator riêng dừng Tomcat **sau** khi request hoàn tất theo policy.
## 9. Host quản lý vòng đời bằng một coordinator riêng

### 9.1. Vì sao cần coordinator?

Trong một host có nhiều thành phần, Tomcat chỉ là một tài nguyên:

~~~text
Host runtime
├── Embedded Tomcat HTTP endpoint
├── Message broker consumers
├── Scheduled workers
├── JDBC DataSource
├── Event loop / job dispatcher
└── Readiness + termination controller
~~~

Host cần phối hợp để các thành phần không làm hỏng nhau khi khởi động và dừng. Nếu Tomcat đã sẵn sàng nhưng database chưa có, host chưa nên bật readiness. Nếu message consumers đang tạo job khi Tomcat bắt đầu đóng, cần quy tắc cho việc xử lý job dở dang.

### 9.2. Một state machine tối thiểu

~~~mermaid
stateDiagram-v2
    [*] --> NEW
    NEW --> STARTING: start requested
    STARTING --> RUNNING: Tomcat started and dependencies ready
    STARTING --> FAILED: start error
    RUNNING --> QUIESCING: termination requested
    QUIESCING --> STOPPING: drain or deadline
    STOPPING --> STOPPED: stop + destroy done
    FAILED --> STOPPING: cleanup
    STOPPED --> [*]
~~~

`QUIESCING` là trạng thái **do host định nghĩa**, không phải một enum bắt buộc trong Catalina `LifecycleState`. Nó thường có nghĩa “không nhận công việc mới, cố hoàn tất việc đang chạy”. Không trộn state này với trạng thái nội bộ của Connector.

### 9.3. Ví dụ coordinator có start/close/awaitStopped

Đây là một phiên bản **giảng dạy** để thể hiện nguyên tắc: một object sở hữu Tomcat, có khóa bảo vệ start/stop, một `CountDownLatch` cho người đợi kết quả và thực hiện `destroy` ngay cả khi `stop` lỗi. Nó giả định host không khởi động lại **cùng instance** sau khi đã close.

~~~java
package com.example;

import org.apache.catalina.LifecycleException;
import org.apache.catalina.startup.Tomcat;

import java.util.Objects;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public final class TomcatLifecycleOwner implements AutoCloseable {

    private final Object lock = new Object();
    private final CountDownLatch stopped = new CountDownLatch(1);
    private final Tomcat tomcat;
    private boolean started;
    private boolean closed;

    public TomcatLifecycleOwner(Tomcat tomcat) {
        this.tomcat = Objects.requireNonNull(tomcat);
    }

    public void start() throws LifecycleException {
        synchronized (lock) {
            if (closed || started) {
                throw new IllegalStateException(
                        "Cannot start a closed/already started Tomcat");
            }
            tomcat.start();
            started = true;
        }
    }

    public boolean awaitStopped(long timeout, TimeUnit unit)
            throws InterruptedException {
        return stopped.await(timeout, unit);
    }

    @Override
    public void close() throws LifecycleException {
        synchronized (lock) {
            if (closed) {
                return;
            }
            closed = true;

            LifecycleException failure = null;

            try {
                if (started) {
                    tomcat.stop();
                }
            } catch (LifecycleException e) {
                failure = e;
            }

            try {
                // Vẫn cố destroy khi stop thất bại.
                tomcat.destroy();
            } catch (LifecycleException e) {
                if (failure == null) {
                    failure = e;
                } else {
                    failure.addSuppressed(e);
                }
            } finally {
                stopped.countDown();
            }

            if (failure != null) {
                throw failure;
            }
        }
    }
}
~~~

**Giới hạn quan trọng của ví dụ:**

- `close()` giữ lock khi stop/destroy, vì vậy caller khác gọi `close` có thể đợi lâu và không được callback kết quả riêng.
- `started` chỉ được đặt true khi `tomcat.start()` trả thành công. Nếu start thất bại, host phải gọi `close()` trong catch/finally để giải phóng instance bị khởi tạo dở.
- `CountDownLatch` ở đây chỉ báo đã chạy qua `close`; nó không cung cấp readiness hoặc trả lại nguyên nhân lỗi stop cho người chờ.
- Đây chưa phải giải pháp deadline/cancel cho tất cả các resources khác ngoài Tomcat. Production coordinator nên có trạng thái rõ hơn và metric cho thời gian dừng.

### 9.4. Host gọi start, làm việc rồi close

Một host có thể sử dụng:

~~~java
TomcatLifecycleOwner owner =
        new TomcatLifecycleOwner(configuredTomcat);

try {
    owner.start();

    // Tiếp tục khởi tạo message consumers, scheduler...
    // Hoặc giao quyền điều khiển cho host run loop.
    hostEventLoop.run();
} finally {
    owner.close();
}
~~~

`configuredTomcat` và `hostEventLoop` là những object **đã được host tạo từ trước**; đây là ví dụ tích hợp lifecycle, không phải một chương trình tự chứa.

Cách này không dùng `Server.await()`. Host vẫn có thread hoặc event loop riêng đảm bảo process sống đúng mong muốn.

### 9.5. Nếu muốn đợi stop signal nhưng không dùng await()

Có thể thiết kế:

~~~java
CountDownLatch stopRequested = new CountDownLatch(1);

try {
    owner.start();

    // Host control-plane có thể gọi stopRequested.countDown()
    // sau khi nhận stop event hợp lệ.
    stopRequested.await();
} finally {
    owner.close();
}
~~~

Mẫu trên đúng khi `stopRequested` được kích hoạt bởi một host thread **trong lúc JVM đang chạy bình thường**. **Không** chỉ countDown latch trong shutdown hook rồi hy vọng `finally` của main hoàn tất; hook phải gọi `owner.close()` trực tiếp hoặc đợi một coordinator thread hoàn tất trong giới hạn được phép.

### 9.6. Khi start và stop đến cùng lúc

Ví dụ một process vừa nhận SIGTERM khi Tomcat còn ở `STARTING`. Nếu cả startup thread và shutdown hook đồng thời thao tác lifecycle mà không phối hợp, có thể xảy ra:

- Tomcat init/Connector binding đang chạy thì stop can thiệp.
- Host đánh dấu ready dù request stop đã được phát.
- `destroy()` được gọi trên component chưa khởi tạo xong.
- Phát sinh `LifecycleException` và orphaned resources.

Lock/state machine hoặc một single-threaded lifecycle executor sẽ quyết định thứ tự. Trong ví dụ coordinator, `start()` và `close()` cùng dùng một lock: stop chờ cho startup hoàn tất hoặc thất bại trước khi bắt đầu cleanup.

## 10. Phân biệt shutdown hook, lệnh stop và sự kết thúc JVM

### 10.1. Shutdown hook là gì?

Java `Runtime.addShutdownHook(Thread)` đăng ký một thread sẽ được JVM khởi chạy khi JVM thực hiện **orderly shutdown**, ví dụ từ SIGTERM hoặc `System.exit` theo cơ chế hỗ trợ của JVM.

Hook không phải tín hiệu được bảo đảm khi process bị `SIGKILL`, kernel OOM kill, hardware failure hoặc một số trường hợp crash nghiêm trọng.

### 10.2. Không dựa vào thứ tự giữa nhiều hooks

Nếu host và nhiều thư viện cùng đăng ký shutdown hooks, JVM không hứa rằng hook A chạy xong trước hook B. Chúng có thể chạy đồng thời. Ví dụ nguy hiểm:

~~~text
Hook A: close DataSource
Hook B: stop Tomcat while requests still query DB
~~~

Nếu cần thứ tự chính xác, để **một owner** điều phối dừng HTTP nhận request mới, drain, stop app workers, sau đó đóng DB/broker theo dependency graph. Không chia thứ tự bắt buộc giữa các shutdown hooks không liên kết.

### 10.3. Hook có thể chạy khi start thất bại

Đăng ký hook trước khi `tomcat.start()` có nghĩa hook vẫn có thể chạy nếu startup throw exception và JVM bắt đầu shutdown. Cleanup phải chịu được trạng thái chưa fully started, đồng thời host catch/finally cũng phải dọn nếu ứng dụng bắt lỗi và tiếp tục chạy thay vì để process exit.

### 10.4. Điều gì xảy ra khi gọi System.exit?

`System.exit(status)` bắt đầu shutdown **cả JVM**. Dùng nó ở một Servlet, library hoặc host component con là rủi ro vì những service khác cùng process cũng sẽ chết.

Thay vào đó, phát một sự kiện stop lên lifecycle owner. Host có thể tự quyết định exit code của chương trình **sau khi cleanup hoàn tất**. Không dùng `Runtime.halt` như cách dừng thông thường; nó có thể bỏ qua shutdown hooks.

### 10.5. SIGTERM và SIGKILL

| Tín hiệu/điều kiện | Cơ chế thường thấy | Host nên làm |
|---|---|---|
| SIGTERM | JVM bắt đầu orderly shutdown nếu môi trường hỗ trợ | Chạy shutdown hook, ngừng nhận mới, cleanup trong deadline |
| Ctrl+C | Gửi interrupt signal thích hợp đến foreground process | Giữ cleanup path nhất quán |
| SIGKILL | Kernel kết thúc tiến trình ngay | Không trông đợi Java finally/hook |
| OOMKilled | Kernel/cgroup kill do memory pressure | Điều tra memory limit/heap/native; có thể không có dump/hook |
| Service stop API | Host nhận lệnh khi JVM còn sống | Gọi lifecycle owner, chờ completion và quyết định exit |
| JVM fatal error | Process có thể crash | Chỉ có diagnostics nếu JVM/OS kịp ghi |

Không kết luận shutdown hook luôn có cơ hội chạy chỉ vì orchestrator đã gửi termination signal; có thể image entrypoint xử lý signal không đúng hoặc grace period quá ngắn.

## 11. Graceful shutdown không phải chỉ gọi stop()

### 11.1. Khái niệm quiesce và drain

**Quiesce** là ngăn công việc mới đi vào một thành phần. **Drain** là cố hoàn tất công việc đã chấp nhận, trong thời hạn được định trước. Sau đó mới stop/destroy.

Một kế hoạch cấp host:

~~~mermaid
flowchart TD
    A[SIGTERM / host stop request] --> B[Mark readiness false]
    B --> C[Stop new work at ingress/consumers]
    C --> D[Drain active requests and background tasks]
    D --> E{Drain before deadline?}
    E -->|Yes| F[Stop Tomcat and owned resources]
    E -->|No| G[Cancel/timeout remaining safely]
    G --> F
    F --> H[Destroy Tomcat]
    H --> I[Report shutdown completion]
~~~

Thứ tự tương đối của HTTP và các dependency cần được thiết kế riêng; có thể phải giữ DB/Broker sống **đến khi requests đang chạy hoàn tất**. Không đóng mọi resource tùy tiện ngay khi nhận SIGTERM.

### 11.2. Pause Connector có tác dụng gì?

Tomcat `Connector.pause()` được dùng để ngừng tiếp nhận/xử lý kết nối mới theo semantics của protocol handler, trước khi shutdown toàn bộ:

~~~java
Connector connector = tomcat.getConnector();
connector.pause();

// Host đợi in-flight work/drain theo time budget.
tomcat.stop();
tomcat.destroy();
~~~

Đây là **sơ đồ thao tác**, không phải lời cam kết rằng mọi HTTP/2 stream, keep-alive, WebSocket hoặc request đã tồn tại sẽ tự drain xong ngay sau `pause()`. Cần kiểm tra hành vi thực tế theo Connector protocol và phiên bản, đồng thời hạn chế ingress ở proxy/LB.

### 11.3. Readiness khác liveness

Readiness nên được chuyển sang **not ready** khi host bắt đầu shutdown, để ingress hoặc orchestrator ngừng đưa lưu lượng mới tới instance. Liveness vẫn có thể phản ánh process còn chạy trong giai đoạn drain, tùy policy.

Không đóng ngay một endpoint liveness khiến hệ thống vội restart/kill instance giữa chừng. Đặt readiness và shutdown sequencing theo behavior của nền tảng triển khai.

### 11.4. Active requests và async requests

Một request có thể đang:

- Chạy đồng bộ trong Servlet.
- Chờ `AsyncContext` và sẽ hoàn thành sau đó.
- Streaming response lớn.
- Ghi SSE hoặc đang dùng HTTP/2 streams.
- Thực hiện DB transaction hoặc external API call.

`Tomcat.stop()` không phải cơ chế để ứng dụng tự động rollback mọi business operation đã start. Các task phải có timeout, cancellation/idempotency và shutdown coordination riêng.

### 11.5. WebSocket đóng như thế nào?

WebSocket sessions sống lâu, không giống một HTTP request JSON ngắn. Khi shutdown nên:

- Ngừng chấp nhận kết nối WebSocket mới.
- Thông báo drain/reconnect policy cho peer khi cần.
- Close sessions với close code/reason phù hợp, không lộ internals.
- Hạn chế send queue, đợi hoặc loại pending messages theo SLA.
- Dọn per-session buffers, subscriptions và references.
- Nếu business events cần bảo đảm delivery, lưu state và resume cursor ở durable store.

Không đợi vô hạn tất cả WebSocket clients tự ngắt: graceful shutdown phải có deadline và cách đóng connection còn lại.

### 11.6. “Graceful” cần time budget

Ví dụ một tổng deadline 30 giây cho stop tại container:

| Giai đoạn | Ngân sách minh họa |
|---|---:|
| Mark not ready + ingress propagation | 3 giây |
| Drain HTTP/background work | 15 giây |
| Stop Tomcat + other resources | 8 giây |
| Reserve margin | 4 giây |

Các con số chỉ minh họa; phải đo thực tế. Không đặt deadline shutdown dài hơn grace period của orchestrator, rồi hy vọng SIGKILL sẽ chờ.

## 12. Đối phó lỗi khởi động và rollback

### 12.1. Không phải start() thất bại đều giống nhau

Các lỗi phổ biến:

- HTTP port bị process khác chiếm.
- Không có quyền bind vào địa chỉ/port hoặc directory.
- docBase không tồn tại/sai permissions.
- WAR deployment lỗi, thiếu library hoặc Servlet initializer.
- TLS keystore/certificate không hợp lệ.
- Listener/filter/Servlet init ném exception.
- Database/backend chưa sẵn sàng khi application init.
- Xung đột dependencies hoặc version `javax`/`jakarta`.

Một số lỗi có thể được ghi log bởi component thay vì ngay lập tức ném ra caller, tùy `throwOnFailure` và lifecycle policy. Vì vậy cần kết hợp **trạng thái và kiểm tra request thực tế**, không chỉ tin `start()` trả về.

### 12.2. Cleanup trong catch/finally

Ví dụ pattern cho một instance:

~~~java
Tomcat tomcat = createConfiguredTomcat();

try {
    tomcat.start();
    verifyReadiness();
    runHostUntilStop();
} catch (Exception startupOrRuntimeFailure) {
    logFailure(startupOrRuntimeFailure);
    throw startupOrRuntimeFailure;
} finally {
    try {
        tomcat.stop();
    } catch (LifecycleException stopFailure) {
        logFailure(stopFailure);
    } finally {
        try {
            tomcat.destroy();
        } catch (LifecycleException destroyFailure) {
            logFailure(destroyFailure);
        }
    }
}
~~~

`createConfiguredTomcat`, `verifyReadiness`, `runHostUntilStop` và `logFailure` là **pseudocode helpers** của host; đoạn trên dùng để giải thích cleanup ordering. Nếu có shutdown hook cũng gọi cleanup, phải đi qua một coordinator idempotent, không chạy hai đoạn finally/stop đồng thời không khóa.

### 12.3. Tránh retry cùng object đã destroy

Khi `Tomcat.destroy()` đã chạy, object này không còn được dùng để `start()` lại. Nếu chính sách host muốn retry:

1. Phân loại lỗi có transient hay do cấu hình cố định.
2. Dọn object cũ.
3. Tạo một Tomcat instance **mới** và base dir/config hợp lệ.
4. Bảo đảm port cũ/threads/resources đã được nhả.
5. Backoff và giới hạn số lần retry.
6. Không làm ready cho đến khi integration checks đạt.

Không retry vô hạn lỗi TLS keystore hoặc port conflict và che lỗi gốc.

### 12.4. Khởi động nhiều thành phần có dependency

Nếu host cần DB, broker và Tomcat:

~~~text
Validate config -> Initialize DB pool -> Init broker client
      -> Configure Tomcat -> Start Tomcat
      -> Verify app readiness -> Mark READY
~~~

Ở shutdown cần cân nhắc reverse dependency order:

~~~text
Mark NOT READY -> Stop accepting work -> Drain requests
      -> Stop/destroy Tomcat -> Close DB/broker clients
~~~

Một app có thể cần đổi thứ tự tùy cách business tasks hoạt động. Điều quan trọng là **định nghĩa thứ tự theo dependency graph**, không theo vị trí ngẫu nhiên của shutdown hooks.

### 12.5. Khi readiness không đạt sau start

Một host nên có deadline. Ví dụ: chờ dependency health trong giới hạn, nếu quá hạn → fail startup, stop/destroy Tomcat và báo process exit non-zero. Không để một process đã mở HTTP port nhưng chưa bao giờ phục vụ nghiệp vụ mà vẫn báo healthy vô hạn.

## 13. Vòng đời Servlet, Context và application resources

### 13.1. Catalina lifecycle khác application lifecycle

Khi Tomcat start, Context có thể gọi:

- `ServletContainerInitializer` nếu dùng chế độ webapp deployment thích hợp.
- `ServletContextListener.contextInitialized`.
- Các filters và load-on-startup servlets.
- Session manager, resources, app classloader.
- Servlet init methods theo cấu hình.

Khi stop, Context sẽ hủy các thành phần có lifecycle tương ứng. Tuy nhiên, nếu ứng dụng **tự tạo thread, executor, timer hoặc native handles** mà không đăng ký cleanup, Tomcat không thể bảo đảm dọn toàn bộ chúng chỉ bằng `destroy()`.

### 13.2. ServletContextListener làm gì?

Ví dụ:

~~~java
import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;

public final class ApplicationLifecycleListener
        implements ServletContextListener {

    @Override
    public void contextInitialized(ServletContextEvent event) {
        // Tạo resources do webapp sở hữu nếu phù hợp.
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        // Hủy resources của webapp theo policy.
    }
}
~~~

Listener này cần được **đăng ký** qua `web.xml`, annotation hoặc code/framework phù hợp; chỉ khai báo class không đủ. Nó phục vụ lifecycle của **Context/webapp**, không phải thay thế lifecycle owner của **Tomcat Server**.

### 13.3. Background tasks và cleanup

Nếu app dùng `ExecutorService` tự tạo:

~~~java
ExecutorService workers = Executors.newFixedThreadPool(4);

// Khi dừng:
workers.shutdown();

if (!workers.awaitTermination(10, TimeUnit.SECONDS)) {
    workers.shutdownNow();
}
~~~

Đây là pattern giản lược, cần catch `InterruptedException`, restore interrupt và thiết kế các tasks có thể dừng/cancel an toàn. Không đặt một infinite loop không nhận interruption trong executor rồi kỳ vọng `shutdownNow()` giải quyết tất cả.

### 13.4. JDBC, JNDI và caches

`Tomcat.enableNaming()` cần khi muốn dùng JNDI naming theo mô hình của Tomcat embedding; JNDI không tự bật chỉ vì đã có `Tomcat` object. Với application-owned DataSource, host phải xác định ai tạo và ai close. Không để ServletContextListener đóng một shared datasource vẫn còn được service khác trong JVM sử dụng.

Caches, scheduled refreshers và thread locals cần cleanup để tránh retaining old classloaders. Nếu ứng dụng thường reload contexts, giám sát Metaspace, thread count và instance references qua nhiều vòng start/stop.

### 13.5. Cleanup cần idempotent

`contextDestroyed` và host shutdown hooks có thể cùng tiến vào cleanup path nếu tổ chức lifecycle chưa rõ. Hãy để mỗi resource **một owner** đóng một lần, hoặc dùng guard an toàn. Nhưng phải tránh biến một `AtomicBoolean` thành lý do bỏ qua việc đợi closure hoàn tất trong caller thứ hai.

## 14. Shutdown trong Docker, Kubernetes và systemd

### 14.1. Java phải nhận signal đúng

Trong container, cách khởi chạy ảnh hưởng tín hiệu. Một Dockerfile dạng shell thực thi `java` không dùng `exec` có thể khiến một shell đứng ở PID 1 và việc chuyển SIGTERM tới JVM không đúng như dự kiến.

Ví dụ entrypoint trực tiếp:

~~~dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY app.jar /app/app.jar

EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

Đây là **snippet vận hành**, chưa có user không đặc quyền, hardening, health checks, volume hoặc TLS. Ứng dụng phải đóng gói đúng dependencies để `java -jar` chạy được, và phải có shutdown hook/lifecycle handler.

### 14.2. Kubernetes termination lifecycle

Một luồng điển hình:

~~~text
Pod marked terminating
    |
    | endpoint/ingress routing begins update
    v
preStop hook (nếu cấu hình)
    |
    v
SIGTERM to container main process
    |
    v
JVM shutdown hook / host coordinator
    |
    v
Quiesce + drain + stop + destroy
    |
    v
Exit before termination grace expires
~~~

Đừng giả định mọi môi trường có chính xác cùng thứ tự/timing theo millis. Kubernetes có quy tắc riêng cho preStop/grace period và routing propagation; cần kiểm tra cấu hình cluster/proxy/runtime cụ thể.

### 14.3. terminationGracePeriodSeconds

Ví dụ excerpt:

~~~yaml
spec:
  terminationGracePeriodSeconds: 45
  containers:
    - name: tomcat
      image: example/embedded-tomcat:1.0
      ports:
        - containerPort: 8080
~~~

`45` giây là ví dụ. Grace period phải đủ cho actual shutdown path và preStop, đồng thời không quá dài tới mức rollout nghẽn. Nếu quá hạn, runtime có thể cưỡng bức kill, làm mất cơ hội cleanup.

### 14.4. preStop không thay shutdown hook

Một preStop hook có thể phục vụ delay ngắn để ingress kịp rút route hoặc gọi host control plane, nhưng **không thay thế** việc ứng dụng xử lý SIGTERM và dọn tài nguyên đúng cách. Đừng phụ thuộc hoàn toàn vào preStop để hoàn tất DB transaction hoặc clean up Tomcat.

### 14.5. systemd

Một systemd service có thể dùng:

~~~ini
[Service]
User=app
WorkingDirectory=/srv/app
ExecStart=/usr/bin/java -jar /srv/app/app.jar
Restart=on-failure
TimeoutStopSec=45
KillSignal=SIGTERM
~~~

Đoạn này không phải unit hoàn chỉnh. `TimeoutStopSec` kiểm soát deadline service stop theo systemd; host shutdown phải hoàn tất trong giới hạn. Không để một script wrapper giấu Java PID hoặc giữ SIGTERM mà không chuyển nó cho process.

### 14.6. Graceful shutdown không bảo đảm business delivery

Dù Tomcat stop sạch, một client có thể đã nhận response nhưng server chưa nhận ACK nghiệp vụ (hoặc ngược lại). Đối với jobs/messages quan trọng, cần transaction, idempotency, checkpoint và replay. `stop()` giải quyết lifecycle resource, không thay cơ chế đảm bảo delivery.
## 15. Readiness và liveness trong host

### 15.1. Start thành công không đồng nghĩa ready

`GET /health` trả 200 chỉ chứng minh endpoint có thể phản hồi tại thời điểm được gọi, không chứng minh JDBC/broker/caches hoặc nghiệp vụ đã sẵn sàng.

| Signal | Câu hỏi | Khi shutdown |
|---|---|---|
| Liveness | Process/runtime còn hoạt động? | Không restart sớm trong drain nếu không cần |
| Readiness | Instance có thể nhận công việc mới? | Chuyển false trước drain |
| Startup | Initialization ban đầu xong chưa? | Không mark ready khi dependency lỗi |
| Host state | STARTING/READY/QUIESCING/STOPPED? | Dùng để bảo vệ luồng nhận work |
| Connector bind | Socket HTTP đã thật sự mở? | Xác minh port và synthetic request |

### 15.2. Host sở hữu readiness

~~~java
AtomicBoolean acceptingBusinessWork =
        new AtomicBoolean(false);

// Sau khi Tomcat start và business dependencies sẵn sàng:
acceptingBusinessWork.set(true);

// Khi có stop request:
acceptingBusinessWork.set(false);
~~~

Readiness Servlet có thể trả 200/503 theo state và dependency checks. Nhưng ingress có propagation delay, request mới vẫn có thể tới ngay sau khi ready false. Vì vậy cần quiesce/drain có deadline, không đóng ngay tất cả DB resources.

## 16. Logging, metrics và LifecycleListener

### 16.1. Ghi các mốc trạng thái

~~~text
host_state=STARTING startup_id=run-42
connector_http=BOUND local_port=8080
tomcat_state=STARTED
host_state=READY
host_state=QUIESCING reason=SIGTERM
http_inflight=12
http_inflight=0
tomcat_state=STOPPING
tomcat_state=DESTROYED
host_state=TERMINATED shutdown_ms=1200
~~~

Đây là log format do host tự thiết kế, không phải log chuẩn mà Tomcat tự sinh. Dùng `System.nanoTime()` để đo elapsed time, wall-clock để correlate events qua nhiều nodes.

~~~java
long startNs = System.nanoTime();
tomcat.start();
long durationMs = TimeUnit.NANOSECONDS.toMillis(
        System.nanoTime() - startNs);
~~~

### 16.2. Metrics quan trọng

| Metric | Mục đích |
|---|---|
| Startup duration và failure count | Phát hiện config/deployment regression |
| Readiness transitions | Khớp với trạng thái ingress |
| Shutdown duration | So với termination grace |
| Open HTTP requests, WebSocket sessions | Theo dõi drain |
| Tomcat Executor thread count | Nhận biết deadlock/leak |
| JDBC active/wait counts | Phát hiện shutdown kẹt dependency |
| Connector bind errors | Xác minh socket khởi động |
| Cleanup failure count | Xác định resources chưa giải phóng |

Host có thể thêm Catalina lifecycle listener:

~~~java
tomcat.getServer().addLifecycleListener(event -> {
    String type = event.getType();
    // Ghi event/state theo chính sách của host.
});
~~~

Listener cần ngắn gọn, tránh gọi stop đệ quy và tránh blocking I/O trong callback; nó bổ sung observability, **không** thay thế lifecycle owner.

## 17. Khi framework đã quản lý Embedded Tomcat

### 17.1. Spring Boot

Spring Boot servlet application thường dùng Tomcat web-server factory và application context để quản lý lifecycle, readiness và graceful shutdown. Không tạo thêm `new Tomcat()` để phục vụ cùng một ứng dụng nếu framework đã tạo web server, trừ khi có thiết kế multi-server có chủ đích.

Không gọi `Server.await()` trong `@Bean` initialization hoặc framework startup callback vì có thể block startup thread. Dùng framework lifecycle hooks, Actuator và properties tương ứng.

### 17.2. Phân biệt ownership

| Cách chạy | Lifecycle owner |
|---|---|
| Plain Java `new Tomcat()` | Host code/coordinator |
| Spring Boot embedded server | Spring ApplicationContext/WebServer |
| External standalone Tomcat + WAR | Catalina bootstrap/system service |

Nếu cần quản lý nhiều services, host có thể định nghĩa abstraction:

~~~java
interface HostService {
    void start() throws Exception;
    void quiesce();
    void stop() throws Exception;
    boolean isReady();
}
~~~

Mỗi adapter chịu trách nhiệm một resource; coordinator quyết định thứ tự theo dependency graph. Dừng HTTP Connector không tự hoàn tất broker jobs, database transactions hoặc business acknowledgments.

## 18. Race conditions và deadlocks

### 18.1. Không dừng Tomcat ngay từ Servlet request

~~~text
Request worker -> receives /admin/shutdown
              -> calls tomcat.stop()
              -> Tomcat shutdown waits for active request threads
              -> current request is still active
~~~

Có nguy cơ tự chờ và timeout. Nếu buộc phải có API stop, xác thực và phân quyền nghiêm ngặt, trả lời request rồi gửi stop event tới host coordinator **trên thread khác**.

### 18.2. Hai shutdown hooks không có thứ tự đảm bảo

Ví dụ Hook A đóng DataSource còn Hook B đợi Servlet task sử dụng DataSource. Vì JVM có thể chạy hooks song song, ứng dụng dễ kẹt hoặc thất bại. Tốt hơn một lifecycle coordinator dừng theo dependency graph và có deadline.

### 18.3. Duplicate stop request

~~~text
SIGTERM + internal stop command
         |
         v
One idempotent coordinator
         |
         v
Stop -> Destroy -> Completion
~~~

Caller thứ hai không được tự gọi destroy chồng lên lần stop đầu. Nếu caller cần bảo đảm shutdown hoàn tất, expose completion latch/future chứ không chỉ trả “stop requested”.

### 18.4. Interrupt không tự kết thúc await(-1)

Với StandardServer port `-1`, việc interrupt thread đang chờ có thể chỉ làm `await()` tiếp tục kiểm tra `stopAwait`, không tự dừng server. Gọi `tomcat.stop()` theo lifecycle từ coordinator khác, rồi `destroy()`; không coi `Thread.interrupt()` là shutdown protocol.

### 18.5. Stop tới khi STARTING

Cần serialize startup/stop qua lock/state machine. Một stop request khi Tomcat đang bind Connector nên trở thành pending stop hoặc được xử lý sau khi start hoàn tất/fail, chứ không gọi destroy đồng thời trên cùng object.

### 18.6. Cancellation không bảo đảm mọi task dừng

`Future.cancel(true)`/`Thread.interrupt` chỉ hiệu quả nếu task và library hợp tác. Cấu hình timeouts ở JDBC, external HTTP client, Servlet async và broker APIs để shutdown không chờ vô hạn.

## 19. Kiểm thử start–request–stop trong CI

### 19.1. Dùng HTTP port 0 để tránh xung đột

~~~java
Tomcat testTomcat = new Tomcat();
testTomcat.setBaseDir(testBaseDir.toString());
testTomcat.setPort(0);

Connector connector = testTomcat.getConnector();
connector.setProperty("address", "127.0.0.1");

// Register Context and Servlet before start.
testTomcat.start();

int actualPort = connector.getLocalPort();
~~~

`testBaseDir` là `Path` đã được test setup tạo. `getLocalPort()` đọc cổng được OS chọn sau khi bind. Không giả định port đó bằng 0 sau startup.

### 19.2. Test skeleton gửi HTTP request

~~~java
Tomcat testTomcat = createConfiguredTomcat(0);

try {
    testTomcat.start();
    int port = testTomcat.getConnector().getLocalPort();

    HttpClient client = HttpClient.newHttpClient();
    HttpRequest request = HttpRequest.newBuilder(
            URI.create("http://127.0.0.1:" + port + "/health"))
            .GET()
            .timeout(Duration.ofSeconds(3))
            .build();

    HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString());

    assertEquals(200, response.statusCode());
    assertTrue(response.body().contains("ok"));
} finally {
    try {
        testTomcat.stop();
    } finally {
        testTomcat.destroy();
    }
}
~~~

`createConfiguredTomcat`, JUnit assertions và imports là test setup cụ thể, không phải code độc lập hoàn chỉnh. Một test nên **không gọi `Server.await()` trên test thread**, vì nó phải tự start/request/stop.

### 19.3. Lặp nhiều lifecycle cycles

~~~text
Cycle 1: create A -> start -> HTTP request -> stop -> destroy
Cycle 2: create B -> start -> HTTP request -> stop -> destroy
~~~

Không reuse instance A đã destroy. Test nhiều cycles giúp phát hiện thread leak, classloader retention, port lock và static registries còn sót.

### 19.4. Failure injection trong lab

1. Chiếm HTTP port trước khi start.
2. Dùng docBase không tồn tại/không truy cập được.
3. Servlet init ném exception.
4. Gửi stop khi start đang chạy.
5. Gửi hai stop requests đồng thời.
6. Thử HTTP request chậm/Servlet async/WebSocket đang mở lúc dừng.
7. Thử readiness false vì backend unavailable.
8. Một cleanup stage thất bại nhưng các stage sau vẫn phải được thử.
9. Thử SIGTERM trong startup và khi đã ready.
10. Kiểm tra số threads/FDs và session registry trước/sau stop.

Không inject lỗi trên production mà không có phê duyệt và kế hoạch rollback.
## 20. Troubleshooting theo triệu chứng

| Triệu chứng | Nguyên nhân có thể | Cách xác minh và xử lý |
|---|---|---|
| `start()` trả về nhưng không vào 8080 | Chưa gọi `getConnector()`, hoặc Connector lỗi bind bị log | Kiểm tra Connector, local port, logs và synthetic request |
| `Address already in use` | HTTP port bị process khác chiếm | Xác định socket owner, dùng port 0 trong test |
| `Connection refused` trong Kubernetes | Connector bind loopback trong Pod | Chọn address theo topology và firewall |
| `404 /health` | Context path hoặc Servlet mapping sai | Kiểm tra `addContext`, `addServletMappingDecoded` |
| Filters/listeners không chạy như WAR | Dùng `addContext` tối giản | Dùng `addWebapp` hoặc đăng ký thành phần rõ ràng |
| JSP không xử lý | Thiếu Jasper/dependencies hoặc defaults | Kiểm tra embed Jasper và webapp defaults |
| Main kết thúc sớm | Không có host-owned wait hoặc `await()` trả nhanh | Kiểm tra Server port `-2`, host loop |
| Main treo trong await | Chưa có lifecycle stop signal | Gọi stop từ coordinator, không chỉ interrupt |
| Shutdown port bị mở ngoài ý muốn | `Server` port vẫn là số dương | Đặt `setPort(-1)` và không public listener |
| `stop()` gọi hai lần | Hook và host loop cùng dừng | Dùng một lifecycle owner/idempotency |
| `destroy()` thất bại | Lỗi lifecycle hoặc resource chưa dừng | Ghi exception và suppressed errors |
| JVM còn sống sau stop | App-managed non-daemon threads | Thread dump, scheduler/Executor cleanup |
| Metaspace/thread count tăng qua test cycles | Webapp classloader/ThreadLocal leak | Quan sát nhiều vòng start/stop |
| Host ready trước app | `start()` không gắn dependency checks | Readiness app + connector checks |
| SIGTERM không kích hoạt hook | PID1/wrapper signal forwarding hoặc bị SIGKILL | Container entrypoint, events, grace period |
| Bị kill khi đang drain | Grace period quá ngắn | Đo shutdown duration, sửa deadlines |
| 503 tăng trong rolling deploy | Ingress propagation/drain timing | Readiness false trước stop, quan sát proxy |
| Request admin shutdown bị kẹt | Stop trên chính HTTP request worker | Giao stop cho coordinator bên ngoài |
| Event mất khi stop | Chưa có checkpoint/ACK/idempotency | Durable store, retry/resume policy |
| Port còn mở sau lỗi start | Instance cũ hoặc lỗi chỉ được log | PID/port owner, Connector state |
| Thư mục temp/work tăng | Không dọn owned paths hoặc classloader leak | Storage retention và cleanup |

### 20.1. Khi process không chịu thoát

Thực hiện theo thứ tự:

1. Xác nhận host đang `QUIESCING`, `STOPPING` hay còn `RUNNING`.
2. Xem shutdown hook có thực sự chạy không.
3. Kiểm tra `tomcat.stop()` đã được gọi và có exception không.
4. Xem HTTP requests, Servlet async, SSE/WebSocket sessions còn chờ.
5. Đọc thread dump được phép để xác định non-daemon threads/locks.
6. Kiểm tra outbound queue, JDBC query hoặc HTTP client thiếu timeout.
7. Xem các app-managed executors, timers, JDBC/broker clients còn sống.
8. Kiểm tra grace period của systemd/Kubernetes và SIGKILL events.
9. Đảm bảo `destroy()` đã được thử sau stop.
10. Không dùng `Runtime.halt()` để “sửa” tình trạng chưa biết nguyên nhân.

## 21. Bài thực hành theo cấp độ

### 21.1. Cấp 1 — Embedded HTTP server tối thiểu

1. Tạo Java 17 project có `tomcat-embed-core` phù hợp.
2. Tạo base directory và docBase đã tồn tại.
3. Đăng ký Servlet `GET /health` tại root Context.
4. Gọi `tomcat.setPort(8080)` và `getConnector()`.
5. Đặt `tomcat.getServer().setPort(-1)`.
6. Gọi `start()` và `Server.await()`.
7. Dùng `curl -i http://127.0.0.1:8080/health`.
8. Dừng bằng Ctrl+C/SIGTERM và đọc shutdown logs.

**Đạt** khi giải thích được HTTP port khác shutdown port và `await()` chỉ là cơ chế chờ.

### 21.2. Cấp 2 — Host-owned lifecycle

1. Tách cấu hình Tomcat vào một factory.
2. Tạo một `TomcatLifecycleOwner`.
3. Host dùng event loop/latch để chờ lệnh stop.
4. Không gọi `Server.await()` trên event loop của host.
5. Gửi stop request từ host controller hợp lệ.
6. Gọi stop/destroy và đợi completion.
7. Thử duplicate stop và kiểm tra không chạy cleanup trùng.

**Đạt** khi một owner xử lý start/stop an toàn và callers nhận được trạng thái kết thúc.

### 21.3. Cấp 3 — Startup failure

1. Chiếm port 8080 trong lab.
2. Thử khởi động, ghi rõ lỗi bind/readiness.
3. Dọn instance thất bại.
4. Tạo Tomcat object **mới** với port 0.
5. Xác minh HTTP request thành công.
6. Stop/destroy.
7. Quan sát threads, sockets, temp và context state.

**Đạt** khi không tạo zombie server, không retry vô hạn lỗi cấu hình.

### 21.4. Cấp 4 — Graceful shutdown

1. Tạo request chậm có timeout hữu hạn trong staging.
2. Gửi request rồi bắt đầu host shutdown.
3. Chuyển readiness false, ngừng nhận công việc mới.
4. Drain request và background tasks theo deadline.
5. Nếu quá deadline, áp dụng cancellation policy.
6. Dừng WebSocket/async sessions nếu ứng dụng dùng.
7. Gọi `stop()`, `destroy()`.
8. So request outcomes với log và shutdown duration.
9. Lặp lại khi có SIGTERM/rolling deployment.

**Đạt** khi giải thích được request nào hoàn tất, request nào bị hủy và vì sao; không để shutdown treo vô hạn.

## 22. Runbook khởi động và kết thúc Embedded Tomcat

### 22.1. Trước khi khởi động

- Kiểm tra Tomcat/JDK artifact versions, namespace Jakarta và packaging.
- Xác minh base directory, docBase, permissions, free disk.
- Kiểm tra HTTP port/address và TLS/proxy topology.
- Chọn **một lifecycle owner** và một cơ chế await/wait.
- Xác định readiness/liveness, startup timeout, shutdown deadline.
- Lập danh sách app-owned executors, JDBC/broker resources và cleanup.
- Không mở public shutdown TCP port hoặc admin stop endpoint.
- Thiết lập startup/shutdown logs và correlation ID.

### 22.2. Trong quá trình start

1. Validate cấu hình host.
2. Tạo Tomcat và đặt base directory trước.
3. Tạo Context/Servlet/Filters hoặc deploy webapp phù hợp.
4. Đảm bảo HTTP Connector được tạo và cấu hình.
5. Đặt Server shutdown port rõ ràng.
6. Gọi `start()`, thu error/state.
7. Xác minh HTTP port đã thực sự bind và app dependencies ready.
8. Chỉ mark READY sau application readiness pass.
9. Vào `Server.await()` hoặc host event loop theo mô hình đã chọn.

### 22.3. Trong quá trình stop

1. Ghi stop reason/start time.
2. Chuyển READY sang QUIESCING.
3. Giảm ingress và ngừng nhận task nghiệp vụ mới.
4. Drain in-flight work đến deadline.
5. Đóng WebSocket/subscriptions và app executors theo policy.
6. Gọi `tomcat.stop()`.
7. Trong finally, thử `tomcat.destroy()`.
8. Dọn resources của host theo dependency order.
9. Ghi success/failure, suppressed exceptions và shutdown duration.
10. Không reuse Tomcat object đã destroy; nếu muốn restart tạo instance mới.

## 23. Checklist production

1. Host xác định rõ một owner của Embedded Tomcat.
2. Không tạo Tomcat thứ hai vô tình khi Spring Boot/framework đã quản lý.
3. Có base directory phù hợp, có quyền riêng và được dọn theo policy.
4. Phân biệt programmatic `addContext` với full-webapp `addWebapp`.
5. HTTP Connector được tạo bằng `getConnector()` hoặc cấu hình chủ đích.
6. Bind address/port tương thích network và security requirements.
7. Không nhầm HTTP Connector port với Server shutdown port.
8. Dùng shutdown port `-1` cho internal await không mở TCP listener.
9. Không dùng `-2` nếu main phụ thuộc `await()` để chờ.
10. Không xem `Thread.interrupt` là lệnh lifecycle stop cho `await(-1)`.
11. Chọn một cơ chế chờ: Server.await hoặc host event loop/latch.
12. JVM shutdown hook thực hiện/đợi cleanup, không chỉ countDown main.
13. Start/stop được serialized, tránh race khi STOPPING/STARTING.
14. Stop request idempotent, có completion mechanism khi cần.
15. Stop/destroy được gọi đúng thứ tự, có cleanup ngay cả khi lỗi.
16. Không reuse object sau `destroy()`.
17. Readiness khác `start()` và được cập nhật trước drain.
18. Shutdown deadline thấp hơn orchestrator grace period có margin.
19. Không stop Tomcat đồng bộ từ HTTP request thread.
20. HTTP async, streaming và WebSocket có shutdown policy riêng.
21. App-owned executors, schedulers, JDBC/broker resources được dọn.
22. Network/DB/async tasks có timeout và cancellation strategy.
23. Không public unprotected `/shutdown` hoặc shutdown listener.
24. Có logging/metrics startup, stop errors, latency, in-flight count.
25. Có test start-request-stop-destroy bằng random port trong CI.
26. Có test startup failure và stop đồng thời.
27. Có test SIGTERM khi đang phục vụ và rolling deployment.
28. Có chính sách temp/work/heapdump/log retention và file permissions.
29. Không trông đợi hooks chạy với SIGKILL/OOMKilled.
30. Có runbook phục hồi, giới hạn retry và rollback.

## 24. Tổng kết

**Khởi động, chờ và dừng container trong tiến trình chủ** là bài toán **lifecycle ownership**, không đơn thuần ba lời gọi API. `Tomcat.start()` khởi động các thành phần; `Server.await()` chờ stop signal theo cấu hình shutdown port. Với `setPort(-1)`, StandardServer chờ nội bộ mà không tạo shutdown TCP listener; với `setPort(-2)`, `await()` trả về ngay. Nếu host đã có event loop/lifecycle riêng, hãy để host quản lý điểm chờ, không block nó bằng `await()`.

Một shutdown an toàn chuyển readiness false, ngừng nhận new work, drain có deadline, rồi gọi `stop()` và `destroy()` có error handling. Shutdown hook phải tự thực hiện cleanup hoặc đồng bộ chờ cleanup completion; không thể dựa vào việc chỉ đánh thức main thread rồi hy vọng main luôn được JVM đợi. Khi đã destroy, tạo Tomcat instance mới nếu cần start lại.

Với production, các yếu tố quan trọng nhất là **một owner, một cơ chế wait rõ ràng, startup/readiness đúng, dừng idempotent, resource cleanup và test được cả startup failure lẫn SIGTERM**. Các nguyên tắc này giúp embedded Tomcat trở thành một phần ổn định của tiến trình Java host.

## Tài liệu tham khảo

- [Apache Tomcat 11.0.29 — Tomcat API](https://tomcat.apache.org/tomcat-11.0-doc/api/org/apache/catalina/startup/Tomcat.html): `setBaseDir`, `setPort`, `getConnector`, `addContext`, `addWebapp`, `start`, `stop`, `destroy`.
- [Apache Tomcat 11 — Server API](https://tomcat.apache.org/tomcat-11.0-doc/api/org/apache/catalina/Server.html): `setPort`, `await` và lifecycle.
- [Apache Tomcat 11 — StandardServer source](https://github.com/apache/tomcat/blob/11.0.x/java/org/apache/catalina/core/StandardServer.java): `await`/`stopAwait`, port `-1`/`-2` và interrupt behavior.
- [Apache Tomcat 11 — Connector API](https://tomcat.apache.org/tomcat-11.0-doc/api/org/apache/catalina/connector/Connector.html): `pause`, `resume`, `getLocalPort`.
- [Apache Tomcat 11 — HTTP Connector Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/http.html): bind address, port, connection/timeouts.
- [Apache Tomcat 11 — Startup Architecture](https://tomcat.apache.org/tomcat-11.0-doc/architecture/startup.html): startup, await và shutdown lifecycle.
- [Apache Tomcat 11 — Application Developer Guide](https://tomcat.apache.org/tomcat-11.0-doc/appdev/): Java/Jakarta requirements và lifecycle.
- [Jakarta Servlet Specification 6.1](https://jakarta.ee/specifications/servlet/6.1/): Servlet/Context, listeners và async.
- [Java SE 17 — Runtime.addShutdownHook](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Runtime.html#addShutdownHook(java.lang.Thread)): Java shutdown semantics.
- [Kubernetes — Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/): Pod termination và grace period.
- [Kubernetes — Container Lifecycle Hooks](https://kubernetes.io/docs/concepts/containers/container-lifecycle-hooks/): preStop.
- [systemd.service Manual](https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html): ExecStart, Stop và termination timeouts.
