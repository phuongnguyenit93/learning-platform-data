# Tạo redirect đúng khi TLS kết thúc ở proxy

Khi ứng dụng Java web chạy trên Apache Tomcat được đặt sau Nginx, HAProxy, một cloud load balancer hoặc Kubernetes Ingress, kết nối **HTTPS của trình duyệt thường kết thúc tại proxy**. Proxy giải mã TLS và có thể chuyển request tới Tomcat bằng HTTP trên mạng nội bộ. Lúc này, người dùng đang truy cập `https://app.example.com/orders`, nhưng Tomcat có thể nhìn thấy một request từ proxy tới `http://127.0.0.1:8080/orders`.

Nếu ứng dụng hoặc Tomcat tạo redirect dựa trên thông tin của kết nối nội bộ, header `Location` có thể chứa **`http://` thay vì `https://`**, lộ cổng `8080` hoặc hostname backend, gây vòng lặp HTTP↔HTTPS, làm sai URL callback đăng nhập và khiến cookie phiên hoạt động không như mong muốn. Giải pháp là thiết lập **một nguồn thông tin đáng tin cậy về URL công khai**, cho Tomcat diễn giải đúng scheme/host/port, và kiểm chứng redirect thực tế qua toàn bộ đường đi proxy–Connector–Servlet.

Bài học tập trung vào cách tạo redirect đúng trong Tomcat khi TLS offloading diễn ra ở reverse proxy. Những nguyên tắc này cũng liên quan tới `JSESSIONID`, Servlet Security, OAuth/OIDC, virtual host, cân bằng tải và các tình huống nhiều lớp proxy trong production.

## 1. Hai kết nối, hai góc nhìn về cùng một request

Một topology thường gặp:

```mermaid
flowchart LR
    B[Browser] -->|HTTPS :443| P[Nginx / Load Balancer: TLS termination]
    P -->|HTTP :8080| T[Tomcat HTTP Connector]
    T --> C[Context /orders]
    C --> S[Servlet / Filter / Framework]
```

**Browser nhìn thấy:**

```text
Scheme:      https
Hostname:    app.example.com
Public port: 443
URL:         https://app.example.com/orders
```

**Tomcat có thể nhìn thấy nếu chưa cấu hình nhận biết proxy:**

```text
Scheme:      http
Remote peer: 127.0.0.1 hoặc IP của proxy
Server port: 8080 (hoặc port suy ra từ Host)
Request path: /orders
```

HTTP redirect là response có mã trạng thái 3xx và thường có `Location` chỉ nơi client cần truy cập tiếp. Khi một ứng dụng làm:

```java
response.sendRedirect(request.getContextPath() + "/login");
```

Servlet container có thể phải xây dựng URL redirect hoặc xử lý địa chỉ tương đối tùy Servlet/Tomcat version và cấu hình. Nếu ngữ cảnh scheme/host/port sai, URL được tạo có thể sai.

**Quy tắc quan trọng:** `scheme="https"` và `secure="true"` là metadata; chúng không làm kết nối HTTP proxy–Tomcat tự được mã hóa. Cần phân biệt **URL công khai** với **giao thức truyền thực tế trên mỗi hop**.

## 2. “Redirect đúng” bao gồm những gì?

Một redirect an toàn và chính xác phải đáp ứng nhiều điều kiện:

1. **Đúng scheme:** sử dụng HTTPS cho URL public; không hạ cấp người dùng về HTTP.
2. **Đúng hostname:** dùng tên miền mà người dùng thực sự truy cập hoặc domain canonical đã được phê duyệt, không lộ hostname container.
3. **Đúng port:** không gắn `:8080` hoặc `:8443` nếu người dùng kết nối qua cổng public `443`.
4. **Đúng path:** giữ context path, public prefix và URL encoding; không mất hoặc nhân đôi `/orders`.
5. **Đúng query string:** chỉ giữ tham số cần thiết; không làm rò token qua URL.
6. **Đúng method semantics:** chọn 302, 303, 307 hay 308 theo mục đích; tránh làm hỏng flow POST.
7. **Không mở redirect tùy ý:** target do server xác định hoặc được kiểm tra theo allowlist; không tin host do client giả mạo.
8. **Không tạo loop:** proxy và Tomcat thống nhất request ban đầu đã dùng HTTPS hay chưa.
9. **Không làm mất phiên:** cookie và đường dẫn callback phải phù hợp với public URL.
10. **Có khả năng xác minh:** health/smoke test phải nhìn được `Location` trên đường public thực tế.

Chỉ nhìn thấy HTTP status 302 không chứng minh redirect đúng. Phải kiểm tra chính xác `Location`, request tiếp theo và trạng thái browser.

## 3. Redirect sai thường xuất hiện ở đâu?

Các tầng có thể tạo redirect:

| Tầng | Ví dụ | Điều cần lưu ý |
|---|---|---|
| Reverse proxy / Ingress | HTTP→HTTPS, đổi hostname canonical, thêm dấu `/` | Tầng này biết URL public nếu được cấu hình đúng |
| Tomcat Mapper / Context | Chuyển `/orders` sang `/orders/` trong một số tình huống | Có thể dùng thông tin scheme/host/port của request Tomcat |
| Servlet / Filter | `sendRedirect("/orders/login")` | Cần đúng Context path và public scheme |
| Spring Security / framework | Đưa người dùng chưa xác thực đến login | Thường dựa vào request metadata đã chuẩn hóa |
| OAuth/OIDC client | Chuyển đến IdP và tạo `redirect_uri` callback | URL phải khớp callback đã đăng ký |
| Ứng dụng nghiệp vụ | Sau tạo đơn hàng chuyển sang trang chi tiết | Cần trạng thái HTTP và path đúng |
| CDN hoặc API gateway | Canonical URL, security policy | Có thể ghi đè `Location` từ backend theo cấu hình |

Do đó, phải xác định **tầng nào thực sự sinh header `Location`**. Sửa riêng Servlet sẽ không chữa được redirect do proxy tạo; chỉnh Nginx cũng chưa chắc chữa được URL tuyệt đối do ứng dụng tự ghép sai.

## 4. Một ví dụ redirect sai sau TLS offloading

Giả sử browser truy cập:

```http
GET /orders HTTP/1.1
Host: app.example.com
```

Browser thực tế kết nối qua HTTPS, nhưng proxy chuyển tiếp tới Tomcat bằng HTTP. Nếu Tomcat không biết request public là HTTPS, có thể xảy ra response không mong muốn:

```http
HTTP/1.1 302 Found
Location: http://app.example.com:8080/orders/
```

hoặc:

```http
HTTP/1.1 302 Found
Location: http://tomcat-01.internal:8080/orders/login
```

Hậu quả: browser cố kết nối tới port nội bộ không tồn tại từ Internet, yêu cầu đi qua kênh HTTP không mong muốn, hoặc bị proxy tiếp tục nâng cấp sang HTTPS rồi lặp lại. Một số framework có thể trả redirect tương đối nên **không bộc lộ lỗi ở mọi endpoint**; hãy kiểm tra cả đường dẫn có dấu `/`, login, logout, deep link và các callback bên ngoài.

