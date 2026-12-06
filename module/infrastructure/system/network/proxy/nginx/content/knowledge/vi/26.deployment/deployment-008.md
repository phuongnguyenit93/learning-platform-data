# Triển khai Nginx bằng Docker Compose cùng ứng dụng phía sau

## 1. Mục tiêu triển khai

Khi triển khai một ứng dụng web, Nginx thường đứng trước application container để nhận kết nối từ bên ngoài, phục vụ static content hoặc chuyển request tới backend. Docker Compose giúp khai báo Nginx, ứng dụng, network, port, volume, health check và chính sách restart trong cùng một cấu hình có thể kiểm soát bằng version control.

Trong module **NETWORK_PROXY_NGINX**, bài này thực hành dựng một stack gồm Nginx reverse proxy và một ứng dụng Node.js nhỏ. Nginx nhận traffic trên host port, tra cứu backend bằng tên service trong mạng Compose, chuyển tiếp request và ghi access log có request ID. Docker Compose quản lý vòng đời container và chỉ khởi động Nginx sau khi health check của ứng dụng đạt.

Sau bài học, người học có thể:

- Tổ chức thư mục cho Compose, Nginx config và application image.
- Khai báo service, network, expose/ports, volume, health check và dependency.
- Cấu hình Nginx làm reverse proxy tới backend qua DNS service name.
- Khởi chạy, kiểm tra, xem log, scale backend và cập nhật cấu hình.
- Phân biệt liveness của Nginx với readiness của ứng dụng.
- Triển khai thay đổi có kiểm tra, rollback và bảo vệ cấu hình/secrets.

## 2. Kiến trúc tổng thể

Stack lab có hai service:

- `nginx`: public entry point trên host port `8080`, nhận request và proxy vào mạng Compose.
- `app`: application container lắng nghe port `3000`, chỉ được truy cập từ các service trong network nội bộ.

Client không gọi trực tiếp port `3000` của ứng dụng. Compose chỉ `expose` port này trong mạng container; Nginx là service duy nhất publish port lên host. Cách tổ chức này giữ backend ở phía trong network và tập trung TLS, routing, access policy và logging tại reverse proxy.

~~~mermaid
flowchart LR
    C["Browser / curl"] -->|"127.0.0.1:8080"| N["Nginx container"]
    N -->|"app:3000"| A["Node.js app container"]
    N -->|"access/error logs"| O["Docker logs"]
    A -->|"stdout/stderr"| O
    D["Docker Compose"] -. "network, health, lifecycle" .-> N
    D -. "network, health, lifecycle" .-> A
~~~

## 3. Cấu trúc thư mục

Tạo một thư mục triển khai có cấu trúc:

~~~text
nginx-compose-demo/
├── compose.yaml
├── app/
│   ├── Dockerfile
│   ├── server.js
│   └── healthcheck.js
└── nginx/
    └── nginx.conf
~~~

- `compose.yaml` mô tả các container và kết nối.
- `app/Dockerfile` đóng gói ứng dụng.
- `app/server.js` là backend mẫu.
- `app/healthcheck.js` kiểm tra ứng dụng trong container.
- `nginx/nginx.conf` cấu hình virtual host và reverse proxy.

Lưu các file này trong cùng repository với quy trình triển khai để có thể review diff và quay lại phiên bản trước.

## 4. Tạo ứng dụng backend mẫu

### 4.1. Application server

Tạo `app/server.js`:

~~~javascript
const http = require("node:http");

const appName = process.env.APP_NAME || "compose-backend";

const server = http.createServer((req, res) => {
  if (req.url === "/healthz") {
    res.writeHead(200, { "content-type": "text/plain" });
    res.end("ok\n");
    return;
  }

  const payload = {
    app: appName,
    method: req.method,
    url: req.url,
    requestId: req.headers["x-request-id"] || null,
    forwardedFor: req.headers["x-forwarded-for"] || null,
    forwardedProto: req.headers["x-forwarded-proto"] || null
  };

  res.writeHead(200, { "content-type": "application/json" });
  res.end(JSON.stringify(payload));
});

server.listen(3000, "0.0.0.0", () => {
  console.log(appName + " listening on :3000");
});

process.on("SIGTERM", () => {
  server.close(() => process.exit(0));
});
~~~

Ứng dụng lắng nghe trên `0.0.0.0` để nhận kết nối từ Nginx container. Nếu chỉ bind `127.0.0.1`, ứng dụng sẽ chỉ nhận kết nối nội bộ trong chính container và Nginx không thể truy cập qua network Compose.

Endpoint `/healthz` trả 200 khi process có thể nhận và xử lý HTTP request. Các route còn lại trả JSON để quan sát method, URL, request ID và forwarded headers mà Nginx chuyển tới.

### 4.2. Health check script

Tạo `app/healthcheck.js`:

~~~javascript
const http = require("node:http");

const request = http.get("http://127.0.0.1:3000/healthz", (response) => {
  response.resume();
  process.exit(response.statusCode === 200 ? 0 : 1);
});

request.setTimeout(2000, () => {
  request.destroy(new Error("health check timeout"));
});

request.on("error", () => process.exit(1));
~~~

Docker health check xem exit code `0` là healthy và exit code khác `0` là unhealthy. Script này gọi trực tiếp ứng dụng trong cùng container, không phụ thuộc Nginx hoặc đường mạng bên ngoài.

### 4.3. Dockerfile

Tạo `app/Dockerfile`:

~~~dockerfile
FROM node:22-alpine

WORKDIR /app

