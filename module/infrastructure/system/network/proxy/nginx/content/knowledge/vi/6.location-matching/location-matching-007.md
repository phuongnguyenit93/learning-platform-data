# Named location và chuyển xử lý nội bộ

## 1. Tình huống: khi Nginx cần chuyển sang cách xử lý khác

Một Nginx làm web server và reverse proxy thường nhận request ở một `server` block, tìm `location` phù hợp và bắt đầu xử lý. Nhưng cách xử lý ban đầu đôi khi không đem lại kết quả:

- Nginx tìm tệp tĩnh và **không thấy tệp**: cần chuyển request sang ứng dụng backend.
- Backend mới trả **404**: cần thử hệ thống cũ đang giữ một phần tài nguyên.
- Một request gặp lỗi upstream: cần trả trang bảo trì từ Nginx.
- Backend đã xác thực người dùng và muốn Nginx phục vụ tệp riêng tư thông qua một URI chỉ cho phép truy cập nội bộ.

Để biểu diễn bước chuyển xử lý đó, Nginx có **internal redirect** (chuyển hướng nội bộ) và một kiểu `location` đặc biệt là **named location**, khai báo bằng tên bắt đầu với `@`.

Ví dụ:

~~~nginx
server {
    listen 8080;
    server_name lab.example.test;
    root /srv/www/site;

    location / {
        try_files $uri $uri/ @app;
    }

    location @app {
        proxy_pass http://127.0.0.1:3000;
    }
}
~~~

Với `GET /catalog/42`, Nginx kiểm tra xem đường dẫn tương ứng có tệp hoặc thư mục trong `/srv/www/site` hay không. Nếu không, `try_files` chuyển xử lý **bên trong Nginx** sang `location @app`, nơi request được proxy tới ứng dụng cổng 3000. Trình duyệt vẫn yêu cầu `/catalog/42`; không nhận phản hồi HTTP 301/302 chỉ vì Nginx chọn `@app`.

Bài thuộc chương **Location** của mô-đun **NETWORK_PROXY_NGINX**. Hiểu đúng named location giúp thiết kế virtual host, routing theo URI, reverse proxy và upstream, đồng thời tránh lỗi khi tích hợp cache, TLS/HTTPS, WebSocket, gRPC, kiểm soát truy cập, rate limiting, logging và chẩn đoán backend.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **chọn location lần đầu**, **internal redirect đến URI** và **internal redirect đến named location**.
2. Giải thích cú pháp `location @name`, phạm vi hợp lệ và lý do client không thể gọi trực tiếp nó như một URL.
3. Dùng `try_files` và `error_page` để chuyển xử lý tới named location theo một điều kiện rõ ràng.
4. Đặt `proxy_pass` đúng cách bên trong named location, đặc biệt là quy tắc **không thêm phần URI** vào đích proxy.
5. Đánh giá status code, HTTP method, URI, header, truy cập nội bộ và nguy cơ vòng lặp khi chuyển xử lý.
6. Dùng `curl`, access log và error log để xác minh request đang đi theo nhánh nào.

## 2. Named location là gì?

Named location là một location được đặt tên bằng dấu `@`:

~~~nginx
location @fallback {
    proxy_pass http://127.0.0.1:3000;
}
~~~

Tên `@fallback` là **nhãn nội bộ trong cấu hình Nginx**, không phải một đường dẫn web. Nó không so khớp request URI theo quy tắc prefix, exact match hay regular expression như các location thông thường.

So sánh:

| Cú pháp | Ý nghĩa | Client có thể trực tiếp chọn bằng URL? |
| --- | --- | --- |
| `location /images/ { ... }` | So khớp tiền tố URI. | Có, khi request URI khớp và location được chọn. |
| `location = /health { ... }` | So khớp chính xác URI `/health`. | Có. |
| `location ~ \.php$ { ... }` | So khớp URI bằng regular expression. | Có, nếu thỏa quy tắc ưu tiên. |
| `location ^~ /assets/ { ... }` | Prefix được ưu tiên theo quy tắc `^~` để không tìm regex sau khi đã chọn prefix dài nhất dạng này. | Có. |
| `location @fallback { ... }` | Điểm đến nội bộ được gọi theo tên. | **Không**; chỉ qua cơ chế chuyển xử lý nội bộ phù hợp. |

Ví dụ, request bên ngoài `GET /@fallback` **không tự động đi vào** `location @fallback`. Nó là một request URI bình thường; Nginx có thể xử lý qua `location /`, một location khác hoặc trả lỗi tùy cấu hình.

### Vị trí khai báo

Named location thường được khai báo **trực tiếp bên trong một HTTP `server` block**, ở cùng cấp với các location khác:

~~~nginx
server {
    listen 8080;
    server_name example.test;

    location / {
        try_files $uri @backend;
    }

    location @backend {
        proxy_pass http://127.0.0.1:3000;
    }
}
~~~

Không khai báo `location @backend` ở ngữ cảnh `http` bên ngoài `server`; cũng không lồng nó bên trong một `location /` khác. Tên này có ý nghĩa trong server block chứa nó; không thể mặc định rằng các virtual host khác cùng dùng được một named location chỉ vì tên giống nhau.

Có thể đặt `location @backend` trước hoặc sau location gọi nó; điều quan trọng là cấu hình cuối cùng hợp lệ và tham chiếu đúng tên.

### Named location dùng để giải quyết việc gì?

Named location biểu diễn **một nhánh xử lý dự phòng hoặc xử lý nội bộ**. Thay vì tạo một URL giả như `/_fallback` rồi để Nginx thực hiện một vòng so khớp location mới, ta định nghĩa một tên rõ nghĩa, ví dụ `@app`, `@legacy` hoặc `@maintenance`.

Nó rất hữu ích khi muốn giữ ngữ cảnh request đang xử lý, dùng một tập directive nhất quán và tránh phơi bày một điểm vào dành riêng cho logic fallback.

