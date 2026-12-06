# Chuẩn hóa URL và tránh vòng lặp chuyển hướng

Trong kiến trúc Nginx, cùng một tài nguyên có thể được truy cập bằng nhiều URL: `http://www.example.test/products`, `https://example.test/products`, `https://example.test/products/` hoặc một đường dẫn cũ như `/v1/products`. Đưa người dùng về một URL chuẩn giúp liên kết và cache nhất quán, nhưng nếu các thành phần Nginx, CDN, load balancer và backend chuyển hướng không đồng bộ, client có thể bị kẹt trong **vòng lặp redirect**.

Bài học này thuộc phần **URI và rewrite** của module **NETWORK_PROXY_NGINX**. Nội dung tập trung vào hai mục tiêu: **chọn URL chuẩn một cách có chủ đích** và **chứng minh chuỗi chuyển hướng có điểm kết thúc**. Các ví dụ gắn với Nginx làm web server hoặc reverse proxy, virtual host, location, upstream, TLS/HTTPS, cache, WebSocket/gRPC và logging khi cần.

Sau bài học, bạn có thể:

- Phân biệt **chuẩn hóa URI nội bộ** với **chuyển hướng HTTP khiến client gửi request mới**.
- Chọn mã `301`, `302`, `307` hoặc `308` phù hợp với yêu cầu về tính lâu dài và HTTP method.
- Sử dụng `return`, `rewrite`, `last`, `break`, `try_files` và những biến URL quan trọng mà không gây vòng lặp.
- Thiết kế quy tắc domain, HTTPS và dấu gạch chéo cuối đường dẫn có **một đích canonical**.
- Nhận diện vòng lặp giữa Nginx với CDN, TLS terminator hoặc backend; theo dấu redirect bằng `curl` và access/error log.
- Bảo vệ đường dẫn, query string, header Host và các request API khi áp dụng chính sách URL.

## 1. Thế nào là URL chuẩn và vì sao cần định nghĩa trước?

Một URL HTTP(S) có các phần:

~~~text
scheme://authority/path?query#fragment

https://app.example.test:443/catalog/items?page=2#reviews
  |          |          |          |             |
scheme    hostname     port       path         query   fragment
~~~

Trong thực tế, `authority` có thể gồm host và port. `fragment` (phần sau `#`) thường do trình duyệt xử lý ở phía client, **không được gửi trong HTTP request target**, vì vậy Nginx không thể đọc `#reviews` từ một request HTTP thông thường để viết quy tắc rewrite server-side.

Một quy ước URL chuẩn thường cần quyết định:

| Thành phần | Ví dụ chính sách | Lý do |
|---|---|---|
| Scheme | Chỉ dùng `https` cho website công khai | Kết nối được bảo vệ bởi TLS |
| Hostname | Chỉ dùng `app.example.test`, chuyển `www.app.example.test` về tên này | Một tên domain chính cho URL public |
| Port | Không đưa `:443` vào canonical URL HTTPS thông thường | Tránh dạng biểu diễn thừa |
| Path | Giữ `/catalog/items`; chỉ thêm slash ở các route đã định nghĩa | Không làm thay đổi định tuyến ngoài ý muốn |
| Chữ hoa/thường | Không tự ép lowercase mọi path | Path có thể phân biệt chữ hoa/thường |
| Query | Giữ nguyên khi chuyển host/scheme; chỉ sửa query có chủ đích | Tránh mất bộ lọc, callback hoặc chữ ký |
| URL cũ | Chuyển `/v1/catalog` sang route hiện hành có đích cụ thể | Duy trì liên kết cũ mà không tạo hai nguồn nội dung |

Đừng xem “chuẩn hóa” đồng nghĩa biến đổi mọi URL đến dạng ngắn nhất. Ví dụ `/Products` và `/products` có thể là hai route khác nhau của backend. Query `?page=1&sort=name` có thể không tương đương `?sort=name&page=1` khi ứng dụng dùng chữ ký URL hoặc xử lý giá trị lặp. Dấu slash cuối có thể quyết định route hoặc cách trình duyệt giải quyết URL tương đối.

**Nguyên tắc thiết kế:** viết ra một hàm đích mong muốn, chẳng hạn:

~~~text
http://www.app.example.test/docs/x?lang=vi
                  |
                  v
https://app.example.test/docs/x?lang=vi
~~~

Và bảo đảm URL đích **đã đúng chuẩn**: khi client gửi lại URL này, Nginx và backend không chuyển hướng ngược về dạng cũ hoặc sang một dạng chuẩn khác.

## 2. Chuẩn hóa URI nội bộ không phải HTTP redirect

### 2.1. Nginx chuẩn hóa URI để so khớp location

Khi Nginx nhận request, nó phân tích URI và dùng dạng URI đã được xử lý để chọn `location`. Quá trình đó có thể bao gồm giải mã các ký tự percent-encoded phù hợp, xử lý thành phần `.` và `..`, cũng như gộp các dấu `/` liên tiếp nếu `merge_slashes on` (mặc định).

Ví dụ client gửi:

~~~http
GET /docs//guides/../intro.html?lang=vi HTTP/1.1
Host: app.example.test
~~~

URI dùng cho so khớp location có thể được chuẩn hóa thành đường dẫn tương đương `/docs/intro.html`; điều này **không tự tạo status 301/308**. Trình duyệt không nhất thiết đổi URL trên thanh địa chỉ.

Các biến thường cần phân biệt:

| Biến | Ý nghĩa | Điểm cần nhớ |
|---|---|---|
| `$request_uri` | Request URI **gốc** do client gửi, thường gồm query string | Phù hợp khi muốn giữ nguyên path/query gốc trong redirect đơn giản giữa host/scheme |
| `$uri` | URI hiện tại đã chuẩn hóa; có thể đổi sau rewrite/internal redirect | Không bao gồm query string |
| `$args` | Query string **hiện tại** | Có thể thay đổi nếu rewrite cập nhật phần query |
| `$is_args` | `?` khi có query string, hoặc chuỗi rỗng | Dùng để ghép `$uri$is_args$args` khi cần |
| `$scheme` | Scheme mà Nginx thấy ở phía kết nối/request hiện tại | Sau TLS offload phía trước, Nginx phía trong có thể thấy `http` |
| `$host` | Host được Nginx xác định theo request line, Host header và fallback | Không phải allowlist bảo mật; có thể bị client ảnh hưởng |
| `$http_host` | Giá trị header Host nhận được nếu có | Có thể bao gồm port và dữ liệu do client cung cấp |

Với redirect đơn giản sang một hostname cố định, `$request_uri` thường giúp giữ nguyên path và query gốc:

~~~nginx
return 308 https://app.example.test$request_uri;
~~~

