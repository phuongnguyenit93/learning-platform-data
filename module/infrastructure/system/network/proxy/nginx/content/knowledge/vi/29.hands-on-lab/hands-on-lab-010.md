# Xây dựng proxy cache có loại trừ nội dung cá nhân

Trong lab này, bạn dựng một Nginx reverse proxy trước backend HTTP, bật cache cho nội dung công khai và loại trừ những request có thể mang dữ liệu riêng tư. Bạn sẽ quan sát trực tiếp cache MISS/HIT, kiểm tra query string tạo cache key khác nhau, rồi gửi request của hai người dùng giả lập để xác nhận response cá nhân luôn được lấy từ backend.

Bài học thuộc chương **Bài thực hành** của module **NETWORK_PROXY_NGINX**. Lab dùng Docker Compose, Nginx và một backend Node.js nhỏ chỉ dựa vào thư viện HTTP tích hợp sẵn. Các hostname, cookie và user marker đều là dữ liệu giả lập trên máy local.

Sau khi hoàn thành, bạn có thể:
- Dựng Nginx và backend bằng Docker Compose.
- Tạo cache zone và cache key có scheme, method, host và URI/query.
- Phân biệt MISS, HIT và BYPASS qua response header.
- Bỏ qua cache lookup và ngăn lưu response khi request có Authorization, session cookie hoặc identity marker.
- Loại trừ endpoint cá nhân theo URI.
- Ngăn cache response có Set-Cookie và tắt cache hoàn toàn cho endpoint đăng nhập.
- Chứng minh hai người dùng không nhận nhầm dữ liệu của nhau.
- Kiểm tra cấu hình, đọc log, xử lý lỗi và dọn lab.

## 1. Kiến trúc và nguyên tắc

### 1.1. Luồng request

~~~text
curl / browser
      |
      | http://localhost:8080
      v
+---------------------------+
| Nginx reverse proxy       |
| - public cache zone       |
| - cache key               |
| - bypass/no-cache rules   |
| - cache status header     |
+---------------------------+
      |
      | Docker network: app:8080
      v
+---------------------------+
| Node.js test backend      |
| /catalog                  |
| /api/status               |
| /api/me                   |
| /auth/login               |
+---------------------------+
~~~

Nginx nhận request ở port local 8080 và chuyển tiếp tới backend trong mạng Docker. Cache được lưu trong named volume để tồn tại qua lần restart container. Backend có bộ đếm đơn giản để response cho biết số lần route đã được gọi; nhờ đó, bạn có thể nhìn thấy cache HIT không làm backend xử lý lại request.

### 1.2. Quy tắc cache của lab

| Request | Chính sách | Kết quả cần thấy |
|---|---|---|
| `/catalog` | Cache public trong 30 giây | MISS đầu tiên, HIT lần sau |
| `/api/status` | Cache public trong 10 giây | MISS rồi HIT |
| `/api/me` | Luôn bypass lookup và không lưu | BYPASS cho mọi user |
| Request có Authorization | Bypass lookup và không lưu | BYPASS |
| Request có `session` cookie | Bypass lookup và không lưu | BYPASS |
| Request có `X-Test-User` | Bypass lookup và không lưu | BYPASS |
| Response upstream có Set-Cookie | Không lưu response | Không tạo cache entry |
| `/auth/login` | Tắt cache hoàn toàn | `X-Cache-Status: OFF` |

`proxy_cache_bypass` quyết định request có được đọc object từ cache hay không. `proxy_no_cache` quyết định response upstream có được lưu hay không. Với dữ liệu cá nhân, thường cần cả hai: chỉ dùng `proxy_no_cache` có thể vẫn đọc một object đã cache; chỉ dùng `proxy_cache_bypass` có thể vẫn lưu response riêng tư vừa lấy từ backend.

Endpoint phát hành session cookie được đặt ở location riêng với `proxy_cache off`. Điều này cũng tránh đọc một cache object cũ trước khi Nginx biết backend sẽ trả Set-Cookie. Điều kiện `$upstream_http_set_cookie` trong `proxy_no_cache` là lớp bảo vệ bổ sung sau khi upstream response đã tới.

### 1.3. Ranh giới bảo mật của bài lab

`X-Test-User` và cookie `session` trong lab chỉ là marker để quan sát cache behavior. Chúng không xác thực người dùng và không chứng minh một session là hợp lệ. Trong ứng dụng thật, backend hoặc auth service phải xác minh token/session trước khi cấp quyền.

