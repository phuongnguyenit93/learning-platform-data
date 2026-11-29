# catalina.properties và thuộc tính cấp container

## 1. Mục tiêu bài học

Sau bài này, người học có thể:

- Giải thích vai trò của file catalina.properties trong quá trình khởi động và vận hành Apache Tomcat.
- Nhận biết các nhóm thuộc tính quan trọng như common.loader, server.loader, shared.loader và cấu hình quét JAR.
- Phân biệt thuộc tính của Catalina, Java system property, biến môi trường và thuộc tính của các Container trong server.xml.
- Hiểu cách Tomcat thay thế placeholder trong cấu hình và cách truyền thuộc tính vào JVM.
- Chọn đúng phạm vi cấu hình cho Engine, Host, Context và Servlet, đồng thời tránh đặt một giá trị ở sai lớp.
- Thay đổi cấu hình có kiểm soát, xác minh kết quả sau khi khởi động và xử lý các lỗi thường gặp.

## 2. Các lớp cấu hình trong Tomcat

Tomcat có nhiều lớp cấu hình vì mỗi lớp chịu trách nhiệm cho một phần khác nhau của runtime. catalina.properties chứa các thuộc tính được Catalina và các thành phần Tomcat sử dụng. server.xml mô tả cấu trúc server và cấu hình các thành phần như Service, Connector, Engine, Host. Cấu hình Context và deployment descriptor mô tả từng web application. JVM system properties và biến môi trường cung cấp giá trị cho tiến trình Java hoặc cho các cấu hình có hỗ trợ property replacement.

Không nên xem mọi giá trị có dạng key=value là cùng một loại cấu hình. Một thuộc tính trong catalina.properties, một đối số -D của JVM, một biến môi trường và một thuộc tính XML có thể có tên gần giống nhau nhưng được đọc bởi thành phần khác nhau và có vòng đời khác nhau.

~~~mermaid
flowchart TD
    ENV[Environment variables and startup options] --> JVM[JVM process]
    JVM --> SYS[Java system properties]
    FILE[catalina.properties] --> CAT[Tomcat bootstrap and Catalina properties]
    XML[server.xml] --> SERVER[Server / Service / Connector]
    SERVER --> ENGINE[Engine]
    ENGINE --> HOST[Host]
    HOST --> CONTEXT[Context / Web application]
    CONTEXT --> SERVLET[Servlet configuration]
    SYS --> XML
    CAT --> LOADER[Class loaders and Tomcat components]
~~~

Sơ đồ thể hiện các nguồn cấu hình chính và nơi chúng thường được sử dụng. Chi tiết property source và thứ tự ưu tiên có thể phụ thuộc phiên bản Tomcat hoặc cấu hình mở rộng; khi cùng một tên xuất hiện ở nhiều nguồn, cần xác minh giá trị thực tế mà thành phần nhận được.

## 3. catalina.properties là gì?

catalina.properties là file thuộc cấu hình khởi động của Tomcat. File này cung cấp các thuộc tính mà Bootstrap, Catalina và một số thành phần nền tảng sử dụng. Các nhóm quan trọng gồm:

- Đường dẫn và repository dùng để tạo classloader.
- Quy tắc quét JAR trong web application.
- Một số thuộc tính điều khiển hành vi nội bộ của Tomcat.
- Các thuộc tính tương thích hoặc bảo vệ package trong những môi trường/phiên bản còn sử dụng cơ chế liên quan.

Vị trí thường dùng là:

~~~text
CATALINA_BASE/conf/catalina.properties
~~~

Khi không tách CATALINA_BASE, CATALINA_BASE thường trùng với CATALINA_HOME. Nếu triển khai nhiều instance từ một bộ cài đặt, mỗi instance có thể có file catalina.properties riêng trong CATALINA_BASE của nó.

Tomcat đọc các thuộc tính này trong quá trình khởi động. Vì vậy, thay đổi file thường cần restart instance để có hiệu lực. Không nên giả định rằng sửa file trên đĩa sẽ tự cập nhật classloader hoặc các thành phần đã được tạo trong một tiến trình đang chạy.

### 3.1. Cú pháp file properties

File dùng cú pháp Java properties:

~~~properties
# Dòng bắt đầu bằng dấu thăng là chú thích
property.name=value

# Có thể có khoảng trắng quanh dấu bằng
another.property = another-value
~~~

Tên thuộc tính phân biệt chữ hoa/chữ thường. Dấu chấm trong tên thường dùng để phân nhóm theo package hoặc chức năng. Khi giá trị chứa ký tự phân cách, dấu gạch chéo ngược hoặc xuống dòng, cần tuân thủ cú pháp Java properties. Với các thuộc tính nhận danh sách repository hoặc pattern, hãy giữ đúng định dạng mà thuộc tính đó yêu cầu.

Không đưa mật khẩu database, token, private key hoặc secret vào catalina.properties. File này là cấu hình runtime, không phải kho bí mật; quyền đọc file và quy trình quản lý cấu hình vẫn cần được kiểm soát.

## 4. Các thuộc tính classloader

Một trong những nhiệm vụ quan trọng của catalina.properties là xác định nơi Tomcat tìm class và thư viện. Tomcat có các classloader riêng để phân tách class của JVM, container và web application.

### 4.1. common.loader

common.loader xác định repository cho Common ClassLoader. Đây là lớp thư viện dùng chung mà các thành phần Tomcat và web application có thể nhìn thấy theo mô hình classloader của Tomcat.

Giá trị mặc định thường bao gồm các thư mục lib trong CATALINA_BASE và CATALINA_HOME cùng các file JAR trực tiếp bên trong chúng:

~~~properties
common.loader="${catalina.base}/lib","${catalina.base}/lib/*.jar","${catalina.home}/lib","${catalina.home}/lib/*.jar"
~~~

Nếu thêm JAR vào CATALINA_BASE/lib, thư viện đó có thể được dùng chung trong instance. Đây là lựa chọn phù hợp cho thư viện mà nhiều ứng dụng và thành phần Tomcat thực sự cần dùng chung. Nó không phải vị trí mặc định để cài mọi dependency của một WAR.

Đặt thư viện riêng của một ứng dụng vào common.loader có thể làm các ứng dụng khác nhìn thấy thư viện đó, tạo xung đột phiên bản hoặc làm một lần cập nhật ảnh hưởng đến nhiều ứng dụng. Với dependency riêng, ưu tiên đóng gói trong WEB-INF/lib của WAR.

### 4.2. server.loader

server.loader xác định repository cho Server ClassLoader, nếu cấu hình này được sử dụng. Classloader này dành cho các class phía server của Tomcat và không nhằm cung cấp thư viện dùng chung cho mã web application.

Trong cấu hình mặc định, server.loader thường để trống. Khi trống, Tomcat không tạo một repository riêng theo thuộc tính này và các class server được xử lý theo cấu trúc loader mặc định. Chỉ cấu hình riêng khi có nhu cầu triển khai cụ thể và đã hiểu tác động đến khả năng nạp class của Tomcat.

### 4.3. shared.loader

shared.loader xác định repository cho Shared ClassLoader. Khi được cấu hình, các JAR ở đây có thể được nhìn thấy bởi nhiều web application, nhưng không phải là nơi để thay thế thư viện nội bộ của Tomcat.

Ví dụ:

~~~properties
shared.loader="${catalina.base}/shared","${catalina.base}/shared/*.jar"
~~~

Với cấu hình này, có thể tạo thư mục shared trong CATALINA_BASE và đặt các JAR thật sự dùng chung vào đó. Hãy kiểm soát phiên bản thư viện và kiểm thử tất cả ứng dụng phụ thuộc trước khi cập nhật một JAR dùng chung.

### 4.4. Chọn đúng nơi đặt JAR

| Vị trí | Phạm vi nhìn thấy | Trường hợp phù hợp |
|---|---|---|
| JDK/JVM | Các class nền tảng Java | API và runtime do Java cung cấp |
| CATALINA_HOME/lib hoặc CATALINA_BASE/lib qua common.loader | Tomcat và các web application theo mô hình Common ClassLoader | Thư viện dùng chung ở cấp instance hoặc thành phần Tomcat cần |
| Repository của shared.loader | Nhiều web application | Thư viện dùng chung giữa các ứng dụng, được quản lý tập trung |
| WEB-INF/classes | Một web application | Class và resource riêng của ứng dụng |
| WEB-INF/lib | Một web application | Dependency riêng được đóng gói trong WAR |

