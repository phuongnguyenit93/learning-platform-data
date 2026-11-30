# Kiểm tra origin, xác thực và thương lượng subprotocol

Trong mô-đun **RUNTIME_NETWORK_ENGINE_NETTY**, ta xây dựng client/server mạng bất đồng bộ bằng Netty, hiểu `EventLoop`, `Channel`, pipeline handler, codec, TCP/UDP, quản lý `ByteBuf`, reference counting, TLS, backpressure và kiểm thử `EmbeddedChannel`. Khi chuyển từ HTTP/1.1 sang WebSocket, kết nối có thể tồn tại hàng giờ, truyền message hai chiều và sử dụng cookie/session sẵn có của trình duyệt. Vì vậy, **phải kiểm soát ai được phép mở WebSocket, từ origin nào và đang nói application subprotocol nào**.

Bài thuộc chương **WebSocket**, với đề bài trực tiếp **“Kiểm tra origin, xác thực và thương lượng subprotocol”**. Nội dung sử dụng API Netty 4.1.x; trình bày kiểm tra `Origin`, chống **Cross-Site WebSocket Hijacking (CSWSH)**, xác thực trước HTTP Upgrade, xử lý session sau handshake, `Sec-WebSocket-Protocol` và thiết kế pipeline an toàn. Các ví dụ có giới hạn dữ liệu, không chặn `EventLoop`, và chỉ dùng credential demo cho localhost. Không có ghi chú bổ sung từ `SPECIAL_NOTE`.

> **Nguyên tắc:** WebSocket handshake thành công với HTTP `101 Switching Protocols` không có nghĩa client đã được xác thực. `Origin` là tín hiệu hữu ích để chống trang web khác khởi tạo kết nối bằng cookie của người dùng, **không phải danh tính đáng tin đối với mọi client**. `Sec-WebSocket-Protocol` là thỏa thuận định dạng/ngữ nghĩa ứng dụng, **không phải nơi vận chuyển bí mật**. Server cần kiểm tra origin, authentication, authorization và subprotocol **trước khi chấp nhận Upgrade**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích luồng HTTP/1.1 Upgrade thành WebSocket và vị trí của security gate.
2. Phân biệt origin của trang web với địa chỉ WebSocket server, HTTP `Host` và CORS.
3. Nhận diện Cross-Site WebSocket Hijacking khi browser tự gửi session cookie.
4. Thiết kế allowlist `Origin` có kiểm tra scheme, hostname và port chính xác; từ chối `null`, nhiều giá trị hoặc origin không hợp lệ theo policy.
5. Phân biệt các lựa chọn xác thực: session cookie, bearer token của non-browser client, one-time ticket, first-message auth.
6. Thực thi xác thực và authorization trước khi Netty gửi `101`; không block `EventLoop` khi tra cứu session.
7. Thương lượng `Sec-WebSocket-Protocol`: chọn đúng một token server hỗ trợ và client đã đề xuất, hoặc từ chối handshake nếu subprotocol bắt buộc.
8. Cấu hình `WebSocketServerProtocolHandler` và xử lý `HandshakeComplete` event.
9. Quản lý `Channel` identity, session expiry/revocation, frame limits, ping/pong, close codes và backpressure.
10. Viết demo Netty WebSocket server có origin/auth/subprotocol gate và kiểm thử bằng `EmbeddedChannel` với cả positive/negative cases.

## 2. HTTP Upgrade và điểm đặt các bước kiểm tra

Một WebSocket handshake cổ điển dùng HTTP/1.1 trên TCP, có thể được TLS bảo vệ khi URL bắt đầu bằng `wss://`.

Client gửi yêu cầu:

```http
GET /ws HTTP/1.1
Host: app.example.test
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Version: 13
Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==
Origin: https://app.example.test
Cookie: session=example-session-value
Sec-WebSocket-Protocol: chat.v2, chat.v1
```

Nếu request được chấp nhận, server trả một response dạng:

```http
HTTP/1.1 101 Switching Protocols
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Accept: s3pPLMBiTxaQ9kYGzzhZRbK+xOo=
Sec-WebSocket-Protocol: chat.v2
```

Sau `101`, byte stream không còn là HTTP request/response thông thường. Netty xử lý **WebSocket frames**, chẳng hạn `TextWebSocketFrame`, `BinaryWebSocketFrame`, `PingWebSocketFrame`, `PongWebSocketFrame` và `CloseWebSocketFrame`. Client và server phải cùng hiểu subprotocol được chọn.

### 2.1. Phân biệt từng điều kiện

| Kiểm tra | Dữ liệu cần xem | Mục tiêu |
| --- | --- | --- |
| HTTP method/path | `GET /ws` | Chỉ cho phép đúng endpoint |
| HTTP Upgrade hợp lệ | `Connection`, `Upgrade`, `Sec-WebSocket-Key`, version | Đúng RFC 6455 handshake |
| Origin policy | `Origin` | Hạn chế trang browser không được phép tạo kết nối có cookie |
| Authentication | Session cookie, ticket hoặc bearer | Xác định principal/session thực |
| Authorization | Principal, tenant, room/resource | Chỉ cho phép chức năng được cấp quyền |
| Subprotocol | `Sec-WebSocket-Protocol` | Đồng ý một application wire contract |
| Quota/rate limit | Connections/user/IP, handshake rate | Không cạn FD/CPU/heap |
| TLS và Host policy | `wss`, certificate, `Host`/SNI | Bảo vệ transport, đúng virtual host |
| Sau handshake | Frames, roles, expiry, backpressure | Không để session đã nâng cấp vượt kiểm soát |

Thứ tự nên là **reject sớm, trước `101`**. Nếu auth thất bại, server có thể trả HTTP `401 Unauthorized`; nếu Origin không được phép, `403 Forbidden`; nếu subprotocol bắt buộc không khớp, `400 Bad Request` hoặc phản hồi phù hợp policy. Sau `101`, không còn cách trả một HTTP `401` thông thường trên connection đó; phải dùng WebSocket close semantics.

### 2.2. Sơ đồ xử lý

```mermaid
flowchart TD
    A["TCP / TLS (nếu wss)"] --> B["HttpServerCodec"]
    B --> C["HttpObjectAggregator với body cap"]
    C --> D{"Origin hợp lệ và được cho phép?"}
    D -->|"Không"| X["HTTP 403 + close"]
    D -->|"Có"| E{"Session/token hợp lệ?"}
    E -->|"Không"| Y["HTTP 401 + close"]
    E -->|"Có"| F{"Principal có quyền endpoint?"}
    F -->|"Không"| Z["HTTP 403 + close"]
    F -->|"Có"| G{"Subprotocol phù hợp?"}
    G -->|"Không"| Q["HTTP 400 + close"]
    G -->|"Có"| H["WebSocketServerProtocolHandler"]
    H --> I{"RFC 6455 Upgrade hợp lệ?"}
    I -->|"Không"| R["HTTP 400/426/close theo codec"]
    I -->|"Có"| J["HTTP 101 + negotiated protocol"]
    J --> K["WebSocket frame pipeline + per-message authorization"]
```

Kiểm tra Origin/credential **không** thay thế cho RFC 6455 validation; dùng handshaker của Netty để xử lý `Sec-WebSocket-Key`, `Sec-WebSocket-Version`, masking và wire-format đúng chuẩn.

## 3. Origin là gì? Khác Host, URL WebSocket và CORS ra sao?

Một web page được tải từ `https://portal.example.test/dashboard` có origin gồm **scheme, host, effective port**: `https://portal.example.test`. Từ trang đó, JavaScript có thể gọi:

```javascript
const ws = new WebSocket(
  "wss://socket.example.test/ws",
  ["chat.v2", "chat.v1"]
);
```

Trong handshake do browser tạo, `Origin` phản ánh **origin của trang mở kết nối** (trong ví dụ là `https://portal.example.test`); `Host` và URL đích phản ánh server `socket.example.test`. Hai thông tin **không cần bằng nhau** nếu ứng dụng chủ động cho phép cross-origin endpoint.

| Thành phần | Ví dụ | Dùng để làm gì? |
| --- | --- | --- |
| Origin của trang | `https://portal.example.test` | Nguồn browser context khởi tạo handshake |
| WebSocket URL | `wss://socket.example.test/ws` | Địa chỉ service đích |
| `Host` | `socket.example.test` | HTTP target authority / virtual host |
| Cookie | `session=...` | Credential browser có thể tự gửi |
| Subprotocol | `chat.v2` | Phiên bản application message protocol |
| CORS | `Access-Control-Allow-Origin` | Cơ chế riêng cho HTTP fetch/XHR, không phải WebSocket origin gate |

### 3.1. CORS không tự bảo vệ WebSocket handshake

Browser WebSocket API không áp dụng mô hình CORS preflight/`Access-Control-Allow-Origin` để cho phép hay cấm một trang kết nối như `fetch`. Một trang tại `https://evil.example` có thể **thử mở** `wss://socket.example.test/ws`. Nếu browser gửi cookie của người dùng và server chấp nhận handshake dựa trên cookie mà **không kiểm tra Origin**, trang độc hại có thể tương tác bằng kết nối đã được xác thực.

Vì vậy cấu hình CORS cho REST API **không thay thế** việc kiểm tra `Origin` ở WebSocket endpoint. Đừng lấy `Access-Control-Allow-Origin: *` làm biện pháp cho WebSocket security.

### 3.2. Origin là tín hiệu của browser, không là authentication

Native clients, scripts và proxies có thể tự xây HTTP Upgrade request và gửi `Origin` giả. Một non-browser client có thể đặt `Origin: https://portal.example.test` dù không chạy trên trang đó. Do đó:

- Origin allowlist giúp chống một nhóm tấn công từ browser (CSWSH).
- Authentication xác định principal; authorization kiểm soát quyền.
- TLS và server certificate validation bảo vệ đường truyền/định danh server.
- Origin **không chứng minh** người dùng đã đăng nhập.

Không viết điều kiện kiểu `if (Origin hợp lệ) { allowAllMessages(); }`.

## 4. Cross-Site WebSocket Hijacking (CSWSH)

Giả sử người dùng đã đăng nhập vào `https://portal.example.test`, browser đang giữ cookie session cho WebSocket backend. Sau đó người dùng truy cập một trang do attacker điều khiển:

```javascript
// Ví dụ mô hình tấn công; dùng để hiểu chính sách phòng thủ.
const ws = new WebSocket("wss://socket.example.test/ws");
ws.onopen = () => ws.send(
  JSON.stringify({type: "listPrivateMessages"})
);
ws.onmessage = (event) => {
  // Trang độc hại có thể đọc message nếu server đã
  // chấp nhận WebSocket session dựa trên cookie.
};
```

Nếu cookie được gửi theo các quy tắc cookie/browser và server không kiểm tra Origin, attacker có thể điều khiển phiên WebSocket thay người dùng. Khả năng khai thác cụ thể phụ thuộc SameSite, domain/path cookie, browser behavior, các lớp bảo vệ khác và quyền của phiên.

### 4.1. Các lớp phòng vệ chính

1. Kiểm tra `Origin` bằng allowlist chính xác cho browser endpoint.
2. Xác thực session/token; không chỉ dựa vào Origin.
3. Dùng cookie phù hợp production: `Secure`, `HttpOnly`, `SameSite` và phạm vi `Path`/`Domain` hẹp (ví dụ `__Host-` cookie khi thỏa quy tắc).
4. Áp authorization cho resource/room/tenant cụ thể ở handshake và từng message quan trọng.
5. Hạn chế tốc độ mở connection, số session/identity và số message.
6. Có cơ chế hết hạn/revocation session trên kết nối dài.
7. Không phản hồi thông tin riêng tư trước khi identity và subprotocol đã được xác nhận.

**SameSite không phải lý do để bỏ qua Origin checking.** Một số tình huống same-site cross-origin (subdomain), ứng dụng cũ hoặc policy cookie khác nhau vẫn có thể phát sinh rủi ro; có thể cần thêm nonce/CSRF-style protection phù hợp với threat model.

### 4.2. Endpoint nào được phép không có Origin?

