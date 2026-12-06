# Dùng map để tạo Connection phù hợp với từng yêu cầu

## 1. Vì sao cần tạo Connection theo từng request?

Khi Nginx làm reverse proxy cho cả HTTP thông thường và WebSocket, cùng một virtual host có thể nhận hai kiểu request:

- Request HTTP thông thường không yêu cầu nâng cấp giao thức.
- Request WebSocket bắt đầu bằng HTTP/1.1 Upgrade, yêu cầu chuyển kết nối sang giao thức WebSocket.

Hai loại request này cần giá trị header `Connection` khác nhau khi Nginx gửi request sang upstream. Nếu luôn đặt `Connection: upgrade`, cả request HTTP thông thường cũng bị đánh dấu là muốn nâng cấp. Nếu luôn đặt `Connection: close`, request WebSocket không thể thực hiện handshake Upgrade như mong muốn.

Nginx có directive `map` để tạo một biến dựa trên giá trị đầu vào. Ta có thể đọc header `Upgrade` mà client gửi, sau đó tạo biến `$connection_upgrade` với giá trị phù hợp:

```nginx
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}
```

Ý nghĩa:

- Khi request có giá trị `Upgrade`, biến `$connection_upgrade` nhận `upgrade`.
- Khi request không có `Upgrade`, biến nhận `close`.
- Trong location WebSocket, Nginx dùng biến đó để tạo header `Connection` trên **chặng Nginx → upstream**.

Đây là mẫu cấu hình thường dùng khi reverse proxy WebSocket bằng HTTP/1.1. Directive `map` chỉ tạo biến; nó không tự gửi header, không xác thực người dùng và không tự nâng cấp kết nối. Cần kết hợp với `proxy_set_header`, `proxy_http_version 1.1` và backend hỗ trợ WebSocket.

Bài thuộc chương **WebSocket** của module `NETWORK_PROXY_NGINX`. Nội dung module thực hành Nginx làm web server/reverse proxy với virtual host, `location`, `upstream`, cân bằng tải, TLS/HTTPS, cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước backend.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vai trò của `Connection` và `Upgrade` trong WebSocket handshake qua HTTP/1.1.
2. Hiểu vì sao hai header này phải được thiết lập lại trên hop Nginx → backend.
3. Dùng `map` để tạo biến `$connection_upgrade` từ `$http_upgrade`.
4. Đặt `map` đúng ngữ cảnh `http` và dùng biến trong `proxy_set_header`.
5. Phân biệt request WebSocket với request HTTP thường qua cùng một Nginx server.
6. Kiểm thử handshake, frame echo và log upstream.
7. Xử lý lỗi do thiếu header, sai HTTP version, URI, timeout hoặc backend không hỗ trợ WebSocket.
8. Nhận diện các giới hạn của mẫu HTTP/1.1 Upgrade khi hệ thống dùng HTTP/2, TLS, nhiều backend hoặc kết nối dài hạn.

## 2. Connection và Upgrade trong HTTP/1.1

Một WebSocket truyền thống bắt đầu bằng một HTTP/1.1 request. Client đề nghị nâng cấp kết nối hiện tại từ HTTP sang WebSocket bằng hai header:

```http
GET /ws/ HTTP/1.1
Host: chat.example.test
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==
Sec-WebSocket-Version: 13

```

Hai header có nhiệm vụ khác nhau:

- `Upgrade: websocket` cho biết giao thức mà client muốn chuyển sang.
- `Connection: Upgrade` cho biết header `Upgrade` có ý nghĩa đối với kết nối HTTP hiện tại.

`Connection` là header **hop-by-hop**. Nó điều khiển kết nối giữa hai nút liền kề, không phải metadata end-to-end có thể copy nguyên trạng qua mọi proxy. `Upgrade` cũng được dùng trong cơ chế nâng cấp của hop hiện tại. Reverse proxy phải xử lý hai header này rồi tạo lại chúng trên kết nối upstream.

### 2.1. Vì sao Nginx phải thiết lập lại header?

Mô hình:

```text
Browser                         Nginx                         WebSocket backend
   │                               │                                  │
   │ Connection: Upgrade           │                                  │
   │ Upgrade: websocket            │                                  │
   ├──────────────────────────────>│                                  │
   │                               │                                  │
   │                               │ Connection: upgrade              │
   │                               │ Upgrade: websocket               │
   │                               ├─────────────────────────────────>│
   │                               │                                  │
   │                               │<── HTTP/1.1 101 Switching ───────┤
   │<────── 101 Switching ─────────┤                                  │
   │                               │                                  │
   │<════════════ WebSocket tunnel qua Nginx ════════════════════════>│
```

Nginx kết thúc kết nối HTTP phía client, xử lý request rồi tạo một kết nối khác tới backend. Header điều khiển hop client → Nginx không tự động trở thành header điều khiển hop Nginx → backend.

Trong HTTP proxy module, các header hop-by-hop không được chuyển tiếp mặc định như header thông thường. Để hỗ trợ WebSocket Upgrade, Nginx cần đặt rõ `Upgrade` và `Connection` trên request gửi upstream.

