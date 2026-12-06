# Kiểm thử WebSocket, SSE, gRPC và proxy TCP/UDP bằng công cụ phù hợp

## 1. Vì sao mỗi giao thức cần cách kiểm thử riêng?

Trong module **NETWORK_PROXY_NGINX**, Nginx được thực hành làm web server và reverse proxy với virtual host, location, upstream, cân bằng tải và TLS/HTTPS; nội dung còn mở rộng sang cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước backend. Khi triển khai các giao thức này, một phép thử HTTP GET trả 200 chưa đủ chứng minh toàn bộ đường truyền hoạt động.

Mỗi giao thức có cách thiết lập kết nối và trao đổi dữ liệu khác nhau:

- **WebSocket** bắt đầu bằng HTTP Upgrade (hoặc extended CONNECT khi dùng WebSocket qua HTTP/2 trong kiến trúc hỗ trợ), sau đó trao đổi frame hai chiều trên một kết nối kéo dài.
- **SSE (Server-Sent Events)** dùng một response HTTP dài, thường có Content-Type là text/event-stream; server gửi các event theo thời gian, client chủ yếu nhận dữ liệu một chiều.
- **gRPC** dùng HTTP/2, message được mã hóa theo Protobuf và status của RPC có thể khác HTTP status của response.
- **TCP proxy** chuyển tiếp luồng byte giữa client và upstream; Nginx stream không cần hiểu nội dung HTTP bên trong.
- **UDP proxy** chuyển tiếp datagram; UDP không có handshake kết nối như TCP và một lần gửi không chứng minh datagram đã tới backend hoặc có response.

Vì vậy, cần chọn công cụ biết đúng giao thức, xác nhận đúng lớp đang kiểm thử và quan sát cả hai phía của Nginx. Bài này xây dựng ma trận kiểm thử từ handshake, payload, timeout, reconnect, streaming, TLS tới log và metrics.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Chọn công cụ phù hợp cho WebSocket, SSE, gRPC, TCP và UDP.
2. Phân biệt kiểm tra port mở với kiểm tra ứng dụng thực sự hoạt động.
3. Kiểm tra WebSocket handshake, frame hai chiều, ping/pong và reconnect.
4. Kiểm tra SSE response header, event framing, heartbeat và buffering.
5. Kiểm tra gRPC qua HTTP/2, reflection, health service, unary và streaming RPC.
6. Kiểm tra TCP proxy bằng connect test và payload test.
7. Kiểm tra UDP proxy bằng ứng dụng echo hoặc protocol client như dig.
8. Phân biệt TLS termination tại Nginx với TLS passthrough qua stream.
9. Đọc access log, error log và stream log để xác định điểm lỗi.
10. Xây dựng test matrix cho success, failure, timeout, retry và tải đồng thời.

## 2. Xác định lớp cần kiểm thử

Trước khi chạy công cụ, xác định đường đi của request:

~~~text
WebSocket / SSE / gRPC client
            |
            | HTTP(S), HTTP/2, Upgrade, stream
            v
         Nginx HTTP
            |
            | proxy_pass / grpc_pass
            v
      Application backend


TCP / UDP client
            |
            | raw TCP connection / UDP datagram
            v
        Nginx stream
            |
            | proxy_pass
            v
       TCP / UDP backend
~~~

Một phép thử có thể nhắm tới một trong các lớp:

| Lớp | Câu hỏi cần trả lời | Ví dụ công cụ |
| --- | --- | --- |
| DNS | Hostname phân giải về địa chỉ nào? | dig, nslookup |
| TCP connect | Client có mở được TCP connection tới Nginx không? | nc, ncat, socat |
| TLS | Certificate, SNI và ALPN có đúng không? | openssl s_client, curl |
| HTTP | Method, path, header và status có đúng không? | curl, Postman |
| WebSocket | Upgrade thành công và frame hai chiều có truyền được không? | websocat, wscat |
| SSE | Response stream có giữ kết nối và gửi event liên tục không? | curl -N |
| gRPC | HTTP/2, Protobuf và RPC method có hoạt động không? | grpcurl, grpc-health-probe |
| TCP payload | Luồng byte có tới backend và phản hồi đúng không? | nc, socat, client của ứng dụng |
| UDP payload | Datagram có được chuyển tiếp và có phản hồi theo protocol không? | dig, socat, nc -u |
| Nginx internals | Request/session đi qua upstream nào và mất bao lâu? | access log, error log, stream log |

### 2.1. Phân biệt kiểm tra listener và kiểm tra chức năng

Ví dụ:

~~~bash
nc -vz -w 2 nginx.example.test 443
~~~

Lệnh trên kiểm tra TCP connection tới port 443. Nó không chứng minh TLS handshake, HTTP routing, WebSocket Upgrade, gRPC method hay backend đều hoạt động.

Tương tự, UDP không có handshake. Một công cụ báo đã gửi datagram không chứng minh server đã nhận hoặc xử lý datagram đó.

Với mỗi bài test, ghi rõ:

- Điểm đích: Nginx public listener, service nội bộ hay backend trực tiếp.
- Giao thức: HTTP/1.1, HTTP/2, WebSocket, SSE, gRPC, TCP hay UDP.
- Kết quả mong đợi: status, header, message, frame, RPC status hoặc payload.
- Thời hạn: thời gian chờ connect, response và idle.
- Bằng chứng: client output, Nginx log và backend log.

## 3. Kiểm tra cấu hình và module Nginx trước khi test

Trước khi kết luận một giao thức bị lỗi, xác nhận binary có module cần thiết và cấu hình đã được nạp.

~~~bash
nginx -v
nginx -V
nginx -t
nginx -T
~~~

- nginx -v hiển thị phiên bản.
- nginx -V hiển thị tham số build và module được biên dịch.
- nginx -t kiểm tra cú pháp và khả năng mở file tham chiếu.
- nginx -T in cấu hình hiệu lực, bao gồm file include.

Các module thường liên quan:

| Tính năng | Module/cấu hình |
| --- | --- |
| HTTP reverse proxy và WebSocket | ngx_http_proxy_module |
| SSE | ngx_http_proxy_module và response streaming của upstream |
| gRPC | ngx_http_grpc_module; build flag thường dùng là --with-http_grpc_module |
| HTTP/2 | ngx_http_v2_module; build flag là --with-http_v2_module |
| TCP/UDP proxy | ngx_stream_module; build flag là --with-stream |
| Stream TLS termination | ngx_stream_ssl_module; build flag là --with-stream_ssl_module |

Một số module có thể được build động. Khi đó cần nạp module bằng load_module ở context main và bảo đảm file module đúng với binary. Tên/path module tùy package.

Với gRPC, kiểm tra binary có HTTP/2 và gRPC module cần thiết. Với TCP/UDP, kiểm tra stream module. Đừng chỉ nhìn tên image hoặc package mà suy ra module chắc chắn có mặt.

## 4. Công cụ kiểm thử nên dùng

| Công cụ | Giao thức/chức năng | Khi nên dùng |
| --- | --- | --- |
| curl | HTTP/HTTPS, header, upload, SSE và kiểm tra HTTP/2 | Kiểm tra status/header, tải response, theo dõi stream. |
| websocat | WebSocket client và chuyển tiếp dữ liệu | Tương tác frame, kiểm tra ws/wss và message hai chiều. |
| wscat | WebSocket client dạng terminal | Gửi/nhận message thủ công, kiểm tra handshake. |
| grpcurl | gRPC reflection, unary và streaming RPC | Kiểm tra service/method, Protobuf request và RPC status. |
| grpc-health-probe | gRPC Health Checking Protocol | Kiểm tra trạng thái SERVING/NOT_SERVING. |
| openssl s_client | TLS, SNI, certificate và ALPN | Điều tra HTTPS, gRPC TLS hoặc TCP TLS passthrough. |
| nc/ncat | TCP connect và gửi payload đơn giản; một số bản hỗ trợ UDP | Kiểm tra listener và protocol text đơn giản. |
| socat | TCP/UDP relay và gửi/nhận payload | Tạo client/server thử nghiệm và kiểm tra datagram. |
| dig | DNS qua UDP/TCP | Kiểm tra UDP proxy cho DNS và response protocol thực. |
| tcpdump | Quan sát packet trên network interface | Xác định packet có tới Nginx/backend và có response quay lại không. |

