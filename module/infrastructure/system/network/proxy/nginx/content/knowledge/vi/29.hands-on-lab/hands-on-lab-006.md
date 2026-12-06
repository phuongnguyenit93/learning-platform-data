# Cân bằng tải nhiều upstream và mô phỏng mất một máy chủ

Trong bài thực hành này, bạn sẽ dựng một Nginx làm load balancer phía trước ba backend, quan sát cách Nginx phân phối request và kiểm tra khả năng tiếp tục phục vụ khi một backend ngừng hoạt động. Lab sử dụng Docker Compose, các backend Nginx chỉ phục vụ trang HTML nhận diện riêng và một Nginx gateway có cấu hình upstream.

Bạn sẽ bắt đầu với thuật toán round robin có trọng số 2:1:1, ghi lại backend được chọn qua access log, sau đó dừng một backend để quan sát passive failure detection và retry. Cuối bài, bạn khôi phục pool, thử thuật toán `least_conn` và `ip_hash`, rồi dọn môi trường lab.

Bài thuộc chương **Bài thực hành** của module `NETWORK_PROXY_NGINX`. Module thực hành cấu hình Nginx làm web server và reverse proxy với virtual host, `location`, `upstream`, cân bằng tải và TLS/HTTPS; nội dung mở rộng sang cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước các backend. Trọng tâm ở đây là **cân bằng tải nhiều upstream và mô phỏng mất một máy chủ**.

Sau khi hoàn thành, bạn có thể:

- Dựng một upstream pool gồm nhiều backend bằng Docker Compose.
- Cấu hình weighted round robin và quan sát tỷ lệ request trên từng backend.
- Dùng access log để biết Nginx đã thử peer nào và nhận status gì.
- Dừng một backend, quan sát Nginx đánh dấu peer lỗi theo cơ chế passive và chuyển request sang peer khác.
- Phân biệt retry/failover với active health check.
- Mô phỏng toàn bộ backend không khả dụng và khôi phục pool.
- So sánh round robin, `least_conn` và `ip_hash`.
- Xác minh kết quả bằng request, log và trạng thái container.

## 1. Mục tiêu và phạm vi lab

### 1.1. Kiến trúc cần dựng

```text
                  Client / curl
                       |
                       | HTTP :18091
                       v
             +----------------------+
             |   Nginx load         |
             |   balancer           |
             |   127.0.0.1:18091    |
             +----------------------+
                       |
                 upstream app_pool
                 weighted round robin
                 weights: 2 : 1 : 1
                       |
             +---------+---------+
             |         |         |
             v         v         v
        +---------+ +---------+ +---------+
        |backend-a| |backend-b| |backend-c|
        |  :80    | |  :80    | |  :80    |
        +---------+ +---------+ +---------+
             |         |         |
             v         v         v
          page A    page B    page C
```

Client chỉ gọi Nginx load balancer tại `127.0.0.1:18091`. Các backend không publish port ra host; Nginx truy cập chúng bằng tên service và port nội bộ trên Docker network. Mỗi backend trả về một nội dung khác nhau để dễ nhận biết peer đã phục vụ request.

### 1.2. Các khái niệm sẽ thực hành

- **Upstream group:** nhóm server backend được khai báo trong khối `upstream`.
- **Peer:** một server cụ thể trong upstream group.
- **Round robin:** thuật toán mặc định, phân phối request theo vòng; `weight` thay đổi tỷ lệ tương đối.
- **Passive failure detection:** Nginx suy ra peer không khả dụng từ các lần giao tiếp thất bại, theo `max_fails` và `fail_timeout`.
- **Retry/failover:** khi một lần thử thất bại, Nginx có thể thử peer khác nếu `proxy_next_upstream` cho phép và request còn đủ điều kiện.
- **Active health check:** cơ chế chủ động probe backend định kỳ. Bản Nginx Open Source cơ bản không cung cấp active upstream health check tích hợp như một tính năng thương mại; lab này dùng passive failure detection.

### 1.3. Giới hạn và an toàn

Lab chỉ bind cổng load balancer vào loopback của máy thực hành. Không đưa port backend ra mạng công cộng, không trỏ lab vào dịch vụ thật và không thực hiện thao tác dừng backend production. Các lần dừng container ở bài này chỉ tác động tới ba backend của project Compose.

Các request dùng trong phần failover là `GET`, phù hợp để thử lại khi upstream lỗi. Không áp dụng cùng cấu hình retry cho thao tác có side effect như thanh toán, tạo đơn hoặc gửi thông báo nếu ứng dụng chưa có cơ chế idempotency.

## 2. Chuẩn bị môi trường

### 2.1. Yêu cầu

- Docker Engine đang chạy.
- Docker Compose plugin hỗ trợ `docker compose`.
- `curl` để gửi request và `sort`/`uniq` nếu dùng shell kiểu Unix.
- Trình soạn thảo văn bản.
- Cổng host `18091` chưa được ứng dụng khác sử dụng.

Trên Windows, có thể dùng WSL hoặc Git Bash để chạy các lệnh shell trong bài; cũng có thể dùng PowerShell cho phần gửi request. Docker Desktop cần được cấu hình để chạy Linux containers.

### 2.2. Tạo thư mục lab

