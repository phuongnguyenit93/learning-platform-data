# Ghi request ID, virtual host, phương thức, URI và mã trạng thái

## 1. Vì sao access log cần đủ ngữ cảnh?

Khi một request tới Nginx rồi được chuyển tiếp tới backend, access log là bằng chứng để trả lời những câu hỏi vận hành cơ bản:

- Request nào đã tới hệ thống và được xử lý bởi Nginx nào?
- Request thuộc virtual host nào?
- Client gọi phương thức HTTP nào và URI nào?
- Nginx trả mã trạng thái nào?
- Request có được chuyển tới upstream không, backend nào xử lý và mất bao lâu?

Nếu log chỉ ghi thời gian, IP và status, kỹ sư khó nối một lỗi từ trình duyệt qua reverse proxy tới backend. Nếu log ghi toàn bộ request một cách thiếu chọn lọc, log có thể chứa token, session ID hoặc dữ liệu cá nhân trong query string.

Trong module **NETWORK_PROXY_NGINX**, việc cấu hình access log có cấu trúc giúp theo dõi virtual host, điều tra lỗi HTTP, đối chiếu request với upstream và kết nối log giữa nhiều dịch vụ. Bài này tập trung vào request ID, virtual host, phương thức, URI và mã trạng thái; đồng thời mở rộng sang error log, định dạng JSON, log rotation và bảo vệ dữ liệu.

**Mục tiêu học tập:** sau bài này, người học có thể tạo request ID, ghi các trường cần thiết bằng `log_format`, phân biệt `$host` với `$server_name` và `$http_host`, phân biệt `$request_uri` với `$uri`, chuyển request ID tới backend, lọc log theo status và chẩn đoán một request xuyên suốt các lớp.

## 2. Access log và error log

Nginx có hai loại log chính:

| Loại log | Ghi lại điều gì? | Dùng khi nào? |
| --- | --- | --- |
| Access log | Một bản ghi cho request, gồm client, request line, status, byte và timing tùy format | Đếm request, lọc status, phân tích latency, đối chiếu backend |
| Error log | Sự kiện lỗi, cảnh báo và thông tin chẩn đoán của Nginx | Điều tra lỗi cấu hình, upstream, TLS, permission, timeout và resource |

Hai loại log bổ sung cho nhau. Access log cho biết request kết thúc thế nào; error log thường giải thích vì sao Nginx không thể xử lý hoặc chuyển tiếp request như mong đợi.

### 2.1. Cấu hình log cơ bản

~~~nginx
http {
    access_log /var/log/nginx/access.log;
    error_log  /var/log/nginx/error.log warn;
}
~~~

`access_log` có thể được khai báo ở các context `http`, `server`, `location` và một số context khác theo tài liệu Nginx. `error_log` cũng có thể đặt ở các context hỗ trợ để thay đổi đích hoặc mức log.

Nếu không khai báo `log_format` riêng, access log dùng format mặc định `combined` của Nginx. Trong thực tế, nên định nghĩa format rõ ràng để các hệ thống thu thập log có thể parse ổn định.

### 2.2. Mức log của error log

Các mức thường gặp, từ chi tiết tới nghiêm trọng:

| Mức | Ý nghĩa khái quát |
| --- | --- |
| `debug` | Thông tin rất chi tiết để điều tra; cần bản build hỗ trợ debug |
| `info` | Thông tin vận hành |
| `notice` | Sự kiện đáng chú ý |
| `warn` | Cảnh báo |
| `error` | Lỗi cần điều tra |
| `crit` | Tình trạng nghiêm trọng |
| `alert` | Cần hành động khẩn cấp |
| `emerg` | Hệ thống có thể không hoạt động |

Ví dụ:

~~~nginx
error_log /var/log/nginx/error.log warn;
~~~

Mức `warn` ghi warning trở lên. Hạ mức xuống `debug` trong production có thể tạo log rất lớn và ảnh hưởng hiệu năng; chỉ bật khi cần điều tra cụ thể và có kế hoạch tắt.

## 3. Request ID trong Nginx

### 3.1. Biến `$request_id`

Nginx cung cấp biến `$request_id`, tạo một định danh request từ 16 byte ngẫu nhiên và biểu diễn dưới dạng hexadecimal. Định danh này giúp tìm cùng một request trong access log của Nginx và log của backend.

Ví dụ cấu hình:

~~~nginx
http {
    log_format request_id_log
        '$time_iso8601 request_id=$request_id '
        'method=$request_method uri="$request_uri" status=$status';

    access_log /var/log/nginx/access.log request_id_log;
}
~~~

Mỗi request được xử lý sẽ có request ID riêng. Khi cùng một request được Nginx chuyển tới upstream, hãy gửi ID đó trong header:

~~~nginx
location / {
    proxy_set_header X-Request-ID $request_id;
    proxy_pass http://app_backend;
}
~~~

Backend có thể ghi `X-Request-ID` trong log ứng dụng để kỹ sư tìm request tương ứng ở cả hai phía.