Chọn phiên bản công cụ có hỗ trợ giao thức cần kiểm thử. Cú pháp của nc/ncat và websocat có thể khác giữa hệ điều hành; kiểm tra help của bản đang dùng trước khi đưa lệnh vào script tự động.

## 5. Chuẩn bị môi trường và test backend

Một bài test có ý nghĩa cần backend có hành vi xác định. Tránh kiểm thử bằng một backend bất kỳ không biết nó trả gì.

Chuẩn bị các endpoint hoặc service thử nghiệm:

- WebSocket echo: nhận message rồi trả lại đúng message.
- SSE counter: gửi event có id và data theo chu kỳ.
- gRPC service: có reflection hoặc cung cấp proto file, có Health service và ít nhất một RPC unary.
- TCP echo: đọc byte từ client và trả lại byte đó.
- UDP echo hoặc DNS test server: nhận datagram và trả response đúng protocol.

Sơ đồ môi trường:

~~~text
Test runner
    |
    +----> Nginx public endpoint
    |           |
    |           +----> WebSocket backend
    |           +----> SSE backend
    |           +----> gRPC backend
    |           +----> TCP backend
    |           +----> UDP backend
    |
    +----> Backend direct endpoint (đối chiếu)
~~~

Test trực tiếp backend trước để xác nhận backend khỏe. Sau đó chạy cùng một test qua Nginx. Nếu direct test thành công nhưng qua Nginx thất bại, tập trung kiểm tra listener, location, proxy directive, header, TLS và timeout.

## 6. Kiểm thử WebSocket

WebSocket tạo kết nối hai chiều kéo dài. Với WebSocket qua HTTP/1.1, client gửi request Upgrade; server thành công trả **101 Switching Protocols**, rồi hai bên trao đổi WebSocket frame.

### 6.1. Cấu hình Nginx reverse proxy cho WebSocket

Header Upgrade và Connection là hop-by-hop headers, vì vậy cần chuyển tiếp chúng một cách rõ ràng.

~~~nginx
http {
    map $http_upgrade $connection_upgrade {
        default upgrade;
        ''      close;
    }

    upstream websocket_backend {
        server 10.20.1.21:8080;
    }

    server {
        listen 8080;
        server_name ws.example.test;

        location /ws/ {
            proxy_pass http://websocket_backend;
            proxy_http_version 1.1;

            proxy_set_header Upgrade $http_upgrade;
            proxy_set_header Connection $connection_upgrade;
            proxy_set_header Host $host;

            proxy_read_timeout 1h;
            proxy_send_timeout 1h;
        }
    }
}
~~~

map đặt trong context http. Nếu client không gửi Upgrade, Connection được đặt thành close; nếu có Upgrade, Nginx chuyển tiếp giá trị upgrade.

proxy_read_timeout là khoảng thời gian tối đa giữa hai lần đọc liên tiếp từ upstream. Nó không phải thời gian sống tuyệt đối của WebSocket. Nếu không có dữ liệu hoặc heartbeat trong thời gian này, kết nối có thể bị đóng.

### 6.2. Kiểm tra WebSocket bằng websocat

Kết nối tới endpoint:

~~~bash
websocat -v ws://127.0.0.1:8080/ws/
~~~

Với WSS:

~~~bash
websocat -v wss://ws.example.test/ws/
~~~

Sau khi kết nối, nhập message để gửi và quan sát response echo. Dùng Ctrl+C để đóng phiên.

Có thể dùng wscat:

~~~bash
wscat -c ws://127.0.0.1:8080/ws/
~~~

Kết quả handshake mong đợi là 101 Switching Protocols. Nếu dùng TLS, certificate phải được client tin cậy; không tắt xác minh TLS trong test production.

### 6.3. Kiểm tra handshake bằng curl

Curl có thể gửi HTTP Upgrade request để quan sát response header, nhưng không phải công cụ tương tác WebSocket frame đầy đủ:

~~~bash
curl --http1.1 -i -N \
  -H 'Connection: Upgrade' \
  -H 'Upgrade: websocket' \
  -H 'Sec-WebSocket-Version: 13' \
  -H 'Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==' \
  http://127.0.0.1:8080/ws/
~~~

Mong đợi response 101 Switching Protocols cùng các header Upgrade tương ứng. Dùng websocat hoặc wscat để kiểm tra frame, ping/pong và close frame.

### 6.4. Ma trận test WebSocket

| Test case | Cách thực hiện | Kết quả mong đợi |
| --- | --- | --- |
| Handshake hợp lệ | websocat/wscat kết nối đúng path | 101 và client vào trạng thái connected. |
| Sai path | Kết nối path không tồn tại | 404 hoặc response theo routing của ứng dụng. |
| Backend không hoạt động | Dừng echo backend trong lab | Nginx trả lỗi gateway phù hợp và error log ghi lỗi upstream. |
| Gửi message nhỏ | Gửi text ngắn | Backend nhận và trả đúng payload. |
| Gửi message lớn | Gửi payload trong giới hạn hệ thống | Message hoàn chỉnh; nếu vượt limit, client nhận lỗi/đóng theo policy. |
| Ping/pong | Dùng client có hỗ trợ ping hoặc chờ heartbeat | Pong/heartbeat được nhận và kết nối duy trì. |
| Idle timeout | Không gửi traffic lâu hơn timeout đã cấu hình | Kết nối đóng theo timeout hoặc được giữ nhờ heartbeat. |
| Reconnect | Ngắt mạng hoặc restart backend rồi kết nối lại | Client phát hiện close và reconnect theo backoff. |
| Concurrent clients | Mở nhiều phiên đồng thời | Không tăng lỗi connection/file descriptor ngoài ngưỡng thiết kế. |
| WSS | Kết nối qua TLS và hostname đúng | Certificate, SNI và handshake đều hợp lệ. |

### 6.5. Các lỗi thường gặp

- 400/426: request Upgrade hoặc version không đúng với server.
- 404: location/path không khớp hoặc backend không có route.
- 502: Nginx không kết nối được backend hoặc nhận response không hợp lệ.
- 504/đóng kết nối sau thời gian idle: timeout hoặc thiếu heartbeat.
- Kết nối mở được nhưng không có message: backend protocol/application logic hoặc frame handling lỗi.
- Kết nối chỉ lỗi qua Nginx: kiểm tra HTTP version, Upgrade/Connection headers và proxy timeout.

WebSocket có thể dùng cơ chế khác khi chạy qua HTTP/2. Không áp dụng nguyên xi cấu hình HTTP/1.1 Upgrade cho mọi kiến trúc HTTP/2 extended CONNECT; kiểm tra phiên bản Nginx và khả năng của client/backend.

Cấu hình ở mục này kiểm thử WebSocket qua HTTP/1.1 Upgrade. Không suy ra rằng Nginx đang dùng đã hỗ trợ WebSocket extended CONNECT qua HTTP/2; nếu hệ thống yêu cầu chế độ đó, xác minh rõ tính năng ở phiên bản Nginx hoặc gateway thực tế và chạy test tương ứng.

## 7. Kiểm thử SSE (Server-Sent Events)

SSE dùng HTTP response kéo dài để server gửi các event theo chiều server-to-client. Client thường gửi Accept: text/event-stream, server trả Content-Type: text/event-stream và gửi event theo định dạng văn bản.

Một event đơn giản:

~~~text
id: 101
event: update
data: {"state":"ready"}

~~~

