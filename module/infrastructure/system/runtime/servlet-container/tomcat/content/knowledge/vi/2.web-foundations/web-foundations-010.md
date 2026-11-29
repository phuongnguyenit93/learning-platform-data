# Phân biệt lỗi tại trình duyệt, proxy, container và ứng dụng

Khi một trang web Java chạy trên Apache Tomcat gặp lỗi, biểu hiện mà người dùng nhìn thấy thường chỉ là phần cuối của một chuỗi xử lý. Một màn hình trắng có thể do JavaScript lỗi; request không đến được máy chủ có thể do DNS, TCP hoặc TLS; mã 502 có thể do reverse proxy không kết nối được Tomcat; mã 404 có thể do context path hoặc URL mapping; còn mã 500 có thể bắt nguồn từ code ứng dụng hoặc một dependency như database.

Muốn xử lý sự cố nhanh và chính xác, cần xác định **ranh giới đầu tiên mà request không còn hoạt động như kỳ vọng**. Hãy lần theo cùng một request từ trình duyệt qua proxy, Tomcat connector/container, servlet và logic ứng dụng đến database hoặc dịch vụ bên ngoài. Ở mỗi ranh giới, thu thập bằng chứng về thời điểm, request ID, địa chỉ đích, status, thời gian xử lý và log tương ứng. Cách làm này tránh việc nhìn một thông báo lỗi rồi kết luận ngay thành phần gây lỗi.

## 1. Nhìn hệ thống như một chuỗi xử lý

Trong một triển khai Tomcat phổ biến, đường đi của request có thể được mô tả như sau:

~~~text
Browser
  |
  | DNS, TCP, TLS, HTTP, JavaScript, cookie
  v
Reverse proxy / Load balancer / WAF
  |
  | upstream routing, timeout, forwarded headers
  v
Tomcat Connector (Coyote)
  |
  | HTTP parsing, connection and request handling
  v
Tomcat Container (Catalina)
  |
  | Engine -> Host -> Context -> Wrapper
  v
Filters -> Servlet / Controller
  |
  | application code and business rules
  v
Database / JNDI DataSource / cache / external API
~~~

Mỗi lớp có thể từ chối, biến đổi, trì hoãn hoặc kết thúc request. Ví dụ, proxy có thể trả 502 trước khi request tới Tomcat; Tomcat có thể trả 404 khi không tìm thấy context hoặc servlet; ứng dụng có thể trả 404 vì không có tài nguyên nghiệp vụ; trình duyệt có thể chặn JavaScript đọc response do CORS dù server đã xử lý request.

| Lớp | Trách nhiệm cần kiểm tra | Bằng chứng thường dùng |
|---|---|---|
| Trình duyệt | URL, DNS phía client, TLS, HTTP request, JavaScript, cookie, cache và chính sách bảo mật | DevTools Network/Console, HAR, lỗi trình duyệt, request tái hiện bằng curl |
| Proxy / gateway | TLS biên, routing, upstream, load balancing, WAF, timeout và header chuyển tiếp | Access/error log của proxy, upstream address/status/time, request ID |
| Tomcat connector/container | Cổng lắng nghe, HTTP parsing, kết nối, triển khai web application, context path, servlet mapping, filter, session và tài nguyên container | Connector metrics, Tomcat access log, catalina/localhost log, thread dump |
| Ứng dụng | Controller/servlet, xác thực, phân quyền, validation, nghiệp vụ, exception và cấu hình dependency | Application log, trace, exception stack, metrics, log truy vấn |
| Dependency | Database, cache, message broker, identity provider và API bên ngoài | Connection pool metrics, timeout, health check, server-side log của dependency |

Ranh giới này là mô hình chẩn đoán. Một sản phẩm có thể kiêm nhiều vai trò; Tomcat chẳng hạn có HTTP Connector và servlet container. Điều quan trọng là xác định thành phần nào thực sự nhận request, thành phần nào tạo response và thành phần nào ghi nhận lỗi.

## 2. Bắt đầu bằng bằng chứng của một request cụ thể

Trước khi thay đổi cấu hình hoặc restart dịch vụ, hãy ghi lại một trường hợp lỗi có thể tái hiện. Tối thiểu cần có:

- Thời điểm xảy ra lỗi, bao gồm múi giờ.
- URL đầy đủ, HTTP method và môi trường xảy ra lỗi.
- Status code hoặc thông báo lỗi chính xác; nếu không có response thì ghi rõ trình duyệt báo lỗi mạng, timeout hay request bị hủy.
- Request ID hoặc trace ID nếu hệ thống có hỗ trợ.
- Người dùng/nhóm quyền ở dạng định danh đã được phép ghi log, không ghi mật khẩu hoặc token.
- Tần suất: luôn xảy ra, chỉ với một người dùng, một URL, một instance, hay chỉ khi tải cao.
- Thời gian phản hồi và các bước tái hiện.

