# Kiểm tra nội dung gói trước khi đưa lên máy chủ

Một file WAR tạo thành công chưa chắc đã sẵn sàng triển khai. Gói có thể thiếu class hoặc thư viện, chứa nhầm phiên bản Servlet API, dùng sai namespace `javax`/`jakarta`, đóng gói cấu hình của môi trường phát triển, để lộ secret, hoặc không tương thích với phiên bản Java và Tomcat ở máy chủ đích. Những lỗi này thường chỉ xuất hiện khi deploy hoặc khi request đầu tiên chạy đến một nhánh chức năng chưa được kiểm thử.

Kiểm tra nội dung gói là bước kiểm soát artifact trước khi đưa vào Tomcat. Mục tiêu là chứng minh file WAR đúng ứng dụng, đúng phiên bản, đủ thành phần cần thiết, không chứa thành phần ngoài ý muốn, tương thích runtime và có thể triển khai, xác minh, rollback một cách có kiểm soát.

Bài học này trình bày cách kiểm tra cấu trúc WAR, deployment descriptor, dependency, Java/Jakarta compatibility, cấu hình và secret, tính toàn vẹn archive, an toàn chuỗi cung ứng, quy trình triển khai và checklist nghiệm thu trước production.

## 1. Vì sao phải kiểm tra artifact trước khi deploy?

WAR là một archive ZIP có cấu trúc dành cho web application. Tomcat có thể giải nén và triển khai WAR, nhưng việc archive hợp lệ chỉ chứng minh định dạng ZIP đọc được. Nó không chứng minh ứng dụng chạy đúng.

Một gói lỗi có thể gây ra nhiều kiểu sự cố:

- Tomcat từ chối deploy vì thiếu class, descriptor lỗi hoặc bytecode không tương thích.
- Context khởi động nhưng một Servlet, Filter hoặc Listener không khởi tạo được.
- Request trả `ClassNotFoundException`, `NoClassDefFoundError` hoặc `NoSuchMethodError` do thiếu hoặc lệch phiên bản thư viện.
- Ứng dụng chạy trên máy build nhưng lỗi trên server do khác Java, Tomcat hoặc Servlet API.
- Gói chứa file cấu hình local, endpoint staging, tài khoản thử nghiệm hoặc secret.
- WAR bị đóng gói nhầm branch, commit, profile hoặc phiên bản.
- Static resource, JSP hoặc migration script bị thiếu.
- WAR được build lại với cùng version nhưng nội dung khác, làm rollback và điều tra không đáng tin cậy.

### 1.1. Kiểm tra package trả lời những câu hỏi nào?

| Nhóm kiểm tra | Câu hỏi cần trả lời |
|---|---|
| Identity | Đây có đúng ứng dụng, commit, version và build cần phát hành không? |
| Structure | WAR có đủ thư mục và file cần thiết không? |
| Descriptor | `web.xml`, metadata và Context config có hợp lệ không? |
| Compatibility | Java, Tomcat, Servlet API và dependency có tương thích không? |
| Dependency | Có thiếu, trùng hoặc đóng gói nhầm thư viện không? |
| Configuration | Có cấu hình đúng môi trường và không chứa secret không? |
| Security | Có file nhạy cảm, thư viện dễ tổn thương hoặc nội dung ngoài ý muốn không? |
| Integrity | Archive có đọc được và checksum có khớp không? |
| Deployment | Context path, quyền file, dung lượng và quy trình deploy có phù hợp không? |
| Recovery | Có thể xác minh phiên bản mới và rollback về artifact trước không? |

### 1.2. Phân biệt build, package và deploy

Ba thao tác này có mục tiêu khác nhau:

1. **Build:** biên dịch source, xử lý resource, chạy kiểm tra và tạo output.
2. **Package:** gom class, dependency, descriptor và web resource thành WAR.
3. **Deploy:** đưa artifact vào Tomcat, để container tạo Context và khởi tạo ứng dụng.

Build thành công không chứng minh package đầy đủ. Package hợp lệ không chứng minh deploy thành công. Deploy thành công cũng chưa chứng minh mọi chức năng nghiệp vụ hoạt động.

Cần kiểm tra artifact đúng file sẽ được đưa lên máy chủ. Không kiểm tra một WAR trong thư mục build rồi lại upload một file khác có cùng tên.

## 2. Cấu trúc chuẩn của một WAR

Một WAR thông thường có cấu trúc như sau:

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
│   │   ├── com/
│   │   │   └── example/
│   │   │       └── orders/
│   │   │           └── OrdersServlet.class
│   │   └── application.properties
│   └── lib/
│       ├── orders-service.jar
│       ├── json-library.jar
│       └── database-driver.jar
└── META-INF/
    └── MANIFEST.MF
~~~

Ý nghĩa các thành phần:

| Đường dẫn | Vai trò | Kiểm tra |
|---|---|---|
| `/` | Static resource có thể được web server phục vụ theo cấu hình ứng dụng | Không để file nội bộ hoặc secret ở đây |
| `WEB-INF/` | Nội dung nội bộ của web application, không được truy cập trực tiếp như tài nguyên public | Kiểm tra descriptor và nội dung đóng gói |
| `WEB-INF/classes/` | Class và resource trên classpath của ứng dụng | Kiểm tra package, class, properties và file cấu hình |
| `WEB-INF/lib/` | JAR dependency của web application | Kiểm tra version, trùng lặp, license và compatibility |
| `WEB-INF/web.xml` | Deployment descriptor của ứng dụng | Kiểm tra schema, Servlet version và mapping |
| `META-INF/` | Metadata của archive, có thể gồm manifest hoặc Context descriptor theo quy ước Tomcat | Kiểm tra nội dung có chủ đích và nguồn gốc |

