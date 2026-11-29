# Cô lập lớp giữa các ứng dụng trên cùng Tomcat

Một instance Apache Tomcat có thể triển khai nhiều ứng dụng Java web, ví dụ `orders.war`, `inventory.war` và `portal.war`, trên cùng JVM. Mỗi ứng dụng thường có một **Webapp ClassLoader** riêng để nạp class và thư viện đóng gói trong WAR của chính nó. Nhờ đó, hai ứng dụng có thể sử dụng các phiên bản thư viện khác nhau và có trạng thái `static` riêng nếu class tương ứng được nạp bởi hai classloader khác nhau.

Tuy nhiên, cô lập classloader không có nghĩa các ứng dụng chạy trong các tiến trình hoặc vùng bảo mật hoàn toàn tách biệt. Chúng vẫn chia sẻ JVM, CPU, heap, một số thread và các thư viện/tài nguyên ở cấp Tomcat. Hiểu ranh giới này giúp tránh xung đột dependency, rò rỉ trạng thái giữa ứng dụng, lỗi `ClassCastException` khó hiểu và memory leak sau mỗi lần reload hoặc redeploy.

## 1. Vì sao Tomcat cần cô lập classloader?

Giả sử một Tomcat phục vụ hai Context:

```text
http://localhost:8080/orders/     -> orders.war
http://localhost:8080/inventory/  -> inventory.war
```

Ứng dụng `orders` cần thư viện `com.example:rules:1.4`, còn `inventory` đã nâng lên `com.example:rules:2.1`. Nếu tất cả thư viện ứng dụng đều nằm trong một classpath phẳng duy nhất, bản thư viện được nạp trước hoặc thứ tự classpath có thể khiến ứng dụng còn lại dùng sai API.

Với classloader riêng cho từng web application, Tomcat có thể nạp hai bản thư viện trong hai namespace class riêng:

```text
orders.war
  WEB-INF/classes/             class của orders
  WEB-INF/lib/rules-1.4.jar     thư viện của orders

inventory.war
  WEB-INF/classes/             class của inventory
  WEB-INF/lib/rules-2.1.jar     thư viện của inventory
```

Cả hai ứng dụng vẫn chạy trong cùng JVM. Cách cô lập này giảm xung đột giữa những dependency nằm trong phạm vi từng WAR, nhưng không tự cách ly chúng khỏi lỗi JVM chung, rò rỉ tài nguyên cấp server hoặc thư viện đặt ở Common ClassLoader.

## 2. Sơ đồ phân cấp classloader của Tomcat

Ở mức tổng quát, Tomcat độc lập dùng các classloader thuộc JVM cùng một lớp Common và các lớp Webapp cho ứng dụng:

```mermaid
flowchart TD
    BOOT[Bootstrap ClassLoader / JVM]
    SYS[System ClassLoader]
    COMMON[Common ClassLoader / Tomcat shared libraries]
    APP_A[Webapp ClassLoader: /orders]
    APP_B[Webapp ClassLoader: /inventory]
    APP_C[Webapp ClassLoader: /portal]

    BOOT --> SYS
    SYS --> COMMON
    COMMON --> APP_A
    COMMON --> APP_B
    COMMON --> APP_C
```

Sơ đồ biểu diễn **quan hệ cha – con và phạm vi nhìn thấy**, không phải thứ tự tìm class cố định cho mọi trường hợp. Webapp ClassLoader của Tomcat có quy tắc delegation riêng; thứ tự tra cứu còn phụ thuộc `delegate`, tên package và các API do container bảo vệ.

| Lớp classloader | Phạm vi chính | Ví dụ |
|---|---|---|
| Bootstrap / platform / system của JVM | Class lõi của Java và thành phần khởi động | `java.lang.String`, Java runtime, bootstrap của Tomcat |
| Common của Tomcat | Thư viện mà Tomcat và các web application có thể cùng sử dụng | Driver hoặc API hỗ trợ đặt trong `CATALINA_BASE/lib`, `CATALINA_HOME/lib` |
| Webapp của `/orders` | Class và JAR được đóng gói riêng trong `orders.war` | `WEB-INF/classes`, `WEB-INF/lib` của orders |
| Webapp của `/inventory` | Class và JAR riêng của `inventory.war` | `WEB-INF/classes`, `WEB-INF/lib` của inventory |

Trong một số cấu hình còn có server/shared loader hoặc classloader được bổ sung bởi công cụ nhúng, framework và agent. Khi làm việc với Tomcat embedded, cấu trúc thực tế có thể khác với mô hình `CATALINA_HOME`/`CATALINA_BASE` của Tomcat độc lập.

## 3. Webapp ClassLoader là ranh giới của một Context

Mỗi web application được triển khai dưới một Tomcat `Context`. Tomcat thường tạo một Webapp ClassLoader cho Context đó và sử dụng nó để nạp code ứng dụng trong:

- `WEB-INF/classes`: file `.class`, resource và cấu hình được đóng gói theo cấu trúc WAR.
- `WEB-INF/lib/*.jar`: các thư viện của riêng ứng dụng.
- Các tài nguyên mà classloader của web application có thể truy cập theo cơ chế của Tomcat.

Ví dụ thư mục sau khi hai WAR đã được triển khai:

```text
CATALINA_BASE/webapps/
├── orders/
│   └── WEB-INF/
│       ├── classes/com/example/orders/OrderService.class
│       └── lib/
│           ├── rules-1.4.jar
│           └── jackson-databind-2.x.jar
└── inventory/
    └── WEB-INF/
        ├── classes/com/example/inventory/StockService.class
        └── lib/
            ├── rules-2.1.jar
            └── jackson-databind-2.y.jar
```

`OrderService` có thể nạp bản `rules-1.4` của orders. `StockService` có thể nạp bản `rules-2.1` của inventory. Theo mặc định, Webapp ClassLoader của orders không tự tìm class trong `WEB-INF/lib` của inventory; chiều ngược lại cũng vậy.

Điều đó không ngăn hai ứng dụng giao tiếp qua HTTP, database, message broker hoặc một dịch vụ bên ngoài. Nó chỉ xác định **phạm vi nạp class và resource trong JVM**. Cần thiết kế giao tiếp giữa ứng dụng qua hợp đồng rõ ràng thay vì dựa vào khả năng truy cập object Java của Context khác.

## 4. Trong Java, tên class chưa đủ để xác định một kiểu

Một điểm cốt lõi của Java class loading: danh tính runtime của một class được xác định bởi **tên nhị phân của class và classloader đã định nghĩa class đó**.

Vì vậy, hai class cùng có tên `com.example.model.User` vẫn là hai kiểu khác nhau nếu chúng được định nghĩa bởi hai Webapp ClassLoader độc lập:

```text
(/orders classloader, com.example.model.User)
    !=
(/inventory classloader, com.example.model.User)
```

Hệ quả:

- `static` field thuộc về đối tượng `Class` do classloader đó định nghĩa.
- Kiểu `User` ở Context A không tự trở thành kiểu `User` ở Context B dù bytecode giống nhau.
- Truyền object xuyên ranh giới classloader mà không có contract chung có thể gây `ClassCastException` hoặc `LinkageError`.
- Khi một Context reload, classloader mới có thể định nghĩa class mới cùng tên; object còn được giữ từ classloader cũ không tự chuyển thành kiểu của bản mới.

Ví dụ một class có trạng thái `static`:

```java
package com.example.shared;

public final class SequenceCounter {
    private static int value;

    private SequenceCounter() {
    }

    public static synchronized int next() {
        return ++value;
    }
}
```

Nếu mỗi WAR đóng gói `SequenceCounter.class` trong `WEB-INF/classes` hoặc một JAR riêng và cả hai class được nạp từ Webapp ClassLoader tương ứng, `orders` có bộ đếm của orders và `inventory` có bộ đếm của inventory. Cả hai có thể bắt đầu từ `1` mà không ảnh hưởng nhau.

Nhưng nếu class này được nạp từ Common ClassLoader dùng chung, các ứng dụng có thể cùng nhìn thấy **một** trạng thái `static`. Sự khác biệt nằm ở classloader định nghĩa class, không nằm ở tên package hay ý định của người viết code.

## 5. Điều gì thực sự được cô lập?

| Đối tượng / tài nguyên | Phạm vi thường gặp | Có chia sẻ mặc định giữa hai WAR không? |
|---|---|---|
| Class trong `WEB-INF/classes` | Một Webapp ClassLoader | Không |
| JAR trong `WEB-INF/lib` | Một Webapp ClassLoader | Không |
| `static` field của class nạp bởi Webapp ClassLoader | Một Context/classloader | Không |
| `ServletContext` và attribute của nó | Một web application | Không |
| `HttpSession` của ứng dụng | Một Context theo Session Manager đang dùng | Không tự chia sẻ giữa hai Context |
| Class trong Common loader | Toàn bộ vùng Common của instance | Có thể được cùng sử dụng |
| `static` field của class nạp bởi Common loader | Theo class trong Common loader | Có thể chia sẻ |
| JVM heap, GC và giới hạn bộ nhớ tiến trình | Cả JVM | Có |
| CPU, hệ điều hành, network endpoint, file descriptor | Cả tiến trình/máy theo cấu hình | Có thể tranh chấp |
| Database hoặc dịch vụ ngoài | Theo cấu hình kết nối, quyền và ứng dụng | Có thể chia sẻ |

**Cô lập classloader không phải sandbox bảo mật.** Một ứng dụng bị lỗi có thể làm cạn heap, giữ nhiều thread, sử dụng CPU quá mức hoặc tác động vào resource mà tài khoản JVM được phép truy cập. Nếu cần cách ly mạnh về tài nguyên, bảo mật hoặc vòng đời deploy, nên chạy các instance/process/container riêng và giới hạn quyền ở hệ điều hành hoặc nền tảng điều phối.

