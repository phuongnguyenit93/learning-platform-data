# Rà soát bảo mật, hiệu năng và viết runbook vận hành Apache Tomcat

## 1. Mục tiêu của buổi thực hành

Trong module **RUNTIME_SERVLET_CONTAINER_TOMCAT**, người học vận hành Apache Tomcat như servlet container cho ứng dụng web Java: connector, vòng đời servlet, classloader, triển khai WAR, session, JNDI, TLS, logging, giám sát, hiệu năng và xử lý sự cố production. Bài thuộc chương **Thực hành Tomcat** này kết hợp ba hoạt động vận hành thường xuyên: rà soát bảo mật, đánh giá hiệu năng và viết runbook để đội trực có thể xử lý sự cố theo một quy trình nhất quán.

Một hệ thống Tomcat được xem là vận hành tốt khi phiên bản còn được hỗ trợ và được vá; bề mặt tấn công được giới hạn; cấu hình và bí mật được quản lý an toàn; ứng dụng đáp ứng SLO dưới tải dự kiến; log/metric đủ để phát hiện vấn đề; và đội vận hành có thể khôi phục dịch vụ theo các bước đã diễn tập.

Sau bài học, bạn có thể:

- Thực hiện một lượt rà soát cấu hình bảo mật của Tomcat và ứng dụng WAR.
- Kiểm tra TLS, connector, quyền file, Manager, JMX, session cookie và logging.
- Thiết lập baseline hiệu năng và xác định điểm nghẽn bằng số liệu.
- Thiết kế bài kiểm tra tải, tải kéo dài và kiểm tra sau thay đổi.
- Xây dựng runbook cho các tình huống 5xx, hết thread, cạn connection pool, heap pressure và lỗi deploy.
- Ghi nhận kết quả, mức độ rủi ro, người phụ trách, thời hạn xử lý và tiêu chí đóng.

## 2. Chuẩn bị môi trường thực hành

Dùng môi trường lab hoặc staging có cấu hình gần production. Không thực hiện bài kiểm tra tải, restart, thay TLS certificate hoặc thay cấu hình bảo mật trên production khi chưa có change được phê duyệt và cửa sổ thực hiện phù hợp.

| Thành phần | Điều kiện |
| --- | --- |
| Tomcat | Biết rõ phiên bản, CATALINA_HOME, CATALINA_BASE, service/container và cổng đang lắng nghe |
| Java | Biết vendor, phiên bản runtime của PID Tomcat và JVM options đang áp dụng |
| Ứng dụng | WAR/version, context path, endpoint health và một thao tác nghiệp vụ an toàn |
| Hạ tầng | Reverse proxy/load balancer, TLS termination, firewall, DNS và các node |
| Dependency | Database, cache, message broker, dịch vụ ngoài và connection pool |
| Quan sát | Catalina/application/access log, metrics, JMX hoặc APM đã bảo vệ |
| Công cụ | curl, công cụ tải phù hợp, jcmd/JFR khi được phép, quyền đọc cấu hình |
| Vận hành | Người trực, change/incident ID, backup cấu hình và phương án rollback |

Trước khi đo, ghi lại thời gian, node, PID, phiên bản, artifact, số replica, cấu hình tải và trạng thái dependency. Dùng dữ liệu thử không nhạy cảm. Không lưu password, token, session ID hoặc nội dung bí mật vào log, ảnh chụp hay báo cáo.

## 3. Rà soát bảo mật theo từng lớp

### 3.1. Phiên bản, bản vá và bề mặt hỗ trợ

Bắt đầu bằng việc xác minh Tomcat và Java thực sự đang chạy, không chỉ kiểm tra thư mục cài đặt. Ghi version, build, vendor, java.home, CATALINA_HOME, CATALINA_BASE, PID, startup time và node. Đối chiếu với trang security/release notes của Apache và advisory của vendor Java.

Checklist:

- Nhánh Tomcat còn được hỗ trợ và có bản vá bảo mật mới nhất phù hợp.
- Java runtime được vendor hỗ trợ, có update bảo mật cần thiết.
- Native library, JDBC driver, framework, logging và dependency WAR đã được kiểm tra CVE.
- Không có node cũ còn nhận traffic sau rolling deployment.
- Có inventory theo từng instance/container image digest và artifact release ID.
- Các ngoại lệ chưa vá có owner, lý do, biện pháp giảm thiểu và ngày hết hạn.

Không đánh giá trạng thái bảo mật chỉ bằng số phiên bản trong tên thư mục. Một bản cài mới có thể nằm trên đĩa trong khi PID cũ vẫn nạp lớp từ bản trước. Sau khi vá, xác minh process mới và startup log tương ứng.

### 3.2. Tài khoản chạy Tomcat và quyền filesystem

Tomcat nên chạy bằng tài khoản dịch vụ riêng, có quyền tối thiểu cần thiết. Tài khoản đó thường cần đọc binary/config/WAR, ghi log và một số thư mục runtime như work/temp; không cần quyền quản trị hệ điều hành hoặc quyền ghi toàn bộ project/repository.

Rà soát:

- Service account không dùng chung với tài khoản cá nhân hoặc tài khoản quản trị.
- Binary và file cấu hình chỉ được sửa bởi nhóm triển khai/quản trị được phép.
- webapps/appBase không cho người dùng không tin cậy ghi WAR hoặc context descriptor.
- Thư mục log có quyền đọc/ghi phù hợp; log không bị public qua web root.
- work, temp và thư mục upload có quyền và dung lượng được kiểm soát.
- Secret, keystore và file credential chỉ đọc được bởi tài khoản cần dùng.
- Không để file backup, dump heap, thread dump hay file cấu hình nhạy cảm trong đường dẫn public.

Ví dụ kiểm tra trên Linux (điều chỉnh đường dẫn và user theo instance):

