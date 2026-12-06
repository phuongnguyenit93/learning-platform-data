# Xóa hoặc vô hiệu hóa cache: đổi khóa, thời hạn và giới hạn tính năng purge

## 1. Vì sao cần vô hiệu hóa cache?

Trong module **NETWORK_PROXY_NGINX**, Nginx được thực hành làm web server và reverse proxy với virtual host, location, upstream, cân bằng tải, TLS/HTTPS, cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước backend. Khi nội dung ở origin thay đổi, cache có thể vẫn giữ bản cũ và tiếp tục trả về cho client. Vận hành cần biết khi nào bản cache cũ không còn được dùng, khi nào file bị xóa khỏi đĩa và cách xử lý khi phải cập nhật ngay.

Các tình huống thường gặp:

- Một trang sản phẩm đã đổi giá nhưng Nginx vẫn trả bản cũ.
- Một file cấu hình hoặc ảnh đã được thay thế tại cùng URL.
- Một API trước đây công khai nay chứa dữ liệu riêng tư.
- Một bản phát hành mới cần vô hiệu hóa đồng loạt các response thuộc phiên bản trước.
- Một response lỗi tạm thời bị cache và tiếp tục xuất hiện sau khi origin đã phục hồi.
- Nhiều lớp cache như browser, CDN và Nginx không cùng thời điểm cập nhật.

**Cache invalidation** là việc làm cho một cache entry không còn được dùng để trả response cho request mới. **Purge** là một cách invalidation chủ động theo cache key. Hai khái niệm này không đồng nghĩa với việc xóa ngay mọi file cache khỏi filesystem.

Bài học tập trung vào ba nhóm phương pháp:

1. Đặt TTL và thời hạn hợp lý để response tự hết freshness.
2. Đổi cache key hoặc namespace để request mới không còn tìm thấy entry cũ.
3. Dùng purge khi nền tảng Nginx hỗ trợ, hiểu giới hạn của phiên bản và gói triển khai.

### Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt response hết hạn, cache entry không hoạt động, eviction và purge.
- Giải thích vai trò của Cache-Control, Expires, X-Accel-Expires và proxy_cache_valid.
- Hiểu vì sao inactive không phải TTL.
- Vô hiệu hóa cache bằng cách đổi cache key hoặc namespace.
- Dùng URL có content hash để thay thế nội dung tĩnh an toàn.
- Phân biệt proxy_cache off, proxy_cache_bypass và proxy_no_cache.
- Nhận biết giới hạn tính năng purge trong Nginx open source.
- Cấu hình purge theo key/wildcard khi dùng gói có hỗ trợ.
- Bảo vệ purge endpoint và tránh xóa nhầm cache.
- Xử lý cache ở nhiều tầng và các request đang chạy đồng thời.
- Kiểm thử invalidation, TTL, cache status và cleanup bằng curl/log.

## 2. Phân biệt hết hạn, không hoạt động, eviction và purge

Các thuật ngữ sau thường bị dùng lẫn nhau, nhưng mô tả những sự kiện khác nhau.

| Cơ chế | Điều gì xảy ra? | Entry có thể còn trên đĩa? | Request tiếp theo |
| --- | --- | --- | --- |
| Freshness hết hạn | Entry chuyển sang trạng thái stale theo TTL/cache headers | Có | Nginx cần lấy bản mới hoặc revalidate; stale có thể được dùng nếu policy cho phép. |
| Inactive cleanup | Entry không được truy cập trong khoảng inactive được cấu hình | Có thể bị xóa | Request sau phải tạo cache entry mới từ upstream. |
| Eviction do dung lượng | Cache manager xóa entry ít được dùng khi cache vượt max_size hoặc thiếu dung lượng | Entry bị chọn sẽ bị xóa | Request sau cần lấy response lại. |
| Purge | Một lệnh có quyền làm entry tương ứng không còn được dùng trong cache | Với wildcard, file có thể còn trên đĩa tới khi cleanup | Request mới không nên nhận entry đã purge. |
| Đổi cache key | Request mới dùng một key khác, nên không tra cứu entry cũ | Có | Request mới tạo entry theo key mới. |

Sơ đồ:

~~~text
Response được cache
       |
       v
   Entry còn fresh?
    /          \
  Có            Không
  |               |
Dùng lại       Revalidate hoặc lấy mới
                  |
                  v
          Entry cũ còn được giữ?
             /          \
           Có            Không
           |               |
  Chờ cleanup/eviction   Cache MISS
  hoặc purge             và lấy từ origin
~~~

Một entry đã stale không nhất thiết bị xóa khỏi đĩa ngay. Tương tự, một file cache không được truy cập trong thời gian dài có thể bị xóa dù response vẫn còn freshness. Phải chọn đúng cơ chế theo mục tiêu vận hành.

## 3. TTL: cách thông thường để cache tự hết hạn

TTL (time to live) xác định khoảng thời gian response được xem là fresh. Với Nginx proxy cache, thời gian có thể đến từ các nguồn sau:

1. **X-Accel-Expires** do upstream gửi.
2. **Cache-Control** hoặc **Expires** trong response.
3. **proxy_cache_valid** làm thời hạn fallback theo HTTP status khi upstream không cung cấp chính sách freshness phù hợp.

Ví dụ origin gửi:

~~~http
Cache-Control: public, max-age=300
~~~

Nginx có thể dùng response trong 300 giây khi entry còn fresh. Khi hết thời hạn, request tiếp theo phải lấy bản mới hoặc xác thực lại theo cấu hình.

Một cấu hình fallback:

~~~nginx
location /catalog/ {
    proxy_cache catalog_cache;

    proxy_cache_valid 200 301 302 5m;
    proxy_cache_valid 404 30s;

    proxy_pass http://catalog_origin;
}
~~~

Trong ví dụ, response 200/301/302 có thời hạn fallback 5 phút và 404 có thời hạn 30 giây. Nếu origin gửi X-Accel-Expires, Cache-Control hoặc Expires có hiệu lực, hãy kiểm tra thứ tự ưu tiên trước khi kỳ vọng proxy_cache_valid được dùng.

### 3.1. X-Accel-Expires

Origin có thể điều khiển thời gian cache của Nginx bằng:

~~~http
X-Accel-Expires: 60
~~~

Giá trị là số giây. Giá trị 0 yêu cầu không cache response. Nếu giá trị bắt đầu bằng ký tự **@**, Nginx hiểu đó là thời điểm tuyệt đối tính bằng giây từ Unix Epoch mà tới đó response có thể được cache. X-Accel-Expires có ưu tiên cao hơn các header freshness khác và proxy_cache_valid.

Ví dụ:

~~~http
X-Accel-Expires: 0
Cache-Control: no-store
~~~