Một event kết thúc bằng dòng trống. Nếu thiếu dòng trống, client có thể chưa dispatch event.

### 7.1. Cấu hình Nginx cho SSE

~~~nginx
upstream sse_backend {
    server 10.20.1.22:8080;
}

server {
    listen 8080;
    server_name events.example.test;

    location /events/ {
        proxy_pass http://sse_backend;
        proxy_http_version 1.1;

        proxy_set_header Connection '';
        proxy_buffering off;
        proxy_cache off;

        proxy_read_timeout 1h;
    }
}
~~~

proxy_buffering off giúp Nginx chuyển response tới client ngay khi nhận từ upstream, thay vì đợi buffer đầy hoặc response hoàn tất. Điều này quan trọng với event stream.

Backend nên trả Content-Type: text/event-stream và có thể gửi Cache-Control: no-cache. Có thể dùng header X-Accel-Buffering: no từ upstream để yêu cầu Nginx tắt buffering cho response cụ thể, trừ khi cấu hình đã bỏ qua header này.

Không nhầm curl -N với proxy_buffering off: curl -N tắt buffering ở phía curl, còn proxy_buffering off điều khiển buffering tại Nginx.

### 7.2. Kiểm tra SSE bằng curl

~~~bash
curl -i -N \
  -H 'Accept: text/event-stream' \
  -H 'Cache-Control: no-cache' \
  http://127.0.0.1:8080/events/
~~~

Mong đợi:

- Status 200.
- Content-Type: text/event-stream.
- Kết nối tiếp tục mở.
- Các event xuất hiện theo thời gian, không bị dồn lại tới khi server đóng kết nối.

Để giới hạn thời gian test trên Linux:

~~~bash
timeout 20s curl -i -N \
  -H 'Accept: text/event-stream' \
  http://127.0.0.1:8080/events/
~~~

Lệnh kết thúc sau khoảng 20 giây; việc client đóng kết nối khi hết thời gian không tự động chứng minh server bị lỗi.

### 7.3. Ma trận test SSE

| Test case | Cách thực hiện | Kết quả mong đợi |
| --- | --- | --- |
| Header hợp lệ | curl với Accept text/event-stream | 200 và Content-Type đúng. |
| Event đầu tiên | Quan sát sau khi mở stream | Event đến trong thời gian mong đợi. |
| Event framing | Kiểm tra id/event/data và dòng trống | Client parse được event. |
| Streaming tức thời | So thời điểm backend phát và client nhận | Không bị buffer tới cuối response. |
| Heartbeat | Để stream chạy lâu hơn idle timeout | Comment/heartbeat giữ kết nối nếu ứng dụng hỗ trợ. |
| Reconnect | Ngắt client rồi kết nối lại | Server chấp nhận kết nối mới; client có thể gửi Last-Event-ID. |
| Backend dừng | Dừng SSE backend | Nginx ghi nhận lỗi/đóng stream; client phát hiện disconnect. |
| Client chậm | Đọc dữ liệu chậm có kiểm soát | Quan sát buffering, memory và backpressure. |
| TLS | Truy cập qua HTTPS | Certificate và stream đều hợp lệ. |

### 7.4. Last-Event-ID và reconnect

SSE hỗ trợ trường id trong event. Khi reconnect, browser EventSource có thể gửi header Last-Event-ID để server tiếp tục từ event đã nhận cuối cùng.

Kiểm tra:

1. Nhận event có id.
2. Ngắt kết nối client.
3. Kết nối lại bằng client hỗ trợ Last-Event-ID hoặc tự gửi header.
4. Xác nhận backend tiếp tục đúng vị trí hoặc trả trạng thái phù hợp.

Nginx chuyển request header tới upstream theo cơ chế proxy thông thường, trừ khi cấu hình thay đổi. Ứng dụng vẫn phải triển khai logic lưu/khôi phục event; Nginx không tự quản lý event ID.

### 7.5. Lưu ý khi test SSE

- SSE là một response HTTP dài, không phải WebSocket hai chiều.
- proxy_read_timeout kiểm soát khoảng chờ giữa các lần đọc từ upstream; heartbeat giúp tránh idle timeout.
- Một CDN/load balancer phía trước có thể có timeout riêng.
- Nếu event bị dồn thành từng cụm, kiểm tra buffering ở ứng dụng, Nginx, CDN và client.
- Nếu browser không nhận event, kiểm tra Content-Type, CORS, TLS, response framing và console/network tab.
- Không dùng curl -I để kiểm tra event stream vì HEAD không nhận body stream.

## 8. Kiểm thử gRPC

gRPC thường chạy trên HTTP/2 và dùng Protobuf để mã hóa message. Một RPC có thể là unary, server streaming, client streaming hoặc bidirectional streaming.

Nginx HTTP gRPC module dùng directive grpc_pass để chuyển RPC tới backend gRPC.

### 8.1. Cấu hình gRPC qua HTTP/2

Ví dụ Nginx terminate TLS tại edge và kết nối plaintext HTTP/2 tới backend trong mạng tin cậy:

~~~nginx
upstream grpc_backend {
    server 10.20.1.30:50051;
}

server {
    listen 8443 ssl;
    http2 on;
    server_name grpc.example.test;

    ssl_certificate /etc/nginx/tls/server.crt;
    ssl_certificate_key /etc/nginx/tls/server.key;

    location / {
        grpc_pass grpc://grpc_backend;
        grpc_set_header Host $host;
        grpc_set_header X-Request-ID $request_id;

        grpc_connect_timeout 3s;
        grpc_send_timeout 30s;
        grpc_read_timeout 30s;
    }
}
~~~

Directive http2 on có từ Nginx 1.25.1. Với phiên bản cũ, cú pháp thường dùng là listen 8443 ssl http2; kiểm tra tài liệu đúng phiên bản trước khi áp dụng.

grpc:// dùng HTTP/2 plaintext tới upstream. Nếu upstream dùng TLS, cấu hình grpcs:// và kiểm tra certificate/SNI theo chính sách của môi trường.

Timeout gRPC cần phù hợp với thời lượng RPC. RPC streaming dài có thể cần timeout lớn hơn và heartbeat/keepalive ở đúng lớp.

### 8.2. Kiểm tra HTTP/2 và ALPN

Kiểm tra TLS ALPN:

~~~bash
openssl s_client \
  -connect grpc.example.test:8443 \
  -servername grpc.example.test \
  -alpn h2
~~~

Kết quả mong đợi có negotiated protocol h2. Nếu không đàm phán được HTTP/2, gRPC client có thể thất bại dù TLS handshake thành công.

Có thể kiểm tra HTTP/2 bằng curl:

~~~bash
curl -v --http2 --cacert ca.crt https://grpc.example.test:8443/
~~~

Lệnh này kiểm tra khả năng HTTP/2/TLS ở endpoint; nó không thay thế một RPC gRPC hợp lệ.

### 8.3. Kiểm tra gRPC bằng grpcurl

Nếu backend bật server reflection:

~~~bash
grpcurl -plaintext 127.0.0.1:50051 list
~~~

Qua Nginx TLS:

~~~bash
grpcurl -cacert ca.crt grpc.example.test:8443 list
~~~

Nếu server tắt reflection, cung cấp proto file:

~~~bash
grpcurl \
  -plaintext \
  -import-path ./proto \
  -proto service.proto \
  127.0.0.1:50051 \
  package.Service/Method
~~~

Gửi unary request:

~~~bash
grpcurl \
  -plaintext \
  -d '{"name":"nginx-test"}' \
  127.0.0.1:50051 \
  package.Greeter/SayHello
~~~

Đối với endpoint TLS có CA riêng, dùng -cacert trỏ tới CA tin cậy. Không dùng tùy chọn bỏ xác minh certificate trong test production.

### 8.4. Kiểm tra gRPC Health Checking Protocol

Nếu backend triển khai grpc.health.v1.Health:

~~~bash
grpcurl -plaintext \
  -d '{"service":""}' \
  127.0.0.1:50051 \
  grpc.health.v1.Health/Check
~~~

Hoặc:

~~~bash
grpc-health-probe -addr=127.0.0.1:50051
~~~

Kết quả mong đợi là trạng thái SERVING. Health service phải được backend triển khai; Nginx không tự tạo gRPC health endpoint.

### 8.5. Ma trận test gRPC

| Test case | Cách thực hiện | Kết quả mong đợi |
| --- | --- | --- |
| HTTP/2 ALPN | openssl s_client với -alpn h2 | Negotiated protocol là h2. |
| Reflection | grpcurl list | Liệt kê service nếu reflection bật. |
| Proto fallback | grpcurl với -proto và -import-path | Nạp được service/method từ proto. |
| Health | grpcurl Health/Check hoặc grpc-health-probe | SERVING khi backend sẵn sàng. |
| Unary RPC | grpcurl gọi method với JSON payload | Nhận response Protobuf được giải mã thành JSON. |
| Sai method | Gọi method không tồn tại | gRPC status phù hợp, thường UNIMPLEMENTED. |
| Invalid payload | Gửi JSON không đúng schema | Client/tool báo lỗi encode hoặc RPC INVALID_ARGUMENT theo cách xử lý của server. |
| Backend unavailable | Dừng gRPC backend trong lab | Gateway error và Nginx error log cho biết upstream failure. |
| Server streaming | Gọi method trả nhiều message | Client nhận đủ message theo thứ tự. |
| Client/bidi streaming | Gửi nhiều message qua stream | Backend xử lý đúng luồng và trả kết quả. |
| Deadline | Gửi RPC có deadline ngắn | RPC kết thúc theo deadline, thường DEADLINE_EXCEEDED nếu hết hạn. |
| TLS trust | Dùng CA đúng/sai | CA đúng thành công; CA sai bị từ chối. |

### 8.6. HTTP status và gRPC status không giống nhau

Một RPC có thể nhận HTTP status 200 nhưng kết thúc với gRPC status khác OK trong trailer grpc-status. Ví dụ, ứng dụng trả NOT_FOUND hoặc UNAVAILABLE vẫn có thể dùng HTTP 200 ở tầng transport.

Vì vậy, không chỉ kiểm tra HTTP status trong access log. Dùng grpcurl hoặc gRPC client để đọc RPC status và message. Nếu log Nginx cần hỗ trợ điều tra, kết hợp request ID, upstream address, timing và application log.

### 8.7. Lỗi gRPC thường gặp

- UNAVAILABLE: backend/network không sẵn sàng, connection reset hoặc gateway lỗi.
- DEADLINE_EXCEEDED: RPC quá deadline hoặc timeout ở một hop.
- UNIMPLEMENTED: method/service không tồn tại hoặc route sai.
- UNAUTHENTICATED / PERMISSION_DENIED: authentication/authorization.
- RESOURCE_EXHAUSTED: quota, message size hoặc tài nguyên bị giới hạn.
- HTTP 502/504 từ Nginx: kiểm tra gRPC upstream connect/read, HTTP/2 và backend logs.

gRPC có thể dùng trailer để truyền status cuối cùng. Công cụ HTTP thông thường có thể không diễn giải đầy đủ RPC status.

## 9. Kiểm thử TCP proxy bằng Nginx stream

TCP proxy chuyển tiếp luồng byte. Nginx stream không phân tích HTTP method, URI hay HTTP status ở tầng application.

### 9.1. Cấu hình TCP proxy

Directive stream nằm ở cấp main, cùng cấp với http, không đặt bên trong http.

~~~nginx
stream {
    upstream tcp_backend {
        server 10.20.1.40:9000;
    }

    server {
        listen 9000;
        proxy_connect_timeout 3s;
        proxy_timeout 1m;
        proxy_pass tcp_backend;
    }
}
~~~

- listen 9000 mở TCP listener.
- proxy_connect_timeout giới hạn thời gian kết nối tới upstream.
- proxy_timeout giới hạn khoảng thời gian giữa hai lần đọc/ghi tiếp theo trong phiên proxy.
- proxy_pass xác định upstream.

Nếu stream module được build động, nạp module ở main context. Kiểm tra nginx -V và nginx -T.

### 9.2. Kiểm tra TCP connect

~~~bash
nc -vz -w 2 127.0.0.1 9000
~~~

Kết quả thành công chứng minh TCP handshake tới listener Nginx thành công. Nó chưa chứng minh Nginx kết nối được upstream hoặc dữ liệu được chuyển tiếp đúng.

### 9.3. Kiểm tra payload với TCP echo service

Nếu backend là echo service, gửi payload:

~~~bash
printf 'hello-nginx\n' | nc -w 2 127.0.0.1 9000
~~~

Mong đợi backend echo lại đúng payload. Cú pháp timeout/đóng stdin khác nhau giữa các bản netcat; nếu lệnh không kết thúc đúng, dùng socat hoặc client chuyên dụng của protocol.

Với socat:

~~~bash
printf 'hello-nginx\n' | socat -T2 - TCP:127.0.0.1:9000
~~~

Một TCP service có protocol nhị phân cần client biết đúng framing, byte order và handshake. Gửi chuỗi text tùy ý không phải test hợp lệ cho mọi TCP service.

### 9.4. Kiểm tra TLS passthrough

Nếu backend tự terminate TLS và Nginx stream chỉ chuyển tiếp TCP:

~~~bash
openssl s_client \
  -connect 127.0.0.1:9000 \
  -servername tcp.example.test
~~~

Client thực hiện TLS handshake xuyên qua Nginx tới backend. Certificate được trình bày là certificate của backend, không phải certificate HTTP server của Nginx.

Đây là TLS passthrough. Nếu Nginx terminate TLS ở HTTP hoặc stream layer, certificate được client thấy là certificate tại Nginx và luồng phía upstream được cấu hình riêng.

### 9.5. Ma trận test TCP

| Test case | Cách thực hiện | Kết quả mong đợi |
| --- | --- | --- |
| Listener mở | nc -vz Nginx host port | TCP handshake thành công. |
| Upstream down | Dừng backend trong lab | Nginx không tạo được phiên upstream; stream log/error log ghi lỗi. |
| Payload echo | Gửi chuỗi thử tới echo backend | Nhận lại đúng bytes. |
| Payload lớn | Gửi payload trong giới hạn thiết kế | Không mất/cắt dữ liệu; latency và memory ổn định. |
| Half-close | Client đóng chiều gửi nhưng chờ response | Hành vi phù hợp với protocol và backend. |
| Idle timeout | Để phiên không có dữ liệu | Phiên đóng theo proxy_timeout hoặc timeout của peer. |
| TLS passthrough | openssl s_client qua listener stream | TLS handshake và certificate backend đúng. |
| Concurrent sessions | Mở nhiều kết nối song song | Không cạn worker connections/file descriptors ngoài ngưỡng. |
| Client disconnect | Ngắt client giữa phiên | Upstream session được giải phóng theo hành vi proxy. |

## 10. Kiểm thử UDP proxy bằng Nginx stream

UDP chuyển từng datagram, không có handshake và không có khái niệm kết nối đáng tin cậy giống TCP. Nginx stream tạo session logic dựa trên trao đổi datagram và timeout.

### 10.1. Cấu hình UDP proxy

Ví dụ proxy DNS qua UDP:

~~~nginx
stream {
    upstream dns_backend {
        server 10.20.1.53:53;
    }

    server {
        listen 5353 udp;
        proxy_connect_timeout 2s;
        proxy_timeout 5s;
        proxy_responses 1;
        proxy_pass dns_backend;
    }
}
~~~

listen 5353 udp mở UDP listener. proxy_responses 1 báo Nginx chờ một response datagram từ upstream cho mỗi phiên logic trong ví dụ DNS đơn giản. Giá trị cần phù hợp với protocol; không dùng một response count cố định cho mọi giao thức UDP.

