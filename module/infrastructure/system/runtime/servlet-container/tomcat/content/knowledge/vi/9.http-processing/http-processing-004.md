# Chuỗi Valve trước khi vào ứng dụng

Trong Apache Tomcat, Valve là thành phần xử lý request ở cấp container. Valve có thể ghi log, kiểm tra địa chỉ client, chuẩn hóa thông tin proxy, áp dụng chính sách truy cập hoặc kết thúc request trước khi request đi vào web application. Tomcat tổ chức các Valve thành Pipeline gắn với từng Container như Engine, Host, Context và Wrapper.

Một request thường đi qua Pipeline của Engine, Host, Context rồi Wrapper. Ở mỗi cấp, các Valve được gọi trước Basic Valve của cấp đó. Basic Valve thực hiện việc chuyển request xuống Container con tiếp theo. Khi request tới Wrapper, StandardWrapperValve gọi Servlet Filter chain rồi mới đến servlet. Do đó Valve tạo thành lớp xử lý riêng của Tomcat nằm trước Filter và servlet.

Muốn cấu hình đúng, cần hiểu Pipeline ở từng cấp, thứ tự gọi Valve, cách luồng xử lý quay ngược khi response được tạo và ranh giới giữa Valve với Servlet Filter.

## 1. Valve và Pipeline là gì?

Valve là một thành phần trong kiến trúc Catalina. Nó nhận Coyote Request và Response, thực hiện một công việc rồi có thể chuyển quyền xử lý cho Valve kế tiếp trong Pipeline.

Pipeline là chuỗi Valve thuộc về một Container. Các Container trong cây Catalina có Pipeline riêng:

- **Engine Pipeline:** áp dụng chính sách ở phạm vi toàn Engine và các Host bên dưới.
- **Host Pipeline:** áp dụng cho các web application thuộc một virtual host.
- **Context Pipeline:** áp dụng cho một web application.
- **Wrapper Pipeline:** áp dụng ở phạm vi một servlet wrapper.

Mỗi Pipeline có các Valve được thêm vào và một Basic Valve ở cuối. Basic Valve là thành phần mặc định chuyển request đến Container con hoặc bước xử lý tiếp theo. Các Valve tùy chỉnh thường chạy trước Basic Valve.

Ví dụ, Engine Pipeline có thể chứa AccessLogValve rồi đến StandardEngineValve. StandardEngineValve chọn Host phù hợp và gọi Pipeline của Host. Ở Host, các Valve tùy chỉnh chạy trước StandardHostValve; Basic Valve này tiếp tục chọn Context. Cứ như vậy, request được chuyển sâu hơn đến Wrapper.

## 2. Valve nằm ở đâu trong chuỗi xử lý HTTP?

Valve được gọi sau khi Connector và Coyote đã nhận, phân tích request ở mức giao thức và tạo các đối tượng request/response nội bộ. Coyote Adapter chuyển request vào cây Container của Catalina.

~~~text
Browser / API client
        |
        v
Reverse proxy / Load balancer (nếu có)
        |
        v
Tomcat Connector
        |
        v
Coyote Protocol Processor
        |
        v
Coyote Adapter
        |
        v
Engine Pipeline
  Custom Valves -> StandardEngineValve
        |
        v
Host Pipeline
  Custom Valves -> StandardHostValve
        |
        v
Context Pipeline
  Custom Valves -> StandardContextValve
        |
        v
Wrapper Pipeline
  Custom Valves -> StandardWrapperValve
        |
        v
Servlet Filter chain
        |
        v
Servlet / Controller / Application
~~~

Valve không thay thế Connector. Connector tiếp nhận kết nối và xử lý giao thức HTTP; Valve xử lý request sau khi nó được đưa vào Catalina. Valve cũng không phải Servlet Filter: Filter thuộc web application và hoạt động theo Servlet API, còn Valve là cơ chế riêng của Tomcat ở cấp container.

## 3. Thứ tự gọi Valve trong một Pipeline

Một Pipeline có Valve đầu tiên, các Valve tiếp theo và Basic Valve ở cuối. Trong implementation kế thừa ValveBase, phương thức getNext() trả về Valve kế tiếp. Valve có thể gọi getNext().invoke(request, response) để chuyển request đến bước đó. Basic Valve thực hiện hành động mặc định của Container.

