# Phục vụ nội dung cũ và cập nhật nền khi có điều kiện phù hợp

## 1. Vì sao đôi khi nên phục vụ cache cũ?

Trong module **NETWORK_PROXY_NGINX**, Nginx có thể cache response từ backend để giảm độ trễ và giảm tải cho ứng dụng. Khi một cache entry hết thời gian fresh, Nginx cần quyết định có thể dùng response cũ trong lúc làm mới hay khi origin gặp lỗi hay không.

Ví dụ một trang danh mục công khai có thể chấp nhận dữ liệu cũ thêm vài chục giây để người dùng vẫn xem được trang khi backend đang bận. Trong trường hợp đó, Nginx có thể trả response stale ngay, đồng thời gửi request cập nhật tới backend ở nền. Người dùng không phải chờ backend hoàn tất lần refresh đó.

```text
                    Client
                       |
                       v
                 NGINX cache
                       |
              +--------+--------+
              |                 |
          Cache fresh       Cache stale
              |                 |
              v                 v
          Return HIT       Return stale
                                |
                                +----> Background refresh
                                           |
                                           v
                                      Application
```

Cách làm này tăng khả năng phục vụ và giảm latency trong thời gian backend chậm. Tuy nhiên, stale response có thể chứa thông tin cũ. Chỉ bật khi nghiệp vụ chấp nhận độ cũ đó và đã xác định rõ thời gian, điều kiện cũng như loại dữ liệu được phép dùng.

Bài học tập trung vào hai chính sách:

- **Stale while revalidate:** trả response stale trong lúc cache làm mới dữ liệu.
- **Stale if error:** trả response stale khi không thể lấy response mới do lỗi upstream.

Hai chính sách này có thể phối hợp với Nginx proxy cache thông qua **proxy_cache_use_stale**, **proxy_cache_background_update**, **proxy_cache_revalidate** và các HTTP caching headers.

Sau bài học, người học có thể:

1. Phân biệt fresh, stale, expired và cache entry bị loại bỏ.
2. Giải thích stale-while-revalidate và stale-if-error.
3. Cấu hình Nginx trả stale response trong lúc cập nhật cache nền.
4. Cấu hình stale fallback khi upstream timeout hoặc trả lỗi.
5. Hiểu vai trò của ETag, Last-Modified và HTTP 304 trong lần cập nhật cache.
6. Phân biệt cache lock khi miss với background update khi entry stale.
7. Chọn loại dữ liệu, TTL và stale window phù hợp với rủi ro nghiệp vụ.
8. Kiểm thử cache status STALE, UPDATING, HIT, EXPIRED và MISS bằng curl.

## 2. Fresh, stale, expired và inactive

### 2.1. Fresh response

Một cache entry là **fresh** khi còn trong freshness lifetime do HTTP headers hoặc cấu hình cache xác định. Cache có thể trả response đó mà không cần hỏi origin.

Ví dụ origin trả:

```http
Cache-Control: public, s-maxage=30
ETag: "catalog-v7"
```

Với shared cache, **s-maxage=30** cho biết response có freshness lifetime 30 giây. Trong khoảng này, Nginx có thể trả response từ cache nếu request khớp cache key và không có điều kiện bypass.

### 2.2. Stale response

Sau khi freshness lifetime kết thúc, entry trở thành **stale**. Body cũ vẫn có thể còn trong cache storage, nhưng cache không được tự động coi nó là fresh.

Một stale entry chỉ được dùng khi chính sách cho phép, ví dụ:

- Origin đang được gọi để cập nhật và policy cho phép stale-while-revalidate.
- Origin gặp lỗi và policy cho phép stale-if-error.
- Nginx được cấu hình cho phép dùng stale trong các điều kiện lỗi cụ thể.

Nếu không có stale policy phù hợp, Nginx cần lấy response mới hoặc trả lỗi upstream cho client.

### 2.3. Expired không đồng nghĩa đã bị xóa

Một entry stale có thể vẫn tồn tại trên disk. Nginx có thể dùng nó để revalidate hoặc trả stale khi điều kiện cho phép.

Chỉ thị **inactive** trong **proxy_cache_path** điều khiển thời gian entry không được truy cập trước khi cache manager loại bỏ entry. Đây không phải freshness TTL và cũng không phải giới hạn tối đa của stale window.

| Khái niệm | Ý nghĩa |
| --- | --- |
| Fresh | Còn thời hạn được phép dùng mà không revalidate |
| Stale | Hết freshness; chỉ dùng khi policy cho phép |
| Expired | Entry đã hết freshness và cần revalidate/lấy mới trước khi dùng như fresh |
| Inactive | Entry không được truy cập trong khoảng cấu hình và có thể bị loại bỏ |
| Evicted | Entry bị dọn khỏi cache storage, ví dụ do giới hạn dung lượng hoặc inactive |

### 2.4. Ví dụ dòng thời gian

Giả sử response có shared-cache TTL 10 giây:

```text
0s             10s                    40s
|---------------|----------------------|
       FRESH             STALE
                         |
                         +-- có thể stale-while-revalidate
                         +-- có thể stale-if-error
                         +-- hoặc chờ origin nếu policy không cho stale
```

Nếu stale-while-revalidate cho phép 30 giây, cache có thể dùng bản stale trong cửa sổ đó khi refresh đang diễn ra. Nếu stale-if-error cho phép 60 giây, cache có thể dùng bản cũ trong cửa sổ lỗi dài hơn. Các cửa sổ là chính sách riêng, không tự động kéo dài freshness ban đầu.

## 3. Hai chính sách stale khác nhau

### 3.1. Stale-while-revalidate

**Stale-while-revalidate** cho phép cache trả response cũ trong lúc gửi request cập nhật tới origin ở nền.

Luồng cơ bản:

1. Cache entry đã hết freshness.
2. Client gửi request khớp cache key.
3. Cache trả stale response ngay nếu policy cho phép.
4. Một request refresh được gửi tới upstream ở nền.
5. Khi upstream trả response mới hoặc 304, cache entry được cập nhật.
6. Các request tiếp theo nhận response mới sau khi update hoàn tất.

Ví dụ header:

```http
Cache-Control: public, s-maxage=10, stale-while-revalidate=30
```

Trong ví dụ, response fresh 10 giây ở shared cache. Sau đó cache có thể dùng response stale trong cửa sổ revalidation 30 giây theo semantics và mức hỗ trợ của cache implementation.

Điểm quan trọng: client nhận stale response không phải chờ lần refresh hoàn tất. Đổi lại, client có thể nhận dữ liệu cũ trong cửa sổ được phép.

### 3.2. Stale-if-error

**Stale-if-error** cho phép cache dùng response cũ khi không lấy được response mới do origin lỗi.

Ví dụ:

```http
Cache-Control: public, s-maxage=10, stale-if-error=120
```

Sau 10 giây, entry stale. Nếu origin timeout hoặc trả lỗi trong điều kiện được hỗ trợ, cache có thể trả bản cũ trong cửa sổ stale-if-error 120 giây.

Stale-if-error không có nghĩa luôn trả stale khi backend chậm. Nếu origin vẫn trả response hợp lệ trong giới hạn timeout, cache có thể nhận response mới. Nếu origin lỗi nhưng entry đã bị eviction hoặc không tồn tại, không có stale body để fallback.

### 3.3. So sánh

| Tiêu chí | Stale-while-revalidate | Stale-if-error |
| --- | --- | --- |
| Kích hoạt | Cache cần làm mới entry stale | Origin gặp lỗi khi cache cần lấy mới |
| Mục tiêu | Giảm latency trong lúc refresh | Giữ khả năng phục vụ khi origin lỗi |
| Hành vi client | Có thể nhận stale ngay trong lúc update nền | Nhận stale khi lần lấy mới thất bại |
| Backend | Vẫn được gọi để refresh | Được gọi; lỗi kích hoạt fallback |
| Rủi ro | Hiển thị dữ liệu cũ trong cửa sổ refresh | Dữ liệu có thể cũ trong thời gian origin lỗi |
| Câu hỏi nghiệp vụ | Có thể chấp nhận dữ liệu trễ trong lúc làm mới không? | Có thể chấp nhận dữ liệu cũ khi backend lỗi không? |

### 3.4. Có thể dùng cả hai

Response công khai có thể khai báo cả hai extension:

```http
Cache-Control: public, s-maxage=10,
              stale-while-revalidate=30,
              stale-if-error=120
```

Điều đó thể hiện hai cửa sổ stale riêng:

- Khi refresh đang diễn ra, có thể trả stale trong cửa sổ stale-while-revalidate.
- Khi upstream lỗi, có thể trả stale trong cửa sổ stale-if-error.

Mức hỗ trợ phụ thuộc phiên bản Nginx, CDN và cache implementation. Với Nginx, cần kiểm tra phiên bản đang chạy và cấu hình rõ điều kiện dùng stale bằng **proxy_cache_use_stale**. Không giả định mọi tầng cache diễn giải extension giống nhau.

## 4. Nginx cập nhật cache nền như thế nào?

### 4.1. proxy_cache_background_update

Chỉ thị:

```nginx
proxy_cache_background_update on;
```

cho phép khởi chạy một subrequest ở nền để cập nhật expired cache entry trong khi client nhận response stale.

Chỉ thị này có hiệu quả khi cache có stale entry và chính sách cho phép dùng stale trong lúc update. Trong Nginx, thường kết hợp với:

```nginx
proxy_cache_use_stale updating;
proxy_cache_background_update on;
```

**updating** cho phép dùng stale response trong khi một request khác đang cập nhật entry. **proxy_cache_background_update on** khiến việc cập nhật có thể chạy ở nền thay vì buộc request client phải chờ.

Nếu không có cache entry, đây là cold miss. Không có stale response để trả; client vẫn phải chờ upstream hoặc nhận lỗi.

### 4.2. proxy_cache_use_stale

Chỉ thị này xác định các tình huống Nginx được phép dùng response stale:

```nginx
proxy_cache_use_stale
    error timeout invalid_header updating
    http_500 http_502 http_503 http_504;
```

Các điều kiện thường dùng:

- **error:** lỗi khi giao tiếp với upstream.
- **timeout:** upstream timeout.
- **invalid_header:** upstream trả header không hợp lệ.
- **updating:** một request khác đang cập nhật cache entry.
- **http_500**, **http_502**, **http_503**, **http_504:** upstream trả các HTTP status tương ứng.

Chỉ khai báo các điều kiện phù hợp. Ví dụ một hệ thống chỉ muốn stale khi upstream timeout và lỗi 5xx có thể bỏ điều kiện khác.

Cấu hình stale là quyết định về dữ liệu. Không bật tất cả điều kiện cho mọi route mà không đánh giá tính đúng đắn của response cũ.

### 4.3. proxy_cache_revalidate

Nếu cache entry có validator, Nginx có thể gửi conditional request khi entry stale:

```nginx
proxy_cache_revalidate on;
```

Nginx sử dụng **ETag** với **If-None-Match** hoặc **Last-Modified** với **If-Modified-Since** khi có metadata phù hợp.

Nếu origin trả 304 Not Modified, Nginx giữ body cũ và cập nhật metadata freshness. Nếu origin trả 200, Nginx thay entry bằng representation mới.

Revalidation giảm băng thông khi nội dung không đổi, nhưng vẫn cần request tới origin. Nó không thay thế stale-while-revalidate: một cái điều khiển cách kiểm tra representation, cái kia điều khiển cách phục vụ stale trong lúc refresh.

### 4.4. proxy_cache_lock

**proxy_cache_lock on** giúp gộp các request đồng thời khi cache key chưa có entry. Một request được chọn để lấy dữ liệu và điền cache; các request khác chờ theo giới hạn lock thay vì tất cả cùng gọi origin.

```nginx
proxy_cache_lock on;
proxy_cache_lock_timeout 5s;
proxy_cache_lock_age 10s;
```

Cache lock đặc biệt hữu ích với **cold miss**. Background update xử lý **stale entry**. Hai cơ chế có thể bổ sung nhau nhưng không thay thế nhau.

### 4.5. Phân biệt các chỉ thị

