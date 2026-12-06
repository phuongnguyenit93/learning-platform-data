# Dựng môi trường nhiều ứng dụng và lần theo một yêu cầu qua Nginx

## 1. Mục tiêu của bài thực hành

Trong module **NETWORK_PROXY_NGINX**, Nginx làm web server và reverse proxy cho nhiều ứng dụng thông qua virtual host, location, upstream và cân bằng tải. Hệ thống thực tế còn có thể dùng TLS/HTTPS, cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước backend.

Bài thực hành này dựng một môi trường nhỏ gồm một Nginx gateway và nhiều ứng dụng độc lập. Người học gửi request từ client, quan sát Nginx chọn virtual host và location, theo dõi upstream được gọi, rồi đối chiếu request ID giữa response, access log và log của ứng dụng.

Môi trường có bốn backend:

- **web:** phục vụ ứng dụng web.
- **catalog-a** và **catalog-b:** hai replica của dịch vụ catalog API để quan sát load balancing.
- **admin:** phục vụ một ứng dụng quản trị riêng.

Nginx lắng nghe trên loopback của máy học tập và chuyển request theo hostname. Các backend chỉ mở cổng nội bộ trong Docker network; client không truy cập trực tiếp được các cổng đó từ host.

```text
                         Browser / curl
                               |
                               | 127.0.0.1:18080
                               v
                    +----------------------+
                    |      NGINX           |
                    |  virtual hosts       |
                    |  locations           |
                    |  request ID + logs   |
                    +----------+-----------+
                               |
              +----------------+----------------+
              |                |                |
              v                v                v
        web.lab.test     api.lab.test     admin.lab.test
              |                |                |
              v                v                v
          web_app        catalog_backend    admin_backend
                              |   |
                              v   v
                         catalog-a catalog-b

                 Docker bridge network (internal)
```

Luồng xử lý một request:

1. Client kết nối tới địa chỉ và port của Nginx.
2. Nginx chọn server block theo listener và hostname.
3. Nginx chọn location theo URI.
4. Nginx tạo request ID, thiết lập forwarded headers và chọn upstream.
5. Docker DNS phân giải tên service trong network nội bộ.
6. Backend nhận request và ghi log cùng request ID.
7. Backend trả response qua Nginx.
8. Nginx ghi access log với upstream address, status và timing.
9. Người học ghép các bằng chứng để giải thích request đã đi qua đâu.

Sau bài thực hành, người học có thể:

- Dựng nhiều ứng dụng độc lập sau một Nginx gateway.
- Cấu hình virtual host theo hostname.
- Định tuyến theo path bằng location.
- Khai báo upstream cho một backend và một nhóm replica.
- Quan sát round-robin load balancing.
- Truyền Host, client address, scheme và request ID tới backend.
- Lần theo request qua Nginx access log và application log.
- Phân biệt lỗi do hostname, location, DNS, kết nối upstream và ứng dụng.
- Kiểm tra cấu hình bằng nginx -t và nginx -T.
- Mở rộng lab sang TLS, WebSocket, cache, rate limit và gRPC.

## 2. Kiến trúc và quy ước của lab

### 2.1. Các thành phần

| Thành phần | Tên service | Vai trò | Port |
| --- | --- | --- | --- |
| Reverse proxy | nginx | Nhận request và định tuyến | Host 18080 → container 80 |
| Web application | web | Ứng dụng web | Container 3000 |
| Catalog replica A | catalog-a | Backend catalog thứ nhất | Container 3000 |
| Catalog replica B | catalog-b | Backend catalog thứ hai | Container 3000 |
| Admin application | admin | Ứng dụng quản trị | Container 3000 |

Các backend cùng dùng một chương trình Node.js nhưng nhận APP_NAME khác nhau. Response và log sẽ cho biết replica nào đã xử lý request.

### 2.2. Hostname dùng trong lab

| Hostname | Nginx server block | Backend |
| --- | --- | --- |
| web.lab.test | web virtual host | web_app |
| api.lab.test | API virtual host | catalog_backend |
| admin.lab.test | admin virtual host | admin_backend |
| Hostname khác | default server | Trả 404 tại Nginx |

Không cần sửa file hosts của máy. Các lệnh curl dùng --resolve để ánh xạ hostname lab tới loopback.

### 2.3. Cổng và phạm vi truy cập

- `127.0.0.1:18080` là port Nginx công bố trên host.
- Các backend chỉ expose cổng 3000 trong Docker network.
- Node.js bind vào `0.0.0.0` bên trong container để Nginx có thể kết nối.
- Không publish port 3000 ra host.

Việc bind port Nginx vào loopback giúp lab chỉ truy cập từ máy đang chạy Docker. Nếu đổi thành `0.0.0.0:18080:80`, dịch vụ có thể truy cập từ mạng bên ngoài tùy firewall; không đổi trong bài này.

### 2.4. Request ID và log correlation

Nginx tạo `$request_id` cho mỗi request và ghi đè header `X-Request-ID` gửi tới backend. Backend ghi giá trị này trong JSON log và trả lại trong response header.

Cùng một ID xuất hiện ở ba nơi:

- Response header `X-Request-ID`.
- Nginx access log `request_id`.
- Application log `requestId`.

Request ID giúp ghép log của một request. Nó không thay thế trace ID/span ID của distributed tracing. Trong production, nếu dùng W3C Trace Context, cần propagate và validate `traceparent` theo instrumentation/policy của hệ thống.

### 2.5. Các giả định

Lab dùng Docker Compose v2, Docker Engine, Node.js image và Nginx image. Các version tag trong ví dụ là version minh họa; môi trường production nên pin image digest, kiểm tra release notes và cập nhật theo quy trình tương thích.

Các lệnh dùng Bash-compatible shell. Trên PowerShell, có thể chạy từng lệnh riêng hoặc điều chỉnh vòng lặp theo cú pháp PowerShell.

## 3. Chuẩn bị workspace

### 3.1. Kiểm tra Docker và Compose

```bash
docker version
docker compose version
```

Nếu lệnh không chạy, cài Docker Engine/Desktop và Compose plugin theo tài liệu của nền tảng. Đảm bảo Docker daemon đang hoạt động.

### 3.2. Tạo thư mục lab

```bash
mkdir -p nginx-multi-app-lab
cd nginx-multi-app-lab
```

Tất cả file lab sẽ nằm trong thư mục này:

```text
nginx-multi-app-lab/
├── compose.yaml
├── nginx.conf
└── app.js
```

### 3.3. Xác nhận port chưa được sử dụng

Trên Linux:

```bash
ss -lntp | grep ':18080'
```

Nếu có process khác đang dùng port 18080, chọn port loopback khác và cập nhật mapping cũng như URL trong các bước sau. Không dừng process lạ chỉ để giải phóng port.

## 4. Tạo ứng dụng backend Node.js

### 4.1. Vai trò của ứng dụng mẫu

Một file `app.js` được mount read-only vào bốn container. Biến môi trường APP_NAME phân biệt tên ứng dụng. Mỗi request thông thường sẽ:

- Ghi timestamp.
- Ghi tên ứng dụng.
- Ghi request ID do Nginx truyền tới.
- Ghi method, host và path.
- Ghi các forwarded headers.
- Trả JSON để client nhận diện backend.
- Hỗ trợ `/healthz`, `/slow` và `/fail` để kiểm thử.

### 4.2. Tạo file app.js

```javascript
const http = require("node:http");

const appName = process.env.APP_NAME || "unnamed-app";

const server = http.createServer((req, res) => {
  const url = new URL(req.url, "http://lab.local");
  const requestId = req.headers["x-request-id"] || "-";
  const appPath = url.pathname.startsWith("/api/")
    ? url.pathname.slice(4)
    : url.pathname;

  if (url.pathname === "/healthz") {
    res.writeHead(200, {
      "Content-Type": "text/plain",
      "Cache-Control": "no-store"
    });
    res.end("ok\n");
    return;
  }

  const record = {
    time: new Date().toISOString(),
    app: appName,
    requestId,
    method: req.method,
    host: req.headers.host || null,
    path: req.url,
    remoteAddress: req.socket.remoteAddress,
    xRealIp: req.headers["x-real-ip"] || null,
    xForwardedFor: req.headers["x-forwarded-for"] || null,
    xForwardedHost: req.headers["x-forwarded-host"] || null,
    xForwardedProto: req.headers["x-forwarded-proto"] || null,
    traceparent: req.headers.traceparent || null
  };

  console.log(JSON.stringify(record));

  const status = appPath === "/fail" ? 500 : 200;
  const delayMs = appPath === "/slow" ? 2000 : 0;

  setTimeout(() => {
    if (res.destroyed) {
      return;
    }

    res.writeHead(status, {
      "Content-Type": "application/json",
      "Cache-Control": "no-store",
      "X-Request-ID": requestId
    });

    res.end(JSON.stringify(record, null, 2) + "\n");
  }, delayMs);
});

server.listen(3000, "0.0.0.0", () => {
  console.log(JSON.stringify({
    event: "server-ready",
    app: appName,
    address: "0.0.0.0:3000"
  }));
});
```

### 4.3. Đọc các điểm quan trọng

- `APP_NAME` giúp phân biệt backend khi nhiều service chạy cùng image.
- `X-Request-ID` là ID Nginx đã gán cho request.
- `X-Forwarded-For` chứa chuỗi địa chỉ được proxy chuyển tiếp; không tự động xem toàn bộ chuỗi này là đáng tin cậy.
- `X-Forwarded-Proto` cho biết scheme mà Nginx nhận từ client, ví dụ `http`.
- `X-Forwarded-Host` giữ hostname bên ngoài.
- `/slow` chờ hai giây trước khi trả response để quan sát upstream timing.
- `/fail` trả HTTP 500 để phân biệt application error với gateway error.
- `/healthz` được dùng bởi container healthcheck và không ghi log request thông thường.
- Với request API có prefix `/api/`, appPath bỏ prefix này chỉ để nhận diện hai route mô phỏng `/slow` và `/fail`; trường path trong log vẫn giữ URI gốc mà Nginx chuyển tới backend.

Node.js chỉ là backend mô phỏng. Không dùng chương trình này làm application production.

## 5. Tạo Docker Compose

### 5.1. Tạo file compose.yaml

```yaml
services:
  nginx:
    image: nginx:1.28-alpine
    ports:
      - "127.0.0.1:18080:80"
    volumes:
      - ./nginx.conf:/etc/nginx/nginx.conf:ro
    depends_on:
      web:
        condition: service_healthy
      catalog-a:
        condition: service_healthy
      catalog-b:
        condition: service_healthy
      admin:
        condition: service_healthy
    healthcheck:
      test: ["CMD", "wget", "-q", "-O", "/dev/null", "http://127.0.0.1/healthz"]
      interval: 5s
      timeout: 2s
      retries: 10

  web:
    image: node:22-alpine
    init: true
    working_dir: /app
    command: ["node", "/app/app.js"]
    environment:
      APP_NAME: web
    volumes:
      - ./app.js:/app/app.js:ro
    expose:
      - "3000"
    healthcheck:
      test: ["CMD", "node", "-e", "fetch('http://127.0.0.1:3000/healthz').then(r=>process.exit(r.ok?0:1)).catch(()=>process.exit(1))"]
      interval: 5s
      timeout: 2s
      retries: 10

  catalog-a:
    image: node:22-alpine
    init: true
    working_dir: /app
    command: ["node", "/app/app.js"]
    environment:
      APP_NAME: catalog-a
    volumes:
      - ./app.js:/app/app.js:ro
    expose:
      - "3000"
    healthcheck:
      test: ["CMD", "node", "-e", "fetch('http://127.0.0.1:3000/healthz').then(r=>process.exit(r.ok?0:1)).catch(()=>process.exit(1))"]
      interval: 5s
      timeout: 2s
      retries: 10

  catalog-b:
    image: node:22-alpine
    init: true
    working_dir: /app
    command: ["node", "/app/app.js"]
    environment:
      APP_NAME: catalog-b
    volumes:
      - ./app.js:/app/app.js:ro
    expose:
      - "3000"
    healthcheck:
      test: ["CMD", "node", "-e", "fetch('http://127.0.0.1:3000/healthz').then(r=>process.exit(r.ok?0:1)).catch(()=>process.exit(1))"]
      interval: 5s
      timeout: 2s
      retries: 10

  admin:
    image: node:22-alpine
    init: true
    working_dir: /app
    command: ["node", "/app/app.js"]
    environment:
      APP_NAME: admin
    volumes:
      - ./app.js:/app/app.js:ro
    expose:
      - "3000"
    healthcheck:
      test: ["CMD", "node", "-e", "fetch('http://127.0.0.1:3000/healthz').then(r=>process.exit(r.ok?0:1)).catch(()=>process.exit(1))"]
      interval: 5s
      timeout: 2s
      retries: 10
```