URL đúng phía client thường phải là:

```http
HTTP/1.1 302 Found
Location: https://app.example.com/orders/
```

Hoặc một `Location` tương đối hợp lệ:

```http
HTTP/1.1 302 Found
Location: /orders/
```

HTTP hiện đại cho phép `Location` là URI-reference tương đối. Browser giải quyết nó dựa trên origin công khai hiện tại. Tuy nhiên, hành vi tạo redirect tương đối/tuyệt đối phụ thuộc ứng dụng, container, phiên bản HTTP và cấu hình.

## 5. Cách 1: Cho proxy chịu trách nhiệm HTTP→HTTPS

Một cách dễ kiểm soát là để **tầng public edge duy nhất** phụ trách nâng cấp kết nối HTTP sang HTTPS. Ví dụ Nginx nhận cổng 80 và 443:

```nginx
server {
    listen 80;
    server_name app.example.com;
    return 308 https://app.example.com$request_uri;
}

server {
    listen 443 ssl;
    server_name app.example.com;

    ssl_certificate     /etc/nginx/tls/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/privkey.pem;
    ssl_protocols       TLSv1.2 TLSv1.3;

    location / {
        proxy_pass http://127.0.0.1:8080;

        proxy_set_header Host              app.example.com;
        proxy_set_header X-Forwarded-Host  app.example.com;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Port  443;
        proxy_set_header X-Forwarded-For   $remote_addr;
    }
}
```

Ở ví dụ trên, Nginx và Tomcat chạy **cùng host** nên proxy chuyển tới `127.0.0.1:8080`. Nếu khác host, sử dụng địa chỉ backend riêng và giới hạn bằng firewall/NetworkPolicy; không dùng loopback để chỉ máy khác.

Một số quyết định an toàn được minh họa:

- `return 308 https://app.example.com$request_uri` dùng **hostname cố định** thay vì dựng host public từ đầu vào tùy ý.
- `308` giữ nguyên phương thức/body theo chuẩn, nhưng có thể được cache như redirect vĩnh viễn. Cần kiểm thử trước rollout và không dựa vào redirect để “bảo vệ” dữ liệu nhạy cảm đã gửi qua HTTP.
- Proxy cố định header `Host`, `X-Forwarded-Host` và `X-Forwarded-Proto` theo tên miền/cổng public đã được duyệt.
- `X-Forwarded-For: $remote_addr` là ví dụ khi Nginx là edge nhận client trực tiếp; với CDN/LB phía trước phải dùng cấu hình **real client IP và chuỗi proxy tin cậy**, không lấy IP nguồn này làm người dùng cuối một cách máy móc.
- Proxy đang hoạt động trên vhost HTTPS nên dùng `https` cố định là nhất quán với cấu hình.

Proxy nên từ chối hoặc xử lý rõ hostname không thuộc danh sách cho phép, thay vì nhận mọi `Host` rồi sinh redirect theo host client cung cấp.

## 6. Cách 2: Tomcat hiểu được URL HTTPS công khai

Tomcat backend HTTP tối thiểu có thể cấu hình như sau:

```xml
<Connector port="8080"
           address="127.0.0.1"
           protocol="org.apache.coyote.http11.Http11NioProtocol" />
```

Vì Connector này nhận HTTP từ Nginx, Tomcat cần cách xác định protocol/host/port mà browser đã dùng. Hai hướng thường gặp:

1. Dùng **`RemoteIpValve`** với forwarded headers từ proxy được tin cậy.
2. Đặt **`proxyName`, `proxyPort`, `scheme` và `secure`** cố định trên Connector khi toàn bộ traffic của Connector luôn đi qua **một** endpoint HTTPS public.

Không nhất thiết dùng cả hai. Hãy chọn một chiến lược chính, tránh xử lý lại scheme/host/port qua nhiều Valve/framework khiến giá trị xung đột.

## 7. Cấu hình `RemoteIpValve`

Tomcat cung cấp `org.apache.catalina.valves.RemoteIpValve`. Valve đọc các header forwarding nếu peer thuộc danh sách proxy được tin cậy, rồi điều chỉnh thông tin request mà container và ứng dụng sử dụng.

Ví dụ với Nginx trên loopback và các header do Nginx ghi đè:

```xml
<Valve className="org.apache.catalina.valves.RemoteIpValve"
       internalProxies="127\.0\.0\.1"
       remoteIpHeader="x-forwarded-for"
       protocolHeader="x-forwarded-proto"
       protocolHeaderHttpsValue="https"
       httpsServerPort="443"
       httpServerPort="80" />
```

Gắn Valve tại Engine/Host theo thiết kế Tomcat. Khi request đến từ proxy đáng tin và `X-Forwarded-Proto: https` được xử lý đúng, Tomcat có thể trình bày:

```text
request.getScheme()     -> https
request.isSecure()      -> true
request.getServerPort() -> 443
request.getRemoteAddr() -> IP client được proxy xác định
```

`getServerName()` còn phụ thuộc `Host` và tùy cấu hình host forwarding. Trong ví dụ Nginx, `Host` được đặt thành `app.example.com` nên hostname nhất quán. Với nhiều tên miền, có thể dùng thêm khả năng `hostHeader`/`portHeader` của RemoteIpValve ở các bản Tomcat hỗ trợ, nhưng chỉ khi proxy **đã kiểm chứng và chuẩn hóa** giá trị gửi xuống.

Lưu ý:

- `internalProxies` là biểu thức cho **địa chỉ TCP peer thực tế**, không phải IP mà client tự khai báo. Ví dụ chỉ xét loopback IPv4; trường hợp IPv6 hoặc proxy khác máy cần điều chỉnh.
- `protocolHeader` và `protocolHeaderHttpsValue` phải khớp tên và giá trị proxy thực sự gửi.
- `httpsServerPort`/`httpServerPort` là cổng container suy ra cho những protocol tương ứng; nếu public dùng cổng khác 443/80, cần cấu hình cổng phù hợp và kiểm chứng.
- Không mặc định mọi Tomcat version có cùng giá trị mặc định hoặc cách xử lý khi header chứa nhiều giá trị; đọc tài liệu cho phiên bản được triển khai.

## 8. Vì sao forwarded headers phải là dữ liệu đáng tin?

Một client bất kỳ có thể gửi:

```http
GET /orders/login HTTP/1.1
Host: app.example.com
X-Forwarded-Proto: https
X-Forwarded-Host: attacker.example
X-Forwarded-Port: 443
```

Đây chỉ là **những dòng chữ do client cung cấp**; chúng không chứng minh TLS, hostname hoặc IP hợp lệ. Nếu Tomcat/app tin chúng trực tiếp, attacker có thể tác động đến redirect, absolute link, password-reset URL hoặc chính sách bảo mật.

Các ranh giới cần thực thi:

1. Chặn client kết nối trực tiếp vào Tomcat Connector backend nếu không qua proxy được kiểm soát.
2. Tại proxy ở biên, **xóa hoặc ghi đè** các `X-Forwarded-*` và `Forwarded` không đáng tin.
3. Chỉ cho Tomcat tin những proxy cụ thể qua `internalProxies`/`trustedProxies` và network policy.
4. Với nhiều hop, xác định hop nào tạo client IP/host/scheme đáng tin; không nối nguyên xi danh sách client tự gửi vào header được tin.
5. Nếu có cơ chế xử lý `Forwarded` của framework, kiểm tra tính tương thích với `RemoteIpValve`, tránh hai tầng ghi đè lẫn nhau.
6. Áp allowlist host public trước khi tạo redirect; không lấy trực tiếp `request.getHeader("Host")` hoặc `X-Forwarded-Host` từ nguồn chưa xác minh.

`RemoteIpValve` không biến mọi header thành đáng tin chỉ vì nó tồn tại. Chính sách tin cậy phải đúng **địa chỉ thực tế của peer** và đúng thao tác của proxy ở biên.

## 9. Cách 3: Cấu hình metadata cố định trên Connector

Khi **một Connector chỉ phục vụ một public origin HTTPS cố định** qua một proxy đã được bảo vệ, có thể dùng:

```xml
<Connector port="8080"
           address="127.0.0.1"
           protocol="HTTP/1.1"
           scheme="https"
           secure="true"
           proxyName="app.example.com"
           proxyPort="443" />
```

Giải thích:

- `scheme="https"` làm request được container xem như có scheme HTTPS.
- `secure="true"` làm `request.isSecure()` phù hợp với HTTPS ở ngoài.
- `proxyName` và `proxyPort` đặt hostname/cổng hiển thị cho request.
- Connector **vẫn là HTTP trên loopback**; không có TLS handshake tại port 8080.

Cách này dễ hiểu và có thể phù hợp với hệ thống một domain/một kiểu traffic. Nhưng nếu cùng Connector nhận trực tiếp HTTP, nhận cả HTTPS và HTTP qua proxy, hoặc phục vụ nhiều hostname/cổng khác nhau, metadata cố định sẽ **nói sai** về một số request.

Đừng để Connector này public. Khi có nhiều public scheme/host, nên bố trí Connector riêng cho từng ranh giới hoặc chọn phương án forwarded metadata tin cậy với kiểm tra chặt.

## 10. `RemoteIpValve` so với cấu hình Connector cố định

| Tiêu chí | RemoteIpValve | Connector metadata cố định |
|---|---|---|
| Scheme HTTPS public | Suy ra từ header hợp lệ do proxy gửi | Gán cố định `https` |
| Hostname | Theo `Host` hoặc host header được tin nếu cấu hình | `proxyName` cố định |
| Port public | Theo cấu hình SSL port/port header | `proxyPort` cố định |
| Nhiều host/scheme | Linh hoạt hơn nếu cấu hình đúng | Khó khi một Connector phục vụ nhiều origin |
| Rủi ro chính | Tin header bị spoof hoặc sai danh sách proxy | Gán `secure=true` cho request vốn không đi qua HTTPS |
| Điều kiện phù hợp | Proxy chain rõ ràng, header được làm sạch | Endpoint HTTPS public cố định, Connector chỉ có trusted traffic |

Bất kể chọn phương án nào, **đường network** phải bảo đảm Tomcat không bị client bypass proxy. Một cấu hình trên giấy chính xác nhưng Connector public vẫn tạo rủi ro.

## 11. `redirectPort` không phải giải pháp chung cho proxy HTTPS

Tomcat HTTP Connector có thuộc tính `redirectPort`, ví dụ:

```xml
<Connector port="8080"
           protocol="HTTP/1.1"
           redirectPort="8443" />
```

Thuộc tính này chủ yếu phục vụ trường hợp container cần chuyển request từ một Connector không an toàn sang HTTPS do **security constraint yêu cầu transport guarantee**. Nó **không tự bật TLS**, không tự đổi mọi redirect trong Servlet và không nhất thiết biết cổng HTTPS public của proxy.

Nếu ứng dụng có:

```xml
<security-constraint>
    <web-resource-collection>
        <web-resource-name>Private area</web-resource-name>
        <url-pattern>/secure/*</url-pattern>
    </web-resource-collection>
    <user-data-constraint>
        <transport-guarantee>CONFIDENTIAL</transport-guarantee>
    </user-data-constraint>
</security-constraint>
```

Tomcat có thể cần redirect nếu nó tin request hiện tại là HTTP. Khi browser đã dùng HTTPS tới proxy nhưng Tomcat vẫn thấy backend HTTP, kết quả có thể là redirect không cần thiết, chứa `:8443` hoặc loop.

Phương án đúng là **thiết lập metadata HTTPS tin cậy từ proxy** để Tomcat hiểu request công khai là secure, đồng thời enforce HTTPS ở điểm vào public. Không chỉ tăng `redirectPort` lên 443 rồi bỏ qua sự khác biệt giữa backend và frontend.

## 12. Vì sao redirect loop HTTP↔HTTPS xảy ra?

Một vòng lặp thường có dạng:

```mermaid
sequenceDiagram
    participant B as Browser
    participant P as HTTPS proxy
    participant T as Tomcat
    B->>P: HTTPS /orders/secure
    P->>T: HTTP /orders/secure (không có trusted scheme)
    Note over T: isSecure() = false
    T-->>P: 302 Location: https://app.example.com/orders/secure
    P-->>B: 302 Location: https://app.example.com/orders/secure
    B->>P: HTTPS /orders/secure (lại từ đầu)
```

Browser đã kết nối HTTPS, nhưng Tomcat vẫn đòi nâng cấp. Proxy chuyển redirect ra ngoài; browser quay lại đúng URL cũ và lặp vô hạn.

Cách xử lý:

1. Xác định chính xác tầng tạo 3xx: Nginx, Tomcat container hay app.
2. Kiểm tra `Location` và từng request qua Network tab hoặc công cụ HTTP client.
3. Xác minh request công khai HTTPS được Tomcat nhìn nhận `getScheme()=https` và `isSecure()=true`.
4. Kiểm tra `RemoteIpValve`/Connector metadata, proxy headers và đường mạng.
5. Chỉ đặt chính sách ép HTTP→HTTPS tại **một tầng public chính**, để các tầng khác nhận thức đúng tình trạng bảo mật.
6. Kiểm tra luật đổi trailing slash, www/non-www và context prefix có tạo thêm vòng lặp khác không.

Không sửa bằng cách tắt mọi redirect bảo mật; đó chỉ che triệu chứng trong khi tính nhất quán về HTTPS vẫn sai.

## 13. Redirect do Tomcat tự tạo: context path và dấu `/` cuối

Không chỉ Servlet mới tạo redirect. Tomcat có thể chuyển URL không có dấu slash ở cuối context root sang dạng có slash, tùy hành vi Mapper và cấu hình triển khai:

```text
Request public: https://app.example.com/orders
Expected:       Location: /orders/
hoặc:           Location: https://app.example.com/orders/
```

Nếu backend metadata sai, loại redirect này có thể phơi ra `http://...:8080` **ngay cả khi ứng dụng không có một dòng `sendRedirect` nào**.

Do đó, kiểm thử cả:

- `/orders` và `/orders/`.
- `/orders/login`.
- URL của Servlet/JSP có mapping yêu cầu dấu `/`.
- Đường dẫn không tồn tại, error page hoặc canonical URL.
- Trang static và welcome file khi container/framework chuyển hướng.

Một health endpoint chỉ trả 200 và không redirect sẽ không phát hiện lỗi này.

## 14. `sendRedirect` trong Servlet: dùng URL như thế nào?

Một Servlet có thể redirect người dùng sau khi hoàn thành thao tác:

```java
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;

@WebServlet("/submit")
public class SubmitServlet extends HttpServlet {
    @Override
    protected void doPost(HttpServletRequest request,
                          HttpServletResponse response) throws IOException {
        // Validate và lưu dữ liệu; ví dụ này lược bỏ nghiệp vụ.

        String target = request.getContextPath() + "/result";
        response.sendRedirect(target);
    }
}
```

Các nguyên tắc:

- Dựng URL nội bộ theo `request.getContextPath()` để không bỏ sót prefix của WAR.
- Không tự ghép `http://` từ port 8080 hoặc địa chỉ socket backend.
- Với `sendRedirect`, container có thể trả `Location` tương đối/tuyệt đối tùy phiên bản/cấu hình; phải kiểm tra response thực tế.
- Dùng `response.encodeRedirectURL(...)` chỉ khi cần tương thích session tracking qua URL; trong production thường ưu tiên cookie-only để tránh lộ `;jsessionid=...`.
- Không gọi `sendRedirect` sau khi response đã commit theo cách không được Servlet API cho phép.
- Nếu response yêu cầu URL tuyệt đối đến bên ngoài (OAuth, external integration), xây từ **public base URL đã được cấu hình/kiểm chứng**, không từ header tùy ý của client.

Ví dụ dùng import `jakarta.servlet.*` cho Tomcat/Jakarta tương thích. Với các dòng Tomcat cũ dùng Java EE Servlet API, namespace là `javax.servlet.*`.

## 15. `Location` tương đối có thể giúp, nhưng không chữa mọi thứ

HTTP cho phép `Location` là một URI-reference, ví dụ:

```http
HTTP/1.1 302 Found
Location: /orders/login
```

Browser đang ở `https://app.example.com/orders/cart` sẽ giải quyết URL đó thành `https://app.example.com/orders/login`. Việc dùng path-root-relative có thể giúp tránh xây sai scheme/host ở nhiều redirect nội bộ.

Tuy vậy:

1. Một số component có thể chuyển relative URL thành absolute URL dựa trên request metadata.
2. URL bắt đầu bằng `//other.example` là network-path reference; nếu chấp nhận từ user input, nó có thể redirect sang host khác.
3. Proxy path rewriting có thể khiến `/orders/login` không trùng public prefix.
4. OAuth/OIDC redirect URI đăng ký tại IdP thường cần **absolute URL hợp lệ và nhất quán**.
5. Một số client cũ hoặc integration có yêu cầu URL tuyệt đối.
6. Việc redirect nội bộ tương đối không đảm bảo application tự tạo absolute links đúng trong HTML/JSON/email.

Một số phiên bản Tomcat có cấu hình Context liên quan `useRelativeRedirects` cho redirect do container tạo; cần tra cứu đúng version trước khi áp dụng và thử trên các client thực tế. Không coi việc bật relative redirects là thay thế cho xử lý trusted proxy.

## 16. Chọn mã trạng thái redirect phù hợp

| HTTP status | Ngữ nghĩa chính | Dùng khi |
|---|---|---|
| `301 Moved Permanently` | Chuyển URL lâu dài; client có thể cache, một số client đổi method trong tình huống lịch sử | Canonical host/path ổn định |
| `302 Found` | Redirect tạm thời; nhiều client có hành vi chuyển POST thành GET | Điều hướng thông thường cần tương thích |
| `303 See Other` | Client truy cập tài nguyên khác bằng GET | Post/Redirect/Get sau form POST thành công |
| `307 Temporary Redirect` | Redirect tạm thời và **giữ method/body** | Chuyển endpoint tạm mà cần giữ phương thức |
| `308 Permanent Redirect` | Redirect lâu dài và **giữ method/body** | HTTP→HTTPS/canonical URL dài hạn khi client phù hợp |

Với luồng **Post/Redirect/Get**, có thể chủ động trả `303` và path đã kiểm chứng:

```java
@Override
protected void doPost(HttpServletRequest request,
                      HttpServletResponse response) throws IOException {
    // Ví dụ: đã lưu một đơn hàng và có orderId tin cậy.
    String safePath = request.getContextPath() + "/orders/12345";
    response.setStatus(HttpServletResponse.SC_SEE_OTHER);
    response.setHeader("Location", safePath);
}
```

`303` tránh việc browser gửi lại POST sau khi xử lý thành công. Với HTTPS enforcement ở edge, `308` giữ phương thức và body khi đi từ HTTP sang HTTPS; nhưng **không dùng redirect làm biện pháp bảo vệ request chứa secret đã lỡ gửi qua HTTP**. Trình duyệt/client phải gửi dữ liệu nhạy cảm trực tiếp lên HTTPS.

Thận trọng với redirect vĩnh viễn vì browser/CDN có thể cache lâu, làm quá trình sửa cấu hình khó quan sát ngay.

## 17. Xây absolute URL an toàn khi bắt buộc

Một số flow yêu cầu URL tuyệt đối: OAuth/OIDC callback, SAML assertion consumer, payment provider callback hoặc email chứa link.

Cách ít phụ thuộc nhất vào header chưa xác minh là cấu hình một **public base URL** của môi trường:

```text
PUBLIC_BASE_URL = https://app.example.com
```

Ứng dụng chỉ gắn thêm path nội bộ được validate, thay vì lấy `Host`/`X-Forwarded-Host` bất kỳ từ client để dựng authority. Ví dụ khái niệm:

```java
String publicBaseUrl = "https://app.example.com"; // Từ trusted config.
String callbackPath = request.getContextPath() + "/auth/callback";
String redirectUri = publicBaseUrl + callbackPath;
```

Với nhiều tenant/domain, public base URL có thể đến từ mapping hostname đã được cho phép. Hãy enforce allowlist host, chuẩn hóa port và loại bỏ ký tự không hợp lệ. Không chuyển một tham số `next` hoặc `returnUrl` do user cung cấp thành một absolute redirect mà chưa kiểm tra.

