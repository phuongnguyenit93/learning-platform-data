# Tài nguyên công khai và tài nguyên nằm dưới WEB-INF

## 1. Mục tiêu bài học

Sau bài này, người học có thể:

- Giải thích cấu trúc thư mục chuẩn của một Java web application và WAR.
- Phân biệt document root với thư mục WEB-INF dành cho cấu hình, class và thư viện.
- Xác định file nào có thể được client truy cập trực tiếp qua URL.
- Hiểu vai trò của DefaultServlet khi phục vụ HTML, CSS, JavaScript, ảnh, font và file tĩnh.
- Giải thích vì sao file dưới WEB-INF không được phục vụ trực tiếp, nhưng Servlet vẫn có thể đọc hoặc forward tới tài nguyên đó.
- Phân biệt tài nguyên trong WEB-INF/classes, WEB-INF/lib và META-INF/resources của JAR thư viện.
- Dùng ServletContext để tìm, đọc và liệt kê tài nguyên mà không phụ thuộc WAR đã giải nén hay chưa.
- Đóng gói tài nguyên đúng vị trí, tránh lộ cấu hình, source code và dữ liệu nhạy cảm.
- Điều tra lỗi 404, tài nguyên tĩnh bị Servlet mapping che khuất, sai chữ hoa/chữ thường và lỗi đường dẫn khi chạy từ WAR.

## 2. Cấu trúc một web application

Một web application trên Tomcat là một cây thư mục có quy ước. Cây này có thể tồn tại dưới dạng thư mục đã giải nén hoặc dưới dạng file WAR. Thư mục gốc của ứng dụng được gọi là document root: đây là nơi chứa tài nguyên giao diện công khai như HTML, CSS, JavaScript, ảnh và các file tĩnh khác.

Ví dụ cấu trúc một ứng dụng:

~~~text
shop/
├── index.html
├── favicon.ico
├── assets/
│   ├── css/
│   │   └── app.css
│   ├── js/
│   │   └── app.js
│   └── images/
│       └── logo.svg
├── documents/
│   └── terms.html
├── META-INF/
│   └── context.xml
└── WEB-INF/
    ├── web.xml
    ├── classes/
    │   ├── com/example/shop/OrderServlet.class
    │   └── messages.properties
    ├── lib/
    │   ├── application-service.jar
    │   └── json-library.jar
    └── views/
        ├── home.jsp
        └── order-detail.jsp
~~~

Ý nghĩa các vị trí:

| Vị trí | Mục đích | Client có thể truy cập trực tiếp? |
|---|---|---|
| /index.html, /assets/..., /documents/... | Tài nguyên web nằm trong document root | Có, nếu không bị mapping hoặc security rule khác chặn |
| /WEB-INF/web.xml | Deployment descriptor của ứng dụng | Không |
| /WEB-INF/classes | Class và resource trên classpath của ứng dụng | Không |
| /WEB-INF/lib | JAR dependency của ứng dụng | Không |
| /WEB-INF/views | JSP hoặc view nội bộ | Không |
| /META-INF/context.xml | Cấu hình Context riêng cho Tomcat khi triển khai theo cách tương ứng | Không dùng làm nơi chứa tài nguyên giao diện |

Quy tắc quan trọng là file trong document root có thể trở thành tài nguyên HTTP. WEB-INF là thư mục đặc biệt chứa thành phần nội bộ của web application; container không được phục vụ trực tiếp nội dung của thư mục này theo request từ client. Servlet code vẫn có thể đọc các tài nguyên đó thông qua API của Servlet.

## 3. Public resource là gì?

Public resource là tài nguyên nằm trong document root và được ứng dụng chủ ý cung cấp cho client. Ví dụ:

- HTML tạo giao diện hoặc trang thông tin.
- CSS định dạng giao diện.
- JavaScript chạy trong trình duyệt.
- Ảnh, icon, font và file tải xuống công khai.
- Tài liệu hướng dẫn hoặc file cấu hình frontend không chứa bí mật.

Nếu ứng dụng được triển khai tại context path /shop, file:

~~~text
shop/assets/css/app.css
~~~

có URL tương ứng:

~~~text
https://example.com/shop/assets/css/app.css
~~~

Đường dẫn URL bắt đầu từ context root của ứng dụng, không bao gồm tên thư mục webapps hoặc tên thư mục source code trên máy chủ.

Ví dụ HTML tham chiếu tài nguyên:

~~~html
<link rel="stylesheet" href="/shop/assets/css/app.css">
<script src="/shop/assets/js/app.js" defer></script>
<img src="/shop/assets/images/logo.svg" alt="Shop">
~~~

Trong JSP, nên tạo URL theo context path thay vì viết cố định /shop, vì context path có thể thay đổi giữa các môi trường:

~~~jsp
<link rel="stylesheet"
      href="${pageContext.request.contextPath}/assets/css/app.css">
<img src="${pageContext.request.contextPath}/assets/images/logo.svg"
     alt="Shop">
~~~

Nếu context path là /shop, biểu thức sẽ tạo đường dẫn /shop/assets/.... Nếu ứng dụng được triển khai ở root context, đường dẫn sẽ không chứa /shop.

Public không có nghĩa là dữ liệu không cần kiểm soát. File đặt trong document root có thể được tải xuống bởi bất kỳ client nào có quyền truy cập URL tương ứng. Không đặt private key, mật khẩu, access token, file backup, source map nhạy cảm hoặc dữ liệu cá nhân vào đây nếu không muốn công khai.

## 4. DefaultServlet phục vụ tài nguyên tĩnh

Tomcat có DefaultServlet để phục vụ các tài nguyên web không được một Servlet khác xử lý. Trong cấu hình mặc định, DefaultServlet được khai báo toàn cục trong CATALINA_BASE/conf/web.xml và thường được map vào URL pattern /.

~~~xml
<servlet>
    <servlet-name>default</servlet-name>
    <servlet-class>
        org.apache.catalina.servlets.DefaultServlet
    </servlet-class>
    <init-param>
        <param-name>listings</param-name>
        <param-value>false</param-value>
    </init-param>
    <load-on-startup>1</load-on-startup>
</servlet>

<servlet-mapping>
    <servlet-name>default</servlet-name>
    <url-pattern>/</url-pattern>
</servlet-mapping>
~~~

Khi trình duyệt yêu cầu /shop/assets/images/logo.svg, Tomcat ánh xạ request vào web application /shop, rồi DefaultServlet tìm tài nguyên tương ứng trong web resource root của ứng dụng. Với file tĩnh thông thường, Servlet trả nội dung cùng MIME type phù hợp.

### 4.1. Static resource và Servlet mapping

DefaultServlet chỉ xử lý request sau khi quy tắc ánh xạ Servlet đã được áp dụng. Nếu ứng dụng có Servlet mapping cụ thể, request có thể được xử lý bởi Servlet đó thay vì DefaultServlet.

Ví dụ:

~~~xml
<servlet>
    <servlet-name>api</servlet-name>
    <servlet-class>com.example.ApiServlet</servlet-class>
