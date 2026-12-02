# HTTP/2: khung nhị phân, luồng và ghép nhiều luồng trên kết nối

Một trình duyệt có thể đồng thời tải danh sách sản phẩm, thông báo và ảnh qua **một HTTP/2 connection**. Response cho ảnh nhỏ có thể hoàn tất trước response của API truy vấn chậm, dù request ảnh được gửi sau. Điều đó không có nghĩa HTTP/2 đã thay đổi ý nghĩa của `GET`, `200 OK` hay JSON. Thay đổi quan trọng nằm ở **cách biểu diễn thông điệp thành các khung nhị phân (binary frames)** và **cách ghép nhiều luồng (multiplexing) trên cùng một kết nối**.

Trong HTTP/1.1, client thường dùng lại TCP connection cho nhiều request **nối tiếp**, hoặc có thể gửi *pipelining* nhưng response trên cùng kết nối **phải theo thứ tự request**. HTTP/2 đưa vào khái niệm **stream identifier** để phân biệt từng request–response và cho phép các frame của các stream khác nhau xen kẽ. HTTP/2 vì thế xử lý được một dạng *head-of-line blocking* ở tầng HTTP, nhưng nó **vẫn chạy trên TCP** và còn chịu những giới hạn của transport, flow control và năng lực xử lý server.

Bài thuộc chương **Kết nối và phiên bản** trong module **HTTP request–response fundamentals**. Chúng ta sẽ đọc từ URL/method/header/body/status cho đến cấu trúc frame, stream, HPACK, điều khiển luồng, timeout, proxy, cache và công cụ Java/`curl`. Mục tiêu là hiểu **một request HTTP vẫn giữ ngữ nghĩa cũ nhưng được truyền và quan sát khác đi thế nào qua HTTP/2**.

## 1. Mục tiêu và bản đồ khái niệm

Sau bài này, bạn có thể:

1. Phân biệt **request logic**, **HTTP/2 stream**, **binary frame** và **TCP/TLS connection**.
2. Giải thích cấu trúc **9-byte frame header**, stream ID, loại frame và các cờ như `END_STREAM`, `END_HEADERS`.
3. Đọc request–response HTTP/2 với **pseudo-header fields** `:method`, `:scheme`, `:authority`, `:path` và `:status`.
4. Mô tả multiplexing, thứ tự các frame trong **mỗi stream**, và vì sao các response có thể hoàn tất **khác thứ tự request**.
5. Hiểu **HPACK** để nén header fields, **flow control** trên stream/connection và khác biệt với **TCP congestion control**.
6. Phân biệt HTTP/1.1 pipelining HOL, HTTP/2 TCP-level HOL và HTTP/3 QUIC stream behavior.
7. Xử lý đúng trường hợp proxy đổi HTTP version, cache/revalidation, redirect, content negotiation và lỗi `RST_STREAM`/`GOAWAY`.
8. Dùng **Java 17 `HttpClient`**, `curl` và browser DevTools để kiểm tra version quan sát được mà không suy đoán các chặng upstream.

### Mô hình bốn tầng

```mermaid
flowchart TB
    A["HTTP semantics\nURL, method, status, headers, body"] --> B["HTTP/2 message mapping\nPseudo-headers, header sections, DATA"]
    B --> C["HTTP/2 binary framing\nHEADERS, DATA, SETTINGS, ..."]
    C --> D["Streams và multiplexing\nNhiều request–response trên một connection"]
    D --> E["TCP connection\nTLS phổ biến với HTTPS"]
```

- **Semantics:** `GET` là request đọc tài nguyên; `404` có ý nghĩa không tìm thấy; `Cache-Control` điều khiển cache.
- **Message mapping:** các thành phần của request/response được chuyển thành các header fields và body trên stream.
- **Frame:** đơn vị truyền nhị phân với header và payload; một HTTP message có thể dùng **nhiều frames**.
- **Stream:** chuỗi hai chiều có định danh riêng; thông thường **mỗi HTTP request–response thuộc một stream**.
- **Connection:** một kết nối HTTP/2 gồm nhiều streams, thường đi trên **một TCP connection** và TLS nếu là HTTPS.

**Không phải** một frame = một HTTP request, một stream = một TCP socket, hay một TCP connection = một user session.

## 2. Giữ nguyên ngữ nghĩa HTTP, thay đổi biểu diễn trên đường truyền

Giả sử client muốn lấy chi tiết sản phẩm:

```text
https://api.example.test/v1/products/42?locale=vi
```

Ở dạng HTTP/1.1 để dễ học thông điệp:

```http
GET /v1/products/42?locale=vi HTTP/1.1
Host: api.example.test
Accept: application/json
Accept-Language: vi

```

Response HTTP/1.1 tương ứng:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Cache-Control: public, max-age=60
ETag: "product42-v7"
Vary: Accept-Language

{"id":42,"name":"Bình giữ nhiệt"}
```

Nếu chặng client → endpoint dùng HTTP/2, **semantics tương đương** vẫn tồn tại, nhưng nó không gửi nguyên dòng mở đầu `GET ... HTTP/1.1` hoặc status line `HTTP/1.1 200 OK` trên TCP. Thay vào đó, HTTP/2 biểu diễn chúng bằng **pseudo-header fields** và các **HEADERS/DATA frames**.

| Câu hỏi | HTTP semantics không đổi |
| --- | --- |
| Đang hỏi tài nguyên nào? | URI có scheme, authority, path và query |
| Thao tác nào? | `GET`, `HEAD`, `POST`, `PUT`, `DELETE`... |
| Client muốn response kiểu gì? | `Accept`, `Accept-Language`, `Accept-Encoding` |
| Server trả kết quả gì? | `200`, `201`, `304`, `401`, `404`, `429`, `502`, `504`... |
| Body là gì? | JSON, PDF, HTML, bytes streaming... được mô tả bằng `Content-Type` và metadata |
| Có cache được không? | `Cache-Control`, `ETag`, `Vary`, `Age` và quy tắc HTTP cache |
| Có redirect không? | `3xx` và `Location`, client có thể tạo request mới |

**Điểm mới** không nằm ở cách viết business endpoint. Nó nằm ở **cách chuyển thông điệp qua nhiều stream của một connection**.

## 3. Binary framing: HTTP/2 truyền frame thay vì văn bản HTTP/1.1

HTTP/2 định nghĩa một **binary framing layer**. Mỗi frame có phần **header dài 9 byte**, sau đó là payload với độ dài ghi trong header.

```text
+-----------------------------------------------+
| Length (24 bits)                              |
+---------------+---------------+---------------+
| Type (8 bits) | Flags (8 bits)| R (1 bit)     |
+---------------+---------------+---------------+
| Stream Identifier (31 bits)                    |
+-----------------------------------------------+
|                 Frame Payload                  |
|                 (Length bytes)                 |
+-----------------------------------------------+

Tổng kích thước frame = 9 bytes header + Length bytes payload.
```

Sơ đồ trên là **mô hình khái niệm**; trên wire, trường `R` là một bit dự trữ nằm cùng phần 32-bit của stream identifier, không phải một byte độc lập.

### 3.1. Ý nghĩa các trường trong frame header

| Trường | Kích thước | Ý nghĩa |
| --- | --- | --- |
| **Length** | 24 bit | Số **byte payload** của frame, không tính 9 byte header |
| **Type** | 8 bit | Loại frame, ví dụ `DATA`, `HEADERS`, `SETTINGS` |
| **Flags** | 8 bit | Ý nghĩa tùy loại frame, ví dụ `END_STREAM` hoặc `END_HEADERS` |
| **R** | 1 bit | Bit dự trữ theo quy tắc giao thức |
| **Stream Identifier** | 31 bit | Stream mà frame thuộc về; **0** dùng cho một số frame ở mức connection |
| **Payload** | Theo Length | Dữ liệu, fragment của header block, cấu hình hoặc thông tin control... |

Kích thước payload tối đa mặc định mỗi frame là **16.384 byte** (được điều chỉnh qua `SETTINGS_MAX_FRAME_SIZE` trong khoảng được giao thức cho phép). Vì vậy một response JSON vài chục KB có thể được chia thành **nhiều DATA frames**, chứ không phải một DATA frame duy nhất.

### 3.2. Không nhầm binary với mã hóa dữ liệu nghiệp vụ

HTTP/2 **framing là nhị phân**, nhưng body của API vẫn có thể là UTF-8 JSON, HTML, ảnh JPEG hoặc file PDF. Binary framing không tự động biến JSON thành Protocol Buffers, cũng không tự nén body.

Ví dụ:

```text
HTTP/2 frame:
  Type       = DATA
  Stream ID  = 1
  Payload    = bytes của {"id":42}

HTTP response field:
  content-type = application/json

