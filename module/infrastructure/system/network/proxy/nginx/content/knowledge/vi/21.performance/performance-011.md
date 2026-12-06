# Ảnh hưởng của log, biểu thức chính quy và cấu hình lặp đến hiệu năng

## 1. Ba nguồn chi phí thường bị bỏ qua

Khi tối ưu Nginx, người vận hành thường tập trung vào worker process, số kết nối, upstream và cache. Tuy nhiên, cấu hình ghi log quá nhiều, nhiều biểu thức chính quy cần kiểm tra hoặc các khối xử lý lặp lại thiếu nhất quán cũng có thể làm tăng CPU, I/O và độ trễ.

Ba nhóm cần xem xét:

- **Logging:** mỗi request có thể tạo một dòng log. Nginx phải lấy biến, định dạng dòng, ghi vào file hoặc chuyển tới syslog. Lưu lượng cao làm tăng lượng byte và số lần ghi.
- **Regex matching:** Nginx có thể kiểm tra biểu thức chính quy khi chọn location hoặc server name. Nhiều regex, thứ tự không hợp lý và pattern phức tạp làm tăng công việc trên đường xử lý request.
- **Cấu hình lặp:** nhiều location hoặc server block gần giống nhau làm cấu hình khó kiểm soát, dễ tạo thêm nhánh match và hành vi không đồng nhất. Dùng include giúp giảm lặp khi quản lý, nhưng bản thân include không tạo ra một vòng xử lý runtime nhanh hơn.

Cần phân biệt chi phí lúc Nginx nạp cấu hình với chi phí trên mỗi request. Nginx đọc và phân tích cấu hình khi khởi động hoặc reload; request sau đó sử dụng các cấu trúc cấu hình đã được tạo. Một file include dài không bị đọc lại cho mỗi request. Ngược lại, access log và regex location có thể được thực thi khi xử lý request.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Ước lượng lượng log phát sinh theo request rate và kích thước dòng log.
2. Chọn log_format, buffering, flush và conditional logging phù hợp.
3. Dùng open_log_file_cache đúng trường hợp và hiểu giới hạn của log path chứa biến.
4. Giải thích thứ tự chọn location và tác động của regex.
5. Dùng exact/prefix location, ^~ và map để tránh các phép so khớp không cần thiết.
6. Tổ chức snippet bằng include mà không làm thay đổi nhầm quy tắc kế thừa directive.
7. Đo CPU, latency, disk I/O và dung lượng log trước/sau khi chỉnh cấu hình.

## 2. Logging tiêu thụ tài nguyên như thế nào?

Access log thường được ghi một lần khi request hoàn tất. Với mỗi dòng log, Nginx có thể phải đánh giá các biến như thời gian, status, URI, upstream address, thời gian upstream, số byte và user agent. Sau đó, dòng log được ghi xuống file hoặc gửi tới hệ thống log bên ngoài.

### 2.1. Ước lượng dung lượng log

Có thể ước lượng nhanh:

```text
log bytes per second
≈ requests per second × average log line bytes

log bytes per day
≈ requests per second × average log line bytes × 86,400
```

Ví dụ hệ thống xử lý 2.000 request/giây và mỗi dòng log trung bình 600 byte:

- 2.000 × 600 = 1.200.000 byte/giây, xấp xỉ 1,2 MB/giây.
- 1,2 MB/giây × 86.400 giây ≈ 103,7 GB/ngày theo đơn vị thập phân.

Đây là lượng dữ liệu log thô, chưa tính rotation, nén, filesystem overhead và thời điểm lưu lượng cao điểm. Ví dụ cho thấy một format dài có thể tạo ra hàng trăm GB log mỗi ngày.

Trước khi thêm biến vào log, hãy xác định câu hỏi vận hành cần trả lời. Nếu cần đo độ trễ upstream, log `$upstream_response_time`; nếu cần điều tra request lớn, log `$request_length`. Không thêm toàn bộ header hoặc body chỉ vì có thể làm được.

### 2.2. Chọn log_format đủ dùng

log_format chỉ được khai báo trong context http. Ví dụ một format gọn để theo dõi proxy:

```nginx
http {
    log_format edge
        '$time_iso8601 status=$status '
        'method=$request_method uri=$uri '
        'request_time=$request_time '
        'upstream=$upstream_addr '
        'upstream_time=$upstream_response_time '
        'bytes=$body_bytes_sent';

    access_log /var/log/nginx/access.log edge;
}
```

Các biến thường hữu ích:

| Biến | Ý nghĩa |
|---|---|
| `$status` | HTTP status Nginx trả về |
| `$request_method` | Phương thức HTTP |
| `$uri` | URI chuẩn hóa hiện tại, không gồm query string |
| `$request_length` | Kích thước request line, header và body |
| `$body_bytes_sent` | Số byte response body gửi tới client |
| `$request_time` | Thời gian từ lúc nhận byte đầu tiên đến khi ghi log sau khi gửi xong response |
| `$upstream_addr` | Địa chỉ upstream được sử dụng |
| `$upstream_status` | Status nhận từ upstream |
| `$upstream_response_time` | Thời gian phản hồi từ upstream |
| `$connection` | Số thứ tự kết nối |
| `$connection_requests` | Số request đã đi qua kết nối hiện tại |

`$request` chứa request line và query string. Query string đôi khi mang token, mã reset hoặc dữ liệu riêng tư; nếu không cần điều tra query, log `$uri` và các trường được chọn thay vì log toàn bộ `$request`.

Có thể dùng escape=json để tạo log JSON hợp lệ:

```nginx
log_format edge_json escape=json
    '{"time":"$time_iso8601",'
    '"status":"$status",'
    '"method":"$request_method",'
    '"uri":"$uri",'
    '"request_time":"$request_time",'
    '"upstream_time":"$upstream_response_time",'
    '"bytes":"$body_bytes_sent"}';

access_log /var/log/nginx/access.json edge_json;
```

Không ghi Authorization, cookie, mật khẩu, session ID hoặc request body nhạy cảm vào log. Format JSON giúp hệ thống phân tích log đọc dữ liệu có cấu trúc, nhưng không tự làm log an toàn hoặc giảm dung lượng.

### 2.3. Error log và mức độ chi tiết

error_log dùng để ghi lỗi và thông tin chẩn đoán. Mức độ thường gặp gồm error, warn, notice, info, debug; mức được chọn bao gồm mức đó và các mức nghiêm trọng hơn.

```nginx
error_log /var/log/nginx/error.log warn;
```

Không bật debug logging liên tục trên hệ thống tải cao. Debug tạo nhiều dữ liệu và có thể làm thay đổi đặc tính hiệu năng đang điều tra. Debug log còn yêu cầu Nginx được build với hỗ trợ debug; kiểm tra nginx -V trước khi cấu hình. Khi cần, giới hạn phạm vi và thời gian điều tra rồi quay về mức log vận hành thông thường.

## 3. Giảm chi phí ghi log

### 3.1. Buffer access log

Có thể gom nhiều dòng log trước khi ghi xuống file:

```nginx
http {
    log_format edge
        '$time_iso8601 $status $request_method $uri '
        '$request_time $upstream_response_time';

    access_log /var/log/nginx/access.log edge
        buffer=64k
        flush=1s;
}
```

Khi buffering được bật, Nginx ghi dữ liệu khi buffer không còn đủ chỗ cho dòng tiếp theo, khi dữ liệu trong buffer cũ hơn thời gian flush, hoặc khi worker mở lại log file hay shutdown. Điều này giảm số lần ghi nhỏ và thường cải thiện hiệu quả I/O khi request rate cao.

Buffer lớn hơn không phải lúc nào cũng tốt hơn:

- Dòng log có thể chờ lâu hơn trước khi được ghi.
- Dữ liệu chưa flush có thể mất nếu máy hoặc process gặp sự cố đột ngột.
- Kích thước buffer phải phù hợp với giới hạn atomic write của nền tảng.
- Mỗi worker có buffer riêng, vì vậy tổng bộ nhớ log buffer tăng theo số worker.

Giá trị buffer=64k flush=1s chỉ là ví dụ khởi đầu. Chọn theo request rate, độ trễ chấp nhận được của log, số worker và filesystem.

### 3.2. Nén log ngay khi ghi

Nginx hỗ trợ nén block log trước khi ghi nếu build có zlib:

```nginx
access_log /var/log/nginx/access.log.gz edge
    buffer=64k
    gzip=1
    flush=5s;
```

Mức nén từ 1 đến 9; mức 1 ưu tiên tốc độ nén, mức cao hơn thường tiết kiệm dung lượng hơn nhưng dùng thêm CPU. Nginx nén theo block, nên dữ liệu đã ghi có thể đọc bằng công cụ như zcat.

Nén log có ích khi dung lượng đĩa hoặc truyền log là vấn đề chính. Nếu CPU đang là nút thắt, đo tác động trước khi bật. Cần bảo đảm hệ thống rotation và collector hiểu đúng định dạng nén.

### 3.3. Conditional logging

