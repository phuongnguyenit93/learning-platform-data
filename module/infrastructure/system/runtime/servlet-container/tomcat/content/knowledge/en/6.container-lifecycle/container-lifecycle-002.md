# Quan hệ vòng đời giữa Server, Service, Engine, Host và Context

Tomcat quản lý một instance thông qua các thành phần có quan hệ cha-con và cùng tham gia vòng đời khởi tạo, khởi động, dừng và giải phóng tài nguyên. Năm thành phần thường gặp là **Server**, **Service**, **Engine**, **Host** và **Context**. Hiểu quan hệ giữa chúng giúp đọc đúng cấu hình server.xml, biết một thay đổi tác động đến phạm vi nào và xác định vị trí cần kiểm tra khi Tomcat hoặc một web application không khởi động được.

Có hai góc nhìn cần phân biệt. Góc nhìn cấu hình cho biết thành phần nào chứa hoặc quản lý thành phần nào. Góc nhìn xử lý request cho biết request đi qua Connector, Engine, Host, Context rồi đến servlet. Hai góc nhìn có liên quan nhưng không trùng nhau: **Connector nằm trong Service cùng cấp cấu hình với Engine; Service nhóm Connector với Engine chứ không phải một Container định tuyến URL.**

## 1. Bức tranh tổng thể

Một cấu trúc Tomcat phổ biến có thể mô tả như sau:

~~~text
Server
  |
  +-- Service: Catalina
        |
        +-- Connector: HTTP/1.1 :8080
        |
        +-- Connector: HTTPS :8443
        |
        +-- Engine: Catalina
              |
              +-- Host: localhost
              |     |
              |     +-- Context: / (ROOT)
              |     +-- Context: /shop
              |     +-- Context: /admin
              |
              +-- Host: app.example.com
                    |
                    +-- Context: /portal
                    +-- Context: /api
~~~

Trong cấu trúc này:

- **Server** đại diện cho toàn bộ Tomcat server instance trong tiến trình JVM.
- **Service** gom một Engine với một hoặc nhiều Connector. Các Connector của Service chuyển request vào cùng Engine.
- **Engine** là Container cấp cao nhất trong cây xử lý web request của Service.
- **Host** đại diện cho một virtual host, tức một nhóm ứng dụng được chọn theo tên host của request.
- **Context** đại diện cho một web application, thường được triển khai từ thư mục ứng dụng hoặc file WAR.

Engine, Host và Context đều thuộc mô hình Container. Chúng có thể chứa Container con và cùng tham gia định tuyến request. Server và Service là thành phần quản lý vòng đời ở lớp cao hơn, không phải cấp URL mapping.

Một Context thường chứa các Wrapper đại diện cho servlet. Wrapper không nằm trong năm cấp được nêu ở đề bài, nhưng giúp hoàn thiện đường đi: Context chọn Wrapper phù hợp với servlet mapping, sau đó Wrapper quản lý servlet tương ứng.

## 2. Server: vòng đời của toàn bộ Tomcat instance

Server là đối tượng gốc trong cấu hình Tomcat. Trong cấu hình tiêu chuẩn, nó được khai báo bằng phần tử Server ở cấp cao nhất của server.xml và chứa một hoặc nhiều Service.

Server chịu trách nhiệm quản lý vòng đời các Service. Khi Server được khởi tạo, nó khởi tạo các Service trực thuộc; khi bắt đầu chạy, nó khởi động các Service; khi dừng, nó điều phối việc dừng các Service và giải phóng tài nguyên liên quan.

Các trách nhiệm thường thấy của Server gồm:

- Là điểm gốc của cấu hình Tomcat trong một JVM.
- Quản lý tập hợp Service.
- Điều phối init, start, stop và destroy xuống các Service.
- Quản lý cơ chế chờ lệnh shutdown nếu cấu hình sử dụng shutdown port.
- Phát các lifecycle event ở phạm vi Server và quản lý các listener gắn với vòng đời của nó.