Tạo một thư mục mới, ví dụ `nginx-upstream-lab`, với cấu trúc:

```text
nginx-upstream-lab/
├── compose.yaml
├── nginx/
│   └── default.conf
├── backend-a/
│   └── index.html
├── backend-b/
│   └── index.html
└── backend-c/
    └── index.html
```

Mở terminal tại thư mục `nginx-upstream-lab`. Tất cả lệnh Docker Compose ở các phần sau phải chạy từ thư mục chứa `compose.yaml`.

### 2.3. Tạo các thư mục backend và cấu hình Nginx

Trong Linux/macOS/WSL/Git Bash:

```bash
mkdir -p nginx backend-a backend-b backend-c
```

Tạo `backend-a/index.html`:

```html
<!doctype html>
<html lang="vi">
<head><meta charset="utf-8"><title>Backend A</title></head>
<body><h1>backend-a</h1><p>Request được phục vụ bởi backend A.</p></body>
</html>
```

Tạo `backend-b/index.html`:

```html
<!doctype html>
<html lang="vi">
<head><meta charset="utf-8"><title>Backend B</title></head>
<body><h1>backend-b</h1><p>Request được phục vụ bởi backend B.</p></body>
</html>
```

Tạo `backend-c/index.html`:

```html
<!doctype html>
<html lang="vi">
<head><meta charset="utf-8"><title>Backend C</title></head>
<body><h1>backend-c</h1><p>Request được phục vụ bởi backend C.</p></body>
</html>
```

Mỗi trang có dấu hiệu riêng. Khi gọi endpoint `/`, bạn có thể biết backend nào đã trả response mà không cần cài thêm ứng dụng.

## 3. Tạo Docker Compose cho ba backend và load balancer

Tạo file `compose.yaml` tại thư mục gốc:

```yaml
services:
  backend-a:
    image: nginx:stable-alpine
    volumes:
      - ./backend-a:/usr/share/nginx/html:ro
    expose:
      - "80"
    healthcheck:
      test: ["CMD", "wget", "-q", "-O", "/dev/null", "http://127.0.0.1/"]
      interval: 5s
      timeout: 2s
      retries: 5

  backend-b:
    image: nginx:stable-alpine
    volumes:
      - ./backend-b:/usr/share/nginx/html:ro
    expose:
      - "80"
    healthcheck:
      test: ["CMD", "wget", "-q", "-O", "/dev/null", "http://127.0.0.1/"]
      interval: 5s
      timeout: 2s
      retries: 5

  backend-c:
    image: nginx:stable-alpine
    volumes:
      - ./backend-c:/usr/share/nginx/html:ro
    expose:
      - "80"
    healthcheck:
      test: ["CMD", "wget", "-q", "-O", "/dev/null", "http://127.0.0.1/"]
      interval: 5s
      timeout: 2s
      retries: 5

  lb:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:18091:80"
    volumes:
      - ./nginx/default.conf:/etc/nginx/conf.d/default.conf:ro
    depends_on:
      backend-a:
        condition: service_healthy
      backend-b:
        condition: service_healthy
      backend-c:
        condition: service_healthy
```

Giải thích:

- Mỗi backend dùng cùng image Nginx nhưng mount một thư mục HTML riêng. Tag `stable-alpine` phù hợp cho lab; với môi trường cần tái lập, hãy pin version hoặc image digest cụ thể.
- `expose: 80` mô tả cổng nội bộ của backend trên Docker network; nó không publish cổng ra host.
- Healthcheck gọi trang gốc trong chính backend để Compose biết container đã phục vụ HTTP.
- Service `lb` publish cổng host `18091` vào cổng `80` của Nginx load balancer.
- `depends_on` với `condition: service_healthy` yêu cầu Compose chờ backend healthy trước khi khởi động service phụ thuộc. Đây là điều kiện khởi động trong Compose; không thay thế health monitoring liên tục trong Nginx.

Tên service Compose được Docker DNS phân giải trong network mặc định của project. Vì vậy Nginx sẽ gọi `backend-a:80`, `backend-b:80` và `backend-c:80`, không dùng `localhost` hoặc host port.

## 4. Cấu hình Nginx load balancer

Tạo file `nginx/default.conf`:

```nginx
log_format upstream_lab
    '$time_iso8601 '
    'request="$request_method $uri" '
    'status=$status '
    'upstream_addr="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'connect_time="$upstream_connect_time" '
    'response_time="$upstream_response_time"';

upstream app_pool {
    # Round robin là thuật toán mặc định.
    # Tỷ lệ trọng số: backend-a : backend-b : backend-c = 2 : 1 : 1.
    server backend-a:80 weight=2 max_fails=1 fail_timeout=15s;
    server backend-b:80 weight=1 max_fails=1 fail_timeout=15s;
    server backend-c:80 weight=1 max_fails=1 fail_timeout=15s;
}

server {
    listen 80;
    server_name _;

    access_log /var/log/nginx/access.log upstream_lab;
    error_log /var/log/nginx/error.log warn;

    location = /nginx-health {
        default_type text/plain;
        return 200 "nginx-ok\n";
    }

    location / {
        proxy_pass http://app_pool;

        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        proxy_next_upstream error timeout invalid_header http_502 http_503 http_504;
        proxy_next_upstream_tries 3;
        proxy_next_upstream_timeout 5s;
    }
}
```

