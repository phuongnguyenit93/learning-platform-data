# Apache Tomcat là gì và vai trò trong ứng dụng Java web

## 1. Mục tiêu bài học

Sau bài này, người học có thể:

- Giải thích Apache Tomcat là gì, Tomcat giải quyết phần việc nào trong một ứng dụng Java web và Tomcat khác gì với web server hoặc application server đầy đủ.
- Mô tả đường đi của một HTTP request qua Connector và các thành phần trong Catalina.
- Hiểu vòng đời của Servlet, cách Tomcat triển khai một ứng dụng WAR, cách cô lập classloader và quản lý HTTP session.
- Nhận biết những điểm cấu hình thường gặp khi kết nối cơ sở dữ liệu, bật TLS, ghi log, giám sát và xử lý sự cố.

## 2. Apache Tomcat là gì?

**Apache Tomcat** là phần mềm mã nguồn mở của Apache Software Foundation, cung cấp môi trường chạy ứng dụng web Java dựa trên các đặc tả Servlet và những công nghệ web liên quan. Tomcat nhận yêu cầu từ client, tạo đối tượng request và response theo Servlet API, gọi mã ứng dụng, sau đó gửi kết quả HTTP trở lại client.

Một ứng dụng Java web thường chứa các thành phần như Servlet, Filter, Listener, trang JSP, tài nguyên tĩnh và thư viện phụ thuộc. Tomcat cung cấp runtime để nạp những thành phần đó, quản lý vòng đời của chúng và kết nối chúng với giao thức HTTP.

Tomcat thường được gọi là **servlet container** hoặc **web container**. Từ “container” ở đây chỉ môi trường quản lý ứng dụng web: container tạo và quản lý Servlet, áp dụng cấu hình URL mapping, gọi Filter, quản lý session và cung cấp các dịch vụ mà Servlet API quy định.

Tomcat cũng có HTTP Connector nên có thể trực tiếp nhận HTTP request và phục vụ tài nguyên tĩnh. Trong hệ thống production, nó thường đứng sau một reverse proxy hoặc load balancer như Apache HTTP Server, Nginx hay một thiết bị cân bằng tải. Lớp phía trước có thể đảm nhiệm việc kết thúc TLS, cân bằng tải, cache hoặc định tuyến; Tomcat tập trung chạy ứng dụng Java.

### 2.1. Tomcat cung cấp những gì?

Tùy phiên bản Tomcat, bộ tính năng thường bao gồm:

| Thành phần hoặc đặc tả | Vai trò |
|---|---|
| Servlet | Mô hình xử lý request và response HTTP trong ứng dụng Java web |
| Jakarta Server Pages (JSP) | Biên dịch và thực thi trang JSP thành Servlet |
| Expression Language (EL) | Truy cập dữ liệu và biểu thức trong trang web |
| WebSocket | Duy trì kết nối hai chiều giữa client và server |
| HTTP Connector | Nhận kết nối HTTP/HTTPS và chuyển request vào container |
| JNDI và Resource | Cung cấp cách tra cứu tài nguyên như DataSource |
| Session Manager | Tạo, lưu trữ, hết hạn và quản lý HTTP session |

Phiên bản Tomcat quyết định phiên bản đặc tả mà nó triển khai. Khi chọn Tomcat, cần đối chiếu phiên bản Servlet/Jakarta Servlet với framework và thư viện của ứng dụng. Một điểm tương thích quan trọng là namespace API: Tomcat 9 thuộc thế hệ sử dụng gói **javax.servlet**, trong khi Tomcat 10 trở đi sử dụng **jakarta.servlet**. Một ứng dụng biên dịch cho namespace cũ thường cần được chuyển đổi hoặc biên dịch lại trước khi chạy trên thế hệ mới.

### 2.2. Tomcat không phải là gì?

Tomcat không phải một máy chủ ứng dụng Jakarta EE đầy đủ. Nó tập trung vào công nghệ web như Servlet, JSP và WebSocket; không cung cấp toàn bộ các dịch vụ enterprise như EJB container hay một bộ triển khai đầy đủ cho mọi đặc tả Jakarta EE. Nếu ứng dụng cần các dịch vụ đó, cần chọn application server phù hợp hoặc bổ sung những thành phần tương ứng.

