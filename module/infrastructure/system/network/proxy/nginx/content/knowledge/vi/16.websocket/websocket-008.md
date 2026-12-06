# Xác thực, Origin và ranh giới bảo mật của WebSocket

## 1. WebSocket mở một kết nối lâu dài, nhưng không tự xác thực người dùng

WebSocket cho phép client và server trao đổi dữ liệu hai chiều trên một kết nối sau bước bắt tay HTTP. Ứng dụng thường dùng nó cho chat, bảng điều khiển realtime, thông báo, cộng tác trực tuyến và dữ liệu thị trường.

Khi đặt Nginx trước ứng dụng, luồng thường là:

```mermaid
flowchart LR
    C["Browser / WebSocket client"]
    N["Nginx<br/>TLS + HTTP Upgrade + policy"]
    A["WebSocket application"]
    C -->|"wss://, HTTP handshake"| N
    N -->|"HTTP/1.1 Upgrade"| A
    A <-->|"WebSocket frames"| N
    N <-->|"WebSocket tunnel"| C
```

Nginx có thể bảo vệ TLS, chuyển tiếp Upgrade, kiểm tra Origin, gọi dịch vụ xác thực ở handshake, giới hạn kết nối và ghi nhận metadata. Nhưng **WebSocket protocol không tự định nghĩa cơ chế đăng nhập hay phân quyền nghiệp vụ**. Việc handshake trả `101 Switching Protocols` chỉ nói rằng hai bên đã chuyển giao thức thành công; không chứng minh người dùng có quyền đọc hoặc thay đổi dữ liệu.

Bài thuộc chương **WebSocket** của module **NETWORK_PROXY_NGINX**. Module thực hành Nginx làm web server/reverse proxy với virtual host, `location`, `upstream`, cân bằng tải, TLS/HTTPS; mở rộng sang cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán trước backend.

**Mục tiêu học tập:** phân biệt xác thực, kiểm tra Origin và phân quyền; hiểu rủi ro Cross-Site WebSocket Hijacking (CSWSH); cấu hình Nginx chuyển tiếp WebSocket an toàn; bảo vệ cookie/token và session lâu dài; thực hiện authorization ở từng message; kiểm thử các trường hợp hợp lệ và bị từ chối.

## 2. WebSocket handshake: đâu là nơi xác thực có thể diễn ra?

Với WebSocket cổ điển trên HTTP/1.1, client gửi một HTTP request yêu cầu nâng cấp giao thức. Ví dụ giản lược:

```http
GET /ws/notifications HTTP/1.1
Host: app.example.test
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==
Sec-WebSocket-Version: 13
Origin: https://app.example.test
Cookie: session=...
```

Nếu server chấp nhận, nó trả:

```http
HTTP/1.1 101 Switching Protocols
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Accept: ...
```

Sau response 101, kết nối chuyển sang trao đổi WebSocket frames theo RFC 6455. Những request/response ban đầu vẫn là **HTTP handshake** nên Nginx có thể áp dụng `location`, access module, `auth_request`, rate limit và log.

Các trường trong handshake có ý nghĩa khác nhau:

| Header / thành phần | Mục đích | Có phải credential xác thực? |
| --- | --- | --- |
| `Cookie` | Gửi session cookie theo chính sách browser | Có thể mang session credential |
| `Authorization` | Gửi bearer/basic credential nếu client hỗ trợ | Có thể là credential |
| `Origin` | Cho biết origin của trang khởi tạo browser handshake | **Không** |
| `Host` | Chọn virtual host đích | Không |
| `Upgrade: websocket` | Đề nghị chuyển giao thức | Không |
| `Connection: Upgrade` | Điều khiển hop-by-hop cho HTTP/1.1 upgrade | Không |
| `Sec-WebSocket-Key` | Nonce cho cơ chế handshake | Không |
| `Sec-WebSocket-Protocol` | Thương lượng subprotocol ứng dụng | Không tự động |
| TLS certificate | Xác thực endpoint; mTLS có thể xác thực client | Có thể xác thực client ở tầng TLS nếu được yêu cầu |

**Không nhầm handshake thành đăng nhập.** Một client có thể tạo WebSocket handshake mà không có session, hoặc gửi header giả nếu server chỉ tin dữ liệu client tự khai. Ứng dụng phải xác minh credential trước khi gửi dữ liệu riêng tư hoặc xử lý message nhạy cảm.

## 3. Ba lớp kiểm soát cần tách biệt

Một WebSocket endpoint an toàn thường kết hợp ba lớp:

```mermaid
flowchart TD
    R["WebSocket handshake"]
    O["1. Origin policy<br/>Request có xuất phát từ web origin được phép?"]
    A["2. Authentication<br/>Client là principal nào?"]
    Z["3. Authorization<br/>Principal được làm hành động gì?"]
    W["Upgrade 101 và trao đổi frames"]
    D["Từ chối / đóng kết nối"]
    R --> O
    O -->|Không đạt| D
    O -->|Đạt| A
    A -->|Không xác thực| D
    A -->|Đạt| Z
    Z -->|Không có quyền| D
    Z -->|Đạt| W
```

**Origin validation** là lớp kiểm soát browser context, giúp ngăn website không được phép mở một kết nối dùng credential tự động của người dùng. Nó không xác thực danh tính, vì chương trình ngoài browser có thể tự đặt header `Origin`.

**Authentication** xác định ai đang kết nối: session cookie, token, mTLS certificate hoặc cơ chế khác. Nó phải được xác minh bằng hệ thống đáng tin, có thời hạn và trạng thái.

**Authorization** quyết định principal có được subscribe channel, xem tenant, gửi message hoặc gọi action cụ thể không. Nó phải áp dụng cả lúc handshake lẫn trong suốt vòng đời kết nối, theo loại quyền.

Một origin hợp lệ có thể có người dùng chưa đăng nhập. Một client có session hợp lệ có thể đến từ origin không được phép. Một user đã đăng nhập vẫn có thể không có quyền vào room của người khác. Không thể gộp ba câu hỏi thành một phép kiểm tra duy nhất.

## 4. Origin và Cross-Site WebSocket Hijacking (CSWSH)

Browser thường tự gửi cookie phù hợp với domain/path/SameSite khi mở WebSocket. Hãy xét tình huống:

1. Người dùng đăng nhập vào `https://app.example.test`; browser giữ session cookie.
2. Người dùng mở một website không đáng tin.
3. JavaScript trên website đó thử mở WebSocket tới `wss://app.example.test/ws/private`.
4. Browser có thể tự gửi cookie session theo chính sách cookie.
5. Nếu WebSocket server không xác minh Origin và chỉ dựa vào cookie, website lạ có thể sử dụng kết nối đã được xác thực bằng phiên của nạn nhân.

Đây là **Cross-Site WebSocket Hijacking (CSWSH)**. Nó có đặc điểm giống CSRF ở chỗ browser gửi credential tự động, nhưng kênh sau handshake là một kết nối hai chiều kéo dài.

### Origin validation giúp gì?

Header `Origin` trong browser handshake thường chứa scheme, host và port của trang khởi tạo, ví dụ:

- `https://app.example.test`
- `https://admin.example.test`
- `http://localhost:3000` trong môi trường phát triển

JavaScript trong trang web không thể tùy ý sửa header `Origin` của WebSocket browser API. Server có thể dùng nó để chỉ chấp nhận các trang web được tổ chức cho phép.

**So sánh chính xác origin:** phải kiểm tra cả scheme, hostname và port. `https://app.example.test` khác `http://app.example.test`, khác `https://app.example.test:8443` và khác `https://evil-app.example.test`.

Không dùng phép kiểm tra kiểu Origin chứa chuỗi `example.test`, wildcard quá rộng hoặc suffix thiếu ranh giới. Ví dụ `evil-example.test` không phải subdomain tin cậy của `example.test`.

### Origin không thay authentication

Một chương trình Node.js, `curl`, `wscat` hoặc client tùy biến có thể tự gửi:

```http
Origin: https://app.example.test
```

Vì vậy Origin hợp lệ chỉ chứng minh **header khai báo một origin nằm trong allowlist**, không chứng minh client thực sự là browser chạy trang đó. Một API B2B hoặc service-to-service vẫn phải xác thực token/certificate/credential riêng.

### CORS không tự bảo vệ WebSocket

CORS policy của HTTP Fetch/XHR không thay thế kiểm tra Origin trong WebSocket handshake. Không nên cho rằng chỉ cần `Access-Control-Allow-Origin` là WebSocket đã an toàn. Ứng dụng phải tự enforce allowlist ở endpoint WebSocket.

## 5. Xây allowlist Origin bằng Nginx `map`

Đặt `map` trong **http context**:

```nginx
map $http_origin $ws_origin_allowed {
    default 0;

    "https://app.example.test"   1;
    "https://admin.example.test" 1;
}

map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}
```

`$http_origin` là giá trị của request header `Origin`. Giá trị mặc định 0 có nghĩa Origin trống, `null`, sai scheme/host/port hoặc bất kỳ origin chưa khai báo đều bị từ chối.

Trong `location` WebSocket:

```nginx
location /ws/ {
    if ($ws_origin_allowed = 0) {
        return 403;
    }

    proxy_pass http://ws_backend;
    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection $connection_upgrade;
}
```

Dùng `if` chỉ để `return` là cách dùng đơn giản trong rewrite module. Quy tắc Origin nên được kiểm tra **trước khi Nginx chuyển tiếp Upgrade**.

**Quyết định về Origin bị thiếu:** ví dụ trên từ chối request không có Origin. Điều này phù hợp endpoint chỉ dành cho browser có origin rõ ràng. Nếu cần hỗ trợ client không phải browser, tạo hostname/route hoặc policy riêng, yêu cầu credential riêng và chỉ cho phép Origin vắng mặt theo thiết kế. Đừng âm thầm cho phép Origin trống trên endpoint cookie-authenticated.

Nếu có nhiều môi trường, dùng allowlist theo môi trường. Không cho phép `http://localhost:*` hoặc `https://*.example.test` trong production chỉ để tiện phát triển.

## 6. Authentication bằng cookie session

Với ứng dụng browser truyền thống, cookie session thường là lựa chọn thuận tiện vì WebSocket browser API không cho phép đặt tùy ý mọi HTTP header như `Authorization` trong constructor.

Một cookie session production thường có dạng:

```http
Set-Cookie: session=<opaque-value>; Path=/; Secure; HttpOnly; SameSite=Lax
```

- `Secure`: chỉ gửi qua HTTPS/WSS tương ứng.
- `HttpOnly`: JavaScript không đọc trực tiếp giá trị cookie.
- `SameSite=Lax` hoặc `Strict`: giảm một số trường hợp browser gửi cookie cross-site; chọn theo luồng điều hướng/đăng nhập thực tế.
- `Path` và `Domain`: giới hạn phạm vi gửi cookie phù hợp.
- Session ID cần đủ entropy, được lưu và kiểm tra ở server, có expiry và cơ chế revoke.

**SameSite không thay Origin validation.** Chính sách cookie và browser có thể khác theo ngữ cảnh; kiểm tra Origin rõ ràng ở handshake vẫn cần thiết với cookie-authenticated WebSocket.

Khi Nginx proxy request tới auth service, nó có thể chuyển cookie để service xác minh session. Cookie là credential bí mật: không ghi nó vào access log, không forward tới backend không cần thiết và không để client tự đặt header identity tin cậy.

## 7. Authentication bằng token: lưu ý đặc thù browser WebSocket API

WebSocket API chuẩn trong browser cho phép chỉ định URL và subprotocols, nhưng không cung cấp tham số tùy ý để đặt `Authorization: Bearer ...` như `fetch()`.

Các lựa chọn cần cân nhắc:

| Cách | Ưu điểm | Rủi ro/điều kiện |
| --- | --- | --- |
| Cookie session `Secure; HttpOnly` | Browser tự gửi; server dễ kiểm tra | CSWSH nếu không validate Origin; quản lý session expiry |
| Token trong query string | Dễ dùng với một số client | Có thể lộ trong URL, proxy/access logs, telemetry; tránh token dài hạn |
| One-time short-lived ticket | Có thể cấp qua HTTPS rồi dùng ở handshake | Ticket phải hết hạn nhanh, single-use, gắn đúng user/origin và không log query |
| Authentication message đầu tiên qua WSS | Tránh đặt token trong URL | Server chưa được gửi dữ liệu riêng tư trước khi xác thực; phải giới hạn thời gian/unauthenticated connections |
| mTLS | Xác thực client/workload ở tầng TLS | Khó triển khai trực tiếp với mọi browser; vẫn cần authorization |

**Không dùng `Sec-WebSocket-Protocol` như một nơi giấu bearer token** nếu không có thiết kế giao thức rõ ràng; subprotocol được thương lượng, có thể xuất hiện trong log/debug và không thay việc kiểm tra credential.

