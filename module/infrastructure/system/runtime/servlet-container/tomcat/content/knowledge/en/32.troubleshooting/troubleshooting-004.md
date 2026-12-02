# Tiến trình đang chạy nhưng ứng dụng chưa triển khai thành công trên Apache Tomcat

## 1. Tình huống và mục tiêu học tập

Trong module **RUNTIME_SERVLET_CONTAINER_TOMCAT**, người học tìm hiểu kiến trúc và vận hành Apache Tomcat như servlet container cho ứng dụng web Java: connector, vòng đời servlet, classloader, triển khai WAR, session và JNDI; đồng thời thực hành TLS, logging, giám sát, hiệu năng và xử lý sự cố production. Bài thuộc chương **Chẩn đoán sự cố** này tập trung vào tình huống **tiến trình Tomcat vẫn chạy nhưng một web application không triển khai thành công**.

Ví dụ sau khi phát hành `orders.war`, nhóm trực vận hành quan sát:

- Dịch vụ Tomcat được báo `active (running)`.
- Cổng 8080 vẫn LISTEN, trang gốc `/` trả HTTP 200.
- Đường dẫn `/orders/api/health` trả 404 hoặc 503; qua reverse proxy có lúc trả 502.
- Lệnh triển khai trước đó không báo lỗi sao chép file, nên tưởng rằng WAR đã chạy.

**Tomcat đang sống, context WAR đã khởi tạo và ứng dụng sẵn sàng nhận traffic là các trạng thái khác nhau.** Phải chẩn đoán từng trạng thái, sau đó kiểm chứng bằng request đến đúng chức năng của ứng dụng.

Sau bài học, bạn sẽ biết cách xác định tầng hỏng; lần theo nguyên nhân từ log Tomcat, app và proxy; phân biệt lỗi artifact/Java/Servlet API/JNDI với lỗi context path, servlet mapping, dependency hoặc load balancer; và xây dựng quy trình sửa có thể kiểm chứng, rollback.

## 2. Năm tầng cần chứng minh

~~~mermaid
flowchart TD
    A["Tiến trình JVM/Tomcat còn sống"] --> B["Connector lắng nghe và nhận HTTP"]
    B --> C["WAR được nhận và context START thành công"]
    C --> D["Route, cấu hình và dependency sẵn sàng"]
    D --> E["Proxy / LB / TLS chuyển request đúng ứng dụng"]
~~~

| Tầng | Dấu hiệu có thể quan sát | Điều **chưa** được chứng minh |
| --- | --- | --- |
| JVM còn sống | PID hiện diện; service/container đang chạy | Cổng HTTP đang mở; WAR đã deploy. |
| Connector hoạt động | Socket LISTEN; có response trực tiếp từ cổng | Context `/orders` tồn tại. |
| Webapp được khởi động | Context `running`, không có lỗi startup, xử lý được request | Database, cache và các API nghiệp vụ đã sẵn sàng. |
| Ứng dụng sẵn sàng | Health/readiness và phép thử nghiệp vụ thành công | Public URL đã route đến đúng node. |
| Luồng người dùng đến đúng app | URL public hoạt động với host, scheme và path mong đợi | Mọi node/phiên bản trong cụm đều khỏe. |

Trang chủ Tomcat hoặc một WAR khác trả HTTP 200 không chứng minh `orders.war` đã triển khai. Ngay cả dòng `Deployment of web application archive ... has finished` cũng chỉ thông báo việc xử lý triển khai đã kết thúc; ngay trước đó có thể là lỗi `Context startup failed`.

Ví dụ ở Tomcat standalone, JVM có thể phục vụ nhiều webapp. Một context lỗi không nhất thiết làm toàn bộ Tomcat dừng. Trường hợp ứng dụng chạy **embedded Tomcat trong executable JAR** khác với triển khai WAR vào Tomcat ngoài: trước khi chẩn đoán phải xác định đúng mô hình đang vận hành.

## 3. Thu thập bằng chứng trước khi sửa

