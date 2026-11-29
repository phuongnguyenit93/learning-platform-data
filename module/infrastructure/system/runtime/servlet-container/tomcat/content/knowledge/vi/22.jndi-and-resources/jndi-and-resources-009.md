# Vòng đời tài nguyên khi reload, redeploy và shutdown

Ứng dụng Java chạy trên Apache Tomcat thường sử dụng các tài nguyên không thuộc bản thân request: JDBC connection pool, JNDI DataSource, Jakarta Mail Session, JMS client, executor, cache, HTTP client hoặc tài nguyên đặt trong `GlobalNamingResources`. Những tài nguyên này có thể giữ socket, thread, connection, bộ nhớ native và đối tượng Java. Khi một web application được **reload**, **redeploy** hoặc khi Tomcat **shutdown**, việc đóng sai hoặc không đóng các tài nguyên ấy có thể làm gián đoạn request, giữ lại classloader cũ, cạn kết nối database hoặc khiến ứng dụng khác mất dịch vụ.

Một quy tắc quan trọng của Jakarta Servlet và Tomcat là phân biệt **resource handle do ứng dụng mượn**, **tài nguyên JNDI do Context quản lý**, **tài nguyên JNDI global do Server quản lý** và **tài nguyên do ứng dụng tự tạo**. Không phải đối tượng nào lấy từ `InitialContext.lookup()` cũng nên được ứng dụng gọi `close()` khi Context dừng. Ngược lại, nếu ứng dụng tự tạo một executor hoặc connection pool và quên hủy, Tomcat thường không thể biết cách đóng chính xác.

Bài học thuộc chương **JNDI và tài nguyên** của module vận hành Apache Tomcat. Nội dung sử dụng Tomcat **10.1** và Java/Jakarta Servlet hiện đại làm ngữ cảnh; hướng dẫn nhận diện ownership, phân biệt các sự kiện vòng đời, dùng `Resource`/`ResourceLink` và `closeMethod`, lập lịch shutdown an toàn, xử lý pool/JDBC leak, quan sát trạng thái và thực hành kiểm chứng qua nhiều lần deploy.

> **Nguyên tắc xuyên suốt:** Thành phần tạo và sở hữu tài nguyên chịu trách nhiệm hủy nó, trừ khi hợp đồng container hoặc thư viện chỉ định khác. **Luôn đóng JDBC `Connection` mượn từ pool; không tự đóng `DataSource` do Tomcat quản lý; phải đóng pool do ứng dụng tự tạo.** Với `ResourceLink` tới global resource, một webapp dừng không đồng nghĩa toàn bộ tài nguyên chia sẻ được phép dừng.

## 1. Tại sao vòng đời tài nguyên là vấn đề production?

Một lần deploy WAR có thể trông như đã thành công dù vẫn còn tài nguyên của phiên bản trước:

- Các connection còn active nhưng không được trả lại pool.
- Thread background tiếp tục chạy code do classloader của WAR cũ nạp.
- Global singleton giữ reference tới object của Context vừa undeploy.
- Cơ chế reconnect mở thêm pool mới trong lúc pool cũ chưa đóng.
- Resource bị đóng bởi một webapp nhưng webapp khác vẫn đang sử dụng.
- Stop/restart nhận tín hiệu từ orchestrator nhưng tác vụ nền không kết thúc trước deadline.
- JNDI lookup sau Context stop thất bại, nhưng task cũ vẫn tiếp tục retry.
- Database đạt `max_connections` sau nhiều lần redeploy.

Những hiện tượng này liên quan chặt chẽ tới kiến trúc Tomcat, servlet lifecycle, classloader, triển khai WAR và vận hành production. Chỉ restart toàn bộ JVM thường làm tình trạng tạm thời biến mất; muốn xử lý triệt để phải biết **resource được sở hữu bởi ai và được đóng ở mốc nào**.

### 1.1. Các loại tài nguyên khác nhau

| Tài nguyên | Ví dụ | Chi phí cần dọn |
|---|---|---|
| JDBC connection | Một `java.sql.Connection` đang mượn | Transaction, socket/connection lease, statement |
| Connection pool | DBCP 2 hoặc Tomcat JDBC pool | Nhiều kết nối vật lý, housekeeping thread, MBean |
| JNDI object | `java:comp/env/jdbc/OrdersDB` | Object factory, resource instance và naming entry |
| Global resource | `GlobalNamingResources` + `ResourceLink` | Được nhiều Context dùng, phạm vi Server |
| Executor/timer | `ScheduledExecutorService` | Thread, queue, task chưa kết thúc |
| Message/HTTP client | JMS consumer, HTTP connection manager | Socket, listener, async callback |
| Application cache | Local cache, file watcher | Reference tới webapp class và memory |
| Servlet instance/listener | Servlet, Filter, `ServletContextListener` | Cleanup callback theo vòng đời Context |

Không đánh đồng `JNDI lookup` với `new Connection`. Lookup thường trả về DataSource/handle; khi gọi `getConnection()`, pool cấp một connection cần được trả về bằng `close()`.

## 2. Phân cấp ownership: JVM, Server, Context, ứng dụng, request

Tomcat có các phạm vi sống khác nhau:

~~~mermaid
flowchart TD
    J["JVM process"] --> S["Tomcat Server"]
    S --> G["GlobalNamingResources"]
    S --> H["Host/Engine và các Context"]
    H --> A["Context /orders: JNDI namespace"]
    H --> B["Context /billing: JNDI namespace"]
    A --> R["Resource: jdbc/OrdersDB"]
    B --> L["ResourceLink: jdbc/SharedDB"]
    L --> G
    A --> P["App-owned executor/cache"]
    R --> C["JDBC Connection được mượn theo request"]
~~~

Sơ đồ mang tính logic, không khẳng định mọi tài nguyên luôn được tạo ngay lúc start. Việc khởi tạo thực tế có thể xảy ra khi JNDI lookup lần đầu hoặc khi factory/pool thực hiện eager initialization.

| Phạm vi | Được tạo khi | Thường kết thúc khi | Owner |
|---|---|---|---|
| Request/transaction | Mượn Connection hoặc mở Statement | Kết thúc operation, kể cả exception | Code mượn handle |
| Application-owned object | Ứng dụng tự tạo client, pool, executor | App/Context stop hoặc bean destroy | Ứng dụng/framework |
| Context JNDI Resource | Theo Context config và factory; thường lazy khi lookup | Context stop/reload/undeploy | Tomcat Context |
| Global JNDI Resource | Server global config và factory | Server stop, hoặc quản trị lifecycle riêng | Tomcat Server |
| JVM singleton/registry | Khi class/provider được khởi tạo | JVM stop hoặc unregister rõ ràng | Runtime hoặc thành phần tạo |

**Quyết định cleanup theo ownership thực tế, không theo nơi code đang chạy.** Một webapp có thể lookup global DataSource nhưng không trở thành chủ sở hữu global pool.

## 3. JNDI namespace của một ứng dụng

Tomcat cấp cho từng web application một naming context, thông thường truy cập qua `java:comp/env`. Ví dụ:

~~~text
java:comp/env/
    jdbc/OrdersDB
    mail/NotificationSession
    config/RetryLimit
~~~

Đây không phải thư mục filesystem. JNDI là cơ chế đặt tên và tra cứu object/resource theo namespace.

### 3.1. Ví dụ khai báo Resource trong Context

Fragment Context descriptor cho một pool JDBC thuộc ứng dụng:

~~~xml
<Context>
    <Resource name="jdbc/OrdersDB"
              auth="Container"
              type="javax.sql.DataSource"
              factory="org.apache.tomcat.dbcp.dbcp2.BasicDataSourceFactory"
              driverClassName="org.postgresql.Driver"
              url="jdbc:postgresql://db.internal:5432/orders"
              username="orders_app"
              password="VALUE_PROVIDED_BY_SECURE_CONFIG"
              initialSize="2"
              maxTotal="20"
              maxIdle="8"
              minIdle="2"
              maxWaitMillis="5000"
              testOnBorrow="true"
              validationQuery="SELECT 1"
              singleton="true"
              closeMethod="close" />
