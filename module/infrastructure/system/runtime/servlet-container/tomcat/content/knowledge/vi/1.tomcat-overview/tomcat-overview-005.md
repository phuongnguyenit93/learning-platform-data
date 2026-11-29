# Tomcat cung cấp gì và không bao phủ toàn bộ Jakarta EE như thế nào

Apache Tomcat là một **servlet container** mã nguồn mở dùng để chạy ứng dụng web Java. Tomcat tiếp nhận kết nối HTTP, quản lý vòng đời ứng dụng web, tạo và điều phối servlet, xử lý session, phục vụ trang JSP và hỗ trợ WebSocket. Nhờ vậy, một ứng dụng dùng Servlet API, JSP hoặc các framework web chạy trên Servlet có thể được triển khai dưới dạng WAR trên Tomcat.

Tuy nhiên, Tomcat chỉ triển khai **một tập con các công nghệ thuộc hệ sinh thái Jakarta EE**. Nó không phải là một bản triển khai đầy đủ của Jakarta EE Platform hay Jakarta EE Web Profile. Các dịch vụ doanh nghiệp như CDI, JPA, EJB, JTA, JMS hoặc Jakarta Batch cần được cung cấp bởi thư viện, dịch vụ bên ngoài hay một application server khác.

Hiểu đúng ranh giới này giúp chọn runtime phù hợp, khai báo dependency chính xác và tránh tình huống ứng dụng biên dịch thành công nhưng thiếu dịch vụ khi chạy trên production.

## 1. Đặt Tomcat vào đúng vị trí

### Jakarta EE là một tập hợp đặc tả

Jakarta EE định nghĩa các API và quy tắc hành vi chuẩn cho ứng dụng Java phía máy chủ. Một đặc tả mô tả hợp đồng mà ứng dụng có thể sử dụng; một runtime tương thích phải cung cấp phần triển khai tương ứng để ứng dụng thực sự chạy được.

Jakarta EE được tổ chức thành các profile có phạm vi khác nhau:

| Profile | Phạm vi chính | Ví dụ công nghệ |
|---|---|---|
| **Core Profile** | Nền tảng tối thiểu cho các ứng dụng dịch vụ | Dependency Injection Lite, Interceptors, JSON Processing, JSON Binding, RESTful Web Services |
| **Web Profile** | Core Profile cộng các dịch vụ thường dùng trong ứng dụng web | Servlet, Pages, WebSocket, CDI, Persistence, Transactions, Validation, Security, Faces, Concurrency |
| **Platform** | Toàn bộ các dịch vụ của Web Profile và các dịch vụ doanh nghiệp mở rộng | Enterprise Beans, Messaging, Mail, Batch, Connectors, XML Web Services |

Các profile này là những tập hợp đặc tả có quan hệ bao hàm. Chúng không phải ba tên gọi khác nhau cho cùng một máy chủ. Một runtime có thể hỗ trợ một số đặc tả mà không triển khai toàn bộ một profile.

Tomcat nằm ở lớp web container. Apache mô tả Tomcat là một triển khai mã nguồn mở của **một phần** các công nghệ Jakarta EE. Trọng tâm của nó là Servlet và các công nghệ web liên quan. Vì vậy, việc một ứng dụng chạy được Servlet trên Tomcat không đồng nghĩa ứng dụng đó có sẵn mọi dịch vụ trong Jakarta EE.

### Phân biệt HTTP server, servlet container và application server

Ba khái niệm này có vùng chức năng giao nhau nhưng không đồng nghĩa:

- **HTTP server** nhận kết nối HTTP, xử lý giao thức và có thể trả về tài nguyên tĩnh như HTML, CSS, JavaScript hoặc hình ảnh.
- **Servlet container** bổ sung môi trường thực thi ứng dụng web Java: nạp ứng dụng, tạo servlet, gọi các phương thức vòng đời, quản lý request/response, filter, listener, session và một số dịch vụ web tiêu chuẩn.
- **Application server** thường cung cấp servlet container cùng nhiều dịch vụ doanh nghiệp khác như CDI, JPA, EJB, JTA, JMS, quản lý tài nguyên và tích hợp hệ thống.

