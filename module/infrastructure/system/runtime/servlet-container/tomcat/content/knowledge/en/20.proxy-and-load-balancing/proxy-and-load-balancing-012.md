# WebSocket upgrade và kết nối dài qua proxy

Trong ứng dụng web Java chạy trên Apache Tomcat, một HTTP request thông thường thường kết thúc sau khi Servlet trả response. Nhưng chat, bảng điều khiển realtime, thông báo trực tiếp, streaming và các thao tác chờ sự kiện có thể giữ kết nối mở lâu hơn rất nhiều. **WebSocket** sử dụng một phiên giao tiếp hai chiều được thiết lập qua HTTP handshake; **Server-Sent Events (SSE)** truyền sự kiện một chiều theo một HTTP response kéo dài; còn **long polling** giữ request mở cho đến khi có dữ liệu hoặc hết thời gian chờ. Khi đặt Tomcat phía sau reverse proxy hoặc load balancer, từng kiểu kết nối đòi hỏi cấu hình forwarding, timeout và lifecycle phù hợp.

Một trang HTML tải thành công qua proxy không chứng minh WebSocket sẽ hoạt động. Proxy có thể bỏ header `Upgrade`, đóng một kết nối im lặng sau 60 giây, buffer SSE khiến client nhận sự kiện chậm, hoặc cắt các phiên WebSocket đang mở ngay khi backend được đưa vào trạng thái draining. Bài học này tập trung vào luồng kết nối từ browser đến Tomcat, cơ chế HTTP Upgrade, cấu hình proxy an toàn, timeout/heartbeat, scale nhiều node, xác thực, quan sát và cách xử lý sự cố trong production.

## 1. Phân biệt WebSocket, SSE và long polling

| Cơ chế | Hướng dữ liệu | Thời gian kết nối | Giao thức/cách chạy qua proxy | Trường hợp phù hợp |
|---|---|---|---|---|
| HTTP request/response thông thường | Client yêu cầu, server trả lời | Thường ngắn | HTTP/1.1, HTTP/2 hoặc phiên bản được hỗ trợ | REST API, trang web, tải file |
| **WebSocket** | Hai chiều, có thể gửi thông điệp bất kỳ lúc nào | Thường dài | HTTP/1.1 `Upgrade` hoặc cơ chế khác được hỗ trợ riêng | Chat, cộng tác, realtime hai chiều |
| **SSE / EventSource** | Server → client | HTTP response dài, tự động reconnect theo client | HTTP streaming với `text/event-stream` | Thông báo, bảng điều khiển realtime một chiều |
| **Long polling** | Client yêu cầu; server đợi rồi trả | Mỗi request có thời hạn, lặp nhiều lần | HTTP bình thường với timeout đủ lớn | Hệ thống tương thích với HTTP request-response, fallback |

WebSocket sau handshake không còn là luồng HTTP response thông thường để áp dụng response buffering. SSE vẫn là HTTP response có các đoạn dữ liệu gửi dần, do đó buffering ở proxy đặc biệt quan trọng. Long polling là nhiều HTTP request khác nhau; mỗi lần client lại gửi request mới, có thể đi tới node khác sau load balancing.

Chọn cơ chế theo yêu cầu thật. Nếu chỉ cần thông báo từ server tới browser, SSE có thể đủ và dễ phối hợp với HTTP hơn. Nếu client và server liên tục trao đổi thông điệp hai chiều với độ trễ thấp, WebSocket phù hợp hơn. Dù chọn cách nào, cần quản lý authentication, resource limit, reconnect và khả năng phục hồi khi backend bị thay thế.

## 2. Kiến trúc Tomcat phía sau reverse proxy

Ví dụ ứng dụng `shop.war` triển khai dưới Context `/shop`, client truy cập:

```text
wss://app.example.test/shop/ws/chat
```

Trong mô hình TLS termination tại Nginx:

```mermaid
flowchart LR
    C[Browser] -->|WSS :443| P[Nginx hoặc load balancer]
    P -->|WS qua HTTP/1.1 :8080| T[Tomcat Connector]
    T --> W[WebSocket endpoint /shop/ws/chat]
    W --> S[Room service / event broker]
```

Với `wss://`, browser thiết lập TLS tới đầu mối công khai. Proxy có thể giải mã TLS rồi chuyển tiếp WebSocket qua kết nối HTTP nội bộ, hoặc mã hóa lại trên đường proxy → Tomcat theo chính sách hạ tầng. **`wss://` ở browser không chứng minh backend Tomcat đang dùng TLS.** Mỗi hop có bảo mật và cấu hình giao thức riêng.

Trong HTTP/1.1 WebSocket, proxy cần giữ request handshake hợp lệ rồi chuyển sang tunnel dữ liệu khi backend trả `101 Switching Protocols`. Với SSE hoặc long polling, proxy tiếp tục xử lý một HTTP response thông thường nhưng phải hỗ trợ thời gian chờ và truyền nội dung theo đúng mục đích.

### 2.1. Những ranh giới cần định nghĩa trước

- **Public origin:** scheme, Host, port và path mà người dùng thực sự truy cập.
- **TLS termination:** điểm nào sở hữu certificate và private key; tuyến backend có cần TLS/mTLS không.
- **Proxy chain:** những hop CDN, ingress, LB, Nginx/HAProxy và IP được phép kết nối Tomcat.
- **Tomcat Context:** ví dụ `/shop`, khác với đường dẫn endpoint `/ws/chat` bên trong Context.
- **Session/identity:** cookie, access token, principal và nguồn xác thực trong lần bắt tay.
- **Backend routing:** một kết nối đã được upgrade sẽ tiếp tục đi tới node nào; khi reconnect sẽ chọn node nào.
- **Timeout budget:** idle timeout của từng proxy, Tomcat/WebSocket và chính sách heartbeat.

Không bắt đầu bằng việc tăng tất cả timeout lên vô hạn. Trước hết phải biết kết nối kết thúc ở tầng nào và vì lý do gì.

## 3. HTTP/1.1 WebSocket handshake diễn ra thế nào?

Theo mô hình WebSocket của RFC 6455, client gửi HTTP/1.1 request có đề nghị chuyển giao thức:

```http
GET /shop/ws/chat HTTP/1.1
Host: app.example.test
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==
Sec-WebSocket-Version: 13
Origin: https://app.example.test
```

Khi endpoint và chính sách chấp nhận, server có thể trả:

```http
HTTP/1.1 101 Switching Protocols
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Accept: s3pPLMBiTxaQ9kYGzzhZRbK+xOo=
```

Các giá trị `Sec-WebSocket-Key` và `Sec-WebSocket-Accept` ở đây là ví dụ đã biết trong đặc tả giao thức, **không** phải credential hay session token. Server tính `Sec-WebSocket-Accept` từ key và chuỗi GUID do protocol quy định để xác nhận handshake phù hợp. Cơ chế đó không xác thực danh tính người dùng.

Sau mã `101`, cùng một kết nối TCP/TLS chuyển từ trao đổi HTTP headers sang trao đổi **WebSocket frames**. Client có thể gửi text/binary, server có thể chủ động gửi dữ liệu; giao thức còn có Ping, Pong và Close frames. Không phải mỗi WebSocket message là một HTTP request mới và proxy không được xử lý frame như một response HTTP body cần đọc đến `Content-Length`.

