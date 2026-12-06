# Lỗi 429 hoặc 503 phát sinh từ chính sách giới hạn lưu lượng

## 1. Hiểu đúng nguồn gốc của 429 và 503

Trong chương **Khắc phục sự cố** của module **NETWORK_PROXY_NGINX**, người học thực hành cấu hình Nginx làm web server và reverse proxy với virtual host, location, upstream, cân bằng tải và TLS/HTTPS. Phạm vi module còn mở rộng sang cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước các backend.

Khi Nginx trả về HTTP 429 hoặc 503, một nguyên nhân có thể là chính sách giới hạn lưu lượng. Nhưng hai status này cũng có thể đến từ ứng dụng, upstream, gateway khác hoặc tình trạng tài nguyên máy chủ. Không nên chỉ nhìn status ở client rồi kết luận Nginx đã rate limit.

Hai module HTTP thường được dùng để giới hạn request:

- `ngx_http_limit_req_module` giới hạn tốc độ xử lý request theo một khóa, thường là IP client.
- `ngx_http_limit_conn_module` giới hạn số request đang được xử lý đồng thời theo một khóa.

Cả hai module mặc định trả 503 khi từ chối request. Có thể cấu hình status riêng bằng `limit_req_status` và `limit_conn_status`, thường đặt 429 cho chính sách giới hạn theo client.

| Status | Ý nghĩa trong ngữ cảnh giới hạn | Ví dụ |
| --- | --- | --- |
| 429 Too Many Requests | Client đã vượt giới hạn request hoặc concurrency theo chính sách | Vượt quota theo IP, user hoặc API key |
| 503 Service Unavailable | Dịch vụ tạm thời không thể đáp ứng hoặc đang bảo vệ năng lực tổng thể | Giới hạn tổng tải server, upstream quá tải hoặc bảo trì |

`429` được định nghĩa trong RFC 6585 cho trường hợp client gửi quá nhiều request trong một khoảng thời gian. Response có thể kèm `Retry-After` để hướng dẫn thời điểm thử lại. Nginx không tự tính thời gian retry phù hợp với quota của ứng dụng; nếu cần header này, phải xác định chính sách và cấu hình response tương ứng.

`503` không đồng nghĩa chắc chắn backend đã chết. Nginx cũng có thể trả 503 do `limit_req` hoặc `limit_conn` đang dùng status mặc định, do shared zone không thể cấp phát trạng thái mới, hoặc do cấu hình khác. Cần xác định thành phần nào tạo response.

Sau bài này, bạn có thể:

1. Phân biệt giới hạn tốc độ request với giới hạn request đồng thời.
2. Giải thích leaky bucket, burst, delay và nodelay.
3. Hiểu đơn vị được đếm bởi `limit_conn`.
4. Cấu hình shared memory zone và chọn key phù hợp.
5. Phân biệt status mặc định 503 với status 429 tùy chỉnh.
6. Bật dry-run để quan sát trước khi chặn traffic.
7. Dùng error log, access log và biến trạng thái limiter để xác định nguồn 429/503.
8. Phân biệt response do Nginx từ chối với response từ upstream.
9. Kiểm tra ảnh hưởng của proxy, IPv4/IPv6, HTTP/2 và nhiều Nginx replica.
10. Tái hiện và xử lý sự cố trong lab có backend chậm.

## 2. Hai cơ chế giới hạn khác nhau

### 2.1. limit_req: giới hạn tốc độ request

`limit_req` kiểm soát số request được xử lý theo tốc độ trung bình cho từng key. Module dùng thuật toán leaky bucket: request đến quá nhanh có thể bị trì hoãn để phân phối theo tốc độ cấu hình; khi phần vượt quá burst capacity, request bị từ chối.

Ví dụ:

```nginx
http {
    limit_req_zone $binary_remote_addr zone=per_ip_rate:10m rate=5r/s;

    server {
        location /api/ {
            limit_req zone=per_ip_rate burst=10;
            proxy_pass http://api_backend;
        }
    }
}
```

Trong ví dụ:

- `$binary_remote_addr` là key, thường đại diện địa chỉ client.
- `zone=per_ip_rate:10m` tạo shared memory zone tên per_ip_rate với dung lượng 10 MB.
- `rate=5r/s` đặt tốc độ trung bình 5 request mỗi giây cho mỗi key.
- `burst=10` cho phép tối đa 10 request vượt tốc độ tức thời được giữ trong phần burst.
- Nếu phần vượt quá burst capacity, Nginx từ chối request.

Tốc độ 5r/s không có nghĩa mỗi giây chỉ có đúng 5 request được chấp nhận theo từng cửa sổ đồng hồ. Đây là giới hạn tốc độ trung bình theo cơ chế leaky bucket. Burst cho phép traffic đến dồn trong thời gian ngắn mà không phải từ chối ngay tất cả request.

### 2.2. burst và hàng đợi

Không có `burst`, request đến vượt tốc độ sẽ bị từ chối ngay. Khi khai báo burst, Nginx có thể trì hoãn các request vượt tốc độ để đưa chúng về nhịp xử lý cho phép.

Ví dụ:

```nginx
limit_req zone=per_ip_rate burst=10;
```

Theo mặc định, request vượt tốc độ được trì hoãn. Khi hàng đợi đã đầy, request mới bị từ chối.

```text
Request đến nhanh
      |
      v
Leaky bucket theo key
      |
      +-- Trong nhịp cho phép --> xử lý ngay
      |
      +-- Vượt nhịp, còn burst --> chờ được xử lý
      |
      +-- Vượt burst capacity --> từ chối
```

Burst không làm tăng tốc độ trung bình dài hạn. Nó chỉ hấp thụ đợt tăng traffic ngắn hạn.

### 2.3. nodelay và delay

`nodelay` cho phép các request nằm trong burst được chuyển tiếp ngay, thay vì chờ lần lượt theo tốc độ cấu hình:

```nginx
limit_req zone=per_ip_rate burst=10 nodelay;
```

Nginx vẫn ghi nhận phần burst đã sử dụng. Các request tiếp theo vẫn chịu giới hạn; `nodelay` không tắt rate limit và không cho phép traffic vô hạn.

