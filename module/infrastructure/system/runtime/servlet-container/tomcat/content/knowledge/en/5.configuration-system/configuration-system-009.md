# Thứ tự áp dụng cấu hình theo phạm vi máy chủ và ứng dụng

## 1. Vì sao phải hiểu phạm vi cấu hình?

Tomcat có nhiều lớp cấu hình vì một tiến trình có thể phục vụ nhiều Connector, virtual host và ứng dụng web. Một số thiết lập áp dụng cho toàn bộ JVM hoặc máy chủ; một số chỉ áp dụng cho một Connector, Host hay Context; một số khác thuộc riêng ứng dụng Java. Khi đặt cùng một giá trị ở nhiều nơi, kết quả phụ thuộc vào loại cấu hình và quy tắc hợp nhất của thành phần đó.

Ví dụ, `maxThreads` là giới hạn luồng xử lý của Connector hoặc Executor, còn `session-timeout` trong `WEB-INF/web.xml` là cấu hình phiên của một ứng dụng web. Đặt `session-timeout` trong `server.xml` không biến nó thành cấu hình session cho mọi ứng dụng; hai thuộc tính thuộc hai tầng khác nhau.

Mục tiêu khi thiết kế cấu hình là biết rõ:

- Ai sở hữu thiết lập: JVM, Tomcat Server, Connector, Host, Context hay ứng dụng?
- Thiết lập được đọc lúc khởi động JVM, lúc khởi động Tomcat, lúc deploy ứng dụng hay trong từng request?
- Khi có nhiều nguồn, chúng được kế thừa, hợp nhất, ghi đè hay chỉ một nguồn được chọn?
- Thay đổi có cần restart JVM, reload Context hay chỉ cập nhật cấu hình ứng dụng?

Không có một thứ tự ghi đè duy nhất áp dụng cho mọi file cấu hình. Cần phân biệt các lớp cấu hình của Tomcat với cơ chế cấu hình riêng mà ứng dụng Java sử dụng.

## 2. Cây phạm vi cấu hình của Tomcat

Có thể hình dung phạm vi từ rộng đến hẹp như sau:

```text
JVM / process environment
└── Tomcat Server (CATALINA_BASE/conf)
    └── Service
        ├── Connector (HTTP, HTTPS, AJP...)
        └── Engine
            └── Host
                └── Context (một ứng dụng web)
                    ├── Servlet / Filter / Listener
                    └── Cấu hình riêng của ứng dụng
```

| Phạm vi | Nguồn cấu hình tiêu biểu | Ví dụ thiết lập |
|---|---|---|
| JVM và tiến trình | Environment, `setenv.sh`/`setenv.bat`, tham số Java, system properties | Heap, GC, encoding, truststore, logging JVM, system properties |
| Tomcat Server | `conf/server.xml`, `conf/catalina.properties`, `conf/logging.properties` | Server, Service, GlobalNamingResources, class loader chung, logging Tomcat |
| Connector | Phần tử `Connector` trong `server.xml` | Port, bind address, TLS, timeout, maxConnections, protocol |
| Engine | Phần tử `Engine` trong `server.xml` | defaultHost, Realm/Valve ở cấp Engine |
| Host | Phần tử `Host`, HostConfig và thư mục cấu hình Host | Tên miền, Alias, appBase, deploy policy, access log theo Host |
| Context | Context descriptor và cấu hình Context | docBase, Resource, session manager, Loader, Valve, cookie/session context |
| Ứng dụng web | `WEB-INF/web.xml`, `web-fragment.xml`, annotation và code khởi tạo | Servlet, Filter, Listener, security constraint, session timeout |
| Logic ứng dụng | File properties/YAML, environment, secret store hoặc config service do ứng dụng tích hợp | URL dịch vụ, feature flag, cấu hình nghiệp vụ |

Đây là bản đồ phạm vi để tìm đúng nơi cấu hình. Nó không có nghĩa tất cả giá trị ở tầng trên tự động được truyền xuống và có thể bị tầng dưới ghi đè. Ví dụ, một ứng dụng không thể dùng `web.xml` để đổi cổng lắng nghe của Connector; một Context không thể tự thay heap của JVM.