Nếu token được gửi trong message đầu tiên sau khi Upgrade, server cần:

1. Đánh dấu kết nối ở trạng thái **unauthenticated**.
2. Chỉ chấp nhận đúng message xác thực, với schema và kích thước giới hạn.
3. Không subscribe, gửi dữ liệu riêng tư hoặc thực hiện command trước khi xác thực.
4. Đặt thời hạn ngắn cho bước authentication; quá hạn thì đóng kết nối.
5. Xác minh token, issuer/audience/expiry/revocation và ánh xạ principal.
6. Sau khi xác thực, vẫn authorization từng action/message.
7. Không ghi token hoặc toàn bộ message chứa token vào log.

Với token một lần trong query, phải xử lý nguy cơ URL bị log. Nếu không thể kiểm soát log ở CDN, load balancer, Nginx, APM và application, không chọn phương án này.

## 8. Xác thực handshake bằng Nginx `auth_request`

Nginx có thể gọi một dịch vụ xác thực trước khi proxy WebSocket. Module `ngx_http_auth_request_module` dùng **subrequest** tới URI nội bộ:

- Subrequest trả HTTP 2xx: cho phép request tiếp tục.
- Trả HTTP 401 hoặc 403: từ chối với status tương ứng.
- Status khác: Nginx xem là lỗi khi kiểm tra authorization.

Module có từ Nginx 1.5.4 nhưng **không được build mặc định trong mọi binary**; kiểm tra configure flags/module thực tế nếu gặp `unknown directive "auth_request"`.

### Cấu hình mẫu: Origin allowlist + session authentication + Upgrade

Đặt `map` và `upstream` trong `http` context:

```nginx
map $http_origin $ws_origin_allowed {
    default 0;
    "https://app.example.test" 1;
}

map $http_upgrade $connection_upgrade {
    default upgrade;
    '' close;
}

upstream ws_backend {
    server 127.0.0.1:9001;
}

upstream auth_backend {
    server 127.0.0.1:9002;
}
```

Server block:

```nginx
server {
    listen 443 ssl;
    server_name ws.example.test;

    ssl_certificate     /etc/nginx/tls/ws-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/ws-key.pem;

    location /ws/ {
        if ($ws_origin_allowed = 0) {
            return 403;
        }

        auth_request /_ws_auth;
        auth_request_set $auth_user $upstream_http_x_auth_user;

        proxy_pass http://ws_backend;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;

        proxy_set_header Host $host;
        proxy_set_header X-Authenticated-User $auth_user;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        proxy_read_timeout 1h;
        proxy_send_timeout 1h;
    }

    location = /_ws_auth {
        internal;
        proxy_pass http://auth_backend/verify;

        proxy_pass_request_body off;
        proxy_set_header Content-Length "";

        proxy_set_header Cookie $http_cookie;
        proxy_set_header Authorization $http_authorization;
        proxy_set_header X-Original-URI $request_uri;
        proxy_set_header X-Original-Method $request_method;
    }
}
```

**Cách hoạt động:**

1. Nginx nhận request handshake tới `/ws/`.
2. `map` đánh giá Origin. Nếu không nằm trong allowlist, Nginx trả 403 và không gọi WebSocket backend.
3. `auth_request` gọi subrequest tới `/_ws_auth`; location này được đánh dấu `internal` để client không gọi trực tiếp.
4. Auth service đọc session/token và trả 2xx hoặc 401/403.
5. `auth_request_set` lấy header `X-Auth-User` từ response của auth subrequest vào biến `$auth_user`.
6. Nginx ghi đè `X-Authenticated-User` khi gửi tới WebSocket backend.
7. Backend dùng principal đã xác minh để authorization từng message.

Auth service cần xác minh session trong kho session và chỉ trả header principal sau khi kiểm tra thành công. Backend WebSocket phải chỉ nhận request từ Nginx (ví dụ bind loopback/private network và firewall); nếu client gọi trực tiếp backend và tự đặt `X-Authenticated-User`, ranh giới tin cậy bị phá vỡ.

`proxy_set_header X-Authenticated-User $auth_user;` ghi đè header cùng tên từ request client khi Nginx gửi upstream. `proxy_pass_request_body off` và `Content-Length ""` phù hợp với auth subrequest chỉ cần cookie/header, không cần gửi request body. Ví dụ dùng HTTP loopback cho lab; nếu auth service ở host khác, bảo vệ chặng đó bằng TLS và xác thực phù hợp.

## 9. `auth_request` chỉ xác thực handshake, không phải từng message

`auth_request` kiểm tra **lúc handshake**. Sau khi Nginx nhận response 101 và tunnel được mở, mỗi WebSocket frame không quay lại Nginx HTTP access phase để chạy auth subrequest mới.

Điều đó có nghĩa:

- User có quyền subscribe lúc mở kết nối có thể bị mất quyền sau đó.
- Session cookie có thể hết hạn trong khi WebSocket vẫn mở.
- User có thể logout trên website nhưng socket vẫn sống.
- Quyền theo tenant/room/document có thể thay đổi sau handshake.
- Một client có thể gửi nhiều loại command trên cùng một socket.

Backend cần thực hiện **message-level authorization**. Ví dụ user có quyền đọc notification nhưng không có quyền thực hiện `admin.deleteUser`. Không suy luận rằng “đã xác thực kết nối” nghĩa là “được phép làm mọi hành động”.

Các biện pháp:

1. Xác định principal khi handshake và gắn principal đó vào socket/session server-side.
2. Với mỗi message, parse dữ liệu theo schema, xác định action/resource và kiểm tra quyền.
3. Kiểm tra tenant/resource ownership, không chỉ role chung.
4. Khi session hết hạn hoặc bị thu hồi, đóng socket liên quan.
5. Khi logout, có cơ chế tìm và đóng các socket của session/user đó.
6. Với kết nối dài, định kỳ kiểm tra trạng thái session/credential và refresh theo policy.
7. Không gửi event/dữ liệu nhạy cảm tới socket chỉ vì nó từng được mở hợp lệ.

### Close code thường dùng

| Close code | Ý nghĩa theo WebSocket |
| --- | --- |
| `1000` | Normal Closure |
| `1001` | Going Away |
| `1008` | Policy Violation, có thể dùng khi không còn quyền |
| `1009` | Message Too Big |
| `1011` | Internal Error |

Close code là tín hiệu giao thức cho client; không đưa access token, nội dung riêng tư hoặc thông tin nội bộ vào close reason.

