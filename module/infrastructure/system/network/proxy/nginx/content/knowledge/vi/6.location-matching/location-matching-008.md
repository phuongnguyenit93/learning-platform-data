# Định tuyến `/api`, `/assets` và `/` về các đích khác nhau trong Nginx

## 1. Bài toán: một tên miền, ba cách xử lý request

Trong một ứng dụng web, trình duyệt thường chỉ nhìn thấy một tên miền, ví dụ `app.example.test`, nhưng các URL thuộc những nhóm chức năng khác nhau:

- `/api/users` gọi **backend API** đang chạy tại `127.0.0.1:3000`.
- `/assets/app.css` lấy **tệp tĩnh** trên đĩa nơi Nginx chạy, ví dụ `/srv/app/assets/app.css`.
- `/` hoặc `/dashboard` gọi **frontend server** đang chạy tại `127.0.0.1:4173`.

Nginx có thể chia ba nhóm đường dẫn ấy bằng các khối `location` trong **cùng một virtual host**. Việc phân nhóm rõ giúp backend tập trung xử lý dữ liệu, Nginx phục vụ tệp tĩnh hiệu quả, còn frontend cung cấp trang hoặc HTML cho các đường dẫn khác.

```mermaid
flowchart LR
    C["Browser<br/>app.example.test"]
    N["Nginx<br/>server_name app.example.test"]
    A["Backend API<br/>127.0.0.1:3000"]
    S["Static files<br/>/srv/app/assets/"]
    F["Frontend<br/>127.0.0.1:4173"]
    C --> N
    N -->|"/api/*"| A
    N -->|"/assets/*"| S
    N -->|"mọi URI còn lại, kể cả /"| F
```

Đây là bài thực hành thuộc chương **Location** của module **NETWORK_PROXY_NGINX**, tập trung vào **cách Nginx chọn `location` và gắn mỗi nhóm URI với đích xử lý**. Những kiến thức về virtual host, `upstream`, cân bằng tải, TLS/HTTPS, cache, WebSocket, gRPC, kiểm soát truy cập, rate limiting, logging và chẩn đoán sẽ được liên hệ đến cấu hình đường dẫn khi cần.

**Mục tiêu học tập:** sau khi hoàn thành, người học có thể giải thích thuật toán chọn `location`, viết và kiểm tra cấu hình cho `/api`, `/assets`, `/`, nhận ra lỗi thiếu dấu gạch chéo trong `proxy_pass`/`alias` và khoanh vùng được request đã vào đúng đích hay chưa.

## 2. Nginx chọn `server` trước, rồi mới chọn `location`

Một request đi vào Nginx qua địa chỉ IP và cổng lắng nghe. Nginx trước hết xác định cấu hình **`server`** phù hợp dựa trên cặp địa chỉ/cổng và tên host, sau đó mới thực hiện lựa chọn `location` trong server ấy.

```nginx
server {
    listen 8080;
    server_name app.example.test;

    location /api/ { ... }
    location /assets/ { ... }
    location / { ... }
}
```

Ở đây `server_name` được dùng để nhận diện virtual host; `location` được dùng để phân loại **URI path** trong virtual host đã chọn. Nếu client gửi đúng đường dẫn nhưng `Host` trỏ sang server khác, toàn bộ các `location` trên có thể không được dùng.

Ví dụ request:

```http
GET /api/users?page=2 HTTP/1.1
Host: app.example.test
```

Ta có thể tách thành:

- **Host:** `app.example.test`, phục vụ lựa chọn server.
- **Path:** `/api/users`, dùng để so khớp location.
- **Query string:** `page=2`, không tham gia so khớp thông thường của `location`, nhưng vẫn có thể được chuyển tiếp tới backend.

Nginx so khớp location trên **URI đã chuẩn hóa**: có thể bao gồm giải mã ký tự mã hóa dạng `%XX`, xử lý các thành phần đường dẫn `.` và `..`, và mặc định nén nhiều dấu `/` liên tiếp theo `merge_slashes on`. Vì vậy `location` không so khớp nguyên văn toàn bộ URL người dùng gõ, cũng không chỉ đơn thuần tìm một chuỗi con xuất hiện bất kỳ.

## 3. Các kiểu `location` và thứ tự ưu tiên

Nginx cung cấp những hình thức phổ biến sau:

| Cú pháp | Cách khớp | Tình huống |
| --- | --- | --- |
| `location = /api` | Khớp **chính xác** URI `/api` | Xử lý đường dẫn gốc của API mà không có slash cuối |
| `location /api/` | Khớp **prefix** bắt đầu bằng `/api/` | Định tuyến API con |
| `location ^~ /assets/` | Prefix ưu tiên; nếu là prefix dài nhất thì không xét regex | Giữ request asset trong nhánh tĩnh |
| `location ~ \.php$` | Regex **phân biệt** hoa/thường | Chọn URI kết thúc bằng `.php` |
| `location ~* \.(png\|svg)$` | Regex **không phân biệt** hoa/thường | Chọn phần mở rộng ảnh |
| `location /` | Prefix phù hợp với mọi URI bắt đầu bằng `/` | Nhánh dự phòng (fallback) |

Thuật toán cơ bản cho các `location` cùng cấp, không lồng nhau:

1. Nếu có `location = ...` khớp chính xác, **chọn ngay** và kết thúc việc tìm kiếm.
2. Tìm **prefix dài nhất** khớp với URI. Nếu prefix này có `^~`, dùng nó và **bỏ qua việc kiểm tra regex** ở cấp tương ứng.
3. Nếu chưa được chốt, kiểm tra các `location ~` và `location ~*` **theo thứ tự xuất hiện trong cấu hình**. Regex khớp đầu tiên thắng.
4. Nếu không có regex nào khớp, dùng **prefix dài nhất** đã tìm được.

