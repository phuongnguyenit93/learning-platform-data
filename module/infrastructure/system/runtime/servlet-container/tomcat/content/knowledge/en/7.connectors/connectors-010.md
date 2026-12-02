# AJP Connector và vai trò khi tích hợp web server

Apache Tomcat có thể nhận HTTP trực tiếp từ trình duyệt, nhưng trong nhiều hệ thống production, một web server đứng phía trước để tiếp nhận kết nối công khai. Apache HTTP Server có thể xử lý TLS, phục vụ nội dung tĩnh, áp dụng chính sách truy cập và chuyển những request cần chạy Java sang Tomcat. Một trong các giao thức dùng cho kết nối giữa Apache HTTP Server và Tomcat là **AJP (Apache JServ Protocol)**, được Tomcat tiếp nhận thông qua AJP Connector.

AJP hữu ích trong những kiến trúc đã dùng Apache HTTP Server và cần tích hợp Tomcat ở phía sau. Tuy nhiên, AJP có mức tin cậy cao hơn một HTTP request thông thường và truyền dữ liệu ở dạng rõ. Vì vậy, người vận hành phải hiểu đường đi của request, cấu hình Connector đúng địa chỉ, đồng bộ shared secret giữa hai đầu và giới hạn kết nối trong mạng tin cậy. Bài học này giải thích AJP/1.3, vai trò của web server, hai cách tích hợp phổ biến là mod_proxy_ajp và mod_jk, cấu hình Tomcat, cân bằng tải, bảo mật và xử lý sự cố.

## 1. AJP là gì?

**AJP (Apache JServ Protocol)** là giao thức nhị phân dùng để chuyển tiếp request và response giữa web server và servlet container. Phiên bản thường gặp là **AJP/1.3**. Apache HTTP Server có thể dùng module mod_proxy_ajp hoặc mod_jk để chuyển request đến AJP Connector của Tomcat.

AJP không phải HTTP được đổi tên. Hai đầu phải hiểu đúng định dạng packet AJP; một trình duyệt không thể gửi HTTP trực tiếp vào cổng AJP. Trong một request AJP, web server có thể chuyển các thông tin như:

- HTTP method, URI, protocol và query string;
- hostname, server port và các header;
- địa chỉ IP/port của client mà web server nhìn thấy;
- thông tin TLS mà web server đã xử lý, nếu cấu hình chuyển tiếp;
- một số request attribute dành cho tích hợp với container;
- phần body của request theo cơ chế packet/chunk của AJP.

Tomcat nhận packet qua AJP Connector, chuyển request vào Catalina rồi xử lý như một request web thông thường. Servlet, Filter, Listener, Session và các thành phần ứng dụng vẫn chạy trong web application như khi request đến qua HTTP Connector.

### AJP giải quyết nhu cầu nào?

Giả sử một hệ thống có Apache HTTP Server ở biên mạng và Tomcat chạy phía sau:

- Apache HTTP Server nhận kết nối HTTPS từ người dùng và quản lý chứng chỉ TLS.
- Apache có thể phục vụ trực tiếp CSS, JavaScript, ảnh và nội dung tĩnh.
- Những URL cần chạy Servlet/JSP được chuyển tiếp qua AJP đến Tomcat.
- Tomcat xử lý nghiệp vụ Java và gửi response ngược về Apache.
- Apache gửi response qua kết nối HTTPS đến trình duyệt.

Mô hình này cho phép tách nhiệm vụ web server và servlet container. Apache quản lý các chức năng HTTP ở biên, còn Tomcat tập trung thực thi ứng dụng Java.

## 2. Kiến trúc request qua AJP Connector

Một request đi qua các thành phần theo thứ tự:

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant A as Apache HTTP Server
    participant J as AJP Connector
    participant C as Catalina
    participant S as Servlet

    B->>A: HTTPS request
    A->>A: TLS, virtual host, access rules
    alt Nội dung tĩnh
        A-->>B: Static response
    else Request cần chạy Java
        A->>J: AJP/1.3 request
        J->>C: Chuyển request vào container
        C->>S: Filter chain và Servlet mapping
        S-->>C: HTTP response data
        C-->>J: Response
        J-->>A: AJP response packets
        A-->>B: HTTPS response
    end
~~~

Ở đây, trình duyệt chỉ giao tiếp HTTP/HTTPS với Apache. AJP là kết nối nội bộ giữa Apache và Tomcat. Tomcat không cần mở cổng HTTP công khai nếu toàn bộ request đều được chuyển qua web server, dù có thể giữ HTTP Connector riêng cho health check nội bộ hoặc nhu cầu vận hành đã xác định.

### Những thành phần tham gia

