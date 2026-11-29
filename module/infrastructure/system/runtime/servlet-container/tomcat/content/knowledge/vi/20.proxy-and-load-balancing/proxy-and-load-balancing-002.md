# Chuyển tiếp Host, scheme, port và địa chỉ máy khách

Trong một hệ thống chạy Apache Tomcat sau reverse proxy, ingress hoặc load balancer, kết nối mà Tomcat trực tiếp nhận **không nhất thiết giống** kết nối mà browser đã thiết lập. Người dùng có thể truy cập `https://app.example.test/shop/orders` trên cổng 443, trong khi Nginx nhận TLS rồi chuyển HTTP tới Tomcat trên `127.0.0.1:8080`. Nếu không truyền và diễn giải đúng metadata của request gốc, ứng dụng có thể tạo redirect sai sang `http://...:8080`, đặt cookie không đúng thuộc tính, ghi log toàn địa chỉ proxy hoặc áp dụng chính sách bảo mật nhầm đối tượng.

Bốn nhóm thông tin cần bảo toàn có chủ đích là **Host (tên host mà người dùng truy cập), scheme (`http`/`https`), port bên ngoài và địa chỉ client gốc**. Đây không chỉ là vấn đề hiển thị URL: các giá trị có thể ảnh hưởng đến OAuth redirect URI, login/session, absolute link, rate limiting, audit log, WebSocket URL và việc xác định một request có đi qua HTTPS thật hay không.

Tomcat cung cấp các cấu hình Connector tĩnh như `proxyName`/`proxyPort` và cơ chế xử lý header qua `RemoteIpValve` hoặc `RemoteIpFilter`. Dù chọn cách nào, nguyên tắc quan trọng nhất vẫn là **chỉ tin metadata forwarding do những proxy thực sự đáng tin tạo hoặc chuẩn hóa**; tuyệt đối không tin mọi `X-Forwarded-*` được client gửi tới như thể đó là sự thật.

## 1. Nhìn request từ phía browser và từ phía Tomcat

Giả sử ứng dụng `shop.war` chạy ở Context `/shop`:

```text
Browser: https://app.example.test/shop/orders
      |
      | HTTPS :443, Host/authority = app.example.test
      v
Nginx / Load Balancer: 10.0.0.10
      |
      | HTTP :8080, TCP peer của Tomcat = 10.0.0.10
      v
Tomcat: http://10.0.0.20:8080/shop/orders
```

```mermaid
flowchart LR
    C[Client 198.51.100.23] -->|HTTPS 443, app.example.test| P[Trusted reverse proxy 10.0.0.10]
    P -->|HTTP 8080, forwarding headers| T[Tomcat 10.0.0.20]
    T --> V[RemoteIpValve / Connector metadata]
    V --> S[Servlet: getScheme, getServerName, getRemoteAddr]
```

Địa chỉ IP trong sơ đồ thuộc những dải minh họa dành cho tài liệu. Những giá trị quan sát được trước khi có cấu hình proxy-aware có thể khác nhau tùy proxy có bảo toàn `Host` hay không.

| Thuộc tính | Góc nhìn client | Kết nối backend Tomcat nhận | Giá trị ứng dụng thường cần |
|---|---|---|---|
| Host | `app.example.test` | Có thể là `10.0.0.20`, `localhost` hoặc Host đã được proxy giữ | Host public đã được kiểm soát |
| Scheme | `https` | `http` nếu TLS termination tại proxy | `https` cho URL/secure policies |
| Port | `443` | `8080` | `443` |
| Client address | `198.51.100.23` | TCP peer `10.0.0.10` | Địa chỉ client được suy ra từ chuỗi proxy đáng tin |

Khi chạy trực tiếp không qua proxy, metadata từ socket và HTTP request thường đã đủ. Khi qua nhiều proxy, phải định nghĩa rõ **nơi nào sở hữu sự thật gốc** và **nơi nào được quyền viết lại request metadata**.

## 2. Các Servlet API phụ thuộc vào metadata chuyển tiếp

Trong Servlet, những API sau thường bị ảnh hưởng:

```java
String scheme = request.getScheme();             // http hoặc https
boolean secure = request.isSecure();             // kết nối được coi là secure?
String serverName = request.getServerName();     // tên host trong request
int serverPort = request.getServerPort();         // port request được trình bày
String remoteAddr = request.getRemoteAddr();     // client address sau proxy-aware processing
String remoteHost = request.getRemoteHost();
String requestUrl = request.getRequestURL().toString();
String contextPath = request.getContextPath();
```

Sự khác biệt dễ bỏ qua:

- `getServerName()`/`getServerPort()` mô tả **server authority** mà request được xử lý theo, không phải hostname/IP vật lý của máy Tomcat.
- `getScheme()` và `isSecure()` là hai tín hiệu liên quan nhưng khác nhau; khi cấu hình proxy phải bảo đảm chúng nhất quán. Nếu scheme là HTTPS mà `isSecure()` vẫn false, logic cookie/redirect hoặc một số framework có thể hoạt động sai.
- `getRemoteAddr()` mặc định phản ánh địa chỉ đầu kia của **kết nối TCP đến Tomcat**. Phía sau proxy, đó thường là IP của proxy chứ chưa phải IP client.
- `getLocalAddr()`/`getLocalPort()` mô tả local socket tại backend; không nên dùng chúng để dựng URL public.
- `getContextPath()` phụ thuộc vào Context mapping của Tomcat; truyền `X-Forwarded-Proto` không làm đường dẫn `/shop` tự biến mất.

`request.getRequestURL()` được xây từ các thành phần request mà container cung cấp. Nếu scheme/host/port sai, URL tuyệt đối được tạo bởi Servlet hoặc framework cũng có thể sai dù backend xử lý nghiệp vụ thành công.

### 2.1. Ví dụ redirect bị sai

Giả sử một Servlet tạo URL xác nhận email bằng `getRequestURL()` hoặc framework đọc request scheme/port:

```text
Mong đợi: https://app.example.test/shop/confirm?token=...
Sai:      http://10.0.0.20:8080/shop/confirm?token=...
```

URL sai có thể làm lộ địa chỉ mạng nội bộ, dẫn client sang HTTP, khiến callback từ OAuth/OIDC bị từ chối hoặc gây redirect loop khi proxy buộc HTTPS. Việc sửa đúng nên bắt đầu từ **request metadata và boundary proxy**, không phải vá chuỗi URL ở hàng chục Controller khác nhau.