Ví dụ phần tử Server trong server.xml:

~~~xml
<Server port="8005" shutdown="SHUTDOWN">
    <!-- Một hoặc nhiều Service -->
</Server>
~~~

Port 8005 trong ví dụ là shutdown port của cấu hình mẫu, không phải cổng HTTP của ứng dụng. Lệnh shutdown được gửi đến cổng này để yêu cầu Tomcat dừng theo cơ chế cấu hình. Trong production, cần giới hạn quyền truy cập hoặc vô hiệu hóa shutdown port theo yêu cầu triển khai; không để một cổng quản trị như vậy mở cho mạng không tin cậy.

Nếu Server không khởi tạo được, lỗi có thể khiến toàn bộ Tomcat instance không thể chạy. Nếu chỉ một Context gặp lỗi khi triển khai, phạm vi ảnh hưởng thường hẹp hơn: các ứng dụng khác trong cùng Host hoặc Service có thể vẫn hoạt động, tùy nguyên nhân và cấu hình.

## 3. Service: nhóm Engine với các Connector

Service là lớp kết nối giữa giao tiếp mạng và mô hình Container. Một Service chứa:

- Một Engine để xử lý request ở phía Container.
- Một hoặc nhiều Connector tiếp nhận các giao thức/kết nối khác nhau và đưa request đến Engine đó.

Ví dụ một Service có thể có HTTP Connector ở cổng 8080 và HTTPS Connector ở cổng 8443. Cả hai Connector dùng chung Engine, Host và các Context phía sau. Điều này cho phép cùng một ứng dụng được truy cập qua nhiều cổng hoặc giao thức, tùy chính sách triển khai.

Service không phải là một Container và không có URL mapping riêng. Nó tổ chức các thành phần cùng thuộc một cấu hình xử lý request. Trong Tomcat tiêu chuẩn, một Service có một Engine; muốn có nhiều nhóm Engine độc lập thường cấu hình nhiều Service trong cùng Server.

Ví dụ cấu trúc:

~~~xml
<Service name="Catalina">
    <Connector port="8080"
               protocol="HTTP/1.1"
               connectionTimeout="20000"
               redirectPort="8443" />

    <Connector port="8443"
               protocol="org.apache.coyote.http11.Http11NioProtocol"
               SSLEnabled="true">
        <!-- TLS configuration phù hợp phiên bản Tomcat -->
    </Connector>

    <Engine name="Catalina" defaultHost="localhost">
        <!-- Host và Context -->
    </Engine>
</Service>
~~~

Đoạn XML chỉ minh họa quan hệ cấu trúc; phần TLS được lược bỏ và cần cấu hình đầy đủ theo phiên bản Tomcat, chứng chỉ và chính sách bảo mật thực tế. Connector là phần tử con của Service, không nằm bên trong Engine.

Service giúp phân biệt lỗi ở lớp nhận kết nối với lỗi trong cây ứng dụng. Nếu HTTP Connector không bind được cổng, có thể do cổng đang bị chiếm hoặc cấu hình protocol sai. Nếu Connector nhận request nhưng ứng dụng ở một Host không được chọn, cần kiểm tra Engine và Host thay vì chỉ kiểm tra cổng.

## 4. Engine: Container gốc định tuyến theo Host

Engine là Container cấp cao nhất trong cây Container của một Service. Connector của Service chuyển request đến Engine. Engine đọc thông tin host trong request, chọn Host phù hợp và chuyển request xuống Host đó.

Engine thường có thuộc tính defaultHost. Nếu tên host của request không khớp một Host được cấu hình, Engine có thể dùng defaultHost theo quy tắc của Tomcat. Vì vậy, cấu hình defaultHost cần trỏ đến Host hợp lệ.

Ví dụ:

~~~xml
<Engine name="Catalina" defaultHost="localhost">
    <Host name="localhost" appBase="webapps" />
    <Host name="app.example.com" appBase="apps" />
</Engine>
~~~

