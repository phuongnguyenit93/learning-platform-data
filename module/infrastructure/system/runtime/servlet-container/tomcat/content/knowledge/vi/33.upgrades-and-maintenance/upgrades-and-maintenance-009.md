# Thay phiên bản Tomcat nhúng trong giới hạn tương thích của framework

Tomcat nhúng thường được đưa vào ứng dụng thông qua dependency của framework. Khi nâng phiên bản Tomcat, nhóm phát triển phải giữ đồng thời sự tương thích giữa Java runtime, framework, Servlet API, các thư viện Tomcat và cấu hình đang dùng. Chỉ thay số phiên bản của một JAR có thể làm ứng dụng biên dịch được nhưng lỗi khi khởi động, xử lý request, nâng cấp session hoặc chạy trong môi trường production.

Bài học này hướng dẫn cách xác định phiên bản Tomcat mà framework đang quản lý, xây dựng giới hạn tương thích, chọn bản vá phù hợp, override dependency có kiểm soát, xác minh dependency graph và kiểm thử trước khi phát hành. Các ví dụ tập trung vào ứng dụng Java dùng Spring Boot với embedded Tomcat, đồng thời chỉ ra cách áp dụng nguyên tắc tương tự cho framework khác.

## 1. Mục tiêu và phạm vi

Sau bài học, người học có thể:

- Giải thích quan hệ giữa framework, dependency management và Tomcat nhúng.
- Xác định phiên bản Tomcat thực sự được resolve trong compile, test và runtime classpath.
- Đánh giá tương thích theo Java, Servlet/Jakarta namespace, framework, thư viện tích hợp và cấu hình container.
- Nâng một bản vá Tomcat trong cùng dòng tương thích mà không nâng tùy tiện toàn bộ framework.
- Cấu hình Maven hoặc Gradle để quản lý đồng bộ các module embedded Tomcat.
- Phát hiện xung đột dependency, JAR trùng lặp, API không tương thích và khác biệt giữa test với production.
- Thiết kế kiểm thử, rollout, quan sát và rollback cho lần nâng cấp.

Bài học không quy định một phiên bản Tomcat duy nhất cho mọi ứng dụng. Phiên bản được phép sử dụng phải được xác minh với đúng phiên bản framework, Java runtime, Servlet API và ma trận hỗ trợ của nhà cung cấp tại thời điểm triển khai.

## 2. Tomcat nhúng hoạt động như thế nào trong ứng dụng Java

Ở mô hình triển khai WAR truyền thống, Tomcat là tiến trình container độc lập. Ứng dụng được đóng gói thành WAR và deploy vào một Tomcat đã cài đặt. Ở mô hình nhúng, ứng dụng thường được đóng gói thành executable JAR; framework tạo và quản lý Tomcat bên trong cùng tiến trình JVM với ứng dụng.

Với Spring Boot, luồng khởi động khái quát như sau:

~~~~mermaid
flowchart TD
    A[Java khởi chạy main] --> B[SpringApplication]
    B --> C[Đọc cấu hình và tạo ApplicationContext]
    C --> D[Auto-configuration web server]
    D --> E[TomcatServletWebServerFactory]
    E --> F[Tạo embedded Tomcat]
    F --> G[Connector và Service]
    G --> H[Context và Servlet]
    H --> I[Ứng dụng sẵn sàng nhận request]
~~~~

Các thành phần cần phân biệt:

- **Spring Boot starter:** nhóm dependency giúp đưa các thành phần web cần thiết vào ứng dụng. Starter không phải là phiên bản Tomcat.
- **Spring Boot dependency management/BOM:** quản lý phiên bản của nhiều thư viện, trong đó có các module Tomcat nhúng.
- **tomcat-embed-core:** chứa phần cốt lõi của Tomcat nhúng, gồm các thành phần container và Connector.
- **tomcat-embed-el:** cung cấp Expression Language được sử dụng trong môi trường Servlet/Jakarta.
- **tomcat-embed-websocket:** hỗ trợ WebSocket trong Tomcat nhúng.
- **tomcat-embed-jasper:** có thể được dùng khi ứng dụng cần JSP; đây là dependency bổ sung, không phải ứng dụng nào cũng cần.
- **Framework integration:** framework khởi tạo server, đăng ký Servlet, Filter, Listener, cấu hình Connector và quản lý vòng đời server.

Khi nâng cấp, phải xem Tomcat như một tập hợp module có cùng dòng phát hành. Thay riêng tomcat-embed-core trong khi giữ tomcat-embed-websocket hoặc tomcat-embed-el ở phiên bản khác có thể tạo lỗi linkage hoặc hành vi không nhất quán.

## 3. Xác định ranh giới tương thích trước khi chọn phiên bản

Trước khi sửa build file, hãy ghi nhận phiên bản thực tế của các thành phần:

| Thành phần | Cần xác minh | Tác động |
|---|---|---|
| Java | JDK dùng để biên dịch và JRE/JDK chạy production | Tomcat và framework có yêu cầu Java tối thiểu riêng |
| Framework | Phiên bản Spring Boot/Spring Framework hoặc framework khác | Framework có thể chỉ kiểm thử với một số dòng Tomcat |
| Servlet API | javax.servlet hay jakarta.servlet và mức đặc tả | Namespace và API không tương thích nhị phân giữa các thế hệ lớn |
| Embedded Tomcat | Phiên bản của core, EL, WebSocket và module bổ sung | Quyết định API, sửa lỗi và bản vá bảo mật của container |
| Thư viện tích hợp | Spring Security, WebSocket, JSP, agent, Valve, extension | Có thể phụ thuộc API nội bộ hoặc API đã thay đổi |
| Cấu hình | Connector, Valve, Realm, TLS, session, JNDI, access log | Một cấu hình hợp lệ ở bản cũ có thể đổi hành vi hoặc bị loại bỏ |
| Hạ tầng | Base image, OS, OpenSSL/native library, container limits | Ảnh hưởng TLS, native integration và khả năng khởi động |

