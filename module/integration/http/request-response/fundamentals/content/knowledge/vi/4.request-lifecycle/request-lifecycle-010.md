# Phân biệt thời gian kết nối, chờ byte đầu và tải hết nội dung

Trong hành trình HTTP request–response, câu nói **“API mất 2 giây”** chưa đủ để xác định nguyên nhân chậm. Hai giây đó có thể được dùng để **phân giải DNS và kết nối**, **gửi request/upload body**, **chờ server xử lý trước byte phản hồi đầu tiên**, hoặc **tải một response body lớn tới khi kết thúc**. Ba chỉ số thường được nhắc tới — **connection time**, **time to first byte (TTFB)** và **total/download time** — đo các đoạn khác nhau của một hành trình và không thể hoán đổi cho nhau.

Bài học này thuộc chương **Hành trình yêu cầu** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. Chủ đề **“Phân biệt thời gian kết nối, chờ byte đầu và tải hết nội dung”** được đặt trong bối cảnh toàn bộ HTTP: URL xác định origin, method và body ảnh hưởng upload/processing, headers/status ảnh hưởng cách nhận response, HTTP/1.1–HTTP/3 ảnh hưởng kết nối/stream, cache và redirect có thể thay đổi số exchange thực tế. Mục tiêu là biết **đang đo từ đâu đến đâu**, không nhầm phép đo của client với thời gian nghiệp vụ ở server.

Sau bài học, bạn có thể:

- Vẽ một **timeline** từ lúc client bắt đầu gọi URL đến lúc đã đọc/giải mã xong response.
- Phân biệt **DNS lookup**, **TCP/QUIC connect**, **TLS/ALPN**, **gửi request**, **TTFB**, **nhận hết response body**, **parse** và **deadline**.
- Diễn giải đúng các mốc `curl -w` như `time_namelookup`, `time_connect`, `time_appconnect`, `time_pretransfer`, `time_starttransfer` và `time_total`.
- Biết vì sao các giá trị trên chủ yếu là **thời điểm tích lũy**, không cộng lại để tính tổng latency.
- Hiểu tác động của **keep-alive, connection pooling, HTTP/2 multiplexing, HTTP/3 QUIC, proxy, cache, redirect và streaming** tới các số đo.
- Chẩn đoán **TTFB cao**, **download chậm**, **kết nối chậm** hoặc **response bị cắt**, rồi thực hành bằng `curl` và Java HTTP Client.

## 1. Mô hình đồng hồ của một HTTP request

Giả sử client gọi:

```text
GET https://api.example.com/v1/reports/monthly?month=11
Accept: application/json
```

Một request **cần tạo kết nối HTTPS/TCP mới** có thể đi qua các mốc sau:

```mermaid
flowchart TD
    A["t0: Bắt đầu lời gọi"] --> B["Tra DNS hoặc tìm kết quả đã cache"]
    B --> C["TCP handshake / chọn kết nối"]
    C --> D["TLS handshake + ALPN"]
    D --> E["HTTP client chuẩn bị và gửi request"]
    E --> F["Proxy / server nhận và xử lý"]
    F --> G["t_first: Byte phản hồi đầu tiên / response headers"]
    G --> H["Truyền response body qua mạng"]
    H --> I["t_end: Body kết thúc hợp lệ"]
    I --> J["Giải nén, decode, parse và trả kết quả ứng dụng"]
```

Trong thực tế, **một số pha chồng lấp**: server có thể bắt đầu xử lý khi client còn upload; HTTP/2/HTTP/3 có nhiều streams cùng dùng connection; client có thể tái sử dụng connection nên **không có DNS/TCP/TLS handshake mới** cho request hiện tại.

Có ít nhất **bốn đồng hồ** khác nhau nên phân biệt:

| Đồng hồ/mốc | Bắt đầu | Kết thúc | Trả lời câu hỏi |
| --- | --- | --- | --- |
| **Connection setup** | Khi cần thiết lập transport tới endpoint | TCP/QUIC connection sẵn sàng ở mức tương ứng | Mở đường truyền ban đầu mất bao lâu? |
| **Secure connection setup** | Khi bắt đầu kết nối bảo mật | TLS/QUIC handshake và xác thực đạt điều kiện cần thiết | Kết nối bảo mật mất bao lâu? |
| **TTFB** | Theo điểm bắt đầu mà công cụ quy định, thường lúc bắt đầu transfer | Byte đầu của response theo cách công cụ định nghĩa | Bao lâu mới thấy phản hồi bắt đầu? |
| **Total transfer time** | Lúc bắt đầu transfer | Khi transfer hoàn tất hoặc thất bại | Từ đầu tới kết thúc tải mất bao lâu? |
| **Application completion** | Lúc caller bắt đầu thao tác | Parse/validate và xử lý ứng dụng hoàn tất | Người dùng/hàm gọi chờ bao lâu để có kết quả sử dụng được? |

**TTFB thường bao gồm cả những pha xảy ra trước khi server xử lý request**, nên không được đồng nhất TTFB với “thời gian backend xử lý”. **Total time thường bao gồm TTFB và truyền body**, nên cũng không thể cộng total time với TTFB.

### 1.1. Một timeline số minh họa

Giả sử công cụ đo các mốc tính từ lúc bắt đầu transfer:

```text
t0                0 ms   bắt đầu
DNS xong         12 ms
TCP connected    45 ms
TLS xong         81 ms
pretransfer      85 ms
first response  290 ms
body complete   970 ms
```

Đây là **dữ liệu giả định**, không phải benchmark của một API thực.

| Giá trị tại mốc | Giá trị tích lũy | Khoảng thời gian suy ra trong ví dụ |
| --- | ---: | ---: |
| DNS hoàn tất | 12 ms | DNS khoảng **12 ms** |
| TCP connect hoàn tất | 45 ms | Từ DNS xong đến TCP connected: **33 ms** |
| TLS/secure connection xong | 81 ms | Từ TCP connected đến TLS xong: **36 ms** |
| Sẵn sàng bắt đầu transfer | 85 ms | Thao tác chuẩn bị bổ sung: **4 ms** |
| Byte phản hồi đầu | 290 ms | Từ pretransfer đến first byte: **205 ms** |
| Body tải hoàn tất | 970 ms | Từ first byte đến completion: **680 ms** |

**Không làm phép cộng sai:** `12 + 45 + 81 + 85 + 290 + 970` không phải độ trễ. Các mốc đã tính từ t0. Khoảng **205 ms** sau pretransfer **không phải chỉ thời gian server xử lý**: nó có thể chứa request upload, thời gian đi qua proxy, hàng đợi và độ trễ mạng trước response.

### 1.2. Kết thúc transfer khác kết thúc nghiệp vụ client

Một thư viện HTTP có thể trả response object **khi headers tới**, hoặc **sau khi toàn bộ body đã được đọc**, tùy BodyHandler. Khi client lấy file 500 MB, việc parser không cần xử lý JSON không có nghĩa transfer đã xong khi `200 OK` xuất hiện. Ngược lại, với một JSON body nhỏ, phần **giải nén, parse và validate** có thể tiếp tục sau lúc byte cuối đến và làm tăng latency ở tầng ứng dụng.

Do đó khi nói “request hoàn tất”, phải nêu rõ **hoàn tất ở API client, ở HTTP message framing, ở việc tải content, hay ở xử lý nghiệp vụ**.

## 2. Thời gian kết nối: DNS, TCP/QUIC và TLS là những mốc khác nhau

Kết nối thường bắt đầu bằng URL và chọn đích. Ví dụ:

```text
https://api.example.com:443/v1/reports
scheme = https
host   = api.example.com
port   = 443
path   = /v1/reports
```

Client tìm địa chỉ mạng phù hợp (có thể qua DNS cache/resolver), sau đó mở transport tới origin hoặc **proxy**. Với HTTPS trên TCP, client thường thực hiện TLS handshake trên TCP; với HTTP/3, TLS 1.3 được tích hợp vào **QUIC trên UDP**, không có TCP handshake.

### 2.1. DNS lookup không phải TCP connect

DNS lookup giúp tìm địa chỉ IP hoặc thông tin dịch vụ cần thiết. Nó có thể tốn thời gian vì cache miss, resolver chậm, retry DNS hoặc chọn các địa chỉ IPv4/IPv6. Nhưng một resolver cache hit có thể làm thời gian DNS rất nhỏ mà **chưa có kết nối mạng thực tế** tới server.

Một TCP connect thường cần bắt tay **SYN → SYN-ACK → ACK** với endpoint mạng; nó có thể chịu RTT, packet loss, firewall, NAT và lựa chọn địa chỉ. Khi địa chỉ DNS đã biết, TCP connect vẫn có thể chậm.