Một class được định danh bởi cả tên đầy đủ và classloader đã nạp nó. Hai bản class cùng tên nhưng do hai classloader khác nhau nạp có thể không tương thích khi ép kiểu hoặc truyền qua ranh giới API. Đây là nguyên nhân thường gặp của ClassCastException khó hiểu, NoSuchMethodError và các lỗi liên kết class.

~~~mermaid
flowchart TD
    JVM[Java platform classes]
    COMMON[Tomcat Common ClassLoader]
    SHARED[Optional Shared ClassLoader]
    APP1[Webapp ClassLoader: shop]
    APP2[Webapp ClassLoader: admin]
    JVM --> COMMON
    COMMON --> SHARED
    SHARED --> APP1
    SHARED --> APP2
    APP1 --> W1[WEB-INF/classes and WEB-INF/lib]
    APP2 --> W2[WEB-INF/classes and WEB-INF/lib]
~~~

Đây là sơ đồ khái quát cho trường hợp có Shared ClassLoader; cấu trúc thực tế còn có thể có Server ClassLoader và khác biệt theo cấu hình. Khi shared.loader để trống, không có lớp Shared riêng như trong sơ đồ; các web application sử dụng cấu trúc loader mặc định của Tomcat.

## 5. Thuộc tính quét JAR

Trong quá trình triển khai và khởi động web application, Tomcat có thể quét JAR để tìm metadata cần thiết cho Servlet, web fragments, ServletContainerInitializer, annotation hoặc tag library descriptor (TLD) dùng bởi JSP.

Quét quá nhiều JAR có thể kéo dài thời gian khởi động. Tomcat cung cấp bộ lọc quét JAR để chỉ định các pattern cần bỏ qua hoặc cần quét.

Hai thuộc tính thường gặp trong catalina.properties là:

~~~properties
tomcat.util.scan.StandardJarScanFilter.jarsToSkip=...
tomcat.util.scan.StandardJarScanFilter.jarsToScan=...
~~~

- jarsToSkip chứa các pattern JAR có thể bỏ qua trong nhóm scan tương ứng.
- jarsToScan chứa các pattern JAR cần được xem xét quét.

Giá trị mặc định thường có danh sách pattern khá dài. Nếu ghi đè một thuộc tính danh sách, giá trị mới có thể thay thế danh sách mặc định thay vì tự động nối thêm. Trước khi chỉnh sửa, hãy xem nội dung mặc định của đúng phiên bản Tomcat đang chạy và giữ lại các pattern cần thiết.

Không thêm một thư viện vào danh sách bỏ qua chỉ vì muốn giảm thời gian startup. Nếu JAR chứa ServletContainerInitializer, web fragment hoặc TLD mà ứng dụng cần, bỏ qua nó có thể làm ứng dụng thiếu listener, cấu hình hoặc tag library. Sau khi điều chỉnh, cần kiểm thử cả thời gian khởi động và hành vi thực tế của ứng dụng.

## 6. Thuộc tính bảo vệ package và tính tương thích

Một số bản catalina.properties có các thuộc tính như package.access và package.definition. Chúng liên quan đến việc giới hạn truy cập hoặc định nghĩa một số package trong mô hình bảo mật Java cũ có Security Manager.

Security Manager đã bị deprecate và bị vô hiệu hóa trong các phiên bản Java mới. Vì vậy, không nên dựa vào các thuộc tính legacy này như ranh giới bảo mật chính cho hệ thống hiện đại. Hãy bảo vệ Tomcat bằng quyền hệ điều hành tối thiểu, giới hạn cổng quản trị, cấu hình mạng, cập nhật bản vá, quản lý secret và phân quyền database.

Nếu vận hành một hệ thống cũ còn phụ thuộc Security Manager, phải kiểm tra chính xác phiên bản Java/Tomcat và chính sách bảo mật tương ứng trước khi thay đổi các thuộc tính package. Không sao chép một danh sách package từ phiên bản khác mà không hiểu tác dụng.

