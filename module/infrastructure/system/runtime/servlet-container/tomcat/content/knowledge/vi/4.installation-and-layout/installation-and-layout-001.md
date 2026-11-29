# Chọn bản phân phối và kiểm tra tương thích Java

Chọn đúng bản phân phối Apache Tomcat và đúng phiên bản Java là bước đầu tiên để triển khai một servlet container ổn định. Một gói cài đặt có thể khởi động thành công trên máy cá nhân nhưng vẫn không phù hợp với production nếu nhánh Tomcat đã hết hỗ trợ, Java runtime không đáp ứng yêu cầu, ứng dụng dùng sai Servlet namespace hoặc dịch vụ thực tế chạy bằng một Java khác với Java trong terminal.

Tomcat là servlet container cho ứng dụng web Java. Nó cung cấp HTTP Connector, môi trường thực thi Jakarta Servlet, quản lý web application và các dịch vụ container liên quan. Vì vậy, khi chọn bản phân phối cần xem đồng thời cách triển khai, hệ điều hành, kiến trúc CPU, phiên bản Java, Servlet API mà ứng dụng sử dụng, quy trình cập nhật bảo mật và khả năng vận hành. Bài viết trình bày cách lựa chọn gói Tomcat, đọc yêu cầu tương thích, kiểm tra Java thực tế và xác minh trước khi đưa ứng dụng vào hoạt động.

## 1. Bắt đầu từ cách triển khai

Trước khi tải file, hãy xác định Tomcat sẽ chạy theo mô hình nào. Cùng một ứng dụng Java có thể chạy trên Tomcat độc lập, Tomcat nhúng trong một ứng dụng Spring Boot, hoặc một container image. Các mô hình này có cách quản lý phiên bản và vòng đời khác nhau.

| Mô hình | Cách hoạt động | Khi phù hợp |
|---|---|---|
| Tomcat độc lập (standalone) | Cài một bản Tomcat riêng, triển khai WAR vào webapps hoặc cấu hình Context | Cần quản trị Connector, nhiều web application, cấu hình server và vòng đời container tập trung |
| Tomcat nhúng (embedded) | Ứng dụng khởi tạo Tomcat thông qua dependency và thư viện nhúng | Ứng dụng tự đóng gói server, thường gặp trong Spring Boot hoặc ứng dụng Java tự quản lý tiến trình |
| Container image | Đóng gói Java, Tomcat và ứng dụng vào image; chạy bằng Docker hoặc nền tảng tương thích | Cần môi trường triển khai tái lập, pipeline image và orchestration |
| Gói của hệ điều hành | Cài Tomcat qua apt, dnf, yum hoặc repository của nhà cung cấp hệ điều hành | Tổ chức muốn dùng cơ chế package, service manager và quy trình vá lỗi tập trung |
| Dịch vụ nền tảng được quản lý | Nhà cung cấp vận hành một phần hoặc toàn bộ runtime | Đội ngũ muốn giảm công việc quản lý máy chủ, chấp nhận giới hạn cấu hình của nền tảng |

Không có một lựa chọn đúng cho mọi hệ thống. Một tổ chức có thể dùng Tomcat độc lập cho ứng dụng WAR cũ, embedded Tomcat cho dịch vụ mới và container image cho cả hai trong một nền tảng triển khai thống nhất. Điều cần giữ nhất quán là nguồn cung cấp, phiên bản, cấu hình và quy trình cập nhật của từng mô hình.

### Tomcat độc lập và Tomcat nhúng

Với Tomcat độc lập, nhóm vận hành quản lý thư mục cài đặt, service, Connector, TLS, log, JVM options, web application và việc nâng cấp container. Ứng dụng thường được đóng gói thành WAR và triển khai vào một instance Tomcat. Mô hình này hữu ích khi cần nhiều ứng dụng dùng chung một container hoặc khi tổ chức đã có quy trình vận hành Tomcat.

Với Tomcat nhúng, thư viện Tomcat là dependency của ứng dụng. Ứng dụng thường tự khởi chạy một tiến trình và quản lý server cùng vòng đời của nó. Phiên bản Tomcat thường được quyết định bởi dependency trực tiếp hoặc dependency management của framework. Nếu dùng Spring Boot, hãy kiểm tra phiên bản Spring Boot và BOM tương ứng thay vì thêm một phiên bản Tomcat tùy ý rồi để dependency xung đột.

Không nên đồng thời quản lý cùng một ứng dụng như embedded server và WAR triển khai vào một Tomcat ngoài nếu chưa có chủ đích rõ ràng. Hai cách đóng gói có thể khác nhau về classpath, cấu hình, context path, quản lý tiến trình và cách cập nhật thư viện.

## 2. Những loại bản phân phối Tomcat thường gặp

Trang tải Apache Tomcat cung cấp các gói nhị phân để sử dụng, gói mã nguồn để tự build và một số gói phục vụ môi trường cụ thể. Tên file và cách cung cấp có thể thay đổi theo phiên bản, nhưng có thể phân loại như sau.

### Binary Core: ZIP và tar.gz

Đây là gói phổ biến khi cài Tomcat độc lập:

- Gói **tar.gz** thường phù hợp với Linux và Unix; giữ quyền file và cấu trúc thư mục thuận tiện khi giải nén trên hệ thống tương ứng.
- Gói **zip** thường thuận tiện trên Windows và cũng có thể dùng trên các hệ điều hành khác.
- Cả hai thường chứa cấu trúc cài đặt Tomcat gồm bin, conf, lib, logs, temp, webapps và work.

Binary Core là lựa chọn tốt khi cần kiểm soát phiên bản upstream, chủ động bố trí thư mục cài đặt và cấu hình nhiều instance bằng CATALINA_HOME/CATALINA_BASE. Trên production, cần tự thiết lập service, user chạy tiến trình, quyền truy cập, log rotation, cập nhật bảo mật và giám sát.

### Windows Service Installer

Gói cài đặt Windows có thể cung cấp wizard và tích hợp dịch vụ Windows thông qua service wrapper. Lựa chọn này thuận tiện khi vận hành theo mô hình Windows Service, cần cấu hình tự khởi động cùng hệ điều hành hoặc quản lý JVM options qua công cụ dịch vụ.

Trước khi cài, cần xác định kiến trúc 64-bit hay 32-bit, phiên bản Java sẽ dùng và tài khoản chạy service. Đường dẫn Java được cấu hình cho Windows Service có thể khác với Java mà người quản trị nhìn thấy khi chạy java -version trong cửa sổ terminal. Sau cài đặt phải kiểm tra cấu hình service thực tế.

### Source distribution

Gói mã nguồn dành cho người cần đọc mã, tự build, nghiên cứu hoặc áp dụng thay đổi nội bộ. Đây không phải lựa chọn mặc định để triển khai ứng dụng thông thường. Build từ source cần công cụ build và JDK phù hợp, đồng thời tạo thêm trách nhiệm theo dõi patch và tái lập quy trình build.

Nếu mục tiêu chỉ là chạy ứng dụng, hãy ưu tiên binary distribution đã được phát hành. Chỉ build từ source khi có yêu cầu kỹ thuật rõ ràng và tổ chức có khả năng duy trì nhánh mã đó.

### Gói của hệ điều hành

Gói apt/dpkg, rpm hoặc package do nhà cung cấp hệ điều hành duy trì có thể tích hợp tốt với systemd, user hệ thống, thư mục log và cơ chế cập nhật của máy chủ. Tuy nhiên, cấu trúc thư mục có thể khác bản phân phối upstream:

- cấu hình có thể nằm trong /etc;
- thư viện và file chương trình có thể nằm ở các thư mục hệ thống;
- log có thể được đưa vào journald hoặc một thư mục log riêng;
- service unit có thể tự định nghĩa JAVA_HOME, CATALINA_BASE và các JVM options;
- phiên bản trong repository có thể chậm hơn upstream hoặc được nhà cung cấp backport bản vá.

Gói hệ điều hành có thể là lựa chọn tốt nếu đội vận hành đã chuẩn hóa quy trình package và hiểu chính sách cập nhật của nhà cung cấp. Cần kiểm tra chính xác phiên bản Tomcat, trạng thái hỗ trợ và nguồn backport bảo mật thay vì chỉ nhìn số phiên bản trên tên gói.

### Container image

Image Tomcat giúp cố định môi trường chạy trong pipeline. Khi chọn image, kiểm tra tag gắn với major Tomcat và Java, kiến trúc CPU, hệ điều hành nền, user mặc định, đường dẫn triển khai và chính sách cập nhật image.

Không nên dùng tag mơ hồ như latest cho production vì nội dung có thể thay đổi khi build hoặc pull ở thời điểm khác. Nên pin tag có phiên bản cụ thể; với quy trình yêu cầu tính bất biến cao, có thể pin digest image và chủ động cập nhật digest sau khi kiểm thử. Image cần được rebuild định kỳ để nhận bản vá của cả Tomcat, Java và hệ điều hành nền.

Một image nhỏ không tự động an toàn hơn. Hãy xác minh nguồn image, chữ ký hoặc digest, SBOM nếu có, các package được cài, user chạy ứng dụng và cách nhận log. Không nhúng mật khẩu, private key hoặc credential vào layer image.

### Dependency cho Tomcat nhúng

Trong ứng dụng nhúng, Tomcat được lấy từ Maven repository hoặc hệ thống dependency tương đương. Cần phân biệt dependency compile, runtime và test; kiểm tra dependency tree để phát hiện nhiều phiên bản Tomcat hoặc Servlet API cùng xuất hiện. Khi dùng framework, nên tuân theo phiên bản do framework quản lý để bảo đảm tương thích giữa container, Servlet API và các thư viện liên quan.

## 3. Cách chọn bản phân phối theo tình huống

