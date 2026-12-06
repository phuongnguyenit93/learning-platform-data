# Phạm vi sử dụng `if` và các rủi ro cần kiểm tra trong `location`

Trong chương **URI và rewrite** của module **NETWORK_PROXY_NGINX**, directive `if` có thể giúp Nginx đưa ra quyết định theo HTTP method, biến, header hoặc URI. Tuy nhiên, `if` thuộc **HTTP rewrite module**, không phải một câu lệnh điều khiển tổng quát như `if/else` trong ngôn ngữ lập trình. Đặc biệt khi dùng bên trong `location`, nó tương tác với cơ chế xử lý request và cấu hình của các module khác, nên có những rủi ro dù cấu hình trông hợp lý.

Bài học này tập trung vào **phạm vi sử dụng `if` và cách xác minh sự an toàn của cấu hình trong `location`**. Đây là nền tảng khi thực hành Nginx làm web server và reverse proxy qua virtual host, location, upstream, cân bằng tải, TLS/HTTPS; đồng thời giúp thiết kế cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi phía backend.

Sau bài học, bạn có thể:

- Nhận biết context hợp lệ của `if` và các dạng điều kiện mà Nginx hỗ trợ.
- Sử dụng `if` cho trường hợp trả response hoặc chuyển hướng đơn giản có kiểm chứng.
- Giải thích vì sao việc bọc proxy, static file, header, cache hay access control trong `if` có thể gây hành vi khó đoán.
- Phân biệt `rewrite ... last` và `rewrite ... break`, nhận diện vòng lặp internal redirect.
- Dùng `map`, `location`, `try_files` và các directive chuyên dụng khi chúng phù hợp hơn.
- Thử cả nhánh điều kiện đúng/sai bằng `nginx -t`, `curl` và log.

## 1. `if` là directive của rewrite module

Cấu trúc cơ bản:

```nginx
if (condition) {
    # Các directive được phép trong context này
}
```

Theo mô hình của Nginx, `if` có thể được đặt trong **HTTP `server`** hoặc **HTTP `location`**. Nó đánh giá điều kiện khi Nginx xử lý request. Nếu điều kiện đúng, các chỉ thị phù hợp trong nhánh sẽ được thực thi.

Ví dụ trong HTTP `server`:

```nginx
http {
    server {
        listen 8080;
        server_name app.example.test;

        if ($request_method = TRACE) {
            return 405;
        }

        location / {
            return 200 "OK\n";
        }
    }
}
```

Ví dụ trong `location`:

```nginx
server {
    listen 8080;

    location = /health {
        if ($request_method = TRACE) {
            return 405;
        }

        default_type text/plain;
        return 200 "healthy\n";
    }
}
```

Trong ví dụ thứ hai, request `TRACE /health` nhận 405; request `GET /health` được xử lý bởi `return 200`. Cách dùng này dễ kiểm chứng vì nhánh điều kiện **kết thúc request bằng `return`**.

**Nguyên tắc quan trọng:** Không suy từ việc `proxy_pass`, `try_files` hoặc `add_header` có thể xuất hiện trong `location` rằng mọi directive đó đều có thể đặt vào `if` bên trong location. Nginx quy định **context của từng directive riêng**. Một số directive bị từ chối ngay khi kiểm tra cú pháp; một số khác có context hợp lệ nhưng đòi hỏi kiểm chứng hành vi và kế thừa.

## 2. Cấu hình của `if` trong `location` khác câu lệnh điều kiện thông thường

Nginx xử lý HTTP theo các giai đoạn như rewrite, chọn location, kiểm soát truy cập, xử lý nội dung, lọc response và logging. Directive `if` của rewrite module tham gia luồng này.

```mermaid
flowchart TD
    R["Request HTTP"] --> S["Chọn HTTP server"]
    S --> L["Tìm location theo URI"]
    L --> I{"Điều kiện if?"}
    I -->|Đúng| B["Thực hiện rewrite/return được cấu hình"]
    I -->|Sai| H["Tiếp tục xử lý location"]
    B --> Q{"Đã return hoặc rewrite last?"}
    Q -->|return| X["Trả HTTP response"]
    Q -->|rewrite last| L2["Thay URI rồi tìm location lại"]
    Q -->|khác| H
    L2 --> L
    H --> C["Content handler, proxy, file, response"]
```

Sơ đồ mô tả những nhánh thường gặp, không phải toàn bộ thứ tự xử lý nội bộ của Nginx.

Khi một `if` nằm trong `location`, Nginx có thể sử dụng một **cấu hình location nội bộ** cho nhánh điều kiện. Điều này ảnh hưởng đến cách một số module lấy các thiết lập tại thời điểm thực thi. Không thể chắc rằng mọi directive trong nhánh đúng chỉ “bổ sung” vào context cha như một danh sách câu lệnh tuần tự.