Không phải request nào cũng có giá trị điều tra như nhau. Có thể bỏ qua một nhóm status ít cần lưu bằng map và tham số if của access_log.

```nginx
http {
    map $status $loggable {
        ~^[23] 0;
        default 1;
    }

    log_format edge
        '$time_iso8601 $status $request_method $uri '
        '$request_time $upstream_response_time';

    access_log /var/log/nginx/access.log edge if=$loggable;
}
```

Ví dụ trên không ghi access log cho response 2xx và 3xx, nhưng vẫn ghi status khác. Đây chỉ là policy cho một hệ thống có yêu cầu audit phù hợp. Trong nhiều hệ thống, 2xx là dữ liệu quan trọng để tính traffic, conversion hoặc SLA; không loại bỏ thành công nếu đội vận hành cần số liệu đó.

Có thể loại riêng health check có tần suất cao:

```nginx
server {
    location = /healthz {
        access_log off;
        default_type text/plain;
        return 200 "ok\n";
    }
}
```

access_log off ở location này tắt access log được kế thừa cho location đó. Hãy chắc chắn health check không cần log để phát hiện sự cố. Error log vẫn là cơ chế riêng.

### 3.4. Log rotation

Khi log file được đổi tên hoặc thay thế trong quá trình rotation, Nginx cần mở lại file descriptor để ghi vào file mới. Sau khi rotate, gửi tín hiệu reopen qua lệnh tương ứng của service, ví dụ:

```bash
sudo nginx -s reopen
```

Trong môi trường systemd/container, dùng cơ chế quản lý service phù hợp. Không xóa file log đang mở và kỳ vọng Nginx tự động chuyển sang file mới; process có thể tiếp tục ghi vào file descriptor cũ cho tới khi reopen.
## 4. Log path chứa biến và open_log_file_cache

Một số hệ thống ghi log riêng theo virtual host hoặc tenant. Có thể đặt biến trong đường dẫn:

```nginx
map $host $tenant_log {
    default             /var/log/nginx/other.log;
    api.example.test    /var/log/nginx/api.log;
    shop.example.test   /var/log/nginx/shop.log;
}

server {
    access_log $tenant_log edge;
}
```

Cách này có thể tạo nhiều file log. Tuy nhiên, log path chứa biến có những giới hạn quan trọng:

- Worker phải có quyền tạo file trong thư mục log.
- Buffered writes không hoạt động với file path chứa biến.
- File thường được mở và đóng cho mỗi lần ghi log.
- Nginx kiểm tra root directory của request khi ghi log dạng path biến.
- Các file được dùng thường xuyên có thể được giữ descriptor trong cache.

`open_log_file_cache` giữ file descriptor của log file thường dùng khi đường dẫn log chứa biến:

```nginx
http {
    open_log_file_cache
        max=1000
        inactive=20s
        min_uses=2
        valid=1m;
}
```

| Tham số | Ý nghĩa |
|---|---|
| `max` | Số file descriptor tối đa được giữ trong cache |
| `inactive` | Thời gian không truy cập trước khi descriptor bị đóng |
| `min_uses` | Số lần sử dụng tối thiểu trong khoảng inactive để được giữ |
| `valid` | Khoảng thời gian trước khi kiểm tra lại file có còn tồn tại và cùng tên hay không |

Đừng nhầm `open_log_file_cache` với `open_file_cache`. Directive đầu dành cho file descriptor của log có path chứa biến; directive sau phục vụ cache thông tin/file descriptor của nội dung tĩnh.

Không dùng `$http_host` trực tiếp để tạo hàng nghìn hoặc hàng triệu file log. Host do client gửi có thể không hợp lệ hoặc bị tạo tùy ý. Dùng `map` với danh sách host được phép và một đường dẫn mặc định để giới hạn số file.

## 5. Nginx chọn location và kiểm tra regex ra sao?

Mỗi request HTTP cần được gắn với một cấu hình location. Nginx kiểm tra prefix location trước, ghi nhớ prefix dài nhất, sau đó có thể kiểm tra regex location theo thứ tự xuất hiện.

### 5.1. Thứ tự matching cơ bản

Quy trình chính:

1. Nginx kiểm tra location khớp chính xác có modifier `=`.
2. Nếu không có exact match, Nginx tìm prefix location dài nhất.
3. Nếu prefix dài nhất có `^~`, Nginx dùng prefix đó và bỏ qua bước kiểm tra regex.
4. Nếu không, Nginx kiểm tra regex location theo thứ tự khai báo; regex đầu tiên khớp sẽ được chọn.
5. Nếu không regex nào khớp, Nginx dùng prefix location dài nhất đã ghi nhớ.