~~~text
Pipeline của Host

Request
   |
   v
RemoteIpValve
   |
   v
RemoteAddrValve
   |
   v
AccessLogValve
   |
   v
StandardHostValve (Basic Valve)
   |
   v
Context Pipeline
~~~

Thứ tự thực tế do thứ tự Valve được cấu hình hoặc thêm vào Pipeline quyết định. Nếu một Valve cần chuẩn hóa request trước khi Valve khác đọc dữ liệu, hãy đặt nó ở vị trí phù hợp. Ví dụ, khi Tomcat đứng sau reverse proxy, RemoteIpValve cần chạy trước Valve ghi log hoặc giới hạn IP nếu các Valve đó cần nhìn thấy địa chỉ client đã được khôi phục.

### Xử lý trước và sau lời gọi tiếp theo

Valve có thể thực hiện công việc trước khi gọi Valve kế tiếp và tiếp tục công việc sau khi lời gọi đó trả về:

~~~java
public void invoke(Request request, Response response)
        throws IOException, ServletException {
    long started = System.nanoTime();
    getNext().invoke(request, response);
    long elapsedNanos = System.nanoTime() - started;
    record(request, response, elapsedNanos);
}
~~~

Đây là mã minh họa cấu trúc, không phải lớp Valve hoàn chỉnh để triển khai. Mã thực tế cần dùng đúng API Tomcat, quản lý tài nguyên và xử lý exception phù hợp.

Khi gọi Valve tiếp theo, request đi sâu xuống các Valve và Container con. Khi xử lý phía dưới kết thúc, luồng điều khiển quay ngược về các Valve phía trên. Vì vậy một Valve có thể đo tổng thời gian xử lý của phần phía sau nó.

### Valve có thể dừng request sớm

Không phải Valve nào cũng phải gọi Valve tiếp theo. Nếu request không hợp lệ hoặc không được phép, Valve có thể tự tạo response rồi kết thúc:

~~~java
if (!isAllowed(request)) {
    response.sendError(HttpServletResponse.SC_FORBIDDEN);
    return;
}
getNext().invoke(request, response);
~~~

Khi Valve trả về mà không gọi bước tiếp theo, các Valve và ứng dụng phía sau sẽ không được thực thi cho request đó. Cơ chế short-circuit này thường được dùng trong access control, maintenance mode hoặc từ chối request theo chính sách.

## 4. Pipeline lồng nhau theo Engine, Host, Context và Wrapper

Một request không chỉ đi qua một chuỗi Valve phẳng duy nhất. Nó đi qua các Pipeline lồng nhau theo cây Container:

1. Engine Pipeline xử lý request ở phạm vi Service/Engine.
2. Basic Valve của Engine chọn Host dựa trên hostname.
3. Host Pipeline xử lý request ở phạm vi virtual host.
4. Basic Valve của Host chọn Context dựa trên context path.
5. Context Pipeline xử lý request ở phạm vi web application.
6. Basic Valve của Context xác định Wrapper theo servlet mapping.
7. Wrapper Pipeline xử lý ở phạm vi servlet wrapper.
8. Basic Valve của Wrapper gọi Filter chain và servlet.

~~~mermaid
flowchart TD
    A["Coyote Adapter"] --> E["Engine Pipeline"]
    E --> E1["Engine Valves"]
    E1 --> EB["StandardEngineValve"]
    EB --> H["Host Pipeline"]
    H --> H1["Host Valves"]
    H1 --> HB["StandardHostValve"]
    HB --> C["Context Pipeline"]
    C --> C1["Context Valves"]
    C1 --> CB["StandardContextValve"]
    CB --> W["Wrapper Pipeline"]
    W --> W1["Wrapper Valves"]
    W1 --> WB["StandardWrapperValve"]
    WB --> F["Servlet Filter chain"]
    F --> S["Servlet / Application"]
~~~

Các Basic Valve tiêu chuẩn có nhiệm vụ chuyển request xuống cấp con. StandardEngineValve chọn Host; StandardHostValve chọn Context; StandardContextValve chọn Wrapper; StandardWrapperValve khởi chạy Filter chain và servlet. Tên lớp và chi tiết nội bộ cần được đối chiếu với phiên bản Tomcat đang vận hành.