Nếu origin phát header này, Nginx không nên lưu response theo policy tương ứng. Đừng dùng X-Accel-Expires để che giấu việc ứng dụng đang tạo nội dung cá nhân hóa hoặc phát sai Cache-Control.

### 3.2. Thay TTL có xóa entry cũ ngay không?

Không. Khi đổi cấu hình từ:

~~~nginx
proxy_cache_valid 200 1h;
~~~

sang:

~~~nginx
proxy_cache_valid 200 30s;
~~~

các cache entry đã được tạo trước đó không tự động được tính lại metadata freshness chỉ vì file cấu hình đã đổi. Entry hiện có có thể vẫn tuân theo thời hạn đã lưu cho tới khi stale, được thay thế, bị purge hoặc bị cleanup.

Nếu phải thay đổi chính sách ngay, hãy cân nhắc đổi cache key/namespace hoặc dùng purge có hỗ trợ. Sau đó xác minh response mới bằng cache status và nội dung origin.

### 3.3. TTL hết hạn không có nghĩa file bị xóa ngay

Khi TTL hết hạn:

- Entry không còn fresh.
- Nginx có thể liên hệ upstream để lấy bản mới.
- Nếu bật revalidation và có ETag/Last-Modified, Nginx có thể gửi conditional request.
- Nếu policy cho phép stale serving, Nginx có thể trả bản stale trong một số tình huống.
- File cache cũ có thể vẫn tồn tại trên đĩa cho tới khi được thay thế hoặc cleanup.

Ví dụ bật revalidation:

~~~nginx
location /news/ {
    proxy_cache news_cache;
    proxy_cache_revalidate on;
    proxy_cache_valid 200 5m;

    proxy_pass http://news_origin;
}
~~~

Revalidation giúp xác nhận response cũ còn dùng được. Nó không phải lệnh purge và không đảm bảo nội dung được cập nhật ngay tại thời điểm origin thay đổi.

## 4. inactive và max_size: cơ chế dọn cache

Hai tham số của proxy_cache_path thường bị nhầm với TTL:

~~~nginx
proxy_cache_path /var/cache/nginx/catalog
    keys_zone=catalog_cache:50m
    max_size=5g
    inactive=30m;
~~~

### 4.1. inactive

**inactive** quy định thời gian một cache entry không được truy cập trước khi bị xóa khỏi cache, bất kể entry còn fresh hay đã stale.

Ví dụ:

~~~nginx
proxy_cache_path /var/cache/nginx/catalog
    keys_zone=catalog_cache:50m
    inactive=30m;
~~~

Nếu một entry không được truy cập trong 30 phút, Nginx có thể xóa nó. Mặc định của inactive là 10 phút nếu không khai báo.

Điều cần nhớ:

- inactive đo thời gian không được sử dụng.
- TTL đo thời gian freshness của response.
- Một entry còn fresh nhưng không được truy cập đủ lâu vẫn có thể bị xóa.
- Một entry đã stale nhưng được truy cập thường xuyên có thể vẫn còn trên đĩa và được revalidate khi cần.

### 4.2. max_size

**max_size** đặt mục tiêu giới hạn dung lượng cache trên filesystem:

~~~nginx
proxy_cache_path /var/cache/nginx/catalog
    keys_zone=catalog_cache:50m
    max_size=5g
    inactive=30m;
~~~

Cache manager theo dõi dung lượng và xóa các entry ít được truy cập gần đây khi vượt giới hạn hoặc thiếu dung lượng đĩa. Việc dọn diễn ra theo từng đợt, vì vậy dung lượng có thể tạm thời vượt max_size giữa các lần manager chạy.

max_size không phải chính sách freshness và không bảo đảm một entry cụ thể sẽ bị xóa đúng lúc. Đây là cơ chế quản lý dung lượng.

### 4.3. keys_zone không phải dung lượng file cache

Trong cấu hình:

~~~nginx
proxy_cache_path /var/cache/nginx/catalog
    keys_zone=catalog_cache:50m
    max_size=5g;
~~~

- **keys_zone=50m** là shared memory dùng lưu metadata của các cache key.
- **max_size=5g** là giới hạn mục tiêu cho dữ liệu cache trên đĩa.

Tăng keys_zone không tự tăng dung lượng file cache. Tăng max_size cũng không tự tăng số metadata key có thể giữ trong shared memory.

## 5. Đổi cache key để vô hiệu hóa một thế hệ cache cũ

Cache key xác định response nào được dùng lại. Khi thay đổi key, request mới không còn tra cứu entry đã được tạo bằng key cũ.

Ví dụ key hiện tại:

~~~nginx
proxy_cache_key "$scheme$host$request_uri";
~~~

Có thể thêm một phiên bản cache:

~~~nginx
proxy_cache_key "catalog-v2|$scheme|$host$request_uri";
~~~

Khi phát hành chính sách mới, đổi thành:

~~~nginx
proxy_cache_key "catalog-v3|$scheme|$host$request_uri";
~~~

Tất cả request mới dùng namespace v3. Entry thuộc v2 trở nên không được tham chiếu bởi key mới.

### 5.1. Dùng biến generation để đổi phiên bản tập trung

Có thể khai báo một biến trong http context:

~~~nginx
http {
    map $host $cache_generation {
        default catalog-v3;
    }

    proxy_cache_path /var/cache/nginx/catalog
        keys_zone=catalog_cache:50m
        max_size=5g
        inactive=1h;

    server {
        location / {
            proxy_cache catalog_cache;
            proxy_cache_key "$cache_generation|$scheme|$host$request_uri";
            proxy_pass http://catalog_origin;
        }
    }
}
~~~

Khi cần vô hiệu hóa toàn bộ cache logic của khu vực catalog, thay giá trị mặc định thành **catalog-v4**, kiểm tra cấu hình và reload. Request mới dùng key mới.

### 5.2. Đổi key có xóa file cũ không?

Không. Đổi key làm entry cũ không còn được tìm bằng key mới, nhưng file trên đĩa có thể vẫn còn. Các file cũ sẽ được dọn theo inactive, max_size/LRU hoặc một cơ chế purge phù hợp.

Ưu điểm của key versioning là **vô hiệu hóa logic nhanh** mà không cần quét/xóa hàng loạt file cache ngay. Nhược điểm là trong thời gian chuyển tiếp, cache cũ vẫn chiếm dung lượng.

### 5.3. Đồng bộ generation giữa các Nginx instance

Nếu hệ thống có nhiều Nginx node:

- Tất cả node phải chuyển sang cùng generation khi mục tiêu là invalidation toàn cụm.
- Nếu một node còn key cũ, client được route tới node đó vẫn có thể nhận response cũ.
- Nếu deploy rolling, xác định rõ khoảng thời gian hai generation cùng tồn tại.
- Kiểm tra CDN phía trước vì CDN có cache key và TTL riêng.

