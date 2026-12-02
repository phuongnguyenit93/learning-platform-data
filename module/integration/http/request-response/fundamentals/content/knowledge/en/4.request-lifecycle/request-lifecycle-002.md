# Thiết lập TCP cho HTTP/1.1 và HTTP/2 trong các trường hợp tương ứng

Trong hành trình **HTTP request–response**, sau khi client đã xác định URL và có địa chỉ mạng phù hợp, nó phải có một đường truyền để trao đổi thông điệp với phía nhận. Với **HTTP/1.1** và **HTTP/2 dùng TCP**, đường truyền cơ sở là một **kết nối TCP**. Tuy nhiên, trình tự thực tế khác nhau tùy URL dùng `http` hay `https`, client và server thống nhất HTTP version nào, có proxy hay không và có sẵn kết nối để tái sử dụng hay không.

Bài học này thuộc chương **Hành trình yêu cầu** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`: theo dấu từ lúc cần kết nối đến lúc có thể gửi request, phân biệt rõ **TCP handshake**, **TLS handshake**, **thương lượng HTTP/1.1 hoặc HTTP/2**, các cách tái sử dụng kết nối và lỗi thường gặp. Khả năng đọc đúng từng bước giúp chẩn đoán vấn đề client–server trước khi phân tích method, status code, header, body, redirect, cache hay content negotiation.

## 1. TCP nằm ở đâu trong hành trình gửi HTTP request?

Hãy xét một request tới:

```text
https://api.example.com:443/v1/orders?limit=10
```

Một client kết nối **trực tiếp** và chưa có kết nối mở thường đi qua:

1. Phân tích URL: scheme `https`, hostname `api.example.com`, port `443`, path `/v1/orders` và query `limit=10`.
2. Xác định địa chỉ IP đích từ cấu hình, cache, DNS hoặc IP literal đã có trong URL; có thể thử nhiều địa chỉ IPv4/IPv6.
3. Hệ điều hành chọn địa chỉ IP nguồn, cổng nguồn tạm thời, tuyến mạng rồi **thiết lập TCP** với `IP_đích:443`.
4. Vì đây là **HTTPS qua TCP**, hai phía tiếp tục **TLS handshake** để xác thực và thiết lập bảo mật; **ALPN** có thể chọn `h2` hoặc `http/1.1`.
5. Client gửi HTTP request theo phiên bản đã thống nhất; server trả HTTP response qua kết nối.

Nếu ứng dụng đã có kết nối còn phù hợp trong connection pool, các bước 2–4 có thể không cần lặp lại cho request mới. Nếu dùng HTTP/3, bước vận chuyển thuộc **QUIC/UDP**, không thuộc phạm vi thiết lập TCP ở bài này.

```mermaid
flowchart TD
    U["Client có URL cần gọi"] --> P{"Đã có kết nối phù hợp?"}
    P -- "Có" --> R["Tái sử dụng kết nối, gửi HTTP request"]
    P -- "Chưa" --> D["Xác định IP, port và tuyến mạng"]
    D --> T["TCP three-way handshake"]
    T --> S{"Scheme và cách giao tiếp?"}
    S -- "http, không TLS" --> A["HTTP/1.1 hoặc HTTP/2 cleartext nếu được hỗ trợ"]
    S -- "https" --> L["TLS handshake và ALPN"]
    L --> H{"HTTP được chọn"}
    H -- "http/1.1" --> B["Gửi request HTTP/1.1"]
    H -- "h2" --> C["HTTP/2 connection preface rồi các stream"]
    A --> R2["Gửi request/nhận response"]
    B --> R2
    C --> R2
```

**Phân biệt các khái niệm:**

| Khái niệm | Chức năng | Điều nó **không** bảo đảm |
| --- | --- | --- |
| DNS | Tìm thông tin để xác định địa chỉ ứng viên cho hostname. | Không chứng minh port đang mở hay server HTTP đang khỏe. |
| TCP | Tạo luồng byte hai chiều, có thứ tự và có cơ chế truyền lại dữ liệu bị mất. | Không tự mã hóa dữ liệu và không quyết định HTTP version. |
| TLS | Bảo vệ, xác thực kết nối HTTPS; có thể thỏa thuận giao thức ứng dụng qua ALPN. | Không tự biến HTTP/1.1 thành HTTP/2 khi hai bên chưa hỗ trợ. |
| HTTP/1.1, HTTP/2 | Quy định cách biểu diễn request, response và quản lý trao đổi thông điệp. | Không bắt buộc mỗi request mở một TCP connection. |

## 2. TCP three-way handshake diễn ra như thế nào?

TCP giao tiếp theo cặp socket endpoint và phân biệt một kết nối bằng thông tin địa chỉ/cổng ở hai đầu cùng giao thức TCP. Trong một lần kết nối ra ngoài, client thường dùng **ephemeral port** (cổng nguồn do hệ điều hành cấp), chẳng hạn:

```text
Client  10.0.0.25:53142   →   Server 203.0.113.20:443   (TCP)
```

Các IP trong ví dụ thuộc dải dùng cho tài liệu hoặc mạng riêng; không phải endpoint API thực.

### 2.1. Ba bước mở kết nối

```mermaid
sequenceDiagram
    participant C as Client (TCP)
    participant S as Server (TCP)
    Note over C,S: Server đang lắng nghe trên IP:port
    C->>S: SYN, seq = x
    Note left of C: SYN-SENT
    S-->>C: SYN + ACK, seq = y, ack = x+1
    Note right of S: SYN-RECEIVED
    C->>S: ACK, ack = y+1
    Note over C,S: Kết nối TCP ở trạng thái ESTABLISHED