### 5.2. Hiểu cấu hình Compose

- `nginx` publish port duy nhất ra host và chỉ bind loopback.
- `web`, `catalog-a`, `catalog-b` và `admin` không publish port ra host.
- `expose` mô tả port nội bộ mà service cung cấp; nó không tạo port mapping ra host.
- Các container cùng Compose network có thể gọi nhau bằng service name.
- `depends_on` với `service_healthy` đợi backend healthcheck đạt trước khi tạo Nginx.
- Healthcheck kiểm tra endpoint nội bộ, không chứng minh toàn bộ nghiệp vụ của ứng dụng hoạt động.

Compose tạo network mặc định cho project nếu không khai báo network riêng. DNS nội bộ cho phép Nginx gọi `web`, `catalog-a`, `catalog-b` và `admin`.

### 5.3. Kiểm tra cú pháp Compose

```bash
docker compose config
```

Lệnh này render và kiểm tra cấu hình Compose. Nếu có lỗi YAML hoặc cấu hình không hợp lệ, sửa file trước khi khởi động.

## 6. Cấu hình Nginx cho nhiều ứng dụng

### 6.1. Tạo file nginx.conf

```nginx
worker_processes auto;
error_log /var/log/nginx/error.log info;

events {
    worker_connections 1024;
}

http {
    include /etc/nginx/mime.types;
    default_type application/octet-stream;

    log_format route_trace
        '$time_iso8601 '
        'request_id=$request_id '
        'host=$host '
        'method=$request_method '
        'uri=$uri '
        'status=$status '
        'upstream_addr=$upstream_addr '
        'upstream_status=$upstream_status '
        'request_time=$request_time '
        'upstream_response_time=$upstream_response_time';

    access_log /var/log/nginx/access.log route_trace;

    sendfile on;
    keepalive_timeout 30s;

    upstream web_app {
        server web:3000;
        keepalive 8;
    }

    upstream catalog_backend {
        server catalog-a:3000;
        server catalog-b:3000;
        keepalive 16;
    }

    upstream admin_backend {
        server admin:3000;
        keepalive 8;
    }

    server {
        listen 80 default_server;
        server_name _;

        location = /healthz {
            access_log off;
            default_type text/plain;
            return 200 "nginx-ok\n";
        }

        location / {
            default_type text/plain;
            return 404 "unknown host\n";
        }
    }

    server {
        listen 80;
        server_name web.lab.test;

        location / {
            proxy_pass http://web_app;
            proxy_http_version 1.1;
            proxy_set_header Connection "";

            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Host $host;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_set_header X-Request-ID $request_id;

            add_header X-Proxy-Route "web" always;
            add_header X-Request-ID $request_id always;
        }
    }

    server {
        listen 80;
        server_name api.lab.test;

        location = /api {
            return 308 /api/;
        }

        location /api/ {
            proxy_pass http://catalog_backend;
            proxy_http_version 1.1;
            proxy_set_header Connection "";

            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Host $host;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_set_header X-Request-ID $request_id;

            proxy_next_upstream error timeout http_502 http_503;
            proxy_next_upstream_tries 2;

            add_header X-Proxy-Route "catalog" always;
            add_header X-Request-ID $request_id always;
        }
    }

    server {
        listen 80;
        server_name admin.lab.test;

        location / {
            proxy_pass http://admin_backend;
            proxy_http_version 1.1;
            proxy_set_header Connection "";

            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Host $host;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_set_header X-Request-ID $request_id;

            add_header X-Proxy-Route "admin" always;
            add_header X-Request-ID $request_id always;
        }
    }
}
```

### 6.2. Khai báo upstream

Mỗi upstream group ánh xạ một tên logic tới một hoặc nhiều backend:

| Upstream group | Server | Mục đích |
| --- | --- | --- |
| web_app | web:3000 | Một ứng dụng web |
| catalog_backend | catalog-a:3000, catalog-b:3000 | Hai replica catalog |
| admin_backend | admin:3000 | Một ứng dụng admin |

Với upstream group có nhiều server, Nginx Open Source mặc định dùng round robin. Mỗi request mới được phân phối theo lượt giữa các peer đủ điều kiện. Kết quả thực tế còn phụ thuộc retry, peer failure state và concurrency; không giả định thứ tự response luôn xen kẽ tuyệt đối.

`keepalive` đặt số kết nối upstream idle được giữ lại trong cache của mỗi worker. Để sử dụng upstream keepalive với HTTP/1.1, cấu hình `proxy_http_version 1.1` và xóa header `Connection` bằng giá trị rỗng.

### 6.3. Chọn virtual host

Nginx dùng listener và hostname để chọn server block:

- `web.lab.test` đi tới server web.
- `api.lab.test` đi tới server API.
- `admin.lab.test` đi tới server admin.
- Hostname khác đi vào default server và nhận 404.

Hostname được client gửi qua Host header trong HTTP/1.1. Với HTTPS, SNI cũng tham gia chọn TLS server/certificate trước khi Nginx xử lý HTTP Host.

### 6.4. Chọn location và giữ URI

API virtual host có:

- `location = /api`: redirect chuẩn hóa sang `/api/`.
- `location /api/`: proxy tới `catalog_backend`.

Cấu hình `proxy_pass http://catalog_backend;` không có URI ở cuối, vì vậy request URI được chuyển tiếp theo quy tắc proxy module. Ví dụ `/api/products/42` được backend nhận dưới path `/api/products/42`.

Nếu đổi thành `proxy_pass http://catalog_backend/;`, phần URI khớp prefix location có thể được thay bằng `/`. Khi đó backend sẽ nhận path khác. Luôn kiểm tra bằng log ứng dụng thay vì đoán dựa vào dấu slash.

### 6.5. Forwarded headers

Nginx gửi các header:

| Header | Giá trị trong lab | Ý nghĩa |
| --- | --- | --- |
| Host | `$host` | Hostname client yêu cầu |
| X-Real-IP | `$remote_addr` | Địa chỉ peer Nginx đang thấy |
| X-Forwarded-For | `$proxy_add_x_forwarded_for` | Chuỗi địa chỉ qua các proxy |
| X-Forwarded-Host | `$host` | Host bên ngoài |
| X-Forwarded-Proto | `$scheme` | Scheme client dùng tới Nginx |
| X-Request-ID | `$request_id` | ID do Nginx tạo |

