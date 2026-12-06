# Chọn mã phản hồi khi vượt giới hạn và ghi log sự kiện

Giới hạn lưu lượng giúp Nginx bảo vệ backend trước burst request, bot, client lỗi hoặc lưu lượng vượt năng lực phục vụ. Khi request vượt ngưỡng, Nginx có thể trì hoãn hoặc từ chối request. Mã HTTP trả về và log đi kèm quyết định cách client phản ứng, cách vận hành nhận biết sự cố và cách đội ngũ phân biệt rate limiting có chủ đích với lỗi backend.

Nginx thường trả `503 Service Unavailable` khi từ chối request do giới hạn. Với API áp dụng quota hoặc rate limit theo client, `429 Too Many Requests` thường diễn đạt chính xác hơn. Hai directive `limit_req_status` và `limit_conn_status` cho phép chọn mã trả về tương ứng với giới hạn request rate và giới hạn kết nối đồng thời. Các directive log level cùng biến trạng thái giúp ghi lại request bị trì hoãn, bị từ chối và request chỉ được quan sát trong chế độ dry run.

Bài thuộc chương **Giới hạn lưu lượng** của module `NETWORK_PROXY_NGINX`. Module thực hành cấu hình Nginx làm web server và reverse proxy với virtual host, `location`, `upstream`, cân bằng tải và TLS/HTTPS; nội dung mở rộng sang cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước các backend. Trọng tâm ở đây là **chọn status code phù hợp khi vượt giới hạn và ghi log đủ thông tin để giải thích sự kiện**.

Sau khi học, bạn có thể:

- Phân biệt 429, 503 và các mã lỗi ứng dụng khi request bị giới hạn.
- Cấu hình `limit_req_status` và `limit_conn_status`.
- Phân biệt request được xử lý, bị trì hoãn và bị từ chối.
- Điều chỉnh `limit_req_log_level` và `limit_conn_log_level`.
- Ghi `$limit_req_status` và `$limit_conn_status` vào access log.
- Tách log sự kiện giới hạn khỏi access log thông thường.
- Dùng dry run để quan sát trước khi bật enforcement.
- Xử lý `Retry-After`, log rotation, dữ liệu nhạy cảm và log volume.
- Kiểm thử status code và log với Nginx, curl và request burst.

## 1. Vì sao status code và log cần đi cùng nhau?

Rate limiting có hai mặt:

1. **Phản hồi cho client:** cho biết request có được xử lý hay cần thử lại sau.
2. **Tín hiệu cho vận hành:** cho biết giới hạn nào kích hoạt, request bị delay hay reject, và ảnh hưởng tới backend ra sao.

Nếu chỉ bật giới hạn mà không chọn status code, Nginx dùng mặc định. Nếu chỉ nhìn status code mà không có log sự kiện, người vận hành khó biết 503 đến từ upstream, ứng dụng hay limit module.

### 1.1. Request rate và concurrent connection là hai giới hạn khác nhau

Nginx có hai module thường được dùng:

- `ngx_http_limit_req_module`: giới hạn tốc độ request theo key và rate; sử dụng thuật toán leaky bucket.
- `ngx_http_limit_conn_module`: giới hạn số request connection đang được xử lý đồng thời theo key.

Ví dụ:

- Một client gửi 100 request trong một giây: request rate có thể vượt ngưỡng `limit_req`.
- Một client mở nhiều request đồng thời và giữ chúng lâu: có thể vượt `limit_conn`, ngay cả khi tốc độ gửi request không cao.

Mỗi loại giới hạn có directive status và log level riêng. Cấu hình cả hai cần quan sát cả hai biến trạng thái để không gộp nhầm nguyên nhân.

### 1.2. Trạng thái của một request qua limit_req

Một request vượt rate có thể được xử lý theo một trong các trạng thái:

- **PASSED:** request nằm trong rate cho phép.
- **DELAYED:** request vượt rate tức thời nhưng vẫn nằm trong burst; Nginx trì hoãn để làm phẳng lưu lượng.
- **REJECTED:** request vượt cả khả năng burst và bị từ chối.
- **DELAYED_DRY_RUN:** nếu enforcement đang ở dry run, request đáng lẽ bị trì hoãn nhưng vẫn được chuyển tiếp.
- **REJECTED_DRY_RUN:** nếu dry run, request đáng lẽ bị từ chối nhưng vẫn được chuyển tiếp.

Với `limit_conn`, kết quả thường là PASSED hoặc REJECTED; trong dry run có thêm REJECTED_DRY_RUN.

`limit_req_status` chỉ áp dụng cho request bị từ chối bởi limit_req. Request DELAYED cuối cùng vẫn có thể nhận status 200 từ ứng dụng. Vì vậy, không dùng HTTP status một mình để đếm mọi request bị tác động bởi rate limiter.

### 1.3. Vì sao cần log cả access log và error log?

Access log trả lời:

- Client gọi endpoint nào?
- Request kết thúc với HTTP status nào?
- Bao nhiêu byte được gửi?
- Thời gian xử lý là bao lâu?
- Limit module ghi nhận PASSED, DELAYED hay REJECTED?

Error log trả lời:

- Module nào đã trì hoãn hoặc từ chối request?
- Zone nào được kích hoạt?
- Excess hoặc số kết nối vượt giới hạn là bao nhiêu?
- Sự kiện được ghi ở mức log nào?

Hai log phục vụ mục tiêu khác nhau. Access log giúp thống kê theo request và tương quan với request ID; error log giải thích quyết định nội bộ của Nginx.

## 2. Chọn HTTP status code khi vượt giới hạn

Nginx mặc định dùng `503 Service Unavailable` cho request bị từ chối bởi `limit_req` hoặc `limit_conn`. Có thể đổi mã này để phù hợp với contract API và cách client xử lý.

### 2.1. 429 Too Many Requests

`429 Too Many Requests` được định nghĩa để báo client đã gửi quá nhiều request trong một khoảng thời gian. Đây thường là lựa chọn phù hợp khi:

- Giới hạn gắn với client, API key, user hoặc tenant.
- Backend vẫn hoạt động nhưng client đã vượt quota/rate được cấp.
- Client có thể giảm tốc độ, đợi rồi thử lại.
- Hệ thống muốn phân biệt throttling với outage hoặc quá tải toàn dịch vụ.

Ví dụ:

```http
HTTP/1.1 429 Too Many Requests
Content-Type: application/json

{"error":"rate_limited","message":"Too many requests"}
```

Nginx có thể cấu hình status code 429 trực tiếp:

```nginx
limit_req_status 429;
limit_conn_status 429;
```

Điều này chỉ chọn status code cho request bị limit module từ chối. Nó không tự tạo JSON body theo contract ứng dụng và không tự tính thời điểm client được thử lại.

### 2.2. 503 Service Unavailable

`503 Service Unavailable` diễn đạt server tạm thời không thể xử lý request, ví dụ:

- Dịch vụ đang quá tải ở cấp hệ thống.
- Backend hoặc một dependency tạm thời không sẵn sàng.
- Một giới hạn concurrency toàn dịch vụ được dùng như circuit protection.
- Hệ thống muốn client hiểu đây là tình trạng phục vụ tạm thời, không nhất thiết là quota cá nhân.

