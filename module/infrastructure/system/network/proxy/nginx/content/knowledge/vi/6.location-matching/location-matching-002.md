# Location khớp chính xác bằng dấu `=` trong Nginx

Trong chương **Location** của module **NETWORK_PROXY_NGINX**, `location =` dùng để chọn cách xử lý **đúng một URI path** trong một HTTP virtual host. Đây là kỹ thuật rất hữu ích khi Nginx phục vụ web tĩnh và reverse proxy: một endpoint như `/health` có thể được Nginx trả lời trực tiếp, trong khi các đường dẫn `/api/` khác được chuyển tới `upstream` để cân bằng tải. Việc chọn đúng `location` còn tác động đến TLS/HTTPS, cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước backend.

Ví dụ ngắn nhất:

```nginx
server {
    listen 8080;
    server_name app.example.test;

    location = /health {
        default_type text/plain;
        return 200 "ok\n";
    }

    location / {
        return 404 "not found\n";
    }
}
```

Khi yêu cầu có path `/health`, Nginx chọn block `location = /health` và trả HTTP 200. Yêu cầu `/health/`, `/healthz` hoặc `/api/health` **không khớp** block đó.

Sau bài học, người học có thể:

- Viết và đọc cú pháp `location = /path { ... }`.
- Phân biệt khớp chính xác với prefix, `^~`, biểu thức chính quy `~`/`~*` và fallback `location /`.
- Dự đoán `location` được chọn cho path có dấu `/` cuối, chữ hoa/chữ thường và query string.
- Cấu hình endpoint đặc biệt như `/health`, `/robots.txt`, `/favicon.ico`, `/api/ping` hoặc `/metrics`.
- Kiểm tra kết quả bằng `nginx -t` và `curl`, đồng thời nhận biết trường hợp rewrite/internal redirect làm thay đổi bước xử lý tiếp theo.

## 1. Cú pháp và ý nghĩa của dấu `=`

```nginx
location = /duong-dan {
    # Các directive hợp lệ trong location
}
```

Trong cấu trúc này:

| Thành phần | Ý nghĩa |
|---|---|
| `location` | Khai báo quy tắc chọn vị trí xử lý một HTTP request |
| `=` | Bộ sửa đổi yêu cầu **khớp chính xác** với URI đã chuẩn hóa |
| `/duong-dan` | Mẫu path cần so khớp |
| `{ ... }` | Những directive được áp dụng khi block `location` được chọn |

Ví dụ:

```nginx
location = /api/ping {
    return 200 "pong\n";
}
```

Đối với request tới `/api/ping`, Nginx dừng tìm kiếm `location` ngay khi tìm được exact match này. Dấu `=` là **cú pháp của directive `location`**, không phải toán tử so sánh viết bên trong tên URI.

**Điều kiện về context:** `location` dùng để xử lý URI HTTP thường được khai báo bên trong HTTP `server` (và trong một số trường hợp lồng nhau được Nginx cho phép). Không khai báo trực tiếp `location` ở cấp `http` hoặc `events`.

```nginx
http {
    server {
        listen 8080;

        location = /health {
            return 200 "OK\n";
        }
    }
}
```

Khớp chính xác có nghĩa **chính xác path được Nginx dùng cho location matching**, không có nghĩa phải trùng toàn bộ URL theo cách con người đọc.

## 2. Exact match so khớp phần nào của request?

Khi nhận một HTTP request, Nginx chọn `server` từ địa chỉ/cổng nghe và tên host trước hoặc trong các giai đoạn xử lý request. Sau đó Nginx dùng **URI path đã chuẩn hóa** để tìm `location`.

Xem các request minh họa:

```http
GET /health HTTP/1.1
Host: app.example.test

GET /health?verbose=1 HTTP/1.1
Host: app.example.test

GET /health/ HTTP/1.1
Host: app.example.test
```

Nếu Nginx có `location = /health`:

| URI request | Có khớp `location = /health`? | Giải thích |
|---|---|---|
| `/health` | **Có** | Path trùng khớp |
| `/health?verbose=1` | **Có** | Query string không tham gia chọn `location` |
| `/health?verbose=0&x=1` | **Có** | Path vẫn là `/health` |
| `/health/` | **Không** | Thừa một dấu `/` cuối |
| `/healthz` | **Không** | Path dài hơn |
| `/api/health` | **Không** | Path khác |
| `/HEALTH` | **Thông thường không trên Linux** | Chữ hoa/chữ thường khác nhau |
| `/` | **Không** | Path là root |