## 10. Nginx chuyển tiếp Upgrade không kiểm tra nội dung frame

Khi backend trả 101, Nginx chuyển sang tunnel. Nó chuyển các byte WebSocket giữa client và backend theo cơ chế proxy; **Nginx HTTP `location` không chạy lại cho từng frame**.

```text
Handshake:
Client -- HTTP GET + Upgrade --> Nginx -- HTTP GET + Upgrade --> Backend

Sau 101:
Client <====== WebSocket frames qua tunnel ======> Backend
                 Nginx chuyển tiếp
```

Do đó:

- Nginx có thể kiểm tra Origin, cookie, header, `auth_request` và rate/connection policy trước khi Upgrade.
- Nginx access log phản ánh handshake/connection, không ghi nội dung từng message.
- Nginx không tự parse JSON message để kiểm tra `action`, room, tenant hoặc quyền.
- WAF/proxy thông thường chỉ kiểm tra HTTP handshake có thể không kiểm tra được nội dung frame sau Upgrade.
- Backend WebSocket chịu trách nhiệm parse, validate, authorize, rate limit theo user/action và ghi audit nghiệp vụ.

Nếu cần kiểm soát payload ở gateway, phải chọn thành phần có khả năng hiểu WebSocket frames và hỗ trợ policy phù hợp; đừng coi HTTP reverse proxy thuần là WebSocket application firewall.

## 11. Bảo vệ cookie và session lâu dài

Cookie session có thể được browser tự động gửi trong handshake. Vì vậy cần:

- Session ID ngẫu nhiên đủ mạnh, không chứa user ID hay thông tin dễ đoán.
- Cookie `Secure`, `HttpOnly`, `SameSite` phù hợp; chỉ dùng HTTPS/WSS ở production.
- Session rotation sau đăng nhập/nâng quyền; revoke khi logout hoặc phát hiện compromise.
- Server xác minh session ở handshake, không chỉ kiểm tra cookie có tồn tại.
- Origin allowlist chính xác để chống CSWSH.
- Backend đóng WebSocket khi session hết hạn, logout hoặc account bị khóa.
- Quản lý nhiều socket của cùng user/session để thu hồi đồng bộ.

Một WebSocket có thể tồn tại lâu hơn access token/session ban đầu. **Không để socket giữ quyền vô thời hạn** chỉ vì handshake đã thành công. Có thể đặt max connection lifetime, re-auth event hoặc server-side periodic validation; khi hết hạn, yêu cầu client kết nối lại bằng credential mới hoặc đóng socket với policy code.

`SameSite=Lax`/`Strict` giúp giảm một số request cross-site mang cookie nhưng không thay Origin validation và session authorization. Nếu sản phẩm cần cookie `SameSite=None` cho cross-site use case, yêu cầu `Secure` và kiểm tra Origin càng quan trọng.

## 12. Origin cho browser và client không phải browser

Browser WebSocket API tự gửi Origin; client CLI, service hoặc thư viện tùy biến có thể tự chọn giá trị đó. Policy cần xác định loại client:

| Client | Origin policy | Authentication |
| --- | --- | --- |
| Browser app first-party | Yêu cầu Origin khớp allowlist chính xác | Cookie/session hoặc short-lived ticket |
| Browser app trên nhiều domain | Allowlist từng scheme/host/port được phê duyệt | Session + authorization |
| Mobile app | Không mặc định coi Origin là bằng chứng tin cậy; có thể vắng mặt | Token/attestation hoặc credential ứng dụng |
| Service-to-service | Origin không phải cơ chế danh tính | mTLS, OAuth client credentials hoặc signed token |
| CLI/test tool | Có thể giả mạo Origin | Credential riêng trong môi trường test |

Không tạo một quy tắc Origin mở rộng để phục vụ CLI rồi vô tình cho phép browser cross-site. Có thể tách endpoint/hostname, áp policy khác và vẫn bắt buộc authentication. Với client không browser, việc chấp nhận Origin trống không phải bỏ authentication.

**Origin `null`:** có thể xuất hiện trong một số sandboxed/opaque origin context. Không tự thêm `null` vào allowlist để “sửa lỗi” nếu chưa hiểu nguồn request và threat model.

## 13. Giới hạn handshake, connection và message

WebSocket connection có tuổi thọ dài, nên client có thể giữ tài nguyên dù không gửi request HTTP mới. Cần giới hạn ở nhiều tầng:

- **Handshake rate:** hạn chế số lần thử mở socket theo IP/principal.
- **Concurrent connections:** giới hạn số socket đang mở theo user hoặc thiết bị.
- **Message rate:** giới hạn message/giây hoặc command theo user/action ở backend.
- **Payload size:** giới hạn frame/message để tránh memory exhaustion.
- **Idle timeout/heartbeat:** phát hiện kết nối chết hoặc bỏ quên.
- **Backpressure:** không xếp vô hạn message vào bộ nhớ khi consumer chậm.
- **Upstream capacity:** giới hạn socket và worker/backend resources.

Ví dụ giới hạn handshake ở Nginx trong `http`:

```nginx
limit_req_zone $binary_remote_addr zone=ws_handshake_rate:10m rate=5r/s;
limit_conn_zone $binary_remote_addr zone=ws_connections:10m;
```

Áp dụng ở location:

```nginx
location /ws/ {
    limit_req zone=ws_handshake_rate burst=10 nodelay;
    limit_conn ws_connections 20;

    # Origin/auth_request/Upgrade proxy rules ở đây.
}
```

`limit_req` giới hạn tốc độ request handshake theo key. `limit_conn` giới hạn số request/kết nối đồng thời theo semantics module. Với WebSocket, request Upgrade giữ kết nối trong thời gian tunnel; cần kiểm tra hành vi và số liệu trên phiên bản Nginx thực tế.

Giới hạn theo IP có nhược điểm: nhiều người dùng sau NAT/proxy có thể chung một IP; nếu Nginx sau LB, `$remote_addr` có thể là địa chỉ LB. Cấu hình Real IP/trusted proxy đúng trước khi dùng IP làm key. **Giới hạn theo user/session tại application thường chính xác hơn** vì Nginx không hiểu principal nghiệp vụ nếu chưa được cung cấp an toàn.

### Payload, heartbeat và backpressure ở application

Backend nên đặt max payload (ví dụ 64 KiB nếu phù hợp giao thức), validate schema, giới hạn message rate và queue size. Với message binary, xác minh format/file signature thay vì tin metadata client tự khai.

