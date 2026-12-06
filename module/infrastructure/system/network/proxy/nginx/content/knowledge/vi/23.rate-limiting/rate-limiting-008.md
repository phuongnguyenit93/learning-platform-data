# Dùng chế độ dry run để đánh giá ảnh hưởng trước khi chặn

## 1. Vì sao nên chạy dry run trước khi áp dụng giới hạn?

Giới hạn lưu lượng giúp bảo vệ Nginx và backend trước burst, bot, client lỗi hoặc một nguồn traffic tiêu thụ quá nhiều tài nguyên. Nhưng một ngưỡng được chọn chỉ dựa trên phỏng đoán có thể chặn nhầm người dùng hợp lệ, đặc biệt khi nhiều người dùng cùng đi qua NAT, CDN hoặc proxy doanh nghiệp.

Nginx cung cấp chế độ **dry run** cho hai cơ chế giới hạn phổ biến:

- `limit_req_dry_run`: đánh giá request rate theo zone của `limit_req`.
- `limit_conn_dry_run`: đánh giá số connection đồng thời theo zone của `limit_conn`.

Trong dry run, Nginx vẫn tính toán và ghi nhận request/connection vượt ngưỡng trong shared memory zone, nhưng không thực sự trì hoãn hoặc từ chối chúng. Nhờ vậy, người vận hành có thể quan sát những request sẽ bị ảnh hưởng nếu bật enforcement.

Dry run là một giai đoạn đo policy. Nó giúp trả lời:
- Bao nhiêu request sẽ vượt rate threshold?
- Bao nhiêu client sẽ vượt connection threshold?
- Những route, tenant, IP hoặc nhóm người dùng nào bị ảnh hưởng?
- Burst hợp lệ trong giờ cao điểm có bị đánh dấu quá mức không?
- Ngưỡng đề xuất có quá thấp hoặc key phân loại có gom nhầm người dùng không?

Dry run không chứng minh ngưỡng sẽ phù hợp mãi mãi. Traffic trong tương lai, client retry khi bị chặn và cách tải phân phối giữa nhiều Nginx instance có thể khác giai đoạn quan sát. Vì vậy cần đo trên workload đại diện, phân tích false positive, điều chỉnh policy rồi mới chuyển sang enforcement có kiểm soát.

Bài học thuộc chương **Giới hạn lưu lượng** của mô-đun **NETWORK_PROXY_NGINX**. Module thực hành Nginx làm web server và reverse proxy với virtual host, location, upstream, cân bằng tải và TLS/HTTPS; nội dung mở rộng sang cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước backend.

**Mục tiêu học tập:**

- Phân biệt request rate limit và concurrent connection limit.
- Hiểu chính xác dry run ghi nhận điều gì và không làm điều gì.
- Cấu hình `limit_req_dry_run` và `limit_conn_dry_run`.
- Đọc `$limit_req_status` và `$limit_conn_status` trong access log.
- Xây dựng baseline và phân tích request/connection sẽ bị ảnh hưởng.
- Phát hiện false positive do NAT, proxy, key sai hoặc traffic burst.
- Chuyển từ dry run sang enforcement theo từng giai đoạn và có rollback.
- Nhận biết giới hạn của quan sát trên nhiều Nginx instance và các giao thức dài hạn.

## 2. Hai loại giới hạn cần đánh giá riêng

### 2.1. Request rate limit với limit_req

`limit_req` giới hạn tốc độ xử lý request theo key. Module dùng thuật toán leaky bucket để kiểm soát tốc độ trung bình và burst.

Ví dụ:

~~~nginx
http {
    limit_req_zone $binary_remote_addr zone=per_client_rate:10m rate=5r/s;

    server {
        location /api/ {
            limit_req zone=per_client_rate burst=20 nodelay;
            proxy_pass http://api_backend;
        }
    }
}
~~~

Trong ví dụ:
- Key là địa chỉ client dạng nhị phân.
- Tốc độ cơ sở là 5 request mỗi giây cho mỗi key.
- `burst=20` cho phép một lượng request vượt tốc độ cơ sở được xếp vào phần burst.
- `nodelay` cho phép request trong burst được xử lý ngay thay vì chờ theo tốc độ rò của bucket; request vượt khả năng burst vẫn bị từ chối khi enforcement bật.

Nếu bỏ `nodelay`, request vượt tốc độ có thể bị trì hoãn. Khi dùng dry run, các request vốn sẽ bị trì hoãn hoặc từ chối vẫn được xử lý ngay, không tạo độ trễ do limit_req.

### 2.2. Concurrent connection limit với limit_conn

`limit_conn` giới hạn số connection đồng thời theo key:

~~~nginx
http {
    limit_conn_zone $binary_remote_addr zone=per_client_conn:10m;

    server {
        location /downloads/ {
            limit_conn per_client_conn 5;
            proxy_pass http://download_backend;
        }
    }
}
~~~

Ví dụ đặt tối đa 5 connection được tính cho mỗi địa chỉ client trong zone. Nginx không đếm mọi socket TCP mở: với HTTP, connection chỉ được tính khi request đang được xử lý và toàn bộ request header đã được đọc. Với HTTP/2 và HTTP/3, mỗi request đồng thời được tính như một connection riêng cho mục đích limit_conn.

Khi enforcement bật, request vượt giới hạn bị từ chối theo status được cấu hình. Trong dry run, Nginx vẫn ghi nhận phần vượt ngưỡng nhưng không chặn request.

### 2.3. Không dùng một metric thay cho metric kia

| Cơ chế | Câu hỏi được trả lời | Ví dụ vấn đề |
|---|---|---|
| `limit_req` | Một key gửi request nhanh tới mức nào? | Bot gọi API liên tục trong một khoảng ngắn |
| `limit_conn` | Một key giữ bao nhiêu request/connection đang hoạt động cùng lúc? | Client mở nhiều download hoặc request chậm cùng lúc |

Một client có thể gửi RPS cao với request rất ngắn nhưng không giữ nhiều connection. Một client khác có thể gửi ít request nhưng giữ nhiều stream/download dài. Vì thế cần đánh giá riêng hai policy.

## 3. Dry run hoạt động như thế nào?

### 3.1. Cơ chế của limit_req_dry_run

Cấu hình:

~~~nginx
limit_req_dry_run on;
~~~

Khi bật:
- Nginx vẫn kiểm tra key và trạng thái trong shared memory zone.
- Nginx vẫn tính toán request vượt tốc độ hoặc burst.
- Trạng thái vượt ngưỡng được ghi nhận như dry-run event.
- Request không bị trì hoãn hay từ chối bởi limit_req.
- Backend vẫn nhận request như bình thường nếu các lớp xử lý khác cho phép.

Chỉ thị có ngữ cảnh `http`, `server` và `location`. Mặc định là `off`. Tính năng xuất hiện từ Nginx 1.17.1.

### 3.2. Cơ chế của limit_conn_dry_run

