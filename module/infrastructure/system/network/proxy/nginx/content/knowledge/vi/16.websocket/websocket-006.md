# Ping, pong, heartbeat và trách nhiệm của ứng dụng

## 1. Vì sao WebSocket cần heartbeat?

WebSocket được dùng cho chat, thông báo thời gian thực, dashboard và ứng dụng cần trao đổi hai chiều liên tục. Sau HTTP Upgrade handshake, client và server giữ một kết nối lâu dài để trao đổi message mà không tạo HTTP request mới cho mỗi lần gửi.

Một kết nối TCP có thể vẫn ở trạng thái ESTABLISHED dù ứng dụng phía bên kia đã treo, thiết bị chuyển mạng, NAT/firewall loại bỏ trạng thái idle hoặc backend không còn xử lý message. Nếu không có cơ chế phát hiện, hệ thống có thể giữ một phiên tưởng như đang hoạt động trong thời gian dài.

~~~text
Browser / mobile client
       │
       │ WebSocket handshake: HTTP 101
       ▼
Nginx reverse proxy
       │
       │ WebSocket tunnel
       ▼
Application server
       │
       ├── Ping / Pong ở tầng WebSocket
       └── Heartbeat message ở tầng ứng dụng
~~~

Cần tách ba câu hỏi:

1. **Kết nối mạng còn tồn tại không?** TCP và các tầng mạng có còn giữ đường truyền không?
2. **Peer còn phản hồi giao thức không?** WebSocket Ping có nhận được Pong tương ứng không?
3. **Ứng dụng còn xử lý nghiệp vụ không?** Server có nhận, xác thực và xử lý heartbeat/message ở tầng ứng dụng không?

Pong có thể chứng minh peer ở đầu kia còn phản hồi WebSocket control frame, nhưng không tự chứng minh database, queue hoặc nghiệp vụ phía server đang khỏe. Ngược lại, application heartbeat có thể kiểm tra sâu hơn nhưng phải được thiết kế và xác thực đúng.

Bài thuộc chương **WebSocket** của mô-đun **NETWORK_PROXY_NGINX**, gắn với thực hành Nginx làm web server và reverse proxy qua virtual host, `location`, `upstream`, cân bằng tải và TLS/HTTPS; đồng thời liên hệ timeout, keepalive, logging, rate limit, kiểm soát truy cập và chẩn đoán lỗi trước backend.

**Mục tiêu học tập:**

- Giải thích WebSocket Ping/Pong control frame theo RFC 6455.
- Phân biệt control-frame heartbeat với message heartbeat do ứng dụng định nghĩa.
- Hiểu giới hạn của WebSocket API trong trình duyệt và vai trò của thư viện phía server/client.
- Cấu hình Nginx Upgrade tunnel và đặt `proxy_read_timeout` theo chu kỳ heartbeat.
- Chọn phía gửi Ping, chu kỳ, thời gian chờ Pong và ngưỡng phát hiện kết nối chết.
- Thiết kế reconnect với backoff/jitter, đồng bộ lại trạng thái và xử lý phiên bị ngắt.
- Theo dõi heartbeat bằng log/metric và kiểm thử lỗi mạng, backend treo, timeout và rolling deployment.

## 2. WebSocket là kết nối hai chiều sau HTTP Upgrade

### 2.1. Handshake chuyển từ HTTP sang WebSocket

Với WebSocket qua HTTP/1.1, client khởi tạo handshake bằng request có các header Upgrade:

~~~http
GET /ws/notifications HTTP/1.1
Host: app.example.test
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==
Sec-WebSocket-Version: 13
~~~

Server chấp nhận sẽ trả response:

~~~http
HTTP/1.1 101 Switching Protocols
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Accept: ...
~~~

Sau response `101 Switching Protocols`, kết nối chuyển sang trao đổi WebSocket frame. Đây không còn là chuỗi HTTP request/response thông thường; hai phía có thể gửi frame bất kỳ lúc nào trong phiên.

Nginx reverse proxy cần chuyển tiếp header Upgrade phù hợp. Khi upstream trả `101`, Nginx có thể chuyển sang chế độ tunnel hai chiều để chuyển dữ liệu giữa client và backend.

### 2.2. Message và frame

Một **message** có thể gồm một frame hoặc nhiều frame nếu dữ liệu được phân mảnh. WebSocket còn có control frame để điều khiển kết nối:

- **Ping**: control frame dùng để kiểm tra peer hoặc yêu cầu phản hồi.
- **Pong**: control frame phản hồi Ping hoặc có thể được gửi không gắn với một Ping trước đó.
- **Close**: control frame dùng để bắt đầu/hoàn tất quy trình đóng kết nối.

Control frame có quy tắc riêng: không được phân mảnh, phải có bit FIN được đặt và payload không vượt quá 125 byte. Control frame có thể xuất hiện xen giữa các fragment của một message dữ liệu.

Ping/Pong không phải JSON message thông thường, không phải HTTP header và không phải request mới.

## 3. Ping và Pong ở tầng giao thức WebSocket

### 3.1. Ping frame

Theo WebSocket protocol (RFC 6455), Ping có opcode `0x9`. Một endpoint có thể gửi Ping sau khi kết nối WebSocket đã được thiết lập.

Mục đích thường gặp:

- Kiểm tra peer còn phản hồi trên kết nối hiện tại.
- Giữ hoạt động định kỳ trên đường truyền có idle timeout.
- Đo round-trip time nếu ứng dụng đo thời điểm gửi Ping và nhận Pong.
- Phát hiện kết nối đã mất nhưng hệ điều hành chưa thông báo rõ.

Payload Ping có thể chứa dữ liệu tùy chọn, tối đa 125 byte. Ứng dụng có thể đặt nonce hoặc timestamp để ghép Pong với Ping đã gửi; payload không phải thông tin xác thực và không nên chứa secret.

### 3.2. Pong frame

Khi nhận Ping, endpoint phải phản hồi bằng Pong theo quy tắc giao thức; payload của Pong phản hồi phải giống payload Ping tương ứng.

~~~text
Client                                 Server
   │                                      │
   │              Ping(payload=P)         │
   ├─────────────────────────────────────>│
   │                                      │
   │              Pong(payload=P)         │
   │<─────────────────────────────────────┤
   │                                      │
   │       Peer đã phản hồi control frame │
~~~

Pong cũng có thể được gửi không phải để trả lời một Ping trước đó. Khi đo heartbeat, ứng dụng cần ghép đúng Pong với Ping đang chờ, thay vì coi bất kỳ frame Pong nào cũng xác nhận mọi probe.

Peer có thể gửi Ping liên tiếp; endpoint cần giới hạn tần suất và tài nguyên để tránh bị lạm dụng bởi control-frame flood.

### 3.3. Ping/Pong không phải xác nhận nghiệp vụ

Giả sử server gửi Ping và nhận Pong trong 30 ms. Điều đó cho biết peer ở đầu kia đã phản hồi control frame qua đường truyền WebSocket. Nó **không chứng minh**:

- Người dùng còn nhìn thấy màn hình hoặc đang tương tác.
- JavaScript event handler vẫn xử lý được message.
- Server đã lưu thành công dữ liệu trước đó.
- Database hoặc message broker đang khỏe.
- Một lệnh chat/thanh toán trước đó đã được commit.

Nếu cần xác nhận ứng dụng đã xử lý một tác vụ, hãy dùng message/ack ở tầng ứng dụng với operation ID và trạng thái rõ ràng.

## 4. Heartbeat ở tầng ứng dụng khác Ping/Pong control frame

### 4.1. Application heartbeat là message dữ liệu

Ứng dụng có thể định nghĩa một message JSON:

~~~json
{"type":"heartbeat","id":"hb-1042","sentAt":"2026-12-06T10:15:00Z"}
~~~

Server phản hồi:

~~~json
{"type":"heartbeat_ack","id":"hb-1042","serverTime":"2026-12-06T10:15:00Z"}
~~~

Đây là **WebSocket data message**, thường ở dạng text hoặc binary. Nội dung, schema, phiên bản, timeout và ý nghĩa do ứng dụng tự quy định.