Ba câu hỏi luôn phải kiểm tra:

1. **Hợp lệ về cú pháp/context?** Tra `Syntax` và `Context` của từng directive.
2. **Thực hiện ở pha nào?** Rewrite, access, content và header filter không giống một hàm chạy tuần tự.
3. **Hành vi cuối của request là gì?** Có `return`, internal redirect, proxy, đọc file hoặc fallback không?

Đó là lý do những điều kiện chỉ `return` được kiểm thử rõ ràng thường dễ bảo trì hơn một `if` cố thay đổi nhiều directive xử lý nội dung.

## 3. Các dạng điều kiện được hỗ trợ

| Điều kiện | Mục đích | Ví dụ |
|---|---|---|
| Kiểm tra biến | Đúng/sai theo giá trị | `if ($arg_debug)` |
| `=` | Chuỗi bằng nhau | `if ($request_method = TRACE)` |
| `!=` | Chuỗi khác nhau | `if ($scheme != https)` |
| `~` | Regex phân biệt hoa/thường | `if ($uri ~ ^/api/)` |
| `~*` | Regex không phân biệt hoa/thường | `if ($http_user_agent ~* bot)` |
| `!~`, `!~*` | Regex không khớp | `if ($request_method !~ ^(GET|HEAD)$)` |
| `-f`, `!-f` | Kiểm tra regular file | `if (-f $request_filename)` |
| `-d`, `!-d` | Kiểm tra thư mục | `if (-d $request_filename)` |
| `-e`, `!-e` | Kiểm tra sự tồn tại đường dẫn | `if (-e $request_filename)` |
| `-x`, `!-x` | Kiểm tra khả năng thực thi file | `if (-x $request_filename)` |

### 3.1. Giá trị đúng và sai

Với Nginx hiện đại, điều kiện chỉ gồm một biến được xem là sai khi biến có giá trị **rỗng** hoặc `0`. Các chuỗi khác thường được xem là đúng.

```nginx
location = /debug {
    if ($arg_verbose) {
        return 200 "verbose enabled\n";
    }

    return 200 "verbose disabled\n";
}
```

| Request | Giá trị `$arg_verbose` | Kết quả dự kiến |
|---|---|---|
| `/debug` | Rỗng | Disabled |
| `/debug?verbose=1` | `1` | Enabled |
| `/debug?verbose=0` | `0` | Disabled |
| `/debug?verbose=true` | `true` | Enabled |
| `/debug?verbose=` | Rỗng | Disabled |

Nếu logic phụ thuộc một giá trị rõ ràng, nên so sánh tường minh như `if ($arg_verbose = 1)` để giảm nhầm lẫn.

### 3.2. Không có cú pháp `else` thông thường

Nginx không có `else` theo mẫu của C, JavaScript hay Python:

```nginx
# Không phải cú pháp cấu hình Nginx hợp lệ:
# if ($arg_mode = a) {
#     ...
# } else {
#     ...
# }
```

Nginx cũng không hỗ trợ mặc định các toán tử `&&` và `||` theo cú pháp của ngôn ngữ lập trình. Để phân nhóm nhiều điều kiện, hãy xem xét `map` ở cấp `http`, nhiều virtual host hoặc location riêng. Đừng lồng thêm các `if` tùy ý như một ngôn ngữ kịch bản.

### 3.3. Kiểm tra file bằng `if` có giới hạn

Các phép thử `-f`/`-d`/`-e` phụ thuộc đường dẫn file system và quyền truy cập. `$request_filename` được xác định từ URI và `root`/`alias` đang hiệu lực; kết quả có thể khác điều dự đoán nếu Nginx đã rewrite URI.

Nếu mục đích là *“file tồn tại thì phục vụ; nếu không thì gọi ứng dụng”*, `try_files` phù hợp hơn vì mô tả trực tiếp chuỗi kiểm tra file và fallback.

## 4. Dùng `if` với `return` cho điều kiện đơn giản

Một trường hợp dễ hiểu là từ chối request theo method tại endpoint cụ thể:

```nginx
server {
    listen 8080;

    location = /health {
        if ($request_method !~ ^(GET|HEAD)$) {
            return 405;
        }

        default_type text/plain;
        return 200 "ok\n";
    }
}
```

Dự kiến:

- `GET /health`: 200 và body `ok`.
- `HEAD /health`: 200, không gửi body theo HTTP HEAD.
- `POST /health`: 405.
- `GET /health?details=1`: vẫn chọn exact location `/health`; query không ảnh hưởng location matching.
- `GET /health/`: không khớp exact location này; hành vi phụ thuộc các location khác.

Ví dụ này nhằm minh họa directive. Trong API thực tế, nên xem thêm policy `OPTIONS`, header `Allow` và yêu cầu hợp đồng HTTP của client.

Một ví dụ khác:

```nginx
location = /experiment {
    if ($arg_block = 1) {
        return 403;
    }

    return 200 "experiment ok\n";
}
```

Query parameter `block` giúp thử điều kiện, **không phải cơ chế bảo mật**. Client tự thay được giá trị; không dùng loại kiểm tra này thay cho xác thực hoặc phân quyền của backend.

### Vì sao không cần `if` để redirect một hostname cũ?

Khi tên miền đã được phân biệt bằng `server_name`, có thể dùng:

```nginx
server {
    listen 80;
    server_name old.example.test;
    return 301 https://new.example.test$request_uri;
}
```

Đây là cách diễn đạt mục tiêu trực tiếp. Tránh đặt `if ($host = old.example.test)` trong mọi location chỉ để chuyển hostname. Ghi tên miền đích cố định cũng giảm rủi ro tạo redirect theo Host do client cung cấp.

Nếu TLS được kết thúc ở load balancer phía trước, Nginx có thể thấy `$scheme` bằng `http` dù client dùng HTTPS. Điều kiện `if ($scheme != https)` đặt thiếu ngữ cảnh có thể tạo vòng lặp redirect. Cần dựa trên kiến trúc proxy và các header tin cậy đã cấu hình.

## 5. `rewrite` trong `if`: phân biệt `last` và `break`

`rewrite` thay đổi URI theo biểu thức chính quy. Hai cờ quan trọng:

| Cờ | Hành vi sau rewrite trong location | Rủi ro cần kiểm tra |
|---|---|---|
| `last` | Kết thúc chuỗi rewrite, tìm `location` mới theo URI mới | Có thể đi vào location khác hoặc lặp |
| `break` | Dừng các rewrite directive tiếp theo, tiếp tục trong location hiện tại | URI có thể đã đổi nhưng content handler không đổi |
| `redirect` | Trả external redirect tạm thời | Client gửi request mới nếu theo redirect |
| `permanent` | Trả external redirect 301 | Chuyển hướng vĩnh viễn phía client |

Ví dụ `last`:

```nginx
server {
    listen 8080;

    location = /legacy {
        if ($arg_version = 2) {
            rewrite ^ /v2 last;
        }

        return 200 "legacy\n";
    }

    location = /v2 {
        return 200 "version 2\n";
    }
}
```

Request `GET /legacy?version=2` được rewrite nội bộ đến URI `/v2`, rồi Nginx chọn `location = /v2`. Client không thấy HTTP 301/302. Query string thường được giữ khi replacement không viết query mới; điều này còn có thể ảnh hưởng request chuyển tiếp và cache key.

Ví dụ `break`:

```nginx
server {
    listen 8080;

    location = /old {
        if ($arg_mode = new) {
            rewrite ^ /new break;
        }

        return 200 "CURRENT LOCATION; uri=$uri\n";
    }

    location = /new {
        return 200 "NEW LOCATION\n";
    }
}
```

Với `/old?mode=new`, URI hiện tại đã thành `/new`, nhưng xử lý vẫn trong location `/old`, nên response đến từ `return` của location cũ.

**`break` không có nghĩa giữ nguyên URI**, mà nghĩa là rewrite đó không chủ động kích hoạt lượt tìm location mới. Một directive khác sau đó vẫn có thể tạo internal redirect.

### 5.1. Vòng lặp `rewrite ... last`

Cấu hình nguy hiểm:

```nginx
server {
    listen 8080;

    location /loop/ {
        if ($arg_retry = 1) {
            rewrite ^ /loop/ last;
        }

        return 200 "OK\n";
    }
}
```

Request `GET /loop/item?retry=1` vào prefix `/loop/`, đổi URI thành `/loop/` rồi tìm lại chính location đó. Vì query `retry=1` vẫn có, điều kiện tiếp tục đúng.

Nginx giới hạn số lần chuyển hướng nội bộ để tránh vòng lặp vô hạn. Request có thể kết thúc bằng **500 Internal Server Error** với thông báo trong error log như `rewrite or internal redirection cycle`.

Giải pháp là thiết kế đường đích có điểm dừng và không quay lại điều kiện cũ. Không dùng tăng retry hoặc tăng timeout để che vòng lặp routing.

### 5.2. Rewrite và `proxy_pass`

Trong HTTP reverse proxy:

```nginx
location /legacy/ {
    rewrite ^/legacy/(.*)$ /api/$1 break;
    proxy_pass http://backend;
}
```

Request `/legacy/users` có thể được proxy với URI hiện tại `/api/users`. Nếu `proxy_pass` chỉ định thêm một phần URI như `http://backend/prefix/`, quy tắc thay thế prefix có **ngoại lệ** khi URI đã bị rewrite với `break` trong cùng location: phần URI chỉ định trong `proxy_pass` có thể bị bỏ qua.