Một số client máy chủ, CLI hay thiết bị không phải browser có thể không gửi `Origin`. Nếu endpoint chỉ phục vụ browser, chính sách an toàn thường là **từ chối thiếu Origin**. Nếu có native clients, hai hướng rõ ràng:

- Dành endpoint riêng cho browser với Origin allowlist + cookie session; endpoint native dùng strong authentication độc lập (ví dụ bearer token/mTLS) và chính sách riêng.
- Hoặc cho phép thiếu Origin **chỉ khi** client có cơ chế xác thực mạnh khác và được phân loại đúng; tuyệt đối không suy rằng “không có Origin → an toàn”.

Không tự động chấp nhận `Origin: null`. Giá trị này xuất hiện ở một số browser contexts như sandboxed/opaque origin; phải có quyết định threat model riêng nếu muốn hỗ trợ.

## 5. Kiểm tra Origin bằng allowlist chính xác

Một Origin cần được so sánh theo **scheme, host, effective port** và chính sách canonicalization rõ ràng. Những cách như `startsWith` hoặc `endsWith` dễ mắc lỗi:

```text
Dự kiến allow:
  https://portal.example.test

Không được tự động allow:
  https://portal.example.test.attacker.invalid
  https://notportal.example.test
  http://portal.example.test
  https://portal.example.test:444
  null
  https://portal.example.test@attacker.invalid
```

### 5.1. Đúng dấu phân cách và effective port

`https://portal.example.test` có effective port 443. Có thể chấp nhận cùng origin được viết `https://portal.example.test:443` khi canonicalization cho phép. Ngược lại, `https://portal.example.test:8443` là origin khác. `http` và `https` là origin khác nhau.

Trong production, dùng parser `URI` + chuẩn hóa scheme/host/port. Nếu hỗ trợ internationalized domain names (IDN), cần chuẩn hóa tên miền theo chính sách nhất quán; không so sánh vài ký tự cuối của host.

### 5.2. Mẫu Java kiểm tra Origin

```java
import java.net.URI;
import java.util.Locale;
import java.util.Set;

final class OriginPolicy {
    // Canonical scheme://host:effectivePort.
    private final Set<String> allowed;

    OriginPolicy(Set<String> allowed) {
        this.allowed = Set.copyOf(allowed);
    }

    boolean allows(String raw) {
        if (raw == null || raw.isBlank()
                || raw.length() > 512
                || raw.indexOf(',') >= 0
                || "null".equals(raw)) {
            return false;
        }

        try {
            URI uri = URI.create(raw);
            String scheme = uri.getScheme();
            String host = uri.getHost();
            if (scheme == null || host == null
                    || uri.getRawUserInfo() != null
                    || uri.getRawQuery() != null
                    || uri.getRawFragment() != null
                    || (uri.getRawPath() != null
                        && !uri.getRawPath().isEmpty())) {
                return false;
            }
            String s = scheme.toLowerCase(Locale.ROOT);
            String h = host.toLowerCase(Locale.ROOT);
            if (!s.equals("https") && !s.equals("http")) {
                return false;
            }
            int port = uri.getPort();
            if (port < 0) {
                port = s.equals("https") ? 443 : 80;
            }
            return allowed.contains(s + "://" + h + ":" + port);
        } catch (IllegalArgumentException invalid) {
            return false;
        }
    }
}
```

Ví dụ cấu hình:

```java
OriginPolicy policy = new OriginPolicy(Set.of(
    "https://portal.example.test:443",
    "https://admin.example.test:443"
));

assert policy.allows("https://portal.example.test");
assert !policy.allows(
    "https://portal.example.test.attacker.invalid");
```

Mẫu này chủ yếu minh họa scheme/host/port và giới hạn dữ liệu. Với deployment dùng IPv6/IDN, proxy phức tạp hay nonstandard scheme, hãy thiết kế canonical form đã được kiểm thử; không lấy các allowlist entries từ dữ liệu client tùy ý.

### 5.3. Kiểm tra số lượng Origin headers

Nếu HTTP request chứa nhiều `Origin` headers hoặc giá trị không xác định, không chọn đại giá trị đầu/giữa để chấp nhận. Có thể yêu cầu đúng **một header Origin** với một giá trị hợp lệ cho browser endpoint và từ chối các trường hợp còn lại.

```java
List<String> origins =
    request.headers().getAll(HttpHeaderNames.ORIGIN);

if (origins.size() != 1 || !originPolicy.allows(origins.get(0))) {
    // HTTP 403, không Upgrade.
}
```

Các trường `Host`/`Forwarded`/`X-Forwarded-Host` từ môi trường reverse proxy cũng phải có trust boundary rõ; không tự xây origin allowlist động bằng cách tin bất kỳ header nào do Internet client gửi.

### 5.4. TLS và wss://

Trên production, WebSocket chứa cookie/token nên sử dụng `wss://`. Browser `Origin` vẫn thường có scheme `https://` của web page, **không phải** `wss://`. HTTPS origin allowlist không đồng nghĩa bỏ xác minh TLS certificate ở client.

## 6. Xác thực trước HTTP Upgrade

WebSocket chạy trên HTTP handshake ban đầu, nên có thể xác thực **trước khi trả `101`**. Với browser, JavaScript `WebSocket` API không cho ứng dụng tự đặt một header `Authorization` tùy ý như `fetch`. Vì vậy cookie session, one-time ticket được cấp qua HTTPS, hoặc auth message sau kết nối là các lựa chọn phổ biến tùy kiến trúc.

| Cách xác thực | Browser WebSocket JS | Ưu điểm | Rủi ro/cần lưu ý |
| --- | --- | --- | --- |
| Cookie-backed session | Browser có thể tự gửi cookie hợp lệ | Tích hợp login session | CSWSH, SameSite, session expiration, CSRF-style policy |
| `Authorization: Bearer` | Native clients thường hỗ trợ; WebSocket JS chuẩn không đặt custom header | Credential tường minh | Browser compatibility, token lifetime, logging |
| One-time short-lived ticket | Có thể lấy trước bằng HTTPS rồi dùng theo contract | Giảm lifetime credential trong Upgrade | Ticket replay/expiry, URI/log leak nếu ở query |
| First-message authentication | Browser thực hiện được | Không cần custom header | Upgrade được mở trước auth; phải khóa mọi business action cho tới auth |
| Mutual TLS (mTLS) | Phụ thuộc client/deployment | Machine identity, mạnh ở service-to-service | Không thay user-level authorization, cert management |
| `Sec-WebSocket-Protocol` chứa token | Browser gửi được giá trị này | Không nên dùng làm credential | Token xuất hiện trong protocol negotiation/log/response; sai mục đích |

### 6.1. Cookie session: authentication khác authorization

Một cookie `session=...` chỉ là credential tham chiếu. Server phải kiểm tra nó tồn tại, chưa hết hạn, chưa bị thu hồi và liên kết đúng identity/tenant. Sau đó vẫn phải kiểm tra người dùng có quyền mở `/ws` và sử dụng các action cụ thể như `joinRoom`, `publish` hoặc `subscribe`.

Không chấp nhận cookie chỉ vì nó có tên `session` hoặc trông giống UUID. Không lưu một bản copy raw session token trong metrics, exception traces hay Channel attributes nếu có thể lưu principal/session ID nội bộ an toàn hơn.

### 6.2. Nếu xác thực cần gọi cơ sở dữ liệu/Redis

Không gọi JDBC đồng bộ hoặc chờ Redis blocking trên Netty `EventLoop`. Một thiết kế async:

```text
FullHttpRequest đến gate
  → kiểm tra Origin/header/cap nhanh trên EventLoop
  → bắt đầu async session lookup (có timeout)
  → giữ request bằng retain / owner rõ ràng
  → callback trở về EventLoop
  → nếu auth OK: chuyển request tới WebSocket handshaker
  → nếu auth FAIL: HTTP 401/403 + release request
  → nếu Channel đóng/cancel/timeout: release đúng một lần
```

Bài mẫu ở phần sau dùng **in-memory demo validator** để tránh blocking và minh họa HTTP gate. Với session store thật, cần state machine đảm bảo chỉ xử lý một handshake, chống race với `channelInactive` và trả quota/ref count đúng mọi đường lỗi.

### 6.3. Token trong URL query

Một browser có thể mở `wss://host/ws?ticket=...`, nhưng URL có thể lọt vào access logs, reverse proxy telemetry, browser history-like tooling, tracing và error reports. Nếu bắt buộc dùng ticket qua URI, ticket cần **sống cực ngắn, dùng một lần, gắn với user/session/audience và TLS**, đồng thời phải redact khỏi logs. Đừng dùng long-lived bearer token trong URL.

### 6.4. First-message auth không được mở quyền sớm

Nếu authentication chỉ diễn ra qua WebSocket message đầu tiên, server đã gửi `101` trước khi biết identity. Do đó nó phải khóa publish/subscribe, giảm quota chưa xác thực, đặt authentication deadline và đóng kết nối khi token không hợp lệ; tuyệt đối không gửi dữ liệu riêng tư trong khoảng thời gian chờ.

## 7. Thương lượng subprotocol: Sec-WebSocket-Protocol

WebSocket là transport của **frames**; bản thân RFC 6455 không quy định JSON schema, message types hoặc business semantics. Application subprotocol định nghĩa cách hai bên hiểu payload.

Client có thể gửi:

```http
Sec-WebSocket-Protocol: chat.v2, chat.v1
```

Server đáp **tối đa một** protocol đã được client đề xuất và server hỗ trợ:

```http
Sec-WebSocket-Protocol: chat.v2
```

### 7.1. Quy tắc chọn protocol

- Mỗi token là một tên subprotocol application có semantics cụ thể.
- Server chỉ chọn tên có trong tập client **đã đề xuất** và server **hỗ trợ**.
- Không trả giá trị khác với danh sách client gửi.
- Nếu không chọn subprotocol, server có thể bỏ header trong `101` khi application cho phép “không subprotocol”.
- Nếu ứng dụng **bắt buộc** có subprotocol để hiểu frames, **từ chối handshake trước `101`** khi không có giao nhau.
- Token phân biệt hoa/thường theo protocol semantics; không tự biến `chat.v1` thành `CHAT.V1` rồi xem tương đương.
- Không dùng subprotocol làm phiên đăng nhập, authentication token, secret hoặc authorization grant.

Client sẽ biết protocol được chọn qua `ws.protocol` trong browser.

### 7.2. Subprotocol khác version và extensions

| Header | Vai trò |
| --- | --- |
| `Sec-WebSocket-Version: 13` | Version của WebSocket framing/handshake theo RFC 6455 |
| `Sec-WebSocket-Protocol: chat.v2` | Application subprotocol bên trên WebSocket frames |
| `Sec-WebSocket-Extensions: permessage-deflate` | Extensions xử lý frame/payload, ví dụ compression |
| `Origin` | Nguồn browser context, dùng trong origin policy |
| `Cookie` / `Authorization` | Credential cho authentication |

Ví dụ `chat.v2` có thể định nghĩa JSON:

```json
{"type":"join","room":"team-42"}
```

Còn `chat.v1` có thể có schema cũ. Nếu hai phiên bản thật sự khác nhau, server phải route/parser theo negotiated protocol chứ không chỉ gắn nhãn `chat.v2` rồi parse bằng schema v1.

### 7.3. Một server bắt buộc subprotocol

Giả sử server hỗ trợ `chat.v2` và `chat.v1`:

| Client đề xuất | Kết quả mong muốn |
| --- | --- |
| `chat.v2` | Chọn `chat.v2` |
| `chat.v1` | Chọn `chat.v1` |
| `chat.v1, chat.v2` | Chọn một protocol chung theo policy/implementation |
| `unknown.v1, chat.v2` | Có thể chọn `chat.v2` nếu policy cho phép unknown alternatives |
| `unknown.v1` | Từ chối vì không có giao nhau |
| Header vắng mặt | Từ chối nếu bắt buộc subprotocol |
| `CHAT.V2` | Không coi là `chat.v2` nếu chỉ hỗ trợ token lowercase |
| Giá trị rỗng, duplicate hoặc malformed | Từ chối theo strict input policy |

