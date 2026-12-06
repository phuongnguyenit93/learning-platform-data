# Chuyển hướng bên ngoài và chuyển xử lý nội bộ

## 1. Mục tiêu và bối cảnh

Trong chương **URI và rewrite** của module **NETWORK_PROXY_NGINX**, một URL có thể thay đổi theo hai cách rất khác nhau:

- **Chuyển hướng bên ngoài (external redirect):** Nginx trả mã HTTP 3xx và header `Location` để yêu cầu client thực hiện request mới đến một URL khác. Trình duyệt thường đổi URL hiển thị.
- **Chuyển xử lý nội bộ (internal redirect/rewrite):** Nginx thay URI hoặc chuyển sang một `location` khác **bên trong cùng quá trình xử lý request**, thường không gửi mã 3xx đến client. URL mà người dùng nhìn thấy vẫn là URL ban đầu.

Phân biệt hai cơ chế này là nền tảng để vận hành Nginx làm web server, reverse proxy, virtual host và định tuyến tới upstream. Khi triển khai TLS/HTTPS, cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng và logging, việc hiểu URI nào client gửi, URI nào Nginx đang xử lý và URI nào backend nhận được giúp tránh vòng lặp chuyển hướng, thất lạc query string và lỗi định tuyến.

**Kết quả mong đợi:** Người học sử dụng đúng `return`, `rewrite` với `last`/`break`, `try_files`, `index` và `error_page`; giải thích tác động tới URL, status, query string, method và lựa chọn `location`; kiểm chứng bằng `curl` thay vì suy đoán từ cấu hình.

Ví dụ mục tiêu:

- Người dùng mở `/old-docs` và được đưa sang `/docs` mới: cần **redirect bên ngoài**.
- Người dùng mở `/users/42` nhưng Nginx thực chất phục vụ trang `/index.html` của ứng dụng SPA: cần **chuyển xử lý nội bộ**.
- Client gọi `/api/v1/orders`, Nginx chuyển thành `/v2/orders` trước khi gửi backend: đó là **biến đổi URI nội bộ** ở proxy, không nhất thiết có redirect ra client.

## 2. Nhìn theo luồng request

```text
                           CLIENT
                             |
                       GET /old-page
                             |
                             v
                           NGINX
                             |
                   +---------+----------+
                   |                    |
            Chuyển hướng ngoài    Chuyển xử lý trong
                   |                    |
          HTTP 301/302/307/308     rewrite / try_files /
          Location: /new-page     index / error_page
                   |                    |
          Client gửi request       Nginx chọn lại location
          GET /new-page            hoặc chuyển đến handler
                   |                    |
          URL phía client đổi      URL phía client giữ nguyên
                   |                    |
                   +---------+----------+
                             |
                       Trả nội dung
```

| Tiêu chí | Chuyển hướng bên ngoài | Chuyển xử lý nội bộ |
| --- | --- | --- |
| Kết quả trước mắt | Client nhận response 3xx và `Location` | Nginx tiếp tục xử lý request, thường trả 200/403/404/... cuối cùng |
| Request bổ sung | Client phải tạo request mới nếu muốn theo `Location` | Không yêu cầu client gửi request mới |
| URL trên trình duyệt | Thường thay đổi khi client làm theo redirect | Giữ nguyên URL client gửi |
| Quy tắc xử lý | Client quyết định có theo redirect không | Nginx quyết định `location`/handler kế tiếp |
| Tác động tới method | Phụ thuộc mã 3xx và hành vi client | Thường giữ method với `rewrite`/`try_files`, có ngoại lệ với `error_page` |
| Ví dụ | HTTP → HTTPS, URL cũ → URL chuẩn | SPA fallback, thử file rồi proxy, đổi path trước proxy |

Cần phân biệt **response 3xx do Nginx gửi** với một response 3xx từ backend được Nginx chuyển tiếp. Cả hai đều có thể khiến client chuyển hướng; xem access log, header và cấu hình để xác định nguồn tạo redirect.

## 3. Chỉ thị cho chuyển hướng bên ngoài: `return`

### 3.1. Cấu trúc cơ bản

```nginx
location = /old-guide {
    return 301 /guide;
}
```

Khi client yêu cầu `/old-guide`, Nginx trả HTTP 301 với `Location` trỏ đến `/guide` (tùy cấu hình, Nginx có thể tạo Location dạng URL tuyệt đối). Client quyết định có gửi request tiếp đến đường dẫn mới hay không. Không có chuyện Nginx tự phục vụ nội dung của `/guide` trong cùng request nhờ lệnh trên.