Ngược lại, `$uri$is_args$args` biểu diễn URI **đang có hiệu lực**, có thể khác request gốc sau rewrite. Không tự động thay `$request_uri` bằng `$uri` trong quy tắc chuyển host/scheme mà chưa kiểm tra tác động đến encoding và query.

### 2.2. External redirect và internal redirect

Hai luồng xử lý khác nhau:

~~~mermaid
flowchart TD
    A["Client yêu cầu /old"] --> B{"Nginx xử lý quy tắc"}
    B -->|"HTTP redirect"| C["Nginx trả 301/302/307/308 và Location"]
    C --> D["Client gửi request mới tới URL đích"]
    D --> E["Nginx/backend xử lý request tiếp theo"]
    B -->|"Internal redirect"| F["Nginx đổi URI hoặc chuyển named location"]
    F --> G["Tìm lại cấu hình phù hợp và xử lý nội bộ"]
    G --> H["Một HTTP response cuối tới client"]
~~~

- **External redirect:** Nginx gửi response 3xx với header `Location`; client quyết định có đi theo hay không. Có thể thay đổi scheme, hostname, port, path và query. Mỗi bước redirect là một request HTTP mới.
- **Internal redirect:** Nginx xử lý URL khác bên trong request hiện tại, ví dụ `rewrite ... last` hoặc `try_files ... /index.html`. Client không nhận 3xx chỉ vì Nginx đổi URI nội bộ.
- **Rewrite với `break`:** có thể thay URI để tiếp tục xử lý trong location hiện tại mà không tìm lại location theo cách của `last`.

Một request có thể đi qua nhiều lần xử lý nội bộ trước khi nhận response cuối. Vòng lặp internal redirect thường dẫn đến lỗi **500** ở Nginx; vòng lặp 3xx có thể khiến trình duyệt báo “too many redirects” hoặc `curl` vượt giới hạn redirect.

## 3. Chọn mã redirect: 301, 302, 307 hay 308?

| Mã HTTP | Tính chất | Method/body khi client đi theo | Dùng khi |
|---|---|---|---|
| `301 Moved Permanently` | Chuyển vĩnh viễn | Client có lịch sử hành vi đổi POST thành GET trong một số trường hợp | Chuyển đường dẫn cũ cho GET hoặc đổi canonical URL đã ổn định |
| `302 Found` | Chuyển tạm thời | Client có thể đổi POST thành GET theo hành vi phổ biến | Thử nghiệm hoặc chuyển tạm với client web truyền thống |
| `307 Temporary Redirect` | Chuyển tạm thời | Phải giữ method/body theo ngữ nghĩa HTTP nếu tự động theo redirect | API cần giữ PUT/POST khi chuyển tạm |
| `308 Permanent Redirect` | Chuyển vĩnh viễn | Phải giữ method/body theo ngữ nghĩa HTTP nếu tự động theo redirect | Canonical HTTPS/domain lâu dài và có request không chỉ GET |

**Không có gì bảo đảm mọi client đều tự động đi theo redirect.** Một số thư viện HTTP, gRPC client, WebSocket client hoặc công cụ API có chính sách redirect khác nhau. Với POST, PUT hay upload lớn, việc đi theo một 307/308 có thể yêu cầu client phát lại body; phải kiểm thử client thật, đặc biệt khi request body không thể gửi lại.

`301`/`308` là các chuyển hướng có thể được cache và được browser ghi nhớ. Trong lúc kiểm thử chính sách URL, nên thử bằng response tạm trước khi quyết định vĩnh viễn; nếu đã bật 301/308 sai, trình duyệt có thể tiếp tục chuyển hướng theo cache cũ ngay cả khi server được sửa.

## 4. `return` và `rewrite`: dùng công cụ đúng mục đích

### 4.1. `return` cho đích rõ ràng

Đối với chuyển hướng toàn bộ hostname hoặc scheme, `return` thường ngắn và dễ kiểm chứng:

~~~nginx
server {
    listen 80;
    server_name app.example.test www.app.example.test;

    return 308 https://app.example.test$request_uri;
}
~~~

Cấu hình ở đây chỉ nghe **HTTP cổng 80**. Nếu request là `http://www.app.example.test/orders?page=2`, Nginx trả `Location: https://app.example.test/orders?page=2`. Khi request mới tới HTTPS cổng 443, nó phải được phục vụ trực tiếp trong virtual host canonical; không nên lặp quy tắc redirect giống hệt tại nơi đó.

Có thể viết `return 301 ...;` nếu nhu cầu tương thích và method phù hợp, hoặc `return 302 ...;` trong giai đoạn thử nghiệm.

### 4.2. `rewrite` cho thay đổi path theo mẫu regex

Với URL cũ nhiều đường dẫn con:

~~~nginx
location ^~ /legacy/ {
    rewrite ^/legacy/(.*)$ /api/$1 last;
}
~~~

Client gửi `GET /legacy/orders?page=2`. Nginx đổi URI hiện tại thành `/api/orders`, giữ query string trong trường hợp rewrite không chỉ định query mới, rồi nhờ `last` **chọn lại location**; client vẫn có thể chỉ nhìn thấy một response HTTP cuối.

Nếu mục tiêu là thông báo URL mới cho client, dùng redirect:

~~~nginx
location ^~ /legacy/ {
    rewrite ^/legacy/(.*)$ https://app.example.test/api/$1 permanent;
}
~~~

Cờ `permanent` tạo **301**, còn `redirect` tạo **302**. Khi cần mã **308**, `return 308 ...` thường rõ ràng hơn với đích cố định; với đích có nhiều nhánh động, có thể tổ chức cấu hình map/biến một cách kiểm soát rồi dùng `return`.

Nếu rewrite chuyển URI nhưng backend cần nhận đường dẫn sau rewrite, phải xét tương tác với `proxy_pass`: `proxy_pass http://backend;` và `proxy_pass http://backend/;` không luôn truyền cùng URI. Khi rewrite bằng `break` trong một proxy location, phần URI của `proxy_pass` có thể được xử lý khác so với prefix location thông thường. Hãy ghi lại URI ở backend khi thử nghiệm.

### 4.3. Các cờ `last`, `break`, `redirect` và `permanent`

| Cờ | Tác dụng chủ yếu | Tạo HTTP 3xx? |
|---|---|---|
| `last` | Dừng nhóm rewrite hiện tại; tiếp tục bằng **tìm location lại** cho URI mới | Không |
| `break` | Dừng nhóm rewrite hiện tại; tiếp tục trong cấu hình location đang xử lý | Không |
| `redirect` | Gửi redirect tạm, thông thường 302 | Có |
| `permanent` | Gửi redirect vĩnh viễn 301 | Có |