Tomcat cũng không thay thế JVM. JVM thực thi bytecode Java; Tomcat chạy bên trong JVM và cung cấp môi trường web cho ứng dụng. Một tiến trình Tomcat có thể chạy nhiều web application, nhưng các ứng dụng vẫn dùng chung tài nguyên tiến trình như CPU, bộ nhớ heap và một phần cấu hình JVM.

## 3. Tomcat nằm ở đâu trong kiến trúc ứng dụng Java web?

Một luồng triển khai phổ biến có dạng:

~~~mermaid
flowchart LR
    C[Browser hoặc API client] --> P[Reverse proxy / Load balancer]
    P --> T[Tomcat Connector]
    T --> A[Java web application]
    A --> D[(Database hoặc dịch vụ khác)]
    A --> T
    T --> P
    P --> C
~~~

Trong mô hình này:

- **Client** gửi HTTP request, chẳng hạn mở trang web hoặc gọi REST API.
- **Reverse proxy/load balancer** có thể định tuyến request đến một trong nhiều node Tomcat, kết thúc TLS và áp dụng chính sách mạng.
- **Tomcat** tiếp nhận giao thức, ánh xạ request đến web application và điều phối Servlet.
- **Ứng dụng Java** thực hiện nghiệp vụ, có thể gọi database hoặc dịch vụ bên ngoài.
- **Response** đi ngược lại qua các lớp để trả về client.

Tomcat có thể chạy độc lập mà không cần reverse proxy. Tuy nhiên, khi triển khai production, đặt một lớp proxy phía trước thường giúp quản lý chứng chỉ, giới hạn lưu lượng và phân phối tải tập trung hơn. Nếu proxy chuyển tiếp thông tin host, scheme hoặc địa chỉ client, Tomcat phải được cấu hình để chỉ tin các proxy nằm trong ranh giới mạng đã xác định.

### 3.1. Tomcat và web server truyền thống

Apache HTTP Server hoặc Nginx thường được dùng để phục vụ nội dung tĩnh, reverse proxy và xử lý kết nối ở lớp biên. Tomcat có thể phục vụ file tĩnh, nhưng điểm mạnh của nó là chạy mã Java theo mô hình Servlet.

Hai loại máy chủ có thể kết hợp:

| Nhu cầu | Thành phần thường đảm nhiệm |
|---|---|
| Chạy Servlet, Filter, JSP và WebSocket | Tomcat |
| Kết thúc TLS tại lớp biên | Reverse proxy hoặc Tomcat |
| Cân bằng tải giữa nhiều instance | Load balancer hoặc reverse proxy |
| Xử lý nghiệp vụ Java | Ứng dụng chạy trong Tomcat |
| Lưu dữ liệu bền vững | Database hoặc hệ thống lưu trữ bên ngoài |

Đây là cách phân chia trách nhiệm thường gặp, không phải giới hạn bắt buộc. Một hệ thống nhỏ vẫn có thể để Tomcat nhận kết nối trực tiếp.

## 4. Kiến trúc bên trong Tomcat

Tomcat có hai phần kiến trúc thường được nhắc đến:

- **Coyote** xử lý giao thức kết nối, đặc biệt là HTTP. Connector nhận kết nối và chuyển request đã phân tích vào container.
- **Catalina** là servlet container. Nó quản lý cấu trúc ứng dụng, ánh xạ URL, vòng đời component và việc gọi Servlet.

### 4.1. Cấu trúc Server, Service, Engine, Host, Context và Wrapper

Các đối tượng container của Catalina được tổ chức theo cây:

~~~mermaid
flowchart TD
    S[Server] --> SV[Service]
    SV --> C1[Connector HTTP]
    SV --> C2[Connector HTTPS]
    SV --> E[Engine]
    E --> H1[Host: example.com]
    E --> H2[Host: api.example.com]
    H1 --> CT1[Context: /shop]
    H1 --> CT2[Context: /admin]
    CT1 --> W1[Wrapper: Servlet A]
    CT1 --> W2[Wrapper: Servlet B]
~~~

| Thành phần | Trách nhiệm |
|---|---|
| Server | Đối tượng gốc đại diện cho một Tomcat server trong tiến trình |
| Service | Gom một hoặc nhiều Connector với một Engine |
| Connector | Lắng nghe cổng, nhận kết nối và xử lý giao thức |
| Engine | Nhận request từ Connector và chọn Host phù hợp |
| Host | Đại diện cho một virtual host, thường gắn với một tên miền |
| Context | Đại diện cho một web application, thường tương ứng với một context path |
| Wrapper | Quản lý một Servlet cụ thể trong ứng dụng |