=> JSON vẫn là JSON; frame chỉ chuyên chở bytes.
```

Nếu server dùng `Content-Encoding: gzip`, đó là **nén representation/body**, hoàn toàn khác binary framing và khác HPACK nén header fields.

## 4. Các loại frame quan trọng

HTTP/2 có nhiều frame types. Người mới không cần thuộc mọi mã số, nhưng nên biết **frame nào mang message content, frame nào quản lý connection/stream**.

| Frame | Vai trò | Stream ID / lưu ý |
| --- | --- | --- |
| **DATA** | Mang bytes của request/response body | Trên một stream, có thể chia nhiều frame |
| **HEADERS** | Mở/tiếp tục header section chứa fields, kể cả pseudo-headers | Gắn với stream; có thể kết thúc header block ngay hoặc nối bằng CONTINUATION |
| **CONTINUATION** | Mang phần tiếp của một header block | Phải nối tiếp đúng chuỗi header block theo quy tắc framing |
| **SETTINGS** | Trao đổi cấu hình connection | Trên stream **0**; có ACK theo quy tắc |
| **WINDOW_UPDATE** | Tăng hạn mức flow-control window | Có thể áp cho stream cụ thể hoặc connection (stream 0) |
| **RST_STREAM** | Báo một stream bị hủy/không thể tiếp tục | **Không tự đóng toàn bộ connection** |
| **PING** | Kiểm tra khả năng phản hồi/đo vòng khứ hồi connection | Trên stream **0**, có ACK |
| **GOAWAY** | Thông báo đang kết thúc/không nhận thêm stream mới trên connection | Trên stream **0**, hỗ trợ graceful shutdown/retry |
| **PUSH_PROMISE** | Dành cho cơ chế server push lịch sử | Tính năng tùy chọn, hiện ít được browser hỗ trợ và không nên phụ thuộc |
| **PRIORITY** | Cơ chế ưu tiên theo mô hình cũ | Mô hình ưu tiên ban đầu đã được cập nhật/deprecate ở tiêu chuẩn mở rộng; không xem là đảm bảo scheduling |

Tên frame nói về **giao thức**, không đồng nghĩa một HTTP status. Ví dụ, `RST_STREAM` không phải response `500`; `GOAWAY` không phải `503`.

### 4.1. Điều khiển trên stream 0

**Stream ID = 0** dành cho thông tin **cấp connection**, chẳng hạn `SETTINGS`, `PING` và `GOAWAY`. Không gửi request `GET` hay `DATA` của một HTTP message thông thường lên stream 0.

### 4.2. Một frame không nhất thiết là một message

Một response có thể đi qua:

```text
Stream 1:
  HEADERS  (:status=200, content-type=application/json)
  DATA     (bytes phần 1)
  DATA     (bytes phần 2)
  DATA     (bytes phần 3, END_STREAM)

=> Một final response HTTP logic, nhiều HTTP/2 frames.
```

Tương tự, một HEADERS frame có thể chỉ chứa **một phần header block**; khi chưa hoàn chỉnh, nó được nối bằng CONTINUATION frames trước khi có thể xử lý header section đó.

## 5. Stream là gì? Định danh và vòng đời

Một **HTTP/2 stream** là chuỗi logic **hai chiều** các frames giữa client và server trong cùng connection. Đối với thông điệp HTTP thông thường, client dùng stream để gửi request và server dùng **cùng stream ID** để trả response.

### 5.1. Stream ID

- Stream IDs có giá trị dương, 31 bit; **ID = 0 không đại diện cho HTTP request**.
- Trong mô hình HTTP/2 truyền thống, stream do **client mở** mang **ID lẻ** (1, 3, 5, ...).
- Stream do **server mở** mang **ID chẵn** trong trường hợp được phép, gắn với server push lịch sử.
- IDs mới phải tiến triển theo quy tắc tăng thích hợp; **không tái sử dụng một stream ID đã dùng trên cùng connection**.
- Một connection có thể quản lý nhiều streams ở những trạng thái khác nhau, nhưng **không đồng nghĩa số stream đồng thời là vô hạn**.

Ví dụ ba requests từ client:

```text
TCP/TLS connection A
  Stream 1 -> GET /v1/products/42
  Stream 3 -> GET /v1/products/43
  Stream 5 -> GET /v1/notifications

Các stream là các giao dịch logic riêng, cùng dùng connection A.
```

**Số stream ID không phải số tài khoản, transaction ID nghiệp vụ hay giá trị request ID đưa vào log.** Với proxy, HTTP/2 stream ID có thể thay đổi khi request được chuyển sang connection khác.

### 5.2. Vòng đời stream

HTTP/2 có các trạng thái stream tiêu biểu: **idle**, **open**, **half-closed (local)**, **half-closed (remote)**, **closed**. Một số trạng thái **reserved** liên quan server push tùy chọn. Đây là trạng thái giao thức, không phải user session.

```mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> Open: HEADERS mở stream
    Open --> HalfClosedLocal: Client gửi END_STREAM
    Open --> HalfClosedRemote: Peer gửi END_STREAM
    HalfClosedLocal --> Closed: Server kết thúc chiều response
    HalfClosedRemote --> Closed: Client kết thúc chiều request
    Open --> Closed: RST_STREAM / lỗi phù hợp
    Closed --> [*]
```

Sơ đồ này **giản lược theo tình huống request–response thông thường**, không mô tả mọi chuyển trạng thái và ngoại lệ của server push. Những điểm cốt lõi:

1. Client có thể **kết thúc chiều gửi request** nhưng vẫn chờ response.
2. Server có thể kết thúc **chiều response** mà không phải đóng toàn bộ TCP connection.
3. Một stream có thể đóng trong khi **các stream khác trên cùng connection vẫn đang hoạt động**.

### 5.3. END_STREAM khác END_HEADERS

Đây là hai cờ rất dễ nhầm:

- **`END_HEADERS`**: **header block** hiện tại đã đầy đủ; không cần CONTINUATION thêm cho block đó.
- **`END_STREAM`**: phía gửi đã **kết thúc stream ở chiều của mình** theo cơ chế thông điệp.
- Một HEADERS frame có thể mang **cả hai cờ** nếu request không có body và header block đã hoàn chỉnh.
- Một response có body có thể có `END_HEADERS` ở HEADERS, rồi DATA frames, với `END_STREAM` ở DATA cuối.
- Một response có **trailers** có thể gửi HEADERS bổ sung ở cuối và đánh dấu kết thúc stream ở đó theo quy tắc.

```text
Ví dụ GET không có request body:
  Client stream 1:
    HEADERS [END_HEADERS, END_STREAM]  GET /v1/products/42

Ví dụ response có JSON body:
  Server stream 1:
    HEADERS [END_HEADERS]              :status=200
    DATA                               body part A
    DATA [END_STREAM]                  body part B

Ví dụ response không có body:
  Server stream 3:
    HEADERS [END_HEADERS, END_STREAM]  :status=204
```

**Kết thúc header block không có nghĩa request/response đã kết thúc.** Client phải đọc stream framing đúng để nhận đủ body.

## 6. Pseudo-header fields: thay request line và status line

HTTP/2 không truyền HTTP/1.1 start line như `GET /path HTTP/1.1`. Thay vào đó, các thành phần của request/response được biểu diễn bằng **pseudo-header fields** bắt đầu bằng dấu `:`.

### 6.1. HTTP/1.1 request và HTTP/2 tương đương

Dạng HTTP/1.1:

```http
GET /v1/products/42?locale=vi HTTP/1.1
Host: api.example.test
Accept: application/json
Accept-Language: vi

```

Mô tả **logic** của header section HTTP/2:

```text
:method         GET
:scheme         https
:authority      api.example.test
:path           /v1/products/42?locale=vi
accept          application/json
accept-language vi
```

Đây là **bảng field để học**, không phải văn bản nguyên xi trên wire. Trên đường truyền, header section được nén/biểu diễn qua **HPACK** rồi đưa vào **HEADERS/CONTINUATION frames**.

### 6.2. HTTP/2 response

HTTP/1.1:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60

{"id":42}
```

Mô hình HTTP/2:

```text
Stream 1, response:
  HEADERS:
    :status        200
    content-type   application/json
    cache-control  public, max-age=60
  DATA:
    {"id":42}
  END_STREAM
```

`:status` chứa **mã số HTTP**, không có reason phrase `OK` trên wire như status line HTTP/1.1. Dữ liệu JSON vẫn là body bình thường.

### 6.3. Những quy tắc pseudo-header cần biết

- Pseudo-header fields phải tuân thủ cú pháp và vị trí được quy định; chúng **không phải** custom headers tùy ý.
- Request thông thường dùng `:method`, `:scheme`, `:authority` và `:path`; có **quy tắc đặc biệt cho CONNECT** và những dạng request được giao thức xác định.
- Response dùng `:status`.
- Tên các HTTP header fields trong HTTP/2 phải ở dạng **chữ thường** trên wire. Ví dụ `content-type`, không phải `Content-Type` ở biểu diễn field thực tế.
- `:authority` thường đảm nhiệm thông tin authority mà HTTP/1.1 thể hiện qua `Host` trong request thông thường; proxy phải bảo toàn/chuẩn hóa nhất quán khi chuyển đổi.
- Header fields không hợp lệ hoặc pseudo-headers sai quy tắc phải được xử lý theo giao thức, **không lờ đi để cố route request**.

### 6.4. Connection-specific fields không được mang qua HTTP/2

Những header fields kiểu connection-specific của HTTP/1.x như sau **không hợp lệ trong thông điệp HTTP/2 thông thường**:

```http
Connection: keep-alive
Connection: close
Keep-Alive: timeout=30
Proxy-Connection: keep-alive
Transfer-Encoding: chunked
Upgrade: h2c
```