Trước khi restart hoặc thay đổi nội dung trong `webapps`, ghi lại thông tin tối thiểu:

1. Endpoint bị lỗi gồm **scheme, host, port, context path, route** và HTTP method; trạng thái mong đợi là gì?
2. Artifact cụ thể nào đã phát hành (tên WAR, checksum/release ID), vào node/container và thời điểm nào?
3. Tomcat độc lập hay embedded? JVM, Tomcat, Servlet API và Java runtime thuộc phiên bản nào?
4. Chỉ một node lỗi hay toàn bộ cụm? Request qua proxy khác request trực tiếp vào Tomcat thế nào?
5. Log nào chứa stack trace hoặc `Caused by:` đầu tiên tương ứng mốc phát hành?

Không xóa thư mục WAR đã giải nén, dọn `work/` hoặc restart liên tục chỉ vì thấy 404. Những thao tác đó làm thay đổi trạng thái và có thể xóa mất bằng chứng. Ghi timeline **bản WAR được đặt lên máy → Tomcat phát hiện → start context → request đầu tiên → lỗi quan sát**, rồi so khớp timestamp theo đúng múi giờ của từng thành phần.

### 3.1. Đúng tiến trình và đúng cổng

Ví dụ trên Linux khi Tomcat được quản lý bởi systemd:

~~~bash
systemctl status tomcat --no-pager
journalctl -u tomcat -b -n 200 --no-pager

# Cổng ví dụ 8080; xác định PID nào đang giữ socket.
ss -ltnp | grep ':8080'

# Một dạng nhận diện Tomcat standalone.
ps -eo pid,args | grep '[o]rg.apache.catalina.startup.Bootstrap'
~~~

Tên unit `tomcat` chỉ là ví dụ; nhiều hệ thống dùng unit khác hoặc container. Một port LISTEN do tiến trình **khác** giữ không chứng minh Tomcat mong muốn đang chạy. Dùng PID và cấu hình chạy của đúng instance.

Trên Windows PowerShell:

~~~powershell
Get-NetTCPConnection -LocalPort 8080 -State Listen |
    Select-Object LocalAddress, LocalPort, OwningProcess

Get-CimInstance Win32_Process |
    Where-Object { $_.Name -match "java" } |
    Select-Object ProcessId, CommandLine
~~~

Nếu chạy Docker/Kubernetes, phải xác định port bên trong container, ánh xạ ra host, pod/node đang nhận request và nguồn stdout/stderr; `localhost` trên host có thể khác `localhost` trong container.

### 3.2. Thử HTTP trực tiếp vào context

Giả sử ứng dụng hứa cung cấp `GET /orders/api/health`:

~~~bash
curl -sS --connect-timeout 3 --max-time 10 \
  -D - -o /dev/null \
  http://127.0.0.1:8080/orders/api/health

# Xác định mã HTTP mà không bị HTML dài che lấp.
curl -sS --connect-timeout 3 --max-time 10 \
  -o /dev/null -w 'HTTP=%{http_code}\n' \
  http://127.0.0.1:8080/orders/api/health
~~~

Trong chẩn đoán, dùng đúng method. `curl -I` tạo request HEAD, có thể nhận 405 ở API chỉ hỗ trợ GET. Không tự đi theo redirect ngay từ đầu vì 302 chuyển sang login rồi hiển thị HTML 200 có thể che lỗi xác thực/routing.

Nếu Tomcat có virtual host, thử thêm `Host` header tương ứng:

~~~bash
curl -sS -D - -o /dev/null \
  -H 'Host: app.example.test' \
  http://127.0.0.1:8080/orders/api/health
~~~

Khi kiểm tra HTTPS theo địa chỉ IP cụ thể, có thể dùng `curl --resolve` để giữ hostname/SNI và chứng thực TLS. Không tắt kiểm tra certificate chỉ để làm request đi qua trong production.