Nếu ứng dụng chọn cách dựa vào `getScheme()`/`getServerName()`/`getServerPort()` sau `RemoteIpValve`, cần chắc chắn **toàn bộ trust chain** đã được thiết lập đúng. Trusted request metadata có ích, nhưng absolute URL quan trọng vẫn cần validation theo policy.

## 18. OAuth/OIDC và lỗi `redirect_uri_mismatch`

OAuth/OIDC client thường phải gửi `redirect_uri` đã đăng ký với Identity Provider. Nếu Tomcat thấy backend HTTP và tự xây:

```text
http://app.example.com:8080/orders/login/oauth2/code/provider
```

trong khi IdP đã đăng ký:

```text
https://app.example.com/orders/login/oauth2/code/provider
```

IdP có thể từ chối yêu cầu hoặc luồng callback không khớp.

Các bước kiểm tra:

1. Xác định URI đã đăng ký tại IdP.
2. Ghi nhận URI mà ứng dụng thực tế gửi đi, không log authorization code/token.
3. Kiểm tra `scheme`, host, port và context path sau proxy.
4. Cấu hình trusted proxy hoặc public base URL theo framework đang dùng.
5. Kiểm tra cookie `SameSite`/`Secure` vì đăng nhập từ IdP quay về có thể là cross-site redirect hoặc POST.
6. Đảm bảo callback request được định tuyến về ứng dụng/node có khả năng xác minh `state` và session theo kiến trúc hiện tại.

Không chữa `redirect_uri_mismatch` bằng cách cho phép mọi callback domain hoặc tắt kiểm tra redirect ở IdP. Phải thống nhất **public URL hợp lệ** giữa proxy, Tomcat, framework và nhà cung cấp danh tính.

## 19. Cookie phiên cũng phụ thuộc vào redirect đúng

Khi browser dùng HTTPS tới proxy:

- Cookie `JSESSIONID; Secure` chỉ được browser gửi trên kết nối HTTPS phù hợp.
- Proxy có thể chuyển HTTP tới Tomcat, nhưng cần bảo vệ hop backend theo threat model.
- Tomcat phải xử lý đúng `request.isSecure()` nếu cấu hình cookie/framework dựa vào thuộc tính đó.
- Cookie `Path` phải trùng public path được browser truy cập; nếu proxy rewrite prefix, cần kiểm tra tương ứng.
- Cookie `SameSite` phải phù hợp với OAuth/OIDC, CSRF và flow cross-site được phép.
- Logout phải invalidate `HttpSession` phía server, không chỉ redirect client.

Ví dụ Servlet deployment descriptor cho ứng dụng chỉ được public qua HTTPS:

```xml
<session-config>
    <cookie-config>
        <http-only>true</http-only>
        <secure>true</secure>
    </cookie-config>
    <tracking-mode>COOKIE</tracking-mode>
</session-config>
```

Tùy Tomcat version, `SameSite` có thể được cấu hình qua Tomcat `CookieProcessor` hoặc framework phù hợp. Đây là cơ chế cookie, không phải cơ chế sửa `Location`.

Một redirect sai sang HTTP có thể khiến browser **không gửi cookie Secure** trên URL đó, gây mất login/CSRF mismatch. Đừng “sửa” bằng cách tắt `Secure` trong production; sửa URL và nhận thức HTTPS của container.

## 20. Proxy đổi public prefix: lỗi path nhân đôi hoặc mất prefix

Giả sử URL browser là:

```text
https://app.example.com/portal/orders
```

nhưng proxy bỏ `/portal` trước khi gửi Tomcat:

```text
http://tomcat.internal:8080/orders
```

Nếu ứng dụng trả `Location: /orders/login`, browser sẽ đi tới `https://app.example.com/orders/login`, **bị mất `/portal`**. Nếu proxy lại tự thêm `/portal` khi rewrite `Location` nhưng ứng dụng cũng thêm nó, URL có thể thành `/portal/portal/orders/login`.

Có vài hướng thiết kế:

1. **Giữ nguyên public path khi proxying**, triển khai Context ở cùng path để tránh rewrite.
2. **Cấu hình public context/prefix** ở ứng dụng/framework và chỉ rewrite tại một tầng đã được xác định.
3. Nếu dùng `X-Forwarded-Prefix`, chỉ tin giá trị do proxy được kiểm soát đặt và xác minh framework thực sự hỗ trợ header này.
4. Nếu cần `proxy_redirect` hoặc rewrite `Location` tại Nginx, áp các quy tắc cụ thể, có test, không thay thế hostname/path một cách tổng quát.

Tomcat `RemoteIpValve` không tự bảo đảm xử lý mọi loại `X-Forwarded-Prefix` thành context path công khai. Đây thường là trách nhiệm của kiến trúc route/app/framework tương ứng. Test path với dấu slash, encoded path, query string và canonical redirect.

## 21. Nhiều hostname và virtual host

Một reverse proxy có thể phục vụ:

```text
https://shop.example.com    -> Tomcat Host /shop
https://admin.example.com   -> Tomcat Host /admin
```

Khi đó, gán cố định `proxyName="shop.example.com"` cho **mọi** request trên một Connector có thể tạo redirect sai cho `admin.example.com`. Một cấu hình Nginx đặt `Host app.example.com` cố định cũng chỉ phù hợp cho vhost cụ thể.

Với nhiều domain:

- Tách upstream/Connector khi cần ranh giới riêng.
- Hoặc chuyển một `Host` đã được **proxy validation/allowlist** xác nhận tới Tomcat, dùng RemoteIpValve/virtual Host đúng cách.
- Không biến `$http_host` hoặc header từ client thành absolute redirect khi chưa kiểm tra.
- Kiểm tra Tomcat `Host`/`Engine`/default host, đặc biệt nếu request mang hostname lạ.
- Có chiến lược canonical domain và HTTP→HTTPS riêng cho mỗi hostname được cấp chứng thư.

Đừng để default server nhận hostname tùy ý rồi redirect theo chính hostname attacker cung cấp. Điều này có thể tạo host-header injection hoặc góp phần tạo open redirect/password reset poisoning.

## 22. Nhiều lớp proxy và load balancer

Một request có thể qua nhiều hop:

```mermaid
flowchart LR
    B[Browser HTTPS] --> C[CDN HTTPS]
    C --> L[Cloud LB HTTPS]
    L --> N[Ingress/Nginx HTTP]
    N --> T[Tomcat HTTP]
```

Tầng nào biết HTTPS gốc? Tầng nào tạo `X-Forwarded-Proto`? Nếu mỗi hop lại lấy protocol của **hop trước** rồi ghi đè vào cùng header, Tomcat có thể nhận `http` dù browser dùng HTTPS. Ngược lại, nếu tầng biên giữ header do client giả mạo, container có thể tin HTTPS sai.

Một chính sách đúng cần mô tả:

1. Client chỉ được chạm vào điểm vào public được duyệt.
2. CDN/LB tại trust boundary đầu tiên **xóa header giả** và đặt metadata đã xác minh.
3. Các proxy nội bộ giữ/chuyển metadata gốc theo hợp đồng rõ ràng, không vô tình ghi đè bằng HTTP nội bộ.
4. Tomcat tin danh sách peer cụ thể; không mặc định tin mọi private address.
5. Mỗi hop có log protocol, Host, request ID và trạng thái proxy routing.
6. Nếu TLS được mã hóa lại, phân biệt protocol TLS của hop backend với scheme public.
7. Kiểm thử lặp lại với request đi qua tất cả layer thực, không gọi thẳng Tomcat rồi suy ra hành vi public.

Có thể dùng RFC `Forwarded` hoặc các header `X-Forwarded-*` theo năng lực của từng thành phần; phải chuẩn hóa **một contract** và kiểm tra Tomcat/framework thực sự đang xử lý loại nào. Đừng trộn hai chuỗi header không nhất quán.

## 23. Framework có thể xử lý forwarding lần nữa

Trong một ứng dụng Spring hoặc framework tương tự, có thể tồn tại các cơ chế riêng để hiểu `X-Forwarded-*`/`Forwarded` hoặc dựng URL public. Nếu Tomcat đã chạy `RemoteIpValve` mà framework cũng thêm filter xử lý forwarded headers, có thể xảy ra **double processing**, ví dụ host/port bị ghi đè từ nguồn khác.

Nguyên tắc:

- Xác định lớp chịu trách nhiệm chuẩn hóa scheme/host/port.
- Nếu dùng cấu hình native của container, hãy biết framework có tôn trọng các giá trị request đã được container sửa hay không.
- Nếu dùng framework filter, bảo đảm header chỉ đến từ proxy tin cậy và không gây xử lý lặp.
- Khi debug, log giá trị từ Servlet request API **sau** các lớp xử lý và ghi nhận configuration source.
- Kiểm thử lại khi nâng cấp Spring/Tomcat/Ingress vì giá trị mặc định có thể thay đổi.

Ví dụ Spring Boot có các cơ chế và thuộc tính liên quan forwarded headers tùy phiên bản, nhưng không nên copy một property từ tài liệu bản khác rồi mặc định đã đúng. Mục tiêu là **một URL công khai nhất quán**, không phải càng nhiều lớp rewrite càng tốt.

## 24. Host header injection và open redirect

Một anti-pattern nguy hiểm:

```java
// KHÔNG dùng với Host chưa được kiểm chứng từ client.
String target = "https://" + request.getHeader("Host") + "/login";
response.sendRedirect(target);
```

Nếu attacker kiểm soát `Host` hoặc forwarded host, server có thể phát `Location` trỏ tới domain không mong muốn. Điều này có thể trở thành **open redirect**, làm sai link trong email hoặc góp phần giả mạo luồng xác thực.

Hướng thay thế:

- Dùng public origin cố định theo môi trường hoặc mapping hostname có allowlist.
- Chỉ tiếp nhận `Host` hợp lệ cho virtual host đã cấu hình ở proxy và backend.
- Với tham số `returnUrl`/`next`, ưu tiên path nội bộ dạng một dấu `/` mở đầu, từ chối network-path reference `//...`, scheme lạ và ký tự điều khiển.
- Với redirect sang domain bên ngoài, dùng allowlist đích theo use case và kiểm tra URL sau canonicalization.
- Không nối query string không kiểm soát chứa token/session ID vào redirect hoặc log.

Một header do `RemoteIpValve` đọc từ proxy đáng tin không có nghĩa bản thân hostname đó đã qua **allowlist cho nghiệp vụ**; đây vẫn là hai bước kiểm soát khác nhau.

## 25. HSTS không thay thế metadata HTTPS đúng

HSTS là header trình duyệt dùng để ghi nhớ hostname phải được truy cập qua HTTPS. Có thể cấu hình ở Nginx HTTPS public:

```nginx
add_header Strict-Transport-Security "max-age=31536000" always;
```

HSTS giúp hạn chế các lần truy cập HTTP tương lai sau khi browser đã nhận chính sách qua HTTPS, nhưng:

- Không tự đổi `request.getScheme()` trong Tomcat.
- Không sửa header `Location` sai port/hostname/path.
- Không mã hóa proxy → Tomcat.
- Không bảo đảm mọi client/API consumer tuân thủ HSTS như browser.
- Cần lập kế hoạch trước khi bật `includeSubDomains` hoặc `preload` dài hạn.

Đừng coi bật HSTS là giải pháp cho vòng lặp redirect. Cần sửa nguyên nhân container/proxy không nhất quán về URL public.

## 26. Kiểm tra trực tiếp bằng `curl`

Trong môi trường staging hoặc endpoint bạn quản trị, quan sát status và `Location`:

```bash
# HTTP public phải redirect tới HTTPS đúng hostname/port/path.
curl --silent --show-error --head \
  http://app.example.com/orders

# Kiểm tra redirect do ứng dụng/container trên HTTPS.
curl --silent --show-error --dump-header - --output /dev/null \
  https://app.example.com/orders

# Đi theo chuỗi redirect với giới hạn để phát hiện loop.
curl --silent --show-error --location --max-redirs 5 \
  --output /dev/null \
  --write-out 'final=%{url_effective} status=%{http_code} redirects=%{num_redirects}\n' \
  https://app.example.com/orders/login
```

`HEAD` có thể được ứng dụng xử lý khác `GET`; để kiểm thử redirect của trang HTML thực tế, dùng `GET` và chỉ bỏ body ở client như lệnh `--dump-header` thứ hai. Không dùng `curl --insecure` chỉ để “làm cho test chạy được”; hãy sửa chain/certificate nếu lỗi TLS verification.

Các giá trị cần kiểm tra:

- `Location` chỉ dùng HTTPS và hostname đã được cho phép.
- Không chứa port nội bộ `8080`, `8443` nếu public port là 443.
- Không rơi vào loop khi đi qua vài redirect.
- Path/context root đúng với URL công khai.
- Query string, encoding và session behavior phù hợp.
- Response 3xx từ proxy hay từ ứng dụng được ghi nhận qua request ID/log.

## 27. Endpoint chẩn đoán Servlet trên staging

Có thể tạo một endpoint chỉ dùng trong môi trường test, bảo vệ bằng network/role để xem cách Tomcat hiểu request:

```java
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;

@WebServlet("/internal/request-info")
public class RequestInfoServlet extends HttpServlet {
    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) throws IOException {
        response.setContentType("text/plain;charset=UTF-8");
        response.getWriter().println("scheme=" + request.getScheme());
        response.getWriter().println("secure=" + request.isSecure());
        response.getWriter().println("host=" + request.getServerName());
        response.getWriter().println("port=" + request.getServerPort());
        response.getWriter().println("contextPath=" + request.getContextPath());
        response.getWriter().println("remoteAddr=" + request.getRemoteAddr());
    }
}
```

Kỳ vọng sau khi đi từ browser qua HTTPS proxy:

```text
scheme=https
secure=true
host=app.example.com
port=443
contextPath=/orders
remoteAddr=<địa chỉ được xác minh qua proxy>
```