Nginx mặc định trả 503 khi request bị từ chối bởi limit_req hoặc limit_conn nếu chưa đổi directive status. Giữ mặc định có thể hợp lý với giới hạn bảo vệ năng lực tổng thể; chọn 429 khi contract muốn thể hiện rõ client vượt rate.

### 2.3. Bảng quyết định

| Tình huống | Status thường phù hợp | Lý do |
| --- | --- | --- |
| User/API key vượt quota | 429 | Client cụ thể cần giảm tốc độ |
| IP gửi quá nhiều request | 429 | Throttling theo client/network identity |
| Tenant vượt giới hạn request | 429 | Policy quota gắn với tenant |
| Nhiều request đồng thời vượt giới hạn cho mỗi client | 429 hoặc 503 | 429 cho client quota; 503 nếu dùng để bảo vệ năng lực dịch vụ |
| Toàn dịch vụ tạm thời quá tải | 503 | Service chưa thể tiếp nhận thêm tải |
| Backend không phản hồi hoặc unavailable | 502/503/504 tùy lỗi proxy | Đây là lỗi upstream, không nhất thiết là rate limiting |
| User không có quyền truy cập | 401/403 | Authentication/authorization, không phải throttling |

Không đổi mọi 503 thành 429 một cách máy móc. Hãy quyết định theo ý nghĩa của giới hạn, contract client và dashboard/alert đang dùng.

### 2.4. 429 không thay thế 401, 403 hoặc 503

- 401: client cần xác thực hoặc credential không hợp lệ.
- 403: client đã được nhận diện nhưng không được phép thực hiện hành động.
- 429: client đã gửi quá nhiều request trong khoảng thời gian được giới hạn.
- 503: dịch vụ tạm thời không thể phục vụ request.

Nếu một request vừa thiếu quyền vừa vượt rate limit, thứ tự xử lý trong gateway có thể quyết định response nhìn thấy. Hãy thiết kế thứ tự authentication, authorization và throttling theo threat model; không dùng 429 để che mọi lỗi bảo mật.

### 2.5. Retry-After

