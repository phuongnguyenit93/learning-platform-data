# Kiểm tra cấu hình trước khi triển khai

Cấu hình Tomcat quyết định cách JVM khởi chạy, Connector tiếp nhận request, Host chọn ứng dụng, Context tạo tài nguyên và ứng dụng kết nối tới các dịch vụ bên ngoài. Một file XML đúng cú pháp vẫn có thể chứa cổng bị trùng, đường dẫn không tồn tại, chứng thư TLS sai, JNDI Resource không khớp hoặc tham số không tương thích với phiên bản Tomcat đang chạy.

Vì vậy, trước mỗi lần triển khai cần kiểm tra cấu hình theo nhiều lớp: phiên bản và môi trường chạy, cú pháp và ý nghĩa cấu hình, quyền truy cập, khả năng kết nối tới dịch vụ phụ thuộc, rồi mới khởi động thử và kiểm tra request thực tế. Quy trình này giúp phát hiện lỗi trước khi thay đổi ảnh hưởng tới production.

## 1. Phân loại cấu hình cần kiểm tra

Một Tomcat instance thường nhận cấu hình từ nhiều vị trí. Không nên chỉ kiểm tra `server.xml` rồi kết luận toàn bộ hệ thống đã sẵn sàng.

| Nguồn cấu hình | Nội dung cần kiểm tra |
|---|---|
| `$CATALINA_BASE/conf/server.xml` | Server, Service, Connector, Engine, Host, port, TLS, AJP, shutdown port |
| `$CATALINA_BASE/conf/web.xml` | Cấu hình mặc định cho ứng dụng web, MIME type, session và servlet mặc định |
| `$CATALINA_BASE/conf/context.xml` | Context mặc định, Resource và cấu hình áp dụng chung |
| `$CATALINA_BASE/conf/Catalina/localhost/*.xml` | Context descriptor riêng cho từng ứng dụng |
| `WEB-INF/web.xml` | Servlet, Filter, listener, security constraint và resource-ref của ứng dụng |
| `META-INF/context.xml` | Context descriptor được đóng gói cùng ứng dụng, nếu cách triển khai sử dụng file này |
| `$CATALINA_BASE/conf/logging.properties` | Handler, mức log, đường dẫn và chính sách ghi log |
| `bin/setenv.sh` hoặc `bin/setenv.bat` | Tùy chọn JVM, `CATALINA_OPTS`, `JAVA_OPTS` và biến môi trường |
| systemd hoặc Windows Service | Tài khoản chạy, environment, working directory, Java executable và tham số service |
| File cấu hình ngoài ứng dụng | Database, message broker, API endpoint, keystore và secret |

Một số giá trị được cung cấp qua system properties hoặc cơ chế property source. Hãy xác định giá trị cuối cùng mà Tomcat nhận được khi chạy. Giá trị trong file có thể khác giá trị thực tế nếu service nạp environment file, systemd drop-in, script khởi chạy hoặc tham số JVM riêng.

## 2. Xác nhận phiên bản Tomcat và Java

Trước khi chỉnh sửa cấu hình, cần biết chính xác phiên bản Tomcat, Java runtime và phiên bản ứng dụng. Thuộc tính hoặc thành phần được hỗ trợ có thể thay đổi giữa các nhánh Tomcat.

Trên Linux:

```bash
export CATALINA_HOME=/opt/apache-tomcat
export CATALINA_BASE=/srv/tomcat/instance1

java -version
"$CATALINA_HOME/bin/catalina.sh" version
```

Trên Windows PowerShell:

```powershell
$env:CATALINA_HOME = 'C:\Tomcat\home'
$env:CATALINA_BASE = 'D:\Tomcat\instance1'

java -version
& "$env:CATALINA_HOME\bin\catalina.bat" version
```

Đối chiếu các thông tin sau:

- Phiên bản Tomcat và Java có nằm trong ma trận hỗ trợ của nhau không?
- Ứng dụng được biên dịch và đóng gói cho phiên bản Servlet/Jakarta phù hợp không?
- Driver JDBC, thư viện logging và các thư viện tích hợp có tương thích không?
- `JAVA_HOME` hoặc Java executable của service có đúng JDK/JRE dự kiến không?
- JVM có đủ bộ nhớ và các tham số cần thiết như heap, encoding, timezone không?

Đặc biệt, Tomcat 10 trở lên chuyển API Servlet từ namespace `javax.servlet` sang `jakarta.servlet`. Ứng dụng biên dịch cho namespace cũ không thể chạy nguyên trạng trên Tomcat mới chỉ bằng cách thay đổi cấu hình; cần kiểm tra khả năng tương thích hoặc thực hiện migration ứng dụng.

## 3. Kiểm tra cấu trúc XML và đường dẫn file

Các file cấu hình XML phải hợp lệ trước khi Tomcat có thể đọc chúng. Lỗi thường gặp gồm thẻ đóng sai, thuộc tính đặt nhầm vị trí, dấu nháy không khớp, ký tự đặc biệt chưa escape và đường dẫn tới file không tồn tại.

Có thể dùng `xmllint` để kiểm tra XML well-formed:

```bash
xmllint --noout "$CATALINA_BASE/conf/server.xml"
xmllint --noout "$CATALINA_BASE/conf/web.xml"
xmllint --noout "$CATALINA_BASE/conf/context.xml"
```

Lệnh này kiểm tra khả năng phân tích cú pháp XML. Nó không xác nhận mọi thuộc tính có ý nghĩa hợp lệ trong Tomcat, không kiểm tra tất cả ràng buộc triển khai của ứng dụng và không thay thế bước khởi tạo container. Nếu muốn kiểm tra theo DTD hoặc XML Schema, cần dùng đúng định nghĩa tương ứng với phiên bản và loại file; không nên lấy schema của phiên bản khác để xác nhận cấu hình hiện tại.

Nếu không có `xmllint`, có thể dùng XML parser trong IDE hoặc công cụ kiểm tra XML tương đương. Sau đó vẫn cần chạy kiểm tra cấu hình của Tomcat.

### Kiểm tra đường dẫn và quyền

Xác nhận các đường dẫn trong cấu hình thực sự tồn tại và tài khoản service có quyền cần thiết:

- File cấu hình và file include đọc được.
- Keystore, truststore và file secret tồn tại, đọc được bởi tài khoản Tomcat.
- Thư mục `appBase`, thư mục Context và WAR đúng vị trí.
- Thư mục `logs`, `temp`, `work` có quyền ghi.
- Đường dẫn log không trỏ tới phân vùng hết dung lượng hoặc vị trí không được mount.
- Đường dẫn tương đối được phân giải theo đúng instance và working directory dự kiến.

Trên Linux:

```bash
test -r "$CATALINA_BASE/conf/server.xml"
test -r "$CATALINA_BASE/conf/web.xml"
test -w "$CATALINA_BASE/logs"
test -w "$CATALINA_BASE/temp"
test -w "$CATALINA_BASE/work"

namei -l "$CATALINA_BASE/conf/server.xml"
df -h "$CATALINA_BASE"
```

Các lệnh `test` cần được chạy dưới danh tính service để phản ánh quyền thật. Nếu chạy bằng root, kết quả có thể cho cảm giác mọi file đều truy cập được trong khi tài khoản Tomcat lại bị từ chối.

## 4. Chạy configtest của Tomcat

Tomcat cung cấp lệnh `configtest` trong script `catalina.sh` và `catalina.bat`. Lệnh này giúp kiểm tra việc nạp và khởi tạo cấu hình container mà không thay thế một lần triển khai ứng dụng hoàn chỉnh.

Trên Linux:

```bash
export CATALINA_HOME=/opt/apache-tomcat
export CATALINA_BASE=/srv/tomcat/instance1

"$CATALINA_HOME/bin/catalina.sh" configtest
```

Trên Windows:

```powershell
$env:CATALINA_HOME = 'C:\Tomcat\home'
$env:CATALINA_BASE = 'D:\Tomcat\instance1'

& "$env:CATALINA_HOME\bin\catalina.bat" configtest
if ($LASTEXITCODE -ne 0) {
    throw 'Tomcat configtest failed'
}
```

Khi thành công, đầu ra thường cho biết thông tin môi trường và thông báo quá trình kiểm tra hoàn tất. Khi thất bại, đọc thông báo lỗi để tìm file, dòng cấu hình hoặc thành phần gây lỗi.

Cần lưu ý: chạy lệnh từ terminal không tự động nạp toàn bộ environment của systemd hoặc Windows Service. Nếu service dùng `EnvironmentFile`, service wrapper, `setenv.sh` hoặc tham số JVM riêng, hãy kiểm tra các giá trị đó và tái hiện môi trường tương đương khi chạy kiểm tra. Tránh đưa mật khẩu hoặc token trực tiếp vào dòng lệnh vì chúng có thể xuất hiện trong process list hoặc lịch sử shell.

`configtest` không chứng minh ứng dụng đã deploy thành công, database có thể truy cập, endpoint health trả về đúng hoặc mọi request production đều hoạt động. Các bước kiểm tra runtime vẫn bắt buộc.

## 5. Kiểm tra cấu hình Connector và cổng mạng

Connector quyết định cách Tomcat nhận kết nối. Trước khi triển khai, kiểm tra từng Connector trong `server.xml`:

| Hạng mục | Câu hỏi cần xác nhận |
|---|---|
| Protocol | Connector dùng HTTP/1.1, HTTP/2 hoặc AJP theo đúng kiến trúc? |
| Port | Cổng có nằm trong kế hoạch mạng và không bị tiến trình khác chiếm? |
| Address | Connector có bind đúng interface cần thiết? |
| Connection limits | `maxConnections`, `maxThreads`, `acceptCount` phù hợp tài nguyên? |
| Proxy settings | `proxyName`, `proxyPort`, `scheme`, `secure` phản ánh đúng reverse proxy? |
| Timeout | Connection timeout, keep-alive và timeout liên quan được đặt phù hợp? |
| AJP | Nếu bật AJP, có secret và giới hạn mạng đúng cách? |

Kiểm tra cổng đang được sử dụng trước khi restart.

Linux:

```bash
ss -ltnp
```

Windows PowerShell:

```powershell
Get-NetTCPConnection -State Listen |
  Select-Object LocalAddress, LocalPort, OwningProcess
```

Nếu cổng đã được một tiến trình khác sử dụng, Tomcat có thể không khởi tạo Connector và không phục vụ request trên cổng đó. Đừng chỉ đổi cổng để né lỗi mà không kiểm tra firewall, reverse proxy, health check và cấu hình client.

Nếu không cần cổng shutdown TCP, có thể cân nhắc tắt listener shutdown bằng cấu hình phù hợp của phần tử `Server` theo tài liệu đúng phiên bản Tomcat. Nếu dùng AJP, cần giữ connector trong mạng nội bộ, giới hạn nguồn truy cập và cấu hình secret; không để AJP mở công khai ra Internet.

## 6. Kiểm tra TLS và chứng thư

Nếu Connector hoặc reverse proxy kết thúc TLS, cần kiểm tra:

- Đường dẫn keystore/truststore đúng và tài khoản chạy tiến trình có quyền đọc.
- Mật khẩu được lấy từ nguồn secret phù hợp, không ghi vào Git hoặc log.
- Chứng thư còn hạn và chứa tên miền trong Subject Alternative Name (SAN).
- Chuỗi chứng thư đầy đủ và client tin cậy CA phát hành.
- SNI chọn đúng cấu hình chứng thư khi phục vụ nhiều hostname.
- Phiên bản TLS và cipher suite phù hợp chính sách bảo mật của hệ thống.
- Nếu TLS kết thúc tại reverse proxy, thông tin scheme/secure được chuyển tới Tomcat theo cơ chế đáng tin cậy.