Không cache response cá nhân theo một cache key công khai. Nếu nghiệp vụ cần cache response đã xác thực, phải có thiết kế riêng cho identity, tenant, quyền truy cập, logout/revocation, invalidation và thời hạn lưu. Bài này chọn chính sách an toàn, dễ kiểm chứng: request cá nhân bỏ qua cache lookup và không lưu response.

## 2. Chuẩn bị môi trường lab

### 2.1. Yêu cầu

- Docker Engine/Desktop đang chạy.
- Docker Compose v2 (`docker compose`).
- Terminal PowerShell, Windows Terminal, Bash hoặc shell tương đương.
- Port local `8080` chưa được ứng dụng khác sử dụng.
- Có thể tải các image `nginx:1.27-alpine` và `node:22-alpine`.

Kiểm tra:

~~~bash
docker version
docker compose version
~~~

Nếu dùng PowerShell, gọi `curl.exe` để dùng chương trình curl thay vì alias `curl` của PowerShell. Các lệnh `docker compose` dùng giống nhau trên Windows, macOS và Linux.

### 2.2. Tạo cấu trúc thư mục

Tạo thư mục lab, ví dụ `nginx-cache-lab`, với cấu trúc:

~~~text
nginx-cache-lab/
├── compose.yaml
├── nginx.conf
└── app/
    └── server.js
~~~

Bạn sẽ tạo ba file theo đúng thứ tự ở các phần sau. Không cần cài Nginx hoặc Node.js trực tiếp trên máy host; các chương trình chạy trong container.

### 2.3. Quy ước địa chỉ

- Client gọi Nginx tại `http://localhost:8080`.
- Nginx gọi backend qua tên service Docker `app:8080`.
- Cache nằm tại `/var/cache/nginx` trong container Nginx và được gắn với named volume `nginx-cache`.
- Các response counter chỉ phục vụ kiểm thử, có thể reset khi container backend được tạo lại.

Nếu port 8080 đang bận, đổi port bên trái trong mapping Compose, ví dụ `8081:80`, rồi thay URL test tương ứng.

## 3. Tạo backend Node.js cho lab

Tạo file `app/server.js` với nội dung sau. Backend dùng module `node:http` có sẵn, không cần package bổ sung:

~~~javascript
'use strict';

const http = require('node:http');

let catalogHits = 0;
let statusHits = 0;
let personalHits = 0;
let cookieHits = 0;
let loginHits = 0;

const server = http.createServer((req, res) => {
  const path = new URL(req.url, 'http://localhost').pathname;
  res.setHeader('Content-Type', 'text/plain; charset=utf-8');

  if (path === '/catalog') {
    catalogHits += 1;
    res.setHeader('Cache-Control', 'public, max-age=30');
    res.end('catalog=public\nbackend_hits=' + catalogHits + '\n');
    return;
  }

  if (path === '/api/status') {
    statusHits += 1;
    res.setHeader('Cache-Control', 'public, max-age=10');
    res.end('api_status=ok\nbackend_hits=' + statusHits + '\n');
    return;
  }

  if (path === '/api/me') {
    personalHits += 1;
    res.setHeader('Cache-Control', 'private, no-store');
    res.end(
      'personal_endpoint=true\n' +
      'user=' + (req.headers['x-test-user'] || 'anonymous') + '\n' +
      'cookie=' + (req.headers.cookie || '(none)') + '\n' +
      'backend_hits=' + personalHits + '\n'
    );
    return;
  }

  if (path === '/api/issue-cookie') {
    cookieHits += 1;
    res.setHeader('Set-Cookie', 'session=issued-by-api; HttpOnly; SameSite=Lax; Path=/');
    res.setHeader('Cache-Control', 'public, max-age=30');
    res.end('api_cookie_response\nbackend_hits=' + cookieHits + '\n');
    return;
  }

  if (path === '/auth/login') {
    loginHits += 1;
    res.setHeader('Set-Cookie', 'session=lab-session; HttpOnly; SameSite=Lax; Path=/');
    res.end('login_endpoint; session cookie issued\nbackend_hits=' + loginHits + '\n');
    return;
  }

  res.statusCode = 404;
  res.end('not_found\n');
});

server.listen(8080, '0.0.0.0', () => {
  console.log('lab backend listening on :8080');
});
~~~

