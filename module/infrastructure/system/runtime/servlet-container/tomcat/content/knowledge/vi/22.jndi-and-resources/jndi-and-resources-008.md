# Phát hiện kết nối không được trả lại

Trong Apache Tomcat, ứng dụng Java thường truy cập database bằng **JNDI DataSource** được container cung cấp. DataSource sử dụng **JDBC connection pool** để tái sử dụng các kết nối vật lý. Mỗi HTTP request, scheduler hoặc background task có thể mượn một Connection, thực hiện SQL, rồi gọi **Connection.close()** để trả connection về pool.

Nếu một đường code không trả connection sau khi dùng, connection vẫn ở trạng thái **borrowed/active**. Nhiều lần như vậy sẽ làm pool cạn, các request tiếp theo phải chờ **getConnection()**, timeout hoặc trả lỗi. Hiện tượng này gọi là **connection leak**; nó khác với việc database còn nhìn thấy những physical connections hợp lệ đang idle do pool giữ lại để tái sử dụng.

Bài thuộc chương **JNDI và tài nguyên**, trong module vận hành **Apache Tomcat như servlet container**. Mục tiêu là xác định được dấu hiệu pool exhaustion; phân biệt leak với SQL chậm, transaction dài và pool quá nhỏ; thu thập metrics, stack trace, JMX, DB diagnostics; hiểu hai pool phổ biến **Tomcat DBCP 2** và **Tomcat JDBC Pool**; sửa mã JDBC và kiểm chứng sau triển khai.

## 1. Vòng đời của một JDBC connection được mượn từ pool

~~~mermaid
flowchart LR
    Req["Servlet / Repository / Job"]
    DS["JNDI DataSource"]
    Pool["Connection Pool"]
    Conn["Physical JDBC connections"]
    DB[("Database")]

    Req -->|"getConnection()"| DS
    DS -->|"borrow"| Pool
    Pool <--> Conn
    Conn <--> DB
    Req -->|"close(): trả lại"| Pool
~~~

Một lần dùng connection bình thường:

1. Tomcat khởi tạo JNDI Resource chứa thông tin JDBC pool.
2. Code ứng dụng lookup hoặc được inject một **javax.sql.DataSource**.
3. Khi cần SQL, code gọi **dataSource.getConnection()**.
4. Pool trả một connection handle/wrapper đang **active**.
5. Ứng dụng thực hiện query, update hoặc transaction.
6. Ứng dụng đóng ResultSet và Statement, sau đó **connection.close()**.
7. Pool thu hồi handle, reset/trả connection về danh sách **idle** nếu còn tái sử dụng được, hoặc đóng physical connection theo chính sách.

**Đóng pooled Connection không nhất thiết đóng socket database.** Nó thường báo cho pool rằng ứng dụng đã sử dụng xong.

| Đối tượng | Vai trò | Phạm vi sử dụng thông thường |
|---|---|---|
| javax.sql.DataSource | Nguồn connection, có thể được backing bởi pool | Sống theo ứng dụng/container |
| java.sql.Connection | Handle mượn được, chứa transaction state | Sống trong một unit of work ngắn |
| PreparedStatement | Lệnh SQL trên Connection | Sống trong scope thực thi SQL |
| ResultSet | Dữ liệu kết quả | Đóng khi không cần đọc tiếp |
| Physical DB session | Kết nối mà pool quản lý | Có thể sống qua nhiều HTTP requests |

### 1.1. Namespace javax.sql vẫn đúng ở Tomcat 10+

**javax.sql.DataSource**, **javax.naming.InitialContext**, **java.sql.Connection** là các API Java SE. Chúng vẫn giữ namespace **javax.sql/javax.naming/java.sql** khi ứng dụng chuyển từ Tomcat 9 sang Tomcat 10.1 hoặc Tomcat 11.

Các thay đổi javax → jakarta liên quan Servlet, JSP và các API Jakarta EE tương ứng; **không có jakarta.sql.DataSource** thay thế javax.sql.DataSource.

## 2. Connection leak là gì?

Một Connection bị leak khi code **vẫn giữ trạng thái đã mượn trong pool dù công việc sở hữu nó đáng lẽ đã kết thúc**.

Ví dụ pool có maxTotal 12:

~~~text
Thời gian    Active   Idle   Waiting
00:00        2        6      0
00:05        5        3      0
00:10        9        1      0
00:15        12       0      3
00:20        12       0      9
~~~

Nếu traffic, query duration và số background jobs không tăng đáng kể nhưng active cứ tăng và không giảm sau khi request kết thúc, đây là dấu hiệu nghi leak.

### 2.1. Những nguyên nhân thường gặp

- Quên gọi close().
- Return sớm trước đoạn close().
- SQLException hoặc RuntimeException bỏ qua close().
- Lưu Connection vào field của Servlet, static map, session hoặc ThreadLocal.
- Async task dùng Connection nhưng không quản lý lifecycle.
- Transaction được giữ mở trong khi gọi một dịch vụ bên ngoài.
- Code trả ResultSet/lazy stream cho caller nhưng không rõ ai sở hữu Connection.
- Background job hoặc scheduled task không giải phóng connection khi bị cancel.
- Tự tạo DataSource/pool mà không đóng khi ứng dụng undeploy.

**Active lâu chưa đủ để kết luận leak**: một truy vấn hợp lệ hoặc transaction dài cũng đang cần giữ Connection.

## 3. Phân biệt active, idle và physical connections

| Số đo | Ý nghĩa |
|---|---|
| Active/borrowed | Connection đã được cấp cho application code và chưa trả |
| Idle/available | Connection đang ở pool, sẵn sàng phục vụ lần mượn tiếp theo |
| Pool size | Tổng số connection đang được pool quản lý theo cách implementation định nghĩa |
| Max pool | Giới hạn connection của pool |
| Waiting/borrowers | Số thread đang đợi lấy connection |
| Borrow latency | Thời gian lấy được Connection từ pool |
| Borrow timeout/errors | Số lần mượn không thành công do timeout/lỗi |
| DB session count | Số connection vật lý DB nhìn thấy, không nhất thiết tương đương active |

