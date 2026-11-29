# Từ URL trên trình duyệt đến ứng dụng Servlet

Khi người dùng nhập một địa chỉ vào trình duyệt và nhấn Enter, trình duyệt phải biến địa chỉ đó thành một yêu cầu mạng, gửi yêu cầu đến máy chủ, nhận phản hồi HTTP rồi hiển thị kết quả. Với ứng dụng Java chạy trên Apache Tomcat, yêu cầu đi qua nhiều lớp: mạng và TLS, Tomcat Connector, bộ định tuyến của Catalina, web application, filter chain và cuối cùng là Servlet xử lý nghiệp vụ.

Hiểu được đường đi này giúp ta trả lời những câu hỏi thường gặp khi vận hành: Vì sao trình duyệt báo không kết nối được dù ứng dụng vẫn chạy? Vì sao một URL trả về 404 trong khi WAR đã triển khai? Vì sao request vào đúng ứng dụng nhưng không đến Servlet mong đợi? Vì sao một request chậm có thể chiếm thread của Tomcat? Bài viết lần theo một request từ địa chỉ trên thanh trình duyệt đến phương thức doGet() hoặc doPost() của Servlet, rồi theo chiều ngược lại đến trình duyệt.

## 1. Phân tích URL trước khi gửi request

Một URL thông dụng có dạng:

~~~text
https://app.example.com:8443/shop/orders/42?expand=items#details
~~~

Các thành phần có ý nghĩa khác nhau:

| Thành phần | Ví dụ | Vai trò |
|---|---|---|
| Scheme | https | Chọn giao thức và cách thiết lập kết nối bảo mật |
| Host | app.example.com | Tên máy chủ cần phân giải qua DNS |
| Port | 8443 | Cổng dịch vụ; HTTPS thường dùng 443, HTTP thường dùng 80 |
| Path | /shop/orders/42 | Đường dẫn tài nguyên hoặc endpoint |
| Query | expand=items | Dữ liệu bổ sung trong URL, bắt đầu sau dấu ? |
| Fragment | details | Vị trí hoặc trạng thái phía trình duyệt, bắt đầu sau dấu # |

Fragment không được gửi trong HTTP request. Trình duyệt có thể dùng #details để cuộn đến một phần tử hoặc để ứng dụng JavaScript quản lý trạng thái, nhưng Tomcat và Servlet không nhận được fragment này. Phần path và query mới là phần liên quan trực tiếp đến định tuyến request phía máy chủ.

URL cũng không đồng nghĩa với một đường dẫn file trên máy chủ. Ví dụ /shop/orders/42 không có nghĩa Tomcat phải tìm file orders/42 trong thư mục triển khai. Đường dẫn đó có thể được ánh xạ đến một Servlet, filter, tài nguyên tĩnh hoặc một endpoint do framework đăng ký.

## 2. Từ trình duyệt đến kết nối mạng

Trước khi gửi HTTP request, trình duyệt cần xác định máy chủ và thiết lập kết nối phù hợp.

1. **Phân giải DNS:** Trình duyệt hoặc hệ điều hành tra cứu địa chỉ IP tương ứng với app.example.com. Kết quả có thể đến từ cache, DNS resolver của hệ điều hành hoặc DNS server.
2. **Thiết lập kết nối:** Với HTTP/1.1 hoặc HTTP/2 chạy trên TCP, client thực hiện TCP handshake đến IP và port đích. Một số hệ thống có reverse proxy hoặc load balancer nằm giữa trình duyệt và Tomcat.
3. **Thiết lập TLS nếu dùng HTTPS:** Client và server thương lượng phiên bản TLS, cipher suite, xác thực chứng chỉ và tạo khóa phiên. ALPN có thể được dùng để thương lượng HTTP/2 hoặc HTTP/1.1.
4. **Gửi HTTP request:** Sau khi có kênh truyền phù hợp, trình duyệt gửi method, đường dẫn, header và có thể cả body.

