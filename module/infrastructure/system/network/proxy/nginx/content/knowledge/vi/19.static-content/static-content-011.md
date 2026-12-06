# Phân biệt open_file_cache với bộ nhớ đệm phản hồi HTTP

## 1. Hai loại cache giải quyết hai vấn đề khác nhau

Nginx có thể phục vụ file tĩnh trực tiếp từ filesystem và cũng có thể làm reverse proxy cho HTTP backend. Cả hai tình huống đều có thể dùng cache, nhưng dữ liệu được lưu và mục tiêu tối ưu hoàn toàn khác nhau.

~~~mermaid
flowchart TD
    C["HTTP client"] --> N["Nginx"]
    N --> S{"Request được xử lý ở đâu?"}
    S -->|"File local"| F["Filesystem"]
    F --> OF["open_file_cache"]
    OF --> M["File descriptor + metadata\nsize, mtime, directory, lookup errors"]
    F --> D["File bytes"]
    D --> C
    S -->|"HTTP upstream"| U["Backend HTTP"]
    U --> PC["proxy_cache"]
    PC --> R["HTTP response\nstatus, headers, body"]
    R --> C
~~~

**open_file_cache** là cache thông tin về file mà Nginx truy cập. Nó có thể giữ file descriptor đang mở, kích thước, thời điểm sửa đổi, thông tin tồn tại của thư mục và một số lỗi tra cứu file. Mục tiêu là giảm thao tác mở file và lấy metadata lặp lại khi Nginx phục vụ nội dung tĩnh.

**proxy_cache** là cache response HTTP nhận từ upstream thông qua HTTP proxy module. Nó lưu metadata cache trong shared memory zone và lưu response cache thành file trên đĩa. Khi request tiếp theo có cache key phù hợp và response còn hợp lệ, Nginx có thể trả response đã lưu mà không gọi backend.

Hai cơ chế không thay thế nhau:

- File local được phục vụ bởi Nginx có thể hưởng lợi từ **open_file_cache**.
- Response HTTP từ backend có thể được lưu bởi **proxy_cache**.
- **open_file_cache không lưu body của file hoặc response HTTP**.
- **proxy_cache không phải cơ chế giữ file descriptor của static file local**.

Bài thuộc chương **Nội dung tĩnh** của mô-đun **NETWORK_PROXY_NGINX**: thực hành Nginx làm web server và reverse proxy với virtual host, location, upstream, cân bằng tải, TLS/HTTPS; mở rộng sang cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước backend.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả dữ liệu mà open_file_cache giữ và lợi ích khi phục vụ file local.
2. Phân biệt file descriptor/metadata cache với cache body HTTP.
3. Giải thích vai trò của max, inactive, valid, min_uses và errors.
4. Cấu hình open_file_cache cho một location phục vụ static assets.
5. Giải thích proxy_cache_path, keys_zone, cache key, TTL và cache status.
6. Phân biệt proxy_cache_bypass với proxy_no_cache.
7. Thiết kế chính sách cache an toàn cho response public và request có Authorization/cookie.
8. Hiểu cache lock, stale response, background update và revalidation.
9. Phân biệt Nginx cache với OS page cache và browser/CDN cache.
10. Thực hành kiểm tra file tĩnh và response từ upstream bằng Nginx cùng Node.js.

## 2. open_file_cache giữ những gì?

Nginx HTTP core module có directive open_file_cache. Theo tài liệu Nginx, cache này có thể lưu:

- File descriptor đang mở.
- Kích thước file.
- Thời điểm sửa đổi file.
- Thông tin về sự tồn tại của thư mục.
- Lỗi tra cứu file như không tìm thấy file hoặc không có quyền đọc; việc cache lỗi cần bật riêng bằng open_file_cache_errors.

Ví dụ:

~~~nginx
http {
    open_file_cache max=1000 inactive=30s;
    open_file_cache_valid 20s;
    open_file_cache_min_uses 2;
    open_file_cache_errors on;

    server {
        listen 80;
        server_name static.example.com;
        root /srv/www;

        location /assets/ {
            try_files $uri =404;
        }
    }
}
~~~

Khi client yêu cầu /assets/app.css, Nginx xác định đường dẫn file local, kiểm tra cache metadata/file descriptor và dùng filesystem để đọc nội dung cần gửi. Nếu entry phù hợp còn trong cache, Nginx có thể tránh một số thao tác open/stat lặp lại.

**Nội dung file vẫn được đọc và gửi cho client.** open_file_cache không giữ toàn bộ byte của app.css trong một HTTP response cache riêng, không tạo cache key theo URL và không trả response HIT/MISS như proxy_cache.

### 2.1. File descriptor là gì?

File descriptor là một định danh do hệ điều hành cấp cho một tiến trình khi tiến trình mở file. Nginx có thể dùng descriptor đó để đọc file thay vì liên tục mở lại file theo pathname.

Ví dụ khái niệm:

~~~text
Không có open_file_cache:
Request 1 -> open(path) -> fstat -> read -> close
Request 2 -> open(path) -> fstat -> read -> close
Request 3 -> open(path) -> fstat -> read -> close

Có open_file_cache:
Request 1 -> open(path) -> lấy metadata -> giữ descriptor
Request 2 -> dùng entry đã cache khi còn hợp lệ
Request 3 -> dùng entry đã cache khi còn hợp lệ
Sau thời gian validation/inactive -> kiểm tra lại hoặc loại bỏ entry
~~~

Chi tiết syscall và vòng đời descriptor phụ thuộc hệ điều hành, phiên bản và đường xử lý file của Nginx. Mô hình trên minh họa mục tiêu giảm lookup/open lặp lại, không phải cam kết rằng mọi request đều bỏ qua mọi syscall.

### 2.2. Metadata không phải nội dung file

Metadata có thể cho Nginx biết file tồn tại, có kích thước bao nhiêu và được sửa lần cuối khi nào. Nginx vẫn cần đọc bytes của file để tạo response, trừ khi các bytes đó đã được hệ điều hành giữ trong OS page cache.

Vì vậy có thể đồng thời xảy ra:

- open_file_cache giảm công việc tra cứu file descriptor và metadata.
- OS page cache giữ các page nội dung file trong RAM.
- sendfile tối ưu đường truyền bytes từ file tới socket.
- Browser cache giữ response ở phía client theo Cache-Control/Expires.

Mỗi cơ chế có mục tiêu và vòng đời riêng.

## 3. Các directive của open_file_cache

### 3.1. open_file_cache

Cú pháp:

~~~nginx
open_file_cache off;
open_file_cache max=1000 inactive=30s;
~~~

| Tham số | Ý nghĩa |
| --- | --- |
| off | Tắt open_file_cache. |
| max=N | Số entry tối đa được giữ trong cache. |
| inactive=time | Thời gian entry không được truy cập trước khi bị loại khỏi cache; mặc định 60 giây. |

Khi số entry vượt max, Nginx loại các entry ít được dùng gần đây theo cơ chế LRU. Đây là giới hạn số entry, không phải dung lượng cache body theo MB/GB.

Ví dụ:

~~~nginx
open_file_cache max=5000 inactive=60s;
~~~

Cấu hình cho phép tối đa 5.000 entry và loại entry không được truy cập trong 60 giây. Giá trị phù hợp phụ thuộc số file thực sự được truy cập, số worker, giới hạn file descriptor và workload.

### 3.2. open_file_cache_valid