Tham số `delay=number` (có từ Nginx 1.15.7) xác định ngưỡng mà từ đó các request vượt tốc độ bắt đầu bị trì hoãn. Mặc định ngưỡng này bằng 0, nghĩa là mọi request vượt tốc độ đều bị trì hoãn trừ khi dùng `nodelay`.

| Cấu hình | Hành vi |
| --- | --- |
| Không có burst | Request vượt tốc độ bị từ chối |
| `burst=10` | Cho phép tối đa 10 request vượt nhịp vào phần chờ |
| `burst=10 nodelay` | Request trong burst được chuyển tiếp ngay |
| `burst=10 delay=5` | Phần vượt tốc độ được chuyển ngay trong ngưỡng delay; phần vượt ngưỡng có thể bị trì hoãn |
| Vượt burst capacity | Request bị từ chối theo status cấu hình |

Chọn delay theo latency budget của API. Hàng đợi lớn có thể làm request chậm đến mức client timeout, dù Nginx chưa trả 429/503.

### 2.4. limit_conn: giới hạn request đang được xử lý đồng thời

`limit_conn` giới hạn số request đang được xử lý theo key:

```nginx
http {
    limit_conn_zone $binary_remote_addr zone=per_ip_conn:10m;

    server {
        location /downloads/ {
            limit_conn per_ip_conn 4;
            proxy_pass http://download_backend;
        }
    }
}
```

Trong HTTP module, không phải mọi socket đều được tính. Một connection chỉ được tính khi nó có request đang được server xử lý và Nginx đã đọc xong toàn bộ request header.

Vì vậy:

- Socket keep-alive đang idle không được tính như một request đang xử lý.
- Request đang chạy upstream hoặc đang gửi response được tính trong thời gian xử lý.
- Trong HTTP/2 và HTTP/3, mỗi request đồng thời được tính như một connection riêng cho mục đích module này.
- `limit_conn` không phải phép đếm TCP socket thuần túy.

Điểm này đặc biệt quan trọng khi điều tra 503 hoặc 429 ở website dùng HTTP/2. Một client chỉ mở một TCP connection vẫn có thể gửi nhiều request đồng thời và chạm giới hạn `limit_conn`.

### 2.5. Có thể áp dụng nhiều giới hạn cùng lúc

Nginx có thể áp dụng nhiều `limit_req` hoặc `limit_conn` theo các key khác nhau:

```nginx
http {
    limit_req_zone $binary_remote_addr zone=perip:10m rate=1r/s;
    limit_req_zone $server_name zone=perserver:10m rate=500r/s;

    limit_conn_zone $binary_remote_addr zone=perip_conn:10m;
    limit_conn_zone $server_name zone=perserver_conn:10m;

    server {
        limit_req zone=perip burst=5 nodelay;
        limit_req zone=perserver burst=100;

        limit_conn perip_conn 20;
        limit_conn perserver_conn 1000;
    }
}
```

Cấu hình này minh họa bốn lớp giới hạn:

- Tốc độ request theo từng IP.
- Tốc độ request tổng thể theo virtual host.
- Request đồng thời theo từng IP.
- Request đồng thời tổng thể theo virtual host.

Nếu bất kỳ giới hạn nào bị vượt, request có thể bị từ chối. Hãy đặt tên zone và ghi log đủ rõ để biết chính sách nào đang kích hoạt.

Đừng nhầm `limit_req` với `limit_rate`. `limit_req` giới hạn tốc độ request đến Nginx theo key. `limit_rate` giới hạn tốc độ truyền response body tới một client; nó không giới hạn số request mỗi giây và không thay thế rate limiter.

### 2.6. Quy tắc kế thừa

Các directive `limit_req` và `limit_conn` được kế thừa từ cấp cấu hình trước nếu và chỉ nếu cấp hiện tại không khai báo directive cùng loại.

Ví dụ, nếu server có `limit_req` nhưng một location khai báo thêm một `limit_req` khác, location đó không tự động kế thừa các `limit_req` từ server. Cần khai báo lại các giới hạn cần áp dụng hoặc dùng include chung.

Quy tắc này có thể khiến một location tưởng như đang được bảo vệ nhưng thực tế không còn áp dụng chính sách ở cấp server. Kiểm tra cấu hình đã hợp nhất bằng `nginx -T` và đọc đúng location xử lý request.

## 3. Chọn key và shared memory zone

### 3.1. Key quyết định ai bị giới hạn

Key xác định nhóm request dùng chung một bộ đếm.

| Key | Phạm vi giới hạn | Khi phù hợp |
| --- | --- | --- |
| `$binary_remote_addr` | Mỗi địa chỉ IP | API công khai chưa có danh tính người dùng |
| `$server_name` | Mỗi virtual host | Giới hạn tổng theo website |
| Biến user ID đã xác thực | Mỗi người dùng | API đã xác thực và có biến định danh ổn định |
| Kết hợp IP và route | Mỗi IP trên từng nhóm API | Khi endpoint có quota khác nhau |

Không dùng header tùy ý do client gửi làm key tin cậy. Client có thể thay giá trị liên tục để tạo nhiều key, né quota hoặc làm shared zone tăng số trạng thái.

### 3.2. Vì sao thường dùng binary_remote_addr?

`$binary_remote_addr` là dạng nhị phân của địa chỉ client:

- IPv4 chiếm 4 byte.
- IPv6 chiếm 16 byte.

Nó gọn hơn dạng chuỗi `$remote_addr` và là lựa chọn phổ biến cho zone theo IP.

Ví dụ:

```nginx
limit_req_zone $binary_remote_addr zone=per_ip:10m rate=10r/s;
limit_conn_zone $binary_remote_addr zone=per_ip_conn:10m;
```

### 3.3. Khi Nginx đứng sau reverse proxy

Nếu Nginx đứng sau load balancer, `$remote_addr` có thể là IP của load balancer. Khi đó, giới hạn theo IP có thể áp dụng chung cho tất cả người dùng đi qua cùng proxy, dẫn tới nhiều 429/503 giả do gom tất cả client thành một key.

