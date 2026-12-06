# Ghi log JSON và xử lý ký tự đặc biệt bằng escape=json

Trong module **NETWORK_PROXY_NGINX**, access log là nguồn dữ liệu quan trọng để quan sát request, phản hồi và hoạt động của upstream. Khi đưa log vào hệ thống tập trung như OpenSearch, Elasticsearch, Loki hoặc SIEM, định dạng JSON giúp mỗi request trở thành một event có field rõ ràng để lọc, tìm kiếm, tổng hợp và cảnh báo.

Nginx hỗ trợ tạo access log tùy chỉnh bằng **log_format**. Tham số **escape=json** yêu cầu Nginx escape các giá trị biến theo quy tắc phù hợp với chuỗi JSON. Điều này đặc biệt quan trọng với dữ liệu do client kiểm soát như User-Agent, Referer, host hoặc URI. Nếu không escape đúng, dấu ngoặc kép, dấu gạch chéo ngược hay ký tự điều khiển có thể làm hỏng JSON, khiến một dòng log bị tách hoặc tạo thêm nội dung giả trong parser.

Tuy nhiên, **escape=json không tự tạo một JSON document hoàn chỉnh**. Người cấu hình vẫn phải đặt dấu ngoặc kép quanh các giá trị chuỗi, dùng dấu phẩy đúng vị trí, không để dấu phẩy thừa và chỉ ghi giá trị số ở dạng JSON number khi biến chắc chắn luôn là số. Escape cũng không tự che token, cookie, password, query string nhạy cảm hoặc dữ liệu cá nhân. Một dòng log có thể hợp lệ về cú pháp nhưng vẫn vi phạm quyền riêng tư nếu ghi sai dữ liệu.

Bài học tập trung vào **cấu trúc log JSON theo từng request, cách dùng log_format escape=json, lựa chọn biến Nginx, xử lý ký tự đặc biệt và kiểm tra JSON bằng parser**. Nội dung gắn với access log, reverse proxy, upstream status/latency, request ID, bảo vệ thông tin nhạy cảm, log rotation và vận hành observability.

Sau bài này, bạn có thể:

- Giải thích vì sao JSON log hữu ích cho phân tích request và vận hành Nginx.
- Phân biệt JSON Lines (NDJSON) với một JSON array hoặc JSON document duy nhất.
- Cấu hình **log_format ... escape=json** và **access_log**.
- Giải thích vai trò của escape=json và giới hạn của nó.
- Phân biệt giá trị chuỗi và số trong JSON log.
- Chọn các biến request, client, response và upstream phù hợp.
- Xử lý dấu ngoặc kép, dấu gạch chéo ngược và ký tự điều khiển trong biến log.
- Tránh ghi Authorization, cookie, JWT, password, request body và query string nhạy cảm.
- Tạo request ID và truyền ID tới backend để correlation.
- Kết hợp buffered logging, conditional logging, syslog và log rotation.
- Phân biệt access log với error log.
- Kiểm tra từng dòng log bằng Python JSON parser và chẩn đoán log sai định dạng.

## 1. Vì sao dùng JSON access log?

Access log mặc định thường có dạng văn bản theo một chuỗi field phân cách bằng dấu cách:

```text
127.0.0.1 - - [06/Dec/2026:10:15:30 +0000] "GET /api/orders HTTP/1.1" 200 512 "-" "curl/8.0"
```

Dạng này dễ đọc bằng mắt, nhưng khi request line, User-Agent hoặc Referer chứa dấu cách và ký tự đặc biệt, parser phải dựa vào quy tắc phân tích phức tạp.

JSON biểu diễn dữ liệu theo key/value:

```json
{
  "time": "2026-12-06T10:15:30+00:00",
  "remote_addr": "192.0.2.10",
  "method": "GET",
  "uri": "/api/orders",
  "status": 200,
  "body_bytes_sent": 512,
  "request_time": 0.014
}
```

Mỗi field có tên rõ ràng. Công cụ downstream có thể lọc theo status, nhóm theo host, tính latency percentile, đếm request theo route hoặc phân tích lỗi upstream.

### 1.1. JSON Lines / NDJSON

Nginx ghi một dòng cho mỗi request. Mỗi dòng là một JSON object độc lập:

```json
{"time":"2026-12-06T10:15:30+00:00","method":"GET","uri":"/api/orders","status":200}
{"time":"2026-12-06T10:15:31+00:00","method":"POST","uri":"/api/orders","status":201}
{"time":"2026-12-06T10:15:32+00:00","method":"GET","uri":"/api/orders/42","status":404}
```

Định dạng này thường được gọi là JSON Lines hoặc NDJSON. Nó phù hợp với log streaming vì collector có thể đọc từng dòng mà không cần đợi dấu đóng của một array lớn.

Không thêm dấu phẩy giữa các dòng. Mỗi dòng phải tự parse được thành một JSON object hoàn chỉnh.

### 1.2. JSON log khác JSON array

Đây là JSON array:

```json
[
  {"status": 200},
  {"status": 404}
]
```

Nginx access log thông thường không tự bao toàn bộ file trong dấu ngoặc vuông và không tự chèn dấu phẩy giữa các request. Vì vậy, hãy cấu hình mỗi request thành một object trên một dòng, không tạo một array bằng cách thêm dấu ngoặc vào log_format.

### 1.3. Giá trị cho hệ thống observability

JSON log giúp:

- Lọc nhanh tất cả response 5xx.
- Tính p50/p95/p99 của request_time.
- Phân biệt latency Nginx và upstream.
- Tìm request theo request_id.
- Phân tích tỷ lệ cache HIT/MISS nếu có proxy cache.
- Đối chiếu upstream status khi load balancing/retry.
- Tạo dashboard theo virtual host, route hoặc backend.
- Chuyển log vào SIEM để phát hiện hành vi bất thường.

JSON chỉ chuẩn hóa cấu trúc. Ý nghĩa của từng field vẫn phải được thống nhất giữa Nginx, ứng dụng và hệ thống thu thập.

## 2. log_format và escape=json

### 2.1. log_format

Directive **log_format** định nghĩa format cho access log:

```nginx
http {
    log_format main
        '$remote_addr - $remote_user [$time_local] '
        '"$request" $status $body_bytes_sent';
}
```

Directive được đặt trong context **http**. Tên format ở đây là **main**; format chỉ được dùng khi khai báo access_log.

### 2.2. escape=json