```mermaid
sequenceDiagram
    participant B as Browser
    participant P as Proxy
    participant T as Tomcat WebSocket endpoint
    B->>P: GET /shop/ws/chat + Upgrade websocket
    P->>T: HTTP/1.1 GET + Upgrade, Connection
    T-->>P: 101 Switching Protocols
    P-->>B: 101 Switching Protocols
    Note over B,T: Tunnel WebSocket được thiết lập
    B->>T: Text/binary frame qua proxy
    T-->>B: Text/binary frame qua proxy
    T-->>B: Ping hoặc data heartbeat
    B->>T: Pong hoặc phản hồi ứng dụng
    B->>T: Close frame khi đóng bình thường
```

### 3.1. Vì sao proxy phải chuyển tiếp `Upgrade` và `Connection`?

Trong HTTP/1.1, `Upgrade` và `Connection` là **hop-by-hop headers**: chúng mô tả kết nối tại từng hop, không phải end-to-end application metadata. Reverse proxy thông thường không tự chuyển tiếp chúng y nguyên. Để WebSocket upgrade hoạt động, proxy phải được cấu hình để tạo request upstream có đúng `Upgrade: websocket` và `Connection: Upgrade` khi phù hợp.

Đừng chỉ thêm `proxy_set_header Upgrade ...` rồi bỏ qua `Connection`, hay chỉ thêm `Connection` cho tất cả request mà không phân biệt có header Upgrade. Việc xử lý nên dành cho WebSocket endpoint và được xác nhận bằng response `101` cùng WebSocket message thực tế.

### 3.2. Mã `101` không phải response nghiệp vụ

`101 Switching Protocols` báo handshake thành công. Các mã khác thường chỉ ra lỗi trước khi WebSocket hình thành: `401`/`403` khi bị chặn xác thực hoặc authorization, `404` do sai path/context, `400` do request handshake không hợp lệ, hoặc `502`/`504` từ proxy vì không kết nối được backend hay hết timeout. Không nên chẩn đoán mọi mã không phải `101` bằng cách tăng `proxy_read_timeout`.

### 3.3. HTTP/2 và HTTP/3 không tự động giống HTTP/1.1 Upgrade

HTTP/1.1 WebSocket sử dụng `Connection: Upgrade`. HTTP/2 không dùng các hop-by-hop headers này như HTTP/1.1; có cơ chế **extended CONNECT** cho WebSocket theo RFC 8441 khi cả client, proxy và server hỗ trợ. Hỗ trợ thực tế phụ thuộc phiên bản browser, proxy, Connector và nền tảng triển khai. Không giả định một listener bật HTTP/2 đã tự xử lý WebSocket qua extended CONNECT.

Một triển khai hoàn toàn hợp lệ có thể phục vụ trang HTML/API bằng HTTP/2 ở phía browser nhưng tạo WebSocket qua **HTTP/1.1 Upgrade** ở một kết nối khác, đồng thời proxy dùng HTTP/1.1 ở upstream. Hãy kiểm tra protocol/handshake thực tế từng hop thay vì áp dụng cấu hình `Upgrade` một cách máy móc lên mọi HTTP/2 request.

## 4. Cấu hình Nginx cho WebSocket đến Tomcat

Ví dụ minh họa đặt Tomcat tại hai backend nội bộ `10.0.0.21:8080` và `10.0.0.22:8080`, Nginx làm public TLS edge cho `app.example.test`. Các IP ở dải `10.0.0.0/8` chỉ là ví dụ; trong môi trường thật, cần quản lý network policy và danh sách backend cụ thể.

```nginx
http {
    # map nằm ở http context, không nằm trong location.
    map $http_upgrade $connection_upgrade {
        default upgrade;
        ''      close;
    }

    upstream tomcat_websocket {
        server 10.0.0.21:8080;
        server 10.0.0.22:8080;
    }

    server {
        listen 443 ssl;
        server_name app.example.test;
        ssl_certificate     /etc/nginx/tls/fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/private.key;

        location /shop/ws/ {
            proxy_pass http://tomcat_websocket;
            proxy_http_version 1.1;

            proxy_set_header Upgrade    $http_upgrade;
            proxy_set_header Connection $connection_upgrade;

            proxy_set_header Host              $host;
            proxy_set_header X-Forwarded-Host  $host;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_set_header X-Forwarded-Port  443;

            # Ví dụ Nginx là public edge: ghi đè XFF do client tự gửi.
            proxy_set_header X-Forwarded-For $remote_addr;

            proxy_connect_timeout 5s;
            proxy_read_timeout    75s;
            proxy_send_timeout    75s;
        }
    }
}
```

Đây là **đoạn cấu hình học tập**, không phải `nginx.conf` production hoàn chỉnh. Nó cần được kết hợp với cấu hình TLS, HTTP→HTTPS, default host denial, security headers, logging, health check, giới hạn kết nối và network access control của tổ chức. `map` chỉ xuất hiện một lần trong `http` context. Nếu triển khai qua file trong `conf.d` được include ngay trong `http`, cần bỏ lớp `http { ... }` bọc ngoài theo cấu trúc thực tế.

### 4.1. Giải thích các dòng then chốt

| Cấu hình Nginx | Vai trò | Lỗi thường gặp |
|---|---|---|
| `proxy_http_version 1.1` | Dùng HTTP/1.1 tới backend để hỗ trợ upgrade thông dụng | Backend nhận request thiếu semantics upgrade khi cấu hình/proxy không phù hợp |
| `proxy_set_header Upgrade $http_upgrade` | Chuyển đề nghị upgrade của client | Tomcat chỉ thấy HTTP GET thông thường |
| `proxy_set_header Connection $connection_upgrade` | Đặt `Connection: Upgrade` khi có đề nghị nâng giao thức | Proxy không chuyển vào chế độ tunnel đúng |
| `proxy_pass http://tomcat_websocket` | Chuyển endpoint tới upstream Tomcat | Đổi path sai khi thêm URI suffix hoặc rewrite |
| `proxy_read_timeout 75s` | Giới hạn khoảng im lặng giữa các lần đọc từ upstream | Kết nối bị cắt sau một khoảng không có dữ liệu server→proxy |
| `proxy_send_timeout 75s` | Giới hạn khoảng thời gian giữa các lần gửi dữ liệu tới upstream | Tắc nghẽn upload/message khi backend không nhận dữ liệu |
| `X-Forwarded-Proto $scheme` | Chuyển external scheme nếu Nginx là TLS edge | Tomcat nghĩ browser dùng HTTP thay vì HTTPS |

Trong `location /shop/ws/`, lệnh `proxy_pass` **không có phần URI path** sau upstream nên request `/shop/ws/chat` được chuyển với đường dẫn tương ứng. Nếu thêm slash hoặc một URI path vào `proxy_pass`, quy tắc thay thế path của Nginx có thể thay đổi. Khi ứng dụng Tomcat được deploy ở Context `/shop`, endpoint WebSocket `/ws/chat` sẽ được truy cập từ browser tại `/shop/ws/chat`.

### 4.2. Biến `$connection_upgrade` khác gì `Connection: upgrade` cố định?

`map` cho phép phân biệt request có `Upgrade` với request thông thường. Điều này quan trọng nếu location hoặc config được tái sử dụng: không nên gắn `Connection: Upgrade` vào mọi request HTTP. Header `Upgrade` do client cung cấp không phải tín hiệu xác thực; Tomcat và ứng dụng vẫn phải xác minh phương thức, version, Origin/auth và WebSocket handshake hợp lệ.

### 4.3. Chỉ tin `X-Forwarded-*` khi proxy là ranh giới đáng tin

Trong ví dụ, Nginx là **public edge** nên chủ động ghi đè `X-Forwarded-For` bằng TCP client IP mà Nginx thấy. Nếu Nginx ở sau một CDN hoặc LB, `$remote_addr` có thể là IP của hop trước chứ không phải end user. Khi đó phải cấu hình trusted proxy/real IP có kiểm soát, không lấy giá trị `X-Forwarded-For` đầu tiên do Internet client tự gửi.