Phải cấu hình Real IP module với danh sách proxy tin cậy trước khi dùng `$binary_remote_addr`:

```nginx
http {
    set_real_ip_from 192.0.2.10;
    set_real_ip_from 2001:db8:100::10;
    real_ip_header X-Forwarded-For;
    real_ip_recursive on;

    limit_req_zone $binary_remote_addr zone=per_client:10m rate=10r/s;
}
```

Chỉ khai báo CIDR của proxy thực sự tin cậy. Không dùng `set_real_ip_from 0.0.0.0/0` hoặc tin mọi nguồn. Nếu không có ranh giới tin cậy, client có thể giả mạo XFF để né rate limit hoặc làm sai log.

### 3.4. Empty key không được tính

Nếu giá trị key rỗng, request không được tính trong shared zone. Điều này quan trọng khi dùng biến user ID hoặc header tùy chọn.

Ví dụ một biến user ID chỉ được tạo sau authentication. Nếu request chưa xác thực khiến biến rỗng và vẫn đi vào location có limiter theo biến đó, request có thể không được tính. Cần tạo fallback key hoặc tách location/phase để bảo đảm mọi request thuộc đúng nhóm quota.

Không dùng token thô làm key. Nếu cần quota theo user, dùng định danh nội bộ ổn định sau xác thực.

### 3.5. Zone là shared memory trong một Nginx instance

Các worker của cùng một Nginx instance dùng chung trạng thái zone, nên request vào các worker khác nhau vẫn được tính trong cùng bucket.

Tuy nhiên, nhiều Nginx replica trên các máy hoặc container khác nhau không tự chia sẻ bộ đếm này. Nếu client phân phối request qua nhiều replica, giới hạn theo IP có thể được nhân lên theo số replica. Muốn quota toàn cụm, cần sticky routing có chủ đích hoặc một hệ thống rate limit tập trung ở tầng phù hợp.

### 3.6. Dung lượng zone

Shared memory zone lưu trạng thái theo từng key. Zone quá nhỏ có thể không chứa đủ key khi có nhiều client hoặc key thay đổi liên tục.

Với `limit_req_zone`, khi zone đầy Nginx có thể loại trạng thái ít được dùng gần đây; nếu vẫn không thể tạo trạng thái mới, request bị kết thúc bằng lỗi. Với `limit_conn_zone`, khi không còn chỗ lưu trạng thái, request tiếp theo có thể bị trả lỗi.

Nếu nhiều client bất ngờ nhận 503 dù không vượt quota, kiểm tra error log để tìm lỗi cấp phát zone và đánh giá:

- Số key đồng thời.
- Kích thước zone.
- Key có cardinality cao hay bị client kiểm soát không.
- Nhiều location/virtual host có dùng chung zone không.
- Có cần tách zone theo chính sách không.

Không tăng zone size một cách mù quáng nếu nguyên nhân là key do client tự thay đổi.

## 4. Phân biệt 429 và 503 trong cấu hình Nginx

### 4.1. Status mặc định

Nginx mặc định trả 503 khi `limit_req` từ chối request:

```nginx
limit_req_status 503;
```

Nginx cũng mặc định trả 503 khi `limit_conn` từ chối request:

```nginx
limit_conn_status 503;
```

Do đó, một response 503 có thể là kết quả đúng của limiter, không nhất thiết là backend unavailable.

### 4.2. Chọn 429 cho giới hạn theo client

Nếu chính sách muốn báo rõ client đã gửi quá nhiều request, cấu hình:

```nginx
http {
    limit_req_status 429;
    limit_conn_status 429;

    limit_req_zone $binary_remote_addr zone=per_ip:10m rate=5r/s;
    limit_conn_zone $binary_remote_addr zone=per_ip_conn:10m;

    server {
        location /api/ {
            limit_req zone=per_ip burst=10 nodelay;
            limit_conn per_ip_conn 20;

            proxy_pass http://api_backend;
        }
    }
}
```

Sau khi vượt một trong hai giới hạn, Nginx trả 429. Client có thể hiểu đây là giới hạn theo chính sách và giảm tốc độ hoặc retry theo hướng dẫn API.

### 4.3. Khi nào nên giữ 503?

503 phù hợp hơn khi Nginx đang bảo vệ năng lực tổng thể của dịch vụ, ví dụ giới hạn số request đồng thời toàn virtual host để tránh cạn worker/backend. 429 thường phù hợp với quota của một client hoặc một user.

Không có một ánh xạ bắt buộc giữa directive và status. Điều quan trọng là API contract phải nhất quán:

- 429: client cần giảm tốc độ hoặc chờ quota hồi phục.
- 503: dịch vụ tạm thời không thể nhận thêm tải hoặc đang unavailable.
- Upstream có thể tự trả 429/503 theo chính sách riêng.
- Một gateway phía trước cũng có thể thay status hoặc tạo response riêng.

`limit_req_status` áp dụng cho các request bị từ chối bởi `limit_req` trong context tương ứng; `limit_conn_status` áp dụng cho `limit_conn`. Nếu cùng một location có nhiều zone cùng loại, status directive không chọn mã khác nhau theo từng zone. Muốn các nhóm policy trả status khác nhau, cần tách context/cấu hình hoặc xử lý response ở một tầng riêng.

### 4.4. Retry-After

RFC 6585 cho phép response 429 kèm `Retry-After`. Header này có thể là số giây chờ hoặc một HTTP date.

Nginx không tự tính thời điểm quota theo từng key và không tự thêm `Retry-After` chỉ vì dùng `limit_req_status 429`. Nếu API cần header này, hãy định nghĩa thời gian retry theo chính sách và tạo response phù hợp bằng tầng ứng dụng hoặc cấu hình response riêng. Không gửi một giá trị cố định nếu nó không phản ánh thời điểm quota có thể phục hồi.

Client nên:
- Tôn trọng `Retry-After` nếu có.
- Dùng exponential backoff và jitter khi không có hướng dẫn.
- Tránh retry liên tục ngay sau 429 hoặc 503.
- Không retry request không idempotent nếu chưa có cơ chế idempotency.

