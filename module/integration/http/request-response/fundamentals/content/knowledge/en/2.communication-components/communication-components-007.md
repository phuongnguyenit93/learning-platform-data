# Phân biệt kết nối mạng, yêu cầu HTTP và phiên người dùng

Trong giao tiếp HTTP request–response, ba khái niệm **kết nối mạng (network connection)**, **yêu cầu HTTP (HTTP request)** và **phiên người dùng (user session)** thường xuất hiện cùng lúc nhưng có **vòng đời, trạng thái và trách nhiệm khác nhau**. Một kết nối có thể chở nhiều request; một phiên đăng nhập có thể tồn tại qua nhiều kết nối; và một request có thể được gửi mà không có phiên đăng nhập nào.

Nhầm lẫn ba lớp này dẫn đến những nhận định sai như “ngắt TCP thì người dùng đăng xuất”, “mỗi request mở một socket”, “đã có kết nối TLS thì đã xác thực người dùng”, hoặc “timeout nghĩa là server chưa xử lý”. Bài học trong nhóm **Thành phần giao tiếp** sẽ lần theo URL, method, header, body, status, giao thức và kết nối để phân biệt rõ từng lớp, rồi áp dụng vào cookie, API token, cache, redirect, cân bằng tải và xử lý lỗi.

## 1. Ba khái niệm, ba câu hỏi khác nhau

| Khái niệm | Câu hỏi nó trả lời | Phạm vi / vòng đời điển hình | Dấu hiệu thường quan sát |
| --- | --- | --- | --- |
| **Kết nối mạng** | Hai đầu mút đang truyền byte qua đường nào? | Tồn tại trong thời gian thiết lập và duy trì một chặng kết nối; có thể được tái sử dụng | IP/port, TCP connection, TLS handshake, QUIC connection, timeout |
| **HTTP request–response** | Lần này client yêu cầu thao tác gì trên tài nguyên nào và nhận kết quả gì? | Mỗi lượt trao đổi HTTP logic, có thể chia sẻ kết nối với các request khác | URL/path, method, headers, body, status code, response headers/body |
| **Phiên người dùng** | Hệ thống nhận biết và duy trì ngữ cảnh tương tác của người dùng qua các request như thế nào? | Do ứng dụng định nghĩa: từ lúc tạo/đăng nhập đến khi hết hạn, đăng xuất hoặc bị thu hồi | Session cookie, server-side session store, bearer token, identity đã xác thực |

Phân biệt ngắn gọn:

- **Connection** là **đường truyền**. Nó không tự chứa quy tắc “người dùng A đã đăng nhập”.
- **Request** là **thông điệp yêu cầu cụ thể**. Mỗi request mang method, target, headers và có thể có body riêng.
- **User session** là **ngữ cảnh ở tầng ứng dụng/xác thực** được liên kết qua nhiều request; HTTP không tự tạo phiên đăng nhập chỉ vì kết nối còn mở.

Ba vòng đời có thể liên hệ với nhau nhưng không có ánh xạ một–một. Đặc biệt, một kết nối TCP giữa reverse proxy và origin có thể được **tái sử dụng cho request thuộc nhiều người dùng khác nhau**; không được dùng kết nối đó làm bằng chứng danh tính người dùng.

### Sơ đồ tổng quan

```mermaid
flowchart TB
    S["Phiên ứng dụng của người dùng A\nCookie hoặc token có thời hạn"] --> R1["Request 1: GET /v1/me"]
    S --> R2["Request 2: GET /v1/orders"]
    S --> R3["Request 3: POST /v1/orders"]
    R1 --> C1["Kết nối mạng X"]
    R2 --> C1
    R3 --> C2["Kết nối mạng Y"]
    C1 --> O["HTTP server / gateway"]
    C2 --> O
```

Sơ đồ cho thấy **một phiên** có thể liên kết **nhiều request**; các request ấy có thể dùng **một hoặc nhiều kết nối**, tùy HTTP version, khả năng tái sử dụng kết nối, route và tình trạng mạng.

## 2. Kết nối mạng: nơi byte được truyền

Với URL `https://api.example.test/v1/products/42`, client thường phải có một đường truyền tới đầu mút mạng phục vụ tên miền đó:

1. Phân tích URL để lấy scheme, host, port, path và query.
2. Phân giải tên miền nếu cần; DNS cache hoặc cơ chế cấu hình có thể làm bước này không xuất hiện ở mọi lần gọi.
3. Thiết lập kết nối/transport tới endpoint, có thể là CDN hoặc gateway thay vì origin.
4. Với HTTPS, thiết lập bảo mật bằng TLS; HTTP/3 sử dụng QUIC tích hợp TLS 1.3, còn HTTP/1.1 và HTTP/2 thường chạy trên TCP/TLS khi dùng HTTPS.
5. Truyền các thông điệp HTTP qua đường đã có; có thể gửi thêm request trên cùng kết nối hoặc tạo kết nối khác.

**DNS lookup không phải là một HTTP request**, còn router/NAT thường chỉ xử lý tầng mạng và không trở thành HTTP server chỉ vì gói tin đi qua chúng.

### 2.1. TCP connection và TLS connection không đồng nghĩa phiên đăng nhập

Một TCP connection thường được nhận diện theo các endpoint IP/port và protocol trong phạm vi mạng. TLS tạo kênh bảo mật trên transport thích hợp, giúp bảo vệ dữ liệu truyền và xác thực đầu mút theo cấu hình chứng chỉ. TLS có thể hỗ trợ **session resumption** để rút ngắn quá trình bắt tay bảo mật sau này.

Dù thuật ngữ “TLS session” tồn tại, nó **không phải user session của ứng dụng**. Một người đăng nhập bằng cookie hôm nay không có nghĩa cookie gắn vĩnh viễn với đúng một TLS connection; kết nối cũ đóng đi và kết nối mới thiết lập không mặc nhiên làm mất trạng thái đăng nhập.

Ngược lại, thiết lập TLS thành công với `api.example.test` chỉ có nghĩa client đã thiết lập kênh bảo mật tới endpoint được xác minh theo cơ chế TLS. Nó **không chứng minh client đang đăng nhập với tư cách một người dùng ứng dụng**.