### 10.2. Kiểm tra UDP DNS bằng dig

~~~bash
dig @127.0.0.1 -p 5353 example.com A +time=2 +tries=1
~~~

Mong đợi có DNS response với question/answer hợp lệ và status DNS phù hợp. So sánh cùng query trực tiếp tới DNS backend để tách lỗi backend khỏi lỗi proxy.

Nếu DNS server được cấu hình dùng TCP fallback khi response lớn hoặc bị truncate, test riêng TCP DNS trên listener TCP tương ứng. UDP và TCP là hai đường kiểm thử riêng.

### 10.3. Kiểm tra UDP bằng socat hoặc netcat

Nếu backend là UDP echo service, dùng socat:

~~~bash
printf 'udp-probe\n' | socat -T2 - UDP:127.0.0.1:5354
~~~

Hoặc một số bản netcat:

~~~bash
printf 'udp-probe\n' | nc -u -w 1 127.0.0.1 5354
~~~

Các lệnh trên chỉ chứng minh được round trip nếu phía server có echo response và client nhận lại payload. UDP không có handshake; việc client không nhận response có thể do packet loss, firewall, server không phản hồi hoặc protocol payload sai.

### 10.4. Ma trận test UDP

| Test case | Cách thực hiện | Kết quả mong đợi |
| --- | --- | --- |
| UDP listener | Gửi datagram tới port Nginx | Packet được nhận; không suy ra thành công chỉ từ lệnh send. |
| DNS query | dig qua Nginx UDP listener | Nhận DNS response hợp lệ. |
| Backend down | Dừng DNS/UDP backend | Query timeout; stream log cho biết session/upstream nếu có. |
| Sai payload | Gửi datagram không đúng protocol | Backend bỏ qua hoặc trả lỗi theo protocol; không nhất thiết Nginx trả HTTP status. |
| Response count | Thử protocol có số response xác định | proxy_responses phù hợp, session kết thúc đúng. |
| Timeout | Gửi datagram nhưng backend không trả lời | Session đóng theo proxy_timeout hoặc behavior đã cấu hình. |
| Packet loss | Mô phỏng mất packet trong lab | Đo tỷ lệ mất và khả năng retry của protocol/client. |
| Payload lớn | Gửi datagram trong giới hạn protocol/path MTU | Không phân mảnh ngoài dự kiến hoặc mất packet. |
| Concurrent clients | Tạo nhiều client UDP trong môi trường test | Session/resource usage nằm trong giới hạn. |

### 10.5. Những điều UDP không đảm bảo

- UDP không đảm bảo packet tới đích.
- UDP không đảm bảo thứ tự datagram.
- UDP không tự retransmit khi mất packet.
- UDP send thành công ở client chỉ có nghĩa datagram được giao cho network stack cục bộ.
- Không có response không đủ để kết luận Nginx không forward; cần packet capture hoặc log ở backend.

Với DNS, NTP, syslog hoặc protocol UDP khác, dùng client hiểu protocol đó thay vì chỉ dùng netcat. Xác định rõ một request có thể tạo bao nhiêu response datagram.

## 11. TLS termination và TLS passthrough khi kiểm thử

Hai kiến trúc có điểm quan sát khác nhau:

| Kiến trúc | TLS được giải mã ở đâu? | Client thấy certificate nào? | Nginx hiểu gì? |
| --- | --- | --- | --- |
| HTTP reverse proxy TLS termination | Nginx HTTP server | Certificate của Nginx | HTTP path, header, status và upstream. |
| Stream TLS termination | Nginx stream với SSL module | Certificate của Nginx | TCP/TLS session ở mức stream; không tự phân tích HTTP. |
| Stream TLS passthrough | Backend | Certificate của backend | Nginx chuyển tiếp TCP; có thể dùng SNI preread nếu cấu hình module phù hợp. |
| TLS từ Nginx tới upstream | Nginx tạo TLS connection outbound | Client vẫn thấy certificate của edge; Nginx cần xác minh upstream certificate theo cấu hình | Nginx giải mã client-side request rồi mã hóa lại tới upstream. |

Kiểm thử:

- Certificate, hostname và SNI.
- TLS protocol/cipher theo policy.
- ALPN h2 khi cần gRPC.
- Trust chain và expiry.
- Behavior khi upstream certificate sai.
- Client disconnect và handshake timeout.
- Log ở đúng lớp terminate TLS.

Không dùng -k hoặc -insecure như kết quả pass trong production. Có thể dùng trong lab để tách lỗi trust khỏi lỗi routing, nhưng phải ghi rõ phép thử đã bỏ xác minh certificate.

## 12. Logging và metrics khi kiểm thử giao thức

### 12.1. HTTP access log

Với WebSocket, SSE và gRPC, access log HTTP thường được ghi khi request/response hoàn tất hoặc kết nối kết thúc. Một phiên WebSocket/SSE kéo dài có thể không có dòng access log ngay khi handshake thành công; dòng log chỉ xuất hiện khi phiên kết thúc.

Ví dụ format:

~~~nginx
http {
    log_format protocol_test
        '$remote_addr [$time_iso8601] '
        '"$request_method $uri" $status '
        'request_time=$request_time '
        'upstream=$upstream_addr '
        'upstream_status=$upstream_status '
        'upstream_connect_time=$upstream_connect_time '
        'upstream_header_time=$upstream_header_time '
        'upstream_response_time=$upstream_response_time';

    access_log /var/log/nginx/protocol-access.log protocol_test;
}
~~~

Không log raw Authorization, Cookie, token hoặc query string nhạy cảm. Dùng request ID nếu cần nối log với backend.

### 12.2. Stream access log

TCP/UDP proxy dùng stream log module và stream context, không dùng HTTP access log format.

~~~nginx
stream {
    log_format stream_test
        '$remote_addr [$time_local] '
        '$protocol $status '
        'sent=$bytes_sent received=$bytes_received '
        'session_time=$session_time '
        'upstream=$upstream_addr '
        'connect_time=$upstream_connect_time '
        'upstream_sent=$upstream_bytes_sent '
        'upstream_received=$upstream_bytes_received';

    access_log /var/log/nginx/stream-access.log stream_test;

    # upstream/server blocks nằm tại đây
}
~~~

Các biến stream giúp kiểm tra protocol, byte count, thời gian session và upstream. Với UDP, log session không tương đương một dòng cho mỗi datagram; diễn giải theo session behavior và protocol.

### 12.3. Metrics cần theo dõi

- Số kết nối active và số session mới.
- Tỷ lệ handshake WebSocket thành công/thất bại.
- Số reconnect và close bất thường.
- Số SSE stream đang mở và thời gian sống.
- gRPC call rate, RPC status, latency và message size.
- TCP connect failure, session duration, bytes sent/received.
- UDP datagram/response rate, timeout và packet loss nếu đo được.
- Nginx worker connections, file descriptors, CPU và memory.
- Backend queue, connection pool, restart và dependency latency.

Nginx access log không phải nguồn duy nhất để đo số frame WebSocket hoặc event SSE. Nếu cần số liệu message-level, instrument ở ứng dụng hoặc dùng telemetry của protocol.

## 13. Kiểm thử timeout, reconnect và tải đồng thời

Các kết nối kéo dài cần được test theo thời gian, không chỉ kiểm tra handshake một lần.

| Giao thức | Timeout cần xem | Test hành vi |
| --- | --- | --- |
| WebSocket | proxy_read_timeout, timeout ở LB/CDN và heartbeat | Giữ idle, gửi ping/pong, reconnect sau disconnect. |
| SSE | proxy_read_timeout và timeout ở các proxy phía trước | Giữ stream lâu, heartbeat, Last-Event-ID và client chậm. |
| gRPC | RPC deadline, grpc_read_timeout, timeout ở client/LB | Unary chậm, streaming dài, deadline ngắn/dài. |
| TCP | proxy_connect_timeout, proxy_timeout | Connect chậm, idle, half-close và backend restart. |
| UDP | proxy_timeout, protocol retry/response timeout | Không response, response chậm, packet loss và datagram lặp. |

