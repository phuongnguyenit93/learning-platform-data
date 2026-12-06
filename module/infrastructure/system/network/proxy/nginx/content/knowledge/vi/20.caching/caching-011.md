# Tái kiểm tra nội dung bằng proxy_cache_revalidate

Trong module **NETWORK_PROXY_NGINX**, Nginx có thể lưu response từ backend vào proxy cache để giảm độ trễ và số request phải gửi tới ứng dụng. Khi một cache entry hết thời gian freshness, Nginx cần xác định representation đã lưu có còn đúng với nội dung hiện tại ở backend hay không.

Directive **proxy_cache_revalidate on;** bật cơ chế tái kiểm tra cache entry đã hết hạn bằng conditional request. Nginx sử dụng validator đã lưu từ response trước đó để gửi **If-None-Match** và/hoặc **If-Modified-Since** tới upstream:

- Nếu nội dung chưa thay đổi, backend trả **304 Not Modified**. Nginx giữ body đã cache, cập nhật metadata/freshness phù hợp và có thể trả lại body đó cho client.
- Nếu nội dung đã thay đổi, backend trả **200 OK** cùng representation mới. Nginx cập nhật cache entry bằng response mới.
- Nếu backend lỗi hoặc timeout, khả năng dùng response cũ phụ thuộc stale policy riêng.

Cơ chế này phù hợp với nội dung công khai thay đổi định kỳ như catalog, danh sách bài viết, metadata sản phẩm, manifest hoặc tài liệu. Nginx vẫn kiểm tra tính mới nhưng có thể tránh tải lại toàn bộ response body khi backend xác nhận nội dung chưa đổi.

Bài học tập trung vào **vòng đời cache entry hết hạn, ETag, Last-Modified, conditional request, phản hồi 304/200 và cách quan sát revalidation**. Nội dung gắn với **proxy_cache**, upstream, cache key, Cache-Control, logging, timeout và vận hành reverse proxy.

Sau bài này, bạn có thể:

- Giải thích vì sao cache entry hết hạn cần được tái kiểm tra.
- Phân biệt freshness lifetime với validator.
- Mô tả ETag và Last-Modified, cùng cách dùng chúng trong conditional request.
- Cấu hình **proxy_cache_revalidate on;** đúng vị trí.
- Giải thích luồng **If-None-Match**, **If-Modified-Since**, **304 Not Modified** và **200 OK**.
- Phân biệt revalidation giữa Nginx và upstream với conditional request giữa client và Nginx.
- Kết hợp revalidation với **Cache-Control**, **proxy_cache_valid**, **proxy_cache_lock** và stale policy.
- Quan sát **REVALIDATED**, **EXPIRED**, **HIT**, upstream status và latency.
- Nhận diện validator không ổn định, Last-Modified sai, cache key sai và response cá nhân hóa.
- Dựng lab Nginx cùng backend phát ETag/Last-Modified để kiểm thử cả nội dung không đổi và nội dung đã đổi.

## 1. Vì sao cần revalidate cache?

Một cache entry có hai khái niệm khác nhau:

- **Freshness:** khoảng thời gian response được phép dùng lại mà chưa cần hỏi upstream.
- **Validator:** thông tin để hỏi upstream xem representation đã lưu có còn tương ứng với nội dung hiện tại hay không.

Ví dụ backend trả catalog:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60
ETag: "catalog-v42"
Last-Modified: Tue, 01 Dec 2026 10:00:00 GMT

{"items":[{"id":42,"name":"Keyboard"}]}
```

Nginx lưu response. Trong 60 giây freshness, request phù hợp có thể được phục vụ từ cache. Khi entry hết hạn, Nginx hỏi backend xem catalog có thay đổi không.

Nếu không bật revalidation, Nginx thường phải gửi request lấy representation mới từ upstream khi cache entry stale. Nếu backend vẫn có đúng nội dung cũ, toàn bộ body có thể phải truyền lại.

Nếu bật:

```nginx
proxy_cache_revalidate on;
```

Nginx có thể gửi conditional request dựa trên validator đã lưu. Backend trả 304 nếu nội dung chưa đổi; body cũ trong cache tiếp tục được dùng.

### 1.1. Luồng xử lý

```mermaid
sequenceDiagram
    participant C as Client
    participant N as Nginx proxy cache
    participant B as Backend
    C->>N: GET /catalog
    Note over N: Cache entry đã hết hạn
    N->>B: GET + If-None-Match / If-Modified-Since
    alt Representation chưa đổi
        B-->>N: 304 Not Modified + headers
        Note over N: Giữ body đã cache, cập nhật metadata
        N-->>C: 200 + body cache cũ
    else Representation đã đổi
        B-->>N: 200 OK + body mới + validators
        Note over N: Thay cache entry bằng response mới
        N-->>C: 200 + body mới
    end
```

Sơ đồ mô tả request client tới một URL cacheable. Client không nhất thiết nhìn thấy response 304 từ upstream. Khi Nginx đã có body cache, Nginx có thể trả response đầy đủ cho client sau khi upstream xác nhận 304.

### 1.2. Revalidation không phải refresh vô điều kiện

Revalidation không có nghĩa Nginx tải lại body ở mọi request. Mục tiêu là hỏi upstream bằng validator:

- Không đổi → 304, tái sử dụng body đã cache.
- Đã đổi → 200, nhận body mới.
- Không có validator → không thể conditional validate theo validator đó; upstream có thể phải gửi representation đầy đủ.
- Backend lỗi → xử lý theo timeout/error/stale policy, không tự động coi dữ liệu cũ là hợp lệ vô thời hạn.

### 1.3. Revalidation không thay thế cache

**proxy_cache_revalidate** chỉ có ý nghĩa khi location đang dùng một cache zone. Nó không tự tạo cache path, không tự bật **proxy_cache**, không tự quyết định cache key và không tự đặt freshness lifetime.

Cấu hình cần có cache zone và location sử dụng zone:

```nginx
proxy_cache_path /var/cache/nginx/public
    keys_zone=public_cache:20m;

server {
    location /catalog/ {
        proxy_cache public_cache;
        proxy_cache_revalidate on;
        proxy_pass http://catalog_backend;
    }
}
```

Response cũng phải đáp ứng điều kiện cache của Nginx và có freshness policy phù hợp.

## 2. Freshness và validator là hai việc khác nhau

Freshness trả lời câu hỏi: **cache entry có còn được dùng ngay mà chưa hỏi upstream không?**

Validator trả lời câu hỏi: **nếu entry đã stale, backend có thể xác nhận nội dung đã lưu vẫn còn đúng không?**

| Khái niệm | Ví dụ | Vai trò |
|---|---|---|
| Freshness lifetime | Cache-Control: max-age=60 | Thời gian response còn fresh |
| Shared-cache freshness | Cache-Control: s-maxage=300 | Freshness dành cho shared cache theo HTTP semantics |
| Nginx fallback TTL | proxy_cache_valid 200 5m | Thời gian cache theo status khi cần |
| ETag | "catalog-v42" | Validator nhận diện representation |
| Last-Modified | HTTP date | Validator theo thời điểm sửa đổi |
| Conditional request | If-None-Match, If-Modified-Since | Hỏi upstream nội dung có thay đổi không |
| 304 | 304 Not Modified | Xác nhận representation chưa đổi |
| 200 | 200 OK với body | Cung cấp representation mới |

Một entry có thể còn tồn tại trên disk nhưng đã stale. Stale không có nghĩa file cache bị xóa; nó chỉ có nghĩa entry không còn được dùng như response fresh mà chưa cần kiểm tra theo policy.

### 2.1. Fresh entry: không cần revalidate

Giả sử response có:

```http
Cache-Control: public, max-age=30
ETag: "v1"
```

Trong khoảng freshness, Nginx có thể trả HIT mà không gửi request tới backend. **proxy_cache_revalidate on;** không biến mỗi HIT thành một lần gọi upstream.

### 2.2. Stale entry: có thể revalidate

Sau 30 giây, entry hết freshness. Nếu đã lưu ETag hoặc Last-Modified và bật revalidation, Nginx có thể gửi validator tới upstream để hỏi nội dung còn mới hay không.

### 2.3. Inactive không phải freshness

Trong **proxy_cache_path**, **inactive** xác định khoảng thời gian cache entry không được truy cập trước khi có thể bị cache manager loại bỏ. Nó không phải TTL response và không thay thế max-age, s-maxage hay proxy_cache_valid.

```nginx
proxy_cache_path /var/cache/nginx/public
    keys_zone=public_cache:20m
    inactive=1h
    max_size=2g;
