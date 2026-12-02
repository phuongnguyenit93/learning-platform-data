# Đường dẫn ứng dụng, rewrite và xử lý context path

Khi một ứng dụng Java chạy dưới dạng WAR trên Apache Tomcat, đường dẫn mà người dùng nhìn thấy trong trình duyệt có thể khác với đường dẫn Tomcat nhận được. Ví dụ browser truy cập `https://shop.example.test/store/cart`, reverse proxy chuyển request vào `http://tomcat.internal:8080/shop/cart`, còn WAR nằm ở Context `/shop`. Nếu không thống nhất cách xử lý, trang chính có thể tải thành công nhưng redirect, cookie, CSS, JavaScript, OAuth callback và WebSocket lại hỏng.

Vấn đề không chỉ ở một dòng cấu hình `proxy_pass`. Reverse proxy có thể đổi Host, kết thúc TLS, rewrite path hoặc chuyển traffic đến một Tomcat node khác. Framework xây URL dựa trên Servlet API, trong khi trình duyệt chỉ biết public URL. Nếu public prefix không khớp Context path nội bộ, cần xử lý **cả chiều request lẫn chiều response**.

Bài học thuộc chương **Proxy và cân bằng tải** của module vận hành Apache Tomcat. Mục tiêu là hiểu rõ các lớp đường dẫn, so sánh cách rewrite của Nginx/Apache HTTP Server, xử lý scheme/host/port bằng proxy-aware configuration, bảo vệ session/cookie, kiểm thử prefix migration và xây runbook trước production.

> **Nguyên tắc:** Ưu tiên public path prefix **trùng với Context path** của Tomcat. Nếu buộc phải khác nhau, phải cấu hình application/framework nhận biết external base URL và kiểm thử redirect, cookie Path, link, asset, callback và WebSocket. `X-Forwarded-Prefix` tự nó không đổi giá trị `request.getContextPath()` của Tomcat.

## 1. Các loại đường dẫn trong một request

Ví dụ topology:

~~~text
Browser
  https://shop.example.test/shop/products/12?currency=VND
       |
       v
Nginx TLS endpoint :443
       |
       v
Tomcat HTTP Connector :8080
  http://127.0.0.1:8080/shop/products/12?currency=VND
       |
       v
shop.war -> Context path /shop
       |
       v
