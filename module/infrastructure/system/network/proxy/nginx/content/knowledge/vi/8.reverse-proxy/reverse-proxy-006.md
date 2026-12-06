# Chọn phiên bản HTTP cho kết nối từ Nginx đến upstream

## 1. Vì sao phải chọn phiên bản HTTP ở phía upstream?

Trong module **NETWORK_PROXY_NGINX**, Nginx thường đứng trước một hoặc nhiều ứng dụng để làm **reverse proxy**: nhận request từ client, chọn virtual host và `location`, sau đó gửi một request khác tới `upstream`. Khi làm việc này, Nginx vừa là **HTTP server đối với client**, vừa là **HTTP client đối với backend**.

Hai kết nối độc lập nên **phiên bản HTTP ở hai phía không bắt buộc giống nhau**. Chẳng hạn, trình duyệt có thể truy cập Nginx qua HTTPS với HTTP/2, nhưng Nginx gửi request đến backend qua HTTP/1.1. Nginx cũng có thể nhận HTTP/1.1 từ client và chuyển tiếp bằng HTTP/1.1; việc lựa chọn không phải là thao tác sao chép nguyên trạng phiên bản từ client.

```mermaid
flowchart LR
  C["Trình duyệt / API client"]
  N["Nginx reverse proxy<br/>server + HTTP client"]
  B["Backend HTTP"]
  C -->|"HTTPS + HTTP/2 (ví dụ)"| N
  N -->|"HTTP/1.1 (ví dụ)"| B
  B -->|"HTTP response"| N
  N -->|"HTTP/2 response"| C
```

Người triển khai cần chọn phiên bản HTTP upstream để bảo đảm **tương thích backend**, **tái sử dụng kết nối**, **streaming request/response** và **nâng cấp giao thức WebSocket** khi cần. Đối với **gRPC**, giao thức phía upstream thường là HTTP/2 và phải dùng cơ chế proxy dành cho gRPC.

Bài thuộc chương **Reverse proxy**. Sau khi học, người đọc có thể:

- Phân biệt giao thức HTTP **client → Nginx** với **Nginx → upstream**.
- Cấu hình `proxy_http_version` phù hợp với backend HTTP truyền thống.
- Hiểu quan hệ giữa HTTP/1.1, `Connection`, `keepalive` và `upstream`.
- Biết lúc nào cần cấu hình WebSocket, gRPC hoặc TLS cho upstream theo cách riêng.
- Dùng backend echo, `curl` và log để xác minh phiên bản thực sự được backend nhận.
- Khoanh vùng lỗi `400`, `426`, `502`, timeout hoặc mất kết nối tái sử dụng do cấu hình giao thức.

## 2. Hai chặng kết nối có thông số riêng

Một request đi qua Nginx có thể được phân tích thành hai chặng:

| Thuộc tính | Client → Nginx | Nginx → upstream |
| --- | --- | --- |
| Vai trò của Nginx | HTTP server | HTTP client / proxy |
| Chọn phiên bản HTTP | Phụ thuộc listener, TLS/ALPN, client và khả năng Nginx | Phụ thuộc module proxy và directive cho upstream |
| HTTP/1.1 | Có thể được Nginx tiếp nhận | Hỗ trợ bằng `proxy_http_version 1.1` với `proxy_pass` |
| HTTP/2 | Nginx có thể tiếp nhận trên listener được cấu hình | Không tự suy ra HTTP/2 ở `proxy_pass` chỉ vì client dùng HTTP/2 |
| HTTP/3 | Có thể được Nginx tiếp nhận nếu bản build, cấu hình và QUIC hỗ trợ | Không đồng nghĩa chặng upstream cũng dùng HTTP/3 |
| TLS | `listen ... ssl`, chứng chỉ Nginx, SNI/ALPN phía client | `proxy_pass https://...` và chính sách xác thực TLS upstream |
| Kết nối giữ sống | Keep-alive của client tới Nginx | Connection pool/keepalive độc lập giữa Nginx và backend |
| Header mang tính chặng | `Connection` và các header hop-by-hop trên chặng này | Nginx tạo/điều chỉnh header phù hợp cho chặng mới |

Ví dụ:

```text
Client                           Nginx                         Backend
  |--- TCP + TLS/ALPN ------------>|                               |
  |--- HTTP/2 GET /api/users ---->|                               |
  |                               |--- TCP đến 10.0.0.5:9000 ---->|
  |                               |--- HTTP/1.1 GET /api/users -->|
  |                               |<-- HTTP/1.1 200 --------------|
  |<-- HTTP/2 200 ----------------|                               |
```

**ALPN** (Application-Layer Protocol Negotiation) trong quá trình bắt tay TLS giúp client và Nginx thương lượng giao thức ứng dụng như `h2` hoặc `http/1.1`. Điều đó **không thương lượng phiên bản HTTP cho backend**. Nginx tạo một kết nối khác tới upstream, có thể không dùng TLS và có chính sách HTTP riêng.

Đổi `listen 443 ssl;`, bật HTTP/2 cho listener hoặc chuyển sang HTTP/3 ở phía client **không đủ** để chuyển `proxy_pass` sang HTTP/2 hay HTTP/3.

## 3. `proxy_http_version`: directive cần hiểu

Với reverse proxy HTTP dùng `ngx_http_proxy_module`, directive chính là:

```nginx
proxy_http_version 1.1;
```

Cú pháp thông dụng của Nginx HTTP proxy module:

```nginx
proxy_http_version 1.0;
proxy_http_version 1.1;
```

Trong cấu hình thực tế, **chọn một giá trị** tại ngữ cảnh thích hợp, không đặt cả hai liên tiếp như một cấu hình hoàn chỉnh.

Directive này thuộc các ngữ cảnh `http`, `server` và `location`. Giá trị có thể được kế thừa hoặc ghi đè ở cấp nhỏ hơn theo quy tắc của module.

**Lưu ý về phiên bản Nginx:** giá trị mặc định của `proxy_http_version` đã thay đổi theo các phiên bản phát hành. Vì vậy không nên học thuộc rằng “Nginx luôn mặc định dùng HTTP/1.0” hoặc “luôn mặc định dùng HTTP/1.1”. Trong bài lab, chúng ta **khai báo tường minh `proxy_http_version 1.1;`** để hành vi chủ đích dễ đọc và có thể kiểm chứng. Khi vận hành hệ thống hiện hữu, hãy xem tài liệu tương ứng **phiên bản thực sự cài đặt** và kiểm tra cấu hình hiệu lực.