Không phải ứng dụng nào cũng có Valve tùy chỉnh ở cả bốn cấp. Cấu hình thường gặp nhất là Engine, Host hoặc Context. Wrapper Pipeline tồn tại trong mô hình Container, nhưng việc cấu hình Valve ở cấp Wrapper không phổ biến như các cấp trên.

## 5. Phạm vi áp dụng của Valve

Vị trí đặt Valve quyết định phạm vi request chịu ảnh hưởng:

| Vị trí | Phạm vi | Ví dụ sử dụng |
|---|---|---|
| Engine | Các Host và Context thuộc Engine | Chính sách chung |
| Host | Các Context thuộc một virtual host | Giới hạn IP cho một domain |
| Context | Một web application | Chính sách riêng cho ứng dụng |
| Wrapper | Một servlet cụ thể | Xử lý đặc thù nếu cấu hình hỗ trợ |

Đặt Valve ở Engine có thể ảnh hưởng tất cả Host. Một biểu thức allow/deny sai ở cấp Engine có thể làm nhiều ứng dụng không truy cập được. Vì vậy cần kiểm tra phạm vi và thứ tự trước khi triển khai.

## 6. Một số Valve có sẵn thường gặp

Tomcat cung cấp nhiều Valve phục vụ logging, bảo mật, xử lý proxy và chẩn đoán. Tên lớp và thuộc tính cần đối chiếu với tài liệu đúng phiên bản.

AccessLogValve ghi access log. RemoteAddrValve kiểm soát địa chỉ remote. RemoteIpValve khôi phục địa chỉ client và scheme từ forwarded headers đáng tin cậy. RewriteValve viết lại URL. ErrorReportValve kiểm soát error report. StuckThreadDetectionValve phát hiện request xử lý lâu bất thường.

| Valve | Công dụng | Lưu ý |
|---|---|---|
| AccessLogValve | Ghi access log cho request và response | Chọn pattern, vị trí và chính sách lưu log phù hợp |
| RemoteAddrValve | Cho phép/từ chối request dựa trên địa chỉ remote | Cần hiểu remote address thực tế khi có proxy |
| RemoteCIDRValve | Kiểm soát truy cập theo CIDR | Dễ biểu đạt subnet hơn regex trong nhiều trường hợp |
| RemoteIpValve | Khôi phục địa chỉ client, scheme và thông tin proxy | Chỉ tin proxy được cấu hình và kiểm soát |
| RewriteValve | Viết lại URL theo quy tắc | Kiểm tra thứ tự và tránh vòng lặp rewrite |
| ErrorReportValve | Kiểm soát nội dung error report do Tomcat tạo | Không để lộ thông tin server trong production |
| StuckThreadDetectionValve | Phát hiện request xử lý lâu bất thường | Dùng để quan sát |

### AccessLogValve

AccessLogValve ghi lại thông tin request/response như client address, method, URI, status, số byte và thời gian xử lý. Nó thường được đặt ở Host hoặc Engine để áp dụng cho nhiều request.

Ví dụ:

~~~xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="access"
       suffix=".log"
       pattern="%a %l %u %t &quot;%r&quot; %s %b %D" />
~~~

Một số token trong pattern:

- %a: địa chỉ IP remote theo request hiện tại.
- %t: thời điểm request.
- %r: request line.
- %s: status response.
- %b: số byte response, có thể là dấu gạch ngang nếu không có body.
- %D: thời gian xử lý tính bằng millisecond.

Pattern trên chỉ là ví dụ. Access log có thể chứa URI, query string, địa chỉ IP hoặc định danh người dùng. Không ghi token, mật khẩu, cookie session hoặc dữ liệu nhạy cảm vào log; kiểm soát quyền đọc và thời gian lưu.

### RemoteAddrValve

RemoteAddrValve áp dụng allow/deny theo địa chỉ remote. Ví dụ chỉ cho phép loopback truy cập một endpoint quản trị:

~~~xml
<Valve className="org.apache.catalina.valves.RemoteAddrValve"
       allow="127\.0\.0\.1|::1" />