Đừng nhầm `last` với “cuối cùng, không xử lý gì thêm”. Trong Nginx, `last` có thể bắt đầu một lượt xử lý location khác. Đây là một trong các nguồn vòng lặp nội bộ thường gặp.

Một ví dụ thay URI nội bộ chỉ để chọn API handler khác:

~~~nginx
server {
    listen 8080;

    location ^~ /v1/ {
        rewrite ^/v1/(.*)$ /api/$1 last;
    }

    location ^~ /api/ {
        proxy_pass http://127.0.0.1:9000;
    }
}
~~~

Request `/v1/items` đi qua location `/v1/` rồi đến `/api/`. URL trong trình duyệt vẫn là `/v1/items` nếu backend/Nginx không tạo external redirect. Nếu mục tiêu của hệ thống là bỏ hẳn URL `/v1/` khỏi liên kết public, nên cân nhắc external redirect thay vì rewrite nội bộ.

## 5. Quy tắc query string khi chuyển hướng

Query là một phần của URL public và có thể chứa phân trang, tìm kiếm, token hoặc chữ ký.

### 5.1. Đổi host/scheme mà không làm mất query

Sử dụng:

~~~nginx
return 308 https://app.example.test$request_uri;
~~~

Ví dụ `/search?q=nginx&page=2` đi đến `https://app.example.test/search?q=nginx&page=2`.

Nếu vô tình dùng:

~~~nginx
return 308 https://app.example.test$uri;
~~~

thì phần `?q=nginx&page=2` **không được tự thêm vào**, vì `$uri` không chứa query. Khi chủ động cần URI hiện tại cùng query:

~~~nginx
return 308 https://app.example.test$uri$is_args$args;
~~~

Lúc đó cần kiểm tra xem URI đã được Nginx chuẩn hóa hoặc rewrite trước đó hay chưa; nó không nhất thiết giống chuỗi path gốc client gửi.

### 5.2. `rewrite` có quy tắc nối query mặc định

Giả sử:

~~~nginx
location /old-search {
    rewrite ^/old-search$ /search last;
}
~~~

Request `/old-search?q=nginx` chuyển nội bộ sang `/search?q=nginx`. Nếu replacement chỉ chứa path, Nginx giữ các tham số cũ theo quy tắc rewrite.

Khi replacement khai báo query mới, Nginx có thể **nối tham số cũ vào sau tham số mới**:

~~~nginx
rewrite ^/old-search$ /search?source=legacy last;
~~~

Với request `/old-search?q=nginx`, kết quả có thể là `/search?source=legacy&q=nginx`.

Nếu muốn **bỏ query cũ** khi rewrite, thêm dấu hỏi ở cuối replacement để ngăn việc nối các tham số cũ:

~~~nginx
rewrite ^/old-search$ /search? last;
~~~

Không tự động loại bỏ query đối với callback đăng nhập, liên kết đã ký hoặc URL của API: việc đổi/bỏ/sắp xếp tham số có thể làm sai logic của backend.

### 5.3. Tránh tự tái mã hóa path tùy tiện

Các ký tự như `%2F`, `%20`, `+`, chữ Unicode và dấu slash lặp có thể được Nginx và backend xử lý khác nhau. Dùng `$uri` khi bạn **muốn path đã chuẩn hóa**, và dùng `$request_uri` khi bạn **muốn giữ request target gốc** trong chuyển host/scheme thông thường. Với các URL có chữ ký, kiểm thử byte-for-byte path/query mà client thực sự gửi; không suy rằng hai URL “trông giống nhau” là tương đương về chữ ký hoặc định tuyến.

## 6. Chuẩn hóa hostname và HTTPS theo một chiều

Một chính sách dễ kiểm chứng:

1. `http://app.example.test/...` → `https://app.example.test/...`.
2. `http://www.app.example.test/...` → `https://app.example.test/...`.
3. `https://www.app.example.test/...` → `https://app.example.test/...`.
4. `https://app.example.test/...` → **nội dung cuối**, không redirect thêm.
5. Host không mong đợi → **bị từ chối tại default virtual host**, không được phản chiếu vào URL redirect.

### 6.1. Cấu hình mẫu cho cổng 80/443

Ví dụ sau minh họa **các khối `server` đặt trong `http`**. Chứng chỉ `app.crt` cần hợp lệ cho tên canonical và `www` nếu sử dụng cùng tệp chứng chỉ. Khi thực hành, thay đường dẫn/tài nguyên theo hệ thống thật.

~~~nginx
# HTTP: những tên đã cho phép đi thẳng đến URL canonical.
server {
    listen 80;
    server_name app.example.test www.app.example.test;

    return 308 https://app.example.test$request_uri;
}

# HTTP: tên không mong đợi không đi vào website/backend.
server {
    listen 80 default_server;
    server_name _;

    return 444;
}

# HTTPS: alias "www" chỉ làm nhiệm vụ chuyển về canonical.
server {
    listen 443 ssl;
    server_name www.app.example.test;

    ssl_certificate     /etc/nginx/tls/app.crt;
    ssl_certificate_key /etc/nginx/tls/app.key;

    return 308 https://app.example.test$request_uri;
}

# HTTPS: URL chuẩn, trả nội dung hoặc proxy.
server {
    listen 443 ssl;
    server_name app.example.test;

    ssl_certificate     /etc/nginx/tls/app.crt;
    ssl_certificate_key /etc/nginx/tls/app.key;

    location = /health {
        default_type text/plain;
        return 200 "ok\n";
    }

    location /api/ {
        proxy_set_header Host              $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-For   $proxy_add_x_forwarded_for;

        proxy_pass http://127.0.0.1:9000;
    }

    location / {
        root /srv/www/app;
        index index.html;
        try_files $uri $uri/ =404;
    }
}
~~~

**Phải thiết kế thêm HTTPS default server phù hợp với môi trường.** Ở cổng 443, việc chọn chứng chỉ diễn ra trong TLS handshake trước khi có HTTP Host. Nginx hỗ trợ `ssl_reject_handshake on;` ở các phiên bản thích hợp để từ chối SNI không mong đợi tại listener mặc định; nếu không dùng được, phải có chứng chỉ dự phòng và phương án xử lý riêng. Đừng mặc định default HTTP cổng 80 sẽ kiểm soát mọi kết nối HTTPS 443.

Một ví dụ tách rời cho TLS default server khi phiên bản hỗ trợ:

~~~nginx
server {
    listen 443 ssl default_server;
    server_name _;

    ssl_reject_handshake on;
}
~~~

Nếu dùng IPv6, cần cấu hình các `listen [::]:80` và `listen [::]:443 ssl` tương ứng, có default server thích hợp cho từng nhóm listen. Quy tắc này cũng áp dụng khi có nhiều địa chỉ IP trên cùng máy.

