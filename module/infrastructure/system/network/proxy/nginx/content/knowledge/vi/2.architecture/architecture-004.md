# Phân biệt kết nối, yêu cầu, luồng HTTP/2 và tiến trình xử lý

Trong kiến trúc Nginx, bốn khái niệm **kết nối (connection)**, **yêu cầu HTTP (request)**, **luồng HTTP/2 (stream)** và **tiến trình xử lý (process)** có quan hệ với nhau nhưng nằm ở các lớp khác nhau. Nhầm lẫn chúng dễ dẫn đến những kết luận sai, chẳng hạn: “mỗi request mở một TCP connection”, “mỗi HTTP/2 stream dùng một worker” hoặc “`worker_connections` chính là số request đồng thời”.

Bài học thuộc chương **Kiến trúc** của module `NETWORK_PROXY_NGINX`. Các ví dụ đặt Nginx ở vai trò web server và reverse proxy trước backend, có TLS/HTTPS, upstream và cân bằng tải. Cách phân biệt này cũng giúp giải thích hoạt động của cache, WebSocket, gRPC, logging và các giới hạn tài nguyên trong Nginx.

Sau bài học, người học có thể:

- Chỉ ra **đơn vị** và **phạm vi tồn tại** của connection, request, HTTP/2 stream và process.
- Giải thích vì sao nhiều request đồng thời có thể đi qua **một** kết nối HTTP/2, nhưng cần **nhiều** kết nối upstream.
- Mô tả master/worker, xử lý theo sự kiện và vòng đời một request qua Nginx.
- Đọc cấu hình và access log để không nhầm số socket, số request, số stream với số worker.
- Chẩn đoán các trường hợp giới hạn kết nối, nghẽn xử lý hoặc sai kỳ vọng khi proxy HTTP/2 đến backend.

## 1. Bốn khái niệm nằm ở bốn phạm vi khác nhau

| Khái niệm | Bản chất | Được tạo khi nào? | Phạm vi / vòng đời | Điều **không** đồng nghĩa |
| --- | --- | --- | --- | --- |
| **Connection** | Một kết nối mạng, thông thường là TCP socket giữa hai đầu; HTTPS có thêm TLS trên TCP | Hai đầu thiết lập kết nối | Có thể sống qua nhiều request nhờ keep-alive; đóng khi hết hạn, có lỗi hoặc một đầu chủ động đóng | Không phải một request |
| **HTTP request** | Một thông điệp HTTP: method, đích, headers và body nếu có; Nginx có ngữ cảnh xử lý riêng | Client gửi một yêu cầu HTTP | Từ khi nhận, xử lý, đến khi hoàn tất hoặc hủy | Không phải một TCP socket, cũng không phải một OS process |
| **HTTP/2 stream** | Một kênh logic có ID trong **một kết nối HTTP/2**, vận chuyển các frame của một trao đổi request/response | Một phía mở stream qua frame HTTP/2 | Tồn tại trong connection cha; có thể hoạt động đồng thời với stream khác | Không phải một TCP connection hay một worker |
| **Process** | Tiến trình hệ điều hành chạy mã Nginx, có PID và tài nguyên riêng | Nginx khởi động hoặc thay thế các tiến trình | Tồn tại độc lập với từng request; worker có thể phục vụ nhiều connection và request | Không phải request hoặc HTTP/2 stream |

Có hai chiều kết nối phải gọi rõ tên:

- **Downstream/front-end connection**: kết nối **client ↔ Nginx**. Ví dụ: trình duyệt mở TCP/TLS tới cổng 443 của Nginx.
- **Upstream/back-end connection**: kết nối **Nginx ↔ ứng dụng phía sau**. Ví dụ: Nginx mở hoặc tái sử dụng TCP tới `127.0.0.1:8081`. Đây là socket khác, có keep-alive, timeout và giới hạn riêng.