Với Tomcat, dùng Connector `proxyName`/`proxyPort`/`scheme` cho origin cố định hoặc `RemoteIpValve`/Filter với danh sách peer tin cậy; tránh để nhiều tầng cùng diễn giải headers trái nhau. Việc forwarded scheme là `https` không tự làm kết nối proxy→Tomcat trở thành TLS. Nếu backend nằm ngoài vùng mạng tin cậy, xem xét TLS re-encryption hoặc mTLS thật.

## 5. Reverse proxy khác và load balancer: nguyên tắc chung

Nginx không phải lựa chọn duy nhất. HAProxy, Apache HTTP Server, cloud load balancer hoặc ingress controller có thể hỗ trợ WebSocket proxying, nhưng syntax và hành vi có thể khác nhau. Những yêu cầu phải xác nhận trong tài liệu của đúng sản phẩm và phiên bản gồm:

1. Listener nhận TLS và định tuyến hostname/path tới backend Tomcat chính xác.
2. Handshake HTTP/1.1 Upgrade được chuyển tiếp đúng, hoặc có cơ chế extended CONNECT tương ứng khi toàn bộ đường đi hỗ trợ.
3. Sau `101`, hai chiều traffic được tunnel, không buffer/đọc frame theo quy tắc HTTP body cũ.
4. Connection timeout **sau upgrade** có thể khác timeout xử lý HTTP thông thường.
5. Có giới hạn kết nối đồng thời, khả năng đóng/drain backend và cách ứng dụng nhận biết mất kết nối.
6. Health check dùng endpoint HTTP readiness riêng, không kỳ vọng mỗi probe mở một WebSocket lâu dài.
7. Access log, metric và debug tooling thể hiện được kết nối đã upgrade.

Với HAProxy ở mode HTTP, có thể dùng timeout dành cho tunnel, thường thông qua `timeout tunnel` trong cấu hình phù hợp. Với Nginx, `proxy_read_timeout` đặc biệt quan trọng; với cloud LB, có thể có **idle timeout của listener** không nằm trong file Tomcat/Nginx. Đừng copy con số timeout giữa các sản phẩm mà không đọc semantics của chúng.

### 5.1. Health check không phải WebSocket handshake

Một backend có thể trả `200` cho `/health/ready` nhưng vẫn bị lỗi WebSocket vì mapping `/ws/chat` sai, thiếu endpoint class, auth handshake bị chặn hoặc proxy không chuyển header Upgrade. Vì vậy, release gate nên có **hai loại kiểm tra**: HTTP readiness để quyết định node có nhận traffic hay không; và smoke test WebSocket mở kết nối, gửi/nhận một message rồi đóng đúng cách.

## 6. Tomcat xử lý WebSocket như thế nào?

Tomcat cung cấp WebSocket server implementation theo phiên bản Servlet/Jakarta tương ứng. Ứng dụng định nghĩa WebSocket endpoint, container thực hiện handshake và quản lý connection/session WebSocket. Đối với Tomcat 9, package API điển hình là `javax.websocket.*`; Tomcat 10+ dùng `jakarta.websocket.*`. Không trộn hai namespace hoặc đóng gói API/implementation không tương thích với container.

Ví dụ endpoint echo sử dụng Jakarta WebSocket:

```java
package com.example.shop.ws;

import jakarta.websocket.OnMessage;
import jakarta.websocket.OnOpen;
import jakarta.websocket.Session;
import jakarta.websocket.server.ServerEndpoint;
import jakarta.websocket.server.ServerEndpointConfig;

@ServerEndpoint(value = "/ws/echo",
        configurator = EchoEndpoint.OriginCheck.class)
public class EchoEndpoint {

    public static class OriginCheck
            extends ServerEndpointConfig.Configurator {
        @Override
        public boolean checkOrigin(String origin) {
            // Ví dụ cho một public origin duy nhất.
            return "https://app.example.test".equals(origin);
        }
    }

    @OnOpen
    public void onOpen(Session session) {
        session.setMaxIdleTimeout(120_000L);
        session.setMaxTextMessageBufferSize(64 * 1024);
    }

    @OnMessage
    public String onMessage(String message) {
        return message;
    }
}
```

Giả sử class này được deploy trong `shop.war` tại Context `/shop`, browser có thể kết nối tới `wss://app.example.test/shop/ws/echo`. **Path trong annotation là đường dẫn bên trong webapp**, không bao gồm context path `/shop`.

Đây là endpoint minh họa tối giản, **không phải tính năng echo public đã bảo vệ đầy đủ**. Origin allowlist trong ví dụ chỉ kiểm tra một tín hiệu từ browser; nó không xác thực user và không bảo vệ trước non-browser client có thể tự khai Origin. Một ứng dụng production cần thực hiện authentication/authorization khi handshake và theo từng loại message nhạy cảm, kiểm soát kích thước/nội dung thông điệp, tần suất gửi, lỗi, close và tài nguyên. Nếu có client không phải browser hoặc nhiều public origins, chính sách Origin phải được thiết kế rõ ràng; không sửa bằng cách cho phép mọi Origin vô điều kiện.

### 6.1. Client browser mẫu

```javascript
const url = "wss://app.example.test/shop/ws/echo";
const socket = new WebSocket(url);

socket.addEventListener("open", () => {
  console.log("WebSocket open");
  socket.send("hello");
});

socket.addEventListener("message", (event) => {
  console.log("Server replied:", event.data);
});

socket.addEventListener("close", (event) => {
  console.log("WebSocket closed", event.code, event.reason);
  // Production client có thể dùng reconnect có giới hạn + backoff.
});

socket.addEventListener("error", () => {
  console.warn("WebSocket transport error");
});
```

JavaScript browser WebSocket API không cho đặt tùy ý mọi HTTP header trong handshake như một HTTP client thông thường. Cookie có thể được browser gửi theo chính sách cookie của origin/path và các ràng buộc bảo mật; subprotocol cũng là cơ chế có quy tắc riêng, **không mặc nhiên là kênh an toàn để truyền access token**. Tránh đặt token nhạy cảm trong URL query vì URL dễ bị ghi vào access logs hoặc công cụ quan sát.

### 6.2. WebSocket session không phải HttpSession

`jakarta.websocket.Session` đại diện cho WebSocket connection đang mở. Nó khác `jakarta.servlet.http.HttpSession` của ứng dụng. WebSocket connection có thể dùng cookie hoặc identity được xác thực khi bắt tay, nhưng container không tự biến mọi thuộc tính của `HttpSession` thành shared realtime state cho mọi node.

Sau handshake, **không có một Servlet Filter chain HTTP chạy lại cho từng WebSocket frame** như với từng HTTP request. Quyền cần kiểm tra phù hợp khi kết nối, và authorization cho từng message nghiệp vụ phải được thực hiện trong endpoint/service. Nếu user logout hoặc bị thu hồi quyền trong lúc socket vẫn mở, phải có chính sách đóng/không chấp nhận message mới; việc invalidating HttpSession không nên bị xem như bảo đảm mọi WebSocket đang mở lập tức bị hủy.

### 6.3. Thread và bộ nhớ

Một WebSocket idle không nhất thiết giữ một Servlet worker thread riêng liên tục, nhưng nó vẫn chiếm socket, memory, session state và tài nguyên trong Connector/proxy. Callback `@OnMessage` có thể chạy trên thread do container quản lý. Không dùng blocking database/HTTP call kéo dài trong callback mà không kiểm soát queue, timeout và Executor; không tự tạo một thread cho mỗi kết nối.

