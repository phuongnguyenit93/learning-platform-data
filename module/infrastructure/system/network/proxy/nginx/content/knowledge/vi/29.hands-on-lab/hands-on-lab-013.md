# Đo tải trước và sau khi điều chỉnh kết nối, bộ đệm hoặc nén

## 1. Mục tiêu bài thực hành

Bài lab này giúp bạn đo hiệu năng Nginx trước và sau khi thay đổi một số cấu hình thường ảnh hưởng tới khả năng xử lý request và truyền response:

- **Kết nối:** số worker, `worker_connections`, keepalive giữa client và Nginx, tái sử dụng kết nối Nginx tới upstream.
- **Bộ đệm:** `proxy_buffering`, `proxy_buffer_size`, `proxy_buffers` và `proxy_busy_buffers_size`.
- **Nén:** gzip cho response dạng văn bản như JSON, HTML, CSS và JavaScript.

Bạn dựng một Nginx reverse proxy trước một API Node.js trong Docker Compose. Công cụ `wrk` tạo tải từ máy host hoặc máy load generator riêng. Bạn đo cùng endpoint, cùng số client đồng thời và cùng thời lượng ở cấu hình baseline, sau đó điều chỉnh từng nhóm tham số rồi đo lại.

**Kết quả cần đạt:**

1. Dựng được môi trường Nginx và API có thể lặp lại.
2. Hiểu `worker_connections`, file descriptor và upstream keepalive.
3. Quan sát ảnh hưởng của proxy buffering với response lớn và client chậm.
4. Đo tỷ lệ byte giảm khi bật gzip và chi phí CPU đi kèm.
5. Thu thập requests/second, latency p50/p95/p99, lỗi kết nối, CPU và memory.
6. So sánh kết quả công bằng, biết khi nào cấu hình mới có lợi và khi nào chỉ chuyển nút thắt sang tài nguyên khác.

Bài học thuộc chương **Bài thực hành** của module **NETWORK_PROXY_NGINX**. Module thực hành cấu hình Nginx làm web server và reverse proxy với virtual host, location, upstream, cân bằng tải và TLS/HTTPS; nội dung mở rộng sang cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước các backend.

## 2. Nguyên tắc đo tải

### 2.1. Đo baseline trước khi tối ưu

Baseline là kết quả của cấu hình ban đầu trong một môi trường xác định. Nó là mốc để so sánh, không phải một con số hiệu năng chung cho mọi máy.

Ghi lại ít nhất:
- CPU, số core và memory của máy host.
- Phiên bản Docker, Nginx, Node.js và `wrk`.
- Cấu hình Nginx đang chạy.
- Endpoint, kích thước response và HTTP version.
- Số thread, số connection và thời gian mỗi lần chạy.
- Requests/second, latency và socket errors từ `wrk`.
- CPU/memory của container Nginx và API.

Chạy warm-up trước khi ghi số liệu. Mỗi cấu hình nên chạy ít nhất ba lần với cùng điều kiện và so sánh median. Không chạy benchmark đồng thời với build, backup hoặc workload khác trên cùng máy.

### 2.2. Đo từng thay đổi riêng

Không thay tất cả tham số cùng lúc rồi kết luận tham số nào tạo ra cải thiện. Dùng thứ tự thực nghiệm:

1. Baseline: cấu hình ban đầu, chưa bật upstream keepalive, buffer mở rộng hoặc gzip.
2. Giai đoạn A — Kết nối: chỉ thay đổi worker capacity và upstream keepalive.
3. Giai đoạn B — Bộ đệm: giữ cấu hình kết nối đã đo, chỉ thay đổi buffer policy.
4. Giai đoạn C — Gzip/combined: giữ kết nối và buffer, thêm gzip rồi đo cấu hình tổng hợp.

Ở mỗi giai đoạn, chỉ thay đổi nhóm đang kiểm tra. Nếu thay đổi nhiều tham số trong cùng nhóm, ghi rõ chúng là một gói thay đổi.

### 2.3. Các chỉ số cần hiểu

| Chỉ số | Ý nghĩa | Cách diễn giải |
|---|---|---|
| Requests/sec | Số request hoàn thành mỗi giây | Cao hơn thường tốt hơn nếu response vẫn đúng |
| Average latency | Thời gian phản hồi trung bình | Có thể che giấu request chậm ở đuôi phân phối |
| p50 / p95 / p99 | Phân vị độ trễ | p95/p99 tăng có thể báo hiệu queueing hoặc nghẽn |
| Socket errors | Lỗi connect, read, write hoặc timeout phía load generator | Phải kiểm tra trước khi tin requests/sec |
| CPU | Mức sử dụng CPU của Nginx và backend | Gzip có thể tăng CPU dù giảm byte truyền |
| Memory | Bộ nhớ container/process | Buffer lớn và nhiều connection có thể tăng memory |
| Bytes transferred | Lượng dữ liệu truyền | Dùng để đánh giá hiệu quả gzip và response size |

Không chọn cấu hình chỉ vì requests/sec cao. Một cấu hình làm p99 tăng mạnh, tạo lỗi hoặc tiêu thụ CPU/memory vượt ngân sách không phải là tối ưu tốt.

### 2.4. Giới hạn của benchmark

`wrk` là load generator, không phải công cụ đo một hệ thống phân tán hoàn hảo. Máy chạy `wrk` có thể trở thành nút thắt CPU, socket hoặc network. Kết quả local trên một máy cũng không đại diện đầy đủ cho TLS, WAN, CDN, nhiều Nginx worker hay nhiều backend production.

Nếu load generator chạm trần CPU hoặc xuất hiện nhiều socket errors ở phía client, giảm concurrency hoặc chạy load generator trên máy riêng trước khi kết luận Nginx đã đạt giới hạn.

## 3. Chuẩn bị môi trường

### 3.1. Điều kiện

Cần có:
- Docker Engine hoặc Docker Desktop và Docker Compose plugin.
- `wrk` trên máy host hoặc máy Linux riêng dùng làm load generator.
- Terminal có `curl`.
- Ít nhất hai CPU core và đủ memory để chạy hai container cùng load generator.

Kiểm tra:

~~~bash
docker version
docker compose version
curl --version
wrk --version
~~~