## 6. Common ClassLoader và thư viện dùng chung

Tomcat độc lập thường dùng Common ClassLoader để nạp các thư viện nằm trong những đường dẫn được khai báo bởi `common.loader` trong `conf/catalina.properties`. Các vị trí thường gặp là:

```text
CATALINA_BASE/lib/
CATALINA_HOME/lib/
```

Các thư viện ở đây có thể được Tomcat sử dụng và được các web application nhìn thấy thông qua quan hệ classloader. Đây là lựa chọn phù hợp cho thư viện thực sự thuộc container, chẳng hạn một JDBC driver cần được resource factory cấp Tomcat nạp ở cấp server.

Không nên đặt tất cả dependency của các ứng dụng vào `CATALINA_HOME/lib` để “tiết kiệm dung lượng JAR”. Làm như vậy tạo thêm ràng buộc:

1. Mọi ứng dụng có thể bị ảnh hưởng khi thư viện chung được nâng cấp.
2. Class và `static` singleton của thư viện chung có thể được chia sẻ giữa Context.
3. Class cấp Common không thể giả định nạp được class riêng chỉ tồn tại trong một WAR.
4. Xung đột version hoặc định dạng API có thể gây lỗi khi Tomcat khởi động hoặc khi một ứng dụng gọi vào class chung.
5. Việc nâng cấp thư viện cấp Common thường cần kế hoạch restart instance thay vì chỉ redeploy một WAR.

Ví dụ nên tránh:

```text
CATALINA_HOME/lib/
  orders-business.jar       # logic chỉ thuộc /orders
  inventory-business.jar    # logic chỉ thuộc /inventory
  jackson-very-old.jar      # ép mọi app phụ thuộc một bản chung
```

Hướng thuận lợi cho đa số ứng dụng là đóng gói dependency nghiệp vụ và framework vào `WEB-INF/lib` của từng WAR. Chỉ đưa vào Common những thư viện có lý do vận hành rõ ràng và đã được kiểm tra tương thích với tất cả ứng dụng sử dụng chúng.

## 7. Quy tắc delegation của Webapp ClassLoader

Classloader Java thông thường dùng cơ chế **parent-first**: trước khi tự nạp class, loader nhờ parent tìm class. Webapp ClassLoader của Tomcat mặc định có cơ chế **local-first** cho nhiều class ứng dụng để cho phép WAR sử dụng dependency riêng, với các ngoại lệ bảo vệ class nền tảng và API của container.

Thứ tự tra cứu khái quát khi `delegate="false"` (mặc định thường gặp):

1. Ưu tiên class nền tảng Java và các API được Tomcat bảo vệ khỏi việc thay thế bằng bản trong WAR.
2. Tìm trong `WEB-INF/classes` của web application.
3. Tìm trong các JAR của `WEB-INF/lib`.
4. Tìm trong các loader cha theo quy tắc thực tế của Tomcat và JVM.

Với `delegate="true"`, Webapp ClassLoader thường ưu tiên parent trước khi tìm trong ứng dụng. Đoạn cấu hình Context minh họa:

```xml
<Context>
    <Loader delegate="true" />
</Context>
```

Một số phiên bản hoặc ví dụ cấu hình cũng biểu diễn delegation qua thuộc tính của Webapp Loader; hãy kiểm tra cú pháp đúng phiên bản Tomcat trước khi áp dụng. Đổi delegation có thể làm ứng dụng chọn JAR khác với mong muốn và gây lỗi tương thích, do đó không dùng nó làm giải pháp chung cho mọi xung đột thư viện.

**Ngoại lệ quan trọng:** Tomcat không để một ứng dụng tùy ý thay thế class lõi của Java hoặc API Servlet/JSP/EL/WebSocket/Jakarta mà container chịu trách nhiệm cung cấp. Không nên đóng gói một bản `servlet-api.jar` hoặc `jakarta.servlet-api.jar` vào `WEB-INF/lib` với kỳ vọng WAR sẽ override implementation của Tomcat.

Trong thực tế, thứ tự tìm class/resource còn bị ảnh hưởng bởi Java module system, jar scanning, các API được bảo vệ và classloader tùy chỉnh. Khi gặp lỗi, hãy xác minh class được load từ đâu thay vì suy luận tuyệt đối chỉ dựa trên một dòng cấu hình.

## 8. Hai WAR dùng phiên bản thư viện khác nhau

Ví dụ `orders.war` cần `library-A:1.x`, còn `inventory.war` dùng `library-A:2.x` có API khác nhau:

```text
orders.war                    inventory.war
    |                               |
    v                               v
WebappClassLoader Orders      WebappClassLoader Inventory
    |                               |
    +-- library-A-1.x.jar           +-- library-A-2.x.jar
    +-- OrderServlet                +-- InventoryServlet
```

