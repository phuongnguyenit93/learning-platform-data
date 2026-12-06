# Cấu hình proxy_cache, proxy_cache_key và proxy_cache_valid

## 1. Vì sao cần cache ở reverse proxy?

Trong chương **Bộ nhớ đệm** của module **NETWORK_PROXY_NGINX**, người học thực hành cấu hình Nginx làm web server và reverse proxy với virtual host, `location`, `upstream`, cân bằng tải và TLS/HTTPS. Phạm vi module còn mở rộng sang cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước backend.

Khi nhiều client yêu cầu cùng một nội dung, Nginx có thể lưu response từ upstream vào cache. Những request sau có cùng cache key và còn trong thời hạn hợp lệ có thể được trả ngay từ cache, giảm số lần gọi backend, giảm độ trễ và tiết kiệm tài nguyên ứng dụng.

Ba directive cốt lõi trong bài:

- `proxy_cache`: bật cache cho một location và chọn shared memory zone.
- `proxy_cache_key`: xác định request nào dùng chung một cache entry.
- `proxy_cache_valid`: đặt thời hạn cache theo HTTP status khi upstream không cung cấp chính sách hết hạn có hiệu lực.

Cache có thể làm sai dữ liệu nếu key bỏ sót một yếu tố làm thay đổi response, hoặc làm lộ dữ liệu người dùng nếu response riêng tư bị lưu và phát lại cho người khác. Vì vậy, thiết kế key, TTL và điều kiện bypass/no-cache phải đi cùng nhau.

Sau bài này, bạn có thể:

1. Giải thích cache reverse proxy hoạt động ở đâu trong đường request.
2. Khai báo cache storage và shared memory zone bằng `proxy_cache_path`.
3. Bật cache bằng `proxy_cache` và xác định cache key.
4. Thiết lập TTL theo status với `proxy_cache_valid`.
5. Hiểu ảnh hưởng của `Cache-Control`, `Expires`, `Set-Cookie` và `Vary` từ upstream.
6. Phân biệt `proxy_cache_bypass` với `proxy_no_cache`.
7. Cấu hình cache lock, revalidation và stale response.
8. Theo dõi HIT/MISS/BYPASS/EXPIRED bằng response header và access log.
9. Tránh cache nhầm nội dung theo cookie, authorization, host, query string hoặc tenant.
10. Thực hành bằng một Nginx reverse proxy và HTTP backend trả timestamp.

## 2. Cache proxy hoạt động như thế nào?

### 2.1. Luồng request

Nginx nhận request, tính cache key và kiểm tra cache zone. Nếu tìm thấy entry hợp lệ, Nginx trả response đã lưu. Nếu không có entry hợp lệ, Nginx gửi request tới upstream, nhận response rồi lưu nếu response đủ điều kiện.

```mermaid
sequenceDiagram
    participant C as Client
    participant N as Nginx proxy_cache
    participant K as Cache storage
    participant U as Upstream app
    C->>N: GET /products/42
    N->>K: Tìm cache key
    alt Entry hợp lệ
        K-->>N: Cached response
        N-->>C: Response (HIT)
    else Không có entry hợp lệ
        N->>U: Forward request
        U-->>N: HTTP response
        N->>K: Lưu response nếu đủ điều kiện
        N-->>C: Response (MISS/EXPIRED)
    end
```

Cache reverse proxy nằm giữa client và backend. Client không cần biết cache entry nằm ở đâu; Nginx xử lý việc tra cứu, lưu trữ, hết hạn và phát lại response.

### 2.2. Những thành phần cần có

| Thành phần | Directive/khái niệm | Vai trò |
| --- | --- | --- |
| Cache directory | `proxy_cache_path` | Nơi lưu response cache trên filesystem |
| Shared memory zone | `keys_zone` trong `proxy_cache_path` | Lưu metadata và key để worker tra cứu nhanh |
| Cache activation | `proxy_cache` | Bật cache zone trong location |
| Cache key | `proxy_cache_key` | Nhận diện request tương đương |
| Validity/TTL | `proxy_cache_valid` | Thời hạn theo status nếu response không cung cấp chính sách khác |
| Cache eligibility | Method và response headers | Quyết định response có được lưu hay không |
| Observability | `$upstream_cache_status` | Cho biết kết quả tra cứu cache |

### 2.3. Cache không phải là nơi lưu mọi response

Theo mặc định, Nginx proxy cache chủ yếu cache request GET và HEAD. Các response có chỉ thị như `Cache-Control: private`, `no-cache`, `no-store`, `Set-Cookie` hoặc `Vary: *` có thể bị loại khỏi cache theo quy tắc của module. Header `X-Accel-Expires`, `Expires`, `Cache-Control` và `Vary` từ upstream cũng ảnh hưởng thời hạn và biến thể cache.

Do đó, `proxy_cache_valid` không phải lệnh ép lưu mọi response. Nó cung cấp thời hạn dự phòng theo status; các quy tắc cacheability từ upstream vẫn cần được tôn trọng trừ khi cấu hình chủ động thay đổi hành vi đó.

## 3. Khai báo cache storage với proxy_cache_path

### 3.1. Cú pháp và context

`proxy_cache_path` được khai báo trong context `http`, không đặt trong `server` hoặc `location`:

```nginx
http {
    proxy_cache_path /var/cache/nginx/proxy
        levels=1:2
        keys_zone=STATIC:100m
        max_size=10g
        inactive=60m
        use_temp_path=off;

    # server blocks...
}
```