Ưu điểm:

- Có thể kiểm tra server application handler đã nhận và xử lý message.
- Có thể mang sequence number, session ID hoặc trạng thái đồng bộ.
- Có thể kiểm tra dependency/logic ở mức có kiểm soát.
- Hoạt động được với JavaScript browser API, vốn không cung cấp API gửi control Ping trực tiếp.

Đổi lại, heartbeat message tiêu thụ tài nguyên ứng dụng, cần parse/validate và có thể bị xử lý chậm nếu event loop hoặc worker bận. Nó cũng cần rate limit và payload nhỏ.

### 4.2. So sánh hai cơ chế

| Thuộc tính | WebSocket Ping/Pong | Application heartbeat |
|---|---|---|
| Loại frame | Control frame | Data frame (text/binary) |
| Định nghĩa | RFC 6455 | Hợp đồng riêng của ứng dụng |
| Payload | Tối đa 125 byte | Schema do ứng dụng quy định |
| Ai xử lý | WebSocket protocol stack/library | Application handler |
| Trình duyệt JavaScript | Không có API chuẩn để gửi/quan sát control Ping/Pong; browser tự phản hồi Ping | Có thể gửi/nhận qua send() và message event |
| Kiểm tra application handler | Không | Có thể, nếu ack phát sau khi handler xử lý |
| Đo RTT | Có, nếu library cung cấp sự kiện Pong | Có, qua ID/timestamp message |
| Nginx có tự sinh? | Không | Không |
| Rủi ro | Probe quá dày, hiểu nhầm Pong | Tăng tải handler, schema/version và abuse |

Hai cơ chế có thể được dùng cùng nhau. Server có thể gửi control Ping định kỳ để xác nhận peer còn phản hồi, trong khi application heartbeat thưa hơn để kiểm tra session và trạng thái nghiệp vụ.

### 4.3. Phân biệt tên gọi trong tài liệu vận hành

- **Protocol Ping/Pong**: control frame theo RFC 6455.
- **Application ping/ack**: data message do ứng dụng định nghĩa.
- **TCP keepalive**: probe ở tầng TCP do kernel/socket quản lý.
- **Nginx proxy timeout**: giới hạn khoảng chờ đọc/ghi giữa các hoạt động I/O.
- **Business acknowledgement**: xác nhận một thao tác nghiệp vụ đã được xử lý/commit.

Chúng có mục tiêu và điểm quan sát khác nhau; bật một cơ chế không có nghĩa các cơ chế còn lại tự hoạt động.

## 5. Giới hạn của WebSocket API trong trình duyệt

### 5.1. Browser JavaScript không gửi control Ping trực tiếp

Với WebSocket API tiêu chuẩn của browser:

~~~javascript
const ws = new WebSocket("wss://app.example.test/ws");

ws.addEventListener("open", () => {
  console.log("WebSocket connected");
});

ws.addEventListener("message", (event) => {
  console.log("Application message:", event.data);
});
~~~

JavaScript có thể gọi `ws.send(data)` để gửi data message và nhận data message qua sự kiện `message`. API trình duyệt **không cung cấp phương thức chuẩn để JavaScript gửi control Ping hoặc lắng nghe control Pong**.

Khi browser nhận WebSocket Ping từ server, implementation của browser tự xử lý và gửi Pong theo giao thức. JavaScript không nhận sự kiện `ping`/`pong` chuẩn để tự quản lý những control frame này.

Vì vậy:

- Server có thể gửi protocol Ping và quan sát Pong bằng thư viện server.
- Browser thường tự trả lời Pong ở tầng protocol mà không cần JavaScript.
- Nếu JavaScript cần biết application handler còn hoạt động, dùng application heartbeat message.
- Không giả định có phương thức `ws.ping()` hoặc sự kiện `pong` trong WebSocket API browser tiêu chuẩn.

Một số thư viện client ngoài browser (Node.js, Java, Go, Python...) có API Ping/Pong riêng. Cần kiểm tra tài liệu thư viện và phân biệt nó với API browser.

### 5.2. Application heartbeat từ browser

Một cách đơn giản là browser gửi message heartbeat và server trả acknowledgement:

~~~javascript
const ws = new WebSocket("wss://app.example.test/ws");
let heartbeatTimer;
let heartbeatDeadline;
let pendingHeartbeat = null;

function sendApplicationHeartbeat() {
  if (ws.readyState !== WebSocket.OPEN) return;
  if (pendingHeartbeat !== null) return;

  const id = crypto.randomUUID();
  pendingHeartbeat = { id, sentAt: Date.now() };

  ws.send(JSON.stringify({
    type: "heartbeat",
    id,
    sentAt: pendingHeartbeat.sentAt
  }));

  heartbeatDeadline = setTimeout(() => {
    if (pendingHeartbeat && pendingHeartbeat.id === id) {
      ws.close();
    }
  }, 10000);
}

ws.addEventListener("open", () => {
  heartbeatTimer = setInterval(sendApplicationHeartbeat, 30000);
});

ws.addEventListener("message", (event) => {
  let message;
  try {
    message = JSON.parse(event.data);
  } catch {
    return;
  }

  if (message.type === "heartbeat_ack" &&
      pendingHeartbeat &&
      message.id === pendingHeartbeat.id) {
    const rttMs = Date.now() - pendingHeartbeat.sentAt;
    console.log("Application heartbeat RTT:", rttMs);
    clearTimeout(heartbeatDeadline);
    pendingHeartbeat = null;
  }
});

ws.addEventListener("close", () => {
  clearInterval(heartbeatTimer);
  clearTimeout(heartbeatDeadline);
});
~~~

Đây là **mã minh họa**, chưa phải client production hoàn chỉnh. Nó chưa xử lý socket instance cũ, reconnect race, page lifecycle, auth refresh và cleanup khi component unmount. Đồng hồ wall-clock ở ví dụ chỉ để dễ đọc; ứng dụng cần cân nhắc monotonic timer khi đo RTT.

Trong triển khai thực tế, cần:
- Có timeout cho heartbeat đang chờ.
- Không gửi heartbeat mới nếu đã có probe chưa được xác nhận, hoặc quản lý tập ID có giới hạn.
- Xóa timer khi đóng, reconnect hoặc component unmount.
- Xử lý browser sleep/background throttling và không kết luận server chết chỉ từ timer bị trễ.
- Xác thực session và giới hạn tần suất heartbeat ở server.

### 5.3. Server gửi Ping là cách hiệu quả để kiểm tra browser peer

~~~text
Application server
    │ Ping(nonce)
    ▼
Nginx WebSocket tunnel
    │
    ▼
Browser WebSocket implementation
    │ Pong(same payload) tự động
    ▼
Nginx tunnel
    │
    ▼
Application server nhận Pong
~~~

Server có thể dùng heartbeat control frame mà không cần JavaScript xử lý. Điều này giúp nhận biết peer không còn phản hồi protocol. Nhưng nếu cần browser xác nhận UI đã xử lý dữ liệu hoặc user session vẫn hợp lệ, cần message/ack ở tầng ứng dụng.

## 6. Trách nhiệm của server, client và Nginx

### 6.1. Server-side responsibilities

Một server WebSocket có thể chịu trách nhiệm:

1. Chọn chu kỳ Ping dựa trên timeout của Nginx, load balancer, NAT và yêu cầu phát hiện peer chết.
2. Gửi Ping với payload/nonce để nhận diện probe.
3. Theo dõi Pong tương ứng và đo RTT.
4. Đặt deadline cho Pong; nếu quá hạn, đánh dấu connection không còn khỏe và bắt đầu đóng/cleanup.
5. Giải phóng subscription, room membership, session và tài nguyên khi connection đóng.
6. Chống heartbeat flood hoặc client gửi message heartbeat quá nhanh.
7. Phân biệt peer còn sống ở protocol với ứng dụng/dependency còn khỏe.

