# Phân biệt cache trình duyệt, CDN, proxy cache và cache ứng dụng

## 1. Vì sao cần hiểu nhiều tầng cache?

Trong module **NETWORK_PROXY_NGINX**, Nginx có thể phục vụ nội dung tĩnh, làm reverse proxy và cache response từ backend. Một request thực tế có thể đi qua nhiều tầng lưu trữ:

```text
Browser cache
     |
     | cache miss / revalidation
     v
CDN / edge cache
     |
     | cache miss / revalidation
     v
NGINX reverse proxy cache
     |
     | cache miss
     v
Application cache (Redis / Memcached / in-process)
     |
     | cache miss
     v
Database / service nguồn
```

Mỗi tầng cache có vị trí, phạm vi chia sẻ, cách xác định cache key, thời hạn và cơ chế làm mới khác nhau.

- **Browser cache** nằm trên thiết bị người dùng, chủ yếu giảm tải mạng bằng cách giữ response và tái sử dụng theo HTTP caching headers.
- **CDN cache** nằm tại các edge location của nhà cung cấp CDN, phục vụ nhiều client từ một bản response dùng chung nếu chính sách cho phép.
- **Proxy cache** nằm tại reverse proxy như Nginx, giữ response upstream trên máy chủ hoặc storage của proxy để giảm số lần gọi backend.
- **Application cache** nằm trong ứng dụng hoặc một cache service như Redis/Memcached, giữ dữ liệu hay kết quả tính toán để tránh truy vấn database hoặc dependency lặp lại.

Nếu không phân biệt các tầng, người vận hành có thể thấy dữ liệu cũ nhưng purge nhầm nơi; response cá nhân bị lưu vào shared cache; cache key bỏ sót tenant hoặc query parameter; hoặc TTL của browser dài hơn thời gian nội dung được phép cũ.

Bài học này giải thích cách từng tầng hoạt động, cách chúng phối hợp qua HTTP headers, cách cấu hình Nginx proxy cache và cách chẩn đoán một response đang được phục vụ từ đâu.

Sau bài học, người học có thể:

1. Phân biệt browser cache, CDN cache, Nginx proxy cache và application cache.
2. Giải thích Cache-Control, Expires, ETag, Last-Modified, Vary và response 304.
3. Xây dựng cache key phù hợp với host, path, query và dữ liệu phân vùng.
4. Cấu hình proxy_cache_path, proxy_cache, proxy_cache_valid và cache status trong Nginx.
5. Phân biệt proxy_cache_bypass với proxy_no_cache.
6. Thiết kế cache cho nội dung công khai và loại trừ response cá nhân hoặc nhạy cảm.
7. Hiểu cache hit, miss, revalidation, stale response, cache stampede và invalidation.
8. Kiểm thử cache bằng Nginx, backend Node.js và curl.

## 2. Cache ở từng tầng nằm ở đâu?

### 2.1. Browser cache

Browser cache nằm trên thiết bị của người dùng. Trình duyệt có thể lưu response trong memory cache hoặc disk cache và quyết định dùng lại theo freshness lifetime, validator và các chỉ thị HTTP.

Ví dụ server trả:

```http
HTTP/1.1 200 OK
Content-Type: text/css
Cache-Control: public, max-age=3600
ETag: "assets-v17"
```

Trình duyệt có thể dùng bản CSS trong một giờ mà không gửi request mới tới server. Sau khi response hết freshness, trình duyệt có thể gửi request có điều kiện:

```http
GET /assets/app.css HTTP/1.1
If-None-Match: "assets-v17"
```

Nếu nội dung không đổi, server trả:

```http
HTTP/1.1 304 Not Modified
ETag: "assets-v17"
Cache-Control: public, max-age=3600
```

Browser tiếp tục dùng body đã lưu trước đó; 304 không cần truyền lại toàn bộ file.

Browser cache hữu ích cho:

- CSS, JavaScript, font và hình ảnh có URL versioned.
- HTML hoặc manifest có chính sách revalidation phù hợp.
- Response GET có thể tái sử dụng an toàn trên cùng thiết bị/người dùng.

Browser cache không phải shared cache giữa người dùng. Xóa cache của một browser không làm mất bản CDN hay Nginx cache.

### 2.2. CDN cache

CDN cache response ở các edge location. Nhiều client có thể dùng chung một bản response nếu cache key và policy cho phép.

```text
Client A ----\
Client B -----+----> CDN edge cache ----> Origin
Client C ----/
```

Khi CDN đã có response phù hợp, request tiếp theo có thể được trả ngay tại edge mà không tới Nginx origin. Điều này giảm latency cho người dùng ở xa origin và giảm băng thông/CPU phía máy chủ.

CDN thường xem xét:

- Cache-Control từ origin, đặc biệt s-maxage.
- TTL do cấu hình CDN đặt hoặc ghi đè.
- Cache key gồm hostname, path, query và một số header/cookie được chọn.
- Rule bypass theo cookie, Authorization, path hoặc method.
- Purge/invalidation khi nội dung thay đổi.
- Stale serving khi origin lỗi, nếu nhà cung cấp hỗ trợ.

CDN là shared cache. Nếu cache key bỏ qua tenant, ngôn ngữ hoặc header làm thay đổi response, người dùng có thể nhận nội dung của request khác. Cần kiểm soát cache key và không cache response riêng tư một cách tùy tiện.

### 2.3. Nginx proxy cache

Nginx proxy cache lưu response từ upstream vào cache zone được cấu hình trong Nginx:

```text
Client
  |
  v
NGINX
  |  cache HIT
  +--------------------> trả response đã lưu
  |
  | cache MISS
  v
Application upstream
  |
  v
NGINX lưu response và trả client
```

Nginx proxy cache phù hợp với GET/HEAD có response có thể dùng chung, ví dụ trang công khai, danh mục sản phẩm, tài liệu, API đọc và nội dung được CDN chuyển tiếp tới origin.

Cache zone dùng shared memory để quản lý key/metadata; response body thường được lưu trong file cache trên filesystem. Do đó cần tính cả RAM, disk capacity, I/O và chính sách inactive/expiration.

Nginx cache không phải application cache. Nó lưu HTTP response của upstream; không tự hiểu object trong database hoặc quy tắc nghiệp vụ bên trong backend.

### 2.4. Application cache

Application cache nằm trong code ứng dụng hoặc cache service như Redis/Memcached. Ứng dụng có thể cache:

- Kết quả truy vấn database.
- Hồ sơ hoặc cấu hình theo tenant.
- Kết quả tính toán tốn CPU.
- Token/introspection metadata với TTL phù hợp.
- Kết quả gọi service bên ngoài.

Ví dụ cache-aside:

```text
Application cần product:42
       |
       v
    Redis GET
       |
       +---- HIT ----> trả dữ liệu
       |
       +---- MISS
                |
                v
           Database
                |
                v
          Redis SET TTL
                |
                v
             trả dữ liệu
```

Application cache thường có cache key theo domain, tenant, user, phiên bản dữ liệu và chính sách invalidation. Nó có thể được dùng kể cả khi HTTP response không được cache ở browser/CDN/Nginx.

### 2.5. So sánh bốn tầng

| Tiêu chí | Browser cache | CDN cache | Nginx proxy cache | Application cache |
| --- | --- | --- | --- | --- |
| Vị trí | Thiết bị client | Edge của CDN | Reverse proxy/origin | Process app hoặc cache service |
| Đơn vị lưu | HTTP response/resource | HTTP response | HTTP response từ upstream | Object, query result, computed data |
| Phạm vi dùng chung | Thường theo browser/profile | Nhiều client theo cache key | Nhiều client đi qua proxy theo cache key | Theo key và store của ứng dụng |
| Điều khiển chính | HTTP headers, browser policy | HTTP headers và CDN rules | HTTP headers và proxy_cache_* | Code, TTL, invalidation |
| Làm mới | Expiry/revalidation | TTL, purge, revalidation | TTL, revalidation, purge mechanism | TTL, update/delete key, version |
| Rủi ro điển hình | Dữ liệu cũ trên thiết bị | Lộ dữ liệu do cache key sai | Cache nhầm response cá nhân | Stale data, stampede, invalidation sai |
| Quan sát | DevTools, request headers | CDN cache status/Age | $upstream_cache_status | Metrics/log của cache service |