Danh sách trên chỉ minh họa **field không được chuyển nguyên xi sang HTTP/2**; nó không phải request hợp lệ để gửi trong HTTP/2. Với `TE` có quy tắc ngoại lệ **`TE: trailers`** khi phù hợp, nhưng điều này **không** cho phép gửi `Transfer-Encoding: chunked`.

Trong HTTP/2, body được phân đoạn bằng **DATA frames và END_STREAM**, không dùng chunked transfer coding của HTTP/1.1. Việc copy bừa bãi hop-by-hop headers khi chuyển đổi giữa proxy và origin có thể gây lỗi framing, desynchronization và vấn đề bảo mật.

## 7. Multiplexing: xen kẽ frames của nhiều streams

Đây là điểm mạnh chính của HTTP/2. Client mở một connection và có thể gửi các request trên **nhiều streams**, server đáp lại trên các stream tương ứng. Các frame từ những streams khác nhau **có thể xen kẽ** khi tuân thủ quy tắc framing.

### 7.1. Ví dụ ba GET cùng lúc

```mermaid
sequenceDiagram
    autonumber
    participant C as HTTP/2 client
    participant S as HTTP/2 server

    Note over C,S: Một TCP/TLS connection A
    C->>S: Stream 1 HEADERS: GET /slow
    C->>S: Stream 3 HEADERS: GET /fast
    C->>S: Stream 5 HEADERS: GET /image
    S-->>C: Stream 3 HEADERS: :status=200
    S-->>C: Stream 3 DATA: body + END_STREAM
    S-->>C: Stream 5 HEADERS: :status=200
    S-->>C: Stream 5 DATA: body + END_STREAM
    S-->>C: Stream 1 HEADERS: :status=200
    S-->>C: Stream 1 DATA: body + END_STREAM
    Note over C,S: Stream 3 kết thúc trước stream 1 dù được mở sau
```

Điểm khác HTTP/1.1 pipelining: trên **cùng một HTTP/2 connection**, response của stream 3 **có thể hoàn tất trước** stream 1. Không có quy tắc trả response theo thứ tự request như pipeline HTTP/1.1.

### 7.2. Frames có thể xen kẽ thật sự

```text
Đường byte logic HTTP/2 connection A:

  HEADERS(stream 1, GET /slow)
  HEADERS(stream 3, GET /fast)
  HEADERS(stream 5, GET /image)

  HEADERS(stream 1, :status=200)
  HEADERS(stream 3, :status=200)
  DATA   (stream 1, part A)
  DATA   (stream 3, complete, END_STREAM)
  DATA   (stream 1, part B, END_STREAM)
  HEADERS(stream 5, :status=200)
  DATA   (stream 5, complete, END_STREAM)

=> Nhìn stream ID để ghép đúng frame vào đúng giao dịch.
```

Dữ liệu trong **cùng một stream** được tái dựng theo trình tự hợp lệ. Không được trộn byte của stream 1 thành body của stream 3 chỉ vì chúng nằm trên cùng TCP connection.

### 7.3. Ngoại lệ quan trọng: một header block không bị cắt ngang tùy ý

Khi một `HEADERS` frame **chưa** kết thúc header block (`END_HEADERS` chưa được bật), nó phải được nối tiếp bằng các `CONTINUATION` frames theo quy tắc. Không được tùy ý chèn một frame của stream khác giữa chuỗi frame cần thiết để hoàn tất header block.

```text
Hợp lệ về ý tưởng:
  HEADERS(stream 1, chưa END_HEADERS)
  CONTINUATION(stream 1, END_HEADERS)
  DATA(stream 3, ...)

Không hợp lệ:
  HEADERS(stream 1, chưa END_HEADERS)
  DATA(stream 3, ...)
  CONTINUATION(stream 1, END_HEADERS)
```

Vì vậy “HTTP/2 frames luôn xen kẽ tự do” là nói quá. **Multiplexing vẫn tuân thủ quy tắc frame ordering, header block và stream state**.

### 7.4. Số streams đồng thời có giới hạn

`SETTINGS_MAX_CONCURRENT_STREAMS` giúp một peer công bố giới hạn **streams concurrent** mà nó cho phép theo quy tắc. Client và server còn bị giới hạn bởi CPU, RAM, socket buffers, flow control và chính sách triển khai.

Không kết luận “HTTP/2 có một connection nên có thể mở một triệu requests đồng thời”. Request bị queue hoặc không mở được stream mới khi đạt giới hạn vẫn có thể xảy ra.

## 8. HPACK: nén header fields, không nén body JSON

Trong web/API, các request thường lặp header fields:

```text
:scheme = https
:authority = api.example.test
accept = application/json
user-agent = ...
cookie = ...
```

Nếu gửi đủ các chuỗi ấy ở mọi request, overhead có thể đáng kể. **HPACK** cho HTTP/2 một cơ chế biểu diễn/nén **header field sections** sử dụng các kỹ thuật như bảng tĩnh, bảng động và mã hóa chuỗi.

### 8.1. Ý tưởng của bảng động

Giả sử lần đầu client gửi:

```text
stream 1:
  :authority = api.example.test
  accept = application/json
  accept-language = vi
```

Một header block tiếp theo có thể dùng cách mã hóa dựa trên các entry đã được đưa vào ngữ cảnh nén phù hợp, thay vì phát lại từng chuỗi ở dạng nguyên văn. Cách sử dụng bảng và việc field nào được lập chỉ mục do encoder quyết định theo quy tắc HPACK.

**Bảng động thuộc ngữ cảnh nén của một connection/hướng truyền**, không phải cache nghiệp vụ. Không biến HPACK dynamic table thành session store, không dùng nó để giữ tài khoản đã đăng nhập và không suy rằng hai requests có cùng `accept` bắt buộc có cùng representation body.

### 8.2. HPACK không phải Content-Encoding

| Cơ chế | Mục đích | Áp dụng ở đâu? |
| --- | --- | --- |
| **HPACK** | Mã hóa/nén header field section của HTTP/2 | Header metadata ở tầng HTTP/2 framing |
| **`Content-Encoding: gzip`** | Mã hóa/nén representation body | JSON/HTML/response body, có thể ở HTTP/1.1, HTTP/2, HTTP/3 |
| **`Accept-Encoding`** | Client thương lượng content codings | Request semantics |
| **TLS** | Bảo vệ dữ liệu của connection | Transport security |
| **HTTP cache** | Lưu và dùng lại response representation | Browser/CDN/intermediary theo HTTP caching rules |

**Body không tự trở thành gzip chỉ vì HTTP/2 có HPACK.** Nếu response gửi `Content-Encoding: br`, đó là content coding Brotli độc lập với header compression.

### 8.3. Header compression vẫn cần giới hạn và bảo mật

Nén có thể giảm bytes trên wire, nhưng hệ thống phải kiểm soát kích thước header sections đã giải mã và việc cấp phát memory. Các header chứa secret như `Authorization` hoặc session cookie cần policy mã hóa/nén phù hợp với mối đe dọa side channel.

Ứng dụng không nên đưa bearer token, cookie hoặc dữ liệu cá nhân lên URL/trace để phục vụ debug. **HPACK không phải cơ chế bảo vệ secret**, và TLS không thay thế xác thực/phân quyền tài nguyên.

### 8.4. QPACK là của HTTP/3, không phải HTTP/2

HTTP/3 dùng **QPACK** thay vì HPACK, vì QUIC streams có cơ chế tiến triển khác TCP. Đừng gọi mọi header compression trong các phiên bản mới đều là HPACK.

## 9. Flow control: stream window và connection window

Multiplexing cho phép nhiều streams phát dữ liệu, nhưng không thể để một sender bắn bytes vô hạn khi receiver chưa có bộ đệm/khả năng xử lý. HTTP/2 định nghĩa **flow control** cho **DATA frames**:

1. **Per-stream flow-control window:** mỗi stream có hạn mức số byte DATA có thể gửi mà chưa được phía nhận cấp thêm.
2. **Per-connection flow-control window:** tổng DATA frames trên connection cũng chịu một cửa sổ chung.
3. **`WINDOW_UPDATE`:** phía nhận cấp thêm hạn mức ở mức stream hoặc connection.
4. **`SETTINGS_INITIAL_WINDOW_SIZE`:** cho peer biết kích thước window khởi tạo của các streams theo cơ chế protocol.

### 9.1. Minh họa hai cửa sổ

```mermaid
flowchart TD
    C["HTTP/2 connection A\nConnection window"] --> S1["Stream 1\nWindow riêng"]
    C --> S3["Stream 3\nWindow riêng"]
    C --> S5["Stream 5\nWindow riêng"]
    S1 --> D1["DATA của response /video"]
    S3 --> D3["DATA của response /products"]
    S5 --> D5["DATA của response /notifications"]
```

Nếu stream 1 đang tải file lớn, nó có thể tiêu tốn hạn mức của chính stream và cả connection. Nếu phía nhận không đọc body hoặc không gửi WINDOW_UPDATE phù hợp, dữ liệu có thể bị **ngừng tiến triển** dù TCP socket vẫn còn mở.

### 9.2. Các con số mặc định cần hiểu đúng

