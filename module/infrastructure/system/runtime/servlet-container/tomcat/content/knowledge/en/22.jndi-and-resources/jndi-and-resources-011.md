# Lỗi tra cứu JNDI và sai phạm vi cấu hình

## 1. Mục tiêu và bối cảnh

Khi chạy ứng dụng web Java trên Apache Tomcat, nhiều thành phần cần truy cập tài nguyên do container quản lý: JDBC DataSource, thông số môi trường, Jakarta Mail Session, custom JavaBean hoặc tài nguyên toàn cục. Ứng dụng thường gọi JNDI lookup để tìm chúng. Tuy nhiên, các lỗi như **NameNotFoundException**, **NoInitialContextException**, **Cannot create resource instance**, **ClassNotFoundException** và **ClassCastException** có thể xuất hiện dù tên tài nguyên trông có vẻ đã được khai báo trong một XML file.

Nguyên nhân thường không phải bản thân JDBC hay mạng, mà là **sai namespace, sai phạm vi Context, khai báo ở sai file cấu hình, ResourceLink thiếu/sai**, hoặc custom factory/driver không được classloader của Tomcat nhìn thấy. Bài học này cung cấp cách phân tích từng lớp, thay vì sửa ngẫu nhiên server.xml và web.xml.

Sau bài học, người đọc có thể:

- Giải thích JNDI của Tomcat và namespace chuẩn java:comp/env.
- Phân biệt phạm vi web application Context, default Context và GlobalNamingResources.
- Viết cấu hình Resource, Environment, ResourceLink và resource-ref phù hợp.
- Biết khi nào GlobalNamingResources cần ResourceLink để WAR tra cứu được.
- Nhận diện nơi thực sự nạp cấu hình khi có META-INF/context.xml, conf/context.xml và conf/Catalina/localhost/<app>.xml.
- Tách lỗi **không tìm thấy tên** với lỗi **tạo object**, **ép kiểu**, **lấy kết nối** và **truy vấn**.
- Hiểu ảnh hưởng của classloader, JDBC driver và Thread Context ClassLoader (TCCL).
- Viết code lookup rõ tên, kiểm tra kiểu, đóng Connection đúng và ghi log an toàn.
- Chẩn đoán các lỗi xảy ra sau redeploy, triển khai nhiều Context, nhiều node Tomcat và thay đổi tài nguyên toàn cục.
- Xây dựng runbook kiểm thử, giám sát và checklist production.

Ví dụ dùng Tomcat 10.1, Jakarta Servlet 6.0 và Java 17 hoặc 21, với ứng dụng giả định **orders.war** tại context path **/orders**. Trong Java, JNDI vẫn thuộc package javax.naming và JDBC DataSource vẫn thuộc javax.sql; điều này **không mâu thuẫn** với việc Tomcat 10.1 dùng jakarta.servlet. Các hostname, tài khoản và resource name trong bài đều chỉ minh họa; không sao chép mật khẩu vào source control.

## 2. JNDI là gì và Tomcat công bố tài nguyên thế nào?

JNDI (Java Naming and Directory Interface) là API đặt tên/tra cứu object trong Java. Tomcat cung cấp một InitialContext theo mô hình đặt tên của Jakarta EE cho mỗi web application.

~~~mermaid
flowchart TB
    subgraph JVM["Một tiến trình Tomcat"]
        G["GlobalNamingResources trong Server"]
        subgraph A["Context /orders"]
            NA["java:comp/env của orders.war"]
            RA["Resource jdbc/OrdersDB"]
            EA["Environment feature/Mode"]
            NA --> RA
            NA --> EA
        end
        subgraph B["Context /reports"]
            NB["java:comp/env của reports.war"]
            RB["ResourceLink jdbc/ReportingDB"]
            NB --> RB
        end
        G -->|"Chỉ qua ResourceLink tương ứng"| RB
    end
    CA["Servlet trong /orders"] -->|"lookup java:comp/env/..."| NA
    CB["Servlet trong /reports"] -->|"lookup java:comp/env/..."| NB
~~~

**Điểm quan trọng:** tên trong namespace của ứng dụng là *tên logic* mà ứng dụng biết. Tomcat ánh xạ tên logic đó tới object hoặc resource factory đã được cấu hình đúng phạm vi.

### 2.1. Những thành phần cần phân biệt

| Thành phần | Nằm ở đâu? | Vai trò |
|---|---|---|
| javax.naming.InitialContext | API trong JDK | Điểm bắt đầu tra cứu JNDI |
| java:comp/env | Namespace của component/webapp do container cung cấp | Chứa những entry/resource ứng dụng được cấu hình nhìn thấy |
| Context của Tomcat | Mỗi WAR hoặc một webapp | Cấu hình Resource/Environment/ResourceLink riêng ứng dụng |
| GlobalNamingResources | Dưới Server trong conf/server.xml | Tạo namespace global của **instance Tomcat** |
| Resource | Bên trong Context hoặc GlobalNamingResources | Định nghĩa resource name, type, factory/properties |
| ResourceLink | Bên trong Context | Công bố tên local trỏ tới tên global |
| resource-ref | WEB-INF/web.xml | Khai báo resource reference và type/auth cho webapp |
| ObjectFactory | Class của Tomcat hoặc thư viện custom | Tạo object thực từ cấu hình resource |
| JDBC Connection Pool | Được DataSource factory tạo/quản lý | Cấp Connection cho code ứng dụng |

Tomcat không phải toàn bộ Jakarta EE application server. JNDI resource factory được Tomcat hỗ trợ theo tài liệu; không giả định mọi resource hoặc cơ chế injection của một Jakarta EE server đầy đủ đều hoạt động giống nhau.

### 2.2. JNDI lookup không phải kết nối LDAP

JNDI là API tổng quát. JNDIRealm dùng JNDI để truy cập LDAP phục vụ xác thực; còn lookup **java:comp/env/jdbc/OrdersDB** tra cứu một resource DataSource do Tomcat công bố. Chúng cùng xuất hiện chữ JNDI nhưng thuộc hai luồng nghiệp vụ khác.

Khi cần kết nối LDAP trực tiếp bằng JNDI provider, ứng dụng phải cấu hình LDAP InitialContext/provider tương ứng. Không đặt một ldap:// URL vào tên java:comp/env rồi tưởng rằng Tomcat tự tạo LDAP connection.

## 3. Quy tắc namespace và cú pháp lookup

Tomcat đặt các entry do webapp sử dụng trong namespace:

~~~text
java:comp/env
~~~

Tên đầy đủ cho DataSource của ứng dụng:

~~~text
java:comp/env/jdbc/OrdersDB
~~~

Tên Resource trong XML lại là **tên tương đối**:

~~~xml
<Resource name="jdbc/OrdersDB" ... />
~~~

Không thêm tiền tố java:comp/env vào thuộc tính Resource.name khi khai báo ở Context. Tomcat đã đặt Resource bên dưới namespace của app.

### 3.1. Hai cách lookup tương đương

~~~java
import javax.naming.Context;
import javax.naming.InitialContext;
import javax.sql.DataSource;

public class NamingExample {
    public DataSource findDataSource() throws Exception {
        // Cách 1: tên đầy đủ từ InitialContext
        DataSource byFullName = (DataSource) new InitialContext()
                .lookup("java:comp/env/jdbc/OrdersDB");

        // Cách 2: lookup env context trước rồi dùng tên tương đối
        Context env = (Context) new InitialContext()
                .lookup("java:comp/env");
        DataSource byRelativeName =
                (DataSource) env.lookup("jdbc/OrdersDB");

        // Hai lookup trỏ đến cùng resource logic trong Context này.
        return byFullName;
    }
}
~~~

Đây là code minh họa khi chạy bên trong component do Tomcat quản lý, không phải Java main độc lập. Không dùng JNDI context như một singleton chung vượt khỏi vòng đời webapp.

### 3.2. Những chuỗi tên dễ viết sai

| Chuỗi dùng khi lookup | Đánh giá |
|---|---|
| java:comp/env/jdbc/OrdersDB | Đúng: tên đầy đủ của local resource |
| jdbc/OrdersDB | Đúng **nếu** đang lookup từ Context env đã lấy trước |
| java:/comp/env/jdbc/OrdersDB | Sai namespace do thêm dấu slash |
| java:comp/jdbc/OrdersDB | Sai: thiếu env |
| jdbc/ordersdb | Sai nếu resource được khai báo là jdbc/OrdersDB |
| jdbc/SharedOrdersDB | Không tự thấy tên global nếu chỉ khai báo GlobalNamingResources mà thiếu ResourceLink |
| java:comp/env/jdbc/ReportingDB | Chỉ đúng trong Context có Resource/ResourceLink tên jdbc/ReportingDB |

Tên JNDI và subcontext cần **khớp chính xác**. Đừng phụ thuộc vào quy tắc không phân biệt hoa/thường của một hệ thống file; JNDI name không phải filesystem path.

### 3.3. Phân biệt tên logic và tên vật lý

~~~text
Tên JNDI: jdbc/OrdersDB
JDBC URL: jdbc:postgresql://db.example.internal:5432/orders
Tên Context HTTP: /orders
Tên ResourceLink global: jdbc/SharedOrdersDB
~~~

Bốn chuỗi trên không thể thay thế cho nhau. Đặc biệt, endpoint URL /orders thuộc routing HTTP, còn jdbc/OrdersDB là đường dẫn logic bên trong naming context của webapp.

## 4. Ví dụ chuẩn: Resource chỉ thuộc một webapp

Giả sử Tomcat triển khai orders.war và ứng dụng cần một JDBC connection pool riêng. Đặt Context descriptor:

~~~text
$CATALINA_BASE/conf/Catalina/localhost/orders.xml
~~~

Nội dung minh họa:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<Context>
    <Resource name="jdbc/OrdersDB"
              auth="Container"
              type="javax.sql.DataSource"
              driverClassName="org.postgresql.Driver"
              url="jdbc:postgresql://db.example.internal:5432/orders"
              username="svc_orders"
              password="REPLACE_WITH_SECRET_AT_DEPLOYMENT"
              maxTotal="20"
              maxIdle="10"
              maxWaitMillis="5000" />
