# Ảnh hưởng của Cache-Control, Expires, Set-Cookie và Vary

## 1. Vì sao bốn header này quyết định hành vi cache?

Trong module **NETWORK_PROXY_NGINX**, Nginx được thực hành làm web server và reverse proxy với virtual host, location, upstream, cân bằng tải, TLS/HTTPS, cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước backend. Khi Nginx hoặc một CDN lưu response để tái sử dụng, bốn nhóm header HTTP có ảnh hưởng trực tiếp tới việc response được lưu, được chia sẻ và được trả lại cho request sau:

- **Cache-Control**: quy định response có thể được lưu ở đâu, còn mới trong bao lâu và khi nào phải xác thực lại.
- **Expires**: cung cấp thời điểm tuyệt đối mà response hết hạn, chủ yếu để tương thích cơ chế cache HTTP cũ.
- **Set-Cookie**: mang cookie từ server về client; nó thường báo hiệu response có thể gắn với phiên người dùng, nhưng bản thân header này không phải chỉ thị cache hoàn chỉnh.
- **Vary**: cho biết response thay đổi theo những request header nào, để cache không dùng nhầm một biến thể cho request khác.

Một lỗi cache thường không xuất hiện dưới dạng lỗi cú pháp. Nó có thể khiến người dùng nhận nội dung cũ, ngôn ngữ sai, response đã cá nhân hóa của người khác hoặc cookie phiên không thuộc về họ. Vì vậy, khi cấu hình cache, phải hiểu đồng thời HTTP semantics, quy tắc cache của Nginx và cách ứng dụng tạo response.

Kiến trúc minh họa:

~~~text
Browser
   |
   | HTTP request
   v
Nginx reverse proxy / shared cache
   |                  |
   | cache HIT        | cache MISS / expired
   |                  v
   |              Application origin
   |                  |
   |<--- stored response + cache headers
   |
   v
Browser
~~~

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt private cache của trình duyệt với shared cache của Nginx/CDN.
2. Đọc và chọn đúng các chỉ thị Cache-Control phổ biến.
3. Hiểu sự khác nhau giữa no-cache, no-store, private và public.
4. Giải thích max-age, s-maxage, Expires, Date và Age.
5. Cấu hình chỉ thị Nginx expires và hiểu header mà nó tạo ra.
6. Hiểu vì sao Nginx proxy cache mặc định không lưu response có Set-Cookie.
7. Phân biệt proxy_hide_header với proxy_ignore_headers.
8. Dùng Vary để tách biến thể theo Accept-Encoding, Accept-Language hoặc Origin.
9. Phân biệt proxy_cache_bypass và proxy_no_cache.
10. Thiết kế cache key, TTL, revalidation và chính sách cho nội dung cá nhân hóa.
11. Kiểm thử HIT/MISS/REVALIDATED, cookie, cache-control và Vary bằng curl/log.

## 2. Private cache và shared cache

Không phải mọi cache đều có cùng phạm vi chia sẻ.

| Loại cache | Ví dụ | Có thể phục vụ nhiều người dùng? | Vai trò |
| --- | --- | --- | --- |
| Private cache | Cache trong trình duyệt của một người dùng | Không | Giảm tải và tăng tốc cho chính client đó. |
| Shared cache | Nginx proxy_cache, CDN, reverse proxy cache | Có | Dùng lại một response giữa nhiều request/client nếu chính sách cho phép. |
| Application cache | Redis, Memcached, cache trong ứng dụng | Tùy thiết kế | Lưu dữ liệu hoặc kết quả tính toán theo logic ứng dụng. |

**Cache-Control: private** cho phép cache riêng tư lưu response nhưng ngăn shared cache lưu response đó theo HTTP caching semantics.

**Cache-Control: no-store** yêu cầu cả private và shared cache không lưu response.

Một website có thể sử dụng nhiều lớp cache đồng thời:

~~~text
Browser private cache
        |
        v
CDN shared cache
        |
        v
Nginx proxy_cache
        |
        v
Application / origin
~~~

Một response được phép lưu ở trình duyệt chưa chắc được phép chia sẻ ở CDN hoặc Nginx. Hãy xác định rõ header nào đang điều khiển từng lớp.

### 2.1. Request header và response header

Cache-Control có thể xuất hiện ở cả request và response, nhưng ý nghĩa phụ thuộc phía gửi.

| Vị trí | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Request | Cache-Control: no-cache | Client yêu cầu cache không dùng response lưu sẵn nếu chưa xác thực lại thành công. |
| Request | Cache-Control: no-store | Cache không được lưu request hoặc response tương ứng. |
| Request | Cache-Control: max-age=0 | Client không muốn dùng response đã quá tuổi bằng 0; thường dẫn tới validation hoặc fetch lại. |
| Response | Cache-Control: max-age=300 | Response có thể được dùng khi còn mới trong 300 giây. |
| Response | Cache-Control: private | Shared cache không được lưu response. |
| Response | Cache-Control: no-store | Cache không được lưu response. |

Không đọc một header Cache-Control mà bỏ qua chiều request/response. Khi chẩn đoán, hãy xem cả request headers, response headers và log trạng thái cache.

## 3. Các chỉ thị Cache-Control quan trọng

Cache-Control là response header chính để mô tả chính sách lưu trữ và tái sử dụng response.

### 3.1. max-age

Ví dụ:

~~~http
Cache-Control: max-age=600
~~~

Response có thời gian freshness 600 giây theo quy tắc tính tuổi của HTTP cache.

- max-age áp dụng cho cả private cache và shared cache.
- Khi response còn fresh, cache có thể dùng lại mà không cần hỏi origin.
- Khi đã stale, cache phải xác thực lại hoặc fetch response mới, trừ khi có quy tắc cho phép dùng stale.

Thường dùng cho nội dung công khai có thể dùng lại trong một khoảng thời gian xác định.

### 3.2. s-maxage

Ví dụ:

~~~http
Cache-Control: public, max-age=60, s-maxage=300
~~~

- Trình duyệt/private cache dùng max-age=60.
- Shared cache như Nginx hoặc CDN dùng s-maxage=300.
- s-maxage ghi đè max-age và Expires đối với shared cache.
- Với shared cache, s-maxage cũng mang ngữ nghĩa yêu cầu xác thực lại khi response đã stale.

Đây là cách đặt TTL khác nhau cho browser và reverse proxy. Chỉ dùng TTL dài hơn ở shared cache khi response thực sự có thể chia sẻ giữa người dùng.

### 3.3. public và private

~~~http
Cache-Control: public, max-age=300
~~~

public cho biết response có thể được lưu bởi shared cache nếu các điều kiện cache khác cho phép. Nó thường hữu ích khi response có những thuộc tính mà shared cache mặc định phải xử lý hạn chế, chẳng hạn request có Authorization.

~~~http
Cache-Control: private, max-age=300
~~~

private cho phép private cache lưu response nhưng không cho shared cache lưu response đó.

**public không tự loại bỏ dữ liệu cá nhân khỏi response.** Không đặt public cho trang tài khoản, dữ liệu theo tenant hoặc response phụ thuộc session chỉ để tăng cache hit ratio.

### 3.4. no-cache không có nghĩa là không lưu

~~~http
Cache-Control: no-cache
~~~

no-cache cho phép cache lưu response, nhưng cache không được dùng response đó để trả request tiếp theo nếu chưa xác thực lại thành công với origin.

Ví dụ, trình duyệt có thể giữ response trong cache, nhưng trước khi dùng lại phải hỏi server xem response còn hợp lệ không. Nếu origin trả **304 Not Modified**, cache có thể dùng body đã lưu cùng metadata được cập nhật.

Dùng no-cache khi muốn giữ khả năng validation nhưng cần origin kiểm tra tính mới trước mỗi lần tái sử dụng.

### 3.5. no-store mới là chỉ thị cấm lưu

~~~http
Cache-Control: no-store
~~~

no-store yêu cầu cache không lưu request hoặc response. Đây là lựa chọn thường dùng cho response chứa thông tin nhạy cảm hoặc không được phép lưu trữ.

Không nhầm:

| Chỉ thị | Cache có thể lưu? | Có thể dùng lại mà không hỏi origin? |
| --- | --- | --- |
| no-cache | Có thể lưu | Không, cần validation thành công. |
| no-store | Không được lưu | Không được dùng response như cache entry. |
| private | Private cache được lưu | Có thể dùng khi còn fresh; shared cache không được lưu. |

no-store là chỉ thị giao thức, không phải bảo đảm tuyệt đối chống rò rỉ. Nó không thay thế TLS, kiểm soát quyền truy cập, bảo vệ log, chính sách retention hoặc việc xóa dữ liệu đã được lưu ở một hệ thống trước đó.

### 3.6. must-revalidate và proxy-revalidate

~~~http
Cache-Control: max-age=60, must-revalidate
~~~

Khi response đã stale, cache phải xác thực lại với origin trước khi dùng lại. Cache không được tự ý phục vụ response stale chỉ vì origin tạm thời không khả dụng.

proxy-revalidate có ngữ nghĩa tương tự cho shared cache. Chỉ thị s-maxage cũng mang ngữ nghĩa proxy-revalidate đối với shared cache.

Nếu Nginx được cấu hình phục vụ stale response khi lỗi upstream, phải đối chiếu chính sách đó với chỉ thị của origin. Không bật stale serving một cách máy móc cho response có yêu cầu phải revalidate.

### 3.7. immutable

~~~http
Cache-Control: public, max-age=31536000, immutable
~~~

immutable cho biết representation sẽ không thay đổi trong thời gian freshness. Nó hữu ích với asset có tên chứa content hash, ví dụ:

~~~text
/assets/app.7f3a91c2.js
/assets/logo.4b2d8e10.svg
~~~

Khi nội dung thay đổi, build mới tạo URL mới. Không đặt immutable cho URL ổn định như /assets/app.js nếu nội dung tại URL đó có thể được thay thế.

### 3.8. stale-while-revalidate và stale-if-error

Ví dụ:

~~~http
Cache-Control: public, max-age=60, stale-while-revalidate=30, stale-if-error=300
~~~

- stale-while-revalidate cho phép cache tiếp tục phục vụ response stale trong một khoảng thời gian khi thực hiện validation/update nền.
- stale-if-error cho phép cache dùng response stale khi origin gặp một số lỗi được quy định.

Đây là các cache extension; cần xác minh khả năng hỗ trợ của từng cache. Trong Nginx, các directive như proxy_cache_use_stale và proxy_cache_background_update điều khiển một phần hành vi stale/update. Chúng không thay thế việc phân loại response và kiểm tra tính đúng đắn của nội dung.

## 4. Expires: thời điểm tuyệt đối response hết hạn

Ví dụ:

~~~http
Expires: Wed, 10 Dec 2026 10:00:00 GMT
~~~

Expires chứa một HTTP-date tuyệt đối. Cache so sánh thời điểm này với thời gian hiện tại để xác định response còn fresh hay đã stale.

| Header/directive | Cách biểu diễn freshness |
| --- | --- |
| Cache-Control: max-age=600 | Khoảng thời gian tính bằng giây. |
| Cache-Control: s-maxage=600 | Khoảng thời gian cho shared cache. |
| Expires | Thời điểm tuyệt đối theo HTTP-date. |

Khi response có cả Cache-Control: max-age và Expires, max-age được ưu tiên. Với shared cache, s-maxage ưu tiên hơn cả max-age và Expires.

Ví dụ:

~~~http
Date: Wed, 10 Dec 2026 09:00:00 GMT
Cache-Control: max-age=600
Expires: Wed, 10 Dec 2026 12:00:00 GMT
~~~

Cache dùng max-age=600 thay vì chờ tới Expires lúc 12:00. Header Date và Age cũng tham gia vào việc tính tuổi hiện tại của response; cache không chỉ lấy thời điểm nhận response làm mốc mới trong mọi trường hợp.

### 4.1. Age cho biết response đã nằm trong cache bao lâu

Ví dụ:

~~~http
Age: 120
Cache-Control: max-age=600
~~~

Age: 120 cho biết response đã có tuổi hiện tại khoảng 120 giây theo cách tính HTTP cache. Nếu không có yếu tố khác, response còn khoảng 480 giây freshness.

Không cộng lại toàn bộ max-age mỗi khi response đi qua một cache khác. Các cache phải tính tuổi response xuyên suốt đường truyền.

### 4.2. Expires đã hết hạn

Nếu Expires nằm trong quá khứ, response đã stale. Cache có thể gửi conditional request để xác thực lại bằng ETag hoặc Last-Modified, hoặc fetch lại response mới.

Một Expires cố định có thể gây hành vi bất ngờ nếu đồng hồ các hệ thống lệch nhau. Với hệ thống mới, Cache-Control max-age/s-maxage thường dễ vận hành hơn vì biểu diễn thời lượng tương đối.

## 5. Chỉ thị expires của Nginx

Nginx có directive **expires** trong HTTP headers module. Directive này thêm hoặc điều chỉnh response headers **Expires** và **Cache-Control** cho các response code được hỗ trợ.

Cú pháp:

~~~nginx
expires time;
expires modified time;
expires epoch;
expires max;
expires off;
~~~

Directive có thể khai báo trong http, server, location hoặc if in location.

Mặc định, **expires off** nên Nginx không tự thêm hoặc sửa hai header này. Directive chỉ tác động tới các response code được headers module hỗ trợ, như 200, 201, 204, 206, 301, 302, 303, 304, 307 và 308. Hãy kiểm tra status thực tế nếu cấu hình expires dường như không có hiệu lực.

### 5.1. Thời lượng dương

~~~nginx
location /assets/ {
    expires 30d;
}
~~~

Nginx đặt Expires theo thời gian hiện tại cộng 30 ngày và tạo:

~~~http
Cache-Control: max-age=2592000
~~~

Đây là ví dụ phù hợp với asset công khai có thể dùng lại trong 30 ngày nếu nội dung tại URL không thay đổi ngoài dự kiến.

### 5.2. Thời lượng âm

~~~nginx
location /account/ {
    expires -1;
}
~~~

Thời lượng âm tạo Expires trong quá khứ và:

~~~http
Cache-Control: no-cache
~~~

Nó cho phép cache giữ response nhưng phải xác thực lại trước khi dùng lại. Nếu nội dung nhạy cảm không được phép lưu, dùng chính sách no-store phù hợp thay vì nghĩ rằng expires -1 cấm lưu.

### 5.3. epoch, max và off

~~~nginx
location /sensitive/ {
    expires epoch;
}
~~~

epoch đặt Expires về một thời điểm trong quá khứ và Cache-Control thành no-cache.

~~~nginx
location /versioned-assets/ {
    expires max;
}
~~~

max đặt Expires tới mốc xa trong tương lai và Cache-Control có max-age khoảng 10 năm. Chỉ dùng với URL bất biến, thường là file có content hash.

~~~nginx
location /api/ {
    expires off;
}
~~~

off tắt việc Nginx thêm hoặc sửa Expires/Cache-Control bằng directive expires ở cấp hiện tại. Nó không tự xóa các header mà backend gửi về.

Giá trị **0** tạo Expires tại thời điểm hiện tại và Cache-Control: max-age=0; giá trị âm tạo Expires trong quá khứ và Cache-Control: no-cache. Nếu muốn cấm cache lưu response, dùng no-store thay vì chỉ đặt max-age=0.

~~~nginx
location /frequently-changing/ {
    expires 0;
}
~~~

### 5.4. modified và thời điểm trong ngày

~~~nginx
location /archive/ {
    expires modified +24h;
}
~~~

Với modified, thời điểm Expires được tính từ mtime của file cộng thời lượng cấu hình. Nếu file cũ đã tồn tại lâu, thời điểm hết hạn có thể đã ở quá khứ ngay khi client nhận file.

Nginx cũng hỗ trợ thời điểm trong ngày với cú pháp @, ví dụ:

~~~nginx
expires @15h30m;
~~~

Chỉ dùng các dạng này khi chính sách cache thực sự cần phụ thuộc mtime hoặc thời điểm trong ngày. Với nội dung động từ upstream, thường nên để origin phát Cache-Control/Expires theo logic nghiệp vụ.

### 5.5. Chọn expires theo Content-Type

Có thể dùng map để chọn chính sách dựa trên response content type:

~~~nginx
map $sent_http_content_type $asset_expires {
    default                off;
    ~*image/               max;
    text/css               30d;
    application/javascript 30d;
    application/pdf        1d;
}

server {
    location / {
        expires $asset_expires;
    }
}
~~~

Map được khai báo trong http. Kiểm tra Content-Type thực tế mà Nginx gửi, đặc biệt với MIME type tùy chỉnh hoặc response proxied. Không dùng loại nội dung làm căn cứ duy nhất nếu một URL có thể chứa dữ liệu cá nhân.

### 5.6. expires tác động tới response header, không thay thế proxy_cache_valid

Cần phân biệt hai mục tiêu:

- **expires** tạo hoặc sửa Cache-Control/Expires mà client và các cache phía trước nhìn thấy.
- **proxy_cache_valid** đặt thời gian cache fallback cho response trong Nginx proxy cache khi response không cung cấp chỉ thị freshness có ưu tiên cao hơn.

Nếu Nginx vừa phục vụ tệp tĩnh vừa reverse proxy, hãy xác định directive đang áp dụng cho response nào. Với proxy_cache, thường nên dùng Cache-Control/Expires từ origin hoặc cấu hình proxy_cache_valid rõ ràng; không giả định expires ở headers filter sẽ tự đặt TTL nội bộ cho proxy cache.

Tránh tạo hai Cache-Control header mâu thuẫn bằng cách kết hợp expires và add_header Cache-Control không có chủ đích. Kiểm tra response cuối cùng bằng curl.

## 6. Set-Cookie và rủi ro cache nhầm phiên người dùng

Ví dụ response:

~~~http
HTTP/1.1 200 OK
Set-Cookie: session_id=abc123; Secure; HttpOnly; SameSite=Lax
Content-Type: text/html
~~~

Set-Cookie yêu cầu client lưu hoặc cập nhật cookie. Cookie thường mang session identifier, preference hoặc thông tin khác mà client gửi lại ở request sau.

Một response có Set-Cookie thường cần được đánh giá cẩn thận vì nó có thể chứa hoặc khởi tạo trạng thái riêng cho người dùng.

### 6.1. Set-Cookie không phải Cache-Control

Chỉ riêng header Set-Cookie không mô tả response có được lưu hay không, cache entry còn fresh bao lâu, response có thể chia sẻ giữa người dùng không hoặc cache có phải xác thực lại hay không.

Theo HTTP caching semantics, không nên coi Set-Cookie là chỉ thị no-store phổ quát cho mọi loại cache. Chính sách Cache-Control và quy tắc của cache implementation vẫn quan trọng.

Tuy nhiên, **Nginx proxy cache mặc định không lưu response có Set-Cookie**. Đây là cơ chế bảo vệ mặc định của Nginx để tránh lưu response có thể gắn với phiên người dùng.

### 6.2. Vì sao response Set-Cookie có thể nguy hiểm khi chia sẻ?

Giả sử backend trả trang dashboard cùng cookie:

~~~http
Set-Cookie: session_id=user-A-session; Secure; HttpOnly
Cache-Control: public, max-age=300
~~~

Nếu cache bị cấu hình bỏ qua xử lý Set-Cookie và lưu response này, request của người dùng B có thể nhận response hoặc cookie thuộc người dùng A.

Hậu quả có thể gồm:

- Session bị chia sẻ hoặc ghi đè.
- Nội dung cá nhân hóa lộ sang người dùng khác.
- Người dùng bị đăng nhập nhầm tài khoản.
- Dữ liệu tenant bị lẫn giữa các khách hàng.

Với response có session hoặc dữ liệu cá nhân, hãy dùng chính sách rõ ràng như:

~~~http
Cache-Control: private, no-store
~~~

hoặc ít nhất private nếu private browser cache được phép lưu theo chính sách. no-store phù hợp khi response không được lưu ở cache nào.

### 6.3. Nginx xử lý Set-Cookie trong proxy_cache

Mặc định, nếu upstream trả response có header **Set-Cookie**, Nginx không cache response đó.

Ví dụ:

~~~nginx
location /account/ {
    proxy_pass http://application;
    proxy_cache public_cache;
}
~~~

Nếu ứng dụng trả Set-Cookie, response đó vẫn được chuyển về client theo cấu hình bình thường, nhưng không được lưu trong proxy cache theo mặc định.

Điều này có thể làm cache hit ratio thấp hơn mong muốn nếu backend vô tình gửi Set-Cookie cho cả trang công khai. Hãy sửa logic ứng dụng để chỉ phát cookie khi cần, hoặc tách endpoint công khai và endpoint session. Đừng vội bỏ qua Set-Cookie chỉ để tăng tỷ lệ cache hit.

### 6.4. proxy_ignore_headers Set-Cookie rất nhạy cảm

~~~nginx
proxy_ignore_headers Set-Cookie;
~~~

Directive này làm Nginx ngừng xử lý Set-Cookie như một tín hiệu điều khiển cache từ upstream. Nó có thể khiến response có Set-Cookie được cache nếu các điều kiện khác cho phép.

**Không dùng directive này cho response có session cookie hoặc nội dung cá nhân hóa.** Nếu bật, cần chứng minh response thực sự an toàn để chia sẻ, kiểm thử nhiều client độc lập và có lý do kỹ thuật rõ ràng.

### 6.5. proxy_hide_header không giống proxy_ignore_headers

~~~nginx
proxy_hide_header Set-Cookie;
~~~

proxy_hide_header ngăn header Set-Cookie được gửi từ upstream tới client. Nó điều khiển việc chuyển header ra client.

Trong khi đó:

~~~nginx
proxy_ignore_headers Set-Cookie;
~~~

proxy_ignore_headers ngăn Nginx xử lý Set-Cookie như một header ảnh hưởng đến cache.

| Directive | Tác động |
| --- | --- |
| proxy_hide_header Set-Cookie | Ẩn header Set-Cookie khỏi response gửi tới client. |
| proxy_ignore_headers Set-Cookie | Bỏ qua tác động của Set-Cookie đối với logic xử lý response/cache. |

Ẩn cookie không phải cách làm response an toàn để cache. Nếu ứng dụng cần cookie session, không ẩn header tùy tiện vì có thể phá xác thực hoặc làm client không nhận được cookie.

## 7. Vary: cache phải phân biệt biến thể response

Một URL có thể tạo nhiều representation khác nhau tùy request header.

Ví dụ /manual/ trả HTML tiếng Việt nếu client gửi:

~~~http
Accept-Language: vi
~~~

và HTML tiếng Anh nếu client gửi:

~~~http
Accept-Language: en
~~~

Nếu cache chỉ dùng URL làm khóa và không biết response phụ thuộc Accept-Language, nó có thể trả bản tiếng Việt cho người yêu cầu tiếng Anh.

Header **Vary** thông báo những request header nào ảnh hưởng đến representation:

~~~http
Vary: Accept-Language
~~~

Cache phải so sánh các header được nêu trong Vary giữa request hiện tại và request đã tạo cache entry trước khi dùng lại response.

### 7.1. Các ví dụ Vary phổ biến

| Vary | Vì sao representation khác nhau? |
| --- | --- |
| Accept-Encoding | Server trả gzip, br hoặc nội dung không nén. |
| Accept-Language | Server trả nội dung theo ngôn ngữ. |
| Origin | Server trả CORS Access-Control-Allow-Origin theo origin của client. |
| Accept | Server chọn JSON, HTML hoặc định dạng khác theo content negotiation. |
| User-Agent | Một số hệ thống cũ trả nội dung khác theo loại thiết bị/trình duyệt. |

Ví dụ response:

~~~http
Content-Type: text/html
Vary: Accept-Language
~~~

Cache sẽ phân biệt representation được tạo từ request có Accept-Language khác nhau.

### 7.2. Vary: Accept-Encoding

Khi server có thể trả response nén hoặc không nén:

~~~http
Vary: Accept-Encoding
Content-Encoding: gzip
~~~

Nginx có directive:

~~~nginx
gzip_vary on;
~~~

Directive này cho phép thêm Vary: Accept-Encoding vào response khi gzip được bật và response được nén, giúp cache trung gian không dùng nhầm representation nén cho client không hỗ trợ.