Với redirect có đích rõ ràng, `return` thường dễ đọc hơn `rewrite` vì không cần biểu thức chính quy.

Ví dụ chuyển từ HTTP sang HTTPS:

```nginx
server {
    listen 80;
    server_name app.example.com;

    return 301 https://app.example.com$request_uri;
}
```

`$request_uri` là URI gốc client gửi, bao gồm phần query string. URL `http://app.example.com/products?id=42` được hướng tới `https://app.example.com/products?id=42`. Tên miền đích nên là hostname đã được xác minh, không lấy trực tiếp từ một tham số do client kiểm soát.

### 3.2. Chọn mã 301, 302, 307 hay 308

| Mã | Tính chất | Hành vi method khi client theo redirect | Tình huống thường dùng |
| --- | --- | --- | --- |
| **301 Moved Permanently** | Chuyển hướng vĩnh viễn | Một số client có thể đổi POST thành GET khi theo redirect | Đường dẫn chuyển hẳn sang URL chuẩn |
| **302 Found** | Chuyển hướng tạm thời | Một số client có thể đổi POST thành GET | Thử nghiệm, thay đổi đích tạm thời |
| **307 Temporary Redirect** | Tạm thời | Client phải giữ method và body khi thực hiện redirect theo chuẩn | Chuyển tạm API có POST/PUT |
| **308 Permanent Redirect** | Vĩnh viễn | Client phải giữ method và body khi thực hiện redirect theo chuẩn | Chuyển vĩnh viễn endpoint cần giữ method |

Các mã 301/302 không đảm bảo method/body gốc sẽ được giữ khi client tự theo redirect. Với API ghi dữ liệu, chọn 307/308 khi cần giữ nguyên method và body; nhưng vẫn phải cân nhắc client có quyền và có nên gửi lại body đến đích hay không. Nginx hỗ trợ mã 308 theo cách chuyển hướng từ phiên bản 1.13.0; kiểm tra phiên bản đang dùng khi triển khai trên hệ cũ.

Không dùng 301/308 vĩnh viễn để thử một tuyến đường có thể thay đổi ngay, vì client và cache có thể ghi nhớ redirect. Khi phát triển, thường dùng 302 hoặc 307 trước; chuyển sang mã vĩnh viễn khi chính sách URL đã ổn định.

### 3.3. Header Location tuyệt đối và tương đối

Trong nhiều cấu hình, khi `return 301 /new-path;`, Nginx mặc định có thể phát sinh `Location` dạng tuyệt đối. Các chỉ thị như `absolute_redirect`, `server_name_in_redirect` và `port_in_redirect` ảnh hưởng cách tạo Location của redirect do Nginx sinh ra. Vì thế, **đọc header thực tế** bằng `curl -i`; không kết luận định dạng Location chỉ từ một dấu `/` trong cấu hình.

## 4. Chỉ thị `rewrite` và các cờ

Cú pháp:

```nginx
rewrite regex replacement [flag];
```

Nginx so khớp biểu thức chính quy với URI hiện tại và thay bằng `replacement`. `regex` có thể dùng nhóm bắt, được tham chiếu bằng `$1`, `$2`,... trong phần thay thế. Cờ cuối quyết định tiếp tục xử lý bên trong Nginx hay gửi redirect tới client.

| Cờ | Hành vi |
| --- | --- |
| `last` | Dừng nhóm rewrite hiện tại và **tìm lại location** theo URI mới |
| `break` | Dừng nhóm rewrite hiện tại và **giữ lại location hiện đang xử lý** |
| `redirect` | Trả chuyển hướng bên ngoài mã **302**, nếu replacement tạo redirect |
| `permanent` | Trả chuyển hướng bên ngoài mã **301**, nếu replacement tạo redirect |
| Không có cờ | Tiếp tục chạy các chỉ thị rewrite trong nhóm hiện tại theo thứ tự; sau đó xử lý tiếp theo cơ chế của module |

Không nhầm `last` với “redirect vĩnh viễn”; tên cờ đó chỉ mô tả **cách xử lý rewrite nội bộ**.

Ví dụ redirect có mẫu URL động:

```nginx
location ~ ^/articles/([0-9]+)/?$ {
    rewrite ^/articles/([0-9]+)/?$ /blog/$1 permanent;
}
```

Khi request `/articles/42`, client nhận 301 tới `/blog/42`. Nếu bài toán chỉ đổi một URL cố định, dùng `return` đơn giản và dễ kiểm thử hơn.

