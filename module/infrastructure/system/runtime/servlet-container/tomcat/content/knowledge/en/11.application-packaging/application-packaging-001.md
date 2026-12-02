# Cấu trúc WAR và thư mục ứng dụng đã giải nén

Apache Tomcat triển khai ứng dụng web Java theo mô hình Web Application. Ứng dụng có thể được đóng gói thành file `WAR` (Web Application Archive) hoặc được đặt dưới dạng **thư mục đã giải nén** (*exploded web application*). Hai dạng này có cùng cấu trúc nội dung; khác nhau ở cách lưu trữ và cách đưa artifact vào môi trường chạy.

Hiểu cấu trúc WAR giúp xác định lớp Java, thư viện, tài nguyên tĩnh, descriptor và metadata nằm ở đâu. Hiểu exploded directory giúp vận hành triển khai, phân quyền, cập nhật và xử lý sự cố đúng cách. Đây là kiến thức nền tảng khi xây dựng artifact có thể lặp lại và triển khai an toàn trên Tomcat.

## 1. WAR là gì?

WAR là một file archive theo định dạng ZIP, chứa nội dung của một ứng dụng web theo quy ước của Java/Jakarta Servlet. Tomcat đọc cấu trúc bên trong WAR để tạo Web Application Context, nạp lớp Java, thư viện, tài nguyên và deployment metadata.

Ví dụ tên file:

- `orders.war`: ứng dụng đặt hàng.
- `inventory.war`: ứng dụng quản lý kho.
- `ROOT.war`: ứng dụng gốc của một Host.

WAR là artifact triển khai. Nó không phải một file Java chạy độc lập như executable JAR; Tomcat cung cấp Servlet container, class loading và HTTP runtime để chạy ứng dụng bên trong WAR.

Một WAR đúng cấu trúc có các thư mục ứng dụng ở ngay cấp gốc của archive. Không nên đóng gói thêm một thư mục dự án bao bên ngoài khiến `WEB-INF` bị lồng sai cấp.

## 2. Cấu trúc chuẩn bên trong WAR

Một ứng dụng web có thể có cấu trúc tổng quát như sau:

~~~text
orders.war
├── index.html
├── assets/
│   ├── app.css
│   └── app.js
├── images/
│   └── logo.svg
├── WEB-INF/
│   ├── web.xml
│   ├── classes/
│   │   └── com/
│   │       └── example/
│   │           └── orders/
│   │               └── OrderServlet.class
│   ├── lib/
│   │   ├── orders-service.jar
│   │   └── json-library.jar
│   ├── views/
│   │   └── order-detail.jsp
│   └── tags/
└── META-INF/
    ├── MANIFEST.MF
    └── context.xml
~~~

Không phải ứng dụng nào cũng cần mọi file và thư mục trên. Ví dụ, ứng dụng sử dụng annotation có thể không cần `WEB-INF/web.xml`; ứng dụng không dùng JSP có thể không có `WEB-INF/views`. Các thành phần quan trọng:

| Thành phần | Mục đích |
|---|---|
| File ở cấp gốc | Tài nguyên có thể được truy cập qua HTTP như HTML, CSS, JavaScript và hình ảnh |
| `WEB-INF/` | Chứa thành phần nội bộ của ứng dụng, không được truy cập trực tiếp qua URL |
| `WEB-INF/web.xml` | Deployment descriptor của ứng dụng |
| `WEB-INF/classes/` | Lớp Java đã biên dịch và tài nguyên trên classpath của ứng dụng |
| `WEB-INF/lib/` | Các JAR dependency của ứng dụng |
| `WEB-INF/views/` | Có thể chứa JSP hoặc view nội bộ, thường được truy cập qua forward |
| `META-INF/` | Metadata của archive và metadata tích hợp với nền tảng/container |

Tên thư mục chuẩn là `WEB-INF` và `META-INF`. Trên Linux, filesystem thường phân biệt chữ hoa/chữ thường, vì vậy `web-inf` hoặc `Web-Inf` không tương đương `WEB-INF`.

