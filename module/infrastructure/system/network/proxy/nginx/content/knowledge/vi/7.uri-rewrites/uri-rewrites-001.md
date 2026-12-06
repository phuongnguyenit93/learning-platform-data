# Phân biệt `return`, `rewrite`, `try_files` và `proxy_pass` trong Nginx

## 1. Bốn directive xuất hiện trong cùng một request

Một reverse proxy thường nhận request tại một URL công khai nhưng cần quyết định: trả response ngay, chuyển hướng trình duyệt sang URL khác, sửa đường dẫn để ứng dụng hiểu, phục vụ tệp tĩnh hay chuyển request đến backend. Nginx cung cấp nhiều directive cho những nhiệm vụ đó, trong đó `return`, `rewrite`, `try_files` và `proxy_pass` dễ bị nhầm lẫn nhất.

Xét các yêu cầu đối với một hệ thống:

- Người dùng mở `http://app.example.test/login` và phải được chuyển sang HTTPS.
- Đường dẫn cũ `/old-products/42` cần đưa đến đường dẫn mới `/products/42`.
- Ứng dụng frontend dạng single-page application (SPA) cần phục vụ `index.html` khi người dùng mở trực tiếp `/dashboard`.
- Request `/api/users` cần đến backend API qua cổng 8080; backend có thể mong nhận `/api/users` hoặc `/users`.

Bốn yêu cầu trên có vẻ đều là "điều hướng URL", nhưng lựa chọn directive và tác động lên client hoàn toàn khác nhau. Trong module **NETWORK_PROXY_NGINX**, đây là nền tảng cho virtual host, `location`, upstream, HTTPS, cache, WebSocket, gRPC, logging và chẩn đoán các lỗi HTTP trước backend.

**Mục tiêu học tập:** sau bài này, người học có thể phân biệt hành vi của bốn directive, dự đoán số lần request đi qua mạng, giá trị URI gửi sang backend, thời điểm Nginx chọn lại `location`, và cách kiểm chứng bằng `curl` cùng log.

## 2. Bảng so sánh nhanh

| Directive | Công việc chính | Client có nhận redirect? | Có cần backend? | Điều thay đổi |
| --- | --- | --- | --- | --- |
| `return` | Kết thúc xử lý và trả mã HTTP, nội dung hoặc redirect | **Có** nếu trả 3xx kèm URL; không nếu trả 200/204/4xx... | Không bắt buộc | Response gửi cho client |
| `rewrite` | Dùng biểu thức chính quy thay đổi URI; tùy flag có thể chuyển hướng ra ngoài | **Chỉ khi** dùng `redirect`/`permanent` hoặc trường hợp redirect URL tuyệt đối phù hợp | Không bắt buộc | URI nội bộ **hoặc** response redirect |
| `try_files` | Kiểm tra sự tồn tại của file/thư mục theo `root`/`alias`, rồi chọn fallback | Thường **không**; có thể chuyển xử lý nội bộ, trả mã lỗi | Không bắt buộc | File được chọn hoặc URI/location fallback |
| `proxy_pass` | Chuyển request HTTP đến upstream | Không tự trả redirect chỉ vì proxy; backend vẫn có thể trả redirect | **Có** | Đích mạng, và có thể cả URI upstream |

Từ bảng trên có thể đặt câu hỏi phân loại:

1. **Muốn client truy cập URL khác?** Thường dùng `return 301/302/307/308`, hoặc `rewrite` với flag redirect phù hợp.
2. **Muốn Nginx tiếp tục xử lý một URI đã đổi trong cùng request?** Cân nhắc `rewrite` với `last` hoặc `break`.
3. **Muốn kiểm tra file trên máy Nginx trước khi fallback?** Dùng `try_files`.
4. **Muốn backend xử lý request?** Dùng `proxy_pass`; có thể kết hợp `rewrite` hoặc `try_files` khi cần.

Không nên coi cả bốn directive là những biến thể cú pháp của một chức năng. Chúng tham gia vào các giai đoạn xử lý khác nhau.

## 3. Phân biệt URL, URI, file path và upstream

Ví dụ client gửi:

~~~http
GET /api/users?page=2 HTTP/1.1
Host: app.example.test
~~~

Ta có:

| Thành phần | Giá trị trong ví dụ | Vai trò |
| --- | --- | --- |
| URL công khai đầy đủ | `https://app.example.test/api/users?page=2` (nếu kết nối HTTPS) | Địa chỉ client sử dụng |
| Path/URI dùng để định tuyến | `/api/users` | Tham gia chọn `location` và so khớp `rewrite` |
| Query string | `page=2` | Thông số đi kèm, cần chú ý khi rewrite |
| File path | Ví dụ `/srv/www/app/index.html` | Đường dẫn file vật lý trên máy Nginx |
| Upstream address | Ví dụ `http://127.0.0.1:8080` | Địa chỉ dịch vụ backend |