Cấu hình:

~~~nginx
limit_conn_dry_run on;
~~~

Khi bật:
- Nginx vẫn theo dõi số connection theo key trong shared memory zone.
- Các connection vượt giới hạn vẫn được tính vào phần vượt ngưỡng.
- Nginx không từ chối connection/request chỉ vì limit_conn.
- Backend và các lớp xử lý tiếp theo vẫn nhận traffic.

Chỉ thị có ngữ cảnh `http`, `server` và `location` trong HTTP module, mặc định `off`, xuất hiện từ Nginx 1.17.6.

### 3.3. Dry run không phải là tắt module

Nếu xóa `limit_req` hoặc `limit_conn` khỏi cấu hình, Nginx không còn áp dụng thuật toán và không ghi nhận các lần vượt ngưỡng. Dry run giữ policy và zone hoạt động để đo kết quả giả định trong khi không thực thi hành động chặn.

Vì vẫn ghi trạng thái trong shared memory:
- Zone vẫn cần dung lượng phù hợp với số lượng key.
- Traffic vẫn tạo tải CPU và hoạt động theo dõi.
- Log và metrics vẫn cần dung lượng, retention và pipeline xử lý.
- Một zone quá nhỏ hoặc quá nhiều key vẫn có thể tạo vấn đề vận hành.

Do đó dry run giảm rủi ro chặn nhầm, nhưng không làm mất chi phí quan sát và lưu trạng thái.

### 3.4. Dry run không mô phỏng phản ứng của client sau khi bị chặn

Khi enforcement bật, client có thể nhận 429/503, giảm tốc độ, retry hoặc ngắt kết nối. Trong dry run, client vẫn nhận response bình thường từ ứng dụng và tiếp tục gửi traffic.

Vì vậy số request bị đánh dấu dry run là ước lượng dựa trên traffic hiện tại. Sau khi bật enforcement, hành vi client thay đổi có thể khiến phân bố request và số lần vượt ngưỡng khác đi.

## 4. Phiên bản Nginx và trạng thái quan sát

### 4.1. Mốc phiên bản

| Tính năng | Phiên bản xuất hiện |
|---|---:|
| `limit_req_dry_run` | 1.17.1 |
| `limit_conn_dry_run` trong HTTP | 1.17.6 |
| `limit_conn_dry_run` trong Stream | 1.17.6 |
| `$limit_req_status` | 1.17.6 |
| `$limit_conn_status` trong HTTP/Stream | 1.17.6 |

Kiểm tra binary đang chạy:

~~~bash
nginx -v
nginx -V 2>&1
~~~

Không chỉ kiểm tra phiên bản package trên máy. Cần xác nhận đúng binary/process mà service đang chạy và module cần thiết đã được build/nạp.

### 4.2. Giá trị của limit_req_status

Biến `$limit_req_status` phản ánh kết quả đánh giá rate limit:

| Giá trị | Ý nghĩa |
|---|---|
| `PASSED` | Request không vượt ngưỡng |
| `DELAYED` | Request bị trì hoãn khi enforcement bật |
| `REJECTED` | Request bị từ chối khi enforcement bật |
| `DELAYED_DRY_RUN` | Request sẽ bị trì hoãn nếu enforcement bật |
| `REJECTED_DRY_RUN` | Request sẽ bị từ chối nếu enforcement bật |

Trong dry run, hai giá trị có hậu tố `_DRY_RUN` là dấu hiệu quan trọng để thống kê policy impact. Response vẫn được xử lý bình thường bởi limit_req; status HTTP trả cho client có thể là 200/2xx hoặc status ứng dụng khác.

### 4.3. Giá trị của limit_conn_status

Biến `$limit_conn_status` phản ánh kết quả connection limit:

| Giá trị | Ý nghĩa |
|---|---|
| `PASSED` | Không vượt giới hạn |
| `REJECTED` | Connection/request bị từ chối khi enforcement bật |
| `REJECTED_DRY_RUN` | Sẽ bị từ chối nếu enforcement bật |

Trong dry run, `REJECTED_DRY_RUN` không có nghĩa Nginx đã đóng hoặc từ chối connection. Đây là trạng thái mô tả điều gì sẽ xảy ra nếu tắt dry run.

### 4.4. Phân biệt limit status với HTTP status

Không suy luận việc bị limit chỉ từ `$status`:
- Một request có `$limit_req_status=REJECTED_DRY_RUN` vẫn có thể có HTTP status 200.
- Một request có HTTP 429 có thể do ứng dụng, WAF hoặc lớp gateway khác trả về.
- Một request có HTTP 503 có thể do upstream unavailable, maintenance hoặc một policy khác.
- `$limit_conn_status=REJECTED_DRY_RUN` cho biết ngưỡng connection bị vượt trong phép đo, không phải response đã bị chặn.

Luôn ghi đồng thời limit status, HTTP status, request path/route, key đã chuẩn hóa và thời gian.

## 5. Chuẩn bị policy trước khi bật dry run

### 5.1. Xác định mục tiêu bảo vệ

Trước khi chọn ngưỡng, xác định điều cần bảo vệ:
- API authentication/login khỏi burst thử mật khẩu.
- Search endpoint tốn CPU hoặc database.
- Download endpoint giữ connection lâu và chiếm băng thông.
- Backend có connection pool giới hạn.
- Toàn bộ virtual host có năng lực xử lý request/connection hữu hạn.
- Một tenant hoặc API key không được chiếm phần lớn tài nguyên.

Mỗi mục tiêu có thể cần key, zone và threshold khác nhau. Không dùng cùng một rate cho endpoint login, search, health check và download nếu đặc tính tải khác nhau.

### 5.2. Chọn key đại diện cho identity cần giới hạn

Các key thường gặp:
- `$binary_remote_addr`: theo IP client; gọn và phù hợp cho giới hạn network-level.
- `$server_name`: theo virtual host, phù hợp để giới hạn tổng traffic của server.
- Biến tenant/account/API key đã xác thực: theo danh tính nghiệp vụ, nếu được tạo và xác minh an toàn.
- Kết hợp nhiều biến: khi policy cần phân biệt route/tenant và có cardinality phù hợp.

Nếu Nginx đứng sau CDN/load balancer, cần khôi phục IP client từ trusted proxy trước khi dùng địa chỉ làm key. Nếu không, toàn bộ người dùng có thể dùng chung key proxy. Raw `X-Forwarded-For` do client gửi không phải key tin cậy.

Với key rỗng, request không được tính vào zone. Nếu dùng `map` để tạo key theo tenant, hãy quyết định rõ request thiếu/không hợp lệ sẽ bị bỏ qua, đưa vào nhóm chung hay bị từ chối bởi authentication/validation.

### 5.3. Định nghĩa scope và inheritance

`limit_req_zone` và `limit_conn_zone` khai báo trong ngữ cảnh `http`. Các directive áp dụng limit và dry run có thể đặt ở `http`, `server` hoặc `location` trong HTTP module.

