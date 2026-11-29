# Phân biệt thay đổi cần khởi động lại với thay đổi hỗ trợ nạp lại

Khi vận hành Apache Tomcat, không phải mọi thay đổi cấu hình đều cần khởi động lại toàn bộ tiến trình. Một số thay đổi chỉ có hiệu lực khi ứng dụng web được reload hoặc redeploy; một số thao tác có thể áp dụng ngay qua JMX hoặc cơ chế cấu hình động của ứng dụng; còn các thay đổi gắn với JVM và cấu trúc máy chủ thường cần restart Tomcat.

Phân loại đúng phạm vi thay đổi giúp giảm thời gian gián đoạn, tránh reload không cần thiết và hạn chế rủi ro làm mất request hoặc session. Bài học này phân biệt bốn thao tác: cập nhật runtime, reload một Context, redeploy ứng dụng và restart toàn bộ Tomcat; sau đó đưa ra bảng quyết định và quy trình triển khai an toàn.

## 1. Bốn mức độ áp dụng thay đổi

Trước khi sửa cấu hình, cần xác định thay đổi thuộc phạm vi nào.

| Thao tác | Phạm vi ảnh hưởng | Điều xảy ra |
|---|---|---|
| **Runtime update** | Một thuộc tính hoặc chức năng đang chạy | Thay đổi được áp dụng qua JMX, API quản trị hoặc cơ chế cấu hình động mà không dừng Context hay JVM |
| **Context reload** | Một ứng dụng web | Tomcat dừng và khởi động lại Context, tạo lại classloader và khởi tạo lại các thành phần của ứng dụng |
| **Application redeploy** | Một ứng dụng web và artifact triển khai | Tomcat gỡ ứng dụng cũ rồi triển khai WAR/thư mục hoặc Context descriptor mới |
| **Tomcat restart** | Toàn bộ một instance | Dừng JVM Tomcat rồi khởi chạy lại, nạp lại cấu hình máy chủ, JVM option và toàn bộ ứng dụng |

### 1.1. Runtime update

Runtime update là thay đổi được áp dụng vào đối tượng đang chạy mà không cần restart. Ví dụ:

- Thay mức log của một logger thông qua JMX hoặc API của logging framework.
- Thay feature flag nếu ứng dụng có cơ chế đọc cấu hình động.
- Cập nhật một số thuộc tính connection pool khi implementation của pool hỗ trợ thay đổi lúc chạy.
- Nạp lại cấu hình TLS của một SSLHostConfig thông qua thao tác JMX được phiên bản Tomcat hỗ trợ.

Runtime update phụ thuộc vào thành phần cụ thể. Việc một thuộc tính xuất hiện trong server.xml hoặc được expose dưới dạng JMX attribute không đảm bảo nó có thể thay đổi an toàn khi đang chạy. Cần kiểm tra tài liệu của đúng phiên bản, loại Connector, pool hoặc logging framework.

Một thay đổi qua JMX thường chỉ thay trạng thái trong bộ nhớ. Nếu không cập nhật nguồn cấu hình bền vững, lần restart tiếp theo có thể đưa giá trị cũ trở lại.

### 1.2. Context reload

Context là một ứng dụng web được triển khai trong Tomcat. Reload Context có nghĩa là dừng ứng dụng đó rồi khởi động lại bên trong cùng JVM Tomcat.

Trong quá trình reload, Tomcat thường:

1. Ngừng tiếp nhận request mới cho Context theo quá trình lifecycle.
2. Gọi các callback dừng ứng dụng và giải phóng tài nguyên.
3. Dừng các servlet, filter, listener và thành phần liên quan.
4. Giải phóng classloader cũ của web application.
5. Đọc lại cấu hình ứng dụng và tạo classloader mới.
6. Khởi tạo lại các thành phần ứng dụng rồi đưa Context về trạng thái phục vụ.

Connector, Engine và các Context khác trong cùng instance vẫn chạy. Tuy nhiên, request đang xử lý trong ứng dụng được reload có thể bị gián đoạn; người dùng có thể phải gửi lại request.

Reload phù hợp khi cần đọc lại cấu hình hoặc class của một ứng dụng mà không cần khởi động lại toàn bộ Tomcat. Nó vẫn là một thao tác gián đoạn đối với chính ứng dụng đó.

### 1.3. Application redeploy

Redeploy là triển khai lại ứng dụng. Quá trình này thường bao gồm việc gỡ Context cũ và triển khai artifact mới hoặc Context descriptor mới.

Redeploy thường cần thiết khi thay:

- WAR mới.
- Bộ class hoặc JAR của ứng dụng.
- Cấu trúc thư mục ứng dụng.
- Context descriptor hoặc metadata triển khai.
- Các file được đóng gói trong artifact mà ứng dụng cần đọc khi khởi tạo.

Reload và redeploy có thể trông giống nhau ở góc độ người dùng vì cả hai đều làm ứng dụng ngừng phục vụ trong một khoảng thời gian. Khác biệt chính là nguồn ứng dụng được nạp lại: reload khởi động lại Context hiện tại; redeploy có thể thay cả artifact hoặc cấu hình triển khai.

### 1.4. Tomcat restart

Restart là dừng và khởi chạy lại tiến trình Tomcat. Toàn bộ JVM và cây container được tạo lại.

Restart thường cần khi thay đổi:

- JVM, Java runtime hoặc JVM arguments.
- CATALINA_HOME hoặc thư viện nền tảng của Tomcat.
- Cấu hình cấp Server/Service/Connector/Engine/Host trong server.xml.
- Các thuộc tính chỉ được đọc trong giai đoạn bootstrap.
- Cấu hình khởi động, biến môi trường hoặc đường dẫn mà tiến trình chỉ đọc khi start.

Nếu nhiều ứng dụng cùng nằm trong một instance, restart sẽ ảnh hưởng tất cả ứng dụng trong instance đó. Trong cụm nhiều node, có thể giảm gián đoạn bằng cách restart lần lượt từng node sau khi đưa node ra khỏi load balancer.

## 2. Cấu hình được nạp ở giai đoạn nào?

Tomcat không có một cơ chế duy nhất tự động nạp lại mọi file cấu hình. Mỗi loại cấu hình được đọc ở một thời điểm và bởi một thành phần khác nhau.

Có thể chia thành ba nhóm:

1. **Bootstrap và JVM:** được đọc khi tiến trình khởi chạy.
2. **Server và Context configuration:** được đọc khi Tomcat tạo cây container hoặc tạo ứng dụng web.
3. **Application runtime configuration:** do ứng dụng, thư viện hoặc dịch vụ cấu hình quản lý.

~~~mermaid
flowchart TD
    A["Khởi chạy tiến trình JVM"] --> B["Đọc Java, JVM options, CATALINA_HOME/BASE"]
    B --> C["Bootstrap Tomcat"]
    C --> D["Đọc server.xml và tạo Server/Service/Connector/Engine/Host"]
    D --> E["Triển khai Context"]
    E --> F["Đọc Context descriptor, web.xml, annotations, class và JAR"]
    F --> G["Khởi tạo servlet, filter, listener và resource"]
    G --> H["Ứng dụng phục vụ request"]
    H --> I["Runtime update nếu thành phần hỗ trợ"]
    H --> J["Context reload hoặc redeploy"]
    H --> K["Tomcat restart"]
    I --> H
    J --> E
    K --> A
~~~

Sơ đồ này thể hiện thời điểm đọc cấu hình theo khái niệm. Chi tiết watcher, deployer và khả năng cập nhật runtime phụ thuộc phiên bản Tomcat cùng cấu hình của instance.

### 2.1. Cấu hình JVM và bootstrap

Những thông tin sau thường được xác định trước hoặc trong lúc khởi chạy tiến trình:

- JAVA_HOME, đường dẫn Java executable và phiên bản Java.
- JAVA_OPTS, CATALINA_OPTS và các JVM argument như -Xms, -Xmx, GC option.
- System property truyền bằng -D.
- CATALINA_HOME, CATALINA_BASE và các đường dẫn khởi động.
- Các thư viện nền tảng trong CATALINA_HOME và classpath bootstrap.
- Cấu hình bootstrap như catalina.properties.

Nếu thay đổi file setenv.sh, setenv.bat hoặc biến môi trường của service, tiến trình đang chạy không tự nhận giá trị mới. Cần restart để JVM mới nhận các tham số đó.

### 2.2. Cấu hình cấp Server

conf/server.xml mô tả cây container của một instance: Server, Service, Connector, Engine, Host, Realm, Valve và các thành phần liên quan.

Tomcat đọc file này khi khởi tạo instance. Vì vậy, sửa server.xml trên đĩa không có nghĩa Connector hoặc Host đang chạy tự thay đổi.

Ví dụ thay đổi thường cần restart:

- Đổi port của Connector.
- Thêm hoặc xóa Connector.
- Đổi ProtocolHandler.
- Thay cấu trúc Service hoặc Engine.
- Thay cấu hình Executor được Connector dùng.
- Thay cấu trúc Host hoặc thành phần container chỉ được tạo trong bootstrap.

