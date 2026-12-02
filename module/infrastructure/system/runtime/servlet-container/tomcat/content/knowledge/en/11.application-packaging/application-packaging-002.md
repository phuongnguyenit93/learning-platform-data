# WEB-INF/classes và WEB-INF/lib

## 1. Mục tiêu bài học

Trong Apache Tomcat, hai thư mục WEB-INF/classes và WEB-INF/lib tạo nên phần classpath riêng của một ứng dụng web được đóng gói thành WAR. Hiểu đúng hai vị trí này giúp triển khai ứng dụng Java có thể lặp lại, tránh thiếu thư viện, giảm xung đột phiên bản và xử lý các sự cố classloading ở production.

Sau bài học, người học có thể:

- Mô tả cấu trúc WAR và phân biệt tài nguyên công khai với tài nguyên nằm dưới WEB-INF.
- Chỉ ra class đã biên dịch, resource trên classpath và JAR dependency cần được đặt ở đâu.
- Giải thích Webapp ClassLoader và ranh giới thư viện của từng ứng dụng trên cùng Tomcat.
- Phân biệt thứ tự tìm lớp trong WEB-INF/classes, WEB-INF/lib và classloader cấp container; nhận biết những ngoại lệ quan trọng.
- Đóng gói WAR bằng Maven và đối chiếu dependency scope với nội dung WAR.
- Đọc resource từ classpath, từ ServletContext và từ tài nguyên công khai bằng đúng API.
- Nhận diện trường hợp JDBC driver hoặc thư viện dùng chung cần được Tomcat nhìn thấy ở cấp container.
- Chẩn đoán ClassNotFoundException, NoClassDefFoundError, NoSuchMethodError và xung đột classloader.
- Kiểm tra nội dung WAR, quyền truy cập HTTP và tính tái lập của artifact trước khi phát hành.

## 2. Vị trí của hai thư mục trong WAR

WAR là một kho lưu trữ dựa trên định dạng ZIP, chứa các thành phần cần thiết để triển khai web application. Với Tomcat standalone, một WAR có thể được đặt dưới appBase của Host, chẳng hạn thư mục webapps trong CATALINA_BASE. Khi triển khai, Tomcat tạo một Context và nạp class, resource, thư viện của ứng dụng từ WAR hoặc thư mục đã giải nén.

Ví dụ WAR tên catalog.war:

~~~text
catalog.war
├── index.html
├── assets/
│   ├── css/app.css
│   └── js/app.js
├── META-INF/
│   └── MANIFEST.MF
└── WEB-INF/
    ├── web.xml
    ├── classes/
    │   ├── com/example/catalog/
    │   │   ├── CatalogServlet.class
    │   │   └── CatalogService.class
    │   ├── config/application.properties
    │   └── messages_vi.properties
    ├── lib/
    │   ├── commons-lang3-3.17.0.jar
    │   └── catalog-common-1.0.0.jar
    └── views/
        └── catalog.jsp
~~~

| Vị trí | Nội dung thường thấy | Cách sử dụng |
|---|---|---|
| Root của WAR | HTML, CSS, JavaScript, ảnh, file công khai | Có thể phục vụ qua HTTP nếu được mapping và chính sách truy cập cho phép |
| WEB-INF/web.xml | Deployment descriptor | Servlet container đọc khi triển khai |
| WEB-INF/classes | Class chưa gói JAR và các resource đi kèm | Webapp ClassLoader tìm class và resource |
| WEB-INF/lib | Các file JAR của dependency ứng dụng | Webapp ClassLoader nạp class và resource bên trong JAR |
| WEB-INF/views | JSP, template hoặc file nội bộ | Code ứng dụng truy cập nội bộ, ví dụ RequestDispatcher.forward |

WEB-INF là thư mục đặc biệt theo Servlet Specification: client không được truy cập trực tiếp các file nằm trong đó bằng một URL như /catalog/WEB-INF/classes/config/application.properties. Tuy nhiên, code bên trong ứng dụng vẫn có thể đọc tài nguyên qua classloader hoặc ServletContext.

Sự bảo vệ của WEB-INF chỉ áp dụng cho cơ chế phục vụ tài nguyên trực tiếp của container. Một Servlet tự đọc rồi trả lại nội dung file vẫn có thể làm rò rỉ dữ liệu nếu không kiểm tra quyền truy cập. Không coi WEB-INF là nơi lưu secret production an toàn tuyệt đối.

## 3. WEB-INF/classes: class và resource chưa đóng gói thành JAR

WEB-INF/classes là gốc classpath của ứng dụng dành cho các file class và resource rời. Đường dẫn bên dưới phản ánh tên package Java:

~~~text
Tên class: com.example.catalog.CatalogServlet
Đường dẫn: WEB-INF/classes/com/example/catalog/CatalogServlet.class
~~~

Không đặt class vào WEB-INF/classes/com.example.catalog/CatalogServlet.class, vì dấu chấm trong package được ánh xạ thành các thư mục phân cấp. Ngoài class của Servlet, thư mục này có thể chứa:

- Lớp nghiệp vụ, DTO, repository, utility và listener của ứng dụng.
- Resource bundle, file properties, XML mapping hoặc template mà code đọc qua classpath.
- Thư mục META-INF/services cho Java Service Provider Interface.
- Metadata mà thư viện trên classpath cần truy cập.

Ví dụ:

~~~text
WEB-INF/classes/
├── com/example/catalog/CatalogServlet.class
├── com/example/catalog/CatalogService.class
├── config/app.properties
├── templates/mail-confirmation.txt
└── META-INF/services/com.example.catalog.spi.PriceRule
~~~

Với cấu trúc này, tên classpath resource của file app.properties là config/app.properties; tên classpath resource không gồm tiền tố WEB-INF/classes. Code không cần biết WAR có được Tomcat giải nén thành một thư mục vật lý hay không.

Không đặt mã nguồn .java, file test hoặc file build tạm trong WEB-INF/classes của artifact phát hành. Cần đưa class đã biên dịch và những resource thực sự cần ở runtime.