Ví dụ:

```nginx
server {
    location = /healthz {
        return 200 "ok\n";
    }

    location ^~ /assets/ {
        root /srv/www/site;
        expires 30d;
    }

    location ~* \.(?:css|js|png|jpg|svg|woff2?)$ {
        root /srv/www/site;
        expires 30d;
    }

    location / {
        proxy_pass http://app_backend;
    }
}
```

- `/healthz` dừng ngay ở exact location.
- `/assets/app.css` dùng prefix `^~ /assets/`; Nginx không kiểm tra regex toàn cục.
- `/images/logo.svg` không thuộc prefix `^~ /assets/`, nên có thể khớp regex phần mở rộng.
- Request còn lại đi vào prefix `/` và được proxy tới backend.

Trong ví dụ, `^~ /assets/` đã tự phục vụ tệp trong prefix nên không phụ thuộc regex extension. Nếu muốn regex extension xử lý `/assets/`, không đặt `^~` cho prefix đó. Chọn modifier theo hành vi mong muốn, không dùng `^~` chỉ vì nghĩ rằng nó luôn nhanh hơn.

Location matching xét phần URI của request line, không xét query arguments. `/image.png?size=small` được so khớp theo URI `/image.png`.

### 5.2. Prefix và exact match cho route phổ biến

Nếu một route được gọi rất thường xuyên và không cần regex, exact match có thể kết thúc quá trình tìm kiếm ngay:

```nginx
location = / {
    return 200 "home\n";
}

location = /healthz {
    access_log off;
    return 200 "ok\n";
}

location /api/ {
    proxy_pass http://api_backend;
}
```

Exact match hữu ích cho endpoint ổn định như `/healthz`, `/readyz` hoặc trang gốc. Prefix location phù hợp với nhóm route có chung tiền tố như `/api/`, `/assets/`, `/downloads/`.

Không tạo hàng loạt regex cho các route có thể biểu diễn bằng prefix hoặc exact location.

### 5.3. Regex location và thứ tự khai báo

Regex được kiểm tra tuần tự theo thứ tự trong cấu hình; regex đầu tiên khớp sẽ được chọn. Vì vậy, regex rộng đặt trước có thể bắt request trước regex cụ thể hơn.

```nginx
# Cụ thể trước
location ~* \.(?:css|js|png|jpg)$ {
    expires 30d;
}

location ~* \.(?:php|pl|cgi)$ {
    return 404;
}
```

Pattern nên có điểm bắt đầu/kết thúc rõ ràng khi phù hợp, nhóm không capture `(?:...)` nếu không cần giá trị capture, và giới hạn phạm vi ký tự. Tránh regex quá rộng như `location ~ .*` khi một prefix có thể xử lý cùng công việc.

Regex phức tạp hoặc có nhiều nhánh lặp có thể cần nhiều CPU hơn và có nguy cơ backtracking lớn. Dùng pattern dễ đọc, thử với URI hợp lệ và URI biên, rồi đo dưới tải. Không coi số lượng ký tự regex là thước đo duy nhất; pattern và tần suất match mới quyết định chi phí thực tế.

### 5.4. Server name cũng có thể dùng regex

Nginx ưu tiên exact server names và wildcard hash trước regex server names. Regex server name được kiểm tra tuần tự, nên không nên dùng regex cho danh sách host cố định.

Ưu tiên:

- Tên host chính xác cho virtual host quan trọng.
- Wildcard có giới hạn khi cần gom một nhóm subdomain.
- Regex server name chỉ khi quy tắc hostname thực sự cần pattern.

Không tạo regex server name để thay thế một danh sách host tĩnh có thể khai báo chính xác.

## 6. Dùng map thay cho nhiều nhánh lặp

`map` tạo biến dựa trên một hoặc nhiều biến nguồn và chỉ được đánh giá khi biến kết quả được sử dụng. Khai báo một map lớn tự nó không làm phát sinh chi phí cho mọi request nếu biến đó không được dùng.

### 6.1. Map theo host hoặc URI

Ví dụ chọn backend theo host:

```nginx
upstream app_default {
    server 127.0.0.1:8000;
}

upstream api_backend {
    server 127.0.0.1:8100;
}

upstream shop_backend {
    server 127.0.0.1:8200;
}

map $host $backend_name {
    default             app_default;
    api.example.test    api_backend;
    shop.example.test   shop_backend;
}

server {
    location / {
        proxy_pass http://$backend_name;
    }
}
```

