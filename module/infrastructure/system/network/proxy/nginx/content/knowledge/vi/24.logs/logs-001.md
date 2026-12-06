# Vai trò của access_log và error_log trong điều tra yêu cầu

## 1. Vì sao cần đọc cả access log và error log?

Trong chương **Nhật ký** của module **NETWORK_PROXY_NGINX**, người học thực hành cấu hình Nginx làm web server và reverse proxy với virtual host, location, upstream, cân bằng tải và TLS/HTTPS. Phạm vi module còn mở rộng sang cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước các backend.

Khi một request gặp lỗi hoặc phản hồi chậm, Nginx cung cấp hai nguồn log quan trọng:

- **Access log** ghi lại request sau khi quá trình xử lý kết thúc: client, URI, status, số byte, thời gian xử lý và thông tin upstream nếu được đưa vào log format.
- **Error log** ghi các thông báo về lỗi và sự kiện trong quá trình Nginx xử lý request, đọc file, thiết lập kết nối, giao tiếp với upstream hoặc nạp cấu hình.

Hai nguồn log trả lời hai nhóm câu hỏi khác nhau. Access log giúp xác định request nào bị ảnh hưởng và kết quả cuối cùng; error log giúp tìm nguyên nhân kỹ thuật như file không tồn tại, permission bị từ chối, upstream từ chối kết nối, timeout hoặc lỗi TLS.

Ví dụ, access log cho thấy request trả 502 và upstream là 127.0.0.1:9000. Error log có thể ghi connect() failed (111: Connection refused) while connecting to upstream. Khi ghép hai dấu vết theo thời điểm, URI, client và upstream, người vận hành có thể xác định backend không nhận kết nối thay vì nhầm lỗi đó với lỗi trình duyệt hoặc file tĩnh.

Sau bài này, bạn có thể:

1. Phân biệt mục đích và nội dung của access log với error log.
2. Hiểu context và cách kế thừa của access_log, log_format và error_log.
3. Tạo log format phù hợp cho web server và reverse proxy.
4. Sử dụng các biến request, connection, status và timing.
5. Đọc các biến upstream để phân tích backend và retry.
6. Chọn mức error log phù hợp với môi trường.
7. Dùng buffering, conditional logging và syslog khi cần.
8. Bảo vệ log khỏi lộ bí mật, log injection và đầy filesystem.
9. Ghép access log, error log và log ứng dụng trong một quy trình điều tra.
10. Thực hành chẩn đoán request thành công, chậm, 404 và 502 bằng Nginx cùng Python.

## 2. Hai loại log trả lời hai câu hỏi khác nhau

### 2.1. Access log: request kết thúc như thế nào?

Access log ghi nhận request ở thời điểm Nginx hoàn tất xử lý request. Các trường thường được ghi:

- Thời gian request được ghi log.
- Địa chỉ client và username nếu có xác thực.
- Method, URI, protocol.
- HTTP status trả về client.
- Số byte gửi đi.
- Thời gian xử lý request.
- Địa chỉ và status của upstream.
- Thời gian kết nối và nhận response từ upstream.
- Request ID hoặc số thứ tự connection để hỗ trợ tương quan.

Ví dụ một dòng log có thể cho biết GET /api/orders trả 200, mất 0,145 giây, được xử lý bởi upstream 10.0.0.12:9000.

Access log không tự giải thích vì sao request thất bại. Nó ghi kết quả và các biến được cấu hình trong log_format.

### 2.2. Error log: Nginx gặp vấn đề gì khi xử lý?

Error log ghi các thông báo như:

- open() failed (2: No such file or directory) khi Nginx không mở được file.
- permission denied khi process không có quyền truy cập.
- connect() failed (111: Connection refused) khi upstream từ chối kết nối.
- upstream timed out khi thao tác với backend vượt timeout.
- Lỗi handshake hoặc xác minh TLS.
- Cảnh báo cấu hình, giới hạn tài nguyên hoặc hoạt động worker.

Error log không phải access log thứ hai. Một request thành công thường không tạo error log ở mức mặc định error; một request thất bại có thể tạo cả access log và error log.

### 2.3. So sánh nhanh

| Tiêu chí | Access log | Error log |
| --- | --- | --- |
| Mục tiêu | Ghi kết quả của từng request | Ghi lỗi và sự kiện xử lý |
| Cách định dạng | log_format do người vận hành định nghĩa | Nginx tạo thông điệp theo định dạng nội bộ |
| Nội dung chính | Client, request, status, bytes, timing, upstream | Lỗi file, socket, TLS, upstream, cấu hình và worker |
| Điều kiện ghi | access_log được bật ở context phù hợp | Phụ thuộc mức error_log và sự kiện phát sinh |
| Dùng để trả lời | Request nào, status nào, mất bao lâu? | Nginx thất bại ở bước nào và vì sao? |
| Nguồn dữ liệu bổ sung | Backend/application log, metrics | OS log, systemd, kernel, backend error log |

### 2.4. Một request có thể xuất hiện ở nhiều location context

Nginx ghi access log trong context của location nơi xử lý request kết thúc. Nếu request có internal redirect, location cuối cùng có thể khác location ban đầu.

Ví dụ, request đi qua một location rồi được chuyển nội bộ tới trang lỗi hoặc file index. Khi điều tra, hãy xem cả rewrite, try_files, error_page và internal redirect thay vì chỉ nhìn location ban đầu.

## 3. access_log và log_format

### 3.1. Cú pháp và context

log_format định nghĩa tên format và các biến được ghi. Directive này chỉ được đặt trong context http.

```nginx
http {
    log_format main
        '$remote_addr - $remote_user [$time_local] '
        '"$request" $status $body_bytes_sent '
        '"$http_referer" "$http_user_agent"';

    access_log /var/log/nginx/access.log main;
}
```

access_log chọn đường dẫn, format và các tùy chọn ghi log. Directive có thể đặt trong http, server, location, if in location và limit_except.

Nếu không chỉ định format, Nginx sử dụng format dựng sẵn combined. Format này gần giống ví dụ trên và có $request, $http_referer, $http_user_agent.

