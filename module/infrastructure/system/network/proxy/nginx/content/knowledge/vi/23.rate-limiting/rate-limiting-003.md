# Khai báo limit_req_zone và áp dụng limit_req

## 1. Giới hạn tốc độ request giải quyết vấn đề gì?

Một reverse proxy có thể nhận nhiều request hơn mức backend xử lý ổn định. Khi client gửi dồn dập vào endpoint đăng nhập, tìm kiếm, gửi mã xác thực hoặc API công khai, backend có thể cạn worker, connection pool, CPU hoặc database connection. Nginx có thể giới hạn tốc độ xử lý request theo một khóa định danh để làm phẳng các đợt tăng đột biến và từ chối phần lưu lượng vượt ngưỡng.

Module `ngx_http_limit_req_module` sử dụng thuật toán **leaky bucket**. Nginx theo dõi trạng thái theo từng key trong shared memory zone. Mỗi request làm tăng mức dư (excess); mức này giảm dần theo thời gian theo rate đã cấu hình. Khi lượng request dồn vượt burst cho phép, Nginx từ chối request. Với cấu hình phù hợp, request vượt rate có thể được trì hoãn hoặc chuyển tiếp ngay trong giới hạn burst.

Rate limiting ở lớp HTTP có thể giúp:

- Bảo vệ endpoint nhạy cảm như `/login`, `/otp`, `/password-reset`.
- Hạn chế một địa chỉ client chiếm quá nhiều capacity của API.
- Làm phẳng burst ngắn trước khi request tới upstream.
- Tạo giới hạn riêng cho từng IP, virtual host hoặc nhóm API.
- Quan sát lưu lượng vượt ngưỡng trước khi bật enforcement.

Rate limiting không thay thế firewall, DDoS mitigation ở lớp mạng, xác thực người dùng hoặc quota nghiệp vụ. Giới hạn theo IP có thể ảnh hưởng nhiều người dùng cùng NAT; một botnet phân tán cũng có thể gửi request từ nhiều IP khác nhau.

Bài thuộc chương **Giới hạn lưu lượng** của module `NETWORK_PROXY_NGINX`. Module thực hành Nginx làm web server và reverse proxy với virtual host, `location`, `upstream`, cân bằng tải, TLS/HTTPS; đồng thời mở rộng sang cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước backend.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vai trò và context của `limit_req_zone` và `limit_req`.
2. Chọn key phù hợp và khai báo shared memory zone.
3. Chuyển đổi rate giữa request/giây và request/phút.
4. Phân biệt `burst`, `delay` và `nodelay`.
5. Áp dụng nhiều zone để giới hạn theo client và toàn virtual host.
6. Dùng dry run để đánh giá policy trước khi từ chối request.
7. Ghi log kết quả qua `$limit_req_status`.
8. Phối hợp rate limit với `limit_conn`, real IP và allowlist.
9. Kiểm thử và điều chỉnh rate dựa trên số liệu thực tế.

## 2. Khai báo limit_req_zone

`limit_req_zone` tạo shared memory zone lưu trạng thái của các key. Directive này chỉ được khai báo trong context `http`.

Cú pháp:

```nginx
limit_req_zone key zone=name:size rate=rate;
```

Ví dụ giới hạn theo địa chỉ IP client:

```nginx
http {
    limit_req_zone $binary_remote_addr
        zone=per_ip:10m
        rate=5r/s;
}
```

Ý nghĩa:

- `$binary_remote_addr` là key. Mỗi địa chỉ IP có trạng thái riêng.
- `zone=per_ip:10m` tạo shared memory zone tên `per_ip`, dung lượng 10 MB.
- `rate=5r/s` đặt tốc độ trung bình tối đa là 5 request mỗi giây cho mỗi key.

**Chỉ khai báo `limit_req_zone` chưa giới hạn request.** Nó mới tạo vùng lưu trạng thái. Cần dùng `limit_req` tại `http`, `server` hoặc `location` để áp dụng policy.

### 2.1. Chọn key

Key quyết định request nào dùng chung một bộ đếm trạng thái. Một số lựa chọn:

| Key | Ý nghĩa | Khi phù hợp |
|---|---|---|
| `$binary_remote_addr` | IP client dạng nhị phân | Giới hạn theo địa chỉ client |
| `$remote_addr` | IP client dạng chuỗi | Dễ đọc khi debug, nhưng key chiếm kích thước biến thiên |
| `$server_name` | Virtual host đang xử lý | Giới hạn tổng tốc độ theo từng server name |
| `$host` | Host từ request đã được chuẩn hóa | Policy theo host request khi host đã được kiểm soát |
| Kết hợp biến và chuỗi | Ví dụ `$server_name:$binary_remote_addr` | Tách trạng thái theo client trong từng virtual host |

Thông thường nên dùng `$binary_remote_addr` cho giới hạn theo IP. Giá trị này luôn dài 4 byte với IPv4 và 16 byte với IPv6, giúp dùng shared memory hiệu quả hơn `$remote_addr`.

Không dùng một key giống nhau cho tất cả client nếu mục tiêu là giới hạn từng client. Ví dụ key cố định `api` sẽ tạo một bộ đếm chung cho mọi người truy cập zone đó.

### 2.2. Chọn rate và đơn vị

Rate hỗ trợ:

- `r/s`: request mỗi giây.
- `r/m`: request mỗi phút.

Ví dụ:

```nginx
limit_req_zone $binary_remote_addr zone=login_limit:10m rate=5r/s;
limit_req_zone $binary_remote_addr zone=otp_limit:10m rate=30r/m;
```