Với proxy, TCP connect tới **proxy** và proxy mở upstream connection riêng; thời gian client thấy không tự đại diện cho TCP connect ở tất cả upstream hops.

### 2.2. TLS handshake là bước riêng với TCP/TLS

```mermaid
sequenceDiagram
    participant C as HTTPS client
    participant S as HTTPS origin hoặc proxy
    C->>S: TCP SYN
    S-->>C: SYN-ACK
    C->>S: ACK
    Note over C,S: TCP connection đã sẵn sàng
    C->>S: TLS ClientHello + SNI + ALPN
    S-->>C: TLS handshake data / chứng chỉ
    C->>S: Hoàn tất TLS theo giao thức
    Note over C,S: Kênh HTTPS sẵn sàng
    C->>S: HTTP request
    S-->>C: HTTP response
```

Trên HTTPS/TCP, **TCP connect xong không đồng nghĩa đã có HTTPS connection đủ điều kiện**. Client còn cần TLS handshake, xác thực hostname/chứng chỉ và thống nhất giao thức ứng dụng như ALPN `http/1.1` hoặc `h2`.

TLS 1.3 session resumption có thể giảm chi phí khi tạo **kết nối TLS mới**; nó khác **connection reuse** vì reuse không cần tạo TLS connection mới. TLS 0-RTT và QUIC 0-RTT có các giới hạn và rủi ro replay; không được suy ứng dụng POST tùy ý có thể gửi sớm an toàn.

### 2.3. HTTP/3 không có TCP connect tương ứng

HTTP/3 chạy trên **QUIC/UDP**. Những công cụ đo `connect`/`appconnect` trên HTTP/3 có semantics riêng do library/curl định nghĩa; không diễn giải máy móc `time_connect` của h3 thành **thời gian TCP three-way handshake**. QUIC handshake, path validation, transport availability và TLS tích hợp vẫn có chi phí.

Nếu UDP/QUIC bị chặn, client có thể thất bại hoặc fallback tới HTTP/2/TCP khi chính sách/implementation cho phép; việc chuyển transport có thể thay đổi các mốc đo và tổng latency.

### 2.4. Connection reuse có thể loại bỏ pha kết nối mới

Trong một HTTP client có connection pool:

```text
Lần GET đầu:
DNS nếu cần → TCP/TLS handshake → HTTP request → response

Lần GET sau trên connection còn sống:
Lấy connection từ pool → HTTP request → response
```

HTTP/1.1 thường dùng persistent connection tuần tự; HTTP/2 dùng nhiều streams trên một TCP/TLS connection; HTTP/3 dùng nhiều QUIC streams trên QUIC connection.

Khi reuse, **mốc DNS/connect/TLS trong transfer mới có thể bằng 0 hoặc không phản ánh handshake mới**, tùy công cụ. Không kết luận kết nối đã “nhanh tới 0 ms về vật lý”; đúng hơn là **không cần thực hiện thao tác kết nối mới** cho request đó.

Connection pool còn có **thời gian chờ lấy connection hoặc stream slot**; một request có thể chậm trước khi gửi dù DNS/connect metric gần 0. HTTP/2/3 có flow control và giới hạn streams; một connection còn sống không bảo đảm request sẽ được cấp stream ngay.
## 3. TTFB: “chờ byte đầu” chính xác là đang chờ điều gì?

**TTFB (Time To First Byte)** thường đo khoảng thời gian từ điểm bắt đầu request/transfer của công cụ đến khi nhận được **byte đầu tiên của HTTP response** theo cách đo của công cụ. Đây **không phải** “thời gian từ lúc server gọi controller tới khi controller trả về”, cũng **không nhất thiết** là byte đầu tiên của response **body**.

Đối với HTTP/1.1, byte đầu tiên phản hồi có thể là phần đầu của status-line/headers, ví dụ:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 25

{"id":42,"state":"ready"}
```

Trong HTTP/2/3, response status/headers được biểu diễn bằng binary frames; công cụ HTTP mức cao có thể công bố TTFB theo **mốc response headers đến**, thay vì hiển thị một byte raw trên wire. Cách tính cụ thể của browser, `curl`, APM và thư viện mạng không hoàn toàn giống nhau.

### 3.1. TTFB có thể chứa nhiều thành phần

```mermaid
flowchart LR
    A["Bắt đầu transfer"] --> B["DNS / connect / TLS nếu cần"]
    B --> C["Gửi request headers / body"]
    C --> D["Proxy: routing, queue, cache hoặc upstream"]
    D --> E["Server: handler, DB, dependency"]
    E --> F["Response headers đi qua mạng"]
    F --> G["Client thấy byte/header đầu tiên"]
```

Chẳng hạn một POST upload file 100 MB có thể có TTFB lớn dù server xử lý nghiệp vụ nhanh, vì client còn **truyền body** hoặc proxy còn buffer upload trước khi server trả final response. Ngược lại, server có thể trả `401`/`413` sớm khi chưa đọc toàn bộ request body, khiến TTFB nhỏ dù request upload chưa hoàn tất.

TTFB thường chịu ảnh hưởng của:

- **Connection acquisition/setup:** chờ pool, DNS, TCP/QUIC, TLS.
- **Request upload:** tốc độ gửi body, `Expect: 100-continue`, proxy buffering, flow control.
- **Network RTT:** request đi tới server và response headers quay về.
- **Server-side queue:** chờ worker threads, event loop, DB pool hoặc rate limiting.
- **Nghiệp vụ:** auth, router, DB query, downstream API, template rendering.
- **Proxy/CDN:** cache HIT, TLS edge, upstream retries và connection pool riêng.
- **Client scheduling:** hàng đợi browser, service worker hoặc giới hạn concurrency.

Vì vậy phát biểu **“TTFB cao ⇒ database chậm”** là suy luận không đủ bằng chứng. Cần thêm log server, trace spans, upload metrics, proxy latency và connection reuse để xác định pha chậm.

### 3.2. TTFB có bắt đầu khi request tới server không?

Không, **trừ khi chính phép đo được định nghĩa ở server**. Ví dụ:

| Phép đo | Điểm bắt đầu | Kết luận hợp lệ |
| --- | --- | --- |
| Client TTFB | Khi client bắt đầu transfer theo công cụ | Bao gồm cả các pha trước khi server thấy request |
| Edge upstream header latency | Khi edge bắt đầu forward upstream theo định nghĩa proxy | Nói về một hop upstream, không phải toàn bộ client TTFB |
| Server handler latency | Khi framework vào handler cho đến lúc hoàn tất hoặc bắt đầu response | Không nhất thiết có DNS/connect/client download |
| Database query duration | Lúc query bắt đầu đến lúc DB trả kết quả | Chỉ là một đoạn của server-side work |
| Browser “Waiting (TTFB)” | Theo mô hình Network Timing của browser | Cần kiểm tra xem đã loại connection/request upload khỏi phân đoạn hiển thị chưa |

Hai phép đo tên gần giống nhau **không được so sánh trực tiếp** nếu mốc bắt đầu/kết thúc khác nhau. Khi báo cáo performance, phải chú thích **điểm quan sát, HTTP version, proxy/cache và cách đo**.

### 3.3. Informational response: 1xx đến trước final response

Một server có thể gửi **1xx informational response** trước status cuối:

- `100 Continue`: dùng trong trao đổi `Expect: 100-continue` của request có content.
- `103 Early Hints`: cung cấp gợi ý sớm về tài nguyên có thể cần tải.
- `101 Switching Protocols`: chuyển giao thức trong ngữ cảnh HTTP/1.1 thích hợp.

Ví dụ:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: GET /page
    S-->>C: 103 Early Hints
    Note left of C: Thông tin sớm, chưa có final response
    S-->>C: 200 OK + response headers
    S-->>C: Response body...
    S-->>C: End of response
```

Một công cụ đo raw **first response byte** có thể nhìn thấy byte của thông điệp thông tin trước final response; một HTTP client mức cao có thể chỉ công bố mốc **final response headers**. Khi có `1xx`, đọc tài liệu cách công cụ xử lý response chain trước khi coi TTFB là “server đã trả 200”. **`100` hoặc `103` không có nghĩa request thành công và cũng chưa kết thúc exchange.**

### 3.4. Đã có TTFB không có nghĩa đã đọc được body

Có thể quan sát:

```text
t = 250 ms    Client nhận final response headers 200
t = 260 ms    Client nhận 1 KB đầu
t = 5.500 ms  Client nhận phần body cuối
```

TTFB khoảng 250 ms, nhưng thời gian từ lúc bắt đầu đến body hoàn tất là 5,5 giây. Một UI hiển thị số liệu TTFB tốt nhưng người dùng vẫn chờ file tải lâu là điều bình thường. **Đừng tối ưu TTFB rồi bỏ qua throughput/body completion.**