RFC cho phép response 429 có header `Retry-After` để gợi ý thời điểm client có thể thử lại. Ví dụ:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 10
```

Giá trị có thể biểu diễn số giây hoặc một HTTP-date. Tuy nhiên, `limit_req_status 429` không tự tính và thêm Retry-After. Leaky bucket có trạng thái theo key và request burst; một giá trị cố định không nhất thiết phản ánh chính xác thời gian chờ của từng client.

Chỉ gửi Retry-After khi server có cơ sở đưa ra thời gian hợp lý. Nếu không thể tính thời điểm retry, client nên dùng exponential backoff có jitter và tôn trọng status 429. Tránh cấu hình một số giây cố định rồi khiến client cùng retry tại một thời điểm, tạo burst mới.

### 2.6. Status code và body response

`limit_req_status`/`limit_conn_status` chọn mã phản hồi. Body mặc định có thể là trang lỗi chung của Nginx hoặc được xử lý qua `error_page`. Với API, nếu cần JSON error contract, hãy thiết kế `error_page` hoặc để ứng dụng/gateway trả body tương thích và kiểm thử không tạo vòng internal redirect.

Không nên chỉ thay status thành 429 mà quên Content-Type, body và hướng dẫn retry nếu frontend phụ thuộc vào chúng.
## 3. Cấu hình status code cho limit_req và limit_conn

Hai directive status độc lập nhau. Đặt chúng trong context phù hợp để áp dụng cho nhóm API hoặc route cụ thể.

### 3.1. limit_req_status

`limit_req_status` chọn HTTP status code cho request bị từ chối do vượt rate limit. Mặc định là 503.

```nginx
http {
    limit_req_zone $binary_remote_addr
        zone=per_ip:10m
        rate=5r/s;

    server {
        location /api/ {
            limit_req zone=per_ip burst=10;
            limit_req_status 429;

            proxy_pass http://api_backend;
        }
    }
}
```

Khi request vượt rate và burst, Nginx trả 429 thay vì status mặc định 503. Request được delay vẫn có thể tới backend và nhận response status bình thường.

### 3.2. limit_conn_status

`limit_conn_status` chọn status code cho request bị từ chối do vượt giới hạn kết nối đồng thời. Mặc định là 503.

```nginx
http {
    limit_conn_zone $binary_remote_addr
        zone=per_ip_conn:10m;

    server {
        location /download/ {
            limit_conn per_ip_conn 5;
            limit_conn_status 429;

            proxy_pass http://download_backend;
        }
    }
}
```

Ví dụ giới hạn mỗi client tối đa năm request connection đang được xử lý. Khi vượt giới hạn, request mới bị từ chối bằng 429.

Directive `limit_conn` không đơn giản đếm số TCP socket đang mở. Nginx chỉ tính một connection sau khi request header đã được đọc đầy đủ và request đang được xử lý; trong HTTP/2 và HTTP/3, mỗi concurrent request được tính riêng.

### 3.3. Có thể dùng status khác nhau cho hai loại limit

Ví dụ:

```nginx
http {
    limit_req_status 429;
    limit_conn_status 503;
}
```

Cách này có thể phù hợp khi rate limit là quota theo client còn concurrent connection limit được dùng để bảo vệ năng lực dịch vụ. Tuy nhiên, hãy giữ status nhất quán với API contract và tài liệu client.

Không cần ép cả hai directive dùng cùng mã nếu ý nghĩa của hai giới hạn khác nhau. Dashboard và alert nên nhận biết cả status code lẫn biến trạng thái để xác định nguyên nhân.

### 3.4. Scope của directive

`limit_req_status` và `limit_conn_status` có thể đặt trong context `http`, `server` hoặc `location` theo module tương ứng. Đặt ở cấp `http` khi toàn hệ thống dùng cùng policy; đặt ở `server` hoặc `location` khi API có contract riêng.

Các directive limit zone như `limit_req_zone` và `limit_conn_zone` được khai báo ở context `http`. Directive áp dụng zone như `limit_req` và `limit_conn` được đặt trong các context xử lý request.

### 3.5. Kết hợp nhiều location

Một server có thể có chính sách khác nhau:

```nginx
server {
    limit_req_status 429;

    location /api/ {
        limit_req zone=api_per_ip burst=20;
        proxy_pass http://api_backend;
    }

    location /login/ {
        limit_req zone=login_per_ip burst=5 nodelay;
        proxy_pass http://auth_backend;
    }

    location /internal/ {
        limit_req zone=internal_per_ip burst=50;
        limit_req_status 503;
        proxy_pass http://internal_backend;
    }
}
```

Trong ví dụ, API và login trả 429, còn internal route trả 503 khi bị từ chối bởi limit_req tại location đó. Mức rate và burst cần được định nghĩa bằng zone tương ứng ở context `http`.

Hãy kiểm tra inheritance và cấu hình hợp nhất bằng `nginx -T`; status ở cấp location có thể ghi đè status từ cấp cha.

### 3.6. Không nhầm status của limiter với status do upstream trả

Nếu upstream trả 429 vì quota riêng của ứng dụng, status đó không nhất thiết là request bị Nginx limit module từ chối. Tương tự, upstream có thể trả 503 vì bảo trì.

Dùng `$limit_req_status` và `$limit_conn_status` để phân biệt. `$status` cho biết status cuối cùng gửi tới client; biến limit status cho biết module limit đã xử lý request thế nào.

## 4. Điều chỉnh log level của limit module

Nginx ghi sự kiện limit vào error log. Có thể điều chỉnh log level để phù hợp lượng request và mức độ cần quan sát.

### 4.1. limit_req_log_level

`limit_req_log_level` chọn mức log cho request bị trì hoãn hoặc từ chối bởi `limit_req`. Mặc định là `error`.

Các giá trị có thể dùng:

- `info`
- `notice`
- `warn`
- `error`

Request bị trì hoãn được ghi ở mức thấp hơn một bậc so với giá trị cấu hình. Ví dụ cấu hình `error` thì request reject được ghi ở error, request delay được ghi ở warn.

```nginx
http {
    limit_req_log_level error;
}
```

Cấu hình `error` mặc định thường phù hợp khi chỉ cần sự kiện bị từ chối nổi bật. Nếu muốn nhìn thấy cả request delay trong error log, cần đặt error_log threshold đủ thấp để nhận mức warn tương ứng.

### 4.2. limit_conn_log_level

`limit_conn_log_level` chọn mức log khi Nginx từ chối request do vượt connection limit. Mặc định là `error`.

```nginx
http {
    limit_conn_log_level error;
}
```

Khác với limit_req, limit_conn không có trạng thái delay request theo burst; sự kiện chính là request được chấp nhận hoặc từ chối. Hãy chọn log level để cảnh báo vượt giới hạn được nhìn thấy mà không tạo quá nhiều noise.

### 4.3. error_log threshold ảnh hưởng sự kiện nào được lưu

Ví dụ:

```nginx
error_log /var/log/nginx/error.log warn;
limit_req_log_level error;
limit_conn_log_level error;
```

Với limit_req_log_level error, reject được ghi ở error và delay được ghi ở warn. `error_log ... warn` lưu cả hai mức warn và error.

Nếu đặt error_log ở `error`, sự kiện delayed ở warn sẽ không xuất hiện trong file đó. Đây là lý do nhiều người nghĩ Nginx không log request bị delay dù limit_req_log_level đã cấu hình.

Các mức log theo thứ tự từ ít nghiêm trọng tới nghiêm trọng hơn là debug, info, notice, warn, error, crit, alert và emerg. Log threshold chỉ lưu mức đã chọn cùng các mức nghiêm trọng hơn.

### 4.4. Đọc thông điệp error log

Khi limit_req từ chối request, error log thường có thông điệp dạng:

```text
limiting requests, excess: 3.200 by zone "per_ip",
client: 192.0.2.10, server: api.example.com,
request: "GET /api/items HTTP/1.1", host: "api.example.com"
```

Khi limit_conn từ chối:

```text
limiting connections by zone "per_ip_conn",
client: 192.0.2.10, server: api.example.com,
request: "GET /download/file HTTP/1.1", host: "api.example.com"
```

Nội dung thực tế có thể thay đổi theo phiên bản và ngữ cảnh. Các trường hữu ích gồm zone, client address, server, request và excess/connections nếu có.

### 4.5. Tránh nâng log level quá chi tiết trong production

Đặt `limit_req_log_level info` có thể làm tăng log volume khi nhiều request bị delay. Nếu traffic lớn, log có thể tăng nhanh, tăng I/O và chi phí lưu trữ.

Nên bắt đầu với `error` hoặc `warn` theo mục tiêu vận hành, sau đó dùng access log có cấu trúc để phân tích. Chỉ bật `info` trong thời gian điều tra có kiểm soát và có retention phù hợp.

## 5. Ghi trạng thái limit vào access log

Error log mô tả sự kiện của module. Access log gắn trạng thái đó với request, status code, latency và các trường tương quan.

### 5.1. Biến $limit_req_status

`$limit_req_status` giữ kết quả xử lý của module limit_req:

| Giá trị | Ý nghĩa |
| --- | --- |
| `PASSED` | Request được chấp nhận trong rate |
| `DELAYED` | Request được trì hoãn theo burst |
| `REJECTED` | Request bị từ chối |
| `DELAYED_DRY_RUN` | Đáng lẽ delay nhưng được chuyển tiếp do dry run |
| `REJECTED_DRY_RUN` | Đáng lẽ reject nhưng được chuyển tiếp do dry run |

Biến này hữu ích hơn việc đếm riêng status 429, vì request DELAYED có thể kết thúc với 200 hoặc status do upstream trả.

### 5.2. Biến $limit_conn_status

`$limit_conn_status` giữ kết quả của module limit_conn:

| Giá trị | Ý nghĩa |
| --- | --- |
| `PASSED` | Request được chấp nhận |
| `REJECTED` | Request bị từ chối |
| `REJECTED_DRY_RUN` | Đáng lẽ bị từ chối nhưng được chuyển tiếp trong dry run |

Nếu request không đi qua module tương ứng hoặc module không cung cấp kết quả, giá trị có thể rỗng. Không coi giá trị rỗng là một sự kiện reject.

### 5.3. Phiên bản Nginx

Các biến trạng thái `$limit_req_status` và `$limit_conn_status` có từ Nginx 1.17.6. `limit_req_dry_run` có từ 1.17.1; `limit_conn_dry_run` có từ 1.17.6. Hãy kiểm tra phiên bản binary trước khi đưa các directive/biến này vào cấu hình.

Nếu Nginx quá cũ, biến có thể bị báo unknown variable. Khi đó, vẫn có thể dùng `$status`, request URI, request time và error log để theo dõi, nhưng sẽ thiếu nhãn trạng thái module rõ ràng.
### 5.4. Log format có cấu trúc

Định nghĩa `log_format` trong context `http`:

```nginx
http {
    log_format rate_limit
        '$time_iso8601 '
        'request_id=$request_id '
        'client=$remote_addr '
        'method=$request_method uri="$uri" '
        'status=$status bytes=$body_bytes_sent '
        'req_limit=$limit_req_status '
        'conn_limit=$limit_conn_status '
        'request_time=$request_time '
        'upstream_status=$upstream_status '
        'upstream_time=$upstream_response_time';

    access_log /var/log/nginx/access.log rate_limit;
}
```

Các trường quan trọng:

| Trường | Ý nghĩa |
| --- | --- |
| `$time_iso8601` | Thời gian theo ISO 8601 |
| `$request_id` | ID để tương quan request giữa proxy và ứng dụng nếu được forward |
| `$remote_addr` | Địa chỉ client mà Nginx nhìn thấy |
| `$request_method` | HTTP method |
| `$uri` | URI hiện tại, không gồm query string |
| `$status` | Status cuối cùng gửi cho client |
| `$body_bytes_sent` | Số byte body đã gửi |
| `$limit_req_status` | Kết quả của request rate limiter |
| `$limit_conn_status` | Kết quả của connection limiter |
| `$request_time` | Thời gian xử lý request tại Nginx |
| `$upstream_status` | Status từ upstream nếu có |
| `$upstream_response_time` | Thời gian upstream phản hồi |

Dùng `$uri` thay cho `$request` khi query string có thể chứa token hoặc dữ liệu cá nhân. Nếu cần phân tích query, hãy lọc/ẩn các tham số nhạy cảm trước khi ghi log.

### 5.5. Tách log riêng cho sự kiện limit

Có thể dùng `map` và điều kiện `if=` của access_log để ghi thêm một file chỉ chứa request có trạng thái limit đáng chú ý.

```nginx
http {
    map $limit_req_status $req_limit_event {
        default 0;
        DELAYED 1;
        REJECTED 1;
        DELAYED_DRY_RUN 1;
        REJECTED_DRY_RUN 1;
    }

    map $limit_conn_status $conn_limit_event {
        default 0;
        REJECTED 1;
        REJECTED_DRY_RUN 1;
    }

    map "$req_limit_event:$conn_limit_event" $is_limit_event {
        default 0;
        ~1 1;
    }

    log_format rate_limit
        '$time_iso8601 request_id=$request_id '
        'client=$remote_addr uri="$uri" status=$status '
        'req_limit=$limit_req_status conn_limit=$limit_conn_status '
        'request_time=$request_time';

    server {
        access_log /var/log/nginx/access.log rate_limit;
        access_log /var/log/nginx/rate-limit-events.log rate_limit if=$is_limit_event;
    }
}
```

Nginx vẫn ghi tất cả request vào access.log; file thứ hai chỉ nhận request có biến trạng thái limit khớp. Nếu location tự khai báo `access_log`, hãy đặt lại cả hai dòng log tại location vì cấu hình access_log ở cấp con ảnh hưởng inheritance.

### 5.6. Vì sao không lọc log limit chỉ bằng status 429?

Một response 429 có thể do ứng dụng hoặc upstream trả về theo quota nghiệp vụ. Ngược lại, request DELAYED có thể hoàn thành với 200 nên sẽ không xuất hiện trong log lọc status 429.

Biến `$limit_req_status` và `$limit_conn_status` giúp phân biệt kết quả do module Nginx tạo ra. Có thể ghi status cùng biến trạng thái để dashboard tách:

- Request bị reject bởi Nginx.
- Request bị delay nhưng vẫn thành công.
- Request bị upstream trả 429.
- Request bị upstream trả 503.
- Request được chuyển tiếp trong dry run.

### 5.7. Log và reverse proxy phía trước Nginx

Nếu Nginx đứng sau load balancer/CDN, `$remote_addr` có thể là địa chỉ của proxy trung gian. Khi rate-limit key dùng `$binary_remote_addr`, mọi client có thể bị gộp chung vào một bucket nếu chưa cấu hình Real IP đúng.

Chỉ tin header client IP từ proxy/load balancer đã được xác định bằng `set_real_ip_from`; không tin `X-Forwarded-For` do Internet gửi trực tiếp. Cấu hình Real IP chính xác trước khi chọn key và diễn giải log. Nếu không, dashboard có thể báo một proxy IP bị limit trong khi thực tế nhiều người dùng phía sau cùng chia sẻ bucket.

### 5.8. Request ID và log correlation

Nếu Nginx tạo `$request_id`, có thể forward tới upstream:

```nginx
proxy_set_header X-Request-ID $request_id;
```

Ứng dụng ghi cùng request ID vào log để truy vết từ gateway tới backend. Không dùng request ID làm rate-limit key: mỗi request có ID khác nhau nên limiter không còn gom các request của cùng client.

Request ID giúp tương quan sự kiện, không phải bằng chứng xác thực và không nên được dùng như secret.

## 6. Dry run trước khi bật enforcement

Bật rate limit ngay trên production có thể từ chối traffic hợp lệ nếu rate/burst chưa được hiệu chỉnh. Dry run cho phép quan sát số request đáng lẽ bị delay/reject nhưng vẫn chuyển tiếp để đo tác động.

### 6.1. limit_req_dry_run

`limit_req_dry_run on` (từ Nginx 1.17.1) cho phép Nginx ghi nhận request vượt rate nhưng không thực sự giới hạn chúng. Trong chế độ này, request không bị delay hoặc reject; chúng vẫn được chuyển tiếp tới upstream.

```nginx
http {
    limit_req_zone $binary_remote_addr
        zone=api_per_ip:10m
        rate=10r/s;

    server {
        location /api/ {
            limit_req zone=api_per_ip burst=20;
            limit_req_dry_run on;
            limit_req_status 429;
            proxy_pass http://api_backend;
        }
    }
}
```

Trong dry run, request đáng lẽ bị từ chối không nhận 429 từ limit_req; request đáng lẽ bị delay cũng không phải chờ theo rate. Cả hai vẫn được chuyển tiếp và status cuối cùng phụ thuộc upstream. Access log có thể ghi `REJECTED_DRY_RUN` hoặc `DELAYED_DRY_RUN` để xác định.

### 6.2. limit_conn_dry_run

`limit_conn_dry_run on` (từ Nginx 1.17.6) cho phép quan sát request vượt connection limit mà không từ chối chúng. Đây là cách đánh giá concurrent request thực tế trước khi áp dụng giới hạn.

```nginx
location /download/ {
    limit_conn per_ip_conn 5;
    limit_conn_dry_run on;
    limit_conn_status 429;
    proxy_pass http://download_backend;
}
```

Kiểm tra phiên bản Nginx trước khi sử dụng directive dry run; nếu binary quá cũ, `nginx -t` có thể báo unknown directive.

### 6.3. Quy trình rollout

1. Thu thập traffic baseline trong thời gian đại diện cho giờ thấp điểm và cao điểm.
2. Định nghĩa key, rate, burst và connection ceiling theo client/tenant/route.
3. Bật dry run và ghi biến trạng thái vào access log.
4. Phân tích tỷ lệ DELAYED_DRY_RUN/REJECTED_DRY_RUN theo route, IP đã chuẩn hóa, tenant và thời gian.
5. Kiểm tra client hợp lệ nào có thể bị ảnh hưởng, đặc biệt batch job, mobile app retry và webhook.
6. Điều chỉnh rate/burst hoặc tách policy cho route có pattern khác.
7. Bật enforcement cho một nhóm nhỏ/canary.
8. Theo dõi 429/503, error log, upstream load, p95/p99 và client retry.
9. Mở rộng dần nếu kết quả ổn định; giữ khả năng rollback nhanh.

### 6.4. Dry run không làm giảm tải backend

Vì request vẫn được chuyển tiếp, dry run không bảo vệ backend khỏi burst. Nó chỉ giúp đo mức tác động dự kiến. Không dùng dry run như biện pháp giảm tải khi hệ thống đang bị tấn công hoặc quá tải thực sự.

### 6.5. Đọc kết quả dry run

Ví dụ log:

```text
status=200 req_limit=REJECTED_DRY_RUN conn_limit=PASSED
status=200 req_limit=DELAYED_DRY_RUN conn_limit=PASSED
status=429 req_limit=REJECTED conn_limit=PASSED
```

Hai dòng đầu cho biết limiter đã quan sát vi phạm nhưng không chặn. Dòng cuối là enforcement thật và request bị Nginx từ chối với status 429.

Không so sánh trực tiếp status 200 của dry run với status 429 của enforcement mà bỏ qua biến trạng thái; hai chế độ có hành vi khác nhau.
## 7. Vận hành log sự kiện giới hạn

Log có giá trị khi đủ thông tin để phân tích và được giữ an toàn, có giới hạn lưu trữ.

### 7.1. Phân biệt log request và log event

Access log thường ghi một dòng cho mỗi request. Khi có limit, dòng đó nên chứa status cuối cùng và trạng thái của từng limiter.

Error log ghi thông điệp nội bộ khi module trì hoãn hoặc từ chối request. Nó giúp giải thích zone nào được kích hoạt và client nào tạo ra lưu lượng vượt ngưỡng.

Không nên chỉ dùng error log làm nguồn thống kê chính. Error log level có thể thay đổi theo môi trường và một request DELAYED có thể không được ghi ở mức mà threshold hiện tại cho phép. Access log với biến trạng thái giúp thống kê nhất quán hơn.

### 7.2. Tạo dashboard và alert

Các chỉ số có thể tổng hợp từ access log:

- Tổng request theo route và status.
- Số request REJECTED, DELAYED và dry-run.
- Tỷ lệ request bị reject trên tổng request.
- Tỷ lệ request upstream nhận được so với request client gửi.
- p50/p95/p99 request time.
- Status upstream và thời gian upstream.
- Số request bị limit theo zone hoặc policy name nếu log format có trường tương ứng.

Alert nên xét tỷ lệ và xu hướng thay vì chỉ một số lượng tuyệt đối. Một API có lưu lượng lớn có thể có một lượng 429 bình thường; một endpoint ít dùng có vài lần reject bất thường cũng cần điều tra.

Không đưa IP hoặc user ID thành label metric có cardinality cao. Giữ chi tiết đó trong log có kiểm soát quyền truy cập; metric nên nhóm theo route, status, service và policy.

### 7.3. Tách log sự kiện và log ứng dụng

Có thể gửi file `rate-limit-events.log` tới hệ thống log tập trung riêng hoặc tạo dashboard riêng cho throttling. Cần ghi rõ timezone, service/environment, instance và request ID để so sánh giữa nhiều Nginx node.

Khi log từ nhiều node, nhớ mỗi node có thể có shared memory zone riêng. Nếu cùng client được phân phối qua nhiều node độc lập, số request được phép có thể cao hơn giới hạn cấu hình ở một node. Log cần ghi instance/node name để giải thích phân bố này.

### 7.4. Log rotation và retention

Access log và error log tăng theo traffic. Cần:

- Dùng logrotate hoặc cơ chế rotation của nền tảng.
- Gửi tín hiệu reopen log cho Nginx sau khi rotate; không xóa file đang được worker giữ mở rồi giả định Nginx tự chuyển sang file mới.
- Nén file log cũ và đặt retention theo yêu cầu vận hành/pháp lý.
- Theo dõi dung lượng filesystem và tốc độ tăng log.
- Đảm bảo quyền file và quyền đọc log phù hợp.
- Kiểm tra pipeline thu thập log không bỏ mất file sau rotation.

Ví dụ sau khi logrotate đổi tên file, có thể yêu cầu Nginx mở lại log:

```bash
nginx -s reopen
```

Dùng đúng config/pid file của instance đang chạy. Với container hoặc orchestrator, thường nên ghi log ra stdout/stderr để runtime thu thập và quản lý rotation.

### 7.5. Bảo vệ dữ liệu trong log

Không ghi token, cookie, Authorization header hoặc query string có chứa thông tin nhạy cảm. Log `$uri` thay cho `$request` có thể giảm nguy cơ lộ query string, nhưng URI path cũng có thể chứa email, ID cá nhân hoặc dữ liệu nhạy cảm nếu ứng dụng thiết kế như vậy.

Giới hạn quyền truy cập log, mã hóa nơi lưu trữ khi cần và đặt thời gian retention hợp lý. Log request ID giúp điều tra mà không cần ghi lại credential.

### 7.6. Tránh log storm

Khi bot hoặc client lỗi gửi hàng nghìn request/giây, error log ở mức quá chi tiết có thể tạo thêm tải I/O và làm hệ thống log bị nghẽn.

Một số biện pháp:

- Dùng access log có cấu trúc và tách event log bằng biến trạng thái.
- Chọn log level đủ để ghi sự kiện cần thiết.
- Theo dõi bytes/log events mỗi giây.
- Giữ rotation và disk alert.
- Dùng sampling có chủ đích cho request PASSED nếu traffic rất lớn; không bỏ log sự kiện REJECTED cần điều tra.
- Không bật debug log kéo dài trong production.

### 7.7. Quan sát sự kiện không đồng nghĩa với chặn

Nếu biến ghi `REJECTED_DRY_RUN`, limiter đã phát hiện request vượt ngưỡng nhưng chưa từ chối. Nếu ghi `REJECTED`, enforcement đã từ chối. Nếu ghi `DELAYED`, request bị trì hoãn và vẫn có thể tới backend.

Dashboard cần phân biệt các trạng thái này để tránh báo cáo sai rằng tất cả request bị đánh dấu limit đều bị chặn.

## 8. Cấu hình tổng hợp cho production

Ví dụ kết hợp status code, log level, access log và event log:

```nginx
http {
    limit_req_zone $binary_remote_addr
        zone=api_per_ip:10m
        rate=10r/s;

    limit_conn_zone $binary_remote_addr
        zone=api_conn_per_ip:10m;

    map $limit_req_status $req_limit_event {
        default 0;
        DELAYED 1;
        REJECTED 1;
        DELAYED_DRY_RUN 1;
        REJECTED_DRY_RUN 1;
    }

    map $limit_conn_status $conn_limit_event {
        default 0;
        REJECTED 1;
        REJECTED_DRY_RUN 1;
    }

    map "$req_limit_event:$conn_limit_event" $is_limit_event {
        default 0;
        ~1 1;
    }

    log_format rate_limit
        '$time_iso8601 request_id=$request_id '
        'client=$remote_addr method=$request_method uri="$uri" '
        'status=$status req_limit=$limit_req_status '
        'conn_limit=$limit_conn_status '
        'request_time=$request_time upstream_status=$upstream_status '
        'upstream_time=$upstream_response_time';

    error_log /var/log/nginx/error.log warn;

    server {
        listen 443 ssl;
        server_name api.example.com;

        access_log /var/log/nginx/access.log rate_limit;
        access_log /var/log/nginx/rate-limit-events.log rate_limit if=$is_limit_event;

        location /api/ {
            limit_req zone=api_per_ip burst=20;
            limit_conn api_conn_per_ip 30;

            limit_req_status 429;
            limit_conn_status 429;

            limit_req_log_level error;
            limit_conn_log_level error;

            proxy_set_header X-Request-ID $request_id;
            proxy_pass http://api_backend;
        }
    }
}
```

Hai đường dẫn TLS và upstream cần được thay bằng cấu hình thực tế của dịch vụ. Ví dụ tập trung vào phần limit/status/log; không phải file nginx.conf độc lập hoàn chỉnh.

### 8.1. Giải thích cấu hình

- Hai zone được khai báo ở context `http`, dùng `$binary_remote_addr` làm key.
- Request rate giới hạn ở 10 request/giây với burst 20; không có `nodelay` nên request vượt rate có thể bị delay.
- Concurrent request giới hạn ở 30 cho mỗi key.
- Cả hai loại request bị từ chối trả 429.
- Log level `error` cho request bị reject; với limit_req, request delay được ghi ở mức warn.
- Error log threshold `warn` giữ được cả log warn và error.
- Access log thường ghi mọi request; event log chỉ ghi trạng thái limit đã chọn.
- Request ID được forward tới upstream để ứng dụng có thể ghi cùng ID.

### 8.2. Điều chỉnh status và policy theo endpoint

Login, search, upload, download và API thông thường có pattern khác nhau. Có thể đặt rate/burst và connection ceiling riêng cho từng route; tránh áp cùng một giới hạn cho toàn bộ ứng dụng nếu request có thời gian xử lý rất khác nhau.

Với upload/download dài, concurrent limit có thể quan trọng hơn request rate. Với login, burst nhỏ và rate thấp có thể giảm brute force nhưng vẫn cần authentication policy, account lockout/risk detection và bảo vệ ở ứng dụng. Rate limiting tại Nginx là một lớp phòng vệ, không phải cơ chế chống lạm dụng duy nhất.
## 9. Lab: quan sát 429, delay và log event

Lab tạo một Nginx instance riêng trên loopback, một Python backend trả response chậm và ba endpoint để kiểm thử:

- `/burst`: rate limit có `nodelay`, request vượt burst nhận 429 ngay.
- `/delay`: rate limit có burst nhưng không `nodelay`, một số request được trì hoãn.
- `/hold/`: concurrent connection limit từ chối request khi hai request trước vẫn đang xử lý.

Lab chạy trên Linux VM/container có Nginx, Python 3, curl và xargs. Không chỉnh sửa instance production.

### 9.1. Tạo backend trả response chậm

Tạo file `slow_origin.py`:

```python
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        time.sleep(3)
        body = b"backend completed\n"

        self.send_response(200)
        self.send_header("Content-Type", "text/plain")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