Một số thuộc tính có thể được cập nhật bằng JMX hoặc setter runtime ở một số phiên bản và thành phần. Khi đó cần phân biệt hai việc: giá trị trong bộ nhớ đã đổi chưa và cấu hình trên đĩa đã được cập nhật chưa. Nếu chỉ thay runtime, lần restart có thể khôi phục giá trị từ server.xml.

### 2.3. Cấu hình mặc định cho web application

Hai file thường gặp ở cấp instance:

- conf/web.xml: deployment descriptor mặc định được áp dụng làm cấu hình nền cho các web application.
- conf/context.xml: cấu hình Context mặc định được dùng khi tạo các Context.

Đây là cấu hình đầu vào cho quá trình tạo ứng dụng. Khi thay đổi các file mặc định này, những Context đã chạy không nhất thiết tự đọc lại ngay. Cần reload hoặc redeploy các Context chịu ảnh hưởng; với nhiều ứng dụng, cần lập danh sách phạm vi áp dụng trước khi thực hiện.

Cách Tomcat phát hiện thay đổi và kích hoạt deploy lại phụ thuộc autoDeploy, cấu hình Host, watched resources và phiên bản. Không nên dựa vào việc sửa file rồi chờ mà không xác minh trạng thái ứng dụng.

### 2.4. Cấu hình riêng của một Context

Một ứng dụng có thể có Context descriptor riêng, thường đặt trong thư mục cấu hình Host, ví dụ:

~~~text
CATALINA_BASE/conf/Catalina/localhost/orders.xml
~~~

Ứng dụng cũng có thể đóng gói Context descriptor trong META-INF/context.xml, tùy cách triển khai.

Các thuộc tính Context thường được đọc khi Context được tạo. Thay đổi descriptor cần Context được tạo lại hoặc redeploy để chắc chắn áp dụng. Nếu Host đang bật cơ chế theo dõi descriptor, Tomcat có thể tự redeploy khi phát hiện thay đổi; nếu không, cần thực hiện có kiểm soát bằng công cụ quản trị hoặc restart phù hợp.

### 2.5. Cấu hình bên trong ứng dụng

Các file sau thuộc phạm vi ứng dụng:

- WEB-INF/web.xml.
- Servlet/filter/listener annotation.
- WEB-INF/classes/.
- WEB-INF/lib/.
- File cấu hình mà ứng dụng đọc trong init() hoặc khi khởi động.
- Cấu hình framework và resource được tạo trong quá trình khởi tạo Context.

Những thành phần này thường được đọc khi ứng dụng được deploy hoặc reload. Nếu thay class hoặc JAR, cần reload/redeploy để classloader mới nạp phiên bản mới. Không thể thay một class đã được JVM nạp rồi kỳ vọng instance đang chạy tự đổi bytecode.

Một số framework có cơ chế refresh riêng cho bean hoặc cấu hình. Khả năng đó là tính năng của framework và ứng dụng; không đồng nghĩa Tomcat tự refresh toàn bộ application context.

## 3. Bảng quyết định: restart, reload hay runtime update?

Bảng sau là hướng dẫn vận hành tổng quát. Luôn kiểm tra tài liệu của phiên bản Tomcat và thành phần thực tế trước khi áp dụng.

| Loại thay đổi | Cách áp dụng thường dùng | Phạm vi |
|---|---|---|
| Java runtime hoặc phiên bản JDK | Restart tiến trình | Toàn instance |
| JAVA_OPTS, CATALINA_OPTS, heap, GC | Restart tiến trình | Toàn instance |
| setenv.sh / setenv.bat | Restart tiến trình | Toàn instance |
| CATALINA_HOME hoặc thư viện Tomcat | Chuyển bộ cài và restart | Các instance dùng bộ cài |
| conf/server.xml | Restart, trừ thuộc tính có hỗ trợ runtime được xác nhận | Toàn instance hoặc thành phần server |
| conf/catalina.properties | Restart | Toàn instance/classloader |
| conf/logging.properties cấp bootstrap | Restart để áp dụng đầy đủ; mức log có thể đổi riêng qua JMX nếu hỗ trợ | Logger/instance |
| Connector port, ProtocolHandler | Restart thường là lựa chọn an toàn | Connector/instance |
| TLS certificate/keystore | Reload SSLHostConfig qua JMX nếu phiên bản hỗ trợ; nếu không thì restart theo hướng dẫn | HTTPS Connector/Host |
| conf/web.xml | Reload/redeploy các Context bị ảnh hưởng | Nhiều ứng dụng |
| conf/context.xml mặc định | Reload/redeploy các Context bị ảnh hưởng | Nhiều ứng dụng |
| Context descriptor riêng | Redeploy hoặc reload Context | Một ứng dụng |
| WEB-INF/web.xml | Reload/redeploy Context | Một ứng dụng |
| Servlet/filter/listener class hoặc annotation | Reload/redeploy Context | Một ứng dụng |
| JAR trong WEB-INF/lib | Redeploy/reload Context | Một ứng dụng |
| File trong WEB-INF/classes | Reload/redeploy; chỉ tự động nếu cơ chế reload được cấu hình | Một ứng dụng |
| WAR mới | Redeploy | Một ứng dụng |
| JSP trong exploded deployment | Có thể được Jasper biên dịch lại theo cấu hình và chế độ hoạt động | Một ứng dụng |
| Static resource trong exploded deployment | Có thể được phục vụ từ file mới; cần xem cache | Tài nguyên ứng dụng |
| Feature flag qua config service | Runtime update nếu ứng dụng hỗ trợ refresh | Chức năng ứng dụng |
| Log level của logger hỗ trợ JMX/API | Runtime update | Logger |
| Connection pool | Runtime update nếu pool hỗ trợ; nếu không reload Context | Resource/ứng dụng |
| Thông tin cấu hình chỉ đọc trong init() | Reload/redeploy Context | Một ứng dụng |