## 4. Thời gian tải hết nội dung: response kết thúc khi nào?

**Total transfer time** là thời gian từ mốc bắt đầu tới lúc transfer hoàn thành/thất bại theo công cụ. Với một response có body hữu hạn, đoạn **content transfer sau first byte** là phần có thể bao gồm server streaming, network transmission, flow control và tốc độ client tiêu thụ.

Nên tách ba khái niệm:

- **Time to first response byte/header:** lúc client lần đầu nhận được tín hiệu phản hồi.
- **Time to last response byte / end-of-message:** lúc body đã kết thúc đúng theo HTTP framing.
- **Time to usable application result:** lúc client giải nén, parse, kiểm tra schema/checksum và chuyển dữ liệu cho caller xong.

### 4.1. Điểm kết thúc body khác theo HTTP version

| Kiểu response | Cách xác định content đã hoàn tất |
| --- | --- |
| **HTTP/1.1 `Content-Length: N`** | Đọc đủ N byte content theo message framing |
| **HTTP/1.1 `Transfer-Encoding: chunked`** | Nhận terminating chunk, trailers nếu có và ranh giới kết thúc hợp lệ |
| **HTTP/1.1 close-delimited** | Connection close là ranh giới theo quy tắc áp dụng; khó phân biệt đóng hợp lệ với lỗi giữa chừng |
| **HTTP/2** | Nhận `END_STREAM` trên stream tương ứng, không có protocol error; kiểm tra `Content-Length` nếu khai báo |
| **HTTP/3** | Nhận FIN phía response của QUIC request stream, không có reset/protocol error |
| **`HEAD`, `1xx`, `204`, `304`** | Theo ngữ nghĩa HTTP không có message content phải chờ đọc |

Với HTTP/1.1, **một TCP packet không nhất thiết chứa một response**; server có thể chia response thành nhiều TCP segments. Với HTTP/2/3, DATA frames cũng không phải các record nghiệp vụ cố định. Client phải dựa vào **HTTP framing và stream termination**, không dựa vào số lần `read()` hoặc `recv()`.

### 4.2. Chậm tải body do những nguyên nhân nào?

| Nguyên nhân | Dấu hiệu | Cách điều tra |
| --- | --- | --- |
| Body lớn | TTFB vừa phải, total lớn, `size_download` cao | Kích thước content, pagination, streaming, Range |
| Băng thông thấp/packet loss | Đọc dữ liệu đều nhưng chậm hoặc dao động | Throughput, retransmissions, RTT và đường mạng |
| Server sinh content dần | TTFB thấp nhưng body ra từng đoạn chậm | Log thời điểm ghi/flush, DB cursor, backend streaming |
| Client đọc chậm | Server chờ socket/flow control; download kéo dài | Backpressure, file I/O client, consumer speed |
| Proxy buffering | Headers/body có thể bị giữ lại tại intermediary | Proxy buffering policy, upstream/downstream timings |
| Nén/giải nén | Byte truyền ít nhưng CPU hoặc parse kéo dài | `Content-Encoding`, CPU và kích thước sau giải nén |
| Throttling/rate limiting | Tốc độ dữ liệu bị giới hạn có chủ đích | Policy, headers, proxy metrics |
| HTTP/2 TCP loss | Nhiều streams có thể cùng bị chậm | TCP retransmission/HOL và connection telemetry |
| HTTP/3 QUIC congestion | QUIC streams chia sẻ băng thông/congestion | QUIC stats, path quality, flow control |

**`Content-Length` là kích thước byte content**, không phải thời gian hoặc tốc độ truyền. Với `Content-Encoding: gzip`, `Content-Length` nếu có thường đếm **byte representation đã nén** được truyền; dữ liệu sau giải nén có thể lớn hơn. Đừng lấy số ký tự JSON của client để so trực tiếp với `Content-Length` trên wire.

### 4.3. Khi body không hữu hạn: SSE và streaming liên tục

Một `text/event-stream` (Server-Sent Events) có thể được chủ đích giữ mở để gửi events theo thời gian. Với loại kết nối này:

```text
t0:      response headers tới
t1:      event #1
t2:      event #2
t3:      heartbeat
t4:      event #3
...      tiếp tục cho tới khi hủy/đóng
```

**Không có “total time đến hết body” hữu hạn** trong khi stream còn chạy đúng thiết kế. Thay vì đặt mục tiêu tải hết, cần đo **thời gian nhận event đầu, khoảng cách giữa events, độ trễ event, reconnects và số byte/giây**. Khi người gọi hủy SSE, đó có thể là thao tác bình thường, không phải transfer “tải xong file”.

Một API dùng NDJSON cũng có thể phát từng record; ranh giới record được định nghĩa bởi **định dạng ứng dụng**, không phải TCP segment, chunked chunk hoặc HTTP/2 DATA frame.

### 4.4. Status `200` trước, body hỏng sau

Giả sử:

```text
HTTP/1.1 200 OK
Content-Length: 1000000

Client nhận 400000 byte đầu
→ TCP connection bị reset
```

TTFB có thể rất tốt vì headers đến nhanh. Tuy nhiên response **chưa hoàn chỉnh**: 400.000 byte trên 1.000.000 byte. Nếu ứng dụng chỉ ghi nhận status `200` thì sẽ báo thành công sai.

Các lỗi tương tự:

- HTTP/1.1 chunked stream mất terminating chunk.
- HTTP/2 stream bị `RST_STREAM` trước `END_STREAM`.
- HTTP/3 QUIC stream bị reset trước FIN.
- Content-Length không khớp tổng byte đã nhận.
- Response tải đủ nhưng gzip bị lỗi giải nén hoặc JSON không parse được.

**Lỗi giữa chừng có thể xảy ra sau khi server/proxy đã gửi final status**. Khi headers đã truyền, intermediary không phải lúc nào cũng có thể đổi thành `502`/`504`; có thể chỉ đóng/reset stream. Vì vậy phải theo dõi **HTTP status lẫn kết quả đọc body/exit code/exception**.

### 4.5. Cách tính thời gian pha tải body

Nếu công cụ xác định:

- `T_first = 0,290 s`: first response byte,
- `T_total = 0,970 s`: hoàn tất transfer,

thì một ước lượng đoạn sau first byte là:

```text
Body/response transfer phase ≈ T_total − T_first
                             = 0,970 − 0,290
                             = 0,680 giây
```

Đây **không phải tuyệt đối “thời gian chỉ truyền byte content trên Internet”**: nó có thể bao gồm thời gian server chờ/sinh chunk sau, truyền trailers, xử lý cuối của công cụ và proxy buffering. Với 1xx, redirect hoặc streaming đặc biệt, cần xem cách công cụ xác định first/total.
## 5. Các timeout không phải cùng một chiếc đồng hồ

Khi request thất bại vì timeout, thông báo **“request timed out”** chưa cho biết đã hết hạn ở giai đoạn nào. Cần xác định **ai đặt giới hạn và tính từ mốc nào**.

| Timeout/deadline | Đang chờ điều gì? | Có thể xảy ra trước khi có HTTP status? |
| --- | --- | --- |
| **DNS resolution timeout** | Resolver trả địa chỉ/thông tin cần thiết | Có |
| **Pool/connection acquisition timeout** | Lấy connection hoặc stream slot từ client pool | Có |
| **Connect timeout** | Thiết lập TCP/QUIC transport connection theo định nghĩa thư viện | Có |
| **TLS/handshake timeout** | Hoàn tất thiết lập bảo mật/protocol negotiation | Có |
| **Write/upload timeout** | Gửi request headers/content đủ đúng hạn | Có |
| **Response headers/first-byte timeout** | Nhận phản hồi đầu tiên hoặc final headers theo API | Có |
| **Read/idle timeout** | Nhận tiếp bytes khi đọc response stream | Có thể xảy ra **sau** khi status `200` đã đến |
| **Overall/request timeout** | Toàn bộ lời gọi trong ngân sách thời gian | Có thể ở mọi giai đoạn |
| **Application processing deadline** | Parse/validate/chuyển kết quả cho caller | Có thể sau khi HTTP body đã hoàn tất |

Tên gọi và cách tính **không thống nhất giữa các HTTP clients**: có thư viện chỉ có connect và request timeout; có hệ thống phân biệt first byte, header read, idle read và total transfer. Cần xem tài liệu chính xác của client đang dùng thay vì tự suy tất cả cùng nghĩa.

### 5.1. Read/idle timeout khác overall deadline

Một **idle read timeout** có thể được đặt lại mỗi lần nhận được thêm dữ liệu. Nếu server cứ gửi mỗi 4 giây một byte và idle limit là 5 giây, stream có thể kéo dài rất lâu mà không vi phạm idle timeout, trong khi người dùng đã chờ quá mức.

