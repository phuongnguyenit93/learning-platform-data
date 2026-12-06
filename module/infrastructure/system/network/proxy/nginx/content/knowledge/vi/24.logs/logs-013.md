# Đọc một dấu vết yêu cầu xuyên suốt nhiều lớp proxy

## 1. Vì sao cần theo dõi một request qua nhiều lớp?

Trong module **NETWORK_PROXY_NGINX**, Nginx làm web server và reverse proxy với virtual host, location, upstream, cân bằng tải và TLS/HTTPS. Hệ thống còn có thể thêm cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi. Khi một request đi qua nhiều proxy trước khi tới ứng dụng, mỗi lớp chỉ nhìn thấy một phần hành trình. Muốn tìm đúng nơi phát sinh độ trễ hoặc lỗi, cần liên kết các bản ghi của cùng một request trên tất cả các lớp.

Một kiến trúc thường gặp:

```text
Client
  |
  | HTTPS
  v
Edge load balancer / NGINX
  |
  | HTTP hoặc HTTPS nội bộ
  v
Gateway NGINX
  |
  | reverse proxy / upstream
  v
Application
  |
  +---- Database
  |
  +---- Internal services
```

Một request có thể đi qua TLS termination, WAF, authentication subrequest, rate limiting, cache, gateway, service mesh sidecar và application. Nếu mỗi thành phần ghi log bằng một định dạng khác nhau, hoặc mỗi proxy tự tạo một request ID mới, việc ghép các sự kiện trở nên khó khăn.

Bài học này trình bày cách tạo và truyền correlation ID, ghi access log có cấu trúc, đọc các biến thời gian/upstream của Nginx, nối access log với error log, phân tích retry và phân biệt request ID với distributed trace. Lab dựng hai lớp Nginx và một backend Node.js để quan sát cùng một ID đi xuyên suốt hệ thống.

Sau bài học, người học có thể:

1. Mô tả đường đi của request qua nhiều lớp proxy và các điểm có thể phát sinh lỗi.
2. Tạo request ID ở edge và truyền ID đó tới các proxy/backend phía sau.
3. Phân biệt request ID, connection ID và W3C trace context.
4. Cấu hình access log dạng JSON có timestamp, request ID, status, latency và upstream.
5. Phân biệt access log với error log và liên kết chúng bằng connection serial number.
6. Đọc các biến $request_time, $upstream_connect_time, $upstream_header_time và $upstream_response_time.
7. Phân tích nhiều upstream attempts, retry, cache hit và request bị chặn trước application.
8. Bảo vệ log khỏi token, cookie, query nhạy cảm và header giả mạo.
9. Dựng lab nhiều lớp proxy và tìm request tương ứng trong từng log.
10. Chẩn đoán 4xx, 5xx, timeout, upstream chậm và lỗi chỉ xuất hiện ở một hop.

## 2. Một request đi qua những lớp nào?

### 2.1. Phân biệt các hop

Một hop là một lần chuyển tiếp giữa hai thành phần mạng. Ví dụ:

| Hop | Thành phần nhận | Việc cần làm | Dữ liệu quan sát hữu ích |
| --- | --- | --- | --- |
| 1 | Edge Nginx | Nhận TLS, chọn virtual host và location | Client IP, host, URI, request ID |
| 2 | Gateway Nginx | Áp dụng policy và chọn upstream | Request ID nhận được, route, status |
| 3 | Application | Xử lý logic nghiệp vụ | Request ID, method, resource, kết quả |
| 4 | Database/service | Truy vấn hoặc gọi dependency | Trace/span ID, operation, latency |

Mỗi hop có thể có một status và thời gian riêng. Status 200 ở edge không nhất thiết có nghĩa ứng dụng đã trả 200; edge có thể phục vụ từ cache. Ngược lại, status 502 ở edge có thể xuất phát từ việc edge không kết nối được gateway, trong khi gateway chưa hề nhận request.

### 2.2. Đường đi và điểm quan sát

```text
Request bắt đầu
     |
     v
[Edge NGINX]
  | access log
  | error log
  | request ID tạo tại đây
     |
     v
[Gateway NGINX]
  | access log
  | error log
  | giữ nguyên request ID
     |
     v
[Application]
  | application log
  | giữ nguyên request ID
     |
     v
[Database / service]
  | dependency log / trace span
     |
     v
Response quay ngược về client
```

Access log thường được ghi khi request hoàn tất. Error log ghi các sự kiện vận hành như connect failure, timeout, upstream reset hoặc cấu hình lỗi. Application log ghi kết quả xử lý bên trong ứng dụng. Để nối các bản ghi, các lớp cần chia sẻ một định danh và thống nhất cách ghi nó.

### 2.3. Một request có thể có nhiều kết quả

Ví dụ:

- Edge trả 429 do rate limit: gateway và application không nhận request gốc.
- Edge trả cache HIT: application có thể không nhận request.
- Gateway trả 401/403 do auth_request: backend ứng dụng không nhận request gốc.
- Gateway nhận request nhưng upstream timeout: application có thể đã nhận hoặc chưa nhận tùy thời điểm lỗi.
- Application trả 500: gateway và edge thường chuyển tiếp status đó về client.
- Client đóng kết nối sớm: Nginx có thể ghi status 499.

Khi điều tra, phải xác định request đã đi tới hop nào trước khi kết luận backend là nguyên nhân.

## 3. Request ID, connection ID và trace ID

### 3.1. Request ID

Request ID là một định danh cho một lần xử lý request. Nginx cung cấp biến **$request_id**, được tạo từ 16 byte ngẫu nhiên và biểu diễn dưới dạng chuỗi hexadecimal 32 ký tự.

Ví dụ:

```text
9f2a6c7d4e1b8a0035d9c6e7f0123456
```

Request ID hữu ích để:

- Tìm cùng request trong log của edge, gateway và application.
- Đính kèm ID vào response header để người dùng gửi khi báo lỗi.
- Liên kết access log với application log.
- Tra cứu sự kiện liên quan trong hệ thống log tập trung.

Request ID không phải user ID, session ID hoặc idempotency key. Mỗi HTTP request mới thường có một ID mới, kể cả khi client retry cùng một thao tác nghiệp vụ.

### 3.2. Tạo ID tại edge

Ở proxy đầu tiên tiếp xúc với client internet, nên tạo ID mới và ghi đè giá trị client tự gửi:

```nginx
location / {
    proxy_set_header X-Request-ID $request_id;
    add_header X-Request-ID $request_id always;

    proxy_pass http://gateway_backend;
}
```

Điều này ngăn client tự chọn ID tùy ý rồi làm nhiễu việc tìm kiếm log hoặc giả mạo ID của request khác.

Header response X-Request-ID cho phép client cung cấp ID khi báo sự cố. Dùng always để header được thêm cả với response lỗi. Nếu upstream cũng gửi header cùng tên, có thể dùng proxy_hide_header X-Request-ID trước khi Nginx thêm ID do edge quản lý.

### 3.3. Giữ nguyên ID ở các proxy phía sau

Gateway nhận request từ edge đã tin cậy thì cần chuyển tiếp ID đó, không tạo ID mới cho cùng một hành trình:

```nginx
location / {
    proxy_set_header X-Request-ID $http_x_request_id;
    proxy_pass http://application_backend;
}
```

Ở đây $http_x_request_id là giá trị header X-Request-ID mà gateway nhận được. Mỗi proxy phía sau nên ghi log giá trị đã nhận và truyền tiếp cùng giá trị tới hop tiếp theo.

Nếu mỗi proxy thay ID bằng $request_id riêng, sẽ có nhiều ID cho cùng một request. Khi đó cần thêm mapping giữa ID cha/con, làm việc tìm log phức tạp hơn.

