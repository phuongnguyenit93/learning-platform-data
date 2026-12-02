# Quan hệ giữa thread pool Tomcat với connection pool

Một HTTP request chạy qua Apache Tomcat thường cần **hai loại tài nguyên giới hạn khác nhau**: thread để thực thi mã ứng dụng và JDBC connection để làm việc với cơ sở dữ liệu. Tomcat Connector hoặc `Executor` điều phối thread xử lý request, còn `DataSource` được khai báo như một tài nguyên JNDI có thể dùng **connection pool** để tái sử dụng kết nối database. Tăng số thread không làm tăng số connection trong pool; tăng connection pool cũng không giúp nếu database không xử lý kịp truy vấn.

Ví dụ: Connector cho phép 200 worker threads, nhưng pool database chỉ có 30 connection. Khi nhiều request cùng gọi `DataSource.getConnection()`, tối đa khoảng 30 request có thể đang giữ connection của **pool đó** cùng lúc; những request khác có thể phải **chờ mượn connection trong khi vẫn giữ worker thread**. Hệ quả có thể là latency tăng, thread bận dần, timeout nối tiếp và HTTP 5xx dù Tomcat chưa dùng hết CPU.

Bài học giải thích luồng tài nguyên trong Tomcat, cách khai báo DataSource qua JNDI, định kích thước thread/connection pool dựa trên tải và ngân sách của database, cùng quy trình quan sát và xử lý nghẽn trong môi trường production.

## 1. Hai pool quản lý hai tài nguyên khác nhau

| Thành phần | Tài nguyên quản lý | Phạm vi thường gặp | Khi hết tài nguyên |
|---|---|---|---|
| Tomcat Connector worker thread pool | Thread thực thi HTTP request và các tác vụ liên quan | Theo Connector hoặc một `Executor` được chia sẻ | Request chờ được phục vụ hoặc chịu áp lực ở các tầng connection/queue |
| JDBC connection pool | Kết nối logic/physical tới một database | Theo `DataSource` được cấu hình | Thread gọi `getConnection()` có thể chờ hoặc nhận lỗi timeout |
| Database server | Session kết nối, CPU, I/O, lock, query execution | Toàn database/cluster | Query chậm, connection bị từ chối, transaction tranh chấp |
| Reverse proxy/load balancer | Kết nối client, upstream connection và timeout | Theo node proxy hoặc route | Queue, 502/503/504 hoặc reset connection |

**Thread** là đơn vị thực thi logic. **JDBC connection** là tài nguyên truy cập database. Một request có thể không cần database; một request khác có thể gọi database nhiều lần, hoặc tệ hơn là giữ connection trong lúc chờ HTTP API bên ngoài.

Không suy ra quan hệ 1:1 giữa số worker thread và số JDBC connection. Một thread có thể:

- Phục vụ request chỉ đọc cache, không mượn connection.
- Mượn một connection, chạy query, trả lại rồi làm công việc khác.
- Mượn lần lượt nhiều connection từ các DataSource khác nhau.
- Chờ một connection đang được request khác sử dụng.
- Bắt đầu async processing và không còn giữ worker thread HTTP ban đầu, nhưng vẫn sử dụng tài nguyên của một executor khác.

## 2. Luồng request đồng bộ từ Connector đến database

~~~mermaid
flowchart TD
    A[Browser / API client] --> B[Reverse proxy / LB]
    B --> C[Tomcat HTTP Connector]
    C --> D[Worker thread nhận request]
    D --> E[Servlet / Controller / Service]
    E --> F{Cần truy cập database?}
    F -- Không --> K[Tạo HTTP response]
    F -- Có --> G[JNDI DataSource.getConnection]
    G --> H{Connection pool còn connection?}
    H -- Có hoặc tạo được --> I[Thực thi SQL / transaction]
    H -- Hết, được phép chờ --> W[Đợi connection được trả về]
    W --> H
    H -- Quá hạn chờ hoặc lỗi --> X[Xử lý SQLException / fallback]
    I --> J[Connection.close trả về pool]
    J --> K
    X --> K
    K --> Y[Response tới client]
~~~

Đây là mô hình request **Servlet đồng bộ**. Khi request đang dừng ở bước chờ mượn JDBC connection, worker thread thường vẫn bị chiếm bởi request đó.

Hai tác động cần nhớ:

1. **Connection pool nghẽn có thể lan thành thread pool nghẽn.** Nhiều thread chờ DB khiến Tomcat khó xử lý thêm request, kể cả endpoint không liên quan nếu dùng cùng request executor.
2. **Thread pool nhỏ cũng có thể giới hạn tốc độ dùng database.** Nếu chỉ có ít request đồng thời, connection pool rất lớn vẫn rảnh.

## 3. Tomcat NIO và ý nghĩa của maxThreads

Ví dụ một HTTP Connector:

~~~xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    maxThreads="200"
    minSpareThreads="20"
    maxConnections="8192"
    acceptCount="100"
    connectionTimeout="20000" />
~~~

Cấu hình trên chỉ để minh họa kiến trúc, không phải mức tối ưu cho mọi hệ thống.

| Thuộc tính | Ý nghĩa chính | Điều không nên suy diễn |
|---|---|---|
| `maxThreads` | Giới hạn worker threads thực thi request cho Connector khi không dùng shared Executor | Không phải số HTTP connections hoặc số JDBC connections |
| `minSpareThreads` | Định hướng số thread dự phòng theo implementation | Không phải số thread bắt buộc bận |
| `maxConnections` | Giới hạn connection đồng thời ở Connector theo protocol implementation | Không có nghĩa từng socket giữ một worker thread liên tục |
| `acceptCount` | Kích thước hàng đợi chờ accept ở cấp socket trong điều kiện đạt ngưỡng, chịu ảnh hưởng OS | Không phải queue các JDBC requests |
| `connectionTimeout` | Liên quan timeout chờ dữ liệu request/connection ở HTTP Connector theo phiên bản và protocol | Không phải toàn bộ deadline SQL hoặc thời gian servlet xử lý |

Với NIO, nhiều keep-alive connection nhàn rỗi có thể tồn tại mà không giữ worker thread riêng cho từng socket trong toàn bộ thời gian. Vì thế không so sánh trực tiếp `maxConnections=8192` với `maxThreads=200` rồi kết luận 8.192 SQL transaction có thể chạy cùng lúc.

HTTP/2 cũng có thể có nhiều stream trên một TCP connection; metrics connection count không tự phản ánh số request logic đồng thời.

## 4. Shared Executor thay đổi phạm vi của thread pool

Tomcat có thể khai báo `Executor` bên trong `Service` và gán cho một hoặc nhiều Connector:

~~~xml
<Service name="Catalina">
    <Executor
        name="sharedRequestPool"
        namePrefix="http-worker-"
        maxThreads="240"
        minSpareThreads="20" />

    <Connector
        port="8080"
        protocol="org.apache.coyote.http11.Http11NioProtocol"
        executor="sharedRequestPool"
        connectionTimeout="20000" />

    <Connector
        port="8081"
        protocol="org.apache.coyote.http11.Http11NioProtocol"
        executor="sharedRequestPool"
        connectionTimeout="20000" />

    <!-- Engine được cấu hình ở đây -->
</Service>
~~~

Trong cách này, các Connector tham chiếu cùng một `Executor` dùng chung tài nguyên worker. Các thuộc tính thread pool riêng trên Connector, chẳng hạn `maxThreads`, có thể không còn quyết định giới hạn thực tế vì Executor quản lý chúng.

Hệ quả: một endpoint dùng connection pool DB đang nghẽn có thể chiếm nhiều thread thuộc **Executor chia sẻ**, làm request của ứng dụng hoặc Connector khác chịu ảnh hưởng.

Nếu tổ chức dùng nhiều Connector, không giả định giới hạn thread là số độc lập cho mỗi Connector trước khi kiểm tra `executor` reference. Phải xác nhận số lượng và loại Executor đang được sử dụng trong instance.

## 5. JDBC Connection Pool và vai trò JNDI

Một connection pool giữ các kết nối JDBC có thể tái sử dụng. Ứng dụng yêu cầu connection qua giao diện chuẩn `javax.sql.DataSource`; implementation quản lý việc tạo, chờ, kiểm tra, thu hồi và đóng physical connection.

Khi dùng **JNDI** trên Tomcat, ứng dụng thường tra cứu:

~~~text
java:comp/env/jdbc/OrdersDB
~~~

Các thành phần:

- `java:comp/env`: naming environment của component/web application.
- `jdbc/OrdersDB`: tên resource do ứng dụng và Tomcat thống nhất.
- `javax.sql.DataSource`: interface JDBC của Java SE, **vẫn thuộc namespace javax.sql** ngay cả khi ứng dụng dùng `jakarta.servlet`.
- Pool factory: có thể là Tomcat DBCP2, Tomcat JDBC Pool hoặc implementation khác được triển khai và cấu hình đúng.

**JNDI không đồng nghĩa connection pool.** JNDI là cơ chế tra cứu tài nguyên theo tên. Một Resource kiểu DataSource có thể sử dụng pool, còn một entry JNDI khác có thể là mail session, environment value hoặc tài nguyên không liên quan đến database.

## 6. Phân biệt loại pool trước khi chỉnh tham số

Tomcat có thể dùng các implementation khác nhau tùy bản cài và cách cấu hình:

| Implementation | Ví dụ kiểu cấu hình | Giới hạn connection tiêu biểu | Thời gian chờ |
|---|---|---|---|
| Tomcat DBCP2 | `org.apache.tomcat.dbcp.dbcp2.BasicDataSourceFactory` | `maxTotal` | `maxWaitMillis` hoặc tham số tương ứng bản thư viện |
| Tomcat JDBC Pool | `org.apache.tomcat.jdbc.pool.DataSourceFactory` | `maxActive` | `maxWait` |
| HikariCP do framework quản lý | `HikariDataSource` và cấu hình framework | `maximumPoolSize` | `connectionTimeout` |
| Pool khác | Theo thư viện | Theo implementation | Theo implementation |

Không copy `maxActive` từ Tomcat JDBC Pool vào Resource DBCP2 rồi giả định nó có hiệu lực, và không đặt `maxTotal` như một property chuẩn của mọi DataSource.

Trong bài thực hành tiếp theo, ta dùng **Tomcat DBCP2** làm ví dụ. Các cấu hình chính xác phải được kiểm tra với phiên bản Tomcat, JDBC driver và pool thực tế đang dùng.

## 7. Ví dụ Context Resource tạo JDBC pool qua JNDI

Giả sử ứng dụng `orders.war` cần truy cập PostgreSQL. Trong Context descriptor thích hợp của Tomcat:

~~~xml
<Context>
    <Resource
        name="jdbc/OrdersDB"
        auth="Container"
        type="javax.sql.DataSource"
        factory="org.apache.tomcat.dbcp.dbcp2.BasicDataSourceFactory"
        driverClassName="org.postgresql.Driver"
        url="jdbc:postgresql://db.internal:5432/orders"
        username="orders_app"
        password="EXAMPLE_ONLY_USE_SECRET_MANAGEMENT"
        maxTotal="30"
        maxIdle="10"
        minIdle="5"
        maxWaitMillis="3000"
        testOnBorrow="true"
        validationQuery="SELECT 1" />
</Context>
~~~

**Đây là ví dụ học tập, chưa phải cấu hình production hoàn chỉnh.** Giá trị `password` chỉ là placeholder, không phải mật khẩu thực và sẽ không kết nối nếu không được cấp giá trị hợp lệ qua một cơ chế quản lý secret được hỗ trợ. Không commit credential database vào WAR, Git hoặc Context descriptor công khai.

Ý nghĩa một số tham số:

- `maxTotal=30`: tối đa 30 connection đang được pool quản lý theo giới hạn implementation.
- `maxIdle=10`: số connection nhàn rỗi tối đa được giữ trong pool theo chính sách.
- `minIdle=5`: mức idle tối thiểu mà pool cố duy trì theo hành vi implementation.
- `maxWaitMillis=3000`: giới hạn chờ mượn connection khi pool đã cạn; sau khi vượt ngưỡng có thể ném SQLException.
- `testOnBorrow=true` cùng `validationQuery`: kiểm tra connection được mượn trước khi sử dụng, với chi phí validation cần đo.

**Không đặt `maxTotal=200` chỉ vì Connector có `maxThreads=200`.** Số connection nên căn cứ năng lực database và thời gian giữ connection, không phải chỉ theo giới hạn worker threads.

### Vị trí Context descriptor

Có thể dùng Context XML phù hợp với cách deploy, chẳng hạn cấu hình riêng dưới cây `conf/Catalina/localhost/` của instance. Không tự suy ra Context path hoặc thêm descriptor trùng với WAR đang được auto-deploy.

Nếu dùng `GlobalNamingResources` cùng `ResourceLink` để cung cấp DataSource cho ứng dụng, phải kiểm tra tài nguyên thực sự được chia sẻ theo cấu hình đó; không giả định mọi Context có cùng tên `jdbc/OrdersDB` sẽ mặc nhiên sử dụng chung một pool.

