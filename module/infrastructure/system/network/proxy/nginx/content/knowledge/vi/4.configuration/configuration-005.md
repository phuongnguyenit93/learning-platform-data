# Những directive có quy tắc kế thừa đặc thù: add_header và proxy_set_header

Khi cấu hình Nginx, nhiều người cho rằng khai báo trong `location` chỉ thay thế **header cùng tên** đã khai báo ở `server` hoặc `http`, còn những header khác sẽ tự giữ nguyên. Giả định này dẫn đến hai lỗi rất thường gặp:

- Thêm `add_header Cache-Control ...` cho tài nguyên tĩnh làm **biến mất các response header bảo mật** đã khai báo ở `server`.
- Thêm `proxy_set_header X-Request-ID ...` trong `location /api/` làm **mất các quy tắc gán Host và X-Forwarded-\*** ở `http`, khiến backend nhận giá trị khác dự định.

Cả hai nhóm directive đều có quy tắc kế thừa riêng: với cơ chế truyền thống, **chỉ khi cấp cấu hình hiện tại không khai báo bất kỳ directive nào thuộc nhóm đó, toàn bộ các khai báo của nhóm mới được kế thừa từ cấp trước**. Việc so khớp diễn ra theo **nhóm directive**, không theo tên từng header.

Bài thuộc chương **Cấu hình** của module `NETWORK_PROXY_NGINX`. Nội dung áp dụng trực tiếp khi xây dựng virtual host, `location`, reverse proxy, upstream load balancing, TLS/HTTPS, cache, WebSocket, gRPC, kiểm soát truy cập và quan sát lỗi qua log. Các ví dụ giả định một Nginx HTTP server phía trước ứng dụng; không tự động áp dụng cho module `stream` (TCP/UDP proxy).

## 1. Trước hết, hai directive tác động lên hai chiều khác nhau

```mermaid
flowchart LR
    C["Client / trình duyệt"] -->|"HTTP request<br/>Host, Cookie, Authorization, ..."| N["Nginx<br/>server / location"]
    N -->|"Upstream HTTP request<br/>proxy_set_header quyết định header"| B["Backend API"]
    B -->|"Upstream HTTP response"| N
    N -->|"HTTP response<br/>add_header bổ sung header"| C
```

| Directive | Tác động ở chặng nào? | Dữ liệu được điều khiển | Context cho phép | Ví dụ |
| --- | --- | --- | --- | --- |
| `add_header` | Nginx → client | **Response header** Nginx bổ sung vào phản hồi | `http`, `server`, `location`, `if in location` | `add_header X-Content-Type-Options nosniff always;` |
| `proxy_set_header` | Nginx → HTTP upstream qua `proxy_pass` | **Request header** gửi tới backend | `http`, `server`, `location` | `proxy_set_header Host $host;` |

Một số điểm cần tách biệt:

- `add_header` **không** sửa header của request từ client và **không** mặc nhiên gửi header sang backend.
- `proxy_set_header` **không** thêm header vào response trả về trình duyệt. Nó hoạt động khi Nginx **proxy HTTP** bằng cơ chế thuộc `ngx_http_proxy_module`.
- Các request không qua `proxy_pass` (ví dụ trả file tĩnh bằng `root`) không có upstream HTTP request để `proxy_set_header` tác động.
- Các module khác có cơ chế riêng; ví dụ `grpc_pass`, `fastcgi_pass` hoặc proxy TCP/UDP không dùng `proxy_set_header` theo cách của HTTP `proxy_pass`.
- `proxy_set_header` không phải bộ lọc xóa toàn bộ request header từ client. Mặc định nhiều request header khác vẫn được chuyển tiếp theo quy tắc proxy; các header được đặt lại cần kiểm tra riêng.

Cách nhớ phù hợp khi đọc một file `.conf`: **`add_header` quan sát ở phía người gọi; `proxy_set_header` quan sát ở phía backend.**

## 2. Nền tảng: context và kế thừa cấu hình

Nginx có cấu trúc lồng nhau điển hình:

```nginx
http {
    # Cấu hình chung cho HTTP server

    server {
        # Một virtual host

        location / {
            # Một vùng xử lý URI
        }
    }
}
```

Các mức cấu hình liên quan là `http → server → location`. Một directive thuộc nhóm thông thường có thể có cách hợp nhất riêng; vì vậy **không nên tự suy ra quy tắc kế thừa từ vị trí đặt**. Với hai nhóm đang xét, quy tắc cổ điển được hiểu như sau:

```text
Tại cấp hiện tại có khai báo nào của cùng nhóm?
    │
    ├── Không ──> Nhận cấu hình hiệu lực của nhóm từ cấp cha.
    │
    └── Có ────> Dùng các khai báo nhóm ấy ở cấp hiện tại;
                  tập khai báo từ cấp cha không còn được tự động mang xuống.
```

Ví dụ, đặt hai `add_header` ở `server` và một `add_header` khác ở `location` khiến location chỉ dùng tập header ở cấp của nó (trừ khi bật cơ chế kế thừa mới dành riêng cho `add_header`, sẽ trình bày sau).

Tương tự, một `proxy_set_header` trong location có thể làm mất **nhiều** `proxy_set_header` từ server/http. Nginx không mặc định hợp nhất theo từng tên `Host`, `X-Real-IP`, `X-Forwarded-For`.

