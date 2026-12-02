# server.xml và cấu hình cấu trúc máy chủ

Apache Tomcat dùng cấu hình XML để mô tả cấu trúc một máy chủ: tiến trình Server, các Service, Connector tiếp nhận kết nối, Engine định tuyến request và các Host đại diện cho máy chủ ảo. Mỗi Host có thể triển khai nhiều web application; từng ứng dụng có Context và các tài nguyên riêng.

File cấu hình trung tâm thường là CATALINA_BASE/conf/server.xml. Đây là nơi khai báo cấu trúc và thành phần ở cấp máy chủ. Hiểu đúng quan hệ giữa các phần tử giúp quản trị viên mở cổng mạng, bố trí virtual host, cấu hình thread pool, TLS, logging và tài nguyên dùng chung mà không vô tình làm ảnh hưởng các ứng dụng khác.

## 1. server.xml nằm ở đâu và có vai trò gì?

Tomcat sử dụng hai thư mục chính:

- CATALINA_HOME: nơi cài đặt bản phân phối Tomcat, chứa chương trình và thư viện nền tảng.
- CATALINA_BASE: nơi chứa cấu hình, log, ứng dụng và dữ liệu vận hành của một Tomcat instance.

File cấu hình chính thường nằm ở:

```text
$CATALINA_BASE/conf/server.xml
```

Nếu không đặt CATALINA_BASE riêng, Tomcat thường dùng CATALINA_HOME làm base. Khi chạy nhiều instance từ cùng một bản cài đặt, mỗi instance có CATALINA_BASE riêng và do đó có server.xml, cổng, log và thư mục ứng dụng riêng.

server.xml mô tả cấu trúc máy chủ và các thành phần dùng chung. Một số nội dung thường đặt ở đây:

- Các Listener theo dõi vòng đời khởi động và dừng máy chủ.
- GlobalNamingResources chứa tài nguyên JNDI ở phạm vi toàn Server.
- Service nhóm các Connector và một Engine.
- Connector cấu hình cổng, giao thức, TLS và giới hạn kết nối.
- Engine, Host và các thành phần quản lý request ở cấp container.
- Realm và Valve áp dụng xác thực, logging hoặc chính sách ở phạm vi container.

Cấu hình riêng cho một web application thường được quản lý bằng Context descriptor trong thư mục conf phù hợp hoặc bằng metadata của ứng dụng. Không nên biến server.xml thành nơi chứa toàn bộ cấu hình nghiệp vụ của từng ứng dụng.

## 2. Cấu trúc phân cấp của server.xml

Một server.xml thường có cấu trúc bao ngoài như sau:

```mermaid
flowchart TB
    SERVER["Server<br/>Vòng đời và shutdown"]
    LISTENER["Listener"]
    GLOBAL["GlobalNamingResources"]
    SERVICE["Service"]
    EXECUTOR["Executor (tùy chọn)"]
    CONNECTOR1["Connector HTTP"]
    CONNECTOR2["Connector HTTPS"]
    ENGINE["Engine"]
    REALM["Realm (tùy chọn)"]
    ENGINEVALVE["Engine Valve"]
    HOST1["Host A"]
    HOST2["Host B"]
    HOSTVALVE["Host Valve"]
    CONTEXT["Context / Web application"]
    WRAPPER["Wrapper / Servlet"]
    SERVER --> LISTENER
    SERVER --> GLOBAL
    SERVER --> SERVICE
    SERVICE --> EXECUTOR
    SERVICE --> CONNECTOR1
    SERVICE --> CONNECTOR2
    SERVICE --> ENGINE
    ENGINE --> REALM
    ENGINE --> ENGINEVALVE
    ENGINE --> HOST1
    ENGINE --> HOST2
    HOST1 --> HOSTVALVE
    HOST1 --> CONTEXT
    CONTEXT --> WRAPPER
```

Các quan hệ chính:

| Phần tử | Chứa hoặc liên kết với | Trách nhiệm |
|---|---|---|
| Server | Service, Listener, GlobalNamingResources | Đại diện cho một Tomcat server instance |
| Service | Connector, Engine, Executor | Nhóm điểm nhận kết nối với một Engine |
| Connector | Executor được tham chiếu | Nhận kết nối và chuyển request vào Engine |
| Engine | Host, Realm, Valve | Điều phối request đến virtual host |
| Host | Context, Valve, Realm | Quản lý các ứng dụng của một hostname |
| Context | Wrapper, Resource, Valve, Realm | Đại diện cho một web application |
| Wrapper | Servlet cụ thể | Quản lý một Servlet trong Context |