## 3. HTTP caching headers cần hiểu đúng

HTTP headers là hợp đồng giữa origin và các cache. Browser, CDN và Nginx có thể diễn giải chúng theo vai trò cache riêng.

### 3.1. Cache-Control: max-age

max-age chỉ thời gian response được xem là fresh tính bằng giây:

```http
Cache-Control: public, max-age=300
```

Một cache có thể dùng response trong 300 giây mà không cần hỏi origin lại, trừ khi có quy tắc khác hoặc người dùng yêu cầu reload theo cơ chế riêng.

max-age thường áp dụng cho browser cache và shared cache nếu không có directive cụ thể hơn cho shared cache.

### 3.2. Cache-Control: s-maxage

s-maxage dành cho shared cache như CDN và reverse proxy cache:

```http
Cache-Control: public, max-age=60, s-maxage=300
```

Trong ví dụ:

- Browser có thể dùng response trong 60 giây.
- Shared cache như CDN hoặc Nginx có thể dùng response trong 300 giây.
- s-maxage có ưu tiên đối với shared cache khi xác định freshness so với max-age.

Điều này cho phép browser làm mới thường xuyên hơn trong khi edge/proxy giảm tải origin lâu hơn. Cần xác nhận CDN và proxy thực tế tôn trọng header theo policy của chúng.

### 3.3. public

public cho biết response có thể được lưu bởi shared cache ngay cả trong một số tình huống mà cache mặc định sẽ hạn chế. Chỉ dùng khi nội dung thực sự được phép chia sẻ giữa người dùng.

```http
Cache-Control: public, max-age=60, s-maxage=300
```

Không thêm public chỉ để tăng HIT ratio cho response có dữ liệu tài khoản, cookie hoặc quyền truy cập riêng.

### 3.4. private

private chỉ cho phép private cache như browser lưu response; shared cache không được lưu response đó theo HTTP caching semantics.

```http
Cache-Control: private, max-age=60
```

Ví dụ response profile cá nhân có thể được browser lưu theo policy thích hợp nhưng không được CDN/Nginx shared cache dùng chung.

Nếu dữ liệu nhạy cảm không nên tồn tại trong cache client, private chưa đủ; cân nhắc no-store.

### 3.5. no-cache

no-cache **không có nghĩa là không được lưu**. Nó cho phép cache giữ response nhưng phải revalidate với origin trước khi dùng lại response đó.

```http
Cache-Control: no-cache
```

Ví dụ HTML cần kiểm tra phiên bản mới mỗi lần truy cập. Browser có thể lưu body và dùng ETag để hỏi server xem có thay đổi hay không.

### 3.6. no-store

no-store yêu cầu cache không lưu response:

```http
Cache-Control: no-store
```

Dùng cho nội dung mà policy yêu cầu không lưu trong cache, ví dụ một số response chứa dữ liệu nhạy cảm. Đây là directive mạnh hơn no-cache về việc lưu trữ.

no-store không tự xóa các bản đã được lưu trước đó; cần có kế hoạch xử lý dữ liệu cache cũ nếu policy thay đổi.

### 3.7. must-revalidate

must-revalidate yêu cầu cache phải revalidate khi response đã stale trước khi dùng lại, thay vì tự ý dùng bản cũ khi không liên hệ được origin.

```http
Cache-Control: public, max-age=60, must-revalidate
```

Chỉ dùng khi việc phục vụ stale response không phù hợp với nghiệp vụ. Nếu hệ thống cần chịu lỗi origin bằng stale data, phải cân nhắc policy khác và hiểu directive tương tác với proxy/CDN.

### 3.8. immutable

immutable cho biết nội dung không thay đổi trong thời gian freshness đã khai báo:

```http
Cache-Control: public, max-age=31536000, immutable
```

Phù hợp với asset có content hash trong URL, ví dụ app.8a31f2c.css. Khi nội dung đổi, build tạo URL mới.

Không dùng immutable cho app.js nếu deploy có thể ghi đè nội dung tại cùng URL.

### 3.9. stale-while-revalidate và stale-if-error

Một số cache hỗ trợ directive:

```http
Cache-Control: public, max-age=60, stale-while-revalidate=30, stale-if-error=300
```

- stale-while-revalidate=30: cache có thể trả response stale trong cửa sổ 30 giây trong lúc làm mới ở nền.
- stale-if-error=300: cache có thể trả bản stale trong một số tình huống lỗi origin trong tối đa 300 giây.

Mức hỗ trợ phụ thuộc cache implementation và policy. Đừng giả định mọi browser, CDN hoặc reverse proxy hỗ trợ giống nhau.

### 3.10. Expires

Expires là header ngày/giờ tuyệt đối cho freshness:

```http
Expires: Wed, 10 Dec 2026 10:00:00 GMT
```

Cache-Control: max-age thường được ưu tiên hơn Expires khi cả hai cùng xuất hiện và cache hiểu HTTP caching semantics.

Trong Nginx có thể tạo các header này bằng chỉ thị expires, nhưng cần tránh tạo nhiều Cache-Control header mâu thuẫn với header từ upstream.

## 4. Validator và revalidation

### 4.1. ETag

ETag là validator định danh phiên bản representation:

```http
HTTP/1.1 200 OK
ETag: "catalog-v42"
Cache-Control: public, max-age=0, must-revalidate
```

Khi cache muốn kiểm tra response có thay đổi không, nó gửi:

```http
If-None-Match: "catalog-v42"
```

Nếu representation vẫn tương ứng ETag đó, origin trả 304 Not Modified. Nếu đã đổi, origin trả 200 với body mới và ETag mới.

ETag có thể là strong hoặc weak validator. Strong ETag thường dùng so sánh representation byte-level; weak ETag bắt đầu bằng W/ và biểu thị tương đương theo semantics yếu hơn.

### 4.2. Last-Modified

Origin có thể trả:

```http
Last-Modified: Tue, 09 Dec 2026 08:30:00 GMT
```

Cache revalidate bằng:

```http
If-Modified-Since: Tue, 09 Dec 2026 08:30:00 GMT
```

Nếu tài nguyên chưa thay đổi từ thời điểm đó, origin trả 304.

Last-Modified có độ phân giải và semantics dựa trên thời gian; ETag thường chính xác hơn khi nội dung có thể thay đổi nhiều lần trong một giây hoặc timestamp không phản ánh đầy đủ version.

### 4.3. 304 Not Modified không phải cache miss thông thường

304 báo rằng representation đã lưu vẫn hợp lệ. Cache giữ body cũ và cập nhật metadata cần thiết theo response mới.

```text
Cache đã có body + ETag
        |
        v
Gửi conditional request
        |
        +---- 304 ----> giữ body đã lưu, làm mới metadata
        |
        +---- 200 ----> thay body và validator
```

Revalidation tiết kiệm băng thông so với tải lại toàn bộ body, nhưng vẫn tạo request tới origin. Nó khác cache HIT hoàn toàn không cần gọi upstream.

### 4.4. Vary

Vary chỉ ra request headers nào ảnh hưởng tới representation:

```http
Vary: Accept-Language
```

Nếu origin trả nội dung tiếng Việt cho Accept-Language: vi và tiếng Anh cho Accept-Language: en, cache cần tách hai biến thể.