## 3. JVM và cấu hình tiến trình

Trước khi Tomcat đọc `server.xml`, JVM đã được khởi chạy với một môi trường và tập tham số nhất định. Những giá trị thường gặp gồm:

- `CATALINA_HOME`: thư mục cài đặt Tomcat.
- `CATALINA_BASE`: thư mục cấu hình và dữ liệu của instance.
- `JAVA_HOME` hoặc `JRE_HOME`: vị trí Java runtime được script sử dụng.
- `CATALINA_OPTS` và `JAVA_OPTS`: tham số JVM do script Tomcat nhận.
- System properties truyền qua `-Dname=value`, ví dụ `-Duser.timezone=UTC`.

Ví dụ file `setenv.sh` trong `CATALINA_BASE/bin`:

```bash
#!/bin/sh
CATALINA_OPTS="${CATALINA_OPTS} -Xms512m -Xmx2g -Duser.timezone=UTC"
export CATALINA_OPTS
```

Trên Windows, có thể dùng `setenv.bat` trong thư mục `bin` của base:

```bat
set "CATALINA_OPTS=%CATALINA_OPTS% -Xms512m -Xmx2g -Duser.timezone=UTC"
```

`CATALINA_OPTS` dành cho JVM chạy Tomcat; `JAVA_OPTS` được script dùng cho nhiều lệnh Java hơn, kể cả một số lệnh quản trị. Hãy chọn biến đúng mục đích và tránh khai báo lặp cùng tham số ở cả service manager, `setenv` và môi trường shell.

System property có thể được Tomcat hoặc ứng dụng đọc, nhưng không phải mọi system property đều là cấu hình Tomcat. Chẳng hạn, `-Dapp.mode=production` chỉ có ý nghĩa nếu ứng dụng hoặc thư viện thực sự đọc property đó. Tomcat không tự hiểu một property tùy ý và biến nó thành cấu hình nghiệp vụ.

Các giá trị JVM được xác định khi tiến trình khởi động. Đổi heap hoặc system property thường cần restart JVM; reload một Context không thay đổi được heap của tiến trình đang chạy. Với nhiều Tomcat instance, mỗi tiến trình có thể nhận JVM options riêng thông qua service hoặc `setenv` của `CATALINA_BASE` tương ứng.

## 4. server.xml và phạm vi máy chủ

`$CATALINA_BASE/conf/server.xml` là cấu hình chính để dựng cây thành phần Catalina. File này khai báo `Server`, `Service`, `Connector`, `Engine`, `Host` và một số tài nguyên cấp máy chủ.

Ví dụ rút gọn:

```xml
<Server port="8005" shutdown="SHUTDOWN">
    <GlobalNamingResources>
        <Resource
            name="shared/Directory"
            auth="Container"
            type="javax.sql.DataSource"
            factory="org.apache.tomcat.jdbc.pool.DataSourceFactory"
            driverClassName="org.postgresql.Driver"
            url="jdbc:postgresql://db.internal:5432/shared"
            username="tomcat_app"
            password="${db.password}" />
    </GlobalNamingResources>

    <Service name="Catalina">
        <Connector port="8080"
                   protocol="org.apache.coyote.http11.Http11NioProtocol" />
        <Engine name="Catalina" defaultHost="app.example.com">
            <Host name="app.example.com" appBase="webapps" />
        </Engine>
    </Service>
</Server>
```

Đây là ví dụ cấu trúc để minh họa phạm vi, không phải cấu hình hoàn chỉnh có thể sao chép nguyên trạng. Placeholder `${db.password}` chỉ hoạt động khi cơ chế property replacement đã được cấu hình phù hợp và property được cung cấp an toàn; không nên ghi mật khẩu thật vào `server.xml` trong repository.

Các thiết lập cấp Server/Service/Connector ảnh hưởng đến nhiều ứng dụng đi qua cùng thành phần. Ví dụ, đổi cổng Connector tác động đến mọi Host và Context nhận request qua Connector đó. Đổi `defaultHost` tác động đến cách Engine định tuyến các request không khớp tên Host. Đây là lý do các thiết lập dùng chung cần được quản lý tập trung và thay đổi có kiểm soát.

