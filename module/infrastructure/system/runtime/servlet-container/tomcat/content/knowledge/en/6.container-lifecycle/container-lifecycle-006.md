# Ứng dụng khởi động lỗi trong khi tiến trình Tomcat vẫn còn

Một tiến trình Apache Tomcat có thể khởi động thành công nhưng một web application bên trong lại không deploy được. Khi đó JVM vẫn chạy, Service và HTTP Connector có thể tiếp tục lắng nghe, trong khi Context của ứng dụng ở trạng thái lỗi hoặc không sẵn sàng. Đây là tình huống dễ gây nhầm lẫn: kiểm tra thấy process còn sống hoặc cổng 8080 vẫn mở, nhưng người dùng lại nhận 404, 503, lỗi khởi tạo hoặc không truy cập được chức năng nghiệp vụ.

Muốn xử lý đúng, cần phân biệt sức khỏe của tiến trình Tomcat với sức khỏe của từng web application. Tomcat là servlet container quản lý connector, vòng đời servlet, classloader, triển khai WAR, session và JNDI; vì vậy lỗi có thể xảy ra ở nhiều tầng khác nhau. Bài viết trình bày cách nhận diện tầng lỗi, đọc log để tìm nguyên nhân gốc, khắc phục và ngăn lỗi ứng dụng khởi động lọt qua health check production.

## 1. Hiểu đúng hiện tượng: process sống không có nghĩa ứng dụng sẵn sàng

Tomcat có nhiều tầng vòng đời. Ở mức đơn giản, một instance gồm:

~~~text
JVM process
└── Server
    └── Service
        ├── Connector (HTTP/HTTPS)
        └── Engine
            └── Host
                ├── Context /application-a
                │   └── Servlet, Filter, Listener
                └── Context /application-b
                    └── Servlet, Filter, Listener
~~~

Các thành phần này không có cùng một phạm vi lỗi:

| Tầng | Ví dụ lỗi | Phạm vi ảnh hưởng thường gặp |
|---|---|---|
| JVM/process | JVM crash, thiếu native memory nghiêm trọng, tiến trình bị kill | Toàn bộ instance Tomcat |
| Server/Service | Cấu hình Server sai hoặc thành phần cấp instance không thể khởi tạo | Có thể ngăn instance khởi động |
| Connector | Cổng bị chiếm, TLS connector sai, protocol handler không start | Connector liên quan; các connector khác có thể vẫn hoạt động |
| Engine/Host | Cấu hình container hoặc virtual host không hợp lệ | Một cây định tuyến hoặc nhiều ứng dụng thuộc phạm vi đó |
| Context/web application | WAR lỗi, listener không khởi tạo, Spring context thất bại, JNDI thiếu | Thường là một ứng dụng |
| Servlet/endpoint | Servlet khởi tạo trễ hoặc xử lý request ném exception | Một servlet hoặc một nhóm endpoint |

Tomcat có thể ghi lỗi khi deploy một Context nhưng vẫn hoàn tất khởi động Server. Do đó, thông báo như Server startup in ... milliseconds không chứng minh tất cả ứng dụng đều sẵn sàng. Ngược lại, một Context lỗi cũng không nhất thiết làm mọi ứng dụng khác trong cùng Engine dừng theo.

Một số lỗi xảy ra khi ứng dụng khởi động, ví dụ ServletContextListener.contextInitialized, ServletContainerInitializer, filter hoặc servlet có load-on-startup. Một số servlet khác được khởi tạo lười ở request đầu tiên; vì vậy lỗi chỉ xuất hiện sau khi process đã chạy và người dùng gọi endpoint.

## 2. Phân biệt bốn trạng thái cần kiểm tra

Khi nhận thông báo “Tomcat vẫn chạy nhưng ứng dụng không lên”, hãy kiểm tra riêng bốn câu hỏi:

1. **Process còn sống không?** JVM có còn tồn tại và không bị crash hoặc supervisor restart liên tục?
2. **Connector có nhận kết nối không?** Cổng có LISTEN, TCP/TLS handshake có thành công?
3. **Context có deploy và sẵn sàng không?** Tomcat có khởi tạo web application thành công và ánh xạ đúng context path?
4. **Chức năng ứng dụng có hoạt động không?** Endpoint có đáp ứng, database và dịch vụ phụ thuộc có sẵn sàng?

