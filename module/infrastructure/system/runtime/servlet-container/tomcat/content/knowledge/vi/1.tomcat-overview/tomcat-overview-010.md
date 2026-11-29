# Thuật ngữ cốt lõi và lộ trình học Tomcat

Apache Tomcat là một servlet container mã nguồn mở dùng để chạy ứng dụng web Java dựa trên các chuẩn Servlet và những công nghệ web liên quan. Muốn vận hành Tomcat tốt, cần hiểu cách một yêu cầu HTTP đi qua connector và container, cách Tomcat nạp ứng dụng, quản lý servlet, classloader, session và tài nguyên dùng chung. Những khái niệm này cũng là nền tảng để cấu hình TLS, logging, giám sát hiệu năng và xử lý sự cố production.

Bài học này đặt Tomcat trong kiến trúc một ứng dụng web Java, giải thích nhóm thuật ngữ thường gặp trong cấu hình và log, rồi đề xuất lộ trình thực hành từ một ứng dụng WAR đơn giản đến vận hành hệ thống thực tế.

## 1. Tomcat đứng ở đâu trong kiến trúc web Java?

### 1.1. Phân biệt web server, servlet container và application server

Các thuật ngữ này có liên quan nhưng không đồng nghĩa:

| Thành phần | Trách nhiệm chính | Ví dụ hoặc phạm vi |
|---|---|---|
| **Web server** | Tiếp nhận kết nối HTTP, phục vụ nội dung tĩnh, có thể làm reverse proxy hoặc chuyển tiếp request | Apache HTTP Server, Nginx |
| **Servlet container** | Quản lý vòng đời servlet, ánh xạ URL, tạo request/response, chạy filter và listener theo chuẩn Servlet | Apache Tomcat |
| **Application server** | Cung cấp môi trường thực thi rộng hơn, thường bao gồm nhiều dịch vụ Jakarta EE như transaction, messaging hoặc EJB | Các application server Jakarta EE đầy đủ |

Tomcat là servlet container. Nó có thể trực tiếp nhận HTTP, phục vụ file tĩnh và chạy ứng dụng web Java, vì vậy một triển khai nhỏ có thể chỉ cần Tomcat. Trong hệ thống lớn, Tomcat thường nằm sau reverse proxy hoặc load balancer để xử lý TLS ở lớp biên, cân bằng tải, giới hạn lưu lượng và áp dụng chính sách mạng.

Tomcat không phải application server Jakarta EE đầy đủ. Một ứng dụng yêu cầu EJB hoặc các dịch vụ enterprise mà Tomcat không cung cấp sẵn cần một nền tảng khác hoặc cần bổ sung dịch vụ tương ứng. Ngược lại, ứng dụng Servlet, JSP, Jakarta WebSocket và nhiều ứng dụng Spring có thể chạy trên Tomcat.

Có hai cách triển khai thường gặp:

- **Tomcat độc lập (standalone):** cài Tomcat thành một tiến trình riêng, sau đó triển khai WAR vào instance đó.
- **Tomcat nhúng (embedded):** ứng dụng khởi động và quản lý Tomcat bên trong tiến trình Java của chính ứng dụng, thường gặp ở ứng dụng Spring Boot.

Khi đọc tài liệu vận hành, hãy xác định đang làm việc với Tomcat độc lập hay Tomcat nhúng. Cách quản lý cấu hình, vòng đời tiến trình và triển khai sẽ khác nhau.

### 1.2. Các lớp kiến trúc chính

Trong cấu hình Tomcat, cấu trúc container thường được biểu diễn theo cây:

~~~text
Server
└── Service
    ├── Connector (một hoặc nhiều)
    └── Engine
        └── Host
            └── Context (mỗi ứng dụng web)
                └── Wrapper (mỗi servlet)
~~~

Ý nghĩa của từng lớp:

- **Server:** đối tượng gốc đại diện cho toàn bộ instance Tomcat. Nó quản lý các Service và vòng đời khởi động, dừng của instance.
- **Service:** nhóm một hoặc nhiều Connector với một Engine. Connector nhận request rồi chuyển vào Engine của Service đó.
- **Connector:** điểm tiếp nhận kết nối từ client. Connector cấu hình cổng, giao thức, TLS và một số giới hạn kết nối.
- **Engine:** container cấp cao xử lý request sau khi Connector chuyển vào. Engine chọn Host phù hợp dựa trên thông tin request.
- **Host:** đại diện cho một virtual host, thường gắn với một tên máy chủ DNS như **app.example.com**.
- **Context:** đại diện cho một ứng dụng web được triển khai. Context có context path, cấu hình riêng, classloader và session manager.
- **Wrapper:** container đại diện cho một servlet cụ thể trong ứng dụng.

Một Service có một Engine và có thể có nhiều Connector. Ví dụ, cùng một ứng dụng có thể được truy cập qua connector HTTP nội bộ và connector HTTPS, tùy thiết kế triển khai.

### 1.3. Catalina, Coyote và Jasper

Ba tên này xuất hiện thường xuyên trong tài liệu và log:

| Tên | Vai trò |
|---|---|
| **Catalina** | Phần triển khai servlet container của Tomcat; quản lý cây Server, Service, Engine, Host, Context và Wrapper |
| **Coyote** | Framework connector và xử lý giao thức; tiếp nhận kết nối, xử lý HTTP/AJP và chuyển request vào container |
| **Jasper** | Bộ xử lý JSP; dịch JSP thành mã Java, biên dịch và thực thi servlet được tạo ra |

Có thể ghi nhớ: Coyote xử lý lớp giao thức, Catalina quản lý container, Jasper xử lý JSP. Đây là cách phân biệt hữu ích khi tìm nguyên nhân trong log.

### 1.4. Luồng xử lý một HTTP request

Sơ đồ dưới đây mô tả luồng khái quát. Các Valve có thể được gắn ở nhiều cấp container, còn filter thuộc chuỗi xử lý của ứng dụng web.

~~~mermaid
flowchart TD
    A["Client / Browser"] --> B["Connector - Coyote"]
    B --> C["Service"]
    C --> D["Engine - Catalina"]
    D --> E["Chọn Host"]
    E --> F["Chọn Context"]
    F --> G["Pipeline và Valve"]
    G --> H["Ánh xạ Wrapper / Servlet"]
    H --> I["Filter chain"]
    I --> J["Servlet xử lý request"]
    J --> K["HTTP response"]
~~~

Các bước chính:

1. Client mở kết nối đến địa chỉ và cổng của Connector. Nếu dùng HTTPS, quá trình TLS handshake diễn ra theo cấu hình của Connector hoặc lớp proxy phía trước.
2. Connector nhận dữ liệu giao thức, phân tích HTTP và tạo các đối tượng request/response nội bộ.
3. Engine chọn Host theo thông tin máy chủ trong request.
4. Host chọn Context theo context path, sau đó container ánh xạ URL đến Wrapper tương ứng với servlet.
5. Pipeline của container chạy các Valve được cấu hình ở những cấp liên quan. Ứng dụng tiếp tục chạy chuỗi Filter trước khi gọi servlet.
6. Servlet xử lý request, ghi dữ liệu vào response. Response đi ngược ra Connector và được gửi về client.

Việc ánh xạ có thể phức tạp hơn khi ứng dụng dùng forward, include, async processing hoặc reverse proxy. Khi debug, cần xác định request đang dừng ở lớp nào: kết nối, virtual host, context, servlet mapping, filter hay logic ứng dụng.

## 2. Thuật ngữ cần nhận diện khi đọc cấu hình và log

| Thuật ngữ | Ý nghĩa thực tế |
|---|---|
| **Connector** | Cấu hình cổng và giao thức nhận kết nối; ví dụ HTTP/1.1, HTTPS hoặc AJP |
| **Protocol handler** | Thành phần thực hiện giao thức phía sau Connector; ví dụ HTTP NIO |
| **Engine** | Container chọn Host và điều phối xử lý request ở cấp cao |
| **Host** | Virtual host, thường tương ứng với tên miền |
| **Context** | Một ứng dụng web đã triển khai |
| **Context path** | Tiền tố URL của ứng dụng; ví dụ ứng dụng có path **/orders** |
| **Wrapper** | Container đại diện cho một servlet |
| **Servlet mapping** | Quy tắc ánh xạ URL pattern đến servlet |
| **Filter** | Thành phần bao quanh request/response để xử lý xác thực, logging, CORS hoặc biến đổi dữ liệu |
| **Listener** | Thành phần nhận sự kiện vòng đời của ứng dụng, request hoặc session |
| **Pipeline** | Chuỗi xử lý của một container trong Tomcat |
| **Valve** | Thành phần can thiệp vào request ở cấp container, chẳng hạn access log hoặc giới hạn theo địa chỉ IP |
| **Executor** | Thread pool có thể được Connector dùng chung |
| **Realm** | Nguồn xác thực và phân quyền mà container có thể sử dụng |
| **JMX** | Cơ chế quản trị và quan sát các MBean, bao gồm nhiều thông số của Tomcat |
| **JULI** | Hệ thống logging dựa trên Java Util Logging được Tomcat điều chỉnh và tích hợp |

Không nên nhầm Filter với Valve. Filter thuộc API Servlet và được cấu hình trong phạm vi ứng dụng web; Valve là cơ chế của Tomcat, hoạt động ở cấp Engine, Host, Context hoặc Wrapper tùy cấu hình. Filter phù hợp với logic web cần tính di động giữa các servlet container; Valve phù hợp với hành vi gắn với Tomcat.

## 3. Servlet và vòng đời xử lý request

### 3.1. Servlet, Filter và Listener

