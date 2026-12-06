# Log có điều kiện bằng map và giảm log cho yêu cầu không cần thiết

## 1. Vì sao cần log có điều kiện?

Trong module **NETWORK_PROXY_NGINX**, Nginx được thực hành làm web server và reverse proxy với virtual host, location, upstream, cân bằng tải, TLS/HTTPS, cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước các backend. Access log giúp theo dõi request, status HTTP, thời gian xử lý và phản hồi từ upstream. Tuy nhiên, không phải request nào cũng cần ghi thành một dòng log có cùng mức độ chi tiết.

Một hệ thống có thể nhận hàng nghìn health check mỗi phút từ load balancer, CDN và hệ thống monitoring. Static asset như ảnh, CSS và JavaScript cũng có thể tạo phần lớn access log dù các request này thường trả về thành công. Nếu ghi tất cả với cùng mức độ, log sẽ phình nhanh, tăng I/O, tốn dung lượng lưu trữ và làm các sự kiện cần điều tra khó tìm hơn.

Nginx hỗ trợ **log có điều kiện** bằng tham số **if=** của directive **access_log**. Có thể kết hợp với directive **map** để tạo biến quyết định request nào được ghi. Ví dụ, có thể bỏ qua các health check thành công và static asset trả về 2xx/304, nhưng vẫn ghi health check lỗi, asset 404 và response 5xx.

Điểm quan trọng là chỉ bỏ log những request có giá trị chẩn đoán thấp và đã có cách quan sát thay thế. Nếu bỏ toàn bộ health check, ta có thể mất dấu hiệu backend không khỏe. Nếu bỏ tất cả 2xx, ta có thể mất dữ liệu về hoạt động người dùng và SLO. Policy cần dựa trên URI, status, method và mục đích vận hành.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt access log và error log của Nginx.
2. Giải thích cách map tạo biến quyết định log.
3. Dùng access_log với if=$variable để ghi log có điều kiện.
4. Bỏ qua health check thành công nhưng vẫn ghi lỗi.
5. Giảm log cho static asset thành công và response 304.
6. Giữ lại log 4xx, 5xx, redirect và các request cần điều tra.
7. Hiểu quy tắc kế thừa access_log giữa http, server và location.
8. Tạo JSON access log an toàn với escape=json.
9. Tránh ghi token, cookie, query string nhạy cảm và request body.
10. Phân biệt điều kiện của access log với cấu hình error log.
11. Dùng buffering, flush và log rotation đúng cách.
12. Kiểm thử policy log bằng curl, log file và các tình huống lỗi.

## 2. Access log và error log khác nhau thế nào?

Nginx có hai loại log thường dùng:

| Loại log | Ghi nhận | Ví dụ |
| --- | --- | --- |
| Access log | Mỗi HTTP request theo format được cấu hình | Method, URI, status, client IP, request time, upstream status. |
| Error log | Sự kiện và lỗi trong quá trình Nginx xử lý | Kết nối upstream thất bại, timeout, lỗi cấu hình, lỗi đọc/ghi file. |

### 2.1. Access log

Directive **access_log** xác định file, format và tùy chọn ghi:

~~~nginx
http {
    log_format main
        '$remote_addr - $remote_user [$time_local] '
        '"$request" $status $body_bytes_sent '
        '"$http_referer" "$http_user_agent"';

    access_log /var/log/nginx/access.log main;
}
~~~

Ví dụ một dòng log:

~~~text
203.0.113.10 - - [06/Dec/2026:10:15:30 +0700] "GET /api/items HTTP/1.1" 200 512 "-" "curl/8.0"
~~~

Access log thường dùng để đếm request, phân tích traffic, theo dõi status code, đo request time và upstream response time, phát hiện endpoint bị gọi quá nhiều và điều tra request bất thường.

### 2.2. Error log

Directive **error_log** cấu hình file và mức độ nghiêm trọng:

~~~nginx
error_log /var/log/nginx/error.log warn;
~~~

Các mức thường gặp, từ ít nghiêm trọng tới chi tiết hơn:

- emerg
- alert
- crit
- error
- warn
- notice
- info
- debug

Mức được chọn sẽ ghi các thông điệp có mức độ tương ứng và nghiêm trọng hơn. Ví dụ warn giữ lại warn, error, crit, alert và emerg.

debug yêu cầu binary được build với tùy chọn **--with-debug**; không bật debug toàn cục lâu dài trên hệ thống nhiều traffic vì lượng log có thể rất lớn.

### 2.3. access_log if không điều khiển error_log

Tham số **if=** là tùy chọn của access_log. Nó không phải cơ chế lọc điều kiện cho error_log.

~~~nginx
access_log /var/log/nginx/access.log main if=$write_access_log;
error_log /var/log/nginx/error.log warn;
~~~

Dòng access log có thể bị bỏ qua theo biến write_access_log, trong khi error log vẫn hoạt động theo mức warn.

Một request bị bỏ khỏi access log vẫn có thể tạo error log nếu Nginx gặp lỗi. Ngược lại, một HTTP 404 hợp lệ không nhất thiết tạo error log, nhưng vẫn có thể được ghi trong access log.

## 3. Directive map hoạt động ra sao?

Directive **map** tạo một biến mới dựa trên giá trị của một hoặc nhiều biến nguồn. Nó được khai báo trong context **http**.

Cú pháp:

~~~nginx
map string $variable {
    default value;
    key value;
}
~~~

Ví dụ:

~~~nginx
http {
    map $status $is_error_status {
        default 0;
        ~^[45] 1;
    }
}
~~~