```

Response có thể hết freshness sau 30 giây nhưng entry vẫn tồn tại để được revalidate. Ngược lại, entry không được truy cập trong một giờ có thể bị loại theo inactive policy dù validator vẫn hữu ích.

## 3. ETag: validator theo representation

**ETag (Entity Tag)** là validator do origin server tạo ra để nhận diện một phiên bản representation. ETag thường là chuỗi opaque trong response header:

```http
ETag: "catalog-v42"
```

Client/proxy không cần hiểu chuỗi này có ý nghĩa nội bộ gì. Nó gửi lại validator trong conditional request.

### 3.1. ETag thay đổi khi nội dung thay đổi

| Representation | ETag |
|---|---|
| Catalog phiên bản 42 | "catalog-v42" |
| Catalog phiên bản 43 | "catalog-v43" |
| Catalog phiên bản 44 | "catalog-v44" |

Khi Nginx đã lưu "catalog-v42", nó có thể gửi:

```http
If-None-Match: "catalog-v42"
```

Nếu backend hiện vẫn có representation tương ứng ETag đó, backend trả 304. Nếu ETag hiện tại là "catalog-v43", backend trả 200 cùng nội dung mới và ETag mới.

### 3.2. Strong ETag và weak ETag

Ví dụ strong ETag:

```http
ETag: "abc123"
```

Ví dụ weak ETag:

```http
ETag: W/"abc123"
```

Strong validator biểu thị representation giống nhau theo quy tắc strong comparison. Weak validator cho phép xem hai representation là tương đương về ngữ nghĩa dù không giống từng byte.

Với GET/HEAD và If-None-Match, HTTP dùng weak comparison theo semantics của conditional GET. Backend phải tạo validator nhất quán với representation; không tự bỏ tiền tố W/ hoặc so sánh chuỗi tùy tiện.

### 3.3. ETag phải ổn định giữa các request

Backend không nên tạo ETag ngẫu nhiên cho mỗi request nếu representation không thay đổi. Nếu ETag đổi liên tục:

- Conditional request thường không khớp.
- Backend phải gửi lại body 200.
- Revalidation mất hiệu quả.
- Cache hit ratio sau revalidation giảm.

ETag có thể được tạo từ content hash, revision number hoặc version của object, miễn là nó thay đổi đúng khi representation thay đổi và ổn định khi nội dung không đổi.

### 3.4. ETag cần phản ánh biến thể representation

Nếu response khác nhau theo Accept-Encoding, ngôn ngữ hoặc chiều representation khác, validator phải phù hợp với representation đó. Backend cần phát Vary đúng và tạo ETag có semantics nhất quán.

```http
Vary: Accept-Encoding
ETag: "catalog-gzip-v42"
```

Không dùng cùng validator một cách tùy tiện cho các representation có nội dung khác nhau nếu điều đó làm conditional response xác nhận sai dữ liệu.

## 4. Last-Modified: validator theo thời gian

Backend có thể trả:

```http
Last-Modified: Tue, 01 Dec 2026 10:00:00 GMT
```

Khi cache entry stale, Nginx có thể gửi:

```http
If-Modified-Since: Tue, 01 Dec 2026 10:00:00 GMT
```

Backend so sánh thời điểm sửa đổi hiện tại với thời gian trong validator:

- Nếu representation không được sửa đổi sau thời điểm đó, trả 304.
- Nếu đã thay đổi, trả 200 với body mới và Last-Modified mới.

### 4.1. Độ chính xác thời gian

HTTP-date thường có độ chính xác tới giây. Hai thay đổi xảy ra trong cùng một giây có thể khó phân biệt chỉ bằng Last-Modified. Vì vậy, với nội dung thay đổi thường xuyên hoặc cần validator chính xác hơn, ETag thường hữu ích.

### 4.2. Đồng hồ và timestamp

Last-Modified cần phản ánh thời điểm sửa đổi hợp lý. Nếu backend dùng clock sai, timestamp tương lai hoặc mtime không cập nhật, conditional validation có thể cho kết quả không mong đợi.

Các vấn đề thường gặp:

- Nhiều backend có đồng hồ lệch nhau.
- File được thay đổi nhưng timestamp không đổi.
- Deploy giữ nguyên mtime dù nội dung đã thay.
- Đồng hồ backend nhảy lùi hoặc tiến.
- Timestamp có độ chính xác thấp hơn tốc độ thay đổi dữ liệu.

Dùng NTP/time synchronization cho các node và kiểm thử timestamp sau deploy.

### 4.3. Last-Modified không phải thời điểm cache hết hạn

Last-Modified mô tả thời điểm representation được sửa đổi ở origin. Nó không đặt TTL. Freshness do Cache-Control, Expires hoặc policy cache khác quyết định.

Không dùng Last-Modified thay cho max-age hoặc proxy_cache_valid.

## 5. Conditional request: If-None-Match và If-Modified-Since

Khi revalidate, Nginx sử dụng validator được lưu trong cache entry để gửi conditional request tới upstream.

### 5.1. If-None-Match

Nếu cache entry có ETag:

```http
If-None-Match: "catalog-v42"
```

Backend so sánh validator với representation hiện tại. Nếu khớp theo semantics HTTP cho GET/HEAD, backend có thể trả 304.

### 5.2. If-Modified-Since

Nếu cache entry có Last-Modified:

```http
If-Modified-Since: Tue, 01 Dec 2026 10:00:00 GMT
```

Backend kiểm tra nội dung có được sửa đổi sau thời điểm đó không. Nếu không, trả 304.

### 5.3. Khi cả ETag và Last-Modified đều có

Backend có thể gửi cả hai validator trong response:

```http
ETag: "catalog-v42"
Last-Modified: Tue, 01 Dec 2026 10:00:00 GMT
```

Nginx có thể dùng cả If-None-Match và If-Modified-Since khi tái kiểm tra. Theo HTTP semantics, khi If-None-Match hiện diện, nó có precedence khi đánh giá conditional GET/HEAD so với If-Modified-Since. Backend cần xử lý đúng các điều kiện thay vì trả 304 chỉ dựa vào một header mà bỏ qua validator phù hợp hơn.

### 5.4. Conditional request không gửi body

Một GET có conditional headers vẫn là GET. Nếu backend xác nhận representation chưa đổi, response 304 không mang response body mới. Nginx sử dụng body đã lưu trước đó.

Điều này tiết kiệm băng thông giữa Nginx và upstream, đặc biệt với response lớn.

### 5.5. 304 không phải lỗi

304 Not Modified là kết quả thành công của conditional request. Nó không phải redirect thông thường cần client chuyển URL và cũng không phải response lỗi.

Trong log Nginx, có thể thấy upstream status 304 trong khi status cuối trả client là 200 cùng body cache. Đó là tình huống bình thường khi Nginx revalidate cache entry.

## 6. Cấu hình proxy_cache_revalidate

Directive:

```nginx
proxy_cache_revalidate on;
```

- Context: http, server, location.
- Giá trị: on hoặc off.
- Mặc định: off.
- Có từ Nginx 1.5.7.

Directive bật conditional revalidation cho cache entries đã hết hạn. Nó không thay thế proxy_cache và chỉ hữu ích khi response được lưu với validator như ETag hoặc Last-Modified.

### 6.1. Cấu hình tối thiểu

```nginx
http {
    proxy_cache_path /var/cache/nginx/catalog
        levels=1:2
        keys_zone=catalog_cache:20m
        max_size=2g
        inactive=1h
        use_temp_path=off;

    upstream catalog_backend {
        server 10.20.0.11:8080;
    }

    server {
        listen 80;
        server_name catalog.example.test;

        location /catalog/ {
            proxy_cache catalog_cache;
            proxy_cache_revalidate on;
            proxy_cache_valid 200 30s;
            proxy_pass http://catalog_backend;
        }
    }
}
```

Đây là cấu hình minh họa. Production cần thêm cache key phù hợp, log, TLS, upstream security và bypass/no-cache policy cho request không được chia sẻ.

### 6.2. Freshness do backend cung cấp

Backend có thể trả:

```http
Cache-Control: public, max-age=30
ETag: "catalog-v42"
Last-Modified: Tue, 01 Dec 2026 10:00:00 GMT
```

Nginx dùng freshness phù hợp từ upstream. Khi entry stale, proxy_cache_revalidate on cho phép Nginx dùng validators.

### 6.3. Freshness do Nginx đặt

Nếu upstream không gửi freshness header phù hợp, có thể đặt thời gian theo status:

```nginx
proxy_cache_valid 200 30s;
proxy_cache_revalidate on;
```

proxy_cache_valid không tạo ETag hoặc Last-Modified. Nếu backend không cung cấp validator, Nginx không có cơ sở conditional validation cho response đó và phải lấy response mới theo cách thông thường khi stale.

### 6.4. Không cache response bị cấm lưu

Nginx mặc định không cache response có một số chỉ thị/header như Cache-Control: private, no-cache, no-store, Set-Cookie hoặc Vary: * theo quy tắc proxy cache.

HTTP no-cache có semantics cho phép lưu nhưng yêu cầu revalidate trước khi reuse; tuy nhiên Nginx proxy cache mặc định không lưu response mang chỉ thị no-cache. Không giả định chỉ cần bật proxy_cache_revalidate on là Nginx sẽ lưu mọi response no-cache.

Không vô hiệu hóa Cache-Control, Set-Cookie hoặc Vary bằng proxy_ignore_headers chỉ để ép cache. Điều đó có thể làm hỏng ranh giới dữ liệu cá nhân.

## 7. Backend xử lý 304 và 200 như thế nào?

Backend tạo validator và quyết định representation đã thay đổi hay chưa.

### 7.1. Response đầu tiên: 200

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=30
ETag: "catalog-v42"
Last-Modified: Tue, 01 Dec 2026 10:00:00 GMT
Content-Length: 42

{"version":42,"items":["keyboard","mouse"]}
```

