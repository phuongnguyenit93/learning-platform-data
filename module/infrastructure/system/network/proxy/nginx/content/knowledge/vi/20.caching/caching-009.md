# Quan sát HIT, MISS, BYPASS, EXPIRED và STALE qua `$upstream_cache_status`

## 1. Vì sao cần quan sát trạng thái cache?

Khi Nginx làm reverse proxy, `proxy_cache` có thể lưu response từ upstream để phục vụ những request tiếp theo. Cache giúp giảm số request tới ứng dụng, giảm độ trễ và ổn định hệ thống khi upstream chịu tải cao. Tuy nhiên, chỉ bật cache không đủ để biết hệ thống đang hoạt động đúng hay không.

Một request có thể được phục vụ trực tiếp từ cache, không tìm thấy bản sao, bỏ qua cache do điều kiện request, gặp entry đã hết hạn, dùng tạm bản stale khi upstream lỗi hoặc xác minh entry cũ với upstream.

Nginx cung cấp biến `$upstream_cache_status` để quan sát kết quả truy cập cache cho request qua proxy module. Các trạng thái thường gặp gồm `HIT`, `MISS`, `BYPASS`, `EXPIRED`, `STALE`, `UPDATING` và `REVALIDATED`.

Biến này trả lời câu hỏi **Nginx đã xử lý cache của request như thế nào**. Nó không phải HTTP response status, cũng không trực tiếp cho biết nghiệp vụ trong ứng dụng thành công hay thất bại.

Trong module **NETWORK_PROXY_NGINX**, người học cần biết cách bật proxy cache, ghi log trạng thái, đối chiếu với upstream status và giải thích các trạng thái để chẩn đoán cache hit ratio, cache bypass, nội dung stale và lỗi backend.

**Mục tiêu học tập:** sau bài này, người học có thể cấu hình `proxy_cache_path` và `proxy_cache`, ghi `$upstream_cache_status` vào access log, phân biệt bảy trạng thái, hiểu vai trò của `proxy_cache_bypass` và `proxy_no_cache`, bật revalidation/stale/background update và điều tra kết quả bất thường.

## 2. Luồng xử lý cơ bản của proxy cache

~~~mermaid
flowchart TD
    A["Client gửi request"] --> B["Nginx tạo cache key"]
    B --> C{"Có được phép lookup cache?"}
    C -->|Không| D["BYPASS: gửi request tới upstream"]
    C -->|Có| E{"Có entry fresh?"}
    E -->|Có| F["HIT: trả response từ cache"]
    E -->|Không có entry| G["MISS: gọi upstream"]
    E -->|Entry đã hết hạn| H{"Có thể dùng stale?"}
    H -->|Có| I["STALE hoặc UPDATING: trả bản cũ"]
    H -->|Không| J["EXPIRED: gọi upstream"]
    J --> K{"Có revalidate và upstream trả 304?"}
    K -->|Có| L["REVALIDATED: dùng body đã lưu"]
    K -->|Không| M["Lưu response mới nếu cacheable"]
    D --> N["Trả response upstream"]
    G --> M
    M --> N
~~~

Sơ đồ thể hiện các nhánh chính. Trạng thái cuối cùng phụ thuộc cache key, độ fresh, điều kiện bypass, response header từ upstream và các directive cache được bật.

### 2.1. Cache có hai bước độc lập

Một request có thể được xét ở hai thời điểm:

1. **Đọc cache:** Nginx có tìm và dùng entry hiện có hay không?
2. **Ghi cache:** response vừa nhận từ upstream có đủ điều kiện lưu lại hay không?

| Mục đích | Directive |
| --- | --- |
| Chọn vùng cache | `proxy_cache` |
| Bỏ qua việc đọc cache theo điều kiện request | `proxy_cache_bypass` |
| Không lưu response upstream theo điều kiện | `proxy_no_cache` |
| Đặt thời gian cache theo status | `proxy_cache_valid` |
| Cho phép dùng response stale | `proxy_cache_use_stale` |

Đặc biệt, `proxy_cache_bypass` và `proxy_no_cache` không thay thế cho nhau. Nếu request chứa cookie hoặc Authorization và cần tránh cả đọc lẫn ghi cache, thường phải cấu hình cả hai với cùng điều kiện.

## 3. Chuẩn bị vùng cache với proxy_cache_path

### 3.1. Khai báo cache zone

Directive `proxy_cache_path` được khai báo trong context `http`:

~~~nginx
http {
    proxy_cache_path /var/cache/nginx/app
        levels=1:2
        keys_zone=APP_CACHE:100m
        max_size=10g
        inactive=60m
        use_temp_path=off;
}
~~~

| Tham số | Vai trò |
| --- | --- |
| Đường dẫn /var/cache/nginx/app | Nơi lưu cache file trên đĩa |
| levels=1:2 | Chia cache file vào các thư mục con để tránh quá nhiều file trong một thư mục |
| keys_zone=APP_CACHE:100m | Tạo vùng nhớ chia sẻ tên APP_CACHE để lưu metadata/key của cache |
| max_size=10g | Giới hạn dung lượng cache trên đĩa theo cơ chế cache manager |
| inactive=60m | Entry không được truy cập trong 60 phút có thể bị loại bỏ dù chưa hết thời gian validity |
| use_temp_path=off | Ghi file tạm trong cấu trúc cache thay vì thư mục temp riêng |