Ghi riêng phiên bản khai báo trong build file, phiên bản được dependency manager chọn và phiên bản thực tế được nạp khi chạy. Ba giá trị này có thể khác nhau do BOM, transitive dependency, dependency resolution, fat JAR hoặc classloader.

Một bảng tương thích cần có tối thiểu bốn cột: phiên bản framework hiện tại, phiên bản Tomcat hiện tại, phiên bản Tomcat mục tiêu và bằng chứng cho thấy tổ hợp mục tiêu được hỗ trợ. Bằng chứng có thể là tài liệu compatibility chính thức, BOM của framework, release notes, kiểm thử tích hợp của dự án và kết quả thử nghiệm trên đúng Java runtime.

## 4. Các giới hạn tương thích quan trọng

### 4.1. Java runtime

Mỗi dòng Tomcat có mức Java tối thiểu. Framework cũng có mức Java tối thiểu riêng. Ứng dụng chỉ chạy được khi phiên bản Java triển khai đáp ứng đồng thời các yêu cầu này.

Cần kiểm tra:

- Phiên bản JDK mà CI dùng để biên dịch.
- Giá trị toolchain hoặc source/target/release trong Maven/Gradle.
- Phiên bản JVM trong image production.
- Phiên bản Java được dùng trong môi trường test, staging và production.
- Các agent, native library và thư viện khác có yêu cầu Java riêng.

Một build thành công với JDK mới không chứng minh ứng dụng chạy được trên JRE cũ hơn. Ngược lại, nâng Tomcat có thể yêu cầu tăng Java runtime; việc này phải được đánh giá như một thay đổi nền tảng riêng.

### 4.2. javax.servlet và jakarta.servlet

