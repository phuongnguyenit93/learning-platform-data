# Phân biệt rewrite ở cấp server và cấp location trong Nginx

## 1. Bài toán: thay đường dẫn ở giai đoạn nào?

Giả sử một ứng dụng mới chuyển API từ `/legacy/users` sang `/api/users`, trong khi vẫn phải phục vụ tài nguyên tĩnh ở `/assets/` và giao diện ở `/`. Người dùng truy cập một tên miền, nhưng Nginx cần chọn đúng đích cho từng URI.

Hai cách khai báo dưới đây trông gần giống nhau:

```nginx
# Cách A: rewrite trong server.
server {
    listen 8080;
    server_name app.example.test;

    rewrite ^/legacy/(.*)$ /api/$1 last;

    location /api/ {
        proxy_pass http://127.0.0.1:3000;
    }
}
```

```nginx
# Cách B: rewrite trong location.
server {
    listen 8080;
    server_name app.example.test;

    location /legacy/ {
        rewrite ^/legacy/(.*)$ /api/$1 last;
    }

    location /api/ {
        proxy_pass http://127.0.0.1:3000;
    }
}
```

Trong hai ví dụ, request `GET /legacy/users` có thể được xử lý bởi location `/api/` và gửi đến backend dưới dạng `/api/users`. **Nhưng thời điểm rewrite xảy ra là khác nhau**:

- **Cấp `server`**: các directive thuộc rewrite module chạy ở **server rewrite phase**, trước khi Nginx chọn location cho URI.
- **Cấp `location`**: Nginx đã chọn một location, rồi chạy các directive rewrite ở **location rewrite phase**; một thay đổi URI có thể dẫn tới lựa chọn location mới.

Sự khác nhau này quan trọng khi có nhiều rule `location`, regex, `proxy_pass`, `try_files`, giới hạn truy cập, cache hoặc backend khác nhau.

Bài thuộc chương **URI và rewrite** của module **NETWORK_PROXY_NGINX**. Người học sẽ thực hành trong bối cảnh Nginx làm web server và reverse proxy với virtual host, `location`, `upstream`, TLS/HTTPS và các quy tắc vận hành thường gặp. Những phần liên quan đến cache, WebSocket, gRPC, rate limit, logging và chẩn đoán được giải thích khi chúng ảnh hưởng đến việc đổi URI và định tuyến.

Sau bài học, người học cần có khả năng phân tích **URI trước và sau rewrite**, **location đang có hiệu lực**, **địa chỉ/đường dẫn upstream thực sự nhận**, cũng như phân biệt được **rewrite nội bộ** với **redirect đến client**.

## 2. Ba khái niệm phải tách bạch

| Khái niệm | Nơi xảy ra | Điều thay đổi | Client có nhận phản hồi chuyển hướng? |
| --- | --- | --- | --- |
| **URI rewrite nội bộ** | Trong Nginx | URI hiện tại dùng để xử lý request; có thể làm chọn lại location | Không; client vẫn thấy URL đã yêu cầu |
| **HTTP redirect** | Nginx trả response | Trình duyệt/client được yêu cầu truy cập URL khác | Có, response 3xx có header `Location` |
| **Thay đường dẫn khi proxy** | Trong thao tác `proxy_pass` | URI gửi từ Nginx tới backend | Không nhất thiết; đây là mapping trên chặng Nginx → backend |

Ví dụ:

```text
Client: GET /legacy/users?active=1

(1) Internal rewrite:
    Nginx đổi URI đang xử lý:
      /legacy/users  ->  /api/users
    Client không được báo phải đổi URL.

(2) HTTP redirect:
    Nginx trả 301/302/308 với Location: /api/users?active=1
    Client quyết định có gửi request mới hay không.

(3) proxy_pass có phần URI:
    Client gửi /api/users
    Nginx chọn location /api/
    proxy_pass http://backend/
    Backend nhận /users, client vẫn thấy /api/users.
```

Một lệnh `rewrite` có thể tạo internal rewrite **hoặc** redirect tùy replacement và flag. Không nên coi mọi dòng bắt đầu bằng `rewrite` đều là chuyển hướng HTTP.

## 3. Nginx xử lý rewrite theo các giai đoạn nào?

Để nắm bản chất, hãy hình dung luồng xử lý cơ bản của một request HTTP:

```mermaid
flowchart TD
    A["Nhận HTTP request"]
    B["Chọn server theo IP:port và host"]
    C["Server rewrite phase<br/>chạy rewrite/return phù hợp ở cấp server"]
    D["Chọn location cho URI hiện tại"]
    E["Location rewrite phase<br/>chạy rewrite/return trong location"]
    F{"URI đổi và<br/>cần tìm location mới?"}
    G["Chọn location mới<br/>theo URI đã đổi"]
    H["Access, content handler<br/>file, proxy, cache, v.v."]
    I["Trả response"]
    A --> B --> C --> D --> E --> F
    F -->|"Có: last/internal redirect"| G --> E
    F -->|"Không: break/không rewrite"| H --> I
```

Đây là mô hình giản lược để học. Pipeline thực tế có nhiều phase, bao gồm xử lý server selection, rewrite, access, content và log; các module có thể can thiệp ở những phase khác nhau.

Theo thứ tự thông thường của `ngx_http_rewrite_module`:

1. Nginx chạy các directive rewrite được khai báo ở **cấp server**, theo thứ tự của chúng.
2. Nginx tìm location thích hợp dựa trên **URI hiện tại**.
3. Nginx chạy các directive rewrite trong location vừa chọn.
4. Nếu URI thay đổi theo cơ chế cần tìm location khác, Nginx lặp bước tìm và xử lý location; số vòng lặp được giới hạn để tránh redirect nội bộ vô hạn.

**Kết luận quan trọng:** rewrite ở server có thể thay đổi URI **trước khi location ban đầu được chọn**; rewrite trong location chỉ chạy **nếu location đó đã được chọn**.

Vì vậy, một rule ở server có thể ảnh hưởng nhiều đường dẫn thuộc cùng virtual host, còn rule trong location có phạm vi tự nhiên hẹp hơn theo cơ chế location matching. Tuy nhiên, dùng regex trong rewrite vẫn cần ràng buộc đủ chính xác để không vô tình đổi URI ngoài ý muốn.