Các giá trị map trong ví dụ là tên upstream group đã khai báo. Khi dùng biến trong `proxy_pass`, bảo đảm tên được ánh xạ tới upstream hợp lệ hoặc cấu hình resolver nếu giá trị là hostname cần phân giải.

Ví dụ chọn policy cho tệp tĩnh:

```nginx
map $uri $asset_cache_control {
    default "no-store";
    ~* \.(?:css|js|png|jpg|svg|woff2?)$ "public, max-age=2592000";
}

server {
    location / {
        add_header Cache-Control $asset_cache_control always;
    }
}
```

Map hỗ trợ giá trị chuỗi, hostname mask và regex. Việc tìm kiếm theo chuỗi và mask dùng cấu trúc hash; regex trong map vẫn được kiểm tra theo thứ tự khai báo khi cần. So khớp chuỗi của map không phân biệt chữ hoa/chữ thường. Nếu một tập giá trị có thể liệt kê chính xác, ưu tiên key hoặc hostname map thay cho một loạt regex.

### 6.2. Không tính cùng một điều kiện ở nhiều nơi

Nếu nhiều location cần cùng điều kiện như host, loại thiết bị hoặc header Upgrade, tạo một map có tên rõ ràng rồi dùng lại. Cách này giúp tránh viết lại regex ở nhiều nơi và giảm nguy cơ các route áp dụng policy khác nhau.

Tuy vậy, map không làm biến mất chi phí regex nếu map đó dùng regex. Hãy ưu tiên exact values và wildcard hash khi có thể, sau đó mới dùng regex cho phần thực sự cần pattern.

## 7. Cấu hình lặp: include giúp quản lý, không phải phép tăng tốc tự động

Nhiều virtual host thường dùng chung các header proxy, timeout, log format hoặc security headers. Sao chép nguyên một khối vào nhiều server block có thể gây drift: một nơi được cập nhật, nơi khác bị bỏ sót.

Dùng `include` để gom phần cấu hình dùng chung:

```nginx
# snippets/proxy-common.conf
proxy_set_header Host $host;
proxy_set_header X-Real-IP $remote_addr;
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
proxy_set_header X-Forwarded-Proto $scheme;
```

Dùng trong location:

```nginx
location /api/ {
    proxy_pass http://api_backend;
    include snippets/proxy-common.conf;
}
```

`include` được xử lý khi Nginx đọc cấu hình. Nó không khiến Nginx mở file snippet cho mỗi request. Lợi ích chính là giảm trùng lặp, giữ policy đồng nhất và làm review dễ hơn; không nên tuyên bố rằng thay các dòng bằng include tự nó làm request nhanh hơn.

### 7.1. Include phải đúng context

Một file snippet chỉ nên chứa directive hợp lệ trong context nơi nó được include. Ví dụ:

- `log_format` và `map` thuộc context `http`.
- `proxy_set_header` có thể đặt ở `http`, `server` hoặc `location`.
- `location` block chỉ được include ở context nơi location được phép.
- `access_log` có thể đặt ở `http`, `server` hoặc `location`.

Tách snippet theo mục đích và context, chẳng hạn `maps.conf`, `logging.conf`, `proxy-headers.conf`. Tránh một file `common.conf` chứa lẫn directive từ nhiều context rồi include ở nhiều cấp khác nhau.

### 7.2. Hiểu quy tắc kế thừa

Một số directive có quy tắc kế thừa đặc biệt: cấu hình ở cấp cha chỉ được kế thừa nếu cấp hiện tại không định nghĩa directive cùng loại.

Ví dụ `proxy_set_header`:

```nginx
server {
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;

    location /api/ {
        # Khi khai báo một proxy_set_header tại đây,
        # nhóm proxy_set_header ở cấp server không còn được kế thừa.
        proxy_set_header X-Request-ID $request_id;
        proxy_pass http://api_backend;
    }
}
```

Trong location trên, việc thêm một `proxy_set_header` có thể làm mất các header `Host` và `X-Forwarded-For` được khai báo ở cấp server. Đưa toàn bộ nhóm header cần thiết vào snippet và include cùng nhau tại location, hoặc đặt chúng ở đúng cấp để tránh vô tình ghi đè kế thừa.

`access_log` và `add_header` cũng có quy tắc kế thừa phụ thuộc việc cấp hiện tại có khai báo directive tương ứng hay không. Khi chuyển directive vào location, hãy kiểm tra `nginx -T` và xác nhận log/header thực tế vẫn xuất hiện như mong muốn.

### 7.3. Không nhân bản regex location không cần thiết