Không chỉ đổi key ở một node rồi kết luận cache toàn hệ thống đã được vô hiệu hóa.

## 6. Versioned URL và content hash cho static assets

Với file tĩnh như JavaScript, CSS, ảnh và font, cách bền vững là tạo URL mới khi nội dung thay đổi.

Ví dụ build cũ:

~~~text
/assets/app.81f2a0.js
/assets/site.19bd34.css
~~~

Build mới:

~~~text
/assets/app.c5a9e1.js
/assets/site.4b70d2.css
~~~

Vì URL mới tạo cache key mới, browser/CDN/Nginx sẽ lấy representation mới mà không cần purge URL cũ.

Response có thể cache dài:

~~~http
Cache-Control: public, max-age=31536000, immutable
~~~

Chỉ dùng immutable khi cùng một URL không bao giờ bị ghi đè bằng nội dung mới.

### 6.1. URL ổn định cần chiến lược khác

Với endpoint luôn dùng URL như:

~~~text
/api/catalog
/images/logo.svg
/config/runtime.json
~~~

nếu nội dung thay đổi tại cùng URL, cần TTL phù hợp, revalidation, key generation hoặc purge. Không đặt cache một năm cho URL có thể bị ghi đè mà không có cách đổi version.

### 6.2. Query version

Có thể version URL bằng query:

~~~text
/assets/app.js?v=42
/assets/app.js?v=43
~~~

Cách này chỉ hiệu quả khi cache key giữ lại query string. Nếu cache key dùng $uri mà bỏ query, hai request có thể dùng chung entry. Hãy kiểm tra proxy_cache_key và cache key của CDN.

## 7. Tắt cache không đồng nghĩa xóa cache

Ba directive có mục đích khác nhau:

| Directive | Điều khiển | Điều không làm |
| --- | --- | --- |
| proxy_cache off | Tắt cache tại context hiện tại, kể cả cache được kế thừa từ cấp cha | Không xóa file cache đã tồn tại trên đĩa. |
| proxy_cache_bypass | Không đọc response từ cache khi điều kiện đúng | Không tự ngăn response upstream được ghi vào cache. |
| proxy_no_cache | Không lưu response upstream khi điều kiện đúng | Không tự ngăn request đọc một entry đã tồn tại. |

Ví dụ:

~~~nginx
location /dynamic/ {
    proxy_cache off;
    proxy_pass http://application;
}
~~~

Location này không sử dụng proxy cache. Các file cache cũ thuộc zone vẫn có thể tồn tại và được dọn theo cơ chế quản lý cache.

Nếu chỉ muốn một request kiểm tra origin mà không dùng entry có sẵn, có thể dùng proxy_cache_bypass. Nếu không muốn response của request đó được lưu, cần proxy_no_cache. Hai directive thường được dùng cùng nhau.

~~~nginx
map $arg_refresh $refresh_cache {
    default 0;
    1       1;
}

location /catalog/ {
    proxy_cache catalog_cache;

    proxy_cache_bypass $refresh_cache;
    proxy_no_cache $refresh_cache;

    proxy_pass http://catalog_origin;
}
~~~

Request có query **?refresh=1** sẽ bỏ qua cache khi đọc và không lưu response mới. Đây là ví dụ minh họa; không nên để một query parameter công khai trở thành cơ chế refresh không giới hạn trong production.

## 8. Purge: vô hiệu hóa entry theo cache key

Purge là thao tác chủ động yêu cầu Nginx loại một cache entry tương ứng với cache key.

Với Nginx, directive liên quan là:

~~~nginx
proxy_cache_purge $condition;
~~~

Khi điều kiện purge có ít nhất một giá trị khác rỗng và khác 0, Nginx xử lý request như một lệnh purge. Nếu thao tác thành công, response thường là **204 No Content**.

### 8.1. Giới hạn quan trọng: tính năng purge tích hợp thuộc commercial subscription

Directive **proxy_cache_purge** và các tham số cache purger cho wildcard được tài liệu Nginx liệt kê là tính năng thuộc **commercial subscription**.

Vì vậy:

- Không mặc định giả định binary Nginx open source có directive proxy_cache_purge.
- Trên bản không hỗ trợ, nginx -t có thể báo unknown directive.
- NGINX Plus/commercial build có thể cung cấp tính năng này theo gói và phiên bản.
- Với Nginx open source, có thể dùng versioned key/URL, TTL và cleanup; nếu cần lệnh PURGE theo key, phải đánh giá module bên thứ ba hoặc một cache layer có API invalidation.

Đây là giới hạn sản phẩm cần xác minh trước khi viết cấu hình. Không copy ví dụ PURGE vào một binary chưa hỗ trợ rồi triển khai.

### 8.2. Cấu hình purge trong bản có hỗ trợ

Ví dụ sau minh họa mô hình Nginx có directive purge:

~~~nginx
http {
    proxy_cache_path /var/cache/nginx/site
        keys_zone=site_cache:50m
        max_size=5g
        inactive=1h;

    map $request_method $purge_method {
        PURGE   1;
        default 0;
    }

    upstream application {
        server 10.20.1.11:8080;
    }

    server {
        listen 443 ssl;
        server_name cache.example.test;

        location / {
            proxy_pass http://application;

            proxy_cache site_cache;
            proxy_cache_key "$scheme$host$request_uri";

            proxy_cache_valid 200 5m;
            proxy_cache_purge $purge_method;
        }
    }
}
~~~

Trong ví dụ:

- GET request tạo hoặc đọc cache entry.
- PURGE request có cùng scheme, host và request URI sẽ nhắm tới cùng cache key.
- Nếu điều kiện purge đúng, Nginx loại entry tương ứng.
- Request GET tiếp theo cần lấy nội dung từ origin và tạo entry mới.

Không dùng cấu hình này trên Nginx open source nếu binary không có tính năng commercial tương ứng.

### 8.3. Gửi lệnh purge

~~~bash
curl -i -X PURGE https://cache.example.test/catalog/item-42
~~~

Nếu purge thành công, kết quả thường là:

~~~http
HTTP/1.1 204 No Content
~~~

Sau đó kiểm tra lại:

~~~bash
curl -i https://cache.example.test/catalog/item-42
curl -i https://cache.example.test/catalog/item-42
~~~

Request đầu sau purge thường là MISS và lấy nội dung mới từ origin; request tiếp theo có thể là HIT.

Kết quả cụ thể phụ thuộc việc entry có tồn tại, cache key, cấu hình và trạng thái upstream. Không coi status 204 là bằng chứng mọi cache layer trên Internet đã được purge.

## 9. Bảo vệ purge endpoint