Các directive `limit_req` được kế thừa từ cấp trên nếu và chỉ nếu cấp hiện tại không khai báo directive `limit_req` nào. `limit_conn` cũng có quy tắc kế thừa tương tự. Khi thêm một location có limit riêng, cần kiểm tra các giới hạn cấp server/http có còn được kế thừa hay không.

Đặt dry run ở cùng scope với policy đang đánh giá hoặc ở cấp cha có chủ ý. Kiểm tra cấu hình cuối bằng `nginx -T` để hiểu directive thực tế áp dụng cho location nào.

### 5.4. Chọn zone size và key cardinality

Shared memory zone lưu trạng thái theo key. Một key cho mỗi IP, user, token hoặc tổ hợp có thể tạo số lượng state khác nhau rất lớn.

Đánh giá:
- Số key duy nhất trong một cửa sổ traffic.
- Tỷ lệ IPv4/IPv6.
- Số tenant/API key đang hoạt động.
- Kích thước zone và số worker/process.
- Hành vi khi zone đầy theo module/version.
- Số Nginx instance và cách traffic được phân phối.

Không chọn zone chỉ dựa trên số request mỗi giây. Một hệ thống có nhiều client duy nhất có thể cần nhiều state dù RPS không cao.

### 5.5. Ghi lại baseline trước khi đo

Lưu ít nhất:
- Nginx version và build options.
- Cấu hình zone/key/threshold/burst/delay.
- Route/host được áp dụng.
- Request volume và concurrent connections.
- Status code, latency p50/p95/p99 nếu có.
- Backend CPU, queue, connection pool và error rate.
- Cache state và các lớp limit khác.
- Khoảng thời gian, giờ cao điểm và loại traffic.

Baseline giúp phân biệt ảnh hưởng của policy mới với biến động sẵn có của hệ thống.

## 6. Cấu hình HTTP dry run và access log

### 6.1. Cấu hình đồng thời request rate và connection limit

Ví dụ sau đánh giá cả hai policy cho route API:

~~~nginx
http {
    limit_req_zone $binary_remote_addr
        zone=api_rate:20m rate=10r/s;

    limit_conn_zone $binary_remote_addr
        zone=api_connections:20m;

    log_format limit_observe
        'time=$time_iso8601 '
        'client=$remote_addr '
        'host=$host '
        'request="$request" '
        'status=$status '
        'req_limit=$limit_req_status '
        'conn_limit=$limit_conn_status '
        'request_time=$request_time '
        'upstream=$upstream_addr '
        'upstream_status=$upstream_status';

    server {
        listen 8080;
        server_name api.example.test;

        location /api/ {
            limit_req zone=api_rate burst=30 nodelay;
            limit_req_dry_run on;
            limit_req_status 429;
            limit_req_log_level notice;

            limit_conn api_connections 20;
            limit_conn_dry_run on;
            limit_conn_status 429;
            limit_conn_log_level notice;

            access_log /var/log/nginx/api-limit-observe.log limit_observe;

            proxy_pass http://api_backend;
        }
    }
}
~~~

Giải thích:
- `limit_req_zone` tạo vùng trạng thái dùng chung cho request rate policy.
- `limit_conn_zone` tạo vùng trạng thái cho số request/connection đang được tính.
- `limit_req` và `limit_conn` khai báo ngưỡng sẽ được đánh giá.
- Hai directive dry run bật chế độ quan sát.
- `limit_req_status 429` và `limit_conn_status 429` đặt status sẽ dùng khi enforcement bật; chúng không làm response dry-run thành 429.
- Access log ghi cả HTTP status và kết quả đánh giá của từng module.

Đây là cấu hình minh họa. Thay upstream, route, rate, burst, connection cap và zone size theo workload. Đặt `log_format` trong `http`; `access_log` có thể đặt ở server/location theo phạm vi muốn thu thập.

### 6.2. Cách đọc log trong dry run

Ví dụ log:

~~~text
time=2026-12-06T10:15:01+00:00 client=203.0.113.25 host=api.example.test request="GET /api/search?q=nginx HTTP/1.1" status=200 req_limit=PASSED conn_limit=PASSED request_time=0.042 upstream=10.0.1.21:8080 upstream_status=200
time=2026-12-06T10:15:02+00:00 client=203.0.113.25 host=api.example.test request="GET /api/search?q=nginx HTTP/1.1" status=200 req_limit=REJECTED_DRY_RUN conn_limit=PASSED request_time=0.038 upstream=10.0.1.21:8080 upstream_status=200
time=2026-12-06T10:15:03+00:00 client=203.0.113.25 host=api.example.test request="GET /api/search?q=nginx HTTP/1.1" status=200 req_limit=REJECTED_DRY_RUN conn_limit=PASSED request_time=0.041 upstream=10.0.1.21:8080 upstream_status=200
~~~

Dòng thứ hai và ba là ví dụ request sẽ bị từ chối nếu enforcement bật. Tuy nhiên response hiện tại vẫn được proxy tới upstream và trả HTTP 200. Không được dùng riêng `status=200` để kết luận policy chưa chạm ngưỡng; phải đọc `req_limit`.

Một request có thể có `req_limit=PASSED` nhưng `conn_limit=REJECTED_DRY_RUN`, hoặc ngược lại. Đây là lý do nên log hai trạng thái riêng.

### 6.3. Không biến access log thành nơi lưu dữ liệu nhạy cảm

`$request` có thể chứa query string, token hoặc thông tin cá nhân. Trong production, cân nhắc:
- Ghi route template thay vì toàn bộ URL/query.
- Không ghi Authorization, Cookie hoặc payload.
- Dùng request ID để nối với log backend.
- Giới hạn quyền đọc file và hệ thống log.
- Đặt retention và rotation.
- Chỉ ghi những trường cần để phân tích policy.

Nếu cần nhóm theo route, dùng biến route do ứng dụng/gateway cung cấp sau khi xác thực, hoặc tạo map theo các route đã biết. Không đưa raw URL có giá trị động vào metric label cardinality cao.

### 6.4. Log level và status variable có vai trò khác nhau

`limit_req_log_level` và `limit_conn_log_level` điều khiển mức log cho sự kiện limit. Chúng không thay thế access log có `$limit_req_status` và `$limit_conn_status`.

Access log cho phép:
- Thống kê tổng request.
- Đếm trạng thái PASSED và các trạng thái DRY_RUN.
- Nhóm theo client, host, route và upstream.
- So sánh limit event với response status và latency.

Error log có ích khi điều tra nhưng không nên là nguồn duy nhất để tính tỷ lệ ảnh hưởng. Cấu hình log level quá cao có thể tạo nhiều log; cấu hình quá thấp có thể làm mất sự kiện cần thiết. Hãy kiểm tra đúng phiên bản và thử nghiệm trong staging.

### 6.5. Lab tạo burst và đọc dry-run status