Không nên nhồi mọi cấu hình ứng dụng vào `server.xml`. Dù Tomcat cho phép khai báo Context bên trong Host trong một số cấu hình, việc quản lý Context qua descriptor riêng thường rõ ràng hơn và phù hợp với cơ chế deploy/redeploy tự động. `server.xml` nên giữ các thành phần cấp máy chủ và những cấu hình thật sự cần thiết ở phạm vi đó.

## 5. Cấu hình mặc định và cấu hình riêng của Context

Context là ranh giới cấu hình của một ứng dụng web. Tomcat hỗ trợ các lớp Context descriptor để đặt giá trị mặc định cho mọi ứng dụng, mặc định cho một Host và giá trị riêng cho một ứng dụng.

Các vị trí thường gặp:

| Vị trí | Phạm vi |
|---|---|
| `$CATALINA_BASE/conf/context.xml` | Cấu hình Context mặc định áp dụng cho các ứng dụng trong instance. |
| `$CATALINA_BASE/conf/<engine>/<host>/context.xml.default` | Cấu hình Context mặc định cho các ứng dụng thuộc Host tương ứng. |
| `$CATALINA_BASE/conf/<engine>/<host>/<context>.xml` | Context descriptor bên ngoài cho một ứng dụng cụ thể. |
| `META-INF/context.xml` trong ứng dụng | Context descriptor được đóng gói cùng ứng dụng; việc chấp nhận phụ thuộc cấu hình triển khai như `deployXML`. |

Ví dụ, nếu Engine tên `Catalina`, Host tên `app.example.com`, Context `/orders`, descriptor bên ngoài thường nằm tại:

```text
$CATALINA_BASE/conf/Catalina/app.example.com/orders.xml
```

Tomcat áp dụng cấu hình mặc định toàn instance, cấu hình mặc định của Host và cấu hình dành riêng cho Context theo cơ chế nạp Context. Cấu hình riêng được dùng để điều chỉnh ứng dụng cụ thể so với các giá trị mặc định. Khi có Context descriptor bên ngoài cho ứng dụng, nó được ưu tiên so với descriptor `META-INF/context.xml` đóng gói trong ứng dụng. Chi tiết triển khai còn phụ thuộc phiên bản và chính sách `deployXML`; hãy kiểm tra tài liệu đúng phiên bản đang chạy.

Ví dụ cấu hình mặc định trong `conf/context.xml` có thể đặt một Valve hoặc chính sách tài nguyên áp dụng chung. Một ứng dụng đặc biệt có thể có descriptor riêng để cấu hình `docBase`, `Resources` hoặc `Manager`. Chỉ đặt giá trị dùng chung ở lớp mặc định khi mọi ứng dụng thực sự có thể tuân theo cùng chính sách.

Không sao chép nguyên một Context descriptor hoàn chỉnh vào nhiều vị trí mà không hiểu cách Tomcat kết hợp chúng. Một số thành phần là danh sách, một số là thuộc tính đơn, và một số thành phần con có quy tắc thay thế riêng. Hãy coi descriptor mặc định là lớp cấu hình nền và descriptor riêng là lớp tùy chỉnh theo tài liệu Tomcat, sau đó xác minh cấu hình thực tế sau deploy.

## 6. web.xml, web-fragment.xml và annotation

Sau khi Context được tạo, Tomcat xây dựng cấu hình triển khai web từ descriptor và metadata của ứng dụng. Các nguồn thường gặp gồm:

- `$CATALINA_BASE/conf/web.xml`: descriptor mặc định của Tomcat, cung cấp cấu hình nền cho các ứng dụng.
- `WEB-INF/web.xml`: descriptor triển khai của chính ứng dụng.
- `META-INF/web-fragment.xml`: descriptor của thư viện nằm trong `WEB-INF/lib`.
- Annotation như `@WebServlet`, `@WebFilter`, `@WebListener` nếu annotation scanning được bật.
- Đăng ký bằng API trong `ServletContainerInitializer`, `ServletContextListener` hoặc `ServletContext` khi khởi tạo ứng dụng.