Nginx lưu status, headers, body và metadata cần thiết cho cache entry.

### 7.2. Conditional request: nội dung chưa đổi

Nginx gửi:

```http
GET /catalog HTTP/1.1
If-None-Match: "catalog-v42"
If-Modified-Since: Tue, 01 Dec 2026 10:00:00 GMT
```

Backend vẫn có cùng representation và trả:

```http
HTTP/1.1 304 Not Modified
ETag: "catalog-v42"
Last-Modified: Tue, 01 Dec 2026 10:00:00 GMT
Cache-Control: public, max-age=30
```

Nginx giữ body cũ, cập nhật metadata phù hợp và có thể trả body cho client. Upstream không cần truyền lại JSON body.

### 7.3. Conditional request: nội dung đã đổi

Nếu catalog thay đổi, backend trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=30
ETag: "catalog-v43"
Last-Modified: Wed, 02 Dec 2026 11:30:00 GMT
Content-Length: 48

{"version":43,"items":["keyboard","mouse","stand"]}
```

Nginx cập nhật cache entry với response mới. Request tiếp theo trong freshness period có thể HIT và nhận version 43.

### 7.4. 304 phải đi cùng validator hợp lý

Backend không nên trả 304 cho mọi conditional request mà không so sánh validator. Nếu nội dung đã đổi nhưng backend vẫn trả 304, Nginx tiếp tục dùng body cũ và người dùng nhận dữ liệu stale lâu hơn dự kiến.

Nếu ETag hoặc Last-Modified được tạo sai, revalidation có thể xác nhận nhầm representation. Kiểm thử logic validator ở backend quan trọng không kém việc bật directive Nginx.

### 7.5. Header metadata trong 304

304 không mang body nhưng có thể mang metadata cần thiết để cập nhật cache, ví dụ ETag, Cache-Control, Expires, Date và các header liên quan theo HTTP semantics. Backend cần phát response 304 hợp lệ.

Không giả định Nginx tự biết TTL mới nếu backend không cung cấp metadata freshness hoặc không có policy fallback phù hợp.

## 8. 304 upstream và response gửi cho client

Có hai mối quan hệ conditional khác nhau:

1. **Nginx ↔ upstream:** Nginx hỏi backend xem cache entry đã lưu có còn mới không.
2. **Client ↔ Nginx:** client có thể gửi validator để hỏi Nginx representation mà client đã nhận trước đây có thay đổi không.

Không nên gộp hai vòng này thành một.

### 8.1. Revalidation giữa Nginx và upstream

Nginx dùng validator trong cache metadata để gửi If-None-Match hoặc If-Modified-Since. Backend trả 304 hay 200. Nginx cập nhật cache entry.

### 8.2. Conditional request của client

Browser có thể gửi:

```http
If-None-Match: "catalog-v42"
```

để hỏi proxy/origin xem representation client đang có còn hiện hành không. Nginx có thể xử lý conditional response theo HTTP semantics dựa trên response/cache đã có hoặc chuyển request theo cấu hình.

Đây là validator mà client nắm giữ, không nhất thiết giống validator mà Nginx đang dùng để revalidate cache. Đừng giả định client request header chính là bằng chứng Nginx đã revalidate upstream.

### 8.3. Vì sao client có thể nhận 304 trong khi upstream cũng dùng 304?

Một client đã có body cache riêng có thể nhận 304 từ Nginx để tiếp tục dùng bản local. Trong khi đó, Nginx cũng có thể vừa revalidate cache entry của nó với upstream.

Ngược lại, nếu client không gửi conditional header và Nginx đã revalidate upstream thành công, Nginx thường trả response đầy đủ từ cache cho client. Status cuối cần xem trong access log và response thực tế.

## 9. Cache status và log để chứng minh revalidation

Biến $upstream_cache_status cung cấp trạng thái cache. Khi một expired cache entry được xác nhận lại bằng conditional request thành công, trạng thái thường là REVALIDATED.

```nginx
http {
    log_format cache_revalidate
        'time="$time_iso8601" '
        'request="$request" '
        'status=$status '
        'cache="$upstream_cache_status" '
        'upstream="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'upstream_connect="$upstream_connect_time" '
        'upstream_response="$upstream_response_time" '
        'request_time=$request_time';

    access_log /var/log/nginx/cache-revalidate.log cache_revalidate;
}
```

### 9.1. Các trạng thái cần nhận biết

| Trạng thái | Diễn giải |
|---|---|
| MISS | Không có cache entry phù hợp; request lấy response từ upstream |
| HIT | Response được phục vụ từ cache còn fresh |
| EXPIRED | Cache entry đã hết hạn và cần xử lý lại với upstream |
| REVALIDATED | Upstream xác nhận cache entry còn hợp lệ, thường qua 304 |
| BYPASS | Request bỏ qua cache lookup theo điều kiện cấu hình |
| STALE | Response cũ được dùng theo stale policy |
| UPDATING | Có thể đang dùng stale response trong lúc cache update |
| - | Không có trạng thái cache áp dụng hoặc cache không được dùng |

Giá trị cụ thể cần đối chiếu với phiên bản và tình huống thực tế. Không chỉ dựa vào tên trạng thái để kết luận backend đã trả 304; hãy xem $upstream_status.

### 9.2. Status cuối và upstream status khác nhau

Ví dụ một lần revalidation thành công:

```text
status=200 cache="REVALIDATED" upstream_status="304"
```

Ý nghĩa:

- Upstream trả 304 vì representation không thay đổi.
- Nginx dùng body cache đã lưu.
- Client nhận HTTP 200 cùng representation đầy đủ.

Đây là kết quả mong đợi. Không kết luận lỗi chỉ vì upstream status là 304.

### 9.3. Response thay đổi

Ví dụ:

```text
status=200 cache="EXPIRED" upstream_status="200"
```

Entry đã stale, backend gửi representation mới bằng 200 và Nginx cập nhật cache. Status cache có thể phụ thuộc chi tiết flow; xác nhận bằng body/ETag và request tiếp theo có HIT.

### 9.4. Không thấy REVALIDATED

Một số nguyên nhân:

- Entry chưa stale nên request là HIT.
- Response không có ETag/Last-Modified.
- proxy_cache_revalidate chưa bật ở location thực tế.
- Request đang bypass cache.
- Response không được cache do Cache-Control, Set-Cookie hoặc Vary.
- Cache key thay đổi nên Nginx tạo entry mới thay vì revalidate entry cũ.
- Backend không trả 304 dù validator không đổi.
- Entry đã bị loại khỏi cache do inactive/eviction.

### 9.5. Ghi log có kiểm soát

Không log token, cookie, Authorization hoặc body chỉ để xác nhận revalidation. Ghi cache status, upstream status, peer, request ID và latency thường đủ để xác định luồng.

## 10. Kết hợp revalidation với cache lock

Khi một entry hết hạn và có nhiều request đồng thời, nhiều request có thể cùng cố revalidate một cache key. Điều này tạo tải đột biến lên backend.

proxy_cache_lock giúp giới hạn số request đồng thời đi upstream để tạo/cập nhật một cache entry:

```nginx
location /catalog/ {
    proxy_cache catalog_cache;
    proxy_cache_revalidate on;

    proxy_cache_lock on;
    proxy_cache_lock_timeout 5s;
    proxy_cache_lock_age 10s;

    proxy_pass http://catalog_backend;
}
```

### 10.1. Cache lock không thay thế revalidation

- proxy_cache_revalidate quyết định cách kiểm tra entry stale bằng conditional request.
- proxy_cache_lock điều phối nhiều request cùng cần một cache key để tránh nhiều upstream requests trùng lặp.

Hai directive giải quyết hai vấn đề khác nhau và có thể phối hợp.

### 10.2. Lock timeout và age

proxy_cache_lock_timeout giới hạn thời gian request chờ cache lock. Khi vượt giới hạn, request có thể được phép đi upstream theo hành vi directive; response đó không nhất thiết được dùng để cập nhật cache theo cách request đang giữ lock làm.

proxy_cache_lock_age giới hạn khoảng thời gian một request có thể giữ trách nhiệm tạo cache entry trước khi Nginx cho phép request khác thử cập nhật. Giá trị phải được đo theo thời gian backend thực tế.

Không đặt timeout quá thấp nếu backend có response chậm hợp lệ; cũng không đặt quá cao nếu client cần latency thấp.

### 10.3. Cache lock và stale serving

Có thể kết hợp stale policy để một số request tiếp tục nhận bản cũ trong lúc update:

```nginx
proxy_cache_lock on;
proxy_cache_background_update on;
proxy_cache_use_stale updating;
```

Cần hiểu rõ freshness và rủi ro nội dung cũ. Chỉ dùng với response công khai có thể chấp nhận stale; không áp dụng tùy tiện cho account, balance, payment hoặc quyền truy cập.

## 11. Revalidation và stale-on-error là hai chính sách riêng

Revalidation hỏi backend xem response đã lưu có còn đúng không. Stale-on-error quyết định Nginx có được phép dùng response cũ khi upstream lỗi hay không.

```nginx
proxy_cache_revalidate on;

