# Thiết lập DataSource JNDI và quan sát cạn connection pool trên Tomcat

Ứng dụng web Java thường cần kết nối đến database trong khi xử lý request. Nếu mỗi request tự tạo kết nối mới, chi phí mở kết nối, xác thực và đóng kết nối sẽ tăng nhanh khi tải cao. Connection pool giữ một nhóm kết nối có thể tái sử dụng; ứng dụng mượn một kết nối khi cần và trả nó về pool bằng cách đóng đối tượng Connection. Apache Tomcat có thể quản lý pool này và công bố nó qua JNDI để ứng dụng tra cứu dưới tên ổn định.

Bài thực hành này thiết lập một DataSource JNDI bằng Tomcat JDBC Connection Pool, sử dụng nó từ ứng dụng Servlet, bật số liệu JMX và tái hiện tình trạng cạn pool trong môi trường thử nghiệm. Qua đó, bạn sẽ phân biệt được pool hết kết nối với database ngừng hoạt động, connection bị rò rỉ hoặc query chạy quá lâu. Các cấu hình dưới đây dùng Tomcat JDBC pool được đóng gói cùng Tomcat; thuộc tính của pool khác như Commons DBCP2 có tên và ý nghĩa khác nhau.

## Mục tiêu

Sau bài thực hành, bạn có thể:

- Khai báo DataSource trong Context của Tomcat và tra cứu qua tên JNDI.
- Đặt JDBC driver đúng classloader để Tomcat khởi tạo DataSource.
- Cấu hình giới hạn kết nối, thời gian chờ, kiểm tra kết nối và chính sách idle.
- Dùng try-with-resources để trả connection về pool đúng lúc.
- Theo dõi active, idle, wait count và các chỉ số pool qua JMX.
- Tái hiện pool exhaustion trong môi trường thử nghiệm và tìm nguyên nhân từ số liệu.
- Chọn kích thước pool dựa trên giới hạn database và số instance ứng dụng.

## 1. Hiểu DataSource JNDI và connection pool

DataSource là abstraction chuẩn của JDBC để ứng dụng lấy kết nối. Khi DataSource được quản lý bởi Tomcat, container khởi tạo pool, giữ cấu hình kết nối và đăng ký tài nguyên dưới một tên JNDI. Ứng dụng tra cứu tài nguyên qua môi trường riêng của web application, thường dùng tên đầy đủ:

~~~text
java:comp/env/jdbc/AppDB
~~~

Luồng hoạt động:

~~~mermaid
flowchart TD
    A[Servlet / Service] --> B[JNDI lookup]
    B --> C[DataSource]
    C --> D[Tomcat JDBC Pool]
    D --> E{Có connection idle?}
    E -->|Có| F[Mượn connection]
    E -->|Không, chưa đạt giới hạn| G[Tạo connection mới]
    E -->|Đã đạt maxActive| H[Chờ tối đa maxWait]
    G --> F
    H -->|Có connection được trả| F
    H -->|Hết thời gian chờ| I[SQLException]
    F --> J[Thực hiện SQL]
    J --> K[close Connection]
    K --> L[Connection trở về pool]
    L --> D
~~~

Khi gọi close() trên connection do pool cấp, ứng dụng thường chỉ trả connection về pool. Tomcat có thể tái sử dụng kết nối đó cho request khác. Vì vậy, đóng connection vẫn là việc bắt buộc; bỏ qua close() sẽ khiến pool nghĩ rằng connection vẫn đang được ứng dụng mượn.

### 1.1. Các thành phần tham gia

- **JNDI name:** tên ứng dụng dùng để tra cứu tài nguyên, ví dụ jdbc/AppDB.
- **DataSource:** đối tượng JDBC cung cấp phương thức getConnection().
- **Connection pool:** quản lý các kết nối vật lý đến database, cấp phát và thu hồi kết nối logic.
- **JDBC driver:** thư viện triển khai giao thức của database, ví dụ PostgreSQL hoặc MySQL driver.
- **Tomcat Context:** phạm vi web application nơi khai báo tài nguyên JNDI.
- **JMX:** giao diện quản trị để quan sát số liệu pool và trạng thái runtime.

