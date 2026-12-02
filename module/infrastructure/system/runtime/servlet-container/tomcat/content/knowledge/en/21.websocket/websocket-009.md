# Cân bằng tải và trạng thái kết nối dài

Một ứng dụng WebSocket trên Apache Tomcat thường hoạt động tốt khi chỉ có một server: trình duyệt mở kết nối, Tomcat giữ một `jakarta.websocket.Session` và gửi thông điệp hai chiều. Khi triển khai nhiều Tomcat instance phía sau reverse proxy hoặc load balancer, bản chất **kết nối tồn tại lâu** làm thay đổi hoàn toàn cách cân bằng tải, vận hành và quản lý trạng thái.

Khác HTTP request ngắn, sau khi WebSocket handshake thành công, luồng dữ liệu hai chiều gắn với **một kết nối mạng đi tới một backend cụ thể**. Load balancer không thể chuyển một WebSocket connection đang mở sang node khác chỉ bằng cách đổi thuật toán routing. Nếu node dừng, phiên kết nối bị ngắt; client phải mở kết nối mới và khôi phục trạng thái ứng dụng. Những kết nối đang mở ở nhiều node cũng không tự chia sẻ danh sách người dùng online, phòng chat, subscription hoặc thông điệp.

Bài học thuộc chương **WebSocket** của module học kiến trúc và vận hành Apache Tomcat trong hệ thống Java production. Mục tiêu là thiết kế cân bằng tải đúng cho HTTP Upgrade, phân biệt connection affinity với session stickiness, mở rộng trạng thái qua nhiều node, kiểm soát timeout/heartbeat, triển khai rolling an toàn, và xây dựng kiểm thử cùng chỉ số giám sát có thể dùng trong thực tế.

Ví dụ tham chiếu **Apache Tomcat 11.0.29**, Jakarta WebSocket API, RFC 6455 và Nginx. Mọi địa chỉ, domain, timeout hoặc sức chứa trong bài chỉ nhằm minh họa; không coi là thông số mặc định cho mọi môi trường.

## 1. WebSocket khác HTTP request thông thường ở chỗ nào?

### 1.1. Từ HTTP handshake sang kết nối dài

WebSocket qua HTTP/1.1 bắt đầu bằng request có ý định Upgrade:

```http
GET /chat/ws HTTP/1.1
Host: chat.example.test
Connection: Upgrade
Upgrade: websocket
Sec-WebSocket-Version: 13
Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==
Origin: https://chat.example.test
```

Nếu hợp lệ và được chấp nhận, server trả:

```http
HTTP/1.1 101 Switching Protocols
Connection: Upgrade
Upgrade: websocket
Sec-WebSocket-Accept: s3pPLMBiTxaQ9kYGzzhZRbK+xOo=
```

Từ thời điểm đó, cùng kết nối mang **WebSocket frames**, không còn là một chuỗi request/response HTTP/1.1 độc lập như trước. RFC 6455 mô tả message text/binary, control frame Ping/Pong/Close và close handshake.

Các ví dụ dùng HTTP/1.1 Upgrade vì đây là cách cấu hình phổ biến với reverse proxy. Có cơ chế WebSocket qua các phiên bản HTTP khác trong một số hệ sinh thái, nhưng không được suy luận rằng mọi gateway/Connector tự hỗ trợ chúng; phải kiểm thử đường đi của stack thực tế.

### 1.2. Connection không phải là request ngắn

| Khía cạnh | HTTP request ngắn | WebSocket đã Upgrade |
|---|---|---|
| Đơn vị router thường xử lý | Một request | Kết nối được chọn lúc thiết lập |
| Thời gian sống | Thường ngắn | Có thể hàng phút hoặc giờ |
| Cân bằng tải | Mỗi request có thể chọn node khác | Connection đang mở tiếp tục trên node đã nhận |
| Dữ liệu gửi | Client request, server response | Hai chiều bất kỳ lúc nào |
| Trạng thái trong RAM | Có thể không có | `Session`, subscription, bộ đệm và resource |
| Node chết | Request hiện tại lỗi, request sau có thể retry | Connection mất, cần reconnect và resume |
| Drain deployment | Ngăn request mới, chờ request cũ | Cần kế hoạch đóng/di chuyển kết nối ở tầng ứng dụng |
| Load metric | RPS, latency, in-flight HTTP | Active connections, message rate, queue bytes, tuổi kết nối |

**Kết nối WebSocket không tự chuyển node khi cân bằng tải đổi trọng số.** Chỉ một lần kết nối mới có thể được chọn backend khác.

### 1.3. WSS bảo vệ gì?

`wss://` là WebSocket qua TLS; `ws://` không có TLS. TLS có thể kết thúc tại reverse proxy, ngay trên Tomcat Connector hoặc được mã hóa lại giữa các hop.

```text
Browser --WSS:443--> Reverse proxy --WS/HTTP:8080--> Tomcat A
                                      |
                                      +--------------> Tomcat B
```

TLS public không đảm bảo hop proxy → Tomcat đã mã hóa. Nếu đường backend qua mạng không đáng tin, cần HTTPS/TLS hoặc mTLS theo chính sách. Đồng thời, forwarded headers và nhận diện IP phải được quản lý theo proxy trust boundary; chúng không biến thành thông tin đáng tin chỉ vì request public dùng WSS.

## 2. Điều gì xảy ra khi load balancer có nhiều Tomcat node?

### 2.1. Chọn một backend lúc bắt đầu

Giả sử cụm có ba node:

```mermaid
flowchart LR
    U1[Client A] --> LB[HTTPS / WebSocket Load Balancer]
    U2[Client B] --> LB
    U3[Client C] --> LB
    LB --> T1[Tomcat A]
    LB --> T2[Tomcat B]
    LB --> T3[Tomcat C]
    T1 --> S1[WebSocket sessions của A]
    T2 --> S2[WebSocket sessions của B]
    T3 --> S3[WebSocket sessions của C]
```

Khi Client A được LB gán cho Tomcat A, các frame của **chính kết nối đó** tiếp tục đi tới Tomcat A. Client B có thể được đặt ở Tomcat B. Cả hai có thể cùng truy cập URL `wss://chat.example.test/chat/ws` nhưng không chia sẻ bộ nhớ ứng dụng chỉ vì dùng một domain.

### 2.2. Load balancer không đọc từng WebSocket message để chọn backend mới

Sau HTTP 101, LB thông thường chuyển dữ liệu trong tunnel của kết nối. Dù hệ thống có hỗ trợ L7 WebSocket inspection, việc thay server đích giữa một stream đang mở không phải khả năng tự động được RFC 6455/Tomcat cung cấp.

Vì thế:

- Đổi thuật toán LB từ round-robin sang least-connections không di chuyển socket đã mở.
- Giảm weight một node không tự di chuyển 5.000 kết nối đang bám vào node đó.
- Health check fail làm node không nhận **kết nối mới**, nhưng không bảo toàn những kết nối hiện hữu nếu tiến trình/backend đã chết.
- Reconnect là một kết nối **mới** và có thể được phân phối sang node khác.

### 2.3. Định nghĩa “session” tránh nhầm lẫn

| Loại session/trạng thái | Chủ sở hữu | Có tự chuyển sang node khác? |
|---|---|---|
| TCP connection | Client, LB và backend được chọn | Không |
| TLS session | Các TLS endpoints của hop | Không phải WebSocket application state |
| `jakarta.websocket.Session` | WebSocket endpoint/container của node | Không tự di chuyển/replicate live socket |
| `HttpSession` | Servlet container/session manager hoặc store | Có thể replicate tùy cấu hình, **không gồm socket** |
| Cookie `JSESSIONID` | Browser + HTTP session mapping | Hỗ trợ routing, không thay connection |
| User identity/JWT | Auth framework/identity provider | Có thể xác minh lại khi reconnect |
| Room membership, subscription | Ứng dụng, có thể để ở RAM hoặc store | Chỉ tồn tại cross-node nếu thiết kế |
| Event history/offset | Database/broker/event log | Có thể hỗ trợ resume nếu lưu bền vững |

**HTTP session replication không phải WebSocket connection replication.** Tomcat Cluster có thể hỗ trợ một số dạng HttpSession replication, nhưng một TCP/WebSocket socket không được “copy” sang JVM khác để tiếp tục gửi frame.

## 3. Connection affinity khác sticky session

### 3.1. Connection affinity là thuộc tính tự nhiên của stream

Trong thời gian một WebSocket connection đang hoạt động, nó luôn được phục vụ bởi backend ban đầu. Điều này đúng ngay cả khi load balancer không bật sticky session cookie.

Vì thế “WebSocket cần sticky session để mọi frame luôn tới cùng node” là cách giải thích **không chính xác**: mọi frame của một connection đã mở vốn đi cùng đường kết nối.