### 2.1. Query string không tham gia location matching

Trong `/health?verbose=1`:

- `/health` là URI path, dùng để chọn `location`.
- `verbose=1` là query string, có thể được truy cập qua biến như `$args` hoặc `$arg_verbose` nhưng không làm đổi kết quả khớp path.

```nginx
location = /health {
    default_type text/plain;
    return 200 "path=/health args=$args\n";
}
```

Hai request `/health` và `/health?verbose=1` đều chạy cùng block, nhưng giá trị `$args` khác nhau.

Phần fragment của URL, ví dụ `#section1` trong trình duyệt, thông thường không được gửi qua HTTP request đến Nginx, nên cũng không tham gia khớp `location`.

### 2.2. URI được chuẩn hóa trước khi đối chiếu

Theo mô hình HTTP location matching của Nginx, việc so khớp dựa trên URI đã **chuẩn hóa**, gồm xử lý mã hóa phần trăm (`%XX`), giải quyết thành phần `.` và `..`, và có thể gộp nhiều dấu `/` liên tiếp khi `merge_slashes` được bật (mặc định).

Vì vậy, không nên nhìn chuỗi path thô trong một dòng log rồi kết luận chắc chắn nó phải đi vào một `location` khác: path sau chuẩn hóa có thể khác chuỗi client gửi ban đầu.

Ví dụ khái niệm:

```text
Raw request-target: /a/../health
Normalized URI:    /health
Location candidate: location = /health
```

Trong một hệ thống cụ thể, hành vi còn phụ thuộc request-target hợp lệ và các directive biến đổi URI. Các lớp bảo mật, ứng dụng backend và CDN có thể chuẩn hóa path khác nhau; khi kiểm tra access control theo đường dẫn, cần kiểm thử cả các biến thể mã hóa.

Đừng tự tắt `merge_slashes` để “sửa” routing nếu chưa hiểu ảnh hưởng đến URI và các quy tắc kiểm soát truy cập.

### 2.3. Chữ hoa/chữ thường

Trong triển khai Linux phổ biến:

- `location = /health` khớp `/health`.
- `location = /health` không khớp `/Health` hoặc `/HEALTH`.

Một số nền tảng có file system không phân biệt hoa/thường có khác biệt trong cách Nginx so khớp chuỗi prefix, nên khi yêu cầu tính chính xác tuyệt đối trên nhiều nền tảng, hãy xác minh behavior trong môi trường chạy. Modifier `~*` được dùng cho **regular expression không phân biệt hoa/thường**, nhưng đó là một kiểu `location` khác và không có ưu tiên như exact match.

## 3. Thứ tự ưu tiên: vì sao `=` thắng prefix và regex?

Nginx chọn location cho request bằng quy tắc ưu tiên. Với một cấu hình chỉ có các `location` **cùng cấp trong một HTTP `server`**, có thể hiểu theo thứ tự:

1. Kiểm tra `location = path`. **Nếu path trùng tuyệt đối, dừng tìm kiếm.**
2. Nếu chưa có exact match, tìm **prefix dài nhất** trong các location kiểu prefix.
3. Nếu prefix dài nhất có `^~`, không thử regular expression ở cấp tìm kiếm này.
4. Nếu không, thử các location regex (`~`, `~*`) theo thứ tự khai báo; chọn **regex đầu tiên khớp**.
5. Nếu không regex nào khớp, dùng **prefix dài nhất** tìm được.

```mermaid
flowchart TD
    S["URI path đã chuẩn hóa"] --> E{"Có location = trùng tuyệt đối?"}
    E -->|Có| EX["Chọn exact location; dừng tìm kiếm"]
    E -->|Không| P["Ghi nhớ prefix khớp dài nhất"]
    P --> Q{"Prefix dài nhất có ^~?"}
    Q -->|Có| PX["Chọn prefix đó"]
    Q -->|Không| R{"Regex nào khớp theo thứ tự khai báo?"}
    R -->|Có| RX["Chọn regex đầu tiên khớp"]
    R -->|Không| PL["Chọn prefix dài nhất"]
```

Các quy tắc với **nested location** có thêm chi tiết về cách duyệt và đánh giá regex theo cấp; sơ đồ trên minh họa các block location cùng cấp để xây dựng trực giác nền tảng. Trong mọi trường hợp, exact match phù hợp ở cấp đang xét được ưu tiên rất cao.

### 3.1. Ví dụ đối chiếu trực tiếp