Các counter tăng khi backend thực sự xử lý request. Nếu response cache HIT, số `backend_hits` trong body giữ nguyên. Route `/api/me` trả marker user/cookie và chỉ để minh họa cách ly dữ liệu; route không xác thực marker này. Route `/api/issue-cookie` cố ý trả Set-Cookie để bạn kiểm tra `proxy_no_cache`.

## 4. Tạo Docker Compose

Tạo file `compose.yaml` tại thư mục gốc:

~~~yaml
services:
  nginx:
    image: nginx:1.27-alpine
    ports:
      - "8080:80"
    volumes:
      - ./nginx.conf:/etc/nginx/nginx.conf:ro
      - nginx-cache:/var/cache/nginx
    depends_on:
      - app

  app:
    image: node:22-alpine
    working_dir: /app
    command: ["node", "server.js"]
    volumes:
      - ./app:/app:ro
    expose:
      - "8080"

volumes:
  nginx-cache:
~~~

Nginx và backend ở cùng Docker Compose network mặc định. Nginx gọi backend qua DNS service name `app`, không dùng `localhost` vì `localhost` bên trong container Nginx chính là container Nginx.

Named volume `nginx-cache` giữ cache qua lần restart container. Muốn reset cache trong lúc lab, bạn có thể xóa riêng volume này khi đã dừng stack; thao tác đó sẽ xóa toàn bộ object cache trong lab.

## 5. Cấu hình Nginx reverse proxy và cache

### 5.1. Khai báo cache zone và điều kiện bypass

Tạo file `nginx.conf` tại thư mục gốc. Khai báo `proxy_cache_path` và `map` trong context `http`:

~~~nginx
worker_processes auto;

events {
    worker_connections 1024;
}

http {
    include       /etc/nginx/mime.types;
    default_type  application/octet-stream;

    proxy_cache_path /var/cache/nginx
        levels=1:2
        keys_zone=nginx_cache:10m
        max_size=100m
        inactive=10m
        use_temp_path=off;

    map $uri $is_private_uri {
        default 0;
        ~^/api/me(?:/|$) 1;
    }

    map $http_authorization $has_authorization {
        ""      0;
        default 1;
    }

    map $cookie_session $has_session {
        ""      0;
        default 1;
    }

    map $http_x_test_user $has_test_user {
        ""      0;
        default 1;
    }

    map "$is_private_uri:$has_authorization:$has_session:$has_test_user" $skip_cache {
        default 0;
        ~(^|:)1(:|$) 1;
    }

    upstream app_backend {
        server app:8080;
        keepalive 16;
    }

    log_format cache_lab
        'time=$time_iso8601 request="$request" status=$status '
        'cache=$upstream_cache_status skip=$skip_cache '
        'upstream=$upstream_addr upstream_status=$upstream_status '
        'request_time=$request_time upstream_time=$upstream_response_time';

    server {
        listen 80;
        server_name _;
        access_log /var/log/nginx/access.log cache_lab;

        location = /catalog {
            proxy_cache nginx_cache;
            proxy_cache_key "$scheme|$request_method|$host|$request_uri";
            proxy_cache_methods GET HEAD;
            proxy_cache_valid 200 30s;
            proxy_cache_lock on;
            proxy_cache_bypass $skip_cache;
            proxy_no_cache $skip_cache $upstream_http_set_cookie;
            add_header X-Cache-Status $upstream_cache_status always;
            proxy_http_version 1.1;
            proxy_set_header Connection "";
            proxy_set_header Host $host;
            proxy_pass http://app_backend;
        }

        location /api/ {
            proxy_cache nginx_cache;
            proxy_cache_key "$scheme|$request_method|$host|$request_uri";
            proxy_cache_methods GET HEAD;
            proxy_cache_valid 200 10s;
            proxy_cache_lock on;
            proxy_cache_bypass $skip_cache;
            proxy_no_cache $skip_cache $upstream_http_set_cookie;
            add_header X-Cache-Status $upstream_cache_status always;

            proxy_http_version 1.1;
            proxy_set_header Connection "";
            proxy_set_header Host $host;
            proxy_set_header Authorization $http_authorization;
            proxy_set_header X-Test-User $http_x_test_user;
            proxy_pass http://app_backend;
        }
        location /auth/ {
            proxy_cache off;
            add_header X-Cache-Status OFF always;
            proxy_pass http://app_backend;
        }

        location / {
            return 404;
        }
    }
}
~~~