### 3.2. Sticky session có tác dụng ở lần kết nối tiếp theo

Sticky session, session affinity hoặc persistence của LB định tuyến **những kết nối/request mới** của một client về một backend theo:

- Cookie do LB cấp.
- Cookie/route `JSESSIONID` của Servlet session.
- Source IP hash.
- Header hoặc routing key đã được xác minh.
- Consistent hashing.

Nếu Client A mất kết nối và mở lại, sticky session có thể đưa A về Tomcat A khi node còn khả dụng. Tuy nhiên, nó **không bảo đảm** reconnect về đúng A nếu node A hỏng, Pod được thay, cookie mất, session hết hạn hoặc LB đổi cấu hình.

### 3.3. Khi nào cần sticky, khi nào không?

| Kiến trúc | Có cần sticky để đúng nghiệp vụ? | Nhận xét |
|---|---|---|
| Chỉ có session in-memory trên một Tomcat | Có thể cần cho HTTP login và reconnect | Không giải quyết node failure |
| WebSocket dùng shared identity store và broker | Không nhất thiết | Một kết nối mới có thể vào node bất kỳ |
| Người dùng có subscription chỉ ở map JVM | Sticky có thể che bớt lỗi | Dễ mất subscription khi node thay |
| Ứng dụng stateless handshake + durable event replay | Thường không cần | Dễ scale/rolling hơn |
| Nhiều node chạy theo room ownership | Cần định tuyến đến owner hoặc backplane phù hợp | Phải xử lý owner migration |
| CDN/LB đặt persistence theo source IP | Không đủ bảo đảm user affinity | NAT, VPN, mobile IP thay đổi |

**Thiết kế tốt cho cluster:** cho phép reconnect đến bất kỳ node khỏe nào, xác thực lại, đăng ký lại subscription và resume events từ nguồn bền vững nếu nghiệp vụ cần.

### 3.4. Tác dụng phụ của sticky lâu dài

- Một node có thể giữ nhiều người dùng “siêu hoạt động” dù node khác rảnh.
- Nếu IP hash, hàng nghìn client sau cùng NAT có thể dồn vào một node.
- Sau deploy, node cũ còn nhiều kết nối rất lâu dù traffic HTTP mới đã chuyển đi.
- Di chuyển người dùng có thể gây bất thường nếu state chỉ có trong RAM.

Đừng coi sticky là cơ chế tự cân bằng số kết nối; cần đo phân bố active connection và khả năng reconnect thực tế.

## 4. Proxy phải hỗ trợ WebSocket Upgrade đúng cách

### 4.1. Header `Upgrade` và `Connection` là hop-by-hop

RFC 6455 sử dụng HTTP/1.1 Upgrade. Nginx giải thích rằng `Upgrade` và `Connection` là **hop-by-hop headers**, không được chuyển tiếp tự động qua reverse proxy. Phải cấu hình chúng để backend Tomcat nhận được yêu cầu đổi giao thức.

Lỗi thường gặp:

- Request chỉ tới Tomcat như HTTP GET thông thường.
- Backend trả `400` hoặc `404`, không có `101`.
- Browser báo `Error during WebSocket handshake`.
- Kết nối được tạo nhưng bị đóng do timeout mặc định của proxy.

### 4.2. Ví dụ Nginx hoàn chỉnh ở mức cơ bản

```nginx
# Khai trong context http{}, không đặt map trong location{}.
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

upstream tomcat_websocket {
    least_conn;
    server 10.24.0.11:8080 max_fails=3 fail_timeout=10s;
    server 10.24.0.12:8080 max_fails=3 fail_timeout=10s;
}

server {
    listen 443 ssl;
    server_name chat.example.test;

    ssl_certificate     /etc/nginx/tls/chat-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/chat.key;

    location /chat/ws {
        proxy_pass http://tomcat_websocket;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;

        proxy_set_header Host chat.example.test;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Host chat.example.test;
        proxy_set_header X-Forwarded-Port 443;

        # Nếu đây là public ingress đầu tiên, không tin XFF từ client.
        proxy_set_header X-Forwarded-For $remote_addr;

        proxy_read_timeout 90s;
        proxy_send_timeout 90s;
    }
}
```

Đây là ví dụ định hướng; còn cần cấu hình unknown Host/default server, HTTP→HTTPS, giới hạn mạng backend, ACL, logging và kiểm thử theo topology. Với Nginx phiên bản mới hơn, giá trị mặc định HTTP version trong `proxy_pass` có thể khác, nhưng khai `proxy_http_version 1.1` tường minh vẫn giúp dễ hiểu khi dùng HTTP/1.1 Upgrade.

### 4.3. Khi proxy không phải public ingress đầu tiên

Nếu trước Nginx còn CDN hoặc L7 LB, `$remote_addr` có thể là IP của CDN/LB chứ không phải browser. Khi đó cần một hợp đồng proxy trust rõ ràng:

1. CDN xác minh client và ghi đè metadata từ request ngoài.
2. Nginx chỉ tin header nguồn client khi TCP peer thuộc dải IP của CDN/LB đã xác minh.
3. Nginx chuẩn hóa header chuyển tiếp tới Tomcat.
4. Tomcat dùng RemoteIpValve hoặc cấu hình proxy tương ứng với đúng allowlist.

Không sao chép `$proxy_add_x_forwarded_for` ở ingress ngoài nếu client có thể tự chèn header giả. Không để origin backend cho phép client Internet kết nối trực tiếp.

### 4.4. Timeout 60 giây của Nginx và heartbeat

Theo tài liệu chính thức Nginx, trong WebSocket tunnel, nếu upstream không truyền dữ liệu trong **60 giây** theo mặc định, proxy có thể đóng kết nối. `proxy_read_timeout` được đặt cho **khoảng im lặng giữa các lần đọc**, không phải giới hạn tổng thời gian sống socket.

Ví dụ:

```nginx
proxy_read_timeout 90s;
```

không có nghĩa “mọi kết nối WebSocket chỉ được sống 90 giây”. Nếu server thường xuyên gửi frame có ý nghĩa hoặc Ping/Pong phù hợp, một connection có thể tồn tại lâu hơn nhiều.

Không nâng timeout lên vô hạn để “chữa” lỗi disconnect. Cần cân bằng idle cleanup, bảo vệ tài nguyên và nhu cầu reconnect.

### 4.5. Cấu hình theo toàn bộ đường đi

Một đường WebSocket có thể gồm:

```text
Browser
  -> CDN idle timeout
  -> Load balancer connection idle timeout
  -> Nginx proxy_read_timeout / proxy_send_timeout
  -> Tomcat WebSocket session idle timeout
  -> Application heartbeat / timeout
```

**Giới hạn hiệu dụng** có thể đến từ bất kỳ hop nào. Nếu LB ở trước Nginx cắt sau 45 giây im lặng, tăng `proxy_read_timeout` của Nginx lên 300 giây không sửa được lỗi.

## 5. Timeout, heartbeat và phát hiện kết nối chết

### 5.1. Không có một “WebSocket timeout” chung cho tất cả tầng

| Cấp | Timeout/điều kiện | Điều gì xảy ra? |
|---|---|---|
| Browser/network | Mất kết nối, sleep, đổi mạng | Connection có thể biến mất hoặc chỉ được phát hiện muộn |
| LB/CDN | Idle connection policy | Có thể đóng tunnel dù Tomcat còn chạy |
| Nginx | `proxy_read_timeout`, `proxy_send_timeout` | Đóng khi không đọc/ghi được trong khoảng cấu hình |
| Tomcat WebSocket | `Session.setMaxIdleTimeout()` | Đóng session idle theo API |
| Tomcat read/write idle | `READ_IDLE_TIMEOUT_MS`, `WRITE_IDLE_TIMEOUT_MS` | Quản lý im lặng theo hướng đọc/ghi |
| Application | Heartbeat, lease, subscription TTL | Quyết định user có còn active về mặt nghiệp vụ |
| Deployment | Drain grace/deadline | Chủ động kết thúc connection để chuyển release |

Các tầng này có thể dùng các định nghĩa “idle” khác nhau: có tầng quan sát **byte trên socket**, có tầng quan sát **message của WebSocket**, có tầng chỉ quan tâm **event nghiệp vụ**.

### 5.2. Tomcat WebSocket configuration

Tomcat 11 hỗ trợ:

- `Session.setMaxIdleTimeout(long milliseconds)` từ Jakarta WebSocket.
- `org.apache.tomcat.websocket.READ_IDLE_TIMEOUT_MS`: timeout khi không nhận WebSocket message trong một khoảng ms.
- `org.apache.tomcat.websocket.WRITE_IDLE_TIMEOUT_MS`: timeout khi không gửi WebSocket message trong một khoảng ms.
- `org.apache.tomcat.websocket.BLOCKING_SEND_TIMEOUT`: timeout cho blocking send; Tomcat mô tả mặc định 20.000 ms.
- `org.apache.tomcat.websocket.SESSION_CLOSE_TIMEOUT`: thời gian chờ close reply, mặc định 30.000 ms.