### 3.4. Xác thực định dạng ID ở hop nội bộ

Một gateway có thể kiểm tra định dạng header trước khi dùng nó làm correlation ID:

```nginx
map $http_x_request_id $trace_id {
    "~^[0-9a-fA-F]{32}$" $http_x_request_id;
    default              $request_id;
}
```

Đặt map trong http context. Nếu header có 32 ký tự hexadecimal, gateway giữ nguyên; nếu thiếu hoặc sai định dạng, gateway tạo ID mới cho request đó.

Kiểm tra định dạng chỉ xác nhận cú pháp, không xác nhận nguồn gửi. Gateway vẫn cần network ACL hoặc mTLS để chỉ nhận traffic từ proxy tin cậy. Không expose trực tiếp gateway ra internet rồi mặc định tin X-Request-ID do bất kỳ client nào gửi.

### 3.5. Connection ID khác request ID

Nginx có các biến:

- **$connection:** số serial của connection được xử lý.
- **$connection_requests:** số request đã đi qua connection hiện tại.

Một kết nối keepalive có thể mang nhiều HTTP request. Với HTTP/2, một TCP connection còn có thể mang nhiều stream/request đồng thời. Vì vậy:

- Nhiều request có thể cùng $connection.
- Mỗi request có $request_id riêng.
- $connection_requests giúp nhận biết thứ tự request trên một connection.
- Không dùng connection ID thay request ID để ghép log qua nhiều proxy.

### 3.6. Request ID không phải distributed trace

Distributed tracing thường theo dõi một trace gồm nhiều span. Chuẩn W3C Trace Context dùng header **traceparent** chứa trace ID, parent ID và flags; **tracestate** có thể mang thông tin vendor.

Request ID là cách tương đối đơn giản để nối log. Nó không tự cung cấp thời gian từng span, quan hệ cha/con giữa các service hoặc sampling decision.

Nếu cần distributed tracing, hãy dùng OpenTelemetry hoặc tracing instrumentation tương thích ở gateway và application. Không tự tạo traceparent tùy ý rồi coi đó là trace hợp lệ. Có thể dùng request ID song song với traceparent để hỗ trợ cả tìm kiếm log lẫn tracing.

## 4. Truyền metadata qua nhiều lớp proxy

### 4.1. Các header thường cần giữ

| Header | Mục đích | Lưu ý |
| --- | --- | --- |
| X-Request-ID | Correlation ID của request | Edge tạo; proxy sau giữ nguyên |
| X-Forwarded-For | Chuỗi địa chỉ qua proxy | Chỉ tin các hop trong trust boundary |
| X-Forwarded-Proto | Scheme ban đầu, thường http/https | Edge ghi theo kết nối đã xác minh |
| X-Forwarded-Host | Host client yêu cầu | Có thể dùng để giữ host gốc |
| Host | Host header tới upstream | Cần cấu hình rõ theo ứng dụng |
| traceparent | W3C trace context | Chỉ dùng khi tracing system quản lý |
| X-Real-IP | Địa chỉ client được proxy xác định | Chỉ tin nếu proxy tạo và backend chỉ tin proxy đó |

### 4.2. Ghi đè forwarded headers tại edge

Nếu edge nhận kết nối trực tiếp từ client, cấu hình có thể ghi đè X-Forwarded-For:

```nginx
proxy_set_header X-Forwarded-For $remote_addr;
proxy_set_header X-Forwarded-Proto $scheme;
proxy_set_header X-Forwarded-Host $host;
proxy_set_header Host $host;
```

Không dùng chuỗi X-Forwarded-For do client gửi làm sự thật. Nếu Nginx nằm sau load balancer tin cậy, trước hết cấu hình real IP module với đúng CIDR của load balancer để Nginx xác định $remote_addr. Sau đó mới truyền địa chỉ đã chuẩn hóa tới gateway.

Ví dụ minh họa khi edge nằm sau một load balancer nội bộ:

```nginx
set_real_ip_from 10.20.0.0/16;
real_ip_header X-Forwarded-For;
real_ip_recursive on;
```

CIDR ở đây chỉ là ví dụ. Thay bằng dải địa chỉ thực của proxy tin cậy. Không đặt set_real_ip_from 0.0.0.0/0.

### 4.3. Giữ nguyên scheme và host gốc

Nếu edge kết thúc TLS, $scheme ở edge là https. Gateway có thể nhận HTTP nội bộ nhưng vẫn cần biết scheme ban đầu của client:

```nginx
# Edge
proxy_set_header X-Forwarded-Proto $scheme;
proxy_set_header X-Forwarded-Host $host;

# Gateway
proxy_set_header X-Forwarded-Proto $http_x_forwarded_proto;
proxy_set_header X-Forwarded-Host $http_x_forwarded_host;
```

Không dùng $scheme của gateway để thay thế scheme ban đầu nếu edge đã kết thúc TLS; gateway có thể chỉ thấy HTTP nội bộ. Chỉ tin forwarded headers từ proxy được kiểm soát.

### 4.4. Thêm địa chỉ proxy vào chuỗi X-Forwarded-For

Ở hop nội bộ, có thể nối địa chỉ peer hiện tại:

```nginx
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
```

Biến này nối giá trị X-Forwarded-For đang nhận với $remote_addr. Chỉ sử dụng chuỗi được khởi tạo tại edge tin cậy. Nếu edge giữ nguyên một X-Forwarded-For giả mạo từ internet, chuỗi phía sau cũng sẽ mang dữ liệu giả đó.

### 4.5. Không chuyển tiếp mọi header một cách mù quáng

Chỉ truyền metadata cần thiết cho hop tiếp theo. Header identity, tenant hoặc role phải được tạo bởi thành phần tin cậy và ghi đè giá trị client gửi. Không chuyển token/cookie tới mọi backend chỉ để tiện logging.

## 5. Access log và error log của Nginx

### 5.1. Access log

Access log ghi kết quả xử lý HTTP request. Các chỉ thị chính:

- **log_format:** định nghĩa cấu trúc và các biến được ghi.
- **access_log:** chọn file đích và format.
- **log_subrequest:** quyết định có ghi log subrequest hay không.

Ví dụ:

```nginx
http {
    log_format basic
        '$remote_addr "$request" $status $request_time';

    access_log /var/log/nginx/access.log basic;
}
```

log_format chỉ được khai báo trong http context. access_log có thể được đặt ở http, server hoặc location context. Một context thấp hơn có thể thay đổi access log kế thừa; kiểm tra cấu hình hiệu lực bằng nginx -T.

### 5.2. Error log

Error log ghi sự kiện vận hành và lỗi xử lý:

```nginx
error_log /var/log/nginx/error.log warn;
```

Các mức thường dùng từ ít nghiêm trọng tới nghiêm trọng gồm debug, info, notice, warn, error, crit, alert và emerg. Mức cấu hình quyết định những thông điệp nào được ghi.

Ví dụ:

- connect() failed: Nginx không kết nối được upstream.
- upstream timed out: upstream không phản hồi trong timeout.
- upstream prematurely closed connection: upstream đóng kết nối trước khi hoàn tất response.
- no live upstreams: không còn upstream server có thể sử dụng.
- client prematurely closed connection: client đóng kết nối trước khi Nginx hoàn tất.

### 5.3. Access log và error log bổ sung cho nhau

| Access log | Error log |
| --- | --- |
| Status cuối cùng của request | Chi tiết sự kiện/lỗi xảy ra trong quá trình xử lý |
| Request ID, URI, thời gian, upstream | Connect failure, timeout, reset, lỗi protocol |
| Hữu ích cho thống kê và tìm kiếm request | Hữu ích cho nguyên nhân kỹ thuật |
| Thường ghi khi request hoàn tất | Ghi khi sự kiện phát sinh |