Một Server có thể có nhiều Service. Mỗi Service liên kết các Connector với một Engine. Engine là Container cấp cao nhất trong Service và thường có nhiều Host. Connector không chứa Engine; chúng cùng được khai báo bên trong Service.

## 3. Server: vòng đời và cổng shutdown

Phần tử Server là gốc của cấu hình Tomcat. Nó điều khiển vòng đời của instance và cung cấp cơ chế nhận lệnh shutdown qua cổng quản trị nội bộ.

Ví dụ cấu trúc:

```xml
<Server port="8005" shutdown="SHUTDOWN">
    <!-- Listener, GlobalNamingResources và Service -->
</Server>
```

Các thuộc tính thường gặp:

- port: cổng mà Tomcat lắng nghe lệnh shutdown. Giá trị âm -1 có thể được dùng để tắt cơ chế shutdown port theo phiên bản Tomcat hỗ trợ.
- shutdown: chuỗi lệnh dùng để yêu cầu Server dừng.
- address: địa chỉ bind cho shutdown port trong các phiên bản hỗ trợ thuộc tính này.

Shutdown port không phải HTTP Connector. Nó không phục vụ request của ứng dụng; nó là giao diện quản trị vòng đời. Không nên mở cổng này ra mạng không tin cậy. Nếu không cần cơ chế này, có thể cân nhắc vô hiệu hóa bằng cấu hình được phiên bản Tomcat hỗ trợ và dùng service manager để dừng tiến trình.

Listener thường được khai báo trực tiếp dưới Server để tham gia sự kiện vòng đời:

```xml
<Server port="-1">
    <Listener className="org.apache.catalina.startup.VersionLoggerListener" />
    <Listener className="org.apache.catalina.core.JreMemoryLeakPreventionListener" />
    <!-- Các thành phần cấp Server -->
</Server>
```

Tên lớp, vị trí và thuộc tính Listener cần đối chiếu với tài liệu của đúng phiên bản. Listener thường được Tomcat khởi tạo trong quá trình startup; một Listener cấu hình sai có thể làm quá trình khởi động thất bại.

## 4. Service: nhóm Connector và Engine

Service tạo mối liên hệ giữa các điểm nhận kết nối và một Engine. Ví dụ, một Service có thể có cả HTTP Connector và HTTPS Connector cùng chuyển request vào một Engine:

```xml
<Service name="Catalina">
    <Connector port="8080"
               protocol="HTTP/1.1"
               connectionTimeout="20000" />

    <Connector port="8443"
               protocol="org.apache.coyote.http11.Http11NioProtocol"
               SSLEnabled="true">
        <!-- SSLHostConfig -->
    </Connector>

    <Engine name="Catalina" defaultHost="localhost">
        <Host name="localhost" appBase="webapps" />
    </Engine>
</Service>
```

Thuộc tính name giúp định danh Service và có thể xuất hiện trong tên thành phần, log hoặc JMX. Nếu cần tách các nhóm cổng và cấu hình định tuyến độc lập, có thể khai báo nhiều Service, mỗi Service có Engine riêng.

Khi đọc cấu hình, hãy kiểm tra Connector thuộc Service nào. Một Connector đặt nhầm ngoài Service sẽ không tạo được cấu trúc hợp lệ. Cũng cần phân biệt tên Service với hostname mà client gửi trong HTTP Host header.

## 5. Executor và thread pool dùng chung

Executor là thread pool có thể được một hoặc nhiều Connector trong Service dùng chung. Cách này giúp quản lý số worker ở một nơi và điều tiết tài nguyên khi nhiều cổng cùng nhận request.

Ví dụ:

```xml
<Service name="Catalina">
    <Executor name="tomcatThreadPool"
              namePrefix="catalina-exec-"
              maxThreads="200"
              minSpareThreads="20" />

    <Connector port="8080"
               protocol="HTTP/1.1"
               executor="tomcatThreadPool"
               maxConnections="10000"
               acceptCount="100" />

    <Engine name="Catalina" defaultHost="localhost">
        <Host name="localhost" appBase="webapps" />
    </Engine>
</Service>
```