### 4.1. Đọc cấu hình upstream

- `upstream app_pool` đặt tên nhóm backend mà `proxy_pass` sẽ gọi.
- `server backend-a:80` trỏ tới service `backend-a` trên port nội bộ 80.
- `weight=2` cho backend A trọng số gấp đôi mỗi backend có weight 1.
- `max_fails=1` và `fail_timeout=15s` cấu hình ngưỡng passive failure cho nhóm có nhiều peer.
- Khi không chỉ định thuật toán khác, Nginx dùng weighted round robin.
- `proxy_next_upstream` cho phép chuyển sang peer khác khi gặp lỗi kết nối, timeout, header không hợp lệ hoặc status đã chỉ định.
- `proxy_next_upstream_tries 3` giới hạn số lần thử.
- `proxy_next_upstream_timeout 5s` giới hạn khoảng thời gian Nginx có thể chuyển request sang peer khác.

Trong lab, request chỉ là `GET` đọc trang tĩnh. Đây là loại request phù hợp để quan sát retry. Nginx không thể retry vô hạn; số peer, số lần thử và timeout đều có giới hạn.

### 4.2. Đọc access log

Các biến được ghi:

| Biến | Ý nghĩa |
| --- | --- |
| `$status` | HTTP status cuối cùng Nginx trả cho client |
| `$upstream_addr` | Địa chỉ peer được thử |
| `$upstream_status` | Status nhận được từ upstream theo từng lần thử |
| `$upstream_connect_time` | Thời gian kết nối upstream |
| `$upstream_response_time` | Thời gian nhận response upstream |
| `$request_method` và `$uri` | Method và URI được yêu cầu |

Khi Nginx thử nhiều peer, các biến upstream có thể chứa nhiều giá trị theo thứ tự lần thử. Ví dụ, request có thể ghi địa chỉ backend B rồi backend C; status tương ứng có thể cho thấy lần đầu thất bại và lần sau thành công. Đọc các trường cùng nhau thay vì chỉ nhìn `$status`.

Endpoint `/nginx-health` chỉ xác nhận Nginx load balancer còn nhận request. Nó không kiểm tra ba backend; dùng `/` để kiểm tra đường đi qua upstream.

## 5. Khởi động lab và xác nhận ba backend

### 5.1. Kiểm tra Docker Compose file

Từ thư mục chứa `compose.yaml`, kiểm tra cấu hình đã được Compose đọc:

```bash
docker compose config
```

Nếu YAML có lỗi thụt lề hoặc sai tên service, Compose sẽ báo trước khi tạo container. Xác nhận ba backend và service `lb` đều xuất hiện trong output.

### 5.2. Khởi động các service

```bash
docker compose up -d
docker compose ps
```

Chờ tới khi ba backend hiển thị trạng thái `healthy` và load balancer đang chạy. Nếu một backend chưa healthy, xem log của đúng service:

```bash
docker compose logs --tail=50 backend-a
docker compose logs --tail=50 backend-b
docker compose logs --tail=50 backend-c
docker compose logs --tail=50 lb
```

Healthcheck chỉ xác nhận Nginx backend phục vụ được trang gốc. Nếu backend không healthy, đừng bắt đầu bài đo phân phối tải.

### 5.3. Kiểm tra cấu hình Nginx

```bash
docker compose exec lb nginx -t
docker compose exec lb nginx -T
```

Lệnh đầu xác nhận syntax; lệnh thứ hai hiển thị cấu hình hiệu lực. Xác nhận block `upstream app_pool` có ba peer và server block đang proxy tới `http://app_pool`.

### 5.4. Gửi request đầu tiên

Kiểm tra health endpoint của load balancer:

```bash
curl -i http://127.0.0.1:18091/nginx-health
```

Kết quả mong đợi là HTTP 200 và body `nginx-ok`. Endpoint này chỉ kiểm tra Nginx load balancer.

Gửi request qua upstream:

```bash
curl -i http://127.0.0.1:18091/
```

Body phải chứa một trong ba tên `backend-a`, `backend-b` hoặc `backend-c`. Gửi thêm một số request để xác nhận nội dung có thể thay đổi.

## 6. Quan sát weighted round robin

### 6.1. Gửi một tập request

Với cấu hình weight 2:1:1, backend A có trọng số gấp đôi B hoặc C. Gửi 40 request liên tiếp:

```bash
for i in $(seq 1 40); do
  curl -fsS http://127.0.0.1:18091/ | grep -o 'backend-[abc]'
done | sort | uniq -c
```

Kết quả kỳ vọng gần tỷ lệ:

| Backend | Weight | Số response dự kiến trong 40 request |
| --- | ---: | ---: |
| backend-a | 2 | khoảng 20 |
| backend-b | 1 | khoảng 10 |
| backend-c | 1 | khoảng 10 |

Với một load balancer và request ngắn, kết quả có thể gần 20/10/10. Đây là tỷ lệ phân phối theo trọng số trong điều kiện bình thường, không phải cam kết số request chính xác trong mọi khoảng mẫu. Request lỗi, retry, peer unavailable, nhiều worker hoặc thay đổi cấu hình có thể làm mẫu quan sát khác đi.

