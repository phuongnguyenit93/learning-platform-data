# Ghi IP client, IP proxy tin cậy và giao thức sử dụng

## 1. Vì sao cần ghi riêng IP client, IP proxy và giao thức?

Khi Nginx nhận request trực tiếp từ client, địa chỉ peer của kết nối thường cũng là địa chỉ client. Nhưng trong kiến trúc có load balancer, CDN, ingress hoặc reverse proxy phía trước, peer TCP mà Nginx nhìn thấy là proxy trung gian. Proxy có thể chuyển tiếp IP client qua header HTTP như X-Forwarded-For hoặc qua PROXY protocol.

Nếu log chỉ ghi một trường IP mà không phân biệt ý nghĩa, người vận hành có thể:
- Nhầm IP load balancer thành IP client cuối cùng.
- Tin nhầm header do client tự gửi và ghi nhận một địa chỉ giả.
- Không biết request ban đầu dùng HTTP hay HTTPS khi TLS kết thúc ở proxy biên.
- Nhầm phiên bản HTTP (HTTP/1.1, HTTP/2) với phiên bản TLS (TLS 1.2, TLS 1.3).
- Nhầm PROXY protocol là giao thức ứng dụng mà client dùng.

Một access log có ích cần ghi được ít nhất: **địa chỉ client hiệu lực**, **địa chỉ peer kết nối trực tiếp**, **scheme ở hop hiện tại**, **phiên bản HTTP**, và **phiên bản TLS nếu kết nối tại hop đó dùng TLS**. Với TCP/UDP proxy trong Nginx Stream, cần ghi thêm giao thức truyền tải mà stream module nhận diện.

```mermaid
flowchart LR
    C["Client<br/>198.51.100.25"]
    P["Trusted proxy / LB<br/>10.0.0.10"]
    N["Nginx"]
    U["Upstream"]
    C -->|"HTTPS, HTTP/2"| P
    P -->|"HTTP/1.1 + X-Forwarded-For"| N
    N --> U
    N -.-> L["Access log<br/>client_ip + proxy_peer_ip<br/>scheme + HTTP + TLS"]
```

Bài thuộc chương **Nhật ký** của module **NETWORK_PROXY_NGINX**. Module thực hành Nginx làm web server và reverse proxy với virtual host, location, upstream, cân bằng tải và TLS/HTTPS; mở rộng sang cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước các backend.

**Mục tiêu học tập:**

- Phân biệt địa chỉ client hiệu lực với địa chỉ peer proxy kết nối trực tiếp.
- Dùng Real IP module với X-Forwarded-For hoặc PROXY protocol từ nguồn tin cậy.
- Ghi riêng scheme, phiên bản HTTP và phiên bản TLS.
- Hiểu sự khác nhau giữa thông tin giao thức ở edge proxy và hop Nginx phía sau.
- Tạo access log có cấu trúc để điều tra request HTTP và phiên TCP/UDP.
- Kiểm thử log với kết nối trực tiếp, trusted proxy và request có header giả mạo.

## 2. Các biến Nginx quan trọng cho địa chỉ và giao thức

Nginx cung cấp các biến khác nhau cho địa chỉ kết nối, HTTP request và TLS session. Không nên gộp chúng vào một trường tên chung là protocol hoặc client IP.

| Biến | Ý nghĩa | Cách dùng |
| --- | --- | --- |
| `$remote_addr` | Địa chỉ client mà Nginx hiện đang sử dụng | Ghi IP client trực tiếp hoặc IP đã được Real IP thay thế |
| `$remote_port` | Cổng nguồn của client hiệu lực | Hỗ trợ đối chiếu socket và log |
| `$realip_remote_addr` | Địa chỉ peer ban đầu trước khi Real IP module thay thế `$remote_addr` | Ghi IP proxy/LB kết nối tới Nginx |
| `$proxy_protocol_addr` | Địa chỉ client được gửi trong PROXY protocol | Ghi IP được proxy truyền ở tầng kết nối |
| `$proxy_protocol_port` | Cổng nguồn được truyền trong PROXY protocol | Đối chiếu phiên TCP |
| `$scheme` | Scheme của request tại Nginx hiện tại: `http` hoặc `https` | Biết hop này nhận request qua HTTP hay HTTPS |
| `$server_protocol` | Phiên bản giao thức HTTP của request, ví dụ `HTTP/1.1` hoặc `HTTP/2.0` | Phân biệt HTTP/1.x và HTTP/2 |
| `$ssl_protocol` | Phiên bản TLS được thương lượng trên kết nối TLS tới Nginx hiện tại | Ghi TLSv1.2, TLSv1.3 khi SSL module hoạt động |
| `$ssl_cipher` | Cipher suite của TLS session tại hop này | Điều tra tương thích và cấu hình TLS |
| `$http_x_forwarded_proto` | Giá trị header X-Forwarded-Proto mà request gửi tới Nginx mang theo | Ghi scheme bên ngoài do proxy khai báo, chỉ tin khi nguồn được xác thực |
| `$protocol` | Trong Stream context, giao thức truyền tải `TCP` hoặc `UDP` | Ghi loại phiên stream |
| `$server_addr` | Địa chỉ local mà request kết nối tới | Đối chiếu listener/interface |

