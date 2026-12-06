# Giảm lộ thông tin phiên bản và thông tin nội bộ trong phản hồi

## 1. Vì sao response có thể tiết lộ quá nhiều thông tin?

Một HTTP response thường chứa status, headers và body. Ngoài dữ liệu mà client cần, response có thể vô tình tiết lộ:

- Tên và phiên bản web server, runtime hoặc framework.
- Tên host nội bộ, port, service name và địa chỉ upstream.
- Đường dẫn filesystem, thư mục triển khai và tên file.
- Stack trace, câu truy vấn, tên bảng, tên database hoặc dependency.
- Môi trường chạy như development, staging hoặc production.
- Tên cluster, pod, node, region, tenant hoặc backend đang xử lý request.
- Chi tiết debug, build number, commit hash hoặc cấu hình nội bộ.

Những dữ liệu này giúp người vận hành chẩn đoán sự cố, nhưng nếu trả công khai cho mọi client, chúng có thể hỗ trợ quá trình fingerprinting và reconnaissance. Ví dụ, header Server có thể cho biết sản phẩm và phiên bản; một trang lỗi có thể tiết lộ đường dẫn ứng dụng; header X-Backend-Name có thể chỉ ra hostname nội bộ.

Mục tiêu của bài học là giảm thông tin không cần thiết trong response, giữ lại các header phục vụ giao thức và vận hành, đồng thời bảo vệ các endpoint chẩn đoán. Nginx có thể điều chỉnh một số header và error response, nhưng không thể tự động làm sạch mọi dữ liệu nhạy cảm trong body do ứng dụng tạo ra.

~~~mermaid
flowchart TD
    C["HTTP client"] --> N["Nginx"]
    N --> U["Upstream application"]
    U --> R["Upstream response"]
    R --> F{"Nginx response policy"}
    F --> H["Ẩn header kỹ thuật không cần thiết"]
    F --> E["Thay error body bằng trang lỗi chung"]
    F --> P["Giữ header giao thức cần thiết"]
    H --> O["Response đã được kiểm soát"]
    E --> O
    P --> O
    O --> C
~~~

Bài thuộc chương **Kiểm soát truy cập** của mô-đun **NETWORK_PROXY_NGINX**. Mô-đun thực hành Nginx làm web server và reverse proxy với virtual host, location, upstream, cân bằng tải và TLS/HTTPS; mở rộng sang cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước backend.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nhận diện thông tin phiên bản và thông tin nội bộ trong HTTP response.
2. Giải thích chính xác tác dụng và giới hạn của server_tokens.
3. Phân biệt header do Nginx tạo với header do upstream trả về.
4. Dùng proxy_hide_header và các directive hide_header tương ứng.
5. Tạo error page chung và kiểm soát response lỗi từ upstream.
6. Tắt directory listing và hạn chế lộ đường dẫn nội bộ.
7. Bảo vệ status, metrics, debug và health endpoints.
8. Tránh xóa nhầm header cần thiết cho cache, authentication, cookie và giao thức.
9. Phân biệt response header với dữ liệu trong response body.
10. Kiểm thử response trước/sau bằng curl và log Nginx.

## 2. Các vị trí thường làm lộ thông tin

### 2.1. Server identification headers

Các header thường gặp:

| Header | Thông tin có thể lộ | Nơi nên xử lý |
| --- | --- | --- |
| Server | Tên web server và đôi khi phiên bản | Nginx hoặc edge proxy |
| X-Powered-By | Runtime hoặc framework | Cấu hình ứng dụng và Nginx |
| X-AspNet-Version / X-AspNetMvc-Version | Phiên bản runtime/framework | Cấu hình ứng dụng và Nginx |
| X-Generator | CMS, site generator hoặc công cụ tạo nội dung | Ứng dụng/CMS |
| X-Runtime | Runtime hoặc thời gian xử lý nội bộ | Ứng dụng |
| X-Backend / X-Upstream-Addr | Tên backend, hostname hoặc địa chỉ upstream | Ứng dụng, Nginx hoặc gateway |
| X-Environment / X-Debug | Môi trường hoặc trạng thái debug | Cấu hình ứng dụng |
| Via | Thông tin về proxy trung gian | Proxy chain policy |
| Location | Có thể chứa hostname hoặc port nội bộ trong redirect | Ứng dụng và proxy_redirect |

Không phải mọi header trên đều mặc định xuất hiện. Hãy kiểm tra response thực tế và xác định thành phần nào tạo header trước khi sửa.

### 2.2. Error response body

Một trang lỗi có thể chứa:

~~~text
Internal Server Error
at /srv/apps/payments/releases/2026-12-06/src/PaymentController.php:184
Database host: db-prod-03.internal
SQL: SELECT * FROM customer_payment WHERE account_id = ...
Framework: ExampleFramework 7.4.2
~~~

Các chi tiết này không cần thiết với người dùng cuối. Chúng có thể tiết lộ cấu trúc filesystem, tên service, schema và công nghệ triển khai.

Nginx có thể thay một số response lỗi bằng trang lỗi chung nếu cấu hình intercept phù hợp. Tuy nhiên, ứng dụng vẫn phải tắt debug mode và không đưa stack trace hoặc secret vào response thành công. Không nên dựa vào proxy để lọc body bằng cách thay chuỗi tùy tiện.

### 2.3. Directory listing và file phụ trợ

Khi directory listing được bật, response có thể hiển thị:

- Tên file backup, archive hoặc file cấu hình.
- Tên thư mục release, version hoặc tenant.
- Timestamp và kích thước file.
- File log, dump hoặc artifact triển khai.

Một số file có thể bị lộ do cấu hình root/alias quá rộng hoặc do static file server phục vụ cả thư mục triển khai. Tắt autoindex không thay thế việc kiểm soát file nào được phép nằm trong web root.

### 2.4. Diagnostic và debug endpoints

Các endpoint như:

- /nginx_status
- /metrics
- /debug
- /actuator
- /config
- /env
- /server-info
- /health/details

có thể tiết lộ số connection, upstream, version, environment variables, dependency, heap/thread state hoặc cấu hình hệ thống. Chúng cần được phân loại riêng và chỉ mở cho caller phù hợp.

## 3. server_tokens: ẩn phiên bản Nginx

Directive **server_tokens** thuộc HTTP core module. Nó có thể đặt trong các context:

- http
- server
- location

Cấu hình cơ bản:

~~~nginx
http {
    server_tokens off;

    server {
        listen 80;
        server_name app.example.com;
    }
}
~~~

Mặc định, server_tokens là **on**. Khi bật, Nginx có thể phát số phiên bản trong header Server và các trang lỗi do Nginx tạo.

Khi đặt:

~~~nginx
server_tokens off;
~~~

Nginx ngừng phát số phiên bản trong Server response header và error page. Với Nginx Open Source, header vẫn thường là:

~~~http
Server: nginx
~~~

Đây là điểm quan trọng: **server_tokens off không xóa hoàn toàn header Server trong Nginx Open Source**. Nó ẩn số phiên bản, còn tên sản phẩm vẫn được gửi.

### 3.1. Nên đặt ở http context

Đặt server_tokens off trong http context giúp policy được kế thừa tới các server/location thuộc HTTP configuration. Điều này cũng giúp xử lý response lỗi ở default server hoặc lỗi phát sinh trước khi Nginx chọn được virtual host theo Host.

Nếu chỉ đặt trong một server block có server_name cụ thể, một request lỗi trước khi chọn được virtual server có thể được xử lý theo cấu hình default server. Vì vậy, hãy đặt policy ở http context hoặc đảm bảo mọi default listener cũng có cấu hình phù hợp.

### 3.2. server_tokens build và string

Tài liệu Nginx mô tả các giá trị:

| Giá trị | Tác dụng |
| --- | --- |
| on | Cho phép phát version |
| off | Ẩn version, vẫn giữ Server: nginx trong Open Source |
| build | Phát thêm build name cùng version |
| string | Thiết lập giá trị Server tùy chỉnh theo khả năng thương mại |

Giá trị **build** xuất hiện từ Nginx 1.11.10 và làm tăng lượng thông tin fingerprinting. Không bật build identifier trên public endpoint nếu không có yêu cầu vận hành cụ thể.

Tùy chọn **string** để đặt giá trị tùy chỉnh, và chuỗi rỗng để không phát trường Server, thuộc NGINX commercial subscription theo tài liệu chính thức. Không sao chép cấu hình thương mại này vào Nginx Open Source rồi kỳ vọng nó được hỗ trợ.

Tùy chọn string được cung cấp trong NGINX thương mại từ phiên bản 1.9.13. Kiểm tra edition và version thực tế trước khi dùng.

Ví dụ dành cho môi trường có tính năng thương mại tương ứng:

~~~nginx
server_tokens "";
~~~

Nếu đang dùng Nginx Open Source và yêu cầu chính sách bắt buộc xóa hoàn toàn Server header, cần một giải pháp được hỗ trợ như edge proxy có khả năng strip header hoặc module bổ sung đã được kiểm thử. Không coi server_tokens off là thao tác xóa header.

### 3.3. Không thể chỉ dựa vào header Server để xác định phiên bản

Ngay cả khi đã ẩn version, hệ thống vẫn có thể bị fingerprint qua:

- TLS handshake, cipher suites và certificate.
- Hành vi xử lý HTTP, status code và thứ tự header.
- Các tính năng hoặc lỗi đặc trưng của module.
- Response body và redirect.
- Timing hoặc hành vi khi gửi request bất thường.
- DNS, certificate transparency và metadata public khác.

Do đó, giảm version disclosure chỉ giảm một nguồn thông tin. Cập nhật bản vá, loại bỏ module không cần thiết, cấu hình an toàn và kiểm soát truy cập vẫn là biện pháp chính.

## 4. Phân biệt header do Nginx tạo và header do upstream tạo

Đây là bước cần làm trước khi chọn directive.

~~~mermaid
flowchart LR
    U["Upstream response\nServer: app-runtime\nX-Powered-By: Framework"] --> P["Nginx proxy"]
    P --> A["Header filter của Nginx"]
    A --> B["Ẩn upstream headers\nproxy_hide_header"]
    A --> C["Tạo Server header của Nginx\nserver_tokens"]
    B --> D["Client response"]
    C --> D
~~~

Có hai nhóm khác nhau:

1. **Header của upstream:** backend gửi cùng response, ví dụ X-Powered-By hoặc X-Backend-Name. Nginx proxy có thể ẩn bằng proxy_hide_header.
2. **Header do Nginx tự tạo:** ví dụ Server header của chính Nginx. server_tokens điều khiển việc có đưa version hay không.

### 4.1. Nginx mặc định không chuyển tiếp một số upstream headers

Theo tài liệu HTTP proxy module, Nginx mặc định không chuyển tiếp các header từ upstream như:

- Date
- Server
- X-Pad
- Các header có tiền tố X-Accel-

Vì vậy, upstream gửi Server: Apache hoặc Server: Node.js không đồng nghĩa client sẽ nhìn thấy header đó. Nginx thường ẩn Server của upstream và tự tạo Server header của mình.

Không bật proxy_pass_header Server nếu không có yêu cầu đặc biệt. Directive này cho phép chuyển tiếp một header vốn bị ẩn theo mặc định.

### 4.2. proxy_hide_header

Dùng **proxy_hide_header** để ẩn thêm header từ HTTP upstream:

~~~nginx
location / {
    proxy_pass http://app_backend;

    proxy_hide_header X-Powered-By;
    proxy_hide_header X-AspNet-Version;
    proxy_hide_header X-AspNetMvc-Version;
    proxy_hide_header X-Generator;
    proxy_hide_header X-Runtime;
    proxy_hide_header X-Backend-Name;
    proxy_hide_header X-Environment;
    proxy_hide_header X-Debug-Trace;
}
~~~

Directive có thể đặt trong http, server hoặc location. Nó áp dụng cho response từ upstream được xử lý bởi HTTP proxy module.

Tên header không phân biệt chữ hoa/chữ thường theo quy tắc HTTP. Chỉ thêm những header thực sự không cần cho client và đã xác định được nguồn phát.

### 4.3. proxy_hide_header không xóa header do Nginx tự tạo

Cấu hình:

~~~nginx
proxy_hide_header Server;
~~~

không phải cách xóa Server header do Nginx tự tạo. Header Server của upstream vốn đã bị ẩn theo mặc định; proxy_hide_header xử lý header từ response upstream. Muốn ẩn version Nginx, dùng server_tokens off. Muốn xóa hoàn toàn Server header do Nginx phát trong Open Source, cần giải pháp khác được hỗ trợ.

### 4.4. Các module proxy khác có directive riêng

Nếu Nginx nhận response qua module khác, không dùng proxy_hide_header một cách máy móc.

