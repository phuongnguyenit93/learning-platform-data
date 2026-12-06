# Nội dung cache sai, thiếu cập nhật hoặc bị lẫn giữa người dùng

## 1. Mục tiêu và phạm vi

Nginx proxy cache giúp giảm số request phải chuyển tới backend, rút ngắn thời gian phản hồi và hấp thụ các đợt tải tăng đột biến. Tuy nhiên, cấu hình cache sai có thể khiến người dùng nhìn thấy nội dung cũ, không nhận được bản cập nhật, nhận nhầm nội dung của hostname khác hoặc nghiêm trọng hơn là thấy dữ liệu riêng tư của người dùng khác.

Trong module **NETWORK_PROXY_NGINX**, bài này tập trung vào cách chẩn đoán và xử lý sự cố cache sai, cache không cập nhật hoặc cache bị lẫn giữa người dùng. Trọng tâm gồm cache key, URI/query string, Host, cookie, Authorization, `Cache-Control`, `Set-Cookie`, `Vary`, TTL, stale response, revalidation, bypass và invalidation.

Sau bài học, người học có thể:

- Phân biệt cache miss, hit, bypass, expired, stale và revalidated.
- Tìm nguyên nhân cache trả sai representation hoặc dùng chung dữ liệu giữa các hostname/tenant.
- Chọn cache key phản ánh đúng các yếu tố làm thay đổi nội dung.
- Bảo vệ response riêng tư bằng cache bypass và cache write prevention.
- Hiểu cách Nginx xử lý cache header từ backend.
- Thiết kế TTL, stale serving, revalidation và cache lock phù hợp.
- Kiểm tra cache bằng log, curl và các request có thể tái hiện.
- Lập quy trình sửa, làm mới và xác minh cache mà không tạo thêm tải đột biến lên backend.

## 2. Luồng hoạt động của proxy cache

Khi một request tới location có bật `proxy_cache`, Nginx tạo cache key rồi tìm object tương ứng trong cache zone:

1. Nếu object hợp lệ và khớp key, Nginx có thể trả response từ cache (`HIT`).
2. Nếu không có object hoặc object hết hạn, Nginx gọi upstream để lấy response (`MISS` hoặc `EXPIRED`).
3. Nếu response đủ điều kiện cache, Nginx lưu object theo key và thời hạn hiệu lực.
4. Những request sau dùng lại object cho tới khi hết hạn, bị bypass, bị purge hoặc bị thay thế.

~~~mermaid
flowchart TD
    A["Client request"] --> B["Chọn server và location"]
    B --> C{"proxy_cache được bật?"}
    C -->|Không| D["Gọi upstream trực tiếp"]
    C -->|Có| E["Tạo cache key"]
    E --> F{"Có object còn hợp lệ?"}
    F -->|Có| G["Trả cache HIT"]
    F -->|Không| H["Gọi upstream hoặc bắt đầu refresh"]
    H --> I{"Upstream lỗi hoặc object đang updating?"}
    I -->|Có| J{"Stale policy cho phép?"}
    J -->|Có| K["Trả stale"]
    J -->|Không| L["Trả lỗi/response upstream"]
    I -->|Không| M["Kiểm tra header và điều kiện cache"]
    M --> N{"Được phép lưu?"}
    N -->|Có| O["Lưu object và trả response"]
    N -->|Không| P["Trả response, không lưu"]
~~~

Cache là một lớp lưu trữ có thể tái tạo; backend vẫn là nguồn dữ liệu chuẩn trừ khi kiến trúc quy định khác. Một cache `HIT` chỉ chứng minh Nginx tìm thấy object theo key hiện tại, không chứng minh object đó thuộc đúng người dùng hoặc còn phù hợp với nghiệp vụ.

## 3. Các trạng thái cache cần nhận biết

Biến `$upstream_cache_status` cho biết trạng thái cache của request:

| Trạng thái | Ý nghĩa thường gặp | Hướng điều tra |
| --- | --- | --- |
| `MISS` | Không tìm thấy object phù hợp, Nginx lấy từ upstream | Kiểm tra key, zone, cache eligibility và lần request trước |
| `HIT` | Response được phục vụ từ cache | Kiểm tra key và thời hạn; nội dung sai ở HIT thường liên quan key hoặc invalidation |
| `BYPASS` | Request lấy response từ upstream thay vì đọc cache | Kiểm tra `proxy_cache_bypass`; response vẫn có thể được ghi vào cache nếu không có `proxy_no_cache` tương ứng |
| `EXPIRED` | Object đã hết hạn, Nginx cần lấy response mới | Kiểm tra TTL, header upstream và khả năng refresh |
| `STALE` | Nginx phục vụ object cũ theo stale policy | Kiểm tra lỗi upstream và `proxy_cache_use_stale` |
| `UPDATING` | Object cũ được trả trong khi một request khác cập nhật cache | Kiểm tra `proxy_cache_background_update` và lock |
| `REVALIDATED` | Object cũ được xác nhận còn hợp lệ qua conditional request | Kiểm tra ETag/Last-Modified và response 304 |

Trạng thái có thể khác tùy luồng request, cache zone và directive đang dùng. Hãy đối chiếu log với thời điểm request và response thực tế; không suy luận chỉ từ một header debug.

## 4. Cache key quyết định nội dung nào được dùng chung

### 4.1. Cache key mặc định

Cache key mặc định của `proxy_cache` tương đương:

~~~nginx
proxy_cache_key $scheme$proxy_host$request_uri;
~~~

Key gồm scheme, hostname/địa chỉ upstream mà Nginx proxy tới và request URI gốc (bao gồm query string). Vì vậy:

- HTTP và HTTPS có key khác nhau do `$scheme`.
- Hai upstream khác nhau có key khác nhau do `$proxy_host`.
- Query string thường tạo key khác nhau khi dùng `$request_uri`.
- Hostname public của client không nhất thiết được phân biệt nếu nhiều virtual host cùng proxy tới một upstream.

### 4.2. Lỗi thiếu hostname trong key

Giả sử hai domain dùng chung một upstream:

~~~nginx
server {
    listen 80;
    server_name shop-a.example.test;
    location / {
        proxy_cache shared_cache;
        proxy_pass http://app_backend;
    }
}

server {
    listen 80;
    server_name shop-b.example.test;
    location / {
        proxy_cache shared_cache;
        proxy_pass http://app_backend;
    }
}
~~~

Nếu ứng dụng trả nội dung theo Host nhưng key chỉ dựa trên `$scheme$proxy_host$request_uri`, hai domain có thể dùng chung một cache object cho cùng path. Người dùng vào shop B có thể nhận response đã được tạo cho shop A.

Với nội dung public phụ thuộc hostname, có thể dùng key bao gồm `$host`:

~~~nginx
proxy_cache_key "$scheme|$host|$request_uri";
~~~

Chỉ thêm dimension thực sự làm thay đổi representation. Nếu nội dung là riêng tư theo user/session, thêm cookie hoặc user ID vào key không phải giải pháp mặc định an toàn; nên bypass cache cho response riêng tư.

### 4.3. Lỗi bỏ query string khỏi key

Nếu cấu hình dùng:

~~~nginx
proxy_cache_key "$scheme|$host|$uri";
~~~

thì `$uri` không bao gồm query string. Hai request:

- `/catalog?category=books`
- `/catalog?category=music`

có thể dùng chung key dù backend trả hai danh sách khác nhau. Nếu query string ảnh hưởng nội dung, hãy dùng `$request_uri` hoặc một key được chuẩn hóa có bao gồm đúng tham số cần thiết.

### 4.4. Không đưa mọi query parameter vào key một cách mù quáng

Một số tham số chỉ dùng cho tracking (`utm_source`, `utm_campaign`) và không làm thay đổi response. Nếu đưa tất cả query string vào key, cache có thể phân mảnh thành rất nhiều object gần giống nhau.

Ngược lại, loại bỏ tham số có ảnh hưởng tới nội dung có thể tạo cache collision. Hãy phân loại tham số:

- Tham số làm thay đổi dữ liệu/representation: phải được giữ trong key hoặc được xử lý qua cơ chế `Vary` phù hợp.
- Tham số tracking không ảnh hưởng response: có thể chuẩn hóa hoặc loại khỏi key nếu đã xác minh backend không dùng chúng.
- Tham số định danh phiên, token hoặc dữ liệu nhạy cảm: không nên biến chúng thành cache key dùng chung; ưu tiên bypass.

Nếu cần chuẩn hóa query string, thực hiện bằng map/biến có kiểm soát, giữ thứ tự và encoding nhất quán, sau đó kiểm thử các tổ hợp có ý nghĩa. Không tự cắt chuỗi query bằng regex đơn giản nếu có tham số lặp hoặc encoding phức tạp.

### 4.5. Nội dung phụ thuộc header

Nếu backend trả nội dung khác theo `Accept-Language`, `Accept-Encoding` hoặc header khác, cache phải phân biệt các representation. Cách chuẩn là backend gửi `Vary` đúng với header làm thay đổi response. Nginx sử dụng thông tin `Vary` để quản lý biến thể cache.

Không thêm tùy tiện mọi request header vào `proxy_cache_key`: điều đó có thể làm cache phân mảnh và tạo nhiều object. Với header tùy chỉnh, xác định rõ backend có thật sự dùng nó hay không và chọn `Vary` hoặc key dimension cụ thể.

## 5. Response header kiểm soát cache

### 5.1. Các header quan trọng

Nginx xem xét các header từ upstream để quyết định response có được cache và trong bao lâu:

| Header | Tác dụng |
| --- | --- |
| `Cache-Control` | Chỉ thị cache như `public`, `private`, `no-cache`, `no-store` và `max-age` |
| `Expires` | Thời điểm response hết hạn |
| `X-Accel-Expires` | Header điều khiển thời gian cache dành cho Nginx |
| `Set-Cookie` | Response có cookie thường không được Nginx cache theo mặc định |
| `Vary` | Chỉ ra request header nào tạo các representation khác nhau |
| `ETag` | Validator để client/proxy thực hiện conditional request |
| `Last-Modified` | Validator theo thời điểm sửa đổi |

Các directive như `proxy_cache_valid` cung cấp thời gian cache theo status code khi response không có chỉ thị thời hạn phù hợp từ upstream. `X-Accel-Expires` có ưu tiên cao; nếu không có header này, Nginx xem xét `Expires` hoặc `Cache-Control`. `Set-Cookie` và `Vary` cũng ảnh hưởng khả năng lưu và cách tạo variant.

### 5.2. Ý nghĩa của Cache-Control

- `public` cho phép cache dùng chung nếu các điều kiện khác cho phép, nhưng tự nó không đặt TTL; cần có chỉ thị thời hạn hoặc `proxy_cache_valid`.
- `private` chỉ định response dành cho cache riêng tư; Nginx proxy cache mặc định không lưu response được đánh dấu private.
- `no-store` yêu cầu không lưu response; Nginx proxy cache mặc định không lưu response này.
- `no-cache` theo HTTP semantics yêu cầu cache xác thực lại trước khi tái sử dụng response. Tuy nhiên, Nginx proxy cache mặc định không lưu response upstream được đánh dấu no-cache; không giả định response sẽ được lưu rồi tự revalidate.
- `max-age=N` đặt tuổi tối đa của response theo giây.

Không nhầm ý nghĩa HTTP của `no-cache` với `no-store`: một directive yêu cầu xác thực lại trước khi tái sử dụng, directive còn lại yêu cầu không lưu. Nginx proxy cache mặc định không cache response `no-cache`, `private` hoặc `no-store`. Với dữ liệu cá nhân hoặc bí mật, backend nên trả policy rõ ràng và Nginx nên có lớp bảo vệ bổ sung.

Để đặt TTL cho Nginx, ưu tiên `X-Accel-Expires`, `Expires`/`Cache-Control: max-age` hoặc `proxy_cache_valid`. Không dựa vào `s-maxage` để điều khiển proxy cache nếu chưa kiểm tra hành vi của phiên bản Nginx đang chạy.

### 5.3. Set-Cookie và dữ liệu riêng tư

Response có `Set-Cookie` không được Nginx proxy cache lưu theo mặc định. Đây là một lớp bảo vệ quan trọng nhưng không thay thế thiết kế cache đúng:

- Backend có thể trả nội dung cá nhân nhưng không gửi Set-Cookie trong response hiện tại.
- Backend có thể tạo nội dung theo cookie mà không gửi `Set-Cookie`; nếu response cũng không được đánh dấu `private`/`no-store`, cấu hình cache dùng chung có thể lưu nội dung đó.
- Không dùng `proxy_ignore_headers Set-Cookie` để ép cache response nếu chưa chứng minh an toàn.

Với trang tài khoản, giỏ hàng, hồ sơ, trang quản trị hoặc API chứa dữ liệu user, nên tắt shared cache ở location hoặc bypass theo authentication/session policy.

### 5.4. Vary và cache variant

Ví dụ backend trả hai representation theo ngôn ngữ:

~~~http
Vary: Accept-Language
Cache-Control: public, max-age=300
~~~

Nginx Open Source hỗ trợ xử lý `Vary` từ phiên bản 1.7.7. Nginx có thể lưu các variant khác nhau theo giá trị `Accept-Language`. Nếu backend thay đổi nội dung theo header nhưng không gửi `Vary`, shared cache có thể phục vụ representation sai cho request tiếp theo.