## 3. Host là gì và khác gì với TLS SNI?

Với HTTP/1.1, client dùng `Host` để cho biết tên host (và đôi khi port) của request:

```http
GET /shop/orders HTTP/1.1
Host: app.example.test
```

Với HTTP/2, thông tin authority thường xuất hiện trong pseudo-header `:authority`. Trong TLS, SNI được gửi ở handshake để lựa chọn cấu hình/certificate phù hợp. Ba khái niệm có liên quan nhưng **không đồng nhất**:

| Giá trị | Giai đoạn | Chức năng |
|---|---|---|
| TLS SNI | Trước HTTP, trong TLS handshake | Cho server/proxy chọn certificate/TLS configuration |
| HTTP `Host` / `:authority` | Trong HTTP request | Định danh authority mà request nhắm tới và phục vụ routing |
| `X-Forwarded-Host` / `Forwarded: host=...` | Giữa các hop proxy | Mô tả authority bên ngoài khi backend request đã bị thay đổi |

Một reverse proxy có thể nhận HTTPS với SNI `app.example.test` rồi chuyển request tới Tomcat với `Host: 127.0.0.1:8080`. Nếu muốn Tomcat và ứng dụng dùng hostname public, proxy có thể **giữ Host gốc đã được kiểm tra**, hoặc chuyển tiếp hostname qua header chuẩn hóa mà Tomcat được cấu hình hiểu.

**Host header injection** là rủi ro nếu ứng dụng trực tiếp tin `Host`/`X-Forwarded-Host` không kiểm soát rồi đưa chúng vào reset-password link, redirect hoặc link có token. Ở ranh giới public, nên chỉ chấp nhận các hostname được phê duyệt; request Host ngoài allowlist phải bị từ chối hoặc được ánh xạ sang canonical host theo chính sách. TLS certificate khớp hostname không thay thế kiểm tra Host ở tầng HTTP.

## 4. Scheme và port: TLS termination thay đổi điều gì?

Khi TLS kết thúc ở reverse proxy, kết nối browser → proxy là HTTPS, nhưng proxy → Tomcat có thể là HTTP. Tomcat không thể tự biết scheme gốc nếu không có cấu hình hoặc header đã được xác thực từ proxy.

```text
External URL: https://app.example.test:443/shop
Backend:      http://10.0.0.20:8080/shop
Desired Servlet request properties:
  scheme     = https
  secure     = true
  serverName = app.example.test
  serverPort = 443
```

Không dùng “port 8080 nghĩa là HTTP công khai” hay “proxy dùng HTTPS nên mọi backend request đều secure” làm quy tắc tự động. Có các mô hình TLS re-encryption (proxy → Tomcat cũng HTTPS), traffic nội bộ được chặn tại mạng riêng hoặc mTLS giữa các hop. Metadata cần thể hiện **URL client nhìn thấy**, trong khi thông tin socket backend vẫn phục vụ mục đích network diagnostics và threat model.

### 4.1. Hậu quả khi không bảo toàn scheme/port

- Redirect từ HTTPS sang HTTP hoặc redirect loop nhiều lần.
- Link tuyệt đối trong email, response và API tài liệu chứa sai port nội bộ.
- `Secure` cookie không được đặt hoặc framework từ chối thao tác vì request được coi là insecure.
- OAuth/OIDC `redirect_uri` khác URI đã đăng ký ở identity provider.
- CSRF Origin/Referer validation hoặc callback host checks thất bại vì public authority không khớp.
- WebSocket client nhận URL `ws://` thay vì `wss://` nếu framework tự dựng URL từ request sai.

Giải pháp là cấu hình đúng ở một boundary đáng tin, sau đó kiểm tra **giá trị Servlet API**, không chỉ quan sát rằng trang chủ trả `200`.

## 5. Địa chỉ client và chuỗi proxy

Giả sử client thật là `198.51.100.23` và request đi qua hai proxy:

```text
Client 198.51.100.23
   -> Edge proxy 203.0.113.9
   -> Internal proxy 10.0.0.10
   -> Tomcat 10.0.0.20
```

`request.getRemoteAddr()` tại Tomcat ban đầu thường là `10.0.0.10`, địa chỉ TCP peer của internal proxy. Header `X-Forwarded-For` có thể chứa danh sách địa chỉ theo thứ tự các hop:

```http
X-Forwarded-For: 198.51.100.23, 203.0.113.9
```

Tuy nhiên, **không bao giờ coi phần tử đầu tiên của `X-Forwarded-For` là client IP đáng tin trong mọi trường hợp**. Client bên ngoài có thể tự gửi một header `X-Forwarded-For` giả. Nếu edge proxy chỉ nối thêm thay vì loại bỏ giá trị do client cung cấp, chuỗi có thể bị chèn IP không thuộc đường đi thật:

```http
X-Forwarded-For: 192.0.2.99, 198.51.100.23, 203.0.113.9
```

Trong ví dụ này, `192.0.2.99` có thể là giá trị do client tự khai. Hệ thống muốn xác định client address hợp lý phải bắt đầu từ **TCP peer đã biết là proxy** rồi phân tích các hop tin cậy theo chính sách, thường từ phải sang trái, thay vì chọn địa chỉ trái nhất một cách máy móc.

### 5.1. Khác nhau giữa proxy nội bộ và proxy đáng tin

Với `RemoteIpValve`, khái niệm cấu hình thường gồm:

- **`internalProxies`:** các địa chỉ proxy nội bộ mà Tomcat có thể bỏ qua khi phân tích chuỗi forwarded-for; tùy cấu hình, các hop này không cần được giữ lại trong danh sách `X-Forwarded-By`.
- **`trustedProxies`:** các proxy được tin cậy nhưng có thể được ghi nhận là những hop trung gian của request.
- **Untrusted hop:** địa chỉ không thuộc phạm vi tin cậy; hệ thống không thể tự xác nhận những địa chỉ đứng xa hơn về phía client chỉ nhờ header.

Với nhiều proxy, IP client được chọn thường là **hop cuối cùng nằm ngoài chuỗi proxy đã được xác nhận đáng tin**; điều này không nhất thiết là thiết bị vật lý cuối cùng của người dùng nếu họ dùng VPN, CDN hoặc proxy cá nhân. Địa chỉ client còn có thể là IPv6 hoặc giá trị đã được ẩn/ẩn danh theo chính sách riêng tư.