</Context>
~~~

Trong ví dụ, Tomcat default DataSource factory dựa trên DBCP 2; các thuộc tính pool áp dụng cho factory này. Nếu đổi sang Tomcat JDBC Pool hoặc factory khác, phải đối chiếu attribute name theo implementation. Giá trị REPLACE_WITH_SECRET_AT_DEPLOYMENT là placeholder, không thể dùng nguyên văn. Việc cấp credential cho runtime phải theo quy trình quản lý bí mật và quyền file của tổ chức.

### 4.1. WEB-INF/web.xml mô tả yêu cầu của ứng dụng

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="
            https://jakarta.ee/xml/ns/jakartaee
            https://jakarta.ee/xml/ns/jakartaee/web-app_6_0.xsd"
         version="6.0">
    <resource-ref>
        <description>Orders application DataSource</description>
        <res-ref-name>jdbc/OrdersDB</res-ref-name>
        <res-type>javax.sql.DataSource</res-type>
        <res-auth>Container</res-auth>
    </resource-ref>
</web-app>
~~~

Nếu Resource đã được định nghĩa ở Tomcat Context, một khai báo resource-ref trong web.xml **không phải điều kiện bắt buộc riêng của Tomcat để Resource tồn tại**, nhưng được khuyến nghị để tài liệu hóa dependency của WAR và hỗ trợ portability/tooling.

Đừng chỉ thêm resource-ref rồi giả định Tomcat đã có đủ URL, username, pool size và driver. Nếu thiếu cấu hình factory/Resource thực tế mà container không thể tự suy ra, lookup hoặc tạo resource vẫn có thể thất bại.

### 4.2. Java Servlet sử dụng DataSource đúng

~~~java
package com.example.orders;

import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.sql.Connection;
import java.sql.SQLException;
import javax.naming.InitialContext;
import javax.naming.NamingException;
import javax.sql.DataSource;

@WebServlet("/health/db")
public class DatabaseCheckServlet extends HttpServlet {
    private DataSource ds;

    @Override
    public void init() throws jakarta.servlet.ServletException {
        try {
            Object found = new InitialContext()
                    .lookup("java:comp/env/jdbc/OrdersDB");
            if (!(found instanceof DataSource)) {
                throw new jakarta.servlet.ServletException(
                        "JNDI resource type does not implement DataSource");
            }
            ds = (DataSource) found;
        } catch (NamingException e) {
            throw new jakarta.servlet.ServletException(
                    "Cannot resolve configured OrdersDB resource", e);
        }
    }

    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) throws IOException {
        // Chỉ là endpoint minh họa cho staging/nội bộ có bảo vệ.
        // Không công khai chi tiết DB/network ra Internet.
        try (Connection conn = ds.getConnection()) {
            boolean valid = conn.isValid(2);
            response.setStatus(valid ? 200 : 503);
            response.setContentType("text/plain;charset=UTF-8");
            response.getWriter().println(valid ? "ready" : "unavailable");
        } catch (SQLException e) {
            response.sendError(503);
        }
    }
}
~~~

Ví dụ tách hai thời điểm: **lookup trong init()** và **getConnection trong request**. Nếu resource name không có, Servlet có thể không khởi tạo; nếu resource có nhưng database down, lookup vẫn có thể thành công còn getConnection mới ném SQLException. Endpoint kiểm tra kết nối là ví dụ để staging; production phải bảo vệ bằng authentication/network ACL và cân nhắc tác động tới database.

### 4.3. Không đóng DataSource mỗi request

DataSource đại diện connection pool dùng chung của Context. Ứng dụng lấy Connection từ pool, xử lý query và luôn đóng Connection bằng try-with-resources để trả về pool. Không tự gọi close() lên pooled DataSource trong mỗi request hoặc giữ Connection tĩnh cho tất cả request.

Với Tomcat default pool, container có thể gọi closeMethod khi Context dừng. Trong môi trường có custom factory, kiểm tra tài liệu lifecycle để không gây leak sau redeploy.

## 5. GlobalNamingResources: tài nguyên global không tự thuộc mọi WAR

Khi một tài nguyên cần dùng lại giữa nhiều Context của **cùng instance Tomcat**, có thể khai báo tại:

~~~text
$CATALINA_BASE/conf/server.xml
  <Server>
    <GlobalNamingResources>...</GlobalNamingResources>
  </Server>
~~~

Ví dụ định nghĩa global resource:

~~~xml
<GlobalNamingResources>
    <Resource name="jdbc/SharedOrdersDB"
              auth="Container"
              type="javax.sql.DataSource"
              driverClassName="org.postgresql.Driver"
              url="jdbc:postgresql://db.example.internal:5432/orders"
              username="svc_shared"
              password="REPLACE_WITH_SECRET_AT_DEPLOYMENT"
              maxTotal="40" />
</GlobalNamingResources>
~~~

**Chỉ khai báo global chưa đủ để Servlet trong /orders gọi java:comp/env/jdbc/OrdersDB.** Global namespace là nơi quản trị ở cấp Server; webapps có local naming context riêng.

### 5.1. ResourceLink kết nối hai phạm vi

Trong Context descriptor của orders:

~~~xml
<Context>
    <ResourceLink name="jdbc/OrdersDB"
                  global="jdbc/SharedOrdersDB"
                  type="javax.sql.DataSource" />
</Context>
~~~

Trong reports:

~~~xml
<Context>
    <ResourceLink name="jdbc/ReportingDB"
                  global="jdbc/SharedOrdersDB"
                  type="javax.sql.DataSource" />
</Context>
~~~

Hai ứng dụng dùng những **tên local khác nhau** nhưng liên kết tới **cùng global resource**:

~~~mermaid
flowchart TD
    G["GlobalNamingResources: jdbc/SharedOrdersDB"]
    O["/orders: ResourceLink jdbc/OrdersDB"] --> G
    R["/reports: ResourceLink jdbc/ReportingDB"] --> G
    SO["orders lookup java:comp/env/jdbc/OrdersDB"] --> O
    SR["reports lookup java:comp/env/jdbc/ReportingDB"] --> R
~~~

Giải thích hai thuộc tính dễ đảo:

| ResourceLink attribute | Giá trị ví dụ | Ý nghĩa |
|---|---|---|
| name | jdbc/OrdersDB | Tên **local** dưới java:comp/env của ứng dụng |
| global | jdbc/SharedOrdersDB | Tên được khai báo trong GlobalNamingResources |
| type | javax.sql.DataSource | Kiểu Java kỳ vọng của object được liên kết |

Nếu nhầm name với global, tên mà code tra cứu sẽ không tương ứng với ResourceLink, dẫn tới NameNotFoundException hoặc trỏ nhầm tài nguyên.

### 5.2. Global ở phạm vi server, không phải cluster

Một GlobalNamingResources thuộc **một instance Tomcat**. Nó không tự đồng bộ cấu hình, pool hoặc trạng thái tới các node khác sau load balancer.

Ví dụ, nếu /orders triển khai trên tomcat-a và tomcat-b, cả hai node phải có cấu hình GlobalNamingResources/ResourceLink phù hợp, cộng với secret và driver tương ứng. Một node thiếu link sẽ gây lỗi lookup ngắt quãng theo routing dù WAR giống hệt.

### 5.3. Chia sẻ pool có tác động nghiệp vụ

Nếu nhiều Context liên kết tới cùng global DataSource, chúng có thể chia sẻ pool/credential và ảnh hưởng lẫn nhau về giới hạn kết nối, tải và quản lý vòng đời. Không dùng cùng pool cho các ứng dụng cần cô lập tenant hoặc quyền database khác nhau chỉ vì cấu hình ngắn hơn.

Nếu một Context dùng riêng Resource local, còn Context khác cũng có Resource local tên giống vậy, **các resource local không tự động trở thành cùng một pool**.

## 6. Environment, Resource và Parameter không giống nhau

Ba kiểu cấu hình thường bị nhầm thành các “biến môi trường JNDI”:

| Cấu hình Tomcat | Truy cập ở ứng dụng | Mục đích |
|---|---|---|
| Context/Environment | JNDI lookup java:comp/env/... | Scalar typed value |
| Context/Resource | JNDI lookup java:comp/env/... | Resource/object factory như DataSource |
| Context/Parameter | ServletContext.getInitParameter(...) | Context initialization parameter, không phải JNDI |
| OS environment variable | System.getenv(...) | Biến môi trường của process |
| JVM system property | System.getProperty(...) | Thuộc tính của JVM |

### 6.1. Environment entry

~~~xml
<Context>
    <Environment name="feature/ExportEnabled"
                 type="java.lang.Boolean"
                 value="true"
                 override="false" />
</Context>
~~~

Code:

~~~java
Boolean enabled = (Boolean) new InitialContext()
        .lookup("java:comp/env/feature/ExportEnabled");
~~~

Không gọi System.getenv("feature/ExportEnabled") rồi mong thấy cùng giá trị. Chúng là hai namespace khác nhau.

### 6.2. Parameter là ServletContext init parameter

~~~xml
<Context>
    <Parameter name="deploymentRegion"
               value="region-test"
               override="false" />
</Context>
~~~

Code:

~~~java
String region = getServletContext()
        .getInitParameter("deploymentRegion");
~~~

Không có nghĩa một Context Parameter tự tạo entry java:comp/env/deploymentRegion. Chọn API đúng loại dữ liệu đang cấu hình.

### 6.3. Resource-ref và resource-env-ref

- resource-ref mô tả resource reference như JDBC DataSource hoặc mail session, thường có res-ref-name, res-type, res-auth.
- resource-env-ref mô tả resource environment reference không cần cùng thông tin đăng nhập auth.
- env-entry mô tả một scalar typed environment value.

Khai báo phần tử XML sai loại hoặc sai res-ref-type không “mở rộng” JNDI namespace; nó có thể khiến deploy descriptor không hợp lệ hoặc resource không được tạo theo dự kiến.

## 7. Sai phạm vi cấu hình Context: file nào đang có hiệu lực?

Trong Tomcat có nhiều vị trí cung cấp Context definition, và việc một file tồn tại trên đĩa **không chứng minh nó được dùng** cho WAR đang chạy.