Nếu nhiều server block có cùng một regex location, cân nhắc đưa phần cấu hình vào snippet hoặc dùng một prefix chung khi logic tương đương. Dù dùng include, Nginx vẫn thực hiện matching theo các location được nạp. Include giảm việc bảo trì lặp, nhưng không tự giảm số regex được kiểm tra.

Muốn giảm chi phí matching, cần thay đổi cấu trúc route: dùng exact/prefix phù hợp, gom regex thực sự giống nhau và bỏ những regex không cần thiết.
## 8. Cache file tĩnh và log file là hai cơ chế khác nhau

Nginx có hai directive với tên gần giống:

- `open_file_cache`: cache thông tin file tĩnh như file descriptor, kích thước, thời gian sửa đổi và một số lỗi lookup.
- `open_log_file_cache`: cache file descriptor của log file có đường dẫn chứa biến.

Ví dụ cache metadata của static files:

```nginx
location /assets/ {
    root /srv/www/site;
    open_file_cache max=10000 inactive=30s;
    open_file_cache_valid 60s;
    open_file_cache_min_uses 2;
    open_file_cache_errors on;
}
```

Ví dụ cache log descriptors:

```nginx
http {
    open_log_file_cache max=1000 inactive=20s min_uses=2 valid=1m;
}
```

Hai cơ chế giải quyết hai loại thao tác mở file khác nhau. Đừng bật một directive với kỳ vọng nó tối ưu directive còn lại. `open_file_cache` cũng có thể giữ thông tin file trong một khoảng thời gian, vì vậy chọn `valid` và `inactive` theo tần suất cập nhật nội dung tĩnh.

## 9. Quy trình đo và tối ưu có kiểm soát

Tối ưu logging và regex cần số liệu trước/sau. Không thay nhiều cấu hình cùng lúc vì sẽ khó xác định yếu tố tạo ra khác biệt.

### 9.1. Thu thập baseline

Ghi lại:

- Request rate và số kết nối đồng thời.
- p50, p95, p99 latency.
- CPU của từng worker và tổng CPU.
- Disk write throughput, IOPS và latency.
- Số byte log mỗi giây/ngày.
- Error rate, status code và upstream response time.
- Số lượng location, regex location và server name regex.
- Số file log và số descriptor đang mở.

Các lệnh Linux có thể hỗ trợ:

```bash
iostat -xz 1
pidstat -u -d -p ALL 1
vmstat 1
df -h /var/log/nginx
df -i /var/log/nginx
ss -s
```

Dùng `nginx -T` để kiểm tra cấu hình sau khi include được mở rộng và `nginx -V` để biết các module/build options:

```bash
sudo nginx -t
sudo nginx -T
nginx -V
```

`nginx -t` xác nhận cú pháp và một số điều kiện cấu hình; nó không đo hiệu năng hoặc xác nhận mọi request đi vào location dự kiến.

### 9.2. Kiểm thử tải

Có thể dùng `wrk` từ máy tạo tải riêng:

```bash
wrk -t4 -c200 -d60s --latency http://127.0.0.1:8080/
```

So sánh cùng một workload khi:

1. Ghi format log hiện tại.
2. Dùng format gọn hơn.
3. Bật buffered access log.
4. Dùng conditional logging theo policy được phép.
5. Giảm regex hoặc thay bằng prefix/exact location.
6. Gom cấu hình dùng chung và xác nhận hành vi không đổi.

Giữ nguyên backend, dữ liệu, cache warm/cold state, TLS và số kết nối giữa các lần chạy. Nếu load generator chạy cùng host với Nginx, CPU của máy tạo tải có thể làm sai kết quả; ưu tiên một máy khác.

Đánh giá đồng thời throughput, latency percentile, CPU, disk I/O và error rate. Tăng request/giây nhưng p99 xấu đi hoặc log mất dữ liệu không phải là một tối ưu thành công.

### 9.3. Chọn thay đổi theo dấu hiệu

| Dấu hiệu | Hướng xử lý |
|---|---|
| Disk write cao, log tăng nhanh | Rút gọn format, buffered writes, rotation và policy log có chủ đích |
| CPU tăng cùng request rate dù upstream nhẹ | Kiểm tra biến log đắt, regex location và regex server name |
| Nhiều file log nhỏ mở/đóng liên tục | Xem xét map path allowlist và `open_log_file_cache` |
| Request vào sai location | Kiểm tra exact/prefix/`^~` và thứ tự regex bằng cấu hình thực |
| Một location thêm header làm mất header khác | Kiểm tra quy tắc kế thừa và include toàn bộ nhóm directive |
| Config khó review, server block drift | Tách snippet theo context và include nhất quán |
| Debug log làm disk/CPU tăng | Thu hẹp phạm vi, thời gian và log level |
## 10. Lab: đo logging và location matching