Trên Windows, có thể chạy `wrk` trong WSL2 hoặc trên một máy Linux trong cùng mạng. Không chạy `wrk` bên trong container Nginx vì sẽ cạnh tranh CPU với proxy và làm sai lệch phép đo.

Các lệnh `bash` trong bài dùng Linux/macOS/WSL2. Trong Windows PowerShell, dùng `curl.exe` thay cho `curl` để gọi chương trình curl thay vì alias `Invoke-WebRequest`.

Ví dụ cài đặt trên Ubuntu/WSL2:

~~~bash
sudo apt-get update
sudo apt-get install -y wrk
~~~

Trên macOS:

~~~bash
brew install wrk
~~~

### 3.2. Cấu trúc thư mục

Tạo thư mục làm việc `nginx-performance-lab`:

~~~text
nginx-performance-lab/
├── compose.yaml
├── api/
│   └── server.js
└── nginx/
    ├── baseline.conf
    ├── connection.conf
    ├── buffered.conf
    ├── tuned.conf
    └── nginx.conf
~~~

- `compose.yaml` định nghĩa hai service.
- `api/server.js` tạo các endpoint health, payload và chẩn đoán kết nối.
- `nginx/baseline.conf` là cấu hình mốc.
- `nginx/connection.conf` là cấu hình chỉ điều chỉnh kết nối.
- `nginx/buffered.conf` là cấu hình đã thêm bộ đệm.
- `nginx/tuned.conf` là cấu hình tổng hợp cuối cùng, có cả keepalive, buffer và gzip.
- `nginx/nginx.conf` là file đang được mount vào container.

Tạo các thư mục `api` và `nginx` trước khi lưu file.

## 4. Tạo API backend dùng cho benchmark

### 4.1. File api/server.js

Backend dùng HTTP module tích hợp của Node.js, không cần cài package ngoài. Các endpoint được thiết kế để đo response nhỏ, response lớn và quan sát việc tái sử dụng upstream connection.

~~~javascript
const http = require('node:http');
const { URL } = require('node:url');

const server = http.createServer((req, res) => {
  const url = new URL(req.url, 'http://api.internal');

  res.setHeader('Cache-Control', 'no-store');

  if (req.method === 'GET' && url.pathname === '/health') {
    const body = JSON.stringify({ status: 'ok' });
    res.writeHead(200, {
      'Content-Type': 'application/json; charset=utf-8',
      'Content-Length': Buffer.byteLength(body)
    });
    res.end(body);
    return;
  }

  if (req.method === 'GET' && url.pathname === '/payload') {
    const requested = Number.parseInt(url.searchParams.get('bytes') || '262144', 10);
    const size = Number.isFinite(requested)
      ? Math.min(Math.max(requested, 1024), 1048576)
      : 262144;
    const body = JSON.stringify({ size, data: 'x'.repeat(size) });

    res.writeHead(200, {
      'Content-Type': 'application/json; charset=utf-8',
      'Content-Length': Buffer.byteLength(body)
    });
    res.end(body);
    return;
  }

  if (req.method === 'GET' && url.pathname === '/diag') {
    const body = JSON.stringify({
      remotePort: req.socket.remotePort,
      httpVersion: req.httpVersion,
      connection: req.headers.connection || ''
    });

    res.writeHead(200, {
      'Content-Type': 'application/json; charset=utf-8',
      'Content-Length': Buffer.byteLength(body)
    });
    res.end(body);
    return;
  }

  const body = JSON.stringify({ error: 'not found' });
  res.writeHead(404, {
    'Content-Type': 'application/json; charset=utf-8',
    'Content-Length': Buffer.byteLength(body)
  });
  res.end(body);
});

server.keepAliveTimeout = 65000;
server.headersTimeout = 66000;

server.listen(3000, '0.0.0.0', () => {
  console.log('Benchmark API listening on port 3000');
});
~~~

### 4.2. Ý nghĩa các endpoint

| Endpoint | Response | Mục đích |
|---|---|---|
| `GET /health` | JSON nhỏ | Đo chi phí kết nối và request cơ bản |
| `GET /payload?bytes=262144` | JSON có khoảng 256 KiB dữ liệu lặp | Đo buffer, truyền dữ liệu và gzip |
| `GET /diag` | JSON có remote port của socket backend | Quan sát Nginx có tái sử dụng upstream connection |
| Endpoint khác | JSON 404 | Kiểm tra route không tồn tại |

Endpoint `/payload` giới hạn dữ liệu tối đa khoảng 1 MiB để benchmark không vô tình cấp phát payload quá lớn. Dữ liệu lặp giúp gzip thể hiện rõ khả năng giảm byte; nó không đại diện cho mọi loại JSON production.

`Content-Length` được đặt rõ ràng để Nginx biết độ dài response và áp dụng `gzip_min_length` nhất quán. Backend giữ upstream keepalive trong 65 giây để phù hợp với thời gian cache idle connection trong cấu hình tuned.

### 4.3. File compose.yaml

~~~yaml
services:
  api:
    image: node:22-alpine
    working_dir: /app
    command: ["node", "server.js"]
    volumes:
      - ./api/server.js:/app/server.js:ro
    expose:
      - "3000"
    healthcheck:
      test:
        - CMD
        - node
        - -e
        - "fetch('http://127.0.0.1:3000/health').then(r => process.exit(r.ok ? 0 : 1)).catch(() => process.exit(1))"
      interval: 5s
      timeout: 2s
      retries: 10

  nginx:
    image: nginx:1.28-alpine
    ports:
      - "8080:80"
    volumes:
      - ./nginx/nginx.conf:/etc/nginx/nginx.conf:ro
    depends_on:
      api:
        condition: service_healthy
    ulimits:
      nofile:
        soft: 8192
        hard: 8192
~~~

Chỉ Nginx publish port 8080 ra host. API chỉ expose port 3000 trong Docker network, vì vậy load generator gọi Nginx qua `http://localhost:8080`, không gọi thẳng backend.

`depends_on` với `service_healthy` giúp Compose đợi health check thành công ở lần khởi động. Nó không phải cơ chế giám sát sức khỏe liên tục hoặc tự sửa upstream sau khi container API thay đổi địa chỉ.

## 5. Cấu hình baseline