Biến `$request_uri` chứa URI request gốc (kèm query string), còn `$uri` là URI hiện tại đã được chuẩn hóa và có thể thay đổi trong quá trình rewrite/internal redirect. Hai biến có cách dùng khác nhau, đặc biệt khi xây redirect bảo toàn đường dẫn gốc hoặc khi backend cần URI đã biến đổi.

Một sơ đồ khái niệm:

~~~mermaid
flowchart TD
    A["Client gửi URL"] --> B["Nginx chọn server/location"]
    B --> C{"Cấu hình xử lý"}
    C -->|"return 3xx"| D["Response redirect về client"]
    C -->|"return 2xx/4xx"| E["Response trực tiếp"]
    C -->|"rewrite last"| F["URI nội bộ mới; tìm location lại"]
    C -->|"rewrite break"| G["URI nội bộ mới; giữ location hiện tại"]
    C -->|"try_files"| H{"File/dir có tồn tại?"}
    H -->|"Có"| I["Tiếp tục xử lý tại context phù hợp"]
    H -->|"Không"| J["Fallback nội bộ hoặc mã lỗi"]
    C -->|"proxy_pass"| K["Gửi HTTP tới upstream"]
    K --> L["Backend phản hồi qua Nginx"]
~~~

Sơ đồ không mô tả đầy đủ thứ tự các HTTP processing phase. Trong thực tế, một request có thể đi qua nhiều xử lý nội bộ và nhiều directive thuộc các phase khác nhau. Nó giúp phân biệt **response gửi cho client** với **chuyển xử lý nội bộ**.

## 4. `return`: kết thúc xử lý và tạo response

### 4.1. Cú pháp và các cách dùng

Những mẫu thông dụng dưới đây là **các phương án độc lập**, dùng theo mục đích của từng `server` hoặc `location`:

~~~nginx
# Trả response đơn giản
return 200 "OK";

# Trả trạng thái không có body
return 204;

# Từ chối hoặc báo không tìm thấy
return 403;
return 404;

# Chuyển hướng client sang URL mới
return 301 https://app.example.test/new-path;
~~~

`return` thuộc HTTP rewrite module và có thể xuất hiện ở context được module hỗ trợ, thường là `server` hoặc `location`. Khi thực thi, nó **dừng nhánh xử lý request hiện tại và gửi response**, nên các bước phía sau như `proxy_pass` trong cùng nhánh không thực hiện như trường hợp proxy bình thường.

Ví dụ chuyển HTTP sang HTTPS:

~~~nginx
server {
    listen 80;
    server_name app.example.test;

    return 308 https://app.example.test$request_uri;
}
~~~

Nếu client yêu cầu `http://app.example.test/api/users?page=2`, Nginx gửi response kiểu:

~~~http
HTTP/1.1 308 Permanent Redirect
Location: https://app.example.test/api/users?page=2
~~~

Trình duyệt hoặc HTTP client quyết định **có gửi request mới** tới Location hay không. Nginx không tự chuyển request hiện tại đến `https://...` như một reverse proxy chỉ bởi dòng `return` này.

Trong redirect thực tế, dùng hostname đích cố định hoặc nguồn hostname đã được kiểm soát; việc chèn trực tiếp `$host` từ request không đáng tin vào Location có thể gây redirect sai host nếu virtual host nhận tên miền ngoài dự kiến.

### 4.2. Khi nào dùng 301, 302, 307 và 308?

| Mã | Ý nghĩa phổ biến | Phương thức HTTP khi client đi theo redirect |
| --- | --- | --- |
| 301 | Redirect vĩnh viễn | Client lịch sử có thể đổi POST thành GET |
| 302 | Redirect tạm thời | Client lịch sử có thể đổi POST thành GET |
| 307 | Redirect tạm thời | Client giữ nguyên phương thức và body |
| 308 | Redirect vĩnh viễn | Client giữ nguyên phương thức và body |

Với API, cần cân nhắc phương thức POST/PUT/PATCH trước khi chọn 301/302. Với redirect chuyển HTTPS ở hệ thống API, 308 có thể phù hợp nếu yêu cầu giữ nguyên phương thức, nhưng còn phụ thuộc chiến lược tương thích và cache/redirect của client.

### 4.3. Không cần `rewrite` cho redirect đơn giản

Nếu mục tiêu chỉ là chuyển một đường dẫn cố định:

~~~nginx
location = /old-home {
    return 301 /home;
}
~~~

Đây thường là cách rõ ràng hơn so với viết regex. Nếu cần chuyển hàng loạt đường dẫn có capture group, `rewrite` có thể biểu đạt ngắn gọn hơn.

## 5. `rewrite`: thay đổi URI bằng regex