Trong HTTP/2, kích thước cửa sổ flow control **khởi tạo** là **65.535 octets** cho stream và connection theo quy tắc protocol; các window có thể được điều chỉnh bằng SETTINGS/WINDOW_UPDATE theo cơ chế thích hợp.

Đây là các **giá trị protocol ban đầu**, không phải giới hạn tối đa của response body hoặc số byte mà cả phiên làm việc chỉ được truyền. Cửa sổ có thể **được cấp lại khi dữ liệu được tiêu thụ**. Mỗi bên phải tuân thủ giới hạn và kiểm tra overflow theo quy tắc.

### 9.3. Flow control khác congestion control

| Kiểm soát | Ai/quy tắc nào? | Điều nó bảo vệ |
| --- | --- | --- |
| **HTTP/2 stream window** | HTTP/2 peer ở từng stream | Tránh sender làm receiver của một stream quá tải bộ đệm |
| **HTTP/2 connection window** | HTTP/2 peer cho toàn connection | Giới hạn tổng DATA đang được truyền ở tầng HTTP/2 |
| **TCP receive window** | TCP stack | Điều khiển lượng byte mà peer có thể nhận ở tầng transport |
| **TCP congestion control** | TCP stack và trạng thái đường mạng | Điều chỉnh tốc độ gửi theo nghẽn/mất gói |
| **Rate limit HTTP** | Gateway/ứng dụng | Quota/rate của request theo tenant/client/chính sách |

Một response có thể chậm vì HTTP/2 flow-control window cạn, vì TCP congestion, vì server đang xử lý SQL hay vì client chờ trong queue. **Không gán mọi chậm trễ cho HTTP/2 multiplexing** khi chưa có metric.

### 9.4. WINDOW_UPDATE không phải request/response nghiệp vụ

`WINDOW_UPDATE` là control frame tăng hạn mức nhận dữ liệu. Nó không mang JSON và không đồng nghĩa `200 OK`. Tương tự, `PING` là frame control để quan sát khả năng phản hồi kết nối, **không phải health-check HTTP GET** chứng minh database và nghiệp vụ khỏe mạnh.

## 10. HTTP/2 xử lý head-of-line blocking ra sao?

Có hai kiểu head-of-line blocking dễ bị gộp chung.

### 10.1. HOL ở HTTP/1.1 pipelining

```mermaid
sequenceDiagram
    participant C as HTTP/1.1 client
    participant S as HTTP/1.1 server
    C->>S: GET /slow
    C->>S: GET /fast (pipelined)
    Note over S: /fast có thể xong sớm
    S-->>C: Final response /slow
    S-->>C: Final response /fast
```

Trên cùng pipelined connection, server phải trả **final responses đúng thứ tự requests**. Response nhanh đứng sau không thể vượt response chậm đứng trước.

### 10.2. HTTP/2 bỏ yêu cầu FIFO giữa các streams

```mermaid
sequenceDiagram
    participant C as HTTP/2 client
    participant S as HTTP/2 server
    C->>S: Stream 1: GET /slow
    C->>S: Stream 3: GET /fast
    S-->>C: Stream 3: 200 + body hoàn chỉnh
    S-->>C: Stream 1: 200 + body hoàn chỉnh
```

Nhờ stream IDs và frames, HTTP/2 không phải giữ **final response ordering theo thứ tự request giữa các streams**. Điều đó cải thiện trải nghiệm ở nhiều tải đồng thời.

### 10.3. Nhưng HTTP/2 vẫn chạy trên TCP

HTTP/2 thường chạy trên một **TCP byte stream có thứ tự**. Khi một TCP segment bị mất, receiver có thể phải chờ khôi phục byte bị thiếu trước khi cung cấp các byte về sau lên HTTP/2 framing layer. Do các frames của nhiều streams đều đi trên **cùng dòng byte TCP**, sự thiếu hụt này có thể tạm dừng **nhiều streams**.

```text
HTTP/2 streams:       1        3        5
                       \       |       /
TCP connection:     một dòng byte có thứ tự
                           |
                    Mất TCP segment
                           |
            Dữ liệu của nhiều streams có thể chờ
```

Đây là **transport-level HOL**, không phải ràng buộc response FIFO của HTTP/1.1.

### 10.4. HTTP/3 xử lý khác nhờ QUIC

HTTP/3 dùng **QUIC trên UDP** với nhiều QUIC streams, thay vì multiplex HTTP streams trên một TCP byte stream. Mất dữ liệu của một stream **không bắt buộc** ngăn giao dữ liệu đã đủ của stream khác chỉ vì thứ tự byte TCP chung.

Nhưng HTTP/3 **không xóa** mọi dạng chậm: congestion control, flow control, backend chậm, CDN MISS và database query vẫn tồn tại. Chọn version chỉ là một phần của tối ưu hệ thống.

## 11. Thiết lập HTTP/2: TLS/ALPN, preface và SETTINGS

HTTP/2 framing không tự quyết định endpoint bảo mật. Trên web, HTTP/2 thường được dùng qua **HTTPS trên TCP/TLS** và giao thức `h2` được thương lượng bằng **ALPN** trong TLS handshake.

### 11.1. Một luồng kết nối HTTPS phổ biến

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant S as HTTPS endpoint

    C->>S: Thiết lập TCP connection
    Note over C,S: TLS handshake + ALPN thương lượng h2 nếu hỗ trợ
    C->>S: HTTP/2 connection preface
    C->>S: SETTINGS frame
    S-->>C: SETTINGS frame
    C->>S: SETTINGS ACK theo quy tắc
    S-->>C: SETTINGS ACK theo quy tắc
    C->>S: Stream 1: HEADERS GET /v1/products/42
    S-->>C: Stream 1: HEADERS + DATA + END_STREAM
```

Sơ đồ minh họa một kết quả ALPN chọn `h2`; các chi tiết trao đổi SETTINGS/ACK và việc gửi request có thể **chồng thời điểm** theo quy tắc, không nên coi thứ tự minh họa là bắt buộc phải chờ tất cả ACK rồi mới được gửi stream 1.

### 11.2. HTTP/2 client connection preface

Với HTTP/2 **trên TCP sau khi đã chọn h2**, client connection preface bắt đầu bằng chuỗi cố định:

```text
PRI * HTTP/2.0\r\n\r\nSM\r\n\r\n
```

Chuỗi này chứa đúng các bytes và ký hiệu CRLF khi truyền thật, không phải một HTTP method `PRI` để ứng dụng tự route như `GET`. Preface còn bao gồm SETTINGS theo quy tắc. Mục đích là giúp nhận diện kết nối HTTP/2 và khởi tạo protocol state.

**Không gửi raw preface bằng `curl -H` hay Java HttpRequest header.** HTTP stack đảm nhiệm framing, preface và settings.

### 11.3. HTTP/2 không tuyệt đối bắt buộc TLS ở mọi bối cảnh

HTTP/2 có cơ chế dùng **cleartext** trên TCP (thường gọi `h2c`) trong một số môi trường, qua các cách thiết lập được protocol quy định. Tuy nhiên, **HTTPS + ALPN h2** là cách phổ biến với browser trên internet. Đừng suy “HTTP/2 = TLS ở mọi triển khai” hoặc “HTTP/2 = mã hóa nội dung riêng” — TLS và HTTP framing là các lớp khác nhau.

### 11.4. SETTINGS trao đổi những gì?

Các cấu hình ở mức connection gồm, ví dụ:

- `SETTINGS_MAX_CONCURRENT_STREAMS`: gợi ý/ràng buộc số streams concurrent theo cách protocol định nghĩa.
- `SETTINGS_INITIAL_WINDOW_SIZE`: giá trị cửa sổ flow control ban đầu cho streams.
- `SETTINGS_MAX_FRAME_SIZE`: giới hạn payload frame mà peer cho phép.
- `SETTINGS_HEADER_TABLE_SIZE`: thông tin liên quan HPACK dynamic table.
- `SETTINGS_MAX_HEADER_LIST_SIZE`: giới hạn kích thước header field section theo ngữ nghĩa liên quan.

Peer phải xử lý SETTINGS và ACK đúng quy tắc. **Không biến SETTINGS thành HTTP response headers** hoặc đưa những cấu hình này vào `Cache-Control`.

## 12. Một request–response HTTP/2 từ đầu đến cuối

Xét request API có body JSON:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json

{"productId":42,"quantity":1}
```

Trong HTTP/2, có thể hình dung một stream như sau (mức **logic**, không phải exact frame bytes):

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant O as Origin HTTP/2 server

    Note over C,O: Stream 1, cùng một connection
    C->>O: HEADERS: :method=POST, :path=/v1/orders, content-type=application/json
    C->>O: DATA: JSON request body
    C->>O: DATA [END_STREAM] hoặc HEADERS/DATA cuối theo framing
    Note over O: Validate, auth, transaction, xử lý nghiệp vụ
    O-->>C: HEADERS: :status=201, location=/v1/orders/123
    O-->>C: DATA: JSON response
    O-->>C: DATA [END_STREAM]