Một số điểm quan trọng:

- Executor phải được khai báo trong Service trước Connector tham chiếu đến nó.
- Thuộc tính executor trên Connector trỏ đến tên Executor.
- Khi Connector dùng Executor ngoài, giới hạn worker được điều khiển bởi Executor; không nên kỳ vọng maxThreads khai báo trực tiếp trên Connector sẽ điều khiển pool đó.
- maxThreads là giới hạn worker của pool; minSpareThreads là số thread nhàn rỗi tối thiểu được duy trì theo cấu hình.
- Thread pool không phải giới hạn số kết nối socket. Số kết nối và số request đang được xử lý là các đại lượng khác nhau.

Đặt maxThreads quá cao có thể làm tăng số native thread, thread stack và áp lực lên database pool. Đặt quá thấp có thể khiến request chờ dù CPU còn khả năng xử lý. Hãy điều chỉnh bằng số liệu latency, thread dump, CPU, thời gian chờ database và tải thử nghiệm.

## 6. Connector: cổng và giao thức kết nối

Connector là thành phần tiếp nhận kết nối mạng, xử lý giao thức và chuyển request đến Engine. Một Service có thể có nhiều Connector, chẳng hạn HTTP ở cổng 8080 và HTTPS ở cổng 8443.

Ví dụ HTTP:

```xml
<Connector
    address="0.0.0.0"
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    connectionTimeout="20000"
    maxConnections="10000"
    acceptCount="100" />
```

Các thuộc tính thường gặp:

| Thuộc tính | Ý nghĩa |
|---|---|
| port | Cổng TCP Connector lắng nghe |
| address | Địa chỉ IP/interface dùng để bind; nếu bỏ trống, hành vi bind phụ thuộc cấu hình và phiên bản |
| protocol | Giao thức và implementation Connector, ví dụ HTTP/1.1 NIO |
| connectionTimeout | Thời gian chờ ở một số giai đoạn đọc request/kết nối |
| maxConnections | Số kết nối đồng thời Connector quản lý |
| acceptCount | Độ dài hàng đợi kết nối khi Connector đã đạt giới hạn |
| redirectPort | Cổng HTTPS đích cho các yêu cầu bị ràng buộc transport CONFIDENTIAL |
| executor | Tên Executor dùng chung, nếu được cấu hình |

Các tham số này có quan hệ với nhau nhưng không thay thế nhau. maxConnections kiểm soát số kết nối Connector quản lý; maxThreads kiểm soát năng lực worker xử lý request khi dùng pool nội bộ; acceptCount liên quan đến hàng đợi kết nối chờ. Giá trị thực tế còn chịu giới hạn của OS, backlog socket, tài nguyên máy chủ và phiên bản Tomcat.

Nếu cần chỉ lắng nghe trên localhost hoặc một interface nội bộ, hãy đặt address phù hợp thay vì bind tất cả interface. Firewall và network policy vẫn cần được cấu hình ở tầng hạ tầng.

### HTTP và HTTPS

HTTP Connector có thể chuyển hướng một số request sang HTTPS thông qua redirectPort khi ứng dụng khai báo yêu cầu bảo mật cho tài nguyên. Thuộc tính redirectPort không tự động chuyển hướng mọi request HTTP.

Ví dụ cấu hình HTTPS dùng keystore:

```xml
<Connector
    port="8443"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    SSLEnabled="true">

    <SSLHostConfig>
        <Certificate
            certificateKeystoreFile="${catalina.base}/conf/localhost.p12"
            certificateKeystorePassword="${keystore.password}"
            type="RSA" />
    </SSLHostConfig>
</Connector>
```

Đây là ví dụ minh họa. keystore.password là system property cần được cung cấp an toàn khi khởi chạy; không nên lưu mật khẩu khóa riêng trực tiếp trong file cấu hình được quản lý bằng source control. Cần bảo đảm tiến trình Tomcat có quyền đọc keystore, certificate chain hợp lệ và hostname khớp chứng chỉ.

Nếu TLS kết thúc tại reverse proxy, Connector phía sau thường nhận HTTP nội bộ. Khi đó cần cấu hình proxy metadata và tin cậy đúng proxy để ứng dụng hiểu scheme, host và địa chỉ client. Không nên bật HTTPS trực tiếp chỉ vì có header X-Forwarded-Proto; phải xác định nơi thực sự thực hiện TLS.