</Context>
~~~

Đây là **fragment minh họa**, không phải file để copy trực tiếp vào production. `password` chỉ là placeholder; Tomcat không tự diễn giải mọi chuỗi placeholder. Phải dùng nguồn secret/configuration được hệ thống triển khai và kiểm chứng.

Điểm cần nhớ:

- `Resource.name="jdbc/OrdersDB"` là tên tương đối với `java:comp/env`.
- `type="javax.sql.DataSource"` **vẫn** dùng package `javax.sql` trong Tomcat 10.1; Jakarta migration không đổi Java SE JDBC API.
- `BasicDataSourceFactory` là DBCP 2 mà Tomcat phân phối; các thuộc tính `maxTotal`/`maxWaitMillis` là thuộc pool này.
- `singleton=true` nghĩa là các lookup của resource trả về cùng một instance do factory/context quản lý; đây **không** phải một Connection duy nhất cho mọi request.
- `closeMethod="close"` yêu cầu gọi phương thức zero-argument của resource khi không còn cần nữa. Với Context `DataSource` hỗ trợ `AutoCloseable` của DBCP 2 và pool mặc định phù hợp, Tomcat 10.1 có cơ chế mặc định close; khai báo rõ có thể giúp chính sách dễ kiểm tra.
- Nếu đổi sang `org.apache.tomcat.jdbc.pool.DataSourceFactory`, cấu hình pool khác, ví dụ `maxActive`/`maxWait`; không sao chép nguyên các thuộc tính DBCP 2 sang Tomcat JDBC pool.

### 3.2. Khai báo dependency trong web.xml

Có thể thêm `resource-ref` để mô tả nhu cầu của ứng dụng:

~~~xml
<resource-ref>
    <res-ref-name>jdbc/OrdersDB</res-ref-name>
    <res-type>javax.sql.DataSource</res-type>
    <res-auth>Container</res-auth>
</resource-ref>
~~~

Trong Tomcat, khi Resource đã khai báo trong Context, không bắt buộc phải khai báo trùng trong `web.xml`, nhưng việc giữ `resource-ref` hữu ích để tài liệu hóa hợp đồng triển khai.

### 3.3. Tra cứu DataSource trong ứng dụng

~~~java
import javax.naming.InitialContext;
import javax.sql.DataSource;

DataSource ds = (DataSource) new InitialContext()
    .lookup("java:comp/env/jdbc/OrdersDB");
~~~

Lookup trả về một DataSource. Bản thân thao tác lookup không đồng nghĩa có một JDBC Connection đang mở dành riêng cho request.

Không lưu `InitialContext` hay DataSource Context-specific trong static cache sống xuyên các lần redeploy qua classloader chung. Nếu dùng injection `@Resource` hoặc framework-managed injection, vẫn cần hiểu ai sở hữu resource.

## 4. Connection được mượn từ pool phải được trả lại

Đây là lớp cleanup quan trọng nhất ở mức request.

### 4.1. Mẫu Java đúng với try-with-resources

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class OrderRepository {
    private final DataSource dataSource;

    public OrderRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public long countOrders() throws SQLException {
        String sql = "SELECT COUNT(*) FROM orders";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement =
                 connection.prepareStatement(sql);
             ResultSet rows = statement.executeQuery()) {

            if (rows.next()) {
                return rows.getLong(1);
            }
            return 0L;
        }
    }
}
~~~

`Connection.close()` đối với một Connection được cấp từ pool thường **trả lease về pool**, không nhất thiết đóng socket vật lý ngay. Khi resource thực sự bị đóng thì pool có thể đóng những kết nối vật lý của nó theo implementation.

Mỗi lần borrow cần đóng đầy đủ trong `finally` hoặc try-with-resources, kể cả khi xảy ra timeout, exception hoặc request bị hủy.

### 4.2. Điều không nên làm

~~~java
// SAI: lưu Connection lâu dài trong field/session.
static Connection sharedConnection;

// SAI: chỉ đóng DataSource mà quên connection đang mượn.
dataSource.getConnection().createStatement().executeQuery("SELECT 1");

// SAI: ứng dụng tự đóng pool JNDI do container sở hữu.
((AutoCloseable) dataSource).close();
~~~

Một `Connection` không nên được chia sẻ mặc định giữa các request đồng thời. Không đặt Connection/PreparedStatement vào `HttpSession`, singleton hoặc static field rồi kỳ vọng chúng tự an toàn khi reload.

### 4.3. Transaction còn mở khi dừng

Nếu stop xảy ra trong lúc transaction chưa commit/rollback:

- Application phải có deadline, statement/query timeout và khả năng xử lý cancel.
- Cleanup phải rollback hoặc xử lý transaction theo chính sách.
- Pool bị stop có thể làm các tác vụ đang dùng connection thất bại.
- Không dựa vào pool tự quyết định nghiệp vụ có nên commit.

**Đóng connection không thay thế transaction semantics.** Hãy dùng transaction manager/framework phù hợp hoặc rollback rõ khi quản lý transaction thủ công.

## 5. Singleton Resource, closeMethod và thời điểm khởi tạo

Theo tài liệu Tomcat 10.1, `Resource` có các thuộc tính như:

| Thuộc tính | Ý nghĩa |
|---|---|
| `name` | Tên JNDI tương đối với `java:comp/env` |
| `type` | Kiểu object ứng dụng mong đợi |
| `auth` | `Container` hay `Application` |
| `singleton` | Nếu `true`, lookup trả về một resource instance cho definition |
| `closeMethod` | Tên phương thức không tham số để cleanup singleton |
| `scope` | `Shareable` hoặc `Unshareable` theo semantics của resource manager |
| `factory` | Object factory dùng tạo resource |

`singleton` mặc định là `true`. Nếu `singleton=false`, `closeMethod` bị bỏ qua theo hợp đồng cấu hình. Đừng dùng `singleton=false` để “không cần dọn pool”: mỗi lookup có thể tạo instance khác và việc hủy chúng sẽ khó quản lý hơn.

### 5.1. Khi nào Resource thật sự được tạo?

JNDI binding được cấu hình trong startup của Context, nhưng factory có thể tạo instance **khi tra cứu lần đầu**. Connection pool cũng có thể mở các kết nối theo `initialSize`/cơ chế khởi tạo của implementation. Vì vậy:

- Context started không chứng minh mọi pool đã mở kết nối.
- Pool active=0 không chứng minh resource chưa được tạo.
- Context start thành công không đảm bảo database sẵn sàng nếu chưa từng lấy Connection.
- Cần readiness check có giới hạn thời gian để xác minh dependency thực sự.

### 5.2. closeMethod không phải phép màu

Tomcat chỉ có thể gọi phương thức mà resource/factory thực sự hỗ trợ. Với loại resource tự định nghĩa, phải chỉ định phương thức cleanup đúng và bảo đảm nó thực sự giải phóng tài nguyên.

~~~xml
<!-- Minh họa cho resource tùy biến có phương thức close() không tham số -->
<Resource name="service/ExternalClient"
          type="com.example.shared.ExternalClient"
          factory="com.example.tomcat.ExternalClientFactory"
          singleton="true"
          closeMethod="close" />
~~~

Không copy fragment này nếu factory/class không được cung cấp hoặc không được đặt trong classloader phù hợp. Với custom factory, hãy kiểm chứng cleanup thực tế khi reload và stop; không chỉ tin việc có attribute trong XML.

### 5.3. Không cấu hình closeMethod giả hoặc để rỗng vô tình

- `closeMethod="close"` chỉ phù hợp khi object có phương thức phù hợp.
- `closeMethod=""` có thể vô hiệu cleanup mặc định cho một số DataSource theo tài liệu Context.
- Với loại resource không có default closeMethod, Tomcat không tự biết cách đóng.
- Nếu method ném exception, phải kiểm tra log và xác nhận các connection/thread đã được giải phóng.

Không xem một lỗi cleanup của resource là lỗi vô hại: nó có thể giữ toàn bộ pool còn sống trong JVM.

## 6. GlobalNamingResources và ResourceLink: ownership khác Context

