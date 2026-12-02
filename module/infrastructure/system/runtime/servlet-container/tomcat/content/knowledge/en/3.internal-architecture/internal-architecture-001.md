# Server và phạm vi quản lý toàn bộ Tomcat

Trong Apache Tomcat, `Server` là thành phần cấp cao nhất đại diện cho một instance Tomcat đang chạy. Nó quản lý vòng đời của các `Service`, các tài nguyên dùng chung ở phạm vi toàn server và cơ chế điều khiển khởi động, dừng máy chủ. Bên dưới `Service` là các connector nhận kết nối mạng và một `Engine` xử lý request; `Engine` tiếp tục phân phối request qua `Host`, `Context` và `Wrapper` đến servlet cụ thể.

Hiểu đúng phạm vi của từng thành phần giúp đặt cấu hình đúng chỗ: cổng HTTP thuộc connector, tên máy chủ ảo thuộc Host, context path thuộc Context, còn tài nguyên JNDI dùng chung có thể được khai báo ở cấp Server. Cấu trúc này là nền tảng để học connector, vòng đời servlet, classloader, WAR, session, JNDI, TLS, logging, giám sát và xử lý sự cố production.

## 1. `Server` là gì trong Tomcat?

`Server` là đối tượng gốc của cấu hình Catalina. Trong cấu hình XML, nó tương ứng với phần tử `<Server>` ở cấp ngoài cùng của `conf/server.xml`. Một `Server` quản lý một hoặc nhiều `Service`; khi Server khởi động hoặc dừng, các Service trực thuộc cũng được điều khiển theo vòng đời của Server.

Trong cách triển khai thông thường, một tiến trình Tomcat chạy trong một JVM và tạo một đối tượng Server cấp cao nhất. Vì vậy, khi nói “Tomcat Server” trong ngữ cảnh cấu hình, ta thường nói đến instance Tomcat đó cùng toàn bộ các thành phần do nó quản lý. `Server` ở đây là khái niệm trong mô hình đối tượng của Tomcat, không phải tên gọi của máy vật lý, máy ảo hay một máy chủ HTTP bất kỳ.

Một vài trách nhiệm quan trọng ở phạm vi này:

- Quản lý vòng đời của các `Service` thuộc Server.
- Giữ các tài nguyên đặt ở phạm vi toàn server, chẳng hạn `GlobalNamingResources`.
- Tiếp nhận và xử lý lệnh dừng qua shutdown listener nếu cơ chế TCP shutdown được bật.
- Phát các sự kiện vòng đời để listener và thành phần quản trị có thể phản ứng khi Server khởi tạo, bắt đầu, dừng hoặc giải phóng tài nguyên.
- Là điểm gốc để cấu hình các listener và thành phần dùng chung cho toàn instance.

Trong mã nguồn Tomcat, `Server` là một abstraction trong Catalina; implementation phổ biến là `StandardServer`. Tên lớp này hữu ích khi đọc log hoặc stack trace, nhưng khi vận hành hằng ngày, cấu trúc `<Server>` trong `server.xml` là điểm bắt đầu dễ quan sát nhất.

## 2. Cấu trúc phân cấp của một Tomcat Server

Mô hình cấu hình có thể biểu diễn như sau:

```mermaid
flowchart TB
    SERVER[Server]
    SERVER --> SERVICE[Service]
    SERVICE --> CONNECTOR1[Connector HTTP]
    SERVICE --> CONNECTOR2[Connector HTTPS]
    SERVICE --> ENGINE[Engine]
    ENGINE --> HOST1[Host: app.example.com]
    ENGINE --> HOST2[Host: admin.example.com]
    HOST1 --> CONTEXT1[Context: /orders]
    HOST1 --> CONTEXT2[Context: /catalog]
    HOST2 --> CONTEXT3[Context: /admin]
    CONTEXT1 --> WRAPPER1[Wrapper: OrdersServlet]
    CONTEXT1 --> WRAPPER2[Wrapper: HealthServlet]
```

Đọc sơ đồ theo hai nhánh:

- Nhánh nhận kết nối: `Server` quản lý `Service`; mỗi Service nhóm một hoặc nhiều `Connector` với một `Engine`.
- Nhánh xử lý ứng dụng: `Engine` chọn `Host`; Host chứa các `Context`; mỗi Context quản lý các servlet thông qua `Wrapper`.