```nginx
server {
    listen 8080;

    location = /assets/logo.svg {
        return 200 "EXACT\n";
    }

    location ^~ /assets/ {
        return 200 "PREFIX CARET\n";
    }

    location ~ \.svg$ {
        return 200 "REGEX\n";
    }

    location / {
        return 200 "FALLBACK\n";
    }
}
```

Kết quả dự kiến:

| Request path | Response | Vì sao |
|---|---|---|
| `/assets/logo.svg` | `EXACT` | `=` trùng tuyệt đối; regex và `^~` không được thử thêm |
| `/assets/logo.svg?size=2` | `EXACT` | Query string không đổi path được so khớp |
| `/assets/icon.svg` | `PREFIX CARET` | Prefix `^~ /assets/` thắng regex `\.svg$` |
| `/other/icon.svg` | `REGEX` | Không thuộc `/assets/`, regex `\.svg$` khớp |
| `/assets/logo.svg/` | `PREFIX CARET` | Thừa `/` nên không còn exact; vẫn thuộc prefix `/assets/` |
| `/about` | `FALLBACK` | Chỉ prefix chung `/` khớp |

**Thứ tự khai báo trong file không khiến regex đánh bại exact match.** Kể cả viết `location ~ \.svg$` trước `location = /assets/logo.svg`, exact location vẫn được chọn cho `/assets/logo.svg`.

### 3.2. Bảng phân biệt các dạng location

| Khai báo | Kiểu khớp | Đặc điểm |
|---|---|---|
| `location = /api/ping` | Chính xác | Chỉ path tương ứng; tìm thấy là dừng |
| `location /api/` | Prefix | Khớp `/api/` và các path bắt đầu bằng `/api/` |
| `location ^~ /api/` | Prefix có ưu tiên | Với prefix dài nhất này, bỏ qua kiểm tra regex trong cấp xét đó |
| `location ~ \.php$` | Regex phân biệt hoa/thường | Có thể khớp những path kết thúc bằng `.php` |
| `location ~* \.(png|jpg)$` | Regex không phân biệt hoa/thường | Có thể khớp đuôi `.PNG` hoặc `.jpg` |
| `location /` | Prefix chung | Fallback cho nhiều URI khi không có luật ưu tiên hơn |

Cẩn thận: `location /status` là **prefix**, nên có thể khớp cả `/status-old`. Nếu muốn endpoint duy nhất `/status`, `location = /status` diễn đạt ý định chính xác hơn.

## 4. Tình huống thực hành 1: endpoint health check độc lập backend

Một reverse proxy phục vụ API đôi khi cần endpoint kiểm tra **Nginx đang nhận HTTP request** mà không phải chờ backend. Dùng exact location:

```nginx
worker_processes auto;

events {
    worker_connections 1024;
}

http {
    upstream api_backend {
        server 127.0.0.1:9001;
        server 127.0.0.1:9002;
    }

    server {
        listen 8080;
        server_name app.example.test;

        location = /health {
            default_type text/plain;
            return 200 "nginx ok\n";
        }

        location /api/ {
            proxy_set_header Host $host;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_pass http://api_backend;
        }

        location / {
            return 404 "not found\n";
        }
    }
}
```

Các yếu tố quan trọng:

- `/health` khớp chính xác và trả kết quả trực tiếp từ Nginx.
- `/api/users` thuộc prefix `/api/` và được proxy đến nhóm `api_backend`.
- `/healthz` hoặc `/health/` không dùng endpoint health mà đi vào fallback trong ví dụ.
- Vì response `/health` không gọi upstream, nó chỉ thể hiện **sức khỏe điểm HTTP ở Nginx**, chưa phải bằng chứng rằng hai backend đang sẵn sàng.

Nếu load balancer cần kiểm tra cả backend, hãy thiết kế một endpoint readiness riêng phù hợp với ngữ nghĩa hệ thống. Đừng coi HTTP 200 từ Nginx là bảo đảm toàn bộ ứng dụng hoạt động.

### 4.1. Ma trận kiểm thử

Khi Nginx đã nạp đúng cấu hình và backend chạy trên các cổng nêu trên, thử:

```bash
# Gửi đúng Host nếu không sửa DNS.
curl -i -H 'Host: app.example.test' http://127.0.0.1:8080/health
curl -i -H 'Host: app.example.test' 'http://127.0.0.1:8080/health?verbose=1'

# Hai path này không khớp exact health:
curl -i -H 'Host: app.example.test' http://127.0.0.1:8080/health/
curl -i -H 'Host: app.example.test' http://127.0.0.1:8080/healthz
```