Thực hiện trong staging với một endpoint GET an toàn, response nhanh và cùng một máy tạo tải để mọi request dùng chung client IP. Giữ cấu hình `limit_req_dry_run on` và `limit_req zone=api_rate burst=30 nodelay`.

Tạo một đợt request song song vừa phải:

~~~bash
seq 1 100 | xargs -P 20 -I{} curl -sS -o /dev/null -w '%{http_code} ' https://api.example.test/api/health
~~~

Trong dry run, HTTP response vẫn được xử lý bình thường bởi backend. Sau đó đếm các request được đánh dấu:

~~~bash
grep -c 'req_limit=REJECTED_DRY_RUN' /var/log/nginx/api-limit-observe.log
grep -c 'req_limit=DELAYED_DRY_RUN' /var/log/nginx/api-limit-observe.log
~~~

Không kỳ vọng một số lượng reject cố định: scheduler, thời gian request, tốc độ generator và traffic khác cùng key đều ảnh hưởng kết quả. Xác minh log chỉ chứa khoảng thời gian của lần chạy này và cùng client key.

Trong một lần thử riêng ở staging, đổi `limit_req_dry_run off`, giữ nguyên zone/key/rate/burst, rồi gửi lại cùng workload. Khi vượt burst, request có thể nhận status đã đặt bằng `limit_req_status` thay vì đi tới backend. So sánh số request được phục vụ, 429/503, latency và retry. Bật lại dry run sau phép thử nếu chưa triển khai enforcement.

## 7. Dry run cho Stream connection limit

### 7.1. Khi nào cần Stream dry run?

Stream module giới hạn connection TCP/UDP theo key. Đây là tình huống khác với HTTP request rate:
- Một TCP session có thể tồn tại lâu.
- Một kết nối database/protocol riêng có thể chiếm slot trong thời gian dài.
- Một nguồn IP có thể mở quá nhiều connection song song.
- Nginx có thể proxy TCP/UDP mà không phân tích HTTP request.

Stream module có `limit_conn_dry_run` từ Nginx 1.17.6. Không có directive `limit_req_dry_run` tương ứng trong Stream module.

### 7.2. Ví dụ Stream dry run

~~~nginx
stream {
    limit_conn_zone $binary_remote_addr zone=tcp_clients:10m;

    log_format stream_limit_observe
        'time=$time_iso8601 '
        'client=$remote_addr '
        'server=$server_addr:$server_port '
        'status=$status '
        'conn_limit=$limit_conn_status '
        'session_time=$session_time '
        'bytes_in=$bytes_received '
        'bytes_out=$bytes_sent '
        'upstream=$upstream_addr';

    server {
        listen 9000;

        limit_conn tcp_clients 10;
        limit_conn_dry_run on;
        limit_conn_log_level notice;

        access_log /var/log/nginx/stream-limit-observe.log stream_limit_observe;

        proxy_pass tcp_backend;
    }
}
~~~

Trong Stream:
- `limit_conn_zone` được khai báo ở ngữ cảnh `stream`.
- `limit_conn` và `limit_conn_dry_run` đặt ở `stream` hoặc `server`.
- Khi vượt ngưỡng trong dry run, connection vẫn được proxy; trạng thái được ghi là `REJECTED_DRY_RUN`.
- Khi enforcement bật, Stream module đóng connection vượt giới hạn thay vì trả HTTP status.
- Log session ghi thời gian và byte count; nó không có request URI hay HTTP status.

Nếu dùng PROXY protocol/Real IP trong Stream, xác minh trusted source trước khi dùng `$binary_remote_addr` làm key. Listener nhận PROXY protocol phải chỉ cho proxy được tin cậy kết nối.

Để kiểm tra HTTP `limit_conn_dry_run`, dùng endpoint tải file lớn trong staging và tạo một nhóm download đồng thời từ cùng client IP. Giới hạn tốc độ tải ở client để giữ các request hoạt động đủ lâu; log `conn_limit=REJECTED_DRY_RUN` sẽ cho biết request vượt ngưỡng giả định. Với Stream, mở nhiều TCP session tới listener test từ cùng source IP và giữ các session mở; đọc `conn_limit=REJECTED_DRY_RUN` trong Stream access log. Khi enforcement bật, Stream đóng connection vượt giới hạn, còn HTTP trả status đã cấu hình. Không dùng tải thử lớn trên production.

### 7.3. Phân biệt HTTP và Stream connection counting

HTTP `limit_conn` đếm request đang được xử lý sau khi request header hoàn tất; HTTP/2 và HTTP/3 tính mỗi concurrent request như một connection cho mục đích module. Stream `limit_conn` áp dụng lên connection/session TCP/UDP theo key.

Không dùng một ngưỡng connection chung cho hai module nếu workload khác nhau. WebSocket là HTTP Upgrade rồi trở thành session dài; cách Nginx đếm ở HTTP limit_conn cần được thử trên đúng version và traffic. Với TCP proxy Stream, connection lifetime và số session đang hoạt động là đối tượng đo trực tiếp.

## 8. Tổng hợp trạng thái và tính tỷ lệ ảnh hưởng

### 8.1. Đếm các trạng thái dry run

Từ access log, tổng hợp riêng:
- Tổng request được đánh giá.
- `PASSED`.
- `DELAYED_DRY_RUN`.
- `REJECTED_DRY_RUN`.
- Tổng HTTP status 2xx/4xx/5xx.
- Route, host, tenant hoặc client group.
- Upstream response time và latency.

Với limit_conn:
- `PASSED`.
- `REJECTED_DRY_RUN`.
- Session/request duration.
- Connection count theo key trong cửa sổ.
- Host/listener và protocol.

Không gộp `DELAYED_DRY_RUN` với `REJECTED_DRY_RUN`. Chúng đại diện hai loại ảnh hưởng khác nhau: request sẽ bị chậm hoặc sẽ bị từ chối.

### 8.2. Tỷ lệ request sẽ bị từ chối

Một chỉ số đơn giản:

\[
\text{Dry-run reject rate} =
\frac{\text{REJECTED\_DRY\_RUN}}{\text{Tổng request được đánh giá}} \times 100\%
\]

Với rate limit, có thể báo thêm tỷ lệ sẽ bị trì hoãn:

\[
\text{Dry-run delay rate} =
\frac{\text{DELAYED\_DRY\_RUN}}{\text{Tổng request được đánh giá}} \times 100\%
\]

Với connection limit:

\[
\text{Dry-run connection reject rate} =
\frac{\text{REJECTED\_DRY\_RUN}}{\text{Tổng connection được đánh giá}} \times 100\%
\]

Các mẫu số phải khớp với đúng module, route và cửa sổ đo. Nếu cùng request được tính trong nhiều zone, không cộng các event thành số request duy nhất. Một request có thể bị đánh dấu bởi nhiều policy.

### 8.3. Phân tích theo nhóm thay vì chỉ xem tổng