`Connector` là thành phần nhận kết nối và chuyển request vào Engine gắn với Service. Nó không phải là một cấp Container nằm giữa Engine và Host. Tương tự, `Server` và `Service` tổ chức vòng đời, cấu hình và liên kết các thành phần; hệ phân cấp Container xử lý ứng dụng bắt đầu từ `Engine`, sau đó là `Host`, `Context` và `Wrapper`.

Một `Service` có thể có nhiều Connector, ví dụ một connector HTTP và một connector HTTPS cùng đưa request vào một Engine. Mỗi Service có một Engine. Một Engine có thể quản lý nhiều Host; một Host có thể chứa nhiều Context; một Context có thể có nhiều Wrapper tương ứng với các servlet được khai báo hoặc đăng ký trong ứng dụng.

## 3. Phạm vi trách nhiệm của từng thành phần

| Thành phần | Phạm vi quản lý | Ví dụ cấu hình hoặc nhiệm vụ |
|---|---|---|
| `Server` | Toàn bộ instance Tomcat | Vòng đời các Service, Global Naming Resources, shutdown listener, listener cấp server |
| `Service` | Một nhóm connector và một Engine | Gom nhiều endpoint mạng vào cùng mô hình xử lý ứng dụng |
| `Connector` | Một endpoint giao tiếp mạng | Port, HTTP protocol, TLS, timeout, giới hạn kết nối và executor |
| `Engine` | Toàn bộ các virtual host của Service | Chọn Host dựa trên thông tin host của request và `defaultHost` |
| `Host` | Một virtual host | Tên miền, alias, thư mục ứng dụng và chính sách triển khai ứng dụng |
| `Context` | Một web application | Context path, docBase, classloader, session manager, tài nguyên và cấu hình ứng dụng |
| `Wrapper` | Một servlet trong Context | Tên servlet, URL mapping và vòng đời servlet instance |

### 3.1. Server: phạm vi toàn instance

Server là nơi tập hợp các Service và tài nguyên có phạm vi rộng nhất trong instance. Nếu một cấu hình hoặc tài nguyên được đặt ở cấp Server, cần xem xét ảnh hưởng của nó tới tất cả Service và ứng dụng có liên quan.

Ví dụ, một tài nguyên trong `GlobalNamingResources` có thể được công bố cho các web application thông qua `ResourceLink`. Listener cấp Server có thể quan sát sự kiện vòng đời của instance. Shutdown listener cũng thuộc cấp Server vì lệnh dừng tác động đến toàn bộ instance.

### 3.2. Service: nhóm connector với Engine

`Service` là ranh giới liên kết giữa các endpoint mạng và Engine xử lý request. Một Service thường có tên như `Catalina`, một Engine và một hoặc nhiều Connector.

Khi thêm HTTPS Connector vào Service hiện có, connector mới có thể phục vụ cùng các Host và Context mà HTTP Connector đang phục vụ. Điều đó không tạo thêm một ứng dụng hay một Engine mới. Ngược lại, tạo thêm Service là thay đổi cấu trúc cấp cao hơn: Service mới cần Engine riêng và có nhóm Connector riêng.

### 3.3. Connector: cổng và giao thức

Connector nhận kết nối từ client, xử lý giao thức ở lớp mạng/HTTP và chuyển request đã được phân tích vào Engine của Service. Các thiết lập thường gặp gồm port, protocol, connection timeout, TLS, giới hạn kết nối và executor/thread pool.

Connector quyết định Tomcat lắng nghe ở đâu và tiếp nhận kết nối theo cách nào. Nó không quyết định ứng dụng nào được chọn theo context path; việc phân phối tới Host và Context diễn ra ở các tầng phía sau.

### 3.4. Engine: định tuyến tới Host

Engine là Container cấp cao nhất trong nhánh xử lý request. Engine nhận request từ các Connector thuộc Service và chọn Host dựa trên host name của request. Thuộc tính `defaultHost` chỉ định Host mặc định khi request không khớp một Host được cấu hình.

Giá trị `defaultHost` phải tương ứng với thuộc tính `name` của một Host trong Engine. Nếu cấu hình sai, request có thể không được chuyển đến virtual host mong muốn hoặc log sẽ thể hiện lỗi định tuyến ở cấp Engine.

### 3.5. Host: virtual host và vùng triển khai

