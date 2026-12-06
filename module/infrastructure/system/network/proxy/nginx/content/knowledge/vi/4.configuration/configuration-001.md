# Cú pháp directive, dấu chấm phẩy, block và chú thích trong Nginx

## 1. Mục tiêu bài học

Trong chương **Cấu hình** của module **NETWORK_PROXY_NGINX**, người học sẽ thực hành sử dụng Nginx làm web server và reverse proxy: từ virtual host, `location`, `upstream`, cân bằng tải và TLS/HTTPS đến cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước backend. Trước khi học các tính năng đó, cần đọc và viết đúng **ngôn ngữ cấu hình của Nginx**.

Sau bài này, bạn có thể:

1. Phân biệt **directive đơn giản** và **directive dạng block**; biết khi nào cần dấu `;` và khi nào dùng cặp `{ }`.
2. Đọc được cấu trúc lồng nhau của các khối `events`, `http`, `server`, `location`, `upstream`.
3. Viết chú thích với `#`, tổ chức cấu hình thành nhiều tệp qua `include`, và dùng dấu nháy khi tham số chứa khoảng trắng hoặc ký tự đặc biệt.
4. Nhận diện lỗi thiếu dấu chấm phẩy, thừa dấu chấm phẩy, sai dấu ngoặc, sai số lượng tham số và directive đặt nhầm ngữ cảnh.
5. Kiểm tra cấu hình bằng `nginx -t` trước khi áp dụng thay đổi và biết giới hạn của phép kiểm tra này.

> **Phạm vi:** Bài tập trung vào cú pháp và cấu trúc tệp cấu hình. Ví dụ HTTP dùng địa chỉ và cổng minh họa; không yêu cầu cài đặt Kubernetes hay backend thật để hiểu ngữ pháp.

## 2. Cấu hình Nginx là tập hợp các directive

Nginx không sử dụng cú pháp JSON, YAML hay ngôn ngữ lập trình thông thường. Các tệp cấu hình là **dãy directive** gồm tên chỉ thị và các tham số, được phân tách bởi khoảng trắng, tab hoặc xuống dòng. Directive có hai dạng cơ bản.

### 2.1. Directive đơn giản: kết thúc bằng dấu chấm phẩy

Dạng khái quát:

```text
ten_directive tham_so_1 tham_so_2 ... ;
```

Ví dụ:

```nginx
worker_processes auto;
listen 8080;
server_name app.example.test;
root /srv/www/app;
proxy_read_timeout 30s;
```

Cách đọc `listen 8080;`:

- `listen`: tên directive.
- `8080`: tham số được truyền vào directive này.
- `;`: dấu kết thúc directive.

Mỗi directive yêu cầu số lượng và kiểu tham số riêng. Không phải mọi directive đều chấp nhận nhiều giá trị. Ví dụ `server_name` có thể nhận nhiều tên máy chủ, còn `root` cần một đường dẫn. Một số directive có tham số tùy chọn hoặc giá trị mặc định; cần đối chiếu tài liệu của **chính directive đó**.

**Quy tắc quan trọng:** xuống dòng không kết thúc directive. Dấu `;` mới quyết định điểm kết thúc một directive đơn giản.

```nginx
# Hai cách viết sau có ý nghĩa tương đương:
server_name app.example.test api.example.test;

server_name
    app.example.test
    api.example.test
;
```

Dù Nginx cho phép viết qua nhiều dòng, nên đặt dấu `;` ngay sau tham số cuối cùng để dễ đọc và tìm lỗi.

### 2.2. Directive dạng block: mở bằng `{`, đóng bằng `}`

Dạng khái quát:

```text
ten_block [tham_so] {
    directive_con_1 ...;
    directive_con_2 ...;
}
```

Ví dụ:

```nginx
server {
    listen 8080;
    server_name app.example.test;

    location /api/ {
        proxy_pass http://127.0.0.1:9000;
    }
}
```

Trong ví dụ, `server` và `location` là directive dạng block. `listen`, `server_name` và `proxy_pass` là directive đơn giản.

