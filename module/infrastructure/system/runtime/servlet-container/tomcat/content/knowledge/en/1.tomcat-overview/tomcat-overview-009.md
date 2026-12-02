# Khi chọn Tomcat và những ràng buộc cần xem xét

Apache Tomcat thường là lựa chọn phù hợp khi ứng dụng Java cần một môi trường triển khai theo chuẩn Servlet với HTTP connector, vòng đời servlet, bộ nạp lớp, session và khả năng triển khai WAR. Tuy nhiên, việc Tomcat chạy được một ứng dụng không đồng nghĩa nó đáp ứng mọi yêu cầu của một nền tảng ứng dụng Java. Trước khi chọn, cần đối chiếu mô hình lập trình, phiên bản Java, chuẩn Jakarta Servlet, cách đóng gói, yêu cầu tích hợp và năng lực vận hành.

Trong module `RUNTIME_SERVLET_CONTAINER_TOMCAT`, Tomcat được học như servlet container cho ứng dụng web Java: từ connector và vòng đời servlet đến classloader, WAR, session, JNDI, TLS, logging, giám sát, hiệu năng và xử lý sự cố production. Bài này giúp biến những nội dung đó thành các tiêu chí ra quyết định. Mục tiêu là chọn được mô hình Tomcat phù hợp, nhận diện sớm các giới hạn và biết khi nào cần một nền tảng khác.

## 1. Xác định đúng vai trò của Tomcat

Tomcat là một servlet container kiêm HTTP server. Nó tiếp nhận kết nối, chuyển request đến ứng dụng web, quản lý vòng đời các thành phần web và gửi response về client. Những năng lực cốt lõi thường được ứng dụng sử dụng gồm:

- Jakarta Servlet: servlet, filter, listener, mapping URL và xử lý request/response.
- Jakarta Server Pages (JSP) và Expression Language (EL): tạo giao diện web phía server.
- Jakarta WebSocket: giao tiếp hai chiều qua WebSocket.
- Session và quản lý trạng thái web trong phạm vi container.
- JNDI naming và cấu hình tài nguyên như DataSource do ứng dụng cần sử dụng.
- Các thành phần vận hành như connector, TLS, access log, JMX và bộ nạp lớp.

Tomcat **không phải máy chủ ứng dụng Jakarta EE đầy đủ**. Bản thân nó không cung cấp trọn bộ dịch vụ nền tảng như EJB container, JMS provider hay một JTA transaction manager hoàn chỉnh. Các khả năng như CDI hoặc JPA thường đến từ framework và thư viện mà ứng dụng tích hợp. Nếu hệ thống phụ thuộc vào các dịch vụ nền tảng này, cần tính cả chi phí bổ sung, cấu hình, kiểm thử và hỗ trợ khi dùng Tomcat.

Phân biệt này giúp tránh hai quyết định sai thường gặp. Thứ nhất, chọn Tomcat chỉ vì ứng dụng được viết bằng Java, trong khi ứng dụng thực tế cần nhiều dịch vụ của application server. Thứ hai, chọn một application server đầy đủ dù ứng dụng chỉ cần Servlet và một số thư viện thông thường, khiến nền tảng triển khai phức tạp hơn nhu cầu.

## 2. Kiểm tra tương thích Java và Jakarta trước tiên

Phiên bản Tomcat phải tương thích đồng thời với JDK, chuẩn Servlet/Jakarta mà ứng dụng biên dịch theo, framework và các thư viện bên thứ ba. Đây thường là ràng buộc kỹ thuật có ảnh hưởng lớn nhất đến chi phí nâng cấp.

### 2.1. Tương thích JDK và chuẩn Servlet

Mỗi nhánh Tomcat hỗ trợ một khoảng phiên bản Java và một phiên bản đặc tả Servlet/Jakarta cụ thể. Trước khi chốt phiên bản, hãy kiểm tra ma trận tương thích chính thức của nhánh Tomcat dự kiến triển khai, sau đó đối chiếu với:

1. Phiên bản JDK dùng khi biên dịch và JDK thực tế trên máy chạy ứng dụng.
2. Phiên bản Servlet API mà ứng dụng khai báo.
3. Phiên bản Spring Framework, Spring Boot hoặc framework web khác.
4. Các thư viện xử lý bảo mật, logging, JSON, ORM và kết nối cơ sở dữ liệu.
5. Công cụ build, plugin kiểm thử và pipeline đóng gói.