`keys_zone` là vùng nhớ dùng chung giữa worker để tra cứu metadata cache; kích thước 100 MB **không phải** dung lượng body cache. Body được lưu trong cache directory trên đĩa.

`max_size` là giới hạn được cache manager duy trì bằng cách loại bỏ entry khi cần. Nó không có nghĩa mọi thời điểm dung lượng sẽ không bao giờ vượt giới hạn trong lúc tải cao hoặc khi cleanup chưa hoàn tất.

`inactive` đo thời gian entry không được truy cập, không phải thời gian freshness. Một entry có thể còn fresh nhưng bị loại bỏ vì không được dùng trong thời gian inactive.

### 3.2. Gắn zone vào server/location

~~~nginx
location /catalog/ {
    proxy_pass http://catalog_backend;
    proxy_cache APP_CACHE;
}
~~~

Tên sau `proxy_cache` phải trùng với tên zone đã khai báo trong `keys_zone`. Nếu chỉ khai báo `proxy_cache_path` mà không bật `proxy_cache` trong proxy location, request đó chưa sử dụng vùng cache.

### 3.3. Quyền truy cập thư mục

Nginx worker phải có quyền tạo và đọc file trong cache directory. Khi khởi tạo môi trường, tạo thư mục và gán owner/group theo user chạy Nginx. Nếu quyền sai, error log có thể xuất hiện lỗi permission denied và cache không hoạt động như dự kiến.

Không đặt cache directory ở thư mục tạm bị hệ điều hành tự xóa ngoài kế hoạch. Cần theo dõi dung lượng đĩa, inode và quyền truy cập.

## 4. Cache key quyết định request nào dùng chung entry

### 4.1. Key mặc định

Nginx mặc định dùng cache key dạng:

~~~nginx
proxy_cache_key $scheme$proxy_host$request_uri;
~~~

Key kết hợp scheme, proxy host và URI ban đầu gồm query string. Hai request có key khác nhau sẽ tra cứu hai cache entry khác nhau.

Ví dụ:

~~~text
https://api.example.test/catalog?page=1
https://api.example.test/catalog?page=2
~~~

Hai URL có query string khác nhau nên thường tạo cache key khác nhau.

### 4.2. Khi nào cần tùy chỉnh key?

~~~nginx
proxy_cache_key "$scheme|$host|$request_uri";
~~~

Tuy nhiên, không thêm biến vào key chỉ vì có thể. Key quá nhiều chiều làm giảm cache hit ratio và tạo nhiều bản sao. Key thiếu chiều phân biệt có thể khiến người dùng nhận response sai. GET và HEAD thường nên dùng chung cache entry; chỉ đưa method vào key nếu ứng dụng thật sự cần cache chúng như các representation khác nhau và đã kiểm tra hành vi chuyển HEAD sang GET của proxy cache.

Trước khi bỏ hoặc chuẩn hóa query string, cần xác minh query parameter nào làm thay đổi nội dung. Nếu page, locale, currency, format hoặc filter ảnh hưởng response thì cache key phải phản ánh các giá trị đó.

### 4.3. Cookie và Authorization không tự động trở thành cache key

Nếu upstream tạo nội dung theo cookie hoặc thông tin đăng nhập, không được mặc định rằng cache sẽ tự phân biệt mọi người dùng. Cần chọn một trong các cách:

- Bỏ qua cache lookup và không lưu response cho request có danh tính riêng.
- Thiết kế cache key có thành phần phân vùng an toàn, nếu thật sự cần cache theo nhóm người dùng.
- Tách endpoint công khai và endpoint cá nhân hóa thành các location/policy khác nhau.

Không đưa token thô hoặc session cookie vào cache key hay access log. Nếu phải phân vùng theo danh tính, dùng định danh ổn định đã được kiểm soát và đánh giá nguy cơ lộ dữ liệu.

### 4.4. Vary và representation

Nginx proxy cache tôn trọng header `Vary` từ upstream. Nếu response thay đổi theo `Accept-Encoding` hoặc header được liệt kê trong Vary, cache cần phân biệt representation tương ứng.

Kiểm tra response upstream và cache key trước khi tự thêm biến header vào key. Tránh tạo hai cơ chế phân biệt representation mâu thuẫn nhau.

## 5. Ý nghĩa của $upstream_cache_status

Đây là biến cần ghi lại để hiểu Nginx đã tương tác với cache ra sao.

| Trạng thái | Ý nghĩa | Hành vi thường thấy |
| --- | --- | --- |
| `HIT` | Tìm thấy response còn fresh trong cache | Trả response từ cache, thường không cần gọi upstream |
| `MISS` | Không có entry phù hợp trong cache | Gọi upstream; response có thể được lưu nếu cacheable |
| `BYPASS` | Request bỏ qua cache lookup do điều kiện bypass | Gọi upstream; việc lưu response còn phụ thuộc điều kiện và policy khác |
| `EXPIRED` | Có entry nhưng đã hết thời gian validity | Gọi upstream để lấy representation mới hoặc revalidate |
| `STALE` | Entry stale được dùng thay cho response upstream lỗi/không khả dụng | Trả response cũ theo chính sách stale |
| `UPDATING` | Entry stale được dùng trong khi request khác đang cập nhật cache | Trả bản cũ trong lúc update diễn ra nền |
| `REVALIDATED` | Entry stale được upstream xác nhận vẫn còn hợp lệ | Dùng body đã lưu và cập nhật metadata cache |