### 3.1. Vì sao không nên coi bảng là quy tắc tuyệt đối?

Cùng một loại thay đổi có thể có cách áp dụng khác nhau theo phiên bản và cách cấu hình. Ví dụ:

- Một thuộc tính Connector có thể có setter JMX nhưng việc đổi giá trị khi đang phục vụ request vẫn cần đánh giá tác động.
- Một pool có thể cho phép tăng giới hạn connection khi chạy, nhưng đổi JDBC driver hoặc cách tạo DataSource có thể cần reload Context.
- File logging của ứng dụng có thể được framework tự theo dõi, trong khi cấu hình JULI cấp bootstrap được đọc theo lifecycle khác.
- Tomcat có thể tự redeploy WAR khi autoDeploy bật, nhưng không vì thế mà mọi thay đổi trong server.xml cũng được áp dụng tự động.

Nếu chưa có bằng chứng rằng thành phần hỗ trợ runtime update an toàn, hãy chọn reload/redeploy hoặc restart theo phạm vi cấu hình được đọc.

## 4. Reload một Context trong Tomcat

### 4.1. Khi nào nên reload?

Reload phù hợp khi:

- Cần đọc lại cấu hình Context hoặc cấu hình ứng dụng.
- Cần nạp lại servlet, filter, listener hoặc class mới.
- Cần tạo lại DataSource hay resource được khởi tạo cùng ứng dụng.
- Cần giải phóng trạng thái ứng dụng bị lỗi mà không restart toàn instance.
- Muốn áp dụng thay đổi trong một web application trong khi các Context khác tiếp tục chạy.

Reload không phù hợp nếu thay đổi liên quan đến JVM, CATALINA_HOME, server.xml hoặc các thành phần bootstrap.

### 4.2. Dùng Tomcat Manager

Nếu ứng dụng Manager được cài và cho phép, có thể dùng giao diện quản trị hoặc text API để reload Context. Ví dụ endpoint text API có dạng:

~~~text
/manager/text/reload?path=/orders
~~~

Trong đó /orders là context path của ứng dụng. Đường dẫn thực tế phụ thuộc cách triển khai; ứng dụng ROOT dùng context path rỗng.

Chỉ người vận hành có quyền phù hợp mới được gọi thao tác này. Không công khai Manager ra Internet; giới hạn truy cập bằng mạng quản trị, xác thực và phân quyền. Trước khi reload, hãy bảo đảm load balancer hoặc gateway có thể ngừng gửi request đến ứng dụng trong thời gian cần thiết.

### 4.3. Reload qua JMX

Tomcat expose nhiều MBean để quan sát và quản lý container. Tùy phiên bản, có thể thao tác trên MBean Context hoặc thành phần tương ứng để reload ứng dụng.

Khi dùng JMX:

- Xác định đúng MBean và operation trong tài liệu của phiên bản đang chạy.
- Xác minh target là Context cần thao tác.
- Bảo vệ JMX bằng xác thực, phân quyền và mạng quản trị.
- Ghi lại thay đổi và kết quả operation.
- Kiểm tra Context đã quay lại trạng thái sẵn sàng sau thao tác.

JMX không phải cơ chế tự động lưu mọi thay đổi về file cấu hình. Nếu thay một attribute runtime, hãy cập nhật nguồn cấu hình chính thức để giá trị không mất sau restart.

### 4.4. reloadable và tự động reload

Tomcat có thuộc tính Context reloadable. Khi bật, Tomcat theo dõi thay đổi trong một số vị trí như WEB-INF/classes và WEB-INF/lib, rồi reload ứng dụng khi phát hiện thay đổi phù hợp.

