# Phân biệt Tomcat với Apache HTTP Server, Jetty và Netty

Trong chương **Tổng quan Tomcat**, cần phân biệt bốn công nghệ thường xuất hiện trong kiến trúc web Java: Apache Tomcat, Apache HTTP Server, Eclipse Jetty và Netty. Chúng có thể cùng tham gia xử lý một yêu cầu HTTP, nhưng đảm nhiệm những vai trò khác nhau. Tomcat và Jetty cung cấp môi trường chạy ứng dụng theo Servlet API; Apache HTTP Server là web server đa dụng thường đứng ở lớp biên; Netty là framework mạng bất đồng bộ để xây dựng dịch vụ giao thức.

Điểm phân biệt quan trọng nhất là **ứng dụng cần một servlet container, một web server phía trước hay một framework để tự xây dựng tầng mạng**. Tên gọi “server” hoặc khả năng nhận HTTP không đủ để kết luận hai sản phẩm thay thế trực tiếp cho nhau.

## 1. Nhìn nhanh bốn công nghệ

| Công nghệ | Vai trò chính | Chạy ứng dụng Servlet/Jakarta Servlet? | Cách sử dụng thường gặp |
|---|---|---|---|
| **Apache Tomcat** | HTTP server và servlet container cho ứng dụng Java web | Có | Triển khai ứng dụng WAR, chạy ứng dụng Spring MVC hoặc ứng dụng dùng Servlet API |
| **Apache HTTP Server (httpd)** | Web server đa dụng, reverse proxy và điểm kết thúc TLS | Không trực tiếp | Phục vụ nội dung tĩnh, định tuyến và chuyển tiếp yêu cầu tới Tomcat hoặc dịch vụ phía sau |
| **Eclipse Jetty** | HTTP server và servlet container viết bằng Java | Có | Chạy ứng dụng Servlet, triển khai WAR hoặc nhúng server vào ứng dụng Java |
| **Netty** | Framework mạng bất đồng bộ, hướng sự kiện | Không mặc định | Xây dựng HTTP server chuyên biệt, TCP/UDP service, gateway hoặc giao thức tùy chỉnh |

Bảng trên mô tả vai trò cốt lõi. Một sản phẩm có thể cung cấp thêm tính năng hoặc được tích hợp với thư viện khác, nhưng điều đó không làm thay đổi lớp kiến trúc mà nó được thiết kế để giải quyết.

## 2. Apache Tomcat: môi trường chạy ứng dụng Servlet

Tomcat là một servlet container cho ứng dụng web Java. Nó nhận kết nối HTTP thông qua connector, chuyển yêu cầu tới thành phần xử lý Servlet, quản lý vòng đời servlet và các đối tượng liên quan như request, response, session, filter và listener. Tomcat cũng có thể phục vụ nội dung tĩnh và cung cấp một HTTP connector để ứng dụng truy cập trực tiếp.

Khi triển khai một ứng dụng WAR, Tomcat nạp ứng dụng vào một web context, tạo môi trường thực thi và ánh xạ URL tới servlet tương ứng. Ứng dụng có thể dùng Servlet API trực tiếp hoặc dựa trên framework như Spring MVC. Framework đảm nhiệm phần cấu trúc ứng dụng; Tomcat cung cấp môi trường Servlet mà framework cần.

Một số thành phần thường được nhắc đến trong kiến trúc Tomcat:

- **Catalina** quản lý servlet container, engine, host, context và vòng đời ứng dụng.
- **Coyote** cung cấp connector và xử lý giao tiếp mạng với các giao thức được cấu hình.
- **Jasper** xử lý JavaServer Pages khi ứng dụng sử dụng JSP.

Tomcat phù hợp khi ứng dụng cần môi trường Servlet tiêu chuẩn, cách triển khai WAR quen thuộc, quản lý session và tích hợp với hệ sinh thái Java web. Tomcat không phải một máy chủ triển khai đầy đủ toàn bộ nền tảng Jakarta EE; cần kiểm tra API mà ứng dụng yêu cầu trước khi chọn runtime.

