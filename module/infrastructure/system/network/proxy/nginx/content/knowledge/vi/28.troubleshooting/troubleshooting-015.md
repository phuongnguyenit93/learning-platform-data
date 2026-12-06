# WebSocket, SSE hoặc gRPC bị ngắt sau một khoảng thời gian

## 1. Hiểu hiện tượng kết nối bị ngắt muộn

Trong module **NETWORK_PROXY_NGINX**, Nginx được thực hành làm web server và reverse proxy với virtual host, location, upstream, cân bằng tải và TLS/HTTPS; nội dung còn mở rộng sang cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước backend. WebSocket, Server-Sent Events (SSE) và gRPC streaming đều có thể giữ một request hoặc kết nối mở trong thời gian dài. Vì vậy, một endpoint trả 200 hoặc một WebSocket handshake trả 101 chưa chứng minh phiên sẽ sống đủ lâu.

Khi kết nối bị đóng sau một khoảng thời gian, nguyên nhân thường nằm ở một trong các lớp:

- Ứng dụng không gửi dữ liệu hoặc heartbeat trong thời gian dài.
- Nginx đóng upstream connection vì read/send timeout.
- Client tự hủy request do deadline, read timeout hoặc chính sách reconnect.
- Load balancer, CDN, ingress, API gateway, firewall hoặc NAT có idle timeout ngắn hơn.
- TLS/HTTP2 connection bị đóng do policy hoặc lỗi ở một hop.
- Nginx worker, container hoặc Pod bị restart/terminate trong lúc đang giữ stream.
- Backend chủ động đóng stream, đạt giới hạn session hoặc gặp lỗi.
- Client đọc quá chậm khiến phía proxy không thể tiếp tục gửi dữ liệu.

Điểm quan trọng là các timeout đo những khoảng thời gian khác nhau. Một timeout 60 giây có thể là thời gian chờ dữ liệu giữa hai lần đọc, thời gian chờ ghi tới upstream, thời hạn tổng thể của RPC hoặc idle timeout tại load balancer. Không thể sửa tất cả bằng cách tăng một directive duy nhất.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt idle timeout, connect timeout, read/send timeout và client deadline.
2. Xác định hop nào đóng kết nối dựa trên thời điểm và log.
3. Hiểu đúng proxy_read_timeout, proxy_send_timeout và send_timeout.
4. Cấu hình WebSocket heartbeat và timeout phù hợp.
5. Giữ SSE stream hoạt động bằng event heartbeat và tắt proxy buffering.
6. Chẩn đoán gRPC streaming bị ngắt do grpc_read_timeout, deadline hoặc HTTP/2/network policy.
7. Phân biệt TCP keepalive, HTTP/2 PING và application heartbeat.
8. Kiểm tra timeout tại CDN, load balancer, ingress, firewall và NAT.
9. Phân tích log của Nginx và backend cho kết nối kéo dài.
10. Kiểm thử idle, slow client, backend restart và graceful shutdown.
11. Thiết kế reconnect/resume cho ứng dụng có trạng thái.
12. Xây dựng ma trận timeout có giới hạn rõ ràng thay vì đặt thời gian vô hạn.

## 2. Xác định giao thức và vị trí kết nối bị đóng

Trước khi thay đổi cấu hình, xác định request thuộc loại nào:

| Kiểu kết nối | Cơ chế | Dữ liệu duy trì phiên |
| --- | --- | --- |
| WebSocket | HTTP Upgrade trên HTTP/1.1 hoặc cơ chế extended CONNECT khi kiến trúc hỗ trợ HTTP/2 | Frame hai chiều, ping/pong và message ứng dụng. |
| SSE | Một HTTP response dài | Event dạng text/event-stream, comment heartbeat và event ID. |
| gRPC unary | Một RPC có request/response hữu hạn | Một lần trao đổi message; thường không phải stream kéo dài. |
| gRPC server streaming | Một request, nhiều response message | Message server gửi liên tục hoặc theo nhịp heartbeat của ứng dụng. |
| gRPC client streaming | Nhiều request message, một response | Client tiếp tục gửi message tới server. |
| gRPC bidirectional streaming | Hai chiều message trong cùng RPC | Client và server có thể gửi message độc lập theo protocol. |

Sơ đồ một request đi qua nhiều hop:

~~~text
WebSocket / SSE / gRPC client
             |
             v
       CDN / WAF / LB
             |
             v
        Nginx edge
             |
             v
       Nginx upstream
             |
             v
       Application
             |
             v
        Dependencies
~~~

Mỗi hop có thể có timeout riêng. Nếu Nginx đặt 10 phút nhưng load balancer phía trước đóng kết nối sau 60 giây, client vẫn bị ngắt ở khoảng 60 giây. Nếu client đặt deadline 30 giây, tăng timeout của Nginx lên 1 giờ cũng không giúp RPC vượt qua deadline của client.

### 2.1. Thu thập dấu hiệu trước khi chỉnh sửa

Ghi lại:

- Giao thức, hostname, URI/service/method và phiên bản client.
- Kết nối bị ngắt sau bao lâu kể từ lúc bắt đầu.
- Trong khoảng thời gian đó có dữ liệu đi từ server tới client không?
- Có dữ liệu đi từ client tới server không?
- Ngắt khi idle hay ngắt dù message vẫn đang được trao đổi?
- Client nhận HTTP status, gRPC status, WebSocket close code hay chỉ báo EOF/reset?
- Có Nginx reload, Pod rollout, backend restart hoặc thay đổi mạng cùng thời điểm không?
- Kết nối trực tiếp tới backend có bị ngắt giống vậy không?

Thời điểm lặp lại có giá trị chẩn đoán. Nhiều phiên cùng bị đóng gần đúng 60 giây khi không có dữ liệu gợi ý một idle/read timeout mặc định hoặc policy của một hop. Tuy nhiên, thời gian trùng khớp chỉ là manh mối; cần xác nhận bằng log và phép thử đối chứng.

## 3. Phân biệt các loại timeout

| Loại timeout | Đo khoảng nào? | Ví dụ Nginx | Dấu hiệu |
| --- | --- | --- | --- |
| Connect timeout | Thời gian thiết lập kết nối tới upstream | proxy_connect_timeout, grpc_connect_timeout | Lỗi xuất hiện ngay khi mở phiên hoặc khi backend không nhận kết nối. |
| Read timeout | Khoảng chờ giữa các lần đọc liên tiếp từ upstream | proxy_read_timeout, grpc_read_timeout | Phiên bị ngắt khi upstream không gửi dữ liệu trong thời gian quy định. |
| Send timeout tới upstream | Khoảng chờ giữa các lần ghi liên tiếp từ Nginx tới upstream | proxy_send_timeout, grpc_send_timeout | Có thể xảy ra khi upstream không đọc request/stream đủ nhanh. |
| Send timeout tới client | Khoảng chờ giữa các lần ghi liên tiếp từ Nginx tới client | send_timeout | Client đọc chậm hoặc không nhận dữ liệu. |
| Client deadline | Thời hạn tổng thể do client đặt cho một request/RPC | Cấu hình trong client SDK | Client hủy dù Nginx/backend vẫn có thể đang xử lý. |
| Idle timeout của edge | Thời gian một kết nối không có hoạt động theo định nghĩa của LB/CDN/firewall | Cấu hình ở nền tảng mạng | Kết nối bị đóng ở một khoảng cố định ngoài Nginx. |
| Max connection lifetime | Tuổi thọ tối đa của một phiên | Policy của gateway, proxy hoặc ứng dụng | Kết nối bị đóng dù vẫn có traffic. |
| Shutdown/drain timeout | Thời gian chờ khi process/Pod ngừng hoạt động | worker_shutdown_timeout, terminationGracePeriodSeconds | Kết nối bị đóng khi reload, rollout hoặc node drain. |