JDBC driver cần có trên classpath mà pool factory có thể truy cập. Với resource do Tomcat container quản lý, thường phải bảo đảm driver JAR hiện diện ở vị trí thư viện Tomcat thích hợp, không chỉ trong một nơi mà classloader của pool không nhìn thấy.

## 8. Khai báo resource-ref trong web.xml

Ứng dụng có thể khai báo dependency tới DataSource:

~~~xml
<resource-ref>
    <description>Primary orders database</description>
    <res-ref-name>jdbc/OrdersDB</res-ref-name>
    <res-type>javax.sql.DataSource</res-type>
    <res-auth>Container</res-auth>
</resource-ref>
~~~

Đoạn XML nằm bên trong `web-app` của `WEB-INF/web.xml`, phù hợp namespace/schema Servlet của phiên bản ứng dụng.

`res-auth=Container` nói rằng container quản lý cơ chế xác thực resource theo hợp đồng JNDI; **nó không thay cho authentication/authorization của người dùng HTTP**. Khi nhiều HTTP user dùng chung một DataSource, chúng có thể truy cập database bằng cùng database account. Ứng dụng vẫn phải kiểm tra quyền với từng user/tenant và dùng database privilege tối thiểu cho account đó.

Đừng nhầm đường JNDI `jdbc/OrdersDB` với URL JDBC `jdbc:postgresql://...`. Một bên là tên logical resource; bên kia là địa chỉ database physical.

## 9. Mã Java mượn và trả connection đúng cách

Ví dụ Servlet tối giản dùng JNDI DataSource. Lưu ý trên Tomcat 10.1: Servlet API dùng `jakarta.servlet`, còn JNDI/JDBC chuẩn vẫn dùng `javax.naming` và `javax.sql`.

~~~java
package com.example.web;

import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import javax.naming.InitialContext;
import javax.naming.NamingException;
import javax.sql.DataSource;

import java.io.IOException;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

@WebServlet("/internal/db-ping")
public class DbPingServlet extends HttpServlet {

    private DataSource dataSource;

    @Override
    public void init() throws ServletException {
        try {
            dataSource = (DataSource) new InitialContext()
                .lookup("java:comp/env/jdbc/OrdersDB");
        } catch (NamingException e) {
            throw new ServletException("DataSource not available", e);
        }
    }

    @Override
    protected void doGet(HttpServletRequest req,
                         HttpServletResponse resp)
            throws IOException {
        long begin = System.nanoTime();
        long borrowedAt;
        boolean healthy;

        try (Connection conn = dataSource.getConnection()) {
            borrowedAt = System.nanoTime();
            try (PreparedStatement ps =
                     conn.prepareStatement("SELECT 1");
                 ResultSet rs = ps.executeQuery()) {
                healthy = rs.next();
            }
            long finishedDb = System.nanoTime();
            getServletContext().log(
                "db_borrow_ms=" + (borrowedAt - begin) / 1_000_000
                + ", db_hold_ms="
                + (finishedDb - borrowedAt) / 1_000_000
            );
        } catch (SQLException e) {
            getServletContext().log("Database operation failed", e);
            resp.sendError(HttpServletResponse.SC_SERVICE_UNAVAILABLE);
            return;
        }

        resp.setContentType("text/plain;charset=UTF-8");
        resp.getWriter().println(healthy ? "OK" : "UNAVAILABLE");
    }
}
~~~

Đây là **mã minh họa quan hệ DataSource và pool**, không phải endpoint health check để mở public. Endpoint truy vấn DB cần được hạn chế ở mạng giám sát và không chạy với tần suất quá cao trên hàng trăm instance. Bài lab cũng chưa bao gồm cơ chế authorization của endpoint nội bộ.

`try-with-resources` đảm bảo `Connection.close()` được gọi ngay cả khi SQL ném ngoại lệ. Với connection do pool quản lý, `close()` thường **trả logical connection về pool** thay vì luôn đóng TCP connection physical tới database.

Cần trả connection càng sớm càng tốt, trước khi render response dài, gọi một HTTP service khác hoặc chờ client nhận dữ liệu.

## 10. Vòng đời mượn–sử dụng–trả connection

~~~mermaid
sequenceDiagram
    participant W as Tomcat worker thread
    participant P as JDBC pool
    participant D as Database
    W->>P: getConnection()
    alt Có connection rảnh
        P-->>W: Cho mượn logical Connection
    else Pool dưới maxTotal và có thể tạo
        P->>D: Mở physical connection
        D-->>P: Connection mới
        P-->>W: Cho mượn
    else Pool cạn
        Note over W,P: Worker chờ theo maxWaitMillis
        P-->>W: Connection được trả hoặc SQLException
    end
    W->>D: PreparedStatement / query
    D-->>W: ResultSet
    W->>P: Connection.close()
    Note over P: Trả về pool nếu hợp lệ
    W-->>W: Tiếp tục xử lý response
~~~

Công thức quan trọng:

**Thời gian giữ connection** là khoảng từ lúc mượn thành công đến lúc đóng/trả lại. Nếu ứng dụng mở connection ngay khi request bắt đầu, rồi chờ 500 ms từ một dịch vụ bên ngoài mới chạy SQL 20 ms, pool bị chiếm khoảng 520 ms (cộng overhead) thay vì chỉ khoảng thời gian thật sự cần database.

Điều này làm giảm khả năng quay vòng của pool dù SQL có thể khá nhanh.

## 11. Khi pool hết connection thì thread pool bị ảnh hưởng thế nào?

Giả sử:

~~~text
Tomcat maxThreads = 200
JDBC maxTotal     = 30

Đồng thời 150 request đều cần JDBC.
  30 request đã mượn connection.
  120 request còn lại cố mượn connection.
~~~

Nếu pool đã tạo đủ connection và tất cả đang bận, những request còn lại có thể **chờ** tại `DataSource.getConnection()` cho tới khi connection được trả hoặc timeout. Trong mô hình Servlet đồng bộ, các request chờ vẫn giữ worker thread.

Hệ quả dây chuyền:

1. Pool bận, thời gian chờ mượn connection tăng.
2. Response latency tăng trước cả khi SQL được thực thi.
3. Nhiều worker thread Tomcat chuyển sang trạng thái chờ.
4. Khi request mới tới, ít thread rảnh để phục vụ.
5. Proxy và client có thể timeout, gửi retry, tạo thêm tải.
6. Một số request nhận SQLException do maxWait; ứng dụng có thể trả 503 nếu xử lý phù hợp.

**Pool JDBC cạn không nhất thiết đồng nghĩa database quá tải.** Có thể SQL chậm, transaction giữ connection quá lâu, connection leak, hoặc pool đặt quá nhỏ. Cần đo cả JDBC pool, Tomcat worker threads và database trước khi tăng giới hạn.