## 4. Cú pháp `rewrite` và các flag cần hiểu

Cú pháp phổ biến:

```nginx
rewrite regex replacement [flag];
```

- `regex`: biểu thức chính quy dùng để kiểm tra URI hiện tại.
- `replacement`: URI hoặc URL mới, có thể sử dụng nhóm bắt `$1`, `$2`,...
- `flag`: quyết định dừng xử lý bộ directive, tìm location mới hay trả redirect cho client.

| Flag | Hành vi cốt lõi | Hệ quả khi dùng trong location |
| --- | --- | --- |
| Không chỉ định flag | Tiếp tục xét các directive rewrite tiếp theo; nếu URI đã đổi và cần chuyển phase, có thể tìm lại location | Dễ bị tác động bởi các rule rewrite tiếp theo |
| `last` | Dừng bộ rewrite hiện tại, tiến tới tìm location theo URI mới | **Tìm lại location**, có thể chạy sang location khác |
| `break` | Dừng bộ rewrite hiện tại, không yêu cầu tìm location mới do rule đó | **Ở lại cấu hình location hiện tại** để xử lý tiếp |
| `redirect` | Trả HTTP **302** cho client với URL chuyển hướng | Không tiếp tục proxy request ban đầu |
| `permanent` | Trả HTTP **301** cho client | Client có thể ghi nhớ redirect lâu dài |

**Phân biệt `last` và `break` là nội dung then chốt.** Cả hai đều dừng xử lý tập directive rewrite hiện tại, nhưng ở cấp location, `last` cho phép Nginx chọn lại location cho URI mới, còn `break` giữ nguyên cấu hình location hiện tại.

Ở **cấp server**, trước thời điểm chọn location, không có location nào để “giữ lại”. Vì vậy không thể lấy cách hiểu “`break` giữ location” rồi áp dụng nguyên xi cho một rewrite nằm trong `server`; Nginx vẫn phải tìm location cho request khi đi tới giai đoạn đó.

Nếu replacement là URL tuyệt đối bắt đầu bằng `http://`, `https://` hoặc `$scheme` theo cú pháp được hỗ trợ, Nginx có thể tạo redirect cho client thay vì internal rewrite. Để tránh nhập nhằng trong bài thực hành, các ví dụ redirect sẽ dùng `return` hoặc flag `redirect`/`permanent` rõ ràng.

## 5. Rewrite ở cấp server: đổi URI trước khi chọn location

Cấu hình dưới đây có ba nhánh xử lý:

```nginx
server {
    listen 8080;
    server_name app.example.test;

    # Được xử lý trong server rewrite phase.
    rewrite ^/legacy/api/(.*)$ /api/$1 last;

    location ^~ /api/ {
        proxy_pass http://127.0.0.1:3000;
        add_header X-Route api always;
    }

    location ^~ /assets/ {
        alias /srv/app/assets/;
        try_files $uri =404;
        add_header X-Route assets always;
    }

    location / {
        proxy_pass http://127.0.0.1:4173;
        add_header X-Route frontend always;
    }
}
```

Khi client gọi `/legacy/api/users`:

1. Nginx xác định `server` đang xử lý request.
2. Rule cấp server khớp `^/legacy/api/(.*)$`, lấy `$1 = users`.
3. URI hiện tại được thay thành `/api/users`.
4. Nginx tìm location dựa trên `/api/users`; `location ^~ /api/` được chọn.
5. Nginx proxy tới `127.0.0.1:3000`. Vì `proxy_pass` **không kèm phần URI**, backend nhận URI đã được rewrite, tức `/api/users` trong tình huống này.

Điểm mấu chốt: **location dành cho `/legacy/api/` không cần được chọn trước**. Nếu viết một location chuyên biệt để bắt `/legacy/api/` nhưng mong nó chạy sau rule server-level trên, có thể location ấy sẽ không bao giờ thấy những request đã được đổi sang `/api/`.

### Khi nào rewrite cấp server hữu ích?

- Chuẩn hóa **một nhóm đường dẫn cũ** trước khi Nginx quyết định cách xử lý.
- Áp dụng một quy tắc chung cho toàn virtual host, ví dụ bỏ prefix phiên bản cũ của URL.
- Chuyển URI đến một nhánh location đã được tổ chức rõ, tránh lặp quy tắc giữa nhiều location.

Nhưng **không nên dùng rule quá rộng**:

```nginx
# Ví dụ không nên sao chép khi không hiểu đầy đủ:
rewrite ^/(.*)$ /api/$1 last;
```

Regex này có thể đổi cả `/assets/logo.png` và `/dashboard` sang `/api/...`, khiến những location dành cho tài nguyên tĩnh và frontend không được chọn như ý định. Rule chuẩn hóa ở cấp server nên có prefix đủ cụ thể và có bộ test cho các đường dẫn không được phép bị ảnh hưởng.

## 6. Rewrite ở cấp location: chỉ chạy sau khi đã match

Ta chuyển rule vào location:

```nginx
server {
    listen 8080;
    server_name app.example.test;

    location ^~ /legacy/api/ {
        rewrite ^/legacy/api/(.*)$ /api/$1 last;
    }

    location ^~ /api/ {
        proxy_pass http://127.0.0.1:3000;
        add_header X-Route api always;
    }

    location / {
        proxy_pass http://127.0.0.1:4173;
        add_header X-Route frontend always;
    }
}
```

Với `GET /legacy/api/users`:

1. Nginx chọn `location ^~ /legacy/api/` dựa trên URI ban đầu.
2. Trong location này, `rewrite` đổi URI sang `/api/users` và dùng `last`.
3. Nginx **tìm lại location** theo URI mới.
4. `location ^~ /api/` được chọn và thực hiện `proxy_pass`.

Kết quả thường giống ví dụ cấp server, nhưng đường đi **không giống**: location `/legacy/api/` đã thực sự được chọn và chạy directive rewrite của nó.

### Khi nào chọn cấp location?

- Quy tắc chỉ có ý nghĩa trong một prefix hoặc exact location cụ thể.
- Muốn đọc cấu hình thấy rõ nhóm URI nào được phép đổi.
- Muốn kết hợp xử lý rewrite với logic riêng của nhánh, có chủ đích về `last` hoặc `break`.
- Muốn tránh một rewrite toàn server ảnh hưởng những route khác.