Một dòng access log có thể cho biết request trả 502, nhưng error log mới cho biết connect() tới upstream bị refused. Ngược lại, error log có thể chỉ ra timeout nhưng cần access log để tìm request ID, URI và client tương ứng.

### 5.4. Liên kết error log bằng connection serial

Nginx error log thường gắn số connection dạng *123 vào thông điệp liên quan tới một client connection. Có thể ghi biến $connection trong access log để đối chiếu.

Ví dụ log format:

```nginx
log_format trace_text
    'connection=$connection '
    'connection_requests=$connection_requests '
    'request_id=$request_id '
    'status=$status '
    'request_time=$request_time';
```

Số connection giúp liên kết một số thông điệp error log với access log trên cùng Nginx instance. Đây không phải ID xuyên suốt nhiều proxy; request ID vẫn là khóa tương quan chính giữa các máy.

Error log mặc định không có định dạng tùy biến tương đương log_format access. Vì vậy hãy dùng request ID, connection serial, timestamp, client address và upstream address cùng nhau khi điều tra.

### 5.5. Debug log

Debug log có thể ghi rất nhiều chi tiết và tạo overhead. Nginx cần được build với tùy chọn **--with-debug** để hỗ trợ debug logging.

Chỉ bật debug có phạm vi hẹp trong môi trường staging hoặc trong khoảng thời gian điều tra được kiểm soát. Debug log có thể chứa URI, header hoặc dữ liệu nhạy cảm; phải quản lý quyền đọc và retention.

## 6. Các biến log quan trọng

### 6.1. Thời gian và request

| Biến | Ý nghĩa |
| --- | --- |
| $time_iso8601 | Thời gian hiện tại theo ISO 8601 |
| $msec | Thời gian epoch với độ chính xác mili giây |
| $request_id | Request ID do Nginx tạo |
| $request_method | HTTP method |
| $request_uri | URI gốc bao gồm query string |
| $uri | URI hiện tại đã chuẩn hóa; có thể đổi qua internal redirect |
| $args | Query string |
| $host | Host theo request hoặc server name |
| $server_name | Server name được chọn |
| $server_addr | Địa chỉ local nhận request |
| $server_port | Port local |

$request_uri và $request thường có query string. Nếu query có token, email hoặc dữ liệu cá nhân, ghi toàn bộ các biến này có thể làm lộ thông tin. Dùng $uri hoặc một trường đã được redact khi không cần query.

### 6.2. Status và kích thước

| Biến | Ý nghĩa |
| --- | --- |
| $status | HTTP status cuối cùng Nginx trả về |
| $request_length | Tổng kích thước request line, header và body nhận được |
| $body_bytes_sent | Số byte response body gửi cho client |
| $bytes_sent | Tổng số byte gửi cho client, gồm header |
| $request_completion | Có giá trị OK khi request đã hoàn tất, chuỗi rỗng nếu chưa hoàn tất |

Không suy luận rằng body_bytes_sent bằng kích thước response của upstream; Nginx có thể nén, cache, thay đổi hoặc không gửi toàn bộ response.

### 6.3. Thời gian request và upstream

| Biến | Ý nghĩa |
| --- | --- |
| $request_time | Thời gian từ lúc Nginx đọc byte đầu tiên từ client tới khi gửi xong response và ghi access log |
| $upstream_connect_time | Thời gian thiết lập kết nối tới upstream; với HTTPS upstream có thể gồm TLS handshake |
| $upstream_header_time | Thời gian tới khi nhận response header từ upstream |
| $upstream_response_time | Thời gian nhận response từ upstream |
$request_time bao gồm cả thời gian nhận request từ client và gửi response tới client. Nó không chỉ là thời gian backend chạy. $upstream_response_time hữu ích để đánh giá upstream nhưng không mô tả đầy đủ trải nghiệm end-to-end.

Không lấy phép trừ $request_time - $upstream_response_time làm thời gian chính xác của một tầng cụ thể. Đây chỉ có thể là dấu hiệu định hướng vì upload, buffering, response transfer, retries và các hop khác cũng góp phần vào tổng thời gian.

### 6.4. Biến upstream

| Biến | Ý nghĩa |
| --- | --- |
| $upstream_addr | Địa chỉ upstream server đã được thử |
| $upstream_status | Status nhận được từ upstream |
| $upstream_connect_time | Thời gian kết nối cho từng upstream attempt |
| $upstream_header_time | Thời gian nhận header cho từng attempt |
| $upstream_response_time | Thời gian response cho từng attempt |
| $upstream_cache_status | Trạng thái cache upstream như HIT, MISS, BYPASS, EXPIRED, STALE hoặc UPDATING |

Nếu request không đi tới upstream, các biến upstream có thể là dấu gạch ngang hoặc rỗng tùy biến và tình huống. Ví dụ cache HIT hoặc request bị từ chối trước proxy_pass có thể không có application upstream attempt.

### 6.5. Các biến kết nối

- $connection: serial number của connection.
- $connection_requests: số request trên connection.
- $remote_addr: địa chỉ peer mà Nginx đang thấy sau xử lý real IP nếu có.
- $realip_remote_addr: địa chỉ peer ban đầu trước khi real IP module thay đổi $remote_addr.
- $proxy_protocol_addr: địa chỉ client lấy từ PROXY protocol nếu được cấu hình.

Dùng remote_addr phải gắn với trust boundary. Nếu Nginx đứng sau load balancer mà chưa cấu hình real IP, giá trị này có thể là địa chỉ load balancer.

## 7. Đọc nhiều upstream attempts và retry

### 7.1. Một request có thể thử nhiều server

Khi cấu hình upstream có nhiều server và proxy_next_upstream cho phép retry, một request có thể được gửi tới nhiều backend trước khi hoàn tất.

Ví dụ:

```nginx
upstream app_pool {
    server 10.0.0.21:8080;
    server 10.0.0.22:8080;
}

location / {
    proxy_next_upstream error timeout http_502 http_503;
    proxy_next_upstream_tries 2;
    proxy_pass http://app_pool;
}
```

Một attempt có thể thất bại do connect error hoặc timeout; Nginx thử server khác nếu điều kiện retry cho phép và request còn có thể retry.

### 7.2. Các giá trị upstream được ghi thành chuỗi

Nếu có nhiều upstream attempt, các biến như $upstream_addr, $upstream_status, $upstream_connect_time và $upstream_response_time có thể chứa nhiều giá trị theo thứ tự.

Ví dụ minh họa:

```text
upstream_addr:          10.0.0.21:8080, 10.0.0.22:8080
upstream_status:        502, 200
upstream_connect_time:  0.001, 0.002
upstream_header_time:   -, 0.015
upstream_response_time: 0.001, 0.034
```

Cách đọc:

1. Nginx thử server thứ nhất.
2. Attempt đầu thất bại và tạo status 502.
3. Nginx thử server thứ hai.
4. Attempt thứ hai trả 200.
5. Status cuối cùng client nhận có thể là 200.

Giá trị thực tế phụ thuộc loại lỗi và phiên bản. Dấu phẩy phân tách các attempt trong cùng nhóm upstream. Dấu hai chấm có thể phân tách các nhóm upstream khi request trải qua internal redirect sang nhóm khác. Đọc các trường cùng nhau và giữ đúng thứ tự, không chỉ lấy giá trị cuối cùng.

### 7.3. Retry có thể che lỗi backend

Nếu request cuối cùng thành công sau retry, dashboard chỉ nhìn status 200 có thể bỏ qua việc server đầu tiên thường xuyên lỗi. Vì vậy cần theo dõi:

- Số attempt trên mỗi request.
- Tỷ lệ request có retry.
- Status và thời gian từng attempt.
- Upstream server thường xuyên connect failure.
- Sự khác nhau giữa status cuối và các status trước đó.

Một backend có thể đang mất ổn định dù client vẫn nhận response thành công.

### 7.4. Retry không phải lúc nào cũng an toàn

Retry một request ghi dữ liệu có thể thực hiện thao tác hai lần nếu backend đã xử lý nhưng response bị mất. Với POST hoặc các thao tác không idempotent, cần cân nhắc kỹ điều kiện retry, idempotency key và semantics của ứng dụng.

Nginx có các điều kiện retry và tùy chọn liên quan tới non-idempotent request; hãy kiểm tra tài liệu proxy module của phiên bản đang dùng. Không bật retry rộng chỉ để giảm status 5xx trên dashboard.

## 8. Log dạng JSON cho nhiều lớp proxy

### 8.1. Vì sao nên dùng log có cấu trúc?

Log dạng text tự do dễ đọc bằng mắt nhưng khó truy vấn thống nhất. JSON giúp log platform lọc theo trường:

- request_id
- timestamp
- host
- method
- uri
- status
- request_time
- upstream_addr
- upstream_status
- upstream_response_time
- node_id

Dùng cùng tên field ở edge và gateway để dashboard có thể so sánh. Giá trị request_id phải giống nhau giữa các hop.

### 8.2. Ví dụ log_format JSON

```nginx
http {
    log_format trace_json escape=json
        '{'
          '"time":"$time_iso8601",'
          '"request_id":"$request_id",'
          '"connection":"$connection",'
          '"connection_requests":"$connection_requests",'
          '"remote_addr":"$remote_addr",'
          '"host":"$host",'
          '"method":"$request_method",'
          '"uri":"$uri",'
          '"status":$status,'
          '"request_time":$request_time,'
          '"request_length":$request_length,'
          '"body_bytes_sent":$body_bytes_sent,'
          '"upstream_addr":"$upstream_addr",'
          '"upstream_status":"$upstream_status",'
          '"upstream_connect_time":"$upstream_connect_time",'
          '"upstream_header_time":"$upstream_header_time",'
          '"upstream_response_time":"$upstream_response_time",'
          '"upstream_cache_status":"$upstream_cache_status"'
        '}';

    access_log /var/log/nginx/trace-access.json trace_json;
}
```

Chỉ thị escape=json escape các ký tự đặc biệt cần thiết để tạo chuỗi JSON hợp lệ. Tính năng này có từ Nginx 1.11.8; kiểm tra phiên bản nếu dùng bản cũ.

Các trường có thể không có upstream được ghi thành chuỗi rỗng hoặc dấu gạch ngang tùy biến. Trong ví dụ, các trường upstream được đặt trong dấu ngoặc kép để giữ log JSON hợp lệ ngay cả khi giá trị là "-".

### 8.3. Vì sao log URI mà không log query mặc định?

Ví dụ trên dùng $uri thay vì $request_uri hoặc $request. Query string có thể chứa:

- Access token.
- Email hoặc số điện thoại.
- Mã reset password.
- Search term nhạy cảm.
- Identifier nội bộ.
- Dữ liệu do người dùng gửi.

Nếu điều tra cần query, hãy chọn lọc hoặc redact các tham số cụ thể trước khi ghi. escape=json chỉ xử lý ký tự JSON, không che giấu dữ liệu nhạy cảm.

### 8.4. Định danh node

Trong môi trường nhiều Nginx instance, thêm node ID cố định hoặc lấy từ cấu hình triển khai:

```nginx
log_format trace_json escape=json
    '{"node":"edge-a","request_id":"$request_id",'
    '"status":$status,"request_time":$request_time}';
```

Trong production, node ID nên được quản lý bởi deployment system hoặc biến cấu hình nhất quán. Không dùng hostname do client gửi để xác định node.

### 8.5. Access log có thể được ghi trễ

Nginx thường ghi access log khi request hoàn tất. Với WebSocket, gRPC streaming hoặc response tải lâu, dòng log có thể chỉ xuất hiện sau khi kết nối kết thúc.

Nếu access log dùng buffer, dữ liệu còn có thể được flush theo chu kỳ hoặc khi buffer đầy. Khi điều tra request đang chạy, cần xem active connections, error log, upstream metrics hoặc tracing thay vì chờ access log xuất hiện.

## 9. Log subrequest và các cơ chế nội bộ

### 9.1. Subrequest không phải hop client mới

Nginx có thể tạo subrequest cho các cơ chế như auth_request, mirror hoặc xử lý nội bộ. Subrequest chạy trong cùng request context nhưng có URI và mục đích riêng.

Ví dụ request gốc /private/report có thể tạo subrequest /_auth trước khi proxy tới application. Nếu auth service từ chối, application không nhận request gốc.

### 9.2. Bật log_subrequest

Mặc định, subrequest không được ghi access log riêng trong nhiều cấu hình. Có thể bật:

```nginx
http {
    log_subrequest on;
}
```

Khi bật, một request có thể tạo nhiều dòng log: một dòng cho request gốc và một dòng cho subrequest. Dùng request ID cùng URI, status và các trường liên quan để phân biệt chúng.

Không bật log_subrequest rộng mà không xem xét log volume. Các endpoint tạo nhiều subrequest có thể làm tăng đáng kể số dòng.

### 9.3. Cache có thể kết thúc hành trình sớm

Nếu proxy cache trả HIT, request có thể được phục vụ tại một proxy mà không gọi application upstream. Ghi $upstream_cache_status để phân biệt:

- HIT: response lấy từ cache.
- MISS: không có entry phù hợp, cần lấy upstream.
- BYPASS: cache bị bỏ qua theo điều kiện.
- EXPIRED/STALE/UPDATING: trạng thái liên quan tới freshness và cập nhật cache.

Kiểm tra tài liệu và các giá trị được hỗ trợ của Nginx version đang chạy.

### 9.4. Auth và rate limiting cũng ảnh hưởng đường đi

Request có thể bị chặn trước application bởi auth_request hoặc limit_req. Khi thấy không có application upstream, kiểm tra access log, status, error log và log của subrequest nếu đã bật.

Đừng kết luận backend chết chỉ vì không tìm thấy request ID trong application log; request có thể chưa từng được chuyển tới backend.

## 10. Đo thời gian và tìm hop chậm

### 10.1. Ví dụ một chuỗi thời gian

Giả sử cùng một request có số liệu:

| Lớp | Thời gian quan sát |
| --- | ---: |
| Edge request_time | 0.180 s |
| Edge upstream_response_time | 0.150 s |
| Gateway request_time | 0.145 s |
| Gateway upstream_response_time | 0.110 s |
| Application processing | 0.095 s |

Các số liệu này chỉ minh họa cách đọc. Không cộng tất cả các giá trị để tính end-to-end latency vì thời gian ở các lớp lồng nhau có thể bao gồm nhau.

Edge upstream_response_time đo thời gian edge chờ gateway. Gateway upstream_response_time đo thời gian gateway chờ application. Application processing có thể được ghi trong app log. Các phép đo này giúp định vị tương đối tầng nào đang chậm.

### 10.2. Diễn giải connect/header/response time

- Connect time cao: có thể là network latency, SYN retry, DNS resolution hoặc TLS handshake tới upstream.
- Header time cao nhưng connect time thấp: upstream đã nhận kết nối nhưng xử lý lâu trước response header.
- Response time cao hơn header time nhiều: body được tạo/truyền lâu, upstream stream chậm hoặc response lớn.
- Request time cao nhưng upstream time thấp: xem thời gian client upload/download, buffering hoặc các giai đoạn khác trong Nginx.
- Nhiều attempt: một server lỗi rồi Nginx retry, tổng thời gian request có thể tăng.