- `{` đánh dấu **bắt đầu** phần cấu hình bên trong block.
- `}` đánh dấu **kết thúc** block.
- Những directive bên trong phải tuân theo **ngữ cảnh (context)** mà Nginx cho phép.
- **Không đặt dấu `;` ngay sau dấu `}`** của một block như `server`, `http`, `location` hoặc `upstream`.

Một block có thể có tham số trước dấu `{`: `location /api/ { ... }`, `upstream backend { ... }`. Một số block không cần tham số: `events { ... }`, `http { ... }`.

### 2.3. Quy tắc phân biệt nhanh

| Bạn nhìn thấy | Cách hiểu | Ký tự kết thúc |
| --- | --- | --- |
| `listen 8080;` | Directive đơn giản với tham số | `;` |
| `server_name a.example.test b.example.test;` | Directive đơn giản với nhiều tham số | `;` |
| `server { ... }` | Directive dạng block | `}` |
| `location /api/ { ... }` | Block có tham số `/api/` | `}` |
| `include /etc/nginx/conf.d/*.conf;` | Directive đơn giản dùng để nạp cấu hình khác | `;` |

Lỗi phổ biến:

```nginx
# SAI: thiếu dấu chấm phẩy
listen 8080

# SAI: thừa dấu chấm phẩy sau một block
server {
    listen 8080;
};

# ĐÚNG
server {
    listen 8080;
}
```

Mẫu “SAI” chỉ để minh họa, không được chèn vào cấu hình đang chạy.

## 3. Các context quyết định directive được đặt ở đâu

Một tệp Nginx có cấu trúc lồng nhau. Vùng ngoài cùng, không nằm trong cặp `{ }` nào, gọi là **main context**. Các block tạo ra những context con. Ví dụ, `http` chứa cấu hình xử lý HTTP; `server` trong `http` khai báo virtual host; `location` bên trong `server` lựa chọn cách xử lý URI.

```mermaid
flowchart TD
    A["main context: cấu hình cấp cao"] --> B["events { ... }"]
    A --> C["http { ... }"]
    C --> D["upstream api_backend { ... }"]
    C --> E["server { ... }"]
    E --> F["location / { ... }"]
    E --> G["location /api/ { ... }"]
```

| Context | Vị trí/ý nghĩa điển hình | Directive minh họa |
| --- | --- | --- |
| `main` | Ngoài tất cả block | `worker_processes`, `pid`, `include`, `events`, `http` |
| `events` | Khối cấu hình xử lý kết nối ở cấp sự kiện | `worker_connections` |
| `http` | Khối cấu hình cho HTTP | `include`, `log_format`, `upstream`, `server`, `map` |
| `server` trong `http` | Virtual host HTTP | `listen`, `server_name`, `root`, `location` |
| `location` | Cách xử lý request khớp URI | `proxy_pass`, `try_files`, `return` (tùy directive) |
| `upstream` trong `http` | Nhóm server backend dùng cho cân bằng tải | `server` (định nghĩa backend), `least_conn`, `keepalive` |

Một tên directive có thể xuất hiện ở nhiều context với ý nghĩa tương ứng, nhưng **không phải mọi directive đều được đặt ở mọi nơi**. Ví dụ:

```nginx
# SAI: location không được đặt trực tiếp tại main context
location /api/ {
    proxy_pass http://127.0.0.1:9000;
}

# SAI: server_name không thuộc events context
events {
    server_name app.example.test;
}
```

Nginx thường báo lỗi như `"location" directive is not allowed here` hoặc `"server_name" directive is not allowed here`. Dấu `;` và dấu ngoặc có thể đều đúng nhưng cấu hình vẫn sai vì **context không hợp lệ**.

### 3.1. Cùng tên `server`, nhưng có thể có nghĩa khác nhau

```nginx
http {
    upstream api_backend {
        server 127.0.0.1:9000;
        server 127.0.0.1:9001;
    }

    server {
        listen 8080;
        server_name api.example.test;

        location / {
            proxy_pass http://api_backend;
        }
    }
}
```