## 3. Apache HTTP Server: web server và reverse proxy

Apache HTTP Server, thường được gọi là **httpd**, là web server đa dụng của Apache Software Foundation. Nó được sử dụng để tiếp nhận kết nối từ trình duyệt, phục vụ file tĩnh, cấu hình virtual host, xử lý TLS và chuyển tiếp yêu cầu tới các dịch vụ phía sau thông qua các module.

httpd không cung cấp servlet container và không thực thi trực tiếp vòng đời Servlet. Vì vậy, đặt một file WAR vào thư mục của httpd không làm ứng dụng Java web chạy được. Nếu ứng dụng cần Servlet API, một runtime như Tomcat hoặc Jetty vẫn phải đảm nhiệm phần đó.

Một cách triển khai phổ biến là đặt httpd phía trước Tomcat:

1. Trình duyệt kết nối tới httpd bằng HTTPS.
2. httpd chọn virtual host và áp dụng chính sách ở lớp biên.
3. Module proxy chuyển tiếp yêu cầu tới connector HTTP nội bộ của Tomcat.
4. Tomcat định tuyến yêu cầu tới ứng dụng web và trả response.
5. httpd chuyển response về trình duyệt.

Mô hình này có thể hữu ích khi muốn tập trung cấu hình TLS, phục vụ một phần nội dung tĩnh, áp dụng quy tắc định tuyến hoặc kết hợp nhiều backend. Nó cũng tạo thêm một hop mạng và một thành phần cần cấu hình, giám sát, cập nhật. Nếu Tomcat đã đáp ứng đầy đủ yêu cầu về kết nối, TLS và vận hành, hệ thống có thể cho phép client kết nối trực tiếp tới Tomcat.

Ví dụ cấu hình reverse proxy HTTP tối giản (giả sử các module proxy cần thiết đã được nạp):

~~~apache
<VirtualHost *:443>
    ServerName app.example.com

    ProxyPreserveHost On
    ProxyPass        / http://127.0.0.1:8080/
    ProxyPassReverse / http://127.0.0.1:8080/
</VirtualHost>
~~~

Đây là ví dụ minh họa luồng chuyển tiếp, chưa phải cấu hình HTTPS hoàn chỉnh: triển khai thực tế còn cần cấu hình chứng chỉ, khóa, phiên bản TLS, quyền truy cập, timeout, giới hạn kích thước request và chính sách log. Backend cũng cần được giới hạn truy cập phù hợp để người dùng không thể bỏ qua lớp proxy nếu kiến trúc yêu cầu mọi request phải đi qua httpd.

## 4. Eclipse Jetty: servlet container Java thay thế Tomcat

Jetty là HTTP server và servlet container viết bằng Java. Ở cấp độ kiến trúc, Jetty gần Tomcat hơn Apache HTTP Server và Netty: cả Jetty lẫn Tomcat đều có thể cung cấp Servlet API để chạy ứng dụng Java web.

Jetty có thể chạy độc lập hoặc được nhúng vào một ứng dụng Java. Cách nhúng cho phép ứng dụng khởi tạo server, cấu hình connector, context và handler bằng code hoặc cấu hình đi kèm ứng dụng. Jetty cũng hỗ trợ triển khai ứng dụng web theo mô hình server độc lập; khả năng cụ thể phụ thuộc phiên bản và các module được bật.

Những điểm thường khiến đội phát triển cân nhắc Jetty:

- **Thiết kế module:** chỉ bật các thành phần cần thiết, giúp cấu hình runtime theo nhu cầu ứng dụng.
- **Khả năng nhúng:** thuận tiện khi một ứng dụng cần đóng gói và điều khiển vòng đời HTTP server cùng tiến trình.
- **Hệ sinh thái Servlet:** phù hợp với ứng dụng dùng Servlet API, nếu phiên bản Jetty được chọn tương thích với phiên bản API mà ứng dụng yêu cầu.
- **Tích hợp giao thức web:** có thể cấu hình các tính năng HTTP và WebSocket theo module, phiên bản và nhu cầu triển khai.