| Kiểu upstream | Directive ẩn header |
| --- | --- |
| HTTP proxy_pass | proxy_hide_header |
| FastCGI | fastcgi_hide_header |
| uWSGI | uwsgi_hide_header |
| SCGI | scgi_hide_header |
| gRPC | grpc_hide_header |

Kiểm tra đúng module và phiên bản đang sử dụng. Các directive hide_header chỉ điều khiển header response của upstream tương ứng.

## 5. Tắt thông tin debug ở ứng dụng trước khi lọc tại Nginx

Nginx là một lớp bảo vệ response, nhưng ứng dụng là nguồn tạo ra nhiều thông tin nhạy cảm nhất.

### 5.1. Cấu hình production mode

Ở tầng ứng dụng:

- Đặt môi trường chạy là production.
- Tắt debug mode và detailed exception page.
- Không trả stack trace, source code hoặc đường dẫn filesystem.
- Không trả SQL query, connection string hoặc secret.
- Không trả environment variables.
- Không trả thông tin host nội bộ trong error body.
- Không gửi build metadata hoặc framework version nếu client không cần.
- Giữ correlation ID đủ để tra cứu log mà không tiết lộ topology.

Ví dụ response lỗi phù hợp hơn:

~~~http
HTTP/1.1 500 Internal Server Error
Content-Type: application/json

{
  "error": "internal_error",
  "message": "Yêu cầu không thể hoàn tất.",
  "request_id": "01JEXAMPLE8Q2"
}
~~~

Request ID là mã tương quan để người vận hành tra log. Nó nên khó đoán và không chứa username, email, token, hostname hoặc dữ liệu nghiệp vụ.

### 5.2. Tắt framework identification header

Nhiều framework có setting riêng để không gửi X-Powered-By hoặc X-AspNet-Version. Ưu tiên tắt tại ứng dụng nếu có hỗ trợ, vì:

- Header không được phát ra ở những đường response khác Nginx.
- Header cũng không bị lộ khi ứng dụng được truy cập qua gateway khác.
- Nginx không phải giữ danh sách header của mọi framework.
- Policy được kiểm soát gần nguồn phát hơn.

Nginx vẫn có thể dùng hide_header như một lớp defense-in-depth để xử lý response từ các backend không đồng nhất.

### 5.3. Nginx không thể làm sạch mọi response body

proxy_hide_header chỉ ẩn header. Nó không tìm và xóa chuỗi như:

- /srv/apps/internal/
- db-prod.internal
- stack trace
- secret hoặc access token
- SQL query
- tên pod hoặc service

Không dùng regex thay thế body như một giải pháp bảo mật tổng quát. Cách đó có thể làm hỏng JSON, HTML, gzip, streaming, binary response hoặc chữ ký nội dung. Hãy sửa error handler tại ứng dụng hoặc thay toàn bộ error response bằng trang lỗi chung khi phù hợp.

## 6. Thay error response bằng trang lỗi chung

Nginx có thể tự tạo error page và cũng có thể chuyển tiếp lỗi từ upstream.

### 6.1. Error page do Nginx tạo

Directive **server_tokens off** ẩn version trong error page do Nginx tạo. Tuy nhiên, nội dung lỗi mặc định vẫn có thể cho biết đó là Nginx hoặc cho biết status.

Nếu muốn response đồng nhất, có thể tạo error page riêng:

~~~nginx
http {
    server_tokens off;

    server {
        listen 80;
        server_name app.example.com;

        error_page 404 /404.html;
        error_page 500 502 503 504 /50x.html;

        location = /404.html {
            internal;
            root /usr/share/nginx/html;
        }

        location = /50x.html {
            internal;
            root /usr/share/nginx/html;
        }

        location / {
            proxy_pass http://app_backend;
        }
    }
}
~~~

Các file 404.html và 50x.html cần có nội dung chung, không chứa stack trace, hostname backend, đường dẫn triển khai hoặc cấu hình nội bộ.

Với dạng error_page URI như ví dụ trên, Nginx thực hiện internal redirect và đổi method của request thành GET đối với method khác GET/HEAD. Điều này cần được tính đến với API POST/PUT/PATCH. Nếu không muốn thay đổi URI và method trong quá trình xử lý lỗi, có thể dùng named location hoặc để ứng dụng tự tạo error response theo contract.

Directive **internal** khiến client không thể gọi trực tiếp các URI error page như một resource public thông thường. Nginx có thể truy cập chúng qua internal redirect do error_page tạo.

### 6.2. Intercept lỗi từ HTTP upstream

Mặc định, response lỗi do HTTP upstream trả về thường được chuyển tiếp tới client. Muốn Nginx xử lý response lỗi bằng error_page, bật:

~~~nginx
location / {
    proxy_pass http://app_backend;

    proxy_intercept_errors on;
    error_page 500 502 503 504 /50x.html;
}
~~~

proxy_intercept_errors on cho phép Nginx intercept response từ upstream có status từ 300 trở lên để xử lý theo error_page tương ứng.

Chỉ khai báo những status cần thay đổi. Nếu bật intercept mà không có policy error_page rõ, việc xử lý redirect hoặc lỗi nghiệp vụ có thể khác kỳ vọng của ứng dụng.

### 6.3. Không thay mọi lỗi thành HTTP 200

Tránh cấu hình kiểu:

~~~nginx
error_page 500 502 503 504 =200 /50x.html;
~~~

Việc biến lỗi thành 200 có thể khiến client, CDN, monitoring và search engine hiểu request thành công. Giữ status phù hợp giúp:

- Client retry đúng chính sách.
- Monitoring phát hiện lỗi.
- Cache không lưu response lỗi như nội dung thành công.
- API client xử lý đúng failure.
- SLO và error budget phản ánh thực tế.

### 6.4. API cần error schema ổn định

Nếu API yêu cầu JSON error body, trang HTML chung có thể phá contract. Hãy dùng error handler của ứng dụng hoặc một internal error endpoint trả đúng content type và schema.

Ví dụ:

~~~nginx
location /api/ {
    proxy_pass http://api_backend;

    proxy_intercept_errors on;
    error_page 500 502 503 504 = /_api_error;
}

location = /_api_error {
    internal;
    default_type application/json;
    return 503 '{"error":"service_unavailable","message":"Tạm thời không thể xử lý yêu cầu."}';
}
~~~