Trong `upstream`, `server 127.0.0.1:9000;` là **directive đơn giản** khai báo một backend và **phải có `;`**. Trong `http`, `server { ... }` là **directive dạng block** cho virtual host và **đóng bằng `}`**. Cùng chữ `server` không có nghĩa cùng ngữ pháp hoặc vai trò ở mọi context.

Các module khác cũng mở thêm context riêng. Chẳng hạn `stream { ... }` dùng khi có module xử lý TCP/UDP thích hợp; `http`/`server` của HTTP không thể tùy ý thay bằng `stream`/`server` mà giữ nguyên các directive HTTP. Khi gặp thông báo “directive is not allowed here”, cần xem cây context và tài liệu module.

### 3.2. Context và kế thừa cấu hình

Một số directive được phép khai báo ở nhiều cấp, chẳng hạn `http`, `server` và `location`, và có quy tắc kế thừa/ghi đè từ cấp cha xuống con. Tuy nhiên, **không có quy tắc “mọi directive ở cha đều tự động áp dụng vào con”**. Một số module có hành vi gộp hoặc không kế thừa khi xuất hiện cùng loại directive ở cấp con; thứ tự và phạm vi có thể khác nhau. Khi cần dự đoán hành vi của `add_header`, `proxy_set_header`, giới hạn tốc độ hoặc cache, phải đọc đúng mô tả context và inheritance của directive cụ thể.

## 4. Dấu chấm phẩy, khoảng trắng và xuống dòng

Nginx dùng khoảng trắng làm ranh giới tham số. Một directive thường có thể viết trên một dòng, hoặc tách thành nhiều dòng nếu chưa kết thúc bằng `;` hay mở block.

```nginx
# ĐÚNG: một dòng
proxy_set_header X-Forwarded-Proto $scheme;

# ĐÚNG: nhiều dòng, dấu ; ở cuối
proxy_set_header
    X-Forwarded-Proto
    $scheme
;

# ĐÚNG: có thể đặt block trên nhiều dòng
location /api/
{
    proxy_pass http://127.0.0.1:9000;
}
```

Dù hợp lệ, nên theo bố cục quen thuộc: `location /api/ {` trên cùng một dòng, mỗi directive con trên một dòng và lùi đầu dòng nhất quán.

**Đừng nhầm ký tự kết thúc với các ký tự bên trong tham số.** Dấu `:` trong `http://` hoặc `127.0.0.1:9000` không liên quan đến `;`; dấu `/` phân tách đường dẫn; `$host` là tên biến. Các dấu này không tự kết thúc directive.

Một lỗi khó nhìn thấy:

```nginx
# SAI: Nginx tiếp tục đọc sau 8080 vì thiếu ;
server {
    listen 8080
    server_name app.example.test;
}
```

Nginx có thể hiểu phần tiếp theo như tham số bổ sung của `listen`, rồi báo số lượng hoặc giá trị tham số không hợp lệ. **Thông báo lỗi có thể trỏ tới directive kế tiếp**, không nhất thiết ngay vị trí bạn quên `;`.

## 5. Chú thích bằng dấu thăng `#`

Dùng dấu `#` để ghi chú cho người đọc cấu hình. Phần từ dấu `#` bắt đầu chú thích đến hết dòng sẽ không được xử lý như directive, với điều kiện dấu đó xuất hiện **ngoài chuỗi đã được đặt trong dấu nháy**.

```nginx
# Cấu hình virtual host cho ứng dụng demo
server {
    listen 8080; # Cổng HTTP chạy thử
    server_name app.example.test;

    # Đường dẫn /api/ đi tới backend nội bộ
    location /api/ {
        proxy_pass http://127.0.0.1:9000;
    }

    # location /old/ {
    #     return 410;
    # }
}
```

Chú thích có thể chiếm cả dòng hoặc nằm sau directive đã hoàn chỉnh. Để vô hiệu hóa nhiều dòng, đặt `#` ở **mỗi dòng**. Cú pháp block comment kiểu C (`/* ... */`) không phải cách ghi chú của cấu hình Nginx.

Ví dụ khi tham số chứa dấu `#`:

```nginx
# Dùng dấu nháy để giữ dấu # như một phần của giá trị:
add_header X-Demo-Note "release #1" always;

# Chú thích riêng vẫn bắt đầu sau directive:
add_header X-Environment "staging" always; # chỉ dùng môi trường thử nghiệm
```

**Lưu ý:** `#` ở trong giá trị đã được trích dẫn là dữ liệu. Trong các giá trị phức tạp chứa dấu `;`, `#`, khoảng trắng hoặc dấu ngoặc nhọn, cần kiểm soát dấu nháy và escape phù hợp; nếu bỏ dấu nháy, bộ phân tích cú pháp có thể hiểu sai ranh giới directive hoặc chú thích.

### 5.1. Chú thích nên giải thích *vì sao*

Thay vì viết:

```nginx
# Proxy pass chuyển đến backend
proxy_pass http://127.0.0.1:9000;
```

hãy dùng chú thích nói rõ giả định hoặc lý do:

```nginx
# Giữ nguyên URI /api/... để backend tự xử lý tiền tố /api/.
proxy_pass http://127.0.0.1:9000;
```

Chú thích giải thích lý do chọn giá trị, nơi quản lý chứng chỉ, hoặc điều kiện đặc biệt có ích hơn việc lặp lại tên directive. Tránh ghi token, mật khẩu hay khóa bí mật trong cả directive lẫn chú thích khi cấu hình có thể được xem hoặc sao chép.

## 6. Dấu nháy, escape và biến trong tham số

### 6.1. Dấu nháy giúp gom nhiều từ thành một tham số

Ví dụ:

```nginx
server {
    listen 8080;

    # Giá trị header chứa khoảng trắng được giữ là một tham số:
    add_header X-Description "Nginx reverse proxy" always;

    location = /health {
        default_type text/plain;
        return 200 "service healthy";
    }
}
```

Nếu bỏ dấu nháy trong một directive chỉ chấp nhận một giá trị có khoảng trắng, các từ sẽ bị tách thành nhiều tham số và dễ gây lỗi. Nginx chấp nhận cách trích dẫn bằng dấu nháy đơn hoặc đôi cho nhiều tham số; một số ký tự đặc biệt có thể cần escape bằng dấu gạch chéo ngược. Cú pháp escape và việc hỗ trợ biến phụ thuộc directive và module, nên **không coi mọi đoạn giữa dấu nháy như biểu thức của một ngôn ngữ lập trình**.

### 6.2. Biến Nginx bắt đầu bằng `$`

Một số directive cho phép sử dụng biến có sẵn hoặc biến được tạo bởi module:

```nginx
location /api/ {
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;

    proxy_pass http://127.0.0.1:9000;
}
```

Ở đây `$host` là giá trị host Nginx xác định cho request, `$remote_addr` thường là địa chỉ peer mà Nginx nhìn thấy, `$scheme` là giao thức ở kết nối tới Nginx. Với proxy/load balancer đứng trước, `$remote_addr` chưa chắc là IP người dùng cuối; việc lấy địa chỉ thật cần cấu hình và nguồn tin cậy phù hợp.

Đừng nhầm `$uri` với `$request_uri`: `$request_uri` là URI request ban đầu gồm query string, còn `$uri` là URI đã chuẩn hóa hiện thời và có thể thay đổi khi xử lý nội bộ. Khi ghi log, viết rewrite hay proxy, chọn biến theo ý nghĩa thực tế.

### 6.3. Giá trị giống đường dẫn hoặc URL vẫn là tham số

```nginx
root /srv/www/example;
proxy_pass http://127.0.0.1:9000;
include /etc/nginx/conf.d/*.conf;
```

Dấu `/`, `.`, `:` và `*` thuộc về giá trị; điểm kết thúc directive vẫn là `;`. Dấu `*` trong đường dẫn `include` có ý nghĩa glob do cơ chế include xử lý, không phải ký hiệu bắt đầu block.

## 7. `include`: chia nhỏ tệp nhưng không tạo context mới

Một cấu hình Nginx thực tế thường có nhiều tệp: tệp chính (thường là `nginx.conf`), nhóm virtual host, upstream, TLS hoặc quy tắc dùng chung. `include` yêu cầu bộ phân tích đọc các tệp được chỉ định **tại vị trí của directive include**.