Các tham số:

| Tham số | Ý nghĩa |
| --- | --- |
| `/var/cache/nginx/proxy` | Thư mục gốc chứa cache files |
| `levels=1:2` | Chia thư mục con theo các ký tự cuối của cache key để tránh quá nhiều file trong một thư mục |
| `keys_zone=STATIC:100m` | Tạo shared memory zone tên `STATIC`, kích thước 100 MB |
| `max_size=10g` | Mục tiêu giới hạn dung lượng cache trên đĩa |
| `inactive=60m` | Entry không được truy cập trong 60 phút có thể bị cache manager loại bỏ, bất kể TTL |
| `use_temp_path=off` | Ghi file tạm trực tiếp vào cache filesystem thay vì thư mục tạm riêng |

Tên zone `STATIC` sẽ được tham chiếu bằng `proxy_cache STATIC;`. Tên zone phải duy nhất trong cấu hình.

### 3.2. Cache directory và shared memory zone khác nhau

- **Cache directory** chứa nội dung response trên đĩa.
- **Shared memory zone** giữ metadata và key để Nginx tra cứu entry.
- **Cache manager** quản lý dung lượng và loại bỏ entry theo chính sách.
- **Cache loader** nạp metadata của cache files hiện có sau khi Nginx khởi động.

`keys_zone=STATIC:100m` không có nghĩa cache response chỉ được lưu tối đa 100 MB. Đây là bộ nhớ chia sẻ cho metadata/key. Dung lượng file cache trên đĩa được điều chỉnh riêng bằng `max_size`.

Kích thước zone cần phù hợp với số lượng cache key và workload. Cache có hàng triệu entry cần nhiều metadata hơn cache chỉ có vài nghìn entry; theo dõi memory và log thay vì chọn kích thước tùy tiện.

### 3.3. Quyền filesystem của cache

Nginx cần có quyền tạo và ghi cache files. Thư mục cache phải tồn tại theo cách triển khai, nằm trên filesystem đủ dung lượng và cho worker/cache manager truy cập phù hợp.

Ví dụ trên Linux, nếu worker chạy bằng `www-data`:

```bash
sudo install -d -o www-data -g www-data -m 0750 /var/cache/nginx/proxy
```

Nếu worker chạy bằng `nginx`, thay user/group tương ứng. Không cấp `777` cho cache directory. Với SELinux/AppArmor, systemd sandbox hoặc container, cần bảo đảm policy/mount cũng cho phép ghi vào cache path.

### 3.4. max_size và inactive không phải TTL

Hai tham số này thường bị nhầm:

- `proxy_cache_valid` xác định thời hạn hợp lệ của response theo status khi không có chính sách hết hạn khác.
- `inactive` loại entry không được truy cập trong một khoảng thời gian, ngay cả khi response vẫn còn TTL.
- `max_size` đặt mục tiêu giới hạn dung lượng cache; cache manager có thể loại bỏ entry cũ để đưa dung lượng về ngưỡng.

Ví dụ response có TTL 24 giờ nhưng không ai truy cập trong 60 phút và `inactive=60m`, entry có thể bị dọn trước khi hết 24 giờ. Ngược lại, một entry được truy cập thường xuyên có thể tồn tại trên đĩa lâu hơn TTL nhưng sẽ không được xem là fresh sau khi hết hạn.

## 4. Bật cache với proxy_cache

### 4.1. Cấu hình cơ bản

Giả sử upstream group đã khai báo:

```nginx
upstream app_backend {
    server 127.0.0.1:9000;
    server 127.0.0.1:9001;
}
```

Bật cache trong location:

```nginx
location /catalog/ {
    proxy_pass http://app_backend;

    proxy_cache STATIC;
    proxy_cache_valid 200 10m;
    proxy_cache_valid 301 302 1m;

    add_header X-Cache-Status $upstream_cache_status always;
}
```

`proxy_cache STATIC;` bật cache zone `STATIC` cho request đi qua location. Hai dòng `proxy_cache_valid` đặt thời hạn cho response status 200 và 301/302 nếu upstream không gửi chính sách cache expiration có hiệu lực.

Không nhất thiết cache mọi endpoint của ứng dụng. Thường chỉ bật cho GET/HEAD có response ổn định, ví dụ catalog công khai, trang thông tin hoặc API đọc có thể chia sẻ giữa nhiều client.

### 4.2. Chọn location phù hợp

Ví dụ chỉ cache catalog công khai:

```nginx
location ^~ /api/public/catalog/ {
    proxy_pass http://app_backend;

    proxy_cache STATIC;
    proxy_cache_key "$scheme|$host|$request_uri";
    proxy_cache_valid 200 5m;
    proxy_cache_valid 404 30s;

    add_header X-Cache-Status $upstream_cache_status always;
}

location ^~ /api/private/ {
    proxy_pass http://app_backend;
    # Không bật proxy_cache ở đây.
}
```

Location private không dùng cache chung. Nếu response có dữ liệu người dùng hoặc quyền truy cập phụ thuộc danh tính, mặc định hãy để backend trả trực tiếp hoặc thiết kế cache key và policy riêng đã được đánh giá kỹ.

### 4.3. Phương thức request

Theo mặc định, Nginx cache các method GET và HEAD. Có thể cấu hình thêm method qua `proxy_cache_methods`, nhưng không nên cache POST/PUT/PATCH chỉ vì muốn giảm tải. Các method ghi dữ liệu thường có side effect, body và tính cá nhân hóa; cache sai có thể làm mất thao tác hoặc trả nhầm response.

