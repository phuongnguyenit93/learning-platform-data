# Tái sử dụng kết nối cho các yêu cầu tiếp theo

Một ứng dụng có thể gọi cùng API hàng trăm lần trong một phút. Nếu mỗi HTTP request đều phân giải DNS, mở một kết nối mới, thiết lập TLS rồi mới gửi dữ liệu, thời gian và tài nguyên bị tiêu tốn đáng kể. **Tái sử dụng kết nối (connection reuse)** cho phép những request tiếp theo dùng lại đường giao tiếp đã thiết lập — miễn là đường đó còn sống, phù hợp với đích, giao thức và chính sách bảo mật.

Bài này thuộc chương **Hành trình yêu cầu** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Mục tiêu là hiểu đầy đủ hành trình HTTP request–response qua URL, method, status, headers, body, HTTP version và connection; đặc biệt là cách client–server **giữ, lựa chọn, tái sử dụng và đóng kết nối** sau một response. Ta cũng sẽ xem tác động của cache, redirect, content negotiation, proxy và lỗi truyền tải tới quyết định dùng lại kết nối.

Sau bài học, bạn cần giải thích được:

- Vì sao **một HTTP request không nhất thiết tương ứng một TCP/QUIC connection**.
- Sự khác biệt giữa **HTTP/1.1 persistent connection**, **HTTP/2 multiplexing** và **HTTP/3 QUIC streams**.
- Cách client quản lý **connection pool**, lựa chọn kết nối theo origin, proxy và bảo mật; khi nào không được tái sử dụng.
- Vì sao **đọc hết response body** đặc biệt quan trọng trong HTTP/1.1, và cơ chế **cancel/reset stream** khác với đóng toàn bộ connection ở HTTP/2/3.
- Nhận diện **idle timeout, stale connection, GOAWAY, FIN/RST**, giới hạn concurrency và rủi ro retry sau lỗi mạng.
- Thực hành dùng `curl`, Java `HttpClient` và log/metrics để quan sát connection reuse.

## 1. Phân biệt request, stream, connection và phiên bảo mật

Trước hết, cần tách bốn cấp độ:

| Khái niệm | Ý nghĩa | Có thể dùng cho nhiều request? |
| --- | --- | --- |
| **HTTP request–response exchange** | Một yêu cầu và phản hồi tương ứng theo ngữ nghĩa HTTP. | Bản thân exchange là một lần trao đổi. |
| **HTTP/2 hoặc HTTP/3 stream** | Luồng logic mang thông điệp request và response trong một connection. | Một stream request thường gắn với một exchange; connection có nhiều streams. |
| **TCP connection / QUIC connection** | Đường vận chuyển có trạng thái giữa các endpoint. | Có, khi còn sống và phù hợp. |
| **TLS session/handshake** | Cơ chế bảo mật và xác thực endpoint (TLS trên TCP hoặc tích hợp QUIC). | Một connection bảo mật có thể chở nhiều request; session resumption là cơ chế khác. |

Xét ba lời gọi:

```text
GET https://api.example.com/v1/products
GET https://api.example.com/v1/orders
GET https://api.example.com/v1/profile
```

Client có thể tạo **một** TCP/TLS connection và truyền cả ba exchange qua HTTP/1.1 **tuần tự**; hoặc dùng **một** connection HTTP/2/TLS với ba streams đang hoạt động **đồng thời**; hoặc dùng một connection HTTP/3/QUIC với ba QUIC request streams.

```mermaid
flowchart TD
    A["Ứng dụng cần HTTP request mới"] --> B{"Có connection phù hợp trong pool?"}
    B -- "Có" --> C{"Connection còn sống và còn capacity?"}
    C -- "Có" --> D["Gán request vào connection / stream phù hợp"]
    C -- "Không" --> E["Tạo hoặc chờ connection khác"]
    B -- "Không" --> E
    E --> F["Chọn địa chỉ / transport / TLS và HTTP version"]
    F --> G["Kết nối mới sẵn sàng"]
    G --> D
    D --> H["Gửi request / nhận response"]
    H --> I{"Connection có thể giữ lại?"}
    I -- "Có" --> J["Trả về pool / sẵn để mở stream mới"]
    I -- "Không" --> K["Đóng hoặc rút khỏi pool"]
```

**Connection mới** có thể cần DNS, TCP handshake và TLS handshake với HTTP/1.1/2 trên HTTPS/TCP, hoặc QUIC/TLS handshake với HTTP/3. **Request mới** không tự động cần các bước đó nếu đã có connection phù hợp.

Một **đối tượng HTTP client** trong code cũng không phải một TCP socket. Nó thường quản lý nhiều connections, nhiều origin, những connection đang hoạt động/nhàn rỗi và các policy riêng.

### 1.1. Origin là gì trong quyết định tái sử dụng?

Origin của một URL HTTP(S) về mặt logic là bộ ba **scheme + host + port** sau các bước chuẩn hóa theo quy tắc URL.

| URL | Origin logic |
| --- | --- |
| `https://api.example.com/orders` | `https://api.example.com:443` |
| `https://api.example.com/products` | Cùng origin với ví dụ trên, path khác. |
| `https://api.example.com:8443/orders` | **Khác origin** do port. |
| `http://api.example.com/orders` | **Khác origin** do scheme. |
| `https://static.example.com/data` | **Khác origin** do hostname. |

**Cùng origin** là tín hiệu mạnh rằng connection có thể dùng lại, **không phải bảo đảm tuyệt đối**: kết nối có thể đã đóng, đầy stream, bị policy loại khỏi pool hoặc cần cấu hình TLS/proxy khác. **Khác origin** thường cần kết nối khác, nhưng HTTP/2/HTTP/3 có thể có **connection coalescing** giữa một số origins khi thỏa điều kiện nghiêm ngặt; xem phần sau.

Path, query và fragment không tự tạo origin khác. Fragment không được gửi trong request; method và body cũng không mặc nhiên buộc client mở connection mới.

## 2. Vì sao connection reuse cải thiện hiệu năng?

Hình dung mạng có RTT khoảng 80 ms và client vừa hết kết nối đến origin:

```text
Request đầu trên HTTPS/TCP:
  DNS (nếu cần) → TCP handshake → TLS handshake/ALPN → request → response

Request sau khi reuse connection:
  gán vào TCP/TLS connection cũ → request → response
```

Với kết nối **mới**, TCP handshake thông thường thêm khoảng một RTT trước khi gửi dữ liệu ứng dụng; TLS full handshake thường thêm vòng trao đổi tùy TLS version và triển khai. Với HTTP/3, QUIC tích hợp TLS 1.3 vào QUIC handshake nhưng vẫn có chi phí mở kết nối mới. Connection reuse giúp tránh lặp các bước đó cho request tiếp theo.

Lợi ích không chỉ là RTT:

- **Giảm chi phí CPU:** tránh tạo và hủy TCP/QUIC/TLS state liên tục; giảm công việc cryptographic handshake.
- **Giảm overhead mạng:** ít handshake, ít thiết lập route/flow state và ít packet điều khiển hơn.
- **Giảm churn tài nguyên server:** ít socket, file descriptors, memory buffers và connection setup operations hơn, tùy tải thực tế.
- **Giúp throughput ổn định:** một connection có thể tiếp tục sử dụng congestion state phù hợp thay vì liên tục khởi động kết nối mới.
- **Giảm độ trễ ứng dụng:** các request liên tiếp/đồng thời có cơ hội đi nhanh hơn qua một connection đã sẵn sàng.

Tuy nhiên, **không phải càng ít connection càng tốt trong mọi trường hợp**. Một connection HTTP/1.1 thông thường chỉ phục vụ một request đang chờ response tại một thời điểm; nhiều request đồng thời có thể cần nhiều connections. Một connection HTTP/2/3 có giới hạn streams, flow control và congestion, nên mở thêm connection có thể có ích trong trường hợp triển khai cụ thể — nhưng cũng có chi phí tài nguyên.

### 2.1. Connection reuse khác DNS cache, TLS resumption và HTTP cache

| Cơ chế | Giữ lại thứ gì? | Lợi ích | Có gửi HTTP request mới tới mạng không? |
| --- | --- | --- | --- |
| **DNS cache** | Kết quả phân giải tên trong thời gian được phép. | Giảm tra cứu DNS. | Thường vẫn gửi nếu không có HTTP cache hit. |
| **Connection reuse** | TCP/TLS hoặc QUIC connection đã mở. | Bỏ kết nối/handshake mới cho request đó. | **Có**, nếu request không được phục vụ bởi cache. |
| **TLS session resumption** | Trạng thái/PSK/ticket để rút ngắn TLS handshake của connection mới. | Giảm chi phí TLS khi phải mở connection khác. | Có, sau khi kết nối mới được thiết lập. |
| **HTTP response cache** | Representation và metadata của response. | Có thể không phải gọi origin khi response còn sử dụng được. | **Có thể không**, tùy freshness/validation. |