`5r/s` tương ứng trung bình một request mỗi 200 ms. `30r/m` tương ứng trung bình một request mỗi 2 giây. Nếu muốn mức thấp hơn một request mỗi giây, dùng đơn vị request mỗi phút; ví dụ `30r/m` tương đương 0,5 request/giây.

Rate không phải quota cố định theo phút hoặc giờ. `limit_req` theo dõi excess và làm giảm dần theo thời gian, nên nó điều tiết tốc độ và burst liên tục thay vì reset một bộ đếm vào đầu mỗi phút.

### 2.3. Shared memory zone và dung lượng

Zone được chia sẻ giữa các worker của cùng một Nginx instance. Nhờ đó, request tới các worker khác nhau vẫn dùng chung trạng thái theo key.

Trạng thái chiếm thêm bộ nhớ ngoài kích thước key. Theo tài liệu Nginx, trên nền tảng 64-bit một state chiếm khoảng 128 byte; 1 MB có thể chứa xấp xỉ 8.000 state. Đây là ước lượng để lập ngân sách, không phải số lượng cố định trong mọi phiên bản hoặc nền tảng.

Khi zone đầy, Nginx loại bỏ các state ít được dùng gần đây. Nếu vẫn không thể tạo state mới, request có thể bị kết thúc bằng lỗi. Một endpoint công khai có hàng triệu IP hoặc key ngẫu nhiên có thể làm zone tăng áp lực dù mỗi IP chỉ gửi ít request.

Hãy dự trù số key đồng thời, dung lượng zone và số lượng zone. Không tăng zone vô hạn; theo dõi số client duy nhất và hành vi lưu lượng thực tế.

### 2.4. Key rỗng không được tính

Nếu giá trị key là chuỗi rỗng, request không được tính vào zone. Có thể dùng đặc tính này cho allowlist có chủ đích:

```nginx
http {
    geo $limit_exempt {
        default         0;
        10.0.0.0/8      1;
        192.168.0.0/16  1;
    }

    map $limit_exempt $limit_key {
        0               $binary_remote_addr;
        1               "";
    }

    limit_req_zone $limit_key
        zone=public_per_ip:10m
        rate=5r/s;
}
```

Trong ví dụ, các địa chỉ thuộc hai dải mạng được miễn zone này; các địa chỉ khác dùng IP làm key. Chỉ dùng allowlist khi dải mạng thực sự đáng tin cậy và được quản lý. Nếu Nginx đứng sau load balancer, cần cấu hình real IP đúng trước để `$binary_remote_addr` đại diện cho client thật.

## 3. Áp dụng limit_req

Directive `limit_req` tham chiếu một zone đã tạo bằng `limit_req_zone`. Có thể đặt nó trong context `http`, `server` hoặc `location`.

Cú pháp:

```nginx
limit_req zone=name [burst=number] [nodelay | delay=number];
```

Ví dụ giới hạn endpoint đăng nhập:

```nginx
http {
    limit_req_zone $binary_remote_addr
        zone=login_per_ip:10m
        rate=5r/s;

    server {
        listen 80;
        server_name app.example.test;

        location /login/ {
            limit_req zone=login_per_ip;
            proxy_pass http://auth_backend;
        }
    }
}
```

Không khai báo `burst` có nghĩa burst mặc định bằng 0. Request đến nhanh hơn rate được phép sẽ bị từ chối ngay. Đây là policy nghiêm ngặt, có thể phù hợp với endpoint nhạy cảm nhưng dễ ảnh hưởng người dùng hợp lệ khi trình duyệt hoặc ứng dụng gửi nhiều request đồng thời.

### 3.1. Chỉ áp dụng vào route cần bảo vệ

Có thể áp dụng rate khác nhau cho các endpoint:

```nginx
http {
    limit_req_zone $binary_remote_addr
        zone=login_per_ip:10m rate=3r/s;

    limit_req_zone $binary_remote_addr
        zone=api_per_ip:20m rate=20r/s;

    server {
        location /login/ {
            limit_req zone=login_per_ip burst=3;
            proxy_pass http://auth_backend;
        }

        location /api/ {
            limit_req zone=api_per_ip burst=40;
            proxy_pass http://api_backend;
        }

        location /assets/ {
            root /srv/www/site;
        }
    }
}
```

Trong ví dụ, endpoint đăng nhập có rate thấp hơn API thông thường. Static assets không dùng hai zone này. Hãy xác định route và hành vi ứng dụng trước khi chọn mức giới hạn; một con số dùng chung cho mọi endpoint thường không phản ánh đúng chi phí backend.

### 3.2. Nhiều limit_req cùng áp dụng

Một request có thể chịu nhiều giới hạn cùng lúc, ví dụ giới hạn theo IP và tổng tốc độ của virtual host:

```nginx
http {
    limit_req_zone $binary_remote_addr
        zone=per_ip:20m rate=10r/s;

    limit_req_zone $server_name
        zone=per_vhost:10m rate=500r/s;

    server {
        server_name api.example.test;

        location /api/ {
            limit_req zone=per_ip burst=20;
            limit_req zone=per_vhost burst=100;
            proxy_pass http://api_backend;
        }
    }
}
```

Hai giới hạn có mục đích khác nhau:

- `per_ip` ngăn một client chiếm quá nhiều capacity.
- `per_vhost` bảo vệ tổng năng lực của backend phục vụ virtual host.

Nếu bất kỳ giới hạn nào yêu cầu từ chối request, request sẽ bị từ chối. Nếu nhiều giới hạn tạo độ trễ, Nginx áp dụng độ trễ dài nhất cần thiết. Hãy kiểm tra tác động kết hợp; một zone rộng có thể từ chối lưu lượng dù zone theo IP vẫn còn capacity.

### 3.3. Quy tắc kế thừa

