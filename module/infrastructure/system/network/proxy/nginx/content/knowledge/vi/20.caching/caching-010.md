# Dùng proxy_cache_lock để giảm nhiều yêu cầu cùng tái tạo một nội dung

Một trang sản phẩm vừa hết hạn cache và cùng lúc có hàng trăm người truy cập. Nếu mọi request đều được chuyển tới backend để tạo lại cùng một nội dung, backend có thể phải thực hiện hàng trăm truy vấn database hoặc render trùng lặp. Hiện tượng này thường được gọi là **cache stampede** hoặc **thundering herd**.

Nginx có thể hạn chế tình huống đó bằng `proxy_cache_lock`. Khi bật khóa, request đầu tiên cho một cache key sẽ đi tới upstream để tạo cache entry. Các request khác có cùng key chờ kết quả được ghi vào cache thay vì đồng loạt tạo lại nội dung. Khi cache entry xuất hiện, những request đang chờ có thể sử dụng bản cache vừa tạo.

Bài thuộc chương **Bộ nhớ đệm** của module `NETWORK_PROXY_NGINX`. Module thực hành Nginx làm web server và reverse proxy với virtual host, `location`, `upstream`, cân bằng tải và TLS/HTTPS; nội dung mở rộng sang cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước backend. Trọng tâm ở đây là **cách dùng `proxy_cache_lock` để hợp nhất các cache miss đồng thời theo cùng cache key, cấu hình thời gian chờ/tuổi khóa và phối hợp với stale cache để giảm tải backend**.

Sau khi học, bạn có thể:

- Giải thích cache stampede và vì sao một cache miss đồng thời có thể làm backend quá tải.
- Phân biệt cache key, cache zone, cache entry và cache lock.
- Cấu hình `proxy_cache_lock`, `proxy_cache_lock_timeout` và `proxy_cache_lock_age`.
- Dự đoán request nào đi upstream, request nào chờ và request nào có thể vượt khóa.
- Phân biệt khóa khi tạo cache entry mới với cập nhật một entry đã hết hạn.
- Phối hợp `proxy_cache_use_stale`, `proxy_cache_background_update` và `proxy_cache_revalidate`.
- Thiết kế cache key an toàn, xử lý Authorization/Cookie và tránh rò rỉ dữ liệu giữa người dùng.
- Quan sát `HIT`, `MISS`, `BYPASS`, `EXPIRED`, `STALE`, `UPDATING` và `REVALIDATED`.
- Kiểm thử cache stampede bằng nhiều request đồng thời và đo số lần backend thực sự được gọi.

## 1. Cache stampede là gì?

Cache giúp Nginx trả response đã lưu mà không phải hỏi backend ở mỗi request. Khi một cache entry còn hiệu lực, nhiều client có thể cùng đọc nó.

Vấn đề xuất hiện khi cache entry chưa tồn tại hoặc đã hết hạn. Nếu nhiều request cùng đến trong một khoảng thời gian ngắn, mỗi request có thể thấy cache miss và cùng gửi request tới upstream.

Ví dụ, trang `/catalog/today` được yêu cầu 500 lần trong một giây. Nếu nội dung chưa có trong cache và mỗi request đều gọi backend, hệ thống có thể tạo 500 lần truy vấn cùng một dữ liệu. Trong khi đó, chỉ cần một lần tính toán để tạo response có thể dùng chung.

### 1.1. Trước khi có cache lock

```mermaid
sequenceDiagram
    participant C1 as Client 1
    participant C2 as Client 2
    participant C3 as Client 3
    participant N as Nginx cache
    participant B as Backend
    C1->>N: GET /catalog/today
    C2->>N: GET /catalog/today
    C3->>N: GET /catalog/today
    Note over N: Cả ba cùng MISS
    N->>B: Request 1
    N->>B: Request 2
    N->>B: Request 3
    B-->>N: Response 1
    B-->>N: Response 2
    B-->>N: Response 3
    N-->>C1: Response
    N-->>C2: Response
    N-->>C3: Response
```

Các request không nhất thiết đến đúng cùng một thời điểm. Chỉ cần chúng đến trước khi cache entry được tạo xong là backend có thể nhận nhiều công việc trùng lặp.

### 1.2. Sau khi bật proxy_cache_lock

```mermaid
sequenceDiagram
    participant C1 as Client 1
    participant C2 as Client 2
    participant C3 as Client 3
    participant N as Nginx cache + lock
    participant B as Backend
    C1->>N: GET /catalog/today
    C2->>N: GET /catalog/today
    C3->>N: GET /catalog/today
    Note over N: Cùng cache key, chưa có entry
    N->>B: Chỉ request đầu tiên điền cache
    C2->>N: Chờ cache entry/lock
    C3->>N: Chờ cache entry/lock
    B-->>N: Response được lưu cache
    N-->>C1: Response từ upstream
    N-->>C2: Response từ cache
    N-->>C3: Response từ cache
```

Khi response đầu tiên được lưu thành công, những request chờ có thể đọc cùng cache entry. Backend chỉ cần xử lý một lần cho key đó trong tình huống bình thường.

### 1.3. Vì sao stampede nguy hiểm?

- Backend nhận nhiều truy vấn giống nhau và tiêu thụ CPU, memory, connection pool.
- Database có thể bị dồn tải bởi các truy vấn đọc trùng lặp.
- Response chậm làm thời gian chờ của client tăng.
- Khi backend chậm hơn, cửa sổ cache miss kéo dài và nhiều request tiếp tục tham gia.
- Retry ở client hoặc nhiều proxy có thể làm tải tăng theo cấp số nhân.
- Một endpoint nóng có thể ảnh hưởng các endpoint khác dùng chung backend.

Cache lock giảm công việc trùng lặp theo cache key. Nó không sửa được truy vấn backend vốn chậm, không giới hạn tổng request tới mọi URL và không thay thế capacity planning.

## 2. Những khái niệm cần phân biệt

| Khái niệm | Ý nghĩa |
| --- | --- |
| Cache zone | Vùng cache có shared memory index và thư mục lưu response trên đĩa |
| Cache key | Khóa định danh response; các request có cùng key dùng chung một cache entry |
| Cache entry | Response đã lưu cùng metadata và thời hạn hiệu lực |
| Cache miss | Không tìm thấy entry phù hợp hoặc entry không thể dùng |
| Cache lock | Khóa điều phối request nào được phép đi upstream để tạo entry mới cho key |
| Lock owner | Request đang được phép lấy response từ upstream để điền cache |
| Waiting request | Request cùng key chờ entry xuất hiện hoặc chờ lock timeout |
| Origin/upstream | Backend tạo response khi cache không có bản phù hợp |
| Stale response | Response đã quá hạn nhưng được phép tiếp tục phục vụ theo chính sách |