Điểm cần bảo đảm: Tomcat **không trực tiếp mở cổng backend cho Internet**, và chỉ các proxy được phê duyệt mới có thể gửi header forwarding mà ứng dụng tin tưởng.

## 6. Các header forwarding phổ biến

Có hai họ header chính.

### 6.1. Bộ `X-Forwarded-*` trên thực tế

| Header | Ví dụ | Thông tin truyền tải |
|---|---|---|
| `X-Forwarded-For` | `198.51.100.23, 203.0.113.9` | Chuỗi địa chỉ client và các hop proxy |
| `X-Forwarded-Proto` | `https` | Scheme bên ngoài, thường là HTTP/HTTPS |
| `X-Forwarded-Host` | `app.example.test` | Host ban đầu khi Host backend bị thay đổi |
| `X-Forwarded-Port` | `443` | Port bên ngoài |
| `X-Forwarded-By` | `203.0.113.9` | Các proxy trung gian, khi proxy/container hỗ trợ |
| `X-Forwarded-Prefix` | `/shop` | Prefix bên ngoài khi proxy rewrite path; không có semantics tự động thống nhất ở mọi Servlet container |

Đây là các header được dùng rộng rãi nhưng không phải giao thức xác thực. Một client HTTP có thể gửi chúng nếu edge không chặn, vì vậy **người viết header ở trust boundary** và **người đọc header tại backend** phải được cấu hình tương thích.

### 6.2. Header chuẩn `Forwarded`

RFC 7239 định nghĩa header `Forwarded` có cú pháp có cấu trúc, ví dụ:

```http
Forwarded: for=198.51.100.23;proto=https;host=app.example.test
```

Với IPv6, giá trị có thể cần đặt trong dấu nháy và dấu ngoặc vuông theo cú pháp chuẩn:

```http
Forwarded: for="[2001:db8::1234]";proto=https;host=app.example.test
```

Khi có nhiều proxy, có thể có nhiều phần tử `Forwarded` phân tách bằng dấu phẩy. Các token `for`, `by`, `host`, `proto` phải được parse theo quy tắc của RFC; không nên tự tách chuỗi bằng một biểu thức regex đơn giản rồi mặc định mọi giá trị đều an toàn.

**Không giả định Tomcat `RemoteIpValve` mặc định parse header `Forwarded` chuẩn.** Cấu hình phổ biến của Valve dùng `remoteIpHeader`, `protocolHeader`, `hostHeader`, `portHeader` để đọc các header đơn giản kiểu `X-Forwarded-*`. Nếu proxy chỉ gửi `Forwarded` mà Tomcat/Filter/framework chỉ đọc `X-Forwarded-*`, metadata ứng dụng vẫn có thể sai. Chọn một hợp đồng nhất quán giữa proxy và phía backend, tránh hai nguồn mâu thuẫn.

### 6.3. Ai có quyền đặt header nào?

Một chính sách rõ ràng thường là:

1. **Public edge** loại bỏ/ghi đè những header forwarding do Internet client tự gửi, hoặc parse và chuẩn hóa chúng theo quy tắc đã được kiểm chứng.
2. Edge ghi metadata đã biết của kết nối thực: client TCP IP, scheme TLS, external Host/port được cho phép.
3. Internal proxy nối thêm thông tin hop của mình, nhưng không để một client không tin cậy thay đổi vùng metadata đã xác minh.
4. Tomcat chỉ xử lý forwarded metadata nếu trực tiếp nhận request từ peer thuộc danh sách proxy đáng tin.
5. Application dùng các Servlet API sau khi container đã xử lý, **không tự đọc raw header** để ra quyết định bảo mật khác với container.

Nếu có CDN/edge ngoài quản lý của tổ chức, cần làm rõ IP ranges/trust model của CDN và cách edge gần Tomcat bảo vệ nguồn forwarded header; không tin một `X-Real-IP` chỉ vì nó mang tên “real”.

## 7. Cách 1: Connector proxy attributes khi frontend cố định

Với kiến trúc đơn giản, Tomcat chỉ nhận traffic từ một reverse proxy cố định, external hostname và HTTPS port luôn giống nhau, có thể sử dụng `proxyName`, `proxyPort`, `scheme` và `secure` trên Connector:

```xml
<!-- Minh họa: chỉ backend traffic đáng tin mới được phép đến cổng 8080. -->
<Connector port="8080"
           address="127.0.0.1"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           proxyName="app.example.test"
           proxyPort="443"
           scheme="https"
           secure="true" />
```

Khi ứng dụng đọc request được chuyển qua Connector này, những giá trị server/scheme/secure được thể hiện theo metadata đã cấu hình:

```text
request.getServerName() -> app.example.test
request.getServerPort() -> 443
request.getScheme()     -> https
request.isSecure()      -> true
```

Những điểm giới hạn:

- Cấu hình này **tĩnh**, không tự lựa chọn host/port khác nhau cho từng request.
- Nó **không tự sửa `getRemoteAddr()` thành client IP gốc**.
- Nếu client có thể truy cập Connector trực tiếp bằng HTTP, Tomcat có thể bị buộc nhìn request đó như HTTPS do cấu hình tĩnh, tạo sai lệch về bảo mật. Phải khóa đường vào bằng bind address, firewall/network policy và LB.
- Với nhiều virtual Host hoặc proxy chấp nhận cả HTTP lẫn HTTPS trên cùng đường backend, một bộ `proxyName`/`scheme` cố định có thể không chính xác.
- Không cấu hình trùng hoặc chồng chéo với `RemoteIpValve` khi chưa xác định rõ thứ tự ưu tiên và các thuộc tính mà mỗi bên điều chỉnh.

Giải pháp Connector proxy attributes phù hợp nhất cho trường hợp **một external origin cố định cho cả Connector**. Khi một Connector nhận nhiều hostname, scheme hoặc port khác nhau, cách xử lý dựa trên header từ proxy đáng tin có thể linh hoạt hơn.

## 8. Cách 2: RemoteIpValve xử lý metadata theo từng request

`org.apache.catalina.valves.RemoteIpValve` cho phép Tomcat diễn giải metadata được reverse proxy gửi, với điều kiện peer trực tiếp thuộc tập proxy được cấu hình tin cậy. Valve thường được đặt ở `<Engine>` hoặc `<Host>` tùy phạm vi cần áp dụng và cấu trúc hệ thống.

Ví dụ Tomcat chỉ nhận kết nối từ Nginx trên loopback và Nginx gửi `X-Forwarded-*`:

```xml
<Engine name="Catalina" defaultHost="localhost">
    <Valve className="org.apache.catalina.valves.RemoteIpValve"
           remoteIpHeader="x-forwarded-for"
           protocolHeader="x-forwarded-proto"
           protocolHeaderHttpsValue="https"
           hostHeader="x-forwarded-host"
           portHeader="x-forwarded-port"
           internalProxies="127\.0\.0\.1|::1"
           httpServerPort="80"
           httpsServerPort="443" />
    <!-- Host, Realm và các thành phần còn lại ... -->
</Engine>
```

Ví dụ này minh họa ý tưởng cấu hình chứ không phải `server.xml` hoàn chỉnh. Các thuộc tính, giá trị mặc định và quy tắc của `RemoteIpValve` cần đối chiếu với **đúng nhánh Tomcat đang chạy**. Biểu thức `internalProxies` là regex Java; trong file XML, dấu `\` phải được giữ theo cú pháp regex đúng và địa chỉ phải khớp với IP peer mà Tomcat **thực tế nhìn thấy**. Ví dụ trên chỉ phù hợp khi proxy ở loopback. Nếu proxy ở `10.0.0.10`, phải dùng allowlist đúng cho địa chỉ đó, không copy một regex rộng bao trùm mọi proxy giả định.

### 8.1. Ý nghĩa từng cấu hình quan trọng

| Thuộc tính | Tác dụng | Rủi ro nếu sai |
|---|---|---|
| `remoteIpHeader` | Header chứa danh sách địa chỉ IP chuyển tiếp, thường `x-forwarded-for` | Ghi nhầm proxy/client IP, tin dữ liệu giả |
| `protocolHeader` | Header scheme ban đầu, thường `x-forwarded-proto` | `getScheme()` và `isSecure()` sai |
| `protocolHeaderHttpsValue` | Giá trị được coi là HTTPS, thường `https` | Có thể đánh dấu secure sai khi header không phù hợp |
| `hostHeader` | Header host bên ngoài, thường `x-forwarded-host` | Host trong absolute URL, redirect sai hoặc bị injection |
| `portHeader` | Header external port, thường `x-forwarded-port` | URL xuất hiện `:8080`, `:80` hoặc port không đúng |
| `httpServerPort` / `httpsServerPort` | Port mặc định dùng khi suy luận theo scheme và không có external port rõ ràng | Mismatch với listener ngoài dùng port không chuẩn |
| `internalProxies` | Regex xác định peer/hop proxy nội bộ | Không nhận proxy đúng hoặc nhận cả peer không tin cậy |
| `trustedProxies` | Regex cho các proxy bổ sung được tin tưởng | Chọn sai client IP trong chuỗi nhiều hop |

`RemoteIpValve` không phải một cơ chế tự chứng thực IP trong header. Sức mạnh của nó nằm ở chỗ kết hợp **TCP peer đáng tin** với **quy tắc header chain** đã được định nghĩa. Nếu cho phép Internet gọi trực tiếp backend hoặc khai báo `internalProxies` quá rộng, kẻ tấn công có thể khai thác niềm tin nhầm vào forwarded header.

### 8.2. Phạm vi Valve và log của Tomcat

Nếu Valve ở Engine, nó có thể ảnh hưởng các Host/Context được xử lý qua Engine. Nếu chỉ một Host cần proxy-aware semantics, cân nhắc cấu hình tại Host tương ứng để giảm phạm vi ảnh hưởng.

Khi dùng `AccessLogValve`, có thể cần bật khả năng lấy địa chỉ/scheme đã được `RemoteIpValve` ghi qua request attributes, tùy thứ tự Valve và phiên bản Tomcat. Ví dụ minh họa:

```xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="access_log"
       suffix=".txt"
       requestAttributesEnabled="true"
       pattern="%a %t &quot;%r&quot; %s %b" />