`proxy_cache_convert_head` mặc định bật để xử lý HEAD như GET trong cache. Nếu thay đổi hành vi này, phải kiểm tra lại cache key và sự tương đương giữa HEAD/GET.

## 5. Thiết kế cache key với proxy_cache_key

### 5.1. Cache key quyết định request nào dùng chung response

Một cache key phải chứa mọi yếu tố có thể làm thay đổi response. Nếu hai request có cùng key, Nginx có thể dùng chung cache entry.

Cấu hình:

```nginx
proxy_cache_key "$scheme|$host|$request_uri";
```

Trong đó:

- `$scheme`: phân biệt HTTP và HTTPS nếu response phụ thuộc scheme.
- `$host`: phân biệt virtual host/domain.
- `$request_uri`: URI client gửi, gồm path và query string.

Ví dụ:

| Request | Cache key minh họa |
| --- | --- |
| `https://shop.example.test/catalog?page=1` | `https\|shop.example.test\|/catalog?page=1` |
| `https://shop.example.test/catalog?page=2` | `https\|shop.example.test\|/catalog?page=2` |
| `https://api.example.test/catalog?page=1` | `https\|api.example.test\|/catalog?page=1` |

Dấu phân cách `|` giúp các thành phần dễ đọc khi debug. Không nhất thiết phải dùng đúng chuỗi ví dụ; điều quan trọng là key phải phân biệt đúng các response khác nhau.

### 5.2. Query string có thể làm thay đổi nội dung

`$request_uri` chứa query string. Vì vậy `/search?q=nginx` và `/search?q=apache` có key khác nhau.

Nếu dùng `$uri` thay cho `$request_uri`, query string không nằm trong key. Hai request có cùng path nhưng tham số khác nhau có thể dùng chung cache entry và trả nhầm kết quả.

Chỉ bỏ query string khỏi key khi đã chứng minh query không ảnh hưởng response, hoặc đã chuẩn hóa tham số một cách có chủ đích. Không xóa các tham số phân trang, lọc, ngôn ngữ hay định dạng nếu backend dùng chúng để tạo response.

### 5.3. Host và upstream host

Nếu nhiều virtual host dùng chung một upstream group, key nên phân biệt hostname khi nội dung khác nhau theo domain. Nếu key chỉ dùng `$proxy_host` hoặc địa chỉ upstream, các domain có thể vô tình dùng chung response.

Ngược lại, nếu nhiều hostname thực sự cùng một nội dung và chính sách cho phép chia sẻ, có thể chuẩn hóa host. Quyết định này phải dựa trên cách backend xử lý `Host`, tenant và cấu hình site.

### 5.4. Header và Vary

Nếu response phụ thuộc header như `Accept-Language`, backend nên trả:

```http
Vary: Accept-Language
```

Nginx dùng `Vary` để lưu các biến thể phù hợp. Response có `Vary: *` không được lưu cache theo quy tắc mặc định.

Nếu ứng dụng thay đổi nội dung theo header nhưng không gửi `Vary`, cache có thể trả sai ngôn ngữ hoặc định dạng. Hãy sửa hợp đồng HTTP ở backend hoặc đưa chiều biến thiên cần thiết vào cache key.

### 5.5. Cookie, authorization và nội dung cá nhân hóa

Một trang có thể khác nhau theo cookie session, bearer token, tenant hoặc quyền người dùng. Không nên dùng cache key chung chỉ gồm URL cho response cá nhân hóa.

Cách an toàn phổ biến là bypass cache khi request có cookie hoặc authorization, đồng thời ngăn lưu response tương ứng:

```nginx
location /api/ {
    proxy_pass http://app_backend;

    proxy_cache STATIC;
    proxy_cache_key "$scheme|$host|$request_uri";

    proxy_cache_bypass $http_authorization $http_cookie;
    proxy_no_cache $http_authorization $http_cookie $upstream_http_set_cookie;

    proxy_cache_valid 200 5m;
    add_header X-Cache-Status $upstream_cache_status always;
}
```

Cấu hình trên chủ động không dùng cache cho request có Authorization hoặc Cookie, và không lưu response có các điều kiện đó hoặc response upstream có `Set-Cookie`. Nếu ứng dụng có cookie không liên quan tới danh tính, có thể xây dựng điều kiện hẹp hơn sau khi hiểu đầy đủ cookie contract; mặc định bypass toàn bộ cookie an toàn và dễ giải thích hơn.

## 6. Đặt thời hạn bằng proxy_cache_valid

### 6.1. Cú pháp

```nginx
proxy_cache_valid [code ...] time;
```

Ví dụ:

```nginx
proxy_cache_valid 200 302 10m;
proxy_cache_valid 404 1m;
proxy_cache_valid any 30s;
```

| Cấu hình | Ý nghĩa |
| --- | --- |
| `200 302 10m` | Response status 200 và 302 có thời hạn 10 phút |
| `404 1m` | Response 404 có thời hạn 1 phút |
| `any 30s` | Các status còn lại có thời hạn 30 giây nếu không có chính sách response header ưu tiên khác |

Không nên dùng `any` với TTL dài nếu chưa đánh giá tác động của 4xx/5xx. Một lỗi backend tạm thời bị cache có thể khiến client tiếp tục nhận lỗi sau khi backend đã phục hồi.

### 6.2. Thứ tự và thời hạn theo response status

