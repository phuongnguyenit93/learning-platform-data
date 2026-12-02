# Servlet container, HTTP server và application server

Trong một hệ thống Java web, các thuật ngữ **HTTP server**, **servlet container** và **application server** thường xuất hiện cùng nhau. Chúng có thể cùng tham gia xử lý một request, nhưng đảm nhiệm những lớp trách nhiệm khác nhau. Hiểu đúng ranh giới này giúp chọn kiến trúc triển khai, cấu hình Tomcat và xử lý sự cố mà không nhầm lẫn giữa tầng mạng, môi trường chạy ứng dụng web và nền tảng dịch vụ doanh nghiệp.

Apache Tomcat có thể nhận kết nối HTTP, phục vụ tài nguyên tĩnh và chạy ứng dụng dựa trên Servlet. Vì vậy Tomcat có một số khả năng thường thấy ở HTTP server, đồng thời là servlet container. Tuy nhiên, Tomcat không phải một Jakarta EE application server đầy đủ. Muốn xác định thành phần nào phù hợp, cần nhìn vào giao thức mà nó xử lý, API mà nó cung cấp và dịch vụ mà ứng dụng cần.

## 1. Phân biệt theo trách nhiệm

Ba khái niệm có thể hiểu qua ba câu hỏi:

- **HTTP server:** Thành phần nào tiếp nhận và xử lý giao tiếp HTTP giữa client với hệ thống?
- **Servlet container:** Thành phần nào cung cấp môi trường thực thi và quản lý vòng đời các thành phần tuân theo Jakarta Servlet?
- **Application server:** Thành phần nào cung cấp một nền tảng runtime cùng nhiều dịch vụ cấp ứng dụng, thường bao gồm cả servlet container và các dịch vụ doanh nghiệp?

| Khía cạnh | HTTP server | Servlet container | Application server |
|---|---|---|---|
| Trách nhiệm chính | Giao tiếp HTTP, định tuyến và phân phối request | Chạy ứng dụng web theo Servlet API | Cung cấp runtime và các dịch vụ nền tảng cho ứng dụng |
| Đầu vào thường gặp | Kết nối HTTP/HTTPS | Request được ánh xạ tới ứng dụng web | Request và các lời gọi dịch vụ trong ứng dụng |
| Chức năng tiêu biểu | TLS, static files, reverse proxy, cache, giới hạn request | Servlet, Filter, Listener, session, dispatching | Servlet cùng transaction, messaging, dependency injection, persistence và các dịch vụ khác tùy nền tảng |
| Ví dụ | Nginx, Apache HTTP Server, Caddy | Apache Tomcat, Eclipse Jetty | WildFly, Payara, GlassFish, Open Liberty |
| Quan hệ với Tomcat | Tomcat có HTTP Connector và có thể phục vụ HTTP | Đây là vai trò cốt lõi của Tomcat | Tomcat không cung cấp toàn bộ nền tảng Jakarta EE |

Đây là cách phân loại theo vai trò, không phải ba nhóm sản phẩm hoàn toàn tách biệt. Một sản phẩm có thể đảm nhiệm nhiều vai trò. Chẳng hạn, Tomcat vừa có HTTP Connector vừa thực thi Servlet; một application server đầy đủ thường cũng chứa HTTP listener và servlet container.

## 2. HTTP server: lớp giao tiếp HTTP

HTTP server là thành phần đứng ở phía giao tiếp với client. Nó tiếp nhận kết nối, đọc request HTTP, áp dụng các chính sách giao tiếp và trả response. Khi chạy trên HTTPS, thành phần này còn có thể thực hiện hoặc tham gia quá trình TLS handshake và quản lý chứng chỉ.

Các trách nhiệm phổ biến gồm:

1. **Tiếp nhận kết nối:** lắng nghe địa chỉ IP và cổng, quản lý kết nối TCP, keep-alive và các phiên bản HTTP được hỗ trợ.
2. **Xử lý giao thức:** phân tích request line, header, body và tạo response đúng định dạng.
3. **Phục vụ nội dung tĩnh:** trả HTML, CSS, JavaScript, hình ảnh, font và các file tải xuống.
4. **Định tuyến request:** chọn upstream hoặc ứng dụng đích dựa trên host, path, header hay quy tắc cấu hình.
5. **Reverse proxy và cân bằng tải:** chuyển request đến một hoặc nhiều backend, kiểm tra trạng thái backend và phân phối lưu lượng.
6. **Chính sách biên:** giới hạn kích thước body, timeout, tốc độ request, nén dữ liệu, cache và một số quy tắc bảo vệ ở tầng HTTP.

Nginx, Apache HTTP Server và Caddy thường được đặt ở lớp này. Ví dụ, Nginx có thể nhận HTTPS từ trình duyệt, phục vụ file CSS và hình ảnh trực tiếp, sau đó chuyển các request động đến Tomcat.

HTTP server không tự động trở thành môi trường chạy Java Servlet. Một HTTP server có thể chuyển tiếp request tới một ứng dụng Java thông qua reverse proxy HTTP hoặc một giao thức kết nối backend được hỗ trợ. Việc thực thi Servlet vẫn do servlet container đảm nhiệm.

### Ví dụ: HTTP server đứng trước Tomcat

Giả sử website dùng domain **app.example.com**. Nginx lắng nghe cổng công khai 443, kết thúc TLS và chuyển request động tới Tomcat ở mạng nội bộ:

~~~nginx
server {
    listen 443 ssl;
    server_name app.example.com;

    ssl_certificate     /etc/nginx/certs/app.crt;
    ssl_certificate_key /etc/nginx/certs/app.key;

    location / {
        proxy_pass http://127.0.0.1:8080;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
~~~

Đây là ví dụ minh họa vai trò của reverse proxy, không phải cấu hình production hoàn chỉnh. Khi triển khai thực tế cần cấu hình chứng chỉ, TLS protocol, timeout, giới hạn request, log, health check và chính sách tin cậy đối với các header chuyển tiếp. Tomcat chỉ nên tin các header này khi request đến từ proxy đáng tin cậy đã được kiểm soát.

## 3. Servlet container: môi trường thực thi ứng dụng web Java

Servlet container là runtime triển khai các thành phần tuân theo Jakarta Servlet Specification. Trong các phiên bản cũ, đặc tả này thuộc Java EE và dùng namespace **javax.servlet**; các phiên bản Jakarta EE mới dùng namespace **jakarta.servlet**. Mã nguồn, thư viện và phiên bản Tomcat phải tương thích với namespace và phiên bản đặc tả mà ứng dụng yêu cầu.

Ứng dụng web thường được đóng gói thành file WAR hoặc triển khai dưới dạng một web application trong container. Container cung cấp môi trường để ứng dụng nhận request và tạo response mà không phải tự quản lý socket HTTP, luồng kết nối hay toàn bộ vòng đời của servlet.

Các trách nhiệm chính của servlet container gồm:

- **Nạp và triển khai ứng dụng:** đọc cấu trúc ứng dụng web, cấu hình deployment descriptor nếu có, phát hiện hoặc đăng ký servlet, filter và listener.
- **Quản lý vòng đời:** tạo instance, gọi các callback khởi tạo và hủy theo quy định của Servlet API.
- **Ánh xạ URL:** xác định servlet phù hợp với request dựa trên URL pattern và cấu hình của ứng dụng.
- **Tạo request và response:** cung cấp các đối tượng API để servlet đọc thông tin request, ghi response, xử lý header, cookie và body.
- **Chạy filter chain:** cho phép filter kiểm tra, bổ sung hoặc biến đổi request/response trước và sau khi servlet xử lý.
- **Quản lý session:** hỗ trợ định danh và duy trì trạng thái người dùng qua nhiều request, thường thông qua cookie session như **JSESSIONID**.
- **Điều phối request:** hỗ trợ forward, include, error dispatch và asynchronous processing theo đặc tả.
- **Bảo mật web:** thực thi các cơ chế xác thực, phân quyền và ràng buộc bảo mật ở phạm vi mà container hỗ trợ.
- **Cách ly ứng dụng:** quản lý classloader, tài nguyên và cấu hình riêng cho từng web application trong giới hạn của mô hình container.

Servlet container không quyết định toàn bộ nghiệp vụ của ứng dụng. Nó cung cấp môi trường và hợp đồng kỹ thuật để mã ứng dụng chạy. Quy tắc tính giá, xử lý đơn hàng, kiểm tra tồn kho hay truy vấn nghiệp vụ vẫn thuộc về ứng dụng và các dịch vụ mà ứng dụng sử dụng.

### Request được container xử lý như thế nào?

Một request đi vào servlet container thường trải qua các bước khái quát:

1. Connector nhận kết nối và phân tích giao thức.
2. Container xác định web application dựa trên host và context path.
3. Container tìm servlet được ánh xạ với URL.
4. Các filter phù hợp được gọi theo thứ tự cấu hình.
5. Servlet xử lý request và tạo response.
6. Các filter hoàn tất xử lý, sau đó container gửi response về client.

Với ứng dụng Spring MVC, servlet thường là **DispatcherServlet**. Servlet này tiếp nhận request từ container rồi điều phối tiếp đến controller phù hợp. Spring quản lý nhiều thành phần trong application context của nó; Tomcat vẫn chịu trách nhiệm thực thi servlet theo hợp đồng Servlet API.

## 4. Tomcat đảm nhiệm vai trò servlet container ra sao?

Tomcat được thiết kế chủ yếu để triển khai ứng dụng web Java dựa trên Servlet. Kiến trúc của Tomcat có các thành phần phối hợp với nhau:

- **Coyote** cung cấp lớp connector, tiếp nhận kết nối và xử lý giao thức như HTTP để chuyển request vào container.
- **Catalina** là phần container thực thi mô hình Servlet. Cấu trúc thường được mô tả qua Engine, Host, Context và Wrapper; các cấp này giúp định tuyến request đến đúng ứng dụng và servlet.
- **Jasper** xử lý JavaServer Pages (JSP), bao gồm việc biên dịch JSP thành mã Java và thực thi kết quả trong môi trường web.

Sơ đồ dưới đây mô tả đường đi khái quát của một request khi Nginx đứng trước Tomcat:

~~~mermaid
flowchart LR
    U["Browser / API client"] --> P["Nginx hoặc HTTP server"]
    P --> C["Tomcat Connector<br/>Coyote"]
    C --> E["Catalina<br/>Engine → Host → Context → Wrapper"]
    E --> F["Filter chain"]
    F --> S["Servlet<br/>ví dụ DispatcherServlet"]
    S --> A["Application logic"]
    A --> D["Database / external services"]
~~~

Trong sơ đồ, Nginx đảm nhiệm các chính sách ở biên và chuyển request đến backend. Coyote tiếp nhận kết nối tại Tomcat. Catalina tìm đúng web application và servlet. Servlet chuyển tiếp công việc đến các thành phần nghiệp vụ. Cơ sở dữ liệu và dịch vụ ngoài là các dependency của ứng dụng, không phải chức năng mặc định của servlet container.

Nginx là thành phần tùy chọn. Với hệ thống nhỏ hoặc môi trường nội bộ, client có thể kết nối trực tiếp đến HTTP Connector của Tomcat. Khi đó Tomcat vừa nhận HTTP vừa thực thi ứng dụng Servlet. Trong môi trường production, một reverse proxy hoặc load balancer thường được thêm vào để quản lý TLS, routing, giới hạn lưu lượng và phân phối request.

## 5. Application server: nền tảng runtime cấp ứng dụng

Application server là khái niệm rộng hơn servlet container. Trong hệ sinh thái Java, thuật ngữ này thường chỉ một runtime cung cấp nhiều dịch vụ nền tảng để triển khai ứng dụng doanh nghiệp. Một Jakarta EE application server đầy đủ triển khai tập hợp đặc tả Jakarta EE tương ứng với phiên bản của nó.

Ngoài khả năng chạy ứng dụng web dựa trên Servlet, một application server có thể cung cấp các dịch vụ như:

- **Dependency injection và quản lý thành phần:** ví dụ CDI để quản lý bean và vòng đời thành phần.
- **Persistence:** tích hợp Jakarta Persistence (JPA) để làm việc với dữ liệu quan hệ.
- **Transaction:** hỗ trợ Jakarta Transactions (JTA), bao gồm điều phối transaction trong các tình huống phù hợp.
- **Messaging:** hỗ trợ Jakarta Messaging (JMS) để trao đổi thông điệp bất đồng bộ.
- **Web service và API:** có thể cung cấp Jakarta RESTful Web Services hoặc các công nghệ web service khác.
- **Security:** cơ chế xác thực, phân quyền và tích hợp danh tính ở cấp nền tảng.
- **Naming và resource management:** đăng ký, tra cứu tài nguyên như DataSource thông qua JNDI và quản lý pool kết nối.
- **Quản trị runtime:** cấu hình, giám sát, triển khai ứng dụng, quản lý tài nguyên và các khả năng vận hành khác.

Danh sách dịch vụ cụ thể phụ thuộc sản phẩm, phiên bản, profile và cách đóng gói. Không nên suy ra rằng mọi sản phẩm được gọi là application server đều hỗ trợ tất cả API hoặc dịch vụ giống nhau.

WildFly, Payara, GlassFish và Open Liberty là những ví dụ về các runtime hướng đến nền tảng Jakarta EE. Chúng thường phù hợp khi ứng dụng cần nhiều dịch vụ chuẩn hóa do application server cung cấp và tổ chức muốn quản lý các dịch vụ đó tập trung trong runtime.

### Vì sao Tomcat không phải application server Jakarta EE đầy đủ?

Tomcat tập trung vào các đặc tả web cốt lõi mà nó hỗ trợ, nổi bật là Servlet, JSP, Expression Language và WebSocket theo phiên bản tương ứng. Nó không mặc định cung cấp toàn bộ tập hợp dịch vụ Jakarta EE như một application server đầy đủ.

Điều này không làm Tomcat kém phù hợp. Nếu ứng dụng chỉ cần Servlet API và các thư viện/framework ở tầng ứng dụng, Tomcat thường là lựa chọn gọn nhẹ và dễ vận hành. Nếu ứng dụng phụ thuộc trực tiếp vào các dịch vụ như EJB container, JTA hoặc JMS do nền tảng cung cấp, cần chọn application server tương thích hoặc bổ sung các dịch vụ độc lập và tích hợp chúng một cách rõ ràng.

Một ứng dụng vẫn có thể sử dụng JPA, messaging hay transaction khi chạy trên Tomcat nếu đội phát triển tự tích hợp thư viện và dịch vụ cần thiết. Điểm khác biệt nằm ở chỗ các khả năng đó không tự động trở thành dịch vụ được Tomcat cung cấp chỉ vì ứng dụng chạy trên Tomcat.

## 6. So sánh qua các kiểu triển khai thực tế

### Kiểu A: Tomcat nhận request trực tiếp

~~~text
Client
  |
  v
Tomcat HTTP Connector
  |
  v
Servlet / Spring MVC
  |
  v
Application logic
~~~

Kiểu này đơn giản, dễ thiết lập cho môi trường phát triển, kiểm thử hoặc hệ thống có yêu cầu hạ tầng nhỏ. Tomcat nhận HTTP, phục vụ tài nguyên web và chạy servlet. Khi đưa ra Internet hoặc mở rộng quy mô, cần đánh giá thêm TLS, giới hạn lưu lượng, reverse proxy, cân bằng tải và các yêu cầu bảo vệ ở biên.

### Kiểu B: HTTP server phía trước, Tomcat phía sau

~~~text
Client
  |
  v
Nginx / Apache HTTP Server
  |---- static files
  |
  v
Tomcat
  |
  v
Servlet / Application
~~~

Kiểu này tách trách nhiệm rõ hơn. HTTP server có thể phục vụ file tĩnh, kết thúc TLS, áp dụng routing và chuyển request động đến Tomcat. Tomcat tập trung chạy ứng dụng Java. Nếu có nhiều instance Tomcat, proxy hoặc load balancer có thể phân phối request đến các instance đó.

Khi dùng session lưu trong bộ nhớ cục bộ của từng instance, cần tính đến sticky session hoặc một cơ chế session dùng chung/phân tán. Reverse proxy không tự giải quyết tính nhất quán của session; đó vẫn là quyết định kiến trúc ứng dụng và vận hành.

### Kiểu C: Dùng Jakarta EE application server

~~~text
Client
  |
  v
Jakarta EE Application Server
  |---- Web / Servlet runtime
  |---- Dependency injection
  |---- Transaction services
  |---- Messaging / persistence integration
  |
  v
Application components
~~~

Kiểu này phù hợp khi ứng dụng cần các dịch vụ nền tảng tích hợp và tổ chức muốn chuẩn hóa cách triển khai, cấu hình, bảo mật và quản trị chúng. Đổi lại, nhóm vận hành cần hiểu mô hình cấu hình, tài nguyên, classloading và vòng đời của application server đã chọn.

### Kiểu D: Spring Boot nhúng Tomcat

Với cấu hình Spring Boot web phổ biến, ứng dụng có thể đóng gói thành một file JAR có embedded Tomcat. Khi chạy JAR, tiến trình Java khởi động Tomcat bên trong cùng tiến trình ứng dụng; nhóm triển khai không cần cài một Tomcat độc lập để chạy ứng dụng đó.

Embedded Tomcat vẫn là servlet container. Cách đóng gói thay đổi vị trí và cách quản lý runtime, nhưng ứng dụng vẫn dựa trên Servlet API và các quy tắc tương ứng. Một ứng dụng Spring Boot cũng có thể được đóng gói dạng WAR để triển khai lên servlet container bên ngoài nếu cấu hình và phiên bản tương thích.

## 7. Chọn thành phần nào cho hệ thống?

Hãy bắt đầu từ nhu cầu thật của ứng dụng:

| Nhu cầu | Hướng lựa chọn thường gặp | Lý do |
|---|---|---|
| Phục vụ file tĩnh, TLS, routing, cache và reverse proxy | HTTP server như Nginx hoặc Apache HTTP Server | Tập trung vào giao tiếp HTTP và chính sách ở biên |
| Chạy WAR hoặc ứng dụng Java dựa trên Servlet | Tomcat hoặc servlet container tương thích | Cung cấp runtime Servlet cần thiết |
| Chạy ứng dụng Spring Boot đóng gói JAR | Embedded Tomcat hoặc container nhúng khác theo cấu hình | Runtime được đóng gói cùng ứng dụng |
| Cần nhiều dịch vụ Jakarta EE được runtime quản lý | Jakarta EE application server phù hợp | Cung cấp các dịch vụ nền tảng theo đặc tả và phiên bản |
| Cần nhiều backend, TLS tập trung và cân bằng tải | HTTP reverse proxy/load balancer phía trước các runtime | Tách xử lý biên khỏi xử lý ứng dụng và phân phối lưu lượng |

Không nên chọn application server chỉ vì tên gọi nghe đầy đủ hơn, cũng không nên chọn Tomcat chỉ vì nó phổ biến. Hãy lập danh sách API và dịch vụ mà ứng dụng thực sự sử dụng, xác định dịch vụ nào do framework cung cấp, dịch vụ nào do runtime cung cấp và dịch vụ nào nằm ở hệ thống bên ngoài. Sau đó đối chiếu với khả năng hỗ trợ của đúng phiên bản sản phẩm.

Một số câu hỏi hữu ích khi thiết kế:

1. Ứng dụng chỉ cần Servlet/JSP hay còn phụ thuộc các API Jakarta EE khác?
2. Thành phần nào sẽ kết thúc TLS và quản lý chứng chỉ?
3. File tĩnh được phục vụ từ CDN, HTTP server hay trực tiếp từ ứng dụng?
4. Có cần reverse proxy, load balancing, health check và giới hạn request không?
5. Session được lưu ở đâu khi chạy nhiều instance?
6. DataSource, transaction, messaging và secret được cấu hình, cấp phát và giám sát bởi thành phần nào?
7. Phiên bản Servlet/Jakarta EE mà ứng dụng biên dịch có tương thích với runtime triển khai không?

## 8. Những nhầm lẫn thường gặp

**“Tomcat không phải HTTP server.”** Tomcat có HTTP Connector và có thể trực tiếp tiếp nhận request HTTP, đồng thời phục vụ tài nguyên tĩnh. Tuy nhiên, vai trò cốt lõi của nó trong Java web là servlet container; các hệ thống có thể đặt thêm HTTP server chuyên dụng ở phía trước.

**“Tomcat là application server đầy đủ.”** Tomcat cung cấp môi trường chạy ứng dụng web theo các đặc tả mà nó hỗ trợ, nhưng không mặc định triển khai toàn bộ nền tảng Jakarta EE. Cần kiểm tra từng API mà ứng dụng yêu cầu.

**“Có Nginx thì không cần Tomcat.”** Nginx có thể proxy request nhưng không thay thế servlet container để thực thi ứng dụng Servlet. Nếu backend là ứng dụng Java Servlet, vẫn cần một runtime tương thích.

**“Dùng embedded Tomcat nghĩa là không còn servlet container.”** Embedded chỉ mô tả cách đóng gói và khởi động. Tomcat vẫn thực hiện vai trò servlet container bên trong tiến trình ứng dụng.

**“Spring Boot và Tomcat là một.”** Spring Boot là framework hỗ trợ cấu hình và khởi chạy ứng dụng; Tomcat là một servlet container thường được dùng làm embedded web server trong cấu hình Spring MVC phổ biến. Hai thành phần có trách nhiệm khác nhau.

**“Một sản phẩm chỉ được làm đúng một vai trò.”** Thực tế có sự giao nhau. Tomcat vừa có khả năng tiếp nhận HTTP vừa chạy Servlet; application server thường tích hợp nhiều lớp runtime. Cần đánh giá theo chức năng cụ thể thay vì chỉ dựa vào nhãn sản phẩm.

## 9. Liên hệ với vận hành Tomcat

Phân biệt đúng vai trò giúp khoanh vùng sự cố nhanh hơn:

- Nếu không thiết lập được TCP connection hoặc TLS handshake thất bại, hãy kiểm tra listener, firewall, chứng chỉ và HTTP server/proxy ở phía trước.
- Nếu proxy trả 502 hoặc 503, kiểm tra upstream, trạng thái tiến trình Tomcat, cổng Connector, timeout và khả năng kết nối từ proxy đến backend.
- Nếu Tomcat nhận request nhưng trả 404, kiểm tra context path, URL mapping, trạng thái triển khai ứng dụng và cấu hình servlet.
- Nếu request vào được servlet nhưng nghiệp vụ lỗi, kiểm tra log ứng dụng, dependency, database, messaging và các dịch vụ mà ứng dụng gọi.
- Nếu lỗi xuất hiện khi tăng số instance, kiểm tra session, sticky routing, connection pool và cách chia sẻ trạng thái.

Trong vận hành production, cần xác định rõ ranh giới tin cậy giữa proxy và Tomcat. Chỉ mở cổng backend cho các nguồn được phép; không công khai các cổng quản trị hoặc connector không cần thiết. Cấu hình forwarded headers, địa chỉ client và scheme HTTPS phải nhất quán giữa proxy với Tomcat để log, redirect, cookie bảo mật và URL sinh ra trong ứng dụng phản ánh đúng request gốc.

## Kết luận

HTTP server xử lý giao tiếp HTTP và các chính sách ở biên; servlet container cung cấp runtime để chạy ứng dụng web theo Servlet API; application server cung cấp một nền tảng rộng hơn với nhiều dịch vụ cấp ứng dụng. Trong kiến trúc Java web, Nginx hoặc Apache HTTP Server có thể đứng trước Tomcat, Tomcat thực thi Servlet, còn application server như WildFly hoặc Payara phù hợp khi ứng dụng cần các dịch vụ Jakarta EE được runtime quản lý. Tomcat có thể đảm nhiệm nhiều phần của luồng HTTP, nhưng việc chọn runtime phải dựa trên API và dịch vụ thực tế mà ứng dụng yêu cầu.