**Overall deadline** thường giới hạn tổng thời gian từ đầu request đến một sự kiện hoàn tất do client định nghĩa, nhưng với streaming API sự kiện “hoàn tất” có thể là **headers đã tới và InputStream được trả về**, không phải caller đã tiêu thụ hết body. Vì vậy đối với body stream, cần có **deadline và cancellation** bao trùm cả vòng đọc nếu yêu cầu nghiệp vụ cần giới hạn tổng thời gian.

### 5.2. Timeout ở proxy khác timeout của client

Ví dụ các mốc giả định:

```text
Client deadline           10 s
CDN → gateway timeout      8 s
Gateway → app timeout      5 s
App → DB timeout           3 s
```

Nếu gateway không nhận upstream response kịp và còn khả năng tạo response, nó có thể trả `504 Gateway Timeout` hoặc mã phù hợp với policy. Nhưng nếu **client hết deadline trước khi nhận HTTP response**, client chỉ có lỗi timeout ở phía nó — **không có `HTTP 504` để đọc**.

Nếu server đã gửi `200 OK` và một phần body trước khi proxy/upstream lỗi, intermediary **không dễ thay status thành `504`**; phía client có thể chỉ thấy body bị cắt hoặc stream reset. Nên kết hợp status, byte count, completion event và log từng hop.

### 5.3. Timeout không chứng minh server chưa xử lý nghiệp vụ

Client POST tạo đơn, server commit transaction, rồi response mất trên đường về. Client bị read timeout và không biết đơn đã tạo hay chưa.

**Không tự động retry POST chỉ vì không nhận response.** Cần idempotency key **được server thực thi theo hợp đồng**, request/transaction ID hoặc API tra trạng thái. Nguyên tắc này đúng dù request dùng connection mới hay tái sử dụng và dù HTTP/1.1, HTTP/2 hay HTTP/3.

Các GET/HEAD thường thuận tiện hơn cho retry theo ngữ nghĩa idempotent, nhưng vẫn phải tôn trọng rate limits, deadline và backoff. Những request tạo thay đổi trạng thái cần chính sách chặt chẽ hơn.

## 6. Cache, redirect và proxy có thể làm số đo lệch trực giác

### 6.1. Cache HIT: TTFB nhỏ không đồng nghĩa origin rất nhanh

```mermaid
sequenceDiagram
    participant C as Client
    participant E as CDN edge cache
    participant O as Origin API
    C->>E: GET /v1/catalog
    E->>E: Cache HIT
    E-->>C: 200 OK + cached representation
    Note over E,O: Không phát sinh origin request mới
```

Client có thể thấy TTFB 20–40 ms vì edge gần vị trí mạng của nó, trong khi origin **không thực thi handler** lần này. Nếu cached entry đã stale, edge có thể revalidate:

```text
Client → CDN: GET /v1/catalog
CDN → Origin: GET /v1/catalog + If-None-Match: "v7"
Origin → CDN: 304 Not Modified
CDN → Client: 200 OK + cached body
```

Client thấy `200` và body đầy đủ, origin trả `304`. Đây là một khác biệt hợp lệ giữa các hops. Khi đánh giá TTFB của **backend**, cần phân biệt cache HIT, MISS, REVALIDATED và có hay không một request upstream.

### 6.2. Redirect: một hành động người dùng có thể tạo nhiều HTTP exchanges

Ví dụ browser/curl được cấu hình theo redirect:

```text
GET http://example.com/page
→ 301/308 Location: https://example.com/page
→ GET https://example.com/page
→ 200 OK + HTML
```

Trong quá trình đó, client có thể cần **một kết nối mới** vì đổi scheme/port, và công cụ báo tổng thời gian **của cả chuỗi redirect** theo cách riêng. `curl -L` có thể đi qua nhiều status và nhiều endpoints, nên không được dùng một giá trị cuối để kết luận một request duy nhất mất bao lâu.

Khi benchmark API, nên so sánh:

- **Không follow redirect:** thời gian và status của exchange đầu.
- **Follow redirect:** thời gian cả hành trình và số hops; xem `url_effective`, `num_redirects`.
- **URL đích cuối trực tiếp:** thời gian tải response cuối mà không tính điều hướng trước đó.

**Không dùng `-L` tùy tiện cho POST/PATCH** khi chưa hiểu phương thức được giữ/chuyển qua `301`/`302`/`303`/`307`/`308` và chính sách truyền credentials.

### 6.3. Forward/reverse proxy: thời gian kết nối chỉ ở góc nhìn client

Một request có thể đi qua:

```text
Client → HTTPS/h3 → CDN
       → HTTPS/h2 → Gateway
       → HTTP/1.1 → Application
       → DB query
```

Client đo DNS/connect tới **CDN** hoặc tới **forward proxy** đã cấu hình, không tự biết edge–gateway và gateway–app mở connection lúc nào. TTFB phía client có thể bao gồm:

- Queue/load balancing tại edge.
- Chờ connection pool phía edge–gateway.
- Gateway chọn/retry upstream.
- Application xử lý và trả response headers.
- Thời gian headers đi qua các hops về client.

**Một HTTP response dùng h3 ở client không chứng minh app dùng h3**. Mỗi hop có transport, TLS, framing, connection reuse và timeout riêng.

### 6.4. Content negotiation làm đổi kích thước và thời gian tải

Request headers như `Accept`, `Accept-Language` và `Accept-Encoding` có thể làm server chọn response representation khác:

```http
Accept: application/json
Accept-Language: vi
Accept-Encoding: gzip, br
```

Một response dùng `Content-Encoding: gzip` có thể truyền **ít bytes hơn** bản không nén, làm giảm network download time; đổi lại, server/client tốn CPU nén/giải nén. `Vary` có thể ảnh hưởng cache key và xác suất cache HIT.

**HTTP/2 HPACK và HTTP/3 QPACK nén header block**, không giống `Content-Encoding` nén representation. Khi so hai phép đo, giữ tương đương **URL, method, request headers, representation, cache policy và HTTP version** trước khi kết luận transport nhanh/chậm hơn.

### 6.5. Browser có thể không gửi request mới ra mạng

Một browser có thể phục vụ tài nguyên từ memory/disk cache hoặc service worker. Khi đó các biểu đồ timing có thể chỉ phản ánh xử lý nội bộ, không có DNS/connect hay response từ origin cho lần truy cập đó. Cần kiểm tra cột **Size/Transferred**, **Service Worker**, cache flags và chính sách DevTools, không dùng mỗi TTFB làm bằng chứng origin có phản hồi nhanh.

## 7. Cách đọc và dùng các mốc `curl -w`

Với một transfer thông thường, `curl --write-out` (viết tắt `-w`) hỗ trợ báo các giá trị thời gian. Các tên dưới đây là các trường thường gặp ở curl, nhưng **phiên bản/build và transport** có thể ảnh hưởng chi tiết đo.

| Biến `curl -w` | Ý nghĩa phổ biến |
| --- | --- |
| `%{time_namelookup}` | Tính từ đầu transfer đến lúc phân giải tên được hoàn thành theo curl. |
| `%{time_connect}` | Tính từ đầu đến lúc kết nối transport được thiết lập tới remote host **hoặc proxy**. |
| `%{time_appconnect}` | Tính từ đầu đến khi TLS/SSL/SSH/application handshake tương ứng hoàn tất, nếu có; không phải lúc nào cũng khác 0. |
| `%{time_pretransfer}` | Tính từ đầu đến khi curl ở trạng thái sẵn sàng bắt đầu transfer theo định nghĩa công cụ. |
| `%{time_starttransfer}` | Tính từ đầu đến khi nhận byte response đầu theo cách curl định nghĩa. Thường được dùng làm TTFB. |
| `%{time_total}` | Tổng thời gian transfer/operation theo curl đến lúc kết thúc. |
| `%{size_download}` | Kích thước download theo định nghĩa curl, không tự tương đương dữ liệu đã giải nén/parse. |
| `%{num_connects}` | Số kết nối mới được tạo trong transfer theo curl. |
| `%{http_version}` | Phiên bản HTTP được curl báo cho transfer. |
| `%{http_code}` | HTTP status cuối được công cụ ghi nhận; phải xem thêm exit code để biết transfer hoàn tất hay lỗi. |

**Quan trọng nhất:** các mốc thời gian `time_namelookup`, `time_connect`, `time_appconnect`, `time_pretransfer`, `time_starttransfer`, `time_total` chủ yếu là **mốc tích lũy từ đầu**, không phải sáu durations độc lập.

### 7.1. Bảng phép trừ cần dùng

Với một exchange đơn giản, cần hiểu đúng mốc bắt đầu/kết thúc trước khi tính:

| Đoạn cần ước lượng | Phép tính minh họa | Giới hạn |
| --- | --- | --- |
| Sau DNS đến khi connected | `time_connect − time_namelookup` | Chỉ có ý nghĩa khi mốc cùng transfer và có các pha đó. |
| Sau connect đến khi handshake bảo mật hoàn tất | `time_appconnect − time_connect` | Chỉ khi có handshake tương ứng; với HTTP/3/proxy cần xem định nghĩa. |
| Sau pretransfer đến first byte | `time_starttransfer − time_pretransfer` | Chứa upload, network, proxy và server; **không chỉ backend**. |
| Từ first byte tới total | `time_total − time_starttransfer` | Ước lượng phần response còn lại; có thể gồm các hoạt động khác. |
| Tổng transfer | `time_total` | Không cộng thêm connect hay TTFB. |

Các phép trừ **không áp dụng máy móc** khi có redirect nhiều bước, connection reuse làm pha không diễn ra, streaming liên tục hoặc công cụ phân bổ thời gian khác. Khi một giá trị là 0 hoặc vắng, nên đọc verbose log và tài liệu version đang dùng.
## 8. Thực hành `curl`: đo ba giai đoạn trên một request thật

`example.com` là domain dành cho tài liệu và có thể được dùng để quan sát một GET công khai. Các số đo sẽ khác nhau theo mạng, hệ điều hành, máy chủ, proxy, cache và thời điểm; ví dụ ở đây **không khẳng định con số benchmark cố định**.

### 8.1. Linux/macOS: in các mốc tích lũy

```bash
curl -sS -o /dev/null \
  -w 'status=%{http_code} http=%{http_version} dns=%{time_namelookup} connect=%{time_connect} tls=%{time_appconnect} pretransfer=%{time_pretransfer} ttfb=%{time_starttransfer} total=%{time_total} bytes=%{size_download} new_conn=%{num_connects}\n' \
  https://example.com/
```

Để nhìn rõ quá trình chọn proxy, DNS, TCP/TLS, ALPN và request/response headers:

```bash
curl -v -o /dev/null https://example.com/
```

Nếu output giống giả định:

```text
status=200 http=2 dns=0.012 connect=0.045 tls=0.081 pretransfer=0.085 ttfb=0.290 total=0.970 bytes=200000 new_conn=1
```

có thể phân tích theo **giây**:

- Khoảng đến connect sau DNS: `0.045 − 0.012 = 0.033 s`.
- Khoảng connect → hoàn tất TLS: `0.081 − 0.045 = 0.036 s`.
- Sau pretransfer đến TTFB: `0.290 − 0.085 = 0.205 s`.
- Sau first byte đến transfer complete: `0.970 − 0.290 = 0.680 s`.
- Toàn bộ: **`time_total = 0.970 s`**.

Đây chỉ là cách đọc **một transfer điển hình**. Không suy server đã xử lý đúng `0.205 s` vì trong đoạn đó còn có upload/network/proxy. Nếu server gửi response sớm/streaming, hoặc có nhiều redirect/1xx, cần xem chi tiết phép đo.

### 8.2. Windows PowerShell

Dùng `curl.exe` để tránh nhầm alias `curl` trong một số phiên bản PowerShell:

```powershell
curl.exe -sS -o NUL -w 'status=%{http_code} http=%{http_version} dns=%{time_namelookup} connect=%{time_connect} tls=%{time_appconnect} pretransfer=%{time_pretransfer} ttfb=%{time_starttransfer} total=%{time_total} bytes=%{size_download} new_conn=%{num_connects}\n' https://example.com/

curl.exe -v -o NUL https://example.com/
```

Nếu `curl.exe` không có sẵn, hoặc bản build quá cũ không hỗ trợ một biến, kiểm tra `curl.exe --version`. Không sửa lệnh để ghi request body hay token ra màn hình khi làm việc với API thật.

### 8.3. Phân biệt connect time và TTFB nhờ connection reuse

Hai lần gọi `curl` bằng **hai processes riêng biệt** thường có pools khác nhau. Để quan sát khả năng reuse, cho **một process** xử lý nhiều URL:

```bash
curl -v --http1.1 -o /dev/null \
  https://example.com/ \
  https://example.com/
```

Một số bản curl ghi các thông điệp kiểu `Re-using existing connection` hoặc `Connection #... left intact`. Nếu server đóng connection, có redirect, proxy policy hoặc không thể tái sử dụng, lần sau vẫn có thể mở connection mới.

Với HTTP/2:

```bash
curl -v --http2 -o /dev/null \
  https://example.com/ \
  https://example.com/
```

`--http2` cần một curl build có hỗ trợ HTTP/2 và server tương thích; HTTPS vẫn có thể chọn HTTP/1.1 nếu không thương lượng được h2. Hai transfers tuần tự trên cùng connection minh họa **reuse**, không tự chứng minh **multiplexing đồng thời**. Muốn quan sát multiplexing cần nhiều request concurrent/streams trên một client hỗ trợ.

Với HTTP/3, curl phải có tính năng HTTP3 và server hỗ trợ; `--http3` cũng có thể fallback tùy bản build/behavior. **Không diễn giải kết quả `time_connect` của QUIC thành TCP handshake.**

### 8.4. Kiểm tra hiệu ứng redirect

```bash
# Không tự follow redirect
curl -sS -o /dev/null \
  -w 'status=%{http_code} total=%{time_total} redirects=%{num_redirects}\n' \
  http://example.com/

# Cho phép follow redirect, xem URL cuối và số lần chuyển hướng
curl -sS -L --max-redirs 5 -o /dev/null \
  -w 'status=%{http_code} final=%{url_effective} redirects=%{num_redirects} total=%{time_total}\n' \
  http://example.com/
```

Nếu không có redirect thì kết quả không phản ánh sự khác biệt. Nếu có, second command đo **một operation bao gồm redirect chain**; đừng xem total đó là chỉ thời gian của response cuối. Chỉ dùng `-L` với các method thay đổi trạng thái khi đã hiểu redirect policy và credentials.

### 8.5. Phân biệt HTTP status và transfer success

Một HTTP response `404`/`503` vẫn là response hợp lệ ở tầng HTTP và có thể đến với exit code công cụ không giống một lỗi TCP. Ngược lại, `200` có thể xuất hiện trong headers nhưng body bị cắt; curl có thể báo **transfer error** và exit code khác 0. Do đó cần ghi nhận **status, stderr, exit code và số byte/điểm kết thúc**, không chỉ `http_code`.

Khi chia sẻ `curl -v`, loại bỏ `Authorization`, `Cookie`, API keys, proxy credentials và query chứa dữ liệu cá nhân.

## 9. Lab Java: tách “chờ headers” và “chờ hết body” tại localhost

Để quan sát sự khác nhau mà không phụ thuộc Internet, có thể chạy một **HTTP server demo** trên `127.0.0.1:8080`. Hai endpoints trả **cùng 11 byte** `hello world` nhưng cố tình chậm ở các pha khác nhau:

- `/slow-headers`: chờ khoảng 900 ms **trước khi gửi response headers**.
- `/slow-body`: gửi headers và năm byte đầu sớm, rồi chờ khoảng 900 ms **trước sáu byte còn lại**.

Đây là mô phỏng cho học tập, **không phải một benchmark server production**. Vì cùng kết nối loopback, DNS/TCP/TLS gần như không phải nhân tố chính (demo dùng HTTP, không có TLS).

### 9.1. Server dùng JDK `HttpServer`

Tạo file `TimingLabServer.java` trong thư mục thực hành riêng của người học:

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.Executors;