### 4.5. 429 không nên bị cache

Theo RFC 6585, response 429 không được cache. Kiểm tra CDN/reverse proxy phía trước không lưu hoặc tái sử dụng response 429 sai cách. Với response 503, cache behavior phụ thuộc cấu hình và semantics của tầng cache; không giả định giống 429.

## 5. Đọc log để xác định limiter nào đã kích hoạt

### 5.1. Error log của limit_req

Khi từ chối request, error log thường có thông điệp dạng:

```text
limiting requests, excess: 1.000 by zone "per_ip", client: 198.51.100.25, server: api.example.test, request: "GET /api/items HTTP/1.1", host: "api.example.test"
```

Từ log có thể xác định:

- `limiting requests`: limiter tốc độ request đã kích hoạt.
- `excess`: lượng request vượt trạng thái bucket tại thời điểm đó.
- `zone`: tên shared memory zone.
- `client`: địa chỉ client mà Nginx đang sử dụng.
- `request` và `host`: request bị giới hạn.

Thông điệp cụ thể có thể thay đổi theo phiên bản. Dấu hiệu quan trọng là cụm từ limiting requests và tên zone.

### 5.2. Error log của limit_conn

Khi vượt concurrency, error log thường có dạng:

```text
limiting connections by zone "per_ip_conn", client: 198.51.100.25, server: api.example.test, request: "GET /downloads/file.bin HTTP/1.1", host: "api.example.test"
```

Dấu hiệu `limiting connections by zone` cho biết `limit_conn` là cơ chế từ chối.

### 5.3. Điều chỉnh mức log

Cả hai module mặc định ghi sự kiện giới hạn ở mức `error`. Có thể đặt mức log:

```nginx
http {
    limit_req_log_level warn;
    limit_conn_log_level warn;
}
```

Với `limit_req_log_level`, request bị từ chối được ghi ở mức đã chọn; request bị trì hoãn được ghi thấp hơn một mức. Ví dụ chọn `warn` thì delay được ghi ở mức `info`.

Không nên bật log quá chi tiết trong thời gian dài nếu traffic rất lớn. Một đợt tấn công hoặc client lỗi có thể tạo lượng log lớn, gây áp lực disk và hệ thống thu thập.

### 5.4. Ghi trạng thái limiter trong access log

Từ Nginx 1.17.6, có thể dùng các biến:

- `$limit_req_status`: `PASSED`, `DELAYED`, `REJECTED`, `DELAYED_DRY_RUN` hoặc `REJECTED_DRY_RUN`.
- `$limit_conn_status`: `PASSED`, `REJECTED` hoặc `REJECTED_DRY_RUN`.

Ví dụ:

```nginx
http {
    log_format limit_diag escape=json
        '{"time":"$time_iso8601",'
        '"client":"$remote_addr",'
        '"method":"$request_method",'
        '"uri":"$uri",'
        '"status":$status,'
        '"limit_req":"$limit_req_status",'
        '"limit_conn":"$limit_conn_status",'
        '"upstream_status":"$upstream_status",'
        '"upstream_addr":"$upstream_addr",'
        '"request_time":"$request_time"}';

    server {
        access_log /var/log/nginx/limit-access.json limit_diag;
    }
}
```

`$uri` không ghi query string, giảm nguy cơ ghi token hoặc dữ liệu nhạy cảm. Nếu Nginx cũ hơn 1.17.6, hai biến trạng thái này không có; dùng error log và các trường status/upstream để điều tra.

### 5.5. Phân biệt request bị Nginx chặn với upstream trả lỗi

Đọc các trường cùng nhau:

| $status | $limit_req_status | $limit_conn_status | $upstream_status | Diễn giải thường gặp |
| --- | --- | --- | --- | --- |
| 429 | REJECTED | PASSED hoặc chưa được đánh giá | - | Nginx từ chối do limit_req đã đặt status 429 |
| 429 | PASSED hoặc chưa được đánh giá | REJECTED | - | Nginx từ chối do limit_conn đã đặt status 429 |
| 503 | REJECTED | PASSED hoặc chưa được đánh giá | - | Nginx từ chối do limit_req dùng status mặc định 503 |
| 503 | PASSED hoặc chưa được đánh giá | REJECTED | - | Nginx từ chối do limit_conn dùng status mặc định 503 |
| 429 | PASSED | PASSED | 429 | Upstream trả 429; limiter Nginx không ghi nhận từ chối |
| 503 | PASSED | PASSED | 503 | Upstream trả 503 hoặc một tầng upstream trả 503 |
| 503 | PASSED | PASSED | - | Có thể là Nginx hoặc module khác tạo 503 trước upstream; cần error log và cấu hình |

`$upstream_status` thường là dấu gạch ngang nếu request bị từ chối trước khi proxy tới upstream. Tuy nhiên, nếu request có internal redirect, nhiều upstream attempt hoặc nhiều tầng proxy, hãy đọc đầy đủ log và cấu hình trước khi kết luận.

### 5.6. Access log và error log bổ sung cho nhau

- Access log cho biết status cuối cùng, key client, zone status, upstream status và thời gian request.
- Error log giải thích limiter nào từ chối, zone nào và vì sao.
- Metrics cho biết xu hướng và số lần bị giới hạn theo thời gian.
- Log ứng dụng cho biết upstream có tự trả 429/503 hay không.

Không dựa vào một nguồn log duy nhất.

## 6. Dry-run trước khi bật giới hạn thật

### 6.1. limit_req_dry_run

Từ Nginx 1.17.1, `limit_req_dry_run on` cho phép Nginx tính và ghi nhận request vượt giới hạn nhưng không thực sự trì hoãn hoặc từ chối chúng:

```nginx
http {
    limit_req_dry_run on;
}
```

Request vẫn được chuyển tiếp như bình thường; trạng thái trong shared zone vẫn được tính. Khi access log hỗ trợ `$limit_req_status`, có thể thấy `DELAYED_DRY_RUN` hoặc `REJECTED_DRY_RUN`.

### 6.2. limit_conn_dry_run