Để tạo JSON:

```nginx
http {
    log_format access_json escape=json
        '{'
            '"time":"$time_iso8601",'
            '"remote_addr":"$remote_addr",'
            '"method":"$request_method",'
            '"uri":"$uri",'
            '"status":$status'
        '}';
}
```

Tham số **escape=json** yêu cầu Nginx escape giá trị biến phù hợp khi đưa vào JSON string. Nó xử lý các ký tự có thể phá vỡ chuỗi JSON, chẳng hạn dấu ngoặc kép, dấu gạch chéo ngược và ký tự điều khiển.

Tính năng escape=json có từ **NGINX 1.11.8**. Nếu chạy phiên bản cũ hơn, kiểm tra tài liệu/build và nâng cấp hoặc dùng một giải pháp log collector có khả năng serialize dữ liệu đúng. Không thay bằng escape=none.

### 2.3. Escape không tự thêm dấu ngoặc kép

Đây là điểm cần nhớ:

```nginx
log_format bad_json escape=json
    '{"user_agent":$http_user_agent}';
```

Nếu User-Agent là curl/8.0, output sẽ có dạng:

```json
{"user_agent":curl/8.0}
```

Đó không phải JSON hợp lệ vì giá trị chuỗi không được đặt trong dấu ngoặc kép.

Cách đúng:

```nginx
log_format good_json escape=json
    '{"user_agent":"$http_user_agent"}';
```

Output:

```json
{"user_agent":"curl/8.0"}
```

**escape=json escape nội dung biến; người cấu hình vẫn phải tạo cấu trúc JSON.**

### 2.4. Escape không sửa cấu trúc JSON tĩnh

Các dấu {, }, :, , và dấu ngoặc kép bao quanh field là phần format tĩnh do người viết cấu hình. Nginx không tự kiểm tra số lượng dấu phẩy, field name hay dấu ngoặc mở/đóng.

Cấu hình sau sai vì thiếu dấu ngoặc kép quanh tên field:

```nginx
log_format bad_json escape=json
    '{time:"$time_iso8601"}';
```

JSON yêu cầu tên field là string:

```nginx
log_format good_json escape=json
    '{"time":"$time_iso8601"}';
```

### 2.5. Phân biệt escape modes

NGINX log module có các chế độ escape:

| Mode | Mục đích |
|---|---|
| **default** | Escape theo quy tắc mặc định của Nginx log module |
| **json** | Escape giá trị theo quy tắc phù hợp cho JSON string |
| **none** | Không escape giá trị |

Đối với JSON access log, dùng **escape=json**. Chế độ default không đồng nghĩa JSON escaping; không giả định output default luôn parse được như JSON. Chế độ none có thể cho phép ký tự trong biến phá vỡ cấu trúc log.

## 3. Thiết kế schema cho JSON log

Một schema hữu ích nên cân bằng giữa khả năng điều tra, chi phí lưu trữ và bảo vệ dữ liệu.

### 3.1. Nhóm field cơ bản

| Field | Biến Nginx | Mục đích |
|---|---|---|
| time | $time_iso8601 | Timestamp có timezone |
| msec | $msec | Thời điểm dạng epoch với phần thập phân |
| request_id | $request_id | Correlation ID do Nginx tạo |
| remote_addr | $remote_addr | Client address hiện tại sau real IP processing |
| host | $host | Host được xử lý cho request |
| server_name | $server_name | Virtual host được chọn |
| method | $request_method | HTTP method |
| uri | $uri | URI hiện tại, không gồm query string |
| protocol | $server_protocol | HTTP protocol version |
| status | $status | HTTP status cuối |
| body_bytes_sent | $body_bytes_sent | Bytes body gửi tới client |
| request_time | $request_time | Tổng thời gian xử lý request tại Nginx |

### 3.2. Nhóm upstream

| Field | Biến Nginx | Mục đích |
|---|---|---|
| upstream_addr | $upstream_addr | Địa chỉ upstream được thử |
| upstream_status | $upstream_status | Status từ upstream |
| upstream_connect_time | $upstream_connect_time | Thời gian kết nối upstream |
| upstream_header_time | $upstream_header_time | Thời gian nhận header upstream |
| upstream_response_time | $upstream_response_time | Thời gian nhận response upstream |
| upstream_cache_status | $upstream_cache_status | Trạng thái proxy cache |

Các biến upstream có thể chứa nhiều giá trị khi Nginx retry qua nhiều server hoặc qua nhiều upstream group. Chúng có thể chứa dấu phẩy, dấu hai chấm hoặc giá trị -. Vì vậy, hãy log chúng dưới dạng JSON string, không giả định luôn là một số đơn lẻ.

### 3.3. Nhóm client metadata

Có thể ghi một số field như:

- $http_user_agent
- $http_referer
- $remote_port
- $request_length
- $connection
- $connection_requests

Đây là dữ liệu có nguồn gốc từ request hoặc connection. User-Agent và Referer có thể do client tùy ý gửi, có thể dài và có thể chứa thông tin nhận dạng. Chỉ log nếu có mục đích vận hành cụ thể.

### 3.4. Không phải biến nào cũng có mặt trong mọi binary

Một số biến phụ thuộc module hoặc phiên bản. Ví dụ biến Real IP chỉ có khi module tương ứng được build/nạp. Kiểm tra tài liệu và nginx -t trước khi thêm biến vào format dùng chung.

## 4. String và number trong JSON

JSON phân biệt string, number, boolean, null, object và array. Nginx log_format chủ yếu nội suy text vào format, nên người cấu hình phải quyết định kiểu field.

### 4.1. Field số luôn có dạng số

Có thể ghi các biến số ổn định không có dấu ngoặc kép:

```nginx
'"status":$status,'
'"body_bytes_sent":$body_bytes_sent,'
'"request_time":$request_time'
```

Output:

```json
{"status":200,"body_bytes_sent":512,"request_time":0.014}
```

Các field này có thể được parser nhận dưới dạng number và dùng để tính toán.

### 4.2. Field có thể chứa dấu gạch ngang phải là string

Ví dụ $upstream_response_time có thể là - nếu request không đi tới upstream hoặc có nhiều giá trị khi retry:

```nginx
'"upstream_response_time":"$upstream_response_time"'
```

Không viết:

```nginx
'"upstream_response_time":$upstream_response_time'
```

vì output - hoặc 0.012, 0.031 sẽ không phải JSON number hợp lệ.