Một reverse proxy vì vậy **không chuyển nguyên một socket TCP xuyên suốt từ trình duyệt đến ứng dụng** khi hoạt động ở tầng HTTP. Nginx nhận request ở phía trước, xử lý định tuyến, rồi tạo trao đổi HTTP tương ứng ở phía sau. Với `proxy_pass` thông thường, **client có thể dùng HTTP/2 trong khi kết nối Nginx → backend dùng HTTP/1.1**.

> Chú ý thuật ngữ: **HTTP/2 stream** là kênh logic thuộc giao thức HTTP/2; **TCP byte stream** là dòng byte của một TCP connection; còn module **`stream` của Nginx** dùng để proxy TCP/UDP ở tầng vận chuyển. Ba chữ “stream” này không chỉ cùng một đối tượng.

## 2. Sơ đồ quan hệ: một connection, nhiều stream, nhiều request, một worker

Ví dụ trình duyệt mở một kết nối HTTPS đã thương lượng HTTP/2. Client gửi hai request gần như đồng thời: một gọi API, một tải tài nguyên tĩnh.

```mermaid
flowchart LR
    C["Trình duyệt"] -->|"1 TCP + TLS connection (HTTP/2)"| W["Nginx worker<br/>PID 2401"]
    W -->|"HTTP/2 stream 1"| R1["Request GET /api/users"]
    W -->|"HTTP/2 stream 3"| R2["Request GET /assets/app.js"]
    R1 -->|"HTTP/1.1 upstream connection"| B["Backend API :8081"]
    R2 -->|"Đọc file / cache"| F["Tài nguyên tĩnh"]
    M["Nginx master<br/>quản lý worker"] -.-> W
```

Trong ví dụ này:

- **1 connection downstream** giữ một TCP socket (với một phiên TLS) ở phía client.
- **2 HTTP/2 streams** là hai kênh logic được ghép kênh (*multiplexed*) trên cùng connection đó.
- **2 HTTP requests** được Nginx xử lý độc lập ở cấp HTTP; mỗi request có thể đi qua `location` khác nhau.
- **1 worker process** sở hữu kết nối downstream và xử lý các sự kiện I/O liên quan; worker này không cần tạo thêm một process cho request thứ hai.
- **1 upstream connection** có thể được mở cho request API; request file tĩnh không bắt buộc có upstream. Nếu nhiều API request đang chờ đáp ứng đồng thời, Nginx có thể cần nhiều upstream connections, tùy giao thức và cấu hình.

Số lượng “1” và “2” ở trên chỉ là **một tình huống minh họa**, không phải tỷ lệ cố định. Một Nginx phục vụ hàng nghìn connection với nhiều worker; trong mỗi connection HTTP/2 lại có thể có nhiều stream và request.

## 3. Connection: socket thực, có thể được tái sử dụng

### 3.1. Với HTTP/1.1

Một client có thể gửi request A, nhận response A, sau đó gửi request B trên **cùng connection HTTP/1.1** nếu hai bên duy trì keep-alive. Vì vậy:

```text
TCP connection C1
    ├─ GET /a → response A hoàn tất
    ├─ GET /b → response B hoàn tất
    └─ GET /c → response C hoàn tất
```

Về mặt giao thức, HTTP/1.1 có pipelining, nhưng nhiều client/proxy thực tế tránh dùng và phản hồi phải giữ đúng thứ tự. Đừng suy diễn rằng một connection HTTP/1.1 có khả năng xử lý nhiều response đồng thời theo cách ghép kênh như HTTP/2.

Khi cần phát nhiều request đồng thời, client HTTP/1.1 thường mở thêm TCP connections. Mỗi kết nối mới tốn tài nguyên socket và có thể cần thêm TLS handshake.

### 3.2. Với HTTP/2

HTTP/2 ghép nhiều trao đổi HTTP vào các **stream có ID riêng** trên cùng một connection TCP. Các frame `HEADERS` và `DATA` của nhiều stream có thể xen kẽ nhau:

```text
TCP/TLS connection C2 (HTTP/2)
    ├─ Stream 1: HEADERS  GET /api/users
    ├─ Stream 3: HEADERS  GET /assets/app.js
    ├─ Stream 3: DATA     response app.js (phần 1)
    ├─ Stream 1: DATA     response users (phần 1)
    ├─ Stream 3: DATA     response app.js (kết thúc)
    └─ Stream 1: DATA     response users (kết thúc)
```

Vì stream 3 và stream 1 có thể cùng hoạt động, response của request gửi sau **có thể hoàn thành trước** response của request gửi trước. ID stream chỉ có ý nghĩa trong **connection HTTP/2 chứa nó**; hai connection khác nhau có thể cùng có “stream 1”.

Mỗi request HTTP thông thường trên HTTP/2 gắn với một stream của trao đổi request/response đó. Với **gRPC**, một HTTP/2 stream thường mang một RPC, nhưng nội dung RPC có thể có **nhiều thông điệp ứng dụng** theo thời gian (client streaming, server streaming hoặc hai chiều). Do đó, **một stream không đồng nghĩa một message gRPC**.

### 3.3. Ghép kênh không loại bỏ mọi loại nghẽn

HTTP/2 cho phép các response không phải đợi nhau theo thứ tự HTTP/1.1, nhưng tất cả stream trên cùng connection vẫn dùng **một luồng byte TCP**. Khi gói TCP thất lạc, việc khôi phục và chuyển byte đúng thứ tự có thể trì hoãn frame của **nhiều stream**: đây là hiện tượng *head-of-line blocking* ở tầng TCP.

HTTP/2 còn có **flow control** ở cấp stream và cấp connection. Một bên gửi phải tuân theo cửa sổ nhận tương ứng. Vì vậy nhiều stream cùng tồn tại **không bảo đảm** mọi request đều được xử lý nhanh hoặc được chia băng thông ngang nhau.

## 4. Request: đơn vị định tuyến và xử lý HTTP

Một request có thể đi qua nhiều bước:

1. Nginx giải mã giao thức và nhận method, URI, headers và body nếu có.
2. Chọn `server` và `location` phù hợp; áp dụng rewrite, access control, authentication, rate limiting hoặc cache theo cấu hình.
3. Phục vụ file tĩnh, trả response ngay, tìm nội dung trong cache, hoặc chuyển tiếp qua `proxy_pass` / `grpc_pass` tới backend.
4. Nhận response, áp dụng các bước xử lý thích hợp, gửi headers/body về client và ghi access log khi request kết thúc.

Request là đơn vị mà các biến như `$request_method`, `$request_uri`, `$status`, `$request_time` và `$request_id` thường dùng để quan sát. **Nhiều request trên cùng connection vẫn có trạng thái xử lý và kết quả riêng**: request A có thể trả 200, request B trả 404; thời gian xử lý và upstream của hai request khác nhau.

Ở bên trong, Nginx còn có cơ chế **subrequest** (ví dụ một số module xác thực hoặc xử lý phụ) và **internal redirect**. Vì vậy không nên tuyên bố rằng một request client lúc nào cũng tương ứng chính xác với một hoạt động xử lý nội bộ hoặc một lần gọi backend. Trong bài này, “request” mặc định chỉ **yêu cầu HTTP từ client** trừ khi nêu rõ request nội bộ.

## 5. Process: master, worker và xử lý theo sự kiện

Nginx thường dùng mô hình **master/worker**:

- **Master process** đọc cấu hình, khởi tạo/quản lý worker, điều phối reload và shutdown. Master không phải tiến trình trực tiếp xử lý từng HTTP request thường ngày.
- **Worker process** chấp nhận kết nối và xử lý mạng, HTTP, proxy, cache… bằng vòng lặp sự kiện và I/O không chặn (*nonblocking I/O*). Mỗi worker có thể quản lý **nhiều socket và request đang hoạt động**; không tạo một process hoặc một thread mới cho mỗi request.
- Một số tác vụ, như I/O file trong cấu hình thích hợp, có thể được giao cho **thread pool** hoặc cơ chế hỗ trợ khác. “Event-driven” mô tả kiến trúc xử lý kết nối chủ đạo, không có nghĩa Nginx tuyệt đối không sử dụng thread ở bất cứ đâu.

Nginx có thể có nhiều worker, ví dụ:

```text
Master PID 2400
  ├─ Worker PID 2401 ── connection C1 ── nhiều request/HTTP/2 streams
  ├─ Worker PID 2402 ── connection C2 ── nhiều request/HTTP/2 streams
  └─ Worker PID 2403 ── connection C3 ── nhiều request/HTTP/2 streams
```

Thông thường, **một downstream TCP connection đang tồn tại do một worker quản lý**; các request/HTTP/2 streams đi qua connection đó được xử lý trong ngữ cảnh của worker ấy. Phân phối **connection mới** qua các worker không hàm ý mỗi request trên cùng connection sẽ tự động chuyển sang worker khác.

Điều này dẫn đến một hệ quả vận hành: dù có nhiều worker, một HTTP/2 connection đơn lẻ với tải lớn vẫn có phần xử lý giao thức phía Nginx tập trung ở worker sở hữu connection. Khối lượng công việc và khả năng mở rộng thực tế còn phụ thuộc CPU, backend, socket khác và các tác vụ I/O.

### Khi reload cấu hình

Trong một lần reload thông thường, master có thể khởi chạy worker mới và cho worker cũ ngừng nhận kết nối mới, hoàn thành công việc đang xử lý rồi thoát. Trong giai đoạn chuyển tiếp, có thể thấy **PID worker cũ và mới** cùng xuất hiện trong log. Đừng coi PID thay đổi là một request đang “nhảy process” giữa chừng.

## 6. Ánh xạ giữa các đơn vị: các tỷ lệ không cố định

| Tình huống | Downstream connection | Request client | HTTP/2 stream | Worker phía Nginx |
| --- | ---: | ---: | ---: | --- |
| Một GET dùng HTTP/1.1 rồi đóng | 1 | 1 | 0 (không dùng HTTP/2) | Thường 1 worker quản lý connection |
| Ba GET tuần tự dùng HTTP/1.1 keep-alive | 1 | 3 | 0 | Cùng worker của connection đó |
| Ba GET đồng thời qua một HTTP/2 connection | 1 | 3 | 3 | Cùng worker của connection đó |
| Hai trình duyệt, mỗi trình duyệt mở một HTTP/2 connection với hai request | 2 | 4 | 4 | Có thể 1 hoặc 2 worker, tùy phân phối connection |
| Ba request HTTP/2 đồng thời, cả ba đều proxy tới backend HTTP/1.1 | 1 | 3 | 3 | 1 worker xử lý downstream; số upstream sockets tùy cấu hình và thời điểm |

Cột worker mô tả **worker sở hữu downstream connection**, không đếm các tiến trình ứng dụng backend. Việc Nginx được cấu hình nhiều worker không buộc mọi worker phải đang nhận tải như nhau.

Cũng cần phân biệt **concurrency** và **throughput**: 100 request đang hoạt động đồng thời là một trạng thái tức thời; 100 request/giây là tốc độ trong một khoảng thời gian. Connection, stream, request đang xử lý và request/giây là **bốn phép đo khác nhau**.

## 7. Dòng xử lý HTTP/2 đi qua reverse proxy

Giả sử client có một kết nối HTTP/2 đến Nginx và gửi hai request: `GET /api/users` và `GET /api/orders`. Phía sau Nginx là hai backend HTTP/1.1 trong upstream pool.

