# Đặt reverse proxy và kiểm chứng scheme, địa chỉ IP, redirect

Khi đặt Apache Tomcat phía sau reverse proxy, ứng dụng thường nhận kết nối từ địa chỉ IP của proxy và thấy giao thức nội bộ là HTTP, dù người dùng truy cập bằng HTTPS. Nếu proxy không truyền đúng thông tin của request gốc, Tomcat và framework có thể tạo URL sai, redirect về HTTP, đặt cookie thiếu thuộc tính Secure hoặc ghi nhận địa chỉ client là IP của proxy.

Bài thực hành này dựng Nginx làm reverse proxy trước Tomcat, cấu hình các forwarded header theo ranh giới tin cậy, bật xử lý header ở Tomcat hoặc Spring Boot, rồi kiểm chứng scheme, địa chỉ IP, host, port và redirect. Bài cũng hướng dẫn kiểm tra header giả mạo, redirect loop, cookie và các tình huống nhiều tầng proxy.

## 1. Mục tiêu thực hành

Sau khi hoàn thành, người học có thể:

- Giải thích vì sao Tomcat nhìn thấy HTTP và IP của proxy trong mô hình TLS termination.
- Cấu hình reverse proxy chuyển tiếp request tới Tomcat.
- Truyền X-Forwarded-For, X-Forwarded-Proto, X-Forwarded-Host và X-Forwarded-Port đúng cách.
- Cấu hình RemoteIpValve hoặc cơ chế forwarded-header của Spring Boot.
- Chỉ định chính xác proxy nào được tin cậy.
- Kiểm tra request.getScheme(), isSecure(), getServerName(), getServerPort() và getRemoteAddr().
- Xác minh header Location, redirect HTTP sang HTTPS và cookie bảo mật.
- Phát hiện lỗi giả mạo forwarded header, redirect loop, sai host và sai địa chỉ IP.
- Thu thập bằng chứng từ curl, access log và log ứng dụng.

Mô hình chính trong bài là Nginx kết thúc TLS ở cổng 443 rồi chuyển HTTP nội bộ tới Tomcat ở cổng 8080. Nếu hệ thống có CDN, load balancer hoặc ingress phía trước Nginx, cần điều chỉnh chuỗi tin cậy theo đúng kiến trúc thực tế.

## 2. Hiểu đúng đường đi của request

Trong triển khai reverse proxy, một request có thể đi qua các bước:

~~~~mermaid
flowchart LR
    C[Trình duyệt / Client] -->|HTTPS :443| N[Nginx reverse proxy]
    N -->|HTTP nội bộ :8080| T[Tomcat Connector]
    T --> F[Filter / Servlet]
    F --> A[Ứng dụng Java]
    A -->|Response| T
    T --> N
    N -->|HTTPS| C
~~~~

Client tạo kết nối TLS tới Nginx. Nginx giải mã TLS, sau đó mở kết nối HTTP riêng tới Tomcat. Vì vậy, nếu không có xử lý forwarded header:

- Tomcat thấy request.getScheme() là http.
- request.isSecure() trả về false.
- request.getServerPort() có thể trả về 8080.
- request.getRemoteAddr() thường là IP của Nginx.
- URL tuyệt đối được ứng dụng tạo ra có thể chứa http:// hoặc port nội bộ.
- Redirect và cookie có thể không phản ánh giao thức public.

Điều này không có nghĩa cấu hình TLS public bị hỏng. Nó cho thấy Tomcat chỉ biết thông tin của hop kết nối trực tiếp. Reverse proxy cần truyền thông tin request gốc và Tomcat cần được cấu hình để chỉ tin các header đó khi request đến từ proxy hợp lệ.

## 3. Phân biệt các địa chỉ và giao thức

| Giá trị | Ý nghĩa | Ví dụ trong bài |
|---|---|---|
| Client IP | Địa chỉ client được xác định ở ranh giới proxy tin cậy | 203.0.113.25 |
| Proxy IP | Địa chỉ Nginx mà Tomcat kết nối trực tiếp | 10.20.0.10 |
| Public scheme | Giao thức client dùng để truy cập | https |
| Upstream scheme | Giao thức Nginx dùng tới Tomcat | http |
| Public host | Host mà người dùng truy cập | app.example.com |
| Upstream port | Cổng Tomcat nội bộ | 8080 |
| Public port | Cổng người dùng truy cập | 443 |

Không được nhầm địa chỉ peer trực tiếp với client IP. Nếu Tomcat nhận request từ Nginx, socket peer là Nginx. RemoteIpValve có thể thay đổi remote address mà Servlet API nhìn thấy sau khi xác thực chuỗi proxy.

Các forwarded header là metadata do proxy truyền. Chúng không tự được xác thực bằng mật mã. Nếu client có thể gọi trực tiếp Tomcat hoặc tự gửi header giả mạo tới một proxy không làm sạch header, ứng dụng có thể tin sai scheme, host hoặc IP.

## 4. Chuẩn bị môi trường lab

Ví dụ giả định:

| Thành phần | Giá trị |
|---|---|
| Host public | app.example.com |
| Nginx | 10.20.0.10 |
| Tomcat | 10.20.0.20:8080 |
| Connector Tomcat | HTTP, chỉ truy cập từ mạng nội bộ |
| Nginx public | HTTPS cổng 443, HTTP cổng 80 |
| Context path | /demo |

Điều chỉnh hostname, IP, cổng, đường dẫn chứng chỉ và tên service theo môi trường của bạn.

Yêu cầu:

- Có một ứng dụng Java đã deploy vào Tomcat.
- Có quyền cấu hình Nginx.
- Có quyền cấu hình Tomcat hoặc Spring Boot.
- Có DNS hoặc file hosts trỏ app.example.com tới địa chỉ Nginx.
- Có chứng chỉ TLS hợp lệ cho hostname public.
- Tomcat không bị mở trực tiếp ra Internet.

Đối với lab local, có thể dùng hostname trong file hosts và chứng chỉ của CA phát triển. Khi kiểm tra bằng curl, ưu tiên cấu hình CA tin cậy; chỉ dùng chế độ bỏ xác minh chứng chỉ trong một phép thử có chủ đích để chẩn đoán TLS, không dùng nó làm cấu hình vận hành.

## 5. Cấu hình Nginx làm reverse proxy

### 5.1. Khai báo upstream và HTTP redirect

Ví dụ cấu hình Nginx:

~~~~nginx
upstream tomcat_backend {
    server 10.20.0.20:8080;
    keepalive 32;
}

server {
    listen 80;
    server_name app.example.com;

    return 308 https://app.example.com$request_uri;
}
~~~~

Nginx chuyển request HTTP sang HTTPS bằng mã 308. Mã này giữ nguyên method và body khi client tuân thủ semantics của redirect 308. Với các ứng dụng có POST hoặc upload, hãy kiểm tra client có xử lý redirect đúng hay không.

Sử dụng hostname cố định trong return giúp tránh đưa một Host header tùy ý do client gửi vào địa chỉ redirect. Nếu phục vụ nhiều hostname, định nghĩa từng server_name và chính sách redirect tương ứng; không phản chiếu host chưa được xác thực.

### 5.2. Cấu hình virtual host HTTPS

~~~~nginx
server {
    listen 443 ssl;
    server_name app.example.com;

    ssl_certificate     /etc/nginx/tls/app.example.com.crt;
    ssl_certificate_key /etc/nginx/tls/app.example.com.key;

    access_log /var/log/nginx/app_access.log;
    error_log  /var/log/nginx/app_error.log warn;

    location / {
        proxy_pass http://tomcat_backend;

        proxy_http_version 1.1;
        proxy_set_header Connection "";

        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;

        # Nginx là proxy đầu tiên tiếp xúc trực tiếp với client.
        # Ghi đè X-Forwarded-For bằng peer IP đã quan sát tại Nginx.
        proxy_set_header X-Forwarded-For $remote_addr;

        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-Host $host;
        proxy_set_header X-Forwarded-Port $server_port;

        proxy_connect_timeout 3s;
        proxy_send_timeout 30s;
        proxy_read_timeout 30s;
    }
}
~~~~

Các chỉ thị quan trọng:

- proxy_pass: chuyển request tới Tomcat.
- Host: giữ hostname public mà ứng dụng cần dùng.
- X-Real-IP: chuyển IP client mà Nginx nhìn thấy.
- X-Forwarded-For: chuyển địa chỉ client để Tomcat xử lý.
- X-Forwarded-Proto: cho biết client dùng HTTP hay HTTPS.
- X-Forwarded-Host: cho biết host public.
- X-Forwarded-Port: cho biết cổng public.
- proxy_http_version và Connection: cấu hình kết nối upstream có thể tái sử dụng.

Trong ví dụ này Nginx đứng ở edge và nhận kết nối trực tiếp từ client, do đó dùng $remote_addr để ghi đè X-Forwarded-For. Không dùng $proxy_add_x_forwarded_for ở edge nếu chưa xác thực header X-Forwarded-For do client gửi; biến này nối giá trị header đầu vào với địa chỉ peer, nên có thể giữ lại một phần chuỗi giả mạo.

Nếu Nginx nằm sau một load balancer tin cậy, cách lấy client IP sẽ khác. Chỉ khai báo các địa chỉ hoặc CIDR của load balancer bằng set_real_ip_from, chọn đúng real_ip_header và cân nhắc real_ip_recursive. Sau khi Nginx đã xác thực và chuẩn hóa địa chỉ client, mới quyết định cách chuyển chuỗi X-Forwarded-For tới Tomcat. Không tin mọi hop trong header chỉ vì request đến từ một địa chỉ nội bộ.

### 5.3. Kiểm tra và nạp cấu hình Nginx

Trên Linux:

~~~~bash
sudo nginx -t
sudo systemctl reload nginx
~~~~

Chỉ reload khi cấu hình hợp lệ. Sau đó kiểm tra access log và error log. Nếu Nginx chạy trong container, dùng cơ chế kiểm tra và reload phù hợp với image/service đang triển khai.