Tomcat và Jetty không nên được phân biệt bằng một khẳng định chung như “một cái nhanh hơn” hoặc “một cái nhẹ hơn”. Hiệu năng và mức tiêu thụ tài nguyên phụ thuộc vào phiên bản, cấu hình, thư viện, mô hình tải, cách xử lý I/O, ứng dụng và môi trường chạy. Cần benchmark trên workload đại diện nếu hiệu năng là tiêu chí quyết định.

Khi chuyển ứng dụng từ Tomcat sang Jetty, hãy kiểm tra phiên bản Servlet/Jakarta Servlet, cách đóng gói và triển khai, JSP nếu có, WebSocket, cấu hình bảo mật, session, JNDI, classloader, logging và các extension phụ thuộc riêng vào Tomcat. Cùng triển khai được Servlet API không có nghĩa mọi cấu hình hoặc hành vi đặc thù của hai runtime đều giống nhau.

## 5. Netty: framework mạng bất đồng bộ

Netty là framework mạng hướng sự kiện dành cho Java. Nó cung cấp các abstraction để quản lý kết nối, byte buffer, pipeline xử lý và I/O bất đồng bộ dựa trên event loop. Nhà phát triển có thể xây dựng server hoặc client cho TCP, UDP, HTTP và giao thức tùy chỉnh.

Netty không phải servlet container. Một ứng dụng Netty thông thường không tự có ServletContext, HttpServletRequest, HttpServletResponse, cơ chế triển khai WAR hay vòng đời Servlet. Nếu muốn cung cấp một HTTP endpoint bằng Netty, nhà phát triển cần xây dựng pipeline xử lý HTTP hoặc sử dụng một framework ở tầng cao hơn được thiết kế trên Netty.

Ví dụ, một pipeline Netty có thể gồm các bước:

1. Giải mã byte nhận được thành thông điệp của giao thức.
2. Xử lý thông điệp qua các handler trong pipeline.
3. Gọi logic nghiệp vụ hoặc chuyển tiếp sang một dịch vụ khác.
4. Mã hóa kết quả thành byte và ghi bất đồng bộ về kết nối.

Netty phù hợp khi hệ thống cần kiểm soát chi tiết luồng I/O, hỗ trợ nhiều kết nối đồng thời, xây dựng gateway, proxy, messaging service hoặc giao thức riêng. Đổi lại, đội phát triển phải tự quyết định nhiều vấn đề mà servlet container thường cung cấp sẵn, chẳng hạn routing, quản lý request scope, session web, tích hợp filter/interceptor, bảo mật endpoint và quy ước triển khai.

Một ứng dụng Spring WebFlux có thể sử dụng Reactor Netty làm runtime mạng. Trong trường hợp đó, cần phân biệt framework web, runtime mạng và Servlet API: ứng dụng reactive chạy trên Netty không vì thế trở thành ứng dụng Servlet chạy trên Tomcat.

## 6. So sánh theo lớp kiến trúc

| Tiêu chí | Tomcat | Apache HTTP Server | Jetty | Netty |
|---|---|---|---|---|
| Lớp chính | Servlet container | Web server / reverse proxy | Servlet container / HTTP server | Network framework |
| Ngôn ngữ triển khai cốt lõi | Java | C | Java | Java |
| Nhận HTTP | Có, qua connector | Có | Có | Có thể xây dựng qua pipeline/handler |
| Servlet API | Có | Không | Có | Không mặc định |
| Chạy WAR | Có | Không | Có, tùy cấu hình và module | Không theo cơ chế servlet container |
| Quản lý vòng đời Servlet | Có | Không | Có | Không |
| Phục vụ file tĩnh | Có | Có, là một chức năng phổ biến | Có thể cấu hình | Do ứng dụng/handler triển khai |
| Reverse proxy | Có thể tham gia kiến trúc proxy qua cấu hình hoặc thành phần bổ sung; không phải vai trò phổ biến nhất | Là vai trò phổ biến | Có thể xây dựng qua module/handler phù hợp | Có thể lập trình thành proxy |
| Nhúng vào ứng dụng Java | Có thể nhúng | Không phải mô hình nhúng Java | Là một thế mạnh phổ biến | Là framework được nhúng trong ứng dụng Java |
| Mức trừu tượng | Cao cho ứng dụng Servlet | Cao cho web server và proxy | Cao cho ứng dụng Servlet/HTTP | Thấp hơn; kiểm soát chi tiết pipeline mạng |