| Vị trí | Phạm vi hoặc vai trò |
|---|---|
| WEB-INF/web.xml | Deployment descriptor của riêng WAR, khai báo requirements |
| META-INF/context.xml trong WAR | Context descriptor do WAR mang theo, nếu chính sách deploy cho phép |
| conf/Catalina/localhost/orders.xml | Context descriptor bên ngoài WAR, có ưu tiên cao hơn descriptor đóng gói trong WAR cùng ứng dụng |
| conf/context.xml | Default Context áp dụng cho các web application thuộc instance |
| conf/Catalina/localhost/context.xml.default | Default Context áp dụng cho các web application của Host đó |
| conf/server.xml / GlobalNamingResources | Namespace global của Server, không phải local app |
| conf/server.xml / Context trực tiếp | Có thể khai báo nhưng Tomcat không khuyến nghị cho triển khai thông thường |

Tên Catalina và localhost trong ví dụ tương ứng với tên Engine/Host mặc định phổ biến; nếu server cấu hình khác, tên đường dẫn cũng thay đổi.

### 7.1. Descriptor bên ngoài ưu tiên hơn META-INF/context.xml

Giả sử WAR có:

~~~text
orders.war!/META-INF/context.xml
  <Context>
    <Resource name="jdbc/OrdersDB" url="jdbc:postgresql://db-test..."/>
  </Context>
~~~

Nhưng server có:

~~~text
$CATALINA_BASE/conf/Catalina/localhost/orders.xml
  <Context>
    <Resource name="jdbc/OrdersDB" url="jdbc:postgresql://db-prod..."/>
  </Context>
~~~

Với cùng Context, descriptor được triển khai bên ngoài tại conf/Catalina/localhost/orders.xml có ưu tiên hơn embedded META-INF/context.xml. Nếu nhà phát triển chỉ đọc XML trong WAR và kết luận ứng dụng đang dùng db-test, kết luận đó có thể sai.

**Không kiểm tra** bằng cách đổi thử database production rồi xem dữ liệu thay đổi. Hãy xác định Context descriptor thực được Tomcat dùng, đọc deployment logs và kiểm tra cấu hình an toàn.

### 7.2. Default Context tạo resource theo mỗi ứng dụng

Một Resource trong conf/context.xml:

~~~xml
<Context>
    <Resource name="jdbc/SharedName"
              auth="Container"
              type="javax.sql.DataSource"
              driverClassName="org.postgresql.Driver"
              url="jdbc:postgresql://db.example.internal:5432/orders"
              username="svc_default"
              password="REPLACE_WITH_SECRET_AT_DEPLOYMENT" />
</Context>
~~~

được áp dụng như **default configuration cho các Context**, nhưng Resource được tạo **riêng cho từng Context**. Nó không phải cùng một instance DataSource/pool global được chia sẻ chỉ vì tên/địa chỉ database giống nhau.

Nếu muốn thật sự chia sẻ global resource, dùng GlobalNamingResources và ResourceLink có chủ đích. Nếu muốn tách app, để Resource thuộc Context riêng và cấp credential/limit theo ứng dụng.

### 7.3. Không nhầm Context path với descriptor filename

Quy tắc đặt tên thường gặp của Tomcat khi tự triển khai:

| Context path | Descriptor/WAR base name |
|---|---|
| /orders | orders.xml hoặc orders.war |
| /orders/api | orders#api.xml hoặc orders#api.war |
| Context root / | ROOT.xml hoặc ROOT.war |
| /orders phiên bản 42 | orders##42.xml hoặc orders##42.war |

Việc đặt sai tên file descriptor có thể khiến Tomcat tạo Context khác với kỳ vọng, bỏ qua resource hoặc tạo deployment trùng. Với parallel deployment, kiểm tra đúng context name/version và log của instance được truy cập.

Không đặt path="/orders" trong embedded META-INF/context.xml để cố điều khiển mapping khi autoDeploy. Context path thường được suy ra theo tên WAR/XML, phụ thuộc cơ chế triển khai của Host.

### 7.4. web.xml và Context Environment: override

Với một Environment entry tên feature/Mode:

~~~xml
<Context>
    <Environment name="feature/Mode"
                 value="production"
                 type="java.lang.String"
                 override="false" />
</Context>
~~~

Nếu WAR lại có:

~~~xml
<env-entry>
    <env-entry-name>feature/Mode</env-entry-name>
    <env-entry-type>java.lang.String</env-entry-type>
    <env-entry-value>development</env-entry-value>
</env-entry>
~~~

Theo tài liệu Tomcat, Environment.override="false" ngăn giá trị từ web.xml ghi đè Environment do Context định nghĩa. Khi override="true" (giá trị mặc định), env-entry tương ứng ở web.xml có thể ghi đè.

Không suy rộng quy tắc Environment.override thành một “thứ tự ưu tiên” áp dụng y hệt cho **mọi** Resource, ResourceLink, Parameter và component của Tomcat. Mỗi loại có quy tắc riêng; khi có xung đột tên, kiểm tra tài liệu của đúng loại và hành vi deploy.

### 7.5. Tránh khai báo cùng một local JNDI name theo nhiều cách

Đừng đồng thời khai báo:

~~~xml
<Resource name="jdbc/OrdersDB" ... />
<ResourceLink name="jdbc/OrdersDB" global="jdbc/SharedOrdersDB" ... />
~~~

trong cùng Context rồi kỳ vọng Tomcat “ưu tiên link nếu Resource lỗi”. Cả hai cạnh tranh cùng local name, dẫn đến cấu hình mơ hồ hoặc lỗi binding. Hãy chọn một chiến lược: Resource local **hoặc** ResourceLink tới global, rồi bảo đảm web.xml ghi nhận đúng reference.

## 8. JNDI naming có đang được bật không?

Tomcat Context có thuộc tính useNaming; mặc định **true**. System property của Tomcat:

~~~text
-Dcatalina.useNaming=false
~~~

nếu được đặt, có thể vô hiệu hóa JNDI naming cho tất cả Context, ghi đè lựa chọn useNaming riêng lẻ. Do đó một WAR từng lookup thành công có thể gặp lỗi sau khi thay JVM startup arguments dù XML Resource vẫn còn nguyên.

### 8.1. Phân biệt hai trường hợp

**Trường hợp A: naming bị tắt**

~~~xml
<Context useNaming="false">
    <!-- Resource vẫn được khai báo nhưng naming không được bật -->
</Context>
~~~

Khi đó việc gọi InitialContext.lookup("java:comp/env/...") trong ứng dụng không có môi trường naming đúng như khi useNaming=true.

**Trường hợp B: naming có nhưng thiếu entry**

~~~xml
<Context useNaming="true">
    <Resource name="jdbc/AnotherDB" ... />
</Context>
~~~

Code vẫn lookup jdbc/OrdersDB thì lỗi đến từ tên không được bind, không phải toàn bộ naming bị tắt.

Phân biệt qua log khởi động, JVM system properties, Config Context và khả năng lookup ngay namespace java:comp/env trong component thực.

### 8.2. Java main chạy ngoài Tomcat không thừa hưởng app naming

Ví dụ chạy:

~~~sh
java -cp app.jar com.example.orders.NamingExample
~~~

không tự sử dụng java:comp/env do Tomcat tạo cho orders.war, dù chạy trên cùng máy và cùng JDK. Một JVM standalone cần JNDI provider/cấu hình riêng; không coi NoInitialContextException từ một unit test chạy ngoài container là bằng chứng Resource không có trong Tomcat.

Tương tự, nếu gọi lookup từ một background thread do ứng dụng tự tạo, sau khi WAR bị undeploy hoặc với Thread Context ClassLoader không còn gắn với webapp, có thể xuất hiện lỗi naming context/classloader. Không dùng thread tĩnh ngoài lifecycle container để duy trì tham chiếu JNDI qua nhiều lần redeploy.

## 9. Bốn giai đoạn lỗi phải phân biệt

~~~mermaid
flowchart TD
    A["Code tạo InitialContext"] --> B{"Có env naming context?"}
    B -->|Không| X["Naming/context bị tắt hoặc sai runtime"]
    B -->|Có| C{"Tên Resource được bind?"}
    C -->|Không| Y["NameNotFoundException / sai scope / thiếu ResourceLink"]
    C -->|Có| D{"Factory tạo object được?"}
    D -->|Không| Z["NamingException root cause factory/classloader/config"]
    D -->|Có| E{"Object có kiểu mong đợi?"}
    E -->|Không| W["ClassCastException / wrong type"]
    E -->|Có| F{"DataSource.getConnection() thành công?"}
    F -->|Không| Q["SQLException: DB credentials/network/pool"]
    F -->|Có| G["Sử dụng Connection và đóng đúng"]
~~~

Một lỗi 500 ở endpoint HTTP có thể xuất hiện tại bất kỳ giai đoạn nào. Vì vậy phải thu thập exception class và **root cause**, không chỉ thông báo ngoài cùng.

| Giai đoạn | Exception/dấu hiệu | Điều tra ưu tiên |
|---|---|---|
| Tạo context | NoInitialContextException hoặc NamingException về naming context | Đang chạy trong Tomcat đúng Context? useNaming? catalina.useNaming? |
| Lookup name | NameNotFoundException, Cannot find name in this context | Chuỗi tên, local namespace, ResourceLink, XML thực |
| Tạo object | NamingException, Cannot create resource instance, ClassNotFoundException trong cause | Factory, driver JAR, classloader, config factory |
| Ép kiểu object | ClassCastException | resource type, duplicated classes, wrong resource binding |
| Borrow connection | SQLException, timeout, authentication failed | JDBC URL, DB, pool, TLS, credentials, network |
| Execute SQL | SQLException từ câu query hoặc transaction | SQL/schema/permissions/transaction, không còn là JNDI lookup |

Không xử lý lỗi thiếu JNDI name bằng cách tăng maxTotal hoặc đổi password DB. Tương tự, khi lookup thành công rồi getConnection timeout, thay ResourceLink.name không giải quyết được pool exhaustion.

## 10. NameNotFoundException: sai tên, scope hoặc binding