### 3.2. Không nhầm request ID với trace ID

Request ID thường nhận diện một request trong một hop hoặc một dịch vụ. Distributed trace có thể theo dõi một hoạt động xuyên nhiều service, trong đó một trace chứa nhiều span và mỗi span có ID riêng.

Nếu hệ thống đã dùng W3C Trace Context, tiếp tục truyền và ghi `traceparent`/trace ID theo chuẩn của hệ thống tracing. Không tự tạo một định dạng trace ID riêng rồi gọi đó là W3C trace ID.

`$request_id` của Nginx có thể dùng làm correlation ID nội bộ. Nếu cần giữ trace context từ client hoặc gateway, hãy xác định proxy nào được tin cậy và để tracing layer xử lý việc kiểm tra/propagate context.

### 3.3. Client có thể gửi request ID?

Header `X-Request-ID` từ client là dữ liệu do client kiểm soát. Nếu Nginx dùng trực tiếp giá trị đó làm ID tin cậy, client có thể gửi giá trị trùng, quá dài hoặc chứa ký tự gây nhiễu log.

Mặc định an toàn cho bài lab là Nginx tự tạo `$request_id`, ghi ID đó và ghi đè header gửi tới upstream bằng ID vừa tạo. Nếu cần giữ ID do gateway đáng tin cậy cấp, hãy giới hạn nguồn bằng cấu hình trusted proxy và xác thực định dạng trước khi sử dụng.

### 3.4. Trả request ID về client

Có thể trả ID trong response header để người dùng gửi lại khi báo lỗi:

~~~nginx
server {
    add_header X-Request-ID $request_id always;
}
~~~

Tham số `always` cho phép header xuất hiện cả trên response lỗi như 4xx/5xx. Request ID không phải secret và không được dùng làm token đăng nhập hoặc bằng chứng quyền truy cập.

Lưu ý kế thừa: `add_header` ở context cha chỉ được kế thừa khi context con không khai báo `add_header` riêng. Nếu location có header riêng, hãy kiểm tra response thực tế để bảo đảm `X-Request-ID` vẫn được trả về.

## 4. Virtual host: phân biệt `$host`, `$server_name` và `$http_host`

Ba biến này có ý nghĩa khác nhau:

| Biến | Ý nghĩa |
| --- | --- |
| `$host` | Host được xác định từ request line, Host header hoặc server name phù hợp theo thứ tự Nginx |
| `$server_name` | Tên server của cấu hình virtual host đang xử lý request |
| `$http_host` | Giá trị Host header nhận từ client, có thể gồm cả port và phản ánh dữ liệu header gốc |

Ví dụ, một server block:

~~~nginx
server {
    listen 80;
    server_name app.example.test www.app.example.test;

    location / {
        return 200 "ok\n";
    }
}
~~~

Nếu client gửi `Host: www.app.example.test:8080`, `$http_host` có thể giữ cả port, `$host` là tên host đã được Nginx chọn, còn `$server_name` phản ánh tên server trong cấu hình được chọn.

### 4.1. Ghi các trường host vào log

~~~nginx
log_format vhost_log
    'host=$host server_name=$server_name http_host="$http_host" '
    'request_id=$request_id status=$status';
~~~

Ghi cả ba trường giúp phân biệt:

- Client yêu cầu hostname nào.
- Nginx chọn virtual host nào để xử lý.
- Header Host thực tế client gửi có giá trị gì.

Điều này hữu ích khi điều tra request đi nhầm default server, hostname alias, port không mong đợi hoặc header Host bất thường.

### 4.2. Không dùng Host header như danh tính đã xác thực

Host header là đầu vào của request. Nó có thể bị client tùy ý gửi tới. Dùng `$host` để phân loại virtual host và định tuyến là bình thường, nhưng không dùng nó thay cho danh tính người dùng, quyền truy cập hoặc bằng chứng client đã được xác thực.

Nếu server block có nhiều `server_name`, `$server_name` không nhất thiết cho biết chính xác alias nào client đã gõ. Dùng `$host` hoặc `$http_host` để ghi lại host client yêu cầu.

## 5. Phương thức HTTP và URI

### 5.1. Biến `$request_method`

`$request_method` ghi phương thức HTTP như `GET`, `POST`, `PUT`, `PATCH`, `DELETE` hoặc `OPTIONS`.

Ghi phương thức giúp phân tích request mix, phát hiện một route nhận nhiều request ghi hơn dự kiến và phân biệt lỗi chỉ xuất hiện ở một loại thao tác.

### 5.2. `$request_uri` và `$uri`

| Biến | Ý nghĩa |
| --- | --- |
| `$request_uri` | URI ban đầu client gửi, bao gồm query string; không thay đổi trong quá trình xử lý request |
| `$uri` | URI hiện tại đã được normalize; có thể thay đổi khi rewrite hoặc internal redirect |
| `$args` | Query string hiện tại, có thể thay đổi trong quá trình xử lý |

Ví dụ client gọi:

~~~text
GET /products/42?lang=vi&utm_source=mail HTTP/1.1
~~~

Giá trị ban đầu có thể là:

- `$request_method`: `GET`
- `$request_uri`: `/products/42?lang=vi&utm_source=mail`
- `$uri`: `/products/42`
- `$args`: `lang=vi&utm_source=mail`

Nếu rewrite chuyển URI sang `/index.php`, `$uri` có thể phản ánh URI hiện tại sau rewrite trong khi `$request_uri` vẫn giữ URI ban đầu.

### 5.3. Chọn URI nào để ghi?

- Dùng `$request_uri` khi cần biết chính xác đường dẫn và query string client gửi.
- Dùng `$uri` khi cần biết URI đã normalize/được xử lý tại thời điểm log.
- Cân nhắc bỏ query string hoặc lọc các tham số nhạy cảm nếu URI có token, email, mã reset password hoặc dữ liệu cá nhân.

Không ghi `$request` hoặc `$request_uri` một cách vô điều kiện nếu ứng dụng đặt bí mật trong query string. Log thường được lưu lâu và có nhiều người/hệ thống truy cập hơn dữ liệu nghiệp vụ.

## 6. Ghi request ID, virtual host, method, URI và status trong một format

### 6.1. Format dạng key-value

Format dạng key-value dễ đọc trực tiếp và dễ tìm bằng grep:

~~~nginx
http {
    log_format request_context
        'time=$time_iso8601 '
        'request_id=$request_id '
        'remote=$remote_addr '
        'host=$host server_name=$server_name '
        'method=$request_method '
        'uri="$uri" request_uri="$request_uri" '
        'status=$status bytes=$body_bytes_sent '
        'request_time=$request_time';

    access_log /var/log/nginx/access-context.log request_context;
}
~~~

Mỗi dòng có thể trả lời request thuộc host nào, dùng method nào, URI nào và nhận status gì. `$request_uri` được ghi thêm để so sánh với URI đã normalize.

### 6.2. Format JSON cho log collector

Khi gửi log tới Fluent Bit, Vector, Logstash hoặc nền tảng quan sát, JSON giúp parse từng trường ổn định:

~~~nginx
http {
    log_format access_json escape=json
        '{'
          '"time":"$time_iso8601",'
          '"request_id":"$request_id",'
          '"remote_addr":"$remote_addr",'
          '"host":"$host",'
          '"server_name":"$server_name",'
          '"http_host":"$http_host",'
          '"method":"$request_method",'
          '"uri":"$uri",'
          '"request_uri":"$request_uri",'
          '"status":$status,'
          '"body_bytes_sent":$body_bytes_sent,'
          '"request_time":$request_time,'
          '"upstream_addr":"$upstream_addr",'
          '"upstream_status":"$upstream_status",'
          '"upstream_response_time":"$upstream_response_time"'
        '}';

    access_log /var/log/nginx/access.json access_json;
}
~~~

`escape=json` yêu cầu Nginx escape ký tự đặc biệt trong các biến được chèn vào chuỗi JSON, chẳng hạn dấu nháy kép, dấu gạch chéo ngược và ký tự điều khiển. Tính năng này có từ Nginx 1.11.8.

Trong ví dụ, `status`, `body_bytes_sent` và `request_time` được ghi dưới dạng số; các trường có thể chứa dấu `-` hoặc nhiều giá trị như upstream được đặt trong chuỗi. Điều này giúp JSON vẫn hợp lệ khi request không đi qua upstream.

### 6.3. Kiểm tra JSON đầu ra

Lấy một dòng log và kiểm tra bằng parser JSON:

~~~bash
tail -n 1 /var/log/nginx/access.json | jq .
~~~

Nếu `jq` báo lỗi, kiểm tra dấu phẩy, dấu nháy và việc escape các biến. Không tự ghép JSON từ dữ liệu request mà bỏ qua `escape=json`.

### 6.4. Lưu ý về query string

Ví dụ JSON ở trên ghi cả `$request_uri`, bao gồm query string. Nếu query có access token, reset token, email hoặc thông tin cá nhân, hãy bỏ trường này hoặc chỉ ghi `$uri` cùng các tham số đã được cho phép. Không dựa vào việc log đã escape JSON để cho rằng dữ liệu nhạy cảm đã được bảo vệ.

## 7. Chuyển request ID qua reverse proxy

### 7.1. Gửi ID tới upstream

Một cấu hình đầy đủ hơn:

~~~nginx
upstream app_backend {
    server 10.0.0.11:8080;
    server 10.0.0.12:8080;
}

server {
    listen 443 ssl;
    server_name app.example.test;

    location / {
        proxy_set_header Host $host;
        proxy_set_header X-Request-ID $request_id;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        proxy_pass http://app_backend;
    }
}
~~~

Nginx tạo ID ở edge, ghi ID trong access log và gửi cùng giá trị tới backend. Ứng dụng backend nên ghi ID đó trong mọi log liên quan đến việc xử lý request.

### 7.2. Log upstream cùng request ID

Thêm các biến upstream vào access log:

~~~nginx
log_format proxy_trace
    'request_id=$request_id '
    'host=$host method=$request_method uri="$uri" status=$status '
    'upstream_addr="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'upstream_connect_time="$upstream_connect_time" '
    'upstream_header_time="$upstream_header_time" '
    'upstream_response_time="$upstream_response_time"';
~~~

Khai báo `log_format` này bên trong context `http`, rồi tham chiếu tên format trong `access_log`.

Các biến upstream có thể chứa nhiều giá trị nếu Nginx thử nhiều peer hoặc thực hiện nhiều lần chuyển tiếp. Giữ chúng dưới dạng chuỗi khi log để không làm hỏng parser.

`$request_time` đo thời gian từ lúc Nginx đọc byte đầu tiên của request tới khi ghi access log sau khi gửi response. `$upstream_response_time` đo thời gian nhận response từ upstream. So sánh hai trường giúp nhận biết request chậm ở phía client transfer, proxy hay backend; cần lưu ý chúng có phạm vi đo khác nhau.

### 7.3. Nếu có nhiều lớp proxy

Trong kiến trúc CDN → load balancer → Nginx → service, cần quy định một nơi tạo correlation ID và một chính sách truyền ID nhất quán. Nếu mỗi hop ghi đè ID, việc tìm một request xuyên suốt sẽ khó hơn.

Một lựa chọn là gateway tin cậy tạo ID và Nginx chỉ chấp nhận ID từ đúng mạng proxy đã tin cậy, sau khi kiểm tra định dạng. Một lựa chọn khác là Nginx tạo ID ở edge và truyền nó cho toàn bộ upstream. Không chấp nhận một header tùy ý từ Internet làm ID có thẩm quyền.

Nếu có distributed tracing, giữ `traceparent` theo W3C Trace Context song song với request ID. Hai trường phục vụ hai mục đích liên quan nhưng không đồng nhất.

## 8. Đọc mã trạng thái HTTP

Biến `$status` ghi status cuối cùng Nginx trả về cho client. Nó có thể khác `$upstream_status` nếu Nginx tạo response lỗi, xử lý internal redirect hoặc chuyển tiếp response qua nhiều lần thử upstream.

| Nhóm status | Ví dụ | Hướng điều tra |
| --- | --- | --- |
| 2xx | 200, 201, 204 | Request thành công; kiểm tra latency và payload nếu cần |
| 3xx | 301, 302, 304 | Redirect, cache validation hoặc canonical URL |
| 4xx | 400, 401, 403, 404, 429 | Request/client, auth, access policy, route hoặc rate limit |
| 5xx | 500, 502, 503, 504 | Ứng dụng, upstream, capacity, timeout hoặc gateway |

### 8.1. Biến `$status` và `$upstream_status`

- `$status` là mã response cuối cùng client nhận từ Nginx.
- `$upstream_status` là mã trạng thái nhận từ upstream server; có thể có nhiều mã nếu Nginx thử nhiều upstream.

Ví dụ:

~~~text
request_id=ab12... status=502 upstream_status="502"
request_id=cd34... status=504 upstream_status="-"
request_id=ef56... status=200 upstream_status="200"
~~~

`$upstream_status` bằng `-` có thể cho biết request không nhận được status từ upstream, ví dụ Nginx tự trả lỗi trước khi proxy hoặc không có upstream được gọi. Cần đối chiếu error log và các trường upstream timing để kết luận.

### 8.2. Status không đủ để tìm nguyên nhân

Một status 502 có thể xuất phát từ connection refused, upstream đóng kết nối, response không hợp lệ hoặc lỗi gateway khác. Một status 504 thường liên quan timeout nhưng cần xác định timeout ở giai đoạn connect, gửi request hay đọc response.

Hãy tìm request ID trong access log, sau đó tra error log và log backend bằng cùng ID. Status là điểm bắt đầu của điều tra, không phải chẩn đoán đầy đủ.

## 9. Ghi log có điều kiện và nhiều đích

### 9.1. Bỏ qua health check không cần thiết

Các health check có thể tạo lượng access log lớn nhưng ít giá trị khi điều tra. Có thể dùng `map` và tham số `if` của `access_log` để loại một route khỏi access log:

~~~nginx
http {
    map $uri $log_access {
        default 1;
        /healthz 0;
    }

    log_format request_context
        'request_id=$request_id host=$host '
        'method=$request_method uri="$uri" status=$status';

    server {
        location / {
            access_log /var/log/nginx/access.log request_context if=$log_access;
        }
    }
}
~~~

Điều kiện `if=` nhận giá trị false khi biến rỗng hoặc bằng `0`. Trong ví dụ, request tới `/healthz` không được ghi vào access log này; các URI khác vẫn được ghi.

Không bỏ qua toàn bộ request 2xx chỉ để giảm log nếu cần audit thao tác thành công hoặc điều tra hành vi người dùng. Hãy quyết định dựa trên giá trị vận hành và yêu cầu lưu trữ.