Cú pháp:

~~~nginx
open_file_cache_valid 30s;
~~~

Directive đặt khoảng thời gian sau đó các entry trong open_file_cache cần được xác thực lại. Giá trị mặc định là 60 giây.

Validation liên quan đến thông tin file mà cache giữ, ví dụ metadata hoặc tình trạng lookup. Nó không phải TTL cho HTTP response và không có nghĩa Nginx sẽ cache body đúng 30 giây.

Ví dụ:

~~~nginx
open_file_cache_valid 10s;
~~~

Nginx sẽ kiểm tra lại entry theo chu kỳ validation 10 giây. Một khoảng validation dài có thể giảm lookup lặp lại nhưng kéo dài thời gian Nginx dùng metadata cũ trước lần kiểm tra tiếp theo. Một khoảng ngắn giúp phát hiện thay đổi nhanh hơn nhưng tăng công việc kiểm tra file.

### 3.3. open_file_cache_min_uses

Cú pháp:

~~~nginx
open_file_cache_min_uses 2;
~~~

Directive đặt số lần truy cập tối thiểu trong khoảng inactive để file descriptor được giữ lại trong cache. Giá trị mặc định là 1.

Ví dụ, đặt 2 có nghĩa file phải được truy cập ít nhất hai lần trong khoảng inactive để descriptor được giữ theo policy này. Nó hữu ích khi website có rất nhiều file ít dùng và chỉ muốn giữ lâu hơn những file thường xuyên được truy cập.

Đây không phải số request tối thiểu để response được lưu vào proxy_cache. Hai cơ chế có tên directive khác nhau và tác động lên đối tượng khác nhau.

### 3.4. open_file_cache_errors

Cú pháp:

~~~nginx
open_file_cache_errors on;
~~~

Mặc định là off. Khi bật, Nginx cũng cache lỗi tra cứu file như:

- File không tồn tại.
- Không có quyền đọc file.
- Một số lỗi lookup khác.

Điều này có thể giảm việc lặp lại cùng một thao tác lookup thất bại, ví dụ request liên tục tới một URL không tồn tại. Nhưng nó cũng có hệ quả: file mới vừa được tạo hoặc quyền file vừa được sửa có thể chưa được nhận ra ngay cho đến khi entry lỗi được xác thực lại.

Ví dụ:

~~~nginx
open_file_cache max=2000 inactive=30s;
open_file_cache_valid 5s;
open_file_cache_min_uses 2;
open_file_cache_errors on;
~~~

Khi bật error caching, cần hiểu rõ khoảng validation và quy trình publish file. Nếu deploy tạo file mới ngay sau khi một request đã gây lỗi lookup, hãy kiểm tra thời điểm entry được validate lại trước khi kết luận Nginx không nhìn thấy file.

### 3.5. Context sử dụng

Các directive open_file_cache, open_file_cache_valid, open_file_cache_min_uses và open_file_cache_errors có thể được đặt trong các context:

- http
- server
- location

Có thể đặt policy chung ở http hoặc server, sau đó điều chỉnh riêng cho location phục vụ file tĩnh. Không đặt chúng trong stream context vì đây là directive của HTTP core module.

## 4. Một cấu hình static content dùng open_file_cache

Ví dụ:

~~~nginx
http {
    server {
        listen 80;
        server_name static.example.com;
        root /srv/www/site;

        open_file_cache max=10000 inactive=60s;
        open_file_cache_valid 30s;
        open_file_cache_min_uses 2;
        open_file_cache_errors on;

        location /assets/ {
            try_files $uri =404;
            expires 1h;
        }

        location / {
            try_files $uri $uri/ =404;
        }
    }
}
~~~

Khi client gọi /assets/app.css:

1. Nginx map URI vào đường dẫn local dưới root.
2. Nginx kiểm tra entry open_file_cache nếu tính năng đang bật.
3. Nếu cần, Nginx xác thực lại metadata/descriptor theo policy.
4. Nginx đọc nội dung file.
5. Nginx gửi response cho client.

Directive expires 1h ở location /assets/ điều khiển header Expires và Cache-Control để **client cache** response trong thời gian phù hợp. Nó không cấu hình open_file_cache và không đặt TTL cho proxy_cache.

### 4.1. Static file được cập nhật thì sao?

open_file_cache giữ thông tin về file. Nếu file trên đĩa thay đổi, Nginx cần xác thực lại entry để cập nhật thông tin file. Trong khoảng trước lần validation, metadata/descriptor đã cache có thể chưa phản ánh trạng thái pathname mới nhất.

Với triển khai nội dung tĩnh, nên ưu tiên filename có version/hash:

~~~text
/assets/app.4f92a1.css
/assets/logo.91bd02.svg
/assets/main.7a02ce.js
~~~

Khi nội dung thay đổi, phát hành URL mới. Browser/CDN có thể cache filename có hash trong thời gian dài vì URL mới đại diện cho nội dung mới. Cách này giảm phụ thuộc vào việc xóa cache theo URL cũ.

Nếu ghi đè file cùng pathname, hãy chọn open_file_cache_valid phù hợp với yêu cầu cập nhật và kiểm thử hành vi deploy thực tế. Tránh giả định rằng đổi file trên đĩa luôn lập tức làm mọi worker bỏ entry đang cache.

### 4.2. Cache lỗi 404 và publish file

Giả sử người dùng yêu cầu /assets/new.css trước khi file được publish. Nếu open_file_cache_errors on, lỗi lookup có thể được cache. Khi deploy tạo new.css ngay sau đó, Nginx có thể tiếp tục dùng entry lỗi cho đến khi entry được validation lại.

Cách xử lý:

- Publish file trước khi đưa URL vào trang.
- Dùng versioned filename thay cho ghi đè pathname cũ.
- Chọn open_file_cache_valid theo độ trễ cập nhật cho phép.
- Kiểm tra error caching nếu file được tạo động hoặc publish theo từng bước.

Không tắt toàn bộ cache chỉ để chữa một URL 404; trước hết xác định file path, permission, symlink, root/alias và thời điểm validation.

## 5. proxy_cache lưu gì?

proxy_cache thuộc HTTP proxy module. Nó cache **response từ upstream HTTP** để Nginx có thể trả lại cho request phù hợp sau này.

~~~mermaid
sequenceDiagram
    participant C1 as Client 1
    participant N as Nginx
    participant B as HTTP backend
    participant C2 as Client 2
    C1->>N: GET /catalog
    N->>N: Cache MISS
    N->>B: Proxy request
    B-->>N: HTTP response + body
    N->>N: Lưu response vào cache
    N-->>C1: Response
    C2->>N: GET /catalog
    N->>N: Cache HIT
    N-->>C2: Response đã lưu
~~~

proxy_cache có hai phần lưu trữ chính:

- **Shared memory zone:** lưu key và metadata để Nginx tra cứu cache.
- **Cache files trên filesystem:** lưu response đã cache, bao gồm headers/body theo định dạng cache của Nginx.

Ví dụ khai báo cache path:

~~~nginx
http {
    proxy_cache_path /var/cache/nginx/api
        levels=1:2
        keys_zone=api_cache:20m
        max_size=2g
        inactive=30m
        use_temp_path=off;
}
~~~

Các tham số:

| Tham số | Ý nghĩa |
| --- | --- |
| path | Thư mục lưu cache files. |
| levels | Số cấp thư mục con để phân tán file cache. |
| keys_zone | Tên và dung lượng shared memory zone giữ key/metadata. |
| max_size | Giới hạn dung lượng cache trên filesystem được cache manager quản lý. |
| inactive | Entry không được truy cập trong khoảng này có thể bị xóa dù response vẫn còn fresh. |
| use_temp_path=off | Ghi file tạm vào cùng filesystem/cache path theo cách được cấu hình, tránh một số thao tác di chuyển file giữa filesystem. |

**inactive không phải TTL freshness.** Một response có thể còn thời hạn theo Cache-Control nhưng vẫn bị loại vì không được truy cập trong thời gian inactive. Ngược lại, response hết hạn vẫn có thể còn trên đĩa để được revalidate hoặc phục vụ stale theo policy.

### 5.1. keys_zone không lưu body

Ví dụ keys_zone=api_cache:20m không có nghĩa Nginx chỉ cache 20 MB response body. Đây là vùng shared memory lưu metadata/key để tra cứu. Body response được lưu thành cache files dưới path.

Tăng keys_zone giúp quản lý nhiều cache keys hơn, nhưng không thay thế max_size hoặc dung lượng filesystem. Cần theo dõi cả memory, disk capacity và cache manager.

### 5.2. max_size và inactive

max_size giới hạn tổng kích thước cache được cache manager quản lý. Khi vượt giới hạn, cache manager loại entry ít được sử dụng gần đây để đưa dung lượng về mức phù hợp.

inactive quy định thời gian không được truy cập trước khi entry bị loại, bất kể response còn fresh hay không.

Không đặt max_size lớn hơn dung lượng filesystem thực tế mà không có dự phòng cho log, temp files, các cache khác và hoạt động hệ thống.

## 6. Cấu hình proxy_cache cơ bản

Một cấu hình đơn giản:

~~~nginx
http {
    proxy_cache_path /var/cache/nginx/api
        levels=1:2
        keys_zone=api_cache:20m
        max_size=2g
        inactive=30m;

    upstream api_backend {
        server 127.0.0.1:8081;
    }

    server {
        listen 80;
        server_name api.example.com;

        location /catalog/ {
            proxy_pass http://api_backend;

            proxy_cache api_cache;
            proxy_cache_key "$scheme$host$request_uri";
            proxy_cache_methods GET HEAD;
            proxy_cache_valid 200 5m;
            proxy_cache_valid 404 30s;

            add_header X-Cache-Status $upstream_cache_status always;
        }
    }
}
~~~

Trong ví dụ:

1. proxy_cache_path tạo cache zone và nơi lưu response.
2. proxy_cache api_cache bật cache cho location.
3. proxy_cache_key tạo định danh response.
4. proxy_cache_valid đặt thời gian cache theo status code nếu upstream không cung cấp chính sách cache ưu tiên hơn.
5. X-Cache-Status giúp quan sát trạng thái cache trong response.

Cấu hình trên là ví dụ học tập. Với API production, cần xác định rõ response public/private, authentication, cookie, tenant và các header làm thay đổi nội dung trước khi bật cache.

## 7. Cache key: hai request nào được xem là cùng một response?

Cache key xác định response nào có thể được tái sử dụng. Một key phổ biến:

~~~nginx
proxy_cache_key "$scheme$host$request_uri";
~~~

Key này gồm:

- Scheme HTTP/HTTPS.
- Host mà client yêu cầu.
- URI cùng query string.

Nếu backend trả nội dung khác nhau theo ngôn ngữ, tenant, header hoặc cookie, key phải phân biệt đúng các biến thể đó hoặc phải dùng cơ chế Vary phù hợp. Không để response của user A có thể được trả cho user B chỉ vì URL giống nhau.

Ví dụ backend thay đổi response theo header Accept-Language:

~~~http
Vary: Accept-Language
~~~

Nginx xử lý Vary để tách cache variants theo các request header tương ứng. Tuy nhiên, phải kiểm tra response headers và cache key trong môi trường thật; không tự loại bỏ Vary để tăng cache hit nếu nội dung thực sự khác nhau.

### 7.1. Query string và cache fragmentation

Các URL:

~~~text
/catalog?page=1
/catalog?page=2
/catalog?page=1&utm_source=mail
~~~

có thể tạo các cache key khác nhau nếu key chứa toàn bộ request URI. Điều đó có thể làm giảm cache hit do các tham số tracking không ảnh hưởng nội dung.

Chỉ chuẩn hóa hoặc bỏ query parameters khi biết chắc chúng không làm thay đổi response. Không loại bỏ tham số có ý nghĩa nghiệp vụ, phân trang, lọc, tenant hoặc quyền truy cập.

### 7.2. Cookie và Authorization

Response có thể phụ thuộc vào cookie session hoặc Authorization header. Nếu key không phân biệt người dùng mà cache vẫn trả response, dữ liệu riêng tư có thể bị lộ giữa các user.

Một policy an toàn thường bắt đầu bằng cách bypass cache khi có credential:

~~~nginx
proxy_cache_bypass $http_authorization $cookie_session;
proxy_no_cache      $http_authorization $cookie_session;
~~~

Hai directive có nhiệm vụ khác nhau:

- proxy_cache_bypass: không đọc response từ cache cho request thỏa điều kiện.
- proxy_no_cache: không lưu response upstream vào cache cho request thỏa điều kiện.

Dùng cả hai để request có credential không lấy response public đã cache và response cá nhân cũng không bị lưu vào cache chung. Tên cookie session trong ví dụ phải thay bằng cookie thật của ứng dụng.

Không giả định Nginx tự hiểu mọi logic phân quyền của ứng dụng. Nếu response phụ thuộc identity, role, tenant, feature flag hoặc entitlement, cần thiết kế key/isolation hoặc không cache response đó.

## 8. TTL và response headers

### 8.1. proxy_cache_valid

Ví dụ:

~~~nginx
proxy_cache_valid 200 302 10m;
proxy_cache_valid 404 1m;
~~~

- HTTP 200 và 302 được cache 10 phút.
- HTTP 404 được cache 1 phút.

Nếu chỉ đặt một khoảng thời gian:

~~~nginx
proxy_cache_valid 5m;
~~~

thời gian đó áp dụng cho các response status mặc định được directive hỗ trợ, gồm 200, 301 và 302. Có thể dùng tham số any để áp dụng cho mọi status, nhưng chỉ nên làm khi đã có policy rõ cho lỗi và response không mong muốn.

### 8.2. Response headers từ upstream có thể quyết định freshness

Nginx có thể sử dụng các response headers để xác định chính sách cache. Cần chú ý:

- X-Accel-Expires có thể đặt thời gian cache cho response.
- Nếu không có X-Accel-Expires, Expires hoặc Cache-Control có thể quyết định freshness.
- Nếu response có Set-Cookie, Nginx mặc định không cache response đó.
- Nếu Vary là *, response không được cache.
- Vary với giá trị cụ thể được dùng để phân biệt các biến thể response.

Ví dụ upstream trả:

~~~http
Cache-Control: public, max-age=300
ETag: "catalog-v42"
Vary: Accept-Language
~~~

Nginx có thể cache response theo policy header và revalidate khi hết hạn nếu được cấu hình. Nếu response mang Set-Cookie hoặc Cache-Control private/no-store, không nên bỏ qua các chỉ thị đó một cách tùy tiện.

### 8.3. Không nhầm expires với proxy_cache_valid