Có thể định nghĩa nhiều dòng để mỗi status có TTL phù hợp:

```nginx
location /catalog/ {
    proxy_pass http://app_backend;

    proxy_cache STATIC;
    proxy_cache_valid 200 10m;
    proxy_cache_valid 301 302 2m;
    proxy_cache_valid 404 20s;
}
```

Response 200 của catalog có thể ổn định lâu hơn 404. TTL ngắn cho 404 giúp tránh giữ lâu một kết quả “chưa tồn tại” sau khi nội dung vừa được tạo.

Thời hạn cache phải phù hợp với yêu cầu freshness, khả năng invalidation và mức độ chấp nhận dữ liệu cũ. Không có một TTL đúng cho mọi endpoint.

### 6.3. Header cache từ upstream có thể quyết định TTL

Nginx xét các header response như:

- `X-Accel-Expires`: thời hạn cache do upstream chỉ định.
- `Expires`: ngày/giờ hết hạn HTTP.
- `Cache-Control`: chỉ thị cache như `max-age`, `s-maxage`, `private`, `no-cache`, `no-store`.
- `Set-Cookie`: mặc định khiến response không được cache.
- `Vary`: tạo biến thể cache theo header; `Vary: *` không được cache.

`proxy_cache_valid` cung cấp thời hạn theo status khi upstream không đặt thời hạn cache khác có hiệu lực. Nếu upstream trả `Cache-Control: no-store`, Nginx không nên lưu response chỉ vì có `proxy_cache_valid`.

Không dùng `proxy_ignore_headers` để bỏ qua `Cache-Control`, `Set-Cookie` hoặc `Vary` chỉ nhằm tăng cache hit. Bỏ qua các header đó có thể khiến dữ liệu cá nhân hoặc response không được phép chia sẻ bị lưu và phát cho client khác.

### 6.4. Phân biệt TTL với browser cache

`proxy_cache_valid` điều khiển cache nội bộ của Nginx. Nó không tự động đồng nghĩa với TTL mà browser hoặc CDN bên ngoài sử dụng. Header `Cache-Control` gửi tới client có thể do upstream, Nginx `expires` hoặc `add_header` tạo ra.

Hãy thiết kế riêng:

1. Thời hạn Nginx lưu response upstream.
2. Thời hạn browser/CDN được phép lưu response.
3. Cách backend cập nhật nội dung và cách cache được revalidate hoặc invalidated.

Không phát `Cache-Control: public` cho response cá nhân hóa chỉ để tăng hiệu quả cache.

## 7. Bypass request và ngăn lưu response

### 7.1. proxy_cache_bypass

`proxy_cache_bypass` quyết định khi nào Nginx **không đọc/không dùng cache** cho request hiện tại. Nếu một điều kiện có giá trị khác rỗng và khác `"0"`, request sẽ bypass cache và đi tới upstream.

Ví dụ:

```nginx
proxy_cache_bypass $http_authorization $http_cookie;
```

Request có Authorization hoặc Cookie sẽ đi tới backend thay vì nhận response từ cache.

### 7.2. proxy_no_cache

`proxy_no_cache` quyết định khi nào Nginx **không lưu response** nhận được từ upstream vào cache.

Ví dụ:

```nginx
proxy_no_cache $http_authorization $http_cookie $upstream_http_set_cookie;
```

Request có thông tin cá nhân hoặc response upstream đặt cookie sẽ không tạo cache entry mới.

### 7.3. Vì sao thường cần cả hai?

| Directive | Kiểm soát | Nếu chỉ dùng directive này |
| --- | --- | --- |
| `proxy_cache_bypass` | Không đọc entry cache cho request | Response từ upstream vẫn có thể được lưu nếu đủ điều kiện |
| `proxy_no_cache` | Không lưu response vào cache | Request vẫn có thể đọc một entry cũ nếu không bypass |

Đối với route có xác thực, thường cần cả hai: request đã xác thực không nhận cache dùng chung và response riêng tư không bị lưu. Nếu chỉ dùng `proxy_no_cache`, request có cookie vẫn có thể nhận HIT đã tạo bởi request khác cùng key. Nếu chỉ dùng `proxy_cache_bypass`, response riêng tư vừa lấy từ upstream vẫn có thể bị lưu cho request tiếp theo.

### 7.4. Bypass có điều kiện để debug

Có thể thêm một query parameter dành riêng cho môi trường lab/staging:

```nginx
proxy_cache_bypass $arg_nocache;
proxy_no_cache $arg_nocache;
```

Request `?nocache=1` vừa bypass cache hiện có vừa không lưu response mới. Không để cơ chế debug tùy tiện thành một đường bypass công khai trong production nếu nó làm backend dễ bị quá tải.

## 8. Cache lock, revalidation và stale response

### 8.1. Cache stampede và proxy_cache_lock

Khi một entry hết hạn, nhiều request đồng thời có thể cùng thấy cache miss và cùng gọi backend. Hiện tượng này tạo burst tải, thường gọi là cache stampede.

Bật cache lock:

```nginx
location /catalog/ {
    proxy_pass http://app_backend;

    proxy_cache STATIC;
    proxy_cache_key "$scheme|$host|$request_uri";
    proxy_cache_valid 200 5m;

    proxy_cache_lock on;
    proxy_cache_lock_timeout 5s;
    proxy_cache_lock_age 10s;
}
```

Với `proxy_cache_lock on`, một request được phép lấy response từ upstream để điền cache entry; các request khác cùng key chờ kết quả cache thay vì đồng loạt tạo request upstream.