Một gate có thể đặt policy **nghiêm ngặt hơn** RFC: ví dụ chỉ chấp nhận những tên đã hỗ trợ, không cho unknown alternatives, không cho hai header values cùng lúc. Cần công bố rõ chính sách này để tránh lỗi interoperability không cần thiết.

### 7.4. Server preference và client preference

Không giả định handler Netty luôn chọn protocol theo server preference nếu client gửi thứ tự khác. Nếu cần priority cố định (ví dụ luôn chọn v2 khi cả hai được đề xuất), phải đọc và xác minh thuật toán selection trong phiên bản Netty đang dùng hoặc thực hiện negotiation có kiểm tra bằng test. Điều bất biến là protocol trả trong `101` **phải nằm trong danh sách client gửi**.

## 8. Những API Netty liên quan

Netty 4.1.x có các thành phần phổ biến:

| Thành phần | Trách nhiệm |
| --- | --- |
| `HttpServerCodec` | Parse HTTP/1.1 Upgrade request, encode HTTP handshake response |
| `HttpObjectAggregator` | Gom HTTP start-line/headers/body thành `FullHttpRequest` |
| Security gate tự viết | Kiểm tra Origin, session, authorization và subprotocol offer trước handshake |
| `WebSocketServerProtocolConfig` | Cấu hình path, supported subprotocols, timeout, max frame size, extensions |
| `WebSocketServerProtocolHandler` | Thực hiện WebSocket handshake và xử lý các control behaviors theo config |
| `WebSocketServerProtocolHandler.HandshakeComplete` | Event có URI, headers và subprotocol được chọn |
| `WebSocketFrameAggregator` | Gom fragmented WebSocket frames thành message với limit |
| `SimpleChannelInboundHandler<TextWebSocketFrame>` | Xử lý application text message |
| `Channel.attr(AttributeKey)` | Giữ identity và protocol đã xác minh trên connection |
| `ChannelFutureListener` | Xử lý write completion/close bất đồng bộ |
| `IdleStateHandler` | Phát hiện idle theo policy; không thay session expiry |

### 8.1. Thứ tự pipeline cần giữ

```java
pipeline
    .addLast("http", new HttpServerCodec())
    .addLast("aggregate", new HttpObjectAggregator(8192))
    .addLast("security", new OriginAuthGate(...))
    .addLast("ws", new WebSocketServerProtocolHandler(config))
    .addLast("frameAggregate", new WebSocketFrameAggregator(16384))
    .addLast("application", new ChatFrameHandler());
```

Đây là thiết kế: gate nằm **trước `WebSocketServerProtocolHandler`** để có thể từ chối bằng HTTP 401/403/400 trước `101`. Nếu đặt gate chỉ sau `WebSocketServerProtocolHandler` và xử lý text frames, kết nối đã nâng cấp; khi đó bạn không thể dùng HTTP status để từ chối và session chưa xác thực có thể chiếm tài nguyên WebSocket.

### 8.2. Aggregator và giới hạn data

`HttpObjectAggregator(8192)` giới hạn HTTP **handshake request content** được gom, không giới hạn tổng WebSocket frames sau Upgrade. `WebSocketServerProtocolConfig.maxFramePayloadLength(16384)` giới hạn payload frame được codec xử lý, nhưng **message fragmentation** cần thêm `WebSocketFrameAggregator` hoặc application-level cumulative limit.

`WebSocketFrameAggregator(16384)` hữu ích khi ứng dụng xử lý text message dạng nguyên khối; không nên gom file/binary stream lớn vô hạn. Sau handshake cần quota per-user, per-Channel, inbound/outbound bytes, auth expiry và rate limit, không chỉ một max frame size.

## 9. Thiết kế gate: kiểm tra trước, chỉ chuyển request đã được duyệt

Ta muốn bảo đảm mọi `FullHttpRequest` đi tới WebSocket handshake handler đã qua:

1. Đúng endpoint/method.
2. Đúng Origin allowlist và header syntax.
3. Có session cookie/ticket hợp lệ, chưa hết hạn.
4. Có quyền truy cập WebSocket endpoint.
5. Có ít nhất một subprotocol được server hỗ trợ.
6. Đã đạt admission quota cho connections và handshake.

**Quan trọng với Netty reference counting:** Một `FullHttpRequest` là reference-counted. Nếu gate **forward** request bằng `ctx.fireChannelRead(msg)`, nó đã chuyển ownership xuống pipeline và **không release** ở gate. Nếu gate **từ chối** request và không forward, nó phải release inbound object đúng một lần.

### 9.1. Vì sao dùng ChannelInboundHandlerAdapter?

`SimpleChannelInboundHandler<FullHttpRequest>` mặc định auto-release sau `channelRead0`. Nếu gọi `ctx.fireChannelRead(request)` trong nó nhưng quên `retain()`/cấu hình autoRelease, downstream handshaker có thể thấy object đã bị release hoặc bị double-release.

Dùng `ChannelInboundHandlerAdapter` giúp kiểm soát ownership rõ:

```java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    if (!(msg instanceof FullHttpRequest)) {
        ctx.fireChannelRead(msg); // WebSocket frames sau Upgrade.
        return;
    }

    FullHttpRequest request = (FullHttpRequest) msg;
    if (approved(request)) {
        ctx.fireChannelRead(request); // Chuyển ownership xuống ws.
    } else {
        ReferenceCountUtil.release(request); // Gate sở hữu request bị từ chối.
        rejectWithHttpResponse(ctx);
    }
}
```

Trong code thực tế, phải đảm bảo reject path không được gửi response hai lần, không giữ raw credentials và không gọi blocking operation trên EventLoop.

### 9.2. Đặt session identity vào Channel attributes

Khi xác thực xong, có thể lưu một principal đã được verify vào attribute:

```java
static final AttributeKey<String> PRINCIPAL =
    AttributeKey.valueOf("ws.principal");

ctx.channel().attr(PRINCIPAL).set(verifiedUserId);
```

Lưu **principal** hoặc session reference an toàn, không lưu raw token. Attribute thuộc một Channel, phù hợp với connection WebSocket; nhưng mọi action vẫn phải authorization theo resource/tenant, vì xác thực không có nghĩa được làm mọi việc.

### 9.3. Bắt buộc kiểm tra subprotocol thực sự được chọn

Trước handshake, gate có thể ghi nhận tập subprotocol client đề xuất. Sau handshake, lắng nghe:

```java
if (evt instanceof WebSocketServerProtocolHandler.HandshakeComplete) {
    WebSocketServerProtocolHandler.HandshakeComplete done =
        (WebSocketServerProtocolHandler.HandshakeComplete) evt;

    String selected = done.selectedSubprotocol();
    // Phải thuộc tập client offered và server supported.
}
```

Event này cho phép application ghi nhận một **kết quả đã thương lượng**, không chỉ dựa vào header client đề xuất. Nếu không có protocol trong một endpoint yêu cầu protocol, đóng kết nối theo policy và không cho phép thực hiện business messages.


## 10. Ví dụ Netty server: Origin + Cookie + Subprotocol trước Upgrade

Đây là một **demo chạy trên loopback**, dùng để minh họa trình tự kiểm tra và ownership. Server chỉ bind `127.0.0.1:9108`, cho phép Origin `http://localhost:3000` và yêu cầu cookie `session` bằng một token thử nghiệm được cấp qua biến môi trường `WS_DEMO_SESSION`. **Không dùng shared token cố định này như cơ chế xác thực production**: hệ thống thật phải dùng session store/identity provider có expiry, revocation, tenant binding và audit; endpoint thật dùng `wss://` và cookie có `Secure`, `HttpOnly`, `SameSite` đúng policy.

Demo yêu cầu đúng một `Sec-WebSocket-Protocol` header có các token chỉ thuộc `chat.v2`/`chat.v1`. Nếu không có giao nhau hoặc có token lạ, nó từ chối HTTP Upgrade. Đây là **strict allowlist policy của demo**; sản phẩm thực tế có thể cho phép client đề xuất thêm các token không hỗ trợ rồi chọn token chung, miễn là không vi phạm RFC 6455.

### 10.1. Đường pipeline

```text
NioServerSocketChannel (TCP listening)
  └── child NioSocketChannel
       ├── HttpServerCodec
       ├── HttpObjectAggregator (handshake request <= 8192 bytes)
       ├── OriginAuthGate
       │     ├── exact Origin allowlist
       │     ├── demo cookie session verification
       │     ├── require shared subprotocol token
       │     └── Principal/Offered stored in Channel attrs
       ├── WebSocketServerProtocolHandler
       │     ├── RFC 6455 handshake/101, ping/close
       │     └── selected subprotocol
       ├── WebSocketFrameAggregator (max message = 16384 bytes)
       └── ChatFrameHandler
             ├── verify HandshakeComplete event
             ├── TextWebSocketFrame → validated response
             └── authorization and limits per message
```

Tùy cấu hình Netty, `WebSocketServerProtocolHandler` tự xử lý một số control frames. Business handler vẫn phải có chính sách với những frame types không phải text, fragmentation và close events.

### 10.2. Mã SecureWebSocketServer.java

Để code tự chứa, mẫu bên dưới đặt allowlist, session verifier, security gate và frame handler trong cùng một Java class. Chương trình yêu cầu Java 11+ và Netty 4.1.x.

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.Unpooled;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.http.DefaultFullHttpResponse;
import io.netty.handler.codec.http.FullHttpRequest;
import io.netty.handler.codec.http.FullHttpResponse;
import io.netty.handler.codec.http.HttpHeaderNames;
import io.netty.handler.codec.http.HttpHeaderValues;
import io.netty.handler.codec.http.HttpMethod;
import io.netty.handler.codec.http.HttpObjectAggregator;
import io.netty.handler.codec.http.HttpResponseStatus;
import io.netty.handler.codec.http.HttpServerCodec;
import io.netty.handler.codec.http.HttpUtil;
import io.netty.handler.codec.http.HttpVersion;
import io.netty.handler.codec.http.cookie.Cookie;
import io.netty.handler.codec.http.cookie.ServerCookieDecoder;
import io.netty.handler.codec.http.websocketx.CloseWebSocketFrame;
import io.netty.handler.codec.http.websocketx.PingWebSocketFrame;
import io.netty.handler.codec.http.websocketx.PongWebSocketFrame;
import io.netty.handler.codec.http.websocketx.TextWebSocketFrame;
import io.netty.handler.codec.http.websocketx.WebSocketCloseStatus;
import io.netty.handler.codec.http.websocketx.WebSocketFrame;
import io.netty.handler.codec.http.websocketx.WebSocketFrameAggregator;
import io.netty.handler.codec.http.websocketx.WebSocketServerProtocolConfig;
import io.netty.handler.codec.http.websocketx.WebSocketServerProtocolHandler;
import io.netty.util.AttributeKey;
import io.netty.util.ReferenceCountUtil;

import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;

public final class SecureWebSocketServer {
    private static final int PORT = 9108;
    private static final int MAX_MESSAGE_BYTES = 16 * 1024;

    static final AttributeKey<String> PRINCIPAL =
        AttributeKey.valueOf("demo.ws.principal");
    static final AttributeKey<Set<String>> OFFERED =
        AttributeKey.valueOf("demo.ws.offered");
    static final AttributeKey<String> SELECTED =
        AttributeKey.valueOf("demo.ws.selected");