Directive:

~~~nginx
expires 1h;
~~~

thường tạo header Expires và Cache-Control để browser/proxy phía trước biết thời gian có thể giữ response.

Directive:

~~~nginx
proxy_cache_valid 200 5m;
~~~

đặt thời gian cache cho response tại Nginx proxy cache khi không có chỉ thị response có ưu tiên cao hơn.

Một location có thể vừa phục vụ response từ proxy_cache vừa gửi Cache-Control cho browser. Khi đó Nginx cache và browser cache là hai lớp riêng, có thể có TTL khác nhau. Hãy thiết kế để tránh browser giữ nội dung lâu hơn thời gian ứng dụng cho phép.

## 9. proxy_cache_bypass và proxy_no_cache

Đây là cặp directive dễ nhầm:

| Directive | Tác dụng | Câu hỏi nó trả lời |
| --- | --- | --- |
| proxy_cache_bypass | Bỏ qua việc đọc/lấy response từ cache. | Request này có được dùng response đã cache không? |
| proxy_no_cache | Không lưu response hiện tại vào cache. | Response vừa nhận có được ghi vào cache không? |

Ví dụ:

~~~nginx
location /api/ {
    proxy_pass http://api_backend;

    proxy_cache api_cache;
    proxy_cache_key "$scheme$host$request_uri";

    proxy_cache_bypass $http_authorization $cookie_session;
    proxy_no_cache      $http_authorization $cookie_session;
}
~~~

Nếu chỉ bật proxy_cache_bypass cho Authorization, Nginx có thể gọi upstream thay vì đọc cache, nhưng response nhận được vẫn cần được đánh giá theo điều kiện lưu cache. Dùng proxy_no_cache cùng điều kiện để ngăn lưu response đó.

Các giá trị điều kiện được xem là kích hoạt khi không rỗng và khác chuỗi "0". Kiểm tra kỹ biến cookie/header và cách ứng dụng xác thực session.

### 9.1. Không cache response riêng tư vào cache public

Không nên dùng cấu hình rộng như:

~~~nginx
proxy_ignore_headers Cache-Control Set-Cookie;
~~~

để ép cache response mà upstream đã đánh dấu riêng tư. Việc bỏ qua header kiểm soát cache có thể làm lộ dữ liệu hoặc vi phạm chính sách ứng dụng.

Nếu một API cần cache theo tenant/user, hãy thiết kế cache key và isolation có chủ đích, kiểm thử bằng hai danh tính khác nhau và xác minh không có response chéo. Nếu không chứng minh được isolation, không cache response đó.

## 10. Cache lock và thundering herd

Giả sử một object phổ biến vừa hết hạn. Hàng nghìn request đồng thời tới cùng key. Nếu tất cả đều MISS/EXPIRED, Nginx có thể gửi nhiều request cùng lúc tới backend để lấy cùng một response.

Đây là hiện tượng cache stampede hoặc thundering herd.

Dùng:

~~~nginx
proxy_cache_lock on;
proxy_cache_lock_timeout 5s;
proxy_cache_lock_age 10s;
~~~

Khi cache lock bật, một request được phép đi tới upstream để tạo cache entry mới cho key đó. Các request cùng key khác có thể chờ response xuất hiện hoặc chờ lock timeout. Nếu timeout hết, request có thể được chuyển tới upstream nhưng response của request đó không được cache theo hành vi được định nghĩa của directive.

Lock giúp giảm số request đồng thời cùng populate một cache key. Nó không phải mutex cho toàn bộ ứng dụng và không bảo đảm backend chỉ nhận một request trong mọi tình huống.

## 11. Stale response, background update và revalidation

### 11.1. Dùng stale khi upstream gặp lỗi

Một response đã hết freshness vẫn có thể hữu ích nếu backend tạm thời lỗi. Ví dụ:

~~~nginx
proxy_cache_use_stale error timeout invalid_header
                       http_500 http_502 http_503 http_504;
~~~

Directive cho phép dùng response cũ trong những tình huống được chỉ định, nếu entry stale có sẵn. Điều này có thể cải thiện khả năng phục vụ khi backend tạm thời không sẵn sàng, nhưng client có thể nhận dữ liệu cũ.

Chỉ bật stale cho nội dung mà nghiệp vụ chấp nhận độ cũ đó. Không dùng stale cho dữ liệu cần tính chính xác tức thời như quyền truy cập, số dư hoặc trạng thái giao dịch.

### 11.2. Background update

~~~nginx
proxy_cache_background_update on;
proxy_cache_use_stale updating error timeout
                       http_500 http_502 http_503 http_504;
~~~

Khi response cache hết hạn và có thể dùng stale trong lúc updating, Nginx có thể trả bản stale cho client trong khi một subrequest chạy nền cập nhật cache.

Điều này giảm thời gian chờ của client trong một số workload. Cần xác nhận policy stale, response headers và hành vi update đúng với phiên bản Nginx đang dùng.

### 11.3. Revalidation với ETag và Last-Modified

~~~nginx
proxy_cache_revalidate on;
~~~

Khi cache entry hết hạn, Nginx có thể dùng conditional request với If-Modified-Since hoặc If-None-Match nếu response trước đó cung cấp Last-Modified hoặc ETag. Upstream có thể trả 304 Not Modified để xác nhận nội dung chưa đổi; Nginx tiếp tục dùng representation đã cache và cập nhật freshness theo quy tắc.

Revalidation giảm việc tải lại toàn bộ response khi nội dung không thay đổi. Nó khác việc luôn trả stale mà không hỏi upstream.

## 12. Quan sát trạng thái proxy_cache

Biến $upstream_cache_status có thể cho biết trạng thái cache. Các giá trị thường gặp:

| Giá trị | Ý nghĩa |
| --- | --- |
| MISS | Không tìm thấy response phù hợp trong cache; Nginx lấy từ upstream. |
| HIT | Response được lấy từ cache. |
| BYPASS | Request bỏ qua cache theo điều kiện. |
| EXPIRED | Entry đã hết freshness; Nginx cần xử lý lại với upstream. |
| STALE | Nginx trả response cũ theo policy stale. |
| UPDATING | Response stale được trả trong lúc update nền. |
| REVALIDATED | Entry được xác nhận lại với upstream. |

Ví dụ log:

~~~nginx
log_format cache_log
    '$remote_addr "$request" status=$status '
    'cache=$upstream_cache_status '
    'request_time=$request_time '
    'upstream_time=$upstream_response_time';

access_log /var/log/nginx/cache-access.log cache_log;
~~~

Hoặc thêm response header trong location thử nghiệm:

~~~nginx
add_header X-Cache-Status $upstream_cache_status always;
~~~

Không dùng header debug này công khai nếu nó tiết lộ topology hoặc thông tin vận hành mà không cần thiết. Có thể chỉ bật trong lab hoặc môi trường nội bộ.

### 12.1. open_file_cache không có HIT/MISS tương tự

open_file_cache không phải HTTP response cache. Nginx không tạo biến trạng thái HIT/MISS tương ứng cho open_file_cache như $upstream_cache_status.

Nếu response static trả cùng body ở nhiều request, điều đó không chứng minh body được open_file_cache lưu. Để đánh giá open_file_cache, quan sát workload filesystem, syscall, latency và file descriptor behavior; không dựa vào một response header cache HIT.

## 13. Phân biệt open_file_cache, proxy_cache, OS page cache và browser cache