Một lỗi chỉ xảy ra ở một trình duyệt hoặc một mạng có thể chỉ ra vấn đề phía client, DNS, proxy doanh nghiệp hay cookie. Lỗi chỉ xuất hiện ở một instance có thể liên quan đến cấu hình lệch, deployment, session hoặc tài nguyên cục bộ. Lỗi chỉ xuất hiện khi tải cao thường cần kiểm tra timeout, thread pool, connection pool và dependency.

### Request ID giúp nối các lớp log

Trong hệ thống nhiều lớp, timestamp và URL đơn thuần có thể chưa đủ để nối các bản ghi. Hãy tạo hoặc chuẩn hóa một request ID tại điểm biên đáng tin cậy, chuyển nó qua proxy đến Tomcat và ghi lại trong application log.

Ví dụ cấu hình Nginx có thể đặt một ID cho request và chuyển tiếp ID đó:

~~~nginx
location / {
    proxy_pass http://tomcat_backend;
    proxy_set_header X-Request-ID $request_id;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_set_header Host $host;
}
~~~

Ứng dụng cần đọc và ghi ID này vào log theo cùng một định dạng. Chỉ tin header do proxy đáng tin cậy kiểm soát; không mặc nhiên tin giá trị tùy ý do client gửi lên. Nếu nhiều proxy nối tiếp, cần quy định rõ thành phần nào tạo ID và thành phần nào chỉ chuyển tiếp.

Khi không có request ID, có thể tạm đối chiếu theo timestamp, method, path, client address và thời gian xử lý. Cần lưu ý log ở các máy khác nhau có thể lệch đồng hồ; đồng bộ thời gian hệ thống giúp việc đối chiếu đáng tin cậy hơn.

## 3. Chẩn đoán ở trình duyệt

Trình duyệt vừa là HTTP client vừa là môi trường chạy HTML, CSS và JavaScript. Vì vậy, một lỗi hiển thị không đồng nghĩa backend trả lỗi. Hãy kiểm tra cả request mạng lẫn Console.

### 3.1. Dùng DevTools Network và Console

Mở Developer Tools, chọn tab Network, bật Preserve log rồi tái hiện lỗi. Với request đáng chú ý, kiểm tra:

1. **Request URL và method:** có đúng host, context path, path, query và HTTP method không?
2. **Status và response:** server có trả status không? Body là JSON, HTML lỗi từ proxy, trang đăng nhập hay response của ứng dụng?
3. **Request headers:** Host, Origin, Cookie, Authorization, Content-Type và các header tùy chỉnh có được gửi như mong đợi không?
4. **Response headers:** Content-Type, Location, Set-Cookie, Cache-Control, Access-Control-Allow-Origin và các header bảo mật có hợp lệ không?
5. **Timing:** thời gian DNS, connection, TLS, waiting/TTFB và download nằm ở giai đoạn nào?
6. **Initiator:** script, form, navigation hay service worker nào khởi tạo request?

Tab Console giúp phát hiện lỗi JavaScript, lỗi tải tài nguyên, CSP, mixed content và CORS. Hãy giữ nguyên thông báo cùng URL bị ảnh hưởng; một lỗi đầu tiên có thể kéo theo nhiều lỗi thứ cấp.

### 3.2. Các dấu hiệu thường gặp phía browser

| Dấu hiệu | Khả năng cần kiểm tra | Cách xác minh |
|---|---|---|
| Trang trắng nhưng document trả 200 | JavaScript exception, bundle không tải được, API phía client lỗi hoặc lỗi render | Console, Network, source map và response của API |
| Request không có status HTTP | DNS, TCP, TLS, offline, timeout, extension chặn hoặc request bị hủy | Thông báo Network, thử lại bằng curl từ cùng máy |
| Console báo CORS | Preflight OPTIONS hoặc response thiếu/sai CORS header | Kiểm tra cả OPTIONS và request thực, Origin và response headers |
| Tài nguyên bị chặn bởi CSP | Content Security Policy không cho phép script, style, image hoặc connect đích đó | Console và header Content-Security-Policy |
| Cookie không được gửi | Domain, Path, Secure, SameSite, expiry hoặc chính sách third-party cookie | Request Cookie và response Set-Cookie |
| Nội dung cũ dù backend đã cập nhật | Browser cache, service worker, CDN hoặc cache proxy | Disable cache, kiểm tra cache headers và service worker |
| Redirect lặp hoặc quay lại trang login | Cookie session không được lưu/gửi, scheme/host sai sau proxy, session hết hạn hoặc auth config | Chuỗi 301/302, Location, Set-Cookie và cookie của request tiếp theo |
| Một số file tải được, một số file lỗi | Base path, MIME type, cache, CORS hoặc đường dẫn tương đối sai | So sánh URL và response của từng tài nguyên |

### 3.3. CORS không luôn có nghĩa request chưa đến server

Khi JavaScript gọi API khác origin, trình duyệt áp dụng Same-Origin Policy và CORS. Với request cần preflight, trình duyệt gửi OPTIONS trước để hỏi server có cho phép origin, method và headers tương ứng hay không.