```

1. **SYN:** client yêu cầu mở kết nối, gửi số thứ tự khởi đầu (initial sequence number) và các TCP option thích hợp, như MSS hoặc hỗ trợ window scaling.
2. **SYN–ACK:** server đồng ý thiết lập, xác nhận SYN của client và gửi SYN của server.
3. **ACK:** client xác nhận SYN của server. Khi handshake hoàn tất, hai phía có luồng byte TCP để ứng dụng sử dụng.

Trong trường hợp thông thường, **three-way handshake tiêu tốn khoảng một RTT (round-trip time)** trước khi client có thể gửi dữ liệu ứng dụng trên kết nối mới. Đây không phải một thời gian cố định: còn phụ thuộc độ trễ, mất gói, truyền lại SYN và hành vi của hệ điều hành. Các cơ chế tùy chọn như TCP Fast Open có thể thay đổi thời điểm gửi dữ liệu, nên không được xem mô hình ba bước là mô tả tuyệt đối cho mọi triển khai.

**TCP `ESTABLISHED` không có nghĩa HTTPS đã sẵn sàng.** Sau TCP, HTTPS còn cần TLS. Ngược lại, với HTTP/1.1 không mã hóa trên `http://`, client có thể gửi HTTP sau khi TCP sẵn sàng mà không cần TLS.

### 2.2. TCP bảo đảm điều gì khi truyền HTTP?

TCP cung cấp **luồng byte có thứ tự**, không bảo toàn ranh giới từng lần `send()` hay một HTTP message. Một HTTP request có thể chia thành nhiều TCP segment; nhiều phần dữ liệu HTTP có thể nằm cùng một segment. TCP dùng ACK, truyền lại gói mất, cửa sổ nhận và điều khiển tắc nghẽn để truyền byte đáng tin cậy theo thứ tự trong phạm vi kết nối.

Do đó:

- HTTP/1.1 phải dùng cú pháp message và quy tắc **message framing** như `Content-Length` hoặc `Transfer-Encoding: chunked` để biết body kết thúc ở đâu.
- HTTP/2 có **binary frames** và **streams** để phân chia thông điệp trên cùng luồng byte TCP.
- Nếu TCP mất một segment, các byte đến sau có thể phải chờ phần còn thiếu được truyền lại trước khi ứng dụng đọc chúng theo thứ tự. Hiện tượng này tạo **head-of-line blocking ở tầng TCP** kể cả khi HTTP/2 multiplex nhiều stream.

TCP không biết `GET`, `POST`, `404` hay JSON; các thông tin này được diễn giải ở các tầng phía trên.

## 3. Trường hợp HTTP/1.1: TCP trực tiếp, rồi có thể thêm TLS

HTTP/1.1 có thể chạy trực tiếp trên TCP không mã hóa hoặc trên TCP được bảo vệ bằng TLS.

### 3.1. HTTP/1.1 qua `http://`

Ví dụ:

```text
http://example.com:80/products?sort=asc
```

Nếu chưa có kết nối phù hợp, client có thể thực hiện:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as HTTP server
    C->>S: TCP SYN
    S-->>C: TCP SYN-ACK
    C->>S: TCP ACK
    C->>S: GET /products?sort=asc HTTP/1.1 + Host
    S-->>C: HTTP/1.1 200 OK + headers + body
    Note over C,S: Có thể giữ TCP để dùng lại
```

Một request gửi trực tiếp đến origin có dạng:

```http
GET /products?sort=asc HTTP/1.1
Host: example.com
Accept: application/json

```

Đây là ví dụ request-line, header và dòng trống kết thúc header; request `GET` này không mang body. Nếu URL có port khác mặc định, giá trị `Host` thông thường cần thể hiện port, chẳng hạn `Host: example.com:8080`.

Không có TLS chỉ vì client dùng TCP hoặc server lắng nghe port 443; **scheme và cấu hình dịch vụ** mới quyết định trình tự giao tiếp.

### 3.2. HTTP/1.1 qua `https://`