| Quan sát | Có thể kết luận | Chưa thể kết luận |
|---|---|---|
| PID Java còn tồn tại | JVM process chưa kết thúc | Connector hoặc ứng dụng hoạt động |
| Cổng 8080 ở trạng thái LISTEN | Có tiến trình đang lắng nghe cổng đó | WAR đã deploy thành công |
| Tomcat trả HTTP response | Có đường xử lý HTTP tới một thành phần | Đúng ứng dụng hoặc dependency nghiệp vụ đã sẵn sàng |
| Trang mặc định Tomcat trả 200 | Endpoint root đang phản hồi | Context /inventory hoạt động |
| Một endpoint health trả 200 | Endpoint đó đang phản hồi theo logic health hiện tại | Tất cả endpoint và dependency đều khỏe nếu health check quá nông |

Một Context lỗi có thể biểu hiện thành 404 vì ứng dụng không được ánh xạ hoặc không còn được phục vụ; một số cấu hình/proxy có thể trả 502 hoặc 503; lỗi trong servlet đang chạy có thể trả 500. Không dùng một status code duy nhất để suy ra nguyên nhân. Cần đối chiếu request URL, access log, log deploy và log ứng dụng.

## 3. Trình tự khởi động và điểm có thể thất bại

Khi Tomcat khởi động, các thành phần cấp process và container được tạo trước khi các web application hoàn tất deploy. Có thể hình dung luồng tổng quát:

~~~mermaid
flowchart TD
    A[JVM process bắt đầu] --> B[Đọc cấu hình Server]
    B --> C[Khởi tạo Service và Engine]
    C --> D[Khởi động Connector]
    D --> E[Host phát hiện ứng dụng]
    E --> F[Đọc Context descriptor và WAR]
    F --> G[Tạo WebApplicationClassLoader]
    G --> H[Đọc web.xml, annotation và initializer]
    H --> I[Khởi tạo listener, filter và servlet cần eager init]
    I --> J{Context start thành công?}
    J -->|Có| K[Context sẵn sàng nhận request]
    J -->|Không| L[Context deploy/start thất bại]
    D --> M[Tomcat process có thể vẫn tiếp tục chạy]
    L --> M
    K --> N[Ứng dụng xử lý request]
~~~

Sơ đồ chỉ mô tả các bước chính. Trình tự chi tiết và mức độ song song phụ thuộc phiên bản, Host configuration, cơ chế auto-deploy và loại ứng dụng.

Các điểm lỗi thường gặp:

- Đọc WAR hoặc Context descriptor: XML không hợp lệ, file thiếu, quyền truy cập sai.
- Tạo classloader và nạp thư viện: thiếu JAR, sai phiên bản, xung đột class hoặc namespace javax/jakarta.
- Quét annotation và khởi tạo framework: initializer, listener hoặc Spring application context thất bại.
- Tạo tài nguyên: JNDI Resource, DataSource, JDBC driver hoặc secret không truy cập được.
- Khởi tạo servlet/filter: init() ném exception hoặc class không tương thích.
- Xử lý request đầu tiên: servlet lazy-init hoặc dependency chỉ được gọi khi có traffic mới phát sinh lỗi.

## 4. Đọc log đúng chỗ và đúng thời điểm

Log là bằng chứng chính để phân biệt lỗi deploy với lỗi request. Hãy dùng đúng CATALINA_BASE của instance đang chạy; trong mô hình nhiều instance, mỗi BASE có thể có thư mục logs riêng.

### 4.1. Những nguồn log cần đối chiếu

| Nguồn | Nội dung thường tìm thấy |
|---|---|
| Console/stdout/stderr | Thông báo khi chạy foreground, stack trace hoặc output không đi qua handler file |
| logs/catalina.<date>.log | Sự kiện cấp Server, Service, Connector và container theo cấu hình logging |
| logs/localhost.<date>.log | Nhiều thông báo deploy, start/stop Context và lỗi web application của Host localhost |
| Log của ứng dụng | Spring, framework, business initialization, kết nối database và lỗi nghiệp vụ |
| Access log | URL, status, thời gian xử lý và thông tin request theo AccessLogValve |
| Log reverse proxy/load balancer | Request upstream, thời gian kết nối, timeout và status do proxy trả về |

Tên file cụ thể phụ thuộc conf/logging.properties, JULI handler, Host và cấu hình access log. Trong chế độ catalina.sh run hoặc catalina.bat run, hãy quan sát console; catalina.out thường gắn với cách chuyển hướng stdout/stderr khi chạy nền trên Unix và không phải nơi duy nhất chứa log.

### 4.2. Tìm lỗi đầu tiên, không chỉ nhìn dòng cuối

Một stack trace dài có thể chứa nhiều exception lồng nhau. Hãy tìm thông báo đầu tiên liên quan đến Context đang deploy, sau đó lần theo các dòng Caused by để xác định nguyên nhân gốc.