Trong lab, Nginx là edge và client kết nối trực tiếp. Trong production, `$proxy_add_x_forwarded_for` nối thêm vào giá trị X-Forwarded-For mà client có thể tự gửi. Chỉ tin chuỗi forwarded khi đã xác định trusted proxy boundary, cấu hình real IP cho các proxy được tin cậy và quy định rõ application được phép tin hop nào. Không dùng X-Forwarded-For tùy ý làm cơ sở authorization.

### 6.6. Access log và upstream timing

Log format `route_trace` ghi:

- `request_id`: ID do Nginx tạo.
- `host`, `method`, `uri`: request được định tuyến.
- `status`: status cuối trả client.
- `upstream_addr`: địa chỉ upstream được thử.
- `upstream_status`: status nhận từ upstream theo từng attempt.
- `request_time`: tổng thời gian Nginx xử lý request đến lúc ghi log.
- `upstream_response_time`: thời gian response từ upstream theo từng attempt.

Các biến upstream có thể chứa nhiều giá trị khi có retry. Một response cuối 200 vẫn có thể có attempt đầu lỗi rồi attempt sau thành công.

### 6.7. Vì sao default server trả 404?

Default server giúp request có Host không khớp không vô tình rơi vào ứng dụng thật. Route `/healthz` chỉ phục vụ healthcheck cục bộ của Nginx. Route khác trả 404 để dễ nhận diện lỗi hostname.

Không dùng default server như biện pháp bảo mật duy nhất. Production còn cần firewall, TLS policy, authentication và cấu hình listener phù hợp.

## 7. Khởi động môi trường

### 7.1. Tải image và tạo container

Trong thư mục có compose.yaml, nginx.conf và app.js:

```bash
docker compose pull
docker compose up -d
```

Compose sẽ tạo network, khởi động các backend, đợi healthcheck và sau đó khởi động Nginx.

### 7.2. Kiểm tra trạng thái

```bash
docker compose ps
```

Kỳ vọng năm service ở trạng thái running; backend và Nginx healthcheck lần lượt chuyển sang healthy.

Nếu service không healthy:

```bash
docker compose logs --tail=100 web catalog-a catalog-b admin nginx
```

Kiểm tra lỗi mount file, Node.js syntax, healthcheck và Nginx config. Không tiếp tục test routing khi Nginx chưa healthy.

### 7.3. Kiểm tra cấu hình bên trong container

```bash
docker compose exec nginx nginx -t
docker compose exec nginx nginx -T
```

`nginx -t` kiểm tra cú pháp và việc mở các file cấu hình. `nginx -T` in cấu hình hiệu lực cùng file include. Output có thể chứa thông tin nội bộ; không chia sẻ nguyên trạng ra ticket công khai.

### 7.4. Kiểm tra Nginx health endpoint

```bash
curl --noproxy '*' -i http://127.0.0.1:18080/healthz
```

Kỳ vọng HTTP 200 và body `nginx-ok`. Endpoint này xác nhận Nginx listener trả lời; nó không thay thế healthcheck từng ứng dụng.

## 8. Kiểm thử từng virtual host

### 8.1. Gọi ứng dụng web

```bash
curl --noproxy '*' -i \
  --resolve 'web.lab.test:18080:127.0.0.1' \
  http://web.lab.test:18080/
```

Kỳ vọng HTTP 200, `X-Proxy-Route: web`, `X-Request-ID` có trong response header, JSON body có `"app": "web"` và cùng request ID, host là `web.lab.test`.

### 8.2. Gọi catalog API

```bash
curl --noproxy '*' -i \
  --resolve 'api.lab.test:18080:127.0.0.1' \
  http://api.lab.test:18080/api/products
```

Kỳ vọng HTTP 200, `X-Proxy-Route: catalog`, body cho biết backend là `catalog-a` hoặc `catalog-b`, path backend nhận là `/api/products` và request ID trong body trùng response header.

### 8.3. Gọi admin application

```bash
curl --noproxy '*' -i \
  --resolve 'admin.lab.test:18080:127.0.0.1' \
  http://admin.lab.test:18080/
```

Kỳ vọng body có `"app": "admin"` và header `X-Proxy-Route: admin`.

### 8.4. Gọi hostname không được khai báo

```bash
curl --noproxy '*' -i \
  --resolve 'unknown.lab.test:18080:127.0.0.1' \
  http://unknown.lab.test:18080/
```

Kỳ vọng HTTP 404 và body `unknown host`. Nếu response đến từ một backend, kiểm tra default server và Host header.

### 8.5. So sánh Host header và --resolve

Có thể test hostname bằng:

```bash
curl --noproxy '*' -i \
  -H 'Host: api.lab.test' \
  http://127.0.0.1:18080/api/products
```

Cách này đặt Host header nhưng URL vẫn là IP. `--resolve` giữ URL hostname, đồng thời ánh xạ hostname tới IP chỉ cho request đó. Với HTTPS, cách `--resolve` còn giúp client gửi SNI theo hostname URL.

## 9. Quan sát cân bằng tải catalog

### 9.1. Gửi nhiều request

```bash
for i in 1 2 3 4 5 6 7 8; do
  curl --noproxy '*' -sS \
    --resolve 'api.lab.test:18080:127.0.0.1' \
    http://api.lab.test:18080/api/products
done
```

Trong các response, trường `app` sẽ cho thấy request được xử lý bởi `catalog-a` hoặc `catalog-b`.

### 9.2. Đọc log backend

```bash
docker compose logs --since=2m catalog-a catalog-b
```

Cả hai replica cần xuất hiện trong log sau khi gửi đủ request. Thứ tự không nhất thiết xen kẽ hoàn hảo khi có concurrency, keepalive, retry hoặc worker scheduling.

### 9.3. Đọc upstream trong Nginx access log

```bash
docker compose logs --since=2m nginx
```

Image Nginx chính thức thường đưa access/error log ra stdout/stderr để Docker thu thập. Tìm các trường `request_id`, `host=api.lab.test`, `uri=/api/products`, `upstream_addr`, `upstream_status`, `request_time` và `upstream_response_time`.

Đối chiếu IP upstream với IP container:

```bash
docker inspect -f '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}' $(docker compose ps -q catalog-a)
docker inspect -f '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}' $(docker compose ps -q catalog-b)
```

Lệnh trên dùng cú pháp shell có command substitution. Nếu shell không hỗ trợ, lấy container ID bằng `docker compose ps -q catalog-a` và `catalog-b`, rồi chạy `docker inspect` riêng cho từng ID.

### 9.4. Tìm request theo ID

Lấy `X-Request-ID` từ response, sau đó tìm trong log:

```bash
docker compose logs --since=5m nginx catalog-a catalog-b | grep 'ID_CAN_TIM'
```

Thay `ID_CAN_TIM` bằng ID thật. Cùng một ID trong access log và application log chứng minh request đã đi qua Nginx tới backend đó.

Nếu không tìm thấy ID trong backend log, các khả năng gồm request bị chặn trước proxy, cache HIT, route local, upstream connection thất bại trước khi ứng dụng nhận request hoặc backend log không được thu thập.

## 10. Lần theo một request từ đầu đến cuối

### 10.1. Tạo request có thể nhận diện

```bash
curl --noproxy '*' -sS -D /tmp/lab-response-headers.txt \
  --resolve 'api.lab.test:18080:127.0.0.1' \
  http://api.lab.test:18080/api/products/42 \
  -o /tmp/lab-response-body.json

cat /tmp/lab-response-headers.txt
cat /tmp/lab-response-body.json
```

Ghi lại request ID trong header và body.

### 10.2. Xác định virtual host

URL có hostname `api.lab.test`, port 18080 trên host được map vào port 80 trong container. Nginx nhận Host `api.lab.test` và chọn server block `server_name api.lab.test`.

### 10.3. Xác định location

Path `/api/products/42` khớp `location /api/`. Nginx chuyển request tới upstream group `catalog_backend`.

### 10.4. Xác định upstream peer

Nginx chọn một peer trong `catalog_backend`. Nếu cả hai peer khỏe, round robin mặc định phân phối request giữa catalog-a và catalog-b.

### 10.5. Xác định ứng dụng nhận request

Backend ghi JSON log với app name, requestId, method, host, path, remoteAddress và forwarded headers. Trường `app` cho biết replica nào nhận request. Trường `requestId` liên kết log với response và Nginx access log.

### 10.6. Xác định response quay về client

Backend trả JSON và header X-Request-ID. Nginx chuyển response tới client, đồng thời thêm `X-Proxy-Route` và `X-Request-ID`.

### 10.7. Ghi lại đường đi

Điền bảng cho request đã chạy:

| Bước | Bằng chứng cần ghi | Kết quả |
| --- | --- | --- |
| Client URL | Host, port, path | |
| Nginx listener | IP/port container | |
| Virtual host | server_name được chọn | |
| Location | location match | |
| Upstream group | Tên upstream | |
| Upstream peer | IP:port thực tế | |
| Backend | app name | |
| Request ID | ID giống nhau ở các log | |
| Final status | HTTP status | |
| Timing | request_time/upstream_response_time | |

Một kết quả tốt cần chỉ ra được hostname, location, upstream peer, backend app và cùng request ID ở hai lớp log.

## 11. Kiểm tra forwarded headers và request context

### 11.1. Xem header trong response body

Backend trả các giá trị `host`, `xRealIp`, `xForwardedFor`, `xForwardedHost`, `xForwardedProto` và `traceparent`. Trong lab HTTP, `xForwardedProto` kỳ vọng là `http`. `xForwardedHost` là hostname public mà client yêu cầu.

### 11.2. Thử gửi X-Forwarded-For từ client

```bash
curl --noproxy '*' -sS \
  --resolve 'api.lab.test:18080:127.0.0.1' \
  -H 'X-Forwarded-For: 203.0.113.77' \
  http://api.lab.test:18080/api/headers
```

Trong cấu hình lab, `$proxy_add_x_forwarded_for` nối địa chỉ peer Nginx nhìn thấy vào giá trị client gửi. Vì vậy backend có thể thấy chuỗi chứa giá trị test và loopback/bridge address.

Đây là minh họa vì sao application không được tin mọi phần tử trong X-Forwarded-For. Production cần xác định proxy nào được tin, cấu hình real_ip cho các CIDR đó và quy định cách lấy client IP chuẩn.

### 11.3. Phân biệt request ID với trace context

`X-Request-ID` là correlation ID đơn giản do Nginx tạo. `traceparent` thuộc W3C Trace Context và mang trace ID/span ID/flags. Chỉ truyền một header traceparent không tự tạo distributed trace; các service cần instrumentation và phải quản lý parent/child span đúng chuẩn.

Trong bài này, request ID đủ để lần theo log. Phần trace context là nội dung mở rộng.

## 12. Tạo các tình huống lỗi có kiểm soát

### 12.1. Backend trả HTTP 500

```bash
curl --noproxy '*' -i \
  --resolve 'api.lab.test:18080:127.0.0.1' \
  http://api.lab.test:18080/api/fail
```

Kỳ vọng HTTP 500 được chuyển từ application qua Nginx. Access log ghi upstream_status 500. Đây là application error, không phải lỗi Nginx không kết nối được backend.

### 12.2. Backend xử lý chậm

```bash
curl --noproxy '*' -i \
  --resolve 'api.lab.test:18080:127.0.0.1' \
  http://api.lab.test:18080/api/slow
```

Kỳ vọng response 200 sau khoảng hai giây. `upstream_response_time` và `request_time` sẽ lớn hơn request thông thường.

Đây là độ trễ mô phỏng, không phải timeout. Nếu muốn quan sát 504, giảm `proxy_read_timeout` trong location API xuống dưới hai giây, chạy `nginx -t`, reload Nginx và gửi lại request. Sau test, khôi phục timeout hợp lý.

### 12.3. Dừng riêng admin backend

```bash
docker compose stop admin
```

Gửi request:

```bash
curl --noproxy '*' -i \
  --resolve 'admin.lab.test:18080:127.0.0.1' \
  http://admin.lab.test:18080/
```

Kỳ vọng Nginx không kết nối được upstream và trả 502. Đọc error log để thấy lỗi connect. Khởi động lại:

```bash
docker compose start admin
docker compose ps
```

Đợi healthcheck của admin đạt rồi thử lại.

### 12.4. Dừng một catalog replica