Tương tự, upstream_addr và upstream_status nên là string.

### 4.3. Empty string và null

Nếu biến không có giá trị, Nginx thường ghi chuỗi rỗng hoặc giá trị placeholder tùy biến. Đặt biến trong dấu ngoặc kép giúp output vẫn là JSON string hợp lệ:

```json
{"upstream_addr":"","upstream_status":""}
```

Không tự ghi null bằng cách ghép chuỗi không kiểm soát. Nếu downstream cần null thực sự, có thể chuẩn hóa sau khi parse hoặc tạo biến có giá trị được kiểm soát chặt chẽ và xuất không có dấu ngoặc kép theo schema đã kiểm thử.

### 4.4. Tránh số JSON không hợp lệ

Không nội suy một biến tùy ý vào vị trí number. Nếu biến có thể là dấu gạch ngang, chuỗi hoặc rỗng, hãy đặt nó trong dấu ngoặc kép.

### 4.5. Schema version

Có thể thêm field:

```nginx
'"schema_version":"1",'
```

Khi thay đổi tên field, kiểu dữ liệu hoặc semantics, tăng version hoặc duy trì backward compatibility. Parser downstream cần biết field nào là string/number và có thể vắng mặt trong phiên bản cũ.

## 5. Mẫu JSON access log cho reverse proxy

Ví dụ dưới đây ghi các field hữu ích cho một Nginx reverse proxy. Nó cố ý không ghi full request line hoặc query string.

```nginx
http {
    log_format access_json escape=json
        '{'
            '"schema_version":"1",'
            '"time":"$time_iso8601",'
            '"msec":$msec,'
            '"request_id":"$request_id",'
            '"remote_addr":"$remote_addr",'
            '"host":"$host",'
            '"server_name":"$server_name",'
            '"method":"$request_method",'
            '"uri":"$uri",'
            '"protocol":"$server_protocol",'
            '"status":$status,'
            '"body_bytes_sent":$body_bytes_sent,'
            '"request_length":$request_length,'
            '"request_time":$request_time,'
            '"upstream_addr":"$upstream_addr",'
            '"upstream_status":"$upstream_status",'
            '"upstream_connect_time":"$upstream_connect_time",'
            '"upstream_header_time":"$upstream_header_time",'
            '"upstream_response_time":"$upstream_response_time",'
            '"upstream_cache_status":"$upstream_cache_status",'
            '"user_agent":"$http_user_agent"'
        '}';

    access_log /var/log/nginx/access.json access_json;
}
```

### 5.1. Vì sao URI dùng $uri?

$request_uri giữ URI ban đầu và query string. $request chứa request line, thường cũng bao gồm query string. Nếu query có access_token, email, search term hoặc dữ liệu cá nhân, log các biến này có thể làm lộ dữ liệu.

$uri là URI hiện tại đã được Nginx chuẩn hóa và không bao gồm query string. Tuy vậy, path vẫn có thể chứa account ID, email hoặc định danh nhạy cảm; hãy dùng route template hoặc map để giảm dữ liệu nếu cần.

### 5.2. Vì sao upstream fields là string?

Một request có thể retry qua nhiều upstream server. Các biến upstream có thể chứa chuỗi nhiều giá trị hoặc dấu -. Đặt trong dấu ngoặc kép đảm bảo JSON hợp lệ và giữ nguyên thông tin để parser downstream xử lý.

### 5.3. Vì sao user_agent được escape?

User-Agent là header do client gửi. Nó có thể chứa dấu ngoặc kép, dấu gạch chéo ngược hoặc chuỗi bất thường. escape=json giúp giá trị đó không đóng sớm chuỗi JSON hay tạo thêm dòng log giả.

### 5.4. Sample output

Một dòng log có thể trông như sau:

```json
{"schema_version":"1","time":"2026-12-06T10:15:30+00:00","msec":1796552130.123,"request_id":"a1b2c3d4e5f60718293a4b5c6d7e8f90","remote_addr":"192.0.2.10","host":"api.example.test","server_name":"api.example.test","method":"GET","uri":"/api/orders","protocol":"HTTP/1.1","status":200,"body_bytes_sent":512,"request_length":430,"request_time":0.014,"upstream_addr":"10.20.0.11:8080","upstream_status":"200","upstream_connect_time":"0.001","upstream_header_time":"0.012","upstream_response_time":"0.013","upstream_cache_status":"-","user_agent":"curl/8.0"}
```

Đây là ví dụ cấu trúc; địa chỉ, timestamp và ID không phải dữ liệu của một request thực.

## 6. Ký tự đặc biệt và log injection

### 6.1. Dấu ngoặc kép

Giả sử client gửi:

```http
User-Agent: test "quoted" client
```

Nếu format không escape và nội suy trực tiếp, output có thể bị phá cấu trúc:

```json
{"user_agent":"test "quoted" client"}
```

Đây là JSON không hợp lệ. Với escape=json, dấu ngoặc kép bên trong được escape và parser vẫn nhận đúng một string.

### 6.2. Dấu gạch chéo ngược

Một giá trị chứa backslash cũng phải được escape:

```text
agent\name
```

Trong JSON string, backslash có ý nghĩa escape. Nếu không xử lý, nó có thể tạo escape sequence sai hoặc làm parser từ chối dòng log.

### 6.3. Ký tự điều khiển và newline

Ký tự điều khiển, carriage return hoặc line feed có thể phá ranh giới một dòng log nếu được ghi thô. JSON escaping chuyển các ký tự này sang biểu diễn escaped phù hợp thay vì để chúng tạo dòng mới trong output.

Một HTTP client bình thường không thể gửi CR/LF tùy ý bên trong header vì protocol parser có thể từ chối request. Tuy nhiên, log có thể chứa dữ liệu đến từ nhiều biến hoặc hệ thống khác; luôn escape các biến động.

### 6.4. Log injection

Nếu attacker có thể làm dữ liệu request xuất hiện như một dòng log giả, công cụ phân tích có thể hiểu sai số request, status hoặc nội dung sự kiện. Đây là log injection.

escape=json giúp bảo vệ cấu trúc string của JSON log, nhưng không xác thực dữ liệu. Một User-Agent độc hại vẫn có thể xuất hiện trong log như một chuỗi độc hại đã được escape. Downstream vẫn cần giới hạn độ dài, kiểm soát quyền truy cập và tránh render HTML không an toàn.