JNDI không tự tạo ra pool. Nó là cơ chế đặt tên và tra cứu tài nguyên; pool thực tế được tạo bởi factory được khai báo trong Resource.

## 2. Chuẩn bị môi trường thực hành

Bạn cần:

- Một Tomcat instance đang chạy và một ứng dụng web có thể deploy.
- JDK tương thích với phiên bản Tomcat.
- Database thử nghiệm, ví dụ PostgreSQL hoặc MySQL.
- JDBC driver tương ứng với database.
- Công cụ kiểm tra HTTP như curl và công cụ quan sát JMX như JConsole hoặc VisualVM có hỗ trợ JMX.

Trong bài này, ví dụ dùng PostgreSQL với database appdb, user app_user và context path /orders. Hãy thay URL, tên database, user và driver theo môi trường của bạn.

### 2.1. Đặt JDBC driver ở đúng vị trí

DataSource do Tomcat quản lý được khởi tạo bởi classloader của container. Vì vậy, JDBC driver phải nằm trong vùng thư viện mà Tomcat nhìn thấy, thường là:

~~~text
CATALINA_BASE/lib/
~~~

hoặc:

~~~text
CATALINA_HOME/lib/
~~~

Ví dụ với PostgreSQL, file driver có thể là postgresql-42.x.x.jar. Với MySQL Connector/J, tên driver class thường là com.mysql.cj.jdbc.Driver. Không chỉ đặt driver trong WEB-INF/lib của WAR rồi mong Tomcat JDBC pool tự tìm thấy nó: Webapp ClassLoader là classloader con, trong khi factory của pool được khởi tạo ở phía container. Sau khi thêm hoặc thay driver ở thư mục lib, khởi động lại Tomcat để classloader nạp lại thư viện.

Chọn phiên bản driver tương thích với JDK và database server. Không đưa nhiều phiên bản driver khác nhau vào thư mục lib cùng lúc; việc đó có thể khiến classloader nạp phiên bản ngoài dự kiến.

### 2.2. Xác định đúng CATALINA_BASE

Một máy có thể chạy nhiều Tomcat instance dùng chung CATALINA_HOME nhưng có CATALINA_BASE riêng. Context descriptor, thư mục lib, log và cấu hình của instance thường nằm dưới CATALINA_BASE. Trước khi sửa file, xác nhận service đang chạy instance nào và đọc log khởi động của đúng instance đó.

## 3. Khai báo DataSource JNDI

Có thể khai báo Resource trong Context descriptor riêng cho ứng dụng. Với context path /orders, tạo file:

~~~text
CATALINA_BASE/conf/Catalina/localhost/orders.xml
~~~

Ví dụ cấu hình dùng Tomcat JDBC Connection Pool:

~~~xml
<Context>
    <Resource
        name="jdbc/AppDB"
        auth="Container"
        type="javax.sql.DataSource"
        factory="org.apache.tomcat.jdbc.pool.DataSourceFactory"
        driverClassName="org.postgresql.Driver"
        url="jdbc:postgresql://127.0.0.1:5432/appdb"
        username="app_user"
        password="change-me"
        initialSize="2"
        maxActive="20"
        maxIdle="10"
        minIdle="2"
        maxWait="5000"
        testOnBorrow="true"
        validationQuery="SELECT 1"
        validationQueryTimeout="3"
        testWhileIdle="true"
        timeBetweenEvictionRunsMillis="30000"
        minEvictableIdleTimeMillis="60000"
        jmxEnabled="true" />
</Context>
~~~

Các thuộc tính quan trọng:

| Thuộc tính | Ý nghĩa | Giá trị minh họa |
|---|---|---:|
| name | Tên resource trong môi trường JNDI của ứng dụng. | jdbc/AppDB |
| auth | Thành phần quản lý xác thực tài nguyên. | Container |
| type | Kiểu tài nguyên công bố cho ứng dụng. | javax.sql.DataSource |
| factory | Factory tạo DataSource. | Tomcat JDBC DataSourceFactory |
| driverClassName | Tên lớp JDBC driver. | org.postgresql.Driver |
| url | JDBC URL kết nối database. | jdbc:postgresql://... |
| initialSize | Số connection tạo khi pool khởi tạo. | 2 |
| maxActive | Số connection tối đa được cấp đồng thời. | 20 |
| maxIdle | Số connection idle tối đa được giữ lại. | 10 |
| minIdle | Số connection idle tối thiểu pool cố gắng duy trì. | 2 |
| maxWait | Thời gian chờ mượn connection, tính bằng mili giây. | 5000 |
| testOnBorrow | Kiểm tra connection khi cấp cho ứng dụng. | true |
| validationQuery | Câu SQL kiểm tra connection. | SELECT 1 |
| validationQueryTimeout | Timeout của câu lệnh kiểm tra, tính bằng giây. | 3 |
| testWhileIdle | Kiểm tra connection idle trong chu kỳ bảo trì. | true |
| timeBetweenEvictionRunsMillis | Khoảng thời gian giữa các lần chạy tác vụ kiểm tra idle. | 30000 |
| minEvictableIdleTimeMillis | Thời gian idle tối thiểu trước khi connection đủ điều kiện bị loại bỏ. | 60000 |
| jmxEnabled | Bật đăng ký số liệu pool qua JMX. | true |

Đây là cấu hình khởi đầu để thực hành, không phải con số tối ưu cho mọi hệ thống. maxActive=20 có nghĩa một instance có thể giữ tối đa 20 connection đồng thời; nếu có nhiều instance, tổng số connection có thể lớn hơn nhiều. Hãy tính tổng tải lên database trước khi áp dụng giá trị production.

### 3.1. Bảo vệ thông tin xác thực

Giá trị password trong ví dụ chỉ là placeholder. Không commit mật khẩu thật vào repository, WAR hoặc file cấu hình được chia sẻ. Trong môi trường thật, cấp secret qua cơ chế quản lý cấu hình an toàn của nền tảng, giới hạn quyền đọc Context descriptor và log, luân chuyển credential định kỳ, và dùng tài khoản database có quyền tối thiểu cần thiết.

Không ghi JDBC URL có thông tin nhạy cảm, username/password hoặc chuỗi kết nối đầy đủ vào log. Khi báo lỗi, ghi tên resource và mã lỗi đã được làm sạch để hỗ trợ điều tra.

### 3.2. Khai báo resource-ref trong web.xml

Trong WEB-INF/web.xml của ứng dụng, khai báo tài nguyên mà ứng dụng cần:

~~~xml
<resource-ref>
    <description>Database connection pool for the orders application</description>
    <res-ref-name>jdbc/AppDB</res-ref-name>
    <res-type>javax.sql.DataSource</res-type>
    <res-auth>Container</res-auth>
</resource-ref>
~~~

res-ref-name là tên tương đối trong môi trường component. Tomcat liên kết tên này với Resource đã khai báo trong Context. Ứng dụng tra cứu bằng java:comp/env/jdbc/AppDB. Kiểu javax.sql.DataSource vẫn thuộc Java SE và được dùng cả khi ứng dụng chạy trên Tomcat dùng Jakarta Servlet API.

Nếu ứng dụng dùng annotation, có thể inject tài nguyên bằng @Resource theo tên JNDI. Dù dùng injection hay InitialContext, hãy bảo đảm tên trong ứng dụng khớp với res-ref-name và Resource trong Context.

### 3.3. Tài nguyên dùng chung qua GlobalNamingResources

Khi nhiều ứng dụng thực sự cần dùng chung một DataSource, có thể khai báo Resource trong GlobalNamingResources của server.xml rồi liên kết vào từng Context bằng ResourceLink. Cách này tạo phạm vi chia sẻ ở cấp container và cần kiểm soát quyền truy cập, vòng đời và tải tổng hợp của các ứng dụng.

Ví dụ rút gọn:

~~~xml
<Server>
    <GlobalNamingResources>
        <Resource
            name="shared/AppDB"
            auth="Container"
            type="javax.sql.DataSource"
            factory="org.apache.tomcat.jdbc.pool.DataSourceFactory"
            driverClassName="org.postgresql.Driver"
            url="jdbc:postgresql://127.0.0.1:5432/appdb"
            username="app_user"
            password="change-me"
            maxActive="30"
            maxWait="5000" />
    </GlobalNamingResources>
</Server>
~~~

Trong Context của ứng dụng:

~~~xml
<Context>
    <ResourceLink
        name="jdbc/AppDB"
        global="shared/AppDB"
        type="javax.sql.DataSource" />
</Context>
~~~

Đây là hai phần cấu hình minh họa, cần đặt đúng vị trí trong cấu trúc server.xml và Context descriptor thực tế. Chỉ dùng GlobalNamingResources khi có yêu cầu chia sẻ rõ ràng; nếu mỗi WAR có nhu cầu phiên bản hoặc thông số kết nối khác nhau, DataSource riêng theo Context thường dễ quản lý hơn.

## 4. Tra cứu và sử dụng DataSource trong Java

Ứng dụng không nên tự tạo pool hoặc tự đọc credential khi Tomcat đã quản lý DataSource. Hãy tra cứu tài nguyên JNDI và lấy connection khi bắt đầu thao tác database.

Ví dụ một lớp tiện ích tra cứu DataSource:

~~~java
import javax.naming.InitialContext;
import javax.naming.NamingException;
import javax.sql.DataSource;

public final class DataSources {
    private DataSources() {
    }

    public static DataSource orders() {
        try {
            InitialContext context = new InitialContext();
            try {
                return (DataSource) context.lookup("java:comp/env/jdbc/AppDB");
            } finally {
                context.close();
            }
        } catch (NamingException ex) {
            throw new IllegalStateException(
                    "Cannot find JNDI DataSource jdbc/AppDB", ex);
        }
    }
}
~~~

Đối tượng DataSource có thể được lưu ở phạm vi ứng dụng sau khi tra cứu thành công. Không đóng DataSource sau mỗi request; pool thuộc vòng đời của Tomcat Context.

Ví dụ truy vấn dùng try-with-resources:

~~~java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

public final class OrderRepository {
    private final DataSource dataSource;

    public OrderRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public String findStatus(long orderId) throws SQLException {
        String sql = "SELECT status FROM orders WHERE id = ?";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setLong(1, orderId);

            try (ResultSet resultSet = statement.executeQuery()) {
                if (!resultSet.next()) {
                    return null;
                }
                return resultSet.getString("status");
            }
        }
    }
}
~~~

Khi khối try kết thúc, ResultSet, PreparedStatement và Connection được đóng theo thứ tự ngược. Với Connection do pool cấp, close() trả kết nối về pool để tái sử dụng. Không giữ Connection trong field static, session HTTP hoặc object sống lâu qua nhiều request.

### 4.1. Quản lý transaction

Với transaction gồm nhiều câu SQL, đặt ranh giới transaction ngắn và rõ ràng:

~~~java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);
    try {
        updateOrder(connection, orderId);
        insertAuditRecord(connection, orderId);
        connection.commit();
    } catch (SQLException ex) {
        try {
            connection.rollback();
        } catch (SQLException rollbackError) {
            ex.addSuppressed(rollbackError);
        }
        throw ex;
    }
}
~~~

Không gọi API ngoài, gửi email hoặc chờ người dùng trong lúc đang giữ transaction và connection nếu không cần thiết. Thời gian giữ connection càng dài thì số connection đồng thời cần thiết càng lớn. Nếu transaction bị treo hoặc chờ lock, pool có thể cạn dù số request không tăng.

### 4.2. Đóng connection trong mọi nhánh

Các lỗi thường gặp:

- Chỉ đóng connection ở nhánh thành công, còn nhánh exception bị bỏ quên.
- Trả connection về pool trước khi đọc xong ResultSet.
- Lưu Connection trong biến dùng chung giữa nhiều thread.
- Mượn connection rồi gọi dịch vụ ngoài trong thời gian dài.
- Mở transaction nhưng không commit hoặc rollback khi lỗi.

Ưu tiên try-with-resources. Nếu dùng finally thủ công, phải bảo đảm close được gọi trong mọi đường đi và xử lý lỗi close phù hợp. Không gọi close() trên DataSource do Tomcat quản lý trong từng request.

## 5. Cấu hình và hiểu giới hạn pool

Tomcat JDBC pool cung cấp các tham số để giới hạn tài nguyên và kiểm soát thời gian chờ.

### 5.1. Phân biệt các tham số