Trong PowerShell có thể dùng:

```powershell
1..40 | ForEach-Object {
    $body = (Invoke-WebRequest -UseBasicParsing http://127.0.0.1:18091/).Content
    if ($body -match 'backend-[abc]') { $Matches[0] }
} | Group-Object | Select-Object Count, Name
```

### 6.2. Đọc access log

Xem những peer Nginx đã chọn:

```bash
docker compose logs --tail=40 lb
```

Mỗi dòng có status cuối cùng, upstream address và timing. Đếm theo `upstream_addr` để đối chiếu với body. Nếu request chỉ có một lần thử, trường address sẽ chứa một peer. Khi retry, trường này có thể chứa nhiều peer theo thứ tự đã thử.

Có thể xem log trực tiếp theo thời gian thực trong terminal khác:

```bash
docker compose logs -f lb
```

Image Nginx chính thức chuyển access log tới stdout và error log tới stderr; `docker compose logs` đọc hai luồng này. Dừng lệnh theo dõi bằng Ctrl+C. Không cần bật debug log; access log đã đủ để xem phân phối và kết quả retry của lab.

### 6.3. Thử thay đổi trọng số

Sửa ba dòng server trong `nginx/default.conf` thành:

```nginx
server backend-a:80 weight=1 max_fails=1 fail_timeout=15s;
server backend-b:80 weight=1 max_fails=1 fail_timeout=15s;
server backend-c:80 weight=1 max_fails=1 fail_timeout=15s;
```

Kiểm tra rồi reload Nginx:

```bash
docker compose exec lb nginx -t
docker compose exec lb nginx -s reload
```

Gửi lại 40 request và so sánh. Khi ba peer có cùng weight, phân phối kỳ vọng gần 1:1:1. Sau khi thử, khôi phục weight 2:1:1 và reload trước khi tiếp tục phần mô phỏng sự cố.

### 6.4. Vì sao cần đo nhiều request?

Một request chỉ cho biết một peer được chọn trong một lần. Nhiều request giúp quan sát xu hướng phân phối. Trong production, tỷ lệ request có thể khác do:

- Peer có trọng số khác nhau.
- Peer tạm thời bị đánh dấu unavailable.
- Request được retry sau lỗi.
- Request có thời gian xử lý khác nhau và thuật toán không phải round robin.
- Nhiều instance Nginx có trạng thái/traffic riêng.
- Sticky routing khiến nhiều request của cùng client đi về một peer.

Vì vậy hãy ghi thuật toán, trọng số, số request và trạng thái peer khi báo cáo.

## 7. Mô phỏng mất một backend

Phần này dừng riêng backend B. Nginx vẫn còn A và C để phục vụ request. Do lab đã cấu hình passive failure và retry, Nginx có thể thử peer khác khi lần kết nối tới B thất bại.

### 7.1. Ghi nhận trạng thái ban đầu

Xác nhận ba backend đang chạy:

```bash
docker compose ps
```

Gửi vài request và ghi lại response. Có thể giữ access log mở ở terminal thứ hai để quan sát thời điểm backend B bị dừng.

### 7.2. Dừng backend B

```bash
docker compose stop backend-b
docker compose ps
```

Container B chuyển sang trạng thái stopped. Hai backend A và C vẫn hoạt động.

### 7.3. Gửi request qua load balancer

```bash
for i in $(seq 1 30); do
  curl -sS -o /dev/null -w '%{http_code}\n' http://127.0.0.1:18091/
done
```

Với failover hoạt động, các request có thể tiếp tục trả HTTP 200 nhờ Nginx thử peer khác sau lần kết nối thất bại. Để thấy backend trả response:

```bash
for i in $(seq 1 20); do
  curl -fsS http://127.0.0.1:18091/ | grep -o 'backend-[abc]'
done
```

Sau khi B bị đánh dấu unavailable, response thành công phải đến từ A hoặc C. Lần đầu Nginx chọn B có thể ghi lỗi kết nối trong error log, nhưng client vẫn nhận response từ peer được thử tiếp theo nếu retry thành công.

### 7.4. Quan sát retry trong access log

```bash
docker compose logs --tail=60 lb
docker compose logs --since=2m lb
```

Tìm dòng có `upstream_addr` chứa `backend-b:80` và một peer khác. Tùy kết quả lần thử, `upstream_status` có thể thể hiện lần thử đầu lỗi và lần sau thành công. Error log thường ghi `connect() failed` cho backend đã dừng.

Các giá trị upstream có thể chứa nhiều phần tử; không đọc chuỗi `backend-b, backend-a` như một địa chỉ đơn. Ghép thứ tự address/status để hiểu lần thử và peer cuối cùng.

### 7.5. Passive failure hoạt động như thế nào?

Trong cấu hình lab:

```nginx
server backend-b:80 weight=1 max_fails=1 fail_timeout=15s;
```

- `max_fails=1`: một lần giao tiếp thất bại trong cửa sổ `fail_timeout` đủ để đánh dấu peer không khả dụng.
- `fail_timeout=15s`: thời gian dùng để tính các lần thất bại và khoảng peer được xem là không khả dụng.
- `proxy_next_upstream`: cho phép Nginx thử peer khác khi gặp loại lỗi được liệt kê.
- `proxy_next_upstream_tries 3`: giới hạn số lần thử cho request.