Ví dụ bố cục:

```text
/etc/nginx/
├── nginx.conf
├── conf.d/
│   └── api.conf
└── snippets/
    └── proxy-headers.conf
```

Tệp `nginx.conf` có thể khai báo:

```nginx
worker_processes auto;

events {
    worker_connections 1024;
}

http {
    include /etc/nginx/conf.d/*.conf;
}
```

Vì tệp `api.conf` được nạp **bên trong `http`**, nó có thể chứa khối `server` mà không cần thêm một `http` thứ hai:

```nginx
# /etc/nginx/conf.d/api.conf
server {
    listen 8080;
    server_name api.example.test;

    location /api/ {
        include /etc/nginx/snippets/proxy-headers.conf;
        proxy_pass http://127.0.0.1:9000;
    }
}
```

Một snippet được nạp bên trong `location` có thể chứa:

```nginx
# /etc/nginx/snippets/proxy-headers.conf
proxy_set_header Host $host;
proxy_set_header X-Real-IP $remote_addr;
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
proxy_set_header X-Forwarded-Proto $scheme;
```

Mỗi directive trong tệp được include vẫn phải đặt đúng context và kết thúc đúng cú pháp. `include` tự nó là **directive đơn giản**, vì vậy luôn cần `;`.

**Lưu ý vận hành:**

- Không có quy tắc mọi tệp `*.conf` đều tự động được tải. Chúng chỉ có hiệu lực khi tệp cấu hình đang dùng có `include` tương ứng.
- Thư mục, tên tệp và đường dẫn phụ thuộc cách cài đặt Nginx. Đường dẫn ở đây minh họa bố cục Linux thông dụng.
- Vị trí đặt `include` quyết định context của nội dung nạp vào; copy một tệp chứa `server { ... }` vào bên trong `location` sẽ gây lỗi ngữ cảnh.
- Nếu các tệp include đặt directive trùng nhau, hành vi có thể là hợp lệ, ghi đè hoặc lỗi tùy directive. Không dựa vào thứ tự tệp glob để giải quyết xung đột cấu hình mà chưa kiểm tra rõ.

## 8. Ví dụ cấu hình hoàn chỉnh: từ cú pháp đến reverse proxy

Giả sử có ứng dụng web phục vụ file tĩnh tại `/srv/nginx-demo` và API lắng nghe ở `127.0.0.1:9000`, `127.0.0.1:9001`. Tệp dưới đây minh họa cấu trúc đầy đủ ở cấp `main`, `events`, `http`, `upstream`, `server` và `location`. Các dấu `;` và `{ }` đều có vai trò cụ thể.

```nginx
# nginx.conf: ví dụ học tập, giả định backend và thư mục web đã tồn tại.
worker_processes auto;

events {
    worker_connections 1024;
}

http {
    # Một nhóm backend HTTP
    upstream api_backend {
        server 127.0.0.1:9000;
        server 127.0.0.1:9001;
    }

    # Virtual host nhận request trên cổng 8080
    server {
        listen 8080;
        server_name localhost;

        root /srv/nginx-demo;
        index index.html;

        # Match chính xác /health
        location = /health {
            default_type text/plain;
            return 200 "ok";
        }

        # File tĩnh; nếu không có tệp thì trả 404
        location /assets/ {
            try_files $uri =404;
        }

        # Proxy mọi request bắt đầu bằng /api/
        location /api/ {
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;

            # Không có / ở cuối URL: giữ nguyên tiền tố /api/
            proxy_pass http://api_backend;
        }
    }
}
```

### 8.1. Đọc cấu hình theo từng lớp

1. `worker_processes auto;` là directive đơn giản trong `main`.
2. `events { ... }` chứa `worker_connections 1024;`. `events` kết thúc bằng `}`.
3. `http { ... }` chứa toàn bộ cấu hình HTTP.
4. `upstream api_backend { ... }` khai báo nhóm backend. Hai dòng `server 127.0.0.1:9000;` và `server 127.0.0.1:9001;` là directive đơn giản.
5. `server { ... }` khai báo virtual host HTTP cổng `8080`.
6. `location = /health { ... }` là exact match; `location /assets/` và `location /api/` là các prefix location.
7. `proxy_pass http://api_backend;` tham chiếu tên upstream, chuyển request HTTP cho backend.