Ví dụ, một Tomcat có thể nhận request cho shop.example.com và api.example.com. Engine chọn Host theo thông tin host của request; Host chọn Context theo đường dẫn ứng dụng; Context tiếp tục ánh xạ URL đến Servlet phù hợp.

### 4.2. Connector và luồng xử lý request

Connector là ranh giới giữa giao thức mạng và servlet container. Connector cấu hình cổng, giao thức, cơ chế xử lý I/O, timeout và giới hạn kết nối. Với HTTP/1.1, Tomcat thường dùng NIO Connector để xử lý socket theo mô hình non-blocking I/O.

Ví dụ cấu hình Connector HTTP đơn giản trong file conf/server.xml:

~~~xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    connectionTimeout="20000"
    redirectPort="8443" />
~~~

Đây là ví dụ minh họa, không phải cấu hình production dùng chung cho mọi hệ thống. Giá trị cổng, timeout, giới hạn request và cơ chế I/O cần được chọn theo môi trường, phiên bản Tomcat và đặc điểm tải.

Một request thường đi qua các bước:

1. Client mở kết nối TCP đến địa chỉ và cổng của Connector.
2. Connector đọc dữ liệu giao thức, phân tích HTTP request line, header và phần body.
3. Engine chọn Host, sau đó Host chọn Context dựa trên host name và context path.
4. Context áp dụng cấu hình bảo mật, xác thực và URL mapping.
5. Tomcat xây dựng Filter chain theo mapping; các Filter có thể kiểm tra quyền, ghi log, xử lý encoding hoặc bổ sung header.
6. Wrapper chọn Servlet đích. Nếu Servlet chưa được khởi tạo, container thực hiện khởi tạo trước khi phục vụ request.
7. Servlet xử lý request và ghi response.
8. Response được hoàn tất, mã trạng thái và header được gửi về client; tài nguyên gắn với request được giải phóng.

~~~mermaid
sequenceDiagram
    participant Client
    participant Connector
    participant Catalina
    participant Filter
    participant Servlet
    participant Service as Database / Service
    Client->>Connector: HTTP request
    Connector->>Catalina: Parsed request
    Catalina->>Filter: Match URL and run chain
    Filter->>Servlet: Continue chain
    Servlet->>Service: Execute business operation
    Service-->>Servlet: Return data
    Servlet-->>Filter: HTTP response
    Filter-->>Catalina: Final response
    Catalina-->>Connector: Response
    Connector-->>Client: HTTP response
~~~

Filter có thể kết thúc request sớm, chẳng hạn trả về 401 khi người dùng chưa xác thực. Vì vậy, không phải request nào cũng đi đến Servlet cuối cùng.

## 5. Vòng đời Servlet và tính đồng thời

Servlet có vòng đời do container quản lý:

1. **Loading và instantiation:** Tomcat nạp class và tạo instance Servlet khi cần hoặc theo cấu hình load-on-startup.
2. **Initialization:** Tomcat gọi init() một lần cho instance để ứng dụng chuẩn bị tài nguyên.
3. **Request processing:** Với mỗi request phù hợp, container gọi service(). Với HttpServlet, phương thức này phân phối đến doGet(), doPost(), doPut(), doDelete() và các phương thức HTTP tương ứng.
4. **Destruction:** Khi ứng dụng dừng hoặc Servlet bị gỡ khỏi container, Tomcat gọi destroy() để ứng dụng giải phóng tài nguyên.

Điểm cần chú ý là một instance Servlet thường phục vụ nhiều request đồng thời trên nhiều thread. Vì vậy, không nên lưu dữ liệu riêng của từng request trong field có thể bị nhiều thread cùng sửa. Dữ liệu tạm thời nên đặt trong biến cục bộ của phương thức; dữ liệu dùng chung phải có thiết kế đồng bộ hoặc cơ chế thread-safe phù hợp.

Ví dụ Servlet tối giản:

~~~java
import jakarta.servlet.ServletException;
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
            HttpServletResponse response
    ) throws ServletException, IOException {
        response.setContentType("text/plain;charset=UTF-8");
        response.getWriter().println("Hello from Tomcat");
    }
}
~~~