- $status là biến nguồn.
- $is_error_status là biến được tạo.
- Status bắt đầu bằng 4 hoặc 5 trả về 1.
- Các status khác trả về 0.

Map không trực tiếp ghi hoặc bỏ log. Nó chỉ tính giá trị biến; access_log if= mới sử dụng biến đó để quyết định ghi dòng log.

### 3.1. Map theo URI

Ví dụ nhận diện các endpoint monitoring:

~~~nginx
map $uri $is_health_uri {
    default 0;
    /healthz 1;
    /readyz  1;
}
~~~

| URI | is_health_uri |
| --- | ---: |
| /healthz | 1 |
| /readyz | 1 |
| /api/users | 0 |
| /healthz/details | 0 |

Dùng **$uri** khi muốn so khớp URI đã chuẩn hóa và không xét query string. Ví dụ /healthz?probe=1 vẫn có $uri là /healthz.

Lưu ý rằng $uri có thể thay đổi sau internal redirect, chẳng hạn khi try_files chuyển request sang một URI khác. Nếu policy phải dựa trên request target ban đầu, hãy cân nhắc $request_uri nhưng xử lý query string cẩn thận.

Nếu cần phân biệt request target ban đầu, có thể dùng **$request_uri**, nhưng biến này chứa cả query string. Tránh đưa nguyên query string vào log nếu URL có thể mang token hoặc dữ liệu cá nhân.

### 3.2. Map theo prefix và regex

Map hỗ trợ exact match, prefix mask, suffix mask và regular expression.

~~~nginx
map $uri $is_static_uri {
    default 0;
    ~^/assets/ 1;
    ~^/images/ 1;
    ~^/fonts/  1;
}
~~~

Các URI bắt đầu bằng /assets/, /images/ hoặc /fonts/ nhận giá trị 1.

Khi map có nhiều loại key, Nginx áp dụng thứ tự ưu tiên match: exact string, prefix mask dài nhất, suffix mask dài nhất, regular expression theo thứ tự khai báo, rồi tới default. Đặt regex cụ thể hơn trước regex tổng quát nếu chúng có thể cùng khớp.

### 3.3. Map kết hợp nhiều biến

Nguồn của map có thể là một chuỗi chứa nhiều biến:

~~~nginx
map "$is_health_uri:$status" $write_access_log {
    default 1;
    ~^1:2[0-9][0-9]$ 0;
}
~~~

Biến is_health_uri và status được ghép thành một giá trị để so khớp. Nếu URI là health endpoint và status là 2xx, map trả 0; các trường hợp còn lại trả 1.

Đây là cách kết hợp điều kiện mà không cần tạo nhiều nhánh if trong location.

### 3.4. Map được tính khi cần

Nginx không nhất thiết tính mọi map cho mọi request ngay khi nhận request. Biến map thường được đánh giá khi một cấu hình cần dùng đến biến đó. Vì vậy, có thể khai báo map dùng chung mà không phải tạo một nhánh xử lý riêng cho từng location.

Map chỉ có thể khai báo trong context http, không đặt trực tiếp trong server hoặc location. Nếu muốn chia sẻ policy, đặt map ở http và sử dụng biến ở các server/location cần thiết.

## 4. access_log if=: điều kiện ghi log

Cú pháp:

~~~nginx
access_log path [format [buffer=size] [gzip[=level]] [flush=time]] [if=condition];
~~~

Ví dụ:

~~~nginx
map $status $write_access_log {
    default 1;
    ~^[23] 0;
}

server {
    access_log /var/log/nginx/access.log main if=$write_access_log;
}
~~~

Với điều kiện if=, Nginx không ghi request nếu giá trị điều kiện là chuỗi rỗng hoặc "0". Giá trị khác rỗng và khác "0" cho phép ghi.

Tham số if của access_log có từ Nginx **1.7.0**. Kiểm tra phiên bản bằng nginx -v nếu cấu hình cũ báo unknown parameter.

Trong ví dụ, response 2xx và 3xx không được ghi; response 4xx và 5xx được ghi. Cách này chỉ phù hợp nếu mục tiêu thật sự là bỏ toàn bộ success/redirect traffic. Với hệ thống cần phân tích hành vi người dùng hoặc SLO, thường nên dùng điều kiện hẹp hơn theo URI và status thay vì bỏ toàn bộ 2xx/3xx.

### 4.1. Dùng biến map làm điều kiện

Một mẫu rõ ràng:

~~~nginx
map $uri $skip_access_log {
    default 0;
    /healthz 1;
    /readyz  1;
}

map "$skip_access_log:$status" $write_access_log {
    default 1;
    ~^1:2[0-9][0-9]$ 0;
}
~~~

Sau đó:

~~~nginx
server {
    access_log /var/log/nginx/access.log main if=$write_access_log;
}
~~~

Chỉ health check thành công bị bỏ log. Health check trả 404, 429 hoặc 5xx vẫn được ghi để phát hiện lỗi cấu hình hoặc backend.

### 4.2. Điều kiện được đánh giá ở thời điểm ghi log

Biến $status là status cuối cùng của response. Vì vậy, map kết hợp URI và status phù hợp với access log condition.

Nếu request bị client đóng kết nối trước khi response hoàn tất, Nginx có thể ghi status 499. Vì status này không phải 2xx, request sẽ được giữ trong log theo mẫu ở trên.

### 4.3. access_log off

Có thể tắt access log tại một context:

~~~nginx
location = /healthz {
    access_log off;
    return 200 "ok\n";
}
~~~

access_log off tắt access log ở context đó. Nó không tắt error log.