```text
GET /guide + Accept-Language: vi -> response tiếng Việt
GET /guide + Accept-Language: en -> response tiếng Anh
```

Nếu cache bỏ qua header được nêu trong Vary, nó có thể trả sai ngôn ngữ hoặc representation. Không dùng Vary quá rộng như toàn bộ Cookie nếu không cần thiết, vì có thể làm giảm cache hit đáng kể.

### 4.5. Query string và cache key

Hai URI sau có thể biểu thị dữ liệu khác nhau:

```text
/products?page=1
/products?page=2
```

Cache key phải phân biệt chúng nếu query parameter ảnh hưởng nội dung. Mặc định cache key Nginx proxy cache thường gồm scheme, proxy host và request URI. Nếu tự viết key, phải giữ các thành phần cần thiết.

Cũng cần quyết định liệu query parameter tracking như utm_source có nên tạo biến thể cache riêng hay được chuẩn hóa/bỏ qua. Chỉ bỏ query parameter khi chắc chắn nó không ảnh hưởng representation hoặc authorization.

## 5. Cache key và an toàn dữ liệu

### 5.1. Cache key quyết định response nào được dùng chung

Một cache key là định danh của representation được lưu. Nếu hai request có cùng key, cache có thể coi chúng là cùng một nội dung.

Ví dụ key:

```nginx
proxy_cache_key "$scheme$host$request_uri";
```

Key này gồm scheme HTTP/HTTPS, host request mà Nginx nhận và URI request cùng query string.

Dùng $host có thể giúp tách cache theo virtual host khi nhiều domain dùng chung upstream. Nginx default key thường dùng $scheme$proxy_host$request_uri; chọn key tùy kiến trúc và bảo đảm không gộp hai virtual host có nội dung khác nhau.

### 5.2. Thiếu tenant hoặc ngôn ngữ trong key

Nếu response được tạo theo tenant hoặc header, nhưng cache key không phân biệt, có nguy cơ cross-tenant data leak.

Ví dụ:

```text
GET /dashboard
X-Tenant: tenant-A

GET /dashboard
X-Tenant: tenant-B
```

Nếu backend trả dashboard khác nhau nhưng proxy cache chỉ key theo URL, request tenant-B có thể nhận response tenant-A.

Giải pháp có thể là:

- Không cache response theo tenant ở shared proxy.
- Đưa tenant ID đã xác thực và chuẩn hóa vào cache key.
- Dùng URL/path có tenant segment nếu thiết kế cho phép.
- Dùng Vary cho header thực sự ảnh hưởng representation và cache hỗ trợ đúng.
- Đảm bảo không tin header tenant tùy ý do client tự gửi.

### 5.3. Cookie và Authorization

Response có Cookie hoặc phụ thuộc Authorization cần được xem xét kỹ.

Các nguyên tắc:

- Không cache response cá nhân trong shared cache nếu chưa có thiết kế phân vùng an toàn.
- Dùng private hoặc no-store cho response phù hợp.
- Bypass cache khi request có Authorization nếu policy không cho phép shared caching.
- Dùng proxy_no_cache để ngăn lưu response có dữ liệu riêng.
- Không thêm cookie/token vào cache key một cách tùy tiện: key có thể chứa dữ liệu nhạy cảm và tạo quá nhiều biến thể.
- Không dùng proxy_ignore_headers để bỏ qua Set-Cookie hoặc Cache-Control mà không hiểu rủi ro.

Nginx mặc định không cache response có Set-Cookie và tôn trọng các header điều khiển cache như Cache-Control, Expires, X-Accel-Expires, trừ khi cấu hình bỏ qua các header tương ứng. Không phá cơ chế bảo vệ mặc định chỉ để tăng HIT ratio.

### 5.4. Cache poisoning

Cache poisoning xảy ra khi request input ảnh hưởng response nhưng không được phản ánh trong cache key, hoặc attacker có thể điều khiển header/host/query mà cache không phân vùng đúng.

Ví dụ backend phản hồi nội dung dựa trên X-Forwarded-Host, nhưng cache key chỉ gồm một host cố định. Nếu header này có thể bị client giả mạo, response độc hại có thể được lưu và phục vụ cho người khác.

Cách phòng tránh:

- Chỉ tin proxy headers từ nguồn đã xác thực.
- Chuẩn hóa Host và forwarded headers tại gateway.
- Cache key phải bao gồm mọi chiều dữ liệu ảnh hưởng representation.
- Không cache response có header/metadata không kiểm soát.
- Kiểm thử các biến thể header, query và cookie trước khi bật shared cache.

## 6. Nginx proxy cache: các thành phần chính

### 6.1. proxy_cache_path

proxy_cache_path khai báo vùng cache và đặt ở http context:

```nginx
http {
    proxy_cache_path /var/cache/nginx/api
        levels=1:2
        keys_zone=api_cache:100m
        max_size=5g
        inactive=60m
        use_temp_path=off;
}
```

Các tham số:

- /var/cache/nginx/api: thư mục lưu cache file.
- levels=1:2: cấu trúc thư mục con theo ký tự hash để tránh dồn quá nhiều file vào một thư mục.
- keys_zone=api_cache:100m: vùng shared memory chứa key và metadata cache.
- max_size=5g: giới hạn dung lượng cache trên disk theo cơ chế quản lý cache.
- inactive=60m: entry không được truy cập trong 60 phút có thể bị loại bỏ dù chưa hết freshness.
- use_temp_path=off: ghi file tạm vào cùng filesystem với cache path, tránh copy giữa các filesystem trong một số cấu hình.

keys_zone là dung lượng metadata trong shared memory, không phải dung lượng body cache. max_size là giới hạn disk cache; cache manager có thể dọn file cũ khi vượt ngưỡng.

Thư mục cache phải được Nginx worker/cache manager truy cập với quyền phù hợp. Đảm bảo filesystem có đủ dung lượng và inode.

### 6.2. proxy_cache

Bật cache zone trong location:

```nginx
location /api/public/ {
    proxy_pass http://api_backend;
    proxy_cache api_cache;
}
```

proxy_cache api_cache liên kết request với cache zone đã khai báo. Cấu hình thực tế còn cần cache key, thời hạn, điều kiện bypass và chính sách response.

### 6.3. proxy_cache_key

Ví dụ:

```nginx
proxy_cache_key "$scheme$host$request_uri";
```

Không dùng một key quá ngắn như chỉ $uri nếu query string hoặc host làm thay đổi response.

Nếu backend phục vụ đa ngôn ngữ dựa trên Accept-Language, phải bảo đảm Vary được xử lý đúng hoặc thêm chiều đã chuẩn hóa vào key. Chỉ thêm chiều dữ liệu thực sự cần thiết để tránh tạo quá nhiều cache variants.

### 6.4. proxy_cache_valid

Thiết lập thời gian cache theo status code:

```nginx
proxy_cache_valid 200 10m;
proxy_cache_valid 301 302 1h;
proxy_cache_valid 404 1m;
```

Nếu upstream không chỉ định thời hạn cache qua các header liên quan, proxy_cache_valid cung cấp thời hạn cho status tương ứng.

Các header từ upstream như X-Accel-Expires, Expires, Cache-Control và Set-Cookie có thể ảnh hưởng hoặc ngăn cache theo semantics Nginx. proxy_cache_valid không nên được xem là lệnh ghi đè mọi policy của origin.

Có thể dùng proxy_cache_valid any 1m nhưng không nên cache mọi status một cách tùy tiện. Cần chọn rõ status có thể dùng lại và thời hạn phù hợp.

### 6.5. proxy_cache_methods

Nginx mặc định cache GET và HEAD. Có thể khai báo rõ:

```nginx
proxy_cache_methods GET HEAD;
```