Nếu response thay đổi theo Accept-Encoding nhưng thiếu Vary phù hợp, shared cache có thể phục vụ representation sai cho request khác.

### 7.3. Vary: Origin cho CORS

Một API có thể phản hồi:

~~~http
Access-Control-Allow-Origin: https://app.example.com
Vary: Origin
~~~

Nếu server chọn Access-Control-Allow-Origin theo request Origin, Vary: Origin giúp cache phân biệt response của các origin khác nhau.

Nếu server luôn trả cùng một giá trị wildcard không phụ thuộc request Origin, không nhất thiết phải thêm Vary: Origin. Hãy xác định response thực sự thay đổi theo header nào.

### 7.4. Vary: * không thể khớp để tái sử dụng

~~~http
Vary: *
~~~

Theo HTTP caching semantics, response có Vary: * không thể được coi là khớp với một request sau theo cách thông thường. **Nginx proxy cache không lưu response có Vary: *.**

Nếu origin gửi Vary: * ngoài dự kiến, kiểm tra middleware hoặc framework đang thêm header đó và quyết định có chủ ý hay không.

### 7.5. Vary: Cookie có thể tạo quá nhiều biến thể

~~~http
Vary: Cookie
~~~

Nếu cookie chứa session ID hoặc nhiều giá trị thay đổi theo từng người dùng, cache có thể tạo số lượng biến thể rất lớn, hầu như không có cache hit giữa người dùng.

Vary: Cookie cũng không tự thay thế authorization. Với nội dung phụ thuộc session, thường nên bypass và không lưu trong shared cache thay vì cố cache theo toàn bộ cookie header.

### 7.6. Vary không thay thế cache key và access policy

Vary xử lý các request header được response chỉ định. Nó không tự phân loại mọi yếu tố cá nhân hóa như session state ở backend, user identity được xác thực ngoài header, tenant được suy ra từ token, quyền truy cập trong database hoặc cookie mà response quên khai báo trong Vary.

Nếu response phụ thuộc dữ liệu riêng tư nhưng thiếu Vary hoặc không có bypass/no-cache, cache có thể trả nhầm nội dung. Với response cá nhân hóa, cách an toàn thường là không dùng shared cache.

## 8. Nginx proxy_cache đọc các header theo thứ tự nào?

Khi cấu hình Nginx proxy cache, thời gian lưu response có thể được xác định bởi:

1. **X-Accel-Expires** từ upstream.
2. Nếu không có X-Accel-Expires, các header **Expires** hoặc **Cache-Control**.
3. Nếu response không cung cấp thời gian cache phù hợp, cấu hình **proxy_cache_valid** có thể đặt thời gian mặc định.

Ví dụ upstream gửi:

~~~http
X-Accel-Expires: 30
Cache-Control: public, max-age=600
~~~

Nginx dùng thời gian cache 30 giây theo X-Accel-Expires.

Nếu X-Accel-Expires có giá trị **0**, response không được cache. Nếu header này không có, Nginx xét Expires/Cache-Control.

### 8.1. Set-Cookie và Vary trong quy tắc cache Nginx

Nginx proxy cache mặc định:

- Không cache response có Set-Cookie.
- Không cache response có Vary: *.
- Cache response có Vary khác * theo các request header được Vary chỉ định.
- Xử lý Cache-Control và Expires để xác định khả năng lưu và freshness.

Các hành vi này có thể bị thay đổi bằng **proxy_ignore_headers**. Chỉ thay đổi khi hiểu rõ hệ quả.

### 8.2. proxy_cache_valid là fallback TTL

~~~nginx
location /public-api/ {
    proxy_cache public_cache;
    proxy_cache_valid 200 301 302 5m;
    proxy_pass http://application;
}
~~~

Nếu upstream không đưa ra thời gian cache có ưu tiên cao hơn, Nginx có thể cache status 200, 301 và 302 trong 5 phút.

Có thể đặt thời gian khác theo status:

~~~nginx
proxy_cache_valid 200 302 10m;
proxy_cache_valid 404 1m;
~~~

Nếu chỉ khai báo thời lượng mà không chỉ định status, Nginx áp dụng cho 200, 301 và 302. Dùng any có thể cache mọi status; phải đánh giá cẩn thận vì response lỗi hoặc response nhạy cảm có thể bị lưu ngoài ý muốn.

### 8.3. Cache header từ origin có ưu tiên hơn proxy_cache_valid

Nếu origin gửi Cache-Control hoặc Expires hợp lệ, các header này có ưu tiên hơn TTL fallback của proxy_cache_valid.

Ví dụ:

~~~http
Cache-Control: private, no-store
~~~

Không nên kỳ vọng proxy_cache_valid 200 1h ghi đè chính sách no-store của upstream. Nếu Nginx được cấu hình bỏ qua Cache-Control, đó là một thay đổi chính sách riêng và có thể làm lộ dữ liệu.

## 9. Cache key và Vary

Nginx cần xác định response cache entry thuộc request nào. Chỉ thị **proxy_cache_key** định nghĩa khóa cache.

Mặc định:

~~~nginx
proxy_cache_key $scheme$proxy_host$request_uri;
~~~

Khóa thường bao gồm scheme HTTP/HTTPS, tên upstream proxy host và URI đầy đủ, thường bao gồm query string qua request_uri.

Có thể đặt key riêng:

~~~nginx
proxy_cache_key "$scheme$host$request_uri";
~~~

Điều này hữu ích nếu một upstream phục vụ nhiều hostname và nội dung khác nhau theo Host.

### 9.1. Không bỏ query string khi query ảnh hưởng nội dung

Giả sử API:

~~~text
/products?page=1
/products?page=2
~~~

Nếu cache key chỉ dùng $uri, hai request có thể dùng chung cache entry vì $uri không chứa query string. Khi query thay đổi nội dung, dùng $request_uri hoặc bổ sung query phù hợp vào key.

Không loại bỏ query parameters chỉ để tăng hit ratio nếu chúng ảnh hưởng kết quả.

### 9.2. Vary và proxy_cache_key làm hai nhiệm vụ liên quan

- **proxy_cache_key** xác định khóa cơ sở của request.
- **Vary** yêu cầu cache phân biệt representation theo các request header được chỉ định trong response.

Nginx tự xử lý Vary trong proxy cache. Không cần tự thêm mọi header vào cache key nếu origin đã phát Vary đúng. Tuy nhiên, hãy kiểm tra response thật và đảm bảo origin không quên Vary cho một representation phụ thuộc header.

### 9.3. Không cache theo Cookie một cách vô thức

Thêm toàn bộ $http_cookie vào cache key có thể tạo rất nhiều biến thể và lưu nội dung cá nhân hóa. Nếu response thực sự phụ thuộc cookie session, thường bypass cache và không lưu response thay vì cố biến cookie thành cache key.

Với preference không nhạy cảm như ngôn ngữ, có thể chuẩn hóa thành một giá trị allowlist nhỏ và dùng map nếu ứng dụng được thiết kế để chia sẻ theo preference đó. Phải bảo đảm mọi yếu tố khác có thể cá nhân hóa response cũng đã được xử lý.

## 10. proxy_cache_bypass và proxy_no_cache

Hai directive này thường cần đi cùng nhau khi request có thông tin xác thực hoặc cookie.

### 10.1. proxy_cache_bypass

~~~nginx
proxy_cache_bypass $http_authorization;
~~~

Nếu một tham số có giá trị khác rỗng và khác 0, Nginx không dùng cache để trả response cho request đó. Request được chuyển tới upstream.

Nó kiểm soát **đọc cache**.

### 10.2. proxy_no_cache

~~~nginx
proxy_no_cache $http_authorization;
~~~

Nếu điều kiện có giá trị khác rỗng và khác 0, response nhận từ upstream sẽ không được lưu vào cache.

Nó kiểm soát **ghi cache**.

### 10.3. Vì sao thường cần cả hai?

Nếu chỉ bypass, request có Authorization không đọc cache nhưng response upstream vẫn có thể được lưu nếu không có điều kiện ngăn ghi.

Nếu chỉ no_cache, request có Authorization có thể đọc một cache entry đã tồn tại; response mới không được lưu nhưng response cũ vẫn có thể được trả.