### AJP Connector

AJP có thể được dùng khi kết nối Tomcat với một web server/proxy hỗ trợ giao thức AJP. Chỉ bật khi kiến trúc thực sự cần; giới hạn địa chỉ bind và network access, cấu hình secret theo phiên bản và bảo đảm chỉ proxy được tin cậy mới kết nối. Không phơi cổng AJP ra mạng công cộng.

## 7. Engine và Host: định tuyến đến ứng dụng

Engine là Container cấp cao nhất của Service. Thuộc tính defaultHost chỉ định Host mặc định khi request không khớp tên Host đã cấu hình theo quy tắc của Tomcat.

```xml
<Engine name="Catalina" defaultHost="shop.example.com">
    <Host name="shop.example.com"
          appBase="shop-apps"
          unpackWARs="true"
          autoDeploy="true">
        <Alias>www.shop.example.com</Alias>
    </Host>

    <Host name="admin.example.com"
          appBase="admin-apps"
          unpackWARs="true"
          autoDeploy="false" />
</Engine>
```

Host đại diện cho virtual host. Những thuộc tính thường dùng:

- name: tên hostname chính của Host.
- appBase: thư mục chứa ứng dụng được triển khai cho Host.
- unpackWARs: có giải nén WAR khi deploy hay không.
- autoDeploy: có theo dõi và triển khai ứng dụng khi Tomcat đang chạy hay không.
- deployOnStartup: có triển khai ứng dụng khi khởi động hay không.
- Alias: các hostname bổ sung được chấp nhận cho Host.

defaultHost phải trỏ đến một Host đã được khai báo. Tên Host cần phù hợp với hostname client gửi và DNS/reverse proxy đang sử dụng. Một Host có thể phục vụ nhiều Context; mỗi Context thường tương ứng một ứng dụng web hoặc một đường dẫn ứng dụng.

autoDeploy và deployOnStartup ảnh hưởng cách Tomcat phát hiện ứng dụng trong appBase. Trong môi trường production triển khai bất biến, cần lựa chọn cơ chế deploy rõ ràng để tránh file WAR hoặc thư mục ứng dụng bị thay đổi ngoài quy trình phát hành. Không nên bật/tắt các thuộc tính này mà chưa hiểu cách pipeline triển khai hiện tại hoạt động.

## 8. Context và cấu hình từng web application

Context là Container đại diện cho một web application. Nó quản lý classloader, tài nguyên, session, cấu hình ứng dụng và các Wrapper/Servlet bên trong.

Có thể cấu hình Context trong descriptor riêng dưới Host, thường theo cấu trúc:

```text
$CATALINA_BASE/conf/Catalina/localhost/orders.xml
```

Tên file descriptor thường xác định context path; ví dụ orders.xml tương ứng ứng dụng tại /orders. Một Context descriptor minh họa:

```xml
<Context reloadable="false">
    <WatchedResource>WEB-INF/web.xml</WatchedResource>

    <ResourceLink
        name="jdbc/OrdersDB"
        global="jdbc/OrdersDB"
        type="javax.sql.DataSource" />
</Context>
```

Context có thể được khai báo trong server.xml, nhưng việc nhúng nhiều cấu hình ứng dụng vào file này khiến quản trị khó mở rộng và thay đổi cấu hình ứng dụng thường đòi hỏi khởi động lại Server. Cách tổ chức bằng Context descriptor riêng thường dễ bảo trì hơn. Trước khi chọn cách khai báo, cần đối chiếu quy tắc deploy và context path của phiên bản Tomcat đang dùng.

Một số nội dung có thể nằm trong Context:

- Resource và ResourceLink cho JNDI.
- Realm hoặc Valve ở phạm vi ứng dụng.
- WatchedResource để theo dõi descriptor cần reload.
- Manager và cấu hình session.
- Loader và Resources cho việc nạp class/tài nguyên.
- Parameter, Environment và các cấu hình ứng dụng theo Servlet container.

Không nên khai báo một Context hai lần qua nhiều cơ chế deploy khác nhau. Trùng context path hoặc trùng docBase có thể tạo lỗi deploy, ứng dụng được chọn không như mong đợi hoặc log cảnh báo khó hiểu.