```bash
docker compose stop catalog-a
```

Gửi một số GET tới API và quan sát retry/passive failure:

```bash
for i in 1 2 3 4 5; do
  curl --noproxy '*' -sS \
    --resolve 'api.lab.test:18080:127.0.0.1' \
    http://api.lab.test:18080/api/products
done
```

Cấu hình `proxy_next_upstream` cho phép retry một số lỗi gateway. Nginx có thể thử peer còn lại sau khi peer đầu gặp lỗi. Quan sát upstream_addr/upstream_status để thấy nhiều attempt trong cùng request.

Open Source Nginx dùng cơ chế passive failure theo request; nó không tự thực hiện active health check toàn diện. Khi kiểm thử, thời điểm peer bị đánh dấu unavailable phụ thuộc `max_fails`/`fail_timeout` và trạng thái upstream. Cấu hình lab không đặt `max_fails`, vì vậy đừng giả định peer down sẽ bị loại khỏi pool ngay lập tức.

Khôi phục:

```bash
docker compose start catalog-a
```

### 12.5. Kiểm tra hostname sai

Gửi Host không tồn tại. Nếu request trả 404 từ default server, định tuyến hostname hoạt động như cấu hình. Nếu request đi tới app, kiểm tra server_name/default_server và Host header ở proxy phía trước.

### 12.6. Kiểm tra location sai

Gọi `/products` thay vì `/api/products` trên api virtual host. Request không khớp `/api/` nên không được chuyển tới catalog upstream; default location trong server block API cũng không được khai báo nên Nginx trả 404. Đây là lỗi route/location, không phải backend down.

## 13. Thay đổi cấu hình và reload an toàn

### 13.1. Xem cấu hình đang chạy

```bash
docker compose exec nginx nginx -T
```

Tìm server_name, location, upstream, proxy_pass, forwarded headers và access_log.

### 13.2. Sửa cấu hình

Chỉ thay đổi một mục tiêu mỗi lần. Ví dụ thêm route `/api/healthz` hoặc đổi timeout cho `/api/slow`. Trước khi reload, lưu diff của file nginx.conf.

### 13.3. Kiểm tra cú pháp

```bash
docker compose exec nginx nginx -t
```

Nếu test thất bại, không reload. Đọc lỗi chỉ ra file và dòng; sửa rồi chạy lại.

### 13.4. Reload Nginx trong container

```bash
docker compose exec nginx nginx -s reload
```

Reload yêu cầu master process đọc cấu hình mới và tạo worker mới. Worker cũ có thể hoàn tất request đang xử lý theo graceful shutdown.

### 13.5. Kiểm tra sau reload

Gọi lại ba hostname, kiểm tra request ID, route header, backend name, status và access log. Nếu kết quả xấu hơn, khôi phục file nginx.conf trước đó, chạy nginx -t và reload lại.

### 13.6. Phân biệt reload với recreate container

- `nginx -s reload` nạp lại cấu hình trong process hiện tại.
- `docker compose restart nginx` khởi động lại container/service.
- `docker compose up -d --force-recreate nginx` tạo lại container.

Nếu backend container bị recreate và nhận IP mới, Nginx có thể vẫn giữ địa chỉ mà nó resolve lúc load upstream config. Recreate/reload Nginx trong lab để nó resolve lại service names. Môi trường production có thể cần resolver runtime hoặc service discovery phù hợp với version/edition và kiến trúc.

## 14. Quan sát Docker network và DNS

### 14.1. Liệt kê network

```bash
docker compose ps
docker network ls
```

Xác định network do Compose project tạo. Dùng `docker network inspect` với network name lấy từ `docker network ls` để xem thành viên và địa chỉ.

### 14.2. Kiểm tra DNS từ Nginx container

```bash
docker compose exec nginx getent hosts web
docker compose exec nginx getent hosts catalog-a
docker compose exec nginx getent hosts catalog-b
docker compose exec nginx getent hosts admin
```

Các hostname service phải resolve trong Docker network. Nếu không resolve:

- Xác nhận service đang chạy.
- Xác nhận Nginx cùng network.
- Xem Docker network inspect.
- Xem container logs và Compose project.
- Recreate/reload Nginx nếu upstream address đã đổi.

### 14.3. Kiểm tra backend trực tiếp từ Nginx container

```bash
docker compose exec nginx wget -qO- http://catalog-a:3000/healthz
docker compose exec nginx wget -qO- http://catalog-b:3000/healthz
```

Nếu DNS resolve nhưng HTTP connect thất bại, kiểm tra backend process/listener, container health và network policy. Không cần publish port backend ra host để kiểm tra.

## 15. Mở rộng lab theo các tính năng Nginx

### 15.1. Thêm TLS/HTTPS

Để bật HTTPS trong lab:

1. Tạo thư mục `certs`.
2. Tạo certificate self-signed chỉ dùng cho lab.
3. Mount certificate và key read-only vào Nginx container.
4. Publish một port loopback riêng, ví dụ 18443.
5. Thêm listener `listen 443 ssl` vào các virtual host.
6. Cấu hình `ssl_certificate` và `ssl_certificate_key`.
7. Kiểm tra `nginx -t`, reload và test bằng curl với `--resolve` cùng `--cacert` hoặc trust certificate lab.

Ví dụ tạo certificate:

```bash
mkdir -p certs
openssl req -x509 -nodes -days 7 -newkey rsa:2048 \
  -keyout certs/lab.key \
  -out certs/lab.crt \
  -subj "/CN=web.lab.test" \
  -addext "subjectAltName=DNS:web.lab.test,DNS:api.lab.test,DNS:admin.lab.test"
```

Đây là certificate thử nghiệm. Không dùng private key self-signed này trong production. Production cần certificate từ CA phù hợp, renewal và secret management.

### 15.2. Thêm WebSocket

WebSocket cần chuyển tiếp Upgrade/Connection và thường có timeout dài hơn HTTP request thông thường. Trong `http` context, khai báo map:

```nginx
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}
```

Trong location WebSocket:

```nginx
location /ws/ {
    proxy_pass http://websocket_backend;
    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection $connection_upgrade;
    proxy_read_timeout 1h;
}
```

Chỉ thêm route này khi có backend WebSocket thực sự. Kiểm tra handshake 101, ping/pong, idle timeout và behavior khi drain backend.

### 15.3. Thêm cache cho API GET

