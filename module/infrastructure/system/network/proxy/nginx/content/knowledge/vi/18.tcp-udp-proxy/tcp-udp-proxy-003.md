# Chuyển tiếp kết nối TCP tới một upstream

## 1. Nginx có thể proxy TCP ngoài HTTP như thế nào?

Nginx thường được biết đến như web server và HTTP reverse proxy. Ngoài HTTP, Nginx còn có **Stream module** để chuyển tiếp luồng TCP (và UDP) ở tầng transport. Khi dùng TCP proxy, Nginx nhận một kết nối TCP từ client, mở một kết nối TCP khác tới upstream, rồi chuyển dữ liệu hai chiều giữa hai socket.

Ví dụ ứng dụng TCP nội bộ chạy ở cổng 9101. Client không kết nối trực tiếp tới ứng dụng mà đi qua Nginx tại cổng 9100:

```mermaid
flowchart LR
    C["TCP client"]
    N["Nginx Stream<br/>TCP proxy :9100"]
    B["TCP upstream<br/>127.0.0.1:9101"]
    C <-->|"TCP connection A"| N
    N <-->|"TCP connection B"| B
```

Nginx tạo **hai phiên TCP độc lập**:

- Phiên A: client ↔ Nginx.
- Phiên B: Nginx ↔ backend.

Nginx chuyển byte nhận được từ một phía sang phía còn lại. Backend nhìn thấy kết nối TCP đến từ Nginx (địa chỉ nguồn Nginx) nếu không có cơ chế truyền thông tin client gốc riêng.

Bài thuộc chương **Proxy TCP/UDP** của module **NETWORK_PROXY_NGINX**. Module thực hành Nginx làm web server và reverse proxy với virtual host, `location`, `upstream`, cân bằng tải và TLS/HTTPS; mở rộng sang cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán trước backend.

**Mục tiêu học tập:** hiểu Stream context và yêu cầu module, cấu hình một TCP listener và một upstream, kiểm tra đường đi dữ liệu hai chiều, chọn timeout/keepalive phù hợp, nhận biết giới hạn về HTTP headers và client IP, đồng thời chẩn đoán lỗi ở cả hai chặng.

## 2. TCP proxy khác HTTP reverse proxy ở điểm nào?

| Đặc điểm | HTTP reverse proxy (`http`) | TCP proxy (`stream`) |
| --- | --- | --- |
| Tầng xử lý | HTTP application layer | TCP transport stream |
| Cấu hình chính | `http { server { location { ... }}}` | `stream { server { ... }}` |
| Định tuyến | Host, URI, method, header, cookie | IP/port listener; có thể dùng metadata như TLS SNI với module phù hợp |
| Dữ liệu | Nginx parse HTTP request/response | Nginx chuyển byte stream, không parse giao thức ứng dụng tùy ý |
| Header HTTP | Có thể đọc/sửa `Host`, `X-Forwarded-*` | Không tự hiểu hay thêm HTTP headers |
| TLS | Có thể terminate HTTPS hoặc proxy HTTPS | Có thể passthrough TLS; hoặc terminate/thiết lập TLS với Stream SSL module |
| Giao thức | HTTP/1.1, HTTP/2, WebSocket, gRPC qua module tương ứng | PostgreSQL wire protocol, SMTP, SSH, TLS ciphertext và giao thức TCP khác |
| Cache theo URL | Có thể dùng HTTP proxy cache | Không có HTTP URL/cache semantics trong TCP stream proxy |

**Điểm quan trọng:** TCP proxy không biết đâu là `GET /api`, cookie hay JSON message. Nếu payload bên trong là HTTPS, Nginx stream mặc định có thể chuyển tiếp TLS bytes mà không giải mã; nếu payload là giao thức database, Nginx không tự hiểu câu lệnh SQL.

Không đặt `location`, `proxy_set_header`, `proxy_cache` hoặc `proxy_http_version` bên trong `stream {}`. Các directive đó thuộc HTTP module. Ngược lại, `proxy_timeout` của Stream không phải `proxy_read_timeout` của HTTP proxy.

## 3. Stream module: kiểm tra Nginx có hỗ trợ TCP proxy

Stream core module có từ Nginx 1.9.0 nhưng **không được build mặc định trong mọi binary**. Khi biên dịch Nginx từ source, module được bật bằng tùy chọn `--with-stream`; một số bản phân phối cung cấp module động riêng.

Kiểm tra build hiện tại:

```bash
nginx -V 2>&1
```

Trong output, tìm `--with-stream` hoặc cấu hình module động tương ứng. `nginx -V` cho biết configure arguments của binary; với module dynamic cần kiểm tra thêm `load_module` và file module đã được cài.

Nếu bản phân phối cung cấp Stream dưới dạng dynamic module, khai báo `load_module` ở **main context**, trước các khối cấu hình khác. Ví dụ đường dẫn dưới đây chỉ minh họa; đường dẫn thực tế tùy package/OS:

```nginx
# Main context, đặt trước http {} và stream {}.
load_module modules/ngx_stream_module.so;
```

Nếu module đã được build tĩnh hoặc package tự động nạp, không thêm `load_module` trùng lặp. Nếu `nginx -t` báo `unknown directive "stream"`, hãy kiểm tra module/package thay vì đặt `stream {}` vào trong `http {}`.

### Phân biệt module Stream với module HTTP

Một Nginx binary có thể hỗ trợ HTTP nhưng không hỗ trợ Stream. Việc cấu hình `proxy_pass` trong `http {}` hoạt động không chứng minh `stream {}` cũng hoạt động.

- `ngx_stream_core_module`: cung cấp `stream`, `server`, `listen` và cấu hình TCP/UDP.
- `ngx_stream_proxy_module`: cung cấp `proxy_pass`, `proxy_connect_timeout`, `proxy_timeout` và các directive proxy stream.
- `ngx_stream_ssl_module`: cung cấp TLS termination và TLS tới upstream trong Stream.
- `ngx_stream_ssl_preread_module`: đọc metadata ClientHello như SNI/ALPN mà không kết thúc TLS; là module riêng, không được build mặc định.