Tuy nhiên, cách này cũng bỏ log khi endpoint trả lỗi hoặc bị xử lý bất thường. Nếu muốn bỏ health check thành công nhưng vẫn giữ 5xx, dùng map và if= thay vì access_log off.

## 5. Ví dụ hoàn chỉnh: bỏ log health check thành công và static asset thành công

Đây là policy thường dùng cho reverse proxy:

- Bỏ qua health check /healthz và /readyz khi status 2xx.
- Bỏ qua request dưới /assets/, /images/ và /fonts/ khi status 2xx hoặc 304.
- Vẫn ghi health check lỗi.
- Vẫn ghi static asset 404/403/5xx.
- Vẫn ghi request động, redirect và lỗi của API.

### 5.1. Khai báo map

~~~nginx
http {
    map $uri $low_value_uri {
        default 0;

        /healthz 1;
        /readyz  1;

        ~^/assets/ 1;
        ~^/images/ 1;
        ~^/fonts/  1;
    }

    map "$low_value_uri:$status" $write_access_log {
        default 1;

        # Chỉ bỏ log 2xx và 304 của các URI đã đánh dấu.
        ~^1:(2[0-9][0-9]|304)$ 0;
    }

    log_format main
        '$remote_addr [$time_iso8601] '
        '"$request_method $uri" $status '
        'bytes=$body_bytes_sent '
        'request_time=$request_time '
        'upstream=$upstream_addr '
        'upstream_status=$upstream_status '
        'upstream_time=$upstream_response_time';

    upstream application {
        server 127.0.0.1:9000;
    }

    server {
        listen 8080;
        server_name app.example.com;

        access_log /var/log/nginx/app-access.log main if=$write_access_log;
        error_log /var/log/nginx/app-error.log warn;

        location / {
            proxy_pass http://application;
        }
    }
}
~~~

### 5.2. Bảng hành vi

| URI | Status | low_value_uri | write_access_log | Kết quả |
| --- | ---: | ---: | ---: | --- |
| /healthz | 200 | 1 | 0 | Bỏ log |
| /readyz | 204 | 1 | 0 | Bỏ log |
| /healthz | 503 | 1 | 1 | Ghi log |
| /assets/app.css | 200 | 1 | 0 | Bỏ log |
| /assets/missing.css | 404 | 1 | 1 | Ghi log |
| /images/logo.svg | 304 | 1 | 0 | Bỏ log |
| /images/private.png | 403 | 1 | 1 | Ghi log |
| /api/orders | 200 | 0 | 1 | Ghi log |
| /api/orders | 500 | 0 | 1 | Ghi log |
| /login | 302 | 0 | 1 | Ghi log |

### 5.3. Vì sao không bỏ toàn bộ status 2xx?

Request API trả 200 có thể là tín hiệu quan trọng để đo traffic, latency và hành vi sử dụng. Nếu bỏ toàn bộ 2xx, log sẽ không còn phản ánh số request thành công của ứng dụng.

Policy theo URI + status giúp giảm log có chọn lọc, đồng thời giữ lại các request có giá trị vận hành.

### 5.4. Vì sao vẫn ghi asset lỗi?

Static asset 404 có thể cho thấy frontend đang tham chiếu file đã bị xóa, deploy HTML và asset không đồng bộ, CDN/browser giữ manifest cũ, sai root/alias hoặc một request đang dò tìm file nhạy cảm.

Nếu bỏ toàn bộ log trong /assets/, những dấu hiệu này sẽ biến mất. Vì vậy, chỉ bỏ các response thành công và 304.

## 6. Map theo method, status và endpoint

Có thể bổ sung điều kiện method nếu health check chỉ được gửi bằng GET/HEAD.

~~~nginx
map "$request_method:$uri" $is_health_probe {
    default 0;
    "GET:/healthz"  1;
    "HEAD:/healthz" 1;
    "GET:/readyz"   1;
    "HEAD:/readyz"  1;
}

map "$is_health_probe:$status" $write_access_log {
    default 1;
    ~^1:2[0-9][0-9]$ 0;
}
~~~

Với cấu hình này, POST tới /healthz vẫn được ghi log. Điều đó hữu ích nếu endpoint chỉ định nghĩa GET/HEAD và muốn phát hiện client gọi sai method.

Không dùng User-Agent làm tín hiệu duy nhất để nhận diện health check vì User-Agent có thể được client tự khai. URI/method và nguồn mạng đã xác minh thường đáng tin hơn.

### 6.1. Bỏ log OPTIONS preflight thành công?

Một API có thể nhận nhiều CORS preflight request OPTIONS. Có thể bỏ log các preflight thành công nếu đã có metrics khác theo dõi và cần giảm log:

~~~nginx
map "$request_method:$status" $is_successful_options {
    default 0;
    ~^OPTIONS:2[0-9][0-9]$ 1;
}
~~~

Sau đó kết hợp với biến quyết định log. Tuy nhiên, nếu CORS bị cấu hình sai, OPTIONS 4xx có giá trị chẩn đoán cao và nên được giữ lại.

### 6.2. Bỏ log theo virtual host

Có thể tạo policy khác nhau cho từng server:

- Public website: bỏ health check và static success.
- API: giữ phần lớn request để phân tích latency/status.
- Internal metrics endpoint: giới hạn nguồn truy cập và giảm log thành công.
- Admin portal: giữ log đầy đủ theo chính sách audit.

Map có thể dùng $host kết hợp $uri và $status để phân biệt virtual host. Tránh tạo một policy chung khiến log của endpoint nhạy cảm bị bỏ ngoài ý muốn.

## 7. Quy tắc kế thừa access_log

access_log có thể khai báo ở các context http, server, location và if in location.