Nhiều WebSocket server libraries tự phản hồi Pong khi nhận Ping, nhưng việc gửi Ping định kỳ, theo dõi timeout và xử lý sự kiện Pong thường cần cấu hình hoặc code ứng dụng. Hãy xác minh hành vi thư viện đang dùng.

### 6.2. Client-side responsibilities

Client nên:

- Theo dõi sự kiện open/message/error/close.
- Xử lý application heartbeat nếu giao thức yêu cầu.
- Phát hiện mất kết nối và reconnect có giới hạn.
- Không gửi thao tác nghiệp vụ trùng khi kết nối bị ngắt giữa lúc gửi và nhận acknowledgement.
- Sau reconnect, xác thực lại nếu cần, đăng ký lại subscription và đồng bộ trạng thái bị bỏ lỡ.
- Không xem một lần Pong hoặc socket OPEN là bằng chứng user session vẫn hợp lệ.

Với browser, không tự viết protocol Ping/Pong bằng JavaScript API tiêu chuẩn; dùng application heartbeat nếu cần kiểm tra ở tầng app.

### 6.3. Trách nhiệm của Nginx

Nginx reverse proxy có nhiệm vụ:

- Chuyển tiếp handshake Upgrade và chuyển sang tunnel khi upstream chấp nhận.
- Chuyển dữ liệu hai chiều giữa client và upstream.
- Áp dụng timeout đọc/ghi của proxy và quản lý connection/socket.
- Ghi log request handshake và kết quả HTTP; hỗ trợ quan sát lỗi trước/đến backend.

Nginx **không tự phát Ping định kỳ**, không tự tạo application heartbeat, không quyết định user session còn hợp lệ và không biết backend đã xử lý business message chưa. Những chính sách đó thuộc ứng dụng WebSocket hoặc thành phần chuyên trách.

## 7. Cấu hình Nginx làm WebSocket reverse proxy

### 7.1. Chuyển tiếp Upgrade và Connection

~~~nginx
http {
    map $http_upgrade $connection_upgrade {
        default upgrade;
        ''      close;
    }

    upstream websocket_backend {
        server 10.20.0.11:9000;
        server 10.20.0.12:9000;
    }

    server {
        listen 443 ssl;
        server_name app.example.test;

        ssl_certificate     /etc/nginx/tls/app/fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/app/privkey.pem;

        location /ws/ {
            proxy_pass http://websocket_backend;
            proxy_http_version 1.1;
            proxy_set_header Upgrade $http_upgrade;
            proxy_set_header Connection $connection_upgrade;

            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;

            proxy_read_timeout 75s;
            proxy_send_timeout 75s;
        }
    }
}
~~~

Đây là cấu hình độc lập minh họa; trong Nginx hiện có, thêm các phần vào đúng ngữ cảnh tương ứng, không lồng một khối `http` hoặc `server` vào nơi không phù hợp.

### 7.2. Vai trò của map

Header `Upgrade` và `Connection` là hop-by-hop header trong HTTP. Proxy không tự động chuyển tiếp chúng như header end-to-end thông thường.

`map` tạo biến `$connection_upgrade`:

- Khi client gửi `Upgrade: websocket`, biến trả `upgrade`.
- Khi không có Upgrade, biến trả `close`.

Trong location WebSocket, Nginx gửi Upgrade/Connection phù hợp để upstream hiểu yêu cầu chuyển giao thức. Upstream phải thực sự trả `101 Switching Protocols`; nếu backend trả 200/404/500 thay vì 101, WebSocket tunnel không được thiết lập.

### 7.3. proxy_read_timeout là giới hạn khoảng im lặng từ upstream

`proxy_read_timeout 75s` không phải giới hạn tổng thời gian sống của WebSocket. Nó quy định khoảng thời gian tối đa giữa các lần đọc dữ liệu liên tiếp từ upstream; nếu upstream không gửi dữ liệu trong khoảng đó, Nginx có thể đóng kết nối.

Với tunnel WebSocket, dữ liệu từ backend về Nginx có thể là:
- WebSocket Ping frame do server gửi.
- WebSocket Pong frame trả lời Ping từ client.
- Application heartbeat ack.
- Message nghiệp vụ.
- Close frame hoặc dữ liệu giao thức khác.

Nếu server gửi Ping mỗi 25 giây và browser tự trả Pong, Nginx thường nhận traffic từ upstream (Pong) trước khi 75 giây hết. Nếu browser/client không gửi Ping và server không chủ động gửi Ping/message, tunnel có thể idle quá timeout dù TCP vẫn ESTABLISHED.

### 7.4. Chọn timeout có khoảng đệm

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

Nếu server gửi protocol Ping mỗi 25 giây, timeout đọc 75 giây có khoảng đệm cho một vài chu kỳ heartbeat. Các con số chỉ minh họa. Cần tính đến scheduling delay, tải CPU, thời gian GC, packet loss, RTT và timeout của load balancer phía trước Nginx.

**Quy tắc:** heartbeat traffic phải xuất hiện ở đúng hướng mà proxy đang chờ đọc. Một heartbeat chỉ đi từ client tới backend mà không tạo dữ liệu trả về upstream → Nginx có thể không làm mới `proxy_read_timeout`.

### 7.5. proxy_send_timeout và send_timeout

- `proxy_send_timeout` giới hạn khoảng chờ giữa các lần ghi dữ liệu từ Nginx tới upstream.
- `send_timeout` liên quan việc Nginx gửi dữ liệu tới client.
- `proxy_read_timeout` liên quan việc Nginx đọc dữ liệu từ upstream.

Chúng là timeout giữa các hoạt động I/O, không phải tổng thời lượng của phiên. WebSocket có thể sống nhiều giờ nếu có hoạt động hợp lệ và mọi tầng đều cho phép; nó cũng có thể bị đóng sớm bởi CDN, load balancer, NAT, client hoặc backend.

## 8. Heartbeat phải đi đúng hướng để giữ tunnel

### 8.1. Server gửi Ping, browser trả Pong

~~~text
Application server            Nginx                  Browser
       │                         │                       │
       │ Ping                     │                       │
       ├────────────────────────>│──────────────────────>│
       │                         │                       │
       │                         │              Pong tự động
       │<────────────────────────┤<──────────────────────┤
       │                         │                       │
       │       upstream data được nhận trong proxy       │
~~~

Đây là mẫu phù hợp để giữ hoạt động trên tunnel và kiểm tra peer. **Ngay khi Nginx đọc Ping do upstream gửi, hoạt động đọc upstream đã được làm mới**; Pong tự động từ browser cũng đi ngược về server và là tín hiệu để ứng dụng xác nhận peer phản hồi. Nếu browser không trả Pong, server phải phát hiện timeout và đóng/cleanup connection; chỉ tiếp tục gửi Ping sẽ giữ hoạt động upstream nhưng không chứng minh peer còn sống.

### 8.2. Client gửi Ping, server trả Pong

Một client không phải browser (ví dụ service hoặc CLI có WebSocket library hỗ trợ control Ping) có thể chủ động gửi Ping:

~~~text
Client library               Nginx                 Server
      │                        │                      │
      │ Ping                   │                      │
      ├───────────────────────>│─────────────────────>│
      │                        │                      │
      │                        │                 Pong
      │<───────────────────────┤<─────────────────────┤
~~~

Pong từ server đi theo chiều upstream → Nginx, nên cũng tạo hoạt động đọc upstream. Tuy nhiên, browser JavaScript tiêu chuẩn không thể tự phát control Ping theo cách này.

### 8.3. Client gửi application heartbeat, server ack

~~~text
Browser JS                    Nginx                 App handler
    │                            │                      │
    │ data: heartbeat(id=K)       │                      │
    ├───────────────────────────>│─────────────────────>│
    │                            │                      │ xử lý message
    │ data: heartbeat_ack(K)     │                      │
    │<───────────────────────────┤<─────────────────────┤
~~~

Cách này kiểm tra được đường đi tới application handler nếu ack chỉ phát sau khi handler xử lý. Message ack từ backend về client cũng làm mới hoạt động đọc upstream ở Nginx.