Một lỗi thường thấy có dạng:

~~~text
javax.naming.NameNotFoundException:
  Name [jdbc/OrdersDB] is not bound in this Context.
  Unable to find [jdbc].
~~~

Văn bản chính xác có thể khác theo Tomcat/JDK và vị trí lookup. Các bước điều tra:

1. Ghi lại **nguyên chuỗi lookup** mà code đang dùng; tránh suy từ tên field Java.
2. Xác nhận component thuộc đúng Context/WAR và version đang chạy.
3. Xem Resource.name hoặc ResourceLink.name **local** trong Context có khớp không.
4. Nếu resource ở GlobalNamingResources, xác nhận đúng ResourceLink.global.
5. Kiểm tra descriptor bên ngoài có override embedded Context hay không.
6. Kiểm tra tên có khác chữ hoa, dấu slash, prefix java:comp/env hoặc subcontext không.
7. Xem resource có được khởi tạo/bind thành công trong startup log không.
8. Nếu cluster, lặp lại kiểm tra ở mọi node để loại trừ cấu hình lệch.

### 10.1. Case: khai báo global nhưng quên ResourceLink

~~~xml
<!-- Trong conf/server.xml -->
<GlobalNamingResources>
    <Environment name="feature/Mode"
                 type="java.lang.String"
                 value="global" />
</GlobalNamingResources>
~~~

Ứng dụng gọi:

~~~java
new InitialContext().lookup("java:comp/env/feature/Mode");
~~~

nhưng trong Context không có ResourceLink. Kết quả có thể là NameNotFoundException. Giải pháp là tạo local ResourceLink nếu muốn công bố global resource vào app:

~~~xml
<Context>
    <ResourceLink name="feature/Mode"
                  global="feature/Mode"
                  type="java.lang.String" />
</Context>
~~~

Điều này không có nghĩa mọi app tự nhận toàn bộ global resources. Mỗi app cần ánh xạ có chủ đích để giữ ranh giới truy cập.

### 10.2. Case: nhầm tên local với tên global

~~~xml
<ResourceLink name="jdbc/OrdersDB"
              global="jdbc/SharedOrdersDB"
              type="javax.sql.DataSource" />
~~~

Đúng:

~~~java
lookup("java:comp/env/jdbc/OrdersDB");
~~~

Không đúng chỉ vì global tên đó tồn tại:

~~~java
lookup("java:comp/env/jdbc/SharedOrdersDB");
~~~

Trừ khi app cũng tạo một binding local tên jdbc/SharedOrdersDB, tên global không được đưa thẳng vào namespace webapp.

### 10.3. Case: đổi context path mà không đổi descriptor

Nếu orders.war được đổi thành billing.war, Tomcat có thể triển khai Context /billing với một descriptor khác. Resource cũ ở orders.xml không tự di chuyển sang billing.xml. Dù Java code vẫn lookup cùng JNDI string, app mới không có binding vì Context configuration không được gắn đúng deployment.

Kiểm tra tên WAR, Context descriptor và startup logs như một đơn vị; không chỉ xem URI request.

## 11. Resource factory và classloader visibility

JNDI Resource là một logical binding nhưng object thực có thể được tạo **lười (lazy)** khi lần đầu lookup, tùy factory. Một binding được cấu hình đúng vẫn có thể thất bại ở bước tạo object.

Các nguyên nhân điển hình:

- Custom factory class không nằm trên classpath/classloader mà Tomcat có thể truy cập.
- JDBC driver chỉ nằm trong WEB-INF/lib, trong khi pool/factory của Tomcat được khởi tạo ở container classloader.
- Khai báo factory className sai chính tả hoặc phụ thuộc thư viện cũ không tương thích.
- JAR có version khác giữa CATALINA_BASE/lib, CATALINA_HOME/lib và WEB-INF/lib.
- Một object được tạo bởi một classloader khác với lớp cùng tên mà code dùng để cast.

### 11.1. JDBC driver nên đặt ở đâu?

Với DataSource do **Tomcat-managed DBCP pool** tạo, driver JAR cần được classloader của Tomcat factory nhìn thấy. Tài liệu JNDI DataSource của Tomcat khuyến nghị cài JDBC driver trong thư mục lib chung của Tomcat, ví dụ:

~~~text
$CATALINA_BASE/lib/postgresql-driver.jar
~~~

hoặc lib tương ứng thuộc installation (tùy vận hành). Đây là minh họa vị trí, không phải tên file artifact cụ thể.

Tomcat JRE Memory Leak Prevention Listener có thể kích hoạt driver discovery lúc startup, khi các class visible với common classloader. Driver chỉ nằm trong WEB-INF/lib không nên được giả định sẽ được pool chung của Tomcat tự phát hiện giống ứng dụng tự tạo JDBC connection.

Nếu ứng dụng **tự tạo** datasource riêng bằng thư viện đóng trong WAR, quy tắc classloader có thể khác; cần phân biệt ai đang sở hữu DataSource factory.

### 11.2. Không đóng gói trùng API hoặc driver thiếu kiểm soát

Một WAR chứa hai version của cùng một thư viện hoặc một custom factory nằm trong lib chung nhưng object interface lại được WAR đóng gói bản khác có thể dẫn đến ClassCastException/LinkageError. Java coi class identity gồm cả tên lớp và classloader đã nạp, nên hai class cùng fully qualified name không đương nhiên là cùng type.

Đối với Tomcat 10.1, **javax.naming** và **javax.sql.DataSource** vẫn thuộc JDK; Jakarta Servlet API là jakarta.servlet. Đừng tự động thay javax.sql.DataSource thành jakarta.sql.DataSource (lớp này không tồn tại trong JDK theo cách tương đương).

### 11.3. Custom Resource factory

Tomcat cho phép cấu hình factory theo class implementing javax.naming.spi.ObjectFactory. Ví dụ khung:

~~~xml
<Resource name="bean/FeatureClient"
          type="com.example.shared.FeatureClient"
          factory="com.example.tomcat.FeatureClientFactory"
          endpoint="https://service.example.internal" />
~~~

Để hoạt động, factory phải implement API đúng, các dependency cần visible cho Tomcat, và object trả về phải có type tương thích với app. Resource type không phải lệnh tải class từ Internet; không dùng URL do client cung cấp làm factory className hoặc LDAP/JNDI provider.

Khi custom factory tạo thread/connection, phải có cơ chế cleanup khi Context dừng để tránh classloader/memory leak. closeMethod hoặc lifecycle hook cần được kiểm tra theo cách Tomcat sử dụng singleton và loại tài nguyên tương ứng.

### 11.4. Thread Context ClassLoader và lookup từ background thread

Tomcat gắn naming context vào classloader/webapp context để mỗi WAR nhìn thấy resource của mình. Nếu code chạy trong thread do ứng dụng tự tạo, callback từ thư viện global, thread pool ngoài Context hoặc sau undeploy, Thread Context ClassLoader có thể không đúng.

Hệ quả có thể là lỗi:

~~~text
javax.naming.NamingException:
  No naming context bound to this class loader
~~~

Không tự khắc phục bằng cách dùng static InitialContext/Resource giữ toàn cục trong một thư viện dùng chung giữa nhiều Context. Dùng lifecycle được container quản lý, thực hiện lookup lúc app khởi tạo khi context hợp lệ, rồi giữ tham chiếu DataSource thuộc vòng đời ứng dụng khi phù hợp. Thread/context propagation phải được thiết kế có chủ đích, tránh giữ classloader cũ sau reload.

## 12. Lookup thành công nhưng DataSource không dùng được

Một lỗi rất thường gặp:

~~~text
DataSource ds = (DataSource) lookup("java:comp/env/jdbc/OrdersDB");
// ds != null, không có NamingException
Connection conn = ds.getConnection();
// SQLException: Cannot create PoolableConnectionFactory ...
~~~

Lúc này **JNDI đã tra cứu được DataSource**. Phần cần điều tra là factory/pool/database, không còn là thiếu tên resource.

### 12.1. Phân biệt nguyên nhân getConnection

| Triệu chứng sau lookup | Nhóm nguyên nhân |
|---|---|
| Connection refused / timed out | DNS, firewall, routing, DB listener, network |
| Invalid username/password | Credential DB, account bị khóa hoặc rotation chưa đồng bộ |
| Unknown database / schema | JDBC URL hoặc database name sai |
| No suitable driver / ClassNotFoundException | JDBC driver/factory/classloader |
| Pool exhausted / timeout waiting for idle object | Connection leak, maxTotal quá nhỏ, DB chậm hoặc quá tải |
| SSLHandshakeException từ JDBC driver | DB TLS trust/hostname/certificate và driver SSL options |
| Connection is closed / validation failed | Idle connection bị DB/LB thu hồi, validation policy không phù hợp |
| SQL syntax error / permission denied | Query/schema/GRANT, thường xảy ra sau khi đã lấy Connection |

Khi nhận một SQLException, xem SQLState, vendor code và cause chain; không xuất connection string chứa secret, full stack trace hoặc credentials ra HTTP response.

### 12.2. Pool timeout khác JNDI timeout

Ví dụ:

~~~text
Cannot get a connection, pool error Timeout waiting for idle object
~~~

nghĩa là ứng dụng đã có DataSource nhưng không lấy được Connection trong thời gian chờ. Kiểm tra:

1. Mọi Connection, Statement và ResultSet được đóng theo try-with-resources chưa?
2. maxTotal, maxIdle, maxWaitMillis trong đúng factory có hiệu lực không?
3. Có long-running transaction hoặc query khóa hàng không?
4. DB server có chạm connection limit không?
5. Có nhiều Context/node dùng chung database mà cộng tổng pool size vượt DB quota không?
6. Có abandoned connection logging/profiling trong môi trường thử nghiệm không?

Không tăng maxTotal vô hạn để che connection leak. Sau redeploy, nếu leak gây giữ classloader/driver cũ, cần kiểm tra cleanup và pool lifecycle.

### 12.3. Thử riêng hai bước trong code

~~~java
Object obj = new InitialContext()
        .lookup("java:comp/env/jdbc/OrdersDB");
