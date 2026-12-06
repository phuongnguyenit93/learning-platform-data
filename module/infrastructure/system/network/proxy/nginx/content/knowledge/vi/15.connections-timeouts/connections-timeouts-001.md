# Phân biệt keep-alive phía client và keep-alive phía upstream

Một Nginx reverse proxy có thể đang duy trì **một kết nối lâu dài với trình duyệt**, nhưng mỗi request lại phải mở **một kết nối TCP mới tới backend**. Tình huống ngược lại cũng xảy ra: client gửi từng request qua các kết nối riêng, còn Nginx vẫn tái sử dụng một kết nối nhàn rỗi đã mở tới backend. Vì thế, dòng `Connection: keep-alive` ở phía client **không chứng minh** rằng Nginx đang giữ kết nối HTTP tới upstream.

Trong Nginx, hai chiều kết nối được quản lý **độc lập**. Directive cùng tên `keepalive_timeout`, `keepalive_requests` hoặc `keepalive_time` có thể xuất hiện ở **hai module và context khác nhau**, với ý nghĩa áp dụng lên hai phía khác nhau. Thêm vào đó, từ **Nginx 1.29.7 (tháng 3/2026)**, hành vi keep-alive mặc định của HTTP proxy tới upstream đã thay đổi; tài liệu và cấu hình cũ cần được đọc trong bối cảnh phiên bản.

Bài thuộc chương **Kết nối và timeout** của module `NETWORK_PROXY_NGINX`. Module thực hành Nginx làm web server và reverse proxy với virtual host, `location`, `upstream`, cân bằng tải, TLS/HTTPS, cùng các chủ đề mở rộng về cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước backend. Bài học tập trung vào **sự khác nhau giữa HTTP keep-alive client↔Nginx và Nginx↔upstream**, đồng thời đưa ra cấu hình, phép đo và bài lab có thể tự kiểm chứng.

Sau khi học, bạn có thể:

- Vẽ đúng **hai nhóm kết nối TCP/TLS** và giải thích vì sao chúng không phải một đường socket xuyên suốt.
- Phân biệt **keep-alive HTTP** với **TCP keepalive probes**, request timeout, response streaming và WebSocket.
- Đọc đúng `keepalive_timeout`/`keepalive_requests`/`keepalive_time` ở context `http/server/location` so với `upstream`.
- Cấu hình pool kết nối nhàn rỗi upstream, hiểu giới hạn **theo worker** và sự khác nhau giữa idle cache với số kết nối đang hoạt động.
- Nhận biết khác biệt giữa Nginx **trước 1.29.7** và **từ 1.29.7** đối với `proxy_http_version` và upstream keepalive mặc định.
- Đọc log `$connection`, `$connection_requests`, `$upstream_addr` và chứng minh bằng lab rằng hai chiều kết nối được tái sử dụng độc lập.
- Chọn timeout theo yêu cầu latency, tài nguyên, reverse proxy nhiều hop, SSE/WebSocket và giới hạn của backend.

## 1. Một request HTTP đi qua Nginx có ít nhất hai chặng kết nối

Giả sử người dùng gọi API:

```text
Browser ──HTTPS──> Nginx reverse proxy ──HTTP──> Backend A
           (1)                              (2)
```

Chặng **(1)** là **client-side connection** của Nginx: client đến Nginx, có thể dùng TLS và HTTP/1.1 hoặc HTTP/2.

Chặng **(2)** là **upstream-side connection**: Nginx chủ động kết nối tới backend bằng giao thức đã cấu hình với `proxy_pass`, có thể HTTP/1.1, HTTP/2 theo hỗ trợ phiên bản, hoặc HTTPS tới backend.

```mermaid
flowchart LR
    C["Client / Browser"] <-->|"Kết nối A<br/>client-side keep-alive"| N["Nginx<br/>reverse proxy"]
    N <-->|"Kết nối B1/B2...<br/>upstream keep-alive"| U["Backend / upstream"]
```

**Kết nối A và B là hai socket khác nhau**, có thể tồn tại và kết thúc ở thời điểm khác nhau. Nginx nhận request, lựa chọn backend, gửi request mới trên một kết nối upstream (có sẵn hoặc mới mở), sau đó gửi response về client.

Điều này tạo ra bốn tình huống độc lập:

| Phía client | Phía upstream | Hành vi |
| --- | --- | --- |
| Giữ kết nối | Giữ kết nối | Request tiếp theo có thể reuse cả hai chặng, nhưng không bắt buộc reuse cùng backend |
| Giữ kết nối | Không giữ | Client vẫn dùng socket cũ; Nginx có thể mở TCP mới tới backend mỗi request |
| Không giữ | Giữ kết nối | Client mở socket mới; Nginx có thể tái sử dụng upstream idle connection từ pool |
| Không giữ | Không giữ | Mỗi request có thể tốn connect/handshake ở cả hai chặng |

Nginx không bắt buộc sử dụng **cùng một socket backend** cho mọi request trên **cùng một socket client**. Nếu upstream có nhiều server và load balancing đang phân phối request, backend được chọn có thể khác nhau dù browser vẫn reuse connection tới Nginx.

### 1.1. “Keep-alive” nghĩa là giữ kết nối sau khi xử lý request

Trong HTTP/1.1, connection persistence cho phép trao đổi nhiều request/response tuần tự trên một kết nối thay vì đóng TCP sau từng response. Nó giúp giảm:

- Chi phí bắt tay TCP và, với kết nối HTTPS, chi phí TLS handshake;
- Độ trễ chờ thiết lập kết nối ở những request liên tiếp;
- Lượng socket mới được tạo và đóng;
- Một phần CPU, scheduler và tài nguyên mạng.

Tuy nhiên, keep-alive **không** có nghĩa “mọi request đều được phục vụ ngay không tốn kết nối mới”. Một kết nối có thể đóng vì idle timeout, giới hạn request, lỗi peer, thay đổi cấu hình, quá tải, shutdown hoặc chính sách ứng dụng.

### 1.2. Không có mối quan hệ một-một giữa client socket và backend socket

Giả sử có hai người dùng C1 và C2:

```mermaid
sequenceDiagram
    participant C1 as Client 1
    participant C2 as Client 2
    participant N as Nginx
    participant B as Backend
    C1->>N: GET /a (socket client X)
    N->>B: GET /a (socket upstream Y)
    B-->>N: 200
    N-->>C1: 200
    Note over N,B: Y trở thành idle trong upstream pool
    C2->>N: GET /b (socket client Z)
    N->>B: GET /b (có thể reuse Y)
    B-->>N: 200
    N-->>C2: 200
```

Client 2 có thể dùng kết nối upstream vốn vừa phục vụ Client 1. Điều kiện là nó rảnh, cùng đích phù hợp, cùng worker/cache có quyền reuse, backend giữ socket mở và Nginx không có cấu hình làm đóng kết nối.

**Không nhầm connection reuse với session affinity**: keep-alive không tự đảm bảo người dùng C1 sẽ gắn với backend A, không duy trì trạng thái đăng nhập và không thay thế cookie, token hoặc kho session chung.

## 2. Ba thuật ngữ “keepalive” cần tách bạch

| Thuật ngữ | Lớp giao thức | Cơ chế | Dùng để làm gì? |
| --- | --- | --- | --- |
| **HTTP client keep-alive** | HTTP/1.1 hoặc mô hình kết nối HTTP tương ứng | Giữ socket client↔Nginx để nhận request tiếp theo | Giảm connect/TLS handshake phía client |
| **HTTP upstream keep-alive** | HTTP proxy / upstream | Giữ socket Nginx↔backend sau khi response xong để reuse | Giảm connect/TLS handshake, giảm socket churn phía backend |
| **TCP keepalive** | TCP của hệ điều hành | Gửi probes khi socket nhàn rỗi theo tùy chọn TCP | Phát hiện kết nối TCP chết sau thời gian, không phải pool HTTP |

Tên giống nhau nhưng các directive khác nhau:

```nginx
# HTTP client-side idle persistence (ngx_http_core_module):
keepalive_timeout 30s;

# HTTP upstream-side idle persistence (ngx_http_upstream_module):
upstream app_pool {
    server 127.0.0.1:9000;
    keepalive 16;
    keepalive_timeout 45s;
}

# TCP socket keepalive outbound (ngx_http_proxy_module):
location / {
    proxy_pass http://app_pool;
    proxy_socket_keepalive on;
}
```

Đừng coi `proxy_socket_keepalive on;` là cách bật upstream HTTP connection pooling. Nó điều chỉnh **SO_KEEPALIVE của socket TCP ra upstream**; socket đó vẫn có thể bị đóng sau response vì HTTP `Connection: close` hoặc chính sách HTTP keepalive.

Tương tự, tham số `listen ... so_keepalive=on` áp dụng TCP keepalive cho **socket đầu vào**; không phải cách đặt idle timeout của HTTP client-side keep-alive.

## 3. Client-side keep-alive: Nginx giữ kết nối từ người dùng

Các directive thường nằm trong context `http`, `server` hoặc `location` và thuộc **ngx_http_core_module**:

```nginx
server {
    listen 8080;
    server_name app.example.test;

    keepalive_timeout 30s;
    keepalive_requests 200;
    keepalive_time 10m;

    location / {
        return 200 "OK\n";
    }
}
```

### 3.1. keepalive_timeout phía client

`keepalive_timeout 30s;` điều chỉnh thời gian **một kết nối client đã nhàn rỗi** được giữ mở để chờ request tiếp theo.

Ví dụ:

```text
t = 0s: client gửi GET /a, Nginx trả 200
t = 1s: response hoàn tất, socket có thể vào trạng thái idle
t = 5s: client gửi GET /b trên cùng socket (nếu còn hợp lệ)
t = 6s: socket lại ở trạng thái idle
t > 36s: nếu không có request mới, idle timeout có thể làm đóng socket
```

Đây là **mốc minh họa**, không phải cam kết hệ điều hành đóng socket đúng từng mili-giây. Client cũng có thể chủ động đóng sớm hơn.

Cú pháp có tham số tùy chọn:

```nginx
keepalive_timeout 30s 25s;
```

- Tham số thứ nhất: idle timeout **Nginx thực thi** với kết nối phía client.
- Tham số thứ hai: giá trị thời gian được công bố qua header `Keep-Alive: timeout=...` trong các trường hợp HTTP/1.x phù hợp.

Hai giá trị có thể khác nhau. Header gợi ý cho client **không thay thế** chính sách timeout thực của Nginx, và không nên giả định mọi trình duyệt đều dùng header đó giống nhau.

`keepalive_timeout 0;` trong HTTP core module vô hiệu việc giữ **kết nối client** nhàn rỗi để tái sử dụng. Nó **không tự tắt upstream keepalive**.

Theo tài liệu ngx_http_core_module hiện hành, mặc định phía client là `keepalive_timeout 75s;`. Nhưng trong production, cần xem cấu hình hiệu lực vì bản phân phối, template hoặc ingress controller có thể đã đặt khác.

### 3.2. keepalive_requests phía client

`keepalive_requests 200;` giới hạn số request có thể phục vụ qua **một connection client** trước khi Nginx đóng nó sau thời điểm phù hợp.

Không nhầm:

- `keepalive_requests 200;` là **200 request trên một kết nối**, không phải 200 request mỗi giây.
- Nó không đồng nghĩa rate limiting; muốn hạn chế tốc độ request theo IP/user, xem `limit_req` hoặc cơ chế quota.
- Một browser có thể mở **nhiều kết nối song song**; tổng số request của browser không bị giới hạn ở 200.
- Kết nối HTTP/2 multiplexing có ngữ nghĩa streams và quản lý vòng đời khác HTTP/1.1; không quy máy móc một request tương đương một socket mới.

Theo tài liệu hiện hành, giá trị mặc định là `1000`; trước Nginx 1.19.10, mặc định là `100`. Mục đích của giới hạn là giải phóng định kỳ bộ nhớ gắn với connection; đặt vô hạn/cực lớn có thể giữ tài nguyên lâu ngoài dự định.

### 3.3. keepalive_time phía client

`keepalive_time 10m;` hạn chế khoảng thời gian một connection có thể tiếp tục được tái sử dụng để xử lý các request kể từ khi kết nối tồn tại.

Nó khác `keepalive_timeout`:

- `keepalive_timeout` xét **thời gian nhàn rỗi giữa các request**.
- `keepalive_time` xét **tuổi phục vụ tích lũy của connection**.
- `keepalive_requests` xét **số request đã xử lý**.

Ba điều kiện này có thể cùng tồn tại; một điều kiện tới ngưỡng có thể khiến connection không được giữ để phục vụ request tiếp theo. Theo tài liệu hiện hành, `keepalive_time` mặc định `1h` và có từ Nginx 1.19.10.

### 3.4. keepalive_min_timeout là tùy chọn riêng của bản mới

Nginx 1.27.4 bổ sung `keepalive_min_timeout` phía client, điều khiển khoảng tối thiểu mà phía server không đóng kết nối keep-alive cho mục đích tái sử dụng hoặc trong graceful shutdown theo cơ chế được tài liệu mô tả.

Đây không phải điều kiện tối thiểu mà client **bắt buộc** phải giữ socket và cũng không thay `keepalive_timeout`. Chỉ dùng nếu bạn hiểu mục tiêu graceful shutdown và đã xác minh phiên bản Nginx hỗ trợ; không cần thêm directive này vào mọi cấu hình.

## 4. Upstream-side keep-alive: Nginx giữ kết nối đến backend

Khi `proxy_pass` chuyển request đến HTTP backend, Nginx có thể tái sử dụng một kết nối backend **đã rảnh** sau request trước. Trong nhóm `upstream`, cơ chế cache kết nối được điều khiển bởi **ngx_http_upstream_module**.

Ví dụ cấu hình tường minh dễ đọc:

```nginx
upstream app_pool {
    server 10.0.1.11:9000;
    server 10.0.1.12:9000;

    # Số kết nối idle upstream có thể giữ trong cache mỗi worker.
    keepalive 16;

    # Giới hạn vòng đời của socket upstream được tái sử dụng.
    keepalive_timeout 45s;
    keepalive_requests 500;
    keepalive_time 10m;
}

server {
    listen 8080;
    server_name app.example.test;

    keepalive_timeout 25s;

    location /api/ {
        proxy_pass http://app_pool;

        # Tường minh và tương thích các bản cũ hơn 1.29.7.
        proxy_http_version 1.1;
        proxy_set_header Connection "";
        proxy_set_header Host app.example.test;
    }
}
```

Lưu ý:

- `keepalive 16;` ở **`upstream`** không phải `keepalive_timeout 25s;` ở **`server`**.
- `keepalive_timeout 45s;` trong `upstream` điều khiển **idle backend socket**; không thay idle timeout client.
- `proxy_set_header Connection "";` khiến Nginx **không gửi header Connection** trong request upstream này; thích hợp với HTTP/1.1 persistent upstream connection khi cần rõ ràng.
- `proxy_http_version 1.1;` khai báo giao thức HTTP/1.1 cho phía Nginx→upstream, khác HTTP version của client→Nginx.
- Backend cũng phải hỗ trợ persistent connection và không chủ động buộc đóng sau response.
- Giá trị `keepalive 16` là ví dụ lab/điều chỉnh, **không phải 16 kết nối tối đa mọi trạng thái tới backend**.

### 4.1. Cache idle connection theo worker, không phải tổng kết nối

Theo tài liệu Nginx:

> Tham số `connections` của `keepalive` giới hạn số **kết nối idle** được giữ trong cache **của mỗi worker process**.

Giả sử:

```text
Nginx: 4 worker
upstream app_pool: keepalive 16
```

Có thể có tối đa khoảng **4 × 16 = 64 kết nối nhàn rỗi** được cache theo nhóm trong điều kiện mô hình đơn giản, nhưng:

- **Các kết nối đang dùng để xử lý request không nằm trong hạn mức idle cache 16.** Tổng kết nối active + idle có thể lớn hơn 64.
- Cache idle là **theo worker**; worker A không tự mượn socket idle đang nằm trong cache riêng của worker B.
- Các upstream group, location, cấu hình `local` và phiên bản Nginx có thể làm cách chia sẻ cache khác nhau.
- Nginx có thể đóng socket idle theo LRU khi vượt dung lượng cache; backend cũng có thể đóng socket sớm hơn.
- Công thức không phải “tổng số kết nối toàn hệ thống”. Phải tính cả các instance Nginx, các backend group, active requests và các chặng proxy khác.

### 4.2. keepalive 16 không giới hạn concurrency của backend ở 16

Một điều dễ gây hiểu sai:

```nginx
upstream app_pool {
    server 127.0.0.1:9000;
    keepalive 16;
}
```

Cấu hình trên **không biến backend thành server chỉ nhận tối đa 16 kết nối đồng thời**. Khi có 300 request đang xử lý đồng thời, Nginx vẫn có thể mở nhiều socket đang hoạt động hơn con số 16, tùy tải và các giới hạn khác.

Nếu muốn kiểm soát kết nối hoạt động, cần xem `max_conns` của upstream server khi phiên bản/bản build hỗ trợ, `limit_conn` ở phía client khi phù hợp, giới hạn ở backend, số worker/FD và chính sách admission/concurrency. Không dùng `keepalive` như một semaphore cho active requests.

### 4.3. Upstream keepalive_timeout, keepalive_requests và keepalive_time

Trong `upstream`:

| Directive | Vai trò tại Nginx→backend | Giá trị mặc định hiện hành theo tài liệu |
| --- | --- | --- |
| `keepalive_timeout 60s;` | Thời gian socket upstream **idle** ở cache được giữ mở | 60 giây |
| `keepalive_requests 1000;` | Số request có thể xử lý trên một socket upstream trước khi đóng | 1000 |
| `keepalive_time 1h;` | Giới hạn tuổi phục vụ tích lũy của socket upstream trước khi ngừng reuse | 1 giờ |
| `keepalive 16;` | Giới hạn **số socket idle cache mỗi worker** theo cấu hình | Tùy phiên bản, xem mục 5 |