Không phải WAR nào cũng cần tất cả file trên. Ví dụ, ứng dụng dùng annotation có thể không cần `web.xml`; ứng dụng không có static page có thể không có `index.html`. Hãy đối chiếu với cách build và thiết kế ứng dụng.

### 2.1. Những file tuyệt đối không nên xuất hiện ở vị trí public

Mọi file nằm ở root WAR hoặc thư mục static có khả năng được phục vụ qua HTTP tùy cấu hình. Không đặt ở đó:

- File `.env` chứa credential.
- Private key, keystore có password hoặc bản backup.
- File dump database.
- Source code, file build log hoặc file cấu hình máy phát triển.
- File `.git`, `.svn`, `.idea`, `.vscode`.
- File tạm, bản export hoặc dữ liệu test.
- File cấu hình quản trị có thông tin nội bộ.

`WEB-INF` ngăn truy cập trực tiếp theo cơ chế Servlet, nhưng không phải nơi lưu secret lâu dài một cách mặc định. WAR có thể được tải xuống, sao lưu hoặc mở bởi người có quyền trên máy chủ. Secret nên được cấp từ secret manager hoặc cơ chế cấu hình bảo mật tại runtime.

## 3. Kiểm tra danh sách file trong WAR

Bước đầu tiên là liệt kê toàn bộ entry để biết gói chứa gì.

### 3.1. Dùng công cụ jar

JDK cung cấp lệnh `jar`:

~~~bash
jar tf orders.war
~~~

Lệnh này liệt kê entry trong archive. Có thể lưu danh sách vào file kiểm tra:

~~~bash
jar tf orders.war > war-contents.txt
~~~

So sánh danh sách với cấu trúc mong đợi của ứng dụng và danh sách file được phép phát hành.

### 3.2. Dùng unzip

Trên Linux:

~~~bash
unzip -l orders.war
unzip -t orders.war
~~~

- `unzip -l` liệt kê file và kích thước.
- `unzip -t` kiểm tra archive có thể giải nén và kiểm tra CRC của các entry.

Trên Windows, có thể dùng `jar`, 7-Zip hoặc công cụ ZIP đã được tổ chức phê duyệt. Hãy dùng cùng một artifact để kiểm tra và triển khai.

### 3.3. Kiểm tra các file bắt buộc

Tùy loại ứng dụng, danh sách tối thiểu có thể gồm:

- Servlet class hoặc framework bootstrap class.
- `WEB-INF/web.xml` nếu ứng dụng dùng descriptor.
- `WEB-INF/classes` chứa resource cần thiết.
- Các JAR bắt buộc trong `WEB-INF/lib`.
- JSP, template hoặc static resource.
- Migration script hoặc metadata nếu quy trình triển khai yêu cầu.
- Manifest hoặc build metadata để xác định phiên bản.

Không chỉ kiểm tra sự tồn tại. Hãy kiểm tra file có kích thước hợp lý, đúng tên và đúng phiên bản. Một file rỗng có thể vẫn xuất hiện trong danh sách nhưng không sử dụng được.

### 3.4. Phát hiện file thừa

Các dấu hiệu package bị bẩn:

~~~text
WEB-INF/lib/library-old.jar
WEB-INF/lib/library-new.jar
WEB-INF/classes/application-local.properties
WEB-INF/classes/application-test.properties
WEB-INF/classes/com/example/DebugServlet.class
WEB-INF/classes/dump.sql
.git/config
.idea/workspace.xml
logs/build.log
~~~

Ví dụ trên là các tên minh họa. Một số file profile hoặc debug có thể hợp lệ trong quy trình đặc thù, nhưng phải được cho phép rõ ràng. Không phát hành mọi thứ chỉ vì build tool đã copy chúng vào output.

## 4. Kiểm tra deployment descriptor và metadata

`WEB-INF/web.xml` mô tả các thành phần và hành vi triển khai của web application khi ứng dụng dùng deployment descriptor.

### 4.1. Kiểm tra schema và version

Ví dụ Jakarta Servlet 6.0 trên Tomcat 10.1:

~~~xml
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="https://jakarta.ee/xml/ns/jakartaee https://jakarta.ee/xml/ns/jakartaee/web-app_6_0.xsd"
         version="6.0">

    <display-name>Orders</display-name>

    <welcome-file-list>
        <welcome-file>index.html</welcome-file>
    </welcome-file-list>

</web-app>
~~~

Kiểm tra:

- Namespace XML đúng với Servlet specification.
- Version phù hợp với runtime.
- XML well-formed và không có phần tử sai vị trí.
- `servlet-name` trong mapping khớp khai báo.
- Filter, listener, security constraint và welcome file đúng yêu cầu.
- Init parameter không chứa secret hoặc giá trị của máy phát triển.
- `metadata-complete` có chủ đích, không vô tình tắt annotation scanning.

Tomcat 9 sử dụng Servlet API namespace `javax.servlet`; Tomcat 10 trở lên sử dụng `jakarta.servlet`. Đừng chỉ nhìn số version trong XML để kết luận ứng dụng tương thích; hãy kiểm tra bytecode và dependency thực tế.

### 4.2. Kiểm tra cấu hình annotation

Nếu ứng dụng dùng `@WebServlet`, `@WebFilter`, `@WebListener` hoặc các annotation khác, cần xác nhận:

- Class chứa annotation thực sự có trong WAR.
- Annotation nằm trong package `jakarta.servlet.annotation` hoặc `javax.servlet.annotation` đúng với runtime.
- Annotation scanning không bị vô hiệu hóa ngoài ý muốn.
- Deployment descriptor không ghi đè cấu hình theo cách làm thay đổi mapping.
- Class có thể được load và không phụ thuộc thư viện bị thiếu.