if (!(obj instanceof javax.sql.DataSource)) {
    throw new IllegalStateException("Wrong configured resource type");
}

javax.sql.DataSource ds = (javax.sql.DataSource) obj;
// Nếu đến đây, bước naming và type check đã qua.
try (java.sql.Connection c = ds.getConnection()) {
    boolean ok = c.isValid(2);
    // Đo connectivity, không ghi hostname/secret vào response.
}
~~~

Trên production, health checks không nên mở một Connection mới ở tần suất quá cao. Sử dụng monitoring đã có của pool và readiness check hợp lý để không tạo thêm tải khi DB đang sự cố.

## 13. Nhìn vào exception cause chain thay vì dòng đầu

Một lỗi tạo resource có thể được Tomcat gói nhiều lớp:

~~~text
javax.naming.NamingException: Cannot create resource instance
  Caused by: java.lang.ClassNotFoundException: org.postgresql.Driver
~~~

hoặc:

~~~text
javax.naming.NamingException: ...
  Caused by: java.sql.SQLException: Could not create connection
    Caused by: java.net.ConnectException: Connection refused
~~~

Hai lỗi đều có NamingException ngoài cùng nhưng cách xử lý khác nhau hoàn toàn: lỗi đầu cần kiểm tra JDBC driver visibility; lỗi sau cần kiểm tra DB endpoint/network.

### 13.1. Bảng phân loại nguyên nhân theo loại exception

| Exception | Ý nghĩa chung | Không nên làm |
|---|---|---|
| NameNotFoundException | Tên/subcontext không được bind tại vị trí đang lookup | Đổi mật khẩu DB ngay |
| NoInitialContextException | Không có InitialContext/provider thích hợp trong runtime hiện tại | Tạo remote JNDI service không rõ nguồn |
| NamingException với ClassNotFoundException | Factory/driver/type không thể nạp | Tăng pool size |
| ClassCastException | Object không phải type code đang cast hoặc classloader identity khác | Ép cast bằng reflection tùy ý |
| SQLException tại getConnection | Database/pool/credential/network | Đổi ResourceLink.name bừa |
| LinkageError/NoClassDefFoundError | JAR/dependency/classloader version | Copy ngẫu nhiên nhiều JAR vào lib |
| IllegalStateException sau shutdown | Dùng resource/context đã ngừng hoạt động | Giữ thread và reference cũ sau redeploy |

### 13.2. Log vừa đủ để biết môi trường

Khi gặp lỗi, có thể log các trường an toàn:

- Context path và phiên bản deploy.
- Logical JNDI name (jdbc/OrdersDB).
- Giai đoạn lỗi: context, lookup, create, cast, borrow, query.
- Exception class, normalized error category, correlation/request ID.
- Tomcat instance ID và thời gian bắt đầu service.
- SQLState/driver error category ở phạm vi đã được phê duyệt.

Không log password, full JDBC URL có query chứa token, connection properties chứa secret, raw environment, toàn bộ JNDI tree hoặc private certificate. Log tên resource thường đủ để khoanh vùng trước khi mở thêm debug.

## 14. Khi deploy/redeploy, cấu hình resource có thể thay đổi thế nào?

Một ứng dụng có thể chạy tốt sau cold start nhưng lỗi sau reload, hoặc chạy ở staging nhưng thiếu binding ở production. Hãy điều tra quá trình deploy thay vì mặc định do code Java.

### 14.1. Tách cấu hình ứng dụng và cấu hình instance

~~~text
Application artifact:
  orders.war
    WEB-INF/web.xml
    META-INF/context.xml (nếu được triển khai theo chính sách)

Tomcat instance configuration:
  CATALINA_BASE/conf/context.xml
  CATALINA_BASE/conf/Catalina/localhost/orders.xml
  CATALINA_BASE/conf/server.xml
  CATALINA_BASE/lib/  (JDBC driver/factory visibility)
~~~

WAR có thể được deploy đồng nhất nhưng Context descriptor ở máy A khác máy B. Kết quả là một node bind jdbc/OrdersDB đúng, node khác thiếu ResourceLink hoặc dùng URL database khác.

Đừng chỉ so hash WAR khi điều tra lỗi JNDI; so cấu hình được cung cấp cho Tomcat instance, secret delivery, classpath và deployment logs.

### 14.2. Thay server.xml không đồng nghĩa reload Resource ngay

GlobalNamingResources thuộc cấu hình Server trong server.xml. Không giả định copy một server.xml mới hoặc sửa Resource trong file đã chạy sẽ lập tức cập nhật DataSource của những webapp đang phục vụ request.

Tương tự, sửa một Context descriptor có thể kích hoạt reload/redeploy tùy Host deployment policy, ảnh hưởng session, pool và request đang chạy. Lập kế hoạch thay đổi có drain/rollback và xác minh tài nguyên sau đó.

### 14.3. Tomcat context default không phải global pool

Nếu từng WAR có default Context Resource riêng, khi redeploy WAR A, pool của A có thể bị đóng và tái tạo; pool của WAR B vẫn tồn tại theo vòng đời Context B. Ngược lại, với global ResourceLink, nhiều ứng dụng có thể phụ thuộc vào cùng tài nguyên Server scope.

Do đó việc chọn scope ảnh hưởng lifecycle và blast radius khi restart, thay đổi credential hoặc pool exhaustion, chứ không chỉ đến cú pháp lookup.

### 14.4. Context root và parallel deployment

Tomcat có thể chạy nhiều version song song như:

~~~text
orders##001.war
orders##002.war
~~~

Cả hai có thể phục vụ cùng context path /orders theo cơ chế parallel deployment nhưng là **Context riêng**. Tùy cách cấu hình, chúng có thể nhận những Resource local khác nhau hoặc cùng ResourceLink global. Khi lỗi chỉ xảy ra với một nhóm session, kiểm tra Context version, path descriptor và resource binding của chính version đó.

### 14.5. Đừng tạo DataSource ngoài lifecycle để “dự phòng”

Một workaround nguy hiểm là khi lookup thất bại, code tự tạo DataSource mới với credential hardcoded trong WAR. Điều đó che lỗi deploy, phân tán secret, có thể tạo pool không được quản lý và làm startup fail-open.

Với resource bắt buộc cho nghiệp vụ, ưu tiên **fail fast**: báo lỗi init/deployment rõ ràng, để health/readiness phản ánh chưa sẵn sàng, rồi sửa cấu hình instance. Chỉ dùng fallback khi đó là một chiến lược được thiết kế rõ, an toàn và đã có test.

## 15. JNDI từ framework, annotation và library

Không phải mọi ứng dụng gọi trực tiếp new InitialContext(). Một framework có thể đọc tên JNDI từ property, annotation hoặc deployment descriptor rồi lookup thay.

### 15.1. Ví dụ jakarta.annotation.Resource

Trong một component do container hỗ trợ injection, có thể khai báo:

~~~java
import jakarta.annotation.Resource;
import javax.sql.DataSource;

public class OrdersServlet extends jakarta.servlet.http.HttpServlet {
    @Resource(lookup = "java:comp/env/jdbc/OrdersDB")
    private DataSource ds;
}
~~~

Tùy loại component và cách Tomcat thực hiện annotation processing, injection phải được container hỗ trợ tại vị trí đó. Nếu tạo đối tượng bằng new OrdersServlet() hoặc một factory tùy ý ngoài container, đừng mặc định annotation sẽ được xử lý. Ngoài ra, nếu ứng dụng/framework đã dùng injection cơ chế riêng, cần xác định framework lookup trực tiếp tên đầy đủ hay một alias.

### 15.2. Framework lookup alias

Ví dụ một framework được cấu hình với:

~~~properties
app.datasource.jndi-name=java:comp/env/jdbc/OrdersDB
~~~

Ứng dụng phải truyền property này cho đúng thành phần thực hiện lookup; tên app.datasource.jndi-name ở đây chỉ là một property minh họa, **không phải** cấu hình tiêu chuẩn của một framework cụ thể. Một cấu hình kiểu Spring hoặc Jakarta EE có thể dùng key khác.

Khi điều tra framework startup exception, hãy tìm log root cause xem nó lookup **tên nào** và ở **đâu**. Không mặc định property được load chỉ vì nó tồn tại trong một file packaged.

### 15.3. Ảnh hưởng của JDK/Tomcat migration

Nâng từ Tomcat 9 lên Tomcat 10.1 thay đổi namespace Servlet/Jakarta EE APIs từ javax.servlet sang jakarta.servlet. Tuy nhiên:

- javax.naming.InitialContext vẫn là API JDK.
- javax.sql.DataSource vẫn là JDBC interface trong JDK.
- Một số loại resource khác như Jakarta Mail chuyển sang namespace jakarta.mail.
- Custom factory/driver có thể yêu cầu nâng version và classloader placement.

Đừng thực hiện thao tác tìm-thay javax. thành jakarta. trên mọi file mã nguồn/JNDI XML. Cần phân loại API nào thuộc Jakarta EE và API nào thuộc Java SE.

### 15.4. Cảnh giác khi chạy embedded Tomcat

Trong mô hình embedded Tomcat (ví dụ ứng dụng chạy bằng java -jar và tự khởi tạo container), cách cung cấp Context/Resource/naming có thể khác so với cài Tomcat standalone có conf/server.xml và conf/Catalina/localhost. Chỉ đặt file vào một đường dẫn quen thuộc trên đĩa không có nghĩa embedded container sẽ đọc file đó.

Khi dùng embedded, cần xác định framework/bootstrap tạo Tomcat, bật naming và khai báo Resource ở runtime nào. Không lấy cấu hình server.xml của standalone rồi khẳng định nó áp dụng trực tiếp cho mọi embedded Tomcat.

## 16. Làm thế nào xác minh global resources đã tồn tại?

Tomcat Manager cung cấp giao diện text quản trị, trong đó có endpoint liệt kê **global** JNDI resources:

~~~text
GET /manager/text/resources
GET /manager/text/resources?type=javax.sql.DataSource
~~~

Theo Tomcat Manager How-To, endpoint này trả danh sách global resources cùng type phù hợp. Ví dụ chỉ chạy trong management network được phép, với user có quyền Manager text thích hợp:

~~~sh
curl --user tomcat-operator --get \
  --data-urlencode 'type=javax.sql.DataSource' \
  'https://tomcat-admin.example.internal/manager/text/resources'
~~~

Không truyền password thẳng trong command line; với --user username curl thường nhắc nhập mật khẩu. Bảo vệ Manager qua HTTPS, allowlist/VPN và tài khoản riêng; không mở Manager ra Internet.

### 16.1. Điều endpoint này chứng minh và không chứng minh

**Có thể chứng minh:** tài nguyên global với tên/type tương ứng xuất hiện ở namespace Server và được Manager liệt kê.

**Không chứng minh:** /orders có ResourceLink, java:comp/env/jdbc/OrdersDB có thể lookup, JDBC driver load được, pool tạo Connection thành công hoặc SQL chạy được.

Đừng thấy global resource xuất hiện trong /manager/text/resources rồi tuyên bố mọi WAR đã truy cập được. Phải kiểm tra local binding trong đúng Context.

### 16.2. Không liệt kê toàn bộ JNDI qua HTTP công cộng

JNDI tree có thể để lộ tên database, cấu trúc môi trường, tên mail sessions và một số thông số nhạy cảm. Một endpoint tự viết cho phép client cung cấp tùy ý JNDI name để lookup rồi serialize object có rủi ro lớn. Nếu cần diagnostic endpoint, giới hạn tên được kiểm tra, trả kết quả tồn tại/không tồn tại và loại lỗi tổng quát, yêu cầu xác thực quản trị và không trả object/credential.

## 17. Tám case study theo triệu chứng

### 17.1. Staging chạy, production báo NameNotFoundException

**Bối cảnh:** staging dùng META-INF/context.xml trong WAR, có Resource jdbc/OrdersDB. Production có conf/Catalina/localhost/orders.xml riêng và không khai báo cùng Resource.

**Nguyên nhân:** descriptor ngoài WAR được ưu tiên theo chính sách triển khai; cấu hình Resource mà developer nhìn trong WAR không phải cấu hình được dùng ở production.

**Cách khắc phục:** xác định descriptor thực, so danh sách Resource/ResourceLink, triển khai binding trong Context descriptor production theo change process. Không cố gộp XML bằng cách copy các file vào cùng folder mà không hiểu deployment precedence.

### 17.2. Global DataSource có nhưng WAR không thấy

**Bối cảnh:** conf/server.xml có Resource jdbc/CoreDB trong GlobalNamingResources. Code gọi java:comp/env/jdbc/CoreDB. Context không có ResourceLink.

**Nguyên nhân:** namespace global không tự được công bố cho WAR.

**Cách khắc phục:** tạo ResourceLink tên local tương ứng:

~~~xml
<Context>
    <ResourceLink name="jdbc/CoreDB"
                  global="jdbc/CoreDB"
                  type="javax.sql.DataSource" />
</Context>
~~~

Sau đó xác minh lookup từ **đúng** Context. Không tạo một JNDI global lookup API tùy ý trong Servlet để bỏ qua thiết kế isolation.

### 17.3. Load balancer đưa traffic sang node có cấu hình khác

**Bối cảnh:** cả tomcat-a và tomcat-b chạy cùng orders.war. Node A có ResourceLink; node B thiếu hoặc ResourceLink.global sai.

**Triệu chứng:** request luân phiên thành công/thất bại, hoặc chỉ một nhóm session gặp lỗi do sticky routing.

**Cách khắc phục:** chuẩn hóa và kiểm tra cấu hình từng node (Context descriptor, GlobalNamingResources, secret, driver JAR), có readiness test trước đưa node vào pool. GlobalNamingResources của node A không tự đồng bộ sang node B.

### 17.4. Driver ClassNotFound sau khi di chuyển JAR

**Bối cảnh:** Tomcat default DataSource factory tạo pool, nhưng JDBC driver chỉ còn trong WEB-INF/lib của WAR sau đợt đóng gói mới.

**Triệu chứng:** NamingException hoặc SQLException có cause ClassNotFoundException, No suitable driver, factory initialization failure.

**Cách khắc phục:** đưa driver JAR vào thư viện được container factory nhìn thấy, xác nhận driver version tương thích với JDK/DB, kiểm tra không có nhiều bản trùng. Không tải JAR từ Internet rồi thêm tùy tiện vào production.

### 17.5. Lookup được DataSource, nhưng connection pool timeout

**Bối cảnh:** InitialContext.lookup trả DataSource; request bị chặn chờ pool.

**Nguyên nhân:** hết Connection, connection leak, DB chậm hoặc DB connection limit; không phải missing JNDI name.

**Cách khắc phục:** theo dõi active/idle/waiters, kiểm tra việc đóng Connection, query latency, DB health. Điều chỉnh maxTotal dựa trên capacity và connection budget toàn bộ app/node, không chỉ một WAR.

### 17.6. JNDI ngừng hoạt động sau khi đổi JVM startup

**Bối cảnh:** ứng dụng từng chạy tốt, sau deploy script có -Dcatalina.useNaming=false hoặc Context useNaming bị tắt.

**Nguyên nhân:** naming không được bật dù Resource XML còn tồn tại.

**Cách khắc phục:** kiểm tra JVM arguments thực của process, Context settings và Catalina log; khôi phục naming theo chính sách và reload/restart được kiểm soát. Không thêm remote LDAP InitialContextFactory để “sửa” local naming context.

### 17.7. Có environment variable nhưng JNDI lookup vẫn thất bại

**Bối cảnh:** OS đã có ORDERS_DB_URL nhưng code vẫn lookup java:comp/env/jdbc/OrdersDB; Context chưa cấu hình Resource.

**Nguyên nhân:** System.getenv và java:comp/env khác nguồn. Biến môi trường tự nó không tạo DataSource JNDI.

**Cách khắc phục:** chọn một contract nhất quán: cấu hình JNDI Resource dùng URL lấy từ cơ chế deploy được hỗ trợ, hoặc chuyển code sang dùng môi trường/framework datasource theo thiết kế. Không âm thầm fallback sang URL hardcoded.

### 17.8. Background thread lỗi sau Context reload

**Bối cảnh:** scheduler giữ tham chiếu tới InitialContext, Session Manager hoặc custom factory object thuộc WAR cũ, chạy tiếp sau khi reload.

**Nguyên nhân:** thread/classloader lifecycle không được cleanup; naming context của webapp cũ có thể đã unbind và pool cũ đóng.

**Cách khắc phục:** ngừng scheduler khi Context bị destroy, giải phóng references, tránh static field ở shared JAR giữ object của WAR, khởi tạo lại tài nguyên thuộc phiên bản Context mới.

## 18. Ví dụ kiểm chứng không làm lộ cấu hình

Để xác nhận từng tầng, có thể triển khai một Servlet kiểm thử trong **staging** hoặc management-only Context. Không công khai API cho phép người dùng chọn bất kỳ JNDI name.

~~~java
package com.example.orders;

import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.sql.Connection;
import java.sql.SQLException;
import javax.naming.Context;
import javax.naming.InitialContext;
import javax.naming.NamingException;
import javax.sql.DataSource;

@WebServlet("/internal/jndi-check")
public class JndiCheckServlet extends HttpServlet {
    private static final String NAME =
            "java:comp/env/jdbc/OrdersDB";

    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) throws IOException {
        response.setContentType("text/plain;charset=UTF-8");
        response.setHeader("Cache-Control", "no-store");
        // Endpoint phải được bảo vệ bằng auth/network ACL khi deploy.
        try {
            Context env = (Context) new InitialContext()
                    .lookup("java:comp/env");
            Object found = env.lookup("jdbc/OrdersDB");
            if (!(found instanceof DataSource)) {
                response.setStatus(503);
                response.getWriter().println("jndi-type-error");
                return;
            }

            DataSource ds = (DataSource) found;
            try (Connection conn = ds.getConnection()) {
                boolean ok = conn.isValid(2);
                response.setStatus(ok ? 200 : 503);
                response.getWriter().println(
                        ok ? "jndi-and-db-ready" : "db-not-ready");
            }
        } catch (NamingException e) {
            // Server log riêng theo exception class và logical name;
            // HTTP response không nên chứa root cause nhạy cảm.
            response.setStatus(503);
            response.getWriter().println("jndi-unavailable");
        } catch (SQLException e) {
            response.setStatus(503);
            response.getWriter().println("db-unavailable");
        }
    }
}
~~~

Biến NAME được khai báo minh họa logical JNDI name; ứng dụng chỉ sử dụng đúng một tên cố định, không nhận tên qua query string. Khi vận hành thật, có thể bỏ biến không dùng hoặc dùng trong structured logging được bảo vệ. Test này chứng minh lookup và kết nối từ chính Context đang chạy, nhưng chỉ bao phủ một DataSource và một database operation nhỏ.

### 18.1. Đọc kết quả đúng

| HTTP body | Kết luận bước đầu |
|---|---|
| jndi-and-db-ready | Naming, type và thử kết nối thành công tại thời điểm lấy mẫu |
| jndi-type-error | Tên có binding nhưng object sai type với DataSource |
| jndi-unavailable | Có NamingException: cần xem server-side cause và scope |
| db-unavailable | Đã qua naming/type nhưng getConnection hoặc validation thất bại |

Không coi một HTTP 200 duy nhất là bằng chứng pool sẽ luôn có Connection khi traffic tăng; health check là một mẫu đo, không phải load test.

### 18.2. Kịch bản lỗi có chủ đích trên staging

Lập các ca kiểm thử, luôn thay đổi từng tham số trong môi trường được phép:

1. Đổi tên lookup từ jdbc/OrdersDB thành jdbc/DoesNotExist: kỳ vọng NameNotFoundException.
2. Đưa Resource chỉ vào GlobalNamingResources mà bỏ ResourceLink: local lookup không có binding.
3. Tạo ResourceLink.global trỏ tên global không tồn tại: lookup/link resolution thất bại.
4. Đổi Resource.type sang kiểu không tương thích: type check/cast hoặc resource factory có lỗi.
5. Thiếu JDBC driver: factory/driver loading hoặc getConnection thất bại.
6. Chặn cổng DB: lookup có thể qua, getConnection trả network/SQL error.
7. Dùng user DB không đủ quyền: lookup qua, query bị từ chối theo quyền DB.
8. Triển khai cùng WAR trên hai node, cố tình thiếu cấu hình ở node staging thứ hai: phát hiện drift.
9. Redeploy Context nhiều lần: kiểm tra resource cleanup và không có classloader leak.
10. Chạy JNDI lookup từ Java main ngoài Tomcat: cho thấy environment naming của WAR không tự tồn tại.

### 18.3. Thử qua curl

Nếu chỉ có endpoint test nội bộ với authentication và host staging:

~~~sh
curl -i https://staging.example.internal/orders/internal/jndi-check
~~~

Ghi lại status, body tổng quát, Context/version và thời gian. Không thêm query parameter tùy ý để hiển thị password, full JDBC URL hoặc stack trace. Không dùng endpoint này làm cửa hậu quản trị production.

## 19. Ma trận troubleshooting nhanh

| Triệu chứng | Nguyên nhân có khả năng | Hành động ưu tiên |
|---|---|---|
| Name jdbc/... is not bound | Resource/ResourceLink.name thiếu hoặc sai | Xem local Context và exact lookup string |
| Namespace java:comp/env không có | useNaming=false, catalina.useNaming=false hoặc runtime sai | Kiểm tra JVM flags, Context và nơi code chạy |
| Global resource có nhưng app không tra được | Thiếu ResourceLink | Tạo mapping global → local đúng type |
| Staging thành công, production không | External Context descriptor hoặc secret/driver khác | So descriptor thực và startup logs |
| Chỉ một WAR lỗi, WAR khác đúng | Resource ở Context khác hoặc tên khác | Xác định owner Context và scope riêng |
| Một phần request fail sau load balancer | Configuration drift giữa Tomcat nodes | Kiểm tra từng node, không chỉ WAR |
| Thay tên Context làm lookup hỏng | Descriptor filename không tương ứng app mới | Kiểm tra WAR/Context name, ROOT/## versions |
| Environment.override không theo ý | Nhầm quy tắc override giữa Context và web.xml | Xem Environment.override cùng env-entry |
| Chỉ thêm resource-ref nhưng không có DB | Chưa cấu hình factory/Resource đầy đủ | Khai báo Resource với driver/url/credentials |
| javax.naming.NoInitialContextException | Ngoài Tomcat hoặc thiếu provider/naming | Kiểm tra runtime và InitialContext path |
| Cannot create resource instance | Factory, classloader hoặc config sai | Đọc nested cause của NamingException |
| ClassNotFoundException: JDBC Driver | Driver không nằm trên classloader phù hợp | Xác minh JAR ở lib chung và version |
| ClassCastException sau lookup | Wrong type/duplicate classloader | Xem Resource.type, classloader identity |
| Pool borrow timeout | Connection leak/exhaustion/DB lag | Pool metrics và try-with-resources |
| Database login failed | Credential không đúng hoặc đã rotate | Kiểm tra secret delivery và DB account |
| SQLException về TLS DB | JDBC TLS trust/cert/hostname | Kiểm tra driver SSL mode, CA và DB cert |
| Lookup chạy nhưng query permission denied | DB GRANT/schema, không phải JNDI name | Xác minh quyền DB least privilege |
| Resource bị mất sau redeploy | Context reload tạo scope mới hoặc thread cũ dùng reference cũ | Kiểm tra lifecycle, pool close, WAR version |
| App custom factory không tìm được | Class/factory thiếu dependency ở common loader | Sửa packaging/classpath và ObjectFactory |
| Manager global resources list được nhưng WAR lỗi | Manager chỉ thấy global, không kiểm tra local ResourceLink | Test java:comp/env trong đúng WAR |
| Hai WAR dùng cùng tên Resource nhưng pool khác nhau | Mỗi Context có Resource riêng | Nếu cần chia sẻ thực sự, dùng global+ResourceLink |
| Nâng Tomcat 9 → 10 làm lỗi mail/session | Jakarta EE API migration không đầy đủ | Kiểm tra jakarta.mail vs javax.mail, giữ javax.naming/javax.sql |

Với mọi triệu chứng, hãy phân loại **naming, factory, type, resource operation hay deploy** trước khi chạm cấu hình.

## 20. Runbook xử lý sự cố production

Quy trình dưới đây ưu tiên xác định phạm vi và nguyên nhân trước khi thay đổi tài nguyên trong hệ thống đang phục vụ người dùng.

### Bước 1. Xác định chính xác Context và node

Ghi lại:

- Host và node Tomcat thực tế đang xử lý request.
- Context path (/orders), version và artifact deployment.
- CATALINA_BASE của JVM đó, tên Engine/Host thực.
- Thời điểm lỗi bắt đầu, có restart/redeploy/secret rotation hay không.

Nếu chỉ xảy ra một số request, kiểm tra load balancer routing và các node khác trước khi sửa code.

### Bước 2. Ghi nguyên chuỗi JNDI lookup

Ví dụ:

~~~text
java:comp/env/jdbc/OrdersDB
~~~

Không tóm tắt thành “DB Orders”, vì thiếu prefix, sai case hoặc đảo global/local name là đủ để gây NameNotFoundException.

### Bước 3. Kiểm tra naming đã được bật

Kiểm tra Context.useNaming và JVM property catalina.useNaming, cùng khả năng code đang chạy trong Context được quản lý. Nếu chạy trong Java main ngoài container, test đó không dùng cùng namespace và không đại diện cho WAR.

### Bước 4. Xác định nơi cấu hình Resource thật

So thứ tự:

1. Conf Context descriptor riêng ứng dụng có tồn tại không?
2. Embedded META-INF/context.xml có được Host cho phép/được copy không?
3. Default conf/context.xml hoặc Host context.xml.default có thêm resource không?
4. Có khai báo GlobalNamingResources trong server.xml không?
5. Nếu global, Context đã có ResourceLink đúng tên/type chưa?
6. Có trùng tên Resource/ResourceLink, hoặc Environment bị override không?

Không sửa tất cả các file một lần. Xác định **đúng file đang có hiệu lực** trước khi điều chỉnh.

### Bước 5. Phân loại exception

~~~text
NameNotFoundException -> tìm tên/scope/ResourceLink
NamingException + factory cause -> factory/classloader/dependency
ClassCastException -> sai type hoặc classloader identity
SQLException tại getConnection -> DB/network/pool
SQLException tại query -> SQL/schema/permissions
~~~

Một HTTP 500 không đủ để chọn hướng xử lý; xem log của ứng dụng và Catalina với correlation ID, không hiển thị stack trace ra client.

### Bước 6. Kiểm tra factory và driver visibility

Với Tomcat-managed DataSource, xác minh JDBC driver JAR trong lib được common classloader nhìn thấy và không có version xung đột. Với custom factory, xem factory class có implement ObjectFactory và các dependency có visible hay không.

### Bước 7. Kiểm tra resource operation

Nếu lookup thành công, kiểm tra type, thử getConnection với thời hạn phù hợp và một query/validation vô hại. Nếu thất bại, chuyển hướng điều tra sang DB. Không thay JNDI local name hoặc ResourceLink nếu name đã resolve đúng.

### Bước 8. So sánh theo môi trường/nodes

So các yếu tố an toàn để tiết lộ:

- Hash/version cấu hình Resource và Context descriptor (sau khi loại bí mật).
- Resource name, ResourceLink name/global/type.
- Driver và pool implementation/version.
- Tomcat, Java, deployment version.
- Secret version/reference và timestamp rotation, không log giá trị secret.

Một rolling deployment phải có validation trên từng node, không chỉ trên node đầu tiên.

### Bước 9. Thay đổi có rollback

Thiết kế patch nhỏ nhất: ví dụ thêm một ResourceLink, sửa một tên lookup hoặc khôi phục driver trong common lib. Dự phòng shutdown/reload ảnh hưởng pool và session.

Không sửa runtime bằng JMX invoke hoặc tạo JNDI Resource mới ngoài cấu hình quản lý nếu không có quy trình phê duyệt, kiểm chứng persistence và rollback.

### Bước 10. Kiểm thử end-to-end và đóng sự cố

Sau thay đổi:

1. Xác minh local JNDI lookup trong đúng Context.
2. Xác minh object type và thử resource operation.
3. Xác minh mọi node và mọi parallel Context version có yêu cầu tương ứng.
4. Xem app readiness, JDBC pool metrics và tỷ lệ lỗi request.
5. Đảm bảo không tạo thêm thread/pool leak sau redeploy.
6. Xóa diagnostic endpoint tạm hoặc thu hẹp quyền như kế hoạch.
7. Ghi root cause dạng: scope/name/factory/DB/deploy, cùng bài học phòng ngừa.

## 21. Bảo mật JNDI và giới hạn tin cậy

JNDI cho phép ứng dụng nhận object từ một naming service/container; một logical name không đương nhiên có nghĩa resource đó an toàn với mọi người dùng.

### 21.1. Không biến JNDI thành API tra cứu từ input tùy ý

Đây là một anti-pattern:

~~~java
String name = request.getParameter("name");
Object object = new InitialContext().lookup(name);
response.getWriter().println(object);
~~~

Một input không đáng tin không được phép điều khiển tên provider hoặc JNDI lookup tùy ý. Điều này có thể làm lộ cấu trúc nội bộ, tạo side effects qua factory hoặc mở bề mặt JNDI injection/lookup tới nguồn ngoài khi application có JNDI provider hỗ trợ.

Thiết kế an toàn hơn:

- Tra cứu theo danh sách logical name cố định đã được phê duyệt.
- Không chấp nhận URL kiểu ldap://, rmi:// hay factory class từ request.
- Không serialize object trả về thành HTTP response.
- Giới hạn quyền quản trị của diagnostic endpoint.
- Không dùng việc lookup thành công làm authorization check cho người dùng.

### 21.2. Scope không thay thế permission