`limit_req` được kế thừa từ cấp cấu hình trước đó nếu và chỉ nếu cấp hiện tại không khai báo bất kỳ `limit_req` nào.

Ví dụ:

```nginx
http {
    limit_req_zone $binary_remote_addr zone=per_ip:10m rate=10r/s;

    server {
        limit_req zone=per_ip burst=20;

        location /api/ {
            # Kế thừa limit_req từ server
            proxy_pass http://api_backend;
        }

        location /bulk/ {
            # Có limit_req riêng nên nhóm ở server không được kế thừa
            limit_req zone=per_ip burst=5;
            proxy_pass http://bulk_backend;
        }
    }
}
```

Nếu thêm một `limit_req` vào location, hãy khai báo đầy đủ mọi giới hạn cần áp dụng ở location đó. Đừng giả định directive từ server vẫn được cộng thêm tự động.
## 4. Hiểu burst, delay và nodelay

Rate là tốc độ xử lý trung bình mà Nginx cố gắng duy trì cho mỗi key. Các request đến quá nhanh có thể được trì hoãn hoặc từ chối tùy vào cấu hình burst và cách xử lý delay.

### 4.1. burst là số request vượt mức được chấp nhận tạm thời

Ví dụ:

```nginx
limit_req_zone $binary_remote_addr zone=api_limit:10m rate=5r/s;

location /api/ {
    limit_req zone=api_limit burst=10;
    proxy_pass http://api_backend;
}
```

Với rate 5 request/giây, khoảng cách trung bình tương ứng là 200 ms. Tham số `burst=10` cho phép tối đa 10 request vượt mức rate được giữ trong trạng thái bucket. Request vượt quá burst bị từ chối.

Nếu không khai báo `nodelay` hoặc `delay`, Nginx trì hoãn các request vượt rate để đưa chúng về nhịp xử lý đã cấu hình. Vì vậy, burst không đồng nghĩa backend sẽ nhận toàn bộ request vượt mức cùng lúc; request có thể phải chờ.

Nếu không khai báo burst, giá trị mặc định là 0. Khi đó, request đến quá nhanh sẽ bị từ chối ngay thay vì được giữ trong phần burst.

### 4.2. burst kết hợp nodelay

Nếu muốn cho phép một đợt request ngắn đi ngay tới backend, có thể dùng `nodelay`:

```nginx
location /api/ {
    limit_req zone=api_limit burst=10 nodelay;
    proxy_pass http://api_backend;
}
```

Với `nodelay`, các request nằm trong burst được chuyển tiếp ngay, không chờ giãn cách theo rate. Tuy nhiên, Nginx vẫn ghi nhận phần burst đã dùng trong trạng thái zone. Các request đến tiếp theo vẫn chịu giới hạn cho tới khi trạng thái excess giảm theo thời gian.

Do đó, `nodelay` không tắt rate limiting và cũng không tạo ra một tốc độ vô hạn. Nó đổi độ trễ tức thời của burst lấy khả năng backend nhận nhiều request cùng lúc. Chỉ dùng khi upstream đủ capacity cho đợt tăng đột biến đó.

### 4.3. delay đặt ngưỡng trước khi bắt đầu trì hoãn

Tham số `delay` có từ Nginx 1.15.7. Nó cho phép một phần excess đi ngay, phần excess tiếp theo mới bị trì hoãn:

```nginx
location /api/ {
    limit_req zone=api_limit burst=10 delay=3;
    proxy_pass http://api_backend;
}
```

Trong ví dụ, ba request vượt rate đầu tiên được chuyển tiếp ngay. Khi excess vượt ngưỡng 3 nhưng chưa vượt burst 10, Nginx trì hoãn request để điều tiết tốc độ. Khi excess vượt burst, request bị từ chối.

`delay=0` tương đương hành vi mặc định khi có burst: tất cả request vượt rate đều bị trì hoãn. `delay` phải nhỏ hơn hoặc bằng `burst`. Dùng `delay` khi muốn cho phép một lượng nhỏ request đến nhanh mà không tạo độ trễ, nhưng vẫn giãn các request tiếp theo.

### 4.4. So sánh các chế độ

| Cấu hình | Request vượt rate | Khi vượt burst |
|---|---|---|
| Không có `burst` | Bị từ chối ngay | Không có burst slot |
| `burst=10` | Được trì hoãn để theo rate | Bị từ chối |
| `burst=10 nodelay` | Được chuyển tiếp ngay trong burst | Bị từ chối |
| `burst=10 delay=3` | Ba request excess đầu đi ngay; phần tiếp theo bị trì hoãn | Bị từ chối |

Chọn chế độ theo hành vi backend:

- Dùng delay mặc định khi muốn làm phẳng tải và backend không nên nhận burst cùng lúc.
- Dùng `nodelay` khi backend có capacity dự phòng và muốn giảm latency của đợt request ngắn.
- Dùng `delay=N` khi cần cân bằng giữa một burst nhỏ được phục vụ ngay và phần còn lại được điều tiết.

### 4.5. Minh họa theo thời gian

Giả sử rate là 2 request/giây, tương ứng khoảng 500 ms mỗi request. Khi nhiều request cùng đến một thời điểm:

```text
Cấu hình: rate=2r/s, burst=4

burst mặc định (delay):
Client:    R1 R2 R3 R4 R5 ...
Nginx:     R1 --R2 --R3 --R4 --R5
           xử lý giãn theo rate

burst=4 nodelay:
Client:    R1 R2 R3 R4 R5 R6 ...
Nginx:     R1 R2 R3 R4 R5 X
           <--- burst --->
           request tiếp theo bị từ chối cho đến khi bucket giảm

burst=4 delay=1:
Client:    R1 R2 R3 R4 R5 R6 ...
Nginx:     R1 R2 --R3 --R4 --R5 X
           R1 là request cơ sở; một phần excess đi ngay,
           phần còn lại được trì hoãn
```