### 3.1. Read timeout không phải thời gian sống tối đa

Các directive proxy_read_timeout và grpc_read_timeout giới hạn khoảng thời gian giữa hai lần đọc liên tiếp từ upstream. Chúng không mặc định giới hạn tổng tuổi thọ của một stream.

Ví dụ, proxy_read_timeout 75s cho phép phiên tiếp tục nếu upstream đều đặn gửi dữ liệu trước khi khoảng im lặng vượt 75 giây. Một stream có thể sống nhiều giờ nếu có dữ liệu/heartbeat và các hop khác cũng cho phép.

Tương tự, proxy_send_timeout và grpc_send_timeout giới hạn khoảng cách giữa các lần ghi liên tiếp tới upstream; send_timeout giới hạn khoảng cách giữa các lần ghi liên tiếp tới client. Chúng không phải một deadline tổng cho toàn request.

### 3.2. Các giá trị mặc định thường gặp

Nhiều directive proxy/gRPC và send timeout của Nginx có mặc định 60 giây; keepalive_timeout thường mặc định 75 giây. Cần kiểm tra tài liệu đúng phiên bản và cấu hình hiệu lực vì package, include hoặc location có thể override.

Không nhầm keepalive_timeout với timeout của một stream đang hoạt động. keepalive_timeout điều khiển thời gian giữ kết nối HTTP keep-alive chờ request tiếp theo; WebSocket sau Upgrade, SSE đang truyền response và một RPC streaming đang chạy có các timeout đọc/ghi riêng.

### 3.3. Thời hạn tổng của ứng dụng và client

Client deadline là giới hạn tổng mà caller chấp nhận chờ. Đối với gRPC, deadline được truyền theo RPC và có thể kết thúc call dù kết nối TCP/HTTP2 vẫn còn. Ứng dụng cũng có thể áp dụng max stream duration hoặc session expiry riêng.

Hãy chọn client deadline theo ngân sách nghiệp vụ, bao gồm thời gian queue, xử lý backend và truyền dữ liệu. Không đặt deadline vô hạn chỉ để che lỗi. Với WebSocket/SSE, client thường dùng reconnect policy thay vì một deadline RPC; tuy vậy browser, SDK, app hoặc gateway vẫn có thể có giới hạn tổng.

## 4. Lập bản đồ timeout của mọi hop

Trước khi thay đổi, lập bảng cho đường đi thực tế:

| Hop | Cần tìm cấu hình | Câu hỏi |
| --- | --- | --- |
| Client | Request timeout, RPC deadline, socket timeout, reconnect policy | Client có tự cancel trước không? |
| CDN/WAF | Origin timeout, idle timeout, maximum connection duration | CDN có đóng kết nối im lặng hoặc quá tuổi thọ không? |
| Load balancer | Idle timeout, backend response timeout, drain timeout | LB có giữ được kết nối dài không? |
| Ingress/API gateway | Upstream read/send timeout, max stream duration | Gateway có timeout riêng không? |
| Nginx HTTP | proxy_read_timeout, proxy_send_timeout, send_timeout | Nginx có chờ upstream hoặc client quá lâu không? |
| Nginx gRPC | grpc_connect_timeout, grpc_read_timeout, grpc_send_timeout | gRPC upstream có im lặng hoặc chậm đọc không? |
| Application | Heartbeat, max session age, request deadline, stream idle policy | Ứng dụng có chủ động đóng phiên không? |
| Network | Firewall/NAT connection tracking, TCP keepalive | Thiết bị mạng có xóa state khi idle không? |
| Runtime | Worker shutdown, Pod termination grace, process restart | Phiên có bị ảnh hưởng bởi deploy/node drain không? |

Giá trị timeout hiệu lực thường là giới hạn ngắn nhất áp dụng cho điều kiện hoạt động thực tế của kết nối. Một số policy là idle timeout theo một chiều; một số tính cả traffic hai chiều; một số giới hạn tuổi thọ tuyệt đối. Phải đọc đúng định nghĩa của từng nền tảng.

### 4.1. Không đặt mọi timeout thành cùng một con số

Ví dụ một thiết kế có thể dùng:

- Application heartbeat mỗi 20 giây.
- Nginx upstream read timeout 75 giây.
- Edge idle timeout lớn hơn khoảng heartbeat và có margin.
- Client reconnect với exponential backoff và jitter.
- gRPC deadline theo từng RPC, không kéo dài vô hạn.

Đây chỉ là con số minh họa. Chọn heartbeat dựa trên idle timeout ngắn nhất của các hop, độ trễ mạng, tải và chi phí message. Nếu heartbeat interval bằng đúng timeout, jitter hoặc scheduling delay có thể khiến kết nối vẫn bị đóng.

## 5. WebSocket: phát hiện và giữ phiên sống

WebSocket là kết nối hai chiều sau handshake. Khi dùng HTTP/1.1, Nginx cần chuyển tiếp Upgrade và Connection. Sau khi chuyển sang tunnel, timeout quan trọng nhất cho hướng upstream tới Nginx là proxy_read_timeout; hướng Nginx ghi tới upstream chịu proxy_send_timeout.

### 5.1. Cấu hình reverse proxy cơ bản

~~~nginx
http {
    map $http_upgrade $connection_upgrade {
        default upgrade;
        ''      close;
    }

    upstream websocket_backend {
        server app:8080;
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

            proxy_read_timeout 75s;
            proxy_send_timeout 75s;
        }
    }
}
~~~

map phải nằm trong context http. Cấu hình này minh họa WebSocket qua HTTP/1.1 Upgrade. Không suy ra rằng nó tự bật WebSocket extended CONNECT qua HTTP/2; kiểm tra tính năng và phiên bản của client, Nginx và gateway nếu kiến trúc dùng HTTP/2.

### 5.2. Vì sao chỉ có client ping có thể chưa đủ?

proxy_read_timeout theo dõi khoảng thời gian Nginx chờ dữ liệu từ upstream. Nếu client chỉ gửi ping lên backend nhưng backend hoàn toàn im lặng, timeout đọc từ upstream vẫn có thể hết hạn.

Một cơ chế heartbeat hai chiều thường rõ ràng hơn:

1. Backend gửi WebSocket ping frame hoặc message heartbeat tới client.
2. Client trả pong theo protocol hoặc phản hồi heartbeat theo hợp đồng ứng dụng.
3. Backend theo dõi pong/heartbeat để phát hiện client đã mất.
4. Nginx nhận dữ liệu từ upstream trước khi proxy_read_timeout hết hạn.