### 9.2. Ghi nhiều access log

Một request có thể được ghi vào nhiều đích:

~~~nginx
server {
    access_log /var/log/nginx/access.json access_json;
    access_log syslog:server=127.0.0.1:514,tag=nginx_access,severity=info access_json;
}
~~~

Ví dụ trên vừa ghi file cục bộ vừa gửi tới syslog receiver. Khi dùng syslog, cần xác nhận receiver lắng nghe đúng giao thức/địa chỉ, có capacity và có chính sách lưu trữ phù hợp.

### 9.3. Kế thừa access_log

Các `access_log` ở cấp trên được kế thừa nếu context hiện tại không khai báo `access_log` riêng. Nếu location khai báo một access log khác, các access log ở server/http không tự động được cộng thêm.

Khi tách log theo virtual host hoặc location, hãy kiểm tra inheritance để tránh vô tình mất log request ở một nhánh.

## 10. Buffering và hiệu năng ghi log

### 10.1. Buffered access log

Nginx có thể gom log vào buffer trước khi ghi xuống file:

~~~nginx
access_log /var/log/nginx/access.json access_json buffer=32k flush=5s;
~~~

- `buffer=32k` đặt kích thước buffer.
- `flush=5s` yêu cầu ghi buffer khi đã đủ điều kiện hoặc đã chờ tới thời gian flush.

Buffering có thể giảm số lần ghi file nhỏ và cải thiện hiệu quả I/O. Tuy nhiên, một phần log còn nằm trong bộ nhớ có thể chưa được ghi xuống đĩa nếu tiến trình hoặc host gặp sự cố đột ngột.

Không dùng buffering nếu yêu cầu audit đòi hỏi mọi record phải được ghi bền vững ngay lập tức mà chưa đánh giá cơ chế lưu trữ. Cũng cần theo dõi tốc độ ghi và dung lượng filesystem.

### 10.2. Không ghi log trùng lặp không cần thiết

Nếu khai báo nhiều access log ở cùng context, mỗi request có thể được ghi vào tất cả đích đó. Đây là hành vi có chủ đích khi cần gửi đồng thời file và syslog, nhưng cũng có thể làm tăng I/O và dung lượng nếu cấu hình trùng.

Định kỳ kiểm tra log format và đích ghi để bảo đảm mỗi bản ghi có mục đích rõ ràng.

## 11. Log rotation và quyền truy cập file

Access log tăng liên tục. Nếu không rotate, filesystem có thể đầy và ảnh hưởng cả Nginx lẫn dịch vụ khác.

### 11.1. Quy trình rotate an toàn

Với file log do Nginx mở, quy trình thường dùng là:

1. Rename file log hiện tại sang tên có timestamp hoặc số phiên bản.
2. Tạo file log mới với owner/group và permission phù hợp.
3. Yêu cầu Nginx mở lại file bằng signal `USR1` hoặc lệnh `nginx -s reopen`.
4. Xác minh Nginx ghi vào file mới và file cũ không còn được giữ mở.
5. Nén/xóa file cũ theo retention policy.

Ví dụ thao tác thủ công trên Linux:

~~~bash
sudo mv /var/log/nginx/access.log /var/log/nginx/access.log.1
sudo install -o www-data -g adm -m 0640 /dev/null /var/log/nginx/access.log
sudo nginx -s reopen
~~~

Owner/group cần phù hợp với user Nginx của bản phân phối đang dùng. Một số hệ thống có thể dùng `nginx`, `root` hoặc group khác; hãy kiểm tra trước khi áp dụng.

### 11.2. Dùng logrotate

Ví dụ cấu hình logrotate:

~~~text
/var/log/nginx/*.log {
    daily
    rotate 14
    missingok
    notifempty
    compress
    delaycompress
    create 0640 www-data adm
    sharedscripts
    postrotate
        [ -s /run/nginx.pid ] && kill -USR1 $(cat /run/nginx.pid)
    endscript
}
~~~

Đường dẫn PID và user/group phải được điều chỉnh theo hệ thống. Nếu dùng `nginx -s reopen`, bảo đảm lệnh đọc đúng PID file của instance đang chạy.

Ưu tiên rename rồi yêu cầu Nginx reopen. Cách `copytruncate` có thể làm mất hoặc trùng một phần log trong lúc copy/truncate và không phải lựa chọn tốt khi có thể gửi signal reopen.

### 11.3. Quyền file và dung lượng

- Chỉ user/group cần thiết mới được đọc log.
- Không cấp quyền ghi rộng như `0777`.
- Đặt retention theo yêu cầu vận hành, bảo mật và pháp lý.
- Theo dõi filesystem và cảnh báo trước khi log chiếm hết dung lượng.
- Nếu log được chuyển ra hệ thống tập trung, vẫn cần chính sách bảo vệ và retention ở collector.

## 12. Bảo vệ dữ liệu trong log

Access log có thể chứa địa chỉ IP, hostname, URI, query string, user agent và request ID. Một số ứng dụng còn đặt token hoặc thông tin cá nhân trong URL.

Các nguyên tắc thực tế:

1. Không ghi Authorization header, cookie, session secret hoặc body request vào access log mặc định.
2. Không ghi query string nếu có thể chứa token, mã reset hoặc dữ liệu cá nhân; ưu tiên `$uri` đã bỏ query.
3. Nếu cần một số tham số, chỉ ghi danh sách allowlist đã được kiểm tra.
4. Dùng `escape=json` cho format JSON để tránh dữ liệu request làm hỏng record.
5. Giới hạn quyền đọc, retention và việc export log.
6. Không đưa request ID vào URL hoặc dùng nó làm secret xác thực; request ID là định danh để tra cứu, không phải credential.

Escape giúp log có cấu trúc hợp lệ nhưng không ẩn dữ liệu nhạy cảm. Redaction và kiểm soát quyền truy cập vẫn là trách nhiệm riêng.

## 13. Tìm request trong log

### 13.1. Tìm theo request ID

Với format key-value:

~~~bash
grep 'request_id=8f3a...' /var/log/nginx/access-context.log
~~~

Với JSON:

~~~bash
jq --arg id '8f3a...' 'select(.request_id == $id)' \
    /var/log/nginx/access.json
~~~

Sau khi lấy được request ID, tìm cùng ID trong log backend. Nếu backend không ghi request ID, có thể phải đối chiếu bằng timestamp, method, URI, upstream address và các thông tin khác; cách này kém chính xác hơn khi traffic cao.

### 13.2. Lọc request lỗi 5xx

~~~bash
jq 'select(.status >= 500) |
    {time, request_id, host, method, uri, status,
     upstream_addr, upstream_status, request_time,
     upstream_response_time}' \
    /var/log/nginx/access.json
~~~

Có thể nhóm tiếp theo virtual host hoặc status trong hệ thống log tập trung để phát hiện một backend hoặc route đang phát sinh lỗi.

### 13.3. Lọc theo virtual host và phương thức

~~~bash
jq 'select(.host == "app.example.test" and .method == "POST") |
    {time, request_id, uri, status, request_time}' \
    /var/log/nginx/access.json
~~~

Việc log host, method, URI và status thành trường riêng giúp truy vấn mà không cần parse lại một chuỗi request line.

## 14. Kết hợp access log với error log

Access log và error log có vai trò khác nhau khi điều tra.

Ví dụ một access log:

~~~text
request_id=9a7c... host=app.example.test method=GET uri="/api/orders" status=502 upstream_status="502" upstream_addr="10.0.0.11:8080"
~~~

Error log có thể ghi sự kiện upstream tương ứng như connection refused hoặc upstream prematurely closed connection. Tìm theo timestamp, client, server, URI và upstream để đối chiếu.

### 14.1. Error log không dùng `log_format`

Directive `log_format` chỉ định dạng access log. Error log có định dạng do Nginx tạo và không thể chèn trực tiếp `$request_id` bằng một `log_format` tùy chỉnh.

Vì vậy, dùng access log làm điểm nối: lấy request ID, host, method, URI, status, upstream address và timing; sau đó đối chiếu error log ở cùng thời điểm và backend log theo header `X-Request-ID`.

### 14.2. Quy trình điều tra một request

1. Lấy request ID từ client response header hoặc access log.
2. Tìm record access log và xác nhận host, method, URI, status.
3. Kiểm tra upstream address/status/timing để biết request có tới backend hay không.
4. Tìm cùng request ID trong log backend.
5. Nếu backend không có record, xem error log Nginx để tìm lỗi kết nối, TLS, timeout hoặc cấu hình.
6. So sánh timestamp giữa các máy và bảo đảm đồng bộ thời gian (NTP/chrony).
7. Ghi lại kết luận và điều kiện tái hiện, không chỉ lưu status code.

### 14.3. Phân biệt một số trường hợp

| Access log | Error log/backend log | Hướng điều tra |
| --- | --- | --- |
| 404, không có upstream | Không có lỗi upstream | Route/location hoặc resource không tồn tại tại Nginx |
| 502, upstream status `-` | Connection refused | Backend không listen, sai port hoặc firewall reject |
| 502, upstream status `502` | Backend trả 502 | Lỗi do backend/gateway phía sau |
| 504, upstream address có giá trị | Upstream timed out | Kiểm tra connect/read/send timeout và backend latency |
| 200 nhưng request_time cao | Backend xử lý chậm hoặc response truyền lâu | So sánh upstream response time, header time và tải backend |

Đây là các hướng điều tra thường gặp, không phải quy tắc tuyệt đối. Cần đọc nội dung error log và trạng thái thực tế của upstream.

## 15. Các lỗi cấu hình logging thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Đặt `log_format` ngoài context `http` | Nginx báo lỗi cấu hình | Đưa `log_format` vào `http` |
| Dùng `$request_uri` mà không xem xét query | Log lộ token hoặc dữ liệu cá nhân | Chỉ log `$uri` hoặc redaction có kiểm soát |
| Ghi `$http_host` như hostname đã xác thực | Có thể ghi dữ liệu Host do client giả mạo | Đối chiếu `$host` và `$server_name`; không dùng Host làm danh tính |
| Không truyền request ID tới upstream | Khó tìm request trong log backend | `proxy_set_header X-Request-ID $request_id` |
| Mỗi proxy tự ghi đè request ID | Đứt mạch correlation giữa các hop | Quy định một nguồn tạo ID và chính sách tin cậy |
| Dùng JSON nhưng không escape | Dấu nháy/ký tự điều khiển làm hỏng record | Dùng `escape=json` và kiểm tra bằng parser |
| Đổi access_log trong location mà quên inheritance | Một số request không còn vào log cấp server | Rà soát access_log ở từng context |
| Không rotate log | Filesystem đầy | Cấu hình logrotate và reopen |
| Dùng `copytruncate` khi có thể reopen | Có thể mất hoặc trùng record khi rotate | Rename file và gửi USR1 |
| Bật debug quá lâu | Log quá lớn, I/O tăng | Bật trong thời gian điều tra rồi khôi phục |

## 16. Kiểm tra cấu hình và khả năng tương thích

Trước khi reload cấu hình:

~~~bash
nginx -v
nginx -V
nginx -t
~~~

- `$request_id` có từ Nginx 1.11.0.
- Tùy chọn `escape=json` trong `log_format` có từ Nginx 1.11.8.
- Module Real IP cần có trong build nếu cấu hình tin cậy địa chỉ từ proxy trung gian.

Sau khi kiểm tra cú pháp thành công, mới reload theo quy trình vận hành của môi trường:

~~~bash
sudo nginx -s reload
~~~

Sau reload, gửi một request thử nghiệm và xác nhận record mới có request ID, host, method, URI, status cùng các trường upstream cần thiết. Đọc log thực tế thay vì chỉ dựa vào việc lệnh reload trả thành công.

## 17. Thực hành lab: truy vết một request

### 17.1. Cấu hình Nginx

Trong một instance lab riêng, tạo cấu hình HTTP:

~~~nginx
http {
    log_format lab_json escape=json
        '{'
          '"time":"$time_iso8601",'
          '"request_id":"$request_id",'
          '"host":"$host",'
          '"server_name":"$server_name",'
          '"method":"$request_method",'
          '"uri":"$uri",'
          '"request_uri":"$request_uri",'
          '"status":$status'
        '}';

    server {
        listen 8080;
        server_name logs.lab.test;

        access_log /var/log/nginx/lab-access.json lab_json;
        add_header X-Request-ID $request_id always;

        location / {
            return 200 "request logged\n";
        }

        location = /missing {
            return 404 "not found\n";
        }
    }
}
~~~

`log_format` nằm trong context `http`; `server` khai báo virtual host và access log; response header giúp client nhận lại ID để đối chiếu.

### 17.2. Gửi request có host, method và URI cụ thể

~~~bash
curl -i -X POST \
  -H 'Host: logs.lab.test' \
  http://127.0.0.1:8080/orders/42?source=training
~~~

Quan sát:

- Response có header `X-Request-ID`.
- Access log có `host=logs.lab.test` và `server_name=logs.lab.test`.
- Method được ghi là `POST`.
- `uri` là đường dẫn đã normalize; `request_uri` gồm query string `source=training`.
- Status là 200.

Gửi tiếp request không tồn tại:

~~~bash
curl -i -H 'Host: logs.lab.test' http://127.0.0.1:8080/missing
~~~

Kiểm tra response header vẫn có request ID và status trong access log là 404.

### 17.3. Parse log JSON

~~~bash
tail -n 2 /var/log/nginx/lab-access.json | jq .
~~~

Mỗi dòng cần parse thành một JSON object hợp lệ. So sánh request ID ở response với trường `request_id` trong access log.

### 17.4. Thử truy vết tới backend

Nếu thêm `proxy_pass` tới một backend lab, cấu hình:

~~~nginx
location /api/ {
    proxy_set_header X-Request-ID $request_id;
    proxy_pass http://app_backend;
}
~~~

Cho backend ghi header `X-Request-ID` trong application log. Gửi một request qua Nginx rồi tìm cùng ID ở cả access log Nginx và log backend.

## 18. Checklist logging cho production

- [ ] Có access log cho các virtual host và route cần quan sát.
- [ ] Có error log với mức phù hợp, không bật debug lâu dài.
- [ ] Request ID được tạo ở một hop tin cậy và truyền nhất quán tới upstream.
- [ ] Request ID có trong access log và backend application log.
- [ ] Ghi rõ host, server_name, method, URI và status.
- [ ] Phân biệt `$request_uri` với `$uri` trước khi chọn trường log.
- [ ] Không ghi query string chứa token hoặc dữ liệu nhạy cảm.
- [ ] Dùng `escape=json` nếu format log là JSON.
- [ ] Có upstream address/status/timing khi cần điều tra reverse proxy.
- [ ] Kiểm tra inheritance của `access_log` giữa http/server/location.
- [ ] Có log rotation, retention, permission và cảnh báo dung lượng.
- [ ] Kiểm tra parser JSON và truy vấn log trước khi đưa vào collector.
- [ ] Đồng bộ thời gian giữa Nginx, backend và log collector.
- [ ] Không dùng request ID hoặc Host header làm credential/danh tính xác thực.

## 19. Bài tập tình huống và lời giải

### Bài 1 — Host và server_name khác nhau

Client gửi `Host: shop.example.test`, nhưng request rơi vào server block được khai báo `default_server`; block này dùng `server_name _` làm tên placeholder.

**Đáp án:** `$host` phản ánh host client yêu cầu; `$server_name` phản ánh tên của server block đang xử lý. `default_server` trên directive `listen` mới quyết định server block nhận request không khớp hostname; `server_name _` tự nó không tạo ra default server. Ghi cả hai để phát hiện request rơi vào default server.

### Bài 2 — URI thay đổi sau rewrite

Client gọi `/products/42?lang=vi`, Nginx rewrite sang `/index.php`.

**Đáp án:** `$request_uri` vẫn giữ URI ban đầu có query; `$uri` có thể phản ánh URI hiện tại sau rewrite. Chọn trường theo câu hỏi điều tra và cân nhắc dữ liệu nhạy cảm trong query.

### Bài 3 — Status 502 nhưng upstream_status là dấu gạch ngang

**Đáp án:** Nginx có thể đã tự tạo response trước khi nhận status từ upstream. Kiểm tra error log, upstream address và timing để xác định request có được chuyển tiếp hay không.

### Bài 4 — Không tìm thấy request ID ở backend

Access log Nginx có ID nhưng backend log không có.

**Đáp án:** kiểm tra `proxy_set_header X-Request-ID`, đường đi có thực sự qua upstream đó không, backend có ghi header vào log và request có bị chặn trước proxy hay không.

### Bài 5 — JSON log bị parse lỗi

Một request có ký tự nháy trong header Host hoặc URI khiến JSON không hợp lệ.

**Đáp án:** dùng `log_format ... escape=json`, đặt giá trị chuỗi trong dấu nháy kép và kiểm tra output bằng parser JSON.

### Bài 6 — Client gửi request ID giả

Client gửi `X-Request-ID: admin-login-123` và yêu cầu backend dùng ID đó.

**Đáp án:** không tin header tùy ý từ Internet. Nginx có thể tạo `$request_id` mới, ghi nó và ghi đè header gửi tới backend. Chỉ giữ ID từ gateway nếu nguồn đó được tin cậy và định dạng đã được kiểm tra.

### Bài 7 — Error log không có request ID

**Đáp án:** `log_format` không điều khiển error log. Dùng access log làm điểm nối và đối chiếu error log theo thời gian, client, server, URI và upstream; backend log dùng `X-Request-ID`.

### Bài 8 — Log tăng nhanh làm đầy filesystem

**Đáp án:** cấu hình logrotate, rename file và gửi USR1/reopen để Nginx mở file mới; đặt retention, compress và cảnh báo dung lượng. Không chỉ xóa file đang được Nginx mở.

## 20. Kết luận

Một access log hữu ích cần ghi đủ ngữ cảnh để tìm và hiểu request: request ID, virtual host, phương thức, URI và status. `$request_id` giúp nối access log với backend khi Nginx truyền ID qua `X-Request-ID`. `$host`, `$server_name` và `$http_host` mô tả các góc nhìn khác nhau về virtual host; `$request_uri` giữ URI ban đầu còn `$uri` có thể thay đổi trong quá trình rewrite.

Với reverse proxy, hãy ghi thêm upstream address/status/timing để phân biệt lỗi do Nginx hay backend. JSON log cần `escape=json`, log cần rotation và quyền truy cập phù hợp, còn query string cần được rà soát trước khi ghi để tránh lộ bí mật. Khi điều tra, bắt đầu từ request ID, xác nhận host/method/URI/status, rồi đối chiếu upstream, error log và backend log.

## 21. Tài liệu tham khảo

- [Nginx — ngx_http_log_module](https://nginx.org/en/docs/http/ngx_http_log_module.html): `log_format`, `access_log`, escape, buffering và conditional logging.
- [Nginx — Embedded Variables](https://nginx.org/en/docs/http/ngx_http_core_module.html#variables): `$request_id`, `$host`, `$server_name`, `$request_method`, `$request_uri`, `$uri` và `$status`.
- [Nginx — Proxy module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): `proxy_set_header` và chuyển request ID tới upstream.
- [Nginx — Core functionality](https://nginx.org/en/docs/ngx_core_module.html#error_log): cấu hình error log và mức log.
- [Nginx — Controlling Nginx](https://nginx.org/en/docs/control.html): signal USR1 để reopen log file và reload cấu hình.
- [W3C Trace Context](https://www.w3.org/TR/trace-context/): chuẩn truyền trace context giữa các dịch vụ.