Kết quả dự kiến của bốn request lần lượt là: **200**, **200**, **404**, **404**, với giả thiết không có server khác cùng `listen` can thiệp và block fallback như ví dụ.

**Lưu ý:** `curl -H 'Host: ...'` chọn tên virtual host cho request HTTP gửi đến IP `127.0.0.1`; nó không xác minh DNS thực tế. Với HTTPS, còn phải quan tâm SNI và chứng chỉ TLS.

## 5. Tình huống thực hành 2: đặc cách một request trong nhóm API

Giả sử API có nhiều route sau `/api/`, nhưng `/api/ping` cần đưa đến backend kiểm tra chuyên biệt hoặc trả trực tiếp.

```nginx
http {
    upstream api_backend {
        server 127.0.0.1:9000;
    }

    server {
        listen 8080;

        location = /api/ping {
            proxy_set_header Host $host;
            proxy_pass http://api_backend;
        }

        location /api/ {
            proxy_set_header Host $host;
            proxy_set_header X-Request-Source nginx-api;
            proxy_pass http://api_backend;
        }
    }
}
```

Hai block cùng có `proxy_pass` nhưng header không giống nhau:

- `/api/ping` vào **exact location**, nơi không có `X-Request-Source` trong ví dụ.
- `/api/ping/` hoặc `/api/orders` vào **prefix location** `/api/`.
- `/api/ping?check=1` vẫn vào exact location.

Đây cũng là ví dụ về **phạm vi cấu hình**: directive được viết bên trong một location chỉ áp dụng trong location đó và các context con tương ứng theo quy tắc của directive, không tự động “tràn” sang location ngang hàng.

### 5.1. Đặc biệt lưu ý dấu `/` của `proxy_pass`

`location =` quyết định **request nào được xử lý ở đâu**. Sau đó, cú pháp `proxy_pass` lại quyết định **URI chuyển cho backend**.

Ví dụ prefix location:

```nginx
location /api/ {
    proxy_pass http://api_backend/;
}
```

Trong trường hợp đơn giản chưa rewrite URI, Nginx thay phần prefix đã khớp `/api/` bằng `/`. Request `/api/users` thường được chuyển đến backend thành path `/users`.

Nếu viết:

```nginx
location /api/ {
    proxy_pass http://api_backend;
}
```

thì `proxy_pass` không mang URI phía sau hostname, nên trong trường hợp đơn giản, backend nhận path gốc `/api/users`.

Đối với exact location:

```nginx
location = /api/ping {
    proxy_pass http://api_backend/ping;
}
```

request `/api/ping` được chuyển đến URI `/ping` bên upstream trong trường hợp này.

Quy tắc thay thế URI khi dùng `proxy_pass` có các tình huống đặc biệt với rewrite, biến và named/regex location; hãy kiểm tra chúng riêng. Dấu `/` cuối trên `proxy_pass` **không làm exact location khớp thêm những request khác**.

## 6. Dấu gạch chéo cuối: `/api` và `/api/` là hai path khác nhau

Đối với exact location:

```nginx
location = /api {
    return 301 /api/;
}

location /api/ {
    proxy_pass http://127.0.0.1:9000/;
}
```

Hành vi:

| Request | Block được chọn | Kết quả dự kiến |
|---|---|---|
| `/api` | `location = /api` | Trả redirect HTTP 301 đến `/api/` |
| `/api/` | `location /api/` | Proxy đến upstream |
| `/api/users` | `location /api/` | Proxy đến upstream |
| `/api-old` | Không thuộc hai block trên | Dùng location khác hoặc xử lý fallback |

Với prefix location kết thúc bằng `/` và có một số directive chuyển tiếp như `proxy_pass`, Nginx có thể tự trả **301** cho path tương ứng bị thiếu dấu `/` cuối. Tuy nhiên, sử dụng `location = /api` để định nghĩa hành vi mong muốn một cách tường minh sẽ giúp người đọc cấu hình biết ngay chuyện gì xảy ra.

Nếu API thực sự muốn `/api` và `/api/` có hành vi riêng, có thể đặt một block exact cho `/api` và một block exact khác cho `/api/`:

```nginx
location = /api {
    return 200 "API root without slash\n";
}

location = /api/ {
    return 200 "API root with slash\n";
}
```

Đừng tự cho rằng hai path này tương đương chỉ vì trình duyệt hoặc framework ở tầng trên có thể tự redirect hay chuẩn hóa một trong hai.