## 4. Vị trí `stream {}` và cấu trúc cấu hình tối thiểu

`stream {}` là một **main context block**, cùng cấp với `http {}` và `events {}`. Không đặt nó bên trong `http {}` hoặc `server {}` của HTTP.

Ví dụ khung:

```nginx
worker_processes auto;

events {
    worker_connections 2048;
}

stream {
    upstream tcp_backend {
        server 127.0.0.1:9101;
    }

    server {
        listen 127.0.0.1:9100;
        proxy_pass tcp_backend;
    }
}

http {
    # Cấu hình web/HTTP hiện có.
}
```

Trong hệ thống đã có `http {}` và file include, hãy giữ đúng context. Một số package hỗ trợ include stream riêng, ví dụ `include /etc/nginx/stream-conf.d/*.conf;` đặt **bên trong `stream {}`**. Chỉ dùng đường dẫn include nếu cấu hình chính của hệ thống đã khai báo đúng; không giả định mọi bản cài Nginx đều có thư mục `stream-conf.d`.

Để đọc cấu hình hiệu lực, `nginx -T` có thể hiển thị các file include. Output có thể chứa đường dẫn nội bộ hoặc giá trị nhạy cảm, vì vậy không chia sẻ nguyên trạng ra nơi công khai.

## 5. Cấu hình một TCP upstream

Ví dụ cơ bản:

```nginx
stream {
    upstream tcp_backend {
        server 127.0.0.1:9101;
    }

    server {
        listen 0.0.0.0:9100;
        proxy_pass tcp_backend;

        proxy_connect_timeout 3s;
        proxy_timeout 5m;
    }
}
```

Giải thích:

- `upstream tcp_backend`: khai báo một nhóm upstream có tên; bài này chỉ có **một server** trong nhóm.
- `server 127.0.0.1:9101`: địa chỉ TCP backend.
- `listen 0.0.0.0:9100`: Nginx nhận kết nối trên mọi IPv4 interface tại port 9100. Trong môi trường lab có thể bind `127.0.0.1` để chỉ cho phép kết nối từ chính host.
- `proxy_pass tcp_backend`: chuyển kết nối TCP tới nhóm upstream đã khai báo.
- `proxy_connect_timeout 3s`: giới hạn thời gian thiết lập kết nối tới upstream.
- `proxy_timeout 5m`: giới hạn khoảng thời gian giữa các lần đọc/ghi liên tiếp trên kết nối client hoặc upstream; nếu không có dữ liệu trong khoảng đó, session bị đóng.

Với một upstream duy nhất, có thể viết trực tiếp địa chỉ trong `proxy_pass`:

```nginx
stream {
    server {
        listen 127.0.0.1:9100;
        proxy_pass 127.0.0.1:9101;
    }
}
```

Dùng named upstream có ích khi cần quản lý backend rõ ràng hoặc sau này thêm peer; `proxy_pass` trực tiếp phù hợp ví dụ nhỏ. `proxy_pass` trong Stream nhận địa chỉ host/IP và port hoặc UNIX-domain socket; nó không nhận URL path như HTTP `proxy_pass`.

## 6. Một lượt TCP proxy diễn ra như thế nào?

Giả sử client kết nối tới `Nginx:9100` và backend đang nghe `127.0.0.1:9101`:

1. Kernel nhận TCP SYN của client và hoàn tất TCP handshake với listener Nginx.
2. Worker Nginx accept client socket.
3. Nginx chọn upstream `tcp_backend`.
4. Nginx mở **một TCP connection mới** từ địa chỉ nguồn của Nginx tới backend.
5. Khi kết nối upstream thành công, Nginx chuyển dữ liệu client → backend và backend → client.
6. Khi một phía đóng kết nối, Nginx xử lý việc đóng/half-close theo cấu hình và trạng thái socket; cuối cùng session kết thúc và log stream được ghi.

```mermaid
sequenceDiagram
    participant C as TCP client
    participant N as Nginx Stream
    participant B as TCP backend
    C->>N: TCP connect :9100
    N->>B: TCP connect :9101
    B-->>N: TCP connect established
    C->>N: Application bytes
    N->>B: Forward bytes
    B-->>N: Response bytes
    N-->>C: Forward response
    C-->>N: Close
    N-->>B: Close / propagate session end
```

Đây là **proxy ở tầng TCP**, không phải NAT thuần. Nginx tạo kết nối mới nên địa chỉ peer backend quan sát thường là địa chỉ của Nginx. Nó cũng có thể áp dụng timeout, buffer, rate limit theo connection và ghi log phiên ở tầng Stream.

## 7. Listener TCP: địa chỉ bind, port và phạm vi tiếp cận

Directive `listen` trong Stream xác định địa chỉ/port mà Nginx accept kết nối:

```nginx
stream {
    server {
        listen 127.0.0.1:9100;
        proxy_pass 127.0.0.1:9101;
    }

    server {
        listen 192.0.2.10:9200;
        proxy_pass 192.0.2.20:9201;
    }
}
```

- `127.0.0.1:9100`: chỉ nhận loopback; phù hợp lab hoặc service local.
- `192.0.2.10:9200`: bind vào một interface IPv4 cụ thể.
- `0.0.0.0:9100` hoặc `listen 9100;`: nhận trên các IPv4 interface phù hợp.
- `[::]:9100`: listener IPv6 wildcard; việc có nhận IPv4-mapped traffic hay không phụ thuộc `ipv6only` và hệ điều hành.
- `unix:/run/service.sock`: UNIX-domain socket thay vì TCP network socket.