Những phiên bản này có thể cùng tồn tại nếu class tương ứng được nạp từ WAR riêng và không bị một thư viện cấp Common hoặc API chia sẻ bắt buộc cùng version.

Các điểm cần kiểm tra khi một ứng dụng nâng cấp thư viện:

- Dependency mới có thật sự được đóng gói trong WAR không?
- Có bản JAR trùng tên hoặc package trùng ở `CATALINA_BASE/lib` hay không?
- Framework nào sử dụng `ServiceLoader` hoặc thread context classloader để tìm provider?
- Ứng dụng có truyền object qua ranh giới classloader sang code cấp Common không?
- Thay đổi có yêu cầu phiên bản Java hoặc Jakarta Servlet khác mà Tomcat hiện tại không hỗ trợ không?

Không coi việc hai WAR độc lập là bảo đảm tuyệt đối cho mọi thư viện. Các thư viện dùng native code, tài nguyên global, MBean name, system property hoặc thread/context singleton vẫn có thể gây xung đột ngoài phạm vi webapp class loading.

## 9. Thực hành quan sát classloader tại runtime

Có thể tạo một Servlet để in tên class và classloader đang định nghĩa class đó. Ví dụ dưới đây minh họa cho môi trường phát triển:

```java
package com.example.diagnostics;

import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;

@WebServlet("/internal/classloader")
public class ClassLoaderServlet extends HttpServlet {

    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) throws IOException {
        response.setContentType("text/plain;charset=UTF-8");

        ClassLoader appLoader = getClass().getClassLoader();
        ClassLoader threadLoader =
                Thread.currentThread().getContextClassLoader();

        response.getWriter().println("servletClass=" + getClass().getName());
        response.getWriter().println("appLoader=" + appLoader);
        response.getWriter().println("threadContextLoader=" + threadLoader);
        response.getWriter().println("parent=" +
                (appLoader == null ? null : appLoader.getParent()));
    }
}
```

Đặt bản Servlet này vào hai WAR rồi truy cập lần lượt `/orders/internal/classloader` và `/inventory/internal/classloader` trên môi trường test. Thông thường, hai ứng dụng in ra hai Webapp ClassLoader khác nhau. `Thread.currentThread().getContextClassLoader()` có thể trùng loader ứng dụng khi Tomcat đang thực thi request nhưng không nên coi đó là bất biến ở mọi callback, Executor hoặc thread tự tạo.

**Không public endpoint chẩn đoán này trong production.** Thông tin classloader, đường dẫn classpath và nội bộ runtime có thể hỗ trợ kẻ tấn công. Nếu cần dùng để điều tra, hãy giới hạn quyền truy cập và gỡ bỏ sau khi hoàn thành.

## 10. Kiểm chứng trạng thái static có tách biệt hay không

Ví dụ dùng `AtomicInteger` để tránh race condition giữa request đồng thời:

```java
package com.example.diagnostics;

import java.util.concurrent.atomic.AtomicInteger;

public final class AppCounter {
    private static final AtomicInteger VALUE = new AtomicInteger();

    private AppCounter() {
    }

    public static int incrementAndGet() {
        return VALUE.incrementAndGet();
    }

    public static ClassLoader definingLoader() {
        return AppCounter.class.getClassLoader();
    }
}
```

Khi mỗi WAR có một bản `AppCounter.class` trong `WEB-INF/classes`, các bộ đếm thường độc lập. Nếu lần đầu gọi từ mỗi ứng dụng trả về `1`, đó là một tín hiệu phù hợp với cơ chế cô lập. Cần kiểm tra thêm classloader thực tế để xác minh, vì chỉ riêng giá trị bộ đếm không phải bằng chứng đủ chắc chắn.

Nếu chuyển class này sang một JAR trong Common loader và bảo đảm không còn bản riêng trong WAR, cả hai ứng dụng có thể dùng cùng một `AppCounter` và cùng bộ đếm. Đây là lý do những thư viện dùng chung không nên chứa trạng thái nghiệp vụ của từng tenant hoặc từng ứng dụng trong `static` mutable field.

Một cách kiểm tra class được nạp từ đâu trong môi trường kiểm thử:

```java
Class<?> type = AppCounter.class;
System.out.println("loader=" + type.getClassLoader());
System.out.println("source=" + type.getProtectionDomain()
                                 .getCodeSource());
```

`CodeSource` có thể `null` với một số class và môi trường bảo mật, nên cần xử lý null nếu đưa code vào công cụ chẩn đoán. Đừng suy luận rằng mọi class đều có đường dẫn JAR được công bố.

## 11. Vì sao cùng tên class vẫn gây `ClassCastException`?

