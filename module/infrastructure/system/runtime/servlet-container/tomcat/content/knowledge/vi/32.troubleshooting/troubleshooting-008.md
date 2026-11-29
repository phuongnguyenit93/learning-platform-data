# HTTP 500 do ứng dụng và cách lần theo chuỗi nguyên nhân trong log Tomcat

HTTP 500 (Internal Server Error) cho biết máy chủ không thể hoàn tất yêu cầu vì gặp lỗi phía server. Với ứng dụng Java chạy trên Apache Tomcat, mã 500 có thể bắt nguồn từ exception trong servlet, filter, JSP, framework, tầng truy cập dữ liệu, tác vụ bất đồng bộ hoặc dịch vụ phụ thuộc. Một dòng HTTP 500 trong access log chỉ cho biết kết quả của request; để tìm nguyên nhân, cần nối thông tin request đó với stack trace và chuỗi exception trong log của Tomcat và ứng dụng.

Bài học này hướng dẫn cách đọc log theo thời gian và mã tương quan, lần từ exception bọc ngoài đến nguyên nhân sâu hơn, phân biệt lỗi do ứng dụng với lỗi container hoặc reverse proxy, và thiết kế xử lý lỗi an toàn cho production. Phạm vi tập trung vào ứng dụng web Java đóng gói WAR trên Tomcat; vị trí log và cấu hình cụ thể cần được đối chiếu với CATALINA_BASE, phiên bản Tomcat và hệ thống logging đang dùng.

## Mục tiêu

Sau bài học, bạn có thể:

- Giải thích điều kiện khiến một request kết thúc với HTTP 500 và phân biệt sendError() với setStatus().
- Tìm đúng log của request qua thời điểm, access log và request ID.
- Đọc stack trace, Caused by, exception lồng nhau và suppressed exception.
- Phân biệt lỗi do code ứng dụng, JSP, database, tác vụ bất đồng bộ, Tomcat và proxy.
- Ghi log có ngữ cảnh nhưng không làm lộ thông tin nhạy cảm hoặc ghi cùng một lỗi nhiều lần.
- Cấu hình error page chung và xác minh kết quả sau khi khắc phục.

## 1. HTTP 500 thực sự cho biết điều gì?

HTTP 500 là mã trạng thái thuộc nhóm lỗi server. Trong một ứng dụng Servlet, mã này có thể được trả về khi exception không được xử lý thoát khỏi servlet hoặc filter, khi ứng dụng chủ động gửi lỗi 500, hoặc khi một tầng phía trước ứng dụng tạo phản hồi lỗi. Framework như Spring MVC có thể bắt exception và chuyển nó thành response trước khi exception đến Tomcat; vì vậy, không phải mọi response 500 đều đi kèm stack trace do Tomcat ghi.

Hãy phân biệt ba khái niệm:

- **Exception trong ứng dụng:** một thao tác Java thất bại, ví dụ truy vấn database, render JSP hoặc gọi dịch vụ ngoài.
- **Error dispatch của Servlet:** container chuyển request sang cơ chế xử lý lỗi sau sendError() hoặc exception chưa được ứng dụng xử lý.
- **HTTP status của response:** mã cuối cùng mà client hoặc proxy quan sát được. Mã này có thể bị thay đổi bởi filter, framework, reverse proxy hoặc gateway.

### 1.1. sendError() và setStatus() khác nhau

HttpServletResponse.sendError(500) báo cho container rằng request đã gặp lỗi. Container có thể chạy error page được cấu hình trong web.xml hoặc cấu hình tương ứng của ứng dụng. Lệnh này cũng xóa nội dung buffer chưa commit theo quy tắc của Servlet API.

response.setStatus(500) chỉ đặt mã trạng thái. Nó không tự kích hoạt error-page dispatch. Vì thế, nếu muốn container xử lý error page, dùng sendError() khi response chưa commit. Nếu framework tự render trang lỗi hoặc JSON response, framework có thể chủ động đặt status và ghi body theo quy trình riêng.

Khi response đã commit — chẳng hạn ứng dụng đã flush output hoặc gửi đủ dữ liệu để container bắt đầu gửi response — không thể đổi response đó thành một trang lỗi 500 bình thường. Exception xảy ra sau thời điểm này có thể làm kết nối bị đóng hoặc body bị cắt cụt; access log có thể ghi lại status đã được đặt trước khi body bị cắt cụt. Hãy kiểm tra thời điểm commit khi lỗi chỉ xuất hiện ở cuối luồng streaming hoặc download.