Lệnh `nginx -V` hiển thị phiên bản/bản build; `nginx -T` in cấu hình mà Nginx đang đọc. Tuy nhiên, việc một directive **không xuất hiện trong `-T` không cho biết chắc giá trị mặc định**: cần đối chiếu tài liệu của bản build, vì `-T` không in ra mọi mặc định nội bộ.

### HTTP/1.0 và HTTP/1.1 khác gì ở vị trí upstream?

| Khía cạnh | HTTP/1.0 | HTTP/1.1 |
| --- | --- | --- |
| Kết nối tái sử dụng | Không mặc định giữ sống; một số hệ thống có mở rộng keep-alive | Persistent connection được hỗ trợ theo mặc định ở mức giao thức trừ khi yêu cầu đóng |
| Header `Host` | Không bắt buộc theo chuẩn HTTP/1.0 | Bắt buộc đối với request HTTP/1.1 thông thường |
| Truyền body theo chunked | Không hỗ trợ `Transfer-Encoding: chunked` của HTTP/1.1 | Hỗ trợ mã hóa truyền theo chunked |
| Upgrade cho WebSocket kiểu truyền thống | Không phù hợp | HTTP/1.1 `Upgrade` được sử dụng cho cơ chế bắt tay WebSocket phổ biến |
| Multiplex nhiều stream trên một kết nối | Không | Không; HTTP/1.1 không có multiplexing như HTTP/2 |
| Trường hợp dùng | Backend cũ hoặc yêu cầu tương thích đặc biệt | Reverse proxy HTTP hiện đại, giữ kết nối và nâng cấp giao thức khi cần |

**Chọn HTTP/1.1 không biến backend thành HTTP/2**. HTTP/1.1 vẫn gửi request/response theo ngữ nghĩa HTTP/1.x; việc dùng nhiều kết nối hay giữ kết nối chờ request kế tiếp là một quyết định riêng.

## 4. Cấu hình reverse proxy HTTP/1.1 cơ bản

Giả định backend ứng dụng chạy HTTP trên `127.0.0.1:9000`. Nginx nhận request ở cổng 8080:

```nginx
server {
    listen 8080;
    server_name api.example.test;

    location /api/ {
        proxy_pass http://127.0.0.1:9000;
        proxy_http_version 1.1;

        proxy_set_header Host              $host;
        proxy_set_header X-Real-IP         $remote_addr;
        proxy_set_header X-Forwarded-For   $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

Đọc cấu hình:

- `listen 8080`: Nginx nhận kết nối từ client trên cổng 8080, không quyết định cổng của backend.
- `proxy_pass http://127.0.0.1:9000`: gửi request đến backend bằng **HTTP không có TLS** trên cổng 9000.
- `proxy_http_version 1.1`: request mà Nginx tạo ra ở **chặng upstream** dùng HTTP/1.1.
- `Host $host`: truyền tên host mà Nginx đã xác định từ request phía client; có thể cần thiết để backend chọn virtual host.
- `X-Forwarded-For` và `X-Forwarded-Proto`: truyền thông tin ngữ cảnh client/giao thức khi backend được thiết kế tin các header từ reverse proxy.

Với `proxy_pass` **không có phần URI** ở cuối, request `/api/users` thông thường được chuyển đến backend với đường dẫn `/api/users`. Nếu thay bằng `proxy_pass http://127.0.0.1:9000/;` trong prefix `location /api/`, Nginx thường thay prefix `/api/` bằng `/`, khiến backend nhận `/users`. **Quy tắc đổi đường dẫn là vấn đề khác với phiên bản HTTP**, dù cả hai đều nằm trong cấu hình proxy.

Ví dụ dùng HTTP trên loopback để học. Với hệ thống public, thường cần thêm HTTPS ở client, firewall và các chính sách kiểm soát truy cập; việc Nginx sử dụng HTTP/1.1 tới backend không nói lên độ an toàn của chặng mạng đó.

## 5. Khi nào có thể chọn HTTP/1.0?

Có những hệ thống kế thừa chỉ chấp nhận HTTP/1.0 hoặc một proxy/backend cũ có hành vi đặc biệt. Khi đã xác định bằng thử nghiệm thực tế, có thể cấu hình:

```nginx
location /legacy/ {
    proxy_pass http://127.0.0.1:9100;
    proxy_http_version 1.0;
    proxy_set_header Connection close;
}
```

Những điểm cần hiểu:

1. `proxy_http_version 1.0` yêu cầu Nginx tạo request HTTP/1.0 tới backend. Không phải cứ client gửi HTTP/2 thì upstream được “nâng cấp” lên một phiên bản khác.
2. Kết nối HTTP/1.0 thường **không giữ sống mặc định**, vì vậy việc thiết lập lại kết nối có thể tăng overhead TCP và TLS nếu có.
3. HTTP/1.0 không sử dụng chunked transfer encoding theo HTTP/1.1. Với request body gửi theo chunked ở đầu vào, cần lưu ý việc Nginx đệm/đọc body trước khi gửi tới backend trong một số cấu hình.
4. Backend cũ có thể yêu cầu cấu hình header `Host` riêng; nên kiểm tra hành vi chứ không cho rằng mọi backend HTTP/1.0 đều xử lý virtual host như HTTP/1.1.

Chọn 1.0 **vì tương thích đã được kiểm chứng**, không phải vì tưởng rằng nó giảm băng thông trong mọi trường hợp. Trong hệ thống thông thường, HTTP/1.1 là lựa chọn nên ưu tiên khi backend hỗ trợ đầy đủ.

## 6. HTTP/1.1 và upstream keepalive: hai cấu hình phối hợp

Khi client gửi nhiều request đến Nginx, một upstream connection có thể được giữ lại để phục vụ request khác. Điều này tránh chi phí tạo socket và bắt tay kết nối liên tục.