**Không bind wildcard theo thói quen** nếu dịch vụ chỉ cần truy cập nội bộ. Listener wildcard có thể vô tình mở TCP port ra interface public; firewall, security group và network policy vẫn phải được cấu hình độc lập.

### TCP và UDP phải phân biệt ngay ở listener

Trong Stream, `listen 9100;` mặc định là TCP. Để nhận UDP phải khai báo `listen 9100 udp;` và proxy bằng cơ chế datagram. Bài này chỉ cấu hình TCP; không thêm tham số `udp` vào ví dụ TCP.

Một listener TCP không tự động chuyển tiếp UDP trên cùng port. TCP là byte stream có thứ tự; UDP là datagram có ranh giới gói và ngữ nghĩa session khác nhau.

## 8. Timeout, buffer và TCP keepalive

TCP session có thể tồn tại lâu mà không truyền dữ liệu. Stream proxy có các directive riêng để quản lý thời gian và socket.

```nginx
stream {
    server {
        listen 127.0.0.1:9100;
        proxy_pass 127.0.0.1:9101;

        proxy_connect_timeout 3s;
        proxy_timeout 5m;
        proxy_buffer_size 16k;
        proxy_socket_keepalive on;
    }
}
```

| Directive | Tác dụng | Lưu ý |
| --- | --- | --- |
| `proxy_connect_timeout` | Thời gian thiết lập kết nối tới upstream | Mặc định 60 giây; thời gian thực tế còn phụ thuộc OS và thường không thể vượt 75 giây |
| `proxy_timeout` | Thời gian giữa các lần đọc/ghi liên tiếp trên client hoặc upstream socket | Mặc định 10 phút; không phải tổng tuổi thọ session |
| `proxy_buffer_size` | Kích thước buffer dùng để đọc dữ liệu từ client và upstream | Mặc định 16 KiB; chỉ thay đổi sau khi đo workload |
| `proxy_socket_keepalive` | Bật `SO_KEEPALIVE` cho socket đi tới upstream | Mặc định off; dùng thiết lập TCP keepalive của OS nếu bật |

**Timeout không đồng nghĩa idle timeout ở tầng ứng dụng.** `proxy_timeout 5m` đóng session khi không có hoạt động đọc/ghi trong khoảng thời gian đó. Một giao thức có heartbeat hoặc ping định kỳ có thể giữ session sống; nếu heartbeat quá thưa, Nginx có thể đóng trước khi ứng dụng phát hiện peer đã chết.

TCP keepalive là cơ chế probe ở kernel để phát hiện một số kết nối peer không còn phản hồi. Nó không thay heartbeat nghiệp vụ, không bảo đảm phát hiện mất kết nối ngay lập tức và thời gian probe phụ thuộc OS/socket options. Có thể cấu hình `so_keepalive` trên listener để tác động socket nhận client, trong khi `proxy_socket_keepalive` tác động socket đi tới upstream.

### Chọn timeout theo giao thức

- Database connection pool có thể giữ kết nối idle lâu; timeout Nginx phải tương thích pool và server.
- SSH hoặc giao thức tương tác có thể có khoảng im lặng dài; chọn timeout theo chính sách session.
- TCP tunnel truyền file cần tránh timeout thấp hơn khoảng dừng truyền hợp lệ.
- Service có heartbeat riêng cần thống nhất chu kỳ heartbeat, timeout của Nginx, load balancer và firewall.

Không đặt timeout cực lớn chỉ để “không bao giờ ngắt”. Kết nối treo giữ FD, worker connection slot, socket memory và tài nguyên backend.

## 9. Địa chỉ client ở backend và PROXY protocol

Vì Nginx mở một TCP connection mới tới upstream, backend thường nhìn thấy **IP nguồn của Nginx**, không phải IP client ban đầu.

```text
Client 198.51.100.25:53000
       |
       | TCP
       v
Nginx 10.0.0.5:9100
       |
       | TCP connection mới
       v
Backend 10.0.1.20:9101

Backend thấy peer là 10.0.0.5
```

Nếu backend cần biết IP/port gốc, có thể dùng **PROXY protocol**. Đây là metadata header ở đầu kết nối TCP, không phải HTTP header và không tự được mọi ứng dụng hỗ trợ.

### Nginx nhận PROXY protocol từ load balancer

```nginx
stream {
    server {
        # Chỉ nhận kết nối từ LB có gửi PROXY protocol.
        listen 10.0.0.5:9100 proxy_protocol;
        proxy_pass 127.0.0.1:9101;
    }
}
```

Khi listener bật `proxy_protocol`, client trực tiếp phải gửi đúng PROXY protocol header trước dữ liệu ứng dụng. Client TCP bình thường kết nối vào listener này có thể không được parse đúng và bị đóng. Chỉ bật khi ingress thực sự là load balancer/proxy có gửi PROXY protocol.

Nginx cung cấp biến `$proxy_protocol_addr` và `$proxy_protocol_port` khi listener đã bật PROXY protocol. Giá trị đó là metadata do proxy phía trước cung cấp; chỉ tin khi listener được bảo vệ để **chỉ proxy tin cậy** có thể kết nối.

Nếu muốn thay `$remote_addr`/`$remote_port` bằng địa chỉ trong PROXY header, cần `ngx_stream_realip_module` và khai báo `set_real_ip_from` cho các proxy tin cậy. Module này không được build mặc định; cần kiểm tra binary hoặc package trước khi dùng. Nếu chỉ cần log địa chỉ được truyền, có thể dùng trực tiếp `$proxy_protocol_addr` mà không thay đổi peer address của socket.

### Nginx gửi PROXY protocol tới backend

```nginx
stream {
    server {
        listen 127.0.0.1:9100;
        proxy_pass 127.0.0.1:9101;
        proxy_protocol on;
    }
}
```

