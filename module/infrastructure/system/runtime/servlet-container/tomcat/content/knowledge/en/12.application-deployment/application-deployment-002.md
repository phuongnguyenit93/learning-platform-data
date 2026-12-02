# Triển khai WAR, thư mục và Context descriptor

Tomcat có thể triển khai một web application từ **file WAR**, **thư mục ứng dụng đã giải nén** hoặc **Context descriptor**. Ba cách này liên quan chặt chẽ với nhau nhưng đại diện cho những nguồn thông tin khác nhau: WAR và thư mục chứa nội dung ứng dụng; Context descriptor mô tả cấu hình triển khai và có thể chỉ đến vị trí ứng dụng.

Để triển khai đúng, cần phân biệt ba khái niệm:

- **appBase** là thư mục mà một Host dùng để tìm các ứng dụng web được triển khai tự động.
- **docBase** là đường dẫn đến nội dung ứng dụng, thường là thư mục đã giải nén hoặc file WAR.
- **Context path** là phần đường dẫn URL đứng sau hostname và cổng, dùng để chọn ứng dụng, ví dụ **/orders**.

Tomcat kết hợp các thành phần này trong quá trình deploy. Hiểu đúng quy tắc đặt tên, vị trí descriptor và các thuộc tính của Host giúp triển khai có thể lặp lại, nâng cấp và rollback an toàn.

## 1. Các khái niệm nền tảng

### 1.1. Web application và Context

Một web application là đơn vị triển khai theo mô hình Servlet. Trong Tomcat, mỗi ứng dụng được quản lý bởi một **Context**. Context chứa cấu hình, classloader, tài nguyên, servlet, Filter, Listener và trạng thái vòng đời của ứng dụng.

Ví dụ:

~~~text
https://shop.example.com/orders/api/orders
                       └──────┬─────┘
                         Context path
~~~

Với URL trên, Context path là **/orders**. Phần còn lại **/api/orders** được dùng để ánh xạ đến Servlet trong ứng dụng.

Context path không phải đường dẫn vật lý trên ổ đĩa. Một ứng dụng có Context path **/orders** có thể nằm trong file WAR, thư mục dưới appBase hoặc một thư mục bên ngoài appBase được tham chiếu bằng docBase.

### 1.2. appBase

**appBase** là thuộc tính của Host, chỉ định thư mục chứa các ứng dụng web mà Host quản lý. Giá trị mặc định thường là **webapps**.

Ví dụ:

~~~xml
<Engine name="Catalina" defaultHost="localhost">
    <Host
        name="localhost"
        appBase="webapps"
        unpackWARs="true"
        autoDeploy="true" />
</Engine>
~~~

Nếu appBase là đường dẫn tương đối, Tomcat diễn giải theo cấu hình của instance, thông thường dựa trên CATALINA_BASE. Có thể dùng đường dẫn tuyệt đối nếu muốn đặt ứng dụng ở một vị trí cụ thể.

Bên trong appBase, Tomcat có thể phát hiện:

- File WAR, ví dụ **orders.war**.
- Thư mục ứng dụng đã giải nén, ví dụ **orders/**.
- Các tên đặc biệt như **ROOT.war** hoặc thư mục **ROOT/** cho ứng dụng gốc.

appBase thuộc Host. Nếu Tomcat có nhiều Host, mỗi Host có thể có appBase riêng.

### 1.3. docBase

**docBase** là đường dẫn tới nội dung web application mà Context sử dụng. Đường dẫn có thể trỏ đến:

- Một file WAR.
- Một thư mục ứng dụng đã giải nén.

docBase có thể là đường dẫn tuyệt đối hoặc đường dẫn tương đối theo quy tắc của Host/appBase. Khi ứng dụng được đặt trực tiếp trong appBase và Tomcat tự nhận diện từ tên WAR hoặc thư mục, thông thường không cần khai báo docBase; Tomcat suy ra từ artifact được phát hiện.

Ví dụ Context descriptor bên ngoài appBase có thể chỉ đến WAR nằm ở một thư mục triển khai riêng:

~~~xml
<Context docBase="/srv/tomcat-apps/orders/orders.war" />
~~~

Trong trường hợp này, docBase xác định nơi lưu nội dung ứng dụng; tên file descriptor sẽ quyết định Context path.

### 1.4. Context descriptor

Context descriptor là file XML cấu hình một Context cụ thể. Hai vị trí thường gặp:

- **META-INF/context.xml** bên trong WAR hoặc thư mục ứng dụng.
- **$CATALINA_BASE/conf/[engine]/[host]/[context].xml** bên ngoài ứng dụng.

Ví dụ với Engine tên Catalina và Host tên localhost:

~~~text
$CATALINA_BASE/
└── conf/
    └── Catalina/
        └── localhost/
            └── orders.xml
~~~

Descriptor này cấu hình Context của ứng dụng Orders. Nó có thể chứa thuộc tính Context, Resource, Environment, Valve hoặc các cấu hình được Tomcat hỗ trợ trong phạm vi Context.

Context descriptor khác với **WEB-INF/web.xml**. WEB-INF/web.xml là Servlet deployment descriptor, khai báo Servlet, Filter, Listener, mapping và metadata của ứng dụng. Context descriptor là cấu hình riêng của Tomcat cho Context.

## 2. Cấu trúc của một WAR

WAR (Web Application Archive) là file ZIP theo cấu trúc triển khai web application. Một WAR điển hình có dạng:

~~~text
orders.war
├── index.html
├── assets/
│   ├── app.css
│   └── app.js
├── WEB-INF/
│   ├── web.xml
│   ├── classes/
│   │   └── com/example/orders/
│   └── lib/
│       ├── orders-service.jar
│       └── json-library.jar
└── META-INF/
    └── context.xml
~~~

Ý nghĩa các thành phần:

| Thành phần | Vai trò |
|---|---|
| Tài nguyên ở root WAR | HTML, CSS, JavaScript, ảnh và tài nguyên có thể truy cập theo URL |
| WEB-INF/web.xml | Servlet deployment descriptor của ứng dụng |
| WEB-INF/classes | Class và resource của ứng dụng |
| WEB-INF/lib | Các thư viện JAR riêng của ứng dụng |
| META-INF/context.xml | Context descriptor tùy chọn dành cho Tomcat |

Nội dung bên trong **WEB-INF** không được truy cập trực tiếp qua HTTP. Container sử dụng các class, thư viện và metadata ở đây trong quá trình triển khai.

Một WAR hợp lệ cần có cấu trúc phù hợp với ứng dụng và Servlet API mục tiêu. Nếu WAR chứa class dùng namespace javax.servlet nhưng được triển khai trên Tomcat chỉ hỗ trợ jakarta.servlet, ứng dụng có thể gặp lỗi class loading hoặc không khởi động.

### 2.1. Kiểm tra nội dung WAR

Có thể xem danh sách file trong WAR bằng công cụ JDK:

~~~bash
jar tf orders.war
~~~

Có thể kiểm tra một số thành phần quan trọng:

- Có WEB-INF/classes hoặc WEB-INF/lib nếu ứng dụng cần chúng.
- Có WEB-INF/web.xml nếu ứng dụng sử dụng descriptor.
- Có META-INF/context.xml nếu ứng dụng đóng gói Context descriptor.
- Tên package và vị trí class đúng với cấu trúc Java.
- Không đóng gói nhầm file cấu hình môi trường, mật khẩu hoặc khóa riêng.

Không nên đưa file log, thư mục build tạm hoặc thư viện container đã được Tomcat cung cấp vào WAR nếu ứng dụng không có lý do rõ ràng.

## 3. Triển khai WAR trong appBase

Đây là cách phổ biến nhất. Đặt WAR vào appBase của Host, Tomcat sẽ suy ra Context path từ tên file.

Ví dụ appBase là **$CATALINA_BASE/webapps**:

~~~text
$CATALINA_BASE/webapps/
├── orders.war
├── admin.war
└── ROOT.war
~~~

Mapping thường gặp:

| Artifact trong appBase | Context path |
|---|---|
| orders.war | /orders |
| admin.war | /admin |
| ROOT.war | Context gốc, URL không có context prefix |

Tên file đóng vai trò quan trọng. Nếu đổi tên WAR, Context path có thể thay đổi theo.

### 3.1. Triển khai ứng dụng gốc

Ứng dụng có Context path rỗng được gọi là **ROOT application**. Tomcat nhận diện tên đặc biệt **ROOT.war** hoặc thư mục **ROOT** trong appBase.

Ví dụ:

~~~text
webapps/
├── ROOT.war
└── orders.war
~~~

Request đến:

~~~text
https://example.com/
~~~

sẽ được định tuyến đến ứng dụng ROOT nếu Host đó triển khai ROOT application.

Nếu đặt file tên **root.war** viết thường, Context path sẽ không tự động trở thành root theo quy tắc tên đặc biệt. Hãy dùng đúng tên **ROOT**.

### 3.2. Triển khai từ thư mục đã giải nén

Thay vì WAR, có thể đặt thư mục ứng dụng trực tiếp trong appBase:

~~~text
$CATALINA_BASE/webapps/
└── orders/
    ├── index.html
    ├── WEB-INF/
    │   ├── web.xml
    │   ├── classes/
    │   └── lib/
    └── META-INF/
        └── context.xml
~~~

Tomcat nhận diện thư mục **orders** và triển khai với Context path **/orders**.

Cách này thuận tiện cho phát triển hoặc khi hệ thống triển khai tạo ra một thư mục ứng dụng hoàn chỉnh. Tuy nhiên, trong production cần kiểm soát quyền ghi và tính nhất quán của file. Không nên sửa trực tiếp class hoặc resource trong thư mục đang chạy mà không có quy trình deploy rõ ràng.