Tomcat có namespace **global** ở cấp `Server`. Resource khai báo trong `GlobalNamingResources` không tự động xuất hiện ở `java:comp/env` của từng webapp. Cần `ResourceLink`.

### 6.1. Khai báo một shared DataSource toàn Server

Fragment trong `$CATALINA_BASE/conf/server.xml`:

~~~xml
<GlobalNamingResources>
    <Resource name="jdbc/SharedReporting"
              auth="Container"
              type="javax.sql.DataSource"
              factory="org.apache.tomcat.dbcp.dbcp2.BasicDataSourceFactory"
              driverClassName="org.postgresql.Driver"
              url="jdbc:postgresql://db.internal:5432/reporting"
              username="report_reader"
              password="VALUE_FROM_SECURE_CONFIG"
              maxTotal="30"
              maxWaitMillis="5000"
              singleton="true"
              closeMethod="close" />
</GlobalNamingResources>
~~~

`closeMethod="close"` được khai báo rõ cho global DBCP 2 resource để giúp bảo đảm pool cleanup khi Server dừng. Các chi tiết mặc định `closeMethod` giữa Context resource và global resource cần đối chiếu tài liệu đúng phiên bản/factory; **đừng mặc định mọi global DBCP 2 pool đều được đóng nếu bạn không khai báo và chưa kiểm thử**.

### 6.2. Context truy cập qua ResourceLink

Trong Context `/orders`:

~~~xml
<Context>
    <ResourceLink name="jdbc/Reports"
                  global="jdbc/SharedReporting"
                  type="javax.sql.DataSource" />
</Context>
~~~

Trong Context `/billing` có thể có link khác:

~~~xml
<Context>
    <ResourceLink name="jdbc/SharedBillingReports"
                  global="jdbc/SharedReporting"
                  type="javax.sql.DataSource" />
</Context>
~~~

Ứng dụng `/orders` lookup `java:comp/env/jdbc/Reports`; `/billing` lookup `java:comp/env/jdbc/SharedBillingReports`. Cả hai liên kết về global resource.

**Khi một Context stop hoặc reload, ResourceLink của Context đó bị tháo khỏi namespace ứng dụng, nhưng không có nghĩa global pool nên bị đóng**. Global pool có thể vẫn đang phục vụ ứng dụng khác; owner là Server, không phải webapp đang tra cứu.

### 6.3. Khi nào không nên chia sẻ global DataSource?

- Các ứng dụng có mức độ tin cậy khác nhau và không nên cùng database credential.
- Một ứng dụng có burst load làm cạn pool chung, ảnh hưởng ứng dụng còn lại.
- Cần rotation secret độc lập hoặc release lifecycle riêng.
- Muốn xác định chính xác owner của connection leak/metrics.
- Có yêu cầu isolation, quota, tenant hoặc compliance riêng.

Nếu dùng chung, phải có pool capacity, quyền DB và quy trình thay đổi được nhiều ứng dụng chấp nhận. `ResourceLink` không tạo ra một quota per-app độc lập.

## 7. Application-owned và container-owned resource: ai được đóng?

Bảng phân biệt thực tế:

| Resource/handle | Ai tạo? | Ai đóng? | Khi nào |
|---|---|---|---|
| `Connection` mượn từ `DataSource` JNDI | Code gọi `getConnection()` | **Code mượn** gọi `close()` | Cuối operation/transaction |
| JNDI Context `DataSource` | Tomcat `Resource`/factory | **Tomcat** theo Context lifecycle | Context stop/reload/undeploy |
| JNDI Global `DataSource` | Tomcat `GlobalNamingResources` | **Tomcat Server** | Server lifecycle |
| `ResourceLink` | Context configuration | Tomcat tháo binding theo Context | Context stop |
| App-created `HikariDataSource` | Code/framework ứng dụng | App/framework | Bean destroy/Context stop |
| App-created `ExecutorService` | Code ứng dụng | App/framework | Ngừng nhận task rồi shutdown |
| JNDI `Mail Session` | Container/factory | Theo factory/owner; không mặc định gọi close | Theo loại resource |
| JNDI object custom | Container/factory | Tomcat qua `closeMethod` nếu khai báo/hỗ trợ | Khi resource không còn cần |
| JMS client/consumer do app tạo | App hoặc framework | App/framework | Context stop hoặc bean destroy |

Một dữ liệu JNDI được lookup **không trở thành sở hữu của ứng dụng** chỉ vì ứng dụng giữ reference trong field.

### 7.1. Anti-pattern: đóng nhầm global DataSource

~~~java
// SAI: DataSource có thể thuộc Tomcat/Server hoặc dùng chung.
DataSource shared = lookup("java:comp/env/jdbc/Reports");
((AutoCloseable) shared).close();
~~~

Nếu đây là global resource được liên kết từ nhiều Context, đóng nó trong `contextDestroyed()` của một ứng dụng có thể khiến ứng dụng khác mất kết nối.

### 7.2. Anti-pattern: không đóng resource do app tự tạo

~~~java
// SAI: app tạo executor rồi không shutdown khi Context stop.
ScheduledExecutorService scheduler =
    Executors.newScheduledThreadPool(4);
scheduler.scheduleAtFixedRate(this::poll, 0, 10, TimeUnit.SECONDS);
~~~

Thread còn sống có thể giữ WebappClassLoader cũ sau reload, gây leak cả thread lẫn Metaspace.

### 7.3. Không đóng “mọi object có close()”

Một số object cung cấp `close()` nhưng thuộc vòng đời khác. Biện pháp đúng không phải quét reflection để gọi close, mà là xác định owner và cleanup contract.

## 8. Reload là gì, tài nguyên nào bị ảnh hưởng?

**Reload Context** làm Tomcat dừng rồi khởi động lại một web application tại cùng Context path. Đây không phải restart toàn JVM.

Một reload có thể do Manager, cấu hình `reloadable` trong môi trường development hoặc tài nguyên được cấu hình watched trigger.

### 8.1. Vòng đời khái quát

~~~mermaid
sequenceDiagram
    participant T as Tomcat Context
    participant A as App / Servlet listeners
    participant N as Context JNDI Resource
    participant G as Global Resource
    T->>A: Context đang chạy
    A->>N: Lookup DataSource và borrow Connection
    Note over T: Reload được yêu cầu
    T->>A: Dừng request/task theo lifecycle
    A->>A: Destroy app-owned clients/executors
    T->>N: Cleanup Context-owned Resource
    Note over G: Global Resource vẫn sống nếu Server còn chạy
    T->>T: Tạo lớp Context/classloader mới
    T->>N: Cấu hình/khởi tạo Context Resource mới
    T->>A: Khởi tạo ứng dụng phiên mới
~~~

Thứ tự thao tác thực tế trong container có nhiều bước nội bộ và phụ thuộc phiên bản/implementation. Không xây code dựa vào giả định tất cả JNDI resource sẽ luôn còn hoạt động trong toàn bộ `contextDestroyed()` hoặc tất cả request dừng ngay khi có reload.

### 8.2. Tài nguyên thường thay đổi khi reload

- Servlet/Filter/Listener được destroy rồi tạo lại.
- Classloader của webapp cũ có thể được thay thế, tùy trình tự reload.
- Context JNDI namespace được thiết lập lại; Context resource có thể bị cleanup rồi được tạo lại.
- Pool thuộc Context có thể có một thế hệ mới.
- App-owned scheduler/client phải dừng.
- GlobalNamingResources không trở thành tài nguyên mới chỉ vì một webapp reload.

### 8.3. Điều không tự xảy ra

Reload **không**:

- Restart JVM hoặc reset tất cả static object của Common classloader.
- Bắt mọi thread do app tự tạo phải dừng an toàn.
- Thu hồi mọi Connection chưa được trả về từ code lỗi.
- Đóng global pool dùng chung chỉ vì một Context reload.
- Đảm bảo mọi người dùng giữ được HTTP session; phụ thuộc Session Manager/persistence.

Vì vậy cần kiểm thử resource leak sau **nhiều lần** reload, không chỉ một lần.