Cú pháp cấu hình TLS đã thay đổi qua các phiên bản Tomcat. Hãy đối chiếu cấu hình `SSLHostConfig`, `Certificate` và Connector với tài liệu của đúng phiên bản đang cài đặt. Không sao chép nguyên một cấu hình TLS từ một phiên bản khác mà không kiểm tra thuộc tính được hỗ trợ.

Có thể kiểm tra chứng thư và SNI bằng OpenSSL:

```bash
openssl s_client \
  -connect app.example.com:8443 \
  -servername app.example.com \
  -showcerts
```

Kiểm tra HTTPs bằng curl:

```bash
curl --fail --show-error https://app.example.com/health
```

Không dùng tùy chọn bỏ qua xác thực chứng thư trong bài kiểm tra nghiệm thu. Nếu chứng thư không được tin cậy, hãy sửa trust chain hoặc truststore thay vì che giấu lỗi.

## 7. Kiểm tra Engine, Host và Context

Sau Connector, request được chuyển tới Engine và Host. Cần kiểm tra:

- `defaultHost` trỏ tới Host đã khai báo.
- Tên `Host` và `Alias` khớp hostname mà proxy hoặc client gửi.
- Mỗi Host có `appBase` đúng và thư mục tồn tại.
- Context path không xung đột với cấu trúc URL dự kiến.
- Context descriptor không khai báo sai Resource, Valve hoặc tham số.
- Tên WAR và context path đúng với URL mà client sử dụng.
- Host mặc định không vô tình phục vụ ứng dụng quản trị khi nhận hostname không xác định.

Ví dụ, nếu ứng dụng được triển khai thành `orders.war`, context path mặc định thường là `/orders`. Nếu yêu cầu ứng dụng nằm ở root, cần cấu hình hoặc đặt artifact theo quy tắc triển khai tương ứng, chẳng hạn `ROOT.war`.

Có thể kiểm tra Host header bằng cách gửi request tới địa chỉ thử nghiệm:

```bash
curl -i -H "Host: shop.example.com" http://127.0.0.1:8080/
curl -i -H "Host: admin.example.com" http://127.0.0.1:8080/
curl -i -H "Host: unknown.example.com" http://127.0.0.1:8080/
```

Request với hostname không xác định giúp xác nhận hành vi của defaultHost. Nếu ứng dụng nhạy cảm, nên thiết kế proxy hoặc chính sách ứng dụng để từ chối hostname không được phép.

## 8. Kiểm tra JNDI Resource và dịch vụ phụ thuộc

Nhiều ứng dụng Tomcat lấy DataSource hoặc tài nguyên khác thông qua JNDI. Kiểm tra cấu hình phải bao gồm cả container và ứng dụng.

Với DataSource, xác nhận:

- Tên Resource trong Context khớp tên ứng dụng tra cứu, thường có dạng `java:comp/env/jdbc/OrdersDB`.
- Driver JDBC tương thích với database và Java đang dùng.
- Driver nằm trong phạm vi ClassLoader mà nơi tạo DataSource có thể truy cập.
- URL database, username, secret và TLS settings chính xác.
- Pool size không vượt quá giới hạn kết nối của database khi cộng tất cả Tomcat instance.
- Validation, timeout, idle eviction và chính sách xử lý kết nối lỗi phù hợp.
- Firewall, DNS và routing cho phép Tomcat kết nối tới database.

Ví dụ khai báo Resource trong Context:

```xml
<Context>
    <Resource
        name="jdbc/OrdersDB"
        auth="Container"
        type="javax.sql.DataSource"
        factory="org.apache.tomcat.jdbc.pool.DataSourceFactory"
        driverClassName="org.postgresql.Driver"
        url="jdbc:postgresql://db.internal:5432/orders"
        username="orders_app"
        password="REPLACE_WITH_SECRET_SOURCE"
        maxActive="40"
        maxIdle="10"
        maxWait="10000" />
</Context>
```