### 3.3. WAR và thư mục được giải nén cùng tồn tại

Khi **unpackWARs** bật, Tomcat có thể giải nén WAR trong appBase thành thư mục cùng tên. Ví dụ:

~~~text
webapps/
├── orders.war
└── orders/
~~~

Đây có thể là trạng thái bình thường: WAR là artifact triển khai, thư mục là bản được giải nén để Tomcat sử dụng. Không nên xem hai mục này mặc nhiên là hai ứng dụng độc lập.

Hãy tránh chỉnh sửa thủ công thư mục đã giải nén trong khi WAR vẫn là nguồn triển khai chính. Khi redeploy, Tomcat có thể giải nén lại và ghi đè thay đổi. Hãy cập nhật WAR hoặc dùng một quy trình triển khai thư mục có kiểm soát.

## 4. Các thuộc tính Host điều khiển triển khai

Ba thuộc tính thường gặp là **deployOnStartup**, **autoDeploy** và **unpackWARs**.

~~~xml
<Host
    name="localhost"
    appBase="webapps"
    deployOnStartup="true"
    autoDeploy="true"
    unpackWARs="true" />
~~~

| Thuộc tính | Ý nghĩa | Thời điểm |
|---|---|---|
| deployOnStartup | Cho phép Host tìm và triển khai ứng dụng khi Tomcat khởi động | Startup |
| autoDeploy | Cho phép Host theo dõi và triển khai thay đổi trong appBase khi Tomcat đang chạy | Runtime |
| unpackWARs | Cho phép giải nén WAR thành thư mục ứng dụng | Khi deploy WAR |

Các giá trị mặc định thường là true trong cấu hình Host chuẩn, nhưng cần kiểm tra tài liệu và cấu hình hiệu lực của phiên bản đang chạy.

### 4.1. deployOnStartup

Khi deployOnStartup bật, Host tìm các ứng dụng đã được cấu hình để triển khai trong quá trình Tomcat khởi động. Nếu tắt, các ứng dụng trong appBase không được tự động triển khai ở bước startup đó.

Thuộc tính này hữu ích khi muốn kiểm soát rõ ứng dụng nào được deploy hoặc khi hệ thống dùng cơ chế triển khai riêng.

### 4.2. autoDeploy

autoDeploy cho phép Tomcat phát hiện ứng dụng mới hoặc thay đổi liên quan đến artifact trong appBase khi server đang chạy.

Ví dụ, khi WAR mới được đưa vào appBase, Host có thể phát hiện và triển khai ứng dụng. Hành vi theo dõi phụ thuộc background processing và cấu hình Host.

Trong production, autoDeploy cần được cân nhắc cùng quy trình phát hành. Nếu người dùng hoặc tiến trình không đáng tin cậy có thể ghi vào appBase, họ có thể kích hoạt triển khai code mới trong tiến trình Tomcat. Vì vậy, appBase phải được bảo vệ bằng quyền filesystem và quy trình phát hành có kiểm soát.

### 4.3. unpackWARs

Khi unpackWARs bật, Tomcat giải nén WAR vào thư mục ứng dụng trong appBase. Khi tắt, Tomcat có thể chạy ứng dụng trực tiếp từ WAR.

| unpackWARs | Kết quả |
|---|---|
| true | WAR được giải nén thành thư mục cùng tên |
| false | Ứng dụng được chạy trực tiếp từ WAR nếu cấu hình và loại ứng dụng hỗ trợ |

Giải nén WAR giúp việc truy cập tài nguyên và quan sát cấu trúc ứng dụng dễ dàng hơn. Chạy trực tiếp từ WAR giảm số lượng file triển khai trên filesystem, nhưng cần kiểm tra cách ứng dụng và các công cụ vận hành truy cập tài nguyên.

Không nên tự xóa thư mục đã giải nén khi Tomcat đang sử dụng nó. Hãy thực hiện redeploy hoặc undeploy theo quy trình phù hợp.

## 5. Context path được suy ra từ tên artifact

Khi triển khai tự động từ appBase, Tomcat sử dụng tên WAR hoặc thư mục để suy ra Context path.

Ví dụ:

~~~text
orders.war       -> /orders
admin.war        -> /admin
ROOT.war         -> Context gốc
reports/         -> /reports
~~~

Tên Context ảnh hưởng URL public của ứng dụng. Khi đổi tên artifact, URL có thể thay đổi nếu không có cấu hình deployment riêng.

### 5.1. Tên có dấu phiên bản song song

Tomcat hỗ trợ parallel deployment bằng cách đặt version vào tên ứng dụng với dấu phân cách **##**.

Ví dụ:

~~~text
webapps/
├── orders##001.war
└── orders##002.war
~~~