Với:

```text
https://example.com:443/products
```

Client thiết lập TCP, tiếp tục **TLS handshake**, kiểm tra chứng chỉ và sau đó mới gửi request HTTP/1.1 dưới dạng dữ liệu đã mã hóa. Trong trường hợp server hỗ trợ cả HTTP/1.1 và HTTP/2, TLS **ALPN** có thể chọn `http/1.1` khi phù hợp. Kết quả không phải HTTP/2 chỉ vì URL dùng HTTPS.

```mermaid
sequenceDiagram
    participant C as HTTPS client
    participant S as HTTPS server
    C->>S: TCP three-way handshake
    Note over C,S: TCP ESTABLISHED
    C->>S: TLS ClientHello (SNI, ALPN)
    S-->>C: TLS handshake, chứng chỉ, lựa chọn ALPN
    Note over C,S: TLS hoàn tất và xác thực đạt
    C->>S: HTTP/1.1 request qua TLS
    S-->>C: HTTP/1.1 response qua TLS
```

Sơ đồ rút gọn các message TLS, không thể hiện chính xác từng flight của TLS 1.2/TLS 1.3. **SNI** giúp server chọn cấu hình TLS cho hostname; chứng chỉ phải hợp lệ với tên dịch vụ client đang truy cập. **ALPN** cho phép thỏa thuận protocol identifier như `http/1.1` hoặc `h2` trong TLS handshake.

### 3.3. HTTP/1.1 và keep-alive

Với HTTP/1.1, kết nối **persistent** mặc định được sử dụng nếu không có thỏa thuận hoặc header buộc đóng. Khi HTTP response đã được đọc hết đúng quy tắc framing, một request khác có thể dùng lại **cùng TCP connection**.

```text
TCP connection #1:
  [TCP handshake] [TLS nếu HTTPS]
  [HTTP/1.1 request A] → [response A]
  [HTTP/1.1 request B] → [response B]
  [HTTP/1.1 request C] → [response C]
  [đóng TCP khi cần]
```

Một số lưu ý:

- `Connection: close` cho biết bên gửi không muốn giữ kết nối sau response/request tương ứng.
- **HTTP/1.1 pipelining** từng cho phép gửi nhiều request trước khi nhận response, nhưng ít được sử dụng trong client hiện đại do khó xử lý và vấn đề chặn ở cấp response. Thực tế thường trao đổi tuần tự trên mỗi kết nối HTTP/1.1, hoặc mở nhiều kết nối TCP để có concurrency.
- Connection pool có thể duy trì nhiều kết nối tới cùng origin. Chính sách thời gian idle, số kết nối và điều kiện tái sử dụng phụ thuộc client và server.
- **HTTP keep-alive** (tái sử dụng kết nối) khác **TCP keepalive** (các probe tùy chọn của hệ điều hành để phát hiện kết nối chết khi nhàn rỗi).

## 4. Trường hợp HTTP/2: vẫn dùng TCP, nhưng cách sử dụng kết nối khác

HTTP/2 thường triển khai qua HTTPS, với tên giao thức trong ALPN là **`h2`**. HTTP/2 **không thay TCP handshake**: nếu cần kết nối mới, TCP vẫn thiết lập bằng SYN → SYN–ACK → ACK. Điểm khác nằm ở **thỏa thuận phiên bản HTTP và cách nhiều request cùng dùng một kết nối**.

### 4.1. HTTP/2 qua HTTPS (`h2`)

Trình tự điển hình:

1. Client tạo kết nối TCP với địa chỉ IP/cổng của origin hoặc đích tương ứng.
2. Trong TLS handshake, client đề xuất những giao thức ứng dụng mà nó hỗ trợ qua **ALPN**, ví dụ `h2` và `http/1.1`.
3. Server chọn `h2` nếu đáp ứng được điều kiện. Client xác thực TLS như bình thường.
4. Hai phía khởi tạo **HTTP/2 connection**, gồm connection preface và các frame `SETTINGS` theo giao thức.
5. Client gửi request dưới dạng frame trên các **stream**, với các pseudo-header như `:method`, `:scheme`, `:authority` và `:path`. Server trả response trên stream tương ứng.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: TCP SYN
    S-->>C: TCP SYN-ACK
    C->>S: TCP ACK
    C->>S: TLS ClientHello, ALPN: h2 / http/1.1
    S-->>C: TLS handshake, chọn ALPN: h2
    Note over C,S: TLS đã thiết lập
    C->>S: HTTP/2 connection preface + SETTINGS
    S-->>C: HTTP/2 SETTINGS
    C->>S: HEADERS (stream 1)
    C->>S: HEADERS (stream 3)
    S-->>C: HEADERS/DATA (stream 3)
    S-->>C: HEADERS/DATA (stream 1)
    Note over C,S: Hai response có thể hoàn thành khác thứ tự