### 3.1. Đọc resource bằng ClassLoader

Ví dụ dưới đây đọc properties đã đóng gói tại WEB-INF/classes/config/app.properties. Mã dùng Reader để xử lý UTF-8 có dấu tiếng Việt:

~~~java
package com.example.catalog;

import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.Properties;

public final class CatalogSettings {
    private CatalogSettings() {
    }

    public static Properties load() throws IOException {
        Properties settings = new Properties();

        try (InputStream input = CatalogSettings.class
                .getClassLoader()
                .getResourceAsStream("config/app.properties")) {
            if (input == null) {
                throw new IOException("Missing config/app.properties");
            }
            settings.load(new InputStreamReader(
                    input, StandardCharsets.UTF_8));
        }

        return settings;
    }
}
~~~

Các quy tắc tên resource dễ nhầm:

| API | Đường dẫn ví dụ | Quy tắc |
|---|---|---|
| ClassLoader.getResourceAsStream | config/app.properties | Tên tương đối với classpath root; thường không bắt đầu bằng / |
| CatalogSettings.class.getResourceAsStream | /config/app.properties | Dấu / đầu chỉ vị trí tuyệt đối từ classpath root |
| CatalogSettings.class.getResourceAsStream | settings.properties | Không có / thì tìm tương đối với package của CatalogSettings |
| ServletContext.getResourceAsStream | /WEB-INF/classes/config/app.properties | Virtual path từ document root của web application, phải bắt đầu bằng / |

Nếu dùng Properties.load(InputStream), cú pháp properties truyền thống giải mã ký tự theo ISO-8859-1. Với file UTF-8 chứa tiếng Việt, hãy truyền Reader như ví dụ trên.

### 3.2. Không phụ thuộc vào đường dẫn vật lý

Không nên lập đường dẫn kiểu:

~~~java
String path = "webapps/catalog/WEB-INF/classes/config/app.properties";
~~~

Ứng dụng có thể chạy với context path khác, CATALINA_BASE khác, WAR chưa giải nén, hoặc môi trường container chỉ có filesystem tạm. Hãy dùng classpath resource API khi đọc dữ liệu được đóng gói trong classpath.

Một resource nằm dưới WEB-INF/classes thuộc phạm vi của bản build; thay đổi nội dung nó trên đĩa sau khi deploy không phải cách quản lý cấu hình production bền vững. Cấu hình thay đổi theo môi trường và secret nên được cấp từ bên ngoài artifact bằng cơ chế quản lý cấu hình phù hợp.

## 4. WEB-INF/lib: thư viện JAR của ứng dụng

WEB-INF/lib chứa JAR dependency cần thiết để một ứng dụng chạy, ví dụ thư viện JSON, logging API/binding phù hợp, validation, công cụ xử lý chuỗi hoặc module nghiệp vụ dùng chung trong dự án.

~~~text
WEB-INF/lib/
├── commons-lang3-3.17.0.jar
├── catalog-domain-1.0.0.jar
└── catalog-client-1.0.0.jar
~~~

Mỗi file JAR có cấu trúc riêng:

~~~text
catalog-domain-1.0.0.jar
├── META-INF/
│   ├── MANIFEST.MF
│   └── services/
│       └── com.example.catalog.spi.PriceRule
├── com/example/catalog/domain/Product.class
├── com/example/catalog/domain/Price.class
└── config/catalog-defaults.properties
~~~

Tomcat tạo classpath của web application từ các class ở WEB-INF/classes và các JAR trực tiếp trong WEB-INF/lib. Không cần thêm từng JAR ứng dụng vào CLASSPATH của hệ điều hành hoặc biến môi trường khởi động Tomcat.

Một JAR chứa thêm JAR lồng bên trong, ví dụ WEB-INF/lib/outer.jar có lib/inner.jar, không làm inner.jar tự xuất hiện trên classpath của WAR thông thường. Các cơ chế loader đặc biệt dành cho executable JAR của framework là một mô hình đóng gói khác; không mặc định chúng áp dụng cho WAR chạy trên Tomcat standalone.

### 4.1. Mỗi ứng dụng có phạm vi dependency riêng

Giả sử cùng một instance Tomcat triển khai hai ứng dụng:

~~~text
webapps/
├── catalog.war
│   └── WEB-INF/lib/json-library-vA.jar
└── admin.war
    └── WEB-INF/lib/json-library-vB.jar
~~~

Với cấu hình classloader mặc định, mỗi ứng dụng có Webapp ClassLoader riêng; class và resource riêng của catalog không tự trở thành classpath của admin. Điều này cho phép hai ứng dụng sử dụng các phiên bản thư viện khác nhau trong nhiều trường hợp.

Việc cô lập không tuyệt đối nếu cả hai phụ thuộc vào một JAR được cài ở classloader cấp Tomcat hoặc nếu đối tượng của hai classloader được truyền qua một API dùng chung. Khi cập nhật thư viện, cần xác định thư viện đó thực sự được nạp bởi classloader nào.

### 4.2. Resource công khai trong JAR

JAR nằm trong WEB-INF/lib có thể chứa thư mục đặc biệt META-INF/resources. Tài nguyên dưới đường dẫn đó có thể được Servlet container cung cấp như tài nguyên web của ứng dụng:

~~~text
WEB-INF/lib/ui-kit.jar
└── META-INF/resources/ui-kit/theme.css
~~~

Ví dụ, ứng dụng chạy tại /catalog có thể cung cấp file này qua:

~~~text
https://example.com/catalog/ui-kit/theme.css
~~~

Đây là ngoại lệ có chủ đích cho tài nguyên public của thư viện; không có nghĩa client được tải cả file JAR từ URL /catalog/WEB-INF/lib/ui-kit.jar. Khi đóng gói UI library, hãy kiểm tra những gì được đặt dưới META-INF/resources vì chúng có thể trở thành nội dung HTTP công khai.