Lưu ý: dùng `last` trong location sẽ **chuyển qua một lượt tìm location mới**. Không nên mặc định những directive khác trong location cũ tiếp tục có hiệu lực. Quy tắc rate limit, cache hay proxy phải được bố trí trong location thực sự xử lý request sau lần tìm lại, nếu cần chúng bảo vệ hoặc xử lý request cuối cùng.

## 7. So sánh trực tiếp bằng dòng thời gian

| Bước | Rewrite ở `server` | Rewrite ở `location` |
| --- | --- | --- |
| Nhận `/legacy/api/users` | Nhận URL gốc | Nhận URL gốc |
| Rewrite đầu tiên | Chạy trước khi chọn location | Chỉ chạy sau khi chọn `/legacy/api/` |
| URI sau rewrite | `/api/users` | `/api/users` |
| Location được chọn đầu tiên | `/api/` | `/legacy/api/` |
| Cần chọn lại location? | Chọn lần đầu sau server rewrite | Có, khi dùng `last` |
| Location xử lý nội dung cuối | `/api/` | `/api/` |
| Lỗi dễ gặp | Rule quá rộng, đổi mọi route trước matching | Dùng nhầm `break` khiến request không vào location mới |

```mermaid
flowchart LR
    A["GET /legacy/api/users"]
    S["Server rewrite<br/>/api/users"]
    LS["Chọn location /api/"]
    B["GET /legacy/api/users"]
    LL["Chọn location /legacy/api/"]
    R["Location rewrite last<br/>/api/users"]
    LF["Chọn lại location /api/"]
    A --> S --> LS
    B --> LL --> R --> LF
```

Đặt rewrite ở đâu không chỉ là một lựa chọn tổ chức file. **Giai đoạn chạy quyết định location nào nhìn thấy request**, và điều đó ảnh hưởng các directive xử lý nội dung cũng như các chính sách bảo vệ gắn với location.

## 8. `last` và `break`: hai kết quả khác nhau trong location

Xét một backend API thực sự xử lý đường dẫn `/users`. Nginx muốn chuyển URI công khai `/old/users` thành `/users`.

### Ví dụ A — `last` chọn location mới

```nginx
location ^~ /old/ {
    rewrite ^/old/(.*)$ /$1 last;
}

location /users {
    proxy_pass http://127.0.0.1:3000;
    add_header X-Route users always;
}

location / {
    return 404;
}
```

Request `/old/users` bắt đầu ở `/old/`, được đổi thành `/users`, sau đó Nginx tìm lại location và chọn `/users`. Proxy handler ở location mới được sử dụng.

### Ví dụ B — `break` giữ location hiện tại

```nginx
location ^~ /old/ {
    rewrite ^/old/(.*)$ /$1 break;

    proxy_pass http://127.0.0.1:3000;
    add_header X-Route old-break always;
}

location /users {
    return 410;
}
```

Request `/old/users` được đổi URI thành `/users` nhưng **tiếp tục xử lý bằng cấu hình `location ^~ /old/`**. Nó được proxy đến backend từ chính location này; `location /users` không được chọn lại. Response có thể chứa `X-Route: old-break` nếu header được thêm ở nhánh này.

### Sơ đồ quyết định

```text
GET /old/users
      |
      v
location /old/
      |
      +-- rewrite ... /users last
      |        |
      |        +-- tìm location /users
      |                 |
      |                 +-- xử lý theo location /users
      |
      +-- rewrite ... /users break
               |
               +-- không tìm location mới vì rewrite này
               +-- xử lý tiếp theo location /old/
```

**Bẫy thực tế:** nếu dùng `break` rồi tưởng Nginx sẽ vào `location /users` để nhận `proxy_pass`, có thể request dừng ở location cũ với handler không mong muốn hoặc trả `404`. Ngược lại, dùng `last` khi cần giữ handler hiện tại cũng có thể làm request rơi sang fallback hoặc regex location khác.

## 9. Tương tác giữa rewrite và `proxy_pass`

Khi Nginx dùng reverse proxy, có **hai cơ chế đổi path** cần phân biệt:

1. `rewrite` đổi URI hiện tại trong quá trình xử lý request.
2. `proxy_pass` **có phần URI** có thể thay prefix của URI khớp location bằng phần URI cấu hình trong địa chỉ upstream.

### Trường hợp không có rewrite

```nginx
location /api/ {
    proxy_pass http://127.0.0.1:3000/;
}
```

Khi client gọi `/api/users`, Nginx thay phần `/api/` bằng `/`, nên backend nhận `/users`.

Nếu không có dấu slash sau port:

```nginx
location /api/ {
    proxy_pass http://127.0.0.1:3000;
}
```

`proxy_pass` không có phần URI, nên trong trường hợp không rewrite backend thường nhận `/api/users`.

### Trường hợp `rewrite ... break` trong location proxy

```nginx
location /legacy/ {
    rewrite ^/legacy/(.*)$ /api/$1 break;
    proxy_pass http://127.0.0.1:3000/;
}
```

Ở trường hợp **URI bị thay bằng rewrite với `break` và vẫn xử lý bằng chính location ấy**, Nginx bỏ qua phần URI `/` được khai báo trong `proxy_pass` và chuyển **URI đã thay đổi đầy đủ** sang upstream. Với request `/legacy/users`, backend nhận `/api/users`, không phải `/users`.

Để cấu hình tự giải thích rõ hơn, thường nên viết:

```nginx
location /legacy/ {
    rewrite ^/legacy/(.*)$ /api/$1 break;
    proxy_pass http://127.0.0.1:3000;
}
```

Cả hai cách trong tình huống cụ thể trên đều dẫn tới URI đã rewrite, nhưng phiên bản **không có phần URI ở `proxy_pass`** tránh việc người đọc đoán sai đường dẫn backend.

### Trường hợp `rewrite ... last`

```nginx
location /legacy/ {
    rewrite ^/legacy/(.*)$ /api/$1 last;
}

location /api/ {
    proxy_pass http://127.0.0.1:3000/;
}
```

Với `/legacy/users`, Nginx tìm lại location thành `/api/` và sau đó `proxy_pass .../` **bỏ prefix `/api/`**. Backend sẽ nhận `/users`. Điều này khác với ví dụ `break` phía trên.