`Vary: *` không thể được dùng như một bộ variant thông thường để chia sẻ cache; response này không được cache theo cơ chế Vary chuẩn. Đừng xóa hoặc bỏ qua Vary nếu backend cần nó để bảo đảm đúng nội dung.

### 5.5. Không vô hiệu hóa header điều khiển cache một cách tùy tiện

`proxy_ignore_headers` có thể làm Nginx bỏ qua một số header như `Cache-Control`, `Expires`, `Set-Cookie`, `Vary` hoặc `X-Accel-Expires`. Nếu bỏ qua header bảo vệ, response mà backend đánh dấu private/no-store có thể bị lưu trong shared cache.

Khi thấy cache hoạt động trái với header backend, tìm directive `proxy_ignore_headers` trong cấu hình hiệu lực. Không dùng nó để “sửa” cache miss/hit trước khi hiểu vì sao backend gửi header đó.

## 6. Bảo vệ nội dung riêng tư và tránh lẫn dữ liệu

### 6.1. Hai directive có nhiệm vụ khác nhau

| Directive | Tác dụng |
| --- | --- |
| `proxy_cache_bypass` | Bỏ qua việc đọc cache cho request hiện tại; Nginx lấy response từ upstream |
| `proxy_no_cache` | Ngăn response hiện tại được ghi vào cache |

Nếu chỉ dùng `proxy_cache_bypass`, request vẫn có thể lấy response mới từ backend rồi ghi response đó vào cache cho request sau. Nếu response có dữ liệu riêng tư, cần ngăn cả việc đọc lẫn ghi cache bằng cách kết hợp hai directive.

### 6.2. Map request có Authorization hoặc Cookie

Đặt `map` trong context `http`:

~~~nginx
map $http_authorization $skip_auth_cache {
    default 1;
    ""      0;
}

map $http_cookie $skip_cookie_cache {
    default 1;
    ""      0;
}
~~~

Map trên bypass cache khi request có Authorization hoặc bất kỳ cookie nào. Đây là chính sách bảo thủ; có thể làm giảm cache hit cho request chứa cookie không liên quan, nhưng dễ kiểm soát hơn việc cố đoán cookie nào có thể bỏ qua.

Trong location cần cache:

~~~nginx
proxy_cache public_cache;
proxy_cache_bypass $skip_auth_cache $skip_cookie_cache;
proxy_no_cache     $skip_auth_cache $skip_cookie_cache;
~~~

Nhiều tham số trong directive được kết hợp theo logic OR: chỉ cần một giá trị khác rỗng và khác `0` là điều kiện bypass/no-cache được kích hoạt.

### 6.3. Tách public và private location

Ví dụ:

~~~nginx
location /public/ {
    proxy_cache public_cache;
    proxy_cache_bypass $skip_auth_cache $skip_cookie_cache;
    proxy_no_cache $skip_auth_cache $skip_cookie_cache;
    proxy_pass http://app_backend;
}

location /account/ {
    proxy_cache off;
    proxy_pass http://app_backend;
}
~~~

Route public có thể cache khi request không mang thông tin xác thực/cookie. Route account tắt cache hoàn toàn. Backend vẫn nên trả `Cache-Control: private, no-store` cho dữ liệu nhạy cảm để client/browser và các proxy khác không lưu response.

### 6.4. Không cache theo user ID như cách thay thế cho quyền riêng tư

Thêm session ID hoặc token vào cache key có thể tạo object riêng cho từng user, nhưng làm tăng nguy cơ lộ token qua cache metadata/log, tăng số object và khiến invalidation khó hơn. Với response riêng tư, bypass/no-cache là lựa chọn an toàn hơn trong phần lớn ứng dụng.

Chỉ cân nhắc cache phân vùng theo tenant khi kiến trúc có mô hình dữ liệu public-per-tenant rõ ràng, tenant ID được xác thực ở trusted layer, key được tạo từ giá trị đã xác minh và test chứng minh không thể giả mạo tenant bằng request header tùy ý.

## 7. Cấu hình proxy cache mẫu có kiểm soát

Ví dụ sau minh họa cache cho nội dung public và bypass khi request có Authorization, Cookie hoặc yêu cầu client không dùng cache. Các directive `map` và `proxy_cache_path` nằm trong context `http`:

~~~nginx
http {
    proxy_cache_path /var/cache/nginx/public
        levels=1:2
        keys_zone=public_cache:100m
        max_size=2g
        inactive=60m
        use_temp_path=off;

    map $http_authorization $skip_auth_cache {
        default 1;
        ""      0;
    }

    map $http_cookie $skip_cookie_cache {
        default 1;
        ""      0;
    }

    map $http_cache_control $skip_client_cache {
        ~*no-cache 1;
        ~*no-store 1;
        default 0;
    }

    upstream app_backend {
        server 127.0.0.1:3000;
        keepalive 32;
    }

    server {
        listen 8080;
        server_name cache.example.test;

        location /public/ {
            proxy_cache public_cache;
            proxy_cache_key "$scheme|$host|$request_uri";
            proxy_cache_methods GET HEAD;
            proxy_cache_valid 200 301 10m;
            proxy_cache_valid 404 1m;
            proxy_cache_min_uses 2;
            proxy_cache_lock on;

            proxy_cache_bypass
                $skip_auth_cache
                $skip_cookie_cache
                $skip_client_cache;
            proxy_no_cache
                $skip_auth_cache
                $skip_cookie_cache
                $skip_client_cache;

            add_header X-Cache-Status $upstream_cache_status always;
            proxy_set_header Host $host;
            proxy_pass http://app_backend;
        }

        location /account/ {
            proxy_cache off;
            proxy_set_header Host $host;
            proxy_pass http://app_backend;
        }
    }
}
~~~

Đây là ví dụ lab; thay upstream, port, path và TTL theo hệ thống. Header `Cache-Control` từ client chỉ được dùng để bypass trong ví dụ vì đã có `map` tương ứng; nếu không khai báo map và directive thì gửi header này không tự động làm Nginx bỏ qua cache.

### 7.1. Ý nghĩa cache path và zone

| Tham số | Ý nghĩa |
| --- | --- |
| `/var/cache/nginx/public` | Thư mục chứa cache object trên filesystem |
| `levels=1:2` | Chia thư mục con để tránh quá nhiều file trong một thư mục |
| `keys_zone=public_cache:100m` | Vùng shared memory giữ key và metadata cache |
| `max_size=2g` | Giới hạn dung lượng cache mục tiêu trên disk |
| `inactive=60m` | Object không được truy cập trong khoảng thời gian này có thể bị xóa, dù chưa hết TTL |
| `use_temp_path=off` | Ghi file cache tạm cùng filesystem/path để giảm thao tác copy giữa filesystem |