**Lưu ý về regex:** URI được Nginx chuẩn hóa trước khi tìm `location`; không nên viết regex dựa trên giả định các dấu chấm, chuỗi `%XX` hay dấu gạch chéo trong request thô chưa được xử lý. Xem mục 8 để phân biệt `$request_uri` và `$uri`.

## 5. Lab tối thiểu: đối chiếu redirect bên ngoài và rewrite nội bộ

### 5.1. Chuẩn bị

Dùng một Nginx chạy trên máy lab, có `curl` và quyền chỉnh file cấu hình. Các lệnh thử dùng cổng `8088` trên `127.0.0.1` để tránh ảnh hưởng máy chủ thật. Trong ví dụ, file cấu hình nằm trong ngữ cảnh `http`, chẳng hạn một file đã được include bởi `http { ... }`. Xác nhận vị trí include bằng `sudo nginx -T` thay vì đoán cấu trúc thư mục của bản phân phối.

Thêm cấu hình sau vào một file được Nginx include trong `http`:

```nginx
server {
    listen 127.0.0.1:8088 default_server;
    server_name rewrite.lab.test;
    default_type text/plain;

    # A: Client nhận 302 và một URL mới.
    location = /external-old {
        return 302 http://rewrite.lab.test:8088/external-new$is_args$args;
    }

    location = /external-new {
        add_header X-Lab-Handler external-target always;
        return 200 "EXTERNAL TARGET\n";
    }

    # B: URI được thay đổi bên trong Nginx; tìm lại location.
    location /legacy/ {
        rewrite ^/legacy/(.*)$ /modern/$1 last;
    }

    location /modern/ {
        add_header X-Lab-Handler internal-target always;
        return 200 "INTERNAL TARGET\nuri=$uri\nargs=$args\nrequest_uri=$request_uri\n";
    }

    # Không khớp bất kỳ trường hợp nào ở trên.
    location / {
        return 404 "NO MATCH\n";
    }
}
```

Giải thích:

- `location = /external-old` chỉ khớp đúng đường dẫn đó và chủ động trả mã 302.
- `$is_args$args` nối query string nếu request có query; `$is_args` là `?` khi có tham số và rỗng khi không có.
- Request `/legacy/widget?color=blue` được đổi **nội bộ** thành `/modern/widget?color=blue` bởi `rewrite ... last`; Nginx tìm lại `location /modern/`.
- `$request_uri` ghi nhận URI gốc trong request; `$uri` phản ánh URI đã được chuẩn hóa và có thể thay đổi khi rewrite; `$args` là query hiện tại.
- `return 200` trong `/modern/` chỉ là điểm trả nội dung để quan sát. Thực tế handler cuối có thể là file tĩnh hoặc `proxy_pass` tới backend.

Kiểm tra cú pháp và reload:

```bash
sudo nginx -t
sudo systemctl reload nginx
```

Nếu hệ không dùng systemd, có thể dùng `sudo nginx -s reload` khi Nginx đã khởi động. Nếu cổng 8088 đang được dùng, chọn cổng khác trong **toàn bộ** các lệnh và cấu hình của lab.

### 5.2. Thử chuyển hướng bên ngoài

Dùng `curl -i` để thấy header và body, không dùng `-L` ở lần thử đầu:

```bash
curl --noproxy '*' -i \
  --resolve 'rewrite.lab.test:8088:127.0.0.1' \
  'http://rewrite.lab.test:8088/external-old?campaign=summer'
```

Kết quả quan trọng:

```http
HTTP/1.1 302 Moved Temporarily
Location: http://rewrite.lab.test:8088/external-new?campaign=summer
```

Các header khác có thể thay đổi. Chưa có nội dung `EXTERNAL TARGET` vì client mới chỉ nhận chỉ dẫn chuyển hướng.

Cho curl theo `Location` bằng `-L`:

```bash
curl --noproxy '*' -i -L --max-redirs 5 \
  --resolve 'rewrite.lab.test:8088:127.0.0.1' \
  'http://rewrite.lab.test:8088/external-old?campaign=summer'
```

Kết quả sẽ gồm **hai response** theo trình tự: 302 ở lần đầu, sau đó 200 từ `/external-new`, với `X-Lab-Handler: external-target` và body `EXTERNAL TARGET`. Với trình duyệt, URL thường đổi sang `/external-new?campaign=summer`.

### 5.3. Thử chuyển xử lý nội bộ