Đây là passive failure detection: Nginx phát hiện lỗi khi có request thật đi tới peer. Nginx không gửi health probe độc lập theo chu kỳ trong cấu hình Open Source cơ bản này. Sau khi hết `fail_timeout`, peer có thể được thử lại trên một request mới.

### 7.6. Điều gì xảy ra nếu retry không thành công?

Nếu không còn peer khác khả dụng, hết số lần thử hoặc lỗi không thuộc nhóm được phép retry, client có thể nhận 502. Một request có response body đã bắt đầu gửi tới client không thể được chuyển sang peer khác một cách an toàn. Retry cũng có thể không được phép với một số request không idempotent.

Lab dùng `GET` đọc nội dung tĩnh nên dễ quan sát failover. Với API ghi dữ liệu, cần xem xét idempotency và khả năng backend đã thực hiện thao tác trước khi connection bị đóng.

## 8. Mô phỏng toàn bộ upstream không khả dụng và khôi phục

### 8.1. Dừng hai backend còn lại

Giữ backend B đang dừng, rồi dừng A và C:

```bash
docker compose stop backend-a backend-c
docker compose ps
```

Bây giờ cả ba backend đều không phục vụ request.

### 8.2. Kiểm tra response từ load balancer

```bash
curl -i --max-time 10 http://127.0.0.1:18091/
```

Kết quả thường là HTTP 502 sau khi Nginx thử peer và không nhận được response hợp lệ. Error log có thể chứa `connect() failed` hoặc `no live upstreams`, tùy thời điểm peer được đánh dấu lỗi và cửa sổ `fail_timeout`.

Endpoint `/nginx-health` vẫn có thể trả 200 vì tiến trình Nginx đang chạy. Điều này cho thấy health endpoint của proxy không đồng nghĩa toàn bộ upstream pool đang khỏe.

### 8.3. Khởi động lại backend

```bash
docker compose start backend-a backend-b backend-c
docker compose ps
```

Chờ cả ba backend trở lại trạng thái healthy. Kiểm tra log backend nếu healthcheck chưa pass.

Vì passive failure sử dụng `fail_timeout=15s`, một peer vừa bị đánh dấu lỗi có thể chưa được thử lại ngay. Chờ ít nhất 15 giây kể từ lần thất bại gần nhất, sau đó gửi request mới. Không cần thay đổi cấu hình chỉ để ép peer trở lại pool.

### 8.4. Xác nhận pool phục hồi

```bash
for i in $(seq 1 20); do
  curl -fsS http://127.0.0.1:18091/ | grep -o 'backend-[abc]'
done
```

Kết quả phải xuất hiện response từ các backend khỏe. Xem access log để xác nhận Nginx đã chọn lại backend B sau khi peer được phép thử lại.

Nếu backend đã healthy nhưng Nginx vẫn dùng địa chỉ cũ hoặc không kết nối được, kiểm tra DNS/service IP, listener và error log. Nếu container backend bị recreate khiến IP đổi, Nginx có thể cần reload để phân giải lại hostname nếu cấu hình upstream đang dùng phân giải tĩnh lúc load config.

## 9. Thử các thuật toán cân bằng tải khác

Nginx hỗ trợ nhiều phương pháp chọn peer. Hãy thay từng thuật toán trong block upstream, test cấu hình rồi reload. Chỉ giữ một phương pháp cân bằng tải tại một thời điểm.

### 9.1. Round robin có trọng số

Cấu hình ban đầu không khai báo thuật toán trước các dòng `server`, vì round robin là mặc định:

```nginx
upstream app_pool {
    server backend-a:80 weight=2;
    server backend-b:80 weight=1;
    server backend-c:80 weight=1;
}
```

Thuật toán phân phối request theo vòng có xét weight. Phù hợp khi các request tương đối đồng đều và muốn chia tải theo tỷ lệ đã định.

### 9.2. least_conn

Thay block upstream bằng:

```nginx
upstream app_pool {
    least_conn;

    server backend-a:80 weight=2 max_fails=1 fail_timeout=15s;
    server backend-b:80 weight=1 max_fails=1 fail_timeout=15s;
    server backend-c:80 weight=1 max_fails=1 fail_timeout=15s;
}
```

`least_conn` chọn peer có ít kết nối đang hoạt động nhất; nếu các peer có weight khác nhau, thuật toán cũng xét weight. Cách này hữu ích khi request có thời gian xử lý khác nhau đáng kể, vì backend đang giữ nhiều kết nối sẽ ít được chọn hơn.

Trong lab hiện tại, mỗi backend chỉ trả một trang tĩnh rất nhanh. Kết quả `least_conn` có thể trông gần round robin; điều đó không chứng minh hai thuật toán giống nhau. Muốn thấy rõ lợi ích, hãy dùng workload có request dài/ngắn khác nhau hoặc kết nối giữ lâu, đồng thời đo số kết nối hoạt động trên từng backend.

Sau khi sửa file:

```bash
docker compose exec lb nginx -t
docker compose exec lb nginx -s reload
```