Không cache POST chỉ vì muốn giảm tải. POST thường mang body hoặc tạo side effect; muốn cache phải có semantics riêng, key bao gồm payload phù hợp và bảo đảm an toàn khi dùng chung.

### 6.6. proxy_cache_min_uses

Chỉ cache response sau số lần request tối thiểu:

```nginx
proxy_cache_min_uses 2;
```

Có thể giảm việc lưu những URL chỉ được truy cập một lần. Giá trị này cần cân nhắc theo workload; nó không thay thế TTL hoặc cache key.

## 7. Bypass, không lưu và khóa cache

### 7.1. proxy_cache_bypass

proxy_cache_bypass ngăn Nginx **đọc và trả** response từ cache khi điều kiện đúng:

```nginx
proxy_cache_bypass $http_authorization;
```

Request có Authorization sẽ bỏ qua cache và được chuyển tới upstream.

### 7.2. proxy_no_cache

proxy_no_cache ngăn Nginx **lưu response nhận được** vào cache khi điều kiện đúng:

```nginx
proxy_no_cache $http_authorization;
```

Hai chỉ thị có vai trò khác nhau:

| Chỉ thị | Hành vi |
| --- | --- |
| proxy_cache_bypass | Không dùng response đã cache cho request này |
| proxy_no_cache | Không lưu response upstream của request này |

Với dữ liệu cá nhân, thường cần cân nhắc cả hai. Nếu chỉ bypass mà vẫn lưu response upstream, response có thể trở thành cache entry dùng cho request sau.

Ví dụ:

```nginx
proxy_cache_bypass $http_authorization $http_cookie;
proxy_no_cache $http_authorization $http_cookie;
```

Đây là policy bảo thủ: request có Authorization hoặc Cookie bỏ qua shared cache và response không được lưu. Nếu website dùng cookie cho mọi người dùng, policy này có thể làm giảm cache hit đáng kể; hãy tách rõ route public và private thay vì bật cache đại trà.

### 7.3. proxy_cache_lock

Khi nhiều request đồng thời cùng gặp cache miss cho một key, chúng có thể cùng gọi upstream, gây cache stampede. proxy_cache_lock on cho phép một request điền cache entry, các request khác chờ kết quả thay vì cùng tạo nhiều upstream request:

```nginx
proxy_cache_lock on;
proxy_cache_lock_timeout 5s;
proxy_cache_lock_age 10s;
```

Các giới hạn này điều khiển thời gian chờ lock và thời điểm một request khác có thể được phép tạo cache entry nếu request giữ lock quá lâu. Giá trị cần điều chỉnh theo latency upstream.

Cache lock giảm request trùng trong một cache node/zone, nhưng không giải quyết mọi stampede xuyên nhiều CDN edge hoặc nhiều proxy node độc lập.

### 7.4. proxy_cache_revalidate

Bật conditional revalidation khi cache entry đã stale:

```nginx
proxy_cache_revalidate on;
```

Nginx có thể dùng If-Modified-Since hoặc If-None-Match dựa trên metadata đã lưu để hỏi upstream. Nếu upstream trả 304, Nginx giữ body cache và cập nhật metadata.

Revalidation giảm băng thông nhưng vẫn cần gọi origin. Backend cần phát ETag hoặc Last-Modified đúng.

### 7.5. proxy_cache_background_update

Có thể làm mới entry ở nền khi đang dùng stale response:

```nginx
proxy_cache_background_update on;
proxy_cache_use_stale updating error timeout http_500 http_502 http_503 http_504;
```

Khi cache entry đang stale và một request bắt đầu cập nhật, Nginx có thể trả bản stale trong khi cập nhật chạy nền theo cấu hình. Phải đánh giá mức chấp nhận dữ liệu cũ và trạng thái lỗi.

### 7.6. proxy_cache_use_stale

Ví dụ:

```nginx
proxy_cache_use_stale
    error timeout updating
    http_500 http_502 http_503 http_504;
```

Nginx có thể dùng response stale trong các điều kiện được khai báo. Điều này tăng khả năng phục vụ khi upstream lỗi, nhưng có thể trả dữ liệu cũ.

Không dùng stale cho dữ liệu cần độ mới nghiêm ngặt như quyền truy cập, trạng thái thanh toán hoặc thông tin tồn kho có hậu quả nghiệp vụ cao, trừ khi đã định nghĩa rõ mức stale được phép.

## 8. TTL và invalidation

### 8.1. TTL là giới hạn freshness, không phải cam kết xóa đúng thời điểm

TTL quyết định thời gian response được xem là fresh. Sau khi hết TTL, cache có thể revalidate hoặc fetch lại khi có request mới.

Entry có thể tồn tại trên disk sau khi stale, nhưng không có nghĩa nó luôn được phép trả như fresh. inactive trong proxy_cache_path là thời gian không được truy cập trước khi entry bị loại; nó khác TTL freshness.

### 8.2. Versioned URL

Với static asset, cách invalidation đơn giản và đáng tin cậy là thay URL khi nội dung đổi:

```text
/assets/app.a81d02.css
/assets/app.b904ef.css
```

Có thể cache dài với immutable. HTML cần được làm mới đủ nhanh để trỏ tới URL mới.

Versioned URL tránh phải purge từng file cũ và giảm nguy cơ client giữ bản cũ tại cùng một URL.

### 8.3. Purge CDN và proxy cache

Khi nội dung cần thay đổi ngay:

- CDN thường có API hoặc dashboard purge theo URL, prefix hoặc tag tùy nhà cung cấp.
- Nginx Open Source không có một cơ chế purge cache tổng quát được bật mặc định trong mọi bản cài.
- Một số tính năng purge thuộc NGINX Plus hoặc module bổ sung; phải kiểm tra module và phiên bản.
- Có thể dùng URL versioning hoặc cache key version để chuyển sang entry mới mà không cần xóa file cache đang hoạt động.

Không xóa thủ công toàn bộ cache directory trong khi Nginx đang chạy như một cách purge mặc định; thao tác đó có thể gây I/O lớn, race với cache manager và làm cache miss hàng loạt.

### 8.4. Application cache invalidation

Application cache có thể invalidation theo:

- TTL.
- Xóa key khi entity thay đổi.
- Version trong key.
- Event phát ra sau transaction.
- Cache tag hoặc dependency graph.
- Refresh nền theo lịch.

Ví dụ khi product 42 thay đổi, ứng dụng cần cập nhật hoặc xóa product:42, danh sách category liên quan và mọi derived cache phụ thuộc dữ liệu đó. Xóa một key mà quên các derived key vẫn có thể để lại dữ liệu cũ.

### 8.5. Cache consistency

Không có một chiến lược invalidation phù hợp mọi dữ liệu:

| Dữ liệu | Chiến lược thường cân nhắc |
| --- | --- |
| Asset có content hash | TTL dài, immutable |
| Trang giới thiệu công khai | TTL vừa phải, stale nếu chấp nhận |
| Danh mục sản phẩm | TTL ngắn/vừa, purge theo sự kiện |
| Giá hoặc tồn kho | TTL ngắn, revalidation hoặc không shared-cache tùy nghiệp vụ |
| Hồ sơ người dùng | Private/browser hoặc app cache theo user; không shared-cache công khai |
| Quyền truy cập/session | Không dựa vào cache public; cần freshness nghiêm ngặt |
| Kết quả báo cáo lớn | App cache theo tham số và quyền, version/invalidation rõ |

## 9. Application cache: các pattern phổ biến

### 9.1. Cache-aside

Ứng dụng kiểm tra cache trước; miss thì đọc nguồn, ghi cache rồi trả kết quả:

```text
Application
    |
    v
Cache GET
    |
    +--- HIT ---> return
    |
    +--- MISS
            |
            v
         Database
            |
            v
         Cache SET
            |
            v
          return
```