Nếu access log hiển thị dấu gạch ngang thay vì một trạng thái, hãy kiểm tra request có đi qua proxy location bật cache hay không và biến có được áp dụng trong ngữ cảnh đó không. Dấu gạch ngang không phải một trạng thái cache bổ sung và không nên tự diễn giải thành MISS hoặc BYPASS.

### 5.1. HIT

`HIT` nghĩa là Nginx tìm thấy entry phù hợp và entry còn fresh. Response được phục vụ từ cache:

~~~text
cache_status=HIT upstream_status=-
~~~

`$upstream_status` có thể không có giá trị vì Nginx không cần gọi upstream cho request này. Đây là dấu hiệu bình thường của cache hit.

### 5.2. MISS

`MISS` nghĩa là không tìm thấy entry cho cache key hiện tại. Nginx gửi request tới upstream:

~~~text
cache_status=MISS upstream_status=200
~~~

Nếu response hợp lệ để cache, Nginx có thể lưu lại. Request tiếp theo cùng key, trong thời hạn validity và không bị bypass, có thể trở thành HIT.

MISS không nhất thiết là lỗi. Request lần đầu, URL mới, query string mới hoặc entry vừa bị xóa đều có thể tạo MISS.

### 5.3. BYPASS

`BYPASS` nghĩa là request được cấu hình bỏ qua việc đọc cache, thường do điều kiện `proxy_cache_bypass`:

~~~text
cache_status=BYPASS upstream_status=200
~~~

Ví dụ request có Authorization hoặc cookie phiên đăng nhập có thể bị bypass để lấy response trực tiếp từ upstream.

BYPASS không tự động chứng minh response sẽ không được ghi vào cache. Muốn ngăn lưu response, phải xét thêm `proxy_no_cache`.

### 5.4. EXPIRED

`EXPIRED` nghĩa là cache key đã có entry nhưng entry không còn fresh. Nginx cần hỏi upstream:

~~~text
cache_status=EXPIRED upstream_status=200
~~~

Nếu upstream trả nội dung mới, Nginx có thể thay cache entry cũ bằng response mới khi response cacheable.

Nếu bật `proxy_cache_revalidate` và upstream xác nhận nội dung không đổi bằng 304, trạng thái có thể là `REVALIDATED` thay vì tải lại body.

### 5.5. STALE

`STALE` nghĩa là Nginx trả response cũ đã hết hạn vì một điều kiện cho phép stale, thường là upstream lỗi hoặc timeout:

~~~text
cache_status=STALE upstream_status=502
~~~

Điều này giúp ứng dụng tiếp tục phục vụ tạm thời khi backend gặp sự cố. Tuy nhiên, nội dung có thể cũ; không dùng stale cho mọi loại dữ liệu, nhất là số dư, quyền truy cập, tồn kho hoặc trạng thái giao dịch cần tính nhất quán cao.

### 5.6. UPDATING

`UPDATING` thường xuất hiện khi entry stale được trả cho client trong lúc Nginx đang cập nhật entry ở nền hoặc một request khác đang thực hiện việc cập nhật, theo cấu hình stale/update.

~~~text
cache_status=UPDATING upstream_status=-
~~~

Client nhận bản stale để giảm độ trễ, còn request update tiếp tục lấy bản mới. Nếu upstream chậm, nhiều client có thể tiếp tục nhận bản stale trong thời gian được cho phép.

### 5.7. REVALIDATED

`REVALIDATED` xuất hiện khi entry stale được xác minh với upstream bằng conditional request và upstream trả 304 Not Modified. Nginx tiếp tục dùng body đã lưu và cập nhật thông tin freshness:

~~~text
cache_status=REVALIDATED upstream_status=304
~~~

Đây là kết quả tốt: nội dung không cần tải lại, nhưng freshness được xác nhận với origin.

## 6. Phân biệt cache status với HTTP status

`$upstream_cache_status` và `$status` mô tả hai khía cạnh khác nhau:

| Biến | Trả lời câu hỏi | Ví dụ |
| --- | --- | --- |
| `$upstream_cache_status` | Cache được sử dụng như thế nào? | HIT, MISS, BYPASS, EXPIRED |
| `$status` | Nginx trả HTTP status nào cho client? | 200, 304, 404, 502 |
| `$upstream_status` | Upstream trả HTTP status nào? | 200, 304, 500, 502 |
| `$upstream_addr` | Nginx đã liên hệ upstream nào? | 10.0.0.10:8080 |
| `$request_time` | Tổng thời gian Nginx xử lý request | 0.012 |
| `$upstream_response_time` | Thời gian nhận response từ upstream | 0.145 |

Ví dụ:

| Cache status | HTTP status | Upstream status | Cách đọc |
| --- | ---: | ---: | --- |
| HIT | 200 | - | Trả bản cache còn fresh |
| MISS | 200 | 200 | Cache miss, upstream trả nội dung mới |
| EXPIRED | 200 | 200 | Entry hết hạn, upstream trả nội dung mới |
| REVALIDATED | 200 | 304 | Upstream xác nhận body cũ vẫn hợp lệ |
| STALE | 200 | 502 | Trả bản stale dù upstream gặp lỗi |
| BYPASS | 200 | 200 | Request bỏ qua lookup và lấy response upstream |

HTTP 200 không có nghĩa cache hit. Ngược lại, cache MISS cũng không có nghĩa request thất bại. Một request MISS có thể trả HTTP 200 bình thường.

Không dùng riêng HTTP 2xx/5xx để đo hiệu quả cache. Hãy theo dõi cache status và HTTP status như hai nhóm metric riêng.

## 7. Cấu hình hoàn chỉnh để quan sát cache status

~~~nginx
http {
    proxy_cache_path /var/cache/nginx/app
        levels=1:2
        keys_zone=APP_CACHE:100m
        max_size=10g
        inactive=60m
        use_temp_path=off;

    map $http_authorization $skip_cache_auth {
        default 1;
        ""      0;
    }

    map $http_cookie $skip_cache_cookie {
        default 1;
        ""      0;
    }

    upstream app_backend {
        server 10.0.0.11:8080;
        server 10.0.0.12:8080;
    }

    log_format cache_observe
        '$time_iso8601 '
        'client=$remote_addr '
        'request="$request" '
        'status=$status '
        'cache=$upstream_cache_status '
        'upstream_status="$upstream_status" '
        'upstream_addr="$upstream_addr" '
        'request_time=$request_time '
        'upstream_time="$upstream_response_time"';

    server {
        listen 80;
        server_name app.example.test;

        access_log /var/log/nginx/cache-access.log cache_observe;

        location /public/ {
            proxy_pass http://app_backend;

            proxy_cache APP_CACHE;
            proxy_cache_key "$scheme|$host|$request_uri";
            proxy_cache_methods GET HEAD;
            proxy_cache_valid 200 10m;
            proxy_cache_valid 404 1m;

            proxy_cache_bypass $skip_cache_auth $skip_cache_cookie;
            proxy_no_cache $skip_cache_auth $skip_cache_cookie;

            proxy_cache_lock on;
            proxy_cache_revalidate on;

            add_header X-Cache-Status $upstream_cache_status always;
        }
    }
}
~~~

Ví dụ giả định upstream chỉ trả nội dung công khai ở location `/public/`. Nếu backend có nội dung cá nhân hóa mà không được nhận diện đầy đủ bằng Authorization/cookie, cần điều chỉnh policy trước khi bật cache. Trong production, có thể chỉ phát header X-Cache-Status ở môi trường nội bộ hoặc giới hạn người nhận.

### 7.1. Vì sao có cả proxy_cache_bypass và proxy_no_cache?

Hai map ở trên đặt biến skip thành 1 khi request có Authorization hoặc cookie:

- `proxy_cache_bypass` ngăn Nginx dùng entry cache cho request đó.
- `proxy_no_cache` ngăn response nhận từ upstream được ghi vào cache.

Nếu chỉ dùng `proxy_no_cache`, Nginx vẫn có thể đọc một entry cache có sẵn trước khi xét việc lưu response. Với endpoint cá nhân hóa, điều này có thể gây rò rỉ dữ liệu.

Nếu chỉ dùng `proxy_cache_bypass`, request lấy response từ upstream nhưng response đó vẫn có thể được ghi vào cache nếu không có điều kiện `proxy_no_cache` tương ứng.

### 7.2. Header X-Cache-Status

~~~http
X-Cache-Status: HIT
~~~

Header này giúp kiểm tra nhanh bằng curl hoặc DevTools. Đây là header do cấu hình tự thêm, không phải header chuẩn HTTP cache. Tránh để lộ thông tin nội bộ nếu không cần thiết.

## 8. Ghi log và đọc chuỗi request

### 8.1. Access log tối thiểu

Nên ghi ít nhất:

- `$upstream_cache_status`: trạng thái cache.
- `$status`: HTTP status gửi cho client.
- `$upstream_status`: HTTP status từ upstream.
- `$upstream_addr`: peer được liên hệ.
- `$request_time`: tổng thời gian request.
- `$upstream_response_time`: thời gian upstream.

Ví dụ:

~~~text
2026-12-06T11:00:00+00:00 request="GET /public/items" status=200 cache=MISS upstream_status="200" upstream_addr="10.0.0.11:8080" request_time=0.084 upstream_time="0.083"
2026-12-06T11:00:01+00:00 request="GET /public/items" status=200 cache=HIT upstream_status="-" upstream_addr="-" request_time=0.001 upstream_time="-"
~~~

Request đầu gọi upstream và có thể ghi cache. Request thứ hai được phục vụ từ cache nên không cần upstream.

### 8.2. Đọc nhiều request cùng cache key