    public static void main(String[] args) throws Exception {
        String demoToken = System.getenv("WS_DEMO_SESSION");
        if (demoToken == null || demoToken.length() < 32) {
            throw new IllegalStateException(
                "Set WS_DEMO_SESSION to a random demo token "
                + "of at least 32 characters");
        }

        OriginPolicy origins = new OriginPolicy(Set.of(
            "http://localhost:3000"
        ));
        DemoSessionVerifier verifier =
            new DemoSessionVerifier(demoToken);

        WebSocketServerProtocolConfig wsConfig =
            WebSocketServerProtocolConfig.newBuilder()
                .websocketPath("/ws")
                .subprotocols("chat.v2,chat.v1")
                .checkStartsWith(false)
                .allowExtensions(false)
                .maxFramePayloadLength(MAX_MESSAGE_BYTES)
                .handshakeTimeoutMillis(10_000)
                .build();

        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup(2);

        try {
            Channel server = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(
                    new ChannelInitializer<SocketChannel>() {
                        @Override
                        protected void initChannel(SocketChannel ch) {
                            ch.pipeline()
                                .addLast("http",
                                    new HttpServerCodec(
                                        4096, 8192, 8192))
                                .addLast("aggregate",
                                    new HttpObjectAggregator(8192))
                                .addLast("gate",
                                    new OriginAuthGate(
                                        origins, verifier))
                                .addLast("websocket",
                                    new WebSocketServerProtocolHandler(
                                        wsConfig))
                                .addLast("frames",
                                    new WebSocketFrameAggregator(
                                        MAX_MESSAGE_BYTES))
                                .addLast("app",
                                    new ChatFrameHandler());
                        }
                    })
                .bind("127.0.0.1", PORT)
                .sync() // Chỉ main thread được chờ.
                .channel();

            System.out.println("Demo WebSocket: ws://localhost:"
                + PORT + "/ws");
            server.closeFuture().sync();
        } finally {
            workers.shutdownGracefully().sync();
            boss.shutdownGracefully().sync();
        }
    }

    static final class OriginPolicy {
        private final Set<String> allowlist;

        OriginPolicy(Set<String> allowlist) {
            this.allowlist = Set.copyOf(allowlist);
        }

        boolean allows(String raw) {
            if (raw == null || raw.isBlank()
                    || raw.length() > 512
                    || raw.indexOf(',') >= 0
                    || "null".equals(raw)) {
                return false;
            }
            try {
                URI uri = URI.create(raw);
                if (uri.getScheme() == null || uri.getHost() == null
                        || uri.getRawUserInfo() != null
                        || uri.getRawQuery() != null
                        || uri.getRawFragment() != null
                        || (uri.getRawPath() != null
                            && !uri.getRawPath().isEmpty())) {
                    return false;
                }
                String s = uri.getScheme().toLowerCase(Locale.ROOT);
                String h = uri.getHost().toLowerCase(Locale.ROOT);
                if (!s.equals("http") && !s.equals("https")) {
                    return false;
                }
                int port = uri.getPort();
                if (port == -1) {
                    port = s.equals("https") ? 443 : 80;
                }
                return allowlist.contains(
                    s + "://" + h + ":" + port);
            } catch (IllegalArgumentException invalid) {
                return false;
            }
        }
    }

    // Chỉ dùng cho demo! Production phải có session
    // store/IdP với expiry, revocation và tenant checks.
    static final class DemoSessionVerifier {
        private final byte[] token;

        DemoSessionVerifier(String expected) {
            token = expected.getBytes(StandardCharsets.UTF_8);
        }

        String authenticate(String presented) {
            if (presented == null || presented.length() > 512) {
                return null;
            }
            byte[] candidate =
                presented.getBytes(StandardCharsets.UTF_8);
            return MessageDigest.isEqual(token, candidate)
                ? "demo-user" : null;
        }
    }

    static final class OriginAuthGate
            extends ChannelInboundHandlerAdapter {
        private final OriginPolicy origins;
        private final DemoSessionVerifier sessions;

        OriginAuthGate(
                OriginPolicy origins,
                DemoSessionVerifier sessions) {
            this.origins = origins;
            this.sessions = sessions;
        }

        @Override
        public void channelRead(
                ChannelHandlerContext ctx, Object msg) {
            if (!(msg instanceof FullHttpRequest)) {
                // Sau Upgrade, các WebSocketFrame đi qua.
                ctx.fireChannelRead(msg);
                return;
            }

            FullHttpRequest req = (FullHttpRequest) msg;

            if (!req.decoderResult().isSuccess()) {
                reject(ctx, req, HttpResponseStatus.BAD_REQUEST);
                return;
            }
            if (req.method() != HttpMethod.GET
                    || !"/ws".equals(req.uri())) {
                reject(ctx, req, HttpResponseStatus.NOT_FOUND);
                return;
            }

            List<String> originValues =
                req.headers().getAll(HttpHeaderNames.ORIGIN);
            if (originValues.size() != 1
                    || !origins.allows(originValues.get(0))) {
                reject(ctx, req, HttpResponseStatus.FORBIDDEN);
                return;
            }

            String cookie = sessionCookie(req);
            String principal = sessions.authenticate(cookie);
            if (principal == null) {
                // Cookie-only demo: dùng 403; nếu dùng 401
                // phải cung cấp WWW-Authenticate challenge phù hợp.
                reject(ctx, req, HttpResponseStatus.FORBIDDEN);
                return;
            }

            Set<String> offered = offeredProtocols(req);
            if (offered == null || offered.isEmpty()) {
                reject(ctx, req, HttpResponseStatus.BAD_REQUEST);
                return;
            }

            // Một điểm duy nhất chuyển ownership sang
            // WebSocketServerProtocolHandler.
            ctx.channel().attr(PRINCIPAL).set(principal);
            ctx.channel().attr(OFFERED).set(offered);
            ctx.fireChannelRead(req);
        }

        private String sessionCookie(FullHttpRequest req) {
            List<String> values =
                req.headers().getAll(HttpHeaderNames.COOKIE);
            if (values.isEmpty() || values.size() > 4) {
                return null;
            }

            String session = null;
            int sessionOccurrences = 0;
            for (String raw : values) {
                if (raw.length() > 4096) {
                    return null;
                }
                // Bổ sung check tên cookie thô vì decoder
                // có thể hợp nhất những tên bị lặp lại.
                for (String pair : raw.split(";")) {
                    String p = pair.trim();
                    int eq = p.indexOf('=');
                    if (eq > 0 && "session".equals(
                            p.substring(0, eq).trim())) {
                        sessionOccurrences++;
                    }
                }
                for (Cookie cookie :
                        ServerCookieDecoder.STRICT.decode(raw)) {
                    if ("session".equals(cookie.name())) {
                        if (session != null) {
                            return null; // Không nhận duplicate.
                        }
                        session = cookie.value();
                    }
                }
            }
            return sessionOccurrences == 1 ? session : null;
        }

        private Set<String> offeredProtocols(
                FullHttpRequest req) {
            // Strict demo: chính xác một header và chỉ
            // cho hai token đã định nghĩa.
            List<String> values = req.headers()
                .getAll("Sec-WebSocket-Protocol");
            if (values.size() != 1
                    || values.get(0).length() > 128) {
                return null;
            }

            String[] tokens = values.get(0).split(",", -1);
            if (tokens.length < 1 || tokens.length > 2) {
                return null;
            }
            Set<String> result = new HashSet<>();
            for (String item : tokens) {
                String token = item.trim();
                if (!"chat.v1".equals(token)
                        && !"chat.v2".equals(token)) {
                    return null;
                }
                if (!result.add(token)) {
                    return null; // Duplicate token.
                }
            }
            return Set.copyOf(result);
        }

        private void reject(
                ChannelHandlerContext ctx,
                FullHttpRequest req,
                HttpResponseStatus status) {
            // Không forward: gate sở hữu inbound request.
            ReferenceCountUtil.release(req);

            byte[] body = "WebSocket handshake rejected\n"
                .getBytes(StandardCharsets.UTF_8);
            FullHttpResponse response = new DefaultFullHttpResponse(
                HttpVersion.HTTP_1_1,
                status,
                Unpooled.wrappedBuffer(body));
            response.headers().set(
                HttpHeaderNames.CONTENT_TYPE,
                "text/plain; charset=utf-8");
            response.headers().set(
                HttpHeaderNames.CACHE_CONTROL, "no-store");
            response.headers().set(
                HttpHeaderNames.CONNECTION,
                HttpHeaderValues.CLOSE);
            HttpUtil.setContentLength(response, body.length);

            ctx.writeAndFlush(response)
                .addListener(ChannelFutureListener.CLOSE);
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            ctx.close();
        }
    }

    static final class ChatFrameHandler
            extends SimpleChannelInboundHandler<WebSocketFrame> {
        @Override
        public void userEventTriggered(
                ChannelHandlerContext ctx, Object evt) {
            if (evt instanceof WebSocketServerProtocolHandler
                    .HandshakeComplete) {
                WebSocketServerProtocolHandler.HandshakeComplete done =
                    (WebSocketServerProtocolHandler.HandshakeComplete) evt;

                String selected = done.selectedSubprotocol();
                Set<String> offered =
                    ctx.channel().attr(OFFERED).get();
                String principal =
                    ctx.channel().attr(PRINCIPAL).get();

                if (principal == null || selected == null
                        || offered == null
                        || !offered.contains(selected)) {
                    // Sau 101 chỉ còn WebSocket close, không HTTP 401.
                    ctx.close();
                    return;
                }
                ctx.channel().attr(SELECTED).set(selected);
            }
            ctx.fireUserEventTriggered(evt);
        }

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, WebSocketFrame frame) {
            String principal =
                ctx.channel().attr(PRINCIPAL).get();
            String protocol =
                ctx.channel().attr(SELECTED).get();

            if (principal == null || protocol == null) {
                close(ctx,
                    WebSocketCloseStatus.POLICY_VIOLATION.code());
                return;
            }

            if (frame instanceof PongWebSocketFrame) {
                return; // Có thể được protocol handler xử lý.
            }
            if (frame instanceof PingWebSocketFrame) {
                ctx.writeAndFlush(new PongWebSocketFrame(
                    frame.content().retain()));
                return;
            }
            if (!(frame instanceof TextWebSocketFrame)) {
                close(ctx,
                    WebSocketCloseStatus.INVALID_MESSAGE_TYPE.code());
                return;
            }

            TextWebSocketFrame text =
                (TextWebSocketFrame) frame;

            // FrameAggregator đã giới hạn bytes; vẫn
            // kiểm tra size theo business policy.
            if (text.content().readableBytes() > MAX_MESSAGE_BYTES) {
                close(ctx,
                    WebSocketCloseStatus.MESSAGE_TOO_BIG.code());
                return;
            }

            String body = text.text();
            // Demo chỉ echo thông tin vô hại. Production
            // cần parse schema và authorization từng action.
            String response = ("chat.v2".equals(protocol)
                    ? "v2:" : "v1:") + body;

            ctx.writeAndFlush(
                new TextWebSocketFrame(response))
                .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }

        private void close(
                ChannelHandlerContext ctx, int code) {
            ctx.writeAndFlush(new CloseWebSocketFrame(
                code, "Policy violation"))
                .addListener(ChannelFutureListener.CLOSE);
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            ctx.close();
        }
    }
}
```

### 10.3. Lưu ý khi đọc ví dụ

- **Trước `101`:** `OriginAuthGate` xem `FullHttpRequest`, xử lý lỗi bằng HTTP status, không đưa request không hợp lệ xuống handshaker.
- **Accepted path:** gate đặt principal và offered list vào `Channel.attr`, rồi gọi `ctx.fireChannelRead(req)`. Đây là bước chuyển ownership; không gọi `release(req)` nữa.
- **Rejected path:** gate gọi `ReferenceCountUtil.release(req)`, tạo response HTTP mới, ghi và đóng Channel.
- **Sau `101`:** `HandshakeComplete` xác nhận protocol đã chọn; business handler chỉ xử lý frame khi đã có principal và selected protocol.
- **Subprotocols:** phần handler trả prefix v1/v2 chỉ để mô phỏng sự phụ thuộc ngữ nghĩa. Khi dùng thực, tạo bộ parser/schema/version tương ứng.
- **Cookie parser:** demo xử lý cookie bằng `ServerCookieDecoder.STRICT`. Production phải có chính sách chặt với duplicate/ambiguous cookie headers, proxy normalization, session expiry/revocation và logging; parser cũng cần test với nhiều client/proxy.
- **Loopback:** server demo **không dùng TLS**. Không đưa credential thật qua `ws://` trên mạng public. Bật `wss://` và TLS certificate validation trong production.
- **SessionVerifier:** so sánh token từ environment chỉ giúp test; không coi một shared token dài tồn tại mãi là hệ thống identity thực tế.
- **Netty API:** khi nâng cấp bản Netty, kiểm tra tên enum/constants và `WebSocketServerProtocolConfig` builder signatures trong release đang dùng, rồi chạy tests.
- **Không blocking:** `main` dùng `sync()` được; gate và frame handler không gọi `get()`/`sync()`.