`keys_zone` không phải dung lượng object cache trên disk. `max_size` được cache manager quản lý định kỳ, nên dung lượng thực tế có thể tạm thời vượt giới hạn trước khi dọn.

### 7.2. Ý nghĩa các directive

- `proxy_cache` bật cache zone cho location.
- `proxy_cache_key` định nghĩa identity của object.
- `proxy_cache_methods GET HEAD` chỉ định method được cache; mặc định Nginx cache GET và HEAD.
- `proxy_cache_valid` đặt thời gian cache dự phòng theo status code.
- `proxy_cache_min_uses` yêu cầu key được request đủ số lần trước khi lưu.
- `proxy_cache_lock on` giới hạn nhiều request MISS cùng key đồng thời đi lấy cùng một object.
- `proxy_cache_bypass` quyết định request có được đọc cache không.
- `proxy_no_cache` quyết định response có được ghi vào cache không.
- `add_header X-Cache-Status` chỉ thêm header quan sát trạng thái trong lab.

Với `proxy_cache_min_uses 2`, response của request đầu tiên chưa được lưu; request đạt ngưỡng mới được đưa vào cache. Do đó, khi kiểm tra bằng request lặp lại, có thể cần gửi lần thứ ba mới thấy `HIT`. Nếu bỏ directive này, giá trị mặc định là 1.

Không bật cache POST chỉ để tăng hit rate. POST thường có body và semantics làm thay đổi trạng thái; nếu muốn cache method khác, phải thiết kế key/eligibility và chứng minh an toàn riêng.

## 8. TTL, stale response và revalidation

### 8.1. TTL không giống inactive

TTL xác định response còn fresh trong bao lâu. Khi hết TTL, object trở thành expired và Nginx cần lấy response mới hoặc revalidate trước khi dùng lại.

`inactive` trong `proxy_cache_path` là thời gian object không được truy cập trước khi cache manager có thể xóa nó. Object có TTL dài nhưng không được truy cập trong khoảng inactive vẫn có thể bị xóa. Ngược lại, object hết TTL nhưng liên tục được truy cập có thể vẫn nằm trên disk trong khi cần refresh.

### 8.2. Chọn TTL theo loại nội dung

| Loại nội dung | Chính sách gợi ý | Lý do |
| --- | --- | --- |
| File static có tên chứa content hash | TTL dài, có thể một năm | Nội dung đổi sẽ có URL mới |
| Trang public ít thay đổi | TTL vài phút đến vài giờ | Cân bằng freshness và tải backend |
| API public có dữ liệu cập nhật thường xuyên | TTL ngắn hoặc revalidation | Giảm độ cũ của dữ liệu |
| Trang tài khoản/giỏ hàng | Không dùng shared proxy cache | Nội dung gắn với phiên/user |
| Response 404 | TTL rất ngắn hoặc không cache | Resource có thể vừa được tạo |
| Redirect 301 | Chỉ cache khi route ổn định | Redirect sai có thể tồn tại lâu trong cache |

Đây là gợi ý thiết kế, không phải giá trị mặc định. TTL phải dựa trên yêu cầu freshness, tần suất cập nhật, khả năng chịu tải của backend và tác động nghiệp vụ khi dữ liệu cũ được phục vụ.

### 8.3. Header từ upstream có thể làm response không được cache

Nếu Nginx không cache dù có `proxy_cache_valid`, hãy kiểm tra:

- `Cache-Control: private`, `no-cache` hoặc `no-store`.
- `Set-Cookie`.
- `Vary`, đặc biệt `Vary: *`.
- `X-Accel-Expires: 0` hoặc giá trị hết hạn.
- Header `Expires` đã hết hạn.
- `proxy_buffering off` trong location; Nginx không cache response proxied khi buffering bị tắt.
- Request method hoặc điều kiện bypass/no-cache.

Không xóa các header này trước khi hiểu lý do backend phát ra chúng. Nếu backend đánh dấu response private/no-store, có thể đó là ranh giới bảo mật cần giữ.

### 8.4. Revalidation bằng ETag và Last-Modified

Khi bật:

~~~nginx
proxy_cache_revalidate on;
~~~

Nginx có thể dùng conditional request với `If-Modified-Since` và `If-None-Match` để hỏi upstream xem object đã cache còn hợp lệ không. Nếu upstream trả `304 Not Modified`, Nginx có thể tiếp tục dùng body đã lưu và cập nhật metadata thời hạn theo response mới.

Revalidation giảm lượng dữ liệu phải tải lại khi nội dung không đổi, nhưng vẫn cần request tới upstream. Backend phải phát ETag/Last-Modified chính xác; validator sai có thể khiến dữ liệu cũ được giữ lại.

## 9. Phục vụ stale khi upstream lỗi

### 9.1. Khi nào stale hữu ích?

Nếu backend tạm thời không sẵn sàng, có thể tiếp tục phục vụ object cũ để giảm gián đoạn cho nội dung public. Đây là lựa chọn về availability và freshness: người dùng có thể thấy dữ liệu cũ trong một khoảng thời gian được kiểm soát.

Ví dụ:

~~~nginx
location /public/ {
    proxy_cache public_cache;
    proxy_cache_valid 200 5m;
    proxy_cache_use_stale
        error
        timeout
        updating
        http_500
        http_502
        http_503
        http_504;
    proxy_cache_background_update on;
    proxy_cache_lock on;
    proxy_pass http://app_backend;
}
~~~

Với cấu hình này, Nginx có thể phục vụ stale object trong các tình huống đã khai báo. `updating` cho phép request khác nhận stale trong khi object đang được cập nhật. `proxy_cache_background_update on` cho phép bắt đầu subrequest nền để refresh object expired.

### 9.2. Không dùng stale cho mọi loại dữ liệu

Stale phù hợp hơn với trang giới thiệu, danh mục public hoặc nội dung ít nhạy cảm. Không nên phục vụ stale tùy tiện cho:

- Số dư, trạng thái thanh toán hoặc quyền truy cập.
- Giá/khả dụng có ràng buộc nghiệp vụ nghiêm ngặt.
- Dữ liệu cá nhân thay đổi theo user.
- Response chứa token hoặc thông tin xác thực.

Nếu response stale có thể khiến hệ thống đưa ra quyết định sai hoặc tiết lộ dữ liệu, hãy tắt stale cho route đó. Cần ghi rõ mức stale tối đa chấp nhận được trong yêu cầu dịch vụ.