```mermaid
flowchart TD
    U["URI path đã chuẩn hóa"]
    E{"Có exact location = khớp?"}
    X["Chọn exact location"]
    P["Tìm prefix dài nhất khớp"]
    H{"Prefix dài nhất có ^~?"}
    HP["Chọn prefix ^~"]
    R{"Có regex khớp<br/>theo thứ tự khai báo?"}
    RR["Chọn regex đầu tiên khớp"]
    PP["Chọn prefix dài nhất"]
    U --> E
    E -->|Có| X
    E -->|Không| P --> H
    H -->|Có| HP
    H -->|Không| R
    R -->|Có| RR
    R -->|Không| PP
```

**Hai điều dễ nhầm:**

- Prefix **dài hơn** có thể thắng prefix ngắn hơn, bất kể thứ tự khai báo; thứ tự dòng của những prefix thông thường không quyết định kết quả.
- Regex có thể thắng prefix thông thường; `^~` bảo vệ **prefix dài nhất đã được chọn** khỏi bị regex thay thế. Nó không có nghĩa rằng mọi `^~` ở vị trí bất kỳ đều thắng mọi prefix dài hơn.

Khi có `location` lồng nhau, tương tác giữa prefix và regex ở nhiều mức có thêm quy tắc riêng. Bài thực hành sử dụng các `location` **cùng cấp** để kết quả minh bạch và dễ kiểm thử.

## 4. Cấu hình tổng thể: ba đích xử lý

Giả sử có ba đích được chuẩn bị sẵn:

| Nhóm | URI từ client | Đích Nginx xử lý | Quy ước path |
| --- | --- | --- | --- |
| API | `/api/users?id=1` | `127.0.0.1:3000` | Backend nhận `/users?id=1`, bỏ prefix `/api/` |
| Assets | `/assets/main.css` | File `/srv/app/assets/main.css` | Nginx tự đọc từ disk |
| Frontend | `/dashboard` | `127.0.0.1:4173` | Frontend nhận `/dashboard` |

Quy ước trên **chủ động bỏ `/api/`** khi chuyển request vào API. Nếu backend lại khai báo route bắt đầu bằng `/api/`, cần dùng cách `proxy_pass` khác, trình bày ở phần sau.

Cấu hình ví dụ được đặt trong **ngữ cảnh `http`** của Nginx. Nếu file được include bởi `http` trong `nginx.conf`, hãy đặt hai khối `upstream` và một khối `server` vào file include, **không lồng một khối `http { ... }` mới**.

```nginx
# Cấp http: hai nhóm upstream độc lập.
upstream api_backend {
    server 127.0.0.1:3000;
}

upstream frontend_backend {
    server 127.0.0.1:4173;
}

server {
    listen 8080;
    server_name app.example.test;

    access_log /var/log/nginx/app-access.log;
    error_log  /var/log/nginx/app-error.log warn;

    # Khớp chính xác /api, chuyển về gốc "/" của API backend.
    location = /api {
        proxy_pass http://api_backend/;

        proxy_http_version 1.1;
        proxy_set_header Host              $host;
        proxy_set_header X-Real-IP         $remote_addr;
        proxy_set_header X-Forwarded-For   $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        add_header X-Route api-exact always;
    }

    # Mọi URI bắt đầu /api/:
    # /api/users -> API backend /users
    location ^~ /api/ {
        proxy_pass http://api_backend/;

        proxy_http_version 1.1;
        proxy_set_header Host              $host;
        proxy_set_header X-Real-IP         $remote_addr;
        proxy_set_header X-Forwarded-For   $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        add_header X-Route api always;
    }

    # Chọn hành vi minh bạch cho URL không có slash cuối.
    location = /assets {
        return 308 /assets/;
    }

    # Nginx phục vụ file trực tiếp:
    # /assets/main.css -> /srv/app/assets/main.css
    location ^~ /assets/ {
        alias /srv/app/assets/;
        try_files $uri =404;

        expires 7d;
        add_header X-Route assets always;
    }

    # Fallback: mọi URI chưa được chọn phía trên.
    location / {
        proxy_pass http://frontend_backend;

        proxy_http_version 1.1;
        proxy_set_header Host              $host;
        proxy_set_header X-Real-IP         $remote_addr;
        proxy_set_header X-Forwarded-For   $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        add_header X-Route frontend always;
    }
}
```

Đây là cấu hình lab dùng HTTP trên cổng `8080`. Trong môi trường thực tế, hãy thêm cấu hình TLS/HTTPS, kiểm soát quyền và logging theo hệ thống. Hai backend phải chạy và nhận request trên các địa chỉ/port đã chọn. Đường dẫn `/srv/app/assets/` cần tồn tại và Nginx worker phải có quyền đọc.

Các header `X-Route` ở ví dụ chỉ nhằm **chẩn đoán** cách Nginx chọn nhánh. Có thể bỏ chúng trong cấu hình production. Header HTTP không chứng minh luôn đích xử lý cuối cùng nếu Nginx có rewrite, redirect nội bộ hoặc upstream tiếp tục định tuyến.

### Vì sao có cả `location = /api` và `location ^~ /api/`?

Prefix `/api/` **không khớp `/api`** vì thiếu slash cuối. Nếu chỉ viết:

```nginx
location /api/ {
    proxy_pass http://api_backend/;
}
```