### 1.2. Không phải mọi lỗi phía server đều do Tomcat

Tomcat là servlet container, nhưng phần lớn logic xử lý request thuộc ứng dụng và các dependency của nó. Một request 500 có thể đi theo chuỗi:

~~~mermaid
flowchart TD
    A[Client gửi request] --> B[Reverse proxy hoặc load balancer]
    B --> C[Tomcat Connector và Engine]
    C --> D[Filter và Servlet / Framework]
    D --> E[Service hoặc Repository]
    E --> F[Database / API bên ngoài]
    F -->|Exception hoặc timeout| E
    E -->|Exception được truyền lên| D
    D -->|Không xử lý được| C
    C --> G[Error dispatch / response 500]
    G --> H[Client nhận response]
~~~

Proxy có thể trả 500 hoặc 502/504 trước khi request đến Tomcat. Ngược lại, Tomcat có thể trả 500 cho proxy nhưng proxy lại chuyển thành trang lỗi khác. Khi nhiều tầng cùng ghi log, cần dùng timestamp, request ID, upstream status và địa chỉ instance để xác định tầng đầu tiên phát sinh lỗi.

## 2. Tìm đúng log của request

Tomcat có nhiều nguồn log với mục đích khác nhau. Không có một file duy nhất chứa mọi thông tin về mọi lỗi.

| Nguồn log | Thông tin thường có | Dùng khi nào |
|---|---|---|
| catalina.YYYY-MM-DD.log | Khởi động, dừng, hoạt động của container và các thông báo hệ thống được cấu hình ghi vào handler này. | Kiểm tra lỗi khởi động, cấu hình, connector và hoạt động container. |
| localhost.YYYY-MM-DD.log | Thông báo liên quan đến virtual host localhost và các web application theo cấu hình logging. | Tìm lỗi deploy, xử lý request hoặc thông báo của ứng dụng được container ghi nhận. |
| manager.YYYY-MM-DD.log, host-manager.YYYY-MM-DD.log | Hoạt động của ứng dụng quản trị tương ứng nếu được cài và bật. | Điều tra thao tác quản trị, deploy hoặc undeploy. |
| Access log, ví dụ localhost_access_log.*.txt | Request, status, số byte và thời gian xử lý theo AccessLogValve. | Tìm thời điểm, URL, status và request ID của request lỗi. |
| Log riêng của ứng dụng | Stack trace, nghiệp vụ, truy vấn hoặc tích hợp tùy logger của ứng dụng. | Tìm exception và ngữ cảnh nghiệp vụ. |
| Log reverse proxy / gateway | Client, upstream, upstream status, timeout và kết nối đến Tomcat. | Xác định lỗi xảy ra trước Tomcat hay trong ứng dụng. |

Tên file và nội dung thực tế phụ thuộc conf/logging.properties, cấu hình CATALINA_BASE, handler, AccessLogValve và nền tảng triển khai. Trên Linux, catalina.out thường là nơi script khởi chạy chuyển hướng stdout/stderr, nhưng file này không phải lúc nào cũng tồn tại. Windows Service, systemd hoặc container có thể chuyển stdout/stderr sang file hay hệ thống thu thập log khác. Hãy kiểm tra cấu hình của instance thay vì mặc định tìm một file cố định.

### 2.1. Bắt đầu từ access log

Access log giúp xác nhận request có đến Tomcat hay không, status cuối cùng, thời gian xử lý và kích thước response. Nếu đang dùng AccessLogValve, cấu hình ví dụ trong server.xml có thể là:

~~~xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="access_log"
       suffix=".txt"
       pattern="%h %t &quot;%m %U %H&quot; %s %b %D %{X-Request-ID}o" />
~~~

Trong pattern trên:

- %h: địa chỉ host của client mà Tomcat nhìn thấy.
- %t: thời điểm xử lý request.
- %m, %U, %H: method, đường dẫn và HTTP protocol.
- %s: status response.
- %b: số byte response, có thể là dấu gạch ngang nếu không có body.
- %D: thời gian xử lý request tính bằng mili giây.
- %{X-Request-ID}o: giá trị response header X-Request-ID.