~~~

Biểu thức allow và deny sử dụng quy tắc pattern của Valve; cần kiểm tra cách pattern được áp dụng trong phiên bản Tomcat. Ví dụ trên không phải chính sách đầy đủ cho mọi hệ thống. Nếu Tomcat nằm sau reverse proxy, remote address mà Valve nhìn thấy có thể là IP proxy thay vì IP client.

Không dùng RemoteAddrValve làm cơ chế xác thực duy nhất cho ứng dụng nhạy cảm. Kiểm soát mạng cần kết hợp xác thực, phân quyền, firewall và giới hạn truy cập cổng quản trị.

### RemoteIpValve khi đứng sau reverse proxy

Khi TLS kết thúc tại reverse proxy, Tomcat có thể nhận kết nối HTTP nội bộ từ proxy. Nếu ứng dụng nhìn thấy scheme là HTTP hoặc remote address là IP proxy, log, redirect và cookie bảo mật có thể sai.

RemoteIpValve có thể đọc các forwarded headers do proxy đáng tin cậy thiết lập, rồi điều chỉnh thông tin request mà ứng dụng và các Valve phía sau sử dụng.

Ví dụ minh họa:

~~~xml
<Valve className="org.apache.catalina.valves.RemoteIpValve"
       internalProxies="10\.0\.0\.10|10\.0\.0\.11"
       remoteIpHeader="x-forwarded-for"
       protocolHeader="x-forwarded-proto"
       protocolHeaderHttpsValue="https" />
~~~

Các địa chỉ trong ví dụ là placeholder cho proxy nội bộ của hệ thống. Thay bằng địa chỉ hoặc pattern chính xác của proxy được tin cậy. RemoteIpValve nhận diện proxy dựa trên địa chỉ kết nối và cấu hình tin cậy; reverse proxy phải ghi đè hoặc làm sạch các forwarded headers do client gửi vào. Backend Tomcat cũng nên giới hạn network access để chỉ proxy hợp lệ kết nối được. Nếu client có thể tự giả mạo X-Forwarded-For hoặc X-Forwarded-Proto, việc tin các header đó có thể làm sai log và chính sách bảo mật.

Khi cần kết hợp RemoteIpValve với RemoteAddrValve hoặc AccessLogValve, đặt RemoteIpValve trước các Valve cần dùng địa chỉ client/scheme đã được khôi phục. Kiểm tra thứ tự cấu hình và xác nhận bằng một request thử từ mạng tin cậy lẫn mạng không tin cậy.

## 7. Cấu hình Valve trong server.xml

Valve thường được khai báo như phần tử con của Engine, Host hoặc Context tương ứng. Ví dụ sau đặt RemoteIpValve và AccessLogValve ở cấp Engine, sau đó áp dụng RemoteAddrValve riêng cho Host:

~~~xml
<Service name="Catalina">
    <Connector port="8080" protocol="HTTP/1.1" />

    <Engine name="Catalina" defaultHost="localhost">
        <Valve className="org.apache.catalina.valves.RemoteIpValve"
        internalProxies="10\.0\.0\.10|10\.0\.0\.11"
               remoteIpHeader="x-forwarded-for"
               protocolHeader="x-forwarded-proto"
               protocolHeaderHttpsValue="https" />

        <Valve className="org.apache.catalina.valves.AccessLogValve"
               directory="logs"
               prefix="engine_access"
               suffix=".log"
               pattern="%a %t &quot;%r&quot; %s %b %D" />

        <Host name="localhost" appBase="webapps">
            <Valve className="org.apache.catalina.valves.RemoteAddrValve"
                   allow="127\.0\.0\.1|::1" />
        </Host>
    </Engine>
</Service>
~~~

Ví dụ này minh họa vị trí lồng nhau và thứ tự Valve, không phải cấu hình production dùng chung. Nếu chỉ cho phép loopback ở Host localhost, request từ proxy bên ngoài sẽ bị từ chối sau khi RemoteIpValve khôi phục địa chỉ client, trừ khi allowlist được cập nhật theo các địa chỉ client thực tế cần cho phép. Hãy thiết kế allowlist theo topology thực tế, không sao chép nguyên mẫu.