### 3.2. Access log mặc định combined

Format dựng sẵn combined có dạng:

```text
$remote_addr - $remote_user [$time_local] "$request" $status
$body_bytes_sent "$http_referer" "$http_user_agent"
```

Ví dụ dòng log:

```text
203.0.113.20 - alice [06/Dec/2026:09:15:21 +0000]
"GET /products?id=42 HTTP/1.1" 200 1824
"https://shop.example.test/" "Mozilla/5.0 ..."
```

Format này hữu ích để bắt đầu nhưng cần đánh giá dữ liệu trước khi dùng rộng rãi. $request chứa request line, bao gồm URI và query string. Query string đôi khi mang access token, mã reset password, email hoặc dữ liệu cá nhân. $http_referer cũng có thể chứa URL và query string từ trang trước.

### 3.3. Các biến request thường dùng

| Biến | Ý nghĩa |
| --- | --- |
| $remote_addr | Địa chỉ client mà Nginx xác định |
| $remote_user | Username nếu request được xác thực bằng HTTP Basic |
| $request_method | HTTP method như GET, POST, PUT |
| $request_uri | URI gốc của request, gồm query string |
| $uri | URI hiện tại đã chuẩn hóa, không gồm query string |
| $args | Query string hiện tại |
| $server_name | Server name xử lý request |
| $host | Host được Nginx xác định từ request line/Host |
| $status | HTTP status cuối cùng trả cho client |
| $request_length | Tổng độ dài request line, headers và body |
| $body_bytes_sent | Số byte response body gửi tới client |
| $bytes_sent | Tổng số byte gửi tới client, gồm headers |
| $request_time | Thời gian xử lý request tính bằng giây, độ phân giải mili giây |
| $connection | Số thứ tự connection |
| $connection_requests | Số request đã đi qua connection hiện tại |

$request_time được tính từ lúc Nginx đọc byte đầu tiên của request từ client đến lúc ghi log sau khi gửi byte cuối cùng của response cho client. Vì vậy, nó có thể bao gồm thời gian client gửi request chậm, thời gian chờ upstream và thời gian truyền response.

### 3.4. $uri, $request_uri và $args khác nhau

Ví dụ request:

```http
GET /download/report.csv?token=secret123&format=csv HTTP/1.1
```

Các biến:

- $request_uri: /download/report.csv?token=secret123&format=csv
- $uri: /download/report.csv
- $args: token=secret123&format=csv

Nếu mục tiêu là ghi path để điều tra route, $uri thường phù hợp hơn. Không ghi $args hoặc $request_uri một cách mặc định nếu query string có thể chứa bí mật.

$uri có thể thay đổi trong quá trình xử lý internal redirect; $request_uri giữ URI gốc mà client gửi. Chọn biến theo câu hỏi điều tra cần trả lời.

### 3.5. Log format có cấu trúc JSON

Có thể tạo log JSON để collector và dashboard phân tích ổn định:

```nginx
http {
    log_format request_json escape=json
        '{"time":"$time_iso8601",'
        '"request_id":"$request_id",'
        '"client":"$remote_addr",'
        '"method":"$request_method",'
        '"uri":"$uri",'
        '"status":$status,'
        '"bytes":$body_bytes_sent,'
        '"request_time":$request_time,'
        '"connection":"$connection",'
        '"connection_requests":"$connection_requests"}';

    access_log /var/log/nginx/access.json request_json;
}
```

escape=json escape các ký tự đặc biệt trong biến để giá trị không phá vỡ cú pháp JSON. Tham số này có từ Nginx 1.11.8. Nó không tự loại bỏ dữ liệu nhạy cảm; người thiết kế format vẫn phải chọn trường phù hợp.

Trong ví dụ, uri dùng $uri nên query string không được ghi. Không thêm $http_authorization, $http_cookie, $args, request body hoặc các header chứa token vào format chung.

### 3.6. Request ID để ghép log giữa Nginx và backend

Nginx cung cấp biến $request_id để tạo định danh cho request. Có thể ghi ID này trong access log và chuyển tới backend:

```nginx
location /api/ {
    proxy_pass http://api_backend;

    proxy_set_header X-Request-ID $request_id;
}
```

Ứng dụng backend nên ghi cùng X-Request-ID trong log của nó. Nhờ đó, người vận hành có thể tìm một request qua Nginx và nhiều service phía sau.

Không tin request ID do client tự gửi nếu chưa có chính sách kiểm tra. Có thể để Nginx tạo ID mới hoặc chỉ chấp nhận ID từ một proxy tin cậy đã xác thực. Error log mặc định không tự chèn $request_id vào mỗi dòng; khi ghép error log, dùng timestamp, client, server, URI/upstream và ngữ cảnh lỗi, hoặc correlation ID nếu tầng ứng dụng/collector có cơ chế tương ứng.

### 3.7. Nhiều access log cho nhiều mục đích

Một request có thể được ghi vào nhiều file hoặc đích log:

```nginx
http {
    log_format main '$remote_addr "$request" $status $request_time';
    log_format audit '$time_iso8601 user=$remote_user '
                     'method=$request_method uri=$uri status=$status';

    server {
        access_log /var/log/nginx/access.log main;
        access_log /var/log/nginx/admin-audit.log audit;
    }
}
```

Ví dụ trên ghi một access log tổng quát và một log audit riêng. Chỉ thêm trường định danh hoặc đường dẫn vào audit log nếu thật sự cần và được phép theo chính sách dữ liệu.

### 3.8. Kế thừa access_log và access_log off

Nếu context hiện tại không khai báo access_log, Nginx kế thừa cấu hình từ cấp cha. Nếu khai báo một hoặc nhiều access_log tại context con, cấu hình ở cấp cha không còn được kế thừa theo cách thông thường.

access_log off hủy các access log directive ở cấp hiện tại. Không tắt log rộng cho cả server chỉ để giảm dung lượng; nếu cần loại health check có tần suất cao, hãy dùng conditional logging có phạm vi hẹp và giữ log cho các request cần điều tra.

## 4. Đọc timing và thông tin upstream

### 4.1. Các biến upstream quan trọng