Purge có thể làm cache miss hàng loạt, tăng tải origin hoặc làm mất nội dung đang được dùng. Nếu endpoint PURGE bị công khai, người ngoài có thể liên tục ép origin xử lý lại request.

Không cho mọi client gửi PURGE. Nên giới hạn theo IP quản trị hoặc mạng vận hành, VPN/management network, authentication hoặc mTLS ở lớp quản trị, rate limit riêng cho purge và audit log có người gửi, URI, thời điểm và kết quả.

Ví dụ giới hạn theo IP bằng geo và map:

~~~nginx
http {
    geo $purge_allowed {
        default         0;
        127.0.0.1/32    1;
        10.20.0.0/16    1;
    }

    map "$request_method:$purge_allowed" $purge_enabled {
        default 0;
        "PURGE:1" 1;
    }

    map "$request_method:$purge_allowed" $purge_denied {
        default 0;
        "PURGE:0" 1;
    }

    server {
        location / {
            if ($purge_denied) {
                return 403;
            }

            proxy_cache site_cache;
            proxy_cache_purge $purge_enabled;

            proxy_pass http://application;
        }
    }
}
~~~

Ở đây, if chỉ dùng để trả về 403 cho PURGE không được phép. Hãy kiểm tra cấu hình trong đúng phiên bản Nginx và kết hợp TLS/authentication phù hợp.

Nếu Nginx đứng sau load balancer, $remote_addr có thể là địa chỉ proxy. Chỉ cấu hình Real IP với set_real_ip_from cho các proxy tin cậy; không tin X-Forwarded-For từ client tùy ý.

### 9.1. Rate limit lệnh purge

Có thể dùng limit_req zone riêng để giới hạn tốc độ gọi endpoint quản trị. Tách traffic purge khỏi request đọc nội dung để tránh một chiến dịch purge lớn gây ảnh hưởng toàn bộ dịch vụ.

Không đặt purge endpoint ở public management path nếu không cần thiết. Nếu dùng header bí mật làm điều kiện, header đó vẫn phải được bảo vệ bằng TLS và kiểm soát quyền; không xem một header tĩnh là cơ chế xác thực duy nhất.

### 9.2. Không cho purge mọi key tùy ý

Nếu client có thể gửi wildcard hoặc URI tùy ý, họ có thể xóa một lượng lớn cache. Chỉ cho phép các pattern đã được ứng dụng/quy trình phát hành kiểm soát.