### 5.1. File nginx/baseline.conf

Baseline giữ các thiết lập đơn giản để tạo mốc đo:
- Một worker process để dễ quan sát giới hạn trong lab.
- `worker_connections 128` cho mỗi worker.
- Không bật upstream keepalive; proxy dùng HTTP/1.0 và đóng kết nối tới upstream sau request.
- Dùng kích thước buffer mặc định của Nginx.
- Không bật gzip.

~~~nginx
worker_processes 1;
worker_rlimit_nofile 8192;

events {
    worker_connections 128;
}

http {
    include       /etc/nginx/mime.types;
    default_type  application/octet-stream;

    sendfile on;
    keepalive_timeout 5s;

    upstream api_backend {
        server api:3000;
    }

    server {
        listen 80 default_server;
        server_name _;

        location / {
            proxy_http_version 1.0;
            proxy_set_header Connection close;
            proxy_set_header Host $host;
            proxy_pass http://api_backend;
        }
    }
}
~~~

`worker_connections` là giới hạn số kết nối đồng thời của mỗi worker. Một request reverse proxy thường dùng ít nhất hai kết nối đồng thời: client-Nginx và Nginx-upstream. Vì vậy không thể hiểu `worker_connections 128` là 128 request proxy đồng thời. Số request thực tế còn phụ thuộc kết nối idle, các kết nối khác, số worker và file descriptor.

`worker_rlimit_nofile` và Compose `ulimits.nofile` đặt giới hạn file descriptor cho worker/container đủ cao để không vô tình làm phép đo baseline bị giới hạn bởi OS trước khi chạm `worker_connections`.

### 5.2. Lưu cấu hình baseline và khởi động

Trên Linux/macOS:

~~~bash
cp nginx/baseline.conf nginx/nginx.conf
docker compose up -d
docker compose ps
docker compose exec nginx nginx -t
~~~

Trên Windows PowerShell:

~~~powershell
Copy-Item .\nginx\baseline.conf .\nginx\nginx.conf
docker compose up -d
docker compose ps
docker compose exec nginx nginx -t
~~~

Nếu API chưa healthy hoặc Nginx không khởi động, đọc log:

~~~bash
docker compose logs --tail=100 api
docker compose logs --tail=100 nginx
~~~

### 5.3. Kiểm tra chức năng trước khi đo

~~~bash
curl -i http://localhost:8080/health
curl -i http://localhost:8080/payload?bytes=262144
curl -i http://localhost:8080/diag
~~~

Kỳ vọng cả ba endpoint trả 200. `/payload` trả JSON lớn; `/diag` cho biết port phía backend nhìn thấy. Chỉ bắt đầu benchmark khi health check và response đã ổn định.

## 6. Đo baseline

### 6.1. Chạy warm-up

Warm-up giúp giảm ảnh hưởng của khởi động container, JIT compilation và cache ban đầu:

~~~bash
wrk -t2 -c20 -d15s --latency http://localhost:8080/health
~~~

Không ghi kết quả warm-up vào bảng so sánh.

### 6.2. Đo endpoint nhỏ để quan sát kết nối

~~~bash
wrk -t4 -c100 -d45s --latency http://localhost:8080/health
~~~

Ghi lại:
- Requests/sec.
- Latency average, stdev, max và phân vị.
- Socket errors (connect, read, write, timeout).
- CPU và memory của Nginx/API trong thời gian chạy.

Với baseline một worker và 128 worker connections, tải 100 client đồng thời có thể làm Nginx chạm giới hạn vì mỗi request proxy cần cả socket client và socket upstream. Nếu có lỗi kết nối, ghi nhận chúng; sau đó có thể chạy lại với `-c40` để có một mốc không bão hòa.

### 6.3. Đo endpoint có response lớn

~~~bash
wrk -t4 -c40 -d45s --latency 'http://localhost:8080/payload?bytes=262144'
~~~

Response lớn giúp quan sát throughput và chi phí truyền dữ liệu. Baseline chưa nén, nên lượng byte truyền gần với kích thước JSON ban đầu cộng HTTP overhead.

Không so sánh endpoint `/health` của baseline với `/payload` của tuned. Endpoint, kích thước response và concurrency phải giống nhau.

### 6.4. Ghi kết quả

Dùng bảng sau để lưu số liệu từng lần chạy:

| Cấu hình | Endpoint | Threads | Connections | Duration | Requests/sec | p50 | p95 | p99 | Socket errors | CPU Nginx/API | Memory |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|---|
| Baseline | `/health` | 4 | 100 | 45s |  |  |  |  |  |  |  |
| Baseline | `/payload?bytes=262144` | 4 | 40 | 45s |  |  |  |  |  |  |  |

Chạy tối thiểu ba lần cho mỗi endpoint. Dùng median của ba lần, đồng thời giữ lại lần chạy có socket error để điều tra thay vì bỏ qua.

## 7. Điều chỉnh kết nối và worker capacity

### 7.1. File nginx/connection.conf — giai đoạn kết nối

Bắt đầu bằng cách chỉ thay đổi phần worker và upstream. Ở giai đoạn A, chưa thêm buffer mở rộng hoặc gzip:

~~~nginx
worker_processes auto;
worker_rlimit_nofile 8192;

events {
    worker_connections 4096;
    multi_accept on;
}

http {
    include       /etc/nginx/mime.types;
    default_type  application/octet-stream;

    sendfile on;
    tcp_nopush on;
    keepalive_timeout 30s;
    keepalive_requests 1000;

    upstream api_backend {
        server api:3000;
        keepalive 64;
        keepalive_timeout 50s;
        keepalive_requests 1000;
    }

    server {
        listen 80 default_server;
        server_name _;

        location / {
            proxy_http_version 1.1;
            proxy_set_header Connection "";
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;

            proxy_connect_timeout 3s;
            proxy_read_timeout 30s;

            proxy_pass http://api_backend;
        }
    }
}
~~~

Lưu code block này thành file `nginx/connection.conf` để dùng cho giai đoạn A.