```

HTTP/2 có connection preface dành cho client (bao gồm chuỗi mở đầu đặc trưng) và trao đổi frame `SETTINGS`. Sơ đồ lược bỏ ACK của SETTINGS, luồng TLS chi tiết và các frame điều khiển khác để nhấn mạnh thứ tự các giai đoạn.

**Ví dụ request HTTP/2 về mặt logic:**

```text
:method: GET
:scheme: https
:authority: api.example.com
:path: /v1/orders?limit=10
accept: application/json
```

Đây **không phải request-line văn bản truyền trực tiếp trên dây**: HTTP/2 mã hóa header thành các block và đóng gói trong binary frames. Header `Host` của HTTP/1.1 tương ứng chủ yếu với `:authority` ở HTTP/2; các quy tắc của giao thức vẫn kiểm soát tính hợp lệ của authority.

### 4.2. Multiplexing: nhiều stream trên một TCP connection

HTTP/2 cho phép nhiều request/response đang hoạt động đồng thời trên các **stream logic riêng**, dù các frame của chúng xen kẽ trên cùng kết nối TCP.

```text
                     TCP connection (1)
┌─────────────────────────────────────────────────────────┐
│ TLS nếu dùng h2                                        │
│ [S1 HEADERS] [S3 HEADERS] [S1 DATA] [S3 DATA] [S1 DATA]│
└─────────────────────────────────────────────────────────┘
  Stream 1: GET /orders      ↔ response /orders
  Stream 3: GET /products    ↔ response /products
```

So với cách dùng HTTP/1.1 thông thường:

| Tiêu chí | HTTP/1.1 | HTTP/2 |
| --- | --- | --- |
| TCP handshake khi mở kết nối mới | Cần. | Cũng cần. |
| TLS cho URL HTTPS | Cần. | Cần khi dùng `h2`. |
| Cách biểu diễn thông điệp | Request-line/status-line, header dạng văn bản; body được framing theo HTTP/1.1. | Binary frames, header được nén bằng HPACK, stream độc lập ở tầng HTTP. |
| Đồng thời trên một kết nối | Thường một request đang chờ response tại một thời điểm; pipelining hiếm dùng. | Nhiều stream đồng thời; frame có thể xen kẽ. |
| Số kết nối tới một origin | Client có thể tạo nhiều TCP connection để phục vụ concurrency. | Thường tái sử dụng ít kết nối hơn nhờ multiplexing, nhưng không bảo đảm chỉ một. |
| Truyền lại gói bị mất | Do TCP. | Vẫn do TCP; stream khác có thể bị chậm vì mất byte trên cùng TCP. |

Không nên hiểu “HTTP/2 có nhiều stream” là “HTTP/2 có nhiều TCP connection”. **Stream** là khái niệm tầng HTTP/2, còn TCP vẫn chỉ cung cấp một luồng byte có thứ tự. Server/client có giới hạn stream đồng thời và có thể mở thêm kết nối tùy chính sách.

### 4.3. Khi ALPN không chọn `h2`

Nếu client hỗ trợ HTTP/2 nhưng server chỉ thương lượng `http/1.1`, phiên HTTPS thường tiếp tục bằng **HTTP/1.1** (nếu client chấp nhận). Chỉ bật tùy chọn `--http2` ở client không bảo đảm server sẽ sử dụng HTTP/2.

Nếu không có giao thức ứng dụng chung, yêu cầu ALPN hoặc chính sách client/server có thể làm kết nối thất bại; hành vi phụ thuộc triển khai. **Không được tự gửi frame HTTP/2** trên một kết nối TLS mà hai bên đã thỏa thuận HTTP/1.1.

### 4.4. HTTP/2 không mã hóa (`h2c`)

HTTP/2 cũng được định nghĩa cho kết nối cleartext dùng scheme `http`; tên thường gặp là **`h2c`**. Hai cách khởi động được mô tả trong giao thức là:

- **Upgrade từ HTTP/1.1:** client gửi HTTP/1.1 request có header `Upgrade: h2c` và `HTTP2-Settings` hợp lệ; server chấp nhận bằng `101 Switching Protocols`, sau đó hai phía chuyển sang trao đổi HTTP/2.
- **Prior knowledge:** client đã biết server hỗ trợ HTTP/2 cleartext tại đích nên mở TCP rồi gửi HTTP/2 connection preface trực tiếp, không cần bước HTTP/1.1 Upgrade.

Cả hai cách đều sử dụng **TCP**, nhưng không thực hiện TLS hoặc ALPN cho kết nối cleartext đó. **Hỗ trợ `h2c` không phổ biến hoặc có thể bị tắt** trên browser, proxy và các server triển khai Internet công cộng. Không suy đoán rằng mọi URL `http://` sẽ chạy HTTP/2.