### 2.2. Backend phải trả 101

Nếu backend chấp nhận handshake, response thường có dạng:

```http
HTTP/1.1 101 Switching Protocols
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Accept: s3pPLMBiTxaQ9kYGzzhZRbK+xOo=

```

Nginx chỉ thiết lập tunnel WebSocket khi client yêu cầu Upgrade và upstream trả về `101 Switching Protocols`. Nếu backend trả 200, 400, 404 hoặc 426 thay vì 101, kết nối chưa được nâng cấp thành WebSocket.

Header `Sec-WebSocket-Accept` được backend tính từ `Sec-WebSocket-Key` theo giao thức WebSocket. Nginx reverse proxy thông thường không thay thế ứng dụng để tự xác thực handshake; backend hoặc WebSocket server chịu trách nhiệm kiểm tra và trả response hợp lệ.

## 3. map hoạt động như thế nào?

`map` tạo một biến mới từ một biến nguồn. Cú pháp tổng quát:

```nginx
map string $variable {
    default value;
    key     value;
}
```

Ví dụ cho WebSocket:

```nginx
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}
```

| Thành phần | Ý nghĩa |
|---|---|
| `map` | Khai báo ánh xạ |
| `$http_upgrade` | Biến chứa giá trị header `Upgrade` nhận từ client |
| `$connection_upgrade` | Biến mới do map tạo |
| `default upgrade;` | Giá trị mặc định cho khóa không rỗng không khớp mục khác |
| `'' close;` | Khóa rỗng; áp dụng khi `Upgrade` không có giá trị |

### 3.1. Kết quả với từng loại request

| Request phía client | `$http_upgrade` | `$connection_upgrade` |
|---|---|---|
| HTTP thường, không có Upgrade | Rỗng | `close` |
| WebSocket, `Upgrade: websocket` | `websocket` | `upgrade` |
| Request nâng cấp giao thức khác có giá trị Upgrade | Giá trị tương ứng | `upgrade` |
| Header Upgrade có mặt nhưng giá trị rỗng | Rỗng | `close` |

Mẫu phổ biến này chỉ phân biệt **có giá trị Upgrade hay không**. Nó không chứng minh giá trị đó là `websocket` hợp lệ, không kiểm tra `Sec-WebSocket-Key` và không xác thực Origin. Backend vẫn phải xác minh handshake theo giao thức và chính sách ứng dụng.

Nếu hệ thống chỉ cho phép WebSocket, hãy giới hạn route, xác thực và kiểm tra giao thức ở backend. Không xem biến `$connection_upgrade` là một cơ chế bảo mật.

### 3.2. map đặt ở đâu?

`map` chỉ được khai báo trong ngữ cảnh `http`, không đặt trực tiếp trong `server` hoặc `location`.

Ví dụ cấu trúc:

```nginx
http {
    map $http_upgrade $connection_upgrade {
        default upgrade;
        ''      close;
    }

    upstream websocket_backend {
        server 127.0.0.1:9000;
    }

    server {
        listen 80;
        server_name chat.example.test;

        location /ws/ {
            proxy_pass http://websocket_backend;
            proxy_http_version 1.1;
            proxy_set_header Upgrade $http_upgrade;
            proxy_set_header Connection $connection_upgrade;
        }
    }
}
```

Trong nhiều bản cài Linux, file `/etc/nginx/conf.d/*.conf` được include bên trong khối `http` của `nginx.conf`. Nếu file của bạn đã được include tại đó, hãy khai báo `map` ở cấp cao nhất của file include và không tạo thêm một khối `http` lồng bên trong.

### 3.3. Map được đánh giá khi biến được sử dụng

Biến do `map` tạo được đánh giá khi có nơi tham chiếu đến nó. Vì vậy, có thể khai báo một map ở cấp `http` và chỉ dùng `$connection_upgrade` trong location WebSocket. Không cần chạy một câu lệnh riêng cho mỗi request và không cần viết logic `if` trong location chỉ để chọn giá trị Connection.

## 4. Cấu hình WebSocket tối thiểu với map

Mẫu cấu hình cốt lõi:

```nginx
# Trong ngữ cảnh http:
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

upstream websocket_backend {
    server 127.0.0.1:9000;
}

server {
    listen 80;
    server_name chat.example.test;

    location /ws/ {
        proxy_pass http://websocket_backend;

        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;

        proxy_set_header Host $host;
        proxy_read_timeout 1h;
    }
}
```

Giải thích từng phần:

- `map` tạo biến `$connection_upgrade` với giá trị phù hợp.
- `upstream websocket_backend` đặt tên nhóm backend nhận kết nối WebSocket.
- `proxy_pass` chuyển request đến nhóm đó.
- `proxy_http_version 1.1` yêu cầu HTTP/1.1 trên chặng upstream, phù hợp cơ chế Upgrade truyền thống.
- `proxy_set_header Upgrade $http_upgrade` chuyển giá trị Upgrade mà client gửi sang upstream.
- `proxy_set_header Connection $connection_upgrade` tạo Connection tương ứng với request.
- `proxy_set_header Host $host` gửi hostname mà Nginx xác định đến backend.
- `proxy_read_timeout 1h` là ví dụ cho kết nối dài; cần điều chỉnh theo heartbeat và timeout ở các lớp khác.

