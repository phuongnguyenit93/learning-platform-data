# Quan sát kết nối dài của WebSocket, gRPC và stream

## 1. Vì sao kết nối dài cần cách quan sát riêng?

Trong chương **Quan sát hệ thống** của module **NETWORK_PROXY_NGINX**, người học thực hành cấu hình Nginx làm web server và reverse proxy với virtual host, location, upstream, cân bằng tải và TLS/HTTPS. Phạm vi module còn mở rộng sang cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước các backend.

Các request HTTP thông thường thường kết thúc sau khi server trả response. Với WebSocket, gRPC streaming và TCP/UDP proxy qua module stream, một kết nối hoặc phiên có thể tồn tại nhiều phút, nhiều giờ, thậm chí lâu hơn. Người vận hành cần trả lời các câu hỏi khác:

- Có bao nhiêu kết nối hoặc phiên đang hoạt động?
- Một kết nối tồn tại bao lâu và kết thúc vì lý do gì?
- Có bao nhiêu WebSocket đang mở, bao nhiêu RPC đang chạy đồng thời?
- Backend có trả dữ liệu đều đặn hay bị ngừng gửi?
- Kết nối bị đóng do timeout, client rời đi, backend lỗi hay worker hết tài nguyên?
- Nginx đang có đủ connection slot, file descriptor, memory và băng thông không?
- Một HTTP/2 connection đang mang bao nhiêu RPC stream?
- Access log chưa xuất hiện vì request vẫn mở hay vì logging bị lỗi?

Chỉ xem HTTP status hoặc số lượng TCP connection không đủ để trả lời tất cả. Cần kết hợp số liệu Nginx, metrics của ứng dụng, access log khi phiên kết thúc, error log, trace và số liệu hệ điều hành.

Sau bài này, bạn có thể:

1. Phân biệt TCP connection, HTTP request, WebSocket session, HTTP/2 stream, gRPC RPC và Nginx stream session.
2. Quan sát trạng thái kết nối tổng hợp bằng stub_status.
3. Theo dõi WebSocket handshake, thời lượng, lưu lượng, ping/pong và reconnect.
4. Theo dõi gRPC RPC duration, status, deadline, cancellation và message stream.
5. Ghi log phiên TCP/UDP bằng module stream.
6. Hiểu vì sao access log của kết nối dài chỉ xuất hiện khi request/session kết thúc.
7. Phân biệt HTTP status với gRPC status trong trailer.
8. Cấu hình timeout theo khoảng I/O thay vì nhầm thành giới hạn tổng thời lượng.
9. Theo dõi worker_connections, file descriptor, memory và upstream.
10. Thiết kế dashboard, alert và quy trình điều tra cho kết nối dài.

## 2. Phân biệt connection, request, stream và session

Các khái niệm này liên quan nhưng không đồng nghĩa. Nếu dashboard dùng chung một tên "connections" cho tất cả, người vận hành dễ đếm sai tải thực tế.

| Khái niệm | Mô tả | Ví dụ |
| --- | --- | --- |
| TCP connection | Kênh truyền giữa hai endpoint TCP | Client kết nối tới Nginx cổng 443 |
| HTTP request | Một request HTTP được xử lý và có response | GET /api/status |
| WebSocket session | Kết nối được nâng cấp từ HTTP thành kênh hai chiều | Một người dùng mở live chat |
| HTTP/2 connection | Một kết nối TCP/TLS mang nhiều HTTP/2 stream | Một trình duyệt gửi nhiều request trên cùng socket |
| HTTP/2 stream | Một luồng request/response độc lập bên trong HTTP/2 connection | Một gRPC method call |
| gRPC RPC | Một lần gọi method RPC; có thể unary hoặc streaming | Một RPC server-streaming gửi nhiều message |
| Nginx stream session | Phiên TCP/UDP được module stream proxy xử lý | Nginx chuyển tiếp TCP tới database proxy |

### 2.1. WebSocket: một kết nối có nhiều message

WebSocket bắt đầu bằng HTTP handshake. Khi upstream chấp nhận protocol switch bằng status 101, Nginx chuyển sang tunnel hai chiều giữa client và backend. Các message WebSocket tiếp tục đi trên kết nối đó cho tới khi một bên đóng hoặc kết nối bị lỗi.

Một WebSocket session có thể truyền hàng nghìn message. Nginx access log thường ghi một request handshake, không ghi từng WebSocket frame. Vì vậy:

- Số dòng access log không bằng số message.
- HTTP status 101 cho biết handshake đã chuyển protocol thành công.
- Số lượng WebSocket đang mở cần được đo bằng connection gauge ở ứng dụng hoặc một nguồn metrics phù hợp.
- Message count, ping/pong RTT và close code cần được ghi ở tầng WebSocket server/client instrumentation.

### 2.2. gRPC: một HTTP/2 connection có nhiều RPC

gRPC chạy trên HTTP/2. Một client có thể dùng một HTTP/2 connection để truyền nhiều RPC đồng thời. Mỗi RPC là một HTTP/2 stream; một RPC streaming còn có thể truyền nhiều message trước khi hoàn tất.

Do đó:

- TCP connection count không phải RPC count.
- Một RPC server-streaming có thể kéo dài lâu dù chỉ có một HTTP/2 stream.
- Một HTTP/2 connection có thể chứa nhiều RPC cùng lúc.
- Metrics cần đếm RPC và message ở tầng gRPC, không suy ra từ số socket.

### 2.3. TCP/UDP qua Nginx stream

Module stream hoạt động ở tầng transport, chuyển tiếp TCP hoặc UDP mà không cần hiểu HTTP method, URL hay gRPC method. Log của stream ghi một phiên theo cách module định nghĩa, gồm protocol, byte, thời gian phiên và upstream.

Stream session không đồng nghĩa HTTP request. Biến `$status` trong stream log là trạng thái phiên stream, không phải HTTP status code.

### 2.4. Mô hình quan sát theo tầng

```mermaid
flowchart TD
    C["Client"] --> N["Nginx"]
    N -->|HTTP Upgrade| W["WebSocket backend"]
    N -->|HTTP/2 + gRPC| G["gRPC backend"]
    N -->|TCP / UDP| S["Stream upstream"]

    N --> H["Nginx metrics and logs"]
    W --> A["Application metrics: sessions, messages, close codes"]
    G --> B["RPC metrics: duration, grpc status, messages"]
    S --> D["Stream access log and OS socket metrics"]

    H --> O["Metrics / logs / traces collector"]
    A --> O
    B --> O
    D --> O
```

Nginx quan sát tốt handshake, kết nối upstream, byte, thời gian và lỗi proxy. Ứng dụng biết nội dung ở tầng message/RPC và lý do nghiệp vụ kết thúc phiên. Hệ điều hành cung cấp góc nhìn socket, file descriptor, memory và network.

## 3. Quan sát WebSocket

### 3.1. Handshake và trạng thái tunnel

WebSocket proxying dùng cơ chế protocol switch của HTTP/1.1. Header `Upgrade` và `Connection` là hop-by-hop headers, vì vậy Nginx phải chuyển tiếp chúng một cách tường minh tới upstream.

Ví dụ:

```nginx
http {
    map $http_upgrade $connection_upgrade {
        default upgrade;
        ''      close;
    }

    upstream websocket_backend {
        server 127.0.0.1:9001;
    }

    server {
        listen 443 ssl;
        server_name ws.example.test;

        ssl_certificate     /etc/nginx/tls/ws/fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/ws/privkey.pem;

        location /ws/ {
            proxy_pass http://websocket_backend;

            # Khai báo rõ để tương thích các phiên bản Nginx cũ.
            proxy_http_version 1.1;
            proxy_set_header Upgrade $http_upgrade;
            proxy_set_header Connection $connection_upgrade;

            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_set_header X-Request-ID $request_id;

            proxy_read_timeout 75s;
            proxy_send_timeout 75s;
        }
    }
}
```

Nếu handshake thành công, response thường là `101 Switching Protocols`. Nếu không thành công, kiểm tra:

- Client có gửi `Upgrade: websocket` và `Connection: Upgrade` không.
- Nginx có chuyển hai header tới upstream không.
- Backend có chấp nhận đúng path và origin không.
- TLS/certificate và virtual host có đúng không.
- Upstream có trả status 101 không.
- Firewall hoặc load balancer phía trước có hỗ trợ kết nối kéo dài không.

### 3.2. Access log của WebSocket xuất hiện khi nào?

Nginx HTTP access log ghi request trong location nơi xử lý kết thúc. Với WebSocket, request handshake chuyển thành tunnel và chỉ hoàn tất khi tunnel đóng. Vì vậy, dòng access log có thể chỉ xuất hiện sau khi client hoặc backend đóng kết nối.

Đây là hành vi quan trọng khi điều tra:

- Một WebSocket đang mở lâu có thể chưa có dòng access log tương ứng.
- Dashboard không thể dùng số dòng access log trong phút vừa qua để suy ra số session đang mở.
- Sau khi kết nối đóng, `$status` thường cho thấy kết quả handshake, chẳng hạn 101; `$request_time` có thể phản ánh khoảng thời gian xử lý tunnel đến lúc log được ghi.
- Access log không cung cấp message count, close reason hay ping/pong RTT.

Để hiển thị session đang mở theo thời gian thực, cần application gauge hoặc một hệ thống metrics riêng. Log cuối phiên dùng để điều tra lịch sử và thời lượng.

### 3.3. Những metrics nên thu thập

| Metric | Ý nghĩa | Nguồn phù hợp |
| --- | --- | --- |
| Active WebSocket sessions | Số session đang mở | WebSocket server |
| Handshake attempts | Số lần client yêu cầu nâng cấp | Nginx access log / application |
| Handshake success | Số handshake thành công, thường nhận 101 | Nginx access log |
| Handshake failure | Số handshake bị từ chối hoặc lỗi | Nginx và application |
| Session duration | Thời gian một session tồn tại | Application histogram; Nginx request_time là tín hiệu bổ sung |
| Messages sent/received | Số message hai chiều | WebSocket application |
| Bytes sent/received | Lưu lượng message | Application và Nginx |
| Ping/pong RTT | Độ trễ heartbeat | WebSocket application/client |
| Close code/reason | Lý do protocol đóng kết nối | WebSocket application |
| Reconnect rate | Tốc độ client kết nối lại | Application/client telemetry |
| Upstream connect failures | Lỗi thiết lập kết nối tới backend | Nginx error/access log |

Không dùng IP, user ID, session ID hoặc connection ID làm metric label có cardinality cao. Nếu cần điều tra một client cụ thể, giữ định danh trong log có kiểm soát quyền truy cập.

### 3.4. Timeout và heartbeat

Nginx mặc định đóng kết nối nếu upstream không truyền dữ liệu trong khoảng `proxy_read_timeout` (mặc định 60 giây). Đây là timeout giữa hai lần đọc liên tiếp từ upstream, không phải giới hạn tổng thời lượng WebSocket session.

Nếu ứng dụng cần session idle lâu hơn, có thể:

- Tăng `proxy_read_timeout` theo chính sách.
- Cấu hình backend gửi WebSocket Ping frame định kỳ.
- Theo dõi Ping/Pong để phát hiện client đã mất kết nối.
- Chọn khoảng heartbeat ngắn hơn timeout, có thêm biên an toàn cho jitter và tải.

Ví dụ:

```nginx
location /ws/ {
    proxy_pass http://websocket_backend;
    proxy_http_version 1.1;

    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection $connection_upgrade;

    proxy_read_timeout 5m;
    proxy_send_timeout 5m;
}
```

`proxy_read_timeout` đo khoảng thời gian giữa các lần đọc từ upstream; `proxy_send_timeout` đo khoảng thời gian giữa các lần ghi request tới upstream. Các timeout này không phải bộ đếm tổng thời gian sống của session.

TCP keepalive, WebSocket Ping/Pong và heartbeat của ứng dụng là các cơ chế khác nhau. TCP keepalive kiểm tra trạng thái socket ở tầng hệ điều hành; WebSocket Ping/Pong hoạt động ở tầng protocol; heartbeat ứng dụng có thể xác nhận trạng thái nghiệp vụ. Chọn cơ chế theo mục tiêu cần giám sát.

### 3.5. Ghi log handshake và thời lượng

Có thể ghi các trường HTTP chung:

```nginx
http {
    log_format websocket_diag escape=json
        '{"time":"$time_iso8601",'
        '"request_id":"$request_id",'
        '"client":"$remote_addr",'
        '"method":"$request_method",'
        '"uri":"$uri",'
        '"protocol":"$server_protocol",'
        '"status":$status,'
        '"request_time":$request_time,'
        '"bytes_sent":$bytes_sent,'
        '"upstream_addr":"$upstream_addr",'
        '"upstream_status":"$upstream_status",'
        '"upstream_connect_time":"$upstream_connect_time",'
        '"upstream_response_time":"$upstream_response_time"}';

    server {
        # server configuration...
        access_log /var/log/nginx/websocket-access.json websocket_diag;
    }
}
```

Dùng `$uri` để ghi path, tránh ghi query string có thể chứa token. Các biến upstream giúp biết backend nào được chọn và thời gian kết nối/response. `$request_time` là thời gian xử lý request ở góc nhìn Nginx; với tunnel dài, đọc nó cùng thời điểm log được ghi và metrics ứng dụng.

Không thêm `$http_authorization`, `$http_cookie`, message body hoặc token vào access log. Nginx không giải mã và đếm từng WebSocket frame trong cấu hình proxy thông thường.

## 4. Quan sát gRPC

### 4.1. HTTP/2 connection và RPC stream

gRPC yêu cầu HTTP/2. Một HTTP/2 connection có thể mang nhiều stream đồng thời; mỗi gRPC RPC thường tương ứng một HTTP/2 stream. Với server-streaming, client-streaming hoặc bidirectional-streaming, nhiều message đi qua cùng RPC cho tới khi hoàn tất.

Khi đọc metrics, luôn tách:

- **Connection:** socket TCP/TLS giữa client và Nginx.
- **RPC in-flight:** số method call đang chạy.
- **RPC completed:** số call đã kết thúc.
- **Message count:** số message gửi/nhận trong các RPC streaming.
- **RPC status:** kết quả ở tầng gRPC.

Không suy ra RPC in-flight từ số HTTP/2 connection.

### 4.2. Cấu hình gRPC proxy

Ví dụ:

```nginx
http {
    log_format grpc_diag escape=json
        '{"time":"$time_iso8601",'
        '"request_id":"$request_id",'
        '"method":"$request_method",'
        '"uri":"$uri",'
        '"status":$status,'
        '"request_time":$request_time,'
        '"upstream_addr":"$upstream_addr",'
        '"upstream_status":"$upstream_status",'
        '"upstream_connect_time":"$upstream_connect_time",'
        '"upstream_response_time":"$upstream_response_time"}';

    upstream grpc_backend {
        server 127.0.0.1:50051;
    }

    server {
        listen 443 ssl;
        http2 on;
        server_name grpc.example.test;

        ssl_certificate     /etc/nginx/tls/grpc/fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/grpc/privkey.pem;

        location / {
            grpc_pass grpc://grpc_backend;
            grpc_set_header x-request-id $request_id;

            grpc_connect_timeout 5s;
            grpc_read_timeout 75s;
            grpc_send_timeout 75s;

            access_log /var/log/nginx/grpc-access.json grpc_diag;
        }
    }
}
```

Cú pháp `http2 on` có trong các phiên bản Nginx mới; ở phiên bản cũ, HTTP/2 thường được bật bằng tham số `http2` trong directive `listen`. Kiểm tra tài liệu theo phiên bản cài đặt và bảo đảm Nginx có module HTTP/2.

`grpc_pass` hỗ trợ địa chỉ `grpc://` cho upstream không TLS và `grpcs://` cho upstream TLS. Nếu dùng TLS tới backend, cấu hình xác minh certificate/CA và tên máy chủ theo chính sách; không tắt xác minh chỉ để bỏ qua lỗi handshake.

### 4.3. HTTP status không phải gRPC status

Đây là điểm dễ gây hiểu nhầm nhất khi đọc log gRPC.

gRPC dùng HTTP/2 làm transport. Kết quả RPC được biểu diễn bằng trailer `grpc-status` và có thể có `grpc-message`. Một RPC có thể nhận HTTP status 200 nhưng trailer cho biết `grpc-status` là `UNAVAILABLE`, `INTERNAL` hoặc `DEADLINE_EXCEEDED`.

Nginx gRPC module chuyển tiếp trailer từ upstream tới client mà không diễn giải nội dung trailer. Vì vậy:

- `$status` trong access log là HTTP status.
- `$upstream_status` là HTTP status từ upstream.
- Hai biến này không thay thế `grpc-status`.
- Không kết luận RPC thành công chỉ vì access log ghi 200.
- Cần metrics/traces ở gRPC server hoặc client để phân loại RPC result.

Ví dụ: HTTP 200 cùng `grpc-status=DEADLINE_EXCEEDED` là RPC thất bại ở tầng gRPC dù HTTP transport đã trả response bình thường.

### 4.4. Metrics nên thu thập ở tầng gRPC

| Metric | Ý nghĩa |
| --- | --- |
| RPC started | Số RPC bắt đầu |
| RPC in-flight | Số RPC đang chạy |
| RPC completed | Số RPC đã kết thúc |
| RPC duration | Histogram thời lượng RPC |
| RPC status code | Phân bố OK, CANCELLED, DEADLINE_EXCEEDED, UNAVAILABLE, INTERNAL... |
| Messages sent/received | Số message trong streaming RPC |
| Bytes sent/received | Lưu lượng payload |
| Deadline exceeded | Số RPC vượt deadline client |
| Cancelled | Số RPC bị client/server hủy |
| Retry attempts | Số lần client hoặc proxy thử lại |
| Active HTTP/2 connections | Số kết nối transport đang mở |

OpenTelemetry có semantic convention ổn định cho gRPC, gồm metric `rpc.server.call.duration` và thuộc tính `rpc.status_code`, `rpc.method`, `rpc.system.name`. Nên dùng tên method chuẩn hóa và status code có cardinality thấp.

### 4.5. Deadline của gRPC khác timeout của Nginx

Client gRPC có thể đặt deadline cho một RPC. Deadline biểu thị thời điểm muộn nhất mà client chấp nhận kết quả. Khi hết deadline, client có thể hủy RPC và nhận status `DEADLINE_EXCEEDED`.

Các directive `grpc_read_timeout` và `grpc_send_timeout` của Nginx đo khoảng thời gian giữa hai lần đọc/ghi liên tiếp tới upstream, không phải thời lượng tổng của RPC. Nếu upstream không truyền dữ liệu trong khoảng `grpc_read_timeout`, Nginx đóng kết nối. Nếu Nginx không thể tiếp tục ghi request tới upstream trong khoảng `grpc_send_timeout`, kết nối cũng có thể bị đóng.

Ví dụ:

```nginx
location / {
    grpc_pass grpc://grpc_backend;

    grpc_connect_timeout 5s;
    grpc_read_timeout 2m;
    grpc_send_timeout 2m;
}
```

Các giá trị phải phù hợp với kiểu RPC, nhịp message và deadline của client. Không tăng timeout vô hạn để che backend bị treo. Với server-streaming hoặc bidirectional-streaming có khoảng im lặng hợp lệ, thiết kế heartbeat/message cadence và timeout theo hợp đồng dịch vụ.

### 4.6. Log gRPC ở Nginx và ứng dụng

Nginx có thể ghi:

- HTTP status.
- Request time.
- Upstream address, connect time và response time.
- URI path chứa service/method nếu path không bị rewrite.
- Request ID được chuyển tiếp tới backend.

Ứng dụng gRPC nên ghi thêm:

- Fully qualified RPC method.
- `grpc-status`.
- RPC duration.
- Deadline/cancellation.
- Message/byte counters cho streaming.
- Trace ID và request correlation ID.

Không log payload gRPC mặc định. Message có thể chứa dữ liệu cá nhân, token hoặc thông tin nghiệp vụ. Chỉ bật payload logging trong môi trường thử nghiệm có kiểm soát và dữ liệu giả.

## 5. Quan sát TCP/UDP qua module stream

### 5.1. HTTP log và stream log là hai hệ riêng

Module `ngx_stream_log_module` ghi log theo session ở context `stream`. Nó có `log_format` riêng và bộ biến riêng, không dùng `log_format` trong context `http`.

Module stream có thể được build tĩnh hoặc dynamic. Kiểm tra build options bằng `nginx -V`; nếu module dynamic, xác nhận `load_module` đã được cấu hình ở context main trước các block `events`, `http` và `stream`.

### 5.2. Cấu hình TCP proxy và session log

Ví dụ:

```nginx
stream {
    upstream tcp_backend {
        server 127.0.0.1:7001;
    }

    log_format stream_diag escape=json
        '{"time":"$time_iso8601",'
        '"client":"$remote_addr",'
        '"server":"$server_addr:$server_port",'
        '"protocol":"$protocol",'
        '"status":"$status",'
        '"session_time":"$session_time",'
        '"bytes_received":"$bytes_received",'
        '"bytes_sent":"$bytes_sent",'
        '"upstream_addr":"$upstream_addr",'
        '"upstream_connect_time":"$upstream_connect_time",'
        '"upstream_first_byte_time":"$upstream_first_byte_time",'
        '"upstream_session_time":"$upstream_session_time"}';

    server {
        listen 9000;
        proxy_pass tcp_backend;

        proxy_connect_timeout 3s;
        proxy_timeout 15m;

        access_log /var/log/nginx/stream-access.json stream_diag;
    }
}
```

Block `stream` nằm ở cấp main, ngang hàng với `http`; không đặt bên trong `http`. Ví dụ giả định Nginx đã có module stream và backend TCP đang listen ở `127.0.0.1:7001`.

### 5.3. Các biến stream quan trọng