Gửi một tập request và quan sát access log. Khôi phục round robin trước khi thử `ip_hash`.

### 9.3. ip_hash

Thử cấu hình:

```nginx
upstream app_pool {
    ip_hash;

    server backend-a:80;
    server backend-b:80;
    server backend-c:80;
}
```

`ip_hash` dùng địa chỉ IP client để chọn peer, giúp request từ cùng địa chỉ có xu hướng quay lại cùng backend khi pool không đổi. Khi peer bị đánh dấu unavailable, Nginx có thể bỏ qua peer đó và chọn peer khác.

Trong lab, mọi request gửi từ cùng một máy có thể được Nginx nhìn thấy như cùng một client IP. Vì vậy nhiều request có thể dồn về một backend. Đây là kết quả dự kiến của sticky routing theo IP, không phải lỗi phân phối.

Nếu Nginx nằm sau một reverse proxy khác, `$remote_addr` có thể là địa chỉ proxy trung gian. Chỉ cấu hình Real IP module với danh sách proxy tin cậy; không tin tùy tiện header `X-Forwarded-For` do client gửi. Sau khi hiểu rõ nguồn client IP, mới đánh giá `ip_hash` trong kiến trúc thật.

### 9.4. So sánh nhanh

| Thuật toán | Cách chọn peer | Khi phù hợp | Điểm cần chú ý |
| --- | --- | --- | --- |
| Round robin | Theo vòng, có xét weight | Request tương đối đồng đều | Không xét số kết nối đang mở |
| least_conn | Peer có ít kết nối đang hoạt động hơn, có xét weight | Request có thời gian xử lý không đồng đều | Cần workload có concurrency/latency đủ để thể hiện khác biệt |
| ip_hash | Dựa trên IP client | Muốn giữ client quay lại cùng peer | Một IP NAT/proxy có thể dồn tải vào một peer |

Không có thuật toán tối ưu cho mọi workload. Chọn theo tính chất request, session, phân bố client, thời gian xử lý và cách backend lưu trạng thái.

### 9.5. Khôi phục cấu hình chuẩn của lab

Trước khi kết thúc, đặt lại block weighted round robin ban đầu:

```nginx
upstream app_pool {
    server backend-a:80 weight=2 max_fails=1 fail_timeout=15s;
    server backend-b:80 weight=1 max_fails=1 fail_timeout=15s;
    server backend-c:80 weight=1 max_fails=1 fail_timeout=15s;
}
```

Kiểm tra và reload:

```bash
docker compose exec lb nginx -t
docker compose exec lb nginx -s reload
```

Gửi lại một số request để xác nhận cả ba backend có thể phục vụ.

## 10. Các tình huống lỗi thường gặp trong lab

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
| --- | --- | --- |
| `docker compose up` báo không bind được port | Host port 18091 đang được dùng | Đổi port host trong Compose và URL curl tương ứng |
| Backend unhealthy | File index chưa có, volume mount sai hoặc container chưa khởi động xong | Kiểm tra `docker compose logs backend-a` và `docker compose ps` |
| Nginx báo `host not found in upstream` | Tên service sai hoặc backend không nằm cùng network | So sánh tên trong Compose và `server` trong upstream; kiểm tra network |
| Nginx báo `connect() failed (111: Connection refused)` | Backend chưa listen hoặc sai port | Kiểm tra health, port 80 và trạng thái backend |
| Client nhận 502 sau khi dừng một backend | Retry không bật/không phù hợp, hết số lần thử hoặc peer khác cũng lỗi | Xem `proxy_next_upstream`, số peer, `$upstream_addr`, error log |
| Chỉ thấy một backend trong kết quả | Weight, peer unavailable, thuật toán sticky hoặc số mẫu quá ít | Khôi phục round robin, kiểm tra peer và gửi thêm request |
| `least_conn` trông giống round robin | Response quá nhanh, không có kết nối tồn tại đủ lâu để khác biệt | Dùng workload có thời gian xử lý khác nhau và concurrency cao hơn |
| `ip_hash` chỉ chọn một backend | Mọi request đến từ cùng IP | Kiểm tra `$remote_addr`; đây là hành vi sticky routing có thể dự đoán |
| Backend đã start nhưng chưa được chọn lại | Peer vẫn trong khoảng `fail_timeout` | Chờ hết khoảng passive failure rồi gửi request mới |
| `nginx -t` lỗi sau khi sửa thuật toán | Đặt directive sai context hoặc còn cú pháp cũ | Đọc dòng lỗi, sửa file rồi test trước khi reload |

### 10.1. Phân biệt healthcheck của Compose và health detection của Nginx

Compose healthcheck chạy lệnh trong container backend để báo container healthy/unhealthy. Nginx Open Source upstream passive failure detection dựa trên lỗi khi xử lý request thật. Hai cơ chế có mục đích và trạng thái riêng; một container có thể healthy theo healthcheck nhưng vẫn không truy cập được từ Nginx do network hoặc port sai.

### 10.2. Hiểu giới hạn của max_fails và fail_timeout

`max_fails` và `fail_timeout` là cơ chế passive trong upstream peer. Với upstream group chỉ có một server, các tham số này bị bỏ qua theo hành vi của Nginx. Lab có ba peer nên có thể quan sát peer bị đánh dấu unavailable khi thất bại.