Các biến thời gian cần được đối chiếu với application metrics và network telemetry.

### 10.3. Phân tích 499, 502, 503 và 504

| Status | Ý nghĩa thường gặp | Điều cần kiểm tra |
| --- | --- | --- |
| 499 | Client đóng kết nối trước khi Nginx hoàn tất | Client timeout, browser cancel, downstream latency |
| 502 | Bad Gateway | Connect refused, upstream reset, response không hợp lệ |
| 503 | Service Unavailable | Không có upstream khả dụng hoặc policy/service từ chối |
| 504 | Gateway Timeout | Upstream không phản hồi trong timeout |
| 429 | Too Many Requests | limit_req hoặc rate-limit service |
| 401/403 | Authentication/authorization từ chối | Auth service, policy, credential |

499 là mã nội bộ Nginx thường xuất hiện trong log, không phải status chuẩn mà client nhất thiết nhận được. Một request 499 có thể vẫn đã được backend xử lý nếu client đóng kết nối sau khi backend bắt đầu thao tác.

### 10.4. Không tăng timeout trước khi tìm nguyên nhân

Khi gặp 504, tăng proxy_read_timeout có thể chỉ làm request chờ lâu hơn. Trước hết kiểm tra:

1. Upstream connect time.
2. Upstream header time.
3. Application processing time.
4. Dependency/database latency.
5. Request/response body size.
6. Retry và queue.
7. Timeout giữa client, edge, gateway và backend.

Timeout phải nhất quán theo mục tiêu end-to-end. Nếu edge timeout ngắn hơn gateway, edge có thể đóng request trong khi gateway/backend vẫn đang xử lý.

## 11. Bảo vệ log và correlation metadata

### 11.1. Không ghi credential

Tránh ghi trực tiếp:

- Authorization header.
- Cookie hoặc session ID.
- Raw API key.
- Password hoặc reset token.
- Request body có dữ liệu cá nhân.
- Query string có secret.

Chỉ ghi metadata cần cho điều tra. Nếu cần liên kết user, dùng subject ID đã xác minh hoặc giá trị đã hash theo chính sách nội bộ.

### 11.2. Correlation ID không phải bí mật

Request ID không nên chứa token, username hoặc thông tin cá nhân. Nó có thể được gửi về client và xuất hiện trong nhiều log. Dùng ID ngẫu nhiên, không mã hóa dữ liệu nhận dạng vào ID.

Không dùng request ID làm bằng chứng xác thực hoặc quyền truy cập. Người dùng có thể biết ID từ response mà không được cấp thêm quyền nào.

### 11.3. Trust boundary của X-Request-ID

- Edge công khai tạo ID mới và ghi đè header client.
- Gateway chỉ nhận ID từ edge/network được tin cậy.
- Các proxy nội bộ giữ nguyên ID đã xác thực nguồn.
- Backend chỉ tin request tới từ gateway được kiểm soát.
- Khi ID sai định dạng hoặc thiếu, ghi nhận việc fallback và tạo ID mới ở hop đó.

Nếu client có thể gọi thẳng gateway, họ có thể tự chọn ID và gây nhiễu truy vấn log. Firewall, private listener hoặc mTLS giúp bảo vệ trust boundary.

### 11.4. Quyền truy cập và retention

Log có thể chứa IP, URI, host, status và metadata vận hành. Cần:

- Quyền đọc file theo nhóm vận hành phù hợp.
- Central log platform có RBAC.
- Retention theo yêu cầu pháp lý và vận hành.
- Rotation và quota dung lượng.
- Mã hóa khi truyền và lưu nếu phù hợp.
- Audit truy cập log.
- Redaction trước khi chia sẻ ra ngoài.

### 11.5. Không bật debug log vô thời hạn

Debug log có thể tạo lượng dữ liệu lớn và chứa thông tin nhạy cảm. Bật trong thời gian giới hạn, trên đúng node và request cần điều tra; tắt sau khi thu thập đủ bằng chứng.

## 12. Lab: lần theo request qua hai Nginx và một backend

Lab dùng Linux, hai tiến trình Nginx và một ứng dụng Node.js. Cả ba listener chỉ bind loopback để không mở dịch vụ thử nghiệm ra mạng ngoài.

### 12.1. Sơ đồ và cổng

```text
curl
 |
 | Host: trace.lab.test
 v
Edge NGINX 127.0.0.1:18087
 |  tạo X-Request-ID
 |  edge-access.json
 |
 v
Gateway NGINX 127.0.0.1:18088
 |  giữ X-Request-ID
 |  gateway-access.json
 |
 v
Node.js 127.0.0.1:3207
    application log
```

| Thành phần | Địa chỉ/file |
| --- | --- |
| Edge Nginx | 127.0.0.1:18087 |
| Gateway Nginx | 127.0.0.1:18088 |
| Node.js backend | 127.0.0.1:3207 |
| Edge access log | /tmp/nginx-trace-edge-access.json |
| Gateway access log | /tmp/nginx-trace-gateway-access.json |
| Error logs | /tmp/nginx-trace-*-error.log |

### 12.2. Tạo thư mục lab

```bash
mkdir -p /tmp/nginx-trace
```

Dùng thư mục riêng để giữ PID và log của lab. Không sửa file cấu hình Nginx production.

### 12.3. Tạo Node.js backend

Tạo file /tmp/nginx-trace/app.js:

```javascript
const http = require("node:http");

const server = http.createServer((req, res) => {
  const url = new URL(req.url, "http://127.0.0.1");
  const requestId = req.headers["x-request-id"] || "-";
  const status = url.pathname === "/status/500" ? 500 : 200;
  const delayMs = url.pathname === "/slow" ? 700 : 0;

  setTimeout(() => {
    const record = {
      time: new Date().toISOString(),
      requestId,
      method: req.method,
      path: url.pathname,
      status,
      forwardedFor: req.headers["x-forwarded-for"] || null,
      forwardedProto: req.headers["x-forwarded-proto"] || null
    };

    console.log(JSON.stringify(record));

    res.writeHead(status, {
      "Content-Type": "application/json",
      "Cache-Control": "no-store",
      "X-Backend-Request-ID": requestId
    });

    res.end(JSON.stringify(record) + "\n");
  }, delayMs);
});

server.listen(3207, "127.0.0.1", () => {
  console.log("trace lab backend listening on 127.0.0.1:3207");
});
```

Chạy backend:

```bash
node /tmp/nginx-trace/app.js
```

Backend ghi JSON một dòng cho mỗi request. Endpoint /slow tạo độ trễ 700 ms; /status/500 trả HTTP 500 để quan sát status từ application.

### 12.4. Cấu hình Edge Nginx

Tạo file /tmp/nginx-trace/edge.conf:

```nginx
worker_processes 1;
pid /tmp/nginx-trace-edge.pid;
error_log /tmp/nginx-trace-edge-error.log warn;

events {
    worker_connections 256;
}

http {
    log_format trace_json escape=json
        '{'
          '"time":"$time_iso8601",'
          '"request_id":"$request_id",'
          '"connection":"$connection",'
          '"connection_requests":"$connection_requests",'
          '"remote_addr":"$remote_addr",'
          '"host":"$host",'
          '"method":"$request_method",'
          '"uri":"$uri",'
          '"status":$status,'
          '"request_time":$request_time,'
          '"upstream_addr":"$upstream_addr",'
          '"upstream_status":"$upstream_status",'
          '"upstream_connect_time":"$upstream_connect_time",'
          '"upstream_header_time":"$upstream_header_time",'
          '"upstream_response_time":"$upstream_response_time"'
        '}';

    access_log /tmp/nginx-trace-edge-access.json trace_json;

    upstream gateway_backend {
        server 127.0.0.1:18088;
    }

    server {
        listen 127.0.0.1:18087;
        server_name trace.lab.test;

        location / {
            proxy_set_header Host $host;
            proxy_set_header X-Request-ID $request_id;
            proxy_set_header X-Forwarded-For $remote_addr;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_set_header X-Forwarded-Host $host;

            proxy_hide_header X-Request-ID;
            add_header X-Request-ID $request_id always;

            proxy_pass http://gateway_backend;
        }
    }
}
```