### 10.4. Cấu hình Origin của demo

Mẫu `OriginPolicy` chuẩn hóa chuỗi dạng `scheme://host:effectivePort`. Vì origin browser `http://localhost:3000` đã có port 3000, entry allowlist **phải** là `http://localhost:3000` (không lặp port). Đây cũng là giá trị đã dùng trong code demo:

```java
OriginPolicy origins = new OriginPolicy(Set.of(
    "http://localhost:3000"
));
```

Với `Origin: http://localhost:3000`, policy sẽ chấp nhận. Trong production, nên cấu hình allowlist `https://portal.example.test:443` cho trang HTTPS cùng scheme/host/port sau canonicalization. Giá trị origin phải được kiểm tra từ cấu hình trusted, không được suy ra từ `Host`/`X-Forwarded-Host` do client gửi.

## 11. Thử client browser với subprotocol

Sau khi server demo chạy và web page được phục vụ từ `http://localhost:3000`, ví dụ JavaScript:

```javascript
const socket = new WebSocket(
  "ws://localhost:9108/ws",
  ["chat.v2", "chat.v1"]
);

socket.addEventListener("open", () => {
  if (!["chat.v1", "chat.v2"].includes(socket.protocol)) {
    socket.close(1002, "Subprotocol mismatch");
    return;
  }
  console.log("Selected subprotocol:", socket.protocol);
  socket.send("hello");
});

socket.addEventListener("message", (event) => {
  console.log("Received:", event.data);
});

socket.addEventListener("close", (event) => {
  console.log("Closed", event.code, event.reason);
});

socket.addEventListener("error", () => {
  console.error("WebSocket connection failed");
});
```

### 11.1. Browser không tự lấy được cookie demo

Để gate chấp nhận, browser còn phải có cookie `session` hợp lệ được scope cho host đích. Trang chạy ở `http://localhost:3000` có thể nhận cookie từ một demo login route phù hợp; **không** dùng JS gắn `Cookie` header tùy ý — WebSocket constructor không cho đặt custom request headers.

Trong production, cookie nhạy cảm nên `HttpOnly` để JavaScript không đọc được, `Secure` và `SameSite` phù hợp. Demo không cung cấp login endpoint thực tế; thay bằng hệ thống login đã được bảo vệ hoặc test raw HTTP Upgrade với session fixture trong môi trường kiểm thử. Không coi chuỗi token từ environment là credential production.

### 11.2. Browser kiểm tra negotiated protocol

Giá trị `socket.protocol` là protocol server trả về hoặc chuỗi rỗng khi server không chọn. Nếu client yêu cầu một trong những subprotocol nhưng server trả token không nằm trong danh sách, browser thường sẽ từ chối handshake theo RFC 6455. Dù vậy, app cũng nên kiểm tra `protocol` để chọn message codec và không gửi schema không tương thích.

### 11.3. WebSocket constructor không có Authorization headers tùy ý

Không viết code tưởng tượng:

```javascript
// API WebSocket chuẩn KHÔNG có dạng options.headers này.
new WebSocket("wss://socket.example.test/ws", {
  headers: { Authorization: "Bearer ..." }
});
```

Nếu browser app cần bearer-based flow, có thể lấy **one-time ticket** qua HTTPS rồi dùng một cơ chế đã thiết kế và redaction cẩn thận, hoặc yêu cầu first-message authentication với giới hạn thật chặt trước khi cho phép business actions. Native clients có thể gửi `Authorization` theo API riêng.

## 12. Lựa chọn status khi từ chối handshake

Trước `101`, server có thể trả HTTP status theo policy:

| Tình huống | Response gợi ý | Ghi chú |
| --- | --- | --- |
| Không đúng path | `404 Not Found` | Không expose quá nhiều endpoint internals |
| Method không phù hợp | `405 Method Not Allowed` hoặc `400` | Nếu 405 cần đáp `Allow` hợp lệ |
| Origin thiếu/không được phép | `403 Forbidden` | Browser endpoint strict policy |
| Session thiếu/hết hạn | `403 Forbidden` (demo cookie-only), hoặc `401` kèm challenge | Theo policy; response `401` cần `WWW-Authenticate` phù hợp |
| Principal thiếu quyền | `403 Forbidden` | Authentication khác authorization |
| Subprotocol không phù hợp | `400 Bad Request` hoặc policy rõ | Không gửi 101 rồi nhận frame không hiểu |
| WebSocket version sai | `426 Upgrade Required` và version header theo RFC 6455 | Để Netty handshaker xử lý handshake chuẩn |
| Header/frame payload quá lớn | `400`/`413` hoặc đóng theo pipeline policy | Tránh tích lũy vô hạn |

Đừng trả thông tin khác biệt “token tồn tại nhưng user bị khóa” hoặc “session thuộc tenant X” cho anonymous attacker. Không ghi raw cookie, `Sec-WebSocket-Key`, bearer token hoặc payload nhạy cảm trong log.

### 12.1. HTTP 403 không phải CORS block

Nếu server trả 403 do Origin policy, đó là kiểm soát trực tiếp của WebSocket endpoint. Nó không phụ thuộc browser CORS preflight hay `Access-Control-Allow-Origin`. Một non-browser client có thể giả Origin để vượt gate này nhưng vẫn phải qua authentication/authorization.

### 12.2. Lỗi trước và sau 101

```text
Trước Upgrade:
  HTTP 400/401/403/404/426 + close

Sau Upgrade:
  WebSocket Close frame (1002, 1003, 1008, 1009, ...)
  + close Channel khi phù hợp
```

Close code 1008 thường dùng cho policy violation, 1009 cho message too big và 1003 cho unsupported data. Không dùng code 1006 trên wire vì nó dành cho báo cáo đóng bất thường, không phải giá trị gửi trong Close frame. HTTP status không còn hiệu lực khi protocol đã chuyển sang WebSocket.

## 13. Bắt buộc authorization cho từng message quan trọng

Authentication ở handshake tạo principal cho Channel, nhưng người dùng có thể được phép đọc room A mà không được publish room B. Vì vậy **không** làm:

```java
if (channel.attr(PRINCIPAL).get() != null) {
    allowAnyFrame();
}
```

Mẫu nguyên tắc:

```text
WebSocket Text message:
  parse JSON / binary frame theo selected subprotocol
    → validate type + schema + max bytes
    → resolve tenant/room/target từ message
    → authorization(principal, action, resource)
    → bounded business dispatch
    → response/result với correlation ID
```

### 13.1. Ví dụ kiểm tra quyền theo hành động

```java
// PSEUDOCODE: schema và aclService do ứng dụng định nghĩa.
Command command = parserFor(selectedProtocol).decode(text);
if (!aclService.can(principal, command.action(),
                    command.resource())) {
    closeOrSendError(WebSocketCloseStatus.POLICY_VIOLATION);
    return;
}
dispatchBounded(command);
```

Các method là abstraction ứng dụng, không có sẵn trong Netty. Cần kiểm tra authorization ngay khi xử lý message vì role/ACL có thể đã thay đổi sau handshake.

### 13.2. Subprotocol không cấp quyền

`chat.v2` có thể cho biết schema hỗ trợ `type: subscribe`, nhưng không tự cấp quyền subscribe mọi phòng chat. Ngay cả khi protocol và user đều hợp lệ, authorization từng action/tenant vẫn bắt buộc.


## 14. Session expiry, revocation và reconnect

WebSocket có thể tồn tại lâu hơn HTTP handshake. **Session được chấp nhận lúc mở kết nối không có nghĩa nó còn hợp lệ mãi mãi.** Đối với ứng dụng nhạy cảm, cần thiết kế:

- Expiry deadline theo session hoặc access token; đóng với WebSocket close code thích hợp khi session hết hạn.
- Logout/account lock/revocation: đóng tất cả Channel của session liên quan hoặc bắt buộc reauthentication.
- Thay đổi role/tenant: authorization cho từng action phải dùng trạng thái còn hiệu lực.
- Reauthentication nếu được phép: tạm khóa actions nhạy cảm, deadline ngắn, fail-closed.
- Reconnect: chạy lại đầy đủ Origin/auth/subprotocol checks; không tin lịch sử kết nối.
- Cleanup: cancel timers, room subscriptions, pending requests và retained buffers khi Channel inactive.

```mermaid
stateDiagram-v2
    [*] --> HANDSHAKE
    HANDSHAKE --> REJECTED: Origin/auth/protocol không hợp lệ
    HANDSHAKE --> OPEN: HTTP 101 + principal + selected protocol
    OPEN --> OPEN: Authorized message
    OPEN --> REAUTH: Session gần hết hạn
    REAUTH --> OPEN: Reauthentication OK
    REAUTH --> CLOSING: Timeout/revoked
    OPEN --> CLOSING: Logout/overload/policy
    CLOSING --> CLOSED: Close frame + Channel close
    REJECTED --> CLOSED
    CLOSED --> [*]
```

### 14.1. Không suy session từ IP

Nhiều người dùng có thể chung một IP qua NAT và một người dùng có thể chuyển IP vì VPN/mạng di động. `remoteAddress()` dùng cho network telemetry/limits, không thay session credential và identity đã xác minh.

### 14.2. Không block EventLoop khi revalidate

`EventLoop.schedule` thích hợp cho thời hạn nhẹ. Nếu cần truy cập Redis/DB/IdP, dùng async client hoặc bounded offload, sau đó dispatch kết quả trở lại Channel EventLoop trước khi đổi state. Callback cancellation/close phải trả quota và release đúng một lần.

## 15. Proxy, Host, SNI và trust boundary

Một WebSocket deployment thường có nhiều hop:

```text
Browser at https://portal.example.test
         │  wss://socket.example.test/ws
         ▼
Reverse proxy / CDN (TLS termination)
         │  ws://127.0.0.1:9108/ws (trusted internal hop)
         ▼
Netty backend
```

- `Origin` thường là **source browser origin**, không phải IP của Netty backend.
- `Host` là HTTP target authority/virtual host, không phải credential.
- `SNI` và TLS certificate/hostname validation thuộc transport security.
- `Forwarded`/`X-Forwarded-Host`/`X-Forwarded-Proto` chỉ đáng tin nếu xuất phát từ proxy đã được cấu hình tin cậy và proxy ghi đè giá trị client tự gửi.

Không xây dynamic origin allowlist từ `Host` hoặc `X-Forwarded-Host` chưa tin cậy. Không lấy chính việc kết nối đến backend từ một IP proxy làm bằng chứng người dùng đã được xác thực; nếu cần proxy authentication headers, phải khóa network boundary và xác thực hop.

### 15.1. Môi trường tách riêng

```text
Development: http://localhost:3000
Staging:     https://staging-portal.example.test:443
Production:  https://portal.example.test:443
Production:  https://admin.example.test:443
```

Không đem các origin localhost/staging sang production nếu không có lý do được review. Tránh wildcard subdomain tùy tiện khi subdomain có thể bị takeover hoặc thuộc tenant khác.

## 16. Không trộn subprotocol, extensions và authentication

| Cơ chế | Header | Dữ liệu nào được thương lượng? |
| --- | --- | --- |
| WebSocket protocol version | `Sec-WebSocket-Version` | Wire handshake/framing version, thường 13 |
| Application subprotocol | `Sec-WebSocket-Protocol` | `chat.v1`, `chat.v2`, custom wire contract |
| WebSocket extension | `Sec-WebSocket-Extensions` | Ví dụ `permessage-deflate` |
| Origin policy | `Origin` | Browser context được phép |
| Session/auth | `Cookie`, `Authorization`, ticket | Principal/session |
| TLS | TLS handshake, SNI | Encryption, server certificate/trust |

