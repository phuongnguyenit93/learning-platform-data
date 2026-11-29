# Đồ thị thành phần và đường đi của một request

Apache Tomcat có thể được hiểu như một đồ thị gồm hai phần gắn chặt với nhau: **đồ thị cấu hình container** xác định máy chủ, dịch vụ, connector và ứng dụng web; **đường đi lúc chạy** mô tả cách một request đi từ kết nối mạng qua Coyote, được ánh xạ vào cây Catalina, chạy qua Valve, Filter và Servlet, rồi trở thành response gửi về máy khách.

Phân biệt hai phần này giúp đọc cấu hình Tomcat và lần theo một request khi xử lý sự cố. Các thành phần không hoạt động độc lập: Coyote đảm nhiệm giao tiếp và giao thức, Catalina điều phối mô hình Servlet, còn Jasper tham gia khi request được định tuyến đến JSP.

## 1. Hai góc nhìn về kiến trúc Tomcat

### 1.1. Đồ thị cấu hình

Ở mức cấu hình, các thành phần chính có quan hệ phân cấp như sau:

~~~mermaid
flowchart TB
    Server["Server<br/>Tiến trình Tomcat"]
    ServiceA["Service"]
    ConnectorA["Connector HTTP"]
    ConnectorB["Connector HTTPS"]
    Engine["Engine"]
    HostA["Host: shop.example.com"]
    HostB["Host: admin.example.com"]
    ContextA["Context: /shop"]
    ContextB["Context: /admin"]
    WrapperA["Wrapper: OrderServlet"]
    WrapperB["Wrapper: AdminServlet"]

    Server --> ServiceA
    ServiceA --> ConnectorA
    ServiceA --> ConnectorB
    ServiceA --> Engine
    Engine --> HostA
    Engine --> HostB
    HostA --> ContextA
    HostB --> ContextB
    ContextA --> WrapperA
    ContextB --> WrapperB
~~~

Các quan hệ quan trọng:

- **Server** là đối tượng cấp cao nhất của một instance Tomcat. Nó chứa một hoặc nhiều Service và điều phối vòng đời máy chủ.
- **Service** nhóm một Engine với một hoặc nhiều Connector. Một Service là đơn vị kết nối giữa đầu vào mạng và servlet engine.
- **Connector** mở cổng, xử lý giao thức và tiếp nhận request. Một Service có thể có nhiều Connector, chẳng hạn HTTP và HTTPS.
- **Engine** nhận request từ các Connector thuộc Service và định tuyến theo mô hình virtual host.
- **Host** đại diện cho một máy chủ ảo, thường tương ứng với một hostname.
- **Context** đại diện cho một ứng dụng web đã triển khai.
- **Wrapper** đại diện cho một servlet cụ thể trong ứng dụng.

Đây là cây container mà Catalina quản lý. Connector thuộc phần giao tiếp Coyote và được gắn với Service; Connector không phải con của Engine trong cây container.

### 1.2. Đường đi lúc chạy

Khi máy khách gửi request, luồng xử lý khái quát là:

~~~mermaid
flowchart LR
    Client["HTTP client"] --> Socket["TCP socket / TLS"]
    Socket --> Endpoint["Coyote Endpoint"]
    Endpoint --> Processor["Protocol Processor"]
    Processor --> Adapter["CoyoteAdapter"]
    Adapter --> Mapper["Catalina Mapper"]
    Mapper --> Engine["Engine Pipeline"]
    Engine --> Host["Host Pipeline"]
    Host --> Context["Context Pipeline"]
    Context --> Wrapper["Wrapper Pipeline"]
    Wrapper --> Filter["Servlet Filter Chain"]
    Filter --> Servlet["Servlet"]
    Servlet --> Filter
    Filter --> Wrapper
    Wrapper --> Context
    Context --> Host
    Host --> Engine
    Engine --> Adapter
    Adapter --> Processor
    Processor --> Socket
    Socket --> Client