Vì vậy, cần kiểm tra đúng URI nhận được ở backend. Không nên suy từ chuỗi `proxy_pass` rằng nó luôn ghi đè path theo một công thức duy nhất trong mọi trường hợp có rewrite.

## 6. Rủi ro lớn nhất: dùng `if` để điều khiển content handler

Trong location, Nginx xử lý proxy, đọc file, trả header, cache và kiểm soát truy cập qua các module khác nhau. Đặt chúng vào nhánh `if` dễ khiến cấu hình có các tương tác bất ngờ.

### 6.1. Chọn `proxy_pass` bằng cách bọc hai nhánh điều kiện

Ví dụ ý tưởng cần tránh:

```nginx
# Minh họa cách tiếp cận không nên áp dụng:
#
# location /api/ {
#     if ($http_x_canary = 1) {
#         proxy_pass http://canary_backend;
#         proxy_set_header X-Canary yes;
#     }
#
#     proxy_pass http://main_backend;
# }
```

Các directive có context cụ thể, và một số directive trong `if in location` có thể được chấp nhận nhưng không mang ngữ nghĩa “đi vào nhánh rồi bỏ qua mọi thứ bên ngoài” như một chương trình tuần tự. Đừng dựa vào thứ tự dòng để kết luận chính xác upstream được chọn.

Thiết kế tốt hơn là **tạo biến lựa chọn upstream bằng `map`** hoặc chia các route rõ ràng. Sau đó giữ một `proxy_pass` và toàn bộ header cần thiết trong location.

### 6.2. Header và quy tắc kế thừa

Ví dụ cần kiểm thử:

```nginx
location /api/ {
    add_header X-Base "api" always;

    if ($arg_debug = 1) {
        add_header X-Debug "enabled" always;
    }

    return 200 "OK\n";
}
```

Một số directive như `add_header` có thể có context `if in location`, nhưng **kế thừa không có nghĩa là luôn cộng dồn**. Ngoài ra, response có thể được tạo sau internal redirect ở location khác. Cần thử có và không có `?debug=1`, kiểm tra toàn bộ response header bằng `curl -i`.

Nếu phải giữ một tập header nhất quán cho mọi request, ưu tiên khai báo chúng ở context ổn định; sử dụng biến do `map` tạo ra khi cần điều chỉnh giá trị.

### 6.3. `root`, `alias` và kiểm tra file

Nếu mục tiêu là tìm file hoặc fallback sang backend, hãy dùng `try_files`:

```nginx
server {
    listen 8080;
    root /srv/site/public;

    location / {
        try_files $uri $uri/ @app;
    }

    location @app {
        proxy_set_header Host $host;
        proxy_pass http://127.0.0.1:9000;
    }
}
```

Nếu có file hoặc thư mục phù hợp, Nginx tiếp tục xử lý trong context hiện tại. Nếu tất cả kiểm tra thất bại, nó chuyển đến named location `@app`. Cơ chế này có mục đích rõ ràng hơn việc dùng `if (-f $request_filename)` rồi cố đặt `proxy_pass`, `root` hoặc `alias` vào các nhánh.

### 6.4. Cache, giới hạn lưu lượng và xác thực

Các directive như `proxy_cache_path`, `limit_req_zone`, `limit_conn_zone` thường khai báo ở `http`; các directive áp dụng chúng ở `server`/`location` theo context riêng. Không đưa toàn bộ các directive đó vào `if` để “bật khi điều kiện đúng”.

Đối với tài nguyên có phân quyền, không dùng header hoặc query parameter do client tự đặt làm điều kiện truy cập. Dùng backend, `auth_request` hoặc cơ chế auth phù hợp với mô hình tin cậy, cùng các quy tắc `allow`/`deny`, giới hạn tốc độ và TLS.

## 7. `map` thay thế logic điều kiện khi giá trị được dùng tại nhiều nơi

`map` thuộc ngữ cảnh `http`. Nó tạo biến từ giá trị đầu vào, giúp các directive ở location sử dụng một cấu hình rõ ràng.

### 7.1. Chọn upstream chính hoặc canary

```nginx
http {
    upstream main_backend {
        server 127.0.0.1:9001;
    }

    upstream canary_backend {
        server 127.0.0.1:9002;
    }

    map $http_x_canary $chosen_backend {
        default main_backend;
        1       canary_backend;
    }

    server {
        listen 8080;

        location /api/ {
            proxy_set_header Host $host;
            proxy_pass http://$chosen_backend;
        }
    }
}
```

Một `proxy_pass` được áp dụng nhất quán; biến chỉ chọn backend. Ví dụ này dựa trên các tên upstream đã khai báo; nếu biến được dùng cho hostname động bên ngoài các nhóm, cần xem quy tắc resolver/DNS của Nginx. Cũng cần kiểm soát ai có thể gửi header `X-Canary`, bởi header client tự tạo không phải cơ chế bảo mật.