Ví dụ:

~~~text
Tomcat pool: active=8, idle=4
Database: 12 sessions đến từ user orders_app
~~~

DB có 12 sessions là hợp lý vì cả 8 borrowed và 4 idle có thể vẫn giữ physical connection. Trong DB, một borrowed connection cũng có thể hiện trạng thái **idle** nếu tại thời điểm quan sát nó không chạy SQL.

### 3.1. Tại sao chỉ quan sát database không đủ?

Nếu connection đã được trả về pool, database vẫn có thể giữ session mở, chờ truy vấn tiếp theo. Ngược lại, connection bị leak phía JVM nhưng không đang query sẽ trông như idle tại database.

Do đó, muốn biết connection có được trả hay chưa phải đọc **pool metrics** hoặc logic ứng dụng, không suy đoán từ trạng thái database đơn lẻ.

## 4. Triệu chứng pool cạn trong ứng dụng Tomcat

Những dấu hiệu production:

- API đọc/ghi database chậm dần, timeout hoặc trả lỗi 500.
- HTTP worker threads đứng chờ ở DataSource.getConnection().
- Active chạm max pool và idle gần 0 trong thời gian dài.
- Waiting threads và thời gian chờ mượn tăng.
- Các endpoint không dùng DB vẫn trả lời bình thường.
- Restart Tomcat tạm khôi phục nhưng lỗi lặp lại khi traffic trở lại.
- Một node trong cụm lỗi, node khác chưa bị ảnh hưởng.
- Một số job batch cứ chạy lâu hơn dự kiến trong khi các request khác thiếu connection.

Mỗi triệu chứng chỉ là **tín hiệu**. Ví dụ, DB bị lock có thể làm query kéo dài khiến mọi connection hợp lệ đều đang active. Nếu không so sánh SQL/transaction latency, rất dễ chẩn đoán sai thành leak.

## 5. JNDI Resource và DataSource trong Tomcat

Ví dụ resource dùng **Tomcat DBCP 2** trong Context descriptor:

~~~xml
<Context>
    <Resource
        name="jdbc/OrdersDB"
        auth="Container"
        type="javax.sql.DataSource"
        factory="org.apache.tomcat.dbcp.dbcp2.BasicDataSourceFactory"
        driverClassName="org.postgresql.Driver"
        url="jdbc:postgresql://db.internal.example:5432/orders"
        username="orders_app"
        password="REPLACE_VIA_DEPLOYMENT_SECRET"
        initialSize="2"
        minIdle="2"
        maxIdle="8"
        maxTotal="12"
        maxWaitMillis="10000"
        testOnBorrow="true"
        validationQuery="SELECT 1" />
</Context>
~~~

**Đây là ví dụ kiến thức**, không phải production configuration dùng nguyên trạng. Password là placeholder; Tomcat không tự thực hiện mọi cú pháp thay thế biến môi trường nếu chưa có cơ chế property source/secret injection phù hợp. Cần cấu hình secrets, kích thước pool và JDBC driver theo môi trường thật.

Ứng dụng lookup DataSource:

~~~java
import javax.naming.InitialContext;
import javax.sql.DataSource;

DataSource ds = (DataSource)
    new InitialContext().lookup(
        "java:comp/env/jdbc/OrdersDB"
    );
~~~

Có thể khai báo tham chiếu ở WEB-INF/web.xml:

~~~xml
<resource-ref>
    <description>Orders JDBC pool</description>
    <res-ref-name>jdbc/OrdersDB</res-ref-name>
    <res-type>javax.sql.DataSource</res-type>
    <res-auth>Container</res-auth>
</resource-ref>
~~~

### 5.1. JNDI lookup khác mượn Connection

Lookup DataSource không có nghĩa request đang mượn một connection. **dataSource.getConnection()** mới là thao tác lấy handle từ pool.

Có thể cache hoặc inject DataSource dùng lâu dài, nhưng **không cache Connection** theo cách tương tự.

### 5.2. JDBC driver trong classloader nào?

JNDI Resource được quản lý từ phía Tomcat. JDBC driver phải khả dụng ở classloader phù hợp với factory/pool; nhiều triển khai đặt driver JAR trong **$CATALINA_BASE/lib** hoặc common library được cấu hình.

Không giả định driver nằm trong WEB-INF/lib luôn được container-managed pool nhìn thấy; kiểm tra classloader và tài liệu Tomcat version thực tế.

## 6. Xác định pool factory trước khi bật leak detection

Tomcat có hai họ pool thường gặp:

| Thuộc tính | Tomcat DBCP 2 | Tomcat JDBC Pool |
|---|---|---|
| Factory | org.apache.tomcat.dbcp.dbcp2.BasicDataSourceFactory | org.apache.tomcat.jdbc.pool.DataSourceFactory |
| Pool maximum | maxTotal | maxActive |
| Thời gian chờ lấy | maxWaitMillis | maxWait |
| Abandoned removal | removeAbandonedOnBorrow / removeAbandonedOnMaintenance | removeAbandoned |
| Ngưỡng abandoned | removeAbandonedTimeout | removeAbandonedTimeout |
| Log khi thu hồi | logAbandoned | logAbandoned |
| Phát hiện suspect không chủ động thu hồi | Metrics/tracing hoặc cơ chế hỗ trợ của phiên bản | suspectTimeout khi cấu hình phù hợp |
| Quản trị | JMX/MBeans DBCP | JMX của Tomcat JDBC Pool |

Nếu không khai báo factory, hành vi mặc định phụ thuộc Tomcat Resource factory/version. **Không được sao chép tham số maxActive của JDBC Pool sang DBCP rồi nghĩ nó đang giới hạn maxTotal**.

