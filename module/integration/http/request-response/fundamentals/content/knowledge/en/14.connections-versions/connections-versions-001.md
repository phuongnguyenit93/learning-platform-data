# HTTP/1.0, HTTP/1.1, HTTP/2 và HTTP/3: ngữ nghĩa chung, cơ chế truyền khác nhau

Khi client gọi `GET https://api.example.test/v1/products/42`, mục tiêu vẫn là **lấy biểu diễn của một tài nguyên HTTP**, dù chặng giao tiếp dùng HTTP/1.0, HTTP/1.1, HTTP/2 hay HTTP/3. Client vẫn phải hiểu URL, method, status code, header và body; server vẫn phải xác định yêu cầu có hợp lệ, tài nguyên có tồn tại và phản hồi nào là thích hợp. Điều thay đổi lớn giữa các phiên bản là **cách mã hóa, truyền tải, quản lý kết nối và xử lý nhiều request đồng thời**.

Đây là điểm cốt lõi của chương **Kết nối và phiên bản**: HTTP có **ngữ nghĩa chung (semantics)** nhưng nhiều **cơ chế truyền (wire format và transport)**. Không nên hiểu HTTP/2 là một API mới hay HTTP/3 là “method GET thế hệ 3”. Ngược lại, cũng không nên giả định tất cả phiên bản đều gửi những dòng văn bản `GET / HTTP/1.1` qua socket.

Sau bài học, bạn sẽ có thể:

- Phân biệt **HTTP semantics**, **message framing**, **transport**, **TLS** và **vòng đời kết nối**.
- Đọc cùng một request–response ở dạng HTTP/1.x và biểu diễn tương đương ở HTTP/2–HTTP/3.
- Giải thích `Host`, persistent connection, chunked transfer, multiplexing, HPACK, QPACK, TCP và QUIC.
- Hiểu giới hạn **head-of-line blocking (HOL)** ở từng tầng, không đồng nhất HTTP/2 và HTTP/3.
- Phân tích cache, redirect, content negotiation, timeout và lỗi truyền tải khi các chặng sử dụng phiên bản khác nhau.
- Thực hành kiểm tra phiên bản trên **chặng client quan sát được** bằng `curl` và Java `HttpClient`.

## 1. Mô hình ba lớp: ý nghĩa, biểu diễn và đường truyền

Trước khi so sánh các version, hãy tách ba tầng khái niệm:

1. **HTTP semantics:** `GET`, `POST`, ý nghĩa tài nguyên/URI, status `200`/`404`/`503`, trường header như `Accept`, `Content-Type`, `Cache-Control`, điều kiện `If-None-Match` và body. Những quy tắc cốt lõi này nhìn chung **không thay đổi chỉ vì đổi HTTP version**.
2. **Message representation và framing:** các byte trên đường truyền được tổ chức thành start line/header/body ở HTTP/1.x, hay thành **frame/stream** ở HTTP/2 và HTTP/3. Đây là vùng thay đổi rõ rệt giữa phiên bản.
3. **Transport và bảo mật:** HTTP/1.x/HTTP/2 thường chạy trên TCP; HTTPS dùng TLS phù hợp. HTTP/3 chạy trên **QUIC qua UDP**, tích hợp bảo mật dựa trên TLS 1.3. Transport ảnh hưởng handshake, mất gói, truyền đồng thời và kết nối.

```mermaid
flowchart TB
    S["HTTP semantics chung\nURI, method, status, fields, representation"] --> V{"Phiên bản trên chặng này?"}
    V --> A["HTTP/1.0, HTTP/1.1\nTextual message framing"]
    V --> B["HTTP/2\nBinary frames + streams + HPACK"]
    V --> C["HTTP/3\nQUIC streams + frames + QPACK"]
    A --> T1["TCP\nHTTPS thêm TLS"]
    B --> T2["TCP\nHTTPS thêm TLS"]
    C --> T3["QUIC trên UDP\nTLS 1.3 tích hợp"]
```

Một câu hỏi thiết thực khi debug: **đang bàn về thay đổi ý nghĩa HTTP hay thay đổi cách chuyên chở cùng ý nghĩa ấy?** Ví dụ, `404 Not Found` không trở thành một mã lỗi khác ở HTTP/3; trái lại, `Transfer-Encoding: chunked` của HTTP/1.1 **không phải** cách HTTP/2/3 phân chia dữ liệu.

## 2. Bảng so sánh nhanh bốn phiên bản

| Tiêu chí | HTTP/1.0 | HTTP/1.1 | HTTP/2 | HTTP/3 |
| --- | --- | --- | --- | --- |
| Ngữ nghĩa URI, method, status, field | Cùng họ HTTP, một số tính năng sau này được bổ sung | HTTP semantics hiện đại | Giữ HTTP semantics | Giữ HTTP semantics |
| Biểu diễn trên đường truyền | Dòng mở đầu và headers dạng văn bản | Dòng mở đầu và headers dạng văn bản | **Binary frames** trên streams | **HTTP/3 frames** trên QUIC streams |
| Transport thông dụng | TCP | TCP | TCP | **QUIC trên UDP** |
| Bảo mật thường gặp | HTTP hoặc HTTPS/TLS | HTTP hoặc HTTPS/TLS | HTTPS/TLS phổ biến; có trường hợp cleartext `h2c` | QUIC tích hợp TLS 1.3 |
| Kết nối mặc định | Thường đóng sau response; có triển khai keep-alive mở rộng | **Persistent** mặc định, trừ khi đóng theo quy tắc | Một connection có nhiều stream | Một QUIC connection có nhiều stream |
| Nhiều request cùng lúc trên một connection | Không có multiplexing tiêu chuẩn | Pipelining tồn tại về cơ chế nhưng ít dùng; không multiplex như HTTP/2 | **Có**, multiplexing HTTP streams | **Có**, QUIC streams |
| Nén header | Không tích hợp | Không tích hợp | **HPACK** | **QPACK** |
| Phân định body | Độ dài hoặc đóng kết nối tùy thông điệp | `Content-Length`, chunked, hoặc quy tắc riêng | DATA frames và cờ kết thúc stream | DATA frames/QUIC stream kết thúc theo quy tắc |
| HOL blocking | Chờ theo thứ tự xử lý hoặc phải mở nhiều connection | Response pipelining giữ thứ tự; nhiều connection có thể giảm ảnh hưởng | Không có HOL ở tầng HTTP stream ordering, nhưng **TCP packet loss** có thể chặn cả connection | QUIC tránh HOL giữa streams do mất gói trên transport; không loại bỏ mọi chậm trễ |
| Điểm mạnh nổi bật | Đơn giản và dễ đọc | Host-based virtual hosting, kết nối tái sử dụng, ngữ nghĩa phổ biến | Multiplexing hiệu quả, nén header | QUIC stream independence, khả năng thích ứng khi mạng thay đổi |

Bảng mô tả đặc tính giao thức. **Hiệu năng thật** phụ thuộc RTT, tỷ lệ mất gói, cấu hình server/client, cache, kích thước tài nguyên, số lượng kết nối và các chặng proxy. Không thể kết luận “HTTP/3 luôn nhanh hơn HTTP/2” chỉ từ tên version.

## 3. Cùng một API, cùng một ngữ nghĩa HTTP

Giả sử API hỗ trợ:

- `GET /v1/products/42`: lấy sản phẩm.
- `POST /v1/orders`: tạo đơn hàng.
- `GET /v1/products/999`: có thể trả `404 Not Found` nếu không tồn tại.
- `GET /v1/products/42` với `If-None-Match`: có thể trả `304 Not Modified` khi biểu diễn chưa thay đổi.

Một HTTP/1.1 request minh họa:

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
Accept: application/json
Accept-Language: vi

```

Và response:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Cache-Control: public, max-age=60
ETag: "product42-v7"
Vary: Accept-Language

{"id":42,"name":"Bình giữ nhiệt","priceVnd":250000}
```