```

Trong nhiều cấu hình, `RemoteIpValve` điều chỉnh request metadata trong quá trình xử lý rồi phục hồi giá trị socket khi thoát pipeline; các request attributes giúp AccessLogValve ghi giá trị client address đã được xử lý đúng. Cần **kiểm tra log thực tế** sau triển khai; không coi `%a` hay một dòng raw `X-Forwarded-For` là bằng chứng mặc nhiên về client IP tin cậy.

Không log toàn bộ forwarding headers, cookie, Authorization token hoặc dữ liệu định danh nhạy cảm nếu không có lý do được phê duyệt. Địa chỉ IP cũng có thể là dữ liệu cá nhân theo chính sách và pháp luật áp dụng.

## 9. Cách 3: RemoteIpFilter và cấu hình ở framework

Tomcat còn có `org.apache.catalina.filters.RemoteIpFilter` với mục đích tương tự ở tầng web application. Một số framework như Spring cũng có cơ chế xử lý forwarded headers riêng, chẳng hạn `ForwardedHeaderFilter` hoặc cấu hình tương đương của runtime tích hợp.

| Cách xử lý | Phạm vi | Khi nào phù hợp |
|---|---|---|
| Connector `proxyName`/`proxyPort`/`scheme` | Cố định cho Connector | Một external origin cố định và đường vào backend được khóa |
| `RemoteIpValve` | Tầng container, có thể áp dụng cho Host/Engine | Nhiều webapp, cần đồng nhất Servlet metadata và access log |
| `RemoteIpFilter` | Tầng Filter của từng webapp | Chỉ một số ứng dụng cần xử lý proxy metadata theo hợp đồng rõ |
| Framework forwarded-header handling | Tầng framework | Khi framework chịu trách nhiệm đầy đủ và trust boundary đã được kiểm soát |

**Không bật tất cả cơ chế cùng lúc theo thói quen.** Nếu Tomcat đã sửa scheme/host/client IP bằng Valve, framework có thể đọc lại một `X-Forwarded-Host` chưa được chuẩn hóa và làm giá trị thay đổi lần nữa. Nếu dùng Filter ở app, một số thành phần xử lý trước Filter như container security/redirect hoặc access log có thể không thấy cùng metadata như code trong app. Chọn **một tầng sở hữu việc diễn giải header** và kiểm tra cả URL, security, logging theo chính sách đó.

Chỉ khi thật sự cần mới để nhiều tầng cùng tham gia, với hợp đồng rõ ai đặt giá trị, ai xóa header, ai đọc và thứ tự xử lý. Các thuộc tính cụ thể của Filter/Valve phụ thuộc phiên bản; không copy cấu hình không đối chiếu tài liệu Tomcat đang chạy.

## 10. Cấu hình reverse proxy mẫu với Nginx

Ví dụ triển khai đơn giản: Nginx và Tomcat cùng máy, Nginx kết thúc TLS trên cổng 443, Tomcat chỉ nghe loopback 8080. Nginx là **public trust boundary** và xác lập metadata dựa trên kết nối thực:

```nginx
server {
    listen 443 ssl;
    server_name app.example.test;

    ssl_certificate     /etc/nginx/tls/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/private.key;

    location / {
        proxy_pass http://127.0.0.1:8080;

        proxy_set_header Host              $host;
        proxy_set_header X-Forwarded-Host  $host;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Port  443;

        # Đây là edge nhận request trực tiếp từ client, nên ghi đè giá trị giả mạo.
        proxy_set_header X-Forwarded-For   $remote_addr;
    }
}
```

Trong ví dụ này, `proxy_pass` không kèm phần URI path mới nên giữ nguyên đường dẫn request chuyển tới Tomcat; `/shop/orders` vẫn là `/shop/orders`. Nginx cần cấu hình khác để xử lý HTTP port 80, unknown Host, health checks, timeout, WebSocket và yêu cầu TLS thực tế. Đây **không** phải cấu hình Nginx production hoàn chỉnh.

Lý do dùng `X-Forwarded-For $remote_addr` thay cho nối tiếp header ở **public edge**: edge chủ động ghi đè giá trị có thể do client gửi. Biến `$proxy_add_x_forwarded_for` hữu ích trong một chuỗi proxy được thiết kế đúng, nhưng tại edge trực tiếp nhận Internet, nó cũng có thể giữ nguyên một giá trị `X-Forwarded-For` do client tự khai nếu không có bước loại bỏ/chuẩn hóa trước.

Với một proxy nội bộ nằm sau CDN đã được xác minh, `$remote_addr` lúc này có thể là IP của CDN chứ không phải người dùng. Cần cấu hình rõ **CDN nào là trusted** và cách nó truyền địa chỉ; không lấy `$http_x_forwarded_for` từ bất kỳ request nào làm client IP gốc. Khi nhiều tầng cùng xử lý, phải mô tả chính xác header chain tại từng hop.

### 10.1. Giữ Host nhưng chặn Host không mong muốn

`proxy_set_header Host $host` giữ tên host đã được Nginx xác định, nhưng không tự chứng minh `$host` thuộc tập hostname ứng dụng cho phép nếu cấu hình virtual server/default server cho phép nhận unknown Host. Nên có server/default route từ chối host ngoài allowlist và không dựng password-reset links chỉ từ request Host chưa xác minh.

Nếu hệ thống chỉ chấp nhận duy nhất `app.example.test`, có thể cấu hình canonical Host/forwarded host ở edge theo hostname cố định đã được phê duyệt. Nếu cần multi-domain, sử dụng allowlist/routing tương ứng và kiểm tra SNI/Host/authority nhất quán theo chính sách.

### 10.2. Nginx với hai tầng proxy

Nếu có CDN hoặc LB ở trước Nginx, Nginx không còn là edge nhận client trực tiếp. Khi đó việc ghi `X-Forwarded-For: $remote_addr` chỉ ghi IP hop ngay trước; để giữ client IP thật cần thiết kế chuẩn hóa ở trust boundary trước đó. Có thể dùng cơ chế real IP của Nginx với **danh sách IP proxy tin cậy chính xác**, sau đó dựng forwarding header cho Tomcat từ địa chỉ đã được xác minh. Không bật tin cậy toàn bộ Internet qua `set_real_ip_from 0.0.0.0/0`.

## 11. Chuyển tiếp metadata qua nhiều proxy: một đường đi mẫu

Giả sử tuyến là Client → Edge LB → Internal proxy → Tomcat:

```mermaid
sequenceDiagram
    participant C as Client 198.51.100.23
    participant E as Edge LB 203.0.113.9
    participant P as Internal proxy 10.0.0.10
    participant T as Tomcat 10.0.0.20
    C->>E: HTTPS app.example.test:443
    Note over E: Xóa headers forwarding không tin cậy và xác nhận Host
    E->>P: Gắn client IP, proto=https, host, port=443
    Note over P: Chỉ tin Edge; chuyển chain có kiểm soát
    P->>T: HTTP 8080 + forwarded metadata
    Note over T: RemoteIpValve chỉ tin P và các hop đã định nghĩa
    T-->>C: Response qua P và E