| Cấu hình chính | URI client | Location xử lý cuối | URI backend |
| --- | --- | --- | --- |
| `rewrite ... /api/$1 break; proxy_pass http://backend;` trong `/legacy/` | `/legacy/users` | `/legacy/` | `/api/users` |
| `rewrite ... /api/$1 last;`, sau đó `location /api/ { proxy_pass http://backend; }` | `/legacy/users` | `/api/` | `/api/users` |
| `rewrite ... /api/$1 last;`, sau đó `location /api/ { proxy_pass http://backend/; }` | `/legacy/users` | `/api/` | `/users` |

Các kết quả giả định prefix location đơn giản, không dùng thêm `rewrite`, biến trong `proxy_pass` hoặc internal redirect khác. Khi dùng regex location, named location và biến, quy tắc ánh xạ URI của `proxy_pass` có điểm khác; cần kiểm thử tình huống thực tế.

## 10. URI, query string và biến `$uri`, `$request_uri`

Một request thông thường có thể gồm:

```http
GET /legacy/users?role=editor&page=2 HTTP/1.1
Host: app.example.test
```

Trong Nginx:

- `$request_uri` biểu diễn URI **nguyên gốc của request** cùng query string (ví dụ `/legacy/users?role=editor&page=2`).
- `$uri` là URI hiện tại đã được chuẩn hóa, **không bao gồm query string**; giá trị này có thể thay đổi sau rewrite hoặc internal redirect.
- `$args` là query string hiện tại (ví dụ `role=editor&page=2`).
- `$is_args` có giá trị `?` nếu `$args` không rỗng, ngược lại là chuỗi rỗng.

```nginx
rewrite ^/legacy/(.*)$ /api/$1 last;
```

Mặc định, nếu replacement không tự khai báo phần query, các request arguments hiện có được giữ lại. Ví dụ:

| Request gốc | URI mới sau rewrite | Query còn lại |
| --- | --- | --- |
| `/legacy/users` | `/api/users` | Không có |
| `/legacy/users?role=editor` | `/api/users` | `role=editor` |
| `/legacy/v2/orders?id=7&page=2` | `/api/v2/orders` | `id=7&page=2` |

### Thay query và bỏ query cũ có chủ đích

Nếu replacement chứa query mới, Nginx thường **nối thêm query string cũ** vào sau. Ví dụ:

```nginx
rewrite ^/old-search$ /search?source=legacy last;
```

Với request `/old-search?q=nginx`, URI/query dùng tiếp theo có thể thành `/search?source=legacy&q=nginx`.

Muốn **loại bỏ query string cũ**, thêm dấu `?` vào cuối replacement:

```nginx
rewrite ^/legacy/item/(.*)$ /api/item/$1? last;
```

Với `/legacy/item/42?debug=1`, URI mới là `/api/item/42`, không còn `debug=1`. Việc bỏ query có thể phá phân trang, bộ lọc hoặc chữ ký request; chỉ áp dụng khi nghiệp vụ thực sự yêu cầu.

Cũng có thể chủ động chuyển hướng kèm query bằng `return` và `$request_uri` trong bài toán chuyển host:

```nginx
return 308 https://app.example.test$request_uri;
```

Ví dụ này nên dùng ở **server HTTP** chịu trách nhiệm chuyển host/HTTPS. Tránh tạo chuỗi redirect dựa trên một `Host` không được kiểm soát nếu nó có thể dẫn đến open redirect hoặc chuyển hướng sang domain không mong muốn.

### Tác động lên cache và xác thực

Rewrite có thể làm request đi vào một `location` dùng `proxy_cache` hoặc `limit_req` khác. Cache key có thể phụ thuộc `$uri`, `$request_uri`, `$args`, tên host hoặc biến tự định nghĩa, nên thay URI có thể làm thay đổi key hoặc làm nhiều URI ánh xạ đến cùng resource. Với API có dữ liệu riêng tư, cần kiểm tra cách chọn key, `Authorization`/cookie và quyền truy cập.

Đặc biệt, đừng cho rằng `$request_uri` sẽ tự phản ánh URI đã rewrite. Nếu dùng biến này trong cache key, log hoặc header gửi tới upstream, có thể nó vẫn biểu diễn URI gốc thay vì URI hiện tại.

## 11. `return` và redirect: khi nào không cần `rewrite`?

Nếu mục tiêu là yêu cầu client **truy cập URL mới**, `return` thường diễn đạt rõ hơn một regex rewrite không cần thiết.

```nginx
server {
    listen 80;
    server_name app.example.test;

    return 308 https://app.example.test$request_uri;
}
```

Mã `308 Permanent Redirect` giữ nguyên method và body theo chuẩn HTTP khi client thực hiện chuyển hướng. Mã `301` cũng là chuyển hướng vĩnh viễn, nhưng hành vi chuyển POST thành GET tồn tại ở một số client vì tương thích lịch sử; vì vậy cần chọn mã theo đối tượng client và tính chất API.

Với đường dẫn cụ thể:

```nginx
location = /old-login {
    return 308 /login;
}
```

Nginx trả response HTTP có header `Location` trỏ đến `/login`; client phát sinh request mới nếu quyết định theo redirect. Đây **không phải** internal rewrite.

Dùng `rewrite ... redirect` hoặc `rewrite ... permanent` khi thực sự cần regex và capture groups để tạo Location:

```nginx
location ~ ^/old-docs/(.*)$ {
    rewrite ^/old-docs/(.*)$ /docs/$1 permanent;
}
```

Ví dụ có thể thay đổi URL `/old-docs/install` thành `/docs/install` bằng HTTP 301. Nếu chỉ cần đổi một route chính xác, `return 301 /docs/install;` thường ít phức tạp hơn.

### So sánh phản hồi cho client

| Cấu hình | Client nhận gì | Client thấy URL mới ngay không? |
| --- | --- | --- |
| `rewrite ^/old$ /new last;` | Một response của resource sau internal rewrite | Không |
| `rewrite ^/old$ /new redirect;` | `302` với `Location` | Có, nếu client theo redirect |
| `rewrite ^/old$ /new permanent;` | `301` với `Location` | Có, nếu client theo redirect |
| `return 308 /new;` | `308` với `Location` | Có, nếu client theo redirect |

Không thể xác minh một internal rewrite chỉ bằng cách nhìn thanh địa chỉ của trình duyệt. Nên kiểm tra response header/log hoặc endpoint echo để thấy route và URI thực tế.