```bash
curl --noproxy '*' -i \
  --resolve 'rewrite.lab.test:8088:127.0.0.1' \
  'http://rewrite.lab.test:8088/legacy/widget?color=blue'
```

Kết quả mong đợi:

```http
HTTP/1.1 200 OK
X-Lab-Handler: internal-target

INTERNAL TARGET
uri=/modern/widget
args=color=blue
request_uri=/legacy/widget?color=blue
```

Response không có 302/301 và không yêu cầu `curl -L`. Client đã gửi **một** request đến `/legacy/widget`, Nginx chuyển nội bộ tới handler `/modern/`. URL hiển thị của trình duyệt vẫn là `/legacy/widget?color=blue`.

Có thể dùng `curl -v` để phân biệt rõ các request:

```bash
curl --noproxy '*' -v \
  --resolve 'rewrite.lab.test:8088:127.0.0.1' \
  'http://rewrite.lab.test:8088/legacy/widget?color=blue'
```

Trong trace sẽ có một request line cho `/legacy/widget?color=blue`; URI `/modern/widget` là đường xử lý nội bộ và không xuất hiện như một request HTTP mới do curl gửi.

## 6. `last` và `break`: có tìm lại location không?

Hai cờ này đều không tạo redirect HTTP 3xx, nhưng chúng quyết định cách Nginx chọn handler kế tiếp.

### 6.1. `last`: URI mới đi qua quá trình chọn `location`

```nginx
location /old/ {
    rewrite ^/old/(.*)$ /new/$1 last;
}

location /new/ {
    root /srv/www;
    try_files $uri =404;
}
```

Client yêu cầu `/old/manual.pdf`; Nginx đổi URI thành `/new/manual.pdf` và chọn lại `location /new/`. Tệp tương ứng được tìm dưới `/srv/www/new/manual.pdf`. Client không nhìn thấy URI mới nếu Nginx phục vụ tệp thành công.

Nếu URI mới lại khớp một rewrite dẫn ngược về URI cũ, vòng lặp có thể xảy ra. Nginx giới hạn số lần xử lý rewrite dẫn đến tìm lại location (thông thường tối đa 10 vòng); vượt giới hạn có thể trả HTTP 500 và ghi lỗi chu kỳ vào error log.

### 6.2. `break`: giữ handler hiện tại

Giả sử backend ở `127.0.0.1:3000` nhận API tại `/v2/...`, trong khi client vẫn gọi `/old-api/...`:

```nginx
location /old-api/ {
    rewrite ^/old-api/(.*)$ /v2/$1 break;

    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_pass http://127.0.0.1:3000;
}
```

Với request `GET /old-api/orders?id=5`:

1. `rewrite` đổi URI nội bộ thành `/v2/orders` và giữ query `id=5`.
2. `break` kết thúc tập chỉ thị rewrite hiện tại, **không** tìm một `location /v2/` khác.
3. `proxy_pass` hiện tại gửi request cho backend tại `http://127.0.0.1:3000/v2/orders?id=5`.
4. URL client vẫn là `/old-api/orders?id=5`.

Ở ví dụ `break` này, `proxy_pass` **không có phần URI sau địa chỉ upstream**. Đây là cách viết thích hợp khi URI vừa được rewrite và vẫn xử lý trong location proxy hiện tại. Khi dùng `proxy_pass` có phần URI cùng tình huống `rewrite ... break`, có quy tắc xử lý riêng: URI trong `proxy_pass` có thể bị bỏ qua và Nginx gửi URI đã thay đổi; cần thử rõ trước khi dùng production.

### 6.3. So sánh sát nhau

| Trường hợp | Cờ | Handler tiếp theo |
| --- | --- | --- |
| `rewrite ^/a/(.*)$ /b/$1 last;` | `last` | Chọn lại location cho `/b/...` |
| `rewrite ^/a/(.*)$ /b/$1 break;` | `break` | Tiếp tục ở location hiện tại với URI mới |
| `rewrite ^/a/(.*)$ /b/$1 redirect;` | `redirect` | Trả 302 cho client |
| `rewrite ^/a/(.*)$ /b/$1 permanent;` | `permanent` | Trả 301 cho client |

Không dùng `return` sau `rewrite ... break` như thể `break` là bước nhảy tuần tự đơn giản: `break` dừng thực thi các chỉ thị của rewrite module trong tập hiện tại. Nếu muốn quan sát URI đã thay, dùng handler tĩnh/proxy phù hợp hoặc cấu hình ví dụ với `last` như mục 5.