Host đại diện cho một virtual host, thường gắn với một hostname như `app.example.com`. Một Host có thể có các Alias bổ sung và quản lý nhiều Context. Thuộc tính `appBase` xác định vùng triển khai ứng dụng của Host; các thuộc tính như `autoDeploy`, `deployOnStartup` và `unpackWARs` điều khiển một số hành vi triển khai.

Một máy chủ có thể phục vụ nhiều tên miền trên cùng địa chỉ IP và cổng. Connector tiếp nhận kết nối, Engine chọn Host theo hostname trong request, rồi Host chọn Context theo đường dẫn ứng dụng.

### 3.6. Context: phạm vi một web application

Context đại diện cho một web application, thường là một WAR hoặc thư mục ứng dụng đã triển khai. Context path xác định tiền tố URL của ứng dụng; ứng dụng gốc có context path rỗng và thường được truy cập trực tiếp ở `/`.

Context quản lý classloader của web application, session manager, tài nguyên ứng dụng, cấu hình bảo mật và vòng đời triển khai. Hai ứng dụng ở hai Context khác nhau có thể có classloader và session riêng, dù chúng vẫn chia sẻ JVM khi chạy trong cùng instance Tomcat.

### 3.7. Wrapper: phạm vi servlet

Wrapper đại diện cho cấu hình và vòng đời của một servlet. Khi request đã được định tuyến đến Context, Tomcat dựa trên servlet mapping để chọn Wrapper tương ứng. Wrapper quản lý việc khởi tạo và gọi servlet theo vòng đời `init()`, `service()` và `destroy()`.

Filter chạy trong chuỗi xử lý của web application trước hoặc sau servlet theo cấu hình filter mapping. Filter không phải là một tầng Container song song với Wrapper trong sơ đồ phân cấp này.

## 4. Đọc cấu hình `server.xml` theo đúng phạm vi

`server.xml` là nơi nhìn thấy rõ cấu trúc Server, Service, Connector và Engine. Ví dụ rút gọn dưới đây minh họa một Service có một HTTP Connector và một Engine quản lý một Host:

```xml
<Server port="8005" shutdown="SHUTDOWN">

    <Service name="Catalina">

        <Connector port="8080"
                   protocol="HTTP/1.1"
                   connectionTimeout="20000"
                   redirectPort="8443" />

        <Engine name="Catalina" defaultHost="localhost">

            <Host name="localhost"
                  appBase="webapps"
                  unpackWARs="true"
                  autoDeploy="true">
                <Alias>www.example.test</Alias>
            </Host>

        </Engine>
    </Service>
</Server>
```

Ý nghĩa các phần chính:

- `<Server>` xác định instance cấp cao nhất và cấu hình cổng/lệnh shutdown nếu sử dụng TCP shutdown listener.
- `<Service name="Catalina">` gom Connector và Engine thành một nhóm phục vụ request.
- `<Connector port="8080">` mở endpoint HTTP trên cổng 8080. `redirectPort` là cổng đích được dùng trong một số trường hợp bảo mật yêu cầu chuyển hướng; tự khai báo giá trị này không tạo hoặc bật HTTPS Connector.
- `<Engine defaultHost="localhost">` chọn Host mặc định của Engine.
- `<Host>` khai báo virtual host và vùng triển khai ứng dụng; `<Alias>` bổ sung tên miền được Host nhận diện.

Đây là ví dụ cấu trúc để học cách đọc phạm vi. Cấu hình production cần bổ sung các thiết lập phù hợp với phiên bản Tomcat, TLS, proxy, logging, bảo mật và nền tảng triển khai. Không nên sao chép nguyên xi ví dụ vào môi trường đang chạy.

### 4.1. Có nên đặt `<Context>` trực tiếp trong `server.xml`?

Thông thường không nên đặt cấu hình chi tiết của từng web application trực tiếp trong `server.xml`. File này thuộc phạm vi quản lý toàn instance; việc gắn cấu hình riêng của từng ứng dụng vào đây làm tăng liên kết giữa cấu hình server và vòng đời ứng dụng, đồng thời khiến việc triển khai hoặc gỡ bỏ ứng dụng khó quản lý hơn.