## 7. Java system properties và property replacement

Java system property là cặp tên/giá trị nằm trong JVM, có thể được truyền khi khởi chạy bằng đối số -D:

~~~text
-Dtomcat.http.port=8080
-Dapp.profile=production
~~~

Trong mã Java, ứng dụng có thể đọc system property bằng System.getProperty. Biến môi trường là một namespace khác và được đọc bằng System.getenv; hai loại giá trị này không tự động trở thành một.

Tomcat hỗ trợ thay thế placeholder trong những phần cấu hình có bật property replacement. Cú pháp thường dùng là:

~~~xml
<Connector
    port="${tomcat.http.port}"
    protocol="org.apache.coyote.http11.Http11NioProtocol" />
~~~

Ở ví dụ này, tomcat.http.port phải được cung cấp từ một property source mà Tomcat đang sử dụng, chẳng hạn system property được truyền qua -D. Nếu property không được phân giải, Tomcat có thể không khởi động được hoặc cấu hình không đạt giá trị mong muốn.

Để truyền system property từ script khởi động, có thể dùng CATALINA_OPTS trong setenv.sh trên Linux hoặc setenv.bat trên Windows:

~~~sh
CATALINA_OPTS="$CATALINA_OPTS -Dtomcat.http.port=8080 -Dapp.profile=production"
~~~

~~~bat
set "CATALINA_OPTS=%CATALINA_OPTS% -Dtomcat.http.port=8080 -Dapp.profile=production"
~~~

Nếu Tomcat chạy như Windows service hoặc systemd service, các tùy chọn JVM có thể được cấu hình trực tiếp trong service definition/wrapper thay vì script setenv. Cần xác minh tiến trình service thực sự nhận được các đối số -D.

### 7.1. catalina.properties và system property khác nhau thế nào?

| Tiêu chí | catalina.properties | Java system property |
|---|---|---|
| Nguồn | File cấu hình của Tomcat | JVM command line, API System.setProperty hoặc cơ chế khởi chạy |
| Cách khai báo | key=value | -Dkey=value |
| Người sử dụng | Bootstrap, Catalina hoặc thành phần Tomcat có đọc thuộc tính đó | Mã Java và thành phần đọc System.getProperty/property source |
| Vòng đời | Thường được đọc khi khởi động Tomcat | Có mặt trong JVM từ lúc khởi chạy hoặc được thay đổi trong tiến trình |
| Phạm vi | Cấu hình Tomcat instance | Toàn bộ tiến trình JVM |

Tên thuộc tính tự nó không làm phát sinh chức năng. Ví dụ, đặt app.profile=production trong catalina.properties hoặc truyền -Dapp.profile=production không khiến Tomcat tự chuyển sang chế độ production. Chỉ thành phần được viết để đọc tên đó mới sử dụng giá trị.

Không nên định nghĩa cùng một khóa ở nhiều nguồn nếu không cần thiết. Khi bắt buộc phải làm vậy, hãy xác minh thứ tự ưu tiên của các property source trong phiên bản Tomcat đang dùng và kiểm tra giá trị thực tế trong tiến trình.

### 7.2. Placeholder không phải biến môi trường tự động

Một placeholder như ${tomcat.http.port} được phân giải qua các property source mà cấu hình Tomcat cho phép. Không nên mặc định rằng mọi tên biến môi trường đều có thể dùng trực tiếp dưới dạng ${TEN_BIEN}. Nếu muốn lấy giá trị từ môi trường, cần dùng cơ chế property source được hỗ trợ và cấu hình rõ ràng, hoặc chuyển giá trị thành system property trong bước khởi chạy.

## 8. Thuộc tính của Catalina Container

Trong Tomcat, từ Container chỉ các thành phần quản lý request theo cây Catalina. Các cấp thường gặp là Engine, Host, Context và Wrapper. Thuộc tính cấp Container là thuộc tính cấu hình trực tiếp trên một thành phần trong cây đó, thường được khai báo dưới dạng attribute trong server.xml hoặc file Context.

Thuộc tính Container điều khiển cách thành phần hoạt động. Nó không đồng nghĩa với một Java system property và cũng không nhất thiết được khai báo trong catalina.properties.