Nếu OPTIONS thất bại hoặc response không có các CORS header phù hợp, trình duyệt có thể không gửi request thực. Trong một số trường hợp khác, request đã tới server và server đã trả response nhưng trình duyệt không cho JavaScript đọc response. Vì thế cần xem Network và log server để biết request dừng ở preflight, ở request thực hay ở bước kiểm tra response của browser.

Không khắc phục CORS bằng cách cho phép mọi origin cùng credentials một cách tùy tiện. Cấu hình phải khớp origin hợp lệ, method, headers và chính sách cookie của ứng dụng.

### 3.4. Cookie, session và redirect

Với ứng dụng có session, kiểm tra Set-Cookie ở response đăng nhập và Cookie ở request tiếp theo. Các thuộc tính thường gây lỗi gồm:

- Domain và Path không bao phủ URL thực tế.
- Cookie có Secure nhưng client đang truy cập qua HTTP.
- SameSite không phù hợp với cách điều hướng hoặc gọi API cross-site.
- Cookie hết hạn hoặc bị trình duyệt chặn theo chính sách riêng tư.
- Proxy kết thúc HTTPS nhưng Tomcat/ứng dụng nhận biết scheme là HTTP, khiến ứng dụng sinh redirect hoặc cookie không đúng.

Nếu browser liên tục quay lại trang đăng nhập, cần so sánh session cookie qua từng bước redirect. Đồng thời kiểm tra cấu hình proxy và forwarded headers ở Tomcat/ứng dụng.

### 3.5. Tái hiện request ngoài browser

Có thể dùng curl để kiểm tra phản hồi HTTP mà không phụ thuộc JavaScript rendering:

~~~bash
curl -v -i https://app.example.com/myapp/api/orders
~~~

Nếu cần gửi cùng method và một header:

~~~bash
curl -v -i \
  -H "Accept: application/json" \
  -H "X-Request-ID: diagnostic-001" \
  https://app.example.com/myapp/api/orders
~~~

So sánh request browser với curl: URL, method, Origin, cookie, Authorization, Content-Type và body. curl không mô phỏng đầy đủ chính sách CORS, cookie jar, JavaScript, service worker hay cache của browser; một request thành công bằng curl không chứng minh trải nghiệm browser cũng đúng.

Không đưa token, cookie phiên thật hoặc dữ liệu cá nhân vào lịch sử shell, ticket hay log chia sẻ. Nếu cần tái hiện xác thực, dùng tài khoản kiểm thử và thông tin truy cập có thời hạn.

## 4. Chẩn đoán ở reverse proxy, gateway hoặc load balancer

Proxy nằm giữa client và Tomcat có thể kết thúc TLS, áp dụng WAF, chọn backend, giới hạn request và quản lý timeout. Khi proxy trả lỗi, response có thể được tạo tại proxy mà Tomcat chưa hề nhận request.

### 4.1. Đọc status cùng nguồn tạo response

| Dấu hiệu | Ý nghĩa thường gặp | Hướng kiểm tra |
|---|---|---|
| 400 trước khi thấy request ở Tomcat | Proxy từ chối request hoặc request không hợp lệ theo parser/policy | Proxy error log, header/body size, URI và WAF rule |
| 401/403 | Có thể do gateway auth, WAF, access policy hoặc ứng dụng | Xác định log nào ghi nhận request và body/header phản hồi |
| 404 | Proxy không có route, sai upstream path hoặc backend trả 404 | So sánh URI trước/sau rewrite và access log của Tomcat |
| 413 | Body vượt giới hạn tại proxy hoặc container | So sánh giới hạn request body ở từng lớp |
| 502 Bad Gateway | Proxy không kết nối được upstream hoặc nhận phản hồi không hợp lệ | Upstream address, connect error, reset, protocol và trạng thái Tomcat |
| 503 Service Unavailable | Upstream không sẵn sàng, hết backend khỏe hoặc ứng dụng/container từ chối | Health check, pool backend, trạng thái deployment và tài nguyên |
| 504 Gateway Timeout | Proxy chờ upstream quá thời hạn | Thời gian connect/response, Tomcat access log, thread và dependency |

Status code chỉ là manh mối. Một ứng dụng cũng có thể chủ động trả 502/503/504; WAF có thể trả 403; proxy có thể chuyển nguyên status từ backend. Hãy xem response body, response headers, proxy log và Tomcat access log để xác định nguồn.

Một số hệ thống Nginx ghi nhận 499 khi client đóng kết nối trước khi Nginx gửi xong response. Đây là mã trạng thái nội bộ thường thấy trong log Nginx, không phải status chuẩn mà client nhận được trong mọi tình huống. Nó có thể xuất hiện khi người dùng hủy request, browser timeout hoặc client đóng kết nối trong lúc upstream vẫn xử lý.

### 4.2. Đọc thời gian upstream

Access log của proxy nên cho biết thời gian request tổng thể, thời gian kết nối upstream, thời gian nhận response từ upstream và upstream nào được chọn. Với Nginx, các biến như request time, upstream connect time, upstream header time và upstream response time giúp khoanh vùng:

- Connect time cao hoặc lỗi kết nối: kiểm tra DNS upstream, route mạng, firewall, cổng Tomcat và tình trạng tiến trình.
- Header time cao: Tomcat hoặc ứng dụng mất nhiều thời gian trước khi gửi response header; kiểm tra thread pool, code và dependency.
- Response time cao sau khi header đã gửi: response body được tạo hoặc truyền chậm; kiểm tra truy vấn, streaming, kích thước dữ liệu và mạng.
- Nhiều upstream lần lượt thất bại: kiểm tra cấu hình backend, health check, instance không khỏe hoặc việc retry làm tăng tải.

Không tăng timeout ngay khi gặp 504. Trước hết phải biết upstream đang chậm ở bước nào. Tăng timeout có thể làm request treo lâu hơn, giữ thread và connection lâu hơn, khiến hệ thống suy giảm nghiêm trọng khi tải tăng.

### 4.3. Kiểm tra routing và header chuyển tiếp

Proxy có thể thay đổi URI trước khi chuyển tiếp. Ví dụ, một location có hoặc không có dấu slash ở cuối trong proxy_pass có thể làm thay đổi phần path được chuyển đến backend. Hãy ghi nhận:

- Host mà proxy nhận và Host mà Tomcat nhận.
- URI gốc và URI sau rewrite.
- Scheme gốc (HTTP/HTTPS), client IP và port.
- Upstream address, retry count và thời gian chờ.
- Header request/response bị xóa, ghi đè hoặc thêm vào.

Các header X-Forwarded-For, X-Forwarded-Proto và X-Forwarded-Host cần có chính sách tin cậy rõ ràng. Tomcat/ứng dụng chỉ nên dùng giá trị do proxy tin cậy thiết lập. Nếu tin trực tiếp header từ client, log IP, redirect, URL tuyệt đối và chính sách bảo mật có thể bị sai hoặc bị giả mạo.

## 5. Chẩn đoán tại Tomcat Connector và Container

Khi request đã đến máy Tomcat, cần phân biệt lỗi ở Connector/Coyote với lỗi trong Catalina hoặc web application.

### 5.1. Connector: cổng, kết nối và HTTP parsing

Connector tiếp nhận kết nối và chuyển request vào container. Kiểm tra:

1. Tiến trình Tomcat có chạy và lắng nghe đúng địa chỉ/cổng không?
2. Proxy có thể kết nối đến địa chỉ backend từ chính máy proxy không?
3. Connector có đang dùng đúng protocol, TLS configuration và certificate nếu kết thúc TLS tại Tomcat không?
4. Có lỗi parse request, header quá lớn, request line không hợp lệ hoặc giao thức không khớp không?
5. Số kết nối, số request đồng thời, thread đang bận và queue có chạm giới hạn không?

Các tham số như maxThreads, maxConnections và acceptCount ảnh hưởng đến khả năng tiếp nhận và xử lý kết nối tùy connector/protocol. Không nên thay đổi chúng theo cảm tính. Cần đối chiếu metrics, thread dump, CPU, heap, latency và thời gian chờ của dependency trước khi điều chỉnh.

Một số lệnh kiểm tra từ máy có quyền truy cập:

~~~bash
curl -v http://127.0.0.1:8080/myapp/health
~~~

Trên Linux có thể xem listener bằng ss:

~~~bash
ss -lntp
~~~

Nếu proxy chạy trên máy khác, kiểm tra từ máy proxy đến địa chỉ backend thật. Kiểm tra localhost trên máy Tomcat chỉ chứng minh dịch vụ có thể nhận kết nối nội bộ tại máy đó, không chứng minh firewall hoặc network path từ proxy hoạt động.

### 5.2. Catalina: triển khai ứng dụng và định tuyến

Catalina quản lý cấu trúc container. Một request cần đi qua đúng Engine, Host, Context và Wrapper trước khi đến servlet.

| Thành phần | Câu hỏi cần kiểm tra | Ví dụ lỗi |
|---|---|---|
| Engine | Request được đưa vào Engine nào? | Cấu hình nhiều Engine hoặc default host không như mong đợi |
| Host | Host name có khớp virtual host không? | Domain trỏ vào Host khác hoặc app nằm dưới Host khác |
| Context | Context path và ứng dụng đã triển khai chưa? | Gọi /api nhưng WAR được triển khai dưới /myapp |
| Wrapper | URL pattern có ánh xạ đến servlet không? | Sai mapping, thiếu servlet hoặc sai method mapping |
| Filter | Filter có chặn, redirect hoặc throw exception không? | Auth filter, CORS filter, encoding filter |

Một số nguyên nhân phổ biến:

- WAR không được deploy, deploy thất bại hoặc ứng dụng bị undeploy.
- Tên WAR tạo context path khác với URL mà client gọi.
- Cấu hình context, virtual host hoặc welcome file không đúng.
- Servlet mapping, annotation scan hoặc web.xml không khớp.
- Filter hoặc Valve từ chối request trước khi đến servlet.
- Phiên bản Servlet API hoặc namespace javax/jakarta không tương thích.