> Phạm vi: đây là quy tắc **cấu hình hiệu lực**. Việc Nginx vẫn chuyển tiếp một request header gốc từ client hoặc nhận response header từ backend không có nghĩa directive ở cấp cha được kế thừa.

## 3. `add_header`: hành vi mặc định theo context

### 3.1. Ví dụ sai: thêm Cache-Control làm mất header bảo mật

Xét một server trả file tĩnh và cũng có location API:

```nginx
http {
    server {
        listen 8080;
        server_name nginx-lab.example;

        root /srv/nginx-lab/public;

        add_header X-Content-Type-Options "nosniff" always;
        add_header X-Frame-Options "SAMEORIGIN" always;
        add_header Referrer-Policy "strict-origin-when-cross-origin" always;

        location / {
            try_files $uri $uri/ =404;
        }

        location /assets/ {
            add_header Cache-Control "public, max-age=3600";
            try_files $uri =404;
        }
    }
}
```

Phản hồi dự kiến trong cơ chế kế thừa truyền thống:

| Request | Bộ `add_header` có hiệu lực | Các header bổ sung dự kiến |
| --- | --- | --- |
| `GET /index.html` | Tập ở `server` vì `location /` không có `add_header` | `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy` |
| `GET /assets/app.js` trả 200 | Tập ở `location /assets/` vì cấp này có `add_header` | **Chỉ** `Cache-Control` được thêm từ cấu hình `add_header` |
| `GET /assets/missing.js` trả 404 | Tập ở `location /assets/` | `Cache-Control` **cũng không được thêm**, do thiếu `always` ở mã trạng thái 404 |

Đây là lý do cấu hình có vẻ “chỉ thêm cache-control” lại có thể tạo vùng response thiếu header bảo mật. **Không có quy tắc “chỉ ghi đè header cùng tên” giữa hai cấp.**

Chữ **“chỉ”** trong bảng nói về những header do `add_header` của cấu hình Nginx này bổ sung; response vẫn có thể chứa các header chuẩn tự phát sinh hoặc header do upstream gửi (nếu là response được proxy). Đừng đoán toàn bộ response chỉ từ `add_header`.

### 3.2. `always` điều khiển mã trạng thái, không điều khiển kế thừa

Cú pháp:

```nginx
add_header <ten-header> <gia-tri> [always];
```

Ở chế độ thông thường, `add_header` chỉ áp dụng cho các trạng thái nhất định: **200, 201, 204, 206, 301, 302, 303, 304, 307 và 308**. Thêm `always` khiến header được bổ sung **bất kể mã trạng thái phản hồi**, ví dụ cả 401, 403, 404, 500, 502 hoặc 504, trong điều kiện response còn được xử lý qua filter tương ứng.

```nginx
# Không có always: thông thường không bổ sung header này ở 404/500.
add_header Cache-Control "public, max-age=3600";

# Có always: bổ sung kể cả response lỗi.
add_header X-Content-Type-Options "nosniff" always;
```

Các điều quan trọng:

- `always` **không làm header tự kế thừa xuống location** đã khai báo một `add_header` khác.
- Nếu một header chỉ nên áp dụng cho response thành công, không nên máy móc thêm `always`: ví dụ cache-control cho response lỗi cần phù hợp chính sách cache thực tế.
- Nếu header bảo mật cần tồn tại trên cả trang lỗi, có thể dùng `always` **và đồng thời giải quyết kế thừa**.
- `add_header` bổ sung header; nếu backend cũng gửi header cùng tên, response có thể xuất hiện header trùng lặp. Một số header (như CSP, CORS, Cache-Control) dễ phát sinh hành vi khó dự đoán nếu được nhiều tầng cùng đặt; phải thống nhất nơi chịu trách nhiệm.

### 3.3. Sửa tương thích rộng: khai báo tập header đầy đủ ở location cần override

Một cách rõ ràng là khai báo lại toàn bộ các header cần giữ:

```nginx
server {
    listen 8080;
    server_name nginx-lab.example;

    root /srv/nginx-lab/public;

    add_header X-Content-Type-Options "nosniff" always;
    add_header X-Frame-Options "SAMEORIGIN" always;

    location / {
        try_files $uri $uri/ =404;
    }

    location /assets/ {
        # Vì có add_header tại location nên khai báo đủ bộ cần giữ.
        add_header X-Content-Type-Options "nosniff" always;
        add_header X-Frame-Options "SAMEORIGIN" always;
        add_header Cache-Control "public, max-age=3600";
        try_files $uri =404;
    }
}
```

Cách này dễ đọc trong ví dụ nhỏ, nhưng một hệ thống có nhiều site/location sẽ phải bảo trì các dòng lặp. Có thể chuyển nhóm header dùng chung sang snippet rồi `include` ngay tại những context **có thêm `add_header` riêng**.

Giả sử file `/etc/nginx/snippets/common-response-headers.conf` chứa:

```nginx
add_header X-Content-Type-Options "nosniff" always;
add_header X-Frame-Options "SAMEORIGIN" always;
add_header Referrer-Policy "strict-origin-when-cross-origin" always;
```

Khi file này thực sự tồn tại:

```nginx
server {
    listen 8080;
    server_name nginx-lab.example;
    root /srv/nginx-lab/public;

    include /etc/nginx/snippets/common-response-headers.conf;

    location / {
        try_files $uri $uri/ =404;
    }

    location /assets/ {
        include /etc/nginx/snippets/common-response-headers.conf;
        add_header Cache-Control "public, max-age=3600";
        try_files $uri =404;
    }
}
```

Directive `include` hoạt động như **chèn nội dung cấu hình tại vị trí gọi**; nó không tạo ra một context mới và cũng không tự thay đổi thuật toán kế thừa. Do đó snippet được include bên trong `location /assets/` trở thành các directive **tại location**, cùng cấp với `Cache-Control`.

### 3.4. `add_header_inherit` trên các phiên bản Nginx hỗ trợ

Nginx **từ phiên bản 1.29.3** có directive `add_header_inherit` của HTTP headers module để điều khiển việc kế thừa `add_header`:

| Giá trị | Ý nghĩa |
| --- | --- |
| `on` (mặc định) | Hành vi truyền thống: chỉ kế thừa các `add_header` từ cấp trước khi **cấp hiện tại không khai báo `add_header`** |
| `off` | Ngắt việc kế thừa `add_header` từ cấp trước |
| `merge` | Hợp nhất `add_header` ở cấp hiện tại với các `add_header` được kế thừa từ cấp trước |

Ví dụ **chỉ dùng nếu phiên bản có hỗ trợ**:

```nginx
http {
    add_header_inherit merge;
    add_header X-Content-Type-Options "nosniff" always;

    server {
        listen 8080;
        server_name nginx-lab.example;

        add_header Referrer-Policy "strict-origin-when-cross-origin" always;

        location /assets/ {
            root /srv/nginx-lab/public;
            add_header Cache-Control "public, max-age=3600";
            try_files $uri =404;
        }
    }
}
```

Ở ví dụ này, nếu `add_header_inherit merge;` có hiệu lực tại các cấp con, phản hồi `/assets/app.js` thành công sẽ được bổ sung `X-Content-Type-Options`, `Referrer-Policy` và `Cache-Control`. Giá trị `add_header_inherit` cũng có quy tắc kế thừa của chính nó, vì vậy có thể khai báo chính sách tại `http` và ghi đè có chủ đích ở cấp con.

**Cảnh báo tương thích:** bản Nginx cũ hơn 1.29.3 không hiểu `add_header_inherit` và `nginx -t` sẽ báo `unknown directive`. Kiểm tra `nginx -v` hoặc `nginx -V` trước khi dùng. Kể cả khi chọn `merge`, nếu **cùng tên header** được thêm ở nhiều cấp, có thể tạo nhiều trường response cùng tên; hãy thiết kế một nơi chịu trách nhiệm cho các header đơn trị hoặc nhạy cảm.

Cơ chế này **chỉ dành cho `add_header`** (và các directive có cơ chế tương ứng được tài liệu Nginx quy định), **không tự sửa quy tắc kế thừa của `proxy_set_header`**.

## 4. `proxy_set_header`: thay header trong request gửi tới backend

### 4.1. Mục đích của những header thường gặp

Ví dụ một reverse proxy:

```nginx
http {
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_set_header X-Request-ID $request_id;

    upstream api_pool {
        server 127.0.0.1:8081;
        server 127.0.0.1:8082;
    }

    server {
        listen 8080;
        server_name api.example;

        location /api/ {
            proxy_pass http://api_pool;
        }
    }
}
```

Ở đây `location /api/` **không định nghĩa `proxy_set_header` nào**, nên bộ thiết lập tại `http` được kế thừa xuống request proxy. Mục đích của từng trường:

| Header gửi upstream | Giá trị ví dụ | Ý nghĩa |
| --- | --- | --- |
| `Host` | `$host` | Giữ host hiệu lực của request theo cách Nginx chuẩn hóa/phân giải; backend thường dùng để chọn virtual host |
| `X-Real-IP` | `$remote_addr` | Cung cấp địa chỉ IP của peer mà Nginx nhìn thấy |
| `X-Forwarded-For` | `$proxy_add_x_forwarded_for` | Nối địa chỉ peer vào chuỗi X-Forwarded-For nhận được |
| `X-Forwarded-Proto` | `$scheme` | Thông báo giao thức của chặng Nginx đang tiếp nhận, thường là `http` hoặc `https` |
| `X-Request-ID` | `$request_id` | Gắn ID để đối chiếu log giữa Nginx và backend |

Các giá trị này cần diễn giải đúng theo **topology**: nếu Nginx nằm sau CDN/load balancer, `$remote_addr` và `$scheme` có thể phản ánh **chặng CDN → Nginx**, không phải client gốc. Việc tin cậy hoặc tái tạo địa chỉ client cần cấu hình trusted proxy/real IP riêng. Header `X-Forwarded-For` do bên ngoài cung cấp có thể chứa giá trị tự khai; backend không nên mặc định tin mọi phần tử trong chuỗi.

### 4.2. Ví dụ sai: thêm X-Request-ID làm mất toàn bộ bộ gán ở cha

Xét tình huống:

```nginx
http {
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;

    server {
        listen 8080;
        server_name api.example;

        location /api/ {
            proxy_set_header X-Request-ID $request_id;
            proxy_pass http://127.0.0.1:8081;
        }
    }
}
```