Không nên chỉ kiểm tra `java -version` trên máy phát triển. Môi trường CI, image container, máy staging và production phải dùng JDK tương thích như nhau hoặc có chủ đích rõ ràng về khác biệt.

### 2.2. Ranh giới `javax.*` và `jakarta.*`

Một thay đổi quan trọng giữa các thế hệ nền tảng là việc chuyển namespace từ `javax.*` sang `jakarta.*` đối với các API Jakarta EE, bao gồm Servlet. Tomcat 9 thuộc thế hệ Servlet dùng namespace `javax.servlet`; Tomcat 10 trở đi dùng `jakarta.servlet`.

Ví dụ, một servlet cũ có thể khai báo:

```java
import javax.servlet.http.HttpServlet;
```

Trong ứng dụng chuyển sang namespace Jakarta, import tương ứng là:

```java
import jakarta.servlet.http.HttpServlet;
```

Đây là thay đổi ở cấp API và bytecode, không chỉ là đổi tên package trong một dòng import. Toàn bộ dependency, filter, listener, thư viện tích hợp, mã kiểm thử và cấu hình liên quan đều phải tương thích. Một WAR được biên dịch cho namespace cũ không thể mặc nhiên chạy trên container dùng namespace mới.

Khi nâng cấp, cần lập danh sách dependency còn dùng `javax.servlet`, kiểm tra thư viện đã có bản Jakarta tương thích hay chưa, rồi chạy kiểm thử tích hợp trên đúng phiên bản Tomcat đích. Công cụ chuyển đổi có thể hỗ trợ một số trường hợp, nhưng không thay thế việc kiểm tra hành vi của ứng dụng.

### 2.3. Đọc ma trận tương thích thay vì chọn theo số phiên bản mới nhất

Phiên bản mới hơn có thể yêu cầu JDK mới hơn và đặc tả mới hơn. Nếu ứng dụng hoặc thư viện chưa sẵn sàng, nâng cấp trực tiếp có thể tạo ra một dự án migration lớn. Ngược lại, giữ một nhánh đã hết thời gian hỗ trợ làm tăng rủi ro bảo mật và vận hành.

Hãy ghi lại tối thiểu các thông tin sau trong quyết định kỹ thuật:

| Thành phần | Câu hỏi cần trả lời |
|---|---|
| Tomcat | Nhánh nào còn được hỗ trợ và có bản vá bảo mật? |
| JDK | Phiên bản tối thiểu, phiên bản chạy thật và chính sách cập nhật là gì? |
| Servlet/Jakarta | Ứng dụng dùng đặc tả nào và namespace nào? |
| Framework | Phiên bản framework có hỗ trợ container đã chọn không? |
| Dependency | Có thư viện nào chưa tương thích hoặc bị ngừng bảo trì không? |
| Build và CI | Có thể build, test và đóng gói nhất quán với runtime không? |

## 3. Đối chiếu nhu cầu ứng dụng với khả năng nền tảng

Tomcat phù hợp khi phần lớn nhu cầu của ứng dụng nằm trong mô hình web chuẩn Servlet. Một ứng dụng Spring MVC, ứng dụng JSP/Servlet hoặc một dịch vụ web Java đóng gói WAR thường có thể chạy tốt trên Tomcat nếu các dependency tương thích.

Ngược lại, hãy đánh giá lại lựa chọn nếu ứng dụng cần những dịch vụ sau:

- EJB container để quản lý enterprise bean và các cơ chế liên quan.
- JMS provider được quản lý bởi nền tảng.
- JTA transaction manager cho giao dịch phân tán.
- Các dịch vụ Jakarta EE khác được cung cấp và quản lý thống nhất bởi application server.
- Cơ chế quản trị, clustering hoặc tích hợp doanh nghiệp mà tổ chức đang chuẩn hóa trên một application server cụ thể.

Có thể bổ sung thư viện để tạo một số năng lực tương tự khi chạy trên Tomcat, nhưng cần tính đến trách nhiệm lựa chọn phiên bản, cấu hình, bảo mật, giám sát và nâng cấp từng thành phần. Nếu số lượng dịch vụ phải tự lắp ghép lớn, một application server như WildFly, Payara hoặc nền tảng thương mại mà tổ chức đang sử dụng có thể phù hợp hơn.