ResourceLink giới hạn **tài nguyên nào được công bố** cho từng webapp qua naming context, nhưng không phải biện pháp duy nhất để cô lập tenant. Nếu hai ứng dụng dùng chung một DataSource với credential có quyền quá cao, chúng vẫn có thể đọc hoặc sửa dữ liệu không thuộc phạm vi mong muốn.

Cần phối hợp:

- Credential DB riêng theo ứng dụng/tenant khi cần.
- Quyền GRANT tối thiểu ở database và chính sách row-level/resource access.
- Network segmentation, database firewall và secret rotation.
- Cấu hình ResourceLink theo nguyên tắc least privilege.
- Rà soát quyền của WAR được phép chạy trên cùng Tomcat instance.

### 21.3. Quản lý secret và cấu hình

Một Resource có thể chứa password hoặc token trong XML. Cần:

1. Không commit file chứa secret thật vào Git hoặc image công khai.
2. Dùng secret manager hoặc cơ chế deploy đáng tin cậy để cấp credential.
3. Giới hạn quyền đọc config ở OS/container.
4. Không in raw server.xml/Context descriptor vào log lỗi.
5. Có quy trình rotate credential và khởi tạo lại DataSource/pool phù hợp.
6. Không đưa username/password vào query string URL thử nghiệm.
7. Tách biến cấu hình ứng dụng khỏi các cấu hình dùng chung của Server.

Nếu triển khai bằng property substitution trong Tomcat XML, phải xác minh nguồn property đã được cấu hình thực sự và cơ chế substitution của bản Tomcat. Không coi một chuỗi placeholder trong XML là bí mật được bảo vệ chỉ vì có dấu đô-la hoặc ngoặc nhọn.

### 21.4. Rò rỉ Connection và classloader cũng là rủi ro vận hành

Nếu ứng dụng không đóng Connection, DataSource pool cạn dẫn tới outage. Nếu custom factory hay scheduler giữ tham chiếu classloader cũ sau redeploy, bộ nhớ tăng và WAR có thể không được giải phóng. Việc kiểm soát lifecycle và chẩn đoán pool không chỉ là tối ưu hiệu năng mà còn là một phần availability/security.

## 22. Checklist trước khi phát hành

1. Đã xác định mỗi JNDI resource thuộc Context local hay GlobalNamingResources.
2. Mọi global resource cần truy cập từ WAR đều có ResourceLink local đúng tên/type.
3. Tên lookup đầy đủ trong code là java:comp/env/...; code dùng tên tương đối chỉ sau khi lấy env Context.
4. Không đặt java:comp/env vào Resource.name hoặc ResourceLink.name.
5. Đã kiểm tra case của resource name và cách đặt subcontext.
6. WEB-INF/web.xml mô tả resource-ref/resource-env-ref cần thiết đúng type/auth.
7. Context descriptor thực đang dùng đã được xác định, không chỉ xem META-INF/context.xml trong WAR.
8. Không có xung đột tên Resource và ResourceLink trong cùng Context.
9. Các Environment entries có override policy phù hợp khi web.xml chứa env-entry cùng tên.
10. Context useNaming bật, không có catalina.useNaming=false ngoài ý muốn.
11. Driver/factory classes nằm trên classloader phù hợp với người tạo resource.
12. Không đóng gói trùng JAR gây ClassCastException/LinkageError.
13. Resource.type phù hợp interface/class mà ứng dụng cast hoặc injection.
14. Đã phân biệt lookup thành công với getConnection và query thành công.
15. Pool maxTotal/maxWaitMillis/validation policy phù hợp khả năng của database.
16. Connection luôn được đóng trong try-with-resources; không đóng DataSource mỗi request.
17. Khi triển khai nhiều node, cấu hình tên/resource/secret/driver đồng nhất hoặc khác nhau có chủ đích.
18. Nếu parallel deployment, đã kiểm tra đúng Context version và resource lifecycle.
19. App có startup/readiness validation hợp lý cho resource bắt buộc.
20. Không có fallback bí mật hardcoded khi JNDI thất bại.
21. JDBC URL, password và configuration không được in ra HTTP hoặc log công cộng.
22. Diagnostic endpoint chỉ nội bộ và được bảo vệ hoặc bị gỡ sau sự cố.
23. Changes có rollback và đã kiểm thử reload/redeploy nếu liên quan.
24. Có metrics pool, connection timeouts, JNDI initialization errors và tần suất 5xx.
25. Đã xác minh ứng dụng chạy đúng Tomcat 10.1/Jakarta Servlet API, không thay nhầm javax.naming/javax.sql.

## 23. Câu hỏi tự kiểm tra

**Câu 1.** Một DataSource đã xuất hiện ở GlobalNamingResources nhưng lookup java:comp/env/jdbc/OrdersDB báo NameNotFoundException. Cần kiểm tra gì đầu tiên?

**Gợi ý:** Context đang chạy có ResourceLink.name=jdbc/OrdersDB trỏ đúng ResourceLink.global và type không? Global không tự công bố tới mọi WAR.

**Câu 2.** Resource ở conf/context.xml có nghĩa mọi WAR dùng chung một instance pool?

**Gợi ý:** Không. Default Context Resource được tạo theo mỗi Context. Muốn chia sẻ thực sự qua Server namespace, dùng GlobalNamingResources và ResourceLink với đánh giá isolation.

**Câu 3.** App chạy ở staging nhưng không chạy production mặc dù WAR giống nhau. File nào cần kiểm tra?

**Gợi ý:** CATALINA_BASE và Context descriptor ở production, đặc biệt conf/Catalina/localhost/orders.xml có thể ưu tiên hơn embedded META-INF/context.xml; cùng driver JAR và secret delivery.

**Câu 4.** Khi lookup trả DataSource nhưng getConnection báo SQL timeout, có nên đổi java:comp/env sang java:/comp/env?

**Gợi ý:** Không. Lookup đã thành công; kiểm tra pool, JDBC URL, database, network và connection leak.

**Câu 5.** Vì sao Java main độc lập có thể ném NoInitialContextException dù Servlet cùng code hoạt động?

**Gợi ý:** Standalone JVM không tự thừa hưởng per-webapp InitialContext do Tomcat tạo. Cần provider/runtime khác hoặc chạy code trong Context được quản lý.

**Câu 6.** Sau khi nâng Tomcat 9 lên 10.1, có nên sửa javax.sql.DataSource thành jakarta.sql.DataSource?

**Gợi ý:** Không. javax.sql và javax.naming là API Java SE/JDK. Phần chuyển namespace Jakarta chủ yếu ảnh hưởng API Jakarta EE như Servlet và Mail.

**Câu 7.** Nếu không tìm thấy org.postgresql.Driver, sửa ở đâu?

**Gợi ý:** Kiểm tra factory/pool được tạo bởi Tomcat và classloader nơi driver phải được visible; với Tomcat-managed default pool, common lib thường là vị trí phù hợp.

**Câu 8.** Việc dùng JNDI ResourceLink có giúp tự phân quyền hàng dữ liệu giữa hai tenant không?

**Gợi ý:** Không. Cần DB credential/GRANT, service authorization và tenant isolation thực sự; naming scope chỉ là một lớp.

## 24. Kết luận

Lỗi JNDI trên Tomcat dễ bị chẩn đoán sai vì cùng một request HTTP 500 có thể được gây ra bởi nhiều tầng: naming context không tồn tại, local name không được bind, ResourceLink sai, factory/driver không nạp được, ép kiểu sai hoặc DataSource đã tồn tại nhưng database không cấp Connection.

Ba nguyên tắc cần nhớ:

1. **Đúng namespace và đúng Context:** ứng dụng tra cứu tài nguyên qua java:comp/env; tài nguyên global chỉ được công bố khi có ResourceLink tương ứng.
2. **Đúng cấu hình thực và classloader:** kiểm tra precedence của Context descriptor, useNaming, library placement và lifecycle khi deploy/redeploy.
3. **Đúng giai đoạn lỗi:** tách NamingException khỏi ClassCastException và SQLException sau lookup; thay đúng lớp gây lỗi, không đổi mọi cấu hình cùng lúc.

Khi sử dụng Resource local hay global, lựa chọn không chỉ ảnh hưởng cú pháp mà còn ảnh hưởng cô lập ứng dụng, quyền database, tính sẵn sàng và blast radius. Một runbook tốt xác định instance/Context, đọc root cause, thử từng lớp và chỉ đánh dấu thành công sau khi đã xác nhận lookup cùng resource operation ở **mọi node** liên quan.

## 25. Tài liệu tham khảo chính thức

- Apache Tomcat 10.1 - JNDI Resources How-To: https://tomcat.apache.org/tomcat-10.1-doc/jndi-resources-howto.html
- Apache Tomcat 10.1 - JNDI DataSource Examples How-To: https://tomcat.apache.org/tomcat-10.1-doc/jndi-datasource-examples-howto.html
- Apache Tomcat 10.1 - The Context Container: https://tomcat.apache.org/tomcat-10.1-doc/config/context.html
- Apache Tomcat 10.1 - The GlobalNamingResources Component: https://tomcat.apache.org/tomcat-10.1-doc/config/globalresources.html
- Apache Tomcat 10.1 - The Host Container / Automatic Deployment: https://tomcat.apache.org/tomcat-10.1-doc/config/host.html
- Apache Tomcat 10.1 - System Properties (catalina.useNaming): https://tomcat.apache.org/tomcat-10.1-doc/config/systemprops.html
- Apache Tomcat 10.1 - Manager App How-To (List Global JNDI Resources): https://tomcat.apache.org/tomcat-10.1-doc/manager-howto.html
- Apache Tomcat 10.1 - Class Loader How-To: https://tomcat.apache.org/tomcat-10.1-doc/class-loader-howto.html
- Jakarta Servlet 6.0 Specification: https://jakarta.ee/specifications/servlet/6.0/
- Oracle Java - javax.naming.InitialContext API: https://docs.oracle.com/en/java/javase/21/docs/api/java.naming/javax/naming/InitialContext.html
- Oracle Java - javax.sql.DataSource API: https://docs.oracle.com/en/java/javase/21/docs/api/java.sql/javax/sql/DataSource.html
- Oracle Java - Java Naming and Directory Interface: https://docs.oracle.com/javase/tutorial/jndi/