`conf/web.xml` cung cấp các khai báo mặc định của Tomcat. `WEB-INF/web.xml` khai báo cấu hình của ứng dụng và được hợp nhất với cấu hình mặc định theo quy tắc Servlet deployment. Khi các giá trị mặc định có thể được ứng dụng ghi đè, descriptor ứng dụng là nơi thể hiện lựa chọn riêng. Tuy nhiên, không phải mọi phần tử đều là một cặp key-value có thể ghi đè; một số khai báo được hợp nhất, một số xung đột khiến ứng dụng không deploy được.

Ví dụ `WEB-INF/web.xml`:

```xml
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="https://jakarta.ee/xml/ns/jakartaee
                             https://jakarta.ee/xml/ns/jakartaee/web-app_6_0.xsd"
         version="6.0">
    <session-config>
        <session-timeout>30</session-timeout>
    </session-config>

    <servlet>
        <servlet-name>health</servlet-name>
        <servlet-class>com.example.HealthServlet</servlet-class>
    </servlet>
    <servlet-mapping>
        <servlet-name>health</servlet-name>
        <url-pattern>/health</url-pattern>
    </servlet-mapping>
</web-app>
```

Ví dụ dùng namespace Jakarta Servlet 6.0; ứng dụng chạy trên Tomcat 9 hoặc Servlet API cũ cần namespace/schema `javax` tương ứng. Không trộn `javax.servlet` và `jakarta.servlet` trong cùng một ứng dụng vì đây là hai namespace API khác nhau.

Các `web-fragment.xml` có thể được ghép vào cấu hình ứng dụng. Thứ tự ghép có thể được điều khiển bằng `<absolute-ordering>` trong `web.xml` hoặc `<ordering>` trong fragment. Annotation scanning và fragment processing cũng có thể bị ảnh hưởng bởi `metadata-complete` và các thiết lập triển khai. Vì thế, thứ tự không nên được suy luận chỉ từ vị trí file hoặc thời điểm thư viện xuất hiện trong classpath.

Khi cùng một servlet/filter được khai báo bằng nhiều cơ chế, cần kiểm tra quy tắc hợp nhất, tên định danh, URL mapping và thứ tự filter. Cấu hình xung đột có thể khiến Tomcat từ chối deploy hoặc khiến ứng dụng hoạt động khác dự kiến. Nên chọn một nguồn khai báo chính cho từng thành phần để dễ bảo trì.

## 7. Cấu hình tài nguyên JNDI ở cấp toàn cục và ứng dụng

JNDI là ví dụ rõ về cấu hình theo phạm vi. Tomcat có thể khai báo tài nguyên dùng chung trong `<GlobalNamingResources>` của `server.xml`, rồi cho từng Context tham chiếu bằng `ResourceLink`. Ứng dụng khai báo nhu cầu sử dụng tài nguyên trong `web.xml` qua `resource-ref`.

Khai báo resource toàn cục (được giản lược):

```xml
<GlobalNamingResources>
    <Resource
        name="jdbc/MainDatabase"
        auth="Container"
        type="javax.sql.DataSource"
        factory="org.apache.tomcat.jdbc.pool.DataSourceFactory"
        driverClassName="org.postgresql.Driver"
        url="jdbc:postgresql://db.internal:5432/main"
        username="app_user"
        password="${db.password}" />
</GlobalNamingResources>
```

Liên kết resource vào Context trong Context descriptor:

```xml
<Context>
    <ResourceLink
        name="jdbc/MainDatabase"
        global="jdbc/MainDatabase"
        type="javax.sql.DataSource" />
</Context>
```

Khai báo tham chiếu trong `WEB-INF/web.xml`:

```xml
<resource-ref>
    <description>Main application database</description>
    <res-ref-name>jdbc/MainDatabase</res-ref-name>
    <res-type>javax.sql.DataSource</res-type>
    <res-auth>Container</res-auth>
</resource-ref>
```