server = ThreadingHTTPServer(("127.0.0.1", 18086), Handler)
print("Slow origin listening on 127.0.0.1:18086", flush=True)
server.serve_forever()
```

Chạy backend trong terminal thứ nhất:

```bash
python3 slow_origin.py
```

Backend ngủ ba giây để các request cùng tồn tại đủ lâu cho phép thử connection limit. Đây chỉ là backend mẫu, không phải code production.

### 9.2. Tạo cấu hình Nginx lab

Tạo thư mục:

```bash
mkdir -p rate-limit-lab/logs
```

Tạo file `rate-limit-lab/nginx.conf`:

```nginx
worker_processes 1;
pid logs/nginx.pid;
error_log logs/error.log warn;

events {
    worker_connections 256;
}

http {
    limit_req_zone $binary_remote_addr
        zone=burst_per_ip:10m
        rate=1r/s;

    limit_req_zone $binary_remote_addr
        zone=delay_per_ip:10m
        rate=1r/s;

    limit_conn_zone $binary_remote_addr
        zone=conn_per_ip:10m;

    map $limit_req_status $req_limit_event {
        default 0;
        DELAYED 1;
        REJECTED 1;
        DELAYED_DRY_RUN 1;
        REJECTED_DRY_RUN 1;
    }

    map $limit_conn_status $conn_limit_event {
        default 0;
        REJECTED 1;
        REJECTED_DRY_RUN 1;
    }

    map "$req_limit_event:$conn_limit_event" $is_limit_event {
        default 0;
        ~1 1;
    }

    log_format rate_limit
        '$time_iso8601 request_id=$request_id '
        'client=$remote_addr uri="$uri" status=$status '
        'req_limit=$limit_req_status conn_limit=$limit_conn_status '
        'request_time=$request_time upstream_status=$upstream_status';

    upstream slow_backend {
        server 127.0.0.1:18086;
    }

    server {
        listen 127.0.0.1:18085;
        server_name localhost;

        access_log logs/access.log rate_limit;
        access_log logs/rate-limit-events.log rate_limit if=$is_limit_event;

        limit_req_log_level error;
        limit_conn_log_level error;

        location = /burst {
            limit_req zone=burst_per_ip burst=2 nodelay;
            limit_req_status 429;

            add_header X-Limit-Req-Status $limit_req_status always;
            return 200 "burst route\n";
        }

        location = /delay {
            limit_req zone=delay_per_ip burst=3;
            limit_req_status 429;

            add_header X-Limit-Req-Status $limit_req_status always;
            return 200 "delay route\n";
        }

        location /hold/ {
            limit_conn conn_per_ip 2;
            limit_conn_status 429;

            add_header X-Limit-Conn-Status $limit_conn_status always;
            proxy_pass http://slow_backend;
        }
    }
}
```

Cả hai listener chỉ bind vào loopback: Nginx ở `127.0.0.1:18085`, backend ở `127.0.0.1:18086`. Ba zone độc lập để mỗi phép thử không ảnh hưởng bucket của phép thử khác.

### 9.3. Kiểm tra và khởi động Nginx lab

Từ thư mục cha chứa `rate-limit-lab`:

```bash
nginx -p "$PWD/rate-limit-lab/" -c nginx.conf -t
nginx -p "$PWD/rate-limit-lab/" -c nginx.conf
```

Nếu Nginx yêu cầu prefix tuyệt đối, dùng đường dẫn tuyệt đối tới thư mục lab. Chỉ tiếp tục khi `nginx -t` báo syntax is ok và test is successful.

### 9.4. Thử burst và status 429

Gửi tám request đồng thời:

```bash
seq 1 8 | xargs -P8 -I{} sh -c \
  'curl -sS -o /dev/null -w "%{http_code} %{time_total}\n" http://127.0.0.1:18085/burst'