Edge tạo request ID mới bằng $request_id. X-Forwarded-For được ghi đè bằng địa chỉ client mà edge nhìn thấy. Nếu edge nằm sau load balancer tin cậy trong môi trường thực tế, cấu hình real IP module trước để $remote_addr là địa chỉ client đã xác minh.

### 12.5. Cấu hình Gateway Nginx

Tạo file /tmp/nginx-trace/gateway.conf:

```nginx
worker_processes 1;
pid /tmp/nginx-trace-gateway.pid;
error_log /tmp/nginx-trace-gateway-error.log warn;

events {
    worker_connections 256;
}

http {
    map $http_x_request_id $trace_id {
        "~^[0-9a-fA-F]{32}$" $http_x_request_id;
        default              $request_id;
    }

    log_format trace_json escape=json
        '{'
          '"time":"$time_iso8601",'
          '"request_id":"$trace_id",'
          '"received_request_id":"$http_x_request_id",'
          '"connection":"$connection",'
          '"remote_addr":"$remote_addr",'
          '"host":"$host",'
          '"method":"$request_method",'
          '"uri":"$uri",'
          '"status":$status,'
          '"request_time":$request_time,'
          '"upstream_addr":"$upstream_addr",'
          '"upstream_status":"$upstream_status",'
          '"upstream_connect_time":"$upstream_connect_time",'
          '"upstream_header_time":"$upstream_header_time",'
          '"upstream_response_time":"$upstream_response_time"'
        '}';

    access_log /tmp/nginx-trace-gateway-access.json trace_json;

    upstream app_backend {
        server 127.0.0.1:3207;
    }

    server {
        listen 127.0.0.1:18088;
        server_name trace.lab.test;

        location / {
            proxy_set_header Host $host;
            proxy_set_header X-Request-ID $trace_id;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $http_x_forwarded_proto;
            proxy_set_header X-Forwarded-Host $http_x_forwarded_host;

            add_header X-Request-ID $trace_id always;
            proxy_pass http://app_backend;
        }
    }
}
```

Map kiểm tra định dạng ID nhận từ edge. Trong lab, gateway chỉ bind loopback; ở production, phải giới hạn gateway để chỉ edge tin cậy kết nối. Map kiểm tra cú pháp, không thay thế xác thực nguồn gửi.

### 12.6. Kiểm tra và khởi động Nginx

Kiểm tra hai cấu hình:

```bash
nginx -t -c /tmp/nginx-trace/edge.conf
nginx -t -c /tmp/nginx-trace/gateway.conf
```

Nếu cả hai thành công, khởi động từng master process:

```bash
nginx -c /tmp/nginx-trace/gateway.conf
nginx -c /tmp/nginx-trace/edge.conf
```

Kiểm tra listener:

```bash
ss -lntp | grep -E '18087|18088|3207'
```

Nếu Nginx binary của bản phân phối có prefix mặc định khác, có thể cần dùng -p với thư mục lab hoặc điều chỉnh đường dẫn PID/log. Không ghi đè PID của Nginx production.

### 12.7. Gửi request bình thường

Gửi request qua edge:

```bash
curl --noproxy '*' -i \
  --resolve 'trace.lab.test:18087:127.0.0.1' \
  http://trace.lab.test:18087/hello
```

Kỳ vọng:

- Client nhận HTTP 200.
- Response có header X-Request-ID gồm 32 ký tự hexadecimal.
- Gateway access log có cùng request_id.
- Backend JSON log có cùng requestId.
- Edge access log có upstream_addr là gateway.
- Gateway access log có upstream_addr là backend.

Ghi lại ID trong response để tìm cùng giá trị ở ba nơi.

### 12.8. Tìm request ID trong các log

Xem edge log:

```bash
cat /tmp/nginx-trace-edge-access.json
```

Xem gateway log:

```bash
cat /tmp/nginx-trace-gateway-access.json
```

Backend log xuất hiện trong terminal đang chạy Node.js. Dùng request ID từ response để tìm cùng request ở edge, gateway và backend.

Nếu có công cụ jq:

```bash
jq . /tmp/nginx-trace-edge-access.json
jq . /tmp/nginx-trace-gateway-access.json
```

jq giúp xác nhận mỗi dòng là JSON hợp lệ và lọc field theo request ID.

### 12.9. Quan sát request chậm

Gọi endpoint /slow:

```bash
curl --noproxy '*' -i \
  --resolve 'trace.lab.test:18087:127.0.0.1' \
  http://trace.lab.test:18087/slow
```

So sánh request_time ở edge và gateway với upstream_response_time. Gateway chờ backend khoảng 700 ms; edge chờ gateway, nên hai giá trị có thể gần nhau và không được cộng lại thành tổng end-to-end.

### 12.10. Quan sát application trả 500

```bash
curl --noproxy '*' -i \
  --resolve 'trace.lab.test:18087:127.0.0.1' \
  http://trace.lab.test:18087/status/500
```

Kỳ vọng status 500 xuất hiện trong application log, gateway access log và edge access log. Upstream status của gateway và edge thường cho thấy 500 được trả từ phía sau.

### 12.11. Mô phỏng gateway không khả dụng

Dừng gateway lab:

```bash
nginx -s quit -c /tmp/nginx-trace/gateway.conf
```

Gửi request qua edge một lần nữa:

```bash
curl --noproxy '*' -i \
  --resolve 'trace.lab.test:18087:127.0.0.1' \
  http://trace.lab.test:18087/hello
```

Edge thường trả 502 vì không kết nối được gateway. Edge error log có thông tin connect failure; gateway không có access log cho request này vì nó không nhận được request.

Khởi động lại gateway sau khi kiểm tra:

```bash
nginx -c /tmp/nginx-trace/gateway.conf
```

### 12.12. Dọn lab

Dừng edge và gateway:

```bash
nginx -s quit -c /tmp/nginx-trace/edge.conf
nginx -s quit -c /tmp/nginx-trace/gateway.conf
```

Dừng Node.js bằng Ctrl+C trong terminal đang chạy backend. Có thể giữ thư mục log để phân tích rồi xóa khi không còn cần. Chỉ xóa thư mục lab /tmp/nginx-trace; không xóa log hoặc PID của dịch vụ khác.

## 13. Quy trình điều tra một request thực tế

### 13.1. Bắt đầu từ ID do client cung cấp

Nếu client báo lỗi và gửi X-Request-ID:

1. Xác nhận định dạng ID.
2. Tìm ID trong edge access log.
3. Xác định thời gian, host, URI, status và upstream của edge.
4. Tìm cùng ID trong gateway access log.
5. Tìm cùng ID trong application log.
6. Đối chiếu dependency logs/traces nếu application gọi service khác.

Nếu client không có ID, dùng timestamp, client address đã chuẩn hóa, host, URI và method để tìm request gần đúng. Sau đó lấy request ID từ edge log.

### 13.2. Xác định hop cuối cùng đã nhận request