### 8.1. Engine

Engine là Container nhận request từ Service và chọn Host phù hợp. Một số thuộc tính quan trọng:

| Thuộc tính | Ý nghĩa |
|---|---|
| name | Tên Engine trong cấu hình Tomcat |
| defaultHost | Host mặc định khi request không khớp một Host được khai báo |
| backgroundProcessorDelay | Điều khiển chu kỳ xử lý tác vụ nền của Container |

Ví dụ:

~~~xml
<Engine
    name="Catalina"
    defaultHost="localhost"
    backgroundProcessorDelay="10">
    <!-- Các Host được khai báo bên trong Engine -->
</Engine>
~~~

Giá trị backgroundProcessorDelay cần được lựa chọn theo phiên bản và nhu cầu vận hành. Tác vụ nền có thể liên quan đến việc kiểm tra session hết hạn và các công việc định kỳ của Container. Không nên đặt chu kỳ quá ngắn mà chưa đánh giá tải phát sinh.

### 8.2. Host

Host đại diện cho một virtual host, thường tương ứng với tên miền. Các thuộc tính thường gặp:

| Thuộc tính | Ý nghĩa |
|---|---|
| name | Tên Host, thường là DNS name |
| appBase | Thư mục chứa ứng dụng được Host quản lý |
| unpackWARs | Có giải nén WAR thành thư mục ứng dụng hay không |
| autoDeploy | Có theo dõi và triển khai thay đổi ứng dụng khi Tomcat đang chạy hay không |
| deployOnStartup | Có triển khai ứng dụng trong quá trình khởi động hay không |
| backgroundProcessorDelay | Chu kỳ tác vụ nền ở cấp Host nếu được cấu hình riêng |

Ví dụ:

~~~xml
<Host
    name="localhost"
    appBase="webapps"
    unpackWARs="true"
    autoDeploy="false"
    deployOnStartup="true">
    <!-- Context và Valve của Host -->
</Host>
~~~

Trong ví dụ này, WAR trong appBase được giải nén khi triển khai. Ứng dụng được triển khai lúc Tomcat khởi động, nhưng Host không theo dõi thay đổi để tự triển khai trong lúc đang chạy. Đây là một lựa chọn vận hành có thể giảm nguy cơ file WAR bị thay thế ngoài quy trình phát hành; cần có quy trình deploy/restart phù hợp.

### 8.3. Context

Context đại diện cho một web application. Thuộc tính Context thường điều khiển cách ứng dụng được nạp và cách container quản lý nó.

| Thuộc tính | Ý nghĩa |
|---|---|
| path | Context path dùng để truy cập ứng dụng; trong nhiều cách deploy, giá trị được suy ra từ tên ứng dụng hoặc file Context |
| docBase | Vị trí thư mục ứng dụng hoặc WAR |
| reloadable | Có theo dõi thay đổi class/resource để tự reload ứng dụng hay không |
| backgroundProcessorDelay | Chu kỳ xử lý tác vụ nền riêng của Context nếu cấu hình |

Ví dụ cấu hình Context trong file riêng:

~~~xml
<Context reloadable="false">
    <!-- Resource và cấu hình riêng của ứng dụng -->
</Context>
~~~

Trong production, reloadable thường được giữ false và ứng dụng được triển khai lại theo quy trình phát hành có kiểm soát. Bật reloadable trong môi trường phát triển có thể thuận tiện, nhưng việc theo dõi file và reload tự động tạo thêm chi phí và có thể làm phát sinh hành vi khó dự đoán nếu file được cập nhật giữa lúc đang phục vụ request.

Tomcat thường khuyến nghị đặt cấu hình Context trong file riêng dưới conf/Catalina/localhost hoặc trong META-INF/context.xml tùy mô hình triển khai. Việc đặt Context trực tiếp trong server.xml có thể buộc phải restart server khi cần reload cấu hình, vì server.xml được đọc ở cấp khởi động.

### 8.4. Wrapper và cấu hình Servlet

Wrapper là Container đại diện cho một Servlet cụ thể bên trong Context. Thông thường, người vận hành không khai báo Wrapper trực tiếp trong server.xml. Wrapper được tạo từ Servlet mapping và cấu hình Servlet của web application.