```

Các cờ END_STREAM có thể nằm **ngay trên HEADERS/DATA frame cuối**, không nhất thiết cần một DATA frame riêng có payload; sơ đồ tách các bước để giúp nhận biết **kết thúc chiều request** và **kết thúc chiều response**.

### 12.1. Một số điều không đổi

- `POST` vẫn có thể tạo đơn hàng và **không mặc định idempotent**.
- `201 Created` và `Location` vẫn có ý nghĩa HTTP thông thường.
- `Content-Type: application/json` vẫn mô tả media type.
- Identity/authorization vẫn cần kiểm tra theo từng request; connection multiplexing không tự cấp quyền.
- Nếu server commit rồi response bị mất, client vẫn phải xử lý khả năng **side effect đã xảy ra**.

### 12.2. HTTP/2 không dùng HTTP/1.1 chunked

Request có body được gửi bằng DATA frames, với ranh giới stream được xác định bởi framing/cờ tương ứng. **Không dùng `Transfer-Encoding: chunked`** chỉ để “báo rằng body là streaming” trong HTTP/2.

`Content-Length` có thể xuất hiện khi phù hợp nhưng nếu có, giá trị phải nhất quán với số byte body thực sự theo quy tắc; nó **không thay thế END_STREAM** trong protocol framing.

### 12.3. Streaming vẫn cần backpressure

Với body lớn hoặc download stream:

- Sender có thể chia body thành nhiều DATA frames.
- Receiver tiêu thụ body dần và flow control quyết định lượng dữ liệu có thể tiếp tục gửi.
- Client có thể hủy stream; server phải giải phóng tài nguyên, không tiếp tục giữ database/file handle không cần thiết.
- HTTP/2 hỗ trợ nhiều streams trên connection nhưng **không xóa nguy cơ cạn memory** nếu ứng dụng gom toàn bộ body vào RAM.

## 13. Lỗi stream và lỗi connection: RST_STREAM khác GOAWAY

HTTP/2 có cơ chế báo lỗi ở **phạm vi stream** và **phạm vi connection**. Điều này giúp một request gặp lỗi mà không nhất thiết đánh sập mọi request khác.

### 13.1. RST_STREAM

`RST_STREAM` báo stream tương ứng bị chấm dứt/không thể tiếp tục theo error code thích hợp.

```mermaid
sequenceDiagram
    participant C as HTTP/2 client
    participant S as HTTP/2 server

    C->>S: Stream 1: GET /download
    C->>S: Stream 3: GET /status
    S-->>C: Stream 1: HEADERS :status=200
    Note over C,S: Có lý do hủy stream 1
    S-->>C: Stream 1: RST_STREAM
    S-->>C: Stream 3: HEADERS :status=200 + DATA END_STREAM
    Note over C,S: Connection vẫn có thể phục vụ stream khác
```

Nếu stream 1 đã nhận `:status=200` nhưng bị reset trước khi body hoàn chỉnh, **không được coi body đã đầy đủ**. Một HTTP/2 stream reset không phải response HTTP `500`, trừ khi server đã thực sự tạo một HTTP response phù hợp trước đó.

### 13.2. GOAWAY

`GOAWAY` giúp một peer báo rằng nó **đang kết thúc việc dùng connection này để tạo stream mới** theo quy tắc. Frame này mang **Last-Stream-ID** hỗ trợ xác định những streams có thể đã/ chưa được xử lý trong ngữ cảnh server/client gửi GOAWAY.

```mermaid
sequenceDiagram
    participant C as HTTP/2 client
    participant S as HTTP/2 server

    C->>S: Stream 1: GET /a
    C->>S: Stream 3: GET /b
    Note over S: Server chuẩn bị graceful shutdown
    S-->>C: GOAWAY với giới hạn Last-Stream-ID
    Note over C: Không mở stream mới trên connection đang drain
    S-->>C: Hoàn tất streams được phép đang xử lý
    Note over C,S: Đóng connection khi phù hợp
    C->>S: (trên connection mới) GET /c
```

Mũi tên cuối minh họa **connection mới**, không phải request tiếp trên connection đang drain. Trong thực tế, trình tự xử lý GOAWAY có các chi tiết nhằm bảo đảm graceful shutdown; không suy rằng GOAWAY tự bảo đảm mọi request đang chạy thành công.

### 13.3. HTTP/2 error codes không phải HTTP status

| Quan sát | Có nhất thiết HTTP response status không? | Cách xử lý |
| --- | --- | --- |
| `:status = 404` trong HEADERS | **Có** | Xử lý HTTP `404` theo hợp đồng |
| `:status = 503` | **Có** | Xét overload/`Retry-After` nếu có |
| `RST_STREAM` | **Không** | Stream bị hủy/lỗi; cần xác định có body/side effect chưa |
| `GOAWAY` | **Không** | Connection lifecycle; xem streams bị ảnh hưởng và policy retry |
| TCP reset | **Không** | Transport failure có thể ảnh hưởng nhiều streams |
| TLS handshake failure | **Không** | Lỗi bảo mật/kết nối trước khi có HTTP response |
| Gateway gửi `504` | **Có**, nếu đã gửi response tương ứng | Gateway timeout, tìm nguyên nhân upstream |

Khi gateway nhận lỗi stream upstream, nó có thể **tạo HTTP status** trên chặng client theo chính sách. Nhưng đó là **hành vi của gateway**, không có nghĩa mỗi `RST_STREAM` tự có status `502` hay `504`.

## 14. Retry, REFUSED_STREAM và tác dụng phụ nghiệp vụ

HTTP/2 hỗ trợ khả năng nhận diện một số stream được từ chối trước khi xử lý. Ví dụ, error code `REFUSED_STREAM` biểu thị stream đã bị từ chối **trước khi có xử lý application** theo quy tắc của giao thức. Một HTTP client stack có thể dựa vào tín hiệu này để cân nhắc retry, thay vì suy đoán từ một `IOException` chung.

**Tuy nhiên không được đánh đồng mọi stream reset với REFUSED_STREAM.** Nếu stream bị lỗi sau khi origin đã nhận request, kết quả nghiệp vụ có thể không rõ. Hãy tuân thủ ý nghĩa error code cụ thể và contract API.

### 14.1. Ví dụ: POST đã commit nhưng client không nhận response

```mermaid
sequenceDiagram
    participant C as Client (HTTP/2)
    participant G as Gateway
    participant O as Order Service
    participant D as Database

    C->>G: Stream 1: POST /v1/orders
    G->>O: Forward request
    O->>D: COMMIT đơn #123
    D-->>O: Thành công
    Note over C,G: Connection/stream bị lỗi trước khi response tới client
    O-->>G: 201 Created + Location
    Note over C: Chưa biết chắc kết quả nghiệp vụ
```

Dù client dùng HTTP/2 multiplexing, nếu response bị mất sau commit thì việc gửi lại `POST` **có thể tạo đơn trùng**.

### 14.2. Idempotency không phải tính năng của frame layer

Một API tạo đơn có thể hỗ trợ:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: order-create-001

{"productId":42,"quantity":1}
```

Trong HTTP/2, `Idempotency-Key` vẫn chỉ là một header field theo hợp đồng API, **không phải frame type đặc biệt**. Server phải thiết kế kiểm tra key, đối chiếu payload, lưu trạng thái/kết quả và tránh side effect trùng.

| Method | Tính chất HTTP | Cách cân nhắc retry |
| --- | --- | --- |
| `GET`, `HEAD` | Safe và idempotent | Có thể retry có giới hạn khi lỗi tạm thời, xét cache và deadline |
| `PUT`, `DELETE` | Idempotent về intended effect | Kiểm tra cách triển khai, precondition và side effects |
| `POST` | Không idempotent mặc định | Cần cơ chế idempotency/đối soát nếu retry sau kết quả không rõ |
| `PATCH` | Không idempotent mặc định | Phụ thuộc patch semantics và contract |

Cần giới hạn retry count, deadline, backoff/jitter; tránh retry amplification khi client, gateway và backend cùng retry. Một error code giao thức mang ý nghĩa “không xử lý” là tín hiệu mạnh trong phạm vi giao thức, nhưng **không nên mở rộng kết luận đó sang mọi failure mode**.

## 15. Proxy và CDN: HTTP/2 trên một chặng không buộc mọi chặng HTTP/2

Một browser có thể giao tiếp với CDN bằng HTTP/2, còn CDN/gateway nói HTTP/1.1 với origin.

```mermaid
sequenceDiagram
    participant C as Browser
    participant E as CDN / Edge
    participant G as API Gateway
    participant O as Java Origin

    Note over C,E: HTTP/2 trên TLS/TCP
    C->>E: Stream 1: GET /v1/products/42
    C->>E: Stream 3: GET /v1/products/43

    Note over E,G: HTTP/2 hoặc HTTP/1.1 theo cấu hình
    E->>G: Forward GET /v1/products/42
    E->>G: Forward GET /v1/products/43

    Note over G,O: Có thể là HTTP/1.1 connection pool
    G->>O: GET /v1/products/42
    G->>O: GET /v1/products/43
    O-->>G: HTTP responses
    G-->>E: HTTP responses được ghép đúng request
    E-->>C: Stream 1: response đúng tài nguyên
    E-->>C: Stream 3: response đúng tài nguyên
```

Các mũi tên upstream là **các request logic**, không khẳng định mọi request cùng đi trên một TCP upstream connection. Nếu gateway dùng nhiều HTTP/1.1 connections, kết quả upstream có thể hoàn tất khác thứ tự, nhưng gateway vẫn phải **map** đúng mỗi response về stream HTTP/2 client tương ứng.