Sơ đồ chỉ mô tả trực giác. Thời điểm chính xác phụ thuộc thời gian đến của từng request, rate, trạng thái excess trước đó và các zone khác đang áp dụng. Không dùng sơ đồ để thay thế kiểm thử với workload thực.

## 5. Trả mã trạng thái và ghi nhận request bị giới hạn

Mặc định, Nginx trả HTTP 503 cho request bị từ chối do vượt rate. Với API công khai, HTTP 429 Too Many Requests thường diễn đạt đúng hơn rằng client đã gửi quá nhanh.

### 5.1. Đặt status code

```nginx
http {
    limit_req_status 429;
}
```

`limit_req_status` có thể đặt trong context `http`, `server` hoặc `location`. Giá trị mặc định là 503. Chọn status code theo contract API và cách client xử lý retry.

Nginx không tự tính và thêm header `Retry-After` theo thời gian chờ còn lại của bucket. Nếu API cần header này, hãy thiết kế response tại ứng dụng hoặc cấu hình gateway theo policy phù hợp. Một giá trị Retry-After cố định chỉ là gợi ý gần đúng, không phản ánh chính xác thời gian bucket đã phục hồi.

### 5.2. Điều chỉnh log level

`limit_req_log_level` quy định mức log cho request bị trì hoãn hoặc từ chối:

```nginx
http {
    limit_req_log_level warn;
}
```

Mặc định là `error`. Log cho request bị trì hoãn thấp hơn một mức so với log từ chối. Ví dụ đặt `warn` thì request bị trì hoãn được ghi ở mức `info`, còn request bị từ chối ghi ở mức `warn`.

Ở hệ thống có nhiều request vượt ngưỡng, log quá chi tiết có thể tạo thêm I/O và làm nhiễu error log. Chọn mức phù hợp và dùng access log metric để phân tích tổng thể.

### 5.3. Dry run trước khi enforcement

Có thể bật chế độ dry run để quan sát request nào sẽ bị giới hạn mà chưa thực sự trì hoãn hoặc từ chối:

```nginx
http {
    limit_req_dry_run on;

    limit_req_zone $binary_remote_addr
        zone=api_per_ip:10m
        rate=10r/s;

    server {
        location /api/ {
            limit_req zone=api_per_ip burst=20;
            proxy_pass http://api_backend;
        }
    }
}
```

Trong dry run, Nginx vẫn cập nhật trạng thái và ghi nhận số request vượt ngưỡng trong zone, nhưng không thực thi việc giới hạn. Directive này có từ Nginx 1.17.1.

Nên chạy dry run trong khoảng thời gian đại diện cho traffic thật, bao gồm giờ cao điểm và các batch job. Dùng kết quả để điều chỉnh rate/burst trước khi chuyển sang enforcement. Dry run không thay thế load test vì backend vẫn nhận các request vượt ngưỡng.

### 5.4. Ghi trạng thái qua biến $limit_req_status

Biến `$limit_req_status` có từ Nginx 1.17.6. Các giá trị có thể gặp:

| Giá trị | Ý nghĩa |
|---|---|
| `PASSED` | Request không bị trì hoãn hoặc từ chối |
| `DELAYED` | Request được trì hoãn do rate limit |
| `REJECTED` | Request bị từ chối |
| `DELAYED_DRY_RUN` | Request lẽ ra bị trì hoãn nhưng dry run chỉ ghi nhận |
| `REJECTED_DRY_RUN` | Request lẽ ra bị từ chối nhưng dry run chỉ ghi nhận |

Có thể đưa biến này vào access log:

```nginx
http {
    log_format rate_diag
        '$time_iso8601 status=$status '
        'client=$remote_addr method=$request_method uri=$uri '
        'limit_req=$limit_req_status '
        'request_time=$request_time upstream_time=$upstream_response_time';

    access_log /var/log/nginx/rate-limit.log rate_diag;
}
```

Khi đánh giá dry run, đếm các trạng thái `DELAYED_DRY_RUN` và `REJECTED_DRY_RUN` theo route, IP hoặc nhóm client. Không ghi Authorization, cookie hoặc token vào log. Nếu cần giữ log chi tiết trong production, cần dự trù dung lượng và rotation.

### 5.5. Chuyển từ dry run sang enforcement

Quy trình triển khai gợi ý:

1. Khai báo zone và áp dụng `limit_req` với `limit_req_dry_run on`.
2. Ghi `$limit_req_status` vào access log.
3. Quan sát traffic thường ngày, giờ cao điểm, client NAT và batch job.
4. Điều chỉnh key, rate, burst và delay dựa trên số liệu.
5. Chuyển `limit_req_dry_run off` hoặc bỏ directive dry run để bật giới hạn.
6. Theo dõi 429/503, độ trễ, error rate và phản hồi của client sau khi enforcement.

Không chuyển thẳng sang enforcement chỉ dựa trên một lần thử ngắn hoặc một địa chỉ client.
## 6. Xác định đúng địa chỉ client phía sau load balancer

Giới hạn theo `$binary_remote_addr` chỉ chính xác nếu biến này đại diện cho địa chỉ client thật. Khi Nginx đứng sau load balancer, ingress hoặc reverse proxy khác, `$remote_addr` mặc định có thể là địa chỉ của proxy trung gian. Khi đó, tất cả người dùng đi qua cùng proxy có thể dùng chung một key và bị giới hạn như một client.

Nếu proxy tin cậy gửi `X-Forwarded-For`, cấu hình Real IP module với đúng dải địa chỉ proxy:

```nginx
http {
    set_real_ip_from 10.20.0.0/16;
    real_ip_header X-Forwarded-For;
    real_ip_recursive on;

    limit_req_zone $binary_remote_addr
        zone=per_client:10m
        rate=10r/s;
}
```

- `set_real_ip_from` chỉ định các proxy được phép cung cấp địa chỉ client thay thế.
- `real_ip_header` chọn header chứa địa chỉ.
- `real_ip_recursive on` cho phép Nginx tìm địa chỉ client phù hợp trong chuỗi địa chỉ khi header được proxy tin cậy xây dựng đúng.

Chỉ khai báo CIDR của proxy thực sự nằm trong hạ tầng kiểm soát. Không đặt `set_real_ip_from 0.0.0.0/0` hoặc tin mọi header `X-Forwarded-For` từ Internet; client có thể tự giả mạo header và thay đổi key để né giới hạn hoặc làm người khác bị giới hạn.

Sau khi cấu hình Real IP, kiểm tra `$remote_addr` trong access log từ nhiều đường truy cập khác nhau. Kiểm tra `nginx -V` để xác nhận binary có module Real IP nếu cần chức năng này. Nếu không có proxy phía trước, dùng `$binary_remote_addr` trực tiếp.

## 7. Phối hợp rate limit với các giới hạn khác

`limit_req` kiểm soát tốc độ xử lý request. Nó không trực tiếp giới hạn số kết nối đang mở hoặc số byte response được gửi.

### 7.1. limit_conn giới hạn kết nối đồng thời

Module `ngx_http_limit_conn_module` dùng `limit_conn_zone` và `limit_conn` để giới hạn số kết nối đồng thời theo key:

```nginx
http {
    limit_conn_zone $binary_remote_addr zone=per_ip_conn:10m;

    server {
        location /downloads/ {
            limit_conn per_ip_conn 3;
            proxy_pass http://download_backend;
        }
    }
}
```

`limit_conn` hữu ích khi một client mở quá nhiều request hoặc kết nối đồng thời. Nginx chỉ tính một kết nối khi request đã được đọc hết header và đang được xử lý. Với HTTP/2 và HTTP/3, mỗi request đồng thời được tính như một kết nối riêng cho mục đích của module này.

`limit_req` cũng chỉ có thể đánh giá sau khi Nginx đã đọc và phân tích request header. Vì vậy, các directive này không thay thế biện pháp xử lý kết nối gửi header chậm hoặc không hoàn tất; hãy đánh giá thêm `client_header_timeout`, giới hạn kết nối ở tầng mạng và capacity của worker.

### 7.2. limit_rate giới hạn tốc độ gửi response

`limit_rate` giới hạn tốc độ truyền response body theo từng request. Nếu client mở nhiều request/kết nối đồng thời, tổng tốc độ có thể là bội số của mức đã đặt:

```nginx
location /downloads/ {
    limit_rate 500k;
    proxy_pass http://download_backend;
}
```

Directive này điều tiết byte/giây, không giới hạn số request/giây. Dùng nó khi muốn kiểm soát băng thông response; lưu ý nhiều request song song có thể làm tổng băng thông tăng tương ứng. Dùng `limit_req` khi muốn kiểm soát tốc độ request.

### 7.3. Chọn đúng công cụ

| Nhu cầu | Cơ chế |
|---|---|
| Giới hạn số request trong một khoảng thời gian | `limit_req_zone` + `limit_req` |
| Giới hạn số request/kết nối đang xử lý đồng thời | `limit_conn_zone` + `limit_conn` |
| Giới hạn tốc độ truyền response body | `limit_rate` |
| Giới hạn số lần thao tác theo tài khoản hoặc gói dịch vụ | Quota ở ứng dụng hoặc API gateway có danh tính đã xác thực |
| Chặn lưu lượng mạng ở tầng kết nối/IP | Firewall, load balancer hoặc hệ thống chống DDoS phù hợp |

Rate limit theo IP không tương đương quota theo tài khoản. Một địa chỉ IP có thể đại diện cho cả văn phòng, trường học hoặc mạng di động; ngược lại, một người dùng có thể đổi IP. Quota theo account, tenant hoặc gói dịch vụ nên được thực thi tại lớp có danh tính đã xác thực và dữ liệu nghiệp vụ.

### 7.4. Áp dụng nhiều lớp bảo vệ

Ví dụ endpoint tải xuống vừa giới hạn tốc độ request vừa giới hạn số kết nối:

```nginx
http {
    limit_req_zone $binary_remote_addr zone=download_rate:10m rate=5r/s;
    limit_conn_zone $binary_remote_addr zone=download_conn:10m;

    server {
        location /downloads/ {
            limit_req zone=download_rate burst=10 nodelay;
            limit_conn download_conn 3;
            limit_rate 500k;
            proxy_pass http://download_backend;
        }
    }
}
```

Ba directive kiểm soát ba khía cạnh khác nhau. Kiểm tra tổng capacity của backend và băng thông khi đặt các giới hạn cùng lúc; giới hạn theo IP cũng có thể làm nhiều người dùng chung NAT bị ảnh hưởng.

## 8. Chọn policy key và rate theo nghiệp vụ

Một rate hợp lý phụ thuộc vào chi phí endpoint, thời gian xử lý backend, hành vi client và traffic nền. Không lấy cùng một rate áp dụng cho mọi API.

### 8.1. Phân loại endpoint