- **Servlet** nhận request và tạo response. Với HTTP, ứng dụng thường dùng **HttpServlet** và các phương thức như **doGet**, **doPost**, **doPut** hoặc **doDelete**.
- **Filter** có thể kiểm tra hoặc biến đổi request trước khi servlet chạy, rồi kiểm tra hoặc bổ sung response sau khi servlet trả về. Các ứng dụng thường dùng Filter cho xác thực, logging, encoding, CORS và correlation ID.
- **Listener** nhận sự kiện như ứng dụng được khởi tạo hoặc dừng, session được tạo hoặc hủy, hay thuộc tính trong context/session thay đổi.

Một request thường đi qua chuỗi Filter theo thứ tự mapping trước khi đến servlet. Nếu một Filter không gọi **chain.doFilter**, request có thể bị chặn tại đó. Đây là nguyên nhân cần kiểm tra khi URL đúng nhưng servlet không được gọi.

### 3.2. Vòng đời servlet

Với một servlet instance, vòng đời cơ bản gồm:

1. **Nạp và khởi tạo:** container tạo instance khi cần hoặc khi cấu hình yêu cầu khởi tạo sớm.
2. **init():** container gọi một lần sau khi tạo instance để servlet chuẩn bị tài nguyên.
3. **service():** được gọi để xử lý request. Với **HttpServlet**, phương thức này phân phối đến **doGet**, **doPost** và các handler HTTP tương ứng.
4. **destroy():** container gọi khi servlet bị loại bỏ hoặc ứng dụng dừng, để giải phóng tài nguyên.

Điểm quan trọng về concurrency: container thường tái sử dụng cùng một servlet instance để phục vụ nhiều request đồng thời. Vì vậy, không lưu dữ liệu riêng của request vào mutable instance field. Dữ liệu như user hiện tại, request body hoặc kết quả tạm thời nên nằm trong biến cục bộ hoặc đối tượng có phạm vi phù hợp. Nếu servlet cần chia sẻ trạng thái, phải thiết kế đồng bộ và thread-safe.

Ví dụ servlet tối giản:

~~~java
import java.io.IOException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

@WebServlet("/health")
public class HealthServlet extends HttpServlet {
    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response) throws IOException {
        response.setContentType("text/plain;charset=UTF-8");
        response.getWriter().println("OK");
    }
}
~~~

Ví dụ dùng namespace **jakarta.servlet**, phù hợp với các thế hệ Tomcat hỗ trợ Jakarta Servlet. Ứng dụng dùng Tomcat 9 trở xuống thường dùng namespace **javax.servlet**; không thể đổi container mà bỏ qua khác biệt namespace và phiên bản Servlet API.

### 3.3. Thread pool và xử lý bất đồng bộ

Với xử lý đồng bộ thông thường, Tomcat dùng các worker thread để chạy request. Connector có thể dùng thread pool riêng hoặc một Executor được khai báo để chia sẻ giữa nhiều Connector. Khi số request đồng thời tăng, số thread bận, thời gian chờ và tài nguyên downstream như database pool đều ảnh hưởng đến độ trễ.

Servlet API cũng hỗ trợ asynchronous processing. Khi ứng dụng dùng async, request có thể nhường worker thread trong lúc chờ tác vụ I/O hoặc xử lý bất đồng bộ. Vì thế không nên suy luận rằng mỗi kết nối luôn giữ một worker thread trong toàn bộ thời gian tồn tại của kết nối. Hãy đo theo mô hình xử lý thực tế của ứng dụng.

## 4. Ứng dụng web, WAR và triển khai

### 4.1. WAR và cấu trúc ứng dụng

**WAR (Web Application Archive)** là gói triển khai ứng dụng web Java. Một WAR thường có cấu trúc như sau:

~~~text
orders.war
├── index.html
├── assets/
└── WEB-INF/
    ├── web.xml
    ├── classes/
    └── lib/
        ├── library-a.jar
        └── library-b.jar
~~~

- Tài nguyên công khai như HTML, CSS, JavaScript và hình ảnh có thể được phục vụ theo URL.
- **WEB-INF** không được truy cập trực tiếp từ client.
- **WEB-INF/classes** chứa class và resource của ứng dụng.
- **WEB-INF/lib** chứa thư viện JAR được đóng gói cùng ứng dụng.
- **WEB-INF/web.xml** là deployment descriptor; ứng dụng hiện đại có thể khai báo nhiều thành phần bằng annotation, nhưng vẫn có thể dùng **web.xml** khi cần.

Tomcat có thể triển khai WAR hoặc thư mục ứng dụng đã giải nén (exploded deployment). WAR thuận tiện cho phát hành có phiên bản; thư mục giải nén thuận tiện cho một số quy trình phát triển và triển khai được kiểm soát.

### 4.2. Context path và docBase

**Context path** là phần đường dẫn đứng trước URL của ứng dụng. Ví dụ:

- Ứng dụng có context path **/orders** có URL cơ sở **https://example.com/orders**.
- Ứng dụng ROOT có context path rỗng và phục vụ ngay tại **/**.

**docBase** chỉ vị trí nội dung ứng dụng, có thể là WAR hoặc thư mục đã giải nén. **appBase** là thư mục mà Host dùng để tìm ứng dụng triển khai. Tên WAR và cấu hình Context có thể ảnh hưởng đến context path, vì vậy khi gặp lỗi 404 cần kiểm tra cả URL client gửi và cách Tomcat nhận diện ứng dụng.

### 4.3. Các cấu hình và thư mục thường gặp

| Đường dẫn hoặc tên | Mục đích |
|---|---|
| **conf/server.xml** | Cấu hình Server, Service, Connector, Engine, Host và các thành phần container |
| **conf/web.xml** | Cấu hình mặc định ở cấp container cho ứng dụng web |
| **conf/context.xml** | Cấu hình Context mặc định |
| **conf/Catalina/localhost/** | Nơi thường đặt descriptor Context riêng theo Host |
| **conf/catalina.properties** | Thuộc tính và một số cấu hình classloader |
| **conf/logging.properties** | Cấu hình logging của Tomcat |
| **webapps/** | appBase mặc định trong nhiều bản cài đặt, nơi triển khai ứng dụng |
| **logs/** | Log của Tomcat và access log nếu được bật |
| **temp/** | File tạm |
| **work/** | Nội dung sinh ra trong quá trình chạy, chẳng hạn class biên dịch từ JSP |

Các vị trí thực tế có thể thay đổi theo cách cài đặt và cấu hình. Không nên mặc định mọi instance đều dùng thư mục **webapps** hoặc **logs** trong cùng vị trí cài đặt.

### 4.4. CATALINA_HOME và CATALINA_BASE

- **CATALINA_HOME** trỏ đến thư mục cài đặt chứa binary và thư viện nền tảng của Tomcat.
- **CATALINA_BASE** trỏ đến thư mục dữ liệu/cấu hình của một instance cụ thể, thường chứa **conf**, **logs**, **webapps**, **temp** và **work**.

Tách hai đường dẫn này cho phép nhiều instance dùng chung một bộ binary nhưng có cấu hình, ứng dụng và log riêng. Khi điều tra sự cố, cần xác định đúng CATALINA_BASE của tiến trình đang chạy; sửa nhầm cấu hình trong một thư mục cài đặt khác sẽ không tác động đến instance mục tiêu.

## 5. Classloader và tương thích thư viện

Classloader quyết định JVM tìm class ở đâu. Trong Tomcat, có các lớp classloader phục vụ thư viện của JVM, thư viện dùng chung của container và thư viện riêng của từng ứng dụng web.

- Thư viện nền tảng Java được cung cấp bởi JVM.
- **Common classloader** cung cấp các thư viện mà Tomcat và nhiều ứng dụng có thể cùng nhìn thấy, tùy cấu hình.
- **Web application classloader** nạp class và JAR của một ứng dụng, thường từ **WEB-INF/classes** và **WEB-INF/lib**.

Cách tổ chức này giúp cô lập phụ thuộc giữa các ứng dụng. Tuy nhiên, nếu cùng một thư viện hoặc API xuất hiện ở nhiều classloader, ứng dụng có thể gặp lỗi kiểu **ClassCastException**, **LinkageError**, **NoSuchMethodError** hoặc **ClassNotFoundException**.

Một số nguyên tắc thực hành:

1. Không đóng gói Servlet API của container vào WAR như một thư viện runtime thông thường; khi build, dependency API thường được khai báo ở scope phù hợp để container cung cấp.
2. Đặt thư viện dùng riêng cho ứng dụng trong **WEB-INF/lib**.
3. Chỉ đưa thư viện lên vùng dùng chung khi thực sự cần chia sẻ và đã đánh giá tương thích giữa các ứng dụng.
4. Khi gặp lỗi class, kiểm tra cả phiên bản JAR, vị trí JAR và classloader đã nạp class; tên class giống nhau không đảm bảo hai class có thể thay thế nhau nếu được nạp bởi hai classloader khác nhau.

### 5.1. Khác biệt javax và jakarta

Một thay đổi lớn trong hệ sinh thái Servlet là chuyển namespace từ package **javax** sang package **jakarta**. Tomcat 9 và các thế hệ cũ dùng API Servlet thuộc namespace **javax.servlet**; Tomcat 10 trở đi dùng namespace **jakarta.servlet**.

Vì vậy, khi nâng cấp Tomcat:

- Kiểm tra phiên bản Servlet/Jakarta API mà ứng dụng biên dịch và sử dụng.
- Kiểm tra framework, thư viện và filter bên thứ ba có hỗ trợ namespace mới không.
- Biên dịch và kiểm thử lại ứng dụng trên đúng phiên bản Tomcat đích.
- Không đưa đồng thời hai bộ API vào WAR với kỳ vọng chúng tương thích tự động.

Một lỗi triển khai sau nâng cấp có thể không nằm ở cấu hình Connector; nguyên nhân có thể là ứng dụng vẫn tham chiếu **javax.servlet** trong khi container yêu cầu **jakarta.servlet**.

## 6. Session, JNDI và tài nguyên dùng chung

### 6.1. HTTP session

HTTP về bản chất không lưu trạng thái giữa các request. Ứng dụng dùng **HttpSession** để gắn dữ liệu phía server với một phiên người dùng. Trình duyệt thường gửi session identifier qua cookie **JSESSIONID**; Tomcat dùng giá trị đó để tìm session tương ứng.

Cần phân biệt:

- Cookie **JSESSIONID** là mã định danh phiên, không phải toàn bộ dữ liệu session.
- Dữ liệu session thường được giữ trong bộ nhớ của instance, trừ khi cấu hình cơ chế lưu trữ hoặc clustering khác.
- Nếu đặt nhiều Tomcat sau load balancer, cần thiết kế affinity/sticky session hoặc cơ chế chia sẻ/replicate session phù hợp.
- Không nên mặc định session tự động được đồng bộ giữa các node.

Về bảo mật, cookie session cần được bảo vệ bằng các thuộc tính phù hợp như **Secure**, **HttpOnly** và chính sách **SameSite**. Ứng dụng nên đổi session ID sau khi xác thực hoặc khi có thay đổi quyền quan trọng để giảm nguy cơ session fixation. Tránh lưu bí mật dài hạn hoặc dữ liệu quá lớn trong session.

### 6.2. JNDI và DataSource

**JNDI (Java Naming and Directory Interface)** cung cấp cơ chế tra cứu tài nguyên theo tên. Trong Tomcat, ứng dụng có thể tra cứu một DataSource được container cấu hình thay vì tự tạo kết nối database cho từng request.

DataSource thường quản lý connection pool: ứng dụng mượn kết nối khi cần và trả lại sau khi dùng. Connection pool giúp giảm chi phí mở kết nối nhưng cũng là tài nguyên hữu hạn. Nếu ứng dụng không đóng connection, pool có thể cạn và request bắt đầu chờ hoặc lỗi.

Khi cấu hình JNDI, cần xác định rõ:

- Tên resource mà ứng dụng tra cứu.
- JDBC driver và phiên bản tương thích.
- Giới hạn pool, thời gian chờ và chính sách kiểm tra kết nối.
- Nơi lưu thông tin xác thực; tránh commit mật khẩu production vào repository.
- Vòng đời đóng resource khi ứng dụng hoặc instance dừng.

Khi sự cố database xuất hiện, kiểm tra cả pool của Tomcat và pool do framework/application quản lý. Không phải mọi ứng dụng chạy trên Tomcat đều dùng JNDI DataSource; nhiều ứng dụng tự quản lý pool bằng framework.

## 7. Connector, TLS và reverse proxy

### 7.1. Connector và giao thức

Connector là ranh giới giữa kết nối mạng và container. Một số khái niệm thường đi cùng Connector:

- **Port:** cổng mà Connector lắng nghe.
- **Protocol:** giao thức được xử lý, thường là HTTP/1.1 hoặc AJP tùy nhu cầu.
- **TLS:** lớp mã hóa và xác thực máy chủ cho HTTPS.
- **maxConnections:** giới hạn số kết nối được chấp nhận đồng thời theo cấu hình Connector.
- **maxThreads:** giới hạn worker thread xử lý request khi Connector dùng thread pool tương ứng.
- **acceptCount:** số kết nối có thể chờ trong hàng đợi khi giới hạn xử lý đã đạt.
- **connectionTimeout:** thời gian chờ ở một số giai đoạn đọc kết nối/request, theo ngữ nghĩa của Connector và phiên bản Tomcat.

Ví dụ Connector HTTP/1.1 tối giản trong **server.xml**:

~~~xml
<Connector
    port="8080"
    protocol="HTTP/1.1"
    connectionTimeout="20000"
    redirectPort="8443" />
~~~

Đây là ví dụ để nhận diện cấu trúc cấu hình, không phải bộ thông số production tối ưu. Port, timeout và giới hạn cần được chọn theo lưu lượng, mô hình proxy, tài nguyên máy và hành vi ứng dụng.

### 7.2. HTTPS và reverse proxy

TLS có thể được kết thúc trực tiếp tại Tomcat hoặc tại reverse proxy/load balancer phía trước. Khi TLS kết thúc ở proxy, kết nối từ proxy đến Tomcat có thể dùng mạng nội bộ; tuy vậy cần bảo vệ đường truyền nội bộ theo mô hình đe dọa và chính sách bảo mật của hệ thống.

Khi chạy sau proxy, Tomcat cần nhận diện đúng thông tin scheme, host và địa chỉ client gốc. Nếu cấu hình proxy header không đúng hoặc tin cậy header từ mọi nguồn, ứng dụng có thể tạo redirect sai, ghi log sai IP hoặc đưa ra quyết định bảo mật dựa trên dữ liệu giả mạo. Chỉ tin cậy header do proxy đáng tin cậy ghi đè và giới hạn đường truy cập trực tiếp đến Tomcat.

AJP là giao thức nhị phân thường dùng để kết nối một số web server với Tomcat. Chỉ bật khi kiến trúc thực sự cần; giới hạn nó vào mạng tin cậy, cấu hình secret theo phiên bản và không công khai cổng AJP ra Internet.

## 8. Logging, monitoring và vận hành

### 8.1. Các loại log

Tomcat thường có nhiều nhóm log với mục đích khác nhau:

- **Catalina log:** thông tin khởi động, dừng, lỗi container và các sự kiện hệ thống.
- **Localhost log:** sự kiện gắn với Host hoặc ứng dụng, tùy cấu hình logging.
- **Manager log:** hoạt động của ứng dụng quản trị Manager nếu được bật.
- **Access log:** từng request HTTP, thường gồm thời điểm, URL, status code, thời gian xử lý và thông tin client theo pattern cấu hình.
- **Application log:** log do ứng dụng hoặc framework ghi ra.

Tomcat tích hợp JULI dựa trên Java Util Logging. Ứng dụng có thể dùng logging framework riêng, vì vậy cần hiểu log của container và log của ứng dụng được định tuyến đến đâu. Không giả định mọi môi trường đều có một file **catalina.out**; file này thường liên quan cách script/OS chuyển stdout và stderr.

Khi điều tra, ghép access log với application log bằng timestamp, request ID hoặc correlation ID. Một dòng access log status 500 cho biết request thất bại, nhưng stack trace ứng dụng mới thường giải thích nguyên nhân.

### 8.2. JMX và chỉ số cần theo dõi

JMX cho phép quan sát nhiều MBean của Tomcat và JVM. Một dashboard vận hành nên kết hợp chỉ số ở nhiều lớp:

| Lớp | Chỉ số nên theo dõi | Dấu hiệu cần điều tra |
|---|---|---|
| HTTP/Connector | Request rate, status code, latency, số kết nối, thread bận | Tăng 5xx, độ trễ cao, thread pool gần cạn |
| JVM | Heap usage, garbage collection, pause time, thread count | Heap tăng liên tục, GC dày, pause kéo dài |
| Ứng dụng | Error rate, thời gian xử lý theo endpoint, session count | Một endpoint chậm hoặc lỗi tăng đột biến |
| Database/pool | Active/idle connection, wait time, timeout | Pool cạn, request chờ lấy kết nối |
| Hệ điều hành | CPU, RAM, disk, file descriptor, network | CPU bão hòa, thiếu bộ nhớ hoặc cạn tài nguyên hệ thống |

Bảo vệ các giao diện quản trị và JMX remote. Không mở Manager, Host Manager hoặc JMX không xác thực ra Internet. Quyền truy cập cần được giới hạn theo mạng, danh tính và vai trò vận hành.

### 8.3. Khởi động, dừng và triển khai có kiểm soát

Một quy trình vận hành cơ bản nên có:

1. Xác định đúng phiên bản Java, Tomcat và CATALINA_BASE.
2. Kiểm tra cấu hình và tài nguyên cần thiết trước khi khởi động.
3. Khởi động theo cơ chế quản lý tiến trình của môi trường, chẳng hạn service manager hoặc container runtime.
4. Kiểm tra log startup, trạng thái ứng dụng và health endpoint.
5. Triển khai artifact có phiên bản, theo dõi quá trình deploy và kiểm tra request thực tế.
6. Khi dừng, dùng quy trình graceful shutdown để request đang xử lý có thời gian hoàn tất theo giới hạn đã đặt.
7. Ghi nhận phiên bản artifact, cấu hình và thời điểm thay đổi để có thể rollback.

Không nên sửa trực tiếp file trong một ứng dụng đang triển khai mà không có quy trình phát hành rõ ràng. Thay đổi một phần thư viện hoặc class có thể tạo trạng thái ứng dụng không nhất quán.

## 9. Hiệu năng và xử lý sự cố production

### 9.1. Những giới hạn thường bị nhầm lẫn

- Tăng **maxThreads** không tự động làm ứng dụng nhanh hơn. Nếu database pool chỉ có ít kết nối, nhiều thread hơn có thể chỉ làm tăng số request chờ database.
- **maxConnections** và **maxThreads** đo hai khía cạnh khác nhau: số kết nối được chấp nhận và số worker thread có thể xử lý đồng bộ.
- Tăng heap không giải quyết được memory leak; nó có thể chỉ trì hoãn thời điểm lỗi.
- Tăng timeout có thể che giấu một downstream đang chậm và làm request giữ tài nguyên lâu hơn.
- Bật compression hoặc cache chỉ có lợi khi phù hợp với loại nội dung, CPU và mô hình truy cập.

Hãy đo baseline, thay đổi từng nhóm thông số, chạy tải đại diện và so sánh latency percentile, throughput, error rate, CPU, heap, GC và pool saturation. Không sao chép nguyên xi thông số từ một máy chủ khác.

### 9.2. Cách khoanh vùng theo triệu chứng

| Triệu chứng | Điểm cần kiểm tra đầu tiên |
|---|---|
| Tomcat không khởi động | Phiên bản Java, log startup, cú pháp **server.xml**, cổng bị chiếm, quyền truy cập file |
| 404 | Context path, Host, WAR đã deploy chưa, servlet mapping, URL và reverse proxy rewrite |
| 401/403 | Cấu hình authentication/authorization, Realm, security constraint, Filter và proxy |
| 500 | Stack trace ứng dụng, exception chain, dependency và dữ liệu đầu vào |
| 502/503 từ proxy | Tomcat có lắng nghe không, health check, deploy state, timeout và kết nối giữa proxy với backend |
| Request chậm | Access log, thread dump, database pool, downstream latency, GC pause và CPU |
| **ClassNotFoundException** | JAR thiếu, scope dependency, vị trí thư viện và classloader |
| **NoSuchMethodError** hoặc **LinkageError** | Xung đột phiên bản JAR hoặc API không tương thích |
| Session mất khi qua nhiều node | Sticky session, cấu hình session replication/persistence và cookie domain/path |
| Bộ nhớ tăng theo thời gian | Heap dump, object retention, session lớn, cache không giới hạn và tài nguyên không được giải phóng |

Một trình tự điều tra hiệu quả:

1. Xác định phạm vi ảnh hưởng, thời điểm bắt đầu và thay đổi gần nhất.
2. Dùng access log để tìm endpoint, status code và latency bất thường.
3. Đối chiếu application log bằng timestamp hoặc request ID.
4. Kiểm tra JMX/metrics để xác định bottleneck nằm ở Connector, thread pool, JVM hay database pool.
5. Nếu thread bị kẹt hoặc chờ lâu, lấy nhiều thread dump cách nhau một khoảng thời gian để so sánh trạng thái.
6. Nếu nghi ngờ memory leak, thu thập heap dump theo quy trình an toàn và phân tích object giữ tham chiếu.
7. Khôi phục dịch vụ bằng biện pháp có kiểm soát, sau đó ghi lại nguyên nhân gốc và hành động phòng ngừa.

Các công cụ JVM như **jcmd** và **jstack** có thể hỗ trợ lấy thông tin tiến trình. Cần xác định đúng PID, quyền thực thi và dung lượng đĩa trước khi tạo dump; heap dump có thể lớn và chứa dữ liệu nhạy cảm.

## 10. Lộ trình học Tomcat theo từng giai đoạn

Lộ trình dưới đây đi từ khả năng giải thích kiến trúc đến khả năng tự triển khai, bảo vệ và xử lý sự cố. Mỗi giai đoạn nên có một kết quả thực hành để kiểm chứng kiến thức.

| Giai đoạn | Nội dung cần nắm | Bài thực hành và kết quả |
|---|---|---|
| 1. Nền tảng web Java | HTTP request/response, Servlet, WAR, JVM, classpath | Giải thích được vai trò của servlet container và tạo một ứng dụng web Java nhỏ |
| 2. Cài đặt và kiến trúc | CATALINA_HOME/BASE, Server, Service, Connector, Engine, Host, Context | Khởi động Tomcat, đọc **server.xml**, xác định luồng request từ cổng đến Context |
| 3. Deploy ứng dụng | WAR, exploded deployment, context path, appBase, web.xml, annotation | Build WAR, triển khai, truy cập endpoint và xác minh log |
| 4. Servlet runtime | Servlet lifecycle, Filter, Listener, mapping, thread safety, async | Viết servlet và filter, kiểm tra lifecycle, mô phỏng nhiều request đồng thời |
| 5. Classloader và dependency | Common loader, webapp loader, **WEB-INF/lib**, namespace javax/jakarta | Tạo ứng dụng có dependency, xử lý một lỗi classpath và kiểm tra tương thích phiên bản |
| 6. State và resource | HttpSession, cookie, JNDI, DataSource, connection pool | Tạo luồng đăng nhập/session và kết nối database qua pool |
| 7. Bảo mật và mạng | HTTPS/TLS, reverse proxy, proxy headers, AJP, quyền Manager | Cấu hình HTTPS hoặc mô hình proxy thử nghiệm, kiểm tra cookie và giới hạn cổng quản trị |
| 8. Quan sát và tuning | JULI, access log, JMX, thread pool, JVM metrics, GC | Tạo dashboard chỉ số, chạy tải thử và giải thích một bottleneck |
| 9. Production troubleshooting | 404/500/503, thread dump, heap dump, deploy rollback, graceful shutdown | Diễn tập một sự cố có kiểm soát, khoanh vùng nguyên nhân và viết báo cáo xử lý |

### 10.1. Bài lab đầu tiên: chạy và kiểm tra Tomcat

Sau khi cài JDK và giải nén Tomcat tương thích với ứng dụng, đặt biến môi trường phù hợp cho hệ điều hành. Ví dụ chạy foreground:

~~~bash
# Linux hoặc macOS
$CATALINA_HOME/bin/catalina.sh run
~~~

~~~bat
REM Windows
%CATALINA_HOME%\bin\catalina.bat run
~~~

Mở **http://localhost:8080** nếu Connector đang lắng nghe ở cổng mặc định và không có cấu hình thay đổi. Có thể kiểm tra phản hồi bằng:

~~~bash
curl -i http://localhost:8080/
~~~

Tiếp theo, triển khai một WAR có endpoint health đơn giản vào appBase của Host, truy cập endpoint theo context path và xác minh:

- WAR đã được deploy và Context có trạng thái hoạt động.
- URL trả về status code mong đợi.
- Access log ghi nhận request.
- Application log và Catalina log không có lỗi khởi tạo.
- Dừng Tomcat theo cách graceful và quan sát log shutdown.

Nếu dùng Tomcat nhúng, hãy thực hiện bài lab tương đương bằng cách chạy ứng dụng và quan sát Connector, log, endpoint health trong tiến trình ứng dụng.

### 10.2. Bài lab vận hành tiếp theo

Sau bài đầu tiên, mở rộng từng bước:

1. Tạo một Filter ghi request ID và thời gian xử lý.
2. Thêm session và quan sát cookie **JSESSIONID** qua trình duyệt.
3. Cấu hình DataSource thử nghiệm và kiểm tra hành vi khi pool hết kết nối.
4. Bật access log, đối chiếu request chậm với application log.
5. Dùng JMX quan sát thread pool và heap trong lúc chạy tải.
6. Đưa Tomcat sau reverse proxy trong môi trường thử nghiệm, kiểm tra scheme và client IP được ghi nhận.
7. Tạo một lỗi có kiểm soát như sai context path hoặc thiếu dependency, rồi thực hành khoanh vùng bằng log.

Không đưa dữ liệu production, mật khẩu thật hoặc chứng thư riêng vào môi trường lab dùng chung.

## 11. Các nhầm lẫn thường gặp cần tránh

- **Tomcat và Apache HTTP Server là một:** hai sản phẩm có vai trò khác nhau; chúng có thể phối hợp trong cùng kiến trúc.
- **Một Context tương đương một servlet:** Context là ứng dụng web; bên trong có thể có nhiều servlet, filter, listener và resource.
- **Mỗi request tạo một servlet instance:** container thường tái sử dụng instance, vì vậy servlet phải an toàn khi nhiều thread gọi đồng thời.
- **Session là cookie:** cookie thường chỉ mang session ID; dữ liệu session được quản lý phía server.
- **Thư viện nằm trong máy là ứng dụng sẽ nhìn thấy:** khả năng nhìn thấy phụ thuộc classloader và vị trí thư viện.
- **Tăng thread là giải pháp cho mọi tình trạng quá tải:** bottleneck có thể nằm ở database, downstream, CPU, lock hoặc GC.
- **Deploy thành công nghĩa là ứng dụng khỏe:** cần kiểm tra endpoint, log, dependency và hành vi thực tế sau deploy.
- **HTTPS ở proxy nghĩa là có thể tin mọi forwarded header:** chỉ tin header từ proxy đã được xác thực và giới hạn truy cập phù hợp.

## 12. Tự kiểm tra kiến thức

Trước khi chuyển sang bài chuyên sâu về Connector hoặc triển khai WAR, hãy tự trả lời được các câu hỏi sau:

1. Connector, Engine, Host và Context khác nhau ở điểm nào?
2. Catalina, Coyote và Jasper phụ trách những phần nào?
3. Một request đi từ HTTP Connector đến servlet qua các bước chính nào?
4. Vì sao không nên lưu dữ liệu riêng của request trong mutable field của servlet?
5. WAR, context path, appBase và docBase liên hệ với nhau như thế nào?
6. Vì sao một ứng dụng dùng **javax.servlet** có thể không chạy trên Tomcat dùng **jakarta.servlet**?
7. **JSESSIONID** chứa dữ liệu session hay chỉ là mã định danh?
8. Vì sao tăng **maxThreads** có thể làm database pool quá tải hơn?
9. Khi nhận 404, 500 hoặc 503, nên bắt đầu kiểm tra ở lớp nào?
10. Cần theo dõi những chỉ số nào để biết Tomcat đang nghẽn ở Connector, JVM hay database?

Nếu chưa giải thích được một câu hỏi bằng sơ đồ hoặc một ví dụ triển khai, hãy quay lại phần tương ứng và thực hành trên một instance Tomcat thử nghiệm.

## 13. Kết quả cần đạt sau bài học

Sau khi hoàn thành bài này, người học cần:

- Mô tả được Tomcat là servlet container và phân biệt nó với web server hoặc application server.
- Đọc được cấu trúc Server, Service, Connector, Engine, Host, Context và Wrapper.
- Giải thích được luồng request, vòng đời servlet và các vai trò của Filter, Listener, Valve.
- Nhận diện được WAR, context path, classloader, session và JNDI DataSource.
- Biết vị trí các cấu hình, log và chỉ số vận hành quan trọng.
- Có lộ trình thực hành để tiến tới cấu hình TLS, logging, monitoring, tuning và xử lý sự cố production.

Đây là nền móng thuật ngữ và kiến trúc cho các bài tiếp theo. Khi làm việc với một hệ thống thực tế, hãy luôn nối từng khái niệm với một bằng chứng quan sát được: cấu hình, log, metric, thread dump hoặc hành vi của request.