`proxy_cache_lock_timeout` giới hạn thời gian request chờ lock. Khi vượt giới hạn, request có thể được gửi tới upstream; response của request chờ quá hạn không được dùng để điền cache theo quy tắc lock. `proxy_cache_lock_age` cho phép một request bổ sung đi tới upstream nếu request đang giữ lock chưa hoàn tất trong khoảng quy định.

Chọn timeout theo thời gian phản hồi thực tế. Lock quá ngắn làm mất hiệu quả chống stampede; lock quá dài có thể khiến request chờ lâu.

### 8.2. Revalidation với proxy_cache_revalidate

Khi cache entry hết hạn, Nginx có thể xác thực lại với upstream bằng conditional request nếu response trước có validator như `Last-Modified` hoặc `ETag`:

```nginx
proxy_cache_revalidate on;
```

Upstream có thể trả `304 Not Modified`, cho biết nội dung không đổi. Nginx cập nhật metadata freshness và tiếp tục dùng nội dung đã cache, giảm băng thông so với tải lại toàn bộ response.

Revalidation chỉ hiệu quả khi upstream phát validator đúng và hỗ trợ conditional request. Không nhầm 304 với response body mới; 304 xác nhận representation đã lưu vẫn phù hợp.

### 8.3. Dùng stale khi upstream lỗi hoặc đang cập nhật

Có thể cho phép Nginx trả entry cũ trong một số tình huống:

```nginx
proxy_cache_use_stale
    error
    timeout
    invalid_header
    updating
    http_500
    http_502
    http_503
    http_504;
```

Các điều kiện có nghĩa:

- `error`, `timeout`, `invalid_header`: lỗi kết nối hoặc response upstream.
- `http_500` đến `http_504`: các status server error được chỉ định.
- `updating`: có request khác đang cập nhật entry; request hiện tại có thể nhận bản stale trong lúc chờ.

Stale giúp giữ dịch vụ hoạt động khi backend tạm thời không sẵn sàng, nhưng dữ liệu có thể cũ. Chỉ bật cho nội dung có thể chấp nhận stale; không áp dụng tùy tiện cho số dư, trạng thái thanh toán, quyền truy cập hoặc dữ liệu cần nhất quán tức thời.

### 8.4. Background update

`proxy_cache_background_update on` cho phép Nginx khởi tạo request nền để cập nhật một entry stale trong khi client nhận response stale, khi kết hợp với cấu hình stale phù hợp:

```nginx
proxy_cache_background_update on;
proxy_cache_use_stale updating error timeout
    http_500 http_502 http_503 http_504;
```

Kiểm tra phiên bản Nginx hỗ trợ directive này và thử hành vi với upstream thực tế. Background update không biến cache thành dữ liệu mới tức thời; nó là chiến lược cân bằng giữa tính sẵn sàng và freshness.

## 9. Quan sát cache hit/miss

### 9.1. Biến $upstream_cache_status

Nginx cung cấp `$upstream_cache_status` để quan sát kết quả cache:

| Giá trị | Ý nghĩa |
| --- | --- |
| `MISS` | Không tìm thấy entry hợp lệ; request được gửi tới upstream |
| `HIT` | Response được trả từ cache |
| `BYPASS` | Request được cấu hình bỏ qua cache |
| `EXPIRED` | Entry đã hết hạn; Nginx lấy response mới từ upstream |
| `STALE` | Nginx trả response stale theo điều kiện cấu hình |
| `UPDATING` | Nginx trả stale trong lúc entry đang được cập nhật |
| `REVALIDATED` | Entry được xác thực lại và vẫn dùng được |
| `-` | Cache không được áp dụng hoặc không có trạng thái cache tương ứng |

### 9.2. Gửi cache status về client trong môi trường kiểm thử

Trong location:

```nginx
add_header X-Cache-Status $upstream_cache_status always;
```

Client có thể xem header:

```bash
curl -i https://cache.example.test/catalog/items
```

Header này hữu ích trong staging/lab. Trong production công khai, cân nhắc có nên lộ chi tiết cache nội bộ hay không; có thể chỉ giữ thông tin trong access log.

### 9.3. Log cache status và thời gian upstream

```nginx
log_format cache_timing
    '$time_iso8601 "$request" status=$status '
    'cache=$upstream_cache_status '
    'upstream="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'request_time=$request_time '
    'upstream_time="$upstream_response_time"';

server {
    access_log /var/log/nginx/cache-access.log cache_timing;

    location /catalog/ {
        proxy_pass http://app_backend;
        proxy_cache STATIC;
        proxy_cache_valid 200 5m;
        add_header X-Cache-Status $upstream_cache_status always;
    }
}
```

Khi đọc log:

- `HIT` tăng cho thấy cache đang phục vụ request.
- `MISS` liên tục có thể do key biến thiên quá nhiều, TTL ngắn hoặc request ít lặp.
- `BYPASS` có thể do cookie/authorization hoặc điều kiện bypass.
- `EXPIRED` nhiều có thể báo TTL quá ngắn hoặc nội dung thường xuyên được yêu cầu sau khi hết hạn.
- `STALE` cho thấy Nginx đang ưu tiên availability theo policy đã cấu hình.

Không tối ưu chỉ bằng cách tăng hit ratio. Phải xác minh response đúng user, đúng tenant, đúng ngôn ngữ và đúng thời điểm.