### 13.1. Tải đồng thời

Tăng số phiên từ từ và quan sát:

- Nginx worker_connections và số file descriptor.
- Giới hạn connection ở load balancer và backend.
- Memory buffer và temporary file usage.
- CPU khi mã hóa TLS.
- Số session bị reset hoặc timeout.
- Backend queue và connection pool.

Không tạo tải lớn lên endpoint production khi chưa có giới hạn, cửa sổ kiểm thử và sự đồng ý vận hành. Với lab, đặt ngưỡng client/session rõ ràng và dừng khi error rate hoặc tài nguyên vượt ngưỡng.

### 13.2. Retry và idempotency

WebSocket reconnect có thể mở session mới; ứng dụng cần xác định cách phục hồi trạng thái. SSE có thể dùng Last-Event-ID. gRPC client có thể retry theo service config hoặc application logic. TCP/UDP protocol có retry riêng.

Nginx không thể tự bảo đảm thao tác nghiệp vụ được thực hiện đúng một lần. Với request ghi hoặc RPC có side effect, thiết kế idempotency key và semantics retry ở ứng dụng.

## 14. Ma trận test tổng hợp cho một lần release

| Nhóm | Smoke test | Functional test | Failure test | Performance/soak |
| --- | --- | --- | --- | --- |
| WebSocket | Handshake 101 | Text/binary frame, ping/pong, close | Backend down, idle timeout, reconnect | Concurrent long-lived sessions |
| SSE | 200 + event-stream | Event framing, heartbeat, Last-Event-ID | Buffering, backend disconnect, timeout | Nhiều stream mở lâu |
| gRPC | HTTP/2 + health SERVING | Unary và streaming method | Deadline, unavailable, invalid method, TLS trust | RPC concurrency và latency |
| TCP | TCP connect | Echo/protocol payload | Upstream refused/reset, idle timeout | Concurrent sessions và throughput |
| UDP | Protocol query | Echo/DNS response | No response, malformed datagram, packet loss | Datagram rate, loss và session resource |

Một test chỉ được đánh dấu PASS khi kết quả được so sánh với expected result đã ghi trước. Không đánh dấu pass chỉ vì client command kết thúc với exit code 0; cần xác nhận payload/response/status thực tế.

## 15. Quy trình kiểm thử trong CI/CD

Một pipeline kiểm thử có thể chia thành các giai đoạn:

1. Kiểm tra cấu hình Nginx bằng nginx -t.
2. Khởi chạy Nginx và backend test trong network cô lập.
3. Chạy HTTP smoke test cho từng virtual host.
4. Chạy WebSocket handshake và message echo.
5. Chạy SSE stream và xác nhận event tới trước deadline.
6. Chạy gRPC health, unary và method test.
7. Chạy TCP connect và payload echo.
8. Chạy UDP protocol query hoặc echo round trip.
9. Chạy failure injection có kiểm soát: backend dừng, timeout, sai certificate.
10. Thu thập access/error/stream logs và đối chiếu request ID.
11. Chạy concurrency/soak test theo giới hạn đã định.
12. Lưu kết quả, phiên bản Nginx, module/build flags và test artifact.

Test trong CI nên dùng backend deterministic. Nếu test phụ thuộc public DNS, Internet hoặc dịch vụ ngoài, cần tách thành integration test và quy định rõ khi dependency ngoài không sẵn sàng.

## 16. Lab A: WebSocket và SSE

### 16.1. Chuẩn bị Nginx

Cấu hình hai upstream:

~~~nginx
http {
    map $http_upgrade $connection_upgrade {
        default upgrade;
        '' close;
    }

    upstream ws_backend {
        server 127.0.0.1:9101;
    }

    upstream sse_backend {
        server 127.0.0.1:9102;
    }

    server {
        listen 127.0.0.1:8080;

        location /ws/ {
            proxy_pass http://ws_backend;
            proxy_http_version 1.1;
            proxy_set_header Upgrade $http_upgrade;
            proxy_set_header Connection $connection_upgrade;
            proxy_read_timeout 60s;
        }

        location /events/ {
            proxy_pass http://sse_backend;
            proxy_http_version 1.1;
            proxy_set_header Connection '';
            proxy_buffering off;
            proxy_cache off;
            proxy_read_timeout 60s;
        }
    }
}
~~~

Khởi chạy hai backend lab: một WebSocket echo ở port 9101 và một SSE counter ở port 9102.

### 16.2. Kiểm tra WebSocket

~~~bash
websocat -v ws://127.0.0.1:8080/ws/
~~~

Gửi nhiều message, quan sát echo, ping/pong và đóng kết nối. Dừng backend rồi thử kết nối lại để xác nhận lỗi gateway và log.

### 16.3. Kiểm tra SSE

~~~bash
timeout 15s curl -i -N \
  -H 'Accept: text/event-stream' \
  http://127.0.0.1:8080/events/
~~~

Xác nhận status, Content-Type, event ID và khoảng cách giữa các event. Nếu event chỉ xuất hiện cuối cùng, kiểm tra buffering ở backend và Nginx.

### 16.4. Tiêu chí hoàn thành

- WebSocket nhận 101 và echo đúng message.
- SSE trả 200, Content-Type đúng và event được nhận theo thời gian.
- Khi backend dừng, client nhận biết disconnect.
- Log Nginx và backend có thể đối chiếu bằng timestamp/request ID.

## 17. Lab B: gRPC qua Nginx

### 17.1. Chuẩn bị

Cần một gRPC backend có:

- Reflection hoặc proto file.
- Health service.
- Một unary RPC.
- Nếu có thể, một server-streaming RPC.

Nginx lắng nghe TLS/HTTP2 ở port lab và dùng grpc_pass tới backend.

### 17.2. Kiểm tra backend trực tiếp

~~~bash
grpcurl -plaintext 127.0.0.1:50051 list
~~~

Nếu reflection tắt, dùng -proto và -import-path. Kiểm tra health:

~~~bash
grpcurl -plaintext \
  -d '{"service":""}' \
  127.0.0.1:50051 \
  grpc.health.v1.Health/Check
~~~

### 17.3. Kiểm tra qua Nginx

~~~bash
grpcurl -cacert ca.crt grpc.example.test:8443 list
~~~

Gọi unary method bằng đúng proto:

~~~bash
grpcurl -cacert ca.crt \
  -d '{"name":"nginx-lab"}' \
  grpc.example.test:8443 \
  package.Greeter/SayHello
~~~

### 17.4. Tiêu chí hoàn thành

- TLS handshake và ALPN h2 thành công.
- Reflection hoặc proto descriptor được nạp đúng.
- Health service báo SERVING.
- Unary RPC trả response mong đợi.
- Khi backend dừng, client nhận RPC/gateway error và log có upstream evidence.
- Deadline ngắn tạo kết quả timeout có thể tái hiện.

## 18. Lab C: TCP và UDP stream proxy

### 18.1. Chuẩn bị TCP echo backend

Chạy một TCP echo server trong môi trường lab tại port 9201. Cấu hình Nginx stream:

~~~nginx
stream {
    upstream tcp_echo_backend {
        server 127.0.0.1:9201;
    }

    server {
        listen 9200;
        proxy_connect_timeout 2s;
        proxy_timeout 30s;
        proxy_pass tcp_echo_backend;
    }
}
~~~

### 18.2. Kiểm tra TCP

~~~bash
nc -vz 127.0.0.1 9200
printf 'tcp-probe\n' | socat -T2 - TCP:127.0.0.1:9200
~~~

Xác nhận echo payload giống dữ liệu gửi. Dừng backend và thử lại; kiểm tra stream error log.

### 18.3. Chuẩn bị UDP DNS backend