```mermaid
sequenceDiagram
    participant C as Client (HTTP/2)
    participant N as Nginx worker
    participant A as Backend A (HTTP/1.1)
    participant B as Backend B (HTTP/1.1)
    Note over C,N: Một TCP/TLS connection; ALPN thương lượng h2
    C->>N: HEADERS stream 1: GET /api/users
    C->>N: HEADERS stream 3: GET /api/orders
    par Xử lý request /api/users
        N->>A: GET /api/users qua upstream connection U1
        A-->>N: HTTP/1.1 200 + body
    and Xử lý request /api/orders
        N->>B: GET /api/orders qua upstream connection U2
        B-->>N: HTTP/1.1 200 + body
    end
    N-->>C: HEADERS/DATA cho stream 3
    N-->>C: HEADERS/DATA cho stream 1
    Note over C,N: Stream kết thúc; connection có thể tiếp tục sống
```

Hai upstream sockets `U1`, `U2` trong sơ đồ là **một khả năng triển khai** cho hai request đồng thời; thuật toán cân bằng tải, keep-alive, lỗi upstream và trạng thái thực tế có thể khiến chúng chọn cùng hoặc khác máy chủ. Điểm cần nhớ: **multiplexing ở phía client không tự động trở thành multiplexing HTTP/2 ở phía backend**.

Với `proxy_pass` HTTP thông thường, Nginx thường dùng HTTP/1.0 hoặc HTTP/1.1 cho upstream tùy phiên bản/cấu hình; thiết lập rõ `proxy_http_version 1.1` giúp ví dụ sử dụng keep-alive HTTP/1.1. Với dịch vụ **gRPC**, cấu hình `grpc_pass` dùng giao thức phù hợp cho gRPC/HTTP/2. Với **WebSocket cổ điển**, nâng cấp giao thức thường dựa vào HTTP/1.1 `Upgrade` và cần cấu hình chuyển tiếp headers tương ứng. Các đường đi giao thức này cần được xét riêng, không suy ra chỉ từ việc client đang dùng HTTP/2.

## 8. Cấu hình minh họa và ý nghĩa của các giới hạn

Ví dụ dưới đây dành cho Nginx có hỗ trợ chỉ thị `http2 on;` (các bản hiện đại từ 1.25.1). Thay tên miền, chứng chỉ và địa chỉ backend theo môi trường lab trước khi sử dụng. Đường dẫn chứng chỉ chỉ mang tính minh họa.

```nginx
worker_processes auto;

events {
    worker_connections 2048;
}

http {
    log_format conn_trace
        'pid=$pid conn=$connection nreq=$connection_requests '
        'proto=$server_protocol rid=$request_id '
        'method=$request_method uri="$request_uri" status=$status '
        'rt=$request_time upstream="$upstream_addr" '
        'upstream_rt="$upstream_response_time"';

    access_log logs/conn_trace.log conn_trace;

    upstream app_pool {
        server 127.0.0.1:8081;
        server 127.0.0.1:8082;
        keepalive 32;
    }

    server {
        listen 443 ssl;
        http2 on;
        http2_max_concurrent_streams 64;
        server_name nginx-lab.example;

        ssl_certificate     /etc/nginx/certs/nginx-lab.crt;
        ssl_certificate_key /etc/nginx/certs/nginx-lab.key;

        location /health {
            default_type text/plain;
            return 200 "ok\n";
        }

        location /api/ {
            proxy_pass http://app_pool;
            proxy_http_version 1.1;
            proxy_set_header Connection "";
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_set_header X-Request-ID $request_id;
        }
    }
}
```

Các dòng dễ bị hiểu nhầm:

| Chỉ thị / tham số | Giới hạn hoặc hành vi thực sự | Không nên suy luận |
| --- | --- | --- |
| `worker_processes auto` | Để Nginx tự chọn số worker dựa trên môi trường chạy | Mỗi worker chỉ xử lý một request |
| `worker_connections 2048` | Số lượng connection đồng thời tối đa mà **mỗi worker** có thể mở, chịu các giới hạn thực tế khác | Toàn Nginx chỉ nhận 2048 request hoặc 2048 người dùng |
| `http2 on` | Cho phép HTTP/2 trên server được cấu hình phù hợp | Buộc tất cả upstream cũng chuyển sang HTTP/2 |
| `http2_max_concurrent_streams 64` | Giới hạn số **HTTP/2 streams đang hoạt động đồng thời trên một connection** | Toàn server chỉ có 64 request hoặc tối đa 64 request/giây |
| `keepalive 32` trong `upstream` | Giữ cache tối đa 32 **upstream connections nhàn rỗi trên mỗi worker** cho nhóm upstream này | Chỉ cho phép 32 upstream requests đồng thời trên toàn máy |
| `proxy_http_version 1.1` | Chọn HTTP/1.1 ở chặng Nginx → HTTP upstream qua `proxy_pass` | Thay đổi giao thức client → Nginx |
| `proxy_set_header Connection ""` | Tránh gửi header `Connection` tùy chọn không phù hợp cho việc tái sử dụng upstream HTTP/1.1 | Tự động mở thêm HTTP/2 stream ở backend |

Mức trần khả dụng còn chịu ảnh hưởng của **file descriptor limit** (ví dụ `worker_rlimit_nofile` và `ulimit -n`), socket phía upstream, bộ nhớ, timeout và tải backend. Với reverse proxy, một giao dịch có thể giữ cả socket downstream lẫn upstream; vì thế lấy `worker_processes × worker_connections` làm số request đồng thời tối đa là **không chính xác**.

Ở Nginx phiên bản cũ chưa có `http2 on;`, cú pháp cấu hình HTTP/2 thường là `listen 443 ssl http2;`; cần kiểm tra phiên bản và các module đã build trước khi áp dụng. Sau khi chỉnh cấu hình, có thể kiểm tra cú pháp và reload bằng:

```bash
nginx -t
nginx -s reload
```

Việc reload chỉ nên thực hiện khi `nginx -t` hợp lệ và bạn có quyền quản trị phù hợp.

## 9. Quan sát log để phân biệt các đơn vị

Trong `log_format` của ví dụ, các trường có nghĩa:

- `$pid`: PID của worker ghi log.
- `$connection`: số thứ tự của connection trong Nginx; nên ghép với `$pid` khi đối chiếu log, đặc biệt quanh thời điểm reload.
- `$connection_requests`: số request đã được tạo/xử lý tính trên connection theo biến Nginx; có ích để nhận ra việc tái sử dụng connection.
- `$server_protocol`: phiên bản giao thức HTTP ở chặng client → Nginx, ví dụ `HTTP/1.1` hoặc `HTTP/2.0`.
- `$request_id`: định danh request, giúp nối log qua nhiều tầng khi được chuyển tiếp, ví dụ qua `X-Request-ID`.
- `$request_time`, `$upstream_addr`, `$upstream_response_time`: thời gian request, backend được gọi và thời gian phía upstream; với response phục vụ nội bộ, trường upstream có thể là `-`.

Giả sử log minh họa có ba dòng:

```text
pid=2401 conn=27 nreq=1 proto=HTTP/2.0 rid=a1 method=GET uri="/api/users" status=200 rt=0.120 upstream="127.0.0.1:8081" upstream_rt="0.119"
pid=2401 conn=27 nreq=2 proto=HTTP/2.0 rid=b2 method=GET uri="/health" status=200 rt=0.003 upstream="-" upstream_rt="-"
pid=2402 conn=28 nreq=1 proto=HTTP/1.1 rid=c3 method=GET uri="/api/orders" status=200 rt=0.085 upstream="127.0.0.1:8082" upstream_rt="0.084"
```

Từ những dòng này có thể suy ra:

1. Hai request `a1` và `b2` cùng thuộc **connection 27** do **worker 2401** ghi log, dùng **HTTP/2**.
2. Request `b2` được Nginx trả ở `/health`, không gọi upstream; request `a1` có gọi backend `8081`.
3. Request `c3` thuộc **connection 28**, do **worker 2402** ghi log, và ở chặng client dùng **HTTP/1.1**.

**Không thể** suy ra từ các dòng này ID HTTP/2 stream là bao nhiêu hoặc khẳng định hai request ở connection 27 chắc chắn chạy đồng thời. Access log thông thường không mặc định cung cấp một trường **HTTP/2 stream ID** tương đương `$connection`. Muốn quan sát các frame và stream ID, cần công cụ/phân tích giao thức thích hợp (ví dụ client HTTP/2 có chế độ verbose, debug log khi phù hợp hoặc bản bắt gói có khả năng giải mã TLS). Cũng không được mặc định coi thứ tự **dòng log khi request hoàn tất** là thứ tự stream được mở.

### Thử nghiệm ngắn trong lab

Trước tiên bảo đảm server lab có chứng chỉ và upstream chạy, rồi chạy:

```bash
curl -V
curl --http2 -v --resolve nginx-lab.example:443:127.0.0.1 \
  https://nginx-lab.example/health
```

Trong `curl -V`, xác nhận bản curl có tính năng HTTP/2; ở phần verbose của request, kiểm tra TLS/ALPN và giao thức đã thương lượng. Nếu môi trường lab dùng chứng chỉ tự ký chưa được tin cậy, có thể tạm dùng `-k` **chỉ để thử nghiệm**.

Sau đó gửi nhiều request qua **cùng một phiên client có hỗ trợ tái sử dụng hoặc ghép kênh connection** (ví dụ trình duyệt và Developer Tools), rồi đối chiếu `$connection`, `$connection_requests` và `$request_id` trong log. **Chạy nhiều lệnh curl độc lập không chứng minh các request dùng chung một connection**; mỗi tiến trình curl có thể tạo kết nối riêng.

## 10. Lỗi suy luận thường gặp và hướng chẩn đoán

| Hiện tượng | Cách hiểu đúng | Hướng kiểm tra |
| --- | --- | --- |
| Có nhiều request hơn số downstream connections | Keep-alive HTTP/1.1 hoặc multiplexing HTTP/2 có thể tái sử dụng connection | Kiểm tra `$server_protocol`, `$connection`, `$connection_requests` và concurrency |
| Client dùng HTTP/2 nhưng backend ghi HTTP/1.1 | Nginx kết thúc HTTP/2 ở chặng client và tạo chặng HTTP upstream độc lập | Kiểm tra `proxy_pass`, `proxy_http_version` và giao thức backend |
| `worker_connections are not enough` | Worker hết khả năng mở thêm connection; socket upstream cũng tiêu thụ giới hạn | Xem error log, giới hạn file descriptor, kết nối đang mở và cấu hình upstream |
| Số request/giây thấp dù `http2_max_concurrent_streams` cao | Giới hạn stream đồng thời không phải cơ chế bảo đảm throughput | Đo `$request_time`, `$upstream_response_time`, CPU, backend và flow control |
| Nhiều request cùng `$connection` nhưng hoàn tất khác thời điểm | Request trên HTTP/2 có thể xử lý/hoàn tất độc lập; log được ghi khi kết thúc | So sánh request ID, thời điểm và trạng thái backend; không dùng thứ tự log thay stream ID |
| Một worker có CPU cao dù còn worker khác rảnh | Tải trên connection hoặc tác vụ thuộc worker đó có thể không chia đều | Quan sát phân phối connection, CPU theo PID, tác vụ chặn và cấu hình worker |
| Có 502 hoặc 504 ở một vài request | Lỗi/timeout có thể xảy ra riêng ở chặng upstream; không nhất thiết toàn downstream connection hỏng | Đối chiếu request ID, `$upstream_addr`, `$upstream_response_time` và error log |
| HTTP/2 đã bật nhưng client chỉ dùng HTTP/1.1 | Khả năng hỗ trợ client, TLS/ALPN, tầng proxy trước Nginx hoặc cấu hình server có thể khác kỳ vọng | Kiểm tra `curl -V`, kết quả ALPN, `nginx -t` và `$server_protocol` |