| Chỉ thị | Vai trò |
| --- | --- |
| proxy_cache_use_stale updating | Cho phép trả stale khi entry đang được cập nhật |
| proxy_cache_background_update on | Chạy refresh ở nền và trả stale cho client |
| proxy_cache_revalidate on | Dùng validator để kiểm tra representation stale |
| proxy_cache_lock on | Giảm nhiều request cùng tạo một cache entry khi cold miss |
| proxy_cache_valid | Đặt freshness fallback theo status khi upstream không cung cấp thời hạn phù hợp |
| proxy_cache_path inactive=... | Dọn entry lâu không được truy cập; không đặt stale TTL |

## 5. Điều kiện để Nginx có thể phục vụ stale

### 5.1. Phải có cache entry trước đó

Stale response chỉ tồn tại nếu Nginx đã lưu response hợp lệ trước đó. Nếu request đầu tiên tới một key mà backend đã down, Nginx không thể tự tạo response cũ.

Do đó, stale policy không thay thế health check, retry, upstream redundancy hay xử lý lỗi ở ứng dụng.

### 5.2. Response phải đủ điều kiện cache

Nginx cần được cấu hình cache zone và cache cho location:

```nginx
proxy_cache_path /var/cache/nginx/catalog
    keys_zone=catalog_cache:20m
    max_size=2g
    inactive=1h;

location /catalog/ {
    proxy_pass http://catalog_backend;
    proxy_cache catalog_cache;
}
```

Các response có **Cache-Control: private**, **no-store**, **Set-Cookie** hoặc header khác ngăn cache thường không tạo cache entry theo mặc định. Cần kiểm tra semantics của response và cấu hình Nginx đang dùng.

Không dùng **proxy_ignore_headers** để bỏ qua Cache-Control hoặc Set-Cookie chỉ nhằm ép cache. Điều đó có thể làm response cá nhân trở thành shared cache entry.

### 5.3. Cache key phải phân biệt representation

Nếu response thay đổi theo tenant, ngôn ngữ, host, query hoặc authorization, cache key và Vary phải tách representation tương ứng.

Stale response cũng chịu rủi ro cache key như fresh response. Nếu key sai, Nginx có thể trả dữ liệu cũ của người dùng hoặc tenant khác.

### 5.4. Cửa sổ stale cần được giới hạn theo nghiệp vụ

Một số directive Nginx cho phép dùng stale khi điều kiện lỗi xảy ra, nhưng không phải mọi cấu hình đều có tham số thời lượng riêng trong chỉ thị. Các extension **stale-while-revalidate** và **stale-if-error** trong Cache-Control có thể biểu đạt cửa sổ stale hữu hạn khi implementation hỗ trợ.

Không nhầm **inactive** với stale window: inactive là điều kiện dọn entry không được truy cập. Hãy kiểm tra chính xác hành vi của phiên bản Nginx và CDN đang triển khai, rồi kiểm thử ở ranh giới thời gian.

### 5.5. Dữ liệu nào phù hợp?

Thường phù hợp hơn:

- Trang giới thiệu và tài liệu công khai.
- Danh mục, nội dung biên tập và trang đọc có độ mới trễ được chấp nhận.
- Metadata không nhạy cảm, có thời điểm cập nhật rõ.
- Response có thể phục vụ tạm thời khi backend gián đoạn.

Cần tránh hoặc thiết kế đặc biệt:

- Trạng thái thanh toán và giao dịch.
- Quyền truy cập, membership và session.
- Số dư, hạn mức hoặc dữ liệu tài chính.
- Tồn kho khi quyết định bán hàng phụ thuộc độ chính xác tức thời.
- Response theo người dùng hoặc tenant nếu shared cache chưa được phân vùng đúng.

## 6. Thiết kế TTL và stale window

### 6.1. Freshness và stale window là hai khoảng khác nhau

Ví dụ:

```http
Cache-Control: public, s-maxage=20,
              stale-while-revalidate=30,
              stale-if-error=180
```

Diễn giải:

- 20 giây đầu: response fresh ở shared cache.
- Sau freshness: nếu refresh đang diễn ra, cache có thể phục vụ stale trong cửa sổ 30 giây.
- Nếu origin lỗi, cache có thể dùng stale trong cửa sổ lỗi 180 giây, theo implementation và policy.

Stale-while-revalidate và stale-if-error không cộng thành một TTL mới duy nhất. Chúng được áp dụng cho các tình huống khác nhau.

### 6.2. Chọn TTL theo tốc độ thay đổi

| Loại nội dung | Fresh TTL minh họa | Stale policy có thể cân nhắc |
| --- | --- | --- |
| Trang tài liệu công khai | 5–15 phút | stale-while-revalidate ngắn |
| Danh mục bài viết | 30–60 giây | stale-if-error vài phút |
| Trang marketing | 1–5 phút | stale-while-revalidate và stale-if-error |
| Giá sản phẩm | Rất ngắn hoặc không shared-cache | Chỉ stale nếu nghiệp vụ chấp nhận |
| Trạng thái thanh toán | Không shared-cache | Không phục vụ stale |
| Quyền truy cập | Không shared-cache | Không phục vụ stale |

Các con số chỉ là điểm khởi đầu để thử nghiệm. Dùng dữ liệu đo freshness requirement, tần suất cập nhật và hậu quả khi trả dữ liệu cũ để chọn giá trị thật.

### 6.3. Stale age và thời điểm cập nhật

Với response stale, nên quan sát:

- Tuổi response khi được phục vụ.
- Thời điểm origin tạo representation.
- Thời điểm refresh bắt đầu và kết thúc.
- Số lần refresh thất bại.
- Tỷ lệ response stale theo route.
- Tỷ lệ stale response vượt cửa sổ nghiệp vụ cho phép.

Có thể trả thêm metadata như **Last-Modified**, **ETag**, hoặc header ứng dụng **X-Data-Version** để hỗ trợ chẩn đoán. Không tiết lộ thông tin nội bộ nhạy cảm qua header public.

### 6.4. Tránh đồng bộ TTL