~~~bash
ps -eo user,pid,args | grep '[o]rg.apache.catalina.startup.Bootstrap'
namei -l /opt/tomcat-instance/conf/server.xml
namei -l /opt/tomcat-instance/webapps
find /opt/tomcat-instance/conf -maxdepth 2 -type f -printf '%m %u:%g %p\n'
~~~

Lệnh find trên chỉ đọc metadata file. Tránh đưa nội dung file chứa secret vào terminal output hoặc ticket. Trên Windows, kiểm tra service logon account và ACL bằng công cụ quản trị phù hợp; nguyên tắc vẫn là chỉ cấp quyền đọc/ghi cần thiết.

### 3.3. Connector và cổng quản trị

Liệt kê mọi connector, interface bind, port, protocol và đường truy cập. Cổng HTTP nội bộ có thể chỉ được phép nhận traffic từ reverse proxy; cổng HTTPS trực tiếp cần TLS và policy rõ ràng. AJP chỉ bật khi thực sự cần, được giới hạn nguồn và cấu hình secret phù hợp.

Ví dụ connector HTTP nội bộ trong server.xml:

~~~xml
<Connector
    address="127.0.0.1"
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    connectionTimeout="20000"
    maxParameterCount="1000" />
~~~

Đây là ví dụ cho kiến trúc reverse proxy cùng máy. Nếu proxy ở máy khác hoặc load balancer truy cập qua mạng riêng, bind 127.0.0.1 sẽ không phù hợp; hãy bind vào interface private cần thiết và dùng firewall/security group giới hạn nguồn. Không mở 0.0.0.0 mặc định chỉ để tiện kiểm tra.

Rà soát các cổng:

- HTTP/HTTPS: chỉ mở cổng và interface phục vụ kiến trúc đã chọn.
- AJP: tắt nếu không dùng; nếu dùng, giới hạn interface và client, dùng secret theo yêu cầu phiên bản.
- Shutdown port: không để lộ ra mạng không tin cậy; có thể vô hiệu hóa nếu quy trình vận hành không cần cổng này.
- Manager/Host Manager: không công khai; chỉ cho phép từ mạng quản trị và tài khoản có quyền tối thiểu.
- JMX: chỉ mở trong mạng quản trị được bảo vệ, xác thực và mã hóa theo thiết kế.
- Debug/remote management port: chỉ bật tạm thời trong phạm vi được phê duyệt và tắt sau khi điều tra.

Trong cấu hình Tomcat, shutdown port có thể bị vô hiệu hóa bằng giá trị -1 nếu mô hình vận hành không cần cơ chế shutdown qua port:

~~~xml
<Server port="-1" shutdown="SHUTDOWN">
    <!-- Các thành phần cấu hình khác của instance -->
</Server>
~~~

Đảm bảo vẫn có quy trình dừng service an toàn qua systemd, Windows service wrapper hoặc orchestrator. Không sửa port trong production khi chưa kiểm tra công cụ quản lý service có phụ thuộc vào nó hay không.

### 3.4. TLS và reverse proxy

Xác định TLS kết thúc ở đâu:

1. Tomcat trực tiếp nhận HTTPS.
2. Reverse proxy kết thúc TLS rồi chuyển HTTP nội bộ.
3. Proxy kết thúc TLS rồi dùng HTTPS tới Tomcat (TLS re-encryption).

Mỗi mô hình cần kiểm tra certificate chain, hostname/SAN, ngày hết hạn, protocol/cipher được phép, truststore nếu có và cách ứng dụng nhận biết scheme/host gốc. Không cấu hình hai lớp TLS tùy tiện mà chưa xác định trách nhiệm của từng hop.

Ví dụ connector HTTPS với PKCS12 trên Tomcat:

~~~xml
<Connector
    port="8443"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    SSLEnabled="true">
    <SSLHostConfig>
        <Certificate
            certificateKeystoreFile="/etc/tomcat/keystore/app.p12"
            certificateKeystoreType="PKCS12"
            certificateKeystorePassword="REPLACE_WITH_SECRET_SOURCE" />
    </SSLHostConfig>
</Connector>
~~~

REPLACE_WITH_SECRET_SOURCE chỉ là placeholder trong ví dụ, không phải giá trị hợp lệ để triển khai. Cấp password bằng cơ chế secret/config được bảo vệ theo phiên bản Tomcat và chuẩn của tổ chức; không commit password vào Git, không để trong ticket hoặc shell history. Keystore cần quyền đọc giới hạn và quy trình xoay vòng/thu hồi certificate.

Nếu TLS kết thúc ở proxy, kiểm tra forwarded headers và cách ứng dụng xây URL redirect/cookie. Chỉ tin X-Forwarded-* từ proxy được tin cậy; không để client Internet tự gửi header giả rồi làm ứng dụng hiểu sai scheme, host hoặc IP nguồn. Với Tomcat, cấu hình RemoteIpValve/cơ chế tương đương cần xác định proxy nội bộ tin cậy và dải địa chỉ rõ ràng.

Checklist TLS:

- Certificate còn hạn, đúng hostname, chain đầy đủ và private key được bảo vệ.
- Chỉ bật TLS protocol/cipher phù hợp với chính sách hiện hành và client cần hỗ trợ.
- HTTP được redirect hoặc từ chối theo thiết kế; không gửi credential qua plaintext.
- HSTS được thiết lập ở đúng lớp và chỉ khi toàn bộ domain/subdomain đáp ứng yêu cầu.
- Cookie phiên có Secure, HttpOnly, SameSite phù hợp.
- Reverse proxy chỉ chuyển forwarded headers từ nguồn tin cậy.
- Có cảnh báo certificate sắp hết hạn và bài test gia hạn/rotation.

### 3.5. Ứng dụng, session và dữ liệu nhạy cảm

Rà soát các điểm giao giữa Tomcat và WAR:

- Loại bỏ ứng dụng mẫu, demo, docs, examples hoặc manager không cần thiết khỏi môi trường production.
- Chỉ triển khai artifact đã được build và xác minh; giới hạn quyền ghi vào appBase.
- Kiểm tra authentication/authorization cho endpoint quản trị và actuator/health.
- Cookie session dùng thuộc tính an toàn; không truyền session ID trong URL.
- Đổi session ID sau khi xác thực nếu framework/chính sách yêu cầu chống session fixation.
- Logout và timeout phải vô hiệu hóa quyền theo hợp đồng.
- Không ghi password, access token, cookie, session ID, authorization header hoặc dữ liệu cá nhân không cần thiết vào log.
- Upload được giới hạn kích thước, loại file, vị trí lưu và quyền truy cập.
- JNDI/DataSource và secret được cấp qua cơ chế quản lý phù hợp; không để credential trong source hoặc WAR.
- Lỗi ứng dụng không trả stack trace, đường dẫn nội bộ hay cấu hình nhạy cảm cho người dùng.

Đặc biệt kiểm tra CATALINA_BASE/conf/Catalina/localhost, context descriptor và các resource JNDI: đây là những vị trí có thể chứa đường dẫn hoặc thông tin kết nối quan trọng. Rà soát quyền đọc và cách backup chúng.

### 3.6. Logging, audit và quyền truy cập quan sát

Log cần đủ để điều tra nhưng không được trở thành nguồn rò rỉ bí mật. Kiểm tra:

- Catalina log và application log có rotation/retention rõ ràng.
- Access log có request method, path đã làm sạch, status, duration, client/proxy identity cần thiết và correlation ID.
- Không ghi query string chứa token, cookie hoặc nội dung request nhạy cảm.
- Log directory không phục vụ trực tiếp qua web server.
- Đồng hồ các node đồng bộ; timestamp có timezone rõ ràng (ưu tiên UTC trong hệ thống tập trung).
- Log được chuyển đến nơi lưu trữ có kiểm soát quyền, integrity và retention.
- Thay đổi cấu hình/đăng nhập quản trị có audit trail theo yêu cầu.
- Alert có ngưỡng và owner; tránh gửi dữ liệu nhạy cảm vào nội dung cảnh báo.

Nếu log format ghi request line/query string nguyên vẹn, kiểm tra ứng dụng có thể đặt token/PII trên URL hay không. Cần ưu tiên loại bỏ dữ liệu nhạy cảm ngay từ thiết kế request; filter log không phải biện pháp duy nhất.

## 4. Thực hành rà soát cấu hình và ghi nhận phát hiện

### 4.1. Thu thập trạng thái hệ thống

Trên Linux, các lệnh sau giúp xác định service, listener và tiến trình. Chạy với quyền đọc cần thiết, không cần quyền root nếu user hiện tại đã đủ:

~~~bash
systemctl status tomcat --no-pager
systemctl show tomcat -p MainPID -p ExecStart
ss -ltnp
ps -eo pid,etime,args | grep '[o]rg.apache.catalina.startup.Bootstrap'
~~~

Tên service tomcat và cổng mặc định chỉ là ví dụ. Nếu có nhiều instance, xác định PID Java thực sự, CATALINA_BASE, connector và port tương ứng. Với container, lấy image digest, container ID, pod UID, node và PID trong đúng container.

Kiểm tra endpoint nội bộ bằng request không chứa credential:

~~~bash
curl -sS --connect-timeout 3 --max-time 10 \
  -D - -o /dev/null \
  http://127.0.0.1:8080/app/health
~~~

Đổi context path và endpoint theo ứng dụng. Không bật chế độ bỏ qua TLS verification khi kiểm tra HTTPS; nếu certificate sai, ghi nhận lỗi chứng thư và điều tra chain/hostname/trust.

### 4.2. Tạo sổ phát hiện bảo mật

Một phát hiện nên có cấu trúc:

| Trường | Nội dung |
| --- | --- |
| Finding ID | SEC-TOMCAT-001 |
| Asset | Node, service, instance, Tomcat/Java version |
| Evidence | File/setting/port/response và timestamp |
| Risk | Critical/High/Medium/Low theo chính sách |
| Impact | Điều gì có thể xảy ra và phạm vi dữ liệu/dịch vụ |
| Recommendation | Thay đổi cụ thể, có thể kiểm chứng |
| Owner | Team hoặc cá nhân phụ trách |
| Due date | Thời hạn xử lý |
| Exception | Người chấp nhận rủi ro và hạn hết hiệu lực |
| Retest | Kết quả kiểm tra sau khắc phục |

Ví dụ phát hiện: Manager đang được truy cập từ mạng không cần thiết. Bằng chứng là route/firewall rule và cấu hình access restriction; rủi ro phụ thuộc quyền Manager, khả năng xác thực và đường phơi nhiễm. Khắc phục bằng giới hạn nguồn, bỏ role không cần thiết, bật authentication phù hợp và xác minh từ cả mạng quản trị lẫn mạng người dùng. Không chỉ ghi “đã đóng port” nếu vẫn còn đường truy cập qua proxy hoặc interface khác.

### 4.3. Phân loại phát hiện theo mức độ

- **Critical:** đường truy cập có thể dẫn tới chiếm quyền hệ thống hoặc rò rỉ dữ liệu lớn; xử lý theo incident/khẩn cấp.
- **High:** cấu hình hoặc lỗ hổng có khả năng ảnh hưởng đáng kể tới tính bí mật, toàn vẹn hoặc sẵn sàng.
- **Medium:** có điều kiện khai thác hạn chế hoặc cần kết hợp với lỗi khác.
- **Low:** hardening/cải tiến giảm rủi ro, không tạo nguy cơ trực tiếp trong bối cảnh đã đánh giá.

Mức độ phải dựa trên bằng chứng, exposure, exploitability và tác động nghiệp vụ; không chỉ gán theo cảm tính. Ghi rõ phát hiện nào là lỗi cấu hình, lỗi phần mềm hay thiếu bằng chứng.