Tomcat có các cơ chế triển khai Context từ WAR, thư mục ứng dụng hoặc context descriptor riêng. Hãy dùng cơ chế cấu hình Context theo hướng dẫn của phiên bản Tomcat đang vận hành. Chỉ đặt Context trong `server.xml` khi có lý do vận hành cụ thể và đã hiểu hệ quả đối với triển khai.

## 5. Request đi qua các phạm vi như thế nào?

Giả sử client gửi request `https://app.example.com/orders/api/items/42`. Nếu HTTPS Connector được cấu hình và request được tiếp nhận thành công, luồng xử lý khái quát như sau:

```mermaid
sequenceDiagram
    participant Client as Client
    participant Connector as HTTPS Connector
    participant Engine as Engine
    participant Host as Host app.example.com
    participant Context as Context /orders
    participant Wrapper as Wrapper ItemsServlet
    participant Servlet as Servlet

    Client->>Connector: TLS + HTTP request
    Connector->>Engine: Chuyển request đã phân tích
    Engine->>Host: Chọn Host theo hostname
    Host->>Context: Chọn Context theo /orders
    Context->>Wrapper: Ánh xạ URL tới servlet
    Wrapper->>Servlet: Gọi service(request, response)
    Servlet-->>Client: Response qua các tầng ngược lại
```

Có thể diễn giải từng bước:

1. Connector lắng nghe trên cổng đã cấu hình, xử lý kết nối và giao thức; với HTTPS, lớp TLS được xử lý theo cấu hình của Connector.
2. Service liên kết Connector đó với Engine tương ứng, vì vậy request được chuyển vào Engine của Service.
3. Engine đọc thông tin hostname để chọn Host phù hợp; nếu không khớp Host cụ thể, Engine sử dụng `defaultHost` theo cấu hình.
4. Host chọn Context phù hợp với đường dẫn ứng dụng, ví dụ `/orders`.
5. Context xử lý các thành phần ở cấp ứng dụng như security constraint, filter chain, session và classloader; sau đó URL mapping chọn servlet Wrapper.
6. Wrapper quản lý servlet và gọi phương thức xử lý request. Response quay lại client qua các tầng xử lý.

Sơ đồ là luồng khái niệm. Trong thực tế, Tomcat còn có các bước kiểm tra bảo mật, quản lý session, xử lý lỗi, mapping tài nguyên tĩnh và các Valve/Filter tùy cấu hình.

## 6. Vòng đời Server và các thành phần con

Các thành phần chính của Tomcat triển khai cơ chế vòng đời (Lifecycle). Server quản lý vòng đời của các Service; Service quản lý Engine và Connector; các Container tiếp tục quản lý các Container con như Host, Context và Wrapper.

Khi khởi động, bootstrap của Tomcat đọc cấu hình, tạo cấu trúc thành phần, khởi tạo tài nguyên và khởi động Server. Server lần lượt điều khiển các Service. Khi các thành phần cần thiết sẵn sàng, Connector có thể bắt đầu tiếp nhận request. Trình tự nội bộ chi tiết phụ thuộc phiên bản và loại thành phần, nhưng nguyên tắc là thành phần cha điều phối vòng đời của thành phần con.

Khi dừng Server, Tomcat điều phối quá trình dừng các Service và thành phần trực thuộc: ngừng nhận request mới, hoàn tất hoặc hủy các hoạt động theo chính sách shutdown, dừng ứng dụng và giải phóng tài nguyên. Việc dừng đúng cách giúp đóng thread, connection pool, file handle và các tài nguyên do ứng dụng đăng ký.

Phạm vi thay đổi quyết định phạm vi tác động:

| Thao tác | Phạm vi thường bị ảnh hưởng |
|---|---|
| Đổi cổng hoặc TLS của Connector | Endpoint mạng gắn với Connector; có thể cần restart hoặc áp dụng lại cấu hình server |
| Đổi `defaultHost` hoặc cấu trúc Engine | Định tuyến Host của toàn Engine |
| Thêm Alias hoặc thay appBase của Host | Một virtual host và các ứng dụng triển khai dưới Host đó |
| Triển khai hoặc gỡ một WAR | Context tương ứng và tài nguyên của ứng dụng đó |
| Đổi servlet mapping | Một web application/Context |
| Đổi Global Naming Resource | Các Context đang liên kết hoặc sử dụng tài nguyên đó |
| Dừng Server | Toàn bộ Service và ứng dụng trong instance |