Ví dụ trên dùng namespace jakarta.servlet, phù hợp với các thế hệ Tomcat sử dụng Jakarta Servlet. Với ứng dụng thuộc thế hệ API cũ, import và thư viện tương ứng có thể là javax.servlet.

## 6. Triển khai ứng dụng web

### 6.1. WAR và cấu trúc web application

Ứng dụng Java web thường được đóng gói thành file WAR (Web Application Archive). Một WAR có cấu trúc thường gặp:

~~~text
shop.war
├── index.jsp
├── assets/
│   ├── app.css
│   └── app.js
└── WEB-INF/
    ├── web.xml
    ├── classes/
    │   └── com/example/...
    └── lib/
        ├── application-library.jar
        └── ...
~~~

- WEB-INF/classes chứa class và resource của ứng dụng.
- WEB-INF/lib chứa thư viện JAR riêng của ứng dụng.
- WEB-INF/web.xml là deployment descriptor; ứng dụng cũng có thể dùng annotation để khai báo Servlet, Filter và Listener.
- Nội dung bên trong WEB-INF không được truy cập trực tiếp như tài nguyên public qua URL.

Tomcat thường triển khai WAR trong thư mục ứng dụng, chẳng hạn webapps. Với cấu hình auto-deployment phù hợp, Tomcat có thể tự phát hiện WAR hoặc thư mục ứng dụng khi khởi động hay khi theo dõi thư mục triển khai. Cách triển khai thực tế cần được kiểm soát để tránh việc ghi đè hoặc tự triển khai ngoài ý muốn.

### 6.2. Context path

Tên WAR thường quyết định context path mặc định. Ví dụ, shop.war thường được truy cập dưới /shop; ROOT.war được triển khai ở context root /. Context path là một phần của URL và cần khớp với cấu hình reverse proxy, URL callback, cookie path và cấu hình của ứng dụng.

Thông tin cấu hình ứng dụng có thể được đặt trong deployment descriptor, file Context hoặc cấu hình server tùy nhu cầu. Không nên nhúng thông tin môi trường như mật khẩu database vào WAR nếu cùng một artifact được triển khai ở nhiều môi trường.

### 6.3. Cấu hình HOME và BASE

Tomcat phân biệt:

- CATALINA_HOME: thư mục cài đặt chứa binary và thư viện của Tomcat.
- CATALINA_BASE: thư mục dữ liệu cấu hình và runtime của một instance cụ thể, thường có conf, logs, webapps, temp và work.

Một bộ cài đặt có thể được dùng chung bởi nhiều instance nếu mỗi instance có CATALINA_BASE riêng. Cách tổ chức này giúp tách cấu hình, log và ứng dụng giữa các instance, nhưng vẫn cần quản lý cổng, tài nguyên JVM và quyền truy cập riêng.

## 7. Classloader và ranh giới giữa các ứng dụng

Tomcat sử dụng classloader để nạp class của nền tảng, container và từng web application. Mỗi web application có classloader riêng, nhờ đó các ứng dụng có thể dùng những phiên bản thư viện khác nhau trong nhiều trường hợp mà không xung đột trực tiếp.

Các vị trí thư viện thường gặp:

| Vị trí | Phạm vi sử dụng |
|---|---|
| Thư viện nền tảng Java | Được JVM cung cấp |
| CATALINA_HOME/lib hoặc thư viện chung tương ứng | Dùng chung trong Tomcat instance |
| WEB-INF/classes | Class riêng của một web application |
| WEB-INF/lib | JAR riêng của một web application |

Classloader của web application có quy tắc nạp class riêng; một số class thuộc Java platform và API của container phải được phân giải từ lớp cha để bảo đảm ứng dụng dùng đúng API mà container cung cấp. Vì vậy, không nên đóng gói bản sao Servlet API vào WEB-INF/lib.

Một lỗi khó hiểu có thể xuất hiện khi hai class có cùng tên đầy đủ nhưng được nạp bởi hai classloader khác nhau: JVM xem chúng là hai kiểu khác nhau. Điều này thường dẫn đến lỗi ClassCastException, LinkageError hoặc lỗi nạp class khi thư viện bị đặt đồng thời ở thư mục dùng chung và thư mục riêng của ứng dụng.