Có thể tạo cache zone trong `http` context và bật cache có chọn lọc cho endpoint đọc:

```nginx
proxy_cache_path /var/cache/nginx levels=1:2
    keys_zone=catalog_cache:10m
    max_size=100m
    inactive=10m;

location /api/public/ {
    proxy_cache catalog_cache;
    proxy_cache_methods GET HEAD;
    proxy_cache_valid 200 30s;
    proxy_cache_bypass $http_authorization;
    proxy_no_cache $http_authorization;
    add_header X-Cache-Status $upstream_cache_status always;
    proxy_pass http://catalog_backend;
}
```

Ví dụ cần được rà soát theo cache policy thực tế. Không cache response cá nhân hóa hoặc dữ liệu có Authorization nếu chưa thiết kế cache key và bypass/no-cache rules đầy đủ. Test HIT/MISS/BYPASS và xác nhận không rò dữ liệu giữa user.

### 15.4. Thêm rate limiting

Khai báo zone trong `http` context:

```nginx
limit_req_zone $binary_remote_addr zone=api_rate:10m rate=5r/s;
```

Áp dụng vào location API:

```nginx
location /api/ {
    limit_req zone=api_rate burst=10 nodelay;
    proxy_pass http://catalog_backend;
}
```

Các con số chỉ là ví dụ. Khi Nginx đứng sau load balancer, phải cấu hình trusted real IP đúng trước khi dùng client address làm key. Zone này là shared memory trong một Nginx instance, không tự tạo quota toàn cụm.

### 15.5. Thêm gRPC

Với backend gRPC, Nginx cần module gRPC và HTTP/2 theo kiến trúc triển khai. Ví dụ:

```nginx
location / {
    grpc_pass grpc://grpc_backend;
}
```

`grpc_backend` phải là upstream group có server gRPC. Nếu dùng TLS tới upstream, cấu hình gRPC TLS và certificate verification theo module/documentation của phiên bản đang triển khai. Kiểm thử unary RPC, streaming RPC, deadline và status code.

### 15.6. Bổ sung distributed tracing

Để chuyển từ request ID sang distributed tracing:

- Instrument từng ứng dụng để tạo span.
- Propagate W3C `traceparent` và `tracestate` theo chuẩn.
- Gửi spans tới OpenTelemetry Collector.
- Dùng trace ID để tìm span qua edge, gateway và application.
- Giữ request ID trong log để đối chiếu.
- Không dùng trace ID làm label metric có cardinality cao.

Một request ID đơn lẻ không tạo ra distributed trace. Cần SDK/agent hoặc instrumentation tương ứng trong các ứng dụng.

## 16. Bảng kiểm thử nghiệm thu

| Kiểm thử | Cách thực hiện | Kết quả mong đợi |
| --- | --- | --- |
| Nginx health | GET `/healthz` | 200 từ default server |
| Web virtual host | Host `web.lab.test` | Backend `web` |
| API virtual host | Host `api.lab.test` | Backend catalog-a hoặc catalog-b |
| Admin virtual host | Host `admin.lab.test` | Backend `admin` |
| Unknown host | Host không khai báo | 404 từ default server |
| API path | GET `/api/products` | Request tới catalog upstream |
| Round robin | Gửi nhiều GET | Cả hai catalog replica nhận request |
| Request ID | Đọc response và logs | ID trùng giữa Nginx/backend |
| Forwarded headers | Đọc JSON body | Host/scheme/client metadata phù hợp |
| Backend 500 | GET `/api/fail` | 500 từ application |
| Backend chậm | GET `/api/slow` | 200 sau delay; timing tăng |
| Backend down | Stop admin rồi GET admin host | 502 và error log connect failure |
| DNS | getent hosts trong Nginx | Resolve được service names |
| Config syntax | nginx -t | Syntax test pass |
| Config routing | nginx -T | Đúng server/location/upstream |
| Reload | Thay config, test và reload | Request dùng config mới |
| TLS mở rộng | HTTPS với certificate lab | Handshake và hostname đúng |
| WebSocket mở rộng | WebSocket client | Handshake 101 và stream ổn định |
| Cache mở rộng | Gọi endpoint cacheable hai lần | HIT/MISS đúng policy |
| Rate limit mở rộng | Gửi burst | Behavior theo rate/burst |
| gRPC mở rộng | Unary/stream test | RPC status và deadline đúng |

## 17. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Nginx container không healthy | Config lỗi hoặc health endpoint không hoạt động | docker compose logs nginx, nginx -t |
| Backend unhealthy | Node process lỗi hoặc healthcheck sai | docker compose logs service |
| Tất cả hostname vào một app | Host header sai hoặc server_name không khớp | curl -v, nginx -T |
| Unknown host trả app thay vì 404 | Default server hoặc server block sai | Kiểm tra listen/default_server |
| API trả 404 | URI không khớp location hoặc backend route | Access log, app path, proxy_pass URI |
| API trả 502 | Backend không listen, DNS hoặc connection failure | Error log, getent, wget/curl từ Nginx |
| API trả 504 | Backend không phản hồi kịp | upstream timing, proxy_read_timeout, app log |
| Chỉ một catalog replica nhận request | Replica khác unhealthy hoặc request volume thấp | docker compose ps/logs, upstream_addr |
| Backend log không có request ID | Header chưa được set hoặc request chưa tới backend | proxy_set_header, access log |
| X-Forwarded-For không đúng | Proxy chain hoặc real IP trust chưa cấu hình | Header tại từng hop, trusted CIDR |
| DNS resolve IP cũ | Backend container đã recreate | getent, docker inspect, reload Nginx |
| Nginx không nạp config mới | Chưa reload hoặc reload thất bại | nginx -t, error log, nginx -T |
| Request ID khác nhau | Client ID không bị ghi đè hoặc app log nhầm header | proxy_set_header và application code |
| 500 bị nhầm thành 502 | Application trả 500, Nginx chỉ chuyển tiếp | upstream_status và backend log |
| Healthcheck pass nhưng API lỗi | Health endpoint không kiểm tra route/dependency | Gọi route thật và kiểm tra backend |
| Cache trả dữ liệu cũ | Validity/key/bypass policy | X-Cache-Status, cache key |
| 429 ngoài dự kiến | Key theo IP, NAT hoặc burst policy | real IP, limit_req_status, rate/burst |
| WebSocket đóng sớm | Upgrade headers hoặc timeout | Handshake, connection headers, ping/pong |
| gRPC không kết nối | Module/protocol/TLS/deadline | Nginx build, HTTP/2, gRPC client test |