Trong `location /api/` có **một** `proxy_set_header` mới, vì vậy bộ `proxy_set_header` ở `http` **không được kế thừa**. Request upstream không còn được bảo đảm có:

- `Host: $host`: Nginx có thể dùng thiết lập mặc định của proxy module, thường là `Host: $proxy_host`, khác host phía client.
- `X-Real-IP: $remote_addr`: không còn được Nginx chủ động tạo từ `$remote_addr` theo cấu hình cha.
- `X-Forwarded-For: $proxy_add_x_forwarded_for`: không còn được chủ động bổ sung địa chỉ peer theo cấu hình cha.
- `X-Forwarded-Proto: $scheme`: không còn được chủ động thiết lập từ `$scheme` theo cấu hình cha.

Lưu ý một nuance bảo mật: **không kế thừa directive** không đồng nghĩa header cùng tên chắc chắn biến mất khỏi request upstream. Khi chế độ chuyển tiếp request header đang bật, Nginx vẫn có thể **chuyển tiếp giá trị gốc do client gửi** đối với những trường chưa bị `proxy_set_header` thay thế. Điều này đặc biệt rủi ro với `X-Forwarded-For`, `X-Forwarded-Proto` nếu backend nhầm tưởng chúng do reverse proxy tin cậy tạo ra.

Vì sao `Host` đặc biệt? Nginx proxy module có hành vi mặc định cho `Host` và `Connection` khi không có thiết lập tương ứng. Đặc biệt, `$proxy_host` gắn với đích của `proxy_pass`; nó **không nhất thiết là hostname public** mà client truy cập. Các thiết lập mặc định và mặc định `proxy_http_version` có thể phụ thuộc phiên bản, vì vậy nên **đặt rõ các trường quan trọng** thay vì dựa vào hành vi ngầm.

### 4.3. Cách sửa: đặt đầy đủ nhóm header ngay nơi cần tùy biến

```nginx
server {
    listen 8080;
    server_name api.example;

    location /api/ {
        proxy_pass http://127.0.0.1:8081;
        proxy_http_version 1.1;

        proxy_set_header Host $host;
        proxy_set_header Connection "";
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Request-ID $request_id;
    }
}
```

Đặt `Connection ""` có ý nghĩa loại bỏ header hop-by-hop `Connection` khỏi request proxy khi không cần truyền đi, thường được kết hợp với HTTP/1.1 upstream keep-alive. Với WebSocket truyền thống cần Upgrade, giá trị này **phải đổi** theo ngữ cảnh; xem phần tiếp theo.

Để giảm lặp, lưu những dòng chung vào snippet `/etc/nginx/snippets/common-proxy-headers.conf`:

```nginx
proxy_set_header Host $host;
proxy_set_header X-Real-IP $remote_addr;
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
proxy_set_header X-Forwarded-Proto $scheme;
proxy_set_header X-Request-ID $request_id;
```

Sau đó include **bên trong từng location có khai báo header riêng**:

```nginx
server {
    listen 8080;
    server_name api.example;

    location /api/ {
        include /etc/nginx/snippets/common-proxy-headers.conf;
        proxy_set_header Connection "";

        proxy_http_version 1.1;
        proxy_pass http://127.0.0.1:8081;
    }

    location /internal-api/ {
        include /etc/nginx/snippets/common-proxy-headers.conf;
        proxy_set_header Connection "";

        proxy_set_header X-Internal-Route "internal-api";
        proxy_http_version 1.1;
        proxy_pass http://127.0.0.1:8082;
    }
}
```

**Nhớ:** snippet này phải tồn tại và được include từ context hợp lệ. Một khi include những `proxy_set_header` tại location, chúng đã trở thành **bộ khai báo của location**, vì thế không phụ thuộc việc kế thừa cùng nhóm từ `server`/`http`. Hạn chế khai báo lặp lại **cùng một tên header** tại cùng context để tránh ambiguity về output.

### 4.4. Bổ sung một header không làm Nginx ngừng chuyển tiếp mọi header khác

Hai ý thường bị nhầm:

1. **Kế thừa cấu hình `proxy_set_header`:** có điều kiện, theo nhóm và cấp.
2. **Chuyển tiếp header request client:** nhiều header vẫn được Nginx proxy chuyển tiếp, trừ khi bị loại hoặc ghi đè bởi quy tắc thích hợp.

Ví dụ nếu Nginx không đặt `proxy_set_header Authorization ...`, request có `Authorization: Bearer ...` vẫn có thể được chuyển tiếp theo hành vi mặc định của proxy; việc mất một `proxy_set_header` ở cha không chứng tỏ cookie hoặc authorization bị xóa.

Ngược lại, khi muốn **không gửi** một header tới backend, có thể đặt giá trị rỗng tại location:

```nginx
location /public/ {
    proxy_set_header Host $host;
    proxy_set_header Authorization "";
    proxy_set_header X-Debug-Secret "";
    proxy_pass http://127.0.0.1:8081;
}
```

Giá trị rỗng khiến Nginx không truyền các trường đó sang upstream. Nhưng do location đã có `proxy_set_header`, vẫn phải **khai báo lại những trường cần giữ** như `X-Forwarded-For`, `X-Forwarded-Proto` nếu ứng dụng cần chúng. Việc gỡ header nhạy cảm phải dựa trên chính sách của ứng dụng, không dùng cấu hình ví dụ một cách máy móc.