Không phải mọi thay đổi đều được áp dụng nóng. Cần xem tài liệu của thuộc tính và thành phần cụ thể; thay đổi cấu trúc cấp Server, Service, Connector hoặc Engine thường cần quy trình restart/redeploy có kiểm soát. Một số thay đổi Context có thể được cơ chế deploy của Host phát hiện và triển khai lại, tùy cấu hình.

## 7. Tài nguyên và cấu hình ở phạm vi toàn Server

### 7.1. Global Naming Resources và JNDI

`GlobalNamingResources` cho phép khai báo tài nguyên dùng chung ở cấp Server. Một ví dụ thường gặp là datasource được quản lý bởi Tomcat. Web application có thể truy cập tài nguyên toàn cục thông qua `ResourceLink` được khai báo ở phạm vi Context.

Ý tưởng cấu hình:

```xml
<Server port="8005" shutdown="SHUTDOWN">
    <GlobalNamingResources>
        <!-- Khai báo Resource toàn cục tại đây. -->
    </GlobalNamingResources>

    <Service name="Catalina">
        <!-- Connector và Engine của Service. -->
    </Service>
</Server>
```

Đoạn trên chỉ minh họa vị trí cấu hình; thuộc tính `Resource` thực tế phụ thuộc loại tài nguyên, factory, driver và cách quản lý connection pool. Để ứng dụng sử dụng tài nguyên toàn cục, cần liên kết đúng tên JNDI vào Context và khai báo tham chiếu tài nguyên phù hợp trong ứng dụng.

Tài nguyên toàn cục có thể giảm trùng lặp cấu hình khi nhiều Context cùng dùng một dịch vụ. Tuy nhiên, chúng cũng tạo phạm vi ảnh hưởng rộng: thay đổi pool, thông tin kết nối hoặc quyền truy cập có thể ảnh hưởng nhiều ứng dụng. Cần có kế hoạch thay đổi và quan sát connection pool ở cấp tài nguyên dùng chung.

### 7.2. Listener và sự kiện vòng đời

Listener được gắn vào các cấp phù hợp để nhận sự kiện vòng đời hoặc thực hiện tác vụ khởi tạo. Listener ở cấp Server có thể quan sát sự kiện của toàn instance; listener ở cấp Context thường gắn với vòng đời một ứng dụng. Khi lựa chọn vị trí, cần cân nhắc phạm vi và số lần listener được khởi tạo.

Không nên dùng listener cấp Server để khởi tạo trạng thái chỉ thuộc về một web application. Cách làm đó làm tăng phụ thuộc giữa ứng dụng và instance, đồng thời dễ gây lỗi khi một Server phục vụ nhiều ứng dụng.

### 7.3. Realm và Valve theo phạm vi Container

Realm có thể được cấu hình ở các cấp Container như Engine, Host hoặc Context tùy nhu cầu xác thực. Cấu hình ở phạm vi rộng có thể phục vụ nhiều ứng dụng bên dưới; cấu hình hẹp giới hạn ảnh hưởng vào một virtual host hoặc ứng dụng.

Valve cũng được gắn vào pipeline của Container. Ví dụ, AccessLogValve đặt ở Host có thể ghi nhận request đi qua Host đó; đặt ở Engine có thể áp dụng ở phạm vi rộng hơn. Hãy đặt Valve tại cấp thấp nhất đáp ứng nhu cầu để dễ hiểu phạm vi tác động và tránh ghi log trùng lặp.

### 7.4. Logging và quản trị

Log của Tomcat instance thường được cấu hình qua `CATALINA_BASE/conf/logging.properties` và cơ chế logging đang sử dụng. Access log có thể được cấu hình bằng Valve ở phạm vi phù hợp. Cần phân biệt log vòng đời server, log connector, access log và log nghiệp vụ của ứng dụng.

JMX có thể cung cấp thông tin quản trị về các thành phần Tomcat và tài nguyên runtime. Nếu bật truy cập quản trị từ xa, cần bảo vệ thông tin xác thực, giới hạn địa chỉ truy cập và kiểm soát mạng. Không công khai giao diện quản trị hoặc cổng shutdown ra Internet.

## 8. Ví dụ thay đổi cấu hình theo phạm vi

### Tình huống A: thêm HTTPS cho toàn bộ ứng dụng trong Service