### 6.2. Vì sao không nên đặt cùng một redirect trong HTTPS canonical server?

Một cấu hình sai điển hình:

~~~nginx
server {
    listen 443 ssl;
    server_name app.example.test;

    # Sai: request đã là HTTPS vẫn bị chuyển tới chính nó.
    return 308 https://app.example.test$request_uri;
}
~~~

Client yêu cầu `https://app.example.test/orders`. Nginx trả `308 Location: https://app.example.test/orders`, client yêu cầu lại cùng URL và nhận cùng response. Đây là **self-redirect loop**. Dù đây là lỗi dễ nhìn trong ví dụ, nó có thể phát sinh gián tiếp khi một snippet redirect được include cho cả server 80 và 443.

### 6.3. Không redirect Host lạ sang chính Host mà client cung cấp

Tránh quy tắc catch-all:

~~~nginx
server {
    listen 80 default_server;
    return 301 https://$host$request_uri;
}
~~~

`$host` chịu ảnh hưởng của request do client gửi; khi dùng trong `Location` của một default server, URL đích có thể là hostname không được phép. Với một website có tên chuẩn cố định, đưa redirect vào `server_name` được cho phép và hard-code hostname đích như ví dụ trên. Nếu hệ thống multi-tenant cần dynamic host routing, phải dùng allowlist/map đã kiểm tra; không xem mọi Host do client gửi là tenant hợp lệ.

### 6.4. Khi dùng cổng 8080/8443 trong phòng lab

Vì HTTPS trong lab thường lắng nghe `8443`, URL đích phải có port đó:

~~~nginx
server {
    listen 8080;
    server_name app.example.test;
    return 308 https://app.example.test:8443$request_uri;
}
~~~

Nếu redirect về `https://app.example.test$request_uri`, client mặc định dùng cổng 443, không phải 8443. Đừng sửa mã redirect khi vấn đề chỉ là **port đích sai**; kiểm tra `Location` và listener.

## 7. Chuẩn hóa dấu slash cuối mà không tạo hai chiều redirect

Một URL `/docs` và `/docs/` có thể có ngữ nghĩa khác nhau. Quyết định có dùng slash cuối phải dựa trên ứng dụng:

- Với trang dạng thư mục hoặc route tài liệu, có thể chọn `/docs/`.
- Với API resource `/orders/42`, có thể giữ nguyên không có slash cuối.
- Với trang nhiều route, không ép slash trên mọi URI bằng một regex quá rộng, vì có thể ảnh hưởng extension file, API, query và URL đã ký.

### 7.1. Chuyển một đường dẫn cụ thể sang dạng canonical

~~~nginx
server {
    listen 8080;
    server_name app.example.test;

    location = /docs {
        return 308 /docs/;
    }

    location /docs/ {
        root /srv/www;
        index index.html;
    }
}
~~~

Trong Nginx, khi `return` dùng một URI cục bộ bắt đầu bằng `/`, cách tạo header `Location` tuyệt đối/tương đối có thể chịu ảnh hưởng của cấu hình `absolute_redirect`, `server_name_in_redirect` và `port_in_redirect`. Kiểm thử header trả về thay vì mặc định rằng client luôn thấy chính xác chuỗi `/docs/`. Nếu cần canonical hostname/scheme/port bất biến, có thể dùng URL đầy đủ:

~~~nginx
location = /docs {
    return 308 https://app.example.test/docs/;
}
~~~

**Lưu ý:** đường dẫn đến từ client có query như `/docs?lang=vi` phải được thử trực tiếp để bảo đảm quy tắc redirect giữ query như ý. Với `return ... /docs/` chứa URL tĩnh, đừng giả định query sẽ tự được thêm trong mọi trường hợp; một mẫu rõ ràng hơn là:

~~~nginx
location = /docs {
    return 308 https://app.example.test/docs/$is_args$args;
}
~~~

### 7.2. Tránh tự làm mất phân đoạn cuối

Một cách dễ gây lỗi là regex “bất kỳ path nào không có slash cuối thì thêm slash”:

~~~nginx
# Ví dụ CẦN CÂN NHẮC, không nên dùng đại trà cho API/tệp:
rewrite ^(.+[^/])$ $1/ permanent;
~~~

Nó có thể chuyển `/logo.png` thành `/logo.png/`, đổi `/api/orders/42` thành URL backend không nhận, hoặc tạo xung đột khi backend lại bỏ slash.

Thay vào đó, định nghĩa rõ các route cần trailing slash và giữ những route khác như hiện tại. Nếu backend đã tự sở hữu quy tắc slash, Nginx thường nên **chuyển tiếp URI nhất quán** và để backend quyết định, tránh nhiều lớp cùng sửa path.

### 7.3. Redirect slash tự động của Nginx

Trong một số prefix location kết thúc bằng `/` sử dụng `proxy_pass`, `fastcgi_pass` hoặc handler tương tự, Nginx có thể tự trả **301 thêm slash** khi client truy cập đúng path không có slash. Ví dụ location `/api/` có thể làm `/api` thành `/api/` nếu không có exact location ghi đè.

Nếu cần thay đổi hành vi đó, định nghĩa exact location:

~~~nginx
location = /api {
    return 308 /api/;
}

location /api/ {
    proxy_pass http://127.0.0.1:9000;
}
~~~

Hành vi mặc định có thể khác về status so với mã `308` tự đặt. Muốn bảo đảm API hỗ trợ POST/PUT, hãy kiểm thử với phương thức và body thực tế; đừng chỉ thử request GET.

## 8. Những kiểu vòng lặp redirect thường gặp

### 8.1. Vòng lặp tự chuyển đến chính mình

~~~nginx
location / {
    return 301 https://app.example.test$request_uri;
}
~~~

Nếu location này phục vụ ngay tại `https://app.example.test`, mỗi request đã đúng chuẩn vẫn nhận 301. Cách sửa là đặt quy tắc chuyển HTTPS ở **HTTP listener** hoặc một virtual host alias, và để HTTPS canonical phục vụ nội dung.

### 8.2. Hai quy tắc chuyển qua lại

~~~text
Nginx: /docs     -> /docs/
Backend: /docs/  -> /docs
Nginx: /docs     -> /docs/
...
~~~

Nguyên nhân thường là Nginx và backend áp dụng hai tiêu chuẩn path khác nhau. Cần chọn **một chủ sở hữu** của canonicalization hoặc đồng bộ quy tắc để mọi tầng cùng hướng đến một đích. Không thể sửa triệt để bằng cách chỉ tăng giới hạn redirect của client.

### 8.3. HTTP/HTTPS qua CDN hoặc load balancer