| Quan sát | Hướng điều tra |
| --- | --- |
| Có edge log, không có gateway log | Edge cache, local reject, connect failure hoặc gateway chưa nhận request |
| Có edge và gateway log, không có app log | Gateway cache, auth/rate limit, route khác hoặc upstream chưa gửi request |
| Có app log nhưng edge trả 502/504 | App có thể xử lý nhưng response không về kịp hoặc connection bị lỗi |
| Có app 500 và proxy 500 | Điều tra application stack trace và dependency |
| Có nhiều upstream status | Kiểm tra retry và server đã được thử |
| Có edge 200 nhưng không có app log | Kiểm tra cache HIT hoặc response được tạo tại proxy |

Không kết luận chỉ từ việc thiếu một dòng log; access log có thể chưa flush hoặc request chưa hoàn tất.

### 13.3. So sánh status giữa các hop

Một request có thể có:

- Application status 500.
- Gateway status 500.
- Edge status 500.

Đây là lỗi được chuyển tiếp qua các hop.

Trường hợp khác:

- Application status 200.
- Gateway status 200.
- Edge status 499.

Client có thể đã đóng kết nối trước khi edge hoàn tất gửi response, dù application đã xử lý thành công. Điều này đặc biệt quan trọng với thao tác ghi dữ liệu: client retry có thể gửi lại cùng thao tác.

### 13.4. So sánh thời gian theo từng hop

Đặt các trường thời gian cạnh nhau:

- Edge request_time.
- Edge upstream_response_time.
- Gateway request_time.
- Gateway upstream_response_time.
- Application processing time.
- Dependency span duration.

Tìm tầng có thời gian tăng bất thường so với baseline. Nếu application nhanh nhưng gateway upstream_header_time cao, điều tra kết nối hoặc xử lý trước response header. Nếu header nhanh nhưng response_time dài, xem body streaming, dung lượng response và client read behavior.

### 13.5. Đối chiếu error log

Dùng:

- Request ID trong access log.
- Connection serial number.
- Timestamp.
- Remote address.
- Request URI.
- Upstream address.
- Error message như connect failed hoặc timed out.

Error log có thể không ghi request ID. Khi đó connection serial trong access log giúp ghép với ký hiệu *N trong error log của cùng instance.

### 13.6. Kiểm tra retry và cache

Nếu status cuối thành công nhưng latency cao:

- Kiểm tra upstream status có nhiều attempt không.
- Kiểm tra upstream_addr có nhiều địa chỉ không.
- Kiểm tra upstream_connect_time và response_time của từng attempt.
- Kiểm tra cache status.
- Kiểm tra request có bị chuyển sang nhóm upstream khác sau internal redirect không.

Nếu cache HIT, application có thể không xuất hiện trong log. Nếu cache MISS, request thường đi tiếp tới upstream để lấy response.

## 14. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Mỗi proxy ghi request ID khác nhau | Một hop tự tạo $request_id mới và không giữ header | proxy_set_header, log field tại từng hop |
| Không tìm thấy ID ở gateway | Edge chưa truyền header hoặc gateway không nhận request | Edge upstream status, network và gateway listener |
| Backend không có request ID | Gateway không forward header hoặc app không đọc đúng tên | X-Request-ID header và app log |
| Client gửi ID tùy ý làm nhiễu log | Edge tin header từ client | Ghi đè X-Request-ID bằng $request_id |
| X-Forwarded-For có IP giả | Edge giữ header client không tin cậy | Real IP trust CIDR và cấu hình edge |
| Edge 502, gateway không có log | Edge không kết nối được gateway | Edge error log, upstream_addr/connect_time |
| Gateway 502, app không có log | Gateway không kết nối được application | Gateway error log và upstream health |
| 504 nhưng app có log thành công | Response không về trước timeout hoặc client/proxy đóng sớm | Timeout giữa các hop, app completion time |
| 499 ở edge | Client đóng kết nối | Client timeout/cancel, downstream latency |
| 500 ở mọi proxy | Application hoặc upstream trả 500 | Upstream status và application stack trace |
| 200 nhưng request chậm | Retry, upstream chậm, response lớn hoặc client chậm | Các biến upstream time và request_time |
| Không có upstream_addr | Request không đi tới upstream hoặc được xử lý tại proxy | Cache status, auth, rate limit, local return |
| Log JSON parse lỗi | Escape không đúng hoặc log format tự tạo JSON sai | escape=json, dấu ngoặc và field quotes |
| Log có token/cookie | Ghi $request, query hoặc header nhạy cảm | Redaction, log format và access policy |
| Một request có nhiều dòng access log | Subrequest được log hoặc nhiều location/hop | log_subrequest, URI và request ID |
| Không thấy log request đang chạy | Access log chỉ ghi khi request hoàn tất hoặc buffer chưa flush | Error log, active connection, log buffering |
| Request qua HTTP/2 có cùng connection ID | Nhiều stream dùng chung connection | Dùng request ID riêng cho từng request |
| Retry che lỗi backend | Attempt đầu lỗi, attempt sau thành công | upstream_status và upstream_addr dạng chuỗi |
| TLS scheme sai ở backend | Gateway dùng $scheme nội bộ thay vì forwarded proto tin cậy | X-Forwarded-Proto qua từng hop |
| Debug log quá lớn | Bật debug trên nhiều connection | --with-debug, debug_connection và thời gian bật |

### 14.1. Checklist điều tra nhanh

1. Lấy request ID và timestamp.
2. Tìm ở edge access log.
3. Xác định status, request_time và upstream fields.
4. Tìm cùng ID ở gateway.
5. So sánh request ID nhận vào và ID truyền ra.
6. Tìm ở application log.
7. Đọc error log theo timestamp và connection serial.
8. Kiểm tra retry, cache, auth và rate-limit decision.
9. Đối chiếu latency từng hop.
10. Kiểm tra forwarded headers và trust boundary.
11. Xác nhận log không chứa credential.
12. Ghi lại kết luận, bằng chứng và hành động tiếp theo.

### 14.2. Lệnh kiểm tra cấu hình và log

```bash
sudo nginx -t
sudo nginx -T
sudo nginx -V 2>&1
sudo tail -n 100 /var/log/nginx/access.log
sudo tail -n 100 /var/log/nginx/error.log
sudo grep 'REQUEST_ID_VALUE' /var/log/nginx/trace-access.json
```

Thay REQUEST_ID_VALUE và đường dẫn theo môi trường. nginx -T có thể chứa cấu hình nội bộ; access/error logs có thể chứa dữ liệu nhạy cảm, cần kiểm duyệt trước khi chia sẻ.

## 15. Nguyên tắc vận hành logging xuyên suốt

### 15.1. Chuẩn hóa schema

Dùng cùng tên trường ở edge, gateway và application:

- timestamp
- request_id
- node
- host
- method
- uri
- status
- request_time
- upstream_addr
- upstream_status
- upstream_response_time

Application có thể thêm operation, route template, user subject đã xác minh và dependency duration. Không dùng một schema khác nhau cho mỗi service nếu có thể chuẩn hóa.

### 15.2. Giữ ID qua mọi hop

- Edge tạo ID và ghi đè header client.
- Proxy nội bộ giữ nguyên ID.
- Application đọc ID từ header và ghi vào log.
- Response có thể trả ID cho client.
- Retry nội bộ giữ cùng request ID vì vẫn là một request gốc.
- Client gửi một request mới thì thường có ID mới.

### 15.3. Ghi nhận node và upstream

Node ID giúp phân biệt các replica. Upstream address/status giúp biết proxy đã chọn server nào và kết quả từng attempt.

Không ghi mỗi status cuối; hãy giữ upstream fields để nhận ra retry hoặc backend không ổn định.

### 15.4. Đồng bộ thời gian

Các máy cần đồng bộ thời gian bằng NTP hoặc cơ chế tương đương. Nếu clock lệch, việc sắp xếp log theo timestamp có thể sai dù request ID giống nhau.