Lab tạo một Nginx server nhỏ phục vụ file tĩnh, bỏ log health check và chỉ ghi các status ngoài 2xx/3xx. Các lệnh dưới đây là hướng dẫn; chưa được chạy trên môi trường thật trong lúc biên soạn bài.

### 10.1. Tạo dữ liệu thử

```bash
mkdir -p /tmp/nginx-perf-lab/public/assets
printf 'hello nginx\n' > /tmp/nginx-perf-lab/public/index.html
printf 'body { color: black; }\n' > /tmp/nginx-perf-lab/public/assets/site.css
```

### 10.2. Cấu hình trong context http

Đặt map và log format trong http:

```nginx
map $status $loggable {
    ~^[23] 0;
    default 1;
}

log_format perf_lab
    '$time_iso8601 status=$status '
    'method=$request_method uri=$uri '
    'request_time=$request_time bytes=$body_bytes_sent';

server {
    listen 127.0.0.1:18080;
    server_name perf-lab.test;
    root /tmp/nginx-perf-lab/public;

    access_log /var/log/nginx/perf-lab.log perf_lab
        buffer=32k flush=1s if=$loggable;

    location = /healthz {
        access_log off;
        default_type text/plain;
        return 200 "ok\n";
    }

    location ^~ /assets/ {
        expires 1h;
        try_files $uri =404;
    }

    location ~* \.(?:css|js|png|jpg|svg)$ {
        expires 1h;
        try_files $uri =404;
    }

    location / {
        try_files $uri $uri/ =404;
    }
}
```

Đây là ví dụ để quan sát nguyên tắc. Trong cấu hình thật, kiểm tra thư mục log tồn tại và user worker có quyền ghi.

### 10.3. Kiểm tra và gửi request

```bash
sudo nginx -t
sudo nginx -s reload

curl -i http://127.0.0.1:18080/healthz
curl -i http://127.0.0.1:18080/
curl -i http://127.0.0.1:18080/assets/site.css
curl -i http://127.0.0.1:18080/missing
```

Kỳ vọng:

- `/healthz` trả 200 và không tạo access log theo cấu hình location.
- `/` và `/assets/site.css` trả nội dung thành công; map loại status 2xx/3xx khỏi access log.
- `/missing` trả 404 và được ghi log.
- Request tới `/assets/` đi vào prefix `^~`; Nginx không kiểm tra regex extension phía sau.

Kiểm tra log:

```bash
tail -n 20 /var/log/nginx/perf-lab.log
```

### 10.4. So sánh log không buffer và có buffer

Trong môi trường lab, chạy cùng một tập request với access log không có buffer, sau đó đổi sang `buffer=32k flush=1s`, reload và chạy lại. So sánh:

- CPU worker.
- Disk write rate.
- Độ trễ p95/p99.
- Dung lượng log sau cùng.
- Thời gian log xuất hiện sau request cuối.

Buffered log có thể chưa xuất hiện ngay cho tới khi buffer đầy hoặc hết flush interval. Điều đó là hành vi mong đợi, không phải log bị mất.

### 10.5. So sánh regex và prefix

Thử thay `location ^~ /assets/` bằng `location /assets/` rồi gửi cùng request. Với prefix không có `^~`, Nginx có thể tiếp tục kiểm tra regex và regex extension có thể được chọn. Quan sát nội dung response và header Expires để thấy thay đổi matching.

Sau khi kiểm tra, khôi phục modifier phù hợp với policy mong muốn. Không kết luận hiệu năng chỉ từ một request; dùng tải lặp lại và cùng điều kiện.

### 10.6. Dọn lab

Gỡ riêng server block lab và map/log format được thêm, chạy `nginx -t` rồi reload cấu hình hợp lệ. Chỉ xóa `/tmp/nginx-perf-lab` do bạn tạo sau khi cấu hình không còn tham chiếu. Không xóa log hoặc file cấu hình production.

## 11. Bài tập tự kiểm tra

1. **Dung lượng log:** 1.000 request/giây, dòng log trung bình 500 byte tạo ra bao nhiêu dữ liệu thô mỗi ngày?  
   **Đáp án:** 1.000 × 500 × 86.400 = 43,2 GB/ngày theo đơn vị thập phân.

2. **Buffered log:** Buffering giảm loại chi phí nào và tạo trade-off gì?  
   **Đáp án:** giảm số lần ghi nhỏ; log có độ trễ flush và một phần dữ liệu chưa flush có thể mất khi sự cố đột ngột.

