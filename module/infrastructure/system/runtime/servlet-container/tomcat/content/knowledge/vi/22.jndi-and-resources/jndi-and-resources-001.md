# JNDI và không gian tên java:comp/env

Trong ứng dụng Java web chạy trên Apache Tomcat, một Servlet thường cần truy cập DataSource, giá trị cấu hình, dịch vụ mail hoặc một đối tượng do container quản lý. Nếu mã nguồn tự tạo kết nối database và nhúng địa chỉ, tài khoản, mật khẩu vào từng lớp, mỗi lần đổi môi trường sẽ phải sửa code hoặc artifact. **Java Naming and Directory Interface (JNDI)** cung cấp API tra cứu đối tượng theo tên, còn **java:comp/env** là không gian tên môi trường thành phần (component environment naming context, thường gọi tắt là **ENC**) mà Tomcat triển khai cho từng web application.

Ví dụ: trong mã ứng dụng, một Servlet chỉ biết tên logic **java:comp/env/jdbc/InventoryDB**. Tomcat chịu trách nhiệm gắn tên này với một DataSource đã cấu hình cho Context. Môi trường development có thể trỏ tới database thử nghiệm, staging tới staging database và production tới database production, trong khi mã gọi JNDI lookup giữ nguyên.

JNDI là **cơ chế đặt tên và tra cứu đối tượng**, không đồng nghĩa với database, JDBC connection pool, hệ thống secrets, directory server LDAP hay giao thức truy cập từ xa. Cấu hình đúng đòi hỏi phân biệt tên logic, phạm vi của Context, nơi resource được khai báo, nhà cung cấp đối tượng và vòng đời resource.

Bài thuộc chương **JNDI và tài nguyên** của module **RUNTIME_SERVLET_CONTAINER_TOMCAT**, đào sâu kiến trúc và vận hành Apache Tomcat như Servlet container cho ứng dụng web Java: Connector, vòng đời Servlet, classloader, triển khai WAR, session, JNDI, cấu hình TLS, logging, giám sát, hiệu năng và xử lý sự cố production. Mục tiêu ở đây là đọc đúng tên **java:comp/env**, tạo và tra cứu tài nguyên, giải thích được các lỗi NameNotFoundException/driver/pool và áp dụng chính sách cấu hình an toàn trên nhiều môi trường.

## 1. JNDI giải quyết bài toán gì?

Giả sử một ứng dụng Inventory cần PostgreSQL:

~~~java
// Cách ghép cứng vào code chỉ để minh họa thiết kế không nên dùng.
String url = "jdbc:postgresql://db-prod.internal:5432/inventory";
String user = "inventory_user";
String password = "HARDCODED_PASSWORD_NOT_ALLOWED";
~~~

Cách này khiến code biết các thông tin hạ tầng và tạo nguy cơ lộ credential. Chuyển sang JNDI:

~~~java
import javax.naming.InitialContext;
import javax.sql.DataSource;

DataSource dataSource = (DataSource) new InitialContext()
        .lookup("java:comp/env/jdbc/InventoryDB");
~~~

Ứng dụng chỉ biết một **tên hợp đồng**. Quản trị Tomcat cấu hình cụ thể DataSource cho Context, bao gồm driver, URL, giới hạn pool và danh tính database. Một codebase có thể triển khai sang nhiều môi trường mà không thay tên lookup.

### 1.1. Những lợi ích thực tế

- **Tách deployment khỏi code:** thông tin backend thay đổi theo môi trường, code dùng tên logic ổn định.
- **Quản lý vòng đời:** container hoặc resource factory có thể tạo và đóng đối tượng theo vòng đời Context, tùy loại resource.
- **Tái sử dụng cấu hình:** nhiều Servlet trong cùng Context có thể tra cứu cùng một DataSource đã được quản lý.
- **Kiểm soát tài nguyên:** cấu hình pool size, validation và timeout ở lớp phụ trách tài nguyên.
- **Phạm vi tên:** hai WAR có thể dùng cùng tên logic nhưng gắn đến những tài nguyên khác nhau.
- **Kiểm toán:** có thể xác minh sự tồn tại của tên và cấu hình gắn kết khi ứng dụng khởi động.

Những lợi ích này không tự có chỉ vì gọi InitialContext. Nếu ứng dụng lookup sai tên, để lộ secret trong XML, đóng DataSource dùng chung hoặc không giới hạn kết nối, hệ thống vẫn có thể lỗi và mất an toàn.

## 2. Hiểu java:comp/env như một tên có phạm vi