Các biến `$remote_addr`, `$server_protocol` và `$scheme` thuộc ngữ cảnh HTTP; `$protocol` là biến của Stream module. Không dùng `$protocol` để thay thế `$server_protocol` trong HTTP access log.

### Ba câu hỏi khác nhau

- **Client IP là ai?** Dùng `$remote_addr` sau khi Real IP xử lý đúng trust boundary.
- **Ai đã kết nối TCP trực tiếp tới Nginx?** Dùng `$realip_remote_addr` khi Real IP module có mặt.
- **Request dùng giao thức nào?** Với HTTP, ghi `$scheme`, `$server_protocol` và `$ssl_protocol`; với Stream, ghi `$protocol`.

## 3. Kết nối trực tiếp: remote_addr là địa chỉ peer

Nếu client kết nối thẳng tới Nginx, không có proxy trung gian và không cấu hình Real IP rewrite, `$remote_addr` thường là IP của client kết nối. Ví dụ:

```nginx
http {
    log_format direct_access
        '$remote_addr:$remote_port '
        'scheme=$scheme http=$server_protocol '
        'tls=$ssl_protocol "$request_method $uri" status=$status';

    server {
        listen 8080;
        server_name app.example.test;

        access_log /var/log/nginx/direct-access.log direct_access;

        location / {
            proxy_pass http://app_backend;
        }
    }
}
```

Log có thể cho biết:
- IP/cổng client.
- Request được gửi tới Nginx bằng HTTP hay HTTPS.
- HTTP version của request.
- TLS version nếu listener này thực sự kết thúc TLS.

Nếu server chỉ listen HTTP thì trường TLS có thể rỗng. Trong log format production, nên chuẩn hóa giá trị rỗng thành dấu gạch ngang để phân biệt rõ với dữ liệu bị thiếu.

`$remote_addr` chỉ là địa chỉ peer đáng tin cậy khi kết nối trực tiếp hoặc khi trust proxy đã được cấu hình đúng. Nếu Nginx đứng sau LB, giá trị ban đầu thường là IP của LB.

## 4. Nhận IP client qua X-Forwarded-For từ trusted proxy

`X-Forwarded-For` (XFF) thường chứa chuỗi địa chỉ client và các proxy đã chuyển tiếp request. Nginx không tự động tin header này. Phải khai báo proxy nào được phép cung cấp địa chỉ client bằng Real IP module.

Ví dụ chỉ tin hai load balancer:

```nginx
http {
    set_real_ip_from 10.0.0.10;
    set_real_ip_from 10.0.0.11;

    real_ip_header X-Forwarded-For;
    real_ip_recursive on;

    server {
        listen 8080;
        server_name app.example.test;

        location / {
            proxy_pass http://app_backend;
        }
    }
}
```

Ý nghĩa:

- `set_real_ip_from` khai báo IP/CIDR của proxy được phép cung cấp địa chỉ client.
- `real_ip_header X-Forwarded-For` chọn header chứa chuỗi địa chỉ.
- `real_ip_recursive on` yêu cầu Nginx đi qua chuỗi địa chỉ tin cậy và chọn địa chỉ không đáng tin cậy cuối cùng.
- `$remote_addr` sau khi xử lý chứa địa chỉ client hiệu lực.
- `$realip_remote_addr` giữ địa chỉ peer ban đầu, thường là LB kết nối trực tiếp tới Nginx.

Nếu `real_ip_recursive` tắt, Nginx sử dụng địa chỉ cuối cùng trong header khi peer kết nối thuộc nhóm trusted. Khi bật recursive, Nginx bỏ qua các hop được tin cậy và tìm địa chỉ không tin cậy cuối cùng trong chuỗi. Chọn chế độ dựa trên cách LB ghi XFF và số proxy hop thực tế.

### Trust boundary phải được bảo vệ ở network layer

Chỉ khai báo địa chỉ LB do tổ chức kiểm soát. Không cấu hình:

```nginx
# Không an toàn: mọi peer đều được phép cung cấp địa chỉ client.
set_real_ip_from 0.0.0.0/0;
set_real_ip_from ::/0;
```

