# META-INF và metadata đi kèm ứng dụng

Một ứng dụng Java web được đóng gói thành WAR không chỉ chứa class, thư viện và trang web. Bên cạnh các thư mục như WEB-INF/classes và WEB-INF/lib, gói WAR còn có thể chứa thư mục META-INF với các tệp mô tả cách ứng dụng được xây dựng, triển khai, phát hiện thành phần và tích hợp với thư viện.

Trong Tomcat, META-INF xuất hiện ở nhiều cấp khác nhau và mỗi vị trí có ý nghĩa riêng. META-INF/context.xml ở gốc WAR có thể cung cấp Context descriptor đặc thù Tomcat; META-INF/web-fragment.xml trong một JAR ở WEB-INF/lib khai báo thành phần theo Servlet; META-INF/services đăng ký implementation cho Java Service Provider Interface; còn META-INF/MANIFEST.MF mô tả metadata của archive.

Đặt metadata đúng vị trí giúp Tomcat và framework phát hiện thành phần đúng cách. Đặt sai cấp, sai tên hoặc đóng gói nhầm dependency có thể khiến ServletContainerInitializer không chạy, Filter không được đăng ký, tag library không được tìm thấy hoặc cấu hình môi trường bị đưa nhầm vào artifact.

## 1. Cấu trúc WAR và vị trí của META-INF

Một WAR là archive ZIP có cấu trúc dành cho web application. Cấu trúc cơ bản:

~~~text
orders.war
├── index.html
├── assets/
│   ├── app.css
│   └── app.js
├── META-INF/
│   ├── MANIFEST.MF
│   └── context.xml
└── WEB-INF/
    ├── web.xml
    ├── classes/
    │   └── com/example/...
    └── lib/
        ├── orders-service.jar
        ├── reporting-library.jar
        └── database-driver.jar
~~~

Hai khu vực META-INF dễ bị nhầm:

1. META-INF ở gốc WAR là metadata của archive hoặc cấu hình triển khai do container hỗ trợ.
2. META-INF bên trong từng JAR ở WEB-INF/lib là metadata của thư viện đó, ví dụ web-fragment.xml, services, TLD và manifest riêng của JAR.

Ví dụ, file sau nằm trong JAR:

~~~text
WEB-INF/lib/reporting-library.jar
└── META-INF/
    ├── MANIFEST.MF
    ├── web-fragment.xml
    ├── services/
    │   └── jakarta.servlet.ServletContainerInitializer
    └── resources/
        └── reporting/
            └── report.css
~~~

Không chuyển web-fragment.xml từ bên trong JAR ra META-INF ở gốc WAR rồi kỳ vọng Servlet container sẽ đọc nó như một web fragment. Vị trí và cấp archive là một phần của quy tắc phát hiện metadata.

## 2. META-INF/MANIFEST.MF

Manifest là tệp metadata chuẩn của Java archive. Với WAR, manifest thường nằm ở META-INF/MANIFEST.MF tại gốc archive; mỗi JAR thư viện cũng có manifest riêng.

Manifest dùng các cặp thuộc tính tên/giá trị để mô tả archive. Một ví dụ:

~~~text
Manifest-Version: 1.0
Implementation-Title: Orders Web Application
Implementation-Version: 2.4.1
Implementation-Vendor: Example Engineering
Build-Jdk-Spec: 17
Created-By: Maven JAR Plugin
~~~

Các thuộc tính thường gặp:

| Thuộc tính | Ý nghĩa |
|---|---|
| Manifest-Version | Phiên bản định dạng manifest; giá trị thường là 1.0 |
| Main-Class | Lớp có phương thức main để chạy archive executable; thường không có vai trò khởi động WAR trong Tomcat |
| Class-Path | Danh sách archive phụ thuộc theo cơ chế manifest của Java launcher/classloader; không nên dùng làm cách chính để khai báo thư viện web |
| Specification-Title / Specification-Version | Metadata về specification mà archive triển khai |
| Implementation-Title / Implementation-Version | Tên và phiên bản implementation |
| Implementation-Vendor | Đơn vị cung cấp implementation |
| Build-Jdk-Spec | Phiên bản Java specification dùng khi build, nếu build tool ghi thuộc tính này |
| Sealed | Khai báo package trong archive có được sealing hay không, tùy cơ chế Java archive |