Các thông báo thường gặp:

- Error deploying web application archive [...]: HostConfig không thể deploy WAR được chỉ ra.
- Error starting child: một Container con, thường là Context, không start thành công.
- One or more listeners failed to start: một hoặc nhiều listener của web application khởi tạo thất bại.
- Context [...] startup failed due to previous errors: Context không hoàn tất startup vì lỗi đã xảy ra trước đó.
- ClassNotFoundException hoặc NoClassDefFoundError: thiếu class hoặc dependency không được nạp đúng.
- UnsupportedClassVersionError: bytecode được biên dịch bằng phiên bản Java mới hơn khả năng runtime đang chạy.
- NoSuchMethodError, NoSuchFieldError hoặc LinkageError: thường có xung đột phiên bản thư viện hoặc binary không tương thích.
- NamingException hoặc lỗi lookup java:comp/env: JNDI resource không được khai báo hoặc không tìm thấy.

Không phải mọi SEVERE đều có nghĩa toàn bộ Tomcat chết. Hãy đọc tên Context, Host, component và timestamp trên từng dòng. Một lỗi của /inventory có thể không liên quan đến /portal.

### 4.3. Đối chiếu theo cùng một request hoặc một lần deploy

Ghi lại thời điểm xảy ra lỗi, context path, hostname, request ID nếu có và PID Tomcat. Sau đó đối chiếu:

1. Log container ở thời điểm deploy.
2. Log ứng dụng ở thời điểm listener/framework khởi tạo.
3. Access log của request bị lỗi.
4. Log proxy/load balancer nếu request đi qua tầng này.

Nếu lỗi xuất hiện trước khi có access log, vấn đề có thể nằm trong deploy hoặc đường mạng. Nếu access log ghi request nhưng app log có exception, lỗi đã đi vào ứng dụng. Nếu proxy trả 502/504 mà Tomcat không ghi request tương ứng, kiểm tra proxy-to-Tomcat connectivity và timeout.

## 5. Xác minh process và Connector trước khi điều tra WAR

Không vội restart. Trước hết xác nhận đúng instance và cổng đang kiểm tra.

### 5.1. Linux

~~~bash
# Tìm tiến trình Tomcat và command line.
ps -ef | grep '[o]rg.apache.catalina.startup.Bootstrap'

# Xem cổng đang lắng nghe.
ss -ltnp | grep ':8080'

# Gọi endpoint bằng đúng context path.
curl -sv -o /dev/null -w '%{http_code}\n' \
  http://127.0.0.1:8080/inventory/health
~~~

Thay 8080 và /inventory/health bằng cổng, context path và endpoint thực tế. Nếu curl không kết nối được, kiểm tra Connector, địa chỉ bind, firewall và proxy trước. Nếu kết nối được nhưng endpoint lỗi, tiếp tục kiểm tra Context và ứng dụng.

### 5.2. Windows PowerShell

~~~powershell
# Tìm Java process và command line.
Get-CimInstance Win32_Process -Filter "Name = 'java.exe'" |
    Select-Object ProcessId, CommandLine

# Kiểm tra cổng đang LISTEN.
Get-NetTCPConnection -LocalPort 8080 -State Listen

# Kiểm tra endpoint ứng dụng.
Invoke-WebRequest -Uri 'http://127.0.0.1:8080/inventory/health' -UseBasicParsing
~~~

Một máy có thể chạy nhiều Java process hoặc nhiều Tomcat instance. Đừng kết luận process vừa tìm thấy chính là instance phục vụ cổng cần kiểm tra. Đối chiếu command line, CATALINA_BASE, PID sở hữu socket và log của đúng instance.

### 5.3. Dùng Tomcat Manager khi đã được bảo vệ

Nếu Manager application được cài và cho phép truy cập từ địa chỉ quản trị tin cậy, trang liệt kê ứng dụng có thể hỗ trợ xem context path và trạng thái triển khai. Giao diện text của Manager cũng có endpoint list ứng dụng. Chỉ bật và sử dụng công cụ này trong mạng quản trị, với tài khoản có quyền tối thiểu; không mở Manager công khai trên Internet để tiện debug.

Manager là một nguồn quan sát bổ sung, không thay thế log. Nếu Manager không được cài hoặc không truy cập được, có thể dùng log, JMX đã bảo vệ, access log và kiểm tra HTTP trực tiếp.

## 6. Các nguyên nhân phổ biến khiến một ứng dụng không start

### 6.1. WAR hoặc Context descriptor không hợp lệ