Lưu ý `101 Switching Protocols` trong nhánh `h2c` là một **HTTP response phục vụ nâng cấp giao thức**, khác với kết quả ALPN `h2` trong TLS handshake; khi HTTPS thương lượng `h2` qua ALPN thì **không cần response 101**.

## 5. Bảng quyết định: Khi nào TCP và TLS được tạo?

| Tình huống | TCP connection mới? | TLS handshake? | Giao thức HTTP sau đó |
| --- | --- | --- | --- |
| `http://...`, chưa có kết nối, server dùng HTTP/1.1 | Có. | Không. | HTTP/1.1. |
| `https://...`, chưa có kết nối, ALPN chọn `http/1.1` | Có. | Có. | HTTP/1.1 qua TLS. |
| `https://...`, chưa có kết nối, ALPN chọn `h2` | Có. | Có. | HTTP/2 qua TLS. |
| `http://...`, client/server thống nhất `h2c` | Có. | Không. | HTTP/2 cleartext. |
| Request mới dùng connection HTTP/1.1 còn phù hợp | Không. | Không lặp lại. | HTTP/1.1 trên kết nối cũ. |
| Request mở stream HTTP/2 mới trên connection còn phù hợp | Không. | Không lặp lại. | HTTP/2 trên stream mới. |
| HTTPS sử dụng HTTP/3 | Không dùng TCP cho kết nối HTTP/3. | TLS 1.3 được tích hợp vào QUIC. | HTTP/3 qua QUIC/UDP. |

Bảng mô tả kết nối **tới origin trong trường hợp trực tiếp**. Nếu qua proxy, client có thể thiết lập TCP tới proxy thay vì IP origin; tham khảo phần 7.

Cách nghĩ chính xác là **mỗi lần cần kết nối TCP mới mới có TCP handshake**, còn một **HTTP request** có thể chỉ là lần trao đổi tiếp theo trên kết nối đã tồn tại.

## 6. Thời gian thiết lập kết nối ảnh hưởng request latency ra sao?

Một request đầu tiên trên HTTPS/TCP có thể phải trả chi phí của nhiều giai đoạn:

```text
Bắt đầu request
  |-- phân giải địa chỉ nếu cần ------|
                                     |-- TCP connect (≈ 1 RTT) --|
                                                                |-- TLS handshake --|
                                                                                    |-- gửi HTTP request --|
                                                                                                          |-- nhận byte response đầu tiên
```

**RTT** là thời gian một lượt đi và về của tín hiệu giữa hai phía. Trong mô hình điển hình, TCP three-way handshake tốn khoảng một RTT. TLS 1.3 full handshake thông thường có thể hoàn tất trong khoảng một RTT bổ sung trước khi dữ liệu ứng dụng thông thường được gửi; TLS 1.2 full handshake có thể cần nhiều vòng hơn. Những giá trị này chỉ để xây dựng trực giác: TLS session resumption, packet loss, TCP Fast Open, kết nối đã có sẵn, proxy, phát hiện IPv4/IPv6 và triển khai client/server có thể thay đổi thời gian thực tế.

Có thể tách thời gian tổng thành các pha quan sát được:

- **DNS time:** client cần bao lâu để có đáp án tên miền nếu phải tra cứu.
- **TCP connect time:** bao lâu để kết nối transport được mở.
- **TLS time:** thời gian thiết lập và xác thực TLS cho HTTPS.
- **Time to first byte (TTFB):** thời điểm nhận byte đầu tiên của response, tính từ mốc mà công cụ đo quy định; bao gồm cả thời gian gửi request và xử lý phía server, không phải chỉ thời gian mạng.
- **Transfer time:** thời gian nhận phần còn lại của response, chịu ảnh hưởng băng thông, flow control, congestion và kích thước body.

**Các mốc của công cụ có thể mang tính tích lũy.** Ví dụ trong `curl`, `time_connect` là thời gian tính từ khi bắt đầu transfer tới lúc thiết lập transport kết nối; `time_appconnect` là thời gian tới lúc thiết lập ứng dụng/TLS hoàn tất. Không được cộng các mốc tích lũy với nhau để tính tổng.

Tái sử dụng TCP connection và TLS session tiết kiệm các bước thiết lập khác nhau: **connection reuse** bỏ qua cả TCP lẫn TLS handshake cho request mới trên kết nối đó, còn **TLS resumption** có thể rút ngắn TLS handshake khi vẫn phải tạo TCP connection mới.