Nếu broadcast tới hàng nghìn client, cần xử lý slow consumers và backpressure. Việc duy trì một danh sách `Session` trong static `HashSet` không thread-safe có thể gây race hoặc rò rỉ kết nối sau deploy; dùng registry concurrent có lifecycle rõ, cleanup khi close/error và giới hạn outbound queue.

## 7. Timeout: phân biệt tổng thời gian và khoảng im lặng

Một kết nối WebSocket có thể mở nhiều giờ, nhưng proxy có thể đóng nó do **không thấy dữ liệu trong một khoảng ngắn hơn**. Đây thường là idle timeout, không phải giới hạn tổng thời gian từ lúc bắt tay.

| Tầng | Ví dụ timeout | Điều nó thường đo | Hậu quả khi vượt |
|---|---|---|---|
| Browser/client hoặc SDK | Connection/heartbeat deadline | Không nhận heartbeat/ack hoặc mạng bị ngắt | Client coi kết nối mất và thử reconnect |
| Public LB/CDN | Idle connection timeout | Không có traffic theo chính sách listener | LB đóng kết nối đang mở |
| Nginx `proxy_read_timeout` | Khoảng cách giữa các lần đọc từ upstream | Tomcat không gửi dữ liệu trong một khoảng | Proxy đóng tunnel |
| Nginx `proxy_send_timeout` | Khoảng cách giữa các lần ghi tới upstream | Upstream chậm/không nhận dữ liệu từ proxy | Proxy báo lỗi/đóng kết nối |
| Tomcat WebSocket `Session` idle timeout | Thời gian không hoạt động theo quy tắc implementation | Phiên WebSocket quá lâu không có hoạt động phù hợp | Container có thể đóng session |
| Application heartbeat timeout | Không nhận Pong hoặc message heartbeat đúng hạn | Client/network/backend không phản hồi | Ứng dụng chủ động đóng và cleanup |

Không gán một timeout rất lớn ở một tầng rồi bỏ qua các tầng khác. Một tuyến có thời gian chờ thấp nhất sẽ quyết định hành vi nhiều trường hợp. Cần ghi rõ **timeout nào là idle**, timeout nào là thời hạn toàn request, timeout nào được reset khi có dữ liệu và timeout nào áp dụng sau nâng giao thức.

### 7.1. Ping/Pong và heartbeat

WebSocket có Ping/Pong control frames ở tầng protocol. Server có thể gửi Ping, client WebSocket stack có thể tự trả Pong theo quy tắc giao thức. Browser JavaScript WebSocket API **không có phương thức trực tiếp tạo protocol Ping frame**. Nếu muốn application-level heartbeat từ browser, cần thiết kế một message riêng như `{"type":"ping"}` và cơ chế trả lời/timeout ở server.

Một nguyên tắc vận hành là heartbeat interval **ngắn hơn đáng kể** so với idle timeout nhỏ nhất trên đường đi, đồng thời có khoảng dung sai khi mạng chậm. Ví dụ nếu proxy có khoảng chờ đọc từ upstream là 75 giây, server có thể gửi heartbeat mỗi 20–30 giây tùy môi trường. Đây là con số **minh họa**, không phải cấu hình bắt buộc. Heartbeat phải được phát đi thực sự; chỉ ghi biến `lastHeartbeat` trong Java không làm byte nào đi qua proxy.

Nếu chỉ client gửi heartbeat lên server mà server không gửi dữ liệu/Ping trở lại, một proxy có timeout theo chiều **đọc từ upstream** vẫn có thể coi upstream im lặng và đóng kết nối. Cần kiểm tra cách mỗi proxy tính hoạt động và hướng dữ liệu mà heartbeat đi qua.

### 7.2. Reconnect không nên tức thời vô hạn

Khi kết nối bị cắt, client thường cần kết nối lại. Nếu 50.000 browser cùng retry ngay lập tức khi một node restart, hệ thống có thể bị **thundering herd**: các handshake TLS/HTTP và kiểm tra auth đổ dồn vào backend mới. Dùng exponential backoff có jitter, đặt giới hạn số lần thử hoặc thời gian tối đa, và dừng retry khi người dùng logout hoặc không còn quyền.

Ví dụ chiến lược client (mang tính khái niệm):

```javascript
const maxDelayMs = 30_000;
let failures = 0;

function reconnectDelay() {
  const exponential = Math.min(maxDelayMs, 1000 * 2 ** failures);
  failures += 1;
  return Math.floor(exponential * (0.5 + Math.random() * 0.5));
}

function resetAfterHealthyConnection() {
  failures = 0;
}
```

Đây chỉ là phần tính delay, không phải bộ reconnect hoàn chỉnh. Trong production cần xử lý trạng thái online/offline, đóng tab, login/logout, refresh credential, duplicate messages và session resume. Một lần `open` thành công chưa chứng minh luồng dữ liệu đã khỏe; có thể reset backoff sau khi nhận một heartbeat/ack hợp lệ.

## 8. WSS, TLS termination, origin và bảo mật

Trang được tải qua HTTPS thường nên dùng `wss://`, không dùng `ws://` đến public endpoint: browser có thể chặn mixed content và dữ liệu sẽ không được bảo vệ trên Internet. Nếu TLS kết thúc tại reverse proxy, kiểm tra certificate/SNI đúng hostname public; tuyến proxy → Tomcat cũng phải được bảo vệ theo threat model.

Với WebSocket, handshake bắt đầu bằng HTTP nên có thể mang cookie theo policy của browser. Điều này tạo rủi ro **Cross-Site WebSocket Hijacking (CSWSH)** nếu server chỉ dựa vào cookie mà bỏ qua Origin và các kiểm soát liên quan. Cần:

- Kiểm tra `Origin` theo allowlist các origin được cho phép cho browser client; phân biệt scheme, host và port.
- Không coi Origin header do non-browser client gửi là bằng chứng danh tính; xác thực bằng session/token/cơ chế đáng tin tương ứng.
- Có chính sách CSRF-like rõ cho WebSocket handshake nếu sử dụng cookie authentication.
- Kiểm tra quyền theo từng endpoint, room/topic, tài nguyên và message thao tác; không mặc định mọi user đang login được subscribe mọi dữ liệu.
- Kiểm soát cookie `Secure`, `HttpOnly`, `SameSite` theo kiến trúc, không tiết lộ token qua query string/log.
- Giới hạn message size, frame rate, kết nối mới trên mỗi tài khoản/IP, số subscription và outbound queue.
- Xử lý input JSON/binary không tin cậy; không đưa dữ liệu user vào command, SQL hay HTML mà thiếu kiểm soát phù hợp.
- Tránh đưa debug endpoints hoặc WebSocket admin channels ra Internet khi không cần.

**WebSocket không tuân theo cơ chế CORS preflight của `fetch()` theo cùng cách**, nên chỉ bật một cấu hình CORS cho REST API không chứng minh WebSocket được bảo vệ. Origin validation, authentication, authorization và hạn mức tài nguyên cần được kiểm thử riêng.

### 8.1. Client IP và forwarded headers

Nếu backend dùng IP để rate-limit handshake, cần biết địa chỉ client qua chuỗi proxy đáng tin (`RemoteIpValve`/chính sách LB), không lấy phần tử trái nhất của `X-Forwarded-For` do client tự khai. Đồng thời, IP không phải identity của user: NAT, VPN, mobile networks và CDN có thể chia sẻ địa chỉ hoặc thay đổi trong thời gian phiên tồn tại.