Nếu client Internet có thể kết nối trực tiếp tới Nginx và peer của nó nằm trong trusted CIDR quá rộng, client có thể tự đặt XFF để giả mạo địa chỉ. Hãy dùng firewall/security group để chỉ cho phép proxy thật kết nối tới listener nội bộ, và bảo đảm proxy biên ghi đè hoặc làm sạch XFF do client gửi.

Không dùng `$http_x_forwarded_for` làm client IP chính trong log. Đó là giá trị header thô; nó có thể chứa nhiều hop, giá trị do client thêm vào hoặc dữ liệu không đáng tin. Hãy log `$remote_addr` sau Real IP và ghi riêng peer ban đầu.

## 5. Ghi cả client IP và proxy peer IP

Khi Real IP module thay thế địa chỉ, hai trường này trả lời hai câu hỏi khác nhau:

```nginx
log_format proxy_identity
    '$remote_addr client_ip '
    '$realip_remote_addr proxy_peer_ip '
    '"$request_method $uri" status=$status';
```

Ví dụ kết quả minh họa:

```text
198.51.100.25 client_ip 10.0.0.10 proxy_peer_ip "GET /products" status=200
```

Trong đó:
- `198.51.100.25` là IP client mà proxy chuyển tiếp và Real IP module xác định.
- `10.0.0.10` là IP peer trực tiếp mở kết nối tới Nginx.

Nếu Nginx nhận request trực tiếp, hai giá trị có thể giống nhau. Nếu không dùng Real IP module, biến `$realip_remote_addr` không khả dụng trong bản build đó; chỉ log `$remote_addr` hoặc bật module đúng cách trước khi tham chiếu biến.

Real IP module không được build mặc định trong mọi binary. Kiểm tra tùy chọn build:

```bash
nginx -V 2>&1
```

Tìm cờ `--with-http_realip_module`. Nếu thiếu, cài package phù hợp hoặc build Nginx có module này trước khi dùng các directive/biến HTTP Real IP. Không giả định thêm directive vào config sẽ tự cài module.

## 6. Ghi địa chỉ khi dùng PROXY protocol

Một số load balancer truyền metadata địa chỉ ở tầng kết nối bằng PROXY protocol. Đây không phải header HTTP; nó được gửi trước dữ liệu ứng dụng trên socket. Listener Nginx phải khai báo `proxy_protocol` để đọc metadata đó.

Ví dụ:

```nginx
http {
    server {
        listen 10.0.0.20:8080 proxy_protocol;

        set_real_ip_from 10.0.0.10;
        real_ip_header proxy_protocol;

        access_log /var/log/nginx/proxy-protocol.log proxy_identity;

        location / {
            proxy_pass http://app_backend;
        }
    }
}
```

Trong cấu hình này:

- Load balancer có IP `10.0.0.10` và được phép kết nối tới listener.
- PROXY protocol truyền địa chỉ client ban đầu.
- `real_ip_header proxy_protocol` cho Real IP module dùng metadata đó để cập nhật `$remote_addr`.
- `$realip_remote_addr` giữ peer thực sự kết nối, tức địa chỉ load balancer.
- `$proxy_protocol_addr` và `$proxy_protocol_port` có thể ghi trực tiếp địa chỉ/cổng client do PROXY header cung cấp.

Nếu muốn ghi thêm địa chỉ/cổng từ PROXY header, khai báo log format sau trong `http` context **trước server block** ở trên, rồi đổi directive `access_log` thành `access_log /var/log/nginx/proxy-protocol.log proxy_protocol_audit;`:

```nginx
log_format proxy_protocol_audit
    '$remote_addr client_ip '
    '$realip_remote_addr proxy_peer_ip '
    '$proxy_protocol_addr proxy_protocol_client '
    '$proxy_protocol_port proxy_protocol_client_port';
```

**Quan trọng:** chỉ bật listener PROXY protocol cho nguồn LB đã cấu hình gửi đúng định dạng và giới hạn bằng firewall/security group. Client HTTP/TCP thông thường không gửi PROXY header; kết nối trực tiếp vào listener này có thể bị lỗi hoặc bị diễn giải sai. Không mở listener này public cho Internet.

## 7. Phân biệt scheme, HTTP version và TLS version

Ba biến sau mô tả ba lớp khác nhau:

| Trường | Ví dụ | Trả lời câu hỏi |
| --- | --- | --- |
| `$scheme` | `https` | Request tới Nginx qua HTTP hay HTTPS? |
| `$server_protocol` | `HTTP/2.0` | Request dùng phiên bản HTTP nào? |
| `$ssl_protocol` | `TLSv1.3` | TLS session tới Nginx thương lượng phiên bản nào? |

Ví dụ một request HTTP/2 qua TLS có thể được log như sau:

```text
scheme=https http=HTTP/2.0 tls=TLSv1.3
```

HTTP/2 không phải TLS version; HTTP/2 có thể chạy trên TLS. Tương tự HTTP/1.1 có thể chạy qua TLS hoặc không TLS.

### Khi TLS kết thúc ở load balancer

Giả sử client kết nối HTTPS tới LB, nhưng LB chuyển tiếp request bằng HTTP tới Nginx backend:

- Ở LB/edge: `$scheme` là `https`; `$ssl_protocol` ghi phiên bản TLS giữa client và LB.
- Ở Nginx backend: `$scheme` có thể là `http`; `$ssl_protocol` rỗng vì hop LB → Nginx không dùng TLS.
- Backend có thể nhận `X-Forwarded-Proto: https` do LB đặt; trường này mô tả scheme bên ngoài nếu header đến từ proxy tin cậy.
- `$server_protocol` ở backend là HTTP version mà LB dùng khi gọi backend, không nhất thiết là version client đã dùng tới edge.

Ở proxy biên, cấu hình chuyển tiếp scheme có thể là:

```nginx
location / {
    proxy_set_header X-Forwarded-For $remote_addr;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_pass http://app_backend;
}
```

Proxy biên cần ghi đè header do client gửi bằng giá trị mà nó tự xác định. Backend chỉ tin X-Forwarded-Proto nếu kết nối tới từ proxy nằm trong trust boundary. Không dùng header đó để kết luận TLS đã được thương lượng trực tiếp với backend.

Nếu có nhiều proxy hop, thống nhất cách truyền scheme và ghi log ở edge để giữ lại thông tin TLS/HTTP ban đầu. Không kỳ vọng backend tự khôi phục được TLS version của kết nối đã kết thúc tại LB.

## 8. Tạo access log JSON ghi IP và protocol

Với log có cấu trúc, dùng `log_format` trong `http` context. Thuộc tính `escape=json` giúp escape ký tự đặc biệt trong biến để log không phá vỡ cấu trúc JSON.

Ví dụ:

```nginx
http {
    map $realip_remote_addr $log_proxy_peer {
        default $realip_remote_addr;
        ""      $remote_addr;
    }

    map $ssl_protocol $log_tls_protocol {
        default $ssl_protocol;
        ""      "-";
    }

    map $http_x_forwarded_proto $log_forwarded_proto {
        default $http_x_forwarded_proto;
        ""      "-";
    }

    log_format client_protocol_json escape=json
        '{'
          '"time":"$time_iso8601",'
          '"client_ip":"$remote_addr",'
          '"proxy_peer_ip":"$log_proxy_peer",'
          '"scheme_to_nginx":"$scheme",'
          '"http_version":"$server_protocol",'
          '"tls_version":"$log_tls_protocol",'
          '"forwarded_proto_header":"$log_forwarded_proto",'
          '"method":"$request_method",'
          '"uri":"$uri",'
          '"status":$status,'
          '"request_time":"$request_time",'
          '"upstream_addr":"$upstream_addr",'
          '"upstream_status":"$upstream_status",'
          '"upstream_response_time":"$upstream_response_time"'
        '}';

    server {
        listen 8080;
        server_name app.example.test;

        access_log /var/log/nginx/access-client-protocol.json client_protocol_json;

        location / {
            proxy_pass http://app_backend;
        }
    }
}
```

Các trường:

- `client_ip`: IP hiệu lực sau Real IP.
- `proxy_peer_ip`: peer ban đầu; nếu không có giá trị riêng, map dùng `$remote_addr` làm fallback.
- `scheme_to_nginx`: scheme của hop hiện tại.
- `http_version`: HTTP version của request tại hop hiện tại.
- `tls_version`: TLS version của kết nối tới Nginx; ghi `-` khi không có TLS.
- `forwarded_proto_header`: header scheme do proxy chuyển tiếp; chỉ được xem là đáng tin nếu proxy đã xác thực và làm sạch header.
- `uri`: URI chuẩn hóa không gồm query string, giảm nguy cơ ghi token/secret nằm trong query.
- `upstream_*`: địa chỉ, status và thời gian phản hồi từ backend.

`$ssl_protocol` cần SSL module phù hợp; `$realip_remote_addr` cần Real IP module. Nếu binary thiếu module, bỏ các trường/đoạn map tương ứng hoặc cài binary phù hợp. `escape=json` được hỗ trợ từ Nginx 1.11.8; kiểm tra version nếu đang dùng bản cũ.

Không dùng `$request` hoặc `$request_uri` trong log bảo mật nếu query string có thể chứa access token, reset token, email hoặc dữ liệu nhạy cảm. Nếu cần điều tra query, tạo một log riêng có quyền truy cập và retention chặt hơn.