## 3. Internal redirect khác external redirect thế nào?

Cả hai đều có thể được gọi là “chuyển hướng”, nhưng tác động tới client rất khác nhau.

~~~mermaid
flowchart LR
    C["Client: GET /orders/42"] --> N["Nginx: location /"]
    N -->|"try_files thất bại"| T["Chuyển xử lý nội bộ\nlocation @app"]
    T --> B["Backend"]
    B -->|"200 JSON"| N2["Nginx"]
    N2 -->|"HTTP 200 cho /orders/42"| C
~~~

Ở sơ đồ trên, client không thấy một bước điều hướng URL mới. Internal redirect là quyết định **phía server** nhằm tiếp tục xử lý cùng request.

Với external redirect, Nginx trả một status thuộc nhóm chuyển hướng và header `Location` để **client tự gửi request mới**:

~~~nginx
location = /old-page {
    return 301 /new-page;
}
~~~

Client có thể nhận:

~~~http
HTTP/1.1 301 Moved Permanently
Location: /new-page
~~~

| Tiêu chí | Internal redirect | External redirect |
| --- | --- | --- |
| Ai thực hiện chuyển hướng? | Nginx trong quá trình xử lý request. | Client sau khi nhận HTTP redirect. |
| Có cần request HTTP mới từ client không? | Không. | Thường có, nếu client làm theo `Location`. |
| URL hiển thị trên trình duyệt | Thường không đổi. | Có thể đổi sang URL mới. |
| HTTP status trung gian 301/302/307/308 | Không tự phát sinh vì chuyển xử lý nội bộ. | Có; status và `Location` báo client đổi đích. |
| Điểm đến | URI nội bộ hoặc named location. | Một URI/URL mà client có thể yêu cầu. |
| Ví dụ | `try_files $uri @app;`, `error_page 404 = @backup;` | `return 301 https://example.com$request_uri;` |

Một lần **`proxy_pass`** cũng không đồng nghĩa internal redirect: nó tạo hoặc sử dụng kết nối từ Nginx tới upstream để chuyển tiếp request. Trong ví dụ đầu, **`try_files`** gây chuyển xử lý nội bộ; **`proxy_pass`** trong `@app` mới thực hiện proxy tới backend.

## 4. Hai kiểu internal redirect: tới URI và tới named location

Xét ba phương án xử lý khi không tìm được tệp:

~~~nginx
# Phương án A: không tìm thấy thì trả lỗi.
location /a/ {
    try_files $uri =404;
}

# Phương án B: không tìm thấy thì chuyển tới URI /index.html.
location /b/ {
    try_files $uri /index.html;
}

# Phương án C: không tìm thấy thì chuyển tới named location @app.
location /c/ {
    try_files $uri @app;
}

location @app {
    proxy_pass http://127.0.0.1:3000;
}
~~~

Ở phương án **A**, Nginx cố tìm tệp và nếu không thấy thì trả 404, trừ khi có cơ chế xử lý lỗi khác được cấu hình.

Ở phương án **B**, tham số cuối là **URI** `/index.html`. Khi các đường dẫn trước đó không tồn tại, Nginx thực hiện internal redirect tới URI này và **tìm location tương ứng** để xử lý tiếp. Một location chính xác `location = /index.html` hoặc một location khác có thể được chọn.

Ở phương án **C**, tham số cuối là **tên** `@app`. Nginx chuyển trực tiếp vào named location tương ứng mà **không cần một vòng chọn location mới theo URI** cho bước chuyển này.

### Bảng so sánh

| Tham số cuối của `try_files` | Điều xảy ra khi không tìm được tệp | Tác động đến lựa chọn location |
| --- | --- | --- |
| `=404` | Trả mã lỗi 404 (hoặc xử lý qua cấu hình error page). | Không chọn một named location chỉ vì tên tồn tại. |
| `/index.html` | Internal redirect tới URI `/index.html`. | Thực hiện lựa chọn location cho URI mới. |
| `@app` | Internal redirect tới named location `@app`. | Đi thẳng vào location đã được đặt tên. |

Lưu ý: trong `try_files`, những tham số **trước tham số cuối** được hiểu là các đường dẫn/tài nguyên cần kiểm tra; chỉ tham số cuối mới là đích dự phòng dạng URI, named location hoặc mã lỗi. Những đường dẫn đó được kiểm tra dựa trên cấu hình `root` hoặc `alias` có hiệu lực.

### Khi tìm thấy tệp thì sao?

Ví dụ:

~~~nginx
root /srv/www/public;

location / {
    try_files $uri $uri/ @app;
}
~~~

Nếu file tồn tại, `try_files` chọn tài nguyên tương ứng và Nginx tiếp tục xử lý trong ngữ cảnh hiện tại theo quy tắc áp dụng. Một thư mục được chọn có thể kích hoạt module `index` và một internal redirect tiếp theo đến tệp chỉ mục; vì vậy không nên kết luận rằng mọi request tìm thấy `$uri/` đều hoàn tất trong cùng một location mà không có bước nào khác.

Nếu không có file **và** không có directory khớp, Nginx dùng `@app`.

## 5. `try_files` với named location: ưu tiên tài nguyên tĩnh, fallback về ứng dụng

Mẫu phổ biến cho ứng dụng có cả tệp tĩnh và route động:

~~~nginx
upstream web_app {
    server 127.0.0.1:3000;
}

server {
    listen 127.0.0.1:8080;
    server_name app.example.test;

    root /srv/www/app-public;
    index index.html;

    location / {
        try_files $uri $uri/ @app_backend;
    }

    location @app_backend {
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        proxy_pass http://web_app;
    }
}
~~~

Đoạn `upstream` phải nằm ở ngữ cảnh `http`. Đoạn `server` cũng nằm trong `http` và có thể được đặt trong tệp `*.conf` được include ở ngữ cảnh đó.

### Luồng xử lý minh họa

