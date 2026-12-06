# Giá trị mặc định và cách kế thừa cấu hình giữa các cấp trong Nginx

## 1. Vì sao cấu hình nhìn đúng mà hành vi vẫn sai?

Giả sử một ứng dụng chạy sau Nginx. Người vận hành đặt `proxy_set_header Host $host;` ở cấp `server`, sau đó thêm một `proxy_set_header Upgrade $http_upgrade;` riêng trong `location /ws/` để phục vụ WebSocket. Kết quả là backend WebSocket lại nhận header `Host` khác với dự kiến. Nguyên nhân có thể nằm ở **quy tắc kế thừa cấu hình**: với `proxy_set_header`, việc khai báo một directive ở cấp thấp hơn làm cho *toàn bộ nhóm directive này* ở cấp cha không được kế thừa vào cấp đó.

Tương tự, việc thêm `add_header Cache-Control ...` trong một `location` có thể làm header bảo mật đã định nghĩa ở `server` biến mất; một `location /api/fast/` có thể nhận timeout từ `server` chứ không phải từ `location /api/` đứng cạnh nó.

Vì thế, hiểu **giá trị mặc định**, **cấp cấu hình** và **quy tắc kế thừa riêng của từng directive** là điều kiện để cấu hình Nginx đáng tin cậy trong các hệ thống web server, reverse proxy, upstream, HTTPS, cache, WebSocket, gRPC, giới hạn lưu lượng và logging.

Sau bài học, người học có thể:

1. Phân biệt giá trị mặc định của Nginx với giá trị được khai báo trong file và với giá trị thực sự áp dụng cho một request.
2. Xác định các context `main`, `http`, `server`, `location`, `upstream` và `stream`; biết directive hợp lệ ở cấp nào.
3. Dự đoán cách kế thừa của directive một giá trị và của nhóm directive nhiều dòng.
4. Nhận diện rủi ro khi thay đổi `proxy_set_header`, `add_header`, `allow`/`deny`, `limit_req` và khi dùng `include`.
5. Kiểm chứng cấu hình bằng `nginx -t`, `nginx -T`, request kiểm thử và log.

## 2. Ba nguồn tạo ra giá trị cấu hình

Một directive có thể nhận giá trị từ ba nguồn khác nhau:

| Nguồn | Ví dụ | Điều cần nhớ |
| --- | --- | --- |
| **Mặc định của module** | `client_max_body_size` có giá trị mặc định khi không khai báo | Do Nginx/module và phiên bản quyết định; không nhất thiết hiện trong file |
| **Kế thừa từ context cha** | `proxy_read_timeout 30s;` ở `http` áp dụng xuống `server` và `location` nếu không bị ghi đè | Phải xem quy tắc kế thừa của **directive cụ thể** |
| **Khai báo tường minh tại cấp đang xét** | `proxy_read_timeout 10s;` trong `location /api/` | Thường được ưu tiên cho chính context đó, nhưng không phải directive nào cũng đơn trị |

Nên gọi giá trị cuối cùng mà một request sử dụng là **giá trị hiệu lực (effective value)**. Để tìm nó, cần biết request được chọn vào `server` và `location` nào, rồi áp dụng quy tắc hợp nhất cấu hình của từng module.

Một điểm dễ nhầm: `nginx -T` in ra **các directive được khai báo trong cấu hình và các file `include`**. Nó không xuất ra một bảng đầy đủ các giá trị mặc định đã được module áp dụng sau khi hợp nhất context. Vì vậy, việc không thấy một dòng trong `nginx -T` chưa chứng minh chức năng đó đang tắt hoặc có giá trị bằng 0.

### Giá trị mặc định không phải quy tắc chung cho mọi phiên bản