## 9. Access log, error log và phạm vi kế thừa

`log_format` được khai báo trong `http` context. `access_log` có thể đặt ở `http`, `server` hoặc `location`. Một cấu hình đơn giản:

```nginx
http {
    log_format compact
        '$remote_addr peer=$realip_remote_addr '
        'scheme=$scheme http=$server_protocol tls=$ssl_protocol '
        '"$request_method $uri" status=$status';

    access_log /var/log/nginx/access.log compact;
    error_log  /var/log/nginx/error.log warn;

    server {
        server_name app.example.test;

        location /admin/ {
            access_log /var/log/nginx/admin-access.log compact;
            proxy_pass http://admin_backend;
        }
    }
}
```

Nếu context hiện tại khai báo `access_log`, các cấu hình access_log cấp cha không được kế thừa tại context đó. Vì vậy location `/admin/` trong ví dụ ghi vào file admin riêng; nếu muốn request này đồng thời vào log chung, khai báo cả hai access_log trong location.

`error_log` phục vụ chẩn đoán lỗi ở các mức như `error`, `warn`, `notice`, `info` và `debug`. Error log không dùng `log_format` để tùy biến từng trường như access log. Chỉ bật mức debug khi binary hỗ trợ và có kế hoạch bảo vệ dung lượng/nhạy cảm log.

Nên giữ log format có tên rõ ràng và dùng chung ở các server/location có cùng mục đích để tránh mỗi virtual host ghi địa chỉ/protocol theo một cách khác nhau.

## 10. Ghi TCP/UDP trong Stream context

HTTP access log ghi request ở tầng ứng dụng. Nếu Nginx proxy TCP hoặc UDP bằng Stream module, biến giao thức phù hợp là `$protocol`:

- `TCP` cho listener TCP.
- `UDP` cho listener UDP.

Ví dụ log stream:

```nginx
stream {
    log_format stream_audit
        '$remote_addr client_ip '
        'protocol=$protocol status=$status '
        'sent=$bytes_sent received=$bytes_received '
        'session_time=$session_time';

    access_log /var/log/nginx/stream-access.log stream_audit;

    server {
        listen 9000;
        proxy_pass 10.0.1.20:9000;
    }

    server {
        listen 9001 udp reuseport;
        proxy_pass 10.0.1.21:9001;
    }
}
```

Ở đây `$protocol` ghi TCP hoặc UDP, không phải HTTP/1.1 hay TLSv1.3. `reuseport` giúp các datagram từ cùng địa chỉ/cổng client được xử lý trong cùng session khi có nhiều worker. `$session_time` đo thời gian phiên stream; với UDP, log được ghi theo vòng đời session do Nginx quản lý, không phải một dòng cho từng datagram riêng lẻ.

Ở log Stream cơ bản, `$remote_addr` là địa chỉ client/peer mà Stream nhận được. Chỉ thêm `$realip_remote_addr` khi Stream Real IP module đã được build và cấu hình PROXY protocol để phân biệt client IP với proxy peer.

### Stream nhận client IP qua PROXY protocol

Nếu LB gửi PROXY protocol tới Stream listener:

```nginx
stream {
    log_format stream_proxy_audit
        '$remote_addr client_ip '
        '$realip_remote_addr proxy_peer_ip '
        'protocol=$protocol proxy_addr=$proxy_protocol_addr '
        'sent=$bytes_sent received=$bytes_received';

    server {
        listen 10.0.0.20:9000 proxy_protocol;

        set_real_ip_from 10.0.0.10;
        access_log /var/log/nginx/stream-proxy.log stream_proxy_audit;
        proxy_pass 10.0.1.20:9000;
    }
}
```

Cần Stream module và Stream Real IP module tương ứng. Trong Stream, `listen ... proxy_protocol` bật việc đọc metadata và `set_real_ip_from` xác định peer được tin cậy; Stream Real IP không dùng directive `real_ip_header` như HTTP module. Trên nhiều bản build, các module này không được bật mặc định; kiểm tra `nginx -V`, ví dụ các cờ `--with-stream` và `--with-stream_realip_module`. Chỉ tin địa chỉ LB cụ thể và firewall listener; PROXY protocol không phải dữ liệu có thể nhận an toàn từ mọi client.

## 11. Lab: ghi IP client, proxy peer và protocol qua hai hop

Lab mô phỏng một Nginx front proxy chuyển request tới Nginx backend. Front ghi đè XFF và X-Forwarded-Proto; backend tin peer loopback làm proxy. Binding backend vào loopback ngăn truy cập từ máy khác, nhưng **không** ngăn process khác trên cùng host kết nối trực tiếp và giả mạo XFF. Vì vậy chỉ dùng trust loopback trong lab cô lập; production nên dùng địa chỉ private dành riêng cho proxy, firewall/security group hoặc Unix socket với quyền truy cập được kiểm soát.