Tuy nhiên, chỉ thêm `proxy_http_version 1.1;` **không đủ để bảo đảm connection pooling**. Cần xem cả header `Connection`, cấu hình `upstream`, hành vi backend và giới hạn kết nối.

Ví dụ chủ động bật connection pool:

```nginx
# Đặt trong context http.
upstream api_pool {
    server 127.0.0.1:9000;
    server 127.0.0.1:9001;

    # Lưu tối đa số kết nối upstream nhàn rỗi cho mỗi worker.
    keepalive 32;
}

server {
    listen 8080;
    server_name api.example.test;

    location /api/ {
        proxy_pass http://api_pool;

        proxy_http_version 1.1;

        # Không tự gửi "Connection: close" tới upstream.
        proxy_set_header Connection "";

        proxy_set_header Host              $host;
        proxy_set_header X-Real-IP         $remote_addr;
        proxy_set_header X-Forwarded-For   $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        proxy_connect_timeout 5s;
        proxy_read_timeout 60s;
    }
}
```

**Cơ chế tổng quát:**

```mermaid
sequenceDiagram
    participant C as Client
    participant N as Nginx worker
    participant B as HTTP/1.1 backend
    C->>N: Request A
    N->>B: Kết nối TCP + HTTP/1.1 request A
    B-->>N: HTTP/1.1 response A
    N-->>C: Response A
    Note over N,B: Kết nối upstream có thể được giữ nhàn rỗi
    C->>N: Request B
    N->>B: HTTP/1.1 request B trên kết nối còn dùng được
    B-->>N: HTTP/1.1 response B
    N-->>C: Response B
```

`keepalive 32` trong `upstream` là **số kết nối nhàn rỗi tối đa được cache trên mỗi worker**, không phải ngưỡng cho phép tối đa 32 request/giây và cũng **không phải giới hạn tổng số kết nối đang hoạt động**. Giới hạn kết nối thực tế còn phụ thuộc `worker_connections`, giới hạn file descriptor và backend.

`proxy_set_header Connection "";` yêu cầu Nginx không gửi header `Connection` với giá trị mặc định đã bị gán trong nhiều cấu hình proxy. Để duy trì keepalive HTTP/1.1, việc không gửi `Connection: close` là một bước quan trọng, cùng với backend cho phép giữ kết nối.

**Mặc định connection pooling/keepalive có thể khác giữa các bản Nginx.** Ví dụ dùng `keepalive 32` và `proxy_set_header Connection "";` để thể hiện ý định, nhưng vẫn phải kiểm thử sau khi triển khai.

### Những điều keepalive không bảo đảm

- Backend có quyền chủ động đóng kết nối sau response hoặc sau một thời gian idle.
- Khi các worker khác nhau được chọn, pool là tài nguyên theo worker; một request không nhất thiết tái sử dụng kết nối mà worker khác đã mở.
- Khi backend hoặc thiết bị mạng đóng một kết nối nhàn rỗi, Nginx phải phát hiện và tạo kết nối khác; đôi khi có thể phát sinh lỗi khi đóng đúng thời điểm.
- Tái sử dụng kết nối giảm overhead thiết lập kết nối, **không đảm bảo** backend xử lý request nhanh hơn khi CPU/DB đã quá tải.
- Nếu Nginx nằm trước ứng dụng có HTTP/1.1 keepalive timeout rất ngắn, nên điều chỉnh các giới hạn có liên quan sau khi đo thực tế.

### `keepalive_timeout` không phải lúc nào cũng cùng một loại

```nginx
server {
    keepalive_timeout 65s;
}
```

Directive `keepalive_timeout` ở ngữ cảnh `http`/`server`/`location` điều khiển thời gian giữ kết nối **với client**. Trong `upstream`, các directive keepalive có ngữ cảnh và mục đích riêng. Đừng thấy chữ “keepalive” rồi mặc định nó cùng điều khiển một socket.

`proxy_socket_keepalive on;`, nếu sử dụng, liên quan đến **TCP keepalive ở cấp socket**, cũng không tương đương cơ chế tái sử dụng HTTP/1.1 connection của `upstream keepalive`.

## 7. Header `Connection` và `Upgrade` là header theo từng chặng

HTTP có các **hop-by-hop headers**, chỉ có ý nghĩa trên một kết nối cụ thể. Nginx khi làm proxy phải quản lý chúng cho chặng client và chặng upstream riêng.

`Connection`, `Keep-Alive` và `Upgrade` không nên được coi là header đầu cuối truyền nguyên xi qua mọi proxy. Đặc biệt:

- Một client có thể gửi `Connection: keep-alive` hoặc `Connection: Upgrade` trên chặng client → Nginx.
- Nginx có thể phải tạo lại hoặc bỏ header `Connection` ở chặng Nginx → backend, tùy cơ chế cần dùng.
- Header `Host` là thông tin virtual host ở HTTP/1.1; nó khác header hop-by-hop `Connection` và có thể được Nginx gán theo chính sách proxy.
- Nếu toàn hệ thống có nhiều reverse proxy, mỗi chặng có thể chọn thời lượng idle và cách xử lý `Connection` khác nhau.

Do vậy, với API HTTP thông thường nên đặt header `Connection` cho keepalive theo chủ đích; với WebSocket phải chuyển sang bộ header **Upgrade** phù hợp. Không nên sao chép mù quáng `proxy_set_header Connection "upgrade";` cho tất cả request HTTP/1.1.

## 8. HTTP/1.1 là điều kiện quan trọng cho WebSocket kiểu Upgrade

WebSocket truyền thống bắt đầu bằng một request HTTP/1.1 chứa header `Upgrade: websocket` và `Connection: Upgrade`. Sau khi backend chấp nhận bằng `101 Switching Protocols`, kết nối chuyển sang giao thức WebSocket.

Vì `Upgrade`/`Connection` là hop-by-hop headers, Nginx phải được cấu hình để **chuyển thông tin nâng cấp tới upstream** khi proxy WebSocket.

Ví dụ `map` và location riêng:

```nginx
# Context http (ngoài server):
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

upstream ws_backend {
    server 127.0.0.1:9010;
}

server {
    listen 8080;
    server_name app.example.test;

    location /ws/ {
        proxy_pass http://ws_backend;

        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;

        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        proxy_read_timeout 1h;
    }
}
```