Nếu nhiều cache key được tạo cùng lúc với cùng TTL, chúng có thể stale đồng thời. Có thể dùng TTL jitter ở application layer, phân tán warmup hoặc cache lock để giảm thundering herd.

Ở CDN nhiều edge location, một cache node refresh không đồng nghĩa mọi edge đã được refresh. Theo dõi origin load sau purge hoặc deploy.

## 7. Thiết kế response origin cho refresh an toàn

### 7.1. Trả Cache-Control rõ ràng

Origin nên nói rõ response có được shared-cache không và freshness bao lâu:

```http
Cache-Control: public, s-maxage=20,
              stale-while-revalidate=30,
              stale-if-error=180
ETag: "catalog-v17"
Last-Modified: Tue, 09 Dec 2026 08:30:00 GMT
```

Nếu response không được phép dùng chung, dùng private hoặc no-store phù hợp. Không gửi một stale policy rộng cho route cá nhân.

### 7.2. Validator ổn định

ETag cần đại diện cho phiên bản representation. Nếu backend tạo ETag mới ở mỗi request dù body không đổi, revalidation sẽ luôn là 200 và làm mất lợi ích 304.

ETag có thể được tạo từ version dữ liệu, hash representation hoặc một validator ổn định tương đương.

### 7.3. Xử lý 304 đúng

Khi nhận conditional request, backend trả 304 nếu representation không đổi:

```http
HTTP/1.1 304 Not Modified
ETag: "catalog-v17"
Cache-Control: public, s-maxage=20
```

304 không có response body mới. Cache giữ body đã lưu và cập nhật metadata theo response 304. Khi dữ liệu đổi, backend trả 200 với body và validator mới.

### 7.4. Không dùng stale để che lỗi dữ liệu

Stale response chỉ là fallback có chủ đích. Nếu backend liên tục trả dữ liệu sai nhưng vẫn trả HTTP 200, stale-if-error không được kích hoạt.

Cần có health checks, application metrics, data validation và alerting để phát hiện response sai nội dung. Mã HTTP thành công không đảm bảo dữ liệu đúng.

## 8. Cấu hình Nginx stale-while-revalidate và stale-if-error

Ví dụ dưới đây dành cho nội dung catalog công khai:

```nginx
http {
    proxy_cache_path /var/cache/nginx/catalog
        levels=1:2
        keys_zone=catalog_cache:50m
        max_size=2g
        inactive=1h
        use_temp_path=off;

    upstream catalog_backend {
        server 127.0.0.1:3202;
    }

    server {
        listen 8080;
        server_name catalog.lab.test;

        location /catalog/ {
            proxy_pass http://catalog_backend;

            proxy_set_header Host $host;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;

            proxy_cache catalog_cache;
            proxy_cache_key "$scheme$host$request_uri";
            proxy_cache_methods GET HEAD;
            proxy_cache_valid 200 20s;

            proxy_cache_revalidate on;
            proxy_cache_lock on;
            proxy_cache_lock_timeout 5s;
            proxy_cache_lock_age 10s;

            proxy_cache_use_stale
                error timeout invalid_header updating
                http_500 http_502 http_503 http_504;

            proxy_cache_background_update on;

            add_header X-Cache-Status $upstream_cache_status always;
        }
    }
}
```

Nếu file được include bên trong khối **http** hiện có, không lồng thêm một khối http mới. **proxy_cache_path** phải đặt ở http context; **proxy_cache** và các chỉ thị proxy trong ví dụ được đặt trong location.

### 8.1. Ý nghĩa của cấu hình

- **proxy_cache catalog_cache:** bật cache zone.
- **proxy_cache_key:** phân biệt scheme, host và URI đầy đủ gồm query.
- **proxy_cache_valid 200 20s:** freshness dự phòng cho response 200 nếu upstream không cung cấp freshness policy khác.
- **proxy_cache_revalidate on:** sử dụng ETag/Last-Modified khi entry stale.
- **proxy_cache_lock on:** hạn chế nhiều request cùng điền một key khi cold miss.
- **proxy_cache_use_stale:** cho phép stale trong lúc updating hoặc khi gặp các lỗi đã liệt kê.
- **proxy_cache_background_update on:** chạy refresh nền trong khi client nhận stale response.
- **X-Cache-Status:** cho phép quan sát trạng thái cache từ response.

### 8.2. Header từ origin vẫn có ý nghĩa

Nếu upstream trả Cache-Control, Expires hoặc X-Accel-Expires, Nginx dùng chúng theo quy tắc cache của module. Ví dụ **s-maxage** từ upstream có thể quyết định freshness shared cache thay cho TTL dự phòng.

Response có private, no-store, Set-Cookie hoặc Vary không hợp lệ có thể không được cache theo mặc định. Không giả định proxy_cache_valid luôn ghi đè chính sách của origin.

### 8.3. Cấu hình riêng cho stale-if-error đồng bộ

Nếu muốn request chờ kết quả upstream và chỉ trả stale sau khi upstream lỗi, có thể không bật background update ở location đó:

```nginx
location = /catalog-error {
    proxy_pass http://catalog_backend;

    proxy_cache catalog_cache;
    proxy_cache_key "$scheme$host$request_uri";
    proxy_cache_revalidate on;

    proxy_cache_use_stale
        error timeout http_500 http_502 http_503 http_504;

    add_header X-Cache-Status $upstream_cache_status always;
}
```

Trong cấu hình này, Nginx thử lấy/revalidate response mới. Nếu upstream lỗi thuộc điều kiện cho phép và stale entry còn dùng được, Nginx trả response cũ. Client phải chờ tới khi Nginx xác định được upstream lỗi hoặc timeout.

### 8.4. Stale không thay thế timeout upstream

Cấu hình timeout riêng cho kết nối và response upstream:

```nginx
proxy_connect_timeout 2s;
proxy_send_timeout 5s;
proxy_read_timeout 5s;
```

Các chỉ thị trên thuộc HTTP proxy module. Timeout quá dài làm client chờ lâu trước khi stale-if-error có thể được dùng; timeout quá ngắn có thể kích hoạt stale dù backend vẫn đang xử lý hợp lệ.