~~~

Sơ đồ này đã lược bỏ các nhánh như request lỗi, tài nguyên tĩnh, JSP, dispatch nội bộ và xử lý bất đồng bộ. Nó cho thấy hai chiều của một lần trao đổi: request đi từ mạng vào ứng dụng; response quay lại qua các tầng đã tham gia.

## 2. Các thành phần trong đồ thị

| Thành phần | Vị trí | Trách nhiệm chính |
|---|---|---|
| Server | Cấp máy chủ | Quản lý vòng đời instance Tomcat và các Service |
| Service | Bên trong Server | Ghép một Engine với các Connector |
| Connector | Đầu vào mạng của Service | Cổng, giao thức, TLS, kết nối và request/response ở mức Coyote |
| ProtocolHandler | Bên trong Connector | Điều phối xử lý một giao thức như HTTP/1.1 |
| Endpoint | Bên trong ProtocolHandler | Chấp nhận kết nối và thực hiện I/O |
| Processor | Tầng Coyote | Phân tích request và tạo response theo giao thức |
| CoyoteAdapter | Ranh giới Coyote/Catalina | Chuyển request/response sang mô hình Servlet của Catalina |
| Mapper | Cơ chế định tuyến Catalina | Chọn Host, Context và Wrapper dựa trên thông tin request |
| Engine, Host, Context, Wrapper | Cây container Catalina | Tổ chức định tuyến, pipeline và vòng đời ứng dụng/servlet |
| Valve | Pipeline của container | Xử lý request/response ở phạm vi Engine, Host, Context hoặc Wrapper |
| Filter | Ứng dụng web | Xử lý request/response theo filter mapping |
| Servlet | Điểm thực thi ứng dụng | Thực hiện nghiệp vụ hoặc phục vụ tài nguyên |

### 2.1. Server và Service

Một cấu hình tối giản có thể có một Server, một Service, hai Connector và một Engine:

~~~xml
<Server port="8005" shutdown="SHUTDOWN">
    <Service name="Catalina">
        <Connector
            port="8080"
            protocol="HTTP/1.1"
            connectionTimeout="20000"
            redirectPort="8443" />

        <Connector
            port="8443"
            protocol="org.apache.coyote.http11.Http11NioProtocol"
            SSLEnabled="true">
            <!-- Cấu hình SSL/TLS phù hợp với phiên bản Tomcat -->
        </Connector>

        <Engine name="Catalina" defaultHost="localhost">
            <Host
                name="localhost"
                appBase="webapps"
                unpackWARs="true"
                autoDeploy="true" />
        </Engine>
    </Service>
</Server>
~~~

Đoạn XML chỉ minh họa quan hệ cấu hình; connector HTTPS cần có cấu hình chứng thư và thuộc tính TLS phù hợp với phiên bản Tomcat đang dùng. Không nên sao chép phần TLS rút gọn này thành cấu hình production.

**Server** quản lý Service. **Service** liên kết các Connector với một Engine. Khi một Connector tiếp nhận request, request được chuyển đến Engine thuộc Service đó. Nếu cần phục vụ nhiều hostname, một Engine có thể chứa nhiều Host.

### 2.2. Connector, Coyote và I/O

Connector là điểm cấu hình đầu vào mạng. Với HTTP/1.1, protocol handler thường là **Http11NioProtocol** hoặc một biến thể tương ứng. Protocol handler sử dụng Endpoint để quản lý socket và cơ chế I/O.

Với NIO, có thể hình dung một số vai trò như sau:

- **Acceptor** chấp nhận kết nối TCP mới.
- **Poller** theo dõi sự kiện I/O trên các socket đã đăng ký.
- **SocketProcessor** đưa công việc xử lý socket vào cơ chế thực thi phù hợp.
- **Processor** phân tích dữ liệu HTTP và quản lý trạng thái trao đổi giao thức.
- **CoyoteAdapter** chuyển request/response Coyote sang các đối tượng Catalina.