proxy_cache_use_stale
    error
    timeout
    updating
    http_500
    http_502
    http_503
    http_504;
```

### 11.1. Backend trả 304

Đây là xác nhận nội dung không đổi. Nginx dùng body cache cũ và cập nhật metadata.

### 11.2. Backend trả 200

Nội dung mới được gửi về và thay cache entry cũ.

### 11.3. Backend timeout hoặc lỗi kết nối

Revalidation không thể hoàn tất. Nginx có thể dùng stale response nếu stale policy cho phép và cache entry còn tồn tại. Nếu không có stale permission hoặc không có entry, request có thể nhận lỗi gateway.

### 11.4. Backend trả 500/503

Stale policy có thể cho phép dùng response cũ theo các điều kiện đã khai báo. Đây là quyết định về availability/freshness; không phải kết quả revalidation thành công.

### 11.5. Không dùng stale cho dữ liệu cần chính xác tức thời

Dữ liệu tài chính, số dư, quyền truy cập, tồn kho cần độ chính xác cao hoặc trạng thái giao dịch không nên nhận stale chỉ để tránh lỗi 502. Hãy phân loại theo hậu quả nghiệp vụ.

## 12. Cache-Control và proxy_cache_valid

Revalidation chỉ xảy ra khi cache entry được lưu và sau đó trở thành stale. Vì vậy cần đặt freshness đúng.

### 12.1. Cache-Control từ upstream

```http
Cache-Control: public, max-age=60
ETag: "catalog-v42"
Last-Modified: Tue, 01 Dec 2026 10:00:00 GMT
```

Nginx dùng chỉ thị freshness phù hợp từ upstream. Sau khi hết hạn, nếu proxy_cache_revalidate on, Nginx có thể gửi validators.

### 12.2. s-maxage cho shared cache

```http
Cache-Control: public, max-age=30, s-maxage=120
```

Theo HTTP semantics, s-maxage áp dụng cho shared caches. Khi thiết kế cần phân biệt freshness browser và shared proxy cache, đồng thời xác minh behavior với Nginx version/cấu hình thực tế.

### 12.3. proxy_cache_valid làm fallback

```nginx
proxy_cache_valid 200 30s;
proxy_cache_revalidate on;
```

Đây là cách đặt thời gian cache theo status khi không có freshness information ưu tiên khác. Nó không sinh validator. Để revalidate hiệu quả, backend vẫn nên phát ETag hoặc Last-Modified.

### 12.4. Đặt TTL quá ngắn

TTL 1 giây có thể khiến nhiều request liên tục revalidate, tăng request rate tới backend. Nếu nội dung thay đổi mỗi vài phút, TTL vài chục giây hoặc vài phút có thể phù hợp hơn.

### 12.5. Đặt TTL quá dài

TTL quá dài làm dữ liệu có thể stale lâu trước khi revalidation diễn ra. Revalidation chỉ bắt đầu sau khi entry hết freshness; nó không tự kiểm tra thay đổi trong lúc entry vẫn fresh.

Chọn TTL theo yêu cầu freshness và chi phí backend, không chỉ theo mong muốn giảm request.

## 13. Những trường hợp revalidation không hiệu quả

### 13.1. Backend không gửi validator

Nếu response không có ETag hoặc Last-Modified, Nginx không có validator tương ứng để gửi. Khi cache entry hết hạn, upstream thường phải trả representation mới.

Giải pháp: bổ sung validator ở backend nếu có thể xác định representation version một cách đáng tin cậy.

### 13.2. ETag thay đổi ở mọi request

Backend tạo ETag random/time-now mỗi lần GET sẽ khiến mọi conditional request bị coi là changed. Nginx phải nhận 200 body liên tục.

Giải pháp: ETag phải gắn với representation version/content, không gắn với thời điểm xử lý request.

### 13.3. Last-Modified không cập nhật

File hoặc database record thay đổi nhưng Last-Modified giữ nguyên. Backend có thể trả 304 trong khi nội dung thực tế đã đổi.

Giải pháp: quản lý modification timestamp đúng, đồng bộ clock và ưu tiên ETag nếu cần độ chính xác cao hơn.

### 13.4. Cache-Control không cho Nginx lưu

Response có private, no-cache, no-store, Set-Cookie hoặc Vary: * có thể không được Nginx cache theo mặc định. Khi không có entry, không có gì để revalidate.

Giải pháp: xác định response có thực sự public không; sửa cache policy ở backend thay vì bỏ qua header một cách rộng rãi.

### 13.5. Cache key không ổn định

Nếu cache key thay đổi theo request header không cần thiết, Nginx có thể tạo entry mới liên tục và không tái sử dụng entry cũ.

Ngược lại, nếu key bỏ qua host, tenant, query hoặc representation dimension, có thể trả nhầm response. Key phải vừa ổn định vừa phân biệt đúng nội dung.

### 13.6. Cache entry bị eviction

Nếu entry bị loại do inactive, max_size, disk pressure hoặc cleanup, request sau đó trở thành MISS thay vì revalidate. Đây không phải lỗi validator.

### 13.7. Backend không thực hiện conditional semantics đúng

Backend có thể bỏ qua If-None-Match, so sánh Last-Modified sai hoặc trả 304 không đúng. Kiểm thử backend trực tiếp bằng curl trước khi kết luận Nginx lỗi.

## 14. Cấu hình production tham khảo

Ví dụ dưới đây minh họa một route catalog công khai. Backend phát ETag/Last-Modified và cache policy; Nginx bật revalidation, cache lock và log trạng thái.

```nginx
http {
    proxy_cache_path /var/cache/nginx/catalog
        levels=1:2
        keys_zone=catalog_cache:50m
        max_size=5g
        inactive=2h
        use_temp_path=off;

    map $http_authorization $skip_auth_cache {
        default 1;
        ""      0;
    }

    map $http_cookie $skip_cookie_cache {
        default 1;
        ""      0;
    }

    upstream catalog_backend {
        server 10.20.0.11:8080;
        server 10.20.0.12:8080;
    }

    log_format catalog_cache
        'time="$time_iso8601" '
        'request="$request" '
        'status=$status '
        'cache="$upstream_cache_status" '
        'upstream="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'response_time="$upstream_response_time" '
        'request_time=$request_time';

    server {
        listen 443 ssl;
        http2 on;
        server_name catalog.example.test;

        ssl_certificate /etc/nginx/tls/catalog/fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/catalog/privkey.pem;

        access_log /var/log/nginx/catalog-cache.log catalog_cache;

        location /catalog/ {
            proxy_cache catalog_cache;
            proxy_cache_key "$scheme|$host|$request_uri";

            proxy_cache_revalidate on;
            proxy_cache_methods GET HEAD;
            proxy_cache_valid 200 60s;
            proxy_cache_min_uses 1;

            proxy_cache_lock on;
            proxy_cache_lock_timeout 5s;
            proxy_cache_lock_age 10s;

            proxy_cache_bypass $skip_auth_cache $skip_cookie_cache;
            proxy_no_cache     $skip_auth_cache $skip_cookie_cache;

            proxy_set_header Host $host;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;

            proxy_pass http://catalog_backend;

            add_header X-Cache-Status $upstream_cache_status always;
        }

        location /account/ {
            proxy_cache off;
            proxy_set_header Host $host;
            proxy_pass http://catalog_backend;
            add_header Cache-Control "private, no-store" always;
        }
    }
}
```

### 14.1. Tại sao cache route được giới hạn?

Chỉ /catalog/ được bật shared cache. /account/ tắt cache. Không nên bật cache toàn server rồi hy vọng mọi route mới đều có response headers đúng.

### 14.2. Tại sao bypass cả Cookie và Authorization?

Một route mang tên public vẫn có thể trả nội dung cá nhân hóa nếu backend dùng session/token. Bypass cả lookup và storage cho request có cookie/authorization là policy bảo thủ. Chỉ nới lỏng khi backend owner chứng minh response không phụ thuộc các thông tin đó.

### 14.3. Vì sao giữ Cache-Control từ backend?

Backend hiểu dữ liệu nghiệp vụ và có thể thay đổi cache policy theo object. Nginx nên tôn trọng headers cacheability/freshness, trừ khi có hợp đồng cache được thiết kế và review rõ.

### 14.4. Không cache response cá nhân chỉ vì có ETag

ETag không biến response riêng tư thành public. Một profile có ETag vẫn có thể chứa dữ liệu cá nhân. Revalidation là cách xác nhận representation, không phải cơ chế phân quyền.

## 15. Lab: Nginx revalidate ETag và Last-Modified

Lab dựng backend Python nhỏ phát ETag và Last-Modified dựa trên nội dung file. Nginx cache response trong vài giây rồi revalidate khi entry stale.

**Mục tiêu:**

- Request đầu nhận 200 từ backend và tạo cache entry.
- Request ngay sau nhận HIT mà không gọi backend.
- Sau khi hết TTL, Nginx gửi If-None-Match/If-Modified-Since.
- Nếu file không đổi, backend trả 304 và Nginx giữ body cache.
- Nếu file thay đổi, backend trả 200 với body và validator mới.
- Access log cho thấy cache status và upstream status.

**Yêu cầu:** Linux lab có Nginx proxy cache, Python 3 và curl. Dùng loopback, frontend port 18080, backend port 19000 và thư mục /tmp/nginx-revalidate-lab. Không dùng PID, cache path hoặc port của Nginx production.

### 15.1. Tạo thư mục và nội dung

```bash
mkdir -p /tmp/nginx-revalidate-lab/backend
mkdir -p /tmp/nginx-revalidate-lab/cache
mkdir -p /tmp/nginx-revalidate-lab/logs