Bỏ qua các khác biệt về khả năng sẵn có trong triển khai, **ý nghĩa** của ví dụ vẫn như nhau ở các phiên bản:

| Thông tin | Ngữ nghĩa |
| --- | --- |
| URI `https://api.example.test/v1/products/42` | Xác định tài nguyên đích qua scheme, authority, path; query nếu có |
| Method `GET` | Yêu cầu đọc biểu diễn; safe và idempotent theo quy tắc HTTP |
| `Accept: application/json` | Client thể hiện định dạng response mong muốn |
| `Accept-Language: vi` | Client nêu ưu tiên ngôn ngữ |
| `200 OK` | Request đã thành công theo ngữ nghĩa HTTP |
| `Content-Type` | Media type của representation body |
| `Cache-Control` | Quy tắc cache dùng lại response |
| `ETag` | Validator cho representation |
| `Vary` | Cho cache biết request field nào ảnh hưởng biến thể biểu diễn |
| JSON body | Dữ liệu được trả, không phải cấu trúc frame giao thức |

**Đừng so version bằng cách hỏi method `GET` có đổi thành một lệnh QUIC khác hay không.** HTTP/2/3 vẫn biểu diễn method HTTP, chỉ chuyển nó trong một cấu trúc khác.

## 4. HTTP/1.0: mỗi kết nối thường phục vụ một lượt request–response

HTTP/1.0 dùng thông điệp dạng văn bản, với request/status line và headers. Ví dụ:

```http
GET /v1/products/42 HTTP/1.0
Accept: application/json

```

```http
HTTP/1.0 200 OK
Content-Type: application/json
Content-Length: 9

{"id":42}
```

Body ASCII `{"id":42}` trong ví dụ có đúng **9 byte**, tương ứng `Content-Length: 9`. Khi triển khai thật, **giá trị phải khớp chính xác số byte body**; với UTF-8 tiếng Việt, số byte có thể khác số ký tự.

### 4.1. Đặc điểm kết nối

Ở mô hình HTTP/1.0 truyền thống, mỗi kết nối TCP thường xử lý một request/response rồi đóng:

```mermaid
sequenceDiagram
    participant C as Client
    participant O as HTTP/1.0 server

    Note over C,O: TCP connection #1
    C->>O: GET /a HTTP/1.0
    O-->>C: 200 OK + body
    Note over C,O: Đóng connection #1

    Note over C,O: TCP connection #2
    C->>O: GET /b HTTP/1.0
    O-->>C: 200 OK + body
    Note over C,O: Đóng connection #2
```

Việc mở lại TCP có chi phí handshake và quản lý socket. Nếu dùng HTTPS, còn có chi phí TLS tương ứng, dù các tối ưu bảo mật/connection ở tầng khác có thể giảm bớt.

### 4.2. Hai điểm không nên hiểu sai

- **HTTP/1.0 không bắt buộc mọi request đều thiếu `Host`.** HTTP/1.0 tồn tại trước khi cơ chế host-based routing trở thành yêu cầu phổ biến; một số client vẫn gửi `Host` hoặc hỗ trợ mở rộng. Đừng dùng ví dụ ngắn để kết luận server chỉ nhận IP một cách tuyệt đối.
- **Không phải mọi triển khai HTTP/1.0 đều đóng connection ngay.** Một số hệ thống hỗ trợ mở rộng `Keep-Alive` và các thỏa thuận giữa hai bên. Tuy nhiên, **persistent connection mặc định** là điểm thay đổi quan trọng ở HTTP/1.1, không phải tính năng nền tảng như nhau của HTTP/1.0.

Khi cần làm bài thực hành, hãy phân biệt **quy tắc phiên bản** và **mở rộng tương thích của một sản phẩm cụ thể**.

## 5. HTTP/1.1: Host, persistent connection và framing rõ hơn

HTTP/1.1 vẫn có request line/status line dạng văn bản. Ví dụ:

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
Accept: application/json

```

Khác với HTTP/1.0 điển hình, HTTP/1.1 **yêu cầu trường `Host`** trong request theo những quy tắc tương ứng và định nghĩa cơ chế persistent connection mặc định.

### 5.1. Persistent connection / keep-alive

Một TCP connection có thể mang nhiều request liên tiếp, giúp tránh mở kết nối liên tục:

```mermaid
sequenceDiagram
    participant C as Client
    participant O as HTTP/1.1 server

    Note over C,O: Một TCP connection được tái sử dụng
    C->>O: GET /a HTTP/1.1
    O-->>C: 200 OK + body của /a
    C->>O: GET /b HTTP/1.1
    O-->>C: 200 OK + body của /b
    C->>O: POST /v1/cart HTTP/1.1
    O-->>C: 201 Created
    Note over C,O: Connection đóng khi hết hạn/được yêu cầu
```

`Connection: keep-alive` không phải một câu lệnh **bắt buộc phải gửi ở mọi request HTTP/1.1**; kết nối đã persistent theo mặc định trong điều kiện thông điệp cho phép. `Connection: close` thông báo mong muốn đóng kết nối sau khi xử lý response tương ứng theo quy tắc.

### 5.2. HTTP/1.1 pipelining không phải multiplexing

HTTP/1.1 có cơ chế **pipelining**, theo đó client có thể gửi nhiều request trước khi nhận response đầu tiên. Tuy nhiên, các response trên cùng kết nối phải được trả **đúng thứ tự request**, nên response chậm ở đầu có thể giữ các response phía sau. Vì vậy pipelining không trở thành kỹ thuật phổ biến ở nhiều trình duyệt và hạ tầng.

```mermaid
sequenceDiagram
    participant C as Client
    participant O as HTTP/1.1 server
    C->>O: GET /slow
    C->>O: GET /fast (pipelined)
    Note over O: Response phải giữ thứ tự tương ứng
    O-->>C: 200 cho /slow
    O-->>C: 200 cho /fast
```

Đây là một dạng **head-of-line blocking ở tầng HTTP message ordering**. Trình duyệt có thể mở **nhiều TCP connections song song** để giảm ảnh hưởng của một kết nối chậm, nhưng phải trả chi phí kết nối, TLS và tài nguyên bổ sung.

**Không gọi “persistent connection” là “multiplexing”.** HTTP/1.1 cho phép dùng lại connection, không mang nhiều stream response độc lập như HTTP/2.

### 5.3. Framing body trong HTTP/1.1

Có các cách biết response body kết thúc ở đâu; ví dụ thông điệp có độ dài xác định:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 11

{"ok":true}
```

Body `{"ok":true}` đúng 11 byte ASCII ở ví dụ này, nên `Content-Length: 11` tương ứng. Khi body là tiếng Việt UTF-8, số **byte** có thể khác số ký tự.

Hoặc dùng **chunked transfer coding** khi phù hợp trong HTTP/1.1:

```http
HTTP/1.1 200 OK
Content-Type: text/plain
Transfer-Encoding: chunked

5
Hello
6
 World
0

```

Chuỗi trên minh họa cấu trúc chunk: dòng hex kích thước, dữ liệu chunk, tiếp tục cho tới chunk có size `0`; trên wire, các dòng/chunk delimiter phải dùng CRLF theo quy tắc. `5` và `6` là độ dài byte của `Hello` và ` World`. `Transfer-Encoding: chunked` **là cơ chế framing của HTTP/1.1**, không phải phép nén `gzip` và không được đưa sang HTTP/2/3 theo cách giữ nguyên header này.

### 5.4. Ranh giới kết nối với thông điệp

Để giữ kết nối mở an toàn, phía nhận phải biết đâu là phần kết của mỗi thông điệp. Một response thiếu cách xác định body length có thể phải dựa vào **đóng kết nối** trong những trường hợp HTTP/1.x cho phép, khiến kết nối đó không tiếp tục phục vụ response kế tiếp.