Khi redeploy, classloader cũ cần được thu hồi. Thread do ứng dụng tự tạo, ThreadLocal, JDBC driver đăng ký toàn cục, timer hoặc static reference giữ class của ứng dụng có thể ngăn classloader được giải phóng và gây rò rỉ bộ nhớ qua nhiều lần redeploy. Ứng dụng cần dừng các tác vụ nền và giải phóng tài nguyên trong lifecycle phù hợp.

## 8. HTTP session và trạng thái người dùng

HTTP là giao thức không lưu trạng thái giữa các request. Khi ứng dụng cần nhớ người dùng đã đăng nhập hoặc giữ dữ liệu của một phiên làm việc, nó thường dùng HttpSession.

Luồng cơ bản:

1. Ứng dụng gọi request.getSession() để lấy hoặc tạo session.
2. Tomcat cấp session ID và thường gửi về client qua cookie JSESSIONID.
3. Trình duyệt gửi lại cookie trong các request tiếp theo.
4. Tomcat dùng session ID để tìm dữ liệu session tương ứng.
5. Session hết hạn theo timeout hoặc được ứng dụng chủ động vô hiệu hóa.

Theo mặc định phổ biến, session được lưu trong bộ nhớ của Tomcat instance. Nếu hệ thống có nhiều node, cần thiết kế cách định tuyến và lưu session: sticky session có thể giữ một người dùng ở cùng node; cơ chế replication hoặc kho session bên ngoài có thể hỗ trợ chuyển node. Mỗi lựa chọn có chi phí vận hành và độ trễ khác nhau.

Các lưu ý bảo mật:

- Bật thuộc tính Secure cho cookie khi ứng dụng chỉ được truy cập qua HTTPS.
- Dùng HttpOnly để JavaScript phía client không đọc trực tiếp cookie session.
- Chọn SameSite phù hợp với luồng đăng nhập và tích hợp bên ngoài.
- Đổi session ID sau khi xác thực hoặc thay đổi mức quyền để giảm nguy cơ session fixation.
- Không ghi session ID, token hoặc dữ liệu nhạy cảm vào log.
- Đặt timeout phù hợp và vô hiệu hóa session khi người dùng đăng xuất.

## 9. Kết nối tài nguyên bằng JNDI

Ứng dụng thường cần kết nối database. Thay vì để từng ứng dụng tự tạo connection với thông tin kết nối được hard-code, Tomcat có thể cung cấp DataSource thông qua JNDI.

Ứng dụng tra cứu tài nguyên bằng tên logic, thường nằm dưới java:comp/env, ví dụ java:comp/env/jdbc/ShopDB. Cấu hình thực tế có thể khai báo Resource ở phạm vi Context hoặc khai báo tài nguyên dùng chung rồi liên kết vào Context bằng ResourceLink.

Mô hình này tách cấu hình kết nối khỏi mã nghiệp vụ và cho phép container quản lý connection pool. Khi cấu hình pool, cần quan tâm giới hạn kết nối, thời gian chờ lấy connection, kiểm tra connection lỗi và khả năng đóng connection khi trả về pool. Số connection tối đa phải phù hợp với giới hạn của database và số instance ứng dụng.

Thông tin đăng nhập database phải được quản lý như secret của môi trường triển khai. Hạn chế quyền database theo nhu cầu ứng dụng và tránh đưa mật khẩu vào repository hoặc artifact phát hành.

## 10. TLS, logging và giám sát

### 10.1. TLS/HTTPS

Tomcat có thể kết thúc TLS trực tiếp bằng HTTPS Connector và cấu hình chứng chỉ/keystore phù hợp. Trong kiến trúc có reverse proxy, TLS thường được kết thúc tại proxy; kết nối từ proxy đến Tomcat có thể dùng mạng nội bộ riêng hoặc TLS tiếp tùy yêu cầu bảo mật.

Khi chạy sau proxy, ứng dụng có thể cần biết scheme gốc là HTTPS, host công khai và địa chỉ client. Tomcat có thể được cấu hình để xử lý forwarded header hoặc dùng cơ chế như Remote IP Valve. Chỉ tin các header này từ proxy đáng tin cậy; nếu nhận chúng trực tiếp từ client bất kỳ, thông tin host và địa chỉ IP có thể bị giả mạo.

### 10.2. Logging