Nếu Tomcat trả 404, hãy thử kiểm tra context root trước, sau đó mới kiểm tra mapping và route ứng dụng. Không phải mọi 404 đều do Tomcat: ứng dụng có thể trả 404 có chủ đích khi không tìm thấy bản ghi hoặc endpoint.

### 5.3. Phân biệt các status tại container

| Status | Một số nguyên nhân ở tầng Tomcat/container | Cần đối chiếu |
|---|---|---|
| 400 | HTTP request không hợp lệ, header hoặc request line không được chấp nhận | Connector log, proxy rewrite, request headers |
| 401/403 | Container security constraint, authenticator hoặc filter | Realm/auth config, security constraint, filter log |
| 404 | Context không tồn tại, ứng dụng chưa deploy hoặc servlet/resource mapping không khớp | Host, context path, deployment log, URL mapping |
| 405 | Method không được servlet/endpoint hỗ trợ | Mapping và danh sách HTTP method được phép |
| 413 | Request body vượt giới hạn tại connector hoặc lớp trước | maxPostSize và giới hạn proxy/ứng dụng |
| 500 | Exception trong servlet/filter hoặc lỗi khởi tạo thành phần | Stack trace, localhost/catalina log và application log |
| 503 | Ứng dụng chưa sẵn sàng, đang khởi tạo/ngừng hoạt động hoặc container từ chối xử lý | Deployment state, connector/host/context status và resource saturation |

Đây là các khả năng thường gặp, không phải bảng ánh xạ duy nhất. Hãy xác định response được tạo bởi Connector, Valve, Filter, servlet hay proxy.

### 5.4. Đọc log Tomcat đúng chỗ

Tùy hệ điều hành, cách cài đặt và cấu hình JULI, các log có thể nằm trong thư mục logs hoặc được chuyển sang hệ thống logging tập trung. Những nguồn thường hữu ích:

- **Tomcat startup/catalina log:** lỗi khởi động, cấu hình server, deploy ứng dụng, connector và exception ở phạm vi container.
- **localhost log:** một số thông báo liên quan Host/Context và triển khai web application theo cấu hình logging.
- **Access log:** method, URI, status, bytes, client address và thời gian xử lý nếu AccessLogValve được bật.
- **Application log:** log do framework và code ứng dụng phát ra; vị trí tùy cấu hình.
- **JVM diagnostics:** thread dump, heap, GC và thông tin tiến trình khi sự cố liên quan tài nguyên.

Đừng chỉ tìm chuỗi ERROR. Hãy đối chiếu timestamp và request ID; đọc cả các dòng ngay trước exception để thấy nguyên nhân đầu tiên. Một lỗi deploy lúc khởi động có thể tạo ra hàng loạt 404 sau đó.

Có thể bật AccessLogValve trong cấu hình Host hoặc Engine phù hợp. Ví dụ minh họa:

~~~xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="localhost_access_log"
       suffix=".txt"
       pattern="%h %l %u %t &quot;%r&quot; %s %b %D %{X-Request-ID}i" />
~~~

Pattern trên ghi client address, request line, status, bytes, thời gian xử lý và request ID nhận vào. Hãy kiểm tra cú pháp và vị trí cấu hình theo phiên bản Tomcat đang chạy. Access log có thể chứa URL, query string hoặc thông tin định danh; cần kiểm soát quyền truy cập, thời gian lưu và dữ liệu nhạy cảm.

## 6. Chẩn đoán bên trong ứng dụng

Khi đã chứng minh request tới servlet/controller, tập trung vào application code và cấu hình ứng dụng.

### 6.1. Xác định request đi đến đâu

Theo dõi từ filter hoặc interceptor đến servlet/controller:

- Request có được ánh xạ đúng endpoint không?
- Có bị redirect bởi authentication flow không?
- Authorization có từ chối người dùng hoặc tenant không?
- Validation có từ chối body, parameter hoặc header không?
- Có exception nào bị bắt rồi chuyển thành response lỗi không?
- Có exception handler/global handler nào thay đổi status và response body không?

Với Spring MVC, kiểm tra DispatcherServlet, handler mapping, controller, interceptor, exception resolver và filter chain. Với ứng dụng Servlet thuần, kiểm tra servlet mapping, filter và listener tương ứng. Log cần ghi exception stack đầy đủ ở nơi phù hợp, nhưng response gửi client nên tránh lộ stack trace, SQL, đường dẫn nội bộ hoặc secret.

### 6.2. Phân biệt lỗi nghiệp vụ và lỗi hạ tầng

Một số response có status 4xx là kết quả nghiệp vụ hợp lệ: dữ liệu không hợp lệ, không có quyền, bản ghi không tồn tại hoặc trạng thái đơn hàng không cho phép thao tác. Không nên coi mọi 4xx là lỗi hạ tầng.