Các thuộc tính của Servlet thường được khai báo qua annotation hoặc web.xml, ví dụ:

~~~xml
<servlet>
    <servlet-name>report</servlet-name>
    <servlet-class>com.example.ReportServlet</servlet-class>
    <load-on-startup>1</load-on-startup>
    <async-supported>true</async-supported>
</servlet>
~~~

load-on-startup yêu cầu container khởi tạo Servlet khi ứng dụng khởi động theo thứ tự ưu tiên được khai báo. async-supported cho biết Servlet hỗ trợ xử lý bất đồng bộ theo Servlet API. Đây là cấu hình ở tầng web application/Servlet, dù Catalina quản lý Wrapper tương ứng.

## 9. Phân biệt các loại thuộc tính bằng ví dụ

| Giá trị | Nơi khai báo | Thành phần đọc hoặc áp dụng |
|---|---|---|
| common.loader | catalina.properties | Common ClassLoader của Tomcat |
| jarsToSkip | catalina.properties | Cơ chế quét JAR của Tomcat |
| tomcat.http.port qua -D | JVM options | Property source và cấu hình có placeholder tương ứng |
| CATALINA_BASE | Biến môi trường hoặc cấu hình service | Script/bootstrap xác định instance |
| defaultHost | Thuộc tính Engine trong server.xml | Catalina Engine |
| autoDeploy | Thuộc tính Host trong server.xml | Catalina Host/deployer |
| reloadable | Thuộc tính Context | Context quản lý ứng dụng |
| load-on-startup | web.xml hoặc annotation | Servlet container khi tạo Wrapper/Servlet |
| Resource name | Context hoặc GlobalNamingResources | JNDI naming và ứng dụng tra cứu |

Một ví dụ dễ nhầm là JNDI Resource. Khai báo Resource trong Context không tạo ra Java system property. Ứng dụng tra cứu nó qua JNDI, ví dụ java:comp/env/jdbc/OrdersDB. Trong khi đó, mã Java đọc system property qua System.getProperty("app.profile"). Hai cơ chế phục vụ mục đích khác nhau.

~~~xml
<Context>
    <Resource
        name="jdbc/OrdersDB"
        auth="Container"
        type="javax.sql.DataSource"
        driverClassName="org.postgresql.Driver"
        url="jdbc:postgresql://db.internal:5432/orders"
        username="orders_app"
        password="managed-outside-the-war"
        maxTotal="30"
        maxIdle="10" />
</Context>
~~~

Đây là ví dụ minh họa về Resource; driver và thuộc tính pool phụ thuộc thư viện DataSource được cấu hình. Trong hệ thống thực tế, mật khẩu phải lấy từ secret/configuration management phù hợp, không lưu giá trị mẫu trong repository.

## 10. Quy trình thay đổi catalina.properties và thuộc tính Container

Khi thay đổi cấu hình, hãy thực hiện theo trình tự:

1. Xác định instance Tomcat và CATALINA_BASE đang chạy. Nhiều instance có thể dùng chung CATALINA_HOME nhưng có cấu hình riêng.
2. Xác định chính xác thuộc tính thuộc catalina.properties, JVM, server.xml, Host, Context hay web application.
3. Đọc giá trị hiện tại và hiểu giá trị mặc định trước khi sửa.
4. Ghi lại thay đổi, lý do, phạm vi ảnh hưởng và cách rollback.
5. Kiểm tra cú pháp properties/XML và đường dẫn JAR/resource.
6. Với thuộc tính cần đọc khi khởi động, restart instance theo quy trình triển khai.
7. Kiểm tra log khởi động, trạng thái ứng dụng, classloader và request thực tế.
8. So sánh metric trước/sau thay đổi, đặc biệt thời gian startup, lỗi request, heap, thread và connection pool.

Không sửa nhiều nhóm thuộc tính cùng lúc nếu chưa có baseline. Khi hệ thống lỗi sau một lần thay đổi, cần biết rõ thay đổi nào có thể gây ra lỗi.

## 11. Sự cố thường gặp