Không tự suy rằng mọi response đều có body. Các trường hợp như `HEAD`, `204 No Content` và `304 Not Modified` có quy tắc không mang response body. HTTP/1.1 còn có `100 Continue` hỗ trợ một số quy trình gửi request body, nhưng không làm thay đổi ý nghĩa của request chính.

## 6. HTTP/2: cùng HTTP semantics, binary frames và multiplexing

HTTP/2 thay cách biểu diễn trên đường truyền. Thay vì gửi những dòng văn bản tự do phân cách bằng CRLF như HTTP/1.1, HTTP/2 truyền **binary frames** trên các **stream**. Mỗi HTTP request–response tương ứng với một stream logic được đánh số trong connection.

### 6.1. Một request HTTP/2 trông như thế nào về mặt ý nghĩa?

Ví dụ cùng request `GET /v1/products/42` được mô tả ở mức cấu trúc (không phải raw bytes):

```text
HTTP/2 request trên stream N
  HEADERS:
    :method    = GET
    :scheme    = https
    :authority = api.example.test
    :path      = /v1/products/42
    accept     = application/json
  END_STREAM (request này không có body)

HTTP/2 response trên cùng stream N
  HEADERS:
    :status       = 200
    content-type  = application/json
    cache-control = public, max-age=60
  DATA:
    {"id":42,"name":"Bình giữ nhiệt"}
  END_STREAM
```

Các trường bắt đầu bằng dấu hai chấm là **pseudo-header fields**: `:method`, `:scheme`, `:authority`, `:path` và `:status` biểu diễn thông tin mà HTTP/1.1 đặt ở request/status line và `Host`. Chúng có quy tắc riêng về vị trí, cú pháp và các trường hợp đặc biệt; không phải header ứng dụng có thể tùy ý đặt tên.

**Đây là diễn giải để đọc**, không phải văn bản HTTP/2 thực sự truyền nguyên xi trên socket. Dữ liệu thực tế nằm trong HEADERS/DATA frames, có thể đi qua nhiều frame và được nén metadata theo giao thức.

### 6.2. Multiplexing: nhiều stream trên một TCP connection

```mermaid
sequenceDiagram
    participant C as HTTP/2 client
    participant O as HTTP/2 server

    Note over C,O: Một TCP/TLS connection
    C->>O: Stream 1: GET /a
    C->>O: Stream 3: GET /b
    C->>O: Stream 5: GET /c
    O-->>C: Stream 3: HEADERS + DATA cho /b
    O-->>C: Stream 1: HEADERS + DATA cho /a
    O-->>C: Stream 5: HEADERS + DATA cho /c
    Note over C,O: Frames từ các stream có thể xen kẽ
```

Không giống pipeline HTTP/1.1, HTTP/2 có thể truyền frame của nhiều stream đan xen và cho response **hoàn tất theo thứ tự khác** thứ tự request. Mỗi stream có flow-control riêng, trong khi connection cũng có flow-control; implementation phải tôn trọng cả hai loại giới hạn.

### 6.3. HPACK: nén headers, không phải nén JSON body

Các HTTP request thường lặp nhiều header như `:authority`, `accept`, `user-agent`. HTTP/2 dùng **HPACK** để giảm chi phí biểu diễn header fields bằng bảng tĩnh/động và các kỹ thuật mã hóa. Điều này không đồng nghĩa **body JSON** được tự động nén.

- **HPACK:** nén/biểu diễn **HTTP header fields** trong HTTP/2.
- **`Content-Encoding: gzip` hoặc `br`:** mô tả nén **representation/body**, có thể dùng ở HTTP/1.1, HTTP/2 và HTTP/3 nếu được thương lượng.
- **TLS encryption:** bảo vệ dữ liệu truyền trên một chặng bảo mật, không phải media type hoặc content coding.

Một số trường nhạy cảm cần xử lý chính sách nén phù hợp để giảm rủi ro lộ thông tin qua độ dài/biến thiên nén; đừng sử dụng việc “có HPACK” như biện pháp bảo vệ secret.

### 6.4. HTTP/2 vẫn dùng TCP

Multiplexing loại bỏ ràng buộc response phải trả theo thứ tự của HTTP/1.1, nhưng **TCP vẫn cung cấp dòng byte có thứ tự cho toàn bộ connection**. Nếu gói TCP bị mất, các byte phía sau chưa được truyền lên tầng HTTP/2 cho tới khi phần bị mất được phục hồi. Điều đó có thể tạm chặn **nhiều HTTP/2 streams** cùng chia sẻ TCP connection.

Đây là **head-of-line blocking ở tầng transport/TCP**, khác với HOL do response ordering của HTTP/1.1.

```text
HTTP/2 streams:   stream A   stream B   stream C
                        \       |       /
TCP connection:       một dòng byte có thứ tự
                             |
                       Mất TCP segment
                             |
                 Dữ liệu nhiều stream chờ phục hồi
```

Vì thế “HTTP/2 có multiplexing” **không** đồng nghĩa “không bao giờ bị HOL blocking”.

## 7. HTTP/3: HTTP trên QUIC, không dùng TCP

HTTP/3 tiếp tục giữ ngữ nghĩa của HTTP nhưng vận chuyển qua **QUIC**. QUIC sử dụng UDP làm nền, tích hợp TLS 1.3, quản lý connection, congestion control, retransmission và **nhiều stream độc lập** ở tầng transport.

```mermaid
flowchart TB
    H["HTTP/3 semantics\nmethod, status, fields, body"] --> F["HTTP/3 framing + QPACK"]
    F --> Q["QUIC streams + flow/congestion control"]
    Q --> U["UDP datagrams\nInternet network"]
    Q --- T["TLS 1.3 tích hợp vào QUIC"]
```

### 7.1. Mỗi HTTP request–response dùng một QUIC stream phù hợp

HTTP/3 có **HTTP/3 frames** như HEADERS và DATA, nhưng chúng được vận chuyển qua **QUIC streams**, không qua một TCP byte stream duy nhất. Nó dùng **QPACK** để nén header fields, thiết kế thích ứng với việc các stream QUIC có thể tiến triển độc lập và không cùng thứ tự giao hàng.

Biểu diễn khái niệm:

```text
HTTP/3 request (một request stream)
  HEADERS:
    :method    = GET
    :scheme    = https
    :authority = api.example.test
    :path      = /v1/products/42
    accept     = application/json

HTTP/3 response (cùng request stream)
  HEADERS: :status = 200; content-type = application/json
  DATA:   {"id":42,"name":"Bình giữ nhiệt"}
```

HTTP/3 **không phải** HTTP/2 frames được gửi y nguyên trên UDP. Cả HTTP/2 và HTTP/3 dùng các tên HEADERS/DATA/pseudo-header tương tự ở mức logic, nhưng **cách framing, xử lý stream và nén header khác nhau**.

### 7.2. Mất gói không bắt buộc chặn stream khác

Trong QUIC, mất dữ liệu thuộc một stream không khiến transport phải giữ lại mọi dữ liệu đã nhận của các stream khác chỉ để khôi phục thứ tự của một **dòng byte TCP chung**. Các stream khác có thể tiếp tục cung cấp dữ liệu hoàn chỉnh cho ứng dụng khi điều kiện cho phép.

```mermaid
sequenceDiagram
    participant C as HTTP/3 client
    participant O as HTTP/3 server

    Note over C,O: Một QUIC connection qua UDP
    C->>O: Request stream A: GET /slow
    C->>O: Request stream B: GET /fast
    Note over C,O: Một packet mang dữ liệu stream A bị mất
    O-->>C: Stream B: response hoàn tất
    Note over C,O: Dữ liệu stream A được truyền lại khi cần
    O-->>C: Stream A: response hoàn tất sau
```