Thay đổi chính:
- `worker_processes auto` tạo worker theo số CPU khả dụng mà Nginx nhìn thấy.
- `worker_connections 4096` tăng số kết nối tối đa mỗi worker; giới hạn file descriptor vẫn phải đủ lớn.
- `keepalive_timeout 30s` giữ kết nối idle từ client tới Nginx lâu hơn.
- `keepalive 64` trong upstream giữ tối đa 64 kết nối upstream idle trong cache của mỗi worker.
- `proxy_http_version 1.1` và `proxy_set_header Connection ""` cho phép kết nối upstream persistent.
- `keepalive_requests` giới hạn số request qua một keepalive connection trước khi Nginx đóng nó để tạo kết nối mới.

Lưu ý: `keepalive 64` là số kết nối upstream idle được cache trên mỗi worker, không phải giới hạn tổng kết nối active tới backend. Nếu có nhiều worker, tổng số idle connection cache có thể lớn hơn 64.

### 7.2. Phân biệt hai loại keepalive

| Cấu hình | Kết nối được giữ |
|---|---|
| `keepalive_timeout` trong `http`/`server` | Kết nối client tới Nginx sau khi response hoàn tất |
| `keepalive` trong `upstream` | Số kết nối upstream idle được cache cho mỗi worker |
| `keepalive_timeout` trong `upstream` | Thời gian giữ một kết nối upstream idle trong cache |
| Node `server.keepAliveTimeout` | Thời gian backend giữ socket HTTP idle |

Cấu hình tuned đặt upstream idle timeout của Nginx là 50 giây, ngắn hơn Node keepalive timeout 65 giây. Điều này giảm khả năng Nginx giữ socket lâu hơn backend và nhận phải socket đã bị backend đóng.

### 7.3. Kiểm tra tái sử dụng kết nối upstream

Sau khi bật giai đoạn A, gửi nhiều request tuần tự:

~~~bash
for i in 1 2 3 4 5; do
  curl -sS http://localhost:8080/diag
  printf '\n'
done
~~~

Trên PowerShell:

~~~powershell
1..5 | ForEach-Object { curl.exe -sS http://localhost:8080/diag }
~~~

Khi upstream keepalive hoạt động, các request tuần tự qua cùng worker thường quan sát được cùng `remotePort` ở backend. Giá trị có thể thay đổi nếu connection hết hạn, worker khác xử lý request hoặc backend đóng socket. Dùng kết quả này làm minh họa, không dùng một chuỗi curl tuần tự để kết luận throughput.

### 7.4. Đo lại riêng giai đoạn kết nối

Lưu cấu hình A, kiểm tra và reload:

~~~bash
cp nginx/connection.conf nginx/nginx.conf
docker compose exec nginx nginx -t
docker compose exec nginx nginx -s reload
~~~

Trên PowerShell:

~~~powershell
Copy-Item .\nginx\connection.conf .\nginx\nginx.conf
docker compose exec nginx nginx -t
docker compose exec nginx nginx -s reload
~~~

Ở thời điểm này `connection.conf` chỉ chứa phần kết nối của giai đoạn A. Chạy lại đúng các lệnh `wrk` và cùng concurrency như baseline. Ghi riêng kết quả A trước khi thêm buffer hoặc gzip.

`worker_connections` tăng không tự làm backend nhanh hơn. Nó chỉ tăng khả năng giữ nhiều kết nối; nếu CPU, backend, network hoặc file descriptor đã là nút thắt, throughput có thể không tăng và memory/socket usage có thể cao hơn.

## 8. Điều chỉnh bộ đệm proxy

### 8.1. Vì sao bộ đệm ảnh hưởng hiệu năng?

Khi `proxy_buffering on`, Nginx đọc response từ upstream vào buffer của nó rồi gửi dữ liệu tới client. Nếu client đọc chậm, Nginx có thể tiếp tục giải phóng upstream sau khi đã nhận response, dùng memory buffer hoặc ghi phần dư ra temporary file. Điều này giảm thời gian backend phải giữ kết nối chỉ vì một client chậm.

Khi `proxy_buffering off`, Nginx chuyển dữ liệu response tới client đồng bộ hơn với tốc độ nhận từ upstream. Client chậm có thể khiến upstream phải giữ kết nối lâu hơn. Đổi lại, Nginx không phải buffer response theo cách tương tự.

Các directive chính:

| Directive | Vai trò |
|---|---|
| `proxy_buffering` | Bật/tắt buffering response từ upstream |
| `proxy_buffer_size` | Kích thước buffer đầu tiên, thường dùng để đọc response header |
| `proxy_buffers` | Số lượng và kích thước buffer dùng cho phần còn lại của response |
| `proxy_busy_buffers_size` | Giới hạn lượng buffer đang bận gửi cho client trong khi phần khác có thể tiếp tục được đọc |

### 8.2. Cấu hình giai đoạn B

Tạo `buffered.conf` từ `connection.conf`, sau đó thêm các directive buffer vào location proxy. Có thể dùng cấu hình đầy đủ sau:

~~~nginx
worker_processes auto;
worker_rlimit_nofile 8192;

events {
    worker_connections 4096;
    multi_accept on;
}

http {
    include       /etc/nginx/mime.types;
    default_type  application/octet-stream;

    sendfile on;
    tcp_nopush on;
    keepalive_timeout 30s;
    keepalive_requests 1000;

    upstream api_backend {
        server api:3000;
        keepalive 64;
        keepalive_timeout 50s;
        keepalive_requests 1000;
    }

    server {
        listen 80 default_server;
        server_name _;

        location / {
            proxy_http_version 1.1;
            proxy_set_header Connection "";
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;

            proxy_connect_timeout 3s;
            proxy_read_timeout 30s;

            proxy_buffering on;
            proxy_buffer_size 16k;
            proxy_buffers 16 16k;
            proxy_busy_buffers_size 64k;

            proxy_pass http://api_backend;
        }
    }
}
~~~

Với cấu hình trên, tổng dung lượng buffer response được khai báo cho một request có thể lên tới khoảng 272 KiB (buffer đầu 16 KiB cộng 16 buffer × 16 KiB), chưa tính overhead. Đây là ngân sách cấu hình tối đa theo các buffer; Nginx cấp phát theo nhu cầu thực tế. Khi có nhiều response lớn đồng thời, memory có thể tăng đáng kể. Phần vượt buffer có thể được ghi ra proxy temporary file khi buffering bật.

Lưu toàn bộ cấu hình ở trên thành `nginx/buffered.conf`. Nạp cấu hình giai đoạn B:

~~~bash
cp nginx/buffered.conf nginx/nginx.conf
docker compose exec nginx nginx -t
docker compose exec nginx nginx -s reload
~~~

Trên PowerShell:

~~~powershell
Copy-Item .\nginx\buffered.conf .\nginx\nginx.conf
docker compose exec nginx nginx -t
docker compose exec nginx nginx -s reload
~~~

Chạy lại phép đo `/payload?bytes=262144` và slow-client test. Ghi kết quả B riêng so với A; không bật gzip trong giai đoạn này.

`proxy_buffer_size` cũng ảnh hưởng khả năng đọc response header. Nếu upstream gửi header quá lớn so với buffer đầu, Nginx có thể báo `upstream sent too big header`. Chỉ tăng giá trị khi log chứng minh header lớn là nguyên nhân; không tăng buffer toàn cục theo cảm tính.

### 8.3. Kiểm tra buffering với client chậm

Dùng response 1 MiB và giới hạn tốc độ tải của client:

~~~bash
curl --limit-rate 64k -o /dev/null \
  -w 'total_seconds=%{time_total} downloaded_bytes=%{size_download}\n' \
  'http://localhost:8080/payload?bytes=1048576'
~~~

Quan sát `docker stats` và Nginx access log trong khi request chạy. Với buffering bật, Nginx có thể đọc response upstream nhanh rồi tiếp tục gửi dữ liệu cho client chậm từ buffer hoặc temporary file. Với buffering tắt, tốc độ client có thể giữ upstream response connection lâu hơn.

Để so sánh, chỉ thay `proxy_buffering on` thành `off` trong một lượt thử riêng; giữ nguyên kích thước buffer, endpoint và tốc độ client. Sau đó bật lại `on` và chạy lại. Không thay đồng thời keepalive hoặc gzip trong phép thử này.

### 8.4. Khi nào nên tăng buffer?

Tăng buffer có thể hữu ích khi:
- Response upstream lớn và log cho thấy ghi temporary file nhiều.
- Response header lớn nhưng hợp lệ.
- Backend bị giữ kết nối lâu do client tải chậm và buffering đang bị tắt.

Tăng buffer có thể gây hại khi:
- Có nhiều response lớn đồng thời.
- Nginx container có memory limit thấp.
- Response vốn nhỏ, không có dấu hiệu buffer là nút thắt.
- Buffer lớn chỉ che giấu backend tạo response quá lớn.

Với download lớn hoặc streaming, lựa chọn buffering phụ thuộc yêu cầu latency, memory, disk I/O và khả năng chịu tải của backend. Không có một bộ buffer tối ưu cho mọi endpoint.

## 9. Điều chỉnh gzip và đo lượng dữ liệu

### 9.1. Cấu hình gzip

Gzip giảm lượng byte truyền cho nội dung có thể nén, đổi lại Nginx cần CPU để nén response. Thêm các directive sau vào context `http` của cấu hình:

~~~nginx
gzip on;
gzip_min_length 1024;
gzip_comp_level 4;
gzip_vary on;
gzip_proxied any;
gzip_types
    application/json
    application/javascript
    application/xml
    text/plain
    text/css;
~~~

Ý nghĩa:
- `gzip on` bật gzip filter.
- `gzip_min_length 1024` chỉ nén response đủ dài khi Nginx biết Content-Length.
- `gzip_comp_level 4` chọn mức nén vừa phải để cân bằng CPU và kích thước.
- `gzip_vary on` thêm `Vary: Accept-Encoding` để cache phân biệt response nén và không nén.
- `gzip_proxied any` cho phép nén response được proxy theo policy của directive.
- `gzip_types` liệt kê các MIME type cần nén; `text/html` vốn được Nginx xử lý mặc định.

Không nén mọi loại dữ liệu. Ảnh JPEG/PNG, video và file đã nén thường không giảm đáng kể kích thước nhưng vẫn tiêu thụ CPU. Với TLS, tránh nén nội dung bí mật có thể bị kiểm soát một phần bởi attacker nếu hệ thống có nguy cơ compression side-channel; đánh giá theo threat model.

### 9.2. Đo response không nén và có gzip

Thực hiện phần kiểm tra này sau khi đã nạp `tuned.conf` ở mục 10.2. Trước thời điểm đó, cấu hình giai đoạn B chưa bật gzip nên response vẫn được gửi không nén.

Đo số byte tải về khi không gửi `Accept-Encoding`:

~~~bash
curl -sS -o /dev/null \
  -w 'plain_bytes=%{size_download}\n' \
  'http://localhost:8080/payload?bytes=262144'
~~~

Sau đó yêu cầu gzip:

~~~bash
curl -H 'Accept-Encoding: gzip' -sS -D - -o /dev/null \
  -w 'gzip_bytes=%{size_download}\n' \
  'http://localhost:8080/payload?bytes=262144'
~~~

Lệnh thứ hai không dùng `--compressed`, vì mục tiêu là đo byte nén truyền qua mạng, không giải nén ở curl. Kiểm tra response header có `Content-Encoding: gzip` và `Vary: Accept-Encoding`.

Tính tỷ lệ giảm byte:

~~~text
compression_reduction_percent =
  (1 - gzip_bytes / plain_bytes) * 100
~~~

Dữ liệu lặp trong lab nén rất tốt, nên tỷ lệ giảm byte sẽ cao hơn nhiều JSON có dữ liệu ngẫu nhiên hoặc đã được nén. Đừng dùng tỷ lệ của payload giả này làm dự báo trực tiếp cho production.

### 9.3. Đo tải CPU khi bật gzip

Trước khi bật gzip, khi `buffered.conf` đang chạy, đo một lần có gửi header `Accept-Encoding: gzip`. Server vẫn trả response không nén ở giai đoạn B; lần đo này tạo mốc so sánh có cùng request header:

~~~bash
wrk -t4 -c40 -d45s --latency \
  -H 'Accept-Encoding: gzip' \
  'http://localhost:8080/payload?bytes=262144'
~~~

Sau đó chuyển sang cấu hình tuned ở phần 10 và chạy lại đúng lệnh trên. Chạy lại `wrk` với cùng endpoint `/payload`, cùng thread/connection/duration và header `Accept-Encoding: gzip`:

~~~bash
wrk -t4 -c40 -d45s --latency \
  -H 'Accept-Encoding: gzip' \
  'http://localhost:8080/payload?bytes=262144'
~~~

So sánh hai lần chạy có cùng header `Accept-Encoding: gzip` ở giai đoạn B và C. Dùng phép đo curl ở phần 9.2 để so sánh số byte giữa response không nén và response nén:
- Requests/sec.
- p95/p99 latency.
- CPU Nginx.
- CPU API.
- Bytes transferred.
- Socket errors.

Gzip có thể làm network throughput tốt hơn nhưng CPU Nginx cao hơn. Nếu Nginx CPU chạm trần, requests/sec có thể giảm dù byte truyền ít hơn. Nếu network là nút thắt, gzip có thể cải thiện latency và throughput.

Giai đoạn C dùng cấu hình tổng hợp ở phần 10.1; cấu hình này giữ nguyên keepalive và buffer của B rồi thêm gzip. Vì vậy so sánh C với B để đánh giá tác động tăng thêm của gzip, còn so sánh C với baseline để đánh giá toàn bộ gói thay đổi.

### 9.4. Các lưu ý về cache và gzip

- Cache phải lưu đúng biến thể theo `Accept-Encoding`; `Vary: Accept-Encoding` giúp cache HTTP phân biệt biến thể.
- Không nén response đã được nén ở upstream nếu không cần thiết.
- Không bật gzip cho binary media hoặc mọi MIME type một cách mặc định.
- Kiểm tra client không hỗ trợ gzip; Nginx phải gửi response không nén khi client không quảng bá `Accept-Encoding: gzip`.
- Đo CPU và bytes cùng lúc để thấy trade-off thay vì chỉ nhìn tỷ lệ nén.

## 10. Cấu hình tuned tổng hợp

### 10.1. File nginx/tuned.conf

Sau khi đã đo riêng giai đoạn kết nối, bộ đệm và gzip, dùng cấu hình tổng hợp sau để xác nhận các thay đổi cùng hoạt động:

~~~nginx
worker_processes auto;
worker_rlimit_nofile 8192;

events {
    worker_connections 4096;
    multi_accept on;
}

http {
    include       /etc/nginx/mime.types;
    default_type  application/octet-stream;

    sendfile on;
    tcp_nopush on;
    keepalive_timeout 30s;
    keepalive_requests 1000;

    upstream api_backend {
        server api:3000;
        keepalive 64;
        keepalive_timeout 50s;
        keepalive_requests 1000;
    }

    gzip on;
    gzip_min_length 1024;
    gzip_comp_level 4;
    gzip_vary on;
    gzip_proxied any;
    gzip_types
        application/json
        application/javascript
        application/xml
        text/plain
        text/css;

    server {
        listen 80 default_server;
        server_name _;

        location / {
            proxy_http_version 1.1;
            proxy_set_header Connection "";
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;

            proxy_connect_timeout 3s;
            proxy_read_timeout 30s;

            proxy_buffering on;
            proxy_buffer_size 16k;
            proxy_buffers 16 16k;
            proxy_busy_buffers_size 64k;

            proxy_pass http://api_backend;
        }
    }
}
~~~

### 10.2. Chuyển sang cấu hình tổng hợp

Trên Linux/macOS:

~~~bash
cp nginx/tuned.conf nginx/nginx.conf
docker compose exec nginx nginx -t
docker compose exec nginx nginx -s reload
~~~

Trên PowerShell:

~~~powershell
Copy-Item .\nginx\tuned.conf .\nginx\nginx.conf
docker compose exec nginx nginx -t
docker compose exec nginx nginx -s reload
~~~

Chỉ reload khi `nginx -t` thành công. Nếu reload thất bại, xem error log và khôi phục file cấu hình gần nhất đã kiểm tra.

### 10.3. Đo combined và so sánh

Chạy lại đúng các phép đo baseline:
- `/health` với cùng thread, connection và duration.
- `/payload?bytes=262144` với cùng thread, connection và duration.
- Curl gzip và non-gzip để ghi lượng byte.
- Curl slow-client để kiểm tra buffering.

Cấu hình tổng hợp có thể không đạt đúng tổng mức cải thiện của từng thay đổi riêng do CPU, network và backend tương tác với nhau. Ghi kết quả combined như một lần đo độc lập, không cộng phần trăm cải thiện của từng giai đoạn.

## 11. Đọc kết quả và đánh giá cấu hình

### 11.1. Đo tài nguyên trong lúc benchmark

Mở một terminal riêng và chạy:

~~~bash
docker compose stats
~~~

Ghi CPU và memory của cả Nginx lẫn API trong thời gian `wrk` chạy. Có thể dùng thêm:

~~~bash
docker stats --no-stream
~~~

Đọc log sau mỗi lượt:

~~~bash
docker compose logs --tail=100 nginx
docker compose logs --tail=100 api
~~~

Kiểm tra config đang chạy:

~~~bash
docker compose exec nginx nginx -T
~~~

Output `nginx -T` có thể chứa hostname, đường dẫn và thông tin nội bộ; không đưa nguyên văn vào ticket công khai.

### 11.2. Bảng tổng hợp các giai đoạn

Ghi kết quả median của tối thiểu ba lần chạy cho mỗi endpoint:

| Giai đoạn | Thay đổi mới | Health RPS | Health p95/p99 | Payload RPS | Payload p95/p99 | Payload bytes | CPU Nginx | CPU API | Errors |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| Baseline | Chưa tối ưu |  |  |  |  |  |  |  |  |
| A — Connection | Worker capacity + upstream keepalive |  |  |  |  |  |  |  |  |
| B — Buffer | Buffer sizes cho response proxy |  |  |  |  |  |  |  |  |
| C — Gzip/combined | A + B, thêm nén response text |  |  |  |  |  |  |  |  |

Để so sánh hiệu năng gzip, giữ nguyên endpoint, payload, thread, connection, duration và header `Accept-Encoding: gzip` giữa giai đoạn B và C. Ghi `size_download` từ curl ở phần 9.2 hoặc bytes transferred từ load generator để đánh giá mức giảm byte.

### 11.3. Tính mức thay đổi

Với throughput:

~~~text
throughput_change_percent =
  (new_rps - baseline_rps) / baseline_rps * 100
~~~

Với latency, giá trị âm là giảm độ trễ:

~~~text
latency_change_percent =
  (new_latency - baseline_latency) / baseline_latency * 100
~~~

Với lượng byte giảm do gzip:

~~~text
bytes_reduction_percent =
  (plain_bytes - gzip_bytes) / plain_bytes * 100
~~~

Không gộp throughput và latency thành một điểm số duy nhất nếu chưa có SLO/weighting rõ ràng. Một cấu hình tăng throughput nhưng làm p99 vượt SLO có thể không phù hợp.

### 11.4. Diễn giải các kiểu kết quả

| Quan sát | Khả năng | Hướng tiếp theo |
|---|---|---|
| A tăng RPS, giảm connect overhead, CPU gần như không đổi | Upstream keepalive giảm chi phí tạo kết nối | Giữ cấu hình và kiểm tra tải cao hơn |
| A không cải thiện | Backend hoặc load generator mới là nút thắt; workload chưa bị connection churn giới hạn | Xem CPU, upstream latency và socket metrics |
| B giảm thời gian backend giữ kết nối khi client chậm | Buffering tách tốc độ upstream khỏi tốc độ client | Kiểm tra memory và temporary file I/O |
| B tăng memory mạnh | Buffer lớn nhân với nhiều response đồng thời | Giảm số/kích thước buffer hoặc chỉ áp dụng cho route cần thiết |
| C giảm bytes rõ nhưng CPU Nginx tăng | Gzip đổi CPU lấy network bandwidth | Chọn compression level thấp hơn hoặc chỉ nén MIME/response phù hợp |
| C tăng latency p99 và CPU chạm trần | Nén đang trở thành nút thắt CPU | Giảm compression level, giới hạn gzip hoặc bổ sung CPU |
| Combined kém hơn từng giai đoạn riêng | Các thay đổi tương tác hoặc tài nguyên bị bão hòa | Bỏ từng nhóm một để tìm tổ hợp ổn định |
| Socket errors tăng | Đã chạm giới hạn kết nối, file descriptor hoặc load generator | Kiểm tra error log, ulimit và CPU load generator |

### 11.5. Ước lượng capacity kết nối

Giới hạn lý thuyết của một worker là `worker_connections` kết nối đồng thời. Với reverse proxy, một request đang được proxy thường chiếm một kết nối client và một kết nối upstream. Vì vậy ước lượng sơ bộ số request proxy đồng thời có thể gần:

~~~text
proxied_requests_per_worker ≈ worker_connections / 2
~~~

Tổng capacity lý thuyết cần xét số worker, kết nối idle, kết nối quản trị, file descriptor và giới hạn OS. Đây chỉ là ước lượng để hiểu vì sao số request nhỏ hơn số connection; không dùng nó làm capacity production nếu chưa load test thực tế.

`keepalive` trong upstream giúp giảm số lần tạo TCP connection, nhưng các kết nối idle vẫn chiếm socket và file descriptor. Tăng số worker/connection không thay thế việc kiểm tra giới hạn `nofile`, memory, backend connection pool và giới hạn của load balancer.

## 12. Lỗi thường gặp khi benchmark và tuning

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| `worker_connections are not enough` | Số kết nối đồng thời vượt giới hạn mỗi worker | Tăng có kiểm soát `worker_connections`, kiểm tra `worker_rlimit_nofile` và Compose `ulimits.nofile` |
| Nginx trả 502 sau khi bật upstream keepalive | Backend đóng idle socket sớm hơn Nginx hoặc backend không xử lý persistent connection đúng | So sánh upstream idle timeout, giữ Node timeout dài hơn Nginx upstream timeout và kiểm tra error log |
| `upstream sent too big header` | Response header upstream vượt `proxy_buffer_size` | Kiểm tra header thực tế rồi tăng buffer đầu ở đúng location nếu cần |
| Không thấy `Content-Encoding: gzip` | Client không gửi Accept-Encoding, MIME type không nằm trong gzip_types, response nhỏ hơn gzip_min_length hoặc gzip chưa được bật | Kiểm tra request header, Content-Type, Content-Length và config hiệu lực |
| Gzip không giảm nhiều byte | Payload khó nén hoặc đã được nén | Đo bằng dữ liệu gần production; không ép nén media đã nén |
| CPU Nginx tăng cao khi gzip | Compression level hoặc concurrency quá lớn | Giảm `gzip_comp_level`, giới hạn MIME/route hoặc cân nhắc tài nguyên CPU |
| Memory tăng khi buffer lớn | Nhiều response lớn đồng thời sử dụng buffer | Giảm buffer hoặc áp dụng có chọn lọc theo location |
| RPS dao động mạnh giữa các lần chạy | Warm-up chưa đủ, CPU khác tải, load generator chạm trần hoặc network nhiễu | Cố định điều kiện, chạy ba lần trở lên và dùng median |
| `wrk` báo socket errors | Load generator hoặc Nginx/backend đã chạm giới hạn | Kiểm tra lỗi ở cả client và server; giảm concurrency để xác định điểm bão hòa |
| `nginx -t` thành công nhưng reload không đổi kết quả | File đang mount không phải file vừa sửa hoặc request tới container/port khác | Kiểm tra đường dẫn mount, `nginx -T`, container và URL |

Nếu benchmark bị giới hạn bởi CPU của API, tăng `worker_connections` hoặc buffer ở Nginx sẽ không làm backend xử lý nhanh hơn. Phân biệt rõ giới hạn của proxy, backend và load generator trước khi thay đổi production.

## 13. Bài tập thực hành kèm đáp án gợi ý

### Bài 1 — Tính capacity sơ bộ

Một Nginx có 2 worker và `worker_connections 1024`. Ước lượng số request proxy đồng thời tối đa theo mô hình mỗi request cần một client socket và một upstream socket.

**Gợi ý:** Ước lượng thô là 2 × 1024 / 2 = 1024 request proxy đồng thời, trước khi trừ connection idle và các socket khác. Capacity thực tế còn phụ thuộc file descriptor và giới hạn OS.

### Bài 2 — Upstream keepalive không hoạt động

Sau khi cấu hình `keepalive 64`, `/diag` vẫn thường xuyên cho remote port khác nhau.

**Gợi ý:** Kiểm tra `proxy_http_version 1.1`, `proxy_set_header Connection ""`, upstream keepalive và timeout idle của backend. Một remote port thay đổi đơn lẻ chưa đủ kết luận; lặp lại request tuần tự qua cùng worker.

### Bài 3 — Worker connections không đủ

Khi chạy `wrk -c300`, Nginx ghi `worker_connections are not enough`.

**Gợi ý:** Xác định số worker và số socket mỗi request proxy sử dụng. Tăng worker_connections và file descriptor theo giới hạn container/OS, rồi chạy lại với concurrency tăng từng bước.

### Bài 4 — Buffering và client chậm

Một client tải file lớn với tốc độ thấp khiến backend giữ connection lâu.

**Gợi ý:** So sánh `proxy_buffering on` và `off` bằng cùng payload và `curl --limit-rate`. Khi bật, Nginx có thể buffer response và giải phóng upstream sớm hơn; theo dõi memory và temporary file.

### Bài 5 — Buffer lớn gây memory pressure

Bạn tăng `proxy_buffers` cho mọi route và memory Nginx tăng khi concurrency cao.

**Gợi ý:** Buffer budget nhân với số response đồng thời. Giảm số/kích thước buffer hoặc chỉ áp dụng cho route trả response lớn; không tăng mặc định cho mọi endpoint.

### Bài 6 — Header gzip không xuất hiện

Client gửi `Accept-Encoding: gzip`, nhưng response JSON không có `Content-Encoding`.

**Gợi ý:** Kiểm tra `gzip on`, `gzip_types application/json`, `gzip_min_length`, Content-Length, response status và cấu hình `gzip_proxied` khi response đến từ upstream.

### Bài 7 — Gzip giảm byte nhưng latency tăng

RPS giảm và CPU Nginx chạm trần sau khi bật gzip.

**Gợi ý:** Nén đang đổi CPU lấy bandwidth. Thử compression level thấp hơn, chỉ nén response lớn hoặc đánh giá liệu network có thực sự là nút thắt.

### Bài 8 — Kết quả local tốt nhưng production không cải thiện

Benchmark local tăng RPS nhưng production không thay đổi.

**Gợi ý:** So sánh TLS, network RTT, CDN/LB, payload mix, CPU quota và backend concurrency. Lab local chỉ đo một topology đơn giản.

### Bài 9 — So sánh không công bằng

Baseline dùng `/health` với 20 connections, tuned dùng `/payload` với 100 connections.

**Gợi ý:** Chạy lại cùng endpoint, payload, thread, connection, duration và điều kiện warm-up. Chỉ thay đổi nhóm cấu hình cần đánh giá.

### Bài 10 — Chọn cấu hình production

Tuned tăng RPS 15% nhưng p99 tăng 40%, CPU Nginx đạt 95%.

**Gợi ý:** Không chọn chỉ dựa vào RPS. Kiểm tra SLO p99, giảm compression level hoặc buffer/concurrency, và thử lại để tìm điểm cân bằng.

## 14. Checklist hoàn thành

- [ ] Docker Compose khởi động API và Nginx thành công.
- [ ] Chỉ Nginx publish port ra host; API chỉ expose trong Docker network.
- [ ] Baseline config vượt qua `nginx -t`.
- [ ] `/health`, `/payload` và `/diag` đều trả response đúng.
- [ ] Đã chạy warm-up và ít nhất ba lần đo baseline.
- [ ] Đã ghi RPS, latency phân vị và socket errors.
- [ ] Đã đo riêng giai đoạn worker capacity/upstream keepalive.
- [ ] Đã xác minh upstream keepalive bằng `/diag`.
- [ ] Đã so sánh buffering bật/tắt với client chậm.
- [ ] Đã ghi memory và temporary file behavior khi response lớn.
- [ ] Đã kiểm tra `Content-Encoding: gzip` và `Vary: Accept-Encoding`.
- [ ] Đã đo bytes và CPU khi bật gzip.
- [ ] Đã chạy cấu hình combined với cùng workload như baseline.
- [ ] Đã xác định load generator hoặc backend có trở thành bottleneck không.
- [ ] Đã lưu cấu hình baseline để có thể rollback.
- [ ] Không suy ra kết quả production từ một lần benchmark local.

## 15. Tổng kết

Bài lab dùng cùng một API và cùng workload để so sánh Nginx trước và sau tuning. Ba nhóm thay đổi tác động lên các phần khác nhau của đường đi request:

1. **Kết nối:** `worker_processes`, `worker_connections`, client keepalive và upstream keepalive quyết định Nginx có thể giữ bao nhiêu kết nối và tái sử dụng socket ra sao.
2. **Bộ đệm:** `proxy_buffering` và các buffer size điều tiết cách Nginx nhận response từ upstream rồi gửi cho client chậm, đổi lại memory và disk I/O.
3. **Nén:** gzip giảm byte truyền cho nội dung phù hợp nhưng tiêu thụ CPU; cần đo cả bytes lẫn latency/CPU.

Benchmark có ý nghĩa khi endpoint, payload, concurrency, duration và môi trường được giữ cố định. Đọc requests/sec cùng p95/p99, socket errors, CPU và memory để nhận biết nút thắt. Cấu hình tốt là cấu hình đáp ứng SLO và giới hạn tài nguyên của hệ thống, không đơn thuần là cấu hình có một chỉ số cao nhất.

**Tài liệu tham khảo chính thức:**

- [Nginx — Worker processes and connections](https://nginx.org/en/docs/ngx_core_module.html#worker_connections)
- [Nginx — Upstream keepalive](https://nginx.org/en/docs/http/ngx_http_upstream_module.html#keepalive)
- [Nginx — Proxy buffering](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_buffering)
- [Nginx — Proxy buffer directives](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_buffers)
- [Nginx — Gzip module](https://nginx.org/en/docs/http/ngx_http_gzip_module.html)
- [Docker Compose — Resource and service configuration](https://docs.docker.com/reference/compose-file/services/)
- [wrk — HTTP benchmarking tool](https://github.com/wg/wrk)