`proxy_protocol on` yêu cầu Nginx gửi PROXY protocol version 1 tới backend trước byte payload. Backend phải hỗ trợ và được cấu hình để đọc header này. Nếu backend chờ protocol ứng dụng ngay từ byte đầu, header PROXY sẽ làm hỏng handshake của giao thức.

Nginx hỗ trợ nhận PROXY protocol v1/v2 theo phiên bản tương ứng; khả năng gửi v2 có mốc phiên bản riêng. Khi cấu hình nhiều sản phẩm, xác nhận cả hai đầu dùng cùng version và semantics. Không bật PROXY protocol một phía rồi giả định đầu kia tự nhận ra.

**PROXY protocol không phải authentication.** Nó truyền thông tin kết nối; kẻ có thể truy cập listener và tự gửi header giả có thể khai IP nguồn khác nếu không có network ACL hoặc lớp xác thực bảo vệ.

## 10. TLS passthrough: chuyển tiếp TLS nguyên vẹn tới backend

Một trường hợp TCP proxy phổ biến là chuyển HTTPS/TLS đến server ứng dụng mà để **backend tự kết thúc TLS**. Nginx Stream chỉ chuyển các byte TLS qua TCP:

```mermaid
flowchart LR
    C["TLS client"]
    N["Nginx Stream<br/>TCP passthrough"]
    B["Backend TLS endpoint"]
    C -->|"TLS handshake + encrypted records"| N
    N -->|"chuyển byte nguyên vẹn"| B
```

Cấu hình cơ bản:

```nginx
stream {
    server {
        listen 443;
        proxy_pass 10.0.1.20:443;
        proxy_connect_timeout 3s;
        proxy_timeout 10m;
    }
}
```

- `listen 443` là TCP listener; không có tham số `ssl` nên Stream không kết thúc TLS ở listener.
- `proxy_pass 10.0.1.20:443` chuyển byte TCP tới TLS server backend.
- Backend trình bày certificate và sở hữu private key TLS.
- Client xác minh certificate của backend như kết nối TLS bình thường.
- Nginx không đọc được HTTP path, cookie, header hay nội dung đã mã hóa.

Nếu cần chọn backend theo hostname TLS mà vẫn không giải mã nội dung, có thể dùng `ssl_preread` để đọc SNI trong ClientHello. Module này chỉ đọc metadata ClientHello; nó **không xác thực hostname và không giải mã TLS**. Với một upstream duy nhất, không cần SNI preread để chuyển tiếp.

### TLS passthrough khác TLS termination

| Tiêu chí | TCP passthrough | TLS termination tại Nginx Stream |
| --- | --- | --- |
| Listener | `listen 443;` | `listen 443 ssl;` |
| Certificate/private key server | Backend giữ | Nginx giữ |
| Nginx đọc payload sau TLS | Không | Có dữ liệu đã giải mã ở tầng stream |
| Backend nhận | TLS bytes nguyên vẹn | Dữ liệu plaintext sau TLS, nếu không bật TLS upstream |
| HTTP routing theo URI | Không | Cũng không; Stream vẫn không parse HTTP |
| TLS client → backend | Một phiên TLS | Nginx kết thúc phiên ngoài; backend có thể nhận plaintext hoặc TLS riêng |

Không nhầm TLS passthrough với HTTP reverse proxy HTTPS. Khi Nginx Stream chỉ chuyển TLS bytes, nó không thể áp dụng `location /api/` hay thay HTTP header.

## 11. TLS riêng từ Nginx tới upstream (re-encryption)

Stream proxy cũng có thể kết thúc TLS ở Nginx rồi tạo **một TLS connection mới** tới backend. Cần Stream SSL module:

```nginx
stream {
    server {
        listen 443 ssl;

        ssl_certificate     /etc/nginx/tls/server-fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/server.key;
        ssl_protocols TLSv1.2 TLSv1.3;

        proxy_pass 10.0.1.20:9443;

        proxy_ssl on;
        proxy_ssl_server_name on;
        proxy_ssl_name backend.internal.example;
        proxy_ssl_verify on;
        proxy_ssl_trusted_certificate /etc/nginx/pki/backend-ca.pem;
    }
}
```

Nginx lúc này có hai phiên TLS riêng:

1. Client xác minh certificate do Nginx trình bày; Nginx dùng private key của mình cho TLS server.
2. Nginx là TLS client tới backend, xác minh certificate backend theo CA và server name đã cấu hình.

**`proxy_ssl_verify` mặc định off** trong Stream proxy. Bật `proxy_ssl on` mới chỉ bật TLS tới upstream; cần thêm `proxy_ssl_verify on`, CA tin cậy và SNI/name phù hợp để xác minh backend. Nếu bỏ verify, Nginx có thể mã hóa traffic nhưng không xác thực đúng server phía sau.

Ví dụ trên là TCP stream TLS, không phải HTTP proxy. Dù dữ liệu sau khi giải mã có thể là HTTP, Nginx Stream vẫn không parse URI hoặc headers. Nếu cần routing/cache/auth ở HTTP layer, dùng HTTP reverse proxy phù hợp.

## 12. SNI preread: đọc ClientHello mà không kết thúc TLS

Khi nhiều hostname TLS chia sẻ cùng IP/port, Stream có thể dùng `ngx_stream_ssl_preread_module` để đọc SNI trong ClientHello và chọn upstream. Đây là khả năng mở rộng; ví dụ dưới chỉ để hiểu cơ chế, bài một-upstream có thể dùng `proxy_pass` cố định.

```nginx
stream {
    map $ssl_preread_server_name $tls_target {
        app.example.test  10.0.1.20:443;
        api.example.test  10.0.1.30:443;
        default           10.0.1.40:443;
    }

    server {
        listen 443;
        ssl_preread on;
        proxy_pass $tls_target;
    }
}
```

Module SSL preread không được build mặc định; cần `--with-stream_ssl_preread_module` hoặc dynamic module tương ứng. Kiểm tra binary và module trước khi dùng.