### Vì sao phải ghi rõ proxy_http_version 1.1?

WebSocket Upgrade truyền thống được thực hiện qua HTTP/1.1. Cấu hình rõ phiên bản upstream giúp tránh phụ thuộc vào mặc định khác nhau giữa các bản Nginx hoặc cấu hình hiện có. Không nên giả định rằng việc client dùng HTTP/2 đến frontend tự động khiến Nginx dùng HTTP/2 tới backend.

### Vì sao không đặt Connection luôn là upgrade?

Cấu hình sau không phù hợp để dùng chung cho mọi request:

```nginx
# Không nên dùng như cấu hình chung cho tất cả endpoint.
proxy_set_header Connection "upgrade";
proxy_set_header Upgrade $http_upgrade;
```

Khi client gửi HTTP thường, `$http_upgrade` rỗng nhưng `Connection` vẫn luôn là `upgrade`. Request backend nhận có thể mang thông tin nâng cấp không phù hợp với request. Dùng map giúp tạo giá trị theo header đầu vào, thay vì buộc mọi request cùng một chế độ.

### Vì sao không đặt Connection rỗng cho WebSocket?

```nginx
# Cấu hình thường gặp cho upstream HTTP keepalive,
# nhưng không phải cấu hình thay thế cho WebSocket Upgrade.
proxy_set_header Connection "";
```

Giá trị rỗng khiến Nginx không gửi header `Connection` upstream. Điều đó có thể phù hợp với một số cấu hình HTTP keepalive thông thường, nhưng WebSocket HTTP/1.1 cần `Connection: upgrade` trên hop upstream. Hai trường hợp có mục đích khác nhau.

## 5. Tách HTTP thường và WebSocket trong cùng virtual host

Một server có thể phục vụ API HTTP và WebSocket trên các location khác nhau:

```nginx
# Trong http:
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

upstream app_http {
    server 127.0.0.1:9000;
}

upstream app_ws {
    server 127.0.0.1:9100;
}

server {
    listen 80;
    server_name app.example.test;

    location /api/ {
        proxy_pass http://app_http;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }

    location /ws/ {
        proxy_pass http://app_ws;
        proxy_http_version 1.1;

        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;

        proxy_read_timeout 1h;
    }
}
```

`/api/` xử lý HTTP bình thường; `/ws/` thiết lập header Upgrade/Connection phù hợp. Chỉ location WebSocket cần dùng biến `$connection_upgrade`.

### Lưu ý về kế thừa proxy_set_header

Nginx kế thừa các directive `proxy_set_header` từ cấp trên **chỉ khi cấp hiện tại không khai báo bất kỳ `proxy_set_header` nào**. Nếu bạn đã đặt header chung ở `server` rồi thêm một hoặc hai `proxy_set_header` trong `location /ws/`, các header cấp trên có thể không được kế thừa như bạn kỳ vọng.

Ví dụ, nếu `X-Forwarded-For` được đặt ở `server` nhưng location WebSocket tự khai báo `Upgrade` và `Connection`, hãy kiểm tra và khai báo lại những header cần thiết trong location hoặc dùng một file include chung được tổ chức rõ ràng. Không giả định từng directive được kế thừa độc lập.

## 6. Sơ đồ giá trị map theo từng request

```mermaid
flowchart TD
    A["Request đến Nginx"] --> B["Đọc $http_upgrade"]
    B --> C{"Upgrade có giá trị?"}
    C -->|"Có"| D["$connection_upgrade = upgrade"]
    C -->|"Không / rỗng"| E["$connection_upgrade = close"]
    D --> F["proxy_set_header Connection"]
    E --> F
    F --> G["Tạo request trên hop Nginx → upstream"]
```

Nginx không dùng giá trị Connection này để thay đổi tùy ý kết nối browser → Nginx. Nó tạo header cho **request mới gửi tới backend**.

### Bảng request và header upstream

| Request vào Nginx | Upgrade gửi upstream | Connection gửi upstream |
|---|---|---|
| `GET /api/items` | Không gửi nếu biến rỗng | `close` theo map mẫu nếu location dùng map |
| `GET /ws/` có `Upgrade: websocket` | `websocket` | `upgrade` |
| Request có Upgrade khác | Giá trị Upgrade tương ứng | `upgrade` |
| Request không có Upgrade nhưng client gửi Connection: keep-alive | Không tự chuyển Connection đó | `close` theo map mẫu |

Trong location HTTP thường không nhất thiết phải áp dụng map này. Bảng giúp hiểu kết quả nếu một location có dùng `$connection_upgrade`; nó không yêu cầu đặt header Connection của WebSocket cho mọi route.

## 7. Nhiều backend WebSocket và cân bằng tải