Tổng reject rate thấp có thể che một nhóm nhỏ bị ảnh hưởng rất nặng. Ví dụ:
- Toàn hệ thống chỉ có 0,2% request bị đánh dấu.
- Một tenant có 18% request bị đánh dấu.
- Một route search có 12% request bị đánh dấu trong peak.
- Một dải IP văn phòng bị đánh dấu vì nhiều người dùng chung NAT.

Hãy phân tích theo:
- Route/endpoint.
- Host/virtual host.
- Tenant/account nếu key đã được xác thực.
- Client IP hoặc subnet.
- IPv4/IPv6.
- Giờ cao điểm và thấp điểm.
- Cache HIT/MISS/BYPASS.
- Request method và response size.

Chú ý tránh metric label cardinality quá cao. Dùng log để điều tra IP cụ thể; metrics dashboard nên dùng nhóm có cardinality kiểm soát.

### 8.4. Tỷ lệ bị đánh dấu không đồng nghĩa tỷ lệ user bị chặn

Một client có thể tạo hàng nghìn request; một client khác chỉ tạo một request. Request reject rate không phải user reject rate. Nếu mục tiêu là công bằng theo user/account, cần thống kê thêm số identity duy nhất bị ảnh hưởng và tỷ lệ identity đó trên tổng identity hoạt động.

Tương tự, connection reject rate không đồng nghĩa tỷ lệ người dùng bị ảnh hưởng: một user có thể mở nhiều connection và chiếm phần lớn event.

### 8.5. Đối chiếu với tác động tới backend

Trong dry run, request/connection vượt ngưỡng vẫn tiếp tục. Vì thế:
- Backend vẫn chịu tải từ những request lẽ ra sẽ bị từ chối.
- CPU, queue, database pool và latency vẫn phản ánh traffic đầy đủ.
- Không được kết luận enforcement không cần thiết chỉ vì backend hiện vẫn xử lý được.
- Cũng không được kết luận threshold tốt chỉ vì dry-run event nhiều; có thể key/zone hoặc threshold sai.

Đặt số event bên cạnh backend saturation, SLO và nhu cầu bảo vệ tài nguyên. Dry run đo mức ảnh hưởng của policy, không phải bài kiểm tra capacity duy nhất.


## 9. Các nguyên nhân tạo false positive

### 9.1. NAT, CGNAT và mạng dùng chung

Nếu key là `$binary_remote_addr`, nhiều người dùng sau cùng NAT/CGNAT sẽ chia sẻ một bucket. Một văn phòng, trường học hoặc mạng di động có thể tạo traffic hợp lệ lớn từ một public IP.

Dấu hiệu cần xem:
- Nhiều user/account khác nhau có cùng client IP.
- Request rate tăng đồng thời vào giờ làm việc hoặc giờ cao điểm.
- Một subnet bị đánh dấu nhiều hơn các nhóm khác.
- Người dùng báo lỗi dù mỗi account có hoạt động bình thường.

Hướng xử lý:
- Kiểm tra Real IP trust chain trước khi đổi threshold.
- Xem xét quota theo API key/account/tenant đã xác thực.
- Có thể dùng giới hạn IP rộng hơn kết hợp giới hạn account chặt hơn.
- Không chuyển sang raw XFF làm key để tránh NAT; header chưa xác minh có thể bị giả mạo.

### 9.2. Khôi phục IP client sai

Nếu Nginx đứng sau CDN/load balancer nhưng chưa cấu hình Real IP đúng, mọi request có thể dùng địa chỉ proxy làm key. Dry run khi đó sẽ cho thấy một lượng lớn request vượt ngưỡng cùng lúc.

Trước khi hạ hoặc tăng rate:
1. Ghi `$remote_addr` và `$realip_remote_addr`.
2. Kiểm tra trusted proxy CIDR.
3. Xác minh header do proxy ghi đè hay append.
4. Test client trực tiếp gửi XFF giả.
5. Chỉ sau khi xác nhận client IP mới dùng nó làm key.

Dry run không tự phát hiện key sai. Nó chỉ mô phỏng policy trên key mà cấu hình cung cấp.

### 9.3. Key có cardinality quá cao hoặc sai phạm vi

Nếu key gồm URL có query string, request ID hoặc token ngẫu nhiên, mỗi request có thể tạo một state khác nhau. Khi đó rate limit không còn gom request theo identity cần bảo vệ và shared zone có thể tăng nhanh.

Nếu key chỉ là `$server_name`, tất cả client trong virtual host dùng chung một bucket. Đây có thể là policy tổng cho server, nhưng không phải rate limit theo từng client.

Kiểm tra:
- Key có đại diện cho đúng client/account/tenant không?
- Có chứa giá trị thay đổi theo từng request không?
- Có giá trị rỗng khiến request không được tính không?
- Số key duy nhất có phù hợp zone size không?
- Key có được tạo từ dữ liệu đã xác thực và chuẩn hóa không?

### 9.4. Burst hợp lệ và traffic theo lịch

Một đợt tải lớn không luôn là abuse. Có thể do:
- Client mở trang và tải nhiều API song song.
- Ứng dụng retry sau lỗi mạng.
- Job định kỳ đồng loạt bắt đầu.
- Cache hết hạn làm nhiều request cùng tới backend.
- Mobile app đồng bộ sau khi thiết bị online lại.
- WebSocket reconnect sau khi proxy/backend restart.

Phân tích dry-run event theo thời gian, route và loại client. Ngưỡng phải phản ánh workload được hỗ trợ và capacity backend, không chỉ loại bỏ mọi burst.

### 9.5. Retry có thể khuếch đại traffic

Khi client nhận timeout hoặc 5xx, retry ngay lập tức có thể làm RPS tăng thêm. Nếu enforcement sau này trả 429/503 nhưng client không backoff, retry storm có thể tiếp tục.

Khi đánh giá:
- Xem retry rate ở client/SDK.
- Kiểm tra request ID để phân biệt request mới và retry.
- Xem `Retry-After` nếu policy/application cung cấp.
- Khuyến nghị exponential backoff và jitter ở client.
- Phân biệt retry hợp lệ với bot/abuse.

Dry run không tạo response chặn nên chưa quan sát được cách client phản ứng với 429/503 thực tế.

### 9.6. Endpoint có thời gian xử lý rất khác nhau

Một rate 10r/s có thể phù hợp cho endpoint đọc cache nhưng quá cao cho endpoint tạo báo cáo hoặc ghi database. Ngược lại, một endpoint health check có thể cần được loại trừ khỏi quota client hoặc có policy riêng.

Nhóm endpoint theo:
- Chi phí CPU/database.
- Thời gian xử lý và response size.
- Độ nhạy với burst.
- Khả năng retry/idempotency.
- Vai trò vận hành như health check/metrics.
- SLO và capacity của upstream.

Không lấy kết quả dry run ở một route để suy ra ngưỡng cho mọi location.

## 10. Nhiều Nginx instance và phạm vi shared zone