### 15.1. Dịch framing giữa HTTP versions

| Phía HTTP/2 | Phía HTTP/1.1 |
| --- | --- |
| `:method`, `:scheme`, `:authority`, `:path` | Request line, Host, URI semantics phù hợp |
| `:status` | Status line `HTTP/1.1 200 OK` |
| HEADERS + HPACK | Header fields theo cú pháp HTTP/1.1 |
| DATA frames + END_STREAM | Body được phân định bằng Content-Length/chunked/quy tắc thích hợp |
| `RST_STREAM`/`GOAWAY` | Không có frame tương đương 1:1; proxy áp logic transport/lỗi |
| Nhiều stream trên một connection | Có thể nhiều HTTP/1.1 connections để đạt concurrency |

**Không copy `Transfer-Encoding: chunked` hay `Connection: keep-alive`** từ HTTP/1.1 sang HTTP/2. Các field kiểu hop-by-hop phải được xử lý đúng ở từng chặng; sai lệch parser/framing giữa proxy và origin có thể gây desynchronization hoặc rủi ro request smuggling.

### 15.2. TLS termination ở edge

HTTP/2 thường dùng TLS/ALPN tới edge, nhưng edge có thể mở **kết nối TLS mới** hoặc dùng một transport nội bộ khác tới gateway/origin. **HTTP/2 không có nghĩa end-to-end TLS qua mọi proxy**.

Origin nhìn thấy peer gateway, không nhất thiết IP của client. Với thông tin `Forwarded`/`X-Forwarded-For`, chỉ tin phần được **proxy đáng tin cậy chuẩn hóa**, không tin chuỗi header do client internet tự tạo.

### 15.3. Một connection có thể mang nhiều người dùng

HTTP/2 multiplexing có thể chở requests của nhiều ngữ cảnh trong cùng connection tùy client/proxy, và gateway connection pool có thể dùng lại upstream sockets cho nhiều tài khoản. Do đó **không ràng buộc quyền nghiệp vụ với stream ID hoặc TCP connection ID**; ứng dụng phải xác thực/phân quyền theo từng request.

## 16. Cache, redirect và content negotiation trong HTTP/2

HTTP/2 thay cách truyền, **không tự đổi quy tắc HTTP semantics**.

### 16.1. Cache HIT/MISS và ETag

Response từ origin:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60
ETag: "product42-v7"
Vary: Accept-Language

{"id":42}
```

Trong HTTP/2, vẫn là `:status=200` với các header fields trên ở dạng thích hợp và DATA chứa body. CDN có thể cache response nếu thỏa chính sách; cache HIT có thể **không gọi origin** cho lượt hiện tại.

```mermaid
sequenceDiagram
    participant C as Client
    participant E as CDN HTTP cache
    participant O as Origin
    C->>E: Stream 1 GET /v1/products/42
    alt Bản lưu còn fresh
        E-->>C: Stream 1 HEADERS :status=200 + DATA từ cache
        Note over O: Không nhận request lượt này
    else Cache stale, có ETag
        E->>O: Conditional GET + If-None-Match
        O-->>E: 304 Not Modified (không body)
        E-->>C: Stream 1 :status=200 + body đã lưu
    else Cache MISS
        E->>O: GET /v1/products/42
        O-->>E: 200 + representation
        E-->>C: Stream 1 :status=200 + body
    end
```

`304 Not Modified` **không mang response body**. Nếu client tự gửi conditional request, nó có thể nhận trực tiếp `304` theo hợp đồng; trong ví dụ này CDN revalidate rồi trả `200` cho client không gửi precondition.

`Cache-Control: no-cache` có thể **lưu nhưng cần revalidate**; `no-store` yêu cầu HTTP cache không lưu; `private` hạn chế shared cache. Không cache công khai dữ liệu đơn hàng/tài khoản riêng chỉ vì HTTP/2 multiplexing.

### 16.2. Redirect vẫn tạo request mới

Một stream HTTP/2 có thể nhận:

```text
Stream 1 response HEADERS:
  :status = 308
  location = /v2/products/42
  END_STREAM
```

Client nếu theo redirect có thể tạo **request HTTP mới trên stream khác** và có thể dùng **cùng connection** nếu đích, policy và trạng thái connection cho phép.

`307`/`308` yêu cầu giữ method/body khi tự theo; `303` thường hướng sang GET, ngoại trừ HEAD; `301`/`302` có hành vi lịch sử đối với POST ở một số client. Không gửi bearer token hoặc cookie không phù hợp sang hostname không tin cậy.

### 16.3. Content negotiation và Vary

```text
HTTP/2 request (mô hình):
  :method         GET
  :path           /v1/reports/7
  accept          application/pdf
  accept-language vi
  accept-encoding gzip, br
```

Server có thể chọn PDF tiếng Việt với `content-type: application/pdf` và `content-language: vi`. Nếu representation khác nhau theo request fields, response cần metadata `vary` thích hợp để cache chọn đúng variant.

- **`Accept`:** media type response mong muốn.
- **`Content-Type`:** media type body thực tế.
- **`Accept-Language`:** ưu tiên ngôn ngữ.
- **`Accept-Encoding`/`Content-Encoding`:** content coding body, không phải HPACK.
- **`Vary`:** request fields ảnh hưởng lựa chọn representation.

Các trường hợp `406 Not Acceptable`, `415 Unsupported Media Type`, `401`, `403` hay `429` vẫn có **HTTP status semantics như trước**.

## 17. Ví dụ Java 17 HttpClient: yêu cầu HTTP/2 và xem kết quả thực tế

Java `java.net.http.HttpClient` hỗ trợ HTTP/1.1 và HTTP/2 trong JDK 17. Ví dụ tạo **một client** dùng cho nhiều GET, cấu hình ưu tiên HTTP/2 và in **version của response mà client quan sát được**.

Giả sử có HTTPS API thử nghiệm thực tại `https://api.example.test`; đây là **hostname minh họa**, cần thay bằng endpoint đang hoạt động và có quyền truy cập.

### 17.1. Một request HTTP/2

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.Locale;

public final class Http2SingleRequest {
    public static void main(String[] args)
            throws IOException, InterruptedException {

        HttpClient client = HttpClient.newBuilder()
            .version(HttpClient.Version.HTTP_2)
            .connectTimeout(Duration.ofSeconds(3))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create(
                "https://api.example.test/v1/products/42"))
            .timeout(Duration.ofSeconds(5))
            .header("Accept", "application/json")
            .GET()
            .build();

        HttpResponse<String> response = client.send(
            request,
            HttpResponse.BodyHandlers.ofString()
        );

        System.out.println("Actual HTTP version: " + response.version());
        System.out.println("HTTP status: " + response.statusCode());

        String contentType = response.headers()
            .firstValue("Content-Type")
            .orElse("")
            .toLowerCase(Locale.ROOT);
        if (response.statusCode() == 200
                && contentType.startsWith("application/json")) {
            // Minh họa: ứng dụng thật cần parse/validate JSON.
            System.out.println("Body: " + response.body());
        }
    }
}
```

Giải thích:

1. `Version.HTTP_2` là **version được ưu tiên/yêu cầu theo API thư viện**, không phải bằng chứng server chắc chắn dùng h2.
2. `response.version()` cho biết **version được sử dụng ở chặng Java client** trong response thực tế; nếu môi trường/server không đáp ứng, client có thể dùng HTTP/1.1 theo cơ chế thích hợp.
3. `statusCode()` đọc HTTP status bình thường, không phải HTTP/2 error code.
4. `BodyHandlers.ofString()` lấy body thành chuỗi; nó không biến JSON thành Java domain object hoặc kiểm tra schema.
5. `Redirect.NEVER` cho phép quan sát status `3xx` thay vì thư viện tự theo redirect.
6. `connectTimeout` và `request.timeout` không bảo đảm origin chưa xử lý request nếu client timeout.
7. HTTP client stack quản lý ALPN, frames, HPACK, WINDOW_UPDATE và stream IDs; app không tự thêm pseudo-headers bằng request builder.

### 17.2. Nhiều requests đồng thời với sendAsync()

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.List;
import java.util.concurrent.CompletableFuture;

public final class Http2ConcurrentRequests {
    public static void main(String[] args) {
        HttpClient client = HttpClient.newBuilder()
            .version(HttpClient.Version.HTTP_2)
            .connectTimeout(Duration.ofSeconds(3))
            .build();

        List<String> urls = List.of(
            "https://api.example.test/v1/products/42",
            "https://api.example.test/v1/products/43",
            "https://api.example.test/v1/notifications"
        );

        List<CompletableFuture<HttpResponse<String>>> calls =
            urls.stream()
                .map(url -> {
                    HttpRequest request = HttpRequest.newBuilder()
                        .uri(URI.create(url))
                        .timeout(Duration.ofSeconds(6))
                        .GET()
                        .build();
                    return client.sendAsync(
                        request,
                        HttpResponse.BodyHandlers.ofString()
                    );
                })
                .toList();

        CompletableFuture.allOf(
            calls.toArray(new CompletableFuture[0])
        ).join();

        for (int i = 0; i < calls.size(); i++) {
            HttpResponse<String> response = calls.get(i).join();
            System.out.println(
                urls.get(i) + " -> " + response.statusCode()
                + " via " + response.version()
            );
        }
    }
}
```