### 2.1. Cache lock gắn với cache key

`proxy_cache_lock` không khóa toàn bộ cache zone hoặc toàn bộ website. Nó điều phối request theo cache key được tạo bởi `proxy_cache_key`.

Ví dụ:

```nginx
proxy_cache_key "$scheme$proxy_host$request_uri";
```

Các request cùng scheme, upstream host và URI đầy đủ (bao gồm query string) sẽ có cùng key theo biểu thức này. Request tới `/catalog/today?page=1` và `/catalog/today?page=2` là hai key khác nhau.

Nếu cache key chứa biến thay đổi theo từng request như request ID, timestamp hoặc một cookie ngẫu nhiên, các request tưởng như giống nhau sẽ có key khác nhau và không được hợp nhất bởi cùng một lock.

### 2.2. Cache lock không phải distributed lock

Cache zone dùng shared memory để chia sẻ trạng thái giữa worker processes của cùng một Nginx instance. Các worker trong instance đó có thể phối hợp trên cache zone chung.

Nếu có ba máy Nginx độc lập, mỗi máy có cache zone riêng, thì mỗi máy có thể có một lock owner cho cùng một URL. `proxy_cache_lock` không tạo khóa phân tán xuyên nhiều host và không thay thế distributed coordination system.

## 3. Bật proxy_cache_lock

Ba directive liên quan:

```nginx
proxy_cache_lock on;
proxy_cache_lock_timeout 5s;
proxy_cache_lock_age 5s;
```

| Directive | Default | Tác dụng |
| --- | --- | --- |
| `proxy_cache_lock` | `off` | Chỉ cho một request tại một thời điểm điền cache entry mới cho cùng cache key |
| `proxy_cache_lock_timeout` | `5s` | Thời gian request chờ khóa; hết thời gian thì request được chuyển tới upstream nhưng response đó không được lưu cache |
| `proxy_cache_lock_age` | `5s` | Nếu request gần nhất đang điền cache chưa hoàn tất trong khoảng thời gian này, Nginx có thể cho thêm một request đi upstream |

`proxy_cache_lock` xuất hiện từ Nginx 1.1.12. `proxy_cache_lock_age` xuất hiện từ 1.7.8. Hãy kiểm tra phiên bản Nginx thực tế nếu cấu hình phải chạy trên binary cũ.

### 3.1. Điều gì xảy ra với request đầu tiên?

Khi cache key chưa có entry:

1. Request đầu tiên lấy quyền đi upstream để lấy response.
2. Nginx nhận response và kiểm tra response có thể cache hay không.
3. Nếu cacheable, Nginx ghi response vào cache.
4. Những request đang chờ cùng key có thể sử dụng entry mới.
5. Lock được giải phóng khi quá trình điền cache hoàn tất hoặc không còn giữ được lock.

Nếu upstream trả response không cacheable, ví dụ response có chính sách không lưu cache, thì không có cache entry mới để các request sau dùng. Cache lock không thể biến response không cacheable thành cacheable.

### 3.2. Điều gì xảy ra với các request còn lại?

Các request có cùng cache key trong khi một request đang điền entry sẽ chờ:

- Nếu cache entry xuất hiện trước khi hết thời gian chờ, chúng có thể nhận response từ cache.
- Nếu hết `proxy_cache_lock_timeout`, request đó được gửi tới upstream.
- Response từ request vượt timeout này sẽ không được lưu vào cache theo cơ chế lock timeout hiện hành.

Vì vậy, `proxy_cache_lock_timeout` là giới hạn chờ, không phải timeout của backend và cũng không phải thời gian sống của cache entry.

### 3.3. Sơ đồ thời gian

Giả sử backend mất 3 giây để tạo response, `proxy_cache_lock_timeout` là 10 giây và `proxy_cache_lock_age` là 30 giây:

```text
Thời gian     0s          1s          2s          3s
              |-----------|-----------|-----------|
Request A     MISS -> upstream -----------------> cache write
Request B       MISS -> wait -------------------> cache read
Request C        MISS -> wait ------------------> cache read
Backend       [--------- tạo response ---------]
Lock          [------------- held -------------]
Kết quả       1 upstream fill, các request chờ dùng cache
```

Đây là tình huống lý tưởng: response được tạo trước khi lock timeout hoặc lock age kích hoạt.

## 4. Phân biệt lock_timeout và lock_age

Hai directive này giải quyết hai tình huống khác nhau. Không nên xem chúng là hai cách viết của cùng một timeout.

### 4.1. proxy_cache_lock_timeout: giới hạn thời gian request chờ

Ví dụ:

```nginx
proxy_cache_lock on;
proxy_cache_lock_timeout 4s;
```

Nếu request chờ khóa quá 4 giây, Nginx chuyển request đó tới upstream. Response của request vượt lock timeout sẽ không được lưu cache.

Hệ quả:

- Client không phải chờ vô hạn để một request khác hoàn tất.
- Backend có thể nhận thêm request nếu việc tạo cache entry quá chậm.
- Các request vượt timeout có thể làm giảm hiệu quả chống stampede.
- Tăng timeout có thể giảm request trùng lặp nhưng tăng thời gian client phải chờ.

Chọn giá trị dựa trên thời gian tạo response thực tế, p95/p99 latency, timeout upstream và SLA của client. Không đặt timeout quá dài chỉ để ép mọi request phải chờ.

### 4.2. proxy_cache_lock_age: cho phép thêm một request khi fill quá lâu

Ví dụ:

```nginx
proxy_cache_lock on;
proxy_cache_lock_age 15s;
```

Nếu request gần nhất được gửi tới upstream để điền cache vẫn chưa hoàn tất sau 15 giây, Nginx có thể gửi thêm một request tới upstream. Đây là van an toàn khi lock owner bị treo hoặc backend xử lý bất thường lâu.

`proxy_cache_lock_age` không có nghĩa cứ mỗi 15 giây mọi request chờ đều được gửi tới backend. Nó cho phép thêm một request điền cache khi request trước vẫn chưa hoàn tất trong khoảng tuổi khóa quy định.

### 4.3. Bảng so sánh

| Tình huống | Directive chi phối | Hành vi |
| --- | --- | --- |
| Request mới cùng key trong lúc đang fill | `proxy_cache_lock on` | Chờ thay vì lập tức đi upstream |
| Chờ quá lâu | `proxy_cache_lock_timeout` | Request được gửi upstream; response của nó không được cache |
| Request fill ban đầu chạy quá lâu | `proxy_cache_lock_age` | Có thể cho thêm một request đi upstream |
| Backend trả response không cacheable | Cache policy/response headers | Không có entry mới để waiter dùng |
| Cache entry đã hết hạn | Stale/revalidation policy | Cần xem `proxy_cache_use_stale`, background update và revalidate |