### 10.1. Shared memory zone được chia sẻ trong một instance

Các worker của cùng một Nginx instance dùng chung zone được khai báo bằng `limit_req_zone` hoặc `limit_conn_zone`. Nhưng zone cục bộ của instance này không tự đồng bộ với zone trên máy Nginx khác.

Ví dụ, hệ thống có 3 Nginx node sau một load balancer:
- Mỗi node có một zone riêng.
- Một client được phân phối qua cả 3 node có thể được đánh giá trong từng zone riêng.
- Ngưỡng thực tế trên toàn cụm có thể cao hơn ngưỡng khai báo trên từng node.
- Dry-run log cần được thu thập từ tất cả node để hiểu toàn bộ traffic.

Không cộng đơn giản các trạng thái thành một bucket toàn cụm; mỗi node đã đánh giá request theo lịch sử cục bộ của nó.

### 10.2. Sticky session và phân phối không đều

Nếu load balancer giữ một client trên cùng node, client có thể chạm giới hạn cục bộ ổn định hơn. Nếu traffic phân phối ngẫu nhiên, request của một client có thể chia ra nhiều node và mỗi node chỉ thấy một phần tốc độ.

Đánh giá:
- Load balancing algorithm.
- Session affinity/sticky behavior.
- Tỷ lệ traffic từng node.
- Node mất kết nối hoặc được thêm vào cụm.
- Retry/failover làm request chuyển node.
- Khác biệt cấu hình hoặc zone size giữa các node.

Dry run chỉ phản ánh cấu hình và traffic của node đang chạy. Đảm bảo mọi node có cùng policy version khi so sánh.

### 10.3. Khi cần giới hạn toàn cụm

Nếu yêu cầu là quota toàn cụm theo account/API key, local shared memory của Nginx open source không tự cung cấp counter đồng bộ toàn cụm. Có thể cần:
- API gateway hoặc WAF có distributed rate limit.
- Application-level quota dùng kho trạng thái dùng chung.
- Hệ thống edge có quota tập trung.
- Một dịch vụ policy chuyên trách.

Không giả định `sync` trong cấu hình zone là giải pháp đồng bộ giữa các máy; tùy chọn thương mại của Nginx cho zone sync có điều kiện/giới hạn riêng và không thay thế việc thiết kế global quota.

### 10.4. So sánh kết quả theo node

Báo cáo dry run nên có:
- Event count theo node.
- Traffic share theo node.
- Client/tenant bị đánh dấu theo node.
- Config revision và thời gian deploy.
- Node restart/reload trong thời gian đo.
- Khác biệt trong proxy trust chain hoặc key normalization.

Nếu một node có tỷ lệ event cao bất thường, kiểm tra traffic distribution, config drift, zone state và upstream routing trước khi đổi ngưỡng chung.

## 11. Chọn thời gian quan sát và thiết kế baseline

### 11.1. Không chỉ quan sát một khoảng ngắn

Một giờ ít traffic không đủ để đánh giá policy cho cả ngày. Chọn thời gian có:
- Peak business hours.
- Off-peak.
- Batch jobs hoặc lịch đồng bộ.
- Traffic cuối tuần/ngày đầu tuần nếu có khác biệt.
- Sự kiện campaign/release đã biết.
- Burst ngắn và tải kéo dài.

Với dịch vụ có traffic theo tuần hoặc theo mùa, thời gian quan sát cần bao phủ chu kỳ đại diện hoặc bổ sung replay/load test cho giai đoạn không xuất hiện.

### 11.2. Baseline tối thiểu

Trước dry run, lưu:
- Tổng request và RPS theo route.
- p50/p95/p99 latency.
- HTTP status và upstream error rate.
- Active connection và session duration.
- CPU/memory/network/backend queue.
- Cache hit/miss nếu route có cache.
- Số client/tenant duy nhất.
- Traffic theo node và theo giờ.

Sau khi bật dry run, giữ nguyên dashboard và thêm hai biến limit status. Nhờ vậy có thể thấy policy event có tập trung ở nhóm đang gây tải cao hay chạm nhầm traffic bình thường.

### 11.3. Đặt threshold từ capacity và SLO

Ngưỡng nên xuất phát từ:
1. Capacity đã đo của backend/route.
2. SLO latency/error rate.
3. Số request/connection hợp lệ theo từng identity.
4. Burst được ứng dụng tạo ra.
5. Mức headroom cần giữ khi một node/dependency gặp sự cố.
6. Hành vi retry và timeout của client.

Không đặt ngưỡng chỉ vì một con số phổ biến trong ví dụ trên Internet. Ngưỡng 5r/s có thể quá thấp với API đọc, nhưng quá cao với endpoint ghi có transaction nặng.

### 11.4. Chạy song song nhiều policy có kiểm soát

Có thể quan sát rate limit và connection limit cùng lúc, nhưng phải ghi status riêng. Nếu nhiều zone cùng đánh giá request, một request có thể bị đánh dấu ở một zone mà không bị đánh dấu ở zone khác.

Khi so sánh các threshold candidate:
- Giữ key và workload không đổi.
- Thay một threshold hoặc burst mỗi lần.
- Ghi config revision.
- So sánh tỷ lệ dry-run theo route/client.
- Không tạo nhiều zone không cần thiết chỉ để thử mọi ngưỡng cùng lúc.

### 11.5. Không thay đổi threshold giữa chừng mà quên mốc thời gian

Khi đổi rate, burst, key hoặc zone, ghi timestamp và config version. Trạng thái trong shared zone có thể còn tồn tại qua reload tùy cách zone được giữ và cấu hình; kết quả trước/sau cần được tách theo mốc thay đổi.

Nếu cần so sánh sạch, lên kế hoạch cho zone mới hoặc khoảng warm-up phù hợp; không xóa/reset state trong production chỉ để có biểu đồ đẹp nếu điều đó ảnh hưởng enforcement hiện tại.

## 12. Quy trình chuyển từ dry run sang enforcement

### Bước 1 — Xác minh key và trust boundary

Xác nhận client IP hoặc account key là nguồn đã được xác thực. Kiểm tra Real IP, trusted proxy, NAT và empty key behavior.

### Bước 2 — Chọn route và ngưỡng thử nghiệm

Bắt đầu với một endpoint hoặc một nhóm route có mục tiêu bảo vệ rõ. Chọn rate, burst, connection cap và status code dự kiến.

### Bước 3 — Bật dry run

Thêm `limit_req_dry_run on` và/hoặc `limit_conn_dry_run on` ở đúng scope. Giữ directive `limit_req`/`limit_conn` để Nginx đánh giá policy.

### Bước 4 — Thu thập log và metrics

Ghi `$limit_req_status`, `$limit_conn_status`, HTTP status, client/tenant, route, upstream, latency và node. Bảo vệ log khỏi dữ liệu nhạy cảm.

### Bước 5 — Phân tích false positive

