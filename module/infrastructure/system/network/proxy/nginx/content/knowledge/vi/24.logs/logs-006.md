# Ghi địa chỉ upstream, trạng thái upstream và các lần thử lại

## 1. Vì sao cần ghi lại hành trình qua upstream?

Khi Nginx làm reverse proxy, một request từ client có thể được chuyển tới một hoặc nhiều backend. Backend đầu tiên có thể không kết nối được, timeout hoặc trả status mà policy cho phép retry. Nginx có thể chuyển request sang server khác trong cùng upstream group trước khi trả response cuối cùng cho client.

Nếu access log chỉ ghi `$status`, người vận hành chỉ thấy kết quả cuối như 200, 502 hoặc 504. Dữ liệu đó chưa trả lời được:

- Nginx đã chọn backend nào?
- Request đã thử bao nhiêu backend?
- Backend nào trả 503 trước khi lần thử tiếp theo thành công?
- Thời gian mất ở bước kết nối, nhận response header hay truyền toàn bộ response?
- Client nhận 200 sau retry hay backend đầu tiên đã xử lý thành công?
- Có internal redirect sang upstream group khác trong quá trình xử lý không?

Nginx cung cấp các biến `$upstream_*` để ghi lại địa chỉ, status, thời gian và dữ liệu của từng lần giao tiếp với upstream. Khi đặt các biến này cạnh `$status`, `$request_time`, request ID và thông tin route, access log trở thành bằng chứng để phân biệt lỗi backend, lỗi kết nối và hành vi retry.

Bài thuộc chương **Nhật ký** của module `NETWORK_PROXY_NGINX`. Module thực hành cấu hình Nginx làm web server và reverse proxy với virtual host, `location`, `upstream`, cân bằng tải, TLS/HTTPS; đồng thời mở rộng sang cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước các backend.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt `$status` của response client với `$upstream_status` của backend.
2. Ghi `$upstream_addr`, `$upstream_status` và các biến thời gian upstream.
3. Đọc dấu phân cách giữa nhiều lần thử trong cùng upstream group và giữa các group.
4. Cấu hình `proxy_next_upstream`, giới hạn số lần thử và thời gian retry.
5. Hiểu trường hợp request được retry và trường hợp Nginx không thể retry.
6. Nhận biết rủi ro retry request không idempotent.
7. Thiết kế `log_format` có cấu trúc để truy vấn và đối chiếu các lần thử.
8. Chẩn đoán 502, 503, 504 và độ trễ upstream từ access log cùng error log.

## 2. Các biến upstream cần ghi

Các biến dưới đây thuộc HTTP upstream module. Chúng có thể được dùng trong `log_format` để ghi trạng thái xử lý sau khi request hoàn tất.

| Biến | Nội dung | Cách dùng |
|---|---|---|
| `$upstream_addr` | IP:port hoặc Unix socket của upstream được liên hệ | Xác định backend nào đã nhận lần thử |
| `$upstream_status` | HTTP status nhận từ upstream cho từng lần giao tiếp | Nhận biết backend trả 5xx hay lần thử thất bại |
| `$upstream_connect_time` | Thời gian thiết lập kết nối tới upstream; với TLS bao gồm handshake | Phát hiện connect chậm hoặc lỗi kết nối |
| `$upstream_header_time` | Thời gian nhận response header từ upstream | Đánh giá thời gian backend bắt đầu phản hồi |
| `$upstream_response_time` | Thời gian nhận response từ upstream | Đánh giá thời gian upstream xử lý và truyền response |
| `$upstream_bytes_sent` | Số byte Nginx gửi tới upstream | Phân tích request body/headers đã gửi |
| `$upstream_bytes_received` | Số byte Nginx nhận từ upstream | Phân tích lượng dữ liệu backend trả về |
| `$upstream_response_length` | Độ dài response nhận từ upstream | Đối chiếu kích thước response backend |
| `$upstream_queue_time` | Thời gian request chờ trong upstream queue nếu tính năng queue được dùng | Điều tra chờ cấp kết nối upstream |
| `$upstream_cache_status` | Trạng thái truy cập proxy cache | Phân biệt cache HIT/MISS/BYPASS với request tới backend |

Không phải mọi biến đều có trong mọi phiên bản Nginx. Kiểm tra tài liệu của phiên bản đang chạy trước khi đưa biến mới vào format log. Các biến như `$upstream_queue_time` chỉ hữu ích khi kiến trúc và phiên bản có hỗ trợ cơ chế queue tương ứng.

### 2.1. Phân biệt status của client và status upstream

`$status` là status cuối cùng Nginx trả về client. `$upstream_status` ghi status từ lần giao tiếp với upstream. Hai giá trị có thể khác nhau.