- **maxActive:** số connection tối đa có thể đang được ứng dụng mượn cùng lúc. Đây là giới hạn quan trọng nhất để kiểm soát tải lên database.
- **maxIdle:** số connection nhàn rỗi tối đa được giữ lại. Khi số idle vượt mức này, pool có thể đóng bớt kết nối.
- **minIdle:** số connection nhàn rỗi tối thiểu pool cố gắng duy trì.
- **initialSize:** số connection tạo khi pool khởi tạo.
- **maxWait:** thời gian tối đa chờ connection trước khi báo lỗi, tính bằng mili giây.
- **validationQuery:** SQL dùng kiểm tra kết nối có còn hoạt động không.
- **testOnBorrow:** kiểm tra connection trước khi cấp cho ứng dụng.
- **testWhileIdle:** kiểm tra connection nhàn rỗi trong tác vụ bảo trì.
- **removeAbandoned:** tùy chọn thu hồi connection bị mượn quá lâu theo ngưỡng cấu hình.

Nếu maxWait quá lớn, request có thể bị treo lâu và chiếm worker thread trong khi chờ connection. Nếu maxWait quá nhỏ, request có thể thất bại sớm khi hệ thống chỉ có một đợt tải ngắn. Chọn timeout dựa trên latency mục tiêu và timeout của các tầng khác; không dùng thời gian chờ vô hạn.

### 5.2. Tính maxActive từ giới hạn database

Không chọn maxActive chỉ dựa trên số thread của Tomcat. Tổng connection từ mọi nguồn phải nằm trong giới hạn database:

~~~text
Tổng connection tối đa
  = số instance Tomcat × maxActive mỗi instance
  + connection từ worker/batch
  + connection từ dịch vụ khác
  + connection dành cho quản trị và giám sát
~~~

Ví dụ có 3 instance Tomcat, mỗi instance maxActive=20 thì riêng ứng dụng web có thể mở tối đa 60 connection. Nếu database cho phép 100 connection, còn phải trừ phần dành cho batch, ứng dụng khác, migration và quản trị. Con số còn lại mới là ngân sách có thể phân bổ cho pool này.

Nhiều connection hơn không đồng nghĩa throughput cao hơn. Database có thể chậm lại khi có quá nhiều query chạy đồng thời do tranh chấp CPU, I/O, lock hoặc buffer. Hãy đo thời gian query và tải database trước khi tăng maxActive.

### 5.3. Chọn chiến lược validation

testOnBorrow kiểm tra connection ngay trước khi ứng dụng dùng. Cách này phát hiện connection chết sớm nhưng thêm một lượt kiểm tra vào đường cấp phát. testWhileIdle giúp loại bỏ connection lỗi trong chu kỳ bảo trì. validationQuery phải phù hợp với database và driver.

Không bật mọi phép kiểm tra với tần suất cao mà không đo chi phí. Đối với database hỗ trợ JDBC isValid() và driver tương thích, có thể cân nhắc cấu hình validation phù hợp với pool. Nếu dùng validationQuery, đặt validationQueryTimeout để câu kiểm tra không chờ quá lâu.

### 5.4. Thu hồi connection bị bỏ quên

Tomcat JDBC pool có thể phát hiện connection bị mượn vượt thời gian qua removeAbandoned và removeAbandonedTimeout. logAbandoned có thể ghi stack trace nơi connection được mượn để hỗ trợ tìm code không đóng connection.

Ví dụ các thuộc tính chỉ nên bật tạm trong môi trường điều tra:

~~~xml
removeAbandoned="true"
removeAbandonedTimeout="120"
logAbandoned="true"
~~~

Chỉ bật cơ chế thu hồi sau khi hiểu thời gian giữ connection hợp lệ của ứng dụng. Một transaction hoặc báo cáo chạy lâu có thể bị coi nhầm là abandoned nếu timeout đặt quá ngắn. logAbandoned tạo thêm chi phí ghi log; chỉ bật trong giai đoạn chẩn đoán hoặc theo chính sách vận hành đã đánh giá. Không dùng removeAbandoned như biện pháp thay thế việc đóng connection đúng cách.

## 6. Quan sát connection pool bằng JMX