## 5. Tình huống đặc biệt: WebSocket

WebSocket truyền thống (bắt đầu bằng HTTP/1.1 Upgrade) cần truyền các header upgrade phù hợp sang backend. Một location thường dùng:

```nginx
# Đoạn này nằm trong http {}:
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

server {
    listen 8080;
    server_name ws.example;

    location /ws/ {
        proxy_pass http://127.0.0.1:9000;
        proxy_http_version 1.1;

        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;

        proxy_read_timeout 3600s;
    }
}
```

Ở đây `map` nằm trong context `http`; biến `$connection_upgrade` có thể là `upgrade` khi client gửi `Upgrade` hoặc `close` khi không có. Cả `Upgrade` và `Connection` đều là header hop-by-hop, cần thiết lập rõ ở chặng Nginx → backend cho cơ chế Upgrade này; chúng không được truyền xuyên proxy như header end-to-end thông thường.

**Bẫy kế thừa:** nếu `server` đã có `proxy_set_header X-Request-ID $request_id;`, hai dòng `proxy_set_header Upgrade`/`Connection` đặt ở `location /ws/` sẽ làm location không kế thừa cả nhóm từ server. Cần thêm `X-Request-ID` và mọi header khác mà backend WebSocket cần vào chính location hoặc dùng một snippet header chung.

WebSocket over HTTP/2 sử dụng cơ chế khác với HTTP/1.1 Upgrade và phụ thuộc hỗ trợ của client/server; đừng suy ra một cấu hình `Upgrade` phía HTTP/1.1 có thể tự động áp dụng y hệt cho mọi kiểu gRPC hoặc HTTP/2 stream.

## 6. Kết hợp response header bảo mật và proxy header cho TLS reverse proxy

Ví dụ sau minh họa một site HTTPS có:

- Bộ header bảo mật trên response.
- Backend API qua HTTP upstream.
- Một location cache tài nguyên tĩnh với header `Cache-Control`.
- Một bộ header request chuẩn khi reverse proxy.

Các đường dẫn certificate, document root và tên host là **giá trị minh họa**; phải có tệp thật và quyền tương ứng mới chạy được.

```nginx
# Giả định đoạn này được include trong http {}.
upstream app_backend {
    server 127.0.0.1:8081;
    server 127.0.0.1:8082;
    keepalive 16;
}

server {
    listen 443 ssl;
    server_name nginx-lab.example;

    ssl_certificate     /etc/nginx/certs/lab-fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/lab-privkey.pem;

    root /srv/nginx-lab/public;

    # Response header chung.
    add_header X-Content-Type-Options "nosniff" always;
    add_header Referrer-Policy "strict-origin-when-cross-origin" always;
    add_header Strict-Transport-Security "max-age=31536000" always;

    location / {
        try_files $uri $uri/ =404;
    }

    location /assets/ {
        # Location có add_header riêng nên cần giữ lại cả bộ chung.
        add_header X-Content-Type-Options "nosniff" always;
        add_header Referrer-Policy "strict-origin-when-cross-origin" always;
        add_header Strict-Transport-Security "max-age=31536000" always;
        add_header Cache-Control "public, max-age=3600";

        try_files $uri =404;
    }

    location /api/ {
        proxy_pass http://app_backend;
        proxy_http_version 1.1;

        # Request header gửi tới backend.
        proxy_set_header Host $host;
        proxy_set_header Connection "";
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Request-ID $request_id;
    }
}
```

Trong ví dụ, `/api/` không khai báo `add_header` nên nhận bộ **response header** từ `server` theo cơ chế truyền thống. Tuy nhiên, `/api/` có nhiều `proxy_set_header` riêng để kiểm soát header **request upstream**. Hai tập directive độc lập: có `proxy_set_header` trong location **không làm mất** việc kế thừa `add_header` của location đó.

Lưu ý về HSTS: chỉ bật `Strict-Transport-Security` khi domain thực sự đã vận hành HTTPS đúng và chính sách thời hạn đáp ứng nhu cầu; browser sẽ ghi nhớ chính sách HTTPS. Trên lab, cân nhắc thời hạn ngắn hoặc tên miền thử nghiệm để không tự khóa môi trường kiểm thử. Cũng cần tránh gửi nhiều bản header HSTS từ cả backend lẫn Nginx.

Đây là cấu hình giải thích inheritance, chưa phải cấu hình production đầy đủ: TLS policy, logging, access control, cache privacy, rate limiting, timeouts và trust boundary cần xét theo hệ thống cụ thể.

## 7. Ma trận phân tích hiệu lực để đọc cấu hình

Xem cấu hình giả định với các tập directive:

```nginx
http {
    add_header X-Global "g" always;
    proxy_set_header Host $host;
    proxy_set_header X-Trace "global";

    server {
        listen 8080;
        server_name example.test;

        add_header X-Server "s" always;

        location /a/ {
            proxy_pass http://127.0.0.1:8081;
        }

        location /b/ {
            add_header X-Location "b" always;
            proxy_pass http://127.0.0.1:8081;
        }

        location /c/ {
            proxy_set_header X-Location "c";
            proxy_pass http://127.0.0.1:8081;
        }
    }
}
```