Request ID vẫn là khóa ghép chính; timestamp giúp hiểu thứ tự và độ trễ. Không dựa duy nhất vào timestamp để ghép request ở tải cao.

### 15.5. Giám sát log pipeline

Theo dõi:

- Log shipper queue và dropped events.
- File descriptor và disk usage.
- Rotation/retention.
- Ingestion lag ở log platform.
- JSON parse error.
- Trường request_id rỗng.
- Tỷ lệ request không có application log.
- Chênh lệch số request giữa các hop.

Một request có thể đã hoàn tất nhưng chưa xuất hiện trong hệ thống tìm kiếm do log pipeline chậm. Phân biệt lỗi xử lý request với lỗi vận chuyển log.

### 15.6. Kết hợp log, metric và trace

- **Logs:** mô tả sự kiện cụ thể và context.
- **Metrics:** cho biết xu hướng và tỷ lệ trên tập request.
- **Traces:** cho thấy thời gian và quan hệ giữa các span của một hành trình phân tán.

Request ID giúp liên kết log; traceparent/trace ID giúp liên kết trace. Ba loại telemetry bổ sung cho nhau.

## 16. Những nhầm lẫn thường gặp

| Nhầm lẫn | Thực tế |
| --- | --- |
| Mỗi proxy nên tự tạo request ID riêng | Các hop của cùng request nên giữ một correlation ID |
| $request_id tự động được gửi tới upstream | Phải cấu hình proxy_set_header để truyền |
| Request ID là user ID hoặc session ID | Request ID định danh một lần xử lý request |
| Request ID là distributed trace | Nó chỉ liên kết log; trace cần span/context |
| $connection là ID xuyên suốt nhiều proxy | Nó chỉ có ý nghĩa trong một Nginx instance |
| 200 ở edge chứng minh application đã chạy | Edge có thể phục vụ cache hoặc tạo response |
| Không có app log chứng minh app bị lỗi | Request có thể bị chặn/cache trước khi tới app |
| $request_time là thời gian xử lý backend | Nó bao gồm thời gian nhận request và gửi response ở Nginx |
| $upstream_response_time là toàn bộ end-to-end latency | Nó chỉ đo phần xử lý/response từ upstream |
| Chỉ cần nhìn upstream status cuối | Nhiều attempt có thể chứa lỗi trước khi retry thành công |
| Error log luôn có request ID | Mặc định không có custom access log fields; dùng connection serial và timestamp để đối chiếu |
| escape=json tự redact dữ liệu nhạy cảm | Nó chỉ escape ký tự JSON, không che token/cookie |
| X-Forwarded-For luôn là IP thật | Chỉ tin chuỗi từ proxy đã xác định |
| HTTP/2 có một connection nên chỉ cần một request ID | Mỗi request/stream cần correlation ID riêng |
| Access log luôn xuất hiện ngay khi request bắt đầu | Thường ghi khi request hoàn tất; buffer có thể trì hoãn |
| Retry luôn làm hệ thống tin cậy hơn | Retry có thể che lỗi và lặp thao tác không idempotent |
| Không thấy upstream_addr nghĩa là upstream hỏng | Request có thể chưa cần gọi upstream hoặc được cache/local response |
| Tăng timeout luôn sửa được 504 | Cần tìm hop/dependency chậm trước khi thay timeout |

## 17. Bài tập thực hành

### Bài 1 — Vẽ hành trình request

Vẽ một request đi qua Edge Nginx, Gateway Nginx và Application. Đánh dấu nơi tạo request ID, nơi giữ nguyên ID và nơi ghi access log.

### Bài 2 — Phân biệt request ID và connection ID

Một HTTP/2 connection có 20 request stream. Giải thích quan hệ giữa $connection, $connection_requests và $request_id.

### Bài 3 — Truyền ID xuyên proxy

Viết cấu hình edge tạo X-Request-ID bằng $request_id và gateway truyền tiếp ID nhận được. Giải thích vì sao edge phải ghi đè header client.

### Bài 4 — Thiết kế JSON access log

Tạo log format gồm timestamp, request ID, node, method, URI, status, request_time và upstream timings. Chỉ ra các field có thể làm lộ dữ liệu nhạy cảm.

### Bài 5 — Phân tích retry

Một log có upstream_status là 502, 200 và upstream_addr gồm hai server. Giải thích thứ tự attempt và vì sao status cuối có thể là 200 dù một backend đã lỗi.

### Bài 6 — Tìm hop gây 504

Edge request_time là 3 giây, edge upstream_response_time là 2.8 giây, gateway upstream_response_time là 2.7 giây. Đề xuất thứ tự kiểm tra gateway, application và dependency.

### Bài 7 — Điều tra 499

Application ghi nhận thao tác hoàn tất nhưng edge log có 499. Giải thích một kịch bản có thể xảy ra và rủi ro khi client retry một thao tác ghi dữ liệu.

### Bài 8 — Phân biệt cache và backend

Edge trả 200 nhưng application không có log. Dùng upstream_cache_status và upstream fields để xác định request có thể đã được phục vụ từ cache hay chưa.

### Bài 9 — Correlate error log

Access log có connection=123 và request ID cụ thể. Error log có thông điệp *123 upstream timed out. Giải thích cách nối hai bản ghi và giới hạn của phương pháp này.

### Bài 10 — Bảo vệ metadata

Thiết kế trust boundary cho X-Request-ID, X-Forwarded-For và X-Forwarded-Proto khi có một load balancer đứng trước edge Nginx.

### Bài 11 — Phân biệt log và trace

Giải thích vì sao một request ID duy nhất chưa đủ để đo thời gian từng service. Đề xuất cách kết hợp log correlation với W3C trace context/OpenTelemetry.

### Bài 12 — Thực hành lab

Dựng hai Nginx và một Node.js backend. Gửi request /hello, /slow và /status/500. Tìm cùng request ID ở edge, gateway và backend; so sánh status và latency.

### Tiêu chí nghiệm thu

- Giải thích đúng hành trình request qua nhiều proxy.
- Tạo request ID ở edge và truyền cùng ID qua gateway/backend.
- Phân biệt request ID, connection ID và distributed trace.
- Cấu hình JSON access log và error log đúng context.
- Đọc đúng request_time và các upstream timing/status variables.
- Phân tích được retry, cache, subrequest và request bị chặn trước application.
- Dùng connection serial để đối chiếu error log khi cần.
- Bảo vệ forwarded headers và dữ liệu nhạy cảm.
- Thực hiện lab và tìm được cùng ID trong các log.
- Đề xuất được quy trình điều tra 499, 502, 504 và upstream latency.

## 18. Tài liệu tham khảo chính thức

- [NGINX Log Module](https://nginx.org/en/docs/http/ngx_http_log_module.html): log_format, access_log, escape=json và log_subrequest.
- [NGINX Core Module](https://nginx.org/en/docs/ngx_core_module.html): error_log và các biến core.
- [NGINX HTTP Proxy Module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): proxy_set_header, proxy_next_upstream và upstream variables.
- [NGINX Upstream Module](https://nginx.org/en/docs/http/ngx_http_upstream_module.html): upstream groups, server selection và shared upstream behavior.
- [NGINX Real IP Module](https://nginx.org/en/docs/http/ngx_http_realip_module.html): trusted proxy và địa chỉ client.
- [NGINX Embedded Variables](https://nginx.org/en/docs/varindex.html): danh sách biến như request_id, request_time và upstream timings.
- [W3C Trace Context](https://www.w3.org/TR/trace-context/): traceparent và tracestate.
- [OpenTelemetry Documentation](https://opentelemetry.io/docs/): logs, metrics và distributed traces.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): ngữ nghĩa HTTP status và request/response.