| Cơ chế | Nơi giữ | Dữ liệu | Ai sử dụng lại? | Mục tiêu |
| --- | --- | --- | --- | --- |
| open_file_cache | Cache nội bộ Nginx | File descriptor, size, mtime, directory info, optional lookup errors | Nginx khi phục vụ file local | Giảm lookup/open/metadata operations. |
| proxy_cache | Shared memory zone + cache files | HTTP response từ upstream | Nginx proxy | Giảm request tới backend và thời gian tạo response. |
| OS page cache | Bộ nhớ do kernel quản lý | Các page dữ liệu file | Kernel/process đọc file | Giảm đọc vật lý từ storage. |
| Browser cache | Bộ nhớ/đĩa phía client | HTTP response representation và metadata | Browser | Tránh request mạng hoặc revalidate với server. |
| CDN/reverse proxy cache khác | Cache của edge/proxy | HTTP response | Edge/proxy | Giảm latency và tải origin. |

### 13.1. OS page cache

Hệ điều hành có thể giữ các page nội dung file trong RAM sau khi đọc. Request tiếp theo đọc cùng file có thể được phục vụ từ RAM của kernel thay vì thiết bị lưu trữ.

OS page cache giữ **bytes của file**. open_file_cache giữ **descriptor và metadata**. Hai cơ chế có thể cùng hoạt động, nhưng không phải một.

### 13.2. sendfile

~~~nginx
sendfile on;
~~~

sendfile cho phép Nginx sử dụng cơ chế truyền file hiệu quả của hệ điều hành trong các điều kiện phù hợp. Nó tối ưu đường truyền dữ liệu file tới socket; bản thân directive không tạo cache và không đặt TTL.

### 13.3. Browser cache và Cache-Control

Ví dụ:

~~~nginx
location /assets/ {
    expires 1y;
}
~~~

Nginx phát header cho client cache static assets. Browser có thể dùng bản đã lưu mà không gọi lại Nginx cho mỗi request, tùy freshness và cache policy.

Đối với file có tên chứa content hash, có thể dùng policy dài hạn như:

~~~nginx
location /assets/versioned/ {
    add_header Cache-Control "public, max-age=31536000, immutable";
}
~~~

Chỉ dùng immutable khi URL thay đổi mỗi lần nội dung thay đổi. Nếu ghi đè nội dung tại cùng URL nhưng vẫn tuyên bố immutable, browser có thể giữ bản cũ lâu dài.

## 14. Một request đi qua những cache nào?

Một người dùng tải trang có thể gặp nhiều tầng:

~~~mermaid
flowchart LR
    B["Browser cache"] --> CDN["CDN cache"]
    CDN --> N["Nginx"]
    N --> L["Local file"]
    N --> P["proxy_cache"]
    P --> O["Origin HTTP backend"]
    L --> N
    O --> P
    P --> N
    N --> CDN
    CDN --> B
~~~

Ví dụ tải /assets/app.hash.css:

1. Browser kiểm tra cache local.
2. Nếu cần request mạng, CDN có thể kiểm tra cache edge.
3. Request tới Nginx.
4. Nginx tìm file local; open_file_cache hỗ trợ lookup descriptor/metadata.
5. Kernel có thể cung cấp file bytes từ OS page cache.
6. Nginx trả response với Cache-Control để browser/CDN quyết định lưu.

Ví dụ gọi /api/catalog:

1. Browser/CDN có thể có response cache riêng.
2. Request tới Nginx.
3. Nginx kiểm tra proxy_cache theo cache key.
4. Nếu HIT, trả response đã lưu.
5. Nếu MISS/EXPIRED/BYPASS, Nginx gọi HTTP backend.
6. Response có thể được lưu nếu policy cho phép.
7. Nginx trả response cho client.

Một request có thể được trả từ browser hoặc CDN nên Nginx không nhận request đó. Vì vậy số request ở access log Nginx có thể thấp hơn số lần người dùng mở trang.

## 15. Chính sách cache an toàn cho static và dynamic content

### 15.1. Static assets versioned

CSS, JavaScript, image và font có thể phù hợp với cache dài hạn nếu filename thay đổi theo content hash.

~~~nginx
location /assets/ {
    try_files $uri =404;
    expires 1y;
    add_header Cache-Control "public, immutable";
}
~~~

open_file_cache có thể được bật ở server context để giảm metadata lookup. Browser cache được điều khiển bằng expires/Cache-Control. Đây là hai lớp riêng.

### 15.2. Public API response

Một catalog public có thể phù hợp với proxy_cache:

~~~nginx
location /public/catalog/ {
    proxy_pass http://catalog_backend;

    proxy_cache api_cache;
    proxy_cache_key "$scheme$host$request_uri";
    proxy_cache_valid 200 2m;

    proxy_cache_lock on;
    add_header X-Cache-Status $upstream_cache_status always;
}
~~~

Cần xác nhận response thực sự public và không thay đổi theo cookie/Authorization hoặc identity ẩn.

### 15.3. Private API response

Ví dụ endpoint profile hoặc tài khoản:

~~~nginx
location /private/ {
    proxy_pass http://api_backend;

    proxy_cache api_cache;
    proxy_cache_bypass $http_authorization $cookie_session;
    proxy_no_cache $http_authorization $cookie_session;
}
~~~

Nếu endpoint luôn trả dữ liệu cá nhân, tốt nhất không bật proxy_cache tại location đó. Ví dụ trên minh họa cơ chế bypass; việc cache theo user cần cache key và security review chặt chẽ.

### 15.4. Không cache mọi response

Cẩn trọng với:

- Response chứa Set-Cookie.
- Response có Cache-Control private hoặc no-store.
- Response phụ thuộc Authorization/session.
- Nội dung theo tenant hoặc role.
- Response chứa dữ liệu thay đổi rất nhanh.
- API tạo side effect hoặc trả kết quả giao dịch.
- Request method không phải GET/HEAD nếu chưa có policy rõ.

Cache là quyết định về tính nhất quán và phân quyền, không chỉ là tối ưu hiệu năng.

## 16. Lab: so sánh open_file_cache và proxy_cache

Lab sử dụng:

- Nginx HTTP tại 127.0.0.1:18080.
- Node.js HTTP backend tại 127.0.0.1:18081.
- Static file local dưới thư mục /tmp/nginx-cache-lab.
- proxy_cache với TTL ngắn 5 giây.
- Endpoint backend trả bộ đếm request để nhìn thấy MISS và HIT.

**Điều kiện:** máy Linux lab có Nginx HTTP proxy module, Node.js và npm; cổng 18080/18081 chưa bị chiếm; có quyền tạo thư mục lab và cấu hình Nginx thử nghiệm. Các lệnh chỉ phục vụ lab, không sửa file trong thư mục học liệu ngoài hai file bài học được giao.

### 16.1. Tạo static file

~~~bash
sudo mkdir -p /tmp/nginx-cache-lab/assets
printf 'body { color: navy; }\n' | sudo tee /tmp/nginx-cache-lab/assets/app.css
~~~

File được Nginx phục vụ trực tiếp từ filesystem. Đây là đối tượng phù hợp để quan sát open_file_cache.

### 16.2. Tạo HTTP backend có bộ đếm

Tạo thư mục và file server.js:

~~~bash
mkdir -p proxy-cache-lab
cd proxy-cache-lab
~~~

~~~javascript
const http = require("node:http");