Ví dụ Nginx thử backend A, nhận 503, sau đó thử backend B và nhận 200:

```text
$status          = 200
$upstream_status = "503, 200"
$upstream_addr   = "10.0.0.11:8080, 10.0.0.12:8080"
```

Client nhận 200, nhưng log vẫn cho thấy backend đầu tiên đã lỗi. Nếu chỉ ghi `$status`, sự cố của backend A sẽ bị che khuất bởi lần retry thành công.

Một ví dụ khác là Nginx không thể chọn server hoặc không nhận được response hợp lệ từ upstream. `$status` có thể là 502; `$upstream_status` có thể ghi 502 khi không thể chọn server. Khi đọc status, luôn đối chiếu `$upstream_addr`, thời gian upstream và error log.

### 2.2. Đọc các biến thời gian

- `$upstream_connect_time`: thời gian thiết lập kết nối tới upstream. Nếu upstream dùng TLS, biến này bao gồm thời gian TLS handshake.
- `$upstream_header_time`: thời gian tới lúc Nginx nhận response header.
- `$upstream_response_time`: thời gian tới lúc Nginx nhận xong response từ upstream.
- `$request_time`: tổng thời gian xử lý request từ lúc Nginx nhận byte đầu tiên từ client đến lúc ghi access log sau khi gửi response xong cho client.

Các biến thời gian upstream có thể chứa nhiều giá trị nếu có nhiều lần thử. Không cộng hoặc lấy trung bình các giá trị một cách máy móc trước khi hiểu thứ tự lần thử và dấu phân cách. `$request_time` còn bao gồm thời gian trao đổi với client và các bước xử lý khác, nên không nhất thiết bằng tổng `$upstream_response_time`.

Ví dụ:

```text
request_time           = 0.084
upstream_connect_time  = "0.001, 0.002"
upstream_header_time   = "0.006, 0.011"
upstream_response_time = "0.006, 0.027"
```

Có thể thấy request đã có hai lần giao tiếp upstream. Lần thứ hai mất thời gian nhiều hơn; phần chênh lệch giữa `$request_time` và các biến upstream có thể đến từ xử lý tại Nginx, client chậm, buffering hoặc các bước khác. Đây là dữ liệu để điều tra, không phải phép đo chính xác độc lập cho từng thành phần.

### 2.3. Giá trị rỗng, dấu gạch ngang và không chọn được server

Khi một biến không có giá trị cho một lần xử lý, access log có thể hiển thị dấu `-`. Ví dụ request bị từ chối trước khi tới proxy location có thể không có upstream address hoặc upstream time.

Nếu không server nào có thể được chọn, `$upstream_addr` giữ tên upstream group và `$upstream_status` giữ status 502. Điều này khác với trường hợp một server cụ thể đã nhận request và trả HTTP 502.

Không kết luận rằng mọi giá trị 502 trong `$upstream_status` đều do ứng dụng backend trả về. Cần đối chiếu địa chỉ, error log và các biến thời gian để xác định nguồn phát sinh.

## 3. Dấu phân cách khi có nhiều lần thử

Một request có thể giao tiếp với nhiều upstream server. Nginx biểu diễn các lần thử trong các biến upstream bằng chuỗi có dấu phân cách.

### 3.1. Dấu phẩy: nhiều lần thử trong cùng upstream group

Ví dụ:

```text
$upstream_addr   = "10.0.0.11:8080, 10.0.0.12:8080"
$upstream_status = "503, 200"
```

Dấu phẩy phân tách các lần giao tiếp với server trong cùng upstream group. Giá trị ở cùng vị trí của các biến tương ứng với cùng một lần thử:

| Lần thử | `$upstream_addr` | `$upstream_status` |
|---|---|---|
| 1 | `10.0.0.11:8080` | `503` |
| 2 | `10.0.0.12:8080` | `200` |

Các biến thời gian và byte upstream cũng dùng cách phân tách tương ứng. Vì vậy, hãy giữ nguyên cả chuỗi khi xuất log; không chỉ lấy giá trị cuối nếu muốn điều tra retry.

### 3.2. Dấu hai chấm: chuyển sang upstream group khác

Nếu trong quá trình xử lý có internal redirect sang một location sử dụng upstream group khác, Nginx phân tách các nhóm bằng dấu hai chấm. Internal redirect có thể được kích hoạt bởi `error_page` hoặc response header `X-Accel-Redirect`.

Ví dụ minh họa:

```text
$upstream_addr =
"10.0.0.11:8080, 10.0.0.12:8080 : 10.0.1.21:9000"

$upstream_status =
"503, 200 : 200"
```

Hai địa chỉ đầu thuộc một upstream group; địa chỉ sau dấu `:` thuộc group khác. Dấu phẩy và dấu hai chấm có ý nghĩa khác nhau:

- Dấu phẩy: nhiều lần giao tiếp trong cùng một group.
- Dấu hai chấm: các nhóm upstream khác nhau trong một request có internal redirect.

Không tách chuỗi chỉ bằng dấu phẩy rồi giả định mọi giá trị đều thuộc cùng một group. Nếu cần phân tích tự động, parser log phải giữ cấu trúc nhóm và thứ tự lần thử.

### 3.3. Đối chiếu các biến theo vị trí

Ví dụ một log record:

```text
upstream_addr="10.0.0.11:8080, 10.0.0.12:8080"
upstream_status="502, 200"
upstream_connect_time="0.001, 0.002"
upstream_header_time="-, 0.014"
upstream_response_time="0.001, 0.026"
```

Có thể đọc theo cột:

| Lần thử | Server | Status | Connect | Header | Response |
|---|---|---:|---:|---:|---:|
| 1 | `10.0.0.11:8080` | 502 | 1 ms | Không có giá trị | 1 ms |
| 2 | `10.0.0.12:8080` | 200 | 2 ms | 14 ms | 26 ms |

Đây là ví dụ minh họa cách đọc chuỗi. Dấu `-` cho biết không có phép đo tương ứng cho lần thử đó; không tự suy diễn một giá trị thời gian bằng 0.

## 4. Ghi log upstream có cấu trúc

`log_format` được khai báo trong context `http`. `access_log` có thể đặt trong `http`, `server` hoặc `location`.

### 4.1. Format dạng key-value để đọc nhanh

Một format dễ đọc khi tail log:

```nginx
http {
    log_format upstream_diag
        '$time_iso8601 '
        'request_id=$request_id '
        'client=$remote_addr '
        'method=$request_method uri=$uri '
        'status=$status request_time=$request_time '
        'upstream_addr="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'upstream_connect_time="$upstream_connect_time" '
        'upstream_header_time="$upstream_header_time" '
        'upstream_response_time="$upstream_response_time"';

    access_log /var/log/nginx/upstream-access.log upstream_diag;
}
```

Format này cho phép nhìn nhanh request cuối cùng, các server đã thử và thời gian của từng lần. Dùng dấu ngoặc kép quanh biến upstream vì một biến có thể chứa nhiều giá trị cùng dấu phân cách.

### 4.2. Format JSON cho log collector

Nếu log được gửi tới hệ thống phân tích tập trung, JSON thường dễ parse hơn:

```nginx
http {
    log_format upstream_json escape=json
        '{'
          '"time":"$time_iso8601",'
          '"request_id":"$request_id",'
          '"client":"$remote_addr",'
          '"method":"$request_method",'
          '"uri":"$uri",'
          '"status":"$status",'
          '"request_time":"$request_time",'
          '"upstream_addr":"$upstream_addr",'
          '"upstream_status":"$upstream_status",'
          '"upstream_connect_time":"$upstream_connect_time",'
          '"upstream_header_time":"$upstream_header_time",'
          '"upstream_response_time":"$upstream_response_time",'
          '"upstream_bytes_sent":"$upstream_bytes_sent",'
          '"upstream_bytes_received":"$upstream_bytes_received"'
        '}';

    access_log /var/log/nginx/upstream.json upstream_json;
}
```

`escape=json` giúp escape ký tự cần thiết trong giá trị biến để record không phá vỡ cú pháp JSON. Các biến upstream có nhiều lần thử vẫn là chuỗi chứa dấu phẩy hoặc dấu hai chấm; JSON không tự biến chúng thành array. Nếu cần phân tích từng attempt, parser downstream phải tách chuỗi theo quy tắc Nginx và giữ đúng nhóm.

Không dùng `escape=none` cho dữ liệu có thể chứa dấu ngoặc kép, dấu gạch chéo ngược hoặc ký tự điều khiển. Một dòng log không còn là JSON hợp lệ có thể khiến collector bỏ record hoặc parse sai trường.

### 4.3. Ghi thêm cache status và byte

Có thể mở rộng format để biết request có thực sự tới backend hay được phục vụ từ cache:

```nginx
log_format upstream_full
    '$time_iso8601 status=$status '
    'cache=$upstream_cache_status '
    'addr="$upstream_addr" status_up="$upstream_status" '
    'connect="$upstream_connect_time" '
    'header="$upstream_header_time" '
    'response="$upstream_response_time" '
    'sent="$upstream_bytes_sent" received="$upstream_bytes_received" '
    'response_length="$upstream_response_length"';

access_log /var/log/nginx/upstream-full.log upstream_full;
```