Ví dụ Nginx chuyển tiếp tới DNS resolver trong lab:

~~~nginx
stream {
    upstream dns_backend {
        server 127.0.0.1:5353;
    }

    server {
        listen 5354 udp;
        proxy_timeout 3s;
        proxy_responses 1;
        proxy_pass dns_backend;
    }
}
~~~

Không dùng cùng một port listener đã được khai báo ở server block khác. Nếu ghép hai ví dụ TCP và UDP vào cùng file, đặt các upstream và server block cùng trong một stream context.

### 18.4. Kiểm tra UDP

~~~bash
dig @127.0.0.1 -p 5354 example.com A +time=2 +tries=1
~~~

So sánh response khi truy vấn trực tiếp backend và qua Nginx. Nếu timeout, kiểm tra UDP listener, firewall, route, upstream DNS và packet capture.

### 18.5. Tiêu chí hoàn thành

- TCP connect tới listener Nginx thành công.
- TCP echo trả đúng payload.
- UDP DNS query nhận DNS response hợp lệ.
- Khi backend không phản hồi, client timeout đúng giới hạn và Nginx stream log ghi nhận session.
- Phân biệt được lỗi TCP connect với lỗi UDP không có response.

## 19. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| WebSocket không nhận 101 | Thiếu Upgrade/Connection header, sai HTTP version hoặc route | websocat -v, Nginx config và upstream log. |
| WebSocket 101 nhưng không có message | Backend/frame logic hoặc client không gửi đúng payload | Thử backend trực tiếp và client khác. |
| WebSocket đóng sau thời gian idle | proxy_read_timeout hoặc timeout ở CDN/LB | Kiểm tra heartbeat và timeout mọi hop. |
| WebSocket 502 | Backend không nghe port hoặc kết nối bị reset | Error log, upstream address và backend listener. |
| SSE trả 200 nhưng không có event | Backend không phát event, sai Content-Type hoặc event framing | curl -iN trực tiếp tới backend. |
| SSE event bị dồn lại | Buffering tại Nginx, upstream, CDN hoặc ứng dụng | proxy_buffering off, X-Accel-Buffering và kiểm tra từng hop. |
| SSE disconnect định kỳ | Idle timeout hoặc thiếu heartbeat | Đối chiếu proxy_read_timeout và LB/CDN timeout. |
| SSE reconnect mất event | Ứng dụng không xử lý Last-Event-ID | Kiểm tra event id và backend replay logic. |
| gRPC báo protocol error | HTTP/2/ALPN không được thương lượng hoặc sai upstream protocol | openssl s_client -alpn h2, grpcurl và config http2. |
| grpcurl list thất bại | Reflection bị tắt hoặc không có descriptor | Dùng proto file với -import-path/-proto. |
| gRPC UNAVAILABLE | Backend/network unavailable hoặc gateway failure | grpcurl trực tiếp, Nginx error log, backend health. |
| gRPC DEADLINE_EXCEEDED | Client deadline hoặc proxy/upstream timeout | So sánh RPC deadline và grpc_read_timeout. |
| gRPC HTTP 200 nhưng RPC lỗi | Trailer grpc-status khác 0 | Dùng grpcurl/client gRPC để đọc RPC status. |
| TCP connect thành công nhưng payload sai | Chỉ listener hoạt động, protocol/backend sai | Test echo/protocol trực tiếp tới backend. |
| TCP connect refused | Listener không chạy hoặc sai port | ss -lntp, nginx -T, stream error log. |
| TCP session bị đóng khi idle | proxy_timeout hoặc backend/client timeout | Kiểm tra khoảng idle và keepalive của protocol. |
| TLS passthrough trình certificate sai | SNI/backend routing hoặc TLS terminate nhầm lớp | openssl s_client với -servername, kiểm tra stream routing. |
| UDP client gửi nhưng không có response | UDP không có handshake; backend/firewall/protocol có thể không phản hồi | dig/socat với server echo, tcpdump ở Nginx và backend. |
| UDP DNS query timeout | Sai upstream/port, firewall UDP hoặc DNS backend không trả lời | dig trực tiếp backend, tcpdump UDP port 53. |
| UDP response bị mất | Packet loss, NAT/timeout hoặc response count không phù hợp | Capture hai phía, kiểm tra proxy_responses và proxy_timeout. |
| Stream log không xuất hiện như mong đợi | Đang xem HTTP access log hoặc session chưa kết thúc | Kiểm tra stream access_log và trạng thái session. |
| Nginx báo unknown directive grpc_pass | gRPC module không có hoặc chưa load | nginx -V, load_module và nginx -t. |
| Nginx báo unknown directive stream | Stream module không có hoặc chưa load | nginx -V, load_module và package module. |

### Quy trình chẩn đoán ngắn

1. Xác định đúng giao thức và listener đang được test.
2. Kiểm tra DNS và TCP connect nếu giao thức chạy trên TCP.
3. Với TLS, kiểm tra certificate, SNI và ALPN.
4. Kiểm tra cấu hình hiệu lực bằng nginx -T và cú pháp bằng nginx -t.
5. Test backend trực tiếp bằng client cùng giao thức.
6. Test qua Nginx với cùng payload và timeout.
7. Đọc HTTP access/error log hoặc stream log đúng context.
8. Đối chiếu backend log, request ID, timestamp và upstream address.
9. Kiểm tra timeout, buffering, reconnect, retry và resource limits.
10. Lặp lại sau khi sửa và lưu lại expected/actual result.

## 20. Checklist kiểm thử trước release

### Cấu hình và môi trường

- [ ] Nginx version và module cần thiết đã được xác nhận.
- [ ] nginx -t thành công và nginx -T phản ánh cấu hình dự kiến.
- [ ] Listener, port, protocol và TLS termination đúng kiến trúc.
- [ ] Backend test có hành vi xác định và có thể kiểm tra trực tiếp.
- [ ] DNS, firewall và route được kiểm tra từ đúng network namespace.

### WebSocket

- [ ] Handshake trả 101.
- [ ] Message hai chiều và payload lớn trong giới hạn hoạt động.
- [ ] Ping/pong, close và reconnect được kiểm thử.
- [ ] Idle timeout và heartbeat phù hợp.
- [ ] TLS/WSS certificate và SNI đúng.

### SSE

- [ ] Response trả 200 và Content-Type text/event-stream.
- [ ] Event có framing hợp lệ và được nhận theo thời gian.
- [ ] Buffering được kiểm soát tại Nginx và các proxy khác.
- [ ] Heartbeat, idle timeout và Last-Event-ID được kiểm thử.
- [ ] Backend disconnect và client reconnect có hành vi dự kiến.

### gRPC

- [ ] HTTP/2 và ALPN h2 thành công.
- [ ] Reflection hoặc proto file được cấu hình.
- [ ] Health service báo SERVING.
- [ ] Unary và các loại streaming cần dùng đều được test.
- [ ] RPC status/trailer, deadline và TLS trust được xác nhận.

### TCP/UDP

- [ ] TCP connect và payload/protocol test được chạy riêng.
- [ ] TCP timeout, idle, half-close và backend failure được test.
- [ ] UDP test dùng protocol client hoặc echo response có kiểm chứng.
- [ ] Không xem UDP send success là round-trip success.
- [ ] UDP timeout, packet loss và response count được đánh giá.
- [ ] Stream log được bật và đọc đúng context.

### Vận hành

- [ ] Access/error/stream log có đủ dữ liệu nhưng không lộ credential.
- [ ] Metrics connection, latency, error rate và tài nguyên được theo dõi.
- [ ] Test concurrency/soak nằm trong giới hạn an toàn.
- [ ] Failure test có rollback và không tác động ngoài phạm vi.
- [ ] Kết quả test được lưu cùng version Nginx, image và cấu hình.

## 21. Bài tập và câu hỏi tự kiểm tra

### Bài 1. Chọn công cụ