Tên lớp và cách phối hợp chi tiết thay đổi theo protocol handler, cơ chế I/O và phiên bản Tomcat. Điểm cần nhớ là một kết nối TCP không đồng nghĩa với một servlet hay một thread duy nhất. Với keep-alive, một kết nối HTTP/1.1 có thể mang nhiều request theo thời gian; với HTTP/2, nhiều stream có thể được ghép kênh trên một kết nối.

### 2.3. CoyoteAdapter là ranh giới giữa giao thức và Servlet

Coyote làm việc với cấu trúc request/response ở tầng giao thức. Ứng dụng Servlet lại làm việc với **HttpServletRequest** và **HttpServletResponse**. CoyoteAdapter nối hai mô hình đó.

Ở mức khái niệm, adapter thực hiện các việc:

1. Nhận request/response đã được protocol processor phân tích.
2. Tạo hoặc chuẩn bị đối tượng request/response mà Catalina sử dụng.
3. Chuẩn hóa và kiểm tra các thông tin cần thiết để định tuyến.
4. Gọi cơ chế Mapper để tìm container đích.
5. Chuyển request vào pipeline của Engine.
6. Nhận kết quả xử lý và phối hợp trả response về Coyote.

Vì vậy, lỗi phân tích HTTP và lỗi ánh xạ URL thuộc những đoạn khác nhau của đường đi, dù chúng đều xuất hiện trong một request.

## 3. Mapper chọn Host, Context và Wrapper

Mapper là cơ chế định tuyến của Catalina. Nó dùng thông tin máy chủ và đường dẫn request để xác định các container cần xử lý. Trong luồng thông thường, việc ánh xạ được thực hiện trước khi request đi qua pipeline của Engine.

### 3.1. Chọn Host

Tomcat thường dùng hostname trong HTTP **Host** header để chọn virtual host. Với HTTP/2, thông tin authority tương ứng được truyền trong pseudo-header **:authority**.

Ví dụ:

~~~http
GET /shop/api/orders/42 HTTP/1.1
Host: shop.example.com
~~~

Nếu Engine có Host tên **shop.example.com**, request có thể được đưa đến Host đó. Nếu không tìm thấy Host phù hợp, Engine có thể dùng **defaultHost** đã cấu hình. Việc lựa chọn Host chịu ảnh hưởng bởi cấu hình Host/Alias và cách request đến Tomcat, đặc biệt khi có reverse proxy phía trước.

DNS và TLS SNI có vai trò ở những giai đoạn khác:

- DNS giúp máy khách tìm địa chỉ IP để kết nối.
- TLS SNI giúp máy chủ chọn cấu hình TLS/chứng thư phù hợp trong quá trình bắt tay TLS.
- HTTP Host hoặc HTTP/2 **:authority** giúp ứng dụng máy chủ chọn virtual host ở tầng HTTP.

Ba thông tin này liên quan đến tên miền nhưng không thay thế nhau.

### 3.2. Chọn Context

Sau khi chọn Host, Mapper xác định Context dựa trên context path. Ví dụ, Host **shop.example.com** có ứng dụng với context path **/shop**.

Với request **/shop/api/orders/42**, phần **/shop** xác định ứng dụng. Phần đường dẫn còn lại được dùng để ánh xạ servlet bên trong Context.

Context path rỗng thường đại diện cho ứng dụng gốc của Host. Context path phải khớp với cách ứng dụng được triển khai; WAR hoặc Context descriptor có thể ảnh hưởng tên Context mà Tomcat tạo.

### 3.3. Chọn Wrapper

Wrapper đại diện cho servlet đích. Catalina áp dụng quy tắc servlet mapping theo Servlet specification. Các dạng mapping phổ biến gồm:

| Dạng mapping | Ví dụ | Ý nghĩa |
|---|---|---|
| Exact match | **/health** | Khớp chính xác đường dẫn |
| Path mapping | '/api/*' | Khớp một nhánh đường dẫn |
| Extension mapping | '*.jsp' | Khớp phần mở rộng |
| Default mapping | **/** | Servlet mặc định của ứng dụng |

Khi có nhiều mapping có thể khớp, quy tắc ưu tiên của Servlet specification quyết định mapping được chọn. Thông thường, exact match được ưu tiên trước, tiếp đến là path mapping cụ thể nhất, extension mapping và cuối cùng là default mapping.

### 3.4. Ví dụ ánh xạ đầy đủ

Giả sử Tomcat có:

- Host: **shop.example.com**
- Context path: **/shop**
- Servlet mapping: '/api/*'
- Servlet: **OrderServlet**

Request:

~~~http
GET /shop/api/orders/42 HTTP/1.1
Host: shop.example.com
Accept: application/json
~~~

Mapper xác định:

| Thông tin | Giá trị |
|---|---|
| Host | **shop.example.com** |
| Context | **/shop** |
| Wrapper | **OrderServlet** |
| Servlet mapping | '/api/*' |
| Context-relative path | **/api/orders/42** |
| Servlet path | **/api** |
| Path info | **/orders/42** |

Khi servlet chạy, ứng dụng có thể đọc các giá trị bằng **getContextPath()**, **getServletPath()** và **getPathInfo()**. Những giá trị này giúp controller hoặc servlet xác định phần đường dẫn mà nó cần xử lý.

## 4. Pipeline và Valve trong cây Catalina

Sau khi Mapper xác định container đích, request được đưa vào pipeline của Engine. Mỗi cấp container có thể có Pipeline riêng và các Valve được liên kết theo thứ tự.

Luồng khái quát:

~~~mermaid
flowchart TB
    Engine["Engine Pipeline"]
    EngineBasic["Engine basic Valve"]
    Host["Host Pipeline"]
    HostBasic["Host basic Valve"]
    Context["Context Pipeline"]
    ContextBasic["Context basic Valve"]
    Wrapper["Wrapper Pipeline"]
    WrapperBasic["Wrapper basic Valve"]
    Filters["Application Filter Chain"]
    Servlet["Target Servlet"]

    Engine --> EngineBasic
    EngineBasic --> Host
    Host --> HostBasic
    HostBasic --> Context
    Context --> ContextBasic
    ContextBasic --> Wrapper
    Wrapper --> WrapperBasic
    WrapperBasic --> Filters
    Filters --> Servlet
~~~

Một Pipeline có các Valve tùy chỉnh và một basic Valve ở cuối. Basic Valve thực hiện bước chuyển tiếp đến container con hoặc thành phần thực thi tiếp theo. Các Valve tùy chỉnh có thể kiểm tra, bổ sung hoặc ghi nhận thông tin trước và sau khi gọi Valve tiếp theo.

Ví dụ về phạm vi thường gặp:

- Engine Valve áp dụng cho request đi qua toàn bộ Engine.
- Host Valve áp dụng cho một virtual host.
- Context Valve áp dụng cho một ứng dụng web.
- Wrapper Valve áp dụng cho servlet tương ứng.

**AccessLogValve** là ví dụ về Valve thường dùng để ghi nhận request. Các Valve như **RemoteIpValve** có thể diễn giải header do reverse proxy gửi để điều chỉnh thông tin client IP, scheme hoặc secure state theo cấu hình tin cậy.

Valve chạy ở tầng container Tomcat. Nó khác với Filter, vốn thuộc mô hình Servlet và cấu hình ở cấp ứng dụng web.

## 5. Filter Chain và Servlet