Triệu chứng:

- Tomcat ghi lỗi deploy archive hoặc không tạo Context mong muốn.
- Ứng dụng không xuất hiện tại context path dự kiến.
- Log có XML parse error, lỗi đọc file hoặc lỗi giải nén WAR.

Nguyên nhân có thể:

- WAR được build lỗi, thiếu WEB-INF/web.xml bắt buộc theo ứng dụng hoặc thiếu thư viện.
- META-INF/context.xml hoặc descriptor bên ngoài có XML không hợp lệ.
- Tên file descriptor không khớp context path, sai thư mục Engine/Host hoặc CATALINA_BASE.
- File WAR hoặc thư mục docBase không đọc được bởi user Tomcat.
- Disk đầy, filesystem read-only hoặc quyền truy cập temp/work không phù hợp.

Hướng xử lý: kiểm tra artifact và descriptor đúng phiên bản; kiểm tra quyền đọc/ghi; xác minh appBase, docBase, xmlBase, tên Host và context path. Nếu cần rebuild, so sánh checksum và phiên bản WAR với artifact đã được phê duyệt.

### 6.2. Thiếu thư viện hoặc xung đột classloader

Triệu chứng thường là ClassNotFoundException, NoClassDefFoundError, NoSuchMethodError, ClassCastException hoặc LinkageError.

Nguyên nhân:

- Dependency không được đóng gói trong WEB-INF/lib dù ứng dụng cần nó.
- Thư viện đặt nhầm giữa CATALINA_BASE/lib và WEB-INF/lib.
- Hai phiên bản của cùng thư viện được nạp từ các classloader khác nhau.
- Ứng dụng dùng API javax.servlet nhưng chạy trên Tomcat yêu cầu jakarta.servlet, hoặc ngược lại.
- Dependency được build bằng JDK/API mới hơn runtime.

Hướng xử lý:

1. Xác định class bị thiếu hoặc method/signature không tương thích từ stack trace.
2. Kiểm tra dependency tree và nội dung WAR.
3. Kiểm tra vị trí JAR dùng chung trong Tomcat lib và JAR riêng trong WEB-INF/lib.
4. Đối chiếu phiên bản JDK, Tomcat, Servlet API và framework.
5. Loại bỏ JAR trùng hoặc nâng cấp/downgrade dependency theo ma trận tương thích.

Không copy một JAR ngẫu nhiên vào CATALINA_BASE/lib để làm lỗi biến mất. Thay đổi thư viện dùng chung có thể ảnh hưởng mọi ứng dụng trong cùng instance.

### 6.3. Listener, initializer hoặc framework context khởi tạo thất bại

Nhiều framework thực hiện công việc quan trọng trong ServletContextListener, ServletContainerInitializer hoặc listener do framework đăng ký. Spring có thể tạo ApplicationContext, quét component, đọc cấu hình và khởi tạo bean trong giai đoạn này.

Các lỗi thường gặp:

- Bean phụ thuộc một property chưa được cấu hình.
- Không tìm thấy file cấu hình hoặc profile được chỉ định.
- Hai bean cùng tên hoặc dependency injection không giải quyết được.
- Migration database thất bại.
- Framework không tương thích với Servlet API hoặc JDK.
- Listener thực hiện kết nối dịch vụ ngoài nhưng endpoint không truy cập được.

Đọc exception gốc trong log framework, kiểm tra profile và property source mà Tomcat process thực sự nhận. Đừng giả định biến môi trường của terminal đăng nhập cũng tồn tại trong Windows Service, systemd hoặc container.

### 6.4. JNDI Resource, DataSource hoặc database không sẵn sàng

Ứng dụng có thể phụ thuộc vào DataSource được khai báo trong Context descriptor, server.xml hoặc cấu hình JNDI khác. Nếu tên resource không khớp, JDBC driver thiếu, secret sai hoặc database không thể kết nối, listener/framework có thể thất bại và kéo theo Context không start.

Kiểm tra:

- Resource có được khai báo đúng phạm vi Context/Host/Global không?
- resource-ref trong WEB-INF/web.xml và tên lookup của ứng dụng có nhất quán không?
- JDBC driver có nằm trong classloader phù hợp không?
- URL, username, secret và TLS certificate có đúng môi trường không?
- Database có chấp nhận kết nối từ máy/container Tomcat không?
- Pool có thể tạo kết nối trong timeout đã cấu hình không?

Không tăng timeout hoặc connection pool ngay lập tức khi chưa xác định nguyên nhân. Nếu database đang từ chối kết nối, tăng số lần retry có thể làm quá tải dependency và kéo dài thời gian deploy.