`GlobalNamingResources` định nghĩa tài nguyên ở phạm vi Server. `ResourceLink` đưa tài nguyên đó vào namespace JNDI của Context; `resource-ref` mô tả dependency mà ứng dụng cần. Ba phần có vai trò khác nhau, không phải ba bản khai báo trùng lặp. Nếu mỗi ứng dụng cần datasource, credential hoặc pool khác nhau, có thể định nghĩa Resource riêng theo Context thay vì dùng một resource toàn cục.

Không nên chia sẻ một datasource toàn cục giữa các ứng dụng nếu chúng cần quyền database khác nhau hoặc chính sách pool riêng. Resource dùng chung làm giảm trùng lặp nhưng cũng tạo phạm vi ảnh hưởng rộng hơn khi đổi credential, pool size hoặc endpoint database.

## 8. Cấu hình của ứng dụng Java nằm ngoài cấu hình Tomcat

Tomcat quản lý container và môi trường thực thi Servlet. Các giá trị nghiệp vụ như endpoint dịch vụ thanh toán, feature flag, giới hạn đơn hàng hay khóa tích hợp thường do chính ứng dụng hoặc framework quản lý.

Một ứng dụng Spring Boot chạy trên Tomcat embedded có thể dùng quy tắc property source của Spring Boot. Một ứng dụng WAR chạy trên Tomcat external có thể đọc environment variable, system property, file cấu hình riêng hoặc secret store thông qua framework. Thứ tự ưu tiên giữa các nguồn này là quy tắc của framework/ứng dụng, không phải thứ tự cấu hình Context của Tomcat.

Ví dụ một ứng dụng có thể đọc endpoint từ environment variable:

```java
String paymentUrl = System.getenv("PAYMENT_SERVICE_URL");
if (paymentUrl == null || paymentUrl.isBlank()) {
    throw new IllegalStateException("PAYMENT_SERVICE_URL is required");
}
```

Trong ví dụ này, Tomcat chỉ truyền môi trường tiến trình cho JVM. Chính code ứng dụng quyết định đọc biến, kiểm tra giá trị và xử lý khi thiếu. Nếu nhiều ứng dụng chạy trong cùng một Tomcat process, environment variable và system property cấp JVM thường được chia sẻ giữa các Context; không dùng chúng để chứa secret khác nhau cho từng ứng dụng nếu không có cơ chế cô lập thích hợp.

Nếu cần giá trị riêng theo ứng dụng, hãy đặt trong secret/config store có phân quyền theo service identity hoặc dùng cơ chế cấu hình riêng của ứng dụng. Tránh ghi mật khẩu, token và private key trực tiếp vào Git, file cấu hình đọc được bởi nhiều ứng dụng hoặc command line có thể bị lộ qua process listing.

## 9. Cách xác định thay đổi cần reload hay restart

Không phải thay đổi cấu hình nào cũng có cùng phạm vi tác động. Bảng sau là hướng dẫn vận hành tổng quát; hành vi chính xác phụ thuộc thành phần và phiên bản Tomcat:

| Thay đổi | Phạm vi tác động thường gặp | Hành động thường cần |
|---|---|---|
| Heap, GC, JVM system property, Java runtime | Toàn bộ JVM | Restart tiến trình Tomcat. |
| `server.xml` như Connector port, protocol, Engine/Host | Server hoặc Service liên quan | Thường cần restart Tomcat để dựng lại cây thành phần và socket. |
| `catalina.properties`, class loader dùng chung, logging bootstrap | JVM/Tomcat process | Thường cần restart để nạp lại cấu hình bootstrap. |
| Context descriptor | Một ứng dụng web | Reload/redeploy Context theo cơ chế triển khai và thuộc tính liên quan. |
| `WEB-INF/web.xml`, thư viện hoặc WAR | Một ứng dụng web | Redeploy/reload ứng dụng; cần kiểm tra session và request đang chạy. |
| File cấu hình nghiệp vụ được ứng dụng đọc động | Ứng dụng | Có thể không cần reload nếu ứng dụng hỗ trợ refresh; nếu không thì restart/reload theo thiết kế ứng dụng. |