## 7. Những chuyển xử lý nội bộ khác ngoài `rewrite`

### 7.1. `try_files`: kiểm tra file rồi chuyển tới URI dự phòng

Với ứng dụng SPA, các route như `/app/users/42` do JavaScript phía client xử lý, nhưng Nginx cần trả cùng một file `index.html` khi không tìm thấy tệp tương ứng.

Ví dụ:

```nginx
location /app/ {
    root /srv/nginx-lab;
    index index.html;
    try_files $uri $uri/ /app/index.html;
}
```

Điều kiện: file `/srv/nginx-lab/app/index.html` có thật và Nginx có quyền đọc.

- `$uri`: thử file ứng với URI.
- `$uri/`: thử thư mục ứng với URI.
- `/app/index.html`: tham số cuối là **URI fallback**; Nginx thực hiện chuyển xử lý nội bộ tới URI này nếu các phép thử trước không tìm thấy.

Request `/app/users/42` có thể nhận nội dung file `index.html` với HTTP 200 nhưng URL vẫn là `/app/users/42`. Khi file fallback không có hoặc đường dẫn cấu hình sai, có thể xuất hiện vòng lặp internal redirect; hãy kiểm tra `root`, quyền tệp và `error.log`.

Với một thư mục chỉ phục vụ tệp tĩnh, thay fallback SPA bằng `=404`:

```nginx
location /assets/ {
    root /srv/nginx-lab;
    try_files $uri =404;
}
```

Không tự chuyển mọi lỗi 404 của API thành trang SPA, vì client API có thể nhận HTTP 200 HTML thay cho lỗi tài nguyên.

### 7.2. `index` cũng có thể tạo internal redirect

```nginx
location /docs/ {
    root /srv/nginx-lab;
    index index.html;
}
```

Khi `/docs/` trỏ tới một thư mục chứa `index.html`, module index có thể tạo internal redirect tới `/docs/index.html`. URI mới có thể khớp location khác, tùy cách cấu hình. Đây không phải HTTP 301/302 mà là cách Nginx chọn file nội bộ.

### 7.3. `error_page` chuyển tới URI hoặc named location

Trang lỗi tùy chỉnh:

```nginx
error_page 404 /errors/not-found.html;

location = /errors/not-found.html {
    root /srv/nginx-lab;
    internal;
}
```

Nginx có thể chuyển nội bộ tới file `/errors/not-found.html` khi gặp lỗi 404 trong phạm vi cấu hình; mã trạng thái gửi client vẫn là 404 trừ khi chỉ thị được cấu hình để đổi mã. `internal` ngăn client gọi trực tiếp location này từ bên ngoài.

Khi `error_page` chuyển tới một **URI** mới, Nginx có thể đổi method của request không phải GET/HEAD thành GET trước khi xử lý URI đó. Đây là một ngoại lệ quan trọng khi so sánh chuyển xử lý nội bộ với redirect ngoài.

Có thể chuyển xử lý vào named location để proxy fallback:

```nginx
location /media/ {
    root /srv/nginx-lab;
    try_files $uri @media_backend;
}

location @media_backend {
    proxy_set_header Host $host;
    proxy_pass http://127.0.0.1:3000;
}
```

Nếu file media tồn tại, Nginx phục vụ tệp. Nếu không, nó chuyển nội bộ vào `@media_backend` mà client không nhận 3xx. Named location là đích điều khiển bên trong Nginx; client không thể trực tiếp yêu cầu URI tên `@media_backend` như một public path. Với `proxy_pass` trong named location, tránh khai báo thêm phần URI, vì đây không phải kiểu location có thể xác định tiền tố URI để thay thế.

## 8. Query string và biến URI: nơi dễ gây lỗi nhất

### 8.1. `$request_uri`, `$uri` và `$args`

| Biến | Ý nghĩa |
| --- | --- |
| `$request_uri` | URI đầy đủ **ban đầu** như client gửi, gồm query string; thường không đổi khi rewrite nội bộ |
| `$uri` | URI **đang được xử lý** sau chuẩn hóa, có thể thay đổi qua rewrite/internal redirect; không chứa query |
| `$args` | Query string hiện tại, có thể được thay đổi trong quá trình xử lý |
| `$is_args` | Dấu `?` nếu hiện có query string, ngược lại là chuỗi rỗng |
| `$scheme` | Scheme mà Nginx nhìn thấy cho request trực tiếp (thường `http` hoặc `https`) |