Khi bật jmxEnabled=true, Tomcat JDBC pool có thể đăng ký MBean để công cụ JMX quan sát trạng thái. Kết nối JConsole hoặc VisualVM đến đúng tiến trình Tomcat, tìm MBean của pool và kiểm tra các thuộc tính/counter mà phiên bản pool đang cung cấp. Tên ObjectName và danh sách thuộc tính có thể thay đổi theo phiên bản, tên resource và cách khởi tạo pool; hãy khám phá MBean thực tế thay vì hard-code tên từ một máy khác.

Các chỉ số cần theo dõi:

| Chỉ số | Ý nghĩa | Dấu hiệu cần chú ý |
|---|---|---|
| Active | Số connection đang được ứng dụng mượn. | Tăng liên tục và chạm maxActive. |
| Idle | Số connection sẵn sàng cho lần mượn tiếp theo. | Bằng 0 trong khi request tiếp tục cần connection. |
| Size | Tổng số connection hiện có trong pool. | Thường tiến đến maxActive trong đợt tải cao. |
| WaitCount | Số lần hoặc số lượt chờ connection theo cách pool báo cáo. | Tăng nhanh khi pool không cấp connection kịp. |
| BorrowedCount | Số lượt connection đã được mượn. | Đối chiếu với ReturnedCount để tìm xu hướng mất cân bằng. |
| ReturnedCount | Số lượt connection đã được trả. | Tăng chậm bất thường so với BorrowedCount có thể gợi ý leak hoặc request còn giữ connection. |
| Abandon count / thông tin abandoned | Connection bị phát hiện hoặc thu hồi theo chính sách pool. | Tăng đột ngột cần kiểm tra code giữ connection. |

Tên counter và ngữ nghĩa chính xác phụ thuộc bản Tomcat JDBC pool. Khi xây dashboard, đọc mô tả MBean và xác minh đơn vị đo. Phân biệt gauge hiện tại như Active/Idle với counter tích lũy như BorrowedCount/ReturnedCount.

### 6.1. Bảo vệ JMX

Không mở cổng JMX không xác thực ra Internet hoặc mạng người dùng. JMX có thể cung cấp quyền đọc trạng thái và, tùy cấu hình, quyền thay đổi hành vi runtime. Giới hạn truy cập theo mạng quản trị, bật xác thực và TLS khi dùng remote JMX, cấp quyền tối thiểu và ghi nhận hoạt động quản trị. Nếu dùng JConsole cục bộ trên máy chạy Tomcat, ưu tiên kết nối local trong môi trường được kiểm soát.

### 6.2. Kết hợp số liệu pool với log và metric ứng dụng

JMX cho biết trạng thái pool, còn log và metric request cho biết người dùng đang chịu ảnh hưởng thế nào. Kết hợp:

- Tỷ lệ HTTP 500 và 503.
- Thời gian chờ lấy connection.
- Thời gian thực thi query và thời gian giữ connection.
- Số request đồng thời, số thread đang bận và queue của executor.
- Active/Idle/WaitCount của pool.
- CPU, memory, database connection count, lock wait và query latency.

Nếu Active chạm maxActive, Idle bằng 0 và WaitCount tăng cùng lúc latency request tăng, có bằng chứng mạnh rằng pool đang là điểm nghẽn. Nếu Active thấp nhưng database vẫn timeout, điều tra network, database, DNS, TLS hoặc lỗi driver trước khi tăng pool.

## 7. Tái hiện tình trạng cạn connection pool

Thực hành trong môi trường local hoặc staging với database thử nghiệm. Không chạy thử tải có chủ đích trên production vì có thể làm cạn connection của ứng dụng khác dùng chung database.

### Bước 1: Giới hạn pool nhỏ

Đặt tạm:

~~~xml
initialSize="1"
maxActive="3"
maxIdle="2"
minIdle="1"
maxWait="2000"
jmxEnabled="true"
~~~

Giữ các thuộc tính driver, URL và validationQuery như phần cấu hình trước. Khởi động hoặc redeploy Context để Tomcat tạo pool mới.

### Bước 2: Tạo endpoint thử nghiệm giữ connection

Trong ứng dụng demo, tạo một endpoint chỉ bật ở profile thử nghiệm. Endpoint mượn connection, thực hiện query đơn giản rồi giữ connection trong vài giây để mô phỏng thao tác chậm:

~~~java
try (Connection connection = dataSource.getConnection()) {
    try (PreparedStatement statement =
            connection.prepareStatement("SELECT 1")) {
        statement.execute();
    }

    // Chỉ dùng trong lab để mô phỏng thời gian giữ connection dài.
    Thread.sleep(5000);
}
~~~

Đoạn mã này là phần thân minh họa; endpoint hoàn chỉnh cần xử lý InterruptedException, giới hạn thời gian và xác thực quyền truy cập. Không đưa sleep vào code nghiệp vụ production. Mục tiêu của bài tập là giữ một số connection có kiểm soát để quan sát cơ chế chờ.

### Bước 3: Gửi nhiều request đồng thời

Mở nhiều request đồng thời đến endpoint thử nghiệm, ví dụ bằng công cụ load test như JMeter, k6 hoặc hey. Với maxActive=3, nếu có nhiều hơn ba request cùng giữ connection, các request tiếp theo sẽ phải chờ connection được trả về. Nếu thời gian chờ vượt maxWait, pool phát sinh lỗi cấp phát connection.

Không tăng số request đến mức làm quá tải máy chạy Tomcat hoặc database. Dừng bài test ngay khi đã quan sát được Active, Idle và WaitCount theo mục tiêu.

### Bước 4: Quan sát JMX

Trong lúc tải chạy, mở MBean của pool và ghi lại:

1. Active có tăng đến 3 hay không.
2. Idle có giảm về 0 hay không.
3. WaitCount có tăng khi request thứ tư trở đi đến hay không.
4. Sau khoảng 5 giây, connection có được trả về và request đang chờ có tiếp tục không.
5. Nếu maxWait=2000 ms, request chờ quá 2 giây có nhận SQLException hay không.

Sau khi dừng tải, Active phải trở về 0 và Idle có thể tăng lại theo cấu hình minIdle/maxIdle. Nếu Active vẫn không giảm, kiểm tra endpoint có nhánh không đóng connection, thread còn chạy hay transaction chưa kết thúc.

### Bước 5: Khôi phục cấu hình

Gỡ endpoint thử nghiệm hoặc giới hạn quyền truy cập của nó, trả pool về giá trị phù hợp với tải thật, redeploy và xác nhận các metric trở lại trạng thái bình thường. Không để maxActive nhỏ của bài lab tồn tại trong môi trường dùng chung.

## 8. Phân biệt pool exhaustion với các lỗi gần giống

| Quan sát | Pool exhaustion | Database/network lỗi | Connection leak |
|---|---|---|---|
| Active | Thường bằng maxActive | Có thể thấp hoặc tăng tùy tải | Tăng dần và khó giảm |
| Idle | Thường bằng 0 khi có hàng chờ | Có thể vẫn có connection nhưng chúng không dùng được | Thường giảm dần về 0 |
| WaitCount | Tăng khi request phải chờ | Có thể không tăng nếu lỗi xảy ra sau khi đã mượn connection | Tăng khi leak làm pool cạn |
| Lỗi điển hình | Timeout chờ lấy connection từ pool | Connect timeout, socket timeout, validation failure hoặc SQL exception | Pool timeout sau thời gian hoạt động, có thể kèm log abandoned |
| Hướng điều tra | Thời gian giữ connection, maxActive và concurrency | DB health, DNS, route, firewall, TLS, driver và validation | Tìm code mượn nhưng không trả connection |

Các dấu hiệu này là hướng khoanh vùng, không phải kết luận tuyệt đối. Database chậm có thể làm connection được giữ lâu, từ đó dẫn đến pool exhaustion. Một pool exhaustion có thể là hậu quả của query chậm hoặc leak; hãy kiểm tra cả nguyên nhân ban đầu và điểm nghẽn trực tiếp.

### 8.1. Active luôn cao nhưng không có abandoned log

Connection có thể được đóng đúng cách nhưng giữ quá lâu trong transaction, query hoặc lời gọi bên ngoài. Đo thời gian từ getConnection() đến close(), xem query đang chạy và transaction đang chờ lock. Không dựa vào abandoned timeout để phát hiện mọi trường hợp giữ connection lâu.