ENV NODE_ENV=production

COPY --chown=node:node server.js healthcheck.js ./

USER node

EXPOSE 3000

CMD ["node", "server.js"]
~~~

Image dùng user `node` để chạy ứng dụng, không cần quyền root. `EXPOSE` mô tả port mà ứng dụng lắng nghe trong container; nó không tự publish port ra host.

Với production, pin image theo version cụ thể hoặc digest đã được kiểm tra, cập nhật base image theo lịch bảo mật và quét image trước khi release. Tag `node:22-alpine` trong bài là ví dụ để dựng lab.

## 5. Cấu hình Nginx reverse proxy

Tạo `nginx/nginx.conf`:

~~~nginx
user nginx;

worker_processes auto;

events {
    worker_connections 1024;
}

http {
    include       /etc/nginx/mime.types;
    default_type  application/octet-stream;

    log_format main escape=json
        '{'
          '"time":"$time_iso8601",'
          '"request_id":"$request_id",'
          '"host":"$host",'
          '"method":"$request_method",'
          '"uri":"$uri",'
          '"status":$status,'
          '"request_time":$request_time,'
          '"upstream_addr":"$upstream_addr",'
          '"upstream_status":"$upstream_status",'
          '"upstream_response_time":"$upstream_response_time"'
        '}';

    access_log /dev/stdout main;
    error_log  /dev/stderr warn;

    resolver 127.0.0.11 valid=10s ipv6=off;

    upstream app_backend {
        zone app_backend 64k;
        server app:3000 resolve;
        keepalive 16;
    }

    server {
        listen 8080;
        server_name _;

        location = /nginx-healthz {
            access_log off;
            return 204;
        }

        location = /readyz {
            proxy_http_version 1.1;
            proxy_set_header Connection "";
            proxy_set_header Host $host;
            proxy_set_header X-Request-ID $request_id;
            proxy_pass http://app_backend/healthz;
        }

        location / {
            proxy_http_version 1.1;
            proxy_set_header Connection "";
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_set_header X-Request-ID $request_id;

            proxy_connect_timeout 3s;
            proxy_send_timeout 30s;
            proxy_read_timeout 30s;

            proxy_pass http://app_backend;
        }
    }
}
~~~

### 5.1. Vì sao dùng service name `app`?

Compose tạo DNS nội bộ cho các service trên cùng network. Nginx có thể kết nối backend bằng `app:3000`; không cần ghi IP container vì IP có thể thay đổi khi container được tạo lại.

Trong ví dụ, `resolver 127.0.0.11` là DNS resolver tích hợp của Docker Engine bên trong container. Cặp `zone` và `server app:3000 resolve` cho phép Nginx cập nhật địa chỉ upstream theo DNS. Tham số `resolve` trong upstream server có ở Nginx Open Source từ phiên bản 1.27.3; cần kiểm tra version của image thực tế. Nếu dùng Nginx cũ hơn, có thể bỏ `resolve` và restart/reload Nginx sau khi backend container được thay thế để phân giải lại tên service.

### 5.2. Tách liveness và readiness

`/nginx-healthz` trả 204 trực tiếp từ Nginx. Nó xác nhận worker có thể phục vụ request nội bộ, nhưng không kiểm tra backend.

`/readyz` được proxy tới `/healthz` của ứng dụng. Nếu backend không truy cập được, request này sẽ thất bại hoặc trả lỗi upstream. Dùng hai endpoint riêng giúp phân biệt Nginx process còn sống với đường đi tới application đang sẵn sàng.

### 5.3. Giữ kết nối upstream

`proxy_http_version 1.1` và `proxy_set_header Connection ""` cho phép upstream keepalive hoạt động cùng directive `keepalive` trong upstream group. Nếu bỏ qua phần này, Nginx có thể đóng kết nối upstream sau mỗi request và tạo thêm chi phí TCP handshake.

`proxy_pass http://app_backend;` không có URI suffix nên giữ nguyên URI request khi chuyển tiếp. Location `/readyz` dùng `proxy_pass http://app_backend/healthz;` để chuyển endpoint bên ngoài tới health path nội bộ của app.

### 5.4. Request ID và log

Nginx tạo `$request_id`, gửi tới backend qua `X-Request-ID` và ghi nó trong access log. Backend mẫu trả ID trong JSON response để dễ kiểm tra. Trong ứng dụng thực tế, cần ghi ID này trong application log để nối một request qua các service.

## 6. Khai báo Docker Compose

Tạo file `compose.yaml` ở thư mục gốc:

~~~yaml
services:
  app:
    build:
      context: ./app
    environment:
      APP_NAME: compose-backend
    expose:
      - "3000"
    healthcheck:
      test: ["CMD", "node", "/app/healthcheck.js"]
      interval: 10s
      timeout: 3s
      retries: 5
      start_period: 5s
    restart: unless-stopped
    networks:
      - proxy_net

  nginx:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8080:8080"
    volumes:
      - ./nginx/nginx.conf:/etc/nginx/nginx.conf:ro
    depends_on:
      app:
        condition: service_healthy
    healthcheck:
      test:
        - CMD-SHELL
        - wget -q -O /dev/null http://127.0.0.1:8080/nginx-healthz || exit 1
      interval: 10s
      timeout: 3s
      retries: 5
      start_period: 5s
    restart: unless-stopped
    networks:
      - proxy_net

networks:
  proxy_net:
    driver: bridge
~~~

### 6.1. Ý nghĩa các trường