let hits = 0;

const server = http.createServer((req, res) => {
  hits += 1;

  res.writeHead(200, {
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "public, max-age=5",
    "X-Origin-Hit": String(hits)
  });

  res.end(JSON.stringify({
    path: req.url,
    originHit: hits,
    generatedAt: new Date().toISOString()
  }) + "\n");
});

server.listen(18081, "127.0.0.1", () => {
  console.log("HTTP backend listening on 127.0.0.1:18081");
});
~~~

Chạy:

~~~bash
node server.js
~~~

Backend trả cùng một endpoint nhưng tăng originHit sau mỗi request thực sự tới Node. Header Cache-Control đặt freshness 5 giây để Nginx có thể cache response trong khoảng đó.

### 16.3. Cấu hình Nginx

Thêm cấu hình vào context http của Nginx lab. Nếu file được include từ nginx.conf trong http block, chỉ đặt các directive server/upstream/proxy_cache_path bên trong context phù hợp, không lồng thêm http block.

~~~nginx
proxy_cache_path /var/cache/nginx/proxy-lab
    levels=1:2
    keys_zone=lab_cache:10m
    max_size=100m
    inactive=10m
    use_temp_path=off;

upstream cache_lab_backend {
    server 127.0.0.1:18081;
}

server {
    listen 127.0.0.1:18080;
    server_name cache.lab.test;

    root /tmp/nginx-cache-lab;

    open_file_cache max=1000 inactive=30s;
    open_file_cache_valid 10s;
    open_file_cache_min_uses 2;
    open_file_cache_errors on;

    location /assets/ {
        try_files $uri =404;
        expires 1h;
    }

    location /api/ {
        proxy_pass http://cache_lab_backend;

        proxy_cache lab_cache;
        proxy_cache_key "$scheme$host$request_uri";
        proxy_cache_methods GET HEAD;
        proxy_cache_valid 200 5s;

        proxy_cache_bypass $http_authorization $cookie_session;
        proxy_no_cache $http_authorization $cookie_session;

        proxy_cache_lock on;

        add_header X-Cache-Status $upstream_cache_status always;
    }
}
~~~

Lưu ý:

- open_file_cache đặt trong server để áp dụng cho file local trong server này.
- proxy_cache_path khai báo zone ở context http.
- proxy_cache chỉ bật ở location /api/.
- Response backend có Cache-Control max-age=5; proxy_cache_valid 200 5s là policy dự phòng khi response không cung cấp thời gian cache có ưu tiên cao hơn.
- Authorization và cookie session làm request bypass cache và không lưu response.
- Location /assets/ không có proxy_pass nên không sử dụng proxy_cache.

Thư mục cache phải được Nginx worker/cache manager có quyền ghi theo user chạy Nginx. Tạo quyền phù hợp cho môi trường lab; không mở quyền ghi rộng cho mọi user trong production.

### 16.4. Kiểm tra cấu hình và listener

~~~bash
sudo nginx -t
sudo systemctl reload nginx
sudo ss -ltnp
~~~

Chỉ reload nếu nginx -t thành công. Trong container không dùng systemd, dùng cơ chế quản lý Nginx của môi trường.

Xác nhận Nginx lắng nghe 127.0.0.1:18080 và Node backend lắng nghe 127.0.0.1:18081.

### 16.5. Kiểm tra static file local

~~~bash
curl -i http://127.0.0.1:18080/assets/app.css
curl -i http://127.0.0.1:18080/assets/app.css
~~~

Kỳ vọng:

- Response body vẫn là nội dung CSS.
- Header Expires/Cache-Control được tạo bởi expires 1h.
- Không có X-Cache-Status do proxy_cache tạo cho location static.
- Nginx có thể dùng open_file_cache để tái sử dụng metadata/file descriptor.

Hai response giống nhau không chứng minh open_file_cache đang cache body. Không có response body HIT/MISS ở đây.

### 16.6. Kiểm tra proxy_cache MISS rồi HIT

Gọi API lần đầu:

~~~bash
curl -i http://127.0.0.1:18080/api/item
~~~

Kỳ vọng header:

~~~text
X-Cache-Status: MISS
X-Origin-Hit: 1
~~~

Gọi lại ngay:

~~~bash
curl -i http://127.0.0.1:18080/api/item
~~~

Kỳ vọng:

~~~text
X-Cache-Status: HIT
X-Origin-Hit: 1
~~~

Body và X-Origin-Hit giữ nguyên vì response thứ hai được Nginx lấy từ proxy_cache. Node backend không cần xử lý request thứ hai trong thời gian cache còn fresh.

### 16.7. Chờ TTL hết hạn

Chờ hơn 5 giây rồi gọi lại:

~~~bash
sleep 6
curl -i http://127.0.0.1:18080/api/item
~~~

Kỳ vọng response được lấy lại từ upstream, cache status có thể là EXPIRED hoặc trạng thái MISS tùy tình huống/entry; X-Origin-Hit tăng lên.

Gọi lại ngay sau đó sẽ có HIT với giá trị originHit mới.

### 16.8. Thử bypass khi có Authorization

~~~bash
curl -i -H 'Authorization: Bearer lab-token' \
  http://127.0.0.1:18080/api/item
~~~

Kỳ vọng:

- X-Cache-Status là BYPASS.
- Node backend nhận request mới và originHit tăng.
- Response không được lưu vào cache theo điều kiện proxy_no_cache.

Gọi lại không có Authorization; Nginx có thể trả response public trước đó nếu entry đó vẫn fresh. Đây là lý do cần kiểm tra cả bypass và no_cache trong cùng policy.

Backend lab không xác thực token và không tạo nội dung cá nhân; header chỉ dùng để mô phỏng điều kiện bypass. Không dùng lab này làm mẫu authentication production.

### 16.9. Thử một URL static không tồn tại

~~~bash
curl -i http://127.0.0.1:18080/assets/missing.css
~~~

Nginx trả 404. Với open_file_cache_errors on, lỗi lookup có thể được giữ theo policy cache. Nếu sau đó tạo file cùng pathname, hãy quan sát thời gian entry được validate lại và thử lại request. Đây là ví dụ về negative lookup caching, không phải proxy_cache lưu response 404.

### 16.10. Quan sát log và đối chiếu hai cơ chế

Kiểm tra log access/error của Nginx và log Node backend:

~~~bash
sudo tail -n 80 /var/log/nginx/access.log
sudo tail -n 80 /var/log/nginx/error.log
~~~

So sánh:

| Thử nghiệm | Nguồn dữ liệu | Dấu hiệu |
| --- | --- | --- |
| GET /assets/app.css | File local | Nginx phục vụ file; không có proxy cache status. |
| GET /api/item lần đầu | HTTP backend | MISS và backend counter tăng. |
| GET /api/item lần hai trong TTL | proxy_cache | HIT và backend counter không tăng. |
| GET /api/item sau TTL | HTTP backend | EXPIRED/MISS và backend counter tăng. |
| GET /api/item có Authorization | HTTP backend | BYPASS, response không lưu theo proxy_no_cache. |
| GET /assets/missing.css | Filesystem lookup | 404; open_file_cache_errors có thể giữ lookup error. |

open_file_cache không có response header HIT/MISS. Muốn đánh giá tác động hiệu năng của nó, hãy so sánh workload filesystem và thời gian phục vụ trong điều kiện lặp lại, đồng thời giữ các yếu tố khác giống nhau.