Manifest có thể chứa metadata bổ ích cho kiểm kê, chẩn đoán và truy vết bản build. Nó không thay thế web.xml, Context descriptor hoặc cấu hình runtime của Tomcat.

### 2.1. Không dùng Manifest thay cho WEB-INF/lib

Một lỗi đóng gói là đặt tên JAR vào thuộc tính Class-Path rồi không đưa dependency vào WEB-INF/lib. Cơ chế tìm class của web application trong Tomcat dựa trên webapp classloader và cấu trúc ứng dụng. Để dependency của ứng dụng được quản lý rõ ràng, đặt JAR cần thiết trong WEB-INF/lib hoặc dùng cơ chế classloader/container đã được thiết kế và kiểm thử cho môi trường đó.

Không dựa vào manifest Class-Path để đưa một thư viện tùy ý từ thư mục ngoài WAR vào webapp. Đường dẫn tương đối, quyền truy cập, cơ chế classloader và cách deploy có thể làm hành vi khác với dự kiến.

### 2.2. Metadata build không phải bí mật

Manifest phù hợp để ghi phiên bản, commit/build identifier hoặc thông tin phát hành không nhạy cảm. Không ghi password, token, private key, JDBC credential hay thông tin bí mật vào manifest. Manifest nằm trong artifact và thường có thể được đọc bởi bất kỳ ai tải được WAR hoặc JAR.

Thông tin build nên nhất quán với hệ thống release. Ví dụ, Implementation-Version có thể là version ứng dụng; một thuộc tính riêng như Build-Commit có thể chứa commit hash. Tránh ghi thông tin môi trường production nhạy cảm vào artifact dùng chung cho nhiều môi trường.

## 3. META-INF/context.xml: Context descriptor của Tomcat

Tomcat có thể đọc Context descriptor được đóng gói trong WAR tại:

~~~text
META-INF/context.xml
~~~

File này là cấu hình đặc thù Tomcat, không phải deployment descriptor chuẩn của Jakarta Servlet. Nó có thể chứa các thiết lập Context như Resource, Environment, ResourceLink, CookieProcessor hoặc các thuộc tính triển khai.

Ví dụ tối giản:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<Context>
    <WatchedResource>WEB-INF/web.xml</WatchedResource>
</Context>
~~~

Host của Tomcat có các thuộc tính triển khai như deployXML để kiểm soát việc xử lý Context descriptor được đóng gói. Chính sách của môi trường có thể tắt việc đọc descriptor từ ứng dụng để tránh WAR tự cung cấp cấu hình container không được quản trị viên phê duyệt.

### 3.1. External Context descriptor và descriptor trong WAR

Tomcat cũng hỗ trợ descriptor bên ngoài trong thư mục cấu hình Host:

~~~text
$CATALINA_BASE/conf/<engine>/<host>/<app>.xml
~~~

Ví dụ:

~~~text
$CATALINA_BASE/conf/Catalina/localhost/orders.xml
~~~

Khi có external descriptor tương ứng, Tomcat ưu tiên cấu hình bên ngoài theo quy tắc deploy của nó. Cách này cho phép giữ WAR giống nhau giữa dev, staging và production, trong khi mỗi môi trường cung cấp DataSource, đường dẫn dữ liệu và thiết lập Context riêng.