Reload Context không giống restart JVM. Reload thường hủy và tạo lại trạng thái ứng dụng, classloader và một số tài nguyên Context; session trong bộ nhớ có thể mất tùy cấu hình và cơ chế persistence. Restart JVM tác động đến toàn bộ Host và Context trong instance. Hãy chọn thao tác nhỏ nhất đáp ứng thay đổi, nhưng phải xác minh ứng dụng đã nạp giá trị mới.

Không sửa `server.xml` rồi giả định Tomcat tự nhận cấu hình ngay lập tức. Với nhiều thành phần cấp Server, cần lên kế hoạch restart và kiểm tra Connector đã bind cổng mới. Tương tự, cập nhật một WAR không đảm bảo ứng dụng đã redeploy nếu `autoDeploy` tắt hoặc quy trình triển khai không kích hoạt reload.

## 10. Ví dụ: thiết lập timeout session ở từng phạm vi

Giả sử Tomcat có hai ứng dụng `/shop` và `/admin`. Có thể đặt cấu hình session mặc định trong `conf/web.xml`, sau đó khai báo giá trị cụ thể cho từng ứng dụng trong `WEB-INF/web.xml`:

```xml
<!-- WEB-INF/web.xml của ứng dụng shop -->
<session-config>
    <session-timeout>30</session-timeout>
</session-config>
```

```xml
<!-- WEB-INF/web.xml của ứng dụng admin -->
<session-config>
    <session-timeout>15</session-timeout>
</session-config>
```

Giá trị timeout trong descriptor được tính bằng phút. Hai ứng dụng có thể có chính sách session khác nhau dù chạy cùng Host và Connector. Nếu không khai báo ở ứng dụng, cấu hình mặc định của container có thể được sử dụng theo quy tắc descriptor. Khi cần cấu hình động, ứng dụng có thể dùng API Servlet phù hợp trong giai đoạn khởi tạo, nhưng cần tránh nhiều nơi cùng thay đổi cùng một thuộc tính khiến kết quả khó dự đoán.

Ví dụ này cũng cho thấy phạm vi cấu hình: Connector điều khiển kết nối HTTP; Context chứa session manager/cấu hình phiên của ứng dụng; `web.xml` khai báo session timeout theo ứng dụng. Không dùng `keepAliveTimeout` của Connector để thay thế `session-timeout`.

## 11. Quy trình tìm nguồn của một giá trị cấu hình

Khi một giá trị không đúng như mong đợi, hãy truy ngược từ thành phần sử dụng nó:

1. Xác định tên chính xác của thuộc tính và thành phần đọc thuộc tính đó. Ví dụ `maxThreads`, `session-timeout` và `spring.datasource.url` thuộc ba cơ chế khác nhau.
2. Xác định phạm vi: JVM, Server, Connector, Engine, Host, Context hay ứng dụng.
3. Liệt kê các nguồn hợp lệ của thuộc tính trong đúng phiên bản Tomcat/framework.
4. Kiểm tra giá trị mặc định, cấu hình được kế thừa và cấu hình riêng của ứng dụng; chú ý cơ chế merge hoặc override của từng nguồn.
5. Kiểm tra biến môi trường và system property của đúng tiến trình Java, không chỉ terminal đang mở.
6. Kiểm tra log startup/deploy, JMX hoặc endpoint chẩn đoán để xác nhận giá trị thực tế.
7. Thực hiện reload/redeploy/restart đúng phạm vi rồi kiểm tra lại hành vi.

Ví dụ, nếu datasource của `/orders` vẫn kết nối database cũ, cần kiểm tra Context descriptor và ResourceLink của chính ứng dụng, resource toàn cục, property replacement và credential được cung cấp cho tiến trình. Sửa `server.xml` ở một thuộc tính không liên quan hoặc chỉ reload một ứng dụng khác sẽ không giải quyết được nguyên nhân.

Một số nguồn hữu ích khi điều tra:

- Log `catalina` và log triển khai để biết descriptor nào được nạp, Context nào deploy thất bại.
- JMX để xem thuộc tính runtime của Connector, ThreadPool, Manager hoặc DataSource pool nếu component hỗ trợ.
- Access log và log ứng dụng để xác định request thực sự đi qua Host/Context nào.
- Process manager và thông tin tiến trình để xác nhận Java executable, JVM arguments và environment đã được cấp.