Chọn timeout dựa trên latency phân vị cao, network behavior và thời gian chấp nhận chờ của client.

## 9. Quan sát cache status và refresh

### 9.1. Các trạng thái thường gặp

Có thể ghi:

```nginx
add_header X-Cache-Status $upstream_cache_status always;
```

| Trạng thái | Ý nghĩa thường gặp |
| --- | --- |
| MISS | Không có cache entry phù hợp; Nginx gọi upstream |
| HIT | Response được trả từ cache khi còn fresh |
| EXPIRED | Entry đã hết freshness và Nginx đang lấy response mới |
| STALE | Nginx trả response cũ theo stale policy |
| UPDATING | Response cũ được trả trong khi một request khác đang cập nhật |
| REVALIDATED | Entry được xác nhận còn hợp lệ bằng conditional request |
| BYPASS | Request bỏ qua cache theo điều kiện cấu hình |

Giá trị cụ thể phụ thuộc luồng xử lý và phiên bản. Một request đầu tiên làm refresh nền có thể hiện STALE; request khác tới trong khi update đang chạy có thể hiện UPDATING.

### 9.2. Access log cho refresh

Ví dụ log:

```nginx
log_format cache_refresh
    'request="$request" status=$status '
    'cache=$upstream_cache_status '
    'request_time=$request_time '
    'upstream_addr="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'upstream_time="$upstream_response_time"';

access_log /var/log/nginx/cache-refresh.log cache_refresh;
```

Đặt **log_format** trong http context. Log giúp so sánh thời gian client nhận response với thời gian refresh upstream. Với stale response, status HTTP trả client có thể vẫn là 200 vì Nginx đang trả body đã cache, trong khi lần refresh nền gặp 503.

### 9.3. Theo dõi tỷ lệ stale

Các metric nên có:

- Tổng số response HIT, MISS, STALE, UPDATING và EXPIRED.
- Tỷ lệ response stale theo route.
- Tuổi dữ liệu tại thời điểm trả cho client.
- Thời gian refresh nền.
- Số lần refresh upstream lỗi.
- Tỷ lệ 304 so với 200 khi revalidate.
- Origin request rate và latency.
- Dung lượng cache, eviction và disk usage.

Nếu stale response tăng kéo dài, đó có thể là dấu hiệu backend đang lỗi hoặc refresh không theo kịp. Không coi stale ratio cao là thành công chỉ vì người dùng vẫn nhận HTTP 200.

## 10. Lab: kiểm thử cập nhật nền và stale fallback

Lab dùng Nginx, Node.js và curl trên Linux. Backend chỉ bind loopback. Lab có hai route cache riêng để kiểm tra stale-while-revalidate và stale-if-error.

### 10.1. Sơ đồ lab

```text
curl
 |
 v
NGINX 127.0.0.1:18082
 |
 +---- /catalog/ ------> cache + background refresh
 |
 +---- /catalog-error -> cache + stale-if-error
 |
 v
Node.js 127.0.0.1:3202
```

| Thành phần | Địa chỉ |
| --- | --- |
| Nginx | 127.0.0.1:18082 |
| Backend | 127.0.0.1:3202 |
| Cache directory | /var/cache/nginx/stale-lab |
| Host | stale.lab.test |

### 10.2. Tạo backend Node.js

Tạo file **server.js**:

```javascript
const http = require("node:http");

let version = 1;
let failMode = false;
let delayMs = 0;

const sleep = (ms) =>
  new Promise((resolve) => setTimeout(resolve, ms));

const server = http.createServer(async (req, res) => {
  const url = new URL(req.url, "http://127.0.0.1");

  if (url.pathname === "/admin/bump") {
    version += 1;
    res.writeHead(200, { "Content-Type": "text/plain" });
    res.end("version=" + version + "\n");
    return;
  }

  if (url.pathname === "/admin/fail") {
    failMode = url.searchParams.get("enabled") === "1";
    res.writeHead(200, { "Content-Type": "text/plain" });
    res.end("failMode=" + failMode + "\n");
    return;
  }

  if (url.pathname === "/admin/delay") {
    const requested = Number(url.searchParams.get("ms") || 0);
    delayMs = Math.max(0, Math.min(requested, 10000));
    res.writeHead(200, { "Content-Type": "text/plain" });
    res.end("delayMs=" + delayMs + "\n");
    return;
  }

  if (url.pathname === "/catalog" ||
      url.pathname === "/catalog-error") {
    if (delayMs > 0) {
      await sleep(delayMs);
    }

    if (failMode) {
      res.writeHead(503, {
        "Content-Type": "text/plain",
        "Cache-Control": "no-store",
        "Retry-After": "2"
      });
      res.end("backend temporarily unavailable\n");
      return;
    }

    const etag = '"catalog-v' + version + '"';

    res.setHeader(
      "Cache-Control",
      "public, s-maxage=3, stale-while-revalidate=20, stale-if-error=60"
    );
    res.setHeader("ETag", etag);
    res.setHeader("Content-Type", "application/json");

    if (req.headers["if-none-match"] === etag) {
      res.writeHead(304);
      res.end();
      return;
    }

    res.writeHead(200);
    res.end(JSON.stringify({
      version,
      generatedAt: new Date().toISOString()
    }));
    return;
  }

  res.writeHead(404, { "Cache-Control": "no-store" });
  res.end("not found\n");
});

server.listen(3202, "127.0.0.1", () => {
  console.log("stale lab backend listening on 127.0.0.1:3202");
});
```

Chạy backend:

```bash
node server.js
```