### 2.2. Kết nối được tái sử dụng

```mermaid
sequenceDiagram
    participant C as Client
    participant H as HTTP/1.1 server

    Note over C,H: Một TCP/TLS connection được duy trì
    C->>H: GET /v1/products/42
    H-->>C: 200 OK + body
    C->>H: GET /v1/products/43
    H-->>C: 200 OK + body
    C->>H: POST /v1/cart
    H-->>C: 201 Created
    Note over C,H: Connection có thể đóng sau đó
```

Ở HTTP/1.1, connection thường có thể được giữ để xử lý nhiều request tuần tự. Trong HTTP/2, một connection có thể có **nhiều stream đang hoạt động đồng thời** (multiplexing). Với HTTP/3, các request có thể dùng stream trong một **QUIC connection**, giảm một số vấn đề chặn đầu dòng ở tầng transport so với HTTP/2 trên TCP.

| Phiên bản | Transport điển hình | Nhiều HTTP request dùng chung kết nối? | Đặc điểm dễ nhớ |
| --- | --- | --- | --- |
| HTTP/1.1 | TCP; HTTPS dùng TLS trên TCP | Có, thường tái sử dụng tuần tự; pipelining ít được dùng trong thực tế | Giảm chi phí mở kết nối lại |
| HTTP/2 | TCP; HTTPS dùng TLS trên TCP | Có, nhiều stream có thể đồng thời | Multiplexing trong cùng kết nối |
| HTTP/3 | QUIC trên UDP, có bảo mật TLS 1.3 trong QUIC | Có, nhiều stream trên một QUIC connection | Không dựa trên TCP; stream độc lập theo cơ chế QUIC |

HTTP version ảnh hưởng **cách chuyên chở request** nhưng không đổi ý nghĩa cơ bản của `GET`, `POST`, status `200`/`404` hay chức năng của session cookie.

### 2.3. Một request có thể đi qua nhiều kết nối

```mermaid
flowchart LR
    B["Browser"] -->|"HTTPS / HTTP/3"| E["CDN"]
    E -->|"HTTPS / HTTP/2"| G["Gateway"]
    G -->|"HTTP/1.1 nội bộ"| O["Origin API"]
```

Một HTTP request logic được chuyển tiếp qua nhiều chặng, nhưng mỗi chặng có thể có kết nối, protocol version và TLS endpoint riêng. Vì vậy:

- Browser báo `HTTP/3` không chứng minh origin nhận HTTP/3.
- Client nhận `502 Bad Gateway` có thể do lỗi kết nối **gateway → origin**, dù kết nối **client → gateway** hoàn toàn hoạt động.
- Origin nhìn thấy IP của gateway như peer trực tiếp; nếu cần thông tin client ban đầu, phải dùng cơ chế forwarded/tracing đã được cấu hình và tin cậy, không lấy IP peer làm định danh tài khoản.

## 3. HTTP request: một lần yêu cầu độc lập về ngữ nghĩa

Khi một đường truyền đã sẵn sàng, client tạo request có **method**, **target URL/path**, **header** và **body** nếu cần. Ví dụ ở dạng văn bản HTTP/1.1 để dễ đọc:

```http
GET /v1/products/42?locale=vi HTTP/1.1
Host: api.example.test
Accept: application/json
Accept-Language: vi
X-Request-ID: request-001

```

Origin có thể tạo response:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Cache-Control: public, max-age=60

{"id":42,"name":"Bình giữ nhiệt","priceVnd":250000}
```

Thông tin cần đọc:

| Thành phần | Vai trò trong **request cụ thể** |
| --- | --- |
| `GET` | Yêu cầu đọc biểu diễn tài nguyên; theo ngữ nghĩa HTTP, GET là safe và idempotent |
| `/v1/products/42?locale=vi` | Tài nguyên đích và tham số truy vấn |
| `Host` | Xác định host/authority đích trong HTTP/1.1 |
| `Accept` | Client muốn nhận định dạng JSON |
| `X-Request-ID` | Nhãn liên kết log/tracing nếu hệ thống dùng; không phải danh tính đăng nhập |
| `200 OK` | Response đã được nhận và request thành công theo ý nghĩa HTTP |
| `Content-Type` | Kiểu representation body được trả |
| `Cache-Control` | Metadata điều khiển HTTP cache cho response này |

Response của một request có thể là `200`, `201`, `204`, `3xx`, `4xx` hoặc `5xx`. Một client có thể có **nhiều request đang chờ** và vẫn chỉ có một phiên đăng nhập; hoặc gửi request không có thông tin phiên.

### 3.1. Không phải request nào cũng cần user session

Ví dụ `GET /v1/public-catalog` có thể được phép truy cập công khai. Client không gửi cookie hoặc token vẫn có thể nhận `200 OK`. Ngược lại, `GET /v1/me` cần xác thực có thể trả `401 Unauthorized` nếu thiếu thông tin hợp lệ.

Các yêu cầu tới file ảnh, file JavaScript hoặc endpoint health check cũng thường **không đại diện cho một phiên người dùng đã đăng nhập**. Chúng vẫn là HTTP request đầy đủ.

### 3.2. Thông điệp HTTP không phải socket

Trong HTTP/2 và HTTP/3, request được biểu diễn qua headers và các stream/frame phù hợp với phiên bản giao thức, không phải raw start line `GET ... HTTP/1.1` như ví dụ. Dù thế, mỗi request vẫn mang method, target và metadata riêng.

**Nhiều request trên một kết nối** không tự động trở thành một “request dài”. Ngược lại, một HTTP response có body lớn hoặc streaming có thể được truyền **trong thời gian dài** mà chỉ thuộc về một request logic, nếu không sử dụng cơ chế giao tiếp khác.

## 4. Phiên người dùng: ngữ cảnh nằm ở tầng ứng dụng

HTTP được thiết kế để mỗi request có ngữ nghĩa riêng; giao thức không tự cung cấp một “tài khoản đang đăng nhập” chỉ nhờ giữ kết nối. Ứng dụng muốn ghi nhớ người dùng, giỏ hàng, lựa chọn ngôn ngữ hoặc trạng thái xác thực phải thiết kế một cách **liên kết các request**.

Các cách phổ biến:

1. **Session do server quản lý:** server lưu ngữ cảnh trong memory/database/Redis; client giữ **session identifier** thường được gửi bằng cookie. Khi nhận request mới, server tra session ID để phục hồi trạng thái.
2. **Bearer token:** client gửi token trong header `Authorization: Bearer ...` ở mỗi request cần xác thực. Server xác minh token và quyền; token có thể là chuỗi opaque cần introspection hoặc JWT tự mang một số claims.
3. **Giải pháp kết hợp:** ví dụ cookie chứa định danh session, ứng dụng giữ thông tin người dùng trên server; hoặc access token ngắn hạn đi cùng cơ chế refresh token có kiểm soát.

**User session** không bắt buộc đồng nghĩa một bản ghi server-side cụ thể. Với token tự mang claims, hệ thống vẫn có thể nói về trải nghiệm phiên đăng nhập, dù cách lưu/thu hồi trạng thái khác so với session store truyền thống.

### 4.1. Một phiên cookie hoạt động như thế nào?

Ví dụ mang tính minh họa: sau khi ứng dụng xác thực thành công ở một request trước đó, origin trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Set-Cookie: sid=<opaque-session-id>; Path=/; Secure; HttpOnly; SameSite=Lax

{"message":"Đã xác thực"}
```

