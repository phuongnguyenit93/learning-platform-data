# Khóa cache và vai trò của scheme, host, URI cùng query string

## 1. Vì sao cache cần một khóa định danh chính xác?

Reverse proxy cache lưu response để có thể trả lại cho request tương đương mà không phải gọi backend lần nữa. Trước khi lưu hoặc tra cứu response, Nginx cần xác định request hiện tại thuộc cùng một đối tượng cache với request nào trước đó. Định danh này gọi là **cache key**.

Một cache key có thể được hình dung như hàm:

\[
K = f(\text{scheme}, \text{host}, \text{URI}, \text{query}, \text{các chiều biểu diễn khác})
\]

Nếu hai request có cùng key, Nginx có thể dùng chung một cache entry. Vì vậy, mọi thuộc tính có thể làm response khác nhau phải được biểu diễn trong key hoặc được xử lý bằng cơ chế cache variation/bypass thích hợp.

Ví dụ, một website phục vụ hai host:

- `shop.example.test/products`
- `admin.example.test/products`

Cả hai cùng proxy tới một upstream `app_backend`, nhưng backend trả giao diện khác nhau theo Host. Nếu cache key chỉ có path `/products`, response của host này có thể bị dùng nhầm cho host kia. Đây là cache collision về mặt ngữ nghĩa và có thể trở thành rò rỉ dữ liệu.

Ngược lại, nếu key chứa những thuộc tính không cần thiết hoặc biến động liên tục, cache sẽ bị phân mảnh: nhiều entry chứa nội dung giống nhau, hit ratio giảm và dung lượng bị lãng phí.

Mục tiêu của bài học là thiết kế cache key sao cho:
- Hai request chỉ dùng chung entry khi chúng thực sự có thể nhận cùng representation.
- Những chiều quan trọng như scheme, host, URI và query string không bị bỏ sót.
- Không đưa dữ liệu bí mật hoặc định danh người dùng không cần thiết vào key.
- Tránh cache poisoning, cross-host collision và cache fragmentation.
- Có thể kiểm chứng key bằng log, response header và ma trận request.

## 2. Cache key của Nginx trong proxy cache

### 2.1. Giá trị mặc định

Với `proxy_cache`, khóa mặc định của Nginx là:

~~~nginx
proxy_cache_key $scheme$proxy_host$request_uri;
~~~

Ba thành phần có ý nghĩa:

| Thành phần | Ý nghĩa |
|---|---|
| `$scheme` | Scheme mà Nginx đang xử lý, thường là `http` hoặc `https` |
| `$proxy_host` | Host và port của upstream được xác định từ `proxy_pass` |
| `$request_uri` | Request URI ban đầu, bao gồm path và query string nếu có |

Ví dụ, request:

~~~text
https://shop.example.test/products?id=42&lang=vi
~~~

nếu được proxy tới `http://catalog_backend` có thể tạo key về mặt khái niệm tương tự:

~~~text
httpscatalog_backend/products?id=42&lang=vi
~~~

Chuỗi trên chỉ minh họa cách ghép biến; key thực tế phụ thuộc upstream host/port được xác định từ cấu hình `proxy_pass` và giá trị biến trong request.

Điểm dễ bỏ sót: **mặc định có `$proxy_host`, không phải `$host`**. Nếu nhiều virtual host cùng proxy tới một upstream name và backend tạo response theo Host client, default key có thể không phân biệt các host đó.

### 2.2. Key là danh tính của representation

Hãy xem cache key là danh tính của response có thể tái sử dụng, không chỉ là chuỗi URL để tiện tra cứu.

Hai request chỉ nên có cùng key khi response có thể dùng chung theo mọi chiều liên quan, chẳng hạn:
- Cùng scheme nếu backend tạo URL tuyệt đối hoặc redirect khác theo HTTP/HTTPS.
- Cùng host nếu site/tenant hoặc routing phụ thuộc Host.
- Cùng URI và query nếu path/filter/pagination/locale làm thay đổi nội dung.
- Cùng biến thể ngôn ngữ/nén/định dạng nếu representation phụ thuộc request header.
- Cùng trạng thái public/private phù hợp với chính sách cache.

Không phải mọi header đều cần đưa trực tiếp vào key. Với content negotiation, response header `Vary` có thể mô tả các request header làm representation khác nhau. Với thông tin xác thực/cookie, thường phải bypass hoặc không lưu cache thay vì biến token thành thành phần key.

### 2.3. Cache key không phải access control

Cache key phân biệt entry; nó không xác thực user, không kiểm tra quyền và không bảo vệ dữ liệu riêng tư thay cho backend.

Ví dụ, thêm `$cookie_session` vào key có thể tạo entry riêng cho từng session nhưng vẫn không giải quyết mọi rủi ro:
- Session token có thể bị lộ qua log/debug hoặc cache metadata.
- Mỗi token tạo một cache object riêng, làm tăng cardinality.
- Token có thể hết hạn trong khi cache object vẫn tồn tại.
- Backend có thể trả response phụ thuộc quyền thay đổi theo thời gian.
- Một request chưa xác thực vẫn có thể tạo entry nếu logic bypass sai.

Với nội dung cá nhân, trang tài khoản, giỏ hàng, response có `Authorization` hoặc cookie session, cần xác định chính sách cache rõ ràng. Thường nên bypass cache cho request đã xác thực và ngăn response private/no-store được lưu, trừ khi có thiết kế cache riêng được kiểm chứng.

## 3. Scheme: phân biệt HTTP và HTTPS

### 3.1. Vì sao scheme có thể làm response khác nhau?

Scheme là phần giao thức trong URL:
- `http://shop.example.test/item/42`
- `https://shop.example.test/item/42`

Dù host, path và query giống nhau, response có thể khác:
- Backend tạo absolute URL theo scheme.
- Ứng dụng trả redirect sang HTTP hoặc HTTPS.
- Cookie flags hoặc nội dung embed phụ thuộc HTTPS.
- Chính sách bảo mật hoặc routing khác giữa hai scheme.

Nếu bỏ scheme khỏi cache key trong khi response phụ thuộc scheme, một response được tạo từ HTTP có thể bị trả cho request HTTPS hoặc ngược lại.

### 3.2. $scheme phản ánh kết nối Nginx đang xử lý

Khi Nginx trực tiếp kết thúc TLS, `$scheme` thường phản ánh đúng `http` hoặc `https` của request client.

Nhưng trong kiến trúc:

~~~text
Browser --HTTPS--> Load balancer --HTTP--> Nginx --HTTP--> Backend
~~~

Nginx nhận kết nối HTTP từ load balancer, nên `$scheme` tại Nginx có thể là `http`, dù client ban đầu dùng HTTPS. Nếu backend tạo response theo scheme bên ngoài, cache key dựa trên `$scheme` tại Nginx có thể không đại diện cho scheme gốc.