SNI là giá trị **do client gửi trong ClientHello**. Nginx có thể dùng nó làm tín hiệu định tuyến, nhưng nó không chứng minh client có quyền sở hữu hostname. Không dùng SNI làm authorization hay đưa giá trị không kiểm soát vào tên file/đường dẫn. Client không gửi SNI sẽ rơi vào nhánh `default`.

## 13. Kiểm soát truy cập và bảo vệ listener TCP

TCP proxy mở một cổng mạng có thể phục vụ database, SSH hoặc giao thức nội bộ. Hãy giới hạn đường truy cập:

- Bind đúng địa chỉ interface cần thiết thay vì wildcard nếu có thể.
- Dùng firewall/security group để chỉ cho phép nguồn client hoặc LB đã được phê duyệt.
- Nếu listener nhận PROXY protocol, chỉ cho LB tin cậy kết nối.
- Nếu giao thức hỗ trợ TLS, dùng passthrough hoặc TLS termination phù hợp; không giả định mạng private luôn an toàn.
- Quản lý timeout, connection limits và rate limits theo khả năng Stream module/OS.
- Không public port database/admin chỉ vì Nginx có thể proxy TCP.

Stream access module (được build cùng Stream trừ khi bị tắt trong cấu hình build) có thể áp dụng allow/deny theo địa chỉ IP:

```nginx
stream {
    server {
        listen 10.0.0.5:9100;
        allow 10.0.2.0/24;
        deny all;
        proxy_pass 10.0.1.20:9101;
    }
}
```

Directive này lọc theo địa chỉ nguồn mà Nginx nhìn thấy. Nếu có LB phía trước, địa chỉ đó có thể là LB, không phải client thật. Khi dùng PROXY protocol, cần phân biệt địa chỉ socket peer với metadata client được proxy truyền và bảo vệ ingress tương ứng.

Không dùng header HTTP như `X-Forwarded-For` trong Stream TCP; Stream không tự parse HTTP header. Nếu payload tình cờ chứa HTTP, vẫn phải dùng HTTP module nếu muốn kiểm tra header một cách có cấu trúc.

## 14. Logging và quan sát TCP session
HTTP access log và Stream access log là hai cấu hình riêng. Trong Stream, Nginx có thể log metadata của **phiên TCP**, chẳng hạn địa chỉ client, protocol, số byte và thời lượng session.

```nginx
stream {
    log_format tcp_session
        '$remote_addr [$time_local] $protocol $status '
        'sent=$bytes_sent received=$bytes_received '
        'duration=$session_time upstream=$upstream_addr';

    access_log /var/log/nginx/tcp-access.log tcp_session;
    error_log  /var/log/nginx/tcp-error.log info;

    upstream tcp_backend {
        server 127.0.0.1:9101;
    }

    server {
        listen 127.0.0.1:9100;
        proxy_pass tcp_backend;
        proxy_connect_timeout 3s;
        proxy_timeout 5m;
    }
}
```

| Biến | Ý nghĩa |
| --- | --- |
| `$remote_addr` | Địa chỉ peer kết nối trực tiếp tới listener Nginx |
| `$protocol` | Protocol transport, trong bài này là TCP |
| `$status` | Kết quả xử lý session Stream |
| `$bytes_sent` | Số byte Nginx gửi về client |
| `$bytes_received` | Số byte Nginx nhận từ client |
| `$session_time` | Thời lượng session theo giây |
| `$upstream_addr` | Địa chỉ upstream được chọn |

Nếu listener nhận PROXY protocol, có thể log thêm `$proxy_protocol_addr` để ghi địa chỉ client mà LB truyền vào. Cần hiểu khác biệt giữa peer trực tiếp và địa chỉ trong PROXY header.

**Stream access log thường được ghi khi session kết thúc**, không phải mỗi khi một chunk dữ liệu được chuyển. Một TCP tunnel tồn tại nhiều giờ có thể chỉ tạo một log record khi đóng. Để quan sát realtime, kết hợp metrics OS, monitoring và log sự kiện từ ứng dụng/backend.

Không log payload TCP tùy tiện. Nó có thể chứa mật khẩu, dữ liệu giao dịch hoặc thông tin nhạy cảm; access log nên ưu tiên metadata phiên và kích thước/thời lượng.

## 15. Một upstream duy nhất: lỗi kết nối và health behavior

Bài này cấu hình **một peer upstream**. Nếu backend không lắng nghe, Nginx không có peer thay thế để chuyển session sang. Client có thể được accept ở listener Nginx nhưng kết nối tới upstream thất bại.

Ví dụ:

```nginx
stream {
    upstream tcp_backend {
        server 127.0.0.1:9101;
    }

    server {
        listen 127.0.0.1:9100;
        proxy_pass tcp_backend;
        proxy_connect_timeout 2s;
        proxy_timeout 30s;
    }
}
```

Nếu backend dừng:

- Client vẫn có thể hoàn tất TCP handshake với listener Nginx.
- Nginx thử kết nối tới `127.0.0.1:9101`.
- Nếu backend từ chối hoặc không phản hồi, session proxy thất bại.
- Stream log có thể ghi status 502 khi upstream không thể được chọn hoặc kết nối.
- Khi backend hoạt động lại, các kết nối mới có thể thành công; session cũ đã thất bại không tự hồi sinh.

### Passive failure parameters và giới hạn của một peer

Stream upstream hỗ trợ `max_fails` và `fail_timeout` để đánh dấu một peer unavailable sau số lần kết nối thất bại nhất định trong khoảng thời gian cấu hình. Tuy nhiên, tài liệu Nginx quy định rằng **nếu upstream group chỉ có một server, `max_fails` và `fail_timeout` bị bỏ qua; server đó không bị đánh dấu unavailable**.