Giả sử một thư viện cấp Common định nghĩa interface `Plugin` nhưng ứng dụng truyền vào một object được tạo bởi class cùng tên và interface được đóng gói lại trong WAR. Nếu loader cha và loader con định nghĩa hai bản `com.example.spi.Plugin` khác nhau, runtime coi chúng là hai interface khác nhau.

Triệu chứng có thể là một thông báo giống:

```text
java.lang.ClassCastException:
  com.example.spi.PluginImpl cannot be cast to com.example.spi.Plugin
```

Hoặc trường hợp khó hiểu hơn, cùng tên class xuất hiện ở cả hai vế của phép ép kiểu:

```text
com.example.model.User cannot be cast to com.example.model.User
```

Điểm cần xem là **classloader nào đã định nghĩa mỗi class**. Cách xử lý thường là xác định rõ contract nào cần thực sự chia sẻ ở Common, loại bỏ bản JAR trùng hoặc dùng một API giao tiếp ổn định như JSON/HTTP/message thay vì ép truyền object giữa các Context.

Không mặc định rằng một lớp cùng package name hoặc cùng checksum bytecode sẽ tương thích khi runtime classloader khác nhau. Tính tương thích source/binary không thay thế danh tính kiểu của JVM.

## 12. Thread Context ClassLoader và các thư viện dùng SPI

Một số thư viện dùng **Thread Context ClassLoader** (TCCL) để nạp provider thay vì chỉ dùng classloader định nghĩa class gọi. Ví dụ JNDI provider, SPI, `ServiceLoader`, logging hoặc framework có cơ chế discovery.

TCCL có thể được đọc qua:

```java
ClassLoader contextLoader =
        Thread.currentThread().getContextClassLoader();
```

Tomcat thường thiết lập context classloader phù hợp trong những đoạn thực thi mã ứng dụng. Tuy nhiên, background thread, thread pool, timer hoặc callback được tạo bên ngoài request có thể giữ TCCL khác, hoặc giữ lại TCCL của ứng dụng đã undeploy.

Nếu code đặc biệt phải đổi TCCL, hãy khôi phục giá trị trước đó trong `finally`:

```java
Thread thread = Thread.currentThread();
ClassLoader previous = thread.getContextClassLoader();

try {
    thread.setContextClassLoader(myApplicationLoader);
    // Thực hiện lời gọi thư viện cần context loader cụ thể.
} finally {
    thread.setContextClassLoader(previous);
}
```

Đổi TCCL là quyết định kỹ thuật có ảnh hưởng rộng tới các thư viện dùng discovery và serialization. Chỉ làm khi đã xác định yêu cầu của thư viện; không để thread pool giữ TCCL cũ sau khi task hoàn thành.

## 13. JNDI resource và JDBC driver qua ranh giới classloader

Một datasource được khai báo trong Tomcat `<Resource>` có thể được tạo bằng factory hoặc connection pool nạp từ thư viện cấp Common. Ngược lại, ứng dụng có thể khai báo tài nguyên hoặc dependency riêng trong Context.

Ví dụ cấu hình JNDI datasource của Tomcat:

```xml
<Context>
    <Resource name="jdbc/Orders"
              auth="Container"
              type="javax.sql.DataSource"
              factory="org.apache.tomcat.jdbc.pool.DataSourceFactory"
              driverClassName="org.postgresql.Driver"
              url="jdbc:postgresql://db.internal:5432/orders"
              username="${DB_USER}"
              password="${DB_PASSWORD}" />
</Context>
```

Nếu pool/factory chạy bằng classloader cấp container và cần tự nạp JDBC driver, driver phải nằm ở nơi loader đó nhìn thấy theo cấu hình đang dùng. Đặt driver chỉ trong `WEB-INF/lib` của một WAR không phải lúc nào cũng đủ cho một resource được khởi tạo tại cấp Tomcat.

Ứng dụng có thể lookup datasource bằng Java Naming API:

```java
import javax.naming.InitialContext;
import javax.sql.DataSource;

DataSource datasource = (DataSource) new InitialContext()
        .lookup("java:comp/env/jdbc/Orders");
```

Khi thiết kế, cần phân biệt **nơi resource factory được nạp**, **nơi driver được nạp** và **nơi ứng dụng gọi interface DataSource**. `javax.sql.DataSource` là API Java chuẩn, không phụ thuộc package chuyển đổi `javax.servlet` sang `jakarta.servlet`.

Một số thư viện cũng đăng ký JDBC driver vào `DriverManager` hoặc giữ thread trong pool. Khi reload/undeploy, ứng dụng phải đóng tài nguyên do mình sở hữu; Tomcat có thể phát cảnh báo leak nếu driver/thread từ Webapp ClassLoader vẫn được giữ lại.

## 14. Reload và redeploy tạo ranh giới classloader mới

Khi một Context reload hoặc được redeploy, Tomcat dừng vòng đời ứng dụng cũ và thường tạo một Webapp ClassLoader mới để nạp code ứng dụng. Loader cũ chỉ được garbage collector thu hồi nếu không còn tham chiếu mạnh giữ nó sống.