Trong trường hợp đó:
- Cấu hình load balancer gửi thông tin scheme gốc theo hợp đồng rõ ràng.
- Chỉ tin forwarded scheme từ proxy/load balancer được kiểm soát.
- Chặn hoặc ghi đè header forwarded do client tùy ý gửi.
- Chuẩn hóa scheme tin cậy trước khi dùng trong cache key.
- Kiểm thử HTTP và HTTPS qua toàn bộ đường đi.

Không đưa trực tiếp một header như `X-Forwarded-Proto` từ client vào key nếu chưa xác định nguồn gửi đáng tin cậy. Nếu client có thể đặt header đó tùy ý, họ có thể tạo biến thể cache giả hoặc làm backend nhận scheme sai.

### 3.3. Ví dụ: TLS kết thúc tại Nginx

~~~nginx
server {
    listen 80;
    server_name shop.example.test;

    return 301 https://$host$request_uri;
}

server {
    listen 443 ssl;
    server_name shop.example.test;

    location / {
        proxy_pass http://catalog_backend;

        proxy_cache catalog_cache;
        proxy_cache_key "$scheme|$host|$request_uri";
    }
}
~~~

Trong server HTTPS, `$scheme` là `https`. Request HTTP được redirect trước khi đi vào location cache, do đó hai scheme không dùng chung entry.

Đây là mẫu minh họa cho việc phân biệt scheme. Cấu hình TLS certificate, cache zone, upstream và policy lưu cache cần được khai báo đầy đủ trong môi trường thật.

## 4. Host: phân biệt virtual host và upstream host

### 4.1. Ba biến host không giống nhau

Nginx có một số biến thường bị nhầm:

| Biến | Ý nghĩa | Dùng khi nào |
|---|---|---|
| `$host` | Host được Nginx xác định từ request line/Host header hoặc server name | Phân biệt virtual host mà request đang nhắm tới |
| `$http_host` | Giá trị header `Host` nhận được từ client, có thể chứa port hoặc không được gửi | Khi cần giá trị header gốc; phải xử lý cẩn thận |
| `$proxy_host` | Host và port của upstream được suy ra từ `proxy_pass` | Định danh upstream trong key mặc định |

Ví dụ:

~~~nginx
upstream catalog_backend {
    server 10.10.0.20:8080;
}

server {
    listen 443 ssl;
    server_name shop.example.test;

    location / {
        proxy_pass http://catalog_backend;
        proxy_set_header Host $host;
    }
}
~~~

Với request tới `shop.example.test`, `$host` đại diện host request; `$proxy_host` đại diện upstream name `catalog_backend` theo cấu hình proxy. Chúng phục vụ hai mục đích khác nhau.

### 4.2. Khi nhiều virtual host dùng chung upstream

Giả sử:

~~~nginx
server {
    listen 443 ssl;
    server_name shop.example.test;

    location / {
        proxy_pass http://shared_app;
        proxy_set_header Host $host;
        proxy_cache shared_cache;
    }
}

server {
    listen 443 ssl;
    server_name outlet.example.test;

    location / {
        proxy_pass http://shared_app;
        proxy_set_header Host $host;
        proxy_cache shared_cache;
    }
}
~~~

Backend nhận Host khác nhau và trả nội dung theo tenant. Nếu hai request cùng path/query nhưng key chỉ dùng `$scheme$proxy_host$request_uri`, chúng có thể va vào cùng cache entry vì `$proxy_host` là `shared_app`.

Cách phân biệt host:

~~~nginx
proxy_cache_key "$scheme|$host|$request_uri";
~~~

Bây giờ `shop.example.test` và `outlet.example.test` có key riêng. Chỉ áp dụng nếu host client thực sự là chiều quyết định representation; nếu ứng dụng cố ý phục vụ cùng nội dung trên nhiều alias, có thể dùng một canonical host đã được kiểm soát để chia sẻ cache có chủ đích.

### 4.3. Host phải được xác thực ở virtual host

Đưa `$host` vào key không thay thế cấu hình `server_name` và default server. Một Nginx server nhận Host không hợp lệ hoặc không mong đợi vẫn có thể tạo cache entry dưới host đó nếu request được xử lý.

Nên:
- Khai báo `server_name` cụ thể cho từng site.
- Có default server xử lý Host không hợp lệ theo chính sách.
- Không dùng wildcard quá rộng nếu ứng dụng không hỗ trợ tenant tùy ý.
- Kiểm tra Host được forward tới backend có cùng ý nghĩa với Host dùng trong key.
- Không tin `X-Forwarded-Host` tùy ý nếu ứng dụng dùng header đó để tạo URL hoặc tenant routing.

Host poisoning có thể khiến cache lưu redirect, absolute URL hoặc nội dung sinh theo host do kẻ gửi request cung cấp. Cache key phải gắn với host đã được chấp nhận bởi virtual host policy.

`$host` không chứa port trong authority. Nếu ứng dụng thực sự tạo representation khác theo port public, cần đưa port đã xác thực/canonicalize vào key. `$http_host` có thể chứa port nhưng là giá trị header do client gửi; không dùng trực tiếp nếu chưa validate và xử lý host lạ.

## 5. URI: path gốc, path đã chuẩn hóa và rewrite

### 5.1. $request_uri và $uri khác nhau

| Biến | Nội dung |
|---|---|
| `$request_uri` | URI gốc được client gửi, gồm path và query string; không thay đổi trong quá trình xử lý request |
| `$uri` | URI hiện tại đã được chuẩn hóa, không chứa query string; có thể thay đổi qua rewrite hoặc internal redirect |
| `$args` | Query string hiện tại của request |
| `$is_args` | Dấu `?` nếu có args, chuỗi rỗng nếu không có |

Ví dụ client gửi:

~~~text
/catalog/../products/42?lang=vi
~~~

Nginx chuẩn hóa URI để xử lý location; `$uri` có thể là path chuẩn hóa `/products/42`, còn `$request_uri` giữ URI gốc `/catalog/../products/42?lang=vi`.

Nếu cache key dùng `$request_uri`, các cách viết URL khác nhau có thể tạo key khác nhau dù cuối cùng được chuẩn hóa về cùng resource. Nếu dùng `$uri`, có thể gom các URI đã chuẩn hóa, nhưng cần đảm bảo không làm mất một chiều có ý nghĩa trong response.

### 5.2. Rewrite có thể thay đổi $uri

~~~nginx
location /old-products/ {
    rewrite ^/old-products/(.*)$ /products/$1 last;
}

location /products/ {
    proxy_pass http://catalog_backend;
    proxy_cache catalog_cache;
    proxy_cache_key "$scheme|$host|$uri$is_args$args";
}
~~~

Sau internal redirect, `$uri` là path hiện tại `/products/...`; `$args` giữ query string hiện tại nếu không bị thay đổi. Key dùng `$uri$is_args$args` biểu diễn path hiện tại cùng query string hiện tại.