### 16.1. Không dùng Sec-WebSocket-Protocol chở bearer token

Browser cho phép gửi `Sec-WebSocket-Protocol` và server có thể lặp tên protocol được chọn trong response. Headers thường có trong proxy logs, tracing và developer tools. Token trong trường này dễ bị lộ và làm hỏng nghĩa application protocol. Dùng short-lived one-time ticket/secure cookie/first-message auth theo policy đã phân tích, không biến protocol ID thành password.

### 16.2. permessage-deflate cần policy riêng

Nếu bật `Sec-WebSocket-Extensions: permessage-deflate` trong tương lai:

- Kiểm tra đúng extension negotiation của client/server; `chat.v2` không có nghĩa compression tự được bật.
- Giới hạn **decompressed message bytes**, không chỉ compressed frame bytes.
- Đo CPU/memory per connection và context takeover behavior.
- Đánh giá length side-channel khi nén secrets cùng attacker-controlled input.
- Test fragmented text/binary frames, cancellation, oversized body và cleanup.

Demo chủ động `allowExtensions(false)` để cô lập bài toán Origin/auth/subprotocol.

### 16.3. Masking không phải danh tính

Client-to-server WebSocket frames phải được masked theo RFC 6455, server-to-client frames không mask. Kiểm tra masking là protocol validation, **không thay authentication** và không giúp tin Origin do non-browser client tự tạo.

### 16.4. WebSocket over HTTP/2 là cơ chế khác

WebSocket chạy trên HTTP/2 qua extended CONNECT (RFC 8441) không dùng HTTP/1.1 `Upgrade` theo đúng cùng pipeline. Cần HTTP/2 stream handlers, SETTINGS negotiation, subprotocol validation và origin/auth policy tương ứng. Không copy nguyên `WebSocketServerProtocolHandler` HTTP/1.1 sang HTTP/2 rồi tự kết luận hoạt động.

## 17. Giới hạn, backpressure và ByteBuf ownership

Sau `101`, HTTP `HttpObjectAggregator` không còn là bộ giới hạn cho WebSocket business frames. Cần bảo vệ nhiều lớp:

| Tài nguyên | Biện pháp |
| --- | --- |
| Handshake initial line/headers | `HttpServerCodec` size limits |
| Handshake HTTP body | `HttpObjectAggregator(maxContentLength)` |
| Handshake chờ auth | Deadline, concurrency cap |
| Số connections/user | Per-principal/per-tenant quota |
| Frame payload | `maxFramePayloadLength` |
| Fragmented logical message | `WebSocketFrameAggregator(maxContentLength)` |
| Message schema | JSON depth, field counts, body length |
| Messages/s | Rate limit theo principal và Channel |
| Outbound buffer | `Channel.isWritable()`, hard pending byte cap |
| Business I/O | Bounded async executor, không block EventLoop |
| Liveness | Ping/pong, idle & total deadlines |
| Session lifetime | Expiry/revocation |
| Room subscriptions | Max count, cleanup on close |

### 17.1. Không biến writability thành hard limit giả

`WriteBufferWaterMark` khiến Channel chuyển sang trạng thái unwritable khi outbound queue quá lớn, nhưng không tự dừng producer. Application phải giới hạn số ByteBuf đang chờ, tạm dừng nguồn dữ liệu và đóng khi client tiêu thụ quá chậm. `setAutoRead(false)` không thay thế quota message/inflight work.

### 17.2. Reference counting của WebSocketFrame

`TextWebSocketFrame` và `BinaryWebSocketFrame` là `ByteBufHolder`. `SimpleChannelInboundHandler<WebSocketFrame>` mặc định auto-release inbound frame sau callback. Đừng giữ `frame.content()` trong async task mà không copy/retain.

```java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, WebSocketFrame frame) {
    int n = frame.content().readableBytes();

    if (n > MAX_MESSAGE || !quota.tryReserve(n)) {
        return;
    }

    byte[] snapshot = new byte[n];
    frame.content().getBytes(
        frame.content().readerIndex(), snapshot);

    // Worker sở hữu snapshot; quota trả đúng một lần
    // dù thành công, timeout, rejection hay cancellation.
    submitBounded(snapshot);
}
```

`MAX_MESSAGE`, `quota` và `submitBounded` ở đây là abstraction ứng dụng, không phải API Netty tích hợp sẵn. Nếu dùng `retain()` thay vì copy, mỗi retain cần một release đúng owner, kể cả khi Channel close.

### 17.3. WebSocket không tự có application ACK

`ctx.writeAndFlush(new TextWebSocketFrame(...))` báo kết quả ghi local theo transport, không chứng minh peer đã đọc/xử lý nghiệp vụ. Nếu cần reliability end-to-end, thiết kế message ID, application ACK, timeout/deduplication và giới hạn pending requests theo subprotocol.

## 18. Kiểm thử Origin/auth/subprotocol gate bằng EmbeddedChannel

`EmbeddedChannel` cho phép đưa `DefaultFullHttpRequest` trực tiếp vào `OriginAuthGate`, không cần socket hay HTTP parser. Mục tiêu là kiểm tra **forward vs reject**, HTTP status và reference counting. Đặt test Java cùng package với `SecureWebSocketServer`; các nested classes của demo có package-private visibility.

### 18.1. Mã WebSocketGateEmbeddedTest.java

```java
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http.DefaultFullHttpRequest;
import io.netty.handler.codec.http.FullHttpRequest;
import io.netty.handler.codec.http.FullHttpResponse;
import io.netty.handler.codec.http.HttpHeaderNames;
import io.netty.handler.codec.http.HttpMethod;
import io.netty.handler.codec.http.HttpResponseStatus;
import io.netty.handler.codec.http.HttpVersion;

import java.util.Set;

public final class WebSocketGateEmbeddedTest {
    private static final String DEMO_TOKEN =
        "0123456789abcdef0123456789abcdef";

    private static EmbeddedChannel newGate() {
        return new EmbeddedChannel(
            new SecureWebSocketServer.OriginAuthGate(
                new SecureWebSocketServer.OriginPolicy(
                    Set.of("http://localhost:3000")),
                new SecureWebSocketServer
                    .DemoSessionVerifier(DEMO_TOKEN)));
    }

    private static FullHttpRequest request(
            String origin, String session, String protocol) {
        FullHttpRequest req = new DefaultFullHttpRequest(
            HttpVersion.HTTP_1_1, HttpMethod.GET, "/ws");

        if (origin != null) {
            req.headers().set(HttpHeaderNames.ORIGIN, origin);
        }
        if (session != null) {
            req.headers().set(
                HttpHeaderNames.COOKIE, "session=" + session);
        }
        if (protocol != null) {
            req.headers().set(
                "Sec-WebSocket-Protocol", protocol);
        }
        return req;
    }

    private static void expectRejected(
            FullHttpRequest input,
            HttpResponseStatus expected) {
        EmbeddedChannel ch = newGate();
        try {
            ch.writeInbound(input);
            ch.runPendingTasks();

            if (ch.readInbound() != null) {
                throw new AssertionError(
                    "Rejected handshake was forwarded");
            }

            FullHttpResponse response = ch.readOutbound();
            if (response == null) {
                throw new AssertionError("No HTTP rejection");
            }
            try {
                if (!expected.equals(response.status())) {
                    throw new AssertionError(
                        "Expected " + expected
                        + ", got " + response.status());
                }
            } finally {
                response.release();
            }

            if (input.refCnt() != 0) {
                throw new AssertionError(
                    "Rejected input was not released");
            }
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    private static void expectAccepted(FullHttpRequest input) {
        EmbeddedChannel ch = newGate();
        try {
            ch.writeInbound(input);
            FullHttpRequest forwarded = ch.readInbound();

            if (forwarded != input || input.refCnt() != 1) {
                throw new AssertionError(
                    "Ownership was not forwarded once");
            }

            try {
                String principal = ch.attr(
                    SecureWebSocketServer.PRINCIPAL).get();
                if (!"demo-user".equals(principal)) {
                    throw new AssertionError("Missing identity");
                }
            } finally {
                forwarded.release();
            }
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    public static void main(String[] args) {
        expectAccepted(request(
            "http://localhost:3000", DEMO_TOKEN, "chat.v2"));

        expectRejected(request(
            "https://attacker.invalid", DEMO_TOKEN, "chat.v2"),
            HttpResponseStatus.FORBIDDEN);

        expectRejected(request(
            "http://localhost:3001", DEMO_TOKEN, "chat.v2"),
            HttpResponseStatus.FORBIDDEN);

        expectRejected(request(
            "http://localhost:3000", null, "chat.v2"),
            HttpResponseStatus.FORBIDDEN);

        expectRejected(request(
            "http://localhost:3000", "bad", "chat.v2"),
            HttpResponseStatus.FORBIDDEN);

        expectRejected(request(
            "http://localhost:3000", DEMO_TOKEN, "unknown.v1"),
            HttpResponseStatus.BAD_REQUEST);

        expectRejected(request(
            "http://localhost:3000", DEMO_TOKEN, null),
            HttpResponseStatus.BAD_REQUEST);

        System.out.println("Security gate tests passed");
    }
}
```

### 18.2. Điều test chứng minh

- Chỉ request có Origin, cookie và subprotocol hợp lệ được forward.
- Origin khác scheme/host/port bị từ chối dù cookie đúng.
- Thiếu/sai session không được phép nâng cấp.
- Thiếu hoặc unsupported subprotocol bị từ chối.
- Input `FullHttpRequest` bị reject có `refCnt()==0`; input được accepted có ownership đúng cho downstream/test.
- Principal được gắn vào Channel attribute sau xác thực.

**Giới hạn:** Test chỉ kiểm tra security gate, chưa kiểm tra RFC 6455 `Sec-WebSocket-Accept`, `101` hoặc frame masking. Cần test toàn pipeline tiếp theo.

### 18.3. Ca kiểm thử âm tính nên bổ sung

```text
Origin absent, "null", empty, hoặc có hai header values
Origin http://localhost:3000.attacker.invalid
Origin http://localhost:3000@attacker.invalid
Origin https://localhost:3000 (scheme khác)
Origin http://localhost:3001 (port khác)
Sec-WebSocket-Protocol: CHAT.V2
Sec-WebSocket-Protocol: chat.v2, chat.v2
Sec-WebSocket-Protocol trống
Cookie có session trùng/ambiguous
Method POST, URI /ws/other
Credential quá dài, header quá dài
```

Với Origin parser, test cả IPv6, default port, IDN/punycode và proxy trusted headers nếu ứng dụng triển khai chúng. Không suy rằng test một URL prefix là đủ để chống CSWSH.


## 19. Kiểm thử HTTP 101 và subprotocol được chọn

Để kiểm tra đúng **HTTP Upgrade**, đưa raw HTTP/1.1 request qua `HttpServerCodec` → `HttpObjectAggregator` → gate → `WebSocketServerProtocolHandler`. Sau đó lấy outbound bytes của `EmbeddedChannel` để xem HTTP response và `Sec-WebSocket-Protocol`.

### 19.1. Mã WebSocketHandshakeEmbeddedTest.java

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http.HttpObjectAggregator;
import io.netty.handler.codec.http.HttpServerCodec;
import io.netty.handler.codec.http.websocketx.WebSocketFrameAggregator;
import io.netty.handler.codec.http.websocketx.WebSocketServerProtocolConfig;
import io.netty.handler.codec.http.websocketx.WebSocketServerProtocolHandler;

import java.io.ByteArrayOutputStream;
import java.nio.charset.StandardCharsets;
import java.util.Locale;
import java.util.Set;

public final class WebSocketHandshakeEmbeddedTest {
    private static final String TICKET =
        "0123456789abcdef0123456789abcdef";