### 6.5. Escape không phải redaction

Escape không che dữ liệu. Nếu query string chứa token và bạn log $request_uri, token vẫn nằm trong log, chỉ được escape về mặt cú pháp nếu có ký tự đặc biệt.

Tương tự, escape=json không xóa:

- Authorization bearer token.
- Cookie và session ID.
- Password hoặc API secret.
- Request body có dữ liệu cá nhân.
- Email, số điện thoại hoặc định danh nhạy cảm.
- Query parameter chứa access token hoặc reset token.

Thiết kế schema theo nguyên tắc data minimization: chỉ ghi dữ liệu thực sự cần để vận hành.

## 7. Chọn biến log an toàn và hữu ích

### 7.1. Nên cân nhắc

| Biến | Mục đích | Lưu ý |
|---|---|---|
| $time_iso8601 | Timestamp dễ đọc | Có timezone |
| $msec | Timestamp số | Hữu ích khi sort chính xác |
| $request_id | Correlation | ID do Nginx tạo |
| $remote_addr | Client address | Sau Real IP processing nếu được cấu hình |
| $realip_remote_addr | Peer ban đầu | Cần Real IP module |
| $server_name | Virtual host | Hữu ích khi có nhiều host |
| $request_method | Method | GET/POST/... |
| $uri | Path không có query | Có thể cần route template |
| $status | Response status | Number |
| $body_bytes_sent | Response body bytes | Number |
| $request_time | Tổng request time | Number |
| $upstream_addr | Backend đã chọn | String, có thể nhiều giá trị |
| $upstream_status | Backend status | String, có thể nhiều giá trị |
| $upstream_response_time | Backend latency | String, có thể nhiều giá trị |
| $upstream_cache_status | Cache status | Có thể là dấu - |

### 7.2. Cần cân nhắc trước khi log

- $http_user_agent: có thể dài, giả mạo hoặc có fingerprinting value.
- $http_referer: có thể chứa query hoặc URL nhạy cảm.
- $host: do request tác động; cần escape và có thể chuẩn hóa.
- $request_uri: bao gồm query string.
- $request: có thể chứa query string.
- $http_x_forwarded_for: client/proxy chain có thể bị giả mạo nếu trust chain sai.
- $remote_user: chỉ hữu ích nếu auth module đã xác định user; không tự thêm vào mọi hệ thống.

### 7.3. Không log credential

Tránh ghi trực tiếp:

```nginx
'"authorization":"$http_authorization",'
'"cookie":"$http_cookie",'
'"request_body":"$request_body",'
'"query":"$args"'
```

Những field này có thể chứa bearer token, session, password, dữ liệu cá nhân hoặc secret. Nếu cần audit một hành động, log actor ID đã xác minh, resource type, action, outcome và request ID theo schema đã phê duyệt.

### 7.4. Route template

Để tránh ghi ID cá nhân trong path, có thể map URI sang route name:

```nginx
map $uri $route_name {
    default "other";
    ~^/api/orders "orders";
    ~^/api/users "users";
    ~^/api/reports "reports";
}
```

Sau đó log $route_name thay vì path đầy đủ nếu dashboard chỉ cần nhóm route. Các pattern cần được thiết kế để không gom nhầm route; map chỉ là phân loại, không phải authorization.

## 8. Request ID và correlation

### 8.1. Nginx tạo request ID

Biến **$request_id** tạo một ID cho request. Ghi ID vào JSON log:

```nginx
'"request_id":"$request_id",'
```

ID này giúp đối chiếu access log với trace, backend log và incident ticket.

### 8.2. Truyền request ID tới upstream

```nginx
location /api/ {
    proxy_set_header X-Request-ID $request_id;
    proxy_pass http://api_backend;
}
```

Backend có thể ghi cùng request ID để liên kết event ở gateway và ứng dụng.

### 8.3. Không tin client-provided request ID một cách mù quáng

Nếu client gửi X-Request-ID, Nginx nên tạo ID riêng hoặc kiểm tra format/độ dài trước khi chấp nhận. Một client có thể gửi ID trùng để gây nhầm lẫn trong điều tra.

Nếu cần giữ ID từ upstream gateway, chỉ tin gateway đã xác thực và ghi đè giá trị client gửi. Ghi rõ nguồn ID trong schema.

### 8.4. Correlation không phải authentication

Request ID chỉ là định danh một request. Nó không chứng minh user, tenant hoặc quyền. Không dùng request_id làm rate limit key hay authorization identity.

## 9. Kết hợp access log với upstream metrics

Nginx reverse proxy có thể ghi thời gian tổng và các mốc upstream để tìm bottleneck.

### 9.1. request_time

$request_time đo thời gian từ lúc Nginx đọc byte đầu tiên của request client đến khi ghi xong log sau khi gửi response. Đây là tổng thời gian quan sát tại Nginx.

### 9.2. upstream_connect_time

$upstream_connect_time đo thời gian thiết lập kết nối tới upstream. Nếu cao, kiểm tra network, connection reuse, backend accept queue và DNS nếu dùng hostname.

### 9.3. upstream_header_time

$upstream_header_time đo thời gian từ lúc kết nối tới upstream đến khi nhận header response. Giá trị cao có thể chỉ ra backend xử lý chậm trước khi trả header.

### 9.4. upstream_response_time

$upstream_response_time đo thời gian nhận response từ upstream. Khi retry, biến có thể chứa nhiều giá trị. Hãy giữ nguyên dạng string để không mất chuỗi retry.

### 9.5. Upstream status và address

$upstream_status và $upstream_addr giúp biết Nginx đã thử backend nào và nhận status gì. Khi retry, có thể có nhiều cặp giá trị. Đừng parse bằng cách giả định chỉ có một server.

### 9.6. Cache status

Nếu dùng proxy cache, có thể thêm $upstream_cache_status để phân tích HIT, MISS, EXPIRED, REVALIDATED, BYPASS hoặc các trạng thái tương ứng. Biến này có thể là dấu - khi không áp dụng, vì vậy ghi như JSON string.

## 10. Cấu hình access_log

### 10.1. Dùng JSON format

```nginx
http {
    log_format access_json escape=json
        '{"time":"$time_iso8601","method":"$request_method","uri":"$uri","status":$status}';

    access_log /var/log/nginx/access.json access_json;
}
```

Đường dẫn log phải tồn tại hoặc được Nginx có quyền tạo/mở theo quyền filesystem và service account.