Các thuộc tính Tomcat-specific được đặt trong `Session.getUserProperties()` với kiểu `Long` khi tài liệu yêu cầu. Đừng dùng chuỗi như `"60000"` cho một thuộc tính mà Tomcat yêu cầu `Long`.

### 5.3. Ví dụ chọn timeout mang tính minh họa

Nếu Nginx `proxy_read_timeout=90s`, có thể thiết kế:

```text
Ứng dụng gửi heartbeat hoặc Ping định kỳ: 25s
Tomcat read idle timeout:               75s
Nginx proxy_read_timeout:               90s
Ứng dụng phát hiện kết nối lỗi:          theo 2-3 heartbeat misses
Client reconnect backoff:               có jitter, trần hợp lý
```

Các số này **chỉ để mô tả quan hệ**, không phải cấu hình tối ưu cho mọi production. Cần xác định liệu heartbeat đi qua proxy ở cả hai hướng, liệu Tomcat idle timer đếm control frames hay application messages, và chính sách của CDN/LB trước khi áp dụng.

### 5.4. Ping/Pong ở WebSocket protocol

RFC 6455 định nghĩa control frame Ping và Pong. Server có thể gửi Ping để kiểm tra peer, còn peer phản hồi Pong theo giao thức. Từ Tomcat Jakarta WebSocket API có thể gửi:

```java
session.getBasicRemote().sendPing(ByteBuffer.allocate(0));
```

Đây chỉ là một dòng minh họa; cần import `java.nio.ByteBuffer`, xử lý `IOException`, không gọi đồng thời nhiều send trái contract, và lên lịch heartbeat bằng một scheduler được quản lý/cleanup đúng vòng đời ứng dụng.

Trình duyệt với WebSocket API JavaScript thông thường **không cung cấp hàm gửi protocol Ping frame trực tiếp**. Nếu cần client chủ động gửi heartbeat, dùng **application-level message** như `{"type":"ping"}` và để server phản hồi. Đừng đánh đồng message JSON “ping” với control frame Ping của RFC 6455.

### 5.5. Heartbeat không thay thế reconnect

Ngay cả khi gửi Ping đều đặn, vẫn có các tình huống:

- Browser sleep làm timer chạy chậm hoặc dừng.
- Mạng di động đổi IP.
- NAT state biến mất.
- Node bị kill ngay, không kịp Close frame.
- Tầng LB đóng tunnel mà một phía chưa phát hiện.

Vì vậy client vẫn phải hỗ trợ `onclose`/error, timeout phát hiện liveness và reconnect có backoff.

## 6. Trạng thái nào nên lưu trên node, trạng thái nào phải chia sẻ?

### 6.1. Một WebSocket Session là đối tượng cục bộ

Jakarta WebSocket `Session` đại diện cho một conversation cụ thể. Nó giữ:

- ID, trạng thái open/closed.
- Remote endpoint dùng để gửi message.
- User properties của connection.
- Thông tin Principal và URL parameters nếu có.
- Bộ đệm/metadata cần cho WebSocket.

Nó **không** phải một đối tượng có thể serialize rồi khởi tạo lại trên Tomcat node khác để tiếp tục TCP connection cũ.

### 6.2. Phân loại state theo vòng đời

| Loại state | Nơi lưu phù hợp | Khi node chết |
|---|---|---|
| Object `Session` và socket | RAM node đang sở hữu connection | Mất, phải reconnect |
| Hàng đợi gửi tạm của từng connection | RAM, giới hạn chặt | Có thể mất; ứng dụng quyết định replay |
| Danh sách local connections theo user | RAM node | Tạo lại khi client reconnect |
| User identity/permission | IdP/DB/service xác thực | Xác thực lại và kiểm tra quyền |
| Subscription/room membership cần khôi phục | Shared DB/cache hoặc gửi lại lúc reconnect | Có thể khôi phục |
| Presence “đang online” | Store có TTL/lease hoặc tổng hợp theo node | Lease tự hết hạn nếu node chết |
| Chat message/notification history | Durable DB/event log | Có thể truy xuất lại |
| Offset/last acknowledged event | Client + durable checkpoint theo thiết kế | Dùng để resume |
| Node routing directory | Store với TTL hoặc control plane | Loại bỏ node chết |
| Metrics/traces | Observability pipeline | Không dùng làm nguồn dữ liệu nghiệp vụ |

Không đưa mọi thứ vào Redis chỉ vì có nhiều node. Chỉ những phần cần chia sẻ hoặc khôi phục qua failure mới phải có mô hình lưu trữ liên node.

### 6.3. `Session.getOpenSessions()` không phải danh sách global

Jakarta WebSocket cung cấp `Session.getOpenSessions()` trả bản sao tập các session đang mở tới cùng endpoint theo phạm vi runtime mà implementation quản lý. Trong một cluster Tomcat độc lập, nó **không** đại diện cho tất cả sockets tại những JVM khác.

Ví dụ sai về mặt kiến trúc:

```java
for (Session candidate : session.getOpenSessions()) {
    candidate.getAsyncRemote().sendText("global announcement");
}
```

Code có thể gửi cho các connection mà node hiện tại biết, nhưng **không bảo đảm** người dùng đang nối Tomcat B nhận được thông điệp từ Tomcat A.

## 7. Broadcast và subscription trên nhiều node

### 7.1. Bài toán chat room

Giả sử room `support-42` có:

- User A nối Tomcat 1.
- User B nối Tomcat 2.
- User C nối Tomcat 3.

Nếu A gửi `"hello"`, Tomcat 1 phải tìm cách để B và C cũng nhận event. Gửi trực tiếp tới map `Session` cục bộ của node 1 không đủ.

### 7.2. Pub/sub backplane

Một kiến trúc phổ biến:

```mermaid
flowchart TB
    A[User A] --> T1[Tomcat 1]
    B[User B] --> T2[Tomcat 2]
    C[User C] --> T3[Tomcat 3]
    T1 --> Broker[(Message broker / Pub-sub)]
    Broker --> T1
    Broker --> T2
    Broker --> T3
    T1 --> L1[Local WebSocket sessions]
    T2 --> L2[Local WebSocket sessions]
    T3 --> L3[Local WebSocket sessions]
    DB[(Durable event store)] -.-> T1
    DB -.-> T2
    DB -.-> T3
```

Luồng:

1. Tomcat 1 nhận message của A, xác thực và kiểm tra A có quyền gửi tới room.
2. Ứng dụng ghi sự kiện theo durability yêu cầu (nếu cần bảo đảm không mất).
3. Publisher đưa sự kiện vào broker/topic tương ứng.
4. Các node đang có subscribers room đó nhận event.
5. Mỗi node chỉ gửi tới **WebSocket sessions cục bộ** phù hợp.
6. Client xác nhận xử lý hoặc lưu checkpoint theo protocol ứng dụng.

### 7.3. Không phải broker nào cũng bảo đảm replay

| Cách phân phối | Ưu điểm | Cần thiết kế thêm |
|---|---|---|
| Redis Pub/Sub thông thường | Đơn giản, latency thấp | Không bảo đảm replay khi subscriber offline |
| Durable stream/message log | Có offset/replay | Consumer group, ordering, retention, duplicate |
| Queue chia việc giữa workers | Phù hợp job xử lý một lần | Không đồng nghĩa broadcast đến mọi node |
| Direct node-to-node RPC | Kiểm soát routing trực tiếp | Service discovery, retry, node failure |
| Shared database polling | Dễ tích hợp hệ thống nhỏ | Latency, tải DB, watermark và race |

**Không dùng một competing-consumer queue duy nhất để gửi sự kiện cho mọi node**, vì message có thể chỉ đến một consumer. Phải phân biệt *broadcast fan-out* với *work distribution*.

### 7.4. Mô hình node-local registry

Mỗi Tomcat node có thể duy trì:

```text
Node 1:
  room:support-42 -> [Session A, Session D]
  room:alerts     -> [Session E]

Node 2:
  room:support-42 -> [Session B]
  room:alerts     -> [Session F]
```

Broker chuyển event tới các node; node nhận rồi fan-out đến các session hiện diện tại node đó. Registry local có thể là concurrent map, nhưng cần cleanup ở `@OnClose`, `@OnError` và cả timeout/shutdown.

Nếu dùng subscription registry chia sẻ, entry cần chứa node ID/lease hoặc cơ chế liveness, vì node chết có thể bỏ lại record “user online” cũ.