| Cấu hình | Vai trò |
| --- | --- |
| `build.context` | Thư mục chứa Dockerfile và source để build app image |
| `environment` | Truyền cấu hình runtime không bí mật cho ứng dụng |
| `expose` | Mô tả port nội bộ của app, không publish ra host |
| `ports` | Publish Nginx ra loopback host trên port 8080 |
| `volumes` | Mount Nginx config chỉ đọc vào container |
| `depends_on.condition: service_healthy` | Chờ app health check thành công trước khi tạo/start Nginx |
| `healthcheck` | Kiểm tra process/service theo chu kỳ và đánh dấu trạng thái container |
| `restart` | Khởi động lại container khi process thoát theo chính sách |
| `networks` | Đặt hai service vào cùng mạng bridge riêng |

Không khai báo `container_name` để Compose có thể tạo nhiều replica của service `app`. Nếu gán tên container cố định, việc scale service thường bị hạn chế do xung đột tên.

### 6.2. `depends_on` không thay thế retry của ứng dụng

`condition: service_healthy` giúp Compose chờ health check của app đạt trước khi khởi động Nginx trong lần `up` ban đầu. Nó không bảo đảm backend sẽ luôn khỏe sau đó và không tự khởi động lại Nginx khi app mất kết nối.

Ứng dụng và proxy vẫn cần timeout, retry policy có giới hạn và khả năng phục hồi khi backend restart. Nginx phải xử lý được tình huống upstream tạm thời không sẵn sàng sau khi toàn stack đã khởi động.

### 6.3. Giới hạn host port

Ví dụ bind `127.0.0.1:8080:8080` chỉ cho phép truy cập từ loopback host. Cách này phù hợp khi một load balancer hoặc reverse proxy khác trên cùng host đứng phía trước.

Nếu muốn lab truy cập từ máy khác, có thể bind host port ra interface phù hợp, nhưng phải thêm firewall và chính sách truy cập. Trong production, chỉ publish các port cần thiết và không publish port của backend nếu không có yêu cầu rõ ràng.

## 7. Khởi chạy và xác minh stack

### 7.1. Kiểm tra Docker Compose

Xác nhận Docker Engine và Compose plugin hoạt động:

~~~bash
docker version
docker compose version
~~~

Lệnh trong bài dùng cú pháp Compose plugin `docker compose`. Nếu máy chỉ có binary legacy `docker-compose`, cần cài hoặc dùng phiên bản tương thích với Compose Specification.

### 7.2. Validate cấu hình trước khi chạy

Từ thư mục chứa `compose.yaml`:

~~~bash
docker compose config
~~~

Lệnh này parse và chuẩn hóa Compose model, giúp phát hiện YAML sai cú pháp, biến chưa được khai báo hoặc cấu hình không hợp lệ. Output có thể chứa giá trị environment đã nội suy; không chia sẻ output nếu file có secret.

Kiểm tra Nginx config sau khi container đã được tạo:

~~~bash
docker compose run --rm nginx nginx -t
~~~

Lệnh `run` tạo container one-off từ service image và mount, chạy kiểm tra cú pháp rồi xóa container tạm. Nó không thay thế việc kiểm tra Nginx đang chạy sau khi deploy.

### 7.3. Build và khởi động

~~~bash
docker compose up -d --build
docker compose ps
~~~

`up -d --build` build app image nếu cần và chạy các service ở chế độ nền. Kiểm tra cả trạng thái `Up` và health status; container đang `Up` chưa chắc ứng dụng đã sẵn sàng.

### 7.4. Gửi request qua Nginx

~~~bash
curl -i http://127.0.0.1:8080/
curl -i http://127.0.0.1:8080/readyz
curl -i http://127.0.0.1:8080/nginx-healthz
~~~

Kết quả mong đợi:

- `/` trả JSON từ backend, có trường `app`, `method`, `url` và `requestId`.
- `/readyz` trả 200 nếu Nginx kết nối được app health endpoint.
- `/nginx-healthz` trả 204 khi Nginx tự phục vụ được endpoint nội bộ.

Trong JSON response của `/`, `requestId` phải có giá trị do Nginx tạo và `forwardedProto` thường là `http` trong lab này.

### 7.5. Kiểm tra log

~~~bash
docker compose logs --tail=100 nginx app
docker compose logs -f nginx
~~~

Access log và error log của Nginx đi ra stdout/stderr, vì vậy có thể xem bằng `docker compose logs`. Ứng dụng cũng ghi startup message ra stdout. Dùng `Ctrl+C` để thoát chế độ follow log; thao tác này không dừng container.

### 7.6. Kiểm tra từ trong mạng Compose

~~~bash
docker compose exec nginx nginx -v
docker compose exec nginx nginx -t
docker compose exec nginx wget -q -O - http://app:3000/healthz
~~~

Lệnh cuối xác minh DNS service discovery và kết nối từ Nginx container tới app container. Nếu request từ host thành công nhưng lệnh nội bộ thất bại, kiểm tra network attachment, service name, port lắng nghe và health của app.

## 8. Scale backend và DNS trong Compose

### 8.1. Tăng số replica

Compose có thể tạo nhiều container cho cùng service:

~~~bash
docker compose up -d --scale app=2
docker compose ps
~~~

Nginx upstream dùng tên service `app` và DNS resolver Docker để nhận các địa chỉ backend. Với Nginx Open Source từ 1.27.3 trở lên, `server app:3000 resolve` cùng shared-memory `zone` cho phép cập nhật địa chỉ khi DNS thay đổi. Gửi nhiều request để quan sát response có thể đến từ các replica khác nhau nếu Compose DNS trả về nhiều địa chỉ.