Vì vậy trong bài này, khi backend duy nhất ngừng hoạt động, Nginx vẫn thử kết nối tới cùng peer ở các session mới và từng lần kết nối có thể thất bại. Hai tham số trên không tạo failover hoặc cơ chế tạm ngừng chọn server trong cấu hình một peer.

Với upstream có nhiều peer, cơ chế passive failure có thể giúp Nginx tránh một peer lỗi trong khoảng `fail_timeout` và thử peer khác. Đây là phát hiện lỗi thông qua traffic thật, không phải kiểm tra định kỳ độc lập.

Active health checks định kỳ cho Stream upstream được cung cấp bởi module `ngx_stream_upstream_hc_module` trong NGINX Plus. Không sao chép directive `health_check` vào cấu hình OSS nếu chưa xác nhận edition/module hỗ trợ.

## 16. Lab: chạy TCP echo backend và proxy qua Nginx

Lab này kiểm tra dữ liệu TCP hai chiều bằng Node.js, chạy trên cùng máy. Backend và listener chỉ bind loopback để tránh mở port thử nghiệm ra mạng ngoài.

### Bước 1 — tạo TCP echo server

Tạo file `tcp-echo.js`:

```javascript
const net = require("node:net");

const server = net.createServer((socket) => {
  console.log("Client connected:", socket.remoteAddress, socket.remotePort);
  socket.setNoDelay(true);
  socket.write("TCP echo ready\r\n");

  socket.on("data", (chunk) => {
    console.log("Received:", chunk.toString("utf8"));
    socket.write(chunk);
  });

  socket.on("end", () => {
    console.log("Client ended its write side");
  });

  socket.on("close", () => {
    console.log("Connection closed");
  });

  socket.on("error", (error) => {
    console.error("Socket error:", error.message);
  });
});

server.listen(9101, "127.0.0.1", () => {
  console.log("TCP echo backend listening on 127.0.0.1:9101");
});
```

Chạy backend trong terminal riêng:

```bash
node tcp-echo.js
```

Backend in ra thông báo khi client kết nối và echo lại byte nhận được.

### Bước 2 — cấu hình Stream proxy

Nếu Nginx chưa có Stream context, thêm một khối `stream` ở **main context**, cùng cấp với `events` và `http`. Nếu đã có `stream`, thêm `upstream` và `server` vào khối hiện có.

```nginx
stream {
    upstream tcp_echo_backend {
        server 127.0.0.1:9101;
    }

    server {
        listen 127.0.0.1:9100;
        proxy_pass tcp_echo_backend;
        proxy_connect_timeout 2s;
        proxy_timeout 30s;
    }
}
```

Đảm bảo không có process hoặc HTTP listener khác chiếm `127.0.0.1:9100`. Không lồng khối `stream` trong `http`.

### Bước 3 — kiểm tra và reload Nginx

```bash
sudo nginx -t
sudo nginx -T
```

Chỉ khi cấu hình hợp lệ mới reload theo service manager:

```bash
sudo systemctl reload nginx
```

Nếu Nginx không dùng systemd, reload bằng cơ chế của package/container đang chạy. `nginx -T` có thể hiển thị toàn bộ config include; không chia sẻ output công khai nếu có thông tin nhạy cảm.

### Bước 4 — kiểm tra kết nối TCP qua proxy

Tạo file `tcp-client.js`:

```javascript
const net = require("node:net");

const socket = net.createConnection({
  host: "127.0.0.1",
  port: 9100
});

socket.setEncoding("utf8");

socket.on("connect", () => {
  console.log("Connected to Nginx TCP proxy");
  socket.write("hello through nginx\n");
});

socket.on("data", (data) => {
  console.log("Received:", JSON.stringify(data));
  if (data.includes("hello through nginx")) {
    socket.end();
  }
});

socket.on("end", () => {
  console.log("Server ended the connection");
});

socket.on("error", (error) => {
  console.error("TCP client error:", error.message);
});
```

Chạy:

```bash
node tcp-client.js
```

Kết quả mong đợi gồm banner `TCP echo ready` và chuỗi `hello through nginx` được echo lại. Terminal backend cũng ghi nhận dữ liệu nhận được. Client đã kết nối tới Nginx port 9100, còn Nginx đã mở kết nối riêng tới backend port 9101.

### Bước 5 — so sánh kết nối trực tiếp với kết nối qua Nginx

Sửa port trong client thành `9101` để kiểm tra backend trực tiếp, sau đó đổi lại `9100` để kiểm tra qua proxy. Hai phép thử giúp tách lỗi backend khỏi lỗi cấu hình Stream.

Nếu có công cụ `nc`:

```bash
nc -v 127.0.0.1 9100
```

Gõ một dòng text và quan sát echo. Trên Windows, có thể dùng Node.js client ở trên; `Test-NetConnection 127.0.0.1 -Port 9100` chỉ kiểm tra TCP reachability, không kiểm tra nội dung echo.

### Bước 6 — thử khi upstream dừng

Dừng Node echo server nhưng giữ Nginx chạy. Chạy lại client:

```bash
node tcp-client.js
```

Kết nối tới listener Nginx có thể được accept trước khi Nginx phát hiện upstream không sẵn sàng. Client sẽ nhận lỗi/đóng kết nối tùy thời điểm; error log và Stream access log giúp xác định lỗi nằm ở upstream connect. Khởi động lại Node server rồi thử lại để xác nhận đường proxy hồi phục cho session mới.

**Kết thúc lab:** dừng client/backend, xóa cấu hình lab khỏi Nginx nếu không còn dùng và chạy `nginx -t` sau khi hoàn nguyên. Không để listener test ngoài loopback mở trên host dùng chung.

## 17. Chẩn đoán lỗi TCP proxy theo từng chặng