### 5.1. Cấu trúc directive

~~~nginx
rewrite regex replacement [flag];
~~~

- `regex`: biểu thức chính quy khớp **URI path** (không bao gồm query string).
- `replacement`: URI hoặc URL thay thế, có thể dùng các capture `$1`, `$2`...
- `flag`: quyết định Nginx tiếp tục xử lý như thế nào.

Ví dụ:

~~~nginx
location /legacy/ {
    rewrite ^/legacy/products/([0-9]+)$ /products/$1 last;
}

location /products/ {
    proxy_pass http://127.0.0.1:8080;
}
~~~

Request `GET /legacy/products/42` được đổi URI nội bộ thành `/products/42`, sau đó Nginx tìm lại `location` và chuyển đến backend ở cổng 8080. URL trong thanh địa chỉ client **vẫn là** `/legacy/products/42`, trừ khi ứng dụng hoặc Nginx gửi redirect theo một bước khác.

### 5.2. Bốn trạng thái `rewrite` thường gặp

| Flag | Kết quả | Trường hợp dùng |
| --- | --- | --- |
| `last` | Dừng bộ rewrite hiện tại và tìm `location` mới cho URI đã đổi | Chuyển route cũ sang route khác trong Nginx |
| `break` | Dừng xử lý rewrite hiện tại, tiếp tục trong context/location hiện tại | Đổi URI trước khi proxy bằng location hiện có |
| `redirect` | Trả redirect tạm thời, thường là 302 | Muốn client truy cập URL mới |
| `permanent` | Trả redirect 301 | Di chuyển URL công khai lâu dài |

Nếu không có flag, Nginx tiếp tục xử lý các directive thuộc rewrite module theo quy tắc phase hiện hành; điều này có thể tạo nhiều lần thay đổi URI. Khi cần hành vi rõ ràng, thường nên chỉ định `last` hoặc `break`.

### 5.3. `last` và `break` khác nhau ở việc chọn `location`

**Với `last`:**

~~~nginx
location /old-api/ {
    rewrite ^/old-api/(.*)$ /api/$1 last;
}

location /api/ {
    proxy_pass http://127.0.0.1:8080;
}
~~~

Request `/old-api/users` trở thành `/api/users` và được xử lý theo `location /api/`. Trong trường hợp này, backend nhận `/api/users`.

**Với `break`:**

~~~nginx
location /old-api/ {
    rewrite ^/old-api/(.*)$ /api/$1 break;
    proxy_pass http://127.0.0.1:8080;
}
~~~

Request `/old-api/users` được đổi thành `/api/users`, nhưng vẫn tiếp tục trong location `/old-api/` hiện tại. Với `proxy_pass` **không kèm URI**, backend nhận URI đã đổi `/api/users`.

Điểm khác biệt quan trọng là **location được dùng để xử lý phần còn lại của request**, chứ không chỉ là hình dạng chuỗi URI cuối cùng.

**Cảnh báo về vòng lặp:** nếu một rewrite dùng `last` liên tục đẩy request quay lại location thực hiện chính rewrite đó, Nginx có thể phát hiện quá nhiều lần chuyển URI nội bộ và trả 500. Khi viết regex, kiểm tra cả URI đầu vào lẫn URI đã được chuyển.

### 5.4. Query string có thể được giữ, thêm hoặc bỏ

Theo mặc định, khi replacement không chỉ định query string mới, Nginx thường giữ query string ban đầu. Ví dụ:

~~~nginx
rewrite ^/old-search$ /search last;
~~~

Request `/old-search?q=nginx&page=2` trở thành URI nội bộ `/search?q=nginx&page=2`.

Nếu replacement có query string mới, tham số mới có thể được nối thêm với tham số cũ:

~~~nginx
rewrite ^/user/([0-9]+)$ /profile?id=$1 last;
~~~

Với request `/user/42?view=full`, URI có thể thành `/profile?id=42&view=full`.

Muốn **không giữ** query string cũ, thêm dấu `?` cuối replacement:

~~~nginx
rewrite ^/old-search$ /search? last;
~~~

Không nên bỏ dấu `?` trong khi chuyển API mà chưa xác định backend cần giữ hay bỏ các tham số query; request có thể vẫn trả 200 nhưng logic lọc, phân trang hoặc xác thực thay đổi.

### 5.5. Muốn client thấy URL mới: redirect

~~~nginx
location /docs-old/ {
    rewrite ^/docs-old/(.*)$ /docs/$1 permanent;
}
~~~

Ở đây, Nginx gửi 301 để client mở đường dẫn mới bắt đầu bằng `/docs/`. Đây là **redirect bên ngoài**; trái với `last` hoặc `break`, client biết URL mới và có thể phát sinh request tiếp theo.