Ngược lại, một API có thể trả 200 nhưng payload chứa trạng thái lỗi do hợp đồng API cũ hoặc thiết kế chưa tốt. Hãy kiểm tra response body và log ứng dụng, không dựa riêng vào status.

### 6.3. Kiểm tra dependency

Ứng dụng có thể nhận request đúng nhưng chậm hoặc thất bại khi gọi:

- Database thông qua JNDI DataSource hoặc connection pool.
- Cache như Redis.
- Message broker.
- Identity provider hoặc dịch vụ OAuth/OIDC.
- REST/gRPC API bên ngoài.
- File system, object storage hoặc dịch vụ nội bộ.

Các dấu hiệu cần tìm:

- Connection refused hoặc DNS lookup lỗi ở host dependency.
- Pool hết connection, thời gian chờ lấy connection tăng.
- SQL query chậm, lock contention hoặc deadlock.
- HTTP client timeout, retry quá nhiều hoặc circuit breaker mở.
- Credential hết hạn, TLS certificate không hợp lệ hoặc quyền truy cập bị thu hồi.
- Dependency trả 429, 5xx hoặc response không đúng schema.

Đối chiếu thời gian gọi dependency với tổng thời gian request. Nếu proxy báo 504 sau 30 giây và application trace cho thấy query database mất 29 giây, việc tăng timeout proxy không giải quyết nguyên nhân. Cần tối ưu query, index, transaction, pool hoặc năng lực database.

### 6.4. Thread pool và nghẽn tài nguyên

Khi nhiều request cùng chậm, hãy quan sát:

- CPU có liên tục cao không?
- Heap có tăng, GC pause có kéo dài không?
- Số thread xử lý request đang bận có chạm giới hạn không?
- Thread đang chờ monitor, lock, database connection hoặc network I/O nào?
- Connection pool có còn connection rảnh không?
- Có một endpoint hoặc dependency chiếm phần lớn thời gian không?

Thread dump là ảnh chụp trạng thái thread tại một thời điểm. Có thể lấy nhiều dump cách nhau một khoảng ngắn để xem thread có tiến triển hay mắc kẹt. Với JVM có công cụ phù hợp, ví dụ:

~~~bash
jcmd <pid> Thread.print
~~~

Thay <pid> bằng process ID của JVM Tomcat. Cần bảo vệ thread dump vì stack có thể chứa tên lớp, URL, dữ liệu ngữ cảnh hoặc thông tin nội bộ. Không kết luận thread pool thiếu chỉ từ số thread lớn; cần xem trạng thái thread và tài nguyên mà chúng đang chờ.

## 7. Quy trình khoanh vùng theo thứ tự

Một quy trình thực tế có thể thực hiện như sau:

1. **Tái hiện và ghi nhận:** lấy URL, method, thời gian, status, response body, request ID và phạm vi ảnh hưởng.
2. **Kiểm tra browser:** Network, Console, cookie, CORS, cache, redirect và timing.
3. **Kiểm tra điểm biên:** xác nhận DNS/TLS/kết nối và xem proxy có nhận request không.
4. **Kiểm tra upstream:** xem proxy chọn backend nào, connect time, header time, response time và error log.
5. **Đối chiếu Tomcat:** tìm request trong access log; nếu không thấy, kiểm tra routing và đường mạng trước Tomcat.
6. **Kiểm tra container:** Connector, Host, Context, Wrapper, deployment, Filter, Valve và session.
7. **Kiểm tra ứng dụng:** controller/servlet, auth, validation, exception và business logic.
8. **Kiểm tra dependency:** database, JNDI DataSource, cache, broker và API ngoài.
9. **Xác minh giả thuyết:** dùng một thay đổi nhỏ hoặc một request thử có kiểm soát; so sánh trước/sau bằng cùng tiêu chí.
10. **Ghi nhận nguyên nhân và phòng ngừa:** cập nhật dashboard, alert, runbook, timeout budget và log cần thiết.

Sơ đồ quyết định rút gọn:

~~~mermaid
flowchart TD
    A["Người dùng báo lỗi"] --> B["Tái hiện, ghi URL / thời điểm / request ID"]
    B --> C{"Browser có gửi request?"}
    C -->|Không| D["Kiểm tra DNS, TCP, TLS, cache, JS, CORS, cookie"]
    C -->|Có| E{"Proxy có ghi nhận request?"}
    E -->|Không| F["Kiểm tra DNS, listener, firewall và routing đến proxy"]
    E -->|Có| G{"Tomcat access log có request?"}
    G -->|Không| H["Kiểm tra upstream, rewrite, WAF, timeout và kết nối backend"]
    G -->|Có| I{"Container chuyển đến ứng dụng đúng?"}
    I -->|Không| J["Kiểm tra Connector, Host, Context, mapping, Filter, deploy"]
    I -->|Có| K{"Ứng dụng xử lý thành công?"}
    K -->|Không| L["Kiểm tra exception, auth, validation và nghiệp vụ"]
    K -->|Có| M{"Dependency có khỏe?"}
    M -->|Không| N["Kiểm tra DB, pool, cache, broker và API ngoài"]
    M -->|Có| O["Kiểm tra response, browser rendering và dữ liệu hiển thị"]