Mẫu an toàn hơn cho route có cookie/Authorization:

~~~nginx
map $http_authorization $skip_auth_cache {
    default 1;
    ""      0;
}

map $http_cookie $skip_cookie_cache {
    default 1;
    ""      0;
}

server {
    location /api/ {
        proxy_cache public_cache;

        proxy_cache_bypass $skip_auth_cache $skip_cookie_cache;
        proxy_no_cache     $skip_auth_cache $skip_cookie_cache;

        proxy_pass http://application;
    }
}
~~~

Trong ví dụ, bất kỳ request nào có Authorization hoặc Cookie đều bỏ qua cache và không lưu response. Đây là chính sách bảo thủ, có thể làm giảm hit ratio nếu ứng dụng dùng cookie vô hại; chỉ nới lỏng sau khi phân loại cookie và response rõ ràng.

## 11. Cấu hình mẫu: cache asset công khai

Ví dụ sau tạo cache zone dùng chung và cache các asset công khai:

~~~nginx
http {
    proxy_cache_path /var/cache/nginx/public
        levels=1:2
        keys_zone=public_cache:50m
        max_size=5g
        inactive=60m
        use_temp_path=off;

    upstream static_origin {
        server 10.20.1.11:8080;
        server 10.20.1.12:8080;
    }

    server {
        listen 8080;
        server_name assets.example.test;

        location /assets/ {
            proxy_pass http://static_origin;

            proxy_set_header Host $host;

            proxy_cache public_cache;
            proxy_cache_key "$scheme$host$request_uri";

            proxy_cache_valid 200 301 302 10m;
            proxy_cache_revalidate on;
            proxy_cache_lock on;

            add_header X-Cache-Status $upstream_cache_status always;
        }
    }
}
~~~

Các thành phần:

- **proxy_cache_path** khai báo vị trí file cache và shared memory zone.
- **keys_zone** giữ metadata của cache key trong shared memory.
- **max_size** đặt giới hạn dung lượng cache trên đĩa; cache manager có thể dọn entry cũ khi cần.
- **inactive** quy định entry không được truy cập trong khoảng thời gian này có thể bị xóa, dù nó còn fresh.
- **proxy_cache** bật cache zone tại location.
- **proxy_cache_valid** đặt TTL fallback theo status.
- **proxy_cache_revalidate** cho phép xác thực lại response stale bằng If-Modified-Since và If-None-Match khi có validator.
- **proxy_cache_lock** giúp hạn chế nhiều request đồng thời cùng tạo một cache entry mới.
- **X-Cache-Status** hỗ trợ quan sát cache; chỉ giữ header chẩn đoán nếu chính sách môi trường cho phép.

Origin có thể trả:

~~~http
Cache-Control: public, max-age=3600
Vary: Accept-Encoding
ETag: "asset-v42"
~~~

Nginx tôn trọng Cache-Control và Vary từ upstream. Nếu origin trả Set-Cookie hoặc Vary: *, response không được cache theo mặc định.

### 11.1. Không dùng cache zone chung cho mọi nội dung một cách mù quáng

Một cache zone có thể được chia sẻ giữa nhiều location, nhưng cần thống nhất:

- Cache key có phân biệt hostname và scheme phù hợp không?
- Các route có cùng chính sách freshness không?
- Có response cá nhân hóa hoặc Authorization không?
- Có cần tách cache zone theo loại nội dung/tenant không?
- Dung lượng và thời gian inactive có phù hợp không?

Tách cache zone có thể giúp vận hành và purge rõ hơn, nhưng không thay thế cache key đúng.

## 12. Cấu hình mẫu: không cache nội dung cá nhân hóa

Với trang tài khoản hoặc API phụ thuộc session, có thể chủ động bỏ qua cache:

~~~nginx
map $http_authorization $skip_auth_cache {
    default 1;
    ""      0;
}

map $http_cookie $skip_cookie_cache {
    default 1;
    ""      0;
}

server {
    location /account/ {
        proxy_pass http://application;

        proxy_cache public_cache;

        proxy_cache_bypass $skip_auth_cache $skip_cookie_cache;
        proxy_no_cache     $skip_auth_cache $skip_cookie_cache;

        add_header Cache-Control "private, no-store" always;
    }
}
~~~

Trong ví dụ:

- Request có Authorization hoặc Cookie không đọc cache.
- Response tương ứng không được lưu.
- Response client nhận được gắn private, no-store.

Đây là một chính sách bảo vệ nhiều lớp. Hãy xác định response của ứng dụng có thật sự nhạy cảm và kiểm tra các header từ upstream. Nếu dùng add_header, kiểm tra quy tắc kế thừa và tránh tạo Cache-Control mâu thuẫn với header origin.

Nếu mọi request tới route đều là dữ liệu cá nhân hóa, có thể tắt cache ở location bằng:

~~~nginx
location /account/ {
    proxy_cache off;
    proxy_pass http://application;

    add_header Cache-Control "private, no-store" always;
}
~~~

Không bật proxy_cache ở cấp cha rồi nghĩ rằng chỉ thêm Cache-Control là đủ nếu proxy config đang cố ý bỏ qua các header điều khiển.

## 13. Xác thực lại cache bằng ETag và Last-Modified

Một response có thể mang validator:

~~~http
ETag: "page-v17"
Last-Modified: Wed, 10 Dec 2026 08:00:00 GMT
Cache-Control: public, max-age=60
~~~

Khi response đã stale, cache có thể gửi conditional request:

~~~http
If-None-Match: "page-v17"
If-Modified-Since: Wed, 10 Dec 2026 08:00:00 GMT
~~~

Nếu nội dung chưa thay đổi, origin trả:

~~~http
HTTP/1.1 304 Not Modified
ETag: "page-v17"
Cache-Control: public, max-age=60
~~~

Cache có thể tiếp tục dùng body đã lưu và cập nhật metadata freshness. Không cần truyền lại toàn bộ body.

### 13.1. proxy_cache_revalidate

~~~nginx
location /catalog/ {
    proxy_cache public_cache;
    proxy_cache_revalidate on;

    proxy_cache_valid 200 10m;
    proxy_pass http://catalog_origin;
}
~~~

proxy_cache_revalidate on cho phép Nginx gửi conditional request khi cache item đã stale, dựa trên Last-Modified và ETag có trong response được lưu.

Điều này giảm băng thông khi nội dung ít thay đổi. Nó không làm response stale tự động fresh lại nếu origin không xác nhận.

### 13.2. no-cache và 304

Một response có:

~~~http
Cache-Control: no-cache
ETag: "v17"
~~~

có thể được lưu nhưng cần validation trước khi tái sử dụng. Nếu origin trả 304, cache có thể dùng representation đã lưu.

Đây là lý do no-cache khác no-store: một directive yêu cầu xác thực trước khi reuse; directive kia cấm lưu.

## 14. Vận hành stale cache và cập nhật nền

Với nội dung công khai, có thể muốn phục vụ bản stale trong lúc Nginx cập nhật cache hoặc origin gặp lỗi. Nginx có các directive:

~~~nginx
location /public-catalog/ {
    proxy_cache public_cache;

    proxy_cache_background_update on;
    proxy_cache_use_stale error timeout updating
                            http_500 http_502 http_503 http_504;

    proxy_cache_valid 200 5m;
    proxy_pass http://catalog_origin;
}
~~~

- **proxy_cache_background_update on** cho phép gửi subrequest nền để cập nhật cache item expired trong khi trả bản stale cho client.
- **proxy_cache_use_stale** cho phép dùng response stale trong các tình huống đã liệt kê, ví dụ lỗi, timeout hoặc đang cập nhật.

Chỉ dùng với dữ liệu có thể chấp nhận stale trong một khoảng thời gian. Không dùng mẫu này cho số dư tài khoản, quyền truy cập, trạng thái thanh toán hoặc nội dung cần tính mới tuyệt đối.

Nếu origin trả must-revalidate, no-cache hoặc no-store, hãy kiểm tra tương tác với stale-serving policy của phiên bản Nginx đang chạy. Không bật proxy_cache_use_stale để vô tình đi ngược yêu cầu freshness của ứng dụng.

## 15. Cache-Control, Expires, Set-Cookie và Vary tương tác ra sao?