Quy tắc quan trọng: directive access_log được kế thừa từ cấp cha nếu và chỉ nếu cấp hiện tại không khai báo access_log riêng.

Ví dụ:

~~~nginx
http {
    access_log /var/log/nginx/global.log main;

    server {
        access_log /var/log/nginx/app.log main if=$write_access_log;

        location /api/ {
            proxy_pass http://application;
        }

        location /admin/ {
            access_log /var/log/nginx/admin.log main;
            proxy_pass http://admin_backend;
        }
    }
}
~~~

- /api/ kế thừa access log có điều kiện ở cấp server.
- /admin/ khai báo access log riêng, vì vậy không kế thừa log ở cấp server.
- Nếu muốn /admin/ vừa ghi file riêng vừa ghi file app, phải khai báo cả hai access_log tại location đó.

Ví dụ:

~~~nginx
location /admin/ {
    access_log /var/log/nginx/app.log main if=$write_access_log;
    access_log /var/log/nginx/admin-audit.log main;

    proxy_pass http://admin_backend;
}
~~~

Hai directive ghi cùng request tới hai file theo hai điều kiện khác nhau. Hãy kiểm tra có chủ ý tránh duplicate log không cần thiết.

### 7.1. Include file cần được đặt đúng context

Nếu policy dùng chung nhiều server, có thể đưa các dòng access_log vào file include và include trong từng server/location thích hợp. map và log_format phải được khai báo trong context http; không đặt chúng trong file include được nạp ở server hoặc location.

Tổ chức file cấu hình không làm thay đổi quy tắc context của directive.

### 7.2. access_log off ở cấp con

~~~nginx
location = /metrics {
    access_log off;
}
~~~

Location này không ghi access log theo cấu hình kế thừa. Nếu muốn vẫn ghi lỗi HTTP hoặc giữ audit log riêng, hãy khai báo các access log phù hợp thay vì tắt toàn bộ.

access_log off không tắt error log và không xóa log đã ghi trước đó.

## 8. JSON access log và bảo vệ dữ liệu nhạy cảm

Log dạng JSON thuận tiện cho hệ thống thu thập như Fluent Bit, Vector, Logstash hoặc OpenTelemetry Collector. Nginx hỗ trợ escape=json trong log_format để escape ký tự đặc biệt.

Ví dụ:

~~~nginx
log_format access_json escape=json
    '{'
      '"time":"$time_iso8601",'
      '"request_id":"$request_id",'
      '"client_ip":"$remote_addr",'
      '"method":"$request_method",'
      '"uri":"$uri",'
      '"status":$status,'
      '"bytes_sent":$body_bytes_sent,'
      '"request_time":"$request_time",'
      '"upstream_addr":"$upstream_addr",'
      '"upstream_status":"$upstream_status",'
      '"upstream_response_time":"$upstream_response_time"'
    '}';
~~~

Dùng $uri thay cho $request_uri nếu không cần query string. $request_uri có thể chứa token hoặc dữ liệu cá nhân được gửi trong query parameter.

### 8.1. Những dữ liệu không nên ghi trực tiếp

Tránh ghi:

- Authorization header.
- Cookie hoặc session ID.
- CSRF token.
- API key.
- Password.
- Request body chứa thông tin cá nhân.
- Query string nếu có thể chứa token hoặc thông tin nhạy cảm.
- Header định danh nội bộ nếu không cần thiết.

Ngay cả khi log được lưu trong hệ thống nội bộ, log có thể được chuyển tiếp tới nhiều dịch vụ, bản sao lưu và nhóm vận hành. Hãy giảm dữ liệu nhạy cảm ngay từ nguồn.

### 8.2. URI có thể vẫn chứa dữ liệu cá nhân

$uri không có query string, nhưng path vẫn có thể chứa email, user ID hoặc mã định danh. Nếu URL của ứng dụng đặt dữ liệu cá nhân trong path, cần dùng route template hoặc một biến đã chuẩn hóa thay vì ghi URI thô.

Ví dụ log route:

~~~text
/api/users/:user_id/orders
~~~

thay vì một URL chứa user ID thực. Có thể chuẩn hóa ở gateway hoặc ứng dụng và gửi một route label đáng tin cậy. Không dùng regex tùy tiện để xóa mọi đoạn số vì có thể làm mất thông tin cần chẩn đoán.

### 8.3. escape=json không phải data redaction

escape=json chỉ escape ký tự để dữ liệu hợp lệ trong JSON. Nó không che password, cookie, token hay dữ liệu cá nhân. Phải chọn trường log an toàn trước khi định dạng.

### 8.4. Version hỗ trợ escape=json

Tùy chọn escape=json được hỗ trợ từ Nginx 1.11.8. Với binary cũ, kiểm tra tài liệu phiên bản và chọn format phù hợp; không giả định mọi package cũ hỗ trợ tùy chọn này.

## 9. Buffering và gzip cho access log

Khi lượng request lớn, có thể buffer log để giảm số lần ghi nhỏ vào filesystem:

~~~nginx
access_log /var/log/nginx/access.json access_json
    buffer=32k flush=5s if=$write_access_log;
~~~

- buffer=32k: ghi log qua buffer có kích thước 32 KB.
- flush=5s: flush buffer theo khoảng thời gian tối đa được cấu hình.
- if=$write_access_log: chỉ các request đủ điều kiện mới được đưa vào log.

Có thể dùng gzip nếu Nginx được build với hỗ trợ zlib:

~~~nginx
access_log /var/log/nginx/access.json access_json
    buffer=32k gzip=5 flush=5s if=$write_access_log;
~~~