Ví dụ trên chuẩn hóa các lỗi upstream được liệt kê thành 503. Nếu cần giữ riêng 500, 502, 503 và 504, hãy dùng các named location hoặc error endpoint riêng và kiểm thử status. Không thay status nếu client contract hoặc retry semantics yêu cầu giữ mã gốc.

### 6.5. Error page không được trở thành nơi lộ thông tin

Trang lỗi chung nên chứa:

- Một thông báo ngắn, dễ hiểu.
- Request ID/correlation ID nếu cần.
- Hướng dẫn thử lại hoặc liên hệ hỗ trợ phù hợp.
- Status code hoặc error code ổn định.

Không chứa:

- Tên upstream hoặc IP private.
- Port backend.
- Stack trace.
- File path.
- SQL statement.
- Environment variables.
- Nội dung exception.
- Đường dẫn admin/debug.

## 7. Redirect và cookie có thể tiết lộ topology

### 7.1. Location header

Backend có thể trả:

~~~http
HTTP/1.1 302 Found
Location: http://orders-api.service.consul:8080/login
~~~

Nếu Nginx chuyển tiếp Location như vậy, client có thể thấy hostname và port nội bộ. HTTP proxy module có directive **proxy_redirect** để viết lại header Location và Refresh:

~~~nginx
location /orders/ {
    proxy_pass http://orders_backend;

    proxy_redirect http://orders-api.service.consul:8080/ /orders/;
}
~~~

Quy tắc rewrite phải khớp đúng URL mà upstream tạo. Test cả absolute URL, relative URL, HTTPS và redirect có port. Không viết lại bừa bãi vì có thể tạo redirect loop hoặc chuyển người dùng sang sai host.

Tốt hơn nữa, cấu hình ứng dụng tạo redirect dựa trên public base URL mà client thực sự dùng.

### 7.2. Cookie domain và path

Upstream có thể phát:

~~~http
Set-Cookie: session=...; Domain=internal-app.local; Path=/private
~~~

Điều này có thể làm lộ hostname nội bộ hoặc khiến cookie không hoạt động trên public domain. Nginx hỗ trợ:

~~~nginx
location / {
    proxy_pass http://app_backend;

    proxy_cookie_domain internal-app.local app.example.com;
    proxy_cookie_path /private /;
}
~~~

Chỉ rewrite khi hiểu phạm vi cookie và routing. Không xóa toàn bộ Set-Cookie chỉ để giảm thông tin; điều đó có thể làm mất session, authentication hoặc security flags.

Có thể dùng proxy_cookie_flags để bổ sung các cờ cookie như Secure, HttpOnly và SameSite theo policy phù hợp. Hãy kiểm tra ứng dụng và browser compatibility trước khi áp dụng.

## 8. Directory listing, filesystem path và static files

### 8.1. Tắt autoindex

HTTP autoindex module có mặc định **off**. Nên giữ mặc định hoặc khai báo tường minh ở các vùng phục vụ file:

~~~nginx
server {
    root /srv/www/public;

    autoindex off;

    location /downloads/ {
        try_files $uri =404;
    }
}
~~~

Khi không tìm thấy index file trong một directory, Nginx sẽ không tạo listing nếu autoindex off; tùy cấu hình, client có thể nhận 403 hoặc error page khác.

Không bật autoindex trên thư mục release, upload, backup, log hoặc thư mục chứa file cấu hình chỉ vì cần tiện kiểm tra.

### 8.2. Chỉ đưa file public vào web root

Không nên đặt các file sau dưới root/alias public:

- .env, .git, .svn.
- Backup .bak, .old, .orig, .sql, .dump.
- Private key, certificate key và credential file.
- Log và crash dump.
- Config file chứa endpoint/secret.
- Artifact build và source map không dành cho public.
- File upload chưa qua kiểm tra quyền truy cập.

Tắt autoindex không ngăn client đoán tên file đã biết. Cần filesystem permission, deployment layout và location policy đúng.

### 8.3. Không lộ đường dẫn vật lý qua error page

Một error log có thể ghi đường dẫn như /srv/www/app/releases/current/public/missing.css. Đây là thông tin hữu ích cho vận hành nhưng không nên đưa nguyên văn vào response.

Giữ log nội bộ với quyền truy cập phù hợp; client chỉ nhận status và thông báo chung. Không cần xóa log path để làm sạch response.

## 9. Bảo vệ status, metrics và debug endpoints

### 9.1. Stub status

Module stub_status cung cấp thông tin hoạt động cơ bản như active connections, accepts, handled, requests, reading, writing và waiting. Endpoint này có thể hữu ích cho monitoring, nhưng không nên public tùy tiện.

~~~nginx
server {
    listen 127.0.0.1:8081;

    location = /nginx_status {
        stub_status;
        allow 127.0.0.1;
        deny all;
    }
}
~~~

Trong môi trường production, có thể bind vào private monitoring interface và allow đúng CIDR của hệ thống giám sát. Kiểm tra module stub_status đã được build/load trong binary hiện tại.

### 9.2. Debug endpoints của ứng dụng

Các endpoint như /debug, /actuator/env, /config hoặc /server-info nên được:

- Tắt trong production nếu không cần.
- Bind trên management/private listener.
- Bảo vệ bằng authentication mạnh và authorization.
- Giới hạn nguồn truy cập.
- Ghi audit log khi có thao tác nhạy cảm.
- Trả dữ liệu tối thiểu.

Không chỉ đổi path để che endpoint. Client có thể tìm route bằng source code, tài liệu API, JavaScript bundle hoặc brute-force path.

### 9.3. Health endpoint

Health check công khai nên trả trạng thái tối thiểu. Một endpoint readiness không cần liệt kê database hostname, queue endpoint, dependency version hoặc connection string.

Có thể tách:

- Liveness cho orchestrator.
- Readiness cho load balancer.
- Detailed diagnostics cho monitoring nội bộ.

Không dùng cùng một endpoint chi tiết cho Internet client và hệ thống vận hành nếu hai nhóm cần dữ liệu khác nhau.

## 10. Header inheritance và response policy

### 10.1. add_header không phải directive để xóa header

Directive **add_header** thêm một response header. Nó không xóa header đã được upstream hoặc Nginx tạo.

Ví dụ:

~~~nginx
add_header X-Content-Type-Options nosniff always;
add_header Referrer-Policy strict-origin-when-cross-origin always;
~~~

Các header này là security policy, không phải biện pháp ẩn version. Chỉ thêm policy phù hợp với ứng dụng; ví dụ Content-Security-Policy cần được kiểm thử kỹ để không làm hỏng script/style hợp lệ.