Không nên coi `keepalive_timeout 60s;` là deadline backend xử lý một request phải xong trong 60 giây. Một response streaming có thể lâu hơn; nó chịu các timeout đọc/ghi tương ứng khi đang **active**, không phải chỉ idle keepalive timeout.

### 4.4. Backend đóng trước thời hạn cache của Nginx

Giả sử Nginx định giữ socket upstream idle 60 giây, nhưng backend chỉ giữ HTTP keep-alive idle 10 giây. Backend có quyền đóng socket sau 10 giây. Khi Nginx cố reuse, có thể phát hiện socket đã đóng và phải mở kết nối mới hoặc xử lý lỗi theo điều kiện thực tế.

Vì vậy khi thấy reuse không ổn định, phải kiểm tra:

- Idle timeout backend (Node.js/Java/Python/Go/HTTP server).
- Load balancer hoặc firewall trung gian có idle timeout riêng.
- Response HTTP có `Connection: close` hoặc ràng buộc protocol khác không.
- Backend có trả đầy đủ response body để xác định ranh giới response không.
- Socket có đang được xử lý bởi cùng Nginx worker/cache phù hợp không.

Cấu hình timeout giữa các hop cần phối hợp; không có một directive duy nhất bắt mọi tầng phải giữ socket mở.

## 5. Mốc phiên bản: thay đổi mặc định trong Nginx 1.29.7

**Đây là khác biệt rất quan trọng khi đọc bài viết Nginx cũ.**

Theo thông báo của Nginx ngày **24/03/2026**, Nginx **1.29.7** đã chuyển mặc định HTTP proxy sang **HTTP/1.1** và **bật upstream keep-alive**, thay cho hành vi trước đây thường cần cấu hình thủ công.

### 5.1. Trước Nginx 1.29.7

Một cấu hình cổ điển để tái sử dụng kết nối upstream HTTP:

```nginx
upstream legacy_pool {
    server 127.0.0.1:9000;
    keepalive 16;
}

server {
    listen 8080;

    location / {
        proxy_pass http://legacy_pool;
        proxy_http_version 1.1;
        proxy_set_header Connection "";
    }
}
```

Với các bản cũ:

- Giao thức HTTP proxy mặc định trước 1.29.7 là **HTTP/1.0**.
- Không có upstream keepalive cache bật mặc định trong các cấu hình liên quan.
- Người vận hành thường khai `keepalive N;` trong `upstream`, chọn `proxy_http_version 1.1;` và loại `Connection: close` ở request upstream.
- Chỉ thêm `keepalive 16` mà vẫn gửi `Connection: close` có thể khiến backend đóng socket sau mỗi response, không đạt hiệu quả reuse mong muốn.

Đây là lý do bạn thấy nhiều ví dụ cũ luôn đi theo bộ **ba directive**.

### 5.2. Từ Nginx 1.29.7

Theo tài liệu hiện hành:

- Mặc định `proxy_http_version 1.1;`.
- Cache idle upstream keepalive được bật mặc định với giới hạn **32 kết nối mỗi worker** theo upstream module.
- Giá trị mặc định `keepalive 32 local;`, trong đó `local` là tùy chọn mới ở 1.29.7 ảnh hưởng phạm vi chia sẻ cache giữa các location.
- Mẫu cấu hình cổ điển `proxy_http_version 1.1; proxy_set_header Connection "";` thường **không còn cần thêm chỉ để bật keep-alive mặc định**, khi Nginx tự áp hành vi mới và không có override khác gây đóng kết nối.

Bảng tóm tắt:

| Hành vi | Trước 1.29.7 | Từ 1.29.7 |
| --- | --- | --- |
| HTTP version mặc định tới upstream qua `proxy_pass` | 1.0 | 1.1 |
| Cache idle upstream mặc định | Không tự bật theo cách hiện đại | Bật, giới hạn 32/worker |
| Có cần `keepalive N` để bật pool? | Thường có | Không bắt buộc nếu dùng mặc định |
| Có cần bộ `proxy_http_version 1.1` + loại `Connection close` để bật reuse? | Có trong mẫu phổ biến | Thường không cần nếu không bị override |
| Có thể cấu hình tường minh `keepalive N`/timeout? | Có, tùy directive/version | Có |
| Có thể một cấu hình cũ chủ động tắt reuse? | Có | Có; kiểm tra các directive override |

**Tuyệt đối không suy ra “chạy Nginx 1.29.7 nghĩa là mọi request sẽ reuse một socket backend”.** Pool chỉ giữ các socket phù hợp có thể reuse; backend hoặc policy vẫn có thể đóng kết nối, worker chưa có idle socket hoặc request cần một backend khác.

### 5.3. Ý nghĩa của tham số local và keepalive 0

Tài liệu upstream hiện hành mô tả:

```nginx
upstream app_pool {
    server 127.0.0.1:9000;
    keepalive 32 local;
}
```

- `local` (từ 1.29.7) giới hạn việc chia sẻ kết nối keepalive đã cache **giữa các location** theo cơ chế module, ngay cả khi địa chỉ upstream trùng.
- Nếu không có `local`, một socket cached có cùng upstream server address có thể được dùng qua các location theo điều kiện tương ứng.
- `keepalive 0;` trong phiên bản mới hỗ trợ tắt upstream idle connection caching cho nhóm được chỉ định.

Không sao chép `local` hay `keepalive 0` vào bản cũ chưa hỗ trợ mà không chạy `nginx -t`. Dù các location có thể chia sẻ cache trong bản mới, **không được** suy rằng socket là của một người dùng/session cụ thể.

### 5.4. Cách làm an toàn khi có nhiều phiên bản

Trước khi quyết định cần thêm hay bỏ cấu hình thủ công, kiểm tra:

```bash
nginx -v
nginx -V
sudo nginx -t
sudo nginx -T
```

Nếu đang duy trì nhiều cluster/bản phân phối, viết cấu hình tường minh phù hợp phiên bản thấp nhất được hỗ trợ và kiểm thử. Đừng suy đoán theo một bài blog cũ hoặc riêng version của máy development.

## 6. Header Connection là hop-by-hop, không xuyên qua proxy

Trong HTTP/1.1, header `Connection` mô tả chính sách của **kết nối hiện tại**.

Ví dụ request từ browser:

```http
GET /api/items HTTP/1.1
Host: app.example.test
Connection: keep-alive
```

Khi Nginx nhận request, header `Connection` thuộc kết nối **browser→Nginx**. Nginx có quyền tạo request upstream riêng và đặt `Connection` phù hợp với backend.

```nginx
location /api/ {
    proxy_pass http://app_pool;

    proxy_http_version 1.1;
    proxy_set_header Connection "";
}
```

Giá trị `""` làm Nginx **không gửi header đó** tới upstream trong mẫu cấu hình. Với HTTP/1.1, kết nối mặc định có thể persistent trừ khi có tín hiệu đóng hoặc điều kiện khác.

Điều này khác với việc chuyển nguyên:

```nginx
# Không nên làm chỉ để giữ header do client khai:
# proxy_set_header Connection $http_connection;
```

Client có thể gửi `Connection: close` hoặc giá trị hop-by-hop khác. Forward nguyên header của client làm quyền quyết định kết nối backend phụ thuộc dữ liệu từ chặng khác, có thể phá tính đúng đắn của proxy, gây lỗi protocol hoặc làm mất reuse.

### 6.1. HTTP/1.1 mặc định persistent, nhưng backend vẫn có quyền đóng

Khi dùng HTTP/1.1 và framing response rõ ràng (ví dụ có `Content-Length`, chunked transfer encoding hợp lệ hoặc cách biểu diễn body xác định được), backend có thể giữ socket để nhận request tiếp theo.

Nếu backend trả:

```http
HTTP/1.1 200 OK
Content-Length: 2
Connection: close

OK
```

thì socket phía upstream sẽ bị đóng sau response theo ý nghĩa header. `keepalive 16;` tại Nginx không buộc backend bỏ qua ý định đóng đó.

Nếu response cần đọc tới **EOF** để biết body kết thúc, socket thường không thể được tái sử dụng như một HTTP/1.1 response có ranh giới body rõ ràng. Đây cũng là lý do phải kiểm thử ứng dụng/protocol chứ không chỉ cấu hình Nginx.

### 6.2. proxy_set_header có quy tắc kế thừa theo nhóm

Xem cấu hình:

```nginx
http {
    proxy_set_header Host app.example.test;
    proxy_set_header Connection "";

    server {
        listen 8080;

        location /api/ {
            proxy_set_header X-Request-ID $request_id;
            proxy_pass http://app_pool;
        }
    }
}
```

Một `location` đã khai báo `proxy_set_header` mới **không tự kế thừa mọi `proxy_set_header` ở cấp cha**. Vì thế, việc chỉ thêm request ID có thể vô tình làm mất rule `Connection ""` hoặc `Host` mà bạn tưởng luôn có.

Cách thiết kế: đặt đầy đủ bộ proxy headers cần thiết ngay trong location, hoặc dùng một snippet include đã được kiểm soát; kiểm tra cấu hình cuối với `nginx -T` và header backend thực nhận. Trên bản Nginx cũ, lỗi kế thừa này thường là nguyên nhân không có upstream keepalive dù `upstream` đã có `keepalive`.