### 5.2. Khai báo server và location

Server block phục vụ port 80 trên mạng Compose. Location `= /catalog` chỉ khớp route catalog chính xác; `/api/` nhận các endpoint API; `/auth/` được tách riêng và tắt cache; mọi path khác trả 404. Backend nhận Host, Authorization và marker user theo header Nginx chuyển tiếp.

### 5.3. Đọc các điều kiện bypass/no-cache

- `proxy_cache_path` tạo vùng lưu object trên filesystem và shared memory zone tên `nginx_cache`.
- `map $uri $is_private_uri` nhận diện route cá nhân `/api/me`, kể cả các path con. Dùng `$uri` để so khớp path đã chuẩn hóa, không bị query string làm sai regex.
- Ba map tiếp theo nhận biết Authorization, cookie `session` và header marker `X-Test-User`.
- Map tổng hợp `$skip_cache` thành `1` nếu bất kỳ điều kiện nào có giá trị `1`.
- `upstream app_backend` trỏ tới service backend trong Compose.

Map dùng regex `~(^|:)1(:|$)` để nhận một thành phần `1` trong chuỗi các cờ phân tách bằng dấu hai chấm. Vì từng thành phần chỉ có giá trị `0` hoặc `1`, điều kiện này không phụ thuộc vào thứ tự cờ.

## 6. Khởi động và kiểm tra cấu hình

### 6.1. Xác thực Compose và Nginx

Từ thư mục `nginx-cache-lab`, chạy:

~~~bash
docker compose config
docker compose up -d
docker compose ps
docker compose exec nginx nginx -t
docker compose exec nginx nginx -T
~~~

`docker compose config` kiểm tra cú pháp Compose và render cấu hình cuối. `nginx -t` kiểm tra cú pháp Nginx và khả năng mở các file cần thiết. `nginx -T` in cấu hình hiệu lực, hữu ích để xác nhận các map, cache zone và location được nạp.

Nếu Nginx không khởi động:
- Kiểm tra lỗi indent trong YAML và dấu ngoặc trong nginx.conf.
- Xác nhận file `nginx.conf` được mount đúng và không phải một thư mục.
- Xác nhận service backend có tên `app` và lắng nghe port 8080.
- Xem log bằng `docker compose logs nginx app`.

### 6.2. Kiểm tra backend và proxy

Gọi trực tiếp backend từ container Nginx để xác nhận mạng nội bộ:

~~~bash
docker compose exec nginx wget -qO- http://app:8080/catalog
~~~

Sau đó gọi qua Nginx:

~~~bash
curl -i "http://localhost:8080/catalog?smoke=1"
~~~

Response phải có nội dung `catalog=public`. Header `X-Cache-Status` xuất hiện từ Nginx. Với cache key `smoke=1` mới, lần đầu dự kiến là `MISS`; các lần tiếp theo trong TTL sẽ là `HIT`.

### 6.3. Chứng minh cache MISS rồi HIT

Gửi cùng một request hai lần:

~~~bash
curl -si http://localhost:8080/catalog
curl -si http://localhost:8080/catalog
~~~

Kết quả mong đợi:

| Lần gọi | X-Cache-Status | Body |
|---|---|---|
| Đầu tiên | MISS | `backend_hits=1` |
| Lần thứ hai | HIT | Vẫn là `backend_hits=1` |

Counter trong body không tăng ở lần HIT vì Nginx trả response từ cache, backend không xử lý request thứ hai. Header `X-Cache-Status` do Nginx thêm, giúp quan sát trạng thái mà không cần đoán từ latency.

Nếu request đầu đã là HIT, cache volume có thể còn dữ liệu từ lần chạy trước. Dùng một query string mới để tạo key khác, ví dụ:

~~~bash
curl -si "http://localhost:8080/catalog?lab_run=first"
curl -si "http://localhost:8080/catalog?lab_run=first"
~~~

### 6.4. Kiểm tra query string là một phần cache key

Gửi hai query khác nhau:

~~~bash
curl -si "http://localhost:8080/catalog?category=books"
curl -si "http://localhost:8080/catalog?category=games"
curl -si "http://localhost:8080/catalog?category=books"
~~~