Nếu server chỉ nhận heartbeat nhưng không gửi ack, client biết mình đã gửi byte nhưng không biết server có xử lý hay không; Nginx cũng có thể không nhận dữ liệu từ upstream trong thời gian chờ.

### 8.4. Những trường hợp không làm mới proxy_read_timeout

| Tình huống | Nginx có nhận dữ liệu từ upstream? | Tác động tới proxy_read_timeout |
|---|---|---|
| Server gửi Ping frame | Có | Là hoạt động đọc từ upstream |
| Client gửi Ping, server trả Pong | Có, khi Pong được gửi về | Làm mới khi Nginx nhận Pong |
| Client gửi application ping, server gửi ack | Có, khi ack được gửi về | Làm mới khi Nginx nhận ack |
| Client chỉ gửi dữ liệu, server im lặng | Chưa chắc | Không nên giả định timeout đọc được làm mới |
| TCP ACK thuần ở kernel | Không phải WebSocket data được proxy đọc | Không thay thế heartbeat |
| TCP keepalive probe của OS | Không phải message WebSocket từ upstream | Không nên coi là reset proxy_read_timeout |
| Server không gửi gì và connection idle | Không | Có thể hết proxy_read_timeout |

Đây là lý do phải thiết kế heartbeat theo **hướng truyền và timeout của từng intermediary**, không chỉ chọn một chu kỳ bất kỳ.

## 9. Thiết kế chu kỳ heartbeat và missed-pong threshold

### 9.1. Chọn khoảng Ping

Giả sử Nginx `proxy_read_timeout` là 75 giây, CDN phía trước đóng WebSocket nếu không có traffic trong 90 giây và ứng dụng muốn phát hiện peer không phản hồi trong khoảng 60 giây. Có thể bắt đầu thử server Ping mỗi 25 giây:

~~~text
t=0s     Server gửi Ping #1
t=25s    Server gửi Ping #2
t=50s    Server gửi Ping #3
t=75s    Nginx inactivity timeout nếu không có upstream data
~~~

Với Ping/Pong hoạt động bình thường, Pong đến sau mỗi Ping sẽ tạo traffic upstream → Nginx trước timeout. Tuy nhiên, **chính Ping do server gửi cũng là dữ liệu từ upstream mà Nginx đọc được**, nên nó làm mới `proxy_read_timeout` ngay khi đi qua proxy. Server vẫn phải theo dõi Pong riêng để phát hiện browser/peer không phản hồi; nếu cứ gửi Ping mãi mà không kiểm tra Pong, tunnel có thể tiếp tục mở dù peer đã chết.

Khoảng cách heartbeat phải ngắn hơn idle timeout nhỏ nhất trên toàn đường đi, có margin cho scheduling, network delay và jitter. Không đặt chu kỳ đúng bằng timeout của proxy/LB.

### 9.2. Timeout chờ Pong

Server có thể đặt ba tham số:

- `ping_interval`: thời gian giữa các Ping.
- `pong_timeout`: thời gian chờ Pong cho một Ping.
- `missed_pong_limit`: số probe liên tiếp không được xác nhận trước khi đóng connection.

Ví dụ minh họa:

| Tham số | Giá trị | Ý nghĩa |
|---|---:|---|
| Ping interval | 25s | Gửi probe mỗi 25 giây |
| Pong timeout | 10s | Mỗi Ping cần phản hồi trong 10 giây |
| Missed pong limit | 2 | Hai probe liên tiếp không có Pong thì đánh dấu dead |
| Nginx proxy_read_timeout | 75s | Upstream không có dữ liệu trong 75 giây thì proxy đóng |

Các tham số phải được chọn cùng nhau. Nếu timeout chờ Pong quá dài, phát hiện dead peer chậm; nếu quá ngắn, mạng di động hoặc event loop bận có thể gây false positive.

### 9.3. Tránh đồng bộ Ping trên hàng nghìn connection

Nếu mọi connection được mở cùng lúc và server đặt Ping timer cùng chu kỳ, hàng chục nghìn connection có thể phát Ping cùng thời điểm. Điều này tạo tải đột biến trên CPU, network và scheduler.

Có thể phân tán lịch heartbeat bằng jitter:

~~~text
Ping interval cơ sở: 25 giây
Mỗi connection chọn độ lệch ngẫu nhiên nhỏ trong phạm vi cho phép
Connection A: 23.8s, 48.9s, 74.1s...
Connection B: 26.2s, 51.0s, 76.4s...
~~~

Jitter phải giữ heartbeat sớm hơn idle timeout của proxy/LB với margin an toàn. Không dùng jitter lớn đến mức một số connection vượt timeout.

### 9.4. RTT và ngưỡng phát hiện

Nếu Ping gửi lúc `t0` và Pong tương ứng đến lúc `t1`:

\[
RTT = t_1 - t_0
\]

Có thể theo dõi median, p95, p99 RTT và tỷ lệ Pong timeout. Một ngưỡng cố định như 1 giây không phù hợp cho mọi client; mobile network, roaming và tải server có thể tạo RTT khác nhau.

Phân biệt:
- **Timeout một probe**: chưa nhận Pong đúng hạn.
- **Connection dead**: chính sách đủ bằng chứng để đóng/reconnect.
- **Application unhealthy**: heartbeat nghiệp vụ hoặc health check dependency thất bại.
- **Network degraded**: RTT/loss tăng nhưng connection vẫn phản hồi.

Không đóng session chỉ vì một sample RTT tăng nếu ứng dụng có thể chịu được mạng dao động.

## 10. Xử lý heartbeat ở phía server

### 10.1. State machine đơn giản

~~~text
CONNECTED
   │
   ▼
WAIT_UNTIL_NEXT_PING
   │ timer
   ▼
PING_SENT (nonce, sent_at)
   │
   ├── Pong đúng nonce trong deadline
   │       └── cập nhật RTT -> CONNECTED
   │
   └── hết deadline
           │
           ▼
      MISSED_PONG
           │
           ├── còn trong ngưỡng cho phép -> thử lại
           │
           └── vượt ngưỡng -> đóng connection
                               │
                               ▼
                         CLEANUP SESSION
~~~

Mỗi connection cần trạng thái heartbeat độc lập, nhưng timer và task phải được quản lý có giới hạn. Khi connection đóng, hủy timer, xóa pending nonce và giải phóng subscription.

### 10.2. Pseudocode server

Ví dụ giả lập API của một thư viện WebSocket server; tên method/event cần thay theo thư viện thật:

~~~javascript
function startHeartbeat(connection) {
  let pending = null;
  let missed = 0;

  function sendPing() {
    if (connection.readyState !== OPEN || pending !== null) return;

    const nonce = createRandomNonce();
    pending = {
      nonce,
      sentAt: monotonicNow(),
      timeout: null
    };

    connection.ping(nonce);

    pending.timeout = setTimeout(() => {
      if (pending === null || pending.nonce !== nonce) return;

      missed += 1;
      pending = null;

      if (missed >= 2) {
        connection.close(4000, "heartbeat timeout");
      }
    }, 10000);
  }

  const timer = setInterval(sendPing, 25000);
  sendPing();

  connection.on("pong", (payload) => {
    if (pending === null || !samePayload(payload, pending.nonce)) return;

    clearTimeout(pending.timeout);
    recordPingRtt(monotonicNow() - pending.sentAt);
    pending = null;
    missed = 0;
  });

  connection.on("close", () => {
    clearInterval(timer);
    if (pending !== null) clearTimeout(pending.timeout);
    pending = null;
  });
}
~~~

Đây là pseudocode giải thích logic, không phải API chung cho mọi thư viện. Cần kiểm tra cách thư viện gửi Ping, phát event Pong, quản lý timer, giới hạn số probe đang chờ và hành vi khi event loop bị nghẽn.

Một triển khai tốt thường chỉ giữ một Ping đang chờ trên mỗi connection; nếu gửi nhiều Ping đồng thời, cần map nonce → timestamp và giới hạn số entry để tránh memory growth.

### 10.3. Monotonic clock và thời gian hệ thống