Ở những request tiếp theo phù hợp với phạm vi cookie, trình duyệt có thể tự gửi:

```http
GET /v1/me HTTP/1.1
Host: api.example.test
Accept: application/json
Cookie: sid=<opaque-session-id>

```

Ứng dụng kiểm tra session ID, xác định user/permission theo chính sách và có thể trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"userId":"u123","displayName":"Người dùng A"}
```

`<opaque-session-id>` là **ký hiệu**, không phải session token thực. Trong thực tế, giá trị session ID phải khó đoán, được bảo vệ và không đưa vào URL, log hoặc response body. Session ID là **secret dùng để truy cập phiên**, không phải request ID công khai.

Các thuộc tính cookie cần hiểu:

| Thuộc tính | Ý nghĩa |
| --- | --- |
| `Secure` | Trình duyệt chỉ gửi cookie qua kết nối bảo mật phù hợp (ngoại lệ môi trường/địa chỉ đặc biệt do trình duyệt xử lý riêng) |
| `HttpOnly` | JavaScript trong trang không thể đọc cookie qua `document.cookie`; cookie vẫn có thể được gửi cùng HTTP request hợp lệ |
| `SameSite=Lax` | Hạn chế gửi cookie trong một số ngữ cảnh cross-site theo chính sách SameSite, hỗ trợ giảm một số rủi ro CSRF |
| `Path=/` | Phạm vi path nơi trình duyệt có thể gửi cookie; không phải ranh giới phân quyền an toàn giữa các ứng dụng |
| `Domain` (nếu có) | Quy định phạm vi domain gửi cookie theo quy tắc; nếu bỏ thường là host-only cookie |
| `Max-Age` / `Expires` | Kiểm soát thời gian cookie được trình duyệt giữ; không tự buộc server session còn hợp lệ đến thời điểm đó |

Cookie **không tự mang quyền truy cập**: ứng dụng phải xác thực session, phân quyền cho từng tài nguyên, quản lý hết hạn/thu hồi và chống CSRF nếu dùng cookie auth với các thao tác thay đổi trạng thái. `SameSite` hỗ trợ nhưng không phải giải pháp chống CSRF đầy đủ trong mọi kiến trúc.

### 4.2. Session ID và trạng thái session là hai thứ khác nhau

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as API server
    participant S as Session store
    Note over B,S: Phiên được tạo sau xác thực
    A-->>B: Set-Cookie: sid=opaque-value
    B->>A: GET /v1/me + Cookie: sid=...
    A->>S: Tra session ID
    S-->>A: userId, quyền, thời hạn
    A-->>B: 200 OK + hồ sơ
    Note over B,S: Sau đó có thể mở kết nối mạng mới
    B->>A: GET /v1/orders + cùng Cookie
    A->>S: Kiểm tra session và quyền
    S-->>A: Session hợp lệ
    A-->>B: 200 OK + danh sách đơn
```

Đường truyền có thể thay đổi giữa hai request. Nếu session store còn hiệu lực và trình duyệt gửi lại cookie hợp lệ, người dùng vẫn được nhận diện.

**Không bắt buộc server luôn truy vấn Redis cho mỗi request:** một số kiến trúc có cache session hoặc token-based validation khác. Sơ đồ chỉ minh họa cơ chế phổ biến của server-side session.

### 4.3. Bearer token khác session cookie thế nào?

```http
GET /v1/orders HTTP/1.1
Host: api.example.test
Accept: application/json
Authorization: Bearer <access-token>

```

Ở đây, client chủ động cung cấp access token; API xác minh token theo hợp đồng (issuer, audience, chữ ký/introspection, hạn, quyền...). Không được coi **có token** là **đã có quyền thao tác với mọi tài nguyên**.

So sánh:

| Tiêu chí | Cookie chứa server-side session ID | Bearer access token |
| --- | --- | --- |
| Thứ client giữ | ID opaque để tra session server | Token dùng làm bằng chứng truy cập |
| Cách gửi | Trình duyệt thường tự gửi cookie khi đúng phạm vi và chính sách | Client thường gửi trong `Authorization` mỗi request |
| Trạng thái server | Thường có session store hoặc cơ chế lưu trạng thái tương đương | Có thể tự xác minh một số token hoặc gọi introspection, tùy loại token |
| Hết hạn/thu hồi | Có thể xóa/vô hiệu hóa session và xóa cookie ở client | Phải xử lý thời hạn và cơ chế thu hồi/rotation phù hợp |
| Rủi ro đặc thù | Session fixation, CSRF với cookie auth, lộ session ID | Lộ bearer token, replay, lưu trữ token không an toàn |
| Phụ thuộc vào TCP connection | Không gắn cố định với một connection | Không gắn cố định với một connection trong Bearer authentication thông thường |