Nếu có nhiều WebSocket server, có thể nhóm chúng bằng `upstream`:

```nginx
upstream websocket_pool {
    least_conn;
    server 10.0.0.11:9000;
    server 10.0.0.12:9000;
    server 10.0.0.13:9000;
}

location /ws/ {
    proxy_pass http://websocket_pool;
    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection $connection_upgrade;
}
```

WebSocket connection được chọn một backend khi handshake thành công. Sau đó các frame của kết nối đó đi qua tunnel tới cùng backend; Nginx không phân phối từng message WebSocket qua các backend khác nhau.

`least_conn` có thể hữu ích khi các kết nối WebSocket có thời lượng dài và số kết nối hoạt động là tín hiệu tải có ý nghĩa. Nhưng nó không đo trực tiếp CPU, số message/giây hoặc chi phí xử lý của từng room. Cần quan sát kết nối và workload thật.

### Sticky session có thay thế shared state không?

Không. Nếu backend A giữ trạng thái room/chat trong RAM, kết nối được chọn vào A sẽ dùng trạng thái đó khi còn sống. Nhưng nếu A restart, client reconnect có thể vào B và không tìm thấy room state. Hệ thống chat nhiều node thường cần pub/sub, message broker hoặc kho trạng thái dùng chung để các backend có thể trao đổi sự kiện.

### Không thể cân bằng lại một WebSocket đang mở

Thuật toán upstream chỉ chọn backend khi tạo kết nối mới. Một WebSocket đang mở không tự chuyển sang node khác khi node hiện tại quá tải hoặc bị loại. Muốn chuyển node, client cần reconnect; ứng dụng cần hỗ trợ resume/re-authentication và đồng bộ trạng thái nếu nghiệp vụ đòi hỏi.

## 8. Timeout và heartbeat cho kết nối WebSocket

WebSocket có thể mở trong nhiều phút hoặc nhiều giờ. Nginx mặc định có timeout đọc upstream; nếu backend không gửi dữ liệu trong khoảng đó, kết nối có thể bị đóng.

Ví dụ:

```nginx
location /ws/ {
    proxy_pass http://websocket_backend;
    proxy_http_version 1.1;

    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection $connection_upgrade;

    proxy_read_timeout 75s;
    proxy_send_timeout 30s;
}
```

- `proxy_read_timeout` theo dõi khoảng giữa các lần Nginx đọc dữ liệu từ upstream.
- `proxy_send_timeout` theo dõi khoảng giữa các lần Nginx ghi dữ liệu tới upstream.
- `send_timeout` liên quan khoảng giữa các lần ghi response tới client.
- `keepalive_timeout` là thời gian idle giữa các request HTTP trên kết nối client chưa được nâng cấp; nó không thay thế timeout của WebSocket tunnel.

Nếu backend không gửi dữ liệu trong hơn 75 giây, Nginx có thể đóng tunnel theo `proxy_read_timeout`. Một cách xử lý là cấu hình heartbeat ping/pong hoặc event định kỳ phù hợp. Cần lưu ý dữ liệu phải xuất hiện ở **hướng upstream → Nginx** để làm mới đồng hồ đọc upstream; chỉ có hoạt động client → upstream không nhất thiết reset `proxy_read_timeout`.

Timeout còn có thể tồn tại ở CDN, load balancer, firewall, NAT, client và backend. Giá trị Nginx dài hơn không giúp nếu một intermediary khác đóng kết nối sớm hơn.

## 9. Bảo mật handshake và kiểm soát truy cập

Map chỉ tạo header Connection. Nó **không xác thực WebSocket client** và không quyết định user có quyền vào một room hay không.

Các kiểm soát cần được thiết kế ở ứng dụng/gateway phù hợp:

- **TLS:** dùng `wss://` ở môi trường production để bảo vệ dữ liệu và cookie trên chặng trình duyệt tới Nginx.
- **Authentication:** xác minh cookie/session/token trước hoặc trong quá trình handshake theo kiến trúc ứng dụng.
- **Authorization:** kiểm tra quyền truy cập từng room, channel hoặc action; không chỉ kiểm tra kết nối đã được Upgrade.
- **Origin:** kiểm tra `Origin` theo allowlist đối với ứng dụng trình duyệt dùng cookie. Header Origin không phải bằng chứng xác thực vì client ngoài trình duyệt có thể tự tạo.
- **Cookie:** đặt `Secure`, `HttpOnly` và `SameSite` phù hợp; lưu ý cơ chế CSRF khi cookie tự động được gửi.
- **Rate/connection limits:** giới hạn số handshake hoặc kết nối đồng thời theo IP/user với khóa đáng tin; không để client tự chọn khóa giới hạn.
- **Message validation:** kiểm tra kích thước, định dạng và quyền của từng message; giới hạn này thuộc backend WebSocket và các lớp liên quan.
- **Logging:** ghi request ID, route, backend, status và thời lượng kết nối; tránh log token, cookie hoặc nội dung message nhạy cảm.