Engine có thể chứa các Valve ở cấp Engine để xử lý request ở phạm vi rộng, ví dụ ghi log hoặc áp dụng một chính sách chung. Engine cũng tham gia vòng đời của các Host con. Khi Engine khởi động, nó khởi động các Container con theo cơ chế lifecycle của Tomcat; khi dừng, nó điều phối việc dừng cây con.

Engine thường là điểm thích hợp để đặt cấu hình dùng chung cho nhiều Host trong cùng Service. Tuy nhiên, thay đổi ở Engine có thể ảnh hưởng tất cả ứng dụng bên dưới, vì vậy cần đánh giá phạm vi tác động trước khi triển khai.

## 5. Host: virtual host và nhóm ứng dụng

Host đại diện cho một virtual host trong Tomcat. Nó cho phép một Engine phục vụ nhiều tên miền hoặc hostname khác nhau. Engine chọn Host dựa trên tên host trong request HTTP, sau đó Host định tuyến đến Context tương ứng.

Ví dụ, cùng một Tomcat có thể phục vụ:

- **shop.example.com** với các ứng dụng cửa hàng.
- **admin.example.com** với ứng dụng quản trị.
- **api.example.com** với các API.

Mỗi Host có thể có appBase riêng, nơi Tomcat tìm các ứng dụng được triển khai. HostConfig là một lifecycle listener quan trọng thường được dùng để triển khai ứng dụng từ appBase khi Host khởi động và theo dõi việc triển khai tự động nếu được bật.

Ví dụ:

~~~xml
<Host name="shop.example.com"
      appBase="webapps-shop"
      unpackWARs="true"
      autoDeploy="true">
</Host>
~~~

Các thuộc tính thường gặp:

- **name:** tên host mà Engine dùng để đối chiếu với request.
- **appBase:** thư mục chứa các web application được triển khai cho Host.
- **unpackWARs:** có giải nén WAR khi triển khai hay không.
- **autoDeploy:** có theo dõi thay đổi ứng dụng khi Tomcat đang chạy hay không; hành vi cụ thể phụ thuộc cấu hình Host và deployer.
- **deployOnStartup:** có triển khai ứng dụng khi Host khởi động hay không.

Không nên bật autoDeploy hoặc reloadable một cách tùy tiện trong production. Theo dõi file và tự reload có thể tạo tải I/O, thay đổi ứng dụng ngoài quy trình release hoặc gây gián đoạn khi có file được cập nhật không đồng bộ.

Host cũng có thể chứa Valve và listener. Cấu hình ở Host có thể tác động mọi Context thuộc Host đó, chẳng hạn access log theo virtual host hoặc cơ chế triển khai ứng dụng.

## 6. Context: vòng đời của một web application

Context đại diện cho một web application. Đây là cấp mà cấu hình triển khai, classloader, tài nguyên, session, ServletContext và servlet của ứng dụng được quản lý.

Một Context thường có:

- **Context path:** tiền tố URL để truy cập ứng dụng.
- **DocBase:** thư mục hoặc WAR chứa nội dung ứng dụng.
- **Web application classloader:** nạp lớp của ứng dụng và các thư viện đi kèm.
- **ServletContext:** môi trường chia sẻ thông tin và tài nguyên trong phạm vi ứng dụng.
- **Manager và session:** quản lý session của ứng dụng theo cấu hình.
- **Pipeline và Valve:** xử lý ở phạm vi Context trước khi request tới servlet.
- **Các Wrapper:** đại diện cho servlet được ánh xạ trong ứng dụng.

Ví dụ về quan hệ Context:

~~~xml
<Host name="localhost" appBase="webapps">
    <Context path="/inventory"
             docBase="/srv/tomcat-apps/inventory"
             reloadable="false" />
</Host>
~~~

Đây là ví dụ giải thích thuộc tính, không phải khuyến nghị đặt mọi Context trực tiếp trong server.xml. Với triển khai thông thường, Tomcat khuyến nghị quản lý Context qua file context descriptor riêng dưới conf/Catalina/localhost hoặc qua cấu trúc ứng dụng; tránh chỉnh server.xml cho từng ứng dụng nếu không cần thiết. Quy tắc đặt tên file descriptor, path và docBase cần tuân theo phiên bản Tomcat đang dùng.