Điều này **giảm HOL giữa streams ở tầng transport**, nhưng không làm mạng hết nghẽn, mất gói hay giới hạn băng thông. QUIC connection vẫn có **congestion control chung**, flow-control và giới hạn tài nguyên; nếu bottleneck ở database hoặc server thì HTTP/3 không tự xử lý được.

### 7.3. QUIC connection migration và 0-RTT

QUIC có cơ chế **connection IDs** và hỗ trợ **connection migration** trong các điều kiện thích hợp, nên khi thiết bị chuyển từ Wi-Fi sang mạng di động, kết nối có thể tiếp tục sau khi xác minh đường đi thay vì buộc dựa cố định vào cùng cặp địa chỉ/port. Việc này còn phụ thuộc triển khai, policy và trạng thái mạng; không được hứa “mọi cuộc gọi HTTP/3 luôn sống sót khi đổi mạng”.

QUIC/TLS có khả năng tận dụng thông tin kết nối trước để giảm chi phí bắt tay, bao gồm **0-RTT early data** trong những điều kiện hỗ trợ. Dữ liệu 0-RTT có rủi ro **replay**: server và ứng dụng phải có chính sách chỉ chấp nhận các thao tác an toàn phù hợp. Không coi 0-RTT là lý do tự gửi lại `POST` thanh toán hay đặt hàng.

### 7.4. HTTP/3 không bảo đảm được chọn trong mọi mạng

Hỗ trợ HTTP/3 phụ thuộc client, server, edge/proxy, đường UDP/QUIC và cấu hình. Nếu đường UDP bị chặn hoặc client chưa hỗ trợ, hệ thống có thể **dùng phiên bản HTTP khác** theo khả năng thương lượng và chính sách. Việc fallback không thay đổi hợp đồng nghiệp vụ của `GET` hay `POST`, nhưng có thể thay đổi độ trễ và hiện tượng lỗi kết nối.

## 8. Head-of-line blocking: cùng tên, khác tầng

Ba tình huống nên được vẽ riêng:

| Trường hợp | Nguyên nhân chính | Hậu quả |
| --- | --- | --- |
| HTTP/1.1 pipelining | Response trên cùng kết nối phải theo thứ tự request | `GET /fast` phải chờ response `/slow` trước nó |
| HTTP/2 trên TCP | TCP truyền một dòng byte có thứ tự; mất TCP segment | Nhiều HTTP/2 streams có thể bị chậm dù frame của chúng không phụ thuộc logic |
| HTTP/3 trên QUIC | Stream transport độc lập hơn khi mất gói | Tránh HOL **giữa các stream do retransmission thứ tự TCP**, nhưng vẫn chịu congestion/flow control và chậm ở application |

Vì sao quan trọng? Nếu trang web tải nhiều ảnh:

- HTTP/1.1 thường dùng nhiều kết nối để tăng song song.
- HTTP/2 ghép nhiều yêu cầu vào ít kết nối hơn, giảm chi phí kết nối/header nhưng có thể gặp TCP-level HOL khi packet loss.
- HTTP/3 giúp các stream bớt phụ thuộc vào thứ tự phục hồi của nhau; lợi ích có thể đáng kể ở mạng dễ mất gói, nhưng đo lường thực tế vẫn cần thiết.

**Không gán lỗi nghiệp vụ “query database chậm” cho HTTP/2 HOL** nếu trace cho thấy request chỉ đang chờ trong handler. Chậm ở application, network và framing là các nguyên nhân khác nhau.

## 9. Những gì vẫn giữ nguyên ở cả bốn phiên bản

Phần cốt lõi quan trọng nhất để đọc request–response đúng ngữ nghĩa không thay đổi chỉ vì thay version.

### 9.1. URL và method

- **URL/URI:** scheme, authority, path, query vẫn xác định tài nguyên đích. Dạng biểu diễn trên wire khác nhau nhưng ý nghĩa tài nguyên không đổi.
- **`GET` và `HEAD`:** safe và idempotent theo semantics. Response `HEAD` không có body, ngay cả khi GET tương ứng có body.
- **`POST`:** thường dùng để xử lý dữ liệu hoặc tạo tài nguyên; không mặc định idempotent. Lặp lại sau timeout có thể tạo tác dụng phụ trùng.
- **`PUT`, `DELETE`:** idempotent theo ngữ nghĩa phương thức; triển khai vẫn cần xử lý nhất quán, phân quyền và các side effect phụ trợ.
- **`OPTIONS`:** hỏi khả năng giao tiếp, thường xuất hiện trong CORS preflight do trình duyệt; CORS không thay thế xác thực API.

### 9.2. Status code

| Status | Ý nghĩa vẫn giữ ở HTTP/1.x, HTTP/2, HTTP/3 |
| --- | --- |
| `200 OK` | Request thành công, body tùy method/tài nguyên |
| `201 Created` | Tài nguyên đã được tạo; có thể có `Location` |
| `204 No Content` | Thành công và không có response body |
| `301` / `302` / `303` / `307` / `308` | Redirect; cách method/body được giữ hoặc thay đổi phụ thuộc mã và hành vi client |
| `304 Not Modified` | Điều kiện kiểm tra representation thỏa mãn; **không có body** |
| `400 Bad Request` | Request có lỗi thuộc phía client, như cú pháp không hợp lệ |
| `401 Unauthorized` | Cần thông tin xác thực hợp lệ; phản hồi `401` có quy tắc challenge `WWW-Authenticate` |
| `403 Forbidden` | Server hiểu nhưng từ chối thực hiện |
| `404 Not Found` | Không tìm thấy hoặc không muốn tiết lộ sự tồn tại của tài nguyên |
| `405 Method Not Allowed` | Method không được phép; kèm `Allow` |
| `429 Too Many Requests` | Vượt rate limit theo chính sách |
| `500 Internal Server Error` | Lỗi server không mong đợi |
| `502 Bad Gateway` | Gateway nhận phản hồi upstream không hợp lệ trong ngữ cảnh phù hợp |
| `503 Service Unavailable` | Tạm không thể phục vụ, thường do quá tải/bảo trì |
| `504 Gateway Timeout` | Gateway không nhận được phản hồi upstream kịp thời |

**HTTP status không giống transport error**. DNS fail, TLS handshake fail hoặc connection reset có thể xảy ra khi **chưa có HTTP response**. Phiên bản HTTP không biến lỗi kết nối thành một status chuẩn `0`; một số API công cụ dùng số `0` như ký hiệu nội bộ, không phải mã status HTTP.

### 9.3. Cache và conditional request

Ví dụ header cho một representation công khai:

```http
Cache-Control: public, max-age=60
ETag: "p42-v7"
Vary: Accept-Language
```

Cache ở trình duyệt hoặc CDN vẫn dựa vào semantics:

- `Cache-Control: max-age=60`: thời gian freshness theo current age của response.
- `no-cache`: có thể lưu nhưng phải **revalidate trước khi dùng lại**, không đồng nghĩa `no-store`.
- `no-store`: chỉ thị HTTP cache không lưu request/response tương ứng; không phải lệnh purge mọi cache khác.
- `private`: shared cache không được lưu; private cache có thể lưu nếu hợp lệ.
- `ETag` và `If-None-Match`: validator cho conditional request.
- `304 Not Modified`: revalidation không cần gửi lại representation body.
- `Vary`: phân biệt biến thể theo request fields như `Accept-Language`.

```mermaid
sequenceDiagram
    participant C as Client
    participant E as HTTP cache
    participant O as Origin

    C->>E: GET /v1/products/42
    Note over E: Bản lưu stale, có ETag
    E->>O: GET + If-None-Match: "p42-v7"
    O-->>E: 304 Not Modified (không body)
    E-->>C: 200 OK + body đã lưu
```

Sơ đồ này có thể hoạt động qua những chặng dùng HTTP version khác nhau. Nếu client tự gửi conditional request, chính client cũng có thể nhận `304`; việc cache trả `200` ở ví dụ phụ thuộc vào việc client không yêu cầu điều kiện và cache có representation phù hợp.