Nếu HTTP Connector hiện tại phục vụ nhiều Host và Context, có thể bổ sung một HTTPS Connector vào cùng Service. Hai Connector sẽ đưa request vào cùng Engine, nên các ứng dụng vẫn được chọn theo hostname và context path như trước. Cần cấu hình TLS, chứng thư, protocol và chính sách proxy phù hợp; chỉ thêm `redirectPort` vào HTTP Connector không thay thế bước khai báo HTTPS Connector.

### Tình huống B: thêm một hostname mới

Nếu hostname mới cần phục vụ một virtual host riêng, hãy xem xét thêm Host trong Engine và đặt hostname làm `name` hoặc Alias phù hợp. Sau đó cấu hình appBase và triển khai các Context vào Host đó. Nếu hostname chỉ là tên bổ sung cho cùng một website, Alias có thể là lựa chọn phù hợp hơn một Host mới.

### Tình huống C: thêm một ứng dụng WAR

Nếu ứng dụng mới thuộc cùng virtual host, triển khai WAR vào appBase của Host hoặc dùng cơ chế Context descriptor phù hợp. Tomcat tạo Context cho ứng dụng; context path thường được suy ra từ tên WAR theo quy tắc triển khai mặc định. Việc thêm WAR không đòi hỏi tạo Server hay Service mới.

### Tình huống D: dùng một tài nguyên datasource chung

Nếu nhiều ứng dụng cần dùng cùng datasource do Tomcat quản lý, có thể khai báo tài nguyên ở Global Naming Resources và tạo ResourceLink cho từng Context cần dùng. Trước khi áp dụng, phải kiểm tra quyền truy cập, pool sizing, timeout, transaction behavior và tác động khi thay đổi cấu hình kết nối.

## 9. Xác định đúng phạm vi khi xử lý sự cố

Khi một request thất bại, hãy định vị tầng đầu tiên không hoạt động thay vì thay đổi đồng thời nhiều phần của `server.xml`.

| Triệu chứng | Phạm vi cần kiểm tra trước | Gợi ý điều tra |
|---|---|---|
| Không thể kết nối tới cổng | Connector / Service | Port có đang listen không, bind address, firewall, TLS handshake và log khởi động Connector |
| Kết nối được nhưng vào sai website | Engine / Host | Host header, `defaultHost`, `name`, Alias và cấu hình reverse proxy |
| Host đúng nhưng nhận 404 ở đường dẫn ứng dụng | Host / Context | WAR đã deploy chưa, context path, appBase, tên ứng dụng và log deploy |
| Context chạy nhưng URL không tới servlet mong muốn | Context / Wrapper | Servlet mapping, filter mapping, DispatcherServlet và URL pattern |
| Nhiều ứng dụng cùng lỗi khi truy cập datasource | Global Resource / JNDI | Tên ResourceLink, pool, credentials, database availability và quyền truy cập |
| Một ứng dụng lỗi sau khi deploy lại | Context | Classloader, thư viện trong WAR, session, listener và tài nguyên chưa được giải phóng |
| Tất cả ứng dụng ngừng cùng lúc | Server / Service / JVM | Tiến trình, heap, GC, lỗi startup/shutdown, connector và tài nguyên dùng chung |

Ví dụ, lỗi `Connection refused` thường cần kiểm tra endpoint và Connector trước khi xem servlet mapping. Ngược lại, nếu TCP/TLS đã thành công và Tomcat trả HTTP 404, cần lần theo Host, Context và Wrapper để xác định URL bị ánh xạ sai ở đâu.

Khi nhiều ứng dụng trên cùng Server cùng gặp lỗi, hãy kiểm tra tài nguyên dùng chung như JVM, connector, executor, Global Naming Resource và database pool. Nếu chỉ một Context gặp lỗi, bắt đầu từ cấu hình triển khai, classloader, session và log của ứng dụng đó.

## 10. Nguyên tắc cấu hình và vận hành an toàn