| Lần | Cache status | Upstream status | Diễn giải |
| ---: | --- | --- | --- |
| 1 | MISS | 200 | Chưa có entry, lấy response từ backend |
| 2 | HIT | - | Entry còn fresh, trả cache |
| 3 | HIT | - | Tiếp tục trả cache |
| 4 | EXPIRED | 200 | Entry stale, lấy response mới |
| 5 | HIT | - | Entry vừa cập nhật được dùng lại |

Chuỗi này là hành vi thường thấy khi TTL hết hạn. Nếu request thứ hai vẫn MISS, hãy kiểm tra cache key, response header, điều kiện bypass và khả năng response không được lưu.

### 8.3. Không kết luận từ một dòng log

Một dòng MISS có thể là bình thường khi URL vừa xuất hiện. Một dòng BYPASS có thể là chủ đích bảo mật. Một dòng STALE có thể là cơ chế chịu lỗi đang hoạt động. Cần nhóm log theo URL/cache key, thời gian, upstream và loại request để nhận diện xu hướng.

Không ghi cookie, Authorization, token hoặc toàn bộ query string có thể chứa bí mật. Nếu cần phân tích cache key, ghi phiên bản đã lọc hoặc hash không thể đảo ngược theo chính sách bảo mật.

## 9. Điều khiển validity và response nào được cache

### 9.1. proxy_cache_valid

~~~nginx
proxy_cache_valid 200 10m;
proxy_cache_valid 301 302 1m;
proxy_cache_valid 404 30s;
~~~

Directive này đặt thời gian cache cho các HTTP status được chỉ định. Thông tin freshness từ upstream như `X-Accel-Expires`, `Expires` và `Cache-Control` cũng ảnh hưởng quyết định cache.

Không cache mọi lỗi trong thời gian dài. 404 có thể là tạm thời khi deploy, còn 500 có thể chứa response không nên lưu.

### 9.2. Header từ upstream

Nginx mặc định xem xét các header điều khiển cache từ upstream, bao gồm `X-Accel-Expires`, `Expires`, `Cache-Control`, `Set-Cookie` và `Vary`.

Ví dụ response có `Cache-Control: private` hoặc `no-store` thường không nên được shared proxy cache lưu. Response có Set-Cookie cũng bị loại khỏi cache theo hành vi mặc định của proxy cache.

Không dùng `proxy_ignore_headers` để bỏ qua các header trên chỉ nhằm tăng hit ratio. Việc bỏ qua Set-Cookie, Cache-Control hoặc Vary có thể khiến cache lưu nội dung sai người nhận hoặc sai representation.

### 9.3. Phương thức được cache

Proxy cache mặc định áp dụng cho GET và HEAD. Có thể khai báo rõ:

~~~nginx
proxy_cache_methods GET HEAD;
~~~

Không cache POST/PUT/PATCH/DELETE theo cách chung chung. Các phương thức thay đổi trạng thái cần phân tích idempotency, request body, quyền và semantics của ứng dụng trước khi thiết kế cache.

### 9.4. Response có Set-Cookie

Nếu upstream trả Set-Cookie, Nginx mặc định không lưu response đó vào proxy cache. Đây là hành vi bảo vệ quan trọng cho response có session.

Không cấu hình:

~~~nginx
proxy_ignore_headers Set-Cookie;
~~~

trừ khi đã chứng minh response không chứa dữ liệu cá nhân và hiểu rõ tác động. Bỏ qua header này có thể làm shared cache phân phối nhầm cookie hoặc nội dung theo session.

## 10. Revalidation và trạng thái REVALIDATED

### 10.1. Bật revalidation

~~~nginx
proxy_cache_revalidate on;
~~~

Khi cache entry stale, Nginx có thể dùng conditional request với `If-Modified-Since` và `If-None-Match` dựa trên metadata đã lưu. Nếu upstream trả 304, Nginx cập nhật metadata và dùng body cache cũ.

Revalidation chỉ tiết kiệm việc truyền body khi response đã lưu có validator phù hợp. Nếu upstream không cung cấp ETag hoặc Last-Modified, Nginx không có validator tương ứng để xác minh nội dung và có thể phải lấy response mới.

### 10.2. Nhận diện trong log

~~~text
cache=REVALIDATED status=200 upstream_status=304
~~~

Client thường nhận representation đầy đủ với HTTP status phù hợp, trong khi upstream chỉ cần trả 304 xác nhận nội dung không đổi. Vì vậy `$status` và `$upstream_status` có thể khác nhau.

### 10.3. Revalidation khác cache hit

- HIT: entry còn fresh, không cần hỏi upstream.
- REVALIDATED: entry đã stale, Nginx hỏi upstream và upstream xác nhận body cũ còn hợp lệ.
- EXPIRED: entry stale, Nginx hỏi upstream để lấy nội dung mới hoặc xử lý theo response mới.

Revalidation giảm băng thông body nhưng vẫn tạo request tới origin. Nếu upstream có độ trễ cao, nhiều lần revalidation vẫn tạo tải đáng kể.

## 11. Phục vụ stale khi upstream lỗi

### 11.1. proxy_cache_use_stale

~~~nginx
proxy_cache_use_stale
    error
    timeout
    invalid_header
    updating
    http_500
    http_502
    http_503
    http_504;
~~~