Thuộc tính này hữu ích trong môi trường phát triển, nhưng có thể tạo overhead do theo dõi file và gây reload ngoài dự kiến. Với production, thường nên triển khai artifact có phiên bản và chủ động kiểm soát thời điểm reload/redeploy.

autoDeploy và deployOnStartup của Host là cơ chế triển khai ứng dụng. Chúng liên quan đến việc Tomcat phát hiện WAR, thư mục ứng dụng hoặc Context descriptor; không nên nhầm chúng với một cơ chế reload tất cả cấu hình của Tomcat.

## 5. Những thay đổi có thể áp dụng động

### 5.1. Thay mức logging

Nếu logger backend hỗ trợ thay mức log lúc chạy, người vận hành có thể nâng một package từ INFO lên DEBUG qua JMX hoặc API của framework mà không reload ứng dụng.

Ví dụ minh họa bằng cấu hình runtime giả định:

~~~text
com.example.orders = DEBUG
org.apache.catalina = INFO
root logger = WARN
~~~

Tên logger và cách thay đổi phụ thuộc hệ thống logging. Sau khi điều tra xong, cần đưa mức log về giá trị phù hợp để tránh tạo quá nhiều log, ảnh hưởng hiệu năng hoặc ghi dữ liệu nhạy cảm.

Nếu muốn mức log được duy trì sau restart, hãy cập nhật file cấu hình hoặc hệ thống quản lý logging làm nguồn chính thức.

### 5.2. Thay feature flag và cấu hình nghiệp vụ

Một ứng dụng có thể đọc feature flag từ database, config server hoặc dịch vụ quản lý cấu hình. Nếu ứng dụng có cơ chế refresh, thay đổi có thể có hiệu lực mà không cần reload Context.

Ví dụ:

- Bật một tính năng cho nhóm người dùng thử nghiệm.
- Thay giới hạn nghiệp vụ được đọc định kỳ.
- Thay endpoint của một dịch vụ downstream nếu client hỗ trợ đổi cấu hình.
- Thay ngưỡng cảnh báo trong hệ thống giám sát.

Đây là năng lực do ứng dụng thiết kế. Nếu ứng dụng chỉ đọc file trong init() hoặc chỉ tạo client một lần khi khởi động, thay file hoặc biến môi trường không làm đối tượng đang chạy tự cập nhật.

### 5.3. Thay cấu hình connection pool

Một số connection pool có MBean hoặc API cho phép điều chỉnh thuộc tính như giới hạn active connection, idle connection hoặc thời gian chờ khi đang chạy.

Trước khi thay đổi, kiểm tra:

- Pool implementation và phiên bản.
- Thuộc tính có hỗ trợ setter runtime không.
- Giá trị mới có hiệu lực ngay hay chỉ áp dụng cho connection tạo sau đó.
- Có cần đóng các connection cũ hay không.
- Mức tải database và tổng giới hạn connection của toàn hệ thống.

Nếu đổi driver, URL kết nối, credential, factory hoặc cấu trúc DataSource, thường cần tạo lại resource; reload Context là cách áp dụng rõ ràng hơn.

### 5.4. Nạp lại TLS certificate

Một số phiên bản Tomcat cung cấp thao tác JMX để reload cấu hình SSLHostConfig của Connector, chẳng hạn operation reloadSslHostConfig hoặc thao tác reload các SSL host config. Khả năng cụ thể phụ thuộc phiên bản và Connector.

Quy trình khái quát:

1. Cài certificate và private key/keystore mới đúng vị trí, quyền truy cập và định dạng.
2. Xác minh certificate chain, hostname, thời hạn và cấu hình keystore.
3. Dùng thao tác reload được phiên bản hỗ trợ hoặc restart theo hướng dẫn.
4. Kiểm tra handshake từ client và certificate thực tế được máy chủ trình bày.
5. Theo dõi log TLS và giữ phương án quay lại certificate trước đó.

Chỉ thay file keystore trên đĩa không bảo đảm Connector đang chạy sẽ tự đọc lại. Không gửi private key hoặc mật khẩu keystore vào log hay lệnh dòng lệnh dễ bị ghi lại.

## 6. JSP và static resource: các trường hợp dễ nhầm

### 6.1. JSP trong exploded deployment

JSP được Jasper dịch thành servlet Java và biên dịch. Trong môi trường phát triển, Jasper có thể kiểm tra timestamp và biên dịch lại JSP khi file thay đổi, tùy cấu hình như development mode và cơ chế kiểm tra.