## 9. Redeploy khác reload thế nào?

**Redeploy** thường gỡ bỏ bản triển khai cũ rồi triển khai artifact WAR/descriptor mới. Nó có thể thay đổi cấu hình Resource, thư viện, version, Context metadata và classloader.

| Sự kiện | Tác động khái quát | Điểm cần xác minh |
|---|---|---|
| Reload Context | Stop/start cùng Context | App-owned cleanup, Context pool cũ, thread leak |
| Redeploy WAR | Gỡ và triển khai lại phiên bản/metadata | Cấu hình Resource, classloader, JNDI, session |
| Undeploy | Gỡ Context, không khởi tạo phiên mới | Connection/thread/JMX còn sót sau stop |
| Parallel deployment | Nhiều version cùng Context path | Mỗi version có lifecycle riêng, resource chia sẻ hay tách |
| Server shutdown | Stop các Context và thành phần Server | Global pool, shutdown deadline, external dependencies |
| Kill process | OS/JVM kết thúc cưỡng bức | Không đảm bảo callback cleanup Java được gọi |

### 9.1. Thay Resource declaration có cần restart Tomcat?

Nếu resource khai báo trong Context descriptor và Context được redeploy, resource definition của Context mới có thể được áp dụng khi Context khởi tạo lại. Nếu resource khai báo trong `GlobalNamingResources` bên trong `server.xml`, thay đổi server-level cấu hình thường cần restart Tomcat theo quy trình quản trị thay vì chỉ reload WAR.

Không coi sửa `server.xml` rồi reload một Context là đã thay đổi global DataSource.

### 9.2. Thay JAR driver khi redeploy

Với JNDI DataSource do Tomcat quản lý, JDBC driver thường cần nằm ở classloader mà factory/container có thể nhìn thấy, chẳng hạn `$CATALINA_BASE/lib`. Driver chỉ nằm ở `WEB-INF/lib` có thể không được object factory/JVM DriverManager khởi tạo đúng cách trong một số cấu hình.

Để nâng JDBC driver đặt ở Common classloader, chỉ redeploy WAR có thể không thay được class đã nạp vào Common. Cần đánh giá restart Tomcat và test compatibility. Không trộn nhiều bản driver ở Common và WAR mà không biết classloading precedence.

## 10. Parallel deployment và resource theo version

Tomcat hỗ trợ WAR dạng `orders##v1.war`, `orders##v2.war`. Cả hai có thể có cùng Context path `/orders` nhưng là hai Context version khác nhau.

~~~text
/orders##v1  -> Context v1 -> Context Resource v1
/orders##v2  -> Context v2 -> Context Resource v2
           \                /
            -> Global Resource (nếu cả hai link chung)
~~~

### 10.1. Hai trường hợp

**Context Resource riêng:** mỗi version có pool riêng nếu mỗi Context khai báo `Resource` riêng. Trong giai đoạn overlap, tổng số kết nối database có thể **tăng gần gấp đôi** đối với pool cùng maxTotal.

**Global ResourceLink chung:** cả v1 và v2 dùng một global pool. Số pool không tăng vì version, nhưng hai ứng dụng tranh chấp cùng capacity và credential; phải kiểm tra backward compatibility schema.

### 10.2. Cleanup old version

Tomcat có cơ chế để quản lý phiên bản cũ theo Host configuration và session. Tuy nhiên một version cũ vẫn còn session/thread hoặc resource cần dọn; đừng xóa quá sớm nếu có request đang dùng, cũng đừng giữ vô thời hạn làm tăng pool/Metaspace.

Cần theo dõi:

- Số Context version hiện hoạt.
- Số connection pool theo Context.
- Session còn gắn với old version.
- Thread dùng classloader cũ.
- DB connection tổng trên mọi node.
- Khi version cũ được undeploy, pool cũ có đóng không.

## 11. Shutdown Tomcat: thứ tự trách nhiệm

Khi tiến trình nhận tín hiệu dừng hoặc quản trị gọi stop, có nhiều lớp cleanup:

~~~mermaid
flowchart TD
    A["Ngừng nhận lưu lượng mới"] --> B["Drain request và job đang chạy"]
    B --> C["Application lifecycle: Servlet/Filter/Listener destroy"]
    C --> D["Application-owned scheduler, HTTP/JMS clients stop"]
    D --> E["Context JNDI Resource cleanup"]
    E --> F["Server-global Resource cleanup"]
    F --> G["JVM kết thúc"]
    B -. "Timeout/forced termination" .-> H["Không đảm bảo callbacks"]
~~~

Sơ đồ là **thứ tự trách nhiệm vận hành**, không phải contract thứ tự gọi nội bộ tuyệt đối của Tomcat. Orchestrator hoặc load balancer phải phối hợp readiness/drain với lệnh dừng của JVM.

### 11.1. Không dùng shutdown hook để thay Servlet lifecycle

`Runtime.addShutdownHook` chạy khi JVM bắt đầu shutdown thông thường, nhưng **không chạy khi chỉ reload/undeploy một WAR**. Nếu hook giữ classloader của ứng dụng, còn có nguy cơ memory leak sau redeploy.

Đối với tài nguyên do app sở hữu, dùng Servlet lifecycle hoặc framework bean destroy. Shutdown hook chỉ dùng khi lifecycle owner thực sự là JVM và có kế hoạch hủy đăng ký khi cần.

### 11.2. SIGTERM và SIGKILL

- SIGTERM thường cho tiến trình cơ hội shutdown có kiểm soát.
- SIGKILL/kết thúc cưỡng bức không chạy logic Java cleanup.
- Nếu Kubernetes `terminationGracePeriodSeconds` hoặc service manager deadline quá ngắn, task chưa hoàn tất có thể bị cắt.
- Hệ thống phải an toàn khi shutdown đột ngột: transaction, queue ack, lock lease, idempotency và retry cần được thiết kế riêng.

Không đảm bảo zero downtime chỉ bằng cách đặt `awaitTermination` trong Listener.

## 12. Thiết kế stop/drain có deadline

Một shutdown hợp lý thường bao gồm:

1. Không nhận công việc nền mới.
2. Rút node khỏi load balancer hoặc trả readiness failure theo strategy.
3. Đợi request/transaction đang chạy có thời hạn.
4. Hủy hoặc hoàn tất scheduled job.
5. Đóng app-owned client/consumer và executor.
6. Trả các Connection đang mượn.
7. Để container đóng Context JNDI Resource.
8. Nếu shutdown toàn JVM, để Server cleanup global Resource.
9. Đối chiếu log, metric, connection còn mở và deadline.

### 12.1. Readiness khác liveness

- **Liveness:** tiến trình còn hoạt động hay không.
- **Readiness:** instance có thể nhận traffic mới mà không gây lỗi hay không.

Khi drain, readiness có thể chuyển sang “không sẵn sàng” trước khi tiến trình dừng. Cần kiểm tra cách ingress/sidecar/service discovery thực sự phản ứng, tránh giả định thay đổi readiness được áp dụng ngay lập tức.

### 12.2. Deadline nên có ngân sách

Ví dụ ngân sách triển khai:

~~~text
Termination grace period: 45 giây

0–5s:      deregister/readiness + propagation
5–30s:     in-flight request/transaction có giới hạn
30–40s:    app-owned scheduler, clients, consumer stop
40–45s:    final cleanup và JVM exit margin
~~~

Các con số chỉ minh họa. Giá trị thật phụ thuộc workload, orchestrator, database và tiêu chí SLO. Nếu query hợp lệ có thể chạy 90 giây, deadline 45 giây không tự làm transaction an toàn; phải thay đổi timeout hoặc chiến lược triển khai.

## 13. ServletContextListener để dọn tài nguyên của ứng dụng

Đoạn sau minh họa một app **tự tạo executor**, còn DataSource được lấy qua JNDI do Tomcat quản lý.

~~~java
package com.example.orders;

import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;
import jakarta.servlet.annotation.WebListener;

import java.sql.Connection;
import java.sql.Statement;
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

import javax.naming.InitialContext;
import javax.sql.DataSource;