Giá trị `remoteAddr` là địa chỉ được chính sách proxy xác minh, không phải tự tin mọi chuỗi `X-Forwarded-For`. Không xuất header `Authorization`, `Cookie` hoặc session ID ra endpoint. Gỡ endpoint khi hoàn thành thử nghiệm và không expose nó trên Internet.

## 28. Kiểm thử header spoofing mà không mở rộng rủi ro

Kiểm tra trên **staging có quyền quản trị**, không thực hiện trên production không được phép. Ý tưởng thử nghiệm:

1. Gửi request bình thường qua HTTPS proxy, ghi nhận scheme/host/port từ endpoint chẩn đoán.
2. Gửi thêm header `X-Forwarded-Proto` trái với protocol thực tế; xác minh proxy ghi đè đúng.
3. Gửi một `X-Forwarded-Host` không thuộc allowlist; xác minh request bị từ chối hoặc hostname server vẫn là giá trị được duyệt.
4. Truy cập bằng hostname không được cấu hình; kiểm tra vhost/default server trả kết quả phù hợp, không redirect theo host giả.
5. Thử URL có query string, encoded slash và dấu slash cuối qua các proxy; xác nhận path không bị nhân đôi.
6. Nếu load balancer có nhiều node, xác minh mọi node cho cùng scheme/host/port và không node nào trả `Location` nội bộ.
7. Kiểm tra access log và audit không lưu `JSESSIONID`/token.

Đây là kiểm thử **ranh giới tin cậy và tính nhất quán**. Không cần gửi dữ liệu độc hại hoặc truy cập nội dung của người dùng khác để xác minh cấu hình redirect an toàn.

## 29. Load balancing và redirect từ nhiều Tomcat node

Giả sử có hai instance Tomcat sau load balancer:

```mermaid
flowchart TD
    B[Browser HTTPS] --> LB[Load Balancer TLS termination]
    LB --> A[Tomcat A HTTP :8080]
    LB --> C[Tomcat B HTTP :8080]
    A --> WA[WAR /orders]
    C --> WC[WAR /orders]
```

Nếu node A được cấu hình `proxyName="app.example.com"` nhưng node B quên cấu hình, người dùng có thể thấy lỗi redirect **lúc có lúc không** tùy node xử lý. Cần chuẩn hóa:

- Connector và `RemoteIpValve` trên mọi node.
- Host/context path và phiên bản ứng dụng.
- Header mà LB gửi xuống mỗi backend.
- Scheme/port public được áp thống nhất.
- Health check và readiness để loại node cấu hình sai khỏi pool.
- Session affinity/replication nếu ứng dụng phụ thuộc `HttpSession`.

Sticky session chỉ giúp request có phiên có xu hướng đến cùng node; nó **không chữa** redirect sai ở node đó. Redirect tới hostname nội bộ hoặc đổi sang một host khác còn có thể làm sai cookie `Domain`/`Path` và routing affinity.

## 30. Troubleshooting: bảng triệu chứng

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| `Location: http://...` dù browser vào HTTPS | Tomcat thấy protocol backend HTTP | `RemoteIpValve`, `X-Forwarded-Proto`, `isSecure()` |
| `Location` chứa `:8080`/`:8443` | Tomcat dùng port backend hoặc `redirectPort` không phù hợp | `getServerPort()`, `proxyPort`, `httpsServerPort`, security constraint |
| Redirect lặp vô hạn | Tomcat cho rằng public request vẫn HTTP | Chuỗi `Location`, proxy policy, `isSecure()` |
| Redirect sang `tomcat-01.internal` | Host nội bộ được dùng khi dựng absolute URL | `Host` forwarding, `proxyName`, public base URL |
| Redirect bị mất `/portal` | Proxy rewrite prefix nhưng app không biết public base path | Context path, proxy route, Location rewrite |
| URL thành `/portal/portal/...` | Proxy và app đều thêm prefix | Kiểm tra chính xác một nơi chịu trách nhiệm rewrite |
| `redirect_uri_mismatch` OIDC | Callback scheme/host/port sai | URI đăng ký tại IdP, trusted proxy, base URL |
| Login xong mất phiên | Cookie `Secure`/`SameSite`/`Path` sai hoặc chuyển host | Browser DevTools, `Set-Cookie` và redirect chain |
| Thỉnh thoảng lỗi tùy node | LB đưa tới node có cấu hình Connector/Valve khác | Node ID, deploy config và access log |
| Header giả thay được redirect | Proxy tin `Host`/`X-Forwarded-Host` từ client | Edge normalization, allowlist và network trust |
| Truy cập trực tiếp backend vẫn báo secure | Connector gán `secure=true` cố định nhưng backend public | Bind địa chỉ, firewall, topology và ACL |
| HSTS bật nhưng vẫn redirect sai | HSTS không sửa `Location`/container metadata | Kiểm tra scheme/port thực tế tại Tomcat |
| `curl -I` ổn nhưng browser vẫn lỗi | HEAD/GET/POST hoặc OAuth callback khác đường xử lý | Test đúng method, cookie và query string |
| App tạo redirect đúng nhưng proxy sửa sai | Quy tắc rewrite `Location` ở proxy | Nginx `proxy_redirect`/gateway rewrite config |

Khi debug, ghi lại timestamp, node, public hostname, URL ban đầu, các response 3xx và build ID. Đừng chỉ dựa vào log một tầng; hãy truy lần lượt qua **client → edge → proxy → Tomcat → application**.

## 31. Kế hoạch chỉnh sửa an toàn trong production

Một quy trình thay đổi có kiểm soát:

1. **Đo baseline:** ghi nhận số redirect, 4xx, lỗi OIDC, tỷ lệ login thất bại và p95 latency.
2. **Chụp cấu hình không chứa secret:** ghi lại Connector, Host/Valve, proxy headers, public routes và phiên bản phần mềm.
3. **Chọn nguồn chuẩn:** quyết định proxy hay một lớp trusted request transformation chịu trách nhiệm scheme/host/port.
4. **Sửa trong staging:** kiểm thử cả slash redirect, Servlet redirect, login/logout, OAuth callback và nhiều hostname.
5. **Thử spoofing/unknown Host** để xác nhận không mở lỗ hổng Host injection.
6. **Rollout theo node:** rút node khỏi load balancer, áp config, restart/reload component cần thiết, kiểm tra health rồi đưa trở lại.
7. **Theo dõi:** kiểm tra redirect chain, 302/307/308, lỗi session và TLS sau rollout.
8. **Rollback:** giữ bản config đã được xác nhận, tránh cache redirect vĩnh viễn quá sớm khi mới thay domain/path.
9. **Chuẩn hóa:** đưa cấu hình vào IaC/config management để các node không lệch nhau.

Cập nhật `server.xml`/Valve có thể yêu cầu restart phần tương ứng theo cách Tomcat áp cấu hình; không mặc định một Servlet reload sẽ nạp lại cấu hình Connector/Engine. Khi thay Nginx, kiểm tra syntax, reload theo quy trình và giữ khả năng phục hồi cấu hình cũ.

