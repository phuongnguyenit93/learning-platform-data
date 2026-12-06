# Internal redirect và việc tìm lại `location` trong Nginx

Trong chương **Location** của module **NETWORK_PROXY_NGINX**, việc tìm được một block `location` **chưa chắc là kết thúc quá trình định tuyến**. Khi xử lý một HTTP request, Nginx có thể thực hiện **internal redirect** (chuyển hướng nội bộ): thay đổi URI đang xử lý hoặc chuyển tới một named location, rồi tiếp tục request đó ở một ngữ cảnh xử lý khác. Với chuyển hướng nội bộ sang URI, Nginx **tìm `location` lại** dựa trên URI mới.

Kiến thức này đặc biệt quan trọng khi xây dựng Nginx làm web server và reverse proxy: trả file `index.html`, phục vụ ứng dụng SPA, dùng `try_files`, chuyển trang lỗi, rewrite URL, fallback sang backend, điều phối upstream, cân bằng tải và xác định chính xác nơi áp dụng TLS/HTTPS, cache, WebSocket, gRPC, access control, rate limiting hoặc logging.

Ví dụ:

```nginx
server {
    listen 8080;

    location = /old {
        rewrite ^ /new last;
    }

    location = /new {
        return 200 "Đang xử lý tại /new\n";
    }
}
```

Client gửi `GET /old`. Nginx đầu tiên chọn `location = /old`; dòng `rewrite ... last` đổi URI sang `/new` và yêu cầu **chọn `location` lại**. Kết quả là response do `location = /new` tạo ra. Client không nhận HTTP 301/302 và không phải tự gửi thêm request.

Sau bài học, bạn có thể:

- Phân biệt internal redirect, external redirect và subrequest.
- Mô tả quá trình tìm lại `location` khi URI bị thay đổi.
- Nhận biết các tác nhân phổ biến như `index`, `try_files`, `rewrite ... last`, `error_page` và `X-Accel-Redirect`.
- Phân biệt `rewrite ... last` với `rewrite ... break` và chuyển đến `location @name`.
- Dự đoán sự thay đổi của `$uri`, `$request_uri` và query string.
- Tìm vòng lặp redirect, kiểm tra access log, error log và xây dựng lab tái hiện hành vi.

## 1. Một request có thể được xử lý bởi nhiều location nối tiếp

Khi Nginx nhận một HTTP request, nó chọn virtual host tương ứng dựa trên socket lắng nghe và tên host; sau đó lựa chọn `location` cho URI hiện tại. Cơ chế lựa chọn thông thường xét exact match (`=`), prefix (`^~` hoặc prefix thường) và regex (`~`, `~*`) theo quy tắc ưu tiên.

**Internal redirect** có thể khiến một request đi qua những bước như sau:

```mermaid
flowchart TD
    A["Client: GET /old"] --> B["Chọn server theo listen/Host"]
    B --> C["Tìm location cho URI /old"]
    C --> D["location = /old"]
    D --> E["rewrite sang /new với last"]
    E --> F["Cập nhật URI hiện tại"]
    F --> G["Tìm location cho URI /new lần nữa"]
    G --> H["location = /new"]
    H --> I["Tạo HTTP response cho client"]
```

Tại mỗi lần tìm lại theo URI, Nginx dùng các quy tắc chọn `location` cho **URI hiện tại**, không bị khóa vào block đã chọn lúc đầu. Một `location =` có thể thắng trong lượt đầu, nhưng sau internal redirect request vẫn được xét lại theo path mới.

Có hai kiểu chuyển hướng nội bộ cần phân biệt:

1. **Internal redirect đến URI thông thường**, ví dụ `/index.html` hoặc `/new`: cập nhật URI, sau đó thực hiện lại việc tìm `location` tương ứng.
2. **Chuyển đến named location**, ví dụ `@app`: nhảy thẳng đến cấu hình của named location, **không chạy lại thuật toán chọn location theo URI** theo cách thông thường.

Internal redirect vẫn thuộc **cùng một request ở phía client**. Nó không tạo một kết nối HTTP mới từ client đến Nginx, mặc dù handler cuối cùng có thể tạo kết nối upstream để proxy request tới backend.

## 2. Internal redirect khác external redirect và subrequest

Các khái niệm này dễ bị nhầm vì đều liên quan đến việc chuyển hướng xử lý.

| Cơ chế | Ai thực hiện bước tiếp theo? | Client có nhận 3xx và gửi request mới? | Ví dụ |
|---|---|---|---|
| Internal redirect sang URI | Nginx | Không | `rewrite ^ /new last;`; `try_files ... /index.html;` |
| Internal redirect sang named location | Nginx | Không | `try_files ... @app;`; `error_page 404 = @fallback;` |
| External redirect | Client theo header `Location` | Có, nếu client quyết định theo redirect | `return 301 /new;` |
| Subrequest | Nginx tạo yêu cầu xử lý phụ bên trong request cha | Không tự tạo request mới từ client | `auth_request`, `mirror`, hoặc cơ chế nội bộ liên quan |

### 2.1. External redirect yêu cầu client đi đến URL mới

```nginx
location = /old {
    return 301 /new;
}
```

Client nhận response 301 với header `Location`. Trình duyệt thường gửi một **HTTP request mới** tới `/new`. Có thể kiểm tra bằng `curl -i` (chỉ xem 301) và `curl -i -L` (theo redirect).