Cả hai artifact cùng thuộc Context path **/orders**, nhưng có version khác nhau. Cơ chế parallel deployment cho phép các phiên bản ứng dụng cùng tồn tại trong thời gian chuyển đổi. Session hiện có có thể tiếp tục gắn với phiên bản đã tạo session đó, trong khi request mới được định tuyến theo quy tắc chọn phiên bản hiện hành của Tomcat.

Cơ chế này hữu ích cho triển khai chuyển phiên bản mà không buộc mọi session cũ bị mất ngay lập tức. Tuy nhiên, cần kiểm tra tương thích session, serialization và tài nguyên dùng chung giữa các phiên bản.

### 5.2. Tránh đổi tên tùy tiện

Nếu ứng dụng được gọi từ reverse proxy, OAuth redirect URI, cookie path hoặc link nội bộ, đổi Context path có thể ảnh hưởng nhiều thành phần.

Trước khi đổi tên WAR hoặc thư mục, hãy kiểm tra:

- URL được công bố cho client.
- Cấu hình reverse proxy và load balancer.
- Redirect URI của hệ thống đăng nhập.
- Cookie path và session behavior.
- Các lời gọi giữa những ứng dụng khác.
- Health check và monitoring endpoint.

## 6. Context descriptor trong META-INF/context.xml

Một ứng dụng có thể đóng gói Context descriptor tại:

~~~text
orders.war
└── META-INF/
    └── context.xml
~~~

Khi Tomcat cho phép xử lý descriptor nhúng, file này cung cấp cấu hình Context cùng với ứng dụng.

Ví dụ:

~~~xml
<Context>
    <WatchedResource>WEB-INF/web.xml</WatchedResource>
    <Resource
        name="jdbc/OrdersDB"
        auth="Container"
        type="javax.sql.DataSource"
        factory="org.apache.tomcat.jdbc.pool.DataSourceFactory"
        maxActive="30"
        maxIdle="10"
        maxWait="10000"
        username="orders_user"
        password="change-me"
        driverClassName="org.postgresql.Driver"
        url="jdbc:postgresql://db.internal:5432/orders" />
</Context>
~~~

Ví dụ minh họa một Context resource. Các thuộc tính pool và factory phụ thuộc phiên bản pool được dùng; mật khẩu trong ví dụ chỉ là placeholder. Production nên lấy bí mật từ cơ chế quản lý secret phù hợp và giới hạn quyền truy cập descriptor.

### 6.1. Không đặt path tùy ý trong META-INF/context.xml

Khi Context được triển khai tự động từ WAR hoặc thư mục trong appBase, Context path được suy ra từ tên artifact. Vì vậy, không nên đặt thuộc tính path trong META-INF/context.xml để cố ép URL.

Ví dụ nên dùng:

~~~xml
<Context>
    <!-- Resource, Environment và cấu hình Context -->
</Context>
~~~

Tên WAR **orders.war** sẽ xác định Context path **/orders**.

### 6.2. deployXML

Thuộc tính **deployXML** của Host kiểm soát việc Tomcat có xử lý Context descriptor nhúng trong ứng dụng hay không. Trong cấu hình Host chuẩn, giá trị mặc định thường cho phép xử lý; người vận hành có thể tắt để hạn chế việc ứng dụng tự cung cấp cấu hình Context.

Khi deployXML tắt, Tomcat không sử dụng META-INF/context.xml của ứng dụng theo cách triển khai thông thường. Điều này hữu ích khi muốn tập trung quyền quản lý cấu hình Context vào người vận hành.

Cần kiểm tra đúng phiên bản và cấu hình Host trước khi dựa vào hành vi này.

### 6.3. Context descriptor nhúng và cấu hình môi trường

Đưa cấu hình môi trường vào WAR có thể làm artifact gắn chặt với một môi trường cụ thể. Ví dụ, URL database của development khác production.

Có thể giữ descriptor nhúng cho cấu hình mặc định không nhạy cảm, còn cấu hình môi trường đặt trong descriptor bên ngoài appBase. Cách tổ chức phải nhất quán với quy trình phát hành và chính sách bảo mật.

## 7. Context descriptor bên ngoài ứng dụng

Tomcat cho phép đặt Context descriptor riêng trong thư mục cấu hình của Host:

~~~text
$CATALINA_BASE/conf/Catalina/localhost/orders.xml
~~~

Với Engine **Catalina**, Host **localhost**, tên file **orders.xml** ánh xạ đến Context path **/orders**.

Ví dụ descriptor bên ngoài trỏ đến WAR đặt ngoài appBase:

~~~xml
<Context
    docBase="/srv/tomcat-apps/orders/orders.war"
    reloadable="false">

    <Resource
        name="jdbc/OrdersDB"
        auth="Container"
        type="javax.sql.DataSource"
        factory="org.apache.tomcat.jdbc.pool.DataSourceFactory"
        maxActive="30"
        maxIdle="10"
        maxWait="10000"
        username="orders_user"
        password="injected-at-deploy"
        driverClassName="org.postgresql.Driver"
        url="jdbc:postgresql://db.internal:5432/orders" />
</Context>
~~~

Đây là ví dụ cấu hình. Trong production, không nên lưu mật khẩu dạng rõ trong file nếu có cơ chế secret tốt hơn. Cần bảo vệ file descriptor bằng quyền filesystem phù hợp.

### 7.1. Tên file quyết định Context path

Ví dụ:

| Context descriptor | Context path |
|---|---|
| orders.xml | /orders |
| admin.xml | /admin |
| ROOT.xml | Context gốc |

Không cần khai báo path trong Context descriptor bên ngoài. Tomcat suy ra Context path từ tên file descriptor theo quy tắc đặt tên.

### 7.2. docBase khi ứng dụng nằm ngoài appBase

Nếu WAR hoặc thư mục ứng dụng nằm ngoài appBase, descriptor bên ngoài cần chỉ rõ docBase.

Ví dụ:

~~~xml
<Context docBase="/srv/tomcat-apps/orders" />
~~~

docBase có thể trỏ đến thư mục exploded hoặc WAR. Đường dẫn phải tồn tại, process Tomcat phải có quyền đọc và các file cần thiết phải sẵn sàng trước khi Context khởi động.

### 7.3. Không khai báo docBase thừa cho ứng dụng đã được nhận diện trong appBase

Khi WAR hoặc thư mục được triển khai trực tiếp từ appBase, Tomcat có thể suy ra docBase từ artifact. Việc khai báo thêm một Context descriptor tham chiếu lại cùng artifact có thể tạo ra cách triển khai chồng chéo hoặc khiến Host nhận diện ứng dụng theo nhiều nguồn.

Hãy chọn một nguồn triển khai rõ ràng:

- Artifact trong appBase với Context path suy ra từ tên.
- Hoặc descriptor bên ngoài appBase trỏ đến một docBase đặt riêng.

Nếu cần dùng descriptor bên ngoài nhưng docBase vẫn nằm trong appBase, hãy tuân thủ chính xác hướng dẫn của phiên bản Tomcat và tránh để cùng ứng dụng bị phát hiện như một deployment thứ hai.

### 7.4. External descriptor và META-INF/context.xml

Nếu tồn tại descriptor bên ngoài trong configBase, nó là nơi quản lý cấu hình Context của ứng dụng trong môi trường đó. Hai thuộc tính Host có vai trò khác nhau: **deployXML** quyết định có xử lý descriptor nhúng hay không; **copyXML** quyết định có sao chép descriptor nhúng vào configBase khi deploy hay không. Khi copyXML tắt, descriptor nhúng có thể được sử dụng trực tiếp từ ứng dụng thay vì được sao chép. Khi đã có descriptor bên ngoài cho Context, hãy xem đó là nguồn cấu hình được quản lý tại máy chủ và không giả định descriptor nhúng sẽ ghi đè nó.

Vì vậy, không nên giả định thay đổi META-INF/context.xml trong WAR sẽ luôn được áp dụng ngay khi ứng dụng đang chạy. Khi thay đổi Context descriptor, cần redeploy hoặc reload theo đúng cơ chế và kiểm tra file descriptor hiệu lực mà Host đang sử dụng.

## 8. Phân biệt server.xml, Context descriptor và WEB-INF/web.xml

Ba loại file có phạm vi cấu hình khác nhau:

| File | Vị trí | Phạm vi |
|---|---|---|
| server.xml | conf/server.xml | Server, Service, Connector, Engine, Host và các thành phần cấp máy chủ |
| Context descriptor | META-INF/context.xml hoặc conf/[engine]/[host]/[context].xml | Một Context cụ thể, cấu hình Tomcat cho ứng dụng |
| WEB-INF/web.xml | WEB-INF/web.xml trong ứng dụng | Servlet, Filter, Listener, URL mapping và deployment metadata theo Servlet |

Ví dụ:

- Đổi cổng HTTP 8080 thành 8081 là việc của Connector trong server.xml.
- Đổi appBase của một Host là việc cấu hình Host.
- Khai báo DataSource JNDI hoặc thuộc tính Context là việc của Context descriptor.
- Ánh xạ /api/orders đến OrderServlet là việc của WEB-INF/web.xml hoặc cơ chế đăng ký Servlet tương ứng.

Không nên đưa mọi cấu hình ứng dụng vào server.xml. Đặc biệt, cấu hình Context trực tiếp trong server.xml thường làm quá trình deploy/redeploy khó quản lý hơn. Dùng Context descriptor riêng giúp tách cấu hình ứng dụng khỏi cấu hình máy chủ.

## 9. Ví dụ triển khai WAR bằng appBase