### 8.2. BorrowedCount tăng nhanh hơn ReturnedCount

Counter tích lũy có thể cho thấy số lượt mượn và trả khác nhau trong một khoảng thời gian. Lấy delta theo cùng một cửa sổ đo và so sánh với số request đang hoạt động. Một độ lệch tạm thời là bình thường khi request còn chạy; độ lệch tăng liên tục sau khi tải đã kết thúc gợi ý connection chưa được trả về hoặc metric có semantics khác cần xác minh.

### 8.3. Active thấp nhưng request vẫn chờ lâu

Nếu pool không bận, tìm thời gian chậm ở bước khác: DNS, tạo connection vật lý, TLS handshake, database authentication, query, lock hoặc dịch vụ ngoài. Đo riêng thời gian lấy connection và thời gian thực thi SQL để biết request chậm trước hay sau khi nhận connection.

## 9. Khắc phục và tối ưu khi pool cạn

Thứ tự xử lý nên dựa trên bằng chứng:

1. Sửa mọi nhánh không đóng connection và bảo đảm transaction luôn commit hoặc rollback.
2. Rút ngắn thời gian giữ connection; không gọi API ngoài trong transaction nếu không cần.
3. Tối ưu query, index, lock và transaction isolation dựa trên kế hoạch thực thi và metric database.
4. Kiểm tra database còn khả năng nhận connection và network có ổn định không.
5. Đặt maxWait hữu hạn để request không chờ vô hạn, đồng thời căn chỉnh với timeout của proxy và client.
6. Tính lại maxActive tổng thể cho tất cả instance và ứng dụng trước khi tăng giới hạn.
7. Điều chỉnh minIdle/maxIdle để cân bằng thời gian tạo kết nối và tài nguyên database.
8. Bổ sung cảnh báo khi Active gần maxActive kéo dài, Idle về 0 và WaitCount tăng.

Không tăng maxActive chỉ để làm biến mất lỗi timeout. Nếu database đã bão hòa, tăng pool có thể làm query chậm hơn và khiến nhiều request cùng thất bại. Khi database tạm thời không sẵn sàng, có thể ánh xạ lỗi dependency sang HTTP 503 theo hợp đồng ứng dụng và áp dụng retry có giới hạn ở client phù hợp.

## 10. Checklist hoàn thành bài thực hành

- [ ] JDBC driver nằm trong thư mục lib mà Tomcat instance nhìn thấy và tương thích với JDK/database.
- [ ] Resource được khai báo đúng Context và tên JNDI.
- [ ] web.xml có resource-ref phù hợp với tên resource.
- [ ] Ứng dụng lookup được java:comp/env/jdbc/AppDB.
- [ ] Connection, Statement và ResultSet được đóng trong mọi nhánh.
- [ ] maxActive, maxWait, maxIdle và minIdle được đặt theo ngân sách database.
- [ ] Validation query và timeout phù hợp với database/driver.
- [ ] JMX được bật và truy cập trong mạng quản trị được kiểm soát.
- [ ] Đã quan sát Active, Idle và WaitCount trong một bài load test có giới hạn.
- [ ] Đã tái hiện pool exhaustion ở môi trường thử nghiệm và giải thích được nguyên nhân.
- [ ] Đã khôi phục cấu hình sau lab và xác nhận pool trở lại trạng thái bình thường.
- [ ] Credential không bị commit vào repository, WAR hoặc log.

## 11. Nguyên tắc vận hành lâu dài

DataSource JNDI tách cấu hình kết nối khỏi code ứng dụng và cho phép Tomcat quản lý vòng đời pool. Hiệu quả của pool phụ thuộc vào cách ứng dụng mượn/trả connection, thời gian transaction, chất lượng query và khả năng chịu tải của database. Một pool lớn không thể bù cho query chậm hoặc connection leak.

Khi pool cạn, hãy đọc đồng thời Active, Idle, WaitCount, thời gian lấy connection, thời gian giữ connection và metric database. Dựa trên các số liệu đó để xác định connection bị giữ lâu, query chậm, database không phản hồi hay giới hạn pool chưa phù hợp. Sau khi khắc phục, chạy lại bài test có kiểm soát và xác nhận request, log, JMX cùng database đều trở về trạng thái ổn định.