## 7. Hai keepalive_timeout có tên giống nhau nhưng context khác nhau

So sánh trực tiếp:

```nginx
http {
    # Client ↔ Nginx: ngx_http_core_module.
    keepalive_timeout 25s;

    upstream api_pool {
        server 127.0.0.1:9000;

        # Nginx ↔ upstream: ngx_http_upstream_module.
        keepalive 16;
        keepalive_timeout 50s;
    }

    server {
        listen 8080;
        location / {
            proxy_pass http://api_pool;
        }
    }
}
```

| Hỏi gì? | `keepalive_timeout 25s` ở `http` | `keepalive_timeout 50s` ở `upstream` |
| --- | --- | --- |
| Socket nào? | Browser/client ↔ Nginx | Nginx ↔ backend |
| Kết nối nào được giữ? | Kết nối từ client sau response | Kết nối đến upstream sau response |
| Ai có thể đóng sớm? | Browser, LB/CDN trước Nginx, Nginx | Backend, LB/mesh giữa Nginx-backend, Nginx |
| Có giới hạn active request? | Không | Không |
| Có phải backend response timeout? | Không | Không |
| Thay giá trị 25s có làm upstream dùng 25s? | Không | Không |
| Thay giá trị 50s có ép browser mở lâu 50s? | Không | Không |

Ví dụ logic:

- Client idle sau response 30 giây → Nginx có thể đã đóng **kết nối client** vì giới hạn 25s.
- Backend socket idle 30 giây → có thể vẫn nằm trong **upstream pool** do timeout 50s nếu backend chưa đóng và cache còn chỗ.
- Client mở socket mới gửi request → Nginx vẫn có thể reuse socket backend cũ.

Đây là một ví dụ rõ ràng rằng **client reconnect không đồng nghĩa upstream reconnect**.

## 8. HTTP/2 và HTTP/3 phía client không tự biến upstream thành HTTP/2

Một kết nối HTTP/2 có thể chứa **nhiều stream/request đồng thời**. Browser thường dùng một hoặc một số kết nối TLS lâu dài cho nhiều tài nguyên.

```mermaid
flowchart LR
    C["Browser<br/>1 HTTP/2 connection"] --> N["Nginx"]
    N -->|"HTTP/1.1 upstream socket A"| B1["Backend 1"]
    N -->|"HTTP/1.1 upstream socket B"| B1
    N -->|"HTTP/1.1 upstream socket C"| B2["Backend 2"]
```

Kết nối HTTP/2 phía client và số kết nối HTTP upstream **không có tỷ lệ một-một**:

- Một connection HTTP/2 có thể mang nhiều request đang thực hiện đồng thời.
- Khi upstream sử dụng HTTP/1.1, các request đồng thời thường cần các kết nối active riêng (không suy mỗi stream chia sẻ một HTTP/1.1 socket active).
- Khi backend response xong, các socket phù hợp có thể được đưa vào upstream idle cache.
- Chọn backend còn phụ thuộc `upstream`/load balancing, không dựa vào số stream trên connection client.
- HTTP/3 dùng QUIC, không cùng loại TCP connection phía client; kết luận “một browser có một TCP socket tới Nginx” không đúng trong trường hợp HTTP/3.

Các bản Nginx mới có thể hỗ trợ `proxy_http_version 2` trong những điều kiện/module phù hợp, nhưng **giao thức của chặng upstream là lựa chọn riêng**, không tự kế thừa từ HTTP/2 hoặc HTTP/3 phía client.

### 8.1. Giới hạn stream HTTP/2 không phải upstream keepalive pool

Ví dụ số stream đồng thời trên một connection HTTP/2 có thể chịu ảnh hưởng của cấu hình HTTP/2 và client/server SETTINGS. Đó là điều khiển **concurrency của HTTP/2 streams**, khác với `keepalive 16` là **idle upstream socket cache**.

Không tính:
`1 client HTTP/2 connection = 1 upstream connection`.

Thay vào đó, đo request concurrency, backend active connections, idle connections và tổng số FD của Nginx.

## 9. Keep-alive với TLS, load balancing và nhiều proxy

### 9.1. Phía client là HTTPS, phía upstream có thể là HTTP hoặc HTTPS

```nginx
upstream secured_backends {
    server 10.0.1.11:9443;
    server 10.0.1.12:9443;
    keepalive 16;
}

server {
    listen 443 ssl;
    server_name app.example.test;

    ssl_certificate     /etc/nginx/certs/app-fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/app-privkey.pem;

    keepalive_timeout 25s;

    location / {
        proxy_pass https://secured_backends;

        proxy_http_version 1.1;
        proxy_set_header Connection "";

        # Cần cấu hình TLS upstream phù hợp với PKI backend thật.
        proxy_ssl_server_name on;
        proxy_ssl_name internal-api.example.test;
        proxy_ssl_verify on;
        proxy_ssl_trusted_certificate /etc/nginx/ca/internal-ca.pem;
    }
}
```

Giữ socket Nginx→upstream HTTPS giúp tránh TCP/TLS handshake lặp lại, nhưng **không bỏ nhu cầu xác minh certificate của kết nối upstream khi socket được thiết lập**. Tên `internal-api.example.test`, đường dẫn CA và certificate là ví dụ; cần khớp danh tính TLS của từng backend thật. Việc proxy dùng keepalive không đồng nghĩa kết nối HTTPS end-to-end nếu một chặng khác vẫn là HTTP.

### 9.2. Mỗi hop có bộ timeout và socket riêng

Với topology:

```text
Browser --HTTPS--> CDN --HTTPS/HTTP--> Nginx --HTTP--> Backend
```

có thể có:

- Browser↔CDN keep-alive policy.
- CDN↔Nginx keep-alive policy.
- Nginx↔Backend upstream keep-alive policy.
- Idle timeout của firewall/load balancer ở giữa.
- Timeouts của backend framework.

Nếu browser báo reconnect thường xuyên, chưa chắc Nginx↔backend bị mất keepalive. Nếu backend log hàng nghìn TCP accept mới, chưa chắc browser đang tạo socket mới — có thể CDN↔Nginx ổn nhưng Nginx↔backend thiếu reuse.

**Phân tích từng hop trước khi chỉnh timeout.**

### 9.3. Keepalive không ghim người dùng vào backend

```nginx
upstream app_pool {
    least_conn;
    server 10.0.1.11:9000;
    server 10.0.1.12:9000;
    keepalive 32;
}
```

`least_conn` chọn server theo kết nối hoạt động/trọng số theo phương pháp của nó; keepalive cache chỉ giúp tái sử dụng socket rảnh tới **server đã được chọn phù hợp**. Nó không tự tạo sticky session theo cookie hay IP.

Với API stateful, cần cơ chế session và failover riêng. Thay đổi keepalive pool không sửa được lỗi “user mất đăng nhập vì request sang node khác”.

## 10. Cấu hình đầy đủ: tách client và upstream theo endpoint

Ví dụ triển khai HTTP reverse proxy trong mạng kiểm thử với hai backend:

```nginx
http {
    upstream api_pool {
        least_conn;

        server 10.0.1.11:9000 max_fails=2 fail_timeout=10s;
        server 10.0.1.12:9000 max_fails=2 fail_timeout=10s;

        keepalive 32;
        keepalive_timeout 45s;
        keepalive_requests 1000;
        keepalive_time 30m;
    }

    server {
        listen 8080;
        server_name api.example.test;

        # Chỉ quản lý idle connections từ client.
        keepalive_timeout 25s;
        keepalive_requests 500;
        keepalive_time 10m;

        location /api/ {
            proxy_pass http://api_pool;
            proxy_http_version 1.1;

            # Tránh ép backend đóng sau mỗi response.
            proxy_set_header Connection "";
            proxy_set_header Host api.example.test;
            proxy_set_header X-Request-ID $request_id;

            # Timeouts khi đang thực hiện request upstream.
            proxy_connect_timeout 2s;
            proxy_send_timeout 10s;
            proxy_read_timeout 30s;
        }
    }
}
```

### 10.1. Diễn giải từng lớp

1. `keepalive_timeout 25s` trong `server`: giữ **client socket idle** tối đa theo điều kiện tương ứng.
2. `keepalive_requests 500` và `keepalive_time 10m` trong `server`: giới hạn vòng đời phía client theo số request/tuổi kết nối.
3. `keepalive 32` trong `upstream`: số **idle backend connections** tối đa mỗi worker cho group/cache phù hợp.
4. `keepalive_timeout 45s` trong `upstream`: thời gian idle của backend socket trong cache.
5. `keepalive_requests 1000`/`keepalive_time 30m` trong `upstream`: giới hạn vòng đời socket Nginx↔backend.
6. `proxy_http_version 1.1` và `Connection ""`: chủ động chọn HTTP/1.1 persistent behavior, đặc biệt rõ ràng với bản cũ.
7. `proxy_connect_timeout`/`proxy_send_timeout`/`proxy_read_timeout`: dùng cho **attempt đang active**, không phải idle cache.

Các con số là **ví dụ học tập**, không phải cấu hình tối ưu cho mọi hệ thống. Cần dựa trên SLO, lưu lượng, giới hạn file descriptors, backend idle timeout và tài nguyên Nginx.