%U ghi đường dẫn mà không đưa query string vào. Điều này thường hữu ích khi query string có thể chứa dữ liệu cá nhân hoặc token. Nếu cần log header request, AccessLogValve có cú pháp %{Header-Name}i; chỉ ghi những header đã được đánh giá an toàn. Không ghi Authorization, cookie, session ID hoặc token vào access log.

Access log không chứa stack trace. Khi thấy status 500, dùng timestamp, request path, method, request ID và instance để tìm sự kiện tương ứng trong log ứng dụng và log container. Nếu không có dòng 500 trong access log của Tomcat nhưng client vẫn nhận 500, kiểm tra proxy, gateway hoặc load balancer.

### 2.2. Hiểu hệ thống logging của Tomcat và ứng dụng

Tomcat sử dụng JULI, một triển khai logging dựa trên Java Util Logging, với cấu hình thường nằm trong conf/logging.properties của instance. Ứng dụng có thể dùng JULI, SLF4J kết hợp Logback, Log4j2 hoặc một hệ thống khác. Các framework logging có thể ghi vào file riêng, stdout/stderr hoặc agent thu thập log.

Khi không tìm thấy stack trace, xác minh lần lượt:

1. Ứng dụng có logger nào và cấu hình nằm ở đâu.
2. Logger của package hoặc class liên quan có bị đặt ở mức OFF hoặc threshold cao hơn severity của sự kiện khiến log bị lọc không.
3. Appender/handler có ghi đến đúng file hoặc stdout/stderr không.
4. Tài khoản chạy Tomcat có quyền ghi vào thư mục log không.
5. Log rotation, dung lượng đĩa hoặc agent thu thập có làm mất hoặc chuyển file sang vị trí khác không.

Không bật DEBUG cho toàn bộ Tomcat trong production chỉ để tìm một lỗi 500. Tăng mức log có chọn lọc cho package hoặc thành phần liên quan, đặt thời hạn, theo dõi dung lượng và hoàn nguyên sau khi điều tra.

## 3. Đọc stack trace và chuỗi nguyên nhân

Một stack trace có thể gồm nhiều exception bọc nhau. Exception ở đầu thường mô tả thao tác thất bại tại tầng hiện tại; nguyên nhân sâu hơn nằm trong phần Caused by. Không nên chỉ lấy dòng đầu tiên hoặc dòng cuối cùng rồi kết luận.

Ví dụ:

~~~text
jakarta.servlet.ServletException: Unable to render order page
    at com.example.web.OrderServlet.doGet(OrderServlet.java:84)
    at jakarta.servlet.http.HttpServlet.service(HttpServlet.java:...)
Caused by: org.springframework.dao.DataAccessResourceFailureException:
    Could not obtain JDBC Connection
    at com.example.order.OrderRepository.findById(OrderRepository.java:51)
Caused by: java.sql.SQLTransientConnectionException:
    Connection is not available, request timed out after 30000ms
    at com.zaxxer.hikari.pool.HikariPool.getConnection(HikariPool.java:...)
~~~

Trong ví dụ này, servlet chỉ là nơi nhận exception. Chuỗi nguyên nhân chỉ ra ứng dụng không lấy được JDBC connection trong thời gian chờ. Điều tra cần tập trung vào connection pool, database, network, số connection đang sử dụng và thời gian query; thay đổi trang JSP sẽ không giải quyết nguyên nhân.

### 3.1. Cách lần theo exception

Khi đọc log, hãy đi theo trình tự:

1. Xác định exception đầu tiên tại thời điểm request thất bại và class/method của ứng dụng xuất hiện trong stack trace.
2. Đọc toàn bộ các khối Caused by theo thứ tự, ghi lại loại exception và thông điệp của từng tầng.
3. Tìm frame đầu tiên thuộc code ứng dụng trong mỗi khối để xác định ranh giới nơi lỗi được tạo hoặc truyền qua.
4. Kiểm tra Suppressed: nếu có. Đây thường là lỗi phụ xảy ra khi đóng tài nguyên trong try-with-resources hoặc khi dọn dẹp sau lỗi chính.
5. Với SQLException, kiểm tra cả SQLState, vendor error code và getNextException() vì driver có thể cung cấp chuỗi lỗi JDBC riêng.
6. Đối chiếu thời điểm với log database, dịch vụ ngoài, connection pool và proxy.