## 12. Không có tỷ lệ maxThreads : maxTotal cố định

Một sai lầm thường gặp là đặt:

~~~text
maxThreads = 200
maxTotal   = 200
~~~

chỉ vì nghĩ mỗi thread cần một connection. Cách này có thể mở quá nhiều kết nối database, gây tăng memory/process, lock contention, query concurrency và chi phí scheduling trong database.

Chiều ngược lại, đặt:

~~~text
maxThreads = 300
maxTotal   = 5
~~~

có thể hợp lý cho một ứng dụng chủ yếu phục vụ cache và rất ít request chạm DB, nhưng sẽ tạo hàng chờ nặng nếu mọi request cần truy vấn.

Tỷ lệ đúng tùy vào:

- Tỷ lệ request thực sự dùng database.
- Thời gian **giữ** connection, không chỉ thời gian chạy một câu SQL.
- Concurrent requests và tốc độ request đến.
- Số DataSource, số Tomcat instance và job nền dùng chung database.
- Database max connections, CPU, I/O, lock và transaction capacity.
- Sự khác biệt giữa tải trung bình, p95 và burst.
- Mục tiêu latency, timeout và chính sách từ chối tải.

Nên chọn kết quả qua đo tải thực tế, không lấy một "golden ratio" áp dụng cho mọi ứng dụng.

## 13. Ước lượng connection concurrency bằng Little's Law

Một ước lượng hữu ích khi tải tương đối ổn định:

\[
L \approx \lambda \times W
\]

Trong đó:

- `L`: số kết nối **đang được mượn** trung bình.
- `lambda`: số lượt mượn connection mỗi giây (không nhất thiết bằng HTTP requests/second).
- `W`: thời gian trung bình mỗi lượt giữ connection, tính bằng giây.

Ví dụ ứng dụng hoàn thành khoảng 120 lượt truy cập DB mỗi giây, mỗi lượt giữ connection trung bình 0,15 giây:

~~~text
Average borrowed connections
    ~= 120 borrows/s x 0.15 s/borrow
    ~= 18 connections
~~~

Một pool có `maxTotal=30` có thể là điểm khởi đầu để kiểm thử, vì có thêm headroom cho biến động. Nhưng đây chỉ là **ước lượng trung bình**, không bảo đảm p99 latency hoặc đủ sức chống burst.

Nếu mỗi request mượn hai connection tuần tự, `lambda` của pool có thể gần gấp đôi HTTP request rate. Nếu cùng một request giữ hai connection đồng thời từ các pool khác nhau, phải lập ngân sách riêng cho từng pool và lưu ý nguy cơ deadlock chéo tài nguyên.

### Giới hạn thông lượng lý thuyết do thời gian giữ connection

Nếu có 30 connection và mỗi lượt giữ trung bình 0,20 giây, một ước lượng trần theo công suất connection là:

~~~text
30 / 0.20 = khoảng 150 lượt giữ connection mỗi giây
~~~

Đây **không phải cam kết** ứng dụng đạt 150 request/giây; chưa tính SQL CPU, lock, I/O, request không dùng DB, contention và overhead. Khi latency database tăng, công suất phục vụ trên mỗi connection có thể giảm mạnh dù giới hạn maxTotal không đổi.

## 14. Ngân sách connection phải tính cho toàn bộ cluster

Một instance Tomcat chỉ là một phần của hệ thống. Database có giới hạn kết nối toàn cục và phải phục vụ nhiều nguồn:

~~~text
Database connection budget
  ├─ Tomcat A: OrdersDB pool max 30
  ├─ Tomcat B: OrdersDB pool max 30
  ├─ Tomcat C: OrdersDB pool max 30
  ├─ Background workers / scheduler
  ├─ Migration / reporting
  └─ Admin / monitoring / reserved headroom
~~~

Ví dụ:

~~~text
Database cho phép tối đa                 = 120 connections
Chừa cho background, admin, dự phòng     = 20 connections
Ngân sách còn lại cho Tomcat web nodes  = 100 connections
3 nodes x maxTotal 30                    = 90 connections
Dự phòng còn lại trong phần ngân sách    = 10 connections
~~~

Các con số chỉ là ví dụ kế hoạch; thực tế cần kiểm tra cả ứng dụng khác, replica, burst, connection từ JPA/pool thứ hai và tài khoản bị giới hạn ở database. Không lấy `max_connections` trừ đi vài connection rồi cho mọi pool sử dụng hết phần còn lại. Database có thể quá tải CPU/IO **trước khi** đạt giới hạn connection.

Nếu autoscaling từ 3 lên 6 node mà mỗi node giữ `maxTotal=30`, khả năng tối đa tăng từ 90 lên 180 connection chỉ bởi số node. Phải có connection budgeting cho mức scale tối đa, hoặc dùng tầng proxy/pool database phù hợp (ví dụ PgBouncer trong trường hợp hỗ trợ) với chính sách transaction/session semantics rõ ràng.

## 15. Tại sao tăng maxThreads có thể làm lỗi nặng hơn?

Giả sử request xử lý đồng bộ phụ thuộc vào DB và pool đã bão hòa. Tăng `maxThreads` từ 200 lên 400 có thể cho nhiều request cùng chờ connection hơn mà **không tăng** thông lượng database.

Tác động có thể:

- Tăng bộ nhớ stack và overhead thread.
- Tăng queue/waiters, dẫn đến latency đuôi (p95/p99) tăng.
- Nhiều request hết hạn ở proxy/client trước khi thực hiện xong.
- Retry storm vì client tưởng request bị lỗi.
- Tạo áp lực lock hoặc DB connection nếu đồng thời tăng maxTotal thiếu kiểm soát.
- Những endpoint không chạm DB cũng bị ảnh hưởng nếu dùng chung Executor.

Ngược lại, quá ít worker threads có thể làm CPU và database nhàn rỗi. Giải pháp không phải luôn giảm thread, mà là **đặt giới hạn dựa trên bằng chứng**, tối ưu thời gian giữ connection và kiểm soát tải đầu vào.

## 16. Timeouts nằm ở các tầng khác nhau