Tomcat có connector để nhận HTTP và có thể phục vụ tài nguyên tĩnh, nhưng điểm cốt lõi của nó là servlet container. Nó cung cấp nhiều chức năng hơn một HTTP server thuần túy, đồng thời có phạm vi hẹp hơn một Jakarta EE application server đầy đủ.

## 2. Những gì Tomcat cung cấp

### 2.1. Môi trường thực thi Servlet

Servlet là nền tảng của mô hình ứng dụng web Java truyền thống. Tomcat triển khai Servlet API và quản lý vòng đời của các thành phần web trong một ứng dụng.

Khi một ứng dụng web được triển khai, Tomcat đọc cấu hình, tạo web application context, nạp các lớp cần thiết và khởi tạo các thành phần được khai báo. Khi có request phù hợp, container tìm servlet đích, áp dụng filter chain rồi gọi servlet để xử lý request và tạo response.

Các khả năng tiêu biểu gồm:

- `HttpServlet`, `HttpServletRequest` và `HttpServletResponse` để xử lý HTTP request/response.
- `Filter` để kiểm tra, bổ sung hoặc biến đổi request/response trước và sau servlet, ví dụ ghi log, kiểm tra header hoặc áp dụng bộ lọc bảo mật.
- `ServletContextListener` và các listener khác để nhận sự kiện trong vòng đời ứng dụng, session hoặc request.
- URL mapping bằng annotation như `@WebServlet`, `@WebFilter`, `@WebListener`, hoặc bằng `web.xml`.
- Request dispatching, multipart upload, asynchronous processing và quản lý session theo phạm vi mà phiên bản Servlet tương ứng quy định.
- Container-managed security cơ bản thông qua cấu hình constraint, role và cơ chế xác thực được container hỗ trợ.

Ví dụ một servlet tối giản:

```java
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;

@WebServlet("/hello")
public class HelloServlet extends HttpServlet {
    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response) throws IOException {
        response.setContentType("text/plain;charset=UTF-8");
        response.getWriter().println("Hello from Tomcat");
    }
}
```

Ứng dụng không tự tạo một HTTP server riêng. Tomcat tạo và quản lý servlet, sau đó gọi `doGet` khi request khớp với đường dẫn `/hello`. Servlet chỉ tập trung vào xử lý nghiệp vụ của request.

### 2.2. JSP, Expression Language và Jasper

Tomcat hỗ trợ Jakarta Server Pages (JSP, trước đây thường được gọi là JavaServer Pages) và Expression Language (EL). JSP cho phép xây dựng nội dung HTML phía máy chủ với dữ liệu từ ứng dụng; EL giúp truy cập giá trị trong các scope và biểu thức mà không phải viết nhiều mã Java trực tiếp trong trang.

Tomcat sử dụng **Jasper** làm JSP engine. Jasper dịch JSP thành mã Java, biên dịch thành class rồi để container thực thi. Quá trình này thường được kích hoạt tự động khi trang cần được xử lý lần đầu hoặc khi nội dung JSP thay đổi.

Một số điểm cần phân biệt:

- JSP/Pages và EL là những công nghệ Tomcat hỗ trợ.
- JSTL (Jakarta Standard Tag Library) là thư viện tag riêng. Nếu ứng dụng cần dùng JSTL, hãy khai báo implementation tương thích trong dependency của ứng dụng; không nên mặc định mọi bản phân phối Tomcat đều đã đóng gói thư viện này.
- JSP là công nghệ giao diện phía máy chủ. Việc Tomcat hỗ trợ JSP không có nghĩa nó cung cấp các framework giao diện khác như Jakarta Faces.

### 2.3. WebSocket

Tomcat hỗ trợ Jakarta WebSocket để ứng dụng thiết lập kết nối hai chiều giữa client và server. Sau bước HTTP handshake, hai phía có thể trao đổi các message qua kết nối WebSocket đang mở.

WebSocket phù hợp với các chức năng như thông báo trực tiếp, trạng thái tiến trình, bảng điều khiển cập nhật liên tục hoặc chat. Tomcat cung cấp endpoint runtime và quản lý kết nối theo đặc tả WebSocket của phiên bản tương ứng. Logic nghiệp vụ, lưu trữ tin nhắn, phân phối sự kiện giữa nhiều instance và cơ chế message broker vẫn thuộc trách nhiệm của ứng dụng hoặc hệ thống tích hợp.

### 2.4. Connector và xử lý kết nối