| Response | Browser/private cache | Nginx shared proxy cache mặc định | Điểm cần chú ý |
| --- | --- | --- | --- |
| Cache-Control: public, max-age=300 | Có thể lưu và dùng khi fresh | Có thể cache nếu các điều kiện khác cho phép | Response phải thực sự chia sẻ an toàn. |
| Cache-Control: private, max-age=300 | Có thể lưu | Không nên lưu trong shared cache | Phù hợp response chỉ dành cho user. |
| Cache-Control: no-cache | Có thể lưu nhưng phải validate | Không dùng lại mà không validation; cần kiểm tra policy upstream | Không đồng nghĩa no-store. |
| Cache-Control: no-store | Không được lưu | Không được cache theo chính sách header mặc định | Không thay thế access control. |
| Expires trong tương lai | Có thể fresh tới thời điểm đó nếu không bị Cache-Control ưu tiên | Nginx có thể dùng nếu không có chỉ thị freshness ưu tiên hơn | Cache-Control max-age/s-maxage có ưu tiên cao hơn. |
| Set-Cookie | Không tự động đồng nghĩa no-store | Nginx mặc định không cache response có Set-Cookie | Không bỏ qua header này cho session response. |
| Vary: Accept-Encoding | Có thể lưu biến thể nén/không nén | Nginx phân biệt theo request header được Vary chỉ định | Origin phải phát Vary đúng. |
| Vary: * | Không thể reuse theo match thông thường | Nginx không cache response này | Kiểm tra vì sao origin phát wildcard. |

Bảng mô tả hành vi giao thức và mặc định Nginx; cache cụ thể có thể có cấu hình hoặc extension riêng. Luôn kiểm thử bằng response thực tế thay vì suy luận chỉ từ một header.

## 16. Bảo mật cache và các lỗi rò rỉ dữ liệu

### 16.1. Cache poisoning do cache key thiếu thành phần

Nếu response phụ thuộc query hoặc header nhưng cache key/Vary không phản ánh sự khác biệt, một request có thể làm cache lưu representation không phù hợp cho request khác.

Ví dụ:

~~~text
/search?q=public
/search?q=private
~~~

Nếu key chỉ dùng /search, hai kết quả có thể đụng nhau. Dùng request_uri hoặc thiết kế key bao gồm mọi thành phần ảnh hưởng response.

### 16.2. Cache deception

Nếu cấu hình location hoặc cache key phân loại URL sai, một endpoint động có thể bị coi như asset tĩnh. Ví dụ, một route tài khoản kết thúc bằng .css hoặc .jpg có thể vô tình đi vào location cache dài.

Không chỉ dựa vào phần mở rộng file. Xác định route, response headers, authentication và nội dung thực tế. Tách location static asset khỏi dynamic API.

### 16.3. Không tin Cache-Control từ request để cấp quyền

Client có thể gửi:

~~~http
Cache-Control: public
~~~

hoặc query parameter do ứng dụng tự định nghĩa. Những giá trị này không chứng minh response an toàn để chia sẻ.

Chính sách cache cho response cần được quyết định bởi origin hoặc cấu hình Nginx đáng tin cậy. Không dùng header client tự khai làm căn cứ bỏ qua authorization hay biến response riêng tư thành public.

### 16.4. Thay đổi chính sách không xóa cache entry cũ

Nếu một route trước đây cho phép cache và giờ đổi thành no-store, response đã được lưu trong cache có thể vẫn còn cho tới khi hết hạn, bị xóa hoặc bị thay thế theo cơ chế cache.

Khi thay đổi từ public sang private/no-store:

1. Xác định cache zone và cache key cũ.
2. Purge hoặc xóa entry theo quy trình được hỗ trợ.
3. Xác nhận mọi edge/CDN cache liên quan cũng đã được xử lý.
4. Kiểm thử bằng request của hai user/session khác nhau.
5. Kiểm tra response cũ không còn được phục vụ.

Không cho rằng chỉ deploy header mới là tự xóa nội dung đã lưu trước đó.

### 16.5. no-store không thay thế bảo vệ dữ liệu

Với response nhạy cảm, kết hợp:

- Authentication và authorization ở ứng dụng.
- HTTPS/TLS.
- Cache-Control: private, no-store phù hợp.
- proxy_cache_bypass và proxy_no_cache khi route có thể đi qua cache zone.
- Không log token/cookie hoặc nội dung nhạy cảm.
- Giới hạn quyền đọc thư mục cache trên filesystem.
- Chính sách retention và purge cho các cache ngoài Nginx.

## 17. Logging và kiểm tra cache status

Nginx cung cấp biến **$upstream_cache_status** để quan sát trạng thái cache.

Một log format:

~~~nginx
http {
    log_format cache_access
        'time=$time_iso8601 '
        'request="$request" '
        'status=$status '
        'cache=$upstream_cache_status '
        'upstream=$upstream_addr '
        'upstream_status=$upstream_status '
        'request_time=$request_time '
        'upstream_response_time=$upstream_response_time';

    access_log /var/log/nginx/cache-access.log cache_access;
}
~~~

Các trạng thái thường gặp:

| Giá trị | Ý nghĩa |
| --- | --- |
| MISS | Không có cache entry phù hợp; Nginx lấy response từ upstream. |
| HIT | Nginx dùng response còn fresh trong cache. |
| EXPIRED | Entry đã hết hạn; Nginx liên hệ upstream để cập nhật. |
| STALE | Nginx dùng response stale theo chính sách cho phép. |
| UPDATING | Một request đang cập nhật cache, request khác có thể nhận bản stale nếu cấu hình cho phép. |
| REVALIDATED | Cache entry stale được xác thực lại thành công và có thể dùng tiếp. |
| BYPASS | Request không đọc cache do điều kiện proxy_cache_bypass. |

$upstream_cache_status giúp chẩn đoán cache, nhưng không cho biết toàn bộ lý do HTTP semantics hoặc backend tạo response. Đối chiếu với Cache-Control, Expires, Set-Cookie, Vary và log ứng dụng.

### 17.1. Không log credential để chẩn đoán cache

Không ghi toàn bộ $http_cookie hoặc $http_authorization vào access log. Dùng trạng thái boolean như cache=BYPASS, request ID và URI đã được kiểm soát thay vì log token/session ID.

Nếu cần xác định request có cookie hay không, có thể dùng biến map tạo giá trị has_cookie=1/0 mà không xuất giá trị cookie thật.

## 18. Lab: kiểm tra bốn header với Nginx proxy_cache

Lab này dùng một origin thử nghiệm có thể trả các response khác nhau theo path và một Nginx proxy cache ở phía trước. Có thể dựng origin bằng ứng dụng mock HTTP bất kỳ; bài lab tập trung vào header và quan sát cache.

### 18.1. Sơ đồ lab

~~~text
curl / Browser
      |
      v
Nginx proxy :8080
      |
      | cache zone
      |
      +---- MISS / EXPIRED ----> Mock origin :9000
      |
      +<--- response headers/body
      |
      +---- HIT -------------> Client
~~~

Điều kiện:

- Nginx có HTTP proxy module.
- Một mock origin lắng nghe ở **127.0.0.1:9000**.
- Origin có endpoint trả header tùy chọn:
  - /public: Cache-Control public, max-age.
  - /private: Cache-Control private.
  - /nocache: Cache-Control no-cache và ETag.
  - /nostore: Cache-Control no-store.
  - /cookie: Set-Cookie.
  - /vary: Vary: Accept-Language.
  - /vary-star: Vary: *.
- Nginx lắng nghe ở **127.0.0.1:8080**.

Nếu dùng một mock server khác, giữ nguyên hành vi header tương ứng.

### 18.2. Cấu hình Nginx

~~~nginx
worker_processes 1;

events {
    worker_connections 1024;
}