WebSocket ping/pong frame khác message text do ứng dụng tự định nghĩa. Dùng ping/pong frame nếu client/server library hỗ trợ; nếu dùng application message, cần thiết kế format và xử lý riêng.

### 5.3. Chọn heartbeat interval

Nếu idle timeout ngắn nhất của các hop là 60 giây, heartbeat 20 giây có thể là điểm bắt đầu trong lab để tạo margin. Không dùng con số này như chuẩn chung.

Đảm bảo:

- Heartbeat server-to-client đủ thường xuyên để reset read-idle timeout trên đường upstream.
- Client và backend có timeout phát hiện peer chết phù hợp.
- Heartbeat không tạo tải lớn khi có hàng chục nghìn phiên.
- Load balancer/CDN thực sự coi traffic heartbeat là hoạt động.
- Client xử lý ping/pong và reconnect đúng protocol.
- Ứng dụng không nhầm heartbeat với message nghiệp vụ.

### 5.4. Phân biệt timeout và close code

Khi WebSocket bị ngắt, ghi nhận:

- Close code và close reason nếu client nhận được.
- Có nhận close frame hợp lệ không, hay chỉ EOF/reset.
- Thời điểm cuối cùng client gửi frame.
- Thời điểm cuối cùng backend gửi frame/ping.
- Nginx error log và access log.
- Log của load balancer và backend.

Close code có thể do server/client chủ động gửi. Nếu kết nối bị reset giữa đường, client có thể không nhận close frame. Không suy ra nguyên nhân chỉ từ một close code nếu ứng dụng tự ánh xạ nhiều lỗi vào cùng code.

## 6. SSE: heartbeat, flush và buffering

SSE giữ một HTTP response mở và server gửi event một chiều. Browser EventSource có thể tự reconnect khi kết nối bị đóng; header Last-Event-ID giúp ứng dụng tiếp tục từ event đã nhận cuối cùng nếu backend hỗ trợ replay.

### 6.1. Cấu hình Nginx cho SSE

~~~nginx
upstream sse_backend {
    server app:8081;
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

        proxy_read_timeout 75s;
        send_timeout 75s;
    }
}
~~~

proxy_buffering off giúp Nginx chuyển dữ liệu từ upstream tới client khi nhận được, thay vì giữ response trong proxy buffer. proxy_cache off tránh cache response event stream.

Backend có thể trả header:

~~~text
Content-Type: text/event-stream
Cache-Control: no-cache
X-Accel-Buffering: no
~~~

Nginx hiểu X-Accel-Buffering nếu cấu hình không bỏ qua header này. Dù vậy, cấu hình proxy_buffering off trực tiếp tại location làm hành vi rõ ràng hơn.

### 6.2. Heartbeat SSE

SSE cho phép comment line bắt đầu bằng dấu hai chấm. Một heartbeat không tạo event nghiệp vụ:

~~~text
: keepalive

~~~

Hai ký tự xuống dòng kết thúc một block event/comment. Backend phải flush dữ liệu ra socket; chỉ ghi vào buffer nội bộ của framework không đủ để giữ kết nối.

Ví dụ backend phát comment heartbeat mỗi 20 giây. Nếu proxy_read_timeout là 75 giây, heartbeat đến đều đặn có margin trước khi timeout. Điều chỉnh theo idle timeout ngắn nhất của toàn tuyến.

### 6.3. Kiểm tra buffering ở từng lớp

Nếu event chỉ xuất hiện thành từng cụm:

1. Kiểm tra ứng dụng có flush response sau mỗi event không.
2. Kiểm tra Content-Type và framing có đúng không.
3. Kiểm tra proxy_buffering tại Nginx.
4. Kiểm tra header X-Accel-Buffering có bị bỏ qua không.
5. Kiểm tra buffering/compression tại CDN, ingress hoặc gateway.
6. Kiểm tra client có buffer output hay không; dùng curl -N để quan sát trực tiếp.

curl -N chỉ tắt output buffering của curl. Nó không tắt buffering ở Nginx, ứng dụng hay CDN.

### 6.4. Reconnect và resume

Khi SSE disconnect:

- EventSource browser thường tự reconnect theo cơ chế của nó.
- Backend có thể nhận Last-Event-ID và gửi lại event sau ID đó.
- Nếu event ID không duy nhất hoặc backend không giữ lịch sử, client có thể mất hoặc nhận trùng event.
- Nếu client dùng fetch/EventSource polyfill, reconnect behavior có thể khác.

Thiết kế consumer idempotent hoặc deduplication khi cần. Nginx chỉ chuyển request/header; Nginx không lưu event history và không tự resume stream.

## 7. gRPC streaming: timeout và deadline

gRPC chạy trên HTTP/2. Một RPC streaming có thể giữ request mở lâu trong khi client/server trao đổi message. Nginx dùng grpc_pass để chuyển RPC tới upstream.

### 7.1. Cấu hình Nginx gRPC

~~~nginx
upstream grpc_backend {
    server app:50051;
}

server {
    listen 8443 ssl;
    http2 on;
    server_name grpc.example.test;

    ssl_certificate /etc/nginx/tls/server.crt;
    ssl_certificate_key /etc/nginx/tls/server.key;

    location / {
        grpc_pass grpc://grpc_backend;

        grpc_connect_timeout 5s;
        grpc_send_timeout 75s;
        grpc_read_timeout 75s;

        grpc_socket_keepalive on;
    }
}
~~~

Directive http2 on có từ Nginx 1.25.1. Với phiên bản cũ, cú pháp thường dùng là listen 8443 ssl http2;. Kiểm tra tài liệu đúng phiên bản trước khi áp dụng.

- grpc_connect_timeout giới hạn kết nối tới upstream.
- grpc_send_timeout giới hạn khoảng thời gian giữa các lần ghi liên tiếp tới upstream.
- grpc_read_timeout giới hạn khoảng thời gian giữa các lần đọc liên tiếp từ upstream.
- grpc_socket_keepalive bật SO_KEEPALIVE trên socket TCP đi tới upstream.

grpc_read_timeout không phải deadline tổng của RPC. Nếu server streaming không gửi message trong khoảng timeout, Nginx có thể đóng kết nối dù RPC về mặt nghiệp vụ vẫn đang chạy.

### 7.2. Heartbeat ở tầng ứng dụng

Với một RPC server-streaming, nếu ứng dụng có thể phát heartbeat message theo schema, message đó có thể giúp tạo hoạt động trên response stream. Cần thiết kế message type rõ ràng, ví dụ phân biệt heartbeat với dữ liệu nghiệp vụ.

Với bidirectional streaming, hai phía có thể gửi message heartbeat theo hợp đồng protocol. Đừng gửi message giả vào RPC nếu schema/ứng dụng không định nghĩa loại message đó.

HTTP/2 PING là frame ở tầng transport để kiểm tra liveness của connection. Nó khác message gRPC ở tầng ứng dụng. Không giả định PING từ client sẽ reset grpc_read_timeout của Nginx: directive này đo hoạt động đọc response từ upstream. Kiểm tra thực tế từng hop và dùng message heartbeat nếu RPC contract cần giữ response stream hoạt động.

### 7.3. TCP keepalive không phải gRPC heartbeat