## 12. Quan hệ giữa rewrite, `try_files` và internal redirect

`rewrite` không phải cách duy nhất để Nginx tìm handler khác cho một URI. `try_files` cũng có thể tạo **internal redirect** khi các tệp kiểm tra không tồn tại.

Ví dụ frontend SPA:

```nginx
server {
    listen 8080;
    server_name app.example.test;

    root /srv/app/dist;

    location ^~ /api/ {
        proxy_pass http://127.0.0.1:3000;
    }

    location ^~ /assets/ {
        try_files $uri =404;
    }

    location / {
        try_files $uri $uri/ /index.html;
    }
}
```

Request `/dashboard`:

1. Nginx chọn `location /`.
2. `try_files` thử `/srv/app/dist/dashboard` và đường dẫn thư mục tương ứng.
3. Nếu không có, `try_files` chuyển nội bộ đến `/index.html`.
4. Nginx xử lý URI mới và trả file HTML để router client-side của SPA hiển thị trang `/dashboard`.

Cách này không yêu cầu HTTP redirect tới `/index.html`: URL trên trình duyệt vẫn là `/dashboard`.

Với API, tránh để một API route không tồn tại trả về HTML frontend từ fallback, vì client mong JSON có thể nhận response `200 text/html` gây lỗi khó chẩn đoán. Tương tự, tệp `/assets/missing.js` nên trả `404` thay vì nội dung `index.html`.

**Đặt `rewrite` và `try_files` liên tiếp không tự bảo đảm thứ tự như người đọc tưởng.** `rewrite` thuộc rewrite phase, còn `try_files` xử lý ở phase khác; sau một internal redirect, location có thể được chọn lại. Muốn hiểu một request đi đâu phải theo luồng phase và location thực tế, không chỉ đọc các dòng từ trên xuống trong file cấu hình.

## 13. Thứ tự directive và bẫy `if`

Các directive của `ngx_http_rewrite_module` được thực thi theo thứ tự quy định trong từng phase tương ứng. Bên trong một `server` hoặc `location`, thứ tự các lệnh `rewrite`/`return` có thể tạo kết quả khác nhau khi một rule thay URI trước khi rule kế tiếp được xét.

```nginx
server {
    listen 8080;

    rewrite ^/v1/(.*)$ /api/$1;
    rewrite ^/api/legacy/(.*)$ /api/$1 last;

    location /api/ {
        proxy_pass http://127.0.0.1:3000;
    }
}
```

Nếu request `/v1/legacy/users`, rule thứ nhất có thể đổi URI thành `/api/legacy/users`; rule thứ hai tiếp tục xét URI mới và đổi thành `/api/users`. Đây là một ví dụ **không có flag ở rule đầu** để minh họa việc các rewrite trong cùng bộ có thể chạy tiếp.

Nginx cho phép `if` thuộc rewrite module trong ngữ cảnh `server` và `location`. Tuy nhiên, trong `location`, một số kiểu kết hợp `if` với directive xử lý nội dung có ngữ nghĩa khó dự đoán và dễ gây lỗi cấu hình. Khi chỉ cần redirect theo đường dẫn, **exact/prefix location hoặc `return`** thường rõ ràng hơn:

```nginx
# Dễ đọc và dễ test:
location = /obsolete {
    return 410;
}
```

Thay vì dựng một chuỗi điều kiện phức tạp:

```nginx
# Ví dụ không khuyến nghị dùng cho bài toán đơn giản:
if ($uri = /obsolete) {
    return 410;
}
```

`if` không hoàn toàn “bị cấm”, nhưng cần hiểu nó hoạt động trong rewrite module và chỉ dùng khi điều kiện đã được kiểm thử, nhất là khi kết hợp với `proxy_pass`, `try_files` hoặc thay đổi handler.

## 14. Vòng lặp rewrite và lỗi `500`

Nginx cho phép lặp việc tìm location sau khi URI được rewrite, nhưng đặt giới hạn vòng lặp để không xử lý mãi.

Ví dụ cấu hình **cố ý sai**:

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

Request `/a` đi theo chuỗi:

```text
/a -> location = /a
       rewrite last -> /b
/b -> location = /b
       rewrite last -> /a
/a -> location = /a
       rewrite last -> /b
...
```

Vì mỗi vòng đổi URI và lại tìm location, Nginx có thể kết thúc bằng **HTTP 500 Internal Server Error** sau khi vượt giới hạn internal redirection. Log có thể chứa thông báo về rewrite/internal redirection cycle.

Cần tránh:

- Rewrite A → B rồi location B rewrite về A.
- Dùng `last` trong location nhưng URI mới vẫn khớp một rule rewrite tạo đường vòng.
- Kết hợp `try_files`/`error_page` và rewrite khiến fallback lặp vào chính nó.

**Cách xử lý:** vẽ lại các trạng thái URI, đảm bảo mỗi lần rewrite tiến tới một URI ổn định hoặc một content handler cuối cùng; dùng `break` khi cần giữ handler hiện tại, hoặc chuyển cấu hình sang `return` nếu mong client tự điều hướng.

Đừng chỉ tăng timeout hoặc số worker khi gặp `500` do loop. Bản chất là sai logic định tuyến, không phải vấn đề hiệu năng.

## 15. Ví dụ thực hành hoàn chỉnh: API cũ, API mới và trang tĩnh

Giả sử máy lab có:

- API backend lắng nghe tại `127.0.0.1:3000`, hỗ trợ route `/api/users`.
- Frontend lắng nghe tại `127.0.0.1:4173`.
- File `/srv/app/assets/main.css` tồn tại và Nginx có quyền đọc.
- Client kiểm tra trên cổng `8080` với `Host: app.example.test`.

Mục tiêu:

1. `/legacy/api/users` đổi URI **trong server phase** thành `/api/users`.
2. `/v1/users` đổi URI **trong location phase với `last`** thành `/api/users`.
3. `/debug-api/users` đổi thành `/api/users` bằng **`break`** nhưng giữ location debug.
4. `/assets/*` lấy file tĩnh; `/` và các route còn lại chuyển đến frontend.
5. `/old-login` trả redirect HTTP 308 tới `/login`.

Cấu hình đặt dưới ngữ cảnh `http` (ví dụ trong file `conf.d/app.conf` nếu `nginx.conf` đã include thư mục này):