Với redirect từ HTTP sang HTTPS cho toàn bộ server, `return` thường ngắn và dễ đọc hơn:

~~~nginx
server {
    listen 80;
    server_name app.example.test;
    return 308 https://app.example.test$request_uri;
}
~~~

## 6. `try_files`: tìm file/thư mục rồi chọn fallback

`try_files` dùng cho web server cần xác định một đường dẫn trên hệ thống tệp có tồn tại hay không. Các ứng viên được kiểm tra theo thứ tự, dựa trên `root` hoặc `alias` có hiệu lực; nếu không có ứng viên nào tồn tại, Nginx dùng **đối số cuối** làm URI/location fallback hoặc mã lỗi.

Cú pháp tiêu biểu:

~~~nginx
try_files file ... uri;
try_files file ... =code;
~~~

### 6.1. Chỉ phục vụ file tĩnh nếu có

~~~nginx
server {
    listen 80;
    server_name app.example.test;
    root /srv/www/app;

    location /assets/ {
        try_files $uri =404;
    }
}
~~~

Với `GET /assets/logo.svg`, Nginx tìm `/srv/www/app/assets/logo.svg`. Nếu file không tồn tại, nó trả 404 ngay tại Nginx; backend không được gọi.

**Lưu ý:** `$uri` là URI đã chuẩn hóa, không phải một file path tuyệt đối độc lập với `root`. Khi kiểm tra file, Nginx ghép nó với `root`/quy tắc `alias` theo context.

### 6.2. Mẫu thường gặp cho SPA

~~~nginx
server {
    listen 80;
    server_name app.example.test;
    root /srv/www/spa;
    index index.html;

    location /api/ {
        proxy_pass http://127.0.0.1:8080;
    }

    location / {
        try_files $uri $uri/ /index.html;
    }
}
~~~

Ví dụ:

| Request | Điều Nginx làm |
| --- | --- |
| `/assets/app.js` | Phục vụ file nếu `/srv/www/spa/assets/app.js` tồn tại |
| `/dashboard` | Không có file/thư mục tương ứng: fallback nội bộ tới `/index.html` |
| `/api/users` | Khớp `location /api/` và được proxy tới backend; không dùng fallback SPA |

Trường hợp fallback tới `/index.html` là **internal redirect**, không gửi 301/302 và không sửa thanh địa chỉ của client. Cấu hình này chỉ hợp lý khi ứng dụng SPA thực sự có `index.html` và frontend router biết xử lý URL như `/dashboard`. Không nên dùng cùng fallback cho API vì route API sai có thể bị trả về HTML với HTTP 200.

`$uri/` dùng để thử **thư mục**, khác với `$uri` dùng để thử tệp. Khi tìm thấy thư mục, xử lý index, autoindex hoặc directive khác còn phụ thuộc context; `try_files` tự nó không bảo đảm trả nội dung mong muốn.

### 6.3. Chuyển sang named location khi file không tồn tại

~~~nginx
server {
    listen 80;
    server_name app.example.test;
    root /srv/www/app;

    location / {
        try_files $uri $uri/ @app_backend;
    }

    location @app_backend {
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_pass http://127.0.0.1:3000;
    }
}
~~~

Trong ví dụ, Nginx thử file và thư mục trước. Nếu không tìm thấy, nó chuyển xử lý **nội bộ** sang location có tên `@app_backend` và gọi backend. Client không thấy tên `@app_backend` và không có redirect HTTP mới.

Đối với `location` có tên, `proxy_pass` nên được viết **không có phần URI thay thế**, như `proxy_pass http://127.0.0.1:3000;`. Nginx không xác định được tiền tố URI location để thay thế theo kiểu thông thường của prefix location.

### 6.4. `try_files` không phải `rewrite`

`rewrite` biến đổi URI bằng regex, không kiểm tra sự tồn tại của file. `try_files` kiểm tra file/thư mục rồi chỉ chuyển URI hoặc chuyển location khi cần fallback. Nếu muốn kiểm tra ứng viên theo tên biến hoặc ánh xạ `root`/`alias`, `try_files` thường dễ dùng hơn một chuỗi điều kiện `if (-f ...) ...`.

## 7. `proxy_pass`: gửi request sang backend

`proxy_pass` nhận một URL HTTP upstream hoặc nhóm `upstream` đã định nghĩa và chuyển request tới đó. Nó thuộc HTTP proxy module, khác với directive `proxy_pass` của `stream` dùng cho TCP/UDP.

Ví dụ:

~~~nginx
upstream api_backend {
    server 10.0.0.11:8080;
    server 10.0.0.12:8080;
}

server {
    listen 80;
    server_name app.example.test;

    location /api/ {
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_pass http://api_backend;
    }
}
~~~