### 10.2. Một bảng quyết định nhanh

| Mục tiêu / triệu chứng | Xem gì trước? |
| --- | --- |
| Browser gửi request mới thường mở TCP/TLS connection | Client-side `keepalive_timeout`, browser, CDN/LB trước Nginx |
| Nginx log client connection được reuse nhưng backend log accept liên tục | Upstream `keepalive`, HTTP version, `Connection`, backend idle timeout |
| Có rất nhiều idle backend sockets | Upstream `keepalive N`, số workers/instances, upstream `keepalive_timeout` |
| Tăng `keepalive 1000` nhưng backend vẫn giới hạn 100 active connections | Cache idle không giới hạn active; xem concurrency/admission/backends |
| Backend trả response chậm và Nginx 504 | `proxy_read_timeout`, upstream app latency, retry; không phải idle keepalive timeout |
| Nhiều request HTTP/2 đồng thời mở nhiều backend sockets | Đây có thể là bình thường với upstream HTTP/1.1; đo active streams/requests |
| WebSocket ngắt sau 60 giây im lặng | `proxy_read_timeout`/heartbeat, không phải idle HTTP keepalive thông thường |
| Socket upstream được reuse rồi lỗi vì backend đóng trước | Điều chỉnh tương quan idle timeout, error/retry và kết nối giữa các hop |
| Muốn phát hiện TCP socket chết | TCP `so_keepalive`/`proxy_socket_keepalive`, không nhầm với HTTP idle reuse |

## 11. Timeout khi active khác với timeout khi idle

Một lỗi thường gặp là nghĩ “backend giữ kết nối 45 giây nghĩa là API chạy 50 giây sẽ lỗi”. Điều đó **không đúng nếu 45 giây là upstream keepalive idle timeout**.

Ví dụ:

```nginx
upstream api_pool {
    server 127.0.0.1:9000;
    keepalive 16;
    keepalive_timeout 45s;
}

server {
    listen 8080;

    keepalive_timeout 20s;

    location / {
        proxy_pass http://api_pool;
        proxy_read_timeout 90s;
        send_timeout 30s;
    }
}
```

| Thời điểm | Directive liên quan |
| --- | --- |
| Browser **đã nhận xong** response và Nginx chờ request tiếp | Client `keepalive_timeout 20s` |
| Upstream **đã trả xong** response và Nginx chờ request khác | Upstream `keepalive_timeout 45s` |
| Nginx đang **chờ backend gửi response data** | `proxy_read_timeout 90s`, tính theo khoảng giữa lần đọc liên tiếp |
| Nginx đang **gửi response cho client chậm** | `send_timeout 30s`, tính theo khoảng giữa lần ghi |
| Nginx đang **thiết lập TCP tới backend** | `proxy_connect_timeout` |
| Nginx đang **gửi request body lên backend** | `proxy_send_timeout` |
| Nginx đang chờ **client gửi request headers** | `client_header_timeout` |
| Nginx đang chờ **client gửi request body** | `client_body_timeout` |

**Idle keep-alive timeout bắt đầu có ý nghĩa sau khi connection đã hoàn tất việc xử lý và bước vào trạng thái chờ reuse**, không giới hạn tổng thời gian xử lý active request.

### 11.1. proxy_read_timeout thường không phải total request deadline

`proxy_read_timeout 90s;` đặt khoảng chờ giữa các thao tác đọc dữ liệu upstream. Một stream SSE gửi heartbeat mỗi 20 giây có thể tồn tại lâu hơn 90 giây. Điều đó không vi phạm `proxy_read_timeout` nếu backend liên tục cung cấp dữ liệu phù hợp.

Ngược lại, nếu backend **im lặng** hơn khoảng timeout, Nginx có thể ngắt dù socket TCP chưa bị đóng. Đây là lỗi active read timeout, không phải upstream idle keepalive timeout.

### 11.2. Client-side send_timeout không phải client keepalive_timeout

`send_timeout` điều khiển việc gửi response **khi request đang active**. Một client đọc response cực chậm có thể khiến Nginx timeout gửi, còn một client đã đọc xong response nhưng không gửi request tiếp liên quan tới `keepalive_timeout`.

Đừng tăng keepalive_timeout để chữa client chậm đang nhận một file lớn; hãy xem bandwidth, backpressure, buffering và send_timeout.

### 11.3. Request body và response buffering không phải idle connection pool

`proxy_buffering` điều khiển đọc/giữ **response body** từ upstream; `proxy_request_buffering` điều khiển nhận/giữ **request body** từ client. Chúng không thay thế `keepalive` trong upstream.

Buffering có thể ảnh hưởng thời điểm backend kết thúc response và socket chuyển sang idle, đặc biệt với client chậm; nhưng bản chất **body buffer** và **idle connection cache** là hai cơ chế riêng.

## 12. Lab tự chứa: chứng minh hai chiều keep-alive hoạt động độc lập

Lab này chỉ cần Nginx trên loopback, không cần Node.js/Python. Nó dùng:

- `127.0.0.1:19080`: backend HTTP Nginx giả lập, xuất ID của **socket mà backend thấy**.
- `127.0.0.1:18080`: Nginx phía trước **cho phép client keep-alive** và tái sử dụng upstream.
- `127.0.0.1:18081`: Nginx phía trước **tắt client-side keep-alive** nhưng vẫn có thể tái sử dụng upstream.
- Một upstream group có `keepalive 16`; location `/reuse` gửi `Connection` rỗng để backend được reuse, location `/close-upstream` chủ động gửi `Connection: close` để quan sát đối chứng.

**Điều kiện:** dùng riêng instance Nginx lab hoặc cổng chưa sử dụng, đoạn cấu hình bên dưới nằm trong context `http`; không đặt lab debug trên listener public production. Trong lab có nhiều workers, việc reuse socket upstream **không bảo đảm** ở mỗi request vì cache là per-worker; nếu cần kết quả ổn định, chạy một instance lab chuyên dụng với `worker_processes 1;` ở **cấu hình main context của chính instance lab**, không sửa Nginx production chỉ để thử.

### 12.1. Cấu hình upstream và log

```nginx
# Các khối sau đặt bên trong http {} của Nginx lab.

upstream demo_keepalive {
    server 127.0.0.1:19080;

    keepalive 16;
    keepalive_timeout 45s;
    keepalive_requests 1000;
}

log_format frontend_ka
    'client_socket=$connection client_requests=$connection_requests '
    'request="$request" status=$status '
    'upstream="$upstream_addr" upstream_connect_time="$upstream_connect_time" '
    'request_time=$request_time';

log_format backend_ka
    'backend_socket=$connection backend_requests=$connection_requests '
    'request="$request" peer=$remote_addr status=$status';
```

`$connection` là số thứ tự **connection trong instance Nginx đang log**, còn `$connection_requests` thể hiện số request được phục vụ qua connection đó.

- Trong **frontend access log**, các biến này liên quan tới socket của **client→frontend**.
- Trong **backend access log**, cùng tên biến liên quan tới socket của **frontend→backend**.
- Không so sánh hai số `$connection` ở hai hop như thể chúng phải bằng nhau: ngay cả khi cùng instance Nginx, đó là **hai socket độc lập**.

### 12.2. Backend HTTP trả connection ID

```nginx
server {
    listen 127.0.0.1:19080;
    server_name backend.local;

    keepalive_timeout 60s;
    access_log /var/log/nginx/ka-backend.log backend_ka;

    location / {
        default_type text/plain;

        return 200 "backend_connection=$connection\nbackend_connection_requests=$connection_requests\nrequest_uri=$request_uri\n";
    }
}
```

Nếu Nginx phía trước reuse cùng socket upstream, backend có thể trả:

```text
backend_connection=17
backend_connection_requests=1
request_uri=/reuse?a=1
```

rồi ở request khác:

```text
backend_connection=17
backend_connection_requests=2
request_uri=/reuse?a=2
```

Hai response cùng `backend_connection=17` nhưng `backend_connection_requests` tăng cho thấy backend nhìn thấy **cùng một kết nối HTTP** được dùng cho các request tiếp theo. Con số `17` chỉ là ví dụ: ID thực tế tùy môi trường.

### 12.3. Frontend A: giữ kết nối client và upstream

```nginx
server {
    listen 127.0.0.1:18080;
    server_name ka.example.test;

    keepalive_timeout 30s;
    keepalive_requests 200;
    access_log /var/log/nginx/ka-frontend.log frontend_ka;

    location /reuse {
        proxy_pass http://demo_keepalive;
        proxy_http_version 1.1;
        proxy_set_header Host backend.local;
        proxy_set_header Connection "";
    }

    location /close-upstream {
        proxy_pass http://demo_keepalive;
        proxy_http_version 1.1;
        proxy_set_header Host backend.local;

        # Chỉ để đối chứng: yêu cầu backend đóng sau response.
        proxy_set_header Connection close;
    }
}
```

Đây là ví dụ cố tình cho thấy `Connection close` trong **request upstream** ảnh hưởng chặng **frontend→backend**, không tự nói gì về khả năng giữ socket browser→frontend.