Khi client gửi yêu cầu Upgrade hợp lệ, `$http_upgrade` thường nhận giá trị `websocket`, `$connection_upgrade` trở thành `upgrade` và Nginx có thể thực hiện tunnel sau response `101` của upstream.

**Điểm khác biệt với API HTTP thông thường:** ở nhánh WebSocket, ta muốn chuyển `Connection: upgrade` cho handshake, trong khi ở nhánh HTTP keepalive thông thường ta thường bỏ `Connection: close` để backend có thể tái sử dụng kết nối.

`proxy_read_timeout 1h` cho phép khoảng chờ dài hơn giữa các thao tác đọc từ upstream, hữu ích cho kết nối WebSocket ít dữ liệu; đây **không phải cam kết** kết nối WebSocket sẽ sống ít nhất một giờ. Nếu application không gửi ping/pong hoặc mạng trung gian có idle timeout ngắn, kết nối vẫn có thể đóng trước.

Sau khi nâng cấp, một kết nối WebSocket dùng để truyền dữ liệu phiên; nó không trở thành một kết nối idle trong pool HTTP có thể tự do dùng cho request khác.

**Chú ý về HTTP/2:** WebSocket trên HTTP/2 có cơ chế riêng (extended CONNECT), không đồng nhất với HTTP/1.1 Upgrade. Cấu hình ở đây dành cho đường nâng cấp WebSocket HTTP/1.1 thông dụng; kiểm tra khả năng hỗ trợ của client, Nginx và các lớp proxy khác nếu hệ thống yêu cầu WebSocket qua HTTP/2.

## 9. gRPC dùng HTTP/2: không dùng `proxy_http_version 1.1` để “nâng cấp”

gRPC thông thường sử dụng HTTP/2 để vận chuyển request/response, metadata và stream. Khi Nginx proxy gRPC, cần sử dụng module/directive **`grpc_pass`**, không áp dụng mẫu `proxy_pass` HTTP/1.1 rồi nghĩ rằng nó đã hỗ trợ gRPC.

Ví dụ giản lược cho upstream gRPC ở `127.0.0.1:50051`:

```nginx
server {
    # Phần listen và HTTP/2 phía client cần cấu hình
    # phù hợp với phiên bản Nginx, TLS và hạ tầng.
    listen 443 ssl;
    server_name grpc.example.test;

    ssl_certificate     /etc/nginx/tls/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/privkey.pem;

    # Ví dụ trên các bản có directive "http2 on;"
    http2 on;

    location /acme.EchoService/ {
        grpc_pass grpc://127.0.0.1:50051;
        grpc_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        grpc_read_timeout 60s;
    }
}
```

Cấu hình chỉ minh họa đường đi, giả định chứng chỉ tồn tại và bản Nginx dùng cú pháp `http2 on;`. Các bản Nginx cũ có cú pháp bật HTTP/2 khác nhau; cần đối chiếu tài liệu theo bản đang cài trước khi áp dụng.

Với `grpc://`, Nginx kết nối upstream gRPC theo cơ chế gRPC trên HTTP/2 không mã hóa (h2c phù hợp với module). Nếu gRPC upstream yêu cầu TLS, sử dụng `grpcs://` và thiết lập xác thực chứng chỉ upstream phù hợp.

| Bài toán | Directive chính | Giao thức phía upstream |
| --- | --- | --- |
| REST/HTTP API thông thường | `proxy_pass` + `proxy_http_version 1.1` | HTTP/1.1 |
| Backend HTTP/1.0 kế thừa | `proxy_pass` + `proxy_http_version 1.0` | HTTP/1.0 |
| WebSocket truyền thống | `proxy_pass`, `proxy_http_version 1.1`, Upgrade/Connection | HTTP/1.1 handshake rồi tunnel |
| gRPC | `grpc_pass` | HTTP/2 theo giao thức gRPC |
| FastCGI, uwsgi, SCGI | `fastcgi_pass`, `uwsgi_pass`, `scgi_pass` | Giao thức ứng dụng riêng, không phải tùy chọn HTTP/1.0/1.1 của `proxy_http_version` |

**Kết luận kỹ thuật:** việc phía client dùng HTTP/2 không khiến `proxy_pass` tự chuyển sang HTTP/2. Đừng dùng `proxy_http_version 2.0;` như một phương án chung khi tài liệu phiên bản Nginx đang dùng không hỗ trợ giá trị đó. Với gRPC, dùng chức năng gRPC proxy được cung cấp; với những backend có yêu cầu HTTP/2 upstream khác, phải xác minh khả năng hỗ trợ của module và phiên bản triển khai.

## 10. Giao thức HTTP và TLS đến upstream là hai trục độc lập

Một nhầm lẫn khác là cho rằng `proxy_http_version 1.1;` làm kết nối an toàn hơn, hoặc `https://` tự quyết định Nginx phải dùng HTTP/2 upstream.

Thực tế có **hai lựa chọn riêng**:

1. **HTTP protocol version**: 1.0 hay 1.1 đối với `proxy_http_version`.
2. **Transport security**: `http://` (không có TLS) hay `https://` (có TLS), cùng chính sách xác thực chứng chỉ.

Ví dụ backend HTTPS trên cổng 8443:

```nginx
location /api/ {
    proxy_pass https://backend.internal.example:8443;
    proxy_http_version 1.1;

    proxy_set_header Connection "";
    proxy_set_header Host $host;

    # SNI và xác minh TLS phía upstream.
    proxy_ssl_server_name on;
    proxy_ssl_name backend.internal.example;
    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/pki/internal-ca.pem;
}
```

Cấu hình này có ý nghĩa **HTTP/1.1 qua TLS** từ Nginx đến backend. Nó không nói upstream sử dụng HTTP/2.

Trong ví dụ, giả định:

- Tên `backend.internal.example` được phân giải được từ máy Nginx.
- Backend có certificate hợp lệ cho `backend.internal.example`.
- File `/etc/nginx/pki/internal-ca.pem` chứa CA phù hợp và Nginx có thể đọc.
- Nginx được phép kết nối tới cổng 8443 và backend hỗ trợ HTTP/1.1.