Không đặt `container_name` cố định cho service cần scale. Cũng không giả định Compose tự cung cấp autoscaling; số replica phải được người vận hành hoặc nền tảng điều phối thay đổi.

### 8.2. DNS cache và container recreation

IP của container có thể thay đổi sau khi recreate. Nếu Nginx phân giải service name một lần lúc khởi động rồi giữ IP cũ, request sau khi app được thay thế có thể gặp lỗi kết nối.

Có hai hướng:

- Dùng Nginx Open Source `resolve` (từ 1.27.3) với `resolver` và upstream `zone` như cấu hình lab.
- Với phiên bản cũ không hỗ trợ, reload/restart Nginx sau khi backend được tạo lại để phân giải service name lần nữa, hoặc dùng một service discovery/LB có địa chỉ ổn định.

`valid=10s` trong resolver ví dụ là khoảng thời gian Nginx dùng để cache DNS response. Điều chỉnh theo nhu cầu hội tụ và tải DNS; TTL ngắn hơn không tự sửa được DNS/network không ổn định.

### 8.3. Thử quan sát load balancing

~~~bash
for i in $(seq 1 10); do
    curl -sS http://127.0.0.1:8080/
    echo
done
~~~

Để phân biệt replica, có thể đặt `APP_NAME` khác nhau cho các container trong một lab riêng hoặc sửa app trả hostname container. Trong Compose service được scale, environment chung của service thường giống nhau; vì vậy trường `app` trong ví dụ không nhất thiết phân biệt được replica.

## 9. Cập nhật cấu hình Nginx

### 9.1. Thay đổi file được mount

File `nginx/nginx.conf` được bind mount read-only. Sửa file trên host sẽ làm nội dung file trong container thay đổi, nhưng Nginx đang chạy không tự đọc lại file.

Quy trình:

1. Sửa config trên host và review diff.
2. Kiểm tra cú pháp trong container đang chạy.
3. Chỉ reload nếu `nginx -t` thành công.
4. Gửi request smoke test và xem error log.

~~~bash
docker compose exec nginx nginx -t
docker compose exec nginx nginx -s reload
curl -i http://127.0.0.1:8080/
~~~

Reload khiến Nginx master kiểm tra và áp dụng cấu hình mới; worker cũ hoàn tất request đang xử lý theo cơ chế graceful shutdown. Nếu cấu hình mới không hợp lệ, `nginx -t` thất bại và không nên reload.

### 9.2. Khôi phục config lỗi

Nếu sửa file xong mà `nginx -t` thất bại:

- Không reload cấu hình lỗi.
- Khôi phục file từ commit/backup đã biết tốt.
- Chạy lại `nginx -t`.
- Chỉ reload sau khi kiểm tra thành công.
- Gửi request thử và kiểm tra log.

Nếu file được mount trực tiếp từ host, container vẫn nhìn thấy nội dung file đã sửa. Việc Nginx chưa reload không có nghĩa file trên đĩa đã tự quay lại phiên bản cũ.

## 10. Cập nhật ứng dụng và chiến lược release

### 10.1. Build image mới

Trong môi trường lab dùng local build:

~~~bash
docker compose build app
docker compose up -d --no-deps app
docker compose ps
~~~

`build app` tạo image từ source hiện tại. `up -d --no-deps app` cập nhật service app mà không yêu cầu Compose khởi động lại các dependency. Kiểm tra health status và gọi `/readyz` qua Nginx sau khi cập nhật.

Trong production, nên build image trong CI, scan và publish lên registry với tag bất biến hoặc digest. Compose file khi deploy tham chiếu image đã được phát hành, thay vì build source trực tiếp trên máy production.

Ví dụ khai báo image đã build:

~~~yaml
services:
  app:
    image: registry.example.com/team/app:2026.12.06-1
~~~

Tag ví dụ chỉ minh họa quy ước; thay bằng registry, version và digest thực tế của tổ chức.

### 10.2. Compose không tự cung cấp rolling deployment

Docker Compose phù hợp cho một host hoặc stack nhỏ. Khi thay image của service, Compose có thể phải recreate container. Compose không cung cấp cơ chế rolling update có bảo đảm zero-downtime như một orchestrator chuyên dụng.

Nếu cần release không gián đoạn:

- Chạy nhiều backend instance và bảo đảm instance còn lại phục vụ được khi một instance bị thay.
- Dùng load balancer/orchestrator hỗ trợ rollout và readiness gating.
- Có thể triển khai blue-green bằng hai service pool riêng, kiểm tra pool mới rồi chuyển traffic qua Nginx.
- Giữ tương thích ngược giữa application version và schema database trong giai đoạn chuyển tiếp.

Scale một service lên nhiều replica không tự bảo đảm Compose sẽ rollout từng replica theo chiến lược an toàn. Kiểm tra hành vi recreate của phiên bản Compose và có kế hoạch maintenance nếu không có orchestrator.

### 10.3. Thứ tự release gợi ý

1. Build và scan image mới trong CI.
2. Kiểm tra config Nginx và Compose bằng validation trong pipeline.
3. Deploy backend mới theo chiến lược đã chọn.
4. Chờ health/readiness đạt và chạy smoke test trực tiếp tới backend.
5. Chuyển traffic qua Nginx hoặc cập nhật route nếu dùng blue-green.
6. Theo dõi 5xx, latency, upstream failures và resource metrics.
7. Hoàn tất release hoặc rollback nếu SLI vượt ngưỡng.