### 8.2. WebSocket subprotocol và extensions

Handshake có thể dùng `Sec-WebSocket-Protocol` để thỏa thuận subprotocol ứng dụng và `Sec-WebSocket-Extensions` để thỏa thuận extensions như compression nếu được hỗ trợ. Proxy cần chuyển header phù hợp, nhưng không được tự gán subprotocol không được client/endpoint chấp nhận. Compression làm tăng độ phức tạp và áp lực CPU/memory, có thể gây rủi ro với payload nhạy cảm; cần chính sách rõ ràng và thử tải thực tế.

## 9. SSE: kết nối dài nhưng không sử dụng Upgrade

SSE không đổi sang WebSocket protocol. Client gọi HTTP GET, server trả `Content-Type: text/event-stream` và **giữ response mở**, lần lượt ghi các event dưới dạng UTF-8 text:

```http
HTTP/1.1 200 OK
Content-Type: text/event-stream; charset=utf-8
Cache-Control: no-cache, no-transform

: heartbeat

id: 842
event: status
data: {"online":true}

```

Dòng trống kết thúc một event. Dòng bắt đầu bằng `:` là comment, có thể dùng làm heartbeat để giữ tuyến proxy còn hoạt động khi không có sự kiện nghiệp vụ. Nếu server phát `id`, EventSource client có thể gửi `Last-Event-ID` khi reconnect; **server phải tự triển khai replay/cursor** nếu cần không mất event. `Last-Event-ID` không tự tạo message durability.

Browser client đơn giản:

```javascript
const events = new EventSource("/shop/events/status");

events.addEventListener("status", (event) => {
  const payload = JSON.parse(event.data);
  console.log("Online:", payload.online);
});

events.addEventListener("error", () => {
  console.warn("SSE disconnected; browser may reconnect");
});
```

Với SSE, một lỗi rất điển hình là **proxy buffering**: Tomcat đã flush từng event nhưng Nginx giữ dữ liệu trong buffer và chỉ gửi cả cụm sau vài giây/phút. Cấu hình route SSE riêng:

```nginx
location /shop/events/ {
    proxy_pass http://tomcat_websocket;
    proxy_http_version 1.1;
    proxy_set_header Host              $host;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_set_header X-Forwarded-For   $remote_addr;

    proxy_buffering off;
    proxy_cache off;
    proxy_read_timeout 90s;
}
```

`proxy_buffering off` và `proxy_cache off` ở đây phục vụ **SSE**, không phải điều kiện thay thế `Upgrade` cho WebSocket. Một số triển khai gửi `X-Accel-Buffering: no` từ ứng dụng để yêu cầu Nginx tắt buffering theo response; hiệu lực phụ thuộc Nginx và cấu hình có cho phép header này hay không. Nên kiểm tra các event tới browser **ngay sau khi server flush** thay vì chỉ kiểm tra response có `200`.

Các vấn đề SSE còn bao gồm giới hạn kết nối per-origin của browser khi dùng HTTP/1.1, idle timeout của proxy, authentication cookies, cache của CDN và reconnect khi backend deploy. HTTP/2 có thể thay đổi cách multiplex nhưng không giải quyết tất cả giới hạn tài nguyên phía server.

## 10. Long polling: nhiều request chờ, không phải một WebSocket

Long polling có quy trình:

1. Client gửi `GET /shop/notifications/poll?cursor=421`.
2. Tomcat chờ có event mới hoặc tới request deadline; một Servlet async có thể giải phóng worker trong thời gian chờ.
3. Khi có event, server trả JSON cùng cursor mới; nếu không có event có thể trả `204 No Content` theo contract.
4. Client gửi request kế tiếp với cursor mới, có retry/backoff và cancellation khi logout.

```mermaid
sequenceDiagram
    participant C as Browser
    participant P as Proxy
    participant T as Tomcat async servlet
    C->>P: GET /poll?cursor=421
    P->>T: HTTP request
    Note over T: Giữ request trong async mode, chờ event
    T-->>P: 200 + events + cursor=422
    P-->>C: JSON response
    C->>P: GET /poll?cursor=422
    P->>T: HTTP request
    Note over T: Không có event tới deadline
    T-->>P: 204 No Content
    P-->>C: 204 No Content
```

Long polling vẫn chịu các timeout HTTP thông thường. Nếu ứng dụng chờ tối đa 25 giây, cần đảm bảo proxy/LB/client không đóng sau 10 giây do cấu hình thiếu hợp lý. Nhưng cũng không kéo request vô hạn: `AsyncContext.setTimeout()` giúp giới hạn thời gian sống request phía Servlet, và khi client/người dùng hủy request cần cleanup listener/registration của event source.

Với long polling, mỗi lần poll có thể tới Tomcat node khác; nếu sự kiện chỉ nằm trong queue trong bộ nhớ node A nhưng request kế tiếp tới B, client có thể bỏ lỡ dữ liệu. Nên dùng cursor và event source chung hoặc giải pháp routing có chủ đích. Không coi sticky session là bảo đảm durability của message.

## 11. Quản lý số kết nối và tài nguyên của Tomcat

Một hệ thống có 1.000 HTTP request/giây không thể được đánh giá giống hệ thống giữ 100.000 WebSocket connections idle. Với kết nối dài, cần theo dõi **concurrency** chứ không chỉ request rate:

- Giới hạn open connections của Connector và listener/proxy (`maxConnections` cùng các cài đặt liên quan theo phiên bản).
- Worker thread pool và các callback xử lý thông điệp; số connection mở không đồng nghĩa số worker thread đang bận.
- File descriptors/sockets của OS, `ulimit`, ephemeral ports và capacity của proxy/LB.
- Bộ nhớ mỗi WebSocket session, user state, subscription, text/binary buffers và TLS state khi terminate TLS.
- CPU dùng cho handshake, JSON parsing, TLS, compression và broadcast fan-out.
- Các outbound queues cho slow clients; không để một client chậm giữ vô hạn message trong heap.
- DB/HTTP client pool nếu xử lý message gọi dependency; không giữ worker chờ I/O lâu mà không giới hạn.

### 11.1. Phân biệt worker bận và socket đang mở

Với NIO/NIO2 Connector, nhiều kết nối có thể đang idle mà không giữ mỗi kết nối một worker thread chạy mã ứng dụng liên tục. Nhưng các kết nối vẫn tiêu thụ socket và memory; khi một số lượng lớn client đồng thời gửi message, worker/executor và dependency pool có thể bão hòa. Vì vậy, đo cả **open connections**, **active message processing**, **queue depth** và **message latency**.

`maxThreads` không phải giới hạn số WebSocket connections theo phép bằng nhau một-một. Và việc `currentThreadsBusy` thấp không chứng minh proxy/OS vẫn còn khả năng nhận thêm 10.000 WebSocket sessions.

### 11.2. Ước tính sức chứa và backpressure

Không chọn capacity bằng số connection quảng cáo trong một benchmark khác. Thử tải cần mô phỏng:

- Tỷ lệ kết nối mới/giây và thời gian TLS handshake.
- Tỷ lệ idle connections và phần trăm client đang gửi message.
- Kích thước message, fan-out trung bình, tần suất heartbeat.
- Số backend, định tuyến session và thời gian restart/drain.
- Network RTT, packet loss, mobile reconnect và thời gian offline.
- Slow clients, outbound buffering và tình huống một backend mất khỏi cụm.

Khi quá tải, phải có chính sách từ chối kết nối mới, giới hạn subscription, giảm tần suất update hoặc đóng client quá chậm theo cách ứng dụng cho phép; **không** chỉ tăng heap hoặc đặt queue vô hạn.