**SNI và header Host không phải một thứ.** `proxy_ssl_name` quyết định tên dùng khi xác minh cert/SNI theo cấu hình TLS tới upstream; `proxy_set_header Host $host` quyết định host mà backend HTTP nhận. Một backend có thể dùng hostname nội bộ cho TLS nhưng xử lý virtual host HTTP theo tên miền công khai; cần cấu hình hai phần có chủ đích.

Không nên tắt xác minh TLS upstream (`proxy_ssl_verify off;`) chỉ để che lỗi chứng chỉ. Nếu backend dùng CA nội bộ, cần cấu hình trust store hoặc certificate thích hợp.

## 11. Streaming request/response: HTTP/1.1 tác động gì?

Trong ứng dụng upload lớn, server-sent events (SSE) hoặc response phát từng phần, Nginx có thể đệm body để tối ưu hoạt động. Việc buffering là **chính sách riêng** với phiên bản HTTP, nhưng một số tổ hợp có quan hệ kỹ thuật.

### Request body buffering

```nginx
location /upload/ {
    proxy_pass http://127.0.0.1:9000;
    proxy_http_version 1.1;

    proxy_request_buffering off;
    proxy_read_timeout 60s;
}
```

`proxy_request_buffering off;` yêu cầu Nginx gửi request body đến backend khi nhận được, thay vì luôn chờ thu đủ body trước. Khi client gửi request body bằng HTTP/1.1 **chunked transfer encoding**, Nginx có thể vẫn phải buffer nếu upstream proxy đang dùng HTTP/1.0; việc bật HTTP/1.1 ở phía upstream là điều kiện quan trọng để tránh hành vi buffering bắt buộc trong trường hợp này.

Dù vậy, **`proxy_request_buffering off` không bảo đảm độ trễ bằng 0**: còn phụ thuộc TCP, kernel buffering, upstream, các proxy trung gian và đặc điểm request. Nếu Nginx đã bắt đầu gửi request body sang một upstream, khả năng thử lại sang backend khác sau lỗi cũng bị hạn chế; cần tính đến trong thiết kế retry/cân bằng tải.

### Response buffering

```nginx
location /events/ {
    proxy_pass http://127.0.0.1:9000;
    proxy_http_version 1.1;

    proxy_buffering off;
    proxy_read_timeout 1h;
}
```

`proxy_buffering off;` giúp Nginx chuyển response tới client khi nhận dữ liệu từ backend, phù hợp với SSE/streaming theo ứng dụng. Đây là lựa chọn **buffering**, không phải directive chuyển từ HTTP/1.1 lên HTTP/2.

Bên cạnh đó, `proxy_read_timeout` thường đo **thời gian chờ giữa các lần đọc từ upstream**, không phải giới hạn tổng thời lượng response. Một stream có thể tồn tại lâu hơn giá trị timeout nếu vẫn có hoạt động dữ liệu đều đặn.

### HTTP/1.1 không tự động có multiplexing

Giữ kết nối HTTP/1.1 khác với **HTTP/2 multiplexing**:

- HTTP/1.1 có thể tái sử dụng một kết nối cho nhiều request **theo thời gian**.
- HTTP/2 có thể vận chuyển nhiều stream đồng thời trên một kết nối với cơ chế riêng.
- Bật `upstream keepalive` trên HTTP/1.1 **không mang lại cơ chế multiplex nhiều stream HTTP/2**.

Vì vậy cần đo latency và khả năng xử lý backend, thay vì suy diễn “keepalive bằng HTTP/2”.

## 12. Thực hành: xác minh phiên bản thực sự đến backend

Cách đáng tin cậy nhất để xác nhận HTTP version của chặng upstream là **quan sát tại backend**. Chỉ chạy `curl --http1.0` hoặc `curl --http2` tới **Nginx** cho biết phiên bản ở chặng client → Nginx; nó **không trực tiếp chứng minh** upstream đang nhận giao thức nào.

Ta có thể dùng một backend nhỏ bằng Node.js (nếu môi trường có Node.js) để trả về `req.httpVersion`. Đây là backend thử nghiệm; không dùng nguyên trạng làm dịch vụ production.

### Bước 1 — Khởi động backend echo

Tạo file `echo-backend.js` trong thư mục lab riêng của người học:

```javascript
const http = require("node:http");

const server = http.createServer((req, res) => {
  const result = {
    httpVersion: req.httpVersion,
    method: req.method,
    url: req.url,
    host: req.headers.host,
    connection: req.headers.connection ?? null,
    remotePort: req.socket.remotePort
  };

  console.log("upstream request:", result);
  res.setHeader("Content-Type", "application/json; charset=utf-8");
  res.end(JSON.stringify(result));
});

server.listen(9000, "127.0.0.1", () => {
  console.log("Echo backend listening on 127.0.0.1:9000");
});
```

Chạy ở một terminal:

```bash
node echo-backend.js
```

`req.httpVersion` là phiên bản HTTP Node.js thực sự **nhận từ Nginx**. `req.socket.remotePort` là cổng TCP nguồn trên kết nối upstream; nếu nhiều request dùng cùng một kết nối, giá trị này có thể được lặp lại, dù **chỉ số cổng trùng nhau không phải bằng chứng tuyệt đối** nếu socket khác được tạo lại và hệ điều hành tái sử dụng cổng.

### Bước 2 — Cấu hình Nginx trỏ đến backend

Ví dụ một server ở ngữ cảnh `http`:

```nginx
server {
    listen 8080;
    server_name proxy-lab.example.test;

    location /test/ {
        proxy_pass http://127.0.0.1:9000;
        proxy_http_version 1.1;

        proxy_set_header Connection "";
        proxy_set_header Host $host;
    }
}
```

Chọn file cấu hình đúng với cách cài Nginx của môi trường. Nếu file site đã được include trong `http` của `nginx.conf`, chỉ đặt khối `server`; đừng thêm một `http { ... }` lồng không hợp lệ.

Kiểm tra trước khi reload:

```bash
sudo nginx -t
sudo systemctl reload nginx
```

Chỉ reload khi `nginx -t` thành công. Trong container, có thể dùng `docker exec <container> nginx -t` và `docker exec <container> nginx -s reload` với container thực đang chạy; đảm bảo `127.0.0.1:9000` trỏ tới backend trong **cùng network namespace**, vì loopback của Nginx container không trỏ đến backend container khác.