## 10. Ví dụ cấu hình hoàn chỉnh cho catalog công khai

Ví dụ sau kết hợp cache path, key, TTL, bypass, lock, stale và logging:

```nginx
http {
    proxy_cache_path /var/cache/nginx/catalog
        levels=1:2
        keys_zone=CATALOG:50m
        max_size=5g
        inactive=30m
        use_temp_path=off;

    upstream catalog_backend {
        server 10.0.0.11:8080;
        server 10.0.0.12:8080;
    }

    log_format catalog_cache
        '$time_iso8601 "$request" status=$status '
        'cache=$upstream_cache_status '
        'upstream="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'request_time=$request_time';

    server {
        listen 443 ssl;
        http2 on;
        server_name shop.example.test;

        ssl_certificate     /etc/nginx/tls/shop/fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/shop/privkey.pem;

        access_log /var/log/nginx/catalog-cache.log catalog_cache;

        location ^~ /api/public/catalog/ {
            proxy_pass http://catalog_backend;

            proxy_cache CATALOG;
            proxy_cache_key "$scheme|$host|$request_uri";

            proxy_cache_valid 200 5m;
            proxy_cache_valid 404 20s;

            proxy_cache_lock on;
            proxy_cache_revalidate on;
            proxy_cache_use_stale error timeout updating
                http_500 http_502 http_503 http_504;

            proxy_cache_bypass $http_authorization $http_cookie;
            proxy_no_cache $http_authorization $http_cookie
                $upstream_http_set_cookie;

            add_header X-Cache-Status $upstream_cache_status always;
        }

        location ^~ /api/private/ {
            proxy_pass http://catalog_backend;
            # Không dùng cache chung cho response cá nhân hóa.
        }
    }
}
```

Đây là mẫu để học cách ghép các directive. Trước khi dùng thực tế, cần:

- Tạo cache directory và cấp quyền cho Nginx worker.
- Xác nhận upstream không trả response cá nhân hóa dưới URL public.
- Kiểm tra backend `Vary`, `Cache-Control`, `Set-Cookie` và validator.
- Xác nhận query string và host có mặt trong cache key nếu làm thay đổi response.
- Kiểm tra TLS, `nginx -t`, log và kết quả request lặp lại.
- Chọn TTL theo freshness requirement và kế hoạch cập nhật nội dung.

## 11. Lab: quan sát MISS, HIT và EXPIRED

Lab sử dụng một Python HTTP backend trả timestamp mỗi khi được gọi. Nginx cache response 200 trong 20 giây. Khi request lặp lại trong TTL, timestamp phải giữ nguyên và cache status chuyển từ MISS sang HIT.

### 11.1. Tạo backend timestamp

Tạo thư mục lab và file `backend.py`:

```bash
mkdir -p /tmp/nginx-cache-lab
cd /tmp/nginx-cache-lab
```

```python
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        generated = datetime.now(timezone.utc).isoformat()
        body = (
            f"path={self.path}\n"
            f"generated_at={generated}\n"
        ).encode("utf-8")

        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        # Cố ý không gửi Cache-Control/Expires để thử proxy_cache_valid.
        self.end_headers()
        self.wfile.write(body)
        print(f"generated response for {self.path} at {generated}")

    def log_message(self, fmt, *args):
        print(fmt % args)

if __name__ == "__main__":
    server = ThreadingHTTPServer(("127.0.0.1", 19080), Handler)
    print("backend listening on 127.0.0.1:19080")
    server.serve_forever()
```

Chạy backend trong terminal riêng:

```bash
python3 backend.py
```

Backend chỉ listen trên loopback và không có authentication; chỉ dùng trong lab cục bộ.

### 11.2. Tạo cache directory

Ví dụ worker user là `www-data`:

```bash
sudo install -d -o www-data -g www-data -m 0750 /tmp/nginx-cache-lab/cache
```

Thay user/group bằng danh tính worker thực tế. Cache directory cần quyền ghi phù hợp; không dùng mode `0777`.

### 11.3. Cấu hình Nginx độc lập

Tạo `/tmp/nginx-cache-lab.conf`:

```nginx
user www-data www-data;
worker_processes 1;
pid /tmp/nginx-cache-lab.pid;
error_log /tmp/nginx-cache-lab-error.log info;

events {
    worker_connections 256;
}

http {
    proxy_cache_path /tmp/nginx-cache-lab/cache
        levels=1:2
        keys_zone=LAB:10m
        max_size=100m
        inactive=5m
        use_temp_path=off;

    log_format cache_lab
        '$time_iso8601 "$request" status=$status '
        'cache=$upstream_cache_status '
        'upstream="$upstream_addr" '
        'upstream_time="$upstream_response_time"';

    access_log /tmp/nginx-cache-lab-access.log cache_lab;

    server {
        listen 127.0.0.1:18084;
        server_name localhost;

        location / {
            proxy_pass http://127.0.0.1:19080;

            proxy_cache LAB;
            proxy_cache_key "$scheme|$host|$request_uri";
            proxy_cache_valid 200 20s;

            add_header X-Cache-Status $upstream_cache_status always;
        }
    }
}
```

Cấu hình là một instance độc lập cấp `main`. Nếu phiên bản Nginx hoặc môi trường của bạn dùng user khác, chỉnh dòng `user` và quyền cache directory tương ứng. Không dán nguyên khối `events`/`http` vào cấu hình production đang chạy.

Kiểm tra và khởi động instance lab:

```bash
sudo nginx -t -c /tmp/nginx-cache-lab.conf
sudo nginx -c /tmp/nginx-cache-lab.conf
```

### 11.4. Quan sát MISS rồi HIT

Request lần đầu:

```bash
curl -i http://127.0.0.1:18084/time
```

Kỳ vọng header `X-Cache-Status: MISS` và body có timestamp mới.

Gửi lại cùng request:

```bash
curl -i http://127.0.0.1:18084/time
```

Kỳ vọng `X-Cache-Status: HIT` và timestamp giống lần đầu. Backend không cần tạo response mới cho lần HIT.

### 11.5. Kiểm tra key có query string

Gửi hai URI:

```bash
curl -i "http://127.0.0.1:18084/time?lang=vi"
curl -i "http://127.0.0.1:18084/time?lang=en"
```

Vì key dùng `$request_uri`, hai query khác nhau tạo cache key khác nhau. Lần đầu mỗi URI có thể là MISS; request lặp lại cùng URI sẽ thành HIT.

### 11.6. Quan sát hết hạn

Chờ quá 20 giây rồi gửi lại:

```bash
sleep 21
curl -i http://127.0.0.1:18084/time
```

Kỳ vọng cache status `EXPIRED` hoặc trạng thái miss tương ứng theo phiên bản và tình huống, sau đó backend tạo timestamp mới. Gửi lần nữa để quan sát HIT với timestamp mới.

### 11.7. Đọc log và dừng lab

Đọc log:

```bash
tail -n 30 /tmp/nginx-cache-lab-access.log
tail -n 30 /tmp/nginx-cache-lab-error.log
```

Đối chiếu cache status và số lần backend in `generated response`. Sau khi hoàn tất, dừng instance Nginx lab:

```bash
sudo nginx -s quit -c /tmp/nginx-cache-lab.conf
```

Dừng Python server bằng Ctrl+C. Chỉ dọn thư mục `/tmp/nginx-cache-lab` sau khi chắc chắn đúng dữ liệu lab và không còn process sử dụng.

## 12. Các lỗi cache thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Mọi request đều MISS | Key thay đổi liên tục, TTL hết hạn, backend gửi `no-store`, request bypass | Log `$upstream_cache_status`, key và response headers |
| Response cũ được trả quá lâu | TTL upstream dài, `inactive` bị hiểu nhầm là TTL, stale policy | Kiểm tra `Cache-Control`, `X-Accel-Expires`, `proxy_cache_valid` |
| Hai hostname trả nhầm nội dung | Cache key không chứa host khi upstream dùng chung | Thêm `$host` hoặc dimension hostname cần thiết |
| Query khác nhau trả cùng nội dung | Dùng `$uri` và bỏ query khỏi key | Dùng `$request_uri` hoặc key chứa tham số có ý nghĩa |
| User A nhận response của user B | Cache key thiếu chiều cá nhân hóa hoặc cookie/auth không bypass | Bypass và no-cache response riêng tư; kiểm tra `Vary` |
| Response có Set-Cookie vẫn bị lưu | Đã bỏ qua header cacheability hoặc policy không đúng | Kiểm tra `proxy_ignore_headers`, `proxy_no_cache` |
| Backend quá tải lúc entry hết hạn | Cache stampede | Bật `proxy_cache_lock`, xem số request đồng thời |
| Client nhận stale khi backend lỗi | `proxy_cache_use_stale` cho phép điều đó | Kiểm tra freshness requirement và điều kiện stale |
| Cache directory báo Permission denied | Worker/cache manager không ghi được hoặc MAC/sandbox chặn | `namei -l`, owner/group, ACL, SELinux/AppArmor |
| Cache không dùng sau restart | Path/mount khác, file cache mất, zone config thay đổi | Kiểm tra cache path, volume và startup log |
| HEAD và GET có hành vi khác dự kiến | `proxy_cache_convert_head` hoặc cache key khác | Kiểm tra method, conversion và key |
| `proxy_cache_valid` không có tác dụng như mong đợi | Upstream gửi header expiration hoặc response không cacheable | Đọc `Cache-Control`, `Expires`, `Set-Cookie`, `Vary` |

## 13. Bài tập thực hành

### Bài tập A — Tính cache key

Cấu hình:

```nginx
proxy_cache_key "$scheme|$host|$request_uri";
```

Hai request:

```text
https://shop.example.test/items?page=1
https://shop.example.test/items?page=2
```

**Câu hỏi:** Hai request có dùng chung cache entry không?

**Đáp án:** Không. `$request_uri` chứa query string nên `page=1` và `page=2` tạo key khác nhau.

### Bài tập B — Chọn TTL theo status

Catalog trả 200 khi tìm thấy dữ liệu và 404 khi không có sản phẩm. Nội dung 200 thay đổi chậm, nhưng sản phẩm mới có thể được tạo sau khi một request 404 đã xảy ra.

**Yêu cầu:** chọn TTL hợp lý.

**Đáp án gợi ý:**

```nginx
proxy_cache_valid 200 5m;
proxy_cache_valid 404 20s;
```

404 có TTL ngắn để tránh giữ lâu kết quả không tồn tại. Giá trị thực tế phụ thuộc tần suất cập nhật và yêu cầu freshness.

### Bài tập C — Phân biệt bypass và no_cache

Một request có cookie session cần luôn tới backend, và response của nó không được lưu vào cache.

**Đáp án:**

```nginx
proxy_cache_bypass $http_cookie;
proxy_no_cache $http_cookie $upstream_http_set_cookie;
```