| Timeout | Vị trí | Tác động khi hết hạn |
|---|---|---|
| HTTP Connector `connectionTimeout` | Tomcat Connector | Timeout liên quan thời gian chờ dữ liệu/request của kết nối theo protocol; không phải deadline SQL tổng |
| JDBC pool `maxWaitMillis` | DBCP2 DataSource | Thời gian tối đa chờ mượn connection; có thể ném SQLException |
| JDBC driver connect timeout | Driver/transport | Thời gian kết nối tới DB; tên thuộc tính theo driver |
| JDBC socket/read timeout | Driver/transport | Chờ I/O database; không đồng nghĩa query timeout |
| JDBC `Statement.setQueryTimeout(...)` | Statement/driver | Yêu cầu giới hạn thời gian thực thi SQL theo hỗ trợ driver |
| Transaction timeout | Transaction manager/framework | Giới hạn transaction theo chính sách transaction manager |
| Proxy upstream read timeout | Nginx/LB | Đợi response/upstream data từ Tomcat |
| Client request deadline | Browser/API client | Client có thể bỏ cuộc dù server vẫn xử lý |
| DB server statement/lock timeout | Database | Giới hạn thời gian thực thi/đợi lock ở DB |

Không đồng nhất tất cả thành một timeout 30 giây. Một ví dụ thứ tự không hợp lý:

~~~text
Client timeout         = 2 seconds
JDBC pool maxWait      = 10 seconds
DB query timeout       = 60 seconds
Proxy read timeout     = 5 seconds
~~~

Client có thể đã bỏ cuộc trước khi worker lấy được connection. Việc tăng proxy timeout không chữa connection leak hoặc SQL không có index.

Khi đặt deadline, cần tính tổng thời gian chờ pool + SQL + xử lý ứng dụng và chọn chính sách retry/cancel hợp lý. Thực tế một số driver/transaction không dừng ngay khi client ngắt kết nối; phải kiểm chứng cách hủy statement/transaction trong stack đang dùng.

## 17. Transaction dài là nguyên nhân phổ biến gây cạn pool

Mẫu không tốt:

~~~text
begin transaction
borrow JDBC Connection
SELECT / UPDATE order
call external payment API: chờ 3 giây
send notification: chờ 1 giây
commit
close connection
~~~

Connection và các lock có thể bị giữ suốt thời gian gọi mạng. Khi 30 request cùng làm như vậy, pool 30 connection gần như không có cơ hội phục vụ request khác.

Thiết kế tốt hơn:

1. Chỉ mượn connection **khi bắt đầu phần database cần thiết**.
2. Hoàn tất SQL/transaction ngắn gọn.
3. Commit/rollback và trả connection.
4. Thực hiện công việc ngoài database theo cơ chế phù hợp.
5. Nếu cần bảo đảm sự nhất quán giữa DB và message, dùng transactional outbox hoặc workflow state machine thay vì giữ transaction qua network call.

Không thể tách transaction tùy ý nếu nghiệp vụ yêu cầu atomicity. Khi đó cần thiết kế trạng thái, retry, idempotency và cơ chế bù trừ thay vì hy vọng một connection có thể giữ mãi.

## 18. Connection leak và việc đóng connection

**Connection leak** xảy ra khi ứng dụng mượn connection nhưng không trả về pool, ví dụ exception đi qua nhánh xử lý thiếu `finally` hoặc code giữ Connection trong cache/session.

Mẫu cần tránh:

~~~java
Connection conn = dataSource.getConnection();
PreparedStatement ps = conn.prepareStatement("SELECT 1");
// Nếu executeQuery() ném ngoại lệ, conn có thể không được close.
ps.executeQuery();
~~~

Mẫu đúng:

~~~java
try (Connection conn = dataSource.getConnection();
     PreparedStatement ps = conn.prepareStatement("SELECT 1");
     ResultSet rs = ps.executeQuery()) {
    if (rs.next()) {
        // Xử lý dữ liệu.
    }
}
~~~

Cần đóng cả `ResultSet`, `PreparedStatement` và `Connection` khi hoàn tất. Nếu bật transaction thủ công (`setAutoCommit(false)`), phải có nhánh commit/rollback rõ ràng trước khi trả connection. Trả một connection với transaction dang dở có thể khiến pool/driver phải cleanup, gây lỗi hoặc kéo dài thời gian mượn.

Không lưu `Connection` trong `HttpSession`, static field, singleton mutable hoặc dùng chung giữa thread. `Connection` do pool cho mượn thường có vòng đời gắn với một đơn vị công việc.

### Phát hiện connection bị giữ quá lâu

DBCP2 và các pool khác có tính năng theo dõi abandoned/leak theo cấu hình riêng. Dùng chúng để **điều tra**, không bật đóng connection tùy tiện khi production có transaction hợp lệ lâu. Cơ chế thu hồi quá sớm có thể giết một transaction đang chạy bình thường.

Tốt nhất là đo **borrow duration**, request trace, DB transaction age và stack của thread trước khi kết luận leak.

## 19. Pool cạn không luôn do leak

Khi `numActive = maxTotal` và `numIdle = 0`, ít nhất có bốn khả năng:

| Tình huống | Dấu hiệu gợi ý | Hướng xử lý |
|---|---|---|
| SQL chậm | DB query latency tăng, slow query/lock tăng | Query plan, index, lock, I/O |
| Transaction giữ connection dài | Pool active cao nhưng số SQL đang chạy thấp | Rà transaction boundary, external calls trong transaction |
| Connection leak | Active tăng và không giảm sau tải, thread không còn query hữu ích | Audit close paths, profiler/leak detection |
| Pool quá nhỏ so với tải hợp lệ | DB còn headroom, borrow wait cao khi traffic tăng | Tăng có kiểm thử trong ngân sách DB và tối ưu hold time |

Còn một tình huống khác: database connection không được tạo vì credential/TLS/network sai. Khi đó pool có thể **không có connection nào khả dụng**, nhưng chỉ tăng `maxTotal` hoặc worker thread sẽ không chữa lỗi.

Cần quan sát đồng thời log của pool và database, không dùng một số metric làm chẩn đoán duy nhất.

## 20. Async Servlet và virtual threads không làm pool JDBC vô hạn

Async Servlet có thể giải phóng worker thread HTTP khi request đang chờ một công việc khác. Nhưng nếu công việc đó chạy bằng blocking JDBC:

~~~text
Servlet request -> start async
    |
    v
Executor khác -> DataSource.getConnection()
    |
    v
Chờ pool JDBC hoặc thực thi SQL
~~~

thì vẫn có **một thread/task** đang chờ kết nối hoặc kết quả DB trong executor tương ứng. Async giảm việc giữ worker thread ban đầu, nhưng **không** tăng tổng số connection và không biến driver JDBC blocking thành non-blocking.

Một số phiên bản Tomcat và JDK hỗ trợ executor dùng **virtual threads**. Virtual threads có thể giảm chi phí thread của nhiều thao tác chờ, song số JDBC connection, giới hạn database, lock contention và timeout **vẫn hữu hạn**. Không đổi sang virtual threads rồi tăng lượng SQL đồng thời vô hạn.