Ví dụ `proxy_pass` trên không đặt dấu `/` ở cuối URL upstream, vì muốn giữ nguyên đường dẫn request. Nếu viết `proxy_pass http://api_backend/;` bên trong `location /api/`, Nginx áp quy tắc thay tiền tố URI: `/api/users` thường trở thành `/users` ở backend. Đây là **thay đổi hành vi định tuyến**, không phải thay đổi ngữ pháp dấu `;`.

### 8.2. Ví dụ mở rộng vẫn dùng đúng cú pháp

Khi học TLS/HTTPS, cache, WebSocket, gRPC và giới hạn lưu lượng, các directive mới vẫn tuân theo hai dạng ngữ pháp trên:

```nginx
# Mẫu riêng lẻ; chỉ đưa vào context/module phù hợp khi cấu hình thật.

# TLS trong HTTP server:
# listen 443 ssl;
# ssl_certificate /etc/nginx/certs/fullchain.pem;
# ssl_certificate_key /etc/nginx/certs/privkey.pem;

# Cache proxy (khai báo zone trong http, kích hoạt trong server/location):
# proxy_cache_path /var/cache/nginx keys_zone=demo:10m;
# proxy_cache demo;

# WebSocket khi proxy HTTP:
# proxy_set_header Upgrade $http_upgrade;
# proxy_set_header Connection "upgrade";

# gRPC:
# grpc_pass grpc://127.0.0.1:50051;

# Giới hạn request (định nghĩa zone trong http):
# limit_req_zone $binary_remote_addr zone=per_ip:10m rate=10r/s;
# limit_req zone=per_ip burst=20 nodelay;

# Access logging:
# access_log /var/log/nginx/access.log;
```

Các dòng có `#` ở trên chỉ là ví dụ cú pháp, **chưa được bật**. Muốn triển khai thực tế phải bỏ dấu chú thích, đặt directive đúng context, chuẩn bị chứng chỉ, backend, vùng cache, header giao thức và kiểm tra module tương ứng. Đừng chỉ bỏ mọi dấu `#` rồi coi đó là một cấu hình sẵn sàng chạy.

## 9. Phát hiện và sửa lỗi cú pháp phổ biến

| Tình huống | Ví dụ sai | Cách sửa |
| --- | --- | --- |
| Quên `;` | `listen 8080` | `listen 8080;` |
| Thêm `;` sau block | `server { ... };` | `server { ... }` |
| Thiếu `{` | `location /api/ proxy_pass ...;` | `location /api/ { proxy_pass ...; }` |
| Thiếu `}` | Mở `http {` rồi hết tệp | Đóng đủ các block, từ trong ra ngoài |
| Sai context | `proxy_pass` ở `main` | Chuyển directive vào context hợp lệ, thường là `location` |
| Sai số tham số | `listen 8080 8081;` | Tách thành `listen 8080;` và `listen 8081;` nếu có mục đích lắng nghe cả hai |
| Nhầm định nghĩa backend và virtual host | `server 127.0.0.1:9000 { }` trong `upstream` | Dùng `server 127.0.0.1:9000;` |
| Quên `;` sau `include` | `include /etc/nginx/conf.d/*.conf` | `include /etc/nginx/conf.d/*.conf;` |
| Dùng comment nhiều dòng kiểu C | `/* ghi chú */` | Dùng `#` trên từng dòng |
| Tách một tham số chứa khoảng trắng | `add_header X-Note build stable;` | `add_header X-Note "build stable";` (tùy context/phiên bản directive) |

Khi đọc thông báo lỗi, hãy ưu tiên xác định **tệp, dòng, directive và block bao quanh**. Dòng báo lỗi có thể chỉ là nơi parser nhận ra sai lệch từ một dòng phía trên.

### 9.1. Lỗi do ngoặc lồng nhau