Ưu điểm là đơn giản và chỉ cache dữ liệu thực sự được truy cập. Nhược điểm là nhiều request cùng miss có thể truy vấn database đồng thời; cần single-flight/lock hoặc TTL jitter khi tải cao.

### 9.2. Read-through

Ứng dụng đọc qua một cache abstraction. Cache tự lấy dữ liệu từ nguồn khi miss. Pattern này gom logic load vào cache layer nhưng cần hiểu rõ retry, error và invalidation của thư viện.

### 9.3. Write-through

Khi ghi, ứng dụng cập nhật cache và nguồn dữ liệu theo một quy trình đồng bộ. Điều này giúp cache mới ngay sau write nếu thao tác thành công, nhưng cần xử lý consistency khi một bước thành công và bước kia lỗi.

### 9.4. Write-behind / write-back

Ứng dụng ghi vào cache trước, rồi đồng bộ xuống nguồn sau. Pattern này giảm độ trễ write nhưng tăng rủi ro mất dữ liệu nếu cache hoặc worker gặp sự cố trước khi flush. Chỉ dùng khi có durability, queue và recovery phù hợp.

### 9.5. TTL jitter

Nếu hàng nghìn key được tạo cùng lúc với TTL đúng 300 giây, chúng có thể hết hạn gần như cùng lúc. Thêm jitter ngẫu nhiên giúp phân tán thời điểm refresh:

```text
TTL thực tế = TTL cơ sở + jitter ngẫu nhiên
Ví dụ: 300s + random(0..60s)
```

Jitter giúp giảm expiration stampede nhưng không thay thế cache lock hoặc giới hạn tải.

### 9.6. Negative caching

Có thể cache kết quả không tồn tại trong một thời gian ngắn, ví dụ 404 cho slug không có. Điều này giảm truy vấn lặp cho key không tồn tại, nhưng TTL cần ngắn và phải invalidation khi tài nguyên mới được tạo.

Không cache 404 quá lâu nếu dữ liệu có thể được tạo ngay sau request đầu.

## 10. Cache stampede, stale data và các rủi ro

### 10.1. Cache stampede

Một key phổ biến hết hạn, hàng trăm request cùng lúc thấy miss và gọi database/backend. Backend có thể quá tải đúng thời điểm cache cần làm mới.

Cách giảm:

- Nginx proxy_cache_lock.
- Single-flight trong application cache.
- TTL jitter.
- Refresh trước khi hết hạn.
- Giới hạn concurrency và queue.
- Dùng stale-while-revalidate nếu nghiệp vụ chấp nhận.

### 10.2. Thundering herd xuyên nhiều tầng

Một CDN purge toàn bộ, Nginx cache bị xóa hoặc deploy thay đổi cache key có thể khiến nhiều edge/proxy cùng miss và dồn tải vào origin.

Kế hoạch rollout nên:

- Purge có phạm vi và theo đợt nếu provider hỗ trợ.
- Warm các URL nóng có kiểm soát.
- Dùng cache lock tại từng proxy.
- Giới hạn request tới origin.
- Theo dõi upstream request rate và latency.
- Có stale policy nếu dữ liệu cho phép.

### 10.3. Stale data

Stale response không nhất thiết là lỗi. Nó là trade-off giữa freshness, latency và availability.

Trước khi bật stale serving, trả lời:

- Dữ liệu được phép cũ tối đa bao lâu?
- Nếu origin lỗi, có được trả dữ liệu cũ không?
- Dữ liệu có ảnh hưởng quyền, tiền hoặc trạng thái giao dịch không?
- Client có hiển thị thời điểm cập nhật hay không?
- Khi origin phục hồi, cache làm mới thế nào?

### 10.4. Cache key collision và data leak

Nếu key không chứa tenant, language, host hoặc variation cần thiết, response có thể bị dùng chung sai đối tượng.

Không cache response authenticated trong shared cache nếu chưa có thiết kế key và authorization được kiểm chứng. Không dùng một proxy_ignore_headers rộng để ép cache những response mà upstream đã đánh dấu private/no-store.

### 10.5. Cache fragmentation

Nếu key chứa mọi query parameter tracking, cookie hoặc header không cần thiết, cùng một nội dung có thể tạo hàng nghìn entry gần giống nhau.

Chuẩn hóa key chỉ khi biết chính xác tham số nào không ảnh hưởng response. Không bỏ tham số có ý nghĩa nghiệp vụ, locale, tenant hoặc quyền truy cập.

## 11. Cấu hình Nginx proxy cache mẫu

Ví dụ dưới đây cache nội dung public từ một HTTP upstream:

```nginx
http {
    proxy_cache_path /var/cache/nginx/public
        levels=1:2
        keys_zone=public_cache:50m
        max_size=2g
        inactive=30m
        use_temp_path=off;

    upstream web_backend {
        server 127.0.0.1:3201;
    }

    server {
        listen 8080;
        server_name cache.lab.test;

        location / {
            proxy_pass http://web_backend;

            proxy_http_version 1.1;
            proxy_set_header Host $host;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;

            proxy_cache public_cache;
            proxy_cache_key "$scheme$host$request_uri";
            proxy_cache_methods GET HEAD;
            proxy_cache_valid 200 10s;
            proxy_cache_valid 404 2s;

            proxy_cache_bypass $http_authorization $http_cookie;
            proxy_no_cache $http_authorization $http_cookie;

            proxy_cache_lock on;
            proxy_cache_revalidate on;

            add_header X-Cache-Status $upstream_cache_status always;
        }
    }
}
```

Đây là cấu hình minh họa. Nếu file được include bên trong khối http đã tồn tại, không thêm khối http lồng nhau. Trong thực tế, route public và private nên được tách rõ thay vì bypass mọi cookie nếu phần lớn website sử dụng cookie vô hại.

### 11.1. Hiểu cache key

$scheme$host$request_uri tách HTTP/HTTPS, hostname và URI đầy đủ gồm query string. Nếu backend trả nội dung theo header như Accept-Language, phải bảo đảm Vary được xử lý đúng hoặc thêm chiều đã chuẩn hóa vào key.

### 11.2. Hiểu cache validity

proxy_cache_valid 200 10s là thời hạn dự phòng theo status khi upstream không đưa ra freshness policy phù hợp. Nếu upstream trả Cache-Control, Expires hoặc X-Accel-Expires, Nginx sử dụng metadata đó theo quy tắc của module.

Response có Set-Cookie, Cache-Control: private, no-cache, no-store hoặc X-Accel-Expires: 0 thường không được cache theo mặc định. Không bỏ qua các header này nếu chưa đánh giá quyền riêng tư và semantics.

### 11.3. Route private

Có thể tách route riêng:

```nginx
location /account/ {
    proxy_pass http://web_backend;

    proxy_cache off;
    proxy_set_header Host $host;
}
```

Backend nên trả Cache-Control phù hợp, ví dụ private, no-store cho dữ liệu nhạy cảm. proxy_cache off tắt proxy cache ở location đó; browser/CDN vẫn cần policy header phù hợp.

### 11.4. Stale policy cho nội dung public

Nếu nội dung được phép cũ trong thời gian ngắn khi backend lỗi:

```nginx
location /catalog/ {
    proxy_pass http://web_backend;

    proxy_cache public_cache;
    proxy_cache_valid 200 30s;

    proxy_cache_use_stale
        error timeout updating
        http_500 http_502 http_503 http_504;

    proxy_cache_background_update on;
    proxy_cache_lock on;

    add_header X-Cache-Status $upstream_cache_status always;
}
```

Chỉ bật stale cho route có semantics cho phép. Không áp dụng policy này cho endpoint quyền truy cập hoặc thao tác giao dịch.

## 12. Đọc cache status và xác định tầng HIT