Nén giảm dung lượng ghi nhưng tiêu tốn CPU. Đo trước khi bật trên hệ thống có traffic lớn.

Buffering có trade-off: nếu worker/process gặp sự cố trước khi buffer được flush, một phần log đang nằm trong buffer có thể chưa được ghi ra file. Không dùng buffering lớn nếu yêu cầu audit cần ghi bền vững ngay từng sự kiện.

### 9.1. Khi nào không nên buffer?

- Audit log có yêu cầu durability nghiêm ngặt.
- Hệ thống cần xem log gần như tức thời.
- Dung lượng request thấp và buffering không mang lại lợi ích rõ.
- Log đang được tail bởi một quy trình phụ thuộc vào từng dòng tức thời.

Với audit nghiệp vụ, nên ghi sự kiện từ ứng dụng hoặc hệ thống audit chuyên dụng có cơ chế đảm bảo ghi nhận, thay vì chỉ dựa vào access log buffer.

## 10. Phân biệt access log suppression với metrics

Bỏ một request khỏi access log không có nghĩa request đó không xảy ra. Nginx vẫn xử lý request; biến log chỉ quyết định có ghi dòng access log hay không.

Nếu bỏ health check thành công, vẫn cần một cách quan sát:

- Monitoring bên ngoài đo endpoint health.
- Load balancer theo dõi trạng thái backend.
- Metrics exporter thu thập request/connection counters.
- Alert khi health check thất bại hoặc backend bị đánh dấu unhealthy.
- Log giữ lại các response lỗi của health endpoint.

Không dùng access log làm nguồn dữ liệu duy nhất cho mọi chỉ số. Một policy giảm log có thể làm số dòng log thấp hơn số request thực tế; dashboard phải hiểu điều này.

## 11. Giảm log static assets mà vẫn giữ dấu hiệu lỗi

Static assets có thể chiếm phần lớn request. Một policy thường dùng:

~~~nginx
map $uri $is_static {
    default 0;
    ~^/assets/ 1;
    ~^/images/ 1;
    ~^/fonts/ 1;
}

map "$is_static:$status" $write_access_log {
    default 1;
    ~^1:(2[0-9][0-9]|304)$ 0;
}
~~~

Hành vi:

- Static 200/206/204/304 bị bỏ log.
- Static 403/404/5xx vẫn được ghi.
- API và HTML dynamic vẫn được ghi mọi status.
- Redirect static 301/302 vẫn được ghi để phát hiện cấu hình cache/URL.

Nếu muốn bỏ cả redirect static, mở rộng nhóm status thành 2xx, 3xx hoặc 304 theo policy. Không thêm tất cả status vào nhóm bỏ log nếu redirect có ý nghĩa với việc chẩn đoán.

## 12. Giảm log health checks mà vẫn phát hiện lỗi

Health check có thể được gửi mỗi giây từ nhiều node. Một cấu hình:

~~~nginx
map $uri $is_health {
    default 0;
    /healthz 1;
    /readyz  1;
}

map "$is_health:$status" $write_access_log {
    default 1;
    ~^1:2[0-9][0-9]$ 0;
}
~~~

Có thể tách readiness và liveness nếu chúng có ý nghĩa khác nhau:

- Liveness: process còn hoạt động; không nhất thiết kiểm tra mọi dependency.
- Readiness: instance có thể nhận traffic; có thể kiểm tra dependency cần thiết.
- Startup probe: ứng dụng đã khởi động xong hay chưa.

Nginx chỉ lọc log theo endpoint/status. Ý nghĩa health check phải được thiết kế trong ứng dụng, orchestration hoặc load balancer. Không để health endpoint trả 200 chỉ vì Nginx còn sống trong khi backend đã mất khả năng phục vụ, nếu mục tiêu là kiểm tra readiness của ứng dụng.

### 12.1. Đừng dùng User-Agent làm điều kiện duy nhất

Một health check có thể gửi User-Agent riêng, nhưng client khác có thể giả mạo giá trị đó. Nếu cần nhận diện nguồn probe, kết hợp endpoint riêng, mạng nguồn tin cậy và policy của load balancer.

## 13. Tách access log theo virtual host và loại traffic

Nginx cho phép nhiều access log trong cùng context:

~~~nginx
server {
    access_log /var/log/nginx/app-access.log main if=$write_access_log;
    access_log /var/log/nginx/app-json.log access_json if=$write_access_log;

    location /api/ {
        proxy_pass http://application;
    }
}
~~~

Cùng một request có thể được ghi vào nhiều file. Điều này hữu ích khi cần một log dễ đọc cho vận hành và một log JSON cho pipeline phân tích, nhưng làm tăng I/O và dung lượng.

Nếu một location khai báo access_log riêng, nó không tự động kế thừa các access_log từ server. Hãy khai báo đầy đủ các đích log cần thiết.

### 13.1. Tách security/audit traffic

Có thể dùng log riêng cho request nhạy cảm:

- /admin/
- /login
- /oauth/
- /api/payment/
- Các endpoint thay đổi quyền hoặc dữ liệu quan trọng.

Không bỏ log các endpoint này chỉ vì chúng có status 2xx. Cần bảo đảm log không chứa password/token và có retention/access control phù hợp.

## 14. Log rotation và quản lý dung lượng

Conditional logging giảm lượng log sinh ra, nhưng không thay thế log rotation.

Một hệ thống vận hành cần rotation theo ngày hoặc dung lượng, nén log cũ, retention phù hợp yêu cầu pháp lý/vận hành, quyền đọc file log tối thiểu, monitoring dung lượng filesystem và quy trình reopen log sau khi file được rotate.