Hai query đầu phải tạo hai cache key khác nhau và thường đều MISS; request books thứ hai phải HIT. Nếu đã chạy lab trước đó và cache volume còn object, thay `books`/`games` bằng hai giá trị query mới. Body hiện không phản ánh category, nhưng counter backend cho biết Nginx đã gọi backend cho từng key riêng. Trong ứng dụng thật, chỉ loại query khỏi cache key nếu chắc chắn query đó không làm thay đổi response.

### 6.5. Kiểm tra TTL hết hạn

TTL catalog là 30 giây. Sau khi có HIT, đợi lâu hơn 30 giây rồi gọi lại:

~~~bash
sleep 31
curl -si http://localhost:8080/catalog
~~~

Trên PowerShell, dùng:

~~~powershell
Start-Sleep -Seconds 31
curl.exe -si http://localhost:8080/catalog
~~~

Request sau TTL dự kiến là EXPIRED hoặc MISS tùy trạng thái cache và thời điểm Nginx đánh giá object; backend sẽ được gọi lại và counter tăng. Gọi thêm một lần nữa để xác nhận HIT cho object mới.

## 7. Loại trừ nội dung cá nhân

### 7.1. Kiểm tra endpoint API công khai

Gọi `/api/status` hai lần liên tiếp, không gửi cookie, Authorization hoặc header user:

~~~bash
curl -si http://localhost:8080/api/status
curl -si http://localhost:8080/api/status
~~~

Lần đầu dự kiến MISS, lần sau HIT trong 10 giây. Nếu cache volume còn object từ lần chạy trước, thêm query parameter mới vào URL để tạo key khác. Điều này xác nhận location `/api/` có cache hoạt động khi request không mang dấu hiệu dữ liệu cá nhân.

Kiểm tra route cá nhân không có cookie hoặc Authorization:

~~~bash
curl -si http://localhost:8080/api/me
~~~

Response vẫn phải là BYPASS vì map nhận diện URI `/api/me` độc lập với thông tin xác thực. Body phải hiển thị `user=anonymous` và `cookie=(none)`.

### 7.2. Kiểm tra hai người dùng trên cùng URI

Gửi request cho Alice và Bob tới cùng URI `/api/me`, với marker khác nhau:

~~~bash
curl -si \
  -H "X-Test-User: alice" \
  -H "Cookie: session=alice-session" \
  http://localhost:8080/api/me

curl -si \
  -H "X-Test-User: bob" \
  -H "Cookie: session=bob-session" \
  http://localhost:8080/api/me
~~~

Trên PowerShell, dùng hai lệnh một dòng:

~~~powershell
curl.exe -si -H "X-Test-User: alice" -H "Cookie: session=alice-session" http://localhost:8080/api/me
curl.exe -si -H "X-Test-User: bob" -H "Cookie: session=bob-session" http://localhost:8080/api/me
~~~

Kết quả mong đợi:
- Cả hai response có `X-Cache-Status: BYPASS`.
- Body Alice hiển thị `user=alice` và cookie Alice.
- Body Bob hiển thị `user=bob` và cookie Bob.
- `backend_hits` tăng sau mỗi request vì cả hai đều đi tới backend.

Lặp lại Alice sau Bob. Response vẫn phải là Alice và trạng thái vẫn BYPASS. Đây là kiểm tra quan trọng: cùng cache key/URI không được khiến response cá nhân của người trước trả cho người sau.

### 7.3. Kiểm tra bypass theo Authorization

Gửi request có Authorization giả lập tới API:

~~~bash
curl -si -H "Authorization: Bearer lab-token" http://localhost:8080/api/status
~~~

Response dự kiến là BYPASS. Token trong ví dụ không phải credential hợp lệ và backend lab không xác thực nó; mục đích chỉ là xác nhận Nginx không dùng shared cache khi header Authorization xuất hiện.

### 7.4. Kiểm tra response có Set-Cookie

Route `/api/issue-cookie` trả Set-Cookie và Cache-Control public để kiểm tra lớp `proxy_no_cache` theo response header:

~~~bash
curl -si http://localhost:8080/api/issue-cookie
curl -si http://localhost:8080/api/issue-cookie
~~~

Mỗi response phải có Set-Cookie; cache status dự kiến là MISS ở cả hai lần và `backend_hits` tăng. Nginx mặc định không cache response có Set-Cookie; directive `proxy_no_cache $upstream_http_set_cookie` ghi rõ policy này trong cấu hình để tránh vô tình lưu response session nếu policy cache thay đổi.