Giả sử thư mục `/srv/www/app-public` có `styles.css` và `index.html`, backend xử lý `/products/42`:

| Request | Kiểm tra qua `try_files` | Kết quả |
| --- | --- | --- |
| `GET /styles.css` | Có tệp `/srv/www/app-public/styles.css`. | Nginx trả tệp trực tiếp. |
| `GET /products/42` | Không có file/directory tương ứng. | Chuyển nội bộ tới `@app_backend` rồi proxy đến ứng dụng. |
| `GET /` | Thư mục root có thể tồn tại. | Có thể tiếp tục qua `index` để xử lý `/index.html`; không nhất thiết qua `@app_backend`. |
| `GET /unknown.png` | Nếu không có tệp phù hợp. | Cũng có thể đi tới backend; chính sách này cần được cân nhắc. |

**Điểm dễ bỏ qua:** với cấu hình trên, một asset thiếu như `/unknown.png` có thể bị chuyển tới backend. Nếu ứng dụng trả trang HTML 200 cho mọi route không tồn tại, client có thể nhận HTML thay vì 404 cho ảnh hoặc JavaScript.

Để các asset bắt buộc tồn tại được trả 404, có thể đặt thêm chính sách riêng:

~~~nginx
location ~* \.(?:css|js|png|jpg|jpeg|svg|ico)$ {
    try_files $uri =404;
}
~~~

Regex location này chỉ là ví dụ. Nó có thể được so khớp theo cơ chế ưu tiên location của Nginx, nên cần xem xét các prefix location `^~`, những regex khác và quy tắc URL thực tế trước khi áp dụng. Không mặc định mọi file có đuôi tương tự đều là tài nguyên tĩnh công khai.

### Một lệnh thay đổi hậu tố `proxy_pass` có thể làm hỏng cấu hình

**Đúng trong named location:**

~~~nginx
location @app_backend {
    proxy_pass http://web_app;
}
~~~

**Sai trong named location:**

~~~nginx
location @app_backend {
    proxy_pass http://web_app/;
}
~~~

Dấu `/` ở cuối ví dụ thứ hai tạo ra **phần URI** của `proxy_pass`. Nginx không cho phép `proxy_pass` có phần URI trong **named location**, vì tại đó không có một đoạn URI prefix của location để thay thế theo cách thông thường. `nginx -t` có thể báo lỗi tương ứng: `"proxy_pass" cannot have URI part in location given by regular expression, or inside named location...`

Hãy nhớ phân biệt:

- `proxy_pass http://web_app;`: không kèm phần URI, dùng được trong named location.
- `proxy_pass http://web_app/;`: có phần URI `/`, **không dùng** trong named location.
- Một `location /api/` thông thường có thể dùng dạng có hoặc không có URI, nhưng cách ánh xạ đường dẫn của hai dạng sẽ khác nhau.

Nếu backend cần bỏ prefix `/api/` hoặc chuẩn hóa một URI nào đó, hãy thiết kế rõ quy tắc URI ở một location bình thường hoặc dùng cơ chế rewrite thích hợp và kiểm tra request thật. Đừng sửa bằng cách tự thêm `/` vào `proxy_pass` trong named location.

## 6. `error_page` chuyển sang named location: cơ chế fallback theo lỗi

`try_files` quyết định nhánh dự phòng dựa vào **tệp/thư mục**. `error_page` cho phép quyết định nhánh xử lý dựa trên **HTTP status** do Nginx hoặc một module tạo ra.

Một trường hợp thường gặp: API phiên bản mới không biết một số resource cũ, nên Nginx thử tiếp ứng dụng legacy khi nhận 404.

~~~nginx
upstream api_new {
    server 127.0.0.1:4000;
}

upstream api_legacy {
    server 127.0.0.1:4001;
}

server {
    listen 127.0.0.1:8080;
    server_name api.example.test;

    location /v1/ {
        proxy_pass http://api_new;

        # Cho phép Nginx xử lý status phù hợp từ upstream.
        proxy_intercept_errors on;
        error_page 404 = @legacy;
    }

    location @legacy {
        proxy_set_header Host $host;
        proxy_pass http://api_legacy;
    }
}
~~~

Khi backend `api_new` trả 404 cho request `GET /v1/old-item` và `proxy_intercept_errors on` có hiệu lực, Nginx có thể dùng `error_page` để chuyển xử lý nội bộ sang `@legacy`. Named location gọi ứng dụng cũ để lấy response thay thế. Nếu ứng dụng cũ trả 200, client có thể nhận 200; nếu ứng dụng cũ trả 404, client nhận lỗi tương ứng theo cấu hình.

~~~mermaid
flowchart TD
    R["GET /v1/old-item"] --> L["location /v1/"]
    L --> N["proxy_pass api_new"]
    N --> S{"Status upstream?"}
    S -->|"200"| OK["Trả response cho client"]
    S -->|"404, được intercept"| E["error_page 404 = @legacy"]
    E --> NL["location @legacy"]
    NL --> OL["proxy_pass api_legacy"]
    OL --> OUT["Trả status/response của nhánh dự phòng"]
    S -->|"Lỗi khác"| DEF["Xử lý theo chính sách lỗi hiện có"]
~~~

### Vì sao cần dấu `=`?

Cú pháp:

~~~nginx
error_page 404 = @legacy;
~~~

Yêu cầu Nginx dùng **status do nhánh xử lý mới quyết định**, thay vì giữ nguyên status lỗi ban đầu theo mặc định. Khi `@legacy` proxy và backend cũ trả 200, Nginx có thể trả 200. Khi nhánh này trả 404 hoặc 503, client có thể nhận chính status đó.

Đặt cạnh đó:

~~~nginx
error_page 404 /404.html;
~~~

Đây là cách dùng URI nội bộ để hiển thị nội dung lỗi và thông thường giữ status 404. Những dạng `error_page ... =200 ...` có thể thiết lập status cụ thể; không nên nhầm chúng với việc nhảy vào named location.

