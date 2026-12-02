# Lập ma trận Tomcat, Java và Jakarta Servlet cần hỗ trợ

## 1. Vì sao cần một ma trận tương thích?

Trong module **RUNTIME_SERVLET_CONTAINER_TOMCAT**, chúng ta học cách vận hành Apache Tomcat như servlet container cho ứng dụng web Java, từ connector, vòng đời servlet, classloader và triển khai WAR đến session, JNDI, TLS, logging, giám sát, hiệu năng và xử lý sự cố production. Khi nâng cấp hoặc bảo trì, một quyết định sai về phiên bản Tomcat, Java hoặc Servlet API có thể khiến ứng dụng không biên dịch, không khởi động hoặc chạy nhưng phát sinh lỗi ở một chức năng ít được kiểm thử.

Ví dụ, nhóm vận hành muốn nâng Tomcat từ 9 lên 11 để theo kịp nền tảng Jakarta EE mới. Nếu chỉ kiểm tra JVM có khởi động được Tomcat 11 hay không, nhóm có thể bỏ sót việc WAR đang dùng `javax.servlet.*`, framework chưa hỗ trợ Servlet 6.1 hoặc thư viện nội bộ vẫn phụ thuộc API cũ. Tomcat có thể chạy bình thường trong khi ứng dụng không thể deploy.

**Ma trận tương thích** ghi rõ các phiên bản thành phần phải làm việc cùng nhau, các giới hạn tối thiểu và trạng thái hỗ trợ. Ma trận là căn cứ để chọn target nâng cấp, xây dựng pipeline, lập kế hoạch chuyển Java EE sang Jakarta EE và xác định tổ hợp nào phải được kiểm thử.

Sau bài học, bạn có thể:

- Đọc ma trận phiên bản Tomcat, Java và Servlet API từ tài liệu chính thức.
- Phân biệt Java dùng để build với Java thực sự chạy Tomcat.
- Nhận diện ranh giới namespace `javax.servlet` và `jakarta.servlet`.
- Chọn một dòng Tomcat đáp ứng cả yêu cầu ứng dụng lẫn vòng đời hỗ trợ.
- Lập ma trận theo từng môi trường và xác định tổ hợp cần chạy thử.
- Lên kế hoạch nâng cấp Tomcat cùng framework, thư viện, cấu hình và hạ tầng.

## 2. Ba trục tương thích phải đối chiếu

### 2.1. Tomcat cung cấp Servlet API nào?

Tomcat là servlet container và triển khai một tập con các công nghệ Jakarta EE/Java EE. Phiên bản Tomcat quyết định phiên bản Servlet, JSP/Pages, Expression Language, WebSocket và một số API web liên quan mà container cung cấp.

Ứng dụng biên dịch với một Servlet API cụ thể phải tương thích với API container cung cấp. Servlet API là hợp đồng giữa ứng dụng và container; Tomcat không tự chuyển đổi mọi ứng dụng Java EE cũ sang Jakarta EE chỉ vì WAR được copy vào `webapps`.

### 2.2. Java nào chạy được Tomcat?

Mỗi dòng Tomcat đặt ra một phiên bản Java tối thiểu. Runtime JVM phải đáp ứng yêu cầu đó. Ngoài ra, mã bytecode và các thư viện của ứng dụng phải tương thích với Java runtime được chọn.

Cần ghi riêng:

- **JDK build:** JDK và toolchain dùng để biên dịch, đóng gói WAR.
- **Java target/release:** mức bytecode và Java SE API mà ứng dụng yêu cầu.
- **JRE/JDK runtime:** JVM thực sự được tiến trình Tomcat sử dụng ở môi trường triển khai.

Ba giá trị có thể khác nhau. Ví dụ, build bằng JDK 21 nhưng đặt `--release 17` có thể tạo bytecode/API target cho Java 17; tuy nhiên ứng dụng vẫn có thể không chạy nếu một dependency được đóng gói chỉ hỗ trợ Java 21 hoặc mã nguồn gọi API Java mới hơn target.

### 2.3. Namespace Java EE và Jakarta EE

Servlet 4.0 thuộc Java EE 8 và dùng namespace `javax.servlet.*`. Từ Jakarta Servlet 5.0, namespace chuyển sang `jakarta.servlet.*`. Đây là thay đổi không tương thích nhị phân ở cấp package/class name.

| Dòng API | Package Servlet | Hệ đặc tả |
| --- | --- | --- |
| Servlet 3.1 và 4.0 | `javax.servlet.*` | Java EE |
| Servlet 5.0, 6.0 và 6.1 | `jakarta.servlet.*` | Jakarta EE |