grpc_socket_keepalive on bật TCP SO_KEEPALIVE cho socket upstream. Thời gian probe và số lần retry phụ thuộc kernel/runtime; nó không tự gửi message gRPC và không bảo đảm vượt qua idle timeout của mọi load balancer.

Phân biệt:

| Cơ chế | Lớp | Mục đích | Thay thế được application heartbeat? |
| --- | --- | --- | --- |
| TCP keepalive | TCP/kernel | Phát hiện peer/đường TCP không phản hồi theo policy OS | Không. |
| HTTP/2 PING | HTTP/2 transport | Kiểm tra liveness của HTTP/2 connection | Không. |
| gRPC message heartbeat | Application/RPC | Duy trì hoạt động stream và/hoặc báo trạng thái nghiệp vụ | Có thể, nếu protocol định nghĩa rõ. |
| RPC deadline | Client/application | Giới hạn tổng thời gian một RPC | Không; đây là giới hạn thời gian, không phải heartbeat. |

Nếu dùng HTTP/2 PING, phối hợp policy keepalive giữa client/server và các proxy. Một số server có thể từ chối PING quá thường xuyên; một số middlebox có idle policy riêng.

### 7.4. Client deadline

Client nên đặt deadline hữu hạn theo ngân sách của operation. Nếu server cần stream dài, deadline phải phù hợp với mục tiêu sản phẩm; nếu client deadline hết trước, client có thể hủy RPC dù Nginx chưa timeout.

Kiểm tra:

- Client có đặt deadline mặc định không?
- Deadline có được truyền qua các service call không?
- Retry có tạo deadline mới hay dùng chung tổng budget?
- Server có max connection age, max stream age hoặc idle policy không?
- Nginx và load balancer có timeout ngắn hơn deadline không?

gRPC status thường gặp:

- DEADLINE_EXCEEDED: client/server deadline hết hạn.
- CANCELLED: caller hoặc framework hủy RPC.
- UNAVAILABLE: connection/service không sẵn sàng, reset hoặc gateway đóng.
- RESOURCE_EXHAUSTED: giới hạn tài nguyên hoặc message/connection policy.
- UNKNOWN/INTERNAL: lỗi transport hoặc mapping lỗi; cần client debug log và server log để xác định.

Không chỉ đọc HTTP status 200. gRPC status thường nằm trong trailer grpc-status và phải được đọc bằng gRPC client/tool.

## 8. Cấu hình timeout theo loại giao thức

### 8.1. WebSocket

~~~nginx
location /ws/ {
    proxy_pass http://websocket_backend;
    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection $connection_upgrade;

    proxy_read_timeout 75s;
    proxy_send_timeout 75s;
}
~~~

Đặt read timeout lớn hơn khoảng im lặng tối đa dự kiến từ backend. Đặt send timeout theo khả năng backend nhận dữ liệu và tốc độ client. Heartbeat cần phù hợp với timeout ngắn nhất trên đường truyền.

### 8.2. SSE

~~~nginx
location /events/ {
    proxy_pass http://sse_backend;
    proxy_http_version 1.1;
    proxy_set_header Connection '';

    proxy_buffering off;
    proxy_cache off;

    proxy_read_timeout 75s;
    send_timeout 75s;
}
~~~

Backend phát heartbeat comment trước read timeout. send_timeout giúp Nginx phát hiện client không nhận dữ liệu trong khoảng quy định; nếu client đọc chậm, cần xem thêm kích thước event, backpressure và resource usage.

### 8.3. gRPC

~~~nginx
location / {
    grpc_pass grpc://grpc_backend;

    grpc_connect_timeout 5s;
    grpc_send_timeout 75s;
    grpc_read_timeout 75s;
    grpc_socket_keepalive on;
}
~~~

Timeout connect thường ngắn hơn timeout xử lý stream. Read/send timeout được chọn theo khoảng im lặng và hướng message của RPC. Đặt timeout dài không làm backend khỏe hơn và có thể giữ resource lâu hơn khi backend treo.

### 8.4. Không dùng timeout vô hạn làm cách sửa mặc định

Giá trị rất lớn hoặc vô hạn có thể khiến kết nối lỗi giữ worker connection, socket, memory và state ở backend lâu hơn dự kiến. Khi có sự cố, hệ thống có thể cạn tài nguyên trước khi timeout kết thúc.

Thiết kế cần:

- Timeout đủ dài cho operation hợp lệ.
- Heartbeat hoặc message cadence rõ ràng.
- Client deadline và reconnect policy.
- Giới hạn số phiên và tài nguyên.
- Quan sát session age, idle duration và disconnect reason.
- Cơ chế hủy session khi user rời đi hoặc tác vụ đã hoàn tất.

## 9. Các timeout ngoài Nginx

Nginx không kiểm soát toàn bộ tuyến. Kiểm tra các lớp sau:

### 9.1. CDN và load balancer

Tìm các cấu hình:

- Idle timeout của client connection.
- Idle timeout của origin/backend connection.
- Maximum request/response duration.
- WebSocket support và timeout.
- HTTP/2 stream/connection policy.
- Connection draining khi target bị deregister.
- Health check và backend rotation.

Một số nền tảng tính idle theo traffic hai chiều, số khác theo một chiều hoặc theo connection. Kiểm tra đúng định nghĩa và tài liệu của nhà cung cấp.

### 9.2. Firewall và NAT

Thiết bị mạng có thể xóa state của kết nối TCP khi không có packet trong một khoảng thời gian. TCP keepalive có thể giúp phát hiện/duy trì một số state nếu interval phù hợp, nhưng không phải mọi firewall đều coi probe là traffic hợp lệ.

Kiểm tra packet capture ở cả hai phía. Nếu packet bị mất tại firewall/NAT, tăng proxy_read_timeout không thể khôi phục state đã bị xóa.

### 9.3. Client và SDK

Kiểm tra:

- Browser tab/background throttling.
- Mobile app chuyển mạng Wi-Fi sang cellular.
- SDK read timeout.
- gRPC deadline.
- WebSocket ping interval và pong timeout.
- SSE EventSource reconnect policy.
- App lifecycle, sleep/suspend và user navigation.
- Proxy hệ thống hoặc VPN của client.

Nếu chỉ một loại client bị ngắt còn client khác ổn định, so sánh cấu hình SDK và môi trường mạng trước khi sửa Nginx.

## 10. Reload, restart và rollout có thể đóng stream

Một kết nối dài có thể kết thúc không phải vì idle timeout mà vì process/pod bị thay thế.

### 10.1. Nginx reload

Khi reload cấu hình, Nginx khởi tạo worker mới và yêu cầu worker cũ graceful shutdown. Các request đang xử lý có thể tiếp tục trong worker cũ; với kết nối WebSocket/SSE/gRPC kéo dài, worker cũ có thể còn sống tới khi stream kết thúc.

Directive worker_shutdown_timeout có thể giới hạn thời gian graceful shutdown của worker. Nếu đặt quá ngắn, kết nối dài có thể bị đóng khi reload.

Không dùng reload làm phép thử duy nhất cho timeout. Ghi thời điểm reload và kiểm tra worker process/log trước khi kết luận.