Từ Nginx 1.17.6, `limit_conn_dry_run on` ghi nhận request vượt concurrency mà không thực sự từ chối:

```nginx
http {
    limit_conn_dry_run on;
}
```

Biến `$limit_conn_status` có thể cho biết `REJECTED_DRY_RUN`.

### 6.3. Cấu hình quan sát trước khi enforcement

Ví dụ:

```nginx
http {
    limit_req_zone $binary_remote_addr zone=per_ip_rate:10m rate=5r/s;
    limit_conn_zone $binary_remote_addr zone=per_ip_conn:10m;

    limit_req_dry_run on;
    limit_conn_dry_run on;

    limit_req_log_level warn;
    limit_conn_log_level warn;

    log_format limit_diag escape=json
        '{"client":"$remote_addr",'
        '"uri":"$uri",'
        '"status":$status,'
        '"limit_req":"$limit_req_status",'
        '"limit_conn":"$limit_conn_status"}';

    server {
        location /api/ {
            limit_req zone=per_ip_rate burst=10 nodelay;
            limit_conn per_ip_conn 20;
            proxy_pass http://api_backend;
        }
    }
}
```

Quan sát trong một khoảng thời gian đại diện cho traffic bình thường và traffic cao điểm:

- Tỷ lệ request sẽ bị từ chối nếu enforcement bật.
- Client nào chạm giới hạn nhiều nhất.
- Có bao nhiêu request chỉ là burst ngắn hợp lệ.
- Key có gom nhầm nhiều người dùng vào một nhóm không.
- Zone có đủ dung lượng không.
- Backend có chịu được concurrency hiện tại không.

### 6.4. Chuyển sang enforcement

Sau khi đánh giá và thống nhất quota, tắt dry-run:

```nginx
limit_req_dry_run off;
limit_conn_dry_run off;
```

Kiểm tra cấu hình trước khi reload:

```bash
nginx -t
nginx -s reload
```

Nếu cần rollback, có thể bật lại dry-run hoặc khôi phục cấu hình đã kiểm soát. Không dùng dry-run như biện pháp bảo vệ khi hệ thống đang bị quá tải nghiêm trọng vì request vẫn được phép đi tiếp.

## 7. Quy trình chẩn đoán 429 hoặc 503

### 7.1. Bước 1 — Xác định status được tạo ở đâu

Thu thập:

- Status client nhận.
- Response headers và body.
- Access log Nginx.
- Error log Nginx.
- Upstream status và upstream address.
- Request ID để đối chiếu các tầng.

Nếu `$limit_req_status` là `REJECTED` hoặc `$limit_conn_status` là `REJECTED`, Nginx limiter là ứng viên trực tiếp. Nếu cả hai là `PASSED` và `$upstream_status` bằng 429/503, hãy kiểm tra ứng dụng/upstream.

### 7.2. Bước 2 — Xác định limiter và zone

Tìm thông điệp:

- `limiting requests, excess: ... by zone ...`
- `limiting connections by zone ...`

Đối chiếu tên zone trong log với `limit_req_zone` hoặc `limit_conn_zone` trong cấu hình. Kiểm tra key, rate, burst và concurrency limit.

### 7.3. Bước 3 — Xác minh client identity

Nếu giới hạn theo IP:

1. Xác định Nginx nhận TCP connection từ client hay load balancer.
2. Kiểm tra `$remote_addr` và Real IP module.
3. Xác minh trust list của proxy.
4. Kiểm tra X-Forwarded-For có bị client giả mạo không.
5. Xác nhận nhiều người dùng có bị gom vào cùng một IP proxy không.
6. Kiểm tra IPv4/IPv6 có tạo key khác nhau như dự kiến không.

Nếu key sai, việc tăng quota có thể chỉ che lỗi nhận diện client và tạo lỗ hổng né giới hạn.

### 7.4. Bước 4 — Xác định chính sách có phù hợp không

Kiểm tra:

- Rate trung bình có phù hợp hành vi API không.
- Burst có đủ cho request dồn hợp lệ không.
- Nodelay có làm backend nhận burst quá nhanh không.
- Delay có làm client timeout không.
- Concurrency limit có quá thấp cho HTTP/2 hoặc endpoint xử lý lâu không.
- Global cap có đang cạnh tranh với quota per-client không.
- Một request retry tự động có làm tăng traffic theo cấp số nhân không.

### 7.5. Bước 5 — Kiểm tra upstream và năng lực máy chủ

Nếu upstream status là 503 hoặc limiter không ghi nhận reject:

- Kiểm tra backend health và application logs.
- Kiểm tra upstream connect/response time.
- Kiểm tra queue, worker pool, database pool và dependency.
- Kiểm tra Nginx worker connections và file descriptor.
- Kiểm tra CPU, memory, network và disk.
- Kiểm tra các tầng CDN, API gateway hoặc ingress khác phía trước.

Không tắt limiter ngay khi thấy 429/503. Nếu backend thực sự quá tải, bỏ giới hạn có thể làm sự cố nghiêm trọng hơn.

### 7.6. Bước 6 — Kiểm tra nhiều replica

Nếu có nhiều Nginx replica:

- So sánh quota thực tế trên từng replica.
- Kiểm tra load balancer có phân phối client ổn định không.
- Xác định quota đang áp dụng per-instance hay toàn cụm.
- Nếu yêu cầu quota toàn cụm, dùng cơ chế tập trung thay vì giả định shared zone đồng bộ giữa các máy.

### 7.7. Bước 7 — Thay đổi có kiểm soát

Thay một tham số mỗi lần:

1. Bật dry-run nếu phiên bản hỗ trợ.
2. Thu thập baseline.
3. Thay rate hoặc burst có lý do.
4. Kiểm tra 429/503, latency và backend load.
5. Theo dõi sau reload.
6. Ghi lại thay đổi và kết quả.
7. Có sẵn phương án rollback.