```nginx
# SAI: thiếu dấu } cho location, nên đóng server và http bị lệch
http {
    server {
        listen 8080;

        location /api/ {
            proxy_pass http://127.0.0.1:9000;
    }
}
```

Cấu hình đúng:

```nginx
http {
    server {
        listen 8080;

        location /api/ {
            proxy_pass http://127.0.0.1:9000;
        }
    }
}
```

Thói quen tốt: khi mở một block, thêm ngay cặp ngoặc đóng rồi mới viết directive bên trong; dùng thụt lề nhất quán để dễ thấy cặp ngoặc lệch.

### 9.2. Lỗi do đặt đúng directive vào sai chỗ

```nginx
# SAI: upstream dùng cho HTTP không được đặt bên trong HTTP server
http {
    server {
        listen 8080;

        upstream api_backend {
            server 127.0.0.1:9000;
        }
    }
}
```

Chuyển `upstream` lên thành phần tử trực tiếp bên trong `http`:

```nginx
http {
    upstream api_backend {
        server 127.0.0.1:9000;
    }

    server {
        listen 8080;
        location /api/ {
            proxy_pass http://api_backend;
        }
    }
}
```

Nginx có thể báo lỗi context trước khi kiểm tra những phần còn lại. Vì vậy cần sửa từng lỗi rồi chạy kiểm tra lại.

## 10. Kiểm tra trước khi áp dụng: `nginx -t`, `nginx -T` và reload

Trên máy Linux đã cài Nginx, có thể dùng:

```bash
# Kiểm tra cú pháp cấu hình và các tệp được include:
sudo nginx -t

# Khi dùng tệp cấu hình khác mặc định:
sudo nginx -t -c /etc/nginx/nginx.conf

# In cấu hình đã được nạp, kèm kiểm tra:
sudo nginx -T
```

`nginx -t` giúp phát hiện nhiều lỗi: thiếu dấu `;`, ngoặc sai, directive không hợp lệ trong context, sai tham số, đường dẫn tệp cấu hình/include không có hoặc thiếu quyền truy cập tới một số tài nguyên được kiểm tra khi tải cấu hình. `nginx -T` hữu ích để xác định nguồn gốc các block sau `include`; **đầu ra có thể chứa đường dẫn, chứng chỉ tham chiếu và thông tin cấu hình nhạy cảm**, nên kiểm soát việc chia sẻ log.

Khi `nginx -t` thành công, áp dụng thay đổi theo cách quản lý dịch vụ đang dùng, chẳng hạn:

```bash
# Yêu cầu Nginx đang chạy reload cấu hình:
sudo nginx -s reload

# Hoặc trên hệ thống dùng systemd:
sudo systemctl reload nginx
```

Đừng áp dụng cấu hình khi `nginx -t` còn báo lỗi. Ngay cả khi `nginx -t` thành công, nó **không chứng minh** backend đang chạy, tuyến `location` khớp ý định, chứng chỉ được client tin cậy, WebSocket/gRPC hoạt động end-to-end hay các chính sách xác thực phù hợp. Hãy bổ sung kiểm thử request sau reload, ví dụ:

```bash
curl -i http://127.0.0.1:8080/health
curl -i -H "Host: api.example.test" http://127.0.0.1:8080/api/orders
```

Request `/health` có thể trả `200 ok` theo ví dụ ở trên. Request `/api/orders` chỉ thành công nếu backend được giả định thực sự tồn tại và có route phù hợp. Trong file ví dụ đầy đủ, `server_name localhost;` có thể vẫn nhận request đến cổng này khi là server mặc định, nhưng khi triển khai nhiều virtual host hãy sử dụng Host đúng với cấu hình thực tế.

### 10.1. Quy trình chỉnh sửa tối thiểu

1. Chỉnh đúng tệp nguồn hoặc tệp được include, giữ cặp ngoặc và dấu `;` đầy đủ.
2. Chạy `nginx -t`, đọc lỗi theo **file và số dòng**.
3. Sửa sai và kiểm tra lại cho đến khi thành công.
4. Reload qua công cụ vận hành tương ứng.
5. Gửi request kiểm tra, theo dõi access/error log và xác nhận backend nhận đúng host/path.