| Thành phần | Vai trò |
|---|---|
| Browser/client | Gửi HTTP hoặc HTTPS request đến web server |
| Apache HTTP Server | Kết thúc TLS, chọn virtual host, áp dụng rule và định tuyến URL |
| mod_proxy_ajp | Module của mod_proxy hỗ trợ chuyển tiếp bằng AJP/1.3 |
| mod_jk | Apache Tomcat Connector (JK), dùng worker để kết nối và cân bằng tải đến Tomcat |
| AJP Connector | Socket endpoint của Tomcat nhận packet AJP |
| Catalina | Định tuyến request đến Host, Context, Filter và Servlet |
| Servlet/ứng dụng | Thực hiện xử lý nghiệp vụ và tạo response |

## 3. So sánh AJP Connector với HTTP Connector

Tomcat hỗ trợ cả HTTP Connector và AJP Connector. Việc chọn giao thức cần dựa trên kiến trúc và khả năng vận hành của hệ thống.

| Tiêu chí | HTTP Connector | AJP Connector |
|---|---|---|
| Giao thức | HTTP/1.1 | AJP/1.3 |
| Cách truyền | HTTP message | Packet nhị phân AJP |
| Client thường gặp | Browser, API client, reverse proxy | Web server hoặc connector hỗ trợ AJP |
| TLS | Có thể kết thúc TLS trực tiếp tại Tomcat | AJP không mã hóa; thường TLS kết thúc ở web server phía trước |
| Tích hợp Apache | mod_proxy_http hoặc cấu hình proxy HTTP | mod_proxy_ajp hoặc mod_jk |
| Thông tin request | Header và dữ liệu HTTP | Có thể chuyển request attribute và metadata của proxy |
| Cấu hình bảo mật | TLS, bind address, firewall, header trust | Bind address, firewall, secret, giới hạn request attribute và mạng tin cậy |
| Tương thích | Phổ biến với hầu hết reverse proxy | Cần web server/module hỗ trợ AJP |

HTTP Connector thường đơn giản hơn khi kết nối giữa reverse proxy và Tomcat cần đi qua nhiều mạng hoặc cần TLS trên cả chặng backend. AJP có lợi khi hệ thống đã sử dụng Apache HTTP Server và cần các khả năng tích hợp của AJP, nhưng làm tăng yêu cầu bảo vệ mạng và đồng bộ cấu hình.

Không nên chọn AJP chỉ vì cổng 8009 là giá trị quen thuộc trong một cấu hình cũ. Nếu không có yêu cầu tích hợp cụ thể, HTTP reverse proxy là lựa chọn cần được xem xét trước vì dễ quan sát và tương thích rộng.

## 4. AJP Connector trong server.xml

AJP Connector được khai báo trong file cấu hình Tomcat, thường là CATALINA_BASE/conf/server.xml. Với cấu hình hiện đại, protocol thường dùng là AJP/1.3 và implementation Java NIO.

Ví dụ một Connector chỉ lắng nghe trên loopback:

~~~xml
<Connector
    protocol="AJP/1.3"
    address="127.0.0.1"
    port="8009"
    secretRequired="true"
    secret="REPLACE_WITH_LONG_RANDOM_ASCII_SECRET" />
~~~

Đây là cấu hình minh họa cho Apache HTTP Server và Tomcat cùng chạy trên một máy. Thay giá trị secret bằng một chuỗi ngẫu nhiên đủ mạnh được lưu và phân phối qua cơ chế quản lý bí mật của môi trường. Không dùng chuỗi minh họa trong production.

Các thuộc tính quan trọng:

| Thuộc tính | Ý nghĩa |
|---|---|
| protocol | Chọn giao thức AJP; giá trị tiêu chuẩn là AJP/1.3 |
| address | Địa chỉ IP mà Connector bind để lắng nghe |
| port | Cổng TCP; 8009 thường được dùng cho AJP |
| secret | Shared secret mà worker phải gửi đúng trong request |
| secretRequired | Kiểm soát việc Connector có khởi động khi chưa cấu hình secret hay không |
| packetSize | Kích thước packet AJP tối đa, mặc định 8192 byte trong cấu hình hiện hành |
| maxThreads | Số request processing thread tối đa nếu Connector dùng thread pool nội bộ |
| maxConnections | Số kết nối được chấp nhận và xử lý đồng thời |
| connectionTimeout | Thời gian chờ dữ liệu đầu request theo đơn vị millisecond |
| allowedRequestAttributesPattern | Regex cho phép tên request attribute tùy chỉnh do proxy chuyển đến |