### 12.4. Frontend B: đóng kết nối client nhưng có thể giữ upstream

```nginx
server {
    listen 127.0.0.1:18081;
    server_name ka.example.test;

    # Tắt tái sử dụng idle connection phía client tại listener này.
    keepalive_timeout 0;

    access_log /var/log/nginx/ka-frontend-no-client-ka.log frontend_ka;

    location /reuse {
        proxy_pass http://demo_keepalive;
        proxy_http_version 1.1;
        proxy_set_header Host backend.local;
        proxy_set_header Connection "";
    }
}
```

Dù listener 18081 đóng client connection sau response, upstream group `demo_keepalive` vẫn có thể giữ kết nối backend idle; nó không tự bị tắt bởi `keepalive_timeout 0` ở cấp `server`.

### 12.5. Nạp cấu hình và thử nhiều URL trong một lần curl

Sau khi đảm bảo Nginx lab được cấu hình đúng và chưa trùng port/log path:

```bash
sudo nginx -t
sudo nginx -s reload
```

Thử nhiều request HTTP/1.1 cùng origin trong một tiến trình curl, không thêm `-H 'Connection: close'`:

```bash
curl --http1.1 -v \
  -H 'Host: ka.example.test' \
  'http://127.0.0.1:18080/reuse?a=1' \
  'http://127.0.0.1:18080/reuse?a=2' \
  'http://127.0.0.1:18080/reuse?a=3'
```

Ở output verbose, `curl` có thể báo **tái sử dụng kết nối đến frontend** giữa các URL. Trong frontend access log, kiểm tra:

```text
client_socket=12 client_requests=1 ...
client_socket=12 client_requests=2 ...
client_socket=12 client_requests=3 ...
```

Đây là log **minh họa**. Những con số thực tế có thể khác; điều cần quan sát là **cùng client_socket, counter tăng**.

Backend có thể trả cùng `backend_connection` với `backend_connection_requests` tăng nếu tất cả request tới cùng worker/cache và backend không đóng socket. Nếu không thấy reuse ở từng lần, **không kết luận ngay cấu hình sai**: xem số workers, backend response, location, pool idle và thời điểm request.

### 12.6. Tắt client keepalive không buộc backend reconnect

```bash
curl --http1.1 -v \
  -H 'Host: ka.example.test' \
  'http://127.0.0.1:18081/reuse?a=1' \
  'http://127.0.0.1:18081/reuse?a=2' \
  'http://127.0.0.1:18081/reuse?a=3'
```

Với `keepalive_timeout 0` ở listener 18081, client sẽ cần kết nối mới cho request tiếp theo sau response trong điều kiện phù hợp. Nhưng backend vẫn có thể báo **cùng backend_connection** trên các request, vì upstream cache của worker vẫn đang giữ socket.

Đó là bằng chứng trực tiếp cho mệnh đề:

> **Tắt keep-alive client không đồng nghĩa tắt keep-alive upstream.**

### 12.7. Giữ client nhưng yêu cầu đóng socket backend

```bash
curl --http1.1 -v \
  -H 'Host: ka.example.test' \
  'http://127.0.0.1:18080/close-upstream?a=1' \
  'http://127.0.0.1:18080/close-upstream?a=2' \
  'http://127.0.0.1:18080/close-upstream?a=3'
```

Frontend có thể tiếp tục dùng **một client socket** nếu request/response hoàn tất hợp lệ, nhưng backend được yêu cầu đóng connection sau mỗi response, nên có thể thấy **backend_connection khác nhau**, `backend_connection_requests=1` theo điều kiện bình thường.

Đó là bằng chứng cho mệnh đề:

> **Giữ keep-alive client không bảo đảm giữ keep-alive upstream.**

Lưu ý: trong một instance Nginx có nhiều workers, log từ nhiều workers có thể xen kẽ; để đánh giá, dùng request ID, thời gian và những lần test lặp đủ số lượng.

### 12.8. Thử trực tiếp backend và so với frontend

```bash
curl --http1.1 -v \
  -H 'Host: backend.local' \
  'http://127.0.0.1:19080/test?a=1' \
  'http://127.0.0.1:19080/test?a=2'
```

Thử này cho thấy **backend tự có khả năng keep-alive HTTP** khi client của nó là curl. Nhưng điều đó **không tự chứng minh** frontend Nginx đang reuse backend socket. Phải đo ở cả hai phía mới kết luận.

### 12.9. Bộ ba kiểm chứng cần đồng thời có

| Phép đo | Kết quả có ý nghĩa | Điều không thể tự kết luận |
| --- | --- | --- |
| Frontend `$connection` và `$connection_requests` | Client connection có được reuse không | Không cho biết backend connection được reuse |
| Backend `$connection` và `$connection_requests` | Một socket Nginx→backend có phục vụ nhiều request không | Không cho biết client có dùng HTTP/2 hay reuse socket |
| Frontend `$upstream_connect_time` | Thời gian kết nối upstream trong attempt | Giá trị nhỏ/0 **không đủ** chứng minh reuse nếu thiếu log backend |

## 13. Quan sát ở production: phân biệt client socket và upstream socket

Trong Nginx reverse proxy có thể dùng log:

```nginx
log_format connections_trace
    'request_id="$request_id" '
    'conn=$connection conn_requests=$connection_requests '
    'status=$status method="$request_method" '
    'upstream="$upstream_addr" '
    'upstream_connect="$upstream_connect_time" '
    'upstream_status="$upstream_status" '
    'upstream_response="$upstream_response_time" '
    'request_time=$request_time';

access_log /var/log/nginx/connections-trace.log connections_trace;
```

### 13.1. Cần phân biệt ba loại tín hiệu

**Tín hiệu 1 — Frontend connection reuse:** Nhiều request liên tiếp có cùng `$connection` và `$connection_requests` tăng trong log trên cùng Nginx worker/instance.

**Tín hiệu 2 — Upstream connection reuse:** Backend nhìn thấy một socket từ Nginx phục vụ nhiều request, hoặc hệ thống quan sát connection setup/accept của backend giảm khi workload tương tự. Chỉ nhìn `$upstream_addr` chưa đủ vì **cùng IP:port backend không đồng nghĩa cùng socket**.

**Tín hiệu 3 — Kết quả người dùng:** Latency/TTFB, số TCP/TLS handshakes, CPU, socket open/close, lỗi 502/504. Đây mới là ảnh hưởng vận hành của cấu hình reuse; có reuse nhưng latency không cải thiện đáng kể nếu backend xử lý nghiệp vụ quá chậm.

### 13.2. Một access log thường chưa đủ đo backend socket identity

`$connection` ở log của reverse proxy là **client-side connection id**. Nó **không trực tiếp là ID của upstream socket** đang được Nginx chọn. `$upstream_addr` thể hiện địa chỉ backend đã thử; không phân biệt reuse hay connect mới tới cùng IP.

Cách tốt hơn để chứng minh reuse:

- Log connection ID/remote peer ở **backend HTTP server**, rồi gắn request ID để đối chiếu.
- Kiểm tra số `accept()`/TCP established/new connections trong môi trường quan sát được.
- Đo upstream connect time trước/sau thay đổi, nhưng coi kết quả gần zero là **dấu hiệu phụ**, không phải bằng chứng duy nhất.
- Quan sát socket counts bằng công cụ OS thích hợp trong môi trường lab/quản trị, không đọc cấu hình ngoài phạm vi đang được giao.

### 13.3. Dữ liệu từ nhiều Nginx workers

Nếu nhiều workers nhận traffic:

- Mỗi worker có cache idle riêng theo hành vi module/version.
- Client request mới có thể vào worker khác với request trước.
- Một worker có socket idle đến backend A không đảm bảo worker khác có socket tương tự.
- `keepalive N` nhân với số workers/instances ảnh hưởng số socket nhàn rỗi tổng.
- Log ở nhiều worker có thể xen kẽ và thứ tự không trùng với trình tự client quan sát.

Trong lab định lượng, dùng một worker riêng có thể giảm yếu tố ngẫu nhiên; trong production, **không nên giảm worker chỉ để tăng tỷ lệ reuse** nếu điều đó làm ảnh hưởng throughput.

## 14. Tài nguyên, chi phí và trade-off của upstream keep-alive

### 14.1. Lợi ích

- Giảm số TCP connect tới backend.
- Với HTTPS upstream, giảm số lần TLS handshake.
- Giảm CPU và chi phí xử lý socket mới ở backend.
- Có thể giảm latency/TTFB cho request ngắn có nhiều lần gọi lặp.
- Giúp Nginx tận dụng kết nối đã sẵn sàng khi request tới cùng peer.

### 14.2. Chi phí

- Giữ socket idle chiếm file descriptor ở cả Nginx và backend.
- Giữ state TCP/TLS, bộ nhớ và một số tài nguyên trên từng connection.
- Nhiều worker, nhiều upstream group và nhiều Nginx instance có thể nhân số lượng idle sockets.
- Pool quá lớn làm giảm ngân sách FD dành cho **kết nối active** và request mới.
- Nếu backend hoặc firewall đóng idle socket sớm, reuse có thể không ổn định và cần xử lý lỗi đúng.

### 14.3. Ước tính tài nguyên đơn giản