cat > /tmp/nginx-revalidate-lab/backend/catalog.txt <<'EOF'
Catalog version 1
Keyboard
Mouse
EOF
```

Nội dung này là public test data, không chứa thông tin cá nhân.

### 15.2. Tạo backend Python có ETag và Last-Modified

Lưu file /tmp/nginx-revalidate-lab/backend.py:

```python
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from email.utils import formatdate, parsedate_to_datetime
from hashlib import sha256
from datetime import timezone
import time

ROOT = Path("/tmp/nginx-revalidate-lab/backend")
FILE = ROOT / "catalog.txt"

class Handler(BaseHTTPRequestHandler):
    def do_HEAD(self):
        self.handle_catalog(send_body=False)

    def do_GET(self):
        self.handle_catalog(send_body=True)

    def handle_catalog(self, send_body):
        if self.path.split("?", 1)[0] != "/catalog.txt":
            self.send_error(404)
            return

        body = FILE.read_bytes()
        stat = FILE.stat()

        etag = '"' + sha256(body).hexdigest() + '"'
        last_modified = formatdate(stat.st_mtime, usegmt=True)

        inm = self.headers.get("If-None-Match")
        ims = self.headers.get("If-Modified-Since")

        not_modified = False

        if inm is not None:
            candidates = [item.strip() for item in inm.split(",")]
            not_modified = "*" in candidates or etag in candidates
        elif ims is not None:
            try:
                since = parsedate_to_datetime(ims)
                modified = parsedate_to_datetime(last_modified)
                if since.tzinfo is None:
                    since = since.replace(tzinfo=timezone.utc)
                not_modified = modified <= since
            except (TypeError, ValueError, OverflowError):
                not_modified = False

        print(
            time.strftime("%Y-%m-%d %H:%M:%S"),
            self.command,
            self.path,
            "If-None-Match=" + str(inm),
            "If-Modified-Since=" + str(ims),
            "result=" + ("304" if not_modified else "200"),
            flush=True,
        )

        if not_modified:
            self.send_response(304)
            self.send_header("ETag", etag)
            self.send_header("Last-Modified", last_modified)
            self.send_header("Cache-Control", "public, max-age=5")
            self.end_headers()
            return

        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("ETag", etag)
        self.send_header("Last-Modified", last_modified)
        self.send_header("Cache-Control", "public, max-age=5")
        self.end_headers()

        if send_body:
            self.wfile.write(body)

    def log_message(self, fmt, *args):
        print("backend:", fmt % args, flush=True)