### 10.2. Buffered logging

```nginx
access_log /var/log/nginx/access.json access_json buffer=32k flush=5s;
```

Buffer giúp gom nhiều log record trước khi ghi ra disk, giảm số lần write nhỏ. flush đặt thời gian tối đa để đẩy dữ liệu còn trong buffer.

Đổi lại, nếu process hoặc host gặp sự cố trước khi buffer được flush, một phần log gần nhất có thể mất. Chọn buffer/flush theo yêu cầu durability và tải.

Buffer size phải phù hợp với filesystem và cách ghi log. Kiểm thử với traffic thực tế và dung lượng disk.

### 10.3. Nhiều access log

Nginx có thể ghi một request vào nhiều access log:

```nginx
access_log /var/log/nginx/access.json access_json;
access_log syslog:server=127.0.0.1:514,facility=local7,tag=nginx,severity=info access_json;
```

Cách này hữu ích khi vừa cần file local vừa gửi tới syslog collector. Xác minh syslog endpoint, network policy, buffering và behavior khi collector không sẵn sàng.

### 10.4. Conditional logging

Có thể dùng map để chỉ log một nhóm status:

```nginx
map $status $log_errors_only {
    ~^[45] 1;
    default 0;
}

access_log /var/log/nginx/errors.json access_json if=$log_errors_only;
```

Ví dụ này chỉ ghi response 4xx và 5xx vào file riêng. Không nên bỏ toàn bộ success log nếu cần tính traffic baseline hoặc điều tra hành vi bình thường. Có thể duy trì một access log tổng và một log phụ có điều kiện.

### 10.5. access_log off

```nginx
location = /health {
    access_log off;
    return 200 "ok\n";
}
```

Tắt log cho health check có tần suất rất cao có thể giảm noise. Nhưng cần giữ một metric hoặc log khác nếu health request có ý nghĩa trong monitoring.

### 10.6. Kế thừa access_log

Directive access_log được kế thừa từ context cha nếu context hiện tại không khai báo access_log riêng. Nếu location khai báo access_log, nó có thể thay thế các access_log kế thừa ở cấp server/http.

Khi cấu hình nhiều file log, kiểm tra nginx -T để tránh vô tình bỏ log ở location con.

## 11. Access log và error log là hai hệ thống khác nhau

### 11.1. Access log

Access log ghi một record cho request sau khi xử lý. Nó được cấu hình bằng log_format, access_log và các biến request/response/upstream. Có thể định dạng access log thành JSON bằng escape=json.

### 11.2. Error log

Error log ghi sự kiện vận hành và lỗi như upstream connect failed, timeout, permission denied, SSL handshake error, configuration/runtime warning hoặc worker/process issue.

```nginx
error_log /var/log/nginx/error.log warn;
```

**log_format escape=json không áp dụng cho error_log.** Error log có format riêng do Nginx tạo. Nếu cần đưa error log vào pipeline JSON, dùng syslog/agent/collector để parse hoặc bọc event theo cách phù hợp; không giả định có thể đặt access_json làm format của error_log.

### 11.3. Chọn log level

Error log hỗ trợ các mức như debug, info, notice, warn, error, crit, alert và emerg. Chọn level theo nhu cầu. Debug có thể rất nhiều dữ liệu và có thể chứa thông tin request; chỉ bật có kiểm soát, trong thời gian ngắn và ở môi trường phù hợp.

### 11.4. Correlate access và error log

Dùng timestamp, host, upstream address và request ID khi có thể. Access log có thể ghi $request_id; error log không tự động trở thành JSON chỉ vì request ID được ghi trong access log. Có thể dùng debug/trace tooling hoặc application log để nối request ID xuyên hệ thống.

## 12. Bảo vệ dữ liệu trong log

### 12.1. Data minimization

Chỉ log những field cần cho vận hành, bảo mật và audit. Một schema nhỏ, nhất quán thường hữu ích hơn log mọi header.

### 12.2. Không ghi token và cookie

Không ghi Authorization bearer token, cookie session, JWT, API key secret, password, OTP, reset code hoặc request body có thông tin cá nhân/dữ liệu thanh toán.

Escape JSON chỉ giữ cấu trúc; nó không làm credential an toàn khi lưu.

### 12.3. Query string

Nhiều ứng dụng đặt filter, email, token hoặc reset code trong query string. $request_uri và $request có thể ghi chúng. Dùng $uri nếu không cần query; nếu cần một vài query parameter, chỉ map allowlist các giá trị không nhạy cảm và kiểm tra encoding.

### 12.4. IP address và privacy

IP address có thể là dữ liệu cá nhân theo chính sách tổ chức/pháp luật. Xác định retention, quyền truy cập, masking/pseudonymization và mục đích sử dụng. Không gửi IP/account ID vào metric labels có cardinality cao.

### 12.5. User-Agent và Referer

User-Agent/Referer hữu ích khi chẩn đoán client, nhưng có thể chứa fingerprinting hoặc URL nhạy cảm. Có thể giới hạn độ dài hoặc map thành nhóm browser/source ở collector. Không dùng giá trị này làm identity hoặc authorization key.

### 12.6. Quyền truy cập và retention

Log thường chứa thông tin nội bộ. Cần quyền đọc file tối thiểu, TLS khi chuyển log qua network, retention phù hợp, chính sách xóa/ẩn danh, audit truy cập log tập trung, quota disk và alert khi log partition gần đầy.

## 13. Log rotation và vận hành file

### 13.1. Vì sao cần rotation?

Access log tăng theo số request. Nếu không rotate, disk có thể đầy và ảnh hưởng cả Nginx lẫn hệ điều hành.

### 13.2. Rename rồi reopen

Quy trình phổ biến:

1. Logrotate đổi tên file hiện tại.
2. Nginx nhận tín hiệu reopen.
3. Nginx đóng file descriptor cũ và mở file mới.
4. Log tiếp tục ghi vào file mới.

Có thể dùng:

```bash
nginx -s reopen
```

Dùng đúng binary, config path và prefix của instance đang chạy. Trên service manager, có thể gửi USR1 theo quy trình vận hành của hệ thống.

### 13.3. Không truncate tùy tiện

Nếu xóa hoặc truncate file mà Nginx vẫn giữ file descriptor cũ, dữ liệu có thể tiếp tục ghi vào inode đã bị unlink hoặc không giải phóng disk như mong đợi. Dùng cơ chế reopen chuẩn sau khi rotate.