Một cách đánh giá hữu ích là viết rõ yêu cầu dưới dạng hành vi, không chỉ ghi tên công nghệ. Ví dụ, thay vì ghi “cần transaction”, hãy xác định transaction chỉ bao phủ một kết nối cơ sở dữ liệu hay phải phối hợp nhiều tài nguyên; thay vì ghi “cần messaging”, hãy xác định ứng dụng cần thư viện client kết nối broker bên ngoài hay cần một JMS provider được nền tảng quản lý.

## 4. Chọn mô hình triển khai: standalone, embedded hay container

Tomcat có thể được vận hành theo nhiều mô hình. Mỗi mô hình thay đổi cách đóng gói, cập nhật, cô lập lỗi và phân công trách nhiệm giữa nhóm phát triển với nhóm vận hành.

### 4.1. Tomcat standalone với WAR

Ở mô hình standalone, đội vận hành cài đặt Tomcat thành một runtime riêng. Ứng dụng được đóng gói thành WAR và triển khai vào container, thường qua thư mục `webapps`, cơ chế deployment hoặc quy trình release đã chuẩn hóa.

Mô hình này phù hợp khi tổ chức muốn quản lý runtime tập trung, triển khai nhiều ứng dụng web trên một cụm Tomcat hoặc duy trì hợp đồng triển khai WAR giữa đội phát triển và đội vận hành.

Những điểm cần xem xét:

- Phiên bản Tomcat và JDK phải được quản lý nhất quán giữa các node.
- Cấu hình môi trường cần tách khỏi nội dung WAR để có thể dùng cùng artifact ở staging và production.
- Cần xác định rõ context path, thứ tự khởi động, cách triển khai và cách rollback.
- Nhiều ứng dụng dùng chung một process có thể chia sẻ tài nguyên và chịu ảnh hưởng lẫn nhau khi một ứng dụng tiêu thụ quá nhiều CPU, bộ nhớ hoặc thread.
- Việc reload một ứng dụng có thể để lại thread, JDBC driver hoặc đối tượng trong bộ nhớ nếu ứng dụng không giải phóng tài nguyên đúng cách.

Không nên xem việc chép WAR vào `webapps` là toàn bộ quy trình phát hành. Production cần một quy trình có kiểm tra artifact, triển khai có kiểm soát, health check, theo dõi log và khả năng quay lại phiên bản trước.

### 4.2. Tomcat embedded

Trong mô hình embedded, Tomcat được đóng gói cùng ứng dụng, thường gặp trong ứng dụng Spring Boot. Ứng dụng có thể chạy như một tiến trình độc lập thay vì phải cài một Tomcat dùng chung bên ngoài.

Ưu điểm thường thấy:

- Runtime và ứng dụng được phát hành cùng một đơn vị.
- Phiên bản Tomcat có thể được quản lý cùng dependency của ứng dụng.
- Mỗi dịch vụ có thể có vòng đời triển khai và cấu hình riêng.
- Phù hợp với mô hình microservice hoặc môi trường triển khai bằng container image.

Những ràng buộc cần tính đến là kích thước artifact, cập nhật dependency runtime, cấu hình cổng và TLS, quản lý tài nguyên theo từng tiến trình, logging, health check và cách xử lý tín hiệu dừng. Khi dùng embedded Tomcat, ứng dụng vẫn phải tuân thủ giới hạn và yêu cầu bảo mật của servlet container.

### 4.3. Tomcat trong container hoặc Kubernetes

Container hóa thay đổi cách đóng gói và vận hành, nhưng không xóa bỏ trách nhiệm cấu hình Tomcat. Image nên được tạo từ base image có nguồn gốc rõ ràng, ghim phiên bản JDK/Tomcat, cập nhật định kỳ và tránh chứa secret.

Trong môi trường điều phối container, cần kiểm tra:

- Tiến trình Tomcat có nhận tín hiệu dừng và kết thúc request đang xử lý trong thời gian cho phép hay không.
- Readiness probe chỉ báo sẵn sàng sau khi ứng dụng thực sự khởi tạo xong.
- Liveness probe phát hiện được tình trạng treo nhưng không gây restart liên tục khi hệ thống chỉ đang quá tải tạm thời.
- Log được chuyển ra stdout/stderr hoặc hệ thống thu thập tập trung theo chuẩn của nền tảng.
- Giới hạn CPU và memory phù hợp với heap, thread, direct buffer và các vùng bộ nhớ ngoài heap.
- Cấu hình được đưa vào qua environment, secret store hoặc volume phù hợp, không đóng cứng theo môi trường.

Container không tự động làm ứng dụng stateless, không tự bảo đảm session được chia sẻ và cũng không thay thế việc kiểm tra tương thích giữa JDK với Tomcat.

## 5. Xem xét connector, reverse proxy và TLS

Connector là điểm tiếp nhận kết nối từ client hoặc từ reverse proxy. Lựa chọn connector và topology mạng ảnh hưởng trực tiếp đến bảo mật, hiệu năng và cách Tomcat nhìn thấy request.

### 5.1. Tomcat trực tiếp nhận traffic hay đứng sau proxy?

Trong production, Tomcat thường đặt sau một reverse proxy hoặc load balancer. Lớp phía trước có thể xử lý TLS termination, cân bằng tải, giới hạn request, lọc traffic và áp dụng chính sách mạng. Khi đó cần quy định rõ:

- Client kết nối HTTPS đến proxy hay trực tiếp đến Tomcat?
- Proxy chuyển tiếp đến Tomcat qua HTTP hay HTTPS?
- Header nào được dùng để truyền địa chỉ client và scheme ban đầu?
- Tomcat chỉ tin header từ những proxy hoặc dải mạng nào?
- Health check đi qua proxy hay gọi trực tiếp vào node?

Nếu Tomcat cần nhận biết request gốc là HTTPS sau khi proxy kết thúc TLS, cấu hình proxy và `RemoteIpValve` phải thống nhất. Chỉ tin các forwarded header từ proxy đáng tin cậy; nếu chấp nhận header do client tự gửi, ứng dụng có thể hiểu sai địa chỉ nguồn, scheme hoặc thông tin bảo mật của request.

### 5.2. TLS và chứng thư

Nếu TLS kết thúc tại Tomcat, cần quản lý chứng thư, private key, chu kỳ gia hạn, giao thức và cipher suite được phép. Nếu TLS kết thúc ở load balancer, cần xác định mức bảo vệ của kết nối từ load balancer đến Tomcat và kiểm soát đường mạng nội bộ.

Cookie session phải được cấu hình phù hợp với HTTPS, đặc biệt là thuộc tính `Secure`, `HttpOnly` và chính sách `SameSite` theo nhu cầu ứng dụng. Header bảo mật ở proxy và header do ứng dụng phát ra cũng cần tránh xung đột.

### 5.3. HTTP connector và AJP

HTTP/1.1 connector thường là lựa chọn trực tiếp và dễ quan sát. HTTP/2 có thể phù hợp khi cần multiplexing và đã kiểm tra điều kiện TLS, client, proxy và cấu hình runtime.

AJP chỉ nên bật khi kiến trúc thực sự cần giao thức này, ví dụ một hệ thống proxy cũ đã chuẩn hóa tích hợp với Tomcat qua AJP. Cổng AJP phải được giới hạn ở mạng tin cậy, xác thực secret theo cấu hình phiên bản và không phơi ra Internet. Không bật connector chỉ vì cấu hình mẫu có sẵn.

## 6. Đánh giá session và khả năng mở rộng nhiều node

Tomcat có thể quản lý HTTP session, nhưng session trong bộ nhớ của một node không tự động trở thành trạng thái dùng chung cho toàn cụm. Đây là điểm phải giải quyết trước khi mở rộng ngang.

Có ba hướng phổ biến:

1. **Sticky session:** load balancer cố gắng đưa các request của một người dùng về cùng node. Cách này đơn giản nhưng việc node hỏng hoặc phải triển khai lại vẫn có thể làm mất session nếu không có cơ chế dự phòng.
2. **Replication hoặc clustering:** đồng bộ session giữa các node theo cơ chế được cấu hình. Cần đánh giá chi phí truyền dữ liệu, khả năng tương thích khi serialize và hành vi khi rolling deployment.
3. **External session store:** lưu session ở một dịch vụ bên ngoài. Cách này tách trạng thái khỏi vòng đời của Tomcat nhưng bổ sung một dependency cần bảo mật, giám sát và mở rộng.