Đây là hai **cơ chế truyền bằng chứng xác thực/ngữ cảnh**, không phải hai kiểu kết nối mạng. Dù dùng cookie hay bearer token, endpoint vẫn phải xác định quyền ở **mỗi request phù hợp với chính sách**.

## 5. Một phiên có thể đi qua nhiều request và nhiều kết nối

Xét kịch bản người dùng mở website, đăng nhập rồi vào trang đơn hàng:

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser
    participant E as CDN / Gateway
    participant O as Origin API
    Note over B,E: Connection 1
    B->>E: POST /sessions (đăng nhập)
    E->>O: Forward request
    O-->>E: 200 + Set-Cookie: sid=...
    E-->>B: 200 + Set-Cookie
    B->>E: GET /v1/me + Cookie (cùng connection nếu có thể)
    E->>O: Forward request
    O-->>E: 200 + JSON
    E-->>B: 200 + JSON
    Note over B,E: Connection 1 đóng / đổi mạng
    Note over B,E: Connection 2
    B->>E: GET /v1/orders + cùng Cookie
    E->>O: Forward request
    O-->>E: 200 + JSON
    E-->>B: 200 + JSON
```

Phiên vẫn có thể hoạt động sau khi connection cũ đóng, bởi session không bị quyết định bởi trạng thái socket. Ngược lại, nếu ứng dụng **thu hồi session** khi người dùng logout, cookie/token cũ không còn được chấp nhận dù một connection HTTP/2 vẫn đang mở.

### Tình huống hai tab trình duyệt

Một người dùng mở hai tab cùng site. Mỗi tab có thể phát nhiều request, trình duyệt có thể dùng chung hoặc nhiều kết nối tùy nguồn và chính sách, nhưng **cookie store của cùng browser profile** thường được chia sẻ theo phạm vi cookie. Cả hai tab có thể cùng dùng một user session.

Nếu mở **private/incognito profile** độc lập hoặc một browser profile khác, cookie store thường được tách; dù truy cập cùng hostname, đó có thể là user session khác hoặc không có session.

### Tình huống reverse proxy dùng connection pool

Nginx/gateway nhận request từ user A rồi user B và có thể tái sử dụng một connection upstream tới origin để gửi cả hai request (theo khả năng và cấu hình). Vì vậy:

> **Không ánh xạ “một TCP connection từ gateway” thành “một người dùng”.** Danh tính phải đến từ thông tin xác thực/ngữ cảnh của từng request và phải được xác minh theo ranh giới tin cậy của hệ thống.

Điều này cũng ảnh hưởng log: remote IP/port phía origin không đủ để nhận diện một người dùng thật.

## 6. Bảng so sánh vòng đời và sự kiện

| Sự kiện | Kết nối mạng | HTTP request | User session |
| --- | --- | --- | --- |
| Client gửi request mới trên keep-alive | Có thể giữ nguyên | **Tạo một request mới** | Có thể giữ nguyên |
| Browser mở thêm tab | Có thể dùng chung hoặc thêm connection | Các request mới | Thường dùng chung session trong cùng profile và phạm vi cookie |
| Người dùng đổi Wi-Fi sang 4G | TCP connection cũ thường không tiếp tục; QUIC có cơ chế migration khi điều kiện cho phép | Request có thể cần retry nếu bị gián đoạn | Có thể vẫn hợp lệ |
| HTTP/2 multiplex nhiều stream | Một connection có nhiều stream | Nhiều request độc lập ở mức logic | Một hoặc nhiều session tùy request/ứng dụng |
| Server trả `401` do session hết hạn | Connection có thể vẫn mở | Request đã nhận HTTP response `401` | Session không còn được chấp nhận |
| Người dùng logout | Không bắt buộc đóng connection | Có thể có request logout | Session bị thu hồi theo cơ chế ứng dụng |
| Client timeout chờ response | Connection/request có thể bị hủy hoặc còn tùy triển khai | Kết quả chưa chắc được client nhận | Thường không tự đăng xuất |
| Gateway chuyển request sang replica khác | Connection upstream có thể khác | Vẫn là cùng request logic được forward hoặc request mới khi retry | Phải được kiểm tra với session store/token phù hợp |

Các ô mô tả **khả năng thông thường**, không phải cam kết mọi browser/framework luôn hành xử như vậy. Session, connection pool và retry do các lớp khác nhau kiểm soát.

## 7. Một phiên người dùng cần gì khi có nhiều backend replica?

Giả sử API có ba origin instance phía sau load balancer:

```mermaid
flowchart LR
    B["Browser\nCookie: sid=..."] --> G["Gateway / Load balancer"]
    G --> O1["API instance 1"]
    G --> O2["API instance 2"]
    G --> O3["API instance 3"]
    O1 --> S[("Session store dùng chung")]
    O2 --> S
    O3 --> S
```

Nếu session được lưu **chỉ trong RAM của instance 1**, request kế tiếp được load balance tới instance 2 có thể không tìm thấy session. Giải pháp tùy yêu cầu:

- **Shared session store:** các instance cùng tra một kho phiên (ví dụ Redis/database), phù hợp khi cần thu hồi session tập trung và xử lý failover.
- **Sticky session/session affinity:** LB cố gắng đưa các request của cùng một client về một instance; cần cân nhắc độ bền khi instance bị loại, mất kết nối hoặc scale.
- **Token validation trên nhiều instance:** mỗi instance xác minh token theo cùng cấu hình/khóa/issuer, đồng thời cần cơ chế nhất quán cho expiry, revocation và quyền nếu có yêu cầu.

**Sticky session không đồng nghĩa “giữ nguyên một TCP connection”.** Affinity có thể dùng cookie hoặc khóa khác để lựa chọn instance trên các request/kết nối khác nhau. Và cũng không nên coi sticky session là giải pháp thay thế hoàn toàn cho thiết kế dữ liệu phiên khi cần tính sẵn sàng cao.

Đặc biệt, **TLS terminate ở gateway** không làm gateway tự biết user session nội bộ. Gateway phải nhận hoặc xác minh ngữ cảnh auth theo hợp đồng, còn origin cần bảo đảm các đường truy cập không được phép bypass security.

## 8. Ví dụ Java Spring Boot: phiên ứng dụng qua nhiều request

Ví dụ sau minh họa cách **ứng dụng lưu một tùy chọn ngôn ngữ trong HTTP session** thay vì gắn nó với một TCP connection. Nó không triển khai đăng nhập thật và không dùng như cơ chế bảo mật. Giả định dự án dùng **Java 17+, Spring Boot 3 / Spring MVC và servlet container** với dependency Spring Web.

```java
package example.session;