| Kết quả | Hướng điều tra hợp lý |
| --- | --- |
| Connection refused, mã curl `000` | Connector chưa bind, sai interface/port, process hoặc mạng. |
| HTTP 404 | Context không tồn tại/failed **hoặc** URL, Host, route/mapping sai. |
| HTTP 401/403 | Ứng dụng có thể đang chạy nhưng chặn bởi authentication/authorization. |
| HTTP 302 | Xem `Location`: chuyển trang login, đổi host hoặc bổ sung dấu slash. |
| HTTP 500 | Request đến một thành phần server nhưng xử lý gây lỗi; đọc stack trace của request. |
| HTTP 502/503 | Phân biệt proxy không kết nối được upstream với readiness hoặc ứng dụng tự trả 503. |
| Request timeout | Có thể do thread pool, dependency, DNS/network, deadlock hoặc thời gian khởi tạo dài. |

Mã 404 từ proxy và từ Tomcat không giống nhau; header `Server` không luôn đáng tin vì có thể được thay/ẩn. So sánh trực tiếp tại connector với request qua reverse proxy, kèm access log và request ID, mới xác định được tầng lỗi.

## 4. Context path và vị trí deploy thường gây nhầm lẫn

### 4.1. Tên WAR ảnh hưởng đường dẫn

Khi triển khai tự động từ appBase của Host theo quy tắc thông thường:

| Tên artifact | Context URL thường gặp |
| --- | --- |
| `ROOT.war` | `/` |
| `orders.war` | `/orders` |
| `orders-service.war` | `/orders-service` |
| `orders##blue.war` | `/orders` — phiên bản context `blue` phục vụ parallel deployment |

Một context descriptor có thể trỏ `docBase` đến WAR nằm ngoài appBase, nên tên WAR không phải luôn là nguồn duy nhất quyết định context. Với parallel deployment, hậu tố sau `##` không xuất hiện trên path người dùng.

Ví dụ pipeline đưa `orders-v2.war` lên appBase, Tomcat deploy thành công dưới `/orders-v2`, trong khi proxy vẫn chuyển `/orders/api/health` tới backend `/orders/api/health`. Người dùng nhận 404 dù ứng dụng mới đang chạy bình thường ở path khác.

Không dùng việc truy cập `/orders/` trả 404 để kết luận deploy thất bại nếu ứng dụng chỉ map `/api/health` hoặc `/api/v1/orders`. Phải biết route thực sự được ứng dụng cam kết.

### 4.2. Đúng CATALINA_BASE của đúng instance

- `CATALINA_HOME` thường là thư mục chứa binary/bản phân phối Tomcat.
- `CATALINA_BASE` đại diện cho một instance đang chạy, thường chứa `conf/`, `logs/`, `webapps/`, `work/` và `temp/`. Hai biến có thể trùng trên instance đơn giản.

Với nhiều instance chung `CATALINA_HOME`, chép WAR vào thư mục `webapps` của bản phân phối nhưng không phải appBase của instance đang nhận request sẽ không triển khai ứng dụng lên instance mong muốn.

Tomcat có thể đọc context descriptor như `CATALINA_BASE/conf/Catalina/localhost/orders.xml`, trỏ tới `docBase` khác. Các cấu hình Host `appBase`, `deployOnStartup`, `autoDeploy` và `unpackWARs` ảnh hưởng quá trình phát hiện, tự triển khai và giải nén.

Quy trình đối chiếu:

1. Xác định PID, instance và `CATALINA_BASE` thực sự gắn với cổng cần kiểm tra.
2. Tìm **đường dẫn deploy** được Tomcat ghi trong log, thay vì chỉ nhìn vị trí pipeline copy artifact.
3. Xác định context descriptor, tên context và mapping servlet thực tế.
4. Kiểm tra có WAR, thư mục giải nén hoặc descriptor trùng/chồng lấp gây triển khai ngoài dự kiến hay không.

Khi tự động triển khai đang bật, sửa tay thư mục WAR giải nén có thể bị ghi đè trong lần deploy sau; nên sửa artifact nguồn và phát hành bằng quy trình thống nhất.

## 5. Đọc log theo thời điểm deploy

Các nơi thường chứa bằng chứng, tùy cấu hình và nền tảng:

| Nguồn log | Vai trò |
| --- | --- |
| `CATALINA_BASE/logs/catalina.YYYY-MM-DD.log` | Vòng đời container, lỗi deploy/connector. |
| `CATALINA_BASE/logs/localhost.YYYY-MM-DD.log` | Lỗi của Host/context, listener hoặc servlet. |
| `catalina.out` | stdout/stderr khi startup script Unix redirect vào đây; không bắt buộc trên Windows, systemd, container. |
| `journalctl -u <unit>` | Log service systemd khi được cấu hình ghi vào journal. |
| Container log | stdout/stderr của ứng dụng trong container. |
| Log framework/ứng dụng | Bean initialization, JDBC/JNDI, migration, thiếu cấu hình, lỗi request. |
| Proxy/access log | Request có đến đúng backend/context không, mã trả ở mỗi chặng. |

Một diễn biến log mẫu:

~~~text
INFO   HostConfig.deployWAR Deploying web application archive
       [.../webapps/orders.war]
SEVERE StandardContext.startInternal One or more listeners failed to start
SEVERE StandardContext.startInternal Context [/orders]
       startup failed due to previous errors
INFO   HostConfig.deployWAR Deployment of web application archive
       [.../webapps/orders.war] has finished in [...] ms
~~~

Dòng cuối “finished” **không xác nhận thành công**. Lỗi thật thường xuất hiện trong log của context trước đó. Hãy tìm stack trace và chuỗi `Caused by:`, lần tới nguyên nhân gốc có thể hành động được, ví dụ:

~~~text
Caused by: java.lang.NoClassDefFoundError:
    javax/servlet/ServletContextListener
~~~

Nếu WAR biên dịch cho namespace `javax.servlet.*` nhưng Tomcat mục tiêu dùng `jakarta.servlet.*` (Tomcat 10 trở lên), class liên quan có thể không tồn tại. Đây là lỗi tương thích API, không phải connector 8080 hay reverse proxy.

Kiểm tra log với phạm vi thời gian cụ thể và đúng instance; ví dụ trên Linux:

~~~bash
# Thay /opt/tomcat-instance bằng CATALINA_BASE thực tế.
grep -nE 'SEVERE|Exception|Error|Caused by|failed to start' \
  /opt/tomcat-instance/logs/localhost.*.log

df -h
df -i
~~~

Nếu log chứa mật khẩu, token hoặc ID phiên, che thông tin nhạy cảm trước khi chia sẻ. Đừng chỉ chụp ba dòng cuối vì `LifecycleException` thường bọc một lỗi nguyên nhân nằm phía trên hoặc trong log khác.

## 6. Sáu nhóm nguyên nhân gốc cần kiểm tra

### 6.1. WAR hỏng, sai loại hoặc đóng gói thiếu

Tomcat triển khai WAR có cấu trúc webapp phù hợp. Class ứng dụng và thư viện thường nằm trong `WEB-INF/classes` và `WEB-INF/lib`. Có thể dùng lệnh đọc nội dung artifact khi điều tra:

~~~bash
jar tf orders.war

# Mục có thể xuất hiện:
# META-INF/
# WEB-INF/
# WEB-INF/classes/
# WEB-INF/lib/
# WEB-INF/web.xml
~~~

`WEB-INF/web.xml` có thể không tồn tại vì ứng dụng dùng annotation/programmatic configuration; thiếu file này không tự nó là lỗi. Nhưng một executable JAR bị đổi tên thành `.war`, thiếu listener/controller class, sai thư viện hoặc archive hỏng có thể khiến context không start.

Đối với Spring Boot chạy trên **Tomcat bên ngoài**, kiểm tra WAR packaging và cơ chế bootstrap phù hợp (ví dụ `SpringBootServletInitializer` theo kiến trúc dự án). Đóng gói một executable Spring Boot JAR để chạy bằng `java -jar` không tự làm nó phù hợp để copy vào `webapps`.