### 10.2. Quy tắc kế thừa add_header

Theo quy tắc truyền thống, các add_header ở cấp cha chỉ được kế thừa nếu cấp hiện tại không có add_header nào.

Ví dụ:

~~~nginx
server {
    add_header X-Content-Type-Options nosniff always;
    add_header Referrer-Policy no-referrer always;

    location /assets/ {
        add_header Cache-Control "public, max-age=3600";
    }
}
~~~

Trong cấu hình trên, location /assets/ có add_header riêng nên theo quy tắc truyền thống, nó không tự kế thừa hai add_header ở server. Nếu muốn cả ba header, hãy khai báo đủ ở location hoặc dùng include snippet dùng chung.

Tùy chọn **add_header_inherit merge** xuất hiện từ Nginx 1.29.3 để kết hợp các giá trị từ cấp cha và cấp hiện tại. Không dùng nó nếu binary triển khai cũ hơn.

### 10.3. Chỉ thêm header có chủ đích

Không thêm các header giả mạo sản phẩm hoặc version như:

~~~http
Server: GenericServer
X-Powered-By: None
~~~

Việc giả danh một sản phẩm khác không tạo ra bảo mật và có thể gây nhầm lẫn khi vận hành. Hãy quản lý header do Nginx tạo, header do upstream tạo và header do edge tạo theo policy rõ ràng.

## 11. Không để log nội bộ biến thành response công khai

Nginx error log và access log là dữ liệu vận hành. Chúng có thể chứa:

- Request URI và query string.
- Client IP.
- Host và upstream address.
- Đường dẫn file.
- Error details.
- Request ID.
- User agent và referer.

Không trả nội dung log qua static file server hoặc debug endpoint public. Giới hạn quyền đọc file log cho user vận hành, agent giám sát và hệ thống log collector được phép.

Tránh ghi token, password, Authorization header, cookie session hoặc dữ liệu cá nhân nhạy cảm vào log. Nếu cần correlation, dùng request ID ngẫu nhiên và giữ mapping trong hệ thống nội bộ.

Ví dụ log có thể ghi request ID, status và upstream timing mà không ghi credential:

~~~nginx
log_format safe_access
    '$time_iso8601 '
    'request_id=$request_id '
    'client=$remote_addr '
    'request="$request_method $uri $server_protocol" '
    'status=$status '
    'upstream=$upstream_addr '
    'request_time=$request_time '
    'upstream_time=$upstream_response_time';

access_log /var/log/nginx/access.log safe_access;
~~~

Dùng $uri thay vì $request hoặc $request_uri nếu query string có thể chứa token hoặc dữ liệu nhạy cảm. Dù vậy, path cũng có thể chứa user identifier; hãy xem xét dữ liệu thực tế và policy log.

## 12. Cấu hình mẫu giảm lộ thông tin

Ví dụ kết hợp policy cho public HTTP reverse proxy:

~~~nginx
http {
    # Ẩn version Nginx trên các HTTP virtual host.
    server_tokens off;

    log_format safe_access
        '$time_iso8601 request_id=$request_id '
        'client=$remote_addr host=$host '
        'uri=$uri status=$status '
        'upstream=$upstream_addr '
        'request_time=$request_time';

    upstream app_backend {
        server 127.0.0.1:8080;
    }

    # Host không hợp lệ không được rơi vào ứng dụng.
    server {
        listen 80 default_server;
        server_name _;
        return 444;
    }

    server {
        listen 80;
        server_name app.example.com;

        access_log /var/log/nginx/access.log safe_access;

        autoindex off;

        add_header X-Content-Type-Options nosniff always;
        add_header Referrer-Policy strict-origin-when-cross-origin always;

        error_page 404 /404.html;
        error_page 500 502 503 504 /50x.html;

        location = /404.html {
            internal;
            root /usr/share/nginx/html;
        }

        location = /50x.html {
            internal;
            root /usr/share/nginx/html;
        }

        location / {
            proxy_pass http://app_backend;

            proxy_hide_header X-Powered-By;
            proxy_hide_header X-AspNet-Version;
            proxy_hide_header X-Generator;
            proxy_hide_header X-Runtime;
            proxy_hide_header X-Backend-Name;
            proxy_hide_header X-Environment;
            proxy_hide_header X-Debug-Trace;

            proxy_intercept_errors on;
        }
    }
}
~~~

Cần chú ý:

- server_tokens off ẩn version Nginx nhưng Open Source vẫn gửi Server: nginx.
- Default server có policy server_tokens được kế thừa từ http.
- Các header hide chỉ áp dụng response HTTP upstream.
- Nginx mặc định đã ẩn Server header từ upstream; không cần proxy_pass_header Server.
- proxy_intercept_errors chỉ xử lý status lỗi được khai báo với error_page.
- Các file error page phải tồn tại và có nội dung chung.
- Header X-Content-Type-Options và Referrer-Policy là policy bổ sung, không thay thế access control.
- Cấu hình không tự làm sạch error body của response thành công hoặc mọi status chưa được intercept.

## 13. Lab: quan sát header và error body trước/sau

Lab tạo một Node.js upstream cố ý phát các header kỹ thuật và lỗi có đường dẫn nội bộ, sau đó dùng Nginx lọc header và thay error body.

**Điều kiện:** Linux hoặc môi trường lab có Nginx HTTP proxy module, Node.js, curl và quyền tạo thư mục tạm. Các cổng 18090 và 18091 chưa bị chiếm. Lab chỉ bind loopback và không thay cấu hình Nginx production.

### 13.1. Tạo thư mục lab

~~~bash
mkdir -p /tmp/nginx-response-lab/conf
mkdir -p /tmp/nginx-response-lab/html
mkdir -p /tmp/nginx-response-lab/logs
~~~

Tạo error page chung:

~~~bash
printf 'Service temporarily unavailable. Reference: lab-error\n' > /tmp/nginx-response-lab/html/50x.html
printf 'Page not found.\n' > /tmp/nginx-response-lab/html/404.html
~~~

### 13.2. Tạo Node.js upstream

Tạo file **server.js** trong thư mục lab:

~~~javascript
const http = require("node:http");