Khi Nginx proxy request tới backend, có thể ghi các biến:

| Biến | Ý nghĩa |
| --- | --- |
| $upstream_addr | IP:port hoặc UNIX socket của upstream được chọn |
| $upstream_status | HTTP status nhận từ upstream |
| $upstream_connect_time | Thời gian thiết lập kết nối tới upstream; nếu dùng TLS upstream, gồm thời gian handshake |
| $upstream_header_time | Thời gian tới khi nhận response headers từ upstream |
| $upstream_response_time | Thời gian nhận response từ upstream |
| $upstream_response_length | Độ dài response nhận từ upstream |
| $upstream_bytes_sent | Số byte Nginx gửi tới upstream |
| $upstream_bytes_received | Số byte Nginx nhận từ upstream |
| $upstream_cache_status | Trạng thái truy cập response cache như HIT, MISS, BYPASS, EXPIRED |

Các biến timing thường có đơn vị giây và độ phân giải mili giây. Khi không có upstream tương ứng, giá trị có thể là dấu gạch ngang -.

### 4.2. Phân biệt request_time và upstream_response_time

- $request_time đo toàn bộ thời gian xử lý ở góc nhìn Nginx, từ byte đầu tiên nhận từ client đến lúc response được gửi xong.
- $upstream_connect_time đo thời gian thiết lập kết nối upstream.
- $upstream_header_time đo thời gian tới response headers.
- $upstream_response_time đo thời gian nhận response từ upstream.

Ví dụ:

```text
request_time=0.850
upstream_connect_time=0.003
upstream_header_time=0.120
upstream_response_time=0.420
```

Có thể thấy upstream kết nối nhanh, bắt đầu trả header sau 120 ms và hoàn tất response sau 420 ms; tổng request mất 850 ms. Phần chênh lệch có thể đến từ client upload, Nginx xử lý, truyền response hoặc các khoảng chờ khác. Không kết luận backend chậm chỉ từ $request_time.

### 4.3. So sánh status client và upstream

$status là status cuối cùng Nginx trả cho client. $upstream_status là status code nhận từ upstream.

Ví dụ:

| $status | $upstream_status | Cách hiểu có thể có |
| --- | --- | --- |
| 200 | 200 | Backend trả thành công và Nginx trả 200 |
| 502 | 502 | Upstream không thể xử lý hoặc Nginx không nhận được response hợp lệ |
| 504 | 504 | Nginx timeout khi giao tiếp với upstream |
| 200 | 404 | Nginx có thể đã xử lý response 404 theo error_page/internal redirect hoặc cấu hình khác |
| 404 | - | Request có thể bị Nginx xử lý cục bộ, không gọi upstream |

Cần đọc cấu hình proxy_intercept_errors, error_page, cache và internal redirect trước khi kết luận status khác nhau là bất thường.

### 4.4. Một request có thể thử nhiều upstream

Nếu Nginx retry qua nhiều upstream server, các biến $upstream_addr, $upstream_status và timing có thể chứa nhiều giá trị. Nhiều lần thử trong cùng upstream group được phân cách bằng dấu phẩy; chuyển qua các upstream group khác nhau do internal redirect có thể dùng dấu hai chấm.

Ví dụ minh họa:

```text
upstream_addr=10.0.0.11:9000, 10.0.0.12:9000
upstream_status=502, 200
upstream_connect_time=0.001, 0.002
upstream_response_time=0.010, 0.095
```

Điều này có thể cho thấy lần đầu thất bại và lần sau thành công. Không chỉ đọc status cuối cùng; hãy xem toàn bộ chuỗi địa chỉ, status và thời gian để phát hiện retry hoặc backend không ổn định.

### 4.5. Format reverse proxy phục vụ điều tra

Ví dụ log JSON cho ứng dụng phía sau Nginx:

```nginx
http {
    log_format proxy_diag escape=json
        '{"time":"$time_iso8601",'
        '"request_id":"$request_id",'
        '"client":"$remote_addr",'
        '"host":"$host",'
        '"method":"$request_method",'
        '"uri":"$uri",'
        '"status":$status,'
        '"bytes":$body_bytes_sent,'
        '"request_time":$request_time,'
        '"upstream_addr":"$upstream_addr",'
        '"upstream_status":"$upstream_status",'
        '"upstream_connect_time":"$upstream_connect_time",'
        '"upstream_header_time":"$upstream_header_time",'
        '"upstream_response_time":"$upstream_response_time",'
        '"cache":"$upstream_cache_status"}';

    access_log /var/log/nginx/proxy-diag.json proxy_diag;
}
```

Format này giúp phân biệt lỗi kết nối, lỗi status backend và độ trễ upstream. Không thêm query string, cookie hoặc Authorization nếu không có nhu cầu đã được đánh giá.

## 5. error_log và mức độ ghi

### 5.1. Cú pháp và context

error_log chọn đích ghi và mức log:

```nginx
error_log /var/log/nginx/error.log warn;
```

Directive có thể đặt trong context main, http, server, location và các context mail, stream nếu module tương ứng được dùng. Có thể khai báo nhiều error log ở cùng cấp để gửi thông báo tới nhiều đích.

Các đích thường dùng:

- Đường dẫn file log.
- stderr để ghi vào standard error, thường hữu ích trong container.
- syslog: để gửi tới syslog server hoặc socket.
- memory: để ghi vào cyclic memory buffer phục vụ debug trong các tình huống phù hợp.

### 5.2. Các mức error log

Nginx hỗ trợ các mức:

| Level | Ý nghĩa khái quát |
| --- | --- |
| debug | Thông tin chẩn đoán rất chi tiết |
| info | Thông tin vận hành |
| notice | Sự kiện đáng chú ý |
| warn | Cảnh báo |
| error | Lỗi |
| crit | Lỗi nghiêm trọng |
| alert | Cần hành động ngay |
| emerg | Tình trạng khẩn cấp |

Các mức được sắp theo thứ tự tăng dần về độ nghiêm trọng. Nếu đặt warn, Nginx ghi warn và các mức nghiêm trọng hơn như error, crit, alert, emerg.