### 13.4. Buffered logging và rotation

Nếu dùng buffer, log record có thể chưa được flush tại thời điểm rotate. Cần kiểm tra flush interval, reopen signal và collector để không tạo khoảng trống hoặc trùng event.

### 13.5. Syslog và agent

Có thể gửi access log tới syslog hoặc để agent tail file. Kiểm tra backpressure, disk buffer, retry, duplicate delivery và chính sách khi collector mất kết nối. Không để một log collector không ổn định làm cạn disk hoặc chặn worker.

## 14. Lab: tạo và parse JSON access log

Lab dùng Nginx local, một Python backend và curl. Mục tiêu là xác nhận mỗi request tạo một JSON line hợp lệ, biến có ký tự đặc biệt được escape và query string nhạy cảm không xuất hiện trong log.

**Yêu cầu:** Linux lab có Nginx, Python 3 và curl. Dùng loopback: Nginx port 18081, backend port 19080. Các file lab nằm trong /tmp/nginx-json-log-lab. Không sử dụng PID, log path hoặc port của Nginx production.

### 14.1. Tạo thư mục

```bash
mkdir -p /tmp/nginx-json-log-lab/logs
```

### 14.2. Tạo backend Python

Lưu file /tmp/nginx-json-log-lab/backend.py:

```python
from http.server import BaseHTTPRequestHandler, HTTPServer
import json

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        request_id = self.headers.get("X-Request-ID", "")
        body = json.dumps({
            "ok": True,
            "path": self.path.split("?", 1)[0],
            "request_id": request_id
        }).encode("utf-8")

        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):
        # Không ghi toàn bộ request headers hoặc query string.
        print("backend:", self.command, self.path.split("?", 1)[0], flush=True)

HTTPServer(("127.0.0.1", 19080), Handler).serve_forever()
```

Backend chỉ phục vụ fixture cho lab. Nó ghi path không có query string và request ID để quan sát correlation.

### 14.3. Chạy backend

Mở terminal riêng:

```bash
python3 /tmp/nginx-json-log-lab/backend.py
```

Giữ terminal mở để backend nhận request.

### 14.4. Tạo cấu hình Nginx

Lưu file /tmp/nginx-json-log-lab/nginx.conf:

```nginx
worker_processes 1;
pid /tmp/nginx-json-log-lab/nginx.pid;
error_log /tmp/nginx-json-log-lab/logs/error.log notice;

events {
    worker_connections 512;
}

http {
    log_format access_json escape=json
        '{'
            '"schema_version":"1",'
            '"time":"$time_iso8601",'
            '"msec":$msec,'
            '"request_id":"$request_id",'
            '"remote_addr":"$remote_addr",'
            '"host":"$host",'
            '"method":"$request_method",'
            '"uri":"$uri",'
            '"protocol":"$server_protocol",'
            '"status":$status,'
            '"body_bytes_sent":$body_bytes_sent,'
            '"request_time":$request_time,'
            '"upstream_addr":"$upstream_addr",'
            '"upstream_status":"$upstream_status",'
            '"upstream_response_time":"$upstream_response_time",'
            '"user_agent":"$http_user_agent"'
        '}';

    access_log /tmp/nginx-json-log-lab/logs/access.json
        access_json buffer=16k flush=1s;

    upstream log_backend {
        server 127.0.0.1:19080;
    }

    server {
        listen 127.0.0.1:18081;
        server_name json-log-lab.local;

        location = /health {
            default_type text/plain;
            return 200 "ok\n";
        }

        location /api/ {
            proxy_set_header Host $host;
            proxy_set_header X-Request-ID $request_id;
            proxy_pass http://log_backend;
        }
    }
}
```

### 14.5. Kiểm tra và khởi động Nginx

```bash
nginx -t \
  -c /tmp/nginx-json-log-lab/nginx.conf \
  -p /tmp/nginx-json-log-lab/
```

Nếu cấu hình hợp lệ và port loopback chưa bị chiếm:

```bash
nginx \
  -c /tmp/nginx-json-log-lab/nginx.conf \
  -p /tmp/nginx-json-log-lab/
```

Nếu Nginx báo lỗi cú pháp escape=json, kiểm tra phiên bản. Tính năng này có từ NGINX 1.11.8.

### 14.6. Gửi request health

```bash
curl -i http://127.0.0.1:18081/health
```

Kỳ vọng HTTP 200. Upstream fields trong log có thể là chuỗi rỗng vì request được xử lý trực tiếp bởi Nginx.

### 14.7. Gửi request tới backend

```bash
curl -i http://127.0.0.1:18081/api/check
```

Kỳ vọng HTTP 200, body có request_id. Access log chứa upstream address, status và response time.

### 14.8. Kiểm tra ký tự đặc biệt

Gửi User-Agent có dấu ngoặc kép và backslash:

```bash
curl -i \
  -H 'User-Agent: lab "quoted" \ slash' \
  'http://127.0.0.1:18081/api/check?token=DO_NOT_LOG'
```

Trong JSON log, giá trị User-Agent phải được escape và vẫn nằm trong một JSON string hợp lệ. Query parameter token=DO_NOT_LOG không được xuất hiện vì format chỉ ghi $uri, không ghi $request_uri hoặc $request.

### 14.9. Tạo response 404

```bash
curl -i http://127.0.0.1:18081/not-found
```

Kỳ vọng HTTP 404 và một JSON line riêng. Có thể dùng status để lọc request lỗi.

### 14.10. Đợi buffer flush và đọc log

```bash
sleep 2
cat /tmp/nginx-json-log-lab/logs/access.json
```

Mỗi dòng phải là một JSON object hoàn chỉnh. Không có dấu phẩy giữa các dòng.

### 14.11. Parse từng dòng bằng Python

```bash
python3 -c 'import json,pathlib; p=pathlib.Path("/tmp/nginx-json-log-lab/logs/access.json"); lines=[x for x in p.read_text(encoding="utf-8").splitlines() if x]; rows=[json.loads(x) for x in lines]; print("parsed",len(rows),"JSON events"); [print(x["status"],x["uri"],x["user_agent"]) for x in rows]; assert all("token=DO_NOT_LOG" not in x for x in lines)'
```

Kết quả mong đợi:

- Tất cả dòng parse thành công.
- Có event /health, /api/check và /not-found.
- User-Agent có dấu ngoặc kép/backslash vẫn là một string.
- Query token thử nghiệm không có trong log.