Đây là lỗi đặc biệt thường gặp khi Nginx đứng **sau TLS terminator**:

~~~mermaid
sequenceDiagram
    participant C as Browser
    participant L as TLS terminator / Load balancer
    participant N as Nginx origin HTTP
    C->>L: GET https://app.example.test/
    L->>N: GET http://origin/ (HTTP nội bộ)
    N-->>L: 308 Location: https://app.example.test/
    L-->>C: 308 Location: https://app.example.test/
    C->>L: GET https://app.example.test/ (lặp)
~~~

Client luôn dùng HTTPS, nhưng Nginx phía sau nhìn kết nối từ load balancer bằng HTTP nên `$scheme` tại Nginx là `http`. Nếu Nginx redirect **mọi request nó thấy qua HTTP** sang URL public HTTPS, request mới của client quay lại load balancer, rồi lại đến Nginx qua HTTP nội bộ và nhận redirect giống hệt.

Giải pháp phụ thuộc kiến trúc:

1. **Ưu tiên một nơi chịu trách nhiệm HTTPS redirect.** Nếu load balancer nhận HTTP/HTTPS public và đã redirect HTTP→HTTPS, cấu hình Nginx origin chỉ nhận HTTP tin cậy từ load balancer và **phục vụ request đã được chuẩn hóa** thay vì redirect tiếp theo `$scheme` nội bộ.
2. Đảm bảo backend biết scheme công khai qua header do **proxy tin cậy** thiết lập, ví dụ `X-Forwarded-Proto: https`, nếu backend cần tạo URL và kiểm tra HTTPS.
3. Nếu origin thật sự phải tự quyết định redirect, cần thiết kế cơ chế nhận biết scheme public từ **nguồn proxy được giới hạn và đáng tin**. Không tin mọi `X-Forwarded-Proto` do client Internet tùy ý gửi vào, vì có thể bị giả mạo.
4. Kiểm tra riêng đường đi khi request **bỏ qua load balancer** (nếu đường đó tồn tại); tránh để một đường HTTP công khai không được bảo vệ chỉ vì origin tin forwarded header.

Ví dụ khi Nginx là **edge TLS terminator** và proxy đến backend HTTP:

~~~nginx
server {
    listen 443 ssl;
    server_name app.example.test;

    ssl_certificate     /etc/nginx/tls/app.crt;
    ssl_certificate_key /etc/nginx/tls/app.key;

    location / {
        proxy_set_header Host              $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-For   $proxy_add_x_forwarded_for;

        proxy_pass http://127.0.0.1:9000;
    }
}
~~~

Ở **edge HTTPS** này, `$scheme` là `https`, nên backend có thể dùng forwarded proto hợp lệ khi chỉ tin edge proxy đó. Nếu backend cứ chuyển đến HTTPS bất chấp header và nhận lại request HTTP nội bộ, vẫn có thể tạo vòng lặp. Cần kiểm tra cấu hình HTTPS enforcement của backend.

### 8.4. Vòng lặp từ hai hostname

~~~text
https://www.app.example.test/x
  -> https://app.example.test/x
  -> https://www.app.example.test/x
  -> ...
~~~

Nginx redirect www→non-www nhưng backend redirect non-www→www. Chọn một hostname canonical, cập nhật cả Nginx lẫn thiết lập domain của ứng dụng, và kiểm tra callback URL, cookie domain, cấu hình reverse proxy và các nguồn phát sinh `Location`.

### 8.5. Lặp do xử lý path bên trong Nginx

Một vòng lặp không cần client nhận nhiều mã 3xx:

~~~nginx
location /old/ {
    rewrite ^/old/(.*)$ /old/$1 last;
}
~~~

URI sau rewrite vẫn thuộc cùng location và khớp cùng regex, dẫn đến việc Nginx liên tục đổi/xử lý lại URI cho đến khi chạm giới hạn. Nginx có giới hạn số lần thay đổi URI trong quá trình rewrite (thường được mô tả là 10 lần), và có thể trả 500 với thông báo **rewrite or internal redirection cycle**.

Sửa bằng cách đưa URI đích ra khỏi phạm vi rule cũ:

~~~nginx
location /old/ {
    rewrite ^/old/(.*)$ /new/$1 last;
}

location /new/ {
    proxy_pass http://127.0.0.1:9000;
}
~~~

Ví dụ này giả định backend phục vụ `/new/...`. Điều quan trọng là `/new/...` không kích hoạt lại rule `/old/`.

## 9. Internal redirect loop với `try_files`, `index` và `error_page`

### 9.1. SPA fallback khi `index.html` không tồn tại

Cấu hình SPA phổ biến:

~~~nginx
location / {
    root /srv/www/app;
    try_files $uri $uri/ /index.html;
}
~~~

Nếu file `/srv/www/app/index.html` tồn tại, những route frontend như `/dashboard` có thể được chuyển nội bộ tới HTML entry point. Nhưng nếu file `index.html` bị thiếu, fallback `/index.html` cũng đi lại vào `location /` rồi tiếp tục fallback tới chính nó. Nginx có thể trả 500 do internal redirection cycle.

Một phương án giúp phát hiện thiếu file rõ ràng:

~~~nginx
server {
    listen 8080;
    root /srv/www/app;

    location = /index.html {
        try_files /index.html =404;
    }

    location / {
        try_files $uri $uri/ /index.html;
    }
}
~~~

Khi `index.html` không tồn tại, exact location trả 404 thay vì tạo redirect nội bộ lặp vô hạn. Khi file tồn tại, Nginx phục vụ file như bình thường. Đồng thời kiểm tra quyền đọc của worker và cách deploy tạo file.

### 9.2. `error_page` trỏ vào chính một đường lỗi

Một cấu hình như:

~~~nginx
error_page 404 /notfound.html;
~~~

có thể gây vấn đề nếu `/notfound.html` không tồn tại và khi xử lý nó, Nginx lại áp dụng điều kiện dẫn tới 404 hoặc cơ chế redirect tương tự. Phải bảo đảm đích xử lý lỗi **thực sự tồn tại** hoặc có fallback kết thúc rõ ràng. Nếu muốn một handler riêng, dùng named location hoặc exact location được thiết kế để trả kết quả dứt điểm; thử cả trường hợp file trang lỗi bị xóa.

### 9.3. Vòng lặp internal khác vòng lặp HTTP 3xx

| Dấu hiệu | Vòng lặp external redirect | Vòng lặp internal redirect |
|---|---|---|
| Client thấy | Nhiều response 301/302/307/308 và `Location` thay đổi hoặc lặp | Thường chỉ một response cuối, có thể là 500 |
| Số request đến server | Nhiều request mới nếu client đi theo redirect | Một request có thể đi qua nhiều bước nội bộ |
| Công cụ điều tra | `curl -L -v`, header `Location`, log từng request | Error log, `rewrite_log`, `$uri`/`$request_uri`, cấu hình `try_files`/`error_page` |
| Cách sửa | Đồng bộ URL canonical giữa các tầng | Bảo đảm mọi internal redirect có nhánh kết thúc, không viết lại vào cùng rule |