Khi cache trả `HIT`, request có thể không cần giao tiếp với upstream trong lần xử lý đó. Vì vậy, `$upstream_cache_status` cần được đọc cùng các biến upstream; không giả định mỗi request đều có địa chỉ backend.

### 4.4. Request ID để liên kết log

Nếu Nginx tạo hoặc nhận một request ID đáng tin cậy, hãy ghi ID đó ở edge và chuyển nó tới backend:

```nginx
map $http_x_request_id $edge_request_id {
    ""      $request_id;
    default $http_x_request_id;
}

server {
    location / {
        proxy_set_header X-Request-ID $edge_request_id;
        proxy_pass http://app_backend;
    }
}
```

Ví dụ này dùng `map` để giữ request ID được gửi từ upstream tin cậy nếu có, nếu không thì dùng `$request_id` do Nginx tạo. Trong hệ thống public, không nên mặc nhiên tin một ID tùy ý do client gửi; có thể luôn tạo ID tại edge hoặc chỉ chấp nhận header sau khi proxy trước đã xác thực và ghi đè nó.

Ghi cùng ID trong access log Nginx và application log giúp tìm cùng một request ở nhiều tầng. Đảm bảo backend không tự thay đổi ID giữa các lần retry nếu mục tiêu là theo dõi một request logic.

## 5. Retry hoạt động như thế nào?

Nginx có thể chuyển request tới server tiếp theo trong upstream group khi lần giao tiếp hiện tại gặp một điều kiện được cho phép. Directive chính cho HTTP proxy là `proxy_next_upstream`.

Mặc định:

```nginx
proxy_next_upstream error timeout;
```

Các trường hợp thường gặp:

- `error`: lỗi khi thiết lập kết nối, gửi request tới server hoặc đọc response header.
- `timeout`: timeout khi kết nối, gửi request hoặc đọc response header.
- `invalid_header`: upstream trả response rỗng hoặc header không hợp lệ.
- `http_500`, `http_502`, `http_503`, `http_504`, `http_429`: chỉ retry các status này khi liệt kê rõ trong directive.
- `off`: tắt chuyển request sang upstream tiếp theo.

HTTP 403 và 404 không được xem là lần giao tiếp thất bại để đánh dấu server unhealthy. Không thêm status vào danh sách retry nếu lỗi đó phản ánh kết quả nghiệp vụ bình thường.

Ví dụ retry khi backend trả 502, 503 hoặc 504:

```nginx
location /api/ {
    proxy_pass http://api_backend;

    proxy_next_upstream error timeout
                        http_502 http_503 http_504;
    proxy_next_upstream_tries 2;
    proxy_next_upstream_timeout 5s;
}
```

`proxy_next_upstream_tries` giới hạn số lần thử chuyển request tới upstream khác; giá trị 0 tắt giới hạn này. `proxy_next_upstream_timeout` giới hạn khoảng thời gian cho phép retry; giá trị 0 tắt giới hạn thời gian. Nên đặt giới hạn hữu hạn để request không giữ tài nguyên quá lâu.

### 5.1. Retry chỉ xảy ra trước khi response được gửi tới client

Nginx chỉ có thể chuyển request sang server khác nếu chưa gửi dữ liệu response nào tới client. Nếu upstream đã bắt đầu gửi response body và Nginx đã chuyển một phần body tới client, một lỗi xảy ra giữa chừng không thể được sửa bằng cách retry toàn bộ request sang backend khác.

Vì vậy, log retry thường mô tả các lỗi ở giai đoạn connect, gửi request hoặc nhận response header. Khi response đã bắt đầu truyền tới client, hành vi khác với lỗi trước header.

### 5.2. Không tự động retry mọi request POST

Các method không idempotent như `POST`, `LOCK`, `PATCH` thường không được retry sau khi request đã được gửi tới upstream. Điều này tránh thực hiện một thao tác ghi nhiều lần khi Nginx không biết backend đã xử lý đến đâu.

Tham số `non_idempotent` cho phép retry các request đó:

```nginx
proxy_next_upstream error timeout http_502 http_503 non_idempotent;
```

Chỉ bật khi ứng dụng có cơ chế idempotency phù hợp, ví dụ idempotency key được lưu và kiểm tra ở backend. Nếu backend đã tạo đơn hàng hoặc trừ tiền nhưng kết nối bị ngắt trước khi Nginx nhận response, retry có thể thực hiện cùng tác vụ lần thứ hai.

Retry là cơ chế phục hồi kết nối, không phải bảo đảm exactly-once execution. Thiết kế nghiệp vụ phải xử lý khả năng request được gửi lại.

### 5.3. proxy_next_upstream và max_fails/fail_timeout

Hai nhóm cấu hình có vai trò liên quan nhưng khác nhau:

- `proxy_next_upstream` quyết định request hiện tại có được thử server tiếp theo khi gặp điều kiện nào.
- `max_fails` và `fail_timeout` trong khai báo `server` của upstream dùng để đánh dấu peer không khả dụng tạm thời sau số lần giao tiếp thất bại trong một khoảng thời gian.

Ví dụ:

```nginx
upstream api_backend {
    server 10.0.0.11:8080 max_fails=2 fail_timeout=10s;
    server 10.0.0.12:8080 max_fails=2 fail_timeout=10s;
}
```

`max_fails=2 fail_timeout=10s` không có nghĩa mỗi request được retry hai lần. Nó là cơ chế theo dõi lỗi của peer trong khoảng thời gian; số lần thử của request được điều khiển bởi `proxy_next_upstream_tries` và số server khả dụng trong group. Nếu upstream group chỉ có một server, `max_fails` và `fail_timeout` không có tác dụng đánh dấu server đó unavailable theo cách của group nhiều server.

## 6. Đọc log để phân biệt các tình huống

### 6.1. Backend đầu lỗi, retry thành công

Ví dụ:

```text
status=200
upstream_addr="10.0.0.11:8080, 10.0.0.12:8080"
upstream_status="503, 200"
upstream_response_time="0.003, 0.024"
```

Client nhận 200. Backend đầu trả 503, backend thứ hai trả 200. Hãy kiểm tra log và metric của `10.0.0.11:8080`; nếu tình trạng lặp lại, Nginx có thể đang che giấu lỗi peer bằng retry.

### 6.2. Connect timeout

Ví dụ:

```text
status=504
upstream_addr="10.0.0.11:8080, 10.0.0.12:8080"
upstream_status="504, 504"
upstream_connect_time="1.000, 1.000"
upstream_header_time="-, -"
upstream_response_time="1.000, 1.000"
```

Nhiều lần thử đều không hoàn tất kết nối hoặc timeout ở giai đoạn sớm. Đối chiếu `proxy_connect_timeout`, route mạng, firewall, listen socket và tình trạng backend. Dấu `-` ở header time cho biết không có response header được nhận cho lần thử đó.

### 6.3. Kết nối nhanh nhưng backend phản hồi chậm

Ví dụ:

```text
upstream_connect_time="0.001"
upstream_header_time="2.500"
upstream_response_time="2.540"
request_time=2.545
```

Kết nối được thiết lập nhanh, nhưng phải chờ lâu mới nhận response header. Điều tra hàng đợi ứng dụng, CPU, database và dependency của backend. Không nên tăng `proxy_read_timeout` ngay nếu nguyên nhân thực tế là backend xử lý chậm hoặc bị nghẽn.

### 6.4. Header nhanh nhưng response body chậm

Ví dụ:

```text
upstream_connect_time="0.001"
upstream_header_time="0.010"
upstream_response_time="8.000"
request_time=8.120
```

Backend trả header nhanh nhưng truyền response kéo dài. Kiểm tra kích thước response, tốc độ tạo body, buffering, tốc độ đọc của Nginx và tốc độ client. Với response streaming, thời gian nhận toàn bộ response có thể dài theo thiết kế.

### 6.5. Nginx không chọn được upstream

Nếu `$upstream_addr` chứa tên upstream group thay vì IP:port, và `$upstream_status` là 502, Nginx có thể không tìm được peer khả dụng. Kiểm tra upstream group, trạng thái peer, DNS/resolver, cấu hình `server ... down`, số peer và error log.

### 6.6. Status cuối khác status backend

Một số response có thể bị Nginx xử lý bằng `error_page`, internal redirect hoặc logic tại edge. Vì vậy, `$status` cuối cùng không nhất thiết giống status của lần giao tiếp upstream cuối. Đọc cả `$status`, `$upstream_status`, `$upstream_addr` và dấu hai chấm trong chuỗi để nhận biết chuyển group.

## 7. Error log bổ sung cho access log

Access log cho biết các giá trị đã được ghi ở cuối request; error log thường chứa nguyên nhân cụ thể hơn ở thời điểm sự cố.

Ví dụ cấu hình:

```nginx
http {
    error_log /var/log/nginx/error.log warn;

    log_format upstream_diag
        '$time_iso8601 request_id=$request_id '
        'status=$status request_time=$request_time '
        'upstream_addr="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'connect="$upstream_connect_time" '
        'header="$upstream_header_time" '
        'response="$upstream_response_time"';

    access_log /var/log/nginx/access.log upstream_diag;
}
```

Các thông báo error log thường gặp gồm:

- `connect() failed (111: Connection refused) while connecting to upstream`: địa chỉ đã được chọn nhưng cổng không nhận kết nối.
- `upstream timed out (110: Connection timed out) while connecting to upstream`: không thiết lập kết nối trong timeout.
- `upstream timed out ... while reading response header from upstream`: kết nối đã có nhưng response header không đến kịp.
- `upstream prematurely closed connection`: backend đóng kết nối trước khi Nginx nhận đủ response.
- `no live upstreams`: không có peer khả dụng để xử lý request.

Nội dung và mã lỗi hệ điều hành có thể khác theo nền tảng. Dùng `error_log` để biết giai đoạn thất bại, sau đó đối chiếu với attempt tương ứng trong access log.

Không bật debug log liên tục chỉ để xem retry. Debug có thể tạo lượng log lớn; chỉ bật tạm thời trong phạm vi cần thiết nếu binary hỗ trợ debug.

## 8. Bảo vệ chất lượng log và dữ liệu

Log upstream thường chứa địa chỉ nội bộ, tên peer và thông tin về topology. Đây là dữ liệu vận hành nhạy cảm.

- Chỉ cấp quyền đọc log cho nhóm cần điều tra sự cố.
- Giới hạn retention và rotation theo chính sách.
- Không ghi Authorization, cookie, access token hoặc request body vào access log.
- Không công khai access log cho client.
- Dùng `escape=json` nếu xuất log JSON.
- Giữ request ID để nối access log với application log.
- Cân nhắc masking địa chỉ hoặc chuyển log qua hệ thống tập trung nếu yêu cầu bảo mật cần thiết.

Khi log có nhiều lần retry, một dòng có thể dài hơn đáng kể. Ước lượng dung lượng dựa trên traffic thực tế, số attempt trung bình và kích thước format. Không loại bỏ `$upstream_addr` hoặc `$upstream_status` khỏi log chỉ để làm dòng ngắn nếu mục tiêu là chẩn đoán lỗi upstream.

## 9. Cấu hình tham khảo đầy đủ

Ví dụ dưới đây ghi các lần thử upstream theo JSON và retry các lỗi kết nối, timeout cùng HTTP 502/503/504:

```nginx
http {
    upstream app_backend {
        server 10.0.0.11:8080 max_fails=2 fail_timeout=10s;
        server 10.0.0.12:8080 max_fails=2 fail_timeout=10s;
    }

    log_format upstream_json escape=json
        '{'
          '"time":"$time_iso8601",'
          '"request_id":"$request_id",'
          '"client":"$remote_addr",'
          '"method":"$request_method",'
          '"uri":"$uri",'
          '"status":"$status",'
          '"request_time":"$request_time",'
          '"upstream_addr":"$upstream_addr",'
          '"upstream_status":"$upstream_status",'
          '"upstream_connect_time":"$upstream_connect_time",'
          '"upstream_header_time":"$upstream_header_time",'
          '"upstream_response_time":"$upstream_response_time",'
          '"upstream_bytes_sent":"$upstream_bytes_sent",'
          '"upstream_bytes_received":"$upstream_bytes_received"'
        '}';

    access_log /var/log/nginx/upstream.json upstream_json;
    error_log /var/log/nginx/error.log warn;

    server {
        listen 80;
        server_name app.example.test;

        location / {
            proxy_pass http://app_backend;

            proxy_next_upstream error timeout
                                http_502 http_503 http_504;
            proxy_next_upstream_tries 2;
            proxy_next_upstream_timeout 5s;

            proxy_connect_timeout 1s;
            proxy_send_timeout 10s;
            proxy_read_timeout 10s;

            proxy_set_header Host $host;
            proxy_set_header X-Request-ID $request_id;
        }
    }
}
```

Các timeout trong ví dụ chỉ để minh họa. Chọn chúng theo latency bình thường, thời gian xử lý tối đa của backend và yêu cầu client. Hai lần thử có thể khiến thời gian chờ tổng tăng; đừng đặt timeout dài hơn deadline mà ứng dụng phía client có thể chờ.

`proxy_next_upstream_tries 2` giới hạn số lần thử. Khi một request đã gửi một phần response tới client, Nginx không thể retry để thay thế response đó. Không thêm `non_idempotent` nếu backend chưa hỗ trợ idempotency.

## 10. Lab: quan sát một request được retry

Lab tạo hai backend Node.js: backend A luôn trả 503; backend B trả 200. Nginx có thể thử lại khi nhận 503 và ghi cả hai lần giao tiếp trong access log. Các lệnh dưới đây là hướng dẫn thực hành; chưa chạy trên môi trường thực tế khi biên soạn bài.

### 10.1. Chạy hai backend

Chạy Node.js backend trên loopback:

```bash
node -e '
const http = require("http");

http.createServer((req, res) => {
  console.log("backend A received", req.url);
  res.writeHead(503, { "Content-Type": "text/plain" });
  res.end("backend A unavailable\n");
}).listen(19001, "127.0.0.1", () => {
  console.log("backend A on 127.0.0.1:19001");
});

http.createServer((req, res) => {
  console.log("backend B received", req.url);
  res.writeHead(200, { "Content-Type": "text/plain" });
  res.end("backend B ok\n");
}).listen(19002, "127.0.0.1", () => {
  console.log("backend B on 127.0.0.1:19002");
});
'
```

Backend trả status và ghi ra terminal mỗi request đã nhận. Nhờ vậy có thể phân biệt request Nginx từ chối với request đã được chuyển tới ứng dụng.

### 10.2. Cấu hình Nginx

Trong context `http`, khai báo:

```nginx
http {
    upstream retry_lab {
        server 127.0.0.1:19001;
        server 127.0.0.1:19002;
    }

    log_format retry_lab
        '$time_iso8601 status=$status '
        'addr="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'connect="$upstream_connect_time" '
        'header="$upstream_header_time" '
        'response="$upstream_response_time" '
        'request_time=$request_time';

    access_log /var/log/nginx/retry-lab.log retry_lab;

    server {
        listen 127.0.0.1:18080;
        server_name retry-lab.test;

        location / {
            proxy_pass http://retry_lab;
            proxy_next_upstream http_503;
            proxy_next_upstream_tries 2;
            proxy_next_upstream_timeout 3s;
        }
    }
}
```

Nếu Nginx đã có khối `http`, hãy đặt các directive bên trong khối đó, không tạo một khối `http` lồng nhau. Đảm bảo user worker có quyền ghi file log.

### 10.3. Kiểm tra và gửi request

Kiểm tra cấu hình rồi reload:

```bash
sudo nginx -t
sudo nginx -s reload
```

Gửi một số request:

```bash
for n in 1 2 3 4 5; do
    curl -i http://127.0.0.1:18080/retry-$n
done
```

Round-robin có thể chọn backend B trực tiếp cho một request. Khi backend A được chọn, Nginx nhận 503 và thử server tiếp theo trong group theo policy đã cấu hình. Lặp lại request để quan sát cả trường hợp đi thẳng tới B và trường hợp A rồi retry B.

### 10.4. Đọc access log

```bash
tail -n 20 /var/log/nginx/retry-lab.log
```

Tìm record có dạng:

```text
status=200
addr="127.0.0.1:19001, 127.0.0.1:19002"
upstream_status="503, 200"
```

Điều đó cho biết Nginx đã nhận 503 từ backend A, chuyển sang backend B và nhận 200. Đối chiếu terminal Node.js để xác nhận cả hai backend đã nhận request.

Nếu không thấy hai địa chỉ trong một dòng, request đó có thể đã được phân phối thẳng tới backend B hoặc cấu hình retry chưa được nạp. Kiểm tra `nginx -T`, error log và thứ tự request.

### 10.5. Thử tắt retry

Tạm đổi:

```nginx
proxy_next_upstream off;
```

Kiểm tra và reload rồi gửi lại request. Khi request đi tới backend A, client sẽ nhận 503 và log chỉ ghi một lần giao tiếp upstream cho request đó. Khôi phục policy retry sau khi hoàn thành thử nghiệm.

### 10.6. Dọn lab

Dừng Node.js bằng `Ctrl+C`. Gỡ riêng upstream group, server block, log format và access log lab đã thêm; chạy `nginx -t` rồi reload cấu hình hợp lệ. Chỉ xóa log lab do bạn tạo sau khi không còn cấu hình tham chiếu. Không xóa log hoặc cấu hình production.

## 11. Bài tập tự kiểm tra

1. **Status cuối và status upstream:** `$status=200`, `$upstream_status="503, 200"` cho biết điều gì?  
   **Đáp án:** backend lần đầu trả 503, lần thử sau trả 200 và client cuối cùng nhận 200.

2. **Địa chỉ:** `$upstream_addr` ghi `"10.0.0.11:8080, 10.0.0.12:8080"` nghĩa là gì?  
   **Đáp án:** Nginx đã giao tiếp với hai địa chỉ trong cùng upstream group theo thứ tự đó.

3. **Dấu phân cách:** Dấu phẩy và dấu hai chấm trong biến upstream khác nhau thế nào?  
   **Đáp án:** dấu phẩy tách các lần thử trong cùng group; dấu hai chấm tách các group khác nhau sau internal redirect.

4. **Connect time:** `$upstream_connect_time` cao nhưng header time cũng cao có thể gợi ý điều gì?  
   **Đáp án:** cần kiểm tra thiết lập kết nối, TLS handshake và khả năng backend bắt đầu phản hồi; đối chiếu error log để xác định giai đoạn.