Không chạy migration phá vỡ tương thích trước khi mọi instance cũ đã ngừng sử dụng schema cũ. Dùng expand/contract migration nếu cần triển khai nhiều version song song.

## 11. Rollback

### 11.1. Rollback cấu hình Nginx

Nếu config mới gây lỗi:

1. Khôi phục commit hoặc file config đã biết tốt.
2. Chạy `docker compose exec nginx nginx -t`.
3. Reload Nginx.
4. Gửi smoke test tới route quan trọng.
5. Kiểm tra access/error log và upstream status.

Giữ bản config trước release trong version control. Không chỉ sửa nóng trong container vì thay đổi đó có thể mất khi container được recreate.

### 11.2. Rollback application image

Nếu dùng image tag bất biến, đổi Compose file về tag/digest trước đó, pull image và recreate app service:

~~~bash
docker compose pull app
docker compose up -d --no-deps app
docker compose ps
~~~

Sau rollback, xác minh health check app và gọi `/readyz` qua Nginx. Nếu app mới đã chạy migration database không tương thích ngược, rollback image đơn thuần có thể không đủ; phải có kế hoạch phục hồi dữ liệu/migration riêng.

### 11.3. Khi nào cần rollback?

Xác định trước release các điều kiện dừng, ví dụ:

- 5xx ratio tăng vượt SLO.
- p95/p99 latency vượt ngưỡng trong thời gian đã xác định.
- Health check liên tục fail hoặc số replica healthy giảm.
- Upstream timeout/connection failure tăng bất thường.
- Resource utilization chạm giới hạn và tiếp tục tăng.

Không đặt ngưỡng chỉ dựa trên ví dụ. Dùng baseline và SLO của dịch vụ để chọn tiêu chí.

## 12. Bật TLS/HTTPS cho Nginx trong Compose

Trong lab ban đầu, HTTP chỉ bind vào loopback host. Khi Nginx trực tiếp nhận traffic HTTPS, cần mount certificate/key vào container và thêm listener TLS.

### 12.1. Mount certificate read-only

Thêm volume vào service `nginx` trong `compose.yaml`:

~~~yaml
services:
  nginx:
    ports:
      - "80:8080"
      - "443:8443"
    volumes:
      - ./nginx/nginx.conf:/etc/nginx/nginx.conf:ro
      - ./certs:/etc/nginx/certs:ro
~~~

Khối port này thay cho mapping loopback `127.0.0.1:8080:8080` của lab khi cần publish HTTP/HTTPS trên host. Nếu TLS chỉ được terminate ở load balancer phía trước, giữ listener nội bộ phù hợp và không cần publish port TLS tại Nginx.

Thư mục `certs` trên host phải chứa `fullchain.pem` và `privkey.pem`. Không commit private key vào Git hoặc bake key vào image. Trong production, lấy certificate từ secret manager hoặc hệ thống cấp phát/renew certificate và cấp quyền đọc tối thiểu cho Nginx.

### 12.2. Thêm server block HTTPS

Trong context `http` của Nginx, thêm server block:

~~~nginx
server {
    listen 8443 ssl;
    server_name app.example.test;

    ssl_certificate     /etc/nginx/certs/fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/privkey.pem;
    ssl_protocols TLSv1.2 TLSv1.3;

    location / {
        proxy_http_version 1.1;
        proxy_set_header Connection "";
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Request-ID $request_id;
        proxy_pass http://app_backend;
    }
}
~~~

Kiểm tra certificate chain, hostname/SAN, thời hạn và quyền đọc private key. Sau khi mount certificate và cập nhật config, chạy `nginx -t` rồi reload. Nếu certificate được renew bằng cách thay file, Nginx cần reload để nạp certificate/key mới.

### 12.3. Chuyển HTTP sang HTTPS

Nếu muốn redirect HTTP, thay phần xử lý request thông thường của server HTTP bằng:

~~~nginx
server {
    listen 8080;
    server_name app.example.test;

    location = /nginx-healthz {
        access_log off;
        return 204;
    }

    location / {
        return 308 https://$host$request_uri;
    }
}
~~~

Giữ endpoint health nội bộ riêng để container health check không bị redirect. Khi TLS được terminate ở load balancer phía trước thay vì Nginx, không cấu hình redirect dựa trên `$scheme` một cách mù quáng; cần tin forwarded proto chỉ từ proxy đáng tin cậy và thiết kế header nhất quán.

## 13. Bảo mật và vận hành production

### 13.1. Giảm bề mặt truy cập

- Chỉ publish port Nginx cần thiết; không publish port backend.
- Bind loopback nếu có proxy/LB cùng host, hoặc dùng firewall/security group cho listener public.
- Dùng network riêng cho stack; chỉ nối các service cần giao tiếp.
- Nhớ rằng mọi container cùng một bridge network có thể kết nối tới port của nhau; network Compose không tự thay thế firewall policy chi tiết.
- Không mount Docker socket vào Nginx hoặc application container.

### 13.2. Quyền và filesystem

Chạy application bằng user không phải root như Dockerfile mẫu. Với Nginx, cân nhắc image unprivileged và port trong container lớn hơn 1024; kiểm tra PID path, temp directories và quyền ghi trước khi bật read-only root filesystem.

Không thêm `read_only`, `cap_drop` hoặc `user` vào Compose một cách máy móc nếu image cần ghi PID/cache/temp ở đường dẫn khác. Triển khai hardening theo image cụ thể, mount các thư mục tạm cần thiết và kiểm thử health/reload sau khi đổi quyền.