HTTPServer(("127.0.0.1", 19000), Handler).serve_forever()
```

Backend dùng SHA-256 của body để tạo ETag ổn định. Last-Modified lấy từ mtime của file. Khi body không đổi, validator giữ nguyên; khi file thay đổi, ETag thay đổi và mtime thường được cập nhật.

Đây là server minh họa cho lab, chưa triển khai đầy đủ mọi quy tắc ETag/HTTP conditional của production (ví dụ weak validators, nhiều dạng entity tag phức tạp và mọi method). Dùng GET/HEAD cơ bản để quan sát revalidation.

### 15.3. Chạy backend

Mở terminal riêng:

```bash
python3 /tmp/nginx-revalidate-lab/backend.py
```

Backend chỉ bind 127.0.0.1:19000. Giữ terminal mở để quan sát log request và conditional headers.

### 15.4. Cấu hình Nginx

Lưu file /tmp/nginx-revalidate-lab/nginx.conf:

```nginx
worker_processes 1;
pid /tmp/nginx-revalidate-lab/nginx.pid;
error_log /tmp/nginx-revalidate-lab/logs/error.log notice;

events {
    worker_connections 512;
}

http {
    proxy_cache_path /tmp/nginx-revalidate-lab/cache
        levels=1:2
        keys_zone=lab_cache:10m
        max_size=100m
        inactive=10m
        use_temp_path=off;

    upstream validator_backend {
        server 127.0.0.1:19000;
    }

    log_format revalidate_lab
        'request="$request" '
        'status=$status '
        'cache="$upstream_cache_status" '
        'upstream="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'upstream_time="$upstream_response_time"';

    access_log /tmp/nginx-revalidate-lab/logs/access.log revalidate_lab;

    server {
        listen 127.0.0.1:18080;
        server_name revalidate-lab.local;

        location = /catalog.txt {
            proxy_cache lab_cache;
            proxy_cache_key "$scheme|$host|$request_uri";

            proxy_cache_revalidate on;
            proxy_cache_methods GET HEAD;
            proxy_cache_valid 200 5s;
            proxy_cache_lock on;

            proxy_pass http://validator_backend;

            add_header X-Cache-Status $upstream_cache_status always;
        }
    }
}
```

Backend gửi Cache-Control: public, max-age=5, do đó response có freshness 5 giây. proxy_cache_revalidate on cho phép Nginx hỏi lại backend khi entry stale.

### 15.5. Kiểm tra và khởi động Nginx lab

```bash
nginx -t \
  -c /tmp/nginx-revalidate-lab/nginx.conf \
  -p /tmp/nginx-revalidate-lab/
```

Nếu cấu hình hợp lệ và cổng loopback chưa bị chiếm:

```bash
nginx \
  -c /tmp/nginx-revalidate-lab/nginx.conf \
  -p /tmp/nginx-revalidate-lab/
```

nginx -t chỉ kiểm tra cấu hình, không khởi động instance. Dùng đúng -c và -p khi start/reload/stop để tránh tác động tới Nginx production.

### 15.6. Request đầu tiên: MISS và 200

```bash
curl -i http://127.0.0.1:18080/catalog.txt
```

Kết quả mong đợi:

- Client nhận HTTP 200.
- Header X-Cache-Status cho biết MISS.
- Body là Catalog version 1.
- Response có ETag, Last-Modified và Cache-Control.
- Backend log ghi request GET không có conditional validator.

### 15.7. Request ngay sau: HIT

```bash
curl -i http://127.0.0.1:18080/catalog.txt
```

Trong 5 giây freshness, kết quả mong đợi là HIT. Backend không nhận thêm request cho cùng cache key.

### 15.8. Đợi hết freshness rồi revalidate

Đợi hơn 5 giây:

```bash
sleep 6
curl -i http://127.0.0.1:18080/catalog.txt
```

Nếu file không đổi:

- Nginx gửi conditional request tới backend.
- Backend log thấy If-None-Match và/hoặc If-Modified-Since.
- Backend trả 304.
- Nginx giữ body cache cũ.
- Client vẫn nhận nội dung Catalog version 1.
- Access log thường cho thấy cache status REVALIDATED và upstream status 304.

Đây là phép thử quan trọng nhất để xác nhận proxy_cache_revalidate hoạt động.

### 15.9. Thay đổi nội dung backend

Trong terminal khác, cập nhật file:

```bash
cat > /tmp/nginx-revalidate-lab/backend/catalog.txt <<'EOF'
Catalog version 2
Keyboard
Mouse
Monitor
EOF
```

Chờ entry cũ hết freshness:

```bash
sleep 6
curl -i http://127.0.0.1:18080/catalog.txt
```

ETag mới khác ETag cũ. Backend trả 200 cùng body version 2. Nginx thay cache entry bằng representation mới.

Request tiếp theo trong freshness period có thể là HIT và trả version 2.

### 15.10. Đối chiếu backend log

Quan sát terminal Python. Một chuỗi kết quả điển hình:

```text
GET /catalog.txt If-None-Match=None If-Modified-Since=None result=200
GET /catalog.txt If-None-Match="..." If-Modified-Since=... result=304
GET /catalog.txt If-None-Match="..." If-Modified-Since=... result=200
```

Ý nghĩa:

- Lần đầu: chưa có cache entry nên lấy body 200.
- Lần hai sau expiry nhưng nội dung không đổi: validator khớp nên backend trả 304.
- Lần sau khi file đã đổi: validator cũ không khớp, backend trả 200 với body mới.

Output thực tế có thể khác thứ tự header hoặc cách Nginx gửi một/both validators theo validator có sẵn.

### 15.11. Đọc access log Nginx

```bash
tail -n 30 /tmp/nginx-revalidate-lab/logs/access.log
```

Đối chiếu:

- status: status cuối gửi client.
- cache: trạng thái cache.
- upstream_status: status backend trả về.
- upstream_time: thời gian trao đổi upstream.

Một lần revalidation thành công có thể có status=200, cache="REVALIDATED" và upstream_status="304".

### 15.12. Thử tắt revalidation để so sánh

Trong bản sao config lab, đổi:

```nginx
proxy_cache_revalidate off;
```

Kiểm tra nginx -t, reload đúng instance lab, xóa cache lab hoặc dùng cache key mới rồi lặp lại phép thử. Khi entry stale, Nginx cần lấy response mới thay vì dùng conditional revalidation theo cơ chế này; backend có thể trả 200 cùng body dù nội dung không đổi.

Khôi phục proxy_cache_revalidate on; sau khi so sánh. Không thay cấu hình production cho phép thử này.

### 15.13. Dừng lab

Dừng đúng Nginx instance:

```bash
nginx -s quit \
  -c /tmp/nginx-revalidate-lab/nginx.conf \
  -p /tmp/nginx-revalidate-lab/