Với Context, có thể cấu hình Valve trong context descriptor phù hợp. Trong triển khai thông thường, nên quản lý Context qua file descriptor riêng dưới conf/Catalina/localhost hoặc cơ chế deploy phù hợp, thay vì thêm từng Context vào server.xml nếu không cần thiết. Cần kiểm tra tài liệu phiên bản Tomcat về vị trí và quy tắc cấu hình Context.

## 8. Valve và Servlet Filter khác nhau thế nào?

Valve và Filter đều có thể xử lý request trước servlet, nhưng thuộc hai tầng khác nhau:

| Tiêu chí | Tomcat Valve | Servlet Filter |
|---|---|---|
| API | API riêng của Tomcat/Catalina | Servlet API chuẩn |
| Phạm vi | Engine, Host, Context hoặc Wrapper Pipeline | Web application và URL/dispatcher mapping của ứng dụng |
| Vị trí trong luồng | Trước Filter chain và servlet | Sau khi request đã được định tuyến vào web application, trước servlet |
| Cấu hình | server.xml, Context descriptor hoặc cơ chế quản trị phù hợp | web.xml, annotation hoặc programmatic registration |
| Tính di động | Gắn với Tomcat và phiên bản/API tương ứng | Có thể dùng trên servlet container tương thích |
| Use case | Access log, remote IP, chính sách container, rewrite | Authentication ứng dụng, encoding, CORS, correlation ID, kiểm tra request theo nghiệp vụ |

Ví dụ, nếu cần ghi access log chung cho nhiều web application trên một Host, AccessLogValve là lựa chọn phù hợp. Nếu cần kiểm tra quyền truy cập theo vai trò người dùng của một ứng dụng, Servlet Filter hoặc cơ chế security của framework thường phù hợp hơn.

Một request có thể đi qua nhiều Valve rồi tiếp tục qua nhiều Filter. Nếu Valve từ chối request trước khi vào Context, Filter của ứng dụng sẽ không được gọi. Nếu Valve cho phép request đi tiếp, Filter chain tiếp tục áp dụng các quy tắc ở tầng web application.

## 9. Thứ tự Valve và cách tránh lỗi cấu hình

Thứ tự Valve có thể làm thay đổi kết quả xử lý:

- Valve chuẩn hóa remote address cần chạy trước Valve kiểm soát IP.
- Valve tạo request attribute cần chạy trước Valve hoặc ứng dụng đọc attribute đó.
- AccessLogValve nên đặt ở vị trí có thể quan sát request/response mà hệ thống cần ghi.
- Valve có khả năng short-circuit cần được đặt ở vị trí phù hợp để tránh chạy các xử lý không cần thiết.

Các nguyên tắc khi cấu hình:

1. Xác định chính xác cấp Pipeline cần áp dụng: Engine, Host hay Context.
2. Ghi rõ thứ tự các Valve và dữ liệu mỗi Valve tạo ra/đọc vào.
3. Tránh thêm cùng một chính sách ở nhiều cấp nếu không có lý do.
4. Thử nghiệm cả request được phép, request bị từ chối và request có lỗi.
5. Kiểm tra response status, header, access log và application log sau thay đổi.
6. Với Valve liên quan proxy, thử cả request từ proxy hợp lệ và request cố giả mạo forwarded headers.

Một lỗi thường gặp là đặt RemoteAddrValve trước RemoteIpValve. Khi đó RemoteAddrValve có thể nhìn thấy địa chỉ của reverse proxy và từ chối request hợp lệ hoặc cho phép sai phạm vi. Một lỗi khác là đặt allowlist ở Engine quá hẹp, khiến toàn bộ Host phía sau bị ảnh hưởng.

## 10. Bảo mật khi sử dụng Valve

Valve có thể chạy trước ứng dụng và tác động nhiều web application. Cấu hình sai có thể làm lộ thông tin hoặc khóa truy cập toàn bộ hệ thống.

### Không tin forwarded headers từ mọi client

X-Forwarded-For, X-Forwarded-Proto và X-Forwarded-Host không tự động đáng tin. Chỉ chấp nhận các header do proxy được kiểm soát thiết lập; giới hạn kết nối trực tiếp đến backend và cấu hình internalProxies/trustedProxies đúng topology.