public class TimingLabServer {
    public static void main(String[] args) throws Exception {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 8080), 0);

        server.createContext("/slow-headers",
                exchange -> handle(exchange, true));
        server.createContext("/slow-body",
                exchange -> handle(exchange, false));

        server.setExecutor(Executors.newCachedThreadPool());
        server.start();
        System.out.println("Lab server: http://127.0.0.1:8080");
    }

    private static void handle(
            HttpExchange exchange, boolean delayHeaders) throws IOException {
        try {
            if (!"GET".equals(exchange.getRequestMethod())) {
                exchange.getResponseHeaders().set("Allow", "GET");
                exchange.sendResponseHeaders(405, -1);
                return;
            }

            if (delayHeaders) {
                sleepMillis(900);
            }

            byte[] first = "hello".getBytes(StandardCharsets.UTF_8);
            byte[] last = " world".getBytes(StandardCharsets.UTF_8);

            exchange.getResponseHeaders().set(
                    "Content-Type", "text/plain; charset=utf-8");
            exchange.getResponseHeaders().set(
                    "Cache-Control", "no-store");
            exchange.sendResponseHeaders(200, first.length + last.length);

            try (OutputStream out = exchange.getResponseBody()) {
                out.write(first);
                out.flush();

                if (!delayHeaders) {
                    sleepMillis(900);
                }

                out.write(last);
            }
        } finally {
            exchange.close();
        }
    }

    private static void sleepMillis(long millis) {
        try {
            Thread.sleep(millis);
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
        }
    }
}
```

**Điểm cần chú ý:**

- `first.length + last.length = 5 + 6 = 11 byte`; `Content-Length` phải khớp dữ liệu thực được gửi. Dùng độ dài **byte array**, không dùng số code units tùy ý.
- `sendResponseHeaders` được gọi trễ ở `slow-headers` nên **TTFB tăng**.
- `slow-body` gọi `sendResponseHeaders` sớm, ghi/flush `hello`, rồi tạm ngừng trước khi ghi ` world` nên **đoạn body transfer kéo dài**.
- `flush()` yêu cầu đẩy byte qua những buffer liên quan, nhưng thời điểm nhìn thấy chính xác còn phụ thuộc HTTP server implementation, OS và client.
- `HttpServer` trong demo là server HTTP/1.1 đơn giản trên loopback; chưa có HTTPS, proxy hay HTTP/2/3.

Chạy với JDK phù hợp:

```bash
javac TimingLabServer.java
java TimingLabServer
```

Mở một terminal khác để đo.

### 9.2. Đo hai endpoints bằng curl

**Linux/macOS:**

```bash
curl -sS -o /dev/null \
  -w 'endpoint=slow-headers ttfb=%{time_starttransfer} total=%{time_total}\n' \
  http://127.0.0.1:8080/slow-headers

curl -sS -o /dev/null \
  -w 'endpoint=slow-body ttfb=%{time_starttransfer} total=%{time_total}\n' \
  http://127.0.0.1:8080/slow-body
```

**Windows PowerShell:**

```powershell
curl.exe -sS -o NUL -w 'slow-headers ttfb=%{time_starttransfer} total=%{time_total}\n' http://127.0.0.1:8080/slow-headers

curl.exe -sS -o NUL -w 'slow-body ttfb=%{time_starttransfer} total=%{time_total}\n' http://127.0.0.1:8080/slow-body
```

Kỳ vọng **định tính**, không hứa số mili giây chính xác:

| Endpoint | TTFB | `total - TTFB` | Giải thích |
| --- | --- | --- | --- |
| `/slow-headers` | Cao, khoảng thời gian chờ 900 ms trước headers | Nhỏ hơn tương đối | Server trì hoãn bắt đầu response |
| `/slow-body` | Nhỏ hơn tương đối | Cao, do chờ 900 ms giữa hai phần body | Server gửi headers sớm nhưng body kết thúc muộn |

Nếu không có server local, bạn sẽ gặp **connection refused**, không có HTTP status: đó là một lỗi transport, không phải `404`. Nếu port 8080 bị chiếm, đổi port trong server và lệnh thử tương ứng. Khi đo, chạy nhiều lần và không lấy một lần đo để kết luận hiệu năng mạng hoặc Java.
## 10. Java HttpClient: thời điểm có headers khác thời điểm đọc hết body

Từ Java 11, `java.net.http.HttpClient` hỗ trợ HTTP/1.1 và HTTP/2 theo điều kiện server/ALPN. Cách lựa chọn **`BodyHandler`** quyết định khi nào `send()` trả kết quả cho caller.

| Body handler | Thời điểm quan trọng | Phù hợp |
| --- | --- | --- |
| `BodyHandlers.ofString()` | `send()` thường chỉ hoàn tất sau khi đã nhận và chuyển body thành String hoặc lỗi. | JSON/text vừa và nhỏ |
| `BodyHandlers.ofByteArray()` | `send()` nhận toàn bộ body vào byte array trước khi hoàn tất. | Body nhỏ/vừa, dữ liệu nhị phân |
| `BodyHandlers.ofFile(...)` | Ghi dữ liệu tới file theo lifecycle handler, tránh giữ toàn bộ trong RAM. | Tải file |
| `BodyHandlers.ofInputStream()` | Có thể trả `HttpResponse<InputStream>` **khi headers đã tới**, còn caller phải đọc body tiếp. | Streaming, phân biệt TTFB và body completion |
| `BodyHandlers.discarding()` | Tiêu thụ và bỏ body theo API; không phải bỏ quên một InputStream đang mở. | Response không cần lưu body |

Một sai lầm phổ biến là đo `client.send(...)` với `ofInputStream()` rồi báo “download xong trong 30 ms”. **30 ms có thể mới là thời gian tới response headers**, còn stream body vẫn chưa được đọc.

### 10.1. Đo thời điểm headers, byte body đầu và EOF

Đoạn Java sau có thể gọi endpoint local `/slow-headers` hoặc `/slow-body` trong lab trên. Đặt vào file `TimingLabClient.java`:

```java
import java.io.InputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class TimingLabClient {
    public static void main(String[] args) throws Exception {
        String endpoint = args.length > 0
                ? args[0]
                : "http://127.0.0.1:8080/slow-body";

        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(3))
                .version(HttpClient.Version.HTTP_1_1)
                .build();

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create(endpoint))
                .timeout(Duration.ofSeconds(10))
                .GET()
                .build();

        long start = System.nanoTime();

        HttpResponse<InputStream> response = client.send(
                request, HttpResponse.BodyHandlers.ofInputStream());
        long headersAt = System.nanoTime();

        long firstBodyAt;
        long endAt;
        long bytesRead = 0;

        try (InputStream input = response.body()) {
            int first = input.read(); // Có thể chặn tới khi byte body đầu tới
            firstBodyAt = System.nanoTime();
            if (first != -1) {
                bytesRead++;
            }

            byte[] buffer = new byte[8192];
            int n;
            while ((n = input.read(buffer)) != -1) {
                bytesRead += n;
            }
            endAt = System.nanoTime();
        }

        System.out.println("Status: " + response.statusCode());
        System.out.println("HTTP version: " + response.version());
        System.out.println("Body bytes: " + bytesRead);
        System.out.println("Headers ms: " + ms(start, headersAt));
        System.out.println("First body ms: " + ms(start, firstBodyAt));
        System.out.println("Read-complete ms: " + ms(start, endAt));
        System.out.println("After-first-body ms: " +
                ms(firstBodyAt, endAt));
    }

    private static long ms(long begin, long end) {
        return (end - begin) / 1_000_000;
    }
}
```

Chạy từ một terminal khác khi lab server đang hoạt động:

```bash
javac TimingLabClient.java
java TimingLabClient http://127.0.0.1:8080/slow-headers
java TimingLabClient http://127.0.0.1:8080/slow-body
```

**Cách giải thích:**

- `Headers ms` là thời gian ở **tầng Java HTTP client** tới khi `send(..., ofInputStream())` trả về với final response metadata. Nó gần khái niệm “response headers available”, **không phải raw network TTFB chính xác như công cụ packet-level**.
- `First body ms` cho biết khi nào vòng đọc lấy được byte content đầu, khác với byte response header đầu. Nếu response theo ngữ nghĩa **không có body**, lần `read()` đầu trả `-1`; mốc này khi ấy chỉ là thời điểm phát hiện EOF, không phải thời gian tới một body byte tồn tại.
- `Read-complete ms` bao gồm cả thời gian **ứng dụng tiêu thụ stream tới EOF**, không chỉ handshake/TTFB.
- `After-first-body ms` có thể lớn ở `/slow-body` vì server chờ giữa hai phần.
- `System.nanoTime()` phù hợp đo **elapsed duration** trong một process; đừng dùng `System.currentTimeMillis()` để suy các mốc với clock có thể bị chỉnh.
- Client gửi GET local, không có auth/TLS/proxy. Với server thật, kết quả còn phụ thuộc network, pool/reuse, HTTP version, streaming và backpressure.

**Về timeout:** `connectTimeout` chỉ điều khiển một phạm vi của thiết lập kết nối theo API Java; với connection reuse nó có thể không được dùng cho request. `HttpRequest.timeout` không nên bị hiểu như bảo đảm mọi vòng đọc `InputStream` sau khi `HttpResponse` đã được trả đều nằm trong một overall deadline do ứng dụng yêu cầu. Với body stream lớn/lâu, cần thêm giới hạn đọc/cancellation/deadline ở tầng ứng dụng nếu cần.

### 10.2. Đo sai vì chỉ dùng `ofString()`

Nếu dùng:

```java
long begin = System.nanoTime();
HttpResponse<String> response = client.send(
        request, HttpResponse.BodyHandlers.ofString());