| Nhóm endpoint | Đặc điểm | Hướng chọn policy |
|---|---|---|
| Đăng nhập, gửi OTP, reset mật khẩu | Nhạy cảm với brute force và chi phí gửi SMS/email | Rate thấp theo IP; bổ sung giới hạn theo tài khoản trong ứng dụng |
| API đọc thông thường | Có thể có nhiều request ngắn từ UI | Rate cao hơn, burst vừa phải |
| Tìm kiếm, truy vấn nặng | Tốn CPU hoặc database | Rate thấp hơn API đọc đơn giản; có thể có giới hạn tổng |
| Upload/download | Tốn băng thông và kết nối lâu | Kết hợp request rate, connection count và byte rate |
| Health check | Tần suất đều từ hệ thống giám sát | Đặt policy riêng hoặc không áp dụng rate limit nếu có lý do vận hành rõ |

### 8.2. Cẩn thận với NAT và IPv6

Nhiều người dùng phía sau một địa chỉ NAT dùng chung key. Nếu rate quá thấp, người dùng hợp lệ có thể cùng bị giới hạn. Đối với IPv6, `$binary_remote_addr` sử dụng địa chỉ IPv6 đầy đủ; client có thể dùng nhiều địa chỉ trong một prefix. Nếu nghiệp vụ cần giới hạn theo prefix hoặc account, cần thiết kế key có chủ đích thay vì giả định một IP tương đương một người dùng.

Không lấy header do client tự gửi như `X-User-ID`, `X-Tenant-ID` làm key đáng tin cậy trước khi xác thực. Một client có thể tự đổi giá trị header để tạo key mới và né rate limit. Nếu cần giới hạn theo user/tenant, dùng danh tính do một thành phần tin cậy xác thực và cân nhắc triển khai quota trong ứng dụng hoặc API gateway.

### 8.3. Rate theo một IP và rate toàn dịch vụ

Có thể kết hợp zone theo IP với zone theo virtual host như ví dụ ở mục 3.2. Rate theo IP bảo vệ tính công bằng giữa client; rate theo server name bảo vệ tổng năng lực backend của một virtual host.

Các shared memory zone của Nginx được chia sẻ giữa worker trong cùng instance, không tự đồng bộ giữa nhiều máy Nginx. Nếu một load balancer phân phối client tới nhiều Nginx node, mỗi node có trạng thái riêng; giới hạn thực tế trên toàn cụm có thể cao hơn giới hạn cấu hình trên một node.

Nếu cần một quota nhất quán toàn cụm hoặc theo account, dùng rate limiter tập trung hoặc cơ chế quota ở ứng dụng/API gateway. Không coi zone local của Nginx là bộ đếm phân tán.

## 9. Cấu hình hoàn chỉnh tham khảo

Ví dụ dưới đây áp dụng rate theo IP cho login, rate theo IP và tổng virtual host cho API, đồng thời trả 429 khi vượt giới hạn:

```nginx
http {
    # Chỉ bật các dòng Real IP nếu Nginx nhận request từ proxy tin cậy.
    # Thay CIDR bằng dải mạng thực tế của load balancer/ingress.
    # set_real_ip_from 10.20.0.0/16;
    # real_ip_header X-Forwarded-For;
    # real_ip_recursive on;

    limit_req_zone $binary_remote_addr
        zone=login_per_ip:10m
        rate=10r/m;

    limit_req_zone $binary_remote_addr
        zone=api_per_ip:20m
        rate=20r/s;

    limit_req_zone $server_name
        zone=api_per_vhost:10m
        rate=500r/s;

    limit_req_status 429;
    limit_req_log_level warn;

    log_format rate_diag
        '$time_iso8601 status=$status '
        'client=$remote_addr method=$request_method uri=$uri '
        'limit_req=$limit_req_status '
        'request_time=$request_time upstream_time=$upstream_response_time';

    access_log /var/log/nginx/rate-limit.log rate_diag;

    upstream auth_backend {
        server 127.0.0.1:9001;
    }

    upstream api_backend {
        server 127.0.0.1:9002;
        server 127.0.0.1:9003;
    }

    server {
        listen 80;
        server_name api.example.test;

        location /login/ {
            limit_req zone=login_per_ip burst=2 nodelay;
            proxy_pass http://auth_backend;
        }

        location /api/ {
            limit_req zone=api_per_ip burst=40 delay=10;
            limit_req zone=api_per_vhost burst=100 nodelay;
            proxy_pass http://api_backend;
        }

        location /healthz {
            access_log off;
            return 200 "ok\n";
        }
    }
}
```

Trước khi áp dụng, điều chỉnh địa chỉ upstream, rate, burst, CIDR proxy tin cậy và đường dẫn log theo môi trường. Trong ví dụ, rate login là 10 request/phút trên mỗi IP; API có 20 request/giây trên mỗi IP và 500 request/giây cho virtual host. Đây là thông số minh họa, không phải giá trị khuyến nghị chung.
## 10. Lab: quan sát burst, dry run và trạng thái giới hạn

Lab tạo một backend HTTP nhỏ và đặt Nginx phía trước để quan sát request được pass hoặc reject. Các lệnh là hướng dẫn thực hành; chưa chạy trên môi trường thực tế khi biên soạn bài.

### 10.1. Chạy backend thử nghiệm

Chạy Node.js backend trên loopback:

```bash
node -e '
const http = require("http");

http.createServer((req, res) => {
  res.writeHead(200, { "Content-Type": "text/plain" });
  res.end("backend received " + req.url + "\n");
}).listen(19000, "127.0.0.1", () => {
  console.log("rate limit lab backend on 127.0.0.1:19000");
});
'
```

Backend trả 200 cho mỗi request tới được upstream. Điều này giúp phân biệt request bị Nginx từ chối với request đã được chuyển tiếp.

### 10.2. Khai báo zone và log

Trong context `http`, cấu hình:

```nginx
http {
    limit_req_zone $binary_remote_addr
        zone=lab_per_ip:10m
        rate=2r/s;

    limit_req_dry_run on;
    limit_req_status 429;
    limit_req_log_level notice;

    log_format rate_lab
        '$time_iso8601 status=$status '
        'uri=$uri client=$remote_addr '
        'limit_req=$limit_req_status '
        'request_time=$request_time';

    access_log /var/log/nginx/rate-lab.log rate_lab;

    upstream rate_lab_backend {
        server 127.0.0.1:19000;
    }

    server {
        listen 127.0.0.1:18080;
        server_name rate-lab.test;

        location / {
            limit_req zone=lab_per_ip burst=3 nodelay;
            proxy_pass http://rate_lab_backend;
        }
    }
}
```

Với `rate=2r/s`, một key có tốc độ trung bình hai request mỗi giây. `burst=3 nodelay` cho phép một đợt ngắn vượt rate đi ngay trong phần burst. `limit_req_dry_run on` ghi nhận request vượt ngưỡng nhưng chưa thực sự chặn.

Nếu Nginx đã có khối `http` trong file chính, hãy đặt các directive `limit_req_zone`, `limit_req_dry_run`, `log_format` và `upstream` vào khối đó; không lồng một `http` thứ hai bên trong.

### 10.3. Kiểm tra và tạo burst

Kiểm tra cú pháp rồi reload:

```bash
sudo nginx -t
sudo nginx -s reload
```

Gửi nhiều request đồng thời từ cùng máy:

```bash
seq 1 12 | xargs -P12 -I{} sh -c \
  'curl -s -o /dev/null -w "%{http_code} %{time_total}\n" http://127.0.0.1:18080/request-{}'
```

Trong dry run, response vẫn được chuyển tới backend, nên có thể tất cả request đều nhận 200. Vì ví dụ này dùng `nodelay`, request vượt burst sẽ được ghi là `REJECTED_DRY_RUN`; nếu thử chế độ có trì hoãn, trạng thái `DELAYED_DRY_RUN` cũng có thể xuất hiện.

Xem log:

```bash
tail -n 30 /var/log/nginx/rate-lab.log
```

Các request trong lab đều đến từ cùng loopback IP nên cùng dùng một key. Điều này giúp thấy rõ một client dùng burst như thế nào; không suy luận kết quả này cho nhiều client IP.

### 10.4. Bật enforcement

Sau khi quan sát dry run, đổi:

```nginx
limit_req_dry_run off;
```

Chạy lại:

```bash
sudo nginx -t
sudo nginx -s reload

seq 1 12 | xargs -P12 -I{} sh -c \
  'curl -s -o /dev/null -w "%{http_code} %{time_total}\n" http://127.0.0.1:18080/request-{}'
```

Lúc này request vượt burst có thể nhận HTTP 429 do `limit_req_status 429`. Các request trong burst được chuyển tiếp ngay vì có `nodelay`. Trạng thái access log có thể là `PASSED`, `REJECTED` hoặc giá trị tương ứng theo kết quả xử lý.

### 10.5. So sánh delay với nodelay

Đổi location thành:

```nginx
location / {
    limit_req zone=lab_per_ip burst=3;
    proxy_pass http://rate_lab_backend;
}
```

Chạy lại cùng burst. Các request vượt rate nhưng vẫn trong burst sẽ bị trì hoãn, do đó thời gian phản hồi có thể tăng. Sau đó thử:

```nginx
location / {
    limit_req zone=lab_per_ip burst=3 delay=1;
    proxy_pass http://rate_lab_backend;
}
```

So sánh số request được chuyển tiếp ngay, số request bị trì hoãn và số request bị từ chối. Giữ nguyên tốc độ tạo tải và backend để kết quả có thể so sánh.

### 10.6. Dọn lab

Dừng Node.js bằng `Ctrl+C`. Gỡ riêng server block, upstream, zone và log format được thêm; chạy `nginx -t` rồi reload cấu hình hợp lệ. Chỉ xóa file log lab và cấu hình do bạn tạo sau khi không còn tham chiếu. Không xóa file log hoặc zone production.

## 11. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| `unknown directive "limit_req_zone"` | Binary không có module HTTP limit request hoặc cấu hình được nạp bằng binary khác | Kiểm tra `nginx -V` và build options |
| `limit_req_zone` không được phép ở context hiện tại | Đặt trong `server` hoặc `location` | Chuyển directive vào `http` |
| Zone không tồn tại | Tên trong `limit_req zone=...` không khớp `zone=...` | So sánh tên zone trong hai directive |
| Tất cả người dùng bị giới hạn chung | Nginx chỉ thấy IP load balancer/proxy | Cấu hình Real IP với đúng proxy tin cậy và kiểm tra `$remote_addr` |
| Không thấy request bị từ chối dù vượt ngưỡng | `limit_req_dry_run on` vẫn đang bật | Kiểm tra dry run và `$limit_req_status` |
| Người dùng hợp lệ nhận 429 | Rate/burst quá thấp hoặc nhiều người dùng chung NAT | Phân tích key, route và traffic giờ cao điểm |
| Request vẫn bị giới hạn sau khi thêm limit ở location | Directive hiện tại thay thế nhóm kế thừa ở cấp cha | Khai báo đầy đủ mọi zone cần áp dụng tại location |
| Zone đầy hoặc lỗi tạo state | Quá nhiều key duy nhất hoặc zone quá nhỏ | Đo cardinality, xem error log và tăng zone có tính toán |
| Error log tăng nhanh | `limit_req_log_level` quá chi tiết hoặc bị nhiều request vượt ngưỡng | Điều chỉnh log level và theo dõi bằng access log |
| Client retry liên tục sau 429 | Client không backoff hoặc không hiểu response code | Thiết kế retry có exponential backoff và jitter |

### Quy trình chẩn đoán