Mặc định là error. Ví dụ:

```nginx
error_log /var/log/nginx/error.log error;
```

### 5.3. Chọn level theo môi trường

| Môi trường | Gợi ý | Lý do |
| --- | --- | --- |
| Production thông thường | error hoặc warn theo yêu cầu vận hành | Giữ lại lỗi/cảnh báo cần xử lý |
| Staging | info trong thời gian kiểm thử | Có thêm ngữ cảnh để tìm lỗi |
| Điều tra có kiểm soát | debug cho client/địa chỉ được chọn nếu build hỗ trợ | Thu thập chi tiết sâu |
| Sau khi điều tra | Trả về level bình thường | Tránh log quá nhiều và lộ dữ liệu |

Debug logging cần Nginx được build với --with-debug. Không để debug bật rộng trong production kéo dài vì log rất lớn, có thể tăng I/O, ảnh hưởng hiệu năng và chứa nhiều thông tin nội bộ.

### 5.4. Debug có chọn lọc

Khi Nginx được build với --with-debug, có thể dùng debug_connection trong context events để bật debug cho địa chỉ cụ thể:

```nginx
events {
    debug_connection 192.0.2.10;
    debug_connection 127.0.0.1;
}

http {
    error_log /var/log/nginx/debug.log debug;
}
```

Địa chỉ là ví dụ. Chỉ bật cho nguồn thử nghiệm hoặc máy được kiểm soát, trong khoảng thời gian ngắn. Kiểm tra nginx -V để xác nhận build option.

### 5.5. Error log không có log_format tùy biến như access log

log_format chỉ áp dụng cho access log. Error log do Nginx tạo với nội dung và cấu trúc riêng, không thể thêm $request_time hoặc $upstream_response_time bằng log_format.

Muốn ghép thông tin timing và thông tin lỗi, hãy dùng access log có $request_id, $upstream_* và ghép với error log qua thời điểm, client, URI, server và thông tin upstream. Chuyển $request_id tới backend để ghép tiếp với application log.

## 6. Đọc error log theo loại sự cố

### 6.1. File không tồn tại

Ví dụ:

```text
open() "/srv/www/site/assets/app.css" failed (2: No such file or directory)
```

Cách điều tra:

1. Kiểm tra root/alias và đường dẫn filesystem sau khi Nginx ánh xạ URI.
2. Kiểm tra file có thực sự được deploy không.
3. Kiểm tra phân biệt chữ hoa/chữ thường trên filesystem.
4. So sánh access log để biết request nào trả 404.
5. Kiểm tra try_files, index, rewrite và internal redirect.

### 6.2. Permission denied

Ví dụ:

```text
open() "/srv/www/site/private/report.pdf" failed (13: Permission denied)
```

Kiểm tra quyền đọc file và quyền traverse trên tất cả thư mục cha. Xác định user/group worker, ACL, SELinux/AppArmor và mount policy. Không sửa bằng chmod -R 777; cấp quyền tối thiểu đúng cho worker.

### 6.3. Connection refused

Ví dụ:

```text
connect() failed (111: Connection refused) while connecting to upstream
```

Nginx đã thử mở kết nối nhưng peer không nhận ở địa chỉ/port đó. Kiểm tra:

- Backend process có đang chạy không.
- Backend có listen đúng địa chỉ và port không.
- proxy_pass/upstream có đúng host và port không.
- Backend có bind loopback trong khi Nginx chạy ở container/host khác không.
- Firewall hoặc network namespace có chặn đường kết nối không.

Access log thường cho thấy request nhận 502 và $upstream_addr chỉ ra peer được chọn.

### 6.4. Upstream timed out

Ví dụ:

```text
upstream timed out (110: Connection timed out) while reading response header from upstream
```

Cụm while reading response header cho biết Nginx đã kết nối nhưng không nhận response header trong thời gian cho phép. Kiểm tra backend latency, thread pool, database, dependency, proxy_read_timeout và tình trạng network.

Đừng chỉ tăng timeout. Trước tiên xem $upstream_connect_time, $upstream_header_time, $upstream_response_time và log ứng dụng để xác định backend đang chậm ở bước nào.

### 6.5. Lỗi TLS tới upstream

Các lỗi handshake, certificate hoặc SNI có thể xuất hiện trong error log. Kiểm tra:

- Backend có phục vụ TLS trên đúng port không.
- Certificate chain có đầy đủ và còn hạn không.
- Nginx có tin CA phù hợp khi bật verify không.
- SNI có đúng hostname backend không.
- Phiên bản TLS/cipher có tương thích không.
- proxy_ssl_server_name, proxy_ssl_name, proxy_ssl_verify và proxy_ssl_trusted_certificate có đúng chính sách không.

Không tắt xác minh certificate chỉ để làm request chạy được trong production.

### 6.6. Lỗi cấu hình và reload

Nếu nginx -t báo lỗi, kiểm tra tên directive, context, dấu chấm phẩy, ngoặc block, đường dẫn file và module đã được build/load. Nếu reload thất bại, xem error log của master process và kiểm tra worker cũ có còn phục vụ traffic hay không.

## 7. Quy trình điều tra request chậm hoặc lỗi

### 7.1. Bắt đầu từ triệu chứng và khoảng thời gian

Ghi lại:

- Thời gian xảy ra, kèm timezone.
- Host, method, URI path và status.
- Client hoặc request ID nếu có.
- Tần suất và phạm vi ảnh hưởng.
- Có xảy ra ở một upstream hay tất cả backend không.

Dùng cùng khoảng thời gian ở access log, error log, backend log và monitoring. Đồng bộ thời gian giữa các máy bằng NTP hoặc dịch vụ đồng bộ thời gian tương đương.

### 7.2. Tìm request trong access log

Bắt đầu bằng status, URI, request ID hoặc thời gian. Xem:

- $status: kết quả cuối cùng client nhận.
- $request_time: thời gian tổng ở Nginx.
- $upstream_addr: backend được chọn.
- $upstream_status: status backend.
- $upstream_connect_time: thời gian thiết lập kết nối.
- $upstream_header_time: thời gian tới response header.
- $upstream_response_time: thời gian nhận response.