## 12. Cân bằng tải WebSocket qua nhiều Tomcat node

Một connection WebSocket đã upgrade là đường dữ liệu hai chiều gắn với **một backend được chọn tại handshake** trong suốt thời gian kết nối đó còn sống. LB không thể tự cắt message stream rồi gửi một nửa message tới Tomcat khác như chia request HTTP độc lập. Nếu backend chết, socket bị ngắt; client phải reconnect và có thể được phân phối tới node mới.

```mermaid
flowchart TD
    C1[Client A] --> LB[Load balancer]
    C2[Client B] --> LB
    LB -->|WebSocket A| N1[Tomcat 1]
    LB -->|WebSocket B| N2[Tomcat 2]
    N1 --> PUB[Shared pub/sub hoặc event broker]
    N2 --> PUB
    PUB --> DB[(Durable event/data store khi cần)]
```

Nếu room chat được lưu trong `static Map<String, List<Session>>` ở Tomcat 1, node 2 không tự biết các connection đó. Muốn broadcast tới mọi node, cần event broker/pub-sub, shared presence hoặc lớp messaging phân tán phù hợp. Nếu thông điệp không được phép mất, bổ sung durable store, message IDs, ack và replay theo yêu cầu. Một pub/sub chỉ phát sự kiện tức thời không bảo đảm giao dịch hay delivery exactly-once.

### 12.1. Sticky session giúp gì và không giúp gì?

Session affinity có thể giúp các HTTP request liên quan tiếp tục tới node giữ `HttpSession` cục bộ, đặc biệt khi handshake WebSocket cần thông tin login từ session đó. Nhưng **một WebSocket đã mở vốn đã gắn với một backend**; sticky session không làm kết nối đó tự dịch chuyển an toàn khi backend bị remove.

Sticky routing cũng không thay thế session replication/shared store. Sau node failure, client reconnect qua LB có thể tới node khác và mất trạng thái. Cần kiểm tra authentication, room subscriptions và resume cursor trên node mới.

### 12.2. Phân phối tải không chỉ theo request rate

Round robin theo **số handshake mới** có thể tạo phân phối số connection khác với CPU/message throughput, bởi một client có thể idle cả ngày trong khi client khác phát dữ liệu liên tục. LB có thể có thuật toán least connections hoặc trọng số capacity, nhưng lựa chọn còn phụ thuộc sản phẩm, health, sticky sessions và workload. Cần xem metric active WS connections theo node, message throughput và memory/CPU để điều chỉnh, không giả định thuật toán nào luôn tối ưu.

## 13. Draining và rolling deployment không làm mất kết nối đột ngột

Khi triển khai WAR/Tomcat version mới, một backend có thể chứa hàng chục nghìn WebSocket connections đang mở. Nếu chỉ `systemctl stop tomcat` ngay, những client đó mất socket và có thể cùng reconnect tạo tải đột biến. Quy trình graceful deployment cần được thiết kế:

1. Chuyển node sang **not-ready/draining** tại LB để ngừng nhận connection và handshake mới.
2. Giữ những connection đang mở theo drain window, nhưng cần có giới hạn tối đa theo SLO.
3. Thông báo client chuẩn bị reconnect khi protocol ứng dụng hỗ trợ; không gửi thông báo mới tới client đã không còn nhận được.
4. Đóng WebSocket bằng Close frame/codes hợp lệ và cleanup subscription khi thời hạn drain đến; thông thường dùng trạng thái restart phù hợp (ví dụ code `1001 Going Away`) khi ứng dụng/implementation cho phép.
5. Chờ active connection giảm tới ngưỡng cho phép; nếu buộc force stop, cần giám sát hậu quả.
6. Khởi động version mới, health + WebSocket smoke test, đưa vào pool rồi theo dõi reconnection rate.

```mermaid
sequenceDiagram
    participant LB as Load balancer
    participant O as Old Tomcat
    participant C as Browser
    participant N as New Tomcat
    LB->>O: Mark draining (không handshake mới)
    O-->>C: App event: server restarting (nếu hỗ trợ)
    O-->>C: WebSocket Close (1001 Going Away)
    C-->>C: Backoff + jitter
    LB->>N: Node mới đạt readiness + WS smoke test
    C->>LB: Reconnect WebSocket
    LB->>N: New handshake
    N-->>C: 101 Switching Protocols
    C->>N: Resubscribe, resume cursor
```

**Connection draining không có nghĩa chuyển trực tiếp một TCP/WebSocket session đang mở sang node khác.** Nếu cần bảo toàn state, thiết kế resume token/cursor, idempotency, duplicate handling và dữ liệu lưu ngoài connection. Không dùng raw session ID của WebSocket như định danh bền vững cho giao dịch nghiệp vụ.

### 13.1. Trạng thái khôi phục sau reconnect

Client sau reconnect nên:

- Xác thực lại/refresh credential theo chính sách và kiểm tra account còn quyền.
- Đăng ký lại room/topic/subscription được phép.
- Gửi last processed message ID hoặc cursor nếu ứng dụng hỗ trợ replay.
- Không nhân đôi một thao tác có side effect nếu ack của request cũ bị mất; dùng message ID và idempotency key.
- Xử lý event đến sai thứ tự hoặc có duplicate theo contract hệ thống.

Nếu app không có cơ chế replay, phải ghi rõ giới hạn “best effort realtime” thay vì quảng bá rằng mọi message được đảm bảo nhận đủ chỉ nhờ WebSocket.

## 14. Mã đóng kết nối và cách đọc lỗi

WebSocket có Close control frame kèm mã trạng thái ở những tình huống phù hợp. Một số mã thường được quan sát:

| Close code | Ý nghĩa phổ biến | Ghi chú |
|---|---|---|
| `1000` | Normal Closure | Client/server đóng chủ đích, không phải lỗi |
| `1001` | Going Away | Browser rời trang hoặc server rời dịch vụ/restart |
| `1002` | Protocol Error | Khung giao thức không hợp lệ hoặc vi phạm protocol |
| `1008` | Policy Violation | Ứng dụng từ chối vì policy/authorization theo contract |
| `1009` | Message Too Big | Message vượt giới hạn được cho phép |
| `1011` | Internal Error | Server gặp tình trạng không thể hoàn tất yêu cầu |
| `1006` | Abnormal Closure (quan sát tại client/API) | **Không được gửi** dưới dạng close code trong Close frame; thường cho biết kết nối mất mà không có Close hợp lệ |

Đừng gắn tất cả `1006` với “Tomcat bị crash”. LB idle timeout, proxy reload, kết nối mạng mobile bị mất, firewall, failover hoặc client browser bị đóng cũng có thể dẫn tới hiện tượng này. Cần đối chiếu close timestamp, proxy logs, Tomcat logs, backend health và heartbeat metrics.

## 15. Kiểm thử handshake từ ngoài vào và từng backend

### 15.1. Thử bằng một WebSocket client thật

Có thể dùng các công cụ như `wscat` hoặc `websocat` nếu đã cài và được phép dùng trong môi trường kiểm thử:

```bash
# Ví dụ: WebSocket client CLI đã được cài trước.
wscat -c wss://app.example.test/shop/ws/echo

# Hoặc dùng websocat nếu môi trường đã có công cụ.
websocat wss://app.example.test/shop/ws/echo
```

Thử gửi `hello`, xác nhận endpoint echo trả về `hello`, giữ connection idle đủ lâu để vượt khoảng thời gian lỗi thường xảy ra, rồi thử close/reconnect. Với endpoint có auth, cần sử dụng credential test qua phương thức được thiết kế và được bảo vệ; không dán production token vào câu lệnh lưu shell history.