### 12.1. Nginx $upstream_cache_status

Có thể thêm:

```nginx
add_header X-Cache-Status $upstream_cache_status always;
```

Các giá trị thường gặp:

| Status | Ý nghĩa |
| --- | --- |
| MISS | Không có entry phù hợp; request lấy response từ upstream |
| HIT | Response được trả từ cache |
| BYPASS | Request bỏ qua cache theo điều kiện cấu hình |
| EXPIRED | Entry hết freshness và cần lấy/revalidate |
| STALE | Nginx trả entry stale theo policy |
| UPDATING | Trả stale trong lúc entry được cập nhật nền |
| REVALIDATED | Entry được xác nhận còn hợp lệ bằng revalidation |

Giá trị chính xác có thể phụ thuộc luồng xử lý, retry và phiên bản. Nếu nhiều upstream attempt, cần đọc cả access log và error log.

### 12.2. Ghi timing và cache status

Ví dụ access log:

```nginx
log_format cache_trace
    'request="$request" status=$status '
    'cache="$upstream_cache_status" '
    'request_time=$request_time '
    'upstream_addr="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'upstream_time="$upstream_response_time"';

access_log /var/log/nginx/cache-access.log cache_trace;
```

Đặt log_format trong http context. $upstream_cache_status cho biết quyết định cache của Nginx; upstream_addr, upstream_status và upstream_response_time giúp xác định có gọi backend và mất bao lâu.

Một số request HIT không có upstream timing vì không tạo upstream request. Khi phân tích cần phân biệt giá trị trống với lỗi.

### 12.3. Browser HIT không đồng nghĩa Nginx HIT

Đường đi có thể dừng ở bất kỳ tầng nào:

```text
Browser HIT
    -> không gửi request tới CDN/Nginx

Browser MISS, CDN HIT
    -> CDN trả response, origin không nhận request

Browser MISS, CDN MISS, Nginx HIT
    -> Nginx trả response, application không nhận request

Tất cả MISS
    -> request đi tới application; app cache có thể HIT hoặc MISS
```

Header X-Cache-Status do Nginx thêm chỉ phản ánh Nginx cache khi request thực sự tới Nginx. Nếu browser hoặc CDN đã HIT, header đó có thể không xuất hiện trong response được trả cho client.

### 12.4. Age và CDN cache status

CDN có thể trả Age để biểu thị thời gian response đã ở trong shared cache, cùng header riêng như X-Cache, CF-Cache-Status hoặc tên khác tùy nhà cung cấp.

Không có một header CDN cache status chuẩn duy nhất cho mọi dịch vụ. Đọc tài liệu provider và đối chiếu analytics/dashboard của CDN.

## 13. Lab: Nginx cache trước backend Node.js

Lab mô phỏng Nginx proxy cache. Nó giúp quan sát MISS, HIT, response private và biến thể theo ngôn ngữ. Lab không triển khai CDN thật; CDN được mô phỏng trong phần giải thích kiến trúc.

### 13.1. Sơ đồ và cổng

```text
curl / browser
     |
     v
NGINX 127.0.0.1:18081
     |
     | proxy_cache
     v
Node.js backend 127.0.0.1:3201
```

Tất cả listener chỉ bind loopback. Không mở các cổng lab ra mạng ngoài.

| Thành phần | Địa chỉ |
| --- | --- |
| Nginx | 127.0.0.1:18081 |
| Backend Node.js | 127.0.0.1:3201 |
| Host test | cache.lab.test |
| Cache directory | /var/cache/nginx/cache-lab |

### 13.2. Tạo backend Node.js

Tạo file app.js trong thư mục lab:

```javascript
const http = require("node:http");

let publicCounter = 0;
let privateCounter = 0;
let revalidateCounter = 0;

const server = http.createServer((req, res) => {
  const url = new URL(req.url, "http://127.0.0.1");

  if (url.pathname === "/public") {
    publicCounter += 1;
    res.writeHead(200, {
      "Content-Type": "application/json",
      "Cache-Control": "public, max-age=5, s-maxage=15",
      "ETag": '"public-v1"'
    });
    res.end(JSON.stringify({
      route: "public",
      backendCount: publicCounter,
      generatedAt: new Date().toISOString()
    }));
    return;
  }

  if (url.pathname === "/private") {
    privateCounter += 1;
    res.writeHead(200, {
      "Content-Type": "application/json",
      "Cache-Control": "private, no-store"
    });
    res.end(JSON.stringify({
      route: "private",
      backendCount: privateCounter,
      generatedAt: new Date().toISOString()
    }));
    return;
  }

  if (url.pathname === "/vary") {
    const language = req.headers["accept-language"] || "unspecified";
    res.writeHead(200, {
      "Content-Type": "text/plain; charset=utf-8",
      "Cache-Control": "public, max-age=30",
      "Vary": "Accept-Language"
    });
    res.end("language=" + language + "\n");
    return;
  }

  if (url.pathname === "/revalidate") {
    revalidateCounter += 1;
    const etag = '"revalidate-v1"';

    res.setHeader("ETag", etag);
    res.setHeader("Cache-Control", "public, max-age=2");

    if (req.headers["if-none-match"] === etag) {
      res.writeHead(304);
      res.end();
      return;
    }

    res.writeHead(200, {
      "Content-Type": "text/plain; charset=utf-8"
    });
    res.end("stable representation; origin checks=" +
      revalidateCounter + "\n");
    return;
  }

  res.writeHead(404, {
    "Content-Type": "text/plain",
    "Cache-Control": "no-store"
  });
  res.end("not found\n");
});

server.listen(3201, "127.0.0.1", () => {
  console.log("cache lab backend listening on 127.0.0.1:3201");
});
```

Chạy:

```bash
node app.js
```

Kiểm tra backend trực tiếp:

```bash
curl --noproxy '*' -i http://127.0.0.1:3201/public
```

Kỳ vọng HTTP 200 và Cache-Control: public, max-age=5, s-maxage=15.

### 13.3. Tạo cache directory

Trên Linux:

```bash
sudo mkdir -p /var/cache/nginx/cache-lab
```

Đảm bảo user chạy Nginx có quyền ghi vào directory và filesystem còn dung lượng. User/group khác nhau tùy bản cài; kiểm tra process worker trước khi cấp quyền.

Không dùng quyền 777. Chỉ cấp quyền cần thiết cho user/group Nginx.

### 13.4. Cấu hình Nginx

Tạo file được include trong http context, ví dụ cache-lab.conf:

```nginx
proxy_cache_path /var/cache/nginx/cache-lab
    levels=1:2
    keys_zone=lab_cache:10m
    max_size=100m
    inactive=10m
    use_temp_path=off;

upstream cache_lab_backend {
    server 127.0.0.1:3201;
}

server {
    listen 127.0.0.1:18081;
    server_name cache.lab.test;

    location = /private {
        proxy_pass http://cache_lab_backend;

        proxy_cache off;
        proxy_set_header Host $host;
        add_header X-Cache-Status $upstream_cache_status always;
    }

    location / {
        proxy_pass http://cache_lab_backend;

        proxy_http_version 1.1;
        proxy_set_header Host $host;

        proxy_cache lab_cache;
        proxy_cache_key "$scheme$host$request_uri";
        proxy_cache_methods GET HEAD;
        proxy_cache_revalidate on;
        proxy_cache_lock on;

        proxy_cache_valid 200 10s;
        proxy_cache_valid 404 2s;

        proxy_cache_bypass $http_authorization;
        proxy_no_cache $http_authorization;

        add_header X-Cache-Status $upstream_cache_status always;
    }
}
```

Backend tự trả Cache-Control cho từng endpoint. Response /public có max-age=5 và s-maxage=15; shared proxy cache có thể dùng s-maxage theo semantics. Response /private có private, no-store và route cũng tắt Nginx cache rõ ràng.