Tomcat tích hợp cơ chế logging dựa trên JULI. Các log phổ biến nằm trong thư mục logs, tùy cấu hình có thể gồm log của Catalina, Host và access log. Access log ghi lại thông tin request như thời điểm, phương thức, URI, trạng thái HTTP và thời lượng.

Khi vận hành:

- Chọn mức log phù hợp; tránh bật debug kéo dài trên production nếu chưa đánh giá tác động.
- Cấu hình xoay vòng và thời hạn lưu log để tránh đầy đĩa.
- Đồng bộ thời gian giữa các node để đối chiếu sự kiện.
- Không ghi password, access token, cookie hoặc dữ liệu cá nhân không cần thiết.
- Dùng request ID hoặc trace ID để nối log giữa proxy, Tomcat và các dịch vụ phía sau.

### 10.3. Giám sát

JMX có thể cung cấp thông tin về Connector, thread pool, session và các thành phần runtime. Ngoài ra, hệ thống nên theo dõi JVM và ứng dụng:

| Nhóm chỉ số | Dấu hiệu cần quan sát |
|---|---|
| Connector và thread pool | Số thread đang bận, số kết nối, hàng đợi và thời gian chờ |
| HTTP | Lưu lượng, độ trễ, tỷ lệ 4xx/5xx và kích thước response |
| JVM | Heap, non-heap, garbage collection, thread và class loading |
| Session | Số session đang hoạt động, thời gian sống và tốc độ tạo mới |
| Database pool | Connection đang dùng, connection chờ, timeout và lỗi kết nối |
| Máy chủ | CPU, bộ nhớ, file descriptor, network và dung lượng đĩa |

Không nên chỉ nhìn CPU hoặc heap để kết luận Tomcat khỏe. Ví dụ, CPU có thể thấp nhưng request vẫn chậm do thread bị chặn khi chờ database hoặc do connection pool đã cạn.

## 11. Hiệu năng và các giới hạn tài nguyên

Hiệu năng của Tomcat phụ thuộc đồng thời vào Connector, thread pool, ứng dụng, JVM, database và các dịch vụ bên ngoài. Tăng maxThreads không tự động làm hệ thống nhanh hơn: nếu database chỉ chịu được một số lượng kết nối nhất định, tăng thread có thể làm nhiều request cùng chờ database và khiến độ trễ tăng.

Các tham số cần hiểu trước khi tinh chỉnh:

- maxThreads: giới hạn số thread xử lý request đồng thời của Connector hoặc Executor liên quan.
- maxConnections: giới hạn số kết nối mà Connector có thể quản lý tại một thời điểm.
- acceptCount: độ dài hàng đợi kết nối chờ khi giới hạn xử lý đã đạt.
- connectionTimeout và keepAliveTimeout: thời gian chờ ở các giai đoạn của kết nối.
- Giới hạn kích thước request/header và số lượng tham số: giúp kiểm soát tài nguyên khi nhận dữ liệu từ client.

Không có bộ giá trị tối ưu chung cho mọi ứng dụng. Nên đo tải thực tế, xác định nút thắt, thay đổi từng nhóm tham số và so sánh latency, throughput, error rate cùng mức sử dụng tài nguyên. Cũng cần kiểm tra giới hạn connection pool ở database và timeout ở proxy để tránh các lớp cấu hình mâu thuẫn.

## 12. Xử lý sự cố thường gặp

| Triệu chứng | Nguyên nhân có thể có | Hướng kiểm tra |
|---|---|---|
| Tomcat không khởi động | Cổng đã được tiến trình khác sử dụng, XML cấu hình sai, thiếu quyền hoặc lỗi JVM | Xem log khởi động, kiểm tra cổng và file cấu hình được nêu trong log |
| 404 Not Found | Sai context path, ứng dụng chưa deploy, URL mapping không khớp | Kiểm tra tên WAR, trạng thái deploy, context path và mapping của Servlet |
| 500 Internal Server Error | Exception trong ứng dụng, lỗi cấu hình hoặc dependency | Đối chiếu access log với application log và stack trace cùng thời điểm |
| ClassNotFoundException hoặc NoClassDefFoundError | Thiếu JAR, sai phiên bản thư viện hoặc nhầm javax/jakarta | Kiểm tra dependency trong WAR, classloader và phiên bản API |
| ClassCastException dù tên class giống nhau | Class được nạp bởi classloader khác nhau | Kiểm tra JAR trùng lặp giữa thư viện chung và WEB-INF/lib |
| 503 hoặc request timeout | Thread pool, hàng đợi, database pool hoặc dịch vụ phía sau bị quá tải | Kiểm tra thread bận, request đang chờ, pool database và timeout từng lớp |
| Heap tăng liên tục hoặc OutOfMemoryError | Rò rỉ object, session quá lớn, cache không giới hạn hoặc tải vượt khả năng | Phân tích heap dump, GC log và số lượng session/object |
| Redeploy nhiều lần làm bộ nhớ tăng | Thread nền hoặc static reference giữ classloader cũ | Kiểm tra lifecycle, ThreadLocal, timer, driver và tài nguyên chưa đóng |