## 8. Bảng triệu chứng và hướng xử lý

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Nhiều 503, log có limiting requests | limit_req đang dùng status mặc định | Kiểm tra rate/burst và đặt limit_req_status phù hợp |
| Nhiều 503, log có limiting connections | limit_conn đang dùng status mặc định | Kiểm tra concurrency và limit_conn_status |
| Nhiều 429 từ cùng một IP proxy | Nginx chưa khôi phục client IP sau load balancer | Kiểm tra Real IP module và trust list |
| Client gửi XFF thay đổi nhưng vẫn bị giới hạn cùng key | Nginx dùng remote_addr đúng hoặc proxy header chưa được tin | Kiểm tra trust boundary; không dùng raw XFF làm key |
| 429 nhưng limiter status PASSED | Ứng dụng/upstream hoặc tầng proxy khác trả 429 | Kiểm tra upstream_status và log backend |
| 503 nhưng limiter status PASSED | Upstream, maintenance hoặc module khác trả 503 | Kiểm tra upstream_status, error log và health |
| 503 xuất hiện cho nhiều client dù traffic thấp | Zone hết bộ nhớ hoặc lỗi cấu hình | Kiểm tra error log và kích thước shared zone |
| Người dùng bình thường bị 429 sau khi bật CDN | Nhiều client bị gom chung IP | Xác minh real_ip_header và set_real_ip_from |
| Traffic burst hợp lệ bị từ chối | burst quá thấp hoặc không cấu hình | Đo traffic và điều chỉnh burst |
| Request chậm dù không bị từ chối | Burst được trì hoãn hoặc delay quá lớn | Xem limit_req_status và latency |
| Backend tăng tải đột ngột dù rate limit bật | nodelay cho phép burst dồn vào upstream | Xem burst capacity và chọn delay phù hợp |
| HTTP/2 client bị 429 ở concurrency thấp hơn dự kiến | Mỗi concurrent request được tính riêng bởi limit_conn | Đánh giá concurrency theo request/stream, không theo TCP socket |
| Quota khác nhau giữa các replica | Shared zone chỉ chia sẻ trong cùng Nginx instance | Dùng quota tập trung hoặc định tuyến ổn định |
| Log không có limit status variables | Nginx cũ hơn 1.17.6 | Dùng error log hoặc nâng phiên bản có kiểm thử |
| Dry-run directive báo unknown directive | Phiên bản Nginx cũ | Kiểm tra version; bỏ directive hoặc nâng cấp có kế hoạch |

## 9. Cấu hình tham khảo cho API

Ví dụ kết hợp rate limit theo IP, concurrency per-IP và global request rate:

```nginx
http {
    # Tốc độ trung bình theo client IP.
    limit_req_zone $binary_remote_addr zone=api_per_ip:20m rate=10r/s;

    # Giới hạn request đang được xử lý theo client IP.
    limit_conn_zone $binary_remote_addr zone=api_conn_per_ip:20m;

    # Giới hạn tốc độ tổng theo virtual host.
    limit_req_zone $server_name zone=api_global_rate:10m rate=1000r/s;

    log_format api_limit escape=json
        '{"time":"$time_iso8601",'
        '"request_id":"$request_id",'
        '"client":"$remote_addr",'
        '"uri":"$uri",'
        '"status":$status,'
        '"limit_req":"$limit_req_status",'
        '"limit_conn":"$limit_conn_status",'
        '"upstream_status":"$upstream_status",'
        '"upstream_addr":"$upstream_addr",'
        '"request_time":"$request_time"}';

    server {
        listen 443 ssl;
        server_name api.example.test;

        ssl_certificate     /etc/nginx/tls/api/fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/api/privkey.pem;

        access_log /var/log/nginx/api-limit.json api_limit;

        limit_req_status 429;
        limit_conn_status 429;

        limit_req_log_level warn;
        limit_conn_log_level warn;

        location /api/ {
            limit_req zone=api_per_ip burst=20 nodelay;
            limit_req zone=api_global_rate burst=200;

            limit_conn api_conn_per_ip 30;

            proxy_pass http://api_backend;
            proxy_set_header Host $host;
            proxy_set_header X-Request-ID $request_id;
        }
    }
}
```

Lưu ý:

- Cần cấu hình TLS certificate/key hợp lệ trong server thực tế.
- Thay đường dẫn certificate/key ví dụ bằng tệp hợp lệ của virtual host.
- Các rate và burst là ví dụ, phải hiệu chỉnh bằng số liệu tải.
- Nếu có load balancer phía trước, cấu hình Real IP đúng trước khi dùng key IP.
- Global rate theo `$server_name` được áp dụng trong từng Nginx instance, không tự đồng bộ toàn cluster.
- `limit_req` và `limit_conn` ở location này được khai báo cùng cấp, nên các chính sách ở cấp server không tự kế thừa xuống location.
- `$limit_req_status` và `$limit_conn_status` cần Nginx 1.17.6 trở lên.

## 10. Lab: tái hiện 429 và 503 do limiter

Lab tạo một Nginx listener loopback và Python backend trả response chậm để quan sát rate limit và concurrency. Chạy trên Linux hoặc môi trường lab có Nginx/Python; không thực hiện trên production.

### 10.1. Tạo thư mục

```bash
mkdir -p /tmp/nginx-limit-lab/logs
cd /tmp/nginx-limit-lab
```

### 10.2. Tạo backend chậm

Tạo file `backend.py`:

```python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from time import sleep
from urllib.parse import urlparse

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        path = urlparse(self.path).path

        if path.startswith("/concurrent/"):
            sleep(2)
        elif path.startswith("/rate/"):
            sleep(0.2)

        body = (
            "backend handled request\n"
            f"path={path}\n"
        ).encode("utf-8")

        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):
        print(fmt % args)

if __name__ == "__main__":
    server = ThreadingHTTPServer(("127.0.0.1", 19093), Handler)
    print("slow backend listening on 127.0.0.1:19093")
    server.serve_forever()
```

Khởi động ở terminal riêng:

```bash
python3 backend.py
```

Backend ngủ 2 giây ở đường dẫn /concurrent/ để giữ request đang xử lý đủ lâu cho phép thử concurrency. Đường dẫn /rate/ trả nhanh hơn.

### 10.3. Cấu hình Nginx

Tạo file `nginx.conf`:

```nginx
worker_processes 1;
pid /tmp/nginx-limit-lab/nginx.pid;
error_log /tmp/nginx-limit-lab/logs/error.log warn;

events {
    worker_connections 256;
}

http {
    limit_req_zone $binary_remote_addr zone=lab_rate:1m rate=2r/s;
    limit_conn_zone $binary_remote_addr zone=lab_conn:1m;

    log_format lab_limit escape=json
        '{"time":"$time_iso8601",'
        '"uri":"$uri",'
        '"client":"$remote_addr",'
        '"status":$status,'
        '"limit_req":"$limit_req_status",'
        '"limit_conn":"$limit_conn_status",'
        '"upstream_status":"$upstream_status",'
        '"request_time":"$request_time"}';

    server {
        listen 127.0.0.1:18093;
        server_name localhost;

        access_log /tmp/nginx-limit-lab/logs/access.json lab_limit;

        limit_req_status 429;
        limit_conn_status 429;
        limit_req_log_level warn;
        limit_conn_log_level warn;

        # Ban đầu bật dry-run để quan sát.
        limit_req_dry_run on;
        limit_conn_dry_run on;

        location /rate/ {
            limit_req zone=lab_rate burst=2 nodelay;
            proxy_pass http://127.0.0.1:19093;
        }

        location /concurrent/ {
            limit_conn lab_conn 2;
            proxy_pass http://127.0.0.1:19093;
        }
    }
}
```

Cấu hình dùng hai location tách biệt để biết 429 đến từ rate limiter hay connection limiter. Log format dùng hai biến trạng thái cần Nginx 1.17.6 trở lên. Nếu phiên bản cũ, bỏ hai trường này và dùng error log để xác định limiter.

### 10.4. Kiểm tra và khởi động

```bash
nginx -V 2>&1
nginx -t -c /tmp/nginx-limit-lab/nginx.conf
nginx -c /tmp/nginx-limit-lab/nginx.conf
```

Xác nhận Nginx nghe trên 127.0.0.1:18093 và Python backend nghe trên 127.0.0.1:19093.

### 10.5. Test rate limit ở chế độ dry-run

Gửi nhiều request nhanh tới /rate/:

```bash
for i in $(seq 1 10); do
    curl -sS -o /dev/null -w '%{http_code}\n' \
      http://127.0.0.1:18093/rate/ &
done
wait
```

Vì dry-run đang bật, các request vượt quota vẫn được chuyển tới backend và thường nhận 200. Xem access log:

```bash
tail -n 20 /tmp/nginx-limit-lab/logs/access.json
```

Tìm các trạng thái `REJECTED_DRY_RUN` hoặc `DELAYED_DRY_RUN`. Điều này cho biết limiter sẽ tác động nếu enforcement được bật.

### 10.6. Test concurrency ở chế độ dry-run

Gửi nhiều request đồng thời tới backend chậm:

```bash
for i in $(seq 1 8); do
    curl -sS -o /dev/null -w '%{http_code}\n' \
      http://127.0.0.1:18093/concurrent/ &
done
wait
```

Các request vẫn được chuyển tiếp vì dry-run không từ chối. Access log có thể ghi `REJECTED_DRY_RUN` cho các request vượt concurrency.

### 10.7. Bật enforcement để thấy 429

Sửa cấu hình:

```nginx
limit_req_dry_run off;
limit_conn_dry_run off;
```

Kiểm tra và reload:

```bash
nginx -t -c /tmp/nginx-limit-lab/nginx.conf
nginx -c /tmp/nginx-limit-lab/nginx.conf -s reload
```

Gửi lại burst request:

```bash
for i in $(seq 1 10); do
    curl -sS -o /dev/null -w '%{http_code}\n' \
      http://127.0.0.1:18093/rate/ &
done
wait
```

Một số request sẽ nhận 200, các request vượt burst capacity sẽ nhận 429. Số lượng chính xác phụ thuộc thời điểm request đến và trạng thái bucket; chờ bucket hồi phục trước khi lặp lại.

### 10.8. Test concurrency để tái hiện 429

```bash
for i in $(seq 1 8); do
    curl -sS -o /dev/null -w '%{http_code}\n' \
      http://127.0.0.1:18093/concurrent/ &
done
wait
```

Với giới hạn 2 request đang xử lý trên mỗi IP và backend ngủ 2 giây, các request đến đồng thời vượt giới hạn có thể nhận 429. Hai request đầu được xử lý; các request tiếp theo bị từ chối khi concurrency còn đầy.

### 10.9. Đổi status limiter về 503

Để quan sát status mặc định, đổi:

```nginx
limit_req_status 503;
limit_conn_status 503;
```

Reload và lặp lại các phép thử. Các request bị limiter từ chối sẽ nhận 503 thay vì 429.

Điều này chứng minh cùng một chính sách giới hạn có thể tạo status khác nhau tùy cấu hình. Status 503 trong trường hợp này không đến từ Python backend.

### 10.10. Đối chiếu access log và error log

```bash
tail -n 50 /tmp/nginx-limit-lab/logs/access.json
tail -n 50 /tmp/nginx-limit-lab/logs/error.log
```

Đối chiếu:

- `status`: response cuối cùng.
- `limit_req`: trạng thái rate limiter.
- `limit_conn`: trạng thái concurrency limiter.
- `upstream_status`: status backend.
- Error log: zone nào đã từ chối request.

Nếu request bị limiter từ chối trước proxy, `upstream_status` thường là `-`. Nếu backend tự trả 429/503, limiter có thể là `PASSED` và upstream status sẽ cho thấy response tương ứng.

### 10.11. Dừng lab

```bash
nginx -c /tmp/nginx-limit-lab/nginx.conf -s quit
```

Dừng Python backend bằng Ctrl+C. Chỉ xóa thư mục lab sau khi xác nhận hai process đã dừng và log không còn cần dùng.

## 11. Bài tập thực hành

### Bài tập A — 503 khi vượt rate

Cấu hình có `limit_req_zone` và `limit_req` nhưng không đặt `limit_req_status`. Khi gửi burst, client nhận 503.