Nếu Nginx có nhiều virtual host, kiểm tra server_name, default server và TLS certificate. Một request tới hostname khác có thể rơi vào virtual host mặc định và tạo redirect hoặc response không mong muốn.

## 6. Cấu hình Tomcat RemoteIpValve

RemoteIpValve là cơ chế của Tomcat để xử lý thông tin địa chỉ client, scheme và port từ reverse proxy. Valve phải biết proxy nào được tin cậy. Khi request tới từ một proxy thuộc dải tin cậy, Valve mới dùng forwarded header để điều chỉnh thông tin mà ứng dụng Servlet nhìn thấy.

### 6.1. Cấu hình cho Tomcat độc lập

Ví dụ đặt Valve trong Host hoặc Engine phù hợp ở conf/server.xml:

~~~~xml
<Valve className="org.apache.catalina.valves.RemoteIpValve"
       internalProxies="10\.20\.0\.10"
       remoteIpHeader="x-forwarded-for"
       protocolHeader="x-forwarded-proto"
       hostHeader="x-forwarded-host"
       portHeader="x-forwarded-port" />
~~~~

Biểu thức internalProxies trong ví dụ khớp địa chỉ Nginx 10.20.0.10. Đây là ví dụ cho lab; thay bằng địa chỉ hoặc dải CIDR đã chuyển thành regex phù hợp với mạng thực tế. Không đặt biểu thức khớp mọi IP.

Các thuộc tính:

- internalProxies: biểu thức nhận diện proxy nội bộ được tin cậy.
- remoteIpHeader: header mang chuỗi địa chỉ IP client và proxy.
- protocolHeader: header mang scheme public, thường là X-Forwarded-Proto.
- hostHeader: header mang host public.
- portHeader: header mang port public.

Tomcat RemoteIpValve còn hỗ trợ trustedProxies để mô tả các proxy tin cậy theo chuỗi. Nếu có nhiều tầng, phải xác định thứ tự và dải địa chỉ từng tầng. Đừng chỉ thêm tất cả subnet nội bộ vào danh sách tin cậy một cách tùy tiện; một máy nội bộ không phải lúc nào cũng là reverse proxy được phép quyết định danh tính client.

### 6.2. Giới hạn truy cập trực tiếp tới Connector

Nếu Tomcat chỉ phục vụ traffic qua Nginx, firewall hoặc network policy nên chỉ cho Nginx kết nối tới cổng 8080. Ví dụ quy tắc mạng khái quát:

~~~~text
ALLOW 10.20.0.10 -> 10.20.0.20:8080
DENY  other sources -> 10.20.0.20:8080
~~~~

Cú pháp thực tế phụ thuộc firewall, security group hoặc nền tảng container. Hạn chế truy cập trực tiếp giúp giảm nguy cơ người dùng bỏ qua proxy rồi gửi forwarded header giả mạo tới Tomcat.

Không dựa riêng vào internalProxies để bảo vệ cổng. Cần kiểm soát đường mạng và xác minh proxy gửi header đã được làm sạch.

## 7. Cấu hình forwarded header với Spring Boot embedded Tomcat

Với Spring Boot, có thể dùng cơ chế native của container hoặc cơ chế framework. Hãy chọn một cách nhất quán cho ứng dụng và kiểm tra hành vi theo phiên bản Spring Boot đang sử dụng.

### 7.1. Native strategy

Trong application.properties:

~~~~properties
server.forward-headers-strategy=native
server.tomcat.remoteip.remote-ip-header=x-forwarded-for
server.tomcat.remoteip.protocol-header=x-forwarded-proto
server.tomcat.remoteip.host-header=x-forwarded-host
server.tomcat.remoteip.port-header=x-forwarded-port
server.tomcat.remoteip.internal-proxies=10\.20\.0\.10
~~~~

Native strategy dùng khả năng xử lý forwarded header của web server, với Tomcat là RemoteIpValve. Tên property và khả năng cấu hình chi tiết cần được kiểm tra theo phiên bản Spring Boot cụ thể. Không giả định một property của phiên bản mới có mặt trong mọi phiên bản cũ.

Khi Spring Boot tự cấu hình RemoteIpValve, tránh đăng ký thêm một RemoteIpValve khác với cùng chức năng trong customizer hoặc cấu hình server. Hai lớp xử lý cùng một header có thể làm thay đổi IP, scheme hoặc port nhiều lần.

### 7.2. Framework strategy

Một số ứng dụng chọn:

~~~~properties
server.forward-headers-strategy=framework
~~~~

Framework strategy sử dụng cơ chế như ForwardedHeaderFilter để diễn giải forwarded header ở tầng framework. Cơ chế này có thể cập nhật các giá trị request mà Spring nhìn thấy, nhưng không tự xác thực proxy nguồn. Firewall và cấu hình proxy vẫn phải đảm bảo chỉ proxy tin cậy mới gửi được header mà ứng dụng chấp nhận.

Không bật đồng thời nhiều cơ chế xử lý forwarded header nếu chưa xác định rõ thứ tự và trách nhiệm của từng cơ chế. Chọn native hoặc framework theo hướng dẫn của phiên bản Spring Boot, sau đó kiểm tra các giá trị Servlet API và URL được framework tạo ra.