Điều này không có nghĩa mọi thay đổi trong ứng dụng đều được reload tự động. Thay class Java, JAR hoặc deployment descriptor vẫn cần cơ chế reload/redeploy phù hợp.

Trong production, nên dùng quy trình build và phát hành có kiểm soát; có thể precompile JSP nếu quy trình yêu cầu.

### 6.2. Static resource trong thư mục đã giải nén

Với exploded deployment, file CSS, JavaScript hoặc hình ảnh có thể được đọc từ hệ thống file. Thay file có thể được phản ánh ở request tiếp theo nếu Tomcat và cache không giữ bản cũ.

Cần kiểm tra các lớp cache:

- Cache tài nguyên của Tomcat.
- Cache của reverse proxy hoặc CDN.
- Cache của trình duyệt.
- Cache versioning trong URL hoặc tên file.

Với ứng dụng đóng gói trong WAR, sửa trực tiếp nội dung bên trong file WAR không phải cách triển khai an toàn. Hãy build artifact mới và redeploy.

## 7. Session, request đang chạy và tác động khi reload

Reload/redeploy là thao tác có ảnh hưởng đến người dùng. Trước khi thực hiện, cần hiểu các rủi ro:

- Request đang xử lý có thể thất bại hoặc bị ngắt.
- Kết nối WebSocket hoặc tác vụ async gắn với Context có thể bị đóng.
- Session có thể mất hoặc được khôi phục tùy Manager, cấu hình persistence/replication và khả năng serialize dữ liệu session.
- Các object trong session không serialize được có thể không được giữ qua quá trình dừng hoặc redeploy.
- Thread, executor hoặc connection do ứng dụng tạo nhưng không giải phóng đúng cách có thể giữ classloader cũ và gây memory leak.

Không được mặc định Context reload luôn giữ nguyên session. Hãy thiết kế ứng dụng để session có thể được phục hồi hoặc người dùng có thể đăng nhập lại nếu cần.

Trong hệ thống nhiều node, nên:

1. Đưa node cần thay đổi ra khỏi load balancer hoặc đánh dấu không nhận request mới.
2. Chờ request đang chạy hoàn tất trong giới hạn drain đã định.
3. Thực hiện reload/redeploy hoặc restart node.
4. Kiểm tra health endpoint, log và kết nối downstream.
5. Đưa node trở lại load balancer.
6. Lặp lại với node tiếp theo.

Nếu chỉ có một instance, hãy chọn cửa sổ bảo trì và thông báo phù hợp với mức độ ảnh hưởng.

## 8. Quy trình quyết định trước khi áp dụng thay đổi

Một quy trình ngắn có thể tránh phần lớn lỗi do chọn sai thao tác.

### Bước 1: Xác định nguồn cấu hình

Ghi lại thay đổi nằm ở đâu:

- JVM/service environment.
- CATALINA_HOME.
- CATALINA_BASE/conf/server.xml.
- Cấu hình mặc định trong conf.
- Context descriptor.
- File hoặc artifact trong ứng dụng.
- Cấu hình động của framework hoặc config service.
- JMX attribute hoặc operation.

Không chỉ dựa vào tên file. Cần biết thành phần nào đọc file đó và đọc vào thời điểm nào.

### Bước 2: Xác định thời điểm đọc và phạm vi

Tự hỏi:

- Giá trị chỉ được đọc khi JVM start?
- Giá trị được đọc khi Tomcat tạo Server hoặc Connector?
- Giá trị được đọc khi Context deploy?
- Ứng dụng có cơ chế refresh riêng không?
- Có MBean hoặc API được tài liệu xác nhận hỗ trợ thay đổi runtime không?

Nếu chưa rõ, kiểm tra tài liệu đúng phiên bản hoặc thử nghiệm trên môi trường staging.

### Bước 3: Chọn thao tác nhỏ nhất có thể áp dụng an toàn

- Runtime update nếu có hỗ trợ rõ ràng và đã kiểm thử.
- Context reload nếu chỉ một ứng dụng cần nạp lại cấu hình/class.
- Redeploy nếu artifact hoặc metadata triển khai thay đổi.
- Restart nếu thay đổi gắn với JVM, bootstrap hoặc cấu trúc Server.

Chọn thao tác nhỏ hơn giúp giảm phạm vi ảnh hưởng, nhưng không được bỏ qua tính nhất quán và khả năng rollback.

### Bước 4: Chuẩn bị và thực hiện

Trước khi thay đổi:

- Lưu bản cấu hình hiện tại và phiên bản artifact.
- Kiểm tra cú pháp cấu hình; configtest hỗ trợ phát hiện một số lỗi trong cấu hình Tomcat.
- Ghi nhận health check, log và metric baseline.
- Xác định cách drain traffic và cửa sổ triển khai.
- Chuẩn bị thao tác rollback tương ứng.