Nếu parser báo JSONDecodeError, lấy đúng dòng lỗi, kiểm tra dấu ngoặc kép, dấu phẩy, kiểu số và escape mode. Không sửa log bằng cách xóa ký tự thủ công; sửa log_format rồi tạo request mới.

### 14.12. Dừng lab

Dừng đúng Nginx instance:

```bash
nginx -s quit \
  -c /tmp/nginx-json-log-lab/nginx.conf \
  -p /tmp/nginx-json-log-lab/
```

Dừng Python backend trong terminal lab. Xác nhận cả hai process đã dừng trước khi dọn thư mục. Không dùng lệnh stop mặc định để dừng Nginx production.

## 15. Chẩn đoán lỗi JSON logging

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| JSON parser báo lỗi ở dấu ngoặc kép | Biến string chưa được escape hoặc thiếu dấu ngoặc kép ngoài | Dùng escape=json và đặt biến string trong dấu ngoặc kép |
| Log line bị tách thành nhiều dòng | Ký tự điều khiển/newline không được escape | Kiểm tra biến động và escape mode |
| Field upstream_response_time không parse | Ghi biến có dấu - hoặc nhiều giá trị như JSON number | Đặt field trong dấu ngoặc kép |
| Log có dấu phẩy thừa | Format có trailing comma | Kiểm tra cấu trúc log_format |
| Field user_agent bị cắt hoặc phá JSON | Format không dùng escape=json | Bật escape=json |
| Query token xuất hiện trong log | Dùng $request hoặc $request_uri | Chuyển sang $uri/route template và bỏ query nhạy cảm |
| JSON hợp lệ nhưng lộ credential | Ghi Authorization/cookie/body | Loại field nhạy cảm, redaction ở nguồn |
| Không có log ở location con | access_log inheritance bị thay thế | Kiểm tra access_log trong location và nginx -T |
| Log xuất hiện trễ | Buffered access log chưa flush | Kiểm tra buffer/flush và collector |
| File log không tạo được | Permission, path hoặc disk | Worker user, directory permission, disk space |
| Sau rotation log vẫn ghi file cũ | Nginx chưa reopen file | Gửi reopen signal đúng instance |
| Error log không phải JSON | error_log không dùng log_format | Dùng collector/syslog parser riêng |
| Nhiều event upstream trong một field | Retry hoặc nhiều upstream peer | Giữ field dạng string và parse theo semantics |
| Timestamp lệch | Clock/timezone của host | Đồng bộ thời gian và giữ timezone |
| Parser downstream đổi status thành string | Schema/type mapping không nhất quán | Version schema và thống nhất kiểu dữ liệu |
| Log volume tăng quá nhanh | Log mọi header hoặc debug/noise | Tối giản schema, conditional logging, sampling ở collector |
| Request ID không khớp backend | Chưa proxy_set_header hoặc backend không log ID | Truyền và ghi cùng request ID |

### 15.1. Kiểm tra Nginx format

```bash
nginx -T
nginx -t
```

Xác nhận log_format nằm trong http context, format có escape=json, string variables được đặt trong dấu ngoặc kép, numeric variables có kiểu phù hợp, không có trailing comma, access_log dùng đúng tên format và location con không vô tình tắt hoặc thay access log.

### 15.2. Kiểm tra bằng parser thật

Không chỉ nhìn log bằng mắt. Dùng JSON parser của ngôn ngữ hoặc hệ thống thu thập để parse từng dòng. Một dòng có thể trông đúng khi xem terminal nhưng vẫn sai do control character hoặc quote.

### 15.3. Phân biệt lỗi format và lỗi collector

Nếu file local parse được nhưng log platform không nhận, kiểm tra pipeline collector:

- Multiline detection có ghép nhiều JSON lines sai không?
- Agent có coi dấu ngoặc trong message là multiline không?
- Encoding UTF-8 có được giữ không?
- Timestamp parser có hiểu timezone không?
- Field mapping có xung đột kiểu không?
- Collector có truncate line theo giới hạn byte không?

Không thay đổi Nginx format nếu lỗi thực tế nằm ở parser/collector.

## 16. Bài tập vận dụng có đáp án

### Bài 1. escape=json làm gì?

Directive escape=json tự tạo toàn bộ JSON object không?

**Đáp án:** Không. Nó escape giá trị biến để phù hợp với JSON string. Người viết vẫn phải đặt dấu ngoặc kép, field name, dấu phẩy và ngoặc nhọn đúng.

### Bài 2. User-Agent có quote

Client gửi User-Agent chứa dấu ngoặc kép. Vì sao cần escape=json?

**Đáp án:** Nếu không escape, quote bên trong có thể đóng sớm JSON string và làm hỏng dòng log. escape=json giữ giá trị trong một string hợp lệ.

### Bài 3. upstream_response_time

Có nên ghi upstream_response_time không có quote không?

**Đáp án:** Không nên. Biến có thể là dấu gạch ngang hoặc chuỗi nhiều giá trị khi retry. Ghi dưới dạng JSON string.

### Bài 4. status

Có thể ghi status như JSON number không?

**Đáp án:** Có. $status luôn là mã status dạng số, nên có thể ghi không có dấu ngoặc kép.

### Bài 5. Query string

Vì sao dùng $uri thay vì $request_uri trong schema mặc định?

**Đáp án:** $request_uri chứa query string, nơi có thể xuất hiện token, email hoặc dữ liệu nhạy cảm. $uri không chứa query string.

### Bài 6. escape=default

escape=default có tương đương escape=json không?

**Đáp án:** Không. Default mode có quy tắc escape riêng của Nginx log module và không nên giả định luôn tạo JSON string hợp lệ. Dùng escape=json cho JSON format.

### Bài 7. escape=none

Khi nào nên dùng escape=none cho JSON access log?

**Đáp án:** Không nên dùng. Giá trị không escape có thể chứa quote, backslash hoặc control characters phá cấu trúc log.

### Bài 8. NDJSON

Mỗi dòng Nginx JSON log có cần dấu phẩy cuối dòng không?

**Đáp án:** Không. Mỗi dòng là một JSON object độc lập; không phải phần tử của một JSON array.

### Bài 9. access log và error log

Có thể dùng log_format escape=json cho error_log không?

**Đáp án:** Không. log_format/access_log định dạng access log; error_log có format riêng.

### Bài 10. Request ID