Tìm nhóm client hợp lệ, NAT, route batch, health check, retry storm và traffic peak bị đánh dấu. Điều chỉnh key hoặc threshold nếu policy không phù hợp.

### Bước 6 — Đánh giá tác động giả định

Tính request/connection sẽ bị từ chối, request sẽ bị trì hoãn, số identity duy nhất bị ảnh hưởng và phân bố theo route/node. Đối chiếu với SLO và capacity.

### Bước 7 — Enforce theo canary

Bật enforcement cho một route, một nhóm node hoặc một phần traffic trước. Theo dõi 429/503, client error, retry, backend load và support signal.

### Bước 8 — Mở rộng dần

Nếu canary ổn định, mở rộng theo từng nhóm. Giữ config version, dashboard và ngưỡng rollback rõ ràng.

### Bước 9 — Rollback khi vượt tiêu chí

Nếu false positive, 429/503 hoặc latency tăng vượt ngưỡng, có thể bật lại dry run hoặc tắt policy enforcement theo quy trình change management. Kiểm tra cả status code và client behavior sau rollback.

### Bước 10 — Tiếp tục hiệu chỉnh

Traffic thay đổi theo release, campaign, user base và kiến trúc. Lặp lại đánh giá sau thay đổi lớn, không coi một lần dry run là xác nhận vĩnh viễn.

## 13. Enforce và rollback trong cấu hình

### 13.1. Từ dry run sang enforcement

Khi đã quyết định bật chặn, chuyển:

~~~nginx
limit_req_dry_run off;
limit_conn_dry_run off;
~~~

Giữ nguyên zone, key, threshold và policy đã được đánh giá. Status code khi từ chối có thể được đặt rõ:

~~~nginx
limit_req_status 429;
limit_conn_status 429;
~~~

Trong HTTP, request bị từ chối bởi limit_req/limit_conn sẽ nhận status đã cấu hình. Với Stream limit_conn, connection vượt ngưỡng bị đóng; không có HTTP response code.

### 13.2. Rollback về dry run

Nếu enforcement tạo false positive hoặc ảnh hưởng người dùng, có thể chuyển lại:

~~~nginx
limit_req_dry_run on;
limit_conn_dry_run on;
~~~

Sau khi sửa cấu hình:
- Chạy `nginx -t`.
- Reload theo quy trình vận hành.
- Xác nhận worker mới dùng config mong muốn.
- Theo dõi status variables và error log.
- Xác nhận client không còn bị chặn bởi policy này.

Dry run chỉ vô hiệu hóa hành động delay/reject của module tương ứng. Các policy khác như ACL, WAF, auth, upstream errors hoặc rate limit ở CDN vẫn có thể từ chối request.

### 13.3. Dùng status code rõ ràng và hướng dẫn client

HTTP rate limit thường dùng 429 Too Many Requests. 503 là mặc định của Nginx limit modules nếu không thay đổi; 503 có thể gây nhầm với lỗi service unavailable. Chọn status phù hợp với API contract và monitoring.

Ứng dụng/gateway có thể gửi `Retry-After` khi biết thời gian client nên chờ. Nginx không tự động suy ra một thời điểm retry phù hợp cho mọi leaky bucket policy. Nếu cần header này, thiết kế và kiểm thử cách tạo nó; không hardcode một giá trị như thể mọi client sẽ được phục vụ đúng lúc đó.

### 13.4. Rollback không đồng nghĩa xóa zone

Giữ zone và policy trong dry run cho phép tiếp tục đo. Xóa hoặc đổi tên zone có thể làm mất lịch sử trạng thái đang được theo dõi và thay đổi hành vi sau reload. Chỉ thay zone khi có lý do về key/schema/capacity và đã lập kế hoạch tác động.

## 14. Những giới hạn của dry run

### 14.1. Không đo được phản ứng của client bị chặn

Client trong dry run không nhận 429/503 do limit module, nên không quan sát được backoff, retry hoặc UX khi enforcement. Cần canary để xác minh behavior thật.

### 14.2. Không bảo vệ backend trong thời gian đo

Traffic vượt ngưỡng vẫn đi tới backend. Nếu hệ thống đang quá tải hoặc có abuse nghiêm trọng, không kéo dài dry run chỉ để có đủ mẫu; dùng biện pháp bảo vệ tạm thời đã được phê duyệt như edge/WAF, ACL, circuit breaker hoặc giới hạn ở upstream phù hợp.

### 14.3. Không phải một global counter trên nhiều node

Shared memory zone không tự chia sẻ state giữa các Nginx instance open source. Kết quả phải được phân tích theo node và load balancing topology. Quota toàn cụm cần giải pháp có state phân tán hoặc ở tầng ứng dụng/gateway.

### 14.4. Không phát hiện key sai bằng chính nó

Nếu mọi client bị gom vào một key proxy hoặc key có cardinality quá cao, dry run vẫn tính theo key sai đó. Phải xác minh identity trước khi diễn giải số liệu.

### 14.5. Không mô phỏng toàn bộ thứ tự và hành vi các module

Một request có thể bị ảnh hưởng bởi nhiều lớp: access, auth, limit, cache, proxy, upstream. Dry-run status chỉ mô tả module limit tương ứng. Đừng dùng nó thay cho log end-to-end hoặc test tích hợp.

### 14.6. Không thay thế load test và capacity test

Dry run quan sát traffic thật theo policy hiện tại. Load test có kiểm soát giúp tạo burst/peak có thể lặp lại và xác định giới hạn capacity. Kết hợp cả hai nếu muốn chọn threshold dựa trên traffic thật và năng lực hệ thống.

## 15. Bài tập thực hành kèm đáp án gợi ý

### Bài 1 — Request 200 nhưng bị đánh dấu

Access log ghi `status=200 req_limit=REJECTED_DRY_RUN`.

**Hỏi:** Request đã bị chặn chưa?

**Gợi ý:** Chưa. Status dry-run cho biết request sẽ bị từ chối nếu enforcement bật. Response vẫn được xử lý và HTTP 200 không phủ nhận limit event.

### Bài 2 — Tách delay và reject

Một location có 1.000 request với `PASSED`, 100 `DELAYED_DRY_RUN`, 20 `REJECTED_DRY_RUN`.

**Gợi ý:** Báo riêng delay candidate và reject candidate. Reject rate trên 1.120 request được đánh giá là 20/1.120; delay rate là 100/1.120. Xác minh mẫu số và loại request được tính.

### Bài 3 — Một IP văn phòng bị đánh dấu nhiều

Dry run cho thấy một IP có 15% request `REJECTED_DRY_RUN`, nhưng nhiều account khác nhau dùng IP đó.

**Gợi ý:** Kiểm tra NAT/CGNAT và client IP restore. Có thể cần quota theo account/tenant đã xác thực, kết hợp IP limit rộng hơn để chống abuse.

### Bài 4 — Mọi request từ CDN bị đánh dấu