Nginx cũng hỗ trợ các extension `stale-while-revalidate` và `stale-if-error` trong `Cache-Control` từ phiên bản 1.11.10. Các chỉ thị trong `proxy_cache_use_stale` có độ ưu tiên cao hơn extension từ response header; cần kiểm tra policy hiệu lực để biết thời gian stale thực tế.

### 9.3. Cache lock hạn chế thundering herd

Khi một object hết hạn và có hàng trăm request đồng thời cùng yêu cầu, tất cả có thể cùng gọi backend nếu không có cơ chế phối hợp. `proxy_cache_lock on` giúp chỉ một request lấy object mới trong khi các request khác chờ hoặc xử lý theo timeout policy.

Các tham số liên quan:

- `proxy_cache_lock_age` giới hạn thời gian request đang giữ lock trước khi một request khác có thể được phép lấy object.
- `proxy_cache_lock_timeout` giới hạn thời gian request chờ lock; sau timeout, request có thể đi tới upstream nhưng response đó không được cache theo cơ chế lock.

Chọn giá trị theo latency backend và mức độ chấp nhận request chờ. Lock giảm tải đồng thời cho cùng key, không giải quyết cache key sai hoặc backend quá tải nói chung.

## 10. Cache invalidation và làm mới nội dung

### 10.1. Vì sao invalidation khó?

Một nội dung có thể được truy cập qua nhiều key: hostname khác nhau, query parameter, scheme, variant theo `Vary`, hoặc các URL alias. Xóa một object không đồng nghĩa mọi representation của nội dung đó đã bị xóa.

Trước khi invalidation, xác định:

1. Cache zone nào chứa object.
2. Cache key thực tế của request.
3. Host/path/query/header nào tạo variant.
4. Có thêm CDN, browser cache hoặc cache ở load balancer không.
5. Thời điểm cần nội dung mới có hiệu lực và mức downtime chấp nhận được.

### 10.2. Các chiến lược invalidation

| Chiến lược | Cách dùng | Ưu/nhược điểm |
| --- | --- | --- |
| TTL ngắn | Đặt cache lifetime ngắn | Đơn giản, nhưng vẫn có khoảng thời gian nội dung cũ |
| Versioned URL | Đổi tên asset theo content hash/version | Rất phù hợp cho static asset; không cần purge URL cũ |
| Version trong cache key | Thêm namespace như `v3` vào key | Làm cache miss có kiểm soát sau release; object cũ được dọn dần |
| Conditional revalidation | Dùng ETag/Last-Modified | Giảm tải body nhưng vẫn phải hỏi upstream |
| Purge có hỗ trợ | Dùng tính năng purge của edition/module đang triển khai | Cần kiểm tra license/module và bảo vệ endpoint purge |

Ví dụ tăng cache namespace:

~~~nginx
proxy_cache_key "catalog-v3|$scheme|$host|$request_uri";
~~~

Sau khi deploy, key mới tạo namespace mới nên request không dùng object của namespace cũ. Cách này không xóa ngay file cũ trên disk; cache manager sẽ dọn theo policy và dung lượng.

### 10.3. Purge không phải lúc nào cũng có sẵn

Không giả định mọi bản Nginx Open Source đều có directive purge tích hợp. Khả năng purge phụ thuộc edition, subscription hoặc module bổ sung. Nếu dùng purge endpoint:

- Chỉ cho phép operator/service nội bộ gọi.
- Yêu cầu authentication và authorization.
- Giới hạn path/key được phép purge.
- Không expose endpoint purge công khai.
- Ghi audit log và xác minh object đã bị loại khỏi cache.

Không dùng một endpoint nhận key tùy ý từ Internet; kẻ tấn công có thể xóa cache liên tục để buộc backend chịu toàn bộ traffic.

### 10.4. Không xóa thư mục cache đang chạy một cách tùy tiện

Xóa trực tiếp toàn bộ cache directory có thể gây I/O lớn, làm tăng cache miss và đẩy tải đột biến về backend. Đường dẫn object trên disk cũng không dễ suy ra từ URL vì Nginx sử dụng cache key và cấu trúc file nội bộ.

Nếu phải làm sạch cache trên host, thực hiện trong maintenance plan: xác định zone/path, đánh giá tải backend, chuẩn bị rate limit/capacity, dùng cơ chế purge được hỗ trợ hoặc quy trình dừng/di chuyển cache directory có kiểm soát. Không chạy lệnh xóa đệ quy trên cache path đang hoạt động như thao tác xử lý đầu tiên.

## 11. Chẩn đoán bằng log và response header

### 11.1. Ghi cache status

Trong môi trường lab hoặc staging, có thể thêm header:

~~~nginx
add_header X-Cache-Status $upstream_cache_status always;
~~~

Và log:

~~~nginx
log_format cache_debug escape=json
    '{'
      '"time":"$time_iso8601",'
      '"host":"$host",'
      '"method":"$request_method",'
      '"uri":"$uri",'
      '"cache_status":"$upstream_cache_status",'
      '"status":$status,'
      '"upstream_addr":"$upstream_addr",'
      '"upstream_status":"$upstream_status",'
      '"request_time":$request_time,'
      '"cache_key_view":"$scheme|$host|$request_uri"'
    '}';

access_log /var/log/nginx/cache-debug.log cache_debug;
~~~

Đặt `log_format` trong context `http`. Trường `cache_key_view` chỉ là cách hiển thị các thành phần key trong ví dụ; nếu cấu hình dùng namespace hoặc key khác, hãy sửa trường này để khớp key thực tế. Không log token, cookie, Authorization hoặc query parameter nhạy cảm. Nếu query string có secret, bỏ biến request URI đầy đủ khỏi log hoặc chỉ ghi `$uri`.

Header `X-Cache-Status` hữu ích khi test nhưng không nên để lộ rộng rãi nếu không cần thiết. Có thể giới hạn cho staging hoặc chỉ cho mạng nội bộ; không cung cấp key hay thông tin nhạy cảm trong header.

### 11.2. Các lệnh curl cơ bản

Gửi hai request giống nhau:

~~~bash
curl -sS -D - -o /dev/null https://cache.example.test/public/catalog
curl -sS -D - -o /dev/null https://cache.example.test/public/catalog
~~~

Trong môi trường đã bật header debug và dùng `proxy_cache_min_uses` mặc định là 1, lần đầu thường là `MISS`, lần sau có thể là `HIT` nếu response được cache và còn fresh. Nếu cấu hình `proxy_cache_min_uses 2`, có thể cần thêm một request trước khi thấy `HIT`.

Kiểm tra nội dung và cache headers:

~~~bash
curl -i https://cache.example.test/public/catalog
curl -sS -D - -o /dev/null \
  -H 'Accept-Language: vi' \
  https://cache.example.test/public/catalog