</servlet>
<servlet-mapping>
    <servlet-name>api</servlet-name>
    <url-pattern>/assets/*</url-pattern>
</servlet-mapping>
~~~

Mapping trên chiếm toàn bộ /assets/*. Khi đó request /assets/css/app.css đi vào ApiServlet; DefaultServlet không còn cơ hội phục vụ file CSS theo mapping mặc định. Vì vậy, hãy thiết kế URL pattern cho API và static resource tách biệt, chẳng hạn /api/* cho API và /assets/* cho file tĩnh.

Các mapping theo thứ tự ưu tiên của Servlet gồm exact mapping, longest path mapping, extension mapping và default mapping. Khi một file tĩnh trả về 404 dù file có mặt, cần kiểm tra Servlet mapping, Filter, security constraint và context path, không chỉ kiểm tra filesystem.

### 4.2. Welcome file

Welcome file xác định tài nguyên được dùng khi client yêu cầu một thư mục mà không nêu tên file cụ thể. Ví dụ:

~~~xml
<welcome-file-list>
    <welcome-file>index.html</welcome-file>
    <welcome-file>index.jsp</welcome-file>
</welcome-file-list>
~~~

Khi client yêu cầu /shop/, container tìm welcome file theo danh sách và quy tắc triển khai. Welcome file có thể là tài nguyên tĩnh hoặc Servlet/JSP được ánh xạ.

### 4.3. Directory listing

Tomcat DefaultServlet mặc định tắt directory listing (listings=false). Nếu bật, client có thể xem danh sách file trong thư mục không có welcome file. Điều này có thể tiết lộ tên file, cấu trúc triển khai và tạo tải lớn khi thư mục chứa nhiều mục.

Không bật directory listing trong production nếu không có yêu cầu rõ ràng. Nếu cần chia sẻ file, hãy xây dựng endpoint có kiểm tra quyền và chỉ hiển thị danh sách đã được phép.

## 5. WEB-INF được bảo vệ như thế nào?

WEB-INF là thư mục đặc biệt của web application. Theo Servlet Specification, container không được phục vụ trực tiếp các file trong thư mục này cho request từ client, kể cả các file nằm trong thư mục con. Ngoại lệ là tài nguyên web tĩnh và JSP được đóng gói dưới META-INF/resources của một JAR nằm trong WEB-INF/lib; các tài nguyên đó được công bố theo đường dẫn web resource của ứng dụng, không phải bằng URL truy cập trực tiếp vào file JAR bên trong WEB-INF.

Ví dụ:

~~~text
WEB-INF/web.xml
WEB-INF/classes/com/example/shop/OrderServlet.class
WEB-INF/classes/application.properties
WEB-INF/lib/database-driver.jar
WEB-INF/views/order-detail.jsp
~~~

Các URL trực tiếp như:

~~~text
/shop/WEB-INF/web.xml
/shop/WEB-INF/classes/application.properties
/shop/WEB-INF/views/order-detail.jsp
~~~

không được trả nội dung file cho client. Tomcat thường trả 404 cho request trực tiếp đến WEB-INF. Mục đích là ngăn người dùng tải deployment descriptor, class, thư viện và view nội bộ.

### 5.1. WEB-INF không phải một kho bí mật tuyệt đối

WEB-INF chỉ ngăn việc truy cập trực tiếp qua cơ chế phục vụ tài nguyên của container. Servlet, Filter, JSP hoặc code khác trong ứng dụng vẫn có thể đọc nội dung ở đó. Nếu ứng dụng tạo endpoint cho phép người dùng nhập tên file rồi trả nội dung file tùy ý, endpoint đó có thể vô tình làm lộ WEB-INF.

Không đặt secret dài hạn vào source code hoặc WAR nếu có thể quản lý bên ngoài. WEB-INF phù hợp cho cấu hình ứng dụng cần đóng gói nhưng không được công khai; mật khẩu, private key và token production nên được cấp từ secret manager hoặc cơ chế cấu hình bảo mật của môi trường.

### 5.2. JSP nội bộ dưới WEB-INF

Đặt JSP dưới WEB-INF giúp client không gọi trực tiếp JSP. Ứng dụng có thể điều hướng nội bộ tới JSP bằng RequestDispatcher:

~~~java
request.setAttribute("order", order);
request.getRequestDispatcher("/WEB-INF/views/order-detail.jsp")
       .forward(request, response);
~~~

Request được chuyển nội bộ trong cùng web application; trình duyệt không nhận một URL mới cho file JSP. Nhờ đó, Servlet/controller có thể chuẩn bị dữ liệu, kiểm tra quyền và sau đó forward tới view.

Không dùng redirect tới /WEB-INF/views/order-detail.jsp: redirect tạo một HTTP request mới từ trình duyệt, và request trực tiếp vẫn bị container chặn. Hãy dùng forward khi muốn render view nội bộ.

## 6. Tài nguyên trong WEB-INF/classes và WEB-INF/lib

### 6.1. WEB-INF/classes

WEB-INF/classes chứa class đã biên dịch và các resource đi kèm của ứng dụng. Cấu trúc package Java được phản ánh bằng cấu trúc thư mục:

~~~text
WEB-INF/classes/
├── com/
│   └── example/
│       └── shop/
│           └── OrderServlet.class
└── messages.properties
~~~

Class com.example.shop.OrderServlet được nạp từ:

~~~text
WEB-INF/classes/com/example/shop/OrderServlet.class
~~~

File messages.properties có thể được đọc như classpath resource:

~~~java
try (var input = Thread.currentThread()
        .getContextClassLoader()
        .getResourceAsStream("messages.properties")) {
    if (input == null) {
        throw new IllegalStateException("messages.properties not found");
    }
    // Đọc properties từ input stream.
}
~~~

Khi dùng classloader, tên resource thường không bắt đầu bằng dấu /. Cần phân biệt API classloader với ServletContext: ServletContext.getResource("/WEB-INF/classes/messages.properties") dùng virtual path của web application và phải bắt đầu bằng /.

### 6.2. WEB-INF/lib

WEB-INF/lib chứa JAR dependency riêng của web application, chẳng hạn thư viện JSON, ORM, JDBC driver hoặc thư viện nghiệp vụ. Tomcat đưa các JAR này vào classpath của Webapp ClassLoader theo quy tắc classloader.

Không đưa JAR tùy tiện vào document root vì client có thể tải được file JAR. Không đặt dependency ứng dụng vào WEB-INF/classes; vị trí dành cho file class và resource rời. Đóng gói dependency thành JAR trong WEB-INF/lib giúp quản lý phiên bản và triển khai nhất quán hơn.

## 7. META-INF/resources trong JAR thư viện

Servlet Specification cho phép một JAR nằm trong WEB-INF/lib cung cấp tài nguyên web qua thư mục đặc biệt META-INF/resources.

Ví dụ JAR component:

~~~text
ui-components.jar
└── META-INF/
    └── resources/
        ├── component.css
        └── component.js
~~~

Nếu JAR được đặt trong WEB-INF/lib/ui-components.jar thì tài nguyên có thể được công bố như tài nguyên web của ứng dụng, ví dụ:

~~~text
/shop/component.css
/shop/component.js
~~~

Điều này cho phép thư viện đóng gói CSS, JavaScript, ảnh hoặc tài nguyên giao diện đi kèm component mà không yêu cầu ứng dụng sao chép thủ công chúng vào document root.

### 7.1. Thứ tự tìm tài nguyên

Với cơ chế resource mặc định của Tomcat 10.1, tài nguyên được tìm theo các nhóm resource set: PreResources, tài nguyên chính của ứng dụng, ClassResources, JarResources và PostResources. Trong ServletContext API, getResource() tìm document root trước, sau đó mới tìm trong META-INF/resources của các JAR thuộc WEB-INF/lib.

Thứ tự giữa các JAR trong WEB-INF/lib không được bảo đảm. Vì vậy, không nên đóng gói cùng một đường dẫn tài nguyên trong nhiều JAR rồi phụ thuộc vào thứ tự tìm kiếm. Đặt tên path riêng cho từng thư viện, ví dụ /ui-components/component.css, giúp tránh xung đột.

### 7.2. WEB-INF/classes/META-INF/resources

Tomcat có thuộc tính mở rộng riêng addWebinfClassesResources để có thể phục vụ tài nguyên trong WEB-INF/classes/META-INF/resources. Đây là phần mở rộng riêng của Tomcat và mặc định bị tắt. Không dựa vào vị trí này nếu muốn ứng dụng có tính di động giữa các Servlet container.

Nếu cần public resource theo chuẩn Servlet, ưu tiên đặt trực tiếp trong document root hoặc trong META-INF/resources của JAR nằm dưới WEB-INF/lib.

## 8. Đọc tài nguyên bằng ServletContext

ServletContext cung cấp API để truy cập tài nguyên theo virtual path của web application. Các API này hoạt động tốt hơn việc tự ghép đường dẫn filesystem vì ứng dụng có thể được chạy từ thư mục đã giải nén, WAR đóng gói hoặc một implementation resource khác.

### 8.1. getResourceAsStream

Đọc file cấu hình nội bộ:

~~~java
import jakarta.servlet.ServletContext;
import java.io.InputStream;
import java.util.Properties;

public class AppSettings {
    public static Properties load(ServletContext context) throws Exception {
        Properties properties = new Properties();

        try (InputStream input =
                context.getResourceAsStream("/WEB-INF/app.properties")) {
            if (input == null) {
                throw new IllegalStateException(
                    "Missing /WEB-INF/app.properties");
            }
            properties.load(input);
        }

        return properties;
    }
}
~~~

Đường dẫn truyền vào bắt đầu bằng / và được hiểu tương đối từ context root. getResourceAsStream() trả về null nếu không tìm thấy resource. Luôn đóng InputStream bằng try-with-resources để giải phóng tài nguyên.

Properties.load(InputStream) đọc định dạng properties theo ISO-8859-1 với escape Unicode theo quy tắc Java properties truyền thống. Nếu file được lưu UTF-8 và có tiếng Việt, hãy dùng InputStreamReader với StandardCharsets.UTF_8:

~~~java
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.Properties;

Properties properties = new Properties();
try (var input = context.getResourceAsStream("/WEB-INF/messages.properties")) {
    if (input == null) {
        throw new IllegalStateException("Resource not found");
    }
    properties.load(new InputStreamReader(input, StandardCharsets.UTF_8));
}
~~~

### 8.2. getResource

Nếu cần URL của resource, dùng getResource():

~~~java
var url = context.getResource("/WEB-INF/templates/email.html");
if (url == null) {
    throw new IllegalStateException("Template not found");
}

try (var input = url.openStream()) {
    // Đọc nội dung template.
}
~~~

URL trả về có thể là URL nội bộ do container cung cấp, không nhất thiết là file: URL. Không giả định rằng có thể gọi new File(url.toURI()) cho mọi deployment.

### 8.3. getResourcePaths

getResourcePaths() trả về tập các đường dẫn con trực tiếp của một thư mục resource:

~~~java
Set<String> paths = context.getResourcePaths("/assets/");
if (paths != null) {
    for (String path : paths) {
        // Ghi nhận hoặc xử lý từng resource path.
    }
}
~~~

Đường dẫn thư mục kết thúc bằng /. Kết quả có thể chứa đường dẫn file và thư mục con. Phương thức trả về null nếu path không trỏ tới một thư mục resource có thể liệt kê.

Không dùng kết quả này để tự động công khai toàn bộ file nếu thư mục có thể chứa nội dung nội bộ. Hãy kiểm tra quyền và chỉ trả những resource được phép.

### 8.4. getRealPath

getRealPath() cố gắng chuyển virtual path thành đường dẫn filesystem:

~~~java
String realPath = context.getRealPath("/assets/logo.svg");
if (realPath == null) {
    // Container không thể cung cấp đường dẫn filesystem thật.
}
~~~

Giá trị trả về có thể là null, chẳng hạn khi ứng dụng chạy từ WAR chưa giải nén hoặc container không cung cấp filesystem path. Không dùng getRealPath() làm cách duy nhất để đọc tài nguyên đóng gói. Dùng getResourceAsStream() hoặc getResource() nếu chỉ cần nội dung.

## 9. Tổ chức source code và tạo WAR

Trong dự án Maven dùng cấu trúc web tiêu chuẩn:

~~~text
shop-app/
├── pom.xml
└── src/
    └── main/
        ├── java/
        │   └── com/example/shop/OrderServlet.java
        ├── resources/
        │   └── messages.properties
        └── webapp/
            ├── index.html
            ├── assets/
            │   ├── css/app.css
            │   └── js/app.js
            └── WEB-INF/
                ├── web.xml
                └── views/order-detail.jsp
~~~

Maven Web Application plugin đóng gói nội dung thành WAR. Ví dụ cấu hình packaging:

~~~xml
<project>
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.example</groupId>
    <artifactId>shop-app</artifactId>
    <version>1.0.0</version>
    <packaging>war</packaging>

    <build>
        <finalName>shop</finalName>
    </build>
</project>
~~~

Khi build:

~~~sh
mvn clean package
~~~

WAR thường được tạo tại:

~~~text
target/shop.war
~~~

Các class từ src/main/java được biên dịch vào WEB-INF/classes; resource từ src/main/resources cũng được đưa vào classpath của ứng dụng. Dependency runtime được đóng gói trong WEB-INF/lib theo cấu hình Maven. Nội dung src/main/webapp được đặt ở document root của WAR.

Đối chiếu cấu trúc WAR:

~~~sh
jar tf target/shop.war
~~~

Kiểm tra rằng:

- index.html và assets/** nằm ở root của WAR.
- WEB-INF/web.xml nằm đúng vị trí.
- Class ứng dụng nằm dưới WEB-INF/classes.
- Dependency runtime nằm dưới WEB-INF/lib.
- Không có file secret, file backup hoặc cấu hình môi trường production ngoài ý muốn trong document root.

## 10. URL mapping và context path

Tên WAR thường xác định context path khi Tomcat tự triển khai:

| File triển khai | Context path thường dùng |
|---|---|
| shop.war | /shop |
| ROOT.war | / |
| admin.war | /admin |

Đường dẫn tài nguyên công khai được tính từ context root. Với shop.war, file assets/app.css có URL /shop/assets/app.css. Với ROOT.war, cùng file đó có URL /assets/app.css.

Không hardcode context path trong CSS, JavaScript hoặc Java nếu có thể dùng context-aware URL. Với JSP, dùng pageContext.request.contextPath; với Servlet, dùng request.getContextPath().

Ví dụ trong Servlet:

~~~java
String contextPath = request.getContextPath();
String logoUrl = contextPath + "/assets/images/logo.svg";
~~~

Nếu ứng dụng được triển khai bằng Context descriptor với path tùy chỉnh, context path có thể không khớp tên WAR. Hãy kiểm tra deployment thực tế thay vì suy ra URL chỉ từ tên thư mục source.

## 11. Bảo vệ tài nguyên và tránh lộ dữ liệu

### 11.1. Chọn vị trí theo mức độ công khai

| Loại dữ liệu | Vị trí phù hợp |
|---|---|
| CSS, JavaScript, logo, icon, ảnh công khai | Document root hoặc JAR META-INF/resources |
| JSP dùng để render sau khi controller xử lý | WEB-INF/views |
| Servlet class và resource trên classpath | WEB-INF/classes |
| Dependency ứng dụng | WEB-INF/lib |
| Cấu hình ứng dụng không được truy cập trực tiếp | WEB-INF |
| Secret production, private key, token | Secret manager hoặc cấu hình bên ngoài WAR với quyền truy cập tối thiểu |
| File người dùng upload | Thư mục lưu trữ riêng ngoài document root, qua endpoint có kiểm tra quyền |

### 11.2. Không để file upload trong public document root

Nếu ứng dụng lưu file do người dùng upload vào document root, file có thể được truy cập trực tiếp nếu biết URL. Điều này có thể gây thực thi nội dung chủ động, lưu trữ mã độc hoặc lộ dữ liệu giữa người dùng.

Ưu tiên lưu file upload ngoài web root, dùng tên file do server sinh, kiểm tra loại nội dung và kích thước, rồi cung cấp endpoint tải file có xác thực và phân quyền. Nếu nghiệp vụ yêu cầu public file, tạo cơ chế công khai rõ ràng và chỉ đưa file đã được kiểm tra vào vùng public.

### 11.3. Không bật DefaultServlet ghi file

Tomcat DefaultServlet mặc định chỉ đọc tài nguyên. Tham số readonly=false có thể cho phép client sửa, xóa hoặc tải file lên server qua các phương thức được hỗ trợ. Không bật tùy chọn này nếu không có yêu cầu WebDAV/ghi file đã được thiết kế và bảo vệ bằng xác thực, phân quyền.

### 11.4. Không dùng symlink để mở rộng public root thiếu kiểm soát

Tomcat có cấu hình resource cho phép liên kết tới thư mục bên ngoài web application. Nếu cho phép symlink hoặc cấu hình external resource set thiếu kiểm soát, file ngoài document root có thể bị cung cấp như tài nguyên web. Đặc biệt trên filesystem không phân biệt chữ hoa/chữ thường, cấu hình allowLinking có thể gây rủi ro lộ nội dung JSP/source.

Chỉ cấu hình PreResources, PostResources hoặc symlink khi có nhu cầu cụ thể, xác định rõ thư mục được phép, quyền filesystem và loại file có thể truy cập. Không ánh xạ thư mục chứa cấu hình Tomcat, log, backup hoặc secret vào public resource root.

### 11.5. WEB-INF không thay thế authorization

WEB-INF bảo vệ file khỏi request trực tiếp, nhưng không thay thế xác thực và phân quyền cho dữ liệu nghiệp vụ. Nếu Servlet đọc file theo ID do người dùng gửi mà không kiểm tra quyền sở hữu, người dùng vẫn có thể lấy dữ liệu của người khác dù file nằm ngoài document root.

Luôn kiểm tra authorization ở endpoint đọc dữ liệu. Không tin rằng một tài nguyên an toàn chỉ vì nó không có URL trực tiếp.

## 12. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể có | Hướng kiểm tra |
|---|---|---|
| CSS hoặc JavaScript trả về 404 | Sai context path, sai vị trí trong WAR hoặc Servlet mapping chiếm URL | Kiểm tra WAR, request URL, context path và servlet-mapping |
| File có trong WEB-INF nhưng URL trả 404 | Container chặn truy cập trực tiếp theo Servlet Specification | Dùng ServletContext hoặc RequestDispatcher khi ứng dụng cần truy cập nội bộ |
| JSP dưới WEB-INF không hiển thị | Trình duyệt đang request trực tiếp hoặc ứng dụng dùng redirect | Dùng RequestDispatcher.forward từ Servlet/controller |
| getResourceAsStream trả null | Sai virtual path, thiếu dấu / đầu tiên hoặc resource không nằm trong web application | Kiểm tra path trong WAR và cách gọi API |
| getRealPath trả null | WAR chưa giải nén hoặc container không cung cấp filesystem path | Dùng getResource/getResourceAsStream |
| File nằm trong JAR nhưng URL không truy cập được | JAR không nằm trong WEB-INF/lib hoặc resource không ở META-INF/resources | Kiểm tra cấu trúc JAR và vị trí đóng gói |
| Tài nguyên cùng tên trong hai JAR cho kết quả khó đoán | Thứ tự tìm giữa các JAR không được bảo đảm | Dùng namespace/path riêng cho từng thư viện |
| Chạy trên Windows được nhưng Linux 404 | Khác biệt chữ hoa/chữ thường của tên file/path | So khớp chính xác tên file trong WAR và URL |
| Trang JSP bị tải như file hoặc lộ nội dung | Mapping JSP Servlet sai hoặc cấu hình container bị thay đổi | Kiểm tra mapping *.jsp, DefaultServlet và cấu hình deployment |
| Người dùng tải được file không mong muốn | File nhạy cảm nằm trong document root hoặc custom endpoint thiếu kiểm tra | Di chuyển file, rà soát mapping và authorization |
| WAR chạy từ thư mục nhưng lỗi khi chạy WAR đóng gói | Code phụ thuộc filesystem path hoặc getRealPath | Chuyển sang ServletContext resource API |

## 13. Quy trình kiểm tra một WAR trước khi triển khai

1. Mở danh sách file trong WAR và xác định document root.
2. Kiểm tra file HTML/CSS/JS/ảnh nằm ở đúng vị trí public.
3. Kiểm tra WEB-INF/web.xml, class trong WEB-INF/classes và dependency trong WEB-INF/lib.
4. Kiểm tra JSP nội bộ có nằm dưới WEB-INF nếu không cần truy cập trực tiếp.
5. Kiểm tra JAR có tài nguyên giao diện thì đặt chúng dưới META-INF/resources.
6. Tìm các file không nên công khai như .env, private key, backup, log, dump, file cấu hình production và source map chứa thông tin nội bộ.
7. Kiểm tra Servlet mapping để tránh API chiếm đường dẫn của static resource.
8. Xác minh directory listing bị tắt và DefaultServlet ở chế độ chỉ đọc.
9. Kiểm tra context path và các URL được render trong JSP/HTML.
10. Chạy thử request tới public resource, WEB-INF và endpoint nội bộ; xác nhận response đúng với chính sách.

## 14. Ví dụ kiểm thử sau triển khai

Giả sử ứng dụng shop.war được triển khai với context path /shop.

Kiểm tra tài nguyên công khai:

~~~sh
curl -I http://localhost:8080/shop/assets/css/app.css
curl -I http://localhost:8080/shop/assets/images/logo.svg
~~~

Kết quả mong đợi là response thành công cùng Content-Type phù hợp, ví dụ text/css hoặc image/svg+xml.

Kiểm tra WEB-INF:

~~~sh
curl -i http://localhost:8080/shop/WEB-INF/web.xml
curl -i http://localhost:8080/shop/WEB-INF/classes/application.properties
~~~

Kết quả mong đợi là client không nhận được nội dung của các file nội bộ; Tomcat thường trả 404 cho các request này.

Kiểm tra JSP nội bộ bằng endpoint điều khiển:

~~~java
request.setAttribute("message", "Order loaded");
request.getRequestDispatcher("/WEB-INF/views/order-detail.jsp")
       .forward(request, response);
~~~

Kiểm tra rằng trang được render thông qua controller và không thể truy cập JSP trực tiếp từ trình duyệt.

## 15. Kết luận

Document root là vùng tài nguyên web có thể được công bố qua HTTP. DefaultServlet thường phục vụ file tĩnh từ vùng này, còn WEB-INF chứa deployment descriptor, class, dependency và view nội bộ. Servlet container chặn request trực tiếp tới WEB-INF, nhưng code của ứng dụng vẫn có thể đọc resource bằng ServletContext hoặc chuyển tiếp nội bộ tới JSP.

JAR trong WEB-INF/lib có thể cung cấp public web resource qua META-INF/resources. Khi đọc tài nguyên, nên dùng ServletContext.getResource(), getResourceAsStream() hoặc getResourcePaths() để không phụ thuộc WAR đã giải nén hay chưa. getRealPath() có thể trả null.

Đóng gói đúng vị trí giúp ứng dụng phục vụ giao diện ổn định và hạn chế lộ nội dung nội bộ. Hãy để file public trong document root, giữ JSP và cấu hình nội bộ dưới WEB-INF, quản lý secret bên ngoài WAR, đồng thời kiểm tra mapping, DefaultServlet và quyền truy cập trước khi triển khai production.

## 16. Tài liệu tham khảo chính thức

- Apache Tomcat 10.1 - Application Developer's Guide: Source Organization: https://tomcat.apache.org/tomcat-10.1-doc/appdev/source.html
- Apache Tomcat 10.1 - Application Developer's Guide: Deployment: https://tomcat.apache.org/tomcat-10.1-doc/appdev/deployment.html
- Apache Tomcat 10.1 - Default Servlet Reference: https://tomcat.apache.org/tomcat-10.1-doc/default-servlet.html
- Apache Tomcat 10.1 - The Resources Component: https://tomcat.apache.org/tomcat-10.1-doc/config/resources.html
- Apache Tomcat 10.1 - The Context Container: https://tomcat.apache.org/tomcat-10.1-doc/config/context.html
- Apache Tomcat 10.1 - Security Considerations: https://tomcat.apache.org/tomcat-10.1-doc/security-howto.html
- Jakarta Servlet 6.1 Specification: https://jakarta.ee/specifications/servlet/6.1/jakarta-servlet-spec-6.1.html
- Jakarta Servlet 6.1 - ServletContext API: https://jakarta.ee/specifications/servlet/6.1/apidocs/jakarta.servlet/jakarta/servlet/ServletContext.html