Tomcat có thể lắng nghe kết nối từ client thông qua các connector. Lớp **Coyote** đảm nhiệm phần kết nối và giao thức; connector chuyển request đã được phân tích vào hệ thống xử lý ứng dụng của Tomcat.

Tùy phiên bản và cấu hình, Tomcat hỗ trợ các khả năng như:

- HTTP/1.1 và HTTP/2.
- TLS để mã hóa kết nối HTTPS.
- AJP để tích hợp với một số web server hoặc proxy thông qua connector tương ứng.
- Nhiều connector, cổng lắng nghe và cấu hình virtual host.
- Giới hạn kích thước request, timeout, số kết nối và các tham số liên quan đến xử lý I/O.

Có connector không có nghĩa Tomcat tự động trở thành một hệ thống edge hoàn chỉnh. Cân bằng tải, CDN, WAF, quản lý chứng thư tập trung, rate limiting ở biên và định tuyến giữa nhiều dịch vụ thường do reverse proxy, load balancer hoặc nền tảng hạ tầng đảm nhiệm.

### 2.5. Session và trạng thái ứng dụng web

Tomcat triển khai cơ chế `HttpSession` để ứng dụng lưu trạng thái gắn với một phiên người dùng. Container có thể liên kết session với client thông qua cookie; URL rewriting là cơ chế dự phòng trong những trường hợp cấu hình cho phép.

Tomcat có các tùy chọn quản lý và lưu session, bao gồm một số cơ chế persistence và clustering. Tuy nhiên, session trong bộ nhớ của một instance không tự động được chia sẻ cho mọi instance khác. Khi triển khai nhiều node, đội vận hành phải chọn chiến lược phù hợp: sticky session, cơ chế replication được cấu hình, kho session bên ngoài hoặc thiết kế ứng dụng giảm phụ thuộc vào session phía server.

Không nên coi `HttpSession` là kho dữ liệu bền vững. Dữ liệu nghiệp vụ quan trọng cần được lưu trong database hoặc hệ thống lưu trữ phù hợp.

### 2.6. Authentication, authorization và ranh giới bảo mật

Tomcat hỗ trợ các cơ chế bảo mật ở tầng web container. Ứng dụng có thể khai báo security constraint, role và cách xác thực; Tomcat dùng các thành phần như Realm và Authenticator để kiểm tra danh tính, thông tin xác thực và quyền truy cập theo cấu hình.

Tomcat cũng hỗ trợ đặc tả Jakarta Authentication (trước đây gắn với tên JASPIC) theo phiên bản tương ứng. Đây là SPI ở mức thấp để tích hợp cơ chế xác thực. Nó không đồng nghĩa Tomcat triển khai toàn bộ Jakarta Security hoặc cung cấp sẵn mọi chính sách bảo mật doanh nghiệp.

Trong thực tế, ứng dụng thường cần kết hợp nhiều lớp:

- HTTPS/TLS để bảo vệ dữ liệu trên đường truyền.
- Xác thực người dùng qua hệ thống định danh, chẳng hạn LDAP hoặc Identity Provider.
- Authorization ở tầng nghiệp vụ để quyết định người dùng có được thực hiện một hành động cụ thể hay không.
- CSRF protection, kiểm tra input, quản lý secret, audit và các chính sách bảo mật khác ở tầng ứng dụng hoặc hạ tầng.

Tomcat cung cấp nền tảng container để tích hợp và thực thi một phần các chính sách đó; nó không tự thay thế toàn bộ hệ thống IAM hay logic phân quyền của ứng dụng.

### 2.7. JNDI, resource và connection pool

Tomcat có dịch vụ naming/JNDI để ứng dụng tra cứu tài nguyên đã được cấu hình. Một trường hợp phổ biến là đăng ký JDBC `DataSource` dưới một tên JNDI, sau đó ứng dụng tra cứu để lấy connection.

Ví dụ tra cứu một `DataSource`:

```java
import javax.naming.InitialContext;
import javax.sql.DataSource;
import java.sql.Connection;

InitialContext context = new InitialContext();
DataSource dataSource = (DataSource) context.lookup(
        "java:comp/env/jdbc/AppDB");

try (Connection connection = dataSource.getConnection()) {
    // Thực hiện truy vấn JDBC.
}
```