5. **Header nhanh, body chậm:** `$upstream_header_time` thấp nhưng `$upstream_response_time` cao cho thấy gì?  
   **Đáp án:** backend trả header sớm nhưng truyền toàn bộ response kéo dài.

6. **Retry:** Mặc định `proxy_next_upstream` xử lý những trường hợp nào?  
   **Đáp án:** `error` và `timeout`.

7. **Status 503:** Nginx có tự retry HTTP 503 theo mặc định không?  
   **Đáp án:** không. Cần thêm `http_503` vào `proxy_next_upstream`.

8. **POST:** Vì sao không nên bật `non_idempotent` tùy tiện?  
   **Đáp án:** request có thể đã được backend thực hiện trước khi kết nối lỗi; retry có thể lặp tác vụ ghi.

9. **Retry giữa response:** Nginx có thể retry nếu đã gửi một phần response body tới client không?  
   **Đáp án:** không. Khi dữ liệu response đã gửi tới client, Nginx không thể thay thế response bằng lần thử khác.

10. **Request time:** Vì sao `$request_time` không nhất thiết bằng `$upstream_response_time`?  
    **Đáp án:** request time bao gồm thời gian client, Nginx và các bước xử lý khác; upstream response time chỉ đo thời gian nhận response từ upstream.

11. **Không có peer:** `$upstream_addr` chứa tên group và `$upstream_status=502` gợi ý điều gì?  
    **Đáp án:** Nginx có thể không chọn được peer khả dụng; kiểm tra upstream group và error log.

12. **Cache:** Vì sao cần ghi `$upstream_cache_status` cùng các biến upstream?  
    **Đáp án:** để biết request có được cache phục vụ hay đã phải giao tiếp với backend.

## 12. Checklist và tài liệu tham khảo

Trước khi triển khai logging upstream, hãy kiểm tra:

- [ ] `log_format` được khai báo trong context `http`.
- [ ] Access log ghi cả `$status` và `$upstream_status`.
- [ ] Có `$upstream_addr` để xác định backend đã thử.
- [ ] Có `$upstream_connect_time`, `$upstream_header_time` và `$upstream_response_time`.
- [ ] Các chuỗi upstream được giữ nguyên dấu phẩy và dấu hai chấm.
- [ ] Có request ID để nối access log với application log.
- [ ] Log JSON dùng `escape=json` khi cần định dạng JSON.
- [ ] Không ghi token, cookie, Authorization hoặc request body nhạy cảm.
- [ ] Hiểu rõ retry mặc định và các status được thêm vào `proxy_next_upstream`.
- [ ] `proxy_next_upstream_tries` và `proxy_next_upstream_timeout` có giới hạn phù hợp.
- [ ] Không bật `non_idempotent` nếu backend chưa bảo vệ thao tác lặp.
- [ ] Đã hiểu retry không thể sửa lỗi sau khi response bắt đầu gửi tới client.
- [ ] Đã phân biệt retry của request với `max_fails`/`fail_timeout` của peer.
- [ ] Error log có mức chi tiết phù hợp để xác định giai đoạn thất bại.
- [ ] Đã kiểm tra quyền, rotation và retention của file log.
- [ ] `nginx -t` thành công trước reload.
- [ ] Đã thử tình huống backend lỗi, retry thành công và mọi backend đều lỗi.

Tài liệu tham khảo chính thức:

- [Nginx — ngx_http_upstream_module](https://nginx.org/en/docs/http/ngx_http_upstream_module.html): `$upstream_addr`, `$upstream_status`, các biến thời gian, byte và cache.
- [Nginx — ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): `proxy_next_upstream`, `proxy_next_upstream_tries`, `proxy_next_upstream_timeout` và timeout proxy.
- [Nginx — ngx_http_log_module](https://nginx.org/en/docs/http/ngx_http_log_module.html): `log_format`, `escape=json`, `access_log`, buffering và conditional logging.
- [Nginx — Request processing](https://nginx.org/en/docs/http/request_processing.html): quá trình chọn server và location.
- [NGINX — Capturing 5xx Errors with a Debug Server](https://blog.nginx.org/blog/capturing-5xx-errors-debug-server): cách quan sát lỗi 5xx và hành vi chuyển sang upstream tiếp theo.

**Ghi nhớ:** `$status` cho biết client nhận gì; `$upstream_status` và `$upstream_addr` cho biết Nginx đã giao tiếp với backend nào và kết quả từng lần. Dấu phẩy tách các lần thử trong cùng group, dấu hai chấm tách các group sau internal redirect. Kết hợp các biến thời gian, retry policy và error log để tìm đúng backend gây lỗi, đồng thời giới hạn retry để tránh kéo dài request hoặc lặp tác vụ nghiệp vụ.