Đo RTT nên dùng monotonic clock vì đồng hồ hệ thống có thể được NTP điều chỉnh hoặc người vận hành thay đổi. Timestamp wall-clock phù hợp cho log correlation nhưng không lý tưởng để đo khoảng thời gian ngắn.

Không cần đưa timestamp nội bộ của server vào payload cho client chỉ để tính RTT; server có thể giữ thời điểm gửi Ping trong bộ nhớ theo connection và đối chiếu khi Pong về.

### 10.4. Đóng connection và cleanup

Khi vượt ngưỡng missed Pong:

1. Đánh dấu connection không còn khỏe.
2. Gửi Close frame với code/reason phù hợp nếu đường truyền còn hoạt động.
3. Chờ close handshake trong một khoảng hữu hạn nếu thư viện hỗ trợ.
4. Đóng socket khi không thể hoàn tất handshake.
5. Gỡ subscription, room membership, timer và tài nguyên.
6. Ghi metric/log về nguyên nhân đóng mà không ghi payload nhạy cảm.

Không dùng close code ứng dụng tùy ý mà không tài liệu hóa. Code private-use trong dải cho phép có thể dùng theo hợp đồng nội bộ. `1006` là mã quan sát cho abnormal closure và **không được gửi trong Close frame**.

## 11. Application heartbeat trong browser

### 11.1. Server xử lý message và gửi ack

Ví dụ pseudocode phía server:

~~~javascript
async function onWebSocketMessage(connection, rawMessage) {
  const message = parseJsonSafely(rawMessage);

  if (message?.type !== "heartbeat") {
    return handleBusinessMessage(connection, message);
  }

  validateHeartbeatSchema(message);
  validateSession(connection);

  connection.send(JSON.stringify({
    type: "heartbeat_ack",
    id: message.id,
    serverTime: new Date().toISOString()
  }));
}
~~~

Nếu ack chỉ xác nhận handler đã nhận message, đừng mô tả nó như xác nhận database/queue đã xử lý. Nếu mục tiêu là kiểm tra dependency, phải có loại health message riêng, timeout và giới hạn tải rõ ràng; không truy vấn database nặng mỗi 20 giây cho từng connection.

### 11.2. Browser heartbeat có deadline

Ví dụ minh họa có timeout cơ bản:

~~~javascript
let ws;
let heartbeatTimer;
let heartbeatDeadline;
let pendingId = null;

function clearHeartbeatTimers() {
  clearInterval(heartbeatTimer);
  clearTimeout(heartbeatDeadline);
  heartbeatTimer = undefined;
  heartbeatDeadline = undefined;
  pendingId = null;
}

function sendHeartbeat() {
  if (!ws || ws.readyState !== WebSocket.OPEN) return;
  if (pendingId !== null) return;

  const id = crypto.randomUUID();
  pendingId = id;

  ws.send(JSON.stringify({
    type: "heartbeat",
    id
  }));

  heartbeatDeadline = setTimeout(() => {
    if (pendingId === id) ws.close(4000, "heartbeat timeout");
  }, 10000);
}

function onSocketOpen() {
  clearHeartbeatTimers();
  heartbeatTimer = setInterval(sendHeartbeat, 30000);
}

function onSocketMessage(event) {
  let message;
  try {
    message = JSON.parse(event.data);
  } catch {
    return;
  }

  if (message.type === "heartbeat_ack" && message.id === pendingId) {
    clearTimeout(heartbeatDeadline);
    heartbeatDeadline = undefined;
    pendingId = null;
  }
}

function onSocketClose() {
  clearHeartbeatTimers();
  scheduleReconnectWithBackoff();
}
~~~

Code này chỉ minh họa luồng. Code thực cần xử lý socket instance cũ, reconnect race, page lifecycle, pending message, auth refresh và cleanup khi component unmount.

### 11.3. Timer của browser không chính xác tuyệt đối

Browser có thể throttle timer khi tab ở background, thiết bị ngủ, tiết kiệm pin hoặc hệ điều hành tạm dừng ứng dụng. Timer JavaScript chạy trễ không đủ chứng minh server đã chết.

Thiết kế cần:
- Có tolerance phù hợp với trạng thái foreground/background.
- Ưu tiên protocol Ping từ server để kiểm tra peer khi browser stack còn hoạt động.
- Khi page trở lại foreground, kiểm tra readyState và đồng bộ lại trạng thái.
- Tránh tạo reconnect storm khi nhiều tab cùng thức dậy.
- Không xem heartbeat là cơ chế xác thực lại session; server vẫn cần expiry/authorization.

## 12. Reconnect sau khi heartbeat thất bại

### 12.1. Đóng connection chưa phải kết thúc nghiệp vụ

Sau khi WebSocket đóng, client có thể cần:
1. Thiết lập kết nối mới.
2. Gửi lại token/session hợp lệ hoặc thực hiện xác thực.
3. Đăng ký lại channel/room/subscription.
4. Gửi cursor/sequence cuối đã nhận để lấy dữ liệu bỏ lỡ.
5. Đồng bộ trạng thái hiện tại từ server.
6. Xử lý thao tác đang chờ có kết quả chưa rõ.

Với message tạo tác vụ, client không nên tự phát lại nếu không có operation ID/idempotency key và cơ chế deduplication. WebSocket reconnect không làm message trước đó trở thành “chưa được xử lý”.

### 12.2. Exponential backoff và jitter

Không reconnect liên tục mỗi 100 ms. Nếu backend hoặc mạng bị lỗi, hàng nghìn client cùng reconnect ngay có thể làm hệ thống quá tải.

Ví dụ chính sách:

~~~text
Attempt 1: chờ ngẫu nhiên 0–1 giây
Attempt 2: chờ ngẫu nhiên 0–2 giây
Attempt 3: chờ ngẫu nhiên 0–4 giây
Attempt 4: chờ ngẫu nhiên 0–8 giây
...
Giới hạn tối đa: 30 giây
Reset backoff khi connection ổn định đủ lâu
~~~

Jitter giúp phân tán thời điểm retry. Giá trị cụ thể phụ thuộc SLO và capacity. Có thể kết hợp số lần retry tối đa, trạng thái online/offline của thiết bị, Retry-After nếu hợp đồng có cung cấp và circuit breaker ở tầng phù hợp.

### 12.3. Tránh reconnect storm sau deployment

Khi Nginx hoặc backend restart, nhiều WebSocket có thể bị đóng gần như đồng thời. Nếu mọi client reconnect ngay, backend mới vừa khởi động sẽ nhận một đợt handshake lớn.

Giải pháp:
- Backoff với full/equal/decorrelated jitter.
- Giới hạn handshake/authentication rate.
- Có readiness trước khi nhận connection mới.
- Phân phối rollout theo batch/canary.
- Duy trì capacity headroom cho reconnect.
- Client resubscribe theo từng bước và tránh tải lại toàn bộ dữ liệu không cần thiết.

## 13. Timeout ở Nginx, load balancer và NAT

### 13.1. proxy_read_timeout không phải WebSocket max lifetime

`proxy_read_timeout 75s` đặt khoảng thời gian giữa các lần đọc liên tiếp từ upstream. Nếu upstream không gửi dữ liệu trong khoảng này, Nginx đóng connection. Nó không nói “WebSocket chỉ được sống tối đa 75 giây”.

Một WebSocket có thể hoạt động nhiều giờ nếu heartbeat/message đến đúng hạn và các tầng trung gian cho phép. Ngược lại, connection có thể bị đóng sớm nếu backend không gửi gì.

### 13.2. Các timeout cần xem cùng nhau

| Thành phần | Timeout/giới hạn | Ý nghĩa |
|---|---|---|
| Nginx | `proxy_read_timeout` | Khoảng chờ giữa các lần đọc từ upstream |
| Nginx | `proxy_send_timeout` | Khoảng chờ giữa các lần ghi tới upstream |
| Nginx | `send_timeout` | Khoảng chờ giữa các lần gửi dữ liệu tới client |
| CDN/load balancer | Idle timeout | Có thể đóng tunnel khi không thấy traffic |
| NAT/firewall | Connection state timeout | Có thể loại bỏ mapping idle |
| Application server | Heartbeat/Pong deadline | Đánh giá peer có phản hồi không |
| Client | App heartbeat deadline | Đánh giá server application có ack không |
| Auth/session | Session expiry | Quyền truy cập có còn hợp lệ không |