### 7.3. Khi nào dùng cấu hình server.xml?

Nếu dùng Tomcat độc lập, cấu hình RemoteIpValve trong server.xml là cách trực tiếp. Nếu dùng Spring Boot embedded Tomcat, ưu tiên cơ chế cấu hình mà Spring Boot hỗ trợ cho phiên bản đang chạy. Nếu cần custom Valve, hãy đăng ký có chủ đích qua TomcatServletWebServerFactory và xác minh không trùng với Valve tự động.

## 8. Viết endpoint chẩn đoán trong môi trường lab

Để kiểm chứng, tạo endpoint chỉ bật trong profile staging hoặc lab. Không để endpoint hiển thị thông tin hạ tầng nội bộ trên Internet production.

Ví dụ Servlet dùng Jackson để serialize JSON:

~~~~java
@WebServlet("/_diag/request")
public class RequestDiagnosticServlet extends HttpServlet {

    private final ObjectMapper objectMapper = new ObjectMapper();

    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response) throws IOException {

        response.setContentType("application/json");
        response.setCharacterEncoding("UTF-8");
        response.setHeader("Cache-Control", "no-store");

        Map<String, Object> result = new LinkedHashMap<>();
        result.put("scheme", request.getScheme());
        result.put("secure", request.isSecure());
        result.put("serverName", request.getServerName());
        result.put("serverPort", request.getServerPort());
        result.put("remoteAddr", request.getRemoteAddr());
        result.put("requestURI", request.getRequestURI());

        response.getWriter().write(objectMapper.writeValueAsString(result));
    }
}
~~~~

Ví dụ cần có Jackson trên classpath và các import Servlet/Jackson/Java Collections phù hợp với ứng dụng. Trong Spring Boot, có thể viết một controller staging tương đương và dùng HttpServletRequest để đọc các thuộc tính.

Nếu đăng ký Servlet bằng annotation trong Spring Boot, bật quét Servlet component theo cơ chế của phiên bản Spring Boot đang dùng, hoặc đăng ký Servlet qua ServletRegistrationBean. Với Tomcat độc lập, xác minh annotation scanning được bật hoặc khai báo Servlet trong web.xml. Không để endpoint chẩn đoán này được đăng ký trong profile production.

Endpoint này không in toàn bộ forwarded header. Mục tiêu là quan sát kết quả sau khi container/framework xử lý, không phát tán giá trị đầu vào có thể bị giả mạo.

Kết quả mong đợi khi client truy cập HTTPS qua Nginx:

~~~~json
{
  "scheme": "https",
  "secure": true,
  "serverName": "app.example.com",
  "serverPort": 443,
  "remoteAddr": "203.0.113.25",
  "requestURI": "/_diag/request"
}
~~~~

Các giá trị ví dụ giả định client có IP 203.0.113.25, Nginx có IP 10.20.0.10, Tomcat nghe HTTP ở cổng 8080. remoteAddr là địa chỉ client sau xử lý forwarded header; địa chỉ socket peer thực tế ở tầng mạng của Tomcat vẫn là Nginx.

## 9. Kiểm chứng scheme và địa chỉ IP bằng curl

### 9.1. Kiểm tra redirect HTTP sang HTTPS

~~~~bash
curl -sS -D - -o /dev/null \
  http://app.example.com/_diag/request
~~~~

Kết quả mong đợi có status 308 và header:

~~~~http
HTTP/1.1 308 Permanent Redirect
Location: https://app.example.com/_diag/request
~~~~

Nếu Nginx dùng HTTP/2 hoặc một phiên bản HTTP khác, dòng status có thể khác về version protocol; điều cần kiểm tra là mã redirect và URL đích.

### 9.2. Kiểm tra request HTTPS

~~~~bash
curl -sS -D - \
  https://app.example.com/_diag/request
~~~~

Kết quả JSON cần cho thấy:

- scheme là https.
- secure là true.
- serverName là hostname public.
- serverPort là 443.
- remoteAddr là client IP đã được proxy xác thực.

Nếu scheme là http, kiểm tra X-Forwarded-Proto, cơ chế xử lý header ở Tomcat/Spring Boot và proxy có gửi đúng header không. Nếu serverPort là 8080, kiểm tra X-Forwarded-Port và cấu hình portHeader. Nếu serverName là hostname nội bộ, kiểm tra Host, X-Forwarded-Host và hostHeader.

### 9.3. Kiểm tra hostname và chứng chỉ khi DNS chưa cập nhật

Có thể kiểm tra Nginx bằng --resolve, đồng thời vẫn giữ hostname URL để curl xác minh chứng chỉ theo hostname:

~~~~bash
curl -sS -D - \
  --resolve app.example.com:443:203.0.113.10 \
  https://app.example.com/_diag/request
~~~~

Thay 203.0.113.10 bằng IP Nginx lab. Cách này hữu ích khi DNS chưa trỏ tới máy thử nghiệm nhưng chứng chỉ và virtual host vẫn dùng hostname public.