```

Rate là 1 request/giây và burst là 2. Với `nodelay`, Nginx có thể chuyển tiếp request trong burst ngay lập tức; request vượt khả năng burst bị từ chối bằng 429.

Số request thành công chính xác có thể thay đổi theo thời điểm request đầu tiên và trạng thái bucket. Quan sát status và header `X-Limit-Req-Status` thay vì dựa vào thứ tự dòng output.

### 9.5. Thử request bị delay

Gửi năm request đồng thời:

```bash
seq 1 5 | xargs -P5 -I{} sh -c \
  'curl -sS -o /dev/null -w "%{http_code} %{time_total}\n" http://127.0.0.1:18085/delay'
```

Location này có burst 3 và không bật `nodelay`. Request vượt rate trong phạm vi burst được trì hoãn; request vượt burst bị từ chối. Những request DELAYED vẫn có thể trả 200 sau khi được xử lý.

So sánh thời gian phản hồi và header `X-Limit-Req-Status`. Dòng access log có DELAYED ngay cả khi HTTP status cuối cùng là 200.

### 9.6. Thử concurrent connection limit

Gửi năm request cùng lúc tới backend mất ba giây:

```bash
seq 1 5 | xargs -P5 -I{} sh -c \
  'curl -sS -o /dev/null -w "%{http_code} %{time_total}\n" http://127.0.0.1:18085/hold/file'