## 5. Webapp ClassLoader và thứ tự tìm class

Tomcat dùng nhiều classloader để phân tách JVM, container và các web application. Sơ đồ khái quát trong cấu hình mặc định:

~~~mermaid
flowchart TD
    BOOT[Bootstrap / Java platform]
    SYS[System ClassLoader]
    COMMON[Tomcat Common ClassLoader]
    APP1[Webapp ClassLoader: catalog]
    APP2[Webapp ClassLoader: admin]
    C1[WEB-INF/classes + WEB-INF/lib của catalog]
    C2[WEB-INF/classes + WEB-INF/lib của admin]
    BOOT --> SYS --> COMMON
    COMMON --> APP1
    COMMON --> APP2
    APP1 --> C1
    APP2 --> C2
~~~

Các classloader Server và Shared có thể được cấu hình thêm qua catalina.properties, nhưng thường không được tạo riêng trong cấu hình mặc định. Tomcat có Common ClassLoader dùng các JAR trong CATALINA_BASE/lib và CATALINA_HOME/lib.

### 5.1. Local-first là quy tắc phổ biến của Webapp ClassLoader

Không giống cơ chế delegation Java parent-first thông thường, Webapp ClassLoader mặc định của Tomcat tìm class ứng dụng ở vùng riêng của nó trước khi nhờ parent loader. Với những class thông thường, thứ tự khái quát là:

1. Các class nền tảng Java mà ứng dụng không được ghi đè.
2. WEB-INF/classes của ứng dụng.
3. Các JAR dưới WEB-INF/lib của ứng dụng.
4. System classpath.
5. Common classloader của Tomcat.

Có ngoại lệ quan trọng: các API Jakarta EE do Tomcat triển khai, chẳng hạn Servlet, JSP, EL và WebSocket, được ưu tiên nạp từ phía container. Không dùng JAR trong WEB-INF/lib để cố ghi đè các API do Tomcat cung cấp.

Nếu một class bình thường tồn tại trong WEB-INF/classes và cũng tồn tại trong một JAR ở WEB-INF/lib, class ở WEB-INF/classes thường được ưu tiên trong mô hình tải mặc định. Dù vậy, đây là tình trạng đóng gói lỗi: không dựa vào sự ưu tiên này để duy trì hai bản khác nhau của cùng một class.

### 5.2. Thứ tự giữa các JAR không phải hợp đồng phiên bản

Tomcat có thể tìm WEB-INF/classes trước các JAR trong WEB-INF/lib, nhưng không bảo đảm thứ tự giữa các JAR là một thứ tự mà ứng dụng nên dựa vào. Nếu hai JAR cùng có com.example.PriceCalculator hoặc cùng một tên resource, việc chọn bản nào có thể khác sau rebuild/redeploy.

Giữ dependency tree nhất quán, loại trừ dependency trùng và chỉ giữ một bản của mỗi lớp/thư viện trong WAR. Đừng dùng tên file a-library.jar hoặc z-library.jar để cố điều khiển thứ tự classloading.

### 5.3. Khi nào dùng delegate=true?

Tomcat cho phép cấu hình Loader với delegate=true để thử nạp class từ parent trước vùng classpath của web application:

~~~xml
<Context>
    <Loader delegate="true" />
</Context>
~~~

Giá trị mặc định của delegate là false. Không bật delegate=true chỉ để chữa nhanh NoSuchMethodError; cách này có thể làm tất cả các ứng dụng lấy class từ Common ClassLoader trước, khiến phiên bản thư viện đã đóng gói trong WAR bị bỏ qua.

Ưu tiên giải quyết dependency trùng tại build hoặc bỏ JAR không phù hợp khỏi classloader cấp Tomcat. Chỉ thay đổi Loader delegation khi đã hiểu rõ tất cả ứng dụng chia sẻ runtime và có kiểm thử tương thích.

## 6. Ranh giới giữa thư viện ứng dụng và thư viện container

Một dependency có thể được đặt tại WEB-INF/lib hoặc ở lib của Tomcat, tùy ai cần sử dụng nó:

| Nơi đặt JAR | Phạm vi thông thường | Khi nào phù hợp |
|---|---|---|
| WEB-INF/lib | Riêng một web application | Hầu hết dependency nghiệp vụ, framework, tiện ích của ứng dụng |
| WEB-INF/classes | Riêng một web application | Class đã biên dịch và resource chưa gói JAR |
| CATALINA_BASE/lib | Cấp instance Tomcat, có thể thấy từ container và nhiều ứng dụng | Thành phần container cần dùng chung, ví dụ JDBC driver cho JNDI resource factory |
| CATALINA_HOME/lib | Cấp bộ cài Tomcat | Thư viện cốt lõi hoặc chung đi theo bộ cài; tùy chính sách quản lý instance |
| shared.loader tùy chỉnh | Chia sẻ giữa các web application theo cấu hình | Trường hợp chia sẻ có chủ đích và đã đánh giá rủi ro nâng cấp |

Không đặt mọi dependency của ứng dụng vào CATALINA_HOME/lib để giảm kích thước WAR. Cách làm đó dễ gây xung đột giữa các ứng dụng, làm việc nâng cấp phải phối hợp nhiều nhóm và gây khó rollback.

### 6.1. Servlet API là dependency do container cung cấp

Khi viết Servlet cho Tomcat 10.1, code dùng namespace jakarta.servlet.*. Tomcat 10.1 đã cung cấp Servlet 6.0 API và implementation tại runtime, vì vậy trong Maven nên khai báo jakarta.servlet-api với scope provided.

Tomcat 9 sử dụng namespace javax.servlet.*; Tomcat 10.0/10.1/11 sử dụng namespace jakarta.servlet.* với các mức API tương ứng. Đổi phiên bản Tomcat chính có thể đòi hỏi biên dịch lại hoặc chuyển namespace trong ứng dụng và dependency.