Ngược lại:

```nginx
location = /old {
    rewrite ^ /new last;
}
```

Nginx tiếp tục xử lý bên trong request hiện tại. Client vẫn đang yêu cầu `/old`, nhưng handler cuối có thể nằm ở `location = /new`.

**Hệ quả:** Nếu `/new` tồn tại cả ở hai cơ chế, body nhìn thấy có thể giống nhau, nhưng số HTTP request, response status và vị trí client nhìn thấy trên thanh địa chỉ là khác nhau.

### 2.2. Subrequest không đồng nghĩa với đổi URI của request cha

Một module như `auth_request` có thể thực hiện subrequest đến endpoint kiểm tra quyền, rồi quay lại xử lý request chính. Đó là một tác vụ phụ với ngữ cảnh riêng; không nên dùng thuật ngữ internal redirect để mô tả mọi subrequest.

Tương tự, request Nginx gửi ra backend thông qua `proxy_pass` là **upstream request**, không tự động là internal redirect. Internal redirect chỉ xảy ra khi các directive hoặc module thực hiện chuyển hướng nội bộ theo cơ chế tương ứng.

## 3. `$request_uri`, `$uri` và `$args` trong quá trình xử lý

Để chẩn đoán internal redirect, cần phân biệt **URI do client gửi** với **URI Nginx đang xử lý**.

| Biến | Ý nghĩa thực hành | Có thể thay đổi khi internal redirect? |
|---|---|---|
| `$request_uri` | Request URI ban đầu, thường gồm path và query string gốc | Thông thường giữ giá trị request ban đầu |
| `$uri` | URI hiện tại đã chuẩn hóa, **không gồm query string** | Có |
| `$document_uri` | Tên khác của `$uri` | Có |
| `$args` | Query string hiện tại, không có dấu `?` đầu | Có thể có nếu rewrite/chuyển hướng thay đổi args |
| `$arg_name` | Giá trị tham số query có tên `name` (nếu có) | Phụ thuộc args hiện tại |

Ví dụ client yêu cầu:

```http
GET /legacy/item?id=42 HTTP/1.1
Host: app.example.test
```

Nếu Nginx thực hiện:

```nginx
location = /legacy/item {
    rewrite ^ /api/item last;
}

location = /api/item {
    default_type text/plain;
    return 200 "original=$request_uri current=$uri args=$args\n";
}
```

Với ví dụ này, response dự kiến có dạng:

```text
original=/legacy/item?id=42 current=/api/item args=id=42
```

Dòng `rewrite` không thêm query mới, nên query ban đầu được giữ trong tình huống này. Nếu rewrite thay thế query hoặc `try_files` dùng URI đích có `?`, giá trị `$args` có thể thay đổi. Đừng dùng `$request_uri` thay cho `$uri` khi cần biết **path xử lý cuối cùng**.

### 3.1. Request URI và URI đã chuẩn hóa

Nginx thực hiện location matching trên URI đã được chuẩn hóa theo cơ chế của nó, bao gồm xử lý các thành phần `.`/`..`, percent-encoding và gộp các dấu `/` liên tiếp khi `merge_slashes on` (mặc định).

Vì vậy, path thô trong request không phải lúc nào cũng giống `$uri` ngay cả trước khi internal redirect. Khi debug các đường dẫn nhạy cảm, cần xác nhận cả quy tắc chuẩn hóa và rewrite; một tầng proxy, CDN hoặc backend khác cũng có thể chuẩn hóa path theo cách riêng.

Query string như `?id=42` **không tham gia** lựa chọn `location`, nhưng có thể được chuyển vào backend, log hoặc cache key tùy cấu hình.

## 4. `rewrite ... last`: đổi URI rồi tìm lại location

Directive `rewrite` thuộc module rewrite của HTTP. Trong một HTTP `location`, cờ `last` yêu cầu Nginx kết thúc chuỗi rewrite hiện tại và **bắt đầu lượt tìm location mới** cho URI sau rewrite.

Ví dụ:

```nginx
server {
    listen 8080;
    server_name app.example.test;

    location = /v1/profile {
        rewrite ^ /v2/profile last;
    }

    location = /v2/profile {
        default_type text/plain;
        return 200 "profile-v2\n";
    }

    location / {
        return 404;
    }
}
```

Luồng xử lý:

1. Request `/v1/profile` chọn `location = /v1/profile`.
2. `rewrite ^ /v2/profile last;` làm URI hiện tại thành `/v2/profile`.
3. Nginx tìm `location` lại.
4. `location = /v2/profile` được chọn và trả `200 profile-v2`.

Dù `location = /v1/profile` thắng ngay lượt so khớp đầu tiên, nó không tiếp tục giữ quyền xử lý sau `last`.

### 4.1. `rewrite ... last` khác `rewrite ... break`

Đây là khác biệt thực hành quan trọng:

| Cờ | Sau khi rewrite thành công trong location | Kết quả thường thấy |
|---|---|---|
| `last` | Kết thúc bộ rewrite hiện tại và tìm `location` lại cho URI mới | Có thể chạy handler của location khác |
| `break` | Dừng thực hiện các rewrite directive tiếp theo, **giữ xử lý trong location hiện tại** | Các directive xử lý tiếp ở chính location đã chọn |
| `redirect` | Trả external redirect (thường 302) khi replacement phù hợp | Client có thể gửi request mới |
| `permanent` | Trả external redirect 301 | Client có thể gửi request mới |