```nginx
log_format rewrite_trace
    '$remote_addr "$request" host=$host '
    'request_uri="$request_uri" current_uri="$uri" args="$args" '
    'status=$status upstream=$upstream_addr '
    'upstream_status=$upstream_status request_time=$request_time';

server {
    listen 8080;
    server_name app.example.test;

    access_log /var/log/nginx/rewrite-access.log rewrite_trace;
    error_log  /var/log/nginx/rewrite-error.log warn;

    # Cấp server: chạy trước khi chọn location.
    rewrite ^/legacy/api/(.*)$ /api/$1 last;

    # Exact redirect: client nhận 308.
    location = /old-login {
        return 308 /login;
    }

    # Cấp location: chọn lại location sau rewrite.
    location ^~ /v1/ {
        rewrite ^/v1/(.*)$ /api/$1 last;
    }

    # Cấp location: ở lại location cũ sau rewrite.
    location ^~ /debug-api/ {
        rewrite ^/debug-api/(.*)$ /api/$1 break;

        proxy_pass http://127.0.0.1:3000;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        add_header X-Route debug-break always;
    }

    # Nhánh API đích.
    location ^~ /api/ {
        proxy_pass http://127.0.0.1:3000;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        add_header X-Route api always;
    }

    # File tĩnh.
    location ^~ /assets/ {
        alias /srv/app/assets/;
        try_files $uri =404;
        add_header X-Route assets always;
    }

    # Frontend fallback.
    location / {
        proxy_pass http://127.0.0.1:4173;
        proxy_set_header Host $host;
        add_header X-Route frontend always;
    }
}
```

Giải thích một số lựa chọn:

- `location ^~ /api/` và `location ^~ /assets/` giảm nguy cơ regex location khác giành request của hai nhánh này.
- Ở `/api/`, `proxy_pass` không có phần URI để backend nhận `/api/users`. Nếu backend định nghĩa route `/users` thì cần thiết kế mapping khác.
- `/debug-api/` dùng `break` và `proxy_pass` không phần URI, do đó backend cũng nhận `/api/users` nhưng response được xử lý bởi config của location debug.
- `X-Route` chỉ để kiểm chứng nhánh xử lý trong lab; bỏ hoặc chỉnh theo chính sách header production.
- `log_format` phải được đặt trong ngữ cảnh `http`; nếu site được include vào `http` thì không thêm một khối `http { ... }` nữa.
- Ví dụ lab dùng HTTP. Khi triển khai công khai, TLS/HTTPS, hostname, firewall, proxy chain và quyền truy cập cần được cấu hình theo hạ tầng thực tế.

### Bảng dự đoán request

| Request vào Nginx | Rewrite xảy ra ở đâu? | URI dùng sau rewrite | Location xử lý response | Kỳ vọng |
| --- | --- | --- | --- | --- |
| `/legacy/api/users` | Server | `/api/users` | `^~ /api/` | Proxy API, `X-Route: api` |
| `/legacy/api/users?role=dev` | Server | `/api/users` + query | `^~ /api/` | API nhận query `role=dev` |
| `/v1/users` | Location `/v1/` với `last` | `/api/users` | `^~ /api/` | Proxy API, `X-Route: api` |
| `/debug-api/users` | Location `/debug-api/` với `break` | `/api/users` | Giữ `^~ /debug-api/` | Proxy API, `X-Route: debug-break` |
| `/api/users` | Không cần rewrite | `/api/users` | `^~ /api/` | Proxy API |
| `/assets/main.css` | Không | `/assets/main.css` | `^~ /assets/` | File tĩnh |
| `/dashboard` | Không | `/dashboard` | `/` | Proxy frontend |
| `/old-login` | HTTP redirect | Không có internal rewrite | `= /old-login` | `308` tới `/login` |

**Chú ý đường dẫn biên:** `/v1` không khớp `location ^~ /v1/` vì thiếu slash cuối. Với cấu hình ví dụ, nó đi vào frontend fallback. Nếu muốn `/v1` có hành vi cụ thể, cần thêm exact location hoặc rule khác có chủ đích.

## 16. Kiểm tra bằng `curl` và log

### Xác minh cấu hình trước khi áp dụng

```bash
sudo nginx -t
sudo nginx -T
```

Nếu kiểm tra thành công, áp dụng theo môi trường (ví dụ Linux có systemd):

```bash
sudo systemctl reload nginx
```

`nginx -T` in toàn bộ cấu hình đang được nạp, hữu ích khi có nhiều file include và location regex. Đầu ra có thể chứa cấu hình nội bộ; quản lý việc chia sẻ phù hợp.

### Gửi request vào đúng virtual host

Dùng `curl` với header Host khi thử từ máy local:

```bash
curl -i -H 'Host: app.example.test' \
  http://127.0.0.1:8080/legacy/api/users

curl -i -H 'Host: app.example.test' \
  http://127.0.0.1:8080/v1/users

curl -i -H 'Host: app.example.test' \
  http://127.0.0.1:8080/debug-api/users

curl -i -H 'Host: app.example.test' \
  http://127.0.0.1:8080/api/users

curl -i -H 'Host: app.example.test' \
  http://127.0.0.1:8080/assets/main.css

curl -i -H 'Host: app.example.test' \
  http://127.0.0.1:8080/old-login
```

Kỳ vọng chính:

- `/legacy/api/users` và `/v1/users`: header `X-Route: api` khi request đạt đến handler API.
- `/debug-api/users`: header `X-Route: debug-break` vì location debug được giữ lại.
- `/assets/main.css`: header `X-Route: assets` nếu file tồn tại hoặc response được xử lý tại nhánh asset.
- `/old-login`: HTTP `308` với header `Location` trỏ về `/login`; **không** có request mới tới `/login` nếu `curl` không theo redirect.

HTTP status cuối ở các nhánh proxy còn phụ thuộc backend. Một `404` do backend trả có thể đồng thời xuất hiện với `X-Route: api`, chứng tỏ **đã chọn đúng location nhưng backend không có route tương ứng**.

Muốn xem chuỗi redirect nhiều bước, dùng:

```bash
curl -IL -H 'Host: app.example.test' \
  http://127.0.0.1:8080/old-login
```