### 4.3. Kiểm tra Context descriptor

Tomcat hỗ trợ Context descriptor riêng, thường được đặt ngoài WAR dưới dạng file XML theo Host, ví dụ:

~~~text
$CATALINA_BASE/conf/Catalina/localhost/orders.xml
~~~

Một số ứng dụng có thể đóng gói `META-INF/context.xml`. Hành vi sử dụng hoặc copy descriptor này phụ thuộc cấu hình Host và chính sách triển khai, vì vậy phải xác minh trên đúng instance.

Kiểm tra descriptor có:

- Đúng Context path hoặc đúng tên file descriptor.
- Resource, DataSource và Environment entry phù hợp.
- Không chứa đường dẫn tuyệt đối của máy build.
- Không trỏ tới file hoặc thư mục không tồn tại trên server.
- Không chứa credential dạng rõ.
- Không thay đổi cấu hình host hoặc quyền truy cập ngoài phạm vi dự kiến.

Không nên đóng gói cấu hình riêng của một máy chủ vào artifact dùng chung cho mọi môi trường nếu deployment pipeline đã quản lý cấu hình bên ngoài.

## 5. Kiểm tra tương thích Java, Tomcat và Servlet API

Một WAR chỉ chạy được khi bytecode và dependency tương thích với runtime.

### 5.1. Đối chiếu Java version

Kiểm tra Java mà Tomcat server thực sự sử dụng, không chỉ Java trên máy developer:

~~~bash
java -version
~~~

Nếu Tomcat chạy như Windows Service, systemd service hoặc container, lệnh trên terminal tương tác có thể trỏ tới một JDK khác. Cần kiểm tra `JAVA_HOME`, service environment và command line của tiến trình đang chạy.

Class file có major version gắn với phiên bản Java. Ví dụ thường gặp:

| Java release | Class file major version |
|---|---:|
| Java 8 | 52 |
| Java 11 | 55 |
| Java 17 | 61 |
| Java 21 | 65 |
| Java 25 | 69 |

Nếu class được biên dịch bằng target mới hơn Java runtime của server hỗ trợ, Tomcat có thể báo `UnsupportedClassVersionError`.

Có thể xem bytecode version bằng:

~~~bash
javap -verbose -classpath WEB-INF/classes com.example.orders.OrdersServlet
~~~

Lệnh này minh họa cho class đã được giải nén. Khi kiểm tra trực tiếp WAR, có thể giải nén vào thư mục tạm trước hoặc dùng công cụ phân tích bytecode phù hợp.

### 5.2. Đối chiếu Tomcat và Servlet specification

Bảng định hướng:

| Runtime | Servlet API chính | Namespace |
|---|---|---|
| Tomcat 9 | Jakarta EE 8 / Servlet 4.0 | `javax.servlet` |
| Tomcat 10.0 | Jakarta EE 9 / Servlet 5.0 | `jakarta.servlet` |
| Tomcat 10.1 | Jakarta EE 10 / Servlet 6.0 | `jakarta.servlet` |
| Tomcat 11 | Jakarta EE 11 / Servlet 6.1 | `jakarta.servlet` |

Kiểm tra chính xác theo phiên bản Tomcat được tổ chức hỗ trợ. Một ứng dụng compile với Servlet API mới hơn runtime sẽ có thể gặp lỗi class hoặc method không tồn tại.

### 5.3. Không đóng gói Servlet API vào WEB-INF/lib

Servlet API là API do Tomcat cung cấp. Trong Maven, dependency thường cần scope `provided`:

~~~xml
<dependency>
    <groupId>jakarta.servlet</groupId>
    <artifactId>jakarta.servlet-api</artifactId>
    <version>6.0.0</version>
    <scope>provided</scope>
</dependency>
~~~

Với Tomcat 9 và ứng dụng dùng `javax`, tọa độ dependency khác. Hãy chọn version tương ứng với target runtime.

Nếu đóng gói nhầm Servlet API vào `WEB-INF/lib`, ứng dụng có thể tạo xung đột classloading hoặc vi phạm ranh giới giữa API container và thư viện ứng dụng. Kiểm tra WAR để chắc rằng không có JAR `servlet-api`, `jakarta.servlet-api` hoặc API container tương tự bị đưa vào ngoài ý muốn.

## 6. Kiểm tra dependency trong WEB-INF/lib

Thư mục `WEB-INF/lib` chứa thư viện mà web application cần tại runtime. Đây là nơi thường phát sinh lỗi do thiếu, trùng hoặc lệch version.

### 6.1. Kiểm tra dependency bắt buộc

Tạo danh sách dependency runtime từ build report hoặc dependency lock/report. So sánh với JAR thực tế trong WAR:

- Thư viện JSON/XML.
- JDBC driver nếu ứng dụng tự đóng gói driver.
- HTTP client.
- Logging bridge hoặc adapter nếu kiến trúc yêu cầu.
- Framework runtime.
- Thư viện nghiệp vụ nội bộ.
- Các module được đóng gói từ project nhiều module.

Không dựa vào dependency tree của IDE. WAR có thể được tạo bằng profile hoặc task khác với cấu hình IDE.

### 6.2. Phát hiện JAR trùng lặp

Các tình huống thường gặp:

- Hai version của cùng một thư viện cùng nằm trong `WEB-INF/lib`.
- Một thư viện được copy cả vào `WEB-INF/classes` và `WEB-INF/lib`.
- JAR chứa class trùng với class trong ứng dụng.
- Nhiều thư viện kéo theo các version khác nhau của cùng dependency bắc cầu.
- Đóng gói thư viện do Tomcat đã cung cấp hoặc do một shared library cung cấp.