Chẳng hạn, tài liệu Nginx HTTP thường mô tả `client_max_body_size` mặc định là `1m`: body request lớn hơn ngưỡng có thể bị Nginx trả `413 Request Entity Too Large`. Tuy nhiên, file cấu hình do bản phân phối cung cấp có thể **đã đặt giá trị khác**, và một phiên bản hoặc module mở rộng có thể có cách xử lý riêng. Muốn kết luận cho hệ thống thực, phải kiểm tra phiên bản, cấu hình đang nạp và hành vi trên đường dẫn cần thử.

Không suy luận rằng tất cả timeout mặc định đều giống nhau. Ví dụ `proxy_connect_timeout` đo thời gian thiết lập kết nối tới upstream, còn `proxy_read_timeout` đo khoảng chờ giữa các thao tác đọc từ upstream; chúng là các directive và điều kiện đếm thời gian khác nhau.

## 3. Cây context của cấu hình Nginx

Trong cấu hình HTTP, các cấp điển hình có dạng:

~~~mermaid
flowchart TD
    MAIN["main (cấp cao nhất)"]
    MAIN --> EVENTS["events"]
    MAIN --> HTTP["http"]
    MAIN --> STREAM["stream (nếu được hỗ trợ)"]
    HTTP --> GLOBAL["Directive dùng chung ở http"]
    HTTP --> UPS["upstream"]
    HTTP --> S1["server: app.example.test"]
    HTTP --> S2["server: admin.example.test"]
    S1 --> L1["location /"]
    S1 --> L2["location /api/"]
    S1 --> L3["location /api/upload/"]
    STREAM --> TS["server TCP/UDP"]
~~~

Sơ đồ mô tả **context hợp lệ**, không khẳng định các `location` cùng nằm trong một chuỗi kế thừa. Hai `location /api/` và `location /api/upload/` ở cùng cấp `server` thường là hai nhánh cấu hình riêng, dù đường dẫn của chúng có chung tiền tố.

Ví dụ cấu trúc khái quát:

~~~nginx
# main context
worker_processes auto;

events {
    worker_connections 1024;
}

http {
    # http context
    client_max_body_size 2m;

    upstream api_backend {
        server 127.0.0.1:8080;
    }

    server {
        # server context
        listen 80;
        server_name app.example.test;

        location /api/ {
            # location context
            proxy_pass http://api_backend;
        }
    }
}
~~~

Ngữ cảnh có hai ý nghĩa khác nhau:

- **Tính hợp lệ:** `worker_processes` ở `main`; `upstream` HTTP là một block ở `http`; `proxy_pass` HTTP thường nằm trong `location`. Đặt sai chỗ có thể gây `directive is not allowed here`.
- **Kế thừa:** một số directive khai báo tại `http` có thể tạo cấu hình mặc định cho các `server` và `location` bên trong, nhưng điều này phụ thuộc module.

`server` trong `http` và `server` trong `stream` phục vụ hai loại giao thức khác nhau. Không có chuyện directive HTTP ở `http` tự truyền sang `stream`, hay `proxy_pass` TCP/UDP thừa hưởng header HTTP.

## 4. Quy tắc cơ bản: directive một giá trị

Với nhiều directive **mang một giá trị có thể kế thừa**, cấp cụ thể hơn sẽ ghi đè giá trị của cấp cha; cấp không khai báo sẽ nhận giá trị từ tổ tiên gần nhất có hiệu lực.

Ví dụ dưới đây nằm trong `http`:

~~~nginx
proxy_read_timeout 30s;
client_max_body_size 1m;

server {
    listen 80;
    server_name app.example.test;

    proxy_read_timeout 20s;
    client_max_body_size 2m;

    location /api/ {
        proxy_read_timeout 45s;
        proxy_pass http://127.0.0.1:8080;
    }

    location /api/fast/ {
        proxy_pass http://127.0.0.1:8081;
    }

    location /api/upload/ {
        client_max_body_size 20m;
        proxy_pass http://127.0.0.1:8082;
    }
}
~~~

Nếu request được chọn vào các location như dự kiến (không có rule regex, rewrite hoặc cấu hình khác can thiệp), giá trị hiệu lực là:

| Request | Location được chọn | `proxy_read_timeout` | `client_max_body_size` |
| --- | --- | --- | --- |
| `/api/users` | `/api/` | `45s` khai báo tại location | `2m` kế thừa từ server |
| `/api/fast/ping` | `/api/fast/` | `20s` kế thừa từ server | `2m` từ server |
| `/api/upload/file` | `/api/upload/` | `20s` từ server | `20m` khai báo tại location |

**Điểm cần nhớ:** `/api/fast/` là một location được khai báo song song với `/api/`. Nó không tự kế thừa `proxy_read_timeout 45s` chỉ vì URI có tiền tố `/api/`. Với các location cùng cấp, quy tắc khớp URI quyết định location nào được dùng; sau đó Nginx kết hợp cấu hình của location được chọn với context tổ tiên thực sự.

`client_max_body_size` giới hạn **request body**, không giới hạn tổng dung lượng response. `proxy_read_timeout` là khoảng chờ giữa các lần đọc dữ liệu từ upstream, không phải giới hạn tổng thời gian thực thi của toàn bộ request. Biết đúng ý nghĩa của directive quan trọng không kém biết giá trị kế thừa.

## 5. Quy tắc quan trọng: nhóm directive được kế thừa theo cả nhóm

Một số directive cho phép khai báo nhiều lần để lập danh sách header hoặc luật. Với các module này, cách hợp nhất phổ biến là:

> Nếu **không có directive thuộc nhóm đó tại cấp hiện tại**, kế thừa nhóm ở cấp cha; nếu **có ít nhất một directive tại cấp hiện tại**, cấp hiện tại dùng nhóm của chính mình và không tự cộng thêm nhóm từ cấp cha.

Quy tắc này đặc biệt quan trọng với `proxy_set_header` và `add_header` trong nhiều phiên bản Nginx. Nó khác hoàn toàn cách người dùng có thể kỳ vọng khi nghĩ mỗi dòng là một khóa độc lập.

### 5.1. `proxy_set_header`: thêm một dòng có thể mất các dòng khác

Giả sử cấu hình nằm ở `http`:

~~~nginx
server {
    listen 80;
    server_name app.example.test;

    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;

    location /api/ {
        proxy_pass http://127.0.0.1:8080;
    }

    location /ws/ {
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_pass http://127.0.0.1:8081;
    }
}
~~~

Kết quả:

- `location /api/` không khai báo `proxy_set_header`, vì vậy **kế thừa cả bốn dòng** từ `server`.
- `location /ws/` có `proxy_set_header` của riêng nó, vì vậy **không kế thừa bốn dòng** của `server`. Nginx còn có các quy tắc/header mặc định của module proxy; do đó không được suy diễn rằng những header bị bỏ qua nhất định biến mất hoàn toàn. Điều chắc chắn là các **giá trị tùy chỉnh ở server** không được kế thừa như tác giả mong đợi.

Để sửa, khai báo lại đầy đủ các header mà backend cần trong `location /ws/`:

~~~nginx
# Context http: biến chỉ dùng Upgrade khi client yêu cầu
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

# Thay cho location /ws/ bên trong server ở ví dụ trước
location /ws/ {
    proxy_pass http://127.0.0.1:8081;
    proxy_http_version 1.1;

    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection $connection_upgrade;

    proxy_read_timeout 1h;
}
~~~

`map` là directive của context `http`, còn `location` ở trong một `server`. Hai đoạn ở trên thuộc **hai vị trí cấu hình khác nhau**. Khi cần dùng chung nhiều header, có thể tạo một tệp snippet gồm các dòng `proxy_set_header` và `include` nó tại từng location phù hợp để giảm lặp. Vẫn phải hiểu rằng snippet được chèn vào chính context nơi `include` xuất hiện.

### 5.2. `add_header`: rủi ro làm mất header bảo mật

Giả sử cấp `server` đặt header bảo mật:

~~~nginx
server {
    listen 80;
    server_name app.example.test;

    add_header X-Content-Type-Options "nosniff" always;
    add_header Referrer-Policy "no-referrer" always;

    location / {
        return 200 "Trang chủ\n";
    }

    location /static/ {
        add_header Cache-Control "public, max-age=3600" always;
        return 200 "Tài nguyên tĩnh\n";
    }
}
~~~

Với hành vi kế thừa `add_header` truyền thống:

| Đường dẫn | Các `add_header` tùy chỉnh của Nginx |
| --- | --- |
| `/` | Kế thừa `X-Content-Type-Options` và `Referrer-Policy` từ server |
| `/static/` | Chỉ `Cache-Control` của location; hai header bảo mật từ server không tự được cộng vào |

`always` làm cho directive `add_header` có thể áp dụng trên những mã trạng thái mà nó vốn không thêm header; `always` **không thay đổi quy tắc kế thừa**.

Cách tương thích rộng với những bản Nginx cũ hơn là nhắc lại nhóm header cần thiết:

~~~nginx
location /static/ {
    add_header X-Content-Type-Options "nosniff" always;
    add_header Referrer-Policy "no-referrer" always;
    add_header Cache-Control "public, max-age=3600" always;
    return 200 "Tài nguyên tĩnh\n";
}
~~~

Một số bản Nginx mới hỗ trợ `add_header_inherit` với chế độ `merge`, cho phép thay đổi quy tắc cộng header từ cấp cha. **Không dùng directive này theo thói quen trên mọi máy**: phải xác minh phiên bản Nginx chạy thực tế, vì nhiều bản cũ không nhận diện `add_header_inherit`. Dù dùng tính năng nào, nên kiểm tra header cuối cùng bằng request thật.

Ở hệ thống công khai, cần thêm lưu ý riêng: HSTS (`Strict-Transport-Security`) chỉ nên được trả trên HTTPS với chính sách, thời hạn và phạm vi tên miền đã được kiểm tra; không sao chép tùy tiện một dòng HSTS từ ví dụ mà chưa hiểu ảnh hưởng.

### 5.3. `allow`/`deny`: ghi đè sai có thể nới rộng quyền truy cập

HTTP access module cho phép nhiều dòng `allow` và `deny`. Quy tắc của module này là: các luật từ cấp trước được kế thừa **nếu cấp hiện tại không có luật `allow` hoặc `deny` nào**.

~~~nginx
server {
    listen 80;
    server_name admin.example.test;

    allow 10.0.0.0/8;
    deny all;

    location /admin/ {
        proxy_pass http://127.0.0.1:8080;
    }

    location /health/ {
        allow 192.0.2.0/24;
        proxy_pass http://127.0.0.1:8081;
    }
}
~~~

`/admin/` kế thừa hai luật của `server`. Nhưng `/health/` có một luật `allow` tại cấp location nên không kế thừa `deny all` của `server`. Trong ngữ nghĩa access module, request không khớp luật nào thường được phép đi tiếp; vì vậy ví dụ này **không bảo đảm `/health/` chỉ cho phép dải 192.0.2.0/24**.

Nếu yêu cầu chính sách là chỉ chấp nhận dải đó, cần khai báo đầy đủ:

~~~nginx
location /health/ {
    allow 192.0.2.0/24;
    deny all;
    proxy_pass http://127.0.0.1:8081;
}
~~~

Hãy thử cả một IP được phép lẫn một IP bị từ chối trong môi trường kiểm thử phù hợp. Với Nginx sau CDN/load balancer, địa chỉ IP mà access module nhìn thấy còn phụ thuộc cấu hình real IP và các proxy đáng tin.

### 5.4. `limit_req`: danh sách giới hạn cũng cần xét theo cấp

Các rule `limit_req` được kế thừa từ cấp trước **chỉ khi cấp hiện tại không có `limit_req` nào**. Khai báo giới hạn mới tại location có thể làm giới hạn chung ở server không còn áp dụng cho location đó:

~~~nginx
# Trong context http:
limit_req_zone $binary_remote_addr zone=per_ip:10m rate=10r/s;
limit_req_zone $binary_remote_addr zone=login_ip:10m rate=2r/s;

server {
    listen 80;
    server_name app.example.test;

    limit_req zone=per_ip burst=20 nodelay;

    location /api/ {
        proxy_pass http://127.0.0.1:8080;
    }

    location /login/ {
        limit_req zone=login_ip burst=3 nodelay;
        proxy_pass http://127.0.0.1:8080;
    }
}
~~~

Trong ví dụ, `/api/` kế thừa `per_ip`; `/login/` dùng `login_ip` khai báo tại location và không tự cộng thêm `per_ip`. Nếu muốn cả hai giới hạn trên `/login/`, phải cấu hình hai `limit_req` thích hợp tại đó và kiểm tra hành vi phiên bản được dùng.

`limit_req_zone` phải được khai báo ở context `http` để tạo vùng lưu trạng thái; đây không phải directive "mặc định" được viết lại trong location. Tham số `limit_req_status` có thể đặt mã phản hồi, chẳng hạn `429`, để client nhận diện request bị giới hạn.

## 6. Những directive không kế thừa theo cây `http → server → location`

Không nên coi mọi directive trong file là một thuộc tính có thể đưa lên `http` rồi chờ kế thừa xuống dưới:

| Directive/khối | Context điển hình | Vì sao không áp dụng cách suy luận kế thừa đơn trị? |
| --- | --- | --- |
| `load_module` | `main` | Nạp mã module, không phải lựa chọn riêng cho một HTTP location |
| `events` | `main` | Khối cấu hình xử lý kết nối, không phải parent của HTTP location |
| `upstream` (HTTP) | `http` | Định nghĩa một nhóm backend có tên; location **tham chiếu** qua `proxy_pass` |
| `listen`, `server_name` | HTTP `server` | Chọn virtual host, không phải giá trị mặc định cho từng location |
| `location` | HTTP `server` hoặc location hỗ trợ lồng | Chọn xử lý theo URI; các location ngang cấp không tự kế thừa lẫn nhau |
| `proxy_pass` (HTTP) | HTTP `location` và một số context hỗ trợ đặc biệt | Chỉ định handler proxy; không có ý nghĩa như một timeout ở `http` |
| `map` | `http` | Khai báo biến ánh xạ theo biểu thức; không phải cấu hình của từng server |
| `stream` | `main` | Nhánh xử lý TCP/UDP độc lập với `http` |
| `ssl_certificate` | Các context TLS được module cho phép | Có quy tắc và điều kiện kế thừa riêng; cần xét handshake và virtual host |

Một số directive như `error_page`, `access_log` hoặc `proxy_cache` còn có hành vi riêng khi bật/tắt hay khi định nghĩa nhiều mục. Khi chưa rõ, tra đúng tài liệu directive và phiên bản, thay vì áp dụng một quy tắc "cấp thấp luôn thắng" cho tất cả.

## 7. `include` là chèn nội dung tại vị trí gọi

`include` không tự tạo một scope mới. Nginx sẽ đọc các directive từ file được include như thể chúng được viết ngay tại vị trí dòng `include` trong cấu hình.

Ví dụ nếu `/etc/nginx/conf.d/app.conf` chứa:

~~~nginx
server {
    listen 80;
    server_name app.example.test;

    location / {
        proxy_pass http://127.0.0.1:8080;
    }
}
~~~

Nó thường được include trong `http` của file chính:

~~~nginx
http {
    include /etc/nginx/conf.d/*.conf;
}
~~~

Như vậy `server` của `app.conf` ở context `http`. Nếu chuyển cùng `include` lên `main`, cấu hình có thể báo lỗi vì block `server` HTTP không hợp lệ ở cấp đó.

### Dùng snippet chia sẻ các header

Giả sử có một snippet `/etc/nginx/snippets/proxy-headers.conf` chứa:

~~~nginx
proxy_set_header Host $host;
proxy_set_header X-Real-IP $remote_addr;
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
proxy_set_header X-Forwarded-Proto $scheme;
~~~

Khi cần cả header chung lẫn header WebSocket trong cùng `location`, có thể dùng:

~~~nginx
location /ws/ {
    include /etc/nginx/snippets/proxy-headers.conf;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection $connection_upgrade;
    proxy_pass http://127.0.0.1:8081;
}
~~~

**Ví dụ này giả định** biến `$connection_upgrade` đã được tạo bằng `map` ở `http` và snippet thật sự tồn tại. Các dòng trong snippet được đặt cùng context với hai dòng `proxy_set_header` bổ sung nên cả nhóm header được cấu hình cùng cấp, tránh lỗi mất kế thừa.

Phân biệt hai công cụ:

- **Kế thừa** là cách Nginx/module hợp nhất các context khi xây dựng cấu hình hiệu lực.
- **`include`** là cơ chế tổ chức file và chèn directive; không có ý nghĩa "kế thừa" độc lập.

Do đó, file có thể trông rất gọn nhưng vẫn sai nếu snippet được include ở context không hợp lệ, bị nạp lặp, chứa directive dùng ở nhiều chỗ hoặc ghi đè vô tình một nhóm header.

## 8. Cấu hình mặc định và header từ backend

Khi Nginx làm reverse proxy, có hai hướng header cần xét:

1. **Header request gửi tới backend:** do client gửi và được Nginx giữ/thay/thêm theo `proxy_set_header`, các quy tắc proxy và giao thức.
2. **Header response gửi tới client:** có thể bắt nguồn từ backend, hoặc được Nginx thêm/ẩn/biến đổi bằng các directive như `add_header`, `proxy_hide_header`, cache và bộ lọc.

Không được đồng nhất `proxy_set_header` với `add_header`:

| Directive | Tác động chính | Dùng để làm gì? |
| --- | --- | --- |
| `proxy_set_header Host $host;` | Request **Nginx → backend** | Chuyển tên miền mà ứng dụng cần biết |
| `proxy_set_header X-Forwarded-Proto $scheme;` | Request **Nginx → backend** | Thông báo scheme phía client mà Nginx quan sát |
| `add_header Cache-Control "no-store" always;` | Response **Nginx → client** | Thêm header liên quan chính sách cache |
| `proxy_hide_header X-Powered-By;` | Response **backend → Nginx → client** | Ngăn chuyển tiếp một header response được chỉ định từ backend |

Khi kiểm tra phản hồi có header "lạ", cần xem cả cấu hình Nginx lẫn response trực tiếp của backend. Một header xuất hiện trong `curl -I` chưa chắc đến từ `add_header`; backend hoặc proxy phía trước cũng có thể đã thêm nó.

**Cẩn trọng với HTTPS:** `$scheme` phản ánh giao thức giữa peer trực tiếp và Nginx. Nếu TLS kết thúc ở load balancer hoặc CDN phía trước còn Nginx nhận HTTP, `$scheme` tại Nginx có thể là `http`. Khi đó không nên tin header `X-Forwarded-Proto` của client bất kỳ; phải xác định rõ các proxy tin cậy và chính sách truyền header xuyên các tầng.

## 9. Phân biệt giá trị đã khai báo với hành vi thực tế

Một cấu hình trông có vẻ đã có giá trị đúng vẫn có thể không áp dụng cho request đang kiểm tra:

- **Sai virtual host:** `server_name` không khớp tên miền, Nginx sử dụng server mặc định trên cặp địa chỉ/cổng phù hợp.
- **Sai location:** regex location, exact match hoặc prefix ưu tiên thay đổi location được chọn; không thể chỉ nhìn thứ tự khai báo.
- **Có rewrite hoặc internal redirect:** request có thể được xử lý lại qua context/location khác.
- **Sai context:** directive nằm trong block không cho phép và `nginx -t` thất bại.
- **Nạp nhầm file:** người sửa chỉnh một file không được `include`, hoặc kiểm tra một binary Nginx khác với tiến trình đang phục vụ.
- **Module/phiên bản khác:** cách kế thừa hay directive mới không có trong bản Nginx hiện tại.
- **Nhiều tầng proxy:** header, IP hoặc TLS bị thay đổi trước khi request đến Nginx cần kiểm tra.

### Quy trình kiểm chứng có hệ thống

**Bước 1 — Xác định binary và phiên bản**

~~~bash
nginx -V 2>&1
~~~

Kiểm tra phiên bản và các configure options liên quan (HTTP SSL, HTTP/2, stream, module động...). Không suy rằng tất cả module tiêu chuẩn phải xuất hiện thành một cờ `--with-...`.

**Bước 2 — Xem cấu hình thực sự được Nginx đọc**

~~~bash
sudo nginx -T
~~~

`nginx -T` kiểm tra và in các file cấu hình đã include. Đầu ra có thể chứa thông tin nội bộ hoặc dữ liệu nhạy cảm, nên chỉ dùng trong môi trường có quyền và xử lý log/đầu ra phù hợp. Nó không in sẵn "effective config" hợp nhất cho từng request.

**Bước 3 — Kiểm tra cú pháp trước khi áp dụng**

~~~bash
sudo nginx -t
~~~

Chỉ reload khi kiểm tra thành công. Trong hệ Linux dùng systemd, lệnh áp dụng thường là:

~~~bash
sudo systemctl reload nginx
~~~

Lệnh reload chỉ liên quan tới cách hệ thống đang quản lý Nginx; môi trường container hoặc cài thủ công có thể có cách áp dụng khác. Cần xác nhận tiến trình mới đã nhận cấu hình.

**Bước 4 — Thử đúng host và đường dẫn**

Ví dụ request vào Nginx HTTP đang nghe tại `127.0.0.1:80`:

~~~bash
curl -i --resolve app.example.test:80:127.0.0.1 \
  http://app.example.test/api/health

curl -i --resolve app.example.test:80:127.0.0.1 \
  http://app.example.test/static/logo.css
~~~

Các URL, cổng và file chỉ là giả định; cần điều chỉnh theo cấu hình thực tế. Với HTTPS, dùng URL `https://`, cổng 443 và chứng chỉ tin cậy trong môi trường kiểm thử. `curl -I` chỉ gửi HEAD và có thể khác hành vi GET của ứng dụng; khi cần xem cả response body và header, dùng `curl -i`.

**Bước 5 — Kiểm tra ở hai phía Nginx**

Khi header hoặc timeout không đúng, ghi lại:

- Request mà client gửi đến Nginx: Host, URL, protocol và mã phản hồi.
- Request backend thực nhận: URI, `Host`, `X-Forwarded-For`, `X-Forwarded-Proto`, `Upgrade` khi có WebSocket.
- Response backend trả, response Nginx trả và những directive `add_header`/proxy filter có thể thay đổi response.
- Access/error log Nginx và log backend, cùng mã lỗi 413, 429, 502 hoặc 504 khi phù hợp.

So sánh hai phía giúp phân biệt lỗi kế thừa cấu hình với lỗi backend hoặc proxy đứng trước.

## 10. Bài tập dự đoán giá trị hiệu lực

Xét cấu hình ví dụ sau trong context `http`:

~~~nginx
client_max_body_size 1m;
proxy_read_timeout 30s;

server {
    listen 80;
    server_name shop.example.test;

    client_max_body_size 5m;
    add_header X-Content-Type-Options "nosniff" always;

    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Proto $scheme;

    location /api/ {
        proxy_read_timeout 90s;
        proxy_pass http://127.0.0.1:8000;
    }

    location /api/upload/ {
        client_max_body_size 50m;
        proxy_pass http://127.0.0.1:8001;
    }

    location /assets/ {
        add_header Cache-Control "public, max-age=600" always;
        return 200 "asset\n";
    }
}
~~~

Hãy thử tự trả lời trước khi xem bảng đáp án:

1. Request tới `/api/products` có thể gửi body 10 MiB qua giới hạn Nginx không? `proxy_read_timeout` tại đó là bao nhiêu?
2. `/api/upload/avatar` nhận `proxy_read_timeout 90s` từ `/api/` hay `30s` từ `http`?
3. `/assets/logo.css` có nhận header `X-Content-Type-Options` từ `server` không?
4. Backend của `/api/products` nhận `Host` theo thiết lập tại `server` hay theo thiết lập khác?

| Câu | Đáp án và nguyên nhân |
| --- | --- |
| 1 | Không. `/api/` nhận giới hạn body `5m` từ `server`; `proxy_read_timeout` được ghi đè thành `90s` tại location. |
| 2 | `30s` từ `http`. `/api/upload/` là location **cùng cấp** với `/api/`, không kế thừa timeout `90s` của location kia. |
| 3 | Với quy tắc `add_header` truyền thống, **không**. Một `add_header` ở `/assets/` ngăn nhóm `add_header` ở `server` được kế thừa; cần khai báo lại hoặc dùng cơ chế merge nếu phiên bản hỗ trợ và đã cấu hình. |
| 4 | Kế thừa `proxy_set_header Host $host;` từ `server`, bởi location `/api/` không tự khai báo directive `proxy_set_header` nào. |

### Tình huống kiểm thử bổ sung

Một kỹ sư thêm `proxy_set_header X-Request-ID $request_id;` ngay trong `location /api/` ở ví dụ. Hãy xác định liệu `Host $host` và `X-Forwarded-Proto $scheme` còn được kế thừa từ `server` hay không. Sau đó sửa location để ba header cần thiết được cấu hình tường minh tại chính cấp đó.

**Đáp án:** hai dòng tùy chỉnh ở server không còn được kế thừa vào location có `proxy_set_header` mới. Cần khai báo lại `Host`, `X-Forwarded-Proto` cùng `X-Request-ID` tại location hoặc dùng một snippet được include đúng chỗ. Kiểm chứng bằng request tới backend có thể hiển thị header thực nhận.

## 11. Tư duy tổng hợp khi thiết kế cấu hình

Khi thêm hoặc sửa một directive trong Nginx, nên trả lời theo trình tự: **(1)** directive thuộc module nào và hợp lệ ở context nào; **(2)** nếu không khai báo thì giá trị mặc định từ đâu; **(3)** nếu có khai báo ở cấp cha thì nó được kế thừa đơn trị, theo danh sách hay có ngoại lệ; **(4)** request đang dùng virtual host và location nào; **(5)** phải kiểm tra hiệu lực qua lệnh, log hoặc request nào.

Ví dụ, để bật cache cho nội dung công khai, cần xét cả `proxy_cache` và các header response, cookie và quyền truy cập. Để giữ WebSocket ổn định, phải xét cả header Upgrade, timeout và luật kế thừa `proxy_set_header`. Để giới hạn API hoặc trang quản trị, phải đánh giá nhóm `limit_req` và `allow`/`deny` theo từng context. Để bật TLS, cần hiểu server nào nhận kết nối và chuỗi proxy đứng trước; chỉ khai báo `ssl_certificate` ở một vị trí nào đó chưa đủ xác định mọi virtual host đều dùng đúng chứng chỉ.

Nắm được giá trị hiệu lực và quy tắc kế thừa giúp giải thích một lỗi khó gặp trong vận hành: **thêm một dòng cấu hình ở đúng chỗ về mặt cú pháp nhưng vô tình thay đổi cả một nhóm hành vi đã có**. Khi thay đổi cấu hình, hãy xem xét tác động trên các location lân cận, kiểm tra trước khi reload và đối chiếu request/response thực tế để xác nhận.