### 9.4. Kiểm tra header giả mạo

Gửi header giả mạo từ client:

~~~~bash
curl -sS \
  -H 'X-Forwarded-For: 198.51.100.77' \
  -H 'X-Forwarded-Proto: http' \
  -H 'X-Forwarded-Host: attacker.example' \
  -H 'X-Forwarded-Port: 81' \
  https://app.example.com/_diag/request
~~~~

Với cấu hình Nginx edge trong bài, Nginx ghi đè các header này bằng giá trị nó xác định. Kết quả phải vẫn cho thấy scheme https, host app.example.com, port 443 và remoteAddr là IP client thực tế mà Nginx nhìn thấy. Giá trị 198.51.100.77 không được xuất hiện như client IP được tin cậy.

Nếu endpoint trả về giá trị giả mạo, dừng rollout và kiểm tra Nginx có thực sự dùng đúng virtual host không, các header có bị chuyển tiếp nguyên trạng không, Tomcat có thể được truy cập trực tiếp không và cơ chế forwarded-header có tin mọi nguồn hay không.

## 10. Kiểm chứng redirect do ứng dụng tạo

Một ứng dụng có thể tạo redirect sau đăng nhập, hết session hoặc khi truy cập endpoint cần HTTPS. Redirect thường được trả qua header Location.

Ví dụ request:

~~~~bash
curl -sS -D - -o /dev/null \
  https://app.example.com/demo/private
~~~~

Kiểm tra:

- Status là 301, 302, 303, 307 hoặc 308 theo chủ đích.
- Location dùng https://app.example.com/... nếu là absolute URL.
- Không lộ hostname nội bộ như tomcat.internal.
- Không lộ port nội bộ 8080.
- Không tạo vòng lặp HTTP → HTTPS → HTTP.
- Path và context path /demo được giữ đúng.

Redirect có thể là URL tương đối, ví dụ /demo/login; trường hợp đó trình duyệt giữ origin hiện tại. Redirect tuyệt đối phải dùng scheme, host và port public. Nếu framework tạo absolute URL từ HttpServletRequest, forwarded header phải được diễn giải trước khi ứng dụng xây dựng URL.

Không tự động sửa mọi Location bằng proxy_redirect để che lỗi. Trước tiên hãy sửa cách ứng dụng nhận diện external origin. proxy_redirect chỉ nên dùng khi có lý do rõ ràng để viết lại URL upstream và đã có test cho mọi loại redirect.

### 10.1. Redirect loop thường do đâu?

Một vòng lặp thường gặp:

1. Client truy cập HTTPS tới Nginx.
2. Nginx chuyển HTTP tới Tomcat.
3. Ứng dụng không biết request gốc là HTTPS, nên redirect sang HTTPS.
4. Client lại truy cập HTTPS tới Nginx.
5. Ứng dụng tiếp tục nghĩ request là HTTP và redirect lần nữa.

Kiểm tra X-Forwarded-Proto, protocolHeader hoặc server.forward-headers-strategy. Đảm bảo proxy gửi https và container/framework xử lý header từ proxy tin cậy.

Một vòng lặp khác có thể xuất hiện khi ứng dụng tạo URL với hostname nội bộ, hoặc khi proxy và ứng dụng cùng thực hiện redirect theo các quy tắc xung đột. Đọc chuỗi Location qua nhiều lần chuyển hướng bằng:

~~~~bash
curl -sS -L -v -o /dev/null \
  https://app.example.com/demo/private
~~~~

Nếu nghi có vòng lặp, giới hạn số lần redirect:

~~~~bash
curl -sS -L --max-redirs 5 -v -o /dev/null \
  https://app.example.com/demo/private
~~~~

### 10.2. Context path và redirect

Nếu ứng dụng được deploy dưới context /demo, kiểm tra URL sau đăng nhập, logout, error page và redirect do controller tạo. Nginx có thể giữ nguyên URI hoặc thay đổi URI tùy cách viết proxy_pass và location. Một dấu / cuối hoặc thiếu context path có thể khiến request đi sai endpoint.

Không giả định proxy_pass http://tomcat_backend; và proxy_pass http://tomcat_backend/; có cùng cách xử lý URI. Kiểm tra quy tắc thay thế URI của Nginx khi dùng location prefix và dấu slash.

## 11. Kiểm tra cookie Secure, HttpOnly và SameSite

Ứng dụng có thể đặt cookie session như JSESSIONID. Khi Tomcat nghĩ request là HTTP, một số cấu hình ứng dụng hoặc framework có thể không đặt thuộc tính Secure như mong đợi.

Gửi request và xem header:

~~~~bash
curl -sS -D - -o /dev/null \
  https://app.example.com/demo/
~~~~

Kiểm tra Set-Cookie:

- Secure nếu cookie chỉ được gửi qua HTTPS.
- HttpOnly cho cookie session không cần JavaScript đọc.
- SameSite theo yêu cầu luồng đăng nhập và cross-site.
- Path phù hợp context path.
- Domain chỉ được đặt khi thực sự cần chia sẻ cookie giữa các subdomain.