Các endpoint **/admin/** chỉ được gọi trực tiếp trên loopback trong lab; không expose chúng ra mạng thật. Chúng thay đổi trạng thái mô phỏng để kiểm thử refresh và lỗi.

### 10.3. Tạo cache directory

```bash
sudo mkdir -p /var/cache/nginx/stale-lab
```

Cấp quyền ghi cho đúng user/group Nginx trên hệ thống lab. Không dùng chmod 777; kiểm tra worker user và quyền filesystem trước khi sửa.

### 10.4. Cấu hình Nginx

Tạo file được include trong http context:

```nginx
proxy_cache_path /var/cache/nginx/stale-lab
    levels=1:2
    keys_zone=stale_lab:10m
    max_size=100m
    inactive=30m
    use_temp_path=off;

upstream stale_lab_backend {
    server 127.0.0.1:3202;
}

server {
    listen 127.0.0.1:18082;
    server_name stale.lab.test;

    location = /catalog-error {
        proxy_pass http://stale_lab_backend;

        proxy_cache stale_lab;
        proxy_cache_key "$scheme$host$request_uri";
        proxy_cache_revalidate on;
        proxy_cache_valid 200 3s;

        proxy_cache_use_stale
            error timeout http_500 http_502 http_503 http_504;

        add_header X-Cache-Status $upstream_cache_status always;
    }

    location /catalog {
        proxy_pass http://stale_lab_backend;

        proxy_cache stale_lab;
        proxy_cache_key "$scheme$host$request_uri";
        proxy_cache_revalidate on;
        proxy_cache_valid 200 3s;

        proxy_cache_lock on;
        proxy_cache_lock_timeout 5s;
        proxy_cache_lock_age 10s;

        proxy_cache_use_stale
            error timeout updating
            http_500 http_502 http_503 http_504;

        proxy_cache_background_update on;

        add_header X-Cache-Status $upstream_cache_status always;
    }
}
```

Nếu file đã được include bên trong http context, không thêm khối http lồng nhau. **proxy_cache_path** phải ở http context. Route **/catalog-error** không bật background update để quan sát stale-if-error đồng bộ; route **/catalog** bật background update để kiểm tra stale-while-revalidate.

### 10.5. Kiểm tra và reload

```bash
sudo nginx -t
sudo nginx -T
sudo systemctl reload nginx
sudo ss -lntp
```

Chỉ reload khi **nginx -t** thành công. Xác nhận Nginx bind vào 127.0.0.1:18082 và backend bind vào 127.0.0.1:3202.

### 10.6. Warm cache cho route catalog

Gọi lần đầu:

```bash
curl --noproxy '*' -i \
  --resolve 'stale.lab.test:18082:127.0.0.1' \
  http://stale.lab.test:18082/catalog
```

Kỳ vọng **X-Cache-Status: MISS**, body có version 1.

Gọi lại ngay:

```bash
curl --noproxy '*' -i \
  --resolve 'stale.lab.test:18082:127.0.0.1' \
  http://stale.lab.test:18082/catalog
```

Kỳ vọng **HIT**. Nginx trả body cache mà không cần gọi backend.

### 10.7. Tái hiện stale-while-revalidate

Tăng version và làm backend chậm:

```bash
curl --noproxy '*' http://127.0.0.1:3202/admin/bump
curl --noproxy '*' 'http://127.0.0.1:3202/admin/delay?ms=3000'
sleep 4
```

Sau khi entry cũ đã stale, gọi Nginx và đo thời gian:

```bash
curl --noproxy '*' -i \
  -w '\ntime_total=%{time_total}\n' \
  --resolve 'stale.lab.test:18082:127.0.0.1' \
  http://stale.lab.test:18082/catalog
```

Kỳ vọng Nginx trả body version cũ nhanh trong khi refresh chạy ở nền. Header có thể là **STALE** hoặc trạng thái cập nhật tương ứng theo thời điểm request.

Gọi lại ngay khi backend còn đang delay:

```bash
curl --noproxy '*' -i \
  --resolve 'stale.lab.test:18082:127.0.0.1' \
  http://stale.lab.test:18082/catalog
```

Kỳ vọng response stale được phục vụ trong lúc update đang diễn ra; **$upstream_cache_status** có thể hiện **UPDATING**. Nếu backend hoàn tất trước lần gọi thứ hai, trạng thái có thể đã là HIT.

Đợi backend refresh hoàn tất:

```bash
sleep 4
curl --noproxy '*' -i \
  --resolve 'stale.lab.test:18082:127.0.0.1' \
  http://stale.lab.test:18082/catalog
```

Kỳ vọng response mới có version tăng thêm. Nếu backend trả 304 do validator còn khớp, body cũ được giữ và metadata freshness được cập nhật; trong lab này version đã tăng nên backend trả 200 với representation mới.

Đặt delay về 0 sau phép thử:

```bash
curl --noproxy '*' 'http://127.0.0.1:3202/admin/delay?ms=0'
```

### 10.8. Tái hiện stale-if-error

Warm cache riêng cho **/catalog-error**:

```bash
curl --noproxy '*' -i \
  --resolve 'stale.lab.test:18082:127.0.0.1' \
  http://stale.lab.test:18082/catalog-error
```

Gọi lại để xác nhận HIT. Sau đó bật chế độ lỗi backend và đợi shared TTL hết:

```bash
curl --noproxy '*' 'http://127.0.0.1:3202/admin/fail?enabled=1'
sleep 4
```

Gọi lại qua Nginx:

```bash
curl --noproxy '*' -i \
  --resolve 'stale.lab.test:18082:127.0.0.1' \
  http://stale.lab.test:18082/catalog-error
```

Backend trả 503, nhưng Nginx có thể trả body cũ đã cache với status thành công và **X-Cache-Status: STALE**, vì route cho phép stale khi upstream trả 503.

Khôi phục backend:

```bash
curl --noproxy '*' 'http://127.0.0.1:3202/admin/fail?enabled=0'
```

Đợi cache được làm mới hoặc gọi lại để Nginx lấy response mới. Không để chế độ lỗi bật sau khi kết thúc lab.

### 10.9. Thử cold miss khi backend lỗi

Bật lại chế độ lỗi backend sau phép thử stale-if-error ở trên:

```bash
curl --noproxy '*' 'http://127.0.0.1:3202/admin/fail?enabled=1'
```

Sau đó gọi một cache key chưa từng được lưu:

```bash
curl --noproxy '*' -i \
  --resolve 'stale.lab.test:18082:127.0.0.1' \
  'http://stale.lab.test:18082/catalog?new-key=1'
```

Kỳ vọng lỗi upstream được trả về vì không có stale entry cho key mới. Đây là bằng chứng stale fallback chỉ hoạt động khi cache có response cũ phù hợp.