### 6.1. Đơn vị cấu hình cần ghi nhớ

- **maxWaitMillis** của DBCP 2: mili-giây trong các cấu hình hỗ trợ thuộc tính này.
- **maxWait** của Tomcat JDBC Pool: mili-giây.
- **timeBetweenEvictionRunsMillis**: mili-giây.
- **removeAbandonedTimeout**: giây.
- **suspectTimeout** của Tomcat JDBC Pool: giây.

Cần tra cứu hành vi của **factory và version thực tế**, đặc biệt khi đổi Tomcat hoặc thư viện pool.

## 7. Thiết lập baseline bằng metrics

Trước khi bật các cơ chế tự thu hồi, đo:

1. Active trung bình và đỉnh theo phút.
2. Idle trung bình.
3. Active/max ratio.
4. Waiting threads hoặc số request chờ.
5. Thời gian mượn Connection (p50/p95/p99).
6. Số borrow timeouts.
7. SQL execution latency và transaction duration.
8. Request throughput theo route.
9. Background jobs đang chạy.
10. Số connection thực sự đang dùng trên từng Tomcat node.

~~~mermaid
flowchart LR
    A["Active / idle / waiters"]
    B["Request throughput"]
    C["SQL / transaction latency"]
    D["Borrow stack / request trace"]
    Root["Xác định nguồn cạn pool"]

    A --> Root
    B --> Root
    C --> Root
    D --> Root
~~~

Một leak chậm thường làm **đường cơ sở active dâng lên qua nhiều chu kỳ traffic**. Một traffic spike bình thường khiến active tăng rồi giảm khi workload kết thúc.

### 7.1. Không cảnh báo chỉ vì active sát max trong vài giây

Một pool có thể hoạt động sát max khi tải cao và mọi Connection vẫn được trả đúng. Cảnh báo tốt kết hợp:

~~~text
active cao kéo dài
AND idle gần 0
AND borrow wait tăng hoặc timeout xuất hiện
~~~

Đối với leak chậm, cũng cần kiểm tra active có giảm sau khi lượng request sụt xuống không.

## 8. DBCP 2: cấu hình abandoned connection detection

Tomcat DBCP 2 có thể đánh giá connection bị coi là abandoned:

- **removeAbandonedOnBorrow**: kiểm tra trong hoàn cảnh mượn kết nối khi các điều kiện khan hiếm pool phù hợp.
- **removeAbandonedOnMaintenance**: kiểm tra trong chu kỳ maintenance/eviction nếu chu kỳ này được kích hoạt.
- **removeAbandonedTimeout**: ngưỡng thời gian để xét abandoned.
- **logAbandoned**: ghi thông tin, thường gồm stack trace mượn connection, khi cơ chế abandoned xử lý.

Ví dụ **chỉ dùng ở staging/điều tra có kiểm soát**:

~~~xml
<Context>
    <Resource
        name="jdbc/OrdersDB"
        auth="Container"
        type="javax.sql.DataSource"
        factory="org.apache.tomcat.dbcp.dbcp2.BasicDataSourceFactory"
        driverClassName="org.postgresql.Driver"
        url="jdbc:postgresql://db.internal.example:5432/orders"
        username="orders_app"
        password="REPLACE_VIA_DEPLOYMENT_SECRET"
        maxTotal="12"
        maxWaitMillis="10000"
        removeAbandonedOnBorrow="true"
        removeAbandonedOnMaintenance="true"
        removeAbandonedTimeout="180"
        logAbandoned="true"
        timeBetweenEvictionRunsMillis="30000" />
</Context>
~~~

**Quan trọng:** đây là cấu hình có khả năng **thu hồi/đóng connection đang borrowed**, không chỉ ghi log. Cần đo độ dài query/transaction hợp lệ trước khi bật trong production.

### 8.1. Vì sao removeAbandonedOnBorrow không log liên tục?

Ở nhiều phiên bản DBCP 2, cơ chế removeAbandonedOnBorrow được thực hiện khi pool có mức khan hiếm connection nhất định; không phải mọi connection quá timeout đều được kiểm tra trong mọi lần borrow.

Vì vậy, không thấy log ngay chưa đủ kết luận không có leak. Cần hiểu điều kiện kích hoạt chính xác theo DBCP version.

### 8.2. Vì sao maintenance cần timeBetweenEvictionRunsMillis?

Nếu muốn quét abandoned connection qua **removeAbandonedOnMaintenance**, cần chu kỳ maintenance thực sự chạy. Với cấu hình không bật evictor/maintenance, setting có thể không được thực thi theo mong đợi.

### 8.3. Nguy cơ thu hồi nhầm connection hợp lệ

Một batch SQL cần 4 phút nhưng timeout là 180 giây có thể bị đánh dấu là abandoned, tùy cách pool xác định last-used. Khi pool đóng connection giữa transaction:

- SQL có thể thất bại.
- Transaction bị rollback hoặc xử lý lỗi phức tạp.
- Request có thể trả 500.
- Retry có thể làm DB quá tải.
- Log abandoned có thể là false positive từ workload hợp lệ.

**Abandoned removal chỉ là lưới an toàn bổ sung, không thay thế sửa code và giới hạn transaction đúng.**

## 9. Tomcat JDBC Pool: suspectTimeout và abandoned removal

Để dùng **Tomcat JDBC Pool**, Resource có thể chọn factory:

~~~xml
<Context>
    <Resource
        name="jdbc/OrdersDB"
        auth="Container"
        type="javax.sql.DataSource"
        factory="org.apache.tomcat.jdbc.pool.DataSourceFactory"
        driverClassName="org.postgresql.Driver"
        url="jdbc:postgresql://db.internal.example:5432/orders"
        username="orders_app"
        password="REPLACE_VIA_DEPLOYMENT_SECRET"
        initialSize="2"
        minIdle="2"
        maxIdle="8"
        maxActive="12"
        maxWait="10000"
        jmxEnabled="true"
        suspectTimeout="120"
        timeBetweenEvictionRunsMillis="30000" />