## 12. Lỗi thường gặp khi tổ chức cấu hình nhiều tầng

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Đổi `server.xml` nhưng cổng vẫn cũ | Tomcat chưa restart hoặc đang chạy bằng `CATALINA_BASE` khác. | Xác nhận base của tiến trình, restart đúng instance và kiểm tra socket. |
| Một ứng dụng có timeout session khác ứng dụng còn lại | `WEB-INF/web.xml` hoặc cấu hình khởi tạo ứng dụng khai báo giá trị riêng. | Kiểm tra descriptor và code khởi tạo của đúng Context. |
| Context không nhận ResourceLink | Tên JNDI toàn cục và tên local không khớp, Resource chưa được tạo hoặc descriptor không được nạp. | Đối chiếu `GlobalNamingResources`, `ResourceLink`, `resource-ref` và log deploy. |
| Ứng dụng không đọc được system property | Property chưa truyền vào đúng JVM hoặc code đọc sai key. | Kiểm tra JVM arguments của tiến trình và nơi ứng dụng truy cập property. |
| Thay đổi `WEB-INF/web.xml` không có hiệu lực | Ứng dụng chưa redeploy hoặc file được đóng gói trong WAR khác với file đã sửa. | Kiểm tra artifact thực tế và log reload/deploy. |
| Một thay đổi ảnh hưởng tất cả ứng dụng | Thiết lập được đặt ở JVM, Server, Connector hoặc cấu hình mặc định toàn instance. | Xác định lại phạm vi và chuyển cấu hình xuống Context/app nếu thuộc riêng một ứng dụng. |
| Hai file cùng khai báo một giá trị nhưng kết quả khó hiểu | Cơ chế merge khác nhau theo loại descriptor hoặc có nguồn cấu hình động. | Kiểm tra quy tắc cụ thể, loại bỏ khai báo dư và quan sát giá trị runtime. |

Không nên xử lý xung đột bằng cách thêm một bản khai báo thứ ba vào một file khác. Trước tiên phải tìm thành phần thực sự đọc giá trị, hiểu quy tắc hợp nhất của nó và loại bỏ nguồn cấu hình không còn cần thiết.

## 13. Checklist quản lý cấu hình production

- Ghi rõ phạm vi của từng thuộc tính: JVM, Server, Connector, Host, Context hay ứng dụng.
- Quản lý `CATALINA_BASE` riêng cho từng Tomcat instance và lưu cấu hình theo môi trường.
- Đặt thiết lập cấp máy chủ trong `server.xml` và file cấu hình Tomcat tương ứng; không đưa cấu hình nghiệp vụ vào đó.
- Dùng Context descriptor cho tài nguyên và chính sách ở phạm vi ứng dụng.
- Dùng `WEB-INF/web.xml`, fragment và annotation cho thành phần Servlet theo quy tắc Servlet deployment.
- Xác định rõ cấu hình mặc định và cấu hình riêng; tránh khai báo trùng không có chủ đích.
- Quản lý secret bằng secret store hoặc cơ chế bảo vệ phù hợp; không commit credential thật.
- Kiểm tra tương thích `javax`/`jakarta` và schema descriptor theo phiên bản Tomcat.
- Ghi nhận thay đổi nào cần reload Context, redeploy ứng dụng hay restart JVM.
- Sau thay đổi, xác minh giá trị runtime bằng log, JMX, process arguments và request thực tế.
- Lưu version, owner, môi trường và lịch sử thay đổi của cấu hình để có thể rollback.

Thứ tự áp dụng cấu hình trong Tomcat được quyết định theo phạm vi và cơ chế của từng loại thành phần. Khi tách rõ JVM, Server, Connector, Host, Context và cấu hình Servlet/ứng dụng, ta có thể đặt mỗi giá trị đúng nơi, dự đoán phạm vi ảnh hưởng và xác minh chính xác nguồn đang có hiệu lực.