Đây là ví dụ minh họa dùng Tomcat JDBC Pool (`DataSourceFactory`): `maxActive` là số kết nối hoạt động tối đa, `maxIdle` là số kết nối nhàn rỗi tối đa và `maxWait` là thời gian chờ lấy kết nối tính bằng mili giây. Nếu dùng DBCP hoặc implementation khác, tên factory và thuộc tính pool có thể khác. Trong production, mật khẩu cần được lấy từ cơ chế quản lý secret hoặc property source được kiểm soát, không lưu giá trị thật trong file mẫu hay repository.

Trong ứng dụng, `resource-ref` trong `WEB-INF/web.xml` và tên JNDI tra cứu phải thống nhất. Nếu ứng dụng dùng namespace `jakarta`, hãy kiểm tra descriptor và thư viện theo đúng phiên bản Servlet/Jakarta tương ứng.

Ngoài database, hãy kiểm tra khả năng phân giải DNS, kết nối tới message broker, dịch vụ HTTP bên ngoài, SMTP và hệ thống lưu trữ. Một cấu hình hợp lệ về XML không chứng minh các dịch vụ này sẵn sàng.

## 9. Kiểm tra logging và khả năng quan sát

Một lần triển khai cần bảo đảm log được ghi vào đúng nơi và đủ thông tin để điều tra:

- `logging.properties` tham chiếu đúng handler và formatter.
- Đường dẫn log tồn tại và tài khoản service có quyền ghi.
- Mức log phù hợp; production không bật DEBUG/TRACE tràn lan.
- Có chính sách xoay vòng, lưu giữ và chuyển log tới hệ thống tập trung.
- Không ghi mật khẩu, token, session ID hoặc dữ liệu cá nhân nhạy cảm.
- Access log có các trường cần thiết để điều tra request, status và thời gian xử lý.

Kiểm tra dung lượng và quyền thư mục log trước khi deploy. Nếu log ghi vào phân vùng đầy, Tomcat hoặc ứng dụng có thể gặp lỗi ghi log, làm giảm khả năng quan sát hoặc ảnh hưởng tới hoạt động khác.

Nếu dùng JMX, hãy xác định endpoint, authentication, TLS và firewall phù hợp. Không mở JMX không xác thực ra mạng công cộng.

## 10. Kiểm tra bảo mật trước khi triển khai

Dùng checklist sau để rà soát các điểm cấu hình nhạy cảm:

| Khu vực | Điều cần kiểm tra |
|---|---|
| Service account | Tomcat chạy bằng tài khoản riêng, không có quyền quản trị |
| Shutdown | Cổng shutdown không bị phơi ra mạng không cần thiết |
| AJP | Tắt nếu không dùng; nếu dùng phải có secret và giới hạn interface/firewall |
| TLS | Chứng thư đúng domain, chuỗi tin cậy, TLS/cipher phù hợp |
| Manager/Host Manager | Không triển khai nếu không cần; nếu cần phải giới hạn truy cập và xác thực mạnh |
| Default Host | Không phục vụ ứng dụng nhạy cảm cho hostname không xác định |
| HTTP headers | Proxy và ứng dụng xử lý Host/Forwarded headers từ nguồn đáng tin cậy |
| Secrets | Không lưu mật khẩu hoặc private key trong Git, log hay WAR |
| File permissions | Cấu hình và artifact không bị tài khoản runtime sửa ngoài ý muốn |
| Error pages | Không để lộ stack trace, đường dẫn nội bộ hoặc thông tin phiên bản không cần thiết |
| Session | Cookie có Secure/HttpOnly và chính sách SameSite phù hợp mô hình truy cập |

Không áp dụng cứng một giá trị cấu hình cho mọi phiên bản hoặc mọi kiến trúc. Hãy so sánh với baseline bảo mật của tổ chức và tài liệu Tomcat đúng phiên bản.