| Biến | Ý nghĩa |
| --- | --- |
| `$protocol` | Protocol của phiên, thường là TCP hoặc UDP |
| `$status` | Trạng thái phiên stream, không phải HTTP status |
| `$session_time` | Thời lượng phiên theo giây, độ phân giải mili giây |
| `$bytes_received` | Số byte nhận từ client |
| `$bytes_sent` | Số byte gửi tới client |
| `$upstream_addr` | Địa chỉ upstream được chọn |
| `$upstream_connect_time` | Thời gian kết nối upstream |
| `$upstream_first_byte_time` | Thời gian nhận byte đầu tiên từ upstream |
| `$upstream_session_time` | Thời lượng phiên upstream |

Một số status stream thường gặp:

| Status | Ý nghĩa khái quát |
| --- | --- |
| 200 | Phiên kết thúc thành công |
| 400 | Dữ liệu client không thể được phân tích, ví dụ PROXY protocol header lỗi |
| 403 | Truy cập bị từ chối bởi policy |
| 500 | Lỗi nội bộ |
| 502 | Không chọn được hoặc không kết nối được upstream |
| 503 | Dịch vụ không khả dụng, ví dụ giới hạn connection |

Các status này thuộc stream session; không đọc chúng như HTTP response status.

### 5.4. Stream access log chỉ xuất hiện khi session kết thúc

Stream access log là session log. Một TCP session tồn tại lâu có thể chưa có dòng log cho tới khi session đóng. Vì vậy, cần metrics hiện thời từ hệ điều hành, ứng dụng hoặc Nginx Plus API nếu môi trường có sử dụng.

Các trường `session_time`, byte và upstream timing rất hữu ích để phân tích lịch sử sau khi kết nối kết thúc. Chúng không tự cung cấp số phiên đang mở theo thời gian thực.

### 5.5. Timeout của stream proxy

Directive `proxy_timeout` mặc định là 10 phút và đo khoảng thời gian giữa hai thao tác đọc hoặc ghi liên tiếp trên kết nối client hoặc upstream. Nếu không có dữ liệu trong khoảng đó, phiên bị đóng.

Ví dụ:

```nginx
stream {
    server {
        listen 9000;
        proxy_pass tcp_backend;

        proxy_connect_timeout 3s;
        proxy_timeout 30m;
    }
}
```

Chọn timeout theo giao thức ứng dụng. Với TCP protocol có heartbeat, khoảng timeout nên lớn hơn chu kỳ heartbeat cộng jitter. Với giao thức có thời gian idle dài hợp lệ, xác định rõ timeout và cách phát hiện peer mất kết nối.

Với UDP, khái niệm session phụ thuộc cách Nginx ghép datagram và điều kiện kết thúc phiên. Không đồng nhất một UDP datagram với một TCP connection hoặc một HTTP request.

## 6. Dùng stub_status và hiểu giới hạn của nó

### 6.1. Bật status endpoint

Module `ngx_http_stub_status_module` cung cấp trạng thái HTTP cơ bản. Module này không được build mặc định trong mọi bản Nginx; cần tùy chọn `--with-http_stub_status_module`.

Ví dụ chỉ mở trên loopback:

```nginx
server {
    listen 127.0.0.1:8081;
    server_name localhost;

    location = /basic_status {
        stub_status;
    }
}
```

Có thể dùng agent local để scrape endpoint. Nếu cần truy cập từ máy khác, đặt listener trên interface private, dùng TLS và giới hạn IP/xác thực. Không mở status endpoint công khai.

### 6.2. Ý nghĩa các trường

Ví dụ output:

```text
Active connections: 42
server accepts handled requests
  1200 1200 3400
Reading: 1 Writing: 5 Waiting: 36
```

| Trường | Ý nghĩa |
| --- | --- |
| Active connections | Số client connection đang hoạt động, bao gồm Waiting |
| accepts | Tổng số client connection đã accept |
| handled | Tổng số connection đã xử lý; thường bằng accepts trừ khi chạm giới hạn tài nguyên |
| requests | Tổng số HTTP request |
| Reading | Số connection Nginx đang đọc request header |
| Writing | Số connection Nginx đang gửi response |
| Waiting | Số client connection idle chờ request tiếp theo |

`Active connections` bao gồm `Waiting`, vì vậy không cộng Active với Reading/Writing/Waiting thành tổng mới. Reading, Writing và Waiting là các trạng thái con giúp hiểu connection đang ở giai đoạn nào.

### 6.3. stub_status không đếm WebSocket message hay gRPC status

stub_status cung cấp số liệu tổng hợp của HTTP connection và request. Nó không cung cấp:

- Số WebSocket message hoặc Ping/Pong.
- Close code của WebSocket.
- Số RPC in-flight hoặc gRPC status trailer.
- Số message trong gRPC streaming.
- Số TCP/UDP stream session theo từng upstream.
- Thời lượng từng WebSocket/gRPC session.
- Latency histogram theo location hoặc method.

WebSocket handshake có thể được tính như một HTTP request; các message sau handshake không phải HTTP request mới. gRPC RPC chạy trên HTTP/2 stream, còn HTTP/2 connection có thể mang nhiều RPC. Vì vậy, cần metrics ở tầng ứng dụng.

### 6.4. HTTP stub_status và Nginx Plus API

Nginx open source có stub_status với số liệu cơ bản. Nginx Plus cung cấp status API thương mại có thể đưa ra thông tin chi tiết hơn về server zone, upstream peers, active connections và stream sessions.

Không nhầm status API của Nginx Plus với stub_status của bản open source. Chọn đúng nguồn theo edition/module đang chạy.

## 7. Timeout: phân biệt khoảng im lặng và thời lượng tổng

Timeout của Nginx thường được định nghĩa là khoảng thời gian giữa hai lần đọc hoặc ghi, không phải tổng thời lượng session. Đây là lý do một kết nối sống lâu vẫn có thể hoạt động bình thường nếu có dữ liệu đều đặn.

| Directive | Mặc định thường gặp | Đo khoảng nào? | Phạm vi |
| --- | --- | --- | --- |
| `proxy_read_timeout` | 60s | Giữa hai lần đọc response từ upstream | HTTP reverse proxy, gồm WebSocket tunnel |
| `proxy_send_timeout` | 60s | Giữa hai lần ghi request tới upstream | HTTP reverse proxy |
| `grpc_read_timeout` | 60s | Giữa hai lần đọc response từ gRPC upstream | gRPC |
| `grpc_send_timeout` | 60s | Giữa hai lần ghi request tới gRPC upstream | gRPC |
| `grpc_connect_timeout` | 60s | Thời gian thiết lập kết nối gRPC upstream | gRPC |
| `proxy_timeout` | 10m | Giữa các lần đọc/ghi trên client hoặc upstream | Stream TCP/UDP |
| `keepalive_timeout` | 75s | Thời gian HTTP keep-alive connection ở trạng thái idle | HTTP keep-alive |

Giá trị mặc định phụ thuộc phiên bản và cấu hình; kiểm tra tài liệu đúng phiên bản Nginx.

### 7.1. Timeout không phải deadline

- Nginx timeout điều khiển hành vi proxy khi một thao tác I/O không tiến triển trong khoảng thời gian cho phép.
- gRPC deadline là thời điểm client muốn RPC phải hoàn tất.
- WebSocket heartbeat là tín hiệu protocol/app để xác nhận session còn sống.
- TCP keepalive là cơ chế của hệ điều hành để phát hiện peer không phản hồi.

Không thay thế một cơ chế bằng cơ chế khác. Một gRPC RPC có thể vượt deadline của client trước khi chạm `grpc_read_timeout`; WebSocket có thể bị đóng bởi backend dù `proxy_read_timeout` còn dài.