`-L` cho phép `curl` theo redirect; không dùng `-L` khi đang kiểm tra riêng response redirect ban đầu.

### Đọc cả URI gốc và URI hiện tại trong log

Một dòng log giả định:

```text
192.0.2.10 "GET /legacy/api/users HTTP/1.1" host=app.example.test request_uri="/legacy/api/users" current_uri="/api/users" args="" status=200 upstream=127.0.0.1:3000 upstream_status=200 request_time=0.018
```

Ở đây `request_uri` giữ đường dẫn gốc, còn `current_uri` phản ánh URI sau rewrite. Log giúp xác nhận rewrite xảy ra, nhưng để biết backend **thực sự** nhận đường dẫn nào (đặc biệt nếu `proxy_pass` có URI hoặc cấu hình rewrite khác), hãy quan sát log/backend echo endpoint.

Có thể kiểm tra bằng log/error và response header thay vì đoán từ file cấu hình:

```bash
sudo tail -n 100 /var/log/nginx/rewrite-access.log
sudo tail -n 100 /var/log/nginx/rewrite-error.log
```

Trong một số môi trường, tên file log khác hoặc log được chuyển đến stdout/stderr của container. Nếu Nginx chạy trong container, kiểm tra `docker logs` và cấu hình `access_log`/`error_log`.

## 17. Các lỗi thường gặp và hướng điều tra

| Hiện tượng | Khả năng nguyên nhân | Cách kiểm chứng |
| --- | --- | --- |
| Request vào `/legacy/api/` nhưng handler ở `/legacy/` không chạy | Rewrite cấp server đã đổi URI trước khi chọn location | Kiểm tra thứ tự phase, `$uri` và `$request_uri` |
| `rewrite ... last` không giữ cấu hình location hiện tại | `last` yêu cầu tìm location mới | Xem location được chọn sau rewrite và các rule regex/prefix |
| `rewrite ... break` không chuyển sang location mới | `break` giữ xử lý trong location hiện tại | Kiểm tra handler và header/log của location cũ |
| Backend nhận `/users` thay vì `/api/users` | `proxy_pass` có phần URI `/` đã thay prefix | So sánh `proxy_pass http://backend/;` và `proxy_pass http://backend;` |
| Backend nhận `/api/users` dù `proxy_pass` ghi `http://backend/` | Rewrite với `break` trong cùng location khiến phần URI ở `proxy_pass` bị bỏ qua | Kiểm tra rewrite flag, backend log |
| Query string bị giữ ngoài ý muốn | Rewrite mặc định tiếp tục dùng query cũ | Xem replacement có query và ký tự `?` cuối không |
| Query string biến mất | Replacement rewrite kết thúc bằng `?` hoặc rule khác thay query | Kiểm tra `$args` và URL client |
| Trình duyệt không đổi URL nhưng nội dung mới | Internal rewrite | Xem có response 3xx/Location hay không |
| Redirect sang URL lạ/vòng lặp | Nhiều rule `return`/`rewrite` hoặc proxy TLS không nhận diện đúng scheme | Dùng `curl -I`, `curl -IL` và log từng hop |
| HTTP `500` sau một chuỗi rewrite | Internal redirection cycle | Đọc error log, vẽ các bước URI và location |
| API 404 nhưng Nginx đang chạy | Mapping URI sang backend sai hoặc backend thiếu route | Ghi log URI/`$upstream_addr`, gọi backend trực tiếp |
| Rewrite đúng ở một site nhưng sai site khác | Khác `server_name`, `listen` hoặc `include` | `nginx -T`, header Host và địa chỉ/cổng thực nhận |
| `location ~` giành request ngoài ý muốn | Regex có thể thắng prefix thường | Kiểm tra ưu tiên location; cân nhắc `^~` |

### Chẩn đoán theo từng ranh giới

Khi nhận lỗi, hãy trả lời theo thứ tự:

1. **Server nào nhận request?** Xác định IP/cổng, Host/SNI và `server_name`.
2. **Server rewrite đã đổi URI chưa?** Đối chiếu `$request_uri` với `$uri`, xem rule cấp server.
3. **Location đầu tiên là gì?** Dựa trên URI tại thời điểm matching và thuật toán exact/prefix/regex.
4. **Location rewrite dùng `last` hay `break`?** Xem có chọn location mới hay giữ handler cũ.
5. **`proxy_pass` có URI không?** Kiểm tra prefix được thay thế và path backend thực nhận.
6. **Ai trả HTTP status cuối?** Từ Nginx, frontend hay backend; xem `$upstream_status` và error log.

Cách phân tích theo giai đoạn tránh sửa sai một tầng. Ví dụ `502` thường phản ánh kết nối Nginx → upstream thất bại, trong khi `404` có thể đến từ location static hoặc backend đã nhận URI không đúng.

## 18. Những lưu ý khi mở rộng cấu hình thực tế

### Virtual host và HTTPS

Server rewrite chỉ chạy trong **server block được chọn**. Nếu cùng một domain có server HTTP port 80 và HTTPS port 443, chúng là hai khối cấu hình khác nhau; rule rewrite phải được đặt đúng nơi. Một `return 308 https://app.example.test$request_uri;` ở server HTTP chuyển client sang HTTPS; nó không tự làm rule đổi `/legacy` được chạy ở server HTTPS.

Nếu có CDN/load balancer phía trước, lưu ý việc chuyển hướng HTTP ↔ HTTPS ở nhiều tầng có thể tạo vòng lặp. Dùng hostname đích cố định khi có thể và chỉ tin các header giao thức gốc do proxy được xác thực/trusted gửi.

### Rate limiting, access control và cache

Vì `rewrite ... last` có thể chọn location mới, các rule `limit_req`, `allow`/`deny`, authentication và `proxy_cache` nên được kiểm tra ở **handler thực sự xử lý request**. Một rule bảo vệ đặt trong location cũ rồi rewrite `last` sang location mới không tự đảm bảo quyền truy cập ở location mới được thực thi như bạn mong muốn.

Đối với dữ liệu API theo người dùng, xem xét `Cache-Control`, cookie và `Authorization` khi dùng cache; không cache chung response nhạy cảm chỉ vì nhiều URL sau rewrite trỏ đến cùng một URI.

### WebSocket và gRPC