Ví dụ:

~~~text
WEB-INF/lib/
├── jackson-core-2.15.jar
├── jackson-core-2.17.jar
├── commons-logging-1.2.jar
└── jcl-over-slf4j-2.0.jar
~~~

Có hai version Jackson trong cùng ứng dụng là dấu hiệu cần điều tra. `commons-logging` cùng bridge có thể hợp lệ trong một số kiến trúc, nhưng phải xác định routing log có đúng và không tạo vòng lặp hay không.

### 6.3. Tìm class trùng trong nhiều JAR

Có thể liệt kê nội dung từng JAR bằng:

~~~bash
jar tf WEB-INF/lib/example.jar
~~~

Sau khi giải nén WAR vào thư mục tạm, dùng công cụ phân tích dependency để tìm class trùng và thư viện có quan hệ xung đột.

Không phải mọi JAR cùng tên đều là cùng binary. Hãy so sánh version, checksum và nội dung manifest. Ngược lại, hai JAR tên khác nhau vẫn có thể chứa cùng class.

### 6.4. Kiểm tra thư viện thuộc container

Tomcat có các thư viện nội bộ và API mà ứng dụng không nên tự đóng gói vào WAR. Không đưa `catalina.jar`, `tomcat-util.jar` hoặc các implementation nội bộ của Tomcat vào `WEB-INF/lib` trừ khi có yêu cầu rất đặc biệt đã được kiểm chứng.

Ứng dụng nên compile theo API công khai phù hợp và để Tomcat cung cấp implementation. Phụ thuộc trực tiếp vào class nội bộ có thể khiến ứng dụng chỉ chạy trên một phiên bản cụ thể và dễ hỏng khi nâng cấp.

### 6.5. Kiểm tra Service Provider và META-INF/services

Một số thư viện đăng ký implementation bằng file:

~~~text
META-INF/services/<fully-qualified-interface-name>
~~~

Khi đóng gói nhiều JAR, build tool có thể làm mất hoặc ghi đè file service descriptor nếu quá trình shading/fat-jar merge không đúng. Kiểm tra các provider cần thiết, đặc biệt với logging, JDBC driver, serializer, crypto provider và framework extension.

Không phải mọi WAR cần tự merge service file; hãy kiểm tra theo dependency thực tế và cách build.

## 7. Kiểm tra cấu hình môi trường và secret

Artifact nên có cấu trúc nhất quán giữa dev, staging và production. Các giá trị thay đổi theo môi trường nên được cấp tại runtime.

### 7.1. Những cấu hình thường cần kiểm tra

| Nhóm | Ví dụ | Cách quản lý |
|---|---|---|
| Database | JDBC URL, pool size, timeout | JNDI Resource hoặc secret/config injection |
| HTTP service | Base URL, connect/read timeout | Environment-specific configuration |
| Logging | Log level, log path | Logging config và runtime policy |
| Feature flag | Bật/tắt tính năng | Config service hoặc cấu hình được quản lý |
| File storage | Upload path, temp path | Đường dẫn do môi trường cấp |
| TLS | Keystore path, truststore, certificate | Secret store hoặc mount có quyền hạn |
| Session | Cookie, timeout, persistence | Tomcat/app configuration |
| Security | OAuth issuer, client ID, key reference | Secret manager và config an toàn |

### 7.2. Tìm secret bị đóng gói nhầm

Kiểm tra nội dung có các dấu hiệu:

- Password, API token, private key.
- JDBC URL có username/password.
- OAuth client secret.
- Cloud access key.
- Keystore/truststore chứa private key.
- File `.env`, `credentials.json`, `application-local.yml`.
- Backup hoặc dump chứa dữ liệu thật.

Quét secret tự động là cần thiết nhưng không bảo đảm phát hiện hết. Kết hợp scan với review các file cấu hình và kiểm tra danh sách file. Nếu phát hiện credential đã được đưa vào artifact hoặc repository, cần coi credential đó có nguy cơ bị lộ và xử lý theo quy trình rotation của tổ chức.

### 7.3. Không đưa cấu hình máy build vào WAR

Ví dụ cấu hình không nên phát hành:

~~~properties
db.url=jdbc:postgresql://localhost:5432/orders_dev
db.username=developer
db.password=local-password
upload.path=C:/Users/developer/tmp/uploads
service.url=http://localhost:8081/mock
~~~

Các giá trị trên chỉ là ví dụ minh họa. Dùng biến môi trường, JNDI Resource, mounted configuration hoặc secret manager để cung cấp giá trị theo từng môi trường.

Nếu framework đóng gói nhiều file profile vào WAR, cần kiểm tra profile nào được kích hoạt và liệu file chứa secret có bị copy vào artifact hay không. Chỉ đặt tên file là `application-prod.properties` không làm nội dung tự động an toàn.

## 8. Kiểm tra tài nguyên web, JSP và upload

Một WAR có thể có class đầy đủ nhưng thiếu tài nguyên mà ứng dụng dùng ở runtime.

### 8.1. Static resource

Kiểm tra:

- CSS, JavaScript, hình ảnh, font và favicon.
- Đường dẫn tương đối và context path.
- Tên file có phân biệt hoa/thường trên Linux hay không.
- Resource có bị loại khỏi package bởi cấu hình build không.
- Manifest hoặc cache-busting hash có khớp giữa HTML và file static không.

Một ứng dụng chạy trên Windows có thể vô tình dùng đường dẫn sai chữ hoa/thường mà vẫn hoạt động. Khi triển khai trên Linux, request có thể trả 404.

### 8.2. JSP và template

Nếu ứng dụng sử dụng JSP:

- Kiểm tra JSP nằm đúng vị trí và có được copy vào WAR.
- Kiểm tra tag library và dependency liên quan.
- Kiểm tra encoding của file.
- Kiểm tra include path và đường dẫn resource.
- Nếu precompile JSP, xác minh class sinh ra tương thích với runtime và không thiếu metadata.

JSP có thể được Jasper biên dịch khi cần. Việc WAR chứa JSP không chứng minh mọi JSP compile thành công. Có thể thêm bước compile/precompile hoặc smoke test các view quan trọng trong pipeline.

### 8.3. Upload và file runtime

Không nên đóng gói dữ liệu upload hoặc file runtime vào WAR. Những dữ liệu này cần nằm ở storage riêng có quyền truy cập phù hợp.

Kiểm tra:

- `location` cho multipart temp file.
- Upload directory tồn tại và writable bởi tài khoản Tomcat.
- Disk quota và giới hạn kích thước.
- File tạm được dọn dẹp.
- Đường dẫn không trỏ vào source tree hoặc thư mục deploy có thể bị ghi đè khi redeploy.
- Không dùng tên file từ client làm đường dẫn trực tiếp.

## 9. Kiểm tra bảo mật của nội dung package

Kiểm tra bảo mật cần xem cả file và cách chúng được triển khai.

### 9.1. File và thư mục nhạy cảm

Loại khỏi WAR nếu không phải thành phần phát hành có chủ đích:

~~~text
.git/
.svn/
.idea/
.vscode/
target/
build/
tmp/
logs/
*.log
*.bak
*.orig
*.swp
*.dump
.env
id_rsa
*.p12
*.jks
~~~

Không dùng danh sách này như bộ lọc mù quáng: có ứng dụng hợp lệ cần một số file cùng phần mở rộng. Hãy duy trì allowlist/denylist có review và kiểm tra nội dung thực tế.

### 9.2. Kiểm tra file public

Tất cả file ở web root cần được coi là có thể công khai. Kiểm tra:

- Source map có chứa source code hoặc đường dẫn nội bộ không.
- File JSON có chứa dữ liệu test hoặc cấu hình bí mật không.
- Backup, debug endpoint hoặc admin page có bị copy vào không.
- Directory listing có được vô tình bật ở ứng dụng hoặc web server không.
- File upload mẫu có chứa dữ liệu thật không.

`WEB-INF` và `META-INF` có quy tắc truy cập đặc biệt của web application, nhưng không được xem là kho bí mật. Người có quyền tải artifact vẫn có thể đọc chúng.

### 9.3. Kiểm tra thư viện và license

Trước khi phát hành:

- Sinh Software Bill of Materials (SBOM) nếu pipeline hỗ trợ.
- Quét lỗ hổng dependency.
- Kiểm tra thư viện hết hỗ trợ hoặc version có CVE liên quan.
- Xem xét license và nghĩa vụ phân phối.
- Lưu kết quả scan cùng build record.
- Đảm bảo dependency được lấy từ registry tin cậy và checksum/provenance phù hợp.

Không kết luận package an toàn chỉ vì vulnerability scanner không báo lỗi. Scanner có thể thiếu dữ liệu, không hiểu cấu hình runtime hoặc bỏ qua code tự viết.

## 10. Kiểm tra tính toàn vẹn và danh tính artifact

Trước khi deploy, cần chứng minh artifact trên máy phát hành chính là artifact đã được kiểm tra.

### 10.1. Gắn version và build identity

Artifact nên có metadata nhận diện:

- Tên ứng dụng.
- Version phát hành.
- Git commit hoặc source revision.
- Build number.
- Thời điểm build.
- Java/toolchain version.
- Profile hoặc build variant.
- Digest của artifact.

Có thể ghi thông tin build vào `META-INF/MANIFEST.MF` hoặc file metadata riêng không chứa secret:

~~~text
Manifest-Version: 1.0
Implementation-Title: Orders Web Application
Implementation-Version: 2.4.0
Build-Revision: 8f31c2a
Build-Jdk-Spec: 21
~~~

Đây là ví dụ minh họa; các trường custom cần thống nhất với pipeline và cách đọc metadata. Không dựa vào `Implementation-Version` đơn lẻ nếu nó không gắn với source revision cụ thể.

### 10.2. Tính checksum

Dùng SHA-256 để nhận diện chính xác file:

~~~bash
sha256sum orders.war
~~~

Trên Windows PowerShell:

~~~powershell
Get-FileHash .\orders.war -Algorithm SHA256
~~~

Lưu checksum trong release record. Sau khi upload hoặc copy lên máy chủ, tính lại checksum và so sánh. Tên file giống nhau không chứng minh nội dung giống nhau.

### 10.3. Build reproducible

Nếu cùng source revision, dependency và build environment mà mỗi lần build tạo WAR khác nhau, cần tìm nguyên nhân như timestamp, file không ổn định, dependency không pin version hoặc build script lấy nội dung từ máy local.

Reproducible build giúp:

- Xác minh artifact.
- Điều tra khác biệt giữa các lần phát hành.
- Tái tạo release khi cần.
- Giảm rủi ro một artifact không rõ nguồn gốc được đưa vào production.

Không rebuild một artifact đã được phê duyệt ngay trước deploy nếu không có lý do và quy trình xác minh lại. Hãy promote đúng artifact đã kiểm tra qua các môi trường.

## 11. Kiểm tra tên file WAR và Context path

Tomcat có thể suy ra Context path từ tên WAR khi deploy theo quy tắc Host. Ví dụ:

| Tên artifact | Context path thường suy ra |
|---|---|
| `orders.war` | `/orders` |
| `ROOT.war` | `/` |
| `admin-console.war` | `/admin-console` |
| `orders##002.war` | `/orders` với parallel deployment version `002` |