http {
    proxy_cache_path /tmp/nginx-cache-lab
        levels=1:2
        keys_zone=lab_cache:10m
        max_size=100m
        inactive=10m
        use_temp_path=off;

    upstream mock_origin {
        server 127.0.0.1:9000;
    }

    log_format cache_lab
        'request="$request" '
        'status=$status '
        'cache=$upstream_cache_status '
        'upstream=$upstream_addr '
        'request_time=$request_time';

    server {
        listen 127.0.0.1:8080;
        server_name localhost;

        access_log /var/log/nginx/cache-lab.log cache_lab;

        location / {
            proxy_pass http://mock_origin;

            proxy_set_header Host $host;

            proxy_cache lab_cache;
            proxy_cache_key "$scheme$host$request_uri";
            proxy_cache_valid 200 1m;

            add_header X-Cache-Status $upstream_cache_status always;
        }
    }
}
~~~

Đây là lab ngắn để quan sát hành vi mặc định. Không dùng cache zone trong /tmp cho production. Production cần filesystem, quyền truy cập, dung lượng, retention và monitoring được thiết kế riêng.

### 18.3. Kiểm tra cấu hình và khởi động

~~~bash
sudo nginx -t
sudo nginx -s reload
~~~

Xác nhận mock origin đang chạy trước khi gọi Nginx.

### 18.4. Thử Cache-Control public

~~~bash
curl -i http://127.0.0.1:8080/public
curl -i http://127.0.0.1:8080/public
~~~

Quan sát:

- Request đầu thường là MISS.
- Request tiếp theo có thể là HIT khi response còn fresh.
- Response header X-Cache-Status phản ánh trạng thái.
- Nếu origin trả max-age khác, Nginx dùng freshness theo header upstream thay vì chỉ dựa vào fallback TTL.

### 18.5. Thử private và no-store

~~~bash
curl -i http://127.0.0.1:8080/private
curl -i http://127.0.0.1:8080/private

curl -i http://127.0.0.1:8080/nostore
curl -i http://127.0.0.1:8080/nostore
~~~

Kiểm tra response không trở thành cache HIT theo chính sách shared cache. So sánh Cache-Control của origin với trạng thái cache.

### 18.6. Thử no-cache và ETag

~~~bash
curl -i http://127.0.0.1:8080/nocache
curl -i http://127.0.0.1:8080/nocache
~~~

Bật tạm proxy_cache_revalidate on trong location và gọi lại. Origin cần hỗ trợ ETag/conditional request để trả 304 khi representation chưa đổi.

Quan sát ETag, If-None-Match, status upstream và trạng thái cache.

### 18.7. Thử Set-Cookie

~~~bash
curl -i http://127.0.0.1:8080/cookie
curl -i http://127.0.0.1:8080/cookie
~~~

Origin trả Set-Cookie. Theo mặc định, Nginx không cache response này. Kiểm tra rằng request tiếp theo vẫn cần tới origin thay vì nhận HIT.

Không thêm proxy_ignore_headers Set-Cookie vào lab này trừ khi đang thực hiện phép thử riêng có kiểm soát và hiểu nguy cơ chia sẻ session.

### 18.8. Thử Vary

Gọi hai request với ngôn ngữ khác nhau:

~~~bash
curl -i -H 'Accept-Language: vi' http://127.0.0.1:8080/vary
curl -i -H 'Accept-Language: en' http://127.0.0.1:8080/vary
curl -i -H 'Accept-Language: vi' http://127.0.0.1:8080/vary
~~~

Origin cần trả representation khác nhau và:

~~~http
Vary: Accept-Language
~~~

Request tiếng Việt không được nhận nhầm representation tiếng Anh. Request tiếng Việt lặp lại có thể trở thành HIT cho biến thể tương ứng.

### 18.9. Thử Vary: *

~~~bash
curl -i http://127.0.0.1:8080/vary-star
curl -i http://127.0.0.1:8080/vary-star
~~~

Nginx không cache response có Vary: * theo mặc định. Xác nhận log không chuyển sang HIT cho response này.

### 18.10. Thử bypass và no_cache cho cookie

Thêm map ở cấp http:

~~~nginx
map $http_cookie $skip_cookie_cache {
    default 1;
    ""      0;
}
~~~

Trong location:

~~~nginx
proxy_cache_bypass $skip_cookie_cache;
proxy_no_cache $skip_cookie_cache;
~~~

Gọi cùng URI với và không có Cookie. Request có cookie phải bypass cache và response không được lưu. Kiểm tra cả hai directive: một directive điều khiển đọc cache, directive còn lại điều khiển ghi cache.

## 19. Troubleshooting: lỗi cache thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Luôn MISS | Cache-Control no-store/private, Set-Cookie, Vary: *, key thay đổi hoặc request bypass | Kiểm tra response headers, key, cookie và log cache status. |
| Response riêng tư bị cache | Bỏ qua Cache-Control/Set-Cookie, key thiếu session dimension hoặc bypass/no_cache sai | Kiểm tra proxy_ignore_headers, proxy_cache_bypass, proxy_no_cache và cache key. |
| User A nhận nội dung của user B | Cache dùng chung response cá nhân hóa | Tắt shared cache cho route, thêm private/no-store và purge entry cũ. |
| Trình duyệt giữ asset quá lâu | max-age/Expires quá dài cho URL không versioned | Dùng filename content hash hoặc giảm TTL. |
| CDN/Nginx giữ response lâu hơn browser | s-maxage dài hơn max-age | Kiểm tra cả s-maxage và max-age. |
| Expires không có tác dụng như mong đợi | Cache-Control max-age/s-maxage có ưu tiên cao hơn | Đọc toàn bộ response headers và Age. |
| Response no-cache vẫn được lưu | No-cache cho phép lưu nhưng yêu cầu revalidate | Kiểm tra ETag/Last-Modified và conditional request. |
| Response no-store vẫn có HIT | proxy_ignore_headers Cache-Control hoặc cấu hình cache khác bỏ qua header | Kiểm tra Nginx config, CDN và các lớp cache. |
| Response Set-Cookie vẫn HIT | proxy_ignore_headers Set-Cookie hoặc cache khác có policy riêng | Kiểm tra Nginx và CDN; xác nhận session không bị chia sẻ. |
| Cookie không tới browser | proxy_hide_header Set-Cookie hoặc ứng dụng không phát cookie | Kiểm tra response headers và proxy_hide_header. |
| Tiếng Việt nhận bản tiếng Anh | Origin thiếu Vary: Accept-Language hoặc cache không xét biến thể | Kiểm tra Vary và response của từng request. |
| Client nhận sai gzip representation | Thiếu Vary: Accept-Encoding hoặc gzip_vary chưa bật | Kiểm tra Content-Encoding và Vary. |
| CORS bị lỗi ngẫu nhiên | Response ACAO thay đổi theo Origin nhưng thiếu Vary: Origin | Kiểm tra request Origin và response Vary. |
| Nhiều cache variant không có HIT | Vary: Cookie/User-Agent hoặc header có quá nhiều giá trị | Giảm chiều biến thể hoặc bypass route cá nhân hóa. |
| Cache key trùng query khác nhau | Dùng $uri thay vì request_uri khi query ảnh hưởng response | Kiểm tra proxy_cache_key. |
| Cache cũ vẫn xuất hiện sau deploy | Entry cũ chưa hết hạn/purge | Purge hoặc chờ TTL; kiểm tra mọi cache layer. |
| Nginx trả stale khi origin lỗi | proxy_cache_use_stale hoặc background update | Kiểm tra stale policy và yêu cầu freshness của origin. |
| X-Cache-Status không xuất hiện | add_header inheritance hoặc response/status behavior | Kiểm tra location hiệu lực và cấu hình header. |
| TTL không giống proxy_cache_valid | Upstream gửi X-Accel-Expires/Expires/Cache-Control | Kiểm tra header upstream và ưu tiên freshness. |

### Quy trình chẩn đoán

1. Xác định response đến từ browser, CDN, Nginx proxy cache hay origin.
2. Ghi request URI, method, Host, Cookie/Authorization presence và request headers liên quan.
3. Kiểm tra response Cache-Control, Expires, Date, Age, Set-Cookie và Vary.
4. Kiểm tra Nginx $upstream_cache_status.
5. Kiểm tra cache key có phân biệt scheme, host, URI và query cần thiết.
6. Kiểm tra proxy_cache_bypass và proxy_no_cache.
7. Kiểm tra proxy_ignore_headers và proxy_hide_header.
8. Kiểm tra ETag/Last-Modified nếu response stale cần revalidation.
9. So sánh response của hai user/session độc lập để phát hiện cache leakage.
10. Nếu thay chính sách public/private/no-store, purge entry cũ theo quy trình.
11. Kiểm tra tất cả cache layer, không chỉ Nginx.
12. Không ghi raw Cookie hoặc Authorization vào log để tìm nguyên nhân.