import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpSession;
import java.util.Map;

import org.springframework.http.CacheControl;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/demo/preferences")
public class PreferenceController {

    public record PreferenceInput(String language) {}

    @PostMapping
    public ResponseEntity<Void> save(
            @RequestBody PreferenceInput input,
            HttpServletRequest request) {

        if (input == null
                || (!"vi".equals(input.language())
                    && !"en".equals(input.language()))) {
            throw new ResponseStatusException(
                HttpStatus.BAD_REQUEST,
                "language must be vi or en"
            );
        }

        // Tạo/lấy session ứng dụng, không mở TCP connection mới tại đây.
        HttpSession session = request.getSession(true);
        session.setAttribute("preferredLanguage", input.language());

        return ResponseEntity.noContent()
            .cacheControl(CacheControl.noStore())
            .build();
    }

    @GetMapping
    public ResponseEntity<Map<String, String>> read(
            HttpServletRequest request) {

        // Không tạo session chỉ để đọc tùy chọn mặc định.
        HttpSession session = request.getSession(false);
        String language = "vi";

        if (session != null
                && session.getAttribute("preferredLanguage") instanceof String value) {
            language = value;
        }

        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(Map.of("language", language));
    }
}
```

Điểm cần quan sát:

1. **Servlet container** quản lý HTTP request và object `HttpSession`; controller không truy cập trực tiếp raw TCP socket.
2. `POST /demo/preferences` lưu ngôn ngữ vào session và trả **`204 No Content`**, không kèm response body.
3. Nếu container tạo session lần đầu, nó thường thiết lập một **session cookie** (ví dụ `JSESSIONID` trong cấu hình servlet truyền thống). Tên cookie và các thuộc tính thực tế tùy container/cấu hình bảo mật.
4. `GET /demo/preferences` dùng session có sẵn nếu có; đây là một GET chỉ **đọc ngữ cảnh**, không ghi thay đổi nghiệp vụ.
5. `Cache-Control: no-store` hạn chế HTTP cache lưu response, vì dữ liệu preference có thể thay đổi theo phiên.
6. `HttpSession` lưu state theo request/session ứng dụng. Nó **không bảo đảm dữ liệu tồn tại qua restart hoặc nhiều replica** nếu chưa cấu hình session persistence/distribution.

Ví dụ này chỉ cho thấy nơi lưu state, không triển khai xác thực, CSRF protection, session rotation hoặc cấu hình cookie production. Nếu dùng session cookie để xác thực ở API thật, phải bổ sung đầy đủ các biện pháp đó theo thiết kế.

### 8.1. Thực hành với cookie jar bằng curl

Nếu chạy ứng dụng ví dụ ở `http://localhost:8080`, thực hiện bằng `curl` trên Linux/macOS hoặc `curl.exe` trên Windows PowerShell:

```bash
# Bước 1: POST lưu preference; lưu cookie trả về vào cookie jar.
curl -i -c session-demo.cookies \
  -H 'Content-Type: application/json' \
  -d '{"language":"en"}' \
  http://localhost:8080/demo/preferences

# Bước 2: Request GET mới, gửi lại cookie từ file.
curl -i -b session-demo.cookies \
  http://localhost:8080/demo/preferences

# Bước 3: Không gửi cookie jar => tùy chọn mặc định.
curl -i http://localhost:8080/demo/preferences
```

Dự kiến bước 2 trả `{"language":"en"}`; bước 3 thường trả `{"language":"vi"}` nếu client không có session cookie khác. Các request là **ba thông điệp HTTP khác nhau**. Chạy ba lệnh `curl` riêng thường tạo các kết nối độc lập, nhưng bước 2 vẫn đọc được state do **cookie session**, không phải do connection đầu tiên còn mở.

File `session-demo.cookies` chứa thông tin phiên thử nghiệm, nên không chia sẻ, commit vào git hoặc dùng session thật nhạy cảm trong ví dụ. Nếu dùng PowerShell, thay `curl` bằng `curl.exe` và điều chỉnh ký tự nối dòng cho phù hợp, hoặc viết mỗi lệnh trên một dòng.

### 8.2. Cookie Secure và HTTPS trong production

Ví dụ local dùng `http://localhost` để dễ thử, không đại diện cấu hình bảo mật production. Ứng dụng thật cần HTTPS, cookie session có `Secure` và `HttpOnly` cùng `SameSite` phù hợp; luồng xác thực cần chống CSRF/session fixation, thời hạn và thu hồi phiên. Những thuộc tính này có thể được cấu hình tại framework/container hoặc gateway.

## 9. Khi kết nối lỗi, request lỗi hay session hết hạn?

Ba lớp gây lỗi khác nhau. Một client phải phân biệt **HTTP response đã tới** với **lỗi truyền tải trước khi có response**.