## 32. Lab: tái hiện redirect loop và sửa đúng lớp

**Mục tiêu:** quan sát sự khác biệt giữa HTTP backend và HTTPS public, sau đó sửa bằng một cấu hình tin cậy.

1. Dựng Tomcat staging với WAR `/orders` có endpoint `/login` và `/internal/request-info`, không dùng dữ liệu thật.
2. Đưa Nginx HTTPS `443` lên trước Tomcat HTTP `8080`; chỉ cho Tomcat nhận loopback.
3. Tạm thời chưa cấu hình `RemoteIpValve`; xem `scheme`/`secure`/`port` trên endpoint test.
4. Truy cập `/orders` thiếu slash và một endpoint có `sendRedirect`; ghi lại `Location` nếu bị sai.
5. Dùng security constraint `CONFIDENTIAL` trong một ứng dụng lab nếu cần quan sát vòng lặp HTTP↔HTTPS; **không thay đổi ứng dụng production**.
6. Cấu hình Nginx ghi đè `X-Forwarded-Proto: https` và `Host` public; bật `RemoteIpValve` chỉ tin loopback.
7. Lặp lại các request, xác minh `scheme=https`, `secure=true`, port 443, hostname public và `Location` đúng.
8. Kiểm tra HTTP→HTTPS tại proxy và xác nhận chuỗi redirect có số bước hữu hạn.
9. Gửi header spoof trong mạng staging, xác nhận proxy không cho phép client thay đổi trusted scheme/host.
10. Nếu có hai Tomcat node, bật/tắt node lần lượt để kiểm tra kết quả giống nhau.
11. Gỡ endpoint diagnostics, dọn cấu hình lab và lưu các assertion hợp lệ thành regression tests.

Lưu ý: có thể không tái hiện được lỗi chỉ bằng một `sendRedirect` nếu container trả `Location` tương đối; dùng nhiều đường như context-root redirect, security constraint và absolute URL do framework tạo để xác minh đầy đủ.

## 33. Checklist production

- [ ] Có sơ đồ chính xác điểm kết thúc TLS và mọi hop từ browser tới Tomcat.
- [ ] Nginx/LB ép HTTP→HTTPS trên public hostname được duyệt.
- [ ] Tomcat backend chỉ nhận traffic từ proxy tin cậy, không cho bypass.
- [ ] Proxy loại bỏ/ghi đè forwarded headers giả mạo từ client.
- [ ] `RemoteIpValve` hoặc Connector metadata được chọn nhất quán; không double processing.
- [ ] `getScheme()` và `isSecure()` đúng khi browser dùng HTTPS.
- [ ] `getServerName()` và `getServerPort()` phản ánh host/port public, không lộ backend.
- [ ] `Location` từ container, Servlet và framework có URL đúng.
- [ ] `redirectPort`/`CONFIDENTIAL` không tạo redirect loop sau proxy offloading.
- [ ] Đã kiểm tra `/context` và `/context/`, đường login/logout và deep link.
- [ ] Nếu proxy rewrite prefix, redirect chỉ thêm/bỏ prefix tại một nơi có kiểm soát.
- [ ] Absolute URL dùng public base URL hoặc trusted host mapping, không tin host chưa kiểm chứng.
- [ ] OAuth/OIDC callback `redirect_uri` đúng với đăng ký và cookie đi theo redirect.
- [ ] Cookie `JSESSIONID` có `Secure`/`HttpOnly`/`SameSite`/`Path` phù hợp.
- [ ] Dùng mã 303 khi thích hợp cho Post/Redirect/Get; chọn 307/308 có chủ đích.
- [ ] HSTS được áp tại HTTPS endpoint với chính sách domain rõ ràng.
- [ ] Cả nhiều hostname, nhiều node và nhiều proxy hop đều cho kết quả nhất quán.
- [ ] Không có Host header injection hoặc redirect theo target chưa được phép.
- [ ] Có test theo dõi 3xx, `Location`, loop, lỗi login và health sau release.
- [ ] Cấu hình và bài test được lưu trong quy trình phát hành, có rollback.

## 34. Câu hỏi tự kiểm tra

1. Vì sao browser truy cập HTTPS nhưng Tomcat lại có thể thấy `request.getScheme()="http"`?
2. Header `Location` được tạo sai scheme hoặc port ảnh hưởng người dùng ra sao?
3. Tầng nào nên chịu trách nhiệm HTTP→HTTPS cho một public endpoint ở sau Nginx?
4. `RemoteIpValve` sử dụng những header nào để hiểu protocol/IP từ proxy?
5. Vì sao cần giới hạn `internalProxies` và không tin `X-Forwarded-Proto` của client?
6. Phân biệt `proxyName`, `proxyPort`, `scheme`, `secure` với `redirectPort`.
7. Giải thích nguyên nhân vòng lặp HTTPS→proxy→HTTP Tomcat→HTTPS redirect.
8. Vì sao Tomcat có thể redirect `/orders` sang `/orders/` ngay cả khi Servlet không gọi `sendRedirect`?
9. Khi nào relative `Location` hữu ích, và khi nào cần public absolute URL?
10. Vì sao `//evil.example` nguy hiểm nếu được dùng trực tiếp làm redirect target?
11. Cách chọn 303 sau POST khác 307/308 như thế nào?
12. Vì sao OAuth/OIDC thường phát hiện sai scheme/port qua `redirect_uri_mismatch`?
13. Proxy đổi `/portal/orders` thành `/orders`: phải xử lý redirect path thế nào?
14. Nếu hệ thống có CDN → LB → Ingress → Tomcat, ai chịu trách nhiệm bảo vệ forwarded headers?
15. Làm sao kiểm thử mọi node cân bằng tải có cùng kết quả redirect?
16. Tại sao HSTS và cookie `Secure` không tự sửa redirect loop hoặc backend plaintext?

## 35. Kết luận

Khi TLS kết thúc tại reverse proxy, **URL public là HTTPS nhưng Connector Tomcat có thể đang nhận HTTP**. Nếu scheme, hostname, port và path của request không được chuẩn hóa đúng, Tomcat hoặc ứng dụng có thể sinh `Location` sai, gây lộ port nội bộ, redirect loop, lỗi OAuth và mất session. Giải pháp bền vững là **chọn một tầng public để thực thi HTTPS**, giới hạn kết nối backend, cho Tomcat nhận metadata từ **proxy tin cậy** qua `RemoteIpValve` hoặc cấu hình Connector cố định khi phù hợp, và quản lý host/path theo nguồn cấu hình được kiểm chứng. Sau đó phải kiểm thử redirect container, Servlet, framework, callback và nhiều node trên chính đường HTTPS của người dùng. Một redirect đúng không chỉ là mã 302, mà là **một URL đích an toàn, nhất quán và hoạt động chính xác qua mọi tầng proxy**.