Nếu $request_time cao nhưng $upstream_response_time thấp, xem thời gian upload từ client, truyền response, buffering và network client. Nếu upstream timings cao, điều tra backend/network.

### 7.3. Đối chiếu error log

Dùng thời gian, client, server, URI và upstream để tìm lỗi tương ứng. Một số mẫu:

| Access log | Error log có thể gặp | Hướng điều tra |
| --- | --- | --- |
| 404, upstream - | open() failed ... No such file | root/alias, file deploy, try_files |
| 403 | Permission denied | owner/group, ACL, SELinux/AppArmor |
| 502 | connect() failed ... Connection refused | backend listener, port, network |
| 502 | upstream prematurely closed connection | backend crash, đóng socket sớm, response không hợp lệ |
| 504 | upstream timed out | backend latency, dependency, timeout |
| 495/496 hoặc lỗi TLS liên quan | SSL/certificate handshake error | client certificate, CA, SNI, TLS policy |

Status cụ thể có thể thay đổi theo cấu hình error_page, proxy_intercept_errors, TLS và phiên bản. Hãy dùng error log làm bằng chứng nguyên nhân, không chỉ dựa trên bảng ví dụ.

### 7.4. Kiểm tra backend và hạ tầng

Nếu log chỉ ra upstream:

1. Kiểm tra health và tài nguyên CPU/RAM của backend.
2. Xem application log bằng request ID.
3. Kiểm tra database/dependency latency.
4. Kiểm tra số kết nối, queue, worker/thread pool.
5. Kiểm tra network, DNS, firewall và TLS.
6. So sánh các upstream server để tìm một peer lỗi riêng.
7. Kiểm tra Nginx retry và load balancing để xác định request có được thử lại không.

### 7.5. Ghi nhận kết luận có bằng chứng

Một kết luận tốt gồm:

- Request hoặc nhóm request bị ảnh hưởng.
- Status và timing trong access log.
- Dòng error log tương ứng.
- Upstream/server được chọn.
- Bằng chứng từ application log hoặc metrics.
- Nguyên nhân gốc và thay đổi khắc phục.
- Cách xác nhận sau khắc phục.

Không kết luận backend chậm chỉ vì request_time cao; hãy xác định khoảng thời gian nằm ở client, Nginx, network hay upstream.

## 8. Buffering, conditional logging và syslog

### 8.1. Buffer access log

Mặc định Nginx có thể ghi log theo từng dòng. Với tải cao, có thể dùng buffer để giảm số lần ghi:

```nginx
access_log /var/log/nginx/access.json request_json
    buffer=32k flush=5s;
```

Khi buffering bật, dữ liệu được ghi khi buffer đầy, quá thời gian flush, worker reopen log hoặc worker shutdown. Buffer giúp giảm thao tác I/O nhỏ, nhưng log có thể chưa xuất hiện ngay trên file cho đến khi flush.

Kích thước buffer phải phù hợp với giới hạn ghi atomic của filesystem. Không dùng buffer quá lớn mà không đo memory/I/O và nhu cầu độ trễ quan sát log.

### 8.2. Gzip access log

Có thể nén log đã buffer:

```nginx
access_log /var/log/nginx/access.json.gz request_json
    gzip=1 buffer=32k flush=5m;
```

Nginx nén các block log trước khi ghi. Cần build có zlib. Mức gzip từ 1 tới 9; mức cao hơn thường tốn CPU hơn. Hãy cân bằng dung lượng lưu trữ, CPU và độ trễ log.

### 8.3. Conditional logging

access_log hỗ trợ tham số if=condition. Request không được ghi nếu condition đánh giá thành 0 hoặc chuỗi rỗng.

Ví dụ loại một endpoint health check khỏi access log tổng:

```nginx
http {
    map $uri $loggable {
        /health 0;
        default 1;
    }

    log_format main '$remote_addr "$request_method $uri" '
                    '$status $request_time';

    access_log /var/log/nginx/access.log main if=$loggable;
}
```

Chỉ bỏ các request có tần suất lớn và giá trị điều tra thấp khi đã có cách giám sát health check khác. Không loại toàn bộ 2xx/3xx hoặc request từ monitoring khỏi mọi log nếu cần audit và điều tra sự cố.

### 8.4. Gửi log tới syslog

Nginx hỗ trợ ghi access/error log tới syslog:

```nginx
access_log syslog:server=127.0.0.1:514,facility=local7,tag=nginx request_json;
error_log syslog:server=127.0.0.1:514 warn;
```

Địa chỉ trên là ví dụ collector cục bộ. Với collector từ xa, thiết kế transport có xác thực và mã hóa phù hợp. Syslog UDP mặc định không cung cấp bảo đảm delivery hoặc bảo mật transport; nếu yêu cầu tin cậy cao, chọn socket local hoặc hệ thống collector có transport an toàn.

### 8.5. Tổ chức file access và error log

Có thể tách log theo virtual host hoặc workload:

```nginx
server {
    access_log /var/log/nginx/shop-access.log proxy_diag;
    error_log  /var/log/nginx/shop-error.log warn;
}
```

Tách file giúp nhóm vận hành lọc theo dịch vụ và đặt retention khác nhau. Tuy nhiên, quá nhiều file log cũng làm tăng số file descriptor, thao tác rotation và công việc quản lý. Chọn cách phân chia dựa trên nhu cầu điều tra và collector.

## 9. Bảo vệ log và dữ liệu nhạy cảm

### 9.1. Không ghi bí mật vào access log

Không thêm các trường sau vào format mặc định nếu chưa có đánh giá:

- $http_authorization: có thể chứa Basic credentials hoặc bearer token.
- $http_cookie: có thể chứa session ID.
- $args: chứa query string.
- $request_uri hoặc $request: có thể chứa token trong URL.
- Request body: có thể chứa password, dữ liệu cá nhân hoặc thông tin thanh toán.
- Header tùy chỉnh chứa API key hoặc secret.
- $http_referer: có thể chứa URL và query string của trang trước.

Nếu cần theo dõi một session, dùng định danh đã được hash hoặc pseudonymize theo chính sách thay vì ghi session ID thô.