Riêng với các bài tối ưu Nginx, nên đo độc lập **số socket đang mở**, **request đang xử lý**, **request/giây**, **độ trễ**, **số worker**, **CPU**, và **upstream connections**. Đổi một cấu hình ở tầng connection không tự động sửa được nút thắt nằm trong backend hoặc database.

## 11. Tự kiểm tra hiểu biết

**Câu 1.** Trình duyệt gửi 20 request trên một HTTP/2 connection. Có bắt buộc phải có 20 TCP connections hoặc 20 worker processes?

**Đáp án:** Không. Đó có thể là **1 downstream TCP connection**, **20 HTTP/2 streams** tương ứng với 20 request, và **1 Nginx worker** quản lý connection ấy. Số upstream connections hoàn toàn là chuyện khác.

**Câu 2.** Hai request có cùng `$pid` nhưng khác `$connection`. Có phải chúng thuộc một HTTP/2 connection?

**Đáp án:** Không. Cùng worker có thể xử lý nhiều TCP connections riêng biệt. Cần xem `$connection` và thông tin giao thức.

**Câu 3.** Hai request có cùng `$connection` và `HTTP/1.1`. Có thể kết luận chúng đồng thời như hai HTTP/2 streams?

**Đáp án:** Không. Chúng có thể là hai request **tuần tự** qua keep-alive HTTP/1.1.

**Câu 4.** Tăng `worker_connections` từ 1024 lên 2048 có làm Nginx xử lý gấp đôi số request/giây?

**Đáp án:** Không nhất thiết. Chỉ tăng một giới hạn connection của worker; CPU, file descriptors, backend, network và độ trễ có thể tiếp tục là nút thắt.

**Câu 5.** Một kết nối HTTP/2 có 10 streams, mỗi stream đang proxy một request đến upstream HTTP/1.1. Phía backend có chắc chỉ thấy 1 TCP connection?

**Đáp án:** Không. Nginx có thể sử dụng nhiều upstream TCP connections cho các trao đổi đang đồng thời; keep-alive upstream chỉ cho phép tái sử dụng connection khi phù hợp.

**Câu 6.** Nếu request A trên stream 1 của HTTP/2 kết thúc, connection TCP có phải đóng theo?

**Đáp án:** Không. Stream có thể đóng trong khi connection vẫn duy trì để phục vụ stream khác hoặc request mới, tùy timeout, lỗi và quyết định của hai đầu.

## 12. Ghi nhớ khi thiết kế và vận hành

Khi đọc kiến trúc Nginx, hãy đặt câu hỏi theo đúng cấp độ:

- **Connection:** socket nào đang nối **hai đầu nào**, ở phía downstream hay upstream, và có được giữ lại?
- **Request:** client đang yêu cầu tài nguyên gì, request được định tuyến/ghi log/đáp ứng như thế nào?
- **HTTP/2 stream:** trong **connection HTTP/2 nào**, trao đổi này có thể chạy song song với những trao đổi nào?
- **Process:** **worker PID nào** đang sở hữu connection và xử lý sự kiện, trong khi master quản lý vòng đời tiến trình ra sao?

Phân biệt được bốn cấp độ này giúp giải thích chính xác lợi ích multiplexing của HTTP/2, mô hình event-driven của Nginx, giới hạn `worker_connections` và lý do một reverse proxy vẫn cần quản lý **kết nối upstream độc lập** dù client đã sử dụng HTTP/2.