Khi cần lượng truy cập DB rất lớn, xem xét thêm cache, batching, queue, read replica, tối ưu query hoặc mô hình data access phù hợp; không chỉ thay đổi kiểu thread.

## 21. Nhiều DataSource và chia sẻ tài nguyên

Một ứng dụng có thể dùng:

~~~text
jdbc/OrdersPrimary  -> pool maxTotal 30
jdbc/OrdersReadOnly -> pool maxTotal 20
jdbc/AuditDB        -> pool maxTotal 10
~~~

Các pool độc lập có giới hạn riêng, nhưng có thể cùng trỏ tới **một database server/cluster**. Ngân sách tổng phải tính các connection mà database nhận được thực tế.

Ví dụ request đọc đơn hàng rồi ghi audit có thể mượn connection của cả hai pool. Nếu giữ connection Primary trong khi chờ Audit pool, khi tải tăng có thể xảy ra **đợi tài nguyên chéo**. Nếu hai luồng giao dịch mượn pool theo thứ tự ngược nhau, nguy cơ deadlock ở mức ứng dụng cũng cần xem xét.

Giải pháp:

- Hạn chế giữ đồng thời nhiều connection khi không cần thiết.
- Áp dụng thứ tự mượn tài nguyên thống nhất nếu phải dùng nhiều pool.
- Đặt timeout và xử lý thất bại rõ ràng.
- Giữ transaction nhỏ, không giữ connection xuyên qua network call hoặc queue wait.
- Đo theo từng DataSource, không chỉ tổng số JDBC connections của process.

Một shared Tomcat Executor có thể phục vụ nhiều ứng dụng nhưng **không mặc nhiên chia sẻ JDBC pool** giữa các ứng dụng; phụ thuộc Resource/ResourceLink và cấu hình cụ thể.

## 22. Kết nối database vật lý và tái sử dụng qua pool

Khi một request gọi `getConnection()`, DataSource không nhất thiết tạo TCP connection mới:

1. Nếu có physical connection nhàn rỗi, trả một logical handle phù hợp.
2. Nếu chưa đạt giới hạn và có thể mở thêm, pool tạo connection mới.
3. Nếu mọi connection đều bận, có thể chờ đến khi được trả.
4. Nếu hết thời gian chờ, có thể ném ngoại lệ.
5. Nếu connection hỏng hoặc hết hạn, pool có thể kiểm tra và thay thế.

Việc trả `Connection.close()` về pool thường cho phép tái sử dụng physical connection, giúp giảm chi phí bắt tay TCP, TLS, authentication DB và thiết lập session.

Tuy nhiên, giữ số connection nhàn rỗi quá lớn cũng có chi phí ở database. `minIdle` và `initialSize` cần cân bằng với tải và số instance sau autoscaling.

Pool validation như `testOnBorrow` giúp phát hiện connection không còn dùng được, nhưng nếu chạy `SELECT 1` trước mỗi lần mượn thì cũng tăng round-trip. Một số pool hỗ trợ khoảng thời gian bỏ qua validation lặp lại hoặc keepalive/background tests; chọn theo implementation và đo thực tế.

## 23. Monitoring ba tầng: Tomcat, DataSource và database

### Tomcat request/Executor

Theo dõi:

- Current threads busy và total/current thread count.
- Request count, throughput, latency p50/p95/p99.
- HTTP 5xx, timeout, client abort và connection reset.
- Connector/Executor nào thực sự xử lý request.
- Thread dump khi xuất hiện nhiều worker chờ `getConnection()`.

### Connection pool

Theo dõi:

- Active/borrowed connections, idle connections, pool max.
- Thời gian chờ mượn connection (borrow wait) và số waiters nếu pool hỗ trợ.
- Số timeout/failure khi mượn.
- Connection hold duration.
- Connection creation/destruction/validation failures.
- Leak/abandoned warnings và pool shutdown errors.

Với Tomcat DBCP2, một số giá trị có thể được công bố qua JMX hoặc các API monitoring khi được bật. Tên MBean/attribute phụ thuộc phiên bản, factory và cấu hình; không hard-code một ObjectName mà chưa xác minh.

### Database

Theo dõi:

- Active/idle database sessions và giới hạn kết nối.
- Query execution time, lock waits, deadlocks.
- CPU, memory, I/O, buffer cache và disk latency.
- Slow queries, long-running transactions, blocked sessions.
- Connection/authentication errors và transaction rollback.
- Replication lag nếu dùng read replica.

**Ba tầng phải được đặt chung trên timeline.** Ví dụ pool active luôn 30/30, request latency tăng và DB lock waits tăng có thể chỉ tới transaction contention; nếu DB nhàn rỗi nhưng pool active không giảm, cần tìm code giữ connection hoặc external call trong transaction.

## 24. Thread dump giúp nhìn thấy request chờ pool

Khi Tomcat chậm, một thread dump có thể cho thấy nhiều worker đang ở vùng gọi connection pool, ví dụ các frame liên quan đến DataSource/borrowObject/getConnection.

Ví dụ thao tác chẩn đoán JVM trong môi trường được phép:

~~~bash
jcmd <JAVA_PID> Thread.print
~~~

Đây là lệnh cho quản trị viên trên đúng host/JVM, không dành để gọi từ endpoint HTTP. Thay `<JAVA_PID>` bằng PID thực; cần quyền truy cập JVM phù hợp và công cụ JDK nếu môi trường cung cấp.

Đừng kết luận chỉ từ một thread dump. So sánh nhiều thời điểm, tương quan với pool active/idle/wait time, DB slow queries và request traces.

Một số runtime có thể hiện nhiều thread trạng thái WAITING nhưng không phải chúng đều chờ JDBC pool. Cần xem stack traces và tên thread/executor cùng metric của đúng DataSource.

## 25. Thiết kế timeout và hành vi khi quá tải

Khi pool hết connection, request phải có chính sách rõ ràng:

1. Chờ tối đa một thời gian có giới hạn để mượn connection.
2. Nếu không có connection, trả lỗi phù hợp (ví dụ ứng dụng có thể trả HTTP 503 khi DB tạm thời không sẵn sàng).
3. Ghi metrics lỗi mượn nhưng không lộ credential/SQL bí mật.
4. Hạn chế retry đồng thời; dùng backoff/jitter và idempotency đối với thao tác ghi.
5. Nếu có queue, đặt queue size hữu hạn và giới hạn thời gian tồn tại.
6. Khi database quá tải, cân nhắc admission control/circuit breaker phù hợp thay vì để mọi request xếp hàng vô hạn.