## 11. Kiểm tra cấu hình service và JVM

Cấu hình trong terminal có thể khác cấu hình mà service thật sự dùng. Kiểm tra unit systemd:

```bash
systemctl cat tomcat
systemctl show tomcat -p User -p Group -p FragmentPath
```

Xem log gần nhất:

```bash
journalctl -u tomcat -n 100 --no-pager
```

Không in toàn bộ environment ra log chia sẻ nếu có thể chứa secret. Kiểm tra các giá trị quan trọng theo cách đã che hoặc loại bỏ giá trị nhạy cảm.

Trên Windows, có thể xem danh tính service:

```powershell
Get-CimInstance Win32_Service -Filter "Name='Tomcat10'" |
  Select-Object Name, StartName, State, PathName
```

Thay tên service theo instance thực tế. Xác nhận Java executable, tham số JVM, `CATALINA_HOME`, `CATALINA_BASE`, thư mục làm việc và tài khoản service giống với môi trường đã kiểm thử.

Cần kiểm tra các tham số JVM như:

- `-Xms` và `-Xmx` phù hợp bộ nhớ máy và số instance.
- Garbage collector và logging GC theo tiêu chuẩn vận hành.
- Encoding và timezone nếu ứng dụng phụ thuộc.
- Truststore, keystore và system properties.
- Cấu hình JMX hoặc remote debugging nếu có; các endpoint quản trị phải được bảo vệ và tắt khi không cần.

## 12. Kiểm tra trong môi trường staging

Sau khi kiểm tra tĩnh và chạy `configtest`, hãy triển khai bản cấu hình vào staging có phiên bản Tomcat, Java, hệ điều hành và biến môi trường gần giống production.

Một quy trình staging có thể gồm:

1. Tạo instance từ cùng bộ cài Tomcat hoặc image đã được khóa phiên bản.
2. Nạp cấu hình dự kiến và secret thử nghiệm.
3. Xác nhận quyền thư mục bằng tài khoản service.
4. Chạy `configtest`.
5. Triển khai WAR và theo dõi log khởi động.
6. Kiểm tra Connector, TLS, Host, Context và JNDI.
7. Gọi health endpoint và các API quan trọng.
8. Thử luồng nghiệp vụ chính, bao gồm ghi/đọc dữ liệu và thao tác phụ thuộc.
9. Kiểm tra log, metrics, thread pool, database pool và lỗi bất thường.
10. Ghi lại phiên bản cấu hình đã được nghiệm thu.

Staging cần dùng secret và dữ liệu phù hợp với môi trường thử nghiệm. Không sao chép dữ liệu production nhạy cảm vào staging nếu chưa có quy trình bảo vệ và ẩn danh.

## 13. Smoke test sau khi triển khai

Smoke test là nhóm kiểm tra ngắn nhằm xác nhận dịch vụ hoạt động ở mức cơ bản sau khi triển khai. Không cần thay thế toàn bộ kiểm thử chức năng, nhưng phải kiểm tra được đường đi quan trọng của request.

Ví dụ:

```bash
# Kiểm tra endpoint health
curl --fail --show-error http://127.0.0.1:8080/health

# Kiểm tra domain qua reverse proxy
curl --fail --show-error https://shop.example.com/health

# Kiểm tra response header và status
curl -i https://shop.example.com/
```

Danh sách kiểm tra sau deploy:

| Kiểm tra | Kết quả mong đợi |
|---|---|
| Service process | JVM chạy dưới đúng tài khoản |
| Connector | Cổng lắng nghe đúng interface và port |
| TLS | Chứng thư đúng hostname, client xác thực được |
| Host routing | Domain đi tới đúng Host |
| Context | URL chính ánh xạ tới đúng ứng dụng |
| Health endpoint | Trả status thành công và không báo dependency lỗi |
| JNDI/database | Ứng dụng lấy được Resource và thực hiện truy vấn thử |
| Logging | Có access log và application log |
| Error rate | Không xuất hiện lỗi tăng bất thường |
| Resource usage | Heap, thread, CPU, file descriptor và connection pool trong ngưỡng |