~~~

Sơ đồ giúp chọn lớp cần điều tra tiếp theo; trong thực tế có thể có nhiều lỗi đồng thời. Ví dụ, proxy timeout có thể là hậu quả của database chậm, còn browser hủy request có thể làm proxy ghi 499 trong khi ứng dụng vẫn tiếp tục xử lý.

## 8. Bảng triệu chứng và hướng điều tra nhanh

| Triệu chứng | Điểm bắt đầu | Kiểm tra tiếp theo |
|---|---|---|
| Không mở được domain | Browser và DNS | DNS record, resolver, route, firewall, TLS |
| TLS certificate warning | TLS ở browser hoặc proxy | Hostname/SAN, chain, expiry, SNI và nơi kết thúc TLS |
| Browser báo CORS | Browser Network/Console | OPTIONS, Origin, allow headers/methods và response thực |
| Proxy trả 502 | Proxy error log | Backend address, cổng Connector, process, reset và protocol |
| Proxy trả 504 | Upstream timing | Tomcat access time, thread dump, query và API dependency |
| Tomcat trả 404 | Catalina access/deploy log | Host, context path, WAR name, servlet mapping và route |
| Tomcat trả 500 | Application/localhost log | Exception đầu tiên, filter/controller và dependency |
| Chỉ một người dùng lỗi | Browser/session/auth | Cookie, role, tenant, dữ liệu và session affinity |
| Chỉ một instance lỗi | Proxy upstream và instance log | Deployment version, config, JNDI, classloader, session và tài nguyên |
| Chỉ lỗi khi tải cao | Metrics toàn hệ thống | Thread pool, accept queue, CPU, GC, connection pool, DB và retry |
| Đăng nhập xong quay lại login | Cookie và redirect chain | Set-Cookie, SameSite/Secure, session, proxy scheme và auth |
| API trả 200 nhưng UI lỗi | Browser Console và payload | JSON schema, JavaScript, state management và rendering |

## 9. Tình huống thực tế: request bị 504 qua proxy

Giả sử người dùng gọi endpoint xem báo cáo. Khi chạy qua domain công khai, request mất khoảng 30 giây rồi trả 504. Khi gọi health endpoint thì vẫn nhận 200.

Không nên bắt đầu bằng cách tăng proxy timeout. Hãy lần theo cùng request:

**Bước 1 — Browser:** Network cho thấy request được gửi đầy đủ, không có lỗi DNS/TLS, response 504 là HTML do gateway tạo. TTFB gần 30 giây.

**Bước 2 — Proxy:** error log ghi upstream timed out while reading response header. Upstream address trỏ đúng Tomcat instance. Connect time thấp, thời gian chờ header gần 30 giây. Điều này cho thấy proxy kết nối được Tomcat nhưng chưa nhận response header đúng hạn.

**Bước 3 — Tomcat:** access log có request tương ứng và thời gian xử lý gần 30 giây. Như vậy request đã đến Tomcat; lỗi không dừng ở browser hay routing đến proxy.

**Bước 4 — Ứng dụng:** application log cho thấy controller gọi dịch vụ báo cáo, sau đó chờ lấy connection từ DataSource. Metrics cho thấy connection pool đã hết connection rảnh và thời gian chờ tăng.

**Bước 5 — Dependency:** truy vấn báo cáo chạy lâu và giữ connection trong transaction quá lâu. Nhiều request đồng thời làm pool cạn.

Giả thuyết nguyên nhân đã được thu hẹp về truy vấn và cách sử dụng connection. Hướng khắc phục có thể gồm tối ưu query/index, giảm thời gian giữ transaction, kiểm tra leak connection, điều chỉnh pool dựa trên giới hạn database và giới hạn concurrency của endpoint. Sau thay đổi, đo lại thời gian query, pool wait, request latency và tỷ lệ 504 dưới tải đại diện.

Health endpoint vẫn trả 200 vì nó không đi qua cùng đường xử lý báo cáo và có thể không truy cập database. Một health check đơn giản không chứng minh mọi nghiệp vụ của ứng dụng đang khỏe.

## 10. Logging, monitoring và tracing để giảm thời gian xử lý

Một hệ thống production nên có ba lớp quan sát bổ trợ nhau:

### Logs — biết chuyện gì đã xảy ra

- Proxy access/error log: request, upstream, status và thời gian.
- Tomcat access log: request đã vào container và mất bao lâu.
- Tomcat/container log: startup, deploy, connector, context và lỗi runtime.
- Application log: request ID, business operation, exception và dependency.
- Dependency log: truy vấn, connection, timeout và lỗi phía dịch vụ đích.