thì `/api/users` thuộc nhánh API, còn `/api` cần được xử lý riêng. Đặc biệt, với prefix kết thúc bằng `/` và dùng `proxy_pass` (hoặc các directive upstream tương tự), Nginx có cơ chế tự trả redirect `301` cho request bằng prefix nhưng thiếu slash cuối trong một số trường hợp. Khai báo exact location làm hành vi dễ kiểm soát.

Ở ví dụ tổng thể, `/api` được proxy thành `/` ở API backend. Một phương án khác là:

```nginx
location = /api {
    return 308 /api/$is_args$args;
}
```

Cách này chuẩn hóa URL về `/api/` và giữ query string. Tuy nhiên, redirect trên endpoint API có thể tác động đến client không tự theo redirect hoặc logic ký request. Nếu muốn hỗ trợ nhiều loại client, lựa chọn proxy trực tiếp cần được cân nhắc.

Tương tự, `location = /assets` chủ động trả redirect `308` về `/assets/`. Đối với request lấy một tệp cụ thể (`/assets/main.css`), redirect này không được dùng.

## 5. Vì sao `location /` chỉ làm nhánh dự phòng?

`location /` là một prefix rất rộng: mọi URI path hợp lệ dùng trong HTTP origin-form đều bắt đầu bằng `/`. Vì vậy một cấu hình web thường dùng nó làm **fallback**:

```nginx
location / {
    proxy_pass http://frontend_backend;
}
```

Nó sẽ xử lý `/`, `/dashboard`, `/login` và `/apiary` nếu không có location khác khớp tốt hơn.

Nó **không nuốt** `/api/users` hoặc `/assets/main.css` khi các prefix tương ứng đã được khai báo. Nginx chọn prefix phù hợp nhất dựa trên thuật toán, không đơn thuần lấy block xuất hiện trước.

```nginx
# Dù location / ở trên /api/, logic prefix vẫn ưu tiên /api/.
location / {
    proxy_pass http://frontend_backend;
}

location ^~ /api/ {
    proxy_pass http://api_backend/;
}
```

Điểm cần lưu ý là fallback `/` có thể chuyển cả những URI **không mong muốn** tới frontend. Chẳng hạn `/apiary` khác `/api/`; nếu website không muốn cho phép URI này, cần có rule chặn hoặc định tuyến bổ sung, thay vì cho rằng `location /api/` đã bắt mọi đường dẫn “trông giống api”.

### Phân biệt `/api/` và `/api` khi làm prefix

- `location /api/` khớp `/api/users` và `/api/v2/orders`.
- `location /api` (không slash cuối) cũng khớp `/apianalytics`, `/apiary` và các URI bắt đầu bằng các ký tự đó, ngoài `/api/users`.
- Vì vậy, để phân biệt rõ **một segment đường dẫn**, thường dùng cặp **exact `= /api`** và **prefix `/api/`**.

Đây là một cách thiết kế quy tắc rõ ý nghĩa, hạn chế chuyển nhầm request sang API khi tên đường dẫn chỉ vô tình cùng tiền tố chữ.

## 6. Quy tắc dấu `/` trong `proxy_pass`

Đây là một trong những chỗ dễ gây lỗi `404` nhất khi thực hành reverse proxy.

### Trường hợp A: `proxy_pass` có URI `/` ở cuối

```nginx
location /api/ {
    proxy_pass http://api_backend/;
}
```

Với prefix location thông thường, Nginx thay **phần URI khớp location** (`/api/`) bằng **URI trong `proxy_pass`** (`/`).

| Request tới Nginx | URI gửi tới API backend |
| --- | --- |
| `/api/users` | `/users` |
| `/api/v1/orders?id=3` | `/v1/orders?id=3` |
| `/api/` | `/` |

Dấu `/` ở cuối `http://api_backend/` là một URI thực sự, **không chỉ là trang trí**.

### Trường hợp B: `proxy_pass` không có URI ở cuối

```nginx
location /api/ {
    proxy_pass http://api_backend;
}
```

Trong luồng request bình thường, chưa rewrite URI, Nginx chuyển tiếp URI gốc sang upstream:

| Request tới Nginx | URI gửi tới API backend |
| --- | --- |
| `/api/users` | `/api/users` |
| `/api/v1/orders?id=3` | `/api/v1/orders?id=3` |
| `/api/` | `/api/` |

Chọn A nếu API backend định nghĩa route `/users`; chọn B nếu API backend **đã** định nghĩa route `/api/users`. Hai cách này khác nhau ngay cả khi server/port upstream giống nhau.

### Trường hợp C: URI trong `proxy_pass` là một prefix khác

```nginx
location /api/ {
    proxy_pass http://api_backend/v2/;
}
```

Khi đó `/api/users` thành `/v2/users` tại backend, do `/api/` được thay bằng `/v2/`.

### Trường hợp D: Regex location hoặc named location

Với `location ~ ...` và `location @name`, Nginx không thể luôn xác định phần URI cần thay thế một cách rõ ràng. **Nên dùng `proxy_pass` không có phần URI** trong những ngữ cảnh đó:

```nginx
location ~ ^/api/v[0-9]+/ {
    proxy_pass http://api_backend;
}
```

Khi có `rewrite ... break`, biến trong `proxy_pass` hoặc internal redirect, quy tắc gửi URI có thể khác những ví dụ cơ bản. Nếu dùng rewrite, hãy kiểm thử chính URI backend nhận thay vì chỉ nhìn cấu hình.

### Có thể dùng `rewrite` thay `proxy_pass` hay không?

Có, nhưng không cần thiết cho bài toán đơn giản này. Ví dụ:

```nginx
location /api/ {
    rewrite ^/api/(.*)$ /$1 break;
    proxy_pass http://api_backend;
}
```