Do đó, WAR đã biên dịch với `javax.servlet.Servlet` không thể được xem như WAR Jakarta chỉ bằng cách chạy trên Tomcat mới. Framework, filter, listener, tag library, thư viện tích hợp và deployment descriptor cũng có thể cần nâng cấp.

Không được thay thế mọi chuỗi `javax.` thành `jakarta.` một cách máy móc. Một số package `javax.*` thuộc Java SE vẫn giữ nguyên, ví dụ `javax.sql`, `javax.naming`, `javax.crypto`, `javax.net.ssl`, `javax.management` và `javax.xml`. Chỉ chuyển đổi những API thực sự đã được Jakarta EE chuyển namespace, dựa trên danh mục package và phiên bản thư viện.

## 3. Ma trận Tomcat, Java và Servlet tại ngày 28/11/2026

Bảng dưới đây ghi lại các dòng Tomcat hiện được Apache đánh dấu hỗ trợ và một số dòng cũ cần nhận diện khi kiểm kê. Phiên bản mới nhất là **ảnh chụp tại ngày 28/11/2026**, không phải danh sách cố định cho mọi thời điểm.

| Tomcat | Bản phát hành mới nhất trong snapshot | Java tối thiểu theo Apache | Servlet | Namespace | Trạng thái |
| --- | --- | --- | --- | --- | --- |
| 11.0.x | 11.0.29 | Java 17+ | Jakarta Servlet 6.1 | `jakarta.servlet.*` | Đang được hỗ trợ |
| 10.1.x | 10.1.62 | Java 11+ | Jakarta Servlet 6.0 | `jakarta.servlet.*` | Đang được hỗ trợ |
| 9.0.x | 9.0.124 | Java 8+ | Servlet 4.0 | `javax.servlet.*` | Đang được hỗ trợ; kết thúc hỗ trợ 31/03/2027 |
| 10.0.x | 10.0.27 | Java 8+ | Jakarta Servlet 5.0 | `jakarta.servlet.*` | Đã EOL 31/10/2022 |
| 8.5.x | 8.5.100 | Java 7+ | Servlet 3.1 | `javax.servlet.*` | Đã EOL 31/03/2024 |