## 5. Đo hiệu năng: xây baseline trước khi tuning

### 5.1. Chọn chỉ số phù hợp

Đừng tối ưu dựa vào một con số CPU hoặc số request/giây. Baseline nên bao gồm:

| Nhóm | Chỉ số cần theo dõi | Câu hỏi cần trả lời |
| --- | --- | --- |
| HTTP | Throughput, p50/p95/p99 latency, status 4xx/5xx | Người dùng có nhận phản hồi nhanh và ổn định không? |
| Connector | Current threads, busy threads, max threads, connections, accept queue | Có bị nghẽn worker hoặc hàng đợi kết nối không? |
| JVM | Heap used/committed/max, allocation rate, GC pause/frequency, thread count | Có áp lực bộ nhớ, GC hoặc thread bất thường không? |
| CPU | Process CPU, host/container CPU throttling | Java đang tính toán, spin hoặc bị giới hạn CPU? |
| I/O | Disk latency, log throughput, file descriptors, network | Có nghẽn log, filesystem hoặc network? |
| Database | Active/idle pool, waiters, borrow time, query latency | Thread Tomcat có chờ connection/query không? |
| Session | Active sessions, create/expire rate, session size | Session tăng bất thường hoặc tiêu thụ heap quá nhiều? |
| Dependency | Cache, broker, downstream latency/error | Độ trễ có đến từ hệ thống ngoài? |

Đo p95/p99 theo endpoint và phân đoạn thời gian; trung bình có thể che các request chậm. Đối chiếu số liệu từ APM với access log, JMX và metric của database/proxy. Dùng cùng time window và timezone để tránh ghép nhầm sự kiện.

### 5.2. Định nghĩa SLO và workload

Trước bài load test, định nghĩa:

- Endpoint và luồng nghiệp vụ nằm trong phạm vi.
- Tỷ lệ request theo từng endpoint, method và payload size.
- Số người dùng đồng thời hoặc arrival rate dự kiến.
- Mục tiêu latency p95/p99, error rate và throughput.
- Tỷ lệ cache hit/miss, session behavior và trạng thái dependency.
- Thời gian warm-up, thời gian giữ tải và khoảng nghỉ.
- Điều kiện dừng khi error rate, latency, CPU, heap hoặc downstream vượt ngưỡng an toàn.

Ví dụ mục tiêu nội bộ: p95 dưới 300 ms, tỷ lệ 5xx dưới 0,1% ở tải 200 request/giây. Đây chỉ là ví dụ; SLO thật phải dựa vào yêu cầu nghiệp vụ, kiến trúc và baseline đo được. Không dùng một ngưỡng chung cho mọi ứng dụng.

### 5.3. Thiết kế bài kiểm tra tải

Một chuỗi test hữu ích:

1. **Smoke:** tải rất nhỏ, xác minh endpoint và dữ liệu test đúng.
2. **Baseline:** tải thấp/ổn định để đo độ trễ và tài nguyên bình thường.
3. **Load:** tăng dần tới mức tải mục tiêu và giữ đủ lâu để quan sát.
4. **Stress:** tăng vượt tải mục tiêu có kiểm soát để xác định giới hạn; chỉ chạy trong môi trường cho phép.
5. **Spike:** tăng tải nhanh để quan sát queue, thread và autoscaling nếu có.
6. **Soak:** giữ tải dài để phát hiện leak, session tăng, connection không được trả và log/disk tăng.
7. **Recovery:** giảm tải, xác minh hệ thống trở về baseline.

Không chạy stress test từ một máy phát tải có thể trở thành bottleneck. Tách máy load generator, đồng bộ clock, ghi cấu hình test và seed dữ liệu. Tránh gửi cùng một tài khoản/session từ nhiều virtual user nếu mục tiêu là mô phỏng nhiều người dùng độc lập.

### 5.4. Kiểm tra trước và sau mỗi thay đổi

Mỗi lần tuning phải thay đổi một nhóm tham số có lý do, lưu cấu hình cũ, ghi giả thuyết và chạy lại cùng workload. So sánh throughput, p95/p99, error rate, timeout, CPU/heap/GC/thread/connection pool, tài nguyên host/container, downstream và độ ổn định trong soak test. Nếu một chỉ số cải thiện nhưng lỗi hoặc latency tail xấu đi, không xem đó là thành công. Giữ lại kết quả trước/sau và rollback khi tiêu chí nghiệm thu không đạt.

## 6. Tuning connector, thread pool và connection pool

### 6.1. Connector không phải nút vặn hiệu năng duy nhất

Tomcat NIO connector xử lý I/O không đồng nghĩa mỗi request không dùng worker thread. Khi ứng dụng xử lý request, thread có thể chờ database, cache, lock hoặc dịch vụ ngoài. Nếu tăng maxThreads trong khi database pool chỉ có ít connection, số thread chờ có thể tăng và làm latency xấu hơn.

| Thuộc tính | Vai trò | Cách ra quyết định |
| --- | --- | --- |
| maxThreads | Giới hạn worker thread của connector/executor | Dựa vào concurrency, CPU, thời gian chờ I/O và pool phía sau. |
| minSpareThreads | Số thread nhàn rỗi tối thiểu | Cân bằng warm capacity và tài nguyên. |
| maxConnections | Số kết nối đồng thời connector có thể quản lý | Xem tải kết nối, memory và khả năng của proxy/client. |
| acceptCount | Hàng đợi kết nối khi đạt giới hạn xử lý | Chọn theo backlog, timeout và khả năng từ chối sớm. |
| connectionTimeout | Thời gian chờ một số giai đoạn đọc request | Cân bằng client chậm và tài nguyên bị giữ. |
| maxParameterCount | Giới hạn số request parameters được parse | Chọn theo ứng dụng và chính sách chống lạm dụng. |