### 7.5. Presence và “online” không phải trạng thái tuyệt đối

Một người dùng có thể mở nhiều tab/thiết bị, mỗi thiết bị giữ một WebSocket khác nhau. Presence nên dựa trên tập kết nối/lease, không đặt một boolean duy nhất khi `@OnClose` của một tab xảy ra.

Ví dụ:

```text
user-42:
  connection-1 -> Tomcat 1, tab laptop
  connection-2 -> Tomcat 2, phone
```

Khi tab laptop đóng, người dùng vẫn có connection-2. Với store phân tán, dùng TTL/heartbeat/lease để presence tự được thu hồi sau node crash, không phụ thuộc tuyệt đối vào callback `@OnClose`.

## 8. Mẫu Jakarta WebSocket endpoint cho một node

### 8.1. Ví dụ mô tả vòng đời kết nối cục bộ

Sau đây là endpoint minh họa dùng Jakarta WebSocket API trên Tomcat 11:

```java
package com.example.chat;

import jakarta.websocket.CloseReason;
import jakarta.websocket.OnClose;
import jakarta.websocket.OnError;
import jakarta.websocket.OnMessage;
import jakarta.websocket.OnOpen;
import jakarta.websocket.Session;
import jakarta.websocket.server.ServerEndpoint;

import java.io.IOException;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

@ServerEndpoint("/ws")
public class ChatEndpoint {
    // LOCAL to this WAR/classloader/JVM, NOT a cluster-wide registry.
    private static final ConcurrentMap<String, Session> LOCAL =
            new ConcurrentHashMap<>();

    @OnOpen
    public void onOpen(Session session) throws IOException {
        if (session.getUserPrincipal() == null) {
            session.close(new CloseReason(
                    CloseReason.CloseCodes.VIOLATED_POLICY,
                    "authentication-required"));
            return;
        }

        // Example policy only; tune with proxy and heartbeat timeouts.
        session.setMaxIdleTimeout(120_000L);
        session.getUserProperties().put(
                "org.apache.tomcat.websocket.READ_IDLE_TIMEOUT_MS",
                90_000L);

        LOCAL.put(session.getId(), session);
        // In a real app: authorize room subscription separately.
    }

    @OnMessage
    public void onText(String message, Session session) {
        // Demo only: do not trust the client payload.
        // Authenticate/authorize, validate size/schema and publish via
        // a shared broker if this is meant for other Tomcat nodes.
        if (session.isOpen()) {
            session.getAsyncRemote().sendText("ack");
        }
    }

    @OnClose
    public void onClose(Session session, CloseReason reason) {
        LOCAL.remove(session.getId(), session);
        // Release local subscriptions and leases as appropriate.
    }

    @OnError
    public void onError(Session session, Throwable error) {
        // Send sensitive details to protected logs, not to clients.
        if (session != null) {
            LOCAL.remove(session.getId(), session);
        }
    }
}
```

Lưu ý khi đưa vào production:

- Endpoint phải được bảo vệ ngay từ HTTP handshake bằng security constraint/framework/Configurator phù hợp; việc đóng ở `@OnOpen` chỉ là lớp phòng vệ bổ sung, không thay thế ngăn upgrade chưa xác thực.
- `@OnMessage` cần validate dữ liệu, rate limit, phân quyền trên từng room/action, kiểm soát message size và slow consumers.
- `LOCAL` chỉ là registry trong **một classloader của WAR trên một JVM**; không phải shared session store.
- Không giữ static map vô hạn khi redeploy; cleanup mọi session và resource ở shutdown.
- `getAsyncRemote().sendText()` cần quan sát callback/failure và giới hạn pending writes trong ứng dụng thực tế; đừng gửi message vô hạn.
- Authenticated Principal có thể thiếu nếu app xác thực bằng cách không tích hợp với container; khi đó cần cơ chế xác thực handshake tương ứng.

### 8.2. `@OnClose` không luôn được gọi đúng thời điểm mong đợi

Node có thể bị `SIGKILL`, mất nguồn, network partition hoặc container bị kill trước close handshake. Khi đó các node khác không thể tin rằng một callback local sẽ luôn chạy để xóa presence global.

Nếu dùng shared presence store, cần cơ chế **TTL/lease** và reconciliation thay vì chỉ phụ thuộc vào `@OnClose`.

### 8.3. `@OnMessage` không phải nơi chạy công việc lâu

Một WebSocket endpoint có thể nhận nhiều sự kiện liên tục. Nếu xử lý nặng hoặc gọi downstream chậm trực tiếp trong callback, có thể tăng latency, chiếm thread hoặc tạo hàng đợi.

Nên:

- Kiểm tra authz và message schema nhanh.
- Đưa xử lý nặng sang executor/service/broker có giới hạn.
- Dùng asynchronous send có kiểm soát.
- Áp backpressure khi client không tiêu thụ kịp.
- Giới hạn outstanding tasks theo user/room/node.
- Tránh giữ transaction/database connection trong suốt tuổi đời socket.

## 9. Khôi phục trạng thái sau khi reconnect

### 9.1. Reconnect chưa đủ

Giả sử Client A đang nhận event số 101, 102, 103 thì node chết. Client mở WebSocket mới ở node B. Nếu B chỉ trả “connected” rồi tiếp tục event 110, A đã **bỏ lỡ** event 104–109.

Nếu ứng dụng cần không bỏ lỡ thông báo, phải có cách resume/replay.

### 9.2. Định danh sự kiện và checkpoint

Một event có thể mang:

```json
{
  "eventId": "room42-00000104",
  "roomId": "support-42",
  "type": "message.created",
  "schemaVersion": 2,
  "payload": {
    "messageId": "m-104",
    "text": "Xin chào"
  }
}
```

Client lưu `lastProcessedEventId` **sau khi** đã xử lý event. Khi reconnect:

```json
{
  "type": "resume",
  "roomId": "support-42",
  "afterEventId": "room42-00000104"
}
```

Server mới:

1. Xác thực lại client.
2. Kiểm tra quyền subscribe room hiện tại.
3. Đọc event log từ checkpoint.
4. Phát lại event còn trong retention.
5. Kết hợp với event đang sống mà không tạo lỗ hổng trong khoảng chuyển từ replay sang live stream.

### 9.3. Ordering, duplicate và exactly-once

Distributed event delivery có thể xảy ra:

- Event bị gửi lại sau reconnect.
- Hai bản phát cùng một event.
- Broker gửi sai thứ tự khi có nhiều partition.
- Client nhận ACK nhưng server chưa commit hoặc ngược lại.
- Message đã xử lý nhưng client mất checkpoint.

Không hứa **exactly-once end-to-end** chỉ nhờ dùng WebSocket hoặc một broker. Một hướng thực tế là:

- Event ID duy nhất để deduplicate.
- Sequence/offset theo room hoặc stream cần ordering.
- Operation idempotency key cho lệnh ghi dữ liệu.
- Durable commit trước khi xác nhận theo nghiệp vụ.
- Replay theo retention xác định.
- Gap detection và fallback tải lại snapshot khi không thể replay.

### 9.4. Snapshot + incremental events

Nếu client mất kết nối nhiều ngày và checkpoint đã nằm ngoài retention, không nên cố giữ mọi event mãi mãi chỉ để hỗ trợ reconnect. Có thể:

1. Lấy snapshot hiện tại qua HTTP API có phân quyền.
2. Nhận watermark/sequence hiện tại.
3. Subscribe WebSocket với offset/watermark.
4. Phát bù những event phát sinh giữa snapshot và subscription.

Thứ tự thiết lập snapshot/subscribe cần thiết kế **không tạo race gap**; nhiều hệ thống dùng cursor/snapshot version từ backend để bảo đảm tính nhất quán.

## 10. Client reconnect có backoff và jitter

### 10.1. Đừng reconnect đồng loạt

Nếu một deployment làm 30.000 sockets ngắt cùng lúc, 30.000 client thử reconnect ngay có thể tạo **reconnect storm**, làm tăng:

- TCP/TLS handshake và CPU.
- HTTP 101 requests trên Nginx/Tomcat.
- Identity/JWT verification, session lookup.
- Broker subscription và replay reads.
- Database queries hoặc cache misses.

RFC 6455 khuyến nghị backoff khi hồi phục sau abnormal closure; client nên dùng **exponential backoff + jitter** và trần retry hợp lý.

### 10.2. Browser client minh họa