## 3. WEB-INF và ranh giới tài nguyên công khai

`WEB-INF` là thư mục đặc biệt của Web Application. Container không cho client truy cập trực tiếp nội dung bên trong qua URL.

Ví dụ:

- `https://example.com/orders/index.html` có thể phục vụ file `index.html` ở cấp gốc.
- `https://example.com/orders/WEB-INF/web.xml` không được phép trả trực tiếp nội dung file.
- `https://example.com/orders/WEB-INF/views/order-detail.jsp` không được gọi trực tiếp từ browser.

Nếu JSP được đặt trong `WEB-INF/views`, một Servlet hoặc controller có thể chuyển tiếp request tới JSP bằng `RequestDispatcher.forward()`. Cách này giúp tránh để người dùng gọi thẳng trang view và bỏ qua bước kiểm tra nghiệp vụ.

`WEB-INF` không phải một cơ chế phân quyền filesystem. Nó là quy tắc truy cập tài nguyên HTTP của web application. Tài khoản hệ điều hành chạy Tomcat vẫn cần quyền file phù hợp, và ứng dụng vẫn phải kiểm tra quyền truy cập nghiệp vụ.

## 4. WEB-INF/web.xml: deployment descriptor

`web.xml` mô tả các thành phần triển khai của ứng dụng, ví dụ:

- Servlet và servlet mapping.
- Filter và filter mapping.
- Listener.
- Context parameter.
- Session configuration.
- Welcome file.
- Security constraint và login configuration.
- Tham chiếu tới resource như JNDI.