### 7.2. Chọn timeout theo heartbeat và SLA

Ví dụ WebSocket server gửi Ping mỗi 25 giây. Nếu Nginx `proxy_read_timeout` là 60 giây, cần bảo đảm backend thực sự gửi dữ liệu/Ping qua upstream trong khoảng này và có biên an toàn cho jitter, scheduling và network delay.

Với gRPC streaming, nếu ứng dụng có thể im lặng trong vài phút, đặt `grpc_read_timeout` phù hợp hoặc thiết kế heartbeat message theo hợp đồng dịch vụ. Không dùng heartbeat vô nghĩa chỉ để giữ socket nếu nó che một backend không còn xử lý nghiệp vụ.

### 7.3. Tránh timeout quá dài không kiểm soát

Timeout dài giữ socket, file descriptor và state trong bộ nhớ lâu hơn. Khi client mất mạng nhưng chưa được phát hiện, tài nguyên có thể bị giữ tới khi timeout hoặc TCP stack kết luận connection đã chết.

Cần phối hợp:
- Timeout ở Nginx.
- Deadline/keepalive ở client.
- Heartbeat ở ứng dụng.
- TCP keepalive của OS nếu cần.
- Giới hạn số connection và rate.
- Graceful shutdown/draining khi deploy backend.

## 8. Tài nguyên worker và sức chứa kết nối dài

### 8.1. worker_connections không chỉ tính client

`worker_connections` đặt số connection tối đa mà một worker có thể mở đồng thời. Giá trị này bao gồm connection tới client và connection tới upstream, không chỉ socket phía client.

Một WebSocket proxy thường giữ ít nhất:
- Một connection client → Nginx.
- Một connection Nginx → WebSocket backend.

TCP stream proxy cũng giữ client socket và upstream socket. Vì vậy, số session proxy thực tế không bằng tổng `worker_processes × worker_connections`. Còn phải trừ connection nội bộ, traffic HTTP thông thường, listener, upstream khác và giới hạn file descriptor.

### 8.2. File descriptor và giới hạn hệ điều hành

Theo dõi:

- `worker_connections` trong Nginx.
- `worker_rlimit_nofile` nếu cấu hình giới hạn riêng cho worker.
- `ulimit -n` hoặc giới hạn process.
- `LimitNOFILE` trong systemd service.
- File descriptor đang dùng bởi từng worker.
- Socket ở trạng thái ESTABLISHED, TIME_WAIT và các trạng thái liên quan.

Ví dụ kiểm tra:

```bash
ps -eo pid,ppid,user,group,args | grep '[n]ginx'
ss -s
ss -tan state established
```

Xem số file descriptor của một worker:

```bash
ls /proc/<worker-pid>/fd | wc -l
```

Thay `<worker-pid>` bằng PID worker thực tế. Không dùng PID giả trong lệnh production.

### 8.3. Memory và băng thông

Kết nối dài giữ state trong worker, socket buffer và có thể cả buffer của ứng dụng. Số session tăng làm tăng:

- Memory cho connection và buffer.
- Số file descriptor.
- Context switching và chi phí event loop.
- TLS state và CPU cho mã hóa/giải mã.
- Băng thông khi nhiều session đồng thời truyền message.
- Queue và thread/async task ở backend.

Đo memory theo worker và backend, không chỉ xem tổng RAM. Đo bytes/sec, packet rate và RTT để phân biệt tải băng thông với tải xử lý.

### 8.4. HTTP/2 multiplexing làm thay đổi cách tính

Một HTTP/2 connection có thể mang nhiều RPC stream. Số TCP connection thấp không có nghĩa số RPC thấp; một client connection có thể tạo nhiều call song song.

Giới hạn `http2_max_concurrent_streams` ảnh hưởng số HTTP/2 stream đồng thời trên một connection. Chọn giá trị theo tài nguyên và hành vi client, không tăng tùy tiện để che quá tải backend.

### 8.5. Đặt ngưỡng capacity theo tải thử

Không chọn số connection tối đa chỉ bằng phép nhân cấu hình. Hãy thử tải có kiểm soát:

1. Tăng số WebSocket session theo từng mức.
2. Đo memory, FD, CPU và network.
3. Tăng số RPC in-flight và độ dài streaming.
4. Theo dõi backend concurrency và queue.
5. Kiểm tra khi một backend chậm hoặc mất kết nối.
6. Đánh giá hành vi khi Nginx reload/drain.
7. Đặt ngưỡng cảnh báo thấp hơn điểm bão hòa đo được.

## 9. Metrics, dashboard và alert

### 9.1. Dashboard theo từng lớp

| Lớp | Metrics nên hiển thị | Câu hỏi vận hành |
| --- | --- | --- |
| Nginx HTTP | Active/Reading/Writing/Waiting, accepts/handled/requests, 101, 4xx/5xx | Listener có bận hoặc bị giới hạn không? |
| WebSocket app | Active sessions, handshake success, duration, messages, ping RTT, close code, reconnects | Session có ổn định và message có đi đều không? |
| gRPC app | RPC in-flight, duration histogram, status code, deadline exceeded, cancellation, message count | RPC nào chậm hoặc thất bại? |
| Nginx stream | Session logs, session duration, byte, upstream connect/first-byte time | TCP/UDP phiên nào kéo dài hoặc lỗi upstream? |
| OS | File descriptors, socket count, memory, CPU, network throughput, retransmits | Worker hoặc kernel có gần giới hạn không? |
| Backend | Active worker, queue, pool, dependency latency, errors | Backend có xử lý kịp lượng connection/RPC không? |

### 9.2. Đọc xu hướng, không chỉ giá trị tức thời

Một ảnh chụp Active connections cao có thể là tải bình thường nếu nhiều WebSocket đang hoạt động. Cần xem:

- Mức hiện tại so với baseline theo giờ/ngày.
- Tốc độ tăng session mới.
- Tốc độ đóng session.
- Thời lượng session p50/p95/p99.
- Reconnect rate.
- RPC error ratio và deadline exceeded.
- Upstream connect time và first-byte latency.
- FD usage và memory theo worker.
- Sự chênh lệch giữa số session phía Nginx và số session backend báo cáo.

### 9.3. Gợi ý cảnh báo

| Cảnh báo | Điều kiện cần theo dõi | Hành động điều tra |
| --- | --- | --- |
| Connection saturation | Active connections/FD tiến gần giới hạn trong một khoảng thời gian | Kiểm tra worker_connections, FD, session leak và traffic spike |
| Reconnect storm | Tốc độ WebSocket reconnect tăng đột biến | Kiểm tra backend restart, timeout, mạng và client retry policy |
| WebSocket idle disconnect | Nhiều session đóng sau một khoảng gần timeout | Kiểm tra ping interval và proxy_read_timeout |
| Handshake failures | Tỷ lệ handshake không đạt 101 tăng | Kiểm tra Upgrade/Connection, origin, auth và upstream |
| gRPC deadline exceeded | Tỷ lệ RPC deadline vượt ngưỡng baseline | Kiểm tra server latency, dependency và client deadline |
| gRPC unavailable | RPC status UNAVAILABLE tăng | Kiểm tra backend health, connection pool và network |
| Stream session failures | Stream status 502/503 tăng | Kiểm tra upstream, connect timeout và connection limit |
| Long session growth | Session tồn tại lâu tăng bất thường | Kiểm tra client không đóng, backend không cleanup hoặc heartbeat |
| Worker FD pressure | FD usage tiến gần giới hạn process | Kiểm tra worker_connections, OS limit và socket leak |
| Disk/log pressure | Log hoặc metrics storage tăng nhanh | Kiểm tra volume, rotation, cardinality và retention |