Giả sử Tomcat có:

- CATALINA_BASE: **/opt/tomcat-instance**
- Host: **localhost**
- appBase: **webapps**
- Artifact: **orders.war**

Cấu trúc:

~~~text
/opt/tomcat-instance/
├── conf/
│   └── server.xml
└── webapps/
    └── orders.war
~~~

Host trong server.xml:

~~~xml
<Host
    name="localhost"
    appBase="webapps"
    deployOnStartup="true"
    autoDeploy="true"
    unpackWARs="true" />
~~~

Quy trình:

1. Build WAR từ source code.
2. Kiểm tra cấu trúc và dependency trong WAR.
3. Đưa WAR vào appBase theo quy trình phát hành.
4. Tomcat phát hiện WAR ở startup hoặc qua autoDeploy.
5. Tomcat tạo Context với path **/orders**.
6. Nếu unpackWARs bật, Tomcat giải nén ứng dụng thành thư mục **webapps/orders**.
7. Container đọc metadata, khởi tạo ứng dụng và ghi log deploy.
8. Gửi request kiểm tra endpoint của ứng dụng.

URL:

~~~text
http://localhost:8080/orders/
~~~

Không cần khai báo thêm docBase trong Context descriptor nếu Tomcat đã triển khai WAR trực tiếp từ appBase theo cách này.

## 10. Ví dụ triển khai từ thư mục bên ngoài appBase

Một số hệ thống đặt artifact ở thư mục riêng để phân quyền và quản lý release.

Ví dụ:

~~~text
/srv/tomcat-apps/
└── orders/
    ├── current/
    │   ├── WEB-INF/
    │   ├── META-INF/
    │   └── index.html
    └── releases/
        ├── 2026-11-01/
        └── 2026-11-15/

/opt/tomcat-instance/
└── conf/
    └── Catalina/
        └── localhost/
            └── orders.xml
~~~

Descriptor:

~~~xml
<Context docBase="/srv/tomcat-apps/orders/current" />
~~~

Ở đây:

- Tên file **orders.xml** xác định Context path **/orders**.
- docBase trỏ đến thư mục ứng dụng.
- Thư mục ứng dụng nằm ngoài appBase nên không bị Host tự phát hiện như một artifact khác trong webapps.
- Process Tomcat cần quyền đọc toàn bộ ứng dụng và quyền ghi vào các thư mục runtime cần thiết như work, temp hoặc log theo cấu hình.

Cách này tách artifact khỏi thư mục cấu hình máy chủ. Nó phù hợp khi quy trình phát hành quản lý release directory và descriptor bên ngoài.

Khi thay đổi thư mục current hoặc docBase, cần thực hiện theo quy trình redeploy/reload có kiểm soát để Context nạp đúng phiên bản.

## 11. Quy trình deploy production có kiểm soát

Một quy trình phát hành WAR an toàn nên có các bước rõ ràng:

### 11.1. Chuẩn bị artifact

- Build từ commit hoặc tag đã được duyệt.
- Kiểm tra dependency và Servlet namespace tương thích với Tomcat mục tiêu.
- Kiểm tra WEB-INF/web.xml và META-INF/context.xml nếu có.
- Chạy test và kiểm tra nội dung WAR.
- Tạo checksum để nhận diện đúng artifact.
- Lưu bản WAR trước đó để rollback.

### 11.2. Đưa artifact vào vị trí staging

Không nên copy file lớn trực tiếp vào tên WAR cuối cùng trong appBase khi Tomcat đang bật autoDeploy, vì Tomcat có thể phát hiện file khi nó chưa được ghi xong.

Một cách triển khai là:

1. Upload WAR vào thư mục staging nằm ngoài appBase.
2. Kiểm tra checksum và kích thước.
3. Đảm bảo file đã được ghi hoàn tất.
4. Thực hiện chuyển file vào vị trí cuối cùng theo thao tác rename/replace phù hợp với filesystem và quy trình vận hành.
5. Theo dõi log để xác nhận Tomcat nhận đúng artifact.

Nếu không thể dùng thao tác thay thế nguyên tử trên filesystem, hãy dùng quy trình undeploy/deploy có kiểm soát hoặc tạm dừng cơ chế autoDeploy trong cửa sổ phát hành.

### 11.3. Theo dõi quá trình khởi động Context

Sau khi deploy, kiểm tra:

- Log Catalina và log ứng dụng.
- Context có trạng thái started hay không.
- Servlet, Filter và Listener có khởi tạo thành công không.
- JNDI Resource và dependency có kết nối được không.
- Request health check trả kết quả đúng.
- Access log ghi nhận request vào Context mới.

Không nên chỉ dựa vào việc file WAR đã xuất hiện trong appBase để kết luận ứng dụng đã sẵn sàng.

### 11.4. Rollback

Nếu phiên bản mới không khởi động hoặc lỗi nghiệp vụ:

1. Ngừng nhận traffic hoặc đưa instance ra khỏi load balancer nếu quy trình yêu cầu.
2. Ghi nhận log và trạng thái lỗi trước khi thay đổi.
3. Redeploy artifact trước đó hoặc chuyển docBase về release đã biết tốt.
4. Reload/restart Context theo quy trình triển khai.
5. Kiểm tra health endpoint, session và kết nối dependency.
6. Đưa instance trở lại phục vụ khi đạt tiêu chí readiness.

Không nên xóa thủ công thư mục work hoặc thư mục ứng dụng đang chạy để rollback. Dùng cơ chế undeploy/redeploy hoặc thao tác phát hành được kiểm soát.

## 12. Quyền filesystem và bảo mật triển khai

Tomcat chạy dưới một tài khoản hệ điều hành. Tài khoản này cần quyền phù hợp với artifact và thư mục runtime.

| Đường dẫn | Quyền thường cần |
|---|---|
| appBase hoặc docBase | Đọc file WAR và nội dung ứng dụng |
| Context descriptor | Đọc cấu hình Context |
| conf | Đọc cấu hình máy chủ và ứng dụng |
| work | Ghi dữ liệu biên dịch và runtime theo nhu cầu |
| temp | Ghi file tạm |
| logs | Ghi log nếu dùng file handler |
| upload directory | Chỉ ghi nếu ứng dụng cần nhận upload |

Nguyên tắc:

- Không chạy Tomcat bằng tài khoản có quyền quản trị hệ điều hành nếu không cần thiết.
- Chỉ tài khoản phát hành được phép ghi vào appBase hoặc thư mục release.
- Không để người dùng web truy cập trực tiếp file cấu hình, WAR hoặc secret.
- Hạn chế quyền đọc Context descriptor vì có thể chứa thông tin kết nối và cấu hình nhạy cảm.
- Không để Manager application mở công khai nếu không có kiểm soát xác thực, mạng và TLS.
- Kiểm tra quyền ghi vào upload directory để tránh upload file tùy ý vào thư mục triển khai.
- Không cho phép ứng dụng tự ghi code hoặc JAR vào classpath đang chạy.

## 13. Các lỗi triển khai thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Ứng dụng không xuất hiện sau deploy | WAR đặt sai appBase hoặc Host không scan | Kiểm tra appBase, Host và log startup |
| URL trả 404 | Context path suy ra khác tên URL đang gọi | Kiểm tra tên WAR/thư mục/descriptor |
| Context không khởi động | Lỗi web.xml, classloading hoặc init | Đọc log Context startup và stack trace |
| WAR không giải nén | unpackWARs tắt hoặc quyền filesystem thiếu | Kiểm tra Host config và quyền thư mục |
| Thay đổi WAR không được nhận | autoDeploy tắt hoặc artifact không được phát hiện | Kiểm tra deployOnStartup, autoDeploy và log HostConfig |
| Context descriptor không có hiệu lực | Sai vị trí, sai tên file hoặc deployXML bị tắt | Kiểm tra configBase, tên Context và cấu hình Host |
| Ứng dụng chạy sai docBase | Descriptor trỏ nhầm WAR/thư mục | Kiểm tra đường dẫn và quyền đọc |
| Hai ứng dụng dùng cùng Context path | Nhiều nguồn deploy chồng chéo | Kiểm tra WAR, thư mục và descriptor cùng tên |
| Ứng dụng dùng cấu hình cũ | Descriptor hiệu lực khác file vừa sửa | Kiểm tra external descriptor và quá trình redeploy |
| ClassNotFoundException | Thiếu JAR hoặc class không đúng vị trí | Kiểm tra WEB-INF/classes và WEB-INF/lib |
| NoClassDefFoundError javax/jakarta | Dependency không tương thích Servlet API | Kiểm tra namespace và phiên bản thư viện |
| Ứng dụng khởi động nhưng request lỗi | Dependency, JNDI, database hoặc cấu hình runtime sai | Kiểm tra application log và health check |
| Tomcat không đọc được artifact | User hệ điều hành thiếu quyền | Kiểm tra owner, group và permission |
| WAR bị deploy khi upload chưa xong | Copy trực tiếp vào appBase khi autoDeploy đang bật | Dùng staging và chuyển file sau khi xác minh hoàn tất |

### 13.1. Kiểm tra log

Các log thường cần xem:

- catalina.out hoặc file log tương đương trên hệ điều hành.
- localhost log của Host.
- Log của ứng dụng.
- Access log để xác nhận request đã đến Context.
- Log của reverse proxy nếu Tomcat nằm sau proxy.

Thông báo deploy thường cho biết Tomcat đang triển khai WAR hay thư mục nào. Nếu Context startup thất bại, cần tìm exception đầu tiên trong chuỗi log thay vì chỉ nhìn lỗi cuối cùng ở trình duyệt.