### 13.3. Secrets và environment

- Không đưa private key, database password, API token vào source code, image layer hoặc Compose file được commit.
- Dùng secret manager hoặc Compose secrets/file mount với quyền truy cập hạn chế.
- Environment variables phù hợp với cấu hình không bí mật; không giả định chúng được mã hóa khi hiển thị qua inspect/process environment.
- Giới hạn ai có quyền xem Docker daemon, vì quyền điều khiển Docker thường tương đương quyền cao trên host.

### 13.4. Image và dependency

- Pin image tag cụ thể hoặc digest đã kiểm thử; tránh phụ thuộc tag mutable mà không có lịch cập nhật.
- Build trong CI, scan dependency/base image và lưu provenance phù hợp.
- Chạy application bằng non-root user.
- Giữ container nhỏ, chỉ cài công cụ cần thiết.
- Cập nhật base image và Nginx theo quy trình release có kiểm thử.

### 13.5. Health check và restart policy

Docker health check đánh dấu container là healthy/unhealthy. Restart policy như `unless-stopped` xử lý container process thoát; nó không tự khởi động lại container chỉ vì health status chuyển sang unhealthy.

Vì vậy, phải có cảnh báo hoặc bộ điều phối xử lý trạng thái unhealthy. `depends_on: condition: service_healthy` chỉ điều khiển thứ tự khởi động ban đầu, không giám sát và khôi phục dependency trong suốt vòng đời.

### 13.6. Logs, resource limits và backup

- Gửi log ra stdout/stderr và cấu hình Docker logging driver/collector với rotation, retention và giới hạn dung lượng.
- Đặt CPU/memory limits theo workload đã đo; theo dõi OOM kill và throttling.
- Backup dữ liệu persistent của ứng dụng/database; container image và container filesystem không thay thế backup dữ liệu.
- Lưu Compose file, Nginx config và deployment parameters trong version control.
- Ghi lại image digest, config revision và thời điểm release để có thể rollback chính xác.

## 14. Chẩn đoán lỗi triển khai

| Triệu chứng | Nguyên nhân có thể | Kiểm tra và xử lý |
| --- | --- | --- |
| Nginx trả 502 | App chưa listen, sai port hoặc network/DNS lỗi | Xem app health, Nginx error log, thử kết nối tới `app:3000` từ Nginx |
| Nginx trả 504 | Backend xử lý lâu hoặc timeout quá ngắn | So sánh upstream timings, app logs và timeout policy |
| `host not found in upstream` | DNS service name không resolve hoặc resolver config/version không phù hợp | Kiểm tra service network, Docker DNS và Nginx version |
| App container Up nhưng unhealthy | Health check script fail hoặc app chưa sẵn sàng | Chạy script trong container, xem `docker compose logs app` |
| Nginx unhealthy nhưng request vẫn hoạt động | Health check command/path không đúng | Chạy wget/curl nội bộ và kiểm tra container health log |
| App không truy cập được từ host | Port app chỉ expose trong network nội bộ | Gọi qua Nginx; chỉ publish backend port nếu có yêu cầu |
| Config sửa rồi nhưng không có tác dụng | Nginx chưa reload hoặc mount sai file | Kiểm tra mount, chạy `nginx -T`, `nginx -t` và reload |
| Reload thất bại | Config lỗi hoặc module/directive không hỗ trợ | Đọc lỗi `nginx -t`, khôi phục config tốt |
| Certificate load lỗi | Sai path, quyền đọc, chain hoặc key/cert không khớp | Kiểm tra mount read-only, file permissions và certificate |
| Port host đã được sử dụng | Service khác chiếm port publish | Đổi host port hoặc dừng service xung đột |
| Backend mới có IP nhưng Nginx gọi IP cũ | DNS resolution bị cache theo cấu hình/version | Dùng `resolve` có hỗ trợ hoặc reload Nginx sau recreation |
| Compose không scale được app | Đặt container_name cố định hoặc xung đột resource | Bỏ container_name và kiểm tra service constraints |
| Container restart liên tục | Process exit, command sai hoặc thiếu quyền/file | Xem `docker compose logs`, exit code và mount permissions |
| Health check app pass nhưng request qua proxy fail | Nginx route, DNS hoặc proxy header/config sai | Gọi app nội bộ, gọi `/readyz`, đối chiếu error log |

### 14.1. Các lệnh điều tra nhanh

~~~bash
docker compose ps
docker compose logs --tail=200 nginx app
docker inspect "$(docker compose ps -q nginx)"
docker compose exec nginx nginx -t
docker compose exec nginx nginx -T
docker compose exec nginx wget -q -O - http://app:3000/healthz
docker compose exec nginx wget -q -O - http://127.0.0.1:8080/readyz
~~~

`nginx -T` in toàn bộ cấu hình Nginx sau khi include. Cần cẩn thận khi chia sẻ output vì config thực tế có thể chứa hostname nội bộ hoặc thông tin nhạy cảm.

## 15. Thực hành lab từ đầu đến cuối

### 15.1. Tạo các file

Tạo đúng cấu trúc ở mục 3, sau đó chép nội dung `server.js`, `healthcheck.js`, `Dockerfile`, `nginx.conf` và `compose.yaml` từ các mục trước vào từng file tương ứng.

Kiểm tra không có file nào bị đặt sai tên hoặc sai chữ hoa/thường. Dockerfile trong ví dụ phải nằm trong thư mục `app` để build context `./app` tìm thấy.

### 15.2. Validate và khởi động

~~~bash
docker compose config
docker compose up -d --build
docker compose ps
~~~