### 9.4. Redirect

Server hoặc proxy có thể trả:

```http
HTTP/1.1 308 Permanent Redirect
Location: https://api.example.test/v2/products/42

```

Đây là minh họa bằng ký pháp HTTP/1.1. Ở HTTP/2/3, response có cùng `:status = 308` và `location` theo biểu diễn của phiên bản đó. Vẫn là **HTTP redirect**, để client cân nhắc **tạo request mới**; không phải proxy âm thầm forward nội bộ.

Với `307` và `308`, client tự theo redirect phải giữ method và body. Với `303`, request tiếp theo thường dùng `GET` ngoại trừ `HEAD`. `301`/`302` có hành vi tương thích lịch sử với một số client, đặc biệt ở `POST`. Cần chú ý credential khi chuyển sang host khác.

### 9.5. Content negotiation

Client có thể gửi:

```http
Accept: application/json
Accept-Language: vi
Accept-Encoding: gzip, br
```

Origin quyết định representation phù hợp; proxy/cache phải giữ đúng biến thể. Trong mọi version:

- `Accept` nêu media type response mong muốn.
- `Content-Type` mô tả media type của body đang được gửi.
- `Accept-Language` gợi ý ngôn ngữ.
- `Accept-Encoding` và `Content-Encoding` liên quan **content coding** như gzip/br, không phải HPACK, QPACK hay TLS.
- `Vary` giúp cache phân biệt representation phụ thuộc request fields.
- `406 Not Acceptable` hoặc `415 Unsupported Media Type` có thể được dùng theo ngữ nghĩa và hợp đồng API, không phải do HTTP/3 có status mới.

## 10. Framing và header: không “copy nguyên wire bytes” qua phiên bản

Một reverse proxy có thể nhận HTTP/2 ở chặng trước rồi gửi HTTP/1.1 tới origin. Nó phải **dịch representation của thông điệp**, bảo toàn ngữ nghĩa phù hợp chứ không chuyển nguyên binary frames sang TCP upstream.

### 10.1. Request line và pseudo-header

| Thành phần | HTTP/1.1 | HTTP/2 và HTTP/3 |
| --- | --- | --- |
| Method | `GET /path HTTP/1.1` | `:method = GET` |
| Scheme | Thể hiện qua target URI/ngữ cảnh kết nối; không có pseudo-header | `:scheme = https` |
| Authority | `Host: api.example.test` | Thường `:authority = api.example.test` |
| Path + query | Request target `/path?x=1` | `:path = /path?x=1` |
| Response status | `HTTP/1.1 200 OK` | `:status = 200` |
| Header fields | Dòng văn bản | Header field section được mã hóa/framed |
| Body | Dòng byte theo framing HTTP/1.1 | DATA frames và stream termination |

Một số request đặc biệt (ví dụ `CONNECT`) có quy tắc pseudo-header riêng; bảng này tập trung request HTTP thông thường. Không tự gán `:path` hoặc `:scheme` theo dạng GET cho mọi loại CONNECT.

### 10.2. Connection-specific fields

`Connection`, `Keep-Alive` và các thông tin hop-by-hop của HTTP/1.x **không được tự động mang nguyên xi qua HTTP/2/3**. Các phiên bản dùng quy tắc kết nối và framing riêng. `Transfer-Encoding: chunked` không dùng để chia response body ở HTTP/2/3; dữ liệu được phân đoạn bằng frames/streams.

Một trường hợp đặc biệt liên quan `TE` dành cho trailers có quy tắc riêng trong HTTP/2/3; đây không phải lý do để chuyển `Transfer-Encoding: chunked` sang HTTP/2. Khi thiết kế proxy, tuyệt đối không tùy tiện “copy tất cả headers” mà bỏ qua ngữ nghĩa hop-by-hop và quy tắc parser; sai lệch framing có thể dẫn tới request smuggling hoặc lỗi kết nối.

### 10.3. Nén header và nén body là hai lớp

```text
HTTP/1.1: header fields text ----> không có nén header tích hợp
HTTP/2:   header fields ---------> HPACK ----> HEADERS frames
HTTP/3:   header fields ---------> QPACK ----> HEADERS frames trên QUIC

Ở cả ba:
Representation body --[Content-Encoding: gzip/br nếu dùng]--> body bytes
```

Nén header **không thay đổi** `Content-Type` của JSON/PDF và không thay `Cache-Control`. Khi proxy biến đổi hoặc nén body, metadata như `Content-Encoding`, `Content-Length`, `ETag` và `Vary` phải phản ánh representation thực tế để cache và client hiểu đúng.

## 11. HTTP version được chọn như thế nào?

### 11.1. HTTPS với HTTP/1.1 và HTTP/2

Với HTTPS trên TCP/TLS, **ALPN (Application-Layer Protocol Negotiation)** trong TLS handshake có thể chọn protocol ứng dụng, ví dụ `h2` hoặc `http/1.1`, theo khả năng đôi bên. Nếu không thương lượng được HTTP/2 phù hợp, client/server có thể dùng HTTP/1.1 khi chính sách cho phép.

Điều quan trọng là version được thương lượng cho **chặng kết nối đó**, không tự bắt buộc mọi upstream của proxy dùng cùng version.

HTTP/2 cũng có cơ chế cleartext (thường gọi `h2c`) trong một số bối cảnh, nhưng **HTTPS với ALPN** là cách triển khai phổ biến trên web. Không khẳng định mọi HTTP/2 đều bắt buộc có TLS như một thuộc tính duy nhất của framing.

### 11.2. HTTP/3 và khả năng phát hiện server hỗ trợ

HTTP/3 sử dụng QUIC và định danh protocol tương ứng trong thương lượng bảo mật/kết nối. Client có thể biết khả năng HTTP/3 qua những cơ chế như **`Alt-Svc`** hoặc các thông tin DNS/endpoint phù hợp, tùy stack và cấu hình. Ví dụ response từ một chặng HTTP trước có thể quảng bá:

```http
Alt-Svc: h3=":443"; ma=86400
```

Header trên minh họa khả năng dùng HTTP/3 tại port 443 trong thời hạn quảng bá tương ứng. Nó **không phải lệnh buộc mọi client chuyển ngay sang HTTP/3** và không có nghĩa response chứa nó đã được gửi bằng HTTP/3. Client phải xét hỗ trợ, bảo mật, chính sách và tình trạng mạng trước khi chọn.

**Lưu ý:** Khi thử HTTP/3 bằng `curl`, binary cần được build với hỗ trợ HTTP/3/QUIC. Một số môi trường mặc định chỉ có HTTP/1.1 và HTTP/2. Không thể “bật UDP” trong ứng dụng Java HTTP/1.1 rồi mặc nhiên thành HTTP/3.

## 12. Một hành trình HTTP có thể dùng nhiều version cùng lúc

Giả sử browser yêu cầu một API công khai:

```mermaid
sequenceDiagram
    autonumber
    participant C as Browser
    participant E as CDN edge
    participant G as API gateway
    participant O as Origin service

    Note over C,E: Chặng 1: HTTP/3 trên QUIC
    C->>E: GET /v1/products/42
    Note over E,G: Chặng 2: HTTP/2 trên TLS/TCP
    E->>G: GET /v1/products/42
    Note over G,O: Chặng 3: HTTP/1.1 trên TCP
    G->>O: GET /v1/products/42
    O-->>G: HTTP/1.1 200 + JSON
    G-->>E: HTTP/2 :status=200 + JSON
    E-->>C: HTTP/3 :status=200 + JSON
```

**Ba kết nối/protocol chặng khác nhau** có thể phục vụ **một request–response logic** mà không đổi API semantics.