### 7.2. WebSocket: `map` thường đơn giản hơn `if`

```nginx
http {
    map $http_upgrade $connection_upgrade {
        default upgrade;
        ''      close;
    }

    server {
        listen 8080;

        location /ws/ {
            proxy_http_version 1.1;
            proxy_set_header Host $host;
            proxy_set_header Upgrade $http_upgrade;
            proxy_set_header Connection $connection_upgrade;
            proxy_read_timeout 1h;
            proxy_pass http://127.0.0.1:9000;
        }
    }
}
```

Không cần bọc `proxy_set_header` trong `if ($http_upgrade)`. Hệ thống vẫn phải có backend hỗ trợ WebSocket, client handshake thích hợp và timeout phù hợp kết nối dài.

### 7.3. Cache: bỏ qua và không lưu theo biến

```nginx
http {
    proxy_cache_path /var/cache/nginx
        levels=1:2 keys_zone=api_cache:10m inactive=10m max_size=1g;

    map $http_authorization $skip_cache {
        default 1;
        ''      0;
    }

    server {
        listen 8080;

        location /api/ {
            proxy_cache api_cache;
            proxy_cache_bypass $skip_cache;
            proxy_no_cache $skip_cache;
            proxy_pass http://127.0.0.1:9000;
        }
    }
}
```

`proxy_cache_bypass` kiểm soát đọc từ cache; `proxy_no_cache` kiểm soát lưu response vào cache. Một hệ thống thực tế còn cần kiểm tra cookies, quyền truy cập, header response, cache key và phương thức HTTP. Ví dụ này minh họa **context và cách dùng biến**, không phải chính sách cache production hoàn chỉnh.

## 8. Dùng location thay cho điều kiện kiểm tra URI

Nếu điều kiện thực chất là *“request đến một path nhất định”*, dùng chính thuật toán location matching.

```nginx
server {
    listen 8080;

    location = /health {
        return 200 "proxy alive\n";
    }

    location /api/ {
        proxy_pass http://127.0.0.1:9000;
    }

    location / {
        return 404;
    }
}
```

Không cần viết một `if ($uri = /health)` bên trong `location /`. `location = /health` khớp đúng path `/health`, vẫn khớp request `/health?x=1` vì query không tham gia location matching.

### 8.1. Bảo vệ cả nhóm path

Nếu mục tiêu là chặn toàn bộ khu vực quản trị:

```nginx
server {
    listen 8080;

    location = /admin {
        return 403;
    }

    location ^~ /admin/ {
        return 403;
    }

    location / {
        proxy_pass http://127.0.0.1:9000;
    }
}
```

Cách này bao phủ cả `/admin` và các path con bắt đầu bằng `/admin/`. Chỉ dùng `if ($uri = /admin)` không bảo vệ `/admin/settings`. Trong triển khai thực tế phải kiểm thử URI chuẩn hóa và bảo đảm backend vẫn kiểm tra quyền tương ứng.

### 8.2. Khi cần điều kiện theo HTTP method

Hai mẫu có ngữ nghĩa khác nhau:

```nginx
location = /health {
    if ($request_method !~ ^(GET|HEAD)$) {
        return 405;
    }
    return 200 "ok\n";
}
```

```nginx
location /reports/ {
    limit_except GET {
        deny all;
    }
    proxy_pass http://127.0.0.1:9000;
}
```

Mẫu đầu trả 405 theo điều kiện; mẫu sau dùng `limit_except` với module access, thường trả 403 khi method không được phép. Trong `limit_except GET`, HEAD cũng được cho phép theo quy tắc Nginx. Chọn theo yêu cầu về status, access control và xử lý ứng dụng.

## 9. Rewrite có thể đưa request đến location khác

Khi `rewrite ... last` được thực hiện, Nginx tìm lại location theo URI mới. Ví dụ:

```nginx
server {
    listen 8080;

    location = /legacy {
        if ($arg_migrate = 1) {
            rewrite ^ /api/v2 last;
        }
        return 200 "legacy\n";
    }

    location /api/ {
        if ($request_method = TRACE) {
            return 405;
        }

        proxy_pass http://127.0.0.1:9000;
    }
}
```

Với `GET /legacy?migrate=1`:

1. Chọn exact `location = /legacy`.
2. Điều kiện đúng, rewrite thành `/api/v2`.
3. `last` khiến Nginx tìm location lại.
4. Chọn prefix `/api/` rồi thực hiện logic ở location mới.
5. Có thể tạo upstream request tới backend.

Từ đó cần kiểm tra không chỉ location ban đầu mà cả **location đích** có đủ giới hạn truy cập, header proxy, cache policy, timeout và xác thực hay không. Một rewrite làm thay đổi route có thể tạo đường đi đến tài nguyên ngoài dự kiến nếu backend và Nginx áp dụng các quy tắc khác nhau.

Các biến thường dùng khi chẩn đoán:

| Biến | Ý nghĩa |
|---|---|
| `$request_uri` | URI request ban đầu, thường bao gồm query string |
| `$uri` | URI path hiện tại đã chuẩn hóa; có thể đổi qua rewrite/internal redirect |
| `$args` | Query string hiện tại |
| `$request_method` | HTTP method của request |
| `$upstream_addr` | Địa chỉ upstream được sử dụng, nếu có |

Không dùng `$uri` và `$request_uri` như các tên thay thế cho nhau.

## 10. Lab tự chứa: kiểm tra nhánh điều kiện

Lab này chạy HTTP trên loopback `127.0.0.1:18080`. Các handler trả response trực tiếp từ Nginx, nên không cần backend.

```nginx
worker_processes 1;

events {
    worker_connections 1024;
}

http {
    server {
        listen 127.0.0.1:18080;
        server_name localhost;
        default_type text/plain;

        location = /health {
            if ($request_method !~ ^(GET|HEAD)$) {
                return 405;
            }
            return 200 "healthy\n";
        }

        location = /flags {
            if ($arg_debug = 1) {
                return 200 "debug=on\n";
            }
            return 200 "debug=off\n";
        }

        location = /legacy {
            if ($arg_to = new) {
                rewrite ^ /new last;
            }
            return 200 "legacy\n";
        }

        location = /new {
            return 200 "new handler; uri=$uri\n";
        }

        location / {
            return 404 "not found\n";
        }
    }
}
```

Giả sử lưu file tại `/opt/lab/nginx-if.conf`. Trước khi chạy, kiểm tra:

```bash
nginx -t -c /opt/lab/nginx-if.conf
```

`nginx -t` **chỉ kiểm tra cấu hình**, không tự chạy Nginx. Muốn thử bằng `curl`, phải khởi động/nạp file vào đúng instance thử nghiệm. Tránh dùng chung port, PID hoặc prefix với Nginx đang vận hành.

Sau khi instance đã nghe `127.0.0.1:18080`:

```bash
curl -i http://127.0.0.1:18080/health
curl -i -X TRACE http://127.0.0.1:18080/health
curl -I http://127.0.0.1:18080/health

curl -i http://127.0.0.1:18080/flags
curl -i 'http://127.0.0.1:18080/flags?debug=1'
curl -i 'http://127.0.0.1:18080/flags?debug=0'

curl -i http://127.0.0.1:18080/legacy
curl -i 'http://127.0.0.1:18080/legacy?to=new'
curl -i http://127.0.0.1:18080/new
```

| Request | Status | Body hoặc kết quả dự kiến |
|---|---|---|
| GET `/health` | 200 | `healthy` |
| TRACE `/health` | 405 | Bị nhánh `return 405` xử lý |
| HEAD `/health` | 200 | Không có body HTTP |
| GET `/flags` | 200 | `debug=off` |
| GET `/flags?debug=1` | 200 | `debug=on` |
| GET `/flags?debug=0` | 200 | `debug=off` |
| GET `/legacy` | 200 | `legacy` |
| GET `/legacy?to=new` | 200 | `new handler; uri=/new` |
| GET `/new` | 200 | `new handler; uri=/new` |

Thử thêm `/health/`: nó không khớp exact `/health`. Trong lab này nó vào fallback và nhận 404.

Khi thay đổi cấu hình, kiểm tra `nginx -t` rồi reload đúng instance thử nghiệm và chạy lại bảng test. Việc hai nhánh cùng trả 200 chưa đủ chứng minh handler giống nhau; cần quan sát body, header và URI.

## 11. Chẩn đoán lỗi khi dùng `if` trong location

### 11.1. Phân biệt lỗi cú pháp và lỗi runtime

| Triệu chứng | Khả năng | Cách xác minh |
|---|---|---|
| `directive is not allowed here` | Directive không hỗ trợ context `if in location` | Đọc mục `Context` của directive, chuyển ra cấp hợp lệ |
| `unknown directive` | Sai tên hoặc module không có/chưa nạp | Kiểm tra `nginx -V`, module và spelling |
| Header chỉ xuất hiện ở một nhánh | Quy tắc kế thừa hoặc context khác nhau | `curl -i` có/không có điều kiện |
| `rewrite ... last` đi sai route | URI mới khớp location khác | Ghi `$uri`/`$request_uri`, thử route mới |
| 500 và `internal redirection cycle` | Rewrite lặp hoặc fallback không có điểm dừng | Lần chuỗi URI sau mỗi rewrite |
| `proxy_pass` gửi sai URI | Rewrite + URI part của `proxy_pass` | Log đường dẫn phía backend |
| Request bỏ qua auth hoặc rate limit | Internal redirect đến location không có policy | Kiểm tra cả URI gốc và đích |
| Request khác nhau chỉ theo query nhận nhầm cache | Cache key/bypass không phù hợp | Kiểm tra key, cookie, auth và response header |
| WebSocket handshake không thành công | Header Upgrade/Connection hoặc HTTP version | Kiểm tra `map`, location và backend |
| Backend trả 502/504 | Lỗi upstream, kết nối hoặc timeout | Error log, upstream address/time và dịch vụ đích |