Cách đặt tên và deploy còn phụ thuộc Host, Context descriptor và quy tắc versioning của Tomcat. Hãy xác nhận đường dẫn ứng dụng thực tế, tránh deploy nhầm thành Context mới song song với Context cũ.

Kiểm tra:

- Tên WAR đúng với release plan.
- Context path không xung đột ứng dụng hiện tại.
- `ROOT.war` chỉ được dùng khi chủ đích thay root application.
- Parallel deployment version được dùng có chủ ý và session routing phù hợp.
- Context descriptor bên ngoài có tên và path khớp.
- Reverse proxy route đến đúng context.

## 12. Kiểm tra quyền file và điều kiện máy chủ đích

Một WAR hợp lệ vẫn có thể deploy lỗi nếu Tomcat không đọc được file hoặc không ghi được thư mục runtime.

### 12.1. Quyền đọc và ghi

Kiểm tra:

- Tài khoản chạy Tomcat có quyền đọc WAR.
- Tomcat có quyền tạo và ghi vào `CATALINA_BASE/webapps` nếu Host dùng thư mục này.
- Thư mục `work`, `temp` và log có quyền phù hợp.
- Upload path và external config path có quyền đúng.
- Không chạy Tomcat bằng tài khoản quản trị cao hơn mức cần thiết.
- Không để WAR hoặc thư mục deploy writable bởi người dùng không có quyền phát hành.

### 12.2. Dung lượng và file system

Kiểm tra dung lượng cho:

- WAR gốc.
- Thư mục exploded deployment.
- JSP compiled output.
- Temporary upload.
- Log và heap dump theo chính sách.
- Bản release cũ phục vụ rollback.

Nếu file system đầy trong lúc giải nén hoặc compile JSP, Context có thể deploy một phần hoặc lỗi khi khởi tạo. Theo dõi cả inode trên Linux, không chỉ dung lượng byte.

### 12.3. Exploded deployment và autoDeploy

Tomcat có thể triển khai WAR thành thư mục exploded. Cấu hình Host như `unpackWARs`, `autoDeploy` và `deployOnStartup` ảnh hưởng cách phát hiện và triển khai artifact.

Trước khi deploy:

- Xác định Host đang dùng `unpackWARs` hay chạy trực tiếp từ WAR.
- Xác định `autoDeploy` và watcher có thể kích hoạt deploy lại khi file thay đổi hay không.
- Không copy WAR khi upload chưa hoàn tất vào thư mục đang được autoDeploy theo dõi.
- Dùng tên tạm và thao tác rename nguyên tử nếu quy trình triển khai hỗ trợ.
- Tránh chỉnh sửa thủ công file trong exploded directory khi WAR là nguồn artifact chính.

## 13. Quy trình kiểm tra tự động trước khi phát hành

Có thể đưa các bước sau vào CI/CD pipeline.

~~~mermaid
flowchart TD
    A["Build WAR"] --> B["Ghi build identity"]
    B --> C["Kiểm tra archive integrity"]
    C --> D["Liệt kê và đối chiếu file"]
    D --> E["Validate descriptor và namespace"]
    E --> F["Kiểm tra Java/Tomcat compatibility"]
    F --> G["Dependency, duplicate class và SBOM"]
    G --> H["Secret scan và security scan"]
    H --> I["Tính SHA-256 và lưu release record"]
    I --> J["Deploy staging"]
    J --> K["Smoke test và log review"]
    K --> L{"Đạt tiêu chí?"}
    L -->|Có| M["Promote cùng artifact"]
    L -->|Không| N["Chặn phát hành và lưu bằng chứng"]
~~~

### 13.1. Các cổng kiểm tra nên có

| Gate | Điều kiện PASS | Khi FAIL |
|---|---|---|
| Archive | WAR đọc được, CRC hợp lệ | Dừng pipeline |
| Structure | Có đủ entry theo manifest kỳ vọng | Dừng và điều tra build |
| Descriptor | XML/schema hợp lệ, mapping đúng | Dừng pipeline |
| Runtime compatibility | Java/Tomcat/Servlet API đúng target | Dừng pipeline |
| Dependency | Không thiếu/trùng dependency ngoài allowlist | Dừng hoặc yêu cầu review |
| Secret scan | Không phát hiện secret chưa được xử lý | Chặn phát hành và xử lý rotation nếu cần |
| Security scan | Không có finding vượt policy | Chặn hoặc yêu cầu exception có phê duyệt |
| Identity | Version, commit và checksum được lưu | Không promote artifact |
| Staging | Deploy và smoke test đạt | Không promote production |

Một số finding có thể cần đánh giá thủ công. Nếu có exception, phải ghi rõ phạm vi, lý do, người chịu trách nhiệm và thời hạn xem xét.

## 14. Kiểm tra WAR bằng lệnh thực tế

Ví dụ một chuỗi kiểm tra thủ công trên Linux:

~~~bash
# 1. Kiểm tra archive
unzip -t orders.war

# 2. Liệt kê nội dung
jar tf orders.war > war-contents.txt

# 3. Kiểm tra các entry quan trọng
grep -E 'WEB-INF/web.xml|WEB-INF/classes|WEB-INF/lib|META-INF/MANIFEST.MF' war-contents.txt

# 4. Tính checksum
sha256sum orders.war

# 5. Giải nén vào thư mục kiểm tra riêng
mkdir -p /tmp/orders-war-inspect
unzip -q orders.war -d /tmp/orders-war-inspect

# 6. Liệt kê thư viện runtime
find /tmp/orders-war-inspect/WEB-INF/lib -maxdepth 1 -type f -name '*.jar' -print
~~~

Ví dụ PowerShell trên Windows:

~~~powershell
$war = ".\orders.war"
$inspect = ".\orders-war-inspect"

Get-FileHash $war -Algorithm SHA256
jar tf $war
New-Item -ItemType Directory -Force $inspect
Push-Location $inspect
jar xf ..\orders.war
Get-ChildItem .\WEB-INF\lib -Filter *.jar
Pop-Location
~~~

Các lệnh này là ví dụ. Hãy dùng thư mục tạm riêng, làm sạch sau khi kiểm tra theo chính sách và tránh giải nén artifact không tin cậy vào thư mục có quyền thực thi hoặc chứa dữ liệu quan trọng.

## 15. Kiểm tra trên staging trước khi production

Staging cần gần production về Java, Tomcat, cấu hình Connector, Context, JNDI resource, proxy và dependency.

### 15.1. Triển khai đúng artifact

- Upload đúng WAR đã được scan và ký nhận checksum.
- Xác minh checksum sau khi copy.
- Dùng đúng Context path.
- Kiểm tra log deploy và trạng thái Context.
- Xác minh các resource JNDI, file mount và permission.
- Không rebuild lại WAR riêng cho staging nếu mục tiêu là kiểm tra artifact production sẽ dùng.

### 15.2. Smoke test sau deploy

Kiểm tra tối thiểu:

- Health/readiness endpoint.
- Trang hoặc endpoint chính.
- Đăng nhập và phân quyền.
- Truy cập database.
- Gọi một dependency HTTP quan trọng.
- Static resource và JSP/template.
- Upload/download nếu ứng dụng hỗ trợ.
- Session và cookie.
- Logging và trace ID.
- Error handling khi dependency không khả dụng.

Smoke test nên dùng dữ liệu kiểm thử và không tạo giao dịch production ngoài ý muốn.

### 15.3. Xem log và metric

Sau deploy, kiểm tra:

- Catalina log và application log.
- Lỗi classloading hoặc dependency.
- Cảnh báo deployment descriptor.
- JSP compilation error.
- JNDI lookup failure.
- Connection pool initialization.
- Context startup time.
- HTTP 4xx/5xx, latency và thread pool saturation.

Tomcat báo Context đã start không đồng nghĩa mọi luồng nghiệp vụ đều đã chạy thành công. Phải thực hiện smoke test và kiểm tra metric.

## 16. Triển khai an toàn và rollback

### 16.1. Giữ nguyên artifact đã phê duyệt

Mỗi release nên lưu:

- WAR chính xác.
- SHA-256.
- Source revision.
- Build metadata.
- SBOM và kết quả scan.
- Kết quả staging test.
- Release note và cấu hình tương ứng.
- Artifact trước đó dùng cho rollback.

Không ghi đè artifact cũ bằng file khác có cùng tên mà không lưu checksum và lịch sử.

### 16.2. Quy trình rollback

Nếu smoke test hoặc metric sau deploy không đạt:

1. Ngừng rollout sang node tiếp theo.
2. Đưa node lỗi ra khỏi load balancer nếu cần.
3. Ghi nhận log, metric và checksum của artifact đang chạy.
4. Khôi phục artifact đã được xác nhận trước đó.
5. Deploy lại theo quy trình của môi trường.
6. Xác minh Context, health check và nghiệp vụ cơ bản.
7. Đánh giá migration database có tương thích ngược hay cần thao tác riêng.
8. Chỉ đưa node trở lại nhận traffic sau khi xác minh.

Rollback WAR không tự động rollback database schema, message format, cache hoặc dữ liệu đã ghi. Migration cần có chiến lược tương thích tiến/lùi và kế hoạch phục hồi riêng.

## 17. Các lỗi thường gặp khi kiểm tra package

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Tomcat báo `UnsupportedClassVersionError` | Bytecode được build cho Java mới hơn runtime | Đối chiếu target Java và Java service thực tế |
| `ClassNotFoundException` | Thiếu JAR hoặc class không được đóng gói | Kiểm tra dependency runtime và WAR contents |
| `NoSuchMethodError` | Thư viện runtime khác version lúc compile | Tìm JAR trùng và so sánh dependency tree |
| `NoClassDefFoundError: javax/servlet/...` trên Tomcat 10+ | Ứng dụng còn dùng namespace cũ | Chuyển sang Jakarta API hoặc dùng runtime tương thích |
| Servlet API class conflict | WAR đóng gói Servlet API | Đặt API ở scope provided và loại JAR khỏi WAR |
| Context deploy nhưng request trả 404 | Mapping, Context path hoặc resource thiếu | Kiểm tra web.xml, annotation, tên WAR và log |
| JSP compile lỗi | Taglib hoặc dependency thiếu, JSP không tương thích | Kiểm tra Jasper log, tag library và runtime |
| JNDI lookup thất bại | Resource chưa được cấu hình trên server hoặc tên lookup sai | Đối chiếu Context Resource và resource-ref |
| App chạy local nhưng lỗi trên Linux | Khác biệt hoa/thường hoặc đường dẫn tuyệt đối | Kiểm tra entry và external config path |
| WAR có secret | Profile local hoặc file cấu hình bị copy | Chặn phát hành, loại file và rotation credential |
| Deploy ngẫu nhiên dùng nhầm version | Copy nhầm WAR hoặc autoDeploy bắt file chưa upload xong | Xác minh checksum, dùng atomic promotion |
| Rollback không khôi phục nghiệp vụ | Database migration hoặc dữ liệu không tương thích | Dùng migration tương thích và kế hoạch phục hồi dữ liệu |

## 18. Bài lab: audit một WAR trước khi deploy

Mục tiêu là thực hiện một vòng kiểm tra có thể lặp lại và lưu bằng chứng.