```

Giới hạn là hai request đang được xử lý đồng thời theo client key. Khi hai request đầu còn chờ backend, request vượt giới hạn có thể nhận 429 ngay.

Thử lại với `limit_conn_status 503;` để quan sát status thay đổi. Chỉ thay directive trong lab, kiểm tra `nginx -t` rồi reload.

### 9.7. Đọc access log và error log

Xem access log tổng:

```bash
cat rate-limit-lab/logs/access.log
```

Xem log sự kiện limit:

```bash
cat rate-limit-lab/logs/rate-limit-events.log
```

Xem thông điệp nội bộ:

```bash
grep -E 'limiting requests|limiting connections' rate-limit-lab/logs/error.log
```

Đối chiếu:

- `status=429` cùng `req_limit=REJECTED`: Nginx từ chối bởi request rate limiter.
- `status=200` cùng `req_limit=DELAYED`: request bị trì hoãn nhưng hoàn tất.
- `status=429` cùng `conn_limit=REJECTED`: Nginx từ chối bởi connection limiter.
- `upstream_status=-` ở request bị từ chối trước proxy: request không được chuyển tới backend.
- `request_time` cao ở DELAYED: thời gian có thể gồm cả khoảng Nginx chờ theo rate.

### 9.8. Thử dry run

Trong location `/burst`, thêm:

```nginx
limit_req_dry_run on;
```

Kiểm tra và reload. Gửi lại burst test. Các request đáng lẽ bị reject vẫn được chuyển tiếp; biến trạng thái có thể ghi `REJECTED_DRY_RUN`, còn status phụ thuộc response của location/upstream.

Xóa directive dry run khi muốn bật enforcement thật. Không để dry run rồi kết luận backend đã được bảo vệ.

### 9.9. Dừng lab

Dừng Nginx lab:

```bash
nginx -p "$PWD/rate-limit-lab/" -c nginx.conf -s quit
```

Dừng Python backend bằng Ctrl+C. Chỉ xóa thư mục lab sau khi xác nhận đúng đường dẫn và không còn log cần giữ.
## 10. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Request bị limit nhưng trả 503 | Chưa cấu hình `limit_req_status` hoặc `limit_conn_status` | Kiểm tra directive tại http/server/location và status thực tế |
| Đã cấu hình 429 nhưng vẫn thấy 503 | Request bị từ chối bởi limiter khác, upstream hoặc ứng dụng | Đối chiếu `$limit_req_status`, `$limit_conn_status`, `$upstream_status` |
| Không thấy log request bị delay | `error_log` threshold cao hơn mức log delay | Với `limit_req_log_level error`, delay được ghi ở warn; đặt error_log warn hoặc thấp hơn |
| Access log có 429 nhưng biến limit là rỗng | 429 do upstream/app trả hoặc request không đi qua limiter | Kiểm tra `$upstream_status` và cấu hình zone/location |
| Request bị delay nhưng status là 200 | Đây là hành vi bình thường của burst không nodelay | Xem `$limit_req_status=DELAYED` và request_time |
| Event log thiếu request DELAYED | Map chỉ lọc REJECTED hoặc status 429 | Thêm DELAYED và dry-run states vào map |
| Event log ghi nhiều request không liên quan | Map dùng status code hoặc regex quá rộng | Lọc theo biến trạng thái limit module |
| Biến limit status báo unknown variable | Nginx binary cũ hoặc module không có | Kiểm tra `nginx -V` và phiên bản; dùng status/error log tạm thời |
| Dry run vẫn trả 429 | Dry run chưa bật ở đúng location hoặc 429 do upstream/app | Kiểm tra cấu hình hợp nhất và `$limit_req_status` |
| Dry run không làm backend nhẹ hơn | Dry run chỉ quan sát, vẫn chuyển tiếp request | Chỉ dùng dry run để hiệu chỉnh; bật enforcement khi đã sẵn sàng |
| Nhiều user bị limit chung | Key đang là proxy/NAT IP hoặc Real IP chưa cấu hình | Kiểm tra `$remote_addr`, trusted proxy và rate-limit key |
| Một client vượt quota khi qua nhiều node | Mỗi node có shared memory zone riêng | Kiểm tra load balancing, sticky routing hoặc shared rate-limit service |
| Log volume tăng đột biến | Log level quá chi tiết hoặc traffic bị abuse | Kiểm tra rate, log events/s, rotation và error_log threshold |
| File log đầy hoặc không còn cập nhật | Rotation sai, disk đầy hoặc worker giữ file cũ | Kiểm tra filesystem, reopen log và collector |
| Client retry cùng lúc tạo burst mới | Retry-After cố định hoặc retry không có jitter | Dùng exponential backoff với jitter và hướng dẫn client |
| CORS/browser không đọc được 429 | Response 429 thiếu CORS headers | Kiểm tra CORS policy trên error response |
| 429 bị hiểu là lỗi backend | Dashboard chỉ nhìn status, không ghi limiter variables | Ghi limit status và upstream status cùng nhau |

### 10.1. Trình tự chẩn đoán

1. Xác định request đi qua `limit_req`, `limit_conn` hay cả hai.
2. Kiểm tra status code cuối cùng và directive status ở đúng location.
3. Đọc `$limit_req_status` và `$limit_conn_status`.
4. Đối chiếu `$upstream_status` để xác định upstream có nhận request hay không.
5. Kiểm tra error log threshold và limit module log level.
6. Xem event log map có ghi cả DELAYED, REJECTED và dry-run states không.
7. Kiểm tra client IP/key, Real IP và topology nhiều Nginx node.
8. Kiểm tra log rotation, retention, disk và hệ thống thu thập.
9. Đánh giá retry behavior của client và status contract.

## 11. Checklist triển khai production

1. **Semantics:** chọn 429 cho throttling theo client/quota; giữ 503 khi giới hạn đại diện cho tình trạng phục vụ tạm thời.
2. **Directive:** cấu hình riêng `limit_req_status` và `limit_conn_status` theo policy.
3. **Client contract:** thông báo rõ cách retry và không giả định status 429 tự có `Retry-After`.
4. **Response body:** bảo đảm body/Content-Type phù hợp nếu API yêu cầu JSON error format.
5. **Burst:** xác định request nào bị delay và request nào bị reject.
6. **Connection:** hiểu `limit_conn` đếm request đang được xử lý, không chỉ TCP socket.
7. **Log level:** chọn `limit_req_log_level`/`limit_conn_log_level` theo mức chi tiết cần thiết.
8. **Error threshold:** nhớ request DELAYED được ghi thấp hơn một bậc so với limit_req_log_level.
9. **Access log:** ghi status, request time, request ID và các biến limit status.
10. **Event log:** tách REJECTED/DELAYED/dry-run events nếu cần dashboard riêng.
11. **Version:** xác nhận `$limit_req_status`, `$limit_conn_status` và dry-run directives có trong binary.
12. **Dry run:** quan sát traffic thực trước khi bật enforcement; dry run không bảo vệ backend.
13. **Identity key:** chọn key đúng mục tiêu user/API key/IP/tenant; tránh gộp tất cả người dùng sau một proxy.
14. **Real IP:** chỉ tin forwarded IP từ proxy được cấu hình tin cậy.
15. **Topology:** xem xét zone cục bộ trên mỗi node và phân phối request qua nhiều instance.
16. **Privacy:** không ghi Authorization, cookie, token hoặc query string nhạy cảm.
17. **Retention:** cấu hình log rotation, compression, retention, permissions và disk alert.
18. **Observability:** theo dõi status, limiter states, upstream status, latency và tỷ lệ reject.
19. **Retry:** khuyến nghị client exponential backoff với jitter; chỉ gửi `Retry-After` khi thời gian hợp lý.
20. **Rollout:** `nginx -t`, staging, canary, theo dõi 429/503, error log và upstream load; chuẩn bị rollback.

## 12. Bài tập vận dụng có đáp án

**Câu 1.** Nginx mặc định trả status nào khi limit_req từ chối request?

**Đáp án:** 503 Service Unavailable, nếu chưa cấu hình `limit_req_status`.

**Câu 2.** Khi nào 429 thường phù hợp hơn 503?

**Đáp án:** Khi client cụ thể vượt rate hoặc quota và có thể giảm tốc độ rồi thử lại.

**Câu 3.** Directive nào chọn status cho request bị từ chối bởi limit_req?

**Đáp án:** `limit_req_status`.

**Câu 4.** Directive nào chọn status cho request bị từ chối bởi limit_conn?

**Đáp án:** `limit_conn_status`.

**Câu 5.** Request DELAYED có nhất thiết trả 429 không?

**Đáp án:** Không. Nginx trì hoãn request trong burst; request có thể tới upstream và nhận status thành công như 200.

**Câu 6.** `limit_req_log_level error` ghi request DELAYED ở mức nào?

**Đáp án:** Warn, thấp hơn một bậc so với error.

**Câu 7.** Vì sao `error_log ... error` có thể không thấy sự kiện DELAYED?

**Đáp án:** Vì sự kiện delay được ghi ở warn, trong khi threshold error chỉ lưu error và mức nghiêm trọng hơn.

**Câu 8.** Biến nào cho biết trạng thái của request rate limiter?

**Đáp án:** `$limit_req_status`.

**Câu 9.** Biến nào cho biết trạng thái của connection limiter?

**Đáp án:** `$limit_conn_status`.

**Câu 10.** Vì sao chỉ lọc access log theo status 429 là chưa đủ?

**Đáp án:** Upstream cũng có thể trả 429, trong khi request DELAYED có thể kết thúc bằng 200. Cần log biến trạng thái limiter.

**Câu 11.** `Retry-After` có tự được thêm khi cấu hình `limit_req_status 429` không?

**Đáp án:** Không. Nginx không tự tính thời gian retry cho từng key; chỉ thêm header khi có giá trị hợp lý.

**Câu 12.** Dry run có từ chối request vượt giới hạn không?

**Đáp án:** Không. Dry run ghi nhận trạng thái đáng lẽ delay/reject nhưng vẫn chuyển tiếp request.

**Câu 13.** Vì sao cần ghi cả `$upstream_status` và `$limit_req_status`?

**Đáp án:** Để phân biệt request bị Nginx limiter từ chối trước upstream với response 429/503 do ứng dụng hoặc backend trả.

**Câu 14.** Nếu Nginx sau load balancer và `$remote_addr` luôn là IP load balancer thì có thể xảy ra điều gì?

**Đáp án:** Nhiều client có thể dùng chung rate-limit key. Cần cấu hình Real IP chỉ tin proxy/load balancer được xác định rõ.

**Câu 15.** Vì sao mỗi Nginx node có thể cho phép tổng request cao hơn rate đã cấu hình?

**Đáp án:** Shared memory zone là cục bộ theo instance; request phân phối qua nhiều node độc lập có thể dùng nhiều bucket riêng.

**Câu 16.** Log event riêng nên chứa những trường nào?

**Đáp án:** Thời gian, request ID, client key đã chuẩn hóa, URI, status, `$limit_req_status`, `$limit_conn_status`, request time và upstream status phù hợp với yêu cầu bảo mật.

## 13. Ghi nhớ khi vận hành

```text
                    Incoming request
                           |
                           v
                 Nginx limit modules
                           |
               +-----------+-----------+
               |                       |
           Within limit            Over limit
               |                       |
               v                 +-----+------+
             PASSED               |            |
               |                Burst        Beyond burst/
               |                remains      connection cap
               |                  |            |
               |                  v            v
               |               DELAYED      REJECTED
               |                  |            |
               |                  v            v
               |             Forward later   429 or 503
               |                  |            |
               +------------------+------------+
                                  |
                                  v
                       Access log + error log
                                  |
                                  v
                    Metrics, alert and investigation