Ví dụ client gửi `/legacy/item?color=blue` và Nginx rewrite nội bộ thành `/modern/item`:

```text
$request_uri = /legacy/item?color=blue
$uri         = /modern/item
$args        = color=blue
$is_args     = ?
```

**Cẩn thận khi có proxy/load balancer phía trước:** `$scheme` phản ánh kết nối đến Nginx, không nhất thiết là scheme ban đầu ở client nếu TLS đã được terminate tại một proxy khác. Cần thiết kế header forwarding và danh sách proxy tin cậy, không tự giả định.

### 8.2. `rewrite` mặc định giữ query string cũ

Ví dụ:

```nginx
rewrite ^/lookup$ /search?source=legacy last;
```

Nếu request ban đầu là `/lookup?q=nginx`, Nginx thường nối thêm query cũ, thành `/search?source=legacy&q=nginx`.

Nếu muốn bỏ toàn bộ query cũ trong `rewrite`, thêm dấu `?` ở cuối replacement:

```nginx
rewrite ^/lookup$ /search?source=legacy? last;
```

Kết quả URI mới là `/search` và query mới chỉ gồm `source=legacy`. Dấu `?` cuối ở đây là cú pháp điều khiển của `rewrite`; không phải ký tự hiển thị trong URL cuối cùng.

Nếu muốn **giữ nguyên query gốc** khi dùng `return`:

```nginx
return 302 https://app.example.com/new-path$is_args$args;
```

Nếu cần giữ nguyên cả path và query:

```nginx
return 301 https://app.example.com$request_uri;
```

Không vô tình viết `?fixed=1$is_args$args` vì với query có sẵn sẽ tạo hai dấu `?`. Nếu đích đã có query cố định và cần thêm query gốc, phải ghép với `&` khi có tham số, hoặc viết logic có kiểm soát phù hợp.

### 8.3. Không nhầm đổi path proxy với redirect trình duyệt

Ví dụ:

```nginx
location /api/ {
    proxy_pass http://127.0.0.1:3000/;
}
```

Khi client gọi `/api/users`, backend thường nhận `/users` do cách thay tiền tố URI của `proxy_pass`. **Đây không phải HTTP redirect** và không làm đổi URL trên trình duyệt. Nếu bỏ dấu `/` cuối sau upstream:

```nginx
location /api/ {
    proxy_pass http://127.0.0.1:3000;
}
```

backend thường nhận URI gốc `/api/users` (nếu không có rewrite trước đó). Hai cấu hình chỉ khác một dấu `/` nhưng ảnh hưởng rõ rệt tới đường dẫn backend.

Với URI đã được rewrite bằng `break` trong location proxy, xem lại quy tắc ở mục 6.2 và kiểm thử URL thật để không áp dụng máy móc hai trường hợp trên.

## 9. Phân biệt redirect, rewrite và xử lý lỗi bằng `curl`

### 9.1. Xem response đầu tiên

```bash
curl -i --noproxy '*' \
  --resolve 'rewrite.lab.test:8088:127.0.0.1' \
  'http://rewrite.lab.test:8088/external-old'
```

Quan sát mã 302 và header `Location`. Nếu chỉ xem body sau khi một công cụ khác tự follow redirect, dễ hiểu sai rằng Nginx đã chuyển xử lý nội bộ.

### 9.2. Theo redirect có kiểm soát

```bash
curl -v -L --max-redirs 5 --noproxy '*' \
  --resolve 'rewrite.lab.test:8088:127.0.0.1' \
  'http://rewrite.lab.test:8088/external-old'
```

`-L` bảo curl gửi thêm request tới URL trong Location. `--max-redirs` giới hạn số redirect nhằm phát hiện vòng lặp và tránh chạy mãi.

Với API có method POST, không nên dùng tùy tiện `curl -X POST -L` để “chứng minh POST được giữ”: hành vi method qua 301/302 có quy tắc riêng và `-X` có thể che khuất method mà curl thực sự định dùng. Muốn kiểm tra, sử dụng request có body (ví dụ `--data`), chọn mã redirect có chủ đích và quan sát request ở backend/trace.

### 9.3. Kiểm tra internal rewrite

```bash
curl -i --noproxy '*' \
  --resolve 'rewrite.lab.test:8088:127.0.0.1' \
  'http://rewrite.lab.test:8088/legacy/item?id=42'
```

Nếu đúng cấu hình lab, response cuối là 200 kèm `uri=/modern/item` nhưng `request_uri=/legacy/item?id=42`. Không thấy Location và không có request HTTP mới từ client.