@WebListener
public final class OrdersResourceLifecycle
        implements ServletContextListener {

    private final AtomicBoolean stopping = new AtomicBoolean();
    private ScheduledExecutorService scheduler;
    private DataSource dataSource;

    @Override
    public void contextInitialized(ServletContextEvent event) {
        try {
            dataSource = (DataSource) new InitialContext()
                .lookup("java:comp/env/jdbc/OrdersDB");

            stopping.set(false);
            scheduler = Executors.newSingleThreadScheduledExecutor(task ->
                new Thread(task, "orders-report-job")
            );

            scheduler.scheduleWithFixedDelay(
                this::runHealthWork,
                10, 30, TimeUnit.SECONDS
            );
        } catch (Exception ex) {
            stopOwnedExecutor(event);
            throw new IllegalStateException(
                "Failed to initialize application resources", ex);
        }
    }

    private void runHealthWork() {
        if (stopping.get()) {
            return;
        }

        try (Connection c = dataSource.getConnection();
             Statement st = c.createStatement()) {
            st.setQueryTimeout(3); // Driver support cần xác minh.
            st.execute("SELECT 1");
        } catch (Exception ex) {
            // Ghi metric/log đã redact; không log password/URL secret.
        }
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        stopOwnedExecutor(event);
        dataSource = null;

        // KHÔNG close() DataSource JNDI do Tomcat sở hữu.
    }

    private void stopOwnedExecutor(ServletContextEvent event) {
        stopping.set(true);
        ScheduledExecutorService pool = scheduler;
        scheduler = null;

        if (pool == null) {
            return;
        }

        pool.shutdown();
        try {
            if (!pool.awaitTermination(5, TimeUnit.SECONDS)) {
                pool.shutdownNow();

                if (!pool.awaitTermination(2, TimeUnit.SECONDS)) {
                    event.getServletContext().log(
                        "orders-report-job has not stopped");
                }
            }
        } catch (InterruptedException ex) {
            pool.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }
}
~~~

### 13.1. Vì sao ví dụ không gọi DataSource.close?

`dataSource` là đối tượng JNDI lấy từ Context; **Tomcat là owner của resource**. Application chỉ borrow/close từng `Connection`. Khi Context stop, Tomcat xử lý cleanup theo Resource definition và factory.

### 13.2. Các giới hạn của ví dụ

- Nếu `Statement.setQueryTimeout` không được driver hỗ trợ, task có thể kẹt I/O; cần JDBC socket/connect timeout và query timeout phù hợp.
- `shutdownNow` chỉ gửi interrupt/cancel cho task; không đảm bảo mọi I/O ngừng ngay.
- Callback cleanup có thể gặp resource đang trong quá trình dừng; không dựa vào JNDI lookup mới trong giai đoạn cuối.
- Nếu khởi tạo nhiều app-owned resource rồi lỗi giữa chừng, phải dọn cả phần đã tạo; đừng chỉ hy vọng `contextDestroyed` sẽ luôn được gọi.
- Trong production, thường dùng scheduler/lifecycle manager của framework thay vì tự tạo thread tràn lan.
- Với nhiều job, cần metric, backpressure, concurrency giới hạn, timeout và idempotency.

## 14. Nếu ứng dụng tự tạo connection pool thì sao?

Khi code thực sự tạo pool, ví dụ dùng `HikariDataSource` hoặc một `BasicDataSource` thông qua constructor/factory của ứng dụng (không phải JNDI container-managed), chính ứng dụng/framework phải đóng nó.

Ví dụ khái niệm:

~~~java
public final class OwnedPoolComponent {
    private com.zaxxer.hikari.HikariDataSource pool;

    public void start() {
        com.zaxxer.hikari.HikariConfig cfg =
            new com.zaxxer.hikari.HikariConfig();

        cfg.setJdbcUrl("jdbc:postgresql://db.internal:5432/orders");
        cfg.setMaximumPoolSize(12);
        // Credential phải lấy từ nguồn secret được bảo vệ.
        pool = new com.zaxxer.hikari.HikariDataSource(cfg);
    }

    public void stop() {
        if (pool != null) {
            pool.close();  // Pool do chính component này tạo.
            pool = null;
        }
    }
}
~~~

Đây là ví dụ API của thư viện ngoài, không thuộc JDK/Tomcat sẵn có; chỉ dùng khi dependency thực sự được cấu hình.

Nếu framework quản lý component như Spring Bean và có destroy callback, không vừa tự gọi `close` trong listener vừa để framework đóng lại mà không biết semantics. Chọn **một owner** và **một điểm cleanup** rõ ràng.

### 14.1. Nguy cơ tạo hai pool ngoài ý muốn

Nếu cùng ứng dụng vừa khai báo JNDI DataSource trong Tomcat vừa tạo một Hikari pool trong code cho cùng database:

- Tổng connection có thể gấp đôi.
- Metrics không khớp nếu chỉ quan sát một pool.
- Rotation credential và timeout lệch nhau.
- Một pool được đóng, pool còn lại vẫn sống qua classloader cũ.
- Incident response khó biết nguồn connection leak.

Lập inventory tất cả datasource và chọn một mô hình owner cho từng database/use case.

## 15. DriverManager, JDBC driver và classloader leak

`DriverManager` là registry ở phạm vi JVM. Một JDBC driver được nạp bởi WebappClassLoader và được đăng ký mà không deregister có thể giữ classloader cũ sau redeploy.

Tomcat có các cơ chế hỗ trợ phát hiện và cleanup một số JDBC driver khi Context stop, nhưng ứng dụng không nên dựa hoàn toàn vào cơ chế khắc phục của container.

### 15.1. Quy tắc ownership

- Driver nằm ở `$CATALINA_BASE/lib` và được pool/container dùng chung: quản lý theo vòng đời Common/Server.
- Driver do ứng dụng tự nạp/đăng ký từ `WEB-INF/lib`: ứng dụng có thể cần deregister đúng driver của mình.
- Không deregister driver Common đang được ứng dụng khác sử dụng.
- Không chỉ đóng pool rồi cho rằng mọi driver/static thread đều đã biến mất.

### 15.2. Ví dụ cleanup driver do webapp sở hữu

~~~java
import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;
import jakarta.servlet.annotation.WebListener;

import java.sql.Driver;
import java.sql.DriverManager;
import java.sql.SQLException;
import java.util.Enumeration;

@WebListener
public final class WebappJdbcDriverCleanup
        implements ServletContextListener {

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        ClassLoader owner = getClass().getClassLoader();
        Enumeration<Driver> drivers = DriverManager.getDrivers();

        while (drivers.hasMoreElements()) {
            Driver driver = drivers.nextElement();

            if (driver.getClass().getClassLoader() != owner) {
                continue;
            }

            try {
                DriverManager.deregisterDriver(driver);
            } catch (SQLException ex) {
                event.getServletContext().log(
                    "Could not deregister owned JDBC driver", ex);
            }
        }
    }
}
~~~

Đoạn này chỉ áp dụng khi ứng dụng thực sự sở hữu các driver đó và có thể nhìn thấy chúng qua `DriverManager.getDrivers()`. API DriverManager có cơ chế lọc caller/visibility; phải kiểm tra kết quả thực tế bằng log/heap nếu driver có hành vi đặc biệt.

## 16. Thread, TCCL và ThreadLocal sau Context stop

Một thread nền do ứng dụng tạo có thể giữ:

- Runnable/callback là object của WAR.
- Thread Context ClassLoader (TCCL) trỏ đến WebappClassLoader cũ.
- `ThreadLocal` value thuộc class của WAR.
- JDBC Connection hoặc client chứa class/library của ứng dụng.
- Registry/cache của thư viện Common giữ object webapp.

~~~text
GC root: running Thread
  -> thread target / TCCL / ThreadLocalMap
  -> object hoặc class của WAR cũ
  -> WebappClassLoader cũ
  -> metadata/JAR/heap của phiên bản cũ
~~~

Vì vậy “đã đóng DataSource” vẫn chưa đủ nếu background thread vẫn sống. Task phải có lifecycle, cancellation và giới hạn thời gian. `ThreadLocal.remove()` phải gọi trên đúng thread đã `set()`; không thể xóa giá trị của mọi worker bằng một lời gọi ở `contextDestroyed`.