### Bước 3 — Gửi request có HTTP version khác nhau ở phía client

```bash
curl -sS --http1.0 \
  -H 'Host: proxy-lab.example.test' \
  http://127.0.0.1:8080/test/version

curl -sS --http1.1 \
  -H 'Host: proxy-lab.example.test' \
  http://127.0.0.1:8080/test/version
```

Nếu cấu hình đã được áp dụng, cả hai response thường có JSON:

```json
{
  "httpVersion": "1.1",
  "method": "GET",
  "url": "/test/version",
  "host": "proxy-lab.example.test",
  "connection": null,
  "remotePort": 48230
}
```

`remotePort` chỉ là ví dụ, mỗi môi trường có thể khác. `connection` có thể khác theo header và chính sách Nginx/backend. Điều cần quan sát là **`httpVersion: "1.1"` bất kể client gọi Nginx bằng HTTP/1.0 hay HTTP/1.1**.

Tiếp đó, tạm thay `proxy_http_version 1.1;` bằng `proxy_http_version 1.0;` trong cùng location, kiểm tra `nginx -t` và reload, rồi gửi lại request. Backend sẽ ghi nhận `httpVersion: "1.0"` khi request được xử lý qua location mới. Hãy hoàn nguyên cấu hình sau thí nghiệm.

### Bước 4 — Thử keepalive có kiểm soát

Để thử tái sử dụng upstream connection, khai báo `upstream`:

```nginx
upstream echo_pool {
    server 127.0.0.1:9000;
    keepalive 8;
}

server {
    listen 8080;
    server_name proxy-lab.example.test;

    location /test/ {
        proxy_pass http://echo_pool;
        proxy_http_version 1.1;
        proxy_set_header Connection "";
        proxy_set_header Host $host;
    }
}
```

Gửi nhiều request tuần tự và quan sát `remotePort` ở backend. Nếu các request được cùng Nginx worker xử lý, backend giữ kết nối và pool có socket sẵn sàng, **có thể** thấy cùng cổng nguồn lặp lại qua nhiều request. Nhưng khi có nhiều worker, socket bị đóng hoặc pool không tái sử dụng ở thời điểm thử, việc không thấy lặp lại **không tự chứng minh keepalive cấu hình sai**.

Không dùng lệnh `curl` từ client để khẳng định Nginx đã tái sử dụng upstream connection nếu thiếu quan sát hoặc số liệu từ chặng Nginx → backend.

### Bước 5 — Kiểm thử từ phía HTTPS/HTTP/2

Nếu lab có Nginx listener TLS đã bật HTTP/2 và phiên bản `curl` hỗ trợ, có thể gửi:

```bash
curl -v --http2 https://proxy-lab.example.test/test/version
```

Backend vẫn có thể báo `httpVersion: "1.1"` vì `proxy_http_version` là quy tắc **độc lập**. HTTPS/HTTP/2 ở phía client không khiến Node.js echo backend phải nhận HTTP/2. Bài này không hướng dẫn phát hành chứng chỉ; chỉ chạy phép thử HTTPS khi đã có tên miền và chứng chỉ hợp lệ.

## 13. Quan sát log khi chọn HTTP version upstream

Khi chẩn đoán lỗi, nên ghi log status và địa chỉ upstream để biết Nginx đã liên hệ backend nào. Trong `http`:

```nginx
log_format proxy_diag
    '$remote_addr "$request" request_proto=$server_protocol '
    'status=$status upstream=$upstream_addr '
    'upstream_status=$upstream_status '
    'upstream_time=$upstream_response_time request_time=$request_time';
```

Trong `server`:

```nginx
access_log /var/log/nginx/proxy-access.log proxy_diag;
error_log  /var/log/nginx/proxy-error.log warn;
```

| Biến / trường | Ý nghĩa | Giới hạn khi suy luận |
| --- | --- | --- |
| `$server_protocol` | Giao thức/phiên bản trên chặng **client → Nginx**, ví dụ `HTTP/1.1` hoặc `HTTP/2.0` | **Không phải** bằng chứng của HTTP version upstream |
| `$upstream_addr` | Upstream endpoint được Nginx liên hệ | Không cho biết trực tiếp HTTP version backend |
| `$upstream_status` | Status từ upstream, nếu nhận được | Có thể rỗng khi không thiết lập được kết nối |
| `$upstream_response_time` | Thời gian của chặng upstream, tính bằng giây | Không suy ra phiên bản HTTP |
| `$request_time` | Thời gian request tổng ở Nginx, tính bằng giây | Không chứng minh connection được tái sử dụng |
| `error_log` | Thông tin lỗi kết nối, timeout, protocol/header | Cần đối chiếu request và thời điểm |

**Không có một biến access log mặc định phổ biến phản ánh trực tiếp phiên bản HTTP của request mà `proxy_pass` vừa gửi lên backend**. Để xác minh chắc chắn, dùng backend echo như phần 12 hoặc công cụ quan sát giao thức phù hợp trong lab được cấp quyền.

Dòng log giả định:

```text
192.0.2.10 "GET /test/version HTTP/1.0" request_proto=HTTP/1.0 status=200 upstream=127.0.0.1:9000 upstream_status=200 upstream_time=0.002 request_time=0.003
```

Dòng này chỉ cho biết client đã gọi Nginx bằng HTTP/1.0; nếu backend echo báo HTTP/1.1 thì hai chặng đang dùng phiên bản khác nhau, **đúng với cấu hình**.

## 14. Bảng lỗi thường gặp và cách khoanh vùng