Ngưỡng cảnh báo phải dựa trên SLA và baseline của hệ thống. Tránh dùng một con số cố định cho mọi môi trường.

### 9.4. Cardinality và dữ liệu nhạy cảm

Không dùng các giá trị sau làm metric labels nếu chúng thay đổi theo từng người dùng hoặc session:

- Full URL có query string.
- User ID, session ID, connection ID.
- Raw client IP.
- Arbitrary gRPC metadata.
- Error message tùy ý.

Dùng label ổn định như service, route template, method, backend pool, protocol và status code. Chi tiết cần điều tra để trong log có quyền truy cập và retention phù hợp.

## 10. Logs và traces cho kết nối dài

### 10.1. Access log HTTP

HTTP access log có thể ghi:

```nginx
http {
    log_format long_connection escape=json
        '{"time":"$time_iso8601",'
        '"request_id":"$request_id",'
        '"server":"$server_name",'
        '"client":"$remote_addr",'
        '"protocol":"$server_protocol",'
        '"method":"$request_method",'
        '"uri":"$uri",'
        '"status":$status,'
        '"request_time":$request_time,'
        '"bytes_sent":$bytes_sent,'
        '"upstream_addr":"$upstream_addr",'
        '"upstream_status":"$upstream_status",'
        '"upstream_connect_time":"$upstream_connect_time",'
        '"upstream_header_time":"$upstream_header_time",'
        '"upstream_response_time":"$upstream_response_time"}';
}
```

Format này có thể dùng cho WebSocket và gRPC HTTP requests. Với WebSocket, log thường chỉ xuất hiện khi tunnel đóng. Với gRPC streaming, log của request thường chỉ xuất hiện khi RPC kết thúc. `$status` vẫn là HTTP status, không phải gRPC status trailer.

### 10.2. Stream access log

Stream log format được định nghĩa riêng trong context `stream`:

```nginx
stream {
    log_format stream_json escape=json
        '{"time":"$time_iso8601",'
        '"client":"$remote_addr",'
        '"protocol":"$protocol",'
        '"status":"$status",'
        '"session_time":"$session_time",'
        '"bytes_in":"$bytes_received",'
        '"bytes_out":"$bytes_sent",'
        '"upstream":"$upstream_addr",'
        '"upstream_connect_time":"$upstream_connect_time",'
        '"upstream_session_time":"$upstream_session_time"}';

    access_log /var/log/nginx/stream.json stream_json;
}
```

Không đặt `log_format stream_json` bên trong `http`. Stream access log ghi khi session kết thúc, nên cần một nguồn metrics khác để xem session đang mở.

### 10.3. Trace context

Đối với HTTP/gRPC, có thể chuyển tiếp trace context chuẩn như `traceparent` hoặc một request ID do gateway tin cậy tạo ra. Backend cần instrumentation để tiếp tục trace và ghi span theo method/RPC.

WebSocket thường chỉ có handshake HTTP ban đầu. Nếu cần trace các hoạt động sau handshake, ứng dụng phải gắn connection/session ID với trace hoặc tạo span cho các thao tác message quan trọng. Không nên tạo một span khổng lồ cho mọi session kéo dài nhiều ngày mà không cân nhắc chi phí và vòng đời trace.

### 10.4. Log cuối phiên và metrics thời gian thực bổ sung nhau

| Nguồn | Thời điểm có dữ liệu | Dùng cho |
| --- | --- | --- |
| Nginx HTTP access log | Khi request/tunnel kết thúc | Status, byte, thời lượng, upstream |
| Nginx stream access log | Khi stream session kết thúc | Protocol, session_time, byte, upstream |
| Application metrics | Liên tục theo scrape/export interval | Active sessions, RPC in-flight, message rate |
| Application logs | Khi ứng dụng phát sinh event | Close code, grpc-status, lý do nghiệp vụ |
| Distributed traces | Theo sampling và vòng đời span | Ghép các chặng xử lý giữa service |

Không chờ access log để phát hiện connection leak. Dùng gauge và alert theo thời gian thực; dùng log cuối phiên để điều tra lịch sử.

## 11. Quy trình điều tra sự cố

### 11.1. WebSocket bị ngắt định kỳ

Dấu hiệu:

- Nhiều session kết thúc sau khoảng thời gian gần bằng nhau.
- Access log chỉ xuất hiện khi session bị đóng.
- Client reconnect nhiều lần.
- Error log có thể ghi upstream timeout.

Kiểm tra:

1. So sánh thời điểm disconnect với `proxy_read_timeout`.
2. Xác nhận backend có gửi Ping frame hoặc dữ liệu trong khoảng timeout không.
3. Kiểm tra load balancer/CDN phía trước có idle timeout thấp hơn không.
4. Kiểm tra mạng client, NAT và TCP reset.
5. Đối chiếu close code và ping/pong RTT ở ứng dụng.
6. Kiểm tra backend có restart hoặc đóng session theo policy không.

### 11.2. gRPC HTTP 200 nhưng client báo lỗi

Dấu hiệu:

- Nginx access log ghi 200.
- Client gRPC nhận `UNAVAILABLE`, `INTERNAL` hoặc `DEADLINE_EXCEEDED`.

Nguyên nhân có thể là HTTP transport hoàn tất nhưng gRPC trailer báo RPC thất bại. Kiểm tra `grpc-status`, `grpc-message`, application log, gRPC server metrics và trace. Không dùng `$status` hoặc `$upstream_status` làm nguồn duy nhất cho RPC success rate.

### 11.3. Nginx có ít HTTP/2 connection nhưng RPC in-flight cao

Đây có thể là hành vi bình thường vì HTTP/2 multiplex nhiều stream trên một connection. So sánh số connection với RPC in-flight ở server metrics. Kiểm tra `http2_max_concurrent_streams`, backend concurrency và queue nếu có dấu hiệu bão hòa.

### 11.4. Stream log có session_time rất dài

Kiểm tra:

- Protocol có heartbeat hay không.
- `proxy_timeout` có phù hợp không.
- Client/backend có giữ socket idle có chủ đích không.
- Backend có dọn session khi client rời đi không.
- OS socket state và file descriptor có tăng liên tục không.
- Có session nào chỉ kết thúc khi deploy/restart không.

Một session dài không nhất thiết là lỗi. So sánh với hợp đồng protocol và baseline.

### 11.5. Connection count tăng nhưng request rate thấp

Đây có thể là đặc điểm của WebSocket hoặc TCP stream. Request rate thấp không đồng nghĩa tải thấp. Kiểm tra active sessions, bytes/sec, message rate, RPC in-flight, memory và FD.

### 11.6. Phân biệt lỗi Nginx và lỗi ứng dụng

| Dấu hiệu | Nguồn kiểm tra đầu tiên |
| --- | --- |
| Handshake không đạt 101 | Nginx access/error log và WebSocket backend |
| Upstream connect refused | Nginx error log, backend listener, network |
| Session bị timeout khi idle | Nginx timeout và heartbeat backend |
| gRPC HTTP 200 nhưng status lỗi | gRPC trailer, application metrics |
| RPC deadline exceeded | Client deadline, server duration, dependency |
| TCP stream 502 | Stream error log, upstream health |
| FD gần giới hạn | Nginx worker, systemd/OS limits |
| Session tăng mà không giảm | Application cleanup, client disconnect detection |