Đừng tăng hoặc vô hiệu hóa giới hạn nhằm che vòng lặp. Hãy xác định nhánh nào đưa request trở lại trạng thái trước đó.

## 10. Redirect và reverse proxy: tránh mất URI, Host và scheme

Khi Nginx proxy về upstream, có ba lớp có thể tác động URL:

- **Client** gửi URL public và có thể đi theo 3xx.
- **Nginx** chọn `server`/`location`, có thể rewrite hoặc redirect, rồi chuyển request vào backend.
- **Backend** có thể tự tạo `Location` cho đăng nhập, slash, domain hoặc HTTP→HTTPS.

Do vậy, một vòng lặp có thể chỉ xuất hiện khi backend được gọi: Nginx không trả 3xx ở cấu hình của nó, nhưng backend trả `Location` ngược về URL mà Nginx/edge sẽ chuyển lại.

### 10.1. Kiểm soát Host và scheme backend nhìn thấy

Ví dụ reverse proxy trên HTTPS canonical:

~~~nginx
location / {
    proxy_http_version 1.1;
    proxy_set_header Host              $host;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_set_header X-Forwarded-Host  $host;
    proxy_set_header X-Forwarded-For   $proxy_add_x_forwarded_for;

    proxy_pass http://127.0.0.1:9000;
}
~~~

Ứng dụng phải có cấu hình **trusted proxies** phù hợp. Nếu nó không tin đúng proxy, nó có thể luôn nghĩ request đến qua HTTP và tạo redirect HTTPS liên tục. Nếu nó tin **mọi** forwarded header từ Internet, client có thể giả mạo host/scheme và gây lỗi URL hoặc mở redirect. Một cấu hình đúng phải giới hạn nguồn proxy, dùng domain allowlist tại ứng dụng và đặt header nhất quán qua toàn bộ chuỗi.

### 10.2. Phân biệt URL client với URI backend

Trong prefix location thông thường:

~~~nginx
location /api/ {
    proxy_pass http://127.0.0.1:9000;
}
~~~

URL `/api/orders?page=2` thường được chuyển đến backend với path `/api/orders?page=2` nếu không có rewrite ảnh hưởng URI.

Nếu dùng:

~~~nginx
location /api/ {
    proxy_pass http://127.0.0.1:9000/;
}
~~~

thì với prefix location, phần `/api/` có thể được thay bằng `/`, khiến backend nhận `/orders?page=2`. Nếu backend lại redirect từ `/orders` sang `/api/orders`, có thể xuất hiện redirect không mong muốn. Khi kết hợp `rewrite ... break` hoặc regex/named location, quy tắc thay URI của `proxy_pass` cần được đọc kỹ; không áp dụng công thức đơn giản cho mọi ngữ cảnh.

### 10.3. `proxy_redirect` có thể sửa Location từ backend

Nginx có directive `proxy_redirect` để điều chỉnh header `Location` (và một số header redirect liên quan) từ backend. Ví dụ ứng dụng trả Location dựa trên hostname nội bộ, có thể cấu hình ánh xạ nó sang hostname public trong những tình huống phù hợp.

Tuy vậy, sửa `Location` ở Nginx là một **phép biến đổi bổ sung**; nếu đồng thời backend và edge có quy tắc canonical khác nhau, nó có thể khiến chuỗi redirect khó hiểu hơn. Nên ưu tiên cấu hình backend biết URL public đúng, sau đó chỉ dùng `proxy_redirect` khi có lý do cụ thể và kiểm tra từng response thực.

## 11. WebSocket, gRPC, cache và kiểm soát truy cập khi chuẩn hóa URL

### 11.1. WebSocket và gRPC không phải mọi client đều theo redirect

WebSocket thường bắt đầu bằng HTTP request nâng cấp kết nối; client dùng `ws://` hoặc `wss://`. Một 301/308 trả trước bước nâng cấp có thể được một số client xử lý khác nhau, và một số thư viện không tự đi theo redirect. Với WebSocket public, nên cung cấp **endpoint canonical `wss://`** ngay trong cấu hình client, rồi cấu hình `proxy_set_header Upgrade` và `Connection` phù hợp ở location proxy.

gRPC thường dùng HTTP/2 với phương thức POST và các quy tắc riêng của client. Không mặc định gRPC client sẽ đi theo 301/302/308 và gửi lại body đúng cách. Cần cấu hình authority/TLS endpoint và `grpc_pass` đúng ngay từ đầu; nếu thay endpoint công khai, lập kế hoạch tương thích và kiểm thử SDK thật.

### 11.2. Cache có thể lưu redirect

Response 301/308 có thể được browser hoặc intermediary cache ghi nhớ. Với `proxy_cache`, Nginx cũng có thể được cấu hình cache các phản hồi redirect từ upstream khi phù hợp. Một redirect sai được cache có thể tiếp tục xuất hiện sau khi backend đã sửa, tùy cache key/TTL và chính sách cache.

Khi chẩn đoán, nên kiểm tra theo ba góc:

1. Đích `Location` do backend phát sinh hay do Nginx `return`/`rewrite`?
2. Có tầng browser/CDN/proxy cache giữ redirect cũ không?
3. URL mới có quay về cùng endpoint hoặc được canonicalize lần thứ hai ở nơi khác không?

Khi thay đổi canonical URL lâu dài, tránh bật cache quá sớm và phải có phương án vô hiệu hóa cache khi cần.

### 11.3. Access control và rate limit diễn ra theo đường đi thực tế

Một request được redirect ra client sẽ tạo **request mới**. Quy tắc `limit_req`, `auth_request`, `allow`/`deny`, cache và logging của request tiếp theo áp dụng theo virtual host/location được chọn cho request mới. Internal redirect cũng có thể thay đổi location có hiệu lực.

Nếu một đường dẫn riêng tư chuyển sang đường dẫn công khai hoặc ngược lại, phải bảo đảm **mọi đường đi tới tài nguyên nhạy cảm** đều áp dụng kiểm soát phù hợp. Không xem một rule canonicalization như cơ chế xác thực.

## 12. Chẩn đoán vòng lặp bằng curl, log và mô hình đường đi

### 12.1. Kiểm tra cú pháp, cấu hình đã nạp và listener

~~~bash
sudo nginx -t
sudo nginx -T
~~~