### 9.4. Ma trận dấu hiệu

| Dấu hiệu quan sát | Cách diễn giải |
| --- | --- |
| `301/302/307/308` và header `Location` | Có redirect ra client, trừ khi đang xem response đã qua công cụ trung gian đặc biệt |
| Một response 200, URL vẫn `/legacy/...` nhưng handler `/modern/...` trả nội dung | Rewrite nội bộ với tìm lại location |
| Một response 200 cho route SPA không tồn tại trên đĩa | Có thể là `try_files` fallback tới index |
| Lỗi 500, error log nói vòng internal redirect hoặc rewrite | Có thể có chu kỳ giữa các location/URI |
| Backend nhận path khác URL public | Kiểm tra `rewrite`, `proxy_pass` có URI, `try_files` và location |
| Redirect HTTP → HTTPS lặp lại | Kiểm tra nhiều proxy, header scheme và logic ép HTTPS ở cả Nginx lẫn backend |

HTTP 200 **không** tự chứng minh có hoặc không có rewrite. Muốn khẳng định, cần kết hợp cấu hình, request line, header, logging và handler đích.

## 10. Logging và chẩn đoán vòng lặp

Trong ngữ cảnh `http`, có thể khai báo log format để quan sát URI đầu vào và URI sau xử lý:

```nginx
log_format rewrite_lab
  '$remote_addr "$request" status=$status '
  'original="$request_uri" current="$uri" args="$args" '
  'upstream="$upstream_addr" upstream_status="$upstream_status"';
```

Trong `server` đang thử:

```nginx
access_log /var/log/nginx/rewrite-lab-access.log rewrite_lab;
```

`$request_uri` phản ánh request gốc, còn `$uri` khi ghi log thường cho biết URI hiện tại sau các lần rewrite hoặc internal redirect. Với `error_page` hoặc named location, cần đối chiếu cả log, cấu hình và trạng thái thực tế để xác định handler cuối. Nếu hệ thống có quy định bảo vệ dữ liệu, tránh vô tình ghi query chứa token hoặc dữ liệu nhạy cảm.

Kiểm tra trực tiếp tại máy:

```bash
sudo nginx -t
sudo nginx -T
sudo tail -n 100 /var/log/nginx/error.log
sudo tail -n 100 /var/log/nginx/access.log
```

Đường dẫn log có thể thay đổi theo bản phân phối và cấu hình. `nginx -T` in toàn bộ cấu hình đã include và có thể chứa dữ liệu nhạy cảm; chỉ chia sẻ phần đã loại bỏ bí mật.

### 10.1. Vòng lặp bên ngoài và vòng lặp nội bộ

- **Vòng lặp bên ngoài:** Nginx hoặc backend liên tục trả 301/302 đến các URL dẫn về nhau. Curl với `-L --max-redirs 5` phát hiện bằng nhiều request và lỗi vượt giới hạn.
- **Vòng lặp nội bộ:** Rewrite/try_files/index/error_page khiến Nginx liên tục chọn lại URI hoặc location trong cùng request. Người dùng thường thấy HTTP 500, trong error log có cảnh báo chu kỳ internal redirection/rewrite.

Hai loại loop có cách khắc phục khác nhau. Với vòng lặp ngoài, kiểm tra đích Location, quy tắc HTTPS và header proxy. Với vòng lặp trong, xem `last`, fallback URI, file đích và thứ tự khớp location; không cố “sửa” bằng cách tăng timeout.

### 10.2. Những bẫy cấu hình

1. **Dùng `last` khi cần giữ location proxy:** URI mới có thể khớp location khác, khiến `proxy_pass` mong đợi không được chạy.
2. **Dùng `break` khi cần chuyển location:** Nginx tiếp tục ở handler hiện tại, nên cấu hình cho URI đích không được áp dụng.
3. **Fallback SPA thiếu `index.html`:** `try_files ... /index.html` có thể dẫn đến chu kỳ hoặc lỗi 500.
4. **Gắn `return 301` quá sớm:** Client/cache có thể ghi nhớ đích lâu; khó kiểm tra lại đường dẫn cũ.
5. **Quên query string:** `return` không tự ghép query nếu URL đích tự viết không chứa biến phù hợp.
6. **Dùng dữ liệu người dùng làm URL redirect:** Ví dụ `return 302 $arg_next;` với tham số chưa kiểm soát có thể thành **open redirect**. Chỉ cho phép đích nằm trong danh sách hoặc dùng đích cố định đáng tin cậy.
7. **Dùng trực tiếp `$host` cho redirect sang domain chuẩn:** Host từ request có thể bị client thao túng nếu không có ràng buộc phù hợp. Với canonical redirect, ưu tiên hostname cố định như `https://app.example.com$request_uri`.
8. **Gọi `rewrite ... permanent` để chuyển API POST mà cần giữ method:** Cờ `permanent` tạo 301. Nếu cần semantics giữ method, dùng mã 307/308 qua `return` và kiểm tra client tương thích.