Thực hiện đúng Context, Connector hoặc instance đã xác định. Tránh restart toàn bộ cluster khi chỉ cần thay một ứng dụng trên một node.

### Bước 5: Xác minh sau thay đổi

Không kết thúc chỉ vì lệnh reload hoặc restart trả về thành công. Hãy kiểm tra:

1. Tiến trình và Connector còn hoạt động.
2. Context có trạng thái sẵn sàng.
3. Health endpoint trả về kết quả mong đợi.
4. Log không có lỗi deploy, classloading hoặc resource initialization.
5. Request thực tế đi qua đúng phiên bản ứng dụng.
6. TLS certificate, logger, pool hoặc thuộc tính runtime đã nhận giá trị mới.
7. Latency, error rate, CPU, heap và connection pool không xấu đi.

Nếu kết quả không đạt, dừng rollout và thực hiện rollback theo kế hoạch.

## 9. Ví dụ thực tế

### Tình huống A: đổi HTTP port từ 8080 sang 8081

Thay đổi nằm trong conf/server.xml, thuộc tính Connector port.

- File được đọc khi Tomcat khởi tạo Connector.
- Sửa file không tự chuyển socket đang lắng nghe sang cổng mới.
- Cần restart instance hoặc dùng cơ chế thay Connector được phiên bản hỗ trợ và đã kiểm thử.
- Sau khi restart, xác minh cổng mới, firewall, reverse proxy và health check.

### Tình huống B: sửa một servlet class trong ứng dụng orders

Thay đổi nằm trong WEB-INF/classes.

- Class đã nạp trong classloader cũ không tự được thay bằng file class mới.
- Cần reload hoặc redeploy Context orders.
- Context khác trong cùng Tomcat không cần restart nếu không bị ảnh hưởng.
- Kiểm tra class mới được nạp, request trả hành vi mới và log không có lỗi linkage.

### Tình huống C: đổi log level của package nghiệp vụ

Nếu logging framework hỗ trợ thay đổi logger lúc chạy:

- Dùng JMX hoặc API quản trị của framework.
- Không cần reload Context hoặc restart Tomcat.
- Cập nhật cấu hình nguồn để giá trị được duy trì sau restart.
- Đặt lại log level sau khi hoàn tất điều tra.

### Tình huống D: đổi heap từ 1 GB lên 2 GB

Thay đổi nằm trong JVM option, ví dụ -Xmx.

- JVM đã khởi chạy không thể nhận heap maximum mới bằng cách sửa setenv.sh.
- Cần restart tiến trình Tomcat.
- Kiểm tra RAM máy, native memory, số instance, thời gian GC và khả năng khởi động sau thay đổi.
- Nếu chạy nhiều node, có thể restart lần lượt từng node.

### Tình huống E: cập nhật keystore HTTPS

Thay file keystore không đảm bảo Connector đang chạy tự đọc nội dung mới.

- Kiểm tra phiên bản và Connector có hỗ trợ reload SSLHostConfig qua JMX không.
- Nếu có, thực hiện reload theo tài liệu và xác minh certificate bằng TLS handshake.
- Nếu không, lên lịch restart phù hợp.
- Giữ certificate cũ để rollback nếu handshake hoặc chain validation lỗi.

### Tình huống F: thay conf/web.xml mặc định

File này ảnh hưởng đến cấu hình nền của nhiều web application.

- Các Context đang chạy không nhất thiết tự đọc lại.
- Xác định các ứng dụng chịu ảnh hưởng.
- Reload/redeploy các Context đó hoặc restart instance nếu thay đổi có phạm vi rộng và quy trình yêu cầu.
- Kiểm tra servlet, filter và security constraint sau khi áp dụng.

## 10. Các lỗi vận hành thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Sửa server.xml nhưng port không đổi | Chưa restart hoặc thuộc tính không hỗ trợ runtime update | Xác minh cấu hình đang dùng và restart theo kế hoạch |
| Reload Context nhưng class cũ vẫn chạy | Reload nhầm Context, artifact cũ hoặc classloader cũ còn được giữ | Xác minh Context path, WAR và log deploy |
| Thay setenv.sh nhưng heap không đổi | JVM hiện tại không đọc lại biến khởi động | Restart và kiểm tra command line của JVM mới |
| Đổi log level nhưng sau restart bị quay lại | Chỉ đổi trạng thái runtime, chưa cập nhật nguồn cấu hình | Cập nhật file hoặc config service chính thức |
| Keystore mới nhưng client vẫn thấy certificate cũ | Connector chưa reload SSLHostConfig hoặc reload sai Host | Kiểm tra MBean, SNI/Host và certificate thực tế |
| autoDeploy bật nhưng thay đổi không được nhận | Thay đổi không nằm trong watched resource hoặc deployer không phát hiện | Kiểm tra Host config, autoDeploy, resource được theo dõi và log |
| Reload liên tục gây CPU tăng | reloadable hoặc watcher kích hoạt quá thường xuyên | Tắt cơ chế theo dõi không cần thiết, dùng deploy có kiểm soát |
| Reload xong ứng dụng báo lỗi class | Dependency không tương thích hoặc classloader cũ bị giữ | Kiểm tra JAR, thread, ThreadLocal và resource chưa đóng |
| Session bị mất sau deploy | Session persistence/replication không được cấu hình hoặc attribute không serialize | Thiết kế session độc lập và kiểm thử quy trình rollout |