Nếu file đã được include trong khối http, không bọc thêm http {}. proxy_cache_path phải nằm trong http context, không nằm bên trong server hoặc location.

### 13.5. Kiểm tra và reload

```bash
sudo nginx -t
sudo nginx -T
sudo systemctl reload nginx
sudo ss -lntp
```

Nếu hệ thống không dùng systemd, dùng cách reload phù hợp. Chỉ reload sau khi nginx -t thành công.

### 13.6. Thử cache public lần đầu

```bash
curl --noproxy '*' -i \
  --resolve 'cache.lab.test:18081:127.0.0.1' \
  http://cache.lab.test:18081/public
```

Kỳ vọng header X-Cache-Status: MISS và body có backendCount.

Gọi lại ngay:

```bash
curl --noproxy '*' -i \
  --resolve 'cache.lab.test:18081:127.0.0.1' \
  http://cache.lab.test:18081/public
```

Kỳ vọng HIT; body giữ backendCount cũ vì Nginx trả response đã lưu. Backend không cần xử lý request thứ hai.

### 13.7. Thử cache hết hạn

Đợi lâu hơn 15 giây để vượt qua s-maxage=15 của shared cache rồi gọi lại. max-age=5 chỉ là freshness lifetime dành cho private cache như browser; Nginx proxy cache là shared cache nên dùng s-maxage khi header này có mặt:

```bash
sleep 16
curl --noproxy '*' -i \
  --resolve 'cache.lab.test:18081:127.0.0.1' \
  http://cache.lab.test:18081/public
```

Entry đã hết freshness theo s-maxage=15 của response. Nginx có thể lấy response mới từ upstream và log EXPIRED hoặc trạng thái liên quan theo luồng xử lý. Gọi lại ngay để quan sát HIT mới.

Trong môi trường có s-maxage, thời hạn shared cache có thể khác browser max-age. Đối chiếu header và $upstream_cache_status để xác nhận hành vi trên phiên bản đang chạy.

### 13.8. Thử private response

Gọi hai lần:

```bash
curl --noproxy '*' -i \
  --resolve 'cache.lab.test:18081:127.0.0.1' \
  http://cache.lab.test:18081/private

curl --noproxy '*' -i \
  --resolve 'cache.lab.test:18081:127.0.0.1' \
  http://cache.lab.test:18081/private
```

Kỳ vọng backendCount tăng ở mỗi lần gọi vì route không dùng Nginx proxy cache và response có private, no-store.

Đây là phép thử để phân biệt route cache public với route private. Trong production, phải kiểm tra cả CDN và browser policy; proxy_cache off chỉ điều khiển Nginx proxy cache.

### 13.9. Thử Vary theo ngôn ngữ

Gọi bằng hai header:

```bash
curl --noproxy '*' -i \
  -H 'Accept-Language: vi' \
  --resolve 'cache.lab.test:18081:127.0.0.1' \
  http://cache.lab.test:18081/vary

curl --noproxy '*' -i \
  -H 'Accept-Language: en' \
  --resolve 'cache.lab.test:18081:127.0.0.1' \
  http://cache.lab.test:18081/vary
```

Kỳ vọng body phản ánh đúng header language. Origin trả Vary: Accept-Language; cache cần tách representation theo header này. Gọi lại từng ngôn ngữ để quan sát cache hit của từng variant.

Nếu thay đổi cache key hoặc tắt xử lý Vary ở một tầng, kiểm tra kỹ để tránh trả sai ngôn ngữ.

### 13.10. Thử revalidation bằng ETag

Gọi endpoint:

```bash
curl --noproxy '*' -i \
  --resolve 'cache.lab.test:18081:127.0.0.1' \
  http://cache.lab.test:18081/revalidate
```

Response có ETag và max-age 2 giây. Đợi entry stale:

```bash
sleep 3
curl --noproxy '*' -i \
  --resolve 'cache.lab.test:18081:127.0.0.1' \
  http://cache.lab.test:18081/revalidate
```

Vì proxy_cache_revalidate on, Nginx có thể gửi conditional request với If-None-Match. Backend trả 304 nếu ETag còn khớp. Nginx giữ body cache và cập nhật freshness metadata.

Quan sát log backend để thấy request revalidation; client thường vẫn nhận representation body đầy đủ từ Nginx cache chứ không nhất thiết nhận 304.

### 13.11. Thử bypass bằng Authorization

Gọi endpoint public với Authorization:

```bash
curl --noproxy '*' -i \
  -H 'Authorization: Bearer lab-token' \
  --resolve 'cache.lab.test:18081:127.0.0.1' \
  http://cache.lab.test:18081/public
```

Cấu hình proxy_cache_bypass khiến request có Authorization không đọc entry cache. proxy_no_cache ngăn response của request này được lưu.

Gọi lại không có Authorization để xác nhận cache entry public không bị thay bằng response của request bypass.

### 13.12. Quan sát cache directory và log

```bash
sudo find /var/cache/nginx/cache-lab -type f
sudo tail -n 100 /var/log/nginx/error.log
```

File cache được tổ chức theo hash/levels. Không sửa hoặc xóa file cache đang hoạt động để kiểm tra thủ công. Dùng header cache status và log để quan sát luồng xử lý.

## 14. Chẩn đoán cache miss, dữ liệu cũ và cache leak

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Nginx luôn MISS | Upstream trả no-store, private, Set-Cookie hoặc key thay đổi | Response headers, cache key, cache status |
| Browser vẫn thấy nội dung cũ sau deploy | Browser freshness còn hiệu lực hoặc URL không versioned | DevTools, Cache-Control, ETag, URL |
| CDN HIT nhưng Nginx không có log | CDN trả response tại edge | CDN cache status/Age/analytics |
| Nginx HIT nhưng backend không thấy request | Nginx trả cache entry | $upstream_cache_status, backend access log |
| User A nhận dữ liệu User B | Shared cache key thiếu tenant/user dimension | Cache key, Cookie/Authorization, Vary |
| Ngôn ngữ bị trộn | Vary hoặc cache key không tách Accept-Language | Response Vary và request headers |
| Cache miss đồng loạt sau deploy | Purge rộng, cache key đổi hoặc TTL cùng hết | Origin RPS, cache hit ratio, deploy events |
| Backend tăng tải khi key phổ biến hết hạn | Cache stampede | Upstream RPS, proxy_cache_lock, app single-flight |
| Nginx cache không revalidate | Thiếu ETag/Last-Modified hoặc revalidation tắt | Request conditional headers, proxy_cache_revalidate |
| Response private vẫn bị cache | Rule ignore headers hoặc bypass/no-cache thiếu | proxy_ignore_headers, Set-Cookie, Cache-Control |
| Cache disk vượt dự kiến | max_size, inactive, filesystem hoặc cache manager | Disk usage, cache path, inactive policy |
| 304 nhưng client không có body | Client không có representation tương ứng hoặc validator sai | ETag, request conditional headers, client cache |
| X-Cache-Status không xuất hiện | Request không tới Nginx hoặc add_header scope khác | Browser/CDN cache, location selection, headers |

### 14.1. Quy trình xác định tầng đã HIT

1. Kiểm tra browser DevTools: request có thực sự rời browser không, status có ghi memory/disk cache không.
2. Kiểm tra CDN header và analytics: CDN HIT/MISS/BYPASS, Age và cache key.
3. Kiểm tra Nginx X-Cache-Status hoặc access log.
4. Kiểm tra application log để biết request có tới backend không.
5. Nếu backend được gọi, kiểm tra app cache metrics trước khi kết luận database đã bị truy vấn.

### 14.2. Quy trình điều tra response sai người dùng