Hai cấu hình sau cho thấy kết quả khác nhau.

**Dùng `last`:**

```nginx
server {
    listen 8080;

    location = /old {
        rewrite ^ /new last;
    }

    location = /new {
        return 200 "NEW LOCATION\n";
    }
}
```

Request `/old` được xử lý bởi `location = /new`.

**Dùng `break`:**

```nginx
server {
    listen 8080;

    location = /old {
        rewrite ^ /new break;
        return 200 "STILL IN OLD LOCATION; uri=$uri\n";
    }

    location = /new {
        return 200 "NEW LOCATION\n";
    }
}
```

Request `/old` tiếp tục chạy trong ngữ cảnh `location = /old` và trả dòng bắt đầu bằng `STILL IN OLD LOCATION`, dù `$uri` đã chuyển thành `/new`.

Dùng `break` không đồng nghĩa URI không đổi: điều khác biệt là **không chủ động kích hoạt việc tìm location mới ở thời điểm rewrite đó**. Các directive tiếp theo hoặc cơ chế khác vẫn có thể gây internal redirect về sau.

### 4.2. Khi kết hợp với `proxy_pass`

```nginx
location /legacy/ {
    rewrite ^/legacy/(.*)$ /api/$1 break;
    proxy_pass http://backend;
}
```

Trong ví dụ này, request `/legacy/users` được rewrite thành `/api/users` và tiếp tục trong cùng location. `proxy_pass` không chứa thành phần URI phía sau hostname; Nginx có thể chuyển tiếp URI đã đổi cho backend.

Tránh viết một cấu hình với `rewrite ... break` rồi đoán rằng phần URI của `proxy_pass http://backend/some-prefix/;` luôn được áp dụng theo cách thay prefix ban đầu. Với trường hợp URI đã được thay đổi trong location và xử lý tiếp bằng `break`, quy tắc của `proxy_pass` có ngoại lệ: thành phần URI chỉ định trong `proxy_pass` có thể bị bỏ qua và toàn bộ URI đã đổi được chuyển đi.

Muốn cấu hình chính xác, hãy chọn mô hình rõ ràng và xác minh URI mà backend thực tế nhận được.

## 5. `try_files`: kiểm tra file rồi có thể chuyển hướng nội bộ

`try_files` là directive rất thường gặp trong web server, ứng dụng PHP và SPA. Nó kiểm tra sự tồn tại của file hoặc thư mục theo `root`/`alias` đang áp dụng.

Ví dụ:

```nginx
server {
    listen 8080;
    root /srv/site/public;

    location / {
        try_files $uri $uri/ /index.html;
    }

    location = /index.html {
        add_header X-Route "exact-index" always;
    }
}
```

Giải thích theo thứ tự:

1. Nginx nhận URI, ví dụ `/products/42`, và chọn `location /`.
2. `try_files` thử đối tượng `$uri` trong file system.
3. Nếu không có, thử thư mục `$uri/`.
4. Nếu các lựa chọn kiểm tra file/thư mục đều không thành công, tham số cuối `/index.html` tạo **internal redirect sang URI đó**.
5. Nginx tìm `location` lại, và có thể chọn `location = /index.html`.

**Điểm dễ nhầm:** Khi `try_files` tìm được một file/thư mục trong các tham số kiểm tra, Nginx tiếp tục xử lý trong **context hiện tại**. Không có quy tắc “mỗi lần thử file thành công đều phải tìm location lại”. Tuy nhiên, một module khác xử lý thư mục hoặc file sau đó, như `index`, vẫn có thể gây internal redirect ở bước kế tiếp.

### 5.1. Đối số cuối của `try_files` có nhiều dạng

| Dạng cuối | Ý nghĩa |
|---|---|
| `/index.html` | Khi không tìm thấy file/thư mục nào trước đó, internal redirect đến URI `/index.html` |
| `/index.php?$args` | Internal redirect đến `/index.php`, mang theo query hiện tại |
| `@backend` | Chuyển trực tiếp đến named location `@backend` |
| `=404` | Kết thúc với mã HTTP 404 nếu không tìm được đối tượng phù hợp |
| `=403` | Trả HTTP 403 khi không tìm được đối tượng phù hợp |

Ví dụ cho API/web tĩnh:

```nginx
http {
    upstream app_backend {
        server 127.0.0.1:9000;
    }

    server {
        listen 8080;
        root /srv/site/public;

        location / {
            try_files $uri $uri/ @app;
        }

        location @app {
            proxy_set_header Host $host;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_pass http://app_backend;
        }
    }
}
```

Nếu file được tìm thấy thì Nginx phục vụ theo cấu hình hiện tại. Nếu không, request đi đến `@app` để proxy. Trong **named location**, `proxy_pass` nên dùng dạng không kèm URI (`http://app_backend`), vì kiểu thay URI theo prefix location thông thường không áp dụng cho named location.

### 5.2. Tránh vòng lặp SPA khi fallback tới file không tồn tại

Cấu hình SPA quen thuộc:

```nginx
location / {
    try_files $uri $uri/ /index.html;
}
```