Apache công bố Tomcat 11.0.x triển khai Servlet 6.1, Pages 4.0, EL 6.0, WebSocket 2.2 và Authentication 3.1; Tomcat 10.1.x triển khai Servlet 6.0, Pages 3.1, EL 5.0, WebSocket 2.1 và Authentication 3.0. Tomcat 9.0.x triển khai Servlet 4.0, JSP 2.3, EL 3.0, WebSocket 1.1 và JASPIC 1.1. Các dòng 10.0.x và 8.5.x đã hết vòng đời hỗ trợ. Tham chiếu bảng phiên bản và thông tin hỗ trợ tại [Apache Tomcat — Which Version Do I Want?](https://tomcat.apache.org/whichversion).

### 3.1. Cách đọc cột Java

Giá trị `Java 17+`, `Java 11+` và `Java 8+` là ngưỡng phiên bản Java tối thiểu mà bảng Tomcat công bố cho dòng tương ứng. Không hiểu nó là cam kết rằng mọi tổ hợp JDK, vendor, hệ điều hành, native library và ứng dụng đều đã được kiểm thử trong hệ thống của bạn.

Apache cũng lưu ý các dòng Tomcat hiện được hỗ trợ (9.0.x, 10.1.x và 11.0.x) đã được xác nhận chạy đúng trên JVM Java 17. Khi chọn một bản Java mới hơn, cần kiểm tra release note, tài liệu của vendor JDK, Tomcat Native/APR nếu sử dụng và thư viện ứng dụng. Hãy xác nhận đúng JVM của tiến trình Tomcat; lệnh `java -version` trong terminal có thể đang chỉ tới một JDK khác.

### 3.2. Vòng đời hỗ trợ là một cột bắt buộc

Tại ngày 28/11/2026, Tomcat 9.0.x vẫn đang được hỗ trợ nhưng Apache đã thông báo ngày kết thúc hỗ trợ là **31/03/2027**. Sau mốc đó, bản vá lỗi và kiểm tra lỗ hổng bảo mật cho nhánh 9.0.x sẽ không còn được thực hiện theo chính sách đã công bố. Tomcat 10.0.x và 8.5.x đã hết hỗ trợ, dù các bản cuối vẫn có thể tải từ kho lưu trữ.

Apache dự kiến phát hành nhánh Tomcat 9.1.x trước khi hỗ trợ 9.0.x kết thúc. Thông báo hiện tại nêu khác biệt đáng chú ý là các APR/native connector HTTP, HTTPS và AJP sẽ không còn khả dụng trong 9.1.x; người đang dùng chúng nên đánh giá chuyển sang NIO connector. Đây là kế hoạch được công bố, cần kiểm tra trạng thái phát hành thực tế trước khi lập lịch.

Nếu hệ thống đang dùng Tomcat 9, ma trận phải có ngày hoàn tất chuyển đổi sang một dòng còn hỗ trợ. Nếu đang dùng 8.5 hoặc 10.0, hãy coi đây là khoản nợ vòng đời cần xử lý sớm, không đưa một dòng đã EOL vào kiến trúc mới chỉ vì WAR cũ vẫn chạy.

## 4. Ma trận đặc tả web chi tiết

Ngoài Servlet API, các thành phần web khác có thể làm ứng dụng không tương thích khi nâng Tomcat. Bảng dưới đây giúp nhận diện những yêu cầu liên quan:

| Tomcat | Servlet | JSP/Pages | EL | WebSocket | Authentication |
| --- | --- | --- | --- | --- | --- |
| 11.0.x | 6.1 | Pages 4.0 | 6.0 | 2.2 | Jakarta Authentication 3.1 |
| 10.1.x | 6.0 | Pages 3.1 | 5.0 | 2.1 | Jakarta Authentication 3.0 |
| 9.0.x | 4.0 | JSP 2.3 | 3.0 | 1.1 | JASPIC 1.1 |
| 10.0.x (EOL) | 5.0 | Pages 3.0 | 4.0 | 2.0 | Jakarta Authentication 2.0 |
| 8.5.x (EOL) | 3.1 | JSP 2.3 | 3.0 | 1.1 | Không có JASPIC tích hợp trong bảng phiên bản này |

Đừng suy ra rằng Tomcat cung cấp toàn bộ Jakarta EE chỉ vì một phiên bản triển khai các đặc tả Servlet/Pages/EL/WebSocket. Tomcat không phải Jakarta EE application server đầy đủ. Nếu ứng dụng cần Persistence, Messaging, JTA hoặc API nền tảng khác, hãy xác định implementation/provider và cách cấp dependency riêng; kiểm tra khả năng tương thích của chúng với Java, framework và container.

## 5. Xây dựng ma trận cho chính ứng dụng

Bảng phiên bản công khai chỉ là điểm khởi đầu. Ma trận thực tế cần mô tả ứng dụng và toàn bộ thành phần runtime của nó. Một mẫu kiểm kê:

| Thành phần | Phiên bản / yêu cầu cần ghi | Bằng chứng |
| --- | --- | --- |
| Apache Tomcat | Nhánh, patch release, ngày EOL | Banner/version, gói cài đặt, inventory |
| Java runtime | Vendor, major, update/build, kiến trúc | Thông tin JVM của PID/container |
| JDK build | Vendor và version của toolchain | Maven/Gradle toolchain, CI log |
| Java target | `--release`, bytecode target, Java SE API tối thiểu | Build config, `javap`/`jdeps` |
| Servlet API | Version và namespace `javax`/`jakarta` | Dependency tree, imports, WAR |
| JSP/EL/WebSocket | Phiên bản và chức năng thực sự dùng | Framework, descriptor, integration test |
| Framework web | Spring/JSF/Struts hoặc framework khác | Tài liệu tương thích của nhà cung cấp |
| Thư viện tích hợp | Security, JSON, logging, JDBC, metrics, tracing | SBOM, dependency tree |
| Hạ tầng | OS, container image, reverse proxy, TLS provider | Deployment manifest, cấu hình |
| Native component | Tomcat Native, APR, connector, agent | Thư viện nạp và cấu hình |
| Kết quả | Build, deploy, smoke, regression, load, rollback | Báo cáo CI/staging |

Mỗi dòng cần có một trạng thái có thể kiểm chứng: `SUPPORTED`, `TESTED`, `BLOCKED`, `EOL` hoặc `UNKNOWN`. Chỉ ghi `SUPPORTED` khi có tài liệu chính thức hoặc cam kết hỗ trợ từ vendor; chỉ ghi `TESTED` khi tổ hợp đó đã chạy qua kiểm thử của tổ chức. Không suy ra `SUPPORTED` từ việc build thành công.

### 5.1. Phân biệt build JDK và runtime JDK

Ví dụ nhóm build WAR bằng JDK 21 nhưng cần chạy trên Java 17. Maven có thể khai báo compiler release:

~~~xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
</properties>
~~~

Gradle có thể khai báo toolchain và release tương ứng:

~~~kotlin
java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(21))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(17)
}
~~~