Một endpoint nhận WebSocket, một endpoint SSE, một gRPC service và một DNS UDP proxy. Chọn công cụ phù hợp cho từng endpoint và nêu kết quả cần quan sát.

### Bài 2. WebSocket handshake

Một WebSocket client nhận 400 thay vì 101. Kiểm tra những header và directive nào trong Nginx? Vì sao proxy_http_version 1.1 quan trọng với HTTP/1.1 Upgrade?

### Bài 3. WebSocket idle

WebSocket kết nối thành công nhưng đóng sau 60 giây không hoạt động. Xây dựng cách kiểm tra proxy_read_timeout, timeout CDN/LB và heartbeat.

### Bài 4. SSE buffering

curl -N chỉ nhận event khi backend đóng response. Thiết kế các phép thử để xác định buffering xảy ra ở ứng dụng, Nginx hay CDN.

### Bài 5. SSE reconnect

Một client reconnect nhưng bỏ lỡ event. Mô tả cách dùng id và Last-Event-ID, cùng trách nhiệm của ứng dụng.

### Bài 6. gRPC HTTP/2

TLS handshake thành công nhưng grpcurl báo lỗi protocol. Nêu cách kiểm tra ALPN h2, Nginx HTTP/2 listener và gRPC module.

### Bài 7. gRPC status

Nginx access log cho thấy HTTP 200 nhưng client nhận gRPC NOT_FOUND. Giải thích vì sao hai kết quả có thể cùng đúng.

### Bài 8. gRPC reflection

grpcurl list không hoạt động nhưng server vẫn có RPC. Viết cách gọi method bằng proto file và mô tả các file/import path cần cung cấp.

### Bài 9. TCP proxy

nc -vz tới Nginx thành công nhưng ứng dụng không nhận được payload. Thiết kế test trực tiếp backend, echo payload, stream log và packet capture.

### Bài 10. UDP proxy

nc -u gửi datagram không báo lỗi nhưng client không nhận response. Vì sao không thể kết luận UDP proxy hoạt động? Dùng dig hoặc echo server để xác minh round trip.

### Bài 11. TLS passthrough

Client kết nối TCP thành công nhưng nhận certificate sai. Kiểm tra SNI và xác định TLS đang terminate ở Nginx hay backend.

### Bài 12. Test release

Thiết kế test matrix gồm smoke, functional, negative, timeout và soak cho cả năm giao thức. Nêu điều kiện PASS/FAIL có thể đo được.

### Câu hỏi tự kiểm tra

1. Vì sao HTTP GET 200 không chứng minh WebSocket hoạt động?
2. WebSocket HTTP/1.1 handshake thành công trả status nào?
3. Vì sao cần proxy_http_version 1.1 cho HTTP/1.1 Upgrade?
4. Upgrade và Connection có phải hop-by-hop header không?
5. proxy_read_timeout đo tổng thời gian sống của WebSocket hay khoảng idle giữa các lần đọc?
6. Ping/pong và heartbeat có tác dụng gì?
7. SSE khác WebSocket ở hướng truyền dữ liệu nào?
8. SSE event kết thúc bằng cấu trúc nào?
9. Vì sao curl -N không thay thế proxy_buffering off?
10. Last-Event-ID được dùng trong tình huống nào?
11. gRPC thường dùng transport nào?
12. ALPN h2 xác nhận điều gì?
13. grpcurl list phụ thuộc tính năng nào của server?
14. Khi reflection tắt, grpcurl dùng proto file ra sao?
15. gRPC Health Checking Protocol báo trạng thái nào khi sẵn sàng?
16. HTTP 200 có thể đi cùng gRPC status lỗi không?
17. grpc_read_timeout khác RPC deadline thế nào?
18. TCP connect test có chứng minh payload tới backend không?
19. Nginx stream khác Nginx http ở tầng xử lý nào?
20. Vì sao stream block không nằm bên trong http block?
21. UDP có handshake không?
22. Vì sao UDP send success không chứng minh server nhận packet?
23. proxy_responses điều khiển điều gì trong stream UDP?
24. Khi nào dùng dig thay cho netcat?
25. TLS passthrough khác TLS termination thế nào?
26. openssl s_client có thể kiểm tra SNI và ALPN ra sao?
27. HTTP access log khác stream access log như thế nào?
28. Vì sao session log của WebSocket/SSE có thể chỉ xuất hiện khi kết nối kết thúc?
29. Khi test tải đồng thời cần quan sát những tài nguyên nào?
30. Vì sao cần test backend trực tiếp trước khi test qua Nginx?

## 22. Kiến thức cần ghi nhớ

- Chọn công cụ theo protocol: websocat/wscat cho WebSocket, curl -N cho SSE, grpcurl/grpc-health-probe cho gRPC, nc/socat cho TCP và dig hoặc UDP echo client cho UDP.
- Kiểm tra port mở chỉ xác nhận một phần đường truyền; cần kiểm tra handshake, payload và response của ứng dụng.
- WebSocket HTTP/1.1 cần Upgrade/Connection headers và proxy HTTP/1.1; timeout phải phù hợp heartbeat/idle behavior.
- SSE là HTTP response stream một chiều; cần kiểm tra Content-Type, event framing, proxy buffering, heartbeat và Last-Event-ID.
- gRPC cần HTTP/2, Protobuf và RPC status; HTTP status 200 không đồng nghĩa RPC status OK.
- grpcurl cần reflection hoặc proto descriptor; health check chỉ hoạt động nếu backend triển khai gRPC Health service.
- Nginx stream proxy chuyển tiếp TCP/UDP ở tầng transport; stream block nằm ngoài http block.
- TCP cần kiểm tra cả connect và payload; UDP cần kiểm tra round trip bằng protocol-aware client hoặc echo service.
- UDP không có handshake, không đảm bảo giao nhận/thứ tự; một lệnh send thành công không phải bằng chứng backend đã xử lý.
- TLS passthrough chuyển tiếp TLS tới backend; TLS termination giải mã tại Nginx. SNI, certificate và ALPN cần được test tại đúng lớp.
- HTTP access log và stream access log phục vụ hai context khác nhau; WebSocket/SSE connection dài có thể chỉ ghi access log khi session kết thúc.
- Kết hợp client output, Nginx logs, backend logs, packet capture và metrics để kết luận.
- Test matrix cần có smoke, functional, failure, timeout, reconnect và concurrency/soak theo giới hạn an toàn.

### Tài liệu chính thức để đối chiếu

- Nginx — WebSocket proxying: https://nginx.org/en/docs/http/websocket.html
- Nginx — Proxy module: https://nginx.org/en/docs/http/ngx_http_proxy_module.html
- Nginx — gRPC module: https://nginx.org/en/docs/http/ngx_http_grpc_module.html
- Nginx — HTTP/2 module: https://nginx.org/en/docs/http/ngx_http_v2_module.html
- Nginx — Stream module: https://nginx.org/en/docs/stream/ngx_stream_core_module.html
- Nginx — Stream proxy module: https://nginx.org/en/docs/stream/ngx_stream_proxy_module.html
- Nginx — Stream log module: https://nginx.org/en/docs/stream/ngx_stream_log_module.html
- MDN — Server-Sent Events: https://developer.mozilla.org/en-US/docs/Web/API/Server-sent_events
- gRPC — Core concepts: https://grpc.io/docs/what-is-grpc/core-concepts/
- grpcurl: https://github.com/fullstorydev/grpcurl
- websocat: https://github.com/vi/websocat
- OpenSSL — s_client: https://docs.openssl.org/3.0/man1/openssl-s_client/

Các hostname, IP, port, timeout và backend trong ví dụ chỉ để minh họa. Trước production, xác minh module/build flags, phiên bản Nginx, TLS trust, timeout ở mọi hop và hành vi thực tế của backend; chạy test theo giao thức và đối chiếu cả client output lẫn log trước khi đánh dấu release PASS.