### Phân biệt lỗi do Nginx và lỗi trả từ upstream

Nếu Nginx **tự tạo** response lỗi như 502 vì kết nối backend thất bại, `error_page` có thể xử lý theo cấu hình. Nhưng để Nginx **chặn và xử lý** những response lỗi HTTP từ upstream thay vì chuyển thẳng chúng về client, với HTTP proxy thường cần bật:

~~~nginx
proxy_intercept_errors on;
~~~

Directive này cho phép xử lý những response upstream có status đủ điều kiện (từ 300 trở lên) theo `error_page`, nếu có cấu hình tương ứng. Nếu không bật, upstream trả 404 thường được chuyển về client trực tiếp và nhánh `@legacy` có thể không được chạy.

**Cẩn trọng với method có side effect:** mẫu thử API mới rồi fallback API cũ phù hợp nhất với request đọc như GET/HEAD. Với POST, PATCH hoặc những thao tác có tác dụng phụ, việc thử hai backend có thể khiến xử lý bị lặp hoặc thiếu nhất quán. Một request nhận 404 không luôn có nghĩa nó chưa tạo tác dụng phụ. Thiết kế routing và idempotency cần giải quyết trước khi dùng fallback tự động cho các phương thức ghi.

## 7. Chuyển xử lý tới trang bảo trì hoặc handler lỗi

Một hệ thống dùng reverse proxy có thể cần trả status 503 rõ ràng khi backend không sẵn sàng:

~~~nginx
server {
    listen 127.0.0.1:8080;
    server_name app.example.test;

    location / {
        proxy_pass http://127.0.0.1:3000;
        proxy_intercept_errors on;
        error_page 502 503 504 = @maintenance;
    }

    location @maintenance {
        default_type text/plain;
        add_header Cache-Control "no-store" always;
        return 503 "Service temporarily unavailable\n";
    }
}
~~~

Ở ví dụ này, nếu request tạo lỗi phù hợp, Nginx sẽ chuyển đến named location `@maintenance` để phát response 503 có body có chủ đích. Đừng trả **200 OK** cho một lỗi backend nghiêm trọng chỉ để hiển thị trang bảo trì; làm vậy có thể khiến client, monitor và cache hiểu sai sức khỏe dịch vụ.

Phân biệt hai cơ chế khôi phục:

| Cơ chế | Mục tiêu | Ví dụ |
| --- | --- | --- |
| `proxy_next_upstream` | Thử lại với **backend khác trong nhóm upstream** khi điều kiện được cấu hình cho phép. | Một replica API mất kết nối. |
| `error_page ... = @maintenance` | Xử lý response lỗi bằng **nhánh nội bộ riêng** sau khi lỗi đã được tạo/chặn. | Trả trang hoặc status bảo trì. |

`proxy_next_upstream` không có nghĩa mọi request, mọi status và mọi request body đều được thử lại an toàn. Việc retry phụ thuộc điều kiện, số lần thử, thời gian, cách request được gửi và khả năng xử lý lặp. Named location cũng không tự tạo health check hay cơ chế cân bằng tải.

## 8. URI, HTTP method và biến request khi internal redirect

Đây là một trong những phần cần đọc kỹ khi debug.

### `$request_uri` và `$uri`

Trong Nginx:

- `$request_uri` thường biểu diễn URI gốc của request mà client gửi, **kèm query string**.
- `$uri` là URI hiện tại được chuẩn hóa để Nginx xử lý, **không bao gồm query string**; nó có thể thay đổi do rewrite hoặc internal redirect tới một URI khác.
- `$args` chứa query string hiện tại; có thể thay đổi khi cấu hình sửa tham số.

Ví dụ client gửi:

~~~http
GET /articles/42?lang=vi HTTP/1.1
Host: app.example.test
~~~

Khi chưa có rewrite, ta thường thấy:

~~~text
$request_uri = /articles/42?lang=vi
$uri         = /articles/42
$args        = lang=vi
~~~

Nếu `try_files` chuyển sang `@app`, nhánh mang tên này được chọn **không dựa vào một URI mới như `/fallback`**. Trong trường hợp cơ bản không có rewrite, Nginx vẫn xử lý đường dẫn request gốc khi `proxy_pass` không thêm phần URI. Nếu trước đó cấu hình đã rewrite URI, hành vi URI gửi upstream có thể khác và phải kiểm tra theo cơ chế thực tế của `proxy_pass`.

Nếu `try_files` chuyển sang `/index.html`, Nginx thực hiện internal redirect đến **URI mới** và tìm lại location. Khi đó `$uri` có thể là `/index.html`, trong khi `$request_uri` vẫn cho biết request ban đầu.

### Named location và HTTP method

Một điểm quan trọng của `error_page`:

- Khi xử lý lỗi bằng một **URI thông thường** trong `error_page`, Nginx đổi request method thành **GET** đối với các method khác GET và HEAD.
- Khi chuyển đến một **named location** như `@fallback` qua `error_page`, Nginx **không tự đổi method và URI** theo cách đó.

So sánh hai mẫu:

~~~nginx
# Chuyển tới URI; có hành vi đổi method của error_page.
error_page 404 /fallback.html;

# Chuyển tới named location; method/URI của request không bị đổi
# chỉ vì bước error_page này.
error_page 404 = @fallback;
~~~

Điều này có ý nghĩa lớn với POST/PUT: named location không tự biến một request có side effect thành GET, nên nếu nó proxy tới backend khác thì backend đó vẫn có thể nhận method ban đầu. Đây là lý do phải xem xét an toàn của fallback và tránh tạo lệnh ghi dữ liệu hai lần.

**Không suy rộng** quy tắc đổi method của `error_page` sang tất cả cơ chế internal redirect của Nginx; mỗi directive có ngữ nghĩa riêng. Muốn biết chính xác upstream nhận method và URI nào, hãy quan sát log ở backend hoặc tạo endpoint echo trong môi trường lab.