</Context>
~~~

Mẫu này cho phép xem xét **suspect connections** với điều kiện pool/cleaner phù hợp, **không bật removeAbandoned**.

### 9.1. Sự khác biệt cốt lõi

| Cơ chế | Ý nghĩa |
|---|---|
| suspectTimeout | Phát hiện/log connection nghi giữ quá lâu; không mặc định thu hồi |
| removeAbandoned | Cho phép đóng connection bị coi là abandoned |
| removeAbandonedTimeout | Ngưỡng abandoned removal |
| logAbandoned | Ghi thông tin/stack liên quan abandoned handling |
| jmxEnabled | Cung cấp thông tin quản trị qua JMX khi hỗ trợ |
| timeBetweenEvictionRunsMillis | Chu kỳ pool cleaner theo cấu hình |

**Bắt đầu với cơ chế quan sát không chủ động thu hồi** thường an toàn hơn đối với hệ thống có query/transaction dài. Tuy vậy, cần test rằng suspect log và JMX listener thật sự hoạt động trong version bạn dùng.

### 9.2. Nếu cần bật automatic removal

Ví dụ các attribute cho Tomcat JDBC Pool:

~~~xml
removeAbandoned="true"
removeAbandonedTimeout="240"
logAbandoned="true"
~~~

Không coi những attribute này là cấu hình tương đương một-một với **removeAbandonedOnBorrow/OnMaintenance của DBCP 2**. Điều kiện, chu kỳ và hành vi thu hồi có thể khác.

Không bật timeout quá thấp chỉ để khiến log xuất hiện sớm. Điều này có thể làm ngắt connection đang xử lý transaction hợp lệ.

## 10. JMX/MBeans: quan sát pool trong JVM

Tomcat và các pool có thể xuất metrics qua **JMX**. Tên MBean/ObjectName và các thuộc tính tùy pool, Context, phiên bản và cấu hình.

Những số liệu cần tìm:

- Active/borrowed connections.
- Idle/available connections.
- Pool size và giới hạn.
- Waiters hoặc wait count nếu được hỗ trợ.
- Borrow timeout/errors.
- Một số dữ liệu suspect/abandoned của pool phù hợp.

Cách làm:

1. Xác định Resource JNDI và factory thật.
2. Kiểm tra JMX đã được pool bật chưa.
3. Sử dụng công cụ JMX hoặc exporter đã được phép trong mạng quản trị.
4. Duyệt những MBean hiện có, không đoán ObjectName từ ví dụ Internet.
5. Mượn/trả một connection trong staging và quan sát active/idle thay đổi.
6. Xây dashboard theo **Tomcat node, Context và pool name**.

### 10.1. Không mở JMX remote ra Internet

JMX/RMI có thể cấp quyền quan sát hoặc thao tác quản trị nhạy cảm. Dùng kết nối có authentication/TLS hoặc exporter chỉ công khai trong mạng quản trị được bảo vệ.

Dashboard JDBC không cần đọc password hoặc dump mọi connection string chứa credentials.

## 11. Log abandoned: stack trace nói lên điều gì?

Một log mô phỏng:

~~~text
WARN abandoned JDBC connection
Resource: jdbc/OrdersDB
Borrow stack:
  com.example.orders.repository.OrderRepository.findOrders(OrderRepository.java:84)
  com.example.orders.service.OrderService.search(OrderService.java:122)
  com.example.orders.web.OrderServlet.doGet(OrderServlet.java:67)
~~~

Đây là **minh họa**, không phải định dạng log cố định.

Các bước phân tích:

1. Ghi Tomcat node, pool, thời điểm log.
2. Tìm code path gọi **getConnection()**.
3. Kiểm tra các nhánh **return/throw/cancel/timeout** từ đó.
4. Kiểm tra ResultSet, PreparedStatement và Connection có close được không.
5. Đối chiếu với SQL latency, DB locks và transaction duration.
6. Đối chiếu request ID hoặc job ID khi có.
7. Sửa gốc, viết regression test và so sánh metrics trước/sau.

### 11.1. Borrow stack không nhất thiết chỉ đúng dòng gây leak

Stack cho biết điểm mượn connection. Lỗi có thể nằm ở service phía trên giữ connection trong lúc gọi mạng, hoặc một exception ở chặng sau không đóng connection.

Vì vậy cần hiểu **connection owner** và **thời gian giữ**, không chỉ đọc line number của getConnection().

### 11.2. Diagnostic tracing cũng có overhead

Ghi stack traces tại borrow có thể tăng chi phí CPU, bộ nhớ và dung lượng log. Chỉ bật ở pool bị ảnh hưởng và khoảng thời gian điều tra phù hợp. Không lưu DB password, raw SQL chứa PII hoặc token trong log.

## 12. Thread dump khi getConnection() bị nghẽn

Một request đang chờ pool có thể xuất hiện dạng:

~~~text
http-nio-8080-exec-27 TIMED_WAITING
  at ...GenericObjectPool.borrowObject(...)
  at ...BasicDataSource.getConnection(...)
  at ...OrderRepository.findOrders(...)
  at ...OrderServlet.doGet(...)
~~~

Tên class/stack thay đổi theo pool version.

**Thread đang chờ borrow chưa chắc là thủ phạm leak.** Nó là request **chưa lấy được connection**, thường là nạn nhân khi pool đã cạn.

Cần tìm:

- Những thread đang thực thi query lâu.
- Những job đang giữ transaction.
- Async tasks chưa cleanup.
- Borrow stack của connection thực sự đang active.
- Pool metrics và DB wait events.