Không thêm Domain rộng hoặc hạ SameSite chỉ để chữa lỗi đăng nhập trước khi hiểu luồng OAuth/SAML hoặc cross-site. Cookie Secure cần được kiểm tra cùng request.isSecure() và cấu hình session của ứng dụng.

## 12. Kiểm tra access log và log ứng dụng

### 12.1. Nginx access log

Có thể dùng log format chứa request ID, client address, status, upstream và thời gian:

~~~~nginx
log_format proxy_diag
    '$time_iso8601 request_id=$request_id '
    'client=$remote_addr host=$host scheme=$scheme '
    'status=$status upstream=$upstream_addr '
    'upstream_status=$upstream_status '
    'request_time=$request_time '
    'upstream_time=$upstream_response_time';

access_log /var/log/nginx/proxy_diag.log proxy_diag;
~~~~

Không ghi cookie, Authorization hoặc query string nhạy cảm. Nginx $scheme phản ánh giao thức của kết nối tới Nginx. Nếu TLS được kết thúc ở load balancer trước Nginx, $scheme có thể là http dù client dùng HTTPS; khi đó cần mô hình tin cậy khác.

### 12.2. Tomcat AccessLogValve

Ví dụ access log cho Tomcat:

~~~~xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="localhost_access_log"
       suffix=".txt"
       pattern='%a %t "%r" %s %D "%{X-Request-ID}i" "%{X-Forwarded-Proto}i" "%{X-Forwarded-Host}i" "%I"' />
~~~~

Trong cấu hình đã có RemoteIpValve, %a có thể phản ánh địa chỉ client sau khi Valve xử lý. Giá trị header thô được ghi bằng token %{...}i chỉ để chẩn đoán; nó không tự chứng minh header đáng tin cậy.

Đối chiếu cùng request ID ở Nginx và Tomcat. Nginx cho biết client address mà proxy nhìn thấy và upstream được chọn; Tomcat cho biết request sau khi tới container đã được xử lý như thế nào.

### 12.3. Log trong ứng dụng

Trong log ứng dụng, có thể ghi request ID, scheme, secure, server name, server port, remote address và thời gian xử lý. Chỉ bật log chi tiết trong lab/staging hoặc theo chính sách production; không log toàn bộ request header hay thông tin xác thực.

Nếu dùng MDC, bảo đảm request ID được xóa trong finally để tránh rò context giữa các request dùng chung thread pool. Với async processing, cần truyền context đúng cách qua executor.

## 13. Nếu hệ thống có load balancer trước Nginx

Trong một kiến trúc nhiều tầng, đường đi có thể là:

~~~~mermaid
flowchart LR
    C[Client] -->|HTTPS| L[Load balancer]
    L -->|HTTP nội bộ| N[Nginx]
    N -->|HTTP nội bộ| T[Tomcat]
~~~~

Nếu load balancer kết thúc TLS, Nginx có thể nhận HTTP. Khi đó $scheme của Nginx là http, không phải scheme public. Nếu Nginx đặt X-Forwarded-Proto bằng $scheme, nó sẽ ghi đè thông tin HTTPS đúng mà load balancer đã biết bằng http, khiến Tomcat tạo redirect sai.

Để xử lý:

1. Cấu hình load balancer ghi đè X-Forwarded-Proto bằng scheme mà nó quan sát ở client.
2. Chỉ cho phép Nginx nhận traffic từ dải địa chỉ load balancer.
3. Xác minh Nginx chỉ tin header từ load balancer được phép.
4. Cấu hình Nginx chuyển tiếp scheme đã xác thực tới Tomcat.
5. Cấu hình Tomcat tin cậy đúng IP của Nginx.
6. Kiểm thử request trực tiếp và request đi qua đầy đủ các hop.

Có thể dùng set_real_ip_from để xác thực nguồn forwarded IP của load balancer và real_ip_header theo giao thức mà load balancer cung cấp. Tuy nhiên, cơ chế real IP của Nginx xử lý địa chỉ client; nó không tự động xác minh mọi header như X-Forwarded-Proto. Hãy áp dụng chính sách riêng cho scheme/host và chặn truy cập từ nguồn không tin cậy.

Không dùng một cấu hình proxy_set_header X-Forwarded-Proto $scheme chung cho cả trường hợp Nginx là edge TLS và trường hợp Nginx nằm sau TLS-terminating load balancer. Hai kiến trúc có nguồn xác định scheme khác nhau.

## 14. Kiểm thử ma trận scheme, host, port và IP

Chạy các trường hợp sau trong lab hoặc staging:

| Trường hợp | Scheme mong đợi ở ứng dụng | Host/port mong đợi | Remote address |
|---|---|---|---|
| Client HTTPS qua Nginx edge | https, secure=true | Host public, 443 | Client IP |
| Client HTTP qua Nginx edge | Redirect 308 sang HTTPS | Không vào ứng dụng nếu redirect tại edge | N/A |
| Client gửi X-Forwarded-Proto giả | Vẫn là https nếu kết nối public là HTTPS | Host public hợp lệ | Client IP thật |
| Client gửi X-Forwarded-Host giả | Host public được cấu hình | Không phải host do client giả mạo | Client IP thật |
| Client gửi X-Forwarded-For giả | Không ảnh hưởng scheme | Host public | Không nhận IP giả làm client |
| Nginx sau LB kết thúc TLS | Scheme public https nếu header từ LB được xác thực | Host/port public | Client IP đã được xác thực qua chuỗi proxy |
| Gọi trực tiếp Tomcat từ mạng không được phép | Không truy cập được | N/A | N/A |
| Gọi Tomcat trực tiếp từ mạng lab được cho phép | Giá trị phản ánh cấu hình nội bộ; không tin forwarded header tùy ý | Host nội bộ hoặc bị từ chối theo policy | Peer IP thực |

Lưu lại kết quả JSON chẩn đoán, response status, Location, Set-Cookie, access log và cấu hình proxy được dùng. Nếu một trường sai, chỉ sửa sau khi xác định tầng chịu trách nhiệm.

## 15. Các lỗi phổ biến và cách khắc phục

| Triệu chứng | Nguyên nhân thường gặp | Hướng kiểm tra |
|---|---|---|
| request.getScheme() là http | Thiếu hoặc không xử lý X-Forwarded-Proto | Nginx header, RemoteIpValve, Spring Boot strategy |
| isSecure() là false | Protocol header không được tin hoặc Valve chưa chạy | Vị trí Valve, proxy source IP và giá trị header |
| getServerPort() là 8080 | Thiếu X-Forwarded-Port hoặc portHeader | Proxy config và RemoteIpValve |
| getServerName() là hostname nội bộ | Host header không được chuyển tiếp hoặc hostHeader sai | proxy_set_header Host, X-Forwarded-Host |
| getRemoteAddr() là IP Nginx | RemoteIpValve chưa bật hoặc proxy không thuộc internalProxies | Regex tin cậy và vị trí request |
| getRemoteAddr() là IP giả | Proxy giữ header client gửi hoặc tin sai chuỗi proxy | Ghi đè header tại edge, chặn truy cập trực tiếp |
| Redirect về HTTP | Scheme public bị mất ở một hop | X-Forwarded-Proto và cơ chế xử lý forwarded header |
| Redirect loop | Ứng dụng luôn nghĩ request là HTTP hoặc nhiều tầng redirect xung đột | Xem Location qua từng response |
| Redirect chứa port 8080 | Framework tạo absolute URL từ upstream request | Host/port header và cấu hình framework |
| Cookie thiếu Secure | Request không được nhận diện là HTTPS hoặc cookie policy sai | isSecure(), session cookie config và Set-Cookie |
| Sai client IP khi có nhiều proxy | Chuỗi X-Forwarded-For không được xác thực/parse đúng | Trust từng proxy và thứ tự header |

Khi khắc phục, thay đổi một lớp tại một thời điểm rồi chạy lại ma trận kiểm thử. Nếu thay đồng thời Nginx, Valve và Spring filter, sẽ khó xác định thay đổi nào sửa hoặc tạo lỗi.

## 16. Checklist bảo mật

- Chỉ mở Connector Tomcat cho proxy hoặc mạng nội bộ cần thiết.
- Xác định rõ proxy nào được phép gửi forwarded header.
- Ghi đè hoặc chuẩn hóa forwarded header ở ranh giới tin cậy đầu tiên.
- Không tin X-Forwarded-For, X-Forwarded-Host hoặc X-Forwarded-Proto từ client trực tiếp.
- Dùng internalProxies/trustedProxies giới hạn và kiểm thử regex.
- Không để host tùy ý của client tạo absolute redirect.
- Bật HTTPS public và kiểm tra certificate/hostname.
- Đặt Secure, HttpOnly và SameSite cho cookie phù hợp.
- Không công khai endpoint chẩn đoán hoặc log nội bộ.
- Không ghi Authorization, Cookie, token hoặc dữ liệu cá nhân vào access log.
- Đảm bảo các đường dẫn HTTP/HTTPS, redirect và WebSocket đều được kiểm thử.
- Chặn hoặc xử lý nhất quán request có Host không hợp lệ.

Forwarded header có thể ảnh hưởng tới URL tuyệt đối, redirect, cookie và cơ chế bảo mật dựa trên scheme. Một cấu hình tin cậy quá rộng có thể tạo lỗ hổng giả mạo IP hoặc host. Xử lý header phải gắn với kiểm soát mạng, không chỉ là vài dòng cấu hình ứng dụng.

## 17. Bài thực hành tổng hợp

### Bài 1: Dựng Nginx trước Tomcat

1. Khởi chạy Tomcat ở cổng 8080 trên mạng nội bộ.
2. Deploy ứng dụng có endpoint chẩn đoán.
3. Cấu hình Nginx listen 80 và 443.
4. Cấu hình chứng chỉ TLS và upstream tới Tomcat.
5. Thêm forwarded header và cấu hình RemoteIpValve.
6. Kiểm tra cấu hình Nginx rồi reload.
7. Gọi endpoint qua HTTPS và ghi lại kết quả.