### 9.2. Log injection

Dữ liệu do client gửi có thể chứa ký tự xuống dòng hoặc delimiter nhằm làm log khó đọc hoặc giả mạo entry. Dùng format có cấu trúc và escaping đúng:

```nginx
log_format safe_json escape=json
    '{"uri":"$uri","agent":"$http_user_agent","status":$status}';
```

escape=json escape ký tự không hợp lệ trong JSON string. Không dùng escape=none cho dữ liệu client không tin cậy. Giới hạn độ dài các trường do ứng dụng tự log và sanitize CR/LF, delimiter ở tầng ứng dụng/collector.

### 9.3. Quyền filesystem và vị trí log

Log không được đặt trong web root hoặc thư mục có thể tải trực tiếp. Trên Linux, có thể dùng thư mục riêng và quyền tối thiểu:

```bash
sudo install -d -o root -g adm -m 0750 /var/log/nginx
sudo touch /var/log/nginx/access.log
sudo chown root:adm /var/log/nginx/access.log
sudo chmod 0640 /var/log/nginx/access.log
```

Ví dụ giả định nhóm vận hành đọc log là adm và master process có quyền mở file. Điều chỉnh owner/group theo cách Nginx chạy trên hệ thống thực tế. Không dùng chmod 777.

### 9.4. Rotation và reopen

Log cần được rotate để tránh đầy filesystem. Sau khi logrotate đổi tên hoặc tạo file mới, gửi tín hiệu reopen để Nginx mở lại file:

```bash
sudo nginx -s reopen
```

Hoặc gửi USR1 tới master process theo quy trình service. Nếu không reopen, Nginx có thể tiếp tục ghi vào file descriptor của file cũ đã đổi tên.

Ví dụ logrotate:

```text
/var/log/nginx/*.log {
    daily
    rotate 14
    missingok
    notifempty
    compress
    delaycompress
    sharedscripts
    postrotate
        /usr/sbin/nginx -s reopen
    endscript
}
```

Đường dẫn binary, PID và thời gian retention phải khớp môi trường. rotate 14 chỉ là ví dụ; retention thực tế theo yêu cầu pháp lý, hợp đồng và chính sách tổ chức.

### 9.5. Centralized logging và retention

Với nhiều Nginx instance, gửi log tới collector tập trung giúp tìm kiếm, tương quan và cảnh báo. Cần:

- Bảo vệ transport khi gửi log qua mạng.
- Giới hạn quyền đọc, sửa và xóa log.
- Theo dõi log ngừng ghi hoặc collector mất kết nối.
- Đồng bộ thời gian trên Nginx, backend và collector.
- Lưu retention theo chính sách và xóa đúng hạn.
- Bảo vệ bản sao lưu và dữ liệu đã export.
- Cảnh báo khi disk gần đầy hoặc tốc độ log tăng bất thường.

Log có thể chứa IP, username, URL và thông tin vận hành. Chỉ thu thập dữ liệu cần thiết và bảo vệ theo quy định riêng tư áp dụng.

### 9.6. Access log không thay thế audit log nghiệp vụ

Nginx biết request, client, status và upstream. Nó không nhất thiết biết người dùng đã thay đổi đối tượng nào, quyền nào được cấp hoặc thao tác nghiệp vụ đã commit thành công hay chưa.

Các hành động như tạo/xóa tài khoản, thay role, export dữ liệu, thay cấu hình hoặc dùng quyền khẩn cấp cần audit event ở ứng dụng. Ứng dụng nên ghi actor, action, object, outcome, timestamp và correlation ID, đồng thời tránh ghi password/token/session ID thô.

## 10. Ví dụ cấu hình hoàn chỉnh cho reverse proxy

Ví dụ này kết hợp access log JSON, upstream timing và error log riêng. Thay hostname, địa chỉ backend, certificate và đường dẫn log theo môi trường.

```nginx
worker_processes auto;

error_log /var/log/nginx/error.log warn;

events {
    worker_connections 2048;
}

http {
    log_format proxy_json escape=json
        '{"time":"$time_iso8601",'
        '"request_id":"$request_id",'
        '"client":"$remote_addr",'
        '"host":"$host",'
        '"method":"$request_method",'
        '"uri":"$uri",'
        '"status":$status,'
        '"bytes":$body_bytes_sent,'
        '"request_time":$request_time,'
        '"upstream_addr":"$upstream_addr",'
        '"upstream_status":"$upstream_status",'
        '"upstream_connect_time":"$upstream_connect_time",'
        '"upstream_header_time":"$upstream_header_time",'
        '"upstream_response_time":"$upstream_response_time"}';

    upstream app_backend {
        server 127.0.0.1:9000;
        server 127.0.0.1:9001 backup;
    }

    server {
        listen 443 ssl;
        server_name app.example.test;

        ssl_certificate     /etc/nginx/tls/app/fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/app/privkey.pem;

        access_log /var/log/nginx/app-access.json proxy_json;
        error_log  /var/log/nginx/app-error.log warn;

        location / {
            proxy_pass http://app_backend;

            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_set_header X-Request-ID $request_id;

            proxy_connect_timeout 3s;
            proxy_read_timeout 30s;
        }
    }
}
```

Trước khi reload:

1. Tạo thư mục log và đặt owner/group/mode đúng.
2. Xác nhận upstream đang listen ở đúng địa chỉ/port.
3. Xác nhận certificate và private key tồn tại, có quyền đọc.
4. Kiểm tra module/protocol và directive được hỗ trợ bởi phiên bản Nginx.
5. Chạy nginx -t.
6. Reload theo quy trình triển khai.
7. Gửi request thành công và request lỗi có kiểm soát để kiểm tra cả access log và error log.

## 11. Lab: điều tra request thành công, chậm, 404 và 502

Lab tạo một Python backend trên loopback và một Nginx instance độc lập. Nginx ghi access log JSON và error log. Người học so sánh log của request bình thường, request chậm, file không tồn tại và upstream không nhận kết nối.

Chỉ chạy lab trong Linux cục bộ. Các cổng và đường dẫn đều dành riêng cho lab.