Sau khi request đến Wrapper, Tomcat chuẩn bị servlet đích và chuỗi Filter phù hợp. Filter cho phép ứng dụng thực hiện các xử lý chung trước và sau servlet, chẳng hạn xác thực, phân quyền, CORS, logging hoặc bổ sung correlation ID.

Luồng đơn giản:

~~~mermaid
flowchart LR
    Valve["Wrapper Valve"] --> F1["Authentication Filter"]
    F1 --> F2["Authorization Filter"]
    F2 --> F3["Logging Filter"]
    F3 --> Servlet["OrderServlet"]
    Servlet --> F3
    F3 --> F2
    F2 --> F1
    F1 --> Valve
~~~

Mỗi Filter có thể:

- Đọc thông tin request.
- Từ chối request và tự tạo response.
- Đặt attribute để thành phần sau sử dụng.
- Gọi Filter tiếp theo bằng **chain.doFilter**.
- Xử lý hoặc bổ sung response sau khi thành phần tiếp theo trả về.

Nếu một Filter không gọi **chain.doFilter**, các Filter tiếp theo và servlet đích sẽ không được gọi trong nhánh xử lý đó. Đây là nguyên nhân thường gặp khi request bị chặn ở lớp xác thực hoặc kiểm tra quyền.

Ví dụ một Filter ghi nhận thời gian xử lý:

~~~java
public class TimingFilter implements Filter {
    @Override
    public void doFilter(
            ServletRequest request,
            ServletResponse response,
            FilterChain chain
    ) throws IOException, ServletException {
        long started = System.nanoTime();
        try {
            chain.doFilter(request, response);
        } finally {
            long elapsedNanos = System.nanoTime() - started;
            // Ghi elapsedNanos cùng request ID vào hệ thống logging.
        }
    }
}
~~~

Ví dụ này minh họa vị trí của Filter trong luồng xử lý. Trong ứng dụng thực tế, nên dùng logging framework và cơ chế correlation thống nhất thay vì ghi log trực tiếp bằng **System.out**.

Servlet đích thường xử lý request qua phương thức **service**; với **HttpServlet**, phương thức này điều phối đến **doGet**, **doPost**, **doPut**, **doDelete** hoặc phương thức tương ứng theo HTTP method. Servlet có thể gọi service, repository hoặc các thành phần nghiệp vụ khác để tạo kết quả.

## 6. Các nhánh xử lý đặc biệt

Không phải mọi request đều đi đến một servlet nghiệp vụ giống nhau. Mapper và Servlet container có thể dẫn đến các nhánh khác.

### 6.1. Tài nguyên tĩnh

Nếu URL được ánh xạ đến DefaultServlet, Tomcat có thể phục vụ tệp tĩnh từ tài nguyên của ứng dụng, ví dụ CSS, JavaScript, ảnh hoặc trang HTML. Khi đó request vẫn đi qua Connector, CoyoteAdapter, Mapper và pipeline Catalina; điểm khác biệt là servlet cuối cùng là DefaultServlet.

### 6.2. JSP và Jasper

Nếu request được ánh xạ đến **JspServlet**, Jasper đảm nhiệm việc dịch và biên dịch JSP thành servlet Java khi cần. Servlet được sinh ra vẫn chạy trong Catalina. Vì vậy, Jasper là nhánh xử lý của request trong servlet container chứ không phải một server riêng nằm ngoài đường đi HTTP.

### 6.3. Forward, Include và Error Dispatch

Một ứng dụng có thể điều hướng nội bộ bằng **RequestDispatcher**:

- **forward** chuyển quyền xử lý sang tài nguyên khác trong cùng ứng dụng.
- **include** đưa nội dung từ tài nguyên khác vào response hiện tại.
- **ERROR** dispatch được sử dụng khi container chuyển đến error page theo cấu hình.

Đây là các kiểu dispatch trong cùng mô hình Servlet. Chúng có thể kích hoạt Filter tùy theo dispatcher type được khai báo trong filter mapping. Request nội bộ không cần tạo một kết nối TCP mới từ trình duyệt.