### 4.4. Ví dụ chọn giá trị

Giả sử endpoint tạo trang tổng hợp thường mất 800 ms, p99 khoảng 2 giây:

```nginx
proxy_cache_lock on;
proxy_cache_lock_timeout 5s;
proxy_cache_lock_age 10s;
```

Các giá trị trên chỉ là ví dụ. Lock timeout 5 giây cho phép request chờ lâu hơn p99 thông thường; lock age 10 giây tạo cơ hội cho một request bổ sung nếu lock owner bị kéo dài bất thường.

Nếu upstream có timeout 3 giây mà lock timeout đặt 30 giây, request chờ có thể sống lâu hơn nhiều so với thời gian backend được phép xử lý. Hãy phối hợp các timeout và kiểm tra hành vi khi backend chậm.

## 5. Cấu hình cache zone và lock hoàn chỉnh

`proxy_cache_path` khai báo nơi lưu cache và shared memory zone. `proxy_cache` bật cache trong location. `proxy_cache_lock` điều phối cache fill cho cùng key.

Ví dụ:

```nginx
http {
    proxy_cache_path /var/cache/nginx/content
        levels=1:2
        keys_zone=content_cache:20m
        max_size=2g
        inactive=60m
        use_temp_path=off;

    upstream catalog_backend {
        server 127.0.0.1:8080;
    }

    server {
        listen 80;
        server_name shop.example.test;

        location /catalog/ {
            proxy_pass http://catalog_backend;

            proxy_cache content_cache;
            proxy_cache_key "$scheme$proxy_host$request_uri";

            proxy_cache_lock on;
            proxy_cache_lock_timeout 10s;
            proxy_cache_lock_age 30s;

            proxy_cache_valid 200 5m;
            proxy_cache_valid 404 30s;

            add_header X-Cache-Status $upstream_cache_status always;
        }
    }
}
```

Trong ví dụ:

- `proxy_cache_path` tạo cache file ở `/var/cache/nginx/content`.
- `keys_zone=content_cache:20m` tạo vùng shared memory tên `content_cache`.
- `max_size=2g` đặt giới hạn kích thước cache trên đĩa do cache manager quản lý.
- `inactive=60m` loại các entry không được truy cập trong khoảng thời gian này, bất kể entry còn fresh hay đã stale.
- `proxy_cache content_cache` bật cache zone trong location.
- `proxy_cache_key` định danh response.
- `proxy_cache_lock on` hợp nhất các cache miss đồng thời cùng key.
- `proxy_cache_valid` quy định thời gian cache cho các HTTP status được chỉ định.
- `X-Cache-Status` giúp quan sát trạng thái cache.

### 5.1. Phân biệt inactive và cache validity

`inactive` không phải TTL. `proxy_cache_valid` và cache headers xác định response còn fresh trong bao lâu; `inactive` xác định một cache item bị bỏ nếu không được truy cập trong khoảng thời gian đó.

Một entry có thể hết hạn sau 5 phút nhưng vẫn nằm trên đĩa để được revalidate hoặc cập nhật. Ngược lại, một entry có TTL dài vẫn có thể bị xóa nếu không được truy cập trong khoảng `inactive`.

### 5.2. Quyền filesystem và cache path

Nginx worker phải có quyền ghi file cache và đọc lại file cache; cache manager cũng cần quyền quản lý thư mục. Hãy tạo thư mục, owner/group và permission theo user chạy Nginx.

`use_temp_path=off` đặt file tạm trong cache path để tránh copy giữa hai filesystem khi hoàn tất ghi cache. Chỉ dùng khi cache path có đủ dung lượng và phù hợp với chính sách filesystem.

### 5.3. Cache zone chia sẻ giữa worker, không chia sẻ giữa máy chủ

Các worker của cùng instance sử dụng metadata cache zone chung. Nếu nhiều Nginx instance chạy trên nhiều host, mỗi instance có thể có cache và lock riêng. Muốn tránh nhiều origin fill giữa các node, cần thiết kế routing/consistent affinity hoặc một cache/distributed coordination layer khác; `proxy_cache_lock` tự nó không phải distributed lock.

## 6. Cache key quyết định request nào được hợp nhất

Cache lock chỉ có tác dụng khi các request thực sự có cùng cache key. Thiết kế key sai có thể làm lock không hiệu quả hoặc gây trả nhầm dữ liệu.

### 6.1. Key mặc định

Theo proxy module, cache key mặc định có dạng gần với:

```nginx
proxy_cache_key $scheme$proxy_host$request_uri;
```

`$request_uri` chứa URI ban đầu cùng query string. Vì vậy `/product?id=1` và `/product?id=2` mặc định là hai cache key khác nhau.

### 6.2. Key quá chi tiết làm giảm hiệu quả lock

Ví dụ không nên thêm request ID:

```nginx
proxy_cache_key "$scheme$proxy_host$request_uri$request_id";
```

Mỗi request có request ID khác nhau, do đó mỗi request tạo key khác nhau. Không có request nào cùng key để lock hợp nhất.

Tương tự, nếu thêm timestamp hiện tại hoặc nonce vào key, cache hit ratio gần như mất tác dụng.

### 6.3. Key quá rộng có thể gây rò rỉ dữ liệu

Ví dụ nguy hiểm:

```nginx
# Nguy hiểm nếu response phụ thuộc query string:
proxy_cache_key "$scheme$proxy_host$uri";
```

Ở đây `$uri` không chứa query string. Hai request có query khác nhau có thể dùng cùng key dù backend tạo nội dung khác nhau.

Với nội dung cá nhân hóa, key cần phản ánh mọi yếu tố làm thay đổi representation hoặc phải bypass cache. Không đưa token thô hoặc thông tin bí mật vào cache key/log nếu không cần.

### 6.4. Cookie, Authorization và response riêng tư

Không cache chung response phụ thuộc user identity nếu cache key không cô lập từng người dùng. Một cấu hình an toàn thận trọng có thể bypass lookup và không lưu response khi có Authorization hoặc Cookie:

```nginx
location /api/ {
    proxy_pass http://application;

    proxy_cache content_cache;
    proxy_cache_key "$scheme$proxy_host$request_uri";

    proxy_cache_bypass $http_authorization $http_cookie;
    proxy_no_cache      $http_authorization $http_cookie;

    proxy_cache_lock on;
}
```

Hai directive có vai trò khác nhau:

- `proxy_cache_bypass`: không lấy response từ cache cho request phù hợp điều kiện.
- `proxy_no_cache`: không lưu response upstream vào cache nếu điều kiện đúng.

Dùng cả hai để tránh trường hợp request cá nhân hóa bỏ qua cache lookup nhưng response của nó lại được lưu làm cache chung cho request khác. Trong ứng dụng thật, có thể dùng biến/map để chỉ bypass với cookie phiên hoặc header xác thực cụ thể thay vì bypass mọi Cookie.