Hoạt động bình thường khi file `index.html` thực sự tồn tại và truy cập được. Nếu URI mới `/index.html` tiếp tục đi vào `location /`, nhưng bản thân file `index.html` **không có**, `try_files` sẽ lại chuyển đến `/index.html`. Điều này có thể tạo vòng lặp internal redirect và Nginx trả 500.

Để phát hiện sớm và có fallback rõ ràng, có thể tách exact location cho file đích:

```nginx
server {
    listen 8080;
    root /srv/site/public;

    location = /index.html {
        try_files /index.html =404;
    }

    location / {
        try_files $uri $uri/ /index.html;
    }
}
```

Khi `index.html` thiếu, exact location trả 404 thay vì tiếp tục tự redirect đến cùng URI. Cấu hình này chỉ là một phương án bảo vệ logic; phải bảo đảm `root`, quyền đọc file và chính sách phục vụ SPA phù hợp ứng dụng.

## 6. `index`: vào thư mục, chuyển đến file chỉ mục

Một ví dụ khác không cần `rewrite`:

```nginx
server {
    listen 8080;
    root /srv/site/public;

    location = / {
        index index.html;
    }

    location = /index.html {
        add_header X-Location "exact-index" always;
    }
}
```

Giả sử file `/srv/site/public/index.html` tồn tại. Với request `/`:

1. Nginx chọn `location = /`.
2. Module `index` tìm index file phù hợp trong thư mục.
3. Nginx có thể thực hiện **internal redirect đến `/index.html`**.
4. Việc tìm `location` chạy lại và chọn `location = /index.html`.

Do đó, một directive như `index index.html;` có thể khiến request cuối cùng được phục vụ bởi **location khác** so với block ban đầu. Nếu file không tồn tại, cách xử lý còn phụ thuộc cấu hình khác như autoindex, lỗi 403 hoặc fallback.

Đừng nhầm `index` với `try_files`. `index` chuyên tìm file chỉ mục cho URI thư mục; `try_files` kiểm tra những file/thư mục cụ thể và chỉ chuyển tới URI/named location cuối khi các kiểm tra trước không thành công.

## 7. `error_page`: xử lý lỗi bằng location khác

`error_page` cho phép chọn URI hoặc named location để phục vụ trang lỗi hoặc thực hiện fallback. Ví dụ:

```nginx
server {
    listen 8080;
    root /srv/site;

    error_page 404 /errors/404.html;

    location / {
        try_files $uri =404;
    }

    location = /errors/404.html {
        internal;
    }
}
```

Giả sử file `/srv/site/errors/404.html` tồn tại. Khi request tìm file không thành công:

1. `try_files ... =404` làm request phát sinh lỗi 404.
2. `error_page 404 /errors/404.html;` kích hoạt **internal redirect** đến URI trang lỗi.
3. Nginx tìm `location` lại cho `/errors/404.html`.
4. Exact location có `internal;` cho phép dùng URL đích trong xử lý nội bộ; request trực tiếp của client đến chính URI đó bị từ chối theo chính sách `internal`.

Trong dạng `error_page 404 /errors/404.html;` thông thường, HTTP status vẫn phản ánh mã lỗi 404 gốc, dù body được lấy từ file riêng. Muốn **chủ động thay status**, có thể dùng dạng `error_page 404 =200 /some-uri;` khi điều đó đúng yêu cầu ứng dụng.

### 7.1. Khi xử lý lỗi từ upstream

Với reverse proxy HTTP, Nginx mặc định thường chuyển tiếp status lỗi từ backend. Để Nginx sử dụng `error_page` cho các response lỗi HTTP nhận từ upstream, cấu hình `proxy_intercept_errors on;` trong phạm vi phù hợp:

```nginx
http {
    upstream api_pool {
        server 127.0.0.1:9000;
    }

    server {
        listen 8080;

        error_page 502 503 504 = @unavailable;

        location /api/ {
            proxy_intercept_errors on;
            proxy_pass http://api_pool;
        }

        location @unavailable {
            default_type application/json;
            return 503 '{"error":"service temporarily unavailable"}';
        }
    }
}
```

Ở ví dụ trên, những lỗi thuộc danh sách `502`, `503`, `504` được Nginx xử lý bằng named location khi điều kiện phù hợp; response cuối được đặt mã **503** bởi `return 503`.

Đừng diễn giải `proxy_intercept_errors on;` như cơ chế tự giải quyết timeout hoặc làm backend hoạt động trở lại. Đây là cách chọn response/fallback. Cần đối chiếu error log, upstream status, thời gian kết nối và thời gian phản hồi để điều tra nguyên nhân thực.

### 7.2. Mã HTTP và method sau error redirect

Khi `error_page` chuyển hướng nội bộ đến **URI thông thường**, các request dùng method khác `GET`/`HEAD` có thể được Nginx đổi method thành `GET` cho bước xử lý trang lỗi theo hành vi được mô tả trong tài liệu module. Vì vậy, không dùng một đường `error_page` để giả định body/method ban đầu luôn được chuyển nguyên vẹn cho handler mới.

Khi cần fallback giữ nguyên phương thức và URI, named location thường phù hợp hơn vì cơ chế chuyển thẳng tới handler; vẫn cần kiểm tra cách backend xử lý method, body và headers.

## 8. Named location: `location @app`

Named location có dạng:

```nginx
location @fallback {
    # Cấu hình xử lý khi được gọi từ internal redirect
}
```

Nó không có path bắt đầu bằng `/` để client gọi trực tiếp. Nginx **không chọn `@fallback` bằng so khớp URI thông thường**; chỉ những cơ chế nội bộ hỗ trợ mới chuyển đến named location.

Ví dụ:

```nginx
server {
    listen 8080;
    root /srv/site/public;

    location / {
        try_files $uri $uri/ @fallback;
    }

    location @fallback {
        proxy_set_header Host $host;
        proxy_pass http://127.0.0.1:9000;
    }
}
```

Với request `/products/42` không có file/thư mục tương ứng, `try_files` chuyển đến `@fallback`, nơi request được proxy tới backend.

Sự khác biệt với URI đích `/index.html`:

- **Redirect đến URI:** Nginx cập nhật `$uri` tương ứng và **tìm lại location** theo URI.
- **Redirect đến named location:** Nginx chuyển thẳng tới ngữ cảnh `@fallback`, thường **giữ URI hiện tại** để backend xử lý đúng đường dẫn gốc.

Named location được khai báo trong HTTP `server`. Nó không dùng để viết một virtual host mới và không phải kiểu HTTP endpoint mà client có thể gọi bằng URL `/@fallback`.

### 8.1. Named location không phải external redirect

```nginx
location = /old {
    error_page 418 = @special;
    return 418;
}

location @special {
    return 200 "handled internally\n";
}
```

Request `/old` có thể đi vào `@special` qua cơ chế `error_page`. Client không nhận HTTP redirect 301/302; mã cuối và body đến từ named handler theo cấu hình.

Lưu ý: `418` trong ví dụ là mã giả lập để kích hoạt nhánh fallback, không mang ý nghĩa về lỗi backend thật.

## 9. `X-Accel-Redirect`: upstream có thể yêu cầu redirect nội bộ

Một backend HTTP có thể trả header `X-Accel-Redirect` để yêu cầu Nginx chuyển xử lý nội bộ tới một URI khác. Đây là cơ chế phổ biến khi ứng dụng làm bước xác thực/ủy quyền rồi giao việc trả file cho Nginx.

Ví dụ rút gọn:

```nginx
server {
    listen 8080;
    root /srv/private-data;

    location /download/ {
        proxy_pass http://127.0.0.1:9000;
    }

    location /protected-files/ {
        internal;
        alias /srv/private-data/;
    }
}
```

Giả sử backend xác thực quyền tải và trả response với header:

```http
X-Accel-Redirect: /protected-files/report.pdf
```

Khi Nginx xử lý header này theo cấu hình phù hợp, request được chuyển nội bộ đến URI `/protected-files/report.pdf` và Nginx chọn location tương ứng để đọc file. Client không nên được phép trực tiếp đọc file theo URI này nếu chưa qua luồng kiểm soát; `internal;` hạn chế request truy cập trực tiếp vào location được bảo vệ.

**Lưu ý về an toàn:** Chỉ để những backend đáng tin cậy phát hành `X-Accel-Redirect` đến vùng file đã quy hoạch. Ứng dụng phải kiểm tra quyền truy cập và tránh cho người dùng điều khiển đường dẫn tùy ý. Vị trí `alias`, quyền đọc file và chính sách xử lý symbolic link cũng cần được xem xét.

Header `X-Accel-Redirect` có thể bị bỏ qua khi cấu hình `proxy_ignore_headers X-Accel-Redirect;` phù hợp. Do đó, phải xem cả cấu hình proxy lẫn response thực tế của upstream nếu một luồng tải file không hoạt động như dự kiến.

## 10. Vòng lặp internal redirect và giới hạn an toàn

Vì internal redirect có thể khởi động lại quá trình chọn `location`, cấu hình sai có thể tạo **vòng lặp vô hạn về mặt logic**.

Ví dụ có chủ ý gây lỗi:

```nginx
server {
    listen 8080;

    location = /a {
        rewrite ^ /b last;
    }

    location = /b {
        rewrite ^ /a last;
    }
}
```

Đường đi:

```text
/a → location = /a → rewrite /b
   → location = /b → rewrite /a
   → location = /a → ...
```

Nginx có giới hạn số lần chuyển hướng nội bộ (thường tối đa **10** lần) để ngăn một request chạy mãi. Khi vượt giới hạn, request thường kết thúc với **500 Internal Server Error** và error log có thông báo tương tự:

```text
rewrite or internal redirection cycle
```

Vòng lặp cũng có thể xuất hiện trong cấu hình SPA:

```nginx
location / {
    try_files $uri $uri/ /index.html;
}
```

Nếu `/index.html` không tồn tại hoặc không được tìm ở đúng `root`, request có thể liên tục quay lại fallback. Giải pháp là kiểm tra file/thư mục thật, thêm điểm dừng hợp lệ như `=404` trong exact location, hoặc thiết kế lại fallback.

Không khắc phục bằng cách tăng giới hạn hoặc tắt kiểm tra lỗi; cần sửa chuỗi chuyển hướng để bảo đảm nó **có điểm kết thúc**.

## 11. Quy tắc ưu tiên location vẫn có hiệu lực ở lượt tìm lại

Giả sử cấu hình:

```nginx
server {
    listen 8080;

    location = /original {
        rewrite ^ /files/report.pdf last;
    }

    location ^~ /files/ {
        return 200 "FILE PREFIX\n";
    }

    location ~ \.pdf$ {
        return 200 "PDF REGEX\n";
    }

    location / {
        return 200 "DEFAULT\n";
    }
}
```

Request `/original`:

1. Khớp exact `location = /original`.
2. Rewrite URI sang `/files/report.pdf` với `last`.
3. Chạy lại thuật toán location matching.
4. Prefix dài nhất `^~ /files/` được chọn; regex `\.pdf$` không được áp dụng ở cấp tìm kiếm đó.
5. Trả `FILE PREFIX`.

Nếu thay `location ^~ /files/` thành `location /files/`, regex `\.pdf$` có thể thắng trong lượt tìm kiếm mới và trả `PDF REGEX`.

**Thông điệp quan trọng:** Mỗi lần tìm location theo URI mới đều tuân theo các ưu tiên của chính **URI mới**. Không dùng thứ tự tìm của URI gốc để dự đoán handler cuối.

Với nested location, việc tìm kiếm có chi tiết theo cấp hơn ví dụ trên. Khi cấu hình có location lồng nhau và regex, hãy đánh giá từng cấp và kiểm thử thực tế.

## 12. Lab độc lập: nhìn thấy internal redirect bằng response

Lab sau không cần backend hoặc file tĩnh. Mỗi handler trả chuỗi riêng, giúp nhận diện luồng xử lý bằng `curl`.

Lưu nội dung vào một file `nginx-lab.conf` trong thư mục thử nghiệm, thay đường dẫn thực tế khi chạy:

```nginx
worker_processes 1;

events {
    worker_connections 512;
}

http {
    server {
        listen 127.0.0.1:18080;
        server_name localhost;
        default_type text/plain;

        # A. Đổi URI và tìm lại location.
        location = /old {
            rewrite ^ /new last;
        }

        location = /new {
            return 200 "NEW LOCATION uri=$uri\n";
        }

        # B. Đổi URI nhưng tiếp tục ở location cũ.
        location = /break-demo {
            rewrite ^ /new break;
            return 200 "BREAK LOCATION uri=$uri\n";
        }

        # C. error_page điều hướng sang URI nội bộ.
        location = /error-demo {
            error_page 418 =200 /fallback;
            return 418;
        }

        location = /fallback {
            internal;
            return 200 "INTERNAL FALLBACK uri=$uri\n";
        }

        # D. Chuyển thẳng vào named location.
        location = /named-demo {
            error_page 418 = @named_handler;
            return 418;
        }

        location @named_handler {
            return 200 "NAMED LOCATION uri=$uri\n";
        }

        # E. External redirect để đối chiếu.
        location = /external {
            return 302 /new;
        }

        location / {
            return 404 "NO MATCH\n";
        }
    }
}
```

### 12.1. Kiểm tra và chạy

Trước tiên kiểm tra cú pháp với đúng Nginx và file đã lưu:

```bash
nginx -t -c /duong-dan-thuc-te/nginx-lab.conf
```

Lệnh `nginx -t` **không khởi động** instance. Để quan sát kết quả, cần chạy một Nginx thử nghiệm với cấu hình này hoặc nạp nó vào instance đang thử, bảo đảm cổng `127.0.0.1:18080` chưa bị sử dụng. Nếu dùng instance riêng, kiểm tra thêm prefix, đường dẫn PID và log để tránh đụng instance Nginx đang vận hành.

Sau khi đã nạp cấu hình, dùng:

```bash
curl -i http://127.0.0.1:18080/old
curl -i http://127.0.0.1:18080/break-demo
curl -i http://127.0.0.1:18080/error-demo
curl -i http://127.0.0.1:18080/named-demo
curl -i http://127.0.0.1:18080/fallback
curl -i http://127.0.0.1:18080/external
```

| Đường dẫn thử | Kết quả chính dự kiến | Nguyên nhân |
|---|---|---|
| `/old` | `200 NEW LOCATION uri=/new` | `last` kích hoạt tìm lại `location = /new` |
| `/break-demo` | `200 BREAK LOCATION uri=/new` | `break` giữ context cũ dù URI đã đổi |
| `/error-demo` | `200 INTERNAL FALLBACK uri=/fallback` | `error_page ... =200` chuyển nội bộ và đổi mã |
| `/named-demo` | `200 NAMED LOCATION uri=/named-demo` | Chuyển thẳng sang `@named_handler`, URI giữ nguyên |
| `/fallback` trực tiếp | `404` | `location = /fallback` có `internal;` |
| `/external` | `302` và header `Location` | External redirect, client tự quyết định có theo hay không |

Dùng thêm:

```bash
curl -i -L http://127.0.0.1:18080/external
```

Lệnh này theo external redirect từ `/external` tới `/new` để đối chiếu với internal redirect `/old`. Với `/old`, dùng `curl -i` không thấy response 301/302 trung gian.

### 12.2. Thử chuyển đổi cờ

Đổi một dòng:

```nginx
rewrite ^ /new last;
```

thành:

```nginx
rewrite ^ /new break;
```

trong một location đang có handler phù hợp. Chạy `nginx -t` và nạp lại cấu hình thử. Quan sát location nào xử lý cuối cùng. Chỉ đổi cờ và điều kiện xử lý trong môi trường thử nghiệm; tránh biến một location chỉ có rewrite mà không có handler cuối thành cấu hình khó đoán.