Giả định Nginx dùng cơ chế kế thừa `add_header` truyền thống (`add_header_inherit on`). Ta có:

| Location | Bộ `add_header` có hiệu lực | Bộ `proxy_set_header` được kế thừa / có hiệu lực |
| --- | --- | --- |
| `/a/` | `X-Server` (vì server đã có add_header, X-Global ở http không đi xuống) | `Host` + `X-Trace` từ http |
| `/b/` | `X-Location`; không có X-Server do location có add_header riêng | `Host` + `X-Trace` từ http |
| `/c/` | `X-Server` từ server, vì location không có add_header | Chỉ `X-Location` ở location; bộ Host/X-Trace ở http không được kế thừa |

**Hãy kiểm tra từng nhóm độc lập.** Việc `server` khai báo `add_header` không ngăn `location` kế thừa `proxy_set_header` từ `http` khi giữa đường không có directive cùng nhóm ghi đè.

Một phương pháp phân tích hữu ích là lập hai cột riêng:

```text
Request /c/
    add_header:
        http:  X-Global
        server: X-Server  ← cấp cuối có add_header
        location: (không có)
        ⇒ thêm X-Server

    proxy_set_header:
        http:  Host + X-Trace
        server: (không có)
        location: X-Location  ← cấp cuối có proxy_set_header
        ⇒ áp dụng X-Location; không kế thừa Host + X-Trace
```

Với `add_header_inherit merge` trên phiên bản hỗ trợ, sơ đồ trên cần phân tích lại theo chính sách merge đã khai báo.

## 8. Những yếu tố dễ làm phép thử gây hiểu nhầm

### 8.1. Header do backend trả về không phải header do `add_header` tạo

`add_header` bổ sung vào response Nginx gửi client. Backend có thể tự trả `Cache-Control`, `Access-Control-Allow-Origin` hoặc `Strict-Transport-Security`. Khi đó response client có thể chứa các header này dù cấp `location` không có `add_header` tương ứng; điều đó **không chứng minh** header từ cấp cha đã được kế thừa.

Muốn phân biệt nguồn, thử một endpoint Nginx trả trực tiếp bằng `return` hoặc kiểm tra header do backend tạo. Với response proxy, có thể cần quản lý `proxy_hide_header` và chính sách header ở backend, tránh áp dụng hai nguồn cùng lúc mà không dự kiến.

### 8.2. `error_page`, `try_files` và internal redirect có thể đổi context xử lý

Một request bắt đầu ở `location /` có thể được chuyển nội bộ tới một location khác khi dùng `try_files`, `error_page` hoặc rewrite. Các header hiệu lực cho response cuối có thể chịu ảnh hưởng của **location kết thúc xử lý**. Khi kiểm tra 404/500, đối chiếu cả quy tắc internal redirect; đừng chỉ nhìn location ban đầu mà URI khớp.

### 8.3. CORS và response lỗi

Ví dụ:

```nginx
server {
    add_header Access-Control-Allow-Origin "https://app.example" always;
    add_header Vary "Origin" always;

    location /api/ {
        add_header Access-Control-Allow-Methods "GET, POST, OPTIONS" always;
        proxy_pass http://127.0.0.1:8081;
    }
}
```

Với cơ chế kế thừa cổ điển, location `/api/` sẽ **không kế thừa** `Access-Control-Allow-Origin` và `Vary` từ server. Kết quả là request API có thể thiếu CORS header dù các URL khác vẫn đúng.

CORS không chỉ là bài toán thêm header: còn phụ thuộc request origin, preflight, credentials, cache và authorization; ví dụ trên chỉ minh họa quy tắc inheritance, không phải mẫu CORS cho mọi hệ thống. Tránh giá trị `*` không phù hợp khi cho phép credentials.

### 8.4. `include` không phải kế thừa

Một cấu hình:

```nginx
http {
    include /etc/nginx/snippets/common-proxy-headers.conf;

    server {
        location /api/ {
            proxy_set_header X-Request-ID $request_id;
            proxy_pass http://127.0.0.1:8081;
        }
    }
}
```

Nếu snippet chứa `proxy_set_header`, thì nó đã được đặt ở cấp `http`. Location vẫn có directive riêng và **không nhận tập ở http**. Muốn bộ header chung có hiệu lực ở location `/api/`, phải include tại chính location (hoặc khai báo toàn bộ trực tiếp ở đó).

### 8.5. `nginx -T` cho biết nguồn cấu hình nhưng không hiển thị bảng kế thừa đã tính sẵn

`nginx -T` in các file cấu hình đã được nạp, giúp tìm directive theo context. Nhưng nó **không** xuất một bảng cuối cùng kiểu “header nào hiệu lực tại location /api” đã giải quyết mọi quy tắc kế thừa. Người vận hành vẫn phải phân tích các cấp và kiểm tra lưu lượng thực.

## 9. Quy trình kiểm tra trên một Nginx thử nghiệm

### Bước 1. Xác định phiên bản và context thực

```bash
nginx -v
nginx -V
sudo nginx -t
sudo nginx -T
```