Cách trên làm thêm một bước biến đổi URI và tăng khả năng sai khi có query string, encoded path hoặc rule khác. Với prefix thông thường, `proxy_pass http://api_backend/;` diễn đạt việc bỏ prefix rõ ràng hơn.

## 7. `root`, `alias` và tệp tĩnh `/assets/`

Một nhánh `/assets/` khác với proxy API: Nginx **không gọi upstream** mà tự tìm file trên filesystem.

Có hai cách ghép đường dẫn rất phổ biến.

### Dùng `root`: nối nguyên URI vào thư mục gốc

```nginx
location /assets/ {
    root /srv/app;
}
```

Request `/assets/main.css` được ánh xạ thành:

```text
root:  /srv/app
URI:   /assets/main.css
file:  /srv/app/assets/main.css
```

Cách này thuận tiện khi cấu trúc URL và cấu trúc thư mục trên disk trùng nhau.

### Dùng `alias`: thay prefix location bằng đường dẫn khác

```nginx
location ^~ /assets/ {
    alias /srv/app/assets/;
    try_files $uri =404;
}
```

Request `/assets/main.css` được ánh xạ thành:

```text
location prefix: /assets/
alias path:      /srv/app/assets/
remainder:       main.css
file:            /srv/app/assets/main.css
```

`alias` hữu ích khi tên hoặc cấu trúc directory không trùng với URI. Ví dụ, frontend build tạo file ở `/opt/release/dist/static/` nhưng muốn public qua `/assets/`, có thể dùng `alias /opt/release/dist/static/;`.

**Cẩn thận dấu slash cuối:** trong prefix `location /assets/` và `alias /srv/app/assets/;`, hai phía cùng có dấu `/` cuối để ghép đúng phần URI còn lại. Các cấu hình alias thiếu hoặc thừa slash sai vị trí có thể làm lộ đường dẫn không mong muốn hoặc gây `404`; cần kiểm thử URL thật.

### Điều gì xảy ra khi file không tồn tại?

Trong ví dụ:

```nginx
location ^~ /assets/ {
    alias /srv/app/assets/;
    try_files $uri =404;
}
```

`try_files` kiểm tra sự tồn tại của đường dẫn theo `root`/`alias` đang có hiệu lực; không tìm được tệp thì trả `404`. Điều này giúp tránh để asset thiếu vô tình được chuyển sang frontend fallback và nhận HTML `200`.

Nếu một ứng dụng SPA cấu hình một `error_page 404 /index.html` ở cấp server, cần thận trọng: rule đó có thể khiến asset không tồn tại bị đổi thành nội dung frontend. Nên thiết kế fallback riêng cho HTML route và 404 rõ ràng cho tệp tĩnh.

### Cache trình duyệt cho tài nguyên tĩnh

```nginx
location ^~ /assets/ {
    alias /srv/app/assets/;
    try_files $uri =404;
    expires 7d;
}
```

`expires 7d` điều khiển header hết hạn/cache theo hành vi directive, giúp trình duyệt lưu asset trong một khoảng thời gian phù hợp. Nếu file có tên fingerprint như `main.a1b2c3.css`, có thể xem xét chính sách cache dài hơn; cần chiến lược phát hành và invalidation phù hợp.

Không đặt header `Cache-Control: public` cho nội dung cá nhân hoặc tài nguyên mà người dùng không được phép chia sẻ. Asset nên tách khỏi dữ liệu nhạy cảm, và Nginx worker cần có quyền đọc đúng thư mục được expose.

## 8. Vì sao dùng `^~` cho `/api/` và `/assets/`?

Nginx chọn prefix dài nhất trước, nhưng **regex location** có thể thay thế prefix thông thường. Điều này dễ xảy ra khi một cấu hình cũ có rule cho các phần mở rộng:

```nginx
location /api/ {
    proxy_pass http://api_backend/;
}

location ~* \.(css|js|png)$ {
    root /srv/app;
}
```

Với request `/api/report.png`, prefix `/api/` khớp, nhưng regex `\.(css|js|png)$` cũng khớp. Do `/api/` không có `^~`, regex có thể được chọn và Nginx tìm tệp tĩnh, dù ý định là chuyển tới API.

Thêm `^~` bảo vệ nhánh:

```nginx
location ^~ /api/ {
    proxy_pass http://api_backend/;
}

location ^~ /assets/ {
    alias /srv/app/assets/;
}

location ~* \.(css|js|png)$ {
    root /srv/app;
}
```

Khi `/api/report.png` đi vào, prefix dài nhất là `^~ /api/` nên Nginx không xét regex đó. Tương tự, `/assets/logo.png` luôn thuộc nhánh asset cho tới khi có location cụ thể hơn khớp.

Tuy nhiên, không nên hiểu `^~` như phương pháp chữa mọi xung đột. Nếu có prefix **dài hơn** `/api/admin/` và có thể chọn prefix ấy, cần xem lại toàn bộ cấu hình. Đặt các rule theo cấu trúc rõ ràng, tránh lồng nhiều regex khi không cần thiết.

## 9. Bảng quyết định: các URL thực sự đi đâu?

Áp dụng cấu hình tổng thể ở phần 4; backend API nhận đường dẫn **đã bỏ `/api/`**:

| Request vào Nginx | `location` được chọn | Đích/URI hoặc kết quả |
| --- | --- | --- |
| `GET /` | `location /` | Frontend `127.0.0.1:4173/` |
| `GET /dashboard` | `location /` | Frontend `/dashboard` |
| `GET /api` | `location = /api` | API `127.0.0.1:3000/` |
| `GET /api/` | `location ^~ /api/` | API `/` |
| `GET /api/users` | `location ^~ /api/` | API `/users` |
| `GET /api/users?role=dev` | `location ^~ /api/` | API `/users?role=dev` |
| `GET /api/report.png` | `location ^~ /api/` | API `/report.png` |
| `GET /apiary` | `location /` | Frontend `/apiary` |
| `GET /assets` | `location = /assets` | HTTP `308` tới `/assets/` |
| `GET /assets/main.css` | `location ^~ /assets/` | File `/srv/app/assets/main.css` |
| `GET /assets/logo.svg?v=2` | `location ^~ /assets/` | File `/srv/app/assets/logo.svg`; query không chọn location |
| `GET /assets/missing.css` | `location ^~ /assets/` | `404` nếu file không tồn tại |
| `GET /assets-old/main.css` | `location /` | Frontend `/assets-old/main.css` |

Bảng là **dự đoán đường đi từ cấu hình**. Mã HTTP cuối cùng của nhánh proxy còn phụ thuộc backend; một request được đưa đúng vào API vẫn có thể trả `404` do backend không định nghĩa route tương ứng.

```text
URL /api/users?role=dev
       |
       +--- URI path dùng match: /api/users
       +--- Query: role=dev, không dùng để chọn location
       |
       +--- Nginx chọn ^~ /api/
       +--- proxy_pass http://api_backend/
       |
       +--- Backend nhận /users?role=dev
```

Nếu muốn định tuyến dựa trên query parameter, cookie, method hoặc header, cần cơ chế phù hợp như `map`, `if` trong các trường hợp được hỗ trợ, hoặc định tuyến ở ứng dụng. Không thể chỉ thay `location /api/` thành một chuỗi chứa `?role=...` và mong Nginx match query theo kiểu prefix.

## 10. Kiểm thử từng nhánh bằng `curl`

Giả định Nginx và hai backend đã chạy trên cùng máy, file `/srv/app/assets/main.css` có sẵn. Dùng header `Host` để đảm bảo kiểm thử đúng virtual host khi gọi địa chỉ loopback:

```bash
curl -i -H 'Host: app.example.test' \
  http://127.0.0.1:8080/

curl -i -H 'Host: app.example.test' \
  'http://127.0.0.1:8080/api/users?role=dev'

curl -i -H 'Host: app.example.test' \
  http://127.0.0.1:8080/assets/main.css

curl -i -H 'Host: app.example.test' \
  http://127.0.0.1:8080/assets/missing.css

curl -i -H 'Host: app.example.test' \
  http://127.0.0.1:8080/apiary
```

Dùng thêm `curl -I` để chỉ lấy response header nếu endpoint hỗ trợ HEAD thích hợp; không nên lấy HEAD làm bằng chứng duy nhất cho endpoint vốn chỉ xử lý GET/POST.

Trong cấu hình lab, quan sát header:

- `X-Route: api` hoặc `X-Route: api-exact` cho nhánh API.
- `X-Route: assets` cho nhánh static, bao gồm trường hợp trả 404 (nhờ `always`).
- `X-Route: frontend` cho nhánh `/`.

Để kiểm tra redirect cho `/assets` mà không tự động theo redirect:

```bash
curl -i -H 'Host: app.example.test' \
  http://127.0.0.1:8080/assets
```

Kỳ vọng thấy `308` và `Location: /assets/`. Nếu sử dụng `curl -L`, client sẽ theo redirect, vì vậy cần phân biệt response redirect đầu tiên với response cuối sau khi chuyển hướng.

### Kiểm tra đúng cấu hình trước khi reload

```bash
sudo nginx -t
sudo nginx -T
```

Sau khi cấu hình hợp lệ mới reload theo môi trường cài đặt:

```bash
sudo systemctl reload nginx
```

Hoặc khi Nginx chạy trong container đã có tên `nginx-proxy`:

```bash
docker exec nginx-proxy nginx -t
docker exec nginx-proxy nginx -s reload
```

`nginx -T` hữu ích để xem toàn bộ `include` và các rule regex không xuất hiện trong file site mà bạn đang chỉnh. Dù vậy, nó có thể in ra dữ liệu cấu hình nội bộ, cần quản lý việc chia sẻ đầu ra.

## 11. Quan sát bằng access log thay vì đoán

Khi nhiều đường dẫn đi về nhiều đích, access log nên thể hiện **request ban đầu**, URI Nginx đang xử lý và upstream đã dùng.

Trong ngữ cảnh `http`:

```nginx
log_format route_diag
    '$remote_addr "$request" host=$host '
    'uri=$uri args="$args" '
    'status=$status upstream=$upstream_addr '
    'upstream_status=$upstream_status '
    'request_time=$request_time upstream_time=$upstream_response_time';

server {
    listen 8080;
    server_name app.example.test;

    access_log /var/log/nginx/route-access.log route_diag;

    # Các location được định nghĩa ở đây.
}
```

Ý nghĩa một số trường:

| Trường | Ý nghĩa khi chẩn đoán |
| --- | --- |
| `$request` | Request line gốc, thường gồm method, URI và HTTP version |
| `$host` | Host đang được Nginx xác định; giúp xác minh virtual host |
| `$uri` | URI hiện tại sau các thay đổi/chuẩn hóa liên quan trong xử lý |
| `$args` | Query string hiện tại |
| `$status` | HTTP status cuối gửi tới client |
| `$upstream_addr` | Địa chỉ upstream đã được liên hệ; thường là `-` với tệp tĩnh hoặc redirect |
| `$upstream_status` | Trạng thái upstream trả về, nếu có |
| `$request_time` | Tổng thời gian xử lý request theo phép đo của Nginx, tính bằng giây |
| `$upstream_response_time` | Thời gian trao đổi với upstream, tính bằng giây nếu có |