```

Kết thúc backend Python trong terminal lab. Xác nhận cả hai process đã dừng trước khi dọn cache/files. Không dùng lệnh stop mặc định để dừng Nginx production.

## 16. Chẩn đoán lỗi revalidation

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Cache stale luôn tải lại body 200 | Backend không có validator hoặc không hỗ trợ conditional GET | Kiểm tra ETag/Last-Modified và backend logs |
| Không thấy REVALIDATED | Entry chưa stale, bypass, không có validator hoặc response không cacheable | Cache status, TTL, headers, key |
| Backend trả 304 nhưng Nginx không dùng body cũ | Không có cache entry phù hợp hoặc flow không phải cache revalidation | Kiểm tra MISS/HIT, cache key, upstream status |
| Backend trả 304 dù nội dung đã đổi | ETag/Last-Modified logic sai | Test validator trực tiếp, kiểm tra deploy/mtime |
| ETag đổi liên tục dù body không đổi | ETag được tạo ngẫu nhiên hoặc phụ thuộc request | Dùng hash/version ổn định theo representation |
| Last-Modified ở tương lai | Clock lệch hoặc timestamp sai | Đồng bộ thời gian, kiểm tra backend |
| Last-Modified không đổi sau deploy | Deploy giữ mtime hoặc backend không cập nhật metadata | Kiểm tra file/database timestamp, ETag |
| Luôn MISS | Cache key thay đổi, cache zone lỗi hoặc response không cacheable | Log key dimensions, headers, permission |
| Luôn BYPASS | Điều kiện bypass luôn đúng | Log map variables và request headers |
| Response private bị REVALIDATED | Route cá nhân bị đưa vào shared cache | Tắt cache, bypass Cookie/Auth, kiểm tra Cache-Control |
| Upstream timeout khi revalidate | Backend chậm hoặc mạng lỗi | Connect/read timeout, upstream health, stale policy |
| Stale không được dùng khi backend lỗi | Chưa bật stale conditions hoặc entry không tồn tại | proxy_cache_use_stale, cache state |
| Cache HIT nhưng dữ liệu chưa cập nhật | Entry vẫn fresh hoặc invalidation/versioning chưa xảy ra | TTL, cache key, deploy/version |
| 304 có TTL không như mong đợi | Backend không gửi metadata freshness phù hợp | Cache-Control/Expires/X-Accel-Expires trong 304 |
| Client nhận 304 bất ngờ | Client gửi conditional header hoặc response semantics ở client-facing layer | Xem request/response headers và status |
| REVALIDATED nhưng client body cũ sai | Backend validator xác nhận sai hoặc key thiếu dimension | Backend validator, Vary, host/tenant/query |
| Cache entry bị MISS sau một thời gian | Entry bị inactive eviction, max_size cleanup hoặc disk pressure | Cache path, inactive, disk/manager logs |

### 16.1. Kiểm tra backend trực tiếp bằng curl

Gọi response đầu để lấy ETag:

```bash
curl -i http://127.0.0.1:19000/catalog.txt
```

Sao chép ETag trong response và gửi conditional request:

```bash
curl -i \
  -H 'If-None-Match: "etag-from-first-response"' \
  http://127.0.0.1:19000/catalog.txt
```

Nếu nội dung chưa đổi, backend nên trả 304. Nếu vẫn trả 200, kiểm tra implementation conditional request. Thay giá trị minh họa bằng ETag thật nhận từ lần gọi trước.

### 16.2. Kiểm tra Last-Modified trực tiếp

```bash
curl -i \
  -H 'If-Modified-Since: Tue, 01 Dec 2026 10:00:00 GMT' \
  http://127.0.0.1:19000/catalog.txt