| Hiện tượng | Khả năng nguyên nhân | Cách xác minh / xử lý |
| --- | --- | --- |
| Backend cũ trả `400 Bad Request` khi Nginx gửi request | Backend không hỗ trợ hoặc xử lý sai phiên bản, Host hay header | Quan sát backend log/echo; thử HTTP/1.0 và HTTP/1.1 có kiểm soát |
| Backend phản hồi `426 Upgrade Required` | Upstream yêu cầu giao thức/phiên bản hoặc cơ chế Upgrade khác | Đọc response và tài liệu backend; không tự thêm `Upgrade` vào mọi request |
| WebSocket handshake không đạt `101` | Thiếu `proxy_http_version 1.1`, `Upgrade` hoặc `Connection` phù hợp; backend không hỗ trợ | Kiểm tra header trên chặng upstream, WebSocket server log và TLS/URL |
| WebSocket kết nối rồi đóng sớm | Idle timeout, proxy đọc quá hạn hoặc mạng trung gian đóng | Kiểm tra `proxy_read_timeout`, ping/pong, backend và LB |
| HTTP API mất keepalive upstream | `Connection: close`, thiếu cơ chế pooling, backend đóng idle connection | Xem `upstream keepalive`, `Connection`, thời gian idle, dấu hiệu reused socket |
| `502 Bad Gateway` | Sai port/giao thức, backend không chạy, TLS upstream lỗi, response header không hợp lệ | `error_log` và gọi backend từ đúng network |
| `504 Gateway Timeout` | Upstream chậm, kết nối/đọc response không hoàn tất trước timeout | `proxy_connect_timeout`/`proxy_read_timeout`, backend latency |
| gRPC không hoạt động với `proxy_pass` HTTP/1.1 | gRPC yêu cầu proxy phù hợp HTTP/2 | Dùng `grpc_pass` và cấu hình listener/upstream tương thích |
| Client có HTTP/2 nhưng backend báo HTTP/1.1 | Chặng HTTP độc lập | Đây có thể là hành vi đúng; kiểm tra `proxy_http_version` |
| Backend HTTPS báo sai certificate | SNI, CA, hostname xác minh không đúng | `proxy_ssl_server_name`, `proxy_ssl_name`, `proxy_ssl_trusted_certificate` |
| Streaming upload bị buffer dù `proxy_request_buffering off` | Chặng upstream dùng HTTP/1.0 trong tình huống body client chunked | Bật HTTP/1.1 khi phù hợp; xem lại module/đường request |
| Response SSE đến client thành từng đợt lớn | Response buffering hoặc buffer trung gian | Xem `proxy_buffering`, header ứng dụng và các lớp proxy khác |

Đừng bắt đầu bằng việc chuyển tất cả location sang HTTP/1.0 khi thấy `502`. Lỗi đó có thể do backend chưa chạy hoặc Nginx đang sử dụng `https://` tới một port chỉ phục vụ HTTP (hoặc ngược lại), hoàn toàn không liên quan đến `proxy_http_version`.

### Phân biệt “backend HTTP/2” với “backend TLS”

Đôi khi backend quảng bá “HTTP/2 only” và mở cổng HTTPS. Dùng `proxy_pass https://backend; proxy_http_version 1.1;` **không bảo đảm** kết nối sẽ đáp ứng HTTP/2-only backend: `https://` chỉ bật TLS, còn `proxy_http_version 1.1` chọn HTTP/1.1. Cần tìm module/proxy hỗ trợ giao thức backend yêu cầu hoặc điều chỉnh backend để hỗ trợ HTTP/1.1 khi kiến trúc cho phép.

## 15. Thiết kế và hiệu năng khi có nhiều upstream

Trong cấu hình cân bằng tải:

```nginx
upstream orders_pool {
    server 10.0.0.11:8080;
    server 10.0.0.12:8080;
    keepalive 32;
}

server {
    listen 8080;

    location /orders/ {
        proxy_pass http://orders_pool;
        proxy_http_version 1.1;
        proxy_set_header Connection "";
    }
}
```

Nginx chọn backend dựa trên chiến lược `upstream` (mặc định thường là round-robin nếu không khai báo thuật toán khác). `proxy_http_version 1.1` quy định **cách Nginx nói chuyện với backend được chọn**, còn `keepalive 32` tạo khả năng giữ các kết nối idle để tái sử dụng.

Một số điểm cần đo trước khi tối ưu:

1. **Tần suất thiết lập TCP/TLS upstream**: giữ kết nối thường giảm handshake, nhưng chưa chắc cải thiện nếu bottleneck nằm ở database hoặc CPU ứng dụng.
2. **Số kết nối idle trên mỗi worker**: nhiều worker và nhiều upstream pool có thể làm số socket nhàn rỗi lớn hơn trực giác.
3. **Backend idle timeout và giới hạn max connections**: nếu quá thấp, backend thường xuyên đóng socket; nếu quá cao, backend tốn tài nguyên giữ socket.
4. **Request body/response streaming**: streaming cần chính sách buffering, timeout và retry riêng.
5. **Thay đổi địa chỉ backend**: trong container/cluster, hostname và IP upstream có thể đổi; cần cơ chế DNS resolution phù hợp phiên bản Nginx, đồng thời bảo đảm network policy cho phép các kết nối mới.

**Không có một phiên bản HTTP upstream duy nhất tối ưu cho mọi giao thức**: HTTP/1.1 thường hợp lý cho REST/HTTP, còn gRPC cần HTTP/2 theo module tương ứng. Với backend cũ, tương thích được ưu tiên sau khi kiểm thử.

## 16. Bài tập suy luận và đáp án gợi ý

**Bài 1 — Hai chặng HTTP.** Client dùng HTTP/2 gọi Nginx. Trong location có `proxy_http_version 1.1;`. Backend HTTP API nhận phiên bản nào?

*Gợi ý:* HTTP/1.1 trên chặng Nginx → backend. HTTP/2 ở phía client không tự được giữ nguyên qua `proxy_pass`.

**Bài 2 — Thay mặc định.** Tại sao tài liệu nên ghi `proxy_http_version 1.1;` thay vì dựa vào giá trị mặc định?

*Gợi ý:* Mặc định có thể khác giữa các phiên bản Nginx. Khai báo tường minh giúp thể hiện ý định và kiểm thử nhất quán.

**Bài 3 — Keepalive.** Cấu hình `proxy_http_version 1.1;` đã đủ chắc chắn cho upstream reuse chưa?

*Gợi ý:* Chưa. Phải xét `Connection`, cấu hình `upstream keepalive`, khả năng giữ socket của backend, thời gian idle và tình trạng kết nối.

**Bài 4 — Đơn vị của `keepalive 32`.** Con số 32 có nghĩa “32 request/giây” không?