Các wrapper phổ biến gồm ServletException, InvocationTargetException, ExecutionException và CompletionException. Chúng có thể giữ exception gốc qua getCause(). Hãy giữ cả thông tin của wrapper vì nó thường cho biết thao tác nào đang thất bại; không chỉ log mỗi getMessage() của nguyên nhân sâu nhất.

Khi ghi log một exception, truyền cả đối tượng Throwable cho logger để logger xuất stack trace và các cause/suppressed liên quan:

~~~java
try {
    orderService.loadOrder(orderId);
} catch (SQLException ex) {
    throw new ServletException("Unable to load order", ex);
}
~~~

Ở ví dụ trên, tầng Servlet giữ nguyên exception làm cause. Nếu tầng repository, service và servlet đều ghi cùng một stack trace rồi truyền lỗi lên, một sự cố có thể xuất hiện thành nhiều bản giống nhau. Chọn một ranh giới chịu trách nhiệm ghi log lỗi chưa xử lý, còn các tầng thấp hơn có thể bổ sung ngữ cảnh bằng cách wrap exception và giữ cause.

### 3.2. Phân biệt lỗi gốc với lỗi phát sinh sau đó

Một số tình huống có thể làm stack trace gây hiểu nhầm:

- ExceptionInInitializerError có thể xuất hiện khi static initializer thất bại; các lần dùng lớp sau đó có thể phát sinh NoClassDefFoundError.
- CompletionException hoặc ExecutionException thường bọc lỗi xảy ra trong tác vụ bất đồng bộ. Phải đọc cause để biết tác vụ thực sự thất bại ở đâu.
- Lỗi khi đóng resource có thể xuất hiện dưới Suppressed: sau lỗi chính.
- Lỗi xử lý error page có thể tạo thêm stack trace sau lỗi ban đầu. Hãy tìm exception đầu tiên theo thời gian và request ID.
- Một log WARN từ thư viện có thể chỉ là triệu chứng hoặc retry; cần ghép với exception cuối cùng và status response.

Đồng hồ của các máy phải được đồng bộ và timezone cần được hiểu rõ. Nếu timestamp giữa Tomcat, proxy và database lệch nhau, việc nối chuỗi sự kiện theo thời gian có thể dẫn đến kết luận sai.

## 4. Tạo request ID để nối các log

Khi nhiều request chạy đồng thời, timestamp và URL thường không đủ để xác định stack trace nào thuộc response 500 đang điều tra. Một request ID duy nhất cho mỗi request giúp nối access log, log ứng dụng và log của các dịch vụ phụ thuộc.

Nếu gateway đã tạo correlation ID, ứng dụng có thể dùng giá trị đó sau khi xác thực định dạng và xác định rõ gateway nào được tin cậy. Trong ví dụ sau, ứng dụng tự sinh UUID để minh họa một ID do server quản lý:

~~~java
import jakarta.servlet.Filter;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.ServletRequest;
import jakarta.servlet.ServletResponse;
import jakarta.servlet.annotation.WebFilter;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.slf4j.MDC;

import java.io.IOException;
import java.util.UUID;

@WebFilter(urlPatterns = "/*")
public final class RequestFailureLoggingFilter implements Filter {
    private static final Logger log =
            LoggerFactory.getLogger(RequestFailureLoggingFilter.class);

    @Override
    public void doFilter(ServletRequest servletRequest,
                         ServletResponse servletResponse,
                         FilterChain chain)
            throws IOException, ServletException {
        HttpServletRequest request = (HttpServletRequest) servletRequest;
        HttpServletResponse response = (HttpServletResponse) servletResponse;

        String requestId = UUID.randomUUID().toString();
        request.setAttribute("requestId", requestId);
        response.setHeader("X-Request-ID", requestId);
        MDC.put("requestId", requestId);

        try {
            chain.doFilter(request, response);
        } catch (IOException | ServletException | RuntimeException ex) {
            log.error("Unhandled request requestId={} method={}",
                    requestId, request.getMethod(), ex);
            throw ex;
        } finally {
            MDC.remove("requestId");
        }
    }
}
~~~

Filter trên ghi request ID vào request attribute, response header và MDC của SLF4J. finally luôn xóa MDC vì Tomcat tái sử dụng thread để xử lý request khác. Nếu không xóa, log của request tiếp theo có thể mang nhầm ID.