Đây là một lựa chọn thiết kế. Nếu response phụ thuộc URL ban đầu hoặc rewrite có logic theo điều kiện, key cần phản ánh đúng identity mà backend sử dụng. Không chọn `$uri` chỉ vì nó ngắn hơn `$request_uri`.

### 5.3. Tránh vô tình bỏ query string

Cấu hình:

~~~nginx
proxy_cache_key "$scheme|$host|$uri";
~~~

không chứa query string. Vì `$uri` không có args, hai request:

~~~text
/products?category=book
/products?category=hardware
~~~

sẽ có cùng key nếu scheme và host giống nhau. Nếu backend trả danh sách sản phẩm khác nhau theo category, cache có thể trả sai nội dung.

Nếu query string có ý nghĩa, dùng `$request_uri` hoặc thêm `$is_args$args` vào URI hiện tại:

~~~nginx
proxy_cache_key "$scheme|$host|$request_uri";
~~~

hoặc:

~~~nginx
proxy_cache_key "$scheme|$host|$uri$is_args$args";
~~~

Không cộng thêm `$args` sau `$request_uri`, vì `$request_uri` đã bao gồm query string; làm vậy có thể lặp query và tạo key không cần thiết.

## 6. Query string: mọi tham số có thể ảnh hưởng response

### 6.1. Mỗi query string khác nhau có thể là cache key khác

Với `$request_uri`, query string được giữ nguyên trong key. Vì vậy các request sau tạo các key khác nhau:

~~~text
/search?q=nginx&page=1
/search?q=nginx&page=2
/search?q=nginx&lang=vi
/search?q=nginx&lang=en
~~~

Đây thường là điều đúng nếu `page`, `lang` và `q` làm thay đổi response.

Không được bỏ query string chỉ để tăng cache hit ratio nếu backend dùng query để chọn nội dung, quyền truy cập, sort order, filter hoặc phiên bản dữ liệu.

### 6.2. Thứ tự tham số có thể làm cache phân mảnh

Các URL sau có thể có cùng ý nghĩa ở ứng dụng:

~~~text
/search?q=nginx&lang=vi&page=1
/search?page=1&lang=vi&q=nginx
~~~

Nhưng chuỗi URI khác nhau, nên key chứa `$request_uri` sẽ khác nhau. Nginx không tự sắp xếp/canonicalize các query parameter để hai URL này thành cùng key.

Nếu cần canonicalization:
- Xác định danh sách tham số có ý nghĩa và quy tắc xử lý duplicate.
- Chuẩn hóa tại ứng dụng hoặc một lớp chuyên trách hiểu semantics.
- Bảo toàn encoding, giá trị rỗng, dấu `+`, percent-encoding và thứ tự nếu backend coi chúng có ý nghĩa.
- Chỉ loại bỏ tham số tracking đã chứng minh không ảnh hưởng response.
- Kiểm thử cả request có tham số lặp và giá trị thiếu.

Không dùng một regex đơn giản để xóa query param khỏi `$args` nếu chưa hiểu cách Nginx và backend parse query. `?id=1&id=2` có thể được diễn giải khác nhau giữa framework.

### 6.3. Query tracking và tham số nghiệp vụ

Một số tham số thường là tracking:
- `utm_source`
- `utm_medium`
- `utm_campaign`
- `gclid`

Một số tham số có thể thay đổi nội dung:
- `page`
- `q`
- `sort`
- `filter`
- `category`
- `locale`
- `currency`
- `format`
- `preview`

Không có quy tắc chung rằng mọi `utm_*` luôn an toàn để bỏ hoặc mọi tham số khác đều phải giữ. Hãy xác minh backend có dùng tham số đó cho redirect, analytics side effect, experiment, locale, personalization hoặc response body hay không.

Nếu muốn nhiều URL tracking dùng chung một cache entry, tạo canonical cache key bằng cách loại bỏ đúng tập tracking đã được phê duyệt, đồng thời vẫn forward request theo semantics ứng dụng. Việc canonicalize key không được làm thay đổi nội dung response có thể trả cho request đó.

### 6.4. Query string có thể chứa dữ liệu nhạy cảm

Không đưa password, access token, reset token hoặc dữ liệu cá nhân vào URL nếu có thể tránh. Query string có thể xuất hiện trong:
- Browser history.
- Access log.
- Reverse proxy log.
- Monitoring/tracing.
- Cache key và metadata của cache.

Nếu query chứa token làm response riêng tư, cần bypass cache và xử lý bảo mật ở ứng dụng. Việc key chứa token không biến cache thành vùng lưu trữ an toàn cho dữ liệu xác thực.

## 7. Request header và response variation

### 7.1. Một URL có thể tạo nhiều representation

Cùng scheme, host, URI và query vẫn chưa chắc đủ để định danh response. Backend có thể trả representation khác dựa trên request header:

- `Accept-Language`: ngôn ngữ.
- `Accept`: định dạng nội dung.
- `Accept-Encoding`: gzip/br/identity nếu kiến trúc hỗ trợ.
- Header tenant hoặc phiên bản API do ứng dụng định nghĩa.
- Header feature flag hoặc device class nếu backend thật sự dùng chúng để thay đổi response.

Nếu backend thay đổi response theo một header nhưng cache key và cache variation không thể hiện chiều đó, request khác nhau có thể dùng chung cache entry.

### 7.2. Dùng Vary khi backend khai báo đúng chiều biến thể

HTTP response có thể gửi header `Vary` để chỉ ra request header nào làm representation khác nhau. Ví dụ:

~~~http
Vary: Accept-Language
~~~

Nginx proxy cache xử lý `Vary` để lưu các biến thể tương ứng. Khi backend trả `Vary: Accept-Language`, request có ngôn ngữ khác có thể tạo variant riêng. Nếu response có `Vary: *`, response không được lưu cache.

Ví dụ cấu hình:

~~~nginx
location /docs/ {
    proxy_pass http://docs_backend;

    proxy_cache docs_cache;
    proxy_cache_key "$scheme|$host|$request_uri";
}
~~~

Backend cần gửi `Vary: Accept-Language` nếu body thật sự thay đổi theo header đó. Không cần tự nối mọi header vào key khi `Vary` đã mô tả đúng variation và Nginx đang xử lý header này.

### 7.3. gzip và Accept-Encoding

Nếu nội dung được nén theo `Accept-Encoding`, response cần khai báo variation tương ứng. Với Nginx gzip module, có thể bật:

~~~nginx
gzip on;
gzip_vary on;
~~~

`gzip_vary on` thêm `Vary: Accept-Encoding` khi phù hợp để cache trung gian phân biệt representation nén và không nén.