3. **Conditional logging:** map status trả 0 có tác dụng gì với access_log if condition?  
   **Đáp án:** request không được ghi access log.

4. **Variable log path:** Vì sao log path chứa $host cần allowlist?  
   **Đáp án:** host do client gửi có thể tạo nhiều file ngoài dự kiến và tăng số descriptor/file.

5. **open_log_file_cache:** Directive này cache file nào?  
   **Đáp án:** file descriptor của log file có đường dẫn chứa biến; không phải cache static file.

6. **Exact location:** location = /healthz có lợi thế gì?  
   **Đáp án:** exact match kết thúc quá trình tìm location ngay khi khớp.

7. **Regex order:** Hai regex location cùng khớp thì Nginx chọn cái nào?  
   **Đáp án:** regex đầu tiên khớp theo thứ tự khai báo.

8. **^~:** Prefix location dài nhất có ^~ ảnh hưởng thế nào?  
   **Đáp án:** Nginx bỏ qua bước kiểm tra regex location sau khi chọn prefix đó.

9. **map:** Khai báo một map lớn nhưng không dùng biến kết quả có tạo chi phí xử lý request không?  
   **Đáp án:** không; map variable chỉ được đánh giá khi được sử dụng.

10. **include:** Chuyển các dòng cấu hình thành file include có tự giảm CPU mỗi request không?  
    **Đáp án:** không. Include được xử lý lúc nạp cấu hình; lợi ích chính là giảm lặp và sai khác cấu hình. Muốn giảm runtime matching phải giảm nhánh/regex được kiểm tra.

## 12. Checklist và tài liệu tham khảo

Trước khi triển khai tối ưu logging và matching, hãy kiểm tra:

- [ ] Log format chỉ chứa biến phục vụ điều tra và vận hành.
- [ ] Query string, Authorization, cookie và dữ liệu nhạy cảm không bị ghi ngoài chủ đích.
- [ ] Đã ước lượng dung lượng log theo request rate và retention.
- [ ] Buffer/flush phù hợp với yêu cầu độ trễ log và số worker.
- [ ] Nén log chỉ bật sau khi đo trade-off CPU/disk.
- [ ] Conditional logging không làm mất dữ liệu audit hoặc SLA cần thiết.
- [ ] Health check chỉ bỏ access log khi vẫn có giám sát thay thế phù hợp.
- [ ] Variable log path được giới hạn bằng allowlist.
- [ ] open_log_file_cache chỉ dùng đúng trường hợp log path chứa biến.
- [ ] Exact/prefix location được ưu tiên khi đáp ứng yêu cầu route.
- [ ] Regex location có pattern rõ ràng và thứ tự được kiểm tra.
- [ ] Prefix ^~ chỉ dùng khi muốn bỏ qua regex locations.
- [ ] map dùng exact/wildcard values trước regex khi có thể.
- [ ] Regex server name chỉ dùng khi thật sự cần pattern.
- [ ] Snippet được include đúng context.
- [ ] Đã kiểm tra quy tắc kế thừa access_log, add_header và proxy_set_header.
- [ ] Đã so sánh p95/p99, CPU, disk I/O, error rate và dung lượng log trước/sau.
- [ ] nginx -t thành công trước reload.

Tài liệu tham khảo chính thức:

- [Nginx — ngx_http_log_module](https://nginx.org/en/docs/http/ngx_http_log_module.html): access_log, buffering, gzip, conditional logging, open_log_file_cache và log_format.
- [Nginx — ngx_http_core_module](https://nginx.org/en/docs/http/ngx_http_core_module.html): location matching, open_file_cache và các directive core.
- [Nginx — ngx_http_map_module](https://nginx.org/en/docs/http/ngx_http_map_module.html): map variables, thứ tự ưu tiên và hash lookup.
- [Nginx — Request processing](https://nginx.org/en/docs/http/request_processing.html): lựa chọn server và location theo request.
- [Nginx — Server names](https://nginx.org/en/docs/http/server_names.html): thứ tự tìm server name và chi phí regex.

**Ghi nhớ:** log tạo chi phí theo request rate và kích thước dòng; buffer giảm số lần ghi nhưng làm chậm thời điểm flush. Regex location và regex server name được kiểm tra theo thứ tự, vì vậy hãy ưu tiên exact/prefix và dùng ^~ khi muốn bỏ qua regex. map giúp gom điều kiện, còn include giúp quản lý cấu hình lặp; include không tự làm request nhanh hơn vì Nginx xử lý nó lúc nạp cấu hình. Hãy đo latency, CPU, disk I/O và chất lượng log trước khi quyết định thay đổi.