curl -sS -D - -o /dev/null \
  -H 'Accept-Language: en' \
  https://cache.example.test/public/catalog
~~~

So sánh `Vary`, `Cache-Control`, `Age` (nếu có), `ETag`, `Last-Modified` và `X-Cache-Status`. Không phải mọi deployment đều gửi header `Age`; thiếu header này không chứng minh response không qua cache.

### 11.3. Kiểm tra bypass theo cookie và Authorization

~~~bash
curl -i https://cache.example.test/public/catalog
curl -i -H 'Cookie: session=example' \
  https://cache.example.test/public/catalog
curl -i -H 'Authorization: Bearer test-token' \
  https://cache.example.test/public/catalog
~~~

Trong cấu hình mẫu, hai request cuối phải bypass và không ghi response vào shared cache. Dùng token giả trong lab; không ghi token thật vào shell history hoặc log.

### 11.4. So sánh hai hostname dùng chung upstream

~~~bash
curl -i -H 'Host: shop-a.example.test' http://127.0.0.1/public/home
curl -i -H 'Host: shop-b.example.test' http://127.0.0.1/public/home
~~~

Nếu response phụ thuộc Host, hai request phải tạo representation đúng với từng hostname. Kiểm tra key có `$host` hay không và xem response body/marker do backend trả. Không chỉ dựa vào status `HIT`; một `HIT` sai hostname thường là dấu hiệu key thiếu dimension.

## 12. Quy trình điều tra cache sai

Thực hiện theo thứ tự để khoanh vùng nguyên nhân:

1. **Tái hiện:** ghi hostname, method, path, query, header liên quan và thời điểm.
2. **Xác định lớp cache:** browser, CDN, load balancer, Nginx hay cache của ứng dụng.
3. **Đọc trạng thái cache:** kiểm tra `$upstream_cache_status`, response header và access log.
4. **Xác minh key:** so sánh scheme, host, upstream, URI, query và các dimension representation.
5. **Kiểm tra riêng tư:** xem request có cookie/Authorization không; response có Set-Cookie hoặc Cache-Control private/no-store không.
6. **Kiểm tra Vary:** xác định backend có thay đổi nội dung theo header nhưng thiếu Vary hay không.
7. **Kiểm tra thời hạn:** xem proxy_cache_valid, X-Accel-Expires, Cache-Control, Expires và stale policy.
8. **Kiểm tra bypass/no-cache:** xác minh map và hai directive có được áp dụng đúng location không.
9. **Kiểm tra invalidation:** xem deployment đã thay URL/key namespace hoặc purge đúng cache layer chưa.
10. **Sửa có kiểm soát:** thay đổi key/policy, chạy nginx -t và reload theo quy trình.
11. **Xác minh:** gửi lại cùng request theo thứ tự, so sánh response body, status, cache status và log.
12. **Theo dõi:** kiểm tra backend load, cache hit ratio, 5xx và latency sau thay đổi.

Không xóa cache toàn bộ trước khi hiểu nguyên nhân. Việc đó có thể che mất dấu hiệu ban đầu và tạo thundering herd lên backend.

## 13. Bảng triệu chứng và nguyên nhân

| Triệu chứng | Nguyên nhân có thể | Kiểm tra ưu tiên |
| --- | --- | --- |
| Nội dung cũ dù backend đã cập nhật | TTL dài, stale được bật hoặc chưa purge/version key | Cache status, TTL, stale policy, key namespace |
| Request đầu và sau đều MISS | Cache không đủ điều kiện lưu, `proxy_buffering off`, key thay đổi, bypass/no-cache hoặc permission/path lỗi | Cache headers, key, map, error log và quyền cache directory |
| Response của shop A xuất hiện ở shop B | Cache key thiếu Host/tenant dimension | So sánh key và upstream Host; tắt cache cho dữ liệu riêng tư |
| Hai query khác nhau trả cùng danh sách | Key dùng `$uri` thay vì `$request_uri` hoặc loại query có ý nghĩa | Kiểm tra key và backend response |
| Nội dung sai ngôn ngữ/encoding | Backend thiếu Vary hoặc key không phân biệt representation | Response Vary và request headers |
| Request có cookie vẫn nhận cache public | Map cookie không được áp dụng hoặc location khác đang bật cache | `$http_cookie`, config hiệu lực, BYPASS status |
| Response cá nhân bị cache | Chỉ dùng bypass mà thiếu no_cache, hoặc ignore Set-Cookie/Cache-Control | Cả hai directive và proxy_ignore_headers |
| Nginx luôn trả STALE | Upstream lỗi, update thất bại hoặc stale policy quá rộng | Error log, upstream status, use_stale/background_update |
| Cache hit ratio thấp sau deploy | URL/key namespace thay đổi, query tracking phân mảnh hoặc TTL quá ngắn | Phân tích key distribution và release version |
| Backend quá tải sau purge | Xóa nhiều object cùng lúc hoặc cache lạnh | Rate, cache lock, warm-up và backend capacity |
| Nội dung không đổi dù đã sửa file | Browser/CDN cache hoặc Nginx cache khác zone | Kiểm tra từng lớp, Age/Via/X-Cache và hostname |
| Cache directory phình lớn | max_size/inactive/zone sizing hoặc nhiều key phân mảnh | Cache manager, disk usage, key cardinality |
| Header Cache-Control bị bỏ qua | proxy_ignore_headers hoặc cache policy override | nginx -T và upstream response headers |

## 14. Các lỗi cấu hình thường gặp

### 14.1. Bypass nhưng vẫn ghi response riêng tư

Sai:

~~~nginx
proxy_cache_bypass $http_cookie;
~~~

Điều kiện này chỉ bỏ qua đọc cache. Nếu upstream trả response riêng tư, response vẫn có thể được ghi vào cache. Dùng thêm `proxy_no_cache` với cùng điều kiện hoặc tắt cache cho location riêng tư.

### 14.2. Bỏ Host khỏi cache key

Sai khi nội dung phụ thuộc hostname:

~~~nginx
proxy_cache_key "$scheme|$proxy_host|$request_uri";
~~~

Sửa cho nội dung public phụ thuộc host:

~~~nginx
proxy_cache_key "$scheme|$host|$request_uri";
~~~

Nếu nội dung phụ thuộc tenant đã được xác thực, dùng tenant identifier từ trusted application layer và kiểm tra authorization trước khi cho phép cache; nếu không chứng minh được an toàn, bypass.

### 14.3. Bỏ query string khỏi key

Sai khi query thay đổi nội dung:

~~~nginx
proxy_cache_key "$scheme|$host|$uri";
~~~

Sửa:

~~~nginx
proxy_cache_key "$scheme|$host|$request_uri";
~~~