Tomcat 11 sử dụng AJP NIO/NIO2 và tài liệu cấu hình hiện hành mô tả secret, secretRequired, address và allowedRequestAttributesPattern là các thuộc tính cần chú ý đặc biệt. Mặc định secretRequired là true; nếu bật giá trị này, Connector chỉ khởi động khi có secret khác rỗng. Khi secret đã được cấu hình, worker vẫn phải gửi secret khớp kể cả khi secretRequired được đặt false. Xem [AJP Connector configuration reference](https://tomcat.apache.org/tomcat-11.0-doc/config/ajp.html).

### Chọn address và port

Không để AJP lắng nghe trên mọi interface nếu chỉ Apache cục bộ cần truy cập. Hãy đặt address cụ thể:

- 127.0.0.1 khi Apache và Tomcat cùng máy, kết nối qua IPv4 loopback.
- Địa chỉ private interface khi Apache ở máy khác trong mạng nội bộ.
- Không bind vào IP public nếu không có một thiết kế mạng và biện pháp bảo vệ đặc biệt.

Hành vi address mặc định có thể khác giữa nhánh và implementation Tomcat. Khai báo tường minh giúp tránh phụ thuộc mặc định của phiên bản. Nếu Apache và Tomcat ở hai máy khác nhau, firewall ở máy Tomcat chỉ nên cho phép IP nguồn của Apache hoặc proxy node được phê duyệt truy cập cổng AJP.

### Secret và secretRequired

Hai thuộc tính này có mục đích khác nhau:

- secretRequired="true" yêu cầu secret phải được khai báo để Connector có thể khởi động.
- secret="..." là giá trị shared secret mà worker phải gửi trong từng request.

secretRequired="false" không có nghĩa là tắt kiểm tra secret khi secret đã được cấu hình. Nếu secret tồn tại, request không có secret hoặc có secret sai vẫn bị từ chối. Chỉ cân nhắc bỏ yêu cầu secret trong một mạng thực sự tin cậy và khi phiên bản, mô hình bảo vệ đã được đánh giá. Tài liệu bảo mật Tomcat nhấn mạnh AJP là giao thức rõ và secret cũng có thể bị quan sát trên đường truyền. Xem [Tomcat Security Considerations](https://tomcat.apache.org/tomcat-11.0-doc/security-howto.html).

Secret nên là chuỗi ASCII ngẫu nhiên, không chứa khoảng trắng hoặc ký tự Unicode. Hai đầu phải có cùng giá trị. Không commit secret vào repository công khai, không ghi secret vào log và giới hạn quyền đọc file cấu hình. Khi xoay secret, cập nhật đồng bộ Tomcat và web server trong một cửa sổ triển khai có kiểm soát.

Tên thuộc tính đã thay đổi qua các thế hệ Tomcat. Các bản phát hành rất cũ trước đợt hardening AJP năm 2020 từng dùng tên requiredSecret; cấu hình hiện đại dùng secret và secretRequired. Khi duy trì hệ thống cũ, phải đối chiếu tài liệu đúng phiên bản và lập kế hoạch nâng cấp thay vì sao chép nguyên cấu hình từ một bài hướng dẫn cũ.

### allowedRequestAttributesPattern

AJP có thể chuyển một số request attribute từ web server đến Tomcat. Những thuộc tính chuẩn phục vụ SSL, chứng chỉ hoặc load balancer được Tomcat nhận diện. Các thuộc tính tùy ý không nằm trong danh sách được chấp nhận sẽ bị từ chối với HTTP 403 nếu tên không khớp allowedRequestAttributesPattern.

Không đặt regex rộng như .* chỉ để khắc phục lỗi 403. Trước hết hãy xác định chính xác module nào gửi thuộc tính nào, rồi cho phép đúng tên cần thiết. Nếu ứng dụng không cần custom request attribute, giữ mặc định không cho phép các tên tùy ý.

## 5. TLS ở web server và thông tin HTTPS chuyển đến Tomcat

Một kiến trúc phổ biến là trình duyệt kết nối HTTPS đến Apache HTTP Server, sau đó Apache gửi AJP đến Tomcat. Trong kiến trúc này:

1. Apache quản lý chứng chỉ, private key, TLS protocol và cipher suite trên kết nối public.
2. Apache chuyển trạng thái kết nối TLS và một số metadata SSL trong AJP request.
3. Tomcat cần nhận diện request gốc là HTTPS để tạo redirect, cookie Secure và URL tuyệt đối chính xác.

AJP Connector có các thuộc tính scheme và secure. Tuy nhiên, khi trường is_ssl trong AJP forward request được đặt, Tomcat lấy scheme là https và secure là true; trong trường hợp đó hai thuộc tính scheme và secure bị bỏ qua. Vì vậy, cần xác nhận web server thực sự gửi đúng thông tin SSL khi TLS kết thúc ở Apache. Xem [AJP Connector proxy support](https://tomcat.apache.org/tomcat-11.0-doc/config/ajp.html).

Ví dụ nếu web server không gửi trạng thái SSL trong AJP, có thể cấu hình thông tin proxy tĩnh:

~~~xml
<Connector
    protocol="AJP/1.3"
    address="127.0.0.1"
    port="8009"
    secretRequired="true"
    secret="REPLACE_WITH_LONG_RANDOM_ASCII_SECRET"
    scheme="https"
    secure="true"
    proxyName="www.example.com"
    proxyPort="443" />
~~~

Chỉ cấu hình scheme, secure, proxyName và proxyPort theo đúng topology. Nếu một Connector nhận cả request HTTP lẫn HTTPS từ các virtual host hoặc proxy khác nhau, cấu hình tĩnh có thể làm request được nhận diện sai. Trong trường hợp đó, ưu tiên chuyển metadata chính xác từ proxy và kiểm tra request thực tế trong ứng dụng.

AJP không tự mã hóa kết nối backend. Secret không phải TLS và không bảo vệ confidentiality. Nếu traffic AJP đi qua mạng giữa hai máy, cần có mạng riêng được kiểm soát, firewall, VPN hoặc lớp bảo vệ mạng phù hợp. Nếu yêu cầu mã hóa end-to-end trên chặng backend, cân nhắc HTTP Connector với HTTPS thay cho AJP.

## 6. Tích hợp bằng mod_proxy_ajp

mod_proxy_ajp là module mở rộng của Apache HTTP Server, hoạt động cùng mod_proxy để chuyển request đến backend bằng AJP/1.3. Đây là cách tích hợp trực tiếp và tương đối gọn khi chỉ cần reverse proxy đến một Tomcat hoặc cấu hình proxy balancer.

### Bật module cần thiết

Trên Apache HTTP Server, cần có mod_proxy và mod_proxy_ajp. Cách bật module tùy cách cài đặt Apache. Ví dụ:

~~~apache
LoadModule proxy_module modules/mod_proxy.so
LoadModule proxy_ajp_module modules/mod_proxy_ajp.so
~~~

Trên một số bản phân phối, các module này đã được nạp qua file cấu hình riêng. Kiểm tra danh sách module đang hoạt động trước khi thêm LoadModule để tránh nạp trùng.

### Proxy một ứng dụng

Ví dụ Apache tiếp nhận URL /shop/ và chuyển đến Context /shop trên Tomcat:

~~~apache
ProxyPass        "/shop/" "ajp://127.0.0.1:8009/shop/" secret=REPLACE_WITH_LONG_RANDOM_ASCII_SECRET
~~~

Đối với cấu hình giữ nguyên path ở proxy và backend, ProxyPassReverse thường không cần thiết vì AJP chuyển host gốc trong request. Chỉ dùng quy tắc rewrite response khi redirect hoặc URL public cần được sửa theo mapping cụ thể. Tài liệu mod_proxy_ajp cũng lưu ý secret trong ProxyPass được hỗ trợ từ Apache HTTP Server 2.4.42 trở lên. Xem [Apache HTTP Server mod_proxy_ajp](https://httpd.apache.org/docs/2.4/mod/mod_proxy_ajp.html).

Secret trong ProxyPass phải khớp với secret trong AJP Connector của Tomcat. Nếu Apache HTTP Server cũ hơn 2.4.42 không hỗ trợ tham số secret trong ProxyPass, hãy nâng cấp Apache hoặc dùng một connector tương thích có hỗ trợ secret; không hạ bảo mật của Tomcat chỉ để làm cấu hình cũ hoạt động.

### Định tuyến tài nguyên tĩnh

Một ProxyPass cho toàn bộ /shop/ sẽ chuyển mọi URL trong prefix đó sang Tomcat. Nếu Apache có DocumentRoot chứa một nhóm tài nguyên tĩnh độc lập, có thể đặt ngoại lệ trước quy tắc proxy tổng quát:

~~~apache
ProxyPass "/shop/assets/" "!"
ProxyPass "/shop/" "ajp://127.0.0.1:8009/shop/" secret=REPLACE_WITH_LONG_RANDOM_ASCII_SECRET
~~~

Apache chỉ phục vụ đường dẫn assets nếu các file tương ứng thực sự tồn tại trong DocumentRoot hoặc Alias đã cấu hình. Quy tắc loại trừ phải đứng trước quy tắc ProxyPass tổng quát. Hãy kiểm thử mapping để bảo đảm không vô tình phục vụ WEB-INF, META-INF hoặc file cấu hình nội bộ của web application trực tiếp từ web server.

Không cấu hình Apache thành open proxy. Chỉ định rõ backend đích, giới hạn proxy rule trong VirtualHost phù hợp và không cho client tùy ý quyết định hostname/port đích mà Apache sẽ kết nối.

## 7. Tích hợp bằng mod_jk

mod_jk là Apache Tomcat Connector (JK), một module riêng dùng để chuyển request từ web server đến Tomcat. Khác với mod_proxy_ajp, mod_jk sử dụng file workers.properties để định nghĩa worker, connection pool, route, timeout và load balancing.

Một worker đại diện cho một Tomcat instance có thể nhận request từ web server. Một Apache HTTP Server có thể cấu hình nhiều worker để phục vụ các context khác nhau hoặc cân bằng tải giữa nhiều Tomcat node. Xem [Apache Tomcat Connectors workers.properties reference](https://tomcat.apache.org/connectors-doc/reference/workers.html).

### Cấu hình một worker

Ví dụ file workers.properties:

~~~properties
worker.list=shopWorker

worker.shopWorker.type=ajp13
worker.shopWorker.host=127.0.0.1
worker.shopWorker.port=8009
worker.shopWorker.secret=REPLACE_WITH_LONG_RANDOM_ASCII_SECRET
worker.shopWorker.socket_timeout=30
worker.shopWorker.connection_pool_timeout=60
~~~

Các thuộc tính:

- worker.list liệt kê worker mà JK được phép sử dụng.
- type=ajp13 chọn AJP/1.3 worker.
- host và port xác định địa chỉ AJP Connector của Tomcat.
- secret là shared secret phải khớp với Connector.
- socket_timeout đặt thời gian chờ I/O của kết nối theo giây.
- connection_pool_timeout điều khiển thời gian giữ kết nối nhàn rỗi trong pool theo giây.

Giá trị timeout trong workers.properties có thể dùng đơn vị khác với thuộc tính Connector của Tomcat. Đặc biệt, socket_timeout của mod_jk là giây, trong khi connectionTimeout trong server.xml là millisecond. Không sao chép số nguyên giữa hai file mà không đổi đơn vị.

### Cấu hình Apache HTTP Server với mod_jk

Ví dụ:

~~~apache
LoadModule jk_module modules/mod_jk.so

JkWorkersFile conf/workers.properties
JkLogFile logs/mod_jk.log
JkLogLevel info

JkMount /shop shopWorker
JkMount /shop/* shopWorker
~~~

JkWorkersFile chỉ định file worker, JkLogFile và JkLogLevel điều khiển log của mod_jk, còn JkMount ánh xạ URL pattern sang worker. Tên worker trong JkMount phải trùng với tên được định nghĩa trong workers.properties.

Có thể dùng JkUnMount để loại trừ tài nguyên tĩnh khỏi worker và để Apache phục vụ trực tiếp, nhưng phải xác minh mapping cụ thể và cấu trúc tài nguyên của ứng dụng. Đừng để các file trong WEB-INF hoặc META-INF trở thành tài nguyên có thể truy cập trực tiếp từ web server.

## 8. Cân bằng tải nhiều Tomcat bằng AJP

Khi có nhiều Tomcat instance, web server có thể phân phối request đến nhiều worker. Với mod_jk, worker kiểu lb đại diện cho nhóm worker AJP thật.

Ví dụ:

~~~properties
worker.list=shopLB

worker.node1.type=ajp13
worker.node1.host=10.10.0.11
worker.node1.port=8009
worker.node1.secret=REPLACE_WITH_LONG_RANDOM_ASCII_SECRET
worker.node1.lbfactor=1

worker.node2.type=ajp13
worker.node2.host=10.10.0.12
worker.node2.port=8009
worker.node2.secret=REPLACE_WITH_LONG_RANDOM_ASCII_SECRET
worker.node2.lbfactor=1

worker.shopLB.type=lb
worker.shopLB.balance_workers=node1,node2
worker.shopLB.sticky_session=true
~~~

Trong Apache:

~~~apache
JkMount /shop shopLB
JkMount /shop/* shopLB
~~~

Trong Tomcat, đặt jvmRoute trên Engine để worker có thể định tuyến session nhất quán:

~~~xml
<Engine name="Catalina" defaultHost="localhost" jvmRoute="node1">
~~~

Tomcat node thứ hai dùng jvmRoute="node2". Tên worker của mod_jk thường trùng với jvmRoute tương ứng. Khi bật sticky session, load balancer ưu tiên đưa request có session ID về đúng node đã tạo session.

Sticky session không đồng nghĩa với session replication. Nếu node chứa session bị lỗi, request có thể được chuyển sang node khác nhưng dữ liệu session trong bộ nhớ có thể mất. Muốn giữ session khi failover, cần thiết kế session replication, session persistence hoặc một cơ chế lưu trạng thái dùng chung phù hợp.

### Những yếu tố cần cân nhắc khi cân bằng tải

- **lbfactor:** Trọng số phân phối request giữa các worker.
- **sticky_session:** Giữ request của cùng session ở cùng node.
- **worker health:** Worker lỗi có thể bị loại khỏi luồng phân phối và được thử phục hồi sau đó.
- **timeout/retry:** Cần phù hợp với thời gian xử lý ứng dụng và tránh retry request không idempotent một cách thiếu kiểm soát.
- **session state:** Xác định rõ dữ liệu session được lưu ở đâu và hành vi khi node hỏng.
- **connection pool:** Số kết nối từ web server đến Tomcat cần tương xứng với số thread và khả năng xử lý của backend.

Không đặt lbfactor, connection pool hay retry theo cảm tính. Hãy đo tải thực tế, latency, số request đồng thời, số connection AJP và thời gian xử lý trước khi điều chỉnh.

## 9. packetSize và các tham số hiệu năng

Thông thường, packetSize mặc định 8192 byte là đủ. Nếu request cần chuyển certificate chain hoặc dữ liệu metadata lớn, có thể phát sinh lỗi do giới hạn packet. Khi cần tăng packet size:

- packetSize của AJP Connector Tomcat và max_packet_size của mod_jk phải khớp nhau;
- giá trị tối đa là 65536 byte;
- mod_jk yêu cầu giá trị là bội số của 1024;
- chỉ tăng khi log hoặc trace chứng minh giới hạn hiện tại là nguyên nhân.

Ví dụ nếu thật sự cần packet 16384 byte:

~~~xml
<Connector
    protocol="AJP/1.3"
    address="127.0.0.1"
    port="8009"
    secretRequired="true"
    secret="REPLACE_WITH_LONG_RANDOM_ASCII_SECRET"
    packetSize="16384" />
~~~

Và trong workers.properties:

~~~properties
worker.shopWorker.max_packet_size=16384
~~~

Không tăng packetSize chỉ để che lỗi cấu hình chứng chỉ hoặc request attribute. Giá trị lớn hơn có thể làm tăng lượng bộ nhớ cần thiết trên mỗi kết nối.

### Thread và connection pool

AJP Connector có thể dùng thread pool nội bộ hoặc một Executor được chia sẻ. Nếu cấu hình Executor, các thuộc tính thread của Connector như maxThreads không còn quyết định pool thực thi request theo cách thông thường. Cần đọc cấu hình Executor và quan sát JMX để biết giới hạn thực tế.

Connection pool ở Apache và thread pool ở Tomcat phải được thiết kế đồng bộ. Nếu Apache mở nhiều kết nối AJP hơn năng lực xử lý của Tomcat, request có thể chờ, queue tăng hoặc timeout. Nếu pool quá nhỏ, Apache có thể chờ một kết nối rảnh dù Tomcat vẫn còn khả năng xử lý.

Theo dõi tối thiểu:

- số kết nối AJP hiện tại và tối đa;
- số thread đang bận/nhàn rỗi;
- request queue và thời gian chờ;
- latency giữa Apache và Tomcat;
- lỗi kết nối, reset và timeout;
- CPU, heap, GC và I/O của Tomcat;
- log lỗi từ mod_jk hoặc mod_proxy_ajp.

## 10. Bảo mật AJP và bài học từ Ghostcat

AJP cần được xem là một kênh nội bộ có độ tin cậy cao. Tomcat có thể nhận từ AJP những thông tin do reverse proxy cung cấp, bao gồm địa chỉ client, trạng thái TLS và request attribute. Nếu kẻ tấn công truy cập trực tiếp được cổng AJP, họ có thể gửi dữ liệu giả mạo mà Tomcat vốn kỳ vọng chỉ đến từ web server tin cậy.

### CVE-2020-1938 (Ghostcat)

Năm 2020, Apache Tomcat công bố lỗ hổng AJP Request Injection và khả năng Remote Code Execution được biết đến với tên Ghostcat, CVE-2020-1938. Trong các cấu hình bị ảnh hưởng, kẻ tấn công truy cập được AJP Connector có thể đọc file trong web application, bao gồm một số tài nguyên nội bộ như WEB-INF/META-INF, hoặc khiến file trong ứng dụng được xử lý như JSP. Khả năng thực thi mã còn phụ thuộc điều kiện triển khai, chẳng hạn khả năng upload file vào web application.

Apache ghi nhận bản sửa cho Tomcat 9.0.31; các nhánh khác có bản sửa tương ứng. Tài liệu bảo mật nêu nguyên nhân rủi ro lớn là AJP Connector cũ lắng nghe trên tất cả địa chỉ cấu hình và tin cậy request từ kết nối AJP. Xem [Apache Tomcat 9 security advisories](https://tomcat.apache.org/security-9.html).

Bài học vận hành:

1. Tắt AJP Connector nếu ứng dụng không cần AJP.
2. Nâng cấp Tomcat lên bản vá được hỗ trợ mới nhất trong nhánh đang sử dụng.
3. Bind Connector vào loopback hoặc private interface cụ thể.
4. Dùng secret và giữ secret đồng bộ giữa Tomcat và worker.
5. Firewall chỉ cho phép web server được phép truy cập cổng AJP.
6. Không để cổng AJP truy cập từ Internet hoặc mạng người dùng không tin cậy.
7. Giữ allowedRequestAttributesPattern ở phạm vi hẹp.
8. Kiểm tra access log, network flow và log Connector để phát hiện kết nối bất thường.

### Secret không thay thế network isolation

Secret xác thực worker, nhưng AJP vẫn là giao thức rõ. Người có thể quan sát traffic có thể nhìn thấy secret. Do đó:

- không truyền AJP qua mạng công cộng;
- nếu kết nối qua nhiều subnet, giới hạn bằng firewall/ACL và dùng mạng riêng hoặc tunnel bảo vệ;
- dùng secret riêng cho từng môi trường, không dùng chung development/staging/production;
- thay secret khi có nghi ngờ bị lộ;
- không đưa secret vào URL, log, ticket hoặc tài liệu công khai.

Tài liệu bảo mật Tomcat khuyến nghị AJP Connector chỉ nên sử dụng trên mạng tin cậy. Nếu phải dùng trên mạng không tin cậy, secret chỉ giới hạn client được phép nhưng không che giấu secret khỏi người quan sát traffic. Xem [Tomcat 11 Security Considerations](https://tomcat.apache.org/tomcat-11.0-doc/security-howto.html).

## 11. Những lỗi cấu hình thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra |
|---|---|---|
| Tomcat không khởi động AJP Connector | secretRequired=true nhưng secret chưa khai báo hoặc rỗng | Kiểm tra server.xml và startup log |
| Apache báo 502/503 hoặc backend unavailable | AJP port không mở, sai IP/port, firewall hoặc Tomcat chưa chạy | Kiểm tra listener và kết nối TCP từ Apache |
| Request bị 403 | Secret không khớp hoặc request attribute tùy chỉnh không được phép | So khớp secret hai đầu; xem log và xác định attribute |
| Request bị 404 | JkMount/ProxyPass không khớp path hoặc Context path sai | So sánh URL public, path backend và mapping |
| Redirect quay vòng hoặc URL trả về sai scheme | Tomcat không nhận metadata HTTPS hoặc proxyName/proxyPort sai | Kiểm tra is_ssl, scheme, secure và proxy support |
| Session thay đổi node liên tục | jvmRoute và worker route không khớp hoặc sticky session chưa bật | Kiểm tra JSESSIONID suffix, jvmRoute và worker config |
| Mất session khi node lỗi | Chỉ có sticky session, chưa có replication/persistence | Kiểm tra Session Manager và thiết kế failover |
| Lỗi certificate chain hoặc packet quá lớn | packetSize khác max_packet_size hoặc quá nhỏ | Đồng bộ packetSize hai đầu khi có bằng chứng |
| Kết nối bị reset ngẫu nhiên | Firewall đóng idle connection, timeout lệch hoặc pool tái sử dụng socket cũ | So sánh keepAliveTimeout, connection_pool_timeout và firewall idle timeout |
| Tomcat có nhiều thread chờ AJP | Apache giữ nhiều connection hoặc pool/thread sizing không hợp lý | Theo dõi connection pool, maxThreads và tải thực tế |

### Kiểm tra listener trên Linux

~~~bash
ss -lntp | grep 8009
~~~

Kết quả cần cho thấy Tomcat chỉ lắng nghe trên địa chỉ dự kiến, ví dụ 127.0.0.1:8009 hoặc private IP cụ thể. Nếu thấy 0.0.0.0:8009 hay [::]:8009, hãy xác minh điều đó có chủ đích và được firewall bảo vệ.

### Kiểm tra kết nối TCP từ Apache

~~~bash
nc -vz 127.0.0.1 8009
~~~

Lệnh này chỉ xác minh TCP port có thể kết nối. Nó không xác nhận AJP handshake, shared secret hay request mapping hoạt động. Không dùng trình duyệt hoặc curl HTTP để gửi request trực tiếp đến cổng AJP; AJP là giao thức packet riêng.

Trên Windows PowerShell, có thể kiểm tra TCP reachability bằng:

~~~powershell
Test-NetConnection -ComputerName 127.0.0.1 -Port 8009
~~~

Tiếp theo, xem log của Apache/mod_jk và Tomcat. Với mod_jk, kiểm tra mod_jk log level và worker status; với mod_proxy_ajp, xem error log của Apache; với Tomcat, kiểm tra catalina log và trạng thái Connector.

## 12. Quy trình triển khai AJP an toàn

Một lần triển khai nên được thực hiện theo từng bước có thể xác minh:

1. Xác nhận AJP thực sự cần thiết và chọn mod_proxy_ajp hoặc mod_jk.
2. Xác nhận phiên bản Tomcat, Apache HTTP Server và module connector hỗ trợ nhau.
3. Tạo secret ASCII ngẫu nhiên và phân phối an toàn đến cả hai đầu.
4. Cấu hình AJP Connector với address, port, secretRequired và secret phù hợp.
5. Cấu hình firewall chỉ cho phép nguồn Apache đến cổng AJP.
6. Cấu hình worker hoặc ProxyPass đúng context path.
7. Xác nhận TLS được kết thúc ở đúng nơi và Tomcat nhận scheme/secure chính xác.
8. Kiểm tra cấu hình cú pháp của Apache và Tomcat trước khi restart/reload.
9. Khởi động Tomcat, kiểm tra AJP Connector và log.
10. Gửi request qua hostname công khai và xác minh status, redirect, cookie, session và log.
11. Kiểm tra trực tiếp từ mạng không được phép rằng cổng AJP không thể truy cập.
12. Theo dõi connection, thread, latency và error rate sau triển khai.

Không bỏ bước kiểm tra từ mạng không được phép. Một Connector có secret nhưng bind public vẫn làm tăng bề mặt tấn công và để lộ metadata nhạy cảm trên đường truyền.

## 13. Khi nào nên dùng AJP và khi nào nên dùng HTTP reverse proxy?

| Bối cảnh | Lựa chọn nên đánh giá |
|---|---|
| Apache HTTP Server và Tomcat cùng máy, hệ thống hiện tại đã dùng AJP | AJP loopback với secret có thể phù hợp |
| Apache và Tomcat ở hai máy trong mạng riêng | AJP qua private network, firewall và secret; hoặc HTTP backend TLS |
| Cần mã hóa chặng giữa proxy và Tomcat | HTTP Connector với HTTPS hoặc tunnel bảo vệ mạng |
| Nhiều loại reverse proxy khác nhau | HTTP reverse proxy thường dễ tích hợp hơn |
| Đã có mod_jk và cần sticky session/worker management | Tiếp tục mod_jk nếu có quy trình bảo trì và phiên bản được hỗ trợ |
| Chỉ cần proxy một backend đơn giản từ Apache 2.4.42+ | mod_proxy_ajp có thể đáp ứng |
| Không có yêu cầu cụ thể của AJP | Ưu tiên xem xét HTTP Connector |

Lựa chọn cuối cùng cần dựa trên khả năng bảo vệ network, phiên bản module, yêu cầu vận hành và khả năng quan sát. AJP không tự làm ứng dụng nhanh hơn trong mọi tình huống; cần benchmark theo workload và kiến trúc thực tế.

## 14. Checklist vận hành

- [ ] Đã xác định rõ lý do cần AJP thay cho HTTP reverse proxy.
- [ ] Tomcat và Apache/module đang dùng phiên bản được hỗ trợ.
- [ ] AJP Connector chỉ bind vào loopback hoặc private interface đã định.
- [ ] Firewall chỉ cho phép web server tin cậy truy cập port AJP.
- [ ] secretRequired và secret được cấu hình đúng theo phiên bản Tomcat.
- [ ] Shared secret khớp giữa Tomcat và mod_proxy_ajp/mod_jk.
- [ ] Secret được lưu trong nơi quản lý bí mật và không xuất hiện trong log/repository công khai.
- [ ] allowedRequestAttributesPattern chỉ cho phép tên attribute thực sự cần.
- [ ] TLS public được cấu hình ở web server; Tomcat nhận diện đúng scheme và secure state.
- [ ] ProxyPass/JkMount khớp context path và không mở thành open proxy.
- [ ] packetSize và max_packet_size khớp nếu đã thay đổi.
- [ ] jvmRoute, worker route và sticky session được cấu hình đồng bộ nếu có load balancing.
- [ ] Có thiết kế session replication/persistence nếu cần giữ session khi failover.
- [ ] Log Apache, mod_jk và Tomcat đủ để chẩn đoán lỗi kết nối.
- [ ] Đã kiểm tra TCP reachability và thử request qua web server.
- [ ] Đã xác nhận mạng không tin cậy không truy cập được cổng AJP.

## Kết luận

AJP Connector cho phép Apache HTTP Server chuyển request đến Tomcat bằng giao thức AJP/1.3. Apache có thể xử lý TLS và nội dung tĩnh ở phía trước, trong khi Tomcat tập trung thực thi Servlet và ứng dụng Java. Có hai cách tích hợp phổ biến: mod_proxy_ajp cho cấu hình reverse proxy gọn và mod_jk cho worker, mapping và load balancing chuyên biệt.

Điều quan trọng nhất khi vận hành AJP là kiểm soát ranh giới tin cậy. Hãy bind vào địa chỉ nội bộ, giới hạn firewall, dùng shared secret, giữ request attribute trong phạm vi cần thiết, đồng bộ cấu hình hai đầu và kiểm tra phiên bản Tomcat đã vá bảo mật. Nếu không cần AJP hoặc cần mã hóa chặng backend, HTTP reverse proxy qua TLS có thể là lựa chọn phù hợp hơn.

## Tài liệu tham khảo

- [Apache Tomcat 11.0 - AJP Connector Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/ajp.html)
- [Apache Tomcat 11.0 - Security Considerations](https://tomcat.apache.org/tomcat-11.0-doc/security-howto.html)
- [Apache Tomcat Connectors - workers.properties Reference](https://tomcat.apache.org/connectors-doc/reference/workers.html)
- [Apache HTTP Server 2.4 - mod_proxy_ajp](https://httpd.apache.org/docs/2.4/mod/mod_proxy_ajp.html)
- [Apache Tomcat 9 Security Advisories - CVE-2020-1938](https://tomcat.apache.org/security-9.html)