Không dùng `map` theo `$http_upgrade` để suy ra client đáng tin. Một request có header Upgrade hợp lệ vẫn có thể là request chưa được xác thực.

## 10. Lab: quan sát map khi có và không có Upgrade

Lab dùng một Nginx reverse proxy và hai backend Node.js WebSocket. Hai backend trả mã nhận diện riêng để quan sát việc Nginx chọn peer. Đây là hướng dẫn thực hành; các lệnh không được chạy trong lúc biên soạn bài.

### 10.1. Cài thư viện WebSocket cho Node.js

Trong thư mục lab:

```bash
npm init -y
npm install ws
```

Thư viện `ws` cung cấp WebSocket server/client cho Node.js. Chỉ dùng trong môi trường thử nghiệm, và dùng phiên bản dependency được quản lý theo dự án của bạn.

### 10.2. Tạo backend thử nghiệm

Tạo file `ws-backend.js`:

```javascript
const http = require("http");
const WebSocket = require("ws");

const id = process.env.BACKEND_ID || "A";
const port = Number(process.env.PORT || 19001);

const httpServer = http.createServer((req, res) => {
  if (req.url === "/healthz") {
    res.writeHead(200, { "Content-Type": "text/plain" });
    res.end("backend-" + id + "-ok\n");
    return;
  }

  res.writeHead(404);
  res.end("not found\n");
});

const wss = new WebSocket.Server({
  server: httpServer,
  path: "/ws/"
});

wss.on("connection", (socket, req) => {
  socket.send("connected-to-backend-" + id);

  socket.on("message", (message) => {
    socket.send(id + ": " + message.toString());
  });
});

httpServer.listen(port, "127.0.0.1", () => {
  console.log("backend " + id + " listening on " + port);
});
```

Chạy hai tiến trình ở hai terminal:

```bash
BACKEND_ID=A PORT=19001 node ws-backend.js
```

```bash
BACKEND_ID=B PORT=19002 node ws-backend.js
```

Mỗi tiến trình có backend ID khác nhau. Chúng đều bind loopback và chỉ phục vụ lab. Backend echo nội dung message, không triển khai xác thực, quản lý room hoặc lưu trạng thái production.

### 10.3. Cấu hình Nginx

Đặt `map` và `upstream` trong ngữ cảnh `http`; đặt server block vào cùng ngữ cảnh. Nếu file được include từ `http` (ví dụ `/etc/nginx/conf.d/*.conf`), không thêm một khối `http` lồng nhau.

```nginx
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

upstream websocket_pool {
    least_conn;
    server 127.0.0.1:19001;
    server 127.0.0.1:19002;
}

server {
    listen 127.0.0.1:18080;
    server_name ws-lab.test;

    location /ws/ {
        proxy_pass http://websocket_pool;

        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;
        proxy_set_header Host $host;

        proxy_read_timeout 75s;
        proxy_send_timeout 30s;
    }

    location = /healthz {
        default_type text/plain;
        return 200 "nginx-ok\n";
    }
}
```

Trong lab này `proxy_pass http://websocket_pool;` không có URI ở sau tên upstream nên Nginx giữ URI `/ws/` khi không có rewrite. Backend Node.js được cấu hình `path: "/ws/"` để nhận đúng đường dẫn.

Kiểm tra và reload:

```bash
sudo nginx -t
sudo nginx -s reload
sudo ss -ltnp | grep -E ':18080|:19001|:19002'
```

Chỉ reload nếu `nginx -t` thành công. Nếu cổng đã được sử dụng, đổi đồng bộ các cổng trong backend và Nginx. Nếu Nginx chạy trong container, loopback bên trong container không mặc nhiên trỏ đến host hoặc container khác.

### 10.4. Kết nối WebSocket thật bằng wscat

Có thể cài `wscat` trong môi trường lab:

```bash
npx wscat -c ws://127.0.0.1:18080/ws/
```

Khi handshake thành công, server gửi một message như:

```text
connected-to-backend-A
```

Nhập:

```text
hello
```

Backend phản hồi:

```text
A: hello
```

Có thể thấy B thay cho A tùy backend được chọn. Một kết nối đang mở sẽ tiếp tục đi tới cùng backend đã nhận handshake.

Nếu máy đã cài `websocat`, có thể dùng công cụ đó thay thế `wscat`. Dùng client WebSocket thực tế giúp kiểm tra cả handshake lẫn trao đổi frame; `curl` thông thường không phải công cụ tương tác frame WebSocket đầy đủ.

### 10.5. Quan sát request không có Upgrade

Gửi HTTP thường tới cùng location:

```bash
curl -i -H 'Host: ws-lab.test' \
  'http://127.0.0.1:18080/ws/'
```

Request không có header Upgrade, vì vậy map tạo `$connection_upgrade=close`. `$http_upgrade` rỗng nên Nginx không gửi header Upgrade upstream qua `proxy_set_header Upgrade $http_upgrade`.

Backend WebSocket-only có thể trả 400 hoặc một status khác vì request không phải handshake hợp lệ. Không bắt buộc phải nhận 200; điều cần kiểm tra là đây không phải một handshake WebSocket 101.