Heartbeat ping/pong giúp phát hiện client chết hoặc network path bị đứt. Nếu server gửi ping định kỳ, Nginx cũng nhận dữ liệu từ upstream và có thể reset `proxy_read_timeout`. Không dùng heartbeat quá dày gây overhead cho hàng chục nghìn sockets.

Nếu producer gửi nhanh hơn consumer xử lý, backend cần backpressure: giới hạn queue, bỏ message có thể bỏ, gộp state hoặc đóng client chậm. Nếu không, memory có thể tăng dù connection limit vẫn chưa chạm.

## 14. Cấu hình Nginx proxy WebSocket qua HTTPS/WSS

Trong production, browser nên kết nối bằng `wss://`. Nginx kết thúc TLS phía ngoài rồi tạo một kết nối upstream riêng; backend có thể nhận WebSocket qua HTTP nội bộ hoặc HTTPS riêng tùy ranh giới tin cậy.

Ví dụ server HTTPS và WebSocket backend HTTP:

```nginx
map $http_origin $ws_origin_allowed {
    default 0;
    "https://app.example.test" 1;
}

map $http_upgrade $connection_upgrade {
    default upgrade;
    '' close;
}

upstream ws_pool {
    server 10.0.1.20:9001;
    server 10.0.1.21:9001;
}

server {
    listen 443 ssl;
    server_name ws.example.test;

    ssl_certificate     /etc/nginx/tls/ws-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/ws-key.pem;
    ssl_protocols TLSv1.2 TLSv1.3;

    location /ws/ {
        if ($ws_origin_allowed = 0) {
            return 403;
        }

        # Thêm auth_request ở đây nếu handshake cần session/token check.
        proxy_pass http://ws_pool;

        # RFC 6455 Upgrade dùng HTTP/1.1.
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;

        proxy_set_header Host $host;
        proxy_set_header Origin $http_origin;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        proxy_read_timeout 1h;
        proxy_send_timeout 1h;
    }
}
```

`map` và `upstream` ở trên thuộc `http` context; `server` thuộc `http`; các directive proxy nằm trong `location`.

**Về `proxy_http_version`:** khai báo tường minh `1.1` giúp tương thích với các bản Nginx cũ. Tài liệu Nginx ghi từ **1.29.7** mặc định proxy HTTP version chuyển sang 1.1; trước mốc đó mặc định thường là 1.0. Không dựa vào mặc định khi triển khai nhiều phiên bản.

### Khi upstream cũng cần TLS

Nếu Nginx phải mã hóa chặng tới backend, dùng upstream HTTPS và xác minh chứng chỉ:

```nginx
location /ws/ {
    proxy_pass https://ws_backend_tls;

    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection $connection_upgrade;

    proxy_ssl_server_name on;
    proxy_ssl_name ws-backend.internal.example;
    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/pki/internal-ca.pem;
}
```

Backend phải có certificate hợp lệ cho tên `ws-backend.internal.example` và CA phải được tin cậy trong `internal-ca.pem`. `proxy_pass https://` tự nó **không có nghĩa** Nginx đã verify certificate upstream; cấu hình `proxy_ssl_verify on`, SNI và trust chain là phần quan trọng.

### HTTP/2 và WebSocket

Cấu hình classic Upgrade ở trên dành cho WebSocket handshake trên HTTP/1.1 theo RFC 6455. WebSocket qua HTTP/2 dùng cơ chế Extended CONNECT (RFC 8441), là cơ chế khác. Không suy ra rằng bật `http2 on;` hoặc proxy HTTP/1.1 là tự động hỗ trợ Extended CONNECT; cần kiểm tra khả năng của cả client, Nginx version/module và backend.

## 15. Timeout, ping/pong và vòng đời tunnel

Nginx WebSocket tunnel có thể đóng nếu backend không gửi dữ liệu trong khoảng thời gian mặc định của `proxy_read_timeout` (thường 60 giây). Directive này đo **khoảng thời gian giữa hai lần đọc liên tiếp từ upstream**, không phải tổng thời lượng sống của socket.

Ví dụ:

```nginx
location /ws/ {
    proxy_pass http://ws_pool;
    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection $connection_upgrade;

    proxy_read_timeout 1h;
    proxy_send_timeout 1h;
}
```

- `proxy_read_timeout`: thời gian tối đa giữa hai lần đọc liên tiếp từ upstream trước khi Nginx đóng kết nối.
- `proxy_send_timeout`: thời gian tối đa giữa hai lần ghi liên tiếp tới upstream.
- Hai directive không phải timer tuyệt đối cho toàn bộ connection lifetime.

Có thể để backend gửi **WebSocket ping frames** định kỳ. Khi Nginx nhận dữ liệu từ upstream, `proxy_read_timeout` được reset. Nginx không tự tạo heartbeat WebSocket thay cho ứng dụng; backend và client cần thống nhất ping/pong, idle timeout và cách đóng socket chết.

**Không đặt timeout vô hạn theo phản xạ.** Một kết nối treo hoặc client bỏ đi có thể giữ FD, worker slot và backend state lâu hơn cần thiết. Chọn heartbeat/timeout theo mạng, proxy chain, yêu cầu realtime và tài nguyên; kiểm thử khi client mất mạng đột ngột.

## 16. Logging: access log không ghi từng WebSocket message

Nginx có thể log metadata của handshake:

```nginx
log_format websocket_diag
    '$remote_addr "$request_method $uri" status=$status '
    'origin="$http_origin" upgrade="$http_upgrade" '
    'host="$host" upstream="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'request_time=$request_time';

server {
    access_log /var/log/nginx/websocket-access.log websocket_diag;
    error_log  /var/log/nginx/websocket-error.log warn;
}
```

Dùng `$uri` thay cho `$request` khi không muốn vô tình log query string. Nếu ứng dụng đang đặt one-time ticket trong query, phải có redaction đồng bộ ở CDN, load balancer, Nginx, APM và application.

Access log của Nginx thường được ghi khi request kết thúc; với WebSocket, điều đó có thể xảy ra **khi tunnel đóng**, không phải ngay lúc handshake 101. Nó cũng không ghi nội dung từng frame. Vì vậy cần thêm log ở application:

- Kết nối mở/đóng, timestamp và close code.
- Principal/user ID đã được xác thực, không phải raw token/session ID.
- Origin đã kiểm tra, IP theo trust policy và endpoint/channel.
- Authentication/authorization failure.
- Rate-limit, payload validation và protocol errors.
- Session expiry/logout làm đóng kết nối.