### 12.1. Thread dump có giới hạn

Một leaked connection có thể được mượn trong request đã kết thúc, còn HTTP thread đã quay về worker pool. Thread dump hiện tại sẽ không luôn hiển thị stack của request gây leak.

Do đó, **borrow-time stack logging hoặc tracing ứng dụng** là bổ sung quan trọng.

## 13. Database diagnostics: hỗ trợ nhưng không thay pool metrics

Với PostgreSQL, truy vấn có quyền quản trị phù hợp:

~~~sql
SELECT
    pid,
    usename,
    application_name,
    state,
    wait_event_type,
    wait_event,
    now() - backend_start AS connection_age,
    now() - state_change AS state_age
FROM pg_stat_activity
WHERE datname = 'orders'
ORDER BY state_change ASC;
~~~

Có thể phân biệt:

- **active**: query đang chạy.
- **idle**: database session đang chờ lệnh.
- **idle in transaction**: transaction còn mở dù lúc này không chạy query.
- **wait_event**: một loại chờ như lock hoặc I/O tùy database.

**Idle in transaction** là dấu hiệu cần điều tra vì có thể giữ lock và tài nguyên DB. Nhưng pool borrowed/idle ở JVM vẫn phải được xem riêng.

### 13.1. Không KILL database session khi chưa hiểu tác động

KILL một session có thể làm rollback transaction hợp lệ, tạo lỗi request và gây retry. Nếu connection leak thật ở code, pool cũng có thể mở session mới và lặp lỗi.

Chỉ thực hiện khi có quy trình incident response, hiểu owner/transaction và phương án phục hồi.

### 13.2. Với MySQL/MariaDB hoặc DB khác

Sử dụng processlist/performance_schema hoặc công cụ quan sát do vendor cung cấp. Không mặc định mọi trạng thái **Sleep/idle** là connection leak; pool cố ý giữ các physical connections idle để tái sử dụng.

## 14. Ví dụ gây leak do return sớm

**Ví dụ cố tình sai:**

~~~java
public boolean exists(DataSource ds, long orderId)
        throws SQLException {

    Connection connection = ds.getConnection();

    if (orderId <= 0) {
        return false; // Sai: connection chưa được close().
    }

    boolean found = queryOrder(connection, orderId);

    connection.close();
    return found;
}
~~~

Nếu orderId <= 0, connection không được trả. Nếu queryOrder() ném SQLException hoặc RuntimeException, close() cuối method cũng bị bỏ qua.

### 14.1. Vì sao close ở cuối method không đủ?

Các nhánh có thể làm method kết thúc sớm:

- Return.
- Exception khi prepare statement.
- Exception khi executeQuery.
- Exception khi mapping ResultSet.
- Cancellation, timeout.
- Thay đổi code mới bổ sung một nhánh khác.

Không nên vá bằng cách rải thêm close() ở từng nhánh rồi phụ thuộc vào việc lập trình viên luôn nhớ chúng.

## 15. Cách đúng: try-with-resources

Ví dụ repository:

~~~java
package com.example.orders.repository;

import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

public class OrderRepository {

    private final DataSource dataSource;

    public OrderRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public boolean exists(long id) throws SQLException {
        if (id <= 0) {
            return false;
        }

        String sql = "SELECT 1 FROM orders WHERE id = ?";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps =
                     connection.prepareStatement(sql)) {

            ps.setLong(1, id);

            try (ResultSet rs = ps.executeQuery()) {
                return rs.next();
            }
        }
    }
}
~~~

Những điểm đúng:

1. Validate input trước khi mượn nếu có thể.
2. DataSource là dependency sống lâu; Connection chỉ sống trong một method scope.
3. PreparedStatement dùng parameter binding.
4. ResultSet, Statement và Connection được đóng theo thứ tự ngược.
5. Dù method return hoặc ném exception trong try, Java vẫn đóng resources đã khởi tạo thành công.

### 15.1. Thứ tự close

~~~text
try (
    Connection c = ...
    PreparedStatement ps = ...
    ResultSet rs = ...
) {
    ...
}

Khi thoát:
  rs.close()
  ps.close()
  c.close()  -> trả về pool
~~~

Try-with-resources có cơ chế **suppressed exceptions**, giúp giữ thông tin lỗi chính khi close() của một resource cũng thất bại.

## 16. Không cache Connection trong Servlet hoặc service singleton

Một mẫu sai:

~~~java
public class OrderServlet extends HttpServlet {

    private Connection sharedConnection;

    public void init() throws ServletException {
        sharedConnection = getDataSource().getConnection();
    }

    // Các request sử dụng sharedConnection.
}
~~~

Servlet thường phục vụ nhiều request đồng thời. Việc giữ một Connection chung trong field có thể:

- Giữ borrowed connection cho đến khi Context dừng.
- Làm lẫn transaction giữa các request.
- Gây race conditions và hành vi driver không xác định.
- Khó phục hồi nếu physical connection chết.
- Cản trở redeploy/garbage collection khi không cleanup.

**Cache DataSource, không cache Connection**. Mỗi unit of work nên mượn và trả theo scope rõ ràng.

### 16.1. ThreadLocal<Connection> cũng nguy hiểm

HTTP worker threads được Tomcat tái sử dụng. ThreadLocal không được remove có thể giữ connection qua nhiều request, lẫn transaction và giữ classloader cũ.

Nếu framework transaction manager dùng ThreadLocal bên trong, tuân thủ lifecycle framework; đừng tự giữ Connection dài hạn trong ThreadLocal.

## 17. Transaction: commit, rollback và release

Khi tắt autoCommit, cần quản lý transaction rõ:

~~~java
public void transfer(DataSource ds, long fromId, long toId)
        throws SQLException {

    try (Connection connection = ds.getConnection()) {
        connection.setAutoCommit(false);

        try {
            debit(connection, fromId);
            credit(connection, toId);
            connection.commit();

        } catch (SQLException | RuntimeException failure) {
            try {
                connection.rollback();
            } catch (SQLException rollbackError) {
                failure.addSuppressed(rollbackError);
            }
            throw failure;
        }
    }
}
~~~

Ví dụ tập trung vào rollback và close; code production còn cần chính sách **reset autoCommit, isolation, readOnly/schema** khi connection trở về pool, hoặc dùng transaction manager đã được cấu hình đúng.

### 17.1. Close không thay commit

Không mặc định connection.close() sẽ commit transaction đang mở. Behavior khi còn transaction phụ thuộc driver/pool; cần hoàn tất commit/rollback đúng nghĩa và bảo đảm không để transaction ở trạng thái dở dang.

### 17.2. Transaction dài làm giống connection leak

Một transaction đang giữ connection trong lúc gọi REST API ngoài, gửi email hoặc chờ user input có thể làm active tăng dù cuối cùng close.

Giữ transaction ngắn, giới hạn công việc thực hiện khi Connection còn borrowed và điều chỉnh kiến trúc nghiệp vụ nếu cần.

## 18. Async và background jobs: ownership của Connection

Mẫu sai:

~~~java
Connection connection = dataSource.getConnection();

executor.submit(() -> {
    process(connection);
});

// Không rõ thread nào, thời điểm nào phải close().
~~~

Nếu task không chạy, bị cancel hoặc lỗi, connection có thể bị giữ mãi. Chuyển cùng Connection qua nhiều threads cũng tạo rủi ro concurrency.

Mẫu tốt hơn:

~~~java
executor.submit(() -> {
    try (Connection connection = dataSource.getConnection()) {
        process(connection);
    } catch (SQLException ex) {
        reportFailure(ex);
    }
});
~~~

Task dùng connection **tự mượn và tự trả**. ExecutorService phải được quản lý vòng đời, giới hạn queue, có timeout và shutdown lúc Context dừng.

### 18.1. Không giữ JDBC connection khi chờ network call

Không tối ưu:

~~~java
try (Connection c = dataSource.getConnection()) {
    Order order = loadOrder(c, id);
    PricingResult pricing = remotePricingService.call(order);
    return combine(order, pricing);
}
~~~

Nếu remotePricingService chậm, connection vẫn borrowed dù không chạy SQL.

Khi nghiệp vụ cho phép:

~~~java
Order order;

try (Connection c = dataSource.getConnection()) {
    order = loadOrder(c, id);
}

// Connection đã được trả.
PricingResult pricing = remotePricingService.call(order);
return combine(order, pricing);
~~~

Không được tách transaction nếu điều đó phá vỡ tính nguyên tử nghiệp vụ. Nhưng khi không cần, hãy **mượn muộn nhất có thể và trả sớm nhất có thể**.

## 19. Lazy ResultSet và streaming response

Một lỗi khó thấy là method repository trả **ResultSet, Stream hoặc Iterator** cần Connection còn mở, nhưng caller không được giao trách nhiệm close rõ ràng.

Ví dụ tình huống:

~~~text
Repository mở Connection + executeQuery
  -> trả lazy iterator
Controller trả HTTP response dạng streaming
  -> client mất kết nối giữa chừng
  -> iterator không được close
  -> Connection vẫn borrowed
~~~

Để an toàn:

- Ưu tiên đọc/mapping dữ liệu đủ dùng trong JDBC scope.
- Với stream lớn, dùng cấu trúc closeable và lifecycle được quản lý tường minh.
- Khi client cancel/disconnect, cleanup JDBC resources trong finally/try-with-resources.
- Không để một slow HTTP consumer giữ DB connection vô hạn khi không cần.

## 20. Tính tổng giới hạn pool của toàn cụm Tomcat

Ví dụ:

~~~text
Tomcat A: OrdersDB pool maxTotal=30
Tomcat B: OrdersDB pool maxTotal=30
Tomcat C: OrdersDB pool maxTotal=30

Tổng giới hạn danh nghĩa của ba pool: 90 connections
~~~

Nếu database còn phục vụ background jobs, analytics, migration, admin console hoặc nhiều application khác, tổng nhu cầu có thể vượt **database max_connections**.

### 20.1. Tăng maxTotal không phải sửa leak

Nếu mỗi request quên trả một connection, pool 10 connections cạn nhanh; pool 100 connections chỉ chậm cạn hơn và làm DB chịu áp lực lớn hơn.

Chỉ tăng pool khi:

- Có bằng chứng rằng code trả connections đúng.
- Database đủ capacity.
- Throughput/latency cải thiện trong load test.
- Tổng mọi pool và service vẫn nằm trong budget.
- Có giới hạn chờ mượn và cảnh báo.

### 20.2. Max wait hữu hạn

Một maxWait/maxWaitMillis hợp lý giúp request thất bại có kiểm soát thay vì chiếm HTTP threads quá lâu. Tuy nhiên, retry hàng loạt từ client có thể làm tình hình xấu thêm; cần chính sách backoff, circuit breaker hoặc load shedding phù hợp.

## 21. Quan sát connection owner bằng tracing

Pool metrics cho biết số lượng active nhưng chưa nói **ai giữ connection**. Có thể bổ sung tracing có kiểm soát:

~~~text
Borrow:
  traceId=req-123
  route=GET /orders/api/orders
  operation=OrderRepository.search
  borrowedAt=10:01:02.005

Return:
  traceId=req-123
  heldMs=48
  returnedAt=10:01:02.053
~~~

Thông tin hữu ích:

- Connection held duration.
- Route/service/job tương ứng.
- Query duration.
- Thời gian nằm trong transaction.
- Connection close success/failure.
- Số connection chưa có return event.

### 21.1. Giữ bí mật khi trace