Khi thấy `ZipException` hoặc lỗi đọc archive, xác minh checksum của WAR từ pipeline, kích thước và cách truyền file. Nếu pipeline copy trực tiếp một file còn đang ghi vào thư mục auto-deploy, Tomcat có thể phát hiện artifact chưa hoàn chỉnh; cần quy trình đưa artifact vào vị trí deploy sau khi đã chuẩn bị xong.

### 6.2. Java runtime, Servlet API hoặc classloader không tương thích

| Dấu hiệu | Nguyên nhân thường gặp | Bước xác minh |
| --- | --- | --- |
| `UnsupportedClassVersionError` | Bytecode được build bằng phiên bản Java cao hơn runtime | Xác định **Java của PID Tomcat**, đối chiếu build target, rồi chọn runtime/build tương thích. |
| `ClassNotFoundException`, `NoClassDefFoundError` | Thiếu JAR/class hoặc namespace Javax/Jakarta lệch | Xem tên class thiếu và classpath trong WAR/container. |
| `NoSuchMethodError`, `IncompatibleClassChangeError` | Hai phiên bản dependency không tương thích được nạp | So sánh dependency đóng gói và JAR common/container. |
| `ClassCastException` với classloader khác nhau | Class bị nạp bởi nhiều classloader hoặc chia sẻ thư viện sai | Xác định classloader đang nạp từng class. |
| Lỗi parse `web.xml` hoặc annotation | Descriptor sai schema, phiên bản Servlet API hoặc khai báo | Đọc lỗi parse và đối chiếu version của container. |

Tomcat 9 dùng Servlet API thế hệ `javax.servlet.*`, còn Tomcat 10+ dùng `jakarta.servlet.*`. Đổi container đòi hỏi kiểm tra framework và dependency của WAR, không sửa theo cảm tính bằng cách chép thêm các bản Servlet API khác nhau vào `WEB-INF/lib` hoặc `lib`.

`java -version` trong shell của người vận hành chỉ cho biết Java trên PATH lúc ấy. Tomcat service có thể đặt `JAVA_HOME` riêng: phải đối chiếu phiên bản Java của **tiến trình thực sự**.

### 6.3. Listener, filter, servlet và Spring context lỗi khi start

Một exception trong `ServletContextListener.contextInitialized()`, filter initialization, servlet có `load-on-startup` hoặc application context của framework có thể chặn việc khởi tạo webapp.

Ví dụ:

~~~text
SEVERE StandardContext.startInternal One or more listeners failed to start
Caused by: org.springframework.beans.factory.BeanCreationException: ...
Caused by: java.sql.SQLNonTransientConnectionException: ...
~~~

Không dừng ở lớp `BeanCreationException`; lỗi có thể đến từ database chưa kết nối, migration thất bại, secret không có hoặc cấu hình bean sai. Kiểm tra từ đúng pod/node chạy ứng dụng, không suy luận từ máy người vận hành có thể kết nối database.

Một số servlet được lazy init: context có thể được báo chạy nhưng lỗi xuất hiện ở **request đầu tiên**. Phân biệt lỗi khởi tạo context với lỗi khi xử lý request bằng timestamp, tên servlet và stack trace.

### 6.4. JNDI, datasource và cấu hình môi trường

Ứng dụng có thể gọi:

~~~java
Context env = (Context) new InitialContext().lookup("java:comp/env");
DataSource ds = (DataSource) env.lookup("jdbc/OrdersDb");
~~~

Đoạn code minh họa cần các import `javax.naming.Context`, `javax.naming.InitialContext` và `javax.sql.DataSource`; những namespace `javax.naming` và `javax.sql` của JDK **khác** Servlet API `javax.servlet`, không đổi chúng thành `jakarta`.

Nếu context thiếu `Resource`/`ResourceLink` đúng tên, có thể xuất hiện:

~~~text
javax.naming.NameNotFoundException:
  Name [jdbc/OrdersDb] is not bound in this Context
~~~

Phân biệt **không tìm được JNDI name** với **lookup thành công nhưng không tạo được connection**. Trường hợp thứ nhất kiểm tra resource descriptor và đúng context; trường hợp thứ hai kiểm tra driver, credentials qua hệ thống secret, network, firewall và trạng thái database. Không đưa thông tin đăng nhập thật vào log hoặc câu lệnh chẩn đoán.