### Bước 1 — chuẩn bị hai server block

Thêm các cấu hình sau vào một `http` context hiện có. Không tạo một khối `http` thứ hai nếu file cấu hình đã có khối đó:

```nginx
http {
    map $realip_remote_addr $log_proxy_peer {
        default $realip_remote_addr;
        ""      $remote_addr;
    }

    map $ssl_protocol $log_tls_protocol {
        default $ssl_protocol;
        ""      "-";
    }

    log_format client_audit
        '$remote_addr client_ip '
        '$log_proxy_peer proxy_peer_ip '
        'scheme=$scheme http=$server_protocol tls=$log_tls_protocol '
        'forwarded_proto=$http_x_forwarded_proto '
        '"$request_method $uri" status=$status';

    # Backend: chỉ listen loopback trong lab; local process khác vẫn có thể kết nối.
    server {
        listen 127.0.0.1:8080;
        server_name backend-log-lab;

        set_real_ip_from 127.0.0.1;
        real_ip_header X-Forwarded-For;
        real_ip_recursive on;

        access_log /tmp/nginx-backend-audit.log client_audit;

        location / {
            return 200 "backend ok\n";
        }
    }

    # Front: không tin XFF do client gửi; ghi đè bằng peer mà front nhìn thấy.
    server {
        listen 127.0.0.1:8081;
        server_name front-log-lab;

        access_log /tmp/nginx-front-audit.log client_audit;

        location / {
            proxy_set_header Host $host;
            proxy_set_header X-Forwarded-For $remote_addr;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_pass http://127.0.0.1:8080;
        }
    }
}
```

Nếu cấu hình này được include từ bên trong `http` hiện có, chỉ chép phần `map`, `log_format` và hai `server` vào đúng context; không lồng thêm khối `http`.

### Bước 2 — kiểm tra và reload

```bash
sudo nginx -t
sudo nginx -T
sudo systemctl reload nginx
```

Xác nhận Nginx nghe hai cổng loopback 8080 và 8081. Backend chỉ bind loopback trong lab; không mở cổng backend ra interface public.

### Bước 3 — gửi request qua front proxy

```bash
curl -i http://127.0.0.1:8081/health
curl -i -H 'X-Forwarded-For: 203.0.113.99' http://127.0.0.1:8081/products
```

Front proxy ghi đè XFF bằng `$remote_addr` mà nó tự nhận diện. Vì vậy header giả do curl gửi không được chuyển tiếp thành client IP giả. Listener lab chỉ bind loopback nên client IP trong thử nghiệm cùng máy thường là `127.0.0.1` hoặc `::1`. Nếu cần thử từ host khác, đổi listener sang địa chỉ private phù hợp và giới hạn nguồn bằng firewall trước khi gửi request.

### Bước 4 — đọc hai access log

```bash
tail -f /tmp/nginx-front-audit.log
tail -f /tmp/nginx-backend-audit.log
```

Ở front, client_ip là địa chỉ kết nối tới front; proxy_peer_ip có thể giống client_ip vì front không dùng Real IP rewrite. Ở backend, client_ip là địa chỉ được front chuyển tiếp và được Real IP module xác định; proxy_peer_ip là loopback của front proxy.

Với request HTTP trong lab, scheme là `http` và TLS version là `-`. Nếu front có TLS listener và terminate HTTPS, log ở front ghi `scheme=https` cùng TLS version đã thương lượng. Backend vẫn có thể ghi `scheme=http` nhưng forwarded_proto là `https` vì front đặt header đó.

### Bước 5 — kiểm tra trust boundary

- Thử gửi XFF giả tới front và xác minh front ghi đè header.
- Chỉ gửi request kiểm thử qua front ở cổng 8081; không coi loopback là ranh giới bảo mật giữa các process trên cùng host.
- Nếu backend có thể truy cập từ Internet, sửa firewall/listener trước khi dùng Real IP trust.
- Thử request qua IPv4 và IPv6 nếu production có cả hai.
- Với PROXY protocol, thực hiện lab riêng với LB/client tương thích; không gửi header PROXY tùy tiện bằng HTTP curl.

### Bước 6 — hoàn nguyên

Xóa hai server block lab và log thử nghiệm nếu không còn dùng, chạy `nginx -t` rồi reload. Không giữ listener, trust CIDR hoặc file log thử nghiệm trong production khi chưa có yêu cầu vận hành.