| Tình huống | Điểm bắt đầu hợp lý | Điều cần xác minh |
|---|---|---|
| Máy Linux chạy một hoặc nhiều WAR | Binary Core tar.gz hoặc package hệ điều hành | Quyền file, service, thư mục cấu hình, cập nhật bảo mật, log |
| Máy Windows chạy Tomcat như service | ZIP hoặc Windows Service Installer | Kiến trúc, Java path của service, tài khoản service, JVM options |
| Dịch vụ Spring Boot đóng gói executable JAR | Embedded Tomcat do Spring Boot quản lý | Spring Boot version, BOM, Tomcat dependency, Servlet namespace |
| Nền tảng Docker/Kubernetes | Image có tag Tomcat và Java rõ ràng | Digest, user, volume, health check, log, patch image |
| Cần chỉnh sửa mã Tomcat | Source distribution và quy trình build riêng | JDK, công cụ build, patch nội bộ, tái lập build và hỗ trợ lâu dài |
| Ứng dụng cũ dùng javax.servlet | Nhánh Tomcat tương thích với Java EE/Servlet namespace của ứng dụng | JDK tối thiểu, framework và thư viện cũ, thời hạn hỗ trợ |
| Ứng dụng mới dùng jakarta.servlet | Nhánh Tomcat hỗ trợ Jakarta Servlet mà ứng dụng yêu cầu | JDK tối thiểu, Servlet level, framework và dependency |

Khi có nhiều lựa chọn, ưu tiên phương án mà nhóm có thể cập nhật đều đặn và tái tạo được. Một bản Tomcat mới nhưng không có quy trình vá lỗi, log và rollback rõ ràng có thể gây rủi ro vận hành lớn hơn một bản phân phối được tổ chức quản lý tốt.

## 4. Hiểu ma trận tương thích giữa Tomcat và Java

Tomcat chạy trên Java Virtual Machine. Mỗi nhánh Tomcat quy định phiên bản Java tối thiểu và Servlet/Jakarta API mà nó triển khai. Hai câu hỏi cần trả lời riêng:

1. Java runtime có đủ mới để chạy phiên bản Tomcat hay không?
2. Phiên bản Tomcat có cung cấp Servlet API mà ứng dụng và các thư viện đang cần hay không?

Phiên bản Java tối thiểu chỉ là điều kiện kỹ thuật để khởi chạy. Nó không đồng nghĩa với phiên bản Java được khuyến nghị cho một hệ thống mới, cũng không chứng minh nhánh Tomcat còn được hỗ trợ bảo mật.

### Các nhánh Tomcat thường gặp

Bảng dưới đây nêu mức Java tối thiểu và Servlet API chính của các nhánh phổ biến. Đây là mốc tương thích của nhánh, không phải khuyến nghị dùng mọi nhánh trong production.

| Nhánh Tomcat | Java tối thiểu | Servlet API | Namespace Servlet | Ghi chú lựa chọn |
|---|---:|---|---|---|
| Tomcat 11.0 | Java 17 | Jakarta Servlet 6.1 | jakarta.servlet | Phù hợp ứng dụng mới đã sẵn sàng cho Servlet 6.1 và Java 17+ |
| Tomcat 10.1 | Java 11 | Jakarta Servlet 6.0 | jakarta.servlet | Nhánh Jakarta trưởng thành cho ứng dụng cần Servlet 6.0 |
| Tomcat 10.0 | Java 8 | Jakarta Servlet 5.0 | jakarta.servlet | Nhánh cũ đã hết vòng đời hỗ trợ; không chọn cho triển khai mới |
| Tomcat 9.0 | Java 8 | Java Servlet 4.0 | javax.servlet | Dành cho ứng dụng còn phụ thuộc Java EE 8/Servlet 4; cần kế hoạch chuyển đổi |
| Tomcat 8.5 | Java 7 | Java Servlet 3.1 | javax.servlet | Nhánh cũ đã hết vòng đời hỗ trợ; cần nâng cấp |

Theo danh sách nhánh đang được hỗ trợ của Apache Tomcat tại thời điểm biên soạn, các nhánh stable là 11.0.x, 10.1.x và 9.0.x. Dự án đã công bố ngày kết thúc hỗ trợ Tomcat 9.0.x là 31-03-2027; vì vậy, nếu ứng dụng còn cần Servlet 4.0, cần lập kế hoạch nâng cấp hoặc chuyển đổi trước mốc này. Tomcat 10.0.x và 8.5.x đã hết vòng đời hỗ trợ.