```

Ở đây, Tomcat có thể nhìn thấy `10.0.0.10` là TCP peer, nhưng request mang thông tin client/Host/scheme/port đã được edge xác lập. Cấu hình `internalProxies`/`trustedProxies` phải phù hợp toàn bộ hop, không chỉ tập IP private nói chung. Đối với môi trường container/cloud, IP của proxy có thể thay đổi sau rollout; quản lý nguồn cấu hình trust bằng inventory/network policy chứ không mở rộng regex vô điều kiện để “hết lỗi”.

Một lỗi tinh vi xảy ra khi Edge gửi `X-Forwarded-Proto: https`, rồi Internal proxy nối thêm `http` thành `https,http`. Hệ thống backend có thể không xác định request là HTTPS theo quy tắc xử lý nhiều giá trị của phiên bản Tomcat. Tốt nhất chuẩn hóa external scheme thành **một giá trị có ý nghĩa rõ ràng** thay vì tạo chuỗi mâu thuẫn.

## 12. Path và context: forwarding Host không sửa đường dẫn

Một vấn đề thường xuất hiện cùng nhóm lỗi proxy là **public path khác backend context path**.

Ví dụ:

```text
Client:  https://portal.example.test/           (public root)
Proxy:   rewrite / -> /shop/ trên backend
Tomcat:  http://127.0.0.1:8080/shop/
```

`X-Forwarded-Host`, `X-Forwarded-Proto` và `X-Forwarded-Port` không tự làm `request.getContextPath()` thay đổi từ `/shop` thành `/`. `X-Forwarded-Prefix` có thể được một số framework hiểu nhưng không phải cơ chế chuẩn mà mọi Tomcat Servlet tự áp dụng.

Các lựa chọn:

- Căn chỉnh **Context path** của WAR với public path để tránh rewrite khi có thể.
- Cấu hình proxy rewrite và response redirect/cookie Path rõ ràng, kiểm tra các URL được ứng dụng sinh ra.
- Nếu framework hỗ trợ trusted forwarded prefix, dùng cơ chế đó có chủ đích, tránh xử lý hai lần.
- Cập nhật OAuth redirect URI, static asset URLs, WebSocket endpoints và các callback theo public URL thật.

Không trộn khắc phục path prefix với khắc phục scheme/host/port mà thiếu test riêng: `getContextPath()` có thể sai ngay cả khi `getServerName()` và `isSecure()` đã đúng.

## 13. Ảnh hưởng tới TLS, authentication, cookie và redirect

### 13.1. TLS termination và trust boundary

Browser đã kết nối HTTPS tới proxy không có nghĩa Tomcat backend HTTP có mã hóa trên đường truyền. Nếu LB và Tomcat nằm ở hai máy hoặc hai vùng mạng, cần đánh giá yêu cầu mã hóa nội bộ hoặc TLS re-encryption/mTLS theo threat model. Không dùng việc đặt `isSecure=true` làm biện pháp thay cho mã hóa thật giữa hai hop.

Khi proxy termination được thiết kế có chủ đích, ứng dụng nên nhận metadata external scheme đã được xác minh để tạo URL và đặt cookie phù hợp. Cấu hình `secure` trên Connector hoặc protocolHeader của Valve phải nhất quán với topology thực tế.

### 13.2. Cookie và Session

Cookie `Secure` chỉ được browser gửi qua kết nối được coi là bảo mật theo quy tắc cookie. Nếu framework thấy `request.isSecure()` là false vì proxy forwarding sai, nó có thể tạo session/login cookie khác chính sách hoặc redirect sai.

Cần thử:

1. Browser nhận `Set-Cookie` sau login với `Secure`, `HttpOnly`, `SameSite`, Domain và Path đúng yêu cầu.
2. Browser không gửi session cookie tới một origin không được cho phép.
3. Cookie Path vẫn phù hợp nếu proxy rewrite `/` sang một Context như `/shop`.
4. Login/logout/CSRF đều hoạt động khi truy cập qua hostname public.
5. Không log cookie value hoặc session ID để chẩn đoán scheme.

Không suy ra cookie tự an toàn chỉ vì trang dùng HTTPS. Cookie flags là cấu hình riêng của container/framework, và chính sách Domain/Path cần kiểm tra thực tế ở browser.

### 13.3. Redirect và OAuth/OIDC

Một `sendRedirect`, Location header hoặc OAuth callback URI được sinh từ request sai có thể chứa `http://proxy-internal:8080` hoặc host ngoài allowlist. Với hệ thống IdP, callback URI thường phải khớp chính xác URI đã đăng ký. Đừng tắt `redirect_uri` validation hoặc host validation để chữa lỗi proxy forwarding.

Nên sử dụng canonical external URL được cấu hình rõ ràng cho những luồng bảo mật nhạy cảm như email verification, password reset và OIDC callback, kết hợp forwarded metadata tin cậy khi cần hỗ trợ nhiều domain hợp lệ.

## 14. WebSocket, HTTP/2 và kết nối dài

Một hệ thống có thể dùng HTTPS/HTTP2 ở public edge nhưng HTTP/1.1 ở backend Tomcat. Metadata `X-Forwarded-Proto: https` mô tả external scheme, **không** khẳng định backend thực sự chạy HTTP/2 hoặc TLS.

Với WebSocket, reverse proxy phải chuyển tiếp đúng handshake Upgrade/Connection khi backend sử dụng HTTP/1.1, đồng thời giữ route đến backend trong suốt kết nối. Framework sinh URL WebSocket từ request cần phân biệt `ws://`/`wss://` theo external scheme và chính sách origin. Chỉ cấu hình forwarded headers không tự bật WebSocket proxy support.

Với SSE, long polling và Servlet async, proxy timeout/connection draining cũng quan trọng. Việc triển khai rolling có thể thay đổi backend xử lý các request sau; forwarded Host/scheme/port cần nhất quán trên mọi node để tránh redirect URL khác nhau hoặc session cookie không ổn định.

## 15. Bảo mật: không tin header do client tự khai

Rủi ro lớn nhất là **trust boundary sai**:

```text
Attacker -> backend Tomcat trực tiếp (không qua proxy)
  X-Forwarded-For: 127.0.0.1
  X-Forwarded-Proto: https
  X-Forwarded-Host: attacker.example
```

Nếu ứng dụng tin các giá trị này, kẻ tấn công có thể cố vượt IP allowlist, rate limit, cơ chế ghi nhận nguồn, secure-channel checks hoặc làm poison absolute URL. Một `RemoteIpValve` được giới hạn peer tin cậy giúp giảm rủi ro, nhưng **backend access control** mới là lớp chặn kết nối trực tiếp cần thiết.

Các nguyên tắc:

- Chỉ cho phép IP/network proxy được phê duyệt kết nối backend port; giới hạn qua firewall/security group/network policy.
- Edge xóa hoặc ghi đè forwarded headers do client cung cấp theo contract đã định.
- `internalProxies`/`trustedProxies` chỉ bao gồm những peer/hop thực sự tin cậy, có quy trình cập nhật khi hạ tầng đổi.
- Host/authority phải được allowlist trước khi dùng tạo email link, redirect hay quyết định virtual-host routing.
- Không lấy địa chỉ IP từ raw `X-Forwarded-For` để cấp quyền admin; dùng identity và authorization, còn IP chỉ là một tín hiệu phụ có giới hạn.
- Nếu dùng mTLS hoặc Zero Trust, identity/role/certificate validation không bị thay thế bằng một header do proxy tự khai trừ khi có trust contract được bảo vệ.
- Không đưa forwarding headers hoặc IP user vào metric tags có cardinality vô hạn; áp dụng chính sách riêng tư, retention và ẩn dữ liệu theo yêu cầu.

### 15.1. Tình huống client giả mạo X-Forwarded-For

Kiểm thử an toàn trong staging hoặc môi trường được phép:

```bash
# Request qua public edge. Proxy được kỳ vọng không tin giá trị giả mạo.
curl -sS -D - -o /dev/null \
  -H 'X-Forwarded-For: 192.0.2.99' \
  https://app.example.test/shop/health
```

Kết quả cần kiểm tra là **server-side diagnostic an toàn** cho thấy địa chỉ được ghi nhận không bị thay bằng `192.0.2.99` chỉ vì client gửi header. Không thể kết luận chỉ từ mã `200` của health endpoint; health endpoint cũng không nên trả client IP ra Internet.