Có nên dùng request_id làm identity hoặc rate-limit key không?

**Đáp án:** Không. Request ID chỉ correlation cho một request, không xác định principal hay account ổn định.

### Bài 11. Header do client gửi

User-Agent có phải dữ liệu tin cậy không?

**Đáp án:** Không. Nó do client kiểm soát; escape để bảo vệ cấu trúc, nhưng không được dùng làm authentication/authorization identity.

### Bài 12. JSON hợp lệ nhưng lộ token

Log parse được nhưng chứa Authorization Bearer. Có an toàn không?

**Đáp án:** Không. JSON escaping không phải redaction. Phải loại token khỏi log.

### Bài 13. Buffered log

buffer=32k flush=5s có trade-off gì?

**Đáp án:** Giảm số lần ghi nhỏ nhưng log gần nhất có thể mất nếu process/host sự cố trước khi flush. Chọn theo durability và tải.

### Bài 14. Conditional logging

Dùng map status 4xx/5xx để log riêng có thay thế access log tổng không?

**Đáp án:** Không nhất thiết. Log lỗi giúp giảm noise nhưng log tổng vẫn cần cho baseline, traffic analysis và điều tra.

### Bài 15. Rotation

Sau khi rename access log, vì sao cần reopen?

**Đáp án:** Nginx giữ file descriptor đang mở. Reopen giúp đóng file cũ và mở file mới theo đường dẫn hiện tại.

### Bài 16. Upstream retry

upstream_addr có thể chứa nhiều địa chỉ không?

**Đáp án:** Có. Khi retry hoặc thử nhiều upstream peer, biến có thể chứa nhiều giá trị. Giữ dạng string để không làm hỏng JSON.

### Bài 17. JSON parser lỗi

Log format đã escape biến nhưng parser vẫn báo lỗi. Cần kiểm tra gì?

**Đáp án:** Dấu ngoặc kép quanh string variables, dấu phẩy thừa, field number không hợp lệ, quote tĩnh và collector multiline/truncation.

### Bài 18. PII trong path

Dùng $uri có bảo đảm không có dữ liệu cá nhân không?

**Đáp án:** Không. Path vẫn có thể chứa email, account ID hoặc định danh. Dùng route template/map và chính sách redaction nếu cần.

## 17. Checklist triển khai JSON access log

### Schema và cấu trúc

- [ ] Mỗi request tạo một JSON object trên một dòng.
- [ ] Định dạng NDJSON không có dấu phẩy giữa các dòng.
- [ ] log_format được khai báo trong http context.
- [ ] Có escape=json.
- [ ] String variables được đặt trong dấu ngoặc kép.
- [ ] Numeric fields chỉ không quote khi biến chắc chắn là number.
- [ ] Upstream values được ghi dạng string.
- [ ] Không có trailing comma hoặc ngoặc thiếu.
- [ ] Có schema version và timestamp timezone rõ ràng.

### Lựa chọn dữ liệu

- [ ] Có request ID để correlation.
- [ ] Có status, request_time và field upstream cần thiết.
- [ ] Dùng $uri hoặc route template nếu không cần query.
- [ ] Không ghi Authorization, cookie, JWT, password hoặc request body nhạy cảm.
- [ ] User-Agent/Referer chỉ được ghi khi có mục đích.
- [ ] IP và account identifier có retention/privacy policy.
- [ ] Không đưa high-cardinality ID vào metrics labels.

### Escape và kiểm thử

- [ ] Nginx version hỗ trợ escape=json.
- [ ] Đã test dấu ngoặc kép và backslash trong biến.
- [ ] Đã xác nhận control characters không phá dòng.
- [ ] Đã parse mọi dòng bằng JSON parser.
- [ ] Đã xác nhận query token thử nghiệm không xuất hiện.
- [ ] Đã kiểm tra Unicode/UTF-8 qua collector.
- [ ] Đã kiểm tra upstream retry values và dấu gạch ngang.

### Vận hành

- [ ] access_log dùng đúng format.
- [ ] Conditional logging không làm mất dữ liệu cần audit.
- [ ] Buffer/flush phù hợp yêu cầu durability.
- [ ] Error log được quản lý riêng.
- [ ] Log rotation gửi reopen đúng Nginx instance.
- [ ] Disk quota, retention và alert đã được thiết lập.
- [ ] Quyền đọc log được giới hạn.
- [ ] Collector/syslog có retry và backpressure policy.
- [ ] Đã chạy nginx -t và xác minh output thực tế.

## 18. Tổng kết

JSON access log giúp Nginx đưa mỗi request thành một event có field rõ ràng, thuận tiện cho tìm kiếm, dashboard, alert và phân tích upstream. Dùng **log_format escape=json** để escape các giá trị biến có thể chứa dấu ngoặc kép, backslash hoặc ký tự điều khiển. Người cấu hình vẫn phải tạo đúng cấu trúc JSON: tên field, dấu ngoặc kép cho string, kiểu number phù hợp và dấu phẩy/ngoặc chính xác.

Hãy thiết kế schema có timestamp, request ID, client, host, method, URI, status, request_time và upstream metrics cần thiết. Các biến upstream có thể chứa nhiều giá trị hoặc dấu gạch ngang nên cần ghi dưới dạng string. Dùng $uri hoặc route template khi không cần query string; tránh ghi Authorization, cookie, JWT, password và request body.

escape=json bảo vệ cú pháp string nhưng không redaction dữ liệu, không xác thực header và không tự làm log thành JSON array. Kiểm thử từng dòng bằng JSON parser, quản lý schema version, phân biệt access log với error log, cấu hình rotation/reopen và bảo vệ quyền truy cập log. Một schema nhỏ, ổn định và không chứa secret thường hữu ích hơn việc ghi mọi biến Nginx có thể lấy được.

## Tài liệu tham khảo

- [NGINX — ngx_http_log_module: log_format](https://nginx.org/en/docs/http/ngx_http_log_module.html#log_format)
- [NGINX — ngx_http_log_module: access_log](https://nginx.org/en/docs/http/ngx_http_log_module.html#access_log)
- [NGINX — Embedded Variables](https://nginx.org/en/docs/varindex.html)
- [RFC 8259 — The JavaScript Object Notation (JSON) Data Interchange Format](https://www.rfc-editor.org/rfc/rfc8259)
- [NDJSON — Newline Delimited JSON](https://github.com/ndjson/ndjson-spec)