Các tham số này không tạo ra health probe định kỳ. Sau khoảng `fail_timeout`, Nginx cho peer cơ hội được thử lại trên request thật. Nếu cần active health check, phải chọn giải pháp hỗ trợ tính năng đó và kiểm tra khác biệt giữa Nginx Open Source với Nginx Plus hoặc hệ thống giám sát bên ngoài.

### 10.3. Khi nào cần reload Nginx?

- Sửa file cấu hình Nginx: chạy `nginx -t`, sau đó reload.
- Dừng/start một backend cùng container/IP: thường không cần reload; peer được đánh giá qua request và `fail_timeout`.
- Recreate backend làm đổi IP: nếu hostname được resolve tĩnh lúc Nginx nạp cấu hình, có thể cần reload để phân giải lại. Có thể dùng cơ chế DNS động nếu phiên bản Nginx và cấu hình hỗ trợ.
- Chỉ sửa nội dung HTML được mount vào backend: Nginx backend phục vụ file mới trực tiếp; không cần reload load balancer.

Không reload khi chưa kiểm tra syntax. Một reload thất bại có thể khiến cấu hình mới không được áp dụng trong khi worker cũ tiếp tục chạy.

## 11. Dọn dẹp môi trường

Sau khi hoàn thành, dừng và xóa container cùng network của project lab:

```bash
docker compose down
```

Xác nhận container của project không còn chạy:

```bash
docker compose ps
```

Lệnh `docker compose down` không xóa các file `compose.yaml`, cấu hình Nginx và trang HTML. Nếu muốn thực hành lại, chạy `docker compose up -d`. Chỉ xóa thư mục lab sau khi chắc chắn không còn cần các file cấu hình và kết quả quan sát.

## 12. Checklist và bài tập vận dụng

### 12.1. Checklist hoàn thành

1. **Project:** tạo đúng cấu trúc thư mục và bốn nhóm file.
2. **Backend:** ba backend trả nội dung nhận diện riêng.
3. **Network:** backend không publish port ra host; load balancer chỉ bind loopback.
4. **Health:** Compose xác nhận ba backend healthy trước khi khởi động lb.
5. **Config:** upstream có ba peer với weight 2:1:1.
6. **Validation:** `nginx -t` thành công trước khi reload.
7. **Routing:** request tới port 18091 đi qua Nginx load balancer.
8. **Distribution:** quan sát tỷ lệ request của ba backend.
9. **Logging:** đọc được upstream address/status và timing.
10. **Failure:** dừng backend B và quan sát error/retry.
11. **Failover:** request GET vẫn nhận response từ A hoặc C khi retry thành công.
12. **Passive health:** giải thích được `max_fails` và `fail_timeout`.
13. **Pool down:** mô phỏng tất cả backend dừng và quan sát 502.
14. **Recovery:** khởi động lại backend và xác nhận pool phục hồi.
15. **Algorithms:** thử least_conn và ip_hash, nêu được đặc điểm từng thuật toán.
16. **Cleanup:** dừng và xóa container/network lab.

### 12.2. Bài tập

**Bài 1 — Thay đổi trọng số**

Đặt weight của A, B, C lần lượt là 3, 2, 1. Gửi 60 request và ghi lại số response của mỗi backend.

**Kết quả mong đợi:** tỷ lệ gần 30:20:10 khi tất cả peer khỏe, không có retry và request cùng loại.

**Bài 2 — Mất backend có weight cao nhất**

Khôi phục weight 2:1:1, dừng backend A rồi gửi 30 request.

**Kết quả mong đợi:** sau lần thất bại và retry nếu cần, request được phục vụ bởi B/C. Tỷ lệ phân phối giữa các peer còn khỏe dựa trên trọng số tương đối của chúng; không còn chia theo tỷ lệ 2:1:1 vì A không khả dụng.

**Bài 3 — So sánh thuật toán**

Chạy cùng một tập request với round robin, least_conn và ip_hash. Ghi lại thuật toán, nguồn client IP, số response mỗi peer và số kết nối đồng thời.

**Kết quả mong đợi:** round robin chia theo weight; least_conn xét kết nối đang hoạt động; ip_hash có thể dồn request từ cùng IP về cùng peer.

**Bài 4 — Thay đổi fail_timeout**

Đổi `fail_timeout` từ 15 giây thành 5 giây, dừng một backend rồi khởi động lại.

**Kết quả mong đợi:** peer có thể được thử lại sớm hơn sau khi hết thời gian đánh dấu lỗi. Ghi rõ đây vẫn là passive detection, không phải health probe chủ động.

### 12.3. Câu hỏi tự kiểm tra có đáp án

**Câu 1.** `upstream` có vai trò gì?

**Đáp án:** Định nghĩa nhóm backend mà Nginx có thể chọn để chuyển tiếp request.

**Câu 2.** Thuật toán mặc định của upstream là gì?

**Đáp án:** Weighted round robin; nếu không khai báo weight, các peer mặc định có weight bằng nhau.

**Câu 3.** Weight 2:1:1 có ý nghĩa gì?

**Đáp án:** Trong điều kiện peer khỏe và workload ổn định, A nhận tỷ lệ request gấp đôi B hoặc C.