Context path xác định tiền tố URL. Ví dụ Context có path /inventory sẽ nhận URL bắt đầu bằng /inventory. Ứng dụng ROOT có context path rỗng và được truy cập trực tiếp từ root của Host.

Khi Context khởi động, Tomcat thiết lập môi trường web application, khởi tạo các thành phần cần thiết, gọi lifecycle listener của ServletContext và nạp các servlet được cấu hình load-on-startup. Servlet không có load-on-startup có thể được nạp khi request đầu tiên yêu cầu nó. Vì vậy Context ở trạng thái STARTED không nhất thiết có nghĩa mọi servlet đã được khởi tạo trước request đầu tiên.

## 7. Cây cấu hình và đường đi của request

Quan hệ vòng đời và quan hệ xử lý request có liên hệ trực tiếp. Tuy nhiên, khi đọc cấu hình cần nhớ Connector không phải Container con của Engine.

~~~mermaid
flowchart TB
    S["Server"] --> SV["Service"]
    SV --> C1["Connector HTTP"]
    SV --> C2["Connector HTTPS"]
    SV --> E["Engine"]
    E --> H1["Host: shop.example.com"]
    E --> H2["Host: admin.example.com"]
    H1 --> X1["Context: /"]
    H1 --> X2["Context: /catalog"]
    H2 --> X3["Context: /console"]
~~~

Đường đi request có thể mô tả riêng:

~~~mermaid
flowchart LR
    R["HTTP request"] --> C["Connector"]
    C --> E["Engine"]
    E --> H["Host"]
    H --> X["Context"]
    X --> W["Wrapper / Servlet"]
    W --> A["Application logic"]
~~~

Các bước chính:

1. Connector nhận kết nối và phân tích request theo protocol.
2. Connector chuyển request đến Engine của Service.
3. Engine chọn Host theo hostname, hoặc defaultHost nếu phù hợp.
4. Host chọn Context dựa trên context path.
5. Context chọn Wrapper theo servlet mapping.
6. Servlet thực thi và gọi các thành phần nghiệp vụ cần thiết.

Ví dụ client gửi:

~~~http
GET /catalog/items/42 HTTP/1.1
Host: shop.example.com
~~~

Nếu Engine có Host shop.example.com và Host đó có Context /catalog, request được đưa đến ứng dụng tương ứng. Context sau đó ánh xạ phần đường dẫn còn lại đến servlet/controller theo cấu hình ứng dụng. Nếu Host hoặc Context không khớp, request có thể nhận 404 hoặc được xử lý bởi default host tùy cấu hình.

## 8. Trình tự vòng đời: init, start, stop và destroy

Các thành phần Tomcat triển khai mô hình Lifecycle. LifecycleBase cung cấp cơ chế quản lý trạng thái và phát lifecycle event; các lớp cụ thể như StandardServer, StandardService và các Container triển khai công việc tương ứng ở từng cấp.

Có thể hình dung vòng đời tổng quát:

~~~text
NEW
  |
  v
INITIALIZED
  |
  v
STARTING_PREP -> STARTING -> STARTED
                              |
                              v
STOPPING_PREP -> STOPPING -> STOPPED
                              |
                              v
DESTROYING -> DESTROYED

Một lỗi lifecycle có thể đưa thành phần vào trạng thái FAILED.
~~~

Tên trạng thái cụ thể và các chuyển tiếp trung gian phụ thuộc Lifecycle implementation. Đây là mô hình khái quát để hiểu thứ tự công việc, không phải cam kết mọi thành phần đều phát cùng tập event theo một thứ tự giống hệt nhau.

### 8.1. Khởi tạo (init)

Ở giai đoạn init, Tomcat chuẩn bị các đối tượng và tài nguyên cần thiết nhưng chưa nhận traffic như một server đã khởi động hoàn chỉnh.