Nếu lỗi mới xuất hiện sau reload, trước tiên xác định đó là **lỗi parse/config**, **lỗi routing** hay **lỗi kết nối backend**. Ba nhóm này cần cách chẩn đoán khác nhau.

## 11. Bài tập thực hành

### Bài tập 1: tìm lỗi dấu câu

Đoạn sau chưa hợp lệ:

```nginx
http {
    upstream backend {
        server 127.0.0.1:9000
    };

    server {
        listen 8080
        location /api/ {
            proxy_pass http://backend;
        }
    }
}
```

**Yêu cầu:** chỉ ra ba lỗi về `;`/block và sửa đoạn cấu hình.

<details>
<summary>Gợi ý và lời giải</summary>

- Thêm `;` sau `server 127.0.0.1:9000`.
- Bỏ `;` sau dấu `}` kết thúc `upstream`.
- Thêm `;` sau `listen 8080`.

```nginx
http {
    upstream backend {
        server 127.0.0.1:9000;
    }

    server {
        listen 8080;
        location /api/ {
            proxy_pass http://backend;
        }
    }
}
```

</details>

### Bài tập 2: xác định context

Cho danh sách directive `worker_processes`, `worker_connections`, `upstream`, `server_name`, `proxy_pass`, hãy đặt từng directive vào context thường dùng tương ứng.

**Đáp án định hướng:**

- `worker_processes` → `main`.
- `worker_connections` → `events`.
- `upstream` (cho HTTP) → `http`.
- `server_name` (virtual host HTTP) → `server` bên trong `http`.
- `proxy_pass` → thường ở `location` bên trong HTTP `server` (một số context mở rộng có thể được hỗ trợ theo tài liệu directive).

### Bài tập 3: chú thích và dấu nháy

Hãy chỉnh đoạn sau để giá trị header là nguyên cụm “hello nginx”, còn dòng bên dưới chỉ là chú thích:

```nginx
server {
    listen 8080;
    add_header X-Lab hello nginx;
    /* this is a demo */
}
```

**Đáp án:**

```nginx
server {
    listen 8080;
    add_header X-Lab "hello nginx";
    # this is a demo
}
```

### Bài tập 4: kiểm chứng bằng một request

Với ví dụ `/health` trong phần 8, hãy dự đoán:

- Kết quả của `curl -i http://127.0.0.1:8080/health` nếu Nginx đã được khởi động thành công?
- Liệu `nginx -t` có xác nhận hai backend `127.0.0.1:9000` và `127.0.0.1:9001` đang phục vụ API được không?

**Đáp án định hướng:** `/health` được cấu hình `return 200 "ok";` nên dự kiến nhận HTTP 200 và nội dung `ok`. `nginx -t` kiểm tra cấu hình, **không thực hiện request tới hai backend** để chứng minh dịch vụ API đang khỏe.

## 12. Checklist trước khi rời bài

- [ ] Mọi directive đơn giản kết thúc bằng `;`.
- [ ] Mọi directive dạng block có cặp `{ }` cân bằng và không thêm `;` sau `}`.
- [ ] `server`, `location`, `upstream` được đặt đúng context.
- [ ] Dấu `#` dùng cho chú thích; giá trị có khoảng trắng hoặc `#` được trích dẫn thích hợp.
- [ ] Mọi `include` có `;`; tệp được include tương thích context nơi gọi.
- [ ] `nginx -t` chạy thành công, sau đó kiểm tra lại hành vi HTTP sau khi reload.

**Ghi nhớ:** Nginx đọc cấu hình theo **directive + tham số + dấu kết thúc**. Directive đơn giản kết thúc bằng `;`; directive dạng block mở bằng `{` và đóng bằng `}`. Cú pháp hợp lệ còn phụ thuộc context, số lượng tham số và các tệp `include`. Nắm vững những quy tắc này giúp bạn cấu hình virtual host, reverse proxy, cân bằng tải, TLS, cache, WebSocket, gRPC và logging mà không bị các lỗi nền tảng làm gián đoạn.