Không sao chép giá trị tuning từ blog hoặc server khác. Kiểm tra mặc định của đúng Tomcat version, connector và executor đang dùng. Các thuộc tính có thể thay đổi theo phiên bản và loại connector; xác minh trong tài liệu cấu hình chính thức.

Ví dụ cấu hình chỉ để minh họa cách đặt giới hạn:

~~~xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    maxThreads="200"
    maxConnections="8192"
    acceptCount="100"
    connectionTimeout="20000"
    maxParameterCount="1000" />
~~~

Các con số trên **không phải baseline khuyến nghị**. Trước khi dùng, xác định giới hạn file descriptor, memory, proxy, database pool và workload. Với executor dùng chung, cần xem cấu hình executor thực sự vì giới hạn thread có thể không nằm trên từng connector.

### 6.2. Đồng bộ giới hạn giữa các tầng

Giả sử một request cần một connection database trong phần lớn thời gian xử lý. Nếu connector cho phép 200 worker bận nhưng pool chỉ có 20 connection, tối đa khoảng 20 request có thể sử dụng database cùng lúc; các request còn lại có thể chờ pool. Tăng connector thread lên 500 không tự tăng throughput database, mà có thể làm queue và memory tăng.

Thiết kế phải xét tổng thể:

- Reverse proxy connection/request limit và timeout.
- Tomcat connector/executor threads và connection.
- Database pool max size, wait timeout và database capacity.
- Downstream rate limit và timeout.
- CPU quota, memory limit và số replica.

Tránh cấu hình mọi tầng có timeout giống hệt nhau. Timeout nên tạo được thứ tự hợp lý: client/proxy có thể kết thúc request khi backend đã quá hạn xử lý; ứng dụng phải có timeout cho dependency để không giữ worker vô thời hạn. Ghi rõ timeout end-to-end của từng luồng.

### 6.3. JVM heap, garbage collection và native memory

Đặt Xms/Xmx theo giới hạn container/host và số liệu heap thực tế. Không đặt Xmx bằng toàn bộ memory limit: JVM còn cần metaspace, code cache, thread stacks, direct buffers, TLS/native library và memory cho hệ điều hành.

Java 17/21 thường dùng G1 làm collector mặc định trên cấu hình server phổ biến, nhưng hãy xác minh runtime và mục tiêu latency. Không đổi collector hoặc ép nhiều GC flags trước khi có bằng chứng. Theo dõi:

- Heap sau GC và xu hướng occupancy.
- Allocation rate, GC frequency và pause duration.
- Metaspace/class count, classloader leak sau redeploy.
- Thread count và stack memory.
- Direct buffer/native memory nếu connector hoặc thư viện dùng nhiều.
- Container memory/CPU throttling và OOM kill.

Nếu heap tăng sau mỗi lần redeploy, kiểm tra thread, static reference, JDBC driver, ThreadLocal, timer, executor và classloader leak. Restart có thể tạm xóa triệu chứng nhưng không chứng minh nguyên nhân đã được xử lý.

## 7. Quan sát Tomcat bằng JMX, log và thread dump

### 7.1. JMX cần được bảo vệ

JMX có thể cung cấp dữ liệu connector, request processor, thread pool, session manager và JVM. Chỉ bật remote JMX trong mạng quản trị, có xác thực, TLS và firewall; không mở cổng JMX trực tiếp ra Internet. Dùng quyền đọc tối thiểu cho dashboard/monitoring và tách credential khỏi file cấu hình công khai.

Một số MBean có tên gần dạng:

- Catalina:type=ThreadPool,name="http-nio-8080"
- Catalina:type=GlobalRequestProcessor,name="http-nio-8080"
- Catalina:type=Manager,context=/app,host=localhost

Tên ObjectName và thuộc tính cụ thể thay đổi theo connector, context, Tomcat version và cấu hình. Xác minh trong JConsole/JMX client đã bảo vệ. Các giá trị thường hữu ích gồm currentThreadsBusy, currentThreadCount, maxThreads, connectionCount, requestCount, errorCount, processingTime, bytesReceived, bytesSent và activeSessions nếu MBean cung cấp.

### 7.2. Đọc access log và application log cùng thời điểm

Access log cho biết request đã tới connector và status/duration; application log giải thích logic và dependency. Kết hợp correlation ID để nối hai nguồn. Kiểm tra:

- 5xx tăng ở endpoint nào?
- Thời gian xử lý tăng trước hay sau khi database latency tăng?
- Request có bị proxy retry, redirect hoặc timeout không?
- Một node có lỗi riêng so với các node còn lại không?
- Có exception hoặc thread pool warning trùng thời điểm không?

Không dùng một dòng access log đơn lẻ để kết luận request đã xử lý thành công về nghiệp vụ; status 200 có thể là trang fallback hoặc nội dung lỗi được trả sai mã.

### 7.3. Thu thread dump khi có dấu hiệu nghẽn

Nếu request bị treo và thread pool bận cao, lấy thread dump để xem worker đang chạy hoặc chờ ở đâu. Ví dụ với JDK tools:

~~~bash
jcmd <PID_TOMCAT> Thread.print
~~~

Có thể thu nhiều dump cách nhau vài giây để so sánh thread có tiến triển hay đứng ở cùng stack. Bảo vệ dump vì nó có thể chứa URL, tên class, dữ liệu hoặc chi tiết nội bộ. Không đưa nguyên văn dump lên hệ thống công khai.

Nếu CPU cao, kết hợp process CPU, thread dump và profiling/JFR để xác định thread tiêu thụ CPU. Thread dump chỉ là snapshot, không tự chỉ ra chính xác nguyên nhân CPU.

### 7.4. Dùng Java Flight Recorder có kiểm soát

JFR có thể giúp quan sát allocation, lock contention, GC, thread scheduling và I/O. Với runtime hỗ trợ, ví dụ bắt đầu recording trong thời gian ngắn:

~~~bash
jcmd <PID_TOMCAT> JFR.start name=tomcat-diagnostic settings=profile duration=5m filename=/secure-diagnostics/tomcat.jfr
~~~

Kiểm tra cú pháp và quyền của JDK/runtime cụ thể trước khi chạy. JFR có thể chứa thông tin nhạy cảm về ứng dụng; lưu file ở nơi giới hạn truy cập và xóa theo retention. Không bật recording profile nặng kéo dài trên production nếu chưa đánh giá overhead.

## 8. Runbook là gì và cần có cấu trúc nào?

Runbook là hướng dẫn thao tác có thể thực hiện trong một tình huống cụ thể. Nó cần trả lời nhanh: **khi nào dùng, mức độ ảnh hưởng, ai chịu trách nhiệm, kiểm tra gì, hành động nào được phép, khi nào cần escalation và bằng chứng nào để đóng sự cố**.

Một runbook tốt có:

1. **Tên và phạm vi:** service, môi trường, node/cluster, phiên bản Tomcat.
2. **Triệu chứng kích hoạt:** alert, status code, latency, log pattern.
3. **Mức độ/ảnh hưởng:** tiêu chí phân loại incident và tác động người dùng.
4. **Điều kiện truy cập:** tài khoản, quyền, dashboard, log, command.
5. **Triage an toàn:** bước đọc trạng thái không làm thay đổi hệ thống.
6. **Chẩn đoán:** giả thuyết và phép kiểm tra để phân biệt nguyên nhân.
7. **Mitigation:** hành động giảm tác động, người phê duyệt và rủi ro.
8. **Recovery:** bước khôi phục, xác minh chức năng và mở traffic.
9. **Rollback/escalation:** điều kiện dừng, đội cần gọi và thông tin bàn giao.
10. **Evidence/closure:** timestamp, request ID, metric, log, kết quả và follow-up.

Runbook phải được version control, review sau thay đổi kiến trúc và diễn tập định kỳ. Mỗi command cần có mục đích, quyền yêu cầu, output mong đợi và tác động. Tránh lệnh xóa log, xóa session, kill process hoặc thay config mà không có bước phê duyệt/rollback.

## 9. Runbook mẫu: ứng dụng trả HTTP 5xx hoặc latency tăng

### 9.1. Kích hoạt và đánh giá ảnh hưởng

Kích hoạt khi một trong các điều kiện xảy ra:

- Tỷ lệ HTTP 5xx vượt SLO trong một khoảng thời gian đã định.
- p95/p99 latency vượt ngưỡng liên tục.
- Load balancer đánh dấu node unhealthy hoặc không còn đủ replica.
- Alert cho thấy connector thread pool, database pool hoặc dependency bị nghẽn.
- Người dùng báo lỗi có thể tái hiện và có request ID.

Ghi incident ID, thời điểm UTC, endpoint, node, phiên bản release, tỷ lệ người dùng bị ảnh hưởng và lần thay đổi gần nhất. Phân loại severity theo chính sách tổ chức. Nếu nghi có compromise hoặc rò rỉ dữ liệu, kích hoạt quy trình security incident song song.

### 9.2. Triage không làm thay đổi hệ thống

Thực hiện theo thứ tự:

~~~bash
# 1. Xem trạng thái service.
systemctl status tomcat --no-pager

# 2. Xác định PID/command line.
systemctl show tomcat -p MainPID -p ExecStart
ps -eo pid,etime,args | grep '[o]rg.apache.catalina.startup.Bootstrap'

# 3. Xác định listener.
ss -ltnp

# 4. Kiểm tra endpoint nội bộ, dùng URL an toàn của ứng dụng.
curl -sS --connect-timeout 3 --max-time 10 \
  -o /dev/null -w 'HTTP=%{http_code} time=%{time_total}\n' \
  http://127.0.0.1:8080/app/health
~~~

Tên service, port và endpoint chỉ là ví dụ. Đối chiếu từng node và so sánh direct request với public route. Đọc Catalina log, application log, access log và proxy log cùng time window. Không restart ngay nếu chưa lưu được bằng chứng ban đầu, trừ khi quy trình incident yêu cầu khôi phục khẩn cấp.

### 9.3. Phân nhánh chẩn đoán

| Dấu hiệu | Hướng kiểm tra |
| --- | --- |
| Service stopped/restarting | Exit code, startup log, OOM, config parse, port conflict |
| Connector không LISTEN | Bind address, port, firewall, connector config, process |
| 404 chỉ ở một context | Context deploy/start, context path, servlet mapping, Host |
| 502/503 từ proxy | Upstream address/health, timeout, route, node draining |
| 500 trong ứng dụng | Exception, datasource, JNDI, dependency, request ID |
| Busy threads cao | Thread dump, downstream wait, lock contention, long request |
| Database pool hết connection | Active/idle/waiters, leak, query latency, transaction |
| Heap/GC bất thường | Heap after GC, allocation, JFR, session/classloader retention |
| CPU cao | Per-process/thread CPU, hot loop, serialization, compression, GC |
| Disk/log tăng nhanh | Log rotation, error loop, dump, temporary/upload files |

Chỉ chuyển sang nhánh phù hợp khi có số liệu. Ví dụ currentThreadsBusy cao không đủ kết luận connector có lỗi; worker có thể đang chờ database hoặc dịch vụ ngoài.

### 9.4. Mitigation và recovery

Tùy nguyên nhân đã xác minh, hành động có thể gồm:

- Drain một node lỗi khỏi load balancer và giữ các node khỏe phục vụ.
- Giới hạn tải hoặc tắt tạm một chức năng gây quá tải theo feature flag.
- Khôi phục dependency/database theo runbook của thành phần đó.
- Rollback artifact ứng dụng nếu lỗi xuất hiện sau release và bản trước tương thích runtime hiện tại.
- Restart có kiểm soát khi đã xác định restart là biện pháp khôi phục phù hợp, đồng thời lưu log/dump trước đó.
- Tăng capacity chỉ khi đã xác định bottleneck và xác nhận giới hạn downstream; tránh tăng thread/heap tùy tiện.