Các điều kiện chỉ ra loại lỗi hoặc trạng thái mà Nginx được phép dùng bản cache cũ. Chọn điều kiện phù hợp với SLA và tính nhất quán của dữ liệu.

### 11.2. Nhận diện STALE

~~~text
cache=STALE status=200 upstream_status=502
~~~

HTTP status phía client có thể là 200 vì Nginx trả nội dung cache cũ. Upstream status cho biết lần thử backend đã timeout hoặc trả lỗi.

Không kết luận backend khỏe chỉ vì client vẫn nhận 200. Cần theo dõi cả cache status và upstream status.

### 11.3. Dữ liệu nào không nên dùng stale?

Stale có ích với nội dung công khai ít thay đổi như trang danh mục, bài viết hoặc cấu hình ít nhạy cảm. Cần thận trọng với số dư và lịch sử tài chính, tình trạng thanh toán/đơn hàng, quyền truy cập, tồn kho hoặc dữ liệu cần cập nhật gần thời gian thực.

Nếu dùng stale cho các dữ liệu trên, cần có giới hạn freshness và cơ chế ứng dụng xử lý tính nhất quán.

## 12. Background update và UPDATING

### 12.1. Cấu hình

~~~nginx
proxy_cache_background_update on;
proxy_cache_use_stale updating error timeout http_500 http_502 http_503 http_504;
~~~

Khi entry stale, Nginx có thể trả bản stale ngay cho client và gửi request cập nhật ở nền. Điều này tránh để mọi client cùng chờ upstream chỉ vì một cache entry vừa hết hạn.

### 12.2. Nhận diện UPDATING

~~~text
cache=UPDATING status=200 upstream_status="-"
~~~

Client được phục vụ từ entry stale trong khi một request khác đang cập nhật. Không có upstream status cho request hiện tại nếu chính request đó không gọi upstream.

### 12.3. Điều kiện và giới hạn

Background update không làm dữ liệu stale trở thành dữ liệu mới ngay lập tức. Nếu upstream liên tục lỗi hoặc update không thành công, Nginx có thể tiếp tục phục vụ bản stale trong giới hạn chính sách. Theo dõi tuổi entry, lỗi upstream và thời gian cập nhật.

## 13. Cache lock và nhiều request đồng thời

### 13.1. Vấn đề cache stampede

Khi một entry hết hạn và có hàng trăm request cùng tới, nếu mọi request đều gọi upstream, backend có thể nhận một đợt tải đột biến. Hiện tượng này thường được gọi là cache stampede.

### 13.2. Bật proxy_cache_lock

~~~nginx
proxy_cache_lock on;
proxy_cache_lock_timeout 5s;
proxy_cache_lock_age 10s;
~~~

Với một cache key, Nginx cho phép một request điền entry; các request khác chờ entry được tạo hoặc chờ tới giới hạn cấu hình. Điều này giảm số request đồng thời tới upstream khi cache miss.

`proxy_cache_lock_timeout` và `proxy_cache_lock_age` điều khiển thời gian chờ và thời gian một request được xem là đang giữ lock. Nếu timeout/age bị vượt, request khác có thể được phép đi upstream theo quy tắc của directive.

Cache lock giảm tải stampede nhưng không thay thế giới hạn concurrency, rate limit hoặc khả năng chịu tải của backend.

## 14. BYPASS và NO_CACHE trong vận hành thực tế

### 14.1. Bypass theo Authorization

~~~nginx
map $http_authorization $skip_auth_cache {
    default 1;
    ""      0;
}

location /api/ {
    proxy_cache API_CACHE;
    proxy_cache_bypass $skip_auth_cache;
    proxy_no_cache $skip_auth_cache;
    proxy_pass http://api_backend;
}
~~~

Request có Authorization sẽ bỏ qua cache lookup và không lưu response. Request không có Authorization vẫn tuân theo policy cache chung.

### 14.2. Bypass theo cookie

~~~nginx
map $http_cookie $skip_cookie_cache {
    default 1;
    ""      0;
}
~~~

Map trên bỏ qua cache khi có bất kỳ cookie nào. Đây là cách bảo thủ nhưng có thể làm giảm hit ratio nếu cookie chỉ chứa analytics hoặc tùy chọn không ảnh hưởng response. Trong hệ thống thực tế, có thể parse/chuẩn hóa cookie cần thiết bằng map hoặc tách route công khai/riêng tư, nhưng phải chứng minh không có cookie nào làm nội dung thay đổi trước khi cho cache dùng chung.

### 14.3. Phân biệt bằng log

| Cấu hình | Trạng thái thường thấy | Ý nghĩa |
| --- | --- | --- |
| proxy_cache_bypass condition đúng | BYPASS | Không đọc entry cache cho request |
| proxy_no_cache condition đúng, không bypass | Có thể là MISS hoặc HIT tùy cache lookup | Response hiện tại không được lưu; lookup vẫn có thể diễn ra |
| Cả hai condition đúng | BYPASS | Bỏ qua lookup và không lưu response |

Nếu chỉ nhìn thấy MISS, không thể biết response có được lưu hay không. Cần xem điều kiện proxy_no_cache, response headers upstream và log của request kế tiếp.