### 10.6. Gửi handshake header bằng curl

Có thể quan sát response 101 ở mức HTTP handshake bằng:

```bash
curl --http1.1 -i -N --max-time 3 \
  -H 'Host: ws-lab.test' \
  -H 'Connection: Upgrade' \
  -H 'Upgrade: websocket' \
  -H 'Sec-WebSocket-Version: 13' \
  -H 'Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==' \
  'http://127.0.0.1:18080/ws/'
```

Nếu backend và cấu hình đúng, response header có thể bắt đầu bằng `HTTP/1.1 101 Switching Protocols`. Curl có thể kết thúc do `--max-time 3` sau khi handshake vì tunnel vẫn mở; exit code timeout trong trường hợp này không nhất thiết có nghĩa handshake thất bại. Dùng `wscat` để kiểm tra trao đổi frame đầy đủ.

### 10.7. Thử kiểm tra log map

Trong ngữ cảnh `http`, thêm log format:

```nginx
log_format websocket_diag
    '$remote_addr "$request" status=$status '
    'upgrade="$http_upgrade" connection="$connection_upgrade" '
    'upstream="$upstream_addr" upstream_status="$upstream_status" '
    'request_time=$request_time';
```

Trong server lab:

```nginx
access_log /var/log/nginx/websocket_diag.log websocket_diag;
```

Gửi một request HTTP thường và một handshake WebSocket, rồi so sánh:

- HTTP thường: `upgrade=""` và `connection="close"`.
- WebSocket: `upgrade="websocket"` và `connection="upgrade"`.

Log chỉ ghi giá trị header điều khiển và backend; không ghi cookie/session token hoặc nội dung message nhạy cảm.

### 10.8. Dọn lab

Thoát `wscat` bằng `Ctrl+C`. Dừng từng backend Node.js bằng `Ctrl+C` ở terminal tương ứng. Gỡ riêng cấu hình lab, kiểm tra `nginx -t` và reload khi hợp lệ. Chỉ xóa thư mục thử nghiệm do bạn tạo; không xóa hoặc ghi đè cấu hình Nginx production.

## 11. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Handshake trả 400/426 | Backend không nhận Upgrade/Connection đúng hoặc request thiếu header WebSocket bắt buộc | Kiểm tra header vào/ra, backend log và HTTP version |
| Trả 200 thay vì 101 | Request không được nâng cấp hoặc backend route xử lý HTTP thường | Xem `$http_upgrade`, `$connection_upgrade` và route |
| 502 Bad Gateway | Backend không chạy, sai port, sai URI hoặc kết nối upstream lỗi | `$upstream_addr`, error log, kiểm tra backend trực tiếp |
| Kết nối bị đóng sau khoảng 60 giây | `proxy_read_timeout` hoặc idle timeout của lớp trung gian | Kiểm tra heartbeat từ backend, CDN/LB/firewall |
| Request HTTP thường bị lỗi handshake | Hardcode `Connection: upgrade` cho mọi request | Dùng map để trả `close` khi Upgrade rỗng |
| WebSocket không hoạt động dù có map | `map` đặt sai context, biến không được dùng hoặc thiếu proxy headers | `nginx -t`, `nginx -T`, kiểm tra location |
| Backend thấy URI sai | `proxy_pass` có URI thay prefix hoặc rewrite thay đổi path | Kiểm tra URI thực backend nhận |
| Một backend nhận quá nhiều kết nối | Kết nối WebSocket lâu, hash/least_conn hoặc node khác lỗi | Đếm active connections, log upstream và metric |
| Kết nối mất khi deploy | Backend bị restart; tunnel hiện tại không thể chuyển node | Graceful drain, reconnect và khôi phục session |
| Browser báo lỗi Origin/Auth | Backend kiểm tra Origin, cookie hoặc token từ chối | Kiểm tra chính sách ứng dụng; không bỏ xác thực |
| Log không có backend | Request chưa đi qua upstream hoặc bị xử lý trước proxy | Xác nhận location và status |
| `unknown directive "map"` | Đặt map ngoài context http hoặc build/module không phù hợp | Đưa map vào http context, kiểm tra bản Nginx |

### Quy trình điều tra

1. Chạy `nginx -t` để kiểm tra cú pháp.
2. Dùng `nginx -T` để xác nhận `map` nằm trong `http` và location WebSocket thực sự dùng biến.
3. Dùng client WebSocket để xác nhận request có `Upgrade: websocket` và `Connection: Upgrade`.
4. Kiểm tra Nginx gửi `Upgrade` và `Connection` tới upstream.
5. Kiểm tra backend có trả `101 Switching Protocols` hay không.
6. Nếu handshake thành công nhưng bị ngắt sau đó, kiểm tra timeout, heartbeat, mạng và backend.
7. Nếu chỉ một số backend lỗi, đối chiếu `$upstream_addr` và log từng node.

Không kết luận chỉ từ response status. Một 502 có thể do backend không chạy; 400 có thể do ứng dụng từ chối handshake; ngắt sau 60 giây có thể do idle timeout chứ không phải map sai.