Khôi phục backend sau phép thử:

```bash
curl --noproxy '*' 'http://127.0.0.1:3202/admin/fail?enabled=0'
```

### 10.10. Quan sát log và cache status

Nếu đã cấu hình access log, đối chiếu:

- Request đầu tiên: MISS.
- Request fresh tiếp theo: HIT.
- Request stale kích hoạt refresh: STALE.
- Request tới trong khi refresh đang chạy: UPDATING.
- Response stale dùng khi backend lỗi: STALE.
- Sau refresh thành công: HIT hoặc REVALIDATED tùy kết quả.

Không dựa vào một header duy nhất. So sánh body version, thời gian response, backend log và Nginx access/error log để xác nhận refresh thực sự xảy ra.

## 11. Chẩn đoán sự cố stale và background update

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Stale request vẫn chờ backend | Background update chưa bật hoặc updating chưa được cho phép | proxy_cache_background_update, proxy_cache_use_stale updating |
| Không có stale response khi backend lỗi | Chưa có cache entry, entry đã bị eviction hoặc status lỗi chưa được cho phép | Warm cache trước, kiểm tra cache key và điều kiện lỗi |
| Nginx luôn MISS | Response không đủ điều kiện cache, key thay đổi hoặc cache zone sai | Cache-Control, Set-Cookie, Vary, cache key |
| Stale được trả quá lâu | Stale policy rộng hoặc chưa giới hạn cửa sổ | Cache-Control stale extensions, Nginx version và test thực tế |
| Backend vẫn nhận nhiều request khi cold miss | Chưa bật cache lock hoặc key khác nhau | proxy_cache_lock, request URI và query |
| Background update không tạo 304 | Backend thiếu validator hoặc ETag thay đổi liên tục | If-None-Match, If-Modified-Since và ETag |
| Client nhận 503 dù có response cũ | Status 503 chưa nằm trong stale condition hoặc response không cache được | proxy_cache_use_stale, error log và response headers |
| Nginx trả stale sai tenant | Cache key thiếu tenant/header ảnh hưởng response | Cache key, Vary, Authorization và cookie |
| Stale response có nội dung nhạy cảm | Route private bị shared-cache hoặc policy ignore header sai | private, no-store, Set-Cookie, proxy_ignore_headers |
| Refresh nền liên tục thất bại | Backend lỗi, timeout quá thấp hoặc validator không ổn định | Upstream status/time, error log, ETag |
| Cache entry biến mất trước khi fallback | Cache bị eviction, inactive hoặc dung lượng quá nhỏ | max_size, inactive, disk usage |
| X-Cache-Status không có | Request dừng ở browser/CDN hoặc header scope không áp dụng | DevTools, CDN status, location được chọn |

### 11.1. Quy trình điều tra

1. Xác định route và cache key của request.
2. Xác nhận cache entry từng được tạo bằng một request MISS thành công.
3. Đối chiếu freshness TTL và thời điểm entry trở thành stale.
4. Kiểm tra proxy_cache_use_stale có chứa điều kiện tương ứng không.
5. Với background update, xác nhận cả proxy_cache_background_update on và updating.
6. Kiểm tra backend có nhận request refresh và trả 200, 304 hay lỗi.
7. Đọc $upstream_cache_status, $upstream_status, $upstream_response_time.
8. Kiểm tra entry có bị eviction hoặc bị response headers loại khỏi cache không.
9. Kiểm thử bằng cache key mới để phân biệt stale fallback với cold miss.

### 11.2. Lệnh quan sát

```bash
sudo nginx -t
sudo nginx -T
sudo tail -n 100 /var/log/nginx/error.log
sudo tail -n 100 /var/log/nginx/cache-refresh.log
sudo find /var/cache/nginx/stale-lab -type f
```

Đường dẫn log/cache tùy cấu hình. **nginx -T** có thể hiển thị cấu hình nội bộ; kiểm duyệt trước khi chia sẻ.

## 12. Rủi ro và nguyên tắc vận hành

### 12.1. Dữ liệu cũ có thể gây quyết định sai

Stale policy phải theo nghiệp vụ, không chỉ theo latency. Một trang bài viết có thể chịu stale 30 giây; quyền truy cập hoặc trạng thái thanh toán thường không nên.

Định nghĩa rõ:

- Dữ liệu nào được phép stale.
- Stale tối đa bao lâu.
- Điều kiện lỗi nào cho phép fallback.
- Có hiển thị thời điểm dữ liệu được cập nhật không.
- Ai theo dõi stale ratio và refresh failures.

### 12.2. Không để stale che backend outage

Stale giúp tiếp tục phục vụ trong thời gian ngắn, nhưng không thay thế alert. Nếu backend down lâu, cache có thể tiếp tục phục vụ dữ liệu cũ và làm sự cố khó nhận ra nếu chỉ nhìn HTTP 200.

Tạo cảnh báo khi stale ratio tăng, refresh liên tục lỗi, hoặc tuổi dữ liệu vượt ngưỡng nghiệp vụ.

### 12.3. Cache key và quyền truy cập

Stale response có cùng yêu cầu phân vùng dữ liệu như fresh response. Không shared-cache response cá nhân, tenant-specific hoặc authenticated nếu key và policy chưa được xác minh.

Không đưa Authorization token hoặc cookie nhạy cảm vào cache key chỉ để tạo phân vùng; điều đó có thể làm lộ secret trong log và tạo số lượng entry lớn. Ưu tiên route private, cache bypass/no-cache hoặc key từ identity đã xác thực và chuẩn hóa ở gateway.

### 12.4. Refresh nền vẫn tiêu thụ tài nguyên

Background update không miễn phí. Nó tạo request tới upstream và dùng connection, CPU, bandwidth. Khi nhiều key stale cùng lúc, refresh nền có thể tạo tải lớn.

Kết hợp:

- TTL jitter ở tầng có thể kiểm soát.
- Cache lock và giới hạn concurrency.
- Rate limit hoặc queue tại backend.
- Warmup theo danh sách URL nóng có kiểm soát.
- Theo dõi refresh latency và upstream request rate.

### 12.5. Kiểm soát stale window