### 6.5. Servlet hoặc Filter khởi tạo thất bại

Servlet được cấu hình load-on-startup có thể được khởi tạo trong giai đoạn deploy. Nếu phương thức init() ném exception, ứng dụng hoặc servlet liên quan có thể không sẵn sàng. Filter cũng có thể thất bại khi khởi tạo nếu phụ thuộc thiếu.

Servlet không được cấu hình eager initialization có thể chỉ được tạo khi request đầu tiên đến. Vì vậy, Context có thể start thành công nhưng một endpoint cụ thể vẫn lỗi ngay lần truy cập đầu.

Kiểm tra stack trace của init(), cấu hình servlet mapping, thứ tự filter, dependency được inject và các tài nguyên đọc trong quá trình khởi tạo.

### 6.6. Sai cấu hình môi trường hoặc quyền hệ điều hành

Ứng dụng có thể chạy ở máy phát triển nhưng lỗi trên server vì:

- Biến môi trường, JVM system property hoặc profile không được truyền cho process Tomcat.
- Đường dẫn file cấu hình dùng đường dẫn tương đối và working directory khác dự kiến.
- User chạy Tomcat không có quyền đọc file, ghi log, temp hoặc work.
- Secret/certificate chỉ tồn tại trên máy phát triển.
- Múi giờ, locale, encoding hoặc timezone khác gây lỗi dữ liệu.
- Filesystem đầy, inode cạn hoặc thư mục tạm bị mount read-only.

So sánh cấu hình hiệu lực và quyền của đúng service account. Không giải quyết bằng cách chạy Tomcat dưới quyền root/Administrator hoặc cấp quyền ghi toàn bộ cây thư mục.

## 7. Khoanh vùng nhanh bằng triệu chứng

| Triệu chứng | Tầng nên kiểm tra đầu tiên | Bằng chứng cần tìm |
|---|---|---|
| PID Java biến mất | JVM/process/supervisor | Exit code, JVM fatal error log, OOM kill, service manager events |
| PID còn nhưng không có cổng LISTEN | Server/Service/Connector | Lỗi bind, protocol handler, TLS hoặc cấu hình Server |
| Cổng LISTEN nhưng mọi Context đều lỗi | Host/Engine hoặc dependency dùng chung | Log deploy của nhiều ứng dụng, classloader/common library, global resource |
| Chỉ một Context không truy cập được | WAR/Context descriptor | Error deploying, Error starting child, Context startup failed |
| Ứng dụng start nhưng một endpoint trả 500 | Servlet/Filter/business logic | Access log, application stack trace, lazy init |
| 404 chỉ ở một context path | Mapping/deploy/Host | Tên WAR/XML, context path, Host header, deploy status |
| 502/504 qua reverse proxy nhưng gọi localhost được | Proxy/upstream | Upstream host/port, timeout, health check và routing |
| Nhiều ứng dụng cùng lỗi database | JNDI/global DataSource/database | Resource dùng chung, secret, network và DB health |

Nếu một thay đổi gần đây tác động nhiều Context cùng lúc, hãy kiểm tra thành phần dùng chung trước: JDK, Tomcat library, global naming resource, cấu hình Host, network policy và database. Nếu chỉ một WAR lỗi sau release, bắt đầu từ artifact và dependency của WAR đó.

## 8. Quy trình xử lý sự cố từng bước

Thực hiện theo thứ tự sau để tránh làm mất bằng chứng hoặc gây gián đoạn không cần thiết.

### Bước 1: Ghi nhận phạm vi và thời điểm

Ghi lại:

- Tên instance, PID, CATALINA_BASE, phiên bản Tomcat và JDK.
- Context path, Host header và endpoint bị lỗi.
- Thời điểm bắt đầu deploy hoặc release gần nhất.
- HTTP status, request ID và nơi phát sinh response (proxy hay Tomcat).
- Những ứng dụng khác trên cùng instance có bị ảnh hưởng hay không.

### Bước 2: Xác nhận process và Connector

Kiểm tra PID, socket LISTEN và thử request trực tiếp tới Connector. Nếu Connector không nhận kết nối, điều tra tầng Server/Service/Connector trước khi đọc sâu vào mã ứng dụng.

### Bước 3: Xác nhận Context có deploy thành công

Tìm log Deploying web application archive, Deployment of web application archive ... has finished hoặc thông báo lỗi deploy tương ứng. Tìm Context path trong log và kiểm tra trạng thái qua công cụ quản trị nếu có.