const server = http.createServer((req, res) => {
  if (req.url === "/fail") {
    res.writeHead(500, {
      "Content-Type": "text/plain",
      "X-Powered-By": "ExampleFramework/9.8",
      "X-Backend-Name": "payments-api.internal",
      "X-Debug-Trace": "/srv/apps/payments/src/controller.js:184"
    });

    res.end(
      "Internal error at /srv/apps/payments/releases/current/src/controller.js:184\n" +
      "Database: db-prod.internal\n"
    );
    return;
  }

  if (req.url === "/redirect") {
    res.writeHead(302, {
      "Location": "http://payments-api.internal:18091/login",
      "X-Powered-By": "ExampleFramework/9.8"
    });
    res.end();
    return;
  }

  res.writeHead(200, {
    "Content-Type": "application/json",
    "X-Powered-By": "ExampleFramework/9.8",
    "X-Generator": "ExampleCMS/4.2",
    "X-Backend-Name": "payments-api.internal",
    "X-Environment": "staging",
    "X-Debug-Trace": "worker-3"
  });

  res.end(JSON.stringify({
    ok: true,
    path: req.url
  }) + "\n");
});

server.listen(18091, "127.0.0.1", () => {
  console.log("lab upstream listening on 127.0.0.1:18091");
});
~~~

Chạy:

~~~bash
cd /tmp/nginx-response-lab
node server.js
~~~

Backend cố ý gửi các header để kiểm tra và chỉ dùng dữ liệu giả lập. Không dùng hostname hoặc đường dẫn thật của production trong lab.

### 13.3. Kiểm tra upstream trực tiếp

Trong terminal khác:

~~~bash
curl -i http://127.0.0.1:18091/
curl -i http://127.0.0.1:18091/fail
curl -i http://127.0.0.1:18091/redirect
~~~

Quan sát X-Powered-By, X-Generator, X-Backend-Name, X-Environment, X-Debug-Trace và body lỗi. Khi gọi trực tiếp upstream, các header/body này xuất hiện vì chưa đi qua Nginx policy.

### 13.4. Tạo nginx.conf độc lập

Tạo **/tmp/nginx-response-lab/conf/nginx.conf**:

~~~nginx
worker_processes 1;
pid logs/nginx.pid;
error_log logs/error.log notice;

events {
    worker_connections 512;
}

http {
    server_tokens off;

    upstream response_lab_backend {
        server 127.0.0.1:18091;
    }

    server {
        listen 127.0.0.1:18090 default_server;
        server_name _;
        return 444;
    }

    server {
        listen 127.0.0.1:18090;
        server_name response.lab.test;

        access_log logs/access.log;

        autoindex off;

        error_page 404 /404.html;
        error_page 500 502 503 504 /50x.html;

        location = /404.html {
            internal;
            root /tmp/nginx-response-lab/html;
        }

        location = /50x.html {
            internal;
            root /tmp/nginx-response-lab/html;
        }

        location / {
            proxy_pass http://response_lab_backend;

            proxy_hide_header X-Powered-By;
            proxy_hide_header X-Generator;
            proxy_hide_header X-Backend-Name;
            proxy_hide_header X-Environment;
            proxy_hide_header X-Debug-Trace;

            proxy_redirect http://payments-api.internal:18091/ /;

            proxy_intercept_errors on;
        }
    }
}
~~~

Đây là cấu hình đầy đủ cho một instance lab. Nó dùng loopback và thư mục riêng để tách khỏi Nginx production.

### 13.5. Kiểm tra và khởi động Nginx lab

~~~bash
nginx -p /tmp/nginx-response-lab/ -c conf/nginx.conf -t
nginx -p /tmp/nginx-response-lab/ -c conf/nginx.conf
~~~

Kiểm tra listener:

~~~bash
ss -lntp
~~~

Xác nhận Nginx lab nghe 127.0.0.1:18090 và Node upstream nghe 127.0.0.1:18091.

### 13.6. So sánh response thành công

Gọi qua Nginx:

~~~bash
curl -i -H 'Host: response.lab.test' http://127.0.0.1:18090/
~~~

Kỳ vọng:

- HTTP 200.
- Các header X-Powered-By, X-Generator, X-Backend-Name, X-Environment và X-Debug-Trace không còn.
- Body JSON vẫn được giữ nguyên.
- Header Server của Nginx vẫn có thể xuất hiện dưới dạng Server: nginx, nhưng không có số version.

Đây là minh họa cho việc ẩn header kỹ thuật mà không làm thay đổi body thành công.

### 13.7. So sánh error body

Gọi trực tiếp upstream:

~~~bash
curl -i http://127.0.0.1:18091/fail
~~~

Upstream trả 500 với đường dẫn source và tên database giả lập.

Gọi qua Nginx:

~~~bash
curl -i -H 'Host: response.lab.test' http://127.0.0.1:18090/fail
~~~

Kỳ vọng:

- Nginx intercept status 500.
- Response body là nội dung chung trong 50x.html.
- Stack trace, đường dẫn filesystem và database hostname không xuất hiện trong body.
- Status vẫn là 500.

### 13.8. Kiểm tra redirect

Gọi trực tiếp:

~~~bash
curl -i http://127.0.0.1:18091/redirect
~~~

Backend trả Location chứa payments-api.internal:18091.

Gọi qua Nginx:

~~~bash
curl -i -H 'Host: response.lab.test' http://127.0.0.1:18090/redirect
~~~

Kỳ vọng Location được proxy_redirect viết lại thành đường dẫn public tương ứng. Header X-Powered-By cũng bị ẩn.

Kiểm tra redirect thực tế trước khi triển khai vì URL upstream có thể khác theo môi trường hoặc scheme.

### 13.9. Kiểm tra Host lạ và Server header

~~~bash
curl -i -H 'Host: unknown.lab.test' http://127.0.0.1:18090/
~~~

Kỳ vọng default server đóng kết nối theo hành vi 444. Đây là một cách kiểm tra virtual host fallback, không phải biện pháp thay thế firewall.

Gọi Host hợp lệ và kiểm tra header Server:

~~~bash
curl -sSI -H 'Host: response.lab.test' http://127.0.0.1:18090/
~~~

Trong Nginx Open Source, kỳ vọng Server: nginx không kèm số version. Nếu policy yêu cầu không có header Server hoàn toàn, cần một giải pháp hỗ trợ khác; lab này không thực hiện việc xóa hoàn toàn header.

### 13.10. Dọn dẹp

~~~bash
nginx -p /tmp/nginx-response-lab/ -c conf/nginx.conf -s quit
~~~

Sau khi xác nhận Nginx lab dừng:

- Dừng Node.js server.
- Xóa thư mục /tmp/nginx-response-lab theo chính sách máy lab.
- Kiểm tra không còn listener 18090 hoặc 18091.
- Không gửi lệnh stop tới Nginx production.

## 14. Chẩn đoán theo triệu chứng

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Server header vẫn xuất hiện sau server_tokens off | Nginx Open Source vẫn gửi Server: nginx | Kiểm tra header; phân biệt ẩn version với xóa hoàn toàn |
| Error page vẫn lộ version | server_tokens chỉ đặt ở named server, lỗi xảy ra trước khi chọn virtual host | Đặt ở http context và kiểm tra default server |
| X-Powered-By vẫn xuất hiện | Upstream khác, FastCGI hoặc app thêm header sau Nginx | Xác định module và nguồn phát; dùng hide_header tương ứng |
| Server: Apache xuất hiện ở response | Có thể đã bật proxy_pass_header Server hoặc response không đi qua HTTP proxy module | Kiểm tra proxy_pass_header, FastCGI/edge và response path |
| proxy_hide_header không xóa header | Header do Nginx hoặc module khác tạo, hoặc request đi qua một location khác | Kiểm tra upstream trực tiếp và response cuối |
| Header Cache-Control biến mất | Ẩn header điều khiển cache hoặc app policy bị ghi đè | Khôi phục header cần thiết và kiểm tra cache semantics |
| Error response vẫn chứa stack trace | proxy_intercept_errors chưa bật hoặc status chưa có error_page phù hợp | Kiểm tra status, error_page và error log |
| API nhận HTML thay vì JSON khi lỗi | Dùng error page HTML cho endpoint API | Tạo error handler trả đúng content type/schema |
| Redirect lộ hostname nội bộ | Upstream Location chưa được rewrite hoặc app tạo absolute URL nội bộ | Kiểm tra Location và proxy_redirect/public base URL |
| Directory listing vẫn hiển thị | autoindex bật ở context khác hoặc response do ứng dụng tạo | Kiểm tra location và source response |
| File backup vẫn tải được | File nằm trong web root hoặc location static quá rộng | Loại file khỏi deploy artifact và giới hạn root/alias |
| /metrics hoặc /debug public | Listener/path chưa có ACL hoặc authentication | Kiểm tra network route, bind, allow/deny và auth |
| Header security biến mất trong một location | add_header ở location làm mất kế thừa theo quy tắc truyền thống | Khai báo đủ header hoặc dùng add_header_inherit nếu phiên bản hỗ trợ |
| Cookie không còn hoạt động sau khi lọc | Đã ẩn Set-Cookie hoặc rewrite domain/path sai | Khôi phục cookie và kiểm tra browser/session |
| Client không có request ID để báo lỗi | Error page chung không có correlation ID | Thiết kế request ID an toàn và liên kết với log nội bộ |

### 14.1. Quy trình điều tra một header đáng ngờ

1. Dùng curl gọi trực tiếp upstream trong mạng lab hoặc môi trường được phép.
2. Gọi cùng request qua Nginx.
3. So sánh status, response headers và body.
4. Xác định header được upstream, Nginx hay edge proxy tạo.
5. Kiểm tra request đã đi vào server/location nào.
6. Kiểm tra proxy_hide_header hoặc hide_header tương ứng.
7. Kiểm tra proxy_pass_header và các module có thể thêm header.
8. Kiểm tra header ở response cuối từ CDN/load balancer.
9. Thử cả response thành công, 3xx, 4xx và 5xx.
10. Xác nhận không làm hỏng cookie, cache, CORS, content type hoặc API contract.

### 14.2. Phân biệt lỗi cấu hình và thông tin leak

Một header có tên kỹ thuật không tự động là vulnerability. Đánh giá theo câu hỏi:

- Nó tiết lộ thông tin gì?
- Thông tin đó có public theo thiết kế không?
- Có giúp xác định phiên bản hoặc topology nội bộ không?
- Client có thể dùng thông tin đó để vượt qua kiểm soát nào không?
- Header có cần cho cache, authentication, browser hoặc debugging không?
- Có thể giữ một request ID an toàn thay cho hostname/stack trace không?

Không xóa header hàng loạt khi chưa hiểu tác động.

## 15. Checklist trước khi triển khai

### Server identity và response headers

1. Đặt server_tokens off ở http context.
2. Kiểm tra default server và response lỗi trước khi chọn virtual host.
3. Xác nhận Open Source vẫn gửi Server: nginx.
4. Không bật server_tokens build trên public listener nếu không cần.
5. Xác định header do Nginx tạo và header do upstream tạo.
6. Ẩn X-Powered-By, X-Generator và header debug không cần bằng directive đúng module.
7. Không bật proxy_pass_header Server ngoài yêu cầu rõ.
8. Không dùng add_header để giả định xóa header có sẵn.

### Error response và filesystem

9. Tắt debug mode ở ứng dụng.
10. Không trả stack trace, SQL, secret hoặc filesystem path.
11. Chỉ intercept status lỗi có policy rõ.
12. Giữ status code đúng với API/client semantics.
13. Dùng error page chung và internal location.
14. Giữ autoindex off.
15. Không đặt backup, config, key, log hoặc dump trong web root.
16. Kiểm tra redirect Location không lộ hostname/port nội bộ.

### Endpoint và observability

17. Bảo vệ status, metrics, debug và health endpoint.
18. Bind endpoint nội bộ trên private/management interface.
19. Giới hạn nguồn truy cập và yêu cầu authentication phù hợp.
20. Không trả nội dung log hoặc cấu hình qua public endpoint.
21. Không log Authorization, cookie hoặc secret.
22. Dùng request ID an toàn để liên kết response lỗi với log.

### Kiểm thử

23. Test response 200, 302, 403, 404, 500, 502 và 504.
24. Test Host hợp lệ và Host không hợp lệ.
25. Test trực tiếp upstream và qua Nginx.
26. Test HTTP/1.1 và HTTP/2 nếu triển khai hỗ trợ.
27. Kiểm tra cookie, cache, CORS và content type sau khi thay header.
28. Chạy nginx -t trước reload.
29. Theo dõi log và error rate sau rollout.
30. Có rollback nếu response contract bị thay đổi.