```javascript
const URL = "wss://chat.example.test/chat/ws";
let socket = null;
let attempt = 0;
let stopped = false;
let lastEventId = null; // Persist safely if business continuity needs it.

function scheduleReconnect() {
    if (stopped) return;
    const capMs = 30000;
    const baseMs = 500;
    const exp = Math.min(capMs, baseMs * (2 ** Math.min(attempt, 8)));
    const delayMs = Math.random() * exp; // Full jitter.
    attempt += 1;
    setTimeout(connect, delayMs);
}

function connect() {
    if (stopped) return;
    socket = new WebSocket(URL);

    socket.onopen = () => {
        attempt = 0;
        if (lastEventId) {
            socket.send(JSON.stringify({
                type: "resume",
                roomId: "support-42",
                afterEventId: lastEventId
            }));
        } else {
            socket.send(JSON.stringify({
                type: "subscribe",
                roomId: "support-42"
            }));
        }
    };

    socket.onmessage = (event) => {
        const message = JSON.parse(event.data);
        // Validate event schema, deduplicate before applying to UI.
        if (message.eventId) {
            // In real code, persist only AFTER successful application.
            lastEventId = message.eventId;
        }
    };

    socket.onclose = (event) => {
        if (stopped) return;
        // Example: application-defined policy code; use real protocol rules.
        if (event.code === 1008) {
            // Authentication or policy failure: refresh auth/user action.
            return;
        }
        scheduleReconnect();
    };

    socket.onerror = () => {
        // Browsers normally do not reveal detailed transport errors.
        // Do not force multiple parallel reconnect attempts here.
    };
}

connect();
```

Đây là **minh họa** chứ chưa phải reconnect library production. Cần bổ sung timer cancellation/đơn kết nối, xác thực lại khi token hết hạn, heartbeat, pause khi offline hoặc tab background, persistent checkpoint đúng nghĩa, retry cap, và xử lý trường hợp server yêu cầu backoff. Không đưa access token nhạy cảm vào query string để tránh lộ qua log/history.

### 10.3. Browser không bảo đảm gọi timer đều trong background

Tab nền, mobile browser và thiết bị sleep có thể trì hoãn `setTimeout`. Client không nên giả định thời điểm reconnect hoặc heartbeat luôn chính xác. Khi tab quay lại foreground, kiểm tra liveness và đồng bộ lại state nếu cần.

### 10.4. Retry không được tạo tác vụ ghi trùng

Nếu client gửi lệnh `createOrder`, mất connection trước khi thấy ACK rồi gửi lại sau reconnect, server có thể đã xử lý lệnh cũ. Dùng operation ID/idempotency key và ràng buộc transaction phù hợp trước khi retry thao tác ghi.

## 11. Rolling deployment và connection draining

### 11.1. Vấn đề của kết nối rất dài

Khi triển khai release mới, có thể có:

```text
Tomcat A (release 001) -- 8.000 sockets đang mở
Tomcat B (release 002) -- 500 sockets mới
```

Dù LB không gửi connection mới tới A, các sockets cũ có thể tiếp tục ở A rất lâu. Nếu giữ release cũ vô hạn, tài nguyên, bảo trì và vá bảo mật trở nên khó kiểm soát.

### 11.2. Quy trình drain có kiểm soát

```mermaid
flowchart TD
    A[Chọn node Tomcat cần cập nhật] --> B[Chuyển trạng thái thành draining]
    B --> C[LB không gửi WebSocket handshakes mới]
    C --> D[Ứng dụng ngừng nhận subscription mới]
    D --> E[Thông báo chuẩn bị reconnect nếu protocol hỗ trợ]
    E --> F[Close các kết nối còn lại với code phù hợp]
    F --> G[Client reconnect với backoff + resume]
    G --> H[Quan sát open connections và lỗi]
    H --> I{Đã đạt ngưỡng hoặc deadline?}
    I -->|Chưa| H
    I -->|Rồi| J[Stop Tomcat và deploy phiên bản mới]
    J --> K[Health/readiness/handshake test]
    K --> L[Đưa node trở lại LB]
```

Điểm then chốt: **ngừng nhận kết nối mới trước, giải quyết kết nối hiện hữu sau**, rồi mới stop process. Không thể drain một socket chỉ bằng việc xóa endpoint khỏi LB mà kỳ vọng socket tự đi sang node khác.

### 11.3. Chủ động đóng bằng WebSocket Close frame

RFC 6455 định nghĩa `1001 (Going Away)` cho trường hợp server rời đi hoặc endpoint đang dừng. Ví dụ:

```java
try {
    session.close(new CloseReason(
            CloseReason.CloseCodes.GOING_AWAY,
            "server-maintenance"));
} catch (IOException e) {
    // Ghi log nội bộ; connection có thể đã mất.
}
```

Close frame giúp client nhận tín hiệu có chủ đích nếu mạng còn hoạt động. Không bảo đảm mọi client nhận được vì crash, network partition và timeout vẫn có thể xảy ra.

Một số hệ thống dùng mã bổ sung theo danh mục WebSocket đã đăng ký, nhưng cần kiểm tra compatibility của client library. Đừng dùng `1006` trong Close frame: RFC 6455 dành riêng mã này để **biểu thị đóng bất thường**, không được truyền trên wire.

### 11.4. Deadline hữu hạn

Nếu server chờ mọi socket tự đóng, triển khai có thể không bao giờ kết thúc. Đặt thời hạn drain theo SLO và chính sách:

- Ngừng upgrade mới.
- Cho phép connection đang xử lý giao dịch quan trọng hoàn tất trong giới hạn.
- Gửi event gợi ý reconnect khi phù hợp.
- Close các socket còn lại bằng `1001`.
- Sau deadline, stop process theo quy trình và quan sát reconnect.

Không gọi close trong khi business transaction chưa commit rồi giả định dữ liệu chắc chắn không bị mất. Event delivery và operation commit cần hợp đồng rõ ràng.

### 11.5. Kubernetes: readiness, preStop và grace

Với workload Tomcat trong Kubernetes:

- Readiness chuyển false giúp Service/Ingress ngừng gửi traffic mới theo cơ chế hệ thống.
- EndpointSlice có thể mang trạng thái terminating và `ready=false` trong giai đoạn kết thúc.
- `preStop` chạy trước khi tín hiệu TERM được gửi tới container theo trình tự kubelet.
- `terminationGracePeriodSeconds` áp dụng cho **toàn bộ quá trình preStop + shutdown**, mặc định Kubernetes là 30 giây nếu không cấu hình.
- Khi hết grace, container có thể bị kill; socket còn mở bị mất.

Ví dụ khung Pod spec:

```yaml
spec:
  terminationGracePeriodSeconds: 120
  containers:
    - name: tomcat
      image: registry.example.test/chat/tomcat:release-id
      ports:
        - containerPort: 8080
      readinessProbe:
        httpGet:
          path: /health/ready
          port: 8080
        periodSeconds: 5
      lifecycle:
        preStop:
          httpGet:
            path: /internal/drain
            port: 8080
```

Đây chỉ là **mô hình**, không phải cấu hình có thể dùng ngay. Endpoint `/internal/drain` phải tồn tại, xác thực/giới hạn nội bộ và **bắt đầu** drain trong lúc tiến trình còn sống; cần bảo đảm preStop hook/response không làm Kubernetes gửi TERM trước khi đã đủ thời gian dừng nhận traffic. Timeout và lịch drain phải được thử với ingress/service thực tế.

### 11.6. Tomcat parallel deployment không chuyển socket sống

Tomcat có parallel deployment bằng WAR versioned như `chat##001.war` và `chat##002.war`, giúp nhiều phiên bản cùng tồn tại và định tuyến request theo HTTP session khi thích hợp.

Nhưng socket WebSocket đã được tạo trong Context `001` vẫn gắn với Context/JVM đó, **không tự di chuyển thành Session của `002`**. Khi undeploy bản cũ, cần đóng hoặc để kết nối cũ kết thúc theo chính sách. Không suy luận từ HTTP session stickiness rằng WebSocket sẽ được migrate sang version mới.

## 12. Giới hạn tài nguyên: capacity không chỉ là RPS

### 12.1. Kết nối idle vẫn tốn tài nguyên

Một kết nối WebSocket đang mở có thể tiêu thụ:

- File descriptor/socket handle.
- Bộ nhớ cho connection state, WebSocket Session, buffers và TLS state.
- Pool/đối tượng ứng dụng cho subscription, user metadata.
- Queue message đang chờ gửi.
- Bộ đếm, timer, heartbeat/timeout checks.
- Tài nguyên ở proxy, LB và hệ điều hành.

NIO giúp xử lý nhiều kết nối không cần một Java thread riêng ngồi chờ cho **mỗi socket idle**, nhưng message processing và I/O vẫn cần CPU/thread pool. Không dùng `maxThreads` làm số lượng tối đa kết nối WebSocket có thể phục vụ.

### 12.2. Connector và OS limits

Khi tính công suất, cần kiểm tra:

| Giới hạn | Ảnh hưởng |
|---|---|
| Tomcat Connector `maxConnections` và cách xử lý upgraded connections theo phiên bản | Số lượng kết nối đồng thời |
| `maxThreads` và executor | Khả năng xử lý handshake, callback và HTTP requests |
| OS open-file limit / socket handles | Khả năng mở kết nối |
| Proxy/LB connection cap | Giới hạn phía trước Tomcat |
| Heap và direct memory | Session, queue, buffer và network I/O |
| TLS handshake CPU | Reconnect storms |
| Broker throughput | Cross-node event fan-out |
| Per-user/per-room limits | Bảo vệ ứng dụng khỏi abuse |
| Network egress bandwidth | Gửi nhiều message/broadcast |

Không suy luận mọi Connection limit trong cấu hình Connector đều bao phủ WebSocket giống HTTP keep-alive ở tất cả bản Tomcat. Hãy đo bằng load test trên đúng Tomcat/JDK/Connector và xem tài liệu version cụ thể.

### 12.3. Khả năng chịu tải cần đo theo số kết nối đồng thời

Một workload benchmark phải mô phỏng:

1. Số open connections mục tiêu.
2. Tốc độ mở kết nối mỗi giây.
3. Tỷ lệ client gửi/nhận message.
4. Kích thước và phân phối message.
5. Tỷ lệ broadcast fan-out.
6. Tỷ lệ reconnect sau node failure.
7. Tốc độ slow consumers và network throttling.
8. Giới hạn thời gian sống/heartbeat.

Một node chịu được 10.000 socket idle **không nhất thiết** chịu được 10.000 socket đồng thời gửi JSON lớn hoặc nhận broadcast liên tục.

### 12.4. Bảo vệ slow consumers

Giả sử một client đọc chậm, trong khi room phát 1.000 events/giây. Nếu server enqueue vô hạn cho client đó, bộ nhớ sẽ tăng cho đến khi OOM.

Các chiến lược:

- Đặt giới hạn outstanding messages/bytes theo Session.
- Theo dõi send latency và queue depth.
- Coalesce/snapshot một số loại state update nếu phù hợp.
- Drop non-critical ephemeral events theo policy có mô tả rõ.
- Đóng client quá chậm và để client reconnect/resume.
- Tách durable events khỏi “typing indicators” không cần replay.
- Dùng `AsyncRemote` với send callbacks và giới hạn concurrency.

Không tự ý drop thông điệp tài chính hoặc nghiệp vụ quan trọng mà không có hợp đồng retry/replay.

### 12.5. Giới hạn message size và buffer

Tomcat WebSocket How-To ghi nhận khi ứng dụng không có partial handler và cần buffer toàn bộ text/binary message, mặc định buffer cho mỗi loại là **8.192 bytes**; có các servlet context init parameters:

```text
org.apache.tomcat.websocket.textBufferSize
org.apache.tomcat.websocket.binaryBufferSize
```

Có thể cấu hình theo nhu cầu thực nhưng tăng buffer lên quá lớn cho mọi session sẽ tăng memory pressure. Với payload lớn, cân nhắc streaming/partial handler, giới hạn kích thước ở app và chuyển file upload sang HTTP/object storage thay vì đẩy file lớn qua WS không có kiểm soát.

## 13. Security trong handshake và connection dài

### 13.1. Authentication ngay lúc Upgrade

WebSocket handshake là HTTP request nên cần thực thi authn/authz đúng cách trước hoặc khi endpoint được tạo:

- Cookie HttpSession nếu thiết kế dựa trên session.
- Token qua cơ chế được framework/gateway hỗ trợ và bảo vệ.
- mTLS/client identity nếu hệ thống yêu cầu.
- Kiểm tra Origin cho browser connections.
- Validate room/topic access sau khi nhận subscription message.

Khi quyền user bị thu hồi sau handshake, connection vẫn có thể tồn tại. Cần policy kiểm tra lại permission, đóng kết nối bị vô hiệu hóa hoặc giới hạn thời gian sống, không mặc nhiên coi một lần xác thực cho phép mọi action mãi mãi.

### 13.2. Kiểm tra Origin để giảm Cross-Site WebSocket Hijacking

Browser gửi `Origin` khi mở WebSocket từ trang web. Nếu server dựa trên cookie và chấp nhận mọi origin, một website ngoài có thể lợi dụng browser của user đang đăng nhập để mở socket nếu chính sách cookie/auth cho phép.

Cần:

- Allowlist những origin được phép.
- Bảo vệ credential cookies bằng Secure, HttpOnly, SameSite theo thiết kế.
- Kiểm tra authentication và authorization tại server.
- Không dùng CORS HTTP thông thường làm bảo vệ duy nhất cho WebSocket.
- Không coi Origin là yếu tố xác thực mạnh: non-browser client có thể giả Origin.

Với Jakarta WebSocket, có thể dùng `ServerEndpointConfig.Configurator.checkOrigin(String originHeaderValue)` hoặc cơ chế bảo vệ tương đương tại handshake.

### 13.3. Không đặt token nhạy cảm vào URL nếu có thể

Ví dụ không nên sử dụng theo mặc định:

```text
wss://chat.example.test/ws?access_token=eyJ...
```

Query string có thể xuất hiện trong access log, metrics, reverse proxy, tracing hoặc ticket. Browser WebSocket constructor không cho tùy ý gắn `Authorization` header giống `fetch`, vì vậy phương án xác thực phải được thiết kế có chủ đích: secure cookie, short-lived one-time ticket từ một HTTPS endpoint, hoặc framework hỗ trợ giao thức thích hợp.

Không dùng `Sec-WebSocket-Protocol` để nhét bearer token nếu chưa có thiết kế protocol và kiểm soát rò rỉ rõ ràng.

### 13.4. Authorization theo từng message

Một client đã đăng nhập có thể vẫn gửi:

```json
{"type":"subscribe","roomId":"finance-secret"}
```

Server phải kiểm tra user có quyền vào `finance-secret`, không chỉ vì WebSocket handshake thành công. Tương tự khi user bị thu hồi role/tenant, phải xác định liệu subscription hiện hữu có bị đóng hoặc từ chối message mới.

### 13.5. Rate limiting và dữ liệu đầu vào

Các giới hạn cần có:

- Handshakes per IP/user.
- Concurrent connections per user/device.
- Message rate per connection/tenant.
- Payload size và nesting của JSON.
- Subscription count và fan-out per room.
- Send queue bytes và broker publish rate.
- Lỗi parse/authz để tránh lộ thông tin nội bộ.

Không log raw token, JSESSIONID hoặc message riêng tư khi kiểm thử tải.

## 14. Quan sát hệ thống WebSocket trên nhiều node

### 14.1. Những metric cốt lõi

| Metric | Ý nghĩa |
|---|---|
| `websocket_connections_active` | Sockets đang mở theo node/release |
| `websocket_connections_opened_total` | Số lần handshake thành công |
| `websocket_connections_closed_total{code}` | Số close events theo code |
| `websocket_connection_age_seconds` | Tuổi connection; giúp phát hiện node cũ không drain |
| `websocket_handshake_failures_total` | 400/401/403/429/5xx khi Upgrade |
| `websocket_messages_in_total/out_total` | Message throughput |
| `websocket_send_queue_bytes` | Backpressure |
| `websocket_send_failures_total` | Lỗi gửi bất đồng bộ |
| `websocket_reconnections_total` | Biến động mạng/deployment |
| `websocket_resume_gap_total` | Không thể replay vì cursor quá cũ |
| `broker_lag_seconds` | Độ trễ phân phối qua node |
| `draining_connections_remaining` | Tiến độ drain |

Đây là **tên metric gợi ý do ứng dụng định nghĩa**, không phải toàn bộ metric mà Tomcat tự sinh. Với mỗi metric, cần xác định nhãn giới hạn cardinality như node, release, endpoint và close-code. Không đặt raw user ID/session ID/IP vào label cho mọi kết nối.

### 14.2. Đếm active connections không đồng nghĩa active users

Một user có thể có ba tab, năm thiết bị hoặc connection từ nhiều endpoint. Vì vậy:

```text
Active sockets != Online unique users != Authenticated sessions
```

Nếu dashboard hiện 15.000 WebSocket connections, không thể kết luận có 15.000 người dùng. Cần metric riêng cho distinct users nếu được phép thu thập và dùng thuật toán aggregation đáp ứng yêu cầu privacy.

### 14.3. Access log HTTP không thấy toàn bộ message

HTTP access log thường quan sát handshake và metadata kết nối; nó không tự ghi từng WebSocket frame thành một dòng HTTP request mới. Vì vậy muốn thấy message rate, send errors hay subscriptions, ứng dụng cần telemetry từ endpoint/broker.

Access log có thể cho biết status `101`, thời gian kết nối theo cách log thực thi; không tự suy ra số lượng message WebSocket.