### 15.2. curl chỉ kiểm tra handshake HTTP/1.1, không thay WebSocket client

Để kiểm tra proxy chuyển header Upgrade, có thể gửi một handshake theo RFC 6455:

```bash
curl --http1.1 -i -N --max-time 5 \
  -H 'Connection: Upgrade' \
  -H 'Upgrade: websocket' \
  -H 'Sec-WebSocket-Version: 13' \
  -H 'Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==' \
  -H 'Origin: https://app.example.test' \
  https://app.example.test/shop/ws/echo
```

Với endpoint cho phép thử nghiệm và handshake hợp lệ, có thể thấy `101 Switching Protocols`. Tuy nhiên `curl` như trên **không gửi/nhận và parse WebSocket frames như một client WebSocket đầy đủ**. Lệnh có thể kết thúc vì `--max-time` sau khi nhận `101`, nên exit code timeout không nhất thiết chứng minh handshake thất bại; cần đọc HTTP response đầu tiên. Không coi công cụ này là kiểm chứng end-to-end thay cho test gửi/nhận message.

### 15.3. Xem từng hop, không chỉ hostname public

Nếu public handshake lỗi, so sánh theo các lớp được phép truy cập:

1. Public `wss://` qua CDN/LB/Nginx; xác nhận DNS, TLS certificate/SNI và HTTP status.
2. Nginx access/error log: request có Upgrade, upstream status và upstream node nào được chọn.
3. Tomcat access log và application log: endpoint có nhận handshake, `@OnOpen` có chạy không.
4. Kiểm tra trực tiếp backend trong mạng staging/diagnostic nếu được phép; không mở backend ra Internet để thử.
5. Kiểm tra gửi message, nhận response, idle timeout, close code và reconnect sau drain.

Khi cần định tuyến tới một public edge IP cụ thể mà giữ hostname/SNI, `curl --resolve` có thể hỗ trợ kiểm tra TLS/HTTP, nhưng không biến một kết nối WebSocket thành phép thử một backend bên trong LB. Cần route test hoặc khả năng chọn backend rõ ràng từ hạ tầng.

## 16. Kiểm thử SSE và long polling qua proxy

SSE cần xác nhận **thời điểm event đến**, không chỉ mã trạng thái `200`:

```bash
# --no-buffer giúp curl hiển thị dữ liệu khi nhận được.
curl -N --fail --silent --show-error \
  -H 'Accept: text/event-stream' \
  https://app.example.test/shop/events/status
```

Nếu server ghi một heartbeat/event mỗi 20 giây mà terminal không hiện gì trong nhiều phút rồi nhận một loạt event cùng lúc, hãy kiểm tra `proxy_buffering`, CDN cache, middleware compression và flush behavior. Đừng tự động tăng timeout như biện pháp đầu tiên.

Với long polling, kiểm tra mỗi request kết thúc theo contract trước deadline của proxy/client, cursor được chuyển tiếp đúng và client có backoff khi gặp 429/503. Nếu app dùng `AsyncContext`, có listener timeout/error và cleanup đối tượng đăng ký chờ event để tránh memory leak sau client disconnect.

## 17. Observability cho kết nối dài

Access log HTTP thông thường được ghi khi request hoàn tất. Với WebSocket upgrade, một số proxy chỉ ghi dòng access log khi tunnel đóng, **không phải ngay tại lúc handshake thành công**. Vì vậy, dashboard dựa hoàn toàn trên số request/giây và status `101` trong access log có thể phản ánh chậm tình trạng kết nối đang mở.

Các metric nên có:

| Metric/log | Câu hỏi được trả lời |
|---|---|
| Active WebSocket connections theo node/version | Có bao nhiêu connection đang mở ở từng backend? |
| Handshake attempts, success `101`, reject `401/403/404`, proxy `502/504` | Lỗi nằm ở authorization, routing hay upstream? |
| Connection lifetime và close codes | Socket bị cắt đột ngột hay đóng bình thường? |
| Inbound/outbound message rate và size | Tải xử lý/thông lượng có khác số lượng kết nối không? |
| Heartbeat RTT, missed heartbeat, reconnect rate | Idle timeout và network instability có tăng không? |
| Outbound queue depth, dropped messages, slow consumers | Có nguy cơ tràn memory hoặc backlog không? |
| CPU, heap, GC, file descriptors, busy threads, open sockets | Tomcat/OS/proxy đang cạn tài nguyên nào? |
| LB upstream health và backend distribution | Traffic được chia hợp lý, có node bị bỏ sót không? |
| SSE event delivery delay và long-poll timeout counts | Streaming có bị buffering hoặc deadline không phù hợp? |

Log nên ghi request/correlation ID, backend/version, endpoint type và close reason ở mức không lộ credential. Không log raw `JSESSIONID`, bearer token, toàn bộ WebSocket payload nhạy cảm hoặc IP người dùng dưới dạng metric label cardinality cao. Đối với điều tra, có thể ghi một định danh connection ngẫu nhiên không phải credential, với chính sách retention phù hợp.

### 17.1. Phân biệt các mốc sự kiện

Một kết nối WebSocket nên có dấu mốc:

```text
connect-attempt -> handshake-accepted -> on-open
              -> message/ping/pong -> close-requested
              -> on-close / transport-error -> cleanup
```

Nếu log chỉ có `on-open` mà không có `on-close`, có thể có tình huống process bị kill, network đứt hoặc instrumentation thiếu; đừng mặc định container luôn gọi cleanup callback trong mọi trường hợp crash. Giữ recovery và resource cleanup chịu được những trường hợp không nhận close event.

## 18. Troubleshooting theo triệu chứng

| Triệu chứng | Nguyên nhân thường gặp | Bước kiểm tra đầu tiên |
|---|---|---|
| Browser báo `WebSocket connection failed`, status `404` | Sai Context `/shop`, endpoint path hoặc proxy rewrite URI | So URL công khai, `proxy_pass`, path `@ServerEndpoint` và Tomcat deploy log |
| Handshake trả `400`/`426` | Thiếu/không hợp lệ header Upgrade, version, key hoặc protocol expectation | Kiểm tra request/response headers ở từng hop, Tomcat/WebSocket mapping |
| Handshake trả `401`/`403` | Cookie/token không được chấp nhận, Origin policy hoặc thiếu quyền | Kiểm tra cookie scope, authentication và authorization; không tắt policy tùy tiện |
| Proxy trả `502`/`504` | Upstream không reachable, Connector lỗi hoặc proxy timeout | Đối chiếu Nginx error log, backend health và handshake test nội bộ |
| WS hoạt động trực tiếp nhưng qua Nginx không nhận `101` | Thiếu `proxy_http_version 1.1` hoặc `Upgrade`/`Connection` | Kiểm tra location và map `$connection_upgrade` |
| Socket tự đóng gần đúng 60–75 giây khi idle | Idle timeout ở proxy/LB hoặc thiếu heartbeat server→client | Đo thời gian giữa byte cuối cùng và close, xem timeout từng hop |
| Mã `1006` lặp lại | Đứt kết nối không có Close frame: mạng, proxy, backend stop, idle timeout | Tương quan log LB/proxy, backend restarts, heartbeat và network |
| SSE tới từng nhóm sau nhiều giây | Proxy buffering, cache hoặc middleware nén giữ dữ liệu | Kiểm tra `proxy_buffering off`, flush và timestamp nhận event |
| Long polling liên tục `504` | Proxy timeout ngắn hơn async request deadline | Chỉnh deadline có kiểm soát, trả response/timeout đúng contract |
| Sau rolling deploy mất thông điệp | Reconnect vào node khác, state chỉ ở memory hoặc không có cursor/replay | Thiết kế broker/shared state, idempotency, replay/resubscribe |
| Login REST đúng nhưng WS bị từ chối | Cookie Path/Domain/SameSite/Origin hoặc auth handshake khác HTTP API | Kiểm tra handshake cookies và validation, không gửi token qua URL |
| Số socket tăng, heap/FD cạn | Cleanup thiếu, unbounded subscription hoặc outbound queue | Đo active sessions, close lifecycle và limits |
| Chỉ một node bị lỗi | Khác config/version/endpoint/TLS hoặc thiếu WAR | So image digest, Connector, proxy route và node metrics |
| HTTP/2 bật nhưng WS không kết nối | Nhầm HTTP/1.1 Upgrade với extended CONNECT hoặc version không hỗ trợ | Xác định protocol từng hop, fallback HTTP/1.1 theo hỗ trợ thực tế |