## 11. Bài lab: so sánh restart và reload

Mục tiêu là quan sát sự khác nhau giữa thay đổi trong JVM, thay đổi của Context và thay đổi runtime.

### Bước 1: Chuẩn bị ứng dụng

Triển khai một ứng dụng thử nghiệm có:

- Endpoint /health trả về phiên bản ứng dụng.
- Một servlet ghi log trong init() và destroy().
- Một feature flag được đọc khi ứng dụng khởi tạo.
- Một logger có thể điều chỉnh mức log qua framework nếu hỗ trợ.

Ghi nhận thời điểm startup, Context state, heap và response ban đầu.

### Bước 2: Thay cấu hình ứng dụng

Đổi feature flag trong file mà ứng dụng chỉ đọc khi khởi tạo.

- Gọi endpoint trước reload và ghi lại response.
- Reload Context.
- Gọi endpoint sau reload.
- So sánh log init()/destroy() và response.

Kết quả mong đợi: Context được khởi động lại và đọc giá trị mới; các Context khác vẫn phục vụ.

### Bước 3: Thử runtime update

Nếu ứng dụng có API refresh feature flag, đổi giá trị qua API đó.

- Gọi endpoint trước và sau thay đổi.
- Không reload Context.
- Kiểm tra thời điểm ứng dụng nhận giá trị mới.

Kết quả mong đợi: giá trị thay đổi theo cơ chế refresh do ứng dụng triển khai. Nếu ứng dụng không có cơ chế đó, việc sửa file không tự tạo ra runtime update.

### Bước 4: Thử thay JVM option

Thay -Xmx trong cấu hình khởi động của môi trường lab.

- Ghi nhận heap max hiện tại.
- Chỉ sửa file JVM option và kiểm tra tiến trình đang chạy: giá trị chưa đổi.
- Restart Tomcat.
- Kiểm tra heap max của JVM mới.

Kết quả mong đợi: thay đổi chỉ có hiệu lực sau khi tạo JVM mới.

### Bước 5: Ghi kết quả

Lập bảng cho từng thay đổi:

| Thay đổi | Cơ chế đã dùng | Phạm vi gián đoạn | Kết quả xác minh |
|---|---|---|---|
| Feature flag qua API | Runtime update | Không dừng Context | Giá trị mới được đọc |
| File cấu hình ứng dụng | Context reload | Một Context | init() chạy lại |
| JVM heap option | Tomcat restart | Toàn instance | JVM mới có heap max mới |

Không thực hiện thử nghiệm trên production hoặc dùng dữ liệu thật trong lab.

## 12. Kết quả cần đạt sau bài học

Sau khi hoàn thành bài này, người học cần có thể:

- Phân biệt runtime update, Context reload, application redeploy và Tomcat restart.
- Xác định file cấu hình được đọc ở giai đoạn JVM bootstrap, server startup hay Context deployment.
- Nhận diện thay đổi của JVM, server.xml, Context descriptor và ứng dụng.
- Biết khi nào có thể dùng JMX, Manager hoặc cơ chế refresh của ứng dụng.
- Hiểu giới hạn của autoDeploy, reloadable và các watched resources.
- Đánh giá tác động đến request đang chạy, session, WebSocket và resource.
- Lập kế hoạch áp dụng, xác minh và rollback thay đổi trong một instance hoặc cluster.

Nguyên tắc vận hành là xác định thành phần đọc cấu hình, thời điểm đọc và phạm vi ảnh hưởng trước khi chọn thao tác. Khi một thay đổi được tài liệu xác nhận hỗ trợ runtime update, hãy kiểm tra cả trạng thái trong bộ nhớ và nguồn cấu hình bền vững. Với các thay đổi cần reload hoặc restart, hãy chủ động drain traffic, xác minh sức khỏe sau thao tác và giữ khả năng rollback.