Không nên đọc cột “Có” như một cam kết rằng mọi tính năng đều bật mặc định. Tính năng thực tế còn phụ thuộc phiên bản, module, connector, thư viện và cấu hình triển khai.

## 7. Các mô hình triển khai thường gặp

### 7.1. Client kết nối trực tiếp tới Tomcat

~~~mermaid
flowchart LR
    C[Browser / API client] -->|HTTP hoặc HTTPS| T[Tomcat connector]
    T --> A[Java web application]
~~~

Mô hình này đơn giản, ít thành phần và phù hợp với hệ thống nhỏ hoặc môi trường mà Tomcat có thể trực tiếp đảm nhiệm các yêu cầu mạng. Cần cấu hình connector, TLS, giới hạn kết nối, logging và bề mặt truy cập phù hợp với môi trường triển khai.

### 7.2. Apache HTTP Server đứng trước Tomcat

~~~mermaid
flowchart LR
    C[Browser / API client] -->|HTTPS| H[Apache HTTP Server]
    H -->|Reverse proxy HTTP| T[Tomcat]
    T --> A[Java web application]
~~~

httpd xử lý kết nối ở lớp biên và chuyển request tới Tomcat. Cách này hữu ích khi tổ chức muốn tập trung TLS, virtual host, chính sách truy cập, nội dung tĩnh hoặc định tuyến ở một web server chung. Cần đồng bộ timeout, header, giới hạn request và log correlation giữa hai tầng.

### 7.3. Ứng dụng Servlet chạy trên Jetty

~~~mermaid
flowchart LR
    C[Browser / API client] --> J[Jetty connector]
    J --> S[Servlet container]
    S --> A[Java web application]
~~~

Jetty đảm nhiệm vai trò tương tự Tomcat trong luồng này. Lựa chọn giữa hai runtime dựa trên mức tương thích API, cách triển khai, khả năng nhúng, module cần dùng, kinh nghiệm vận hành và kết quả kiểm thử của ứng dụng.

### 7.4. Dịch vụ mạng xây dựng bằng Netty

~~~mermaid
flowchart LR
    C[Client] --> N[Netty event loop]
    N --> P[Channel pipeline]
    P --> H[Application handlers]
    H --> D[Database / downstream services]
~~~

Netty cung cấp nền tảng I/O và pipeline; logic xử lý giao thức và nghiệp vụ thuộc về ứng dụng hoặc framework xây dựng trên Netty. Đây là cách tiếp cận phù hợp cho dịch vụ chuyên biệt, nhưng cần thiết kế rõ quản lý tài nguyên, backpressure, timeout, xử lý lỗi và quan sát hệ thống.

## 8. Chọn công nghệ theo yêu cầu

| Nhu cầu | Lựa chọn thường phù hợp | Lý do |
|---|---|---|
| Chạy ứng dụng Java web sử dụng Servlet API và WAR | Tomcat hoặc Jetty | Cả hai cung cấp servlet container |
| Cần web server chung để phục vụ file tĩnh, virtual host và reverse proxy | Apache HTTP Server | Được thiết kế cho vai trò web server đa dụng |
| Muốn nhúng servlet container vào ứng dụng Java | Jetty hoặc Tomcat nhúng | Cho phép điều khiển server từ tiến trình ứng dụng; cần cân nhắc mô hình vận hành |
| Xây dựng gateway hoặc dịch vụ TCP/UDP/giao thức riêng | Netty | Cung cấp pipeline và I/O bất đồng bộ ở tầng mạng |
| Ứng dụng Spring MVC truyền thống | Tomcat hoặc Jetty | Ứng dụng chạy trên Servlet API |
| Ứng dụng Spring WebFlux dùng Reactor Netty | Netty thông qua Reactor Netty | Runtime mạng phục vụ mô hình reactive, không phải Servlet container |
| Muốn đặt một lớp proxy phía trước nhiều ứng dụng Java | Apache HTTP Server hoặc một reverse proxy phù hợp khác | Tách lớp tiếp nhận request khỏi runtime ứng dụng |