### 14.4. Bỏ qua Cache-Control để tăng hit ratio

Không dùng `proxy_ignore_headers Cache-Control` hoặc `proxy_ignore_headers Set-Cookie` chỉ để tăng cache hit. Điều này có thể làm mất ranh giới private/no-store mà backend đặt ra. Hãy sửa policy tại backend hoặc tách public/private route.

### 14.5. Cache POST hoặc response theo user một cách tùy tiện

Không thêm POST vào `proxy_cache_methods` nếu chưa thiết kế cách phân biệt request body, authorization, side effect và invalidation. Không cache response tài khoản theo shared key. Tách route và bypass/no-cache theo chính sách xác thực.

## 15. Lab: tái hiện cache collision giữa hai virtual host

### 15.1. Tạo backend kiểm thử

Tạo file `server.js`:

~~~javascript
const http = require("node:http");

http.createServer((req, res) => {
  const host = req.headers.host || "unknown";
  const url = new URL(req.url, "http://localhost");
  const privateRoute = url.pathname.startsWith("/account/");

  res.setHeader("Content-Type", "application/json; charset=utf-8");
  if (privateRoute) {
    res.setHeader("Cache-Control", "private, no-store");
  } else {
    res.setHeader("Cache-Control", "public, max-age=60");
    res.setHeader("Vary", "Accept-Language");
  }

  res.end(JSON.stringify({
    host,
    path: url.pathname,
    language: req.headers["accept-language"] || "default",
    cookiePresent: Boolean(req.headers.cookie),
    generatedAt: new Date().toISOString()
  }));
}).listen(3000, "0.0.0.0");
~~~

Backend trả hostname và thời điểm tạo response để người học nhận biết cache object nào đang được dùng. Endpoint account được đánh dấu private/no-store; backend không ghi giá trị cookie vào response.

Chạy backend trong môi trường lab:

~~~bash
node server.js
~~~

### 15.2. Cấu hình Nginx có lỗi cache key

Tạo cache zone trong context http:

~~~nginx
proxy_cache_path /tmp/nginx-cache
    levels=1:2
    keys_zone=lab_cache:10m
    max_size=100m
    inactive=10m;

map $http_cookie $skip_cookie_cache {
    default 1;
    ""      0;
}

map $http_authorization $skip_auth_cache {
    default 1;
    ""      0;
}

upstream lab_backend {
    server 127.0.0.1:3000;
}

server {
    listen 8080;
    server_name shop-a.example.test shop-b.example.test;

    location /public/ {
        proxy_cache lab_cache;
        proxy_cache_key "$scheme|$proxy_host|$request_uri";
        proxy_cache_valid 200 60s;
        proxy_cache_bypass $skip_cookie_cache $skip_auth_cache;
        proxy_no_cache $skip_cookie_cache $skip_auth_cache;
        add_header X-Cache-Status $upstream_cache_status always;
        proxy_set_header Host $host;
        proxy_pass http://lab_backend;
    }

    location /account/ {
        proxy_cache off;
        proxy_set_header Host $host;
        proxy_pass http://lab_backend;
    }
}
~~~

Đây là cấu hình cố ý dùng key thiếu hostname public. `$proxy_host` ở đây là tên upstream `lab_backend`, giống nhau cho cả hai virtual host; backend lại tạo nội dung theo `Host`. Lab giả định Nginx và Node.js chạy trên cùng host; nếu Nginx chạy trong container, thay `127.0.0.1:3000` bằng DNS service name/địa chỉ backend có thể truy cập từ container.

### 15.3. Tái hiện lỗi

Gửi request đầu tiên:

~~~bash
curl -i -H 'Host: shop-a.example.test' \
  http://127.0.0.1:8080/public/home
~~~

Response có `host: shop-a.example.test` và trạng thái cache thường là MISS. Gửi request tương tự tới shop B:

~~~bash
curl -i -H 'Host: shop-b.example.test' \
  http://127.0.0.1:8080/public/home
~~~

Vì cache key không phân biệt Host, request thứ hai có thể là HIT và trả body đã tạo cho shop A. Đây là cache collision do key thiếu dimension, không phải lỗi lựa chọn virtual host.

### 15.4. Sửa cache key

Thay:

~~~nginx
proxy_cache_key "$scheme|$proxy_host|$request_uri";
~~~

bằng:

~~~nginx
proxy_cache_key "$scheme|$host|$request_uri";
~~~

Kiểm tra cấu hình và reload:

~~~bash
nginx -t
nginx -s reload
~~~

Gửi lại request cho shop A và shop B. Vì key đã đổi, cả hai có thể MISS ở lần đầu; response phải có hostname tương ứng. Lặp lại mỗi request để thấy HIT riêng cho từng host.

### 15.5. Kiểm tra private route và cookie

~~~bash
curl -i -H 'Host: shop-a.example.test' \
  -H 'Cookie: session=alice' \
  http://127.0.0.1:8080/public/home
curl -i -H 'Host: shop-a.example.test' \
  -H 'Authorization: Bearer test-token' \
  http://127.0.0.1:8080/public/home
curl -i -H 'Host: shop-a.example.test' \
  -H 'Cookie: session=alice' \
  http://127.0.0.1:8080/account/profile
~~~

Request có cookie hoặc Authorization phải bypass và không ghi response vào shared cache trong location public. Route account tắt cache; backend cũng trả private/no-store. Xác minh response không bị phục vụ bằng cache object đã tạo từ request trước.

### 15.6. Kết thúc lab

Khôi phục config an toàn, xóa các file cache lab khi Nginx đã dừng hoặc theo quy trình dọn môi trường, rồi dừng backend. Không dùng thư mục cache lab cho dữ liệu production.

## 16. Bài tập tình huống và lời giải

### Bài 1 — Shop B nhận trang chủ của shop A

**Tình huống:** Hai hostname dùng chung upstream. Response body phụ thuộc Host, nhưng key chỉ có scheme, proxy_host và request_uri.

**Đáp án:** thêm Host vào cache key nếu response là public theo hostname. Nếu response chứa dữ liệu riêng tư hoặc tenant authorization, bypass/no-cache và không dựa vào Host do client tự gửi để xác định quyền.

### Bài 2 — Hai bộ lọc trả cùng danh sách

**Tình huống:** `/products?type=book` và `/products?type=music` trả cùng cache object.

**Đáp án:** kiểm tra key có dùng `$uri` làm mất query string không. Dùng `$request_uri` hoặc key đã chuẩn hóa nhưng vẫn giữ tham số có ảnh hưởng response.

### Bài 3 — Nội dung tiếng Anh xuất hiện cho người dùng tiếng Việt

**Tình huống:** Backend chọn ngôn ngữ theo Accept-Language nhưng response không có Vary.