## 12. Các hiểu lầm cần tránh

**“map tự bật WebSocket.”** Không. Map chỉ tạo biến. Cần dùng biến trong `proxy_set_header`, đặt HTTP/1.1 và backend hỗ trợ handshake.

**“Connection là header end-to-end.”** Không. `Connection` là hop-by-hop; proxy phải tạo lại giá trị phù hợp cho kết nối tiếp theo.

**“Có Upgrade thì chắc chắn là WebSocket hợp lệ.”** Không. Header có thể chứa giao thức khác hoặc request giả. Backend cần kiểm tra handshake, key, version, Origin và authentication.

**“Có thể đặt Connection: upgrade cho tất cả location.”** Không nên. HTTP thường không cần nâng cấp; dùng map giúp phân biệt request có và không có Upgrade.

**“Không có Upgrade thì bỏ Connection hoàn toàn là giống close.”** Không nhất thiết. Map mẫu chủ động đặt `close`. Với cấu hình upstream keepalive thông thường, có thể dùng `Connection ""` theo một mục tiêu khác; đừng đánh đồng hai chính sách.

**“proxy_read_timeout 1h làm WebSocket sống chắc chắn một giờ.”** Không. Đây là khoảng chờ giữa các lần đọc từ upstream; timeout ở CDN, firewall, client hoặc backend có thể đóng sớm hơn.

**“Khi backend chết, Nginx chuyển một WebSocket đang mở sang node khác.”** Không. Tunnel đang mở bị gián đoạn; client cần reconnect và ứng dụng cần khôi phục trạng thái.

**“Dùng HTTP/2 ở frontend thì Connection: Upgrade vẫn áp dụng cho mọi hop.”** Không. Mẫu này dành cho cơ chế WebSocket Upgrade qua HTTP/1.1. HTTP/2 dùng cơ chế extended CONNECT cho WebSocket; không copy header hop-by-hop HTTP/1.1 sang HTTP/2.

## 13. HTTP/2, TLS và các giao thức khác

### 13.1. WebSocket qua HTTP/1.1 và HTTP/2

Mẫu map trong bài áp dụng cho **WebSocket Upgrade trên HTTP/1.1**:

```http
Connection: Upgrade
Upgrade: websocket
```

HTTP/2 cấm các header connection-specific kiểu HTTP/1.1 như `Connection` và `Upgrade`. WebSocket qua HTTP/2 được định nghĩa theo cơ chế **extended CONNECT** (RFC 8441), với pseudo-header và quy tắc riêng. Không gửi `Connection: upgrade` trong một request HTTP/2.

Nếu hệ thống cần WebSocket qua HTTP/2, phải xác nhận phiên bản Nginx, module, client và upstream hỗ trợ cơ chế extended CONNECT cần thiết. Không giả định rằng chỉ bật `listen ... http2` là tự động biến mẫu map HTTP/1.1 thành cấu hình WebSocket HTTP/2.

### 13.2. WSS: WebSocket qua TLS

Client dùng `wss://chat.example.test/ws/` khi kết nối WebSocket qua TLS tới Nginx. Nginx có thể kết thúc TLS phía client rồi proxy tới backend bằng HTTP nội bộ:

```text
Browser -- WSS/TLS --> Nginx -- HTTP/1.1 Upgrade --> Backend
```

Hoặc mã hóa lại chặng upstream:

```text
Browser -- WSS/TLS --> Nginx -- HTTPS/TLS --> Backend
```

Trong trường hợp upstream HTTPS, dùng `proxy_pass https://...` và cấu hình xác minh CA, hostname, SNI theo chính sách. Map vẫn tạo `Connection` cho HTTP/1.1 Upgrade trên hop upstream; TLS không tự thay đổi ý nghĩa header.

### 13.3. gRPC không dùng mẫu map này

gRPC thường sử dụng HTTP/2 và được proxy bằng `grpc_pass` cùng các directive gRPC. Không áp dụng `proxy_set_header Connection $connection_upgrade` của WebSocket HTTP/1.1 cho gRPC. Mỗi giao thức có cơ chế điều khiển và module riêng.

## 14. Bài tập tự kiểm tra

### Bài 1 — Kết quả của map

Với:

```nginx
map $http_upgrade $connection_upgrade {
    default upgrade;
    '' close;
}
```

Client gửi request không có header Upgrade. Giá trị `$connection_upgrade` là gì?

**Đáp án:** `close` vì khóa đầu vào rỗng khớp dòng `'' close;`.

### Bài 2 — Request WebSocket

Client gửi `Upgrade: websocket`. Giá trị `$connection_upgrade` là gì?

**Đáp án:** `upgrade` vì giá trị không rỗng đi vào nhánh `default upgrade;`.

### Bài 3 — Vị trí khai báo map

Có thể đặt `map` trực tiếp bên trong `location /ws/` không?

**Đáp án:** không. Directive `map` thuộc context `http`. Khai báo map ở cấp http rồi tham chiếu biến trong location.