### 6.5. Set-Cookie và Vary

Theo mặc định, response upstream có `Set-Cookie` không được cache. Response có `Vary: *` cũng không được cache. Nếu response có `Vary` khác, Nginx xét các request header tương ứng khi lưu/tra cache.

Không dùng `proxy_ignore_headers Set-Cookie` hoặc `proxy_ignore_headers Vary` để ép cache khi chưa đánh giá nguy cơ chia sẻ dữ liệu. Cache lock không thể sửa một cache key/representation sai; nó chỉ hợp nhất request cùng key.
## 7. Cache entry hết hạn: stale, background update và revalidation

Cache miss do chưa từng có entry và cache entry đã hết hạn là hai trạng thái khác nhau. Với entry hết hạn, Nginx có thể còn giữ response cũ trên đĩa. Nếu chính sách cho phép dùng stale, Nginx có thể tiếp tục phục vụ response đó trong lúc backend tạo bản mới.

### 7.1. proxy_cache_use_stale

Directive này chỉ định trường hợp Nginx được phép dùng response stale:

```nginx
proxy_cache_use_stale error timeout updating
    http_500 http_502 http_503 http_504;
```

Ví dụ cho phép dùng stale khi:

- Không thể giao tiếp với upstream do lỗi hoặc timeout.
- Cache entry đang được cập nhật (updating).
- Upstream trả một số HTTP status lỗi được chỉ định.

Không bật http_403 hoặc http_404 một cách tùy tiện. Nếu backend trả lỗi quyền truy cập hoặc tài nguyên không tồn tại, trả stale có thể che giấu thay đổi nghiệp vụ hoặc quyền vừa bị thu hồi.

### 7.2. proxy_cache_background_update

`proxy_cache_background_update on` cho phép Nginx bắt đầu một background subrequest để cập nhật cache entry đã hết hạn, trong khi client nhận response stale.

Directive này cần được phối hợp với `proxy_cache_use_stale updating` để cho phép dùng stale trong lúc entry đang được cập nhật:

```nginx
location /catalog/ {
    proxy_pass http://catalog_backend;

    proxy_cache content_cache;
    proxy_cache_key "$scheme$proxy_host$request_uri";
    proxy_cache_valid 200 5m;

    proxy_cache_use_stale error timeout updating
        http_500 http_502 http_503 http_504;

    proxy_cache_background_update on;
    proxy_cache_revalidate on;
}
```

Khi entry hết hạn và có request tới:

1. Nginx có thể trả bản stale cho client.
2. Một background subrequest được gửi tới upstream để cập nhật entry.
3. Những request tiếp theo có thể tiếp tục dùng stale trong khi update diễn ra.
4. Khi response mới được lưu, các request sau nhận bản fresh.

Đây là cơ chế stale-while-revalidate ở phía Nginx. Nó giảm latency của request đầu tiên sau khi cache hết hạn, đồng thời tránh dồn nhiều request vào backend nếu cấu hình stale/update phù hợp.

### 7.3. proxy_cache_revalidate

`proxy_cache_revalidate on` cho phép Nginx xác thực lại một cache entry đã hết hạn bằng conditional request sử dụng `If-Modified-Since` và `If-None-Match`.

Nếu backend có `Last-Modified` hoặc `ETag` và nội dung không đổi, backend có thể trả `304 Not Modified`. Nginx có thể tiếp tục sử dụng body đã lưu trong cache thay vì tải lại toàn bộ response.

Ví dụ response ban đầu:

```http
HTTP/1.1 200 OK
ETag: "catalog-v42"
Last-Modified: Tue, 01 Dec 2026 10:00:00 GMT
Cache-Control: public, max-age=60
```

Khi entry hết hạn, Nginx có thể gửi conditional request:

```http
If-None-Match: "catalog-v42"
If-Modified-Since: Tue, 01 Dec 2026 10:00:00 GMT
```

Nếu nội dung không đổi, upstream trả 304 và Nginx xác thực lại entry cũ. Nếu nội dung thay đổi, upstream trả response mới.

### 7.4. Cache lock và background update giải quyết hai giai đoạn khác nhau

| Tình huống | Cơ chế phù hợp |
| --- | --- |
| Chưa có cache entry, nhiều request cùng MISS | `proxy_cache_lock on` |
| Một request đang tạo entry mới, request cùng key đến sau | `proxy_cache_lock_timeout` điều khiển thời gian chờ |
| Request fill chạy quá lâu | `proxy_cache_lock_age` có thể cho thêm một request đi upstream |
| Entry đã hết hạn nhưng có thể phục vụ bản cũ | `proxy_cache_use_stale` |
| Muốn trả stale trong khi cập nhật nền | `proxy_cache_background_update on` kết hợp `proxy_cache_use_stale updating` |
| Muốn hỏi backend xem nội dung cũ có thay đổi không | `proxy_cache_revalidate on` với ETag/Last-Modified |

Đừng mặc định bật stale cho mọi dữ liệu. Nội dung danh mục công khai thường có thể chấp nhận cũ vài giây hoặc vài phút; dữ liệu số dư, quyền truy cập hoặc trạng thái thanh toán có thể cần luôn lấy dữ liệu mới.

## 8. Bypass, no-cache và điều kiện lưu response

Cache lock chỉ hữu ích nếu response có thể được lưu. Cần hiểu các directive quyết định đọc cache và ghi cache.

### 8.1. proxy_cache_bypass

`proxy_cache_bypass` quyết định khi nào request không được đọc response từ cache.

```nginx
proxy_cache_bypass $http_authorization;
```

Nếu request có Authorization header, Nginx bỏ qua cache lookup và chuyển request tới upstream.

### 8.2. proxy_no_cache

`proxy_no_cache` quyết định khi nào response nhận từ upstream không được lưu vào cache.

```nginx
proxy_no_cache $http_authorization;
```

Nếu request có Authorization, response upstream không được ghi vào cache.

### 8.3. Vì sao thường cần cả hai?

Chỉ dùng bypass có thể tạo tình huống:

1. Request có Authorization bỏ qua cache.
2. Backend trả response riêng tư.
3. Response vẫn được lưu vào cache nếu không có điều kiện `proxy_no_cache`.
4. Request công khai sau đó có thể nhận response riêng tư từ cache nếu cùng key.

Vì vậy, với endpoint có thể nhận dữ liệu cá nhân hóa, thường cấu hình cả hai:

```nginx
proxy_cache_bypass $http_authorization $http_cookie;
proxy_no_cache      $http_authorization $http_cookie;
```