## 7. Tình huống thực hành 3: file tĩnh có tên cố định

Một số file ở root website có thể được xử lý bằng exact location để đặt chính sách riêng.

### 7.1. `/robots.txt`

```nginx
server {
    listen 8080;
    server_name static.example.test;

    location = /robots.txt {
        default_type text/plain;
        return 200 "User-agent: *\nDisallow: /private/\n";
    }

    location / {
        root /srv/site;
        try_files $uri $uri/ =404;
    }
}
```

`/robots.txt` nhận nội dung cố định, còn các URI khác được xử lý qua file system. Request `/robots.txt?ref=1` vẫn vào exact location vì query không thuộc đường dẫn so khớp.

### 7.2. `/favicon.ico`

```nginx
server {
    listen 8080;
    server_name static.example.test;

    root /srv/site/public;

    location = /favicon.ico {
        access_log off;
        log_not_found off;
    }

    location / {
        try_files $uri $uri/ =404;
    }
}
```

Trong ngữ cảnh này, Nginx tìm file `/srv/site/public/favicon.ico` theo cơ chế `root` đang áp dụng. Cấu hình có thể giảm log truy cập và log lỗi file không tồn tại riêng cho favicon. File thực tế vẫn phải tồn tại và có quyền đọc phù hợp để nhận response thành công.

Đây là **đặc cách một URI**. Nó không phải “bật cache cho toàn bộ ảnh”. Muốn cấu hình thời hạn cache, còn phải xét `expires`, `Cache-Control`, proxy cache hoặc cơ chế phân phối nội dung tương ứng.

## 8. Tình huống thực hành 4: endpoint chỉ được truy cập từ nơi cho phép

Với `/metrics` dùng để thu thập thống kê, có thể giới hạn client theo IP:

```nginx
server {
    listen 8080;
    server_name app.example.test;

    location = /metrics {
        allow 127.0.0.1;
        allow ::1;
        deny all;

        stub_status;
        access_log off;
    }

    location / {
        proxy_pass http://127.0.0.1:9000;
    }
}
```

Ví dụ giả định Nginx được build với **`ngx_http_stub_status_module`**. Nó giới hạn truy cập `/metrics` cho IPv4/IPv6 loopback, còn request khác chuyển đến backend.

Hai điểm cần nắm:

1. **Exact location** xác định đúng đường dẫn chịu chính sách `allow`/`deny` này. Nếu viết `location /metrics` thay thế, các URI như `/metrics-old` cũng có thể lọt vào prefix đó.
2. **Địa chỉ client Nginx thấy** có thể là IP của reverse proxy hoặc load balancer phía trước. Nếu đặt Nginx sau proxy tin cậy, cần cấu hình xử lý địa chỉ client thực tế cho phù hợp với mô hình tin cậy, tránh dựa vào header do client tùy ý gửi.

`/metrics?format=json` cũng sẽ vào exact location `/metrics`; bản thân query parameter không tạo ra một context truy cập khác.

Nếu có yêu cầu bảo vệ mạnh hơn như authentication, TLS/mTLS hoặc network policy, triển khai các lớp đó tùy môi trường. Exact matching giúp **giới hạn phạm vi route**, không thay thế cơ chế xác thực.

## 9. Khi nào `location =` không đủ?

### 9.1. Exact match không phải so khớp cả nhóm URI

Nếu muốn mọi đường dẫn dưới `/api/`, hãy dùng prefix:

```nginx
location /api/ {
    proxy_pass http://127.0.0.1:9000;
}
```

Nếu muốn mọi tên file `.jpg`/`.png` theo một mẫu, có thể dùng regex:

```nginx
location ~* \.(jpg|png)$ {
    root /srv/site;
}
```

Nếu muốn riêng `/logo.png` luôn được xử lý trực tiếp và không bị regex chọn, dùng exact location:

```nginx
location = /logo.png {
    root /srv/site;
}
```

Các kiểu này phục vụ **các loại yêu cầu khác nhau**. Không nên nhân bản hàng trăm exact location cho những URI có thể gom an toàn bằng prefix hoặc quy tắc khác.

### 9.2. Exact match không kiểm tra HTTP method

Cấu hình:

```nginx
location = /health {
    return 200 "ok\n";
}
```

xét **URI**, không tự giới hạn chỉ `GET`. Khi cần giới hạn method, phải dùng cơ chế phù hợp; hãy chú ý rằng `return` trả response trước khi request được chuyển đến backend.