## 9. Named location có giống `internal` location không?

Nginx có cả cú pháp named location và directive `internal`. Chúng liên quan đến xử lý bên trong nhưng **khác nhau**.

### Named location: gọi theo tên

~~~nginx
location @backend {
    proxy_pass http://127.0.0.1:3000;
}
~~~

`@backend` không được lựa chọn bằng URL trực tiếp. Nó là đích cho những cơ chế internal redirect hỗ trợ named location.

### URI location có `internal`: vẫn có một đường dẫn URI

~~~nginx
location /_protected_files/ {
    internal;
    alias /srv/private-files/;
}
~~~

Tại đây `/_protected_files/report.pdf` là **một URI cụ thể**, nhưng directive `internal` ngăn client bên ngoài truy cập trực tiếp vào location đó. Nginx có thể phục vụ URI ấy khi có internal redirect được phép, chẳng hạn từ header `X-Accel-Redirect` do một backend trả về sau khi thực hiện xác thực.

Ví dụ minh họa luồng cấp quyền:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant N as Nginx
    participant A as Backend xác thực
    C->>N: GET /download/42
    N->>A: Proxy request
    A-->>N: X-Accel-Redirect: /_protected_files/42.pdf
    N->>N: Internal redirect đến URI nội bộ
    N-->>C: Nội dung tệp nếu đủ điều kiện và cấu hình đúng
~~~

Backend phải chỉ trả `X-Accel-Redirect` sau khi đã xác định request được quyền tải; Nginx cần kiểm tra quyền filesystem và bảo vệ đường dẫn phù hợp. Không coi tên đường dẫn “ẩn” là cơ chế xác thực.

So sánh:

| Đặc điểm | `location @backend` | `location /_protected_files/ { internal; }` |
| --- | --- | --- |
| Định danh | Tên nội bộ `@backend`. | URI prefix `/_protected_files/`. |
| Có so khớp URL bên ngoài? | Không. | Có thể trùng URI nhưng Nginx chặn request ngoài vì `internal`. |
| Đích thường gặp | `try_files`, `error_page`. | Internal redirect tới URI, ví dụ `X-Accel-Redirect`, `error_page`. |
| `proxy_pass` có phần URI ở đích? | Không được phép trong named location. | Phụ thuộc loại location/điều kiện khác; URI prefix thông thường có quy tắc riêng. |
| Ứng dụng điển hình | Fallback sang backend hoặc handler lỗi. | Tệp/tài nguyên chỉ phục vụ sau bước xử lý nội bộ. |

Không nên coi việc chuyển request sang location khác là **tự động bảo đảm chính sách bảo mật**. Access control, rate limiting, xác thực và header inheritance phụ thuộc location thực sự xử lý request. Cần kiểm tra các directive áp dụng trên đường đi tới named location và endpoint backend.

## 10. `rewrite`, `return` và internal redirect: chọn đúng công cụ

Nginx có nhiều cách thay đổi đường xử lý:

| Công cụ | Vai trò chính | Ví dụ |
| --- | --- | --- |
| `try_files` | Kiểm tra sự tồn tại của file/directory; khi không thấy dùng URI, named location hoặc mã lỗi. | `try_files $uri $uri/ @app;` |
| `error_page` | Xử lý theo status lỗi, có thể chuyển nội bộ tới URI hoặc named location. | `error_page 404 = @legacy;` |
| `rewrite ... last` | Thay URI và bắt đầu vòng tìm location mới cho URI được rewrite. | `rewrite ^/old/(.*)$ /new/$1 last;` |
| `rewrite ... break` | Thay URI nhưng tiếp tục xử lý trong location hiện tại theo quy tắc rewrite. | `rewrite ^/api/(.*)$ /$1 break;` |
| `return 301 ...` | Gửi response redirect ra client. | `return 301 https://example.test$request_uri;` |
| `proxy_pass` | Chuyển request HTTP tới upstream. | `proxy_pass http://app_backend;` |
| `X-Accel-Redirect` | Header từ backend yêu cầu Nginx xử lý URI nội bộ. | `X-Accel-Redirect: /_private/report.pdf` |

Nhiều kỹ thuật trên đều có chữ “redirect”, nhưng **không thay thế tự do cho nhau**. Ví dụ `rewrite ... last` tìm location theo URI mới; nó không phải cách thông thường để “gọi trực tiếp `@backend`”. Muốn chuyển sang named location khi tệp thiếu, dùng `try_files ... @backend`; khi status lỗi phù hợp, dùng `error_page ... = @backend`.

### Vòng lặp internal redirect

Nếu một cấu hình chuyển URI hoặc xử lý lỗi lặp đi lặp lại không có điều kiện dừng, Nginx có thể phát hiện **internal redirection cycle** và trả 500. Nginx giới hạn số lần internal redirect cho một request để tránh vòng lặp vô hạn.

Một dạng lỗi suy luận:

~~~nginx
location / {
    try_files $uri /index.html;
}

location = /index.html {
    # Cấu hình minh họa lỗi nếu tệp index.html không thực sự tồn tại.
    try_files /missing-file /index.html;
}
~~~

Nếu đường dẫn cuối tiếp tục dẫn về cùng URI mà tài nguyên vẫn không được tìm thấy, request có thể mắc vòng internal redirect. Cấu hình cụ thể có thể thay đổi tùy tệp hiện có và các location khác.

Khi error log ghi `rewrite or internal redirection cycle`, hãy lần theo `try_files`, `error_page`, `rewrite`, `index` và các URI liên quan. **Không** khắc phục bằng cách tăng ngưỡng vòng lặp nếu chưa sửa được logic chuyển xử lý.

## 11. Bài thực hành: xác minh named location với Nginx và hai backend

Mục tiêu: dùng một virtual host thử nghiệm để phân biệt ba hành vi:

1. File tĩnh tồn tại được Nginx phục vụ trực tiếp.
2. File không tồn tại được chuyển nội bộ tới `@web_app`.
3. Request vào route API được proxy trực tiếp, không đi qua `@web_app`.

### 11.1. Chuẩn bị môi trường

Giả định:

- Nginx đã cài và có quyền quản lý cấu hình.
- Cấu hình được nạp bên trong `http`; không có server block khác chiếm cùng listener `127.0.0.1:8080 default_server`.
- Thư mục `/srv/nginx/named-lab/public` tồn tại, có một tệp `hello.txt` và worker Nginx có quyền đọc.
- Ứng dụng web ở `127.0.0.1:3000` có thể trả response cho URI `/dynamic`.
- Ứng dụng API ở `127.0.0.1:4000` có thể trả response cho URI `/api/health`.

Các điều kiện trên là mô hình lab; nếu backend chưa chạy, bạn vẫn có thể kiểm tra đường đi thông qua status `502` và error log, nhưng không thể kết luận nhánh proxy hoạt động hoàn toàn.

### 11.2. Cấu hình đầy đủ minh họa

Đặt các khối bên dưới trong ngữ cảnh `http` thích hợp (ví dụ tệp `conf.d/named-lab.conf` khi đã xác minh `nginx.conf` include `conf.d/*.conf`):

~~~nginx
# Đặt ở context http.
upstream web_app {
    server 127.0.0.1:3000;
}

upstream api_app {
    server 127.0.0.1:4000;
}

log_format named_trace
    'host=$host method=$request_method '
    'original="$request_uri" current="$uri" '
    'status=$status upstream=$upstream_addr '
    'upstream_status=$upstream_status '
    'time=$request_time upstream_time=$upstream_response_time';

server {
    listen 127.0.0.1:8080;
    server_name named.example.test;

    root /srv/nginx/named-lab/public;
    access_log /var/log/nginx/named-lab-access.log named_trace;
    error_log /var/log/nginx/named-lab-error.log warn;

    # Route chỉ kiểm tra Nginx, không cần backend.
    location = /health-nginx {
        default_type text/plain;
        return 200 "nginx-ok\n";
    }

    # API được proxy trực tiếp.
    location ^~ /api/ {
        proxy_set_header Host $host;
        proxy_pass http://api_app;
    }

    # File tĩnh trước, ứng dụng web khi không tìm được file.
    location / {
        try_files $uri $uri/ @web_fallback;
    }

    # Nhánh internal fallback theo tên.
    location @web_fallback {
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        proxy_pass http://web_app;
    }
}
~~~

Điểm cần xác nhận:

- `location ^~ /api/` giúp các URI `/api/…` dùng route API cụ thể và tránh bị regex location khác ghi đè trong các tình huống phù hợp.
- `location /` là nhánh tổng quát để tìm file; nó chỉ gọi `@web_fallback` khi các lựa chọn của `try_files` không khớp.
- `@web_fallback` được đặt cùng cấp với `location /` và không có URI suffix trong `proxy_pass`.
- Tên `named.example.test` được chọn khi client gửi đúng Host trên listener lab.
- `root` dùng để tìm file tĩnh, không tự thay đổi đích proxy; `proxy_pass` chọn backend ở các location riêng.

### 11.3. Kiểm tra cấu hình trước khi nạp

Trên máy có systemd quản lý instance đang thử:

~~~bash
sudo nginx -t
sudo systemctl reload nginx
~~~

**Chỉ thực hiện reload khi `nginx -t` thành công.** Nếu dịch vụ chưa chạy, khởi động theo quy trình vận hành sau khi kiểm tra cấu hình. Với container, dùng cơ chế quản lý Nginx phù hợp thay vì mặc định có systemd.

Có thể xem Nginx đang lắng nghe:

~~~bash
sudo ss -ltnp
~~~

Tìm listener `127.0.0.1:8080`. Nếu cấu hình nằm trong một instance Nginx dùng tệp cấu hình riêng, phải xác định `nginx -t` kiểm tra đúng instance đó.

### 11.4. Gửi request tới đúng virtual host

~~~bash
# Nhánh Nginx tự trả, không cần backend.
curl -i --resolve named.example.test:8080:127.0.0.1 \
  http://named.example.test:8080/health-nginx

# Tệp tĩnh đã chuẩn bị.
curl -i --resolve named.example.test:8080:127.0.0.1 \
  http://named.example.test:8080/hello.txt

# Không có file: chuyển nội bộ qua @web_fallback.
curl -i --resolve named.example.test:8080:127.0.0.1 \
  http://named.example.test:8080/dynamic?lang=vi

# Route API: proxy trực tiếp, không qua @web_fallback.
curl -i --resolve named.example.test:8080:127.0.0.1 \
  http://named.example.test:8080/api/health
~~~

Không cần thay đổi DNS công khai; `--resolve` giữ hostname ở URL/HTTP Host và chỉ ánh xạ IP/cổng cho lần thử. Backend phải thực sự cung cấp các endpoint minh họa nếu muốn nhận HTTP 200.

### 11.5. Đọc kết quả

| Request | Nhánh dự kiến | Dấu hiệu |
| --- | --- | --- |
| `/health-nginx` | `location = /health-nginx` | 200 do Nginx trả, `$upstream_addr` thường là `-`. |
| `/hello.txt` | `location /`, file có thật | Nội dung tệp, thường không có upstream. |
| `/dynamic?lang=vi` | `location /` → `@web_fallback` → `web_app` | `$upstream_addr` chứa địa chỉ backend web; URI công khai không đổi trên client. |
| `/api/health` | `location ^~ /api/` → `api_app` | `$upstream_addr` chứa địa chỉ backend API. |