Không log password, session cookie, raw Authorization header, token, connection string chứa secret hoặc SQL literal nhạy cảm. Không sử dụng traceId làm label metric có cardinality vô hạn.

Có thể log tên route template và operation cố định; dùng sampling và thời hạn lưu giữ phù hợp.

### 21.2. Wrapper tự viết cũng có thể gây leak

Nếu tự bọc DataSource/Connection để đo borrow/close:

- Bảo đảm close được forward chính xác.
- Dọn map theo dõi khi close/failure.
- Không giữ strong reference đến connection đã trả.
- Tôn trọng exception, unwrap và các API của JDBC.
- Có thread-safe logic và test concurrency.

Ưu tiên instrumentation của pool hoặc thư viện đã được kiểm chứng nếu có.

## 22. Quy trình chẩn đoán khi production cạn connection

### Bước 1: Xác định phạm vi

Ví dụ:

~~~text
/orders/api/orders: 500 và latency tăng
/health/live: vẫn phản hồi
Tomcat CPU: không quá cao
DataSource: jdbc/OrdersDB
~~~

### Bước 2: Chụp metrics theo từng node/pool

Lưu lại active, idle, max, waiting, borrow timeouts, request rate và SQL latency. Nếu chỉ một pool cạn, không mở rộng điều tra sang mọi tài nguyên JNDI không liên quan.

### Bước 3: Thu thập evidence

- Abandoned/suspect log nếu có.
- Thread dumps.
- Application trace từ route/job.
- DB query/transaction wait state.
- Thời điểm deploy gần nhất và version WAR.

Không restart ngay nếu còn có thể lấy diagnostics quan trọng mà không gây nguy cơ thêm.

### Bước 4: Xác định root cause

Có thể là:

- Missing close/early return.
- Một exception path.
- Async task giữ connection.
- SQL query chậm hoặc lock.
- Transaction dài.
- Pool quá nhỏ hoặc DB max connections.
- Connection validation/network failures.

### Bước 5: Giảm tác động có kiểm soát

- Tạm ngừng workload gây leak nếu được phép.
- Drain node lỗi khỏi load balancer.
- Rollback bản release có regression.
- Chỉ tăng capacity khi DB còn headroom và đã hiểu rủi ro.
- Cân nhắc abandoned reclamation sau khi đo query/transaction hợp lệ.
- Restart node theo quy trình khi cần, không coi restart là sửa gốc.

### Bước 6: Sửa và xác minh

Dùng try-with-resources, transaction scope ngắn, cleanup async, regression tests và load test. Theo dõi active có trở lại baseline, waiting/timeout giảm và không còn stack nghi vấn khi traffic thực chạy.

## 23. Thực hành: tái hiện leak trên staging

**Không cố ý leak trên production.** Dùng Tomcat và DB thử nghiệm độc lập, pool nhỏ để quan sát hiện tượng.

Quy trình:

1. Tạo JNDI DataSource trong staging với maxTotal nhỏ.
2. Viết endpoint thử nghiệm có nhánh không close.
3. Gửi request có kiểm soát tới nhánh lỗi.
4. Quan sát active tăng, idle giảm.
5. Xem borrow timeout và log suspect/abandoned khi ngưỡng đến.
6. Đọc thread dump của thread đang chờ.
7. Sửa endpoint với try-with-resources.
8. Reset môi trường test về trạng thái sạch.
9. Chạy lại cùng workload.
10. Kiểm tra active trở về baseline sau mỗi chu kỳ.

Mẫu **chỉ dùng trong staging cô lập**:

~~~java
public void brokenHandler(DataSource ds, boolean skip)
        throws SQLException {

    Connection c = ds.getConnection();

    if (skip) {
        return; // Cố tình leak.
    }

    try (PreparedStatement ps =
                 c.prepareStatement("SELECT 1")) {
        try (ResultSet rs = ps.executeQuery()) {
            rs.next();
        }
    }

    c.close();
}
~~~

Bản sửa:

~~~java
public void fixedHandler(DataSource ds, boolean skip)
        throws SQLException {

    try (Connection c = ds.getConnection()) {
        if (skip) {
            return;
        }

        try (PreparedStatement ps =
                     c.prepareStatement("SELECT 1");
             ResultSet rs = ps.executeQuery()) {
            rs.next();
        }
    }
}
~~~

### 23.1. Tiêu chí pass

| Kiểm tra | Trước sửa | Sau sửa |
|---|---|---|
| Active trở về baseline sau request | Không trên nhánh leak | Có |
| Kẹt tại getConnection dưới tải test nhỏ | Có thể | Không do nhánh leak này |
| Log abandoned ở nhánh lỗi | Có thể | Không còn sau khi đã xử lý |
| Resource trả ở early return | Không | Có |
| Resource trả khi SQLException | Không chắc | Có |
| Regression test được thêm | Chưa | Có |

## 24. Unit test và integration test cho lifecycle

### 24.1. Unit test

Dùng fake/mock DataSource và Connection wrapper có đếm borrow/close nếu phù hợp:

- Success path trả connection.
- Early return path trả connection.
- SQLException path trả connection.
- RuntimeException path trả connection.
- Statement và ResultSet được đóng.
- Không giữ Connection vào field/static map.
- Không có async task chưa cleanup.

### 24.2. Integration test

Dùng đúng factory pool cần triển khai:

- Kiểm tra JNDI lookup.
- Chạy workload có nhiều request.
- Đọc active/idle từ pool thật sau mỗi chu kỳ.
- Chờ một khoảng hợp lý cho async và maintenance rồi assert trở về baseline.
- Test load có query chậm hợp lệ để detector không thu hồi nhầm.
- Test pool exhaustion để xác nhận timeout và lỗi xử lý có kiểm soát.

### 24.3. Một node có thể che lỗi trong số liệu tổng

Khi nhiều Tomcat nodes, một node có thể leak do chỉ nó chạy job hoặc có bản WAR khác. Dashboard cần nhãn **node, Context, pool**, không chỉ tổng active toàn cụm.