## 9. GlobalNamingResources, Realm và tài nguyên dùng chung

GlobalNamingResources là vùng khai báo tài nguyên JNDI ở phạm vi Server. Một ứng dụng có thể truy cập tài nguyên toàn cục thông qua ResourceLink trong Context.

Ví dụ khai báo tài nguyên toàn cục:

```xml
<Server port="-1">
    <GlobalNamingResources>
        <Resource
            name="jdbc/OrdersDB"
            auth="Container"
            type="javax.sql.DataSource"
            factory="org.apache.tomcat.jdbc.pool.DataSourceFactory"
            driverClassName="org.postgresql.Driver"
            url="jdbc:postgresql://db.internal:5432/orders"
            username="orders_app"
            password="${orders.db.password}"
            maxActive="50"
            maxIdle="10"
            maxWait="10000" />
    </GlobalNamingResources>

    <!-- Service -->
</Server>
```

Ví dụ trên minh họa cấu trúc Resource; factory, thuộc tính pool và kiểu API cần được xác minh theo phiên bản Tomcat, pool implementation và JDBC driver. Mật khẩu nên được cấp qua cơ chế bảo mật phù hợp, không commit vào repository.

Trong Context, ResourceLink ánh xạ tài nguyên toàn cục vào namespace của ứng dụng:

```xml
<Context>
    <ResourceLink
        name="jdbc/OrdersDB"
        global="jdbc/OrdersDB"
        type="javax.sql.DataSource" />
</Context>
```

Realm là thành phần xác thực và phân quyền ở tầng Container. Realm có thể được khai báo ở Engine, Host hoặc Context tùy phạm vi cần áp dụng. Ví dụ UserDatabaseRealm tham chiếu tài nguyên người dùng toàn cục. Cần phân biệt Realm của Tomcat với hệ thống đăng nhập do chính ứng dụng triển khai.

## 10. Ví dụ server.xml tổng hợp

Ví dụ sau kết hợp Listener, tài nguyên JNDI toàn cục, Executor, hai Connector, Engine, Realm và Host. Đây là cấu hình minh họa để đọc cấu trúc; hãy thay hostname, cổng, đường dẫn và bí mật bằng giá trị của môi trường.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<Server port="-1">

    <Listener className="org.apache.catalina.startup.VersionLoggerListener" />

    <GlobalNamingResources>
        <Resource
            name="UserDatabase"
            auth="Container"
            type="org.apache.catalina.UserDatabase"
            factory="org.apache.catalina.users.MemoryUserDatabaseFactory"
            pathname="conf/tomcat-users.xml" />
    </GlobalNamingResources>

    <Service name="Catalina">

        <Executor
            name="tomcatThreadPool"
            namePrefix="catalina-exec-"
            maxThreads="200"
            minSpareThreads="20" />

        <Connector
            port="8080"
            protocol="org.apache.coyote.http11.Http11NioProtocol"
            executor="tomcatThreadPool"
            connectionTimeout="20000"
            maxConnections="10000"
            acceptCount="100"
            redirectPort="8443" />

        <Connector
            port="8443"
            protocol="org.apache.coyote.http11.Http11NioProtocol"
            SSLEnabled="true">
            <SSLHostConfig>
                <Certificate
                    certificateKeystoreFile="${catalina.base}/conf/server.p12"
                    certificateKeystorePassword="${keystore.password}"
                    type="RSA" />
            </SSLHostConfig>
        </Connector>

        <Engine name="Catalina" defaultHost="app.example.com">

            <Realm
                className="org.apache.catalina.realm.UserDatabaseRealm"
                resourceName="UserDatabase" />

            <Host
                name="app.example.com"
                appBase="webapps"
                unpackWARs="true"
                autoDeploy="false"
                deployOnStartup="true">

                <Alias>www.app.example.com</Alias>

                <Valve
                    className="org.apache.catalina.valves.AccessLogValve"
                    directory="logs"
                    prefix="app_access_log"
                    suffix=".txt"
                    pattern="%h %t &quot;%r&quot; %s %b %D" />
            </Host>
        </Engine>
    </Service>