### 18.1. Quy trình điều tra có thứ tự

1. Xác định endpoint public, Context path và cơ chế (WebSocket, SSE, long polling).
2. Xem TLS, SNI, Host, Origin và cookies có phù hợp với URL công khai không.
3. Đọc HTTP status handshake `101` hay lỗi 4xx/5xx; chỉ tiếp tục điều tra idle timeout khi handshake đã thành công.
4. Đối chiếu proxy upstream protocol, `Upgrade`, `Connection`, `proxy_pass`/rewrite path.
5. Kiểm tra Tomcat endpoint được deploy, mapping/namespace `javax`/`jakarta`, logs `@OnOpen` và policy auth.
6. Nếu kết nối được rồi mới rớt, đo thời gian im lặng, heartbeat direction, close code và node restart/draining.
7. Nếu kết nối sống nhưng dữ liệu chậm, xem proxy buffering (SSE), message queue/backpressure (WS), dependency latency và worker saturation.
8. Nếu lỗi chỉ sau failover, kiểm tra shared messaging, state resume, session store và reconnect.
9. Sửa ở đúng tầng, deploy có kiểm soát và thực hiện **kết nối mới** để xác minh; không chỉ reload browser qua socket cũ.

## 19. Ví dụ kế hoạch triển khai WebSocket production

Giả sử ứng dụng `/shop` có tính năng thông báo realtime, triển khai trên hai Tomcat instance sau Nginx. Kế hoạch thực hiện:

1. **Kiến trúc:** ghi lại `wss://app.example.test/shop/ws/notifications`, nơi terminate TLS, hop tới Tomcat và các endpoint SSE/long polling nếu có.
2. **WebSocket endpoint:** xác định URL path, `Origin` allowlist, authentication, maximum message size, idle/heartbeat policy và cleanup lifecycle.
3. **Proxy:** cấu hình HTTP/1.1 Upgrade/Connection cho route WS; giữ Host và scheme public qua trusted boundary; khóa backend port không public.
4. **Timeout:** xác định timeout của Nginx/LB và WebSocket session; thiết kế heartbeat server→client dưới idle threshold nhỏ nhất.
5. **Load testing:** mô phỏng idle connections, message bursts, slow consumers, reconnect storm và kiểm tra capacity của file descriptors, heap, CPU, worker/executor.
6. **Nhiều node:** bảo đảm subscriptions, event fan-out và event cursor hoạt động qua node khác; không dựa vào `static Map` của một node cho state toàn hệ thống.
7. **Smoke test:** dùng WebSocket client mở kết nối, gửi một message, nhận ack, chờ qua idle window, đóng bình thường; kiểm tra SSE flush nếu dùng.
8. **Rollout:** đưa từng node ra khỏi pool, xử lý draining/reconnect, triển khai bản mới, xác minh readiness và WS smoke test rồi đưa lại vào pool.
9. **Giám sát:** dashboard active WS, handshake 101/error rate, close 1006, reconnect, heartbeat lag, outbound queue, LB health và user-visible event latency.
10. **Khôi phục:** thử kill một backend trong staging, xác nhận client tự reconnect có backoff, đăng ký lại và replay event theo contract.

## 20. Checklist production

### Handshake và routing

- [ ] Public URL, WebSocket path, Tomcat Context path và upstream path rewrite đã được xác định rõ.
- [ ] Frontend dùng WSS/TLS đúng certificate, backend TLS policy đáp ứng threat model.
- [ ] Với HTTP/1.1 WebSocket, proxy chuyển `Upgrade` và `Connection` đúng; nhận được `101` khi handshake hợp lệ.
- [ ] Đã phân biệt WebSocket HTTP/1.1 Upgrade với HTTP/2 extended CONNECT và xác minh khả năng hỗ trợ thực tế.
- [ ] Có smoke test gửi/nhận WebSocket message, không chỉ kiểm tra HTTP readiness.

### Bảo mật và session

- [ ] Backend Tomcat chỉ nhận traffic từ những proxy/network được phê duyệt.
- [ ] Host/scheme/client IP được xử lý theo trust chain; không tin raw `X-Forwarded-For` từ client.
- [ ] WebSocket handshake có authentication, Origin policy và authorization phù hợp; mỗi message nhạy cảm vẫn được kiểm tra quyền.
- [ ] Cookie/tokens không lộ qua URL hoặc logs, logout/revocation được xử lý với socket đang mở.
- [ ] Có limits cho message size, handshake rate, subscriptions và slow consumers.

### Thời gian sống và scalability

- [ ] Đã đo idle timeout thấp nhất theo từng hop, bao gồm cloud LB/CDN.
- [ ] Heartbeat thực sự đi qua đúng hướng của timeout, với interval và tolerance có kiểm chứng.
- [ ] Không tạo một thread/blocking task vô hạn cho mỗi WebSocket connection.
- [ ] Có giới hạn socket/FD, heap, worker, queues và kế hoạch tải cao/reconnect storm.
- [ ] Với nhiều node, event fan-out, session auth và resume/replay không phụ thuộc bộ nhớ của một node duy nhất nếu nghiệp vụ yêu cầu.

### SSE, long polling và triển khai

- [ ] SSE dùng `text/event-stream`, flush từng event, không bị proxy buffering/cache không phù hợp.
- [ ] Long polling có deadline hợp lý, cleanup khi timeout/disconnect và cursor khi cần.
- [ ] Rolling deploy/draining ngừng handshake mới trước khi dừng node; client reconnect với backoff+jitter.
- [ ] Đã thử failover, close codes, subscription restore và message deduplication/idempotency.
- [ ] Metrics có active connections, 101/4xx/5xx, idle closes, missed heartbeat, reconnect và slow-consumer queues.

## Kết luận

WebSocket qua reverse proxy không chỉ là tăng timeout. Với HTTP/1.1, proxy phải chuyển đúng **Upgrade và Connection** để Tomcat trả `101 Switching Protocols`, sau đó duy trì tunnel hai chiều mà không cắt nhầm trong lúc idle. Những kết nối dài khác như SSE và long polling không dùng cùng cơ chế: SSE cần response streaming không bị buffer, còn long polling cần deadline và cleanup rõ ràng. Trong cụm nhiều Tomcat instance, connection đã upgrade gắn với một backend trong suốt vòng đời; failover và rolling deployment đòi hỏi reconnect, resubscribe, shared messaging và có thể cả cursor/replay. Khi vận hành production, phải kiểm chứng **handshake thật, gửi/nhận dữ liệu, TLS và Origin/auth, idle timeout, heartbeat, draining, tài nguyên và observability** trên toàn bộ tuyến browser → proxy → Tomcat.