### 13.2. Kiểm tra Context path và artifact

Nếu URL trả 404:

1. Xác định Host nhận request.
2. Xác định tên WAR/thư mục hoặc tên Context descriptor.
3. Kiểm tra Context path suy ra.
4. Kiểm tra docBase có tồn tại.
5. Xác nhận Context đã start.
6. Kiểm tra servlet mapping trong WEB-INF/web.xml hoặc đăng ký bằng API.
7. Kiểm tra reverse proxy có rewrite URL hay không.

Không nên đổi tên WAR ngay lập tức nếu chưa kiểm tra redirect URI, cookie path và routing ở các lớp phía trước.

## 14. Chọn cách triển khai phù hợp

| Cách triển khai | Khi phù hợp | Điểm cần quản lý |
|---|---|---|
| WAR trong appBase | Quy trình đơn giản, artifact đóng gói rõ ràng | Tên file, autoDeploy, unpackWARs và quyền appBase |
| Thư mục exploded trong appBase | Phát triển hoặc hệ thống triển khai quản lý thư mục | Tính nhất quán file, quyền ghi và redeploy |
| WAR ngoài appBase + Context descriptor ngoài | Tách artifact khỏi thư mục máy chủ, quản lý release riêng | docBase, quyền đọc và vòng đời Context |
| Thư mục ngoài appBase + Context descriptor ngoài | Release directory hoặc symlink được quản lý bởi quy trình phát hành | Đường dẫn docBase và reload/rollback |
| WAR có META-INF/context.xml | Muốn đóng gói cấu hình Context mặc định cùng ứng dụng | deployXML, khác biệt môi trường và secret |

Không có một cách triển khai phù hợp cho mọi hệ thống. Điều quan trọng là chọn một nguồn triển khai rõ ràng, quản lý Context path nhất quán và kiểm soát quyền ghi vào nơi Tomcat phát hiện ứng dụng.

## 15. Checklist trước và sau khi deploy

### Trước khi deploy

- [ ] WAR được build từ phiên bản source đã xác định.
- [ ] Cấu trúc WAR đúng và có dependency cần thiết.
- [ ] Servlet API namespace tương thích với Tomcat.
- [ ] Context path được xác định từ tên artifact hoặc descriptor.
- [ ] docBase và appBase trỏ đến đúng vị trí.
- [ ] Context descriptor đúng tên, đúng Host và đúng quyền truy cập.
- [ ] Không có hai nguồn deploy ngoài ý muốn cho cùng Context.
- [ ] Tài khoản Tomcat có quyền đọc artifact và quyền ghi runtime cần thiết.
- [ ] Bí mật và cấu hình môi trường được quản lý an toàn.
- [ ] Có artifact trước đó để rollback.

### Sau khi deploy

- [ ] Log xác nhận Context được deploy và start thành công.
- [ ] Servlet, Filter, Listener và resource được khởi tạo đúng.
- [ ] JNDI resource và dependency hoạt động.
- [ ] Health/readiness endpoint trả kết quả mong đợi.
- [ ] URL public ánh xạ đúng Context path.
- [ ] Session và cookie hoạt động theo chính sách.
- [ ] Access log và application log có dữ liệu.
- [ ] Không có lỗi classloading hoặc deployment warning chưa xử lý.
- [ ] Có thể rollback về artifact trước đó.

## 16. Ghi nhớ

Triển khai ứng dụng Tomcat xoay quanh ba thành phần:

- **WAR hoặc thư mục exploded** chứa nội dung web application.
- **appBase/docBase** xác định nơi Tomcat tìm và đọc nội dung ứng dụng.
- **Context descriptor** mô tả cấu hình Tomcat cho một Context; tên descriptor bên ngoài thường xác định Context path.

Hãy nhớ các quy tắc chính:

- WAR đặt trong appBase thường được triển khai theo tên file.
- ROOT.war đại diện cho Context gốc.
- unpackWARs điều khiển việc giải nén WAR.
- deployOnStartup điều khiển triển khai khi Tomcat khởi động.
- autoDeploy điều khiển phát hiện ứng dụng khi Tomcat đang chạy.
- META-INF/context.xml là descriptor nhúng tùy chọn; deployXML ảnh hưởng việc Tomcat xử lý nó.
- Descriptor bên ngoài thường nằm dưới conf/[engine]/[host]/ và có tên gắn với Context path.
- docBase trỏ đến WAR hoặc thư mục ứng dụng; không khai báo thừa khi Tomcat đã suy ra artifact từ appBase.
- server.xml, Context descriptor và WEB-INF/web.xml có phạm vi khác nhau.

Khi triển khai có kiểm soát, xác minh Context đã khởi động và giữ sẵn artifact rollback, Tomcat có thể vận hành WAR và ứng dụng exploded ổn định qua nhiều lần phát hành.