Ví dụ **HTTP cache hit** có thể trả dữ liệu mà **không dùng connection nào đến origin** cho request đó. Ngược lại, **HTTP connection reuse** vẫn có một request mới được gửi trên đường truyền đang sống; server có thể trả `200`, `304`, `404` hoặc status khác tùy ngữ nghĩa.

### 2.2. Bài toán về chi phí không phải phép cộng tùy ý

Các công cụ như `curl` có thể báo `time_namelookup`, `time_connect`, `time_appconnect`, `time_starttransfer`, `time_total`. Đây thường là **mốc tích lũy** tính từ đầu transfer, không phải các khoảng thời gian độc lập để cộng trực tiếp. Khi reuse connection, nhiều mốc handshake có thể bằng 0 hoặc mang ngữ nghĩa khác theo công cụ; phải đối chiếu verbose log, HTTP version và các dấu hiệu connection reuse trước khi kết luận hiệu năng.
## 3. HTTP/1.1: persistent connection và keep-alive

Với HTTP/1.1, **persistent connections được dùng theo mặc định**, trừ khi có điều kiện, header hoặc lỗi khiến connection phải đóng. Đây là một thay đổi quan trọng so với kiểu mở connection rồi đóng sau một response ở các triển khai HTTP/1.0 trước đây.

Một trao đổi HTTP/1.1 tuần tự có thể trông như sau:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as HTTP/1.1 server
    C->>S: TCP handshake, TLS handshake nếu HTTPS
    Note over C,S: Cùng một TCP connection
    C->>S: GET /products HTTP/1.1
    S-->>C: 200 OK + response body A (đầy đủ)
    C->>S: GET /orders HTTP/1.1
    S-->>C: 200 OK + response body B (đầy đủ)
    C->>S: GET /profile HTTP/1.1
    S-->>C: 200 OK + response body C (đầy đủ)
    Note over C,S: Sau đó giữ idle hoặc đóng theo chính sách
```

Ba request/response **không cần ba TCP handshakes** nếu connection còn phù hợp và được giữ lại. Với HTTPS, client cũng không phải thực hiện lại TLS handshake trên cùng connection đang sống.

### 3.1. Thông điệp có ranh giới rõ mới có thể tái sử dụng an toàn

HTTP/1.1 chạy trên **luồng byte TCP**. Nếu server/client không biết response body kết thúc ở đâu, byte của response hiện tại có thể bị đọc nhầm là byte của response kế tiếp.

Ví dụ server trả:

```http
HTTP/1.1 200 OK
Content-Type: text/plain
Content-Length: 5

hello
```

Khi đã đọc đủ **5 byte**, client biết response hoàn tất, và về nguyên tắc connection có thể tiếp tục dùng. Với body được đóng khung bằng `Transfer-Encoding: chunked`, client phải đọc **chunk kết thúc** và các trailer fields liên quan theo quy tắc framing.

Các trường hợp đặc biệt như response cho `HEAD`, `1xx`, `204` hoặc `304` **không có message body** theo quy tắc HTTP; client phải áp đúng luật chứ không cố đọc body để tìm điểm kết thúc.

**Nếu response body chưa được đọc hết, không tự gửi tiếp request trên cùng connection HTTP/1.1 như thể response cũ đã kết thúc.** Thư viện có thể tự drain phần còn lại, đóng connection hoặc dùng xử lý khác. Nếu streaming client bỏ dở body mà không release/cancel đúng cách, connection có thể không trở về pool.

### 3.2. `Connection: close` và sự khác biệt với HTTP keep-alive

Một HTTP/1.1 response có thể khai báo:

```http
HTTP/1.1 200 OK
Content-Length: 5
Connection: close

hello
```

Header `Connection: close` cho biết connection **không còn được giữ persistent sau exchange tương ứng**. Sau khi nhận hết response, client không nên đưa socket đó trở lại pool để gửi request mới. Tương tự, client có thể gửi `Connection: close` trong request để báo không muốn giữ kết nối.

Với HTTP/1.1, **không cần gửi `Connection: keep-alive` chỉ để yêu cầu persistence mặc định**. Một số server có thể có thêm `Keep-Alive` thông báo các tham số timeout/max theo các quy ước triển khai; không được xem đây là bảo đảm socket sẽ luôn còn sống chính xác đến mốc công bố.

HTTP/1.0 thường dùng cơ chế thỏa thuận `Connection: keep-alive` để duy trì connection, nhưng mức hỗ trợ và hành vi phụ thuộc implementation. Khi làm việc với hệ thống legacy, kiểm tra HTTP version và phản hồi thật thay vì giả định mọi server hành xử như HTTP/1.1.

**Phân biệt hai thuật ngữ cùng tên:**

- **HTTP keep-alive/persistence:** giữ **HTTP transport connection** để phục vụ request tiếp theo.
- **TCP keepalive:** những probe tùy chọn của hệ điều hành giúp phát hiện kết nối TCP không còn hoạt động khi nhàn rỗi; nó **không quyết định HTTP request/response framing** và không bảo đảm load balancer không đóng connection.

### 3.3. Vì sao một HTTP/1.1 connection có thể không đủ cho concurrency?

Trên một HTTP/1.1 connection thông thường, request kế tiếp được gửi sau khi response trước đã được xử lý đủ để tái sử dụng an toàn. **HTTP/1.1 pipelining** từng cho phép gửi nhiều requests mà chưa chờ response, nhưng server phải trả các response theo thứ tự, dễ chịu head-of-line blocking ở tầng HTTP và được dùng rất hạn chế trong client hiện đại.

Do đó connection pool HTTP/1.1 có thể mở **nhiều TCP/TLS connections tới cùng origin** để xử lý request đồng thời:

```text
HTTP/1.1 connection pool tới api.example.com:443
  Connection #1: [request A → response A] [request D → response D]
  Connection #2: [request B → response B]
  Connection #3: [request C → response C] [request E → response E]
```

Mở nhiều connections giúp tăng khả năng xử lý đồng thời nhưng tiêu thụ thêm socket, TLS state và tài nguyên máy chủ. Client cần giới hạn pool hợp lý, không đơn giản là “mỗi request tạo một client/socket mới”.

## 4. HTTP/2: một connection, nhiều streams đồng thời

Với HTTPS/TCP, HTTP/2 thường được chọn bởi TLS **ALPN `h2`**. Sau handshake, HTTP/2 dùng **binary frames và stream IDs** để nhiều request/response cùng hoạt động trên **một TCP/TLS connection**.

```mermaid
sequenceDiagram
    participant C as HTTP/2 client
    participant S as HTTP/2 server
    Note over C,S: Một TCP/TLS connection, ALPN h2
    C->>S: HEADERS: GET /products (stream 1)
    C->>S: HEADERS: GET /orders (stream 3)
    C->>S: HEADERS: GET /profile (stream 5)
    S-->>C: HEADERS + DATA (stream 3)
    S-->>C: HEADERS + DATA (stream 1)
    S-->>C: HEADERS + DATA (stream 5)
    Note over C,S: Các response có thể hoàn thành khác thứ tự