Đây là cấu hình bảo thủ. Với ứng dụng có cookie analytics hoặc cookie không liên quan tới nội dung, có thể dùng `map` để xác định cookie phiên cụ thể nhằm tránh bypass cache quá rộng.

### 8.4. Những response không nên cache

Thông thường cần tránh cache:

- Response có dữ liệu phụ thuộc người dùng mà cache key không cô lập user.
- Response có token, session hoặc nội dung bí mật.
- Response chứa `Set-Cookie` khi cookie đại diện cho session mới.
- Response có `Cache-Control: private` hoặc `no-store`.
- Response `Vary: *`.
- Response lỗi tạm thời nếu chính sách không cho phép lưu lỗi.

Nginx xử lý `Cache-Control`, `Expires`, `Set-Cookie`, `Vary` và `X-Accel-Expires` từ upstream theo mặc định. Không bỏ qua các header này nếu chưa hiểu tác động tới cache safety.

### 8.5. proxy_cache_methods và proxy_cache_min_uses

Mặc định Nginx cache các method GET và HEAD. Nếu mở rộng cache method, cần xem xét semantics idempotency và việc response phụ thuộc request body.

```nginx
proxy_cache_methods GET HEAD;
proxy_cache_min_uses 2;
```

`proxy_cache_min_uses 2` yêu cầu response được yêu cầu ít nhất hai lần trước khi được lưu cache. Điều này có thể tránh cache những URL hiếm khi truy cập, nhưng cũng có nghĩa các request đầu tiên vẫn phải đi upstream.

`proxy_cache_lock` không làm request đầu tiên trở thành HIT; nó điều phối việc tạo entry khi response đủ điều kiện cache.

## 9. Quan sát trạng thái cache

Biến `$upstream_cache_status` cho biết Nginx đã sử dụng cache theo cách nào. Có thể đưa biến này vào response header trong môi trường staging hoặc vào access log.

Ví dụ:

```nginx
add_header X-Cache-Status $upstream_cache_status always;
```

Các trạng thái thường gặp:

| Trạng thái | Ý nghĩa |
| --- | --- |
| `MISS` | Không có response phù hợp trong cache; Nginx lấy từ upstream. Response có thể được cache. |
| `BYPASS` | Request bỏ qua cache theo điều kiện `proxy_cache_bypass`; response có thể vẫn được lưu nếu `proxy_no_cache` không ngăn. |
| `EXPIRED` | Cache entry đã hết hạn; Nginx lấy response mới từ upstream. |
| `STALE` | Nginx trả response cũ theo chính sách `proxy_cache_use_stale`. |
| `UPDATING` | Nginx trả stale vì entry đang được cập nhật và stale updating được cho phép. |
| `REVALIDATED` | Entry hết hạn được xác thực lại thành công với upstream, thường qua conditional request. |
| `HIT` | Response được phục vụ từ cache còn hiệu lực. |

`MISS` không có nghĩa cache không được lưu. Nó chỉ cho biết request hiện tại không lấy được response từ cache; sau khi upstream trả response cacheable, response có thể được ghi vào cache để request sau nhận `HIT`.

### 9.1. Log cache status

```nginx
log_format cache_log
    '$remote_addr [$time_iso8601] '
    '"$request" status=$status '
    'cache=$upstream_cache_status '
    'upstream=$upstream_addr '
    'upstream_status=$upstream_status '
    'request_time=$request_time '
    'upstream_time=$upstream_response_time '
    'bytes=$body_bytes_sent';

access_log /var/log/nginx/cache-access.log cache_log;
```

Log này giúp phân biệt request được phục vụ từ cache hay từ backend, đồng thời so sánh latency và upstream address.

### 9.2. Header debug chỉ dùng có kiểm soát

`X-Cache-Status` hữu ích khi kiểm thử, nhưng không nhất thiết phải công khai cho mọi client trong production. Nếu giữ header, tránh đưa cache key, filesystem path hoặc dữ liệu nội bộ vào response.

Có thể dùng access log nội bộ để theo dõi cache status và chỉ bật header ở staging hoặc endpoint kiểm thử.
## 10. Những giới hạn của proxy_cache_lock

Cache lock giảm trùng lặp, nhưng không đảm bảo chỉ có đúng một request trong mọi điều kiện.

### 10.1. Lock timeout có thể tạo thêm upstream request

Khi request chờ quá `proxy_cache_lock_timeout`, nó được chuyển tới upstream và response không được lưu cache. Nếu backend chậm hơn timeout, nhiều waiter có thể lần lượt vượt lock và tạo thêm tải.

### 10.2. Lock age có thể cho phép thêm request fill

Nếu request fill gần nhất chưa hoàn tất sau `proxy_cache_lock_age`, Nginx có thể cho thêm một request tới upstream. Điều này tránh bị khóa bởi một request treo vô hạn, nhưng cũng có thể tạo hai lần tính toán cùng key.

### 10.3. Response không cacheable không tạo được kết quả dùng chung

Nếu upstream trả `Cache-Control: no-store`, `Set-Cookie`, `Vary: *` hoặc response không thuộc status được cache, Nginx không tạo entry như mong đợi. Những request sau vẫn có thể phải gọi upstream.

### 10.4. Lock không bảo vệ backend khỏi mọi loại tải

Các cache key khác nhau có các lock khác nhau. Một đợt truy cập đồng thời tới hàng nghìn URL mới vẫn có thể tạo hàng nghìn origin requests. Cache lock không phải rate limiter toàn cục.

### 10.5. Nhiều Nginx instance có thể cùng tạo cache

Cache lock phối hợp trong phạm vi cache zone của một instance. Khi load balancer phân phối request qua nhiều node cache độc lập, mỗi node có thể phải tự fill cache. Muốn giảm trùng lặp xuyên node cần cache topology, routing hoặc coordination phù hợp.

### 10.6. Lock không giải quyết invalidation và nội dung thay đổi

Nếu backend cập nhật dữ liệu nhưng cache vẫn fresh, lock không làm cache tự hết hạn. Cần TTL, versioned URL, purge/invalidation hoặc revalidation theo chính sách dữ liệu.

### 10.7. Lock không thay thế giới hạn concurrency và capacity

Nếu có hàng nghìn cache key khác nhau cùng miss, mỗi key vẫn có thể có một lock owner riêng. Dùng rate limiting, upstream connection limits, queue ở ứng dụng hoặc cơ chế bảo vệ backend nếu cần giới hạn tải tổng thể.

## 11. Lab: quan sát cache stampede có và không có lock

Lab dùng một Python HTTP origin chậm và một Nginx instance riêng trên loopback. Backend tăng bộ đếm mỗi khi được gọi và trả generation ID trong response. Khi nhiều request đồng thời cùng hỏi một URL:

- Không bật lock: backend có thể nhận nhiều request cho cùng key.
- Bật lock: một request tạo cache entry; các request cùng key chờ và dùng cache khi response đã được ghi.

Lab chạy trên Linux VM/container có Nginx và Python 3. Không dùng listener này cho production.

### 11.1. Tạo origin backend chậm

Tạo file `slow_origin.py`:

```python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Lock
from datetime import datetime, timezone
import time

counter = 0
counter_lock = Lock()


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        global counter

        with counter_lock:
            counter += 1
            generation = counter

        print(
            f"origin_request={generation} "
            f"path={self.path} "
            f"time={datetime.now(timezone.utc).isoformat()}",
            flush=True,
        )

        # Giả lập backend tạo nội dung tốn thời gian.
        time.sleep(3)

        body = (
            f"origin_generation={generation}\n"
            f"generated_at={datetime.now(timezone.utc).isoformat()}\n"
        ).encode()

        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "public, max-age=30")
        self.send_header("X-Origin-Generation", str(generation))
        self.end_headers()
        self.wfile.write(body)


server = ThreadingHTTPServer(("127.0.0.1", 18090), Handler)
print("Slow origin listening on 127.0.0.1:18090", flush=True)
server.serve_forever()
```

Chạy origin:

```bash
python3 slow_origin.py
```

Mỗi lần backend nhận request, terminal hiển thị một dòng `origin_request`. Đây là cách đếm số lần origin được gọi trong lab.

### 11.2. Tạo Nginx cache instance riêng

Tạo thư mục lab:

```bash
mkdir -p nginx-cache-lab/logs
mkdir -p nginx-cache-lab/cache
```

Tạo file `nginx-cache-lab/nginx.conf`:

```nginx
worker_processes 1;
pid logs/nginx.pid;
error_log logs/error.log info;

events {
    worker_connections 512;
}

http {
    proxy_cache_path cache
        levels=1:2
        keys_zone=lab_cache:10m
        max_size=100m
        inactive=10m
        use_temp_path=off;

    log_format cache_lab
        'request="$request" status=$status '
        'cache=$upstream_cache_status '
        'upstream="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'request_time=$request_time '
        'upstream_time="$upstream_response_time"';

    access_log logs/access.log cache_lab;

    upstream slow_origin {
        server 127.0.0.1:18090;
    }

    server {
        listen 127.0.0.1:18091;
        server_name localhost;

        location /locked {
            proxy_pass http://slow_origin;

            proxy_cache lab_cache;
            proxy_cache_key "$scheme$proxy_host$request_uri";
            proxy_cache_valid 200 30s;

            proxy_cache_lock on;
            proxy_cache_lock_timeout 10s;
            proxy_cache_lock_age 30s;

            add_header X-Cache-Status $upstream_cache_status always;
        }

        location /unlocked {
            proxy_pass http://slow_origin;

            proxy_cache lab_cache;
            proxy_cache_key "$scheme$proxy_host$request_uri";
            proxy_cache_valid 200 30s;

            proxy_cache_lock off;

            add_header X-Cache-Status $upstream_cache_status always;
        }
    }
}
```

Đường dẫn cache và log tương đối theo prefix của Nginx lab. Chạy instance này riêng để không thay đổi cấu hình đang phục vụ website khác.

### 11.3. Kiểm tra và khởi động Nginx lab

Từ thư mục cha chứa `nginx-cache-lab`:

```bash
nginx -p "$PWD/nginx-cache-lab/" -c nginx.conf -t
nginx -p "$PWD/nginx-cache-lab/" -c nginx.conf
```

Nếu Nginx yêu cầu prefix tuyệt đối, dùng đường dẫn tuyệt đối tới thư mục lab. Xác nhận listener `127.0.0.1:18091` đang hoạt động.

### 11.4. Thử nhiều request đồng thời khi không bật lock

Dùng một URL mới để chắc chắn cache đang MISS:

```bash
seq 1 20 | xargs -P20 -I{} curl -sS \
  -o /dev/null \
  -w "request={} status=%{http_code}\n" \
  "http://127.0.0.1:18091/unlocked?run=first"
```

Quan sát terminal Python. Nếu các request thực sự chồng lấn trong lúc origin sleep 3 giây, backend sẽ nhận nhiều request cùng URI. Số lượng thực tế phụ thuộc lịch chạy và thời điểm các client được khởi tạo.

### 11.5. Thử nhiều request đồng thời khi bật lock

Dùng một cache key mới:

```bash
seq 1 20 | xargs -P20 -I{} curl -sS \
  -D - \
  -o /dev/null \
  "http://127.0.0.1:18091/locked?run=first" \
  | grep -Ei "HTTP/|X-Cache-Status|X-Origin-Generation"
```

Với origin mất 3 giây, lock timeout 10 giây và lock age 30 giây, kỳ vọng chỉ một request cần tạo response ở origin trong đợt MISS thông thường. Các request chờ sẽ nhận response từ cache khi entry đã được ghi.

Đối chiếu terminal Python: số dòng `origin_request` cho URL `/locked?run=first` cho biết số lần backend được gọi.

### 11.6. Gọi lại để quan sát HIT

Sau khi cache entry đã được tạo:

```bash
curl -i "http://127.0.0.1:18091/locked?run=first"
```

Kỳ vọng `X-Cache-Status: HIT`. Terminal Python không tăng thêm request counter cho lần gọi này.

### 11.7. So sánh hai location bằng key riêng

Location `/locked` và `/unlocked` dùng cùng cache zone nhưng URI khác nhau, nên tạo cache key khác nhau. Điều này giúp so sánh mà không cần xóa cache giữa hai phép thử.

Để thử lại, đổi giá trị query `run=second`, `run=third`... Mỗi giá trị query tạo key mới theo cache key đang dùng.

### 11.8. Thử lock timeout ngắn

Đổi tạm:

```nginx
proxy_cache_lock_timeout 1s;
```

Origin vẫn mất 3 giây. Gửi nhiều request đồng thời vào một key mới. Một số waiter có thể vượt lock timeout, được chuyển tới origin và response của các request vượt timeout không được lưu cache.

Quan sát terminal Python và access log để thấy số origin requests tăng. Khôi phục timeout phù hợp sau khi thử.

### 11.9. Thử cache entry hết hạn và stale update

Trong location `/locked`, thêm:

```nginx
proxy_cache_use_stale updating error timeout;
proxy_cache_background_update on;
proxy_cache_revalidate on;
```

Tạo entry, chờ quá 30 giây rồi gọi lại. Khi stale policy cho phép, Nginx có thể trả response cũ trong khi background subrequest cập nhật cache. Quan sát `UPDATING`/`STALE` trong access log và `HIT` sau khi entry mới được ghi.

Kết quả chính xác phụ thuộc thời điểm request tới và trạng thái update. Đây là phép thử cho stale/background update, khác với cache miss đầu tiên được xử lý bởi cache lock.