JNDI API cho phép lookup theo chuỗi tên. Với Tomcat, tên bắt đầu bằng **java:comp/env/** tham chiếu đến môi trường JNDI thuộc web application hiện tại.

~~~text
java:comp/env/
├── jdbc/
│   └── InventoryDB            -> javax.sql.DataSource
├── config/
│   ├── maxItems               -> java.lang.Integer
│   └── featureEnabled         -> java.lang.Boolean
└── mail/
    └── Notifications          -> Mail Session, nếu được cấu hình
~~~

Ví dụ này là cấu trúc **logic**, không phải các thư mục vật lý được tạo trên ổ đĩa. Tên JNDI có dấu gạch chéo để biểu diễn các subcontext nhưng không tương đương đường dẫn file.

### 2.1. Ý nghĩa các phần tên

| Thành phần | Ý nghĩa |
|---|---|
| java: | Namespace được quy ước cho môi trường Java EE/Jakarta EE |
| comp | Phạm vi component trong quy ước đặt tên |
| env | Environment naming context dành cho tài nguyên/cấu hình của component |
| jdbc/InventoryDB | Tên logic do ứng dụng và người triển khai thống nhất |

Đối với web application trên Tomcat, ENC thường được tổ chức ở phạm vi **Context/webapp**. Hai ứng dụng độc lập cùng lookup java:comp/env/jdbc/InventoryDB có thể nhận hai DataSource khác nhau mà không xung đột, vì lookup gắn với Context/classloader thực thi.

Tomcat **không** phải full Jakarta EE application server cung cấp toàn bộ dịch vụ enterprise. Việc dùng namespace này không có nghĩa có sẵn mọi tính năng như JTA distributed transaction, EJB hoặc JMS broker.

### 2.2. Hai cách lookup tương đương về ý nghĩa

Tra cứu tên đầy đủ:

~~~java
import javax.naming.InitialContext;
import javax.sql.DataSource;

DataSource ds = (DataSource) new InitialContext()
        .lookup("java:comp/env/jdbc/InventoryDB");
~~~

Hoặc lấy environment context trước:

~~~java
import javax.naming.Context;
import javax.naming.InitialContext;
import javax.sql.DataSource;

Context env = (Context) new InitialContext()
        .lookup("java:comp/env");
DataSource ds = (DataSource) env.lookup("jdbc/InventoryDB");
~~~

Đừng nhầm env.lookup("jdbc/InventoryDB") với new InitialContext().lookup("jdbc/InventoryDB"). Tên tương đối được giải từ **Context hiện tại**; nếu bắt đầu từ InitialContext gốc mà không có tiền tố, lookup có thể không tìm đúng ENC.

### 2.3. Các tên thường bị nhầm

| Chuỗi | Cách hiểu |
|---|---|
| java:comp/env/jdbc/InventoryDB | Tên JNDI đầy đủ mà ứng dụng lookup |
| jdbc/InventoryDB | Tên tương đối trong ENC, dùng khi đã lookup java:comp/env |
| jdbc:postgresql://... | JDBC connection URL, **không phải** JNDI name |
| inventory-db.internal | DNS hostname, không phải JNDI name |
| /inventory | HTTP Context path, không phải JNDI namespace |

JNDI lookup không “đăng nhập vào database” ngay từ chuỗi tên. Nó trả về đối tượng đã được factory/Context gắn với tên đó; DataSource.getConnection mới thực hiện thao tác lấy một connection từ pool hoặc tạo connection theo implementation.

## 3. Mô hình JNDI Naming trong Tomcat

Các thành phần cần tách biệt:

~~~mermaid
flowchart TD
    A[Inventory Servlet / Service] --> B[InitialContext lookup]
    B --> C["java:comp/env/jdbc/InventoryDB"]
    C --> D[ENC của Context /inventory]
    D --> E[Resource binding hoặc ResourceLink]
    E --> F[DataSource / ResourceFactory]
    F --> G[(Connection pool)]
    G --> H[(Database)]
~~~

Tomcat cung cấp naming implementation để xây dựng ENC, xử lý khai báo resource và dùng resource factory thích hợp. Các khai báo có thể đến từ web.xml, Context descriptor và server.xml tùy loại và phạm vi.

### 3.1. Ba loại metadata liên quan

| Nguồn khai báo | Ví dụ | Trách nhiệm |
|---|---|---|
| WEB-INF/web.xml | resource-ref, env-entry | Ứng dụng khai báo nhu cầu hoặc hợp đồng tên/kiểu |
| Context XML | Resource, Environment, ResourceLink | Tomcat binding tên tới cấu hình/đối tượng cụ thể cho webapp |
| server.xml/GlobalNamingResources | Resource toàn Server và UserDatabase | Khai báo tài nguyên toàn cục; webapp chỉ dùng thông qua ResourceLink |

Trong một số mô hình, Tomcat có thể tạo binding khi khai báo Resource trong Context mà không cần resource-ref ở web.xml; tuy nhiên, khai báo hợp đồng trong web.xml giúp cấu hình và bộ công cụ biết ứng dụng yêu cầu tài nguyên gì, nhất là khi triển khai giữa container khác nhau.

### 3.2. Resource không tự là JDBC pool

Một mục Resource có type javax.sql.DataSource là cấu hình yêu cầu Tomcat tạo hoặc cấp DataSource thông qua factory thích hợp. JNDI có thể quản lý các kiểu đối tượng khác như mail session hoặc JavaBean do factory cung cấp.

Cần phân biệt:

- **JNDI name:** nơi tìm đối tượng.
- **Resource definition:** loại đối tượng và tham số cấu hình.
- **Object factory:** cơ chế tạo đối tượng.
- **Connection pool:** implementation quản lý JDBC connections.
- **Actual connection:** tài nguyên cụ thể được mượn và phải trả về pool.

## 4. Phần nào nằm trong web.xml?

Đối với DataSource, một khai báo chuẩn của ứng dụng:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<web-app
    xmlns="https://jakarta.ee/xml/ns/jakartaee"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:schemaLocation="
      https://jakarta.ee/xml/ns/jakartaee
      https://jakarta.ee/xml/ns/jakartaee/web-app_6_0.xsd"
    version="6.0">

    <resource-ref>
        <description>Inventory relational database</description>
        <res-ref-name>jdbc/InventoryDB</res-ref-name>
        <res-type>javax.sql.DataSource</res-type>
        <res-auth>Container</res-auth>
        <res-sharing-scope>Shareable</res-sharing-scope>
    </resource-ref>
</web-app>
~~~

Đây là ví dụ tương thích cấu trúc deployment descriptor Jakarta Servlet 6.0/Tomcat 10.1. **javax.sql.DataSource vẫn nằm trong Java SE** và không đổi thành jakarta.sql.DataSource khi ứng dụng chuyển từ Tomcat 9 sang Tomcat 10.

Các trường quan trọng:

| Phần tử | Ý nghĩa |
|---|---|
| res-ref-name | Tên tương đối trong java:comp/env |
| res-type | Class/interface của object cần lookup |
| res-auth | Ai chịu trách nhiệm cấu hình xác thực đối với resource (Container hoặc Application theo hợp đồng spec) |
| res-sharing-scope | Gợi ý/khai báo phạm vi chia sẻ resource reference theo mô hình Jakarta EE |

**res-auth=Container không tự bảo đảm mật khẩu được mã hóa hoặc cho phép container thay mặt user đăng nhập ở mọi nguồn.** Việc cung cấp và bảo vệ credential vẫn phụ thuộc resource factory, cấu hình Tomcat và hạ tầng secrets.

### 4.1. Một hợp đồng và một binding

web.xml định nghĩa: “Ứng dụng cần một DataSource tên jdbc/InventoryDB”. Context XML định nghĩa: “Với bản triển khai cụ thể này, tên jdbc/InventoryDB trỏ đến pool có URL, driver, sizing và credential nào”.

~~~text
WEB-INF/web.xml
    resource-ref name="jdbc/InventoryDB"
              type="javax.sql.DataSource"
          |
          v
Context /inventory
    Resource name="jdbc/InventoryDB"
             url="jdbc:postgresql://db.internal:5432/inventory"
             ...
          |
          v
Application lookup java:comp/env/jdbc/InventoryDB
~~~

Tên phải nhất quán **cả chữ hoa/chữ thường và dấu gạch chéo**. Nếu web.xml khai báo jdbc/InventoryDB nhưng code lookup java:comp/env/jdbc/inventorydb, một số naming implementation sẽ không coi đó là cùng tên.

## 5. Resource trong Context XML

Một mẫu DataSource tại descriptor riêng của Context:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<Context>
    <Resource
        name="jdbc/InventoryDB"
        auth="Container"
        type="javax.sql.DataSource"
        driverClassName="org.postgresql.Driver"
        url="jdbc:postgresql://db.internal.example:5432/inventory"
        username="INJECT_USER"
        password="INJECT_SECRET"
        maxTotal="30"
        maxIdle="10"
        maxWaitMillis="5000"
        testOnBorrow="true"
        validationQuery="SELECT 1" />
</Context>
~~~

Đoạn XML minh họa cấu trúc và thuộc tính thường dùng với pool DBCP 2 do Tomcat cung cấp trong cấu hình mặc định phù hợp. Giá trị INJECT_USER/INJECT_SECRET **là placeholder không được dùng làm credential thật**. Trong production cần cơ chế cấp secret an toàn và kiểm tra hỗ trợ property substitution/secret provider của bản Tomcat đang dùng. Không lưu mật khẩu thật trong một file Context XML đưa vào Git.

### 5.1. Đặt Context descriptor ở đâu?

Với Host mặc định Catalina/localhost và ứng dụng Inventory:

~~~text
$CATALINA_BASE/
└── conf/
    └── Catalina/
        └── localhost/
            └── inventory.xml
~~~

Ví dụ này đại diện cho Context path /inventory trong một Tomcat instance thông thường. Nếu ứng dụng deploy ở root, descriptor có thể là ROOT.xml. Nếu Engine/Host hoặc xmlBase khác mặc định, đường dẫn cũng khác.

Có thể đóng gói META-INF/context.xml trong WAR khi Host cho phép, nhưng cấu hình bên ngoài WAR thường thuận tiện hơn để quản lý secrets và khác biệt giữa các môi trường. Cần kiểm tra các chính sách deployXML, copyXML và việc descriptor ngoài WAR được Tomcat ưu tiên để không sửa nhầm file không có hiệu lực.

### 5.2. Những tham số pool không thuộc JNDI API

| Thuộc tính minh họa | Ý nghĩa | Rủi ro khi đặt sai |
|---|---|---|
| maxTotal | Số active connections tối đa của pool DBCP 2 | Quá cao làm DB cạn connections; quá thấp khiến request xếp hàng |
| maxIdle | Số idle connections tối đa giữ lại | Giữ quá nhiều kết nối không dùng |
| maxWaitMillis | Thời gian chờ mượn connection khi pool bão hòa | Để vô hạn có thể làm request treo |
| testOnBorrow | Kiểm tra connection trước khi giao cho caller | Tăng chi phí nếu query validation không được tối ưu |
| validationQuery | Query kiểm tra connection | Sai SQL/chi phí cao làm chậm và lỗi pool |
| driverClassName | JDBC driver để tạo connection | JAR driver không nằm ở classloader cần thiết |
| url | JDBC URL | Môi trường sai, TLS/driver settings sai hoặc DB không truy cập được |

**Đây là các thuộc tính của pool/factory, không phải các quy tắc cố hữu của JNDI.** Nếu dùng Tomcat JDBC Pool, HikariCP hoặc factory khác, tên thuộc tính và default có thể khác. Không copy maxTotal sang implementation chỉ hỗ trợ maxActive hay maximumPoolSize mà chưa đọc tài liệu tương ứng.

### 5.3. Connection pool và tổng số node

Nếu maxTotal=30 và triển khai 10 Tomcat pods, tổng mức tối đa lý thuyết có thể đạt **300 connections** chỉ cho DataSource này, chưa kể service khác, job batch và administrative connections. Cấu hình pool phải tương thích giới hạn connection của database và mức tải thực tế; đừng chỉ sizing theo một node.

### 5.4. Không tạo Context cho cùng app ở nhiều nơi mâu thuẫn

Một WAR có META-INF/context.xml và một descriptor ngoài WAR có thể dẫn đến câu hỏi: cấu hình nào đang được dùng? Tomcat áp dụng quy tắc triển khai ưu tiên cho Context XML; một số thay đổi còn có thể kích hoạt redeploy khi autoDeploy bật.

Trong điều tra, hãy ghi nhận Context path, Host, CATALINA_BASE, xmlBase và descriptor có hiệu lực, thay vì chỉnh cả hai file rồi không biết bản nào giải quyết Resource.

## 6. Lookup DataSource trong Servlet và quản lý connection

Sau khi DataSource đã được bind ở java:comp/env/jdbc/InventoryDB, một Servlet có thể lookup trong giai đoạn khởi tạo và tái sử dụng đối tượng DataSource cho các request sau đó.

~~~java
package com.example.inventory;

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
import java.sql.SQLException;

@WebServlet("/internal/db-check")
public class DatabaseCheckServlet extends HttpServlet {
    private DataSource dataSource;

    @Override
    public void init() throws ServletException {
        try {
            dataSource = (DataSource) new InitialContext()
                    .lookup("java:comp/env/jdbc/InventoryDB");
        } catch (NamingException | ClassCastException error) {
            throw new ServletException(
                    "Không thể tìm DataSource InventoryDB", error);
        }
    }

    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response) throws IOException {
        try (Connection connection = dataSource.getConnection()) {
            if (!connection.isValid(2)) {
                response.sendError(
                        HttpServletResponse.SC_SERVICE_UNAVAILABLE);
                return;
            }
            response.setContentType("text/plain;charset=UTF-8");
            response.getWriter().write("database reachable");
        } catch (SQLException error) {
            // Ghi log nội bộ với request ID; không trả URL/credential.
            response.sendError(
                    HttpServletResponse.SC_SERVICE_UNAVAILABLE);
        }
    }
}
~~~

Ví dụ dùng annotation và Servlet API theo Jakarta Servlet 6/Tomcat 10.1, còn **javax.naming** và **javax.sql** vẫn là package của Java SE. Nó chỉ minh họa kỹ thuật lookup và đóng connection. Endpoint kiểm tra database phải được giới hạn tới mạng quản trị/health check, không mở công khai cùng lỗi SQL hay đường dẫn nội bộ.

### 6.1. Vì sao lookup một lần trong init()?

Servlet init() chạy trong giai đoạn container khởi tạo instance Servlet. Lookup lúc này giúp phát hiện tên không tồn tại hoặc sai type sớm, thay vì đợi request đầu tiên mới phát hiện.

Không nhất thiết mọi ứng dụng đều phải lookup trong init(). Framework có thể quản lý dependency injection và lifecycle riêng; điều quan trọng là mỗi thành phần chỉ dùng DataSource sau khi Context đã khởi tạo đúng và tránh lookup lặp lại không cần thiết trên hot path.

Một lỗi NameNotFoundException tại startup thường là lỗi cấu hình naming, nhưng **không** chứng minh database unreachable. Ngược lại, lookup DataSource thành công chưa đảm bảo getConnection thành công.

### 6.2. Chia sẻ DataSource, không chia sẻ Connection

~~~text
Một DataSource (container-managed pool)
  ├── Servlet request A -> getConnection() -> close()
  ├── Servlet request B -> getConnection() -> close()
  └── Background task   -> getConnection() -> close()
~~~

DataSource do pool quản lý thường được thiết kế để nhiều request sử dụng đồng thời. Nhưng mỗi JDBC Connection là một đơn vị làm việc có transaction state, statement, timeout và state của session SQL. Không giữ một Connection trong field của Servlet để mọi thread dùng chung.

Với pooled DataSource, gọi Connection.close() thường là **trả connection về pool**, chứ không đóng vật lý socket database ngay lập tức. Luôn dùng try-with-resources để tránh leak:

~~~java
try (Connection connection = dataSource.getConnection();
     java.sql.PreparedStatement stmt = connection.prepareStatement(
             "SELECT id, name FROM products WHERE id = ?")) {
    stmt.setLong(1, productId);
    try (java.sql.ResultSet rs = stmt.executeQuery()) {
        if (rs.next()) {
            // Map kết quả phù hợp.
        }
    }
}
~~~

Không gọi dataSource.close() tùy tiện trong một request: nhiều DataSource implementation có phương thức quản trị đóng cả pool, có thể làm các request khác mất kết nối. Thông thường container/resource factory quản lý vòng đời DataSource.

### 6.3. Mượn connection là operation có timeout riêng

Một pool đã chạm maxTotal có thể làm request chờ connection rảnh đến ngưỡng maxWaitMillis; sau đó throw SQLException hoặc exception tương ứng. Ngưỡng này khác:

- Tomcat connectionTimeout của HTTP Connector.
- Database query timeout.
- TCP connect timeout tới database.
- Deadline nghiệp vụ của request.

Thiết kế cần phối hợp pool wait budget và total operation deadline. Chỉ tăng maxTotal không giải quyết nguyên nhân nếu code đang leak connections hoặc database đã quá tải.

### 6.4. Dọn transaction state trước khi trả connection

Với JDBC thủ công, cần commit hoặc rollback transaction chủ động, đóng ResultSet/Statement và Connection đúng thứ tự. Khi trả connection về pool, state như autoCommit, isolation hoặc readOnly phải được xử lý nhất quán. Nhiều pool có cơ chế reset state, nhưng đừng xem đó là lý do để bỏ việc quản lý transaction trong ứng dụng.

Khi dùng framework transaction manager, để framework sở hữu connection trong scope transaction. Không mở thêm connection bên ngoài transaction rồi nghĩ nó tự tham gia vào cùng một transaction.

## 7. Dependency injection bằng @Resource

Trong một số thành phần Servlet do container tạo và quản lý, có thể dùng Jakarta Annotations để yêu cầu injection tài nguyên:

~~~java
package com.example.inventory;

import jakarta.annotation.Resource;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import javax.sql.DataSource;

@WebServlet("/inventory")
public class InventoryServlet extends HttpServlet {
    @Resource(name = "jdbc/InventoryDB")
    private DataSource dataSource;

    // Dùng dataSource trong request handler, lấy/đóng Connection từng lần.
}
~~~

**Resource name** ở annotation phải tương thích ENC và resource declaration của ứng dụng. Tuỳ nơi sử dụng và framework integration, có thể dùng lookup attribute với tên JNDI đầy đủ. Khi debug injection, ghi nhận tên được ứng dụng yêu cầu và tên binding của Tomcat; không giả định field name của Java tự khớp tên JDBC nếu annotation đặt rõ tên khác.

### 7.1. Điều kiện để injection hoạt động

- Object phải thuộc loại và vòng đời container hỗ trợ injection.
- Tomcat phải có naming context hoạt động và Resource binding phù hợp.
- Thư viện annotation API đúng namespace phải có trong compile setup.
- Field/method target phải hợp lệ, có type tương thích với object được bind.
- Không có cấu hình deployment hoặc framework ngăn cơ chế annotation processing cần thiết.

Một class Java thuần do ứng dụng gọi new InventoryRepository() không mặc nhiên được Tomcat quét và inject @Resource. Tương tự, Spring/CDI bean có lifecycle do framework quản lý, nên phải hiểu adapter/integration của framework chứ không xem mọi annotation @Resource đều do Tomcat trực tiếp xử lý.

### 7.2. JNDI và dependency injection không phải một

| JNDI lookup | @Resource injection |
|---|---|
| Code gọi InitialContext.lookup khi cần | Container/framework gắn dependency vào injection target |
| Có thể chọn thời điểm lookup và xử lý NamingException rõ ràng | Tự động hóa wiring trong lifecycle được hỗ trợ |
| Có thể làm trong class do mình quản lý khi naming context hiện hữu | Phụ thuộc target và lifecycle injection |
| Tên logic vẫn phải hợp lệ | Tên logic và type vẫn phải hợp lệ |

Không dùng annotation injection làm lý do bỏ tài liệu cấu hình resource. Một annotation không tự khởi tạo PostgreSQL server, không tạo credential an toàn và không bảo đảm kết nối được.

## 8. Environment entries: cấu hình đơn giản, không phải DataSource

ENC cũng có thể chứa giá trị môi trường như Integer, Boolean hoặc String. Với những cấu hình đơn giản, web.xml hỗ trợ env-entry:

~~~xml
<env-entry>
    <env-entry-name>config/maxItems</env-entry-name>
    <env-entry-type>java.lang.Integer</env-entry-type>
    <env-entry-value>100</env-entry-value>
</env-entry>

<env-entry>
    <env-entry-name>config/featureEnabled</env-entry-name>
    <env-entry-type>java.lang.Boolean</env-entry-type>
    <env-entry-value>true</env-entry-value>
</env-entry>
~~~

Lookup:

~~~java
import javax.naming.InitialContext;

InitialContext ctx = new InitialContext();
Integer maxItems = (Integer)
        ctx.lookup("java:comp/env/config/maxItems");
Boolean enabled = (Boolean)
        ctx.lookup("java:comp/env/config/featureEnabled");
~~~

Các value này là những object có type, không chỉ là chuỗi có tên. Nếu cấu hình type java.lang.Integer nhưng value không parse được thành số hợp lệ, có thể có lỗi binding hoặc conversion khi khởi tạo/lookup.

### 8.1. Environment trong Context XML

Tomcat có thể khai báo Environment ở Context:

~~~xml
<Context>
    <Environment
        name="config/maxItems"
        type="java.lang.Integer"
        value="100"
        override="false" />
</Context>
~~~

Thuộc tính override có tác động đến khả năng giá trị từ deployment descriptor ứng dụng thay thế giá trị của Tomcat. Khi dùng song song web.xml env-entry và Context Environment, cần kiểm tra quy tắc merge/override của phiên bản Tomcat để biết giá trị nào có hiệu lực; không đoán dựa trên thứ tự XML.

Đối với feature flags thay đổi thường xuyên, có thể cần hệ thống cấu hình chuyên dụng. JNDI Environment thường được tạo ở vòng đời Context, không phải một cơ chế dynamic configuration/watch updates tự động.

### 8.2. Không dùng env-entry làm vault

Một env-entry trong WAR có thể đọc được bởi người có quyền xem artifact. Một Context XML chứa secret cũng cần ACL và quy trình rotation. Đặt password trong env-entry không tự mã hóa, không tự rotation và không bảo vệ khỏi log/debug.

Nếu cần bí mật cho DataSource hoặc external API, dùng secret manager hoặc cơ chế injection được phê duyệt, kiểm soát người đọc file/property và audit. Chỉ lưu environment entries không nhạy cảm trong WAR khi phù hợp.

## 9. GlobalNamingResources và ResourceLink

Tomcat có thể khai báo các resource cấp Server dưới GlobalNamingResources, sau đó cho Context sử dụng thông qua ResourceLink.

### 9.1. Global resource là gì?

Ví dụ cấu trúc trong server.xml (rút gọn):

~~~xml
<Server port="-1">
    <GlobalNamingResources>
        <Resource
            name="jdbc/GlobalInventoryDB"
            auth="Container"
            type="javax.sql.DataSource"
            driverClassName="org.postgresql.Driver"
            url="jdbc:postgresql://db.internal.example:5432/inventory"
            username="INJECT_USER"
            password="INJECT_SECRET"
            maxTotal="30"
            maxWaitMillis="5000" />
    </GlobalNamingResources>

    <!-- Listener, Service, Engine và Connector được cấu hình riêng -->
</Server>
~~~

Resource ở GlobalNamingResources tồn tại trong phạm vi naming toàn cục của Tomcat server, **không tự được phơi bày tới mọi web application qua ENC**. Để dùng trong một webapp, thường tạo ResourceLink tại Context.

### 9.2. ResourceLink ánh xạ tên toàn cục thành tên cục bộ

Trong Context descriptor của ứng dụng Inventory:

~~~xml
<Context>
    <ResourceLink
        name="jdbc/InventoryDB"
        global="jdbc/GlobalInventoryDB"
        type="javax.sql.DataSource" />
</Context>
~~~

Ứng dụng vẫn lookup:

~~~java
DataSource ds = (DataSource) new InitialContext()
        .lookup("java:comp/env/jdbc/InventoryDB");
~~~

Đường ánh xạ:

~~~text
Server GlobalNamingResources
    "jdbc/GlobalInventoryDB"
             |
             | ResourceLink global="jdbc/GlobalInventoryDB"
             v
Context /inventory ENC
    "java:comp/env/jdbc/InventoryDB"
             |
             v
Application lookup -> DataSource
~~~

Đừng yêu cầu webapp lookup trực tiếp một tên global từ Server naming context như thể java:comp/env là một registry public. Mô hình ResourceLink tạo binding rõ ràng để webapp dùng tên cục bộ.

### 9.3. Khi nào nên dùng global resource?

Global resource có thể thích hợp cho:

- UserDatabase phục vụ Realm/Manager.
- Một dịch vụ hoặc tài nguyên cố ý quản lý tập trung.
- Một DataSource được chủ đích chia sẻ giữa nhiều Context trong cùng instance.

Nhưng global resource không phải lúc nào cũng tối ưu. Nếu nhiều Context chia sẻ một DataSource pool, chúng có thể cùng tranh maxTotal connections và ảnh hưởng nhau khi quá tải. Đổi URL/credential của global resource có thể tác động mọi ứng dụng dùng ResourceLink. Trong kiến trúc nhiều tenant hay nhiều workload độc lập, Resource ở từng Context thường dễ cô lập hơn.

**Quy tắc thực hành:** chỉ chia sẻ global resource khi phạm vi chia sẻ, owner, capacity, security boundary và thay đổi vòng đời đã được thiết kế rõ.

## 10. Các loại resource khác và factory tùy chỉnh

JNDI ENC không chỉ có JDBC. Một Tomcat Context có thể khai báo environment entries, DataSource, mail session hoặc đối tượng Java được tạo bằng resource factory.

| Resource | Tên minh họa | Kiểu đối tượng | Điều kiện cần |
|---|---|---|---|
| JDBC DataSource | jdbc/InventoryDB | javax.sql.DataSource | JDBC driver, pool factory, DB reachable |
| Mail session | mail/Notifications | jakarta.mail.Session | Jakarta Mail API/implementation và factory tương thích |
| Environment scalar | config/maxItems | java.lang.Integer | Giá trị parse được theo type |
| Custom JavaBean | bean/NotificationPolicy | Class của ứng dụng | Factory hoặc bean property binding được hỗ trợ |
| Global ResourceLink | jdbc/InventoryDB | Type của global object | Global resource và ResourceLink phù hợp |

Tomcat core không tự cung cấp toàn bộ services của một full Jakarta EE platform. Một tên như java:comp/UserTransaction **không mặc nhiên tồn tại** với transaction manager JTA hoàn chỉnh nếu chỉ cài Tomcat. Tương tự, một mail resource chỉ hoạt động khi thư viện/implementation cần thiết được cài và nhìn thấy bởi factory.

### 10.1. resource-ref và resource-env-ref khác nhau

Trong deployment descriptor:

- **resource-ref** mô tả tham chiếu tới resource có hợp đồng resource manager (DataSource là ví dụ phổ biến), gồm res-ref-name, res-type và res-auth.
- **resource-env-ref** mô tả resource environment reference có type và tên được dùng trong ENC.
- **env-entry** mô tả một giá trị môi trường đơn giản có thể được chuyển thành Java type.

Ví dụ resource-env-ref:

~~~xml
<resource-env-ref>
    <resource-env-ref-name>bean/NotificationPolicy</resource-env-ref-name>
    <resource-env-ref-type>com.example.inventory.NotificationPolicy</resource-env-ref-type>
</resource-env-ref>
~~~

Với loại tùy chỉnh này, phải có Resource hoặc ResourceLink cùng tên và factory phù hợp để cung cấp object thực tế. Chỉ viết resource-env-ref không đủ để Tomcat tự biết cách xây một object bất kỳ.

### 10.2. JavaBean factory và ranh giới type

Tomcat có cơ chế factory để tạo object và inject các tham số cấu hình theo type được hỗ trợ. Với bean hoặc factory tự viết:

- Factory phải nằm trên classpath mà naming implementation có thể nạp.
- Type trong khai báo phải tương thích kiểu mà code lookup/cast.
- Các thuộc tính phải được parse đúng Java type.
- Object phải được quản lý vòng đời và cleanup theo nhu cầu.
- Không tạo một factory có khả năng thực thi code tùy ý từ user input.

Không đưa một custom ObjectFactory do bên ngoài cung cấp vào Tomcat/lib mà không review dependency, quyền và cách factory nhận configuration. Một factory được gọi trong quá trình binding/lookup là mã có thể thực thi trong JVM.

### 10.3. Ranh giới của việc “chia sẻ đối tượng”

Hai web applications có classloaders riêng. Nếu một object có class triển khai chỉ tồn tại trong WEB-INF/lib của ứng dụng A nhưng một global Resource trả object đó cho ứng dụng B, B có thể không nạp hoặc cast được type do khác classloader.

Với resource được chia sẻ, ưu tiên interface chuẩn như javax.sql.DataSource nằm ở Java SE hoặc một API được quản lý ở classloader chung và có hợp đồng version rõ. Không chia sẻ trực tiếp application-specific objects qua GlobalNamingResources chỉ để tránh thiết kế một giao thức API.

## 11. Naming context gắn với classloader và lifecycle

Tomcat phục vụ nhiều web applications trong cùng JVM. Mỗi ứng dụng có WebappClassLoader riêng, còn các thành phần container/shared nằm dưới Common loader. JNDI ENC là môi trường gắn với Context, không phải một Java Map toàn JVM mà mọi thread đều có thể tùy ý lookup như nhau.

~~~text
Tomcat JVM
├── Common classloader
│   ├── Naming implementation
│   ├── DataSource factory / pool
│   └── JDBC driver cho container-created pool
├── Context /inventory
│   ├── WebappClassLoader A
│   └── ENC: java:comp/env/jdbc/InventoryDB -> Resource A
└── Context /portal
    ├── WebappClassLoader B
    └── ENC: java:comp/env/jdbc/InventoryDB -> Resource B
~~~

Lược đồ đơn giản hóa classloader hierarchy; các nguồn JAR chính xác và thứ tự nạp còn tùy bản Tomcat, Common loader configuration và tên class. Điều cần nhớ: **hai lần lookup cùng tên ở hai Context không nhất thiết trả cùng object**.

### 11.1. Thread Context ClassLoader (TCCL)

Trong quá trình dispatch request và khởi tạo webapp, Tomcat thiết lập những binding/context cần thiết để mã ứng dụng tìm được naming environment. Một thread tự tạo ngoài vòng đời container hoặc một task tiếp tục chạy sau undeploy có thể không có đúng TCCL/binding.

Triệu chứng:

- Lookup hoạt động trong Servlet request nhưng thất bại ở background thread.
- Một scheduled task chạy trước khi Context startup hoàn tất.
- Sau redeploy, task cũ còn giữ WebappClassLoader cũ và tham chiếu DataSource đã đóng.
- NoInitialContextException hoặc NamingException xuất hiện chỉ ở thread cụ thể.

Không xử lý bằng cách đặt TCCL toàn JVM hoặc cache một Context JNDI vào biến static ở classloader dùng chung mà chưa hiểu ranh giới. Nếu cần background processing, tạo executor với lifecycle rõ, khởi động khi Context sẵn sàng, dừng task khi Context shutdown và truyền dependency đã được lấy đúng thời điểm một cách an toàn.

### 11.2. Vị trí JDBC driver

Nếu **Tomcat tạo DataSource pool** qua factory ở phía container, factory cần nạp được JDBC driver. Trong nhiều cấu hình Tomcat/JDBC chính thức, đặt driver JAR trong:

~~~text
$CATALINA_BASE/lib/
~~~

hoặc một vị trí Common classpath được quản lý phù hợp. Một driver chỉ nằm trong WEB-INF/lib có thể không hiển thị với pool factory ở Common loader.

Ngược lại, nếu ứng dụng **tự tạo pool** bằng thư viện trong WAR, dependency JDBC driver đặt tại WEB-INF/lib có thể hoàn toàn phù hợp. Hai mô hình cần được phân biệt, không di chuyển JAR ngẫu nhiên giữa thư mục.

### 11.3. ClassCastException không phải lỗi đặt tên đơn thuần

Nếu lookup trả một object nhưng cast sang DataSource bị ClassCastException, có thể do:

- Resource được khai báo type sai hoặc factory trả sai class.
- Webapp chứa một bản interface/library riêng gây xung đột class identity.
- Một global resource được dùng giữa Context với dependency không tương thích.
- Thư viện pool/factory được đặt sai classloader.

Kiểm tra runtime type, defining classloader và code source khi cần. Không bắt ClassCastException rồi coi như “Resource chưa tồn tại”; đó là hai nhóm sự cố khác nhau.

### 11.4. JDBC driver và memory leak khi redeploy

Nếu ứng dụng tự register JDBC driver hoặc tạo thread/pool, cần deregister/close theo lifecycle. Các object do classloader cha hoặc thread sống lâu giữ lại có thể ngăn WebappClassLoader cũ được giải phóng sau redeploy.

Tomcat có một số cơ chế cảnh báo/phòng ngừa memory leaks khi undeploy, nhưng ứng dụng vẫn chịu trách nhiệm dừng scheduler, executor, timer, hủy ThreadLocal và đóng các client do chính mình tạo.

Không gọi shutdown pool JNDI dùng chung trong Servlet.destroy chỉ vì Servlet ngừng phục vụ. Nếu pool thuộc container, để container/factory quản lý đúng vòng đời; nếu ứng dụng sở hữu pool, có chiến lược đóng tài nguyên phù hợp khi Context dừng.

## 12. Ứng dụng deploy thế nào ảnh hưởng JNDI?

Cùng một WAR có thể chạy với nhiều phương thức triển khai:

| Phương thức | Nơi cấu hình resource | Rủi ro nhầm lẫn |
|---|---|---|
| WAR cùng META-INF/context.xml | Metadata do ứng dụng đóng gói | Bị vô hiệu hóa/ghi đè theo Host deployXML và descriptor khác |
| External Context descriptor | CATALINA_BASE/conf/Engine/Host/app.xml | Sửa nhầm descriptor ở WAR hoặc sai hostname |
| GlobalNamingResources + ResourceLink | server.xml và Context descriptor | Global resource có nhưng thiếu ResourceLink |
| Container image | Mount/config/secret + Context | Secret mount hoặc file config sai path/version |
| Embedded Tomcat trong ứng dụng | Đăng ký JNDI resource bằng API/config của embedded runtime | Không có các file cấu hình Tomcat standalone mặc định |

### 12.1. Standalone Tomcat và embedded Tomcat không giống nhau

Trong standalone Tomcat, startup scripts, server.xml, context.xml và naming lifecycle được container điều phối. Một ứng dụng Spring Boot dùng **embedded Tomcat** có thể không tạo naming resources tương tự mặc định, và file conf/Catalina/localhost/inventory.xml của một Tomcat cài độc lập không tự được đọc.

Nếu chuyển ứng dụng từ standalone WAR sang embedded JAR, cần cấu hình DataSource theo cách được nền tảng hỗ trợ hoặc chủ động bật/cài đặt JNDI cho embedded container. Không giả định javax.naming.InitialContext lookup sẽ hoạt động chỉ vì cả hai đều dùng engine Tomcat.

### 12.2. useNaming=false

Tomcat Context có thuộc tính useNaming ảnh hưởng việc có cung cấp JNDI ENC cho webapp. Trong môi trường cần JNDI, phải giữ naming được bật theo cấu hình Tomcat.

~~~xml
<Context useNaming="true">
    <!-- Environment, Resource, ResourceLink -->
</Context>
~~~

Nếu useNaming bị tắt, các lookup java:comp/env có thể không hoạt động. Không bật useNaming=false như một mẹo tăng tốc nếu ứng dụng còn cần DataSource, env-entry hoặc ResourceLink.

### 12.3. Cấu hình nạp lúc nào?

Resource definitions và ENC gắn với việc Context startup/redeploy. Khi thay Context XML hoặc server.xml:

- Thêm/sửa Context resource có thể cần redeploy hoặc restart Context tùy cấu hình Host và cơ chế theo dõi thay đổi.
- Thay GlobalNamingResources/server.xml thường cần restart Tomcat để phần cấu hình Server mới có hiệu lực.
- Đổi secret file bên ngoài không đồng nghĩa DataSource đã được dựng lại bằng giá trị mới.
- Một pool đang có connections cũ có thể tiếp tục dùng credential cũ cho tới khi được khởi tạo lại hoặc tạo connection mới tùy factory.

Do đó, quy trình rotation phải xác định rõ lifecycle của resource, kết nối đang dùng và mức tác động đến request. Chỉ sửa file rồi xem timestamp không đủ chứng minh runtime đã nhận cấu hình mới.

## 13. JNDI, JDBC pool và TLS ở lớp database

JNDI chịu trách nhiệm cung cấp DataSource, nhưng việc kết nối database vẫn là một kênh mạng có authentication và encryption riêng.

~~~text
Browser -- HTTPS --> Tomcat Connector
                         |
                         | JNDI DataSource lookup
                         v
                     JDBC pool
                         |
                         | JDBC/TLS (nếu cấu hình)
                         v
                      Database
~~~

HTTPS từ browser tới Tomcat **không tự mã hóa** kết nối JDBC từ Tomcat tới PostgreSQL/MySQL. Nếu dữ liệu nhạy cảm hoặc chính sách yêu cầu, driver JDBC và server database phải được cấu hình TLS, xác minh CA/hostname và credential phù hợp.

### 13.1. Kiểm soát database credential

- Cấp tài khoản riêng cho ứng dụng hoặc workload; không dùng superuser nếu chỉ cần CRUD giới hạn.
- Phân quyền schema/table/operation phù hợp, tránh đọc toàn bộ cơ sở dữ liệu không cần thiết.
- Lưu secret qua cơ chế được phê duyệt, kiểm soát người xem và rotation.
- Giới hạn kết nối network tới database theo workload.
- Không log JDBC URL đầy đủ nếu chứa username/password hoặc token.
- Đảm bảo staging không vô tình dùng production database.

### 13.2. Phân biệt connection acquire, connection open và query timeout

| Timeout | Khi nào | Ví dụ chủ sở hữu |
|---|---|---|
| Pool acquisition | Chờ một connection có sẵn trong pool | maxWaitMillis của DBCP2 |
| TCP connect | Driver mở network connection tới DB | JDBC driver properties |
| Login/handshake | Driver xác thực, có thể thương lượng TLS | Driver/database |
| Query execution | Statement/query chạy quá lâu | Statement.setQueryTimeout hoặc framework |
| Tổng nghiệp vụ | HTTP request quá deadline | Application/framework |

Nếu pool wait hết hạn, lỗi có thể xuất hiện trước khi driver kết nối DB. Nếu query timeout bị bỏ trống, request có thể treo dù maxWaitMillis chỉ là 5 giây vì connection đã được cấp thành công.

### 13.3. Tối ưu validation

testOnBorrow=true kết hợp validationQuery có thể kiểm tra connection trước khi giao cho request, giảm lỗi do stale connections nhưng tăng chi phí nếu chạy query mỗi lần mượn. DBCP2 còn có những thiết lập thời gian giữa các lần validation hoặc eviction.

Một hệ thống thực phải đo p95/p99 connection acquisition, tỷ lệ broken connections, số idle/active và CPU database để chọn chính sách. Không bật nhiều lần validation cùng một yêu cầu mà chưa đo tác động.

## 14. Ranh giới bảo mật khi dùng JNDI

JNDI giúp code không phải biết cấu hình vật lý, nhưng **không phải cơ chế authorization hoặc secret manager**. Một resource được bind không có nghĩa mọi request Internet được phép sử dụng nó. Mọi quyền truy cập dữ liệu vẫn phải được kiểm soát ở tầng ứng dụng và database.

### 14.1. Không tra cứu JNDI name từ dữ liệu người dùng

Không thiết kế endpoint như:

~~~java
// CÁCH KHÔNG AN TOÀN: không dùng cho ứng dụng thực.
String name = request.getParameter("resourceName");
Object value = new InitialContext().lookup(name);
~~~

Đầu vào không đáng tin cậy có thể khiến ứng dụng tra cứu một tên khác dự kiến hoặc kích hoạt cơ chế naming provider không được phép. Một số môi trường Java/JNDI lịch sử đã có lỗ hổng liên quan đến truy xuất object từ naming service ngoài dự kiến. Không dựa vào việc JVM mới đã có thêm hạn chế bảo mật để cho phép JNDI name tùy ý từ HTTP input.

Thay vào đó, code nên lookup tên **hằng số do ứng dụng sở hữu**, hoặc chọn từ whitelist nhỏ được định nghĩa và kiểm thử trước, với quyền truy cập tài nguyên rõ ràng. Không nối URL, host hoặc user input vào tên của InitialContext.

### 14.2. Bảo vệ quyền ghi vào Context/Server config

Một user có thể sửa Context XML có thể thay đổi DataSource URL, credential, ResourceLink hoặc custom factory. Đây là quyền ảnh hưởng trực tiếp mã thực thi/tài nguyên ứng dụng. Nên:

- Chỉ cho pipeline/operator được ủy quyền ghi cấu hình naming.
- Service account chạy Tomcat chỉ có quyền đọc khi mô hình deployment cho phép.
- Không đặt config/JNDI secret trong web root có thể được DefaultServlet phục vụ.
- Có diff, review và audit trước khi chuyển Resource giữa các môi trường.
- Không tải JAR factory tùy chỉnh từ nguồn chưa tin cậy vào Common lib.

### 14.3. Không phơi bày Resource object qua HTTP

JNDI lookup thường trả về một object có capability như mở kết nối database hoặc gửi email. Không serialize object DataSource/JNDI Context trả cho API client; không log toàn bộ object khi debug, vì toString hoặc configuration có thể tiết lộ URL và thông tin nội bộ.

Khi lookup thất bại, trả thông điệp HTTP chung và correlation ID; phần chi tiết tên JNDI/config/path chỉ nên vào log nội bộ được kiểm soát. Tuy nhiên, ngay cả log nội bộ cũng không cần ghi password, key hoặc thông tin nhạy cảm.

### 14.4. ResourceLink không thay thế phân vùng quyền

Nếu hai webapps cùng được bind tới một global DataSource có tài khoản DB quyền rộng, chúng có thể truy cập cùng vùng dữ liệu nếu business logic không phân quyền thêm. ResourceLink đơn thuần là ánh xạ tên, không tự tạo isolation theo tenant.

Đối với ứng dụng có mức tin cậy khác nhau, cân nhắc pool và database account riêng. Đừng dùng một global pool quyền cao để tiện chia sẻ cho tất cả Context.

### 14.5. Java SE/Jakarta namespace và package an toàn

Tomcat 10.1 chạy Jakarta Servlet nhưng JNDI API vẫn là javax.naming và JDBC DataSource vẫn là javax.sql. Không đưa “jakarta.naming” hoặc “jakarta.sql” vào code vì tưởng mọi namespace đều đã đổi khi migrate từ Tomcat 9.

Với annotation @Resource trong code ứng dụng Jakarta, dùng jakarta.annotation.Resource phù hợp dependency; trong bản Java EE cũ có thể là javax.annotation.Resource. Kiểm tra cả library và deployment descriptor, không sửa tên package theo find/replace thiếu kiểm soát.

## 15. Troubleshooting theo tầng khi JNDI không hoạt động

Các nhóm lỗi hay gặp:

| Triệu chứng | Tầng cần kiểm tra | Nguyên nhân khả dĩ |
|---|---|---|
| NameNotFoundException | ENC naming | Tên lookup sai, thiếu Resource/ResourceLink, sai Context |
| NoInitialContextException | Naming initialization | Không có naming environment, embedded setup sai, code chạy ngoài Context |
| NamingException khi tạo Resource | Factory/config | Factory không load được, type/property sai, dependency thiếu |
| ClassCastException sau lookup | Runtime type/classloader | Resource trả sai type hoặc classloader identity xung đột |
| lookup thành công, getConnection lỗi | Pool/driver/network/DB | Driver sai, credential sai, DB unreachable, pool timeout |
| Cannot load JDBC driver class | Classloader | Driver JAR không hiển thị với factory của container |
| Connection pool exhausted | Pool hoặc ứng dụng | Connection leak, query lâu, maxTotal thấp, database bottleneck |
| Chỉ lỗi sau redeploy | Lifecycle/classloader | Thread cũ, pool/driver bị đóng, tài nguyên còn tham chiếu |
| Chỉ lỗi trên node thứ hai | Cấu hình triển khai | Context XML/secret/driver thiếu trên node đó |
| Hoạt động local nhưng lỗi trong container | Filesystem/secret/network | Mount sai, CATALINA_BASE khác, DNS hoặc network policy |
| resource-ref có nhưng không lookup được | Resource binding | web.xml khai báo contract nhưng Context chưa bind object |
| Global resource có nhưng app không thấy | ResourceLink | Chưa tạo ResourceLink hoặc global name/type không khớp |

### 15.1. Bắt đầu từ exception gốc

Ví dụ:

~~~text
javax.naming.NameNotFoundException:
    Name [jdbc/InventoryDB] is not bound in this Context.
    Unable to find [jdbc].
~~~

Cần hỏi:

1. Code lookup java:comp/env/jdbc/InventoryDB hay một tên khác?
2. Resource tên jdbc/InventoryDB đã được khai báo cho **đúng Context** chưa?
3. Descriptor có hiệu lực ở đâu: embedded trong WAR hay ngoài CATALINA_BASE?
4. Có ResourceLink trỏ đến global name phù hợp không?
5. Tomcat log có báo lỗi tạo naming resource trong startup không?

Không xử lý NameNotFoundException bằng cách tăng JDBC pool size; database thậm chí chưa chắc được kết nối ở giai đoạn này.

### 15.2. lookup đúng nhưng DB không vào được

Ví dụ:

~~~text
javax.sql.DataSource  <-- lookup thành công
       |
       v
getConnection()
       |
       +--> org.postgresql.util.PSQLException:
            FATAL: password authentication failed
~~~

Đây là lỗi xác thực tới database, không phải lỗi JNDI name. Tập trung kiểm tra secret, DB user, password rotation, JDBC URL và chính sách network/TLS. Không gửi password thật vào log hoặc command line.

### 15.3. Pool timeout

Nếu getConnection thất bại vì không có connection rảnh trong khoảng maxWaitMillis:

- Xem active, idle, waiters và timeout count của pool.
- Xem transaction/query kéo dài, thiếu try-with-resources và connection leaks.
- Kiểm tra database có đạt max_connections hoặc quá tải không.
- Kiểm tra request concurrency và thread pool Tomcat có đang lớn hơn capacity của DB không.
- Kiểm tra retry tạo load amplification sau lỗi.

Tăng maxTotal có thể là một phần của capacity plan, nhưng nếu nguyên nhân là connection leak, nó chỉ hoãn thời điểm pool cạn.

### 15.4. Lỗi chỉ khi dùng background thread

Nếu Servlet lookup thành công nhưng scheduler lỗi NamingException, kiểm tra lúc scheduler khởi động, TCCL và vòng đời Context. Cách bền vững là truyền DataSource đã được resolve từ thành phần do container quản lý vào task, kiểm soát task lifecycle và tránh giữ WebappClassLoader sau redeploy.

Không cố sao chép toàn bộ cấu hình naming global sang JVM khác hoặc tự điều chỉnh context factory trên mọi thread để né lỗi, vì nó dễ phá isolation giữa Contexts.

### 15.5. Driver jar bị sai phạm vi

Ví dụ:

~~~text
Tomcat Common lib:
    tomcat-dbcp.jar
    (thiếu PostgreSQL driver)

Inventory WAR:
    WEB-INF/lib/postgresql-driver.jar

Tomcat-created Resource:
    driverClassName="org.postgresql.Driver"
~~~

Trong mô hình factory được nạp từ container, driver có thể không nhìn thấy bởi loader cần thiết. Giải pháp thường là cài driver JAR phù hợp tại Common classpath của đúng instance rồi restart có kiểm soát. Chỉ sử dụng driver trong WAR nếu pool được khởi tạo bởi classloader ứng dụng tương ứng.

### 15.6. Sai Context trên môi trường nhiều WAR

Giả sử:

~~~text
Context /inventory
  ENC jdbc/InventoryDB -> inventory-staging

Context /portal
  ENC jdbc/InventoryDB -> portal-staging
~~~

Một operator sửa Resource của /portal rồi thử endpoint /inventory sẽ không thấy khác biệt. Cần xác nhận Host, Context path, file descriptor, CATALINA_BASE và WAR checksum trên đúng node.

## 16. Quy trình chẩn đoán production theo từng bước

Chẩn đoán nên đi từ ít tác động đến nhiều tác động:

~~~mermaid
flowchart TD
    A[Ứng dụng báo lỗi dùng JNDI] --> B[Xác định Context và lỗi gốc]
    B --> C{Lookup có thành công?}
    C -->|Không| D[Kiểm tra tên ENC và Resource binding]
    D --> E[Context descriptor / ResourceLink / naming enabled]
    C -->|Có| F{Object đúng type?}
    F -->|Không| G[Factory, classloader, package và type]
    F -->|Có| H{getConnection thành công?}
    H -->|Không| I[Driver, pool, credential, DB network/TLS]
    H -->|Có| J[Query, transaction và business logic]
    E --> K[Thay đổi tối thiểu và kiểm thử lại]
    G --> K
    I --> K
    J --> K
~~~

### Bước 1: Khoanh vùng

Ghi nhận Context path, Host, instance/pod, thời điểm bắt đầu lỗi, bản WAR và Tomcat/JDK version. Có phải một node, một WAR hay mọi ứng dụng cùng lỗi sau cập nhật common lib/secret?

### Bước 2: Đọc log đầy đủ

Đọc exception chain trong Catalina/localhost/application logs theo cấu hình thực tế, tìm đoạn đầu tiên gây lỗi, không chỉ dòng “one or more listeners failed to start”. Một RuntimeException ở tầng framework có thể bọc NameNotFoundException hoặc SQLException sâu hơn.

### Bước 3: Kiểm tra đúng tên, đúng file cấu hình

Đối chiếu tên code lookup, resource-ref và Resource/ResourceLink. Kiểm tra descriptor đang được Tomcat sử dụng, không sửa một bản context.xml trong source mà runtime không đọc.

### Bước 4: Phân loại lỗi

- **Naming:** NameNotFound/NoInitialContext → tên, scope, lifecycle.
- **Type/classloader:** ClassCast/ClassNotFound → factory, JAR/loader.
- **Pool:** timeout/validation → sizing, leak, connection state.
- **Backend:** authentication/network/TLS/query → DB, driver và secret.

### Bước 5: Sửa đúng phạm vi

Không thay nhiều thứ cùng lúc. Nếu chỉ sai ResourceLink, sửa binding. Nếu driver thiếu, đặt driver ở classpath đúng. Nếu DB credential hết hạn, rotate bằng quy trình secret management. Nếu pool cạn, tìm leak/query trước khi tăng kích thước.

### Bước 6: Readiness và rollback

Sau redeploy/restart cần kiểm tra application readiness thực tế, lookup, lấy connection, chạy một query nhẹ và đường nghiệp vụ tiêu biểu. Nếu thay đổi global resource, kiểm tra **mọi Context liên kết tới resource đó**. Khi rollback, không đưa lại secret hoặc credential đã bị thu hồi/compromised.

### Bước 7: Lưu bằng chứng

Lưu version artifact, diff cấu hình (đã mask secret), request ID, metrics pool và kết quả kiểm thử. Điều này giúp phân biệt lỗi cấu hình JNDI tái diễn với lỗi database/network hoàn toàn khác.

## 17. Bài thực hành: cấu hình, deploy và kiểm chứng JNDI

Bài thực hành dành cho **môi trường local/staging** được phép thay đổi, không yêu cầu tác động database production. Giả định người học có Tomcat 10.1 độc lập, JDK tương thích, PostgreSQL thử nghiệm và quyền quản trị instance.

### 17.1. Điều kiện đầu vào

- WAR Inventory với Servlet DatabaseCheckServlet và resource-ref trong WEB-INF/web.xml.
- JDBC driver PostgreSQL version tương thích với JDK.
- Một database thử nghiệm riêng, tài khoản tối thiểu và dữ liệu giả.
- Tomcat instance có CATALINA_BASE xác định rõ.
- Quyền cấp secret không ghi credential vào source hoặc log công khai.
- Khả năng redeploy/restart và rollback nếu cấu hình sai.

Không dùng database credential hoặc dữ liệu người dùng thật cho bài thực hành.

### 17.2. Bước 1 — khai báo hợp đồng trong WAR

Trong WEB-INF/web.xml:

~~~xml
<resource-ref>
    <res-ref-name>jdbc/InventoryDB</res-ref-name>
    <res-type>javax.sql.DataSource</res-type>
    <res-auth>Container</res-auth>
</resource-ref>
~~~

Sau build, kiểm tra nội dung artifact WAR đã phát hành chứ không chỉ source:

~~~bash
jar tf inventory.war
~~~

Xác nhận WEB-INF/web.xml thực sự nằm trong WAR và Servlet/class được đóng gói đúng. Nếu dùng annotation mapping thay vì web.xml servlet mapping, xác minh framework và deployment metadata có hiệu lực.

### 17.3. Bước 2 — cấu hình DataSource tại Context

Ví dụ descriptor ngoài WAR cho ứng dụng có path /inventory:

~~~xml
<Context>
    <Resource
        name="jdbc/InventoryDB"
        auth="Container"
        type="javax.sql.DataSource"
        driverClassName="org.postgresql.Driver"
        url="jdbc:postgresql://db-staging.internal.example:5432/inventory"
        username="SECRET_INJECTED_USER"
        password="SECRET_INJECTED_PASSWORD"
        maxTotal="15"
        maxIdle="5"
        maxWaitMillis="3000" />
</Context>
~~~

SECRET_INJECTED_USER và SECRET_INJECTED_PASSWORD là **placeholder**; không sử dụng chúng làm credential thật. Cấu hình production cần cơ chế secret provider/property substitution đã được kiểm thử; không đặt literal password trong repository. Chỉ dùng cấu hình staging để kiểm chứng nguyên lý.

### 17.4. Bước 3 — cài JDBC driver đúng classloader

Nếu Tomcat tạo pool DataSource bằng factory của container, chuẩn bị driver JAR trong Common loader theo tài liệu và chính sách vận hành của instance:

~~~text
$CATALINA_BASE/lib/postgresql-<version>.jar
~~~

Ký hiệu <version> chỉ tên file thực tế, không phải một lệnh cần gõ nguyên văn. Đảm bảo đúng version JDBC driver được hỗ trợ và không đặt hai version xung đột trong cùng Common classpath. Nếu driver mới vừa được đưa vào Common lib, dự kiến cần restart để classloader dùng chung nạp nó.

### 17.5. Bước 4 — deploy và xem log

Khởi động/redeploy đúng Context theo quy trình của instance. Quan sát:

- Có lỗi parse Context XML hoặc web.xml không?
- Resource factory/DataSource có lỗi khởi tạo không?
- DriverClassName có được nạp thành công không?
- Servlet init() có lookup được DataSource không?
- Application startup/readiness có đạt không?

Tomcat có thể tiếp tục chạy dù một Context không start. Không dùng việc Connector trả lời trên cổng 8080 làm bằng chứng Resource của Inventory hoạt động.

### 17.6. Bước 5 — gọi endpoint kiểm thử

Chỉ từ mạng kiểm thử đã được phép:

~~~bash
curl -i http://127.0.0.1:8080/inventory/internal/db-check
~~~

Nếu kết nối database hợp lệ và code ví dụ hoạt động, endpoint có thể trả 200 với body database reachable. Nếu JDBC pool lỗi, ví dụ trả 503. Status cụ thể phụ thuộc security constraints/filter và cách triển khai. Đừng mở endpoint này trên Internet hoặc để nó gửi chi tiết network credential/SQL exception.

### 17.7. Bước 6 — thử trường hợp lỗi có kiểm soát

Thực hiện trên staging, từng case riêng:

1. Đổi tên lookup tạm sang một tên không tồn tại để quan sát NameNotFoundException ở Servlet init.
2. Hoàn nguyên tên lookup, nhưng bỏ Resource binding trong Context rồi redeploy.
3. Cấu hình một JDBC URL staging sai để quan sát lookup có thể thành công nhưng getConnection lỗi.
4. Dùng credential **thử nghiệm** không hợp lệ, kiểm tra thông điệp cho client không lộ password.
5. Giới hạn maxTotal thấp và chạy một bài load test có giới hạn để quan sát pool wait và timeout.
6. Hoàn nguyên cấu hình tốt, kiểm tra Servlet và readiness phục hồi.

Không cố làm cạn connections trên database dùng chung hoặc thay password production để mô phỏng lỗi. Mọi thử nghiệm phải có giới hạn số request, thời gian và cơ chế rollback.

### 17.8. Bước 7 — test sau redeploy

Redeploy WAR mà không thay tên JNDI, xác minh:

- Context mới lookup được resource.
- Request sau redeploy không dùng Connection thuộc pool đã đóng.
- Không có background thread của bản cũ giữ lại object/resource.
- Active/idle connections trở về mức hợp lý khi ngừng tải.
- Các endpoint thực tế hoạt động, không chỉ endpoint health.

## 18. Case study: một WAR, ba môi trường

Một đội phát triển dùng cùng artifact Inventory:

~~~text
inventory-2.4.0.war
    |
    +--> Dev Tomcat     java:comp/env/jdbc/InventoryDB -> Dev DB
    |
    +--> Staging Tomcat java:comp/env/jdbc/InventoryDB -> Staging DB
    |
    +--> Prod Tomcat    java:comp/env/jdbc/InventoryDB -> Prod DB
~~~

Mỗi instance có Context Resource binding riêng, nhưng code không thay chuỗi lookup. Khi triển khai, pipeline sử dụng artifact checksum giống nhau và cấp cấu hình/secret theo môi trường.

### 18.1. Phân tách trách nhiệm

| Thành phần | Đội ứng dụng | Đội vận hành/Platform |
|---|---|---|
| Tên logic jdbc/InventoryDB | Định nghĩa và duy trì contract | Bảo đảm binding tồn tại |
| DataSource type javax.sql.DataSource | Dùng API chuẩn và xử lý SQL đúng | Chọn factory/pool tương thích |
| JDBC driver version | Khai báo compatibility expectations | Cài version đúng ở phạm vi classloader cần |
| JDBC URL | Không hardcode vào source | Cấp theo môi trường và bảo vệ network |
| Database credentials | Không log/commit | Secret provider, rotation, audit |
| Pool maxTotal/maxWaitMillis | Đưa latency/concurrency requirements | Capacity plan theo nodes/DB |
| Readiness và lỗi | Viết probe/monitoring phù hợp | Quan sát, alert và rollback |

### 18.2. Sự cố giả định: staging OK, production lỗi sau release

Triệu chứng:

~~~text
Staging:
  java:comp/env/jdbc/InventoryDB -> DataSource -> getConnection OK

Production:
  java:comp/env/jdbc/InventoryDB -> DataSource -> getConnection fails
~~~

Trong trường hợp này, code lookup và binding đã hoạt động trên production nếu thật sự lookup trả về DataSource. Không cần sửa web.xml trước. Kiểm tra credential production, DB firewall/route, TLS trust, driver và pool metrics.

Một biến thể khác:

~~~text
Production:
  InitialContext.lookup("java:comp/env/jdbc/InventoryDB")
     -> NameNotFoundException
~~~

Đây là dấu hiệu khác hẳn: Context Resource không được bind hoặc tên/path sai. Tập trung vào descriptor và naming lifecycle, không đi thẳng tới DB logs.

### 18.3. Global pool và ảnh hưởng giữa ứng dụng

Giả sử hai WAR cùng dùng ResourceLink tới jdbc/GlobalInventoryDB, maxTotal=30. Khi ứng dụng A phát sinh connection leak giữ 30 connections, ứng dụng B có thể không lấy được connection dù code của nó đúng.

Giải pháp phải nhìn ở mức **shared pool**:

- Định nghĩa owner và quota cho từng consumer.
- Xem active/waiters theo pool và route.
- Phát hiện/leak-test ứng dụng A.
- Cân nhắc tách pool, account hoặc DB resource theo yêu cầu isolation.
- Không chỉ tăng maxTotal toàn cục khiến database quá tải hơn.

## 19. Những hiểu nhầm thường gặp

**“JNDI là nơi lưu mật khẩu an toàn.”** Không. Naming liên kết tên với resource. Mật khẩu có thể vẫn nằm trong XML, system property hoặc secret mount; phải bảo vệ bằng cơ chế riêng.

**“Có resource-ref trong web.xml nghĩa là database đã được cấu hình.”** Không. Đây chủ yếu là hợp đồng dependency; cần binding và factory/DataSource thực tế phù hợp.

**“java:comp/env là một hostname hoặc remote lookup URL.”** Không. Đây là namespace Java component naming trong container; những provider JNDI ngoài hệ thống là cơ chế khác.

**“Lookup DataSource thành công nghĩa là database sống.”** Không. Pool có thể tạo connection lazily; getConnection/query mới kiểm tra được đường network/credential.

**“Tất cả WAR cùng thấy một global resource.”** Không tự động. ResourceLink cần được khai báo tương ứng nếu muốn expose resource toàn cục vào ENC của Context.

**“Đặt PostgreSQL driver trong WEB-INF/lib luôn đủ.”** Không nếu Tomcat container factory cần driver từ Common loader.

**“Tên JNDI thay đổi theo port 8080 hay context path.”** Không. Port/HTTP context path và ENC là hai trục cấu hình độc lập, dù cùng Context lifecycle.

**“Mỗi request nên gọi new InitialContext để tạo một DataSource mới.”** Lookup không đồng nghĩa tạo một pool mới mỗi lần. Trong đa số ứng dụng, giữ reference DataSource được quản lý và mượn Connection theo request phù hợp hơn.

**“Đóng DataSource khi Servlet request kết thúc.”** Sai với pooled DataSource do container sở hữu. Đóng Connection đã mượn; để container quản lý pool.

**“Giống tên JNDI thì object ở hai ứng dụng chắc chắn là một.”** Không. Mỗi Context có ENC riêng; chỉ shared nếu cùng binding/global resource theo thiết kế.

**“Tomcat có toàn bộ Jakarta EE services vì có java:comp/env.”** Không. Tomcat là Servlet/JSP container, không tự có EJB/JTA/JMS runtime đầy đủ.

**“Bật naming trên embedded Tomcat tự đọc Context của standalone Tomcat.”** Không. Phải đăng ký resource trong runtime/config tương ứng.

**“Cứ sửa XML là DataSource đang chạy dùng secret mới.”** Không mặc định. Resource đã tạo/connection pool đang hoạt động có lifecycle riêng; cần chiến lược reload/restart/rotation rõ.

**“Có thể đưa bất kỳ JNDI name từ query parameter vào InitialContext.lookup.”** Không. JNDI name/provider phải nằm trong danh sách được ứng dụng kiểm soát; không biến lookup thành capability tùy ý do client quyết định.

## 20. Checklist production cho JNDI và java:comp/env

### 20.1. Thiết kế hợp đồng

- [ ] Tên logic trong code, web.xml và Resource/ResourceLink khớp chính xác.
- [ ] Đã phân biệt tên JNDI, HTTP Context path, DNS và JDBC URL.
- [ ] Đã xác định scope Context, nhu cầu chia sẻ và chủ sở hữu resource.
- [ ] Chọn resource-ref, resource-env-ref hoặc env-entry phù hợp type/cách dùng.
- [ ] Không dùng tính năng full Jakarta EE mà Tomcat không tự cung cấp.
- [ ] Không lookup tên JNDI do người dùng bên ngoài nhập tùy ý.

### 20.2. Cấu hình container

- [ ] Biết đúng Tomcat version, CATALINA_BASE, Host, Context path và descriptor có hiệu lực.
- [ ] Resource type và factory tương thích với code.
- [ ] useNaming không bị tắt trong Context cần JNDI.
- [ ] Nếu dùng GlobalNamingResources, ResourceLink đầy đủ và scope chia sẻ rõ.
- [ ] Driver JDBC đặt ở classloader mà pool factory có thể sử dụng.
- [ ] Không có nhiều JDBC driver/library versions xung đột.
- [ ] Mọi node trong cụm có cấu hình resource/secret đúng môi trường.
- [ ] Khi đổi Context hoặc GlobalNamingResources, có kế hoạch nạp lại/restart.

### 20.3. Security và capacity

- [ ] Database user có quyền tối thiểu theo workload.
- [ ] Cấu hình secret không bị commit/log và có rotation.
- [ ] Mạng database được giới hạn; JDBC TLS/CA/hostname phù hợp yêu cầu.
- [ ] Tổng maxTotal của nhiều nodes không vượt budget DB vô chủ đích.
- [ ] maxWaitMillis, query timeout, connect timeout và request deadline được phối hợp.
- [ ] Kết nối được đóng bằng try-with-resources, transaction được commit/rollback hợp lý.
- [ ] Có chỉ số pool active/idle/waiting/timeout/leak.
- [ ] Custom ObjectFactory/resource được review security/classloader.
- [ ] Không chia sẻ resource quyền cao giữa các tenant/ứng dụng không tin cậy.

### 20.4. Kiểm thử và vận hành

- [ ] Đã kiểm tra lookup, type cast và getConnection riêng biệt.
- [ ] Có smoke test endpoint nghiệp vụ và readiness, không chỉ ping Connector.
- [ ] Có test lỗi NameNotFound, DB unreachable, wrong credential và pool exhaustion trên staging.
- [ ] Có kiểm tra redeploy/undeploy và cleanup background tasks.
- [ ] Có log exception chain và correlation ID nhưng không lộ secret.
- [ ] Có runbook xử lý driver/classloader, ResourceLink và missing Context descriptor.
- [ ] Có rollout/canary/rollback và kiểm tra các ứng dụng cùng dùng global pool.

## 21. Tài liệu tham khảo chính thức

- [Apache Tomcat 10.1 — JNDI Resources How-To](https://tomcat.apache.org/tomcat-10.1-doc/jndi-resources-howto.html): JNDI environment, Context Resource, Environment, ResourceLink và factory.
- [Apache Tomcat 10.1 — JNDI DataSource How-To](https://tomcat.apache.org/tomcat-10.1-doc/jndi-datasource-examples-howto.html): DataSource, JDBC driver scope, pool và vấn đề resource lifecycle.
- [Apache Tomcat 10.1 — The Context Container](https://tomcat.apache.org/tomcat-10.1-doc/config/context.html): Context, useNaming, Resource metadata và descriptor.
- [Apache Tomcat 10.1 — The Server Component](https://tomcat.apache.org/tomcat-10.1-doc/config/server.html): GlobalNamingResources và Server lifecycle.
- [Apache Tomcat 10.1 — Class Loader How-To](https://tomcat.apache.org/tomcat-10.1-doc/class-loader-howto.html): phân tầng Common/Webapp classloader và giới hạn nạp JDBC driver.
- [Apache Tomcat 10.1 — The Resources Component](https://tomcat.apache.org/tomcat-10.1-doc/config/resources.html): web application resources và mối quan hệ với classloader.
- [Apache Tomcat 10.1 — Realm Configuration How-To](https://tomcat.apache.org/tomcat-10.1-doc/realm-howto.html): ví dụ UserDatabaseResource/Realm khi dùng resource toàn cục.
- [Jakarta Servlet 6.0 Specification](https://jakarta.ee/specifications/servlet/6.0/): resource references, component lifecycle và deployment descriptor.
- [Java SE — JNDI API Overview](https://docs.oracle.com/javase/8/docs/technotes/guides/jndi/index.html): mô hình InitialContext, Context và naming service của Java SE.
- [Java SE — javax.naming.InitialContext](https://docs.oracle.com/en/java/javase/21/docs/api/java.naming/javax/naming/InitialContext.html): API lookup và cơ chế khởi tạo naming context.
- [Java SE — javax.sql.DataSource](https://docs.oracle.com/en/java/javase/21/docs/api/java.sql/javax/sql/DataSource.html): DataSource interface và kết nối JDBC.

Ví dụ minh họa dựa trên mô hình Apache Tomcat 10.1 và Jakarta Servlet 6.0. Khi dùng Tomcat 9/11, embedded Tomcat hoặc pool factory khác, cần đọc tài liệu đúng phiên bản về namespace annotation, deployment descriptor, naming resources và JDBC pool properties. Những placeholder như INJECT_SECRET không phải cấu hình an toàn có thể chạy thẳng trên production.

**Kết luận:** Trong Tomcat, **java:comp/env** là môi trường tên của web application. Code ứng dụng lookup một **tên logic**, Tomcat cung cấp Resource/Environment hoặc ResourceLink theo Context, còn factory và backend quyết định object thực sự hoạt động ra sao. Để dùng JNDI đáng tin cậy, cần nhất quán tên và type, đặt driver đúng classloader, quản lý Connection và pool đúng vòng đời, phân biệt naming error với JDBC/database error, bảo vệ secrets và kiểm thử cả startup, request và redeploy trên đúng instance.