Nếu thử qua kết nối backend nội bộ được phép, Tomcat không được tự động tin các header này từ peer không thuộc danh sách proxy. Không biến bài kiểm tra thành việc mở backend port public để thử nghiệm.

## 16. Chẩn đoán: kiểm tra request thật sau proxy

### 16.1. Endpoint chẩn đoán chỉ dùng trong staging

Một Servlet tối giản giúp xem metadata **sau khi** Tomcat đã xử lý Connector/Valve:

```java
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;

@WebServlet("/internal/request-metadata")
public class RequestMetadataServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) throws IOException {
        response.setContentType("text/plain;charset=UTF-8");
        response.setHeader("Cache-Control", "no-store");
        response.getWriter().println("scheme=" + request.getScheme());
        response.getWriter().println("secure=" + request.isSecure());
        response.getWriter().println("serverName=" + request.getServerName());
        response.getWriter().println("serverPort=" + request.getServerPort());
        response.getWriter().println("remoteAddr=" + request.getRemoteAddr());
        response.getWriter().println("contextPath=" + request.getContextPath());
    }
}
```

Ví dụ dùng Jakarta Servlet (Tomcat 10+); Tomcat 9 sử dụng package `javax.servlet`. **Không expose endpoint này cho Internet trong production** vì nó tiết lộ metadata nội bộ, địa chỉ client hoặc Host. Chỉ deploy trong môi trường kiểm thử có kiểm soát, hoặc giới hạn mạng/role và gỡ bỏ sau khi chẩn đoán. Không thêm raw forwarding headers/cookies vào response.

### 16.2. Kiểm chứng với curl và hostname thật

```bash
# Dùng hostname public để TLS SNI và Host thực tế khớp.
curl -Iv https://app.example.test/shop/health

# Đọc Location và Set-Cookie headers, không lưu giá trị cookie vào ticket.
curl -sS -D - -o /dev/null \
  https://app.example.test/shop/login

# Định tuyến tới edge/test node cụ thể trong môi trường cho phép.
# 203.0.113.10 chỉ là địa chỉ minh họa.
curl --resolve app.example.test:443:203.0.113.10 \
  -Iv https://app.example.test/shop/health
```

Không dùng `curl -k`/`--insecure` làm tiêu chí đạt cho production: nếu TLS trust bị lỗi, đó có thể là sự cố certificate/chain/SNI riêng. Khi dùng `--resolve`, hostname của URL vẫn được giữ cho SNI và HTTP Host, nhưng proxy cấu hình qua environment của curl có thể thay đổi đường đi; cần xác nhận request thật tới đúng edge/node.

### 16.3. Đọc log proxy và Tomcat theo request ID

Một yêu cầu nên có request ID được sinh hoặc xác thực tại edge rồi chuyển vào các hop, để so sánh:

```text
Edge log:  requestId=abc  client=198.51.100.23  scheme=https host=app.example.test
Proxy log: requestId=abc  upstream=10.0.0.20:8080
App log:   requestId=abc  scheme=https serverName=app.example.test port=443
```

Giá trị địa chỉ chỉ minh họa. Không lưu full cookie, token hoặc raw user-submitted Host. Với access log của Tomcat, xác định đã bật cách đọc request attributes phù hợp `RemoteIpValve` trước khi coi `%a` là client address. Nên bổ sung cả backend ID, version và route để phân biệt một node có cấu hình sai với lỗi toàn cụm.

## 17. Bảng triệu chứng, nguyên nhân và cách sửa

| Triệu chứng | Nguyên nhân thường gặp | Kiểm tra / khắc phục |
|---|---|---|
| Redirect tới `http://...` dù browser vào HTTPS | Tomcat chỉ thấy backend HTTP, thiếu `scheme`/Valve `protocolHeader` | Xem `getScheme()` và `isSecure()` sau proxy, sửa trust-aware forwarding |
| URL chứa `:8080` hoặc `:80` | Sai `proxyPort`, `X-Forwarded-Port` hoặc chỉ đổi scheme | Kiểm tra `getServerPort()`, external listener và portHeader |
| URL hiển thị hostname backend | Proxy thay Host, không chuyển host gốc hoặc Valve không đọc hostHeader | Xem `Host`, `X-Forwarded-Host`, `getServerName()` và Host allowlist |
| Client IP trong log luôn là IP proxy | Chưa áp dụng RemoteIpValve/Filter hoặc access log chưa đọc attribute | Xem peer và chuỗi forwarded, cấu hình `requestAttributesEnabled` phù hợp |
| Client IP bị giả theo header do browser gửi | Edge không xóa/ghi đè header hoặc backend tiếp nhận trực tiếp | Khóa backend, chuẩn hóa edge, thu hẹp trusted proxies |
| RemoteIpValve không thay giá trị | Peer thật không khớp `internalProxies`/`trustedProxies` hoặc header name khác | Ghi nhận IP peer từ socket, so regex và header contract |
| OAuth login báo redirect URI mismatch | Scheme/Host/port/context path public sai | So callback đã đăng ký với absolute redirect thực tế |
| Cookie thiếu `Secure`, login loop | `isSecure()` sai hoặc cookie policy không phù hợp | Kiểm tra Servlet metadata, proxy trust và `Set-Cookie` |
| Có Host header injection trong reset link | Dùng Host/Forwarded Host từ client không allowlist | Canonical URL hoặc Host allowlist tại edge và app |
| Framework và Tomcat tạo hai URL khác nhau | Cả Valve và framework Filter cùng xử lý headers | Chọn một tầng sở hữu, bỏ xử lý kép, test Servlet API và framework |
| Public `/` nhưng redirect sang `/shop/` | Rewrite path chưa phối hợp Context/public prefix | Kiểm tra contextPath, proxy rewrite, cookie Path, framework prefix |
| WebSocket qua proxy lỗi | Chưa forward Upgrade/Connection, timeout hoặc scheme public sai | Kiểm tra proxy WebSocket config, `wss://`, backend route |
| Chỉ một node sau LB lỗi | Khác Connector/Valve/proxy trust config giữa nodes | Đối chiếu config revision, backend ID, tests từng node |

### 17.1. Thứ tự điều tra khuyến nghị