### 6.5. Quyền file, dung lượng và thư mục tạm

Tomcat cần đọc WAR và trong một số mô hình cần ghi vào appBase, `work/`, `temp/` hoặc thư mục giải nén. Các lỗi như `AccessDeniedException`, `No space left on device`, `FileNotFoundException`, `ZipException` và filesystem read-only có thể khiến deploy dừng.

Kiểm tra đúng service account, filesystem/mount, dung lượng và inode; sửa đường dẫn/quyền ở mức cần thiết. Không mở quyền ghi cho tất cả người dùng, không tùy tiện xóa thư mục đang được Tomcat sử dụng trong production. Nếu cần redeploy, chuẩn bị artifact hoàn chỉnh và thao tác bằng quy trình phát hành kiểm soát được.

### 6.6. Host, proxy hoặc load balancer sai đường đi

Một lỗi trong tầng routing có thể giống lỗi deploy:

| Triệu chứng | Câu hỏi điều tra |
| --- | --- |
| Direct `/orders/api/health` trả 200, public URL trả 404 | Proxy strip/thêm prefix sai? `Host` header có vào đúng virtual host? |
| Direct trả 200, public trả 502 | Proxy đang trỏ nhầm port/IP/scheme hay backend health bị loại? |
| Direct trả 401, public trả 200 trang login | Client/proxy có tự đi theo redirect, cache hoặc rewrite? |
| Request lúc 200 lúc 404 | Một node chưa deploy, chạy version khác hay routing thiếu sticky? |
| HTTPS lỗi, HTTP backend chạy | TLS termination, forwarded headers, scheme redirect hoặc cookie/host configuration có khớp? |

So sánh từng chặng với cùng method/path/header: **direct connector của từng node → nội bộ load balancer → tên miền public**. Không kết luận tất cả node hoạt động chỉ từ một request đi qua load balancer.

## 7. Kiểm tra trạng thái context qua Manager hoặc JMX

Nếu Tomcat Manager đã được bật sẵn và giới hạn quyền đúng chính sách, có thể xem danh sách context qua API text:

~~~bash
# Ví dụ tại môi trường nội bộ đã có role manager-script.
# curl có thể hỏi mật khẩu tương tác khi chỉ cung cấp username.
curl -sS -u operator http://127.0.0.1:8080/manager/text/list
~~~

Trạng thái `running` hoặc `stopped` giúp khoanh vùng nhưng **running vẫn chưa đủ để khẳng định readiness**. HTTP 401/403 từ Manager có thể chỉ là thiếu quyền quản trị; không phản ánh trạng thái ứng dụng `/orders`.

Không bật công khai Manager để tiện debug và không ghi password quản trị vào terminal history. JMX được bảo vệ cũng có thể cung cấp chỉ số về Context, Host, connector và bộ quản lý session tùy phiên bản/config; cần kết hợp request thực để xác minh khả năng phục vụ.

## 8. Quy trình chẩn đoán có thể lặp lại

~~~mermaid
flowchart TD
  A["Ghi URL / artifact / node / timestamp"] --> B{"PID + connector đúng có nhận HTTP?"}
  B -- Không --> X["Kiểm tra service, bind, network và port"]
  B -- Có --> C{"Endpoint đúng context chạy trực tiếp?"}
  C -- Có --> P["Kiểm tra proxy, Host, path rewrite, TLS, LB"]
  C -- Không --> D{"Context đã start?"}
  D -- Không --> E["Đọc log deploy và root Caused by"]
  D -- Có --> F["Kiểm tra mapping, auth, dependency, request error"]
  X --> G["Sửa nguyên nhân có bằng chứng"]
  P --> G
  E --> G
  F --> G
  G --> H["Deploy kiểm soát, verify direct / public / từng node"]
~~~