## 15. Chẩn đoán theo trạng thái cache

| Dấu hiệu log | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| MISS liên tục cùng URL | Key thay đổi, response không cacheable, TTL quá ngắn hoặc entry bị xóa | So sánh cache key, query, Cache-Control, Set-Cookie và validity |
| BYPASS nhiều | Request có Authorization/cookie hoặc điều kiện bypass luôn đúng | Kiểm tra map và tỷ lệ request cần cá nhân hóa |
| EXPIRED tăng đột biến | TTL đồng loạt hết hạn hoặc upstream validity ngắn | Xem cache_valid, header origin và thời điểm deploy |
| STALE tăng | Upstream timeout/lỗi nhưng stale policy đang dùng | Đối chiếu upstream_status, error log và tuổi cache |
| UPDATING xuất hiện nhiều | Nhiều request đến entry stale trong khi background refresh chạy | Kiểm tra upstream latency và kết quả update |
| REVALIDATED nhiều | Entry stale thường xuyên nhưng nội dung ít đổi | Cân nhắc TTL phù hợp và kiểm tra ETag/Last-Modified upstream |
| HIT thấp dù traffic lặp lại | Cache key quá rộng, bypass, Set-Cookie, Vary hoặc TTL ngắn | Kiểm tra từng yếu tố và phân tích theo route |
| HIT cao nhưng nội dung sai | Cache key thiếu biến phân biệt hoặc cache nội dung riêng tư | Kiểm tra tenant, cookie, auth, Vary và purge |
| HTTP 200 cùng STALE | Nginx trả nội dung cũ trong lúc upstream lỗi | Không đánh giá backend chỉ bằng client status |
| HIT nhưng upstream_status rỗng | Không có request tới upstream | Đây là hành vi bình thường của cache hit |

### 15.1. MISS liên tục

Kiểm tra cache key thực tế, host/scheme/query, Authorization/cookie, Set-Cookie, Cache-Control, Vary, inactive timeout và eviction do max_size.

### 15.2. BYPASS ngoài dự kiến

In log các điều kiện đã chuẩn hóa (không ghi token/cookie thô) để xem map nào đang kích hoạt. Kiểm tra biến map tương ứng. Map có default 1 sẽ bypass khi giá trị không khớp nhánh cho phép.

### 15.3. STALE kéo dài

Nếu STALE kéo dài, kiểm tra upstream có lỗi DNS/connect/timeout/5xx không, cache entry cũ bao lâu, proxy_cache_use_stale cho phép điều kiện nào, có giới hạn stale ở tầng ứng dụng không và có cảnh báo riêng khi phục vụ stale không.

STALE là cơ chế dự phòng, không phải trạng thái khỏe mạnh kéo dài vô hạn.

## 16. Đo cache hit ratio đúng cách

### 16.1. Đếm trạng thái

Có thể nhóm log theo `$upstream_cache_status` để đếm HIT, MISS, EXPIRED, REVALIDATED, BYPASS, STALE và UPDATING. Các trạng thái có ý nghĩa khác nhau; không gộp tất cả thành hit/miss mà không công bố quy tắc.

### 16.2. Công thức tham khảo

\[
\text{Hit ratio} =
\frac{\text{HIT}}
{\text{HIT}+\text{MISS}+\text{EXPIRED}+\text{REVALIDATED}}
\times 100\%
\]

Đây là một cách định nghĩa nội bộ để đo request được phục vụ từ entry fresh mà không revalidate. Tùy mục tiêu, có thể tính thêm REVALIDATED như một dạng cache reuse thành công hoặc loại BYPASS khỏi mẫu số.

Không có một công thức duy nhất phù hợp mọi hệ thống. Cần công bố rõ mẫu số có tính BYPASS hay không, REVALIDATED được xem là hit có điều kiện hay upstream interaction, STALE/UPDATING được xem là cache served hay degraded response, và metric đếm request hay byte.

Hit ratio theo request không phản ánh dung lượng byte tiết kiệm. Một response HTML 2 KB và file video 200 MB đều có thể được tính là một request. Với nội dung lớn, theo dõi thêm byte served from cache và upstream bytes.

### 16.3. Phân nhóm theo route

Đừng chỉ xem hit ratio toàn hệ thống. Hãy phân nhóm theo route/loại tài nguyên, cache zone, HTTP method, upstream/backend, public và authenticated traffic, cache status và HTTP status.

Tránh ghi nguyên query string hoặc cookie nhạy cảm vào nhãn metric vì có thể tạo cardinality rất lớn và lộ dữ liệu.

## 17. Thử nghiệm bằng curl

Giả sử Nginx có header debug:

~~~nginx
add_header X-Cache-Status $upstream_cache_status always;
~~~

Gọi cùng URL nhiều lần:

~~~bash
curl -sSI http://app.example.test/public/items
curl -sSI http://app.example.test/public/items
curl -sSI http://app.example.test/public/items
~~~

Nếu response cacheable và cùng cache key, lần đầu thường là MISS; những lần tiếp theo trong TTL thường là HIT.

Để thử BYPASS, gửi Authorization header:

~~~bash
curl -sSI \
  -H 'Authorization: Bearer example-token' \
  http://app.example.test/public/items