### Không để access log chứa bí mật

Tránh ghi Authorization, cookie, session ID nguyên vẹn, password, token, thông tin thẻ hoặc payload nhạy cảm. Nếu cần correlation, sử dụng request ID không mang bí mật và mask các trường nhạy cảm ở application logging.

### Giới hạn quyền quản trị

RemoteAddrValve có thể bổ sung lớp hạn chế IP cho endpoint quản trị, nhưng cần kết hợp xác thực mạnh, phân quyền, firewall và network segmentation. Không công khai cổng quản trị Tomcat chỉ vì đã cấu hình một Valve.

### Kiểm soát error report

Trong production, cấu hình error report để không trả stack trace, thông tin phiên bản hoặc chi tiết nội bộ cho client. ErrorReportValve có thể tham gia xử lý response lỗi do Tomcat tạo, nhưng lỗi do ứng dụng tạo có thể cần được xử lý thêm ở exception handler của ứng dụng.

## 11. Hiệu năng và khả năng quan sát

Mỗi request đi qua các Valve thuộc các Pipeline tương ứng. Valve chạy càng nhiều công việc đồng bộ thì thời gian xử lý request càng tăng.

Nên:

- Giữ logic Valve ngắn và có chi phí dự đoán được.
- Tránh gọi database hoặc API bên ngoài trong Valve.
- Tránh regex phức tạp hoặc thao tác chuỗi trên payload lớn.
- Dùng logger bất đồng bộ hoặc hệ thống thu log phù hợp khi access log có lưu lượng cao, đồng thời kiểm soát nguy cơ mất log.
- Không lưu state mutable dùng chung giữa các request nếu không đồng bộ an toàn.
- Đảm bảo Valve giải phóng tài nguyên và xử lý exception đúng cách.

Để quan sát, kết hợp:

- AccessLogValve: status, URI, bytes và thời gian request.
- Application log: request ID, controller/servlet và exception.
- JMX/metrics: số request, latency, thread pool và trạng thái Connector.
- Distributed tracing: thời gian ở proxy, Tomcat, ứng dụng và dependency.

Nếu access log ghi request nhưng application log không có request ID tương ứng, hãy kiểm tra Valve có short-circuit, Filter có được gọi hay request bị lỗi trong quá trình định tuyến. Nếu application log có request nhưng access log thiếu, kiểm tra vị trí/điều kiện của AccessLogValve và cấu hình logging.

## 12. Chẩn đoán sự cố liên quan Valve

| Triệu chứng | Khả năng | Cách kiểm tra |
|---|---|---|
| Request nhận 403 trước khi vào ứng dụng | RemoteAddrValve hoặc Valve kiểm soát truy cập | Kiểm tra allow/deny, remote address và thứ tự RemoteIpValve |
| Access log ghi IP proxy thay vì IP client | Forwarded headers chưa được xử lý hoặc proxy không đáng tin | Kiểm tra RemoteIpValve, internalProxies/trustedProxies và header do proxy gửi |
| Redirect tạo URL HTTP dù client dùng HTTPS | Scheme/secure chưa được khôi phục sau TLS termination | Kiểm tra protocolHeader và cấu hình proxy |
| Filter của ứng dụng không được gọi | Valve trước Context đã short-circuit hoặc request chưa vào đúng Context | Kiểm tra log Valve, status, Engine/Host/Context mapping |
| Một số Host bị chặn đồng loạt | Valve đặt ở Engine có allow/deny không phù hợp | Kiểm tra phạm vi Pipeline và request remote address |
| Response lỗi chứa thông tin server | Error report hoặc exception handler chưa được cấu hình phù hợp | Kiểm tra ErrorReportValve và xử lý exception ứng dụng |
| Latency tăng sau khi thêm Valve | Logic Valve blocking hoặc tốn CPU | Đo thời gian từng bước, thread dump và trace |
| Rewrite lặp hoặc sai URL | RewriteValve rule hoặc thứ tự rewrite | Kiểm tra rewrite.config, redirect và URI sau mỗi bước |

### Quy trình khoanh vùng