**Câu 4.** `least_conn` chọn backend theo tiêu chí nào?

**Đáp án:** Chọn peer có ít kết nối đang hoạt động nhất, có xét weight nếu được cấu hình.

**Câu 5.** `ip_hash` dựa vào thông tin nào?

**Đáp án:** Địa chỉ IP client mà Nginx nhìn thấy; nhiều client đi qua cùng proxy/NAT có thể bị xem như một địa chỉ.

**Câu 6.** `max_fails=1` có nghĩa gì trong lab?

**Đáp án:** Một lần giao tiếp thất bại trong cửa sổ fail_timeout đủ để đánh dấu peer không khả dụng.

**Câu 7.** `fail_timeout=15s` có tác dụng gì?

**Đáp án:** Xác định cửa sổ tính lỗi và khoảng thời gian peer bị xem là không khả dụng sau khi đạt ngưỡng.

**Câu 8.** Passive health check khác active health check thế nào?

**Đáp án:** Passive phát hiện lỗi khi request thật giao tiếp với peer; active chủ động probe backend định kỳ.

**Câu 9.** Vì sao `proxy_next_upstream` cần thiết trong phần failover?

**Đáp án:** Nó xác định lỗi/status nào cho phép Nginx thử peer tiếp theo.

**Câu 10.** Vì sao lab chỉ dùng GET khi thử retry?

**Đáp án:** GET là phương thức đọc phù hợp để retry; request ghi có thể đã tạo side effect trước khi kết nối lỗi.

**Câu 11.** Vì sao `/nginx-health` vẫn trả 200 khi cả ba backend dừng?

**Đáp án:** Endpoint đó trả response trực tiếp từ Nginx, không gọi upstream; nó chỉ kiểm tra tiến trình proxy.

**Câu 12.** Khi tất cả backend dừng, client thường nhận status nào?

**Đáp án:** Thường là 502 sau khi Nginx không thể nhận response hợp lệ từ peer nào.

**Câu 13.** Vì sao backend trong Docker không nên được gọi bằng localhost từ Nginx container?

**Đáp án:** localhost trỏ tới chính Nginx container; cần dùng service DNS và port nội bộ backend trên cùng network.

**Câu 14.** Khi nào cần reload Nginx sau khi backend thay đổi?

**Đáp án:** Khi cấu hình Nginx đổi hoặc khi cần resolve lại hostname nếu cấu hình đang giữ IP được phân giải lúc nạp config. Stop/start backend cùng IP thường không cần reload.

**Câu 15.** `docker compose depends_on` có tự bảo đảm backend sẵn sàng không?

**Đáp án:** Chỉ phụ thuộc thứ tự start theo mặc định; dùng điều kiện healthcheck phù hợp để chờ service healthy trong lab này.

**Câu 16.** Vì sao không thể kết luận thuật toán least_conn tốt hơn chỉ từ lab trang tĩnh?

**Đáp án:** Request quá ngắn nên ít kết nối tồn tại đồng thời; cần workload có thời gian xử lý và concurrency đủ để thể hiện khác biệt.

## 13. Ghi nhớ khi vận hành

```text
Build upstream pool
       |
       v
Validate config (nginx -t)
       |
       v
Start load balancer and backends
       |
       v
Send requests and inspect distribution
       |
       v
Stop one backend
       |
       v
Observe connect error + retry + passive failure
       |
       v
Keep serving from healthy peers
       |
       v
Stop all backends -> observe 502
       |
       v
Start backends -> wait fail_timeout -> verify recovery
       |
       v
Compare algorithms and record results
```

Ba điểm quan trọng:

- **Phân phối tải:** round robin có weight chia request theo tỷ lệ tương đối; least_conn xét số kết nối đang hoạt động; ip_hash gắn lựa chọn với địa chỉ IP client.
- **Khả năng chịu lỗi:** passive failure cùng retry có thể giúp request tiếp tục qua peer khác khi một backend lỗi, nhưng không thay thế active health check.
- **Xác minh bằng log:** đọc upstream address/status và error log để biết peer nào được thử, lần thử nào thất bại và request cuối cùng được phục vụ ở đâu.

**Kết luận:** Lab đã mô phỏng một upstream pool ba backend, đo weighted round robin, dừng một peer, quan sát failover, làm toàn pool mất khả dụng và khôi phục. Khi vận hành thật, hãy chọn thuật toán theo đặc điểm workload, giới hạn retry theo semantics request, kiểm tra tất cả peer và theo dõi passive failure bằng log/metrics.

## Tài liệu tham khảo

- [Nginx — HTTP load balancing](https://nginx.org/en/docs/http/load_balancing.html)
- [Nginx — HTTP Upstream module](https://nginx.org/en/docs/http/ngx_http_upstream_module.html)
- [Nginx — Proxy module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html)
- [Nginx — Logging requests](https://nginx.org/en/docs/http/ngx_http_log_module.html)
- [Docker Compose — Networking](https://docs.docker.com/compose/how-tos/networking/)
- [Docker Compose — Services and depends_on](https://docs.docker.com/reference/compose-file/services/#depends_on)
- [Docker Compose — Healthcheck](https://docs.docker.com/reference/compose-file/services/#healthcheck)