```

Đây là **multiplexing**: các frames của nhiều streams được xen kẽ trên cùng connection. Mỗi stream giữ trạng thái request/response riêng; **mở stream mới không mở thêm TCP connection và không lặp TLS handshake**.

### 4.1. Một connection HTTP/2 không có vô hạn streams

Server có thể thông báo **`SETTINGS_MAX_CONCURRENT_STREAMS`**, giới hạn số streams đồng thời mà một phía cho phép. Client còn phải tôn trọng flow control, HTTP/2 protocol state, memory và chính sách ứng dụng.

Nếu quá nhiều request cùng đến, HTTP client có thể:

- Chờ một slot stream trên connection hiện tại.
- Mở thêm connection nếu chính sách/implementation cho phép.
- Trả lỗi khi hàng đợi/pool/deadline vượt giới hạn.

Không nên quy “HTTP/2 có multiplexing” thành “HTTP/2 luôn dùng đúng một connection cho một origin” hoặc “tất cả request đều không bao giờ phải chờ”. TCP vẫn có **head-of-line blocking** nếu một segment bị mất, bởi các byte của toàn bộ HTTP/2 connection phải được TCP giao theo thứ tự.

### 4.2. Kết thúc stream khác kết thúc connection

Khi response stream nhận `END_STREAM` hợp lệ, exchange đó đã kết thúc; các streams khác vẫn có thể đang tải. Nếu client muốn hủy một download, nó có thể dùng **`RST_STREAM`** theo quy tắc HTTP/2 mà không phải đóng toàn bộ TCP connection.

`GOAWAY` là frame HTTP/2 báo rằng một phía không nhận xử lý thêm một số stream mới trên connection; nó có thông tin như **last stream ID** để giúp phía kia phân biệt request có thể chưa được xử lý. Sau GOAWAY, client cần ngừng phân bổ streams mới trên connection đang rút khỏi sử dụng và có thể mở connection thay thế.

**GOAWAY không đồng nghĩa mọi request hiện có thất bại, và cũng không tự bảo đảm mỗi request được phép retry vô điều kiện.** Phải xem phạm vi xử lý, method và kết quả quan sát được.

### 4.3. Origin coalescing trong HTTP/2

Thông thường client quản lý connection theo HTTPS origin. Tuy nhiên một HTTP/2 connection **có thể** được dùng cho request tới nhiều origins khi client xác minh connection/endpoint **được phép phục vụ từng origin** theo chuẩn và chính sách implementation.

Ví dụ certificate hợp lệ cho cả `api.example.com` và `static.example.com` là **một điều kiện hữu ích nhưng chưa đủ**: còn phải xem thông tin authority, route/address, tính xác thực của server và các quy tắc coalescing mà client tuân thủ. Không suy hai hostname cùng IP hoặc cùng certificate là chắc chắn dùng một TCP socket.

Một server nhận request tới authority mà mình không thể hoặc không muốn phục vụ trên connection hiện có có thể trả **`421 Misdirected Request`**. Client có thể cần chọn connection khác, và việc retry phải tuân thủ chính sách an toàn thích hợp.

## 5. HTTP/3: tái sử dụng QUIC connection

HTTP/3 sử dụng **QUIC trên UDP**, TLS 1.3 tích hợp trong QUIC và ALPN **`h3`**. Sau khi QUIC connection đã được thiết lập, client có thể mở **nhiều QUIC request streams** để phục vụ các HTTP exchanges tiếp theo.

```text
HTTP/3 QUIC connection tới HTTPS origin
  ├─ Request stream A: HEADERS GET /products → response
  ├─ Request stream B: HEADERS GET /orders   → response
  ├─ Request stream C: HEADERS GET /profile  → response
  └─ Control streams: SETTINGS và thông tin giao thức
```

QUIC hỗ trợ flow control, quản lý số stream, ACK và phục hồi packet loss ở transport. Các QUIC streams có thứ tự byte riêng nên không bị cùng kiểu head-of-line blocking của TCP giữa streams, nhưng vẫn chia sẻ congestion control, băng thông, connection-level limits và tài nguyên server.

### 5.1. HTTP/3 giữ connection giữa các request bằng cách nào?

Khi stream A kết thúc, QUIC connection **không buộc đóng**. Client có thể tiếp tục mở stream B nếu connection còn sống và giới hạn streams cho phép. Với HTTP/3, tín hiệu **FIN** kết thúc hướng truyền của stream, không phải kết thúc toàn bộ QUIC connection.

HTTP/3 có `GOAWAY` ở tầng HTTP/3 để thông báo dừng chấp nhận một tập request mới theo quy tắc stream IDs; QUIC cũng có cơ chế **CONNECTION_CLOSE** ở tầng transport/application. Đừng đồng nhất `GOAWAY` với FIN của một stream hay với việc đóng mọi UDP socket ngay lập tức.

### 5.2. Connection migration có liên quan reuse

QUIC dùng **connection IDs** và cơ chế path validation, có thể hỗ trợ tiếp tục một connection sau khi IP/cổng UDP thay đổi, chẳng hạn client chuyển Wi-Fi sang mạng di động. Điều này khác TCP, nơi đổi cặp endpoint IP/port thường làm connection cũ không còn hợp lệ.

Tuy nhiên migration **không được bảo đảm**: NAT, firewall, idle timeout, chính sách endpoint, path validation và QUIC transport parameters có thể khiến client phải tạo connection mới. Connection migration **không phải HTTP redirect** — URL/origin logic không đổi chỉ vì network path đổi.

### 5.3. HTTP/3 fallback không phải tái sử dụng connection HTTP/2

Một origin có thể hỗ trợ đồng thời HTTP/2/TCP và HTTP/3/QUIC. Client biết HTTP/3 qua `Alt-Svc`, bản ghi DNS HTTPS/SVCB hoặc cấu hình. Nếu QUIC không hoạt động và client cho phép, nó có thể chọn HTTP/2 hoặc HTTP/1.1 qua **một kết nối TCP/TLS riêng**.

**Không thể lấy một TCP/TLS connection HTTP/2 rồi “nâng cấp tại chỗ” thành QUIC/HTTP/3**; đó là hai transport khác nhau. HTTP version được chọn cho connection theo cơ chế giao thức, không tự đổi chỉ vì request mới tới cùng URL.
## 6. Connection pool: ai quản lý các kết nối được tái sử dụng?

**Connection pool** là phần quản lý nhiều connections để client có thể lấy một đường truyền phù hợp khi gọi request tiếp theo. Nó thường nằm trong `HttpClient`, HTTP library, browser hoặc proxy, chứ không phải một HTTP header có tên `Connection-Pool`.

Các trạng thái điển hình:

```mermaid
stateDiagram-v2
    [*] --> Connecting: cần connection mới
    Connecting --> Active: connect / TLS / ALPN thành công
    Connecting --> Closed: timeout hoặc handshake lỗi
    Active --> Idle: exchange hoàn tất, còn được reuse
    Idle --> Active: request tiếp theo phù hợp
    Idle --> Draining: idle timeout / max lifetime / server close
    Active --> Draining: GOAWAY / Connection close / chính sách
    Draining --> Closed: kết thúc exchange còn lại, đóng transport
    Active --> Closed: connection failure / reset
    Idle --> Closed: stale / RST / close bất thường
    Closed --> [*]