### Bài 4 — Vì sao phải dùng proxy_http_version 1.1?

**Đáp án:** WebSocket Upgrade truyền thống dựa trên HTTP/1.1. Đặt rõ phiên bản upstream để Nginx gửi request đúng cơ chế Upgrade.

### Bài 5 — Vì sao không hardcode Connection upgrade?

**Đáp án:** vì request HTTP thường cũng có thể được gửi `Connection: upgrade` dù không yêu cầu nâng cấp. Map chọn `upgrade` khi có Upgrade và `close` khi không có.

### Bài 6 — Map có xác thực client không?

**Đáp án:** không. Map chỉ kiểm tra giá trị header để tạo biến định tuyến/header. Authentication, authorization và Origin validation phải được xử lý ở lớp phù hợp.

### Bài 7 — Backend trả 200

Client gửi WebSocket handshake nhưng backend trả HTTP 200. Tunnel đã được thiết lập chưa?

**Đáp án:** chưa. Nginx cần response `101 Switching Protocols` để chuyển sang tunnel WebSocket theo cơ chế Upgrade này.

### Bài 8 — Kết nối bị ngắt sau 60 giây

Map vẫn cho đúng `Connection: upgrade` nhưng tunnel đóng sau khoảng 60 giây. Cần kiểm tra gì?

**Đáp án:** `proxy_read_timeout`, heartbeat dữ liệu từ upstream và idle timeout của CDN/load balancer/firewall/client/backend. Không kết luận map sai nếu handshake đã thành công.

### Bài 9 — Hai backend

Nginx chọn backend A khi handshake. Một message WebSocket tiếp theo có được round-robin chuyển sang B không?

**Đáp án:** không. Các frame của kết nối đã nâng cấp đi trên tunnel tới A cho đến khi kết nối đóng. Request WebSocket mới mới có thể được chọn peer khác.

### Bài 10 — HTTP/2

Có được gửi `Connection: Upgrade` nguyên trạng trong HTTP/2 không?

**Đáp án:** không. Đây là header connection-specific của HTTP/1.1; WebSocket qua HTTP/2 dùng extended CONNECT theo cơ chế riêng.

## 15. Checklist và tài liệu tham khảo

Trước khi triển khai WebSocket qua Nginx, kiểm tra:

- [ ] `map` được khai báo trong ngữ cảnh `http`.
- [ ] `$http_upgrade` là nguồn giá trị và `$connection_upgrade` được tham chiếu trong location WebSocket.
- [ ] Giá trị rỗng được ánh xạ thành `close`; giá trị Upgrade được ánh xạ theo chính sách đã chọn.
- [ ] `proxy_http_version 1.1` được cấu hình rõ cho WebSocket Upgrade HTTP/1.1.
- [ ] `proxy_set_header Upgrade $http_upgrade;` và `proxy_set_header Connection $connection_upgrade;` có mặt ở đúng location.
- [ ] Backend thực sự hỗ trợ WebSocket và trả `101 Switching Protocols`.
- [ ] URI, Host, upstream address và TLS scheme phù hợp với backend.
- [ ] Timeout đọc upstream lớn hơn chu kỳ heartbeat phù hợp và đồng bộ với các lớp proxy khác.
- [ ] Authentication, authorization, Origin, cookie và giới hạn kết nối được xử lý ở lớp phù hợp.
- [ ] Log có upstream/status/thời lượng nhưng không làm lộ token hoặc nội dung nhạy cảm.
- [ ] Đã kiểm thử request HTTP thường không có Upgrade và WebSocket handshake có Upgrade.
- [ ] Đã xác định rõ giới hạn HTTP/2 extended CONNECT nếu hệ thống cần giao thức đó.

Tài liệu tham khảo:

- [Nginx — WebSocket proxying](https://nginx.org/en/docs/http/websocket.html): cách chuyển tiếp Upgrade/Connection và thiết lập tunnel.
- [Nginx — ngx_http_map_module](https://nginx.org/en/docs/http/ngx_http_map_module.html): cú pháp và ngữ cảnh của `map`.
- [Nginx — ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): `proxy_http_version`, `proxy_set_header` và timeout upstream.
- [RFC 6455 — The WebSocket Protocol](https://www.rfc-editor.org/rfc/rfc6455): handshake, frame và giao thức WebSocket.
- [RFC 8441 — Bootstrapping WebSockets with HTTP/2](https://www.rfc-editor.org/rfc/rfc8441): extended CONNECT cho WebSocket qua HTTP/2.

**Ghi nhớ:** `map` chuyển giá trị `Upgrade` đầu vào thành `Connection` phù hợp cho request upstream. Với WebSocket HTTP/1.1, nhánh có Upgrade dùng `Connection: upgrade`; nhánh không có Upgrade dùng `Connection: close` theo mẫu phổ biến. Kết hợp map đúng context, hai header proxy, HTTP/1.1 và backend handshake hợp lệ giúp Nginx xử lý được cả request thường lẫn WebSocket mà không gán chế độ nâng cấp cho mọi request.