**Không log toàn bộ message payload**, cookie, bearer token, session secret hoặc dữ liệu riêng tư. Nếu cần điều tra message, log event/action và metadata tối thiểu theo chính sách retention.

## 17. Lab: dựng auth service và WebSocket backend bằng Node.js

Lab chạy trên host local để quan sát ranh giới giữa Nginx, auth service và WebSocket application. Dùng HTTP/WS không mã hóa **chỉ trên loopback của máy lab**; production cần `wss://` và TLS tới backend nếu threat model yêu cầu.

### Chuẩn bị thư mục

```bash
mkdir -p "$HOME/nginx-ws-auth-lab"
cd "$HOME/nginx-ws-auth-lab"
npm init -y
npm install ws
```

Tạo `auth-server.js`, `ws-server.js` và `ws-client.js` trong thư mục lab. Không đặt session thật hoặc credential production vào mã ví dụ.

### Auth service: xác minh cookie và trả principal

```javascript
const http = require("node:http");

const sessions = new Map([
  ["lab-session", "lab-user"]
]);

function readSession(cookieHeader = "") {
  const pair = cookieHeader
    .split(";")
    .map((part) => part.trim())
    .find((part) => part.startsWith("session="));

  return pair ? decodeURIComponent(pair.slice("session=".length)) : "";
}

http.createServer((req, res) => {
  if (req.method !== "GET" || req.url !== "/verify") {
    res.writeHead(404);
    res.end();
    return;
  }

  const user = sessions.get(readSession(req.headers.cookie));
  if (!user) {
    res.writeHead(401);
    res.end();
    return;
  }

  res.writeHead(204, { "X-Auth-User": user });
  res.end();
}).listen(9002, "127.0.0.1", () => {
  console.log("Lab auth service at 127.0.0.1:9002");
});
```

Map session cố định giúp tái hiện thành công/thất bại. Production cần session store, expiry, revoke, rotation và kiểm tra trạng thái tài khoản thực; không hardcode session ID.

### WebSocket backend: tin header chỉ từ Nginx và kiểm tra action

```javascript
const http = require("node:http");
const { WebSocketServer } = require("ws");

const server = http.createServer();
const wss = new WebSocketServer({
  noServer: true,
  maxPayload: 64 * 1024,
  perMessageDeflate: false
});

server.on("upgrade", (req, socket, head) => {
  const user = req.headers["x-authenticated-user"];

  // Backend lab chỉ nhận request đã được Nginx xác thực.
  if (!user) {
    socket.write(
      "HTTP/1.1 401 Unauthorized\r\nConnection: close\r\n\r\n"
    );
    socket.destroy();
    return;
  }

  wss.handleUpgrade(req, socket, head, (ws) => {
    ws.user = user;
    wss.emit("connection", ws, req);
  });
});

wss.on("connection", (ws) => {
  ws.on("message", (raw, isBinary) => {
    if (isBinary) {
      ws.close(1003, "Binary not supported");
      return;
    }

    let message;
    try {
      message = JSON.parse(raw.toString());
    } catch {
      ws.close(1007, "Invalid message");
      return;
    }

    if (message.action === "echo") {
      ws.send(JSON.stringify({ type: "echo", data: message.data }));
      return;
    }

    if (message.action === "read:private" && ws.user === "lab-user") {
      ws.send(JSON.stringify({ type: "private-data", user: ws.user }));
      return;
    }

    ws.send(JSON.stringify({ type: "error", error: "forbidden" }));
  });
});

server.listen(9001, "127.0.0.1", () => {
  console.log("Lab WebSocket backend at 127.0.0.1:9001");
});
```

Backend bind loopback để client bên ngoài không gọi trực tiếp. Header `X-Authenticated-User` chỉ được tin khi Nginx ghi đè header và backend không có đường truy cập bypass. Production cần mapping principal/role/tenant từ registry đáng tin và authorization đầy đủ cho từng action.

## 18. Cấu hình Nginx cho lab và client kiểm thử

### Nginx config

Đặt các khối `map`/`upstream` trong `http` context, sau đó thêm `server` vào site được include:

```nginx
map $http_origin $ws_origin_allowed {
    default 0;
    "https://app.example.test" 1;
}

map $http_upgrade $connection_upgrade {
    default upgrade;
    '' close;
}

upstream ws_backend {
    server 127.0.0.1:9001;
}

upstream auth_backend {
    server 127.0.0.1:9002;
}

server {
    listen 127.0.0.1:8080;
    server_name _;

    location /ws/ {
        if ($ws_origin_allowed = 0) {
            return 403;
        }

        auth_request /_ws_auth;
        auth_request_set $auth_user $upstream_http_x_auth_user;

        proxy_pass http://ws_backend;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;
        proxy_set_header X-Authenticated-User $auth_user;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }

    location = /_ws_auth {
        internal;
        proxy_pass http://auth_backend/verify;
        proxy_pass_request_body off;
        proxy_set_header Content-Length "";
        proxy_set_header Cookie $http_cookie;
        proxy_set_header Authorization $http_authorization;
        proxy_set_header X-Original-URI $request_uri;
    }
}
```

Listener `127.0.0.1:8080` và upstream loopback giữ lab trên cùng máy. Nếu Nginx chạy trong container khác Node.js, dùng service name/network phù hợp và giới hạn firewall; không thay bằng địa chỉ public.

Kiểm tra trước khi reload:

```bash
sudo nginx -t
sudo nginx -T
```

Chỉ reload sau khi `nginx -t` đạt. `auth_request` phải có trong binary; nếu Nginx báo `unknown directive`, kiểm tra module `ngx_http_auth_request_module` và configure flags.

### Client kiểm thử

Tạo file `ws-client.js`:

```javascript
const WebSocket = require("ws");

const origin = process.env.ORIGIN === undefined ? "https://app.example.test" : process.env.ORIGIN;
const cookie = process.env.COOKIE || "session=lab-session";

const ws = new WebSocket("ws://127.0.0.1:8080/ws/notifications", {
  headers: { Origin: origin, Cookie: cookie }
});

let received = 0;

ws.on("open", () => {
  console.log("WebSocket connected");
  ws.send(JSON.stringify({ action: "read:private" }));
  ws.send(JSON.stringify({ action: "admin.deleteUser" }));
});

ws.on("message", (data) => {
  console.log(data.toString());
  received += 1;
  if (received >= 2) ws.close(1000, "lab complete");
});

ws.on("unexpected-response", (_request, response) => {
  console.error("Handshake rejected:", response.statusCode);
  response.resume();
});

ws.on("error", (error) => {
  console.error("WebSocket error:", error.message);
});
```