Tất cả request qua CDN dùng cùng `$remote_addr`.

**Gợi ý:** Nginx có thể chưa khôi phục client IP hoặc trust chain sai. Kiểm tra trusted CIDR, header do CDN/LB tạo và log `$realip_remote_addr`.

### Bài 5 — Rate limit và connection limit khác nhau

Một client gửi 2 request/giây nhưng giữ 30 download đồng thời.

**Gợi ý:** Rate có thể thấp nhưng concurrent connection cao. Phân tích `limit_conn` dry run và session duration; không chỉ tăng/giảm request rate.

### Bài 6 — Dry run không làm backend nhẹ hơn

Sau khi bật dry run, CPU backend vẫn cao dù nhiều request bị `REJECTED_DRY_RUN`.

**Gợi ý:** Đúng hành vi: dry run không từ chối request. Backend vẫn nhận traffic; cần canary enforcement hoặc biện pháp bảo vệ khác nếu tải vượt capacity.

### Bài 7 — Ba Nginx node

Mỗi node có rate limit 10r/s theo IP, client được chia đều qua ba node.

**Gợi ý:** Zone cục bộ có thể cho phép tổng mức cao hơn khoảng ba lần ngưỡng một node, tùy phân phối. Đánh giá theo từng node; dùng global rate-limit service nếu cần quota toàn cụm.

### Bài 8 — Bật enforcement và retry storm

Sau khi trả 429, client tự retry ngay và số request tăng.

**Gợi ý:** Cần policy backoff/jitter ở client, có thể dùng Retry-After khi xác định được thời gian chờ, và xem xét threshold/burst. Dry run không bộc lộ hành vi retry này.

### Bài 9 — Log quá nhiều

Access log có query string chứa token và số lượng dòng tăng mạnh khi chạy dry run.

**Gợi ý:** Bỏ dữ liệu nhạy cảm khỏi log, giảm trường không cần, dùng route template, rotation/retention và sampling có chủ đích. Giữ đủ log để phân tích event.

### Bài 10 — Chọn thời điểm chuyển enforcement

Một ngày dry run không ghi nhận event nhưng cuối tuần có batch traffic lớn.

**Gợi ý:** Chưa đủ bằng chứng. Quan sát chu kỳ traffic đại diện, chạy replay/load test cho batch và thử canary trước khi bật toàn bộ.

## 16. Checklist trước khi bật enforcement

- **Mục tiêu:** Đã xác định route/tài nguyên cần bảo vệ và loại abuse chưa?
- **Key:** Key có đại diện cho client/account/tenant đúng và đã xác thực không?
- **Real IP:** Trusted proxy, XFF/PROXY protocol và `$remote_addr` đã được kiểm tra chưa?
- **Zone:** Shared memory size và key cardinality có đủ cho traffic không?
- **Policy:** Rate, burst, delay/nodelay và connection cap có căn cứ từ capacity/SLO không?
- **Scope:** Directive được áp dụng đúng host/location? Inheritance có được kiểm tra bằng `nginx -T` không?
- **Version:** Binary hỗ trợ `limit_req_dry_run`, `limit_conn_dry_run` và status variables cần dùng chưa?
- **Logging:** Có `$limit_req_status`, `$limit_conn_status`, HTTP status, route, node và latency không?
- **Privacy:** Log có tránh token, cookie, payload và query nhạy cảm không?
- **Sampling window:** Đã quan sát peak, off-peak, batch và burst đại diện chưa?
- **False positives:** Đã phân tích NAT, CGNAT, IPv4/IPv6, health check, retry và tenant chưa?
- **Multi-node:** Đã tổng hợp tất cả Nginx node và hiểu giới hạn zone cục bộ chưa?
- **Backend:** Đã đối chiếu event với CPU, queue, database pool, latency và error rate chưa?
- **Client behavior:** Đã kiểm tra retry/backoff và status code contract chưa?
- **Canary:** Có kế hoạch bật enforcement theo route/node/traffic slice không?
- **Rollback:** Có config revision, người theo dõi, ngưỡng rollback và cách quay về dry run không?

## 17. Tổng kết

1. **Dry run đánh giá policy mà không thực thi delay/reject.** Nginx vẫn ghi nhận trạng thái vượt ngưỡng trong shared memory zone.
2. **`limit_req_dry_run` dành cho request rate.** Nó phân biệt request sẽ được delay hoặc reject.
3. **`limit_conn_dry_run` dành cho concurrent connections.** Trong HTTP và Stream, nó ghi nhận connection vượt ngưỡng nhưng không chặn.
4. **Đọc status variables thay vì chỉ nhìn HTTP status.** `REJECTED_DRY_RUN` có thể đi cùng response 200 vì request vẫn được xử lý.
5. **Tách delay candidate và reject candidate.** Chúng có tác động khác nhau khi enforcement bật.
6. **Key và trust boundary quyết định chất lượng phép đo.** NAT, CDN, proxy và key cardinality có thể làm kết quả sai lệch.
7. **Shared zone cục bộ theo Nginx instance.** Quota toàn cụm cần giải pháp có state phân tán hoặc ở tầng ứng dụng/gateway.
8. **Dry run không bảo vệ backend trong thời gian quan sát.** Traffic vượt ngưỡng vẫn tiếp tục tới upstream.
9. **Chuyển enforcement theo canary.** Theo dõi 429/503, retry, latency, backend saturation và phản hồi người dùng.
10. **Giữ khả năng rollback và đánh giá định kỳ.** Threshold cần được xem lại khi traffic, ứng dụng hoặc topology thay đổi.

Dry run biến một ngưỡng giới hạn từ giả định thành policy có số liệu kiểm chứng. Hãy xác minh key và trust boundary, quan sát traffic đủ đại diện, phân tích nhóm bị ảnh hưởng rồi bật enforcement theo từng giai đoạn. Khi đã chặn, tiếp tục theo dõi client retry và backend load để điều chỉnh policy theo hành vi thực tế.

**Tài liệu tham khảo chính thức:**

- [Nginx HTTP limit_req module — limit_req_dry_run and status variable](https://nginx.org/en/docs/http/ngx_http_limit_req_module.html)
- [Nginx HTTP limit_conn module — limit_conn_dry_run and status variable](https://nginx.org/en/docs/http/ngx_http_limit_conn_module.html)
- [Nginx Stream limit_conn module — limit_conn_dry_run](https://nginx.org/en/docs/stream/ngx_stream_limit_conn_module.html)
- [Nginx HTTP log module — log_format and access_log](https://nginx.org/en/docs/http/ngx_http_log_module.html)
- [Nginx Stream log module — log_format and access_log](https://nginx.org/en/docs/stream/ngx_stream_log_module.html)
- [Nginx Real IP module — trusted proxy configuration](https://nginx.org/en/docs/http/ngx_http_realip_module.html)
- [Nginx Rate Limiting — official NGINX Community Blog](https://blog.nginx.org/blog/rate-limiting-nginx)