- Client chỉ biết HTTPS tới CDN, không nhất thiết biết cách CDN kết nối gateway.
- Gateway có thể giữ nguyên method/path/headers có ý nghĩa hoặc rewrite theo cấu hình; không được coi mọi header hop-by-hop là end-to-end.
- Origin có thể trả `200`, `404` hoặc `500`; status đó có thể được chuyển qua các chặng với framing riêng.
- Nếu CDN cache HIT, sơ đồ dừng tại CDN, không có mũi tên đến gateway/origin trong lượt này.
- Nếu gateway timeout, gateway có thể **tự tạo `504`**, dù connection browser → CDN vẫn hoạt động tốt.

Vì vậy DevTools hiển thị HTTP/3 ở một request **không chứng minh** Java application server ở origin đang chạy HTTP/3.

### 12.1. Kết nối và phiên người dùng

HTTP version, TCP/QUIC connection và session đăng nhập là các khái niệm tách nhau:

- Một HTTP/2/3 connection có thể chứa **nhiều request**.
- Một session cookie hoặc bearer token có thể được dùng ở **nhiều kết nối**, kể cả khi client đổi mạng hoặc load balancer chọn replica khác.
- Một connection pooling upstream từ gateway có thể phục vụ request của **nhiều người dùng**. IP/connection ID không phải identity.
- Client mất kết nối không tự động đăng xuất; session hết hạn cũng không buộc mọi connection đóng.

## 13. Version ảnh hưởng hiệu năng và lỗi như thế nào?

### 13.1. Một request có nhiều nguồn độ trễ

```text
Client
  -> DNS lookup nếu cần
  -> Establish transport/TLS/QUIC nếu chưa có connection
  -> Send HTTP request
  -> Proxy/gateway route, cache, auth
  -> Origin xử lý nghiệp vụ/database
  -> Receive first response bytes
  -> Receive complete response body
```

Nếu cần đánh giá hiệu năng, nên phân biệt:

- **DNS time:** thời gian tra tên khi có hoạt động DNS tương ứng.
- **Connect/handshake time:** thiết lập transport/TLS/QUIC, tùy có connection reuse hay không.
- **TTFB (time to first byte):** thời điểm nhận byte đầu tiên, bao gồm nhiều chặng và thời gian backend; không chỉ bằng thời gian query.
- **Total time:** đến khi nhận đủ response hoặc request kết thúc.
- **Upstream time:** thời gian gateway chờ origin, theo định nghĩa metric của gateway.

Version mới có thể cải thiện một phần chi phí **kết nối, nén header hoặc đa luồng**, nhưng không sửa được SQL chậm, lỗi authorization, cache key sai hay cách ứng dụng serialize body quá lớn.

### 13.2. Bảng xử lý lỗi theo lớp

| Hiện tượng | Có HTTP response? | Liên quan đến version/kết nối thế nào? |
| --- | --- | --- |
| DNS không phân giải được host | Thường không | Trước giao tiếp HTTP, không do `GET` hay status |
| TCP connect bị từ chối | Thường không | Chặng HTTP/1.x hoặc HTTP/2 trên TCP có thể thất bại |
| TLS certificate lỗi | Thường không | Thiết lập bảo mật, không phải status HTTP |
| UDP/QUIC bị chặn | Có thể không khi cố HTTP/3 | Có thể phải thử version khác nếu client hỗ trợ và policy cho phép |
| HTTP/2 stream reset | Không bảo đảm có response hoàn chỉnh | Lỗi ở stream/protocol, cần xem lý do và đã có side effect chưa |
| HTTP/3 stream/connection error | Không bảo đảm có response hoàn chỉnh | QUIC/HTTP/3 có error signaling riêng, không đồng nhất với `500` |
| `404 Not Found` | **Có** | Ngữ nghĩa status giống nhau giữa các version |
| `429 Too Many Requests` | **Có** | Quota/rate limit, không phải tên gọi một lỗi HTTP/2 |
| `502 Bad Gateway` | **Có** | Gateway gặp lỗi upstream, có thể là lỗi giữa hai version khác nhau |
| `504 Gateway Timeout` | **Có** | Gateway chờ upstream quá lâu; nguyên nhân có thể ở backend/transport |
| Body bị ngắt sau khi gửi `200` | Có thể đã nhận status và một phần body | Stream/kết nối lỗi sau khi response đã bắt đầu |

### 13.3. Timeout và retry không được quyết định chỉ theo version

Giả sử client gửi:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: order-demo-42

{"productId":42,"quantity":1}
```

Origin có thể commit đơn hàng nhưng response bị mất do connection reset hoặc timeout trên bất kỳ chặng nào. Việc client không thấy `201 Created` **không chứng minh** thao tác chưa xảy ra.

HTTP/2 multiplexing hay HTTP/3 QUIC streams **không tự làm `POST` trở nên idempotent**. Nếu API cho phép retry an toàn, nó cần chính sách idempotency key hoặc cơ chế đối soát tương ứng, giới hạn retry và deadline. Retry ở nhiều tầng (client, gateway, service) dễ nhân tải, đặc biệt khi backend quá tải.

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant O as Order origin
    participant D as Database

    C->>G: POST /v1/orders
    G->>O: Forward request
    O->>D: COMMIT order #123
    D-->>O: Đã ghi thành công
    Note over C,G: Lỗi connection / mất response
    O-->>G: 201 Created
    Note over C: Kết quả request chưa chắc được nhìn thấy
```

Không vẽ `G -->> C: 201` trong nhánh mà client đã mất kết nối trước khi nhận response. Vấn đề cốt lõi là **đảm bảo kết quả nghiệp vụ** chứ không phải “chọn HTTP/3 để không mất response”.

## 14. Ví dụ Java: chọn HTTP/1.1 hoặc đề xuất HTTP/2

Java `HttpClient` của JDK 17 có thể được cấu hình **ưu tiên HTTP/1.1 hoặc HTTP/2**. Nó không cung cấp lựa chọn HTTP/3 trong API chuẩn được minh họa ở đây. Nếu ứng dụng cần HTTP/3, phải chọn stack hỗ trợ và cấu hình hạ tầng phù hợp, không thể chỉ thay enum ở ví dụ này.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class HttpVersionDemo {

    static void fetch(String url, HttpClient.Version preferredVersion)
            throws IOException, InterruptedException {

        HttpClient client = HttpClient.newBuilder()
            .version(preferredVersion)
            .connectTimeout(Duration.ofSeconds(3))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create(url))
            .timeout(Duration.ofSeconds(5))
            .header("Accept", "application/json")
            .GET()
            .build();

        HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString());

        System.out.println("Preferred: " + preferredVersion);
        System.out.println("Negotiated: " + response.version());
        System.out.println("HTTP status: " + response.statusCode());
        System.out.println("Content-Type: " +
            response.headers()
                .firstValue("Content-Type")
                .orElse("(absent)"));
        System.out.println("Body: " + response.body());
    }

    public static void main(String[] args) throws Exception {
        // Đổi thành endpoint HTTPS thật mà bạn được phép thử.
        String url = "https://api.example.test/v1/products/42";
        fetch(url, HttpClient.Version.HTTP_1_1);
        fetch(url, HttpClient.Version.HTTP_2);
    }
}
```

Điểm học được:

1. `HttpClient.Version.HTTP_1_1` yêu cầu dùng HTTP/1.1 trong ngữ cảnh phù hợp.
2. `HttpClient.Version.HTTP_2` là **version ưu tiên/yêu cầu**, nhưng protocol dùng thực tế còn tùy khả năng server, TLS/ALPN, proxy và môi trường; có thể fallback theo cơ chế JDK.
3. `response.version()` cho biết **version của response mà Java client nhìn thấy**, không tự chứng minh các chặng proxy → origin cũng dùng version ấy.
4. `statusCode()` có cùng ý nghĩa với `200`/`404`/`503` dù response version khác.
5. `Redirect.NEVER` không tự động theo `3xx`, giúp quan sát response redirect đầu tiên. Nếu dùng chính sách follow redirect khác, cần xem method và credentials của request mới.
6. `BodyHandlers.ofString()` nhận body dưới dạng chuỗi; **không tự validate JSON schema**. Ở production cần parse, kiểm tra status và giới hạn body phù hợp.
7. `connectTimeout` và request timeout không bảo đảm origin chưa làm việc nếu client timeout; đó là lý do cần idempotency cho tác vụ ghi.

Nếu chạy thử với `api.example.test` mà không có máy chủ thực tế, sẽ gặp lỗi DNS/kết nối; đó **không phải** bài test cho thấy HTTP/1.1 hay HTTP/2 hoạt động hay thất bại. Hãy thay bằng endpoint hợp lệ trong môi trường của bạn.

## 15. Thực hành bằng curl: quan sát chặng client

`curl` cho phép yêu cầu hoặc ưu tiên những phiên bản nhất định. **Trước tiên hãy kiểm tra binary hỗ trợ gì**, vì HTTP/2 và nhất là HTTP/3 phụ thuộc vào cách `curl` được build.

```bash
# Xem tính năng, TLS backend và protocol được curl hỗ trợ
curl --version