Ví dụ log minh họa:

```text
192.0.2.10 "GET /api/users?role=dev HTTP/1.1" host=app.example.test uri=/api/users args="role=dev" status=200 upstream=127.0.0.1:3000 upstream_status=200 request_time=0.020 upstream_time=0.018
```

Với request `/assets/main.css` được phục vụ từ disk, `$upstream_addr` thường là `-`; điều đó là bình thường vì Nginx **không gọi backend**. Nếu thấy upstream frontend ở request `/assets/main.css`, có khả năng rule static không được chọn hoặc có internal redirect ngoài dự kiến.

**Lưu ý:** `$uri` có thể thay đổi khi Nginx thực hiện rewrite hoặc internal redirect, còn `$request_uri` lưu nguyên URI request ban đầu (bao gồm query string). Trong ví dụ cơ bản, Nginx chỉ dùng `proxy_pass` để bỏ prefix trên request đi tới upstream, không nhất thiết làm `$uri` trong log của Nginx đổi thành URI backend nhận. Muốn xác nhận chính xác path ở backend, xem cả **log backend** hoặc tạm dùng endpoint echo để quan sát.

## 12. Lỗi thường gặp khi chia ba nhánh

| Hiện tượng | Nguyên nhân hay gặp | Hướng kiểm tra |
| --- | --- | --- |
| `/api/users` bị frontend trả HTML | Thiếu `location /api/`, nhầm server, hoặc regex khác thắng | `nginx -T`, header `Host`, `^~`, log upstream |
| `/api/users` tới API nhưng trả 404 | Backend mong `/api/users`, còn `proxy_pass .../` làm mất prefix | Đối chiếu route backend; cân nhắc `proxy_pass http://api_backend;` |
| `/api` bị redirect ngoài ý muốn | Chưa khai báo exact `location = /api` | Chọn xử lý exact hoặc redirect có chủ đích |
| `/apiary` bị chuyển vào API | Dùng `location /api` không slash cuối | Dùng cặp `= /api` và `/api/` |
| `/assets/app.css` trả HTML của SPA | Fallback hoặc `error_page` xử lý asset thiếu | Kiểm tra `^~ /assets/`, `alias` và `try_files ... =404` |
| `/assets/app.css` bị 404 | Path `root`/`alias` ghép sai; file thiếu/quyền đọc sai | Tính đường dẫn disk và kiểm tra file thực tế |
| `/assets/logo.png` vào regex ảnh không mong muốn | Regex `~*` thắng prefix thông thường | Dùng `^~ /assets/` khi thiết kế yêu cầu |
| `/api/` trả `502 Bad Gateway` | Nginx đến sai IP/cổng upstream hoặc backend không sẵn sàng | `$upstream_addr`, `error_log`, thử gọi backend trực tiếp |
| `/api/` trả `504 Gateway Timeout` | Backend chậm hoặc quá thời gian chờ | `proxy_read_timeout`, log upstream và latency |
| Cùng URI đúng ở máy này, sai ở máy kia | Khác config, DNS, proxy trung gian hoặc backend version | Định danh host/container thực nhận request và so sánh `nginx -T` |
| `/api` gửi POST không như mong đợi | Client xử lý redirect 301/302 khác nhau | Không redirect ngầm; xử lý exact hoặc dùng `308` khi phù hợp |
| Cấu hình không nạp được | Directive đặt sai context hoặc cú pháp sai | `nginx -t`, file và dòng trong error log |

Khi một request có response `404`, **cần xác định ai trả 404**: Nginx static handler, frontend hay API backend. Nhìn mã 404 thôi chưa đủ. Sử dụng `$upstream_addr`/`$upstream_status` và log backend để khoanh vùng.

### Lỗi đường dẫn trong môi trường Docker/Compose

Nếu Nginx ở trong container riêng, `127.0.0.1:3000` bên trong Nginx trỏ tới **container Nginx**, không phải một container API khác. Khi dùng Docker Compose, có thể khai báo upstream theo tên service trên cùng mạng:

```nginx
upstream api_backend {
    server api:3000;
}

upstream frontend_backend {
    server frontend:4173;
}
```

Tên service được Docker DNS phân giải trong mạng Compose. Cần chú ý việc container backend được tạo lại và đổi IP: tên upstream tĩnh có thể được phân giải vào thời điểm Nginx nạp cấu hình, nên cần reload hoặc cơ chế phân giải động phù hợp với phiên bản/cách cấu hình đang dùng. Điều đó **không làm thay đổi thuật toán chọn `location`**; chỉ ảnh hưởng đích mà Nginx kết nối sau khi đã chọn nhánh.

## 13. Nếu frontend là SPA tĩnh thay vì một upstream

Không phải ứng dụng nào cũng có frontend server ở `127.0.0.1:4173`. Với React/Vue/Svelte build ra bộ file tĩnh, có thể để Nginx phục vụ frontend từ disk:

```nginx
server {
    listen 8080;
    server_name app.example.test;

    root /srv/app/dist;
    index index.html;

    location = /api {
        proxy_pass http://api_backend/;
    }

    location ^~ /api/ {
        proxy_pass http://api_backend/;
    }

    location ^~ /assets/ {
        # Tìm /srv/app/dist/assets/<filename>.
        try_files $uri =404;
        expires 7d;
    }

    location / {
        try_files $uri $uri/ /index.html;
    }
}
```

Ở đây:

- `/api/*` vẫn đi đến API backend.
- `/assets/*` kiểm tra file tĩnh; file không tồn tại trả `404`.
- `/dashboard` không khớp tệp thật thì `try_files` sẽ **internal redirect** về `/index.html` để ứng dụng SPA xử lý routing trên trình duyệt.

**Cần có tệp `/srv/app/dist/index.html`**, nếu không fallback có thể tạo lỗi vòng lặp internal redirect. Cũng cần tránh cấu hình SPA fallback tràn sang nhánh API/asset: API 404 không nên biến thành trang HTML `200`.

Ví dụ này chỉ minh họa một lựa chọn thay thế cho frontend upstream. Khi triển khai, chọn **một cách** phục vụ nhánh `/` đúng với kiến trúc ứng dụng và đường dẫn file thực tế.

## 14. Mở rộng: chính sách riêng cho từng route

Một lợi ích khác của việc chia route là đặt chính sách phù hợp cho từng nhóm mà không ảnh hưởng phần còn lại.

### Giới hạn API mà không bóp nghẹt file tĩnh

Vùng kiểm soát request được khai báo ở ngữ cảnh `http`:

```nginx
limit_req_zone $binary_remote_addr zone=api_per_ip:10m rate=10r/s;
```

Áp dụng riêng cho API:

```nginx
location ^~ /api/ {
    limit_req zone=api_per_ip burst=20 nodelay;
    limit_req_status 429;

    proxy_pass http://api_backend/;
}
```

Các request `/assets/*` không chịu quy tắc `limit_req` này chỉ vì chúng dùng cùng tên miền. Trong thực tế, khi đứng sau CDN/proxy, cần xác định địa chỉ client từ nguồn tin cậy trước khi dùng làm key giới hạn; cũng phải cân nhắc giới hạn ứng dụng ở nhiều Nginx instance.

### Đặt caching khác nhau cho API và tài nguyên công khai

- `/assets/*`: với tệp static và tên file có hash, có thể dùng chính sách cache trình duyệt dài hơn khi hệ thống phát hành đảm bảo đổi URL lúc nội dung thay đổi.
- `/api/*`: endpoint có dữ liệu theo user hoặc cookie cần **bypass/không cache** trừ khi đã thiết kế cache key, quyền truy cập và header phản hồi chính xác.
- `/`: HTML trang chủ thường cần chính sách khác asset có fingerprint, vì HTML trỏ đến phiên bản JS/CSS hiện hành.

`proxy_cache`/`proxy_cache_valid` xử lý cache response của upstream; `expires` trên static file tác động HTTP header cho client. Không nên coi hai cơ chế là cùng một chức năng, dù đều liên quan tối ưu hiệu năng.

### WebSocket và gRPC không nên ép vào cùng đường proxy mặc định

Nếu `/api/ws/` dùng WebSocket, cần xem xét một `location` dài hơn và các header `Upgrade`, `Connection` cùng timeout tương ứng. Nếu một dịch vụ sử dụng gRPC, đường xử lý thường cần `grpc_pass` và HTTP/2 phù hợp thay vì sử dụng `proxy_pass` HTTP/1.1 theo mẫu API thông thường.

Dù giao thức khác nhau, bước **chọn location theo URI** vẫn là nền tảng của thiết kế route. Cần cấu hình đúng ngữ cảnh và cơ chế ưu tiên trước khi thêm caching, access control, balancing hoặc protocol upgrade.

## 15. Thực hành suy luận: không cần chạy Nginx vẫn dự đoán được route

Giả sử cùng một `server` có các rule sau:

```nginx
location = /api { return 200 "exact\n"; }

location ^~ /api/ { return 200 "api\n"; }

location /assets/ { return 200 "assets-prefix\n"; }

location ~* \.(css|png)$ { return 200 "regex-static\n"; }

location / { return 200 "fallback\n"; }
```

Hãy dự đoán kết quả trước khi xem lời giải:

| URI yêu cầu | Kết quả | Vì sao |
| --- | --- | --- |
| `/api` | `exact` | Khớp exact `= /api` |
| `/api/users` | `api` | Longest prefix `^~ /api/` |
| `/api/logo.png` | `api` | `^~ /api/` chặn regex ảnh |
| `/assets/main.css` | `regex-static` | `/assets/` chỉ là prefix thường; regex CSS khớp |
| `/assets/main.js` | `assets-prefix` | Regex chỉ nhận CSS/PNG; quay lại prefix |
| `/dashboard` | `fallback` | Không có exact/regex hoặc prefix dài hơn `/` |
| `/apiary` | `fallback` | Không bắt đầu bằng `/api/` |
| `/assets/logo.PNG` | `regex-static` | `~*` không phân biệt chữ hoa/thường |

Nếu đổi `location /assets/` thành `location ^~ /assets/`, hai URL `/assets/main.css` và `/assets/logo.PNG` chuyển sang nhánh `assets-prefix`. Phép thử này cho thấy `^~` ảnh hưởng đến ưu tiên, không phải khả năng so khớp prefix cơ bản.

## 16. Câu hỏi kiểm tra và tình huống thực hành

**Câu 1.** Có ba rule `location /api/`, `location /assets/` và `location /`. Request `/apiary` đi đâu?

*Gợi ý:* Vào `location /` nếu không có regex/rule khác khớp, vì `/apiary` không bắt đầu bằng `/api/`.

**Câu 2.** Với `location /api/ { proxy_pass http://api_backend/; }`, backend nhận URI nào khi client gọi `/api/users?active=1`?

*Gợi ý:* `/users?active=1` khi request chưa có rewrite phức tạp, vì prefix `/api/` được thay bằng `/`.