Dùng `nginx -V` xác nhận build/module; đặc biệt, kiểm tra version trước khi thử `add_header_inherit`. Dùng `nginx -T` tìm vị trí `add_header` và `proxy_set_header` trong `http`, `server`, `location`, kể cả nội dung được include.

Lưu ý nếu máy có nhiều Nginx binary/instance thì cần kiểm tra **đúng** instance phục vụ request.

### Bước 2. Thử response header ở các URI và mã trạng thái

Nếu dùng ví dụ server port 8080:

```bash
# Response headers của trang tĩnh
curl -sS -D - -o /dev/null \
  -H 'Host: nginx-lab.example' \
  http://127.0.0.1:8080/index.html

# Response headers của asset
curl -sS -D - -o /dev/null \
  -H 'Host: nginx-lab.example' \
  http://127.0.0.1:8080/assets/app.js

# 404 để quan sát tác dụng của always
curl -sS -D - -o /dev/null \
  -H 'Host: nginx-lab.example' \
  http://127.0.0.1:8080/assets/missing.js
```

Quan sát từng header liên quan, đặc biệt `X-Content-Type-Options`, `Cache-Control` và `Referrer-Policy`. Đánh giá xem chúng do Nginx hay backend tạo ra trước khi suy kết luận inheritance.

Với HTTPS thử nghiệm, dùng domain/certificate thực tế; `curl -k` chỉ phù hợp với môi trường lab có chứng chỉ chưa được tin cậy, không dùng việc bỏ xác thực chứng chỉ như quy trình kiểm thử bảo mật production.

### Bước 3. Kiểm tra request header **tại backend**

`curl -D -` quan sát **response header từ Nginx**, **không thể** cho biết chính xác backend đã nhận `X-Forwarded-For` nào. Hãy sử dụng một backend echo request header trong lab hoặc access log ứng dụng đã được cấu hình phù hợp để kiểm tra các trường:

- `Host` mà backend nhận.
- `X-Real-IP` và `X-Forwarded-For`, nhất là khi có nhiều proxy trung gian.
- `X-Forwarded-Proto` khi request client là HTTPS nhưng Nginx dùng HTTP tới upstream.
- `X-Request-ID` để nối log giữa hai lớp.
- `Upgrade`/`Connection` khi thử WebSocket.

Để thử tính đúng của header do Nginx tạo, có thể gửi header client tự đặt qua curl:

```bash
curl -i \
  -H 'Host: api.example' \
  -H 'X-Forwarded-Proto: spoofed' \
  -H 'X-Forwarded-For: 198.51.100.77' \
  http://127.0.0.1:8080/api/headers
```

Đây là request giả lập **chỉ dành cho lab** và yêu cầu backend có endpoint echo `/api/headers`. Nếu location vô tình làm mất các `proxy_set_header` của cha, backend có thể nhận giá trị do client khai báo. Khi cấu hình đúng `proxy_set_header X-Forwarded-Proto $scheme`, giá trị spoofed sẽ được ghi đè theo `$scheme` của Nginx. Với `X-Forwarded-For`, `$proxy_add_x_forwarded_for` **nối thêm** địa chỉ peer vào chuỗi cũ; không tự xác minh mọi phần tử trong chuỗi do client gửi.

### Bước 4. Sau khi sửa, kiểm tra cấu hình và reload có kiểm soát

```bash
sudo nginx -t
sudo nginx -s reload
```

Chỉ reload sau khi `nginx -t` thành công trên instance đích. Nếu Nginx được quản lý bởi systemd hoặc container orchestrator, dùng cách reload phù hợp với môi trường. Khi thấy `unknown directive "add_header_inherit"`, hãy xác minh version và thay bằng cách khai báo/include bộ header đầy đủ tương thích với bản đang chạy.

## 10. Bảng nhận diện lỗi thực tế

| Triệu chứng | Khả năng liên quan inheritance | Kiểm tra và xử lý |
| --- | --- | --- |
| HSTS hoặc `X-Content-Type-Options` chỉ mất ở `/assets/` | `location /assets/` có `add_header Cache-Control` riêng | Bổ sung bộ response header ngay tại location; hoặc dùng `add_header_inherit merge` khi được hỗ trợ và phù hợp |
| Header bảo mật có trên 200 nhưng mất trên 404 | Thiếu `always`; hoặc response đi qua location khác | Kiểm tra status, `always` và internal redirect |
| Backend nhận `Host` của upstream pool thay vì public host | Location có `proxy_set_header` mới nên mất `Host $host` từ cha | Đặt lại `proxy_set_header Host $host;` trong location |
| Backend không nhận X-Request-ID sau khi thêm WebSocket Upgrade | Các dòng Upgrade/Connection tại location làm mất nhóm ở cha | Thêm đầy đủ header chung vào location `/ws/` |
| Backend tin `X-Forwarded-Proto: https` do client tự khai dù Nginx nghe HTTP | Location không còn ghi đè header nhận từ client theo cấu hình cha | Đặt `X-Forwarded-Proto $scheme` đúng chặng và kiểm soát trusted proxy |
| Bật CORS ở server nhưng API vẫn bị browser chặn | Location có `add_header` khác làm mất CORS header; hoặc preflight/policy khác | Thử response OPTIONS và response lỗi; kiểm tra bộ CORS cuối |
| Response xuất hiện hai `Cache-Control` hoặc hai HSTS | Header do backend và Nginx cùng tạo; hoặc `merge` nhiều cấp | Chọn tầng sở hữu, cân nhắc `proxy_hide_header` và điều chỉnh inheritance |
| `nginx -t` báo unknown directive với `add_header_inherit` | Version chưa hỗ trợ tính năng | Kiểm tra version; dùng cấu hình tương thích không có directive mới |
| `nginx -T` có đủ header nhưng response vẫn thiếu | Header nằm ở cha không được kế thừa hoặc response dùng location khác | Vẽ lại chuỗi context và đo response cuối |
| API phản hồi 502 sau sửa header | Có thể là lỗi upstream độc lập; inheritance có thể thay Host mà backend yêu cầu | Đọc error log, kiểm tra backend và header Host thực nhận |