Chạy ba tiến trình trong ba terminal: Nginx, auth service và WebSocket backend.

```bash
node auth-server.js
```

```bash
node ws-server.js
```

```bash
node ws-client.js
```

Kết quả mong đợi với Origin và cookie lab hợp lệ:

- Handshake được Nginx cho phép và trả 101.
- Message `read:private` nhận response `private-data` vì principal là `lab-user`.
- Message `admin.deleteUser` bị backend từ chối với `forbidden` vì không nằm trong quyền demo.


**Origin không được phép:**

```bash
ORIGIN="https://evil.example" node ws-client.js
```

Kỳ vọng Nginx trả 403 trước khi auth service/WebSocket backend nhận Upgrade.

**Cookie session không hợp lệ:**

```bash
COOKIE="session=invalid" node ws-client.js
```

Kỳ vọng auth service trả 401 và Nginx không chuyển request sang WebSocket backend.

**Không gửi Origin:**

```bash
ORIGIN="" node ws-client.js
```

Kỳ vọng bị từ chối vì map mặc định là 0. Với PowerShell, đặt biến môi trường bằng `$env:ORIGIN="..."` trước khi chạy Node rồi xóa/đặt lại biến sau phép thử.

**Bỏ qua Nginx để gọi backend trực tiếp:** backend chỉ bind `127.0.0.1` nên client từ máy khác không thể truy cập. Trên cùng host, gọi trực tiếp mà không có header `X-Authenticated-User` phải bị backend trả 401. Điều này minh họa vì sao backend phải được bảo vệ khỏi đường bypass.

Lab không triển khai session/role thật, TLS public, distributed revocation hoặc session expiry. Mục tiêu là quan sát riêng biệt Origin gate, handshake authentication và message authorization.
## 19. Chẩn đoán lỗi handshake và ranh giới tin cậy

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| HTTP 403 trước Upgrade | Origin không nằm trong allowlist, Origin rỗng hoặc `null` | Ghi nhận exact scheme/host/port; kiểm tra giá trị map và môi trường browser |
| HTTP 401 từ handshake | Session/token thiếu, hết hạn hoặc không hợp lệ | Kiểm tra auth service, cookie scope, expiry và kho session |
| HTTP 500 khi dùng `auth_request` | Auth subrequest trả status ngoài 2xx/401/403, timeout hoặc module lỗi | Kiểm tra error log và status/latency của auth service |
| `unknown directive "auth_request"` | Module chưa được build/nạp | Xem `nginx -V` và configure flags/package module |
| Backend trả 400/426 thay vì 101 | Header Upgrade/Connection hoặc HTTP version chưa đúng | Kiểm tra `proxy_http_version`, `Upgrade`, `Connection` và log backend |
| HTTP 502 | WebSocket upstream không chạy, sai port/network hoặc TLS upstream lỗi | Kiểm tra `upstream_addr`, error log, kết nối từ Nginx host |
| Socket đóng sau khoảng 60 giây im lặng | `proxy_read_timeout` hết hạn do upstream không gửi dữ liệu | Kiểm tra ping/pong, timeout giữa các lần đọc và heartbeat backend |
| Socket tồn tại sau logout | Backend chưa revoke/đóng các socket theo session | Kiểm tra mapping session → connections và logout event |
| Backend nhận `X-Authenticated-User` giả | Có đường bypass Nginx hoặc backend tin header client | Bind/private network, ACL và ghi đè header ở proxy |
| Access log xuất hiện muộn | Nginx ghi log khi request/tunnel kết thúc | Xem application connection events và metrics realtime |
| Client gửi Origin hợp lệ nhưng vẫn không có quyền | Origin chỉ là browser-context check | Kiểm tra authentication và authorization riêng |
| Node/CLI test với Origin lạ bị 403 nhưng browser test vẫn mở được | Chưa kiểm tra luồng cookie thực trong browser hoặc có endpoint khác | Thử bằng browser đã đăng nhập từ một origin khác do bạn kiểm soát |

### Kiểm thử CSWSH đúng cách

Client Node.js có thể tự đặt `Origin`, nên test CLI chỉ xác nhận Nginx có so sánh header. Để kiểm tra CSWSH, dùng **browser thật** trong một lab được phép:

1. Đăng nhập vào ứng dụng lab để browser có session cookie.
2. Mở một trang lab khác origin do bạn kiểm soát.
3. Từ trang đó thử mở WebSocket tới endpoint lab.
4. Quan sát browser Network/WebSocket handshake và cookie có được gửi hay không theo chính sách SameSite.
5. Endpoint phải từ chối Origin ngoài allowlist trước khi gửi dữ liệu riêng tư.
6. Lặp lại với origin hợp lệ nhưng user chưa đăng nhập để xác nhận authentication vẫn được thực thi.

Không dùng Node/CLI giả Origin làm bằng chứng browser đã được bảo vệ; browser tự tạo Origin và áp dụng cookie policy khác client tùy biến.

## 20. Bài tập tự kiểm tra và đáp án gợi ý

**Bài 1.** Một WebSocket handshake trả 101. Điều đó có chứng minh user đã đăng nhập và có quyền đọc dữ liệu không?

*Gợi ý:* Không. 101 chỉ xác nhận protocol upgrade. Authentication và authorization phải được thực hiện riêng.

**Bài 2.** Vì sao Origin hợp lệ không phải credential xác thực?

*Gợi ý:* Browser tự gửi Origin nhưng client ngoài browser có thể tự đặt header. Origin chỉ hỗ trợ kiểm soát browser context.

**Bài 3.** Một website lạ mở WebSocket tới app; browser tự gửi session cookie. Rủi ro là gì?

*Gợi ý:* CSWSH. Phải kiểm tra Origin bằng allowlist chính xác và xác thực session.

**Bài 4.** Có thể chỉ cấu hình CORS `Access-Control-Allow-Origin` để bảo vệ WebSocket không?

*Gợi ý:* Không. CORS Fetch/XHR không thay kiểm tra Origin trong WebSocket handshake.

**Bài 5.** Vì sao không nên cho phép mọi Origin kết thúc bằng `example.test` bằng regex đơn giản?

*Gợi ý:* So khớp thiếu ranh giới có thể chấp nhận hostname giả như `evil-example.test`. So sánh exact scheme, host và port.