**Đọc đúng ví dụ:**

- Ba `sendAsync` tạo **ba HTTP requests bất đồng bộ** ở phía ứng dụng.
- Nếu endpoint và stack dùng HTTP/2, những requests **có thể** được multiplex thành các streams trên một connection.
- **Không có cam kết** cả ba request chắc chắn dùng cùng một TCP connection. Connection pool, limits, proxy, TLS và trạng thái mạng vẫn quyết định.
- `CompletableFuture.allOf` đợi hoàn thành tất cả theo lời gọi, còn vòng `for` chỉ **in theo thứ tự URL**, **không chứng minh thứ tự response trên wire**.
- Trong ứng dụng thật cần xử lý lỗi từng future, cancellation, tổng deadline, parser JSON và bounded concurrency; ví dụ tập trung cơ chế version/multiplexing.

### 17.3. Server hỗ trợ HTTP/2 có cần viết controller khác không?

Không nhất thiết. Với Spring Boot 3/Java 17 và HTTP server/container hỗ trợ HTTP/2 được cấu hình đúng, controller nghiệp vụ thường vẫn xử lý method/path/headers/body như HTTP/1.1:

```java
import java.util.Map;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ProductController {
    @GetMapping("/v1/products/{id}")
    Map<String, Object> getProduct(@PathVariable long id) {
        return Map.of("id", id, "name", "Product " + id);
    }
}
```

**HTTP runtime** lo frame parsing, stream mapping, HPACK và flow control; **controller** lo resource và JSON representation. Để phục vụ h2 qua HTTPS, còn phải cấu hình TLS/ALPN/connector phù hợp hoặc đặt HTTP/2-capable gateway ở phía trước. Chỉ có annotation `@GetMapping` không tự bật HTTP/2.

## 18. Dùng curl và DevTools để quan sát HTTP/2

### 18.1. Xem build curl hỗ trợ gì

```bash
curl --version
```

Dòng Features có thể cho biết curl được build với **HTTP2** hay không. Nếu không hỗ trợ, `--http2` có thể báo lỗi; đừng kết luận server không hỗ trợ h2 chỉ vì binary curl hiện tại thiếu tính năng.

### 18.2. So sánh HTTP/1.1 và HTTP/2

```bash
# Thay hostname ví dụ bằng endpoint HTTPS thực tế được phép kiểm thử.
curl --verbose --http1.1 \
  https://api.example.test/v1/products/42

curl --verbose --http2 \
  https://api.example.test/v1/products/42

# In version/status thực tế nếu curl build hỗ trợ biến tương ứng.
curl --silent --show-error --output /dev/null \
  --write-out 'status=%{http_code} version=%{http_version}\n' \
  --http2 https://api.example.test/v1/products/42
```

Với HTTPS, `--http2` yêu cầu curl thử HTTP/2 qua cơ chế stack hỗ trợ (thường ALPN). **Luôn kiểm tra protocol thực tế** trong output/verbose thay vì giả định cờ đã bắt buộc server chọn h2 trong mọi môi trường.

### 18.3. h2c trên HTTP cleartext

Trong một môi trường lab có server hỗ trợ HTTP/2 cleartext, công cụ có thể cung cấp các chế độ liên quan `h2c` như `--http2-prior-knowledge`. Tuy nhiên, **chỉ dùng khi biết endpoint thực sự hỗ trợ** và hiểu cách thiết lập kết nối; không thử ép cleartext h2c vào mọi server đang chạy HTTP/1.1.

### 18.4. Browser DevTools

Trong tab **Network**, trình duyệt có thể hiển thị cột protocol như `h2`, `http/1.1` hoặc `h3` (tên/cách hiện tùy trình duyệt). Đó thường là **version của chặng browser tới edge**, không cho biết CDN → gateway → origin dùng version nào.

Nếu response đến từ browser cache hoặc Service Worker, sự kiện mạng và cột protocol có thể cần diễn giải cẩn thận. Một `200` hiển thị trong DevTools **không tự chứng minh origin nhận request**; cache HIT có thể trả dữ liệu mà không gọi origin.

### 18.5. Không lộ credential trong debug

`curl --verbose` và network traces có thể chứa `Authorization`, cookie hoặc URL có dữ liệu nhạy cảm. Hãy che secret khi lưu/chia sẻ log. Dùng `traceparent` hoặc request ID phù hợp để nối logs; **stream ID không thay thế user ID hoặc request ID xuyên nhiều chặng**.

## 19. Đọc tình huống lỗi theo đúng tầng

| Triệu chứng | Đang xảy ra ở đâu? | Cần kiểm tra |
| --- | --- | --- |
| Không phân giải được hostname | DNS trước HTTP | URL, DNS/resolver, network |
| TLS/ALPN không đàm phán h2 | Bảo mật/chọn giao thức chặng client | TLS backend, server config, ALPN, fallback |
| HTTP/2 connection có ít streams active | Client/server policy, SETTINGS hoặc pool | `MAX_CONCURRENT_STREAMS`, queueing và metrics |
| Stream tải lớn bị đứng | Flow control/backpressure hoặc backend | Stream/connection windows, ứng dụng có đọc body không |
| Nhiều streams chậm khi packet loss | TCP-level HOL/congestion | Network metrics, retransmission, congestion |
| Một stream bị `RST_STREAM` | Lỗi/hủy stream | Error code, đã có response/body/side effect chưa |
| Connection nhận `GOAWAY` | Graceful drain/error ở cấp connection | Last-Stream-ID, tạo connection khác, retry policy |
| Client nhận `404` | Có HTTP response | Route/resource/auth policy, không đổ cho h2 framing |
| Gateway trả `502` | Gateway không nhận upstream response hợp lệ | Protocol conversion, upstream connect/read logs |
| Gateway trả `504` | Gateway chờ upstream quá lâu | Deadline, origin/DB latency, stream/connection state |
| Client thấy `200` nhưng body thiếu | Stream/transport bị cắt giữa chừng | END_STREAM, DATA bytes, reset, parser |
| Browser thấy h2, origin log HTTP/1.1 | Phiên bản theo từng chặng | Proxy/gateway protocol config |
| Cache trả sai ngôn ngữ | HTTP caching/content negotiation | `Vary`, cache key, `Accept-Language` |
| POST bị tạo trùng sau retry | Nghiệp vụ/idempotency | Transaction logs, idempotency store, retry amplification |

### 19.1. Một checklist điều tra request cụ thể

1. Client gửi **URL, method, headers và body** gì? Có credential không?
2. Client nhận **HTTP response hoàn chỉnh** hay chỉ có `IOException`/stream reset?
3. Phiên bản **trên chặng client** là `h2` thật hay fallback `http/1.1`?
4. Request thuộc **stream nào** trên connection client? Có cùng connection với request khác không?
5. Stream đã kết thúc bằng **END_STREAM** hay bị `RST_STREAM`?
6. Có nhận `GOAWAY`/đóng connection? Last-Stream-ID và trạng thái các streams chưa hoàn tất là gì?
7. Proxy/CDN có cache HIT không, hay đã forward đến origin?
8. Proxy → origin dùng HTTP/1.1, HTTP/2 hay giao thức khác? Có lỗi header conversion không?
9. Có flow-control stall, TCP packet loss hay server queueing không?
10. Origin đã **thực thi/commit nghiệp vụ** chưa? Có cần idempotency trước khi retry?
11. Header `Cache-Control`, `ETag`, `Vary`, `Location` có được diễn giải/forward đúng không?
12. Log/tracing có dữ liệu nhạy cảm không? Có correlation ID đáng tin và timestamp theo từng chặng không?

## 20. Những nhầm lẫn thường gặp