Đây là ranh giới lớn cần nhận diện trước khi nâng cấp. Tomcat 9 thuộc thế hệ Servlet 4.0 và sử dụng namespace \`javax.servlet\`. Tomcat 10 trở lên sử dụng namespace \`jakarta.servlet\`; các package Servlet được chuyển sang \`jakarta.*\`.

Vì vậy, ứng dụng biên dịch với \`javax.servlet.Filter\` không thể chỉ đổi dependency sang Tomcat 10/11 rồi kỳ vọng chạy như cũ. Các API, annotation, Filter, Listener, thư viện bảo mật và extension có liên quan cần tương thích với namespace Jakarta.

Một số mốc khái quát để định hướng, không thay thế ma trận hỗ trợ của framework:

| Dòng Tomcat | Servlet/Jakarta thế hệ | Java tối thiểu thường gắn với dòng | Rủi ro chính khi chuyển |
|---|---|---|---|
| Tomcat 9.0 | Servlet 4.0, namespace javax | Java 8 | Tổ hợp ứng dụng legacy và thư viện javax |
| Tomcat 10.1 | Jakarta Servlet 6.0 | Java 11 | Ứng dụng và dependency phải dùng jakarta |
| Tomcat 11.0 | Jakarta Servlet 6.1 | Java 17 | Cần framework và thư viện tương thích thế hệ mới |

Luôn đối chiếu trang yêu cầu hệ thống và migration guide của đúng phiên bản Tomcat mục tiêu. Không dùng bảng này để suy ra rằng mọi phiên bản Spring Boot đều hỗ trợ mọi dòng Tomcat.

Nếu ứng dụng đang ở Spring Boot 2 và dùng \`javax.servlet\`, một lần nâng Tomcat major sang Jakarta thường kéo theo một lộ trình nâng framework và dependency rộng hơn. Với Spring Boot 3, ứng dụng chuyển sang Jakarta; vẫn phải kiểm tra phiên bản Spring Boot cụ thể quản lý dòng Tomcat nào. Không được suy luận tương thích chỉ từ chữ số major của framework.

### 4.3. Framework và BOM

Framework có thể phụ thuộc vào các API, hành vi hoặc nội bộ Tomcat. Spring Boot quản lý phiên bản Tomcat nhúng thông qua dependency management. Một phiên bản Tomcat mới có thể tương thích với Servlet API nhưng chưa nằm trong tổ hợp đã được Spring Boot version hiện tại kiểm thử.

Cần đọc:

- Spring Boot system requirements và supported versions.
- Spring Boot dependency versions hoặc BOM của đúng release.
- Release notes của Spring Boot và Spring Framework.
- Tomcat migration guide và changelog giữa phiên bản đang chạy với phiên bản mục tiêu.
- Tài liệu của extension hoặc thư viện truy cập Tomcat trực tiếp.

Nếu framework chưa hỗ trợ phiên bản mục tiêu, việc ép dependency có thể khiến dự án tự chịu trách nhiệm tích hợp và xử lý lỗi. Khi đó, ưu tiên nâng framework lên bản có hỗ trợ chính thức hoặc giữ Tomcat trong phạm vi framework quản lý.

### 4.4. API và module phụ trợ

Kiểm tra các thành phần sau nếu ứng dụng sử dụng chúng:

- JSP/Jasper và tag library.
- Expression Language.
- WebSocket.
- Servlet async và non-blocking I/O.
- Authentication Realm, JAAS hoặc custom authenticator.
- Valve, LifecycleListener, JMX và API quản trị Tomcat.
- JNDI resource factory và DataSource.
- Session persistence, replication và serialization.
- TLS, SNI, ALPN, HTTP/2 và native OpenSSL integration.

Một ứng dụng chỉ dùng Spring MVC cơ bản có thể ít bị ảnh hưởng hơn ứng dụng có custom Valve hoặc tích hợp trực tiếp với class \`org.apache.catalina.*\`. Hãy tìm trong source code và dependency graph để xác định mức độ phụ thuộc thực tế.

## 5. Chọn kiểu nâng cấp phù hợp

Có ba loại thay đổi thường bị gọi chung là “nâng Tomcat”:

| Loại | Ví dụ | Phạm vi kiểm thử |
|---|---|---|
| Nâng patch trong cùng dòng | 10.1.a lên 10.1.b | Security fix, bug fix, regression và cấu hình đang dùng |
| Nâng minor hoặc dòng tương thích tiếp theo | Chuyển sang minor/dòng Tomcat khác trong cùng thế hệ API | Release notes, thay đổi mặc định, API và integration |
| Nâng major hoặc đổi namespace | Tomcat 9 sang 10.1, hoặc 10.1 sang 11 | Framework, Java, Servlet API, thư viện, source và cấu hình |

Ưu tiên bản vá mới nhất còn được hỗ trợ trong dòng mà framework cho phép. Đừng chọn một bản phát hành chỉ vì số phiên bản cao hơn. Kiểm tra trạng thái hỗ trợ, thời hạn bảo trì, CVE đã sửa và yêu cầu của nhà cung cấp framework.

Nếu mục tiêu là khắc phục một CVE, đọc advisory để xác định module bị ảnh hưởng, điều kiện khai thác, bản đã sửa và các workaround. Một bản vá có thể sửa lỗi bảo mật mà không yêu cầu đổi major. Không nên mở rộng phạm vi sang nâng framework hoặc đổi Java nếu không cần thiết, trừ khi ma trận tương thích bắt buộc.

## 6. Xác định phiên bản Tomcat hiện tại từ build và runtime

### 6.1. Đọc dependency khai báo

Tìm starter hoặc dependency container trong pom.xml/build.gradle. Với Spring Boot, thường gặp:

- \`spring-boot-starter-web\` kéo theo \`spring-boot-starter-tomcat\` theo cấu hình mặc định.
- \`spring-boot-starter-tomcat\` kéo theo các module embedded Tomcat.
- Ứng dụng có thể loại trừ starter Tomcat để dùng Jetty/Undertow hoặc một container khác.

Không nhầm version của \`spring-boot-starter-tomcat\` với version của \`tomcat-embed-core\`. Starter thuộc hệ sinh thái Spring Boot; các artifact \`org.apache.tomcat.embed\` có version riêng do BOM quản lý.

### 6.2. Xem dependency tree với Maven

~~~~bash
mvn dependency:tree -Dincludes=org.apache.tomcat.embed,org.apache.tomcat
~~~~

Để xem phiên bản cuối cùng trong effective POM:

~~~~bash
mvn help:effective-pom
~~~~

Có thể xuất dependency tree ra file để lưu làm baseline trước và sau thay đổi:

~~~~bash
mvn dependency:tree -Dverbose -DoutputFile=target/dependency-tree-before.txt
~~~~

Tìm mọi module Tomcat, phiên bản được chọn và đường dẫn dependency đưa module đó vào. Tùy cấu hình, có thể có dependency trực tiếp, dependency bắc cầu, dependency test hoặc dependency bị loại bởi conflict resolution.

### 6.3. Xem dependency graph với Gradle

~~~~bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight \
  --dependency tomcat-embed-core \
  --configuration runtimeClasspath
~~~~

Lặp lại cho \`tomcat-embed-el\`, \`tomcat-embed-websocket\` và module bổ sung đang dùng. Kiểm tra cả \`testRuntimeClasspath\` nếu test có khởi chạy embedded server.

### 6.4. Xác minh phiên bản thực tế khi chạy

Log khởi động của Tomcat thường hiển thị phiên bản server. Có thể kiểm tra thêm manifest hoặc metadata của JAR trong artifact đã đóng gói. Đối với executable JAR, xem nội dung thư mục \`BOOT-INF/lib\`; đối với container image, kiểm tra đúng image digest được triển khai.

Không dựa vào dependency tree của máy phát triển để kết luận artifact production đã dùng phiên bản đó. Build cache, profile, packaging, image cũ hoặc pipeline khác có thể khiến runtime khác với kết quả local.

## 7. Nâng cấp có kiểm soát với Maven và Spring Boot

Khi dùng Spring Boot parent, BOM của Spring Boot quản lý phiên bản Tomcat. Với các bản Spring Boot cho phép override property \`tomcat.version\`, có thể đặt phiên bản mục tiêu trong POM:

~~~~xml
<parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>SPRING_BOOT_VERSION_DA_CHON</version>
    <relativePath/>
</parent>

<properties>
    <!-- Chọn một patch Tomcat cụ thể đã được xác minh tương thích. -->
    <tomcat.version>TOMCAT_VERSION_DA_PHE_DUYET</tomcat.version>
</properties>

<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
</dependencies>
~~~~

Hai giá trị minh họa trong ví dụ phải được thay bằng phiên bản thực tế của dự án; không đưa nguyên chuỗi đó vào build production. Property override chỉ phù hợp khi BOM/parent của đúng phiên bản Spring Boot hỗ trợ property này. Kiểm tra effective POM để xác nhận property thực sự thay đổi các artifact Tomcat được quản lý.

Nếu dự án import \`spring-boot-dependencies\` BOM thay vì kế thừa \`spring-boot-starter-parent\`, cơ chế override property có thể khác vì Maven đánh giá property bên trong POM được import. Trong trường hợp đó, dùng dependency management rõ ràng hoặc cơ chế quản lý phiên bản mà dự án đã chuẩn hóa; xác minh kết quả bằng dependency tree và effective POM.

Không đặt version Tomcat lên \`spring-boot-starter-tomcat\` bằng cách sao chép version của \`tomcat-embed-core\`. Hai artifact thuộc hai hệ version khác nhau. Không nâng version Spring Boot starter chỉ để ép Tomcat lên bản mới nếu chưa đánh giá toàn bộ thay đổi framework.

Nếu phải quản lý trực tiếp các module embedded Tomcat, cần khóa cùng một version cho tất cả module đang sử dụng. Một dependency management block có thể thể hiện rõ điều đó:

~~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.apache.tomcat.embed</groupId>
            <artifactId>tomcat-embed-core</artifactId>
            <version>${tomcat.version}</version>
        </dependency>
        <dependency>
            <groupId>org.apache.tomcat.embed</groupId>
            <artifactId>tomcat-embed-el</artifactId>
            <version>${tomcat.version}</version>
        </dependency>
        <dependency>
            <groupId>org.apache.tomcat.embed</groupId>
            <artifactId>tomcat-embed-websocket</artifactId>
            <version>${tomcat.version}</version>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~~

Chỉ khai báo module mà ứng dụng thực sự cần. Nếu dùng Spring Boot, hãy cân nhắc cách override được hỗ trợ bởi đúng BOM trước khi tự quản lý dependency management. Việc quản lý trực tiếp có thể làm mất tính nhất quán với các dependency liên quan mà framework dự kiến.

## 8. Nâng cấp có kiểm soát với Gradle

Khi dùng Spring Boot Gradle plugin cùng dependency management plugin, dự án có thể override property được BOM sử dụng. Cách khai báo cụ thể phụ thuộc vào phiên bản plugin và cấu trúc build. Ví dụ minh họa:

~~~~groovy
ext['tomcat.version'] = 'TOMCAT_VERSION_DA_PHE_DUYET'

dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
}
~~~~

Hãy xác minh property override có hiệu lực trong dependency report. Nếu dự án dùng native Gradle platform/BOM hoặc không dùng cơ chế property override, có thể khai báo dependency constraints. Ví dụ:

~~~~groovy
def approvedTomcatVersion = providers.gradleProperty('approvedTomcatVersion').get()

dependencies {
    implementation platform(
        "org.springframework.boot:spring-boot-dependencies:${springBootVersion}"
    )

    implementation 'org.springframework.boot:spring-boot-starter-web'

    constraints {
        implementation('org.apache.tomcat.embed:tomcat-embed-core') {
            version {
                strictly(approvedTomcatVersion)
            }
            because('Tomcat version approved by the framework compatibility review')
        }
        implementation('org.apache.tomcat.embed:tomcat-embed-el') {
            version {
                strictly(approvedTomcatVersion)
            }
            because('Keep embedded Tomcat modules aligned')
        }
        implementation('org.apache.tomcat.embed:tomcat-embed-websocket') {
            version {
                strictly(approvedTomcatVersion)
            }
            because('Keep embedded Tomcat modules aligned')
        }
    }
}
~~~~

Đặt \`approvedTomcatVersion\` trong gradle.properties bằng một phiên bản cụ thể đã được phê duyệt. Ví dụ trên giả định dự án đã khai báo \`springBootVersion\` và đang dùng BOM tương ứng. Nếu ứng dụng không dùng WebSocket, không cần thêm module WebSocket chỉ để làm cho danh sách đủ ba dòng.

Constraint \`strictly\` có chủ ý làm build thất bại nếu có yêu cầu phiên bản xung đột. Đó là tín hiệu cần xem xét ma trận tương thích, thay vì để Gradle tự chọn một phiên bản cao hơn ngoài dự kiến.

Sau khi chỉnh build, chạy dependencyInsight cho từng module và lưu kết quả. Nếu dependency graph vẫn chọn phiên bản cũ, tìm plugin, platform, version catalog hoặc constraint khác đang áp dụng.

## 9. Giữ các module Tomcat đồng bộ

Các module embedded Tomcat được phát hành cùng dòng và thường phải cùng patch version. Kiểm tra tối thiểu:

- \`tomcat-embed-core\`
- \`tomcat-embed-el\`
- \`tomcat-embed-websocket\` nếu có WebSocket
- \`tomcat-embed-jasper\` nếu dùng JSP
- Các artifact Tomcat khác mà ứng dụng hoặc thư viện tích hợp trực tiếp

Không trộn module Tomcat từ các dòng major khác nhau. Cũng không giữ một bản \`tomcat-embed-core\` mới với module phụ trợ cũ nếu nhà phát hành không công bố hỗ trợ tổ hợp đó.

Kiểm tra dependency trùng và classpath chứa cả \`javax.servlet-api\` lẫn \`jakarta.servlet-api\`. Có thể một thư viện cũ kéo API javax vào trong khi ứng dụng đã chuyển sang Jakarta. Dependency xuất hiện trong tree chưa chắc được nạp trực tiếp, nhưng là dấu hiệu cần điều tra. Không giải quyết bằng cách loại bỏ tùy tiện một API mà framework hoặc thư viện khác vẫn cần.

## 10. Những cách nâng cấp dễ gây lỗi

Tránh các thao tác sau:

1. Chỉ thay version của \`tomcat-embed-core\` trong khi giữ các module embedded khác ở bản cũ.
2. Ghi đè toàn bộ version trong dependency graph bằng resolution strategy mà không có kiểm soát.
3. Nâng Tomcat major nhưng không chuyển \`javax.*\` sang \`jakarta.*\`.
4. Dùng Tomcat ngoài phạm vi được framework hỗ trợ chỉ vì ứng dụng biên dịch thành công.
5. Thêm JAR Tomcat thủ công vào thư mục lib của executable JAR hoặc image mà không cập nhật build graph.
6. Đóng gói cả embedded Tomcat và một bộ Tomcat khác trong cùng runtime classpath.
7. Chỉ kiểm thử unit test mà không khởi động server thật.
8. Bỏ qua JSP, WebSocket, session serialization, custom Valve hoặc Connector vì endpoint HTTP cơ bản vẫn chạy.
9. Chỉ kiểm tra local, không kiểm tra đúng Java runtime và image production.
10. Tắt TLS verification hoặc hạ security setting để né lỗi tương thích.

Nếu build phải dùng \`force\`, \`resolutionStrategy.force\` hoặc exclusion phức tạp, ghi rõ lý do, phạm vi, module bị tác động và kiểm thử bảo vệ. Cơ chế ép version toàn cục có thể che xung đột mà một dependency mới đưa vào.

## 11. Kiểm tra API và cấu hình Tomcat mà ứng dụng đang dùng

Tìm trong source code và cấu hình các điểm phụ thuộc trực tiếp vào Tomcat:

- Import package \`org.apache.catalina.*\`, \`org.apache.coyote.*\` hoặc \`org.apache.tomcat.*\`.
- Tự tạo Connector, ProtocolHandler, Valve, Realm hoặc LifecycleListener.
- Gọi API quản trị/JMX hoặc đọc thuộc tính nội bộ của Tomcat.
- Dùng customizer của \`TomcatServletWebServerFactory\`.
- Đăng ký Servlet, Filter, Listener và cấu hình multipart.
- Thiết lập cookie processor, session manager, access log hoặc error report valve.
- Cấu hình TLS, HTTP/2, ALPN, compression, proxy address và forwarded headers.
- Dùng JSP/Jasper hoặc WebSocket endpoint.

Ưu tiên API công khai được tài liệu hóa. API nội bộ có thể thay đổi giữa các phiên bản minor/major mà không có cùng cam kết tương thích như API Servlet chuẩn.

Sau khi nâng cấp, kiểm tra startup log để phát hiện warning về thuộc tính cấu hình bị bỏ qua, API deprecated, class không tìm thấy hoặc giá trị không còn hợp lệ. Một cấu hình được parse thành công chưa chắc có hiệu lực như mong đợi; hãy kiểm tra hành vi runtime.

## 12. Kiểm thử tương thích ở nhiều lớp

### 12.1. Kiểm thử build và dependency

- Build sạch bằng JDK mục tiêu.
- Kiểm tra dependency tree không còn module Tomcat ngoài phiên bản đã duyệt.
- Kiểm tra artifact cuối cùng chứa đúng JAR.
- Kiểm tra không có duplicate class hoặc servlet API namespace không mong muốn.
- Chạy static analysis, vulnerability scan và license scan theo quy trình dự án.

### 12.2. Kiểm thử khởi động và vòng đời server

Khởi động ứng dụng từ đúng executable JAR hoặc container image. Xác minh:

- Tomcat khởi tạo thành công và bind đúng cổng.
- Context path, Servlet, Filter và Listener được đăng ký.
- Readiness chỉ chuyển sang thành công sau khi ứng dụng sẵn sàng.
- Graceful shutdown hoàn tất trong giới hạn thời gian.
- Không có exception hoặc warning mới trong log startup/shutdown.

### 12.3. Kiểm thử HTTP và Servlet

Tối thiểu kiểm tra:

- GET/POST, header, cookie, redirect và status code.
- UTF-8, request body, multipart upload và giới hạn kích thước.
- Session, timeout, invalidation và cookie flags.
- Filter order, error page, exception mapping và async request.
- Compression, keep-alive, connection timeout và request timeout.
- Forwarded headers khi đứng sau reverse proxy.

Kiểm tra cả request hợp lệ và request sai định dạng, vượt giới hạn hoặc thiếu xác thực.

### 12.4. Kiểm thử WebSocket, JSP và chức năng đặc thù

Nếu ứng dụng sử dụng WebSocket, kiểm tra handshake, Origin, authentication, close code, idle timeout, reconnect và graceful shutdown. Nếu dùng JSP, kiểm tra compile JSP, EL, tag library và classloader. Nếu có custom Valve/Realm, chạy integration test cho chính các thành phần đó.

Không cần bật một module chỉ để kiểm thử nếu ứng dụng không sử dụng; nhưng phải ghi nhận rõ các module nào nằm ngoài phạm vi.

### 12.5. Kiểm thử tải và ổn định

So sánh bản trước và sau với cùng dữ liệu, cùng cấu hình JVM, cùng tài nguyên và cùng profile tải. Theo dõi throughput, p50/p95/p99 latency, error rate, active connections, busy threads, CPU, heap, GC pause và số file descriptor.

Không kết luận hiệu năng từ một lần chạy ngắn. Chạy đủ lâu để phát hiện memory leak, thread leak, connection leak và thay đổi GC. Đảm bảo tải không làm ảnh hưởng dịch vụ production khác.

## 13. Session và khả năng tương thích khi rolling deployment

Một lần nâng Tomcat có thể tác động tới serialization của session hoặc các object được lưu trong session. Nếu nhiều instance cùng phục vụ traffic trong rolling deployment, request có thể chuyển giữa instance chạy phiên bản cũ và mới.

Kiểm tra:

- Session có lưu object Java tùy biến hay không.
- Các object có \`serialVersionUID\` và schema tương thích không.
- Session persistence hoặc replication có yêu cầu format cụ thể không.
- Cookie tên, domain, path, Secure, HttpOnly và SameSite có thay đổi không.
- Cùng một người dùng có thể được định tuyến giữa hai phiên bản trong thời gian rollout không.

Không giả định session serialized ở một phiên bản sẽ luôn deserialize an toàn ở phiên bản khác. Với thay đổi không tương thích, chọn chiến lược drain, invalidate session, version hóa payload hoặc chấp nhận đăng nhập lại theo chính sách sản phẩm. Thử nghiệm rolling deployment trong staging với session thật đã tạo từ phiên bản cũ.

## 14. TLS, Connector và reverse proxy

Tomcat patch mới có thể thay đổi hoặc sửa lỗi trong xử lý TLS, HTTP/2, ALPN, cipher, certificate parsing hoặc connector. Khi ứng dụng kết thúc TLS tại reverse proxy, vẫn cần kiểm tra cấu hình giao tiếp proxy-to-Tomcat và forwarded headers.

Kiểm thử các tình huống:

- HTTPS trực tiếp tới embedded Tomcat nếu kiến trúc cho phép.
- TLS termination tại ingress/reverse proxy.
- Host header, SNI và certificate chain.
- HTTP/2 ở hop nào được bật.
- Keep-alive, connection reuse và timeout giữa các hop.
- Client IP và scheme sau khi xử lý forwarded headers.
- WebSocket upgrade qua proxy.
- Certificate rotation và reload nếu ứng dụng hỗ trợ.

Không suy luận TLS upstream đúng từ việc trình duyệt truy cập được endpoint public. Mỗi hop có thể dùng giao thức, hostname, truststore và chứng chỉ khác nhau.

## 15. Quan sát runtime sau khi nâng cấp

Thiết lập baseline trước khi rollout và theo dõi cùng bộ chỉ số sau rollout:

| Nhóm | Chỉ số | Dấu hiệu bất thường |
|---|---|---|
| JVM | Heap, non-heap, GC pause, thread count | Memory tăng liên tục, pause kéo dài, thread tăng bất thường |
| Tomcat | Busy threads, current/max connections, request processing time | Thread hoặc connection chạm giới hạn, latency tăng |
| HTTP | Request rate, 4xx/5xx, p95/p99, response size | Tăng 5xx, thay đổi latency hoặc response bất thường |
| Network | Reset, timeout, TLS handshake error, socket state | Kết nối bị reset hoặc timeout tăng |
| Ứng dụng | Exception, queue depth, dependency latency | Lỗi mới hoặc dependency chậm hơn |
| Deploy | Startup duration, readiness, restart count | Khởi động lâu, probe fail, restart |

Dùng request ID/trace ID để điều tra request lỗi. Phân biệt lỗi do Tomcat với lỗi do ứng dụng hoặc dependency; không quy mọi thay đổi latency cho container mới chỉ vì nó được nâng cùng thời điểm.

Nếu có thể, thêm nhãn phiên bản Tomcat vào startup log và metric resource metadata để so sánh instance cũ/mới. Tránh đưa version vào label có cardinality cao hoặc làm lộ thông tin nhạy cảm không cần thiết.

## 16. Đóng gói và xác minh artifact production

Nâng cấp dependency trong source chưa đủ. Pipeline phải tạo artifact mới và triển khai đúng artifact đó.

Với executable JAR, kiểm tra các thư viện trong \`BOOT-INF/lib\`. Với container image, xác định image digest, base image, Java runtime và JAR đã copy vào image. Không dùng tag mutable làm bằng chứng duy nhất rằng production đã chạy đúng phiên bản.

Các kiểm tra nên bao gồm:

- Artifact có checksum và build metadata.
- SBOM phản ánh các module Tomcat mới.
- Vulnerability scan chạy trên artifact hoặc image cuối cùng.
- Không còn JAR Tomcat cũ do layer cache hoặc bước copy thủ công.
- Image được build lại từ nguồn và dependency đã khóa.
- Môi trường staging dùng cùng image digest sẽ triển khai production.
- Có bằng chứng runtime log xác nhận phiên bản server thực tế.

Nếu pipeline có dependency cache, hãy đảm bảo cache không khiến kết quả resolve khác với lockfile/BOM đã duyệt. Gradle dependency locking và Maven reproducible build có thể giúp tăng khả năng tái lập.

## 17. Quy trình rollout an toàn

Một quy trình nâng cấp có thể chia thành các bước:

~~~~mermaid
flowchart TD
    A[Chụp baseline dependency và runtime] --> B[Đối chiếu ma trận tương thích]
    B --> C[Chọn patch Tomcat được hỗ trợ]
    C --> D[Override dependency có kiểm soát]
    D --> E[Build và kiểm tra dependency graph]
    E --> F[Unit + integration + security test]
    F --> G[Staging và kiểm thử tải]
    G --> H[Canary hoặc rollout từng phần]
    H --> I{Metrics và health đạt?}
    I -->|Có| J[Hoàn tất rollout]
    I -->|Không| K[Rollback artifact]
    K --> L[Điều tra và ghi nhận]
~~~~

Trước rollout:

1. Lưu dependency tree, image digest, JVM flags và metrics baseline.
2. Xác nhận có artifact cũ để rollback.
3. Xác nhận database schema và dữ liệu session không bị thay đổi ngoài dự kiến.
4. Xác định ngưỡng dừng rollout và người chịu trách nhiệm.
5. Kiểm tra readiness, graceful shutdown và thời gian drain.

Trong rollout:

- Triển khai canary hoặc một nhóm nhỏ instance.
- So sánh error rate, latency, CPU, heap, GC, connection và restart với baseline.
- Kiểm tra request đi qua các endpoint trọng yếu.
- Mở rộng traffic theo từng bước khi các chỉ số ổn định.
- Dừng rollout khi xuất hiện lỗi mới có tương quan với phiên bản.

Sau rollout:

- Kiểm tra tất cả instance đang chạy đúng image/artifact.
- Xác minh log startup và metrics.
- Theo dõi đủ lâu để phát hiện vấn đề chỉ xuất hiện dưới tải hoặc theo chu kỳ.
- Cập nhật SBOM, tài liệu vận hành và hồ sơ phiên bản.

## 18. Rollback và giới hạn của rollback

Rollback thường là triển khai lại artifact/image đã biết là tốt. Không nên chỉ đổi dependency version trên máy production bằng cách copy JAR thủ công; cách đó khiến trạng thái không tái lập và khó kiểm toán.

Trước khi rollback, xác minh:

- Artifact cũ còn được lưu và có thể triển khai.
- Cấu hình cũ vẫn được quản lý.
- Database schema không có thay đổi không tương thích.
- Session được tạo bởi phiên bản mới có thể được phiên bản cũ đọc, hoặc có kế hoạch xử lý session.
- Traffic và connection drain theo quy trình.

Nếu chỉ thay Tomcat embedded patch mà không đổi schema hoặc dữ liệu ứng dụng, rollback thường đơn giản hơn. Tuy nhiên, session serialization, cache entry, message payload hoặc thay đổi protocol vẫn có thể tạo ranh giới tương thích. Rollback container không tự động đảo ngược các side effect của ứng dụng.

Sau rollback, giữ log, trace, dependency tree và artifact gây lỗi để phân tích. Không xóa bằng chứng hoặc lặp lại rollout cho tới khi có giả thuyết nguyên nhân và bài kiểm thử tái hiện phù hợp.

## 19. Chẩn đoán lỗi thường gặp sau nâng cấp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| \`NoClassDefFoundError: javax/servlet/...\` | Ứng dụng hoặc thư viện vẫn dùng javax trong khi runtime đã chuyển Jakarta | Dependency tree, import source, framework version và namespace của thư viện |
| \`NoClassDefFoundError: jakarta/servlet/...\` | Runtime hoặc dependency không cung cấp Jakarta Servlet API cần thiết | Xác minh dòng Tomcat và dependency Servlet API |
| \`NoSuchMethodError\` | Module Tomcat hoặc thư viện tích hợp bị lệch phiên bản; API đã thay đổi | Kiểm tra JAR thực tế, dependencyInsight, stack trace và module gọi |
| \`ClassNotFoundException\` | Thiếu module, classloader hoặc cấu hình packaging thay đổi | Kiểm tra executable JAR, module JSP/WebSocket và classloader |
| Lỗi khởi động Connector | Thuộc tính cấu hình không hợp lệ, port đã dùng hoặc API thay đổi | Startup log, server customizer, Connector và port binding |
| TLS handshake failure | Thay đổi TLS, SNI, truststore, cipher hoặc certificate | Log handshake và kiểm tra từng hop bằng công cụ TLS |
| WebSocket handshake thất bại | Module thiếu, proxy upgrade sai hoặc API endpoint không tương thích | Dependency graph, handshake response, Origin và proxy config |
| JSP không compile | Jasper, EL hoặc tag library không đồng bộ | Kiểm tra module JSP và compile JSP trên đúng runtime |
| Session mất sau rollout | Serialization, cookie hoặc session manager không tương thích | Kiểm tra session object, persistence, cookie và routing |
| Latency/5xx tăng | Thay đổi connector, thread, timeout, GC hoặc dependency | So sánh metrics, trace, thread dump và log trước/sau |

Khi gặp lỗi linkage, đừng thêm JAR ngẫu nhiên vào classpath. Tìm class được nạp từ JAR nào, version nào và dependency nào đưa nó vào. Một lỗi \`NoSuchMethodError\` thường cho biết compile-time và runtime đang dùng hai định nghĩa class khác nhau hoặc thư viện gọi API không có trong phiên bản đang chạy.

## 20. Ví dụ điều tra một lần nâng cấp thất bại

Giả sử ứng dụng Spring Boot chạy ổn với Tomcat nhúng do BOM quản lý. Nhóm muốn nâng Tomcat để nhận bản vá bảo mật. Sau khi override, ứng dụng khởi động nhưng endpoint WebSocket trả lỗi handshake.

Cách điều tra:

1. Lưu log khởi động, dependency tree và phiên bản Tomcat thực tế.
2. Xác minh \`tomcat-embed-core\`, \`tomcat-embed-websocket\` và các module liên quan có cùng patch version.
3. Kiểm tra WebSocket API mà ứng dụng dùng thuộc namespace javax hay jakarta.
4. Xác minh proxy có chuyển tiếp header Upgrade/Connection và không thay đổi route.
5. Chạy test handshake trực tiếp tới embedded Tomcat để tách lỗi proxy khỏi lỗi container.
6. Kiểm tra release notes của Tomcat và framework đối với thay đổi liên quan.
7. Nếu framework chưa hỗ trợ tổ hợp này hoặc lỗi nằm trong module tích hợp, rollback artifact và chọn bản vá nằm trong ma trận được hỗ trợ.
8. Tạo integration test tái hiện handshake để bảo vệ lần nâng tiếp theo.

Điểm quan trọng là không kết luận “Tomcat mới bị lỗi” chỉ từ triệu chứng. Dependency lệch, namespace không tương thích hoặc proxy config có thể tạo cùng biểu hiện.

## 21. Bài thực hành trong staging

### Bài 1: Lập baseline

1. Chọn một ứng dụng Spring Boot dùng embedded Tomcat.
2. Ghi phiên bản Java, Spring Boot, Tomcat core/EL/WebSocket.
3. Xuất dependency tree và ghi image digest.
4. Khởi động ứng dụng, lưu startup log và metrics cơ bản.
5. Chạy một bộ request đại diện và lưu latency/error rate.

Kết quả cần có là bảng baseline đủ để so sánh sau nâng cấp.

### Bài 2: Nâng patch trong cùng dòng được hỗ trợ

1. Đọc BOM, tài liệu hỗ trợ framework và Tomcat changelog.
2. Chọn patch cụ thể đã được xác minh tương thích.
3. Override version qua cơ chế dependency management của dự án.
4. Build và xác minh tất cả module embedded Tomcat cùng phiên bản.
5. Chạy test HTTP, session, TLS và các tính năng thực tế của ứng dụng.
6. Đóng gói image mới và xác minh runtime log.

Không nâng major hoặc đổi namespace trong bài này; mục tiêu là thực hành một thay đổi có phạm vi nhỏ.

### Bài 3: Kiểm tra rollback

1. Triển khai artifact mới trên staging.
2. Tạo một số session và thực hiện request có trạng thái.
3. Triển khai lại artifact cũ theo quy trình rollback.
4. Kiểm tra session, cookie, health và kết nối.
5. Ghi lại giới hạn tương thích nếu session hoặc dữ liệu không thể dùng chéo hai phiên bản.

### Bài 4: Tái hiện xung đột dependency

1. Trong branch thử nghiệm, tạo constraint không đồng bộ một module Tomcat.
2. Chạy dependencyInsight/dependency:tree.
3. Quan sát build có phát hiện conflict hay không.
4. Khôi phục cấu hình đồng bộ và xác nhận runtime classpath.
5. Không đưa cấu hình lỗi vào artifact phát hành.

## 22. Checklist trước khi phát hành

- [ ] Đã ghi lại Java, framework, Servlet API và Tomcat hiện tại.
- [ ] Đã xác minh phiên bản mục tiêu nằm trong giới hạn tương thích của framework.
- [ ] Đã đọc release notes, migration guide và advisory bảo mật liên quan.
- [ ] Đã đánh giá namespace javax/jakarta.
- [ ] Đã kiểm tra custom Valve, Realm, Connector, JSP, WebSocket và API Tomcat trực tiếp.
- [ ] Đã override qua dependency management hoặc constraint có kiểm soát.
- [ ] Tất cả module embedded Tomcat cần dùng đều cùng phiên bản.
- [ ] Dependency graph không còn JAR cũ hoặc xung đột không giải thích được.
- [ ] Build, integration, security và load test đạt yêu cầu.
- [ ] Đã kiểm thử session và rolling deployment.
- [ ] Artifact/image production đã được quét và có SBOM.
- [ ] Có canary, ngưỡng dừng rollout và artifact rollback.
- [ ] Runtime log xác nhận phiên bản Tomcat thực tế sau triển khai.

## 23. Nguyên tắc ra quyết định

Khi framework đã quản lý phiên bản Tomcat, hãy xem phiên bản đó là một phần của tổ hợp framework đã được kiểm thử. Chỉ override khi có lý do rõ ràng như bản vá bảo mật, bug fix cần thiết hoặc yêu cầu vận hành, và phải có bằng chứng tương thích. Nếu bản mục tiêu vượt khỏi phạm vi hỗ trợ, hãy đánh giá nâng framework hoặc chọn một bản vá khác nằm trong ma trận được hỗ trợ.

Nâng patch trong cùng dòng API thường có phạm vi nhỏ hơn chuyển major hoặc namespace. Dù vậy, vẫn cần xác minh dependency graph, runtime artifact và hành vi thực tế. Một build xanh chỉ xác nhận quá trình biên dịch và đóng gói; nó không chứng minh mọi Connector, session, WebSocket, TLS hoặc extension đều hoạt động như trước.

## 24. Tài liệu tham khảo

- [Apache Tomcat — Which Version?](https://tomcat.apache.org/whichversion.html): yêu cầu Java và đặc tả Servlet/Jakarta của các dòng Tomcat.
- [Apache Tomcat — Migration Guide](https://tomcat.apache.org/migration.html): các thay đổi khi chuyển giữa các phiên bản Tomcat.
- [Apache Tomcat 10.1 — Changelog](https://tomcat.apache.org/tomcat-10.1-doc/changelog.html): bug fix và thay đổi theo từng bản phát hành.
- [Apache Tomcat 11.0 — Changelog](https://tomcat.apache.org/tomcat-11.0-doc/changelog.html): thay đổi theo dòng Tomcat 11.
- [Spring Boot — System Requirements](https://docs.spring.io/spring-boot/system-requirements.html): Java và yêu cầu tương thích của Spring Boot.
- [Spring Boot — Dependency Versions](https://docs.spring.io/spring-boot/appendix/dependency-versions/coordinates.html): các dependency được Spring Boot quản lý.
- [Spring Boot — Build Systems](https://docs.spring.io/spring-boot/gradle-plugin/managing-dependencies.html): quản lý dependency với Gradle plugin và BOM.
- [Spring Boot — Maven Plugin](https://docs.spring.io/spring-boot/maven-plugin/): tích hợp build và đóng gói ứng dụng.
- [Jakarta Servlet Specification](https://jakarta.ee/specifications/servlet/): đặc tả Servlet thuộc hệ Jakarta.
- [Apache Tomcat — Embedded](https://tomcat.apache.org/tomcat-10.1-doc/embedding.html): sử dụng Tomcat trong ứng dụng Java.