1. Ghi lại URL, method, thời điểm, request ID và response status.
2. Kiểm tra request có đến Connector và Coyote Adapter không.
3. Xác định Engine, Host và Context mà request được định tuyến tới.
4. Kiểm tra danh sách Valve ở từng Pipeline và thứ tự thực thi.
5. Tìm Valve có thể short-circuit hoặc thay đổi request/response.
6. Đối chiếu AccessLogValve, application log và proxy log.
7. Tắt hoặc điều chỉnh một Valve trong môi trường kiểm thử để xác nhận giả thuyết.
8. Triển khai thay đổi theo phạm vi nhỏ và theo dõi status, latency, error rate.

Không nên xóa hàng loạt Valve khi gặp lỗi. Hãy xác định Valve và Pipeline cụ thể để tránh làm mất logging hoặc chính sách bảo mật cần thiết.

## 13. Ví dụ thực tế: request đi qua Valve trước Filter

Giả sử Tomcat có Host app.example.com, ứng dụng Context /orders và một request từ người dùng bên ngoài đi qua Nginx:

~~~text
Browser
  |
  v
Nginx
  |  X-Forwarded-For / X-Forwarded-Proto
  v
Tomcat Connector
  |
  v
Engine Pipeline
  |-- RemoteIpValve: khôi phục client IP và HTTPS scheme
  |-- AccessLogValve: ghi request và thời gian
  v
Host Pipeline: app.example.com
  |-- RemoteAddrValve: kiểm tra chính sách IP
  v
Context Pipeline: /orders
  |-- Valve riêng của ứng dụng (nếu có)
  v
Wrapper / StandardWrapperValve
  |
  v
Servlet Filter chain
  |-- Authentication / CORS / Logging Filter
  v
Orders Servlet / Controller
~~~

Khi request đến, RemoteIpValve nhận diện proxy dựa trên địa chỉ kết nối đã được cấu hình tin cậy và khôi phục thông tin client. AccessLogValve ghi thông tin đã được chuẩn hóa. RemoteAddrValve áp dụng chính sách truy cập cho Host. Nếu request được phép, Context và Wrapper tiếp tục định tuyến đến servlet; Filter chain xử lý các quy tắc ở cấp ứng dụng.

Nếu RemoteAddrValve từ chối request, Filter và controller của ứng dụng sẽ không chạy. Nếu Valve cho phép nhưng Authentication Filter từ chối, request đã vào web application nhưng chưa đến controller. Hai trường hợp có thể cùng trả 403, nhưng vị trí và log chẩn đoán khác nhau.

## 14. Checklist triển khai Valve

1. Xác định mục đích: logging, remote IP, access control, rewrite hay diagnostics.
2. Chọn Pipeline phù hợp: Engine, Host hoặc Context.
3. Kiểm tra API và thuộc tính Valve theo đúng phiên bản Tomcat.
4. Sắp xếp thứ tự Valve theo dữ liệu đầu vào/đầu ra của từng thành phần.
5. Nếu có reverse proxy, xác định proxy nào được tin cậy và cách làm sạch forwarded headers.
6. Kiểm tra allow/deny từ cả địa chỉ hợp lệ lẫn không hợp lệ.
7. Bảo vệ log, tránh ghi credential, cookie và dữ liệu nhạy cảm.
8. Đo overhead của Valve trên workload đại diện.
9. Kiểm thử short-circuit, exception và response header/status.
10. Ghi lại cấu hình, phạm vi tác động và cách rollback.

## Kết luận

Valve là cơ chế xử lý request riêng của Tomcat, được tổ chức thành Pipeline tại Engine, Host, Context và Wrapper. Request đi qua các Valve của từng cấp trước khi Basic Valve chuyển nó xuống cấp tiếp theo; đến Wrapper, Tomcat gọi Filter chain rồi servlet. Valve có thể quan sát, thay đổi hoặc từ chối request, và phần xử lý sau lời gọi tiếp theo sẽ chạy khi response quay ngược lên chuỗi. Chọn đúng cấp Pipeline, đúng thứ tự và đúng ranh giới tin cậy của proxy giúp triển khai logging, access control và các chính sách container mà không làm sai luồng xử lý của ứng dụng.