### 10.2. Kubernetes Pod termination

Khi Pod bị xóa hoặc rollout:

- Pod có thể bị đánh dấu terminating và rời khỏi endpoint service.
- preStop hook có thể chạy.
- Process nhận SIGTERM.
- terminationGracePeriodSeconds giới hạn thời gian kết thúc.
- Sau thời hạn, runtime có thể kill process còn lại.

Kết nối dài có thể bị đóng khi Pod drain. Đảm bảo readiness/endpoint removal, thời gian drain và grace period phù hợp; ứng dụng cần hỗ trợ reconnect/resume.

### 10.3. Không thể chuyển một stream đang hoạt động sang backend khác như request mới

Load balancing/retry có thể chọn backend khi bắt đầu request hoặc khi retry được phép trước khi response bắt đầu. Sau khi WebSocket tunnel hoặc streaming RPC đã được thiết lập, Nginx không thể tự di chuyển trạng thái phiên sang backend khác một cách trong suốt.

Ứng dụng phải thiết kế resume/reconnect, session token, cursor/event ID hoặc idempotency phù hợp. proxy_next_upstream không phải cơ chế migrate một stream đang chạy.

## 11. Phân tích thời điểm disconnect

Thời gian disconnect thường giúp thu hẹp nhóm nguyên nhân:

| Mẫu quan sát | Khả năng cần kiểm tra | Phép thử đối chứng |
| --- | --- | --- |
| Gần 60 giây khi không có dữ liệu | Nginx read timeout mặc định hoặc edge idle timeout | Tạo heartbeat 20 giây; tăng một timeout ở lab và so kết quả. |
| Gần 75 giây nhưng không có request mới | Có thể nhầm keepalive timeout với stream timeout; cũng có thể là policy edge | Xác định stream đã active hay HTTP connection đang idle giữa request. |
| Chỉ ngắt khi client không gửi dữ liệu | Backend/Nginx/edge không nhận hoạt động theo hướng cần thiết | Gửi heartbeat server-to-client và so sánh. |
| Chỉ ngắt khi backend im lặng | proxy_read_timeout hoặc grpc_read_timeout | Cho backend phát heartbeat/message theo chu kỳ. |
| Chỉ ngắt khi client đọc chậm | send_timeout, backpressure hoặc giới hạn buffer | Dùng client đọc nhanh/chậm và so sánh. |
| Ngắt ngay khi mở | Connect timeout, TLS, DNS, route hoặc backend unavailable | Test connect và TLS riêng, sau đó test backend trực tiếp. |
| Ngắt đúng lúc RPC deadline | Client deadline hoặc caller cancellation | Tăng deadline trong lab và kiểm tra gRPC status. |
| Ngắt khi rollout/reload | Worker shutdown hoặc Pod termination | Đối chiếu deployment event, worker PID và termination timestamp. |
| Thời gian ngẫu nhiên dưới tải | Resource exhaustion, backend overload, network loss | Theo dõi CPU, memory, FD, connection pool và packet capture. |
| Chỉ qua CDN/LB bị ngắt | Edge timeout/policy | Test origin trực tiếp trong môi trường kiểm soát và so edge logs. |

Không lấy một mốc 60/75 giây làm bằng chứng duy nhất. Cần so sánh ít nhất hai phép thử có/không heartbeat và đọc log của hop nghi vấn.

## 12. Logging và metrics để tìm bên đóng kết nối

### 12.1. HTTP access log

Ví dụ log cho WebSocket, SSE và HTTP gRPC:

~~~nginx
http {
    log_format long_connection
        '$time_iso8601 '
        'request_id=$request_id '
        'uri=$uri status=$status '
        'request_time=$request_time '
        'upstream=$upstream_addr '
        'upstream_status=$upstream_status '
        'upstream_connect_time=$upstream_connect_time '
        'upstream_header_time=$upstream_header_time '
        'upstream_response_time=$upstream_response_time';

    access_log /var/log/nginx/long-connection.log long_connection;
}
~~~

Với request dài, access log thường được ghi khi request hoàn tất/kết nối kết thúc. Không thấy dòng log ngay sau handshake không nhất thiết có nghĩa request chưa tới Nginx.

request_time và upstream_response_time có thể giúp xác định thời lượng phiên sau khi nó kết thúc. Với gRPC, HTTP status 200 không chứng minh RPC thành công; cần đọc grpc-status ở client/application logs.

Không ghi token, Cookie, Authorization hoặc query string nhạy cảm. Dùng $uri thay vì $request_uri nếu không cần query string.

### 12.2. Error log

Tìm các thông tin:

- upstream timed out.
- upstream prematurely closed connection.
- connection reset by peer.
- client timed out hoặc client prematurely closed connection.
- worker shutdown, process exit hoặc restart.
- lỗi kết nối tới upstream.

Câu chữ cụ thể phụ thuộc phiên bản và giai đoạn lỗi. Đọc cả timestamp, request context và địa chỉ upstream; không phân loại chỉ bằng một từ khóa.

### 12.3. Backend log

Ứng dụng nên log:

- Session/RPC ID.
- Thời điểm mở và đóng stream.
- Lý do đóng do application.
- Thời điểm heartbeat cuối.
- Client cancel/deadline.
- Backend shutdown hoặc deployment.
- Queue/worker/resource limit.

Đối chiếu request ID hoặc correlation ID. Với WebSocket, log close reason và heartbeat. Với SSE, log event ID cuối và reconnect cursor. Với gRPC, log method, final status, deadline/cancel và stream duration.

### 12.4. Metrics

Theo dõi:

- Số WebSocket active, reconnect, close code và session duration.
- Số SSE stream active, event rate, heartbeat gap và reconnect.
- gRPC active RPC, status code, deadline exceeded, cancelled, latency và stream duration.
- Nginx active connections, worker_connections và file descriptors.
- Upstream connect failure, timeout và reset.
- Client disconnect và slow-client count.
- CPU, memory, socket usage và backend queue.
- Số Pod restart, rollout, readiness transition và worker reload.

## 13. Kiểm tra trực tiếp backend và qua Nginx

Luôn so sánh cùng một test:

1. Dùng đúng protocol client kết nối trực tiếp backend.
2. Giữ stream mở lâu hơn thời gian thường xảy ra disconnect.
3. Lặp lại cùng payload/heartbeat qua Nginx.
4. Lặp lại qua CDN/LB nếu tuyến production có lớp đó.
5. So sánh thời điểm đóng và log từng hop.

Nếu backend direct cũng đóng, điều tra ứng dụng, deadline và dependency. Nếu direct sống nhưng qua Nginx bị đóng, kiểm tra proxy/grpc timeout và buffering. Nếu qua Nginx sống nhưng qua CDN/LB bị đóng, tập trung vào edge idle/max-duration policy.

Không expose backend trực tiếp ra Internet chỉ để test. Dùng network lab, port-forward hoặc đường truy cập kiểm soát.

## 14. Ma trận test timeout và heartbeat