~~~

Trong lab, token chỉ là giá trị giả. Không đưa token thật vào shell history hoặc log.

Để thử EXPIRED, đặt TTL rất ngắn trong môi trường lab, đợi entry hết hạn rồi gọi lại URL. Để thử STALE, cần có entry đã cache trước đó, sau đó làm upstream timeout/lỗi và cấu hình proxy_cache_use_stale phù hợp.

## 18. Bài tập tình huống và lời giải

### Bài 1 — Hai request liên tiếp

Request đầu ghi `cache=MISS upstream_status=200`. Request thứ hai ghi `cache=HIT upstream_status=-`.

**Đáp án:** lần đầu chưa có entry nên Nginx gọi upstream và lưu response. Lần hai tìm thấy entry fresh nên trả từ cache; upstream status trống là bình thường.

### Bài 2 — Vì sao request có token vẫn nhận cache?

Location chỉ có `proxy_no_cache $skip_auth_cache;`, không có `proxy_cache_bypass`.

**Đáp án:** proxy_no_cache ngăn lưu response mới nhưng không bỏ qua lookup cache. Request vẫn có thể nhận entry đã tồn tại. Với request cá nhân hóa, thêm proxy_cache_bypass cùng điều kiện.

### Bài 3 — EXPIRED nhưng upstream status là 304

Log ghi `cache=REVALIDATED upstream_status=304`.

**Đáp án:** Nginx dùng validator để hỏi upstream; upstream xác nhận representation chưa thay đổi. Nginx dùng body đã cache và cập nhật metadata.

### Bài 4 — HTTP 200 nhưng cache status STALE

Upstream timeout, Nginx trả response cache cũ với HTTP 200.

**Đáp án:** client nhận nội dung stale để duy trì dịch vụ. HTTP 200 không chứng minh upstream khỏe; cần theo dõi cache status, upstream status và tuổi entry.

### Bài 5 — UPDATING khác STALE thế nào?

**Đáp án:** STALE là response cũ được dùng vì upstream gặp điều kiện lỗi/không khả dụng cho phép stale. UPDATING là response cũ được dùng trong lúc một thao tác cập nhật cache đang diễn ra. Cả hai đều có thể trả nội dung cũ.

### Bài 6 — MISS liên tục dù URL giống nhau

**Đáp án:** kiểm tra cache key thực tế, host/scheme/query, Authorization/cookie, Set-Cookie, Cache-Control, Vary, inactive timeout và eviction do max_size. URL giống nhau ở giao diện chưa chắc cache key giống nhau.

### Bài 7 — BYPASS có nghĩa response không được lưu?

**Đáp án:** không nhất thiết. BYPASS biểu thị request bỏ qua cache lookup. Muốn ngăn lưu response phải cấu hình proxy_no_cache phù hợp. Hai directive phục vụ hai giai đoạn khác nhau.

### Bài 8 — HIT ratio cao nhưng người dùng nhận dữ liệu sai tenant

**Đáp án:** nghi ngờ cache key không phân biệt tenant hoặc dữ liệu cá nhân hóa đang được cache chung. Tạm ngừng cache route đó, kiểm tra auth/cookie/Vary và thiết kế lại phân vùng key trước khi bật lại.

## 19. Checklist vận hành proxy cache

- [ ] Khai báo cache path và keys_zone ở context http.
- [ ] Đảm bảo worker có quyền đọc/ghi cache directory.
- [ ] Bật proxy_cache đúng zone trong location cần cache.
- [ ] Cache key chứa đủ các yếu tố làm thay đổi representation.
- [ ] Không đưa token/cookie thô vào key hoặc log.
- [ ] Phân biệt proxy_cache_bypass và proxy_no_cache.
- [ ] Bỏ qua lookup và không lưu response cho request cá nhân hóa khi cần.
- [ ] Xem xét Cache-Control, Expires, Set-Cookie và Vary từ upstream.
- [ ] Đặt proxy_cache_valid theo loại status và dữ liệu.
- [ ] Dùng proxy_cache_revalidate khi cần conditional validation.
- [ ] Chỉ dùng proxy_cache_use_stale cho dữ liệu phù hợp.
- [ ] Cân nhắc proxy_cache_background_update và proxy_cache_lock để giảm stampede.
- [ ] Ghi $upstream_cache_status cùng status, upstream_status và timing.
- [ ] Theo dõi cache hit ratio, byte saved, stale serving và upstream errors.
- [ ] Có cảnh báo khi STALE kéo dài hoặc BYPASS/MISS tăng bất thường.
- [ ] Theo dõi dung lượng đĩa, inode, cache eviction và quyền truy cập.

## 20. Tài liệu tham khảo

- [Nginx — Module ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): proxy_cache, proxy_cache_bypass, proxy_no_cache, stale, lock, revalidation và $upstream_cache_status.
- [Nginx — proxy_cache_path](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_cache_path): cache directory, keys_zone, max_size, inactive và cache manager.
- [Nginx — A Guide to Caching with Nginx](https://www.nginx.com/blog/nginx-caching-guide/): kiến trúc cache, validity, bypass và vận hành.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): freshness, validation và cache semantics ở HTTP.