Ví dụ descriptor Jakarta Servlet 6.0:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<web-app
    xmlns="https://jakarta.ee/xml/ns/jakartaee"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:schemaLocation="
      https://jakarta.ee/xml/ns/jakartaee
      https://jakarta.ee/xml/ns/jakartaee/web-app_6_0.xsd"
    version="6.0">

    <display-name>Orders Application</display-name>

    <servlet>
        <servlet-name>OrderServlet</servlet-name>
        <servlet-class>
            com.example.orders.OrderServlet
        </servlet-class>
        <load-on-startup>1</load-on-startup>
    </servlet>

    <servlet-mapping>
        <servlet-name>OrderServlet</servlet-name>
        <url-pattern>/orders/*</url-pattern>
    </servlet-mapping>

    <welcome-file-list>
        <welcome-file>index.html</welcome-file>
    </welcome-file-list>

</web-app>
~~~

Descriptor phải tương thích với Servlet API mà phiên bản Tomcat hỗ trợ. Ví dụ trên dùng Jakarta Servlet 6.0, phù hợp với Tomcat 10.1. Ứng dụng trên Tomcat 9 dùng namespace `javax.servlet` và descriptor theo Servlet 4.0.

Ứng dụng có thể khai báo Servlet bằng annotation và không cần `web.xml` nếu không có cấu hình descriptor bổ sung. Tuy nhiên, khi `web.xml` tồn tại, cần hiểu quy tắc kết hợp metadata với annotation và web fragment; thuộc tính `metadata-complete` cũng có thể ảnh hưởng việc quét metadata.

## 5. WEB-INF/classes: lớp Java và tài nguyên classpath

Các lớp Java đã biên dịch được đặt dưới `WEB-INF/classes`. Cấu trúc thư mục phải phản ánh package của lớp.

Ví dụ lớp:

~~~java
package com.example.orders;

public class OrderService {
    // Business logic
}
~~~

File biên dịch cần nằm tại:

~~~text
WEB-INF/classes/com/example/orders/OrderService.class
~~~

Nếu ứng dụng cần file cấu hình hoặc tài nguyên được đọc bằng classloader, các file đó có thể nằm trong `WEB-INF/classes` theo cấu trúc package tương ứng.

Ví dụ:

~~~text
WEB-INF/classes/
├── com/example/orders/OrderService.class
└── com/example/orders/messages.properties
~~~

Ứng dụng có thể đọc resource bằng classloader:

~~~java
try (InputStream input =
         getClass().getClassLoader()
             .getResourceAsStream(
                 "com/example/orders/messages.properties")) {

    if (input == null) {
        throw new IllegalStateException("Resource not found");
    }

    // Đọc nội dung resource
}
~~~

Không đặt file secret, private key hoặc dữ liệu vận hành nhạy cảm trong `WEB-INF/classes` nếu WAR được lưu trong repository, artifact registry hoặc chia sẻ cho nhiều môi trường. Nên đưa cấu hình theo môi trường ra ngoài artifact và cấp quyền đọc theo tài khoản service.

## 6. WEB-INF/lib: thư viện phụ thuộc

Các JAR mà ứng dụng cần trong runtime thường được đặt trong `WEB-INF/lib`. Tomcat đưa các thư viện này vào phạm vi classloader của Web Application.

Ví dụ:

~~~text
WEB-INF/lib/
├── orders-domain.jar
├── database-access.jar
├── jackson-databind.jar
└── logging-adapter.jar
~~~

Cần lưu ý:

- Chỉ đóng gói dependency cần thiết ở runtime.
- Không đóng gói Servlet API hoặc JSP API mà Tomcat cung cấp.
- Tránh đóng gói nhiều phiên bản của cùng một thư viện.
- Kiểm tra dependency transitively được đưa vào WAR.
- Tránh đưa thư viện nội bộ của Tomcat vào `WEB-INF/lib`.
- Xác nhận giấy phép và nguồn gốc của thư viện bên thứ ba.

Nếu đóng gói `jakarta.servlet-api` hoặc `javax.servlet-api` vào WAR như một dependency runtime thông thường, ứng dụng có thể gặp xung đột class loading hoặc lỗi kiểu dữ liệu giữa API của ứng dụng và API do container cung cấp. Với Maven, dependency Servlet API thường được khai báo scope `provided`.

Ví dụ cho ứng dụng nhắm tới Tomcat 10.1:

~~~xml
<dependency>
    <groupId>jakarta.servlet</groupId>
    <artifactId>jakarta.servlet-api</artifactId>
    <version>6.0.0</version>
    <scope>provided</scope>
</dependency>
~~~

`provided` có nghĩa dependency được dùng khi biên dịch và kiểm thử nhưng không được đóng gói như thư viện runtime của ứng dụng. Hãy chọn phiên bản API phù hợp với phiên bản Tomcat mục tiêu.

## 7. META-INF và metadata trong ứng dụng web

`META-INF` ở cấp gốc WAR chứa metadata của archive. Một số file thường gặp:

| Đường dẫn | Mục đích |
|---|---|
| `META-INF/MANIFEST.MF` | Metadata của archive, ví dụ thông tin build hoặc version |
| `META-INF/context.xml` | Context descriptor riêng của Tomcat, nếu cơ chế triển khai được cấu hình sử dụng |
| `META-INF/services/` | Khai báo Java Service Provider cho các API hỗ trợ cơ chế SPI |

`META-INF/context.xml` là cấu hình đặc thù của Tomcat, không phải deployment descriptor portable thay thế `WEB-INF/web.xml`. Nó có thể chứa cấu hình Context như Resource hoặc Valve tùy nhu cầu. Trong môi trường production, Context descriptor đặt ngoài WAR dưới `CATALINA_BASE/conf/<Engine>/<Host>/` thường dễ quản lý và thay đổi độc lập với artifact hơn.

Ví dụ descriptor bên ngoài cho ứng dụng `orders`:

~~~text
$CATALINA_BASE/
└── conf/
    └── Catalina/
        └── localhost/
            └── orders.xml
~~~

Nội dung có thể tham chiếu tới một WAR nằm ngoài `appBase`:

~~~xml
<Context docBase="/srv/apps/orders/releases/orders.war" />
~~~

Khi dùng Context descriptor bên ngoài, tên file descriptor xác định context path theo quy tắc triển khai của Tomcat. Không đặt thêm thuộc tính `path` tùy tiện trong descriptor này. Hãy bảo đảm `docBase` trỏ tới artifact hoặc thư mục tồn tại và tài khoản Tomcat có quyền đọc.

## 8. META-INF/resources trong thư viện JAR

Servlet specification hỗ trợ tài nguyên web trong thư viện JAR tại:

~~~text
META-INF/resources/
~~~

Ví dụ một JAR UI component:

~~~text
ui-components.jar
└── META-INF/
    └── resources/
        ├── ui/
        │   ├── widget.css
        │   └── widget.js
        └── images/
            └── icon.svg
~~~

Các tài nguyên này có thể được cung cấp như tài nguyên của Web Application theo quy tắc Servlet. Cơ chế này hữu ích cho thư viện đóng gói CSS, JavaScript, hình ảnh hoặc tài nguyên giao diện mà ứng dụng sử dụng.

Không nhầm `META-INF/resources` với `WEB-INF`: đây là cách thư viện đóng góp tài nguyên web, còn `WEB-INF` chứa thành phần nội bộ không được truy cập trực tiếp.

## 9. Cấu trúc exploded web application

Exploded web application là nội dung WAR đã được giải nén thành một thư mục. Ví dụ:

~~~text
$CATALINA_BASE/webapps/
└── orders/
    ├── index.html
    ├── assets/
    │   ├── app.css
    │   └── app.js
    ├── WEB-INF/
    │   ├── web.xml
    │   ├── classes/
    │   │   └── com/example/orders/OrderServlet.class
    │   └── lib/
    │       ├── orders-service.jar
    │       └── json-library.jar
    └── META-INF/
        └── MANIFEST.MF
~~~

Nếu thư mục nằm trong `appBase` của Host, tên thư mục thường xác định context path. Ví dụ:

| Tên thư mục | Context path |
|---|---|
| `orders/` | `/orders` |
| `inventory/` | `/inventory` |
| `ROOT/` | Context gốc `/` (chuỗi rỗng trong Servlet API) |

Exploded directory có cùng cấu trúc nội dung như WAR. Khác biệt là filesystem hiển thị từng file, thuận tiện khi kiểm tra, phân quyền hoặc phục vụ tài nguyên trực tiếp.

Không tạo thêm một cấp thư mục bao ngoài. Ví dụ sai:

~~~text
orders/
└── orders/
    ├── index.html
    └── WEB-INF/
~~~

Trong ví dụ sai, Tomcat nhìn thấy thư mục `orders` ở cấp đầu tiên nhưng không thấy `WEB-INF` tại vị trí gốc của ứng dụng. Hãy đặt `WEB-INF`, `META-INF` và tài nguyên public trực tiếp dưới thư mục ứng dụng.

## 10. Tomcat giải nén WAR như thế nào?

Thuộc tính `unpackWARs` trên Host quyết định Tomcat có giải nén WAR thành exploded directory khi triển khai hay không.

Ví dụ:

~~~xml
<Host
    name="shop.example.com"
    appBase="webapps"
    unpackWARs="true"
    autoDeploy="true"
    deployOnStartup="true">
</Host>
~~~

Với `unpackWARs="true"`, Tomcat thường giải nén WAR vào thư mục cùng tên trong `appBase`. Điều này tạo ra exploded application để container truy cập file theo filesystem.

Với `unpackWARs="false"`, Tomcat có thể triển khai trực tiếp từ WAR mà không tạo bản giải nén đầy đủ trong `appBase`. Tuy vậy, ứng dụng vẫn có thể cần vùng `work`, `temp`, log và các dữ liệu runtime khác. Không nên hiểu tùy chọn này là Tomcat không ghi file nào lên đĩa.

Các thuộc tính liên quan:

| Thuộc tính | Vai trò |
|---|---|
| `appBase` | Thư mục chứa WAR và exploded applications của Host |
| `unpackWARs` | Có giải nén WAR khi deploy hay không |
| `autoDeploy` | Có theo dõi thay đổi và triển khai khi Tomcat đang chạy hay không |
| `deployOnStartup` | Có triển khai các ứng dụng tìm thấy khi khởi động Host hay không |

Các tùy chọn này cần được xem cùng quy trình release. Nếu pipeline triển khai artifact bất biến và chủ động restart/redeploy, có thể tắt auto-deploy để tránh Tomcat quan sát một file đang được copy dở.

## 11. Tên WAR và cách Tomcat xác định Context path

Khi triển khai WAR trong `appBase`, Tomcat thường suy ra context path từ tên artifact:

| Tên artifact | Context path |
|---|---|
| `ROOT.war` | `/` (context path rỗng) |
| `orders.war` | `/orders` |
| `inventory.war` | `/inventory` |
| `reports.war` | `/reports` |

Ví dụ:

~~~text
webapps/
├── ROOT.war
├── orders.war
└── inventory.war
~~~

Các URL tương ứng có thể là:

- `https://shop.example.com/`
- `https://shop.example.com/orders/`
- `https://shop.example.com/inventory/`

Tên file có ý nghĩa triển khai, không chỉ là tên hiển thị. Nếu đổi `orders.war` thành `order-api.war`, context path mặc định cũng thay đổi thành `/order-api`. Client, reverse proxy, callback URL và health check cần được cập nhật tương ứng.

Tomcat hỗ trợ parallel deployment bằng cách gắn version vào tên artifact, ví dụ `orders##v2.war`. Context path vẫn là `/orders`, còn `v2` là version identifier phục vụ cơ chế triển khai song song. Cần quản lý session và thời điểm loại bỏ phiên bản cũ theo quy tắc parallel deployment.

## 12. WAR và exploded directory: nên dùng dạng nào?

| Tiêu chí | WAR | Exploded directory |
|---|---|---|
| Phân phối | Một file artifact | Một cây thư mục |
| Kiểm tra nội dung | Cần liệt kê hoặc giải nén archive | Có thể duyệt trực tiếp |
| Tính bất biến | Dễ checksum và lưu trữ theo version | Cần quản lý toàn bộ cây file |
| Triển khai | Copy hoặc publish một artifact | Đồng bộ nhiều file/thư mục |
| Quyền truy cập | Quyền đọc file WAR và vùng runtime | Quyền đọc trên toàn bộ cây thư mục |
| Cập nhật | Thay artifact theo quy trình deploy | Cần thay cây thư mục theo cách nhất quán |
| Phù hợp | CI/CD, artifact repository, release có version | Một số mô hình triển khai nội bộ hoặc debug có kiểm soát |

WAR thường thuận tiện cho CI/CD vì tạo ra một artifact có thể checksum, lưu trong registry và triển khai giống nhau ở nhiều môi trường. Exploded directory hữu ích khi cần xem cấu trúc file hoặc triển khai theo cơ chế đồng bộ thư mục.

Dù chọn dạng nào, không nên sửa trực tiếp file trong ứng dụng đang phục vụ traffic. Cập nhật từng file có thể khiến request đọc được một trạng thái nửa cũ nửa mới. Hãy tạo release mới hoàn chỉnh rồi chuyển đổi theo quy trình có kiểm soát.

## 13. Tạo WAR bằng Maven

Với Maven, project web thường có packaging là `war`. Cấu trúc nguồn phổ biến:

~~~text
orders/
├── pom.xml
└── src/
    └── main/
        ├── java/
        │   └── com/example/orders/OrderServlet.java
        ├── resources/
        │   └── application.properties
        └── webapp/
            ├── index.html
            └── WEB-INF/
                └── web.xml
~~~

Ví dụ khai báo packaging và Servlet API:

~~~xml
<project>
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>orders</artifactId>
    <version>1.0.0</version>
    <packaging>war</packaging>

    <dependencies>
        <dependency>
            <groupId>jakarta.servlet</groupId>
            <artifactId>jakarta.servlet-api</artifactId>
            <version>6.0.0</version>
            <scope>provided</scope>
        </dependency>
    </dependencies>
</project>
~~~

Build:

~~~bash
mvn clean package
~~~

Artifact thường được tạo tại:

~~~text
target/orders-1.0.0.war
~~~

Maven WAR Plugin lấy nội dung web từ `src/main/webapp`, lớp biên dịch từ `target/classes` và dependency runtime để tạo cấu trúc archive. Dependency có scope `provided` không được đóng gói như thư viện runtime trong `WEB-INF/lib`.

Tên file WAR có thể được điều chỉnh trong cấu hình build. Nếu đổi tên artifact khi phát hành, cần xác nhận context path mà Tomcat sẽ tạo từ tên mới.

## 14. Kiểm tra nội dung WAR trước khi deploy

Có thể dùng `jar` để liệt kê nội dung:

~~~bash
jar tf target/orders-1.0.0.war
~~~

Hoặc dùng công cụ ZIP tương ứng:

~~~bash
unzip -l target/orders-1.0.0.war
~~~

Kiểm tra các điểm:

- `WEB-INF/` nằm ở cấp gốc archive.
- Lớp Java có trong `WEB-INF/classes`.
- Dependency runtime có trong `WEB-INF/lib`.
- Servlet API không bị đóng gói sai scope.
- `web.xml` và descriptor có namespace/version đúng.
- Không có file secret, keystore hoặc dữ liệu môi trường production.
- Không có file tạm, log, thư mục build hoặc source không cần thiết.
- Không có hai phiên bản xung đột của cùng một dependency.
- Static resources nằm ở vị trí dự kiến.

Có thể tạo checksum để xác định artifact giữa các môi trường:

~~~bash
sha256sum target/orders-1.0.0.war
~~~

Trên Windows PowerShell:

~~~powershell
Get-FileHash .\target\orders-1.0.0.war -Algorithm SHA256
~~~

Checksum giúp xác nhận file được triển khai đúng với artifact đã build. Nó không thay thế kiểm tra nguồn gốc artifact, chữ ký số hoặc quy trình kiểm soát quyền truy cập vào artifact repository.

## 15. Triển khai WAR vào appBase

Với Host dùng `appBase="webapps"`, có thể triển khai WAR vào:

~~~text
$CATALINA_BASE/webapps/orders.war
~~~

Tomcat có thể phát hiện và triển khai ứng dụng khi khởi động hoặc khi `autoDeploy` được bật. Khi triển khai thành công, log sẽ ghi nhận Context được deploy.

Một quy trình triển khai cơ bản:

1. Build WAR từ source đã được review.
2. Kiểm tra cấu trúc và dependency của WAR.
3. Tạo checksum và lưu artifact vào nơi phát hành.
4. Chuyển artifact tới máy chủ theo quy trình đã phê duyệt.
5. Đặt WAR vào appBase theo cách tránh để Tomcat đọc file đang copy dở.
6. Theo dõi log deploy và xác nhận Context khởi động.
7. Chạy smoke test cho endpoint quan trọng.
8. Theo dõi error rate và log sau phát hành.

Nếu `autoDeploy` đang bật, copy trực tiếp một file WAR lớn vào appBase có thể khiến Tomcat phát hiện file trước khi quá trình copy hoàn tất, tùy cách triển khai và thời điểm scan. Có thể upload vào thư mục staging nằm ngoài appBase, xác minh file xong rồi chuyển/đổi tên vào vị trí triển khai bằng thao tác phù hợp với hệ điều hành và quy trình release.

Nếu triển khai exploded directory, hãy tạo toàn bộ cây file ở vị trí staging rồi chuyển đổi nguyên cây theo quy trình có kiểm soát. Không đồng bộ từng file vào thư mục đang phục vụ traffic.

## 16. Phân biệt appBase, docBase và Context descriptor

Ba khái niệm thường bị nhầm:

- `appBase` là thư mục gốc mà Host dùng để tìm các ứng dụng triển khai.
- `docBase` là WAR hoặc thư mục cụ thể làm nguồn nội dung cho một Context.
- Context descriptor là file cấu hình riêng cho Context, có thể đặt trong `CATALINA_BASE/conf/<Engine>/<Host>/`.

Ví dụ:

~~~text
CATALINA_BASE/
├── conf/
│   └── Catalina/
│       └── localhost/
│           └── orders.xml
└── webapps/
    └── ROOT.war
~~~

Nội dung `orders.xml`:

~~~xml
<Context docBase="/srv/apps/orders/releases/orders-1.0.0.war" />
~~~

Trong trường hợp này, Context descriptor có tên `orders.xml`, vì vậy ứng dụng được gắn với context path `/orders`. `docBase` tham chiếu tới WAR ở vị trí ngoài appBase.

Không nên khai báo cùng một ứng dụng đồng thời theo nhiều cách khiến Tomcat triển khai trùng Context. Đặc biệt, nếu Context descriptor bên ngoài tham chiếu `docBase`, hãy đặt artifact ở vị trí phù hợp với quy tắc triển khai và tránh tạo thêm một bản trùng trong appBase.

## 17. Thư mục runtime không thuộc WAR

Tomcat và ứng dụng có thể tạo file trong các vùng runtime:

| Thư mục | Vai trò |
|---|---|
| `CATALINA_BASE/logs` | Log của Tomcat và ứng dụng theo cấu hình |
| `CATALINA_BASE/temp` | File tạm |
| `CATALINA_BASE/work` | Dữ liệu làm việc, ví dụ JSP được biên dịch |
| `CATALINA_BASE/webapps` | WAR hoặc exploded applications nếu dùng làm appBase |
| Thư mục dữ liệu riêng | Upload, export hoặc file nghiệp vụ cần lưu lâu dài |

Các file được tạo trong `work` hoặc `temp` không phải thành phần nguồn của WAR. Ví dụ, JSP có thể được Tomcat biên dịch thành servlet class và lưu trong work directory. Không nên chỉnh sửa các file sinh ra này để thay đổi logic ứng dụng; hãy sửa source và build lại WAR.

Không lưu dữ liệu nghiệp vụ cần giữ lâu dài trong `temp` hoặc `work`. Khi redeploy hoặc dọn runtime, các thư mục này có thể được xóa và tạo lại.

## 18. Quyền truy cập và bảo vệ artifact

Tài khoản Tomcat thường cần đọc WAR hoặc cây exploded application. Quyền ghi phụ thuộc cách deploy:

- Nếu Tomcat tự bung WAR, nó cần quyền ghi vào vị trí giải nén.
- Nếu pipeline chuẩn bị sẵn exploded directory, Tomcat thường chỉ cần đọc nội dung ứng dụng.
- Tomcat cần quyền ghi vào các thư mục runtime như `logs`, `temp` và `work`.
- Tài khoản triển khai có thể là tài khoản khác với tài khoản chạy Tomcat.

Không cấp quyền ghi toàn bộ cây cài đặt cho tiến trình Tomcat nếu không cần. Nếu ứng dụng bị khai thác, quyền ghi rộng có thể cho phép mã chạy trong JVM sửa artifact hoặc cấu hình.

Các nguyên tắc bảo vệ:

- Không đóng gói password, API token, private key hoặc keystore production vào WAR.
- Không đặt file upload của người dùng trong thư mục có thể thực thi như một ứng dụng mới.
- Giới hạn quyền ghi vào appBase và Context descriptor.
- Xác minh nguồn gốc và checksum của artifact.
- Quét dependency và kiểm tra giấy phép thư viện.
- Không cho phép người dùng cuối upload WAR hoặc JAR vào vị trí triển khai.
- Tách dữ liệu runtime khỏi artifact bất biến.

## 19. Lỗi thường gặp khi đóng gói và triển khai

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Tomcat báo không tìm thấy `WEB-INF/web.xml` hoặc lớp | Archive có thêm một thư mục bao ngoài, cấu trúc sai cấp | Dùng `jar tf` và kiểm tra vị trí `WEB-INF` |
| Context không được deploy | WAR hỏng, tên file không hợp lệ hoặc lỗi descriptor | Kiểm tra ZIP, startup/deploy log và `web.xml` |
| `ClassNotFoundException` | Thiếu JAR hoặc lớp nằm sai package path | Kiểm tra `WEB-INF/classes` và `WEB-INF/lib` |
| `NoClassDefFoundError` hoặc lỗi linkage | Dependency thiếu, trùng version hoặc namespace không tương thích | Kiểm tra dependency tree và nội dung WAR |
| `ClassCastException` liên quan Servlet API | Đóng gói API container hoặc dùng lẫn `javax` và `jakarta` | Kiểm tra scope và phiên bản API |
| 404 sau khi đổi tên WAR | Context path đổi theo tên artifact | Kiểm tra URL, proxy route và health check |
| Ứng dụng vẫn chạy code cũ | Exploded directory cũ, session gắn version hoặc deploy chưa hoàn tất | Kiểm tra artifact, Context version và deploy log |
| Tomcat không giải nén WAR | `unpackWARs` hoặc quyền appBase không phù hợp | Kiểm tra Host config và quyền tài khoản service |
| Static resource không tải được | File nằm trong `WEB-INF`, sai case hoặc mapping tĩnh bị thay đổi | Kiểm tra archive path, DefaultServlet và URL |
| JSP báo lỗi biên dịch | JSP, dependency hoặc quyền work directory có vấn đề | Kiểm tra log Jasper và `CATALINA_BASE/work` |

Khi xử lý sự cố, hãy xác định artifact đã được build đúng chưa trước khi thay đổi cấu hình Tomcat. Một WAR thiếu class hoặc có dependency sai không thể được sửa bằng cách tăng thread hay đổi Connector.

## 20. Checklist nghiệm thu WAR và exploded application

Trước khi phát hành, xác nhận:

- [ ] WAR có cấu trúc đúng và `WEB-INF` nằm ở cấp gốc.
- [ ] `web.xml` dùng đúng Servlet namespace và version nếu có.
- [ ] Lớp Java nằm đúng package path trong `WEB-INF/classes`.
- [ ] Dependency runtime nằm trong `WEB-INF/lib`.
- [ ] Servlet/JSP API do container cung cấp không bị đóng gói trùng.
- [ ] Không có secret, private key, log hoặc dữ liệu môi trường trong WAR.
- [ ] Tài nguyên public và tài nguyên nội bộ được đặt đúng vị trí.
- [ ] Context path suy ra từ tên WAR/thư mục đúng với URL dự kiến.
- [ ] `appBase`, `docBase`, `unpackWARs` và `autoDeploy` phù hợp quy trình deploy.
- [ ] Tài khoản Tomcat có quyền đọc artifact và ghi đúng các thư mục runtime.
- [ ] Artifact có checksum và được lưu theo version.
- [ ] Đã triển khai trên staging và chạy smoke test.
- [ ] Có phương án rollback về artifact đã nghiệm thu trước đó.

WAR là đơn vị đóng gói thuận tiện để phân phối và triển khai ứng dụng web; exploded directory là biểu diễn đã giải nén với cùng cấu trúc nội dung. Khi hiểu rõ `WEB-INF`, `META-INF`, `classes`, `lib`, context path và các thư mục runtime, bạn có thể tạo artifact nhất quán, phân quyền đúng và triển khai Tomcat theo quy trình có thể lặp lại.