Không mặc định thêm `$http_accept_encoding` vào key trong mọi cấu hình. Trước tiên xác định tầng nào nén nội dung và response có `Vary` chính xác chưa; tạo biến thể dư thừa sẽ làm cache phân mảnh.

### 7.4. Header tùy chỉnh không có Vary

Giả sử backend thay đổi nội dung theo header `X-Tenant`, nhưng response không gửi `Vary: X-Tenant`. Key chỉ gồm scheme/host/URI sẽ không phân biệt tenant nếu các request dùng cùng host.

Có hai cách:
1. Sửa backend để phát `Vary: X-Tenant` đúng với semantics.
2. Chuẩn hóa tenant thành biến có giá trị được kiểm soát và đưa biến đó vào cache key.

Ví dụ minh họa cách thứ hai:

~~~nginx
map $http_x_tenant $cache_tenant {
    default "";
    tenant-a tenant-a;
    tenant-b tenant-b;
}

server {
    location /catalog/ {
        proxy_pass http://catalog_backend;
        proxy_cache catalog_cache;
        proxy_cache_key "$scheme|$host|$cache_tenant|$request_uri";
    }
}
~~~

Map chỉ chấp nhận hai tenant được liệt kê; giá trị khác trở thành chuỗi rỗng. Trong triển khai thật, cần từ chối hoặc bypass request có tenant không hợp lệ, không để giá trị rỗng làm nhiều tenant không xác định dùng chung cache. Header tenant cũng phải được xác thực ở backend/gateway; cache key không phải cơ chế xác thực.

Đặt `map` trong ngữ cảnh `http`, cùng cấp với `server`; không đặt `map` bên trong `server` hoặc `location`.

## 8. Cookie, Authorization và nội dung cá nhân

### 8.1. Vì sao không nên cache response riêng tư như nội dung public?

Một endpoint có thể trả kết quả khác nhau theo:
- Cookie đăng nhập.
- Bearer token trong `Authorization`.
- Vai trò/quyền của người dùng.
- Giỏ hàng hoặc trạng thái tài khoản.
- Subscription/entitlement.
- Tenant lấy từ session.

Nếu request của user A tạo cache entry rồi user B dùng chung key, response riêng tư có thể bị lộ. Chỉ thêm cookie hoặc token vào key không tự giải quyết vấn đề authorization, expiry, invalidation và cardinality.

### 8.2. Bypass cache cho request có xác thực

Ví dụ một chính sách thận trọng:

~~~nginx
location / {
    proxy_pass http://app_backend;

    proxy_cache app_cache;
    proxy_cache_key "$scheme|$host|$request_uri";

    proxy_cache_bypass $http_authorization $cookie_session;
    proxy_no_cache       $http_authorization $cookie_session;
}
~~~

Hai chỉ thị có vai trò khác nhau:

| Chỉ thị | Tác dụng |
|---|---|
| `proxy_cache_bypass` | Không đọc/không dùng cache cho request khớp điều kiện |
| `proxy_no_cache` | Không lưu response hiện tại vào cache khi điều kiện khớp |

Dùng cả hai để request đã xác thực không nhận cache entry public và response tạo từ request xác thực cũng không bị lưu vào cache dùng chung.

`$cookie_session` là ví dụ tên cookie session; thay bằng cookie thực tế của ứng dụng. Nếu ứng dụng dùng tên cookie khác, token trong header khác hoặc cơ chế auth riêng, phải cập nhật điều kiện tương ứng.

### 8.3. Tôn trọng Cache-Control và Set-Cookie

Backend có thể gửi các chỉ thị cache như:
- `Cache-Control: private`
- `Cache-Control: no-store`
- `Cache-Control: no-cache`
- `Set-Cookie`

Nginx proxy cache mặc định xử lý các response header điều khiển cache theo chính sách của module. Không dùng `proxy_ignore_headers` để bỏ qua `Cache-Control`, `Set-Cookie` hoặc `Vary` chỉ nhằm tăng hit ratio nếu chưa đánh giá tác động bảo mật.

Nếu endpoint public cần cache nhưng đôi khi backend trả `Set-Cookie`, hãy xác định cookie đó có thật sự cần thiết và response có thể dùng chung hay không. Đừng xóa header cookie hoặc ép cache response cá nhân bằng một cấu hình chung.

### 8.4. Dùng cache bypass cho endpoint nhạy cảm

Có thể tách location public và private để chính sách dễ kiểm soát:

~~~nginx
location /assets/ {
    proxy_pass http://app_backend;
    proxy_cache public_cache;
    proxy_cache_key "$scheme|$host|$request_uri";
    proxy_cache_valid 200 10m;
}

location /account/ {
    proxy_pass http://app_backend;
    proxy_cache off;
}
~~~

Đây là cách đơn giản nếu endpoint tài khoản không nên đi qua proxy cache. Với ứng dụng phức tạp, xác định private route theo API contract và response headers; không dựa duy nhất vào tên path nếu endpoint public/private có thể thay đổi.

## 9. Thiết kế cache key có phân tách rõ ràng

### 9.1. Một mẫu phổ biến cho website nhiều virtual host

~~~nginx
proxy_cache_key "$scheme|$host|$request_uri";
~~~

Mẫu này tách theo:
- Scheme của request tại Nginx.
- Host đã được Nginx xác định.
- URI gốc cùng query string.

Dấu phân cách giúp người vận hành đọc key logic dễ hơn. Cache key là chuỗi định danh; không dùng ký tự phân cách thay cho việc xác định đúng thành phần và không tự động canonicalize URL.

### 9.2. Dùng host canonical khi nhiều alias chia sẻ cùng nội dung

Có thể có nhiều domain alias cùng phục vụ một site và muốn chia sẻ cache. Khi đó, thay `$host` bằng một biến canonical được ánh xạ từ danh sách host đã được cho phép:

~~~nginx
map $host $cache_host {
    default "";
    shop.example.test shop.example.test;
    www.shop.example.test shop.example.test;
    outlet.example.test outlet.example.test;
}

server {
    location / {
        proxy_pass http://catalog_backend;
        proxy_cache catalog_cache;
        proxy_cache_key "$scheme|$cache_host|$request_uri";
    }
}
~~~

Trong ví dụ, `shop.example.test` và `www.shop.example.test` có thể dùng chung key canonical. `outlet.example.test` vẫn có key riêng.

Map không tự từ chối host lạ; `default ""` chỉ tạo giá trị rỗng. Virtual host/default server vẫn phải từ chối hoặc xử lý host không được phép. Không để một host lạ được proxy tới backend rồi dùng chung cache key rỗng với host hợp lệ.

Đặt `map` trong ngữ cảnh `http`, cùng cấp với các `server` block.

### 9.3. Khi nào dùng $proxy_host trong key?

Giữ `$proxy_host` trong key nếu identity cache gắn với upstream service và client host không làm response khác nhau. Ví dụ một API nội bộ có một host public duy nhất hoặc các alias đã được canonicalize trước.