```

Đây là **mô hình khái niệm**, không phải API trạng thái bắt buộc của mọi HTTP client. Với HTTP/2/3, một connection có thể vừa xử lý stream đang hoạt động vừa còn capacity để nhận stream mới; do đó phân biệt `Active` và `Idle` trong sơ đồ không mô tả hết concurrency.

### 6.1. Pool chọn connection dựa vào điều gì?

Khi cần request mới, client phải đánh giá **đích logic, đường mạng và điều kiện an toàn**, không chỉ nhìn thấy một socket đang mở.

| Thuộc tính | Vì sao ảnh hưởng connection reuse? |
| --- | --- |
| **Scheme/host/port (origin)** | Connection phải được phép gửi request tới authority mục tiêu. |
| **HTTP version và transport** | HTTP/1.1/TCP, HTTP/2/TCP và HTTP/3/QUIC có framing và thiết lập khác nhau. |
| **Proxy/tunnel/route** | Một connection tới proxy khác connection trực tiếp; HTTPS CONNECT tunnel thường gắn với đích được tunnel. |
| **TLS identity/policy** | Chứng chỉ, SNI, trust store, client certificate/mTLS, security profile phải phù hợp. |
| **Địa chỉ đích/routing** | Pool/implementation có thể quản lý theo route, IP hoặc thông tin endpoint; không tự coi mọi IP tương đương. |
| **Trạng thái connection** | Socket có thể bị FIN/RST, QUIC close, GOAWAY, hết idle timeout hoặc không còn nhận request mới. |
| **Capacity** | HTTP/1.1 connection đang bận; HTTP/2/3 connection có thể hết stream slots hoặc flow-control capacity. |
| **Quy tắc isolation/privacy** | Browser, multi-tenant client hoặc ứng dụng có thể tách pool theo network partition, credentials hoặc policy. |

Không có quy tắc “hễ cùng hostname là cứ tái sử dụng” đúng cho mọi thư viện. Ví dụ một ứng dụng dùng hai `HttpClient` với **proxy khác nhau**, **client certificates khác nhau** hoặc **trust settings khác nhau** không được trộn các connections tùy tiện.

### 6.2. Trình tự mượn và trả connection

Một client gửi `GET /v1/orders` thường đi qua:

1. Xác định origin và route, xem có cached response hợp lệ không.
2. Tìm connection đáp ứng protocol/security/route constraints.
3. Nếu connection HTTP/1.1 đang nhàn rỗi, cho request chiếm connection trong thời gian trao đổi.
4. Nếu HTTP/2/3 còn stream capacity, mở stream mới trên connection đang sống.
5. Nếu không có capacity, **chờ slot hoặc mở connection mới** theo giới hạn của client.
6. Gửi request, đọc response theo framing và đưa connection/stream về trạng thái thích hợp.
7. Nếu server đóng kết nối hoặc có lỗi, **không trả connection chết vào pool**; dùng connection khác cho request sau.

Điều kiện kết thúc **response body** đặc biệt quan trọng. Một client streaming đọc headers rồi bỏ quên `InputStream` có thể giữ tài nguyên và làm pool hết connection slots, dù status đã là `200 OK`.

### 6.3. Pool-size và concurrency không phải cùng một con số

Giả sử pool giới hạn **4 connections** tới origin:

- Với HTTP/1.1 thông thường, nếu tất cả đang chờ response, request thứ năm có thể phải đợi hoặc thất bại theo acquisition timeout.
- Với HTTP/2, một connection có thể mang nhiều streams đồng thời, nên 4 connections có thể phục vụ nhiều hơn 4 exchanges.
- Với HTTP/3 cũng vậy, nhưng còn giới hạn QUIC stream counts/flow control và chính sách client.

Không thể chọn `maxConnections = số request đồng thời` làm công thức chung. Chọn cấu hình dựa vào request duration, throughput, concurrency, giới hạn server, số origins, stream limits và metrics thực tế. Tránh tăng vô hạn số connections để “chữa” mọi timeout vì có thể gây socket exhaustion, quá tải TLS, NAT/ephemeral port pressure hoặc resource contention.

### 6.4. Mỗi origin một pool hay nhiều origins chung một connection?

Thông thường pool tổ chức theo origin/route. HTTP/2/HTTP/3 **origin coalescing** có thể cho phép dùng connection cho origin khác trong những điều kiện xác thực và quyền phục vụ chặt chẽ, nhưng không phải default đơn giản cho mọi cặp hostname. Khi chưa rõ client và server có hỗ trợ/coalescing hợp lệ hay không, nên thiết kế và kiểm thử theo giả định **khác origin có thể cần connection riêng**.

Đặc biệt, thông tin **`Host` hoặc `:authority`** phải phản ánh đúng request target. Nếu client gửi authority sai trên connection đã coalesced, server có thể route sai, từ chối hoặc trả `421 Misdirected Request`; không được sửa vấn đề bằng cách bỏ TLS hostname verification.

## 7. Vòng đời và các cách connection bị đóng

Một connection không phải tài nguyên sống vĩnh viễn. Server, proxy, client, firewall, NAT và transport đều có thể tác động tới vòng đời.

### 7.1. Những loại timeout dễ nhầm

| Khái niệm | Phạm vi | Hậu quả có thể xảy ra |
| --- | --- | --- |
| **Connect timeout** | Chờ mở TCP hoặc QUIC connection mới. | Connection chưa sẵn sàng; request có thể thất bại/chọn đích khác. |
| **TLS/QUIC handshake timeout** | Chờ bảo mật/protocol negotiation. | Không có connection đủ điều kiện. |
| **Pool acquisition timeout** | Chờ connection/stream slot từ pool. | Không có capacity đúng hạn dù origin có thể khỏe. |
| **Request/overall deadline** | Thời gian toàn bộ lời gọi HTTP theo client. | Có thể hết hạn giữa upload hoặc download. |
| **Read/idle timeout** | Chờ dữ liệu trong một khoảng nhàn rỗi của một exchange. | Có thể hủy request đang tải mà không đóng mọi connection. |
| **Connection idle timeout** | Connection không có hoạt động trong thời gian quy định. | Client/server/proxy đóng một connection nhàn rỗi để giải phóng tài nguyên. |
| **Connection max lifetime / max age** | Tuổi tối đa của connection dù có đang được sử dụng. | Có thể đưa connection vào trạng thái draining và mở kết nối mới. |
| **Server keep-alive timeout** | Giới hạn chờ request tiếp theo trên persistent connection. | Server có thể đóng idle connection trước khi client reuse. |

Các tên/tùy chọn cấu hình **khác nhau theo thư viện và server**; một số chỉ đóng connection khi nhàn rỗi, số khác để request đang chạy hoàn tất rồi mới retire. Không coi HTTP header `Keep-Alive: timeout=...`, khi có, là hợp đồng sống lâu tuyệt đối qua mọi proxy.

### 7.2. FIN, RST, GOAWAY và QUIC CONNECTION_CLOSE

| Tín hiệu | Tầng | Ý nghĩa trong quyết định reuse |
| --- | --- | --- |
| **TCP FIN** | TCP | Một phía đóng truyền byte có trật tự; connection đang đóng không nên cấp cho request mới. |
| **TCP RST** | TCP | Kết nối bị reset; các request/response có thể thất bại. |
| **`Connection: close`** | HTTP/1.1 | Không giữ HTTP/1.1 connection persistent sau exchange liên quan. |
| **HTTP/2 `GOAWAY`** | HTTP/2 | Rút connection khỏi việc nhận stream mới theo quy tắc; không đồng nghĩa reset mọi stream đang có. |
| **HTTP/2 `RST_STREAM`** | HTTP/2 stream | Kết thúc một stream bị reset, connection có thể vẫn dùng cho stream khác. |
| **HTTP/3 `GOAWAY`** | HTTP/3 | Báo dừng nhận thêm request streams theo quy tắc HTTP/3, cho phép graceful shutdown. |
| **QUIC `CONNECTION_CLOSE`** | QUIC | Đóng cả QUIC connection; các streams bị ảnh hưởng. |
| **QUIC `RESET_STREAM`** | QUIC stream | Kết thúc một phía truyền của stream do lỗi/hủy, không nhất thiết đóng connection. |

**TCP keepalive probes, HTTP/2 PING và QUIC PING** là những cơ chế khác nhau giúp kiểm tra hoặc duy trì hoạt động theo mục tiêu và policy cụ thể. Chúng **không thay thế** quy tắc response framing và không bảo đảm firewall/proxy luôn giữ connection mở.

### 7.3. Stale connection: tưởng còn sống nhưng đã bị đóng

Một vấn đề kinh điển:

```mermaid
sequenceDiagram
    participant C as Client connection pool
    participant N as Proxy / firewall
    participant S as Server
    Note over C,S: Connection #1 sau response A đang idle
    N--xC: Proxy/server đóng idle connection
    Note left of C: Pool chưa phát hiện ngay trạng thái đóng
    C->>N: Client thử gửi request B trên connection #1
    N--xC: Reset/EOF hoặc write/read error
    Note left of C: Loại connection chết khỏi pool
    C->>S: Mở connection #2 nếu policy cho phép
    Note over C,S: Retry request B chỉ khi an toàn theo ngữ nghĩa
```

Sơ đồ giản lược: packet/FIN/RST và thời điểm kernel báo lỗi khác nhau. **Stale reuse race** có thể xảy ra ngay cả khi có kiểm tra socket trước đó: giữa lúc kiểm tra và lúc gửi, peer vẫn có thể đóng connection.

Giải pháp kỹ thuật phổ biến là cấu hình **idle eviction/connection lifetime hợp lý**, tôn trọng tín hiệu close/GOAWAY, quản lý response body đúng cách, retry ở tầng client có kiểm soát và xem log/metrics. Không có kiểm tra `isOpen()` nào tuyệt đối bảo đảm connection sẽ sống cho đến khi request sau hoàn tất.

## 8. Reuse, DNS, load balancer và proxy

### 8.1. DNS thay đổi không tự di chuyển một TCP connection đang sống

Giả sử `api.example.com` ban đầu phân giải tới `203.0.113.10` rồi DNS chuyển tới `203.0.113.20`. Một **TCP connection đang mở** tới `203.0.113.10:443` không tự chuyển IP đích chỉ vì DNS record mới.

Khi reuse connection đó, request có thể tiếp tục tới **backend/edge cũ** miễn connection còn hợp lệ và server vẫn phục vụ origin. Khi phải mở connection mới, client có thể dùng kết quả DNS mới theo cache, TTL và thuật toán chọn địa chỉ. Điều này ảnh hưởng rollout, cân bằng tải, failover và draining.

**Không dùng DNS TTL làm “thời hạn socket TCP phải đóng” theo luật bắt buộc**. DNS cache policy và connection lifetime là hai cơ chế khác nhau. Khi cần chuyển lưu lượng nhanh, hệ thống thường kết hợp quản lý pool/lifetime với load balancer và graceful shutdown thay vì chỉ giảm TTL.

### 8.2. Load balancer và giữ connection ở các hop

Một request qua reverse proxy có thể có **hai kết nối độc lập**:

```text
Client --(TCP/TLS hoặc QUIC)--> Edge --(HTTP/TCP/TLS...)--> Origin app
                  connection A                  connection B