Tomcat cung cấp một số listener/cơ chế giảm memory leak như `JreMemoryLeakPreventionListener` và `ThreadLocalLeakPreventionListener`, nhưng không thể thay thế cleanup đúng của ứng dụng.

## 17. JNDI resource không nhất thiết có API close

Một số resource JNDI không phải pool:

| Loại | Ví dụ | Cách xử lý lifecycle |
|---|---|---|
| `Environment` | Số nguyên hoặc chuỗi cấu hình | Không có connection/thread để close |
| `javax.mail.Session` / Jakarta Mail Session | Cấu hình tạo email client | Session không nhất thiết là một client cần đóng; transport mở riêng phải cleanup |
| `DataSource` | JDBC pool | Trả Connection sau use; container quản lý pool |
| `ResourceLink` | Alias tới global object | Không tự close global object khi app stop |
| Custom `ObjectFactory` | HTTP client, cache, remote connector | Có contract cleanup riêng, có thể qua `closeMethod` |
| JMS Connection/Consumer | Message resources tùy library | Đóng consumer/session/connection theo API và owner |
| File/URL resource | URL hoặc metadata | Phụ thuộc object thực tế, không mặc định close |

Không giả định mọi object có thể `(AutoCloseable)`. Nếu factory tạo singleton cần cleanup, đọc tài liệu của factory và cấu hình `closeMethod` phù hợp.

### 17.1. Custom factory có thể giữ tài nguyên ngầm

Một factory tự viết có thể mở socket hoặc tạo timer trong lần lookup đầu. Nếu chỉ trả về một POJO nhưng không có cách đóng, các thread/socket ấy có thể ở lại sau Context unload.

Checklist cho custom factory:

- Object thuộc Context hay Global?
- Factory/class được nạp bởi Common hay WebappClassLoader?
- Tài nguyên mở khi factory init hay lookup?
- Có `close()` zero-argument an toàn/idempotent không?
- `singleton` và `closeMethod` đã cấu hình phù hợp chưa?
- Cần thử reload/redeploy nhiều lần và xem còn thread/sockets không?

## 18. Đổi cấu hình pool và rotation secret

Một DataSource có thể sử dụng username/password, URL, TLS certificate và cấu hình pool như `maxTotal`, `maxWaitMillis` hoặc `validationQuery`.

### 18.1. Context Resource

Khi đổi Context-specific Resource config, cần kế hoạch reload/redeploy phù hợp để tạo pool với cấu hình mới. Những connection cũ có thể còn đang được mượn nếu ứng dụng chưa drain xong. Không nên sửa XML rồi mặc định một pool đang chạy sẽ cập nhật mọi thuộc tính ngay.

### 18.2. Global Resource

Thay Resource ở `GlobalNamingResources` thường là thay đổi Server-level và cần restart/rolling restart Tomcat để áp dụng chắc chắn. Reload một WAR không bảo đảm global pool/credential được tái tạo.

### 18.3. Rotation database credential

Một quy trình an toàn:

1. Tạo credential mới ở database/secret store theo chính sách.
2. Cập nhật nguồn config, version và quyền.
3. Tạo/rotate pool bằng rollout của đúng owner (Context hoặc Server).
4. Chạy readiness query và smoke test.
5. Xác minh pool mới dùng credential mới, pool cũ không còn borrowed connection.
6. Thu hồi credential cũ sau khi mọi node đã chuyển.
7. Đối chiếu DB sessions/log và cập nhật runbook.

Không log JDBC password trong startup exception hoặc dump. Đừng xóa credential cũ trước khi node cuối cùng chuyển xong, nếu không sẽ gây outage.

## 19. Theo dõi pool và tính toán capacity

Một pool có thể mở nhiều physical connections. Với nhiều Tomcat node, Context và phiên bản WAR, tổng số connection cần được tính theo cấu trúc triển khai.

### 19.1. Bài toán capacity

Giả sử:

~~~text
4 Tomcat nodes
mỗi node có 2 Context versions cùng active
mỗi Context version có maxTotal = 20
mỗi version có Context-local pool riêng

Tổng mức trần lý thuyết = 4 x 2 x 20 = 160 connections
~~~

Nếu database giới hạn 120 connections, rollout parallel deployment có thể làm cạn tài nguyên dù trước rollout hệ thống vẫn ổn. Đây là trần cấu hình minh họa; connection thực tế phụ thuộc borrow, initialSize, pool implementation và khả năng thiết lập kết nối.

Nếu các Context versions cùng dùng **một global pool trên mỗi Tomcat node**, tổng trần tính toán khác. Đừng nhân đôi nhầm pool khi thực tế ResourceLink cùng trỏ một global resource.

### 19.2. Metrics quan trọng

| Chỉ số | Ý nghĩa |
|---|---|
| Active/borrowed connection | Connection đang dùng |
| Idle connection | Connection có thể tái sử dụng |
| Waiters / borrow wait | Request chờ pool cấp Connection |
| Creation/destruction count | Churn hoặc reconnect |
| Validation failures | Connection DB không còn hợp lệ |
| Abandoned/suspect warnings | Borrow lâu bất thường |
| DB session count | Góc nhìn phía database |
| Housekeeping threads | Pool/scheduler còn chạy |
| Old WebappClassLoader count | Dấu hiệu leak qua các thế hệ deploy |

Tên metric cụ thể tùy DBCP 2, Tomcat JDBC pool, JMX exporter hoặc APM. Không giả định mọi implementation có cùng MBean hay field name.

### 19.3. Pool cleanup có thể không ngay lập tức

Sau reload, số DB connections có thể giảm theo timing của close, network timeout hoặc database observation. Nhưng **nếu không giảm qua nhiều lần redeploy**, cần tìm connection còn borrowed, thread cũ, pool chưa được close hoặc global pool đang dùng hợp lệ.

Không kết luận leak chỉ vì còn connection của global pool: đó có thể là hành vi đúng.

## 20. Abandoned connection: cứu hộ chứ không phải sửa bug

Tomcat JDBC pool và DBCP 2 có các thuộc tính phát hiện/kết thúc connection được mượn quá lâu, với tên và semantics không hoàn toàn giống nhau.

Ví dụ thuộc **Tomcat JDBC pool**, không phải DBCP 2:

~~~xml
<Context>
    <Resource name="jdbc/OrdersDB"
              auth="Container"
              type="javax.sql.DataSource"
              factory="org.apache.tomcat.jdbc.pool.DataSourceFactory"
              driverClassName="org.postgresql.Driver"
              url="jdbc:postgresql://db.internal:5432/orders"
              username="orders_app"
              password="VALUE_FROM_SECURE_CONFIG"
              initialSize="2"
              maxActive="20"
              maxIdle="8"
              maxWait="5000"
              testOnBorrow="true"
              validationQuery="SELECT 1"
              logAbandoned="true"
              suspectTimeout="120"
              removeAbandoned="false"
              jmxEnabled="true"
              singleton="true"
              closeMethod="close" />
</Context>
~~~

### 20.1. Vì sao không bật removeAbandoned tùy tiện?

Một query hợp lệ nhưng chậm có thể bị coi là abandoned nếu timeout quá thấp. Việc pool thu hồi connection đang dùng có thể làm transaction lỗi hoặc ứng dụng nhận exception giữa operation.

- Dùng `suspectTimeout` để phát hiện trước (với cơ chế/logging tương ứng).
- Chọn timeout theo workload thực tế.
- Kiểm tra `logAbandoned` có overhead khi ghi stack trace.
- Thêm query/socket timeout và đóng Connection ở code.
- Xem `removeAbandoned` như biện pháp tạm/hạn chế thiệt hại, không thay cleanup đúng.

## 21. Chẩn đoán khi reload/redeploy gây lỗi

### 21.1. Bảng triệu chứng