| Test | WebSocket | SSE | gRPC streaming |
| --- | --- | --- | --- |
| Không heartbeat | Để phiên idle tới khi bị đóng | Không gửi event/comment | Server không gửi message |
| Heartbeat hợp lệ | Server ping/message trước idle timeout | Comment heartbeat và flush | Application heartbeat message nếu schema hỗ trợ |
| Client không đọc | Dừng đọc frame | Dừng đọc response | Client đọc chậm response |
| Backend dừng | Restart echo server | Restart event producer | Restart gRPC server |
| Client disconnect | Đóng socket đột ngột | Đóng HTTP stream | Cancel RPC |
| Edge timeout | Qua LB/CDN với idle threshold đã biết | Tương tự | Tương tự |
| Nginx reload | Reload khi session active | Reload khi stream active | Reload khi RPC streaming |
| Pod rollout | Drain Pod khi có session | Drain Pod khi stream active | Terminate Pod khi RPC active |
| Resume | Reconnect và xác thực session state | Last-Event-ID | Resume token/cursor hoặc gọi lại theo contract |

Với mỗi test, ghi expected behavior trước khi chạy: connection giữ sống, đóng có chủ đích, client reconnect, event được replay hay RPC kết thúc với status nào.

## 15. Quy trình troubleshooting theo thứ tự

1. **Ghi mốc thời gian:** đo từ handshake/request start tới disconnect, không chỉ ghi “sau một lúc”.
2. **Xác định giao thức:** WebSocket, SSE, gRPC unary hay streaming.
3. **Xác định hướng im lặng:** server-to-client, client-to-server hay cả hai.
4. **Kiểm tra client:** deadline, read timeout, reconnect, app background/suspend.
5. **Kiểm tra Nginx:** nginx -t, nginx -T, proxy/grpc read/send/connect timeout và buffering.
6. **Kiểm tra heartbeat:** ứng dụng có thực sự flush/send dữ liệu ra socket không?
7. **Kiểm tra edge:** CDN, LB, ingress, gateway, firewall và NAT idle/max-duration policy.
8. **Test backend trực tiếp:** dùng cùng client, payload và thời gian.
9. **Đọc log:** Nginx error/access log, backend log, edge log và orchestration events.
10. **Kiểm tra resource:** active connections, file descriptors, memory, CPU, backend pool và Pod restart.
11. **Thử một thay đổi có kiểm soát:** ví dụ thêm heartbeat hoặc tăng đúng read timeout ở lab; không thay nhiều lớp cùng lúc.
12. **Đo lại:** chạy idle/no-heartbeat và heartbeat test, so thời gian đóng.
13. **Kiểm thử failure:** backend restart, client chậm, reload/rollout và reconnect.
14. **Ghi kết luận:** hop đóng, bằng chứng, timeout hiệu lực, thay đổi và rollback.

## 16. Lab A: WebSocket bị đóng sau 60 giây idle

### 16.1. Chuẩn bị Nginx

~~~nginx
http {
    map $http_upgrade $connection_upgrade {
        default upgrade;
        '' close;
    }

    upstream ws_backend {
        server 127.0.0.1:9101;
    }

    server {
        listen 8080;

        location /ws/ {
            proxy_pass http://ws_backend;
            proxy_http_version 1.1;
            proxy_set_header Upgrade $http_upgrade;
            proxy_set_header Connection $connection_upgrade;

            proxy_read_timeout 60s;
            proxy_send_timeout 60s;
        }
    }
}
~~~

Khởi chạy WebSocket echo backend tại port 9101.

### 16.2. Tạo test không heartbeat

~~~bash
websocat -v ws://127.0.0.1:8080/ws/
~~~

Mở kết nối và không gửi message. Quan sát thời điểm disconnect. Nếu gần 60 giây, kiểm tra proxy_read_timeout, edge idle timeout và backend activity.

### 16.3. Tăng timeout và bật server heartbeat

Trong lab, đổi proxy_read_timeout thành 75s. Cấu hình backend phát ping frame hoặc heartbeat message mỗi 20 giây và flush ngay.

Kết nối lại, để phiên hoạt động lâu hơn vài lần timeout cũ. Xác nhận:

- Phiên không bị đóng khi backend heartbeat đều.
- Client nhận được ping/message và xử lý đúng.
- Khi dừng heartbeat, phiên lại bị đóng theo timeout dự kiến.
- Nginx error log và backend log khớp mốc thời gian.

### 16.4. Tiêu chí hoàn thành

Phân biệt được timeout của Nginx với timeout của client hoặc load balancer. Chỉ thay timeout mà không có heartbeat có thể giữ kết nối im lặng lâu hơn, nhưng không phát hiện peer đã chết và không giải quyết idle timeout ở hop khác.

## 17. Lab B: SSE event bị dồn và stream bị timeout

### 17.1. Cấu hình Nginx

~~~nginx
upstream sse_backend {
    server 127.0.0.1:9102;
}

server {
    listen 8080;

    location /events/ {
        proxy_pass http://sse_backend;
        proxy_http_version 1.1;
        proxy_set_header Connection '';

        proxy_buffering off;
        proxy_cache off;
        proxy_read_timeout 75s;
        send_timeout 75s;
    }
}
~~~

Backend SSE gửi event mỗi 10 giây và comment heartbeat mỗi 20 giây. Mỗi lần ghi phải flush response.

### 17.2. Kiểm tra stream

~~~bash
timeout 90s curl -i -N \
  -H 'Accept: text/event-stream' \
  http://127.0.0.1:8080/events/
~~~

Xác nhận:

- Status 200 và Content-Type text/event-stream.
- Event tới theo nhịp 10 giây.
- Comment heartbeat xuất hiện hoặc ít nhất được gửi trên wire.
- Output không bị giữ tới khi response kết thúc.

### 17.3. Mô phỏng lỗi

- Bỏ heartbeat trong backend để thử idle timeout.
- Bật proxy_buffering on trong lab để quan sát event có bị dồn không.
- Dừng backend để xem client nhận disconnect.
- Dùng client đọc chậm để quan sát send_timeout/backpressure.

Không để client timeout 90 giây bị nhầm là Nginx timeout. Ghi rõ timeout của lệnh test và dừng nó sau khi quan sát đủ thời gian.

### 17.4. Tiêu chí hoàn thành

Xác định được ứng dụng có flush, Nginx có buffering, heartbeat có tới client và reconnect có dùng Last-Event-ID đúng hay không.

## 18. Lab C: gRPC streaming bị DEADLINE_EXCEEDED hoặc UNAVAILABLE

### 18.1. Cấu hình Nginx

~~~nginx
upstream grpc_backend {
    server 127.0.0.1:50051;
}

server {
    listen 8443 ssl;
    http2 on;

    ssl_certificate /etc/nginx/tls/server.crt;
    ssl_certificate_key /etc/nginx/tls/server.key;

    location / {
        grpc_pass grpc://grpc_backend;
        grpc_connect_timeout 5s;
        grpc_read_timeout 60s;
        grpc_send_timeout 60s;
        grpc_socket_keepalive on;
    }
}
~~~

Với Nginx cũ hơn 1.25.1, kiểm tra cú pháp HTTP/2 phù hợp phiên bản. Backend cần có server-streaming method có thể điều khiển khoảng thời gian giữa các message.

### 18.2. Test không có message trong thời gian dài