`proxy_cache_bypass` ngăn đọc cache; `proxy_no_cache` ngăn lưu response.

### Bài tập D — Upstream trả Cache-Control no-store

Location có `proxy_cache_valid 200 10m`, nhưng upstream trả `Cache-Control: no-store`.

**Câu hỏi:** Nginx có lưu response không?

**Đáp án:** Theo mặc định, không. Header cacheability từ upstream có hiệu lực; `proxy_cache_valid` không ép lưu response bị đánh dấu `no-store`. Không bỏ qua header này nếu response chứa dữ liệu riêng tư hoặc không được phép lưu.

### Bài tập E — Cache stampede

Một URL phổ biến hết hạn cùng lúc và có 500 request tới trong một giây.

**Yêu cầu:** directive nào giúp giảm burst tới backend?

**Đáp án:** `proxy_cache_lock on;` cho phép một request điền cache entry trong khi các request cùng key chờ; điều chỉnh thêm `proxy_cache_lock_timeout` và `proxy_cache_lock_age`.

### Bài tập F — Stale có phù hợp không?

Backend catalog tạm thời lỗi. Cache còn một response cũ 2 phút. Endpoint số dư tài khoản cũng có một response cũ 2 phút.

**Câu hỏi:** có nên dùng stale cho cả hai không?

**Đáp án:** Catalog công khai có thể chấp nhận stale nếu sản phẩm và giá có chính sách freshness phù hợp. Số dư tài khoản thường không nên phát stale vì có thể gây quyết định sai; phải đánh giá yêu cầu nhất quán và an toàn nghiệp vụ.

### Bài tập G — Tìm nguyên nhân không có HIT

Access log luôn có `MISS`, key chứa `$request_uri`, upstream trả `Cache-Control: private`.

**Đáp án:** Response được upstream đánh dấu private nên không được lưu theo quy tắc mặc định. Kiểm tra xem endpoint có thực sự là dữ liệu công khai không; nếu private là đúng, giữ nguyên không cache. Không xóa header chỉ để tăng hit ratio.

## 14. Checklist trước khi bật proxy cache production

- [ ] Cache path được khai báo trong context `http` và zone name duy nhất.
- [ ] Cache directory tồn tại, đủ dung lượng và worker/cache manager có quyền phù hợp.
- [ ] `max_size`, `inactive`, `levels` và `keys_zone` phù hợp số lượng entry và filesystem.
- [ ] Chỉ bật cache cho route và method có thể chia sẻ an toàn.
- [ ] Cache key chứa scheme/host/path/query hoặc các chiều thực sự làm thay đổi response.
- [ ] Header làm thay đổi response được biểu diễn bằng `Vary` hoặc chiều key tương ứng.
- [ ] Cookie, Authorization và dữ liệu tenant/user được bypass/no-cache phù hợp.
- [ ] `proxy_cache_bypass` và `proxy_no_cache` được phân biệt và cấu hình đúng mục tiêu.
- [ ] `proxy_cache_valid` có TTL riêng cho status phù hợp; không cache lỗi dài tùy tiện.
- [ ] Đã kiểm tra `Cache-Control`, `Expires`, `X-Accel-Expires`, `Set-Cookie` và `Vary` từ upstream.
- [ ] Không bỏ qua header cacheability nếu chưa đánh giá rủi ro bảo mật và dữ liệu cá nhân.
- [ ] Cache lock được cân nhắc cho key phổ biến và backend dễ bị stampede.
- [ ] Revalidation/stale chỉ bật khi backend và nghiệp vụ hỗ trợ freshness đó.
- [ ] Retry/stale không che giấu lỗi ghi dữ liệu hoặc trạng thái tài chính.
- [ ] Có `$upstream_cache_status` trong log; header debug chỉ bật ở môi trường phù hợp.
- [ ] Đã thử MISS, HIT, EXPIRED, BYPASS, query khác nhau và response riêng tư.
- [ ] Đã kiểm tra hành vi khi restart, cache path đầy, upstream chậm và upstream lỗi.
- [ ] Chạy `nginx -t` trước reload và theo dõi hit ratio cùng correctness sau triển khai.

## 15. Tài liệu tham khảo

- [NGINX proxy module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html) — `proxy_cache_path`, `proxy_cache`, `proxy_cache_key`, `proxy_cache_valid`, bypass, no-cache, stale và lock.
- [NGINX caching guide](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_cache) — các directive cache và hành vi liên quan.
- [RFC 9111: HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111) — semantics của `Cache-Control`, freshness, validation và shared cache.

---

### Ghi nhớ

`proxy_cache_path` tạo nơi lưu response và shared memory zone; `proxy_cache` bật zone cho location; `proxy_cache_key` xác định request nào được xem là tương đương; `proxy_cache_valid` đặt TTL theo status khi upstream không cung cấp chính sách hết hạn có hiệu lực. Cache key phải phân biệt host, path, query và mọi chiều làm thay đổi response.

Hãy phân biệt `proxy_cache_bypass` (không đọc cache cho request) với `proxy_no_cache` (không lưu response). Với dữ liệu cá nhân, cookie hoặc authorization, mặc định không dùng cache chung. Theo dõi `$upstream_cache_status`, tôn trọng `Cache-Control`/`Set-Cookie`/`Vary`, và chỉ bật stale, revalidation hoặc cache lock khi hiểu rõ ảnh hưởng tới freshness và tính đúng đắn của dữ liệu.
