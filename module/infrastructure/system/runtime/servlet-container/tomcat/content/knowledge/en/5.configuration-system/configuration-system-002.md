# context.xml và cấu hình ứng dụng web

Trong Apache Tomcat, cấu hình ứng dụng web được chia thành nhiều lớp. Một số cấu hình thuộc về toàn bộ server hoặc Host, một số thuộc riêng từng ứng dụng, và một số được khai báo trong chuẩn Servlet để mô tả servlet, filter, listener cùng các thành phần web của chính ứng dụng.

Hai tệp thường dễ nhầm lẫn là **context.xml** và **WEB-INF/web.xml**:

- **context.xml** là descriptor riêng của Tomcat. Nó cấu hình cách Tomcat triển khai và cung cấp tài nguyên cho một web application, chẳng hạn JNDI DataSource, Environment Entry, session manager hoặc các thiết lập Context.
- **WEB-INF/web.xml** là deployment descriptor theo chuẩn Servlet/Jakarta Servlet. Nó mô tả thành phần web và quy tắc xử lý của ứng dụng như servlet mapping, filter, listener, context parameter, session và security constraint.

Một ứng dụng có thể sử dụng cả hai. Tomcat đọc cấu hình Context để tạo môi trường triển khai, đồng thời kết hợp web.xml với annotation và web fragment để xây dựng cấu hình web hiệu lực. Đặt đúng cấu hình vào đúng lớp giúp ứng dụng dễ đóng gói, triển khai và vận hành trên nhiều môi trường.

## 1. Bức tranh các lớp cấu hình

Một Tomcat instance thường có nhiều nguồn cấu hình:

| Vị trí | Phạm vi | Nội dung thường đặt ở đó |
|---|---|---|
| CATALINA_BASE/conf/server.xml | Server, Service, Engine, Host và Connector | Cổng, địa chỉ bind, TLS Connector, Host, GlobalNamingResources |
| CATALINA_BASE/conf/context.xml | Mặc định cho các Context | Thiết lập Context dùng chung, tài nguyên hoặc watched resource mặc định |
| CATALINA_BASE/conf/[engine]/[host]/[app].xml | Một ứng dụng cụ thể trên một Host | Context descriptor bên ngoài, JNDI resource và thiết lập triển khai riêng |
| META-INF/context.xml trong ứng dụng | Ứng dụng được đóng gói | Context descriptor đi kèm WAR hoặc thư mục ứng dụng, nếu Host cho phép deploy |
| WEB-INF/web.xml | Một web application | Servlet, filter, listener, mapping, context parameter, session và security constraint |
| META-INF/web-fragment.xml bên trong JAR ở WEB-INF/lib | Phần cấu hình web do một thư viện cung cấp | Servlet/filter/listener và metadata do thư viện khai báo |

Đường dẫn trên dùng CATALINA_BASE, tức thư mục cấu hình và dữ liệu của instance đang chạy. Nếu CATALINA_HOME và CATALINA_BASE trùng nhau trong cài đặt đơn giản, các đường dẫn tương ứng nằm dưới cùng thư mục. Khi tách nhiều instance, mỗi CATALINA_BASE có thể có cấu hình Context riêng dù dùng chung bộ binary.

~~~mermaid
flowchart TD
    S[Tomcat instance] --> G[server.xml]
    S --> D[conf/context.xml]
    S --> H[Host configuration]
    H --> X[External app Context descriptor]
    H --> M[META-INF/context.xml]
    A[Web application] --> W[WEB-INF/web.xml]
    A --> F[web-fragment.xml]
    A --> N[Servlet annotations]
    G --> C[Connector / Engine / Host]
    D --> C
    X --> C
    M --> C
    W --> R[Effective Servlet configuration]
    F --> R
    N --> R
    C --> R
~~~

Sơ đồ mô tả các nguồn cấu hình và nơi chúng có tác động. Các nguồn không có cùng mục đích và không phải mọi file đều ghi đè lẫn nhau. Tomcat áp dụng quy tắc triển khai Context; Servlet container xây dựng cấu hình web hiệu lực từ deployment descriptor, web fragments và annotation theo quy định của phiên bản Servlet.

## 2. Context là gì?