Giả sử có:

```text
8 Nginx worker / instance
3 instance Nginx
2 upstream groups
keepalive 32 (idle cache mỗi worker cho group trong ví dụ)
```

Ước lượng trần idle sockets theo mô hình đơn giản nếu mỗi group có cache độc lập:

```text
8 × 3 × 2 × 32 = 1.536 idle upstream sockets
```

Đây là **ước lượng minh họa, không phải số đo hay cam kết**. Số thực có thể thấp hơn vì chưa đủ request, socket bị đóng, cache scope/version khác; tổng active + idle còn có thể cao hơn. Nếu có nhiều backend peers, kết nối cached tới các peer thường **chia sẻ quota cache của group/worker**, không mặc nhiên “32 cho mỗi backend” theo cùng một upstream group.

Khi thiết kế capacity, phải tính FD cho **cả hai đầu socket** ở Nginx: client sockets và upstream sockets; cộng thêm file, log và hoạt động của worker. `worker_connections` cũng phản ánh số connections worker có thể mở, không phải số request client tối đa độc lập với upstream sockets.

### 14.4. Khi nào nên giảm cache hoặc timeout?

Cân nhắc giảm `keepalive N` hoặc upstream idle timeout nếu:

- Backend rất nhiều instance/ngắn hạn nhưng QPS tới từng backend thấp.
- Số idle connections gần giới hạn FD, trong khi active requests bị nghẽn.
- Backend có giới hạn connection thấp và nhiều Nginx instances.
- Firewall/load balancer idle timeout ngắn làm socket bị đóng thường xuyên.
- Giảm connection churn không cải thiện latency nhưng giữ socket quá lâu.

Tuy nhiên, đặt quá nhỏ có thể khiến mỗi đợt request phải mở lại TCP/TLS, làm tăng CPU và tail latency. **Không tối ưu dựa trên một con số cố định:** đo churn, latency, active/idle connection counts và chi phí backend.

## 15. Phân biệt WebSocket, SSE và gRPC với HTTP keep-alive

### 15.1. WebSocket là kết nối active kéo dài, không phải idle HTTP keepalive

Khi HTTP/1.1 Upgrade thành công, Nginx chuyển sang tunnel WebSocket. Kết nối này có thể truyền khung dữ liệu nhiều lần và **đang active theo protocol WebSocket**, không phải một HTTP socket idle chờ request tiếp.

```nginx
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

server {
    listen 8080;

    location /ws/ {
        proxy_pass http://127.0.0.1:9001;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;
        proxy_read_timeout 3600s;
    }
}
```

Cấu hình WebSocket có mục tiêu **Upgrade/Connection** riêng. Không thay `proxy_set_header Connection $connection_upgrade;` bằng `Connection ""` một cách máy móc chỉ vì muốn dùng upstream keepalive cho các API thông thường.

Khi WebSocket không có dữ liệu, `proxy_read_timeout` và ping/pong/heartbeat có thể quyết định sống còn; đừng đánh đồng lỗi tunnel timeout với `keepalive_timeout` của socket idle sau HTTP response.

### 15.2. SSE là một HTTP response đang kéo dài

SSE dùng `text/event-stream`. Một SSE response vẫn đang được gửi qua HTTP và có thể tồn tại nhiều phút; trong thời gian đó, upstream connection **đang phục vụ request**, không nằm trong idle keepalive cache.

```nginx
location = /events {
    proxy_pass http://127.0.0.1:9002;
    proxy_http_version 1.1;
    proxy_set_header Connection "";

    proxy_buffering off;
    proxy_read_timeout 90s;
}
```

`proxy_buffering off` giúp chuyển event sớm hơn; nó không phải cách bật upstream keepalive. Sau khi stream kết thúc bình thường, socket có thể được xem xét reuse nếu protocol/hành vi hai bên cho phép. Nếu stream dài kéo dài, cần dự trù **active connections** chứ không chỉ idle cache.

### 15.3. gRPC sử dụng module khác

Với `grpc_pass`, sử dụng HTTP/2 và cơ chế quản lý stream/connection của gRPC/HTTP2. Các directive như `grpc_read_timeout`, `grpc_send_timeout` và cấu hình gRPC module có vai trò tương ứng; không sao chép `proxy_http_version 1.1`/`proxy_set_header Connection ""` của HTTP `proxy_pass` vào gRPC rồi cho rằng đã bật keepalive đúng.

Tương tự, Nginx `stream` (TCP/UDP proxy) có lifecycle/session và timeout riêng; **HTTP upstream keepalive** không phải một directive chung cho mọi giao thức ở mọi context.

## 16. Sự cố thường gặp và hướng chẩn đoán

| Dấu hiệu | Nguyên nhân có thể | Kiểm tra / hướng xử lý |
| --- | --- | --- |
| Browser reuse connection nhưng backend log TCP accept tăng theo request | Upstream HTTP/1.0, `Connection: close`, thiếu idle cache ở bản cũ | Xem version, `proxy_http_version`, `proxy_set_header`, `keepalive` |
| Client mở TCP/TLS mới mỗi request | Client keepalive timeout ngắn, LB/CDN đóng, client chủ động đóng | Kiểm tra frontend log `$connection`/`$connection_requests` và đường trước Nginx |
| Backend socket reuse nhưng frontend luôn reconnect | Client-side timeout bằng 0 hoặc client đóng, upstream cache vẫn có | Đúng cơ chế độc lập; không sửa backend trước khi hiểu triệu chứng |
| `keepalive 16` nhưng backend có 100 connections active | 16 chỉ giới hạn idle cache per worker | Dùng concurrency controls phù hợp, không coi keepalive là max active |
| Có hơn 16 idle sockets toàn bộ cluster | Cache theo worker, nhiều instances/groups | Tính tổng theo worker/instance và phiên bản |
| Backend đóng socket sau 10s dù upstream timeout 60s | Backend/LB có timeout ngắn hơn | Điều chỉnh hai đầu, kiểm tra backend Connection header |
| Thêm `keepalive 32` mà latency không cải thiện | Backend latency chi phối, request tới nhiều peer hoặc socket không được reuse | Đo backend connection identity, TTFB, số handshake |
| Proxy trả 502 sau khi reuse một idle socket | Socket đã bị peer/LB đóng, network issue, retry policy | So sánh backend timeout, error log, keepalive cache, `proxy_next_upstream` |
| `proxy_read_timeout` làm stream ngắt | Backend im lặng quá lâu giữa các lần gửi data | Heartbeat/điều chỉnh read timeout, không tăng idle keepalive |
| `keepalive_timeout 0` ở server nhưng backend vẫn có reuse | Chỉ tắt **client-side** keepalive | Đây là hành vi hợp lệ; kiểm tra upstream riêng |
| `keepalive_timeout 0` trong upstream báo lỗi hoặc tác dụng khác | Version/context khác, nhầm ý nghĩa | Đối chiếu HTTP core vs upstream module và version |
| Nginx mới vẫn thấy `Connection: close` upstream | Cấu hình explicit kế thừa/override hoặc backend đóng | Xem `nginx -T`, location thật, header gửi tới backend |
| Nginx cũ không có reuse dù backend hỗ trợ HTTP/1.1 | Proxy HTTP version mặc định 1.0, chưa khai rule | Thêm cấu hình tường minh tương thích version |
| HTTP/2 client có một socket nhưng nhiều backend sockets | Multiplex streams phía client, HTTP/1.1 phía upstream | Bình thường khi concurrency cao; đo active requests |
| HSTS/TLS phía client ổn nhưng upstream HTTPS connect liên tục | Upstream keepalive thiếu/không reuse, TLS backend timeout | Xem upstream handshake/connection metrics và CA/SNI |
| WebSocket Upgrade lỗi khi đổi `Connection` thành rỗng | Dùng rule keepalive HTTP cho WebSocket | Giữ Upgrade/Connection đúng protocol |
| Giảm keepalive làm CPU cao hơn | TCP/TLS handshake churn | Khôi phục pool phù hợp sau khi đo |
| Mở pool rất lớn làm FD cạn | Cache idle nhiều worker/group + active sockets | Thu nhỏ pool/timeout, tăng capacity có kiểm soát |
| Nginx mới vẫn khác tài liệu cũ | Default đã đổi từ 1.29.7 | Kiểm tra đúng tài liệu/version, không mặc định áp mẫu cũ |

## 17. Các bài tập kiểm tra có lời giải

**Câu 1.** Browser gửi ba request trên một TCP connection tới Nginx. Có chắc Nginx cũng dùng một TCP connection tới backend không?

**Đáp án:** Không. Đây là hai chặng socket độc lập. Nginx có thể mở nhiều backend connections theo peer được chọn, concurrency hoặc chính sách upstream.

**Câu 2.** Client đóng kết nối sau mỗi response. Nginx có thể vẫn reuse socket đến backend giữa hai client khác nhau không?

**Đáp án:** Có, nếu upstream idle connection được cache, cùng worker/cache phù hợp, đích tương ứng và backend không đóng socket.

**Câu 3.** `keepalive_timeout 20s;` trong `server` và `keepalive_timeout 50s;` trong `upstream` có mâu thuẫn không?