```

Edge có thể reuse **connection A** với client và dùng **pool connection B** riêng để gọi upstream; lifetime, idle timeout, HTTP version và TLS config của hai chặng có thể khác nhau. Việc client nhìn thấy connection reuse không chứng minh edge reuse upstream connection.

Một response cache hit tại edge thậm chí **không cần gửi request mới tới app**. Khi backend scaling, proxy có thể dùng connection cũ tới instance đã được rút khỏi service nếu không có draining/pool policy phù hợp.

### 8.3. Forward proxy và CONNECT tunnel

Khi dùng forward proxy, client có thể thiết lập TCP connection **tới proxy**, không trực tiếp tới origin.

- Với HTTP request qua HTTP proxy, kết nối tới proxy có thể được tái sử dụng theo quy tắc proxy/protocol, nhưng request-target và routing còn phụ thuộc proxy.
- Với HTTPS qua HTTP/1.1 proxy thông dụng, client gửi **`CONNECT host:port`** để tạo tunnel. Sau đó TLS tới origin chạy **xuyên tunnel**, và connection/tunnel này thường được gắn với endpoint đích.
- Với các dạng proxy HTTP/2/HTTP/3, có thể có multiplexed tunnels/streams; hành vi phụ thuộc giao thức và triển khai.

Không suy một TCP connection đang mở tới proxy có thể tùy ý dùng lại làm TLS tunnel đã xác thực tới **bất kỳ HTTPS origin nào**. Cần giữ ranh giới origin, proxy policy và authentication.

### 8.4. TLS certificate rotation, client cert và các ranh giới bảo mật

TLS server identity được kiểm tra khi thiết lập kết nối theo chính sách client. Thay chứng chỉ trên server hoặc xoay cấu hình TLS thường tác động **những lần handshake mới**; existing connection có thể vẫn hoạt động trong vòng đời của nó theo policy. Nếu muốn thu hồi/đổi nhanh các phiên đang hoạt động, cần có kế hoạch connection draining hoặc policy bảo mật riêng, không chỉ thay certificate file.

Với **mTLS**, HTTP client identity có thể được gắn với TLS connection. Không dùng một connection đã thiết lập bằng chứng chỉ client A để gửi request mà policy yêu cầu danh tính TLS client B. Cũng cần tách pool phù hợp nếu route qua proxy với trust settings, SNI hoặc credentials khác nhau.
## 9. Điều kiện để tái sử dụng connection sau response

Sau khi nhận response, client không thể chỉ nhìn `HTTP 200` rồi lập tức đưa connection vào pool. Cần xét **response đã kết thúc đúng quy tắc hay chưa**, connection có còn phù hợp hay không, và ứng dụng có quyết định hủy không.

### 9.1. Đọc hết response body là mốc quan trọng

Một response HTTP/1.1 có:

```http
HTTP/1.1 200 OK
Content-Type: application/octet-stream
Content-Length: 1000

...1000 byte content...
```

Nếu ứng dụng chỉ đọc 200 byte rồi bỏ `InputStream`, còn 800 byte thuộc **response hiện tại** trên TCP connection. Đưa connection đó ngay cho request mới mà không xử lý phần dư sẽ làm parser đọc sai ranh giới. Client HTTP library có thể:

- Đọc tiếp (drain) phần còn lại để tái sử dụng.
- Đóng connection vì response không được tiêu thụ hết.
- Giữ connection bận cho tới khi caller đọc/đóng/hủy stream.

Với **HTTP/2/3**, client có thể cancel/reset **một stream**, và connection có thể tiếp tục phục vụ các stream khác. Tuy nhiên, stream lifecycle, flow-control state và tài nguyên phải được giải phóng đúng cách. **Không đọc body** vẫn có thể gây rò rỉ hoặc làm cạn pool nếu không cancel theo API.

```mermaid
flowchart TD
    A["Client đã nhận response headers"] --> B{"Response có content?"}
    B -- "Không theo method/status" --> C["Exchange kết thúc theo protocol"]
    B -- "Có" --> D["Đọc/tiêu thụ content"]
    D --> E{"Đã tới end marker và kiểm tra framing hợp lệ?"}
    E -- "Có" --> C
    E -- "Không" --> F{"Caller hủy/đóng body đúng cách?"}
    F -- "Có" --> G["Client drain/close hoặc reset stream"]
    F -- "Không" --> H["Tài nguyên có thể còn bị giữ"]
    C --> I{"Connection còn sống và hợp policy?"}
    G --> I
    I -- "Có" --> J["Cho phép reuse"]
    I -- "Không" --> K["Đóng/rút khỏi pool"]
```

Cần hiểu thêm: `HEAD`, `1xx`, `204` và `304` có quy tắc **không có response content**; không dùng metadata `Content-Length` trên HEAD/304 để cố đọc body không tồn tại. Ở HTTP/2/3, stream end vẫn phải theo đúng protocol state.

### 9.2. Những tình huống không nên hoặc không thể reuse

- Peer đã gửi `Connection: close` trong HTTP/1.1, hoặc server bắt đầu đóng socket theo transport.
- Connection đang **draining/GOAWAY** và không được cấp request/stream mới.
- Connection không còn khả dụng do TCP RST, QUIC close, timeout hoặc protocol error.
- Proxy, origin, TLS identity hoặc client certificate của request mới không phù hợp.
- HTTP/1.1 response có framing không tin cậy hoặc chưa được đọc/hủy đúng.
- Connection hết pool max lifetime, idle timeout, stream capacity hoặc vi phạm chính sách isolation.
- Client process đã kết thúc, pool được đóng hoặc object quản lý connection bị giải phóng theo cách triển khai.

Không phải status `4xx` hay `5xx` tự động buộc đóng connection. Một response `404` hoặc `503` được gửi đúng framing **vẫn có thể** cho phép reuse connection nếu không có chỉ dẫn/điều kiện phải đóng. Ngược lại, response `200` bị cắt giữa chừng **không** bảo đảm connection dùng lại an toàn.

## 10. Connection reuse không thay đổi ngữ nghĩa HTTP và retry

### 10.1. Method, status và body không quyết định duy nhất việc reuse

Một HTTP client có thể gửi `GET`, `POST`, `PUT`, `DELETE` qua connection phù hợp; việc chọn method **không tự bắt buộc** mở TCP connection mới. `Authorization` và `Cookie` là metadata của từng request, còn kết nối TLS có trạng thái bảo mật riêng; phải bảo vệ ranh giới danh tính/tenant và policy trong việc chia sẻ pool.

`Content-Type`, `Accept` và `Accept-Encoding` quyết định cách server diễn giải request content và chọn response representation, **không chọn lại HTTP version cho connection đang tồn tại**. Content negotiation có thể tạo response `406` hoặc `415`, nhưng đó vẫn là HTTP response, không phải lỗi TCP handshake.

### 10.2. Redirect và connection reuse

Nếu server trả:

```http
HTTP/1.1 307 Temporary Redirect
Location: https://api.example.com/v2/orders
Content-Length: 0

```

Đích redirect vẫn cùng origin `https://api.example.com:443`, nên client có thể dùng lại connection phù hợp sau khi xử lý response redirect và tuân policy. Nếu `Location` trỏ sang `https://accounts.example.org/login`, origin khác thường cần kết nối khác; với HTTP/2/3 coalescing là trường hợp đặc biệt chỉ khi đủ điều kiện.

**Redirect tạo một HTTP request mới**, không làm connection hiện có “tự biến” thành connection tới host khác. Hành vi giữ/chuyển method của `301`/`302`/`303`/`307`/`308` phải theo ngữ nghĩa redirect, không dựa vào việc connection có reuse hay không.

### 10.3. Cache có thể loại bỏ hoàn toàn nhu cầu gửi request

Một GET có cached response còn fresh có thể trả dữ liệu ngay từ browser/CDN/cache mà không dùng connection tới origin. Một GET conditional mang `If-None-Match` có thể được gửi trên connection đã reuse và nhận `304 Not Modified`.

Vì vậy:

- **HTTP cache hit:** có thể không có request mạng ở hop đó.
- **Connection reuse:** có request được gửi qua connection đã mở.
- **`304`:** server/intermediary đã trả một HTTP response để validate representation; không phải chỉ báo “socket reuse thành công”.

Trong log, đừng lấy số request nhìn thấy ở origin để suy số lần client đã gọi API nếu có CDN/proxy/cache.

### 10.4. Lỗi trên connection cũ và an toàn retry

Giả sử client reuse một connection từ pool rồi nhận TCP RST khi đang gửi request. Có thể xảy ra:

1. Peer đã đóng connection **trước khi** request mới tới.
2. Một phần hoặc toàn bộ request đã đến server, nhưng response bị mất hoặc connection bị reset.
3. Proxy đã nhận và chuyển tiếp request dù client chỉ nhìn thấy lỗi transport.

**Không được tự kết luận server chưa xử lý request chỉ từ lỗi “connection reset”.**

| Request khi lỗi | Hướng xử lý an toàn |
| --- | --- |
| `GET` hoặc `HEAD` | Có thể retry với giới hạn/deadline và backoff phù hợp khi lỗi tạm thời; xem cache và hợp đồng API. |
| `PUT` / `DELETE` | Idempotent theo hiệu ứng dự định, nhưng vẫn cần xem concurrency/preconditions và kết quả trước đó. |
| `POST` / `PATCH` | Không tự retry nếu có rủi ro làm thay đổi trạng thái, trừ khi API hỗ trợ cơ chế như idempotency key. |
| Stream upload lớn đã gửi một phần | Kiểm tra server có hỗ trợ resume, status endpoint và ngữ nghĩa thao tác hay không. |
| HTTP/2 GOAWAY / HTTP/3 GOAWAY | Xác định stream nào có thể chưa được xử lý theo protocol state, rồi quyết định retry an toàn theo method/API. |