### 17.1. Trình tự điều tra

1. Lưu một request mẫu và X-Request-ID.
2. Xác nhận hostname, port và URI client gửi.
3. Xác nhận Nginx nhận request ở listener đúng.
4. Đọc access log và error log cùng thời điểm.
5. Kiểm tra server_name và location match bằng nginx -T.
6. Kiểm tra upstream_addr/upstream_status.
7. Resolve service name từ Nginx container.
8. Gọi health endpoint backend từ Nginx container.
9. Tìm request ID trong application log.
10. Đối chiếu response status và timing.
11. Thay đổi một cấu hình nhỏ, chạy nginx -t và reload.
12. Test lại cùng request và ghi kết quả.

## 18. Dọn dẹp môi trường

Khi đã lưu kết quả thực hành:

```bash
docker compose down
```

Lệnh này dừng và xóa các container/network do Compose project tạo; nó không xóa file source lab trong thư mục hiện tại.

Không dùng `docker system prune` trên máy dùng chung vì có thể xóa image, cache hoặc resource của workload khác.

Nếu muốn dựng lại từ đầu:

```bash
docker compose up -d
```

Sau đó chạy lại healthcheck, nginx -t và các smoke tests.

## 19. Bài tập mở rộng

### Bài 1 — Thêm ứng dụng thứ tư

Thêm service `reports` với APP_NAME=reports. Tạo upstream và virtual host `reports.lab.test`. Kiểm tra service không publish port ra host nhưng Nginx vẫn truy cập được.

### Bài 2 — Path-based routing

Trên một virtual host, tạo `/api/` tới catalog backend và `/admin/` tới admin backend. Kiểm tra URI backend nhận được khi proxy_pass có URI và không có URI.

### Bài 3 — Cân bằng tải

Gửi ít nhất 20 request tới catalog. Đếm số request mỗi replica nhận được. Dừng một replica, quan sát retry và passive failure; sau đó khôi phục và đánh giá thời gian peer trở lại.

### Bài 4 — Theo dấu request

Lấy một request ID và tìm nó trong response header, Nginx access log và backend log. Viết sơ đồ đường đi gồm listener, server block, location, upstream và backend.

### Bài 5 — Tạo lỗi 502 và 504

Dừng admin để tạo lỗi kết nối. Giảm proxy_read_timeout dưới delay của `/slow` để tạo 504. Phân biệt hai lỗi bằng error log và upstream timing.

### Bài 6 — Bật TLS

Tạo certificate lab có SAN cho cả ba hostname. Publish HTTPS loopback port, cấu hình SNI và kiểm tra certificate. Giải thích vì sao certificate self-signed chỉ dùng trong lab.

### Bài 7 — Thêm WebSocket

Dựng một WebSocket backend, cấu hình Upgrade/Connection và kiểm thử handshake, idle timeout, reconnect khi backend restart.

### Bài 8 — Cache và quyền riêng tư

Tạo endpoint public có thể cache và endpoint cá nhân hóa không được cache. Kiểm tra cache status và chứng minh response của user này không được trả cho user khác.

### Bài 9 — Rate limit

Áp dụng limit_req cho API. Test rate, burst và nodelay. Mô phỏng nhiều client chung NAT và đề xuất key phù hợp với identity model.

### Bài 10 — gRPC

Thêm một gRPC backend, cấu hình grpc_pass và test unary/streaming. Ghi nhận deadline, status và TLS behavior.

### Bài 11 — Tracing

Instrument backend bằng OpenTelemetry, propagate traceparent và gửi trace tới Collector. Tìm một trace theo trace ID, rồi đối chiếu với request ID trong Nginx logs.

### Bài 12 — Viết incident report

Tạo incident report cho tình huống API trả 502 sau khi catalog-b bị dừng. Bao gồm request ID, upstream attempts, error log, giả thuyết, hành động khôi phục và kết quả.

### Tiêu chí nghiệm thu

- Dựng được Compose project với một Nginx và nhiều backend.
- Định tuyến đúng ba virtual host theo hostname.
- Định tuyến API theo location và giữ URI đúng như thiết kế.
- Quan sát được request phân phối tới hai catalog replica.
- Forward request ID và các header cần thiết tới backend.
- Ghép được một request qua response, access log và application log.
- Tạo và chẩn đoán được lỗi 404, 500, 502 và 504.
- Kiểm tra được Docker DNS và kết nối nội bộ từ Nginx.
- Kiểm tra config trước reload và xác minh sau thay đổi.
- Dọn môi trường lab mà không ảnh hưởng workload khác.

## 20. Tài liệu tham khảo chính thức

- [NGINX Beginner's Guide](https://nginx.org/en/docs/beginners_guide.html): cấu trúc cấu hình, server và location.
- [NGINX HTTP Core Module](https://nginx.org/en/docs/http/ngx_http_core_module.html): server_name, location, return, root và các directive HTTP.
- [NGINX HTTP Proxy Module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): proxy_pass, proxy headers, buffering và timeout.
- [NGINX Upstream Module](https://nginx.org/en/docs/http/ngx_http_upstream_module.html): upstream groups, load balancing và keepalive.
- [NGINX Logging](https://nginx.org/en/docs/http/ngx_http_log_module.html): access_log, log_format và request variables.
- [NGINX SSL Module](https://nginx.org/en/docs/http/ngx_http_ssl_module.html): TLS listener, certificate và SNI.
- [NGINX WebSocket Proxying](https://nginx.org/en/docs/http/websocket.html): Upgrade và Connection headers.
- [NGINX gRPC Module](https://nginx.org/en/docs/http/ngx_http_grpc_module.html): grpc_pass và gRPC upstream.
- [NGINX Limit Req Module](https://nginx.org/en/docs/http/ngx_http_limit_req_module.html): rate limiting.
- [Docker Compose Networking](https://docs.docker.com/compose/how-tos/networking/): service discovery và network giữa các container.
- [Docker Compose Services](https://docs.docker.com/reference/compose-file/services/): service, healthcheck, expose và depends_on.
- [W3C Trace Context](https://www.w3.org/TR/trace-context/): traceparent và tracestate.
- [OpenTelemetry Documentation](https://opentelemetry.io/docs/): instrumentation, context propagation và Collector.