Điểm cần phân biệt: `proxy_no_cache` đánh giá response sau khi gọi upstream, nên nó ngăn lưu response đó nhưng không tự ngăn cache lookup trước khi gọi upstream. Nếu endpoint có thể phát hành/đổi session cookie, hãy đặt endpoint vào location riêng với `proxy_cache off` như `/auth/` trong lab.

### 7.5. Kiểm tra endpoint đăng nhập không cache

Gọi route login hai lần:

~~~bash
curl -si http://localhost:8080/auth/login
curl -si http://localhost:8080/auth/login
~~~

Mỗi response có Set-Cookie và `X-Cache-Status: OFF`. Counter login tăng sau mỗi request. `proxy_cache off` bảo đảm Nginx không đọc cache cũ và không ghi response login vào cache.

### 7.6. Kiểm tra từng tín hiệu bypass độc lập

Gửi request tới endpoint có thể cache nhưng lần lượt chỉ thêm một tín hiệu:

~~~bash
curl -si -H "Cookie: session=lab-session" http://localhost:8080/api/status
curl -si -H "X-Test-User: alice" http://localhost:8080/api/status
curl -si -H "Authorization: Bearer lab-token" http://localhost:8080/api/status
~~~

Cả ba request phải có `X-Cache-Status: BYPASS`. Bài test này xác nhận từng map riêng đều được nối vào `$skip_cache`. Sau đó gọi lại `/api/status` không kèm các header/cookie trên; response có thể HIT object public trước đó, và body không được chứa dữ liệu user.

| Điều kiện | Biến nhận diện | Tác động |
|---|---|---|
| Route cá nhân | `$is_private_uri` | Bypass lookup và không lưu |
| Authorization | `$has_authorization` | Bypass lookup và không lưu |
| Session cookie | `$has_session` | Bypass lookup và không lưu |
| User marker của lab | `$has_test_user` | Bypass lookup và không lưu |
| Upstream trả Set-Cookie | `$upstream_http_set_cookie` | Không lưu response upstream |

## 8. Kiểm tra log và xử lý lỗi

### 8.1. Đọc access log

Xem log Nginx và backend:

~~~bash
docker compose logs --tail=100 nginx app
docker compose exec nginx tail -n 30 /var/log/nginx/access.log
~~~

Format `cache_lab` ghi request, status, cache status, cờ bypass, upstream address/status và timing. Khi điều tra, đối chiếu cùng một request qua header `X-Cache-Status`, access log và `backend_hits` trong body.

### 8.2. Ma trận xử lý lỗi

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Nginx trả 502 | Backend chưa chạy, sai service/port hoặc network Compose lỗi | `docker compose ps`, logs và gọi `wget http://app:8080/catalog` từ Nginx |
| Nginx không khởi động | Sai dấu ngoặc, directive sai context hoặc cache path không truy cập được | `docker compose exec nginx nginx -t`, xem error log |
| Cache luôn MISS | Request key thay đổi, upstream response không cache được, TTL hết hạn hoặc request có bypass signal | Xem `$skip_cache`, Cache-Control, Set-Cookie và cache status |
| Cache luôn HIT | Cache volume còn object từ lần trước hoặc test lặp lại cùng key | Dùng query mới, xem body counter và thời gian TTL |
| User request không BYPASS | Map không khớp URI/header/cookie hoặc Nginx chưa nạp cấu hình mới | Kiểm tra `$uri`, tên cookie, `nginx -T` và response header |
| Không thấy X-Cache-Status | Request không vào location có cache hoặc header bị thiếu ở location khác | Kiểm tra location match và `add_header` |
| Backend counter không tăng | Nginx trả response HIT | Kiểm tra cache status; đây là hành vi mong đợi với public cache |

### 8.3. Xác minh cấu hình đang chạy

Sau khi sửa file, kiểm tra và recreate/reload Nginx:

~~~bash
docker compose exec nginx nginx -t
docker compose exec nginx nginx -T
docker compose restart nginx
~~~

Lệnh restart ở đây chỉ dùng cho lab. Trong hệ thống thật, áp dụng quy trình reload/deploy đã được kiểm soát và kiểm tra từng replica. Nếu thay đổi file bind mount mà container không nhận như mong đợi, xem log và cấu hình được in bởi `nginx -T`.

## 9. Tiêu chí hoàn thành và dọn môi trường

### 9.1. Bảng nghiệm thu lab