Nếu một đường dẫn `/ws/` được rewrite sang backend WebSocket, location cuối phải có cấu hình truyền header upgrade và timeout phù hợp. Với gRPC, location cuối thường dùng `grpc_pass` và HTTP/2 theo kiến trúc. `rewrite` đổi URI không tự biến một request HTTP thông thường thành WebSocket hoặc gRPC và không tự bổ sung cấu hình proxy cần thiết.

### Cân bằng tải và container

Với `upstream` chứa nhiều server, rewrite quyết định **URI và location**, còn `upstream`/thuật toán cân bằng tải quyết định endpoint backend thực nhận. Trong Docker Compose, `127.0.0.1` trong Nginx container trỏ vào chính container ấy; dùng DNS service và port nội bộ phù hợp nếu backend ở container khác.

Các điểm trên là lý do cần quan sát **cả route lẫn upstream** sau khi thực hiện rewrite.

## 19. Bài tập tự kiểm tra

**Bài 1.** Có rule cấp server `rewrite ^/old/(.*)$ /api/$1 last;` và hai location `/old/`, `/api/`. Request `/old/items` được chọn location nào đầu tiên?

*Đáp án gợi ý:* Rule cấp server đổi URI sang `/api/items` **trước** khi tìm location; location `/api/` được chọn. Location `/old/` không phải bước bắt buộc của đường đi.

**Bài 2.** Chuyển rule tương tự vào `location /old/` với flag `last`. Điều gì khác?

*Đáp án gợi ý:* Nginx chọn location `/old/` trước, chạy rewrite sang `/api/items`, rồi **tìm lại** và chọn location `/api/`.

**Bài 3.** Đổi `last` thành `break` trong `location /old/`, đồng thời đặt `proxy_pass http://backend;` ngay trong location này. Nginx có tìm `location /api/` không?

*Đáp án gợi ý:* Không vì rewrite `break` giữ location cũ. Nginx dùng proxy handler ở `/old/` và gửi URI đã đổi cho backend.

**Bài 4.** Với `location /api/ { proxy_pass http://backend/; }`, client gọi `/api/items?page=2`. Backend thông thường nhận path/query nào?

*Đáp án gợi ý:* `/items?page=2`; phần URI của `proxy_pass` đã thay prefix `/api/`.

**Bài 5.** Với `rewrite ^/legacy/(.*)$ /api/$1? last;`, client gọi `/legacy/users?role=admin`. Query có được giữ không?

*Đáp án gợi ý:* Không. Dấu `?` cuối replacement loại bỏ query string gốc.

**Bài 6.** Trình duyệt hiển thị `/legacy/users` nhưng log Nginx ghi `request_uri=/legacy/users`, `uri=/api/users`. Có phải redirect HTTP không?

*Đáp án gợi ý:* Chưa có bằng chứng redirect. Đây là mẫu của **internal rewrite**; kiểm tra response có mã 3xx và header `Location` hay không.

**Bài 7.** Hai exact location `/a` và `/b` lần lượt rewrite `last` sang nhau. Hiện tượng gì có thể xảy ra?

*Đáp án gợi ý:* Internal redirection cycle, Nginx dừng sau giới hạn vòng lặp và có thể trả HTTP 500; kiểm tra error log.

**Bài 8.** API nội bộ được bảo vệ bằng `allow`/`deny` trong location `/legacy/private/`, nhưng location này rewrite `last` sang `/api/private/`. Cần rà soát gì?

*Đáp án gợi ý:* Request cuối được xử lý ở location `/api/private/`. Cần đặt/xác minh rule bảo vệ tại nơi xử lý cuối, không giả định rule của location cũ luôn mang sang sau lần chọn lại.

**Bài 9.** Một request `/old-login` cần trả chuyển hướng vĩnh viễn, bảo toàn phương thức POST khi client tuân thủ chuẩn. Nên dùng internal rewrite hay redirect?

*Đáp án gợi ý:* Dùng **HTTP redirect**, ví dụ `return 308 /login;`, nếu ứng dụng/client chấp nhận ý nghĩa chuyển hướng đó. Internal rewrite không yêu cầu client đổi URL.

**Bài 10.** Trong lab, `/debug-api/users` trả `X-Route: debug-break` nhưng `/v1/users` trả `X-Route: api`. Hai kết quả chứng minh điều gì?

*Đáp án gợi ý:* `break` giữ location debug làm handler, còn `last` khiến Nginx chọn location API sau khi đổi URI.

## 20. Ghi nhớ

- **Rewrite cấp `server`** chạy trước bước tìm location; nó có thể đổi URI làm Nginx chọn location khác ngay từ đầu.
- **Rewrite cấp `location`** chỉ chạy sau khi location đã được chọn; với `last` Nginx tìm location mới, với `break` tiếp tục dùng location hiện tại.
- **Internal rewrite** không đổi URL nhìn thấy ở client; **redirect HTTP** trả mã 3xx và `Location` để client yêu cầu URL khác.
- **`proxy_pass` có phần URI** có thể thay prefix location; quy tắc có ngoại lệ khi URI đã được rewrite với `break` trong cùng location.
- **`$request_uri` khác `$uri`**; query string cần được kiểm tra riêng. Dấu `?` cuối replacement rewrite có thể chủ động bỏ query cũ.
- **Test route phải bao gồm cả URI và handler cuối**: dùng `nginx -t`/`-T`, `curl`, response header, access log và log backend. Kiểm tra sớm các vòng lặp, redirect chain và việc bỏ qua rule bảo vệ khi chọn lại location.

### Tài liệu tham khảo chính thức

- [NGINX — ngx_http_rewrite_module](https://nginx.org/en/docs/http/ngx_http_rewrite_module.html): thứ tự chạy, `rewrite`, `last`, `break`, `return` và giới hạn vòng lặp.
- [NGINX — ngx_http_core_module: location](https://nginx.org/en/docs/http/ngx_http_core_module.html#location): chọn exact, prefix, regex location.
- [NGINX — ngx_http_proxy_module: proxy_pass](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_pass): mapping URI khi proxy và trường hợp `rewrite ... break`.
- [NGINX — ngx_http_core_module: try_files](https://nginx.org/en/docs/http/ngx_http_core_module.html#try_files): tìm tệp và internal redirect.
- [NGINX — Controlling nginx](https://nginx.org/en/docs/control.html): kiểm tra, reload và vòng đời worker.