Trên Linux, Nginx có thể reopen log file khi nhận tín hiệu USR1 từ master process. Cách thực hiện phổ biến:

~~~bash
sudo nginx -s reopen
~~~

Hoặc dùng logrotate với postrotate script phù hợp package. Xác nhận user/process và đường dẫn log thực tế của hệ thống trước khi cấu hình.

Không xóa file log đang được process mở mà không hiểu cơ chế rotation; process có thể tiếp tục ghi vào file descriptor cũ.

## 15. Những lỗi thường gặp khi dùng map và access_log if

### 15.1. Map đặt sai context

map phải ở http. Đặt trong server hoặc location sẽ gây lỗi cấu hình.

### 15.2. Biến map không được sử dụng

Khai báo map không tự thay đổi log. Phải tham chiếu biến trong access_log if= hoặc một directive khác.

### 15.3. Điều kiện trả về chuỗi rỗng

access_log if= bỏ log nếu điều kiện là chuỗi rỗng hoặc "0". Nếu map có default rỗng ngoài dự kiến, request có thể không được ghi.

Dùng default 1 cho biến write-log nếu policy là mặc định ghi, rồi chỉ trả 0 cho nhóm cần bỏ log.

### 15.4. Regex không khớp do URI/query

Nếu map dùng $uri, query string không tham gia match. Nếu map dùng $request_uri, query string có tham gia. Kiểm tra biến nguồn bằng log tạm hoặc endpoint thử nghiệm.

### 15.5. Location khai báo access_log riêng

Location có access_log riêng không kế thừa access_log từ server. Điều này có thể làm mất conditional log ngoài dự kiến hoặc khiến request được ghi hai lần nếu cấu hình nhiều đích.

### 15.6. Bỏ log quá rộng

Ví dụ map theo $status và bỏ mọi 2xx có thể làm mất dữ liệu request thành công quan trọng. Hãy giới hạn policy theo URI, method và status.

### 15.7. Nhầm error_log với access_log

access_log if= không lọc error_log. Nếu muốn giảm error log, phải chọn level phù hợp và sửa nguyên nhân tạo lỗi; không dùng map hoặc access_log condition để giả định error log cũng bị lọc.

## 16. Lab: cấu hình conditional access log

Lab này tạo một Nginx local có health endpoint, static assets và API upstream. Mục tiêu là xác nhận response thành công ở nhóm ít giá trị không tạo access log, trong khi lỗi vẫn được giữ lại.

### 16.1. Sơ đồ

~~~text
curl / monitor
      |
      v
Nginx :8080
  |       |        |
  |       |        +--> API upstream :9000
  |       |
  |       +--> static files
  |
  +--> /healthz and /readyz
      |
      v
Conditional access log
~~~

Điều kiện:

- Nginx có HTTP core/proxy module.
- Một thư mục static lab có ít nhất một file CSS/ảnh.
- Một backend thử nghiệm ở 127.0.0.1:9000.
- Có quyền đọc access log của Nginx lab.

### 16.2. Cấu hình Nginx

~~~nginx
worker_processes 1;

events {
    worker_connections 1024;
}

http {
    map $uri $low_value_uri {
        default 0;
        /healthz 1;
        /readyz 1;
        ~^/assets/ 1;
    }

    map "$low_value_uri:$status" $write_access_log {
        default 1;
        ~^1:(2[0-9][0-9]|304)$ 0;
    }

    log_format lab
        '$time_iso8601 '
        'client=$remote_addr '
        'method=$request_method '
        'uri="$uri" '
        'status=$status '
        'request_time=$request_time '
        'upstream=$upstream_addr '
        'upstream_status=$upstream_status';

    upstream lab_api {
        server 127.0.0.1:9000;
    }

    server {
        listen 127.0.0.1:8080;
        server_name localhost;

        access_log /var/log/nginx/conditional-lab.log lab if=$write_access_log;
        error_log /var/log/nginx/conditional-lab-error.log warn;

        location = /healthz {
            default_type text/plain;
            return 200 "ok\n";
        }

        location = /readyz {
            default_type text/plain;
            return 204;
        }

        location /assets/ {
            alias /srv/www/log-lab/assets/;
        }

        location /api/ {
            proxy_pass http://lab_api;
        }
    }
}
~~~

Thay đường dẫn /srv/www/log-lab/assets/ bằng thư mục lab thực tế. Tạo file app.css để thử response 200 và gọi một file không tồn tại để thử 404.

### 16.3. Kiểm tra cấu hình

~~~bash
sudo nginx -t
sudo nginx -s reload
~~~

Nếu Nginx chạy với config prefix riêng, dùng đúng binary và file config mà service lab đang sử dụng.

### 16.4. Gửi health check thành công

~~~bash
curl -i http://127.0.0.1:8080/healthz
curl -i http://127.0.0.1:8080/readyz
~~~

Cả hai response là 2xx. Theo map, write_access_log bằng 0, nên access log không ghi các request này.

### 16.5. Gửi static asset thành công và thất bại

~~~bash
curl -i http://127.0.0.1:8080/assets/app.css
curl -i http://127.0.0.1:8080/assets/missing.css
~~~

- app.css trả 200 và không được ghi.
- missing.css trả 404 và phải được ghi.

### 16.6. Gửi request API

~~~bash
curl -i http://127.0.0.1:8080/api/ping
~~~

Request API có low_value_uri bằng 0, nên được ghi bất kể status. Thử cả response 200 và 500 từ backend.

### 16.7. Đọc access log

~~~bash
sudo tail -n 50 /var/log/nginx/conditional-lab.log
~~~

Xác nhận:

- Không có /healthz hoặc /readyz thành công.
- Không có /assets/app.css status 200.
- Có /assets/missing.css status 404.
- Có request /api/ping.
- Error log vẫn hoạt động độc lập.

### 16.8. Thử đổi policy

Thêm một endpoint /metrics vào map và gửi request 200/500. Xác nhận chỉ response được chọn mới bị bỏ log. Đừng dùng access_log off nếu muốn giữ lỗi của endpoint đó.

## 17. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Không có access log cho mọi request | Map trả 0/rỗng hoặc access_log if dùng sai biến | Kiểm tra default map và điều kiện if. |
| Health check lỗi vẫn không có log | Policy bỏ toàn bộ URI hoặc location dùng access_log off | Kết hợp URI với status và giữ 4xx/5xx. |
| Static 404 không được ghi | Regex bỏ toàn bộ /assets/ | Chỉ bỏ status 2xx/304 cho static URI. |
| API 200 không có log | Map đang bỏ toàn bộ 2xx | Thu hẹp điều kiện theo URI/method. |
| Request được ghi hai lần | Nhiều access_log hoặc kế thừa/khai báo ở nhiều context | Kiểm tra nginx -T và các file include. |
| Location không dùng format log mong đợi | Location khai báo access_log riêng nên không kế thừa cấp cha | Khai báo đầy đủ access_log tại location. |
| unknown directive map | Map đặt ngoài http context hoặc binary/build không phù hợp | Kiểm tra context và nginx -V. |
| unknown parameter if | Phiên bản Nginx quá cũ hoặc cấu hình sai cú pháp | Kiểm tra nginx -v và tài liệu phiên bản. |
| JSON log không parse được | Thiếu escape=json hoặc trường log chứa ký tự đặc biệt | Dùng escape=json và kiểm tra version. |
| Log có token trong URL | Đang ghi $request hoặc $request_uri chứa query | Dùng $uri hoặc route label đã chuẩn hóa. |
| Health check biến mất khỏi mọi quan sát | Bỏ access log nhưng không có metrics/probe monitoring | Bổ sung metrics và alert độc lập. |
| Error log vẫn có dòng health check | access_log if không điều khiển error_log | Cấu hình error_log level và sửa nguồn lỗi nếu cần. |
| Log buffer không xuất hiện ngay | Buffer chưa đủ kích thước/chưa tới flush interval | Kiểm tra buffer/flush hoặc bỏ buffering trong lab. |
| Log cũ vẫn nhận dữ liệu sau rotation | Nginx chưa reopen file sau khi rotate | Dùng nginx -s reopen hoặc postrotate đúng cách. |
| Map không match URI có query | Đang dùng $uri nên query bị bỏ qua | Xác nhận mục tiêu; dùng $request_uri có kiểm soát nếu cần. |
| Map match nhầm do regex rộng | Regex tổng quát đứng trước regex cụ thể | Sắp xếp regex cụ thể trước và test các URI biên. |

### Quy trình chẩn đoán

1. Chạy nginx -T để xác nhận cấu hình thực tế đang được nạp.
2. Xác định request vào server/location nào.
3. Kiểm tra biến nguồn của map: $uri, $status, method hoặc host.
4. Kiểm tra giá trị map đầu ra bằng log tạm hoặc test endpoint.
5. Kiểm tra access_log if=$variable ở context hiệu lực.
6. Kiểm tra location có access_log riêng hoặc access_log off không.
7. Gửi thử 2xx, 304, 3xx, 4xx, 5xx và 499 nếu có thể.
8. Kiểm tra error log riêng; không suy luận từ access log.
9. Kiểm tra buffering và log rotation.
10. Kiểm tra log có query string, cookie hoặc credential nhạy cảm không.
11. Đối chiếu số request với metrics/monitoring vì request bị bỏ log vẫn được xử lý.
12. Chỉ mở rộng policy bỏ log sau khi đã kiểm tra tác động lên khả năng điều tra.

## 18. Checklist trước production

- Xác định rõ request nào có giá trị log thấp và vì sao.
- Dùng map trong context http.
- Dùng access_log if=$variable thay vì tạo nhiều nhánh rewrite phức tạp.
- Đặt default 1 để mặc định vẫn ghi log nếu policy là opt-out.
- Chỉ bỏ health check thành công; giữ lỗi 4xx/5xx.
- Chỉ bỏ static 2xx/304 nếu có metrics thay thế và vẫn giữ 404/5xx.
- Không bỏ toàn bộ 2xx của API nếu cần đo usage/SLO.
- Kiểm tra quy tắc kế thừa access_log ở server/location.
- Kiểm tra access_log off có thực sự cần thiết không.
- Giữ error_log hoạt động độc lập.
- Không log Authorization, Cookie, session ID, CSRF token hoặc request body nhạy cảm.
- Dùng escape=json khi phát JSON log và kiểm tra phiên bản hỗ trợ.
- Đánh giá buffer/flush và log rotation.
- Có metrics/alert thay thế cho nhóm request bị bỏ log.
- Kiểm thử status 2xx, 304, 3xx, 4xx và 5xx.
- So sánh số request thực tế với số dòng log trước và sau rollout.
- Có thể rollback policy bằng cách đổi map về default ghi log.

## 19. Bài tập và câu hỏi tự kiểm tra

### Bài 1. Bỏ log health check thành công

Viết map để /healthz và /readyz status 2xx không được ghi access log, nhưng status 503 vẫn được ghi. Giải thích vì sao không dùng access_log off.

### Bài 2. Bỏ log static asset

Một website phục vụ CSS, JavaScript, ảnh và font dưới các prefix /assets/, /images/, /fonts/. Viết map bỏ log status 2xx và 304 cho các prefix này, nhưng giữ 404 và 5xx.