Tên `jdbc/AppDB` phải được cấu hình và ánh xạ đúng với resource của ứng dụng trong Tomcat. Ví dụ trên chỉ lấy JDBC connection. Nó không tự tạo `EntityManager`, không cung cấp JPA provider và cũng không tạo transaction manager JTA.

`javax.naming` và `javax.sql` thuộc Java SE nên vẫn giữ tiền tố `javax` trong ứng dụng chạy trên Tomcat 10/11. Việc chuyển từ Java EE sang Jakarta EE đổi namespace của các API Jakarta, không đổi tất cả package bắt đầu bằng `javax`.

Tomcat có thể quản lý connection pool cho một `DataSource` đã cấu hình. Connection pool giúp tái sử dụng kết nối và giới hạn số kết nối đồng thời; database driver, database server, schema và logic truy cập dữ liệu vẫn cần được cung cấp riêng.

### 2.8. Triển khai, classloader và vận hành

Tomcat hỗ trợ triển khai ứng dụng web dưới dạng WAR hoặc thư mục ứng dụng đã giải nén. Mỗi ứng dụng có context và classloader riêng theo quy tắc của Tomcat. Việc cô lập classloader giúp nhiều ứng dụng có thể dùng các phiên bản thư viện khác nhau trong một số giới hạn, nhưng không xóa bỏ mọi xung đột tài nguyên hoặc xung đột thư viện.

Tomcat còn cung cấp các khả năng vận hành như:

- Cấu hình server, service, engine, host, connector và context.
- Access log và hệ thống logging của container.
- JMX để quan sát và quản lý các thành phần được expose.
- Các công cụ quản trị như Manager App khi được cài đặt và cấu hình.
- Cấu hình TLS, giới hạn tài nguyên, thread pool, timeout và các tham số hiệu năng.
- Cơ chế lifecycle để khởi động, dừng, triển khai lại hoặc gỡ ứng dụng.

Đây là các chức năng của runtime Tomcat. Chúng không biến Tomcat thành một nền tảng cung cấp toàn bộ dịch vụ nghiệp vụ như hàng đợi tin nhắn, transaction phân tán hay batch scheduler.

### 2.9. Bản đồ nhanh các năng lực tích hợp

| Năng lực | Tomcat cung cấp | Ghi chú |
|---|---|---|
| HTTP connector và TLS | Có | Cần cấu hình connector, chứng thư và chính sách triển khai |
| Servlet, Filter, Listener | Có | Nền tảng chính của Tomcat |
| JSP/Pages và EL | Có | Jasper xử lý JSP |
| WebSocket | Có | Theo phiên bản WebSocket tương ứng |
| `HttpSession` | Có | Quản lý session; chia sẻ giữa node cần cấu hình thêm |
| Container-managed web security | Có, trong phạm vi container | Realm, role, security constraint và cơ chế xác thực được hỗ trợ |
| JNDI và JDBC `DataSource` | Có | Cần khai báo resource; không đồng nghĩa có JPA/JTA |
| Logging, JMX, access log | Có | Cần bật và cấu hình theo môi trường |
| CDI, JPA, EJB, JMS, JTA | Không có sẵn trong Tomcat core | Cần implementation hoặc runtime khác |
| JAX-RS, JAX-WS, Faces, Batch | Không có sẵn trong Tomcat core | Có thể tích hợp thư viện phù hợp cho từng công nghệ |

## 3. Những dịch vụ Jakarta EE Tomcat không cung cấp đầy đủ

Điểm quan trọng là phân biệt **API có thể được thêm vào classpath** với **dịch vụ runtime đã được triển khai**. Một file JAR chứa interface và annotation chỉ giúp mã nguồn biên dịch. Để ứng dụng chạy, phải có implementation thực hiện hợp đồng đó và cung cấp các dịch vụ container mà đặc tả yêu cầu.

### 3.1. CDI và Dependency Injection

CDI (Contexts and Dependency Injection) quản lý bean, scope, injection, event, interceptor và các ngữ cảnh gắn với vòng đời ứng dụng. Tomcat không tích hợp sẵn một CDI container trong Tomcat core.