Một cấu hình có thể vượt qua `nginx -t` nhưng vẫn xử lý sai request khi runtime. Vì vậy, mỗi `if` cần được thử ít nhất **điều kiện đúng, điều kiện sai, path biên và trường hợp lỗi**.

### 11.2. Dùng log theo dõi URI

Đoạn cấu hình minh họa, khai báo bên trong `http`:

```nginx
log_format rewrite_trace
    '$remote_addr "$request" '
    'request_uri="$request_uri" uri="$uri" args="$args" '
    'status=$status upstream="$upstream_addr"';

access_log /var/log/nginx/rewrite-trace.log rewrite_trace;
```

`$request_uri` mô tả URI gốc; `$uri` là URI hiện tại khi log được ghi, có thể đã bị rewrite. Một dòng access log không tự ghi lại toàn bộ các location trung gian. Khi cần, phối hợp response header thử nghiệm, error log và `rewrite_log on;` ở môi trường kiểm soát.

Chú ý quyền ghi log, dữ liệu nhạy cảm trong query string và tác động hiệu năng khi bật logging chi tiết.

### 11.3. Xác minh đúng binary và cấu hình được nạp

```bash
nginx -v 2>&1
nginx -V 2>&1
nginx -t
nginx -T
```

`nginx -T` giúp đối chiếu file chính và các `include`, nhưng có thể in dữ liệu cấu hình cần bảo vệ. Nếu service dùng `-c`, `-p` hoặc chạy trong container, cần kiểm tra đúng binary và tham số khởi động.

Khi `nginx -t` thành công và muốn áp dụng cấu hình trong môi trường thích hợp:

```bash
nginx -s reload
```

Sau reload, vẫn phải gửi request và đối chiếu status, header, URI và backend thực tế.

## 12. Bảng lựa chọn giải pháp

| Nhu cầu | Cơ chế nên cân nhắc | Cần chú ý |
|---|---|---|
| Trả 405 khi method là TRACE tại một route | `if` đơn giản + `return 405` | Test GET/HEAD/TRACE |
| Chuyển hostname cũ sang hostname mới | HTTP `server_name` riêng + `return 301` | TLS, Host và URL đích |
| Nhận diện một path cố định | `location = /path` | Không nhầm `/path` với `/path/` |
| Phân vùng API và WebSocket | Các location riêng | Header proxy và timeout |
| Chọn upstream từ biến | `map` + một `proxy_pass` | Nguồn header tin cậy, resolver/URI |
| Chọn header cho WebSocket | `map $http_upgrade` | Backend hỗ trợ upgrade |
| Tìm file rồi fallback sang backend | `try_files` + `@named_location` | `root`/`alias` và quyền file |
| Giới hạn request theo IP | `limit_req_zone` và `limit_req` | Context và real client IP |
| Không cache request có Authorization | `map` + `proxy_cache_bypass`/`proxy_no_cache` | Không phải chính sách cache đầy đủ |
| Xác thực tài nguyên nhạy cảm | Backend, `auth_request` hoặc module auth | Không dùng query/header tự đặt làm bằng chứng |
| Rewrite URI có điều kiện | `rewrite ... last/break` | Vòng lặp và location đích |
| Giới hạn method theo quyền | `limit_except` + module access/auth | Khác biệt status 403/405 |

## 13. Bài tập áp dụng

### Bài 1. Kết quả của điều kiện biến

```nginx
location = /check {
    if ($arg_debug = 1) {
        return 200 "DEBUG\n";
    }

    return 200 "NORMAL\n";
}
```

**Câu hỏi:** `/check`, `/check?debug=1`, `/check?debug=0` và `/check/` nhận gì?

**Đáp án:** Ba URI đầu lần lượt nhận `NORMAL`, `DEBUG`, `NORMAL`. `/check/` không khớp exact location, nên kết quả tùy các location còn lại.

### Bài 2. Nhận diện vòng lặp

```nginx
location /api/ {
    if ($arg_rewrite = 1) {
        rewrite ^ /api/ last;
    }
    proxy_pass http://127.0.0.1:9000;
}
```

**Câu hỏi:** `GET /api/items?rewrite=1` có thể gặp vấn đề gì?

**Đáp án:** URI mới `/api/` lại chọn cùng location, query vẫn chứa `rewrite=1`, khiến điều kiện luôn đúng và tạo vòng lặp internal redirect, cuối cùng có thể trả 500.

### Bài 3. Bảo vệ một nhóm URI