### Bài 3. Giữ API success

Một API cần log mọi response để đo usage và latency. Hãy kết hợp policy static asset với API sao cho response 200 của API vẫn được ghi.

### Bài 4. Phân biệt access_log và error_log

Một request /healthz trả 503 nhưng access log bị bỏ. Error log có thể vẫn ghi gì? Giải thích vì sao access_log condition không ảnh hưởng error_log.

### Bài 5. Quy tắc kế thừa

Server khai báo access_log có điều kiện. Một location khai báo access_log riêng. Mô tả log nào có hiệu lực và cách ghi vào cả hai file nếu cần.

### Bài 6. Bảo vệ dữ liệu trong log

Một ứng dụng truyền access token trong query string. Vì sao log $request_uri có thể làm lộ token? Đề xuất format thay thế và cách chuẩn hóa route.

### Bài 7. Map theo method

Chỉ GET/HEAD tới health endpoint mới được bỏ log khi status 2xx. Viết map kết hợp method và URI, sau đó kết hợp với status.

### Bài 8. Log JSON

Viết một log_format JSON gồm time, request_id, client IP, method, URI, status, request time và upstream status. Không ghi raw cookie, authorization hoặc query string.

### Bài 9. Buffering

Một hệ thống có traffic lớn và access log dùng buffer=32k flush=5s. Giải thích lợi ích I/O và rủi ro nếu worker gặp sự cố trước khi buffer được flush.

### Bài 10. Kiểm thử policy

Thiết kế ma trận test gồm health 200/503, asset 200/404, API 200/500 và redirect 302. Dự đoán request nào có dòng access log.

### Câu hỏi tự kiểm tra

1. Access log và error log khác nhau ở điểm nào?
2. Directive map được khai báo trong context nào?
3. Map tạo ra biến dùng để làm gì?
4. access_log if= bỏ log khi điều kiện có giá trị nào?
5. Vì sao nên đặt default 1 cho biến write-log?
6. $uri khác $request_uri như thế nào?
7. Vì sao query string có thể làm lộ token trong log?
8. Làm thế nào bỏ health check 2xx nhưng vẫn ghi 503?
9. Vì sao không nên bỏ toàn bộ status 2xx của API?
10. Vì sao nên giữ static 404?
11. access_log off có tắt error_log không?
12. access_log ở location ảnh hưởng kế thừa như thế nào?
13. Có thể khai báo nhiều access_log trong một context không?
14. escape=json có tác dụng gì?
15. escape=json có che token hay cookie không?
16. Buffer và flush giảm I/O như thế nào?
17. Vì sao buffering có thể làm mất một phần log chưa flush?
18. Nginx reopen log file bằng cách nào?
19. map có thể thay thế authorization hoặc WAF không?
20. Vì sao cần metrics thay thế cho request bị bỏ access log?

## 20. Kiến thức cần ghi nhớ

- **access_log** ghi nhận HTTP request; **error_log** ghi sự kiện/lỗi trong quá trình Nginx xử lý.
- **map** tạo biến từ URI, status, method, host hoặc kết hợp nhiều biến; directive này phải đặt trong context http.
- **access_log if=$variable** ghi request khi điều kiện không rỗng và khác "0"; điều kiện rỗng hoặc "0" làm request không được ghi.
- Có thể kết hợp $uri và $status để bỏ health check thành công, static asset 2xx/304 nhưng vẫn giữ lỗi.
- Không bỏ toàn bộ 2xx nếu cần đo usage, latency hoặc SLO của API.
- $uri không chứa query string; $request_uri chứa request target ban đầu cùng query string và có thể chứa dữ liệu nhạy cảm.
- access_log off tắt access log ở context; không tắt error log.
- access_log được kế thừa từ cấp cha nếu cấp hiện tại không khai báo access_log riêng.
- Có thể khai báo nhiều access_log để gửi request tới nhiều đích, nhưng cần tránh duplicate ngoài ý muốn.
- escape=json giúp escape chuỗi trong JSON log; nó không redaction token, cookie hoặc dữ liệu cá nhân.
- access_log if= không áp dụng cho error_log; hai hệ thống log cần policy riêng.
- Buffer/gzip có thể giảm I/O/dung lượng nhưng tăng CPU và có trade-off về thời điểm log được ghi bền vững.
- Conditional logging không giảm số request Nginx xử lý; nó chỉ giảm số dòng access log. Cần metrics/monitoring thay thế cho nhóm request bị bỏ.
- Trước production, kiểm thử nhiều status code, xác nhận location inheritance, bảo vệ dữ liệu nhạy cảm và có rollback policy.

### Tài liệu chính thức để đối chiếu

- Nginx — ngx_http_log_module (access_log, log_format, if, buffer, gzip, flush): https://nginx.org/en/docs/http/ngx_http_log_module.html
- Nginx — ngx_http_map_module (map, map matching priority): https://nginx.org/en/docs/http/ngx_http_map_module.html
- Nginx — Core functionality (error_log): https://nginx.org/en/docs/ngx_core_module.html#error_log
- Nginx — Beginner's Guide (access and error logs): https://nginx.org/en/docs/beginners_guide.html
- Nginx — Command-line switches (reopen): https://nginx.org/en/docs/switches.html

Các hostname, URI, status, đường dẫn log và giá trị buffer trong ví dụ chỉ để minh họa. Trước production, kiểm tra đúng phiên bản Nginx, map được nạp trong context http, access_log inheritance tại từng location, và đối chiếu số request với metrics trước khi bỏ một nhóm log.