| Triệu chứng | Nguyên nhân có thể | Bước kiểm tra |
|---|---|---|
| Context mới lên nhưng DB connection tăng gấp đôi | Old pool còn sống hoặc parallel deployment nhiều version | Đếm pool theo Context/version và node |
| Tomcat log JDBC driver chưa deregister | Driver thuộc classloader cũ còn trong DriverManager | Kiểm tra owner driver, classloader và cleanup |
| Context stop lâu | Task nền hoặc query không kết thúc | Thread dump, transaction timeout, listener logs |
| Context mới bị `NameNotFoundException` | JNDI name/ResourceLink sai hoặc chưa được cấu hình | Đối chiếu `java:comp/env` và Context descriptor |
| `ClassNotFoundException` cho driver | Driver không nhìn thấy từ JNDI factory/Common | Kiểm tra JAR placement và restart scope |
| `Cannot get a connection, pool exhausted` | Leak borrow, spike traffic, DB saturation | Active/idle/waiters và code try-with-resources |
| Ứng dụng A reload làm B lỗi JDBC | A đóng nhầm global DataSource | Kiểm tra ResourceLink ownership và `close()` |
| Reload không nhận secret mới | Đã sửa global Server resource nhưng chỉ reload Context | Rolling restart đúng owner |
| Metaspace tăng qua redeploy | Old WebappClassLoader còn reachable | Heap dump, Path to GC Roots |
| Thấy task cũ truy cập DB sau stop | Executor không shutdown | Thread dump, listener/contextDestroyed |
| Startup lỗi sau khi sửa pool properties | Nhầm factory/thuộc tính DBCP 2 và Tomcat JDBC pool | Kiểm tra pool factory và config reference |
| Connection thất bại sau rollback | Thay schema/credential không backward compatible | Release/change record và DB migration |

### 21.2. Đọc log theo timeline

Thu thập:

- Thời điểm deploy/reload/undeploy.
- Context path và version.
- JNDI Resource name, factory loại nào.
- Log Listener `contextInitialized`/`contextDestroyed`.
- Lỗi pool/JDBC driver và DB availability.
- Pool count trước/sau.
- Thread count và heap/Metaspace.
- Deadline của ingress/orchestrator.

Không ghi password, toàn bộ JDBC URL chứa secret hoặc session token vào log/ticket.

## 22. Chẩn đoán bằng thread dump và heap dump

Khi có JDK tools trên môi trường được quản lý:

~~~bash
jcmd <PID> Thread.print -l
jcmd <PID> VM.metaspace
jcmd <PID> VM.classloaders
~~~

Các lệnh `jcmd` hỗ trợ có thể thay đổi theo JDK; kiểm tra `jcmd <PID> help`.

Nếu nghi ngờ classloader leak và được phép lấy heap dump:

~~~bash
jcmd <PID> GC.heap_dump /secure-diagnostics/tomcat-resources.hprof
~~~

Heap dump có thể chứa credential, session, dữ liệu khách hàng và đối tượng nhạy cảm. Phải kiểm soát quyền truy cập, thời gian lưu và ảnh hưởng hiệu năng/pause.

### 22.1. Path to GC Roots

Trong Eclipse Memory Analyzer hoặc công cụ tương đương:

1. Tìm `WebappClassLoaderBase`/`ParallelWebappClassLoader` thuộc Context đã stop.
2. Xem instance driver, scheduler, pool, ThreadLocal hoặc custom client.
3. Xác định đường tham chiếu mạnh tới GC root.
4. Phân biệt global resource hợp lệ với instance của Context cũ.
5. Tìm code/registry đã giữ reference.
6. Sửa đúng owner, thử lại qua nhiều chu kỳ redeploy.

Đừng dùng một snapshot heap khi nhiều Context còn hoạt động hợp lệ để kết luận tất cả classloader là leak.

### 22.2. Thận trọng với trình tự cleanup nội bộ

Nếu log cho thấy `contextDestroyed` chạy nhưng JNDI lookup đã lỗi, không vội kết luận Tomcat hoạt động sai. Lifecycle container có nhiều bước, và ứng dụng không nên dựa vào lookup resource mới trong callback dừng. Đúng hơn là giữ handle đã được cấp trong Context lúc đang chạy, dừng app-owned task sớm, trả Connection đúng hạn và để Tomcat quản lý pool.

## 23. Kubernetes, systemd và VM: tác động tới resource lifecycle

### 23.1. Kubernetes

Với Tomcat trong container:

- Readiness probe phải phản ánh khả năng nhận request.
- `preStop`/termination grace period cần phối hợp với drain, nhưng không có bảo đảm tuyệt đối về thứ tự traffic.
- SIGTERM cho JVM cơ hội shutdown; hết deadline có thể bị SIGKILL.
- DB pool có thể mất connection đột ngột; ứng dụng phải chịu được transaction retry/recovery.
- Với rolling rollout, old Pod và new Pod có thể cùng giữ pool trong một khoảng thời gian.

Khi cấu hình `maxSurge`, cần tính peak connections của **old + new Pods**, không chỉ replica count ở trạng thái ổn định.

### 23.2. systemd hoặc service manager

Cần xác định timeout stop, signal policy và khả năng service manager buộc dừng tiến trình. Không tăng timeout vô hạn để che giấu task leak; thay vào đó, đặt timeout cho I/O và cleanup.

### 23.3. Máy chủ VM/truyền thống

Dù chạy không dùng orchestrator, deploy script phải có:

- Rút node khỏi load balancer.
- Đợi request hoàn tất có giới hạn.
- Stop/redeploy hoặc restart đúng phạm vi.
- Health check, DB metrics và log confirmation.
- Rollback artifact/config nếu lỗi.

## 24. Thay đổi tài nguyên dùng chung trong hệ thống nhiều ứng dụng

Một global pool dùng chung có thể giúp tái sử dụng connection, nhưng làm tăng liên kết vận hành.

### 24.1. Ví dụ rủi ro

~~~text
/orders -> ResourceLink jdbc/SharedReporting
/billing -> ResourceLink jdbc/SharedReporting

Operator sửa credential hoặc maxTotal của global pool
        |
        +-- Có thể tác động cả /orders và /billing
~~~

Nếu một ứng dụng tự gọi `close()` trên DataSource global, ứng dụng còn lại có thể lỗi ngay. Nếu operator restart Tomcat để sửa global Resource, mọi Context trên instance bị tác động.

### 24.2. Chính sách thay đổi

- Chỉ server/operator quản lý shared pool.
- Các application owner cùng tham gia review nếu thay schema/capacity/credential.
- Không để một WAR tùy ý thay shared pool lifecycle.
- Có canary/rolling restart theo node.
- Có quota/capacity, timeout, DB permissions và monitoring riêng.
- Nếu cần isolation mạnh, cân nhắc tách DataSource/instance thay vì ResourceLink chung.

## 25. Bài lab: quan sát resource lifecycle qua ba sự kiện

Lab dùng Tomcat 10.1, Java 17/21, PostgreSQL test hoặc database tương đương. Không sử dụng DB production hoặc secret thật.

### Bước 1. Chuẩn bị hai ứng dụng

Tạo:

- `orders.war`: JNDI Context-local `jdbc/OrdersDB` và endpoint `/orders/health/db`.
- `billing.war`: sử dụng `ResourceLink` tới global `jdbc/SharedReporting`.
- Một endpoint lab chỉ trả trạng thái DB reachable và request ID, không trả password hoặc metadata nhạy cảm.
- Một `ServletContextListener` có app-owned scheduled executor và cleanup như mục 13.

### Bước 2. Đo baseline

Ghi:

~~~text
Tomcat PID:
Context: /orders và /billing
OrdersDB pool: active / idle / total
SharedReporting pool: active / idle / total
DB connection count:
Application threads:
WebappClassLoader count:
Time:
~~~

Nếu pool được tạo lazy, hãy gọi endpoint thực sự borrow Connection trước khi ghi baseline.

### Bước 3. Reload /orders

Qua Tomcat Manager lab hoặc workflow được phê duyệt, reload `/orders`.

Kiểm tra:

1. `contextDestroyed` chạy đối với old Context nếu lifecycle bình thường.
2. App-owned scheduler cũ đã dừng.
3. Context-local pool được cleanup theo Resource lifecycle.
4. `/orders` khởi tạo lại và có thể borrow Connection từ pool mới.
5. Global pool mà `/billing` dùng vẫn hoạt động.
6. Không xuất hiện thêm old classloader/thread tồn tại lâu.

### Bước 4. Redeploy /orders với phiên bản mới

Thay `orders.war` bằng bản thử nghiệm v2, giữ Context resource config. Kiểm tra:

- Pool lifecycle giống thiết kế.
- Không còn Connection từ v1 bị giữ ngoài ý muốn.
- Version/Context path đúng.
- App không tự close DataSource JNDI.
- Không có warning về JDBC driver/thread của v1.

### Bước 5. Thử đóng nhầm pool trong lab riêng

Chỉ trong môi trường cô lập, viết một biến thể **sai** cố gọi `close()` trên shared global DataSource từ `/billing`. Quan sát việc các ứng dụng dùng pool chung có thể bị ảnh hưởng, sau đó **xóa anti-pattern** và khôi phục pool.

Không thực hiện tình huống phá hoại này trên staging dùng chung hoặc production. Nếu không có quyền thực hiện, dùng unit test/mô phỏng owner contract thay vì đóng pool thật.

### Bước 6. Test shutdown toàn JVM

Rút node lab khỏi load balancer (nếu có), stop Tomcat theo cơ chế bình thường. Kiểm tra:

- App-owned threads ngừng.
- Context-local pool đóng.
- Global pool đóng ở Server lifecycle theo `closeMethod` và factory.
- DB sessions giảm theo timing phù hợp.
- Log không còn cảnh báo stop timeout/leak bất thường.

### Bước 7. Kiểm thử forced shutdown

Chỉ trong lab, mô phỏng tiến trình bị kill không có graceful period. Kỳ vọng cleanup Java **không được đảm bảo**; DB cuối cùng nhận biết connection bị ngắt theo TCP/DB timeout. Thiết kế nghiệp vụ phải chịu được trạng thái dang dở.

### Bước 8. Bảng đối chiếu

| Kiểm thử | Trước | Sau | PASS nếu |
|---|---|---|---|
| Context-local pool sau reload | Ghi metric | Ghi metric | Old pool không còn giữ connection ngoài ý muốn |
| App-owned executor | Thread count | Thread count | Thread cũ biến mất |
| Global pool khi /orders reload | Ghi trạng thái | Ghi trạng thái | Ứng dụng khác vẫn hoạt động |
| Parallel deployment | Pool count | Pool count | Tổng connection nằm trong ngân sách |
| Redeploy v2 | Old version resource | New version resource | Không còn old classloader bị giữ |
| Server shutdown | DB sessions | DB sessions | Context và global cleanup đúng |
| Forced kill | Ghi failure | Ghi recovery | Hệ thống phục hồi nhất quán |
| Secret rotation | Credential version | Version mới | Không cắt kết nối ngoài kế hoạch |

## 26. Checklist production trước reload, redeploy hoặc restart

### Ownership và cấu hình

- [ ] Có inventory resource theo JVM/Server/Context/application/request.
- [ ] Mỗi DataSource có owner, factory và phạm vi lifecycle rõ.
- [ ] Context-local Resource có `singleton` và `closeMethod` phù hợp.
- [ ] Global resource có `ResourceLink` đúng và cleanup theo Server, không theo từng webapp.
- [ ] Không tự đóng container-managed DataSource trong listener/bean.
- [ ] App-owned pool/executor/client có destroy callback.
- [ ] JDBC driver thuộc Common/Webapp được quản lý đúng classloader.
- [ ] Không trộn thuộc tính DBCP 2 và Tomcat JDBC pool.

### Code ứng dụng

- [ ] `Connection`, `Statement` và `ResultSet` được đóng bằng try-with-resources.
- [ ] Không giữ Connection trong static field, singleton hoặc HTTP session.
- [ ] Task background có deadline, cancellation, timeout I/O và cleanup.
- [ ] Không dùng shutdown hook để thay vòng đời Context.
- [ ] ThreadLocal được remove ở đúng thread; executor không giữ TCCL cũ.
- [ ] Startup thất bại có cleanup những resource đã tạo.
- [ ] Không lookup JNDI mới trong shutdown khi đã có handle và lifecycle không đảm bảo.
- [ ] Không log JDBC password, secret, session token hoặc full heap dump.

### Rollout và vận hành

- [ ] Đã tính tổng số Connection theo nodes × versions × pools.
- [ ] Readiness/drain đủ thời gian cho request/transaction.
- [ ] Context Resource change có kế hoạch reload/redeploy.
- [ ] Global Resource change có kế hoạch restart/rolling restart.
- [ ] Credential rotation không thu hồi secret cũ quá sớm.
- [ ] Có health check thực sự thử borrow/return connection khi phù hợp.
- [ ] Theo dõi active/idle/waiters, DB sessions, thread count và Metaspace.
- [ ] Có cảnh báo old pool/driver/thread sau redeploy.
- [ ] Có rollback artifact, config và DB compatibility plan.
- [ ] Đã test graceful stop và hiểu giới hạn khi forced kill.

## 27. Kết quả cần đạt sau bài học

Sau bài này, người học cần có thể:

1. Phân biệt vòng đời JDBC Connection, DataSource pool, JNDI Resource, ResourceLink và app-owned executor.
2. Giải thích vì sao lookup JNDI không có nghĩa ứng dụng sở hữu resource.
3. Cấu hình Context Resource với `singleton` và `closeMethod` phù hợp.
4. Khai báo global DataSource ở `GlobalNamingResources` và liên kết bằng `ResourceLink` mà không đóng nhầm pool dùng chung.
5. Dùng try-with-resources để trả JDBC Connection, Statement và ResultSet.
6. Thực hiện cleanup app-owned resource bằng ServletContextListener/framework lifecycle.
7. Phân tích khác biệt của reload, redeploy, parallel deployment và full server shutdown.
8. Ước lượng tăng kết nối khi nhiều version/nodes hoạt động đồng thời.
9. Nhận diện classloader leak, thread leak và JDBC driver leak khi Context stop.
10. Thiết kế drain, secret rotation, metrics, lab và runbook vận hành khi thay đổi resource.

Điểm cốt lõi: **mượn tài nguyên thì trả handle đúng hạn; tạo tài nguyên thì chịu trách nhiệm đóng; dùng tài nguyên do Tomcat quản lý thì để Tomcat đóng đúng phạm vi.** Đặc biệt, một Context dừng không có quyền tùy tiện kết thúc tài nguyên global đang được Context khác sử dụng.

## Tài liệu tham khảo

- [Apache Tomcat 10.1 — JNDI Resources How-To](https://tomcat.apache.org/tomcat-10.1-doc/jndi-resources-howto.html): namespace, Context Resource, GlobalNamingResources và ResourceLink.
- [Apache Tomcat 10.1 — Context Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/context.html): Resource/closeMethod/singleton, Context reload và parallel deployment.
- [Apache Tomcat 10.1 — GlobalNamingResources Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/globalresources.html): global Resource lifecycle và closeMethod.
- [Apache Tomcat 10.1 — JNDI DataSource Examples](https://tomcat.apache.org/tomcat-10.1-doc/jndi-datasource-examples-howto.html): connection pool và DriverManager.
- [Apache Tomcat 10.1 — Tomcat JDBC Connection Pool](https://tomcat.apache.org/tomcat-10.1-doc/jdbc-pool.html): Tomcat JDBC pool, timeout, JMX, abandoned/suspect connections.
- [Apache Tomcat 10.1 — Host Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/host.html): autoDeploy, deployment lifecycle và Host.
- [Apache Tomcat 10.1 — Cluster How-To](https://tomcat.apache.org/tomcat-10.1-doc/cluster-howto.html): session/cluster behavior khi rolling upgrade.
- [Jakarta Servlet 6.0 Specification](https://jakarta.ee/specifications/servlet/6.0/): ServletContextListener và application lifecycle.
- [Java SE 17 — AutoCloseable](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/AutoCloseable.html): try-with-resources và close semantics.