Dùng grpcurl hoặc client của service gọi streaming method. Cấu hình backend chờ lâu hơn grpc_read_timeout trước khi phát message tiếp theo.

Ghi lại:

- Thời điểm nhận message cuối.
- Nginx error log.
- Client final gRPC status.
- Backend log xem RPC còn chạy hay đã bị cancel.

### 18.3. Test heartbeat và deadline

Cho backend phát application heartbeat message trước khi grpc_read_timeout hết hạn nếu schema cho phép. Chạy lại với client deadline đủ dài để quan sát nhiều chu kỳ.

Sau đó cố ý đặt client deadline ngắn hơn thời gian xử lý và xác nhận client nhận DEADLINE_EXCEEDED. Phép thử này chứng minh client deadline độc lập với Nginx read timeout.

### 18.4. Tiêu chí hoàn thành

- Phân biệt DEADLINE_EXCEEDED do client deadline với UNAVAILABLE do connection/gateway.
- Xác định grpc_read_timeout theo khoảng im lặng upstream.
- Hiểu grpc_socket_keepalive chỉ bật TCP keepalive, không tạo gRPC heartbeat message.
- Đọc final RPC status bằng gRPC client, không chỉ dựa vào HTTP 200.

## 19. Các lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra/hướng xử lý |
| --- | --- | --- |
| WebSocket luôn đóng gần 60 giây khi idle | proxy_read_timeout mặc định hoặc edge idle timeout | So sánh direct/Nginx/edge; thêm server ping và đặt timeout có margin. |
| WebSocket client ping nhưng vẫn timeout đọc upstream | Không có traffic server-to-client để reset read timeout | Bật backend ping/message heartbeat và xác nhận frame đi qua Nginx. |
| WebSocket chỉ lỗi qua CDN | CDN idle/max connection duration hoặc không proxy WebSocket đúng | Kiểm tra WebSocket support, idle timeout và edge logs. |
| WebSocket đóng khi backend restart | TCP session upstream bị mất | Client reconnect, xác thực lại và khôi phục state theo application protocol. |
| SSE trả 200 rồi im lặng | Backend chưa flush hoặc proxy buffering | Kiểm tra app flush, Content-Type, proxy_buffering off và curl -N. |
| SSE event đến theo cụm | Buffering ở app/Nginx/CDN hoặc compression | Tắt đúng lớp buffering, thử không compression và capture timing. |
| SSE ngắt sau một khoảng không có event | proxy_read_timeout hoặc edge idle timeout | Gửi SSE comment heartbeat và so timeout từng hop. |
| SSE reconnect nhưng mất event | Backend không replay theo Last-Event-ID | Triển khai event ID/history và test resume. |
| SSE bị đóng khi client đọc chậm | send_timeout/backpressure hoặc giới hạn downstream | Đo tốc độ đọc, kích thước event và buffer; không tăng timeout vô hạn. |
| gRPC server stream ngắt khi server im lặng | grpc_read_timeout | Thêm application heartbeat message hoặc điều chỉnh timeout theo contract. |
| gRPC client nhận DEADLINE_EXCEEDED | Client/caller deadline hết | Kiểm tra deadline propagation và ngân sách operation. |
| gRPC client nhận UNAVAILABLE | Connection reset, upstream unavailable hoặc proxy đóng stream | Đối chiếu Nginx/backend/edge log và test trực tiếp backend. |
| gRPC PING vẫn không giữ RPC | HTTP/2 PING khác application response data | Kiểm tra grpc_read_timeout và thiết kế message heartbeat nếu cần. |
| gRPC bị ngắt khi gửi request chậm | grpc_send_timeout hoặc backend không đọc request | Kiểm tra flow control, backend receive loop và client send cadence. |
| Tất cả stream bị ngắt khi deploy | Worker shutdown hoặc Pod termination | Kiểm tra reload/rollout, drain, grace period và reconnect/resume. |
| Chỉ client mobile bị ngắt | App sleep, mạng chuyển đổi hoặc SDK timeout | Kiểm tra lifecycle, network transition và reconnect policy. |
| Ngắt ngẫu nhiên khi tải cao | File descriptor, memory, CPU hoặc backend pool cạn | Theo dõi metrics và giới hạn concurrency/backpressure. |
| Tăng timeout nhưng vẫn ngắt cùng mốc | Timeout nằm ở hop khác hoặc max connection age | Thử từng hop, đọc edge policy và packet capture. |
| Access log không xuất hiện khi stream đang mở | Log được ghi khi request kết thúc | Kiểm tra error log/metrics khi active; chờ log sau disconnect. |

## 20. Checklist trước khi thay đổi production

### Đường đi và timeout

- [ ] Đã xác định mọi hop client → CDN/LB → Nginx → backend.
- [ ] Đã phân biệt connect, read, send, idle, deadline và max connection age.
- [ ] Đã xác minh timeout hiệu lực trong cấu hình Nginx và nền tảng edge.
- [ ] Đã kiểm tra client SDK deadline/read timeout.
- [ ] Đã đo thời gian disconnect lặp lại bằng timestamp.

### WebSocket

- [ ] Upgrade/Connection headers và HTTP version đúng.
- [ ] Backend heartbeat server-to-client hoạt động.
- [ ] proxy_read_timeout lớn hơn heartbeat interval có margin.
- [ ] proxy_send_timeout phù hợp hướng client-to-upstream.
- [ ] Client reconnect, xác thực lại và khôi phục session đúng.

### SSE

- [ ] Content-Type text/event-stream.
- [ ] Backend flush event và comment heartbeat.
- [ ] proxy_buffering off và cache tắt cho stream.
- [ ] proxy_read_timeout và send_timeout phù hợp.
- [ ] Last-Event-ID/replay và duplicate handling được test.

### gRPC

- [ ] HTTP/2 và grpc_pass hoạt động.
- [ ] grpc_read_timeout/grpc_send_timeout phù hợp nhịp message hai chiều.
- [ ] Client deadline hữu hạn và đủ cho operation.
- [ ] HTTP/2 PING, TCP keepalive và application heartbeat được phân biệt.
- [ ] Final gRPC status/trailer được kiểm tra bằng client gRPC.

### Edge và vận hành

- [ ] CDN/LB/Ingress/firewall/NAT idle policy được xác minh.
- [ ] Nginx reload và Pod rollout có drain/grace period phù hợp.
- [ ] Backend restart và client reconnect được kiểm thử.
- [ ] Active sessions, heartbeat gap, disconnect reason và resource được theo dõi.
- [ ] Có test no-heartbeat/heartbeat và slow-client.
- [ ] Không đặt timeout vô hạn hoặc nới đồng loạt mà không có resource budget.
- [ ] Có rollback và regression test sau thay đổi.

## 21. Bài tập và câu hỏi tự kiểm tra

### Bài 1. Timeout đúng 60 giây

Một WebSocket chỉ bị đóng khi không có message trong khoảng 60 giây. Xây dựng phép thử để phân biệt proxy_read_timeout, CDN idle timeout và backend tự đóng.

### Bài 2. Heartbeat sai hướng

Client gửi ping mỗi 10 giây nhưng Nginx vẫn báo timeout khi đọc upstream. Giải thích hướng dữ liệu của proxy_read_timeout và đề xuất heartbeat server-to-client.