Dùng `$host` hoặc `$cache_host` khi backend chọn tenant/site theo Host client và nhiều host có thể cùng proxy tới một upstream name.

Đừng thay `$proxy_host` bằng `$host` theo thói quen. Hãy xác định backend dùng host nào để chọn nội dung, redirect, tenant và URL tuyệt đối.

### 9.4. Có cần đưa HTTP method vào key?

Nginx proxy cache mặc định chỉ cache các method `GET` và `HEAD`; method khác không được cache nếu không bật thêm qua `proxy_cache_methods`.

Nếu chủ động cache thêm `POST` hoặc method khác:
- Key cần phân biệt method bằng `$request_method`.
- Phải xét request body nếu body làm thay đổi response.
- Phải xác định semantics idempotency và quyền của request.
- Không bật cache POST chung chỉ bằng cách thêm method vào danh sách.

Ví dụ key có method:

~~~nginx
proxy_cache_key "$scheme|$host|$request_method|$request_uri";
~~~

Key này vẫn **không chứa request body**. Hai POST có cùng method/URI nhưng body khác nhau có thể va vào cùng key. Chỉ cache method có body khi có thiết kế canonical request identity đầy đủ và được kiểm thử; trong đa số website/API, giữ cache cho GET/HEAD an toàn hơn.

### 9.5. Phân biệt query parameter với request body

GET thường truyền filter/search qua query string, do đó `$request_uri` có thể phân biệt các request đó. POST thường truyền dữ liệu trong body; `$request_uri` không chứa body.

Không giả định key có `$request_uri` là đủ cho mọi method. Nếu response phụ thuộc body mà body không được biểu diễn trong key, cache collision sẽ xảy ra. Thiết kế thông thường là không cache POST hoặc chuyển thao tác thành resource GET có URI/query identity rõ ràng.

## 10. Cấu hình hoàn chỉnh cho cache theo scheme, host và URI

### 10.1. Khai báo cache zone và upstream

`proxy_cache_path` được khai báo trong ngữ cảnh `http`. Nó xác định nơi lưu file cache và shared memory zone lưu metadata:

~~~nginx
http {
    proxy_cache_path /var/cache/nginx/catalog
        levels=1:2
        keys_zone=CATALOG:100m
        max_size=5g
        inactive=60m
        use_temp_path=off;

    upstream catalog_backend {
        server 10.10.0.20:8080;
        server 10.10.0.21:8080;
    }

    # server blocks được khai báo tại đây
}
~~~

Ý nghĩa các tham số:
- `/var/cache/nginx/catalog`: thư mục cache trên filesystem; Nginx cần quyền đọc/ghi phù hợp.
- `levels=1:2`: chia thư mục con để tránh một thư mục có quá nhiều file.
- `keys_zone=CATALOG:100m`: shared memory zone tên `CATALOG`, chứa metadata của cache.
- `max_size=5g`: giới hạn dung lượng cache trên đĩa theo cơ chế quản lý cache.
- `inactive=60m`: entry không được truy cập trong khoảng này có thể bị loại bỏ.
- `use_temp_path=off`: ghi file tạm trong cùng cây cache thay vì thư mục temp riêng.

`inactive` không phải TTL của mọi response. Thời gian freshness còn phụ thuộc `Cache-Control`, `Expires`, `proxy_cache_valid` và các chỉ thị cache liên quan.

### 10.2. Virtual host cache public theo host

~~~nginx
server {
    listen 443 ssl;
    server_name shop.example.test;

    location / {
        proxy_pass http://catalog_backend;
        proxy_set_header Host $host;

        proxy_cache CATALOG;
        proxy_cache_key "$scheme|$host|$request_uri";
        proxy_cache_valid 200 10m;
        proxy_cache_valid 404 1m;

        add_header X-Cache-Status $upstream_cache_status always;
    }
}
~~~

Cấu hình này:
- Chọn cache zone `CATALOG`.
- Phân biệt scheme, host và URI gốc có query.
- Cache response status 200 trong 10 phút và 404 trong 1 phút theo rule cấu hình.
- Thêm header quan sát trạng thái cache.

`X-Cache-Status` hữu ích trong lab và chẩn đoán; cân nhắc có nên giữ header này ở production public. Cấu hình TLS certificate và default server cần được bổ sung theo môi trường.

### 10.3. Hai virtual host cùng upstream nhưng key riêng

~~~nginx
server {
    listen 443 ssl;
    server_name shop.example.test;

    location / {
        proxy_pass http://shared_app;
        proxy_set_header Host $host;
        proxy_cache CATALOG;
        proxy_cache_key "$scheme|$host|$request_uri";
    }
}

server {
    listen 443 ssl;
    server_name outlet.example.test;

    location / {
        proxy_pass http://shared_app;
        proxy_set_header Host $host;
        proxy_cache CATALOG;
        proxy_cache_key "$scheme|$host|$request_uri";
    }
}
~~~

Hai host cùng proxy tới `shared_app`, nhưng mỗi host có key riêng. Nếu backend không phân biệt host và hai alias thực sự phục vụ cùng representation, có thể dùng canonical host để chia sẻ cache. Quyết định này phải dựa trên hợp đồng nội dung của ứng dụng.

## 11. Kiểm chứng cache key bằng request thực tế

### 11.1. Quan sát MISS và HIT

Giả sử Nginx trả header:

~~~http
X-Cache-Status: MISS
~~~

Gửi cùng request lần thứ hai:

~~~http
X-Cache-Status: HIT
~~~

Có thể kiểm tra bằng curl:

~~~bash
curl -sS -D - -o /dev/null \
  -H 'Host: shop.example.test' \
  'http://127.0.0.1/products?id=42&lang=vi'

curl -sS -D - -o /dev/null \
  -H 'Host: shop.example.test' \
  'http://127.0.0.1/products?id=42&lang=vi'
~~~

Lần đầu thường là `MISS`, lần sau có thể là `HIT` nếu response được phép cache, đã ghi xong, chưa hết hạn và không bị bypass. Một `MISS` không nhất thiết là lỗi; response có thể bị từ chối cache vì header hoặc status.

### 11.2. Ma trận thay đổi từng thành phần

| Lần thử | Scheme | Host | URI/query | Kỳ vọng khi key chứa cả ba |
|---|---|---|---|---|
| A | https | shop.example.test | `/item?id=1` | Entry A |
| B | https | shop.example.test | `/item?id=1` | Có thể HIT A |
| C | http | shop.example.test | `/item?id=1` | Entry khác A |
| D | https | outlet.example.test | `/item?id=1` | Entry khác A |
| E | https | shop.example.test | `/item?id=2` | Entry khác A |
| F | https | shop.example.test | `/item?id=1&lang=vi` | Entry khác A |
| G | https | shop.example.test | `/item?lang=vi&id=1` | URI khác; thường là entry khác |