Nếu `/dynamic` trả 502 vì web backend chưa chạy, bản thân 502 không chứng minh một lỗi chọn location. Kết hợp log upstream và error log để phân biệt: Nginx có thể đã chuyển đúng vào `@web_fallback` nhưng không kết nối được tới cổng 3000.

Một công cụ bổ sung:

~~~bash
sudo tail -n 50 /var/log/nginx/named-lab-access.log
sudo tail -n 50 /var/log/nginx/named-lab-error.log
~~~

Khi `$request_uri` và `$uri` khác nhau, hãy tìm xem có rewrite hoặc internal redirect tới URI trong chuỗi xử lý hay không. `$upstream_addr` có thể có nhiều phần tử nếu đã thử nhiều backend; cần đọc cùng `$upstream_status` và error log.

## 12. Chẩn đoán các lỗi điển hình

| Hiện tượng | Nguyên nhân có thể | Kiểm tra |
| --- | --- | --- |
| `nginx -t` báo `"proxy_pass" cannot have URI part ... named location` | Thêm `/` hoặc path sau host trong `proxy_pass` của `@name`. | Bỏ phần URI trong `proxy_pass` của named location, kiểm tra lại ánh xạ URI thực tế. |
| `try_files` luôn chuyển vào backend | `root`/`alias` sai, tệp không tồn tại, quyền đọc/đường dẫn không phù hợp, hoặc logic file kiểm tra sai. | Kiểm tra root, tên file, quyền filesystem và error log. |
| Request tới `/@app` không vào `@app` | Named location không phải URL route. | Xem `try_files`/`error_page` gọi `@app` từ đâu. |
| API 404 nhưng nhánh `@legacy` không chạy | Upstream 404 chưa được intercept hoặc `error_page` không áp dụng đúng location. | Kiểm tra `proxy_intercept_errors on`, status upstream và phạm vi cấu hình. |
| API POST được gửi thêm tới backend khác | Fallback qua named location giữ method, có thể lặp thao tác. | Rà soát idempotency, route, side effect và điều kiện fallback. |
| Không thấy file `index.html` dù file tồn tại | Cấu hình `root`, `index` hoặc location khác gây chuyển xử lý tiếp. | Đọc log và xem mapping file/URI, `nginx -T`. |
| Nginx trả 500 với `internal redirection cycle` | Các nhánh URI/error/rewrite quay lại nhau. | Lần theo `try_files`, `error_page`, `rewrite`, `index` và ngừng vòng lặp. |
| Nhánh fallback trả 200 nhưng client cần 503 | Handler lỗi che mất status lỗi thật. | Dùng status phù hợp, ví dụ `return 503` trong `@maintenance`. |
| `$uri` khác `$request_uri` | Rewrite hoặc nội bộ chuyển sang URI mới, hoặc chuẩn hóa URI. | Ghi cả hai biến và tìm directive thay URI. |
| Cấu hình HTTP hoạt động nhưng WebSocket/gRPC lỗi | Named location có proxy config chưa phù hợp giao thức/backend. | Với WebSocket kiểm tra Upgrade/Connection và timeout; với gRPC kiểm tra `grpc_pass`, HTTP/2 và client chuyên dụng. |
| Tính năng rate limit hoặc xác thực không áp dụng như dự kiến | Named location là một context riêng; chính sách/khả năng kế thừa thay đổi. | Kiểm tra `limit_req`, `auth_request`, `allow`/`deny`, header và nơi directive được đặt. |
| Fallback sau proxy cache cho kết quả khó hiểu | Response có thể lấy từ cache hoặc được cache theo key/chính sách không mong muốn. | Đối chiếu `$upstream_cache_status`, `proxy_cache_key` và điều kiện cache. |

### Sử dụng log để xác định nhánh xử lý

Ở ngữ cảnh `http` có thể thêm định dạng log:

~~~nginx
log_format routing_debug
    'host=$host method=$request_method '
    'original=$request_uri current=$uri '
    'status=$status upstream=$upstream_addr '
    'upstream_status=$upstream_status';
~~~

Trong server block, áp dụng:

~~~nginx
access_log /var/log/nginx/routing-debug.log routing_debug;
~~~

Biến `$upstream_addr` cho biết backend mà request đã kết nối tới, nhưng không ghi trực tiếp tên `@web_fallback`. Nếu cần xác nhận chắc chắn named location đã được thực thi, có thể đặt một **header chẩn đoán nội bộ** hoặc cấu hình log riêng trong môi trường lab, rồi gỡ bỏ trước khi xuất bản. Đừng gắn nhãn debug công khai tiết lộ nội bộ hệ thống hoặc thông tin nhạy cảm.

Với `error_page` fallback, log `$upstream_status` có thể phản ánh nhiều lần xử lý upstream. Cần kết hợp cả status client `$status` và bản ghi backend, không quy mọi HTTP 200 là request đã được backend đầu tiên xử lý thành công.

## 13. Những lưu ý khi kết hợp chức năng nâng cao

### 13.1. Virtual host và named location

Named location thuộc **HTTP server block**. Nếu bạn có `app.example.test` và `api.example.test`, cùng tên `@fallback` ở hai block không làm chúng tự động chia sẻ cấu hình hoặc backend. Trước khi debug fallback, phải xác minh request đã vào **đúng server block** theo `listen` và `server_name`.

Với HTTPS, SNI giúp chọn chứng chỉ trong TLS handshake trước giai đoạn xử lý HTTP. Named location không tham gia chọn certificate, nên lỗi chứng chỉ, SNI hoặc DNS không được giải quyết bằng `try_files ... @fallback`.

### 13.2. Quy tắc kế thừa cấu hình

Named location có thể có cấu hình riêng cho `proxy_set_header`, `proxy_read_timeout`, `auth_request`, `limit_req`, cache và logging. Nhiều directive có quy tắc kế thừa theo context; một directive có mặt ở location ban đầu không tự động bảo đảm nó cũng được áp dụng ở location đích.