**Câu 3.** Thay `proxy_pass http://api_backend/;` thành `proxy_pass http://api_backend;`. Điều gì đổi?

*Gợi ý:* Nginx không loại prefix `/api/` theo cơ chế thay URI của `proxy_pass` có URI. Backend thường nhận `/api/users?active=1` trong request thông thường.

**Câu 4.** `/assets/a.png` lại khớp regex ảnh dù có `location /assets/`. Vì sao và cách xử lý?

*Gợi ý:* Regex có thể thắng prefix thường. Nếu muốn asset luôn được phục vụ bởi nhánh đó, dùng `location ^~ /assets/` và kiểm tra không có prefix dài hơn làm thay đổi kết quả.

**Câu 5.** Dùng `location /assets/ { alias /var/www/files/; }`. Nginx tìm `/assets/a.css` ở đâu?

*Gợi ý:* `/var/www/files/a.css`, không phải `/var/www/files/assets/a.css`.

**Câu 6.** Frontend route `/dashboard` trả `404` sau khi Nginx đã chọn `location /`. Nginx có sai thuật toán match location không?

*Gợi ý:* Không đủ bằng chứng. Cần kiểm tra frontend có hỗ trợ route `/dashboard` không, hoặc nếu SPA static thì có `try_files ... /index.html` phù hợp không.

**Câu 7.** Một request `/api/users` trả HTML ứng dụng frontend, trong khi request `/assets/app.css` trả đúng CSS. Nên kiểm tra gì trước?

*Gợi ý:* Kiểm tra config thực nạp, `Host`, presence và thứ tự các regex, prefix `^~ /api/`, log upstream. Đừng chỉ sửa backend ngay khi chưa xác định request đã tới backend chưa.

**Câu 8.** Đưa Nginx vào Docker Compose và giữ `server 127.0.0.1:3000` trong upstream API. Điều gì có thể sai?

*Gợi ý:* Loopback bên trong container Nginx khác container backend; cần hostname service và port thích hợp trên Docker network.

**Câu 9.** Nếu client gọi `/api?a=1` và config có `location = /api`, `location ^~ /api/`, query có khiến prefix `/api/` thắng exact hay không?

*Gợi ý:* Không. So khớp location chỉ dựa trên URI path; exact `/api` vẫn thắng, còn query được xử lý riêng.

## 17. Checklist trước khi hoàn tất cấu hình route

1. **Mô tả rõ đích của từng URL.** API nhận nguyên `/api/users` hay `/users`? Frontend xử lý deep link hay chỉ trang `/`? Static file nằm ở directory nào?
2. **Chọn location theo ranh giới segment.** Dùng `= /api` và `^~ /api/` nếu phải phân biệt `/api` khỏi `/apiary`.
3. **Chọn dấu slash trong `proxy_pass` có chủ ý.** Kiểm chứng ít nhất một URI lồng nhiều segment và có query string.
4. **Tính chính xác đường dẫn file với `root` hoặc `alias`.** File không tồn tại cần trả 404 có chủ đích.
5. **Kiểm tra xung đột regex.** Đừng để rule phần mở rộng file vô tình “cướp” request API.
6. **Xác định virtual host và network.** `server_name`/`Host`, port, tên upstream và đường mạng phải đúng; trong container tránh nhầm `127.0.0.1`.
7. **Kiểm thử cả request hợp lệ và biên.** Bao gồm `/api`, `/api/`, `/apiary`, `/assets`, asset thiếu, `/` và frontend deep link.
8. **Quan sát người trả response.** Dùng `$upstream_addr`, log và endpoint echo để xác định request đã đi đúng đích.
9. **Áp dụng chính sách theo nhánh.** Chỉ cache dữ liệu phù hợp; giới hạn API; bảo vệ quyền truy cập; bổ sung TLS/HTTPS cho production.

## 18. Kết luận

Chia `/api`, `/assets` và `/` thành ba nhánh là ví dụ điển hình về cách Nginx phối hợp **HTTP virtual host**, **thuật toán `location`** và **hành động phục vụ request**. Nginx chọn `server` trước; trong server, exact match có ưu tiên cao nhất, prefix dài nhất là ứng viên chính, và regex có thể thắng prefix nếu prefix ấy không được bảo vệ bởi `^~`.

Một cấu hình đúng cần đồng thời xác định **route nào khớp**, **đường dẫn/URI được chuyển thế nào** và **đích nào xử lý request**. Đặc biệt, dấu slash ở `proxy_pass` quyết định việc giữ hay bỏ prefix, trong khi `root` và `alias` quyết định file được đọc ở đâu. Kiểm thử bằng URI biên, response header, access log và backend log giúp phát hiện sai lệch trước khi mở rộng sang cache, load balancing, WebSocket, gRPC hoặc các chính sách bảo mật.

### Tài liệu tham khảo chính thức

- [NGINX — ngx_http_core_module: location](https://nginx.org/en/docs/http/ngx_http_core_module.html#location): cú pháp, thuật toán ưu tiên và xử lý URI.
- [NGINX — ngx_http_proxy_module: proxy_pass](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_pass): quy tắc thay URI và các trường hợp đặc biệt.
- [NGINX — ngx_http_core_module: root](https://nginx.org/en/docs/http/ngx_http_core_module.html#root): ghép URI với document root.
- [NGINX — ngx_http_core_module: alias](https://nginx.org/en/docs/http/ngx_http_core_module.html#alias): thay prefix bằng đường dẫn filesystem.
- [NGINX — ngx_http_core_module: try_files](https://nginx.org/en/docs/http/ngx_http_core_module.html#try_files): kiểm tra file và internal redirect.