| Kiểm tra | Kết quả đạt |
|---|---|
| Nginx config | `nginx -t` thành công |
| Public catalog | MISS lần đầu, HIT lần sau trong TTL |
| Cache key | Query khác nhau tạo cache entry riêng |
| TTL | Request sau 30 giây lấy response mới từ backend |
| Public API status | MISS rồi HIT trong TTL 10 giây |
| Personal URI | `/api/me` luôn BYPASS, cả khi không có cookie |
| User isolation | Alice và Bob luôn nhận đúng marker của mình; backend hit tăng |
| Authorization/cookie/user marker | Mỗi tín hiệu riêng lẻ tạo BYPASS |
| Upstream Set-Cookie | Response không được lưu; backend được gọi lại |
| Login endpoint | Cache OFF; mỗi request tới backend |
| Logs | Access log thể hiện cache status, bypass và upstream |

Lab đạt khi tất cả kiểm tra đều có bằng chứng từ response và backend counter/log. Nếu có một test không đạt, sửa cấu hình rồi chạy lại cả nhóm public và private để phát hiện regression.

### 9.2. Dừng lab

Dừng container nhưng giữ cache volume:

~~~bash
docker compose down
~~~

Xóa cả container và cache volume để reset hoàn toàn lab:

~~~bash
docker compose down -v
~~~

Lệnh `down -v` xóa named volume `nginx-cache` và toàn bộ cache trong lab. Chỉ dùng ở thư mục lab này khi bạn muốn reset; không chạy lệnh xóa volume trên môi trường có dữ liệu cần giữ.

## 10. Bài tập mở rộng và tự kiểm tra

1. Nếu bỏ `$host` khỏi cache key, trong trường hợp nào hai virtual host có thể nhận nhầm nội dung?
2. Vì sao `$request_uri` giúp tách cache entry theo query string?
3. Thay đổi TTL catalog từ 30 giây thành 5 phút; kiểm tra lại thời điểm cache hết hạn.
4. Thêm một route cá nhân `/api/orders` vào map `$is_private_uri`; chứng minh route đó BYPASS dù không có cookie.
5. Gửi chỉ cookie session, không gửi `X-Test-User`; kiểm tra map cookie có kích hoạt bypass độc lập không.
6. Gửi chỉ header `X-Test-User`, không gửi cookie; kiểm tra response vẫn BYPASS.
7. Bỏ `$has_authorization` khỏi map tổng hợp trong lab rồi quan sát test Authorization thất bại ra sao; sau đó khôi phục cấu hình.
8. Thử bỏ `proxy_cache_bypass` nhưng giữ `proxy_no_cache`; giải thích vì sao điều đó không bảo đảm request riêng tư không đọc cache cũ.
9. Thử bỏ `proxy_no_cache` nhưng giữ `proxy_cache_bypass`; giải thích rủi ro response riêng tư bị lưu.
10. Thêm endpoint có Set-Cookie vào một location cacheable; chứng minh vì sao endpoint phát hành session nên có location `proxy_cache off` riêng.
11. Thử thay đổi response backend theo một header request; xác định header đó có cần nằm trong cache key hoặc được xử lý bằng Vary không.
12. Xem access log và giải thích khác biệt giữa MISS, HIT và BYPASS bằng cùng một request URI.
13. Tạo hai cache key bằng query string khác nhau, sau đó xác nhận mỗi key có HIT độc lập.
14. Thiết kế một test đảm bảo cache public không trả dữ liệu riêng tư sau khi user logout hoặc session bị thu hồi.
15. Viết test plan cho ứng dụng nhiều tenant: xác định route public, route private, identity signal và điều kiện PASS cho từng nhóm.

Sau khi hoàn thành, lưu lại cấu hình Nginx, file Compose, kết quả curl, cache status, body counter và access log. Bằng chứng quan trọng nhất là response của hai user khác nhau không bao giờ bị chia sẻ qua cache, trong khi response public vẫn có thể chuyển từ MISS sang HIT.

## 11. Tài liệu tham khảo

- [NGINX proxy module — proxy_cache, proxy_cache_bypass, proxy_no_cache](https://nginx.org/en/docs/http/ngx_http_proxy_module.html)
- [NGINX beginner's guide](https://nginx.org/en/docs/beginners_guide.html)
- [Docker Compose documentation](https://docs.docker.com/compose/)
- [Docker Compose services reference](https://docs.docker.com/reference/compose-file/services/)
- [Node.js HTTP module](https://nodejs.org/api/http.html)