## 25. Leak khi redeploy và shutdown

Ngoài per-request leak, có thể có các vấn đề lifecycle:

- Application tự tạo pool nhưng không đóng lúc Context bị hủy.
- Scheduler vẫn chạy khi webapp undeploy.
- Background listener/broker consumer còn giữ DataSource và Connection.
- ThreadLocal hoặc static cache giữ tham chiếu classloader cũ.
- Async request không kết thúc.
- JDBC driver hoặc worker thread còn sống sai lifecycle.

### 25.1. Ai sở hữu pool?

Nếu Tomcat tạo **JNDI Resource** và quản lý pool theo Context, ứng dụng chỉ lookup và sử dụng DataSource. **Không cast DataSource sang pool implementation rồi close toàn pool sau mỗi request.**

Nếu ứng dụng tự tạo một pool riêng, chính ứng dụng phải quản lý đóng pool khi shutdown bằng API tương ứng.

### 25.2. Dọn background jobs đúng lúc

Trong shutdown lifecycle:

1. Ngừng tạo jobs mới.
2. Đóng subscription/listener.
3. Chờ/cancel công việc theo giới hạn thời gian.
4. Đảm bảo mỗi worker trả JDBC connection đang mượn.
5. Shutdown ExecutorService.
6. Giải phóng pool do application sở hữu.
7. Không tạo thêm JDBC request sau khi Context stopped.

## 26. Bảo mật cấu hình JNDI và giám sát

- Giữ DB credentials trong secret store hoặc cơ chế triển khai được bảo vệ.
- Giới hạn quyền đọc Context XML và keystore.
- Dùng database user quyền tối thiểu.
- Không ghi password/token vào abandoned logs hoặc JMX dashboard.
- Giới hạn quyền JMX/metrics exporter.
- Không mở database hoặc JMX port ra mạng không tin cậy.
- Có kế hoạch rotate credentials và kiểm tra pool phục hồi sau rotate.
- Không KILL database sessions ngoài quy trình ứng phó sự cố.

**Bật abandoned removal mà không sửa gốc** có thể làm hạ active tạm thời nhưng gây lỗi transaction và che mất bằng chứng.

## 27. Checklist production

- [ ] Xác định đúng JNDI Resource, Context, Tomcat node.
- [ ] Biết pool factory là DBCP 2 hay Tomcat JDBC Pool.
- [ ] Không trộn maxTotal và maxActive hoặc maxWaitMillis và maxWait.
- [ ] Kiểm tra đơn vị thời gian của timeout/maintenance settings.
- [ ] Theo dõi active, idle, max, waiting và borrow latency.
- [ ] So sánh active với HTTP throughput và SQL latency.
- [ ] Không kết luận từ database session idle đơn lẻ.
- [ ] Có cảnh báo khi pool cạn kéo dài hoặc borrow timeout tăng.
- [ ] Dùng abandoned/suspect logging có kiểm soát.
- [ ] Không đặt abandoned timeout thấp hơn workload hợp lệ.
- [ ] Thu thập borrow stack và tìm nhánh quên close().
- [ ] Phân biệt thread chờ mượn với task đang giữ Connection.
- [ ] JDBC code dùng try-with-resources cho Connection/Statement/ResultSet.
- [ ] Không giữ Connection trong Servlet field, HttpSession, cache, ThreadLocal.
- [ ] Async/background task tự mượn và tự trả Connection.
- [ ] Transaction commit/rollback rõ ràng và không giữ connection quá lâu.
- [ ] Streaming/lazy result có lifecycle giải phóng khi cancel.
- [ ] Tổng pool limits của mọi node nằm trong DB connection budget.
- [ ] Không tăng maxTotal để che leak chưa được sửa.
- [ ] JMX/log được bảo vệ, không để lộ secrets.
- [ ] Có test early return, SQLException, cancellation, slow query.
- [ ] Có kế hoạch drain, rollback và restart nếu sự cố nghiêm trọng.
- [ ] Có metrics theo node/Context/pool và regression test sau sửa.
- [ ] Resource được cleanup khi ứng dụng redeploy hoặc shutdown.

## 28. Tổng kết

**Phát hiện kết nối không được trả lại** trong Tomcat đòi hỏi hiểu vòng đời **JNDI DataSource → Connection.borrow → SQL/transaction → Connection.close → trả về pool**. Connection active lâu không nhất thiết là leak; nhưng active tăng không trở về baseline, idle giảm và borrowers chờ/timeout là dấu hiệu cần kiểm tra ngay.

Sáu nguyên tắc chính:

1. **DataSource dùng lâu dài, Connection dùng trong scope ngắn.** Close pooled Connection thường là trả về pool.
2. **Quan sát pool trước khi chẩn đoán.** Kết hợp active/idle/borrow wait với query latency, thread dump, DB diagnostics và borrow stack.
3. **DBCP 2 và Tomcat JDBC Pool có cơ chế abandoned khác nhau.** Đọc đúng factory, timeout và điều kiện kích hoạt.
4. **Logging và suspect detection tìm bằng chứng; automatic removal có rủi ro làm hỏng transaction hợp lệ.** Không bật ngưỡng thấp một cách tùy tiện.
5. **Try-with-resources, transaction scope rõ và cleanup async là cách sửa gốc.** Tăng kích thước pool không chữa leak.
6. **Với nhiều Tomcat node, phải tính connection budget và quan sát từng pool.** Restart chỉ là biện pháp khôi phục tạm nếu code vẫn leak.

Một hệ thống Tomcat vận hành tốt không chỉ tránh được **getConnection() timeout**, mà còn **xác định connection được mượn ở đâu, vì sao chưa trả, sửa được đường code gây leak, và chứng minh bằng test rằng mọi connection quay lại pool đúng lúc**.