1. **Đặt cấu hình đúng phạm vi.** Cổng và TLS ở Connector; hostname ở Host; context path và tài nguyên ứng dụng ở Context; tài nguyên thực sự dùng chung mới đặt ở Global Naming Resources.
2. **Giữ `server.xml` dễ đọc.** Dùng file này cho cấu trúc instance, Service, Connector và Engine. Hạn chế nhúng cấu hình riêng của từng ứng dụng vào cấu hình toàn server.
3. **Bảo vệ shutdown listener.** Nếu dùng TCP shutdown, chỉ bind vào địa chỉ quản trị phù hợp và giới hạn truy cập bằng firewall. Có thể đặt `port="-1"` để tắt TCP shutdown listener khi quy trình quản lý tiến trình không cần cơ chế này; khi đó phải bảo đảm service manager hoặc công cụ vận hành có cách dừng JVM đúng cách.
4. **Không công khai cổng quản trị.** Bảo vệ JMX, các endpoint quản trị và thông tin xác thực; chỉ cho phép truy cập từ mạng quản trị đáng tin cậy.
5. **Quản lý tài nguyên dùng chung có chủ đích.** Datasource hoặc thư viện dùng chung làm giảm cấu hình trùng lặp nhưng cũng mở rộng phạm vi ảnh hưởng của lỗi và thay đổi.
6. **Quan sát theo từng tầng.** Kết hợp log server, access log, metric JVM, connector, pool và metric ứng dụng để xác định tầng gây lỗi.
7. **Thay đổi theo từng bước.** Ghi nhận cấu hình hiện tại, thay đổi một phạm vi, kiểm tra health và log, rồi mới tiếp tục thay đổi khác. Với thay đổi cấp Server hoặc Service, lập kế hoạch restart và xác minh tất cả ứng dụng sau khi khởi động lại.

## 11. Những nhầm lẫn thường gặp

- **`Server` không đồng nghĩa với máy vật lý.** Đây là thành phần gốc của một instance Tomcat trong mô hình cấu hình.
- **`Service` không phải một tiến trình JVM riêng.** Nó là nhóm Connector và Engine bên trong một Server.
- **Connector không chọn servlet.** Connector nhận kết nối; Engine, Host, Context và Wrapper đảm nhiệm các bước định tuyến tiếp theo.
- **Engine không đại diện cho một website duy nhất.** Một Engine có thể quản lý nhiều Host.
- **Host và Context có phạm vi khác nhau.** Host đại diện virtual host; Context đại diện một web application trong Host.
- **Wrapper không phải ứng dụng web hoàn chỉnh.** Wrapper quản lý một servlet; Context mới là phạm vi web application.
- **Tài nguyên Global không tự động có nghĩa mọi ứng dụng đều sử dụng được.** Context cần liên kết và tham chiếu đúng tài nguyên theo cấu hình JNDI.
- **Một lỗi ở cấp Server có thể ảnh hưởng toàn instance.** Cần phân biệt lỗi toàn Server với lỗi giới hạn ở một Connector, Host hoặc Context.

## 12. Tự kiểm tra kiến thức

1. Một Tomcat Server có hai Connector HTTP và HTTPS trong cùng Service. Hai Connector này có thể phục vụ cùng một Engine và cùng các Context không? Giải thích mối liên kết giữa Service, Connector và Engine.
2. Khi một request tới đúng cổng nhưng được chuyển đến website mặc định, cần kiểm tra thuộc tính nào của Engine và Host?
3. Một WAR mới được triển khai nhưng trả 404. Hãy mô tả cách lần theo Host, Context path và Wrapper mapping để tìm nguyên nhân.
4. Nếu nhiều Context dùng chung một datasource JNDI, tài nguyên có thể được khai báo ở đâu và mỗi Context cần cấu hình gì để truy cập?
5. Vì sao không nên đặt mọi cấu hình riêng của ứng dụng trong `server.xml`?
6. Khi dừng Server, những thành phần nào chịu tác động và vì sao graceful shutdown quan trọng đối với request đang xử lý?

## 13. Kết luận

`Server` quản lý toàn bộ instance Tomcat và vòng đời của các Service. `Service` liên kết Connector với Engine; Connector nhận kết nối, Engine chọn Host, Host chọn Context và Context ánh xạ request tới Wrapper để gọi servlet. Các tài nguyên dùng chung, listener, logging và cơ chế quản trị cần được đặt ở phạm vi tương ứng với số thành phần sử dụng chúng. Khi nắm được ranh giới này, việc cấu hình `server.xml`, triển khai WAR, quản lý JNDI, bật TLS, theo dõi log và xử lý sự cố sẽ có hệ thống hơn, đồng thời giảm nguy cơ một thay đổi nhỏ ảnh hưởng ngoài phạm vi dự kiến.