Một ví dụ kiểm soát tường minh:

```nginx
location = /health {
    if ($request_method !~ ^(GET|HEAD)$) {
        return 405;
    }

    default_type text/plain;
    return 200 "ok\n";
}
```

Đây là một cách dùng `if` với `return` trong location cho điều kiện đơn giản. Không nên suy rộng rằng mọi directive đều an toàn/hợp lệ khi đặt trong `if`.

### 9.3. Exact match ban đầu không bảo đảm handler cuối cùng

Một request ban đầu chọn `location = /` nhưng sau đó có thể trải qua **internal redirect** do `index`, `try_files`, `rewrite ... last` hoặc `error_page`. Khi URI nội bộ thay đổi, Nginx có thể tìm `location` lần nữa.

Ví dụ:

```nginx
server {
    listen 8080;
    root /srv/site;

    location = / {
        index index.html;
    }

    location = /index.html {
        add_header X-Route exact-index always;
    }
}
```

Nếu file `/srv/site/index.html` tồn tại, cơ chế `index` có thể chuyển xử lý nội bộ từ URI `/` sang `/index.html`; sau đó Nginx chọn location mới cho path `/index.html`. Chỉ nhìn location đầu tiên không đủ để kết luận toàn bộ chuỗi xử lý.

Tương tự:

```nginx
location = /legacy {
    rewrite ^ /new-route last;
}

location = /new-route {
    return 200 "new route\n";
}
```

Request `/legacy` khớp exact location ban đầu, nhưng `rewrite ... last` tạo URI mới và yêu cầu chọn location tiếp. Không nhầm với `rewrite ... break`, có cách tiếp tục xử lý khác.

### 9.4. Exact location không quyết định virtual host

Hai HTTP `server` khác nhau hoàn toàn có thể cùng khai báo:

```nginx
server {
    listen 8080;
    server_name a.example.test;

    location = /health {
        return 200 "A\n";
    }
}

server {
    listen 8080;
    server_name b.example.test;

    location = /health {
        return 200 "B\n";
    }
}
```

Với cùng IP/port, Nginx chọn virtual host phù hợp trước, rồi mới chọn `location` bên trong server đó. Header `Host` hoặc cơ chế chọn host trong HTTPS có thể làm kết quả khác nhau dù path giống hệt.

### 9.5. Exact location không phân biệt query để tạo cache key

Nếu `/items?id=1` và `/items?id=2` đi vào cùng `location = /items`, điều đó **không có nghĩa chúng luôn dùng chung cache entry**. Cách xác định cache key nằm ở cấu hình cache, ví dụ `proxy_cache_key`, và mặc định thường có tính đến URI request cùng các thành phần liên quan. Route matching và cache key là hai khái niệm độc lập.

## 10. Bài lab tự chứa: nhìn thấy thứ tự khớp

Để tự quan sát, dùng một file cấu hình Nginx phục vụ cổng 8080. Các block `location` trả nội dung phân biệt để không cần backend. Ví dụ:

```nginx
worker_processes 1;

events {
    worker_connections 1024;
}

http {
    server {
        listen 127.0.0.1:8080;
        server_name localhost;

        default_type text/plain;

        location = /api/ping {
            return 200 "EXACT\n";
        }

        location ^~ /api/ {
            return 200 "PREFIX_CARET\n";
        }

        location ~ \.ping$ {
            return 200 "REGEX\n";
        }

        location / {
            return 200 "FALLBACK\n";
        }
    }
}
```

**Điều kiện:** cổng 8080 chưa bị tiến trình khác chiếm. Đây là cấu hình hoàn chỉnh dạng file riêng, không phải fragment được nhúng vào `http` đã có sẵn.

Nếu cấu hình được lưu tại `/đường-dẫn-tuyệt-đối/nginx-lab.conf` (thay bằng đường dẫn thật), có thể kiểm tra cú pháp bằng:

```bash
nginx -t -c /duong-dan-that/nginx-lab.conf
```

`nginx -t` chỉ kiểm tra cấu hình, **không khởi chạy** Nginx thử nghiệm. Để thực thi các lệnh `curl` bên dưới, bạn cần khởi động một instance Nginx với file này hoặc nạp nó vào instance thử nghiệm đang dùng. Tránh khởi động thêm instance tranh cùng cổng.

Sau khi Nginx đã thực sự nạp cấu hình, thử:

```bash
curl -sS http://127.0.0.1:8080/api/ping
curl -sS 'http://127.0.0.1:8080/api/ping?check=1'
curl -sS http://127.0.0.1:8080/api/ping/
curl -sS http://127.0.0.1:8080/other.ping
curl -sS http://127.0.0.1:8080/about
```

| Lệnh thử (path) | Output dự kiến | Giải thích |
|---|---|---|
| `/api/ping` | `EXACT` | Trùng hoàn toàn |
| `/api/ping?check=1` | `EXACT` | Query không ảnh hưởng location matching |
| `/api/ping/` | `PREFIX_CARET` | Không exact; thuộc prefix `/api/` |
| `/other.ping` | `REGEX` | Regex `\.ping$` khớp |
| `/about` | `FALLBACK` | Chỉ prefix `/` khớp |

**Thử thêm:** đổi vị trí các block `location` (không đổi nội dung), kiểm tra lại rồi thử `/api/ping`. Kết quả vẫn là `EXACT` vì thứ tự file không thắng ưu tiên của `=`.

Có thể thêm `location = /api/ping/ { return 200 "EXACT_SLASH\n"; }` để xem `/api/ping/` được đặc cách thành một URI riêng. Đừng giữ hai block exact cùng path trong cùng HTTP server.

## 11. Cách kiểm tra và chẩn đoán lỗi khi deploy

### 11.1. Kiểm tra cú pháp trước khi áp dụng

```bash
nginx -v 2>&1
nginx -t
nginx -T
```

- `nginx -v` xác định binary/version được gọi.
- `nginx -t` kiểm tra cú pháp và các tài nguyên cần mở.
- `nginx -T` kiểm tra và in cấu hình được nạp từ file chính và các file `include`, giúp tìm trùng location, file sai chỗ hoặc route bất ngờ.

`nginx -T` có thể in dữ liệu cấu hình nhạy cảm. Khi chia sẻ để chẩn đoán, nên rà soát/che thông tin cần bảo vệ.

Khi thật sự muốn áp dụng thay đổi và `nginx -t` thành công, dùng phương thức reload phù hợp với dịch vụ:

```bash
nginx -s reload
```

Nếu service dùng `-c` hoặc `-p`, cần kiểm tra/reload đúng instance và tham số; đừng mặc định binary trong `PATH` là binary Nginx đang phục vụ.

### 11.2. Ma trận triệu chứng và nguyên nhân

| Triệu chứng | Khả năng cần kiểm tra |
|---|---|
| `/health` hoạt động nhưng `/health/` trả 404 | Hợp lý nếu chỉ có `location = /health` |
| `/health?x=1` chạy cùng handler với `/health` | Hợp lý vì query không tham gia location matching |
| `/api/ping` đi vào handler regex `\.ping$` | Exact block không tồn tại trong **server đang được chọn**, hoặc URI bị rewrite, hoặc cấu hình thực tế chưa được nạp |
| `/api/ping/` đi vào prefix `/api/` | Hợp lý: extra slash khiến không exact |
| Error log báo `duplicate location` | Có thể khai báo hai exact location trùng nhau trong cùng cấp/server hoặc include hai lần |
| Error log báo `"location" directive is not allowed here` | Đặt block `location` sai context, ví dụ ngoài HTTP `server` |
| `/health` trả 200 nhưng backend API lỗi 502/504 | Endpoint Nginx trả trực tiếp, chưa kiểm tra sức khỏe upstream |
| Một hostname khác cho kết quả khác dù path giống nhau | Kiểm tra `listen`/`server_name`/default server và SNI khi HTTPS |
| Path tưởng khác vẫn khớp | Kiểm tra URI chuẩn hóa, percent-encoding, `merge_slashes`, rewrite/internal redirect |
| Header/cache/access policy không áp dụng như dự kiến | Kiểm tra chính xác location đang xử lý và quy tắc kế thừa các directive |

### 11.3. Ghi log để quan sát routing

Trong môi trường thử nghiệm, có thể log cả raw request-target và URI Nginx đang xử lý:

```nginx
http {
    log_format route_debug
        '$remote_addr "$request" request_uri="$request_uri" '
        'uri="$uri" status=$status';

    server {
        listen 8080;
        access_log /var/log/nginx/route-debug.log route_debug;

        location = /health {
            return 200 "ok\n";
        }

        location / {
            return 404 "fallback\n";
        }
    }
}
```

`$request_uri` thường thể hiện request URI gốc có query string; `$uri` phản ánh URI đã chuẩn hóa hiện tại và có thể thay đổi sau internal redirect. So sánh hai biến giúp giải thích tình huống request ban đầu và location được chọn không giống suy đoán từ URL thô.