## 12. Cấu hình tham khảo kết hợp WebSocket, gRPC và stream

Ví dụ minh họa ba loại traffic và log riêng. Thay hostname, certificate, backend, port và timeout theo hệ thống. Block `stream` phải ở cấp main và chỉ dùng khi module stream được build/load.

```nginx
worker_processes auto;

events {
    worker_connections 4096;
}

http {
    map $http_upgrade $connection_upgrade {
        default upgrade;
        ''      close;
    }

    log_format long_http escape=json
        '{"time":"$time_iso8601",'
        '"request_id":"$request_id",'
        '"client":"$remote_addr",'
        '"host":"$host",'
        '"method":"$request_method",'
        '"uri":"$uri",'
        '"protocol":"$server_protocol",'
        '"status":$status,'
        '"request_time":$request_time,'
        '"bytes_sent":$bytes_sent,'
        '"upstream_addr":"$upstream_addr",'
        '"upstream_status":"$upstream_status",'
        '"upstream_connect_time":"$upstream_connect_time",'
        '"upstream_response_time":"$upstream_response_time"}';

    upstream websocket_backend {
        server 127.0.0.1:9001;
    }

    upstream grpc_backend {
        server 127.0.0.1:50051;
    }

    server {
        listen 443 ssl;
        server_name ws.example.test;

        ssl_certificate     /etc/nginx/tls/ws/fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/ws/privkey.pem;

        access_log /var/log/nginx/websocket.json long_http;

        location /ws/ {
            proxy_pass http://websocket_backend;
            proxy_http_version 1.1;

            proxy_set_header Upgrade $http_upgrade;
            proxy_set_header Connection $connection_upgrade;
            proxy_set_header Host $host;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_set_header X-Request-ID $request_id;

            proxy_read_timeout 5m;
            proxy_send_timeout 5m;
        }
    }

    server {
        listen 443 ssl;
        http2 on;
        server_name grpc.example.test;

        ssl_certificate     /etc/nginx/tls/grpc/fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/grpc/privkey.pem;

        access_log /var/log/nginx/grpc.json long_http;

        location / {
            grpc_pass grpc://grpc_backend;
            grpc_set_header x-request-id $request_id;
            grpc_connect_timeout 5s;
            grpc_read_timeout 2m;
            grpc_send_timeout 2m;
        }
    }

    server {
        listen 127.0.0.1:8081;
        server_name localhost;

        location = /basic_status {
            stub_status;
        }
    }
}

stream {
    upstream tcp_backend {
        server 127.0.0.1:7001;
    }

    log_format stream_diag escape=json
        '{"time":"$time_iso8601",'
        '"client":"$remote_addr",'
        '"protocol":"$protocol",'
        '"status":"$status",'
        '"session_time":"$session_time",'
        '"bytes_received":"$bytes_received",'
        '"bytes_sent":"$bytes_sent",'
        '"upstream_addr":"$upstream_addr",'
        '"upstream_connect_time":"$upstream_connect_time",'
        '"upstream_session_time":"$upstream_session_time"}';

    server {
        listen 127.0.0.1:9443;
        proxy_pass tcp_backend;
        proxy_connect_timeout 3s;
        proxy_timeout 15m;
        access_log /var/log/nginx/stream.json stream_diag;
    }
}
```

Lưu ý:

- `http2 on` là cú pháp mới; bản cũ có thể dùng `listen 443 ssl http2`.
- gRPC cần module HTTP/2 và `ngx_http_grpc_module`.
- WebSocket cần chuyển tiếp Upgrade/Connection headers.
- Stream cần module `ngx_stream_module`.
- `stub_status` chỉ là số liệu HTTP tổng hợp; không thay metrics ứng dụng.
- Access log WebSocket/gRPC/stream có thể chỉ xuất hiện sau khi request hoặc session kết thúc.
- `grpc_status` không phải biến log HTTP mặc định; thu thập gRPC status ở ứng dụng.
- Log format không ghi query string, Authorization, cookie hoặc message payload.

## 13. Lab: quan sát ba loại kết nối

Lab sử dụng backend có sẵn hoặc service thử nghiệm trong môi trường nội bộ. Các port chỉ là ví dụ. Không đưa endpoint thử nghiệm lên Internet nếu chưa có TLS, authentication và access control.

### 13.1. Kiểm tra module và cấu hình

Xem build options:

```bash
nginx -V 2>&1
```

Kiểm tra:
- `--with-http_v2_module` cho HTTP/2.
- `--with-http_stub_status_module` cho stub_status.
- `--with-stream` hoặc `--with-stream=dynamic` cho stream.

Kiểm tra cấu hình:

```bash
sudo nginx -t
sudo nginx -T
```

`nginx -T` có thể in thông tin nội bộ; chỉ chia sẻ output đã được rà soát và che dữ liệu nhạy cảm.

### 13.2. Kiểm tra status endpoint

Nếu đã cấu hình listener loopback:

```bash
curl -i http://127.0.0.1:8081/basic_status
```

Ghi lại Active connections, Reading, Writing, Waiting, accepts, handled và requests. Mở một vài WebSocket để quan sát active connection thay đổi; đóng session và quan sát số liệu trở về.

Không dùng số liệu này để suy ra số message hoặc gRPC RPC.

### 13.3. Thử WebSocket

Nếu có backend WebSocket và công cụ `websocat`:

```bash
websocat -v wss://ws.example.test/ws/
```

Kết nối, gửi vài message, giữ session mở trong một khoảng thời gian rồi đóng bằng Ctrl+C. Kiểm tra:

- Handshake có status 101 không.
- Active connection thay đổi thế nào.
- Access log xuất hiện khi nào.
- `request_time` có phản ánh thời gian tunnel hay không.
- Application metrics có session duration, message count và close code không.

Nếu dùng certificate lab, cấu hình trust CA phù hợp trong client thay vì tắt xác minh TLS ở môi trường thật.

### 13.4. Thử gRPC

Nếu backend bật reflection:

```bash
grpcurl -vv grpc.example.test:443 list
```

Nếu reflection tắt, dùng file `.proto`:

```bash
grpcurl -vv -proto service.proto -d '{}' \
  grpc.example.test:443 package.Service/Method
```

Ghi nhận HTTP access log và metrics ở gRPC server. Tạo một request thành công và một request có lỗi ứng dụng; so sánh HTTP status với `grpc-status` mà client nhận được.

Với server-streaming, giữ RPC chạy đủ lâu để quan sát RPC in-flight và thời điểm access log được ghi sau khi RPC kết thúc.

### 13.5. Thử TCP stream

Nếu có TCP echo backend ở `127.0.0.1:7001`:

```bash
nc -v 127.0.0.1 9443
```

Gửi dữ liệu, giữ kết nối một lúc rồi đóng. Kiểm tra stream access log có `$session_time`, byte và upstream address. Nếu backend không echo, vẫn có thể quan sát kết nối nhưng cần một service phù hợp để kiểm tra dữ liệu hai chiều.

### 13.6. Kiểm tra timeout

Trong môi trường lab:

1. Giữ WebSocket không có Ping/data để quan sát `proxy_read_timeout`.
2. Bật heartbeat ở backend và xác nhận session tiếp tục tồn tại.
3. Thực hiện gRPC streaming có khoảng im lặng ngắn hơn và dài hơn `grpc_read_timeout`.
4. Giữ TCP stream idle vượt `proxy_timeout`.
5. So sánh thời điểm đóng session, error log và application close/status metrics.