**Đáp án:** backend cần gửi `Vary: Accept-Language`, hoặc key phải phân biệt ngôn ngữ theo policy đã kiểm thử. Không bỏ qua Vary.

### Bài 4 — User B nhìn thấy dữ liệu tài khoản của user A

**Tình huống:** Route `/account/` dùng shared cache và key không có session dimension.

**Đáp án:** tắt proxy cache cho route tài khoản hoặc bypass/no-cache theo authentication/cookie. Backend phải trả `Cache-Control: private, no-store`; kiểm tra log và purge object đã bị lưu theo quy trình an toàn.

### Bài 5 — Request có Cookie vẫn nhận HIT

**Tình huống:** Cấu hình chỉ dùng `proxy_cache_bypass $http_cookie`.

**Đáp án:** xác minh map/biến và location có áp dụng không. Bypass chỉ bỏ qua đọc cache; thêm `proxy_no_cache` để response của request đó không được ghi lại vào shared cache.

### Bài 6 — Backend đã cập nhật nhưng Nginx vẫn trả nội dung cũ

**Tình huống:** Response có TTL 30 phút và chưa hết hạn.

**Đáp án:** kiểm tra Cache-Control, X-Accel-Expires, Expires và cache status. Chọn TTL phù hợp, revalidation hoặc versioned URL/key. Nếu cần purge, xác định đúng zone/key và dùng cơ chế được hỗ trợ.

### Bài 7 — Nginx trả stale khi backend đã hoạt động lại

**Tình huống:** `proxy_cache_use_stale` cho phép stale khi updating và background update chưa thành công.

**Đáp án:** kiểm tra upstream error, cache status, conditional request và validator. Xác minh background update có hoàn tất; thu hẹp stale conditions nếu dữ liệu không được phép cũ.

### Bài 8 — Sau purge, backend bị quá tải

**Tình huống:** Nhiều object bị xóa đồng thời, traffic lập tức chuyển hết về backend.

**Đáp án:** dùng purge có chọn lọc, versioned URL hoặc rollout theo đợt; bật cache lock cho cùng key, giới hạn tốc độ warm-up và kiểm tra capacity backend.

### Bài 9 — Cache hit ratio giảm mạnh sau release

**Tình huống:** Team thêm query tracking vào cache key và đổi namespace trong cùng lần deploy.

**Đáp án:** phân tích cardinality key và revision. Loại tracking parameter chỉ sau khi xác minh không ảnh hưởng nội dung; thực hiện version namespace có kế hoạch và theo dõi cache warm-up.

### Bài 10 — Response no-store vẫn bị cache

**Tình huống:** Nginx có `proxy_ignore_headers Cache-Control Set-Cookie`.

**Đáp án:** bỏ qua header đã vô hiệu hóa cơ chế bảo vệ của backend. Gỡ cấu hình ignore nếu không có lý do đặc biệt, tách route private và kiểm tra cache key/policy trước khi đưa lại traffic.

## 17. Checklist trước khi bật hoặc sửa proxy cache

- [ ] Xác định rõ route nào chứa nội dung public và route nào chứa dữ liệu riêng tư.
- [ ] Xác định mọi yếu tố làm thay đổi response: Host, scheme, URI, query, Vary và tenant context.
- [ ] Cache key phân biệt các representation public cần tách.
- [ ] Không dùng shared cache cho response cá nhân nếu chưa có mô hình phân vùng và xác thực an toàn.
- [ ] Request có Authorization/cookie được bypass theo policy phù hợp.
- [ ] Cả `proxy_cache_bypass` và `proxy_no_cache` được dùng khi cần tránh đọc lẫn ghi response.
- [ ] Backend gửi Cache-Control, Set-Cookie và Vary chính xác.
- [ ] Không bỏ qua header bảo vệ bằng `proxy_ignore_headers` một cách tùy tiện.
- [ ] TTL phù hợp với freshness và tải backend.
- [ ] Stale chỉ bật cho nội dung có thể chấp nhận cũ.
- [ ] ETag/Last-Modified đúng nếu dùng revalidation.
- [ ] Cache lock và background update được kiểm thử dưới tải đồng thời.
- [ ] Có cách invalidation/versioning và kiểm tra tất cả lớp cache.
- [ ] Cache directory có quyền, dung lượng và monitoring phù hợp.
- [ ] Log/response header debug không làm lộ cookie, token hoặc query nhạy cảm.
- [ ] Đã kiểm tra MISS/HIT/BYPASS/EXPIRED/STALE và body thực tế.
- [ ] Đã test hai hostname, hai query, hai ngôn ngữ và request có/không cookie.
- [ ] Có kế hoạch warm-up/capacity trước khi purge diện rộng.

## 18. Kết luận

Cache sai thường bắt nguồn từ cache key không phản ánh đầy đủ các yếu tố làm thay đổi response, policy header từ backend bị hiểu sai hoặc cơ chế bypass/invalidation chưa đúng. Khi nhiều virtual host dùng chung upstream, key mặc định có thể không phân biệt hostname public; khi key bỏ query string hoặc bỏ qua Vary, các representation khác nhau có thể dùng chung object.

Rủi ro lớn nhất là dữ liệu riêng tư bị lưu trong shared cache. Hãy tách route public/private, dùng `proxy_cache_bypass` để tránh đọc cache và `proxy_no_cache` để tránh ghi response riêng tư. Giữ nguyên Cache-Control, Set-Cookie và Vary từ backend trừ khi có thiết kế đã kiểm chứng.

Khi điều tra, tái hiện request, đọc `$upstream_cache_status`, xác minh key và response header, kiểm tra TTL/stale/revalidation, sau đó sửa một nguyên nhân mỗi lần. Invalidation cần có kế hoạch vì xóa cache diện rộng có thể gây thundering herd và làm backend quá tải. Chỉ kết luận sự cố đã hết khi body, hostname/tenant, cache status, backend load và log đều đúng.

## 19. Tài liệu tham khảo

- [Nginx — Proxy module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): proxy cache, cache key, bypass, no-cache, stale, revalidation và cache lock.
- [NGINX — A Guide to Caching with NGINX](https://blog.nginx.org/blog/nginx-caching-guide): trạng thái cache, Cache-Control, cache key, stale response và các directive tối ưu.
- [Nginx — FastCGI cache module](https://nginx.org/en/docs/http/ngx_http_fastcgi_module.html): tham khảo các khái niệm cache tương tự khi proxy tới FastCGI.
- [Nginx — HTTP Core module](https://nginx.org/en/docs/http/ngx_http_core_module.html): map, variables, add_header và access_log.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): semantics của Cache-Control, shared cache, private response và validation.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): ETag, conditional request, representation và Vary.