Ví dụ dùng jakarta.servlet cho Tomcat 10 trở lên. Với Tomcat 9, thay import Servlet bằng namespace javax.servlet tương ứng. Đăng ký filter bằng annotation hoặc web.xml theo quy ước ứng dụng, và tránh đăng ký đồng thời theo cả hai cách.

Filter chỉ bắt exception xảy ra đồng bộ trong lời gọi chain.doFilter(). Nếu servlet khởi chạy async rồi trả quyền điều khiển về container, exception xảy ra sau đó trên worker thread sẽ không đi qua khối catch này. Với async processing, đăng ký AsyncListener để ghi nhận onError() và onTimeout(), đồng thời truyền request ID/MDC sang worker thread một cách tường minh. Sau tác vụ, luôn khôi phục hoặc xóa MDC trên worker thread để tránh rò ngữ cảnh sang tác vụ khác.

Nếu framework đã có exception handler trung tâm, hãy chọn một nơi ghi stack trace. Filter ví dụ nên được điều chỉnh để tránh ghi trùng lỗi mà framework đã log. Không nên bắt Throwable một cách tổng quát trong filter vì có thể can thiệp vào lỗi nghiêm trọng của JVM.

### 4.1. Đưa request ID vào log ứng dụng

Với Logback, pattern có thể in MDC key requestId:

~~~xml
<pattern>%d{yyyy-MM-dd'T'HH:mm:ss.SSS} %-5level [%thread] requestId=%X{requestId} %logger - %msg%n</pattern>
~~~

Nếu dùng Log4j2 hoặc JUL, cấu hình tương ứng để đưa correlation ID vào từng dòng log. Kiểm tra cả log ứng dụng và access log sau khi triển khai; chỉ một nơi có request ID thì chưa đủ để nối toàn bộ chuỗi.

### 4.2. Ghi request ID trong access log

Trong ví dụ AccessLogValve ở phần trước, %{X-Request-ID}o ghi response header do filter tạo. Nếu kiến trúc dùng ID do proxy gửi vào request và ứng dụng đã xác thực giá trị đó, có thể dùng %{X-Request-ID}i để ghi request header. Không nhận một chuỗi tùy ý từ client rồi tin tưởng nó làm ID nội bộ: hãy giới hạn độ dài, ký tự hợp lệ và nguồn được phép để tránh log injection hoặc làm sai lệch việc truy vết.

## 5. Các nguyên nhân thường gặp và hướng điều tra

| Dấu hiệu trong log | Nguyên nhân có thể | Bằng chứng cần kiểm tra |
|---|---|---|
| NullPointerException, IllegalStateException | Giả định sai trong code, trạng thái request hoặc vòng đời object. | Frame ứng dụng đầu tiên, dữ liệu đầu vào đã được kiểm tra, thay đổi gần nhất và đường đi của request. |
| SQLTransientConnectionException, pool timeout | Hết connection, database chậm, connection bị rò hoặc giới hạn pool không phù hợp. | Active/idle/pending connection, thời gian lấy connection, database session, query và network. |
| SQLException, constraint violation | Query sai, dữ liệu không hợp lệ, deadlock hoặc schema không đồng bộ. | SQLState, vendor code, transaction, schema version và log database. Không ghi tham số nhạy cảm của query. |
| SocketTimeoutException, ConnectException | Dịch vụ phụ thuộc chậm, không reachable hoặc timeout không phù hợp. | DNS, route, TLS, upstream latency, retry và timeout từng tầng. |
| JasperException, lỗi compile JSP | JSP sai cú pháp, tag library thiếu hoặc class không tương thích. | Cause sâu nhất, dòng JSP, TLD/JAR và thời điểm deploy. |
| ClassNotFoundException, NoSuchMethodError | Dependency thiếu hoặc không tương thích ở runtime. | Classloader, nguồn JAR, dependency tree và phiên bản Tomcat/JDK. |
| CompletionException, lỗi trong callback | Tác vụ async thất bại nhưng exception bị bọc hoặc không được quan sát. | Worker log, cause, request ID, timeout và listener async. |
| ClientAbortException hoặc IOException khi ghi response | Client/proxy đóng kết nối hoặc hủy request giữa chừng. | Thời điểm ngắt, thời gian response, proxy log và trạng thái kết nối. Không mặc định coi đây là lỗi nghiệp vụ của ứng dụng. |