### 14.4. Correlation/connection ID

Nên gắn:

```text
requestId           ID của HTTP handshake (không nhạy cảm)
connectionId        ID ngẫu nhiên do ứng dụng tạo
nodeId              Tomcat instance đang sở hữu socket
releaseId           Artifact/version đang chạy
userRef             Định danh pseudonym hóa nếu policy cho phép
roomCount           Số subscriptions
lastEventId         Cursor nghiệp vụ (không chứa secret)
closeCode           Mã đóng hoặc loại lỗi
```

Không lấy raw WebSocket session ID hoặc auth token làm tracing ID public, và không dùng event payload riêng tư làm metric label.

## 15. Health check và readiness không nên dựa vào WebSocket

### 15.1. Liveness và readiness khác nhau

- **Liveness:** tiến trình còn đủ khỏe để tiếp tục chạy; nếu fail có thể restart container.
- **Readiness:** node có nên nhận **connection/handshake mới** hay không.
- **Connection draining:** node đang từ chối handshake mới nhưng tiếp tục xử lý/đóng socket hiện hữu theo kế hoạch.

Readiness cho WebSocket nên phản ánh cả broker, capacity và trạng thái drain theo mức độ phụ thuộc thực tế. Không chỉ nhìn HTTP 200 từ trang ROOT của Tomcat.

### 15.2. Health check bằng HTTP endpoint riêng

Ví dụ:

```text
GET /health/live     -> 200 khi Tomcat/app còn sống
GET /health/ready    -> 200 khi nhận được handshake mới
GET /health/ready    -> 503 khi đang draining
```

Không để LB tạo một WebSocket connection thật mỗi lần probe vì sẽ tốn resource và làm sai số liệu sockets. Một số LB có WebSocket-aware health check; nếu dùng, phải xác định chi phí và cách đóng test connection.

### 15.3. Tránh đồng bộ cứng health vào mọi dependency

Nếu broker tạm lỗi nhưng ứng dụng có khả năng buffer có giới hạn hoặc trả một trạng thái suy giảm có chủ đích, readiness policy phải dựa trên SLO thực tế. Không thiết kế health fail khiến tất cả node cùng bị LB rút khỏi pool khi một shared dependency lỗi, trừ khi đó là cách ứng dụng cần từ chối hoàn toàn.

## 16. Kiểm thử cân bằng tải trong staging

### 16.1. Chuẩn bị mô hình

Dùng hai Tomcat instances:

```text
Tomcat A: 10.24.0.11:8080
Tomcat B: 10.24.0.12:8080
Nginx:   chat.example.test:443
```

Mỗi node trả `nodeId` và `releaseId` ở thông điệp welcome **chỉ trong staging hoặc dưới endpoint chẩn đoán đã bảo vệ**. Bảo đảm bộ đếm connections từ hai node được thu thập riêng.

### 16.2. Test HTTP Upgrade

Có thể dùng `curl` chỉ để kiểm tra HTTP/1.1 handshake, không phải để thay thế một WebSocket client thực sự:

```bash
curl --http1.1 --max-time 5 --include \
  -H "Connection: Upgrade" \
  -H "Upgrade: websocket" \
  -H "Sec-WebSocket-Version: 13" \
  -H "Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==" \
  -H "Origin: https://chat.example.test" \
  "https://chat.example.test/chat/ws"
```

Kỳ vọng với endpoint cho phép và có credential phù hợp: `101 Switching Protocols` và header `Sec-WebSocket-Accept`. Khi đã upgrade, `curl` trong lệnh này có thể dừng do timeout sau vài giây; đó không tự là bằng chứng handshake thất bại.

Một client dùng WebSocket protocol đầy đủ (browser hoặc CLI tool được phê duyệt) cần được dùng để thử frame, heartbeat và close handshake.

### 16.3. Test phân phối connection mới

Mở nhiều kết nối mới từ nhiều client và kiểm tra node ID. Kỳ vọng có phân phối hợp lý theo thuật toán, nhưng **không cần giả định round-robin cho mọi thứ** nếu dùng `least_conn`, sticky cookie hoặc các node có capacity khác nhau.

Sau khi connection ở node A, gửi nhiều message trên connection đó; nó phải giữ cùng node A.

### 16.4. Test mất node và reconnect

1. Mở connection vào Tomcat A.
2. Ghi nhận last processed event.
3. Trong staging, cho A down hoặc chủ động drain có kiểm soát.
4. Quan sát client nhận `onclose`/timeout.
5. Kiểm tra reconnect đi tới node B.
6. Re-authenticate/re-subscribe.
7. Kiểm tra các event bỏ lỡ được replay hoặc UI được đồng bộ lại.
8. Kiểm tra không có tác vụ ghi trùng do retry.

Nếu client chỉ tự reconnect nhưng mất room membership hoặc message, thiết kế vẫn chưa đạt yêu cầu high availability.

### 16.5. Test heartbeat và idle timeouts

- Không gửi dữ liệu trong khoảng thấp hơn timeout.
- Chờ vượt timeout thấp nhất để quan sát proxy close.
- Bật heartbeat theo chu kỳ và kiểm tra connection giữ được.
- Mô phỏng browser sleep/network interruption.
- Ghi close code, reason và thời gian phát hiện.
- Kiểm tra reconnect không tạo nhiều sockets song song.

Không thay đổi hàng loạt timeout production chỉ để pass một thử nghiệm staging.

### 16.6. Test rolling và draining

- Tắt readiness node A.
- Bảo đảm không có handshake mới vào A.
- Các sockets cũ vẫn chạy tới thời hạn drain.
- Server gửi tín hiệu/Close frame có chủ đích khi đến deadline.
- Client reconnect với jitter, sang B hoặc node mới.
- Kiểm tra replay/dedup và không phát sinh 5xx kéo dài.
- Deploy release mới, health rồi đưa A trở lại.

## 17. Một kịch bản production minh họa

### 17.1. Bối cảnh

Dịch vụ hỗ trợ khách hàng:

- 3 Tomcat instances chạy cùng WAR `chat.war`.
- Nginx phân phối WebSocket connections.
- JWT/session identity được kiểm chứng tại handshake.
- Room membership có dữ liệu durable và local subscriptions tại mỗi node.
- Event được lưu theo room với sequence.
- Broker phân phối events tới các node đang có subscribers.

### 17.2. Đường đi của một message

```mermaid
sequenceDiagram
    participant A as Browser A
    participant LB as Nginx LB
    participant T1 as Tomcat 1
    participant Store as Event store
    participant Bus as Broker
    participant T2 as Tomcat 2
    participant B as Browser B

    A->>LB: WSS handshake
    LB->>T1: HTTP/1.1 Upgrade
    T1-->>A: 101 Switching Protocols
    A->>T1: Message to room-42
    T1->>T1: Validate identity and room permission
    T1->>Store: Persist eventId 105
    Store-->>T1: Committed
    T1->>Bus: Publish event 105
    Bus->>T1: Event 105
    Bus->>T2: Event 105
    T2->>B: Send event 105 on local socket
    B-->>T2: Application ack or checkpoint
```

Đây là một flow ví dụ. Hệ thống thực cần thiết kế transaction giữa event store và broker (ví dụ outbox), duplicate handling và fan-out có kiểm soát; không tự động đạt exactly-once vì thứ tự trong sơ đồ.

### 17.3. Khi Tomcat 1 mất

1. Socket A bị ngắt; Nginx không thể chuyển socket đó sang Tomcat 2.
2. Browser A reconnect với backoff.
3. Nginx có thể chọn Tomcat 3.
4. Tomcat 3 xác thực lại và re-subscribe room-42.
5. A gửi checkpoint `eventId=104`.
6. Server replay event 105 từ durable store.
7. A deduplicate nếu trước đó đã xử lý một phần event 105.

Không yêu cầu Tomcat 1 phải còn sống để cung cấp event đã được lưu bền vững.

### 17.4. Khi deploy bản mới

Đưa Tomcat 1 vào draining, không nhận upgrade mới, đóng connection với reason phù hợp. Client reconnect tới các node khác và resume theo event ID. Sau khi drain xong hoặc đến deadline, stop/redeploy A rồi đưa lại vào LB.

Bản mới phải tương thích event/message schema với bản cũ trong giai đoạn rolling; không thay payload format phá vỡ client cũ khi nhiều release đồng thời tồn tại.