**Bước 1 — Chốt đúng mục tiêu.** Ghi tên WAR, version/checksum, `CATALINA_BASE`, context path, Host và route cần tồn tại. Phân biệt “job copy artifact thành công” với “Tomcat thực sự start context”.

**Bước 2 — Tách lỗi tiến trình, port và context.** Dùng PID/socket rồi request trực tiếp vào API ứng dụng. Một trang ROOT thành công chỉ chứng minh ROOT.

**Bước 3 — Đọc log của lần triển khai hiện tại.** Tìm dòng deploy, `StandardContext.startInternal`, `SEVERE`, `Caused by` và log framework. Theo dõi lỗi root ở thời điểm phù hợp, không nhầm log của bản deploy trước.

**Bước 4 — Chứng minh giả thuyết trước khi sửa.** Nếu log báo thiếu class, kiểm tra Java/API/JAR; nếu lookup JNDI lỗi, đối chiếu resource name; nếu direct 200/public 404, kiểm tra rewrite/context. Mỗi thay đổi nên giải quyết một nguyên nhân xác định.

**Bước 5 — Phát hành và xác minh.** Dùng artifact được kiểm chứng và quy trình có khả năng rollback. Kiểm tra context, direct endpoint, public endpoint và từng node. Quan sát log/metric vài chu kỳ request để chắc chắn không còn 5xx mới.

**Bước 6 — Ghi nhận nguyên nhân và phòng ngừa.** Bổ sung test deploy WAR trên container đúng phiên bản vào pipeline, smoke test endpoint sau deploy, readiness probe đúng chức năng, cảnh báo deploy failure và rollback rõ ràng.

## 9. Tình huống thực hành A: sai Servlet API

Giả sử đã có WAR dùng `javax.servlet.*` của thế hệ Tomcat 9, nhưng đợt nâng cấp chuyển sang Tomcat 10+. Sau deploy:

~~~text
systemctl status tomcat                         -> active (running)
GET http://127.0.0.1:8080/                     -> 200
GET http://127.0.0.1:8080/orders/api/health     -> 404
~~~

Log tương ứng:

~~~text
INFO   HostConfig.deployWAR Deploying .../webapps/orders.war
SEVERE StandardContext.startInternal One or more listeners failed to start
Caused by: java.lang.NoClassDefFoundError: javax/servlet/ServletContextListener
SEVERE StandardContext.startInternal Context [/orders] startup failed
INFO   HostConfig.deployWAR Deployment ... has finished in ... ms
~~~

**Chẩn đoán:** JVM và connector vẫn phục vụ ROOT; lỗi ở quá trình khởi tạo WAR vì API servlet không tương thích container. Từ “finished” không phủ nhận “failed”.

**Sửa:** Nâng framework/dependency và build WAR phù hợp namespace Jakarta cho Tomcat mục tiêu, hoặc rollback về tổ hợp WAR/Tomcat đã được xác minh tương thích. Tránh chép bừa Servlet API JAR vào classpath container. Kiểm chứng bằng triển khai trong môi trường gần production, đọc log mới và request đến `/orders/api/health` theo hợp đồng.

## 10. Tình huống thực hành B: deploy tốt nhưng proxy sai path

Giả sử pipeline tạo `orders-v2.war`, context chạy tại `/orders-v2`:

~~~text
GET http://127.0.0.1:8080/orders-v2/api/health  -> 200
GET http://127.0.0.1:8080/orders/api/health     -> 404
GET https://app.example.test/orders/api/health   -> 404
~~~

**Chẩn đoán:** Tomcat đã start ứng dụng ở `/orders-v2`. Public path `/orders` không được ánh xạ sang backend đúng. Không có bằng chứng phải sửa bean, database hoặc connector.

**Sửa:** Chuẩn hóa tên/context artifact về `/orders`, hoặc cập nhật có kiểm soát quy tắc rewrite của proxy để chuyển URL công khai tới context đúng. Kiểm tra thêm header `Location`, cookie `Path`, URL tuyệt đối ứng dụng sinh ra và tất cả node đang phục vụ.

## 11. Ma trận kiểm thử sau khắc phục