Ma trận giả định backend cho phép các request và response có thể cache. Nếu HTTP redirect trước location cache, phép thử HTTP sẽ quan sát redirect chứ không phải một cache entry của HTTPS.

### 11.3. Test host với cùng upstream

Có thể gửi cùng path tới hai virtual host bằng cách đặt Host khác nhau:

~~~bash
curl -sS -D - -o /dev/null \
  -H 'Host: shop.example.test' \
  'http://127.0.0.1/products?id=42'

curl -sS -D - -o /dev/null \
  -H 'Host: outlet.example.test' \
  'http://127.0.0.1/products?id=42'
~~~

Nếu backend tạo nội dung khác theo host, hai request không được dùng chung entry. Kiểm tra cả response body hoặc một marker tenant đã biết, không chỉ nhìn `X-Cache-Status`.

### 11.4. Test scheme và TLS termination

Nếu Nginx trực tiếp kết thúc TLS, kiểm thử HTTP và HTTPS riêng. Nếu TLS kết thúc tại load balancer, chạy phép thử qua đúng load balancer và kiểm tra scheme mà Nginx thực sự quan sát được.

Không chỉ kiểm tra biến trong config; cần xác nhận header forwarded do load balancer gửi đã được làm sạch và chỉ nguồn đáng tin cậy mới có thể cung cấp.

### 11.5. Test query string

Thử:
- Thay một query parameter làm response thay đổi.
- Đảo thứ tự hai parameter.
- Bỏ một parameter.
- Gửi parameter lặp.
- Gửi giá trị rỗng và giá trị có ký tự percent-encoded.
- Gửi query tracking đã được đề xuất loại khỏi key.

Đối chiếu response body và cache status. Nếu hai request có nội dung khác nhưng lần thứ hai trả `HIT` từ entry đầu, key đang bỏ sót một chiều representation.

### 11.6. Các trạng thái cache thường gặp

| `$upstream_cache_status` | Ý nghĩa khái quát |
|---|---|
| `MISS` | Không tìm thấy entry phù hợp; Nginx gọi upstream nếu request được phép cache |
| `HIT` | Response được lấy từ cache |
| `BYPASS` | Request bị cấu hình bypass cache read |
| `EXPIRED` | Entry đã hết freshness; Nginx cần lấy response mới hoặc revalidate theo policy |
| `STALE` | Nginx dùng entry cũ theo chính sách stale đã cấu hình |
| `UPDATING` | Nginx đang cập nhật entry; request được phục vụ bằng entry cũ khi cấu hình cho phép |
| `REVALIDATED` | Entry được xác nhận còn hợp lệ qua conditional revalidation |

Đây là trạng thái của proxy cache, không phải HTTP status từ backend. Một request có thể không lưu được response dù đã gọi upstream; hãy kiểm tra response headers, status, bypass/no-cache condition và log backend.

## 12. Cache poisoning và các lỗi thiết kế key

### 12.1. Host không được kiểm soát

Nếu request Host tùy ý được proxy và backend dùng Host để tạo absolute URL, attacker có thể khiến response chứa host do họ chọn được lưu cache. Request tiếp theo có thể nhận redirect/link sai.

Phòng tránh:
- Dùng `server_name` và default server rõ ràng.
- Từ chối host không hợp lệ.
- Dùng host canonical đã allowlist nếu cần.
- Đảm bảo Host forward tới backend thống nhất với host trong key.

### 12.2. Header làm đổi response nhưng không được đưa vào variation

Nếu backend thay đổi response theo `X-Tenant`, `X-Forwarded-Proto` hoặc header locale nhưng không phát `Vary`, cache có thể trả response của tenant/ngôn ngữ/scheme khác.

Phòng tránh:
- Sửa backend phát `Vary` phù hợp khi đó là HTTP representation variation.
- Hoặc đưa một biến đã chuẩn hóa/allowlist vào key.
- Xóa hoặc ghi đè forwarded header từ client không tin cậy.
- Không đưa header bất kỳ vào key mà không hiểu tác động cardinality.

### 12.3. Bỏ query parameter có ý nghĩa

Nếu key chỉ dùng `$uri` hoặc bỏ `page`, `locale`, `currency`, `preview` trong khi backend dùng chúng, các response khác nhau có thể va vào một entry.

Phòng tránh:
- Dùng `$request_uri` khi toàn bộ query string là một phần resource identity.
- Chỉ canonicalize tập parameter đã được chứng minh là không ảnh hưởng response.
- Kiểm thử parameter trùng, thứ tự và encoding.
- Không giả định tracking parameter luôn vô hại.

### 12.4. Cache response cá nhân

Nếu response phụ thuộc cookie hoặc Authorization nhưng cache key không phân biệt user, cache có thể phục vụ dữ liệu cá nhân cho request khác.

Phòng tránh:
- Bypass cache read cho request có auth/session.
- Không lưu response của request có auth/session.
- Tôn trọng `private`, `no-store`, `Set-Cookie`.
- Dùng cache riêng có thiết kế rõ ràng nếu nghiệp vụ thực sự yêu cầu cache dữ liệu cá nhân.

### 12.5. Không đưa mọi thứ vào key

Thêm mọi request header, cookie và biến vào key không phải giải pháp an toàn. Nó tạo ra:
- Cache cardinality rất cao.
- Nhiều object không bao giờ được dùng lại.
- Khó purge/invalidate.
- Khó dự đoán hit ratio.
- Nguy cơ lưu token hoặc dữ liệu nhạy cảm trong cache metadata/log.

Chỉ đưa vào key các chiều thực sự quyết định representation và đã được chuẩn hóa. Những chiều không phù hợp để cache nên dùng bypass/no-cache.

## 13. Chuẩn hóa query string có kiểm soát

### 13.1. Xác định canonical identity trước khi viết map/rewrite

Trước khi loại query parameter, cần trả lời:
1. Backend có đọc parameter đó không?
2. Parameter có làm đổi body, status, redirect hoặc header không?
3. Parameter có ảnh hưởng authorization, experiment, locale hoặc currency không?
4. Parameter có thể xuất hiện nhiều lần không?
5. Backend parse thứ tự/encoding/giá trị rỗng thế nào?
6. Khi cache key bỏ parameter, request gốc vẫn được forward ra sao?

Chỉ khi câu trả lời chứng minh parameter không ảnh hưởng representation mới nên bỏ nó khỏi cache key.

### 13.2. Không dùng $uri để giả vờ canonicalize query

`$uri` bỏ query string hoàn toàn. Nó không phải bản query đã được sắp xếp hoặc lọc. Nếu muốn giữ một số query parameter, phải tạo biến canonical dựa trên parser/logic đã hiểu semantics, hoặc xử lý tại ứng dụng/gateway chuyên trách.