Các directive `upstream` và `server` ở ví dụ này được đặt trong context `http`. Nginx có thể lựa chọn backend trong nhóm `api_backend`, còn HTTP request và response đi qua Nginx.

### 7.1. Dấu `/` cuối `proxy_pass` làm thay đổi URI upstream

Với `location /api/` dạng tiền tố, so sánh **hai phương án cấu hình thay thế nhau**, không khai báo cả hai trong cùng server:

~~~nginx
# A. KHÔNG có URI trong proxy_pass: giữ tiền tố /api/
location /api/ {
    proxy_pass http://127.0.0.1:8080;
}

# B. CÓ URI / trong proxy_pass: thay tiền tố /api/ bằng /
location /api/ {
    proxy_pass http://127.0.0.1:8080/;
}
~~~

| Client yêu cầu | Phương án A: backend nhận | Phương án B: backend nhận |
| --- | --- | --- |
| `/api/users` | `/api/users` | `/users` |
| `/api/v1/orders?id=7` | `/api/v1/orders?id=7` | `/v1/orders?id=7` |

Lý do: nếu `proxy_pass` chỉ chứa scheme + upstream (không có URI), Nginx thông thường chuyển URI request theo quy tắc của dạng cấu hình đó. Nếu URL `proxy_pass` **có thành phần URI**, Nginx thay phần URI khớp với prefix location bằng URI đã chỉ định.

Quy tắc này cần xem xét riêng khi dùng **regex location, named location, biến trong `proxy_pass` hoặc `rewrite ... break`**. Không nên suy từ ví dụ prefix location đơn giản rằng dấu `/` cuối luôn xử lý giống nhau ở mọi kiểu location.

### 7.2. Kết hợp `rewrite ... break` với `proxy_pass`

~~~nginx
location /legacy-api/ {
    rewrite ^/legacy-api/(.*)$ /api/$1 break;
    proxy_pass http://127.0.0.1:8080;
}
~~~

Request `/legacy-api/users` đến backend dưới URI `/api/users`. URI được đổi **trong cùng location** trước khi chuyển sang backend.

Nếu rewrite đã làm thay đổi URI bằng `break` trong cùng location đang proxy, thành phần URI nếu có của `proxy_pass` sẽ không dùng để thay tiền tố theo cách thông thường; Nginx chuyển toàn bộ URI đã đổi. Vì thế, cách rõ nhất trong trường hợp này là **khai báo `proxy_pass` không có URI**, như ví dụ.

### 7.3. `proxy_pass` không tự cấp HTTPS cho backend

~~~nginx
proxy_pass http://127.0.0.1:8080;
~~~

Dòng này dùng HTTP cho chặng Nginx → backend. Nếu client kết nối HTTPS tới Nginx, điều đó không đồng nghĩa chặng backend được mã hóa. Với backend HTTPS có thể dùng `proxy_pass https://...` và cần cấu hình xác minh chứng chỉ upstream thích hợp, chẳng hạn `proxy_ssl_verify` và nguồn CA tin cậy theo yêu cầu môi trường.

`proxy_pass` cũng không có chức năng cache mặc định chỉ vì Nginx là proxy; muốn cache response cần các directive proxy cache tương ứng và chính sách tránh cache dữ liệu riêng tư.

## 8. Khác biệt giữa redirect ngoài và chuyển hướng nội bộ

Giả sử client mở `/old`.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant N as Nginx
    participant B as Backend
    Note over C,B: Ví dụ 1 - return 301/308
    C->>N: GET /old
    N-->>C: 301 Location: /new
    C->>N: GET /new (nếu client theo redirect)
    N-->>C: Response theo /new
    Note over C,B: Ví dụ 2 - rewrite last
    C->>N: GET /old
    Note over N: Chuyển URI nội bộ /new và chọn lại location
    N-->>C: 200 (đã xử lý nội bộ)
    Note over C,B: Ví dụ 3 - try_files fallback + proxy_pass
    C->>N: GET /missing
    Note over N: Không có file, chuyển đến @backend
    N->>B: GET /missing
    B-->>N: 200 JSON/HTML
    N-->>C: 200 JSON/HTML
~~~

Trong ví dụ redirect, client có **hai request mạng** nếu tự đi theo Location. Với rewrite nội bộ hoặc fallback của `try_files`, client thường chỉ tạo **một request tới Nginx**; các xử lý lại location hoặc kết nối upstream diễn ra ở phía server.

Thông thường `rewrite` và `try_files` chuyển xử lý nội bộ mà không tạo request mới từ client. Tuy nhiên, **các cơ chế khác** như internal redirect qua `error_page` có thể đổi phương thức khác GET/HEAD thành GET. Khi thiết kế fallback cho API dùng POST/PUT, cần thử đúng phương thức và body thực tế; không mặc nhiên coi mọi cơ chế chuyển URI nội bộ là tương đương.