| Hiện tượng | Có HTTP response? | Liên quan chính | Hành động thường phù hợp |
| --- | --- | --- | --- |
| DNS không phân giải được host | Thường không | Tra tên/đường đi mạng | Kiểm tra hostname, DNS, kết nối |
| TCP connection refused hoặc reset | Có thể không | Transport/đầu mút kết nối | Kiểm tra server/port, upstream, retry có kiểm soát |
| TLS handshake/certificate thất bại | Thường không | Thiết lập bảo mật đường truyền | Kiểm tra chứng chỉ, hostname, trust; không tắt xác minh tùy tiện |
| `400 Bad Request` | Có | Request cú pháp/input sai | Sửa request |
| `401 Unauthorized` | Có | Thiếu hoặc không có credential hợp lệ | Xử lý đăng nhập/làm mới credential theo hợp đồng |
| `403 Forbidden` | Có | Không được phép thực hiện thao tác | Kiểm tra quyền, không retry vô hạn |
| `404 Not Found` | Có | Không tìm thấy tài nguyên/route | Kiểm tra ID/URL hoặc trạng thái tài nguyên |
| `408 Request Timeout` | Có, nếu server tạo response này | Server không nhận đủ request đúng hạn | Kiểm tra thời gian gửi, chính sách retry |
| `429 Too Many Requests` | Có | Quota/rate limit | Giảm tốc, xét `Retry-After` nếu có |
| `502 Bad Gateway` | Có | Gateway gặp lỗi đáp ứng từ upstream | Kiểm tra chặng proxy → origin |
| `503 Service Unavailable` | Có | Thành phần phục vụ tạm không sẵn sàng | Xem `Retry-After` nếu có, backoff |
| `504 Gateway Timeout` | Có | Gateway không nhận phản hồi upstream kịp thời | Kiểm tra timeout và log từng chặng |
| Client tự timeout / hủy `fetch` | Có thể không | Client/request/connection | Xác định request đã có tác dụng phụ chưa |
| Session hết hạn dù connection còn mở | Có thể nhận `401` hoặc response khác theo API | State/identity ở tầng ứng dụng | Xác thực lại hoặc kết thúc trạng thái đăng nhập |
| User logout rồi gọi endpoint cần auth | Có thể nhận `401` | Phiên bị thu hồi | Không gửi lại token đã hết hiệu lực |

**`401` không đồng nghĩa “TCP bị ngắt”**; server hoàn toàn có thể giữ connection cho request tiếp theo. **`504` là một HTTP response**, trong khi client timeout chưa nhận response có thể không có status code để đọc. Không suy ra “status = 0” là mã trạng thái HTTP chuẩn; một số API dùng 0 chỉ để biểu thị lỗi ở mức ứng dụng/công cụ.

### 9.1. Mất response sau khi nghiệp vụ đã thành công

Giả sử client gửi `POST /v1/orders` và origin commit đơn hàng. Response `201 Created` bị mất do kết nối đứt. Client không biết chắc đã thành công hay chưa:

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant O as Order origin
    participant D as Database

    C->>G: POST /v1/orders
    G->>O: Forward
    O->>D: Tạo đơn hàng
    D-->>O: COMMIT thành công
    Note over C,G: Kết nối phía client bị ngắt
    O-->>G: 201 Created
    Note over G,C: Client có thể không nhận 201
```

Đây là vấn đề **thực thi một request và khả năng quan sát kết quả**, không nhất thiết là lỗi session. Việc client vẫn đăng nhập không giúp biết request cũ đã commit chưa.

Để retry an toàn với thao tác có tác dụng phụ, API thường cần **idempotency key**, endpoint kiểm tra trạng thái hoặc cơ chế đối soát phù hợp. Không tự động gửi lại mọi `POST` chỉ vì mất kết nối; request có thể chạy lại trên replica khác.

### 9.2. Session hết hạn không buộc connection phải hết hạn

Server có thể đánh dấu session hết hạn sau một khoảng không hoạt động hoặc sau thời gian tối đa. Khi client tiếp tục gửi cookie cũ qua một kết nối đang mở, endpoint bảo vệ có thể trả `401`; đường truyền vẫn hoạt động. Khi người dùng đăng nhập lại, hệ thống có thể tạo session mới và thay cookie mà **không cần đóng mọi TCP connection**.

### 9.3. Logout không chỉ là xóa cookie ở trình duyệt

Với server-side session, logout phù hợp thường phải **vô hiệu hóa session ở server** và yêu cầu trình duyệt xóa cookie. Với bearer token, cách thu hồi tùy thiết kế: token ngắn hạn, revocation list, refresh token rotation, quản lý phiên tập trung v.v. Xóa cookie phía client không tự chứng minh mọi token hay session server đã bị thu hồi.

## 10. Cookie, cache và redirect liên quan phiên như thế nào?

### 10.1. Cache có thể trả response mà không hỏi session store

Một HTTP cache ở browser/CDN có thể trả bản lưu của `GET` khi hợp lệ. Với dữ liệu công khai (ảnh sản phẩm, file CSS), điều này bình thường. Với `GET /v1/me` hoặc `GET /v1/orders`, cần cẩn trọng vì representation phụ thuộc **người dùng đang đăng nhập**.

Ví dụ response riêng tư không muốn lưu:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"userId":"u123","orders":[123,124]}
```

`no-store` là chỉ thị không lưu dành cho HTTP cache tuân chuẩn; nó không bảo đảm mọi application cache/log đã có hoặc dữ liệu cũ ở nơi khác tự biến mất. Một lựa chọn khác có thể là `private` kèm chính sách freshness/revalidation phù hợp nếu muốn cho **private browser cache** lưu mà cấm shared cache lưu.

**Không dùng một bản `public` cho dữ liệu của user A rồi trả cho user B** chỉ vì URL giống nhau. `Vary` giúp cache phân biệt các request header ảnh hưởng representation, nhưng không thay thế thiết kế quyền truy cập và chính sách không shared-cache với dữ liệu nhạy cảm.

### 10.2. Cookie và content negotiation

Một người dùng có thể gửi:

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
Accept: application/json
Accept-Language: vi
Cookie: sid=<opaque-session-id>

```

Cookie giúp ứng dụng nhận diện **phiên**, còn `Accept`/`Accept-Language` giúp server chọn **biểu diễn** mong muốn. Đừng gộp các vai trò: `Content-Type` của request body không có nghĩa client muốn response JSON, còn `Accept` không xác thực người dùng.

Nếu response công khai thay đổi theo `Accept-Language`, origin có thể gửi `Vary: Accept-Language` để cache chọn đúng biến thể. Nếu ngôn ngữ được lưu riêng trong session và làm response khác nhau, phải xác định policy cache phù hợp để tránh dùng chung bản cá nhân hóa.

### 10.3. Redirect không phải một lần đăng nhập mới

Sau khi xác thực, server có thể trả:

```http
HTTP/1.1 303 See Other
Location: /dashboard
Set-Cookie: sid=<opaque-session-id>; Path=/; Secure; HttpOnly; SameSite=Lax