~~~mermaid
flowchart TD
    A["Nhận diện thông tin trong response"] --> B{"Nguồn phát?"}
    B -->|"Nginx"| C["server_tokens / default server"]
    B -->|"HTTP upstream"| D["proxy_hide_header"]
    B -->|"FastCGI hoặc module khác"| E["hide_header đúng module"]
    B -->|"Ứng dụng body"| F["Tắt debug / error handler"]
    B -->|"Redirect"| G["Public base URL / proxy_redirect"]
    C --> H["Kiểm thử response"]
    D --> H
    E --> H
    F --> H
    G --> H
    H --> I{"Có lộ dữ liệu hoặc hỏng contract?"}
    I -->|"Có"| J["Điều chỉnh policy và test lại"]
    I -->|"Không"| K["Rollout và giám sát"]
~~~

## 16. Câu hỏi tự kiểm tra

**Câu 1.** server_tokens off ẩn những thông tin nào?

**Câu 2.** Vì sao Server: nginx vẫn xuất hiện sau khi đặt server_tokens off trên Nginx Open Source?

**Câu 3.** server_tokens cần được đặt ở đâu để policy áp dụng cả lỗi trước khi chọn virtual host?

**Câu 4.** server_tokens build có thể tiết lộ thêm thông tin gì?

**Câu 5.** Vì sao không thể dùng proxy_hide_header để xóa Server header do Nginx tự tạo?

**Câu 6.** Những upstream headers nào Nginx HTTP proxy mặc định không chuyển tiếp?

**Câu 7.** proxy_hide_header phù hợp với X-Powered-By trong trường hợp nào?

**Câu 8.** Nếu response đến từ FastCGI, nên dùng directive nào?

**Câu 9.** Vì sao nên tắt framework debug mode tại ứng dụng thay vì chỉ thay error page ở Nginx?

**Câu 10.** proxy_intercept_errors on có tác dụng gì?

**Câu 11.** Vì sao không nên đổi mọi lỗi 500/502/503/504 thành HTTP 200?

**Câu 12.** internal location giúp bảo vệ error page như thế nào?

**Câu 13.** Vì sao API không nên nhận trang lỗi HTML nếu contract yêu cầu JSON?

**Câu 14.** proxy_redirect có thể xử lý loại header nào?

**Câu 15.** Vì sao không nên xóa Set-Cookie chỉ để giảm thông tin?

**Câu 16.** autoindex off có ngăn mọi file backup bị tải không?

**Câu 17.** Vì sao status/metrics/debug endpoint cần private bind hoặc ACL?

**Câu 18.** add_header có xóa header đã tồn tại không?

**Câu 19.** Quy tắc kế thừa add_header truyền thống hoạt động thế nào?

**Câu 20.** Khi nào add_header_inherit merge được hỗ trợ?

**Câu 21.** Vì sao request ID có thể hữu ích hơn việc trả stack trace?

**Câu 22.** Làm thế nào xác định một header được tạo bởi upstream hay Nginx?

### Đáp án tham khảo

1. Ẩn số phiên bản Nginx khỏi Server header và error page do Nginx tạo.
2. Nginx Open Source vẫn gửi tên sản phẩm; off chỉ ẩn version.
3. Nên đặt ở http context hoặc bảo đảm default server có policy tương ứng.
4. Build name cùng version, làm tăng khả năng fingerprinting.
5. proxy_hide_header chỉ ẩn header từ upstream; Server của Nginx được tạo ở response header filter riêng.
6. Date, Server, X-Pad và các header X-Accel- theo mặc định của HTTP proxy module.
7. Khi HTTP upstream gửi X-Powered-By và client không cần header đó.
8. fastcgi_hide_header.
9. Vì ứng dụng còn có thể lộ stack trace hoặc secret trong body, kể cả khi header/error page của Nginx đã được lọc.
10. Cho phép Nginx xử lý response lỗi từ upstream bằng error_page theo status được cấu hình.
11. Vì client, monitoring, cache và retry policy sẽ hiểu sai rằng request thành công.
12. Client gọi trực tiếp URI error page nhận 404; Nginx vẫn có thể internal redirect tới URI đó.
13. Vì làm hỏng API response schema và client parsing.
14. Location và Refresh response headers từ upstream.
15. Vì Set-Cookie có thể cần cho session, authentication và security attributes.
16. Không. Client vẫn có thể đoán và tải file nếu file nằm trong web root và được phép đọc.
17. Vì chúng có thể tiết lộ trạng thái, topology, version và thông tin vận hành.
18. Không. add_header chỉ thêm header.
19. Header cấp cha được kế thừa nếu cấp hiện tại không có add_header riêng.
20. Từ Nginx 1.29.3.
21. Request ID cho phép tra log nội bộ mà không phải gửi thông tin kỹ thuật nhạy cảm cho client.
22. So sánh response trực tiếp upstream với response qua Nginx, rồi kiểm tra module và location xử lý.

## 17. Tài liệu tham khảo

- [Nginx HTTP core module](https://nginx.org/en/docs/http/ngx_http_core_module.html) — server_tokens, error_page và autoindex-related core behavior.
- [Nginx HTTP proxy module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html) — proxy_hide_header, proxy_pass_header, proxy_intercept_errors, proxy_redirect và proxy cookie directives.
- [Nginx HTTP headers module](https://nginx.org/en/docs/http/ngx_http_headers_module.html) — add_header, add_header_inherit và expires.
- [Nginx HTTP autoindex module](https://nginx.org/en/docs/http/ngx_http_autoindex_module.html) — directory listing.
- [Nginx HTTP log module](https://nginx.org/en/docs/http/ngx_http_log_module.html) — log_format và access_log.
- [Nginx FastCGI module](https://nginx.org/en/docs/http/ngx_http_fastcgi_module.html) — fastcgi_hide_header.
- [OWASP Error Handling Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Error_Handling_Cheat_Sheet.html) — không trả thông tin debug và exception nội bộ cho người dùng.
- [OWASP Information Exposure](https://owasp.org/www-community/vulnerabilities/Information_exposure) — các dạng thông tin kỹ thuật có thể bị lộ.

**Kết luận:** giảm lộ thông tin cần xử lý đúng nguồn phát. server_tokens off ẩn version Nginx nhưng không xóa Server header trên bản Open Source; proxy_hide_header xử lý header từ HTTP upstream; error_page và proxy_intercept_errors giúp chuẩn hóa một số lỗi; ứng dụng phải tự tắt debug và loại thông tin nhạy cảm khỏi response body. Giữ lại các header cần cho cookie, cache và API contract, bảo vệ endpoint chẩn đoán, rồi kiểm tra response thực tế ở cả upstream, Nginx và edge trước khi rollout.