### Bước 1: Chuẩn bị artifact

Build một WAR thử nghiệm và ghi nhận:

- Tên file.
- Version ứng dụng.
- Git commit.
- Java target.
- Phiên bản Tomcat dự kiến.
- SHA-256.

Không dùng WAR chứa dữ liệu thật hoặc secret.

### Bước 2: Kiểm tra archive và cấu trúc

1. Chạy `unzip -t` hoặc công cụ tương đương.
2. Liệt kê nội dung bằng `jar tf`.
3. Kiểm tra `WEB-INF/classes` và `WEB-INF/lib`.
4. Xác nhận static resource, JSP và descriptor cần thiết có mặt.
5. Tìm file `.env`, `.git`, log, dump, key và cấu hình local.

### Bước 3: Kiểm tra descriptor và compatibility

1. Đọc `WEB-INF/web.xml`.
2. Xác định Servlet namespace và version.
3. Kiểm tra bytecode target Java.
4. Kiểm tra Servlet API không bị đóng gói trong `WEB-INF/lib`.
5. So sánh các dependency runtime với manifest kỳ vọng.

### Bước 4: Kiểm tra cấu hình và bảo mật

1. Scan secret.
2. Scan dependency vulnerability.
3. Tạo hoặc kiểm tra SBOM.
4. Xác minh không có private key và credential.
5. Xác minh file public không chứa source/config nội bộ.

### Bước 5: Deploy staging

1. Copy đúng artifact và so sánh SHA-256.
2. Deploy lên Tomcat có version phù hợp.
3. Kiểm tra Context startup và log.
4. Chạy smoke test.
5. Ghi metric và kết quả test.

### Bước 6: Lập biên bản kiểm tra

| Hạng mục | Kết quả | Bằng chứng |
|---|---|---|
| Archive integrity | PASS/FAIL | Output unzip test |
| WAR structure | PASS/FAIL | war-contents.txt |
| Descriptor | PASS/FAIL | web.xml/schema validation |
| Java/Tomcat compatibility | PASS/FAIL | Runtime version và class major |
| Dependencies | PASS/FAIL | Dependency report/SBOM |
| Secret/security scan | PASS/FAIL | Scan report |
| Artifact identity | PASS/FAIL | Commit, version, SHA-256 |
| Staging deploy | PASS/FAIL | Tomcat log và Context state |
| Smoke test | PASS/FAIL | Test report |
| Rollback artifact | PASS/FAIL | Artifact cũ và checksum |

Chỉ promote khi các gate bắt buộc đều đạt hoặc có exception được ghi nhận theo quy trình phát hành.

## 19. Checklist cuối cùng trước khi đưa WAR lên máy chủ

### Artifact và cấu trúc

- [ ] Đúng ứng dụng, version, commit và build profile.
- [ ] WAR đọc được và archive integrity pass.
- [ ] Cấu trúc `WEB-INF`, `WEB-INF/classes`, `WEB-INF/lib` hợp lệ.
- [ ] Static resource, JSP, template và file runtime cần thiết có mặt.
- [ ] Không có file build, log, backup hoặc source control ngoài ý muốn.

### Compatibility và dependency

- [ ] Java runtime trên server đáp ứng bytecode target.
- [ ] Tomcat và Servlet specification phù hợp.
- [ ] Namespace `javax`/`jakarta` đúng.
- [ ] Servlet API không bị đóng gói vào WAR.
- [ ] Không có dependency thiếu, JAR trùng hoặc class conflict chưa được xử lý.
- [ ] Service provider descriptor và logging bridge đúng.

### Configuration và security

- [ ] Descriptor và annotation metadata hợp lệ.
- [ ] Context path và resource config đúng.
- [ ] Không có password, token, private key hoặc file `.env`.
- [ ] Cấu hình môi trường được cấp từ nguồn runtime được quản lý.
- [ ] File public không chứa dữ liệu nội bộ.
- [ ] Dependency và license đã được kiểm tra theo policy.

### Release và vận hành

- [ ] SHA-256 được lưu và xác minh sau khi copy.
- [ ] Đã deploy cùng artifact lên staging.
- [ ] Health check, smoke test và log review đạt.
- [ ] Quyền file, dung lượng và đường dẫn runtime phù hợp.
- [ ] Artifact cũ và checksum rollback sẵn sàng.
- [ ] Database migration và khả năng tương thích ngược đã được đánh giá.

## 20. Kết quả cần đạt sau bài học

Sau khi hoàn thành bài này, người học cần có thể:

- Giải thích cấu trúc WAR và vai trò của các thư mục quan trọng.
- Liệt kê và kiểm tra nội dung archive bằng `jar`, `unzip` hoặc công cụ tương đương.
- Xác thực deployment descriptor, annotation metadata và Context descriptor.
- Đối chiếu Java, Tomcat, Servlet API và namespace `javax`/`jakarta`.
- Phát hiện dependency thiếu, trùng version, class conflict và service provider bị mất.
- Phát hiện cấu hình local, secret, file nhạy cảm và nội dung không nên phát hành.
- Kiểm tra checksum, build identity và nguồn gốc artifact.
- Triển khai thử trên staging, chạy smoke test và đánh giá log/metric.
- Chuẩn bị artifact rollback và nhận diện rủi ro database migration.
- Tạo checklist audit package có thể lặp lại trong CI/CD.

Một WAR sẵn sàng phát hành khi nội dung, nguồn gốc, compatibility, cấu hình, bảo mật và khả năng phục hồi đều đã được xác minh trên đúng artifact. Hãy giữ lại bằng chứng kiểm tra cùng checksum để mọi môi trường triển khai đều sử dụng đúng gói đã được phê duyệt.