Trong Tomcat, một **Context** đại diện cho một web application được triển khai bên trong một Host. Context quản lý đường dẫn ứng dụng, tài nguyên ứng dụng, classloader, session manager, naming environment và vòng đời triển khai của ứng dụng.

Ví dụ, một Host có thể chứa các ứng dụng:

| Context path | Ứng dụng |
|---|---|
| / | Ứng dụng ROOT |
| /orders | Hệ thống quản lý đơn hàng |
| /admin | Giao diện quản trị |
| /reports | Dịch vụ báo cáo |

Khi request đến Host, Tomcat chọn Context phù hợp với context path rồi tiếp tục ánh xạ URL tới servlet. Context path là một phần của URL bên ngoài ứng dụng; nó không phải tên package Java hay tên servlet.

Một Context thường có một descriptor riêng. Root element của descriptor là phần tử Context, trong đó có thể khai báo các thuộc tính và phần tử con mà Tomcat hỗ trợ. Không phải mọi phần tử bên trong Context đều là chuẩn Jakarta Servlet; nhiều cấu hình là đặc thù của Tomcat.

## 3. Các vị trí đặt context.xml

Tomcat hỗ trợ một số vị trí khác nhau cho Context descriptor. Cần chọn vị trí theo phạm vi và cách đóng gói mong muốn.

### 3.1. Cấu hình mặc định cho mọi ứng dụng

File:

~~~text
$CATALINA_BASE/conf/context.xml
~~~

Đây là cấu hình Context mặc định áp dụng cho các web application trên instance, trừ khi có thiết lập cụ thể khác. Nó phù hợp với các thiết lập chung thực sự cần dùng cho mọi ứng dụng, ví dụ một watched resource mặc định hoặc chính sách Context thống nhất.

Không nên đặt DataSource hoặc thông tin bí mật riêng của một ứng dụng vào file mặc định này. Mọi ứng dụng có thể kế thừa cấu hình chung, khiến phạm vi tài nguyên và quyền truy cập khó kiểm soát.

### 3.2. Descriptor bên ngoài cho từng ứng dụng

Tomcat hỗ trợ Context descriptor trong thư mục cấu hình của Host:

~~~text
$CATALINA_BASE/conf/<engine>/<host>/<app>.xml
~~~

Ví dụ với Engine tên Catalina và Host localhost:

~~~text
$CATALINA_BASE/conf/Catalina/localhost/orders.xml
~~~

Tên file thường quyết định context path. Ví dụ orders.xml tương ứng với /orders, còn ROOT.xml tương ứng với context root /. Các quy tắc tên file đặc biệt và parallel deployment cần được đối chiếu tài liệu đúng phiên bản.

Đây là vị trí hữu ích khi muốn tách cấu hình vận hành khỏi artifact ứng dụng. WAR có thể giữ nguyên giữa các môi trường trong khi descriptor bên ngoài cung cấp JDBC URL, tên JNDI hoặc đường dẫn dữ liệu phù hợp từng môi trường.

### 3.3. Descriptor đóng gói trong ứng dụng

Một ứng dụng có thể chứa:

~~~text
myapp/
  META-INF/
    context.xml
  WEB-INF/
    web.xml
    classes/
    lib/
~~~

Khi đóng gói WAR, META-INF/context.xml nằm ở cấp gốc của archive. Host của Tomcat có thuộc tính triển khai như deployXML để quyết định có đọc Context descriptor được đóng gói hay không. Chính sách này cần được kiểm tra trong cấu hình Host của môi trường.

Descriptor đi kèm ứng dụng giúp nhóm phát triển mô tả cấu hình Tomcat cần thiết cùng artifact. Tuy nhiên, nếu muốn giữ thông tin môi trường và bí mật bên ngoài WAR, nên dùng descriptor bên ngoài trong CATALINA_BASE/conf và quản lý quyền truy cập riêng.

Nếu có descriptor bên ngoài tương ứng trong thư mục cấu hình Host, Tomcat ưu tiên descriptor bên ngoài thay cho descriptor đóng gói trong ứng dụng theo quy tắc deploy của nó. Hành vi copy hoặc lưu descriptor đóng gói vào thư mục cấu hình còn phụ thuộc các thuộc tính triển khai như copyXML và phiên bản Tomcat.

### 3.4. Khai báo Context trong server.xml