### 5.1. Lỗi ở tầng database

Khi cause cho thấy không lấy được JDBC connection, hãy kiểm tra connection pool trước khi tăng giới hạn một cách tùy tiện. Xác định connection có được đóng trong finally hoặc try-with-resources, transaction có bị giữ quá lâu, query có chờ lock hay không, và database có đạt giới hạn connection không.

Với query thất bại, phân biệt lỗi kết nối, lỗi cú pháp, lỗi dữ liệu và lỗi transaction. Một SQLIntegrityConstraintViolationException có thể là dữ liệu không hợp lệ cần xử lý như lỗi nghiệp vụ; nó không nhất thiết phải trở thành 500. Ngược lại, database mất kết nối trong lúc xử lý request thường là lỗi server hoặc dependency và cần được ánh xạ theo hợp đồng API.

### 5.2. Lỗi JSP và render view

JasperException thường là lớp bọc do Jasper JSP Engine phát sinh. Đọc các Caused by để tìm lỗi cú pháp JSP, tag không tồn tại, EL gọi method sai hoặc dependency không có ở runtime. Nếu lỗi chỉ xuất hiện sau deploy, kiểm tra WAR mới, tag library và log compile JSP. Xóa cache JSP chỉ trong phạm vi context phù hợp khi có bằng chứng cache biên dịch cũ; thao tác đó không sửa được lỗi cú pháp hoặc dependency.

### 5.3. Timeout ở dịch vụ phụ thuộc

Một request có thể gọi nhiều dịch vụ nối tiếp. Nếu tổng timeout của các tầng không được thiết kế hợp lý, request có thể chờ quá lâu, chiếm worker thread và làm cạn pool. Ghi thời gian bắt đầu/kết thúc của từng lời gọi phụ thuộc, request ID, timeout cấu hình và loại lỗi mạng. Retry chỉ phù hợp với thao tác có thể retry an toàn; retry dồn dập khi upstream đang quá tải có thể làm sự cố nặng hơn.

### 5.4. Lỗi trong xử lý bất đồng bộ

Khi dùng AsyncContext, CompletableFuture, executor hoặc callback, lỗi có thể xảy ra sau khi servlet ban đầu đã trả về. Stack trace khi đó có thể chỉ xuất hiện trên worker thread và không nằm cạnh log request ban đầu. Hãy ghi request ID khi submit tác vụ, giữ nó trong context của tác vụ, xử lý exception trong completion stage hoặc AsyncListener, và ghi rõ timeout/cancel/error. Với CompletableFuture, một tác vụ hoàn tất exceptionally nhưng không có đoạn code quan sát kết quả có thể khiến lỗi chỉ xuất hiện ở bước join hoặc xử lý tiếp theo.

## 6. Thiết kế xử lý lỗi và error page an toàn

Người dùng cần nhận thông báo ổn định, có thể hành động; đội vận hành cần stack trace và ngữ cảnh nội bộ. Hai nhu cầu này nên được xử lý ở hai nơi riêng.

### 6.1. Cấu hình error page cho HTTP 500

Có thể khai báo trang lỗi chung trong WEB-INF/web.xml:

~~~xml
<error-page>
    <error-code>500</error-code>
    <location>/WEB-INF/errors/500.jsp</location>
</error-page>
~~~

Trang JSP nằm trong WEB-INF không thể được truy cập trực tiếp qua URL công khai nhưng container có thể forward đến nó khi xử lý lỗi. Trang lỗi nên hiển thị thông báo chung và request ID nếu có. Không in stack trace, đường dẫn máy chủ, SQL, tên class nội bộ hoặc thông tin kết nối ra response.

Một trang lỗi đơn giản có thể trình bày thông báo “Yêu cầu chưa thể được xử lý” cùng mã yêu cầu. Nếu ứng dụng có framework xử lý exception, cần kiểm tra thứ tự và phạm vi handler để bảo đảm response JSON/HTML vẫn đúng hợp đồng API. Trang lỗi cũng có thể gặp lỗi; khi đó log lỗi đầu tiên và lỗi trong error page có thể xuất hiện nối tiếp nhau.

### 6.2. Không biến mọi exception thành HTTP 200

Không bắt mọi Exception, ghi log rồi trả về trang thành công hoặc JSON có trường success=false nhưng status 200. Client, proxy, monitoring và hệ thống retry sẽ hiểu sai kết quả. Ánh xạ exception theo ý nghĩa:

- Dữ liệu đầu vào không hợp lệ: thường là 400 hoặc 422 theo hợp đồng API.
- Không tìm thấy tài nguyên: 404.
- Không đủ quyền: 403; chưa xác thực: 401.
- Xung đột trạng thái hoặc phiên bản dữ liệu: 409 hoặc status phù hợp với API.
- Lỗi ngoài dự kiến của ứng dụng hoặc dependency: 500, hoặc status khác được hợp đồng quy định như 503 khi dịch vụ tạm thời không sẵn sàng.

Không để exception kỹ thuật của database hoặc thư viện trở thành thông điệp công khai. Chuyển thành thông báo ổn định và gắn request ID để hỗ trợ tra cứu.

### 6.3. Giữ stack trace trong log, không gửi cho client

Trong production, trang lỗi mặc định của container hoặc framework không nên hiển thị chi tiết nội bộ. Với Tomcat, có thể cấu hình ErrorReportValve trong Engine hoặc Host để tắt phần báo cáo chi tiết và thông tin server:

~~~xml
<Valve className="org.apache.catalina.valves.ErrorReportValve"
       showReport="false"
       showServerInfo="false" />
~~~

Hãy kiểm tra vị trí đặt Valve và hành vi của phiên bản Tomcat đang chạy. Ứng dụng vẫn phải có error page hoặc exception handler phù hợp; cấu hình Valve không thay thế logging và xử lý lỗi trong code.

## 7. Quy trình điều tra một HTTP 500 trong production

Thực hiện theo thứ tự để giữ được bằng chứng và tránh thay đổi hệ thống trước khi biết nguyên nhân:

1. **Xác nhận phạm vi:** ghi nhận URL/path, method, thời điểm, timezone, client hoặc gateway, instance Tomcat và status client nhìn thấy.
2. **Tìm access log:** xác nhận request đã đến Tomcat, status thực tế, thời gian xử lý và request ID. Nếu không có request tương ứng, chuyển hướng điều tra sang proxy hoặc gateway.
3. **Tìm log ứng dụng:** dùng request ID hoặc khoảng thời gian hẹp để tìm dòng ERROR, stack trace và ngữ cảnh nghiệp vụ.
4. **Đọc toàn bộ chuỗi lỗi:** theo Caused by, Suppressed, SQLState hoặc exception async. Ghi nhận frame đầu tiên thuộc code ứng dụng và thành phần phụ thuộc được gọi.
5. **Đối chiếu log bên ngoài:** database, cache, message broker, API ngoài, reverse proxy và hệ thống xác thực.
6. **Kiểm tra điều kiện runtime:** phiên bản WAR, Tomcat, JDK, cấu hình, secret reference, pool, timeout và thay đổi triển khai gần nhất.
7. **Tái hiện có kiểm soát:** dùng dữ liệu thử trong môi trường phù hợp, tránh chạy lại thao tác ghi dữ liệu production nếu chưa biết tính idempotent.
8. **Khắc phục và xác minh:** triển khai thay đổi có thể truy vết, gửi request kiểm tra, xác nhận status, response, log và request ID khớp nhau.
9. **Theo dõi sau sửa:** kiểm tra tỷ lệ 500, latency, pool saturation và log lặp lại trong một khoảng thời gian đủ đại diện.

Một ví dụ tìm kiếm log trên Linux:

~~~bash
grep -R -n -F '4b7c1b9e-7f0d-4a2b-9e2f-5f8e7a6c1d30' "$CATALINA_BASE/logs"
~~~

Thay chuỗi UUID bằng request ID thực tế. Với hệ thống log tập trung, dùng truy vấn theo field requestId, service, instance và time range. Tránh chỉ tìm từ khóa ERROR: một số framework ghi lỗi ở mức WARN, còn access log có status 500 nhưng không có stack trace.

### 7.1. Kiểm tra response bằng client

Có thể dùng curl để quan sát status và response header:

~~~bash
curl -i https://example.test/orders/123
~~~

Kiểm tra HTTP/... 500, X-Request-ID và nội dung lỗi chung. Nếu proxy thêm hoặc thay header, so sánh với response khi gọi trực tiếp instance trong môi trường kiểm thử được phép. Không bỏ qua TLS verification trên production để “thử cho chạy”; nếu gặp lỗi TLS, điều tra certificate và trust chain đúng cách.