```mermaid
flowchart LR
    OLD[Context /orders phiên bản A]
    LOADER_OLD[Webapp ClassLoader A]
    NEW[Context /orders phiên bản B]
    LOADER_NEW[Webapp ClassLoader B]

    OLD --> LOADER_OLD
    NEW --> LOADER_NEW
```

Điều này giải thích vì sao:

- `static` singleton trong WAR thường được khởi tạo lại sau reload.
- Một object được tạo bởi loader cũ không tự trở thành object của classloader mới.
- Session attribute có thể cần serialization hoặc cơ chế persistence tương thích nếu được giữ qua redeploy.
- Thread, callback hoặc class trong thư viện chung giữ object thuộc Context cũ có thể ngăn loader cũ được thu hồi.

Các công cụ quản lý session, clustering hoặc persistence có quy tắc riêng; không nên bảo đảm rằng `HttpSession` luôn được giữ nguyên sau reload hoặc redeploy. Cần kiểm tra Session Manager thực tế và tính tương thích của serialized object.

## 15. Vì sao classloader leak xuất hiện sau nhiều lần redeploy?

Một rò rỉ điển hình xảy ra khi đối tượng có vòng đời dài hơn Context giữ tham chiếu tới object/class/classloader của ứng dụng cũ:

```text
Tomcat worker thread còn sống
    -> ThreadLocal value thuộc WAR cũ
        -> object và Class của WAR cũ
            -> Webapp ClassLoader cũ không thể GC
```

Những nguồn giữ tham chiếu thường gặp:

- `ThreadLocal` hoặc logging MDC không được `remove()`.
- `ExecutorService`, scheduler, `Timer` hoặc thread riêng không dừng trong lifecycle.
- TCCL của thread sống lâu còn trỏ tới Webapp ClassLoader cũ.
- JDBC driver, MBean, listener hoặc callback được đăng ký toàn cục nhưng chưa hủy đăng ký.
- Cache/static collection ở class cấp Common giữ instance của class thuộc WAR.
- Resource hoặc native library không được giải phóng đúng vòng đời.

Tomcat có cơ chế phát hiện nhiều dạng memory leak khi web application dừng và có thể đưa ra cảnh báo trong log. Một số cơ chế dọn dẹp phụ thuộc phiên bản và cấu hình. Hãy coi cảnh báo là tín hiệu cần sửa lifecycle của ứng dụng; không phụ thuộc vào Tomcat để xóa mọi tham chiếu thay cho code của mình.

Ví dụ cleanup đúng vòng đời bằng Servlet listener:

```java
import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;
import jakarta.servlet.annotation.WebListener;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

@WebListener
public class BackgroundWorkerLifecycle implements ServletContextListener {

    private ExecutorService executor;

    @Override
    public void contextInitialized(ServletContextEvent event) {
        executor = Executors.newFixedThreadPool(2);
        event.getServletContext().setAttribute("workerExecutor", executor);
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        event.getServletContext().removeAttribute("workerExecutor");
        executor.shutdown();
        try {
            if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        } catch (InterruptedException ex) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }
}
```

Đây là ví dụ tối thiểu. Production cần đảm bảo task được quản lý không tiếp nhận việc mới, có thời gian drain phù hợp và không bị gián đoạn giữa giao dịch quan trọng. Nếu framework đã quản lý executor/bean lifecycle, ưu tiên cơ chế shutdown của framework.

## 16. Tách biệt mã nguồn không đồng nghĩa tách biệt cấu hình hoặc secret

Ngay cả khi `orders` và `inventory` có Webapp ClassLoader riêng, chúng vẫn có thể cùng đọc:

- System property của JVM, ví dụ `System.getProperty("app.env")`.
- Environment variable của tiến trình Tomcat.
- File hoặc thư mục mà tài khoản service Tomcat có quyền truy cập.
- Một database, message broker hoặc JNDI Global Resource nếu được cấu hình chia sẻ.
- Các class và singleton do Common ClassLoader nạp.

Vì vậy, không lưu secret riêng của từng ứng dụng trong một `static` field cấp Common hoặc một system property JVM với tên chung mà không có chính sách cách ly. Tốt hơn là cấp secret/resource theo Context hoặc bằng nguồn cấu hình riêng cho từng ứng dụng, bảo vệ quyền đọc và kiểm soát truy cập tại hệ thống nguồn.

Nếu hai ứng dụng có yêu cầu bảo mật mạnh khác nhau hoặc mức độ tin cậy khác nhau, chạy cùng JVM không phải ranh giới bảo mật phù hợp. Khi đó hãy tách instance Tomcat, container hoặc host theo yêu cầu isolation và threat model.