### 6.4. Async Servlet

Với Servlet asynchronous processing, ứng dụng có thể gọi **request.startAsync()** để kéo dài vòng đời request vượt ra ngoài lần gọi servlet ban đầu. Servlet và các Filter tham gia chuỗi xử lý phải cho phép async; nếu không, lời gọi này có thể bị từ chối. Thread xử lý ban đầu có thể được trả về pool trong khi tác vụ nền tiếp tục chạy. Khi hoàn tất, ứng dụng có thể ghi response hoặc yêu cầu dispatch lại.

Do đó, không nên giả định một request luôn chiếm một worker thread từ đầu đến cuối. Khi điều tra timeout hoặc thread pool, cần xem cả thời gian xử lý đồng bộ, thời gian chờ bất đồng bộ và các tác vụ nền.

## 7. Response đi ngược qua các tầng

Khi Servlet tạo kết quả, response quay lại qua các lớp đã tham gia:

1. Servlet ghi status, header và body vào **HttpServletResponse**.
2. Các Filter đã gọi **chain.doFilter** có thể tiếp tục xử lý response sau khi servlet trả về.
3. Wrapper, Context, Host và Engine pipeline hoàn tất các Valve theo chiều quay lui của lời gọi.
4. Catalina trả kết quả qua CoyoteAdapter.
5. Coyote Processor mã hóa response theo giao thức đang dùng.
6. Endpoint ghi dữ liệu lên socket; máy khách nhận status, header và body.

Response có thể được buffer. Khi buffer đầy, ứng dụng flush hoặc response được commit, status và header thường không còn có thể thay đổi. Vì vậy, lỗi kiểu **response already committed** thường xuất hiện khi mã ứng dụng cố sửa header hoặc chuyển hướng sau khi body đã được gửi.

Sơ đồ hai chiều:

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant C as Coyote Connector
    participant A as CoyoteAdapter
    participant M as Catalina Mapper
    participant P as Engine/Host/Context/Wrapper Pipeline
    participant F as Filter Chain
    participant S as Servlet

    B->>C: TCP/TLS + HTTP request
    C->>A: Parsed Coyote request
    A->>M: Map host, context, wrapper
    M-->>A: Mapping result
    A->>P: Invoke Engine pipeline
    P->>F: Invoke application filters
    F->>S: Invoke target servlet
    S-->>F: Status, headers, body
    F-->>P: Filter post-processing
    P-->>A: Catalina response
    A-->>C: Coyote response
    C-->>B: HTTP response bytes
~~~

Thứ tự trong sơ đồ là luồng khái niệm cho một request thông thường. Async, error dispatch, include/forward và streaming có thể làm vòng đời hoặc thứ tự callback phức tạp hơn.

## 8. Thread, connection và request không phải một khái niệm

Khi vận hành Tomcat, cần phân biệt ba đối tượng:

- **Connection** là kết nối mạng giữa client và connector. Một connection có thể tồn tại lâu hơn một request.
- **Request** là một lần trao đổi HTTP logic. HTTP/1.1 keep-alive cho phép tái sử dụng connection; HTTP/2 có thể mang nhiều request stream trên cùng connection.
- **Thread** là đơn vị thực thi công việc. Tomcat dùng cơ chế I/O và executor để xử lý kết nối/request; một request không nhất thiết sở hữu một thread trong toàn bộ vòng đời.

Với connector NIO, Poller có thể theo dõi sự kiện socket mà không cần một thread chờ riêng cho mỗi kết nối. Khi dữ liệu sẵn sàng, công việc xử lý được đưa đến executor hoặc cơ chế thực thi tương ứng. Cấu hình **maxThreads**, **maxConnections**, **acceptCount** và giới hạn connector ảnh hưởng các điểm khác nhau của năng lực tiếp nhận và xử lý.