</Server>
```

Một số điều cần xác minh trước khi dùng ví dụ:

- Resource và Realm phải phù hợp với cơ chế xác thực thực tế.
- Connector HTTPS phải có keystore và mật khẩu được cung cấp qua cơ chế an toàn.
- Nếu dùng Executor riêng, hãy điều chỉnh pool tại Executor và đo tải thực tế.
- Host phải khớp defaultHost; DNS hoặc proxy phải định tuyến đúng hostname.
- appBase phải tồn tại, có quyền đọc phù hợp và chứa đúng artifact.
- autoDeploy=false là lựa chọn minh họa cho quy trình deploy có kiểm soát; cần bảo đảm ứng dụng đã được deploy theo cách khác trước khi phục vụ request.

## 11. Quy tắc tổ chức cấu hình và bảo trì

Cấu hình Tomcat nên được chia theo phạm vi để dễ hiểu và giảm rủi ro khi thay đổi:

| Phạm vi | Nơi cấu hình thường dùng | Ví dụ |
|---|---|---|
| Vòng đời Server | server.xml | Server, Listener |
| Kết nối và định tuyến | server.xml | Service, Connector, Engine, Host |
| Chính sách cấp Container | server.xml hoặc descriptor tương ứng | Valve, Realm |
| Tài nguyên JNDI dùng chung | server.xml | GlobalNamingResources |
| Cấu hình riêng ứng dụng | Context descriptor | ResourceLink, WatchedResource, Context |
| Metadata triển khai web | WAR | WEB-INF/web.xml, class và tài nguyên ứng dụng |
| Cấu hình ứng dụng | Theo cơ chế của ứng dụng | Environment, external config, secrets |

Một số nguyên tắc bảo trì:

- Giữ bản server.xml trong quản lý cấu hình có kiểm soát và lưu bản trước khi thay đổi.
- Không đưa mật khẩu database, private key hoặc secret trực tiếp vào Git.
- Sử dụng đường dẫn rõ ràng, kiểm tra cách Tomcat phân giải đường dẫn tương đối theo CATALINA_BASE.
- Đặt quyền file cấu hình và keystore theo nguyên tắc quyền tối thiểu.
- Giữ cổng shutdown và cổng quản trị nội bộ khỏi mạng không tin cậy.
- Chỉ bind Connector trên interface cần thiết; dùng firewall để giới hạn nguồn truy cập.
- Chỉ bật AJP khi có nhu cầu và giới hạn kết nối ở tầng mạng.
- Đồng bộ cấu hình giữa các instance theo quy trình phát hành, nhưng giữ riêng cổng, log và CATALINA_BASE.
- Đọc tài liệu đúng phiên bản Tomcat trước khi dùng thuộc tính mới hoặc chuyển đổi cấu hình.

## 12. Quy trình thay đổi server.xml an toàn

Thay đổi server.xml có thể ảnh hưởng toàn bộ Tomcat instance. Một lỗi nhỏ trong cấu trúc XML hoặc tên class có thể khiến server không khởi động, trong khi thay đổi Connector có thể làm gián đoạn toàn bộ lưu lượng trên cổng đó.

Quy trình đề xuất:

1. Xác định instance đang chạy, PID, CATALINA_HOME, CATALINA_BASE và đường dẫn server.xml thực tế.
2. Đọc cấu hình hiện tại và xác định phần tử cần thay đổi, Service/Connector/Engine/Host nào chịu ảnh hưởng.
3. Sao lưu file cấu hình và ghi lại giá trị trước thay đổi.
4. Chỉnh sửa một nhóm thuộc tính có mục tiêu rõ ràng; tránh đồng thời thay đổi cổng, thread pool, deploy và TLS nếu chưa có kế hoạch kiểm chứng.
5. Kiểm tra XML well-formed bằng parser phù hợp. Việc XML hợp lệ chưa đảm bảo Tomcat chấp nhận mọi class hoặc thuộc tính.
6. Khởi động/restart instance theo quy trình vận hành và đọc log startup để tìm lỗi parse, bind port, load class, deploy hoặc TLS.
7. Kiểm tra cổng đang lắng nghe, truy cập endpoint HTTP/HTTPS, hostname, certificate và access log.
8. Theo dõi thread pool, connection count, latency, error rate, heap và CPU sau thay đổi.
9. Nếu startup hoặc smoke test thất bại, phục hồi cấu hình đã sao lưu và xác minh instance hoạt động lại.

Không nên sửa trực tiếp cấu hình production mà không có cách quay lui. Với thay đổi cổng, cần kiểm tra firewall, load balancer, health check và service discovery cùng lúc.

## 13. Troubleshooting cấu hình cấu trúc máy chủ

| Triệu chứng | Nguyên nhân thường gặp | Hướng kiểm tra |
|---|---|---|
| Tomcat không khởi động và báo lỗi XML | Thẻ đóng thiếu, thuộc tính sai cú pháp, cấu trúc lồng nhau không hợp lệ | Đọc dòng lỗi trong catalina log, kiểm tra XML |
| Address already in use | Cổng Connector hoặc shutdown port đã được tiến trình khác sử dụng | Kiểm tra PID và listening socket, đổi cổng hoặc dừng tiến trình đúng |
| Không có request đến ứng dụng | Connector bind sai interface, firewall hoặc proxy routing sai | Kiểm tra địa chỉ bind, port, firewall, health check |
| Host mặc định không tồn tại | defaultHost không khớp Host name đã khai báo | Kiểm tra Engine và các Host |
| Ứng dụng không deploy | appBase, WAR, Context path hoặc quyền filesystem sai | Kiểm tra deploy log, artifact và quyền đọc/ghi |
| Không dùng được JNDI resource | Resource thiếu, ResourceLink sai tên hoặc factory/driver không nạp được | Kiểm tra GlobalNamingResources, Context descriptor và classpath |
| HTTPS không khởi động | Keystore sai, password thiếu, certificate không đọc được hoặc SSLHostConfig sai | Kiểm tra startup log, file, quyền và cấu hình chứng chỉ |
| Client IP luôn là IP proxy | Thiếu hoặc sai RemoteIpValve/proxy metadata | Xác minh header và proxy tin cậy |
| Thread pool bão hòa | Worker bị giữ bởi I/O, database hoặc lock | Lấy thread dump, đo dependency và kiểm tra Executor |
| Một instance ảnh hưởng instance khác | Dùng trùng cổng, thư mục base hoặc tài nguyên dùng chung không dự kiến | Kiểm tra từng CATALINA_BASE, port và process |

Khi lỗi xuất hiện sau khi sửa cấu hình, hãy đọc log startup đầu tiên có nguyên nhân gốc thay vì chỉ nhìn thông báo lỗi cuối cùng. Một lỗi class không tìm thấy có thể xuất phát từ thư viện thiếu; lỗi bind có thể là cổng đã bị chiếm; lỗi deploy có thể xuất phát từ ứng dụng chứ không phải cấu trúc Server.

## 14. Checklist cấu hình trước production

- [ ] Xác nhận đúng CATALINA_HOME, CATALINA_BASE và server.xml của instance.
- [ ] Kiểm tra quan hệ Server → Service → Connector/Engine → Host.
- [ ] Xác nhận defaultHost và hostname được proxy/DNS chuyển đến.
- [ ] Đặt địa chỉ bind và firewall theo phạm vi truy cập cần thiết.
- [ ] Đặt Executor, maxConnections và acceptCount dựa trên tải thử nghiệm.
- [ ] Kiểm tra shutdown port và AJP không bị phơi ra mạng không tin cậy.
- [ ] Xác minh TLS, certificate chain, hostname và quyền đọc keystore.
- [ ] Kiểm tra GlobalNamingResources, ResourceLink và connection pool.
- [ ] Tách cấu hình từng ứng dụng vào Context descriptor phù hợp.
- [ ] Bật access log và quản lý rotation, retention.
- [ ] Lưu bản cấu hình trước thay đổi và có quy trình rollback.
- [ ] Kiểm tra startup log, endpoint HTTP/HTTPS và metrics sau triển khai.

server.xml là bản mô tả cấu trúc của một Tomcat instance. Server quản lý vòng đời; Service nhóm Connector với Engine; Connector tiếp nhận kết nối; Engine định tuyến đến Host; Host quản lý các Context và ứng dụng. Khi đặt từng cấu hình đúng cấp và kiểm tra quan hệ giữa chúng, quản trị viên có thể mở rộng cấu trúc máy chủ, bảo vệ cổng kết nối và vận hành nhiều ứng dụng một cách có kiểm soát.