`nginx -t` xác minh cú pháp và một số tài nguyên khởi tạo, trong khi `nginx -T` cho thấy các tệp include đã nạp và giúp tìm nhiều rule `return`/`rewrite` cùng tác động lên một URL. Lệnh thứ hai có thể hiển thị dữ liệu nhạy cảm đang nằm trong cấu hình; chỉ chia sẻ bản đã kiểm tra.

Sau khi cấu hình hợp lệ, dùng cơ chế reload đúng cho môi trường, ví dụ `sudo systemctl reload nginx` nếu service đang do systemd quản lý. Một lần reload thành công không bảo đảm logic redirect không vòng lặp, nên cần test chức năng ngay sau đó.

### 12.2. Đọc một response trước khi cho curl đi theo redirect

~~~bash
curl -v -o /dev/null \
  'http://app.example.test/docs?lang=vi'
~~~

Quan sát status và `Location`. Nếu redirect hợp lệ, tiếp tục theo chuỗi với giới hạn:

~~~bash
curl -sS -L -D - -o /dev/null \
  --max-redirs 10 \
  'http://app.example.test/docs?lang=vi'
~~~

Lệnh in các nhóm response header của những bước đã đi qua. `--max-redirs 10` giúp dừng quá trình khi chuỗi không hội tụ; không phải cách sửa lỗi server. Có thể thêm `-v` khi muốn thấy request/connection chi tiết. Lưu ý `curl -I` gửi HEAD, đôi khi backend phản ứng khác GET; với lỗi chỉ xảy ra ở POST hoặc upload, thử đúng method và body bằng một request an toàn trong môi trường thử nghiệm.

Trong lab, có thể ép DNS mà vẫn giữ Host và SNI đúng:

~~~bash
curl -v \
  --resolve app.example.test:8080:127.0.0.1 \
  --resolve app.example.test:8443:127.0.0.1 \
  'http://app.example.test:8080/docs'
~~~

Để kiểm tra chuỗi tự đi sang HTTPS lab port 8443, phải cấu hình URL `Location` về `:8443` và dùng `-L` phù hợp. Khi HTTPS chứng chỉ phát hành bởi CA thử nghiệm, thêm `--cacert /path/to/test-ca.pem`; `-k` chỉ nên dùng tạm để bỏ xác minh chứng chỉ khi đang cô lập lỗi routing. Lỗi TLS certificate khác với redirect loop.

### 12.3. Log đủ thông tin để tìm nơi phát sinh redirect

Định nghĩa tại `http`:

~~~nginx
log_format url_trace
    'remote=$remote_addr host="$host" scheme="$scheme" '
    'request="$request" original="$request_uri" uri="$uri" '
    'status=$status location="$sent_http_location" '
    'upstream="$upstream_addr" upstream_status="$upstream_status" '
    'request_time=$request_time';
~~~

Áp dụng trong server tương ứng:

~~~nginx
access_log /var/log/nginx/url-trace.log url_trace;
~~~

Ý nghĩa:

| Trường | Dùng để kiểm tra |
|---|---|
| `$request_uri` | Path và query mà client đã gửi lúc bắt đầu request |
| `$uri` | URI hiện tại khi được ghi log, có thể thay đổi bởi internal redirect |
| `$scheme`, `$host` | Scheme/host từ góc nhìn Nginx ở request đó |
| `$status` | Status cuối cùng, bao gồm 301/308 hoặc lỗi 500 |
| `$sent_http_location` | Header `Location` Nginx gửi đến client nếu có |
| `$upstream_addr` | Request có đi đến backend không |
| `$upstream_status` | Status từ upstream, giúp phân biệt redirect từ backend với redirect do Nginx phát sinh |
| `$request_time` | Thời gian xử lý request tại Nginx |

Nếu `status=308` mà `upstream_addr=-`, nhiều khả năng Nginx trả redirect trước khi gọi backend. Nếu `status=302` và `upstream_status=302`, nên xem backend sinh `Location` nào và Nginx có chỉnh bằng `proxy_redirect` hay không. Log không phải lúc nào cũng cho biết chính xác tệp directive phát sinh redirect; cần kết hợp với cấu hình đầy đủ.

Để xem các rewrite cụ thể, có thể tạm bật trong môi trường kiểm thử:

~~~nginx
rewrite_log on;
error_log /var/log/nginx/error.log notice;
~~~

`rewrite_log on` giúp ghi thông tin về hoạt động rewrite ở mức notice. Khi điều tra internal redirect cycle, error log có thể chứa thông báo về vòng lặp và URI đang bị xử lý. Sau khi chẩn đoán, điều chỉnh mức log phù hợp để tránh quá nhiều dữ liệu.

**Quyền riêng tư của log:** URL và query string có thể chứa token truy cập, mã xác nhận hoặc dữ liệu nhạy cảm. Khi triển khai thật, cần có chính sách lọc/bảo vệ log, hạn chế quyền đọc và không ghi đầy đủ query nếu không cần cho mục đích vận hành.

### 12.4. Ma trận thử nghiệm trước khi bật 301/308 vĩnh viễn

Với chính sách ở phần 6, hãy lập bảng:

| Request ban đầu | Kết quả mong muốn | Điều cần xác nhận |
|---|---|---|
| `http://app.example.test/a?x=1` | Redirect một lần đến `https://app.example.test/a?x=1` | Scheme đổi, path/query được giữ |
| `http://www.app.example.test/a?x=1` | Redirect một lần đến canonical host và HTTPS | Không đi qua nhiều tầng đổi host liên tiếp |
| `https://www.app.example.test/a` | Redirect về `https://app.example.test/a` | Chứng chỉ hợp lệ trước HTTP redirect |
| `https://app.example.test/a` | Nội dung hoặc status cuối, **không redirect đến chính URL đó** | Không self-loop |
| Host không mong đợi | Bị từ chối tại default virtual host | Không phản chiếu Host vào `Location` |
| `/docs` và `/docs/` | Một dạng chuẩn đã chọn | Không ping-pong |
| `/api/orders` với POST | Giữ method và body khi thật sự cần redirect | Client/SDK có hỗ trợ 307/308 |
| WebSocket `wss://...` | Bắt tay upgrade tại endpoint đúng | Không bị client mắc redirect trước upgrade |
| gRPC HTTPS/HTTP2 | Kết nối endpoint canonical trực tiếp | Không phụ thuộc 301/308 |

Mỗi dòng cần kiểm tra **đích cuối**, không chỉ status của bước đầu tiên. Nếu số bước lớn hơn thiết kế, hãy tìm nguyên nhân ngay trước khi quyết định đặt redirect vĩnh viễn.