1. Xác định URL, host, tenant, user và các request headers ảnh hưởng response.
2. So sánh cache key ở CDN và Nginx.
3. Kiểm tra Vary, Cookie, Authorization và Set-Cookie.
4. Kiểm tra proxy_cache_bypass, proxy_no_cache và mọi proxy_ignore_headers.
5. Tắt shared cache cho route nhạy cảm cho tới khi phân vùng key được xác minh.
6. Purge entry sai theo cơ chế hỗ trợ của cache provider.
7. Kiểm thử hai user/tenant với cùng URL và xác nhận không nhận chéo response.

Không chỉ xóa cache rồi kết luận lỗi đã hết; phải sửa nguyên nhân cache key/policy để lỗi không tái diễn.

## 15. Checklist thiết kế cache cho một route

Trước khi bật cache, trả lời các câu hỏi:

| Câu hỏi | Quyết định cần có |
| --- | --- |
| Response có giống nhau giữa mọi người dùng không? | Public/shared hay private |
| Method nào được cache? | Thường GET/HEAD |
| Host, query, header, cookie nào làm đổi response? | Cache key và Vary |
| Response có Authorization hoặc Set-Cookie không? | Bypass/no-cache hoặc không shared-cache |
| Freshness bao lâu là chấp nhận được? | max-age/s-maxage/TTL |
| Khi origin lỗi có trả stale không? | stale policy |
| Khi dữ liệu đổi thì invalidation thế nào? | TTL, versioned URL, purge, event |
| Cache miss đồng thời có thể làm backend quá tải không? | Lock, single-flight, warmup |
| Có cần revalidation không? | ETag/Last-Modified |
| Theo dõi cache bằng gì? | HIT ratio, MISS, BYPASS, Age, latency, origin RPS |

Một route chỉ nên được cache sau khi biết response phụ thuộc vào những chiều dữ liệu nào. Nếu chưa xác định được, bắt đầu bằng cache tắt hoặc policy private/no-store và đo trước.

## 16. Những nhầm lẫn thường gặp

| Nhầm lẫn | Thực tế |
| --- | --- |
| no-cache nghĩa là không được lưu | Sai: có thể lưu nhưng phải revalidate trước khi dùng |
| no-store và private giống nhau | Sai: private chặn shared cache; no-store yêu cầu không lưu |
| Browser purge sẽ xóa CDN/Nginx cache | Sai: mỗi tầng có cache store riêng |
| CDN HIT nghĩa backend đã được gọi | Sai: HIT thường tránh gọi origin |
| Nginx proxy_cache_valid luôn ghi đè Cache-Control từ upstream | Sai: upstream cache headers được Nginx tôn trọng theo module semantics |
| proxy_cache_bypass ngăn lưu response | Sai: nó bỏ qua đọc cache; proxy_no_cache ngăn lưu |
| Thêm Cookie vào cache key luôn an toàn | Sai: dễ lộ token trong key/log và tạo cache fragmentation |
| TTL dài luôn tăng hiệu năng mà không có trade-off | Sai: freshness và invalidation có thể sai |
| ETag làm request không đi tới origin | Sai: revalidation vẫn cần request tới origin, thường chỉ tiết kiệm body |
| HTTP 304 là response lỗi | Sai: là kết quả revalidation bình thường |
| Cache stampede chỉ xảy ra trong Redis | Sai: có thể xảy ra ở CDN, Nginx và application cache |
| inactive chính là TTL freshness | Sai: inactive điều khiển entry không được truy cập bao lâu trước khi bị loại |
| Có cache hit nghĩa dữ liệu luôn mới | Sai: freshness và stale policy quyết định độ mới |
| Purge một tầng xóa mọi tầng bên dưới | Sai: mỗi cache layer có invalidation riêng |

## 17. Bài tập thực hành

### Bài 1 — Vẽ đường đi cache

Vẽ Browser → CDN → Nginx proxy cache → Application cache → Database. Mô tả trường hợp browser HIT, CDN HIT, Nginx HIT và tất cả cache MISS. Nêu tầng nào nhận request trong mỗi trường hợp.

### Bài 2 — Đọc Cache-Control

Cho response:

```http
Cache-Control: public, max-age=60, s-maxage=300, stale-while-revalidate=30
ETag: "catalog-v4"
Vary: Accept-Language
```

Giải thích freshness của browser và shared cache, ý nghĩa stale-while-revalidate, vai trò ETag và cách tách biến thể theo ngôn ngữ.

### Bài 3 — Thiết kế cache key

Một API trả danh mục theo host, tenant và ngôn ngữ. Đề xuất cache key và Vary phù hợp. Giải thích hậu quả nếu key chỉ gồm path.

### Bài 4 — Phân biệt bypass và no-cache

Cho request có Authorization và một response chứa dữ liệu cá nhân. Viết cấu hình Nginx dùng proxy_cache_bypass và proxy_no_cache; giải thích vì sao chỉ dùng một trong hai có thể không đủ.

### Bài 5 — Cache stampede

Một URL phổ biến hết hạn cùng lúc với 500 request. Đề xuất cách phối hợp proxy_cache_lock, TTL jitter, background refresh và giới hạn tải origin.

### Bài 6 — Revalidation

Tạo backend trả ETag và Last-Modified. Dùng curl gửi If-None-Match và If-Modified-Since. Quan sát 304 và giải thích tại sao body không cần truyền lại.

### Bài 7 — Cache policy cho từng loại dữ liệu

Đề xuất policy cho asset content-hash, HTML, trang danh mục, giá sản phẩm, hồ sơ người dùng và trạng thái thanh toán. Nêu rõ browser/CDN/Nginx có được cache hay không.

### Bài 8 — Chẩn đoán dữ liệu cũ

Một người dùng vẫn thấy dữ liệu cũ sau khi deploy. Viết quy trình kiểm tra browser cache, CDN cache, Nginx cache và application cache; xác định invalidation ở từng tầng.

### Bài 9 — Kiểm thử Vary và tenant isolation

Dùng hai request cùng URL nhưng khác Accept-Language hoặc tenant header. Kiểm tra cache có trả đúng representation và không lộ dữ liệu giữa tenant.

### Tiêu chí nghiệm thu

- Phân biệt đúng browser, CDN, Nginx proxy và application cache.
- Giải thích đúng max-age, s-maxage, public, private, no-cache, no-store, must-revalidate, immutable và stale directives.
- Hiểu ETag, Last-Modified, conditional request và 304.
- Thiết kế cache key bao phủ host/query/tenant/representation cần thiết.
- Cấu hình được Nginx cache zone, TTL, lock, revalidation và cache status.
- Phân biệt proxy_cache_bypass với proxy_no_cache.
- Không shared-cache response cá nhân hoặc nhạy cảm.
- Giải thích TTL, invalidation, stale data, cache stampede và cache poisoning.
- Dùng curl/log để chứng minh HIT, MISS, BYPASS và revalidation.

## 18. Tài liệu tham khảo chính thức

- [NGINX Proxy Module — proxy_cache_path](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_cache_path): khai báo cache zone và disk cache.
- [NGINX Proxy Module — proxy_cache](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_cache): bật cache trong location.
- [NGINX Proxy Module — proxy_cache_key](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_cache_key): cache key.
- [NGINX Proxy Module — proxy_cache_bypass](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_cache_bypass): bỏ qua cache lookup.
- [NGINX Proxy Module — proxy_no_cache](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_no_cache): ngăn lưu response.
- [NGINX Proxy Module — proxy_cache_use_stale](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_cache_use_stale): phục vụ stale response.
- [NGINX Proxy Module — proxy_cache_revalidate](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_cache_revalidate): revalidation với validator.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): semantics cache HTTP.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): validators, conditional requests và status.
- [MDN — HTTP Caching](https://developer.mozilla.org/en-US/docs/Web/HTTP/Caching): browser và shared cache.