Một dòng deploy hoàn tất không thay thế việc kiểm tra endpoint. Một ứng dụng có thể deploy được nhưng gặp lỗi khi servlet lazy-init hoặc khi truy cập dependency ở request đầu.

### Bước 4: Tìm exception gốc

Đọc log Context và log ứng dụng từ thời điểm startup. Tập trung vào exception đầu tiên, các dòng Caused by, class, resource hoặc property được nhắc tới. Ghi nhận tên component thất bại để xác định lỗi thuộc listener, filter, servlet, JNDI hay framework.

### Bước 5: Kiểm tra dependency và cấu hình hiệu lực

Đối chiếu đúng WAR đang chạy, descriptor bên ngoài, CATALINA_BASE, JNDI resource, biến môi trường và JDK. Kiểm tra file thực sự được Tomcat đọc; đừng chỉ nhìn bản cấu hình trong source repository.

### Bước 6: Chọn hành động khắc phục nhỏ nhất

- Sai artifact: rollback về WAR trước đó đã biết hoạt động.
- Sai descriptor/property: sửa đúng file và triển khai lại theo quy trình.
- Thiếu dependency: bổ sung dependency đúng phiên bản và build artifact mới.
- Database/service ngoài lỗi: khôi phục dependency hoặc áp dụng cơ chế retry/readiness phù hợp.
- Connector/process lỗi: xử lý ở tầng instance và đánh giá ảnh hưởng đến tất cả ứng dụng.

### Bước 7: Kiểm chứng và theo dõi

Sau khi sửa, xác nhận Context start thành công, endpoint health hoạt động, dependency đã kết nối, log không còn lỗi lặp lại và load balancer đưa instance trở lại phục vụ. Theo dõi đủ thời gian để phát hiện lỗi chỉ xảy ra ở request đầu hoặc dưới tải.

~~~mermaid
flowchart TD
    A[Ứng dụng không truy cập được] --> B{Tomcat process còn sống?}
    B -->|Không| C[Điều tra JVM, OOM, crash và supervisor]
    B -->|Có| D{Connector đang LISTEN?}
    D -->|Không| E[Kiểm tra Server, Service, Connector, port và TLS]
    D -->|Có| F{Context deploy thành công?}
    F -->|Không| G[Đọc deploy log và Context startup exception]
    F -->|Có| H{Endpoint health đáp ứng?}
    H -->|Không| I[Kiểm tra servlet, framework và dependency]
    H -->|Có| J[Kiểm tra proxy, routing và health check]
    G --> K[Sửa cấu hình/dependency hoặc rollback]
    I --> K
    C --> L[Khôi phục process theo quy trình]
    E --> L
    J --> M[Sửa proxy/health policy]
    K --> N[Deploy lại và xác minh]
    L --> N
    M --> N
~~~

## 9. Ví dụ thực tế: Tomcat còn chạy nhưng Spring application không lên

Giả sử instance Tomcat đang chạy trên cổng 8080. WAR inventory.war được deploy tại /inventory. Sau một lần release:

- PID Java vẫn tồn tại.
- ss -ltnp cho thấy cổng 8080 đang LISTEN.
- Truy cập / trả về trang mặc định.
- Truy cập /inventory/health trả 404.
- localhost.<date>.log có thông báo Context startup failed.

Log ứng dụng có chuỗi lỗi rút gọn:

~~~text
Error starting application context
Caused by: org.springframework.beans.factory.BeanCreationException:
  Error creating bean with name 'inventoryRepository'
Caused by: javax.naming.NameNotFoundException:
  Name [jdbc/InventoryDB] is not bound in this Context
~~~

Ở đây process và Connector vẫn hoạt động. Lỗi nằm trong quá trình khởi tạo Spring context khi lookup JNDI DataSource. Hướng xử lý:

1. Kiểm tra descriptor có hiệu lực của /inventory: META-INF/context.xml hay file bên ngoài trong XML base.
2. Kiểm tra Resource có tên jdbc/InventoryDB và được khai báo ở đúng Context.
3. Đối chiếu tên lookup trong ứng dụng, resource-ref và tên Resource.
4. Kiểm tra driver, pool factory và classloader.
5. Sửa cấu hình hoặc rollback descriptor đã biết hoạt động.
6. Reload/redeploy /inventory theo quy trình được tổ chức cho phép.
7. Gọi /inventory/health, xác nhận ứng dụng kết nối database và kiểm tra log sau deploy.

