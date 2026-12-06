# Tách cấu hình bằng include và tổ chức tệp theo chức năng

Khi Nginx mới phục vụ một website, toàn bộ cấu hình có thể nằm trong một tệp `nginx.conf`. Nhưng khi hệ thống có nhiều virtual host, backend, quy tắc TLS, giới hạn lưu lượng, cache và WebSocket, việc đặt mọi directive vào một tệp dài khiến khó kiểm tra phạm vi tác động, dễ sao chép cấu hình không đồng nhất và khó triển khai thay đổi an toàn.

Trong module **NETWORK_PROXY_NGINX**, bài này hướng dẫn cách dùng **`include`** để chia cấu hình Nginx thành các tệp theo **vai trò và ngữ cảnh**. Mục tiêu là tạo được một cấu trúc phù hợp cho cả web server lẫn reverse proxy: quản lý `server`/`location`, `upstream` cân bằng tải, thiết lập TLS/HTTPS, cache, WebSocket/gRPC, kiểm soát truy cập, giới hạn lưu lượng và logging mà vẫn hiểu Nginx đọc và áp dụng các cấu hình đó ra sao.

Sau bài học, bạn cần có khả năng:

- Giải thích chính xác cách `include` đưa các directive từ tệp khác vào cấu hình đang được phân tích.
- Chọn vị trí phù hợp cho `http`, `server`, `location`, `upstream`, `map` và các snippet dùng lại.
- Xây dựng một bộ cấu hình nhiều tệp hoàn chỉnh và xác minh bằng `nginx -t`, `nginx -T`.
- Phát hiện các lỗi do sai ngữ cảnh, include trùng, trùng directive, thứ tự lựa chọn location và quy tắc kế thừa.
- Triển khai thay đổi cấu hình với bước kiểm tra cú pháp, reload và thử nghiệm đường đi request.

## 1. `include` hoạt động như thế nào?

### 1.1. Nginx phân tích một cây cấu hình, dù có nhiều tệp

Tệp chính thường là `/etc/nginx/nginx.conf`. Các dòng `include` yêu cầu Nginx đọc thêm nội dung từ những tệp phù hợp **ngay tại vị trí include** trong quá trình phân tích cấu hình.

Ví dụ:

~~~nginx
http {
    include /etc/nginx/conf.d/*.conf;
}
~~~

Nếu `/etc/nginx/conf.d/site-a.conf` có nội dung:

~~~nginx
server {
    listen 8080;
    server_name a.example.test;
}
~~~

thì kết quả về mặt **phạm vi** tương đương việc đặt trực tiếp khối `server { ... }` ấy bên trong `http { ... }`.

~~~mermaid
flowchart TD
    A["nginx.conf"] --> B["main context"]
    B --> C["events { ... }"]
    B --> D["http { ... }"]
    D --> E["include http.d/*.conf"]
    D --> F["include sites-enabled/*.conf"]
    E --> G["map, upstream, zone, log_format"]
    F --> H["server: app.example.test"]
    F --> I["server: api.example.test"]
    H --> J["location /api/"]
    J --> K["include snippets/proxy-common.conf"]
~~~

`include` không tạo module riêng, tiến trình riêng hay vùng tên riêng cho các biến. Nó cũng không có cơ chế tham số, vòng lặp hoặc điều kiện giống một template engine. Những directive sau khi được đọc vẫn chịu **quy tắc ngữ cảnh, kế thừa và trùng lặp** của Nginx.

### 1.2. Cú pháp và đường dẫn

Có thể chỉ định tệp cụ thể:

~~~nginx
include /etc/nginx/snippets/proxy-common.conf;
~~~

hoặc dùng mẫu glob:

~~~nginx
include /etc/nginx/sites-enabled/*.conf;
~~~

Mẫu `*.conf` lấy các tên tệp phù hợp trong thư mục đó. Nó không có nghĩa tự động duyệt đệ quy mọi thư mục con. Mỗi tệp khớp sẽ được phân tích như một phần của cấu hình.

Những điểm cần nhớ:

| Cách viết | Ý nghĩa thực tế |
|---|---|
| `include /etc/nginx/snippets/proxy-common.conf;` | Đọc đúng tệp cụ thể; thiếu tệp thường làm kiểm tra cấu hình thất bại. |
| `include /etc/nginx/sites-enabled/*.conf;` | Đọc các tệp khớp mẫu; không khớp tệp nào thì không đưa thêm directive. |
| `include snippets/proxy-common.conf;` | Đường dẫn tương đối được xử lý theo **configuration prefix** của Nginx, không nên mặc định là tương đối với thư mục tệp đang chứa directive `include`. |
| `include /etc/nginx/sites-enabled/*;` | Có thể nạp cả tệp dự phòng, tệp tạm hoặc liên kết không mong muốn; nên giới hạn đuôi `.conf`. |

Đường dẫn tương đối còn phụ thuộc cách Nginx được build/chạy với các tùy chọn prefix; khi hướng dẫn nhiều máy hoặc nhiều môi trường, **đường dẫn tuyệt đối** làm ý định rõ hơn. Lệnh `nginx -V` giúp xem tùy chọn build và đường dẫn cấu hình mặc định; `nginx -T` giúp xem tệp nào thực sự được nạp.

### 1.3. Không có ngữ cảnh mới chỉ vì có tệp mới

Ví dụ **hợp lệ**:

~~~nginx
# nginx.conf
http {
    include /etc/nginx/http.d/upstreams.conf;
    include /etc/nginx/sites-enabled/*.conf;
}
~~~

~~~nginx
# http.d/upstreams.conf
upstream app_backend {
    server 127.0.0.1:9001;
    server 127.0.0.1:9002;
}
~~~

~~~nginx
# sites-enabled/app.conf
server {
    listen 8080;

    location /api/ {
        proxy_pass http://app_backend;
    }
}
~~~

Tệp `upstreams.conf` **không tự chứa thêm `http { }`** bởi vì nó đã được include bên trong `http`. Nếu viết `http { ... }` ngay trong tệp ấy rồi include tại `http`, Nginx gặp lỗi ngữ cảnh do lồng khối `http` sai vị trí.

Một ví dụ **sai ngữ cảnh** khác:

~~~nginx
server {
    include /etc/nginx/http.d/upstreams.conf;
}
~~~

`upstream` là directive thuộc ngữ cảnh `http`, không được đặt trực tiếp trong `server`. Khi include đưa nội dung vào `server`, lỗi sẽ tương tự: `"upstream" directive is not allowed here`.

## 2. Thiết kế cấu trúc thư mục theo vai trò

Không có một cây thư mục bắt buộc cho mọi bản cài Nginx. Một số gói Linux có `conf.d/*.conf`, Debian/Ubuntu thường còn có `sites-available` và `sites-enabled`, trong khi container có thể chỉ dùng `/etc/nginx/conf.d/default.conf`. Điều quan trọng là **mỗi nơi có một mục đích rõ** và bộ include trong `nginx.conf` khớp với mục đích đó.

Một cấu trúc tham khảo:

~~~text
/etc/nginx/
├── nginx.conf
├── mime.types
├── http.d/
│   ├── 00-maps.conf
│   ├── 10-upstreams.conf
│   └── 20-policies.conf
├── sites-available/
│   └── app.example.test.conf
├── sites-enabled/
│   └── app.example.test.conf -> ../sites-available/app.example.test.conf
├── snippets/
│   ├── proxy-common.conf
│   └── tls-common.conf
└── tls/
    ├── site.crt
    └── site.key
~~~

| Vị trí | Chức năng | Ngữ cảnh tại điểm include |
|---|---|---|
| `nginx.conf` | Điểm vào; thiết lập process, `events`, khối `http` và các include cấp cao | `main` |
| `http.d/00-maps.conf` | Biến dẫn xuất dùng ở nhiều virtual host, ví dụ `map` cho WebSocket | `http` |
| `http.d/10-upstreams.conf` | Khai báo nhóm backend, cân bằng tải và keepalive | `http` |
| `http.d/20-policies.conf` | Khai báo vùng giới hạn, proxy cache, định dạng log | `http` |
| `sites-available/*.conf` | Bản cấu hình virtual host được quản lý nhưng chưa chắc đã bật | Không tự được nạp nếu thiếu include/link |
| `sites-enabled/*.conf` | Các virtual host đang được nạp, thường là symlink đến `sites-available` | `http`, chứa khối `server` |
| `snippets/proxy-common.conf` | Directive tái sử dụng tại các `location` proxy | `location` phù hợp |
| `snippets/tls-common.conf` | Các thiết lập TLS có thể tái sử dụng | `http` hoặc `server` nếu directive cho phép |
| `tls/*` | Chứng chỉ và khóa bí mật; chỉ được tham chiếu, không được include như tệp cấu hình | Không áp dụng |

**Không để thư mục snippet trong glob chuyên nạp virtual host.** Chẳng hạn, `include /etc/nginx/conf.d/*.conf` chỉ nên nạp các tệp có nội dung hợp lệ ở vị trí đó. Một tệp chứa `proxy_set_header` được thiết kế cho `location`, nếu bị glob nạp trực tiếp trong `http` có thể vô tình áp dụng rộng hơn dự định hoặc tạo vấn đề kế thừa. Cấu trúc thư mục rõ ràng giúp tránh nhầm lẫn này.

### 2.1. `sites-available` và `sites-enabled` chỉ là quy ước

Nginx không tự hiểu hai tên thư mục này. Chúng hoạt động khi cấu hình có dòng:

~~~nginx
http {
    include /etc/nginx/sites-enabled/*.conf;
}
~~~

Trên hệ thống Unix, có thể bật virtual host bằng một symlink:

~~~bash
sudo ln -s ../sites-available/app.example.test.conf \
  /etc/nginx/sites-enabled/app.example.test.conf
~~~

Symlink được đặt trong `sites-enabled` và trỏ về file ở `sites-available`. Nếu dùng cùng một virtual host bằng cách **include cả `sites-available/*.conf` và `sites-enabled/*.conf`**, Nginx có thể phân tích nội dung hai lần, dẫn tới server trùng hoặc cảnh báo/xung đột. Chỉ cần một đường nạp cho mỗi cấu hình dự kiến hoạt động.

Tên `sites-enabled` cũng không tự bật hay tắt gì trong runtime. Sau khi thêm/gỡ symlink, vẫn cần kiểm tra cấu hình và reload Nginx.

### 2.2. Đặt tên theo mục đích, tránh dựa vào thứ tự ẩn

Tên `00-maps.conf`, `10-upstreams.conf` và `20-policies.conf` giúp người đọc nhận ra nhóm chức năng. Tuy nhiên, không nên thiết kế hệ thống bắt buộc đúng thứ tự duyệt glob trong mọi môi trường; hãy khai báo các thành phần ở ngữ cảnh hợp lệ và tránh phụ thuộc thứ tự mơ hồ.

Có một số trường hợp **thứ tự thực sự có ý nghĩa**, ví dụ các regex `location` khớp cùng URI sẽ được Nginx xem xét theo thứ tự xuất hiện trong cấu hình. Không nên chia nhiều regex cùng cấp vào các snippet rải rác rồi kỳ vọng số thứ tự trong tên file luôn bảo đảm ý nghĩa định tuyến. Nếu thứ tự quyết định kết quả, hãy đặt các quy tắc cạnh nhau hoặc dùng cấu trúc không mơ hồ.

## 3. Ví dụ đầy đủ: từ `nginx.conf` đến virtual host

Ví dụ sau sử dụng Linux với Nginx phục vụ cổng **8080**, hai backend HTTP ở `127.0.0.1:9001` và `127.0.0.1:9002`, cùng thư mục tĩnh `/srv/www/app`. Mục tiêu là minh họa một bộ cấu hình tự nhất quán; để chạy thực tế, cần tạo các tệp, quyền truy cập, thư mục và backend tương ứng. Tài khoản worker có thể là `nginx` hoặc `www-data` tùy môi trường.

### 3.1. Tệp chính: `/etc/nginx/nginx.conf`

~~~nginx
user nginx;
worker_processes auto;
pid /run/nginx.pid;
error_log /var/log/nginx/error.log warn;

events {
    worker_connections 1024;
}

http {
    include /etc/nginx/mime.types;
    default_type application/octet-stream;
    sendfile on;

    include /etc/nginx/http.d/*.conf;
    include /etc/nginx/sites-enabled/*.conf;
}
~~~

Tệp này giữ các thiết lập **mức tiến trình** và chọn điểm nạp cấu hình HTTP. Chỉ có một khối `events` và một khối `http` trong mẫu này. Directive `user nginx;` phù hợp với mô hình master khởi chạy có quyền đủ để chuyển worker sang tài khoản `nginx`; nếu master chạy non-root, phải điều chỉnh theo danh tính thực tế của dịch vụ.

Cần kiểm tra bộ `nginx.conf` hiện hữu trước khi thay bằng ví dụ: các gói phân phối có thể đã khai báo đường dẫn log, thư mục tạm, module động và nhiều include quan trọng khác.

### 3.2. Biến dùng chung: `/etc/nginx/http.d/00-maps.conf`

~~~nginx
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      '';
}
~~~

`map` tạo giá trị `$connection_upgrade` từ header `Upgrade` của client:

- Nếu client có header nâng cấp giao thức, giá trị có thể là `upgrade`.
- Nếu header đó rỗng hoặc không hiện diện, kết quả là chuỗi rỗng. Khi được dùng trong `proxy_set_header Connection ...`, Nginx có thể bỏ header rỗng thay vì ép kết nối upstream phải đóng.

Đây là một cách cho phép cùng snippet proxy phục vụ request HTTP thông thường và WebSocket. `map` thuộc ngữ cảnh `http`, vì vậy không đặt nó trong tệp định nghĩa `server` rồi include từ `location`.

### 3.3. Nhóm backend: `/etc/nginx/http.d/10-upstreams.conf`

~~~nginx
upstream api_backend {
    server 127.0.0.1:9001 max_fails=3 fail_timeout=30s;
    server 127.0.0.1:9002 max_fails=3 fail_timeout=30s;

    keepalive 16;
}
~~~

Khối `upstream` tạo tên logic `api_backend` để nhiều location cùng dùng, thay vì ghi trực tiếp địa chỉ backend ở mọi nơi. Với hai server như trên, Nginx mặc định dùng phương pháp lựa chọn dạng round robin; các tham số `max_fails`/`fail_timeout` hỗ trợ theo dõi lỗi thụ động theo cơ chế Nginx.

`keepalive 16` là kích thước bộ nhớ đệm kết nối **upstream nhàn rỗi trên mỗi worker**, không phải giới hạn tổng số kết nối đồng thời đến backend. Việc tái sử dụng cũng phụ thuộc phiên bản HTTP upstream và các header kết nối được cấu hình ở location.

Khi hệ thống tăng backend hoặc chuyển sang các chiến lược như `least_conn`, thường chỉ cần sửa khu vực `upstream` thay vì nhiều virtual host khác nhau.

### 3.4. Các chính sách cấp HTTP: `/etc/nginx/http.d/20-policies.conf`

~~~nginx
limit_req_zone $binary_remote_addr zone=api_limit:10m rate=5r/s;
limit_req_status 429;

proxy_cache_path /var/cache/nginx/api
    levels=1:2
    keys_zone=api_cache:10m
    max_size=256m
    inactive=10m
    use_temp_path=off;

log_format service '$remote_addr "$request" status=$status '
                   'upstream="$upstream_addr" upstream_status="$upstream_status" '
                   'request_time=$request_time upstream_time=$upstream_response_time';
~~~

Ba nhóm directive này có vai trò khác nhau:

- `limit_req_zone` **khai báo vùng trạng thái** dùng để theo dõi tốc độ request theo khóa `$binary_remote_addr`. Quy định giới hạn cụ thể cho endpoint sẽ nằm ở `limit_req`.
- `proxy_cache_path` **khai báo vùng cache** `api_cache` và nơi lưu dữ liệu trên đĩa. Vùng cache chỉ được sử dụng tại các nơi bật `proxy_cache api_cache;`.
- `log_format` **đặt tên định dạng log** `service` để virtual host sử dụng với `access_log`.

Tệp này chỉ chứa khai báo cấp `http`, không chứa logic đặc thù của một website. Khi cần giới hạn theo IP thực phía sau load balancer, phải cấu hình tin cậy proxy/Real IP phù hợp; dùng mặc định `$remote_addr` khi trước Nginx còn có proxy có thể khiến nhiều client bị gộp chung một địa chỉ.

**Lưu ý khi triển khai:** thư mục `/var/cache/nginx/api` và các thư mục cha cần phù hợp với người dùng tiến trình Nginx được phép ghi. Nếu quyền cache sai, lỗi runtime không biến mất chỉ vì `nginx -t` báo cấu hình hợp lệ.

### 3.5. Snippet proxy: `/etc/nginx/snippets/proxy-common.conf`

~~~nginx
proxy_http_version 1.1;

proxy_set_header Host              $host;
proxy_set_header X-Real-IP         $remote_addr;
proxy_set_header X-Forwarded-For   $proxy_add_x_forwarded_for;
proxy_set_header X-Forwarded-Proto $scheme;
proxy_set_header X-Request-ID      $request_id;

proxy_set_header Upgrade           $http_upgrade;
proxy_set_header Connection        $connection_upgrade;

proxy_connect_timeout 3s;
~~~

Snippet được thiết kế để **include bên trong các location có `proxy_pass`**. Nhờ dùng chung, các endpoint gửi thống nhất header đến backend. Cách tạo `$connection_upgrade` ở tệp `00-maps.conf` cho phép request WebSocket thực hiện nâng cấp trong khi request bình thường không cần gửi header `Connection` đặc biệt.

Snippet cố ý **không đặt `proxy_read_timeout`**. Endpoint API có thể dùng `30s`, còn WebSocket có thể cần khoảng im lặng dài hơn, ví dụ `1h`. Nếu snippet và location cùng khai báo directive chỉ cho phép một lần trong cùng ngữ cảnh, Nginx sẽ báo lỗi trùng directive thay vì tự động hiểu đó là “ghi đè”.

Khi truyền `X-Forwarded-For` hoặc `X-Real-IP`, backend phải biết chuỗi proxy tin cậy trước khi xem những header đó là danh tính client đã xác thực; các header do bên ngoài cung cấp có thể bị giả mạo.

### 3.6. Virtual host: `/etc/nginx/sites-available/app.example.test.conf`

~~~nginx
server {
    listen 8080;
    server_name app.example.test;

    access_log /var/log/nginx/app-access.log service;

    location = /healthz {
        default_type text/plain;
        return 200 "ok";
    }

    location /assets/ {
        root /srv/www/app;
        try_files $uri =404;
    }

    location ^~ /api/ {
        limit_req zone=api_limit burst=10 nodelay;

        include /etc/nginx/snippets/proxy-common.conf;
        proxy_read_timeout 30s;
        proxy_pass http://api_backend;
    }

    location ^~ /public-api/ {
        include /etc/nginx/snippets/proxy-common.conf;

        proxy_cache api_cache;
        proxy_cache_valid 200 30s;
        add_header X-Cache-Status $upstream_cache_status always;

        proxy_read_timeout 30s;
        proxy_pass http://api_backend;
    }

    location ^~ /ws/ {
        include /etc/nginx/snippets/proxy-common.conf;
        proxy_read_timeout 1h;
        proxy_pass http://api_backend;
    }

    location / {
        return 404;
    }
}
~~~

Một virtual host này chứa tất cả đường đi cần thiết nhưng giao bớt cấu hình lặp cho các tệp dùng chung:

| Request | Location | Hành vi dự kiến |
|---|---|---|
| `GET /healthz` | `= /healthz` | Nginx tự trả 200; không cần backend |
| `GET /assets/logo.svg` | `/assets/` | Đọc tệp `/srv/www/app/assets/logo.svg` |
| `GET /api/orders` | `^~ /api/` | Giới hạn request, rồi chuyển đến `api_backend` |
| `GET /public-api/catalog` | `^~ /public-api/` | Có thể phục vụ cache; nếu cache miss, gọi backend |
| `GET /ws/chat` với Upgrade | `^~ /ws/` | Chuyển yêu cầu WebSocket nếu backend hỗ trợ |
| `GET /unknown` | `/` | Trả 404 tại Nginx |

Các prefix `/api/`, `/public-api/` và `/ws/` dùng `^~` để không bị regex location khác vô tình giành request nếu về sau cấu hình thêm quy tắc regex cho file tĩnh.

`proxy_pass http://api_backend;` trong ví dụ **không có phần URI sau upstream**, nên request thông thường `/api/orders?status=open` được chuyển tiếp với đường dẫn `/api/orders?status=open`. Nếu backend cần `/orders` thay vì `/api/orders`, phải thiết kế phép thay thế URI rõ ràng; thêm dấu `/` cuối `proxy_pass` trong prefix location có thể thay đổi đường dẫn backend nhận.

**Chú ý cache:** chỉ nên cache những response phù hợp. Đoạn mẫu bật cache cho endpoint giả định có dữ liệu công khai. Với nội dung cá nhân hóa hoặc endpoint phụ thuộc cookie/token, phải xây dựng khóa và quy tắc bỏ qua cache phù hợp; không thể áp dụng máy móc cho mọi API. `proxy_cache_valid 200 30s` thể hiện thời gian lưu cho response 200 đủ điều kiện, còn cấu hình cache và header từ backend tiếp tục ảnh hưởng việc lưu hay bỏ qua.

Trong thực hành, symlink từ `sites-enabled` trỏ đến file virtual host trên là bước khiến Nginx đọc khối `server`. Nếu chỉ tạo file trong `sites-available` nhưng không có đường include/symlink thích hợp, website sẽ không được nạp.

## 4. Có thể dùng `include` ở đâu? Bảng đối chiếu ngữ cảnh

Nginx phân loại directive theo ngữ cảnh được phép. `include` có thể xuất hiện tại nhiều ngữ cảnh, nhưng **nội dung của file phải hợp lệ đúng tại nơi chèn**.

| Directive hoặc khối | Ngữ cảnh điển hình hợp lệ | Vị trí nên tổ chức |
|---|---|---|
| `worker_processes`, `pid`, `load_module` | `main` | `nginx.conf` |
| `events { ... }` | `main` | `nginx.conf` |
| `http { ... }` | `main` | `nginx.conf` |
| `map ... { ... }` | `http` | `http.d/*-maps.conf` |
| `upstream ... { ... }` | `http` | `http.d/*-upstreams.conf` |
| `limit_req_zone`, `proxy_cache_path`, `log_format` | `http` | `http.d/*-policies.conf` |
| `server { ... }` (HTTP) | `http` | `sites-enabled/*.conf` |
| `location ... { ... }` | `server` hoặc vị trí lồng hợp lệ | Bên trong file virtual host hoặc snippet chuyên dùng |
| `proxy_pass` | `location` hoặc các ngữ cảnh được module cho phép | Location proxy tương ứng |
| `proxy_set_header`, `proxy_read_timeout` | `http`, `server`, `location` | Snippet dùng tại đúng mức mong muốn |
| `ssl_certificate`, `ssl_certificate_key` | `http`, `server` | Virtual host TLS hoặc cấu hình TLS dùng chung |
| `allow`, `deny`, `auth_basic` | `http`, `server`, `location` và một số ngữ cảnh module liên quan | Snippet kiểm soát truy cập có phạm vi xác định |
| `limit_req`, `proxy_cache` | `http`, `server`, `location` | Virtual host/location thực sự áp dụng chính sách |

Ví dụ include một snippet kiểm soát truy cập:

~~~nginx
# /etc/nginx/snippets/admin-access.conf
allow 10.10.0.0/16;
deny all;
~~~

~~~nginx
server {
    listen 8080;

    location /admin/ {
        include /etc/nginx/snippets/admin-access.conf;
        proxy_pass http://api_backend;
    }
}
~~~

Snippet này áp dụng trong location `/admin/`. Nó không kiểm soát các location khác chỉ vì nằm trong cùng tệp cấu hình Nginx. Khi thiết kế chính sách phức tạp kết hợp IP và xác thực, cần hiểu cách Nginx phối hợp các access handler, đặc biệt nếu dùng `satisfy any`.

### 4.1. Mỗi file có thể có nhiều directive cùng ngữ cảnh

Không bắt buộc mỗi file chỉ có một khối `server` hoặc chỉ có một `upstream`. Có thể nhóm nhiều `upstream` liên quan vào một file theo nhóm dịch vụ; cũng có thể tách một virtual host lớn thành các snippet chứa `location` được include **trong `server`**.

Ví dụ:

~~~nginx
# Trong một server block:
include /etc/nginx/locations/app-api.conf;
include /etc/nginx/locations/app-static.conf;
~~~

Các tệp này phải chứa những khối `location { ... }` hợp lệ ở `server`, chứ không chứa thêm khối `server { ... }`. Nếu toàn bộ virtual host chỉ có vài location, giữ trực tiếp trong một file thường dễ đọc hơn. Tách quá nhỏ thành hàng chục file không tự làm cấu hình tốt hơn.

## 5. Include không thay thế quy tắc kế thừa và gộp directive

Một trong những lỗi khó phát hiện nhất là **đọc đúng mọi file nhưng hiểu sai hiệu lực** của directive giữa `http`, `server` và `location`.

### 5.1. Kế thừa không đồng nghĩa ghép mọi giá trị

Nhiều directive ở `http` cung cấp giá trị mặc định cho `server` và `location`. Tuy nhiên, cách kế thừa do từng module quyết định.

Ví dụ với `proxy_set_header`:

~~~nginx
http {
    proxy_set_header X-Trace-Source "shared";

    server {
        listen 8080;

        location /api/ {
            proxy_set_header Host $host;
            proxy_pass http://api_backend;
        }
    }
}
~~~

Ở các cấu hình Nginx thường dùng, những `proxy_set_header` từ cấp trên chỉ được kế thừa nếu **cấp hiện tại không khai báo bất kỳ `proxy_set_header` nào**. Vì location trên khai báo `proxy_set_header Host`, header `X-Trace-Source` ở cấp `http` có thể **không được kế thừa** như người viết mong đợi.

Giải pháp dễ theo dõi là đặt **toàn bộ bộ header proxy dùng chung** trong một snippet như `proxy-common.conf`, rồi include một lần tại mỗi location cần bộ header đó; các ngoại lệ phải được thiết kế có chủ đích. Không cần đoán bằng vị trí file: hãy đọc quy tắc kế thừa cụ thể của directive.

Tương tự, một số phiên bản Nginx có quy tắc kế thừa `add_header` là: header từ cấp cha chỉ áp dụng khi cấp con không khai báo `add_header`. Những phiên bản mới có tùy chọn điều khiển việc kế thừa, nên khi tái sử dụng snippet security headers cần kiểm tra phiên bản và cấu hình đang chạy. Ví dụ thêm một `add_header X-Debug ...` trong location có thể làm mất các security header kế thừa ở phiên bản/cách cấu hình cụ thể.

### 5.2. Không phải directive nào khai báo hai lần cũng ghi đè

Ví dụ dễ gây lỗi:

~~~nginx
# proxy-common.conf
proxy_read_timeout 30s;
~~~

~~~nginx
location /ws/ {
    include /etc/nginx/snippets/proxy-common.conf;
    proxy_read_timeout 1h;
    proxy_pass http://api_backend;
}
~~~

Hai directive `proxy_read_timeout` xuất hiện **ở cùng ngữ cảnh location sau khi include**, nên trong các phiên bản thông dụng Nginx sẽ báo lỗi directive trùng. Việc “khai báo sau ghi đè khai báo trước” không phải quy tắc chung.

Nên giữ `proxy_read_timeout` ở location (để mỗi endpoint quyết định) hoặc thiết kế các snippet dành riêng cho API và WebSocket mà không vô tình include chồng nhau.

### 5.3. Thứ tự location vẫn là thứ tự logic của cấu hình

Nếu hai location regex cùng khớp URI, Nginx thường chọn regex đầu tiên được thử theo thứ tự cấu hình. Ngược lại, exact location và prefix location có quy tắc ưu tiên riêng, không thể giải thích đơn giản là “file include trước thắng”.

Ví dụ:

~~~nginx
location ^~ /api/ {
    proxy_pass http://api_backend;
}

location ~* \.(css|js)$ {
    root /srv/www/app;
}
~~~

Request `/api/app.js` vẫn đi vào `^~ /api/` vì `^~` ngăn regex tiếp quản prefix được chọn. Nếu bỏ `^~`, regex `.js` có thể được chọn dù prefix `/api/` xuất hiện trước.

Vì thế, khi tách `location` sang file khác, phải xem **tập hợp các location trong cùng virtual host**, không chỉ đọc một file riêng lẻ.

## 6. Mở rộng cấu trúc cho TLS/HTTPS và gRPC

Các tính năng TLS và gRPC vẫn tuân theo nguyên tắc: **khai báo ở ngữ cảnh đúng, dùng snippet để loại bỏ lặp lại có ý nghĩa**.

### 6.1. Snippet TLS dùng chung

Một snippet chỉ chứa các directive dùng được trong `server`:

~~~nginx
# /etc/nginx/snippets/tls-common.conf
ssl_session_cache shared:TLS:10m;
ssl_session_timeout 10m;
~~~

Có thể include trong các virtual host HTTPS thích hợp:

~~~nginx
server {
    listen 8443 ssl;
    server_name secure.example.test;

    ssl_certificate     /etc/nginx/tls/site.crt;
    ssl_certificate_key /etc/nginx/tls/site.key;
    include /etc/nginx/snippets/tls-common.conf;

    location / {
        include /etc/nginx/snippets/proxy-common.conf;
        proxy_pass http://api_backend;
    }
}
~~~

Đây là **mẫu mở rộng riêng**, không phải virtual host được bật trong bộ cấu hình HTTP cổng 8080 ở phần 3. Muốn chạy phải cung cấp chứng chỉ hợp lệ, quyền đọc khóa cho tiến trình thực sự nạp khóa và cấu hình listener phù hợp. Không đưa private key vào Git hoặc tệp snippet.

Những tùy chọn TLS quan trọng như `ssl_protocols` có thể chịu ảnh hưởng của server mặc định và thời điểm TLS handshake trước khi biết đầy đủ virtual host. Với nhiều website HTTPS chung địa chỉ/cổng, nên thống nhất chính sách TLS ở cấp thích hợp và kiểm tra handshake thực tế, không giả định mọi thiết lập được chọn theo `server_name` chỉ sau khi request HTTP đã đến.

### 6.2. Trường hợp gRPC

gRPC thường yêu cầu HTTP/2 ở kết nối client đến Nginx. Một virtual host gRPC có thể có phần xử lý nội dung:

~~~nginx
# Mẫu độc lập dành cho Nginx có hỗ trợ "http2 on"
server {
    listen 8443 ssl;
    http2 on;
    server_name grpc.example.test;

    ssl_certificate     /etc/nginx/tls/grpc.crt;
    ssl_certificate_key /etc/nginx/tls/grpc.key;
    include /etc/nginx/snippets/tls-common.conf;

    location / {
        grpc_pass grpc://127.0.0.1:50051;
    }
}
~~~

Với Nginx phiên bản cũ hơn, cú pháp bật HTTP/2 có thể dùng `listen 8443 ssl http2;` thay cho `http2 on;`. Cần kiểm tra version và module đã build trước khi áp dụng. `grpc_pass` có thể được đặt trong snippet chuyên cho gRPC nếu nhiều location có cùng chính sách, nhưng nó **không** thể thay bằng `proxy_pass` mà vẫn mặc nhiên giữ nguyên hành vi gRPC.

Như vậy, tách file theo TLS hay gRPC là cách tổ chức nội dung; việc có được TLS, HTTP/2 hay gRPC phụ thuộc **directive cụ thể và module Nginx**, không phụ thuộc tên thư mục.

## 7. Bật, kiểm tra và reload cấu hình nhiều tệp

Một quy trình an toàn khi thay đổi cấu hình:

1. **Xác định cấu hình đang được dùng.** Tránh giả định instance đọc mặc định `/etc/nginx/nginx.conf` nếu dịch vụ được chạy với tùy chọn `-c` hoặc prefix khác.
2. **Thêm hoặc chỉnh sửa file đúng chức năng.** Nếu thêm virtual host, đặt ở `sites-available` rồi tạo symlink trong `sites-enabled` khi muốn bật.
3. **Kiểm tra cú pháp và khả năng mở các tài nguyên cần thiết.** Chạy `nginx -t` trong bối cảnh quyền và tham số gần với dịch vụ thực tế.
4. **Xem cấu hình được nạp.** `nginx -T` in cấu hình tổng hợp cùng các tệp thành phần, hỗ trợ tìm include trùng hoặc sai đường dẫn.
5. **Reload có kiểm soát.** Chỉ sau khi cấu hình hợp lệ mới yêu cầu Nginx nạp lại; sau đó kiểm thử request và quan sát log.
6. **Đối chiếu hành vi runtime.** Cú pháp hợp lệ chưa khẳng định backend hoạt động, quyền file đúng, chứng chỉ khớp domain hay cache phục vụ đúng dữ liệu.

Các lệnh minh họa trên Linux:

~~~bash
sudo nginx -V
sudo nginx -t
sudo nginx -T
sudo systemctl reload nginx

curl -i -H 'Host: app.example.test' \
  http://127.0.0.1:8080/healthz

curl -i -H 'Host: app.example.test' \
  http://127.0.0.1:8080/api/orders
~~~

Nếu không sử dụng systemd, có thể dùng cơ chế điều khiển tiến trình phù hợp, chẳng hạn `nginx -s reload` khi instance đã chạy và có quyền truy cập PID file.

**Quan trọng:** `nginx -T` in nội dung cấu hình lên terminal/đầu ra, có thể chứa thông tin nhạy cảm như mật khẩu inline, token hoặc đường dẫn nội bộ. Chỉ chia sẻ bản đã kiểm tra và che dữ liệu nhạy cảm. Lệnh cũng không tự thực hiện reload.

Khi Nginx reload hợp lệ, master thường khởi tạo worker theo cấu hình mới và cho worker cũ xử lý nốt các kết nối đang có trước khi thoát. Nếu reload thất bại, cấu hình đang phục vụ thường vẫn được giữ; dù vậy phải kiểm tra log để xác nhận trạng thái thực tế. Không đồng nhất “`nginx -t` báo OK” với “mọi request sẽ thành công”.

### 7.1. Kiểm tra từng nhánh từ ví dụ

Có thể ghi kết quả kỳ vọng trước khi kiểm thử:

| Phép thử | Điều cần xác nhận |
|---|---|
| `GET /healthz` | 200 từ Nginx, không liên hệ upstream |
| `GET /assets/logo.svg` | Tệp thật tồn tại và worker đọc được; đường dẫn khớp `root` |
| `GET /api/orders` | Request được gửi đến một server trong `api_backend` |
| `GET /public-api/catalog` hai lần | Nếu response được phép cache, log/header thể hiện miss/hit thích hợp |
| WebSocket tới `/ws/chat` | Bắt tay nâng cấp thành công nếu backend hỗ trợ, không bị timeout đọc quá ngắn |
| `GET /unknown` | 404 từ fallback location |

Nếu backend chưa khởi động, request proxy có thể trả 502; điều đó không chứng minh include sai. Nếu tệp web thiếu hoặc worker không có quyền đọc, request file tĩnh cũng có thể thất bại dù `nginx -t` đã thông qua.

## 8. Lỗi thường gặp khi chia cấu hình

| Triệu chứng hoặc log | Nguyên nhân thường gặp | Cách kiểm tra và khắc phục |
|---|---|---|
| `"server" directive is not allowed here` | Tệp chứa `server` bị include trong `server`/`location` hoặc ngữ cảnh không phù hợp | Xem vị trí include; đưa file virtual host vào `http` |
| `"upstream" directive is not allowed here` | Khối `upstream` nằm ngoài `http` | Chuyển include vào `http` |
| `"http" directive is not allowed here` | File đã chứa `http { ... }` lại được include trong `http` | Bỏ khối wrapper dư hoặc chuyển điểm include về `main` |
| `"proxy_read_timeout" directive is duplicate` | Directive được khai báo cả trong snippet và location cùng cấp | Đặt directive một lần theo chính sách đã chọn |
| `duplicate location "/api/"` | Hai file/snippet cùng định nghĩa một location trong một server | Dùng `nginx -T` tìm hai nơi khai báo; hợp nhất hoặc đổi định tuyến |
| `a duplicate default server for ...` | Nhiều virtual host đặt `default_server` cho cùng địa chỉ/cổng | Chỉ định một default server trên tổ hợp listen tương ứng |
| `conflicting server name ... ignored` | Các server dùng tên host xung đột trên cùng địa chỉ/cổng | Rà soát các file được nạp, link trùng và `server_name` |
| `open() "...conf" failed (2: No such file or directory)` | Tệp include cụ thể bị thiếu hoặc symlink bị hỏng | Kiểm tra đường dẫn đầy đủ và đích symlink |
| `unknown "connection_upgrade" variable` | Chưa nạp định nghĩa `map` hoặc đặt sai ngữ cảnh/tên biến | Kiểm tra `00-maps.conf` và các include |
| `unknown log format "service"` | Chưa định nghĩa `log_format` cần dùng trong đúng cấu hình | Kiểm tra include định nghĩa format và ngữ cảnh `http` |
| `unknown "api_limit" zone` hoặc lỗi zone tương tự | Vùng `limit_req_zone` chưa có hoặc sai tên | Kiểm tra tệp policies và tên vùng áp dụng |
| Request vào sai backend | Location ưu tiên khác dự kiến hoặc URI bị thay đổi | Kiểm tra `location`, `^~`, regex, `proxy_pass` và access log |
| Cấu hình mới không có tác dụng | File chỉ nằm trong `sites-available`, glob không khớp hoặc chưa reload | Kiểm tra `nginx -T`, symlink và lần reload |
| 403/502 dù cú pháp đúng | Quyền file web/socket sai, backend không chạy hoặc bị chính sách OS chặn | Đọc error log, kiểm tra worker UID, backend và quyền đường dẫn |

Không nên sửa bằng cách copy cùng directive sang nhiều file cho “chắc chắn được nạp”. Việc đó thường tạo trạng thái khó dự đoán và dễ xung đột hơn.

### 8.1. Vì sao glob quá rộng làm hỏng cấu hình?

Giả sử:

~~~nginx
http {
    include /etc/nginx/sites-enabled/*;
}
~~~

Thư mục có:

~~~text
app.conf
app.conf.bak
app.conf~
~~~

Cả ba tên có thể khớp mẫu `*`. Nếu bản sao chứa cùng `server`, Nginx có thể báo trùng/cảnh báo hoặc áp dụng cấu hình không như mong muốn. Sử dụng `*.conf` và đảm bảo tệp dự phòng không có đuôi khớp mẫu giúp giảm khả năng nạp nhầm; tốt hơn nữa là duy trì thư mục `sites-enabled` chỉ chứa link cho các site thật sự bật.

### 8.2. Tệp được include nhưng lỗi chỉ xuất hiện khi có request

Ví dụ một virtual host có `proxy_pass http://api_backend;` hoàn toàn hợp lệ về cú pháp dù backend chưa chạy. Nginx vẫn có thể reload thành công; chỉ khi client gọi `/api/...` mới thấy 502. Tương tự, cache directory có thể chỉ báo lỗi khi Nginx cần tạo file; WebSocket có thể chỉ lộ lỗi cấu hình nâng cấp khi gặp request có `Upgrade`.

Cần phân biệt:

- **Lỗi parse/config:** phát hiện bởi `nginx -t` như sai ngữ cảnh, trùng directive, sai đường dẫn include.
- **Lỗi khởi tạo tài nguyên:** khi master/worker nạp cấu hình và mở listener, khóa TLS, log hoặc shared memory zone.
- **Lỗi runtime:** khi HTTP request đụng đến file web, proxy, cache, socket hoặc backend.

Việc chia cấu hình giúp khoanh vùng **file nào chứa directive liên quan**, nhưng không thay thế việc kiểm tra log và luồng xử lý request.

## 9. Nguyên tắc quản lý thay đổi và bảo trì cấu hình

Một cấu trúc dùng được lâu dài thường tuân theo các quy tắc sau:

1. **Mỗi file có một trách nhiệm rõ:** cấu hình tiến trình ở `nginx.conf`, khai báo tài nguyên HTTP ở `http.d`, virtual host ở `sites-available`, khối dùng lại ở `snippets`.
2. **Chỉ có một đường include cho mỗi cấu hình cần nạp:** không include song song một file gốc và symlink của nó; tránh đưa các snippet vào glob bật site.
3. **Snippet nhỏ và đúng ngữ cảnh:** ghi rõ snippet được include tại `http`, `server` hay `location`; không dùng một snippet cho những ngữ cảnh có ngữ nghĩa khác nhau.
4. **Đưa ngoại lệ về đúng nơi:** thời gian chờ WebSocket ở location WebSocket; TLS certificate theo virtual host; giới hạn riêng API ở location API. Tránh đẩy tất cả thành mặc định toàn cục.
5. **Kiểm tra kế thừa và xung đột:** đặc biệt với `proxy_set_header`, `add_header`, `proxy_read_timeout` và các location regex.
6. **Đặt bí mật ở nơi được bảo vệ:** private key, thông tin xác thực hoặc token không nằm lẫn trong cấu hình công khai, file backup, hoặc kho Git không bảo vệ.
7. **Version-control cấu hình cần thiết:** có thể review thay đổi virtual host, upstream và snippets; kết hợp quy trình deploy tạo symlink, test và reload một cách có kiểm soát.
8. **Ghi lại tuyến kiểm thử:** mỗi virtual host nên có ít nhất một URI sức khỏe, một endpoint chính và kiểm tra đặc trưng (TLS, cache, WebSocket/gRPC) phù hợp với chức năng.
9. **Dùng cùng cấu trúc qua các môi trường nhưng không hard-code bí mật:** đường dẫn backend, listener, certificate và cache path có thể khác nhau; cần phương án cung cấp theo môi trường rõ ràng.
10. **Đừng tách file chỉ để tách:** một virtual host có ba location đơn giản có thể đọc dễ hơn khi giữ chung một file; chỉ tạo snippet khi có nhu cầu tái sử dụng hoặc khi giúp giới hạn phạm vi thay đổi.

Với bản cấu hình Nginx ngày càng lớn, thiết kế include tốt hỗ trợ review: thay đổi upstream sẽ tác động rõ đến các location dùng tên upstream đó; sửa một snippet proxy sẽ tác động **tất cả các nơi include** snippet. Người review cần biết phạm vi lan truyền này trước khi reload.

## 10. Bài tập thực hành và câu hỏi tự kiểm tra

**Bài tập 1 — phân loại tệp:** Cho các directive `upstream`, `map`, `server`, `proxy_set_header`, `limit_req_zone`, `proxy_cache` và `worker_processes`. Hãy chỉ ra nơi nên đặt từng directive trong cây thư mục ở phần 2 và ngữ cảnh cần có. Giải thích vì sao đưa `upstream` vào một snippet được include trong `location` sẽ thất bại.

**Bài tập 2 — dùng chung proxy headers:** Một hệ thống có `/api/` và `/ws/` cùng gửi về backend nhưng cần `proxy_read_timeout` khác nhau. Hãy thiết kế snippet chỉ chứa những directive chung, rồi cấu hình timeout tại từng location. Kiểm tra bằng `nginx -t` rằng không có lỗi duplicate.

**Bài tập 3 — tìm nguyên nhân mất header:** Một cấu hình đặt `proxy_set_header X-Request-ID $request_id;` tại `http`, sau đó đặt thêm `proxy_set_header Host $host;` trong `location`. Hãy dự đoán header nào có thể không còn được kế thừa, sửa bằng snippet và xác minh backend nhận đúng header.

**Bài tập 4 — bật/tắt site:** Tạo `sites-available/api.example.test.conf`, bật bằng symlink đúng trong `sites-enabled`, kiểm tra `nginx -T` và reload. Sau đó gỡ link, kiểm tra/reload lần nữa. Hãy giải thích vì sao chỉ tạo hoặc xóa file trong `sites-available` có thể không ảnh hưởng cấu hình thực sự được nạp.

**Bài tập 5 — đánh giá glob:** So sánh `include /etc/nginx/sites-enabled/*;` với `include /etc/nginx/sites-enabled/*.conf;` khi thư mục có `site.conf`, `site.conf.bak` và `site.conf~`. Loại lỗi hoặc xung đột nào có thể xuất hiện?

**Bài tập 6 — kiểm tra request:** Với cấu hình ở phần 3, hãy theo dấu `GET /healthz`, `GET /assets/logo.svg`, `GET /api/orders`, `GET /public-api/catalog` và request WebSocket vào `/ws/chat`. Xác định file nào khai báo listener, upstream, cache zone, headers và timeout tương ứng.

**Bài tập 7 — thêm gRPC:** Thiết kế một virtual host TLS riêng cho client gRPC, xác định vị trí `http2`, `ssl_certificate`, `grpc_pass` và snippet TLS. Giải thích vì sao dùng `proxy-common.conf` chứa các `proxy_set_header` không tự động biến một location thành gRPC proxy.

**Bài tập 8 — xử lý lỗi sau reload:** `nginx -t` cho biết mọi file cấu hình hợp lệ, nhưng request tới API nhận 502. Hãy mô tả ba bước kiểm tra tiếp theo và giải thích vì sao **include** không nhất thiết là nguyên nhân.

Khi hoàn thành thực hành, nên lưu lại sơ đồ tệp, nội dung các điểm `include`, kết quả `nginx -t`, những request đã thử và log tương ứng. Bộ dữ liệu đó giúp nhận biết một thay đổi cụ thể tác động đến virtual host, upstream, cache hay quy tắc truy cập nào.