### 11.10. Dừng lab

Dừng Nginx lab:

```bash
nginx -p "$PWD/nginx-cache-lab/" -c nginx.conf -s quit
```

Dừng Python origin bằng Ctrl+C. Chỉ xóa thư mục lab sau khi xác nhận đúng đường dẫn và không chứa dữ liệu cần giữ.
## 12. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Backend vẫn nhận nhiều request cùng key | Lock chưa bật, cache key khác nhau hoặc response không cacheable | Kiểm tra `proxy_cache_lock`, `proxy_cache_key`, cache status và response headers |
| Các request cùng URL vẫn có nhiều MISS | Query string, scheme hoặc proxy host khác nhau làm key khác | Ghi key logic và so sánh request URI đầy đủ |
| Waiter đi upstream sau vài giây | `proxy_cache_lock_timeout` hết hạn | Kiểm tra timeout và latency origin |
| Có thêm một request fill khi origin rất chậm | `proxy_cache_lock_age` đã đạt | So sánh thời gian origin và lock age |
| Response MISS không được lưu | Cache-Control/no-store, Set-Cookie, Vary:* hoặc status không được cache | Kiểm tra upstream response headers và `proxy_cache_valid` |
| Request có Authorization nhận dữ liệu cache không đúng | Thiếu bypass/no-cache hoặc key không cô lập user | Bypass lookup và ngăn lưu response cá nhân hóa |
| BYPASS nhưng response vẫn xuất hiện ở cache | Có `proxy_cache_bypass` nhưng không có `proxy_no_cache` | Kiểm tra hai directive cùng điều kiện |
| Entry hết hạn làm backend tăng tải | Chưa cấu hình stale/background update hoặc revalidation | Đánh giá `proxy_cache_use_stale`, `proxy_cache_background_update`, ETag |
| Không thấy UPDATING | Chưa bật background update hoặc stale updating | Kiểm tra cả hai directive và trạng thái entry expired |
| Cache lock không phối hợp giữa hai Nginx node | Mỗi node có cache zone độc lập | Thiết kế routing/cache topology hoặc coordination layer |
| `nginx -t` báo unknown directive | Nginx quá cũ hoặc binary không có module HTTP proxy cache phù hợp | Kiểm tra version và build/package |
| Cache directory permission denied | Worker/cache manager không có quyền truy cập thư mục | Kiểm tra owner/group, mode và mount policy |
| Cache zone đầy hoặc cache manager xóa file | `max_size`, disk space hoặc inactive policy | Theo dõi cache size, free space và access frequency |
| X-Cache-Status không xuất hiện | Header không được thêm ở location hoặc response bị ghi đè | Kiểm tra `add_header` inheritance và upstream response |
| HIT nhưng nội dung cũ quá lâu | TTL quá dài hoặc invalidation không đầy đủ | Điều chỉnh validity, versioned URL hoặc purge/revalidate |
| Request POST không được cache như mong muốn | Default cache methods là GET/HEAD | Kiểm tra semantics và `proxy_cache_methods`; tránh cache write request tùy tiện |

### 12.1. Trình tự chẩn đoán

1. Xác nhận request thực sự đi vào location có `proxy_cache`.
2. So sánh cache key của các request; kiểm tra query, scheme, host và biến được thêm.
3. Xem `$upstream_cache_status` để biết HIT/MISS/BYPASS/EXPIRED/STALE/UPDATING.
4. Kiểm tra `proxy_cache_lock on` và hai giá trị lock timeout/age.
5. Kiểm tra upstream latency, response status và cache-control headers.
6. Xác nhận response có thể cache và không chứa `Set-Cookie` hoặc `Vary: *`.
7. Với nội dung hết hạn, kiểm tra stale/update/revalidation riêng.
8. Đối chiếu số request backend nhận được, không chỉ đếm request client gửi tới Nginx.

## 13. Checklist triển khai production

1. **Cache scope:** chỉ bật cache cho response có thể chia sẻ an toàn.
2. **Cache key:** bảo đảm mọi yếu tố làm thay đổi representation đều được tính đến.
3. **Lock:** bật `proxy_cache_lock on` cho endpoint có nguy cơ nhiều cache miss cùng key.
4. **Lock timeout:** chọn theo p95/p99 origin latency và SLA client.
5. **Lock age:** chọn để request fill bị treo không giữ lock quá lâu.
6. **Cacheability:** xác nhận status và cache headers cho phép lưu response.
7. **Personalization:** bypass lookup và ngăn lưu response có Authorization/Cookie phù hợp.
8. **Stale policy:** chỉ phục vụ stale cho dữ liệu có thể chấp nhận cũ.
9. **Background update:** bật `proxy_cache_background_update` cùng stale updating khi phù hợp.
10. **Revalidation:** dùng ETag/Last-Modified và `proxy_cache_revalidate` nếu backend hỗ trợ.
11. **Cache zone:** tính shared memory keys_zone, disk max_size, inactive và dung lượng filesystem.
12. **Topology:** nhớ lock chỉ phối hợp trong cache zone của một Nginx instance.
13. **Timeouts:** phối hợp lock timeout, lock age, `proxy_connect_timeout`, `proxy_read_timeout` và timeout ứng dụng.
14. **Observability:** log cache status, upstream time, response status và request ID.
15. **Load test:** kiểm tra cache cold start, expiry burst, backend chậm, timeout và nhiều key khác nhau.
16. **Failure policy:** thử upstream lỗi, stale response và tình huống response không cacheable.
17. **Security:** không dùng cache chung cho response riêng tư nếu key chưa cô lập identity.
18. **Version:** xác nhận Nginx binary hỗ trợ directive được sử dụng.
19. **Capacity:** kết hợp cache lock với rate limiting và giới hạn tải backend nếu cần.
20. **Change management:** kiểm tra `nginx -t`, quan sát staging, rồi triển khai và theo dõi hit ratio/origin request rate.

## 14. Bài tập vận dụng có đáp án

**Câu 1.** Cache stampede là gì?

**Đáp án:** Nhiều request cùng cache key đồng thời thấy cache miss hoặc entry hết hạn và cùng gọi backend để tạo một response giống nhau, gây tải trùng lặp.

**Câu 2.** `proxy_cache_lock on` làm gì?

**Đáp án:** Chỉ cho một request tại một thời điểm điền cache entry mới cho cùng cache key; request cùng key khác chờ cache entry hoặc chờ lock timeout.

**Câu 3.** Cache lock khóa theo URL hay theo cache key?

**Đáp án:** Theo cache key được tạo bởi `proxy_cache_key`. Hai URL nhìn gần giống nhau nhưng khác query hoặc biến trong key có thể dùng hai lock riêng.