### 11.1. Tạo thư mục

```bash
mkdir -p /tmp/nginx-logs-lab/www/missing
mkdir -p /tmp/nginx-logs-lab/logs
cd /tmp/nginx-logs-lab
```

### 11.2. Tạo Python backend

Tạo file backend.py:

```python
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from time import sleep
from urllib.parse import urlsplit
import json

class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def do_GET(self):
        path = urlsplit(self.path).path

        if path == "/slow":
            sleep(0.4)

        body = json.dumps({
            "path": path,
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "request_id": self.headers.get("X-Request-ID", "")
        }).encode("utf-8")

        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

        print(
            f"path={path} "
            f"request_id={self.headers.get('X-Request-ID', '')}"
        )

    def log_message(self, fmt, *args):
        print(fmt % args)

if __name__ == "__main__":
    server = ThreadingHTTPServer(("127.0.0.1", 19090), Handler)
    print("backend listening on 127.0.0.1:19090")
    server.serve_forever()
```

Backend chỉ bind loopback và không có authentication; chỉ dùng trong lab. Chạy backend ở terminal riêng:

```bash
python3 backend.py
```

### 11.3. Tạo cấu hình Nginx

Tạo file /tmp/nginx-logs-lab/nginx.conf:

```nginx
worker_processes 1;
pid /tmp/nginx-logs-lab/nginx.pid;
error_log /tmp/nginx-logs-lab/logs/error.log info;

events {
    worker_connections 128;
}

http {
    log_format diag escape=json
        '{"time":"$time_iso8601",'
        '"request_id":"$request_id",'
        '"client":"$remote_addr",'
        '"method":"$request_method",'
        '"uri":"$uri",'
        '"status":$status,'
        '"bytes":$body_bytes_sent,'
        '"request_time":$request_time,'
        '"upstream_addr":"$upstream_addr",'
        '"upstream_status":"$upstream_status",'
        '"upstream_connect_time":"$upstream_connect_time",'
        '"upstream_header_time":"$upstream_header_time",'
        '"upstream_response_time":"$upstream_response_time"}';

    access_log /tmp/nginx-logs-lab/logs/access.json diag;

    server {
        listen 127.0.0.1:18090;
        server_name localhost;

        location /app/ {
            proxy_pass http://127.0.0.1:19090/;
            proxy_set_header X-Request-ID $request_id;
        }

        location /broken/ {
            proxy_pass http://127.0.0.1:19091/;
        }

        location /missing/ {
            root /tmp/nginx-logs-lab/www;
        }
    }
}
```

Location /broken/ cố tình proxy tới port 19091 không có backend. Location /missing/ dùng root trỏ tới thư mục không có file thử nghiệm.

### 11.4. Kiểm tra và khởi động Nginx lab

```bash
sudo nginx -t -c /tmp/nginx-logs-lab/nginx.conf
sudo nginx -c /tmp/nginx-logs-lab/nginx.conf
```

Kỳ vọng Nginx xác nhận cấu hình hợp lệ. Nếu user chạy Nginx khác root hoặc thư mục /tmp có quyền riêng, điều chỉnh quyền PID/log phù hợp.

### 11.5. Request thành công

Gửi request:

```bash
curl -i "http://127.0.0.1:18090/app/hello?case=success"
```

Kỳ vọng 200 OK. Kiểm tra access log:

```bash
tail -n 20 /tmp/nginx-logs-lab/logs/access.json
```

Đọc status, request_time, upstream_addr, upstream_status và các timing. Query case=success không được ghi vì format dùng $uri.

### 11.6. Request chậm

Gửi request tới endpoint backend ngủ 0,4 giây:

```bash
curl -i "http://127.0.0.1:18090/app/slow"
```

So sánh $request_time, $upstream_header_time và $upstream_response_time với request thành công. Timing có thể chênh nhau tùy máy và tải; mục tiêu là nhận biết phần thời gian tăng xuất hiện ở upstream.

### 11.7. Request upstream bị từ chối kết nối

Gửi request:

```bash
curl -i "http://127.0.0.1:18090/broken/test"
```

Kỳ vọng 502 Bad Gateway. Đọc error log:

```bash
tail -n 30 /tmp/nginx-logs-lab/logs/error.log
```

Có thể thấy thông báo tương tự connect() failed (111: Connection refused) while connecting to upstream. Đối chiếu access log để xem $status, $upstream_addr và $upstream_status.

### 11.8. Request file không tồn tại

Gửi request:

```bash
curl -i "http://127.0.0.1:18090/missing/not-found.txt"
```

Kỳ vọng 404 Not Found. Error log có thể ghi open() failed (2: No such file or directory) và đường dẫn filesystem mà Nginx đã thử mở.

Đối chiếu URI với root để xác định đường dẫn thực tế. Không nhầm lỗi file tĩnh này với lỗi upstream vì request không đi qua proxy.

### 11.9. Kiểm tra request ID

Xem response JSON từ backend và terminal Python. Cùng một request ID được Nginx gửi qua header X-Request-ID và backend ghi lại. Access log cũng có ID tương ứng.

Dùng ID để tìm request qua Nginx và application log. Error log mặc định không chứa request ID, nên đối chiếu thêm thời gian, URI, client và upstream.

### 11.10. Kiểm tra query string không bị ghi

Gửi một chuỗi đánh dấu không phải bí mật thật:

```bash
curl -i "http://127.0.0.1:18090/app/check?token=LAB_ONLY_MARKER"
grep -n "LAB_ONLY_MARKER" /tmp/nginx-logs-lab/logs/access.json
```

Lệnh grep không nên tìm thấy marker vì log format dùng $uri. Kiểm tra thêm các log collector khác nếu môi trường thật có agent hoặc APM thu thập request URL.

### 11.11. Dừng lab

Dừng instance Nginx:

```bash
sudo nginx -s quit -c /tmp/nginx-logs-lab/nginx.conf
```

Dừng Python server bằng Ctrl+C. Chỉ xóa thư mục lab sau khi chắc chắn đó là dữ liệu thử nghiệm và không còn process sử dụng.