Trình tự khái quát:

1. Server khởi tạo các Service.
2. Service khởi tạo Engine và các Connector.
3. Engine, Host và Context khởi tạo các thành phần Container con theo quan hệ lifecycle.
4. Các thành phần kiểm tra cấu hình, chuẩn bị pipeline, listener và tài nguyên cần thiết.

Một lỗi cấu hình XML, class không tìm thấy hoặc tài nguyên không truy cập được có thể làm một thành phần init thất bại. Hãy tìm exception đầu tiên trong log khởi động, vì các lỗi sau có thể chỉ là hệ quả.

### 8.2. Khởi động (start)

Khi Server start, nó điều phối start xuống các Service. Service khởi động Engine và sau đó khởi động các Connector theo cơ chế của StandardService. Engine tiếp tục khởi động Host; Host khởi động hoặc triển khai các Context; Context thiết lập môi trường web application.

Trình tự khái quát:

1. Server chuyển sang quá trình STARTING và yêu cầu các Service start.
2. Service start Engine để cây Container sẵn sàng xử lý request.
3. Engine start các Host; Host triển khai và start các Context.
4. Context chạy các bước cấu hình ứng dụng, gọi ServletContextListener và nạp các servlet có load-on-startup.
5. Service start Connector để tiếp nhận kết nối theo cấu hình.
6. Khi các thành phần cần thiết đã sẵn sàng, trạng thái lifecycle chuyển sang STARTED.

Thứ tự chính xác của listener và công việc nội bộ phụ thuộc phiên bản, HostConfig, ContextConfig và cấu hình triển khai. Điểm cần nhớ về kiến trúc là Service phối hợp Engine với Connector; Engine/Host/Context quản lý cây web application.

Không nên chỉ dựa vào thông báo “Tomcat started” để kết luận mọi ứng dụng đều khỏe. Một Context có thể triển khai lỗi trong khi tiến trình Tomcat vẫn chạy; readiness check nên kiểm tra các ứng dụng và dependency quan trọng theo yêu cầu hệ thống.

### 8.3. Dừng (stop)

Khi Server nhận yêu cầu shutdown, nó điều phối stop đến các Service. Service ngừng tiếp nhận request mới qua các Connector và dừng cây Engine/Container theo quy trình của phiên bản Tomcat.

Ở cấp web application, Context dừng các thành phần của ứng dụng. Các callback như ServletContextListener.contextDestroyed và Servlet.destroy được gọi theo hợp đồng tương ứng khi thành phần đã được khởi tạo. Tài nguyên ứng dụng cần được đóng đúng cách: executor do ứng dụng tạo, scheduler, connection, file handle và thread riêng.

Một quy trình dừng tốt cần:

- Ngừng hoặc hạn chế nhận request mới.
- Cho các request đang xử lý có thời gian hoàn tất trong giới hạn graceful shutdown được cấu hình.
- Dừng Context và giải phóng tài nguyên ứng dụng.
- Dừng Connector, Engine và các thành phần còn lại.
- Ghi log trạng thái dừng để có thể xác nhận hoàn tất.

Không nên giả định mọi request đang chạy đều chắc chắn được hoàn tất khi shutdown. Nếu timeout của service manager hoặc container ngắn hơn thời gian xử lý request, tiến trình có thể bị kill trước khi hoàn tất. Ứng dụng nên xử lý shutdown hook/lifecycle callback nhanh, có giới hạn và không bắt đầu công việc nền mới khi đang dừng.

### 8.4. Giải phóng (destroy)

Destroy giải phóng tài nguyên và trạng thái cấu hình của các thành phần sau khi đã dừng. Server điều phối destroy xuống Service; Service giải phóng Engine và Connector; cây Container giải phóng Host, Context và các thành phần con.

Destroy khác stop ở mục đích:

- Stop đưa thành phần ra khỏi trạng thái hoạt động.
- Destroy giải phóng tài nguyên gắn với vòng đời của đối tượng.