## 12. Chẩn đoán lỗi logging IP và protocol

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
| --- | --- | --- |
| Log chỉ hiện IP load balancer | Chưa cấu hình Real IP hoặc trust proxy sai | Kiểm tra set_real_ip_from, real_ip_header, firewall và XFF |
| Client có thể tự giả mạo IP trong log | Tin header từ peer không đáng tin hoặc trust CIDR quá rộng | Thu hẹp trusted CIDR; proxy biên ghi đè XFF |
| client_ip và proxy_peer_ip giống nhau | Kết nối trực tiếp, Real IP chưa rewrite hoặc không có proxy | Kiểm tra kiến trúc thực tế và log tại đúng hop |
| $realip_remote_addr báo unknown variable | Real IP module không được build | Kiểm tra nginx -V và package/binary |
| $proxy_protocol_addr rỗng | Listener không nhận PROXY protocol hoặc LB không gửi header | Kiểm tra listen ... proxy_protocol và cấu hình LB |
| Nginx báo lỗi khi client kết nối vào listener PROXY | Client không gửi PROXY header hoặc listener public bị gọi trực tiếp | Chỉ mở listener cho proxy tương thích; giới hạn nguồn bằng firewall |
| scheme=http nhưng client truy cập HTTPS | TLS kết thúc ở load balancer trước Nginx | Ghi forwarded proto từ proxy tin cậy và log TLS tại edge |
| TLS version là dấu gạch ngang | Hop hiện tại không dùng TLS hoặc SSL module/biến không có | Kiểm tra listener SSL và nginx -V |
| HTTP version ở backend khác client | Proxy tạo request mới tới upstream bằng HTTP version khác | Ghi log ở edge nếu cần HTTP version ban đầu; ghi rõ từng hop |
| HTTP/2 bị ghi nhầm là TLS 1.2 | Nhầm $server_protocol với $ssl_protocol | Ghi hai trường riêng |
| X-Forwarded-Proto không đáng tin | Header do client tự gửi hoặc proxy không làm sạch | Chỉ dùng header từ peer tin cậy; edge ghi đè giá trị |
| Stream log không có TCP/UDP protocol | Đang dùng HTTP log format hoặc Stream module chưa được bật | Dùng log_format trong stream và kiểm tra nginx -V |
| Log JSON lỗi định dạng | Không dùng escape=json hoặc trường có dữ liệu không được escape | Dùng log_format escape=json và parse kiểm thử |
| Log location bị thiếu dòng | access_log ở location con ghi đè cấu hình cấp cha | Khai báo các access_log cần giữ ngay tại context con |
| Log chứa token/query nhạy cảm | Ghi $request hoặc $request_uri | Ưu tiên $uri và không log Authorization/cookie/token |

### Trình tự khoanh vùng

1. Xác định request được log tại edge, LB hay Nginx backend.
2. Xác nhận peer TCP thực tế và trusted CIDR.
3. Kiểm tra Real IP module cùng header/protocol được dùng để thay địa chỉ.
4. Đối chiếu $remote_addr, $realip_remote_addr và $proxy_protocol_addr.
5. Kiểm tra scheme, HTTP version, TLS version hoặc Stream protocol theo đúng context.
6. Xem log_format, access_log inheritance, quyền file và rotation.
7. Chạy nginx -t, reload và thử request trực tiếp cũng như qua trusted proxy.

## 13. Bài tập tự kiểm tra và đáp án gợi ý

**Bài 1.** Khi Nginx nhận request trực tiếp, $remote_addr thường đại diện cho địa chỉ nào?

*Gợi ý:* Địa chỉ peer của kết nối client tới Nginx.

**Bài 2.** Sau khi Real IP module thay $remote_addr bằng client IP, biến nào giữ địa chỉ peer ban đầu?

*Gợi ý:* $realip_remote_addr.

**Bài 3.** Có nên dùng X-Forwarded-For trực tiếp làm client IP trong log không?

*Gợi ý:* Không. Đây là header thô có thể bị giả mạo; hãy dùng Real IP module và log $remote_addr sau khi trust proxy được cấu hình đúng.

**Bài 4.** real_ip_recursive on có tác dụng gì?

*Gợi ý:* Khi chuỗi XFF đi qua nhiều proxy trusted, Nginx tìm địa chỉ không đáng tin cậy cuối cùng thay vì lấy mù một giá trị trong header.

**Bài 5.** Vì sao không dùng set_real_ip_from 0.0.0.0/0?

*Gợi ý:* Mọi peer có thể được tin là proxy và giả mạo địa chỉ client.

**Bài 6.** $scheme=https có đồng nghĩa HTTP/2 không?

*Gợi ý:* Không. Scheme mô tả HTTP/HTTPS; $server_protocol mới ghi HTTP version.