1. Xác định request đi qua những hop nào: CDN, LB, Nginx/HAProxy, Tomcat.
2. Xem client URL public đúng scheme/hostname/port/context path.
3. Xác định TCP peer mà Tomcat thật sự thấy và proxy nào được phép viết header.
4. Kiểm tra header **sau khi edge chuẩn hóa**, không tin header client đã gửi.
5. Đọc Servlet API thực tế: scheme, secure, serverName, serverPort, remoteAddr, contextPath.
6. Đối chiếu Connector static attrs và RemoteIpValve/Filter/framework handling để tránh xử lý kép.
7. Kiểm tra Location header, cookie, auth callback và access log.
8. Kiểm thử trên từng backend/Host và các đường HTTP/HTTPS khác nhau.
9. Sửa ở đúng tầng, rollout có kiểm soát, rồi xác nhận không còn client IP spoofing hoặc URL leakage.

## 18. Ví dụ triển khai từng bước: Nginx → Tomcat

Giả sử tổ chức chuyển ứng dụng `/shop` từ Tomcat public 8080 sang Nginx HTTPS 443 với backend Tomcat 8080. Kế hoạch triển khai:

1. **Inventory:** ghi lại hostname `app.example.test`, context `/shop`, listener ngoài, port Tomcat và danh sách node/IP proxy. Xác nhận không có backend public 8080 chưa được bảo vệ.
2. **Chọn mô hình:** nếu chỉ một host/proxy có thể dùng Connector static attrs; nếu nhiều host hoặc cần client IP, chọn trusted header handling qua `RemoteIpValve` và giữ chính sách thống nhất.
3. **Bảo vệ edge:** Nginx chấp nhận hostname được phê duyệt, kết thúc TLS, ghi đè forwarded headers từ client và gắn metadata gốc phù hợp.
4. **Bảo vệ backend:** Tomcat chỉ nhận kết nối từ Nginx; cấu hình proxy address trust trong `RemoteIpValve` trùng IP peer thật (ví dụ loopback).
5. **Smoke test:** xác minh `scheme=https`, `secure=true`, `serverName=app.example.test`, `serverPort=443`, `remoteAddr` hợp lý, `contextPath=/shop`.
6. **Kiểm tra bảo mật:** thử request mang header spoof trong staging, unknown Host, HTTP redirect, cookie `Secure` và login/CSRF.
7. **Kiểm tra nghiệp vụ:** các link tuyệt đối, upload, email verification, OAuth callback, API, WebSocket và static assets đều hoạt động.
8. **Canary/rolling:** chuyển một phần traffic, giám sát 3xx loop/4xx/5xx và client IP extraction; chỉ mở rộng khi pass.
9. **Lưu hồ sơ:** ghi config revision, nguồn proxy trusted, kết quả kiểm chứng và rollback plan.

### 18.1. Khi có một lỗi sau deploy

Ví dụ browser báo `ERR_TOO_MANY_REDIRECTS` khi truy cập `/shop/login`. Thay vì tắt redirect HTTPS:

- Kiểm tra proxy đã nhận HTTPS thật và có gửi `X-Forwarded-Proto: https` hay không.
- Kiểm tra Tomcat có tin TCP peer proxy đó và áp dụng `RemoteIpValve` không.
- Xem `request.isSecure()` bên trong ứng dụng; nếu false, xác định có tầng framework nào cũng xử lý forwarding hay không.
- Xem Location header của từng response để biết tầng nào phát lệnh redirect.
- Kiểm tra cookie Path/Domain, security constraints và cách URL được dựng.

Sau khi sửa, kiểm tra lại cả đường HTTPS hợp lệ và đường HTTP cần được nâng cấp; không chỉ test endpoint `/health` trả `200`.

## 19. Checklist production

### Thiết kế và trust boundary

- [ ] Đã vẽ đầy đủ chuỗi client → CDN/LB/proxy → Tomcat, bao gồm TLS termination từng hop.
- [ ] Đã xác định public Host, scheme, port, context path và địa chỉ client cần ghi nhận.
- [ ] Backend Tomcat không có đường vào public không được bảo vệ.
- [ ] Chỉ proxy được tin cậy mới được phép tạo header được Tomcat sử dụng.
- [ ] Edge loại bỏ/ghi đè forwarded headers client tự khai và xác minh Host allowlist.
- [ ] Regex internal/trusted proxies khớp chính xác môi trường thực, không tin toàn bộ Internet.

### Cấu hình

- [ ] Chọn Connector static attrs **hoặc** RemoteIpValve/Filter/framework handling có chủ đích; không xử lý kép mâu thuẫn.
- [ ] `getScheme()`, `isSecure()`, `getServerName()`, `getServerPort()` phản ánh external URL hợp lệ.
- [ ] `getRemoteAddr()` được diễn giải theo trust chain; không lấy raw XFF trái nhất làm identity.
- [ ] Context path, proxy rewrite, cookie Path và external prefix được kiểm tra riêng.
- [ ] Access log sử dụng metadata đã được xử lý đúng nhưng không lộ token/cookie.

### Kiểm chứng sau deploy

- [ ] Browser truy cập HTTPS đúng certificate, không có redirect loop/port nội bộ.
- [ ] `Location`, absolute URL, email link và OIDC callback đúng canonical host/scheme/port.
- [ ] Session cookie, CSRF và các chính sách auth hoạt động qua proxy.
- [ ] Header spoof/unknown Host bị xử lý an toàn trong thử nghiệm có kiểm soát.
- [ ] HTTP/2/WebSocket/long polling và các backend node được kiểm tra nếu hệ thống có dùng.
- [ ] Có log/metric theo backend/version để phát hiện một node cấu hình lệch.
- [ ] Có kế hoạch rollback config proxy/Valve nếu release gate thất bại.

## Kết luận

Khi Tomcat nằm sau reverse proxy hoặc load balancer, HTTP request mà Servlet nhìn thấy cần được biểu diễn đúng theo **external Host, scheme, port và client IP** — nhưng chỉ sau khi có một chuỗi proxy tin cậy. `proxyName`/`proxyPort`/`scheme`/`secure` phù hợp với frontend cố định; `RemoteIpValve` hoặc `RemoteIpFilter` giúp diễn giải forwarded metadata theo từng request khi được cấu hình và giới hạn đúng. `Host`, `X-Forwarded-*` và `Forwarded` không tự đáng tin chỉ vì mang tên “proxy”: cần xác minh peer, chuẩn hóa header ở edge và chặn truy cập trực tiếp backend. Cách xác nhận cuối cùng là kiểm tra Servlet API, URL/redirect, cookie/login, access log và thử spoofing có kiểm soát trên **đúng topology production**, không chỉ nhìn một HTTP status thành công.