**Câu hỏi:** Tại sao `if ($uri = /admin) { return 403; }` không đủ để cấm mọi URL quản trị?

**Đáp án:** Nó chỉ xét đúng URI `/admin`. URI `/admin/settings` không bằng `/admin`. Cần location/policy bao phủ toàn bộ cây route và kiểm tra quyền tại backend.

### Bài 4. Khác biệt `last` và `break`

```nginx
location = /old {
    rewrite ^ /new break;
    return 200 "old handler; uri=$uri\n";
}

location = /new {
    return 200 "new handler\n";
}
```

**Câu hỏi:** `/old` vào handler nào? Điều gì thay đổi nếu dùng `last`?

**Đáp án:** Với `break`, request tiếp tục trong `/old` dù `$uri` thành `/new`. Với `last`, Nginx tìm location lại và có thể vào `location = /new`.

### Bài 5. Cấu hình WebSocket

**Câu hỏi:** Cần kiểm tra `$http_upgrade` và đặt header Connection. Nên dùng `if` ở location không?

**Đáp án:** Có thể tránh `if` bằng `map $http_upgrade $connection_upgrade` ở `http`; dùng `proxy_set_header Connection $connection_upgrade;` và `proxy_set_header Upgrade $http_upgrade;` trong location WebSocket.

### Bài 6. Refactor phục vụ file

**Câu hỏi:** Nên thay chuỗi điều kiện `if (-f $request_filename)` và fallback proxy bằng gì?

**Đáp án:** Dùng `try_files $uri $uri/ @backend;` cùng named location `@backend`. Đây là cơ chế thiết kế sẵn cho kiểm tra file/thư mục và fallback.

### Bài 7. Vì sao `nginx -t` chưa đủ?

**Đáp án:** `-t` kiểm tra cú pháp/context và một số tài nguyên cấu hình; nó không chứng minh header đúng ở mọi nhánh, rewrite không lặp, policy không bị vượt qua hoặc URI backend nhận chính xác. Phải kiểm thử runtime.

## 14. Checklist review `if` trong location

Khi sửa một cấu hình có `if`, hãy kiểm tra lần lượt:

1. **Context hợp lệ:** `if` nằm trong HTTP `server`/`location`? Directive con có context `if in location` không?
2. **Mục đích nhánh:** nhánh chỉ `return`/rewrite đơn giản hay cố chuyển toàn bộ handler?
3. **Nguồn biến:** method, URI, query, header hay IP client? Giá trị có bị client tự đặt không?
4. **Truthiness và regex:** giá trị rỗng/`0`, hoa/thường và cách viết mẫu có đúng ý không?
5. **Thay đổi URI:** dùng `last` hay `break`? URI mới có đi lại cùng điều kiện?
6. **Location cuối:** có giữ được chính sách auth, cache, giới hạn, logging và proxy headers không?
7. **Backend:** path, query, method, `Host` và các header forwarding có đúng không?
8. **Giao thức:** HTTPS, WebSocket, gRPC có cấu hình đúng ở nơi xử lý cuối không?
9. **Kiểm thử:** đã chạy `nginx -t` và thử cả nhánh đúng/sai, đường dẫn biên, request lỗi chưa?
10. **Quan sát:** log có đủ URI gốc, URI hiện tại, status và upstream để điều tra không?

## 15. Kết luận

Directive `if` trong Nginx là một phần của **HTTP rewrite module**. Khi dùng trong `location`, nó nên phục vụ những điều kiện ngắn gọn, có hành vi rõ và dễ xác minh, đặc biệt khi nhánh kết thúc bằng `return`. Nó không thay thế được các cơ chế routing, auth, static file, cache và giới hạn lưu lượng chuyên dụng.

Với reverse proxy trước nhiều backend, cách thiết kế ổn định là đặt `map` và `upstream` ở `http`, tách các `location` theo đường dẫn, giữ handler proxy tại một context rõ ràng và xác minh mọi internal redirect. Kiểm tra cú pháp là bước bắt đầu; kiểm thử **cả hai nhánh điều kiện ở runtime** mới xác nhận được behavior thực tế.

## Tài liệu tham khảo

- [NGINX — ngx_http_rewrite_module: if](https://nginx.org/en/docs/http/ngx_http_rewrite_module.html#if)
- [NGINX — ngx_http_rewrite_module: rewrite](https://nginx.org/en/docs/http/ngx_http_rewrite_module.html#rewrite)
- [NGINX — ngx_http_core_module: location và try_files](https://nginx.org/en/docs/http/ngx_http_core_module.html#location)
- [NGINX — ngx_http_map_module: map](https://nginx.org/en/docs/http/ngx_http_map_module.html#map)
- [NGINX — ngx_http_proxy_module: proxy_pass](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_pass)
- [NGINX — ngx_http_limit_req_module](https://nginx.org/en/docs/http/ngx_http_limit_req_module.html)