| Triệu chứng | Nguyên nhân có thể | Cách xác minh |
| --- | --- | --- |
| `unknown directive "stream"` | Stream module không có trong binary hoặc dynamic module chưa nạp | `nginx -V`, `load_module`, package module |
| `nginx -t` báo lỗi context | Đặt `stream` trong `http`, hoặc đặt directive sai context | `stream {}` ở main context; kiểm tra vị trí `map`/`upstream`/`server` |
| `bind() ... address already in use` | Port đã có process/listener khác sử dụng | `ss -lntp`, đổi port lab hoặc giải phóng listener đúng service |
| Client không connect được listener | Bind sai IP/interface, firewall hoặc Nginx chưa reload | `ss -lntp`, firewall/security group, service status |
| Client kết nối Nginx nhưng upstream từ chối | Backend chưa chạy, sai IP/port hoặc bind loopback khác namespace | `ss -lntp` ở backend, test kết nối từ host/container Nginx |
| `upstream timed out` | Upstream không hoàn tất connect hoặc stream session im lặng quá lâu | Phân biệt `proxy_connect_timeout` với `proxy_timeout`; xem error log |
| Session đóng sau khoảng idle | `proxy_timeout` hết hạn giữa các lần đọc/ghi | Kiểm tra heartbeat của protocol và timeout trên mọi proxy/firewall |
| Backend thấy peer là IP Nginx | Hành vi bình thường của proxy hai TCP connection | Dùng PROXY protocol nếu backend hỗ trợ và trust boundary được bảo vệ |
| Backend báo protocol malformed | PROXY protocol được gửi nhưng backend không parse, hoặc version không khớp | Tắt `proxy_protocol on` hoặc cấu hình backend hỗ trợ đúng version |
| TLS client báo handshake error | Backend không có TLS, port sai, hoặc passthrough/termination bị nhầm | Xác định TLS endpoint; thử `openssl s_client` tới đúng port |
| TLS upstream verify fail | CA, hostname/SNI, chain hoặc expiry sai | `proxy_ssl_name`, `proxy_ssl_trusted_certificate`, `proxy_ssl_verify on` |
| `ssl_preread` báo unknown directive | SSL preread module chưa được build/nạp | `nginx -V`, module package và `--with-stream_ssl_preread_module` |
| Không thấy access log ngay sau connect | Stream log thường ghi khi session kết thúc | Đóng client rồi xem log; dùng metrics để theo dõi realtime |
| Status 502 trong Stream log | Upstream không chọn được hoặc không thể kết nối | Kiểm tra backend availability và upstream address |
| Backend nhận byte nhưng phản hồi không đúng | Nginx chuyển byte TCP nhưng không hiểu protocol ứng dụng | So sánh payload/protocol version và test trực tiếp backend |

### Phân biệt timeout

- `proxy_connect_timeout` chỉ áp dụng lúc Nginx thiết lập kết nối tới upstream.
- `proxy_timeout` áp dụng khoảng thời gian giữa các lần đọc/ghi liên tiếp trên kết nối client hoặc upstream.
- Timeout của ứng dụng, TCP keepalive, firewall, NAT và load balancer là các cơ chế riêng; session có thể bị đóng bởi bất kỳ lớp nào.

Đừng tăng tất cả timeout lên hàng giờ khi chỉ có một lỗi connect. Nếu backend không mở port, tăng `proxy_timeout` không giúp kết nối upstream thành công.

### Các lệnh kiểm tra nhanh

```bash
# Listener TCP và process sở hữu port
ss -lntp

# Kiểm tra backend từ máy Nginx
nc -vz 127.0.0.1 9101

# Xem phiên TCP đang tồn tại
ss -tan

# Kiểm tra cấu hình và cấu hình hiệu lực
nginx -t
nginx -T
```

`nc -vz` chỉ kiểm tra khả năng thiết lập TCP, không kiểm tra giao thức ứng dụng hoặc TLS. Với TLS backend, dùng `openssl s_client` cùng SNI/CA phù hợp. Với protocol nhị phân, dùng client chuyên dụng để kiểm tra handshake thực.

## 18. Bài tập tự kiểm tra và đáp án gợi ý

**Bài 1.** Nginx Stream nhận TCP trên port 9100 và proxy tới backend 9101. Có bao nhiêu TCP connection độc lập?

*Gợi ý:* Hai connection: client → Nginx và Nginx → backend.

**Bài 2.** Backend nhìn thấy remote address là IP Nginx. Đây có phải lỗi cấu hình không?

*Gợi ý:* Không. Nginx tạo connection mới. Nếu backend cần IP gốc, cân nhắc PROXY protocol và cấu hình backend tương thích.

**Bài 3.** Vì sao không thể đặt `location /api/` trong `stream {}`?

*Gợi ý:* Stream proxy xử lý byte TCP, không parse HTTP URI. Dùng HTTP module nếu cần routing theo path/header.

**Bài 4.** `proxy_timeout 5m` có nghĩa mọi TCP connection sẽ đóng sau đúng 5 phút?

*Gợi ý:* Không. Nó là khoảng giữa các lần đọc/ghi liên tiếp; hoạt động truyền dữ liệu sẽ reset khoảng này.

**Bài 5.** `proxy_connect_timeout` khác `proxy_timeout` ở điểm nào?

*Gợi ý:* Một cái giới hạn thời gian thiết lập kết nối upstream; cái còn lại giới hạn khoảng idle giữa các thao tác đọc/ghi trong session.

**Bài 6.** Backend không hỗ trợ PROXY protocol nhưng Nginx bật `proxy_protocol on`. Điều gì có thể xảy ra?

*Gợi ý:* Backend nhận metadata header thay vì byte protocol mong đợi và có thể báo lỗi handshake/protocol malformed.

**Bài 7.** `listen 9100 proxy_protocol` có cho phép client TCP thông thường kết nối không?

*Gợi ý:* Listener mong đợi PROXY protocol header từ peer phía trước. Client không gửi header có thể bị parse lỗi; chỉ bật khi ingress tin cậy gửi protocol này.