Do đó, khai báo `@Inject` trong ứng dụng Servlet thuần không tự động khiến Tomcat tìm và khởi tạo bean CDI. Nếu ứng dụng cần CDI, cần tích hợp một implementation như Weld và cấu hình nó theo hướng dẫn tương thích với phiên bản Tomcat/Jakarta EE đang dùng. Một lựa chọn khác là dùng framework có cơ chế dependency injection riêng, chẳng hạn Spring.

### 3.2. Jakarta Persistence (JPA)

JPA định nghĩa cách ánh xạ object Java với dữ liệu quan hệ, quản lý entity, persistence context, query và `EntityManager`. Tomcat không cung cấp JPA provider mặc định.

Ứng dụng muốn dùng JPA phải chọn implementation, ví dụ Hibernate ORM hoặc EclipseLink, khai báo API và provider tương thích, cấu hình persistence unit, JDBC driver và database. Ứng dụng cũng phải quyết định cách quản lý transaction. Việc Tomcat có thể cấp JDBC `DataSource` qua JNDI không có nghĩa Tomcat đã cung cấp JPA.

### 3.3. Enterprise Beans (EJB)

EJB cung cấp mô hình component doanh nghiệp với các dịch vụ container như session bean, message-driven bean, timer và các hành vi liên quan đến transaction hoặc concurrency theo đặc tả.

Tomcat không có EJB container. Một ứng dụng gọi `@Stateless`, `@Stateful` hoặc dựa vào EJB timer không thể kỳ vọng các annotation đó được Tomcat xử lý như trong một Jakarta EE application server. Nếu cần EJB, hãy chọn runtime có EJB container hoặc thiết kế lại bằng framework và dịch vụ phù hợp.

### 3.4. Jakarta Transactions (JTA)

JTA định nghĩa API và hợp đồng cho quản lý transaction, bao gồm khả năng phối hợp transaction giữa nhiều tài nguyên trong môi trường hỗ trợ tương ứng. Tomcat không cung cấp transaction manager JTA đầy đủ.

JDBC vẫn có thể dùng transaction cục bộ thông qua `Connection.setAutoCommit(false)`, `commit()` và `rollback()`. Đây là transaction của một connection/database, không nên nhầm với transaction được điều phối bởi JTA giữa nhiều resource. Nếu ứng dụng cần JTA, cần transaction manager tương thích hoặc application server cung cấp dịch vụ đó.

### 3.5. Jakarta Messaging (JMS)

JMS định nghĩa API gửi và nhận message qua destination như queue hoặc topic. Tomcat không phải message broker và không tích hợp sẵn JMS provider.

Ứng dụng cần messaging phải kết nối tới broker hoặc dịch vụ messaging bên ngoài, chẳng hạn Apache ActiveMQ Artemis hoặc một nền tảng message broker khác. Việc thêm JMS API vào dependency chỉ cung cấp kiểu dữ liệu và interface để biên dịch; vẫn cần provider, connection factory, destination và cấu hình kết nối.

### 3.6. REST, SOAP và các framework web cấp cao

Tomcat xử lý request thông qua Servlet API, nhưng không tự cung cấp đầy đủ các implementation sau:

- **Jakarta RESTful Web Services (JAX-RS):** cần framework như Jersey hoặc RESTEasy nếu muốn triển khai resource theo chuẩn JAX-RS.
- **Jakarta XML Web Services (JAX-WS):** cần implementation phù hợp nếu ứng dụng cần SOAP web service.
- **Jakarta Faces:** cần implementation Faces như Mojarra hoặc MyFaces.
- **Jakarta Validation:** cần implementation Bean Validation, ví dụ Hibernate Validator, cùng cấu hình tích hợp phù hợp.

Điều này không có nghĩa Tomcat không thể chạy REST API. Ứng dụng có thể viết endpoint bằng Servlet, dùng Spring MVC/Spring Web, hoặc triển khai JAX-RS bằng thư viện bổ sung. Khác biệt nằm ở việc framework hay thư viện nào cung cấp chức năng đó và ai chịu trách nhiệm cấu hình, lifecycle, injection và các dịch vụ phụ trợ.

### 3.7. Các dịch vụ doanh nghiệp khác

Tomcat core cũng không phải implementation mặc định cho nhiều dịch vụ khác trong Jakarta EE, ví dụ:

- **Jakarta Batch:** mô hình và runtime quản lý batch job.
- **Jakarta Concurrency:** các dịch vụ concurrency được quản lý trong môi trường Jakarta EE.
- **Jakarta Mail:** API và implementation gửi/nhận email.
- **Jakarta Connectors:** kiến trúc kết nối hệ thống thông tin doanh nghiệp.
- **Jakarta JSON Processing và JSON Binding:** API xử lý và ánh xạ JSON theo đặc tả tương ứng.
- **Jakarta Security:** API bảo mật ở mức cao hơn; các chức năng xác thực của Servlet container không đồng nghĩa với một implementation Jakarta Security đầy đủ.

Các thư viện hoặc dịch vụ bên ngoài có thể bổ sung nhiều năng lực này. Khi tích hợp, cần kiểm tra phiên bản API, implementation, namespace `jakarta.*`, cách khởi tạo và cách đóng tài nguyên khi ứng dụng dừng.

## 4. Vì sao thêm dependency không biến Tomcat thành Jakarta EE server?

Maven hoặc Gradle có thể tải một API JAR để trình biên dịch nhận diện class, interface và annotation. Điều đó chỉ chứng minh dependency có mặt trong quá trình biên dịch; nó chưa chứng minh runtime có implementation.

Ví dụ, một dự án có thể biên dịch thành công khi khai báo `jakarta.persistence-api`. Nhưng nếu không có JPA provider, ứng dụng sẽ không có implementation để tạo `EntityManagerFactory`, quản lý persistence context hoặc thực thi query. Lỗi có thể xuất hiện lúc khởi động hoặc khi code lần đầu gọi API.

Tương tự, khai báo `jakarta.enterprise.cdi-api` không tự tạo CDI container. Một API JAX-RS không tự đăng ký resource endpoint nếu không có implementation và cơ chế tích hợp với Servlet container.

Với API mà Tomcat đã cung cấp, chẳng hạn Servlet API, dependency thường được khai báo ở scope `provided` để ứng dụng biên dịch được nhưng WAR không đóng gói lại API do container quản lý:

```xml
<dependency>
    <groupId>jakarta.servlet</groupId>
    <artifactId>jakarta.servlet-api</artifactId>
    <version>6.1.0</version>
    <scope>provided</scope>
</dependency>
```

Ví dụ này phù hợp với Tomcat 11. Với Tomcat 10.1, cần dùng Servlet API 6.0 tương ứng; với Tomcat 9, ứng dụng dùng namespace `javax.servlet` và Servlet API 4.0. Luôn đối chiếu phiên bản API với phiên bản container mục tiêu.

Không nên thêm toàn bộ `jakarta.jakartaee-api` rồi cho rằng Tomcat sẽ triển khai mọi API trong đó. Một umbrella API có thể giúp mã nguồn tham chiếu nhiều kiểu dữ liệu, nhưng Tomcat vẫn chỉ cung cấp những implementation thuộc phạm vi của nó. Những API không có implementation sẽ vẫn thiếu ở runtime.

## 5. Phiên bản Tomcat và namespace `javax`/`jakarta`

Phạm vi đặc tả phụ thuộc phiên bản Tomcat. Các nhánh đang được Apache công bố hỗ trợ có thể tóm tắt như sau:

| Nhánh Tomcat | Servlet | Pages/JSP | EL | WebSocket | Java tối thiểu | Namespace chính |
|---|---:|---:|---:|---:|---:|---|
| 9.0.x | 4.0 | 2.3 | 3.0 | 1.1 | 8 | `javax.*` |
| 10.1.x | 6.0 | 3.1 | 5.0 | 2.1 | 11 | `jakarta.*` |
| 11.0.x | 6.1 | 4.0 | 6.0 | 2.2 | 17 | `jakarta.*` |

Tomcat 10 là mốc chuyển đổi quan trọng từ Java EE sang Jakarta EE: nhiều package API đổi tiền tố từ `javax.*` sang `jakarta.*`. Vì vậy, ứng dụng biên dịch cho Tomcat 9 không thể chỉ đổi cấu hình deploy để chạy nguyên trạng trên Tomcat 10/11; thường phải migrate dependency, import, descriptor và thư viện liên quan. Chiều ngược lại cũng vậy: ứng dụng dùng `jakarta.servlet.*` không chạy trực tiếp trên Tomcat 9.

Khi chọn phiên bản, hãy kiểm tra đồng thời:

1. Phiên bản Java mà runtime yêu cầu.
2. Phiên bản Servlet, Pages, EL và WebSocket mà ứng dụng sử dụng.
3. Namespace `javax.*` hay `jakarta.*` của source code và các thư viện.
4. Phiên bản của framework, JDBC driver và các implementation bổ sung.
5. Chính sách hỗ trợ và vòng đời của nhánh Tomcat đang triển khai.

Không nên chọn phiên bản chỉ vì máy phát triển đang chạy được ứng dụng. Runtime ở production phải đáp ứng cùng bộ yêu cầu tương thích.

## 6. Bổ sung dịch vụ còn thiếu khi vẫn muốn dùng Tomcat

Tomcat có thể là nền tảng phù hợp ngay cả khi ứng dụng cần nhiều chức năng hơn Servlet. Điều quan trọng là xác định rõ thành phần nào cung cấp từng dịch vụ và kiểm tra khả năng tích hợp.

| Nhu cầu | Hướng bổ sung thường gặp | Điều cần kiểm tra |
|---|---|---|
| Dependency injection và bean lifecycle | Spring hoặc CDI implementation như Weld | Cách khởi tạo container, scope và shutdown |
| ORM/JPA | Hibernate ORM hoặc EclipseLink | Phiên bản Jakarta Persistence, JDBC driver, persistence unit |
| REST API | Spring MVC, Jersey hoặc RESTEasy | Servlet integration, JSON provider và exception mapping |
| Bean Validation | Hibernate Validator | Phiên bản Jakarta Validation và EL provider nếu cần |
| Transaction phân tán | Transaction manager JTA tương thích | Resource enlistment, recovery và cấu hình datasource |
| Messaging | JMS provider và broker bên ngoài | Connection factory, destination, credentials và retry |
| SOAP web service | JAX-WS implementation như Apache CXF | Runtime dependency, endpoint publishing và TLS |
| Email | Jakarta Mail implementation và SMTP server | TLS, authentication, secret và giới hạn gửi |

Không phải mọi ứng dụng đều cần các dịch vụ trên. Với một ứng dụng Spring MVC dùng JDBC, Tomcat cùng JDBC pool và database có thể đã đủ. Nếu ứng dụng cần CDI, JPA, JTA và JMS tích hợp sâu, việc tự ghép nhiều implementation có thể làm tăng chi phí cấu hình và vận hành; một Jakarta EE application server có thể là lựa chọn đơn giản hơn.

Khi tích hợp thư viện vào Tomcat, nên xác định rõ:

- API và implementation nào nằm trong `WEB-INF/lib`, API nào do container cung cấp.
- Phiên bản implementation có tương thích với Jakarta namespace và Servlet version của Tomcat không.
- Ai tạo, quản lý và đóng các tài nguyên như thread pool, scheduler, connection pool, entity manager factory và message consumer.
- Các dịch vụ cần cấu hình ở cấp ứng dụng, cấp Tomcat hay cấp hạ tầng.
- Cách triển khai nhiều instance, lưu session, quản lý secret, giám sát và phục hồi sau lỗi.

Đặc biệt, tránh đóng gói trùng API do container quản lý với một phiên bản khác trong WAR. Xung đột classloader có thể gây `ClassCastException`, `NoSuchMethodError`, `LinkageError` hoặc lỗi khó tái hiện khi triển khai.

## 7. Chọn Tomcat hay Jakarta EE application server?

Tomcat thường phù hợp khi:

- Ứng dụng chủ yếu dùng Servlet, JSP, WebSocket hoặc framework web chạy trên Servlet.
- Các dịch vụ còn lại đã được framework hoặc hệ thống bên ngoài cung cấp.
- Đội phát triển muốn runtime gọn, cấu hình rõ và tự quản lý từng thành phần cần thiết.
- Ứng dụng được thiết kế theo hướng stateless, tích hợp database và các dịch vụ qua giao thức rõ ràng.

Một Jakarta EE application server thường phù hợp hơn khi:

- Ứng dụng phụ thuộc nhiều vào CDI, EJB, JPA, JTA, JMS hoặc các dịch vụ nền tảng khác.
- Cần môi trường chuẩn hóa cung cấp nhiều dịch vụ theo cùng một bộ profile.
- Ứng dụng cũ được phát triển và kiểm thử cho một application server cụ thể.
- Chi phí tự tích hợp, quản lý phiên bản và vận hành từng implementation trên Tomcat cao hơn lợi ích của runtime gọn.