## 18. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Browser báo handshake failed | Proxy không chuyển `Upgrade`/`Connection` | Kiểm tra HTTP/1.1 và response 101 |
| HTTP GET trả 200 thay vì 101 | Request không vào endpoint WS hoặc upgrade header bị bỏ | Kiểm tra mapping, proxy config |
| Trình duyệt mất kết nối mỗi 60 giây | Nginx `proxy_read_timeout` mặc định hoặc hop khác idle | Xác định hop, dùng heartbeat và timeout phù hợp |
| Chỉ một node có user trong room | Registry `Session` ở RAM node | Thêm pub/sub backplane hoặc shared routing |
| Dùng sticky nhưng node chết vẫn mất state | Sticky chỉ chọn node cho connection mới | Reconnect và durable replay |
| Login HTTP OK nhưng WS 401/403 | Credential/cookie/Origin/authorization handshake | Kiểm tra auth config và proxy headers |
| WS kết nối nhưng subscribe room bị từ chối | Quyền theo room thiếu | Kiểm tra object-level authz |
| Khi deploy, mọi socket rớt ngay | Stop process trước drain | Readiness, drain deadline, close code |
| Reconnect cùng lúc khiến CPU tăng vọt | Không backoff/jitter | Exponential backoff và rate limit |
| Tin nhắn trùng sau reconnect | Retry/replay không idempotent | Event ID, dedup và checkpoint |
| Tin nhắn mất giữa hai node | Dùng competing queue hoặc pub/sub không durable | Chọn topology broadcast và event retention |
| Presence báo user online mãi | Node chết không chạy `@OnClose` | TTL lease và reconciliation |
| Memory tăng theo lượng client đọc chậm | Không giới hạn async send queue | Backpressure và per-client quota |
| Một node quá tải, node khác rảnh | Kết nối lâu + sticky hash | Đo active sockets, điều chỉnh LB và drain |
| Tomcat có ít thread nhưng nhiều sockets | NIO hỗ trợ idle connections | Capacity test theo socket, memory, FD, CPU |
| Client nhận `1006` | Socket đóng bất thường, không nhận Close frame | Điều tra network/process; không gửi 1006 trên wire |
| App thấy IP proxy thay vì client | RemoteIpValve/trust chain chưa đúng | Kiểm tra ingress sanitize và RemoteIpValve |
| Broker healthy nhưng WS không gửi | Node-local fan-out/queue/send errors | Kiểm tra subscription và async callbacks |
| Client mất phiên khi browser sleep | Idle timeout/NAT/mobile policy | Heartbeat và resume sau reconnect |

## 19. Checklist production

### Proxy và network

- [ ] LB/proxy hỗ trợ HTTP/1.1 Upgrade đúng trên đường WebSocket.
- [ ] `Upgrade` và `Connection` được chuyển tiếp theo cấu hình hop-by-hop.
- [ ] TLS/WSS và trust boundary của từng hop được xác định.
- [ ] Backend Connector không mở cho Internet ngoài ý muốn.
- [ ] Proxy read/send timeout đáp ứng heartbeat và yêu cầu ứng dụng.
- [ ] Không nhầm HTTP request affinity với WebSocket connection lifetime.
- [ ] Có phương án khi CDN/ingress đổi node hoặc idle policy.

### Ứng dụng Tomcat

- [ ] Endpoint có authn/authz đúng ở handshake và từng subscription/action.
- [ ] Kiểm tra Origin, cookie và token theo threat model.
- [ ] WebSocket `Session` được quản lý như state cục bộ, không giả định replicated.
- [ ] `@OnOpen`, `@OnClose`, `@OnError` cleanup registry đúng.
- [ ] Có giới hạn message size, concurrent connections và rate.
- [ ] Có backpressure cho client chậm.
- [ ] Heartbeat/idle timeout phù hợp mọi hop.
- [ ] Không giữ JDBC transaction hoặc thread lâu chỉ vì socket mở.
- [ ] Không dùng raw message/PII/token làm metric label.

### State và khả năng phục hồi

- [ ] Room/subscription có chiến lược khôi phục sau node failure.
- [ ] Broadcast liên node dùng đúng pub/sub hoặc backplane.
- [ ] Durable events và replay được định nghĩa nếu nghiệp vụ yêu cầu.
- [ ] Client có checkpoint/event ID, dedup và retry policy.
- [ ] Business commands có idempotency để không xử lý trùng.
- [ ] Presence có TTL/lease khi node chết đột ngột.
- [ ] Reconnect có backoff, jitter và trần hợp lý.
- [ ] JWT/session hết hạn được xử lý lại trên connection mới.

### Triển khai và giám sát

- [ ] Readiness ngăn handshake mới khi draining.
- [ ] Drain không dựa vào việc LB tự di chuyển socket.
- [ ] Server đóng socket với close code hợp lệ, có deadline hữu hạn.
- [ ] Client xử lý `1001` và abnormal close đúng.
- [ ] Pod preStop và grace tính đủ cho shutdown khi dùng Kubernetes.
- [ ] Có metric per-node: active connections, connection age, reconnects, send queue.
- [ ] Có cảnh báo handshake error, idle disconnect và broker lag.
- [ ] Đã load test số connections, message throughput và reconnect storm.
- [ ] Đã thử rolling upgrade, node kill và replay trong staging.

## 20. Những điểm cần nhớ

- WebSocket là **kết nối dài**: sau HTTP 101, frame tiếp tục trên backend đã chọn.
- LB **không** tự chuyển socket đang mở sang node khác; node fail cần reconnect.
- Sticky session có thể ảnh hưởng **kết nối mới**, nhưng không phải lý do mỗi frame giữ nguyên backend.
- `jakarta.websocket.Session` và local session registry nằm trong JVM; không tự replicate cross-node.
- Tomcat HTTP session replication **không** chuyển TCP socket hoặc toàn bộ WebSocket live state.
- Broadcast đến user trên nhiều node cần pub/sub/backplane hoặc kiến trúc message routing thích hợp.
- Nếu cần không mất thông điệp, phải có durable event store, sequence/checkpoint, replay và dedup.
- Nginx cần chuyển tiếp đúng hop-by-hop Upgrade headers, và timeout idle phải tương thích heartbeat.
- `Session.setMaxIdleTimeout` cùng Tomcat read/write idle properties phải được dùng có chủ đích; không tăng vô hạn.
- Browser WebSocket API không gửi protocol Ping frame trực tiếp; application-level heartbeat là giải pháp khác.
- Connection draining: ngừng handshake mới → thông báo/close hợp lệ → reconnect/resume → stop node.
- Close code `1001` có thể báo server going away; `1006` không được gửi trong Close frame.
- Capacity planning cần số connection, FD, memory, message rate, broker lag và slow consumers, không chỉ RPS.
- Authentication/authorization phải kiểm tra ở handshake **và** action; Origin không phải auth.
- Đo hiệu quả bằng fault injection, load test và observability per-node/release, không chỉ kiểm tra HTTP 200.

## Tài liệu tham chiếu chính thức

Nội dung được đối chiếu với **Apache Tomcat 11.0.29 (09/11/2026)**, Jakarta WebSocket API, RFC 6455, Nginx và tài liệu Kubernetes, truy cập **28/11/2026**. Nếu vận hành Tomcat 9/10, nhánh Jakarta/Java EE khác hoặc LB của nhà cung cấp riêng, phải kiểm tra API, thuộc tính cấu hình và timeout tương ứng.

- [Apache Tomcat 11 — WebSocket How-To](https://tomcat.apache.org/tomcat-11.0-doc/web-socket-howto.html)
- [Apache Tomcat 11 — HTTP Connector](https://tomcat.apache.org/tomcat-11.0-doc/config/http.html)
- [Apache Tomcat 11 — Tomcat Clustering/Session Replication](https://tomcat.apache.org/tomcat-11.0-doc/cluster-howto.html)
- [Apache Tomcat 11 — Load Balancer How-To](https://tomcat.apache.org/tomcat-11.0-doc/balancer-howto.html)
- [Apache Tomcat 11 — Proxy Support](https://tomcat.apache.org/tomcat-11.0-doc/proxy-howto.html)
- [Jakarta WebSocket — Session API](https://jakarta.ee/specifications/websocket/2.2/apidocs/client/jakarta/websocket/Session.html)
- [Jakarta WebSocket — OnOpen/OnClose specification](https://jakarta.ee/specifications/websocket/2.2/jakarta-websocket-spec-2.2.html)
- [RFC 6455 — The WebSocket Protocol](https://www.rfc-editor.org/rfc/rfc6455.html)
- [NGINX — WebSocket Proxying](https://nginx.org/en/docs/http/websocket.html)
- [NGINX — proxy_read_timeout](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_read_timeout)
- [Kubernetes — Pod Termination](https://kubernetes.io/docs/concepts/workloads/pods/pod-termination/)
- [Kubernetes — Container Lifecycle Hooks](https://kubernetes.io/docs/concepts/containers/container-lifecycle-hooks/)
- [OWASP — WebSocket Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/WebSocket_Security_Cheat_Sheet.html)