### 13.3. Tracking parameter và URL canonical

Một website có thể nhận URL:

~~~text
/products/42?utm_source=newsletter&id=42
/products/42?utm_source=search&id=42
~~~

Nếu `utm_source` chỉ phục vụ analytics và không ảnh hưởng response, có thể muốn dùng một canonical cache key bỏ tracking parameter. Tuy nhiên, không thể chỉ xóa chuỗi con `utm_source` bằng regex tùy tiện: parameter có thể nằm ở vị trí khác, có giá trị mã hóa hoặc xuất hiện lặp.

Phương án tốt hơn là chuẩn hóa theo danh sách tham số được ứng dụng xác nhận và kiểm thử các trường hợp encoding/duplicate. Nếu chưa có logic canonical an toàn, giữ nguyên `$request_uri` là lựa chọn dễ dự đoán hơn.

## 14. Cache key và thay đổi cấu hình

### 14.1. Đổi key làm thay đổi không gian cache

Khi thay `proxy_cache_key`, Nginx tìm entry theo key mới. Các entry cũ không tự đổi sang key mới; chúng có thể còn trên disk cho đến khi bị loại theo cơ chế quản lý cache hoặc được purge bằng giải pháp tương ứng.

Vì vậy, sau thay đổi key:
- Dự kiến cache cold/miss tăng trong giai đoạn đầu.
- Theo dõi disk usage và inactive entries.
- Có kế hoạch purge nếu cần loại bỏ nội dung cũ.
- Không xóa thủ công cache directory khi Nginx đang sử dụng nếu chưa có quy trình an toàn.

### 14.2. Thay upstream nhưng giữ key

Nếu đổi backend từ `catalog_v1` sang `catalog_v2` nhưng giữ key theo `$host|$request_uri`, cache entry cũ có thể tiếp tục được dùng nếu response còn fresh. Khi backend version làm representation khác, hãy cân nhắc namespace/version component trong key hoặc purge/invalidate cache khi rollout.

Ví dụ:

~~~nginx
proxy_cache_key "catalog-v2|$scheme|$host|$request_uri";
~~~

Namespace version hữu ích khi có thay đổi lớn về schema/representation. Không tăng version tùy tiện vì mỗi lần đổi sẽ tạo không gian cache mới và giảm reuse.

### 14.3. Cache key không thay thế freshness và invalidation

Key trả lời câu hỏi “response thuộc entry nào?”. Freshness trả lời “entry còn được phép dùng không?”. Invalidation trả lời “khi nào entry phải bị loại bỏ vì dữ liệu thay đổi?”.

Một key chính xác vẫn có thể trả dữ liệu cũ nếu TTL quá dài hoặc purge không đúng. Ngược lại, TTL ngắn không sửa được key collision. Hai vấn đề cần được thiết kế riêng.

## 15. Method, body và các chiều request khác

### 15.1. GET và HEAD là hai method mặc định của proxy cache

Nginx proxy cache mặc định chỉ cho phép cache các request method `GET` và `HEAD`. Có thể cấu hình danh sách bằng `proxy_cache_methods`, nhưng việc thêm method không tự làm cache key đầy đủ hơn.

`proxy_cache_convert_head` mặc định bật để xử lý HEAD theo cách tương thích với GET trong cache. Nếu thay đổi hành vi này, cần kiểm tra cách client HEAD/GET dùng chung hoặc tách entry theo yêu cầu ứng dụng.

### 15.2. POST có body không thể chỉ dựa vào URI

Hai request POST có thể cùng:
- Scheme.
- Host.
- URI và query string.
- Method.

Nhưng body khác nhau và backend trả kết quả khác nhau. Vì body không có trong `$request_uri`, key URL thông thường không phân biệt được hai request đó.

Nếu nghiệp vụ cần cache một thao tác có body, phải định nghĩa request identity bao gồm body theo cách an toàn, có giới hạn kích thước và canonicalization. Không nên tự nối body thô vào key trong cấu hình chung. Phần lớn API nên tránh proxy cache POST trừ khi có thiết kế chuyên biệt.

### 15.3. Cookie không phải lúc nào cũng là chiều cache phù hợp

Cookie có thể chứa:
- Session authentication.
- Theme hoặc preference.
- Locale.
- A/B test bucket.
- Tracking identifier.

Nếu cookie chỉ chứa tracking không ảnh hưởng response, đưa toàn bộ cookie vào key sẽ làm cache phân mảnh. Nếu cookie chứa session hoặc quyền, cache public theo URL có thể gây rò rỉ dữ liệu. Nếu cookie làm thay đổi theme/locale, cần variation rõ ràng hoặc bypass phù hợp.

Hãy phân loại cookie theo tác động tới response thay vì đưa nguyên header Cookie vào key.

### 15.4. Header forwarded và client IP

Backend đôi khi thay đổi response theo `X-Forwarded-For`, `X-Real-IP`, GeoIP hoặc device hints. Nếu nội dung thật sự cá nhân hóa theo IP, cache key dùng chung có thể không phù hợp.

Đừng thêm IP vào key một cách máy móc:
- NAT có thể làm nhiều người dùng chung IP.
- IP có thể thay đổi khi client chuyển mạng.
- GeoIP có thể thay đổi hoặc được cập nhật.
- Key theo IP tạo rất nhiều entry.
- Forwarded IP có thể bị giả mạo nếu không giới hạn trusted proxy.

Với response cá nhân hóa theo user/device/location, thường nên bypass cache hoặc cache theo một phân loại công khai đã được chuẩn hóa, chẳng hạn locale hoặc device class có cardinality thấp và được kiểm soát.

## 16. Bài tập thực hành kèm đáp án gợi ý

### Bài 1 — Hai host, một upstream

`shop.example.test` và `outlet.example.test` cùng proxy tới `shared_app`. Backend trả catalog khác theo Host, nhưng key là `$scheme$proxy_host$request_uri`.

**Gợi ý:** Hai host có thể va vào cùng key vì `$proxy_host` giống nhau. Dùng `$host` hoặc canonical host đã allowlist trong key.

### Bài 2 — Scheme sau TLS termination

Browser truy cập HTTPS tới load balancer; load balancer chuyển HTTP tới Nginx. Nginx dùng `$scheme` trong key.

**Gợi ý:** Nginx có thể thấy scheme là HTTP. Cần truyền scheme gốc từ load balancer đáng tin cậy, làm sạch forwarded header từ client và chuẩn hóa biến scheme trước khi dùng.

### Bài 3 — Bỏ query string

Cache key là `$scheme|$host|$uri`. Backend trả kết quả khác cho `?page=1` và `?page=2`.

**Gợi ý:** `$uri` không chứa args nên hai request có cùng key. Dùng `$request_uri` hoặc `$uri$is_args$args`.

### Bài 4 — Query parameter đảo thứ tự