*Gợi ý:* Không. Đây là số lượng kết nối upstream **nhàn rỗi** tối đa được cache cho mỗi worker trong pool được cấu hình, không phải giới hạn thông lượng.

**Bài 5 — Giao thức WebSocket.** Một backend WebSocket dùng HTTP/1.1 Upgrade. Cần chú ý các directive/header nào?

*Gợi ý:* `proxy_http_version 1.1;`, `proxy_set_header Upgrade $http_upgrade;`, `proxy_set_header Connection $connection_upgrade;` cùng `map` và timeout cho kết nối dài.

**Bài 6 — gRPC.** Một nhóm định sửa `proxy_http_version 1.1` thành `2.0` để proxy gRPC bằng `proxy_pass`. Có đúng hướng không?

*Gợi ý:* Không nên dựa vào cách đó. Sử dụng `grpc_pass` với listener/client và upstream gRPC HTTP/2 phù hợp, kiểm tra tài liệu module/phiên bản Nginx.

**Bài 7 — HTTPS upstream.** Nếu cấu hình `proxy_pass https://backend.internal.example:8443; proxy_http_version 1.1;`, Nginx có tự gửi HTTP/2 upstream không?

*Gợi ý:* Không. HTTPS chỉ liên quan TLS; HTTP version của chặng này vẫn được điều khiển theo cơ chế HTTP proxy.

**Bài 8 — Xác minh.** `curl --http1.0` tới Nginx cho ra 200. Điều đó chứng minh backend cũng nhận HTTP/1.0 không?

*Gợi ý:* Không. Phải quan sát tại backend bằng `req.httpVersion` hoặc một công cụ ghi nhận giao thức upstream.

**Bài 9 — Request body.** Khi Nginx proxy HTTP/1.0, vì sao `proxy_request_buffering off;` có thể không đủ để stream body chunked từ client?

*Gợi ý:* HTTP/1.0 không có chunked transfer coding của HTTP/1.1; Nginx có thể cần buffer nội dung trước khi gửi upstream. Chọn HTTP/1.1 khi backend hỗ trợ và kiểm thử behavior.

**Bài 10 — Hiệu năng.** Một API vẫn chậm dù đã bật `keepalive 32`. Kết luận “Nginx chưa dùng HTTP/1.1” có hợp lý không?

*Gợi ý:* Chưa đủ dữ kiện. Cần kiểm tra version thật backend nhận, connection reuse, thời gian truy cập database, upstream latency, CPU/RAM và độ trễ mạng.

## 17. Checklist chọn phiên bản HTTP upstream

1. **Xác định loại backend**: HTTP/1.0 legacy, REST/HTTP, WebSocket hay gRPC; nếu FastCGI/uwsgi/SCGI thì dùng module chuyên biệt.
2. **Tách giao thức hai chặng**: client HTTP/1.1, HTTP/2 hay HTTP/3 không quyết định giao thức `proxy_pass` upstream.
3. **Khai báo có chủ đích**: dùng `proxy_http_version 1.1;` cho HTTP API phù hợp; `1.0` chỉ khi cần tương thích đã được kiểm tra.
4. **Nếu muốn keepalive**, cấu hình pool, `Connection`, giới hạn idle và xác minh khả năng tái sử dụng ở backend.
5. **Nếu cần WebSocket**, bổ sung Upgrade/Connection, thời gian chờ và kiểm tra response `101`.
6. **Nếu cần gRPC**, dùng `grpc_pass` và HTTP/2 tương thích; không coi `proxy_http_version` là cách chọn mọi phiên bản HTTP.
7. **Nếu cần TLS upstream**, dùng `https://` hoặc `grpcs://` tương ứng, cấu hình SNI, hostname và trust chain đúng; đừng nhầm TLS với HTTP version.
8. **Với streaming**, kiểm tra `proxy_request_buffering`, `proxy_buffering`, timeout và khả năng retry.
9. **Kiểm thử tại backend**: log/echo `httpVersion`, method, path và header; quan sát error log khi có lỗi giao thức.
10. **Đối chiếu version Nginx**: chạy `nginx -V` và tra tài liệu directive của phiên bản triển khai trước khi dựa vào mặc định.

## 18. Tổng kết

Nginx là một ranh giới HTTP thực sự: nó nhận request trên một kết nối rồi tạo request tới backend trên một kết nối khác. Vì vậy **phiên bản HTTP mà trình duyệt dùng không đồng nhất với phiên bản HTTP mà upstream nhận**.

Trong reverse proxy HTTP truyền thống, `proxy_http_version 1.1;` giúp thể hiện rõ việc sử dụng HTTP/1.1 phía upstream; khi cần tái sử dụng socket phải cấu hình `Connection` và `upstream keepalive` phù hợp. Với WebSocket, HTTP/1.1 Upgrade cần header chuyên biệt; với gRPC, dùng `grpc_pass` và cơ chế HTTP/2 phù hợp. TLS tới backend, buffering và định tuyến URI là các lựa chọn riêng, cần kiểm tra cùng nhau nhưng không được trộn lẫn ý nghĩa.

Khi gặp lỗi giao thức, hãy xác nhận từng chặng: **client → Nginx đang dùng gì, Nginx → backend đang dùng gì, backend thực sự nhận gì**. Các bằng chứng từ backend echo/log và cấu hình hiệu lực sẽ đáng tin hơn suy đoán từ phiên bản HTTP mà `curl` hiển thị ở phía client.

### Tài liệu tham khảo

- [NGINX — ngx_http_proxy_module: proxy_http_version](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_http_version).
- [NGINX — ngx_http_proxy_module: proxy_pass](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_pass).
- [NGINX — ngx_http_upstream_module: keepalive](https://nginx.org/en/docs/http/ngx_http_upstream_module.html#keepalive).
- [NGINX — WebSocket proxying](https://nginx.org/en/docs/http/websocket.html).
- [NGINX — ngx_http_grpc_module](https://nginx.org/en/docs/http/ngx_http_grpc_module.html).
- [NGINX — ngx_http_proxy_module: proxy_request_buffering](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_request_buffering).
- [NGINX — ngx_http_proxy_module: proxy_ssl_verify](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_ssl_verify).