    private static EmbeddedChannel newServer() {
        WebSocketServerProtocolConfig config =
            WebSocketServerProtocolConfig.newBuilder()
                .websocketPath("/ws")
                .subprotocols("chat.v2,chat.v1")
                .checkStartsWith(false)
                .allowExtensions(false)
                .maxFramePayloadLength(16 * 1024)
                .handshakeTimeoutMillis(10_000)
                .build();

        return new EmbeddedChannel(
            new HttpServerCodec(),
            new HttpObjectAggregator(8192),
            new SecureWebSocketServer.OriginAuthGate(
                new SecureWebSocketServer.OriginPolicy(
                    Set.of("http://localhost:3000")),
                new SecureWebSocketServer
                    .DemoSessionVerifier(TICKET)),
            new WebSocketServerProtocolHandler(config),
            new WebSocketFrameAggregator(16 * 1024),
            new SecureWebSocketServer.ChatFrameHandler());
    }

    private static String handshake(
            String origin, String token, String subprotocol) {
        return "GET /ws HTTP/1.1\r\n"
            + "Host: localhost:9108\r\n"
            + "Upgrade: websocket\r\n"
            + "Connection: Upgrade\r\n"
            + "Sec-WebSocket-Version: 13\r\n"
            + "Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==\r\n"
            + "Origin: " + origin + "\r\n"
            + "Cookie: session=" + token + "\r\n"
            + "Sec-WebSocket-Protocol: " + subprotocol + "\r\n"
            + "\r\n";
    }

    private static String collectOutbound(EmbeddedChannel ch)
            throws Exception {
        ByteArrayOutputStream bytes =
            new ByteArrayOutputStream();

        ByteBuf part;
        while ((part = ch.readOutbound()) != null) {
            try {
                byte[] segment = new byte[part.readableBytes()];
                part.readBytes(segment);
                bytes.write(segment);
            } finally {
                part.release();
            }
        }
        return bytes.toString(
            StandardCharsets.ISO_8859_1.name());
    }

    public static void main(String[] args) throws Exception {
        EmbeddedChannel accepted = newServer();
        try {
            accepted.writeInbound(Unpooled.copiedBuffer(
                handshake("http://localhost:3000",
                          TICKET, "chat.v2"),
                StandardCharsets.US_ASCII));
            accepted.runPendingTasks();

            String response = collectOutbound(accepted);
            if (!response.startsWith(
                    "HTTP/1.1 101 Switching Protocols")) {
                throw new AssertionError(
                    "WebSocket Upgrade not accepted");
            }
            if (!response.toLowerCase(Locale.ROOT).contains(
                    "sec-websocket-protocol: chat.v2")) {
                throw new AssertionError(
                    "Wrong selected subprotocol");
            }
        } finally {
            accepted.finishAndReleaseAll();
        }

        EmbeddedChannel forbidden = newServer();
        try {
            forbidden.writeInbound(Unpooled.copiedBuffer(
                handshake("https://attacker.invalid",
                          TICKET, "chat.v2"),
                StandardCharsets.US_ASCII));
            forbidden.runPendingTasks();

            String response = collectOutbound(forbidden);
            if (!response.startsWith(
                    "HTTP/1.1 403 Forbidden")) {
                throw new AssertionError(
                    "Origin policy bypassed");
            }
        } finally {
            forbidden.finishAndReleaseAll();
        }

        System.out.println("Handshake tests passed");
    }
}
```

### 19.2. Những gì test chứng minh

- Request hợp lệ đi qua gate và nhận `101 Switching Protocols`.
- `Sec-WebSocket-Protocol` server gửi khớp token client đề xuất.
- Request đến từ Origin không được phép không nhận `101` dù cookie đúng.
- Outbound HTTP bytes được thu từ **tất cả** ByteBuf của `EmbeddedChannel`, không giả định HTTP codec chỉ tạo một buffer.
- Test release từng ByteBuf được lấy ra và giải phóng queued messages khi kết thúc.

Đây là pipeline test trong process, **chưa** kiểm chứng browser cookie policy, TLS, load balancer hoặc WebSocket framing mask trên socket thật. Những vấn đề đó cần integration test.

### 19.3. Test giao thức không đồng thuận

Đổi `Sec-WebSocket-Protocol` thành `unknown.v1`, `CHAT.V2` hoặc bỏ header. Gate của demo phải từ chối trước `101`. Đổi thành `chat.v1` thì server phải trả protocol v1, và application parser dùng đúng v1. Nếu cả v1/v2 được gửi, cần đo selection của bản Netty đang dùng; không tự đoán priority chưa test.

### 19.4. Test masking và text frames trên transport

Trong integration test, browser hoặc WebSocket client đúng chuẩn gửi client-to-server **masked** frames. Server phải decode được và không chấp nhận malformed/unmasked frames khi client masking là bắt buộc. Đồng thời kiểm tra server-to-client frames không được masked.

Nếu dùng `EmbeddedChannel` để kiểm tra frame level, nên tạo một client pipeline có WebSocket frame encoder (với masking phía client) và một server pipeline có decoder tương ứng; trao đổi `ByteBuf` ở hai phía rồi assert text/binary/control semantics. Không tạo frames thủ công sai chuẩn rồi coi kết quả là interoperability.

## 20. Ma trận kiểm thử trên mạng thật

Bộ kiểm thử nên chạy trên `ws://` loopback cho demo và `wss://` staging/production-like, sử dụng browser cùng các native clients thực tế.

| Trường hợp | Dữ liệu/kịch bản | Kết quả |
| --- | --- | --- |
| Origin allowlist | Browser từ trang được phép | Handshake thành công nếu auth hợp lệ |
| Cross-origin browser | Trang không được phép, cookie vẫn có thể được gửi | Từ chối trước 101 |
| Origin thiếu | Native/no Origin vào browser-only endpoint | Từ chối theo policy |
| Origin giá trị null | Sandboxed/opaque origin | Từ chối trừ khi có ngoại lệ đã review |
| Host suffix spoof | `https://portal.example.test.evil.invalid` | Từ chối |
| Scheme/port mismatch | HTTP thay HTTPS, port khác | Từ chối |
| Duplicate Origin headers | Hai header hoặc list không hợp lệ | Từ chối |
| Session hợp lệ | Cookie đúng, chưa hết hạn | Có principal attr, có thể nâng cấp |
| Session thiếu/sai/hết hạn | Không xác thực được | Từ chối trước 101 |
| Session bị thu hồi khi đang mở | Logout hoặc revoke | Đóng hoặc reauthenticate theo policy |
| Auth store chậm | Timeout/rejection | Không block EventLoop, cleanup |
| No subprotocol | Thiếu Sec-WebSocket-Protocol | Từ chối khi protocol bắt buộc |
| Unknown-only subprotocol | `other.v1` | Không 101 |
| Offered supported | `chat.v1` hoặc `chat.v2` | Chọn đúng một offered protocol |
| Case mismatch | `CHAT.V2` | Không coi bằng `chat.v2` nếu policy strict |
| Invalid WebSocket key/version | RFC 6455 malformed | Netty từ chối handshake |
| Frame quá lớn | Quá maxFrame hoặc max logical message | Đóng 1009 / reject theo policy |
| Fragmented text | Text + continuation frames | Không bỏ byte, không vượt cap |
| Unmasked client frame | Protocol invalid | Từ chối theo decoder policy |
| Ping/Pong | Heartbeat từ client/server | Đáp ứng/timeout policy đúng |
| Unauthorized business action | User join room không được phép | Reject/close, không lộ data |
| Rate flood | Quá messages/s | Throttle/drop/close có quota |
| Slow receiver | Server gửi nhanh, client đọc chậm | Bounded queue, backpressure |
| Reconnect | Close rồi kết nối lại | Revalidate Origin/auth/subprotocol |
| TLS invalid certificate | Browser/native client | Không bỏ qua certificate validation |
| Proxy Upgrade | Reverse proxy có hỗ trợ WebSocket | Headers/connection lifecycle đúng |
| HTTP/2 extended CONNECT | Nếu bật RFC 8441 | Test handler riêng, không giả định Upgrade |
| Shutdown | Channel có subscriptions/timers | Cleanup không leak |

### 20.1. Bảo vệ trước trạng thái half-open

WebSocket ping/pong dùng kiểm tra liveness, nhưng không thay tổng session deadline. Một connection có thể đang gửi ping hợp lệ mà vẫn thực hiện hành vi không được phép. Phải giám sát cả heartbeat, authentication lifetime và action authorization.

### 20.2. Tránh thay đổi security policy theo IP

Nếu app chạy sau proxy, nguồn `remoteAddress()` thường là địa chỉ proxy. Rate limiting cần hiểu trusted proxy configuration và identity/session. Đừng chỉ cho phép Origin do proxy thêm vào mà bỏ qua việc client có thể tự giả Origin.

### 20.3. Khi Browser không gửi Cookie như mong đợi

Kiểm tra cookie `Domain`, `Path`, `SameSite`, `Secure`, URL `ws://` vs `wss://`, cross-site context và policy browser. Không sửa bằng cách vô hiệu Origin check hoặc chuyển long-lived session token vào query string. Nếu cần cross-site access chính đáng, phải thiết kế ticket/auth contract có kiểm chứng và threat review.

## 21. Observability và cảnh báo

Ghi nhận kết quả security gate và handshake **không kèm bí mật**. Một số metrics hữu ích:

| Metric | Mục đích |
| --- | --- |
| `ws_handshake_attempts_total{result="accepted"}` | Tỷ lệ Upgrade được chấp nhận |
| `ws_handshake_rejected_total{reason="origin"}` | Nguồn bị Origin policy chặn |
| `ws_handshake_rejected_total{reason="auth"}` | Xác thực thất bại |
| `ws_handshake_rejected_total{reason="subprotocol"}` | Không thỏa thuận được protocol |
| `ws_handshake_latency_seconds` | Thời gian từ HTTP GET tới 101/reject |
| `ws_connections_active{protocol="chat.v2"}` | Connections theo subprotocol đã chọn |
| `ws_messages_received_total{type=...}` | Thống kê message types đã validate |
| `ws_messages_rejected_total{reason=...}` | Schema/authorization/quota rejects |
| `ws_frames_too_large_total` | Frame/message vượt giới hạn |
| `ws_outbound_pending_bytes` | Backpressure/memory pressure |
| `ws_connection_duration_seconds` | Tuổi thọ kết nối |
| `ws_session_revocations_total` | Disconnect do session revoke |
| `ws_close_total{code=...}` | Lý do WebSocket close |

### 21.1. Không log raw credentials

Tránh log raw `Cookie`, `Authorization`, one-time ticket, WebSocket body, identity secrets hay full URL chứa query token. Metrics labels phải có cardinality thấp như `originPolicy="allowed/denied"`, `subprotocol="chat.v1/chat.v2"`, `errorClass`, không dùng raw session/user/IP làm label.

### 21.2. Dấu hiệu vận hành bất thường

Một đợt tăng `origin_reject` có thể là CSWSH probing hoặc lỗi cấu hình frontend origin. `auth_reject` tăng có thể do session expire, cookie scope hoặc tấn công. `subprotocol_reject` tăng sau deploy thường báo frontend/backend version mismatch. Hãy phân biệt security incident và rollout mismatch trước khi đổi policy.

### 21.3. Đừng biến origin allowlist thành cấu hình im lặng

Khi deploy, nên log **danh sách Origin đã chuẩn hóa** ở mức metadata không nhạy cảm, config revision và phiên bản subprotocols mà server hỗ trợ. Có staging integration test để xác nhận frontend origin thực đã được allow, thay vì tắt kiểm tra cho qua.