```

Trình duyệt có thể gửi **request mới** tới `/dashboard` và gửi cookie nếu thỏa phạm vi/chính sách. Đây là **hai request** nối tiếp, nhưng có thể thuộc **một phiên**. Với `303`, client thường dùng `GET` để truy xuất URL mới (ngoại trừ `HEAD`); `307` và `308` yêu cầu giữ method/body khi tự động theo redirect.

Khi redirect sang **host hoặc origin khác**, cookie có thể không còn được gửi do phạm vi Domain/Path, chính sách SameSite hoặc credentials mode. Không nên chuyển bearer token hay session secret vào query string của redirect để “giữ đăng nhập”: URL có thể bị lộ qua log, lịch sử trình duyệt hoặc hệ thống trung gian.

### 10.4. CORS không tạo hoặc xác minh phiên

JavaScript từ `https://app.example.test` gọi API ở `https://api.example.test` là **cross-origin**. Nếu cần gửi cookie cross-origin bằng `fetch`, ứng dụng phải chọn `credentials` phù hợp; server phải trả CORS headers cho phép origin cụ thể và credentials phù hợp. Một response CORS chia sẻ với credentials không thể dùng `Access-Control-Allow-Origin: *`.

CORS là chính sách được **trình duyệt** thực thi để kiểm soát việc JavaScript đọc response cross-origin; nó **không phải** cơ chế đăng nhập hay phân quyền. Tương tự, `SameSite` nói về **site context**, khác với kiểm tra **origin** của CORS. Một request cross-origin nhưng same-site vẫn có những quy tắc cookie/CORS riêng cần xem xét.

## 11. Dấu hiệu nhận biết từng lớp khi debug

### 11.1. Ba loại định danh không thể thay thế nhau

| Định danh | Phạm vi dùng | Có nên coi là secret? |
| --- | --- | --- |
| **Connection ID/4-tuple, socket info** | Kết nối/flow của một chặng mạng; giúp xem timeout, reuse, peer | Thông tin vận hành; không phải credential người dùng |
| **Request ID/trace ID** | Liên kết log và span cho từng lượt gọi hoặc chuỗi gọi | Không được dùng để xác thực; tránh ghi thông tin nhạy cảm vào giá trị ID |
| **Session ID/access token** | Bằng chứng truy cập hoặc khóa tra phiên người dùng | **Có**, phải bảo vệ như credential, không ghi vào URL/log |

Một hệ thống có thể có **connection ID riêng cho mỗi chặng**, **request ID xuyên chuỗi** và **session ID bền hơn nhiều request**. Không nên ghi đầy đủ session cookie vào log chỉ để đối chiếu request; dùng trace ID và user ID đã xử lý an toàn theo chính sách quan sát.

### 11.2. Thực hành quan sát bằng curl

Với một API thử nghiệm đã có sẵn (thay tên miền minh họa bằng endpoint thực), có thể xem:

```bash
# Trạng thái, header, body của một HTTP request
curl --include https://api.example.test/v1/products/42

# Thông tin kết nối/giao thức ở chặng curl nhìn thấy
curl --verbose https://api.example.test/v1/products/42

# Gửi hai HTTP request qua cùng một tiến trình curl:
# khả năng reuse connection phụ thuộc host, protocol và chính sách kết nối
curl --verbose \
  https://api.example.test/v1/products/42 \
  https://api.example.test/v1/products/43

# Gửi conditional request: vẫn là request mới, dù response có thể 304
curl --include \
  -H 'If-None-Match: "p42-v7"' \
  https://api.example.test/v1/products/42
```

`curl --verbose` chỉ quan sát những gì curl và proxy cấu hình của nó thấy; không tự hiển thị mọi chặng của hệ thống. Không chia sẻ output chứa cookie, bearer token, mật khẩu hoặc thông tin cá nhân.

Để kiểm tra session cần server/test API có cơ chế cookie; đừng kết luận “curl bị đăng xuất” chỉ vì lệnh mới không gửi cookie jar. Curl không tự giữ cookie giữa **các tiến trình riêng** nếu bạn không chủ động dùng cookie jar.

### 11.3. Chẩn đoán theo từng câu hỏi

1. **Có liên lạc được endpoint không?** Kiểm tra DNS, IP/port, TLS, transport và phiên bản HTTP ở **chặng client**.
2. **Có HTTP response chưa?** Nếu có, đọc status/header/body; nếu không, xử lý lỗi mạng/timeout riêng.
3. **Request có đến đúng route không?** Kiểm tra URL/method, gateway, server logs và request ID.
4. **Request có mang bằng chứng xác thực không?** Kiểm tra sự hiện diện/format/policy của cookie hoặc Authorization header, **không log giá trị bí mật**.
5. **Phiên/token có hợp lệ và đủ quyền không?** Kiểm tra expiry, revocation, session store, tenant/resource permission.
6. **Đang dùng cache nào?** Browser HTTP cache, Service Worker cache, CDN shared cache hay app cache có thể ảnh hưởng dữ liệu nhìn thấy nhưng không thay thế session.
7. **Có thay đổi dữ liệu sau request không?** Khi client timeout, kiểm tra idempotency/transaction và request trace trước khi retry.

## 12. Những nhầm lẫn phổ biến