Chờ service app chuyển sang healthy. Nginx chỉ được Compose khởi động sau khi health check app thành công trong lần start ban đầu.

### 15.3. Kiểm tra request path

~~~bash
curl -i http://127.0.0.1:8080/
curl -i http://127.0.0.1:8080/readyz
curl -i http://127.0.0.1:8080/nginx-healthz
~~~

Ghi lại status code, response body và `requestId`. Gửi lại nhiều request rồi đối chiếu request ID với access log:

~~~bash
docker compose logs --tail=50 nginx
~~~

### 15.4. Scale app

~~~bash
docker compose up -d --scale app=2
docker compose ps
~~~

Gửi một loạt request và quan sát upstream address trong access log. Nếu chỉ có một replica được chọn, kiểm tra Docker DNS có trả nhiều địa chỉ, Nginx version có hỗ trợ `resolve` và resolver có hoạt động không.

### 15.5. Thử lỗi backend

Trong lab, dừng app:

~~~bash
docker compose stop app
curl -i http://127.0.0.1:8080/readyz
docker compose logs --tail=50 nginx
~~~

`/nginx-healthz` vẫn có thể trả 204 vì Nginx process còn phục vụ được; `/readyz` sẽ phản ánh việc backend không sẵn sàng. Khởi động lại app và xác minh đường đi phục hồi:

~~~bash
docker compose start app
docker compose ps
curl -i http://127.0.0.1:8080/readyz
~~~

### 15.6. Dọn lab

~~~bash
docker compose down
~~~

Lệnh này dừng và xóa container cùng network do Compose tạo. Nó không xóa source code hoặc image local. Không thêm `-v` nếu stack có named volume chứa dữ liệu cần giữ.

## 16. Logging, resource limits và dữ liệu persistent

### 16.1. Giới hạn dung lượng Docker logs

Ví dụ cấu hình logging cho service trong Compose:

Ghép khối `logging` dưới đây vào từng service đã khai báo trong `compose.yaml`:

~~~yaml
services:
  nginx:
    logging:
      driver: json-file
      options:
        max-size: "10m"
        max-file: "5"
  app:
    logging:
      driver: json-file
      options:
        max-size: "10m"
        max-file: "5"
~~~

Các giá trị trên chỉ là ví dụ. Điều chỉnh theo traffic, retention và dung lượng host. Nếu dùng logging driver khác, kiểm tra cơ chế buffer và hành vi khi collector không sẵn sàng.

### 16.2. Resource limits

Đặt CPU và memory limits dựa trên benchmark và mức tải dự kiến. Theo dõi container bị throttling, OOMKilled, restart và độ trễ trước khi thay đổi limit. Một limit quá thấp có thể làm backend bị kill hoặc tăng latency; một limit quá cao có thể khiến một stack chiếm hết tài nguyên host.

Trong Compose hiện đại có thể khai báo resource limits qua `deploy.resources.limits`, nhưng cần xác nhận phiên bản Compose và môi trường runtime đang dùng hỗ trợ đúng các trường này. Luôn kiểm tra model bằng `docker compose config` và quan sát limit thực tế ở container.

### 16.3. Persistent data

Ứng dụng mẫu không ghi dữ liệu ra disk. Nếu backend thật lưu upload, file hoặc database data, cần thiết kế named volume/bind mount, backup, restore test, quyền file và chính sách retention. Không coi writable layer của container là nơi lưu dữ liệu bền vững.

## 17. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Dùng IP container trong `proxy_pass` | IP thay đổi khi recreate | Dùng DNS service name và resolver phù hợp |
| Publish port backend ra host không cần thiết | Tăng bề mặt truy cập | Chỉ publish Nginx; app dùng network nội bộ |
| App bind `127.0.0.1` trong container | Nginx container không kết nối được | Bind app trên `0.0.0.0` |
| Chỉ dùng `depends_on` dạng ngắn | Nginx có thể start trước khi app sẵn sàng | Dùng healthcheck và `condition: service_healthy` cho startup |
| Cho rằng `restart: unless-stopped` xử lý unhealthy | Container có thể tiếp tục ở trạng thái unhealthy | Cấu hình alert/orchestrator xử lý health state |
| Sửa config nhưng không reload | Nginx vẫn chạy cấu hình cũ | `nginx -t` rồi reload |
| Reload config lỗi | Nginx từ chối áp dụng config mới | Validate và khôi phục file tốt trước reload |
| Dùng tag image mutable | Khó tái lập chính xác release | Pin version/digest và lưu image revision |
| Cho rằng Compose có zero-downtime rollout | Có thể gián đoạn khi recreate service | Dùng rollout/orchestrator hoặc blue-green |
| Bỏ qua log rotation | Docker log chiếm đầy disk | Cấu hình logging driver/collector retention |
| Mount private key vào image | Secret tồn tại trong image layer | Mount secret read-only hoặc dùng secret manager |
| Dùng `stub_status` thay health check app | Nginx khỏe nhưng backend có thể chết | Tách liveness và readiness |

## 18. Bài tập tình huống và lời giải

### Bài 1 — Nginx trả 502 ngay sau khi khởi động

**Đáp án:** kiểm tra app health status, app có bind `0.0.0.0:3000` không, Nginx và app có cùng network không, service name có đúng không. Xem error log và thử request từ Nginx container tới `app:3000`.

### Bài 2 — App container Up nhưng Compose chưa đánh dấu healthy