Giá trị nhỏ nhất trên đường đi thường quyết định kết nối idle có tồn tại được hay không. Không chỉ nhìn Nginx nếu CDN/LB đứng phía trước.

### 13.3. TCP keepalive khác heartbeat WebSocket

`proxy_socket_keepalive on` có thể bật TCP keepalive socket option cho kết nối upstream:

~~~nginx
location /ws/ {
    proxy_pass http://websocket_backend;
    proxy_socket_keepalive on;
}
~~~

TCP keepalive probe do kernel điều khiển, thường có chu kỳ theo OS. Nó giúp phát hiện một số peer/network dead condition nhưng:
- Không chứng minh application handler đang xử lý.
- Không thay WebSocket Ping/Pong hoặc application heartbeat.
- Không đảm bảo làm mới `proxy_read_timeout` vì probe TCP không phải dữ liệu WebSocket mà Nginx đọc từ upstream.
- Không bảo đảm NAT/LB mọi loại giữ state theo cách mong muốn.

Không gộp TCP keepalive và WebSocket heartbeat thành một cơ chế duy nhất.

## 14. Load balancing, session affinity và graceful drain

### 14.1. Backend được chọn tại handshake

Khi Nginx nhận handshake WebSocket và chọn upstream, tunnel thường gắn với backend đã chấp nhận handshake đó trong suốt vòng đời connection. Nginx không chuyển một WebSocket đang mở từ backend A sang B chỉ vì thuật toán load balancing thay đổi hoặc DNS trả IP mới.

~~~text
Handshake 1 -> Backend A -> tunnel giữ tới khi đóng
Handshake 2 -> Backend B -> tunnel khác
Handshake 3 -> Backend A -> tunnel khác
~~~

Backend phải có capacity cho connection lâu dài. Một số client có thể giữ tunnel nhiều giờ, ngay cả khi request HTTP thông thường rất ngắn.

### 14.2. Scale up/down

Khi scale up, connection mới có thể được phân phối tới backend mới theo upstream selection. Connection hiện tại không tự chuyển sang replica mới.

Khi scale down hoặc rolling deploy:
- Ngừng nhận connection mới vào replica sắp drain.
- Báo cho ứng dụng/clients chuẩn bị reconnect nếu cần.
- Cho các session đang hoạt động đóng có kiểm soát trong một khoảng grace period.
- Sau deadline, đóng những connection còn lại.
- Client reconnect có backoff/jitter và resubscribe.

Nếu backend dùng state cục bộ trong memory, cần tính đến việc reconnect sang replica khác. Session/subscription state nên được tái tạo hoặc lưu ở hệ thống dùng chung.

### 14.3. Sticky session không thay heartbeat

Session affinity có thể giữ kết nối mới của cùng client tới một backend theo cơ chế được cấu hình, nhưng không xác nhận backend đó còn khỏe và không chuyển tunnel cũ. Heartbeat kiểm tra liveness; load balancing quyết định backend cho kết nối mới; session store quyết định cách khôi phục trạng thái.

## 15. Bảo mật và giới hạn tài nguyên cho heartbeat

### 15.1. Tránh heartbeat flood

Nếu client gửi application heartbeat mỗi 10 ms, server phải parse/validate và phản hồi hàng trăm message mỗi giây trên mỗi connection. Với hàng nghìn connection, chi phí tăng nhanh.

Cần:
- Chọn chu kỳ hợp lý, không gửi heartbeat dày hơn mục tiêu phát hiện lỗi.
- Giới hạn số heartbeat đang chờ.
- Rate limit theo connection/user/tenant.
- Bỏ qua hoặc đóng connection có hành vi vi phạm hợp đồng.
- Giữ payload nhỏ, schema đơn giản.
- Theo dõi tỷ lệ heartbeat trên tổng message và CPU/event loop.

Control Ping cũng có thể bị lạm dụng; WebSocket server cần giới hạn frame rate và xử lý control frame phù hợp.

### 15.2. Không dùng heartbeat thay authorization

Client gửi heartbeat thành công không có nghĩa token còn hiệu lực hoặc user được quyền vào mọi room. Server phải kiểm tra session expiry, authorization cho từng subscription/action và thu hồi kết nối khi cần.

Không đưa access token, session secret hoặc thông tin cá nhân vào payload Ping/Pong. Control payload có thể xuất hiện trong debug tooling/log của một số thư viện.

### 15.3. Close code và lý do đóng

Ứng dụng nên ghi rõ lý do đóng: peer timeout, session expired, server draining, policy violation hoặc lỗi nội bộ. Dùng close code phù hợp theo RFC và hợp đồng ứng dụng; không gửi code dành riêng cho trạng thái nội bộ không được phép.

`1000` thường biểu thị normal closure; `1001` là going away. `1006` chỉ là giá trị client có thể quan sát cho abnormal closure và không được gửi trên wire trong Close frame. Với code ứng dụng trong dải private-use, phải tài liệu hóa ý nghĩa và cách client xử lý.

## 16. Logging, metric và chẩn đoán

### 16.1. Nginx access log chủ yếu ghi handshake HTTP

~~~nginx
log_format websocket_audit
    'time=$time_iso8601 client=$remote_addr host=$host '
    'request="$request" status=$status '
    'upstream="$upstream_addr" upstream_status="$upstream_status" '
    'request_time=$request_time '
    'upgrade="$http_upgrade" connection="$connection_upgrade"';

server {
    location /ws/ {
        access_log /var/log/nginx/websocket-access.log websocket_audit;
        proxy_pass http://websocket_backend;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;
        proxy_read_timeout 75s;
    }
}
~~~

Một handshake thành công thường có status `101`. Nhưng access log Nginx không ghi từng WebSocket frame hoặc từng application heartbeat. `request_time` cho biết thời gian request/tunnel được xử lý theo cách Nginx log request, không phải số Ping/Pong hoặc độ trễ từng message.

Trong cấu hình đầy đủ, khai báo `log_format` ở ngữ cảnh `http`; đặt `access_log` trong `server` hoặc `location`. Đoạn trên là hai fragment cùng một ví dụ, và giả định biến `$connection_upgrade` đã được tạo bằng `map` như mục cấu hình WebSocket.

Muốn quan sát heartbeat, application server cần phát metric/log riêng.

### 16.2. Metric nên thu thập

| Metric | Ý nghĩa |
|---|---|
| Active WebSocket connections | Số tunnel hiện đang mở |
| Handshake success/failure | Tỷ lệ nâng cấp thành công, lỗi auth/route/upstream |
| Ping sent / Pong received | Hoạt động control heartbeat |
| Pong RTT p50/p95/p99 | Độ trễ round-trip của peer |
| Missed Pong / heartbeat timeout | Kết nối không phản hồi theo policy |
| Application heartbeat ack latency | Thời gian handler phản hồi |
| Close code/reason | Vì sao phiên kết thúc |
| Reconnect rate | Áp lực reconnect sau lỗi/deploy |
| Messages per connection | Mức sử dụng và khả năng bất thường |
| Event loop lag / worker saturation | Server có bị bận tới mức bỏ lỡ heartbeat không |
| Upstream 502/504/reset | Lỗi proxy/backend |

Nên phân biệt heartbeat timeout do mạng với timeout do event loop lag. Nếu hàng loạt connection cùng trễ Pong lúc CPU/event loop bão hòa, nguyên nhân có thể là backend quá tải chứ không phải hàng loạt client cùng mất mạng.

### 16.3. Correlation ID và session ID

Có thể liên kết:
- Request ID của HTTP handshake ở Nginx.
- Connection/session ID do ứng dụng tạo.
- User/tenant ID đã được bảo vệ hoặc băm theo policy.
- Backend instance/Pod.
- Ping nonce, RTT và close reason.