**Bài 6.** Nginx dùng `auth_request` trả 204 từ auth service. Kết quả là gì?

*Gợi ý:* 2xx cho phép request tiếp tục; 401/403 từ chối; status khác là lỗi authorization subrequest.

**Bài 7.** Sau khi Upgrade, mỗi WebSocket message có gọi lại `auth_request` không?

*Gợi ý:* Không. Backend cần xác minh quyền cho từng action/message và quản lý session expiry/logout.

**Bài 8.** Vì sao phải ghi đè `X-Authenticated-User` ở Nginx và chặn backend bypass?

*Gợi ý:* Nếu không, client có thể tự gửi header giả và backend nhầm nó là principal đã xác minh.

**Bài 9.** `proxy_read_timeout 1h` có nghĩa socket tự đóng sau đúng một giờ không?

*Gợi ý:* Không. Đây là khoảng thời gian giữa các lần đọc liên tiếp từ upstream. Heartbeat từ upstream có thể reset timeout.

**Bài 10.** Access log Nginx có ghi mọi JSON message sau 101 không?

*Gợi ý:* Không. Nó ghi handshake/request metadata; application phải log các sự kiện message/authz cần thiết mà không ghi secret/payload nhạy cảm.

**Bài 11.** Browser WebSocket API không cho đặt Authorization header tùy ý. Có nên đưa token dài hạn vào query string?

*Gợi ý:* Không. URL có thể bị ghi trong proxy/APM/log. Ưu tiên cookie session có bảo vệ hoặc ticket một lần ngắn hạn; có thể xác thực bằng message đầu tiên nhưng không gửi dữ liệu trước khi xác minh.

**Bài 12.** Vì sao giới hạn theo IP có thể ảnh hưởng nhiều user hợp lệ?

*Gợi ý:* Người dùng có thể chung NAT hoặc cùng đi qua một LB. Xem Real IP/trusted proxy và ưu tiên quota theo principal ở application.

**Bài 13.** Một user logout nhưng socket vẫn nhận event. Lớp nào còn thiếu?

*Gợi ý:* Session lifecycle/revocation và cơ chế đóng các socket liên quan khi logout hoặc session hết hạn.

**Bài 14.** WebSocket server nhận binary frame lớn và parse trực tiếp. Cần bổ sung gì?

*Gợi ý:* Giới hạn max payload, xác minh loại dữ liệu, schema/format, rate limit và backpressure.

**Bài 15.** Nginx proxy WebSocket qua HTTPS nhưng `proxy_pass` là HTTP tới backend ở host khác. Chặng trong có mã hóa không?

*Gợi ý:* Không. WSS chỉ bảo vệ client → Nginx. Dùng HTTPS upstream và verify certificate nếu threat model yêu cầu.

## 21. Checklist triển khai và kết luận

- [ ] Dùng `wss://` ở production; xác định rõ TLS termination tại CDN/LB hay Nginx.
- [ ] Chuyển tiếp HTTP/1.1 Upgrade với `Upgrade` và `Connection` đúng; kiểm tra version Nginx và upstream.
- [ ] Xây allowlist Origin theo exact scheme, hostname và port; từ chối Origin lạ/không rõ theo policy.
- [ ] Không coi Origin, Host, `Sec-WebSocket-Key` hay `Sec-WebSocket-Protocol` là credential.
- [ ] Xác thực handshake bằng session/token/mTLS hoặc `auth_request` phù hợp.
- [ ] Bảo vệ cookie bằng `Secure`, `HttpOnly`, `SameSite` phù hợp và session lifecycle rõ ràng.
- [ ] Không để token dài hạn trong query string; redaction log nếu dùng one-time ticket.
- [ ] Backend chỉ tin identity header do proxy tin cậy ghi đè; chặn đường bypass.
- [ ] Authorization từng message/action/resource/tenant; không suy ra quyền từ handshake thành công.
- [ ] Đóng/revalidate socket khi logout, session expiry, revoke hoặc account bị khóa.
- [ ] Giới hạn handshake rate, concurrent connections, message rate, payload và queue/backpressure.
- [ ] Thiết kế ping/pong và `proxy_read_timeout` theo inactivity interval; không đặt timeout vô hạn theo phản xạ.
- [ ] Log handshake, connection lifecycle và security events; không log cookie, token hoặc toàn bộ message payload.
- [ ] Kiểm thử Origin hợp lệ/không hợp lệ, session hợp lệ/không hợp lệ, quyền từng message, logout và connection timeout.
- [ ] Kiểm tra `nginx -t`, upstream reachability và auth module trước reload; chuẩn bị rollback.

**Kết luận:** bảo mật WebSocket cần ba lớp riêng: **Origin validation** bảo vệ browser context và giảm CSWSH; **authentication** xác định principal ở handshake; **authorization** quyết định từng message/action trong suốt vòng đời socket. Nginx có thể kiểm tra Origin, gọi `auth_request`, chuyển tiếp Upgrade, giới hạn kết nối và ghi metadata, nhưng sau 101 nó chuyển tiếp frame qua tunnel và không tự phân quyền nội dung ứng dụng. Backend phải xác minh từng hành động, quản lý session expiry/logout, giới hạn payload/rate và đóng kết nối khi quyền không còn. Một kết nối chỉ được xem là an toàn khi credential, origin, quyền nghiệp vụ và đường đi tới backend đều nằm trong ranh giới tin cậy đã thiết kế.

### Tài liệu tham khảo

- [NGINX — WebSocket proxying](https://nginx.org/en/docs/http/websocket.html): HTTP/1.1 Upgrade, hop-by-hop headers và `proxy_read_timeout`.
- [NGINX — ngx_http_auth_request_module](https://nginx.org/en/docs/http/ngx_http_auth_request_module.html): authorization subrequest và status 2xx/401/403.
- [NGINX — ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): proxy headers và timeout upstream.
- [RFC 6455 — The WebSocket Protocol](https://www.rfc-editor.org/rfc/rfc6455): handshake, Origin và WebSocket framing.
- [OWASP WebSocket Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/WebSocket_Security_Cheat_Sheet.html): CSWSH, authentication, message authorization, resource limits và logging.
- [OWASP Web Security Testing Guide — WebSockets](https://owasp.org/www-project-web-security-testing-guide/latest/4-Web_Application_Security_Testing/11-Client-side/10-WebSockets): kiểm thử Origin allowlist và Cross-Site WebSocket Hijacking.