### Bài 3. SSE event bị dồn

Backend phát event mỗi 5 giây nhưng client nhận tất cả cùng lúc. Xác định các lớp buffering và thiết kế test với curl -N.

### Bài 4. SSE reconnect

SSE reconnect sau disconnect nhưng client mất event. Thiết kế event ID, Last-Event-ID, replay window và deduplication.

### Bài 5. gRPC streaming

Một server-streaming RPC im lặng 90 giây trong khi grpc_read_timeout là 60 giây. Giải thích điều gì xảy ra và lựa chọn giữa heartbeat message với thay đổi timeout.

### Bài 6. PING và keepalive

Phân biệt TCP SO_KEEPALIVE, HTTP/2 PING và application heartbeat. Nêu loại timeout mà từng cơ chế có thể giúp phát hiện hoặc duy trì.

### Bài 7. Client deadline

Nginx đặt grpc_read_timeout 10 phút nhưng client nhận DEADLINE_EXCEEDED sau 30 giây. Xác định lớp nào cần kiểm tra trước và vì sao.

### Bài 8. Slow client

SSE chỉ bị ngắt khi người dùng mở tab nền hoặc mạng yếu. Kiểm tra send_timeout, browser throttling, backpressure và edge timeout.

### Bài 9. Pod rollout

WebSocket/gRPC đang hoạt động bị đóng mỗi khi rollout. Xây dựng cách kiểm tra readiness, endpoint removal, preStop, terminationGracePeriodSeconds và client resume.

### Bài 10. Test release

Thiết kế test matrix có idle, heartbeat, slow client, backend restart, edge timeout và rollout cho cả WebSocket, SSE và gRPC. Nêu expected result có thể đo được.

### Câu hỏi tự kiểm tra

1. proxy_read_timeout đo tổng tuổi thọ request hay khoảng cách giữa các lần đọc upstream?
2. proxy_send_timeout áp dụng cho hướng nào?
3. send_timeout khác proxy_send_timeout như thế nào?
4. grpc_read_timeout khác client RPC deadline ra sao?
5. Vì sao một kết nối có thể bị đóng ở 60 giây dù Nginx đặt timeout 10 phút?
6. Heartbeat server-to-client giúp WebSocket ở điểm nào?
7. Client ping có luôn reset proxy_read_timeout không?
8. WebSocket ping/pong frame khác application heartbeat message như thế nào?
9. SSE comment heartbeat có tạo event nghiệp vụ không?
10. Vì sao backend SSE cần flush?
11. curl -N tắt buffering ở lớp nào?
12. proxy_buffering off có tắt buffering ở CDN không?
13. Last-Event-ID giúp phục hồi điều gì?
14. grpc_socket_keepalive bật cơ chế nào?
15. TCP keepalive có gửi gRPC message không?
16. HTTP/2 PING khác gRPC message ra sao?
17. Vì sao không giả định PING reset grpc_read_timeout?
18. DEADLINE_EXCEEDED thường liên quan giới hạn nào?
19. UNAVAILABLE có thể xuất hiện khi proxy/backend đóng kết nối không?
20. Vì sao HTTP 200 chưa chứng minh gRPC RPC status OK?
21. keepalive_timeout có phải timeout của WebSocket tunnel không?
22. Load balancer idle timeout có thể khác Nginx timeout như thế nào?
23. NAT/firewall có thể làm gì với TCP state idle?
24. Vì sao access log của stream dài chỉ xuất hiện sau khi kết thúc?
25. worker_shutdown_timeout ảnh hưởng kết nối dài khi reload ra sao?
26. terminationGracePeriodSeconds ảnh hưởng stream trong Pod thế nào?
27. proxy_next_upstream có migrate WebSocket đang chạy sang backend khác không?
28. Vì sao cần test backend trực tiếp và qua từng proxy hop?
29. Khi nào nên dùng heartbeat và khi nào nên giới hạn tổng thời gian session?
30. Những metrics nào giúp phát hiện disconnect trước khi người dùng báo lỗi?

## 22. Kiến thức cần ghi nhớ

- WebSocket, SSE và gRPC streaming là các luồng dài; kiểm tra handshake thành công chưa đủ để xác nhận kết nối sống ổn định.
- Connect timeout, read timeout, send timeout, client deadline, edge idle timeout và max connection age đo các giới hạn khác nhau.
- proxy_read_timeout và grpc_read_timeout đo khoảng thời gian giữa các lần đọc liên tiếp từ upstream, không mặc định là tổng tuổi thọ stream.
- proxy_send_timeout/grpc_send_timeout kiểm soát khoảng cách giữa các lần ghi tới upstream; send_timeout kiểm soát khoảng cách giữa các lần ghi tới client.
- WebSocket cần heartbeat theo đúng hướng; backend ping/message giúp tạo hoạt động server-to-client để tránh upstream read idle timeout.
- SSE cần backend flush event/comment heartbeat, Content-Type đúng, proxy_buffering off và reconnect/resume bằng Last-Event-ID khi cần.
- gRPC streaming cần timeout phù hợp với khoảng message, client deadline hữu hạn và final RPC status được đọc từ gRPC client.
- TCP keepalive, HTTP/2 PING và application heartbeat thuộc các lớp khác nhau; không thay thế lẫn nhau.
- CDN, load balancer, ingress, firewall và NAT có thể đóng kết nối trước khi timeout Nginx hết hạn.
- Reload, Pod rollout, restart và node drain có thể đóng stream; cần graceful drain cùng reconnect/resume.
- Một stream đang chạy không thể được Nginx tự động chuyển sang upstream khác như request mới.
- Đọc timestamp, access/error logs, backend logs, edge logs và metrics để xác định đúng hop đóng kết nối.
- Thay đổi timeout cần có heartbeat, resource budget, reconnect policy và test no-heartbeat/heartbeat; tránh đặt vô hạn.

### Tài liệu chính thức để đối chiếu

- Nginx — Proxy module (proxy_read_timeout, proxy_send_timeout, buffering): https://nginx.org/en/docs/http/ngx_http_proxy_module.html
- Nginx — gRPC module (grpc_read_timeout, grpc_send_timeout, grpc_socket_keepalive): https://nginx.org/en/docs/http/ngx_http_grpc_module.html
- Nginx — Core module (send_timeout, keepalive_timeout, worker_shutdown_timeout): https://nginx.org/en/docs/http/ngx_http_core_module.html
- Nginx — WebSocket proxying: https://nginx.org/en/docs/http/websocket.html
- MDN — Server-Sent Events: https://developer.mozilla.org/en-US/docs/Web/API/Server-sent_events
- gRPC — Deadlines: https://grpc.io/docs/guides/deadlines/
- gRPC — Keepalive: https://grpc.io/docs/guides/keepalive/
- Kubernetes — Pod lifecycle: https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/

Các timeout, heartbeat interval, hostname, port và thời lượng trong ví dụ chỉ để minh họa. Trước production, xác minh đúng phiên bản Nginx và policy của từng hop; đo khoảng im lặng thực tế, chọn timeout có margin, kiểm thử reconnect/resume và theo dõi tài nguyên khi giữ nhiều stream đồng thời.