**Câu 4.** `proxy_cache_lock_timeout 5s` có nghĩa backend timeout là 5 giây không?

**Đáp án:** Không. Đây là thời gian waiter chờ lock. Hết thời gian, request được gửi tới upstream và response của request vượt timeout không được cache.

**Câu 5.** `proxy_cache_lock_age` khác `proxy_cache_lock_timeout` ở điểm nào?

**Đáp án:** Lock timeout giới hạn thời gian waiter chờ; lock age cho phép thêm một request đi upstream nếu request fill gần nhất chưa hoàn tất trong khoảng tuổi khóa.

**Câu 6.** Vì sao cache lock không giúp nếu mỗi request có request ID khác nhau trong cache key?

**Đáp án:** Vì mỗi request tạo key khác nhau, nên chúng không cùng một cache entry và không chia sẻ lock.

**Câu 7.** Vì sao phải phân biệt cache miss mới với cache entry hết hạn?

**Đáp án:** Lock tập trung vào việc điền cache entry mới; entry stale có thể được phục vụ và cập nhật qua `proxy_cache_use_stale`, background update và revalidation.

**Câu 8.** `proxy_cache_background_update on` làm gì?

**Đáp án:** Bắt đầu subrequest nền để cập nhật cache entry hết hạn trong khi client nhận stale response, nếu stale updating được cho phép.

**Câu 9.** Vì sao background update cần `proxy_cache_use_stale updating`?

**Đáp án:** Vì Nginx phải được phép trả bản stale trong khi entry đang được cập nhật. Nếu không cho stale updating, client có thể phải chờ response cập nhật.

**Câu 10.** `proxy_cache_revalidate on` sử dụng header nào?

**Đáp án:** Conditional request với `If-Modified-Since` và `If-None-Match`, dựa trên `Last-Modified` và `ETag` của response đã cache.

**Câu 11.** Khác biệt giữa `proxy_cache_bypass` và `proxy_no_cache`?

**Đáp án:** Bypass ngăn đọc response từ cache; no_cache ngăn lưu response nhận từ upstream vào cache.

**Câu 12.** Vì sao endpoint có Authorization thường cần cả bypass và no_cache?

**Đáp án:** Để request xác thực không đọc cache chung và response cá nhân hóa cũng không bị ghi vào cache dùng chung.

**Câu 13.** `Set-Cookie` có ảnh hưởng gì tới proxy cache?

**Đáp án:** Theo mặc định, response upstream có Set-Cookie không được cache. Không bỏ qua quy tắc này nếu chưa đánh giá nguy cơ lộ session/dữ liệu.

**Câu 14.** `HIT` và `MISS` khác nhau thế nào?

**Đáp án:** HIT nghĩa response được phục vụ từ cache; MISS nghĩa không có response phù hợp nên Nginx lấy từ upstream, và response có thể được cache cho lần sau.

**Câu 15.** Cache lock có phối hợp giữa hai máy Nginx độc lập không?

**Đáp án:** Không. Lock dùng trạng thái trong cache zone của instance; các node có cache zone riêng có thể cùng tạo origin fill.

**Câu 16.** Cache lock có thay thế rate limiting không?

**Đáp án:** Không. Nó hợp nhất request cùng cache key khi fill; hàng nghìn key khác nhau vẫn có thể tạo hàng nghìn request tới backend.

## 15. Ghi nhớ khi vận hành

```text
Cold cache / cache miss:
  Same cache key
       |
       v
  proxy_cache_lock
       |
       +--> One request fills cache from upstream
       |
       +--> Other requests wait
                 |
                 +--> Entry appears: read cache
                 |
                 +--> lock_timeout: request goes upstream,
                 |                  response is not cached
                 |
                 +--> lock_age: one more fill may be allowed

Expired cache:
  Existing stale entry
       |
       +--> proxy_cache_use_stale updating
       +--> proxy_cache_background_update
       +--> proxy_cache_revalidate
```

Ba điều cần giữ rõ:

- **Cache key quyết định nhóm request:** chỉ request có cùng key mới có thể dùng chung cache entry và lock.
- **Lock điều phối cache fill:** nó giảm các lần gọi upstream trùng lặp, nhưng lock timeout/age và response không cacheable vẫn có thể tạo thêm origin request.
- **Stale update là cơ chế riêng:** với entry hết hạn, dùng stale/background update/revalidation theo mức độ chấp nhận dữ liệu cũ.

**Kết luận:** `proxy_cache_lock` giúp Nginx hợp nhất các cache miss đồng thời cho cùng cache key bằng cách cho một request điền cache và để các request còn lại chờ. `proxy_cache_lock_timeout` giới hạn thời gian chờ; `proxy_cache_lock_age` cho phép thêm request fill nếu request trước chạy quá lâu. Để xử lý entry hết hạn, cần cân nhắc `proxy_cache_use_stale`, `proxy_cache_background_update` và `proxy_cache_revalidate`. Hiệu quả cuối cùng phụ thuộc cache key chính xác, response cacheable, chính sách bảo mật và việc quan sát số lần backend thực sự được gọi.

## Tài liệu tham khảo

- [Nginx — ngx_http_proxy_module: proxy_cache_lock and cache directives](https://nginx.org/en/docs/http/ngx_http_proxy_module.html)
- [Nginx — ngx_http_upstream_module: $upstream_cache_status](https://nginx.org/en/docs/http/ngx_http_upstream_module.html)
- [NGINX — A Guide to Caching with NGINX](https://blog.nginx.org/blog/nginx-caching-guide)
## Ghi chú kỹ thuật về TTL và revalidation

Thời gian do response header upstream cung cấp có thể ưu tiên hơn cấu hình `proxy_cache_valid`. `X-Accel-Expires` được xét trước; nếu không có header này, Nginx xét `Expires` hoặc `Cache-Control`. Response có `Set-Cookie` không được cache theo mặc định, và `Vary: *` cũng khiến response không được cache. Vì vậy, hãy kiểm tra response thực tế trước khi kết luận TTL chỉ dựa trên file cấu hình.

Origin mẫu trong lab chỉ trả `Cache-Control` và không gửi `ETag` hoặc `Last-Modified`; vì vậy phép thử stale minh họa background update, chưa chứng minh conditional revalidation bằng 304. Muốn kiểm thử revalidation, hãy mở rộng origin để gửi validator ổn định và xử lý `If-None-Match` hoặc `If-Modified-Since` tương ứng.
Các mốc phiên bản cần nhớ: `proxy_cache_revalidate` có từ Nginx 1.5.7; `proxy_cache_background_update` có từ 1.11.10. Nếu triển khai trên bản phân phối cũ, hãy kiểm tra phiên bản binary thay vì chỉ dựa vào tài liệu của bản mới nhất.