**Bài 7.** $ssl_protocol và $server_protocol khác nhau thế nào?

*Gợi ý:* Một biến ghi TLS version; biến còn lại ghi HTTP version.

**Bài 8.** Nếu TLS kết thúc ở LB và LB gọi backend bằng HTTP, backend sẽ thấy gì?

*Gợi ý:* $scheme có thể là http và $ssl_protocol rỗng; X-Forwarded-Proto có thể là https nếu LB ghi header tin cậy.

**Bài 9.** PROXY protocol có phải là HTTP header không?

*Gợi ý:* Không. Đây là metadata được gửi ở tầng kết nối trước dữ liệu ứng dụng.

**Bài 10.** Trong Stream context, biến nào ghi TCP hoặc UDP?

*Gợi ý:* $protocol.

**Bài 11.** Vì sao cần log tại edge nếu muốn biết HTTP version và TLS version client dùng tới load balancer?

*Gợi ý:* Backend nhận request mới do proxy tạo; HTTP/TLS ở hop backend có thể khác kết nối client ban đầu.

**Bài 12.** Vì sao nên dùng $uri thay cho $request trong log bảo mật?

*Gợi ý:* $request có thể chứa query string và token; $uri không chứa query string.

## 14. Checklist triển khai và kết luận

- [ ] Xác định log được ghi tại edge, load balancer hay Nginx backend.
- [ ] Ghi $remote_addr làm client IP hiệu lực sau Real IP.
- [ ] Ghi $realip_remote_addr để biết peer proxy ban đầu khi module hỗ trợ.
- [ ] Chỉ tin X-Forwarded-For từ trusted CIDR và firewall giới hạn đúng proxy.
- [ ] Bảo đảm proxy biên ghi đè/làm sạch XFF do client gửi.
- [ ] Nếu dùng PROXY protocol, bật listener tương ứng và chỉ nhận từ LB tin cậy.
- [ ] Ghi $scheme, $server_protocol và $ssl_protocol thành ba trường riêng.
- [ ] Ghi X-Forwarded-Proto như metadata của proxy, không nhầm với TLS tại backend.
- [ ] Với TCP/UDP, dùng Stream log format và biến $protocol.
- [ ] Dùng escape=json cho log JSON và tránh ghi query/token/Authorization.
- [ ] Kiểm tra module bằng nginx -V và cấu hình đã nạp bằng nginx -T.
- [ ] Rà access_log inheritance, error_log level, quyền truy cập và thời hạn lưu log.
- [ ] Kiểm thử direct request, trusted proxy, header giả mạo, IPv4/IPv6 và TLS termination.

**Kết luận:** Log IP chính xác đòi hỏi phân biệt client IP hiệu lực với peer proxy trực tiếp. Real IP module chỉ thay $remote_addr khi request đến từ trusted proxy đã khai báo; $realip_remote_addr giữ peer ban đầu, còn PROXY protocol cung cấp metadata địa chỉ ở tầng kết nối. Giao thức cũng phải được ghi theo từng lớp: $scheme cho HTTP/HTTPS, $server_protocol cho HTTP version, $ssl_protocol cho TLS version và $protocol cho TCP/UDP trong Stream. Khi TLS kết thúc ở load balancer, backend chỉ thấy giao thức của hop LB → Nginx; muốn biết giao thức client dùng ở edge, phải ghi log tại edge và chỉ tin X-Forwarded-Proto do proxy kiểm soát.

### Tài liệu tham khảo chính thức

- [NGINX — ngx_http_realip_module](https://nginx.org/en/docs/http/ngx_http_realip_module.html): trusted proxy, X-Forwarded-For, PROXY protocol và biến địa chỉ.
- [NGINX — ngx_http_log_module](https://nginx.org/en/docs/http/ngx_http_log_module.html): log_format, escape=json và access_log.
- [NGINX — Embedded Variables](https://nginx.org/en/docs/varindex.html): $remote_addr, $scheme, $server_protocol, $ssl_protocol và biến HTTP.
- [NGINX — ngx_stream_core_module](https://nginx.org/en/docs/stream/ngx_stream_core_module.html): Stream logging, protocol TCP/UDP và PROXY listener.
- [NGINX — ngx_stream_realip_module](https://nginx.org/en/docs/stream/ngx_stream_realip_module.html): Real IP trong Stream context.
- [NGINX — ngx_stream_log_module](https://nginx.org/en/docs/stream/ngx_stream_log_module.html): log_format và access_log cho TCP/UDP.
- [HAProxy — The PROXY protocol specification](https://www.haproxy.org/download/2.9/doc/proxy-protocol.txt): định dạng metadata địa chỉ qua PROXY protocol.