Không có lựa chọn nào tốt cho mọi hệ thống. Hãy bắt đầu từ các API mà mã nguồn thực sự sử dụng, các dịch vụ cần ở runtime và cách hệ thống được vận hành. Nếu ứng dụng chỉ cần Servlet và JDBC, chọn một application server đầy đủ có thể làm tăng số thành phần phải quản lý. Ngược lại, nếu ứng dụng kỳ vọng EJB, CDI và JTA nhưng lại triển khai trên Tomcat thuần, nhóm vận hành sẽ phải tự bổ sung nhiều phần còn thiếu.

## 8. Quy trình kiểm tra trước khi triển khai

Trước khi đưa WAR lên Tomcat, có thể dùng checklist sau:

1. **Liệt kê API ứng dụng sử dụng.** Tìm các package `jakarta.*` hoặc `javax.*` và các framework chính trong dependency tree.
2. **Đối chiếu với năng lực Tomcat.** Xác định API nào được container cung cấp và API nào cần implementation riêng.
3. **Kiểm tra phiên bản.** So khớp Java, Tomcat, Servlet, Pages, EL, WebSocket và phiên bản framework.
4. **Kiểm tra dependency scope.** API do container quản lý thường dùng `provided`; implementation ứng dụng tự mang theo phải được đóng gói hoặc cung cấp ở vị trí đã cấu hình.
5. **Kiểm tra tài nguyên.** Xác minh JNDI resource, datasource, credentials, TLS, external service và giới hạn kết nối.
6. **Kiểm tra hành vi lúc khởi động và shutdown.** Đảm bảo framework được khởi tạo, thread và connection được giải phóng, không có lỗi classloader.
7. **Kiểm thử trên đúng runtime production.** Chạy thử WAR với cùng nhánh Tomcat, Java và cấu hình quan trọng trước khi phát hành.

Một dấu hiệu thường gặp của việc nhầm lẫn phạm vi là ứng dụng chạy được trong IDE hoặc trên một server đầy đủ, nhưng lỗi khi chuyển sang Tomcat. Nguyên nhân thường là môi trường đầu tiên đã cung cấp CDI/JPA/JTA hoặc một thư viện mà Tomcat không có. Vì vậy, kiểm thử trên đúng runtime đích là bước bắt buộc.

## 9. Kết luận

Tomcat cung cấp môi trường web Java tập trung vào Servlet: connector, vòng đời ứng dụng, Servlet, JSP/EL, WebSocket, session, bảo mật ở tầng web container, JNDI resource và công cụ vận hành. Những năng lực này đủ cho nhiều ứng dụng web, đặc biệt khi kết hợp với framework như Spring và các dịch vụ hạ tầng bên ngoài.

Tomcat không phải bản triển khai đầy đủ của Jakarta EE. Các dịch vụ như CDI, JPA, EJB, JTA, JMS, JAX-RS, JAX-WS, Faces, Batch hay Mail cần implementation và cấu hình riêng, hoặc cần một application server cung cấp chúng. Hãy phân biệt API dùng để biên dịch với implementation thực sự có mặt khi chạy, đồng thời đối chiếu phiên bản Tomcat với namespace `javax.*`/`jakarta.*` của ứng dụng.

## Tài liệu tham khảo

- [Apache Tomcat – Which Version Do I Want?](https://tomcat.apache.org/whichversion): bảng ánh xạ phiên bản Tomcat với các đặc tả được hỗ trợ và phiên bản Java tối thiểu.
- [Apache Tomcat 11 Documentation](https://tomcat.apache.org/tomcat-11.0-doc/): tài liệu cấu hình, connector, web application, monitoring, logging và các tính năng của Tomcat 11.
- [Jakarta EE Tutorial – Overview](https://jakarta.ee/learn/docs/jakartaee-tutorial/current/intro/overview/overview.html): tổng quan các dịch vụ và profile của Jakarta EE.
- [Jakarta EE Platform Guide](https://jakarta.ee/learn/specification-guides/jakarta-ee-platform/): phạm vi Core Profile, Web Profile và Platform.