Trong ví dụ Gradle, compiler chạy bằng JDK 21 nhưng tạo bytecode và giới hạn Java SE API ở mức release 17. Cần xác minh mọi dependency, annotation processor, plugin và tác vụ build cũng phù hợp. Nếu runtime Tomcat chỉ có Java 17, không được đóng gói dependency yêu cầu Java 21.

Lệnh sau giúp xem phiên bản Java của JVM trong tiến trình nếu có quyền và công cụ JDK phù hợp:

~~~bash
jcmd <PID_TOMCAT> VM.version
jcmd <PID_TOMCAT> VM.system_properties
~~~

Không in toàn bộ system properties vào ticket công khai vì có thể chứa đường dẫn hoặc giá trị cấu hình nhạy cảm. Trên container, chạy công cụ trong đúng PID namespace và đúng môi trường. So sánh với Java được pipeline dùng để build, không lấy kết quả từ terminal tùy ý làm bằng chứng.

### 5.2. Đặt Servlet API đúng dependency scope

Container cung cấp Servlet API lúc runtime. Ứng dụng thường cần dependency API khi biên dịch nhưng không nên đóng gói thêm một bản Servlet API riêng vào `WEB-INF/lib`.

Ví dụ ứng dụng target Tomcat 11 / Servlet 6.1:

~~~xml
<dependency>
    <groupId>jakarta.servlet</groupId>
    <artifactId>jakarta.servlet-api</artifactId>
    <version>6.1.0</version>
    <scope>provided</scope>
</dependency>
~~~

Ứng dụng target Tomcat 10.1 / Servlet 6.0 dùng `jakarta.servlet:jakarta.servlet-api:6.0.0` với scope `provided`. Ứng dụng target Tomcat 9 / Servlet 4.0 dùng `javax.servlet:javax.servlet-api:4.0.1` với scope `provided`.

Với Gradle, dependency compile-only có thể được khai báo như sau:

~~~kotlin
dependencies {
    compileOnly("jakarta.servlet:jakarta.servlet-api:6.1.0")
}
~~~

Chọn đúng phiên bản API theo container target và framework. Kiểm tra dependency tree để phát hiện thư viện transitively kéo thêm Servlet API, rồi kiểm tra nội dung WAR. Không gói `servlet-api.jar` vào ứng dụng web để “chữa” lỗi class thiếu; cách đó có thể tạo conflict classloader và hành vi khó đoán.

### 5.3. Đọc dependency và namespace

Có thể dùng các lệnh sau trên artifact build trong môi trường phát triển:

~~~bash
# Xem dependency tree Maven.
mvn dependency:tree

# Liệt kê nội dung WAR.
jar tf target/orders.war

# Xem class tham chiếu dependency ở mức bytecode.
jdeps --recursive --verbose:class target/orders.war
~~~

`jdeps` không thay thế kiểm thử runtime và có thể cần xử lý WAR/JAR theo đúng cấu trúc. Tìm import `javax.servlet`/`jakarta.servlet` trong source, kiểm tra descriptor `web.xml`, TLD, annotation, reflection theo tên chuỗi, service loader, script và cấu hình framework. Một dependency nhị phân cũ có thể chứa reference tới `javax.servlet` dù mã nguồn ứng dụng đã chuyển sang Jakarta.

## 6. Chọn dòng Tomcat từ yêu cầu ứng dụng

Không nên bắt đầu bằng câu hỏi “Tomcat mới nhất là bản nào?” mà hãy bắt đầu bằng các ràng buộc:

- Ứng dụng có bắt buộc dùng namespace `javax.servlet` hay đã chuyển sang `jakarta.servlet`?
- Servlet API tối thiểu cần là 4.0, 6.0 hay 6.1?
- Framework và thư viện có hỗ trợ dòng API đó không?
- Java runtime tối thiểu của ứng dụng là bao nhiêu?
- Dòng Tomcat dự kiến còn được hỗ trợ trong suốt thời hạn vận hành không?
- Connector/native library, reverse proxy, TLS, JNDI, monitoring agent và quy trình triển khai có tương thích không?

Một số hướng chọn ban đầu:

| Điều kiện ứng dụng | Hướng xem xét |
| --- | --- |
| Ứng dụng Java EE 8 dùng `javax.servlet`, Java 8+ | Tomcat 9.0.x có thể là đích tương thích tạm thời; phải lập kế hoạch rời nhánh trước 31/03/2027. |
| Ứng dụng Jakarta Servlet 6.0, framework và dependency yêu cầu Java 11+ | Đánh giá Tomcat 10.1.x. |
| Ứng dụng Jakarta Servlet 6.1, framework và dependency yêu cầu Java 17+ | Đánh giá Tomcat 11.0.x. |
| Ứng dụng vẫn ở Tomcat 8.5 hoặc 10.0 | Ưu tiên kế hoạch thoát khỏi dòng EOL; đánh giá cả thay đổi API và Java. |
| Ứng dụng cần Java EE/Jakarta EE đầy đủ ngoài phạm vi Tomcat | Đánh giá các implementation/provider cần bổ sung hoặc một Jakarta EE application server phù hợp. |

Đây là hướng sàng lọc, không phải chứng nhận tự động. Framework có thể yêu cầu Servlet API, Java và container khác với mức tối thiểu của chính Tomcat. Phiên bản patch mới nhất cũng có thể thay đổi; hãy kiểm tra release note và danh sách hỗ trợ trước mỗi đợt phát hành.

## 7. Hiểu rủi ro khi chuyển từ Java EE sang Jakarta EE

### 7.1. Đổi namespace là thay đổi mã và dependency

Ví dụ servlet cũ:

~~~java
import javax.servlet.ServletException;
import javax.servlet.http.HttpServlet;
import javax.servlet.http.HttpServletRequest;
import javax.servlet.http.HttpServletResponse;
~~~

Với Jakarta Servlet:

~~~java
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
~~~

Đổi import trong mã nguồn chỉ giải quyết một phần. Cần nâng framework và thư viện tích hợp đã phát hành phiên bản Jakarta; kiểm tra annotation, listener, filter, JSP tag library, TLD, descriptor, reflection, serialization và code kiểm thử. Những thư viện cũ có thể được nạp thành công nhưng không tương tác được với kiểu `jakarta.servlet.*` mà container yêu cầu.

Các lớp thuộc Java SE như `javax.sql.DataSource` và `javax.naming.InitialContext` không đổi namespace chỉ vì ứng dụng chuyển sang Jakarta Servlet. Không chạy tìm/thay toàn bộ `javax` trong repository.

### 7.2. Migration Tool giúp chuyển đổi nhưng không thay thế kiểm thử

Apache cung cấp **Tomcat Migration Tool for Jakarta EE** để hỗ trợ chuyển artifact Java EE sang Jakarta EE. Tomcat 10.1 cũng có cơ chế chuyển đổi khi ứng dụng Java EE cũ được đặt vào `webapps-javaee` (legacyAppBase mặc định trong cấu hình tương ứng); công cụ chuyển đổi tạo bản Jakarta trong appBase.

Công cụ này hữu ích khi đánh giá migration hoặc xử lý một số artifact chưa có source build mới. Tuy nhiên, cần kiểm tra kết quả chuyển đổi, framework, thư viện bên thứ ba, cấu hình và hành vi thực tế. Nếu có thể, ưu tiên nâng source và dependency rồi build một artifact Jakarta có thể tái tạo từ pipeline. Không ghi đè WAR gốc; giữ artifact trước/sau chuyển đổi và checksum để đối chiếu.