## 9. Bốn mẫu cấu hình giải quyết bốn bài toán

### Mẫu A — Chuyển HTTP sang HTTPS bằng `return`

~~~nginx
server {
    listen 80;
    server_name app.example.test;
    return 308 https://app.example.test$request_uri;
}
~~~

Mục đích: client biết địa chỉ HTTPS và có thể truy cập lại qua TLS. Phần xử lý TLS cần một server lắng nghe 443 với chứng chỉ hợp lệ; cấu hình cổng 80 này tự nó chưa tạo HTTPS.

### Mẫu B — Đổi route cũ bằng `rewrite ... last`

~~~nginx
server {
    listen 80;
    server_name app.example.test;

    location /v0/ {
        rewrite ^/v0/(.*)$ /v1/$1 last;
    }

    location /v1/ {
        proxy_pass http://127.0.0.1:8080;
    }
}
~~~

Mục đích: giữ URL cũ ở phía client, nhưng dùng route mới trong Nginx và backend. Nếu muốn trình duyệt cập nhật URL và công cụ tìm kiếm chuyển địa chỉ lâu dài, nên cân nhắc redirect ngoài bằng `return` hoặc `rewrite ... permanent`.

### Mẫu C — SPA fallback bằng `try_files`

~~~nginx
server {
    listen 80;
    server_name app.example.test;
    root /srv/www/spa;
    index index.html;

    location /api/ {
        proxy_pass http://127.0.0.1:8080;
    }

    location / {
        try_files $uri $uri/ /index.html;
    }
}
~~~

Mục đích: phục vụ file tĩnh nếu có và giao route client-side cho SPA. Phân biệt rõ route API vì API cần JSON/trạng thái lỗi từ backend, không phải HTML fallback.

### Mẫu D — Bỏ tiền tố URL công khai với `proxy_pass`

~~~nginx
server {
    listen 80;
    server_name app.example.test;

    location /public-api/ {
        proxy_set_header Host $host;
        proxy_pass http://127.0.0.1:8080/;
    }
}
~~~

Mục đích: client gọi `/public-api/users`, backend nhận `/users` mà không cần một directive `rewrite` riêng. Dấu `/` cuối upstream URL là phần quyết định trong kiểu prefix location này.

## 10. Tương tác với `location`, `index` và `error_page`

Không thể dự đoán chính xác một request chỉ bằng cách nhìn một dòng `rewrite` hoặc `proxy_pass`: Nginx còn phải chọn `server` và `location`.

Các kiểu location thường gặp:

~~~nginx
location = /health { return 200 "ok"; }
location ^~ /assets/ { try_files $uri =404; }
location ~ \.php$ { ... }
location / { ... }
~~~

Đây là **đoạn minh họa**, trong đó `...` không phải directive Nginx hợp lệ để dán và chạy nguyên văn. Nginx có quy tắc chọn exact match, prefix match và regex; thứ tự các dòng không luôn quyết định location thắng.

**Internal redirect:** `rewrite ... last`, fallback URI của `try_files`, `index` hoặc `error_page` có thể khiến Nginx tra lại location để xử lý URI mới. Vì vậy cần kiểm tra cả location ban đầu lẫn location sau khi đổi URI. Chẳng hạn, `try_files $uri $uri/ /index.html;` có thể dẫn tới việc `/index.html` được xử lý bởi một location khác nếu cấu hình có exact/regex match tương ứng.

**Tránh loop fallback:** một cấu hình chỉ rewrite mọi URI về cùng một URI (chẳng hạn `rewrite ^ /index.html last;` ở location bắt mọi đường dẫn) có thể liên tục tạo internal redirect. Dùng `try_files` với cấu hình SPA phù hợp, hoặc tạo location riêng cho tài nguyên đích, và kiểm tra bằng request thực.

## 11. Phân biệt việc giữ và thay đổi query string

Query string thường chứa tham số phân trang, lọc dữ liệu, token hoặc chữ ký. Sai một dấu `?` có thể khiến request đi đến đúng endpoint nhưng sai kết quả.

| Cấu hình | Client gọi | Kết quả dự kiến |
| --- | --- | --- |
| `return 308 https://app.example.test$request_uri;` | `/a?x=1` | Location là `https://app.example.test/a?x=1` |
| `rewrite ^/old$ /new last;` | `/old?x=1` | URI nội bộ `/new?x=1` |
| `rewrite ^/old$ /new? last;` | `/old?x=1` | URI nội bộ `/new`, query cũ bỏ |
| `location /api/ { proxy_pass http://api; }` | `/api/users?x=1` | Backend nhận `/api/users?x=1` |
| `location /api/ { proxy_pass http://api/; }` | `/api/users?x=1` | Backend nhận `/users?x=1` |