Quy trình điều tra nên bắt đầu bằng thời điểm xảy ra lỗi và request cụ thể. Đối chiếu access log, application log, metric của Tomcat và JVM; sau đó kiểm tra dependency hoặc thread dump/heap dump khi có bằng chứng phù hợp. Tránh thay nhiều tham số cùng lúc vì sẽ khó xác định thay đổi nào tác động đến kết quả.

## 13. Ví dụ tổng hợp: một request đến ứng dụng Shop

Giả sử ứng dụng được đóng gói thành shop.war và triển khai trên Tomcat. Client gọi:

~~~http
GET /shop/hello HTTP/1.1
Host: shop.example.com
Accept: text/plain
~~~

Tomcat nhận request tại Connector. Engine chọn Host shop.example.com; Host chọn Context /shop; Context tìm Servlet được ánh xạ với /hello. Filter chain có thể kiểm tra xác thực hoặc ghi trace ID. Sau đó Servlet xử lý request, gọi service nghiệp vụ nếu cần, tạo response và trả về Connector. Connector mã hóa response theo giao thức HTTP và gửi lại client.

Nếu Servlet cần truy cập database, nó có thể tra cứu DataSource qua JNDI. Nếu cần giữ trạng thái đăng nhập, ứng dụng dùng HttpSession; Tomcat gửi session ID qua cookie để nhận diện phiên ở request tiếp theo. Trong suốt quá trình này, Tomcat quản lý vòng đời Servlet và các tài nguyên container; ứng dụng chịu trách nhiệm xử lý nghiệp vụ và giải phóng tài nguyên do chính nó tạo ra.

## 14. Checklist khi đưa Tomcat vào vận hành

- Chọn phiên bản Tomcat tương thích với phiên bản Java và Servlet/Jakarta Servlet mà ứng dụng sử dụng.
- Đóng gói và triển khai đúng WAR, kiểm tra context path và dependency.
- Tách cấu hình theo môi trường; quản lý secret bên ngoài artifact.
- Chạy Tomcat bằng tài khoản hệ điều hành có quyền tối thiểu cần thiết.
- Chỉ mở các cổng cần thiết; giới hạn truy cập vào Manager, Host Manager và cổng quản trị.
- Cấu hình TLS ở đúng lớp, bảo vệ forwarded header và cookie session.
- Thiết lập log rotation, giám sát JVM, Connector, session và connection pool.
- Kiểm thử tải và lỗi phụ thuộc trước khi chọn giới hạn thread, connection và timeout.
- Có quy trình backup cấu hình, triển khai phiên bản mới, rollback và kiểm tra sức khỏe sau triển khai.

## 15. Kết luận

Apache Tomcat cung cấp runtime để chạy ứng dụng Java web theo mô hình Servlet. Connector tiếp nhận giao thức HTTP, Catalina định tuyến request qua Engine, Host, Context và Wrapper, rồi quản lý vòng đời Servlet và các dịch vụ web như session, resource và JNDI. Hiểu ranh giới giữa Tomcat, JVM, ứng dụng và các lớp hạ tầng xung quanh là nền tảng để triển khai, cấu hình, giám sát và xử lý sự cố một hệ thống Java web ổn định.

Khi vận hành thực tế, cần xem Tomcat như một thành phần trong toàn bộ đường đi của request. Độ trễ hoặc lỗi có thể bắt nguồn từ proxy, Connector, thread pool, mã ứng dụng, database hoặc JVM; vì vậy cần kết hợp log và metric ở các lớp để tìm đúng nút thắt.