| Tham số/khái niệm | Ảnh hưởng |
|---|---|
| **maxConnections** | Số kết nối đồng thời mà connector quản lý theo cấu hình |
| **maxThreads** | Số thread xử lý tối đa trong executor/pool liên quan |
| **acceptCount** | Độ dài hàng đợi kết nối chờ khi các request-processing thread đều bận; kết nối mới có thể bị từ chối khi hàng đợi đầy |
| Keep-alive | Tái sử dụng connection cho nhiều request HTTP/1.1 |
| HTTP/2 streams | Nhiều luồng request logic cùng chia sẻ một connection |
| Servlet async | Cho phép tách thời gian chờ/tác vụ nền khỏi thread xử lý ban đầu |

Các tham số trên có quan hệ với nhau nhưng không thể thay thế nhau. Tăng **maxThreads** không tự động giải quyết giới hạn database pool, CPU, lock hoặc độ trễ từ dịch vụ phụ thuộc. Cần đối chiếu thread usage, connection count, request latency và tài nguyên downstream.

## 9. Session và thông tin request trong đường đi

Session là trạng thái phía máy chủ gắn với một ứng dụng web. Trình duyệt thường gửi session ID qua cookie như **JSESSIONID**; cookie đi cùng request HTTP, còn việc tìm hoặc tạo session được thực hiện ở tầng Catalina thông qua session Manager của Context.

Trong luồng xử lý:

1. Coyote tiếp nhận HTTP request và các header, trong đó có header Cookie.
2. Catalina xây dựng request cho ứng dụng và truy cập session theo cơ chế của container.
3. Ứng dụng đọc hoặc cập nhật dữ liệu trong **HttpSession**.
4. Response có thể gửi lại cookie hoặc thuộc tính session cần thiết.
5. Coyote gửi header và body qua giao thức HTTP.

Khi request đi qua reverse proxy, thông tin địa chỉ client, scheme và host có thể bị thay đổi hoặc được truyền trong các header như **Forwarded** hay 'X-Forwarded-*'. Tomcat chỉ nên tin các header này khi proxy và Valve xử lý forwarded header được cấu hình đúng, giới hạn rõ proxy đáng tin cậy. Cấu hình sai có thể làm log ghi IP sai, redirect sang HTTP thay vì HTTPS hoặc tạo URL tuyệt đối không đúng.

## 10. Ví dụ lần theo request trong production

Giả sử người dùng truy cập:

~~~http
GET /shop/api/orders/42 HTTP/1.1
Host: shop.example.com
Cookie: JSESSIONID=abc123
Accept: application/json
~~~

Tomcat có Service tên **Catalina**, Connector HTTPS trên cổng 8443 và Engine tên **Catalina**. Engine có Host **shop.example.com**; Host này chứa ứng dụng **/shop**, trong đó servlet **OrderServlet** được ánh xạ với '/api/*'.

Đường đi:

1. **Kết nối:** máy khách thiết lập TCP và TLS đến Connector. TLS được thương lượng trước khi request HTTP được xử lý.
2. **Giao thức:** Coyote nhận dữ liệu HTTP, phân tích method, URI và header; Catalina cung cấp cookie đã nhận cho ứng dụng qua request API.
3. **Chuyển đổi:** CoyoteAdapter tạo request/response tương ứng cho Catalina.
4. **Ánh xạ:** Mapper chọn Host **shop.example.com**, Context **/shop** và Wrapper **OrderServlet**.
5. **Pipeline:** Engine, Host, Context và Wrapper pipeline lần lượt chạy các Valve đã cấu hình.
6. **Filter:** Filter xác thực đọc session hoặc token; Filter phân quyền kiểm tra quyền truy cập order; Filter logging ghi request ID.
7. **Servlet:** **OrderServlet** đọc path info **/orders/42**, gọi tầng nghiệp vụ và tạo JSON response.
8. **Trả kết quả:** Filter hậu xử lý, Valve hoàn tất, adapter trả response cho Coyote, Connector gửi status/header/body về client.