Không cần restart toàn bộ Tomcat nếu chỉ một Context bị lỗi và cơ chế triển khai cho phép sửa/redeploy riêng ứng dụng. Nếu thay đổi liên quan đến thư viện dùng chung, cấu hình Server hoặc Connector, phải đánh giá phạm vi ảnh hưởng rộng hơn trước khi reload.

## 10. Phục hồi ứng dụng mà không làm mất thêm dữ liệu

Khi Context không start, tránh thực hiện nhiều hành động cùng lúc như xóa thư mục work, thay JAR, sửa server.xml và restart toàn instance. Những thao tác này làm mất dấu nguyên nhân và có thể tạo thêm lỗi.

Một quy trình phục hồi an toàn:

1. Lưu lại log liên quan, thời điểm, phiên bản artifact và descriptor hiện tại.
2. Xác định thay đổi gần nhất có quan hệ với lỗi.
3. Nếu release mới gây lỗi và có artifact trước đó đã kiểm chứng, rollback WAR/config theo quy trình.
4. Nếu chỉ cần sửa Context, ưu tiên thao tác trên đúng ứng dụng; không restart toàn bộ instance nếu không cần.
5. Trước khi redeploy, đánh giá tác động tới session, request đang xử lý và tác vụ nền của ứng dụng.
6. Kiểm tra lại endpoint, database, cache, message broker và các dependency liên quan.
7. Ghi nhận nguyên nhân, cách sửa và bước phòng ngừa để lần sau có thể phát hiện sớm.

Không xóa work, temp, log hoặc file ứng dụng trong khi process đang sử dụng chúng chỉ để “làm sạch”. Nếu cần làm sạch cache/JSP work directory, dừng hoặc undeploy đúng cách, xác định chính xác thư mục của instance/Context và tuân thủ quy trình vận hành.

## 11. Thiết kế health check để phát hiện Context lỗi

Một health check chỉ xác nhận TCP port mở hoặc process tồn tại là quá nông cho ứng dụng web. Với production, cần tách ít nhất hai loại kiểm tra:

| Kiểm tra | Mục tiêu | Ví dụ |
|---|---|---|
| Liveness | Xác định process có còn hoạt động và có thể tiếp tục chạy không | JVM không bị treo; endpoint liveness nhẹ phản hồi |
| Readiness | Xác định ứng dụng có thể nhận traffic nghiệp vụ không | Context đã khởi tạo, cấu hình bắt buộc hợp lệ, dependency quan trọng sẵn sàng |

Readiness nên được gắn với đúng Context và endpoint ứng dụng. Nếu /inventory lỗi startup, load balancer cần loại endpoint inventory khỏi traffic; nếu kiến trúc chạy một Tomcat process chứa nhiều ứng dụng, cần cân nhắc cách phản ánh lỗi từng ứng dụng vào trạng thái của instance.

Không đưa mọi dependency tùy chọn vào readiness. Ví dụ, một dịch vụ báo cáo không bắt buộc có thể tạm thời lỗi mà không nên làm toàn bộ ứng dụng ngừng nhận traffic. Ngược lại, nếu database là điều kiện bắt buộc để xử lý request, readiness cần phản ánh khả năng kết nối đó hoặc có cơ chế degradation được thiết kế rõ ràng.

Đặt timeout và retry có giới hạn. Health check gọi database liên tục với tần suất cao có thể làm tăng tải khi dependency đang gặp sự cố. Tránh cấu hình liveness quá nhạy khiến Kubernetes/systemd liên tục restart Tomcat chỉ vì một dịch vụ bên ngoài tạm thời chậm.

Với nhiều ứng dụng dùng chung một process, hãy quyết định chính sách khi một Context lỗi:

- Nếu ứng dụng đó là thành phần bắt buộc của node, readiness của node có thể chuyển sang fail.
- Nếu các ứng dụng độc lập và có thể phục vụ riêng, dùng health check theo ứng dụng hoặc tách instance để load balancer định tuyến độc lập.
- Nếu lỗi Context chỉ ảnh hưởng một tenant, không để một health endpoint tổng quát che giấu lỗi của tenant đó.

## 12. Phòng ngừa lỗi khởi động lọt vào production

### 12.1. Kiểm tra artifact trước khi deploy

- Build WAR từ pipeline có thể tái lập.
- Kiểm tra dependency và namespace Servlet/Jakarta.
- Chạy test khởi động trên đúng JDK và nhánh Tomcat mục tiêu.
- Kiểm tra Context descriptor, web.xml, resource-ref và file cấu hình ngoài.
- Gắn version hoặc checksum cho artifact để đối chiếu lúc vận hành.

### 12.2. Kiểm thử startup cùng dependency