Không dùng **inactive** như giới hạn stale. Dùng stale extension nếu cache implementation hỗ trợ và kiểm tra hành vi thực tế của Nginx/CDN. Nếu cần bảo đảm nghiêm ngặt về tuổi dữ liệu, có thể cần application-level version/expiry validation thay vì chỉ dựa vào reverse proxy cache.

### 12.6. Deploy và invalidation

Khi deploy:

- Versioned URL phù hợp cho asset bất biến.
- Purge theo URL/tag/prefix nếu cache provider hỗ trợ.
- Tránh purge toàn bộ cache cùng lúc nếu origin không chịu được cold miss.
- Warm các route nóng theo đợt.
- Giữ stale policy chỉ cho dữ liệu cho phép.
- Theo dõi cache status và backend load sau deploy.

## 13. Những nhầm lẫn thường gặp

| Nhầm lẫn | Thực tế |
| --- | --- |
| Stale nghĩa là cache đã bị xóa | Sai: entry stale có thể vẫn còn trong storage |
| inactive là stale TTL | Sai: inactive điều khiển việc dọn entry không được truy cập |
| proxy_cache_background_update on tự cho phép trả stale | Cần policy cho phép stale khi updating, thường qua proxy_cache_use_stale updating |
| proxy_cache_lock và background update giống nhau | Sai: lock chủ yếu gộp cold miss; background update làm mới stale entry |
| Stale-if-error tự kích hoạt khi backend trả mọi status | Chỉ các điều kiện được policy cho phép mới kích hoạt |
| Cache có thể trả stale dù chưa từng có HIT | Sai: cần một cache entry hợp lệ đã được lưu |
| Revalidation 304 có nghĩa backend không được gọi | Sai: origin vẫn nhận conditional request |
| Nginx trả stale thì backend không được gọi | Sai: refresh nền vẫn gọi upstream |
| HTTP 200 từ Nginx nghĩa backend đang khỏe | Sai: response có thể là stale cache |
| Stale-while-revalidate và stale-if-error là một policy | Sai: một policy cho refresh, một policy cho lỗi |
| Stale càng lâu càng tăng availability miễn phí | Sai: freshness giảm và backend outage có thể bị che khuất |
| Một cache status đủ chứng minh toàn bộ đường đi | Sai: phải đối chiếu body/version, backend log và các tầng cache khác |

## 14. Bài tập thực hành

### Bài 1 — Phân biệt hai stale policy

Giải thích khác nhau giữa stale-while-revalidate và stale-if-error. Đưa ra một tình huống backend chậm và một tình huống backend trả 503.

### Bài 2 — Đọc Cache-Control

Cho response:

```http
Cache-Control: public, s-maxage=20,
              stale-while-revalidate=30,
              stale-if-error=180
ETag: "catalog-v17"
```

Vẽ timeline fresh, stale-while-revalidate và stale-if-error. Giải thích tại sao hai cửa sổ stale không phải một TTL cộng dồn.

### Bài 3 — Cấu hình Nginx

Viết cấu hình cho route catalog dùng proxy cache, background update, stale khi updating, timeout và 5xx. Giải thích mỗi điều kiện trong proxy_cache_use_stale.

### Bài 4 — Cold miss và stale entry

Tái hiện hai trường hợp: backend down sau khi đã warm cache và backend down trước request đầu tiên. Giải thích vì sao chỉ trường hợp đầu có thể fallback stale.

### Bài 5 — ETag và 304

Tạo backend trả ETag ổn định. Cho cache entry stale, quan sát conditional request. Thay đổi version dữ liệu và giải thích khi nào origin trả 304 hoặc 200.

### Bài 6 — Background refresh

Tăng độ trễ backend lên vài giây. Quan sát thời gian client nhận stale response và thời gian refresh hoàn tất. Ghi lại STALE, UPDATING và HIT.

### Bài 7 — Chọn dữ liệu được phép stale

Đề xuất stale policy cho tài liệu công khai, danh mục sản phẩm, tồn kho, hồ sơ người dùng và trạng thái thanh toán. Nêu hậu quả khi dữ liệu cũ được dùng.

### Bài 8 — Theo dõi stale ratio

Thiết kế log format và metric để đo tỷ lệ STALE/UPDATING, tuổi response và số lần refresh lỗi. Đề xuất ngưỡng cảnh báo.

### Bài 9 — Chẩn đoán cache không fallback

Nginx trả 503 dù cache entry cũ vẫn còn trên disk. Liệt kê các nguyên nhân có thể và quy trình kiểm tra điều kiện stale, cache key, eviction và response headers.

### Tiêu chí nghiệm thu

- Phân biệt fresh, stale, expired và inactive.
- Giải thích stale-while-revalidate và stale-if-error.
- Cấu hình đúng proxy_cache_use_stale updating và proxy_cache_background_update on.
- Phân biệt background update với cache lock và revalidation.
- Hiểu vai trò ETag, Last-Modified và 304.
- Xác định được vì sao cold miss không thể trả stale.
- Chọn stale policy theo loại dữ liệu và giới hạn freshness.
- Quan sát STALE, UPDATING, HIT, MISS và EXPIRED qua header/log.
- Chẩn đoán được stale fallback thất bại và không dùng stale để che outage kéo dài.

## 15. Tài liệu tham khảo chính thức

- [NGINX Proxy Module — proxy_cache_use_stale](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_cache_use_stale): điều kiện được phép dùng stale response.
- [NGINX Proxy Module — proxy_cache_background_update](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_cache_background_update): cập nhật cache ở nền.
- [NGINX Proxy Module — proxy_cache_revalidate](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_cache_revalidate): revalidation bằng validator.
- [NGINX Proxy Module — proxy_cache_lock](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_cache_lock): gộp request khi cache miss.
- [NGINX Proxy Module — proxy_cache_path](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_cache_path): cache zone, dung lượng và inactive.
- [RFC 5861 — HTTP Cache-Control Extensions for Stale Content](https://www.rfc-editor.org/rfc/rfc5861): stale-while-revalidate và stale-if-error.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): freshness, stale response và cache semantics.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): conditional request, validators và 304.