## 12. Bài tập thực hành

### Bài tập A — Chọn loại log

Một request trả 502 và người vận hành cần biết backend nào bị chọn, đồng thời cần biết vì sao kết nối thất bại.

**Đáp án:** Access log cần ghi $status, $upstream_addr, $upstream_status và timing. Error log cần được kiểm tra để tìm nguyên nhân như connection refused hoặc timeout.

### Bài tập B — Phân biệt thời gian

Access log có request_time=1.2, upstream_response_time=0.1.

**Câu hỏi:** Có thể kết luận backend mất 1,2 giây để xử lý không?

**Đáp án:** Không. $request_time bao gồm toàn bộ thời gian từ byte đầu tiên client gửi tới lúc response được gửi xong. Upstream chỉ mất khoảng 0,1 giây theo biến được ghi. Cần kiểm tra upload, truyền response, client và network.

### Bài tập C — Vì sao query token xuất hiện?

Log format dùng $request_uri và access log có URL GET /reset?token=abc...

**Đáp án:** $request_uri bao gồm query string. Dùng $uri nếu chỉ cần path và loại các biến chứa bí mật khỏi format. Nếu dữ liệu đã ghi vào log, xử lý bản log/backup theo quy trình incident và retention.

### Bài tập D — Upstream retry

Log có hai địa chỉ upstream, hai status và hai response time.

**Câu hỏi:** Điều này có thể biểu thị điều gì?

**Đáp án:** Nginx có thể đã thử nhiều upstream server trong cùng request. Đọc chuỗi giá trị theo thứ tự để xác định lần thử nào thất bại và lần nào trả response.

### Bài tập E — Debug không hoạt động

Đã đặt error_log ... debug nhưng không thấy debug detail.

**Đáp án:** Kiểm tra Nginx build có --with-debug. Nếu cần, bật debug_connection cho client cụ thể và chỉ giữ trong thời gian điều tra.

### Bài tập F — Log không xuất hiện ngay

Access log cấu hình buffer=32k flush=5s, nhưng vừa gửi request đã chưa thấy dòng mới trong file.

**Đáp án:** Dữ liệu đang nằm trong buffer. Buffer sẽ được ghi khi đầy, đến thời gian flush, khi worker reopen file hoặc shutdown. Kiểm tra cấu hình flush và collector trước khi kết luận logging bị hỏng.

### Bài tập G — Access log có status 200 nhưng ứng dụng không ghi nhận thao tác

**Đáp án:** Nginx status 200 chỉ thể hiện response cuối cùng trả cho client. Nó không chứng minh thao tác nghiệp vụ đã commit theo mong muốn. Kiểm tra application log, transaction/audit event và kết quả xử lý ở backend.

## 13. Checklist triển khai và điều tra

- [ ] Đã phân biệt access log với error log.
- [ ] log_format được khai báo trong context http.
- [ ] access_log đặt ở đúng context và kế thừa được kiểm tra.
- [ ] Format ghi thời gian, client, method, URI path, status và request timing cần thiết.
- [ ] Reverse proxy log có upstream address, status và timing.
- [ ] Đã hiểu $request_time khác $upstream_response_time.
- [ ] Đã phân biệt $status và $upstream_status.
- [ ] Đã tính đến nhiều upstream attempts và chuỗi giá trị timing.
- [ ] Error log level phù hợp môi trường; debug chỉ bật có kiểm soát.
- [ ] Debug build option --with-debug được xác minh khi cần.
- [ ] Request ID được ghi và chuyển tới backend nếu cần tương quan.
- [ ] Không log Authorization, cookie, password, access token, request body hoặc query string nhạy cảm.
- [ ] Dữ liệu client được escape/sanitize để giảm log injection.
- [ ] Access log buffering/flush phù hợp yêu cầu quan sát và I/O.
- [ ] Conditional logging không loại bỏ sự kiện cần audit.
- [ ] Log directory nằm ngoài web root, có owner/group/mode tối thiểu.
- [ ] Log rotation gửi reopen/USR1 để Nginx mở file mới.
- [ ] Log collector có transport và quyền truy cập phù hợp.
- [ ] Timestamp giữa Nginx, backend và collector được đồng bộ.
- [ ] Có cảnh báo khi log ngừng ghi, collector mất kết nối hoặc disk gần đầy.
- [ ] Application log ghi audit nghiệp vụ mà Nginx không biết được.
- [ ] Đã kiểm tra cấu hình bằng nginx -t và xác minh output bằng request thành công/lỗi.

## 14. Tài liệu tham khảo

- [NGINX ngx_http_log_module](https://nginx.org/en/docs/http/ngx_http_log_module.html) — access_log, log_format, buffering, gzip, conditional logging và biến request.
- [NGINX Core functionality](https://nginx.org/en/docs/ngx_core_module.html) — error_log, level, context, syslog, memory log và debug build.
- [NGINX Upstream Module](https://nginx.org/en/docs/http/ngx_http_upstream_module.html) — các biến $upstream_addr, $upstream_status, $upstream_connect_time, $upstream_header_time và $upstream_response_time.
- [NGINX Logging to syslog](https://nginx.org/en/docs/syslog.html) — cấu hình access/error log tới syslog.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) — dữ liệu cần loại bỏ/che, log injection, bảo vệ, retention và giám sát.

---

### Ghi nhớ

Access log cho biết request nào đã được xử lý, status cuối cùng, thời gian và upstream liên quan. Error log giải thích các lỗi Nginx gặp khi đọc file, thiết lập kết nối, giao tiếp với backend hoặc xử lý cấu hình. Khi điều tra, hãy ghép hai nguồn theo thời gian, client, URI, request ID và upstream thay vì chỉ nhìn một status code.

$request_time là thời gian tổng ở góc nhìn Nginx; $upstream_connect_time, $upstream_header_time và $upstream_response_time giúp xác định thời gian nằm ở chặng backend nào. Chọn log format đủ để trả lời câu hỏi vận hành nhưng không ghi query string, Authorization, cookie, token hoặc request body nhạy cảm. Bảo vệ log files, rotation, collector và retention như một phần của vận hành hệ thống.