## 17. Chẩn đoán lỗi classloader và dependency

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| `ClassNotFoundException` | Class không nằm trong loader có thể nhìn thấy, hoặc thiếu JAR | Kiểm tra WAR `WEB-INF/classes`/`WEB-INF/lib`, Common lib và loader thực tế |
| `NoClassDefFoundError` | Dependency khi link/initialize thiếu hoặc class init từng thất bại | Đọc nguyên nhân gốc trong stack trace và kiểm tra classpath |
| `NoSuchMethodError` | Class được nạp từ phiên bản JAR khác với phiên bản biên dịch | Xác minh version thực tế và vị trí code source |
| `ClassCastException` cùng tên class | Class bị định nghĩa bởi các loader khác nhau | In `getClassLoader()` của hai kiểu và kiểm tra JAR trùng |
| `LinkageError` hoặc loader constraint violation | Hai loader gây xung đột danh tính kiểu qua boundary | Phân tích chain classloader, API dùng chung và dependency |
| Ứng dụng A gọi được API, B không gọi được | Hai WAR có thư viện khác version hoặc cấu hình classloader khác | So sánh dependency build và nội dung của từng WAR theo quy trình review |
| Lỗi chỉ xuất hiện khi dùng JNDI/SPI | Provider/driver không nằm trong loader mà factory nhìn thấy, hoặc TCCL sai | Kiểm tra factory location, TCCL và provider jar |
| Heap tăng sau mỗi reload | Thread, ThreadLocal, cache hoặc callback giữ classloader cũ | Đọc log leak của Tomcat, thread dump và heap dump |
| Một ứng dụng thay thư viện làm ứng dụng khác lỗi | JAR chung trong Common hoặc trạng thái global | Kiểm tra `CATALINA_BASE/lib`, `CATALINA_HOME/lib`, static singleton và restart scope |

Quy trình điều tra nên đi theo thứ tự:

1. Xác định Context và phiên bản WAR gặp lỗi.
2. Lấy **root cause** đầu tiên của exception thay vì chỉ đọc dòng cuối stack trace.
3. Kiểm tra class hoặc interface nào được nạp bởi loader nào.
4. Tìm JAR trong WAR và thư viện cấp Common; xác định nơi class được nạp thực sự.
5. Kiểm tra có trùng package/class giữa WAR và Common hay không.
6. Đối chiếu `delegate`, Java/Jakarta API và phiên bản Tomcat/JDK.
7. Nếu lỗi xuất hiện sau reload, tìm tham chiếu còn giữ loader cũ.
8. Sau khi sửa, deploy trên staging với hai ứng dụng cùng chạy để kiểm chứng không ảnh hưởng chéo.

Trên JDK phù hợp, có thể dùng class-loading log của JVM, chẳng hạn `-Xlog:class+load=info` trên các HotSpot/JDK hiện đại, để xem class nào được nạp. Không bật log ở mức quá chi tiết trong production nếu chưa tính overhead và dung lượng log. Với lỗi leak, dùng heap dump và công cụ phân tích dominator/retained reference để xác định object giữ Webapp ClassLoader.

## 18. Lựa chọn cấu trúc dependency cho nhiều ứng dụng

Một số nguyên tắc thiết kế dễ áp dụng:

| Nhu cầu | Vị trí hoặc cơ chế nên cân nhắc | Lý do |
|---|---|---|
| Business logic chỉ thuộc một ứng dụng | `WEB-INF/classes` hoặc `WEB-INF/lib` của WAR đó | Cô lập version và lifecycle của ứng dụng |
| Framework như Spring, Jackson, Hibernate cho từng WAR | `WEB-INF/lib` của từng WAR | Cho phép các ứng dụng nâng cấp độc lập |
| Driver cần cho Tomcat-managed global datasource | Common lib theo hướng dẫn resource factory | Factory cấp container cần thấy driver |
| Hợp đồng trao đổi giữa hai ứng dụng | HTTP/REST, messaging, schema, serialization | Không truyền object sống giữa các classloader |
| Thư viện vận hành cấp Tomcat | Common lib nếu thật sự dùng ở cấp server | Quản lý bởi vận hành, ảnh hưởng rộng cần kiểm soát |
| Trạng thái cần dùng chung qua nhiều ứng dụng | Database, cache hoặc dịch vụ ngoài có kiểm soát quyền | Vòng đời và đồng bộ rõ ràng hơn shared static |

Khi bắt đầu một dự án, nên coi **mỗi WAR tự mang dependency của mình** là phương án mặc định. Đưa JAR sang Common chỉ khi có lý do rõ ràng: API container phải nạp, resource factory cần dùng chung hoặc một thư viện quản trị thực sự thuộc phạm vi server.

## 19. Thực hành kiểm tra cô lập hai WAR

Một bài lab nhỏ có thể thực hiện với Tomcat độc lập ở môi trường thử nghiệm:

1. Tạo hai WAR `orders.war` và `inventory.war`, mỗi WAR có một Servlet `/internal/classloader` in tên classloader và kết quả `AppCounter.incrementAndGet()`.
2. Đóng cùng mã nguồn `AppCounter` vào mỗi WAR ở `WEB-INF/classes` hoặc JAR riêng.
3. Deploy hai WAR và gọi từng endpoint nhiều lần. Kiểm tra classloader của hai ứng dụng khác nhau và các bộ đếm không tác động tới nhau.
4. Thay một dependency không thuộc API container ở WAR orders bằng version mới. Redeploy riêng orders và xác nhận inventory tiếp tục hoạt động với version cũ.
5. Tạo một class dùng chung không chứa dữ liệu nhạy cảm trong một JAR tại Common lib ở môi trường lab, restart Tomcat rồi quan sát hai ứng dụng có nhìn thấy cùng classloader và trạng thái static của class đó hay không.
6. Reload orders; quan sát loader mới, trạng thái static mới và log cảnh báo classloader leak.
7. Gỡ bỏ code diagnostics, tài nguyên lab và JAR chia sẻ thử nghiệm sau khi hoàn tất.

Phải kiểm soát các biến trong lab: `CATALINA_BASE`, phiên bản Tomcat/Java, vị trí JAR và chế độ `delegate`. Không thử thay thư viện cấp Common trong một instance production có ứng dụng đang phục vụ người dùng.

## 20. Checklist cho môi trường production

- Mỗi WAR đóng gói dependency nghiệp vụ của chính mình; tránh chuyển JAR sang Common không cần thiết.
- Không đóng gói `servlet-api`/`jakarta.servlet-api` do container cung cấp vào WAR runtime.
- Rà soát các package/class trùng giữa `WEB-INF/lib` và Common lib khi gặp lỗi liên kết.
- Kiểm soát version Tomcat, Servlet API (`javax`/`jakarta`) và JDK trước khi deploy.
- Không lưu dữ liệu user, tenant hoặc nghiệp vụ trong `static` object cấp Common.
- Tránh truyền object Java giữa các Context qua shared singleton; dùng contract giao tiếp tường minh.
- Xác định classloader nạp JDBC driver, resource factory, SPI provider và logging framework.
- Đảm bảo TCCL được phục hồi sau callback/task và thread pool không giữ loader của WAR cũ.
- Cleanup thread, executor, ThreadLocal, JDBC driver, MBean và resource do ứng dụng sở hữu khi Context dừng.
- Theo dõi log cảnh báo leak, memory, thread count và kết quả redeploy dài hạn.
- Khi cần cách ly bảo mật/tài nguyên mạnh, tách JVM hoặc container thay vì phụ thuộc classloader.
- Kiểm thử ít nhất hai ứng dụng cùng chạy khi đổi cấu hình loader hoặc thư viện cấp Common.

## 21. Câu hỏi tự kiểm tra

1. Vì sao hai WAR cùng Tomcat có thể dùng hai phiên bản khác nhau của một thư viện Java?
2. Điều gì xác định danh tính runtime của class trong JVM ngoài tên class?
3. `static` field trong class của `WEB-INF/lib` có bị chia sẻ mặc định với WAR khác không? Khi nào câu trả lời thay đổi?
4. Phân biệt `CATALINA_BASE/lib`/`CATALINA_HOME/lib` với `WEB-INF/lib`.
5. Vì sao không nên đặt một thư viện nghiệp vụ có trạng thái mutable ở Common loader?
6. `delegate="true"` thay đổi định hướng tìm class như thế nào? Có nên bật để sửa mọi lỗi dependency không?
7. Vì sao `ClassCastException` có thể hiển thị cùng tên class ở cả hai phía?
8. Một global datasource factory cần JDBC driver nhưng chỉ ứng dụng có JAR trong `WEB-INF/lib`. Cần kiểm tra classloader nào?
9. Vì sao một thread hoặc ThreadLocal có thể giữ classloader cũ sau khi WAR đã undeploy?
10. Nếu hai ứng dụng yêu cầu tách biệt bảo mật và tài nguyên mạnh, Webapp ClassLoader có đủ không?

## 22. Kết luận

Tomcat cô lập class và thư viện của từng ứng dụng bằng Webapp ClassLoader riêng cho mỗi Context. Nhờ vậy, các WAR có thể mang dependency khác phiên bản và có trạng thái `static` riêng khi class được định nghĩa bởi loader của từng ứng dụng. Ranh giới đó không bao trùm JVM, tài nguyên hệ điều hành hoặc class và singleton được nạp từ Common loader. Vận hành hiệu quả cần đặt dependency đúng phạm vi, hiểu quy tắc delegation và danh tính class, tránh chia sẻ object qua loader khác nhau, đồng thời cleanup mọi thread và reference khi reload hoặc redeploy. Với yêu cầu cách ly mạnh, cần tách process/container thay vì chỉ dựa vào classloader.