**Đáp án:** 503 là status mặc định của `limit_req` khi từ chối request. Có thể đặt `limit_req_status 429` nếu muốn thể hiện đúng semantics rate limiting.

### Bài tập B — 429 nhưng upstream không có request

Access log ghi status 429, `limit_req_status=REJECTED` và `upstream_status=-`.

**Đáp án:** Nginx đã từ chối trước khi chuyển request tới upstream. Kiểm tra zone, rate, burst và key.

### Bài tập C — Upstream trả 429

Access log ghi status 429, `limit_req_status=PASSED`, `limit_conn_status=PASSED` và `upstream_status=429`.

**Đáp án:** Ứng dụng hoặc upstream trả 429; Nginx limiter không phải nguồn từ chối. Kiểm tra quota ở backend.

### Bài tập D — Nhiều client bị gom chung quota

Nginx đứng sau load balancer và tất cả request bị giới hạn theo cùng một IP.

**Đáp án:** Nginx có thể đang dùng IP load balancer làm key. Cấu hình Real IP module với trust list đúng trước khi dùng `$binary_remote_addr`.

### Bài tập E — Một TCP connection nhưng nhiều request bị limit_conn

Client dùng HTTP/2, mở một TCP connection và gửi nhiều request đồng thời. Một số request nhận 429.

**Đáp án:** Trong HTTP/2/3, mỗi concurrent request được tính riêng bởi HTTP limit_conn module. Không diễn giải limit_conn như số TCP socket.

### Bài tập F — Dry-run vẫn nhận 200

Cấu hình `limit_req_dry_run on`, log ghi `REJECTED_DRY_RUN` nhưng client nhận 200.

**Đáp án:** Đây là hành vi đúng. Dry-run ghi nhận request vượt giới hạn nhưng không thực sự từ chối. Tắt dry-run sau khi đánh giá và thống nhất quota.

### Bài tập G — Quota khác nhau giữa hai replica

Hai Nginx replica dùng cùng cấu hình nhưng client nhận số request được phép khác nhau.

**Đáp án:** Shared memory zone không tự đồng bộ giữa các máy/replica. Nếu cần quota toàn cụm, dùng bộ đếm tập trung hoặc thiết kế định tuyến phù hợp.

## 12. Checklist vận hành và xử lý lỗi

- [ ] Đã xác định status do Nginx, upstream hay tầng proxy khác tạo.
- [ ] Đã phân biệt limit_req và limit_conn.
- [ ] Đã kiểm tra rate, burst, delay và nodelay.
- [ ] Đã hiểu limit_conn đếm request đang xử lý, không phải mọi idle socket.
- [ ] Đã kiểm tra quy tắc HTTP/2/3 concurrent request counting.
- [ ] Shared zone có key ổn định và cardinality phù hợp.
- [ ] Dùng $binary_remote_addr cho giới hạn theo IP khi phù hợp.
- [ ] Real IP trust list chính xác nếu Nginx đứng sau proxy.
- [ ] Không dùng raw X-Forwarded-For hoặc header tùy ý làm key tin cậy.
- [ ] Đã đánh giá ảnh hưởng của empty key.
- [ ] Đã phân biệt shared zone trong một instance với quota toàn cluster.
- [ ] Đã chọn status 429 hoặc 503 theo API contract.
- [ ] Client được hướng dẫn retry/backoff phù hợp.
- [ ] Retry-After chỉ được gửi khi có giá trị chính sách đúng.
- [ ] Error log có thông điệp limiter và tên zone.
- [ ] Access log ghi $status, $upstream_status và limiter status khi phiên bản hỗ trợ.
- [ ] Đã kiểm tra Nginx version cho dry-run và embedded status variables.
- [ ] Dry-run được dùng trước enforcement nếu cần đánh giá traffic.
- [ ] Đã kiểm tra zone memory và lỗi cấp phát trạng thái.
- [ ] Đã kiểm tra latency và tải backend khi thay burst/nodelay.
- [ ] Các directive được kế thừa đúng ở server/location.
- [ ] Đã dùng nginx -t trước reload.
- [ ] Đã có phương án rollback nếu tỷ lệ 429/503 tăng bất thường.

## 13. Tài liệu tham khảo

- [NGINX ngx_http_limit_req_module](https://nginx.org/en/docs/http/ngx_http_limit_req_module.html) — leaky bucket, rate, burst, nodelay, delay, dry-run, status và embedded variables.
- [NGINX ngx_http_limit_conn_module](https://nginx.org/en/docs/http/ngx_http_limit_conn_module.html) — giới hạn request đồng thời, cách đếm HTTP/2/3, dry-run và status.
- [NGINX ngx_http_log_module](https://nginx.org/en/docs/http/ngx_http_log_module.html) — access_log, log_format và biến log.
- [NGINX Core functionality](https://nginx.org/en/docs/ngx_core_module.html) — error_log và các mức log.
- [RFC 6585, Section 4](https://www.rfc-editor.org/rfc/rfc6585.html#section-4) — semantics của 429 Too Many Requests và Retry-After.
- [NGINX Community Blog: Rate Limiting with NGINX](https://blog.nginx.org/blog/rate-limiting-nginx) — ví dụ rate, burst, nodelay và logging.

---

### Ghi nhớ

`limit_req` giới hạn tốc độ request bằng leaky bucket; `burst` hấp thụ đợt request dồn, `nodelay` chuyển burst ngay và `delay` chọn ngưỡng bắt đầu trì hoãn. `limit_conn` giới hạn số request đang được xử lý theo key; trong HTTP/2 và HTTP/3, mỗi request đồng thời được tính riêng, còn socket keep-alive idle không tự động bị tính.

Cả hai limiter mặc định trả 503 khi từ chối; cấu hình 429 bằng `limit_req_status` và `limit_conn_status` nếu muốn biểu đạt quota của client. Muốn xác định nguồn lỗi, đối chiếu `$limit_req_status`, `$limit_conn_status`, `$status`, `$upstream_status` và error log. Chọn key đáng tin cậy, kiểm tra Real IP khi có proxy, dùng dry-run trước enforcement và không nhầm status do limiter với lỗi upstream.