## 8. Những cách ghi log làm việc điều tra khó hơn

Tránh các kiểu xử lý sau:

~~~java
try {
    processRequest();
} catch (Exception ex) {
    ex.printStackTrace();
    // tiếp tục như thể request thành công
}
~~~

printStackTrace() ghi ra stderr, có thể không đi vào hệ thống log có cấu trúc hoặc không được thu thập. Nuốt exception làm request có thể trả status sai và khiến lỗi gốc biến mất khỏi luồng xử lý.

Một số nguyên tắc nên áp dụng:

- Dùng logger của ứng dụng và truyền Throwable để giữ stack trace.
- Ghi một lần tại ranh giới chịu trách nhiệm xử lý lỗi; tầng dưới wrap exception và giữ cause khi cần thêm ngữ cảnh.
- Không ghi mật khẩu, access token, cookie, session ID, thông tin thẻ, dữ liệu cá nhân hoặc toàn bộ request body một cách mặc định.
- Không nối chuỗi trực tiếp từ dữ liệu client vào log mà không kiểm soát ký tự xuống dòng và độ dài; ưu tiên logging có cấu trúc và field đã chuẩn hóa.
- Dùng request ID để liên kết log; không dùng dữ liệu nhạy cảm làm correlation ID.
- Giữ timestamp, timezone, service name, instance, version và mức log để so sánh giữa nhiều node.
- Đặt retention, rotation và quyền truy cập log phù hợp; kiểm tra dung lượng đĩa để log không làm đầy filesystem.
- Không tăng log level toàn hệ thống vô thời hạn sau khi sự cố đã kết thúc.

## 9. Xác minh sau khi khắc phục

Sau khi triển khai bản sửa, hãy kiểm tra một request thành công và một request lỗi có kiểm soát trong môi trường phù hợp. Xác nhận rằng:

- [ ] Access log ghi đúng status, thời gian xử lý và request ID.
- [ ] Log ứng dụng có cùng request ID và stack trace đầy đủ khi có lỗi chưa xử lý.
- [ ] Chuỗi Caused by và Suppressed vẫn được giữ khi exception được wrap.
- [ ] Response lỗi không để lộ stack trace, SQL, đường dẫn nội bộ hoặc thông tin cấu hình.
- [ ] Lỗi đầu vào dự kiến được ánh xạ thành status 4xx theo hợp đồng API.
- [ ] Lỗi dependency tạm thời được ghi nhận và ánh xạ status phù hợp.
- [ ] Tác vụ async có đường ghi log cho error và timeout, kể cả sau khi filter đồng bộ đã kết thúc.
- [ ] Error page không phát sinh lỗi thứ cấp và không làm thay đổi status ngoài dự kiến.
- [ ] Log không bị nhân đôi qua nhiều tầng và MDC được dọn sau mỗi request/tác vụ.
- [ ] Tỷ lệ HTTP 500 và latency trở lại mức mong đợi sau sửa.

Khi cần tái hiện lỗi, dùng một endpoint hoặc dữ liệu thử chỉ dành cho môi trường kiểm thử. Không tạo lỗi có chủ đích trên production nếu thao tác đó có thể làm hỏng dữ liệu, kích hoạt retry hoặc ảnh hưởng người dùng thật.

## 10. Nguyên tắc vận hành lâu dài

Một hệ thống dễ điều tra sự cố cần ba lớp thông tin gắn kết: access log cho biết request và kết quả, application log cho biết exception cùng ngữ cảnh nghiệp vụ, còn log của dependency cho biết trạng thái database hoặc dịch vụ ngoài. Request ID và timestamp đồng bộ nối các lớp này thành một chuỗi sự kiện.

Khi nhận được HTTP 500, hãy xác nhận request đi qua tầng nào, tìm exception đầu tiên theo request ID, lần theo toàn bộ cause và suppressed, rồi kiểm tra dependency được gọi tại thời điểm đó. Giữ response công khai ngắn gọn và ổn định, đồng thời giữ đầy đủ bằng chứng kỹ thuật trong log có kiểm soát. Quy trình này giúp phân biệt nguyên nhân thật với triệu chứng và rút ngắn thời gian khôi phục dịch vụ Tomcat.