Hai request có `?q=nginx&lang=vi` và `?lang=vi&q=nginx`, backend coi chúng tương đương.

**Gợi ý:** `$request_uri` giữ thứ tự chuỗi, vì vậy có thể tạo hai entry. Muốn chia sẻ cache, canonicalize query bằng logic hiểu duplicate, encoding, giá trị rỗng và semantics của backend.

### Bài 5 — Vary theo ngôn ngữ

Backend trả nội dung tiếng Việt hoặc tiếng Anh theo `Accept-Language`, đồng thời gửi `Vary: Accept-Language`.

**Gợi ý:** Nginx proxy cache xử lý Vary để lưu các representation tương ứng. Không cần tự nối header vào key nếu Vary đúng và không bị bỏ qua.

### Bài 6 — Header tenant không có Vary

Backend dùng `X-Tenant` để chọn dữ liệu nhưng không gửi Vary.

**Gợi ý:** Sửa backend gửi `Vary: X-Tenant` hoặc chuẩn hóa tenant bằng map allowlist và thêm biến đó vào key. Header phải được xác thực; giá trị không hợp lệ cần bị từ chối/bypass.

### Bài 7 — User đã đăng nhập

Request có `Authorization` hoặc cookie session gọi endpoint `/account`. Cache key chỉ gồm scheme/host/URI.

**Gợi ý:** Bypass cache read và ngăn response được lưu bằng cả `proxy_cache_bypass` và `proxy_no_cache`. Tốt nhất tách endpoint riêng tư khỏi cache public nếu không có thiết kế cache riêng.

### Bài 8 — Cache POST

Hai POST cùng URL nhưng body khác nhau. Key có `$request_method` nhưng không chứa body.

**Gợi ý:** Vẫn có collision. Không cache POST chung; nếu bắt buộc, thiết kế identity đầy đủ dựa trên body và semantics ứng dụng.

### Bài 9 — Tracking parameter

`utm_source` không ảnh hưởng response nhưng tạo nhiều cache entry khác nhau.

**Gợi ý:** Có thể canonicalize key để loại bỏ tracking parameter sau khi xác minh backend không dùng nó cho response/redirect/experiment. Không xóa query bằng regex đơn giản nếu chưa xử lý encoding và duplicate.

### Bài 10 — Kiểm chứng key

Một request đầu trả MISS; request thứ hai trả HIT. Sau đó đổi host và query nhưng vẫn nhận HIT.

**Gợi ý:** Xác minh biến thực sự dùng trong key, cache zone có được chia sẻ giữa virtual host không, request có đi vào đúng location không và response body có bị dùng chung sai không. Thử một chiều mỗi lần và ghi nhận status/body.

## 17. Checklist trước khi bật proxy cache

- **Representation:** Những thuộc tính nào làm backend trả nội dung khác nhau?
- **Scheme:** Nginx có trực tiếp terminate TLS không? Nếu TLS ở load balancer, scheme gốc được truyền và tin cậy thế nào?
- **Host:** Backend dùng Host client hay upstream host để chọn site/tenant?
- **Virtual host:** Host lạ có bị default server từ chối không?
- **URI:** Dùng URI gốc `$request_uri` hay URI hiện tại `$uri`? Có rewrite/internal redirect không?
- **Query:** Query string có làm thay đổi response không? Có duplicate, order, encoding hoặc tracking parameter không?
- **Headers:** Backend có variation theo `Accept-Language`, `Accept-Encoding`, tenant hoặc header tùy chỉnh không? `Vary` đã đúng chưa?
- **Cookie/auth:** Request có Authorization/session không? Có cả bypass read và no-cache write không?
- **Method/body:** Chỉ cache GET/HEAD hay có method khác? Nếu body ảnh hưởng response, identity có biểu diễn body không?
- **Key cardinality:** Key có đưa vào biến động không cần thiết, token hoặc cookie toàn bộ không?
- **Cache policy:** Response status, `Cache-Control`, `Expires`, `Set-Cookie`, TTL và freshness đã phù hợp chưa?
- **Observability:** Có `$upstream_cache_status` và log phù hợp để điều tra không?
- **Validation:** Đã test cùng request, host khác, scheme khác, query khác, Vary, auth và rewrite chưa?
- **Change management:** Khi đổi key hoặc backend version, đã dự kiến cold cache, purge và invalidation chưa?

## 18. Tổng kết

1. **Cache key định danh representation có thể tái sử dụng.** Hai request có cùng key phải thật sự có thể nhận cùng response.
2. **Key mặc định của Nginx proxy cache là `$scheme$proxy_host$request_uri`.** Nó gồm scheme, upstream host và URI gốc cùng query string.
3. **`$host`, `$http_host` và `$proxy_host` có ý nghĩa khác nhau.** Dùng host phù hợp với cách virtual host/tenant của backend chọn nội dung.
4. **`$scheme` phản ánh kết nối Nginx đang xử lý.** Nếu TLS kết thúc ở load balancer, scheme quan sát tại Nginx có thể khác scheme bên ngoài.
5. **`$request_uri` giữ path và query gốc; `$uri` là URI hiện tại đã chuẩn hóa và không chứa query.** Chọn biến theo routing và identity của response.
6. **Query order và encoding có thể tạo cache fragmentation.** Canonicalize chỉ khi đã hiểu duplicate, encoding, giá trị rỗng và semantics của backend.
7. **Header variation cần `Vary` hoặc một chiều key đã chuẩn hóa.** Không bỏ qua variation theo locale, tenant, encoding hoặc forwarded header.
8. **Cache key không phải access control.** Request có Authorization/session thường cần bypass đọc và ngăn lưu response cá nhân.
9. **Method/body cần được xem xét riêng.** Key chứa URI không phân biệt body của hai POST khác nhau.
10. **Kiểm chứng bằng request matrix.** Thay từng chiều scheme, host, URI, query, header và auth; so sánh cache status lẫn response body.

Một cache key tốt không phải key dài nhất. Nó là key biểu diễn đúng mọi chiều làm response khác nhau, đồng thời loại bỏ các chiều không cần thiết theo một quy tắc đã được kiểm chứng. Khi thiết kế key cho Nginx, hãy bắt đầu từ cách backend tạo representation, sau đó chọn scheme, host, URI, query và variation phù hợp để cache dùng chung đúng nơi và tách riêng đúng nơi.

**Tài liệu tham khảo chính thức:**

- [Nginx proxy module — proxy_cache_key và cache behavior](https://nginx.org/en/docs/http/ngx_http_proxy_module.html)
- [Nginx proxy module — proxy_cache_path](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_cache_path)
- [Nginx variables — request URI, host and scheme](https://nginx.org/en/docs/varindex.html)
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111)
- [RFC 9110 — HTTP Semantics, Vary and representation metadata](https://www.rfc-editor.org/rfc/rfc9110)