Các thuộc tính deployXML và copyXML ảnh hưởng việc Tomcat đọc hoặc sao chép Context descriptor đóng gói. Hành vi chi tiết cần đối chiếu tài liệu đúng phiên bản và cấu hình Host. Không giả định file META-INF/context.xml luôn được sử dụng chỉ vì nó có trong WAR.

### 3.2. Có nên đóng gói thông tin môi trường trong context.xml?

Có thể đóng gói một Context descriptor không chứa bí mật nếu ứng dụng được triển khai trên một môi trường Tomcat đã cho phép cách này. Tuy nhiên, các giá trị như JDBC URL, username, password, đường dẫn file, endpoint nội bộ hoặc cấu hình pool thường khác theo môi trường.

Với production, thường nên quản lý Context descriptor bên ngoài artifact và cấp secret bằng cơ chế phù hợp. Điều này giúp:

- Không phải build lại WAR chỉ để đổi thông tin kết nối.
- Không đưa credential vào kho mã nguồn hoặc artifact.
- Quản lý quyền đọc cấu hình theo tài khoản vận hành.
- Review và audit thay đổi cấu hình môi trường độc lập với release ứng dụng.

## 4. META-INF/web-fragment.xml trong thư viện

Servlet specification cho phép một thư viện web đóng gói metadata trong:

~~~text
META-INF/web-fragment.xml
~~~

File này phải nằm ở gốc META-INF của JAR được đặt trong WEB-INF/lib. Nó cho phép thư viện khai báo các thành phần web như Servlet, Filter, Listener, mapping, context parameter và metadata liên quan.

Ví dụ một JAR có cấu trúc:

~~~text
WEB-INF/lib/audit-web.jar
├── com/example/audit/AuditFilter.class
└── META-INF/
    └── web-fragment.xml
~~~