## 11. Tự kiểm tra hiểu biết

**Câu 1.** Ở `http` khai báo ba dòng `add_header`. Ở `location /download/` khai báo một dòng `add_header Content-Disposition ...`. Mặc định location có kế thừa ba dòng ở `http` không?

**Đáp án:** Không, với cơ chế truyền thống (`add_header_inherit on`), vì tại location đã có `add_header` riêng. Có thể khai báo lại/include bộ đầy đủ hoặc dùng `add_header_inherit merge` khi phiên bản cho phép.

**Câu 2.** Ở `server` có `proxy_set_header Host $host;`, `proxy_set_header X-Forwarded-Proto $scheme;`. Ở `location /api/` thêm `proxy_set_header X-Request-ID $request_id;`. Backend có chắc nhận Host và X-Forwarded-Proto đúng theo server không?

**Đáp án:** Không. Location không kế thừa bộ `proxy_set_header` ở server. Backend có thể nhận Host theo mặc định proxy và giá trị X-Forwarded-Proto gốc nếu client gửi; cần khai báo lại các trường cần thiết.

**Câu 3.** Dùng `add_header X-Test yes always;` trong location có khiến `proxy_set_header` của cha biến mất?

**Đáp án:** Không. Hai nhóm directive khác nhau và có quy tắc kế thừa riêng. `always` chỉ tác động việc thêm response header theo status.

**Câu 4.** `curl -I https://example.test/api` thấy `X-Forwarded-For` trong response. Có thể kết luận backend đã nhận giá trị do Nginx đặt bằng `proxy_set_header`?

**Đáp án:** Không. `curl -I` quan sát response header; `proxy_set_header` tác động request tới upstream. Cần xem log/echo request ở backend. Việc response có một trường cùng tên không chứng minh đường đi của request header.

**Câu 5.** Đặt `add_header_inherit merge;` trên Nginx cũ và reload có an toàn không?

**Đáp án:** Không. Bản trước 1.29.3 không hỗ trợ directive này. Chạy `nginx -t` trước; khi không được hỗ trợ dùng snippet hoặc khai báo đủ header ở cấp cần thiết.

**Câu 6.** Backend nhìn thấy `X-Forwarded-For: 198.51.100.77, 10.0.0.5` do Nginx dùng `$proxy_add_x_forwarded_for`. Có thể coi cả hai địa chỉ đều đã được Nginx xác thực?

**Đáp án:** Không. Nginx nối `$remote_addr` vào chuỗi nhận được; các giá trị ban đầu có thể đến từ client hoặc proxy không được tin cậy. Việc diễn giải client IP cần chính sách trusted proxy.

## 12. Checklist khi sửa cấu hình inheritance

1. **Xác định hướng header:** response cho client (`add_header`) hay request gửi backend (`proxy_set_header`).
2. **Lần theo context:** `http → server → location`, tính cả `include` được đặt tại cấp nào.
3. **Kiểm tra có directive cùng nhóm tại cấp con không:** nếu có, xem xét **toàn bộ** nhóm header của cha đã mất kế thừa theo cơ chế cổ điển.
4. **Với `add_header`:** xác định cần `always` hay không, response nào bị internal redirect, có header trùng từ upstream không, và version có hỗ trợ `add_header_inherit` không.
5. **Với `proxy_set_header`:** khai báo đủ `Host`, X-Forwarded-\*, request ID, và các header đặc biệt như `Connection`/`Upgrade` theo từng location; xác định ranh giới tin cậy của proxy.
6. **Đo ở đúng nơi:** xem response header tại client, request header tại backend; kết hợp `nginx -T` và log.
7. **Kiểm tra trước reload:** `nginx -t` thành công rồi mới áp dụng theo cách quản lý instance.

Khi đã tách rõ hai chiều dữ liệu và quy tắc kế thừa theo nhóm, bạn có thể thêm cache header, security header hay header upstream cho từng `location` mà không vô tình phá vỡ cấu hình chung của virtual host. Đó là nền tảng quan trọng để vận hành reverse proxy Nginx nhất quán qua nhiều ứng dụng, backend và môi trường triển khai.

## Tài liệu tra cứu chính thức

- [Nginx: ngx_http_headers_module — add_header, add_header_inherit](https://nginx.org/en/docs/http/ngx_http_headers_module.html#add_header)
- [Nginx: ngx_http_proxy_module — proxy_set_header](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_set_header)
- [Nginx: beginner's guide về cấu trúc cấu hình](https://nginx.org/en/docs/beginners_guide.html)