## 7. Những nhánh đặc biệt trong request lifecycle

### 7.1. Client kết nối qua proxy

Với HTTP proxy cấu hình rõ, **TCP connection đầu tiên thường nối tới proxy**:

```text
Client --TCP--> Proxy --(kết nối tới origin)--> HTTP origin
```

Cho HTTPS qua proxy HTTP/1.1 thông thường, client có thể gửi `CONNECT api.example.com:443 HTTP/1.1`. Sau khi proxy chấp nhận đường hầm, client thực hiện TLS **xuyên qua tunnel** với origin rồi gửi HTTP/1.1 hoặc HTTP/2 theo khả năng thương lượng. Proxy có thể là bên phân giải tên origin; client chỉ phân giải hostname của proxy.

Vì vậy, log TCP của client không nhất thiết hiển thị IP của origin, và thời gian `connect` có thể chỉ là thời gian kết nối tới proxy. Các proxy khác nhau có cơ chế riêng; ví dụ trên chỉ mô tả trường hợp phổ biến, không bao quát mọi cách triển khai proxy hay HTTP/2 proxying.

### 7.2. Nhiều IP, IPv4/IPv6 và kết nối thử lại

Cùng hostname có thể có nhiều bản ghi A/AAAA. Client có thể thử IPv6 rồi IPv4, hoặc điều phối gần song song theo kiểu **Happy Eyeballs**. Mỗi địa chỉ ứng viên được thử bằng một lần thiết lập kết nối riêng; một lần thử timeout không nhất thiết làm cả request thất bại nếu còn ứng viên khả dụng.

TCP tự truyền lại gói SYN hoặc segment mất theo chính sách retransmission của TCP; cơ chế này **khác** việc HTTP client quyết định thử lại toàn bộ request. Nếu ứng dụng retry request, phải cân nhắc method, tính idempotent và khả năng server đã xử lý request trước khi kết nối đứt.

### 7.3. Redirect sang origin khác và connection pool

Nếu server trả `301`, `302`, `307` hay `308` trỏ tới origin khác, client có thể phải phân giải host và mở TCP/TLS connection tương ứng với origin mới. Nếu vẫn đúng origin và kết nối còn phù hợp, client có thể tái sử dụng kết nối.

Kết nối HTTP/2 còn có thể được tái sử dụng cho nhiều origin trong **một số điều kiện chặt chẽ** về chứng chỉ, khả năng phục vụ authority, địa chỉ, chính sách và triển khai. Không giả định “mỗi hostname đúng một TCP connection” hay “hai hostname luôn dùng chung kết nối”.

### 7.4. Kết thúc kết nối: FIN, RST và GOAWAY

- **TCP FIN** thường dùng khi một phía đóng truyền dữ liệu có trật tự; một kết nối có thể trải qua quá trình đóng theo từng chiều.
- **TCP RST** thường biểu thị reset/đứt kết nối ở tầng vận chuyển. Nó không phải một HTTP status code.
- **HTTP/1.1 `Connection: close`** báo ý định không giữ kết nối persistent sau trao đổi.
- **HTTP/2 `GOAWAY`** là frame tầng HTTP/2 báo dừng nhận stream mới trên kết nối; đây không đồng nghĩa TCP bị RST ngay. Client có thể cần tạo kết nối mới theo quy tắc của giao thức.

## 8. Chẩn đoán lỗi: kết nối TCP đã thành công chưa?

Một lỗi “không gọi được API” có thể nằm ở nhiều giai đoạn. Hãy nhìn dấu vết của từng tầng:

| Hiện tượng | Giai đoạn cần điều tra | Gợi ý đọc dấu vết |
| --- | --- | --- |
| Không tìm được địa chỉ host | DNS / cấu hình tên miền. | `NXDOMAIN`, resolver timeout, `hosts`, VPN, proxy. |
| `Connection refused` | Thiết lập TCP. | Không có listener ở IP:port, TCP RST, firewall/chính sách từ chối. |
| TCP connect timeout | Thiết lập TCP / mạng. | SYN bị lọc, mất gói, đường truyền, host không reachable. |
| TCP thành công nhưng TLS fail | TLS. | SNI, chứng chỉ, CA trust, version/cipher, chính sách TLS. |
| TLS thành công nhưng không lên HTTP/2 | ALPN / hỗ trợ HTTP. | ALPN chọn `http/1.1`, client `curl` không hỗ trợ HTTP/2, server chưa bật h2. |
| HTTP/2 `PROTOCOL_ERROR` / `GOAWAY` | Giao thức HTTP/2. | Frames, streams, settings, proxy hoặc phía server đóng phiên. |
| Có HTTP `400`, `404` hay `503` | Đã đến giai đoạn HTTP response. | Method, path, header, upstream, ứng dụng; không coi là lỗi TCP handshake. |
| Chạy được request đầu nhưng request sau lỗi | Connection reuse / pool / timeout / đóng kết nối. | Server idle timeout, kết nối cũ, xử lý retry và health check. |