Không có phương án nào miễn phí. Session lớn làm tăng bộ nhớ, lưu trữ và chi phí truyền dữ liệu. Session chứa đối tượng không serialize ổn định có thể gây lỗi khi replication hoặc khi nâng cấp phiên bản ứng dụng. Nếu có thể, thiết kế ứng dụng stateless hoặc lưu trạng thái nghiệp vụ trong kho dữ liệu chuyên biệt thường giúp scale và deploy dễ dự đoán hơn.

Khi dùng cookie session, cần xác định thời hạn, cách hết hạn, cách vô hiệu hóa khi logout và cách xử lý session sau khi thay đổi quyền truy cập. Không lưu mật khẩu, token dài hạn hoặc dữ liệu nhạy cảm không cần thiết trong session.

## 7. JNDI, DataSource và quản lý tài nguyên

JNDI cho phép ứng dụng tra cứu tài nguyên theo tên, chẳng hạn DataSource được cấu hình ở container. Cách này có thể tách cấu hình kết nối khỏi mã nguồn và hỗ trợ môi trường triển khai dùng chung.

Trước khi chọn mô hình JNDI, hãy làm rõ:

- DataSource được tạo và quản lý ở Tomcat hay bên trong ứng dụng?
- Pool kết nối thuộc về thư viện nào và có bao nhiêu lớp pool đang chồng lên nhau?
- Ai quản lý username, password, certificate và cách luân chuyển secret?
- Giới hạn pool có phù hợp với giới hạn kết nối của cơ sở dữ liệu không?
- Ứng dụng đóng và giải phóng tài nguyên thế nào khi dừng hoặc reload?

Không nên tạo nhiều lớp connection pool mà không hiểu rõ vai trò của từng lớp. Nếu Tomcat cung cấp DataSource qua JNDI, ứng dụng nên dùng đúng resource đã được cấu hình. Nếu ứng dụng tự quản lý pool như HikariCP, cần tránh tạo thêm một pool không cần thiết ở container.

Giới hạn pool phải được tính trên toàn bộ số instance. Ví dụ, nếu mỗi instance cho phép tối đa 30 kết nối và hệ thống có 8 instance, tổng số kết nối tiềm năng có thể lên tới 240, chưa tính các ứng dụng khác. Con số này phải nằm trong ngân sách kết nối của database và phù hợp với tải thực tế.

## 8. Classloader, cô lập ứng dụng và rủi ro khi reload

Tomcat có mô hình classloader để nạp lớp dùng chung và lớp thuộc từng web application. Mô hình này giúp nhiều ứng dụng chạy trong cùng container, nhưng cũng tạo ra các ràng buộc về dependency và vòng đời tài nguyên.

Khi triển khai nhiều ứng dụng trên một instance, cần quyết định thư viện nào dùng chung trong runtime và thư viện nào đóng gói trong từng WAR. Đưa thư viện vào vùng dùng chung có thể giảm trùng lặp nhưng làm tăng nguy cơ xung đột phiên bản và khiến một lần nâng cấp ảnh hưởng nhiều ứng dụng.

Một ứng dụng reload không giải phóng hết tài nguyên có thể giữ tham chiếu đến classloader cũ. Các nguyên nhân thường gặp gồm:

- Thread do ứng dụng tự tạo vẫn chạy sau khi context dừng.
- JDBC driver được đăng ký nhưng không được deregister đúng cách.
- `ThreadLocal`, timer, executor hoặc callback giữ tham chiếu đến class của ứng dụng.
- Thư viện đăng ký listener hoặc hook toàn cục nhưng không hủy khi ứng dụng dừng.
- Cache tĩnh giữ đối tượng thuộc classloader của web application.

Nếu phải triển khai liên tục, nhiều ứng dụng không tin cậy nhau hoặc yêu cầu cô lập lỗi mạnh, tách thành các process hoặc container riêng thường an toàn hơn việc dựa hoàn toàn vào classloader trong một Tomcat dùng chung.