- **“HTTP là stateless nên không thể đăng nhập.”** HTTP không tự lưu phiên đăng nhập xuyên request; ứng dụng tạo cơ chế liên kết bằng cookie, session store, token hoặc phương án khác.
- **“Một TCP connection tương ứng một user.”** Không. Một connection có thể mang nhiều request, kể cả request của nhiều user qua proxy pool.
- **“Mỗi request mở một kết nối mới.”** Không. HTTP/1.1 thường dùng keep-alive, HTTP/2 và HTTP/3 hỗ trợ nhiều request trên một connection.
- **“Một session chỉ tồn tại trong một kết nối.”** Không. Cookie/token có thể được gửi ở nhiều request trên nhiều kết nối.
- **“TLS session chính là user session.”** Không. TLS bảo vệ transport; user session do ứng dụng quản lý.
- **“Đóng tab hoặc mất Wi-Fi chắc chắn logout.”** Không. Phiên có thể còn hợp lệ; ứng dụng có thể có chính sách riêng về timeout/logout.
- **“Có cookie thì đã xác thực.”** Không. Cookie có thể chứa dữ liệu tùy chọn hoặc session ID hết hạn; server vẫn phải xác minh quyền.
- **“Có `401` nghĩa là kết nối bị đóng.”** Không. `401` là HTTP response; kết nối có thể tiếp tục được dùng.
- **“Timeout nghĩa là request chưa chạy.”** Không. Server có thể đã commit thay đổi nhưng response bị mất.
- **“Request ID là session ID.”** Không. Request ID phục vụ tracing; session ID là credential/ngữ cảnh phiên và cần giữ bí mật.
- **“Cache HIT xác nhận session còn hợp lệ.”** Không. Một cache có thể trả response mà không hỏi origin; API riêng tư cần cache policy phù hợp.
- **“JWT luôn cho phép logout/thu hồi ngay.”** Không mặc định. Thu hồi phụ thuộc thiết kế token/kiểm tra trạng thái.
- **“Cookie SameSite và CORS là cùng một chính sách.”** Không. Chúng giải quyết các quy tắc trình duyệt khác nhau; vẫn cần xác thực/phân quyền tại server.

## 13. Tình huống thực hành

**Tình huống A.** Browser đang dùng HTTP/2 trên một TCP connection và tải đồng thời danh sách sản phẩm, giỏ hàng và thông báo. Có bao nhiêu HTTP request? Có nhất thiết ba TCP connection không?

**Tình huống B.** Người dùng đang đăng nhập, đổi từ Wi-Fi sang dữ liệu di động và trình duyệt mở kết nối mới. Vì sao họ có thể vẫn đăng nhập?

**Tình huống C.** Gateway dùng keep-alive upstream cho hai người dùng A và B. Origin thấy cùng remote IP/port ở nhiều request. Có thể kết luận đây là cùng một tài khoản không?

**Tình huống D.** Client gửi `GET /v1/me` không có cookie/token và nhận `401`. Đây là lỗi DNS/TLS hay lỗi về bằng chứng truy cập ở tầng ứng dụng?

**Tình huống E.** User logout nhưng browser vẫn giữ một kết nối HTTP/2 đến API. Request tiếp theo kèm cookie cũ phải được xử lý thế nào nếu server đã thu hồi session?

**Tình huống F.** Server commit `POST /v1/orders` thành công, nhưng client mất kết nối trước khi nhận `201`. Vì sao retry ngay có thể tạo đơn trùng?

**Tình huống G.** Một CDN trả JSON chứa thông tin của user A cho user B. Đây chỉ là vấn đề connection pooling hay còn là cấu hình HTTP cache và xác thực?

**Tình huống H.** Client truy cập `https://api.example.test` qua gateway, browser báo HTTP/3, origin log HTTP/1.1. Có mâu thuẫn không?

**Tình huống I.** Với ví dụ `PreferenceController`, vì sao request `POST` và `GET` từ hai tiến trình curl riêng vẫn có thể đọc cùng giá trị ngôn ngữ nếu dùng cookie jar?

**Tình huống J.** Client gửi `Authorization: Bearer ...` nhưng server trả `403`. Vì sao “có token hợp lệ” chưa chắc đủ để thực hiện thao tác?

### Gợi ý đáp án

1. A: Có **ba request logic**. HTTP/2 có thể multiplex cả ba trên **một connection**; số kết nối thực tế tùy client và hạ tầng.
2. B: Phiên được liên kết bằng cookie/token và trạng thái ứng dụng, không gắn cố định với connection cũ; nếu session vẫn hợp lệ, request trên connection mới có thể được xác thực.
3. C: Không. Gateway có thể dùng chung connection upstream cho nhiều user; identity phải lấy từ ngữ cảnh xác thực của từng request.
4. D: Đây là HTTP response `401`, thường liên quan xác thực, không phải bằng chứng DNS/TLS thất bại.
5. E: Server phải từ chối dùng session đã bị thu hồi (thường `401` với endpoint cần auth), dù transport còn mở.
6. F: Kết quả nghiệp vụ có thể đã commit; cần idempotency key hoặc tra cứu kết quả theo hợp đồng trước khi retry.
7. G: Đây có thể là lỗi **shared cache policy/cache key** khiến lộ dữ liệu riêng, đồng thời cần kiểm tra thiết kế xác thực/phân quyền; connection pooling không làm việc dùng chung dữ liệu đó trở nên đúng.
8. H: Không. HTTP version và TLS connection có thể khác nhau giữa client → gateway và gateway → origin.
9. I: Tiến trình sau gửi lại cookie `JSESSIONID` (hoặc tên session cookie đã cấu hình); servlet container dùng session ID để lấy state còn hiệu lực, bất kể connection TCP ban đầu còn tồn tại hay không.
10. J: `403` có thể biểu thị request đã được hiểu nhưng không được phép thực hiện; token tồn tại/hợp lệ không chứng minh user có quyền với resource cụ thể.

---

**Ghi nhớ:** **Connection** là chặng vận chuyển dữ liệu, **HTTP request–response** là lượt giao tiếp có URL/method/header/body/status riêng, còn **user session** là ngữ cảnh ứng dụng được nối qua nhiều lượt bằng cookie, token hoặc cơ chế tương đương. Giữ kết nối không tạo đăng nhập; đóng kết nối không tự làm mất phiên; có phiên không bảo đảm một request đã hoàn tất. Khi xử lý lỗi, retry, cache, redirect hay phân quyền, hãy xác định đúng **lớp nào đang thay đổi trạng thái** và **lớp nào có bằng chứng quan sát được**.