Có thể giới hạn purge vào prefix cụ thể như **/catalog/** hoặc **/assets/**, đồng thời ghi log key logic đã được chuẩn hóa. Không đưa dữ liệu người dùng chưa xác thực vào wildcard key.

## 10. Purge theo wildcard và giới hạn dọn file

Trong tính năng purge có hỗ trợ, nếu cache key của purge request kết thúc bằng dấu **asterisk (*)**, Nginx có thể loại các cache entry khớp wildcard khỏi cache.

Ví dụ:

~~~bash
curl -i -X PURGE 'https://cache.example.test/assets/*'
~~~

Lệnh này minh họa purge các key bắt đầu bằng prefix tương ứng, tùy cache key được cấu hình.

### 10.1. Wildcard purge không đồng nghĩa file bị xóa ngay khỏi đĩa

Tài liệu Nginx lưu ý rằng các entry khớp wildcard có thể vẫn còn file trên filesystem cho tới khi bị xóa do inactive, được cache purger xử lý, một client truy cập khiến file được xử lý lại hoặc cơ chế quản lý dung lượng xóa entry khi cần.

Vì vậy, có sự khác nhau giữa **không còn được dùng làm cache hit** và **file vật lý đã bị xóa**.

### 10.2. purger=on

Với gói commercial hỗ trợ, có thể bật cache purger trong proxy_cache_path:

~~~nginx
proxy_cache_path /var/cache/nginx/site
    keys_zone=site_cache:50m
    max_size=5g
    inactive=1h
    purger=on;
~~~

Purger chạy nền, quét các cache entry và xóa file trên đĩa khớp wildcard key. Có thêm các tham số điều chỉnh số file quét, thời lượng mỗi lượt và khoảng nghỉ:

- **purger_files**
- **purger_threshold**
- **purger_sleep**

Các tham số này cũng thuộc tính năng commercial. Chúng điều chỉnh tốc độ quét/dọn, không biến purge thành thao tác tức thời cho toàn bộ filesystem.

Không thêm purger=on vào binary không hỗ trợ. Hãy xác minh gói và tài liệu đúng phiên bản trước khi cấu hình.

## 11. Giới hạn purge trong Nginx open source và module bên thứ ba

Nếu môi trường chạy Nginx open source không có proxy_cache_purge tích hợp, có một số hướng xử lý:

### 11.1. Dùng versioned cache key

Đổi namespace hoặc generation để request mới không tìm thấy cache entry cũ. Đây thường là cách đơn giản, dễ triển khai cho invalidation theo đợt.

Ưu điểm:

- Không cần endpoint PURGE.
- Không cần quét toàn bộ cache ngay.
- Có thể triển khai bằng cấu hình proxy_cache_key hiện có.
- Có thể đồng bộ generation giữa các node.

Giới hạn:

- File cũ vẫn chiếm dung lượng tới khi cleanup.
- Cần đồng bộ mọi Nginx node và cache layer khác.
- Không thuận tiện nếu cần purge một URL đơn lẻ liên tục.

### 11.2. Dùng URL content-hash

Đối với static assets, build URL mới theo nội dung file. Browser, CDN và Nginx đều nhìn thấy URL mới nên không cần xóa entry cũ để phát hành bản mới.

Đây là cách phù hợp nhất cho JavaScript, CSS, font và ảnh được build theo release.

### 11.3. Dùng TTL ngắn và revalidation

Nếu nội dung thay đổi thường xuyên và không có purge API, chọn TTL ngắn phù hợp với SLA freshness. Dùng ETag/Last-Modified và proxy_cache_revalidate on để giảm băng thông khi nội dung không đổi.

TTL ngắn làm tăng số request tới origin. Cần cân bằng freshness, tải backend và chi phí.

### 11.4. Dùng module bên thứ ba

Một số module như **ngx_cache_purge** bổ sung khả năng xử lý HTTP PURGE cho Nginx open source. Module không phải thành phần tích hợp mặc định của Nginx.

Trước khi sử dụng:

- Xác nhận module được duy trì và phù hợp phiên bản Nginx.
- Kiểm tra build ABI, dynamic module compatibility và nền tảng.
- Review source, release, issue và quy trình cập nhật bảo mật.
- Giới hạn quyền PURGE theo IP/authentication.
- Kiểm thử exact-key và wildcard behavior.
- Xác định hành vi response/status theo phiên bản module.
- Có phương án rollback nếu module không tương thích sau nâng cấp Nginx.

Không giả định mọi module bên thứ ba có cùng cú pháp hoặc cùng semantics với directive commercial của Nginx.

## 12. Invalidation nhiều tầng: browser, CDN và Nginx

Một hệ thống thực tế thường có nhiều lớp cache:

~~~text
Browser cache
     |
     v
CDN / edge cache
     |
     v
Nginx proxy_cache
     |
     v
Application origin
~~~

Purge tại Nginx chỉ ảnh hưởng cache của Nginx zone được nhắm tới. Nó không tự xóa browser cache, CDN cache, cache ở reverse proxy khác, cache trong application hoặc Redis, hay cache tại node Nginx khác không chia sẻ storage/zone.

Khi một nội dung thay đổi, hãy lập danh sách mọi cache layer có thể phục vụ URL đó.

### 12.1. Browser cache

Browser có thể tiếp tục dùng response còn fresh theo Cache-Control, kể cả khi Nginx đã purge. Với static asset, versioned URL/content hash giải quyết tốt vấn đề này.

Với URL ổn định cần cập nhật ngay, dùng TTL ngắn hoặc policy revalidation phù hợp để browser hỏi lại origin/cache trung gian.

### 12.2. CDN cache

CDN thường có API purge riêng theo URL, tag hoặc surrogate key. Gọi purge Nginx không tự động gọi API CDN.

Nếu origin thay đổi nhưng CDN còn entry fresh, client vẫn có thể nhận nội dung cũ trước khi request tới Nginx.

### 12.3. Nhiều Nginx node

Nếu mỗi node có cache path riêng, purge một node không xóa entry ở node khác. Cần gọi purge tới mọi node, dùng hệ thống điều phối invalidation, dùng key generation chung cho cả cụm hoặc đặt cache chung ở tầng có cơ chế đồng bộ được hỗ trợ.

Không giả định shared memory zone của các process hoặc các máy chủ độc lập tự đồng bộ với nhau.

## 13. Race condition khi cập nhật origin và purge

Một tình huống cần chú ý:

1. Request A gặp cache MISS và bắt đầu lấy response cũ từ origin.
2. Origin được cập nhật.
3. Một lệnh purge được gửi.
4. Request A hoàn tất sau purge và ghi response cũ vào cache.
5. Request B có thể gặp entry vừa được ghi lại.

Đây là race condition giữa request đang populate cache và lệnh invalidation.

### 13.1. Thứ tự cập nhật

Với purge theo key, một quy trình tốt hơn:

1. Deploy nội dung mới lên origin.
2. Xác nhận origin thực sự trả nội dung mới.
3. Purge entry cũ ở mọi Nginx node và CDN cần thiết.
4. Gửi một request kiểm thử để tạo cache entry mới.
5. Kiểm tra nội dung và cache status.
6. Theo dõi các request đang chạy trong khoảng chuyển đổi.

Thứ tự này giảm khả năng cache lại nội dung cũ, nhưng không tự giải quyết mọi request cũ đã bắt đầu trước khi deploy.

### 13.2. Generation key tránh dùng lại entry cũ

Nếu cần invalidation theo release, đổi generation key thường dễ kiểm soát hơn purge từng URL:

~~~nginx
proxy_cache_key "release-2026-12-v4|$scheme|$host$request_uri";
~~~

Sau khi đổi generation, request mới không dùng key cũ. Một request đang chạy có thể vẫn ghi entry vào generation cũ, nhưng request mới không tra cứu namespace đó.

Vì vậy, generation key đặc biệt hữu ích khi cần vô hiệu hóa một nhóm lớn response trong lúc hệ thống vẫn đang có traffic.

## 14. Không xóa trực tiếp cache files khi Nginx đang chạy

Nginx quản lý cache bằng cả file trên filesystem và metadata trong shared memory. Tự ý xóa file cache đang được worker/cache manager sử dụng có thể gây trạng thái không nhất quán, lỗi đọc file hoặc race với request đang ghi.

Không dùng lệnh kiểu:

~~~bash
rm -rf /var/cache/nginx/*
~~~

trên cache path đang hoạt động như một thao tác purge thường ngày.

Nếu cần xóa toàn bộ cache vật lý trong một lần bảo trì:

- Xác định đúng cache path, không nhầm với thư mục khác.
- Dừng hoặc cô lập toàn bộ Nginx process dùng cache đó theo quy trình vận hành.
- Xác nhận không còn process ghi/đọc cache.
- Thực hiện cleanup theo kế hoạch có rollback.
- Khởi động lại và chấp nhận cache cold start.
- Theo dõi tải origin khi cache được tạo lại.

Trong nhiều tình huống, đổi cache key generation hoặc dùng tính năng purge được hỗ trợ an toàn hơn việc thao tác trực tiếp trên filesystem.

## 15. Ví dụ: invalidation theo generation cho API catalog

Cấu hình sau dùng generation key để vô hiệu hóa toàn bộ cache catalog khi phát hành phiên bản mới.

~~~nginx
http {
    map $host $catalog_generation {
        default catalog-v12;
    }

    proxy_cache_path /var/cache/nginx/catalog
        keys_zone=catalog_cache:100m
        max_size=10g
        inactive=2h;

    upstream catalog_origin {
        server 10.20.1.11:8080;
        server 10.20.1.12:8080;
    }

    server {
        listen 8080;
        server_name catalog.example.test;

        location / {
            proxy_pass http://catalog_origin;

            proxy_cache catalog_cache;
            proxy_cache_key "$catalog_generation|$scheme|$host$request_uri";

            proxy_cache_valid 200 2m;
            proxy_cache_revalidate on;

            add_header X-Cache-Status $upstream_cache_status always;
        }
    }
}
~~~

Khi catalog thay đổi:

1. Xác nhận origin đã phát nội dung mới.
2. Đổi **catalog-v12** thành **catalog-v13**.
3. Chạy nginx -t.
4. Reload Nginx theo quy trình.
5. Gửi request catalog và xác nhận cache status là MISS.
6. Gửi lại request và xác nhận có thể trở thành HIT.
7. Theo dõi dung lượng cache khi generation cũ được dọn theo inactive/max_size.

Cách này vô hiệu hóa logic toàn bộ key thuộc catalog cũ mà không cần purge từng URL.

## 16. Ví dụ: purge theo URL trên Nginx có commercial support

Ví dụ này chỉ dành cho Nginx binary/gói có hỗ trợ **proxy_cache_purge**.

~~~nginx
http {
    geo $purge_allowed {
        default         0;
        127.0.0.1/32    1;
        10.20.0.0/16    1;
    }

    map "$request_method:$purge_allowed" $purge_enabled {
        default 0;
        "PURGE:1" 1;
    }

    map "$request_method:$purge_allowed" $purge_denied {
        default 0;
        "PURGE:0" 1;
    }

    proxy_cache_path /var/cache/nginx/content
        keys_zone=content_cache:50m
        max_size=5g
        inactive=1h;

    upstream content_origin {
        server 10.20.2.11:8080;
    }

    server {
        listen 443 ssl;
        server_name cache.example.test;

        location / {
            if ($purge_denied) {
                return 403;
            }

            proxy_pass http://content_origin;

            proxy_cache content_cache;
            proxy_cache_key "$scheme$host$request_uri";
            proxy_cache_valid 200 5m;

            proxy_cache_purge $purge_enabled;

            add_header X-Cache-Status $upstream_cache_status always;
        }
    }
}
~~~

Kiểm tra cấu hình bằng:

~~~bash
sudo nginx -t
sudo nginx -T
~~~

Gửi purge:

~~~bash
curl -i -X PURGE https://cache.example.test/products/item-42
~~~

Kiểm thử lại:

~~~bash
curl -i https://cache.example.test/products/item-42
curl -i https://cache.example.test/products/item-42
~~~

Request PURGE phải được gửi từ địa chỉ nằm trong allowlist và tới đúng Nginx instance. Nếu có load balancer phía trước, cấu hình Real IP/trusted proxy đúng trước khi dựa vào $remote_addr.

## 17. Lab A: so sánh TTL, inactive và đổi cache key

Lab dùng một origin đơn giản và Nginx proxy cache. Mục tiêu là quan sát rằng freshness, cleanup và key generation là ba khái niệm khác nhau.

### 17.1. Sơ đồ

~~~text
curl
 |
 v
Nginx :8080
 |
 | cache zone
 |
 +---- MISS ----> Origin :9000
 |
 +---- HIT  <---- cached response
~~~

Điều kiện:

- Origin thử nghiệm ở 127.0.0.1:9000.
- Nginx HTTP proxy module.
- Cache path riêng cho lab.
- Một endpoint trả body có version để nhận biết nội dung.

Origin có thể trả:

~~~http
HTTP/1.1 200 OK
Cache-Control: public, max-age=10
Content-Type: text/plain
~~~

Body ban đầu:

~~~text
catalog-version=A
~~~

### 17.2. Cấu hình Nginx

~~~nginx
http {
    proxy_cache_path /tmp/nginx-invalidation-lab
        keys_zone=lab_cache:10m
        max_size=100m
        inactive=20s
        use_temp_path=off;

    upstream lab_origin {
        server 127.0.0.1:9000;
    }

    server {
        listen 127.0.0.1:8080;
        server_name localhost;

        location / {
            proxy_pass http://lab_origin;

            proxy_cache lab_cache;
            proxy_cache_key "$scheme$host$request_uri";

            proxy_cache_valid 200 1m;

            add_header X-Cache-Status $upstream_cache_status always;
        }
    }
}
~~~

### 17.3. Tạo cache entry

~~~bash
curl -i http://127.0.0.1:8080/catalog
curl -i http://127.0.0.1:8080/catalog
~~~

Quan sát:

- Request đầu thường MISS.
- Request tiếp theo có thể HIT.
- Origin trả Cache-Control max-age=10, nên freshness khoảng 10 giây theo response header.

### 17.4. Đổi nội dung origin

Đổi body origin thành:

~~~text
catalog-version=B
~~~

Gọi Nginx ngay khi cache còn fresh:

~~~bash
curl -i http://127.0.0.1:8080/catalog
~~~

Nginx vẫn có thể trả bản A vì entry chưa hết freshness.

Chờ quá 10 giây rồi gọi lại. Nginx cần lấy/revalidate nội dung theo cấu hình; kết quả mới có thể là B.

### 17.5. Quan sát inactive

Không gọi endpoint trong thời gian dài hơn inactive=20s. Sau khoảng thời gian đó, cache manager có thể dọn entry không được truy cập. Request tiếp theo sẽ cần lấy response từ origin.

Để quan sát rõ, bật log cache status và theo dõi dung lượng thư mục lab. Thời điểm dọn thực tế phụ thuộc chu kỳ cache manager, không nhất thiết đúng chính xác giây thứ 20.

### 17.6. Đổi generation key

Thay:

~~~nginx
proxy_cache_key "$scheme$host$request_uri";
~~~

bằng:

~~~nginx
proxy_cache_key "lab-v2|$scheme$host$request_uri";
~~~

Kiểm tra và reload:

~~~bash
sudo nginx -t
sudo nginx -s reload
~~~

Request tiếp theo dùng key mới và thường là MISS, dù file entry theo key cũ có thể vẫn còn trên đĩa. Ghi lại khác biệt giữa đổi key và cleanup file vật lý.

## 18. Lab B: kiểm thử PURGE có kiểm soát

Lab này chỉ thực hiện nếu Nginx đang dùng có hỗ trợ directive **proxy_cache_purge** theo commercial subscription hoặc module đã được cài đặt và xác minh.

### 18.1. Chuẩn bị

- Dùng cache path riêng.
- Chỉ bind listener lab vào loopback.
- Cho phép PURGE từ loopback.
- Không kết nối lab tới backend production.
- Xác nhận nginx -t nhận diện directive purge.

### 18.2. Tạo entry

~~~bash
curl -i http://127.0.0.1:8080/purge-demo
curl -i http://127.0.0.1:8080/purge-demo
~~~

Xác nhận request thứ hai có thể là HIT và body là phiên bản A.

### 18.3. Cập nhật origin

Đổi body origin thành phiên bản B. Nếu entry vẫn fresh, GET có thể tiếp tục nhận A.

### 18.4. Gửi purge

~~~bash
curl -i -X PURGE http://127.0.0.1:8080/purge-demo
~~~

Kết quả mong đợi khi purge thành công là **204 No Content**.

### 18.5. Xác minh

~~~bash
curl -i http://127.0.0.1:8080/purge-demo
curl -i http://127.0.0.1:8080/purge-demo
~~~

- GET đầu sau purge cần lấy B từ origin.
- GET tiếp theo có thể là HIT với B.
- Log và header X-Cache-Status phải phù hợp.
- Thử PURGE từ địa chỉ không được phép và xác nhận nhận 403.

Nếu binary báo unknown directive, dừng lab và xác định tính năng/gói hỗ trợ. Không tự cài module vào hệ thống production để làm bài tập.

## 19. Troubleshooting: invalidation không có tác dụng

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Đã đổi nội dung origin nhưng Nginx vẫn trả bản cũ | Entry còn fresh | Kiểm tra Cache-Control, Expires, X-Accel-Expires và proxy_cache_valid. |
| Đã giảm TTL nhưng entry cũ chưa đổi | Metadata freshness của entry cũ không được viết lại bởi cấu hình mới | Đổi generation key hoặc purge entry. |
| Entry stale vẫn được phục vụ | proxy_cache_use_stale hoặc background update cho phép dùng stale | Kiểm tra stale policy và log cache status. |
| inactive hết thời gian nhưng file vẫn còn | Cache manager dọn theo chu kỳ; entry có thể vừa được truy cập | Kiểm tra thời điểm access, log và cache manager. |
| Cache vượt max_size | Cache manager chưa hoàn tất vòng dọn hoặc dung lượng tạm thời vượt ngưỡng | Kiểm tra disk usage, manager và tốc độ ghi cache. |
| Đổi cache key nhưng vẫn thấy bản cũ | Một node chưa đổi generation hoặc CDN/browser còn cache | Kiểm tra mọi Nginx node, CDN và browser policy. |
| PURGE trả 405/404/403 | Method không được hỗ trợ, không khớp location, IP không được phép hoặc module không có | Kiểm tra gói Nginx, location, map/geo và access log. |
| nginx -t báo unknown directive proxy_cache_purge | Binary không có commercial purge feature hoặc module tương ứng | Xác minh build/package và lựa chọn phương án khác. |
| PURGE trả 204 nhưng client vẫn thấy bản cũ | Purge chỉ tác động một cache layer/node hoặc key khác | Kiểm tra cache key, node, CDN và browser. |
| Wildcard purge không giải phóng dung lượng đĩa ngay | Cache purger chưa bật hoặc cleanup chưa chạy | Kiểm tra hỗ trợ purger, inactive và max_size. |
| PURGE một URL không tìm thấy entry | Cache key của purge không giống key lúc GET | So sánh scheme, host, URI, query và biến trong proxy_cache_key. |
| Purge xong nội dung cũ xuất hiện lại | Request MISS cũ đang chạy đã ghi response sau purge | Dùng generation key hoặc phối hợp cập nhật origin và request đang chạy. |
| GET vẫn HIT sau khi bật proxy_cache off | Request đi vào location khác hoặc một cache layer phía trước trả response | Kiểm tra location matching, CDN và browser cache. |
| proxy_cache_bypass nhưng response vẫn được lưu | Bypass chỉ ngăn đọc cache | Thêm proxy_no_cache nếu cần ngăn ghi. |
| proxy_no_cache nhưng vẫn nhận bản cache cũ | No_cache chỉ ngăn ghi response mới | Thêm proxy_cache_bypass hoặc tắt cache. |
| Xóa file cache thủ công nhưng Nginx lỗi | Filesystem bị sửa trong khi worker/cache manager đang hoạt động | Dừng thao tác thủ công; kiểm tra log và khôi phục cache theo quy trình. |
| Chỉ một số user thấy nội dung cũ | Cache key khác nhau theo Host/cookie/query hoặc request đi qua node khác | Ghi cache key logic, request ID và node phục vụ. |

### Quy trình chẩn đoán

1. Xác định client đang nhận response từ browser, CDN, Nginx node nào hay origin.
2. Kiểm tra cache status và response body/version.
3. Xác định cache key đầy đủ của request GET.
4. Kiểm tra TTL/freshness đã lưu và các header từ origin.
5. Kiểm tra inactive và max_size như cơ chế cleanup, không dùng chúng để kết luận TTL.
6. Nếu dùng purge, xác minh binary hỗ trợ và request PURGE tới đúng location.
7. So sánh key purge với key GET, bao gồm scheme, host, URI, query và generation.
8. Kiểm tra allowlist, Real IP, authentication và rate limit.
9. Kiểm tra mọi node Nginx và CDN/browser cache.
10. Kiểm tra request MISS đang chạy đồng thời với lệnh purge.
11. Nếu đã đổi key, xác nhận tất cả node dùng generation mới.
12. Không xóa file cache trực tiếp khi Nginx đang sử dụng cache path.

## 20. Checklist chọn phương pháp invalidation

| Nhu cầu | Phương pháp phù hợp | Điều cần xác nhận |
| --- | --- | --- |
| Asset thay đổi theo mỗi release | URL content hash | HTML tham chiếu URL mới; browser/CDN nhận URL mới. |
| Vô hiệu hóa toàn bộ cache của một route | Đổi generation trong proxy_cache_key | Tất cả Nginx node và CDN có chiến lược tương ứng. |
| Một response có TTL ngắn | Cache-Control/X-Accel-Expires/proxy_cache_valid | Freshness phù hợp SLA và tải origin. |
| Nội dung ít thay đổi nhưng cần kiểm tra khi stale | ETag/Last-Modified + proxy_cache_revalidate | Origin hỗ trợ conditional request. |
| Xóa ngay một cache key trên Nginx có commercial feature | proxy_cache_purge | Bản thương mại, đúng key và endpoint được bảo vệ. |
| Xóa nhiều key theo prefix | Wildcard purge có hỗ trợ | Key kết thúc bằng *; hiểu việc file trên đĩa có thể được dọn sau. |
| Nginx OSS cần purge từng URL | Versioned key hoặc module bên thứ ba | Tương thích ABI, bảo trì và an toàn của module. |
| Dừng dùng cache ở một location | proxy_cache off | Entry cũ vẫn cần cleanup riêng. |
| Dọn cache theo dung lượng | max_size/cache manager | Dung lượng có thể vượt tạm thời và entry bị chọn theo LRU. |
| Dọn entry lâu không được dùng | inactive | Không nhầm với TTL freshness. |

Trước khi triển khai:

- Xác định nội dung công khai, riêng tư và nhạy cảm.
- Xác định SLA freshness và mức tải origin có thể chịu.
- Chọn URL versioning, key generation, TTL hay purge.
- Xác nhận tính năng purge có trong đúng binary.
- Kiểm tra cache key của GET và PURGE giống nhau.
- Bảo vệ endpoint purge bằng allowlist, authentication và rate limit.
- Xác định mọi cache layer và mọi Nginx node cần invalidation.
- Chuẩn bị kiểm thử sau invalidation và rollback.
- Theo dõi cache size, HIT/MISS, stale response và upstream load.

## 21. Bài tập và câu hỏi tự kiểm tra

### Bài 1. Phân biệt TTL và inactive

Một entry có Cache-Control max-age=3600 và inactive=10m. Giải thích hai trường hợp:

- Entry được truy cập sau 20 phút.
- Entry không được truy cập trong 15 phút.

Nêu trạng thái freshness và khả năng cleanup trong từng trường hợp.

### Bài 2. Đổi generation key

Một API catalog có hàng trăm nghìn URL. Bạn cần vô hiệu hóa toàn bộ cache sau khi cập nhật schema. Viết proxy_cache_key có generation và mô tả các bước triển khai trên nhiều Nginx node.

### Bài 3. Purge một URL

Một Nginx có commercial support và cache key là "$scheme$host$request_uri". Viết cấu hình map nhận HTTP PURGE và lệnh curl purge một sản phẩm. Nêu response status dự kiến.

### Bài 4. Giới hạn purge

Một endpoint purge chỉ dành cho mạng 10.20.0.0/16. Viết geo/map để chỉ cho phép PURGE từ mạng này, từ chối PURGE ngoài mạng và giải thích vì sao phải xác minh Real IP khi có load balancer.

### Bài 5. Wildcard purge

Bạn muốn purge mọi URL dưới /images/. Giải thích cách wildcard key hoạt động và vì sao file trên filesystem có thể chưa bị xóa ngay. Nêu vai trò của purger=on.

### Bài 6. Nginx open source

Một binary open source báo unknown directive proxy_cache_purge. Đưa ra ba phương án invalidation có thể triển khai và giải thích trade-off của từng phương án.

### Bài 7. Bypass và không lưu

Một request có query refresh=1 phải lấy nội dung từ origin và không ghi response vào cache. Viết map, proxy_cache_bypass và proxy_no_cache. Vì sao chỉ dùng bypass là chưa đủ?

### Bài 8. Invalidation nhiều tầng

Một CDN nằm trước Nginx, browser nằm trước CDN. Bạn purge cache Nginx nhưng người dùng vẫn nhận response cũ. Liệt kê các lớp cần kiểm tra và cách làm cho URL static asset đổi version.

### Bài 9. Race condition

Một request MISS đang lấy response từ origin khi lệnh PURGE được gửi. Giải thích vì sao response cũ có thể được ghi lại sau purge và cách generation key giảm rủi ro.

### Bài 10. Dung lượng cache

Một cache path có max_size=5g nhưng dung lượng thực tế tạm thời lên 5.4g. Giải thích vai trò cache manager, LRU và vì sao max_size không phải hard real-time limit.

### Câu hỏi tự kiểm tra

1. Cache entry stale khác cache file đã bị xóa như thế nào?
2. TTL freshness được quyết định bởi những nguồn nào?
3. X-Accel-Expires có vai trò gì?
4. proxy_cache_valid là fallback trong trường hợp nào?
5. inactive có phải TTL không?
6. inactive mặc định là bao lâu?
7. max_size điều khiển điều gì?
8. keys_zone và max_size khác nhau ra sao?
9. Đổi proxy_cache_key có xóa file cũ khỏi đĩa không?
10. Generation key giúp vô hiệu hóa cache như thế nào?
11. Content-hash URL có lợi thế gì so với purge?
12. proxy_cache off khác proxy_cache_bypass thế nào?
13. proxy_no_cache ngăn đọc hay ghi cache?
14. Nginx open source có mặc định hỗ trợ proxy_cache_purge không?
15. Directive proxy_cache_purge thuộc gói tính năng nào theo tài liệu Nginx?
16. Purge thành công thường trả HTTP status nào?
17. Wildcard purge được nhận biết bằng ký tự nào ở cuối cache key?
18. Vì sao wildcard purge có thể chưa giải phóng dung lượng đĩa ngay?
19. purger=on có sẵn trong mọi binary không?
20. Module bên thứ ba cần kiểm tra những gì trước khi triển khai?
21. Vì sao endpoint PURGE cần allowlist và rate limit?
22. Vì sao purge một Nginx node không đồng nghĩa purge toàn cụm?
23. Browser cache có bị lệnh PURGE ở Nginx xóa không?
24. ETag/Last-Modified giúp revalidation thế nào?
25. Race condition có thể làm cache cũ xuất hiện lại ra sao?
26. Vì sao không nên xóa cache files trực tiếp khi Nginx đang chạy?
27. Khi nào nên dùng TTL ngắn thay vì purge?
28. Khi nào nên đổi generation key thay vì purge từng URL?

## 22. Kiến thức cần ghi nhớ

- **TTL/freshness** quyết định cache entry còn được xem là mới; hết TTL không có nghĩa file bị xóa ngay.
- **inactive** xóa entry không được truy cập trong một khoảng thời gian, bất kể freshness; mặc định là 10 phút.
- **max_size** kích hoạt cache manager dọn entry ít được dùng khi vượt dung lượng hoặc thiếu chỗ; việc dọn diễn ra theo chu kỳ.
- **keys_zone** lưu metadata trong shared memory, không phải dung lượng file cache.
- Đổi **proxy_cache_key** hoặc generation làm request mới không tìm thấy entry theo key cũ; file cũ vẫn có thể tồn tại cho tới cleanup.
- URL có content hash là cách hiệu quả để phát hành static asset mới mà không cần purge URL cũ.
- **proxy_cache off** tắt cache tại context; **proxy_cache_bypass** ngăn đọc; **proxy_no_cache** ngăn ghi.
- **proxy_cache_purge** là tính năng thuộc commercial subscription theo tài liệu Nginx; không mặc định có trong mọi bản open source.
- Purge theo wildcard dùng key kết thúc bằng dấu **\***; file trên đĩa có thể được dọn sau bằng inactive, cache purger hoặc cache manager.
- **purger=on** và các tham số purger thuộc commercial subscription; kiểm tra đúng gói/version trước khi dùng.
- Module bên thứ ba có thể bổ sung PURGE cho OSS nhưng cần kiểm tra ABI, bảo trì, bảo mật và semantics.
- Purge chỉ tác động cache layer/node/key được nhắm tới; browser, CDN và Nginx node khác cần invalidation riêng.
- Bảo vệ PURGE bằng allowlist, authentication, rate limit và audit log.
- Với request đang populate cache, purge có thể gặp race; generation key giúp request mới bỏ qua namespace cũ.
- Không xóa trực tiếp cache files khi Nginx đang sử dụng cache path; dùng cơ chế invalidation hoặc quy trình maintenance có kiểm soát.

### Tài liệu chính thức để đối chiếu

- Nginx — Proxy module (proxy_cache_key, proxy_cache_path, proxy_cache_purge, purger, proxy_cache_valid): https://nginx.org/en/docs/http/ngx_http_proxy_module.html
- Nginx — Content Caching administration guide: https://docs.nginx.com/nginx/admin-guide/content-cache/content-caching/
- Nginx — Cache purging documentation: https://github.com/nginx/documentation/blob/main/content/nginx/admin-guide/content-cache/content-caching.md
- Nginx — Cache purge directive reference: https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_cache_purge
- Nginx modules — ngx_cache_purge (third-party project): https://github.com/nginx-modules/ngx_cache_purge

Các cache path, hostname, IP, generation và TTL trong ví dụ chỉ để minh họa. Trước production, xác nhận đúng phiên bản/gói Nginx, cache key thực tế, số node và mọi cache layer; thử invalidation trong môi trường staging và xác minh nội dung trả về sau mỗi thao tác.