Ví dụ POST tạo thanh toán:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Payment server
    Note over C,S: Connection từ pool được dùng lại
    C->>S: POST /payments + Idempotency-Key: pay-42
    S->>S: Giao dịch có thể đã được commit
    S--xC: Connection reset trước khi response tới client
    Note left of C: Client không biết chắc server đã xử lý
    C->>S: Dùng connection khác, retry cùng key khi API cho phép
    S-->>C: Kết quả giao dịch đã ghi nhận
```

Sơ đồ **giả định server có triển khai idempotency key đúng hợp đồng và xử lý race atomic**. Header `Idempotency-Key` tự nó không đảm bảo “exactly once”. Ngoài retry, client còn cần deadline, request ID, status lookup và giới hạn backoff để tránh làm quá tải server.

### 10.5. Không nhầm connection reuse với HTTP session của người dùng

**Session cookie**, bearer token và server-side user session là những khái niệm ứng dụng; chúng có thể sống qua nhiều HTTP connections. Ngược lại, một HTTPS connection có thể chở nhiều requests với headers/cookies khác nhau khi thư viện và policy cho phép.

Không dùng connection identity làm bằng chứng duy nhất cho user authentication. Với mTLS, identity gắn với phiên TLS lại có tác động trực tiếp tới lựa chọn connection phù hợp, nên cần tách các pool/connection theo yêu cầu bảo mật.
## 11. Thực hành với curl: quan sát một connection được dùng lại

**Điểm then chốt:** hai lần chạy `curl` như **hai process riêng** thường có connection pools riêng, nên không quan sát được reuse giữa chúng theo cách thông thường. Muốn kiểm tra reuse với curl, hãy gửi **nhiều URL trong cùng một invocation** (hoặc dùng một ứng dụng HTTP client sống đủ lâu), rồi đối chiếu verbose output.

`example.com` là hostname dành cho tài liệu; server, HTTP version và chính sách keep-alive có thể thay đổi theo môi trường.

### 11.1. HTTP/1.1: nhiều GET trong một tiến trình curl

**Linux/macOS:**

```bash
curl -v --http1.1 \
  https://example.com/ \
  https://example.com/
```

**Windows PowerShell:**

```powershell
curl.exe -v --http1.1 https://example.com/ https://example.com/
```

Tìm trong verbose output những thông tin như:

- Lần đầu có kết nối TCP/TLS mới, ví dụ dòng `Trying...`, `Connected to...`, thông tin TLS/ALPN.
- Sau response đầu, curl có thể ghi `Connection #... to host ... left intact` hoặc thông báo tương đương.
- Với request thứ hai, curl có thể ghi `Re-using existing connection` (câu chữ tùy phiên bản), thay vì tạo TCP/TLS handshake mới.

**Không đảm bảo luôn thấy reuse:** server có thể đóng connection, response có thể không reusable, curl/proxy có chính sách riêng, hoặc route/transport không phù hợp. Nếu curl tạo connection mới, hãy đọc nguyên nhân thay vì coi đó là lỗi mặc định.

### 11.2. HTTP/2: multiplexing và reuse có thể được quan sát

```bash
curl -v --http2 \
  https://example.com/ \
  https://example.com/
```

Lệnh yêu cầu hỗ trợ HTTP/2 từ bản build `curl` và endpoint; kiểm tra `curl --version` có tính năng `HTTP2` và đọc kết quả thực tế. **`--http2` không ép server phải hỗ trợ HTTP/2**: HTTPS có thể dùng HTTP/1.1 nếu đó là giao thức được chọn.

Hai URL trong lệnh trên được xử lý tuần tự theo cách gọi đơn giản của curl. Nếu muốn kiểm tra **multiplexing đồng thời**, cần một client/thiết lập có khả năng gửi request đồng thời (ví dụ Java `sendAsync`). **Reuse tuần tự và multiplexing đồng thời không phải cùng một phép kiểm tra.**

Với curl có bản build và endpoint hỗ trợ HTTP/3, có thể dùng `curl -v --http3 ...` để nghiên cứu QUIC connection reuse. `--http3-only` chỉ thử HTTP/3 khi phù hợp; nó không fallback theo kiểu `--http3` trong những phiên bản curl hỗ trợ. Luôn kiểm tra `curl --version` và log HTTP version thực tế, không tự suy từ scheme HTTPS.

### 11.3. Theo dõi số connection mới và thời gian

Một số phiên bản curl hỗ trợ các biến `--write-out` như `%{num_connects}`, `%{time_connect}`, `%{time_appconnect}`, `%{time_starttransfer}` và `%{http_version}`.

Ví dụ dùng một URL trước:

```bash
curl -sS -o /dev/null \
  -w 'status=%{http_code} version=%{http_version} new_connections=%{num_connects} connect=%{time_connect} total=%{time_total}\n' \
  https://example.com/
```

`num_connects` mô tả số connection mới được tạo trong transfer theo định nghĩa của curl, **không phải số request đã xử lý**, và khi proxy hoặc redirect tham gia thì cần giải thích dựa vào toàn bộ log. Một lần GET riêng biệt ở invocation mới không phải phép đo reuse tốt.

### 11.4. Nhầm lẫn rất thường gặp với `--no-keepalive`

Tùy chọn `curl --no-keepalive` nói về **TCP keepalive probes**, không phải công tắc chung “tắt HTTP/1.1 persistent connection reuse”. Không nên dùng nó làm bằng chứng rằng client nhất định mở TCP connection mới cho mỗi request.

Để kiểm tra chủ đích đóng HTTP/1.1 connection, có thể dùng một endpoint lab hỗ trợ HTTP/1.1 và quan sát một request có `Connection: close`; vẫn phải xem kết quả thực tế. **Không tự đặt `Connection: close` trong HTTP/2 hoặc HTTP/3**: đây là header mang ý nghĩa connection-specific thuộc HTTP/1.1, không hợp lệ theo cùng cách trong h2/h3.

### 11.5. Thực hành kiểm tra nguyên nhân không reuse

Lặp lại phép thử trong những điều kiện riêng biệt và đối chiếu:

1. **Cùng origin:** gọi hai paths khác nhau dưới cùng scheme/host/port.
2. **Khác port:** thay `https://example.com` bằng một endpoint hợp lệ cùng host nhưng port khác và xem client mở connection khác.
3. **Khác hostname:** gọi hai origins và xem cách client chọn connection; không tự suy coalescing.
4. **Chờ idle:** đo khi gọi cách nhau một khoảng vượt giới hạn server/proxy; hiện tượng đóng/timeout tùy cấu hình cụ thể.
5. **Có proxy:** ghi rõ `HTTPS_PROXY`, `HTTP_PROXY`, `NO_PROXY` hoặc cấu hình proxy liên quan, tránh nhầm connection tới proxy với origin.
6. **H2/H3:** quan sát giới hạn hỗ trợ protocol của client/server; protocol khác không dùng cùng transport connection.

Không cần tạo tải lớn để thấy keep-alive. Khi dùng endpoint công cộng, giữ số request nhỏ, tôn trọng chính sách dịch vụ và không dùng payload nhạy cảm trong verbose log.

## 12. Thực hành Java: sử dụng một HttpClient cho nhiều request