Không đóng gói thêm servlet-api.jar hoặc jakarta.servlet-api.jar của một phiên bản khác vào WEB-INF/lib với mục đích thay thế API của container. Việc đó không làm Tomcat nâng phiên bản Servlet Specification và có thể gây lỗi linkage.

### 6.2. Trường hợp đặc biệt: JDBC driver dùng qua JNDI

Nếu ứng dụng tự tạo DataSource và connection pool trong Webapp ClassLoader, JDBC driver có thể là dependency trong WEB-INF/lib; ứng dụng phải quản lý việc đăng ký, đóng pool và dọn tài nguyên khi undeploy.

Nếu Tomcat tạo JNDI DataSource thông qua resource factory của container, JDBC driver thường cần được đặt ở CATALINA_BASE/lib hoặc vùng classloader mà Tomcat internal classes nhìn thấy. Chỉ đặt driver trong WEB-INF/lib có thể khiến factory của Tomcat không nạp được driver đó.

Đây là ví dụ cho việc chọn vị trí dựa trên chủ sở hữu tài nguyên. Hãy xác định pool do ứng dụng tạo hay do Tomcat tạo, rồi đặt driver theo mô hình classloader tương ứng. Tránh để hai phiên bản JDBC driver ở cả Common ClassLoader lẫn WEB-INF/lib nếu không có lý do kiểm soát rõ ràng.

## 7. Tổ chức dự án Maven và ánh xạ vào WAR

Với dự án Maven đóng gói WAR, cấu trúc source thường là:

~~~text
catalog-app/
├── pom.xml
└── src/main/
    ├── java/
    │   └── com/example/catalog/CatalogServlet.java
    ├── resources/
    │   ├── config/app.properties
    │   └── messages_vi.properties
    └── webapp/
        ├── index.html
        ├── assets/css/app.css
        └── WEB-INF/web.xml
~~~

Sau khi Maven compile và package:

| Nguồn trong project | Vị trí trong WAR |
|---|---|
| src/main/java/**/*.java | Class đã biên dịch trong WEB-INF/classes theo package |
| src/main/resources/** | File resource được copy vào WEB-INF/classes |
| Dependency compile/runtime được WAR plugin đóng gói | JAR trong WEB-INF/lib |
| src/main/webapp/** | Root của WAR, trong đó có WEB-INF/web.xml |
| Dependency provided hoặc test | Không đóng gói vào WEB-INF/lib theo cấu hình Maven WAR chuẩn |

Ví dụ pom.xml tối thiểu cho Tomcat 10.1 và Java 17:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.example</groupId>
    <artifactId>catalog</artifactId>
    <version>1.0.0</version>
    <packaging>war</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>jakarta.servlet</groupId>
            <artifactId>jakarta.servlet-api</artifactId>
            <version>6.0.0</version>
            <scope>provided</scope>
        </dependency>
        <dependency>
            <groupId>org.apache.commons</groupId>
            <artifactId>commons-lang3</artifactId>
            <version>3.17.0</version>
        </dependency>
    </dependencies>

    <build>
        <finalName>catalog</finalName>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-war-plugin</artifactId>
                <version>3.4.0</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

Các số phiên bản trong ví dụ dùng để minh họa cách đóng gói; trước khi triển khai production cần chọn bản vá Java, plugin và dependency đang được hỗ trợ, đồng thời kiểm tra thông báo bảo mật liên quan.

Khi chạy:

~~~sh
mvn clean package
~~~

Maven tạo WAR ở target/catalog.war. WAR dự kiến có Servlet class và các resource trong WEB-INF/classes, JAR commons-lang3 trong WEB-INF/lib, còn jakarta.servlet-api không được đóng gói nhờ scope provided.

### 7.1. Dependency scopes và hệ quả triển khai

| Maven scope | Mục đích | Trong WEB-INF/lib theo WAR plugin chuẩn |
|---|---|---|
| compile (mặc định) | Có mặt khi compile và runtime | Có, nếu là JAR dependency được resolve |
| runtime | Chỉ cần ở runtime | Có |
| provided | Biên dịch với API hoặc thư viện do môi trường cung cấp | Không |
| test | Chỉ dùng cho unit/integration test | Không |

Sai scope là nguyên nhân phổ biến của ClassNotFoundException. Ví dụ, đánh dấu một JSON library là provided dù Tomcat không cung cấp nó sẽ làm WAR thiếu JAR và ứng dụng có thể khởi động lỗi.

Ở chiều ngược lại, để Servlet API ở compile có thể làm API JAR xuất hiện trong WEB-INF/lib. Nên khai báo provided cho thư viện do Tomcat thực sự cung cấp, nhưng không dùng provided cho mọi JAR mà máy phát triển tình cờ có.

### 7.2. Gradle WAR plugin

Với Gradle, plugin war cũng đóng gói class/resource và runtime dependencies vào cấu trúc tương đương. Ví dụ rút gọn:

~~~groovy
plugins {
    id 'java'
    id 'war'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    providedCompile 'jakarta.servlet:jakarta.servlet-api:6.0.0'
    implementation 'org.apache.commons:commons-lang3:3.17.0'
}
~~~

Dependency khai báo ở providedCompile được sử dụng để biên dịch nhưng không đi vào WAR như một JAR runtime. Hãy kiểm tra file WAR thực tế thay vì suy luận hoàn toàn từ file build, vì các plugin khác có thể điều chỉnh dependency configuration.

## 8. Ba đường truy cập resource: classpath, web resource và filesystem

Một ứng dụng Tomcat có thể đọc tài nguyên theo nhiều cơ chế. Chọn API theo bản chất tài nguyên giúp ứng dụng chạy được khi WAR còn nguyên gói, khi triển khai dạng exploded và khi thay đổi context path.

| Nhu cầu | API phù hợp | Ví dụ |
|---|---|---|
| Đọc resource từ WEB-INF/classes hoặc JAR | ClassLoader.getResourceAsStream | config/app.properties |
| Đọc resource tương đối với class/package | Class.getResourceAsStream | /templates/welcome.txt |
| Đọc file theo virtual path trong web application | ServletContext.getResourceAsStream | /WEB-INF/templates/email.html |
| Liệt kê resource theo web path | ServletContext.getResourcePaths | /assets/ |
| Đọc file cấu hình bên ngoài WAR | Files.newInputStream trên Path cấu hình | /etc/catalog/app.properties |

### 8.1. Classpath resource không phải URL public

Ví dụ file dưới WEB-INF/classes/config/app.properties được đọc qua:

~~~java
InputStream input = getClass()
        .getClassLoader()
        .getResourceAsStream("config/app.properties");
~~~

Điều đó không tạo URL HTTP /catalog/config/app.properties. Classpath resource và public resource là hai namespace khác nhau. Một tài nguyên chỉ có thể công khai qua URL nếu nó được đặt ở vùng web resource được phép phục vụ, hoặc ứng dụng chủ động tạo endpoint cung cấp nội dung đó.

### 8.2. Cùng tên resource nằm trong nhiều JAR

Một số thư viện dùng Java ServiceLoader, file META-INF/services, resource bundle hoặc cấu hình XML. Nếu hai JAR cùng chứa META-INF/services/com.example.Plugin, ServiceLoader có thể đọc nhiều resource provider; nếu code chỉ gọi getResource() thay vì getResources(), nó có thể thấy một bản.

Không gộp JAR kiểu fat JAR bằng công cụ tạo ZIP tùy tiện khi có nhiều resource trùng tên. Quá trình merge có thể làm mất file META-INF/services hoặc ghi đè cấu hình của thư viện. Với WAR truyền thống, ưu tiên giữ mỗi dependency thành JAR riêng trong WEB-INF/lib và kiểm tra dữ liệu SPI khi build.

### 8.3. Tại sao getRealPath có thể gây lỗi?

ServletContext.getRealPath("/WEB-INF/classes/config/app.properties") cố lấy đường dẫn filesystem cho tài nguyên. Kết quả có thể null nếu container không có cách biểu diễn tài nguyên thành một file bình thường, chẳng hạn WAR không được giải nén.

Nếu chỉ cần nội dung, dùng getResourceAsStream thay vì giả định WAR nằm trên đĩa ở một đường dẫn cố định. Nếu cần viết file, lưu ở vùng dữ liệu bên ngoài WAR có quyền ghi được quản lý rõ ràng, không ghi vào WEB-INF/classes.

## 9. Tự động khám phá thành phần trong WEB-INF/lib

Ngoài việc nạp class khi ứng dụng gọi trực tiếp, Tomcat có thể quét JAR trong WEB-INF/lib trong giai đoạn khởi động để tìm metadata web application.

Một số loại metadata cần chú ý:

- Annotation như WebServlet, WebFilter và WebListener theo Servlet Specification.
- META-INF/web-fragment.xml trong JAR, dùng đóng góp cấu hình web application.
- META-INF/services/jakarta.servlet.ServletContainerInitializer cho cơ chế ServletContainerInitializer.
- META-INF/*.tld hoặc TLD trong thư viện JSP/JSTL để cung cấp tag library.
- META-INF/resources để cung cấp static resource của thư viện dưới web resource root.

Ví dụ JAR:

~~~text
WEB-INF/lib/catalog-ui.jar
├── META-INF/web-fragment.xml
├── META-INF/services/jakarta.servlet.ServletContainerInitializer
├── META-INF/resources/catalog-ui/theme.css
└── com/example/catalog/ui/UiInitializer.class
~~~

Không phải mọi JAR đều có các metadata này. Tuy nhiên, một thay đổi ở danh sách JAR cần quét có thể làm mất Servlet mapping, Listener hoặc tag library mặc dù class vẫn tồn tại trên classpath.

### 9.1. JarScanner, JarScanFilter và tối ưu startup

Tomcat dùng JarScanner cùng JarScanFilter để xác định JAR cần kiểm tra cho các loại metadata. File catalina.properties có các thuộc tính lọc như:

~~~properties
tomcat.util.scan.StandardJarScanFilter.jarsToSkip=...
tomcat.util.scan.StandardJarScanFilter.jarsToScan=...
~~~

Đây là các giá trị minh họa, không phải cấu hình hoàn chỉnh để chép vào production. Danh sách mặc định phụ thuộc bản Tomcat; việc ghi đè có thể thay cả danh sách thay vì nối thêm.

Nếu muốn giảm thời gian khởi động, hãy đo thời gian scan và xem cụ thể JAR nào chứa metadata cần thiết trước khi điều chỉnh. Không bỏ qua mọi JAR của một framework chỉ vì chúng có kích thước lớn. Một thay đổi có thể làm ServletContainerInitializer hoặc web fragment không được áp dụng mà không gây lỗi thiếu class rõ ràng.

### 9.2. web.xml và khai báo annotation

WEB-INF/web.xml có thể chứa descriptor của ứng dụng, còn JAR trong WEB-INF/lib có thể đóng góp web-fragment.xml. Việc merge descriptor, metadata-complete và thứ tự fragment được Servlet Specification quy định.

Khi một Servlet hoặc Filter không đăng ký như mong đợi dù JAR đã nằm đúng thư mục, kiểm tra:

1. Namespace package Jakarta hoặc Javax của lớp và metadata.
2. Web fragment có nằm đúng META-INF/web-fragment.xml không.
3. Cấu hình metadata-complete và absolute-ordering của web.xml.
4. Quy tắc JarScanFilter và log quá trình scan.
5. Phiên bản Servlet Specification mà Tomcat đang triển khai.

## 10. Dependency và phiên bản phải được kiểm soát tại build

Một WAR nên là sản phẩm của quá trình build có thể tái lập. Nếu mỗi server tự copy các JAR khác nhau vào WEB-INF/lib, cùng một bản ứng dụng có thể chạy khác nhau giữa staging và production.

Ví dụ dependency trùng:

~~~text
WEB-INF/lib/
├── jackson-core-2.16.x.jar
├── jackson-databind-2.17.x.jar
├── jackson-annotations-2.15.x.jar
└── jackson-core-2.18.x.jar
~~~

Đây là cấu trúc minh họa lỗi: các module có thể không tương thích giữa các phiên bản, và hai JAR jackson-core chứa nhiều class trùng nhau. Trong thực tế, phiên bản nên được quản lý tập trung qua Maven dependencyManagement, BOM hoặc Gradle version catalog/platform, kèm dependency lock theo chính sách của dự án.

Không chọn một JAR dựa vào tên nằm trước hoặc sau trong danh sách thư mục. Hãy sửa dependency tree, loại trừ bản không mong muốn, rồi build lại WAR.

### 10.1. Phân biệt những lỗi classloading thường gặp

| Lỗi | Ý nghĩa thường gặp | Cần điều tra |
|---|---|---|
| ClassNotFoundException | Loader được yêu cầu tìm class theo tên nhưng không tìm thấy | JAR có được đóng gói, package name, scope, classloader |
| NoClassDefFoundError | JVM không thể định nghĩa hoặc nạp class đã được tham chiếu; có thể do thiếu dependency hoặc initialization từng lỗi | Cause chain, static initializer, JAR transitive |
| NoSuchMethodError | Code được compile với một phiên bản API nhưng runtime nạp class khác không có method tương ứng | Phiên bản JAR, binary compatibility, class thực được load |
| NoSuchFieldError | Class runtime không có field mà bytecode yêu cầu | JAR runtime/compile khác phiên bản |
| ClassCastException | Đối tượng không tương thích với kiểu ép, có thể do các classloader khác nhau định nghĩa cùng tên class | Code source, classloader identity và API chung |
| ServiceConfigurationError | ServiceLoader đọc provider sai hoặc không nạp/khởi tạo được provider | META-INF/services, constructor, module/provider classpath |
| UnsupportedClassVersionError | Bytecode biên dịch cho Java mới hơn JVM chạy | Java compile target và Java runtime của Tomcat |

Một NoClassDefFoundError không nhất thiết đồng nghĩa file class đã bị xóa. Nếu static initializer của class đã thất bại trong lần nạp đầu, lần sử dụng sau cũng có thể gây lỗi liên quan. Cần đọc root cause và toàn bộ stack trace.

### 10.2. Hai class cùng tên không chắc là cùng một kiểu

Trong JVM, danh tính class phụ thuộc vào tên đầy đủ và classloader đã định nghĩa nó. Nếu catalog và admin cùng có class com.example.shared.Token nhưng nạp bằng hai Webapp ClassLoader khác nhau, hai class đó không có cùng danh tính kiểu.

Truyền đối tượng giữa ranh giới classloader qua một thư viện chung, JMX, static cache cấp container hoặc reflection có thể gây ClassCastException dù tên class in ra giống hệt. Một cách thiết kế an toàn hơn là truyền DTO/giao diện do cùng một loader sở hữu hoặc dùng cơ chế giao tiếp qua API được định nghĩa rõ.

Không chuyển JAR lên Common ClassLoader một cách tùy tiện chỉ để tránh lỗi ép kiểu; làm như vậy có thể tạo xung đột phiên bản cho nhiều ứng dụng.

### 10.3. Dependency cung cấp API của Tomcat

Không đóng gói nhầm các API hoặc implementation đã thuộc trách nhiệm của Tomcat như Jakarta Servlet và JSP, hay thư viện nội bộ của Catalina, vào WEB-INF/lib. Các API đã chuyển namespace từ javax sang jakarta khi bước sang Tomcat 10; một JAR cũ dùng javax.servlet có thể không chạy được trên Tomcat 10.1 chỉ bằng cách đổi tên file.

Tomcat là servlet container, không tự cung cấp đầy đủ mọi API và implementation của Jakarta EE. Nếu ứng dụng cần các công nghệ khác như JPA, Jakarta REST hoặc validation mà Tomcat chưa cung cấp theo mô hình triển khai của bạn, phải quản lý các dependency tương ứng một cách tường minh.

## 11. Classloader và vòng đời reload/redeploy

Khi một web application reload hoặc redeploy, Tomcat có thể tạo Webapp ClassLoader mới để nạp code và resource của phiên bản được triển khai. Nhưng một classloader cũ có thể bị giữ trong bộ nhớ nếu có tham chiếu còn sống tới class hoặc object do nó tạo.

Các nguồn giữ tham chiếu thường gặp:

- Thread tự tạo bởi ứng dụng nhưng không dừng khi Context stop.
- ThreadLocal còn giữ object của ứng dụng trên worker thread được tái sử dụng.
- JDBC driver, Timer, scheduler hoặc executor không deregister/shutdown.
- Static singleton hoặc cache trong thư viện được nạp ở cấp Common ClassLoader đang giữ object của ứng dụng.
- MBean, listener hoặc callback được đăng ký nhưng không hủy đăng ký.

Hệ quả là classloader cũ và một phần heap của ứng dụng có thể không được garbage collector giải phóng, dẫn đến tăng bộ nhớ theo số lần redeploy.

### 11.1. reloadable không phải cách phát hành production

Tomcat có Context attribute reloadable. Khi bật, Tomcat theo dõi thay đổi trong WEB-INF/classes và WEB-INF/lib và reload ứng dụng khi phát hiện thay đổi.

~~~xml
<Context reloadable="false" />
~~~

Giá trị mặc định là false. Bật reloadable có chi phí kiểm tra file và có thể gây gián đoạn không mong muốn trong production. Với vận hành thực tế, hãy build WAR mới, triển khai theo pipeline và dùng cơ chế restart/redeploy có kiểm soát.

Không sửa trực tiếp class hoặc JAR trong thư mục exploded WAR rồi giả định mọi thread sẽ dùng code mới ngay lập tức. Những class đã nạp có thể tiếp tục tồn tại cho đến khi context được reload hoặc thay thế.

### 11.2. Dọn tài nguyên thuộc ứng dụng

Ứng dụng cần đóng tài nguyên do mình tạo trong lifecycle callback, chẳng hạn ServletContextListener.contextDestroyed. Với ExecutorService, nên shutdown đúng quy trình; với JDBC pool, đóng connection pool; với MBean hay callback, bỏ đăng ký.

Tomcat có cơ chế cảnh báo và cố gắng xử lý một số kiểu memory leak, nhưng không nên xem đó là phương án thay thế cleanup rõ ràng trong ứng dụng.

## 12. Kiểm tra WAR trước khi triển khai

Sau khi build, dùng JDK jar tool để xem nội dung:

~~~sh
jar tf target/catalog.war
~~~

Tìm các nhóm đường dẫn chính:

~~~text
WEB-INF/web.xml
WEB-INF/classes/com/example/catalog/CatalogServlet.class
WEB-INF/classes/config/app.properties
WEB-INF/lib/commons-lang3-3.17.0.jar
~~~

Trên Linux, có thể lọc danh sách:

~~~sh
jar tf target/catalog.war | grep '^WEB-INF/classes/'
jar tf target/catalog.war | grep '^WEB-INF/lib/'
~~~

Trên PowerShell:

~~~powershell
jar tf .\target\catalog.war |
    Select-String '^WEB-INF/(classes|lib)/'
~~~

Các lệnh này chỉ liệt kê nội dung archive, không cần giải nén hoặc sửa dữ liệu đã build.

### 12.1. Kiểm tra dependency tree

Với Maven:

~~~sh
mvn dependency:tree
~~~

Kiểm tra nhóm dependency trực tiếp và transitive; tập trung vào phiên bản bị kéo vào từ nhiều nhánh và scope provided đặt nhầm.

Với Gradle:

~~~sh
./gradlew dependencies --configuration runtimeClasspath
~~~

Trên Windows có thể dùng gradlew.bat. Đây là lệnh minh họa cho dự án sử dụng Gradle, không phải một bước bắt buộc của Tomcat.

### 12.2. Xác định class thực tế được nạp từ đâu

Khi đang chẩn đoán xung đột JAR trong môi trường kiểm thử, có thể kiểm tra nguồn của một class:

~~~java
import java.net.URL;
import java.security.CodeSource;
import org.apache.commons.lang3.StringUtils;

CodeSource source = StringUtils.class
        .getProtectionDomain()
        .getCodeSource();

URL location = source == null ? null : source.getLocation();
System.out.println("StringUtils loaded from: " + location);
~~~

Đường dẫn trả về giúp xác định class đang được nạp từ WEB-INF/lib hay từ vị trí dùng chung của Tomcat. Không đưa nguyên đường dẫn cài đặt, cấu hình nội bộ hoặc thông tin hệ thống nhạy cảm vào response HTTP công khai.

Khi cần điều tra sâu hơn, có thể dùng các công cụ phân tích classloading của JVM đúng phiên bản. Không bật log mọi lần nạp class trên production lâu dài vì lượng log và overhead có thể rất lớn.

### 12.3. Kiểm tra quyền truy cập HTTP

Với ứng dụng được triển khai tại /catalog, thực hiện smoke test:

~~~sh
curl -I http://localhost:8080/catalog/
curl -i http://localhost:8080/catalog/WEB-INF/web.xml
curl -i http://localhost:8080/catalog/WEB-INF/classes/config/app.properties
curl -i http://localhost:8080/catalog/WEB-INF/lib/commons-lang3-3.17.0.jar
~~~

Các request vào WEB-INF phải không được nhận nội dung file nội bộ; Tomcat thường trả 404. Đối với trang gốc /catalog/, kết quả phụ thuộc ứng dụng đã khai báo welcome file hoặc Servlet mapping phù hợp chưa.

Không xem một response 404 duy nhất là bằng chứng ứng dụng đã triển khai thành công. Hãy kiểm tra log deploy và thêm một endpoint nghiệp vụ hoặc health endpoint phù hợp để xác nhận class và dependency thực sự hoạt động.

## 13. Hai tình huống điển hình

### 13.1. Thiếu dependency khi chuyển từ máy lập trình sang Tomcat production

Một developer viết Servlet dùng commons-lang3. Trong IDE, dependency được khai báo ở project và code chạy được. Nhưng khi deploy, Tomcat báo:

~~~text
java.lang.NoClassDefFoundError:
    org/apache/commons/lang3/StringUtils
~~~

Quy trình điều tra:

1. Kiểm tra trong WAR có WEB-INF/lib/commons-lang3-*.jar không.
2. Xem Maven hoặc Gradle dependency scope; liệu dependency có bị đánh dấu provided không.
3. Xác minh artifact được deploy chính là WAR mới build.
4. Kiểm tra có nhiều context hoặc version song song đang chạy khiến request vào bản cũ không.
5. Build lại artifact với scope runtime/compile phù hợp và triển khai lại theo quy trình.

Không cần copy JAR vào CATALINA_HOME/lib nếu dependency chỉ phục vụ một web application. Sửa cấu hình build giúp WAR có thể tái lập và rollback độc lập.

### 13.2. Xung đột JAR sau khi thêm thư viện dùng chung

Hai ứng dụng dùng các phiên bản khác nhau của một thư viện JSON. Ban đầu mỗi WAR đóng gói JAR riêng và chạy bình thường. Một lần vận hành, một bản JSON library được copy vào CATALINA_BASE/lib để chia sẻ; sau đó một ứng dụng phát sinh NoSuchMethodError.

Cách phân tích:

1. Xác định class bị lỗi và chữ ký method trong stack trace.
2. Xác định nơi class đã được nạp bằng CodeSource hoặc công cụ JVM.
3. Kiểm tra JAR trùng tên/class ở WEB-INF/lib và CATALINA_BASE/lib.
4. Kiểm tra delegate setting và các API có thể bị parent loader ưu tiên.
5. Loại bỏ sự phụ thuộc toàn cục không cần thiết hoặc chuẩn hóa phiên bản nếu bắt buộc dùng chung.

Đây là ví dụ cho thấy lỗi classloading có thể xuất phát từ việc đặt đúng file JAR ở sai phạm vi, dù WAR vẫn được đóng gói hợp lệ.

## 14. Bảo mật và vệ sinh dependency

Các class/JAR trong WEB-INF không được phục vụ trực tiếp qua HTTP, nhưng một JAR dễ bị khai thác vẫn có thể ảnh hưởng ứng dụng khi class của nó được thực thi. Vì vậy cần quản lý an toàn ở cả build và runtime:

- Kiểm kê dependency trực tiếp và transitive, bao gồm bản vá và bản quyền phân phối.
- Ghim hoặc quản lý version có kiểm soát; không tải JAR tùy ý từ nguồn không được xác minh.
- Loại JAR trùng class và loại dependency không dùng.
- Kiểm tra META-INF/resources trong JAR để tránh vô tình công khai file frontend hoặc metadata không cần thiết.
- Không đưa file .env, private key, token, database password vào WEB-INF/classes hoặc WEB-INF/lib của artifact phát hành.
- Đảm bảo service account Tomcat chỉ có quyền filesystem cần thiết để đọc WAR và tài nguyên.
- Tránh thay JAR ngay trong thư mục ứng dụng đang chạy; xây dựng artifact mới và deploy theo quy trình có kiểm chứng.
- Giữ checksum và metadata build để truy ngược artifact từ production về nguồn.

Việc package tài nguyên vào WEB-INF giúp giảm nguy cơ truy cập trực tiếp, nhưng không thay thế kiểm tra authorization tại API hoặc quản lý secret tập trung.

## 15. Checklist trước và sau khi phát hành

Trước khi deploy:

1. Đã khai báo packaging là war và xác nhận Java/Servlet API tương thích Tomcat đích.
2. Class ứng dụng xuất hiện dưới WEB-INF/classes với đúng cấu trúc package.
3. Resource cần đọc qua classpath xuất hiện đúng path và encoding.
4. Mọi dependency runtime cần thiết đã nằm trong WEB-INF/lib hoặc có vị trí container-level được thiết kế rõ.
5. Servlet API/JSP API của Tomcat được khai báo provided, không đóng gói sai bản vào WAR.
6. Không có nhiều phiên bản JAR cùng định nghĩa class trùng nhau.
7. Đã kiểm tra các JAR chứa web-fragment, SCI, TLD hoặc META-INF/resources theo nhu cầu thực tế.
8. Không có secret hoặc dữ liệu cá nhân không nên phát hành trong WAR.
9. Đã kiểm tra file WAR bằng jar tf và kiểm tra dependency tree.
10. Có checksum, version và cách rollback artifact đã được xây dựng.

Sau khi deploy:

1. Xác minh Context khởi động thành công và không có lỗi classloading trong log.
2. Gọi thử endpoint cần thư viện nằm trong WEB-INF/lib.
3. Gọi thử endpoint cần class và properties nằm trong WEB-INF/classes.
4. Kiểm tra URL trực tiếp vào WEB-INF không trả nội dung file.
5. Kiểm tra JNDI DataSource, resource factory và JDBC driver nếu ứng dụng sử dụng.
6. Theo dõi classloader/memory khi reload hoặc redeploy để phát hiện thread, pool hoặc static cache còn giữ tham chiếu.

## 16. Kết luận

WEB-INF/classes là classpath root cho các class đã biên dịch và resource rời của một ứng dụng; WEB-INF/lib là nơi chứa các JAR dependency riêng của ứng dụng. Tomcat đưa hai vị trí này vào Webapp ClassLoader, nhờ đó WAR có thể tự mang phần lớn dependency và nhiều ứng dụng trên cùng Tomcat có mức cô lập classpath.

Với cấu hình mặc định, Tomcat thường tìm class ứng dụng trong WEB-INF/classes rồi đến WEB-INF/lib trước khi tìm những class thường ở cấp container; những API Java/Jakarta mà container quản lý có ngoại lệ delegation riêng. Thư viện dùng chung hoặc JDBC driver phục vụ JNDI resource factory có thể cần nằm ở cấp Tomcat, nhưng đây phải là lựa chọn kiến trúc có chủ đích.

Việc đóng gói ổn định bắt đầu từ build: đặt đúng Maven/Gradle scope, chọn version tương thích, kiểm tra nội dung WAR, không phụ thuộc vào thứ tự JAR và dọn tài nguyên khi Context dừng. Những nguyên tắc này giúp giảm lỗi runtime và làm cho triển khai WAR, nâng cấp và rollback có thể dự đoán.

## 17. Tài liệu tham khảo chính thức

- Apache Tomcat 10.1 - Web Application Deployment: https://tomcat.apache.org/tomcat-10.1-doc/appdev/deployment.html
- Apache Tomcat 10.1 - Class Loader How-To: https://tomcat.apache.org/tomcat-10.1-doc/class-loader-howto.html
- Apache Tomcat 10.1 - The Loader Component: https://tomcat.apache.org/tomcat-10.1-doc/config/loader.html
- Apache Tomcat 10.1 - The Context Container: https://tomcat.apache.org/tomcat-10.1-doc/config/context.html
- Apache Tomcat 10.1 - The Resources Component: https://tomcat.apache.org/tomcat-10.1-doc/config/resources.html
- Apache Tomcat 10.1 - JNDI DataSource How-To: https://tomcat.apache.org/tomcat-10.1-doc/jndi-datasource-examples-howto.html
- Apache Tomcat 10.1 - JNDI Resources How-To: https://tomcat.apache.org/tomcat-10.1-doc/jndi-resources-howto.html
- Apache Tomcat 10.1 - Manager App How-To: https://tomcat.apache.org/tomcat-10.1-doc/manager-howto.html
- Jakarta Servlet 6.0 specification: https://jakarta.ee/specifications/servlet/6.0/