**Bài 8.** TLS passthrough có cho phép Nginx đọc `Host` hoặc `/api/` không?

*Gợi ý:* Không. Nginx chỉ chuyển TLS ciphertext; SNI preread có thể đọc metadata ClientHello nhưng không giải mã HTTP.

**Bài 9.** `proxy_ssl on` đã đủ để xác minh certificate backend chưa?

*Gợi ý:* Chưa. Cần bật `proxy_ssl_verify on` và cấu hình CA tin cậy, SNI/server name phù hợp.

**Bài 10.** Một upstream duy nhất bị down. `max_fails=2 fail_timeout=10s` có tự chuyển request sang server khác không?

*Gợi ý:* Không có peer thay thế nên không thể failover. Passive failure parameters không tạo backend dự phòng.

**Bài 11.** Vì sao Stream access log không xuất hiện ngay sau khi TCP client kết nối?

*Gợi ý:* Log session thường ghi khi session kết thúc; một tunnel dài có thể chưa có record cho tới khi đóng.

**Bài 12.** Có thể dùng `X-Forwarded-For` để truyền IP client qua TCP stream proxy không?

*Gợi ý:* Không theo cách của HTTP proxy. Stream không tự parse/thêm HTTP headers; dùng PROXY protocol nếu cả hai đầu hỗ trợ.
## 19. Checklist triển khai và kết luận

- [ ] Xác nhận Nginx binary/package có Stream module; kiểm tra `nginx -V` và dynamic module nếu cần.
- [ ] Đặt `stream {}` ở main context, không lồng trong `http {}`.
- [ ] Chọn listener IP/port đúng; tránh wildcard nếu chỉ cần truy cập nội bộ.
- [ ] Khai báo đúng một upstream và xác minh backend thực sự lắng nghe tại địa chỉ/port đã chọn.
- [ ] Dùng `proxy_connect_timeout` cho connect phase và `proxy_timeout` cho khoảng idle giữa I/O.
- [ ] Chọn buffer/socket keepalive sau khi đo; không chỉnh buffer chỉ theo cảm tính.
- [ ] Hiểu backend mặc định nhìn thấy IP nguồn Nginx; chỉ dùng PROXY protocol khi cả hai đầu hỗ trợ.
- [ ] Nếu passthrough TLS, để backend giữ certificate/private key và không kỳ vọng Nginx đọc HTTP.
- [ ] Nếu terminate/re-encrypt TLS ở Stream, bảo vệ server key và bật verify certificate upstream cùng CA/SNI.
- [ ] Nếu dùng SNI preread, xác nhận module riêng được build/nạp và không coi SNI là authentication.
- [ ] Giới hạn listener bằng firewall/security group và allow/deny theo trust boundary.
- [ ] Cấu hình Stream access/error log, bảo vệ log và hiểu record thường xuất hiện khi session đóng.
- [ ] Kiểm tra bằng TCP echo client, thử backend down, kiểm tra error log và kết nối trực tiếp.
- [ ] Chạy `nginx -t` trước reload; xác minh listener mới và chuẩn bị rollback.

**Kết luận:** Nginx Stream TCP proxy nhận một TCP connection từ client, tạo một TCP connection khác tới upstream và chuyển byte hai chiều giữa chúng. Cấu hình cốt lõi là `stream { server { listen ...; proxy_pass ...; }}`; các giới hạn quan trọng gồm module Stream, địa chỉ listener, khả năng kết nối upstream, `proxy_connect_timeout` và `proxy_timeout`. Vì proxy tạo connection mới, backend thường nhìn thấy địa chỉ Nginx; PROXY protocol có thể truyền metadata client khi cả hai đầu hỗ trợ và listener được bảo vệ. Với TLS, cần quyết định rõ passthrough hay termination/re-encryption. Nắm ranh giới TCP này giúp lựa chọn đúng module, tránh áp dụng nhầm directive HTTP và chẩn đoán lỗi theo đúng chặng.

### Tài liệu tham khảo chính thức

- [NGINX — ngx_stream_core_module](https://nginx.org/en/docs/stream/ngx_stream_core_module.html): `stream` context, `listen`, worker connection và biến Stream.
- [NGINX — ngx_stream_proxy_module](https://nginx.org/en/docs/stream/ngx_stream_proxy_module.html): `proxy_pass`, timeout, buffer, PROXY protocol và TLS tới upstream.
- [NGINX — ngx_stream_ssl_module](https://nginx.org/en/docs/stream/ngx_stream_ssl_module.html): TLS termination trong Stream.
- [NGINX — ngx_stream_ssl_preread_module](https://nginx.org/en/docs/stream/ngx_stream_ssl_preread_module.html): đọc SNI/ALPN từ ClientHello mà không kết thúc TLS.
- [NGINX — ngx_stream_access_module](https://nginx.org/en/docs/stream/ngx_stream_access_module.html): allow/deny theo địa chỉ nguồn.
- [NGINX — ngx_stream_log_module](https://nginx.org/en/docs/stream/ngx_stream_log_module.html): Stream access log và log format.
- [NGINX — ngx_stream_upstream_module](https://nginx.org/en/docs/stream/ngx_stream_upstream_module.html): upstream peer và passive failure parameters.
- [NGINX — ngx_stream_upstream_hc_module](https://nginx.org/en/docs/stream/ngx_stream_upstream_hc_module.html): active health checks của NGINX Plus cho Stream upstream.
- [NGINX — ngx_stream_realip_module](https://nginx.org/en/docs/stream/ngx_stream_realip_module.html): tin cậy PROXY protocol từ proxy nguồn và thay địa chỉ client hiệu lực.
- [HAProxy — The PROXY protocol specification](https://www.haproxy.org/download/2.9/doc/proxy-protocol.txt): định dạng metadata kết nối PROXY protocol.