**Đáp án:** Không. Chúng điều khiển **hai loại idle connection khác nhau**: client↔Nginx và Nginx↔backend.

**Câu 4.** `keepalive 16;` trong `upstream` có giới hạn số request đang xử lý đồng thời tối đa 16 không?

**Đáp án:** Không. Nó giới hạn số **idle upstream sockets được cache trên mỗi worker** ở phạm vi tương ứng, không phải tổng active connections hay concurrency.

**Câu 5.** Một backend socket đang phục vụ SSE hai phút có bị đóng khi `keepalive_timeout 45s` trong upstream không?

**Đáp án:** Không chỉ vì 45s idle keepalive timeout. Socket đang active phục vụ response; cần xem `proxy_read_timeout`, idle timeout các hop và nhịp dữ liệu.

**Câu 6.** Với Nginx 1.28, tại sao cấu hình `proxy_pass http://app_pool;` đơn giản không mặc định có upstream HTTP/1.1 keepalive như Nginx 1.29.7?

**Đáp án:** Trước 1.29.7 HTTP proxy mặc định 1.0 và upstream idle keepalive không được bật mặc định theo cơ chế mới; thường cần `upstream keepalive`, `proxy_http_version 1.1` và loại `Connection: close`.

**Câu 7.** Từ Nginx 1.29.7, có luôn phải viết `keepalive 32;` chỉ để bật upstream keepalive không?

**Đáp án:** Không. Upstream keepalive đã bật mặc định với cache 32 idle connections per worker theo tài liệu hiện hành; cấu hình explicit vẫn có ích nếu muốn chỉnh pool/timeout hoặc đảm bảo tính tường minh.

**Câu 8.** Backend response có `Connection: close`. Một upstream group có `keepalive 32` có ép backend giữ socket không?

**Đáp án:** Không. Backend có thể chủ động đóng kết nối; HTTP persistent reuse đòi hỏi hai phía và protocol phù hợp.

**Câu 9.** Tại sao `proxy_socket_keepalive on;` không thay `upstream keepalive 16;`?

**Đáp án:** `proxy_socket_keepalive` là TCP SO_KEEPALIVE ở socket outbound, còn `upstream keepalive` quản lý cache kết nối HTTP idle để reuse các request.

**Câu 10.** Client HTTP/2 mở một connection và gửi 20 request đồng thời; Nginx proxy HTTP/1.1 tới backend. Có thể tồn tại nhiều hơn một backend socket active không?

**Đáp án:** Có. HTTP/2 multiplex nhiều stream trên một client connection; các request đồng thời tới upstream HTTP/1.1 thường cần nhiều backend connections.

**Câu 11.** `keepalive_requests 200` tại `server` là rate limit 200 request/giây?

**Đáp án:** Không. Nó giới hạn số request **trên mỗi client keep-alive connection**, không giới hạn request/giây, người dùng hay IP.

**Câu 12.** `proxy_read_timeout 60s` và upstream `keepalive_timeout 45s` khác nhau thế nào?

**Đáp án:** Thứ nhất đo thời gian im lặng giữa các lần đọc response của **request active**; thứ hai đo thời gian **idle** khi socket backend đã rảnh và nằm trong pool.

**Câu 13.** Nginx có bốn workers và `keepalive 16` trong một group. Có chắc cả instance không bao giờ dùng hơn 16 backend sockets không?

**Đáp án:** Không. Có thể có tối đa khoảng 64 idle sockets của group trên bốn worker trong mô hình đơn giản, cộng các sockets active vượt giới hạn cache idle.

**Câu 14.** Sau khi thêm `proxy_set_header X-Request-ID $request_id;` trong location, upstream keepalive trên Nginx cũ bỗng giảm. Cần kiểm tra gì?

**Đáp án:** `proxy_set_header` có quy tắc kế thừa theo nhóm; việc thêm directive ở location có thể làm mất `Connection ""`/`Host` từ context cha. Xem cấu hình đã nạp và header backend thực nhận.

**Câu 15.** Một WebSocket bị ngắt vì 60 giây không có frame. Tăng client-side `keepalive_timeout 300s` có chắc sửa được không?

**Đáp án:** Không. WebSocket sau Upgrade là tunnel active, không phải HTTP connection idle chờ request; cần xem `proxy_read_timeout`, heartbeat và idle timeout các hop.

**Câu 16.** Đo `$upstream_connect_time=0.000` có đủ chứng minh đã reuse backend socket không?

**Đáp án:** Không. Một connect mới trên loopback có thể cũng rất nhanh hoặc bị làm tròn; nên đối chiếu backend connection ID/accept metrics cùng request ID.

## 18. Checklist vận hành hai phía keep-alive

1. **Vẽ từng chặng kết nối:** client/CDN/edge → Nginx → backend; xác định giao thức và idle timeout riêng tại từng hop.
2. **Kiểm tra version Nginx:** trước hay từ 1.29.7; default `proxy_http_version` và upstream keepalive có khác nhau không?
3. **Phân biệt context:** `keepalive_timeout` trong `http/server/location` là phía client; trong `upstream` là phía backend.
4. **Đặt đúng pool:** `keepalive N` kiểm soát idle upstream connections mỗi worker, không phải active concurrency.
5. **Kiểm tra HTTP protocol/headers:** `proxy_http_version 1.1`, `Connection` phù hợp; đừng forward hop-by-hop header từ client một cách mù quáng.
6. **Xem backend và middleboxes:** backend có hỗ trợ persistent connections, idle timeout nào, có gửi `Connection: close` không?
7. **Tính capacity:** active/idle socket counts, worker processes, upstream groups, file descriptors, TLS state và backend connection limit.
8. **Phân biệt idle và active timeouts:** client/upstream keepalive timeout khác `proxy_connect_timeout`, `proxy_read_timeout`, `send_timeout`.
9. **Cân nhắc HTTP/2/3:** số stream client và backend socket không bằng nhau; không suy ra protocol upstream từ client.
10. **Kiểm tra route đặc biệt:** WebSocket Upgrade, SSE, gRPC, HTTP proxy và stream TCP/UDP cần cách xử lý riêng.
11. **Quan sát frontend:** `$connection`/`$connection_requests` để biết socket client có được reuse không.
12. **Quan sát backend:** connection ID/accept count để biết upstream socket có được reuse; đừng chỉ nhìn `$upstream_addr`.
13. **Đo hiệu quả thực tế:** TTFB, CPU, TLS handshake count, connection churn, p95/p99 latency và tỷ lệ 502/504.
14. **Thử điều kiện lỗi:** backend đóng socket sớm, worker reload, client disconnect, nhiều workers, load balancing sang node khác.
15. **Thay đổi có kiểm chứng:** `nginx -t` trước reload, `nginx -T` đối chiếu cấu hình hiệu lực, triển khai từng bước và theo dõi hậu quả.

**Kết luận:** client-side keep-alive giúp **trình duyệt hoặc proxy trước tái sử dụng kết nối vào Nginx**, còn upstream-side keep-alive giúp **Nginx tái sử dụng kết nối đến backend**. Hai cơ chế độc lập về socket, timeout, request count và lifecycle. Cấu hình tốt cần nắm đúng context/module, đặc biệt khác biệt từ Nginx 1.29.7, và đo cả hai đầu. Đừng dùng `keepalive_timeout` để chữa lỗi active response timeout, `keepalive N` để hạn chế active concurrency hay TCP keepalive probes để thay HTTP connection pooling.

## Tài liệu tham khảo

- [Nginx — ngx_http_core_module: keepalive_timeout](https://nginx.org/en/docs/http/ngx_http_core_module.html#keepalive_timeout)
- [Nginx — ngx_http_core_module: keepalive_requests](https://nginx.org/en/docs/http/ngx_http_core_module.html#keepalive_requests)
- [Nginx — ngx_http_core_module: keepalive_time](https://nginx.org/en/docs/http/ngx_http_core_module.html#keepalive_time)
- [Nginx — ngx_http_core_module: keepalive_min_timeout](https://nginx.org/en/docs/http/ngx_http_core_module.html#keepalive_min_timeout)
- [Nginx — ngx_http_upstream_module: keepalive](https://nginx.org/en/docs/http/ngx_http_upstream_module.html#keepalive)
- [Nginx — ngx_http_upstream_module: keepalive_timeout](https://nginx.org/en/docs/http/ngx_http_upstream_module.html#keepalive_timeout)
- [Nginx — ngx_http_upstream_module: keepalive_requests](https://nginx.org/en/docs/http/ngx_http_upstream_module.html#keepalive_requests)
- [Nginx — ngx_http_proxy_module: proxy_http_version](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_http_version)
- [Nginx — ngx_http_proxy_module: proxy_set_header](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_set_header)
- [Nginx — ngx_http_proxy_module: proxy_socket_keepalive](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_socket_keepalive)
- [Nginx — ngx_http_proxy_module: proxy_read_timeout](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_read_timeout)
- [Nginx Community Blog, 24/03/2026 — Keep-alive to upstreams is now default in NGINX 1.29.7](https://blog.nginx.org/blog/keep-alive-to-upstreams-is-now-default-in-nginx-1-29-7)
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112)
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113)