long elapsedMs = (System.nanoTime() - begin) / 1_000_000;
```

`elapsedMs` thường phản ánh toàn bộ quá trình `send()` hoàn tất với **body đã được nhận/giải mã theo handler**; nó **không cho biết riêng TTFB**. Có thể dùng đo độ trễ caller nhìn thấy, nhưng muốn tách response headers/body phải dùng handler, instrumentation hoặc tool phù hợp.

### 10.3. Streaming response và giải phóng tài nguyên

Với `BodyHandlers.ofInputStream()`, luôn tiêu thụ hoặc đóng body stream đúng cách. Nếu bỏ stream sau khi chỉ đọc headers:

- HTTP/1.1 connection có thể không đủ điều kiện để reuse vì body response cũ còn lại.
- HTTP/2 có thể reset riêng stream theo library, nhưng connection/stream resources vẫn cần giải phóng.
- Pool có thể bị giữ slot, làm các requests tiếp theo chậm dù không có TCP connect mới.

**Response status `200` không tự động chứng minh `InputStream` đã kết thúc.** Việc cố đọc tới EOF mà gặp lỗi phải được báo là failure của transfer, không ghi nhận thành công chỉ từ status.

## 11. Browser DevTools và server tracing: hai góc nhìn bổ sung

### 11.1. Đọc waterfall trong browser

Trong trình duyệt, mở tab **Network**, chọn request và xem **Timing**. Các mục thường gặp có thể gồm:

- **Queueing/Stalled:** chờ scheduler hoặc socket/stream capacity.
- **DNS lookup:** phân giải tên khi cần.
- **Initial connection / Connecting:** thiết lập kết nối transport.
- **SSL/TLS:** thiết lập bảo mật khi có.
- **Request sent:** thời gian truyền request ra đường mạng.
- **Waiting / TTFB:** thời gian chờ response theo định nghĩa browser.
- **Content Download:** phần tải response sau khi bắt đầu nhận.

Tên mục, cách nhóm và phạm vi tính **khác giữa các browser/phiên bản**. Ví dụ HTTP/2/3 multiplexing có thể khiến một vài giai đoạn không xuất hiện như TCP mới; cache hit hoặc service worker có thể khiến request không đi ra origin; preload và redirect thêm sự kiện.

**Điều cần hỏi trước khi kết luận:**

1. Dữ liệu có phải trả từ **memory/disk cache hoặc service worker** không?
2. Đang nhìn một URL cuối hay **cả redirect chain**?
3. HTTP version là gì? Connection có được reuse không?
4. TTFB được browser hiển thị dưới mục nào, từ mốc nào?
5. Content Download có tương xứng kích thước transfer và tốc độ network không?
6. Có lỗi stream, HTTP status hoặc chặn bởi browser/security policy không?

### 11.2. Resource Timing của browser và quyền riêng tư

Browser có các APIs như **Performance Resource Timing** để cung cấp mốc mạng của tài nguyên. Có thể gặp những tên như:

```text
domainLookupStart / domainLookupEnd
connectStart / connectEnd
secureConnectionStart
requestStart
responseStart
responseEnd
```

Các mốc này có ngữ nghĩa và giới hạn riêng; **nếu resource lấy từ cross-origin** mà không có quyền truy cập timing thích hợp, trình duyệt có thể ẩn/hạn chế một số chi tiết theo chính sách bảo mật. Khi cần công bố timing liên origin hợp lệ, hệ thống có thể dùng response header `Timing-Allow-Origin` theo chính sách, nhưng không được lạm dụng để phơi thông tin nhạy cảm.

`responseEnd` trong Resource Timing thường là mốc cuối theo định nghĩa browser, **không phải thời điểm JavaScript parse/validate JSON xong**. Nếu đang đo UX sau khi render DOM hoặc load ảnh, cần thêm instrumentation ở tầng ứng dụng.

### 11.3. `Server-Timing` và tracing phân tán

Một server/gateway có thể công bố header minh họa:

```http
Server-Timing: db;dur=42, app;dur=78
```

Ý nghĩa có thể là server ghi nhận `db` khoảng 42 ms, `app` khoảng 78 ms theo instrumentation của nó. Đây **không phải số đo tự động bắt buộc** của mọi server, cũng không phải bằng chứng mật mã về thời lượng thật. Các spans `app`/`db` có thể **chồng lấp**, nên không cộng `42 + 78` nếu chưa biết cách đo.

Dùng distributed tracing/log qua các hops giúp tách:

```text
Client:   DNS → TCP/TLS → request upload → TTFB → body complete
Edge:     ingress → cache lookup → upstream acquire → response forward
Gateway:  request queue → app call → upstream headers/body
App:      auth → controller → DB → serialize → first response write
```

Kết hợp các mốc đúng nguồn sẽ cho biết chậm ở **network/connection**, **proxy/queue**, **server computation**, hay **body transmission**. Request ID/trace ID cần qua trust boundary thích hợp và không nên chứa token hoặc dữ liệu cá nhân.
## 12. Chẩn đoán theo mẫu chỉ số: chậm ở đâu?

Hãy quan sát các phép đo **giả định** sau từ những GET đơn giản, không follow redirect, có body hữu hạn và cùng kiểu công cụ đo. Đơn vị là **giây**, mỗi cột là **mốc tích lũy**.

| Tình huống | DNS | Connect | TLS | Pretransfer | TTFB | Total | Đầu mối ưu tiên |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| **A. Connect chậm** | 0,150 | 1,200 | 1,260 | 1,280 | 1,400 | 1,550 | Kiểm tra transport/network/đích/proxy. |
| **B. Chờ byte đầu lâu** | 0,010 | 0,045 | 0,085 | 0,090 | 3,250 | 3,400 | Request upload, proxy queue, server/downstream. |
| **C. Body tải lâu** | 0,010 | 0,045 | 0,080 | 0,085 | 0,150 | 7,000 | Size, throughput, streaming/backpressure. |
| **D. Reuse connection** | 0,000 | 0,000 | 0,000 | 0,005 | 0,250 | 0,310 | Không có handshake mới; xem chờ request/processing. |

Giả định phép đo bắt đầu cùng mốc t0 và các giá trị tuân theo thứ tự tích lũy. Các số 0 ở tình huống D chỉ **không có pha mới được ghi nhận theo công cụ**, không phải bằng chứng truyền mạng có thời gian 0.

### 12.1. Tình huống A — Connect chậm

`time_connect − time_namelookup = 1,200 − 0,150 = 1,050 s`. Một giây chủ yếu nằm **sau DNS và trước khi connection sẵn sàng**. Kiểm tra:

- Địa chỉ/route và IPv4/IPv6 fallback.
- RTT/packet loss, firewall, SYN retransmission hoặc proxy endpoint.
- Server/listener capacity và NAT/middlebox.
- Connection pool có thể reuse được không.

Đừng lập tức tối ưu SQL query chỉ vì tổng latency cao; request còn chưa tới pha backend processing khi connection chưa hoàn tất.

### 12.2. Tình huống B — Chờ byte đầu lâu

`TTFB − Pretransfer = 3,250 − 0,090 = 3,160 s`. Đoạn này có thể chứa upload request và toàn bộ hành trình proxy/server trước response. Kiểm tra:

- Client đang gửi method/body gì? Có upload lớn hoặc `Expect: 100-continue` không?
- Edge/gateway có buffer body, rate limit, queue hoặc retry upstream không?
- Handler vào lúc nào, DB query/downstream chậm ra sao?
- Có 1xx Early Hints khiến phép đo first byte của công cụ khác mốc final response không?
- Response được tạo từ origin hay cache/middleware?

**Không đặt tên 3,160 s là “database time”** nếu chưa có trace chứng minh.

### 12.3. Tình huống C — Download chậm

`Total − TTFB = 7,000 − 0,150 = 6,850 s`. TTFB tốt nhưng body đến chậm. Kiểm tra:

- `Content-Length`, `Content-Encoding`, `size_download` và kích thước sau giải nén.
- Throughput, TCP/QUIC packet loss và flow control.
- Server có stream database/file theo nhiều phần không?
- Proxy/client có chậm đọc hoặc buffer không?
- Có response bị cắt, timeout hoặc lỗi parser cuối body không?

Với file lớn, cân nhắc pagination, Range/resume, streaming và caching theo hợp đồng API; tối ưu TTFB riêng chưa chắc cải thiện thời gian người dùng có file hoàn chỉnh.

### 12.4. Tình huống D — Không có connect mới nhưng TTFB vẫn cao

Client dùng một persistent HTTP/2/QUIC connection đã mở. `time_connect` gần 0 **không có nghĩa mọi request tức thời**: nó còn có thể chờ stream slot, upload, proxy, server processing hoặc network response. Cần tách **connection reuse** khỏi **application/service latency**.

### 12.5. Status đến nhanh nhưng transfer lỗi giữa chừng

Log minh họa:

```text
ttfb=0.120 s
status=200
content_length=1000000
received_bytes=400000
read_error=connection reset
```

**TTFB tốt không làm response hoàn chỉnh.** Trạng thái đo đúng là “đã nhận headers + một phần body”, không phải “GET thành công trong 120 ms”. Nếu dùng `GET Range` để tải tiếp, cần kiểm tra `206 Partial Content`, `Content-Range` và validator `ETag`/`If-Range` khi cần giữ cùng phiên bản representation.

## 13. Câu hỏi tự kiểm tra

### Câu 1. `time_connect=0,04` và `time_starttransfer=0,40`, vậy server mất đúng 0,36 giây xử lý?

**Không.** Hiệu số chứa TLS nếu còn, chuẩn bị/gửi request, network/proxy và server queue/processing. Cần dùng mốc `time_pretransfer`, upload metrics và server tracing để chia nhỏ.

### Câu 2. Tổng thời gian bằng `time_connect + time_starttransfer + time_total`?

**Không.** Chúng là các **mốc tích lũy** từ đầu transfer theo công cụ. Tổng đã nằm ở `time_total`, không cộng thêm những mốc trước.

### Câu 3. HTTP/2 request sau không có TCP handshake mới, vậy `time_connect` bắt buộc bằng 0 và TTFB cũng bằng 0?

**Không.** Không có connection mới thường làm connect phase không được thực hiện, nhưng việc công cụ báo 0 còn tùy cách đo. TTFB vẫn bao gồm những pha request/response còn lại.

### Câu 4. `TTFB=100 ms` và `total=5 s` chứng minh backend xử lý lâu?

**Không.** Backend có thể trả headers nhanh nhưng body lớn hoặc streaming chậm. Cần đo content transfer, size, flow control, client read speed và server write timeline.

### Câu 5. Với `204 No Content`, client nên chờ số byte body như GET có `Content-Type`?

**Không.** `204` không có HTTP message content. Đọc/parse body như JSON sẽ sai ngữ nghĩa; các status `HEAD`/`304` cũng có quy tắc không gửi response content.

### Câu 6. `curl -L` theo ba redirects, chỉ số `time_total` chắc chắn là thời gian xử lý của origin cuối?

**Không.** Một operation có redirect chain bao gồm các exchanges trước, và có thể thêm DNS/connect/TLS. Cần xem `num_redirects`, URL cuối và đo riêng từng bước nếu cần.

### Câu 7. Browser DevTools không hiển thị DNS/connect; có chắc network layer không chạy?

**Không.** Request có thể reuse connection, lấy từ cache/service worker, hoặc browser ẩn/gộp một số pha. Đọc cache/transport/connection metadata trước khi kết luận.

### Câu 8. `BodyHandlers.ofInputStream()` trả response object, có nghĩa Java client đã đọc hết body?

**Không.** Nó có thể trả sau response headers; caller còn phải đọc tới EOF hoặc đóng/cancel stream đúng cách. Đo mỗi `send()` sẽ thiếu thời gian body nếu chưa đọc.

### Câu 9. Server gửi `103 Early Hints` rồi chờ 800 ms mới gửi `200`. TTFB nào là đúng?

**Phụ thuộc định nghĩa phép đo.** Một công cụ nhìn byte response sớm có thể ghi nhận `103`; một HTTP-level metric khác có thể đo tới final response. Khi báo cáo, nói rõ đang đo **first informational response** hay **final headers**.

### Câu 10. Client POST tạo thanh toán, nhận headers rồi body bị cắt. Có thể retry POST vô điều kiện vì transfer không hoàn tất?

**Không.** Server có thể đã xử lý thanh toán. Retry cần idempotency mechanism được server hỗ trợ hoặc cách tra trạng thái, cùng retry budget/deadline phù hợp.

### Câu 11. `Content-Length` bằng 2.000 nhưng JSON sau giải nén dài 8.000 byte. Có chắc response sai?

**Không.** Nếu `Content-Encoding: gzip`, byte count trên đường truyền có thể là **2.000 byte đã nén**; JSON giải nén có thể là 8.000 byte. Cần so metadata theo đúng tầng dữ liệu.

### Câu 12. HTTP/3 không có TCP; có nên coi phép đo `time_connect` là lỗi không hợp lệ?

**Không.** Các công cụ có thể vẫn công bố mốc connect ở tầng transport của chúng, nhưng với QUIC phải diễn giải theo QUIC/UDP và implementation, không tự gọi đó là TCP SYN handshake.

## 14. Checklist khi phân tích latency API

Trước khi đặt giả thuyết “server chậm”, hãy ghi nhận các yếu tố sau:

1. **Điểm bắt đầu/kết thúc:** đang đo request của browser, client library, proxy upstream, server handler hay tổng ứng dụng?
2. **URL và method:** origin là gì, có proxy, upload request body lớn, redirect hay service worker không?
3. **HTTP version:** HTTP/1.1, HTTP/2 hay HTTP/3; connection mới hay reuse?
4. **Phân đoạn kết nối:** DNS, TCP/QUIC, TLS/ALPN, chờ connection pool; có timeout hoặc retry mở connection không?
5. **TTFB:** định nghĩa first byte hay final headers? Có `100`/`103`? Bao nhiêu thời gian có thể thuộc upload/proxy/server?
6. **Server timeline:** edge/gateway queue, handler, DB, downstream, lúc flush headers và lúc kết thúc body?
7. **Response content:** `Content-Type`, `Content-Encoding`, `Content-Length`, `Transfer-Encoding`/stream end, status và body size?
8. **Tải xong hay mới nhận headers:** client đã đọc hết body, giải nén/parse xong chưa? Có truncated response/reset/exception không?
9. **Cache/redirect:** cache hit/miss/revalidated và số redirect hops là bao nhiêu? Có request nào không tới origin?
10. **Timeout policy:** connect, response-header, idle-read, overall deadline có khác nhau không? Timeout xảy ra ở client hay proxy?
11. **Retry và idempotency:** request thay đổi trạng thái có thể đã được server xử lý dù client timeout không?
12. **Khả năng so sánh:** hai mẫu có cùng endpoint, body size, Accept/Encoding, cache state, HTTP version, network và concurrency tương đương không?

**Kết luận chẩn đoán cần nói rõ pha:** “Connect chậm khoảng 1 giây khi mở TCP tới proxy” chính xác và có thể hành động hơn “API chậm”; “TTFB thấp nhưng tải body mất 6 giây” khác hoàn toàn “backend mất 6 giây mới trả headers”.

## 15. Những điểm cần nhớ

- **Connection time** liên quan thiết lập transport tới endpoint; **TLS handshake** là một mốc riêng với HTTPS/TCP, còn HTTP/3 dùng QUIC/TLS 1.3 tích hợp.
- **TTFB đo lúc response bắt đầu đến client theo công cụ**, thường gồm connection, gửi request, proxy/network và server processing; **không phải chỉ database hoặc controller latency**.
- **Time to content completion** là lúc body kết thúc đúng framing; với HTTP/1.1 là byte length/chunked/EOF theo quy tắc, HTTP/2 là `END_STREAM` và HTTP/3 là QUIC FIN.
- **Total time gồm các mốc trước đó**, nên không cộng `time_connect`, `time_starttransfer` và `time_total` với nhau.
- **Body handler ảnh hưởng mốc hoàn tất:** `ofInputStream()` có thể trả khi headers tới, trong khi caller vẫn phải đọc stream. Status `200` không bảo đảm file đã tải đủ.
- **Connection reuse, multiplexing, proxy, cache và redirect** thay đổi cách đo. Cache hit có thể bỏ qua origin; HTTP/2/3 request mới có thể không cần handshake mới.
- **Content size, gzip/br, streaming và backpressure** quyết định phần lớn thời gian sau first byte. Một SSE stream có thể chủ đích không có thời điểm “hết body” trong khi đang hoạt động.
- **Lỗi truyền tải và HTTP status khác nhau.** Client có thể không có HTTP status khi timeout, hoặc đã nhận `200` nhưng body bị cắt. Với POST, không retry mù quáng.
- **Đo đúng mốc, đúng hop và đúng định nghĩa công cụ** trước khi tối ưu; sử dụng `curl`, Java instrumentation, DevTools và distributed traces để tìm pha chậm thực sự.

Khi phân biệt được **thời gian mở kết nối**, **thời gian tới phản hồi đầu tiên** và **thời gian nhận hết nội dung**, bạn có thể giải thích một request chậm là do network setup, queue/server processing, truyền body hay chính cách client xử lý response — thay vì gom mọi độ trễ thành một con số “API response time” thiếu ngữ cảnh.