Một đối tượng đã destroy thường không được tái sử dụng như thể chưa từng khởi tạo. Khi cần khởi chạy lại, cách thông thường là dùng lifecycle transition được hỗ trợ hoặc tạo lại instance theo quy trình quản lý của Tomcat.

## 9. Lifecycle event và listener

Tomcat phát các lifecycle event để thành phần khác có thể phản ứng khi một đối tượng được init, start, stop hoặc destroy. Các listener có thể gắn với Server, Service, Engine, Host hoặc Context tùy loại listener và phạm vi cấu hình.

Một số nhóm event thường gặp trong mô hình Lifecycle:

- before_init và after_init.
- before_start, start và after_start.
- before_stop, stop và after_stop.
- before_destroy và after_destroy.
- periodic cho công việc định kỳ ở một số Container.

Tên event cụ thể và thời điểm phát phải đối chiếu với Lifecycle API của phiên bản Tomcat. Không nên xây logic ứng dụng dựa trên giả định rằng mọi listener ở mọi cấp sẽ nhận mọi event.

Ở cấp ứng dụng web, Servlet API có các callback riêng:

- ServletContextListener.contextInitialized khi web application khởi tạo.
- ServletContextListener.contextDestroyed khi web application dừng.
- Servlet.init khi servlet được khởi tạo.
- Servlet.destroy khi servlet được hủy.

Các callback này thuộc vòng đời web application và servlet; chúng không đồng nghĩa với toàn bộ vòng đời Server. Ví dụ, reload một Context có thể gọi lại callback của ứng dụng đó trong khi Server và Service vẫn hoạt động.

## 10. Phạm vi tác động khi restart hoặc reload

Hiểu cây thành phần giúp chọn thao tác có phạm vi nhỏ nhất phù hợp với sự cố.

| Thao tác | Phạm vi thường bị tác động | Ví dụ tình huống |
|---|---|---|
| Restart toàn Server/Tomcat process | Tất cả Service, Connector, Engine, Host và Context trong JVM | Nâng JDK, thay cấu hình cấp Server hoặc xử lý lỗi tiến trình |
| Restart một Service theo cơ chế quản trị hỗ trợ | Engine và các Connector thuộc Service đó | Tách nhóm endpoint/giao thức trong cấu hình nhiều Service |
| Restart/reload một Context | Một web application | Triển khai bản WAR mới hoặc cập nhật cấu hình riêng ứng dụng |
| Reload một Host hoặc thay đổi cấu hình Host | Các Context thuộc Host có thể bị ảnh hưởng | Thay appBase hoặc cấu hình virtual host |
| Thay cấu hình Connector | Kết nối đi qua Connector đó | Cổng, TLS, protocol hoặc giới hạn kết nối |

Không phải mọi thao tác reload đều được hỗ trợ qua cùng một giao diện quản trị hoặc đều không gián đoạn. Cách triển khai và mức độ an toàn phụ thuộc phiên bản Tomcat, loại cấu hình, trạng thái request và công cụ điều phối. Thay đổi server.xml thường cần restart Tomcat để áp dụng chắc chắn; thay đổi ứng dụng có thể được Host deployer hoặc Manager xử lý theo cấu hình.

Reload Context có thể tạo lại classloader ứng dụng, đóng session hoặc làm gián đoạn request đang chạy. Nếu ứng dụng tạo thread, ThreadLocal, JDBC driver hoặc tài nguyên static mà không giải phóng, reload lặp lại có thể gây classloader leak và giữ lại bộ nhớ.

## 11. Chẩn đoán lỗi theo cấp lifecycle

Khi Tomcat không hoạt động như mong đợi, hãy xác định thành phần đầu tiên không đạt trạng thái mong muốn:

| Triệu chứng | Cấp cần kiểm tra trước | Bằng chứng |
|---|---|---|
| JVM chạy nhưng Tomcat không start | Server / cấu hình gốc | catalina log, parse server.xml, exception khi init |
| Service không start | Service, Engine hoặc Connector | connector bind error, Engine init/start failure |
| Cổng không lắng nghe | Connector | port conflict, bind address, protocol và TLS |
| Host không được chọn | Engine / Host | Host name, defaultHost, request Host header |
| Một ứng dụng không truy cập được | Host / Context | deploy log, appBase, context path, WAR và Context state |
| Context start nhưng endpoint 404 | Context / Wrapper / ứng dụng | servlet mapping, filter, route và application log |
| Ứng dụng lỗi khi dừng hoặc reload | Context / ứng dụng | callback destroy, thread còn sống, resource cleanup và classloader |
| Toàn bộ Tomcat dừng bất thường | JVM / Server / Service | process exit, OOM, shutdown signal, fatal error và system log |

Các bước điều tra thực tế:

1. Xác định tiến trình JVM có tồn tại và đúng CATALINA_BASE hay không.
2. Đọc log từ thời điểm start để tìm lỗi đầu tiên.
3. Xác nhận Server và Service đã khởi tạo/khởi động.
4. Kiểm tra từng Connector có bind đúng cổng và địa chỉ không.
5. Kiểm tra Engine chọn đúng Host theo hostname.
6. Kiểm tra Host đã deploy Context và Context đã ở trạng thái hoạt động.
7. Kiểm tra servlet mapping, filter và log ứng dụng.
8. Khi stop/reload lỗi, kiểm tra callback destroy, thread và tài nguyên chưa giải phóng.

## 12. Thực hành đọc cấu trúc server.xml

Ví dụ sau minh họa quan hệ Server → Service → Engine → Host. Connector là phần tử con trực tiếp của Service:

~~~xml
<Server port="8005" shutdown="SHUTDOWN">
    <Service name="Catalina">
        <Connector port="8080"
                   protocol="HTTP/1.1"
                   connectionTimeout="20000" />

        <Engine name="Catalina" defaultHost="localhost">
            <Host name="localhost"
                  appBase="webapps"
                  unpackWARs="true"
                  autoDeploy="false">
            </Host>
        </Engine>
    </Service>
</Server>
~~~

Trong ví dụ này, Tomcat có một Server chứa Service tên Catalina. Service có một HTTP Connector và một Engine. Engine có Host localhost. Host triển khai các web application trong appBase webapps. Mỗi ứng dụng được triển khai trở thành một Context; các servlet của ứng dụng được quản lý bên dưới Context.

Khi đọc server.xml, hãy lần lượt trả lời:

1. Có bao nhiêu Server và Service trong cấu hình instance?
2. Mỗi Service có Connector nào và Engine nào?
3. Engine dùng defaultHost nào?
4. Có những Host nào và appBase của từng Host ở đâu?
5. Ứng dụng nào được triển khai thành Context, context path là gì?
6. Connector, Engine, Host hoặc Context có listener/Valve đặc biệt nào làm thay đổi hành vi?

Không nên sao chép nguyên ví dụ này vào production mà chưa đối chiếu phiên bản, quyền file, TLS, network exposure, shutdown port và chính sách deploy. Cấu hình thực tế có thể chứa Executor, Realm, Valve, listener, Resource và các thành phần khác.

## Kết luận

Server quản lý toàn bộ Tomcat instance; Service nhóm một Engine với các Connector; Engine định tuyến request đến Host; Host đại diện virtual host và quản lý các Context; Context là vòng đời của một web application. Khi khởi tạo và khởi động, lifecycle được điều phối từ cấp cao xuống các thành phần con để chuẩn bị Container trước khi tiếp nhận traffic. Khi dừng và destroy, Tomcat dừng xử lý, giải phóng ứng dụng và thu hồi tài nguyên theo cây lifecycle. Nắm rõ cấu trúc này giúp đọc server.xml, xác định phạm vi tác động của thay đổi và khoanh vùng lỗi tại đúng cấp thay vì restart toàn bộ Tomcat cho mọi sự cố.