## 13. Mẫu xử lý lỗi và nguyên tắc thiết kế dễ kiểm chứng

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Browser báo quá nhiều redirect | Hai hoặc nhiều tầng chuyển URL qua lại | Ghi toàn bộ chuỗi `Location`; chọn canonical owner |
| `curl -L` chạm `--max-redirs` | Redirect cycle hoặc chuỗi quá dài | Đọc header từng bước; tìm URL lặp |
| HTTPS public lặp về chính HTTPS | TLS offload: Nginx origin thấy `$scheme=http` | Chuyển HTTP→HTTPS ở edge, cấu hình forwarded proto tin cậy |
| 301/308 vẫn xảy ra sau khi sửa server | Browser hoặc CDN cache redirect cũ | Thử client sạch, kiểm tra cache policy, xử lý invalidation |
| Backend redirect non-www → www, Nginx làm ngược lại | Hai nơi chọn canonical host khác nhau | Thống nhất domain trong Nginx và backend |
| `/docs` ↔ `/docs/` | Hai quy tắc dấu slash đối nghịch | Giao quyền canonicalize path cho một tầng |
| 500 và log báo internal redirection cycle | `rewrite last`/`try_files`/`error_page` lặp nội bộ | Sửa target hoặc thêm nhánh kết thúc rõ ràng |
| URL mất query | Dùng `$uri` thay `$request_uri` hoặc quên nối `$is_args$args` | Xác định cần URI gốc hay URI hiện tại |
| Đường dẫn backend thay đổi bất ngờ | `proxy_pass` có URI hoặc rewrite trước proxy | Ghi URI thực backend nhận; kiểm tra dấu `/` |
| Phản hồi 301 đến hostname lạ | Default server redirect với `$host`/`$http_host` | Giới hạn hostname và dùng canonical host cố định |
| POST sau redirect thành GET | Client xử lý 301/302 theo lịch sử | Dùng 307/308 khi thích hợp và kiểm thử client |
| API/WebSocket/gRPC không theo redirect | SDK/giao thức không hỗ trợ redirect như browser | Cấu hình endpoint canonical trực tiếp |

Trong code review, có thể tự hỏi:

1. Quy tắc này chạy ở **HTTP listener**, HTTPS listener, location nào, hay ở backend?
2. Nó trả **3xx cho client** hay chỉ làm **internal rewrite**?
3. Request tới URL đích có chắc chắn không khớp lại **cùng một quy tắc**?
4. Quy tắc có làm thay **Host, scheme, port, path, query, HTTP method hoặc body** ngoài ý định không?
5. Có CDN, load balancer, application framework hoặc cache nào áp dụng quy tắc ngược lại không?
6. Có thể kiểm tra đích cuối bằng một lệnh `curl` và một tập log xác định được không?

Nếu trả lời được sáu câu hỏi này cho mỗi redirect quan trọng, khả năng phát hiện vòng lặp và mất dữ liệu URL tăng đáng kể trước khi triển khai.

## 14. Bài tập thực hành và tự kiểm tra

**Bài 1 — Chuỗi canonical:** Viết chính sách cho `http://www.app.example.test/a?lang=vi`, `https://www.app.example.test/a?lang=vi` và `https://app.example.test/a?lang=vi` sao cho mọi đường dẫn kết thúc tại **một URL canonical**. Nêu rõ listener nào trả 308 và listener nào trả nội dung.

**Bài 2 — Phân biệt biến URL:** Dự đoán sự khác nhau giữa `return 308 https://app.example.test$uri;` và `return 308 https://app.example.test$request_uri;` khi client gửi `/search?q=nginx&page=2`.

**Bài 3 — Giữ và bỏ query:** Viết ba quy tắc nội bộ cho `/old-search?q=x` để: giữ query; thêm `source=legacy`; và bỏ query cũ. Kiểm tra trên một Nginx thử nghiệm bằng log `$uri`/`$args`.

**Bài 4 — Cờ rewrite:** Giải thích vì sao `rewrite ^/v1/(.*)$ /v2/$1 last;` có thể đi vào location `/v2/`, còn `break` không tự làm như vậy. Cho ví dụ một trường hợp `last` dẫn đến internal redirect cycle.

**Bài 5 — Loop qua TLS terminator:** Browser dùng HTTPS, load balancer gửi HTTP đến Nginx origin; origin luôn trả `308 https://app.example.test$request_uri;`. Hãy vẽ ít nhất hai vòng request và đề xuất cách giữ trách nhiệm redirect ở đúng tầng.

**Bài 6 — Trailing slash:** Backend redirect `/docs/` về `/docs`, Nginx lại redirect `/docs` về `/docs/`. Chỉ ra thay đổi nào ở một bên giúp chuỗi kết thúc, và vì sao không nên áp dụng regex thêm slash cho mọi file/API.

**Bài 7 — SPA internal loop:** Với `try_files $uri $uri/ /index.html;` và `index.html` bị thiếu, giải thích vì sao có thể xuất hiện 500. Tạo exact location để trả 404 rõ ràng.

**Bài 8 — Proxy URL:** Với `location /api/`, so sánh `proxy_pass http://backend;` và `proxy_pass http://backend/;`. Hãy kiểm tra URI backend thực nhận của `/api/orders?page=2` và các redirect có thể xảy ra nếu backend đòi path khác.

**Bài 9 — Host không tin cậy:** Vì sao không nên dùng `return 301 https://$http_host$request_uri;` trong default server? Viết lại bằng hostname canonical cố định và một catch-all từ chối host lạ.

**Bài 10 — Client API:** Nếu client POST đến route cũ, giữa 301/302/307/308 nên chọn cách nào khi cần giữ method và body? Nêu thêm lý do client có thể vẫn không tự theo redirect.

**Bài 11 — Chẩn đoán thật:** Giả sử `curl -L` đi qua bốn bước gồm 308 từ Nginx, 302 từ backend, 301 từ CDN và 308 về URL ban đầu. Hãy dùng log `$sent_http_location`, `$upstream_status` và `curl -v` để phân loại nơi phát sinh từng bước rồi thiết kế lại một đích canonical.

**Bài 12 — Mở rộng:** Một website phục vụ tệp tĩnh, API, WebSocket và gRPC trên cùng Nginx. Hãy nêu endpoint nào có thể chấp nhận redirect khi đổi hostname và endpoint nào nên yêu cầu client kết nối trực tiếp URL đích; giải thích khác biệt theo HTTP method và giao thức.

Khi thực hành, lập bảng **URL ban đầu → từng status/Location → URL cuối**, kèm **Host/SNI**, **scheme mà mỗi tầng nhìn thấy**, **backend đã gọi** và **mã lỗi** nếu có. Chỉ đánh dấu một quy tắc canonical hóa là đúng khi đích cuối phục vụ nội dung như mong muốn và request đến đích không bị chuyển hướng lần nữa.