## 11. Bài thực hành tổng hợp

Trên môi trường lab (không áp dụng trực tiếp lên production), hoàn thành các nhiệm vụ sau bằng tệp cấu hình đã thử cú pháp và kết quả `curl` đã ghi nhận.

### Bài 1 — Redirect tạm thời và vĩnh viễn

Cấu hình `/docs-old` trả 302 đến `/docs`, sau đó thử đổi sang 301. Với cả hai lần, sử dụng `curl -i` để ghi status và Location, rồi `-L` để quan sát request kế tiếp. Giải thích vì sao 301 có thể được cache lâu hơn và không nên dùng cho một tuyến thử nghiệm còn đổi nhiều.

### Bài 2 — Internal rewrite theo regex

Cấu hình `/legacy/users/42?view=full` thành `/modern/users/42?view=full` bằng `rewrite ... last`. In `$request_uri`, `$uri`, `$args` ở handler cuối. Chứng minh client chỉ gửi một request tới URL legacy.

### Bài 3 — So sánh `last` và `break`

Tạo hai location xử lý `/old-api/orders`:

- Một luồng dùng `last` và có `location /v2/` thực thi.
- Một luồng dùng `break` và `proxy_pass` ngay trong location gốc.

Giải thích handler nào thực thi và backend nhận URI nào. Có thể dùng backend HTTP nhỏ ở cổng 3000 ghi nhận path để kiểm tra. Hai luồng nên dùng **hai tiền tố khác nhau** để không tạo xung đột định tuyến.

### Bài 4 — SPA fallback

Chuẩn bị `/srv/nginx-lab/app/index.html`. Kiểm thử `/app/index.html`, `/app/users/42` và `/assets/missing.js`. Route SPA có thể trả nội dung index khi không có file tương ứng, còn tài nguyên tĩnh không tồn tại phải trả 404.

### Bài 5 — Điều tra vòng lặp

Cố ý tạo một quy tắc khiến URI mới lại khớp chính rewrite trước đó, chỉ trong lab. Ghi lại status và error log; khôi phục quy tắc ngay sau khi đã có bằng chứng. So sánh với vòng redirect 302 luân phiên giữa hai URL được theo bằng `curl -L --max-redirs 5`.

### Tiêu chí nghiệm thu

- Phân biệt được response 3xx có Location với internal rewrite trả response cuối mà không yêu cầu request mới.
- Giải thích đúng mã 301/302/307/308 và hệ quả đối với method khi client theo redirect.
- Biết chọn `return` cho URL redirect cố định và `rewrite` cho trường hợp cần regex/thay URI.
- Chứng minh `last` chọn lại `location`, còn `break` giữ location hiện tại.
- Dùng đúng `$request_uri`, `$uri`, `$args` và bảo toàn/điều chỉnh query có chủ đích.
- Biết kiểm tra `try_files`, `index`, `error_page` và named location; tìm được nguyên nhân vòng lặp trong log.
- Chỉ dẫn chứng bằng cấu hình và output `curl` thực tế, không dựa vào URL hiển thị hoặc một mã 200 đơn lẻ.

## 12. Tài liệu tham khảo

- [NGINX: ngx_http_rewrite_module](https://nginx.org/en/docs/http/ngx_http_rewrite_module.html) — `return`, `rewrite`, `last`, `break`, cờ `redirect`/`permanent`.
- [NGINX: ngx_http_core_module](https://nginx.org/en/docs/http/ngx_http_core_module.html) — `location`, `try_files`, `error_page`, biến URI, `internal`.
- [NGINX: ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html) — URI của `proxy_pass` và rewrite trong proxied location.
- [NGINX: How nginx processes a request](https://nginx.org/en/docs/http/request_processing.html) — lựa chọn virtual host và location.
- [curl manual](https://curl.se/docs/manpage.html) — `-i`, `-v`, `-L`, `--max-redirs`, `--resolve` để kiểm thử.