Một HTTP request ID chỉ định danh handshake request, không nhất thiết đủ để định danh mọi message của một WebSocket session kéo dài. Không log payload nhạy cảm hoặc token để tạo correlation.

## 17. Kiểm thử WebSocket và heartbeat

### 17.1. Kiểm tra cấu hình Nginx

~~~bash
sudo nginx -t
sudo nginx -T
~~~

`nginx -t` kiểm tra cú pháp và một số tham chiếu; `nginx -T` giúp xem `map`, `location`, header Upgrade/Connection và timeout được nạp. Hai lệnh không kiểm tra backend có trả 101 hay heartbeat thực sự chạy.

Sau khi rà soát cấu hình, áp dụng theo môi trường. Với systemd:

~~~bash
sudo systemctl reload nginx
~~~

Container/Kubernetes cần quy trình reload/rollout riêng. Đảm bảo test đúng binary, file cấu hình và replica.

### 17.2. Kiểm tra handshake HTTP Upgrade

Một công cụ HTTP có thể kiểm tra handshake bằng request tương tự:

~~~bash
curl -i --http1.1 \
  --max-time 3 \
  -H 'Host: app.example.test' \
  -H 'Upgrade: websocket' \
  -H 'Connection: Upgrade' \
  -H 'Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==' \
  -H 'Sec-WebSocket-Version: 13' \
  http://127.0.0.1:8080/ws/notifications
~~~

Lệnh này minh họa handshake HTTP; curl thông thường không phải công cụ tương tác WebSocket đầy đủ để kiểm tra Ping/Pong, message và close frame. Kết quả cần có 101 và các header Upgrade hợp lệ. Nếu backend trả 404/200/502, kiểm tra route, Host, header chuyển tiếp và upstream log.

Khi handshake thành công, tunnel vẫn mở nên `--max-time 3` chủ động kết thúc phép thử sau vài giây. Curl có thể thoát với mã timeout sau khi đã in response `101`; trong bài kiểm tra này cần xác nhận header `101` trước khi diễn giải mã thoát.

Với HTTPS, dùng URL `https://`/`wss://` và kiểm tra certificate/hostname theo môi trường; không dùng bypass certificate verification như bằng chứng production TLS đúng.

### 17.3. Dùng công cụ WebSocket chuyên dụng

Có thể dùng một WebSocket client CLI hoặc test client của framework có khả năng:
- Kết nối qua Nginx.
- Gửi/nhận text/binary message.
- Gửi control Ping và quan sát Pong nếu thư viện hỗ trợ.
- Tự động trả lời Ping.
- Đóng connection và mô phỏng network drop.
- In timestamp và RTT.

Kiểm tra tài liệu công cụ trước khi giả định lệnh/cờ hỗ trợ control Ping. Một số CLI chỉ gửi data message, không có quyền điều khiển control frame.

### 17.4. Ma trận kiểm thử

| Tình huống | Điều cần xác nhận |
|---|---|
| Handshake hợp lệ | Nginx trả 101, backend nhận đúng Host/path |
| Thiếu Upgrade | Request không bị nhầm thành WebSocket tunnel |
| Backend không trả 101 | Nginx không giả lập handshake thành công |
| Server Ping, browser client | Browser tự trả Pong; server ghi RTT |
| Client Ping, server library | Server trả Pong đúng payload |
| Browser app heartbeat | Server ack đúng ID; browser nhận đúng message |
| Pong bị mất | Server phát hiện missed probe theo ngưỡng |
| Backend event loop bị block | RTT tăng/timeout được ghi nhận |
| Nginx proxy_read_timeout nhỏ | Tunnel idle bị đóng đúng như dự kiến |
| CDN/LB idle timeout nhỏ hơn Nginx | Xác định đúng tầng đóng connection |
| Client sleep/background | Timer trễ không tạo reconnect storm |
| Rolling deployment | Connection drain và client reconnect có kiểm soát |
| Backend chết | Client nhận close/error và đồng bộ lại trạng thái |
| Heartbeat flood | Server áp dụng rate limit/resource policy |
| Session hết hạn | Server thu hồi connection và không cho heartbeat gia hạn trái phép |

## 18. Lỗi thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân có thể | Hướng điều tra |
|---|---|---|
| Handshake trả 200 thay vì 101 | Upgrade/Connection không được chuyển tiếp hoặc backend không nhận diện handshake | Kiểm tra map, header và backend response |
| Nginx trả 400/404 | Path, Host, auth hoặc virtual host sai | Kiểm tra location, proxy_pass URI và backend log |
| Handshake trả 502 | Upstream không kết nối được hoặc backend lỗi | Error log, upstream address/port |
| Kết nối đóng gần 60/75 giây | proxy_read_timeout hoặc idle timeout intermediary | Xác định traffic upstream→Nginx và timeout nhỏ nhất |
| Client gửi app ping nhưng Nginx vẫn timeout | Backend không trả app ack hoặc không có upstream data | Kiểm tra hướng heartbeat và server handler |
| Browser không có sự kiện Pong | WebSocket API không expose control Pong | Dùng server-side Ping hoặc application heartbeat |
| Server gửi Ping nhưng không nhận Pong | Peer/network chết, library không xử lý, event loop nghẽn | Kiểm tra client library, RTT, server event loop |
| Pong đến nhưng application vẫn lỗi | Control frame không kiểm tra nghiệp vụ/dependency | Dùng application-level health/ack riêng |
| Kết nối sống nhưng session user hết hạn | Heartbeat không thay authorization | Revalidate session và thu hồi quyền |
| Nhiều reconnect đồng thời sau deploy | Không có backoff/jitter hoặc drain plan | Phân tán reconnect và rollout theo batch |
| CPU tăng do heartbeat | Chu kỳ quá dày hoặc xử lý ack nặng | Giảm tần suất, giảm payload, giới hạn concurrency |
| Backend cũ vẫn giữ nhiều socket | Tunnel hiện tại không tự chuyển backend | Drain, close có kiểm soát và reconnect |
| WebSocket bị ngắt dù TCP keepalive bật | Nhầm TCP probes với proxy/app heartbeat | Kiểm tra proxy_read_timeout và traffic WebSocket |
| Ping/Pong tốt nhưng database không phản hồi | Protocol liveness khác application readiness | Metric dependency, app health check và circuit breaker |

### 18.1. Trình tự chẩn đoán

1. Xác định handshake đã trả 101 chưa; nếu chưa, xử lý HTTP Upgrade/route/auth trước.
2. Xác định tầng nào đóng connection: client, Nginx, CDN/LB, backend hay NAT.
3. Đọc Nginx error/access log, đặc biệt thời điểm đóng và upstream status.
4. Kiểm tra server có phát Ping/message theo chu kỳ không.
5. Kiểm tra Pong tương ứng có về server không; đo RTT và missed count.
6. Nếu dùng application heartbeat, xác nhận handler có nhận message và gửi ack.
7. Đối chiếu `proxy_read_timeout` với heartbeat upstream → Nginx và idle timeout mọi tầng.
8. Kiểm tra backend event loop, CPU, worker, session cleanup và rolling deploy.
9. Thử lại trên staging với packet loss, delay, client sleep và backend restart có kiểm soát.

Đừng tăng timeout vô hạn để che lỗi heartbeat. Nếu server đã mất khả năng xử lý, giữ hàng nghìn tunnel lâu hơn chỉ làm tăng tài nguyên bị chiếm.

## 19. Bài tập thực hành kèm đáp án gợi ý

### Bài 1 — Phân biệt Ping/Pong và JSON heartbeat

Ứng dụng gửi `{"type":"ping"}` qua `ws.send()` rồi server trả `{"type":"pong"}`.

**Gợi ý:** Đây là application data message, không phải control frame. Control Ping/Pong có opcode riêng và được xử lý ở tầng protocol/library.

### Bài 2 — Browser không thấy Pong event

Server gửi WebSocket Ping mỗi 20 giây; browser vẫn kết nối nhưng JavaScript không có sự kiện Pong.