**Đáp án:** kiểm tra Docker health log, chạy `node /app/healthcheck.js` bên trong container, xem app có lắng nghe port 3000 và endpoint `/healthz` có trả 200 không. `Up` chỉ mô tả trạng thái process/container, không khẳng định health check đã đạt.

### Bài 3 — Thay app container xong Nginx gọi IP cũ

**Đáp án:** xác minh Nginx đang dùng DNS resolve động và version có hỗ trợ `server ... resolve` trong upstream. Nếu dùng bản cũ, reload/restart Nginx sau khi app recreation hoặc dùng discovery endpoint ổn định.

### Bài 4 — `/nginx-healthz` trả 204 nhưng `/readyz` trả 502

**Đáp án:** Nginx vẫn phục vụ được request nội bộ nhưng upstream app không sẵn sàng hoặc không kết nối được. Kiểm tra app health, DNS, port và error log.

### Bài 5 — Đổi `nginx.conf` nhưng response không đổi

**Đáp án:** file bind mount đã đổi nhưng Nginx chưa reload. Chạy `nginx -t`, reload master process và gửi request smoke test.

### Bài 6 — `docker compose up --scale app=2` không tạo được replica

**Đáp án:** kiểm tra có khai báo `container_name` cố định không, tên/resource có xung đột không và service có ràng buộc host port hoặc volume không phù hợp với nhiều replica không.

### Bài 7 — Deploy app mới làm request gián đoạn

**Đáp án:** Compose recreate service không phải rolling update có cam kết zero-downtime. Dùng nhiều instance cùng một rollout controller, blue-green pool hoặc orchestrator có readiness gate; giữ tương thích database giữa các version.

### Bài 8 — Container unhealthy nhưng không tự restart

**Đáp án:** Docker restart policy phản ứng với process exit, không phải chỉ với health status unhealthy. Cần alert hoặc orchestrator có hành động dựa trên health state.

## 19. Checklist triển khai

- [ ] Docker Engine và Compose plugin ở phiên bản được hỗ trợ.
- [ ] Compose model validate thành công bằng `docker compose config`.
- [ ] App image được build/scan và pin version hoặc digest.
- [ ] App chạy bằng non-root user và bind trên interface phù hợp.
- [ ] Backend port không publish ra host nếu không cần.
- [ ] Nginx và app nằm trong network riêng.
- [ ] DNS service name được dùng thay cho IP container cố định.
- [ ] Nginx version hỗ trợ upstream `resolve` nếu cần DNS refresh động.
- [ ] Health check app và Nginx phản ánh đúng hai trạng thái khác nhau.
- [ ] `depends_on: service_healthy` được hiểu là startup ordering, không phải runtime supervision.
- [ ] Request ID, access log và error log được kiểm tra.
- [ ] `nginx -t` chạy thành công trước mỗi reload.
- [ ] Smoke test xác minh route, response status và upstream sau deploy.
- [ ] TLS certificate/key được mount read-only và quản lý ngoài image/Git.
- [ ] Chỉ publish port cần thiết và có firewall policy.
- [ ] Docker logs có rotation/retention và host có dung lượng dự phòng.
- [ ] CPU/memory limits được chọn theo benchmark và theo dõi OOM/throttling.
- [ ] Có image/config revision để rollback.
- [ ] Database migration tương thích trong giai đoạn rollout/rollback.
- [ ] Đã thử rollback và restore dữ liệu trong môi trường phù hợp.

## 20. Kết luận

Docker Compose cho phép triển khai Nginx cùng ứng dụng backend bằng một cấu hình có thể kiểm tra và quản lý trong version control. Nginx publish port ra host, còn application service chỉ tham gia network nội bộ. Nginx dùng DNS service name để tìm backend, chuyển tiếp request, ghi request ID và cung cấp endpoint liveness/readiness riêng.

Một quy trình triển khai tốt luôn validate Compose/Nginx config, chờ app health check, smoke test qua proxy, theo dõi logs/metrics và giữ bản image/config trước đó để rollback. Cần hiểu rõ giới hạn của Compose: `depends_on` chỉ điều khiển startup, restart policy không tự xử lý health status unhealthy và recreate service không phải rolling update zero-downtime. Với production, bổ sung TLS, secret management, image pinning, resource limits, log retention, backup và chiến lược rollout phù hợp.

## 21. Tài liệu tham khảo

- [Docker Compose — How Compose works](https://docs.docker.com/compose/): mô hình service, network và vòng đời ứng dụng.
- [Docker Compose — Services reference](https://docs.docker.com/reference/compose-file/services/): `build`, `ports`, `expose`, `depends_on`, `healthcheck`, `restart` và `networks`.
- [Docker Compose — Networking](https://docs.docker.com/compose/how-tos/networking/): service discovery, DNS và địa chỉ container thay đổi.
- [Docker — Healthcheck](https://docs.docker.com/reference/dockerfile/#healthcheck): cách Docker xác định trạng thái healthy/unhealthy.
- [Docker — Logging drivers](https://docs.docker.com/engine/logging/configure/): logging driver và giới hạn dung lượng log.
- [Nginx — Proxy module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): `proxy_pass`, proxy headers và timeout.
- [Nginx — Upstream module](https://nginx.org/en/docs/http/ngx_http_upstream_module.html): upstream peer, keepalive, resolver và dynamic DNS.
- [Nginx — Controlling Nginx](https://nginx.org/en/docs/control.html): reload cấu hình và graceful worker shutdown.
- [Nginx — SSL module](https://nginx.org/en/docs/http/ngx_http_ssl_module.html): certificate, private key và TLS configuration.