## 22. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Tin cấu hình CORS đã bảo vệ WebSocket | CSWSH vẫn xảy ra | Origin allowlist ở WS handshake |
| Chấp nhận Origin chỉ vì nó có header | Attacker site vẫn kết nối | So sánh chính xác scheme/host/port |
| Kiểm tra Origin bằng `startsWith` | Suffix spoofing | Parse URI và canonicalize |
| Cho phép mọi Origin với cookie session | Cross-site action/read khi cookie được gửi | Strict browser allowlist |
| Coi Origin là authentication | Native client có thể giả Origin | Session/token/mTLS + authorization |
| Cho phép `Origin: null` mặc định | Opaque origin ngoài dự kiến | Reject trừ khi policy riêng |
| Tin `X-Forwarded-Host` từ client | Origin allowlist bypass | Chỉ tin trusted proxies |
| Chỉ kiểm tra cookie tồn tại | Chấp nhận session giả/hết hạn | Verify expiry/revocation/tenant |
| Dùng WebSocket JS với custom Authorization header không có trong API | Client không chạy | Cookie hoặc ticket flow phù hợp |
| Đưa bearer token vào Sec-WebSocket-Protocol | Leak/log, sai protocol meaning | Token channel tách biệt |
| Cho token dài hạn vào URL query | Leak qua logs/tracing | One-time ticket + redaction nếu cần |
| Chỉ xác thực sau 101, nhưng vẫn xử lý business frames | Lộ dữ liệu cho client chưa auth | Gate trước Upgrade hoặc locked state |
| Cho unknown-only subprotocol vẫn Upgrade | Không thống nhất payload format | Reject nếu protocol bắt buộc |
| Trả protocol không được client đề xuất | Browser/peer từ chối handshake | Chọn từ intersection |
| Coi `chat.v2` là permission grant | Unauthorized actions | Per-message authorization |
| Handler tự release request đã forward | Use-after-release/double release | Một owner, rõ đường forward/reject |
| Giữ ByteBuf sau auto-release | Leak/IllegalReferenceCountException | Snapshot/retain có cleanup |
| Dùng HttpObjectAggregator làm WebSocket frame cap | Frame flooding | WebSocketFrameAggregator + quotas |
| Quên session expiry trên kết nối dài | Revoked user vẫn giữ connection | Expiry/revocation/reauth |
| Bật permessage-deflate không có decoded quota | Memory/CPU abuse | Compression policy/limits |
| Gửi HTTP 401 sau khi đã 101 | HTTP bytes sai wire protocol | WebSocket close frame |
| Bỏ qua TLS certificate verification | MITM credential/session | WSS + verify trust/SNI/hostname |
| Chỉ test EmbeddedChannel | Không thấy browser cookies/proxy/TLS | Integration tests |

## 23. Bài tập thực hành

**Bài 1 — Origin exact match.** Tạo allowlist `https://portal.example.test:443` và kiểm tra allowed/disallowed cases: port mặc định, scheme khác, suffix domain, userinfo, null/missing, duplicate Origin.

**Bài 2 — CSWSH threat model.** Vẽ luồng browser đã đăng nhập, attacker site gọi WebSocket server. Chỉ ra lúc cookie có thể được gửi và nơi Origin gate chặn truy cập.

**Bài 3 — CORS khác WebSocket.** Giải thích vì sao `Access-Control-Allow-Origin` cho REST endpoint không thể thay `Origin` check trong WS handshake.

**Bài 4 — Gate trước Upgrade.** Dùng `ChannelInboundHandlerAdapter` và `FullHttpRequest` để trả HTTP 403 trước `WebSocketServerProtocolHandler` khi Origin sai; test không xuất `101`.

**Bài 5 — Ownership.** Thử forward request từ `SimpleChannelInboundHandler<FullHttpRequest>` có auto-release mà không retain để quan sát lỗi trong test. Sửa bằng `ChannelInboundHandlerAdapter` hoặc chuyển ownership đúng.

**Bài 6 — Session cookie.** Thay `DemoSessionVerifier` bằng interface `SessionVerifier` đọc session cache async, có expiry/revoke/tenant; không block EventLoop.

**Bài 7 — Browser credential.** Trình bày cách browser WebSocket JS dùng cookie session và vì sao không thể tự set header `Authorization` như với fetch.

**Bài 8 — One-time ticket.** Thiết kế ticket có expiry rất ngắn, single-use nonce, audience và redaction. Phân tích trade-off nếu ticket đi qua query string.

**Bài 9 — Subprotocol bắt buộc.** Server hỗ trợ `chat.v2,chat.v1`; test `chat.v2`, `chat.v1`, unknown-only, missing, duplicates, khác casing.

**Bài 10 — Selection order.** Client đề xuất `chat.v1,chat.v2` và ngược lại. Xác minh server handler chọn protocol nào trong phiên bản Netty đang dùng, không tự đoán.

**Bài 11 — HandshakeComplete.** Dùng `WebSocketServerProtocolHandler.HandshakeComplete` để ghi selected protocol vào Channel attr; đảm bảo business handler không xử lý text frame trước khi xác thực.

**Bài 12 — Role authorization.** Triển khai `joinRoom`, `publish`, `subscribe` với ACL theo principal/tenant/room. Test user hợp lệ nhưng hành động không được phép.

**Bài 13 — Session revocation.** Mở WebSocket, logout trên HTTPS, phát signal revoke; server đóng kết nối hoặc yêu cầu reauth trong deadline.

**Bài 14 — Slow auth store.** Mô phỏng tra cứu Redis chậm; dùng async callback với timeout, channelInactive race cleanup và hạn mức pending handshakes.

**Bài 15 — Fragmentation.** Gửi fragmented text frames với tổng payload vượt cap; đảm bảo server đóng theo policy, không tích lũy ByteBuf vô hạn.

**Bài 16 — Masking.** Gửi unmasked client frame trong test transport; assert decoder xử lý đúng protocol violation.

**Bài 17 — Backpressure.** Client nhận chậm, server gửi 10.000 responses; dùng hard pending byte cap và `channelWritabilityChanged` để tránh OOM.

**Bài 18 — WebSocket compression.** Thử `permessage-deflate` trong lab, giới hạn decoded bytes và đánh giá length side-channel với secret+attacker text.

**Bài 19 — Reverse proxy.** Deploy sau một trusted proxy, kiểm tra Origin, Host, SNI, Forwarded headers và Upgrade; xác minh no spoofing từ direct client.

**Bài 20 — WebSocket over HTTP/2.** So sánh HTTP/1.1 Upgrade với RFC 8441 extended CONNECT, chỉ ra những handler/SETTINGS cần kiểm chứng riêng.

**Bài 21 — Security dashboard.** Đo số 101, rejects theo origin/auth/subprotocol, active connections, frame size rejects, close codes và memory pressure; không lộ credentials trong labels.

**Bài 22 — Reconnect.** Client tự reconnect với cookie đã hết hạn và protocol phiên bản cũ; server phải chạy lại gate và từ chối nếu không đáp contract.

## 24. Câu hỏi tự kiểm tra

1. Origin trong WebSocket handshake nói về trang nguồn hay WebSocket URL đích?
2. `Host` và `Origin` có bắt buộc bằng nhau không?
3. Browser WebSocket có áp CORS preflight như fetch/XHR không?
4. CSWSH xảy ra trong điều kiện nào?
5. Vì sao SameSite cookie không thay thế Origin allowlist?
6. Vì sao Origin do native client gửi không phải bằng chứng danh tính?
7. Vì sao `startsWith("https://portal.example")` không an toàn?
8. Tại sao phải so sánh scheme và effective port?
9. `Origin: null` có nên chấp nhận mặc định không?
10. Khi nào một browser-only endpoint nên từ chối thiếu Origin?
11. Browser WebSocket JS có thể đặt `Authorization` custom header không?
12. Cookie-based session cần những kiểm tra gì ngoài cookie có mặt?
13. Nếu auth lookup phải gọi DB đồng bộ, có được chạy trên EventLoop không?
14. Vì sao cần authentication trước `101` khi có thể?
15. `Sec-WebSocket-Version`, `Sec-WebSocket-Protocol` và `Sec-WebSocket-Extensions` khác nhau thế nào?
16. Server được trả subprotocol không nằm trong danh sách client offer không?
17. Khi nào server được bỏ header selected subprotocol, khi nào phải reject?
18. `HandshakeComplete` giúp xác nhận điều gì?
19. Vì sao `chat.v2` không phải authorization grant?
20. Khi `FullHttpRequest` bị reject, ai release?
21. Khi request được forward bằng `fireChannelRead`, gate có nên release tiếp không?
22. `HttpObjectAggregator` có giới hạn tổng WebSocket message sau Upgrade không?
23. Fragmented WebSocket frames cần giới hạn ra sao?
24. Sau `101` có được gửi HTTP `401` để từ chối action không?
25. Session hết hạn khi Channel vẫn mở nên xử lý thế nào?
26. Vì sao không đặt raw bearer token vào subprotocol header?
27. Tại sao `wss://` và certificate verification cần thiết?
28. `WriteBufferWaterMark` có tạo hard outbound byte cap không?
29. Có thể nhận biết subprotocol mismatch bằng `EmbeddedChannel` ra sao?
30. HTTP/2 extended CONNECT có giống HTTP/1.1 Upgrade không?

**Kết luận:** Bảo vệ WebSocket server trong Netty cần một **security gate trước HTTP 101**: kiểm tra Origin theo scheme/host/port chính xác, xác thực session/token và quyền truy cập endpoint, thương lượng application subprotocol được cả hai bên chấp nhận, sau đó mới cho phép frame processing. Origin giúp giảm CSWSH từ browser nhưng không thay identity; session hợp lệ cũng không thay authorization từng message. `WebSocketServerProtocolHandler` giải quyết RFC 6455 handshake và frame protocol, còn ứng dụng phải quản lý session expiry, quotas, ByteBuf ownership, TLS, backpressure và kiểm thử cả reject/success paths. `EmbeddedChannel` kiểm tra pipeline/ownership; integration test với browser, WSS và proxy chứng minh bảo vệ thực sự trong deployment.

## Tài liệu tham khảo

- [Netty 4.x — User Guide](https://netty.io/wiki/user-guide-for-4.x.html)
- [Netty 4.1 API — WebSocketServerProtocolHandler](https://netty.io/4.1/api/io/netty/handler/codec/http/websocketx/WebSocketServerProtocolHandler.html)
- [Netty 4.1 API — WebSocketServerProtocolConfig](https://netty.io/4.1/api/io/netty/handler/codec/http/websocketx/WebSocketServerProtocolConfig.html)
- [Netty 4.1 API — WebSocketServerHandshakerFactory](https://netty.io/4.1/api/io/netty/handler/codec/http/websocketx/WebSocketServerHandshakerFactory.html)
- [Netty 4.1 API — WebSocketFrameAggregator](https://netty.io/4.1/api/io/netty/handler/codec/http/websocketx/WebSocketFrameAggregator.html)
- [Netty 4.1 API — TextWebSocketFrame](https://netty.io/4.1/api/io/netty/handler/codec/http/websocketx/TextWebSocketFrame.html)
- [Netty 4.1 API — WebSocketCloseStatus](https://netty.io/4.1/api/io/netty/handler/codec/http/websocketx/WebSocketCloseStatus.html)
- [Netty 4.1 API — HttpServerCodec](https://netty.io/4.1/api/io/netty/handler/codec/http/HttpServerCodec.html)
- [Netty 4.1 API — HttpObjectAggregator](https://netty.io/4.1/api/io/netty/handler/codec/http/HttpObjectAggregator.html)
- [Netty 4.1 API — ServerCookieDecoder](https://netty.io/4.1/api/io/netty/handler/codec/http/cookie/ServerCookieDecoder.html)
- [Netty 4.1 API — SimpleChannelInboundHandler](https://netty.io/4.1/api/io/netty/channel/SimpleChannelInboundHandler.html)
- [Netty 4.1 API — EmbeddedChannel](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html)
- [Netty — Reference Counted Objects](https://netty.io/wiki/reference-counted-objects.html)
- [RFC 6455 — The WebSocket Protocol](https://www.rfc-editor.org/rfc/rfc6455.html)
- [RFC 8441 — Bootstrapping WebSockets with HTTP/2](https://www.rfc-editor.org/rfc/rfc8441.html)
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html)
- [OWASP — WebSocket Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/WebSocket_Security_Cheat_Sheet.html)
- [OWASP — Cross-Site WebSocket Hijacking](https://owasp.org/www-community/attacks/Cross-Site_WebSocket_Hijacking)
- [MDN — WebSocket API](https://developer.mozilla.org/en-US/docs/Web/API/WebSocket)