### 16.11. Dọn dẹp lab

- Gỡ server block và proxy_cache_path thử nghiệm khỏi cấu hình được include.
- Chạy nginx -t và reload đúng instance.
- Dừng Node.js server.
- Xóa thư mục cache, static assets và thư mục lab theo chính sách máy thử.
- Xác nhận không còn listener loopback 18080/18081.
- Không xóa nhầm cache hoặc nội dung của Nginx production khi dọn lab.

## 17. Lỗi cấu hình và chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Static file vẫn đọc từ disk dù bật open_file_cache | open_file_cache giữ descriptor/metadata, không giữ body response. | Phân biệt file bytes, OS page cache và metadata cache. |
| Không thấy X-Cache-Status cho static URL | Location không dùng proxy_cache. | Kiểm tra location và proxy_pass. |
| API gọi backend mỗi lần | proxy_cache chưa bật, key khác nhau hoặc response không cacheable. | Kiểm tra zone, key, Cache-Control, Set-Cookie, Vary và status. |
| Cache HIT trả dữ liệu cũ | TTL quá dài, key không phù hợp hoặc response cần invalidation/revalidation. | Kiểm tra freshness, Cache-Control, ETag, Last-Modified và cache key. |
| User A nhận response của user B | Cache key/policy không phân biệt identity hoặc response private bị cache. | Bypass/no_cache, Authorization, cookie, tenant và Vary. |
| Authorization request vẫn đọc cache | Chỉ cấu hình proxy_no_cache mà thiếu bypass. | Thêm proxy_cache_bypass cho điều kiện tương ứng. |
| Response cá nhân bị lưu cache | Chỉ cấu hình bypass mà thiếu no_cache. | Thêm proxy_no_cache cùng điều kiện. |
| Cache MISS đồng loạt gây backend quá tải | Nhiều request cùng populate một key. | Xem proxy_cache_lock và request concurrency. |
| Entry bị xóa dù TTL chưa hết | inactive hết hạn hoặc max_size/cache manager dọn entry. | Phân biệt inactive với freshness TTL; kiểm tra disk/cache manager. |
| File mới tạo nhưng vẫn 404 một lúc | open_file_cache_errors giữ lookup error hoặc entry chưa được validate. | Kiểm tra open_file_cache_errors và open_file_cache_valid. |
| File được cập nhật nhưng client vẫn thấy nội dung cũ | open file/metadata validation, browser/CDN freshness hoặc URL không đổi. | Kiểm tra file path, versioned filename, Cache-Control và từng cache layer. |
| Cache disk tăng liên tục | max_size chưa phù hợp, inactive dài hoặc cache path thiếu dung lượng. | Kiểm tra max_size, inactive, filesystem và cache manager. |
| Cache zone không khởi tạo | Sai path/permission hoặc keys_zone không hợp lệ. | nginx -t, quyền thư mục và error log. |
| Response không cache dù status 200 | Header Cache-Control/Set-Cookie/Vary hoặc điều kiện bypass/no_cache. | Xem response headers và biến điều kiện. |
| Nginx trả stale response ngoài mong đợi | proxy_cache_use_stale cho phép dùng stale trong tình huống đó. | Kiểm tra policy stale và log cache status. |

### 17.1. Phân biệt lỗi cache và lỗi origin

Khi response sai, hãy kiểm tra theo thứ tự:

1. Request có tới đúng Nginx virtual host/location không?
2. Cache key được tạo từ host, scheme, URI/query và các biến thể cần thiết chưa?
3. Trạng thái là HIT, MISS, BYPASS, EXPIRED, STALE hay REVALIDATED?
4. Upstream có nhận request không và trả header/body gì?
5. Response có Set-Cookie, Cache-Control, Expires hoặc Vary không?
6. Browser/CDN có đang trả response cũ trước khi request tới Nginx không?
7. Static file path, permission, symlink và metadata có đúng không?

Đừng xóa toàn bộ cache trước khi biết lỗi nằm ở cache layer nào. Việc purge hoặc xóa thư mục cache có thể làm backend nhận một lượng request MISS lớn cùng lúc.

## 18. Chọn cấu hình theo workload

| Workload | Cơ chế phù hợp | Lý do |
| --- | --- | --- |
| Nhiều request đọc cùng file local | open_file_cache | Giảm lookup/open và metadata operations. |
| Static assets có filename hash | Browser/CDN Cache-Control + open_file_cache tùy workload | Client giữ response; Nginx tối ưu file lookup. |
| API GET public ít thay đổi | proxy_cache | Tái sử dụng response HTTP và giảm tải origin. |
| API trả profile theo session | Không cache hoặc cache partition có kiểm chứng | Tránh response riêng tư đi sang user khác. |
| Response có dữ liệu realtime | TTL ngắn hoặc không cache | Giảm độ cũ của dữ liệu. |
| Backend thỉnh thoảng mất kết nối | proxy_cache_use_stale có kiểm soát | Có thể phục vụ dữ liệu cũ trong thời gian phục hồi. |
| File được tạo/xóa liên tục | Cẩn trọng với open_file_cache_errors và valid | Negative lookup cache có thể làm chậm nhận biết file mới. |
| Nội dung thay đổi theo ngôn ngữ | Vary/cache key đúng chiều | Mỗi biến thể cần cache representation riêng. |

### 18.1. Cách chọn open_file_cache

Bắt đầu bằng câu hỏi:

- Có nhiều file local được truy cập lặp lại không?
- Chi phí open/stat/lookup có đáng kể trong profiling không?
- Có nhiều file ít dùng khiến cache bị churn không?
- File có được ghi đè thường xuyên không?
- Ứng dụng có chấp nhận khoảng validation metadata không?
- Error caching có phù hợp với quy trình publish file không?

Không bật open_file_cache với max rất lớn chỉ vì số đó có vẻ an toàn. Theo dõi số file hoạt động, descriptor usage và giới hạn của hệ điều hành.

### 18.2. Cách chọn proxy_cache

Bắt đầu bằng câu hỏi:

- Response có public và giống nhau giữa các client đủ điều kiện không?
- Cache key có phân biệt mọi chiều làm thay đổi response không?
- TTL tối đa mà nghiệp vụ chấp nhận là bao lâu?
- Backend có gửi Cache-Control/Expires/ETag/Last-Modified không?
- Có cần stale khi backend lỗi không?
- Có nguy cơ cache stampede không?
- Có cần bypass và không lưu response có credential không?
- Có đủ disk/memory và quy trình theo dõi cache status không?

Cache policy nên xuất phát từ semantics của response, không phải chỉ từ việc endpoint dùng GET.

## 19. Checklist triển khai production

### open_file_cache

1. Chỉ bật trong HTTP context phù hợp: http, server hoặc location.
2. Chọn max theo số file được truy cập và tài nguyên descriptor.
3. Chọn inactive theo tần suất truy cập.
4. Chọn valid theo yêu cầu phát hiện thay đổi file.
5. Chọn min_uses để tránh giữ file hiếm dùng không cần thiết.
6. Chỉ bật errors khi hiểu tác động negative lookup caching.
7. Kiểm tra quy trình publish, rename, symlink, permission và file rotation.
8. Phân biệt metadata cache với OS page cache và sendfile.

### proxy_cache