Sau mitigation, xác minh health endpoint, một luồng nghiệp vụ đại diện, authentication/session, error rate, latency và metric dependency. Chỉ đưa node trở lại traffic khi đạt điều kiện health đã định. Theo dõi thêm một khoảng thời gian đủ dài để xác nhận lỗi không quay lại.

### 9.5. Điều kiện escalation

Chuyển tới nhóm chuyên trách khi:

- Có dấu hiệu truy cập trái phép, credential leak hoặc khai thác lỗ hổng.
- Nhiều node cùng lỗi và chưa xác định được phạm vi.
- Cần thay đổi schema/database hoặc thao tác không đảo ngược.
- JVM crash, native memory corruption hoặc lỗi trong thư viện nền tảng.
- Không có rollback an toàn hoặc cần chấp nhận downtime.
- Mitigation làm giảm tải nhưng nguyên nhân chưa rõ.

Bàn giao gồm incident ID, timeline, node/PID, release ID, URL/status, request ID, log đã che dữ liệu nhạy cảm, metric và thao tác đã thực hiện. Không gửi session cookie, token hoặc credential trong kênh escalation.

## 10. Runbook mẫu: triển khai bản vá Tomcat

### Trước khi triển khai

- Xác định advisory/change ID, phiên bản có fix và lý do vá.
- Đối chiếu Java/Servlet/framework compatibility.
- Xác minh signature/checksum, image digest và artifact.
- Lưu cấu hình hiện tại, artifact trước, manifest và rollback steps.
- Chạy staging smoke/regression, TLS, JNDI, session và load test phù hợp.
- Xác định node canary, drain procedure, health criteria và người quyết định dừng rollout.

### Trong triển khai

1. Drain node khỏi traffic và chờ request đang chạy hoàn tất theo policy.
2. Cập nhật binary/image theo release đã xác minh.
3. Khởi động bằng service/orchestrator chuẩn.
4. Xác minh PID mới, Tomcat/Java startup version và CATALINA_BASE.
5. Kiểm tra context deploy, log, TLS và health/readiness.
6. Chạy smoke test trực tiếp vào node.
7. Mở lại traffic canary và theo dõi error/latency/GC/threads.
8. Tiếp tục node kế tiếp khi tiêu chí đạt; dừng rollout khi có regression.

### Sau triển khai

- Xác minh tất cả node/replica đã ở phiên bản mục tiêu.
- Kiểm tra node cũ không còn nhận traffic hoặc tồn tại ngoài inventory.
- Lưu checksum/image digest, PID/start time, runtime version, log startup và test report.
- Cập nhật SBOM/CVE status, inventory, change record và lịch vá tiếp theo.
- Đóng change sau thời gian theo dõi đã quy định; ghi rõ ngoại lệ còn mở.

## 11. Mẫu runbook có thể tái sử dụng

Có thể dùng mẫu sau cho từng service. Thay giá trị mẫu bằng thông tin thực của môi trường; không lưu secret trong runbook.

~~~text
RUNBOOK_ID: RB-TOMCAT-APP-001
SERVICE: <service-name>
ENVIRONMENT: <staging-or-production>
OWNER: <team-and-oncall>
TOMCAT_VERSION: <supported-version>
JAVA_RUNTIME: <vendor-and-version>
CATALINA_BASE: <instance-path>
CONTEXT_PATH: <application-context>
LOAD_BALANCER: <pool-or-target-group>
HEALTH_ENDPOINT: <safe-health-url>

TRIGGER:
- <alert-name-and-threshold>
- <user-visible-symptom>

IMPACT:
- <affected-users-and-functions>
- <severity-criteria>

ACCESS:
- <approved-dashboard>
- <log-location>
- <read-only-command-access>

TRIAGE:
1. <record-incident-id-and-UTC-time>
2. <check-node-and-process>
3. <check-direct-health-and-public-route>
4. <inspect-logs-and-metrics>

DIAGNOSIS:
- <branch-condition>
- <evidence-to-collect>

MITIGATION:
- <approved-action>
- <owner-or-approval>
- <risk-and-stop-condition>

RECOVERY:
1. <restore-service>
2. <verify-business-flow>
3. <verify-SLO-and-all-nodes>

ROLLBACK:
- <artifact-or-image>
- <configuration-snapshot>
- <rollback-procedure>
- <rollback-stop-condition>

ESCALATION:
- <security/platform/database/vendor-contact>

EVIDENCE:
- <incident-and-change-id>
- <node-PID-runtime-version>
- <request-ID-log-metric>
- <actions-and-timestamps-UTC>
- <closure-and-follow-up-owner>
~~~

Runbook cần ghi command cụ thể đã được thử ở môi trường tương ứng, không để nguyên placeholder khi công bố cho đội trực. Nếu lệnh cần quyền root/admin, ghi rõ vai trò và quy trình phê duyệt; không chia sẻ credential.

## 12. Thực hành tổng hợp trong staging

Bài lab gồm ba phần, dùng cùng một ứng dụng mẫu để kết nối security, performance và incident response.

### Phần A — Security review

1. Ghi Tomcat/Java version từ PID và startup log.
2. Liệt kê connector, interface, port, AJP, shutdown port, Manager và JMX.
3. Kiểm tra service account, quyền conf, webapps, logs, work, temp.
4. Kiểm tra TLS certificate, protocol, forwarded headers và cookie flags.
5. Kiểm tra ứng dụng mẫu, endpoint quản trị, JNDI và log redaction.
6. Tạo ít nhất ba finding có severity, evidence, owner, due date và retest criteria.

### Phần B — Performance baseline