Các đường dẫn log phải có quyền ghi đúng. Trong production, cần cân nhắc dữ liệu nhạy cảm có thể nằm trong query string, dung lượng log và khả năng lưu giữ thông tin.

### 11.4. Không dùng exact match như một giải pháp bảo mật duy nhất

Trong reverse proxy, một endpoint nhạy cảm có thể bị lộ nếu policy chỉ áp dụng vào `location = /admin` nhưng các đường dẫn `/admin/` hoặc `/admin/settings` lại bị proxy qua block `location /` mà không được bảo vệ.

Ví dụ sai về **ý định bảo vệ cả nhóm URI**:

```nginx
location = /admin {
    deny all;
}

location / {
    proxy_pass http://127.0.0.1:9000;
}
```

Cấu hình này cấm chính xác `/admin` nhưng không tự cấm `/admin/` hoặc `/admin/settings`. Nếu muốn chặn hoặc yêu cầu xác thực **cả khu vực**, hãy thiết kế policy trên prefix phù hợp, bao gồm các trường hợp thiếu dấu slash.

Việc match location, xác thực/ủy quyền của backend, kiểm soát truy cập ở proxy và chuẩn hóa URI phía backend phải được phối hợp. Không nên dựa vào một exact route để bảo vệ toàn bộ cây tài nguyên.

## 12. Tự kiểm tra kiến thức

**Câu 1.** Với `location = /ready`, request `/ready?detail=1` có khớp không?  
**Đáp án:** Có, vì query string không tham gia lựa chọn `location`.

**Câu 2.** Vì sao `/ready/` không vào `location = /ready`?  
**Đáp án:** Dấu `/` cuối là một phần của path; hai path khác nhau.

**Câu 3.** Trong cùng một HTTP server có `location = /img/logo.png`, `location ^~ /img/` và `location ~ \.png$`, request `/img/logo.png` vào đâu?  
**Đáp án:** Exact location; việc tìm kiếm dừng ngay.

**Câu 4.** `location = /health` trả 200 khi backend API ngừng hoạt động. Có mâu thuẫn không?  
**Đáp án:** Không. Nếu exact location trả response trực tiếp từ Nginx, nó không cần kết nối backend. Đó là một HTTP liveness endpoint của proxy, chưa phải readiness của ứng dụng.

**Câu 5.** Có thể dùng `location = /admin` để bảo vệ tự động mọi URI `/admin/...` không?  
**Đáp án:** Không. Exact location chỉ bao phủ path phù hợp; các path con cần rule hoặc policy riêng.

**Câu 6.** Request ban đầu khớp `location = /`, nhưng sau đó log ghi `$uri` là `/index.html`. Có nhất thiết là lỗi route không?  
**Đáp án:** Không. `index` hoặc một internal redirect có thể thay đổi URI và kích hoạt tìm kiếm `location` mới.

**Câu 7.** Tại sao đổi vị trí block regex và exact trong file thường không thay kết quả cho exact path?  
**Đáp án:** Vì exact match có ưu tiên cao nhất theo thuật toán chọn location tại cấp đang xét.

## 13. Tổng kết

`location = /path` là công cụ xác định **một path HTTP riêng biệt**, rất phù hợp cho endpoint health, favicon, robots, metrics hoặc API route đặc biệt. Khi có exact match, Nginx ưu tiên location này trước prefix và regex. Việc so khớp dựa trên URI path đã chuẩn hóa; **query string không tham gia**, nhưng dấu `/` cuối, chữ hoa/thường và internal redirect có thể làm kết quả khác dự đoán.

Trong thực hành web server và reverse proxy, hãy kết hợp exact location với `server_name`/`listen` đúng, prefix routing thích hợp, cấu hình upstream/TLS và chính sách truy cập đầy đủ. Kiểm tra bằng `nginx -t`, `curl` cùng access/error log để xác nhận từng request thực sự đi vào handler mong muốn.

## Tài liệu tham khảo

- [NGINX — ngx_http_core_module: location](https://nginx.org/en/docs/http/ngx_http_core_module.html#location)
- [NGINX — How nginx processes a request](https://nginx.org/en/docs/http/request_processing.html)
- [NGINX — ngx_http_proxy_module: proxy_pass](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_pass)
- [NGINX — Variables: `$request_uri` và `$uri`](https://nginx.org/en/docs/http/ngx_http_core_module.html#variables)