# Thử HTTP/1.0
curl --verbose --http1.0 https://api.example.test/v1/products/42

# Thử HTTP/1.1
curl --verbose --http1.1 https://api.example.test/v1/products/42

# Thử HTTP/2 nếu curl hỗ trợ
curl --verbose --http2 https://api.example.test/v1/products/42

# Thử HTTP/3 nếu curl hỗ trợ QUIC/HTTP3
curl --verbose --http3 https://api.example.test/v1/products/42
```

Các host `*.example.test` là **tên minh họa**. Thay bằng endpoint cho phép kiểm tra; không giả định các lệnh sẽ trả kết quả nếu host không tồn tại.

Một cách in version mà `curl` quan sát (với bản curl hỗ trợ biến format này):

```bash
curl --silent --show-error --output /dev/null \
  --write-out 'status=%{http_code} version=%{http_version}\n' \
  --http2 https://api.example.test/v1/products/42
```

**Cách diễn giải quan trọng:**

- `--http2` không nên được hiểu là **bằng chứng server bắt buộc phục vụ HTTP/2** trong mọi tình huống; hãy xem kết quả negotiation mà công cụ in ra.
- `--http3` phụ thuộc build và mạng; ở một số cấu hình curl có thể thử version khác khi HTTP/3 không thiết lập được. Để thử nghiệm bắt buộc chỉ HTTP/3 khi được hỗ trợ, có thể sử dụng chế độ `--http3-only` và đọc thông báo lỗi thực tế.
- `--verbose` có thể hiển thị ALPN, kết nối, request headers và status của **chặng curl giao tiếp**; nó không cho biết chắc protocol của CDN → gateway → origin.
- Không chia sẻ output chứa `Authorization`, session cookie, API keys hoặc dữ liệu cá nhân.

### 15.1. Kiểm tra không chỉ version mà còn semantic response

```bash
# Xem status + headers + body
curl --include \
  --header 'Accept: application/json' \
  https://api.example.test/v1/products/42

# Quan sát conditional GET (giả sử ETag phù hợp)
curl --include \
  --header 'If-None-Match: "product42-v7"' \
  https://api.example.test/v1/products/42