Chỉ thực hiện thử nghiệm timeout trên backend lab. Không tạo traffic phá hủy hoặc giảm timeout trên production để thử.

### 13.7. Kiểm tra resource usage

```bash
ss -s
ss -tan state established
ps -eo pid,ppid,user,group,args | grep '[n]ginx'
df -h /var/log/nginx
```

Kiểm tra file descriptor của worker và memory/CPU theo công cụ hệ điều hành. Khi kết thúc, xác nhận số session đã trở về mức nền và log được ghi đầy đủ.

## 14. Bài tập thực hành

### Bài tập A — Access log chưa xuất hiện

Một WebSocket handshake thành công nhưng sau 10 phút vẫn chưa thấy dòng access log.

**Đáp án:** Tunnel vẫn đang mở. Nginx thường ghi access log khi request kết thúc; dòng log có thể chỉ xuất hiện khi WebSocket đóng. Dùng application gauge để xem session đang mở.

### Bài tập B — HTTP 200 nhưng gRPC thất bại

Nginx log HTTP status 200, nhưng client nhận `UNAVAILABLE`.

**Đáp án:** HTTP status mô tả transport response. gRPC result nằm trong `grpc-status` trailer. Kiểm tra trailer, gRPC server metrics và application log.

### Bài tập C — Một connection có nhiều RPC

Nginx có 20 HTTP/2 connection nhưng backend báo 180 RPC in-flight.

**Đáp án:** Đây có thể là bình thường vì HTTP/2 multiplex nhiều stream/RPC trên một connection. Theo dõi RPC in-flight ở tầng gRPC thay vì suy ra từ socket count.

### Bài tập D — WebSocket bị ngắt sau khoảng một phút

Nhiều session kết thúc gần 60 giây không hoạt động.

**Đáp án:** Kiểm tra mặc định `proxy_read_timeout` 60 giây và xem backend có gửi dữ liệu/Ping frame định kỳ không. Timeout đo khoảng giữa hai lần đọc, không phải thời lượng tổng session.

### Bài tập E — Stream log có status 502

Một TCP stream session ghi `$status=502`.

**Đáp án:** Đây là status của stream session, thường liên quan upstream không được chọn hoặc không kết nối được. Nó không phải HTTP 502 response. Kiểm tra `$upstream_addr`, connect time và error log.

### Bài tập F — Connection tăng nhưng request rate không tăng

Dashboard cho thấy active connection tăng, nhưng HTTP request rate gần như ổn định.

**Đáp án:** Có thể nhiều WebSocket hoặc TCP stream đang mở và truyền ít dữ liệu. Xem active session, message rate, bytes/sec, session duration, FD và memory.

### Bài tập G — Nên dùng timeout nào cho gRPC streaming?

Một RPC có thể im lặng 90 giây hợp lệ giữa hai message, nhưng `grpc_read_timeout` đang là 60 giây.

**Đáp án:** Điều chỉnh `grpc_read_timeout` theo khoảng im lặng hợp lệ và SLA, hoặc thiết kế heartbeat/message cadence. Đồng thời giữ deadline gRPC ở client; timeout proxy không thay deadline RPC.

## 15. Checklist quan sát kết nối dài

- [ ] Đã phân biệt TCP connection, HTTP request, WebSocket session, HTTP/2 stream, gRPC RPC và stream session.
- [ ] Dashboard tách connection count khỏi RPC/message count.
- [ ] WebSocket handshake được kiểm tra bằng status 101 và Upgrade/Connection headers.
- [ ] Có gauge active WebSocket sessions ở tầng ứng dụng.
- [ ] Có session duration, message rate, byte rate, ping/pong RTT và close code.
- [ ] Đã tính đến việc WebSocket access log chỉ xuất hiện khi tunnel đóng.
- [ ] gRPC chạy trên HTTP/2 và cấu hình đúng module/protocol.
- [ ] Có RPC in-flight, duration histogram, gRPC status, deadline và cancellation metrics.
- [ ] Không dùng HTTP 200 làm bằng chứng duy nhất cho gRPC success.
- [ ] Đã phân biệt HTTP/2 connection với số RPC stream đồng thời.
- [ ] Stream log format nằm trong context `stream`, không nằm trong `http`.
- [ ] Đã phân biệt stream `$status` với HTTP status.
- [ ] Có session_time, byte, upstream address và connect/first-byte timing cho stream.
- [ ] Đã tính đến stream access log chỉ ghi khi session kết thúc.
- [ ] Timeout được hiểu là khoảng giữa các thao tác I/O khi directive quy định như vậy.
- [ ] Heartbeat, gRPC deadline, TCP keepalive và Nginx timeout có mục tiêu riêng.
- [ ] worker_connections và file descriptor được theo dõi cùng OS limits.
- [ ] Capacity được đo bằng load test, không chỉ tính bằng số connection cấu hình.
- [ ] Dashboard có metrics Nginx, application, OS và backend.
- [ ] Alert dựa trên baseline và SLA, gồm reconnect storm, deadline, timeout và FD pressure.
- [ ] Metric labels có cardinality thấp; log không chứa token, cookie hoặc payload nhạy cảm.
- [ ] Trace/request ID được truyền và ghi ở backend khi cần tương quan.
- [ ] Status endpoint được bảo vệ và không công khai.
- [ ] Đã kiểm tra `nginx -t`, listener, log sau khi kết nối đóng và resource usage.

## 16. Tài liệu tham khảo

- [NGINX WebSocket proxying](https://nginx.org/en/docs/http/websocket.html) — handshake, Upgrade/Connection headers và proxy_read_timeout.
- [NGINX ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html) — proxy_read_timeout, proxy_send_timeout và proxy connection behavior.
- [NGINX ngx_http_grpc_module](https://nginx.org/en/docs/http/ngx_http_grpc_module.html) — grpc_pass, HTTP/2 requirement, gRPC timeout và trailer forwarding.
- [NGINX ngx_http_v2_module](https://nginx.org/en/docs/http/ngx_http_v2_module.html) — HTTP/2 và concurrent streams.
- [NGINX ngx_http_stub_status_module](https://nginx.org/en/docs/http/ngx_http_stub_status_module.html) — Active connections, accepts, handled, requests, Reading, Writing và Waiting.
- [NGINX ngx_stream_log_module](https://nginx.org/en/docs/stream/ngx_stream_log_module.html) — stream log_format, access_log và session variables.
- [NGINX ngx_stream_proxy_module](https://nginx.org/en/docs/stream/ngx_stream_proxy_module.html) — proxy_timeout và stream proxy behavior.
- [OpenTelemetry semantic conventions for gRPC](https://opentelemetry.io/docs/specs/semconv/rpc/grpc/) — RPC duration, status code và trace attributes.

---

### Ghi nhớ

Quan sát kết nối dài cần tách connection khỏi request, session, HTTP/2 stream và RPC. WebSocket access log thường chỉ xuất hiện khi tunnel đóng; gRPC HTTP 200 không bảo đảm RPC thành công vì kết quả nằm trong `grpc-status` trailer; stream access log ghi phiên TCP/UDP khi session kết thúc.

Dùng Nginx để theo dõi handshake, upstream, byte, thời gian và lỗi proxy; dùng application metrics để đo active WebSocket, RPC in-flight, message rate, close code và gRPC status. Timeout của Nginx thường đo khoảng im lặng giữa các thao tác I/O, không phải thời lượng tổng. Kết hợp các số liệu đó với worker connection, file descriptor, memory và network để phát hiện bão hòa trước khi kết nối bị rớt.