Tomcat có thể khai báo phần tử Context bên trong Host trong server.xml, nhưng cách này thường không được khuyến nghị cho triển khai ứng dụng thông thường. server.xml là cấu hình lõi của server; lỗi XML hoặc lỗi Context có thể làm quá trình khởi động gặp sự cố, và việc deploy/undeploy ứng dụng kém linh hoạt hơn.

Ưu tiên dùng descriptor bên ngoài trong CATALINA_BASE/conf/[engine]/[host]/ hoặc META-INF/context.xml khi chính sách Host cho phép. Chỉ dùng Context trong server.xml khi có lý do vận hành rõ ràng và đã hiểu tác động của cách triển khai đó.

### 3.5. Không tự đặt path tùy tiện trong descriptor

Với Context descriptor dạng file riêng hoặc META-INF/context.xml, context path thường được suy ra từ tên file hoặc tên ứng dụng triển khai. Không nên thêm thuộc tính path vào các descriptor này theo thói quen. Thuộc tính path chủ yếu liên quan tới cách khai báo Context trực tiếp trong server.xml; cách dùng sai có thể gây xung đột hoặc bị Tomcat bỏ qua.

docBase cũng chỉ nên khai báo khi cần chỉ định vị trí ứng dụng khác với vị trí Tomcat tự suy ra trong appBase. Nếu ứng dụng đã được triển khai từ WAR hoặc thư mục trong appBase, tránh khai báo docBase trùng lặp không cần thiết.

## 4. Cấu trúc cơ bản của Context descriptor

Một descriptor có thể rất nhỏ:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<Context>
    <WatchedResource>WEB-INF/web.xml</WatchedResource>
</Context>
~~~

Root element là Context. Các thuộc tính và phần tử con được Tomcat diễn giải khi tạo web application. Một số ví dụ thường gặp:

| Cấu hình | Mục đích |
|---|---|
| docBase | Chỉ định vị trí ứng dụng khi cần khác vị trí mặc định |
| reloadable | Theo dõi thay đổi class/library để reload ứng dụng trong một số môi trường |
| crossContext | Cho phép Context truy cập Context khác qua ServletContext API theo cấu hình |
| WatchedResource | Khai báo file mà Tomcat theo dõi để phát hiện thay đổi và reload |
| Resource | Khai báo tài nguyên JNDI như DataSource |
| Environment | Khai báo Environment Entry trong naming context |
| ResourceLink | Liên kết tài nguyên toàn cục vào naming context của ứng dụng |
| Manager | Cấu hình thành phần quản lý session |
| CookieProcessor | Cấu hình cách xử lý cookie của Tomcat |

Các thuộc tính có thể thay đổi theo phiên bản và có thể tác động tới hiệu năng hoặc bảo mật. Chỉ bật chức năng khi ứng dụng có nhu cầu cụ thể.

### 4.1. reloadable và WatchedResource

reloadable="true" cho phép Tomcat theo dõi thay đổi ở một số thư mục class và thư viện của ứng dụng để tự reload Context. Tính năng này tiện trong phát triển, nhưng việc quét và reload có thể tạo overhead, gây gián đoạn request và làm lộ lỗi vòng đời nếu thư viện giữ tài nguyên ngoài container.

Trong production, thông thường nên đóng gói phiên bản artifact bất biến và triển khai lại có kiểm soát thay vì bật reloadable. WatchedResource có thể chỉ định các file cấu hình mà Tomcat cần theo dõi; ví dụ phổ biến là WEB-INF/web.xml.

### 4.2. crossContext

Theo mặc định, các web application được cô lập ở mức ServletContext. crossContext có thể cho phép một ứng dụng lấy ServletContext của ứng dụng khác trên cùng Host thông qua API tương ứng. Đây là một cơ chế tích hợp đặc thù, không nên bật rộng nếu không có yêu cầu rõ ràng.

Nếu hai ứng dụng cần trao đổi dữ liệu, thường nên cân nhắc API hoặc messaging rõ ràng, thay vì tạo phụ thuộc trực tiếp vào Context nội bộ của nhau. Điều này giúp deploy, mở rộng và thay đổi phiên bản độc lập hơn.

### 4.3. CookieProcessor và SameSite