9. Đặt proxy_cache_path trong http context.
10. Dùng keys_zone và cache path có quyền ghi phù hợp.
11. Đặt max_size/inactive theo dung lượng và chính sách eviction.
12. Bật proxy_cache tại đúng location có response public/cacheable.
13. Chọn cache key phân biệt host, URI, query và response variants.
14. Tôn trọng Cache-Control, Expires, Set-Cookie và Vary.
15. Dùng proxy_cache_bypass để tránh đọc cache cho request cần bypass.
16. Dùng proxy_no_cache để tránh lưu response cần loại trừ.
17. Cân nhắc proxy_cache_lock khi có nhiều request MISS cùng key.
18. Cân nhắc stale/background update/revalidate theo yêu cầu consistency.
19. Log $upstream_cache_status và theo dõi cache hit ratio.
20. Không cache dữ liệu riêng tư nếu chưa chứng minh isolation.

### Rollout và kiểm chứng

21. Chạy nginx -t trước reload.
22. Kiểm tra static content và API endpoint riêng biệt.
23. Thử cache MISS/HIT/EXPIRED/BYPASS bằng request có kiểm soát.
24. Thử hai user/session khác nhau để xác minh không rò response.
25. Kiểm tra disk usage, cache manager và filesystem free space.
26. Đo hiệu năng trước/sau với workload tương đương.
27. Có cách rollback cache policy nếu response cũ hoặc sai xuất hiện.

~~~mermaid
flowchart TD
    A["Nginx nhận HTTP request"] --> B{"Nội dung ở đâu?"}
    B -->|"File local"| C["Filesystem lookup"]
    C --> D["open_file_cache"]
    D --> E["Descriptor/metadata phù hợp?"]
    E --> F["Đọc file bytes"]
    F --> G["Trả response"]
    B -->|"HTTP upstream"| H["Tạo cache key"]
    H --> I{"Cache entry fresh?"}
    I -->|"Có"| J["proxy_cache HIT"]
    J --> G
    I -->|"Không"| K["Bypass/lock/revalidate policy"]
    K --> L["Gọi upstream"]
    L --> M{"Response được phép cache?"}
    M -->|"Có"| N["Lưu response theo TTL"]
    M -->|"Không"| O["Trả response, không lưu"]
    N --> G
    O --> G
~~~

## 20. Câu hỏi tự kiểm tra

**Câu 1.** open_file_cache giữ những loại thông tin nào?

**Câu 2.** Vì sao open_file_cache không được xem là HTTP response body cache?

**Câu 3.** open_file_cache_valid 10s đặt TTL cho nội dung file hay chu kỳ validation metadata?

**Câu 4.** open_file_cache_min_uses có ý nghĩa gì?

**Câu 5.** open_file_cache_errors on có thể ảnh hưởng thế nào khi một file mới được publish sau lần lookup 404?

**Câu 6.** proxy_cache lưu dữ liệu ở những thành phần nào?

**Câu 7.** keys_zone=api_cache:20m có nghĩa response body cache tối đa 20 MB không?

**Câu 8.** proxy_cache_path inactive khác proxy_cache_valid ở điểm nào?

**Câu 9.** proxy_cache_bypass khác proxy_no_cache thế nào?

**Câu 10.** Vì sao request có Authorization thường cần policy bypass/no_cache rõ ràng?

**Câu 11.** Header Set-Cookie và Vary: * ảnh hưởng thế nào tới proxy_cache?

**Câu 12.** proxy_cache_lock giải quyết vấn đề gì?

**Câu 13.** proxy_cache_use_stale có lợi ích và rủi ro nào?

**Câu 14.** expires 1h có bật open_file_cache hoặc proxy_cache không?

**Câu 15.** OS page cache khác open_file_cache thế nào?

**Câu 16.** Vì sao static asset có content hash phù hợp với Cache-Control immutable?

**Câu 17.** Vì sao X-Cache-Status HIT không xuất hiện ở một location chỉ phục vụ file local?

**Câu 18.** Nếu hai user khác nhau gọi cùng URL nhưng response phụ thuộc session, cần làm gì trước khi bật proxy_cache?

### Đáp án tham khảo

1. File descriptor, kích thước, mtime, thông tin tồn tại thư mục và có thể cả lỗi lookup file.
2. Vì nó giữ thông tin file để giảm lookup/open; Nginx vẫn đọc bytes file để tạo response.
3. Chu kỳ sau đó entry open_file_cache cần được xác thực lại.
4. Số lần truy cập tối thiểu trong khoảng inactive để file descriptor được giữ trong cache.
5. Lỗi lookup có thể được giữ cho đến khi entry được validation lại; file mới có thể chưa được nhận ra ngay.
6. Metadata/key trong shared memory zone và response files trên filesystem.
7. Không. Đây là dung lượng shared memory cho key/metadata; body được lưu thành cache files.
8. inactive loại entry không được truy cập trong thời gian đó; proxy_cache_valid quyết định freshness theo response status nếu header không đặt policy ưu tiên hơn.
9. bypass bỏ qua việc đọc cache; no_cache ngăn lưu response hiện tại vào cache.
10. Vì response có thể phụ thuộc danh tính người dùng; cache chung có nguy cơ trả nhầm dữ liệu.
11. Set-Cookie mặc định khiến response không được cache; Vary: * cũng ngăn cache, còn Vary cụ thể phân biệt variants.
12. Giảm nhiều request cùng lúc gọi upstream để tạo cùng một cache entry.
13. Có thể tiếp tục phục vụ khi origin lỗi; rủi ro là trả dữ liệu cũ không phù hợp nghiệp vụ.
14. Không. expires điều khiển header freshness phía client; open_file_cache và proxy_cache là các cơ chế riêng.
15. OS page cache giữ page bytes của file trong kernel; open_file_cache giữ descriptor và metadata.
16. Khi nội dung đổi, filename/hash đổi theo; browser có thể cache URL cũ lâu mà không nhầm nội dung mới.
17. Vì location không dùng HTTP proxy cache; open_file_cache không có response HIT/MISS.
18. Phải phân tích chiều dữ liệu phụ thuộc identity, thiết kế cache key/isolation hoặc bypass/no_cache; nếu không chứng minh được an toàn thì không cache.

## 21. Tài liệu tham khảo

- [Nginx HTTP core module](https://nginx.org/en/docs/http/ngx_http_core_module.html) — open_file_cache, open_file_cache_valid, open_file_cache_min_uses và open_file_cache_errors.
- [Nginx HTTP proxy module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html) — proxy_cache_path, proxy_cache_key, proxy_cache_valid, bypass/no_cache, cache lock, stale và revalidation.
- [NGINX Admin Guide: Content Caching](https://docs.nginx.com/nginx/admin-guide/content-cache/content-caching/) — cấu hình và vận hành HTTP content cache.
- [Nginx HTTP headers module](https://nginx.org/en/docs/http/ngx_http_headers_module.html) — expires và add_header để điều khiển response headers.

**Kết luận:** hãy chọn cache theo đúng dữ liệu cần tái sử dụng. **open_file_cache** tối ưu việc Nginx tra cứu và mở file local bằng cách giữ descriptor/metadata; **proxy_cache** lưu response HTTP từ upstream để tái sử dụng theo key và freshness policy. OS page cache giữ bytes file trong kernel, còn Cache-Control/Expires điều khiển cache ở browser/CDN. Thiết kế đúng cần tách rõ các lớp này, đặt TTL/validation phù hợp, kiểm soát response riêng tư và quan sát cache status trước khi đưa vào production.