### Retry có thể làm nghẽn nặng hơn

Ví dụ mỗi client retry ngay khi gặp 503 trong khi pool đang bão hòa sẽ tăng request arrival rate. Nếu request POST đã commit nhưng response chưa tới client, retry mù còn có thể tạo đơn trùng.

Với nghiệp vụ ghi, dùng idempotency key và endpoint kiểm tra trạng thái. Với lỗi mượn connection, phân biệt lỗi timeout tạm thời với credential sai hoặc DB endpoint không truy cập được; những lỗi cấu hình cố định không nên retry vô hạn.

## 26. Kích thước pool trong rolling deployment và autoscaling

Khi deploy mới, có thể có **node cũ và node mới chạy đồng thời**:

~~~text
Trước rollout:
    3 nodes x 30 connections = 90

Trong rollout có thêm 1 canary node:
    4 nodes x 30 connections = 120
~~~

Nếu ngân sách cho web tier chỉ có 100 connection, rollout canary có nguy cơ vượt ngân sách dù trạng thái steady-state 90 là hợp lý.

Khi planning cần tính:

- Số node tối đa khi rolling update (surge capacity).
- Nhu cầu pool initialization/warm-up của node mới.
- Các job scheduler có thể chạy trùng trên bản cũ và bản mới.
- Mỗi node có bao nhiêu DataSource trỏ tới cùng database.
- Mức dự phòng cho admin, migrations, reporting và sự cố.
- Thời gian connection cũ được giải phóng sau drain/shutdown.

Pool là tài nguyên gắn với lifecycle Context/instance. Khi redeploy, ứng dụng phải **trả mọi borrowed connection**, ngừng job nền và để pool được đóng/giải phóng theo vòng đời. Không giữ DataSource hoặc Connection của classloader cũ qua một thread tự tạo không được cleanup.

## 27. JNDI DataSource hay pool của framework?

Có hai mô hình phổ biến:

**Container-managed via JNDI:** Tomcat tạo DataSource trong Context và ứng dụng lookup `java:comp/env/jdbc/OrdersDB`. Pool được cấu hình ở Tomcat.

**Application-managed:** framework như Spring Boot tự tạo HikariCP DataSource từ cấu hình ứng dụng. Tomcat vẫn có request thread pool nhưng connection pool do framework quản lý.

Không nên vô tình tạo **hai pool** cùng trỏ một database vì một phần code lookup JNDI còn phần khác dùng DataSource mặc định framework. Điều đó gây tăng số connection thực tế và làm monitoring sai lệch.

Hãy chọn một cơ chế chính, sau đó xác minh:

- Bean/DataSource nào thực sự được dependency injection vào service/DAO.
- Bao nhiêu pool object và physical connection xuất hiện trong database.
- Config pool được đặt ở Tomcat Context hay trong framework.
- Cách đóng pool khi Context dừng và cách mở lại sau redeploy.
- Cơ chế rotation credential và network/TLS của JDBC driver.

Nếu dùng JNDI DataSource, framework vẫn có thể quản lý transaction và truy cập DataSource đó thông qua cấu hình phù hợp; "container-managed resource" không có nghĩa mọi transaction tự được Tomcat quản lý.

## 28. Bài thực hành kiểm chứng trên staging

**Bối cảnh:** Tomcat 10.1, Java 17, PostgreSQL trong môi trường kiểm thử; ứng dụng `/orders` có một endpoint dùng JDBC. Mục tiêu là quan sát cách thread pool bị ảnh hưởng khi connection pool nhỏ.

### Bước A — cấu hình hai pool

Tạo Connector thử nghiệm:

~~~xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    maxThreads="40"
    minSpareThreads="10"
    connectionTimeout="20000" />
~~~

Tạo JNDI DataSource DBCP2:

~~~xml
<Resource
    name="jdbc/OrdersDB"
    auth="Container"
    type="javax.sql.DataSource"
    factory="org.apache.tomcat.dbcp.dbcp2.BasicDataSourceFactory"
    driverClassName="org.postgresql.Driver"
    url="jdbc:postgresql://db.internal:5432/orders"
    username="orders_app"
    password="EXAMPLE_ONLY_USE_SECRET_MANAGEMENT"
    maxTotal="5"
    maxWaitMillis="2000"
    maxIdle="5"
    minIdle="1" />
~~~

Hai đoạn phải được đặt vào **vị trí XML phù hợp**: Connector trong `Service` của `server.xml`, Resource trong Context descriptor được phê duyệt. Mật khẩu chỉ là placeholder, không dùng nguyên văn; JDBC driver phải được Tomcat load được.

### Bước B — quan sát request đồng bộ

1. Deploy một endpoint gọi SQL đơn giản qua JNDI và luôn trả connection bằng try-with-resources.
2. Chạy request riêng lẻ; ghi thời gian mượn connection và thời gian giữ connection.
3. Dùng công cụ tải chỉ trong staging để tăng concurrent requests từ 1 → 5 → 10 → 30.
4. Đọc metric active/idle của pool, busy threads của Connector và latency p95/p99.
5. Quan sát khi `numActive` chạm 5: request tiếp phải đợi mượn hoặc timeout tùy thời gian giữ.
6. Xác nhận ứng dụng xử lý SQL/pool timeout phù hợp và không lộ stack trace cho client.
7. Sau khi ngừng tải, active connections giảm về 0, idle ở mức do pool quy định.
8. Tăng `maxTotal` từng bước **chỉ nếu** database còn headroom và pool wait thực sự là bottleneck; đo kết quả.
9. Thử giảm thời gian giữ connection bằng cách loại bỏ chờ network/khối code thừa trong transaction.
10. Kiểm tra Thread dump và database query statistics để phân biệt chờ pool với query chậm.

### Bước C — load test có kiểm soát

Nếu môi trường có k6 và endpoint lab nội bộ, ví dụ:

~~~javascript
import http from "k6/http";

export const options = {
    vus: 20,
    duration: "60s"
};

export default function () {
    http.get("https://staging.example.test/orders/internal/db-ping");
}
~~~

Chỉ chạy với endpoint staging đã được bảo vệ và dữ liệu kiểm thử, sau khi xác nhận công cụ được cài. Không dùng script này để stress production hay một database dùng chung không có quyền thử tải.

Cần ghi lại CPU/DB I/O cùng metrics của Tomcat/pool trước và sau; không kết luận từ một giá trị requests/second duy nhất.