Trước khi chọn, hãy trả lời các câu hỏi sau:

1. Ứng dụng có phụ thuộc Servlet API, JSP, WAR hoặc thư viện yêu cầu một servlet container cụ thể không?
2. Có cần một web server độc lập ở lớp biên để phục vụ file tĩnh, kết thúc TLS, virtual host hay reverse proxy không?
3. Ứng dụng cần chạy độc lập hay muốn nhúng HTTP server vào tiến trình Java?
4. Đội ngũ có cần kiểm soát trực tiếp event loop, channel và pipeline mạng không?
5. Phiên bản runtime có tương thích với Java, Servlet/Jakarta Servlet, framework và thư viện của ứng dụng không?
6. Ai chịu trách nhiệm cập nhật bảo mật, cấu hình TLS, quản lý chứng chỉ, log, metrics, tracing và xử lý sự cố cho từng thành phần?

## 9. Những nhầm lẫn thường gặp

**“Apache Tomcat và Apache HTTP Server là cùng một sản phẩm.”** Hai sản phẩm cùng thuộc hệ sinh thái Apache nhưng có mục tiêu khác nhau. Tomcat chạy ứng dụng Servlet; httpd là web server đa dụng. Chúng có thể phối hợp trong một kiến trúc.

**“Apache HTTP Server có thể chạy WAR vì nó là web server.”** HTTP server nhận và phục vụ HTTP không đồng nghĩa với việc thực thi Servlet. WAR cần một servlet container như Tomcat hoặc Jetty.

**“Jetty chỉ là thư viện nhúng, còn Tomcat mới là server.”** Jetty có thể chạy độc lập và triển khai ứng dụng web; khả năng nhúng là một lựa chọn sử dụng quan trọng của Jetty.

**“Netty là một servlet container nhanh hơn Tomcat.”** Netty và Tomcat ở các lớp trừu tượng khác nhau. Netty là framework mạng; Tomcat cung cấp môi trường Servlet. Muốn so sánh phải xác định cùng loại workload và cùng chức năng ứng dụng cần thực hiện.

**“Dùng Apache HTTP Server trước Tomcat luôn làm hệ thống tốt hơn.”** Thêm proxy có thể giải quyết yêu cầu về TLS, định tuyến hoặc chính sách lớp biên, nhưng cũng tăng số thành phần, độ trễ và công việc vận hành. Chỉ nên thêm khi kiến trúc có nhu cầu rõ ràng.

**“Cứ hỗ trợ HTTP là có thể thay thế nhau.”** HTTP chỉ là giao thức trao đổi. Khả năng chạy Servlet, triển khai WAR, quản lý session, định tuyến, xử lý I/O và vận hành ứng dụng là những năng lực khác nhau.

## 10. Kết luận về vai trò trong kiến trúc Java web

Hãy nhớ mối quan hệ theo lớp:

- **Tomcat và Jetty** là hai lựa chọn servlet container để chạy ứng dụng Java web dựa trên Servlet API.
- **Apache HTTP Server** thường đứng ở lớp web server hoặc reverse proxy, có thể chuyển tiếp yêu cầu tới Tomcat hay Jetty.
- **Netty** cung cấp nền tảng I/O bất đồng bộ để xây dựng dịch vụ mạng; ứng dụng tự định nghĩa pipeline và cách xử lý giao thức.

Khi đọc một sơ đồ kiến trúc, hãy xác định thành phần nào nhận kết nối từ client, thành phần nào thực thi Servlet, và thành phần nào triển khai logic giao thức ở mức thấp. Phân biệt được ba trách nhiệm đó giúp chọn đúng runtime, tránh cấu hình trùng chức năng và khoanh vùng sự cố nhanh hơn.