Với Java 11 trở lên, `java.net.http.HttpClient` có thể quản lý connection pool và tái sử dụng kết nối cho các request phù hợp. Ví dụ sau tạo **một HttpClient** và dùng nó gửi **ba GET tuần tự**.

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class ConnectionReuseDemo {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .version(HttpClient.Version.HTTP_2)
                .build();

        URI uri = URI.create("https://example.com/");

        for (int i = 1; i <= 3; i++) {
            HttpRequest request = HttpRequest.newBuilder()
                    .uri(uri)
                    .timeout(Duration.ofSeconds(15))
                    .GET()
                    .build();

            long startNanos = System.nanoTime();
            HttpResponse<byte[]> response = client.send(
                    request, HttpResponse.BodyHandlers.ofByteArray());
            long elapsedMillis =
                    (System.nanoTime() - startNanos) / 1_000_000;

            System.out.printf(
                    "request=%d status=%d version=%s bytes=%d ms=%d%n",
                    i,
                    response.statusCode(),
                    response.version(),
                    response.body().length,
                    elapsedMillis);
        }
    }
}
```

**Giải thích:**

- **`HttpClient` được tạo một lần**, có cơ hội giữ kết nối/cấu hình để request sau sử dụng. Tạo client mới cho từng request thường làm giảm cơ hội reuse và tăng overhead, dù hành vi chia sẻ tài nguyên cụ thể phụ thuộc implementation.
- `HttpClient.Version.HTTP_2` là phiên bản ưu tiên trong Java HTTP Client; kết nối thực tế có thể dùng HTTP/1.1. `response.version()` cho biết phiên bản đã sử dụng cho exchange.
- `BodyHandlers.ofByteArray()` đọc **toàn bộ response content** trước khi hoàn tất `send(...)` trong trường hợp thành công; phù hợp minh họa với body nhỏ. Với response lớn, dùng `ofFile()`, `ofInputStream()` hoặc một subscriber phù hợp.
- `elapsedMillis` đo toàn bộ lời gọi theo phía ứng dụng, **không phải số mili giây của riêng TCP/TLS handshake**. Server, network, cache, tải hệ thống và JVM cũng ảnh hưởng.
- Ba lời gọi thành công **không đủ để chứng minh chỉ dùng một TCP socket**. Hãy kiểm tra connection log/packet capture hoặc HTTP client diagnostics ở môi trường của bạn.

**Java `java.net.http.HttpClient` trong ví dụ Java 11 có các phiên bản `HTTP_1_1` và `HTTP_2`, không phải API HTTP/3/QUIC chuẩn tương tự qua flag `HTTP_3`.** Nếu ứng dụng cần HTTP/3, phải sử dụng implementation/client hỗ trợ h3 tương ứng.

### 12.1. Gửi các request đồng thời với `sendAsync`

Để quan sát sự khác biệt giữa reuse và multiplexing, hãy dùng **cùng HttpClient** rồi gửi hai request đồng thời:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.concurrent.CompletableFuture;

public class ConcurrentHttpDemo {
    public static void main(String[] args) {
        HttpClient client = HttpClient.newBuilder()
                .version(HttpClient.Version.HTTP_2)
                .build();

        URI uri = URI.create("https://example.com/");
        HttpRequest a = HttpRequest.newBuilder(uri).GET().build();
        HttpRequest b = HttpRequest.newBuilder(uri).GET().build();

        CompletableFuture<HttpResponse<Void>> first =
                client.sendAsync(a, HttpResponse.BodyHandlers.discarding());
        CompletableFuture<HttpResponse<Void>> second =
                client.sendAsync(b, HttpResponse.BodyHandlers.discarding());

        CompletableFuture.allOf(first, second).join();

        System.out.println("A: " + first.join().statusCode()
                + " " + first.join().version());
        System.out.println("B: " + second.join().statusCode()
                + " " + second.join().version());
    }
}
```

`BodyHandlers.discarding()` **tiêu thụ và bỏ nội dung response** theo API, khác với bỏ dở một `InputStream` chưa đọc. Nếu server/client chọn HTTP/2, hai exchange **có thể** được multiplex trên cùng connection. Tuy nhiên **đồng thời gọi `sendAsync` không bảo đảm cùng một connection**: cần xem HTTP version, stream capacity, policy và log/capture. Nếu h1 được chọn, client có thể dùng nhiều TCP connections.

### 12.2. Đừng bỏ quên response body stream

Khi dùng `BodyHandlers.ofInputStream()`, Java HTTP Client có thể trả response object **trước khi caller đọc hết body**. Ví dụ:

```java
HttpResponse<java.io.InputStream> response = client.send(
        request, HttpResponse.BodyHandlers.ofInputStream());

try (java.io.InputStream input = response.body()) {
    byte[] buffer = new byte[8192];
    while (input.read(buffer) != -1) {
        // Xử lý byte đã nhận
    }
}
```

Giả định `client` và `request` đã được khai báo trong phạm vi phù hợp. Đọc tới EOF và đóng stream giúp client quản lý response lifecycle. Nếu chủ động hủy sớm, đóng stream theo API, hiểu rằng với HTTP/1.1 client có thể phải **đóng socket thay vì reuse**, trong khi HTTP/2 có thể reset stream riêng.

Không phải mọi `send()` trả response đều đã đọc body: **BodyHandler/BodySubscriber được chọn quyết định thời điểm hoàn tất mà caller quan sát**.
## 13. Quan sát và chẩn đoán connection reuse trong hệ thống thật

Khi phân tích latency hoặc lỗi connection, đừng chỉ hỏi **“API trả bao nhiêu mili giây?”**. Hãy hỏi thêm:

- Request có dùng **connection cũ** hay mở mới?
- Connection cũ có đang **idle**, **active**, **draining** hoặc **đã chết**?
- Giao thức được chọn là HTTP/1.1, HTTP/2 hay HTTP/3?
- Request có chờ **pool slot** hay **stream capacity** không?
- Lỗi xuất hiện **trước gửi request**, **đang gửi body** hay **đang nhận response**?
- Connection được đóng bởi **client, server, reverse proxy hay network middlebox**?
- Có **cache hit hoặc redirect** làm số exchange với origin khác số lời gọi ứng dụng không?

### 13.1. Các metrics hữu ích

Tên metrics phụ thuộc thư viện, framework và hệ thống quan sát; bảng sau mô tả **ý nghĩa cần đo**, không phải tên metric chuẩn bắt buộc.

| Nhóm quan sát | Metric/sự kiện đáng theo dõi | Điều giúp nhận ra |
| --- | --- | --- |
| Connection lifecycle | Số connection mới, active, idle, closed, age | Churn, kết nối sống quá ngắn, số socket tăng |
| Pool pressure | Số request chờ pool, acquisition wait, timeout | Pool quá nhỏ, body bị bỏ dở hoặc backend xử lý lâu |
| TLS/QUIC setup | Số handshake mới/resumed, handshake time/failures | Chi phí không được tránh khi không reuse |
| HTTP/2/3 | Active streams, stream limits, GOAWAY, reset | Multiplexing, draining, hết stream capacity |
| TCP/QUIC errors | FIN/RST, connection reset, idle timeout, packet loss | Stale connection, middlebox hoặc network issue |
| Response lifecycle | TTFB, download duration, bytes read, truncated body | Status đã nhận nhưng content chưa hoàn tất |
| Per-route latency | Method/route template/status/upstream duration | Chậm do business service hoặc reverse proxy |
| Retry behavior | Số retry, reason, idempotency key outcomes | Retry storm, thao tác POST bị lặp |
| HTTP cache/redirect | Cache hit/revalidation, redirect hops | Request mạng có thể không tương ứng một lần gọi API |

**Lưu ý tính đại diện:** một TCP connection có thể chở nhiều HTTP/1.1 exchanges theo thời gian, một HTTP/2 connection có thể chở nhiều streams đồng thời, một proxy có thể có hai pool độc lập ở hai hop. Vì vậy **connection count** không thể được dùng như **request count**.

### 13.2. Bảng chẩn đoán sự cố thường gặp

| Triệu chứng | Nguyên nhân cần xét | Hướng kiểm tra |
| --- | --- | --- |
| Request đầu chậm, các request sau nhanh | DNS, TCP/TLS/QUIC handshake, connection reuse, JIT, cache | So sánh connect/TTFB/total, HTTP version và handshake log |
| Request nào cũng mở TCP connection mới | Client mới mỗi lần, server đóng, proxy policy, body chưa được tiêu thụ, idle limit | Xem reuse log, `Connection: close`, pool config |
| Idle lâu thì request đầu tiên bị reset | Stale pooled connection hoặc middlebox timeout | Đọc FIN/RST, idle timeout hai đầu, retry policy |
| Có nhiều request đồng thời bị chờ | Pool/stream limit, thiếu connections, server chậm | Pool-acquisition wait, active streams, server capacity |
| HTTP/2 vẫn mở nhiều TCP connections | Stream limit, policy, coalescing, network routing, client implementation | Log protocol và cấu hình pool, `SETTINGS_MAX_CONCURRENT_STREAMS` |
| HTTP/3 không reuse connection HTTP/2 cũ | Hai transport khác nhau | Kiểm tra ALPN `h2`/`h3` và QUIC UDP |
| Redirect làm xuất hiện connection mới | Đổi origin/route/TLS policy | So sánh scheme, host, port, proxy và certificate |
| Status `200` nhưng connection không reuse | Body chưa đọc hết, server `Connection: close`, timeout | Kiểm tra framing và body lifecycle |
| `421 Misdirected Request` | HTTP/2 coalescing/authority không được server chấp nhận | Kiểm tra hostname, certificate, authority và route |
| Đổi DNS nhưng request vẫn đến edge cũ | Connection cũ chưa đóng, load balancer/proxy reuse | Kiểm tra remote IP per-connection và draining |

### 13.3. Vấn đề về an toàn khi tối ưu pool

Dù hiệu năng quan trọng, không nên đánh đổi các ranh giới bảo mật:

- Không bỏ xác minh chứng chỉ TLS để dễ coalesce giữa origins.
- Không reuse TLS client certificate của tenant A cho request cần client identity B.
- Không coi `Cookie` hoặc bearer token của một request là state tự động áp dụng cho request tiếp theo.
- Không trộn các connection từ proxy hoặc trust profile không phù hợp.
- Không cho phép server/proxy không đáng tin điều khiển việc sử dụng `Forwarded`/`X-Forwarded-Host` làm authority bảo mật.
- Không vô hạn connections/streams hoặc retries; đặt giới hạn tài nguyên để tránh tự gây quá tải.

## 14. Case study: ba request, một connection và một lần lỗi

Giả sử ứng dụng Java sử dụng **một HttpClient** gọi cùng HTTPS origin:

```text
T0  GET  /v1/catalog
    TCP connect → TLS/ALPN h2 → HTTP/2 stream 1 → 200 OK, body đầy đủ

T1  GET  /v1/products
    Mở HTTP/2 stream 3 trên connection cũ → 200 OK, body đầy đủ

T2  POST /v1/orders
    Mở HTTP/2 stream 5 trên connection cũ → server xử lý tạo đơn
    Proxy/server đóng connection trước khi response tới client
```

Đọc tình huống theo đúng tầng:

1. **T0** tạo connection mới, chịu chi phí TCP/TLS; response đầu được đọc đủ.
2. **T1** có thể reuse connection đã xác thực. Không có handshake mới, nhưng đây vẫn là một HTTP request mới và vẫn có response riêng.
3. **T2** cũng dùng stream mới trên connection cũ, **không mặc nhiên an toàn retry** chỉ vì reset xảy ra sau đó. POST có thể đã tạo đơn nhưng response không đến.
4. Nếu API hỗ trợ `Idempotency-Key` và tra trạng thái, client có thể dùng cơ chế đó theo hợp đồng; nếu không, phải điều tra trạng thái trước khi gửi lại.
5. Nếu server đã gửi `GOAWAY` trước T2, client cần tuân theo thông tin stream và quyết định có mở connection khác; GOAWAY không có nghĩa tự động rollback mọi request.
6. Nếu T1 được trả từ HTTP cache mà không có request mạng, không được đếm T1 như một exchange thực sự trên connection ở hop đó.

**Bài học:** reuse giải quyết **chi phí thiết lập transport**, không xóa **ngữ nghĩa nghiệp vụ**, lỗi truyền tải hay trách nhiệm xử lý một POST có trạng thái không chắc chắn.

## 15. Câu hỏi tự kiểm tra

### Câu 1. “Mỗi HTTP request bắt buộc có một TCP handshake mới.”

**Sai.** HTTP/1.1 có persistent connections; HTTP/2 dùng multiplexing trên TCP/TLS; HTTP/3 dùng nhiều QUIC streams trên QUIC connection. Request mới có thể dùng connection đang tồn tại.

### Câu 2. “HTTP/1.1 muốn giữ connection phải luôn gửi `Connection: keep-alive`.”

**Sai.** HTTP/1.1 dùng persistent connection mặc định khi phù hợp. `Connection: close` mới là tín hiệu chủ động không giữ connection sau exchange liên quan.

### Câu 3. “HTTP/2 cho phép nhiều streams đồng thời, vậy không bao giờ cần connection thứ hai.”

**Sai.** Còn giới hạn stream concurrency, flow control, policy của client/server, route và connection health. Không bảo đảm một connection duy nhất trong mọi tình huống.

### Câu 4. “Client chỉ đọc response headers của HTTP/1.1 rồi có thể dùng connection đó cho request khác.”

**Sai trong trường hợp body còn chưa xử lý.** Client phải đọc hết body đúng framing, hoặc hủy/đóng theo chính sách để không trộn dữ liệu response cũ với request/response tiếp theo.

### Câu 5. “`Connection: close` trong HTTP/2 là cách chuẩn để hết keep-alive.”

**Sai.** `Connection` là header connection-specific thuộc HTTP/1.1 và không được dùng như vậy trong HTTP/2/3. HTTP/2/3 có cơ chế stream, GOAWAY và transport close riêng.

### Câu 6. “Hai hostname cùng IP và certificate thì chắc chắn dùng chung một HTTP/2 connection.”

**Sai.** Cần đáp ứng điều kiện authority/connection coalescing và chính sách client/server; có thể xuất hiện `421 Misdirected Request`. Không tắt kiểm tra chứng chỉ để ép chia sẻ connection.

### Câu 7. “DNS A record đổi là mọi TCP connection cũ tự chuyển sang IP mới.”

**Sai.** TCP connection đang sống không tự chuyển endpoint theo DNS record mới. Những kết nối mới mới có thể dùng thông tin địa chỉ mới, tùy DNS cache và chính sách route.

### Câu 8. “TCP RST khi gửi lại request trên connection cũ chứng minh POST chưa tới server.”

**Sai.** Server hoặc proxy có thể đã nhận request và thực thi nghiệp vụ. Retry POST phải dựa trên hợp đồng an toàn/idempotency, không chỉ lỗi transport.

### Câu 9. “HTTP/3 có thể dùng chính TCP connection HTTP/2 cũ vì cùng URL HTTPS.”

**Sai.** HTTP/3 chạy trên QUIC/UDP; HTTP/2 phổ biến chạy trên TCP/TLS. Hai đường truyền không được biến đổi thành nhau tại chỗ.

### Câu 10. “Từ `200 OK` có thể kết luận connection được trả về pool.”

**Sai.** Còn phải đọc đủ body, giải framing/stream lifecycle, kiểm tra `Connection: close`, GOAWAY, timeout và tình trạng connection. `200` là status HTTP, không phải trạng thái pool.

## 16. Checklist khi thiết kế và debug connection reuse

1. **Đích của request:** scheme, host, port và proxy/route có phù hợp connection đang có không?
2. **Protocol hiện tại:** HTTP/1.1, HTTP/2 hay HTTP/3; TLS identity và ALPN có phù hợp không?
3. **Pool lifecycle:** client có được tái sử dụng giữa các request không; pool có timeout/max connection/limits phù hợp không?
4. **Response consumption:** body đã đọc hết hoặc được hủy/đóng đúng cách chưa?
5. **Server signals:** có `Connection: close`, FIN/RST, GOAWAY, QUIC close hay idle timeout không?
6. **Concurrency:** HTTP/1.1 có phải chờ connection rảnh; h2/h3 còn stream slots và flow-control capacity không?
7. **Tầng proxy/cache:** connection đang reuse ở client–edge hay edge–origin; có cache hit làm không phát sinh request mạng không?
8. **Lỗi/trạng thái nghiệp vụ:** nếu request bị reset sau khi gửi, phương thức và API có cho phép retry không?
9. **Số liệu:** có log connection creation/reuse, pool wait, HTTP version, TTFB, body completion và lỗi stream không?
10. **Bảo mật:** có phân tách origin, client certificate, tenant và trust profile đúng chính sách không?

## 17. Những điểm cần nhớ

- **Connection reuse không đồng nghĩa HTTP response cache**: reuse gửi request mới trên transport đã mở, còn cache hit có thể không cần request mạng.
- **HTTP/1.1 persistent** giúp trao đổi nhiều request tuần tự trên cùng TCP/TLS connection; đọc đủ response body là điều kiện quan trọng để tái sử dụng an toàn.
- **HTTP/2 multiplex** nhiều streams đồng thời trên connection TCP/TLS; stream mới không phải handshake mới nhưng vẫn có stream limits, flow control và GOAWAY.
- **HTTP/3 multiplex** nhiều QUIC streams trên QUIC/UDP connection với TLS 1.3 tích hợp; fallback sang HTTP/2 cần transport connection khác.
- **Pool cần chọn connection đúng origin, proxy, TLS identity, protocol, capacity và policy**; khác hostname hoặc thay DNS không có nghĩa luôn dùng được socket hiện có.
- **Keep-alive không có nghĩa sống vĩnh viễn**: idle timeout, max lifetime, FIN/RST, GOAWAY, QUIC close và middleboxes đều có thể khiến connection không còn reusable.
- **Không đọc body hoặc bỏ dở stream** có thể giữ pool slot hoặc khiến connection phải đóng; dùng đúng BodyHandler/stream cancellation.
- **Lỗi trên connection cũ không chứng minh server chưa xử lý request**. Retry cần đúng method, idempotency và trạng thái nghiệp vụ.
- **Quan sát thực tế mới xác nhận được reuse**: dùng nhiều request trong cùng process/client, đọc HTTP version, connection logs, pool metrics và sự kiện transport.

Khi đã phân biệt được **một HTTP exchange, một stream và một connection**, bạn sẽ hiểu vì sao request đầu tiên có thể chậm nhưng request tiếp theo nhanh hơn, vì sao một HTTP/2 connection có thể chở nhiều request cùng lúc, và vì sao timeout/đóng kết nối phải được xử lý cẩn thận để giao tiếp client–server vừa nhanh vừa đúng ngữ nghĩa.