Log nên có timestamp chuẩn, mức độ, service/instance, request ID và thông tin đủ để tìm nguyên nhân. Tránh ghi password, access token, session ID nguyên vẹn, dữ liệu thẻ hoặc payload nhạy cảm. Dùng masking, allowlist field và kiểm soát quyền truy cập.

### Metrics — biết vấn đề đang xảy ra ở quy mô nào

Các chỉ số hữu ích:

- Request rate, tỷ lệ 4xx/5xx và latency p50/p95/p99 tại proxy và ứng dụng.
- Upstream connect time, response time, retry và số backend unhealthy.
- Tomcat busy threads, current threads, max threads, active connections và request processing time.
- JVM heap usage, GC pause, CPU, process uptime và số thread.
- Database pool active/idle/waiting, query latency, timeout và số connection.
- Tỷ lệ lỗi, latency và saturation của cache, broker và API ngoài.

Hãy so sánh metrics theo từng instance để phát hiện một node lệch khỏi phần còn lại. Một số liệu trung bình toàn cụm có thể che khuất một instance đang lỗi.

### Traces — biết thời gian tiêu tốn ở đâu

Distributed tracing chia một request thành các span cho proxy, ứng dụng và dependency. Khi có trace ID nhất quán, có thể thấy tổng thời gian ở controller, database, HTTP client hoặc broker. Cần cấu hình propagation đúng chuẩn và tránh đưa dữ liệu nhạy cảm vào span attributes.

Logs trả lời sự kiện cụ thể; metrics cho biết mức độ và xu hướng; traces cho thấy đường đi và thời gian của một request. Kết hợp cả ba sẽ giúp phân biệt nhanh lỗi tại browser, proxy, Tomcat hay ứng dụng.

## 11. Những sai lầm thường gặp khi xử lý sự cố

**Restart ngay khi thấy 500 hoặc 503.** Restart có thể làm mất bằng chứng, xóa trạng thái và chỉ che triệu chứng tạm thời. Trước khi restart, thu thập log, metrics, thread dump và trạng thái deployment nếu điều kiện cho phép.

**Kết luận 404 luôn là lỗi Tomcat.** 404 có thể do proxy route, context path, servlet mapping hoặc logic nghiệp vụ. Cần tìm nơi tạo response.

**Tăng timeout để chữa mọi 504.** Timeout chỉ là giới hạn chờ. Nếu query, lock hoặc dependency đang nghẽn, tăng timeout có thể làm cạn thread và connection nhanh hơn.

**Chỉ xem catalina log.** Một request có thể được ghi ở access log, application log, proxy log hoặc dependency log. Không có một file log duy nhất chứa toàn bộ hành trình.

**Coi health endpoint 200 là toàn hệ thống khỏe.** Health check cần phân biệt liveness và readiness, đồng thời kiểm tra dependency theo mục tiêu. Một endpoint nhẹ có thể không phát hiện lỗi của luồng nghiệp vụ.

**Thay nhiều cấu hình cùng lúc.** Nếu thay proxy timeout, Tomcat thread pool và database pool đồng thời, rất khó biết thay đổi nào tạo ra kết quả. Thay đổi có giả thuyết, đo lường và rollback rõ ràng.

**Chia sẻ HAR hoặc log chứa thông tin nhạy cảm.** HAR có thể chứa cookie, authorization header, query và dữ liệu request/response. Hãy lọc và che dữ liệu trước khi gửi cho người khác.

## 12. Checklist xử lý một incident

1. Ghi thời điểm, múi giờ, URL, method, status, phạm vi ảnh hưởng và request ID.
2. Lưu bằng chứng browser: Network, Console, redirect, cookie và timing.
3. Xác định response do browser, proxy, Tomcat hay ứng dụng tạo ra.
4. Tìm cùng request trong proxy log và Tomcat access log.
5. Đối chiếu upstream timing, Connector, deployment, context và servlet mapping.
6. Tìm request ID trong application log, exception stack và trace.
7. Kiểm tra dependency, pool, thread, CPU, heap và GC khi có dấu hiệu nghẽn.
8. Kiểm tra cấu hình và thay đổi gần nhất: deploy, certificate, DNS, routing, secret, datasource hoặc firewall.
9. Thử giả thuyết bằng một request có kiểm soát và thay đổi nhỏ.
10. Ghi nguyên nhân gốc, tác động, cách khôi phục và biện pháp ngăn tái diễn.

## Kết luận

Phân biệt lỗi tại trình duyệt, proxy, Tomcat container và ứng dụng là bài toán tìm ranh giới đầu tiên mà request không còn đi đúng đường. Browser DevTools cho biết client đã gửi gì và bị chính sách nào chặn; proxy log cho biết upstream được chọn và thời gian chờ; Tomcat access/container log xác nhận request đã vào runtime và được định tuyến ra sao; application log cùng trace cho biết code và dependency đã làm gì. Khi các lớp cùng ghi request ID, timestamp và thời gian xử lý nhất quán, việc khoanh vùng từ lỗi hiển thị đến nguyên nhân gốc sẽ nhanh và có thể kiểm chứng hơn.