Một endpoint health tốt nên phân biệt trạng thái tiến trình với trạng thái sẵn sàng phục vụ. Nếu database là dependency bắt buộc, readiness có thể kiểm tra kết nối database ở mức nhẹ; tránh tạo truy vấn nặng hoặc gọi quá nhiều dịch vụ mỗi lần load balancer kiểm tra.

## 14. Quản lý thay đổi và kế hoạch rollback

Cấu hình production nên được quản lý như mã nguồn:

- Lưu file cấu hình trong version control hoặc hệ thống quản lý cấu hình được kiểm soát.
- Review thay đổi trước khi triển khai.
- Dùng diff để xem chính xác thuộc tính nào thay đổi.
- Không commit secret; chỉ lưu tham chiếu tới secret.
- Ghi lại phiên bản Tomcat, Java, artifact và cấu hình được triển khai cùng nhau.
- Giữ bản cấu hình cuối cùng đã hoạt động để có thể khôi phục.

Ví dụ so sánh hai phiên bản cấu hình:

```bash
diff -u server.xml.previous server.xml
```

Trước khi deploy, tạo bản sao lưu có phân quyền phù hợp hoặc lưu artifact cấu hình bất biến. Không đưa file secret vào nơi backup không được bảo vệ.

Nếu smoke test thất bại:

1. Dừng rollout tiếp theo và ghi nhận thời điểm, phiên bản artifact/config.
2. Đọc log để xác định lỗi có thuộc cấu hình, ứng dụng hay dependency.
3. Nếu lỗi ảnh hưởng dịch vụ, khôi phục cấu hình và artifact đã được nghiệm thu gần nhất theo quy trình rollback.
4. Restart hoặc reload theo cách được hỗ trợ và kiểm tra trạng thái service.
5. Chạy lại smoke test sau rollback.
6. Ghi nhận nguyên nhân và bổ sung kiểm tra để lỗi không lặp lại.

Không rollback riêng một file khi thay đổi đó phụ thuộc vào phiên bản ứng dụng, schema database, secret hoặc cấu hình proxy mới. Cần khôi phục một bộ phiên bản tương thích.

## 15. Checklist nghiệm thu cấu hình

Có thể dùng checklist này trong mỗi lần phát hành:

- [ ] Đã xác nhận phiên bản Tomcat, Java và compatibility của ứng dụng.
- [ ] Đã kiểm tra XML well-formed và chạy Tomcat `configtest`.
- [ ] Đã xác nhận service dùng đúng `CATALINA_HOME`, `CATALINA_BASE`, Java và environment.
- [ ] Đã kiểm tra port, address, firewall và reverse proxy.
- [ ] Đã xác nhận TLS certificate, SNI, trust chain và quyền đọc keystore.
- [ ] Đã kiểm tra Engine, Host, Alias, defaultHost và Context path.
- [ ] Đã xác nhận JNDI Resource, JDBC driver và dịch vụ phụ thuộc.
- [ ] Đã kiểm tra quyền đọc/ghi, logging và dung lượng filesystem.
- [ ] Đã rà soát shutdown port, AJP, Manager, secrets và các thiết lập bảo mật.
- [ ] Đã triển khai thử trên staging và theo dõi log.
- [ ] Đã chạy smoke test và xác nhận metrics trong ngưỡng.
- [ ] Đã lưu phiên bản cấu hình và chuẩn bị rollback.

Một cấu hình chỉ nên được đưa vào production khi các bước kiểm tra phù hợp với kiến trúc đã được thực hiện và có thể truy lại phiên bản đã nghiệm thu. Kết hợp kiểm tra tĩnh, `configtest`, staging và smoke test giúp giảm lỗi cấu hình, rút ngắn thời gian khắc phục và làm cho mỗi lần triển khai Tomcat có thể lặp lại một cách có kiểm soát.