## 13. Logging và cách xác định location cuối cùng

### 13.1. Ghi cả URI gốc và URI hiện tại

Cấu hình mẫu:

```nginx
http {
    log_format route_trace
        '$remote_addr "$request" request_uri="$request_uri" '
        'uri="$uri" args="$args" status=$status '
        'upstream_status="$upstream_status"';

    server {
        listen 8080;
        access_log /var/log/nginx/route-trace.log route_trace;

        location = /old {
            rewrite ^ /new last;
        }

        location = /new {
            return 200 "OK\n";
        }
    }
}
```

Với request `/old?x=1`, dòng access log có thể cho thấy:

```text
request_uri="/old?x=1" uri="/new" args="x=1" status=200
```

Các giá trị log được đánh giá tại thời điểm ghi log; `$uri` thường phản ánh URI hiện tại/cuối sau những thay đổi trước đó. **Log này không tự ghi lại toàn bộ chuỗi các location trung gian**, nên muốn biết các bước cần kết hợp cấu hình, error log và kiểm thử.

Với hệ thống có nhiều upstream hoặc nhiều lần thử backend, `$upstream_status` có thể chứa nhiều giá trị theo quy tắc định dạng của Nginx. Không suy rằng một số status trong log ứng với một lần internal redirect.

### 13.2. Dùng header chẩn đoán trong môi trường thử

```nginx
location = /new {
    add_header X-Final-Handler "new" always;
    return 200 "OK\n";
}
```

Nếu request `/old` được rewrite sang `/new` và trả header `X-Final-Handler: new`, bạn có thêm bằng chứng location cuối cùng là handler đó. Tuy nhiên, `add_header` có quy tắc kế thừa riêng, và một internal redirect có thể thay đổi context cấu hình; đừng dùng header này làm bằng chứng duy nhất trong mọi hệ thống.

### 13.3. Error log cho vòng lặp và sự cố file

Khi gặp 500 hoặc điều hướng không mong muốn:

- Tìm dòng `rewrite or internal redirection cycle`.
- Kiểm tra `root`, `alias`, quyền truy cập và file đích của `index`/`try_files`.
- Kiểm tra vị trí khai báo `error_page` và liệu trang lỗi có thể tự phát sinh lỗi tương tự không.
- Xem `rewrite` đang dùng `last` hay `break` và các regex nào có thể được chọn ở lượt tiếp theo.
- Kiểm tra các `include` để tránh một rewrite hoặc error_page được nạp ngoài dự kiến.
- Đối chiếu dữ liệu upstream khi response đi qua `proxy_pass` hoặc `X-Accel-Redirect`.

Nếu thực sự cần quan sát từng bước rewrite, bản Nginx có hỗ trợ các tính năng debug tương ứng có thể dùng `rewrite_log on;` cùng mức log phù hợp trong môi trường có kiểm soát. Không bật log quá chi tiết kéo dài trên hệ thống tải cao khi chưa đánh giá tác động.

## 14. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “`location =` đã thắng thì request không thể đi vào location khác.” | Exact match chỉ kết thúc lượt tìm kiếm đó; một internal redirect về sau có thể tìm lại |
| “`rewrite ... last` là HTTP 301/302.” | Đây là đổi URI nội bộ và tìm lại location; external redirect dùng `return 301/302` hoặc cờ redirect/permanent |
| “`rewrite ... break` giữ nguyên URI.” | URI có thể đổi, nhưng request tiếp tục trong context location hiện tại |
| “Mọi `try_files` thành công đều tìm location lại.” | Khi file/thư mục kiểm tra tồn tại, thường tiếp tục trong context hiện tại; URI đích cuối mới kích hoạt redirect nếu các kiểm tra thất bại |
| “`location @app` khớp URL `/@app`.” | Named location chỉ được gọi qua cơ chế nội bộ phù hợp |
| “`$request_uri` luôn bằng `$uri`.” | `$request_uri` là URI gốc, còn `$uri` là URI hiện tại/chuẩn hóa |
| “`error_page` chỉ tạo HTML lỗi, không thay đường xử lý.” | Nó có thể internal redirect sang URI hoặc named location |
| “Response từ backend là 404 thì Nginx luôn chạy `error_page`.” | Với proxy cần xét `proxy_intercept_errors` và cấu hình handling |
| “`X-Accel-Redirect` là HTTP redirect client nhận.” | Đây là cơ chế để Nginx chuyển xử lý nội bộ khi chấp nhận header |
| “Nginx trả 500 do SPA fallback thì chỉ cần thêm retry.” | Phải loại bỏ vòng lặp URI hoặc bảo đảm file fallback tồn tại/được phục vụ đúng |

## 15. Bài tập vận dụng

### Bài 1: dự đoán handler khi dùng `last`

```nginx
location = /start {
    rewrite ^ /photo.jpg last;
}

location / {
    return 200 "PREFIX\n";
}

location ~ \.jpg$ {
    return 200 "REGEX\n";
}
```

**Câu hỏi:** `GET /start` trả chuỗi gì?

**Đáp án:** `REGEX`. Request đầu tiên vào exact `/start`, rồi `last` đổi URI thành `/photo.jpg`; ở lượt tìm location mới, regex `\.jpg$` thắng prefix `/`.