Nội dung fragment ví dụ:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<web-fragment xmlns="https://jakarta.ee/xml/ns/jakartaee"
              xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
              xsi:schemaLocation="https://jakarta.ee/xml/ns/jakartaee https://jakarta.ee/xml/ns/jakartaee/web-fragment_6_0.xsd"
              version="6.0">
    <name>audit-web</name>
    <filter>
        <filter-name>auditFilter</filter-name>
        <filter-class>com.example.audit.AuditFilter</filter-class>
        <async-supported>true</async-supported>
    </filter>
    <filter-mapping>
        <filter-name>auditFilter</filter-name>
        <url-pattern>/*</url-pattern>
    </filter-mapping>
</web-fragment>
~~~

Fragment cho phép thư viện tự mô tả thành phần cần đăng ký thay vì yêu cầu ứng dụng sao chép mọi khai báo vào web.xml. Đây là cách nhiều framework và thư viện tích hợp với Servlet container.

### 4.1. Thứ tự web fragment

Nếu có nhiều JAR chứa web-fragment.xml, Servlet container phải xây dựng thứ tự hiệu lực theo quy tắc của Servlet specification. Ứng dụng có thể dùng absolute-ordering trong web.xml để xác định fragment được xét và thứ tự của chúng; relative-ordering trong fragment cũng có thể mô tả quan hệ trước/sau.

Thứ tự quan trọng khi nhiều fragment khai báo listener, filter hoặc thành phần có phụ thuộc thứ tự. Không dựa vào thứ tự liệt kê file JAR trong hệ thống build nếu ứng dụng cần thứ tự khởi tạo rõ ràng.

Ví dụ absolute-ordering:

~~~xml
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         version="6.0">
    <absolute-ordering>
        <name>audit-web</name>
        <name>metrics-web</name>
    </absolute-ordering>
</web-app>
~~~

Khi dùng absolute-ordering, các fragment không được liệt kê có thể bị loại khỏi quá trình hợp nhất theo quy tắc của specification. Cần kiểm tra tác động tới thư viện đang dựa vào fragment tự đăng ký.

### 4.2. metadata-complete

Thuộc tính metadata-complete trong web.xml cho phép ứng dụng báo rằng deployment descriptor đã chứa metadata cần thiết và container không cần quét annotation hoặc web fragment theo các quy tắc tương ứng của Servlet specification.

Đây có thể là tối ưu trong ứng dụng đã khai báo đầy đủ thành phần bằng descriptor, nhưng có thể làm mất Filter, Servlet, Listener hoặc initializer mà thư viện mong đợi được phát hiện. Chỉ bật sau khi đã kiểm kê metadata từ tất cả dependency và kiểm thử startup.

## 5. META-INF/services và Java Service Provider Interface

Java Service Provider Interface (SPI) cho phép một thư viện cung cấp implementation cho một interface mà không cần ứng dụng biết class cụ thể. Provider được đăng ký bằng file trong:

~~~text
META-INF/services/<fully-qualified-interface-name>
~~~

Ví dụ một thư viện đăng ký ServletContainerInitializer cho Jakarta Servlet:

~~~text
META-INF/services/jakarta.servlet.ServletContainerInitializer
~~~

Nội dung file là tên class triển khai:

~~~text
com.example.bootstrap.AuditInitializer
~~~

Với nền tảng Servlet cũ sử dụng namespace javax, tên service file tương ứng là:

~~~text
META-INF/services/javax.servlet.ServletContainerInitializer
~~~

Tên interface trong service file phải khớp namespace của runtime. Một JAR chỉ đăng ký jakarta.servlet.ServletContainerInitializer sẽ không được container Servlet cũ tìm như provider của javax.servlet.ServletContainerInitializer.

### 5.1. ServletContainerInitializer

ServletContainerInitializer (SCI) là extension point của Servlet 3.0 trở lên. Container phát hiện SCI qua cơ chế service provider và gọi onStartup trong giai đoạn khởi tạo ứng dụng. SCI có thể nhận tập class phù hợp với @HandlesTypes và đăng ký Servlet, Filter, Listener hoặc cấu hình khác bằng ServletContext API.

Ví dụ khung triển khai:

~~~java
package com.example.bootstrap;

import jakarta.servlet.ServletContainerInitializer;
import jakarta.servlet.ServletContext;
import jakarta.servlet.ServletException;
import java.util.Set;

public class AuditInitializer implements ServletContainerInitializer {
    @Override
    public void onStartup(Set<Class<?>> classes, ServletContext context)
            throws ServletException {
        context.setInitParameter("audit.enabled", "true");
    }
}
~~~

Để container phát hiện class trên, JAR cần chứa service provider file đúng tên và đúng nội dung. Nếu file bị đặt sai thư mục, sai tên interface hoặc sai namespace, SCI sẽ không được phát hiện.

### 5.2. SPI của Java và ServiceLoader

Nhiều thư viện dùng SPI độc lập với Servlet, chẳng hạn JDBC driver, logging provider, JSON provider hoặc implementation cho một interface của framework. Ứng dụng có thể sử dụng ServiceLoader để tìm provider theo classloader:

~~~java
ServiceLoader<MyCodec> codecs = ServiceLoader.load(MyCodec.class);
for (MyCodec codec : codecs) {
    // Chọn provider phù hợp theo chính sách ứng dụng.
}
~~~

Việc provider có được nhìn thấy hay không phụ thuộc classloader dùng để gọi ServiceLoader và vị trí JAR. Nếu thư viện nằm trong WEB-INF/lib, provider thường thuộc phạm vi web application; nếu Tomcat cần provider ở cấp container, thư viện phải nằm trong classloader mà thành phần container sử dụng.

Không sao chép một service file của thư viện vào WAR một cách tùy tiện nếu không hiểu provider được nạp ở classloader nào. Nhiều thư viện có thể cùng cung cấp một interface; thứ tự tìm thấy không nên được dùng làm cơ chế chọn implementation nếu ứng dụng cần lựa chọn xác định.

## 6. META-INF/resources: tài nguyên web trong thư viện JAR

Servlet specification cho phép JAR trong WEB-INF/lib cung cấp tài nguyên web qua:

~~~text
META-INF/resources/
~~~

Ví dụ:

~~~text
WEB-INF/lib/ui-components.jar
└── META-INF/
    └── resources/
        └── ui/
            ├── theme.css
            └── widgets.js
~~~

Tài nguyên có thể được truy cập theo đường dẫn ứng dụng, ví dụ:

~~~text
/orders/ui/theme.css
/orders/ui/widgets.js
~~~

Tomcat kết hợp web resources của ứng dụng với tài nguyên được cung cấp bởi các thư viện theo quy tắc Servlet. Cơ chế này hữu ích cho thư viện giao diện hoặc component tự đóng gói CSS, JavaScript, ảnh và tài nguyên tĩnh.

Nếu nhiều JAR cung cấp cùng một đường dẫn resource, kết quả phụ thuộc quy tắc ưu tiên và cấu hình resource set của container. Tránh để hai thư viện vô tình đóng gói cùng đường dẫn public; đặt namespace riêng cho từng thư viện.

Tài nguyên trong META-INF/resources là nội dung có thể được phục vụ cho client. Không đặt file cấu hình nội bộ, private key, credential hoặc dữ liệu chỉ dành cho server ở đây.

## 7. Tag Library Descriptor và metadata JSP

Các thư viện JSP custom tag có thể đóng gói TLD trong META-INF của JAR. TLD mô tả tag library URI, tag, function và class handler tương ứng.

Ví dụ cấu trúc:

~~~text
WEB-INF/lib/report-tags.jar
├── com/example/tags/ReportTag.class
└── META-INF/
    └── report.tld
~~~

Một ứng dụng JSP có thể tham chiếu tag library bằng URI được khai báo trong TLD:

~~~jsp
<%@ taglib prefix="report" uri="https://example.com/tags/report" %>
<report:summary />
~~~

Container/JSP engine tìm TLD theo quy tắc discovery và cấu hình taglib. Nếu TLD sai XML, URI không khớp hoặc class tag handler không có trong JAR, JSP có thể không biên dịch được.

Tag files được đóng gói trong JAR có thể đặt dưới META-INF/tags. Cần phân biệt TLD mô tả tag library với tag file là phần triển khai tag.

## 8. Metadata của framework và thư viện

Không phải mọi file trong META-INF đều được Tomcat trực tiếp xử lý. Nhiều metadata chỉ được thư viện hoặc framework đọc khi ứng dụng khởi tạo.

| Metadata | Thành phần đọc | Mục đích |
|---|---|---|
| MANIFEST.MF | Java archive/classloading tools và công cụ build | Metadata archive, version, digest và thuộc tính manifest |
| context.xml | Tomcat Host/Context deployment | Cấu hình Context đặc thù Tomcat |
| web-fragment.xml | Servlet container | Khai báo web component từ thư viện |
| services/* | Java ServiceLoader hoặc container extension discovery | Đăng ký provider cho interface |
| resources/* | Servlet web resource handling | Công bố tài nguyên tĩnh từ thư viện |
| *.tld | JSP engine | Mô tả custom tag library |
| persistence.xml | JPA provider | Khai báo persistence unit |
| beans.xml | CDI implementation | Metadata và chế độ bean discovery theo CDI |
| spring.factories hoặc AutoConfiguration.imports | Spring Boot/framework tương ứng | Đăng ký factory hoặc auto-configuration theo phiên bản |

Tomcat là Servlet container; nó không tự triển khai mọi specification ở trên. Ví dụ, persistence.xml chỉ có tác dụng khi ứng dụng có JPA provider và cấu hình tích hợp phù hợp. beans.xml cần CDI implementation; Tomcat thuần không tự trở thành CDI container chỉ vì file tồn tại.

Với Spring Boot, metadata auto-configuration đã thay đổi giữa các thế hệ. Thư viện tương thích Spring Boot mới có thể dùng META-INF/spring/org.springframework.boot.autoconfigure.AutoConfiguration.imports thay cho cơ chế cũ spring.factories cho auto-configuration. Hãy dùng đúng hướng dẫn của phiên bản framework.

## 9. Chữ ký số trong META-INF của JAR

JAR có thể được ký số bằng các tệp trong META-INF, thường gặp:

~~~text
META-INF/
├── MANIFEST.MF
├── APP.SF
├── APP.RSA
└── APP.DSA
~~~

Tên file có thể khác theo alias và thuật toán ký. File .SF chứa digest metadata; file .RSA, .DSA hoặc .EC chứa chữ ký tương ứng. Khi xác minh, công cụ kiểm tra chữ ký và digest của các entry trong archive.

Chữ ký giúp phát hiện archive hoặc entry đã bị thay đổi sau khi ký và xác minh chữ ký bằng certificate/key tương ứng. Chữ ký hợp lệ không tự chứng minh code an toàn; vẫn cần đánh giá nguồn phát hành, certificate chain, fingerprint và chính sách trust.

Nếu giải nén JAR đã ký, chỉnh sửa class/resource rồi đóng gói lại, chữ ký cũ sẽ không còn hợp lệ. Không xóa các file chữ ký để che lỗi xác minh. Nếu cần sửa thư viện, phải build và ký lại theo quy trình phát hành được kiểm soát.

WAR có thể chứa nhiều JAR đã ký bên trong. Chữ ký của từng JAR xác minh archive JAR đó; việc đóng gói JAR vào WAR không tự tạo chữ ký cho toàn bộ WAR. Nếu cần xác minh tính toàn vẹn của WAR, dùng checksum hoặc cơ chế ký artifact của pipeline phát hành.

## 10. Đóng gói dependency đúng vị trí

Tomcat dùng classloader riêng cho từng web application. Các thư viện ứng dụng thường được đặt trong WEB-INF/lib; class ứng dụng nằm trong WEB-INF/classes. Một số thư viện cần được chia sẻ ở cấp container phải đặt trong CATALINA_BASE/lib hoặc CATALINA_HOME/lib theo thiết kế.

Quy tắc thực tế:

- Dependency chỉ dùng bởi một ứng dụng: đặt trong WEB-INF/lib.
- Class ứng dụng: đặt trong WEB-INF/classes hoặc JAR nội bộ trong WEB-INF/lib.
- JDBC driver dùng bởi JNDI DataSource do Tomcat tạo: thường đặt ở classloader cấp container để factory nhìn thấy driver.
- Thư viện dùng chung giữa nhiều ứng dụng: chỉ đặt ở cấp container khi đã kiểm soát version và tương thích; tránh chia sẻ mutable static state giữa các ứng dụng.
- Không đóng gói Servlet API hoặc Tomcat implementation JAR vào WEB-INF/lib nếu container đã cung cấp API đó; việc đóng gói trùng có thể gây xung đột classloader.

Metadata SPI cũng phải ở cùng phạm vi classloader với implementation cần phát hiện. Ví dụ, nếu SCI nằm trong một JAR ở WEB-INF/lib thì service file phải nằm trong META-INF/services của chính JAR đó và dùng namespace Servlet phù hợp.

## 11. Kiểm tra nội dung WAR và JAR

Trước khi triển khai, nên kiểm tra cấu trúc artifact thay vì chỉ nhìn tên file.

### 11.1. Liệt kê nội dung WAR

Với JDK:

~~~bash
jar tf orders.war
~~~

Hoặc:

~~~bash
unzip -l orders.war
~~~

Kiểm tra các đường dẫn quan trọng:

~~~text
META-INF/MANIFEST.MF
META-INF/context.xml
WEB-INF/web.xml
WEB-INF/classes/
WEB-INF/lib/
~~~

Không phải ứng dụng nào cũng cần tất cả các file trên. Ví dụ, ứng dụng dùng annotation có thể không cần web.xml; ứng dụng không dùng Context descriptor đóng gói có thể không có META-INF/context.xml.

### 11.2. Kiểm tra metadata bên trong một JAR

Ví dụ:

~~~bash
jar tf WEB-INF/lib/audit-web.jar
~~~

Tìm các entry:

~~~text
META-INF/MANIFEST.MF
META-INF/web-fragment.xml
META-INF/services/
META-INF/resources/
META-INF/*.tld
~~~

Nếu cần xem manifest:

~~~bash
unzip -p WEB-INF/lib/audit-web.jar META-INF/MANIFEST.MF
~~~

Nếu cần kiểm tra chữ ký JAR:

~~~bash
jarsigner -verify -verbose -certs WEB-INF/lib/signed-library.jar
~~~

Đọc kết quả xác minh cẩn thận, đặc biệt cảnh báo certificate hết hạn, self-signed hoặc signer không thuộc trust policy. Một thông báo archive đã ký không đồng nghĩa certificate đã được tổ chức tin cậy.

### 11.3. Kiểm tra sau khi deploy

Sau khi Tomcat deploy WAR, kiểm tra:

1. Context có trạng thái khởi động thành công hay không.
2. Log có phát hiện web fragment và ServletContainerInitializer mong đợi hay không.
3. Filter, Listener và Servlet được đăng ký đúng không.
4. JNDI resource có được tạo và lookup thành công không.
5. Static resources trong META-INF/resources có được truy cập đúng URL không.
6. JSP/tag library có biên dịch được không.
7. Không có ClassNotFoundException hoặc NoClassDefFoundError do dependency sai vị trí.
8. Không có cảnh báo chữ ký hoặc classloader leak khi undeploy/redeploy.

Nếu metadata bị bỏ qua, kiểm tra đúng đường dẫn archive, tên service provider, namespace Servlet, metadata-complete, absolute-ordering và thuộc tính deployXML của Host.

## 12. Ví dụ cấu trúc artifact hoàn chỉnh

Giả sử ứng dụng Orders dùng một thư viện audit cung cấp Filter, một thư viện giao diện cung cấp CSS và một DataSource do Tomcat quản lý.

~~~text
orders.war
├── META-INF/
│   ├── MANIFEST.MF
│   └── context.xml
└── WEB-INF/
    ├── web.xml
    ├── classes/
    │   └── com/example/orders/
    │       ├── OrderServlet.class
    │       └── OrderRepository.class
    └── lib/
        ├── audit-web.jar
        │   ├── com/example/audit/AuditFilter.class
        │   └── META-INF/
        │       ├── web-fragment.xml
        │       └── services/
        │           └── jakarta.servlet.ServletContainerInitializer
        ├── ui-components.jar
        │   └── META-INF/
        │       └── resources/
        │           └── ui/orders.css
        └── json-library.jar
~~~

Ở ví dụ này:

- Manifest ghi version và build metadata của WAR.
- Context descriptor có thể khai báo resource JNDI nếu Host cho phép; production có thể thay bằng external descriptor.
- web.xml mô tả cấu hình web cấp ứng dụng.
- audit-web.jar đóng gói Filter và SCI qua web fragment/service provider.
- ui-components.jar cung cấp CSS qua META-INF/resources.
- Các thư viện runtime được đặt trong WEB-INF/lib.

JDBC driver có thể không nằm trong WAR nếu DataSource do Tomcat tạo ở cấp container. Khi đó driver phải được đặt ở classloader mà Tomcat JDBC factory có thể nhìn thấy và được quản lý cùng cấu hình server.

## 13. Lỗi thường gặp khi đóng gói META-INF

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Context descriptor không có tác dụng | deployXML bị tắt hoặc external descriptor được ưu tiên | Kiểm tra Host và CATALINA_BASE/conf |
| SCI không chạy | Sai tên file service provider, sai package interface hoặc sai namespace | Kiểm tra META-INF/services trong JAR |
| Filter trong thư viện không xuất hiện | web-fragment.xml đặt sai cấp hoặc bị loại bởi ordering/metadata-complete | Liệt kê JAR, kiểm tra fragment và web.xml |
| Static resource của thư viện trả 404 | Resource không nằm trong META-INF/resources của JAR ở WEB-INF/lib hoặc URL sai | Kiểm tra cấu trúc JAR và resource path |
| JSP không tìm thấy custom tag | TLD sai vị trí, URI không khớp hoặc handler class thiếu | Kiểm tra TLD, taglib URI và classpath |
| ClassNotFoundException | Dependency thiếu hoặc đặt sai classloader scope | Kiểm tra WEB-INF/lib và thư viện cấp container |
| NoSuchMethodError | Hai phiên bản thư viện/API xung đột | Kiểm tra dependency tree và JAR trùng |
| JAR signature invalid | Archive bị chỉnh sửa sau khi ký | Xác minh lại artifact nguồn và ký lại đúng quy trình |
| JPA/CDI metadata không có tác dụng | Chỉ có file metadata nhưng thiếu provider/integration | Kiểm tra framework và implementation tương ứng |
| Ứng dụng chạy khác giữa môi trường | Manifest/Context metadata hoặc dependency khác nhau | So sánh checksum, build metadata và cấu hình deploy |

## 14. Nguyên tắc bảo mật và quản lý release

- Không đưa credential, private key hoặc token vào META-INF hay manifest.
- Không phục vụ file nội bộ qua META-INF/resources.
- Chỉ cho phép Context descriptor đóng gói nếu chính sách deploy của môi trường cho phép.
- Giữ external configuration và secret tách khỏi artifact dùng chung.
- Xác minh checksum và chữ ký của dependency theo quy trình supply-chain của tổ chức.
- Không sửa JAR đã ký rồi tiếp tục tin chữ ký cũ.
- Kiểm tra dependency trùng phiên bản và xung đột namespace javax/jakarta.
- Ghi version/build identifier không nhạy cảm để truy vết artifact.
- Dùng cùng một WAR đã kiểm thử để promote qua môi trường; thay cấu hình ngoài artifact theo từng môi trường.
- Lưu checksum artifact phát hành để có thể xác nhận chính xác WAR đang chạy.

## 15. Ghi nhớ

META-INF là vùng chứa metadata, nhưng ý nghĩa của nó phụ thuộc cấp archive và thành phần đọc metadata:

- **META-INF/MANIFEST.MF ở gốc WAR:** metadata của archive và build.
- **META-INF/context.xml ở gốc WAR:** Context descriptor đặc thù Tomcat, chịu chính sách deploy của Host và có thể bị external descriptor thay thế.
- **META-INF/web-fragment.xml trong JAR ở WEB-INF/lib:** khai báo Servlet component từ thư viện.
- **META-INF/services trong JAR:** đăng ký provider cho Java SPI hoặc ServletContainerInitializer.
- **META-INF/resources trong JAR:** cung cấp tài nguyên web tĩnh.
- **META-INF/*.tld:** mô tả JSP tag library.
- **META-INF/*.SF, *.RSA, *.DSA hoặc *.EC:** metadata phục vụ xác minh chữ ký JAR.
- **Các file như persistence.xml, beans.xml hoặc metadata của framework:** chỉ có tác dụng khi provider/framework tương ứng được tích hợp.

Khi một thành phần không được phát hiện, hãy kiểm tra cấu trúc WAR/JAR, cấp thư mục, tên file, namespace API, classloader và chính sách deploy. Đóng gói đúng metadata giúp ứng dụng có thể triển khai lặp lại, dễ kiểm tra và an toàn hơn qua các môi trường.