Phân biệt một vài dấu hiệu thực tế:

- **Có log “Connected to …”** thường cho biết TCP connect đã thành công; vẫn cần kiểm tra TLS và HTTP.
- **Có TLS certificate error** nghĩa là đã đi xa hơn bước TCP trong trường hợp HTTPS/TCP.
- **Có HTTP response status** cho thấy đã trao đổi được thông điệp HTTP ở kết nối tương ứng, dù status là lỗi `4xx` hoặc `5xx`.
- **Server không nhận được HTTP request** có thể do lỗi xảy ra trước HTTP, do proxy/ngắt kết nối, hoặc do ghi log không đầy đủ; không thể suy ra chỉ từ một phía.

## 9. Thực hành quan sát TCP, TLS và HTTP version

Có thể kiểm tra với `example.com` (domain dành cho ví dụ tài liệu). Kết quả thay đổi theo mạng, proxy và tính năng của phiên bản công cụ đang cài.

### 9.1. Windows PowerShell

```powershell
# 1. Kiểm tra khả năng kết nối TCP tới port 443
Test-NetConnection example.com -Port 443

# 2. Xem phiên bản curl và tính năng được biên dịch
curl.exe --version

# 3. Yêu cầu HTTP/1.1 qua HTTPS, hiển thị thông tin kết nối/TLS
curl.exe -v --http1.1 https://example.com/

# 4. Đề nghị HTTP/2 qua HTTPS (cần curl có hỗ trợ HTTP/2)
curl.exe -v --http2 https://example.com/

# 5. Đọc các mốc thời gian tích lũy của một transfer
curl.exe -sS -o NUL -w 'dns=%{time_namelookup} tcp=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total} version=%{http_version}\n' https://example.com/
```

Trong PowerShell, dùng rõ `curl.exe` để tránh nhầm với alias `curl` trong một số phiên bản. Lệnh `Test-NetConnection` kiểm tra TCP, **không xác nhận TLS hoặc HTTP**. `curl --http2` chỉ đề nghị HTTP/2 khi có khả năng thương lượng; hãy đọc `version` hay log ALPN để biết phiên thực tế.

### 9.2. Linux/macOS

```bash
curl --version
curl -v --http1.1 https://example.com/
curl -v --http2 https://example.com/

curl -sS -o /dev/null \
  -w 'dns=%{time_namelookup} tcp=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total} version=%{http_version}\n' \
  https://example.com/
```

Nếu muốn xem trực tiếp ALPN và chứng chỉ khi có OpenSSL:

```bash
openssl s_client -connect example.com:443 \
  -servername example.com -alpn h2,http/1.1
```

Một số điều quan sát có ý nghĩa:

1. Trong verbose output, tìm “Trying …”, “Connected to …”: đây là dấu hiệu của giai đoạn chọn IP và thiết lập TCP (hoặc kết nối tới proxy).
2. Tìm ALPN được đề xuất và kết quả được chấp nhận: ví dụ `h2` hoặc `http/1.1`. Không tự suy HTTP/2 từ URL HTTPS.
3. So sánh `time_connect` với `time_appconnect`: ở một kết nối HTTPS mới điển hình, chênh lệch phản ánh một phần thời gian TLS; các mốc tích lũy không phải độc lập, và proxy/tái sử dụng kết nối làm việc diễn giải khác đi.
4. Tìm dòng biểu thị HTTP version thực tế, status response và quá trình reuse khi gọi nhiều request.
5. Nếu `curl --version` không liệt kê HTTP2 trong Features hoặc `--http2` báo không hỗ trợ, đó là giới hạn của bản build công cụ, **không chứng minh server không hỗ trợ HTTP/2**.

Không bắt buộc phải thấy đầy đủ từng TCP packet từ `curl -v`: công cụ này chủ yếu báo hoạt động ở mức client. Nếu cần nhìn chính xác SYN, SYN–ACK và ACK, dùng packet capture phù hợp với quyền và môi trường làm việc; nội dung HTTPS sau TLS được mã hóa.

### 9.3. Bài thực hành phân tích

Giả sử lần gọi đầu tới `https://api.example.com/orders` ghi lại:

```text
DNS: trả về IPv4 và IPv6
TCP: kết nối thành công tới một địa chỉ IPv4, port 443
TLS: thành công; ALPN chọn h2
HTTP: gửi GET /orders trên stream 1; nhận status 200
```