Trong môi trường production, kết nối TLS thường kết thúc ở một trong hai nơi: tại Tomcat hoặc tại reverse proxy/load balancer. Nếu proxy giải mã HTTPS rồi chuyển tiếp HTTP nội bộ đến Tomcat, Tomcat nhìn thấy kết nối nội bộ đó. Khi cần ứng dụng nhận biết scheme gốc là HTTPS, quản trị viên phải cấu hình cơ chế chuyển tiếp thông tin proxy đáng tin cậy, chẳng hạn RemoteIpValve và các header được proxy kiểm soát. Không nên tin mọi header X-Forwarded-* từ client Internet.

### HTTP/1.1 và HTTP/2 biểu diễn request khác nhau

Với HTTP/1.1, một request thường có request line, header và body:

~~~http
GET /shop/orders/42?expand=items HTTP/1.1
Host: app.example.com:8443
Accept: application/json
Cookie: JSESSIONID=abc123

~~~

HTTP/2 không gửi request line dạng văn bản như trên. Thay vào đó, thông tin tương đương được biểu diễn bằng các pseudo-header như :method, :scheme, :authority và :path. HTTP/2 còn cho phép nhiều stream đồng thời trên một kết nối. Vì vậy, không nên suy luận rằng mỗi request luôn tương ứng với một TCP connection riêng.

Khi có reverse proxy, request mà Tomcat nhận được có thể khác request mà trình duyệt gửi: proxy có thể kết thúc TLS, thay đổi header, thêm thông tin client gốc, nén hoặc chuyển tiếp request đến một backend khác. Khi điều tra lỗi, cần xác định rõ đang quan sát request ở phía trình duyệt, proxy hay Tomcat.

## 3. Tomcat tiếp nhận request qua Connector

Tomcat là servlet container. Nó cung cấp môi trường thực thi Servlet, quản lý web application, ánh xạ URL, vòng đời component và giao tiếp HTTP. Tomcat không tự hiểu ý nghĩa nghiệp vụ của /orders/42; nhiệm vụ của nó là chuyển request đến đúng thành phần trong ứng dụng.

Trong Tomcat, **Connector** là điểm tiếp nhận kết nối từ bên ngoài. Một cấu hình đơn giản trong conf/server.xml có thể khai báo HTTP Connector như sau:

~~~xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    connectionTimeout="20000"
    redirectPort="8443" />
~~~

Đây là ví dụ minh họa cấu hình HTTP/1.1 dùng NIO; giá trị thực tế cần căn cứ phiên bản Tomcat, hạ tầng và yêu cầu vận hành. Không nên sao chép nguyên cấu hình mẫu vào production mà không đánh giá giới hạn kết nối, timeout, TLS, proxy và tải dự kiến.

Một Connector gồm các thành phần phối hợp:

- **ProtocolHandler** điều phối việc xử lý một giao thức, chẳng hạn HTTP/1.1.
- **Endpoint** quản lý socket và cơ chế I/O. Với NIO, Tomcat có thể dùng acceptor để nhận kết nối, poller để theo dõi sự kiện I/O và worker thread để xử lý công việc.
- **Processor** phân tích dữ liệu giao thức, xây dựng thông tin request/response ở tầng HTTP.
- **Coyote Adapter** nối tầng giao thức Coyote với tầng container Catalina.

Tên và chi tiết triển khai nội bộ có thể thay đổi theo phiên bản hoặc loại Connector. Điều quan trọng về mặt vận hành là Connector quản lý việc nhận kết nối và chuyển dữ liệu HTTP vào container. Với NIO, không nên hình dung Tomcat bắt buộc dành một worker thread cho toàn bộ thời gian tồn tại của từng socket; việc theo dõi I/O và xử lý request được phối hợp giữa các thành phần.

Connector còn đặt ra các giới hạn và timeout ảnh hưởng đến request, ví dụ kích thước header, số lượng header, thời gian chờ đọc dữ liệu và kích thước body ở các tầng liên quan. Khi request bị từ chối trước khi vào ứng dụng, cần kiểm tra log Connector và cấu hình giới hạn thay vì chỉ tìm lỗi trong mã Servlet.

## 4. Catalina định tuyến qua Server, Service, Engine, Host, Context và Wrapper

Sau khi tầng giao thức phân tích request, Tomcat chuyển request vào Catalina để xác định web application và Servlet đích. Cấu trúc container thường được mô tả như sau:

~~~text
Server
└── Service
    ├── Connector(s)
    └── Engine
        └── Host
            └── Context (một web application)
                └── Wrapper (một Servlet)
~~~

Ý nghĩa của từng lớp:

| Thành phần | Trách nhiệm |
|---|---|
| Server | Đối tượng Tomcat cấp cao nhất, quản lý các Service |
| Service | Kết nối một Engine với một hoặc nhiều Connector |
| Connector | Nhận và xử lý giao thức kết nối |
| Engine | Tiếp nhận request từ Connector và chọn virtual host |
| Host | Đại diện một virtual host, thường gắn với hostname |
| Context | Đại diện một web application đã triển khai |
| Wrapper | Đại diện một Servlet cụ thể trong Context |

### Bước 1: Chọn virtual host

Tomcat dùng thông tin host của request để chọn Host phù hợp trong Engine. Một Engine có thể chứa nhiều Host, cho phép cùng một Tomcat phục vụ nhiều hostname. Với HTTP/1.1, hostname thường nằm trong header Host; với HTTP/2, thông tin tương đương nằm trong :authority.

Nếu hostname không khớp cấu hình, request có thể đi vào Host mặc định hoặc bị xử lý theo cấu hình của Engine. Vì vậy, một ứng dụng triển khai thành công vẫn có thể không được truy cập như mong đợi nếu DNS, header Host hoặc cấu hình virtual host không đúng.

### Bước 2: Chọn web application (Context)

Mỗi web application được Tomcat quản lý như một Context. Context thường được xác định bởi context path:

- Ứng dụng ROOT thường có context path rỗng, vì vậy URL bắt đầu ngay bằng /.
- Ứng dụng triển khai với context path /shop nhận các URL bắt đầu bằng /shop.
- Tên WAR thường tham gia vào việc xác định context path khi dùng quy tắc triển khai mặc định, nhưng có thể được thay đổi bằng cấu hình Context hoặc cách triển khai khác.

Giả sử ứng dụng có context path /shop, request URI /shop/orders/42 thuộc Context của ứng dụng đó. Phần /shop được dùng để chọn ứng dụng; nó không phải một phần của servlet mapping bên trong ứng dụng.

### Bước 3: Chọn Servlet (Wrapper)

Sau khi chọn Context, Tomcat so khớp phần đường dẫn còn lại với các servlet mapping đã đăng ký trong ứng dụng. Các kiểu mapping phổ biến gồm:

| Kiểu mapping | Ví dụ | Request phù hợp |
|---|---|---|
| Exact mapping | /health | Chỉ đường dẫn /health |
| Path mapping | /orders/* | /orders, /orders/42, /orders/42/items |
| Extension mapping | *.jsp | Các đường dẫn có phần mở rộng .jsp |
| Default mapping | / | Các request không khớp mapping cụ thể khác |

Quy tắc lựa chọn ưu tiên mapping cụ thể hơn: exact mapping được xét trước, tiếp theo là path mapping khớp dài nhất, rồi extension mapping và cuối cùng là default mapping. Đây là lý do /orders/* có thể nhận /orders/42, trong khi một mapping chính xác /health chỉ nhận đúng /health.

Ví dụ đăng ký Servlet bằng annotation:

~~~java
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;

@WebServlet("/orders/*")
public class OrderServlet extends HttpServlet {
    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response) throws IOException {
        String orderPath = request.getPathInfo();
        response.setContentType("text/plain;charset=UTF-8");
        response.getWriter().println("Order path: " + orderPath);
    }
}
~~~

Ví dụ dùng namespace jakarta.servlet, phù hợp với các dòng Tomcat hỗ trợ Jakarta Servlet. Tomcat 9 và các phiên bản cũ hơn dùng namespace javax.servlet; mã nguồn và thư viện phải đồng bộ với phiên bản container, không thể chỉ đổi cấu hình để trộn hai namespace.

## 5. Phân biệt contextPath, servletPath, pathInfo và requestURI

Đây là nhóm thuộc tính thường gây nhầm lẫn khi debug định tuyến. Với request:

~~~text
GET /shop/orders/42?expand=items
~~~

và ứng dụng có context path /shop, Servlet được ánh xạ bằng /orders/*, các giá trị thường là:

| API | Giá trị | Giải thích |
|---|---|---|
| getRequestURI() | /shop/orders/42 | Request URI trên máy chủ, không gồm query string |
| getContextPath() | /shop | Phần đường dẫn xác định web application |
| getServletPath() | /orders | Phần đường dẫn đã khớp servlet mapping |
| getPathInfo() | /42 | Phần còn lại sau path mapping |
| getQueryString() | expand=items | Query string nguyên dạng |
| getMethod() | GET | HTTP method |

Giá trị cụ thể của servletPath và pathInfo phụ thuộc kiểu mapping. Với exact mapping hoặc extension mapping, pathInfo thường là null. Khi debug, nên ghi log riêng từng giá trị thay vì tự cắt chuỗi URL bằng các thao tác substring().

## 6. Các thành phần trong ứng dụng chạy trước Servlet

Request đã đến đúng Context và được xác định Servlet đích vẫn có thể đi qua các thành phần khác trước khi gọi Servlet.

### Container Pipeline và Valve

Tomcat có pipeline ở các cấp container như Engine, Host, Context và Wrapper. Các Valve tham gia xử lý request trong pipeline. Một số Valve phục vụ access log, xác thực, kiểm soát truy cập hoặc điều chỉnh thông tin request. Valve là cơ chế của Tomcat, khác với Filter thuộc Servlet API.

### Filter Chain

Filter của ứng dụng có thể kiểm tra hoặc biến đổi request/response trước và sau Servlet. Các ứng dụng thường dùng filter cho:

- xác thực và phân quyền ở mức ứng dụng;
- ghi log correlation ID, thời gian xử lý hoặc thông tin request;
- kiểm tra encoding, CORS hoặc header bảo mật;
- nén, giới hạn hoặc chuẩn hóa dữ liệu;
- chuyển hướng hoặc chặn request không hợp lệ.

Một filter thường gọi chain.doFilter(request, response) để chuyển quyền xử lý sang filter tiếp theo hoặc Servlet. Nếu filter không gọi phương thức này, request có thể kết thúc ngay tại filter đó.

~~~java
public class RequestLogFilter implements jakarta.servlet.Filter {
    @Override
    public void doFilter(
            jakarta.servlet.ServletRequest request,
            jakarta.servlet.ServletResponse response,
            jakarta.servlet.FilterChain chain)
            throws java.io.IOException, jakarta.servlet.ServletException {
        long started = System.nanoTime();
        try {
            chain.doFilter(request, response);
        } finally {
            long elapsedMs = (System.nanoTime() - started) / 1_000_000;
            System.out.println("Request processing time: " + elapsedMs + " ms");
        }
    }
}
~~~

Filter có thể được ánh xạ theo URL pattern hoặc servlet name và theo dispatcher type như REQUEST, FORWARD, INCLUDE, ERROR hoặc ASYNC. Thứ tự filter phải được cấu hình có chủ đích, đặc biệt khi filter xác thực, ghi log và xử lý lỗi phụ thuộc lẫn nhau.

## 7. Servlet nhận request và thực thi theo vòng đời

Servlet container quản lý việc tạo, khởi tạo, gọi và hủy Servlet. Một Servlet thông thường có vòng đời:

1. **Nạp lớp và tạo instance:** Container nạp class và tạo đối tượng Servlet khi cần hoặc khi khởi động nếu được cấu hình load-on-startup.
2. **Khởi tạo:** Container gọi init() một lần cho instance đó, truyền ServletConfig để Servlet đọc cấu hình khởi tạo.
3. **Phục vụ request:** Với mỗi request phù hợp, container gọi service(). HttpServlet phân phối theo HTTP method đến doGet(), doPost(), doPut(), doDelete() và các phương thức tương ứng.
4. **Hủy:** Khi ứng dụng bị dừng, reload hoặc undeploy, container gọi destroy() để Servlet giải phóng tài nguyên.

Một instance Servlet thường có thể được nhiều request thread gọi đồng thời. Vì vậy, không nên lưu dữ liệu riêng của một request trong field mutable dùng chung của Servlet.

~~~java
public class CounterServlet extends jakarta.servlet.http.HttpServlet {
    // Sai trong ứng dụng đồng thời: mọi request cùng sửa biến này.
    private int requestCount = 0;

    @Override
    protected void doGet(
            jakarta.servlet.http.HttpServletRequest request,
            jakarta.servlet.http.HttpServletResponse response)
            throws java.io.IOException {
        requestCount++;
        response.getWriter().println(requestCount);
    }
}
~~~

Ví dụ trên minh họa trạng thái dùng chung có thể bị race condition; kết quả tăng biến không an toàn khi nhiều thread truy cập. Nếu cần bộ đếm dùng chung, phải dùng cơ chế đồng bộ phù hợp hoặc đưa trạng thái sang thành phần chuyên trách. Dữ liệu chỉ thuộc một request nên đặt trong biến local, request attribute hoặc object có vòng đời phù hợp.

### Đọc dữ liệu request

HttpServletRequest cung cấp thông tin method, URI, header, cookie, parameter, body, địa chỉ client và session. Cần phân biệt:

- Query parameter đến từ phần query string của URL.
- Form parameter có thể đến từ body của form theo kiểu mã hóa mà Servlet container hỗ trợ.
- JSON hoặc payload tùy chỉnh thường được đọc từ getInputStream() hoặc getReader().

Không nên đọc body một cách tùy tiện ở nhiều nơi. getReader() và getInputStream() là hai cách đọc body loại trừ nhau trong Servlet API; việc gọi getParameter() cũng có thể khiến container phân tích body của form. Nếu filter và Servlet đều cần đọc body, hãy thiết kế wrapper có khả năng cache body hoặc thống nhất một nơi chịu trách nhiệm đọc.

### Tạo response

Servlet ghi status, header và body qua HttpServletResponse. Nên thiết lập status và header trước khi body được commit:

~~~java
response.setStatus(HttpServletResponse.SC_OK);
response.setContentType("application/json");
response.setCharacterEncoding("UTF-8");
response.getWriter().write("{\"id\":42,\"status\":\"ready\"}");
~~~

Trong ứng dụng thực tế, nên dùng thư viện JSON thay vì tự ghép chuỗi. Cần chọn Content-Type đúng với định dạng trả về và thiết lập encoding nhất quán. Sau khi response đã commit, việc thay đổi status hoặc header có thể không còn hiệu lực.

## 8. Session và cookie trong luồng request

HTTP về bản chất không lưu trạng thái giữa các request. Khi ứng dụng cần nhận biết nhiều request thuộc cùng một phiên làm việc, Servlet API cung cấp HttpSession.

Khi ứng dụng tạo hoặc truy cập session, Tomcat thường dùng cookie JSESSIONID để gửi session identifier về trình duyệt. Trình duyệt gửi cookie đó ở các request tiếp theo trong phạm vi cookie có hiệu lực. Ví dụ:

~~~http
Set-Cookie: JSESSIONID=abc123; Path=/shop; HttpOnly; Secure
~~~

Request tiếp theo có thể chứa:

~~~http
Cookie: JSESSIONID=abc123
~~~

Session không nhất thiết được tạo cho mọi request. request.getSession() tạo session nếu chưa có; request.getSession(false) chỉ lấy session hiện tại và trả về null nếu chưa tồn tại. Cần cân nhắc thời gian sống, dữ liệu lưu trong session, cấu hình cookie Secure, HttpOnly, SameSite và hành vi khi người dùng tắt cookie. Không đưa session ID hoặc thông tin xác thực vào URL vì URL có thể xuất hiện trong lịch sử trình duyệt, log và header referrer.

## 9. Response quay về trình duyệt

Sau khi Servlet và các filter hoàn tất, response đi ngược qua pipeline của Tomcat, qua tầng giao thức của Connector rồi được ghi lên kết nối mạng. Nếu có reverse proxy, proxy tiếp tục chuyển response về client.

Response HTTP thường gồm status code, header và body. Ví dụ:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 24

{"id":42,"status":"ready"}
~~~

Tomcat có thể quản lý keep-alive để tái sử dụng kết nối, xử lý chunked transfer encoding với HTTP/1.1 khi phù hợp, hoặc truyền dữ liệu theo cơ chế framing của HTTP/2. Với HTTPS, dữ liệu được mã hóa qua TLS trên chặng tương ứng. Trình duyệt dựa vào status, header và body để hiển thị trang, cập nhật ứng dụng JavaScript, tải tài nguyên tiếp theo hoặc hiển thị lỗi.

Response có thể được tạo bởi Servlet, filter, trang lỗi cấu hình trong ứng dụng hoặc container khi request không thể được xử lý. Vì vậy, status code là tín hiệu quan trọng nhưng chưa đủ để xác định chính xác lớp gây lỗi; cần kết hợp access log, application log, proxy log và thông tin request.

## 10. Theo dõi toàn bộ đường đi bằng một ví dụ

Giả sử:

- Hostname: app.example.com
- Tomcat nhận HTTP tại port 8080 phía sau reverse proxy HTTPS
- Context path của ứng dụng: /shop
- Servlet được ánh xạ bằng /orders/*
- Trình duyệt gửi GET /shop/orders/42?expand=items

Luồng xử lý có thể tóm tắt như sau:

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant P as Reverse Proxy
    participant C as Tomcat Connector
    participant E as Catalina Engine/Host
    participant A as Web Application
    participant S as OrderServlet

    B->>B: Phân giải DNS và thiết lập HTTPS
    B->>P: GET /shop/orders/42?expand=items
    P->>C: Chuyển tiếp HTTP request
    C->>C: Phân tích giao thức và tạo request
    C->>E: Chuyển request vào Catalina
    E->>E: Chọn Host và Context /shop
    E->>A: Áp dụng pipeline và filter mapping
    A->>S: Ánh xạ /orders/* và gọi service()/doGet()
    S-->>A: Tạo status, header và body
    A-->>E: Hoàn tất filter chain
    E-->>C: Trả response
    C-->>P: Ghi response qua kết nối nội bộ
    P-->>B: Trả HTTPS response
    B->>B: Đọc response và cập nhật giao diện
~~~

Trong OrderServlet, có thể quan sát các giá trị:

~~~java
String uri = request.getRequestURI();       // /shop/orders/42
String context = request.getContextPath();  // /shop
String servlet = request.getServletPath();  // /orders
String path = request.getPathInfo();        // /42
String query = request.getQueryString();    // expand=items
~~~

Từ đó, Servlet có thể tách định danh đơn hàng 42 từ phần path info và đọc tùy chọn expand từ query parameter. Trong ứng dụng thực tế, cần kiểm tra định dạng và quyền truy cập trước khi truy vấn dữ liệu; việc URL đã ánh xạ đúng Servlet không có nghĩa người dùng được phép xem tài nguyên đó.

## 11. Định vị lỗi theo từng chặng

Khi một URL không hoạt động, hãy xác định request dừng ở lớp nào. Một số dấu hiệu thường gặp:

| Dấu hiệu | Vị trí cần kiểm tra trước |
|---|---|
| Không phân giải được hostname | DNS, cấu hình domain, cache DNS |
| Connection refused hoặc timeout | IP/port, firewall, proxy, Connector, tình trạng process Tomcat |
| Lỗi chứng chỉ hoặc TLS handshake | Chứng chỉ, hostname, trust chain, cấu hình TLS và proxy |
| 400 Bad Request | Request không hợp lệ, header hoặc body vượt giới hạn, proxy/Connector |
| 401 hoặc 403 | Cơ chế xác thực, phân quyền, security constraint, filter hoặc Valve |
| 404 Not Found | Host, context path, trạng thái deploy, servlet mapping hoặc tài nguyên |
| 405 Method Not Allowed | Servlet đích không hỗ trợ HTTP method được gửi |
| 413 Payload Too Large | Giới hạn body ở proxy, Connector hoặc ứng dụng |
| 500 Internal Server Error | Exception trong filter, Servlet hoặc tầng nghiệp vụ |
| 502 hoặc 503 từ proxy | Backend Tomcat không sẵn sàng, health check, timeout hoặc quá tải |

Một trình tự kiểm tra thực tế:

1. Dùng curl -v để quan sát DNS/kết nối, TLS, request và response ở phía client. Khi cần, thử trực tiếp endpoint nội bộ của proxy hoặc Tomcat trong môi trường được phép.
2. Xác nhận request đến đúng proxy, đúng backend IP/port và đúng Connector.
3. Kiểm tra access log để biết Tomcat có nhận request hay không, status nào được trả về và thời gian xử lý.
4. Xác nhận hostname chọn đúng Host, context path chọn đúng Context và servlet mapping khớp đường dẫn.
5. Kiểm tra filter, security constraint và log ứng dụng để tìm nơi request bị chặn hoặc phát sinh exception.
6. Nếu request đến Servlet nhưng chậm, xem thời gian xử lý, thread pool, kết nối cơ sở dữ liệu, gọi dịch vụ ngoài và các thao tác I/O đồng bộ.

Ví dụ kiểm tra request:

~~~bash
curl -v "https://app.example.com/shop/orders/42?expand=items"
~~~

Khi cần kiểm tra riêng định tuyến theo hostname đến một IP đã biết, có thể dùng tùy chọn --resolve của curl trong môi trường kiểm thử:

~~~bash
curl -v --resolve app.example.com:443:203.0.113.10 \
  "https://app.example.com/shop/orders/42?expand=items"
~~~

Thao tác này giữ hostname trong URL để TLS SNI và header Host vẫn phản ánh domain cần kiểm tra, đồng thời ép kết nối đến IP chỉ định. Hãy thay địa chỉ ví dụ bằng IP thuộc môi trường bạn được phép kiểm thử.

## 12. Những nguyên tắc cần nhớ khi triển khai và vận hành

- **Tách biệt các lớp:** DNS, TLS, proxy, Connector, Catalina, Context, mapping và mã Servlet là các điểm kiểm tra khác nhau. Xác định đúng lớp giúp rút ngắn thời gian xử lý sự cố.
- **Đừng coi URL path là đường dẫn file:** Servlet mapping có thể chuyển URL đến mã Java; tài nguyên tĩnh mới được phục vụ qua cơ chế resource của ứng dụng.
- **Quản lý context path rõ ràng:** Khi đổi tên WAR hoặc cấu hình Context, URL công khai có thể thay đổi. Reverse proxy và ứng dụng cần thống nhất đường dẫn.
- **Thiết kế Servlet an toàn với đa luồng:** Tránh lưu trạng thái request trong field dùng chung; quản lý tài nguyên và timeout có chủ đích.
- **Tin cậy proxy một cách có kiểm soát:** Chỉ chấp nhận forwarded header từ proxy tin cậy và cấu hình Tomcat để nhận biết scheme/client gốc đúng cách.
- **Quan sát được từng chặng:** Dùng request ID hoặc correlation ID xuyên suốt proxy, access log và application log; tránh ghi token, mật khẩu, session ID hoặc dữ liệu cá nhân nhạy cảm.
- **Đồng bộ phiên bản API:** Dùng javax.servlet hay jakarta.servlet đúng với phiên bản Tomcat và dependency của ứng dụng.
- **Kiểm soát giới hạn và timeout:** Cấu hình kích thước request, timeout, thread pool và giới hạn tài nguyên phù hợp với tải thật; không tăng giới hạn một cách tùy tiện để che lỗi.

## Kết luận

Một request từ trình duyệt đến Servlet là một chuỗi xử lý liên tục. Trình duyệt phân giải hostname, thiết lập kết nối và gửi HTTP; Tomcat Connector nhận dữ liệu và chuyển qua Coyote vào Catalina; Engine và Host chọn ứng dụng, Context chọn web application, Wrapper cùng servlet mapping chọn Servlet; Valve và filter thực hiện các bước trung gian; Servlet xử lý request và tạo response. Response quay lại qua các lớp đó để đến trình duyệt.

Khi nắm rõ từng ranh giới, người phát triển có thể thiết kế URL và Servlet mapping chính xác, còn người vận hành có thể lần theo log và cấu hình để xác định request bị dừng ở DNS, TLS, proxy, Connector, định tuyến Context hay mã ứng dụng.