Bảng dưới đây giúp khoanh vùng nếu cùng request gặp lỗi:

| Dấu hiệu | Thành phần cần kiểm tra trước |
|---|---|
| Không mở được TCP connection | Listener, cổng, firewall, Endpoint và Connector |
| TLS handshake thất bại | TLS cấu hình trên Connector, chứng thư và SNI |
| HTTP 400 do request không hợp lệ | Coyote protocol parser và giới hạn header/request |
| Host không được chọn như mong muốn | Host/Alias, defaultHost, Host header và reverse proxy |
| 404 dù ứng dụng đã chạy | Context path, deployment name và servlet mapping |
| Request dừng trước Servlet | Valve, Filter, authentication/authorization |
| Servlet không được khởi tạo | Wrapper, class loading và lỗi khởi động ứng dụng |
| Session không được tìm thấy | Cookie, Context Manager, session timeout và ứng dụng |
| Response 500 | Exception trong Filter/Servlet, error page và log ứng dụng |
| Response chậm dù CPU thấp | Thread pool, database pool, downstream call và tác vụ async |

## 11. Cách quan sát đường đi của request

Không có một log duy nhất thể hiện toàn bộ đồ thị. Nên kết hợp log ở các ranh giới:

- **Access log qua AccessLogValve:** ghi method, URI, status, thời gian xử lý và thông tin client theo cấu hình.
- **Application log:** ghi request ID, user/context phù hợp, servlet/controller và lỗi nghiệp vụ.
- **Metrics:** theo dõi active threads, current/max connections, request count, error rate, latency và pool usage.
- **Thread dump:** hữu ích khi nghi ngờ thread bị block, deadlock hoặc cạn worker.
- **Network/TLS diagnostics:** kiểm tra listener, handshake, proxy và giao thức khi request chưa đến ứng dụng.

Một request ID nên được tạo hoặc tiếp nhận tại ranh giới tin cậy, truyền xuyên qua Filter và các lời gọi downstream, rồi xuất hiện trong log. Khi dùng reverse proxy, cần xác định rõ header request ID nào được tin cậy và tránh để client tùy ý giả mạo danh tính truy vết.

Khi điều tra, hãy lần theo thứ tự từ ngoài vào trong: kết nối và giao thức, adapter và mapping, pipeline, filter, servlet, dependency, rồi quay lại response. Cách này giúp xác định request đã dừng ở ranh giới nào.

## 12. Ghi nhớ đồ thị và đường đi

Có thể nhớ kiến trúc Tomcat qua hai chuỗi:

**Cây cấu hình:**

**Server → Service → Engine → Host → Context → Wrapper**

Connector được Service nhóm cùng Engine; Connector là đầu vào mạng của Service.

**Đường đi request:**

**Connector/Coyote → CoyoteAdapter → Mapper → Engine/Host/Context/Wrapper Pipelines → Filter Chain → Servlet → Response**

- Nếu lỗi xảy ra trước khi request vào Catalina, kiểm tra Connector, protocol handler, Endpoint và Coyote.
- Nếu request vào Tomcat nhưng chọn sai ứng dụng hoặc servlet, kiểm tra Mapper, Host, Context và servlet mapping.
- Nếu request đã đến container nhưng bị chặn hoặc xử lý sai, kiểm tra Valve, Filter, Servlet và các dependency.
- Nếu ứng dụng đã tạo response nhưng client nhận sai hoặc không nhận được, kiểm tra commit/buffer, adapter, protocol handler, kết nối và reverse proxy.

Nắm được đồ thị cấu hình cùng đường đi hai chiều của request là nền tảng để đọc cấu hình Tomcat, thiết kế logging/monitoring và khoanh vùng sự cố production theo đúng thành phần chịu trách nhiệm.