Yêu cầu chi tiết có thể thay đổi theo bản vá, cấu hình và tính năng được bật. Trước khi chốt phiên bản, hãy đọc [Which Version?](https://tomcat.apache.org/whichversion.html), [Migration Guide](https://tomcat.apache.org/migration.html) và RUNNING.txt đi kèm đúng bản phát hành trên trang Apache Tomcat. Kiểm tra thêm thông báo end-of-life và chính sách hỗ trợ của tổ chức. Không dùng bảng tóm tắt này thay cho tài liệu của bản phát hành cụ thể.

### Java tối thiểu khác Java được khuyến nghị

Ví dụ, một nhánh Tomcat có thể khởi chạy trên Java 11, nhưng ứng dụng vẫn có thể cần Java 17 do dùng bytecode, API hoặc dependency chỉ có trong Java 17. Ngược lại, chạy Tomcat trên Java mới hơn không bảo đảm ứng dụng cũ hoạt động: API đã bị loại bỏ, hành vi JVM thay đổi, TLS mặc định khác hoặc thư viện cũ có thể không tương thích.

Nên chọn một phiên bản Java đang được nhà cung cấp hỗ trợ và phù hợp với framework, driver, thư viện, hệ điều hành cùng chính sách bảo mật. Đối với production, phải có lịch cập nhật CPU/security patch và một bộ kiểm thử hồi quy trước khi nâng JDK.

## 5. Phân biệt JDK, JRE và phiên bản biên dịch ứng dụng

**JDK (Java Development Kit)** cung cấp runtime cùng compiler và các công cụ phát triển, chẩn đoán. **JRE (Java Runtime Environment)** là môi trường thực thi Java; cách phân phối JRE riêng phụ thuộc nhà cung cấp và phiên bản Java. Từ Java 9 trở đi, mô hình module và các bản phân phối JDK đã thay đổi; không nên giả định mọi nhà cung cấp đều có một gói JRE độc lập như các bản Java cũ.

Tomcat cần một Java runtime để chạy. Việc build ứng dụng cần JDK và bộ công cụ build phù hợp. Production có thể chạy bằng runtime tối giản nếu runtime đó chứa đủ module và công cụ cần thiết; tuy nhiên, khi cần chẩn đoán bằng jcmd, jstack hoặc công cụ JVM khác, hãy xác nhận các công cụ tương ứng có sẵn trong môi trường vận hành.

### Kiểm tra bytecode target

Một ứng dụng được biên dịch bằng JDK mới có thể chạy trên JDK cũ nếu bytecode và API được giới hạn đúng mức tương thích. Ngược lại, nếu class được biên dịch với target mới hơn runtime đang dùng, JVM có thể báo UnsupportedClassVersionError.

Với Maven Compiler Plugin, có thể chỉ định release để đồng bộ ngôn ngữ, bytecode và API nền tảng:

~~~xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
</properties>
~~~

Ví dụ trên đặt target Java 17. Giá trị thực tế phải khớp baseline của dự án và runtime production. Với Gradle, có thể cấu hình Java toolchain và options.release tương ứng; tránh chỉ đặt sourceCompatibility mà quên target bytecode hoặc API được phép sử dụng.

Ngoài bytecode của ứng dụng, hãy kiểm tra bytecode của mọi dependency. Một thư viện mới hơn có thể được biên dịch cho Java cao hơn ứng dụng chính. Công cụ phân tích dependency và kiểm tra class file giúp phát hiện sớm trường hợp này.

## 6. Hiểu thay đổi namespace javax.servlet và jakarta.servlet

Đây là ranh giới tương thích quan trọng nhất khi nâng từ Tomcat 9 lên Tomcat 10 trở lên.

- Tomcat 9 triển khai Servlet 4.0 thuộc hệ sinh thái Java EE 8, dùng package javax.servlet.
- Tomcat 10.0 chuyển sang Jakarta EE 9 và đổi package Servlet thành jakarta.servlet.
- Tomcat 10.1 triển khai Jakarta Servlet 6.0.
- Tomcat 11.0 triển khai Jakarta Servlet 6.1.

Sự thay đổi namespace là thay đổi ở cấp package và binary. Một WAR được biên dịch với javax.servlet thường không thể chỉ đem thả vào Tomcat 10+ rồi mong container tự hiểu. Tương tự, ứng dụng dùng jakarta.servlet không chạy trên Tomcat 9 vì Tomcat 9 không cung cấp namespace đó.

### Ví dụ khác biệt trong mã nguồn

Ứng dụng dùng Servlet API cũ:

~~~java
import javax.servlet.http.HttpServlet;
import javax.servlet.http.HttpServletRequest;
import javax.servlet.http.HttpServletResponse;
~~~

Ứng dụng dùng Jakarta Servlet:

~~~java
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
~~~

Không được thay thế hàng loạt mọi chuỗi javax. Nhiều package Java SE vẫn mang tên javax, chẳng hạn javax.sql, javax.naming, javax.crypto và javax.xml. Chỉ các package thuộc API đã chuyển sang Jakarta mới cần chuyển đổi theo phiên bản tương ứng.

### Những thành phần cần kiểm tra khi chuyển đổi

Một ứng dụng không chỉ có class Servlet. Cần kiểm tra:

- Servlet, Filter, Listener và các annotation liên quan;
- web.xml và các descriptor có khai báo class hoặc schema theo phiên bản cũ;
- framework MVC, thư viện xác thực, upload, session và thư viện tích hợp;
- thư viện cung cấp Servlet API ở compile/test scope;
- JSP, JSTL, EL và các thư viện tag nếu ứng dụng có dùng;
- mã nguồn được sinh tự động, plugin build, test fixture và các WAR phụ thuộc.

Jakarta EE Migration Tool của Apache Tomcat có thể hỗ trợ chuyển đổi một số ứng dụng từ namespace cũ sang namespace mới. Công cụ này là phương tiện hỗ trợ migration, không thay thế việc nâng cấp framework/dependency và chạy kiểm thử. Sau chuyển đổi cần build, deploy, chạy integration test và kiểm tra log thực tế.

### Chọn nhánh Tomcat cho ứng dụng hiện có

Nếu ứng dụng phụ thuộc sâu vào javax.servlet, có thể cần giữ Tomcat 9 trong thời gian chuyển đổi. Tuy nhiên, phải kiểm tra tình trạng hỗ trợ của nhánh đó, thời hạn nâng cấp và các yêu cầu Java của ứng dụng. Nếu ứng dụng đã dùng jakarta.servlet, hãy chọn Tomcat 10.1 hoặc 11 theo Servlet level, Java baseline và framework.

Đừng nâng Tomcat và JDK cùng lúc trong một thay đổi lớn nếu chưa có bộ kiểm thử đủ tốt. Khi có thể, hãy thay đổi từng biến số, ghi lại kết quả và giữ đường rollback có thể thực hiện.

## 7. Kiểm tra tương thích của toàn bộ stack

Kiểm tra riêng Tomcat và Java là chưa đủ. Một triển khai thực tế còn phụ thuộc framework, thư viện, driver, hệ điều hành và các tính năng native.

| Lớp cần kiểm tra | Câu hỏi |
|---|---|
| Hệ điều hành | Phiên bản OS còn được hỗ trợ? Kiến trúc x86_64 hay ARM64 có được gói Java và native library hỗ trợ? |
| Java runtime | Nhà cung cấp, phiên bản, bản vá, kiến trúc và module có phù hợp? |
| Tomcat | Nhánh và patch release có được hỗ trợ? Có tương thích với Java đã chọn? |
| Servlet API | Ứng dụng dùng javax.servlet hay jakarta.servlet? Cần Servlet level nào? |
| Framework | Phiên bản Spring, framework MVC, ORM và thư viện bảo mật hỗ trợ JDK/Tomcat nào? |
| Dependency | Có thư viện yêu cầu bytecode Java cao hơn hoặc Servlet namespace khác không? |
| JDBC driver | Driver tương thích Java, database server và TLS policy hiện tại? |
| TLS/native | Có dùng OpenSSL, APR hoặc native library không? Kiến trúc và ABI có khớp? |
| Build pipeline | JDK build, test và production runtime có cùng baseline được công bố? |
| Vận hành | Log, metrics, health check, service account, quyền file và quy trình patch đã sẵn sàng? |

### Hệ điều hành và kiến trúc CPU

Tomcat chủ yếu là Java nên có thể chạy trên nhiều hệ điều hành có Java runtime phù hợp. Tuy nhiên, các thành phần native, script khởi động, service manager và công cụ giám sát phụ thuộc nền tảng. Nếu dùng APR/native connector, OpenSSL native hoặc agent giám sát native, phải kiểm tra binary đúng hệ điều hành, kiến trúc và ABI.

Không nên giả định image hoặc gói x86_64 sẽ chạy trực tiếp trên ARM64. Kiểm tra manifest đa kiến trúc của image, bản phân phối JDK và native dependency. Với máy chủ Linux, cũng cần xét thư viện hệ thống và chính sách SELinux/AppArmor nếu có.

### TLS và thư viện mật mã

Tomcat có thể dùng TLS thông qua JSSE của Java hoặc cấu hình native dựa trên OpenSSL tùy phiên bản và cách triển khai. Chọn JDK cần xét thuật toán được hỗ trợ, trust store, provider, chính sách cipher và quy định bảo mật của tổ chức. Nếu bật native TLS, cần kiểm tra phiên bản OpenSSL, cách cập nhật và tương thích với Tomcat.

Một cấu hình TLS hoạt động trên máy phát triển có thể thất bại ở production do trust store, chứng chỉ, hostname, quyền đọc private key hoặc khác biệt provider. Hãy kiểm thử handshake và chuỗi chứng chỉ trên đúng môi trường đích.

## 8. Kiểm tra Java mà Tomcat thực sự sử dụng

Một lỗi phổ biến là máy có nhiều JDK cùng lúc. Lệnh java trong terminal có thể trỏ đến Java 21, trong khi Windows Service hoặc systemd unit vẫn khởi chạy Tomcat bằng Java 17. Cần kiểm tra runtime của chính tiến trình Tomcat, không chỉ kiểm tra PATH của tài khoản đăng nhập.

### Kiểm tra trong terminal

Trên Linux hoặc Unix:

~~~bash
java -version
javac -version
which java
echo "$JAVA_HOME"
~~~

Trên Windows PowerShell:

~~~powershell
java -version
javac -version
Get-Command java
$env:JAVA_HOME
~~~

Kết quả cần được đối chiếu:

- java -version cho biết runtime được gọi qua PATH;
- javac -version cho biết compiler có trong JDK được gọi;
- JAVA_HOME nên trỏ đến thư mục gốc của JDK hoặc Java runtime dự kiến;
- Get-Command/which cho biết executable thực tế được shell tìm thấy.

Nếu javac không tồn tại, máy có thể chỉ có runtime hoặc PATH không trỏ đến JDK. Điều đó không nhất thiết ngăn Tomcat chạy, nhưng có thể gây khó khăn khi build hoặc chẩn đoán.

### Kiểm tra phiên bản từ Tomcat

Từ thư mục cài đặt Tomcat, chạy lệnh version:

~~~bash
bin/catalina.sh version
~~~

Trên Windows:

~~~powershell
bin\catalina.bat version
~~~

Thông tin hiển thị thường bao gồm phiên bản Tomcat, phiên bản JVM, hệ điều hành, kiến trúc và các đường dẫn Tomcat. Đây là cách kiểm tra hữu ích vì lệnh được thực hiện qua script của Tomcat và môi trường hiện tại của script.

Lệnh trên vẫn chưa chứng minh service production đang dùng cùng Java. Khi Tomcat chạy như service, hãy kiểm tra cấu hình của service:

- Với systemd, xem unit file và các file EnvironmentFile được nạp; kiểm tra JAVA_HOME, JRE_HOME, CATALINA_HOME, CATALINA_BASE và các biến JVM.
- Với Windows Service, kiểm tra cấu hình Java/JVM trong service wrapper hoặc Tomcat configuration monitor; xác nhận đường dẫn jvm.dll hoặc Java executable mà service đang dùng.
- Với container, kiểm tra image digest, command/entrypoint, biến môi trường và java -version bên trong đúng container đang chạy.
- Với embedded Tomcat, kiểm tra runtime của tiến trình ứng dụng và dependency tree đã đóng gói.

Nếu service đang chạy, có thể dùng công cụ JVM như jcmd -l hoặc lệnh chẩn đoán tương ứng để xác định tiến trình Java. Quyền truy cập và công cụ có sẵn phụ thuộc môi trường. Không kết luận từ một terminal khác tài khoản hoặc khác container.

## 9. Cấu hình JAVA_HOME và các đường dẫn Tomcat

Tomcat dùng script khởi động để tìm Java runtime và xác định thư mục cài đặt. Các biến môi trường phổ biến:

| Biến | Ý nghĩa |
|---|---|
| JAVA_HOME | Đường dẫn đến JDK |
| JRE_HOME | Đường dẫn đến Java runtime nếu cấu hình riêng |
| CATALINA_HOME | Thư mục cài đặt Tomcat, chứa bin, lib và các thành phần dùng chung |
| CATALINA_BASE | Thư mục cấu hình và dữ liệu của một instance Tomcat |
| CATALINA_OPTS | JVM options dành cho tiến trình Tomcat, thường dùng heap, GC và system properties |
| JAVA_OPTS | JVM options được script sử dụng ở các lệnh liên quan; cần hiểu phạm vi áp dụng trước khi đặt |

Khi JAVA_HOME và JRE_HOME cùng tồn tại, script Tomcat có quy tắc ưu tiên riêng để xác định runtime. Để tránh nhầm lẫn, chỉ cấu hình các biến cần thiết và bảo đảm chúng trỏ đến cùng một bản Java đã chọn. Đọc RUNNING.txt của đúng phiên bản Tomcat để biết quy tắc cụ thể.

Ví dụ trên Linux:

~~~bash
export JAVA_HOME=/opt/java/jdk-17
export CATALINA_HOME=/opt/tomcat/apache-tomcat
export CATALINA_BASE=/srv/tomcat/shop-instance
export PATH="$JAVA_HOME/bin:$PATH"
~~~

Ví dụ trên Windows PowerShell cho phiên làm việc hiện tại:

~~~powershell
$env:JAVA_HOME = 'C:\Program Files\Java\jdk-17'
$env:CATALINA_HOME = 'C:\Tomcat\apache-tomcat'
$env:CATALINA_BASE = 'D:\Tomcat\shop-instance'
$env:Path = "$env:JAVA_HOME\bin;$env:Path"
~~~

Đây là ví dụ cấu hình môi trường của một shell. Khi cài Windows Service hoặc systemd service, hãy đặt biến trong cấu hình service tương ứng. Không dựa vào biến môi trường của cửa sổ terminal để kết luận service sẽ nhận cùng giá trị.

### Vì sao tách CATALINA_HOME và CATALINA_BASE?

CATALINA_HOME là nơi chứa bản cài Tomcat. CATALINA_BASE là vùng dữ liệu riêng của một instance, thường chứa conf, logs, temp, webapps và work. Tách hai đường dẫn giúp:

- chạy nhiều instance từ cùng một bản cài mà vẫn có cấu hình và ứng dụng riêng;
- nâng cấp bản cài bằng cách thay CATALINA_HOME theo quy trình có kiểm soát;
- sao lưu cấu hình và dữ liệu instance độc lập với binary;
- giới hạn quyền ghi vào thư mục cài đặt.

Không phải mọi package hệ điều hành đều dùng bố cục giống binary Core. Hãy kiểm tra service unit và tài liệu package trước khi tự đặt lại đường dẫn.

## 10. Quy trình tải và xác minh bản phân phối

Một quy trình tải an toàn cần xác định nguồn và tính toàn vẹn của artifact.

1. Mở trang tải chính thức của Apache Tomcat và chọn đúng nhánh phiên bản cần dùng.
2. Chọn gói binary phù hợp với hệ điều hành và mô hình triển khai.
3. Đọc thông báo phát hành, yêu cầu Java, thay đổi tương thích và cảnh báo bảo mật.
4. Tải file checksum và chữ ký tương ứng nếu dự án cung cấp.
5. Kiểm tra checksum để phát hiện file tải lỗi hoặc không khớp artifact đã công bố.
6. Xác minh chữ ký PGP bằng khóa phát hành đáng tin cậy khi quy trình yêu cầu xác minh nguồn phát hành.
7. Lưu lại phiên bản, nguồn tải, checksum, thời điểm tải và người phê duyệt trong hồ sơ triển khai.

Checksum và chữ ký giải quyết hai mục tiêu khác nhau. Checksum xác nhận file nhận được khớp với giá trị tham chiếu; chữ ký số giúp xác minh artifact được ký bởi khóa phát hành tương ứng. Nếu lấy cả file và checksum từ cùng một nguồn không được xác minh, checksum đơn thuần không bảo đảm nguồn tải là đáng tin cậy.

Không tải Tomcat từ trang chia sẻ file không rõ nguồn, bản repack không có thông tin build hoặc image không rõ người duy trì. Với package hệ điều hành, xác minh repository và chữ ký package theo quy trình của hệ điều hành.

## 11. Quy trình preflight trước khi cài đặt

Trước khi giải nén hoặc cài package, hãy tạo một bản ghi tương thích cho ứng dụng và môi trường đích.

### Bước 1: Ghi nhận yêu cầu của ứng dụng

Thu thập:

- phiên bản Java tối thiểu và phiên bản Java đã kiểm thử;
- phiên bản Tomcat hiện tại nếu đang nâng cấp;
- Servlet namespace: javax.servlet hay jakarta.servlet;
- Servlet API, JSP, EL và JSTL mà ứng dụng sử dụng;
- framework, thư viện bảo mật, JDBC driver và các dependency chính;
- yêu cầu TLS, keystore/truststore, native library và hệ điều hành;
- yêu cầu session, JNDI, file upload, tài nguyên ghi và giới hạn kết nối.

### Bước 2: Chọn nhánh Tomcat

Chọn một nhánh còn được hỗ trợ, đáp ứng Servlet API và Java baseline của ứng dụng. Nếu ứng dụng còn phụ thuộc namespace cũ, lập kế hoạch migration và đánh giá thời gian hỗ trợ còn lại. Nếu xây dựng ứng dụng mới, ưu tiên Jakarta Servlet và nhánh Tomcat được hỗ trợ phù hợp với Java LTS đã chọn.

### Bước 3: Chọn bản Java

Chọn JDK/runtime từ nhà cung cấp được tổ chức chấp thuận. Kiểm tra phiên bản, bản vá, kiến trúc và chính sách hỗ trợ. Đối chiếu Java baseline của Tomcat, framework, driver và toàn bộ dependency.

### Bước 4: Chọn gói phân phối

Chọn binary Core, Windows Service Installer, package hệ điều hành, image hoặc dependency nhúng theo mô hình vận hành. Ghi rõ phiên bản và nguồn artifact, tránh tag mơ hồ hoặc tự động cập nhật không qua kiểm thử.

### Bước 5: Xác minh môi trường

Kiểm tra Java executable, JAVA_HOME, CATALINA_HOME, CATALINA_BASE, quyền thư mục, port, firewall, TLS và tài khoản service. Với container, xác minh image đang chạy và cấu hình volume/secret.

### Bước 6: Thử triển khai

Triển khai WAR thử nghiệm hoặc ứng dụng kiểm tra tối thiểu, khởi động Tomcat, gọi một endpoint và xác nhận access log cùng application log. Kiểm tra startup không có lỗi class loading, Servlet API, bytecode hoặc TLS.

### Bước 7: Ghi nhận và phê duyệt

Lưu lại phiên bản Tomcat, Java vendor/version, artifact checksum hoặc image digest, cấu hình runtime, kết quả test và phương án rollback. Chỉ đưa vào production khi các điều kiện tương thích và vận hành đã được xác minh.

## 12. Một số lỗi tương thích thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Tomcat không khởi động, báo Java version không phù hợp | Runtime thấp hơn mức tối thiểu của Tomcat | Kiểm tra Java của chính service; cài runtime phù hợp và cấu hình lại service |
| UnsupportedClassVersionError | Ứng dụng hoặc dependency được biên dịch cho Java mới hơn runtime | Kiểm tra class file target, compiler release và Java của tiến trình |
| ClassNotFoundException hoặc NoClassDefFoundError cho javax.servlet | WAR cũ chạy trên Tomcat Jakarta hoặc thiếu Servlet API ở classpath kiểm thử | Chọn Tomcat phù hợp hoặc chuyển ứng dụng và dependency sang Jakarta |
| ClassNotFoundException cho jakarta.servlet | Ứng dụng Jakarta chạy trên Tomcat 9 hoặc dependency/API không được cung cấp | Dùng nhánh Tomcat hỗ trợ Jakarta Servlet tương ứng |
| NoSuchMethodError sau khi nâng Tomcat | Dependency hoặc Servlet API bị lệch phiên bản | Kiểm tra dependency tree, loại API container khỏi WAR và đồng bộ phiên bản thư viện |
| Service chạy bằng Java cũ dù terminal hiển thị Java mới | Service wrapper/systemd/container dùng đường dẫn runtime riêng | Kiểm tra cấu hình và tiến trình service; không chỉ sửa PATH của shell |
| Lỗi native library hoặc UnsatisfiedLinkError | Sai kiến trúc, ABI, đường dẫn thư viện hoặc phiên bản native | Kiểm tra OS/CPU, native library, loader path và tính tương thích |
| TLS handshake thất bại sau khi đổi JDK | Khác biệt provider, trust store, thuật toán hoặc chính sách TLS | Kiểm tra chứng chỉ, truststore, cipher/protocol và log handshake |
| Ứng dụng chạy nhưng JSP/JSTL lỗi | JSP/EL/JSTL dependency không tương thích với Servlet/Jakarta level | Kiểm tra phiên bản API và thư viện tag; nâng cấp đồng bộ |
| WAR chạy trên máy cá nhân nhưng không chạy trên production | Khác JDK, biến môi trường, dependency hoặc quyền file | So sánh runtime, cấu hình service, artifact và log giữa hai môi trường |

## 13. Ví dụ lựa chọn cho hai ứng dụng

### Ứng dụng A: WAR cũ dùng javax.servlet

Một ứng dụng nội bộ được biên dịch với Java 8, dùng Servlet 4.0 và nhiều thư viện cũ dựa trên javax.servlet. Nhóm muốn triển khai trên Tomcat độc lập.

Quy trình lựa chọn:

1. Xác nhận ứng dụng thực sự dùng Servlet 4.0 và namespace javax.servlet, không chỉ dựa vào tên file WAR.
2. Kiểm tra framework và mọi dependency có hỗ trợ một JDK mới hơn hay không.
3. Tomcat 9 là nhánh tương thích Servlet 4.0; xác minh Java tối thiểu và patch release của bản Tomcat định triển khai.
4. Đánh giá tình trạng hỗ trợ còn lại của Tomcat 9 và lập kế hoạch chuyển ứng dụng sang Jakarta Servlet.
5. Nếu thời hạn hỗ trợ hoặc chính sách bảo mật không cho phép tiếp tục nhánh cũ, phải thực hiện migration ứng dụng trước khi chọn nhánh Jakarta.

Không nên chỉ nâng Java rồi giữ nguyên toàn bộ thư viện mà không chạy kiểm thử. Cũng không nên đưa WAR javax.servlet lên Tomcat 10/11 mà chưa chuyển đổi.

### Ứng dụng B: Dịch vụ mới dùng Jakarta Servlet

Một dịch vụ mới được biên dịch bằng Java 17, dùng framework hỗ trợ Jakarta Servlet 6.1 và đóng gói trong container image.

Quy trình lựa chọn:

1. Xác nhận framework và dependency tương thích Jakarta Servlet 6.1.
2. Chọn Tomcat 11.0 nếu các thư viện và môi trường đã đáp ứng yêu cầu của nhánh này; nếu framework yêu cầu Servlet 6.0, cân nhắc Tomcat 10.1.
3. Chọn image có Tomcat và Java rõ ràng, pin tag phiên bản cụ thể và lưu digest.
4. Xác minh image cho đúng kiến trúc CPU, user chạy ứng dụng, health check, log ra stdout/stderr và cách cấp secret.
5. Chạy integration test với đúng image sẽ đưa lên môi trường staging, sau đó mới phát hành digest đã kiểm thử.

Hai ví dụ cho thấy lựa chọn Tomcat phải bắt đầu từ hợp đồng tương thích của ứng dụng. Số phiên bản mới nhất tự nó không đủ để quyết định.

## 14. Checklist lựa chọn và kiểm tra

- [ ] Đã xác định standalone, embedded, package hệ điều hành hay container image.
- [ ] Đã xác định nhánh Tomcat và kiểm tra trạng thái hỗ trợ của nhánh.
- [ ] Đã đọc yêu cầu Java của đúng bản phát hành.
- [ ] Đã xác nhận Java runtime thực tế của tiến trình/service.
- [ ] Đã kiểm tra JDK build, bytecode target và Java baseline của dependency.
- [ ] Đã xác nhận Servlet namespace javax hay jakarta và Servlet API level.
- [ ] Đã kiểm tra framework, JSP/EL/JSTL, JDBC driver và thư viện tích hợp.
- [ ] Đã xác nhận hệ điều hành, kiến trúc CPU và native library nếu có.
- [ ] Đã chọn nguồn phân phối đáng tin cậy và xác minh checksum/chữ ký hoặc image digest.
- [ ] Đã kiểm tra JAVA_HOME, CATALINA_HOME, CATALINA_BASE và cấu hình service.
- [ ] Đã xác nhận quyền file, tài khoản chạy, port, TLS và log.
- [ ] Đã thử khởi động, triển khai WAR, gọi endpoint và kiểm tra log.
- [ ] Đã ghi nhận artifact, phiên bản, kết quả kiểm thử và phương án rollback.

## Kết luận

Chọn bản phân phối Tomcat là quyết định về mô hình vận hành, nguồn cung cấp và khả năng cập nhật. Chọn Java là quyết định về runtime, bytecode, framework và dependency. Hai quyết định phải được kiểm tra cùng Servlet namespace và API level mà ứng dụng sử dụng.

Một quy trình tốt bắt đầu bằng việc xác định ứng dụng cần gì, chọn nhánh Tomcat còn được hỗ trợ, đối chiếu Java tối thiểu và dependency, chọn artifact đáng tin cậy, rồi kiểm tra Java mà service thực sự chạy. Khi các bước này được ghi nhận và kiểm thử trên đúng môi trường triển khai, việc cài đặt, nâng cấp và xử lý lỗi tương thích sẽ có cơ sở rõ ràng hơn.