# Kiểm tra redirect theo bước; chỉ tự theo khi thêm --location
curl --include https://api.example.test/old-path
curl --include --location https://api.example.test/old-path
```

Thay đổi HTTP version không làm `304` có body, cũng không khiến mọi redirect giữ nguyên method. **Semantics vẫn phải được đọc độc lập với thông tin kết nối.**

### 15.2. Dùng Developer Tools

Trong Network tab của trình duyệt, cột Protocol (nếu có) có thể hiển thị `http/1.1`, `h2`, `h3` hoặc ký hiệu tương đương. Đây thường là version của **chặng browser ↔ server/edge** theo ngữ cảnh công cụ. Nếu request được browser cache hoặc Service Worker đáp ứng, cách hiển thị có thể khác; cần kiểm tra thông tin transfer/cache và tránh suy ra một connection mới đã được mở.

Để biết origin nhận version nào, cần log/config của origin hoặc proxy upstream, ví dụ access log tại gateway/origin ghi protocol của chặng tương ứng.

## 16. Chọn version theo mục tiêu vận hành

Không có lựa chọn “HTTP/3 cho tất cả” phù hợp mọi hệ thống. Khi triển khai một API, hãy xác định **yêu cầu ứng dụng** và **tầng thực sự kiểm soát protocol**.

| Bối cảnh | Hướng xem xét |
| --- | --- |
| API legacy chỉ có HTTP/1.1, đang hoạt động ổn định | Có thể giữ origin HTTP/1.1, đặt gateway/edge hỗ trợ HTTP/2/3 nếu có lợi |
| Website tải nhiều static assets | Tối ưu cache/CDN/asset fingerprint, sau đó đo tác động multiplexing và header compression |
| Client mobile trên mạng hay thay đổi/mất gói | Đánh giá hỗ trợ HTTP/3 ở edge, connection migration và lợi ích QUIC thực đo được |
| Hệ thống server-to-server trong mạng nội bộ ổn định | HTTP/2 hoặc HTTP/1.1 đều có thể phù hợp tùy thư viện, pooling, observability và khả năng upstream |
| Service streaming lớn | Cần quan tâm streaming, flow control, cancellation, backpressure, không chỉ tên version |
| Dịch vụ có POST thanh toán/đơn hàng | Ưu tiên hợp đồng idempotency, timeout/retry và transaction đúng; version không thay thế tính an toàn |
| Dịch vụ có nhiều tầng proxy | Lập bảng **HTTP version cho từng chặng**, TLS termination, header transform và timeout |
| Bảo mật/tương thích | Kiểm tra certificate/TLS/ALPN, UDP/QUIC policy, WAF, middlebox, khả năng fallback và metrics |

### 16.1. Những metric nên quan sát

- **Protocol distribution:** tỷ lệ request theo HTTP/1.1, h2, h3 trên **chặng được đo**.
- **Connection and handshake latency:** chặng nào mất thời gian thiết lập nhiều nhất.
- **TTFB, total response time:** đo tác động với trải nghiệm thật.
- **Retry/fallback/connection error rate:** xem version mới có cải thiện hay gây lỗi trên mạng nhất định.
- **Cache HIT/MISS:** tránh nhầm tác động nâng version với tác động cache.
- **Upstream time, backend queue, database latency:** xác định điểm nghẽn ở ứng dụng thay vì đổ cho transport.
- **Error and cancellation rate:** phân biệt HTTP `4xx`/`5xx` với network failures/stream resets.

Nên đo **trước và sau thay đổi**, theo môi trường và loại request. Không suy từ kết quả của một trang/lần gọi sang mọi API.

## 17. Các nhầm lẫn phổ biến

- **“HTTP/2 và HTTP/3 đổi ý nghĩa `GET`/`POST`.”** Không. Semantics của method/status/representation được giữ; cách truyền thay đổi.
- **“HTTP/2 chỉ là HTTP/1.1 có thêm `Connection: keep-alive`.”** Không. HTTP/2 có binary framing, streams, multiplexing và HPACK.
- **“HTTP/1.1 không bao giờ tái sử dụng kết nối.”** Sai. Persistent connection là mặc định phù hợp của HTTP/1.1.
- **“HTTP/1.0 tuyệt đối không có keep-alive.”** Có triển khai/mở rộng tương thích; tuy nhiên không phải persistent-by-default như HTTP/1.1.
- **“Pipelining HTTP/1.1 giống multiplexing HTTP/2.”** Sai. Response pipeline phải giữ thứ tự; HTTP/2 streams có thể xen kẽ.
- **“HTTP/2 dùng QUIC/UDP.”** Sai. HTTP/2 phổ biến dùng TCP, còn HTTP/3 dùng QUIC qua UDP.
- **“HTTP/2 không có HOL blocking ở bất kỳ tầng nào.”** Sai. Mất packet TCP có thể chặn dữ liệu từ nhiều streams.
- **“HTTP/3 giải quyết mọi độ trễ.”** Không. Nó không làm database, CPU, queue và congestion hết chậm.
- **“HPACK/QPACK chính là `gzip` cho JSON.”** Không. Chúng nén header metadata; `Content-Encoding` nén representation/body.
- **“Dùng HTTP/3 thì không cần TLS.”** Không. QUIC tích hợp TLS 1.3 để bảo mật.
- **“Mọi HTTP/2 đều buộc phải là HTTPS.”** Không tuyệt đối; có cơ chế cleartext trong một số ngữ cảnh, dù HTTPS phổ biến trên web.
- **“HTTP/3 browser đồng nghĩa HTTP/3 tới Java origin.”** Không. Proxy/CDN có thể chuyển version trên từng chặng.
- **“`Transfer-Encoding: chunked` của HTTP/1.1 gửi nguyên sang HTTP/2.”** Không. HTTP/2/3 có framing riêng.
- **“Status `504` nghĩa là QUIC bị timeout.”** Không. `504` là HTTP response gateway timeout; QUIC lỗi có thể chưa có response.
- **“Đổi version làm `POST` có thể retry tự do.”** Không. Idempotency là yêu cầu semantics/nghiệp vụ, không phải phần thưởng của multiplexing.
- **“`no-cache` nghĩa là không lưu.”** Không. Nó yêu cầu kiểm tra lại trước khi dùng bản cache.
- **“Một connection tương ứng một HTTP request hoặc một user.”** Không. Có connection reuse/multiplexing và session người dùng độc lập.

## 18. Tình huống tự kiểm tra

**Tình huống A.** API nhận `GET /v1/products/42` qua HTTP/1.1 rồi được chuyển sang HTTP/2 ở một chặng khác. Ý nghĩa của `GET` và `404 Not Found` có thay đổi không? Trường nào thay cho HTTP/1.1 request line?

**Tình huống B.** Hai request `GET /slow` và `GET /fast` gửi pipeline trên cùng connection HTTP/1.1. Vì sao response `/fast` có thể bị giữ lại dù xử lý xong trước?

**Tình huống C.** Một trình duyệt mở HTTP/2 connection để tải nhiều ảnh. Khi một TCP packet bị mất, tại sao các HTTP/2 streams khác cũng có thể bị chậm?

**Tình huống D.** Khi cùng hiện tượng mất gói xuất hiện trên HTTP/3, điều gì khác ở mức QUIC streams? HTTP/3 có bảo đảm request không bị chậm nữa không?

**Tình huống E.** Reverse proxy nhận HTTP/3 từ browser rồi gọi HTTP/1.1 tới origin. Ai phải chuyển đổi framing, và có được chuyển `Transfer-Encoding: chunked` sang browser dưới dạng HTTP/3 field y nguyên không?

**Tình huống F.** Client thấy `200 OK` trong DevTools và “Protocol: h3”; origin không có log request tương ứng. Có nhất thiết origin bị lỗi log không?

**Tình huống G.** CDN revalidate bằng `If-None-Match` và origin trả `304`. Ở chặng ngoài, browser có thể nhận `200` cùng JSON không? Vì sao?

**Tình huống H.** Java `HttpClient` được cấu hình `Version.HTTP_2` nhưng `response.version()` cho thấy HTTP/1.1. Có phải request sai ngữ nghĩa? Cần xem gì?

**Tình huống I.** Client thấy `504 Gateway Timeout` khi gọi `POST /v1/orders`; backend đã commit đơn. HTTP/3 có ngăn được việc tạo trùng khi retry không?

**Tình huống J.** Một response có `Accept-Encoding: gzip, br` trong request và `Content-Encoding: br` ở response. Điều này liên quan HPACK/QPACK hay nén nội dung? Trong HTTP/1.1, HTTP/2 và HTTP/3, body encoding có thể mang cùng ý nghĩa không?

**Tình huống K.** Một hệ thống có browser ↔ CDN bằng HTTP/3, CDN ↔ gateway bằng HTTP/2 và gateway ↔ origin bằng HTTP/1.1. Hãy đếm số **version trên các chặng** và cho biết vì sao chỉ nhìn access log ở origin chưa đủ để kết luận browser dùng version nào.

**Tình huống L.** Mạng chặn UDP/QUIC nhưng cho phép TCP/TLS. HTTP/3 chắc chắn phải hoạt động không? Nếu client hỗ trợ fallback, cách nhận biết version thực tế là gì?

### Gợi ý đáp án

1. **A:** Semantics của `GET`/`404` không đổi. HTTP/2 dùng `:method`, `:scheme`, `:authority`, `:path` và `:status` theo cấu trúc framed message.
2. **B:** Pipelining HTTP/1.1 yêu cầu response trên cùng kết nối được trả theo thứ tự request; `/slow` đứng trước nên giữ response sau.
3. **C:** HTTP/2 multiplex trên một TCP byte stream; gói mất làm TCP chờ phục hồi phần byte bị thiếu trước khi cung cấp dữ liệu sau cho nhiều streams.
4. **D:** QUIC có stream độc lập hơn, nên mất dữ liệu stream A không bắt buộc giữ lại dữ liệu stream B đã nhận. Nhưng congestion, flow control và backend chậm vẫn có thể ảnh hưởng.
5. **E:** Reverse proxy/gateway HTTP-aware chuyển biểu diễn thông điệp giữa các chặng, không copy nguyên HTTP/1.1 chunked header vào HTTP/3.
6. **F:** Không nhất thiết. CDN có thể trả từ cache HIT; `h3` là version browser ↔ CDN, không chứng minh origin đã chạy.
7. **G:** Có. Shared cache có thể dùng body đã lưu khi origin xác nhận `304` không có body, rồi trả `200` cho client không gửi điều kiện.
8. **H:** Có thể là fallback do server/proxy/TLS ALPN/stack hỗ trợ; request `GET` vẫn có ngữ nghĩa bình thường. Xem config và version được thương lượng.
9. **I:** Không. Server có thể commit trước khi response bị mất; retry cần idempotency key/đối soát và policy an toàn.
10. **J:** Đây là nén **representation/body** bằng Brotli; HPACK/QPACK nén HTTP header fields. `Content-Encoding` giữ ý nghĩa tương ứng qua các version.
11. **K:** Có ba chặng với ba version khác nhau. Origin chỉ quan sát HTTP/1.1 chặng gateway → origin; cần log/client tools ở từng chặng để xác minh đầy đủ.
12. **L:** Không chắc HTTP/3 hoạt động nếu UDP/QUIC bị chặn. Client có thể chọn HTTP/2 hoặc HTTP/1.1 nếu policy hỗ trợ; quan sát qua log, DevTools hoặc `response.version()`/`curl` ở chặng đang đo.

---

**Ghi nhớ:** HTTP/1.0, HTTP/1.1, HTTP/2 và HTTP/3 chia sẻ **ngữ nghĩa HTTP** về URL, method, status, fields và representation, nhưng khác biệt sâu sắc về **framing, connection và transport**: HTTP/1.0 thường mỗi connection một request, HTTP/1.1 mặc định tái sử dụng connection, HTTP/2 dùng binary frames và multiplex streams trên TCP, còn HTTP/3 dùng QUIC/UDP với stream transport độc lập hơn và QPACK. Khi đọc request–response, hãy tách **kết quả nghiệp vụ** khỏi **cách byte được truyền**, xác định protocol **từng chặng**, và không dùng version để thay thế kiểm tra cache, redirect, content negotiation, idempotency hay nguyên nhân lỗi truyền tải.