Tomcat có thể cấu hình chính sách SameSite thông qua CookieProcessor ở cấp Context trên các phiên bản hỗ trợ thuộc tính này:

~~~xml
<Context>
    <CookieProcessor sameSiteCookies="lax" />
</Context>
~~~

Các giá trị thường được hỗ trợ gồm unset, none, lax và strict; cần kiểm tra tài liệu của đúng phiên bản Tomcat. SameSite=None thường phải đi cùng Secure để trình duyệt chấp nhận cookie trong ngữ cảnh cross-site. Chọn chính sách dựa trên luồng đăng nhập, SSO, iframe và điều hướng của ứng dụng; đặt Strict quá sớm có thể làm hỏng một số luồng xác thực hợp lệ.

## 5. Cấu hình WEB-INF/web.xml

WEB-INF/web.xml là deployment descriptor thuộc về web application. Nó mô tả các thành phần theo Servlet specification và được đóng gói cùng WAR. File này có thể khai báo servlet, filter, listener, URL mapping, context parameter, session timeout, welcome file, error page và security constraint.

Ví dụ dưới đây sử dụng namespace và phiên bản Jakarta Servlet 6.0. Chỉ dùng descriptor này khi Tomcat và ứng dụng mục tiêu hỗ trợ Servlet 6.0; với Tomcat/Servlet phiên bản khác, cần dùng schema và namespace tương ứng.

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="https://jakarta.ee/xml/ns/jakartaee https://jakarta.ee/xml/ns/jakartaee/web-app_6_0.xsd"
         version="6.0">

    <display-name>Orders Application</display-name>

    <context-param>
        <param-name>feature.readOnly</param-name>
        <param-value>false</param-value>
    </context-param>

    <filter>
        <filter-name>requestIdFilter</filter-name>
        <filter-class>com.example.web.RequestIdFilter</filter-class>
        <async-supported>true</async-supported>
    </filter>
    <filter-mapping>
        <filter-name>requestIdFilter</filter-name>
        <url-pattern>/*</url-pattern>
        <dispatcher>REQUEST</dispatcher>
        <dispatcher>ASYNC</dispatcher>
    </filter-mapping>

    <servlet>
        <servlet-name>healthServlet</servlet-name>
        <servlet-class>com.example.web.HealthServlet</servlet-class>
        <load-on-startup>1</load-on-startup>
    </servlet>
    <servlet-mapping>
        <servlet-name>healthServlet</servlet-name>
        <url-pattern>/health</url-pattern>
    </servlet-mapping>

    <session-config>
        <session-timeout>30</session-timeout>
        <cookie-config>
            <http-only>true</http-only>
            <secure>true</secure>
        </cookie-config>
        <tracking-mode>COOKIE</tracking-mode>
    </session-config>

    <welcome-file-list>
        <welcome-file>index.html</welcome-file>
    </welcome-file-list>

</web-app>
~~~

Đây là ví dụ minh họa cấu trúc descriptor; các class Java phải tồn tại trong ứng dụng. Thuộc tính cookie secure chỉ phù hợp khi ứng dụng được truy cập qua HTTPS theo đúng kiến trúc. Nếu TLS kết thúc ở reverse proxy, cần cấu hình Tomcat nhận biết scheme/secure của request qua cơ chế proxy tương ứng để ứng dụng tạo redirect và cookie đúng.

### 5.1. Servlet và servlet-mapping

Phần servlet khai báo tên logic và class triển khai Servlet. servlet-mapping ánh xạ URL pattern tới servlet đó. Một servlet có thể có nhiều URL pattern, và một ứng dụng có thể có nhiều servlet.

load-on-startup cho phép container khởi tạo servlet khi ứng dụng khởi động thay vì chờ request đầu tiên. Giá trị số xác định thứ tự khởi tạo tương đối giữa các servlet có khai báo thuộc tính này. Chỉ nên dùng cho servlet cần khởi tạo sớm; việc khởi tạo nặng có thể kéo dài thời gian deploy.

### 5.2. Filter và filter-mapping

Filter chạy trước hoặc sau servlet để xử lý các mối quan tâm chung như xác thực, logging, CORS, mã hóa hoặc correlation ID. filter-mapping xác định URL pattern và dispatcher type mà filter áp dụng, chẳng hạn REQUEST, FORWARD, INCLUDE, ERROR hoặc ASYNC.

Thứ tự khai báo filter mapping có ý nghĩa với chuỗi filter. Khi thay đổi thứ tự, cần kiểm tra tác động tới authentication, authorization, request wrapping và xử lý lỗi.

### 5.3. Listener

Listener nhận sự kiện vòng đời của ServletContext, session hoặc request. Có thể khai báo listener bằng listener element trong web.xml hoặc annotation phù hợp. Listener thường được dùng để khởi tạo và dọn dẹp tài nguyên thuộc ứng dụng; không nên tự tạo thread nền không được quản lý hoặc giữ tài nguyên sau khi Context đã undeploy.

### 5.4. context-param và init-param

context-param khai báo tham số chung cho toàn bộ web application; code có thể đọc bằng ServletContext.getInitParameter(...).

init-param nằm bên trong khai báo servlet và chỉ áp dụng cho servlet tương ứng; code đọc qua ServletConfig.getInitParameter(...).

Không nhầm các tham số này với thuộc tính Context của Tomcat hoặc biến môi trường của hệ điều hành. Chúng có phạm vi và cách truy cập khác nhau.

### 5.5. Session, welcome file và error page

session-config có thể khai báo thời gian timeout và cách theo dõi session. Cookie config trong web.xml hỗ trợ các thuộc tính như HttpOnly, Secure và max-age. SameSite không phải thuộc tính chuẩn của phần cookie-config trong web.xml 6.0; với Tomcat có thể cấu hình qua CookieProcessor theo phiên bản, hoặc qua cơ chế của ứng dụng/proxy. Không bật Secure nếu client thực sự truy cập ứng dụng bằng HTTP thuần; trong môi trường production, nên dùng HTTPS và kiểm tra proxy scheme.

welcome-file-list quy định các tài nguyên mặc định khi request tới context root hoặc thư mục. error-page ánh xạ mã lỗi HTTP hoặc exception type tới trang xử lý lỗi. Trang lỗi production cần tránh hiển thị stack trace, thông tin kết nối hoặc dữ liệu nội bộ.

## 6. Quan hệ giữa web.xml, annotation và web-fragment.xml

Một ứng dụng hiện đại có thể khai báo Servlet component ở nhiều nơi:

- WEB-INF/web.xml của ứng dụng.
- Annotation như @WebServlet, @WebFilter, @WebListener.
- META-INF/web-fragment.xml ở gốc của mỗi thư viện JAR được đóng gói trong WEB-INF/lib.

Servlet container kết hợp các nguồn này theo quy tắc của phiên bản Servlet. Nếu có nhiều fragment, thứ tự có thể ảnh hưởng tới thứ tự cấu hình và mapping. absolute-ordering trong web.xml cho phép ứng dụng xác định thứ tự hoặc giới hạn các fragment được xét.

Thuộc tính metadata-complete trên web-app có thể yêu cầu container bỏ qua một số quá trình phát hiện metadata bằng annotation hoặc web fragment theo quy định của Servlet specification. Bật thuộc tính này có thể giảm bước scanning nhưng cũng khiến annotation hoặc fragment không được áp dụng như mong đợi.

Không nên dùng web.xml để lặp lại mọi annotation nếu không cần. Hãy chọn một cách quản lý cấu hình nhất quán và kiểm tra thứ tự filter, servlet mapping, listener cùng fragment khi ứng dụng có nhiều thư viện tích hợp.

## 7. Khai báo JNDI Resource trong context.xml

Một trường hợp phổ biến của Context descriptor là khai báo DataSource để ứng dụng lấy kết nối database qua JNDI. Tomcat tạo resource theo cấu hình và công bố nó trong naming context của ứng dụng.

Ví dụ sau sử dụng Tomcat JDBC Pool:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<Context>
    <Resource
        name="jdbc/Orders"
        auth="Container"
        type="javax.sql.DataSource"
        factory="org.apache.tomcat.jdbc.pool.DataSourceFactory"
        driverClassName="com.mysql.cj.jdbc.Driver"
        url="jdbc:mysql://db.internal:3306/orders"
        username="orders_app"
        password="CHANGE_ME"
        maxActive="40"
        maxIdle="10"
        maxWait="10000"
        validationQuery="SELECT 1"
        testOnBorrow="true" />
</Context>
~~~

Các thông số trong ví dụ là minh họa. Driver class, JDBC URL, pool factory và thuộc tính pool phải khớp database, JDBC driver và phiên bản Tomcat đang dùng. Không đưa mật khẩu thật vào WAR hoặc repository; trong production, cấp bí mật qua cơ chế quản lý secret phù hợp và giới hạn quyền đọc file cấu hình.

### 7.1. Khai báo resource-ref trong web.xml

Ứng dụng có thể mô tả dependency JNDI trong web.xml:

~~~xml
<resource-ref>
    <description>Orders database connection pool</description>
    <res-ref-name>jdbc/Orders</res-ref-name>
    <res-type>javax.sql.DataSource</res-type>
    <res-auth>Container</res-auth>
</resource-ref>
~~~

Tên res-ref-name phải tương ứng với tên resource được khai báo trong Context. Resource-ref mô tả resource mà ứng dụng cần; Context descriptor cung cấp cách Tomcat tạo hoặc liên kết resource đó.

### 7.2. Lấy DataSource trong Java

Với Jakarta Servlet, ứng dụng có thể inject resource bằng annotation:

~~~java
import jakarta.annotation.Resource;
import javax.sql.DataSource;

public class OrderRepository {
    @Resource(lookup = "java:comp/env/jdbc/Orders")
    private DataSource dataSource;
}
~~~

Hoặc tra cứu trực tiếp:

~~~java
import javax.naming.InitialContext;
import javax.sql.DataSource;

InitialContext context = new InitialContext();
DataSource dataSource =
    (DataSource) context.lookup("java:comp/env/jdbc/Orders");
~~~

javax.sql.DataSource vẫn thuộc Java SE JDBC API; nó không đổi package cùng với Servlet API. Khi sử dụng annotation, cần bảo đảm dependency Jakarta Annotations tương thích với runtime và cách build ứng dụng.

Driver JDBC phải nằm ở vị trí classloader mà pool factory có thể nhìn thấy. Với resource do container tạo, thường đặt driver trong thư mục lib của CATALINA_BASE hoặc CATALINA_HOME theo mô hình cài đặt, sau đó restart Tomcat để nạp thư viện. Không đóng gói nhiều bản driver xung đột trong cả common loader và WEB-INF/lib nếu chưa hiểu hệ quả classloading.

### 7.3. GlobalNamingResources và ResourceLink

Nếu nhiều ứng dụng cần dùng một resource do container quản lý chung, có thể khai báo resource ở mức Server trong GlobalNamingResources của server.xml, sau đó tạo ResourceLink trong Context để công bố resource vào naming context của từng ứng dụng.

Ví dụ Context descriptor:

~~~xml
<Context>
    <ResourceLink
        name="jdbc/SharedOrders"
        global="jdbc/SharedOrders"
        type="javax.sql.DataSource" />
</Context>
~~~

ResourceLink chỉ tạo liên kết tới resource toàn cục đã tồn tại và được cấu hình đúng. Nó không tự tạo database pool. Cần cân nhắc phạm vi chia sẻ, quyền truy cập, vòng đời và ảnh hưởng khi một ứng dụng bị undeploy.

## 8. Environment Entry và tham số Context của Tomcat

### 8.1. Environment Entry

Phần tử Environment tạo một giá trị trong naming context của ứng dụng:

~~~xml
<Context>
    <Environment
        name="feature/maintenance"
        type="java.lang.Boolean"
        value="false"
        override="false" />
</Context>
~~~

Ứng dụng có thể tra cứu giá trị qua:

~~~java
Object value = new javax.naming.InitialContext()
    .lookup("java:comp/env/feature/maintenance");
Boolean maintenance = (Boolean) value;
~~~

Environment Entry phù hợp với giá trị cấu hình dạng scalar cần truy cập qua JNDI. Không nên dùng nó để nhét một cấu trúc cấu hình lớn hoặc bí mật nhạy cảm nếu hệ thống có cơ chế quản lý cấu hình/secret chuyên dụng.

### 8.2. Context Parameter của Tomcat

Tomcat hỗ trợ phần tử Parameter trong Context để đưa tham số vào ServletContext:

~~~xml
<Context>
    <Parameter
        name="feature.readOnly"
        value="false"
        override="false" />
</Context>
~~~

Code ứng dụng đọc bằng ServletContext.getInitParameter("feature.readOnly"). Đây là cơ chế đặc thù của Tomcat. Nếu cần tính di động giữa các servlet container, cân nhắc khai báo context-param trong web.xml hoặc dùng cơ chế cấu hình do framework quản lý.

## 9. Chọn nơi đặt cấu hình

| Yêu cầu | Vị trí phù hợp thường gặp | Lý do |
|---|---|---|
| Địa chỉ bind, port và TLS Connector | server.xml | Thuộc cấu hình server và giao tiếp mạng |
| Giá trị Context mặc định cho nhiều ứng dụng | conf/context.xml | Áp dụng ở mức instance |
| JNDI DataSource riêng từng ứng dụng | Context descriptor bên ngoài trong conf/[engine]/[host]/ | Tách cấu hình môi trường khỏi WAR |
| JNDI Resource cần dùng chung | GlobalNamingResources và ResourceLink | Container quản lý resource chung, ứng dụng được liên kết tường minh |
| Servlet, Filter, Listener và URL mapping | WEB-INF/web.xml hoặc annotation | Thuộc cấu hình web application theo Servlet |
| Tham số chung cho ServletContext | context-param trong web.xml hoặc Tomcat Parameter | Chọn theo yêu cầu tính di động |
| Session timeout và cookie config | session-config trong web.xml | Thuộc hành vi web theo Servlet |
| Cấu hình Tomcat đóng gói theo ứng dụng | META-INF/context.xml | Đi cùng artifact nếu chính sách deploy cho phép |

Nguyên tắc thực tế là đặt cấu hình ở lớp sở hữu trách nhiệm đó. Không đưa cấu hình Connector vào web.xml; không khai báo servlet mapping trong context.xml; không đặt mật khẩu database trong file được commit vào source control.

## 10. Quy trình triển khai và kiểm tra cấu hình

Khi deploy một ứng dụng mới hoặc thay đổi Context descriptor, nên kiểm tra theo từng bước:

1. Xác định context path, tên Host và artifact WAR/thư mục ứng dụng.
2. Chọn vị trí Context descriptor phù hợp: external descriptor hoặc META-INF/context.xml.
3. Kiểm tra XML well-formed, đúng tên phần tử và thuộc tính được phiên bản Tomcat hỗ trợ.
4. Kiểm tra JNDI resource, driver, URL database, tài khoản và quyền truy cập secret.
5. Kiểm tra WEB-INF/web.xml cùng annotation và web fragments để bảo đảm servlet/filter/listener được phát hiện đúng.
6. Deploy ứng dụng và xem log Catalina/Host/Context để tìm lỗi khởi tạo, naming resource hoặc classloading.
7. Kiểm tra URL thực tế, servlet mapping, health endpoint, session và kết nối database.
8. Thử undeploy/redeploy hoặc restart theo quy trình để bảo đảm tài nguyên được đóng và mở lại đúng cách.

### 10.1. Kiểm tra XML trước khi deploy

Có thể dùng XML parser hoặc công cụ kiểm tra cấu hình trong pipeline CI để phát hiện lỗi cú pháp. Tuy nhiên, XML hợp lệ không bảo đảm mọi thuộc tính đều được Tomcat hỗ trợ hoặc resource có thể khởi tạo thành công.

Đối với web.xml, dùng schema đúng với Servlet/Jakarta Servlet version mà ứng dụng nhắm tới. Đối với context.xml, kiểm tra tài liệu Context của đúng nhánh Tomcat vì đây là descriptor đặc thù container.

### 10.2. Log khi Context không khởi động

Các lỗi thường xuất hiện trong log Catalina hoặc log của Host:

- Context descriptor sai XML hoặc có thuộc tính không hợp lệ.
- docBase không tồn tại hoặc quyền đọc không đủ.
- JNDI Resource không tạo được do thiếu JDBC driver hoặc sai factory.
- web.xml hoặc web fragment không tương thích phiên bản Servlet.
- Servlet/filter/listener không nạp được do class thiếu hoặc dependency xung đột.
- Ứng dụng không giải phóng tài nguyên khi reload hoặc undeploy.

Khi Context không khởi động, tìm exception đầu tiên trong chuỗi log thay vì chỉ xử lý các lỗi phát sinh tiếp theo. Lỗi đầu tiên thường chỉ ra nguyên nhân gốc như sai XML, class không tìm thấy hoặc không kết nối được database.

## 11. Các lỗi cấu hình thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Context path không đúng như mong đợi | Tên Context descriptor hoặc tên WAR không khớp quy tắc deploy | Kiểm tra tên file, Host và context path |
| Thay META-INF/context.xml nhưng Tomcat vẫn dùng cấu hình cũ | Có external descriptor được ưu tiên hoặc copyXML/deployXML ảnh hưởng cách deploy | Kiểm tra descriptor trong CATALINA_BASE/conf và thuộc tính Host |
| Ứng dụng không thấy JNDI DataSource | Resource name, ResourceLink hoặc naming scope không khớp | So sánh Resource name, resource-ref và lookup java:comp/env |
| NameNotFoundException | Resource chưa được khai báo hoặc Context chưa tạo naming entry | Kiểm tra Context descriptor và log khởi tạo resource |
| ClassNotFoundException của JDBC driver | Driver không nằm trong classloader nhìn thấy bởi pool factory | Đặt driver đúng vị trí và restart Tomcat |
| Servlet hoặc Filter không được gọi | Mapping sai, annotation không được scan hoặc fragment bị loại khỏi ordering | Kiểm tra web.xml, metadata-complete, fragment ordering và URL pattern |
| Ứng dụng reload liên tục | reloadable hoặc watched resource phát hiện thay đổi liên tục | Kiểm tra file bị cập nhật, deployment pipeline và tắt reloadable trong production nếu không cần |
| Context khởi động nhưng trả lỗi 500 | Servlet init hoặc dependency runtime thất bại | Xem stack trace đầu tiên, resource, classloading và log ứng dụng |

## 12. Bảo mật và vận hành cấu hình

Context descriptor và web.xml có thể chứa thông tin quan trọng của ứng dụng. Một số nguyên tắc nên áp dụng:

- Giới hạn quyền đọc file cấu hình có chứa username, password hoặc endpoint nội bộ.
- Không commit bí mật thật vào repository hoặc đóng gói trong WAR.
- Dùng secret manager, biến môi trường hoặc cơ chế cấp secret của nền tảng triển khai; chỉ đưa secret vào cấu hình runtime khi cần.
- Chỉ khai báo resource mà ứng dụng thực sự cần; không chia sẻ DataSource giữa các ứng dụng nếu chưa đánh giá ranh giới quyền và vòng đời.
- Không bật crossContext hoặc reloadable rộng rãi trong production khi không có lý do.
- Giữ cấu hình theo môi trường ở external descriptor hoặc hệ thống cấu hình triển khai để có thể promote cùng artifact qua dev, staging và production.
- Quản lý thay đổi cấu hình bằng version control và quy trình review; bảo vệ file chứa secret bằng cơ chế riêng.
- Kiểm tra cookie Secure, HttpOnly, SameSite, TLS và proxy scheme theo đường truy cập thực tế.

Một Context descriptor sai có thể làm một ứng dụng không deploy được; lỗi trong cấu hình mặc định hoặc server.xml có thể ảnh hưởng nhiều ứng dụng hoặc cả instance. Phạm vi tác động là lý do cần giới hạn thay đổi vào đúng lớp cấu hình.

## 13. Ghi nhớ

**context.xml** mô tả cách Tomcat tạo và vận hành một Context: nơi triển khai ứng dụng, JNDI resource, Environment Entry, session manager và các thiết lập đặc thù container. **WEB-INF/web.xml** mô tả thành phần web theo Servlet specification: servlet, filter, listener, mapping, tham số, session và bảo mật.

Hãy đặt Connector và cấu hình server trong server.xml; thiết lập mặc định Context ở conf/context.xml; thiết lập riêng ứng dụng trong external Context descriptor hoặc META-INF/context.xml; và cấu hình thành phần Servlet trong WEB-INF/web.xml hoặc annotation. Khi triển khai, kiểm tra cả descriptor, naming resource, classloading và log khởi động để xác nhận cấu hình hiệu lực đúng với môi trường.