Tài liệu và bản phát hành chính thức: [Apache Tomcat Migration Tool for Jakarta EE](https://tomcat.apache.org/download-migration.cgi). Kiểm tra chữ ký OpenPGP hoặc checksum SHA-512 của gói tải xuống theo hướng dẫn Apache trước khi dùng trong pipeline.

### 7.3. Tomcat không phải full Jakarta EE server

Chuyển package Servlet không tự cung cấp mọi API nền tảng. Ví dụ, ứng dụng dùng JPA cần persistence provider phù hợp; ứng dụng cần transaction manager hoặc messaging phải có implementation tương ứng. Kiểm tra rõ thành phần nào do Tomcat cung cấp, thành phần nào do WAR đóng gói và thành phần nào do hạ tầng ngoài cấp.

Điều này cũng ảnh hưởng cách quản lý dependency: một thư viện API có thể được đánh dấu `provided` khi container thực sự cung cấp nó; thư viện provider/implementation có thể cần đóng gói hoặc cấu hình riêng. Không đặt tất cả Jakarta API ở scope `provided` theo thói quen nếu Tomcat không cung cấp API đó.

## 8. Quy trình lập và duy trì ma trận

### Bước 1 — Kiểm kê trạng thái hiện tại

Thu thập Tomcat patch release, Java runtime thực tế, Servlet API mà WAR compile against, framework, thư viện, native connector, JDBC driver, monitoring agent, cấu hình JNDI và các yêu cầu của môi trường. Dùng SBOM/dependency tree và build manifest để có thể truy nguyên artifact.

### Bước 2 — Xác định đích hỗ trợ

Đối chiếu bảng phiên bản chính thức, ngày EOL, Java tối thiểu và đặc tả Servlet. Chọn một dòng còn hỗ trợ và một patch release đã được phê duyệt. Ghi lý do nếu buộc phải duy trì một nhánh cũ trong thời gian chuyển tiếp, kèm người phụ trách và hạn hoàn tất.

### Bước 3 — Lập các tổ hợp cần thử

Ví dụ ma trận kiểm thử staging:

| ID | Java runtime | Tomcat | Servlet API của WAR | Mục đích |
| --- | --- | --- | --- | --- |
| M1 | 8 | 9.0.x | `javax.servlet` 4.0 | Baseline của ứng dụng Java EE cũ (chỉ khi còn trong phạm vi hỗ trợ hiện hành). |
| M2 | 11 | 10.1.x | `jakarta.servlet` 6.0 | Target Jakarta EE 10. |
| M3 | 17 | 11.0.x | `jakarta.servlet` 6.1 | Target Jakarta EE 11. |
| M4 | 17 | 10.1.x | `jakarta.servlet` 6.0 | Kiểm tra ứng dụng trên runtime Java 17 khi dùng container Servlet 6.0. |

Đây là các ví dụ có căn cứ theo ngưỡng Java tối thiểu; không có nghĩa mọi framework/dependency trong sản phẩm đều hỗ trợ tất cả các hàng. Bổ sung tổ hợp Java vendor/update, hệ điều hành, image, connector và framework thực tế.

### Bước 4 — Kiểm tra build trước khi triển khai

- Biên dịch bằng toolchain có thể tái tạo; xác định rõ `--release`.
- Kiểm tra dependency tree và SBOM.
- Xác minh Servlet API đúng namespace và đúng scope.
- Kiểm tra WAR, descriptor, JSP/TLD và tài nguyên.
- Chạy unit test và integration test trên container đúng phiên bản, không chỉ dùng mock servlet API.
- Kiểm tra plugin build, annotation processor, agent và thư viện native.

### Bước 5 — Kiểm tra chức năng trên Tomcat đích

Triển khai vào instance staging sạch. Xác minh startup log, context path, servlet/filter/listener, JSP/EL, WebSocket nếu có, authentication, session, JNDI datasource, TLS, access log, reverse proxy và shutdown/restart. Kiểm tra cả các chức năng hiếm dùng như upload multipart, async request, cookie và URL encoding nếu ứng dụng phụ thuộc.

### Bước 6 — Cập nhật cấu hình có chủ đích

Khi chuyển giữa các **major version** Tomcat, Apache khuyến nghị bắt đầu từ cấu hình mặc định của phiên bản mới và điều chỉnh lại theo yêu cầu; không sao chép nguyên các file cấu hình của major cũ sang major mới. Với nâng cấp **minor/patch trong cùng major**, có thể giữ cấu hình nhưng phải kiểm tra thay đổi default và các phần tử mới.

So sánh có kiểm soát các file `server.xml`, `context.xml`, `web.xml`, `logging.properties`, `setenv` và context descriptor. Xác minh các thuộc tính connector, TLS, proxy, resource/JNDI, cookie, session manager, access log, thread pool và giới hạn request. Không xóa cấu hình cũ trước khi bản mới được kiểm chứng và có phương án rollback.

### Bước 7 — Phát hành từng bước và cập nhật ma trận

Triển khai canary hoặc một node trước, kiểm tra health/readiness và log, sau đó mới mở rộng. Theo dõi error rate, latency, CPU, heap, GC, connection pool, session và lỗi TLS. Giữ lại artifact, image, cấu hình và quy trình rollback của phiên bản trước. Khi hoàn tất, cập nhật ma trận bằng phiên bản thực tế và bằng chứng test; không chỉ cập nhật cột “đã nâng cấp”.

## 9. Ví dụ: lập ma trận cho một ứng dụng Orders

Giả sử ứng dụng hiện tại có:

- Tomcat 9.0.x và Java 11.
- WAR sử dụng `javax.servlet.*` 4.0.
- Framework và thư viện security cũ chưa có bản Jakarta được phê duyệt.
- JDBC driver và JNDI DataSource được cấu hình trong Tomcat.
- Mục tiêu là chuyển sang Tomcat 10.1.x hoặc 11.0.x.

Ma trận đánh giá:

| Thành phần | Hiện tại | Target 10.1.x | Target 11.0.x | Việc cần xác minh |
| --- | --- | --- | --- | --- |
| Tomcat | 9.0.x | 10.1.x | 11.0.x | Patch release, EOL và release note |
| Java runtime | 11 | Tối thiểu 11 | Tối thiểu 17 | Vendor/update, agent và thư viện |
| Servlet | 4.0 | 6.0 | 6.1 | Chuyển `javax` sang `jakarta`, compile lại |
| Framework | Bản legacy | Bản hỗ trợ Jakarta/Servlet 6.0 | Bản hỗ trợ Jakarta/Servlet 6.1 | Compatibility matrix của framework |
| Security | Adapter cũ | Adapter Jakarta | Adapter Jakarta tương thích 6.1 | Filter, authentication, session, CSRF |
| JDBC/JNDI | Resource hiện tại | Kiểm thử lại | Kiểm thử lại | Driver, pool, tên JNDI, TLS DB |
| Proxy/TLS | Cấu hình hiện tại | Regression | Regression | Connector, forwarded headers, cookie, cert |
| Triển khai | WAR hiện tại | WAR build mới | WAR build mới | Smoke test, canary, rollback |

**Quyết định hợp lý:** chưa chọn Tomcat 11 chỉ vì đó là nhánh mới hơn. Trước tiên phải nâng framework và thư viện sang Jakarta, kiểm tra Servlet 6.1 và Java 17; nếu một số dependency mới chỉ hỗ trợ Servlet 6.0, Tomcat 10.1 có thể là target phù hợp hơn. Nếu dependency còn khóa ở `javax.servlet`, cần dự án chuyển đổi riêng trước khi chọn Tomcat 10.1/11.

Lộ trình có thể chia thành hai thay đổi độc lập: (1) nâng patch/runtime trong nhánh hiện tại để duy trì bảo mật trong thời gian chuyển tiếp; (2) chuyển namespace và nâng container trong một dự án migration có test đầy đủ. Với Tomcat 9, thời hạn hỗ trợ 31/03/2027 khiến bước (2) cần có deadline và chủ sở hữu rõ ràng.

## 10. Các lỗi thường gặp khi lập ma trận

| Sai lầm | Hậu quả | Cách phòng tránh |
| --- | --- | --- |
| Chỉ ghi phiên bản Tomcat, bỏ qua Servlet API | WAR không tương thích namespace hoặc đặc tả | Ghi Servlet version và package namespace. |
| Chỉ xem `java -version` trên shell | JVM service chạy Java khác | Kiểm tra PID, service unit hoặc container. |
| Dùng JDK build làm runtime target | Bytecode/dependency đòi Java mới hơn production | Ghi riêng toolchain, `--release` và JVM runtime. |
| Thấy Tomcat chạy là kết luận WAR tương thích | Context không start hoặc endpoint lỗi | Deploy WAR và chạy integration test trên Tomcat đích. |
| Chọn nhánh đã EOL vì ứng dụng cũ vẫn hoạt động | Không còn bản vá bảo mật | Thêm EOL và thời hạn migration vào ma trận. |
| Thay mọi `javax` thành `jakarta` | Làm hỏng package Java SE và dependency ngoài Jakarta | Chỉ chuyển package thuộc đặc tả đã đổi namespace. |
| Đóng gói Servlet API vào WAR | Xung đột classloader/API | Dùng `provided` hoặc `compileOnly` đúng container. |
| Copy toàn bộ `conf` giữa major version | Mang cấu hình cũ không còn tương thích/default mới | Bắt đầu từ cấu hình mới và merge có chọn lọc. |
| Chỉ chạy unit test bằng mock | Bỏ sót lỗi classloader, JSP, JNDI, connector | Chạy integration test với Tomcat thật. |
| Không lưu bằng chứng | Không biết tổ hợp nào thực sự đã được xác nhận | Gắn test report với checksum, image và phiên bản. |

## 11. Checklist nghiệm thu ma trận tương thích

Trước khi duyệt một target Tomcat mới, hãy xác nhận:

- [ ] Nhánh Tomcat còn hỗ trợ tại thời điểm triển khai; đã ghi ngày EOL.
- [ ] Patch release cụ thể được chọn từ nguồn phát hành chính thức.
- [ ] Java tối thiểu của Tomcat và Java runtime của ứng dụng đều phù hợp.
- [ ] JDK build, `--release` và Java runtime được ghi riêng.
- [ ] Servlet API version và namespace của WAR khớp container.
- [ ] Framework, security adapter và mọi dependency hỗ trợ target API.
- [ ] JSP/EL/WebSocket/authentication được kiểm tra nếu ứng dụng dùng.
- [ ] JNDI, JDBC, native connector, monitoring agent và reverse proxy đã được xác nhận.
- [ ] Cấu hình major version mới được dựng từ defaults và merge có chủ đích.
- [ ] WAR đã build, deploy và chạy integration/regression test trên Tomcat đích.
- [ ] Có kiểm tra startup, health, session, TLS, logging, hiệu năng và shutdown.
- [ ] Artifact/config cũ được lưu, rollback đã thử và có người chịu trách nhiệm.
- [ ] Ma trận ghi trạng thái `SUPPORTED`/`TESTED` cùng bằng chứng, ngày kiểm tra.

## 12. Bài tập thực hành

### Bài tập A — Chọn Tomcat từ yêu cầu

Một ứng dụng có các ràng buộc:

1. Framework yêu cầu `jakarta.servlet` 6.0.
2. Java runtime tối thiểu của framework là 17.
3. Ứng dụng dùng JSP và JDBC DataSource qua JNDI.
4. Hệ thống cần nhánh Tomcat còn được hỗ trợ.

Hãy lập một ma trận tối thiểu hai lựa chọn, đối chiếu Servlet API, Java tối thiểu, JSP/Pages, ngày hỗ trợ và dependency. Giải thích vì sao chọn Tomcat 10.1 hoặc 11 cần dựa trên framework và API mà ứng dụng hỗ trợ, dù cả hai có thể chạy trên Java 17.

### Bài tập B — Lập kế hoạch chuyển đổi từ `javax` sang `jakarta`

Một WAR dùng Servlet 4.0, `javax.servlet.*` và một thư viện filter chưa có phiên bản Jakarta. Hãy:

1. Liệt kê dependency trực tiếp và transitively dùng Servlet API.
2. Xác định bản framework/filter có hỗ trợ Jakarta hay không.
3. Chọn một target Servlet API và Java runtime cụ thể.
4. Build artifact thử nghiệm, kiểm tra bytecode và WAR.
5. Deploy vào Tomcat đích, kiểm thử filter, authentication, session, JSP và endpoint chính.
6. Ghi lỗi, cách xử lý và điều kiện rollback vào ma trận.

Không đánh dấu `TESTED` chỉ vì migration tool chuyển đổi WAR thành công; cần chứng minh ứng dụng hoạt động trong container đích.

### Bài tập C — Tạo ma trận của nhóm

Tạo một bảng cho từng ứng dụng và môi trường (development, staging, production), có tối thiểu các cột: artifact/version, Tomcat patch, Java build/runtime, Servlet API/namespace, framework, dependency quan trọng, trạng thái hỗ trợ, kết quả test, ngày kiểm tra và người phụ trách. Đánh dấu những tổ hợp EOL hoặc UNKNOWN để lập kế hoạch xử lý.

**Tiêu chí hoàn thành:** người học giải thích được quan hệ giữa Tomcat, Java và Servlet/Jakarta API; lập được ma trận có trạng thái hỗ trợ và bằng chứng; chọn được target dựa trên yêu cầu ứng dụng; và xây dựng được kế hoạch nâng cấp có kiểm thử, triển khai và rollback.

## 13. Tài liệu tham khảo chính thức

Các bảng phiên bản và vòng đời có thể thay đổi sau mỗi lần phát hành. Khi lập kế hoạch thật, hãy mở tài liệu chính thức để kiểm tra lại thay vì dùng các con số trong snapshot này như hằng số.

1. [Apache Tomcat — Which Version Do I Want?](https://tomcat.apache.org/whichversion): bảng Tomcat, Servlet, Java tối thiểu và các nhánh được hỗ trợ.
2. [Apache Tomcat — Migration Guide](https://tomcat.apache.org/migration): nguyên tắc nâng cấp, tương thích JVM và cấu hình giữa major/minor version.
3. [Tomcat 10.1 Migration Guide](https://tomcat.apache.org/migration-10.1.html): Java 11 tối thiểu, Jakarta Servlet 6.0 và thay đổi API.
4. [Tomcat 11 Migration Guide](https://tomcat.apache.org/migration-11.0.html): Java 17 tối thiểu, Jakarta Servlet 6.1 và thay đổi khi chuyển từ 10.1.
5. [Apache Tomcat 9.0 End of Support](https://tomcat.apache.org/tomcat-9.0.x-eos): thời hạn hỗ trợ 31/03/2027 và thông tin chuyển tiếp 9.1.x.
6. [Tomcat Migration Tool for Jakarta EE](https://tomcat.apache.org/download-migration.cgi): công cụ và quy trình kiểm tra tính toàn vẹn bản phát hành.

*Snapshot phiên bản trong bài được đối chiếu ngày 28/11/2026. Hãy cập nhật ma trận theo tài liệu Apache, JDK vendor và framework vendor ở mỗi chu kỳ bảo trì.*