**Gợi ý:** Browser WebSocket API tiêu chuẩn không expose control Ping/Pong event. Browser tự phản hồi Ping ở tầng giao thức; server-side library quan sát Pong. Nếu JavaScript cần app ack, dùng application heartbeat.

### Bài 3 — Nginx đóng sau khoảng timeout

Nginx đặt `proxy_read_timeout 60s`. Browser chỉ gửi application heartbeat lên server mỗi 30 giây; server không gửi ack/message ngược về client.

**Gợi ý:** Không thể chắc tunnel được giữ. `proxy_read_timeout` chờ dữ liệu từ upstream; client→upstream traffic đơn thuần không làm mới upstream read timeout. Server nên gửi Ping hoặc ack/message theo chu kỳ phù hợp.

### Bài 4 — Chọn heartbeat interval

Nginx read timeout 75 giây, CDN idle timeout 90 giây. Server dự định gửi Ping mỗi 80 giây.

**Gợi ý:** Khoảng 80 giây dài hơn Nginx read timeout nên tunnel có thể bị đóng trước Ping kế tiếp. Chọn chu kỳ nhỏ hơn timeout nhỏ nhất với margin, sau đó đo RTT/jitter và kiểm tra mọi tầng.

### Bài 5 — Pong có chứng minh backend khỏe?

Server gửi Ping và nhận Pong trong 15 ms nhưng API chat không lưu được message vì database unavailable.

**Gợi ý:** Không. Pong chứng minh peer phản hồi control frame, không chứng minh database hoặc nghiệp vụ khỏe. Cần metric/dependency health và application acknowledgement sau xử lý phù hợp.

### Bài 6 — Hai Pong đang chờ

Server gửi nhiều Ping trước khi nhận phản hồi và chỉ lưu một timestamp duy nhất.

**Gợi ý:** Có nguy cơ ghép Pong sai probe hoặc ghi đè trạng thái. Dùng một Ping pending mỗi connection hoặc map nonce/timestamp có giới hạn, timeout và cleanup.

### Bài 7 — Reconnect storm

Sau deploy, 50.000 client bị đóng đồng thời và tất cả reconnect ngay lập tức.

**Gợi ý:** Dùng backoff exponential có jitter, handshake rate limit, rollout/drain theo batch và readiness. Client cần resubscribe/sync state sau reconnect.

### Bài 8 — TCP keepalive đã bật nhưng WebSocket vẫn timeout

Nginx bật `proxy_socket_keepalive on`, nhưng tunnel vẫn đóng sau 60 giây không có WebSocket traffic.

**Gợi ý:** TCP keepalive probe do OS quản lý không phải dữ liệu WebSocket từ upstream và không thay `proxy_read_timeout`. Thiết kế server Ping/Pong hoặc app heartbeat ack để tạo traffic đúng hướng.

### Bài 9 — Backend rolling deploy

Backend A đang giữ 10.000 WebSocket tunnel. Deployment thay A bằng B và DNS đã cập nhật.

**Gợi ý:** Tunnel đang mở không tự chuyển sang B. Drain A, đóng session có kiểm soát, client reconnect có backoff/jitter và phục hồi subscription/state từ hệ thống dùng chung.

### Bài 10 — Thiết kế ma trận heartbeat

Một dashboard browser kết nối qua CDN → Nginx → hai WebSocket backend. Nginx read timeout 75 giây; client có tab nền và app cần phát hiện session mất kết nối.

**Yêu cầu:** Đề xuất chu kỳ, cơ chế heartbeat, metric và ít nhất tám tình huống kiểm thử.

**Gợi ý:** Có thể bắt đầu thử server control Ping mỗi 20–25 giây, theo dõi Pong với deadline phù hợp và bảo đảm traffic upstream→Nginx trước timeout. Nếu cần xác nhận application handler, bổ sung app heartbeat/ack thưa hơn. Thu thập active connections, ping/pong count, RTT percentile, missed pong, app ack latency, close reason, reconnect rate và event loop lag. Thử handshake 101, browser tự Pong, client background, server event loop block, backend chết, Nginx/LB idle timeout, packet loss, reconnect storm, session expiry, heartbeat flood và rolling deploy. Chọn thông số cuối theo đo đạc thực tế.

## 20. Checklist trước khi triển khai

- **Handshake:** Nginx chuyển Upgrade/Connection và backend trả 101 đúng chưa?
- **Loại heartbeat:** đang dùng protocol Ping/Pong, application heartbeat hay TCP keepalive?
- **Browser:** có tránh gọi API Ping/Pong không tồn tại trong WebSocket browser API không?
- **Hướng traffic:** heartbeat có tạo dữ liệu upstream → Nginx đủ thường xuyên để đáp ứng `proxy_read_timeout` không?
- **Timeout:** chu kỳ và Pong deadline có margin so với Nginx/CDN/LB/NAT không?
- **Peer detection:** có nonce, pending probe, missed threshold và cleanup timer không?
- **App health:** có phân biệt Pong với application acknowledgement/dependency health không?
- **Reconnect:** có exponential backoff/jitter, giới hạn retry, resubscribe và state recovery không?
- **Scale/deploy:** có drain connection lâu dài và xử lý reconnect storm không?
- **Security:** có xác thực, authorization, rate limit và payload nhỏ cho heartbeat không?
- **Observability:** có RTT, missed Pong, active connection, close code, reconnect rate và event loop lag không?
- **Kiểm thử:** đã test idle timeout, backend block, client sleep, packet loss, 502/504 và rolling deploy chưa?

## 21. Tổng kết

1. **WebSocket Ping/Pong là control frame** theo RFC 6455; Ping yêu cầu phản hồi Pong tương ứng, payload phản hồi được giữ nguyên.
2. **Application heartbeat là data message riêng**, do ứng dụng định nghĩa; nó có thể kiểm tra application handler nếu ack được gửi sau khi xử lý.
3. **Browser WebSocket API không cho JavaScript tự gửi/quan sát control Ping/Pong**; browser tự phản hồi Ping ở tầng protocol. Dùng app heartbeat khi JavaScript cần kiểm tra app responsiveness.
4. **Nginx không tự tạo heartbeat.** Nó chuyển tiếp tunnel và áp dụng timeout; ứng dụng/server chịu trách nhiệm chọn chu kỳ Ping/Pong, missed threshold và cleanup.
5. **`proxy_read_timeout` là khoảng chờ giữa các lần đọc từ upstream**, không phải max lifetime. Heartbeat cần tạo traffic đúng hướng để giữ tunnel.
6. **TCP keepalive, WebSocket Ping/Pong và application heartbeat khác nhau.** Bật một cơ chế không thay thế hai cơ chế còn lại.
7. **Reconnect cần backoff/jitter và phục hồi state.** Một kết nối mới không tự khôi phục message hoặc bảo đảm thao tác nghiệp vụ trước đó chưa được xử lý.
8. **Đo liveness và readiness riêng.** Pong cho biết peer phản hồi protocol; application health cần metric/ack phù hợp.
9. **Kiểm thử toàn tuyến:** CDN/LB, Nginx, backend, browser timer, NAT, event loop và rolling deploy đều có thể tác động tới tuổi thọ WebSocket.

Heartbeat tốt không phải gửi Ping càng thường xuyên càng tốt. Nó là chính sách có chu kỳ, timeout và ngưỡng missed được chọn theo idle timeout nhỏ nhất trên đường đi, năng lực backend và mức phát hiện lỗi mà ứng dụng cần. Nginx giữ vai trò chuyển tiếp tunnel; ứng dụng phải xác định thế nào là peer còn sống, khi nào cần đóng phiên và cách phục hồi an toàn sau reconnect.

**Tài liệu tham khảo chính thức:**

- [The WebSocket Protocol — RFC 6455](https://www.rfc-editor.org/rfc/rfc6455)
- [Nginx WebSocket proxying](https://nginx.org/en/docs/http/websocket.html)
- [Nginx HTTP proxy module — proxy_read_timeout](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_read_timeout)
- [MDN — WebSocket API](https://developer.mozilla.org/en-US/docs/Web/API/WebSocket)