1. Chọn ba endpoint: health, đọc dữ liệu và một thao tác ghi an toàn.
2. Xác định workload, concurrency/arrival rate và SLO.
3. Chạy smoke, baseline, load và soak trong môi trường cho phép.
4. Thu throughput, p95/p99, error rate, busy threads, heap/GC, pool và downstream latency.
5. Xác định bottleneck bằng ít nhất hai nguồn số liệu.
6. Thay một tham số có giả thuyết, chạy lại cùng workload và so sánh trước/sau.
7. Rollback tuning nếu không đạt tiêu chí hoặc làm xấu một chỉ số quan trọng.

### Phần C — Viết và diễn tập runbook

1. Chọn tình huống 5xx hoặc thread pool bận cao.
2. Viết trigger, impact, triage, diagnosis, mitigation, recovery và escalation.
3. Thử runbook trên staging cùng người trực khác.
4. Đo thời gian từ alert đến xác định nguyên nhân và khôi phục.
5. Ghi bước thiếu, lệnh không đúng môi trường, quyền chưa có và thông tin khó tìm.
6. Cập nhật runbook, version và ngày diễn tập tiếp theo.

## 13. Tiêu chí nghiệm thu

| Mã | Hạng mục | Điều kiện đạt |
| --- | --- | --- |
| S01 | Phiên bản và patch | Xác minh đúng Tomcat/Java đang chạy trên từng node; không còn instance ngoài inventory |
| S02 | Quyền và bề mặt tấn công | Service account tối thiểu; connector/port/Manager/JMX giới hạn đúng |
| S03 | TLS/session | Certificate, proxy trust, cookie flags và session behavior đạt policy |
| S04 | Logging | Có rotation/retention, timestamp/correlation ID; không lộ secret |
| P01 | Baseline | Có workload, SLO, throughput, p95/p99, error rate và tài nguyên |
| P02 | Bottleneck | Có bằng chứng từ metric/log/thread dump hoặc profiler |
| P03 | Tuning | Có giả thuyết, thay đổi có kiểm soát và so sánh trước/sau |
| R01 | Runbook | Có trigger, triage, diagnosis, mitigation, recovery, rollback, escalation |
| R02 | Diễn tập | Người khác thực hiện được; kết quả và điểm cần sửa được ghi nhận |
| R03 | Audit | Có owner, timestamp, change/incident ID và evidence truy xuất được |

Bài thực hành chỉ đạt khi cả ba phần được hoàn thành. Một checklist được đánh dấu mà không có bằng chứng hoặc một runbook chưa từng được diễn tập chưa đủ để kết luận hệ thống sẵn sàng vận hành.

## 14. Bài tập vận dụng

### Bài tập 1 — Tìm điểm yếu trong cấu hình

Một Tomcat production có Manager truy cập được từ mạng người dùng, JMX mở trên interface public, webapps cho tài khoản triển khai chung ghi, access log lưu query string và certificate còn 10 ngày sẽ hết hạn. Hãy lập finding theo mức ưu tiên, đề xuất cách giới hạn truy cập và cách kiểm tra sau sửa. Giải thích vì sao chỉ đổi password Manager chưa giải quyết toàn bộ bề mặt tấn công.

### Bài tập 2 — Phân tích nghẽn hiệu năng

Dưới tải mục tiêu, p95 tăng từ 180 ms lên 1,8 giây; currentThreadsBusy gần maxThreads, database pool waiters tăng và CPU Tomcat chỉ ở mức trung bình. Hãy nêu giả thuyết, số liệu cần lấy, cách dùng thread dump để xác định worker đang chờ gì và cách phối hợp với nhóm database. Giải thích vì sao tăng maxThreads có thể làm tình trạng tệ hơn.

### Bài tập 3 — Diễn tập runbook

Một node trả 503 sau deploy, hai node khác vẫn khỏe. Hãy thực hiện runbook trên staging: drain node, thu PID/version/log, kiểm tra context/dependency, quyết định rollback hay sửa, smoke test trực tiếp và mở lại traffic. Ghi timeline, người thực hiện, request ID và điều kiện đóng incident.

**Tiêu chí hoàn thành:** người học tạo được báo cáo security review có bằng chứng, baseline hiệu năng có thể lặp lại, xác định được ít nhất một bottleneck bằng số liệu và viết được runbook mà một người trực khác có thể dùng để chẩn đoán, khôi phục và bàn giao sự cố an toàn.

## 15. Tài liệu tham khảo chính thức

1. [Apache Tomcat Security](https://tomcat.apache.org/security.html) — advisory và phiên bản chứa bản sửa.
2. [Apache Tomcat Configuration Reference](https://tomcat.apache.org/tomcat-10.1-doc/config/) — connector, Host, Context và các thành phần cấu hình; chọn đúng nhánh Tomcat đang dùng.
3. [Apache Tomcat Security Considerations](https://tomcat.apache.org/tomcat-10.1-doc/security-howto.html) — hardening, Manager, quyền truy cập và cấu hình an toàn.
4. [Apache Tomcat Monitoring and Management](https://tomcat.apache.org/tomcat-10.1-doc/monitoring.html) — JMX và giám sát.
5. [Apache Tomcat Logging](https://tomcat.apache.org/tomcat-10.1-doc/logging.html) — JULI và cấu hình logging.
6. [Java Flight Recorder documentation](https://docs.oracle.com/en/java/javase/17/jfapi/) — thu thập dữ liệu chẩn đoán JVM.
7. [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) — dữ liệu cần ghi và dữ liệu cần loại bỏ khỏi log.
8. [OWASP Transport Layer Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transport_Layer_Security_Cheat_Sheet.html) — thực hành TLS.

*Các thuộc tính cấu hình và đường dẫn tài liệu phụ thuộc nhánh Tomcat. Khi áp dụng, hãy mở tài liệu đúng phiên bản đang chạy và kiểm tra release notes trước khi thay đổi production.*