Một bài test chỉ khởi tạo JVM không đủ. Trong staging, cần deploy WAR vào môi trường Tomcat gần production và kiểm tra:

- Listener và framework context khởi tạo.
- Servlet eager-init và endpoint quan trọng.
- JNDI DataSource và kết nối database.
- Cache, message broker, file store hoặc dịch vụ ngoài bắt buộc.
- Endpoint readiness trả trạng thái đúng khi dependency mất và khi được khôi phục.

### 12.3. Triển khai có kiểm soát

- Dùng rolling/canary deployment nếu kiến trúc hỗ trợ.
- Chỉ đưa node vào load balancer sau khi readiness pass.
- Theo dõi log deploy và tỷ lệ lỗi ngay sau release.
- Có artifact và cấu hình trước đó để rollback.
- Không dùng một lần restart toàn cụm để che lỗi Context.

### 12.4. Tách phạm vi lỗi khi cần

Nếu nhiều ứng dụng có chu kỳ release, yêu cầu tài nguyên hoặc mức độ tin cậy khác nhau, triển khai tất cả trong một Tomcat process tạo ra phạm vi ảnh hưởng chung. Một Context lỗi có thể không dừng Context khác, nhưng vẫn chia sẻ heap, CPU, thread pool, classloader dùng chung, global resource và vòng đời process. Tách ứng dụng thành các Tomcat instance hoặc container riêng giúp giới hạn tác động và kiểm soát readiness/rollback độc lập hơn.

## 13. Checklist xử lý sự cố

Khi một ứng dụng lỗi khởi động nhưng Tomcat còn chạy, hãy kiểm tra:

- [ ] Đã xác nhận đúng PID, phiên bản Tomcat, JDK và CATALINA_BASE.
- [ ] Đã xác nhận Connector có LISTEN và thử kết nối trực tiếp.
- [ ] Đã xác định chính xác Host và context path của ứng dụng lỗi.
- [ ] Đã kiểm tra log deploy của Context và log ứng dụng cùng thời điểm.
- [ ] Đã tìm exception đầu tiên và lần theo Caused by đến nguyên nhân gốc.
- [ ] Đã kiểm tra WAR, descriptor, dependency, classloader và namespace javax/jakarta.
- [ ] Đã kiểm tra JNDI, DataSource, secret, database và dependency bên ngoài.
- [ ] Đã kiểm tra quyền file, disk, temp/work và biến môi trường của đúng service account.
- [ ] Đã xác định ứng dụng khác trên cùng instance có bị ảnh hưởng không.
- [ ] Đã chọn sửa đúng tầng hoặc rollback artifact/config thay vì restart tùy tiện.
- [ ] Đã xác nhận Context start, endpoint health và dependency sau khắc phục.
- [ ] Readiness/load balancer chỉ đưa ứng dụng trở lại nhận traffic sau khi kiểm chứng đạt.

## 14. Tài liệu tham khảo chính thức

- [Apache Tomcat 10.1 - Application Developer's Guide: Deployment](https://tomcat.apache.org/tomcat-10.1-doc/appdev/deployment.html): cách Tomcat triển khai web application.
- [Apache Tomcat 10.1 - Host Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/host.html): appBase, autoDeploy, deployOnStartup và cấu hình Host.
- [Apache Tomcat 10.1 - Context Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/context.html): Context descriptor và vòng đời web application.
- [Apache Tomcat 10.1 - Logging](https://tomcat.apache.org/tomcat-10.1-doc/logging.html): JULI, logger và cấu hình log.
- [Apache Tomcat 10.1 - Running Tomcat](https://tomcat.apache.org/tomcat-10.1-doc/RUNNING.txt): script, biến môi trường và cách chạy Tomcat.

Các ví dụ và tên log trong bài phản ánh cách triển khai Tomcat phổ biến; tên file, mặc định và thông báo cụ thể phụ thuộc phiên bản cùng cấu hình. Khi xử lý production, luôn đối chiếu tài liệu của nhánh Tomcat đang chạy và log thực tế của instance.

Điểm cốt lõi của tình huống này là phân biệt process với Context. JVM còn sống và Connector đang mở chỉ chứng minh container vẫn nhận kết nối ở tầng mạng. Muốn biết ứng dụng đã sẵn sàng, phải xác minh deploy, vòng đời listener/filter/servlet, dependency và endpoint nghiệp vụ. Đọc log theo đúng Context, tìm exception gốc và khắc phục tại tầng gây lỗi giúp phục hồi nhanh hơn, giảm restart không cần thiết và tránh đưa ứng dụng chưa sẵn sàng vào production traffic.