1. Chạy `nginx -t` để kiểm tra cấu hình và context.
2. Dùng `nginx -T` xác nhận zone và nơi áp dụng `limit_req`.
3. Kiểm tra `$remote_addr`, key thực tế và proxy tin cậy.
4. Xem `$limit_req_status` để phân biệt pass, delay, reject và dry run.
5. Đối chiếu status code, request rate, burst và latency.
6. Kiểm tra số key duy nhất, dung lượng zone và error log nếu zone có áp lực.
7. Nếu có nhiều Nginx node, xác nhận policy đang chạy theo từng node hay cần quota toàn cụm.

## 12. Bài tập tự kiểm tra và checklist

### Bài tập

1. **Context:** Có thể khai báo `limit_req_zone` trong `location` không?  
   **Đáp án:** không. Directive này chỉ thuộc context `http`; `limit_req` mới được đặt ở `http`, `server` hoặc `location`.

2. **Key:** Vì sao thường chọn `$binary_remote_addr` thay vì một key cố định?  
   **Đáp án:** mỗi IP có state riêng; key cố định sẽ tạo một bộ đếm dùng chung cho mọi client.

3. **Rate:** `10r/s` tương ứng khoảng cách trung bình bao nhiêu giữa các request?  
   **Đáp án:** khoảng 100 ms mỗi request.

4. **Rate theo phút:** `30r/m` tương đương bao nhiêu request mỗi giây?  
   **Đáp án:** 0,5 request/giây, tương ứng trung bình một request mỗi 2 giây.

5. **Burst:** `burst=5` không có `nodelay` có ý nghĩa gì?  
   **Đáp án:** Nginx chấp nhận tối đa phần excess trong burst và trì hoãn request vượt rate; excess vượt burst bị từ chối.

6. **nodelay:** `burst=5 nodelay` có tắt rate limit không?  
   **Đáp án:** không. Request trong burst được chuyển tiếp ngay, nhưng các slot burst vẫn được tính và chỉ phục hồi dần theo thời gian.

7. **delay:** `burst=10 delay=3` xử lý request excess thế nào?  
   **Đáp án:** ba request excess đầu được chuyển tiếp ngay, phần excess tiếp theo bị trì hoãn cho tới khi vượt burst thì bị từ chối.

8. **Dry run:** `REJECTED_DRY_RUN` có nghĩa client đã nhận 429 không?  
   **Đáp án:** không. Đó là request lẽ ra bị từ chối nhưng dry run chỉ ghi nhận, request vẫn được xử lý.

9. **Load balancer:** Vì sao mọi client có thể dùng chung một rate key khi Nginx đứng sau proxy?  
   **Đáp án:** `$remote_addr` có thể là địa chỉ proxy. Cần cấu hình Real IP chỉ cho các proxy tin cậy.

10. **Nhiều node:** Zone của một Nginx instance có tự chia sẻ state với instance khác không?  
    **Đáp án:** không. Shared memory zone chỉ chia sẻ giữa worker của cùng instance; quota toàn cụm cần cơ chế tập trung.

### Checklist triển khai

- [ ] `limit_req_zone` được khai báo trong context `http`.
- [ ] `limit_req` tham chiếu đúng tên zone.
- [ ] Key đại diện cho client hoặc nhóm cần giới hạn.
- [ ] Nếu có reverse proxy phía trước, Real IP chỉ tin proxy/CIDR đã xác minh.
- [ ] Rate và burst dựa trên capacity backend và traffic thực.
- [ ] Đã chọn rõ hành vi delay, `nodelay` hoặc `delay=N`.
- [ ] Các location có `limit_req` riêng đã khai báo đủ mọi zone cần thiết.
- [ ] Đã đánh giá tác động NAT, IPv6 và client hợp lệ.
- [ ] Dry run được dùng trước enforcement khi thay đổi policy quan trọng.
- [ ] Access log có `$limit_req_status` nhưng không chứa token/cookie nhạy cảm.
- [ ] `limit_req_status` phù hợp contract API; client có backoff khi gặp 429.
- [ ] Đã phân biệt request rate, concurrent connections và bandwidth.
- [ ] Đã kiểm tra zone size, số key và error log.
- [ ] Đã xác định rate limit là per-instance hay cần quota toàn cụm.
- [ ] `nginx -t` thành công trước reload.

Tài liệu tham khảo chính thức:

- [Nginx — ngx_http_limit_req_module](https://nginx.org/en/docs/http/ngx_http_limit_req_module.html): `limit_req_zone`, `limit_req`, burst, delay, nodelay, dry run, status và log level.
- [Nginx — ngx_http_limit_conn_module](https://nginx.org/en/docs/http/ngx_http_limit_conn_module.html): giới hạn kết nối đồng thời theo key.
- [Nginx — ngx_http_core_module](https://nginx.org/en/docs/http/ngx_http_core_module.html): `limit_rate` và giới hạn tốc độ truyền response.
- [Nginx — ngx_http_realip_module](https://nginx.org/en/docs/http/ngx_http_realip_module.html): xác định địa chỉ client khi đứng sau proxy tin cậy.
- [Nginx Community Blog — Rate Limiting with NGINX](https://blog.nginx.org/blog/rate-limiting-nginx): giải thích leaky bucket, burst và nodelay bằng ví dụ.

**Ghi nhớ:** `limit_req_zone` tạo shared memory state theo key và rate; `limit_req` áp dụng zone vào route. `burst` cho phép excess trong giới hạn, `nodelay` chuyển burst ngay còn `delay` cho chọn ngưỡng trước khi trì hoãn. Hãy xác định đúng client IP, chạy dry run, ghi `$limit_req_status` và điều chỉnh policy dựa trên traffic cùng capacity backend.