Các ví dụ `proxy_pass` giả định prefix location thông thường, không có rewrite bổ sung, biến trong đích proxy hoặc chuyển xử lý nội bộ khác. Khi thay đổi query string bằng `rewrite`, nên kiểm tra cả request có tham số và không có tham số, kể cả trường hợp tên tham số trùng nhau.

## 12. Chẩn đoán: cấu hình đúng cú pháp nhưng sai đường đi

### 12.1. Kiểm tra cấu hình trước khi áp dụng

~~~bash
nginx -V 2>&1
sudo nginx -t
sudo nginx -T
~~~

`nginx -V` cho biết phiên bản và tùy chọn build; `nginx -t` kiểm tra cú pháp và một số điều kiện mở file; `nginx -T` in nội dung cấu hình đã include để xác định server và location đang được khai báo. `nginx -T` có thể hiển thị thông tin nội bộ; chỉ chia sẻ bản đầu ra đã được kiểm tra phù hợp.

Nếu `nginx -t` PASS và người vận hành đã xác minh đúng binary/cấu hình cần triển khai, môi trường Linux dùng systemd có thể áp dụng bằng `sudo systemctl reload nginx`. Các hệ thống container và cài đặt thủ công có cơ chế reload khác nhau.

### 12.2. Dùng `curl` để quan sát redirect và backend

Các lệnh giả định Nginx nghe cổng 80 tại máy cục bộ và có `server_name app.example.test`:

~~~bash
# Chỉ xem response đầu tiên, không tự theo redirect
curl -i --resolve app.example.test:80:127.0.0.1 \
  http://app.example.test/old-home

# Xem Location khi chuyển HTTP sang HTTPS
curl -I --resolve app.example.test:80:127.0.0.1 \
  http://app.example.test/login

# Dùng GET để thấy content type/body của SPA hoặc API
curl -i --resolve app.example.test:80:127.0.0.1 \
  http://app.example.test/api/users?page=2
~~~

`curl -L` có thể tự đi theo redirect, khiến người kiểm tra dễ bỏ qua response 301/302/307/308 ban đầu. Vì vậy nên xem kết quả **không có `-L`** trước; sau đó mới kiểm tra toàn bộ chuỗi redirect. `curl -I` gửi HEAD, có thể không phản ánh chính xác đường xử lý GET/POST của ứng dụng.

### 12.3. Log request và upstream

Có thể định nghĩa log format ở context `http`:

~~~nginx
log_format uri_trace
    'request="$request" status=$status '
    'request_uri="$request_uri" uri="$uri" '
    'upstream="$upstream_addr" upstream_status="$upstream_status" '
    'request_time=$request_time upstream_time=$upstream_response_time';

server {
    listen 80;
    server_name app.example.test;
    access_log /var/log/nginx/uri-trace.log uri_trace;

    location /api/ {
        proxy_pass http://127.0.0.1:8080;
    }
}
~~~

`$request_uri` giúp theo dõi URI ban đầu, còn `$uri` cho biết URI hiện tại tại thời điểm log. Chúng hữu ích khi có rewrite hoặc internal redirect, nhưng **không phải lúc nào đủ để tái dựng mọi bước trung gian**; cần thêm error log, log ứng dụng và quan sát request ở backend.

Khi cần kiểm tra nội bộ của rewrite trong môi trường thử nghiệm, có thể dùng `rewrite_log on;` và mức `notice` trong `error_log` thích hợp. Tránh bật logging quá chi tiết kéo dài trên production vì có thể tăng dung lượng log hoặc chứa URI nhạy cảm.

### 12.4. Bảng tình huống lỗi

| Hiện tượng | Định hướng kiểm tra |
| --- | --- |
| Trình duyệt đổi URL bất ngờ | Có `return 3xx`, `rewrite ... redirect/permanent` hoặc redirect do backend |
| Backend nhận sai prefix URI | Dấu `/` trong `proxy_pass`, `rewrite` trước proxy hoặc loại location |
| `/dashboard` trả 404 dù SPA chạy | Document root, file `index.html` và `try_files` fallback |
| API không tồn tại nhưng trả HTML 200 | Fallback SPA đang bắt nhầm request API |
| Request cứ chuyển hướng qua lại | Quy tắc redirect ở Nginx/backend, proxy header và TLS termination |
| Nginx trả 500, log báo internal redirection cycle | Rewrite/try_files/index/error_page dẫn đến vòng lặp nội bộ |
| `/api/users?page=2` mất phân trang | Query bị loại khi rewrite hoặc upstream không nhận URI mong muốn |
| 502/504 sau `proxy_pass` | Backend, giao thức, IP/port, kết nối mạng hoặc timeout |

## 13. Bài tập dự đoán hành vi

### Bài 1 — Mỗi directive có tạo request thứ hai từ client?

Cho bốn đoạn cấu hình độc lập:

~~~nginx
# A
location = /a { return 301 /b; }

# B
location = /a { rewrite ^ /b last; }

# C
location = /a { try_files /missing.html /b; }

# D
location = /a { proxy_pass http://127.0.0.1:8080; }
~~~

Giả sử client yêu cầu `GET /a`, file `/missing.html` không tồn tại, backend hoạt động và `/b` có location hợp lệ.

| Phương án | Phân tích |
| --- | --- |
| A | Trả 301 với Location `/b`; client có thể gửi thêm request mới |
| B | Thay URI nội bộ thành `/b`; dùng `last` để chọn lại location, không tự sinh redirect ngoài |
| C | Không thấy file, fallback nội bộ tới `/b`; không tự gửi 3xx |
| D | Gửi HTTP tới backend trong cùng request của client; phản hồi cuối phụ thuộc backend |

### Bài 2 — Backend nhận URI nào?

Giả sử upstream là `127.0.0.1:8080` và mỗi phương án đứng độc lập:

~~~nginx
# A: giữ prefix
location /api/ {
    proxy_pass http://127.0.0.1:8080;
}

# B: bỏ prefix
location /api/ {
    proxy_pass http://127.0.0.1:8080/;
}

# C: đổi URI nội bộ trước khi proxy
location /api/ {
    rewrite ^/api/(.*)$ /v2/$1 break;
    proxy_pass http://127.0.0.1:8080;
}
~~~

Với `GET /api/users?active=1`, kết quả dự kiến:

| Phương án | Backend nhận |
| --- | --- |
| A | `/api/users?active=1` |
| B | `/users?active=1` |
| C | `/v2/users?active=1` |

Cả ba không tự trả redirect về client. Nếu backend cần URL `/users`, cấu hình B giải quyết bằng quy tắc URI của `proxy_pass`; không nhất thiết phải thêm `rewrite`.

### Bài 3 — Thiết kế Nginx cho frontend và API

Yêu cầu: dùng `app.example.test`; cổng 80 chuyển HTTPS; frontend SPA trong `/srv/www/spa`; backend API ở `127.0.0.1:8080` cần nhận URI bắt đầu bằng `/api/`. Với TLS và chứng chỉ đã được thiết lập phù hợp, phần định tuyến của server HTTPS có thể viết:

~~~nginx
# Đoạn cấu hình minh họa cần được đặt ở context http.
server {
    listen 80;
    server_name app.example.test;
    return 308 https://app.example.test$request_uri;
}

server {
    listen 443 ssl;
    server_name app.example.test;
    ssl_certificate /etc/nginx/tls/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/privkey.pem;

    root /srv/www/spa;
    index index.html;

    location /api/ {
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_pass http://127.0.0.1:8080;
    }

    location / {
        try_files $uri $uri/ /index.html;
    }
}
~~~

Phân tích:

1. HTTP client nhận 308 và có thể tạo request HTTPS mới.
2. Request HTTPS `/api/users` được proxy tới API và **giữ** prefix `/api/`.
3. Request HTTPS `/dashboard` không trùng tệp/thư mục thì fallback nội bộ tới `/index.html`.
4. Các file tĩnh tồn tại được phục vụ bởi Nginx; không cần gọi API.

Đoạn cấu hình là bài tập minh họa, chỉ chạy khi các tệp chứng chỉ, thư mục SPA và backend tồn tại. Triển khai thực tế cần bổ sung giới hạn tài nguyên, timeout, logging, header và chính sách bảo mật theo yêu cầu dịch vụ.

## 14. Nguyên tắc lựa chọn và kiểm tra

Khi gặp yêu cầu về "đổi đường dẫn", hãy hỏi **ai cần thấy đường dẫn mới** và **điều kiện nào quyết định đích**:

- Client phải biết URL mới: dùng **redirect HTTP**, thường là `return`; `rewrite ... permanent/redirect` nếu cần regex.
- Chỉ Nginx cần đổi URI để định tuyến: dùng `rewrite` với `last` hoặc `break`, hiểu rõ chuyện chọn lại `location`.
- Cần biết file tồn tại hay không: dùng `try_files`; xác định `root`/`alias` và URI fallback.
- Cần gửi request tới backend: dùng `proxy_pass`; chọn cách giữ hoặc bỏ tiền tố URI, cùng các header và timeout cần thiết.

Một chuỗi kiểm tra hữu ích là **request gốc → server/location ban đầu → directive thay đổi/kiểm tra URI → location hiệu lực → tệp hoặc upstream → status, Location và log → request thực nhận ở backend**. Chuỗi đó giúp phân biệt rõ một HTTP redirect với internal redirect, một quy tắc tra file với một quy tắc proxy, và tìm nguyên nhân khi Nginx trả 404, 500, 502 hoặc 504.