## 9. Bảo mật, vòng đời hỗ trợ và trách nhiệm vận hành

Chọn Tomcat cũng đồng nghĩa chọn một chu kỳ bảo trì cho JDK, Tomcat, framework và các thư viện đi kèm. Cần có người hoặc nhóm chịu trách nhiệm theo dõi thông báo bảo mật, đánh giá ảnh hưởng, kiểm thử bản vá và triển khai cập nhật.

Các kiểm soát tối thiểu cần đưa vào tiêu chuẩn vận hành:

- Dùng nhánh Tomcat còn được hỗ trợ và có kế hoạch nâng cấp trước khi hết hỗ trợ.
- Cập nhật JDK và dependency theo lịch, đồng thời xử lý các lỗ hổng nghiêm trọng theo mức độ rủi ro.
- Chạy Tomcat bằng tài khoản hệ điều hành có quyền tối thiểu; hạn chế quyền ghi vào thư mục cài đặt và cấu hình.
- Gỡ hoặc vô hiệu hóa ứng dụng mẫu và thành phần quản trị không cần thiết.
- Giới hạn truy cập Manager, Host Manager, JMX và các cổng quản trị trong mạng được kiểm soát.
- Chỉ bật connector và giao thức thực sự cần dùng; kiểm soát cổng lắng nghe bằng firewall hoặc network policy.
- Bảo vệ secret, private key và file cấu hình; không đưa credential vào source code hoặc log.
- Có quy trình backup, rollback, kiểm tra chứng thư và xử lý sự cố.

Ứng dụng vẫn phải tự bảo vệ endpoint, xác thực, phân quyền, chống CSRF khi phù hợp, kiểm tra đầu vào và quản lý dữ liệu nhạy cảm. Một cấu hình Tomcat an toàn không thể thay thế bảo mật ở tầng ứng dụng.

Về hỗ trợ, Apache Tomcat là phần mềm mã nguồn mở theo Apache License 2.0. Việc sử dụng phần mềm không tự tạo ra cam kết SLA hỗ trợ production từ một nhà cung cấp. Tổ chức cần quyết định sẽ dựa vào đội ngũ nội bộ, nhà cung cấp dịch vụ hay hợp đồng hỗ trợ thương mại; đồng thời xác định thời gian phản hồi và trách nhiệm xử lý sự cố.

## 10. Hiệu năng, giới hạn tài nguyên và khả năng quan sát

Tomcat có thể phục vụ nhiều request đồng thời, nhưng năng lực thực tế phụ thuộc vào toàn bộ đường đi của request: connector, thread, ứng dụng, database, dịch vụ ngoài, CPU, bộ nhớ và mạng. Tăng `maxThreads` không tự động làm hệ thống nhanh hơn. Nếu database pool đã cạn, tăng số thread có thể chỉ làm hàng đợi dài hơn và tăng áp lực lên database.

Khi thiết kế cấu hình, cần xem xét cùng nhau:

| Nhóm cấu hình | Tác động cần đánh giá |
|---|---|
| `maxThreads` | Số request có thể được xử lý đồng thời theo mô hình connector; tăng quá mức có thể gây tranh chấp CPU và tài nguyên. |
| `acceptCount` | Số kết nối có thể chờ khi luồng xử lý bận; hàng đợi lớn có thể tăng độ trễ thay vì tăng thông lượng. |
| `maxConnections` | Giới hạn kết nối được giữ bởi connector; cần phù hợp với tài nguyên hệ điều hành và topology. |
| Timeout | Giới hạn thời gian chờ kết nối hoặc xử lý; cần đồng bộ với proxy, client và timeout của dịch vụ phụ thuộc. |
| Heap và GC | Ảnh hưởng đến khả năng chứa đối tượng, thời gian thu gom rác và độ trễ. |
| DataSource pool | Giới hạn kết nối đồng thời đến database; phải tính tổng trên mọi instance. |

Không sao chép nguyên xi giá trị từ một `server.xml` mẫu sang production. Hãy đo tải nền, xác định mục tiêu độ trễ và thông lượng, kiểm thử ở mức tải dự kiến, sau đó thay đổi từng nhóm cấu hình để thấy tác động.

Một hệ thống production nên thu thập ít nhất:

- Access log với thời gian xử lý, status code và thông tin request cần thiết nhưng không làm lộ dữ liệu nhạy cảm.
- Log khởi động, log ứng dụng và log lỗi của container, có rotation và nơi lưu tập trung.
- CPU, heap, non-heap, garbage collection, số thread và trạng thái connector.
- Số kết nối đang mở, thời gian chờ, lỗi timeout và trạng thái DataSource pool.
- Tỷ lệ lỗi HTTP, độ trễ theo percentile và thông lượng theo endpoint hoặc nhóm request.
- JMX hoặc hệ thống metrics tương đương, cùng quy trình lấy thread dump và heap dump khi cần.

Log cần có chính sách retention, phân quyền truy cập và che dữ liệu cá nhân hoặc secret. Thread dump, heap dump và access log có thể chứa thông tin nhạy cảm, vì vậy cần kiểm soát cách tạo, lưu và chia sẻ chúng.

## 11. So sánh nhanh các lựa chọn

Bảng sau giúp định hướng ban đầu. Kết quả cuối cùng vẫn phải dựa trên yêu cầu của ứng dụng, phiên bản framework và năng lực vận hành của tổ chức.

| Tiêu chí | Tomcat standalone | Tomcat embedded | Jakarta EE application server |
|---|---|---|---|
| Đóng gói thường gặp | WAR triển khai lên runtime riêng | Ứng dụng đóng gói cùng runtime | WAR/EAR hoặc định dạng theo nền tảng |
| Quản lý runtime | Đội vận hành quản lý container tập trung | Runtime đi cùng vòng đời ứng dụng | Quản lý theo nền tảng application server |
| Phạm vi nền tảng | Chủ yếu là web/Servlet container | Chủ yếu là web/Servlet container | Có thể cung cấp nhiều dịch vụ Jakarta EE hơn |
| Cô lập ứng dụng | Có thể dùng chung process nếu triển khai nhiều WAR | Thường mỗi ứng dụng là một process/container riêng | Tùy server và cách triển khai |
| Phù hợp khi | Tổ chức chuẩn hóa WAR và vận hành Tomcat riêng | Dịch vụ tự chứa, triển khai độc lập | Ứng dụng cần các dịch vụ enterprise do server cung cấp |
| Điều cần quản lý | Cấu hình chung, classloader, xung đột tài nguyên | Dependency runtime, image và tài nguyên từng instance | Độ phức tạp nền tảng, vận hành và chi phí hỗ trợ |

Không nên chọn chỉ theo tiêu chí “nhẹ” hay “đầy đủ”. Hãy cân bằng yêu cầu kỹ thuật với kỹ năng của đội ngũ, quy mô hệ thống, chính sách hỗ trợ và chi phí vận hành trong suốt vòng đời.

## 12. Một số tình huống lựa chọn điển hình

### Tình huống A: Ứng dụng Spring Boot cung cấp REST API

Ứng dụng dùng Spring MVC, không phụ thuộc EJB hoặc dịch vụ Jakarta EE đặc thù, được đóng gói thành executable JAR và triển khai độc lập. Embedded Tomcat thường là lựa chọn hợp lý. Đội phát triển cần quản lý dependency Tomcat cùng ứng dụng, còn đội vận hành quản lý image, JDK, tài nguyên và health check.

### Tình huống B: Ứng dụng Servlet/JSP đóng gói WAR

Ứng dụng cần triển khai lên runtime được quản lý tập trung, sử dụng Servlet, JSP và một DataSource qua JNDI. Tomcat standalone có thể phù hợp nếu phiên bản Servlet, JDK và các thư viện tương thích. Cần chuẩn hóa cấu hình JNDI, context path, quyền truy cập và quy trình rollback.

### Tình huống C: Ứng dụng phụ thuộc EJB, JMS và giao dịch phân tán

Nếu các dịch vụ này là yêu cầu nền tảng bắt buộc, Tomcat đơn lẻ không đáp ứng đầy đủ. Nên đánh giá một Jakarta EE application server hoặc một kiến trúc khác cung cấp rõ ràng các dịch vụ cần thiết. Nếu vẫn chọn Tomcat, tổ chức phải chủ động bổ sung và chịu trách nhiệm vận hành từng thành phần.