Servlet mapped /products/*
~~~

| Thuật ngữ | Ví dụ | Ý nghĩa |
|---|---|---|
| Public origin | `https://shop.example.test` | Scheme, host và port trình duyệt kết nối |
| Public prefix | `/shop` | Tiền tố URL phía browser |
| Backend origin | `http://127.0.0.1:8080` | Địa chỉ proxy dùng để kết nối Tomcat |
| Tomcat Context path | `/shop` | Đường dẫn ứng dụng bên trong Host |
| Servlet mapping | `/products/*` | Pattern chọn Servlet |
| Servlet path | `/products` | Phần route khớp Servlet |
| Path info | `/12` | Phần sau Servlet path khi mapping dạng prefix |
| Query string | `currency=VND` | Tham số request, không thuộc Context path |
| Root Context | `/` trên browser | Context path trong Servlet API là chuỗi rỗng |

Public origin và Context path là hai khái niệm độc lập. Đổi `http` thành `https` khác với đổi `/shop` thành `/store`. Mỗi thay đổi cần xử lý tại tầng thích hợp.

### 1.1. Vì sao sự khác biệt này quan trọng?

Với `shop.war`, ứng dụng thường xây link bằng `request.getContextPath() + "/cart"` để nhận `/shop/cart`. Nếu proxy công khai `/store` mà Tomcat vẫn có Context `/shop`, link ứng dụng tự tạo có thể trỏ về `/shop/cart` — không còn đúng với public route.

Đây là nguyên nhân của lỗi “GET trang đầu thành công, click link hoặc login thì 404” rất điển hình.

## 2. Tomcat gắn Context path với WAR như thế nào?

Trong cách deploy tiêu chuẩn ở một Host:

| Tên artifact/descriptor | Context path thông thường |
|---|---|
| `shop.war` | `/shop` |
| `ROOT.war` | Root application `/` |
| `reports.war` | `/reports` |
| `shop##002.war` | `/shop`, version `002` dùng cho parallel deployment |
| `shop.xml` trong cấu hình Context của Host | `/shop` |

Tên file/folder theo quy tắc Tomcat và Context descriptor quyết định đường dẫn trong cách deploy tự động. Không nên đổi `path` trong `META-INF/context.xml` rồi kỳ vọng nó ghi đè được mọi kiểu deploy.

Ví dụ descriptor bên ngoài:

~~~text
$CATALINA_BASE/conf/Catalina/localhost/shop.xml
~~~

Nội dung minh họa:

~~~xml
<Context docBase="/opt/releases/shop-2.4.0.war" />
~~~

Cấu hình chỉ là fragment. Cần kiểm tra `appBase`, `autoDeploy`, `deployOnStartup` và tránh một WAR bị deploy hai lần vì vừa nằm trong appBase vừa được tham chiếu bởi descriptor khác.

### 2.1. ROOT.war có Context path rỗng

Nếu ứng dụng là `ROOT.war` thì trình duyệt truy cập `/`, nhưng:

~~~java
String path = request.getContextPath();
// ROOT.war: ""
// shop.war: "/shop"
~~~

Vì thế, code:

~~~java
String loginUrl = request.getContextPath() + "/login";
~~~

hoạt động ở cả root lẫn `/shop`. Không dùng `"/" + getContextPath()` mà không kiểm soát vì dễ tạo double slash.

### 2.2. Parallel deployment không đổi path bên ngoài

`shop##002.war` là version deployment, không có nghĩa browser phải mở `/shop##002`. Proxy vẫn route `/shop/...`. Nếu rollout nhiều version cùng Context, kiểm tra chiến lược session, affinity và cleanup theo Tomcat, không sửa URL để mang version.

## 3. Servlet API nhìn thấy đường dẫn nào?

Với request:

~~~http
GET /shop/products/detail/12?currency=VND HTTP/1.1
Host: shop.example.test
~~~

và Servlet mapped `/products/*`:

~~~java
String uri = request.getRequestURI();       // "/shop/products/detail/12"
String ctx = request.getContextPath();      // "/shop"
String servlet = request.getServletPath();  // "/products"
String info = request.getPathInfo();        // "/detail/12"
String query = request.getQueryString();    // "currency=VND"
~~~

`getServletPath()` và `getPathInfo()` thay đổi theo mapping; `getPathInfo()` có thể `null`.

Những điểm dễ sai:

- `getRequestURI()` là path của request theo Servlet API, không phải URL đầy đủ có scheme và host.
- `getRequestURL()` tái tạo một URL theo thông tin Tomcat nhận được; nếu chưa xử lý proxy, nó có thể chứa `http`/`8080`.
- `getContextPath()` là Context path nội bộ; không tự đọc `X-Forwarded-Prefix`.
- `getServerName()`/`getServerPort()` và `getScheme()` cần cấu hình đúng khi TLS nằm ở proxy.
- `getPathInfo()` không tự chứng minh dữ liệu an toàn để mở file hoặc đã được phân quyền.

### 3.1. Tạo link và redirect theo Context

Một Servlet có thể làm:

~~~java
String destination = request.getContextPath() + "/login";
response.sendRedirect(destination);
~~~

Cách này phù hợp khi public path trùng Context path. Không hardcode:

~~~java
// SAI nếu app triển khai dưới /shop:
response.sendRedirect("/login");

// SAI nếu vô tình lộ internal origin:
response.sendRedirect("http://tomcat.internal:8080/shop/login");
~~~

Nếu public prefix khác Context, hãy xác định public base URL/framework prefix được tin cậy thay vì chỉ thay string trong một Servlet.

### 3.2. JSP và template

Mã HTML hardcode root có thể làm ứng dụng hỏng sau khi đưa dưới Context:

~~~html
<a href="/cart">Giỏ hàng</a>
<script src="/assets/app.js"></script>
~~~

Nếu dùng JSP expression và public prefix khớp Context, ví dụ:

~~~jsp
<a href="${pageContext.request.contextPath}/cart">Giỏ hàng</a>
<script src="${pageContext.request.contextPath}/assets/app.js"></script>
~~~

Khi xử lý dữ liệu không tin cậy trong HTML cần escaping phù hợp. Với template engine/framework, ưu tiên URL helper dành cho context path thay vì ghép HTML thủ công.

## 4. Phân biệt giữ nguyên path và đổi prefix

Hai mô hình:

~~~mermaid
flowchart LR
    A["Browser /shop/cart"] --> B["Proxy giữ /shop/cart"]
    B --> C["Tomcat Context /shop"]
    D["Browser /store/cart"] --> E["Proxy đổi thành /shop/cart"]
    E --> C
    C --> F["Servlet getContextPath() = /shop"]
    F --> G["Link/redirect có thể sai nếu public là /store"]
~~~

**Giữ nguyên prefix**: dễ làm đúng với Servlet, cookie, SPA và OAuth.

**Đổi prefix**: yêu cầu xử lý request routing và response URL. Proxy chuyển đúng request không đồng nghĩa application biết được public base URL.

## 5. Nginx proxy_pass: dấu slash cuối rất quan trọng

Nginx có quy tắc khác nhau khi `proxy_pass` có hoặc không có phần URI.

### 5.1. Không có URI sau upstream

~~~nginx
location /shop/ {
    proxy_pass http://127.0.0.1:8080;
}
~~~

Với prefix location bình thường, request `/shop/cart` tiếp tục thành `/shop/cart` ở upstream.

### 5.2. Có URI sau upstream

~~~nginx
location /store/ {
    proxy_pass http://127.0.0.1:8080/shop/;
}
~~~

Với prefix location bình thường, phần path khớp `/store/` được thay bằng `/shop/`.

~~~text
Browser: /store/products/12
Tomcat:  /shop/products/12
~~~

### 5.3. Một dấu slash có thể làm mất Context

~~~nginx
# Không có URI, giữ /shop/...
location /shop/ {
    proxy_pass http://127.0.0.1:8080;
}

# Có URI "/" nên thay /shop/ thành /.
location /shop/ {
    proxy_pass http://127.0.0.1:8080/;
}
~~~

Cấu hình thứ hai có thể chuyển `/shop/cart` thành `/cart`. Nếu WAR là `shop.war` ở `/shop`, Tomcat không nhận đúng Context. Cấu hình thứ hai chỉ có thể phù hợp khi backend chạy ROOT hoặc có routing khác được thiết kế rõ.

### 5.4. Bảng so sánh

Giả sử browser yêu cầu `/store/a?id=1`:

| Nginx location | proxy_pass | Upstream URI thông thường |
|---|---|---|
| `/store/` | `http://tomcat:8080` | `/store/a?id=1` |
| `/store/` | `http://tomcat:8080/` | `/a?id=1` |
| `/store/` | `http://tomcat:8080/shop/` | `/shop/a?id=1` |
| `/store/` | `http://tomcat:8080/store/` | `/store/a?id=1` |

Các ví dụ dành cho prefix location thông thường, chưa tính rewrite, regex/named location hoặc internal redirect. Hãy kiểm tra URI thật được gửi đến Tomcat.

## 6. Nginx mẫu: public /shop khớp backend /shop

Ví dụ `shop.war` ở `/shop`, public origin là `https://shop.example.test`, Nginx và Tomcat cùng host:

~~~nginx
server {
    listen 443 ssl;
    server_name shop.example.test;

    ssl_certificate     /etc/nginx/tls/shop.crt;
    ssl_certificate_key /etc/nginx/tls/shop.key;

    location = /shop {
        return 308 /shop/;
    }

    location /shop/ {
        proxy_pass http://127.0.0.1:8080;

        proxy_http_version 1.1;
        proxy_set_header Host shop.example.test;
        proxy_set_header X-Forwarded-Host shop.example.test;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Port 443;

        # Nginx là edge trực tiếp; không tin client-supplied XFF.
        proxy_set_header X-Forwarded-For $remote_addr;
    }
}
~~~

Đây là fragment cần ghép với TLS, timeout, logging và firewall thực tế.

Điểm cần hiểu:

- `proxy_pass` không có URI nên giữ `/shop/...`.
- `Host` cố định trong ví dụ một vhost; nếu có nhiều domain hợp lệ thì áp dụng allowlist thích hợp.
- Proxy ghi đè forwarded metadata từ phía client không tin cậy.
- `X-Forwarded-For $remote_addr` phù hợp với một edge trực tiếp; proxy chain nhiều tầng phải có cơ chế tin cậy riêng.
- `/shop` được canonicalize thành `/shop/`; kiểm thử 308 với POST/PUT nếu client có thể gửi tới đường dẫn đó.
- Connector 8080 phải được giới hạn vào loopback/private network, không public Internet.

### 6.1. Ma trận route tối thiểu

~~~text
Public /shop/             -> Tomcat /shop/
Public /shop/login        -> Tomcat /shop/login
Public /shop/cart         -> Tomcat /shop/cart
Public /shop/assets/app.js -> Tomcat /shop/assets/app.js
Public /shop/api/orders   -> Tomcat /shop/api/orders
Public /other-app/        -> Không nên được route nếu không có phép
~~~

Không dựa vào một `GET /shop/` trả 200 để kết luận toàn bộ ứng dụng hoạt động.

## 7. Nginx mẫu: public /store nhưng Tomcat vẫn /shop

Nếu bắt buộc đổi prefix:

~~~nginx
location = /store {
    return 308 /store/;
}

location /store/ {
    proxy_pass http://127.0.0.1:8080/shop/;

    proxy_set_header Host shop.example.test;
    proxy_set_header X-Forwarded-Host shop.example.test;
    proxy_set_header X-Forwarded-Proto https;
}
~~~

Chiều request đi đúng, nhưng Servlet vẫn thấy:

~~~text
request.getContextPath() => /shop
~~~

Một ứng dụng dùng context path để tạo link có thể trả `/shop/checkout` và browser không đi được vào `/store/checkout`.

### 7.1. Những thành phần response phải sửa cùng

| Thành phần | Rủi ro khi public /store, backend /shop |
|---|---|
| `Location` | Redirect về `/shop/login` hoặc host nội bộ |
| `Set-Cookie Path` | Browser không gửi cookie Path `/shop` trên request `/store` |
| HTML `href/src/action` | Link, form và assets sai prefix |
| SPA API URL | JavaScript gọi `/shop/api/...` |
| OAuth/OIDC redirect URI | IdP thấy callback URI không khớp |
| WebSocket URL | Browser gọi `/shop/ws` thay vì `/store/ws` |
| Cache/CDN | Response cũ chứa URL không còn hợp lệ |
| Cookie scope | Các app cùng origin có thể va chạm cookie sau rewrite |

### 7.2. proxy_redirect, proxy_cookie_path là biện pháp từng phần

~~~nginx
location /store/ {
    proxy_pass http://127.0.0.1:8080/shop/;

    # Ví dụ backend trả Location tuyệt đối từ internal origin.
    proxy_redirect http://127.0.0.1:8080/shop/ /store/;

    # Đổi cookie Path; không đổi URL trong HTML/JSON.
    proxy_cookie_path /shop /store;
}
~~~

Hạn chế:

- `proxy_redirect` chỉ xử lý một số response header redirect, không rewrite HTML/JavaScript.
- Rule trên chỉ khớp một dạng `Location`. Nếu backend đã sinh `https://shop.example.test/shop/login`, phải phân tích lại response.
- `proxy_cookie_path` chỉ sửa `Set-Cookie Path`, không sửa link hay tên cookie.
- Redirect tương đối `Location: /shop/login` có thể cần xử lý riêng.
- Regex thay thế body rộng dễ làm hỏng JS, chữ ký, cache hoặc dữ liệu nghiệp vụ.

**Nếu có quyền lựa chọn, triển khai ứng dụng dưới Context `/store` sẽ đơn giản và bền vững hơn**.

## 8. Apache httpd: ProxyPass và ProxyPassReverse

Apache HTTP Server dùng `mod_proxy`/`mod_proxy_http` để reverse proxy. Ví dụ public và backend cùng prefix:

~~~apache
<VirtualHost *:443>
    ServerName shop.example.test

    SSLEngine on
    SSLCertificateFile    /etc/httpd/tls/shop.crt
    SSLCertificateKeyFile /etc/httpd/tls/shop.key

    ProxyPreserveHost On

    ProxyPass        "/shop/" "http://127.0.0.1:8080/shop/"
    ProxyPassReverse "/shop/" "http://127.0.0.1:8080/shop/"

    RequestHeader set X-Forwarded-Proto "https"
    RequestHeader set X-Forwarded-Port "443"
</VirtualHost>
~~~

Cần bật module đúng, cấu hình default vhost, TLS và kiểm soát Host header từ client.

### 8.1. Hai directive làm những việc khác nhau

- `ProxyPass` định nghĩa request mapping.
- `ProxyPassReverse` sửa một số redirect response headers như `Location`, `Content-Location` hoặc `URI` để không dẫn browser về upstream.
- `ProxyPassReverse` không sửa URL trong HTML body, CSS, JSON hoặc JS.
- `ProxyPassReverseCookiePath` và `ProxyPassReverseCookieDomain` dùng khi cần sửa cookie path/domain.

Ví dụ public `/store` vào backend `/shop`:

~~~apache
ProxyPass        "/store/" "http://127.0.0.1:8080/shop/"
ProxyPassReverse "/store/" "http://127.0.0.1:8080/shop/"
ProxyPassReverseCookiePath "/shop" "/store"
~~~

Đừng kết luận mọi thứ đã an toàn chỉ vì có `ProxyPassReverse`. Cần kiểm tra HTML, SPA, SSO, session và redirect thực tế.

### 8.2. ProxyPreserveHost có điều kiện an toàn

`ProxyPreserveHost On` chuyển Host của client đến Tomcat. Hữu ích khi application cần public host, nhưng nếu proxy chấp nhận mọi Host tùy ý, ứng dụng có thể tạo password reset link hoặc redirect tới domain của attacker. Dùng vhost/Host allowlist ở edge.

## 9. TLS termination ảnh hưởng scheme, host và port

Cấu trúc phổ biến:

~~~text
Browser --HTTPS:443--> Reverse proxy --HTTP:8080--> Tomcat
~~~

Nếu Tomcat chưa được proxy-aware, ứng dụng có thể thấy:

~~~text
getScheme()      = http
isSecure()       = false
getServerName()  = tomcat.internal
getServerPort()  = 8080
~~~

Hệ quả:

- Redirect tới `http://tomcat.internal:8080`.
- Tạo OAuth callback URI sai.
- Cookie `Secure` không được cấp đúng trong một số framework/config.
- Tạo absolute link với host nội bộ.
- WebSocket dùng `ws://` thay vì `wss://`.

`proxy_pass` không tự sửa tất cả giá trị Servlet API. Cần cấu hình proxy-aware tại Tomcat hoặc framework.

## 10. RemoteIpValve và các header chuyển tiếp

Tomcat 10.1 có `org.apache.catalina.valves.RemoteIpValve` để diễn giải metadata do reverse proxy tin cậy đặt.

Fragment minh họa:

~~~xml
<Host name="localhost" appBase="webapps">
    <Valve className="org.apache.catalina.valves.RemoteIpValve"
           remoteIpHeader="x-forwarded-for"
           protocolHeader="x-forwarded-proto"
           protocolHeaderHttpsValue="https"
           httpsServerPort="443"
           portHeader="x-forwarded-port" />
</Host>
~~~

Đây không phải `server.xml` hoàn chỉnh. Tùy hạ tầng, Valve có thể được đặt ở Engine/Host/Context với phạm vi phù hợp.

### 10.1. Chỉ tin proxy đã được xác minh

Bên ngoài Internet có thể tự gửi:

~~~http
X-Forwarded-For: 127.0.0.1
X-Forwarded-Proto: https
X-Forwarded-Host: admin.example.test
~~~

Vì thế:

1. Chặn client trực tiếp đến Connector nội bộ.
2. Edge ghi đè forwarded headers do client gửi, không chuyển nguyên xi.
3. Cấu hình `internalProxies`/`trustedProxies` dựa vào IP/subnet và topology thật.
4. Không bật `internalProxies=".*"` để tin mọi nguồn.
5. Test chuỗi nhiều proxy, IPv4/IPv6 và tình huống spoofed header.
6. Không dùng forwarded client IP chưa xác thực làm căn cứ duy nhất cho admin authorization.

### 10.2. X-Forwarded-Prefix không đổi Tomcat Context path

`RemoteIpValve` không tự biến `request.getContextPath()` từ `/shop` thành `/store` dựa trên `X-Forwarded-Prefix`. Một số framework hỗ trợ external-prefix awareness, nhưng cách dùng là framework-specific và cần kiểm thử.

Nếu proxy đổi prefix:

~~~text
X-Forwarded-Prefix: /store
Tomcat Context:     /shop
~~~

thì việc một header tồn tại không đảm bảo mọi JSP/Servlet/framework sẽ tạo link `/store`.

### 10.3. hostHeader và portHeader

RemoteIpValve có thể được cấu hình đọc forwarded host/port theo contract. Nếu dùng `hostHeader="x-forwarded-host"`, proxy phải giới hạn giá trị host. Không tạo URL nhạy cảm từ Host chưa được allowlist.

## 11. Connector proxyName, proxyPort, scheme và secure

Khi ứng dụng chỉ có **một public origin cố định**, có thể đặt các thuộc tính proxy trong HTTP Connector:

~~~xml
<Connector address="127.0.0.1"
           port="8080"
           protocol="HTTP/1.1"
           proxyName="shop.example.test"
           proxyPort="443"
           scheme="https"
           secure="true" />
~~~

| Thuộc tính | Chức năng |
|---|---|
| `address` | Interface mà Connector bind |
| `proxyName` | Public host được trình bày cho request |
| `proxyPort` | Public port |
| `scheme` | Scheme cho Servlet API |
| `secure` | Trạng thái secure cho Servlet API |

Nếu Tomcat chạy khác máy Nginx, `address="127.0.0.1"` không dùng được; cần bind private IP và firewall. Với nhiều public origin/scheme chung Connector, cấu hình tĩnh có thể sai; phải thiết kế forwarded metadata dựa trên trust boundaries.

Không đặt `secure=true` để “mã hóa” một đường truyền HTTP public đang không có TLS. Thuộc tính chỉ thay đổi biểu diễn request; an toàn đường truyền do TLS và hạ tầng đảm nhiệm.

## 12. Redirect và Location trong hệ thống nhiều tầng

Redirect có thể được tạo bởi:

- Nginx hoặc Apache HTTP Server.
- Tomcat Mapper khi thêm slash cuối.
- Servlet `sendRedirect()`.
- Security framework chuyển sang login.
- OIDC/OAuth2 client.
- Router/frontend khi canonicalize URL.

### 12.1. Quan sát từng bước redirect

~~~bash
# Chỉ xem response headers.
curl --head --silent --show-error \
  https://shop.example.test/shop/

# Xem chuỗi redirect.
curl --location --verbose \
  https://shop.example.test/shop/
~~~

Những giá trị `Location` cần phân biệt:

~~~text
Location: /shop/login
Location: https://shop.example.test/shop/login

# Dấu hiệu cấu hình sai:
Location: http://tomcat.internal:8080/shop/login
Location: /shop/login  (sai nếu public chỉ cho phép /store)
~~~

Nếu proxy redirect `/shop` → `/shop/` còn app redirect ngược lại, có thể gây vòng lặp.

### 12.2. Chọn public base URL cho link nhạy cảm

Password reset link, SSO callback và email confirmation nên dùng một canonical public origin/path đã được cấu hình hoặc validated allowlist. Không tự tin `request.getServerName()` nếu proxy cho phép client đặt Host bất kỳ.

## 13. Session cookie và Path khi rewrite prefix

Cookie `JSESSIONID` có thuộc tính `Path` để browser quyết định đường dẫn nào được gửi kèm cookie.

~~~http
Set-Cookie: JSESSIONID=REDACTED; Path=/shop; Secure; HttpOnly
~~~

Nếu public là `/store`, cookie `Path=/shop` sẽ **không** được gửi trên request `/store/cart`. Triệu chứng là login lại liên tục, mất session hoặc cookie mới xuất hiện ở từng request.

### 13.1. Chọn cách sửa đúng

- Tốt nhất: Context path khớp public path, cookie Path tự nhiên hợp lệ.
- Nếu prefix khác: cấu hình app cookie path theo public path hoặc rewrite `Set-Cookie Path` ở proxy theo policy.
- Kiểm tra `Domain`, `Secure`, `HttpOnly` và `SameSite`.
- Tránh nới mọi cookie Path thành `/` nếu không cần, vì cookie có thể sang các Context khác.
- Nếu nhiều ứng dụng cùng origin dùng tên `JSESSIONID`, kiểm tra xung đột cookie Path/name.

**Không bật URL session rewriting `;jsessionid=...` để bù cho cookie Path sai**. Điều đó đưa session ID vào URL, tăng rủi ro lộ qua log, history, Referer và bookmark.

### 13.2. Sticky session khác path rewriting

Load balancer có thể dùng sticky session để gửi client trở lại một Tomcat node. Nó không sửa cookie Path hoặc URL. `jvmRoute` và route suffix của session ID dùng cho affinity trong một số cấu hình, không phải prefix URL public.

## 14. Tài nguyên tĩnh và SPA base path

Một trang index có thể hoạt động nhưng phần còn lại 404:

~~~text
GET /store/             -> 200
GET /shop/assets.js     -> 404
GET /assets/site.css    -> 404
GET /shop/api/orders    -> 404
GET /shop/ws            -> 404
~~~

### 14.1. Relative URL và dấu slash cuối

Trong HTML:

~~~html
<script src="assets/app.js"></script>
~~~

Browser có thể resolve khác nhau:

- Trang `/shop/` → `/shop/assets/app.js`.
- Trang `/shop` → `/assets/app.js`, vì `shop` trông như tên tài nguyên cuối.

Hãy có canonical policy rõ ràng cho `/shop` và `/shop/`. Kiểm tra các mã redirect 301/302/307/308, đặc biệt POST/PUT và cache.

### 14.2. SPA có nhiều base path

React/Vue/Angular và build tool có thể có router basename, asset public path, API base URL và service-worker scope riêng. Đổi proxy prefix mà không đổi cấu hình này có thể hỏng lazy-load chunk, deep link hoặc trang login.

Với SPA deep link `/shop/orders/12`, reload browser sẽ gửi request HTTP đến backend. Nếu server không có fallback được cấu hình, route client-side có thể 404. Fallback phải có kiểm soát, tránh nuốt API và static resource, không bỏ qua authorization.

## 15. OAuth/OIDC, SSO và URL callback

OAuth/OIDC/SAML thường đăng ký callback URL chính xác tại identity provider. Ví dụ:

~~~text
Đã đăng ký:
https://shop.example.test/shop/login/oauth2/code/idp

Bị application sinh sai:
http://tomcat.internal:8080/shop/login/oauth2/code/idp

Hoặc sau đổi prefix public:
https://shop.example.test/shop/login/oauth2/code/idp
(thực tế public phải là /store/...)
~~~

Các chỗ cần rà soát:

- Login redirect URI.
- Logout/post-logout URL.
- Callback cho OAuth/OIDC/SAML.
- Password reset và email link.
- Cookie `SameSite` liên quan cross-site auth.
- CSRF state/session cookie.
- Webhook callback URL.
- Application base URI của framework.

Không dùng `X-Forwarded-Host` hoặc `X-Forwarded-Prefix` chưa xác thực để xây link nhạy cảm.

## 16. Cân bằng tải nhiều Tomcat node

Một load balancer có thể phân phối:

~~~mermaid
flowchart LR
    C["Browser /shop/*"] --> L["Load balancer"]
    L --> A["Tomcat A: /shop"]
    L --> B["Tomcat B: /shop"]
    A --> S["Session store/replication nếu cần"]
    B --> S
~~~

Tất cả node phải nhất quán về:

- Context path.
- WAR version/feature compatibility.
- Health endpoint và readiness semantics.
- Cookie/session settings.
- Proxy-aware scheme/host/port.
- Session affinity hoặc session replication/shared store.
- Redirect, static asset và API base.

Nếu node A có `/shop` còn B có `/store`, lỗi 404 có thể xuất hiện từng lúc theo thuật toán cân bằng tải.

### 16.1. Drain khi deploy

1. Đưa một node khỏi load balancer.
2. Cho request đang chạy hoàn tất trong thời hạn được đặt.
3. Deploy WAR đúng Context, đợi startup và kiểm tra readiness.
4. Kiểm tra redirect, login/cookie, assets và callback.
5. Đưa node trở lại pool khi PASS.
6. Lặp với các node khác; theo dõi session behavior và latency.

Một 200 từ Tomcat Connector không đủ để chứng minh ứng dụng đã sẵn sàng.

## 17. WebSocket đi qua proxy và prefix

Tomcat có thể phục vụ WebSocket endpoint như `/shop/ws`. Khi browser dùng HTTPS, kết nối WebSocket từ frontend thường dùng `wss://`.

Nginx hỗ trợ nâng cấp HTTP/1.1 bằng headers thích hợp:

~~~nginx
# Khối map thuộc scope http, không nằm trong location.
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

server {
    listen 443 ssl;
    server_name shop.example.test;
    ssl_certificate     /etc/nginx/tls/shop.crt;
    ssl_certificate_key /etc/nginx/tls/shop.key;

    location /shop/ {
        proxy_pass http://127.0.0.1:8080;
        proxy_http_version 1.1;
        proxy_set_header Host shop.example.test;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;
        proxy_read_timeout 3600s;
    }
}
~~~

Chọn timeout theo heartbeat/lifecycle thực tế, không bật tùy tiện. Nếu public URL đổi `/store/ws` nhưng backend là `/shop/ws`, proxy và frontend phải đồng bộ cả path lẫn scheme. Không kỳ vọng redirect HTTP tự sửa WebSocket handshake một cách ổn định.

## 18. Tomcat RewriteValve khác reverse proxy rewrite

Tomcat có `org.apache.catalina.valves.rewrite.RewriteValve` để thực hiện rewrite/redirect ở cấp container. Đừng nhầm nó với:

- `ProxyPass` hoặc Nginx `proxy_pass`: rewrite ở reverse proxy.
- Framework router: mapping trong ứng dụng.
- Servlet URL encoding: có thể gắn session ID vào URL khi tracking mode cho phép.

Nếu proxy đã đổi `/store` → `/shop`, thêm RewriteValve đổi `/shop` → `/store` có thể tạo loop hoặc khiến Tomcat map nhầm Context.

Trước khi dùng RewriteValve:

1. Xác định Valve đặt ở Host hay Context.
2. Xác định rule nhận path dạng nào tại scope đó.
3. Xác định điều kiện, thứ tự, query string và redirect semantics.
4. Kiểm tra login/security constraints và static resource.
5. Không copy cú pháp Apache `mod_rewrite` mà không đối chiếu tài liệu Tomcat.
6. Viết regression test xuyên qua cả proxy và container.

Ưu tiên một nơi làm chủ mapping canonical thay vì đặt nhiều bộ rewrite không có người chịu trách nhiệm.

## 19. Bảo mật khi proxy và Tomcat chuẩn hóa URL khác nhau

Các dấu `..`, percent encoding và path parameter có thể được xử lý khác nhau:

| URI ví dụ trong lab | Rủi ro |
|---|---|
| `/shop/../admin` | Dot-segment normalization |
| `/shop/%2e%2e/admin` | Encoded dot |
| `/shop/a%2fb` | Encoded slash đổi ranh giới segment |
| `/shop/a%5cb` | Backslash ambiguity |
| `/shop//admin` | Double slash |
| `/shop/..;v=1/admin` | Semicolon path parameter mismatch |
| `/shop/%252e%252e%252fadmin` | Double decoding |
| `/SHOP/admin` | Case-sensitive/case-insensitive behavior |
| `/shop;jsessionid=.../admin` | Session token trong path và mapping differences |

Chỉ dùng probe ở lab hoặc hệ thống được phép kiểm thử. Cấu hình Tomcat HTTP Connector như `allowBackslash`, `encodedSolidusHandling` và `encodedReverseSolidusHandling` cần phù hợp với policy proxy. Nếu proxy chặn route trên chuỗi chưa normalize nhưng Tomcat map sang tài nguyên khác, có thể phát sinh bypass.

**Đừng dùng quy tắc proxy path làm lớp authorization duy nhất.** Resource nhạy cảm phải có role/ACL check ở container hoặc ứng dụng, và Manager/Host Manager phải nằm sau network control riêng.

## 20. Header forwarding trong topology nhiều proxy

Topology có thể gồm:

~~~text
Browser -> CDN -> WAF -> Ingress -> Nginx -> Tomcat
~~~

Các header thường gặp:

| Header | Mục đích | Điều cần nhớ |
|---|---|---|
| `X-Forwarded-For` | Client/proxy IP chain | Chỉ tin hop đã xác minh |
| `X-Forwarded-Proto` | Client scheme | Edge phải đặt lại theo kết nối đã xác thực |
| `X-Forwarded-Host` | Public host | Kiểm soát host allowlist, tránh header injection |
| `X-Forwarded-Port` | Public port | Đồng bộ scheme và origin |
| `X-Forwarded-Prefix` | Prefix public theo một số framework | Tomcat không tự biến nó thành Context path |
| `Forwarded` | Chuẩn RFC 7239 | Hỗ trợ tùy proxy/framework/config |

Nếu Nginx nhận `X-Forwarded-Proto` từ CDN có TLS rồi tự dùng `$scheme` của kết nối HTTP nội bộ, nó có thể ghi sai `http`. Nếu tin trực tiếp header từ Internet, lại có rủi ro spoofing. Cần mô hình edge trusted hop rõ ràng, ghi đè header ở biên không tin cậy và test từng chặng.

## 21. Troubleshooting: tìm tầng nào đổi path

Khi gặp lỗi 404, mất login hoặc redirect loop, đối chiếu theo lớp:

| Tầng | Dữ liệu cần thu thập |
|---|---|
| Browser | Address URL, `Location`, `Set-Cookie`, network waterfall, WS handshake |
| CDN/WAF | Public URI, edge redirect/cache, status |
| Proxy | URI nhận vào, upstream URI, upstream status, target node |
| Tomcat | Context path, request scheme/name/port, Context startup log |
| App | Servlet mapping, base URL, route, release ID |
| Session | Cookie name/path/domain, sticky routing/replication |
| IdP | Redirect URI đã đăng ký và callback thực tế |
| Deploy | WAR name, Context descriptor, version/digest |

### 21.1. Bảng sự cố thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Cách sửa |
|---|---|---|
| `/shop/` 404 nhưng Tomcat direct 200 | Proxy bỏ prefix, chuyển `/shop/x` thành `/x` | Kiểm tra URI trong `proxy_pass` |
| `/shop` và `/shop/` khác nhau | Trailing slash và relative asset URL | Canonical redirect có kiểm soát |
| HTML 200, JS/CSS 404 | Asset path hardcode hoặc SPA base sai | Dùng public base/context-aware paths |
| Login vòng lặp | Cookie Path/Domain/Secure/SameSite không khớp | Kiểm tra `Set-Cookie` và `Cookie` |
| Redirect về `http://...:8080` | Tomcat chưa proxy-aware | RemoteIpValve/Connector và trusted headers |
| Redirect về `/shop` khi public `/store` | Context path nội bộ khác prefix | Đổi Context hoặc cấu hình external base URL |
| OAuth callback mismatch | Wrong public scheme/host/path | Chỉnh callback/SSO base URL |
| WebSocket 400/404 | Sai path hoặc thiếu Upgrade headers | Kiểm tra wss/route/Upgrade |
| Lỗi xuất hiện ngẫu nhiên | Node có Context path/version khác nhau | So sánh mọi node và affinity |
| Nhiều JSESSIONID cùng host | Cookie Path/name va chạm | Thiết kế isolation và cleanup cookie |
| Redirect loop | Proxy/app đổi slash, scheme hoặc prefix ngược nhau | Phân tích từng `Location` |
| Route admin bị bypass | URL normalization không thống nhất | Kiểm tra authorization cuối, proxy/Tomcat config |

Không ghi raw cookie, Authorization, session ID hoặc query chứa token vào báo cáo chẩn đoán.

### 21.2. Quan sát redirect bằng curl

~~~bash
# Không bỏ xác minh TLS.
curl --head --silent --show-error \
  https://shop.example.test/shop/

curl --location --verbose \
  https://shop.example.test/shop/

# Test URI normalization: chỉ trong lab được phép.
curl --path-as-is --include \
  https://shop.example.test/shop/../admin
~~~

`curl -k`/`--insecure` không nên dùng để hợp thức hóa certificate lỗi trong production.

## 22. Rollout khi đổi public prefix

Giả sử yêu cầu đổi từ `/shop` sang `/store`.

### 22.1. Ba phương án

**A. Đổi Context để khớp public.** Deploy WAR/descriptor ở `/store` và để proxy giữ nguyên prefix. Dễ vận hành lâu dài, nhưng phải kiểm tra những client đang dùng URL cũ.

**B. Giữ Context và cấu hình external prefix.** Proxy map `/store` → `/shop`, ứng dụng/framework phải tạo mọi link/redirect/cookie theo `/store`. Phức tạp hơn, đặc biệt với JSP, SPA và SSO.

**C. Tạo compatibility redirect.** Chuyển dần URL cũ sang public path mới. Chú ý cache 301/308 lâu dài, POST/PUT, webhook không theo redirect và session đang hoạt động.

### 22.2. Trình tự an toàn

1. Liệt kê mọi public route, callback, asset và client integration.
2. Quyết định canonical origin/prefix và ai sở hữu mapping.
3. Chuẩn bị bản cập nhật proxy/app/IdP/cookie nhất quán.
4. Deploy staging gần production với TLS và proxy chain thật.
5. Kiểm thử redirect, session, deep-link, API, WS và security.
6. Dùng canary/rolling rollout với các node cùng Context/version.
7. Có artifact và proxy config rollback, cân nhắc session migration.
8. Theo dõi 3xx/4xx/5xx, login failure, callback và asset load.
9. Xác minh alias/redirect cũ trước khi xóa.
10. Cập nhật runbook và ma trận route cho đội vận hành.

## 23. Bài lab: quan sát Context path dưới proxy

Dùng Tomcat 10.1, Java 17/21 và Nginx trong lab. Triển khai `shop.war` với các endpoint:

- `/shop/`: trang HTML chứa link `cart` và static assets.
- `/shop/login`: redirect thử nghiệm và cookie session test.
- `/shop/assets/app.js`: tài nguyên tĩnh.
- `/shop/health/ready`: readiness endpoint.
- `/shop/debug-path`: chỉ in scheme/name/port/Context path, không in token.

### Bước 1: Servlet quan sát an toàn trong lab

~~~java
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;

@WebServlet("/debug-path")
public class PathDebugServlet extends HttpServlet {
    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response
    ) throws IOException {
        response.setContentType("text/plain;charset=UTF-8");
        response.getWriter().println("scheme=" + request.getScheme());
        response.getWriter().println("secure=" + request.isSecure());
        response.getWriter().println("host=" + request.getServerName());
        response.getWriter().println("port=" + request.getServerPort());
        response.getWriter().println("context=" + request.getContextPath());
        response.getWriter().println("servlet=" + request.getServletPath());
    }
}
~~~

Đây chỉ là endpoint chẩn đoán lab. Không public nó trong production.

### Bước 2: Giữ prefix đúng

~~~nginx
location /shop/ {
    proxy_pass http://127.0.0.1:8080;
    proxy_set_header Host shop.example.test;
    proxy_set_header X-Forwarded-Proto https;
}
~~~

Khi Tomcat proxy-aware, kết quả mong đợi:

~~~text
scheme=https
secure=true
host=shop.example.test
port=443
context=/shop
servlet=/debug-path
~~~

Nếu còn `http`/`8080`, rà soát forwarded metadata và Connector. Nếu dùng `ROOT.war`, Context path là chuỗi rỗng.

### Bước 3: Tạo trường hợp prefix khác

~~~nginx
location /store/ {
    proxy_pass http://127.0.0.1:8080/shop/;
}
~~~

Truy cập `/store/debug-path`. Tomcat vẫn trả `context=/shop`. Quan sát HTML link, cookie Path và redirect; ghi lại vị trí còn chứa `/shop` công khai.

### Bước 4: Sửa theo phương án rõ ràng

Thử deploy WAR với Context `/store` và chỉnh proxy:

~~~nginx
location /store/ {
    proxy_pass http://127.0.0.1:8080;
}
~~~

Nếu muốn giữ backend `/shop`, phải thử framework external-base-URL handling và kiểm tra toàn bộ response thay vì chỉ thêm header `X-Forwarded-Prefix`.

### Bước 5: Kiểm tra response, session và security

~~~bash
curl --include --silent --show-error \
  https://shop.example.test/store/

curl --location --verbose \
  https://shop.example.test/store/login

# Probe chỉ thực hiện trên lab có phép.
curl --path-as-is --include \
  https://shop.example.test/store/../admin
~~~

Dùng browser Developer Tools để xem `Location`, `Set-Cookie`, `Cookie`, asset, WebSocket và OAuth callback nếu có. Redact session ID khi lưu kết quả.

### Bước 6: Ma trận nghiệm thu

| Kịch bản | Kỳ vọng |
|---|---|
| `/store` và `/store/` | Canonical URL đúng, không loop |
| Deep-link | Không mất Context/public prefix |
| Redirect | `Location` theo public origin/path |
| HTML link và form | Không trỏ vào backend prefix |
| CSS/JS/chunk | 200 và content type đúng |
| Login/logout | Cookie Path/Domain/Secure phù hợp |
| SSO | Redirect/callback URI đúng |
| WebSocket | `wss://` và path đúng |
| Nhiều Tomcat node | Cùng Context path, release ID |
| URL encoded/traversal | Không bypass route/authorization |
| Readiness/rollback | Có kế hoạch và test PASS |

## 24. Checklist production

### URL, proxy và Tomcat

- [ ] Canonical public origin và prefix được ghi trong release/config.
- [ ] Context path xác nhận trên mọi node, bao gồm ROOT nếu có.
- [ ] `proxy_pass`/`ProxyPass` được kiểm tra chính xác cả dấu slash cuối.
- [ ] Nếu public prefix khác Context, app/framework tạo response URL đúng public path.
- [ ] Không có rewrite kép gây loop hoặc map nhầm Context.
- [ ] Proxy không expose Manager/Host Manager ngoài mạng quản trị.
- [ ] Encoded separator, semicolon và path normalization được kiểm thử.

### Scheme, host và security

- [ ] HTTPS có chứng chỉ hợp lệ tại public origin.
- [ ] `getScheme()`, `isSecure()`, `getServerName()`, `getServerPort()` phản ánh giá trị mong đợi.
- [ ] Proxy ghi đè forwarded headers từ client không tin cậy.
- [ ] `RemoteIpValve`/Connector proxy attributes phù hợp topology.
- [ ] Host allowlist ngăn host-header injection.
- [ ] `X-Forwarded-Prefix` không được coi là tự thay Context path.
- [ ] Có authorization ở application/container, không chỉ proxy route.

### Response và session

- [ ] `Location` không chứa backend host/port/path.
- [ ] Cookie `Path`, `Domain`, `Secure`, `HttpOnly`, `SameSite` chính xác.
- [ ] Không dùng URL session rewriting để sửa cookie lỗi.
- [ ] HTML, form, JS API base và SPA router đúng public prefix.
- [ ] OAuth/SSO callback và logout URL đã kiểm thử.
- [ ] WebSocket endpoint, Upgrade headers và timeout phù hợp.
- [ ] CDN/cache không lưu link chứa internal path hoặc session token.

### Release và vận hành

- [ ] Node backend dùng Context/version thống nhất.
- [ ] Sticky session/replication được thiết kế độc lập với path rewrite.
- [ ] Có canary, drain, health check, smoke test và rollback.
- [ ] Log và metric phân biệt route public, upstream, target node mà không lộ token.
- [ ] Ma trận test URL/slash/prefix và runbook được duy trì khi nâng cấp proxy/Tomcat.

## 25. Kết quả cần đạt sau bài học

Người học cần có thể:

1. Phân biệt public origin, public prefix, Tomcat Context path, Servlet mapping và path info.
2. Suy ra Context thông thường từ tên WAR/descriptor, hiểu ROOT và parallel deployment.
3. Dự đoán request URI của Nginx `proxy_pass` có và không có URI phía sau upstream.
4. Cấu hình Apache `ProxyPass`/`ProxyPassReverse` đúng scope và hiểu giới hạn khi sửa response.
5. Căn chỉnh scheme/host/port qua `RemoteIpValve` hoặc Connector proxy attributes.
6. Giải thích vì sao `X-Forwarded-Prefix` không mặc định sửa `getContextPath()`.
7. Kiểm tra redirect, cookie Path, asset, SPA, SSO callback và WebSocket khi chuyển prefix.
8. Phân biệt rewrite với load balancing, sticky session và session replication.
9. Nhận diện URL normalization mismatch và bảo vệ authorization ở điểm phục vụ resource.
10. Xây ma trận nghiệm thu, rollout và rollback khi đổi Context path trong production.

Điều cần nhớ: **Proxy chuyển request đến đúng Servlet chỉ giải quyết một nửa bài toán.** Ứng dụng còn phải trả về mọi URL, redirect và cookie theo public path mà trình duyệt thực sự sử dụng, với quyền truy cập và chính sách mạng nhất quán trên mọi node.

## Tài liệu tham khảo

- [Apache Tomcat 10.1 — Proxy Support How-To](https://tomcat.apache.org/tomcat-10.1-doc/proxy-howto.html): proxyName, proxyPort, scheme/secure và proxy integration.
- [Apache Tomcat 10.1 — Host Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/host.html): appBase, autoDeploy và Host behavior.
- [Apache Tomcat 10.1 — Context Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/context.html): Context descriptors và session cookie.
- [Apache Tomcat 10.1 — HTTP Connector](https://tomcat.apache.org/tomcat-10.1-doc/config/http.html): request parsing và proxy attributes.
- [Apache Tomcat 10.1 — Valve Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/valve.html): RemoteIpValve và trusted proxy handling.
- [Apache Tomcat 10.1 — Rewrite Valve](https://tomcat.apache.org/tomcat-10.1-doc/rewrite.html): rule rewrite và redirect trong container.
- [Apache Tomcat 10.1 — Cluster How-To](https://tomcat.apache.org/tomcat-10.1-doc/cluster-howto.html): node/session routing.
- [Nginx — ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): proxy_pass, proxy_redirect, proxy_cookie_path.
- [Apache HTTP Server 2.4 — mod_proxy](https://httpd.apache.org/docs/2.4/mod/mod_proxy.html): ProxyPass, ProxyPassReverse, cookie Path rewriting.
- [Jakarta Servlet 6.0 Specification](https://jakarta.ee/specifications/servlet/6.0/): Context path, Servlet mapping và redirect behavior.