## 20. Bài tập thực hành và câu hỏi tự kiểm tra

### Bài 1. Chọn Cache-Control cho asset

Một file JavaScript có tên chứa content hash và không bao giờ bị ghi đè tại cùng URL. Hãy chọn Cache-Control phù hợp để trình duyệt và CDN có thể cache dài hạn. Giải thích vai trò của public, max-age và immutable.

### Bài 2. Phân biệt no-cache và no-store

Một trang tài khoản có thể chứa dữ liệu nhạy cảm. So sánh Cache-Control: no-cache với Cache-Control: no-store. Chọn chính sách và giải thích vì sao chỉ dùng expires -1 chưa đủ để cấm lưu.

### Bài 3. Hai TTL khác nhau

Một API công khai cần browser cache 30 giây nhưng CDN/Nginx cache 5 phút. Viết Cache-Control với max-age và s-maxage. Giải thích directive nào được shared cache ưu tiên.

### Bài 4. Set-Cookie và Nginx

Một origin trả HTML cùng Set-Cookie session. Nginx proxy_cache không có HIT. Giải thích hành vi mặc định. Vì sao proxy_ignore_headers Set-Cookie có thể gây rò rỉ phiên? Phân biệt nó với proxy_hide_header.

### Bài 5. Vary theo ngôn ngữ

Một endpoint trả HTML tiếng Việt hoặc tiếng Anh dựa vào Accept-Language. Viết response header Vary phù hợp và mô tả cách kiểm thử hai biến thể bằng curl.

### Bài 6. Vary cho CORS

Một API trả Access-Control-Allow-Origin bằng giá trị Origin của request. Vì sao cần Vary: Origin? Điều gì có thể xảy ra nếu CDN dùng chung response mà không xét Origin?

### Bài 7. Cache key thiếu query

Một Nginx dùng proxy_cache_key $scheme$host$uri; cho endpoint tìm kiếm. Request có query khác nhau nhưng nhận cùng kết quả cache. Giải thích nguyên nhân và viết cache key phù hợp.

### Bài 8. Bypass và không lưu

Một route có thể nhận cookie session hoặc Authorization. Viết map để request có một trong hai giá trị sẽ bypass cache và response không được lưu. Giải thích vì sao cần cả proxy_cache_bypass và proxy_no_cache.

### Bài 9. no-cache và ETag

Một response có Cache-Control: no-cache và ETag. Mô tả lần request sau, conditional request và response 304. Vì sao response có thể vẫn nằm trong cache?

### Bài 10. Đổi từ public sang private

Một endpoint trước đây được cache public nhưng giờ trả dữ liệu cá nhân. Hãy lập kế hoạch cập nhật header, cấu hình bypass/no_cache, purge cache cũ và xác minh không còn response của user trước.

### Câu hỏi tự kiểm tra

1. Private cache khác shared cache ở điểm nào?
2. Cache-Control max-age quy định điều gì?
3. s-maxage áp dụng cho loại cache nào?
4. public và private khác nhau như thế nào?
5. Vì sao no-cache không đồng nghĩa no-store?
6. Khi nào nên dùng no-store?
7. must-revalidate có ý nghĩa gì sau khi response stale?
8. immutable phù hợp với loại URL nào?
9. Expires biểu diễn thời điểm hay thời lượng?
10. Khi có cả max-age và Expires, cache ưu tiên gì?
11. s-maxage có ưu tiên hơn Expires ở shared cache không?
12. expires -1 tạo Cache-Control nào?
13. expires max phù hợp với loại asset nào?
14. proxy_cache_valid có vai trò gì?
15. Nginx mặc định xử lý response có Set-Cookie ra sao?
16. Vì sao Set-Cookie không phải một chỉ thị no-store phổ quát?
17. proxy_ignore_headers Set-Cookie có rủi ro gì?
18. proxy_hide_header khác proxy_ignore_headers thế nào?
19. Vary dùng để giải quyết vấn đề gì?
20. Vì sao Vary: * không thể tạo cache hit thông thường?
21. Khi response thay đổi theo Accept-Encoding, cần header nào?
22. Khi CORS response thay đổi theo Origin, cần Vary nào?
23. Vì sao Vary: Cookie thường tạo quá nhiều biến thể?
24. proxy_cache_key khác Vary ở điểm nào?
25. proxy_cache_bypass kiểm soát đọc hay ghi cache?
26. proxy_no_cache kiểm soát đọc hay ghi cache?
27. Vì sao route có Authorization thường cần cả hai directive?
28. ETag và Last-Modified hỗ trợ revalidation thế nào?
29. $upstream_cache_status có thể giúp chẩn đoán ra sao?
30. Khi đổi từ public sang no-store, vì sao phải xử lý cache entry cũ?

## 21. Kiến thức cần ghi nhớ

- **Cache-Control** là chỉ thị chính điều khiển khả năng lưu và freshness của response.
- **max-age** áp dụng cho private và shared cache; **s-maxage** ghi đè max-age/Expires ở shared cache.
- **public** cho phép shared caching khi các điều kiện khác đáp ứng; **private** ngăn shared cache lưu response.
- **no-cache** cho phép lưu nhưng bắt buộc validation trước khi reuse; **no-store** cấm lưu.
- **Expires** là HTTP-date tuyệt đối. Khi có max-age, max-age được ưu tiên; s-maxage có ưu tiên cao hơn ở shared cache.
- Directive Nginx **expires** tạo/sửa Expires và Cache-Control cho response; nó không thay thế proxy_cache_valid để đặt fallback TTL cho Nginx proxy cache.
- Nginx proxy cache mặc định không lưu response có **Set-Cookie**. Không bỏ qua xử lý Set-Cookie cho response chứa session hoặc dữ liệu cá nhân.
- **proxy_hide_header** ẩn header khỏi client; **proxy_ignore_headers** bỏ qua tác động của header đối với xử lý cache. Hai directive không thể thay thế nhau.
- **Vary** chỉ ra request header nào tạo các representation khác nhau. Vary: * không được Nginx proxy cache lưu; Vary: Cookie có thể tạo nhiều biến thể.
- **proxy_cache_key** định danh cache entry; phải bao gồm các phần URI/query/host/scheme ảnh hưởng response. Nginx tự xử lý Vary khi cache.
- **proxy_cache_bypass** bỏ qua cache khi đọc; **proxy_no_cache** ngăn ghi response vào cache. Route cá nhân hóa thường cần cả hai.
- ETag và Last-Modified cho phép cache xác thực lại response stale và nhận 304 khi nội dung chưa đổi.
- Khi đổi chính sách cache, phải xử lý entry cũ ở Nginx/CDN và kiểm thử bằng nhiều user/session.
- Không log raw Cookie/Authorization; kiểm tra cache status, response headers và origin logs để chẩn đoán.

### Tài liệu chính thức để đối chiếu

- Nginx — Proxy module (proxy_cache, proxy_cache_valid, proxy_ignore_headers, proxy_cache_key): https://nginx.org/en/docs/http/ngx_http_proxy_module.html
- Nginx — Headers module (expires): https://nginx.org/en/docs/http/ngx_http_headers_module.html
- Nginx — gzip module (gzip_vary): https://nginx.org/en/docs/http/ngx_http_gzip_module.html
- RFC 9111 — HTTP Caching: https://www.rfc-editor.org/rfc/rfc9111
- RFC 9110 — HTTP Semantics: https://www.rfc-editor.org/rfc/rfc9110
- RFC 8246 — HTTP Immutable Responses: https://www.rfc-editor.org/rfc/rfc8246
- OWASP — Web Cache Security Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/Web_Cache_Security_Cheat_Sheet.html

Các TTL, hostname, IP, cookie và cache path trong ví dụ chỉ là giá trị minh họa. Trước production, phân loại rõ response công khai, response cá nhân hóa và response nhạy cảm; kiểm thử cả browser, Nginx và CDN để bảo đảm cùng một cache entry không được chia sẻ sai đối tượng.