### Tình huống D: Nhiều ứng dụng độc lập cần triển khai thường xuyên

Nếu các ứng dụng có chu kỳ release, yêu cầu tài nguyên hoặc mức độ tin cậy khác nhau, đặt tất cả trong cùng một Tomcat có thể tạo coupling vận hành. Tách thành các instance hoặc container riêng giúp giới hạn phạm vi ảnh hưởng và cho phép nâng cấp độc lập, đổi lại cần quản lý nhiều runtime hơn.

## 13. Quy trình đánh giá trước khi đưa vào production

Có thể dùng quy trình sau trong một buổi thiết kế hoặc proof of concept:

1. **Lập danh sách yêu cầu:** ghi lại API web, JSP, WebSocket, JNDI, session, transaction, messaging và các dịch vụ nền tảng mà ứng dụng thực sự cần.
2. **Chốt ma trận tương thích:** kiểm tra JDK, Tomcat, Servlet/Jakarta, framework và dependency; đánh dấu các thư viện chưa có bản tương thích.
3. **Chọn mô hình triển khai:** quyết định standalone, embedded hay container; xác định process boundary, cách cấu hình và trách nhiệm của từng đội.
4. **Thiết kế mạng và bảo mật:** xác định proxy, TLS termination, connector, forwarded header, cổng quản trị, secret và quyền hệ điều hành.
5. **Thiết kế trạng thái:** quyết định session local, sticky session, replication hay external store; thử nghiệm hành vi khi node bị dừng.
6. **Đo tải và giới hạn tài nguyên:** kiểm tra thread, connection pool, heap, timeout, độ trễ và khả năng phục hồi khi database hoặc dịch vụ ngoài chậm.
7. **Kiểm tra vận hành:** xác nhận log, metrics, health check, alert, backup, rollback, cập nhật bảo mật và quy trình xử lý sự cố.
8. **Ghi lại quyết định:** nêu lý do chọn Tomcat, các giả định, giới hạn đã chấp nhận, chủ sở hữu vận hành và điều kiện cần xem xét lại lựa chọn.

Một quyết định tốt phải có tiêu chí kiểm chứng. Ví dụ, thay vì ghi “Tomcat đáp ứng tải cao”, hãy ghi mục tiêu request/giây, percentile latency, tỷ lệ lỗi, thời gian khởi động, giới hạn CPU/memory và kết quả kiểm thử trên cấu hình dự kiến.

## 14. Checklist ra quyết định

Trước khi phê duyệt Tomcat cho một ứng dụng, hãy trả lời được các câu hỏi sau:

- [ ] Ứng dụng thực sự cần Servlet container hay cần một Jakarta EE application server đầy đủ?
- [ ] Phiên bản Tomcat còn được hỗ trợ và tương thích với JDK đang dùng?
- [ ] Namespace `javax.*` hay `jakarta.*` đã thống nhất xuyên suốt ứng dụng và dependency?
- [ ] Framework, thư viện, build và pipeline đều tương thích với runtime đích?
- [ ] Đã chọn standalone, embedded hay container và xác định người chịu trách nhiệm vận hành?
- [ ] Đã xác định proxy, connector, TLS, forwarded header và phạm vi truy cập cổng quản trị?
- [ ] Chiến lược session có đáp ứng scale-out, restart và failover?
- [ ] JNDI, DataSource, connection pool và secret được quản lý rõ ràng?
- [ ] Cấu hình classloader và ranh giới cô lập ứng dụng phù hợp với mức độ tin cậy?
- [ ] Có log, metrics, alert, health check, backup, rollback và lịch vá bảo mật?
- [ ] Đã kiểm thử tải, lỗi phụ thuộc và quy trình triển khai trên môi trường gần production?

Tomcat là lựa chọn hiệu quả khi yêu cầu của ứng dụng phù hợp với vai trò servlet container và tổ chức có quy trình quản lý runtime rõ ràng. Quyết định đúng cần xét cả tương thích, mô hình triển khai, mạng, session, tài nguyên và trách nhiệm bảo trì. Khi những yêu cầu enterprise vượt khỏi phạm vi web container, hãy đánh giá application server hoặc kiến trúc khác trước khi tự ghép thêm nhiều dịch vụ vào Tomcat.