| Triệu chứng | Nguyên nhân có thể có | Hướng kiểm tra |
|---|---|---|
| Tomcat không khởi động sau khi sửa catalina.properties | Sai cú pháp, dấu phân cách hoặc placeholder không phân giải | Đọc log startup, kiểm tra đúng CATALINA_BASE và từng dòng vừa sửa |
| ClassNotFoundException | JAR không nằm trong repository của classloader dự kiến | Kiểm tra common/shared/webapp loader và vị trí JAR |
| NoSuchMethodError sau khi thêm JAR dùng chung | Phiên bản thư viện xung đột với WAR hoặc ứng dụng khác | Kiểm tra dependency trùng và classloader đã nạp class nào |
| Một ứng dụng chạy, ứng dụng khác lỗi sau khi nâng JAR trong lib | Thay đổi thư viện common/shared ảnh hưởng nhiều ứng dụng | Rollback JAR, xác định dependency của từng WAR và quản lý phiên bản chung |
| Ứng dụng thiếu listener hoặc taglib sau khi tối ưu scan | JAR cần thiết bị đưa vào danh sách bỏ qua | Kiểm tra jarsToSkip/jarsToScan và log quét JAR |
| Connector không dùng port mong muốn | Placeholder không được phân giải hoặc system property không được truyền vào service | Kiểm tra JVM command line, property source và log cấu hình |
| Ứng dụng tự reload ngoài dự kiến | reloadable bật hoặc Host autoDeploy theo dõi thay đổi | Kiểm tra thuộc tính Context/Host và quy trình ghi file deploy |
| Ứng dụng không tự deploy khi cập nhật WAR | autoDeploy/deployOnStartup và quy trình restart không khớp mong đợi | Kiểm tra thuộc tính Host và log deploy |
| Sửa file nhưng hành vi không đổi | Sửa nhầm CATALINA_HOME thay vì CATALINA_BASE, hoặc chưa restart | Xác minh đường dẫn instance đang chạy và thời điểm khởi động |

## 12. Checklist cấu hình production

- Xác định rõ CATALINA_HOME và CATALINA_BASE cho từng instance.
- Giữ catalina.properties theo phiên bản Tomcat; khi nâng cấp, đối chiếu file mặc định mới và các tùy chỉnh đang dùng.
- Chỉ thêm JAR vào common.loader hoặc shared.loader khi có yêu cầu dùng chung đã được đánh giá.
- Đặt dependency riêng trong WEB-INF/lib để giảm xung đột giữa các ứng dụng.
- Không bỏ qua JAR khỏi quá trình scan nếu chưa xác định các metadata mà ứng dụng cần.
- Dùng system properties cho giá trị JVM/application cần truyền khi khởi chạy và kiểm soát nguồn property replacement.
- Đặt thuộc tính Engine, Host và Context đúng phạm vi; tránh dùng cấu hình toàn cục cho một ứng dụng riêng.
- Giữ reloadable và autoDeploy phù hợp với quy trình phát hành production.
- Không lưu secret trong file cấu hình được commit vào repository.
- Lưu bản sao cấu hình, ghi nhận thay đổi và có phương án rollback.
- Kiểm tra log startup, ứng dụng, classloader, JNDI và request sau mỗi lần thay đổi.

## 13. Kết luận

catalina.properties điều khiển một số thuộc tính nền tảng mà Tomcat sử dụng, đặc biệt là repository classloader và quy tắc quét JAR. Java system properties và biến môi trường cung cấp giá trị cho tiến trình hoặc các property source; server.xml cùng cấu hình Context mô tả các Container và thuộc tính vận hành của chúng. Cấu hình Servlet trong web.xml hoặc annotation lại thuộc phạm vi web application.

Muốn vận hành Tomcat ổn định, cần xác định đúng nguồn của mỗi thuộc tính và đúng cấp chịu trách nhiệm áp dụng nó. Thay đổi classloader có thể ảnh hưởng nhiều ứng dụng; thay đổi Host có thể ảnh hưởng nhiều Context; thay đổi Context thường chỉ tác động một ứng dụng. Hiểu rõ các ranh giới này giúp giảm xung đột thư viện, tránh cấu hình không có hiệu lực và làm cho việc triển khai, nâng cấp, rollback có thể kiểm soát.