### Bài 2: đổi một từ để giữ context ban đầu

Cấu hình:

```nginx
location = /old {
    rewrite ^ /new last;
    return 200 "OLD\n";
}

location = /new {
    return 200 "NEW\n";
}
```

**Câu hỏi:** Muốn request `/old` tiếp tục chạy `return 200 "OLD\n";` trong location ban đầu thì đổi gì?

**Đáp án:** Đổi cờ `last` thành `break`. `break` giữ xử lý trong location hiện tại sau rewrite.

### Bài 3: named location và URI

```nginx
location / {
    try_files $uri @app;
}

location @app {
    return 200 "uri=$uri request_uri=$request_uri\n";
}
```

**Câu hỏi:** Nếu request `/not-present?q=1` không tìm thấy file, nó có đi qua tìm kiếm location mới cho URI `/@app` không?

**Đáp án:** Không. Nginx nhảy thẳng đến named location `@app`; URI hiện tại nhìn chung vẫn là `/not-present`, còn `$request_uri` vẫn biểu diễn request gốc gồm query string.

### Bài 4: phân biệt `index` và `try_files`

**Câu hỏi:** Nginx tìm thấy thư mục `/` ở `try_files $uri $uri/ /index.html;`, có thể kết luận chắc rằng request sẽ không bao giờ được chọn lại location không?

**Đáp án:** Không. `try_files` có thể dừng tìm ở thư mục, nhưng module `index` ở bước tiếp theo có thể internal redirect đến file chỉ mục, từ đó Nginx tìm location lại.

### Bài 5: tìm vòng lặp

```nginx
server {
    listen 8080;
    root /srv/site;

    location / {
        try_files $uri /index.html;
    }
}
```

**Câu hỏi:** Nếu file `/srv/site/index.html` không tồn tại, URI không có file tương ứng có thể gây lỗi gì?

**Đáp án:** Fallback đến `/index.html` tiếp tục quay lại `location /` và lại fallback, dẫn đến vòng lặp chuyển hướng nội bộ và 500. Kiểm tra `root`/file hoặc tạo điểm dừng `=404` ở exact location của file fallback.

### Bài 6: proxy lỗi và status cuối

**Câu hỏi:** Khi backend trả 503, muốn dùng named location để trả JSON lỗi tùy chỉnh từ Nginx thì cần những thành phần nào?

**Đáp án:** Cấu hình `error_page 503 = @unavailable;` ở context phù hợp, bật `proxy_intercept_errors on;` cho proxy HTTP và tạo `location @unavailable` trả JSON với mã status mong muốn. Sau đó kiểm tra request thực tế và log để bảo đảm fallback được kích hoạt đúng trường hợp.

## 16. Checklist đọc một luồng request có internal redirect

Khi chẩn đoán request đi nhầm endpoint, hãy lần lượt trả lời:

1. **Client đã gửi gì?** Ghi lại method, path, query và Host/SNI cần thiết.
2. **Virtual host nào nhận request?** Kiểm tra `listen`, `server_name`, TLS và default server.
3. **URI ban đầu đã chuẩn hóa thành gì?** So sánh `$request_uri` và `$uri`.
4. **Location đầu tiên là gì?** Xét `=`, prefix, `^~` và regex.
5. **Có directive tạo internal redirect không?** Tìm `index`, `try_files`, `rewrite ... last`, `error_page`, `X-Accel-Redirect` và các cơ chế liên quan.
6. **Đích là URI hay named location?** URI phải tìm location lại; named location nhảy trực tiếp đến handler.
7. **Có sửa method hoặc args không?** Đặc biệt quan tâm error handling và rewrite query.
8. **Location cuối áp dụng policy gì?** Kiểm tra `proxy_pass`, `root`/`alias`, cache, access control, limit, headers và log.
9. **Có vòng lặp hoặc điểm dừng không?** Đảm bảo mọi nhánh lỗi/fallback kết thúc hợp lệ.
10. **Hành vi đã được kiểm thử chưa?** Dùng `nginx -t`, `curl -i`, access log/error log và quan sát upstream nếu có.

**Ghi nhớ:** Internal redirect là một phần của quá trình xử lý **bên trong Nginx**. Khi đích là một URI, Nginx có thể cập nhật URI hiện tại rồi tìm lại `location`; khi đích là `@named_location`, Nginx chuyển thẳng tới handler đó. Nắm rõ điểm phân biệt này giúp dự đoán routing, cấu hình fallback an toàn và tìm ra nguyên nhân của các lỗi 404, 500, 502/504 hoặc endpoint bị áp dụng sai chính sách.

## Tài liệu tham khảo

- [NGINX: How nginx processes a request](https://nginx.org/en/docs/http/request_processing.html)
- [NGINX: ngx_http_core_module — location, try_files, internal, index](https://nginx.org/en/docs/http/ngx_http_core_module.html#try_files)
- [NGINX: ngx_http_rewrite_module — rewrite và flags](https://nginx.org/en/docs/http/ngx_http_rewrite_module.html#rewrite)
- [NGINX: ngx_http_core_module — error_page](https://nginx.org/en/docs/http/ngx_http_core_module.html#error_page)
- [NGINX: ngx_http_proxy_module — proxy_intercept_errors và proxy_pass](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_intercept_errors)