```

Dùng đúng Last-Modified từ response backend, không dùng ngày giả định. Nếu nội dung chưa thay đổi kể từ timestamp đó, backend có thể trả 304.

### 16.3. Kiểm tra Nginx config hiệu lực

```bash
nginx -T
```

Xác nhận:

- proxy_cache đang bật ở location thực tế.
- proxy_cache_revalidate on; được áp dụng.
- Cache key ổn định.
- Không có proxy_cache_bypass luôn đúng.
- Không có proxy_no_cache ngăn lưu response.
- Response không bị loại bởi Cache-Control/Set-Cookie/Vary.
- proxy_ignore_headers không vô hiệu hóa policy backend ngoài ý muốn.

Output nginx -T có thể chứa hostname nội bộ, credentials hoặc secrets; chỉ chia sẻ trong phạm vi tin cậy và che thông tin nhạy cảm.

## 17. Bài tập vận dụng có đáp án

### Bài 1. Freshness và validator

Response có Cache-Control: max-age=60 và ETag: "v1". Vai trò của hai header khác nhau thế nào?

**Đáp án:** max-age xác định freshness lifetime; ETag là validator để hỏi backend representation có còn là version tương ứng hay không khi cache entry stale.

### Bài 2. Cache HIT

Request thứ hai đến sau 10 giây với TTL 60 giây. Nginx có cần revalidate không?

**Đáp án:** Không. Entry còn fresh nên có thể trả HIT. proxy_cache_revalidate on; chỉ có ý nghĩa khi entry stale cần tái kiểm tra.

### Bài 3. Upstream 304

Nginx gửi If-None-Match: "v1" và backend trả 304. Body nào được gửi cho client?

**Đáp án:** Nginx dùng body đã lưu trong cache entry; upstream không cần gửi body mới.

### Bài 4. Upstream 200

Backend nhận validator cũ nhưng nội dung đã đổi. Nó phải trả gì?

**Đáp án:** Trả 200 cùng representation mới và validator mới. Nginx cập nhật cache entry.

### Bài 5. Không có ETag và Last-Modified

proxy_cache_revalidate on; có thể tự tạo validator không?

**Đáp án:** Không. Nginx cần validator được lưu từ response upstream. Không có ETag/Last-Modified thì không thể conditional validate dựa trên hai validator này.

### Bài 6. ETag random

Backend tạo ETag ngẫu nhiên mỗi lần GET dù body không đổi. Kết quả?

**Đáp án:** Validator không khớp, backend thường phải trả 200 và body lại. Revalidation không tiết kiệm được băng thông. ETag cần ổn định theo representation.

### Bài 7. Last-Modified và độ chính xác

Hai thay đổi xảy ra trong cùng một giây. Last-Modified có thể không phân biệt được không?

**Đáp án:** Có thể. HTTP-date thường có độ chính xác tới giây. ETag thường phù hợp hơn khi cần validator chính xác theo version/content.

### Bài 8. 304 là lỗi?

Upstream status log là 304. Có phải backend bị lỗi không?

**Đáp án:** Không. 304 là kết quả thành công của conditional GET/HEAD khi representation chưa thay đổi.

### Bài 9. Client status 200, upstream status 304

Tại sao hai status khác nhau?

**Đáp án:** Upstream xác nhận body cache cũ còn hợp lệ bằng 304; Nginx dùng body đã lưu và có thể trả response đầy đủ 200 cho client không gửi conditional request.

### Bài 10. No-cache

Backend trả Cache-Control: no-cache. Bật proxy_cache_revalidate on; có tự động làm Nginx lưu response đó không?

**Đáp án:** Không nên giả định như vậy. Nginx proxy cache mặc định không cache response có Cache-Control no-cache. Cần thiết kế cache policy phù hợp và không bỏ qua header chỉ để ép lưu.

### Bài 11. Set-Cookie

Response có ETag nhưng cũng có Set-Cookie. Có thể mặc định đưa vào shared cache không?

**Đáp án:** Không. Nginx mặc định không cache response có Set-Cookie. ETag không làm response cá nhân trở thành public.

### Bài 12. Cache key sai

Hai tenant có cùng URI nhưng nội dung khác nhau. Cache key chỉ gồm URI. Rủi ro?

**Đáp án:** Cache leakage giữa tenant. Cần phân tách tenant bằng một dimension đã xác minh hoặc bypass shared cache cho dữ liệu riêng tư.

### Bài 13. Cache lock

Nhiều request đồng thời cùng revalidate một entry. Directive nào giảm các upstream request trùng lặp?

**Đáp án:** proxy_cache_lock on; cùng timeout/age phù hợp.

### Bài 14. Backend timeout

Revalidation không nhận được response do backend timeout. proxy_cache_revalidate có tự động cho phép dùng stale không?

**Đáp án:** Không. Stale-on-error là policy riêng qua proxy_cache_use_stale và các điều kiện tương ứng.

### Bài 15. Response đổi nhưng ETag cũ

Backend thay body nhưng giữ nguyên ETag. Nginx có thể làm gì?

**Đáp án:** Backend có thể trả 304 sai nếu so sánh ETag đó, khiến Nginx tiếp tục dùng body cũ. Đây là lỗi validator ở backend.

### Bài 16. Entry bị eviction

Cache entry đã bị xóa bởi inactive/max_size. Nginx có revalidate entry đó được không?

**Đáp án:** Không. Không còn cache body/metadata để tái kiểm tra; request trở thành MISS và cần lấy response mới.

### Bài 17. s-maxage

Response có max-age=30, s-maxage=120. Hai giá trị nhằm phân biệt điều gì?

**Đáp án:** max-age áp dụng freshness thông thường cho private caches; s-maxage dành cho shared caches theo HTTP semantics. Cần kiểm tra policy ở từng cache layer.

### Bài 18. Revalidation và authorization

Một profile có ETag hợp lệ. Có nên shared-cache rồi revalidate không?

**Đáp án:** Không mặc định. Validator chỉ kiểm tra representation; nó không xác thực người dùng. Profile cần bypass/tắt shared cache và policy private/no-store.

## 18. Checklist triển khai proxy_cache_revalidate

### Cache và freshness

- [ ] Cache zone đã được khai báo bằng proxy_cache_path.
- [ ] Location thực tế bật proxy_cache.
- [ ] proxy_cache_revalidate on; được đặt đúng context.
- [ ] Freshness được xác định qua Cache-Control/Expires hoặc proxy_cache_valid.
- [ ] Đã phân biệt TTL với inactive.
- [ ] Cache key ổn định và phân biệt đúng host/query/representation.
- [ ] Response thực sự được phép lưu theo policy backend/Nginx.

### Validator và backend

- [ ] Backend phát ETag ổn định hoặc Last-Modified chính xác.
- [ ] Validator thay đổi khi representation thay đổi.
- [ ] Backend xử lý If-None-Match đúng.
- [ ] Backend xử lý If-Modified-Since đúng.
- [ ] Khi không đổi, backend trả 304 hợp lệ và không gửi body.
- [ ] Khi đổi, backend trả 200 cùng body và validator mới.
- [ ] 304 chứa metadata cần thiết để cập nhật freshness.
- [ ] Đồng hồ backend được đồng bộ nếu dùng Last-Modified.

### Bảo vệ dữ liệu

- [ ] Route private/account/payment không dùng shared cache.
- [ ] Request có Cookie/Authorization được bypass và không lưu theo policy.
- [ ] Response private, no-store, Set-Cookie, Vary: * được xử lý đúng.
- [ ] Không dùng proxy_ignore_headers để vô hiệu hóa bảo vệ cache tùy tiện.
- [ ] ETag không được coi là authorization.
- [ ] Stale chỉ được phép với dữ liệu có thể chấp nhận cũ.

### Vận hành và kiểm thử

- [ ] Đã kiểm thử MISS rồi HIT trước khi hết TTL.
- [ ] Đã kiểm thử stale entry và upstream 304.
- [ ] Đã kiểm thử nội dung thay đổi và upstream 200.
- [ ] Đã quan sát REVALIDATED, upstream_status=304 và body trả client.
- [ ] Đã kiểm thử backend không có validator.
- [ ] Đã kiểm thử backend timeout và stale policy nếu sử dụng.
- [ ] Cache lock được đặt theo concurrency/latency thực tế.
- [ ] Log có cache status, upstream status, peer và latency.
- [ ] Không log token/cookie/body nhạy cảm.
- [ ] Đã chạy nginx -t và reload đúng instance.
- [ ] Đã xác minh response thực tế sau thay đổi.

## 19. Tổng kết

**proxy_cache_revalidate on;** giúp Nginx tái kiểm tra cache entry đã hết freshness bằng conditional request tới upstream. ETag được gửi qua If-None-Match; Last-Modified được gửi qua If-Modified-Since. Khi backend trả 304, Nginx giữ body đã cache và cập nhật metadata. Khi backend trả 200, Nginx thay cache entry bằng representation mới.

Revalidation không tự bật cache, không tự tạo validator và không thay thế freshness policy. Cần có proxy_cache, cache key đúng, TTL phù hợp và backend phát validator ổn định. proxy_cache_lock giúp hạn chế nhiều request cùng cập nhật một key; proxy_cache_use_stale là chính sách riêng cho trường hợp backend lỗi hoặc đang update.

Đừng nhầm upstream 304 với HTTP error hoặc client-facing 304. Log có thể cho thấy upstream status 304 trong khi Nginx trả 200 cùng body cache cho client. Cũng đừng coi ETag là cơ chế bảo vệ dữ liệu cá nhân: response phụ thuộc user, cookie, token hoặc tenant vẫn cần bypass/tắt shared cache.

Một triển khai tốt cần kiểm thử cả hai nhánh: **nội dung không đổi thì upstream xác nhận 304 và Nginx dùng body cũ; nội dung thay đổi thì upstream trả 200 và cache được cập nhật**. Theo dõi cache status, upstream status, validators và body thực tế để chứng minh revalidation hoạt động đúng.

## Tài liệu tham khảo

- [NGINX — ngx_http_proxy_module: proxy_cache_revalidate](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_cache_revalidate)
- [NGINX — ngx_http_proxy_module: proxy_cache](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_cache)
- [NGINX — ngx_http_proxy_module: proxy_cache_valid](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_cache_valid)
- [NGINX — ngx_http_proxy_module: proxy_cache_lock](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_cache_lock)
- [NGINX — ngx_http_proxy_module: proxy_cache_use_stale](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_cache_use_stale)
- [RFC 9110 — HTTP Semantics: Conditional Requests](https://www.rfc-editor.org/rfc/rfc9110)
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111)