| Mã | Phép kiểm tra | Điều kiện đạt |
| --- | --- | --- |
| D01 | Xác định service/PID/socket | PID, port và instance đúng với hệ thống được phát hành. |
| D02 | Xác nhận artifact | WAR đúng checksum và đúng appBase/docBase. |
| D03 | Đọc log deploy mới | Context khởi chạy; không còn lỗi deploy/initialization tương ứng. |
| D04 | Xác nhận context path | Host, context URL và servlet mapping trùng hợp đồng. |
| D05 | Gọi API trực tiếp | Response đúng status và nội dung/điều kiện nghiệp vụ mong đợi. |
| D06 | Gọi API qua proxy | Cùng route hoạt động; không bị lỗi rewrite, TLS hoặc LB. |
| D07 | Kiểm tra dependency | Readiness phản ánh các phụ thuộc cần thiết, không chỉ liveness JVM. |
| D08 | Kiểm tra auth | 401/403/302 theo chính sách; không nhầm với lỗi deploy. |
| D09 | Kiểm tra từng node | Mỗi node chạy version đúng và trả kết quả nhất quán. |
| D10 | Quan sát sau release | Không có spike lỗi khởi tạo, 5xx, latency hoặc restart ngoài dự kiến. |

Tránh chỉ dùng `GET /` hoặc `systemctl status` làm smoke test. Cần kiểm tra một endpoint **nằm trong context thật**, có khả năng phát hiện lỗi cần thiết. Readiness không nhất thiết là kiểm tra mọi downstream trong mọi lần gọi; thiết kế theo hợp đồng ứng dụng để tránh probe tạo tải không đáng có.

## 12. Bài tập và tiêu chí hoàn thành

### Bài tập 1 — Chọn phép kiểm tra tiếp theo

Hãy nêu một phép kiểm chứng phù hợp trước khi thay đổi:

1. Service active nhưng `ss` không thấy port 8080 do instance dự kiến mở.
2. ROOT trả 200, `/orders` trả 404, log có `One or more listeners failed to start`.
3. Request trực tiếp `/orders/api/health` trả 200, qua proxy trả 502.
4. Manager báo context running, request nghiệp vụ trả 500 cùng `NameNotFoundException: jdbc/OrdersDb`.
5. WAR mới đã được copy nhưng log của instance trên port 8080 không ghi sự kiện deploy.

Gợi ý: (1) đối chiếu connector và process-port; (2) đọc đầy đủ cause trong log webapp; (3) kiểm tra upstream, LB và tuyến proxy; (4) xác minh JNDI resource đúng context; (5) đối chiếu appBase, descriptor và `CATALINA_BASE`.

### Bài tập 2 — Viết runbook cho WAR của bạn

Điền bảng sau bằng dữ liệu staging hoặc môi trường lab:

| Dữ liệu | Cần ghi |
| --- | --- |
| Service, Java, Tomcat | Instance, PID, Java runtime và phiên bản container |
| Artifact | Tên WAR, version/checksum, nơi Tomcat đọc file |
| URL | Host, context, method, endpoint bảo đảm tồn tại |
| Kết quả | HTTP trực tiếp, qua proxy, trên từng node |
| Log lỗi | Timestamp, nguồn log, exception và root cause |
| Phân loại | Lỗi process/connector, deploy, readiness hay routing |
| Bản sửa | Thay đổi có bằng chứng và kế hoạch rollback |
| Xác minh | Context running, API hoạt động, chỉ số ổn định |

Không lưu cookie phiên, password, token hoặc secret vào báo cáo chẩn đoán. Dùng request ID hoặc correlation ID an toàn để liên kết bằng chứng.

**Đạt yêu cầu bài học** khi bạn chỉ ra được vì sao Tomcat còn sống trong lúc WAR không start, xác định chính xác nguyên nhân ở tầng nào, áp dụng bản sửa nhỏ nhất có thể kiểm chứng, và chứng minh ứng dụng đã phục vụ lại qua context, API và tuyến truy cập đúng thiết kế.