- **“Một HTTP/2 frame tương đương một HTTP request.”** Sai. Request/response có thể gồm nhiều HEADERS, DATA và CONTINUATION frames.
- **“Một HTTP/2 stream là một TCP socket.”** Sai. Nhiều streams chia sẻ một HTTP/2 connection trên TCP.
- **“HTTP/2 dùng UDP/QUIC.”** Sai trong mô hình thông thường: HTTP/2 dùng TCP; HTTP/3 dùng QUIC/UDP.
- **“HTTP/2 thay ý nghĩa GET và 404.”** Sai. HTTP semantics giữ nguyên; framing thay đổi.
- **“HTTP/2 luôn bắt buộc TLS ở mọi triển khai.”** Không tuyệt đối. H2 qua HTTPS phổ biến; cleartext h2c tồn tại trong một số bối cảnh.
- **“HTTP/2 gửi request line GET /path HTTP/2.0.”** Không. Nó dùng pseudo-header fields và binary frames.
- **“END_HEADERS nghĩa là body cũng đã kết thúc.”** Sai. END_HEADERS chỉ kết thúc header block.
- **“END_STREAM là HTTP status 204.”** Sai. Một cái là stream flag, cái kia là mã trạng thái HTTP.
- **“Frames trên nhiều streams có thể chen giữa bất kỳ CONTINUATION nào.”** Sai. Header block chưa hoàn tất có quy tắc frame contiguity.
- **“Stream ID là user ID hoặc trace ID.”** Sai. Stream ID chỉ có ý nghĩa ở connection/chặng HTTP/2 tương ứng.
- **“HTTP/2 multiplexing bảo đảm requests không bao giờ chậm chờ nhau.”** Sai. TCP-level HOL, flow control, congestion và backend queue vẫn tồn tại.
- **“HPACK là nén JSON.”** Sai. HPACK nén HTTP header field sections; body coding khác.
- **“WINDOW_UPDATE là response cho GET.”** Sai. Đây là control frame cho DATA flow control.
- **“PING chứng minh business API và database khỏe.”** Sai. PING chỉ kiểm tra mức connection/peer, không phải nghiệp vụ.
- **“Có 100 stream IDs nghĩa là có thể chạy 100 requests active không giới hạn.”** Sai. Concurrent streams/flow-control/resource limits vẫn áp dụng.
- **“Một stream RST làm toàn bộ TCP connection bị đóng.”** Không nhất thiết. Stream khác có thể tiếp tục.
- **“GOAWAY là status 503.”** Sai. GOAWAY là frame về lifecycle connection.
- **“Đã có :status=200 thì không thể body bị thiếu.”** Sai. Stream có thể bị reset trước END_STREAM hoặc transport lỗi giữa chừng.
- **“Bật HTTP/2 khiến POST có thể retry tùy ý.”** Sai. Idempotency và side effect là trách nhiệm API.
- **“HTTP/2 ở browser đồng nghĩa HTTP/2 ở origin.”** Sai. Mỗi proxy có thể đổi HTTP version.
- **“HTTP cache và HPACK dynamic table là cùng một cache.”** Sai. Một bên lưu representation, bên kia mã hóa metadata.
- **“Connection: keep-alive của HTTP/1.1 được gửi nguyên sang HTTP/2.”** Sai. Connection-specific headers không hợp lệ trong HTTP/2.
- **“CORS hoặc mTLS tự động thay phân quyền theo orderId.”** Sai. Cần policy xác thực/phân quyền phù hợp mỗi tài nguyên.
- **“HTTP/3 luôn nhanh hơn HTTP/2.”** Không thể suy chỉ từ tên version; cần đo theo network, tải và hạ tầng.

## 21. Bài tập tự kiểm tra

**Tình huống A.** Client gửi ba GET gần nhau và dùng một TCP/TLS connection HTTP/2. Có bao nhiêu HTTP requests? Có nhất thiết ba TCP connections không?

**Tình huống B.** Stream 1 chứa `GET /slow`, stream 3 chứa `GET /fast`. Server có thể trả response hoàn chỉnh của stream 3 trước stream 1 không? Vì sao điều đó khác HTTP/1.1 pipelining?

**Tình huống C.** HTTP/2 client nhận HEADERS với `END_HEADERS` nhưng chưa có `END_STREAM`. Có được kết luận response đã kết thúc chưa?

**Tình huống D.** Một HEADERS frame không có `END_HEADERS`; implementation muốn gửi DATA của stream khác trước CONTINUATION. Có hợp lệ không?

**Tình huống E.** Stream 5 là GET không body. Vì sao HEADERS của request có thể có cả `END_HEADERS` và `END_STREAM`, nhưng server vẫn trả response trên stream 5?

**Tình huống F.** Origin trả `200` cùng JSON lớn hơn 16 KB. Có bắt buộc toàn bộ response nằm trong một DATA frame không?

**Tình huống G.** Một response có `Content-Encoding: gzip`, và header block được HPACK mã hóa. Cơ chế nào nén JSON body, cơ chế nào nén metadata?

**Tình huống H.** Client chỉ thấy một stream đứng sau khi tải file lớn; connection và stream windows khác nhau thế nào khi tìm nguyên nhân?

**Tình huống I.** HTTP/2 đã có multiplexing, nhưng một TCP packet bị mất khiến nhiều stream chậm. Có mâu thuẫn không?

**Tình huống J.** Client nhận `RST_STREAM` cho stream 1 nhưng stream 3 vẫn có `200` hoàn chỉnh. Có cần đóng cả connection không?

**Tình huống K.** Server gửi `GOAWAY`. Có phải client đã nhận một HTTP response `503` cho tất cả requests chưa xong không?

**Tình huống L.** Java `HttpClient` được cấu hình `Version.HTTP_2` nhưng `response.version()` hiển thị HTTP/1.1. Có phải method `GET` đã sai ngữ nghĩa không?

**Tình huống M.** Browser DevTools ghi `h2`, nhưng origin ghi HTTP/1.1. Hãy mô tả một kiến trúc khiến cả hai đều đúng.

**Tình huống N.** CDN có bản cache fresh và trả `200` cho `GET /v1/products/42`. Có thể khẳng định origin vừa nhận HTTP/2 stream tương ứng không?

**Tình huống O.** Conditional request có `If-None-Match` trả `304 Not Modified`. Response này có body JSON không? Tình huống cache trả `200` với body diễn ra như thế nào?

**Tình huống P.** Client gửi `POST /v1/orders` trên stream HTTP/2; origin commit nhưng response bị mất do stream reset. Retry ngay có thể gây vấn đề gì?

**Tình huống Q.** Gateway chuyển HTTP/1.1 upstream response chứa `Connection: close` sang HTTP/2 client. Có được copy nguyên header ấy vào HEADERS frame HTTP/2 không?

**Tình huống R.** HTTP/2 server trả response với `:status=308` và `location=/v2/products/42`. Client tự theo redirect sẽ phát sinh gì? Có bắt buộc dùng TCP connection mới?

### Gợi ý đáp án

1. **A:** Ba HTTP requests logic, có thể là ba streams trên **một connection**; không bắt buộc ba TCP sockets.
2. **B:** Có. Stream IDs cho phép trả response theo tiến triển của từng stream, không buộc FIFO như HTTP/1.1 pipelining trên cùng connection.
3. **C:** Chưa. `END_HEADERS` chỉ báo header block hoàn chỉnh; stream còn có thể mang DATA/trailers cho đến END_STREAM.
4. **D:** Không. Chuỗi CONTINUATION của header block chưa hoàn tất phải tuân thủ quy tắc liên tiếp, không chen DATA của stream khác.
5. **E:** Client đã kết thúc **chiều gửi request** trên stream đó; server vẫn có thể gửi response ở chiều còn lại.
6. **F:** Không. DATA frames có giới hạn payload; body có thể được chia nhiều DATA frames, chịu flow-control.
7. **G:** `gzip` nén representation/body; HPACK mã hóa/nén header field section.
8. **H:** Stream window giới hạn DATA riêng của stream; connection window giới hạn tổng DATA của connection. Nếu một trong hai hết hạn mức mà không được WINDOW_UPDATE phù hợp, sender phải chờ.
9. **I:** Không. HTTP/2 giải quyết ràng buộc FIFO response ở tầng HTTP nhưng vẫn chịu TCP-level HOL khi mất packet.
10. **J:** Không nhất thiết. `RST_STREAM` hủy stream 1; các streams khác trên cùng connection có thể tiếp tục.
11. **K:** Không. `GOAWAY` là frame điều khiển connection, không phải HTTP status `503`. Client cần xem trạng thái/Last-Stream-ID và policy retry.
12. **L:** Không. Có thể fallback do endpoint, TLS/ALPN hoặc cấu hình; semantics của GET/status vẫn giữ nguyên.
13. **M:** Browser ↔ CDN dùng h2, CDN/gateway ↔ origin dùng HTTP/1.1; proxy chuyển framing giữa các chặng.
14. **N:** Không. CDN cache HIT có thể trả response mà không forward request tới origin.
15. **O:** `304` không có body. Cache có bản lưu phù hợp có thể revalidate với origin nhận `304`, rồi trả `200` và body lưu cho client không tự gửi precondition.
16. **P:** POST không idempotent mặc định; retry có thể tạo đơn trùng. Cần idempotency key được server hỗ trợ hoặc đối soát trạng thái.
17. **Q:** Không. `Connection` là header kiểu hop-by-hop HTTP/1.x, không hợp lệ trong HTTP/2 message; proxy phải xử lý theo từng chặng.
18. **R:** Redirect tạo **request HTTP mới**, có thể trên stream mới của cùng HTTP/2 connection nếu đích/chính sách cho phép; không bắt buộc TCP mới.

---

**Ghi nhớ:** **HTTP/2 vẫn là HTTP về ngữ nghĩa**, nhưng truyền request–response bằng **binary frames** (có header 9 byte) trên các **streams định danh riêng** cùng chia sẻ một **TCP connection**. Nhờ multiplexing, nhiều requests tiến triển đồng thời và response có thể hoàn tất **khác thứ tự request**, không bị ràng buộc FIFO như HTTP/1.1 pipelining. **HPACK** nén header metadata; **flow control** bằng windows/WINDOW_UPDATE kiểm soát DATA; **RST_STREAM/GOAWAY** quản lý lỗi và lifecycle ở các phạm vi khác nhau. HTTP/2 vẫn chịu TCP-level HOL, giới hạn tài nguyên và tác dụng phụ nghiệp vụ; khi debug phải xác định **stream nào, frame nào, connection/chặng nào, có HTTP response hoàn chỉnh không, và origin đã xử lý đến đâu** trước khi retry hoặc quy kết lỗi cho giao thức.