Ngay sau đó, ứng dụng gửi đồng thời thêm hai GET tới cùng origin và dùng được connection HTTP/2 cũ.

Hãy tự trả lời:

1. Request đầu tiên đi qua những handshake nào?
2. Hai request tiếp theo có cần mở thêm hai TCP connection và TLS handshake mới không?
3. Nếu một stream HTTP/2 truyền chậm do mất TCP segment, stream còn lại có thể bị ảnh hưởng không?
4. Nếu client chỉ đề xuất HTTP/1.1 trong ALPN, có thể tiếp tục dùng frame HTTP/2 như cũ không?

**Đáp án gợi ý:**

1. TCP three-way handshake, sau đó TLS handshake có ALPN chọn `h2`; rồi HTTP/2 connection preface và trao đổi request/response.
2. Không nhất thiết; theo giả thiết chúng dùng connection HTTP/2 còn sống, request mới chỉ mở stream mới, không lặp TCP/TLS handshake.
3. Có. HTTP/2 multiplex ở tầng HTTP nhưng vẫn dùng một luồng byte TCP theo thứ tự, nên mất gói có thể trì hoãn các stream khác trên cùng TCP connection.
4. Không. Nếu thương lượng và chọn HTTP/1.1, client phải gửi thông điệp đúng HTTP/1.1; muốn dùng h2 cần một kết nối phù hợp có thỏa thuận/thiết lập đúng.

## 10. Tự kiểm tra các tình huống dễ nhầm

| Nhận định | Đúng/sai | Giải thích |
| --- | --- | --- |
| “Cứ mỗi GET là phải có SYN/SYN–ACK/ACK mới.” | **Sai.** | Keep-alive, connection pool và HTTP/2 multiplex có thể tái sử dụng TCP. |
| “HTTP/2 không cần TCP.” | **Sai với h2/h2c.** | HTTP/2 trên các trường hợp đang xét dùng TCP; HTTP/3 mới sử dụng QUIC/UDP. |
| “HTTP/1.1 dùng HTTPS thì cần TCP và TLS.” | **Đúng trong trường hợp kết nối mới, trực tiếp.** | TCP trước, TLS sau, rồi HTTP/1.1 nếu được chọn. |
| “TCP đã connected thì chắc chắn HTTP request thành công.” | **Sai.** | TLS, ALPN, HTTP routing và xử lý ứng dụng còn có thể lỗi. |
| “ALPN chọn h2 nên gửi HTTP/1.1 request-line dạng văn bản.” | **Sai.** | HTTP/2 dùng pseudo-header và binary frames. |
| “HTTP/2 multiplex sẽ loại bỏ mọi head-of-line blocking.” | **Sai.** | Multiplex giảm chặn ở tầng HTTP nhưng vẫn có chặn do mất byte trên TCP. |
| “HTTP/2 cleartext bắt buộc TLS ALPN.” | **Sai.** | `h2c` có cơ chế Upgrade hoặc prior knowledge trên TCP cleartext. |

## 11. Những điều cần nhớ

- **TCP connection mới** cho HTTP/1.1 hoặc HTTP/2 trên TCP bắt đầu bằng quá trình thiết lập TCP; **HTTP request mới** có thể sử dụng lại kết nối đã mở.
- **`http://` và `https://` không giống nhau**: HTTPS qua TCP còn cần TLS. Với HTTPS, **ALPN** quyết định `h2` hay `http/1.1` khi hai bên cùng hỗ trợ và thống nhất.
- **HTTP/1.1** thường trao đổi tuần tự trên mỗi TCP connection; **HTTP/2** có nhiều stream được multiplex trên một kết nối.
- **HTTP/2 vẫn chịu tác động của TCP**, nhất là độ trễ, truyền lại segment và head-of-line blocking ở tầng vận chuyển.
- **Proxy, cache kết nối, IPv4/IPv6, TLS resumption và redirect** có thể làm hành trình thực tế khác với sơ đồ kết nối trực tiếp đơn giản.
- Khi debug, xác định lần lượt **DNS → TCP connect → TLS/ALPN → HTTP version → HTTP request/response** để biết vấn đề xảy ra ở tầng nào. HTTP status code chỉ xuất hiện khi đã đi đến giai đoạn trao đổi HTTP.

Từ nền tảng này, bạn có thể đọc traffic HTTP/1.1 và HTTP/2 đúng theo tầng, hiểu vì sao một số request mất thời gian ở bước `connect`, vì sao một số request dùng lại connection mà không handshake, và vì sao chọn HTTP/2 giúp nhiều request cùng chạy nhưng không làm biến mất những giới hạn của TCP.