```

Ba điều cần giữ rõ:

- **Status code nói về phản hồi:** 429 thường biểu thị client vượt rate; 503 biểu thị dịch vụ tạm thời không thể phục vụ.
- **Biến trạng thái nói về nguyên nhân:** `$limit_req_status` và `$limit_conn_status` phân biệt PASSED, DELAYED, REJECTED và dry-run outcomes.
- **Log phải có ngữ cảnh:** kết hợp access log, error log, request ID, upstream status và retention/privacy để điều tra được sự kiện.

**Kết luận:** Cấu hình status code phù hợp giúp client hiểu đúng vì sao request bị giới hạn; log có cấu trúc giúp vận hành phân biệt request bị delay, bị reject hoặc chỉ được quan sát trong dry run. `limit_req_status` và `limit_conn_status` điều khiển mã phản hồi, log level điều khiển độ chi tiết của error log, còn các biến limit status cho phép phân tích chính xác hơn status HTTP đơn lẻ. Hãy đo bằng dry run, bật enforcement theo từng bước và giữ client retry, log rotation cùng chính sách dữ liệu nhạy cảm trong kế hoạch vận hành.

## Tài liệu tham khảo

- [Nginx — ngx_http_limit_req_module](https://nginx.org/en/docs/http/ngx_http_limit_req_module.html)
- [Nginx — ngx_http_limit_conn_module](https://nginx.org/en/docs/http/ngx_http_limit_conn_module.html)
- [Nginx — ngx_http_log_module](https://nginx.org/en/docs/http/ngx_http_log_module.html)
- [Nginx — Core functionality: error_log](https://nginx.org/en/docs/ngx_core_module.html#error_log)
- [RFC 6585 — Additional HTTP Status Codes: 429 Too Many Requests](https://www.rfc-editor.org/rfc/rfc6585.html#section-4)
- [RFC 9110 — HTTP Semantics: 503 Service Unavailable](https://www.rfc-editor.org/rfc/rfc9110.html#name-503-service-unavailable)