Đặc biệt, khi một named location nhận request sau khi xử lý xác thực, hãy kiểm tra liệu location đích có cần xác thực hoặc kiểm soát truy cập bổ sung hay không. Nếu dựa vào header nhận từ proxy trước, chỉ tin những nguồn đã được xác định đáng tin cậy. Không giả định “nội bộ” đồng nghĩa “đã được cấp quyền”.

### 13.3. Cache và tài nguyên tĩnh

Nếu dùng `try_files` để ưu tiên tệp tĩnh trước backend, Nginx có thể xử lý file nhanh và không tốn request upstream. Nhưng chính sách cache ở Nginx/backend, đặc biệt với response cá nhân hóa hoặc endpoint có cookie, phải được đánh giá riêng. Named location không tự bảo đảm cache key an toàn hoặc phân biệt người dùng.

### 13.4. WebSocket, gRPC và request dài

Nếu named location dùng để chuyển WebSocket tới backend, cần bảo đảm các directive phiên bản HTTP, header `Upgrade`/`Connection`, timeout và đường chuyển tiếp thích hợp. Nếu backend dùng gRPC, cần cấu hình `grpc_pass` ở context được hỗ trợ và giao thức HTTP/2 phù hợp; không mặc định `proxy_pass` HTTP thường sẽ thay thế được.

Ngay cả khi fallback hoạt động với request GET ngắn, kết nối dài hoặc stream có thể không phù hợp với cơ chế thử lại sau lỗi. Hãy thử bằng client thực tế và xác định thời điểm response đã bắt đầu được gửi trước khi cho phép retry.

## 14. Câu hỏi và bài tập tự kiểm tra

**Câu 1.** `location @app` có được lựa chọn trực tiếp bằng request `GET /@app` không? Vì sao?

**Câu 2.** Trong `try_files $uri $uri/ @backend;`, Nginx làm gì nếu file tồn tại, và làm gì nếu không có cả file lẫn thư mục phù hợp?

**Câu 3.** Phân biệt `try_files $uri /index.html;` với `try_files $uri @app;` về vòng lựa chọn location.

**Câu 4.** Tại sao `proxy_pass http://backend/;` trong named location có thể làm `nginx -t` thất bại, còn `proxy_pass http://backend;` lại phù hợp?

**Câu 5.** Với `error_page 404 = @legacy;` và `proxy_intercept_errors on;`, backend chính trả 404, backend legacy trả 200. Status client có thể nhận là bao nhiêu?

**Câu 6.** Vì sao dùng nhánh `@legacy` cho POST tạo đơn hàng có rủi ro hơn GET đọc thông tin?

**Câu 7.** Khi dùng `error_page 404 /fallback.html;`, HTTP method của request không phải GET/HEAD có thể bị thay đổi thế nào? Và điều gì khác với chuyển đến `@fallback`?

**Câu 8.** `location /_private/ { internal; ... }` khác gì `location @private { ... }` về cách định danh đích?

**Câu 9.** Một request `/missing.js` không có tệp nhưng được backend trả HTML 200. Đây có thể là hậu quả của cấu hình nào, và nên điều chỉnh ra sao?

**Câu 10.** Nếu error log ghi `rewrite or internal redirection cycle`, nên kiểm tra những directive nào?

**Câu 11.** Vì sao chỉ có `$upstream_addr` trong access log chưa đủ chứng minh request đã đi vào một named location cụ thể?

**Câu 12.** Khi fallback hoạt động trong một server block HTTPS nhưng client nhận sai certificate, việc đổi `@fallback` có thể giải quyết lỗi chứng chỉ không?

### Đáp án tham khảo

1. **Không.** `@app` là tên đích nội bộ, không phải một URI route được Nginx so khớp với request ngoài.
2. Nếu file/directory có thật thì tiếp tục xử lý theo ngữ cảnh phù hợp; nếu tất cả đều không khớp thì chuyển nội bộ tới `@backend`.
3. `/index.html` là URI nội bộ, kéo theo chọn location cho URI mới; `@app` đi thẳng tới named location.
4. Named location không có prefix URI cụ thể để thay thế, nên `proxy_pass` không được mang phần URI như dấu `/` sau host.
5. Có thể **200**, vì dấu `=` trong `error_page` cho phép dùng status do nhánh xử lý mới xác định.
6. Named location giữ method cho xử lý lỗi theo tên; việc gửi request ghi sang backend thứ hai có thể gây tác dụng phụ hoặc lặp thao tác.
7. Với URI error page, Nginx đổi method khác GET/HEAD thành GET; với named location, bước chuyển đó không tự đổi method và URI.
8. `@private` được gọi bằng tên; `/_private/` là URI bình thường nhưng directive `internal` chặn client truy cập trực tiếp.
9. Có thể do `try_files $uri $uri/ @app` fallback mọi file thiếu. Thêm chính sách asset cụ thể như `try_files $uri =404` nếu contract yêu cầu.
10. Kiểm tra `try_files`, `error_page`, `rewrite`, `index` và các URI có thể lặp.
11. Biến này chỉ hiện backend; nhiều route/location khác nhau có thể cùng proxy tới backend đó. Cần log hoặc marker trong môi trường lab để xác minh nhánh.
12. **Không.** Certificate/SNI được xử lý trước giai đoạn HTTP routing và named location; cần sửa cấu hình TLS/virtual host.

Named location là công cụ để diễn đạt **bước xử lý kế tiếp của một request đã được Nginx tiếp nhận**. Khi thiết kế hoặc gỡ lỗi, hãy xác định rõ: request vào đúng `server` block chưa, location ban đầu là gì, điều kiện nào kích hoạt internal redirect, nó chuyển tới **URI hay `@name`**, và handler cuối cùng trả status/response nào. Cách suy luận đó giúp vận hành reverse proxy, web server và các backend nhất quán hơn mà không nhầm lẫn giữa chuyển xử lý nội bộ và redirect gửi cho client.