## 29. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Bước kiểm tra ưu tiên |
|---|---|---|
| `CannotGetJdbcConnectionException` hoặc SQLException khi tải tăng | Pool hết connection hoặc DB không thể tạo connection | Active/idle/wait, pool max, DB availability |
| HTTP latency tăng nhưng CPU Tomcat thấp | Worker bị chặn ở pool hoặc DB I/O | Thread dump, borrow wait, DB query/lock |
| Tăng maxThreads không tăng throughput | Database/pool là bottleneck | Pool active, DB saturation và hold duration |
| Tăng maxTotal làm DB chậm hơn | Quá nhiều query đồng thời, lock/CPU/I/O tăng | Database monitoring, undo change nếu cần |
| Pool active không giảm sau tải | Leak hoặc task/transaction giữ connection | Try-with-resources, code paths, abandoned detection |
| Pool gần như rảnh nhưng Tomcat nhiều request đợi | Thread/Executor hoặc dependency khác là bottleneck | Busy threads, stack traces, other queues |
| Có rất nhiều DB connections dù pool từng node nhỏ | Nhiều node, nhiều DataSource, rolling surge hoặc pool trùng | Inventory instance, DB sessions theo app |
| JNDI lookup `NameNotFoundException` | Sai JNDI name, Context Resource chưa deploy | `java:comp/env`, Resource, resource-ref |
| `ClassNotFoundException` của JDBC driver | Driver không có trên classpath container phù hợp | Tomcat libs, version driver, startup log |
| `Invalid password` hoặc SSL connection error | Credential/TLS DB sai | Secret rotation, JDBC URL, CA trust, network |
| Request trả 503 sau vài giây | `maxWaitMillis` timeout và app map lỗi sang 503 | Pool metrics, borrow wait, retry policy |
| 502/504 từ reverse proxy | Proxy hết thời gian chờ request DB quá lâu | Proxy timeout vs JDBC pool/DB timeout |
| Connection mới không tạo sau deployment | Driver/DB lỗi hoặc pool config không hợp lệ | Startup logs, JMX pool, DB connectivity |
| Query có lúc nhanh, có lúc rất chậm | Lock contention, GC, I/O hoặc pool queue | Trace tách wait pool/execute SQL/response |
| Không rõ pool nào được dùng | App-managed Hikari và JNDI pool cùng tồn tại | Bean wiring, Resource definitions, DB session labels |

Đừng khắc phục mọi lỗi bằng cách tăng `maxTotal` hoặc `maxThreads`. Phải xác định **request đang chờ thread, chờ connection, chờ database hay chờ hệ thống khác**.

## 30. Bảo mật và quyền của DataSource

Pool là cơ chế hiệu năng, không phải ranh giới phân quyền nghiệp vụ. Khi nhiều request dùng chung database account, ứng dụng phải kiểm tra user/tenant permissions trước khi truy xuất dữ liệu.

Cần:

- Dùng database account có quyền tối thiểu và tách quyền đọc/ghi nếu kiến trúc yêu cầu.
- Không lưu password/secret trong source code, WAR, log hoặc repository.
- Sử dụng cơ chế secret injection/PropertySource được Tomcat và môi trường hỗ trợ, **không giả định XML tự nội suy biến môi trường**.
- Giới hạn đường mạng từ Tomcat tới database bằng firewall/security group.
- Cân nhắc TLS giữa Tomcat và database, xác minh CA/hostname theo JDBC driver.
- Không trả stack trace JDBC, SQL text chứa dữ liệu nhạy cảm hoặc credential trong HTTP response.
- Tránh log giá trị connection URL nếu có nhúng secret.
- Nếu dùng JMX remote để xem pool metrics, bảo vệ JMX bằng mạng/identity policy; MBean có thể có operation nhạy cảm.
- Không đặt `Connection` trong `HttpSession` hoặc truyền nó qua nhiều request/user.

`auth=Container` trong JNDI Resource không có nghĩa database hiểu được danh tính từng user HTTP; phân quyền của app và database là hai tầng riêng.

## 31. Checklist vận hành production

- [ ] Đã xác định Connector dùng worker thread riêng hay shared `Executor`.
- [ ] Biết `maxThreads`, `maxConnections`, `acceptCount` khác nhau như thế nào.
- [ ] Đã kiểm kê mọi DataSource và loại pool: DBCP2, Tomcat JDBC Pool, HikariCP hoặc khác.
- [ ] Cấu hình đúng tên tham số của pool, không nhầm `maxTotal` với `maxActive`.
- [ ] Resource JNDI có tên đúng, driver classpath đúng, credential được bảo vệ.
- [ ] Mọi code path dùng `try-with-resources` hoặc cleanup tương đương để trả connection.
- [ ] Không giữ connection xuyên qua network call, streaming response hoặc thời gian chờ dài khi không cần.
- [ ] Transaction boundary, commit/rollback và timeout có thiết kế rõ ràng.
- [ ] Connection pool max tính theo **toàn bộ node và toàn bộ DataSource**, gồm cả surge lúc rollout.
- [ ] Database có đủ connection budget và năng lực CPU/I/O, không chỉ giới hạn max_connections.
- [ ] Có metrics busy threads, borrow wait, active/idle connections, JDBC errors và DB slow queries.
- [ ] Có cảnh báo pool saturation, leak, DB unavailable và tail latency tăng.
- [ ] Các timeout của proxy, client, JDBC pool, query và transaction không mâu thuẫn nguy hiểm.
- [ ] Client retry có backoff/idempotency và không tạo retry storm.
- [ ] Đã phân biệt blocking JDBC với Async Servlet hoặc virtual-thread executor.
- [ ] Tải thực tế được đo trên staging trước khi chỉnh `maxThreads`/`maxTotal`.
- [ ] Có khả năng rollback tham số pool/thread khi database chịu tải xấu hơn.
- [ ] Pool được đóng và connection được nhả đúng trong reload/redeploy/shutdown.
- [ ] Không mở endpoint DB ping hoặc JMX nhạy cảm trực tiếp ra Internet.
- [ ] Runbook xác định rõ tình huống pool cạn do leak, SQL chậm, transaction dài hay tải hợp lệ.

**Kết luận:** Thread pool của Tomcat quyết định khả năng thực thi request đồng thời, còn JDBC connection pool quyết định có bao nhiêu đơn vị công việc được truy cập database đồng thời qua một DataSource. Trong request Servlet đồng bộ, khi `getConnection()` phải chờ, **worker thread vẫn bị chiếm**, khiến nghẽn database có thể lan lên HTTP layer. Thiết kế production tốt không chọn số connection bằng số thread một cách máy móc, mà đo thời gian giữ connection, giới hạn tải, tính ngân sách theo toàn bộ cluster, trả tài nguyên đúng lúc và quan sát đồng thời Tomcat, pool cùng database.