Tiêu chí đạt: request đi qua Nginx, ứng dụng nhận scheme/host/port public và client IP đúng theo môi trường lab.

### Bài 2: Thử header giả mạo

1. Gửi request với X-Forwarded-For giả.
2. Gửi X-Forwarded-Proto là http khi client đang dùng HTTPS.
3. Gửi X-Forwarded-Host là hostname ngoài danh sách.
4. Quan sát endpoint chẩn đoán.
5. Xác minh Nginx ghi đè hoặc chuẩn hóa header.
6. Thử gọi trực tiếp Tomcat và xác minh firewall chặn.

Tiêu chí đạt: giá trị do client giả mạo không được ứng dụng xem là dữ liệu proxy đáng tin cậy.

### Bài 3: Kiểm chứng redirect và cookie

1. Gọi HTTP và kiểm tra 308 Location.
2. Gọi endpoint cần đăng nhập qua HTTPS.
3. Kiểm tra Location của redirect đăng nhập.
4. Kiểm tra Set-Cookie có Secure, HttpOnly và SameSite theo policy.
5. Thử follow redirect với curl -L và giới hạn số lần chuyển hướng.
6. Xác minh không có URL nội bộ hoặc port 8080 trong response public.

Tiêu chí đạt: redirect dùng origin public và không tạo vòng lặp.

### Bài 4: Mô phỏng load balancer phía trước Nginx

1. Đặt một proxy hoặc load balancer thử nghiệm trước Nginx.
2. Kết thúc TLS ở tầng trước Nginx và chuyển HTTP vào Nginx.
3. Cấu hình tầng trước ghi đè X-Forwarded-Proto.
4. Chỉ cho phép địa chỉ load balancer truy cập Nginx.
5. Cấu hình Nginx xác thực nguồn và chuyển tiếp scheme đã xác thực.
6. Kiểm tra ứng dụng vẫn thấy HTTPS.

Tiêu chí đạt: Nginx không làm mất scheme public khi upstream hop của nó dùng HTTP.

## 18. Runbook khi scheme, IP hoặc redirect sai

Khi ứng dụng nhận sai scheme, IP hoặc URL redirect, xử lý theo trình tự:

1. Ghi lại URL client đã gọi, response status và Location.
2. Xác định request đi qua những proxy nào và tầng nào kết thúc TLS.
3. Kiểm tra Nginx access log: $remote_addr, $scheme, $host, upstream và status.
4. Xác minh các header Nginx gửi tới Tomcat trong môi trường lab có kiểm soát.
5. Xác minh Tomcat nhận request từ địa chỉ proxy thuộc dải tin cậy.
6. Kiểm tra RemoteIpValve hoặc Spring Boot forwarded-header strategy có hoạt động đúng.
7. Gọi endpoint chẩn đoán và so sánh scheme, secure, serverName, serverPort, remoteAddr.
8. Kiểm tra response Location và Set-Cookie.
9. Gửi request có header giả mạo để kiểm tra ranh giới tin cậy.
10. Chỉ thay đổi một tầng, lặp lại kiểm thử và ghi kết quả.
11. Khi đã sửa, chạy lại ma trận HTTP/HTTPS, redirect, session và proxy chain.

Không sửa lỗi bằng cách hardcode https trong ứng dụng nếu có nhiều môi trường hoặc nhiều scheme. Không mở cổng Tomcat trực tiếp ra Internet để thử nhanh. Không tắt xác minh host hoặc tin mọi forwarded header để làm cho một endpoint hoạt động.

## 19. Tài liệu tham khảo

- [Apache Tomcat 10.1 — Remote IP Valve](https://tomcat.apache.org/tomcat-10.1-doc/config/valve.html#Remote_IP_Valve): cấu hình RemoteIpValve, header và proxy tin cậy.
- [Apache Tomcat 10.1 — HTTP Connector](https://tomcat.apache.org/tomcat-10.1-doc/config/http.html): cấu hình Connector và các thuộc tính proxyName/proxyPort.
- [Apache Tomcat 10.1 — Valve Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/valve.html): vị trí và cách cấu hình Valve.
- [Nginx — ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): proxy_pass, proxy_set_header, proxy_redirect và timeout.
- [Nginx — ngx_http_realip_module](https://nginx.org/en/docs/http/ngx_http_realip_module.html): xác định client IP từ proxy tin cậy.
- [Nginx — ngx_http_rewrite_module](https://nginx.org/en/docs/http/ngx_http_rewrite_module.html): return và redirect trong cấu hình Nginx.
- [Spring Boot — Forwarded Headers](https://docs.spring.io/spring-boot/how-to/webserver.html#howto.webserver.use-behind-a-proxy-server): xử lý forwarded header khi ứng dụng chạy sau proxy.
- [Jakarta Servlet Specification](https://jakarta.ee/specifications/servlet/): ngữ nghĩa Servlet request, scheme, server name, port và secure.
- [RFC 7239 — Forwarded HTTP Extension](https://www.rfc-editor.org/rfc/rfc7239): chuẩn hóa header Forwarded và các tham số for/host/proto.

