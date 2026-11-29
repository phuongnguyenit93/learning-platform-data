# HTTP/3: QUIC, các luồng truyền và quan hệ với TLS

Một trình duyệt tải trang sản phẩm qua HTTPS: request đầu lấy HTML, request tiếp theo tải ảnh, rồi ứng dụng gọi `GET /v1/products/42` và `GET /v1/reviews?productId=42`. Nếu endpoint hỗ trợ **HTTP/3**, những request này có thể đi trên **nhiều QUIC streams của một QUIC connection**. Khi gói mang dữ liệu của ảnh bị mất, việc phục hồi dữ liệu trên stream ảnh không nhất thiết chặn các stream API khác chỉ vì mọi stream dùng chung một dòng byte TCP — bởi HTTP/3 **không dùng TCP**.

HTTP/3 vẫn là **HTTP**: URL, method `GET`/`POST`, status code `200`/`404`, `Content-Type`, `ETag`, `Cache-Control`, `Location` và body vẫn giữ ngữ nghĩa của giao thức HTTP. Thứ thay đổi là **cách tổ chức dữ liệu và bảo vệ kết nối**. HTTP/3 truyền message bằng **HTTP/3 frames trên QUIC streams**; QUIC dùng **UDP datagrams** để vận chuyển những QUIC packets, đồng thời cung cấp reliability, flow control, congestion control và bảo mật dựa trên **TLS 1.3 tích hợp**.

Bài này thuộc chương **Kết nối và phiên bản** của module **HTTP request–response fundamentals**. Mục tiêu không chỉ là nhớ “HTTP/3 = QUIC + UDP” mà còn biết đọc một request–response thật, phân biệt HTTP status với lỗi QUIC, lý giải stream/connection/TLS, quan sát downgrade/fallback và tránh retry thao tác ghi dữ liệu một cách nguy hiểm.

## 1. Kết quả học tập

Sau khi hoàn thành bài, bạn có thể:

1. So sánh **HTTP/1.1**, **HTTP/2** và **HTTP/3** theo HTTP semantics, framing, transport, multiplexing và bảo mật.
2. Phân biệt **UDP datagram**, **QUIC packet**, **QUIC frame**, **QUIC stream**, **HTTP/3 frame** và **HTTP request**.
3. Mô tả cách HTTP/3 dùng **client-initiated bidirectional streams** cho request–response và **unidirectional streams** cho control/QPACK.
4. Giải thích việc **TLS 1.3 handshake nằm trong QUIC CRYPTO frames**, vai trò ALPN `h3` và cách QUIC bảo vệ các packets sau khi thiết lập khóa phù hợp.
5. Hiểu vì sao **QUIC Initial protection không tự bảo đảm bí mật** như dữ liệu 1-RTT đã xác thực.
6. Mô tả các giai đoạn kết nối, **0-RTT**, **1-RTT**, TLS resumption, kiểm soát **replay** và các rủi ro với `POST`.
7. Giải thích **loss recovery theo stream**, congestion control và flow control chung; so sánh HOL ở HTTP/1.1/HTTP/2/HTTP/3.
8. Hiểu **connection IDs**, NAT rebinding, connection migration, path validation, idle timeout và graceful shutdown.
9. Đọc **HEADERS**, **DATA**, `:method`/`:status`, **QPACK**, **SETTINGS** và **GOAWAY** đúng tầng.
10. Dùng `curl`, browser DevTools và Java để kiểm tra khả năng hỗ trợ HTTP/3 mà không suy đoán upstream protocol hay trạng thái nghiệp vụ.

## 2. HTTP semantics không đổi khi chuyển phiên bản

Xét URL:

```text
https://api.example.test/v1/products/42?locale=vi
```

Ngữ nghĩa request:

- **Scheme:** `https`.
- **Authority:** `api.example.test`.
- **Path/query:** `/v1/products/42?locale=vi`.
- **Method:** `GET`.
- **Representation mong muốn:** có thể dùng `Accept: application/json` và `Accept-Language: vi`.

Biểu diễn dễ đọc của HTTP/1.1:

```http
GET /v1/products/42?locale=vi HTTP/1.1
Host: api.example.test
Accept: application/json
Accept-Language: vi

```

Biểu diễn **logic** của HTTP/3 header field section tương ứng:

```text
:method         GET
:scheme         https
:authority      api.example.test
:path           /v1/products/42?locale=vi
accept          application/json
accept-language vi
```

Response logic của HTTP/3:

```text
:status         200
content-type    application/json; charset=utf-8
cache-control   public, max-age=60
etag            "product42-v7"
vary            accept-language

DATA body:
{"id":42}
```

Đây là dạng để **người đọc hiểu**, không phải bytes HTTP/3 gửi nguyên như các dòng văn bản trên UDP. HTTP/3 mã hóa header fields bằng **QPACK**, đặt field section vào **HEADERS frames**, còn body đi qua **DATA frames** trên QUIC request stream.

**HTTP/3 không thay ý nghĩa `200`, `304`, `404`, `307`, `308` hoặc `500`.** Nó cũng không biến `POST` thành idempotent, không tự xác thực token và không làm HTTP cache hiểu quyền người dùng.

### 2.1. So sánh nhanh các phiên bản

| Tiêu chí | HTTP/1.1 | HTTP/2 | HTTP/3 |
| --- | --- | --- | --- |
| HTTP semantics | Phương thức/status/fields/body | Cùng semantics | Cùng semantics |
| Biểu diễn request line | Văn bản HTTP/1.x | Pseudo-headers | Pseudo-headers |
| Framing | Start line, headers, body/framing | Binary HTTP/2 frames | HTTP/3 frames trên QUIC |
| Transport cơ bản | TCP | TCP | **QUIC trên UDP** |
| Multiplexing trên một connection | Không có stream IDs; có pipelining theo FIFO | HTTP streams xen kẽ frames | QUIC streams cho nhiều request–response |
| Header compression | Không tích hợp HPACK/QPACK | **HPACK** | **QPACK** |
| TLS với HTTPS | TLS trên TCP | TLS trên TCP, thường ALPN `h2` | **TLS 1.3 tích hợp trong QUIC**, thường ALPN `h3` |
| HOL chính | Pipelined response FIFO | TCP byte-order HOL khi packet loss | Tránh HOL liên stream do TCP byte-order, nhưng còn giới hạn khác |
| Kết thúc body | Content-Length/chunked/quy tắc no-body | DATA/END_STREAM | HTTP/3 frames và kết thúc chiều QUIC stream |
| Connection migration | Không tích hợp trong TCP theo cách QUIC | Không tích hợp trong TCP | QUIC connection IDs/path validation hỗ trợ theo điều kiện |

Không dùng bảng này để kết luận HTTP/3 luôn nhanh hơn HTTP/2; kết quả phụ thuộc mạng, packet loss, RTT, endpoint và implementation.

## 3. Sơ đồ tầng: HTTP/3 khác QUIC và TLS ra sao?

Một nhầm lẫn phổ biến là xem “HTTP/3 frame”, “QUIC frame” và “UDP packet” như cùng một đối tượng.

```mermaid
flowchart TB
    A["HTTP application\nGET /products, POST /orders, 200/404, JSON"] --> B["HTTP/3\nHEADERS, DATA, SETTINGS, GOAWAY, QPACK"]
    B --> C["QUIC streams\nDòng byte độc lập có thứ tự trong từng stream"]
    C --> D["QUIC transport\nSTREAM/CRYPTO/ACK/MAX_DATA/... frames, packets"]
    D --> E["UDP datagrams\nIP/network"]
    T["TLS 1.3 handshake, key schedule\nđược QUIC sử dụng tích hợp"] --> D
```

**Phân biệt từng đơn vị:**

| Đơn vị | Tầng | Ví dụ | Bẫy thường gặp |
| --- | --- | --- | --- |
| HTTP request logic | HTTP semantics | `GET /v1/products/42` | Không đồng nhất với một packet |
| HTTP/3 HEADERS frame | HTTP/3 | Field section QPACK chứa `:method` | Không phải QUIC STREAM frame |
| HTTP/3 DATA frame | HTTP/3 | Một phần JSON body | Không phải UDP datagram |
| QUIC stream | QUIC | Request stream ID `0` | Có thể chứa nhiều HTTP/3 frames |
| QUIC STREAM frame | QUIC transport | Bytes của một stream tại offset | Có thể chỉ mang một phần HTTP/3 frame |
| QUIC packet | QUIC transport | Protected packet chứa nhiều QUIC frames | Một datagram có thể chứa hơn một QUIC packet |
| UDP datagram | UDP/IP | Dữ liệu gửi giữa địa chỉ/port | Không cung cấp reliability/ordering như TCP |
| TLS handshake message | TLS trong QUIC | ClientHello, ServerHello, Certificate... | Không được gửi như TLS records chạy trên TCP |

**Một HTTP/3 request không bằng một QUIC packet.** Request có thể trải qua nhiều HTTP/3 frames, nhiều QUIC STREAM frames, nhiều QUIC packets và nhiều UDP datagrams. Ranh giới của chúng **không bắt buộc trùng nhau**.

### 3.1. Chuỗi đóng gói theo ý tưởng

```text
HTTP message:
  GET /v1/products/42

HTTP/3 request stream:
  HEADERS (:method=GET, :path=/v1/products/42, ...)
  [request body nếu có]

QUIC:
  STREAM frame(stream=0, offset=0, bytes của HTTP/3 HEADERS ...)
  ACK/control frames nếu cần

QUIC packet:
  QUIC packet header + protected payload

UDP:
  UDP datagram chứa một hoặc nhiều QUIC packets

IP:
  Chuyển datagram qua mạng đến endpoint
```

Ở chiều ngược, mỗi lớp giải mã phần của mình để HTTP application nhận được **method, URI, status, headers và body** tương đương các phiên bản cũ.

## 4. QUIC là gì và vì sao HTTP/3 dùng QUIC?

**QUIC** là transport protocol có khả năng truyền dữ liệu đáng tin cậy trên **UDP**, dùng streams và có cơ chế bảo mật TLS 1.3 tích hợp. QUIC không phải “UDP thuần không kiểm soát”, cũng không phải một biến thể của TCP chạy ở lớp ứng dụng.

QUIC cung cấp các chức năng quan trọng:

1. **Thiết lập kết nối**, quản lý phiên bản QUIC và thông số transport.
2. **Bảo mật**, đàm phán khóa và chứng thực endpoint dựa trên TLS 1.3.
3. **Reliable delivery** cho stream data theo cơ chế QUIC, cùng mất gói/ACK/retransmission ở mức transport.
4. **Multiplexing nhiều streams** trên một QUIC connection.
5. **Flow control** ở mức connection và stream.
6. **Congestion control** để thích nghi tình trạng mạng.
7. **Connection IDs**, hỗ trợ migration/path validation theo điều kiện.
8. **Connection close** và quản lý lỗi tại phạm vi transport.

### 4.1. “UDP không bảo đảm nhận đủ” có mâu thuẫn với QUIC đáng tin cậy?

Không. UDP chuyển **datagrams** mà không tự cung cấp byte-stream reliability như TCP. **QUIC triển khai reliability ở phía trên UDP** bằng packet numbers, ACKs, loss detection và retransmission của **dữ liệu trong frames khi cần**, không nhất thiết phát lại nguyên QUIC packet mất.

```mermaid
sequenceDiagram
    participant C as QUIC sender
    participant N as Network
    participant S as QUIC receiver

    C->>N: Packet P1 chứa STREAM data (offset 0..999)
    N-->>S: P1 được chuyển
    C->>N: Packet P2 chứa STREAM data (offset 1000..1999)
    Note over N: P2 bị mất
    C->>N: Packet P3 chứa STREAM data của stream khác
    N-->>S: P3 đến được
    S-->>C: ACK thông tin packets đã nhận
    Note over C: Loss recovery phát hiện dữ liệu thiếu
    C->>S: Packet mới với STREAM bytes cần truyền lại
    Note over S: Tái dựng dữ liệu theo offset của từng stream
```

Đây là mô hình khái niệm, không mô tả đầy đủ QUIC ACK ranges, PTO hay congestion algorithm. Nó cho thấy **QUIC vẫn phục hồi dữ liệu** dù transport nền là UDP.

### 4.2. QUIC packet number không phải HTTP request ID

Mỗi QUIC packet mang thông tin packet number phục vụ transport, còn mỗi QUIC stream có ID riêng; request logic lại có method/path/tracing ID.

| Mã định danh | Phạm vi | Không đại diện cho |
| --- | --- | --- |
| QUIC packet number | Packet number space tương ứng của QUIC connection | HTTP request ID |
| QUIC stream ID | Một stream trên một QUIC connection | User ID, product ID |
| Connection ID | Nhận diện QUIC connection qua thay đổi path phù hợp | HTTP session đăng nhập |
| Request/trace ID ứng dụng | Correlation qua nhiều dịch vụ | QUIC packet/stream |
| `Idempotency-Key` | Theo hợp đồng API để tránh side effect trùng | Transport-level ACK |

Không dùng packet/stream ID để xác thực user hoặc để suy thao tác `POST` đã commit hay chưa.

## 5. TLS 1.3 và QUIC: tích hợp như thế nào?

HTTP/3 sử dụng QUIC, và **QUIC tích hợp TLS 1.3 để đàm phán khóa/bảo mật**. Đây là điểm rất khác so với mô hình HTTP/2 qua **TLS records trên TCP**.

### 5.1. HTTP/2/TLS/TCP so với HTTP/3/QUIC/TLS

```mermaid
flowchart LR
    subgraph H2["HTTPS + HTTP/2"]
      A2["HTTP/2 frames"] --> T2["TLS record layer"] --> C2["TCP"] --> U2["IP"]
    end
    subgraph H3["HTTPS + HTTP/3"]
      A3["HTTP/3 frames"] --> S3["QUIC streams/packets"] --> U3["UDP/IP"]
      T3["TLS 1.3 handshake + secrets"] --> S3
    end
```

- **HTTP/2 HTTPS:** TCP handshake, TLS handshake/record protection, HTTP/2 frames bên trong TLS-protected TCP byte stream.
- **HTTP/3:** QUIC xử lý transport và bảo vệ packets; TLS 1.3 cung cấp handshake messages và key schedule được QUIC dùng. Không có cùng lớp **TLS record protocol** bọc mọi HTTP bytes như cách thường làm với TCP.

### 5.2. TLS handshake messages đi qua CRYPTO frames

Trong QUIC, các thông điệp TLS 1.3 handshake như ClientHello, ServerHello, Certificate/CertificateVerify và Finished được chuyên chở trong **QUIC CRYPTO frames** theo những encryption levels thích hợp.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client QUIC/TLS
    participant S as Server QUIC/TLS

    C->>S: QUIC Initial, CRYPTO: TLS ClientHello (ALPN h3)
    S-->>C: Initial/Handshake: ServerHello và TLS handshake messages
    Note over C,S: Trao đổi chứng chỉ, xác thực, dẫn xuất khóa
    C->>S: Handshake: TLS Finished (theo quy trình)
    Note over C,S: Khi có khóa 1-RTT và điều kiện protocol đáp ứng
    C->>S: QUIC 1-RTT STREAM: HTTP/3 HEADERS request
    S-->>C: QUIC 1-RTT STREAM: HTTP/3 HEADERS/DATA response
```

Sơ đồ giản lược các bước packet và trạng thái TLS/QUIC, không cố định mọi ACK hay thứ tự từng datagram. Các packet types và levels không trùng hoàn toàn theo cách một application nhìn thấy handshake.

### 5.3. ALPN h3 xác định HTTP/3

Trong TLS handshake qua QUIC, **ALPN** dùng để chọn application protocol, thường là `h3` cho HTTP/3. Việc hai phía đều “có QUIC” chưa đủ để khẳng định payload là HTTP/3: QUIC có thể chuyên chở giao thức ứng dụng khác.

Phân biệt:

- **QUIC version** (ví dụ QUIC v1) nói về phiên bản transport.
- **ALPN protocol `h3`** nói về ứng dụng HTTP/3 trên QUIC.
- **HTTP method/status** vẫn là ngữ nghĩa HTTP, độc lập với số hiệu QUIC packet.
- **TLS certificate** cần được xác thực cho endpoint/authority theo chính sách tương ứng.

### 5.4. QUIC Initial protection không đồng nghĩa bí mật tuyệt đối

Trong QUIC v1, **Initial packets** được bảo vệ bằng khóa suy ra từ thông tin công khai của connection theo quy tắc. Điều này giúp chống một số nhiễu/lỗi định dạng nhưng **không cung cấp tính bí mật tương đương 1-RTT application traffic** trước một người quan sát có thể suy ra Initial keys.

**Không đưa credentials bí mật vào chỗ tùy ý của QUIC Initial** với giả định “đã mã hóa nên không ai thấy”. Các HTTP/3 requests thông thường được bảo vệ bằng application data keys thích hợp sau handshake hoặc cơ chế 0-RTT có điều kiện.

### 5.5. TLS 1.3 là bắt buộc với HTTP/3 qua QUIC

Không có “HTTP/3 plain UDP không mã hóa” giống kiểu HTTP/1.1 qua HTTP cleartext thông thường. QUIC tích hợp TLS 1.3 trong handshake/packet protection và HTTP/3 khai thác kênh này.

Tuy vậy:

- Có TLS **không thay thế** kiểm tra `Authorization`/session.
- Có QUIC **không bảo đảm** mọi upstream từ CDN tới origin cũng dùng QUIC.
- Có certificate hợp lệ **không bảo đảm** route, business logic hoặc dữ liệu trả về là đúng.
- Gói mã hóa **không che hoàn toàn** IP/port, kích thước, timing và một số transport metadata; threat model bảo mật vẫn cần đánh giá.

## 6. Các giai đoạn kết nối: Initial, Handshake, 1-RTT

QUIC có nhiều packet types và **packet number spaces** để phục vụ handshake/loss recovery, thường được nhóm thành Initial, Handshake và Application Data packet number spaces; 0-RTT và 1-RTT có mối quan hệ cụ thể với application data space theo protocol.

### 6.1. Một hành trình kết nối mới

```mermaid
sequenceDiagram
    participant B as Browser
    participant E as HTTP/3 Edge

    Note over B,E: 1. Client biết địa chỉ và chọn thử h3
    B->>E: UDP/QUIC Initial: TLS ClientHello + ALPN h3
    Note over E: Có thể thực hiện address validation/Retry theo policy
    E-->>B: QUIC Initial/Handshake messages
    B->>E: Hoàn tất handshake/proof phù hợp
    Note over B,E: Khóa application data và ALPN h3 đã sẵn sàng
    B->>E: HTTP/3 control stream: SETTINGS
    E-->>B: HTTP/3 control stream: SETTINGS
    B->>E: Request stream: HEADERS GET /v1/products/42
    E-->>B: Cùng stream: HEADERS :status=200 + DATA
```

Sơ đồ minh họa thứ tự khái niệm, không có nghĩa mọi SETTINGS và request bắt buộc được gửi/nhận tuần tự như từng dòng trước khi phần sau được phép xuất hiện. Quy tắc thiết lập streams/control và xử lý SETTINGS quyết định thời điểm.

### 6.2. Initial, Handshake và 1-RTT không phải HTTP status

| Khái niệm | Tầng | Ý nghĩa |
| --- | --- | --- |
| QUIC Initial packet | QUIC transport/TLS setup | Bắt đầu kết nối/trao đổi dữ liệu handshake ban đầu |
| Handshake packet | QUIC transport/TLS setup | Chuyên chở dữ liệu handshake ở level phù hợp |
| 1-RTT protected packet | QUIC transport | Chuyên chở application data sau khi có khóa phù hợp |
| `:status=200` | HTTP/3 | HTTP response thành công |
| `:status=401` | HTTP/3 | HTTP authentication semantics |
| `:status=504` | HTTP/3 | Gateway timeout nếu một HTTP response thật đã được tạo |

Không đọc một QUIC handshake failure thành “HTTP 500”. Nếu HTTP/3 chưa tạo response, application có thể chỉ nhận lỗi transport hoặc TLS verification.

## 7. 0-RTT: gửi sớm không đồng nghĩa an toàn khi replay

Với **TLS 1.3 resumption**, một client có thông tin cần thiết từ kết nối trước có thể sử dụng **QUIC 0-RTT** để gửi application data sớm trước khi handshake mới hoàn tất. Mục tiêu là giảm độ trễ trong điều kiện thích hợp.

### 7.1. Một luồng 0-RTT minh họa

```mermaid
sequenceDiagram
    participant C as Client đã có resumption state
    participant S as HTTP/3 Server

    Note over C,S: Có TLS resumption context từ kết nối trước
    C->>S: QUIC Initial ClientHello
    C->>S: 0-RTT application data (nếu được phép)
    Note over S: Server chấp nhận hoặc từ chối early data
    S-->>C: Handshake/1-RTT responses theo protocol
    Note over C: Nếu 0-RTT bị từ chối, cần xử lý gửi lại an toàn
```

0-RTT là **tùy chọn**, không bảo đảm mọi kết nối HTTP/3 sẽ được phép dùng. Nó có giới hạn về resumption, server settings và threat model.

### 7.2. Replay risk là điểm cốt lõi

Early data 0-RTT có thể có **rủi ro replay**: kẻ tấn công trong một số điều kiện có thể khiến early data được xử lý lặp. Vì vậy không được mặc định đưa các thao tác **không an toàn về side effect** như `POST /v1/payments` hoặc `POST /v1/orders` vào 0-RTT chỉ để tiết kiệm một RTT.

```text
GET /v1/products/42
  Thường safe/idempotent theo HTTP semantics,
  nhưng cần xem auth và chính sách origin.

POST /v1/payments
  Có thể ghi nhận giao dịch tiền.
  Không mặc định an toàn cho 0-RTT hoặc replay.

DELETE /v1/orders/123
  Idempotent về intended effect nhưng không được xếp là
  phương thức safe; chính sách early-data vẫn phải cân nhắc.
```

Client và server cần tuân thủ các yêu cầu về **early data**, kiểm soát replay và hợp đồng API. Trường `Early-Data`/status `425 Too Early` có thể xuất hiện trong các cơ chế HTTP liên quan khi server không muốn xử lý request có rủi ro replay trong early data.

### 7.3. 425 Too Early không phải lỗi QUIC packet

`425 Too Early` là **HTTP response status**, được dùng trong trường hợp phù hợp để từ chối xử lý request có khả năng replay từ early data. Nó không phải một QUIC frame type hay TLS alert.

Không suy rằng mọi `425` đều chỉ do HTTP/3: cơ chế early data là một vấn đề của HTTP/TLS, và việc status xuất hiện còn phụ thuộc server/middlebox.

### 7.4. Idempotency key không xóa mọi replay risk

`Idempotency-Key` có thể giúp API tránh side effect trùng nếu server triển khai đúng. Nhưng header này **không tự biến mọi thao tác thành an toàn khi 0-RTT replay**. Cần cả chính sách nhận early data, xác thực, lưu khóa idempotency, thời hạn key và kiểm tra kết quả.

**Thông điệp:** 0-RTT là cơ hội tối ưu **latency**, không phải bảo đảm xử lý đúng một lần.

## 8. HTTP/3 streams: luồng request và luồng điều khiển khác nhau

Một QUIC connection có thể chứa **bidirectional** và **unidirectional streams**. HTTP/3 dùng chúng cho những mục đích khác nhau.

### 8.1. Client-initiated bidirectional streams cho HTTP requests

Một request HTTP/3 thông thường được client gửi trên **client-initiated bidirectional QUIC stream**. Client gửi request ở một chiều, server trả response ở chiều ngược của **cùng stream**.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server

    Note over C,S: QUIC connection A
    C->>S: Bidi stream 0: HEADERS GET /slow
    C->>S: Bidi stream 4: HEADERS GET /fast
    C->>S: Bidi stream 8: HEADERS GET /image
    S-->>C: Bidi stream 4: :status=200 + DATA + FIN
    S-->>C: Bidi stream 8: :status=200 + DATA + FIN
    S-->>C: Bidi stream 0: :status=200 + DATA + FIN
```

Ở QUIC v1, **client-initiated bidirectional stream IDs** có dạng `0, 4, 8, 12, ...`. Điều này **khác HTTP/2** (client-created streams thường có IDs lẻ như 1, 3, 5).

Stream ID chỉ có ý nghĩa trên **QUIC connection tương ứng**, không phải HTTP user ID hoặc order ID.

### 8.2. Quy tắc stream ID của QUIC

QUIC stream ID có các bit mã hóa **bên khởi tạo** và **hướng giao tiếp**. Bảng ví dụ:

| Loại QUIC stream | Dãy ID ví dụ | Vai trò có thể có |
| --- | --- | --- |
| Client-initiated bidirectional | `0, 4, 8, 12, ...` | HTTP/3 request streams |
| Server-initiated bidirectional | `1, 5, 9, ...` | QUIC hỗ trợ loại này; HTTP/3 không dùng làm request stream thông thường |
| Client-initiated unidirectional | `2, 6, 10, ...` | Client control/QPACK streams |
| Server-initiated unidirectional | `3, 7, 11, ...` | Server control/QPACK/push streams nếu phù hợp |

Không tự gán `stream 0 = connection control` như HTTP/2: **QUIC stream 0 là client-initiated bidirectional stream hợp lệ và thường là request đầu**.

### 8.3. Luồng uni cho HTTP/3 control

Mỗi endpoint HTTP/3 có **unidirectional control stream** riêng để gửi các frame kiểm soát kết nối như `SETTINGS` và `GOAWAY`.

```mermaid
flowchart LR
    C["HTTP/3 Client"] -->|"Client control uni stream\nSETTINGS, ..."| S["HTTP/3 Server"]
    S -->|"Server control uni stream\nSETTINGS, GOAWAY, ..."| C
    C -->|"Bidi request stream 0\nGET /products"| S
    S -->|"Response trên cùng bidi stream 0\n:status=200 + DATA"| C
```

- Control stream **không phải** một HTTP request thông thường.
- `SETTINGS` của HTTP/3 được gửi trên control stream theo quy tắc (frame đầu sau stream type).
- Việc không nhận đúng control stream/SETTINGS hoặc thấy frame ở chỗ không hợp lệ có thể gây **HTTP/3 connection error**, không phải tự động `400` cho một request.
- **HTTP/3 PING** không phải một frame HTTP/3 tương đương HTTP/2 PING; QUIC có cơ chế PING ở tầng transport.

### 8.4. QPACK encoder/decoder streams

HTTP/3 dùng **QPACK** để nén header field sections. QPACK có các **unidirectional streams** chuyên dụng cho encoder instructions và decoder feedback:

```text
Client-to-server:
  HTTP/3 request bidi streams
  HTTP/3 control uni stream
  QPACK encoder uni stream
  QPACK decoder uni stream

Server-to-client:
  Cùng request bidi streams (chiều response)
  HTTP/3 control uni stream
  QPACK encoder uni stream
  QPACK decoder uni stream
```

QPACK dynamic table có trạng thái theo hướng; một HTTP/3 HEADERS field section có thể bị chờ nếu tham chiếu entry chưa tới decoder. Đây là **compression-level blocking**, dù QUIC streams ở transport độc lập.

### 8.5. Có thể có push streams, nhưng không nên phụ thuộc server push

HTTP/3 định nghĩa cơ chế push trong giao thức, dùng thêm stream/control metadata phù hợp, nhưng nhiều browser hiện đại không hỗ trợ hoặc không khuyến khích dựa vào server push. Một API REST thông thường nên tối ưu cache, HTTP requests và preload theo nhu cầu thay vì giả định mọi HTTP/3 client nhận server push.

## 9. HTTP/3 frames trên request stream: HEADERS, DATA, trailers

HTTP/3 có các **frame types ở tầng HTTP/3**, khác với **QUIC frames**.

| HTTP/3 frame | Thường xuất hiện ở đâu? | Vai trò |
| --- | --- | --- |
| **HEADERS** | Request stream hoặc các vị trí được phép | Mang QPACK-encoded header field section |
| **DATA** | Request stream | Mang body bytes |
| **SETTINGS** | Control stream | Thiết lập tham số HTTP/3 |
| **GOAWAY** | Control stream | Thông báo ngừng nhận request mới/graceful shutdown |
| **MAX_PUSH_ID** | Control stream | Liên quan cơ chế push nếu dùng |
| **CANCEL_PUSH** | Control stream | Liên quan hủy push |
| **PUSH_PROMISE** | Request stream trong trường hợp push phù hợp | Thông báo push promise |

Các frame như `STREAM`, `ACK`, `CRYPTO`, `MAX_DATA` hoặc `PATH_CHALLENGE` thuộc **QUIC transport**, **không** phải HTTP/3 frame types.

### 9.1. Request GET không có body

```text
Client bidi stream 0, send direction:
  HTTP/3 HEADERS:
    :method    GET
    :scheme    https
    :authority api.example.test
    :path      /v1/products/42
    accept     application/json
  QUIC stream FIN (kết thúc chiều request)

Server bidi stream 0, response direction:
  HTTP/3 HEADERS:
    :status      200
    content-type application/json
  HTTP/3 DATA:
    {"id":42}
  QUIC stream FIN (kết thúc chiều response)
```

Dạng text chỉ mô tả **giá trị sau khi giải mã QPACK**. Trên wire, field section được mã hóa chứ không phải những dòng văn bản `:method GET`.

### 9.2. POST có request body và response body

```mermaid
sequenceDiagram
    participant C as HTTP/3 Client
    participant O as HTTP/3 Origin

    C->>O: Bidi stream 4: HEADERS (:method POST, :path /v1/orders)
    C->>O: Bidi stream 4: DATA JSON request body
    C->>O: Bidi stream 4: QUIC FIN chiều request
    Note over O: Auth, validate, transaction
    O-->>C: Bidi stream 4: HEADERS (:status=201, location=...)
    O-->>C: Bidi stream 4: DATA JSON response
    O-->>C: Bidi stream 4: QUIC FIN chiều response
```

**Lưu ý:** FIN của QUIC đánh dấu kết thúc **chiều truyền trên stream**, không phải bắt buộc đóng toàn bộ QUIC connection. Các request streams khác có thể còn hoạt động.

### 9.3. Không có END_STREAM bit như HTTP/2

HTTP/2 dùng cờ `END_STREAM` trên HTTP/2 HEADERS/DATA frames. HTTP/3 dùng framing trên **QUIC streams**, và khi một phía hoàn tất chiều gửi thì QUIC stream kết thúc bằng **FIN** theo transport rules.

**Không viết mã parse HTTP/3 bằng cách đi tìm `END_STREAM` trên HEADERS frame** như HTTP/2. Đây là một thay đổi quan trọng khi nghiên cứu low-level protocol.

### 9.4. Header trailers

Một HTTP/3 message có thể có **trailer field section** bằng HEADERS frame ở vị trí cuối phù hợp, sau phần DATA. Pseudo-headers như `:method` hoặc `:status` không được đưa vào trailer để “đổi” request/response status giữa chừng.

```text
Response stream:
  HEADERS :status=200, content-type=application/octet-stream
  DATA    body part A
  DATA    body part B
  HEADERS checksum=... (trailers nếu được hỗ trợ)
  FIN
```

Trailers là một phần của **cùng HTTP response**, không phải response mới trên cùng stream.

## 10. Content-Length, Transfer-Encoding và ranh giới body

HTTP/1.1 có thể dùng `Content-Length`, `Transfer-Encoding: chunked` hoặc close-delimited framing cho response. HTTP/3 **không dùng chunked transfer coding** để phân định body, vì QUIC stream và HTTP/3 DATA framing đã có cách xác định ranh giới.

### 10.1. HTTP/3 body không bị “chunked” theo HTTP/1.1

```http
HTTP/1.1 200 OK
Content-Type: application/json
Transfer-Encoding: chunked

9
{"id":42}
0

```

Đoạn trên là **ví dụ wire-style HTTP/1.1** với chunk size `9` cho body ASCII 9 byte. Không gửi nguyên `Transfer-Encoding: chunked` khi chặng sau là HTTP/3.

Mô hình HTTP/3 tương đương:

```text
HEADERS:
  :status      200
  content-type application/json

DATA:
  {"id":42}

QUIC FIN chiều response
```

`Transfer-Encoding` là field kiểu HTTP/1.x hop-by-hop và không được chuyển nguyên sang HTTP/3 như một header ứng dụng thông thường.

### 10.2. Content-Length có thể tồn tại, nhưng phải khớp

```text
HEADERS:
  :status         200
  content-type    application/json
  content-length  9

DATA:
  {"id":42}
FIN
```

`Content-Length` nếu được gửi phải thỏa quy tắc tính **số byte body**, không phải số ký tự Unicode của Java String. Trong HTTP/3, stream/framing quy định việc truyền/kết thúc, còn `Content-Length` là metadata và cần nhất quán với body thực sự. Nếu không nhất quán, HTTP message không hợp lệ.

### 10.3. Không thể đọc status/body bằng cách nhìn raw UDP

- UDP packet có thể bị mất hoặc đến không theo thứ tự.
- QUIC STREAM frames có offsets, có thể gói một phần HTTP/3 frame.
- HTTP/3 HEADERS cần QPACK decoder.
- Body có thể được chia thành nhiều DATA frames.
- Connection/TLS bảo vệ payload nên packet capture không mặc nhiên hiện JSON hoặc `:status`.

Dùng HTTP client/QUIC stack hoặc tooling phù hợp để phân tích. Không tự ghép các UDP datagrams rồi tìm chuỗi `HTTP/3 200 OK`; chuỗi start line đó **không nằm trên wire** như HTTP/1.x.

## 11. QPACK: nén trường và nguy cơ blocking ở tầng nén

HTTP/3 dùng **QPACK**, không dùng HPACK của HTTP/2. QPACK có:

- **Static table** các field entries phổ biến.
- **Dynamic table** khi được cấp capacity.
- **Encoder stream** để cập nhật dynamic entries.
- **Decoder stream** gửi feedback/acknowledgments.
- **Required Insert Count** và cơ chế giải mã các dynamic references.
- **Blocked-stream budget**, bao gồm `SETTINGS_QPACK_BLOCKED_STREAMS`.

### 11.1. Vì sao không lấy nguyên HPACK dùng cho QUIC?

HPACK tận dụng thứ tự header blocks trên một TCP byte stream. QUIC request streams có thể tiến triển độc lập, nên header section tham chiếu một dynamic entry có thể đến **trước** instruction tạo entry đó trên QPACK encoder stream.

```mermaid
sequenceDiagram
    participant E as QPACK encoder
    participant R as HTTP/3 request stream
    participant ES as QUIC QPACK encoder stream
    participant D as QPACK decoder

    E->>ES: INSERT entry A
    E->>R: HEADERS tham chiếu A
    R->>D: Field section đến trước INSERT A
    Note over D: Chưa thể giải mã trường cần A → blocked tạm thời
    ES->>D: INSERT A đến
    Note over D: Có thể giải mã tiếp HEADERS
```

Điểm học chính: **QUIC tránh một loại transport HOL nhưng không có nghĩa không thể bị chờ ở tầng QPACK**, application hoặc congestion.

### 11.2. QPACK không phải HTTP cache

| Cơ chế | Lưu/điều khiển gì? |
| --- | --- |
| QPACK dynamic table | Field entries phục vụ **nén metadata** trong ngữ cảnh connection |
| Browser HTTP cache | Representation được phép cache theo HTTP semantics |
| CDN shared cache | Response representation phục vụ nhiều client nếu policy cho phép |
| Application cache/Redis | Dữ liệu ứng dụng theo TTL/invalidation riêng |
| TLS resumption state | Thông tin phục vụ kết nối bảo mật kế tiếp |
| QUIC connection ID | Nhận diện đường liên lạc transport qua path thay đổi |

Không dùng QPACK dynamic table để suy `ETag` còn fresh hay user đã đăng nhập. Ngữ nghĩa cache/session vẫn độc lập.

## 12. Vì sao HTTP/3 giảm transport head-of-line blocking?

**Head-of-line blocking (HOL)** phải được phân biệt theo tầng.

### 12.1. HTTP/1.1 pipelining: chờ do thứ tự response

```mermaid
sequenceDiagram
    participant C as Client HTTP/1.1
    participant S as Server
    C->>S: GET /slow
    C->>S: GET /fast (pipelined)
    Note over S: /fast sẵn sàng nhưng response phải FIFO
    S-->>C: Response /slow
    S-->>C: Response /fast
```

HTTP/1.1 pipelining trên **cùng TCP connection** yêu cầu final responses đúng thứ tự requests, nên response nhanh đứng sau không thể vượt response chậm trước.

### 12.2. HTTP/2: multiplexing giải quyết FIFO tầng HTTP

HTTP/2 dùng stream IDs để xen kẽ frames và có thể hoàn tất `/fast` trước `/slow`. Nhưng các HTTP/2 frames đi trong **một TCP byte stream có thứ tự**: nếu TCP segment ở giữa mất, TCP receiver có thể giữ các bytes phía sau đến khi phần thiếu được phục hồi, làm nhiều HTTP/2 streams phải đợi ở transport.

### 12.3. HTTP/3: QUIC streams được tái dựng độc lập

Ở QUIC, mỗi stream có offsets/reassembly riêng. Packet loss làm thiếu dữ liệu trên stream A **không mặc nhiên ngăn receiver giao dữ liệu đã nhận đủ của stream B** chỉ vì A có một đoạn byte bị mất.

```mermaid
sequenceDiagram
    participant C as QUIC Sender
    participant N as Network
    participant S as QUIC Receiver

    C->>N: Packet mang STREAM A bytes đầu
    N-->>S: Nhận A bytes đầu
    C->>N: Packet mang STREAM A bytes tiếp
    Note over N: Packet này mất
    C->>N: Packet mang STREAM B bytes hoàn chỉnh
    N-->>S: Nhận đủ B
    Note over S: B có thể tiến triển dù A còn thiếu
    C->>S: Truyền lại STREAM A bytes đã thiếu
    Note over S: A tiếp tục khi đủ dữ liệu theo offset
```

Sơ đồ không khẳng định hai streams dùng đường mạng độc lập; chúng vẫn dùng chung **QUIC connection/congestion control**.

### 12.4. Những nút thắt HTTP/3 vẫn còn

- **Congestion control chung:** mất gói/RTT thay đổi có thể làm giảm tốc độ gửi của **toàn connection**.
- **Flow control connection/stream:** sender phải tôn trọng hạn mức receiver.
- **QPACK blocked references:** HEADERS có thể cần đợi dynamic inserts.
- **CPU/memory:** parser, TLS, JSON, backend vẫn tốn tài nguyên.
- **Server queueing/database:** một truy vấn chậm vẫn chậm dù truyền bằng QUIC.
- **Application dependencies:** `POST` tạo đơn rồi `GET` đơn hàng phụ thuộc giao dịch.
- **UDP filtering/middlebox/NAT:** HTTP/3 có thể không kết nối được hoặc mất ổn định trên một số đường mạng.

**HTTP/3 giảm một loại HOL, không bảo đảm mọi response hoàn tất độc lập tuyệt đối.**

## 13. Flow control và congestion control: đừng nhầm

QUIC có **flow control** để bảo vệ receiver và **congestion control** để thích nghi đường mạng. Chúng là hai nhóm giới hạn khác nhau.

### 13.1. Flow control từng stream và toàn connection

QUIC dùng giới hạn dữ liệu theo stream/connection, thông báo bằng các transport frames như:

- `MAX_STREAM_DATA`: cấp thêm hạn mức dữ liệu có thể gửi trên stream cụ thể.
- `MAX_DATA`: cấp thêm hạn mức dữ liệu có thể gửi trên toàn connection.
- `MAX_STREAMS`: thay đổi giới hạn số streams peer có thể mở theo loại stream.
- `STREAM_DATA_BLOCKED`/`DATA_BLOCKED`: các tín hiệu liên quan khi sender bị chặn bởi hạn mức.

```mermaid
flowchart TD
    Q["QUIC connection\nMAX_DATA window"] --> A["Request stream 0\nMAX_STREAM_DATA"]
    Q --> B["Request stream 4\nMAX_STREAM_DATA"]
    Q --> C["Request stream 8\nMAX_STREAM_DATA"]
    A --> DA["HTTP/3 DATA /slow"]
    B --> DB["HTTP/3 DATA /fast"]
    C --> DC["HTTP/3 DATA /image"]
```

Một application đọc response chậm có thể khiến flow-control window của stream không được tăng kịp. Nếu connection-level window cũng cạn, **các stream khác** có thể bị ảnh hưởng.

### 13.2. Congestion control

Congestion control dựa trên quan sát ACK/loss/RTT và thuật toán được QUIC stack triển khai, điều chỉnh lượng dữ liệu có thể đang bay trên mạng. **Nhiều streams chia sẻ connection-level congestion control**, nên stream nhanh không thể sử dụng bandwidth vô hạn khi đường mạng tắc.

Không phải “HTTP/3 dùng UDP” thì có thể bỏ qua congestion control. QUIC transport vẫn phải thực hiện cơ chế kiểm soát nghẽn phù hợp.

### 13.3. Giới hạn đồng thời không phải một con số vĩnh viễn

QUIC kiểm soát số streams được mở; HTTP/3 còn cần phục vụ các uni control/QPACK streams. Client có thể đợi khi stream limit đã đạt, và server có thể chủ động điều chỉnh limits theo policy.

Không kết luận **một QUIC connection cho phép vô hạn requests đồng thời**, hoặc “chỉ một socket nên server không tốn memory”.

## 14. Connection ID, NAT rebinding và connection migration

TCP connection thường được nhận diện bởi tuple địa chỉ/port ở các endpoint tương ứng. Khi client đổi từ Wi-Fi sang mạng di động, TCP connection cũ thường không tiếp tục như cũ.

QUIC dùng **connection IDs** để giúp một connection được nhận diện **không phụ thuộc hoàn toàn vào IP/port tuple** khi path thay đổi theo cách hợp lệ.

### 14.1. Ví dụ thay đổi mạng

```mermaid
sequenceDiagram
    participant C as Điện thoại
    participant S as HTTP/3 Server

    Note over C,S: QUIC connection A qua Wi-Fi
    C->>S: QUIC packets, source path Wi-Fi
    Note over C: Chuyển sang mạng di động / NAT rebinding
    C->>S: QUIC packets với connection ID/path mới hợp lệ
    Note over S,C: QUIC thực hiện path validation khi cần
    S-->>C: Responses trên path mới sau khi được phép
    Note over C,S: Có thể tiếp tục connection A, tùy điều kiện
```

Đây là **khả năng** của QUIC, không phải bảo đảm mọi sự kiện chuyển mạng đều không gián đoạn. Thành công phụ thuộc endpoint, connection IDs, transport parameters, server policy, path validation, NAT/firewall và trạng thái ứng dụng.

### 14.2. QUIC PATH_CHALLENGE và PATH_RESPONSE

QUIC có các transport frames **`PATH_CHALLENGE`** và **`PATH_RESPONSE`** để kiểm tra khả năng nhận dữ liệu tại path tương ứng. Điều này hỗ trợ chống giả mạo địa chỉ và quyết định dùng đường truyền mới.

**Không nhầm** PATH_CHALLENGE với HTTP authentication challenge `401 WWW-Authenticate`. Một cái thuộc transport path validation, một cái thuộc HTTP semantics.

### 14.3. Connection ID không phải session token

- Connection ID dùng ở **transport**, có thể được thay đổi/luân chuyển theo policy.
- Session cookie hoặc bearer token dùng ở **ứng dụng**.
- Một user có thể dùng nhiều QUIC connections.
- Một QUIC connection có thể vận chuyển nhiều HTTP request streams.
- CDN/gateway có thể tiếp tục phân tách các chặng, không có connection ID chung end-to-end.

Không dùng connection ID như khóa duy nhất để phân quyền `/v1/orders/123`.

## 15. Address validation, Retry và chống khuếch đại

Trước khi xác minh client thực sự nhận dữ liệu ở địa chỉ khai báo, server QUIC cần hạn chế nguy cơ bị lợi dụng để gửi lưu lượng lớn tới địa chỉ bị giả mạo.

### 15.1. Anti-amplification limit

Trong QUIC v1, khi **chưa xác minh địa chỉ của client** theo quy tắc, server chịu giới hạn **tối đa ba lần lượng byte đã nhận** cho lượng byte được phép gửi tới địa chỉ chưa được xác minh.

Mô hình:

```text
Server mới nhận 1.200 byte từ địa chỉ chưa validated.

=> Giới hạn amplification liên quan tối đa 3 × 1.200 = 3.600 byte
   cho lượng bytes được gửi trước khi address validation hoàn tất,
   theo quy tắc và trạng thái QUIC tương ứng.

Đây KHÔNG phải giới hạn body HTTP/3 tối đa là 3.600 byte.
```

Giới hạn được điều chỉnh khi server nhận thêm dữ liệu hoặc đã validate address. Nó thuộc **bảo vệ transport**, không phải quota API.

### 15.2. QUIC Retry

Server có thể dùng **Retry** để yêu cầu client chứng minh khả năng nhận dữ liệu tại địa chỉ trước khi tiếp tục thiết lập connection trong chính sách phù hợp.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as QUIC Server

    C->>S: Initial (ClientHello)
    S-->>C: Retry token (nếu server chọn cơ chế này)
    C->>S: Initial tiếp theo kèm token
    Note over S: Xác minh token/address theo quy tắc
    S-->>C: Tiếp tục TLS/QUIC handshake
```

Retry là cơ chế QUIC transport; **không phải HTTP `307 Temporary Redirect`** và không tự đổi URL hoặc method của request nghiệp vụ.

### 15.3. Tại sao handshake có thể chậm hơn kỳ vọng?

- UDP bị chặn hoặc mất gói.
- Server cần Retry/address validation.
- Server chưa nhận đủ Initial bytes hoặc chứng chỉ/handshake flights.
- TLS certificate validation hoặc ALPN không khớp.
- Network RTT cao và policy không cho 0-RTT.
- Middlebox/MTU/packet size gây khó khăn.

Không đổ mọi chậm do handshake cho HTTP controller hoặc database; request có thể **chưa tới HTTP layer**.

## 16. Kết nối HTTP/3 được phát hiện/chọn như thế nào?

Một HTTPS URL **không tự chứng minh** client dùng HTTP/3. Client phải biết endpoint có hỗ trợ và thiết lập QUIC/ALPN phù hợp. Có nhiều cơ chế discovery/truyền thông năng lực, nhưng nguyên tắc là **HTTP/3 là lựa chọn của client+server+network**, không phải thứ người dùng ép bằng đường dẫn API.

### 16.1. Alt-Svc

Server đang trả HTTP/1.1 hoặc HTTP/2 có thể quảng bá HTTP/3 bằng field:

```http
HTTP/1.1 200 OK
Alt-Svc: h3=":443"; ma=86400
Content-Type: text/plain
Content-Length: 2

OK
```

`Alt-Svc` thông báo có **alternative service** hỗ trợ `h3` tại port tương ứng trong thời hạn gợi ý; client có thể chọn thử theo policy. Nó **không phải HTTP redirect**: browser không bắt buộc đổi URL, và không có response `301`/`308` chỉ vì có `Alt-Svc`.

Một số môi trường còn có cơ chế DNS HTTPS records hoặc thông tin phiên trước giúp discovery. Không nên coi một `Alt-Svc` đơn lẻ là cam kết UDP/QUIC đã thông suốt trên mọi mạng.

### 16.2. UDP 443 và fallback

HTTP/3 thường dùng UDP port **443** ở HTTPS endpoint. Nếu UDP bị lọc, QUIC không thiết lập được, ALPN không chọn `h3` hoặc server không có cấu hình H3, client có thể **fallback sang HTTP/2/TCP/TLS hoặc HTTP/1.1** tùy policy/công cụ.

```mermaid
flowchart TD
    U["Client có HTTPS URL"] --> D{"Đã biết/có thể thử HTTP/3?"}
    D -->|"Có"| Q["Thử QUIC + TLS1.3 + ALPN h3"]
    Q --> S{"Kết nối thành công?"}
    S -->|"Có"| H3["HTTP/3 streams trên QUIC"]
    S -->|"Không"| F["Thử protocol khác nếu client policy cho phép"]
    D -->|"Không"| F
    F --> H2["HTTP/2 qua TLS/TCP nếu thương lượng được"]
    F --> H1["HTTP/1.1 qua TCP/TLS nếu phù hợp"]
```

Sơ đồ diễn tả khả năng tổng quát, không mô tả mọi logic **Happy Eyeballs** hoặc thử đồng thời trong browser cụ thể.

### 16.3. HTTP/3 không đơn giản là “bật cờ h3” ở application

Để phục vụ h3, endpoint/gateway cần:

- QUIC-capable HTTP/3 stack.
- UDP listeners và routing phù hợp.
- TLS certificate/trust và ALPN `h3`.
- Configuration cho HTTP/3 control/QPACK, stream/connection limits.
- Hạ tầng LB/CDN/firewall hiểu hoặc chuyển tiếp UDP/QUIC theo thiết kế.
- Metrics và retry/fallback/timeout policy phù hợp.

Một Spring MVC controller đơn thuần không tự mở UDP listener hoặc QUIC endpoint chỉ nhờ `@GetMapping`.

## 17. HTTP/3 qua CDN, gateway và origin: version là theo từng chặng

```mermaid
flowchart LR
    C["Browser"] -->|"HTTP/3 + QUIC/UDP + TLS1.3"| E["CDN Edge"]
    E -->|"HTTP/2 + TLS/TCP"| G["API Gateway"]
    G -->|"HTTP/1.1 TCP/TLS"| O["Java Origin"]
```

Trong kiến trúc này:

- **Browser** thấy kết nối h3.
- **CDN** giải mã HTTP/3 request, có thể dùng QPACK cho header fields của chặng browser.
- **CDN → gateway** có thể nói HTTP/2/HPACK.
- **Gateway → origin** có thể nói HTTP/1.1 text framing.
- **Origin** vẫn xử lý cùng method/URI/body, nhưng không có QUIC connection ID của browser làm peer socket.

### 17.1. Một request qua ba cơ chế framing

```mermaid
sequenceDiagram
    participant C as Client HTTP/3
    participant E as CDN Edge
    participant G as Gateway HTTP/2
    participant O as Origin HTTP/1.1

    C->>E: QUIC stream 0: HEADERS GET /v1/products/42
    Note over E: QPACK decode + route/cache policy
    E->>G: HTTP/2 stream 1: HEADERS GET /v1/products/42
    Note over G: HPACK decode + route
    G->>O: GET /v1/products/42 HTTP/1.1
    O-->>G: HTTP/1.1 200 + body
    G-->>E: HTTP/2 :status=200 + DATA
    E-->>C: HTTP/3 :status=200 + DATA/FIN
```

Mũi tên là giao tiếp **logic**; không giả định mỗi request luôn cùng một socket upstream. Nếu CDN cache HIT, bước tới gateway/origin **có thể hoàn toàn không diễn ra**.

### 17.2. Hop-by-hop metadata và TLS boundaries

- `Connection: keep-alive` và `Transfer-Encoding: chunked` từ HTTP/1.1 không hợp lệ để copy nguyên thành fields HTTP/3.
- `:authority`, `:scheme`, `:path` được chuyển đổi theo target URI và routing policy.
- TLS/QUIC security tới CDN **không tự kéo dài đến origin**; mỗi hop có transport/security khác.
- `Forwarded`/`X-Forwarded-Proto` chỉ nên được tin khi proxy đáng tin tạo/chuẩn hóa theo trust boundary.
- Một proxy không nên dùng client-controlled forwarded host để tạo redirect/authority hoặc quyền truy cập nội bộ không an toàn.

### 17.3. Stream ID và connection ID không đi end-to-end

Một QUIC stream 0 ở browser có thể được chuyển sang HTTP/2 stream 1 ở CDN → gateway, rồi thành HTTP/1.1 request ở origin. **Không có stream ID hay QPACK table thống nhất xuyên các chặng**.

Muốn correlation, dùng request ID/tracing được thiết kế như `traceparent`, với bảo vệ dữ liệu nhạy cảm và xác thực nguồn theo policy.

## 18. HTTP cache, ETag, 304: không phụ thuộc transport

HTTP cache vẫn áp dụng khi client dùng HTTP/3. Ví dụ origin trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60
ETag: "product42-v7"
Vary: Accept-Language

{"id":42}
```

HTTP/3 phía client có thể nhận biểu diễn tương đương dưới dạng `:status=200` và regular fields `content-type`, `cache-control`, `etag`, `vary` cùng body DATA.

### 18.1. Cache HIT không cần QUIC request tới origin

```mermaid
sequenceDiagram
    participant B as Browser
    participant E as CDN Cache
    participant O as Origin

    B->>E: HTTP/3 GET /v1/products/42
    alt Có bản cache fresh hợp lệ
        E-->>B: HTTP/3 200 + DATA từ cache
        Note over O: Không có request upstream cho lượt này
    else Cache stale, có ETag
        E->>O: Conditional GET + If-None-Match
        O-->>E: 304 Not Modified, không có body
        E-->>B: HTTP/3 200 + DATA từ representation đã lưu
    else Cache MISS
        E->>O: GET /v1/products/42
        O-->>E: 200 + body
        E-->>B: HTTP/3 200 + DATA
    end
```

`304 Not Modified` **không có response body**. Cache dùng bản đã lưu khi validator phù hợp, không dùng QPACK dynamic table để lấy JSON.

### 18.2. Cache-Control khác TLS/QUIC

| Header/cơ chế | Tác dụng |
| --- | --- |
| `Cache-Control: public, max-age=60` | Điều khiển khả năng lưu và freshness theo HTTP semantics |
| `Cache-Control: private` | Hạn chế shared cache lưu response cho người dùng riêng |
| `Cache-Control: no-store` | Chỉ thị cache không lưu theo quy tắc |
| `ETag` / `If-None-Match` | Revalidation representation |
| `Vary: Accept-Language` | Phân biệt cached variants theo request fields |
| QUIC connection ID | Nhận diện transport connection |
| QPACK dynamic table | Nén header field sections |
| TLS session resumption | Hỗ trợ bắt tay bảo mật kết nối sau |

Đừng coi `public` là phù hợp với mọi dữ liệu cá nhân; API có token/cookie phải thiết kế cache policy đúng thông tin được phép chia sẻ.

## 19. Redirect, content negotiation và HTTP/3

### 19.1. Redirect vẫn là response HTTP 3xx

```text
HTTP/3 response stream:
  HEADERS:
    :status  308
    location /v2/products/42
  FIN
```

Nếu client tự theo redirect, nó tạo **request HTTP mới**, thường trên stream mới của connection phù hợp nếu đích/policy cho phép. Redirect không phải QUIC Retry. **QUIC Retry** xác minh địa chỉ trong connection setup, không mang `Location` tới URL khác.

Nhắc lại:

- `307`/`308`: giữ method/body khi client tự theo.
- `303`: thường dẫn đến GET, trừ HEAD.
- `301`/`302`: có hành vi tương thích lịch sử cho một số POST.
- Redirect sang authority khác: phải kiểm soát credential/cookie scope, TLS và origin authorization.

### 19.2. Content negotiation

Request HTTP/3:

```text
:method          GET
:scheme          https
:authority       api.example.test
:path            /v1/reports/7
accept           application/pdf
accept-language  vi
accept-encoding  gzip, br
```

Response có thể:

```text
:status          200
content-type     application/pdf
content-language vi
vary             accept, accept-language
DATA             bytes PDF
FIN
```

**Content negotiation không phụ thuộc QUIC stream ID**. Với hai streams cùng path nhưng `Accept-Language` khác nhau, server có thể chọn hai representations khác nhau. Shared cache cần xem `Vary` và chính sách cache để tránh trả sai variant.

`Accept-Encoding` và `Content-Encoding` là chuyện **content coding body** (gzip/br), không phải **QPACK nén header field section**.

### 19.3. HTTP status và QUIC error là hai thứ

`404 Not Found` hay `415 Unsupported Media Type` vẫn là HTTP status trong field `:status` của response. QUIC connection failure, TLS alert hoặc QPACK decode error có thể xảy ra **trước khi có response HTTP nào**.

Không tự tạo status “HTTP 0” như mã HTTP chuẩn khi không nhận được response; một SDK có thể dùng 0 theo quy ước riêng nhưng cần nêu rõ đó **không phải** HTTP status.

## 20. Stream cancellation, graceful shutdown và lỗi

HTTP/3 có lỗi ở **phạm vi request stream**, **phạm vi HTTP/3 connection** và **phạm vi QUIC transport**. Cần xác định lỗi thuộc tầng nào và request đã nhận response hoàn chỉnh chưa.

### 20.1. Hủy một stream không buộc đóng cả connection

QUIC có các cơ chế như **RESET_STREAM** và **STOP_SENDING**, với ý nghĩa và hướng truyền riêng. Chúng có thể dùng để chấm dứt dữ liệu một stream, trong khi các streams khác vẫn có thể tiếp tục.

```mermaid
sequenceDiagram
    participant C as HTTP/3 Client
    participant S as HTTP/3 Server

    C->>S: Stream 0: GET /download
    C->>S: Stream 4: GET /status
    S-->>C: Stream 0: HEADERS :status=200
    Note over C,S: Stream 0 bị hủy/reset trước khi body đủ
    S-->>C: Stream 4: HEADERS :status=200 + DATA + FIN
    Note over C,S: QUIC connection có thể tiếp tục với stream 4
```

Nếu client mới nhận `:status=200` rồi stream reset trước body hoàn chỉnh, **không được coi download đã thành công**. Cần xử lý truncated transfer, checksum/expected length hoặc contract ứng dụng.

### 20.2. HTTP/3 GOAWAY

HTTP/3 dùng **GOAWAY** frame trên control stream để thông báo hướng ngừng cấp request mới trên connection theo quy tắc. Điều này giúp graceful shutdown/drain và giúp client biết nên tạo connection khác cho request tương lai.

```mermaid
sequenceDiagram
    participant C as HTTP/3 Client
    participant S as HTTP/3 Server

    C->>S: Bidi stream 0: GET /a
    C->>S: Bidi stream 4: GET /b
    Note over S: Chuẩn bị drain
    S-->>C: Control uni stream: GOAWAY
    Note over C: Không mở request streams mới vượt giới hạn GOAWAY
    S-->>C: Trả các responses có thể hoàn tất theo quy tắc
    Note over C,S: Đóng QUIC connection khi phù hợp
    C->>S: Trên QUIC connection mới: GET /c
```

Mũi tên cuối thuộc **connection mới**, không phải một stream mới trên connection đang drain. GOAWAY không phải HTTP `503` và không đảm bảo mọi request đang chạy đều thành công.

### 20.3. QUIC CONNECTION_CLOSE

QUIC có **CONNECTION_CLOSE** để kết thúc transport connection, có thể mang transport hoặc application error code phù hợp. Nó khác HTTP/3 GOAWAY:

| Tín hiệu | Tầng | Ý nghĩa chung |
| --- | --- | --- |
| `GOAWAY` | HTTP/3 | Ngừng nhận streams/requests mới theo hướng graceful |
| `RESET_STREAM` | QUIC transport | Một stream bị reset |
| `STOP_SENDING` | QUIC transport | Peer muốn bên kia ngừng gửi dữ liệu trên stream |
| `CONNECTION_CLOSE` | QUIC transport | Đóng cả QUIC connection |
| HTTP `503` | HTTP semantics | Một HTTP response status thật |
| HTTP `504` | HTTP semantics | Gateway timeout nếu response này được tạo |

Không chuyển mọi QUIC error thành HTTP `500`; nhiều lỗi xảy ra **không có response**.

### 20.4. H3 error codes và QUIC error codes

HTTP/3 định nghĩa application error codes như `H3_REQUEST_REJECTED`, `H3_FRAME_UNEXPECTED`, `H3_MESSAGE_ERROR` trong những tình huống phù hợp. QUIC transport cũng có transport error codes riêng.

**`H3_REQUEST_REJECTED`** có ý nghĩa đặc biệt trong cân nhắc retry: dùng khi request bị từ chối **mà chưa có xử lý ứng dụng** theo ý nghĩa protocol. Nhưng **không suy rằng mọi stream reset đều chưa xử lý**; cần đọc đúng code và thời điểm.

## 21. Retry, idempotency và response thất lạc

QUIC loss recovery giúp truyền bytes đáng tin cậy trong khi connection hoạt động, nhưng **không bảo đảm exactly-once effect cho thao tác nghiệp vụ**.

### 21.1. Một POST đã commit, response bị mất

```mermaid
sequenceDiagram
    participant C as Mobile Client h3
    participant E as CDN/Gateway
    participant O as Order Service
    participant D as Database

    C->>E: HTTP/3 POST /v1/orders
    E->>O: Forward POST
    O->>D: COMMIT order #123
    D-->>O: Ghi thành công
    Note over C,E: QUIC path lỗi/stream reset trước khi response tới client
    O-->>E: 201 Created + Location
    Note over C: Không biết chắc side effect đã xảy ra
```

Client không nhận `201` **không chứng minh** đơn chưa được tạo. Nếu retry `POST` không có hợp đồng idempotency, nguy cơ tạo đơn trùng vẫn tồn tại như ở HTTP/1.1/2.

### 21.2. Retry theo method và kết quả thực tế

| Method | HTTP semantics | Retry sau lỗi QUIC |
| --- | --- | --- |
| `GET`/`HEAD` | Safe/idempotent | Thường có thể retry có kiểm soát nếu lỗi tạm thời và server đúng semantics |
| `PUT`/`DELETE` | Idempotent theo intended effect | Cân nhắc preconditions, side effects, status có thể khác lần sau |
| `POST` | Không idempotent mặc định | Cần idempotency key được server hỗ trợ hoặc đối soát |
| `PATCH` | Không idempotent mặc định | Phụ thuộc patch semantics và contract |
| Stream bị reject trước xử lý theo code phù hợp | Protocol signal riêng | Client có thể cân nhắc retry theo quy tắc và hợp đồng API |
| Connection mất sau khi gửi request | Trạng thái xử lý có thể không rõ | Không retry bừa thao tác ghi |

### 21.3. Idempotency-Key

Một API có thể định nghĩa:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: create-order-req-001

{"productId":42,"quantity":1}
```

Dạng HTTP/1.1 trên chỉ để dễ đọc. Trong HTTP/3, `Idempotency-Key` là một regular header field được mã hóa bằng QPACK, không phải QUIC transport frame.

Server phải triển khai cơ chế nhận biết key, đối chiếu payload, lưu trạng thái giao dịch và trả kết quả phù hợp. **Chỉ gửi header này không tự bảo đảm exactly once.**

### 21.4. Tránh retry amplification

Nếu client, CDN, gateway và service nội bộ đều retry 3 lần cho lỗi downstream, lượng request có thể bị khuếch đại rất mạnh. Hãy xác định tầng chịu trách nhiệm retry, giới hạn số lần, total deadline, exponential backoff/jitter và cách đối soát khi response bị mất.

**0-RTT, stream migration và QUIC ACK đều không thay thế chính sách retry nghiệp vụ.**

## 22. Connection timeout, idle timeout và giữ kết nối

QUIC quản lý **idle timeout** và trạng thái connection theo transport parameters; application HTTP client có thể có request deadlines riêng. Hai loại thời gian này **không đồng nhất**.

| Loại timeout/giới hạn | Liên quan | Khi xảy ra |
| --- | --- | --- |
| DNS/connect attempt | Client/network | Không thể tới endpoint theo thời hạn |
| QUIC handshake timeout | QUIC/TLS setup | Không hoàn tất connection establishment |
| QUIC idle timeout | Connection không có hoạt động phù hợp | Kết thúc connection khi nhàn rỗi theo policy |
| HTTP request deadline | API/HTTP client | Hủy/timeout request cụ thể |
| Application read/write timeout | HTTP stack/IO | Không có tiến triển theo chính sách |
| Server request processing timeout | Backend handler | Request quá chậm xử lý |
| QPACK blocked-stream wait | Header decoder | HEADERS đang chờ dynamic inserts |
| Connection migration/path validation | QUIC transport | Cần kiểm tra path mới, có thể ảnh hưởng latency |

QUIC có PING transport frame và khả năng keepalive tùy policy, **không phải HTTP/1.1 `Connection: keep-alive`**. Không gửi `Connection: close` trong HTTP/3 như header để bảo server đóng UDP socket: connection-specific fields của HTTP/1.x không hợp lệ trong h3.

## 23. Java: điều Java 17 HttpClient làm được và chưa làm được

`java.net.http.HttpClient` của **Java 17** hỗ trợ HTTP/1.1 và HTTP/2, **không có `HttpClient.Version.HTTP_3`** trong API chuẩn Java 17. Vì vậy không thể lấy ví dụ JDK 17 rồi tuyên bố nó đã mở QUIC/HTTP/3.

### 23.1. Dùng Java 17 để học HTTP semantics và kiểm tra fallback h2/h1

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class HttpSemanticsClient {
    public static void main(String[] args)
            throws IOException, InterruptedException {

        HttpClient client = HttpClient.newBuilder()
            .version(HttpClient.Version.HTTP_2)
            .connectTimeout(Duration.ofSeconds(3))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

        HttpRequest req = HttpRequest.newBuilder()
            .uri(URI.create(
                "https://api.example.test/v1/products/42?locale=vi"))
            .timeout(Duration.ofSeconds(5))
            .header("Accept", "application/json")
            .header("Accept-Language", "vi")
            .GET()
            .build();

        HttpResponse<String> res = client.send(
            req, HttpResponse.BodyHandlers.ofString());

        System.out.println("Actual HTTP version: " + res.version());
        System.out.println("HTTP status: " + res.statusCode());
        System.out.println("Content-Type: " +
            res.headers().firstValue("Content-Type").orElse("(absent)"));
        System.out.println(res.body());
    }
}
```

Diễn giải:

1. `Version.HTTP_2` yêu cầu/ưu tiên h2 theo chính sách JDK; kết quả thực có thể là HTTP/2 hoặc HTTP/1.1 tùy endpoint.
2. `res.version()` chỉ nói phiên bản **trên chặng Java client**, không nói origin phía sau gateway dùng gì.
3. `res.statusCode()` là HTTP status, không phải QUIC error code.
4. JDK 17 không tự biến request trên thành HTTP/3 chỉ vì máy chủ hỗ trợ h3.
5. `api.example.test` là domain minh họa, cần thay bằng endpoint đang hoạt động và được phép kiểm thử.
6. `BodyHandlers.ofString()` lấy representation body thành chuỗi, không tự parse JSON thành object hoặc chứng minh việc CDN đã gọi origin.

### 23.2. Muốn dùng HTTP/3 trong ứng dụng Java phải có implementation hỗ trợ

Để chạy HTTP/3 client/server trong ứng dụng Java, cần một **HTTP/3 + QUIC implementation** được hỗ trợ bởi runtime, framework, thư viện hoặc proxy phù hợp. Những yêu cầu kỹ thuật có thể gồm:

- QUIC transport và TLS 1.3 tích hợp.
- HTTP/3 frames, QPACK, control/request streams.
- ALPN `h3`, certificate validation.
- UDP networking, connection lifecycle, flow control/recovery.
- Fallback/observability/retry an toàn.

Không thể dùng Java `Socket` hoặc `SSLSocket` TCP đơn thuần để tự tạo kết nối QUIC; cũng không đủ chỉ thêm header `Upgrade: h3` như cách nâng cấp HTTP/1.1.

### 23.3. Spring controller vẫn giữ logic REST

Trong một kiến trúc có HTTP/3 gateway trước Java origin, controller có thể giữ nguyên:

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

Browser có thể gọi HTTP/3 tới gateway; gateway giải mã và forward HTTP/2/1.1 tới origin; controller vẫn nhận method/path/headers/body theo HTTP semantics.

**Có Spring annotation không có nghĩa service trực tiếp hỗ trợ UDP/QUIC**; phải xem capability của hạ tầng và protocol trên từng chặng.

## 24. curl: kiểm tra HTTP/3 trên đường mạng thật

Dùng `curl` hỗ trợ HTTP/3/QUIC để thực hành trên endpoint được phép kiểm thử. Một số bản curl **không được build HTTP3**; kiểm tra capability trước.

### 24.1. Xem build và protocol

```bash
curl --version
```

Tìm feature `HTTP3` và thông tin backend QUIC/TLS phù hợp. Nếu không có, một lệnh `--http3` có thể báo **không hỗ trợ từ binary**, không phải bằng chứng server không hỗ trợ.

### 24.2. So sánh h1/h2/h3

```bash
# Thay hostname minh họa bằng endpoint có thật và được phép thử.
curl --verbose --http1.1 \
  'https://api.example.test/v1/products/42'

curl --verbose --http2 \
  'https://api.example.test/v1/products/42'

# Chỉ nếu curl build có HTTP/3/QUIC:
curl --verbose --http3 \
  'https://api.example.test/v1/products/42'

# Chỉ HTTP/3, không fallback theo tùy chọn công cụ:
curl --verbose --http3-only \
  'https://api.example.test/v1/products/42'
```

**`--http3` và `--http3-only` khác nhau**: tùy chọn đầu cho phép cơ chế fallback theo cách curl hỗ trợ; tùy chọn sau yêu cầu thử riêng h3. Nếu UDP bị chặn, `--http3-only` có thể thất bại trong khi `--http2` thành công.

### 24.3. In version/status thực tế

```bash
curl --silent --show-error --output /dev/null \
  --write-out 'status=%{http_code} version=%{http_version}\n' \
  --http3 'https://api.example.test/v1/products/42'
```

Đọc version thực tế của request, **không chỉ cờ đã truyền**. Nếu có fallback, kết quả có thể là HTTP/2/1.1.

### 24.4. Quan sát Alt-Svc và headers

```bash
# Xem response headers; endpoint có thể hoặc không quảng bá Alt-Svc.
curl --include --http2 \
  'https://api.example.test/v1/products/42'

# Sử dụng Alt-Svc cache riêng cho bài lab, nếu curl hỗ trợ.
curl --verbose --alt-svc altsvc-cache.txt \
  'https://api.example.test/v1/products/42'
```

**Lưu ý:** ví dụ `altsvc-cache.txt` có thể tạo file cục bộ trong môi trường thực hành của người học; nó không phải thao tác đang được worker thực hiện trong repository. Chỉ dùng trong một thư mục lab và chỉ khi cần quan sát Alt-Svc; nội dung cache được quản lý theo công cụ.

`Alt-Svc` là gợi ý alternative service, **không phải redirect** và không đảm bảo curl ngay lập tức dùng h3 nếu backend hoặc network không hỗ trợ.

### 24.5. Không nhầm content compression với QUIC/TLS

```bash
curl --include --compressed --http3 \
  'https://api.example.test/v1/products/42'
```

`--compressed` liên quan `Accept-Encoding` và xử lý **content coding** của response. Nó không “bật QUIC encryption” và không phải cờ “bật QPACK”. QPACK vốn thuộc HTTP/3 framing khi version thực tế là h3.

### 24.6. Bảo vệ dữ liệu trong verbose logs

`curl --verbose`/`--trace` có thể in Authorization, cookie, token, query hoặc nội dung cá nhân nếu request thật có dùng. Khi chia sẻ logs, che dữ liệu nhạy cảm; không đưa bearer token/secret vào ví dụ công khai.

## 25. Browser DevTools và quan sát đúng chặng

Browser Network panel có thể hiển thị protocol `h3`, `h2` hoặc `http/1.1`. Trong hạ tầng có CDN:

- **`h3` ở browser** nói về chặng browser → edge.
- Không chứng minh **edge → origin** là QUIC.
- Không chứng minh response được origin tạo thay vì CDN cache.
- Không chứng minh mọi request của cùng trang dùng một QUIC connection.
- Một browser có thể thử HTTP/3 rồi fallback theo mạng, nên requests khác nhau có thể thấy version khác.

### 25.1. Các metrics hữu ích

| Nhóm | Ví dụ cần xem | Trả lời câu hỏi |
| --- | --- | --- |
| Protocol adoption | h3/h2/h1 requests, fallback rate | Có thật client dùng h3 không? |
| QUIC handshake | handshake RTT/time, failure reasons | Chậm khi thiết lập ở đâu? |
| UDP/network | loss, RTT, MTU/path issues | Có network impairment không? |
| QUIC streams | active/reset/blocked streams | Có stream bị hủy hoặc thiếu tiến triển không? |
| QPACK | dynamic table use, blocked header decode | HEADERS có cần chờ insert không? |
| Flow/congestion | MAX_DATA/MAX_STREAM_DATA, bytes-in-flight | Có bị giới hạn nhận/gửi không? |
| CDN/cache | HIT/MISS/revalidation, `Age` | Request có tới origin không? |
| HTTP status | 2xx/3xx/4xx/5xx per hop | Ai tạo response? |
| Application | handler/DB latency, transaction state | Kết quả nghiệp vụ thực sự ra sao? |
| Retry | retries, duplicate detection, idempotency | Có khuếch đại request/side effect không? |

**Đừng đánh đồng** tỷ lệ HTTP/3 handshake thành công với tỷ lệ giao dịch tạo đơn thành công. Hai chỉ số nằm ở các tầng khác nhau.

## 26. Một bảng chẩn đoán lỗi end-to-end

| Hiện tượng | Giả thuyết phù hợp | Cần xác minh |
| --- | --- | --- |
| `curl --http3-only` không kết nối được | Binary không hỗ trợ, UDP bị chặn, endpoint không hỗ trợ QUIC/h3 | `curl --version`, UDP path, server config, logs |
| HTTPS h2 hoạt động nhưng h3 thất bại | QUIC/UDP/ALPN/path issue, không hẳn HTTP API sai | h3 endpoint, network policy, certificate/ALPN |
| HTTP/3 request đầu chậm | Handshake RTT, Retry, resumption chưa có, path loss | Handshake timing, server Retry/validation |
| Sau chuyển Wi-Fi→mobile request bị gián đoạn | Migration/path validation không thành công hoặc policy hạn chế | Connection ID/path logs, network transition |
| Một stream download đứng, API khác vẫn chạy | Per-stream loss/flow control/handler chậm | Offsets, flow windows, server spans |
| Nhiều streams đều chậm | Shared congestion/connection flow control/CPU | RTT/loss, MAX_DATA, backend load |
| HEADERS chưa vào HTTP handler | QPACK blocked/decode issue hoặc upstream queue | Encoder stream state, QPACK logs |
| `:status=200` nhưng body thiếu | Stream reset/loss không được phục hồi, app/gateway cắt body | FIN, Content-Length, stream errors |
| Có H3/QUIC error nhưng không có status | Protocol/transport failure trước HTTP response | Error code, close/reset, trace |
| Gateway trả `502` | Upstream error | Proxy and origin logs, version translation |
| Gateway trả `504` | Upstream timeout | Backend latency, deadlines, network |
| Browser thấy h3, origin thấy h1 | Mỗi chặng dùng version khác nhau | CDN/gateway config |
| CDN trả nhầm bản tiếng Anh | Cache variant handling | `Vary: Accept-Language`, cache key |
| POST được thực hiện hai lần | Retry/0-RTT/replay/idempotency thiếu | Transaction logs, key store, retry settings |

### 26.1. Checklist thực hành chẩn đoán

1. **URL/authority:** client gọi đúng scheme, host, port, path và query chưa?
2. **Protocol thực tế:** `h3` được chọn chưa, hay h2/h1 fallback?
3. **TLS 1.3 và ALPN:** handshake/verify certificate có thành công không?
4. **UDP/QUIC path:** có loss, Retry, anti-amplification hoặc NAT issue không?
5. **Request stream:** stream ID/chiều, HEADERS có decode được không?
6. **HTTP/3 framing:** DATA/trailers/FIN đã đủ chưa?
7. **QPACK:** có blocked header field section hoặc decoder error không?
8. **Flow control/congestion:** stream/connection window hoặc congestion có chặn tiến triển không?
9. **CDN cache:** HIT/MISS/revalidate? Có request upstream thật không?
10. **Proxy:** HTTP version ở từng chặng? Hop-by-hop fields được chuyển đúng không?
11. **HTTP response:** có `:status` thật hay chỉ có reset/close/error?
12. **Application:** origin route/auth/DB/transaction đã xử lý tới đâu?
13. **Retry:** method có idempotent không, key và deadline có phù hợp không?
14. **Privacy:** trace có lộ Authorization/cookie/customer data không?
15. **Tổng kết:** đưa ra nguyên nhân dựa trên bằng chứng theo chặng, không quy chụp “QUIC lỗi” từ một status `504`.

## 27. Các hiểu nhầm thường gặp

- **“HTTP/3 là HTTP/2 nhưng đổi TCP thành UDP.”** Thiếu chính xác. HTTP/3 có framing/control/QPACK và QUIC stream/connection semantics riêng.
- **“UDP không reliable nên HTTP/3 không reliable.”** Sai. QUIC triển khai ACK/loss recovery/reliable streams.
- **“Mỗi HTTP/3 request là một UDP datagram.”** Sai. Request nằm trên stream và có thể trải qua nhiều frames/packets/datagrams.
- **“QUIC STREAM frame chính là HTTP/3 DATA frame.”** Sai. Một cái là transport frame, một cái là HTTP frame nằm trong bytes của stream.
- **“HTTP/3 dùng stream IDs giống HTTP/2.”** Sai. Client QUIC bidi streams có thể là 0,4,8..., HTTP/2 client streams thường là 1,3,5...
- **“HTTP/3 stream 0 dành riêng cho SETTINGS như HTTP/2.”** Sai. Stream 0 của QUIC là client-initiated bidi stream hợp lệ.
- **“HTTP/3 dùng HTTP/2 CONTINUATION frame.”** Sai. HTTP/3 HEADERS/QPACK có framing khác.
- **“HTTP/3 body phải dùng Transfer-Encoding: chunked.”** Sai. HTTP/3 DATA frames/QUIC stream termination không dùng chunked transfer coding.
- **“Content-Length là số ký tự Unicode.”** Sai. Nó liên quan số byte theo quy tắc HTTP.
- **“HTTP/3 plaintext có thể bỏ TLS như HTTP/1.1 qua http.”** Sai. QUIC tích hợp TLS 1.3; không có kiểu h3 plain UDP chuẩn như vậy.
- **“TLS 1.3 của QUIC là TLS records trên TCP.”** Sai. TLS handshake messages được truyền qua QUIC CRYPTO frames.
- **“QUIC Initial encryption làm mọi dữ liệu bí mật ngay lập tức.”** Sai. Initial keys có thể được suy ra từ thông tin công khai theo QUIC v1.
- **“ALPN h3 là tên một QUIC version.”** Sai. ALPN chọn application protocol.
- **“Có QUIC handshake thành công là HTTP GET phải trả 200.”** Sai. Còn route, auth, cache và business logic.
- **“HTTP/3 không có packet loss.”** Sai. Nó xử lý loss với QUIC retransmission/recovery.
- **“HTTP/3 không có HOL ở bất kỳ tầng nào.”** Sai. QPACK, shared congestion/flow control và ứng dụng vẫn có thể chờ.
- **“0-RTT đảm bảo mọi request đến nhanh và không bị replay.”** Sai. Optional, có thể bị từ chối và có replay risk.
- **“POST qua 0-RTT luôn an toàn nếu HTTPS.”** Sai. Cần policy early data, idempotency và chống replay.
- **“QUIC connection migration luôn không gián đoạn.”** Sai. Phụ thuộc path validation/policy/hạ tầng.
- **“Connection ID là ID người dùng.”** Sai. Nó là transport identifier.
- **“QUIC Retry là HTTP redirect 307.”** Sai. Retry xử lý address validation.
- **“GOAWAY là status 503.”** Sai. GOAWAY quản lý lifecycle HTTP/3 connection.
- **“RESET_STREAM buộc đóng toàn bộ QUIC connection.”** Không nhất thiết. Có thể chỉ một stream bị hủy.
- **“HTTP status 200 chứng minh body hoàn chỉnh.”** Sai. Phải có đủ DATA/stream completion.
- **“Java 17 HttpClient hỗ trợ Version.HTTP_3.”** Sai. API chuẩn Java 17 không có HTTP_3.
- **“`curl --http3` luôn ép phải thành công với h3.”** Sai. Còn build/tool/network/endpoint/fallback policy.
- **“Alt-Svc là redirect.”** Sai. Đó là quảng bá alternative service.
- **“Browser thấy h3 tức Java origin cũng dùng h3.”** Sai. CDN/gateway có thể chuyển phiên bản.
- **“HTTP/3 thay quy tắc Cache-Control/ETag/304.”** Sai. HTTP caching semantics vẫn vậy.
- **“Dùng QPACK nghĩa là JSON đã được gzip.”** Sai. QPACK nén header fields, content coding nén body.
- **“Mất response POST nghĩa là origin chưa commit.”** Sai. Cần đối soát/idempotency trước khi retry.

## 28. Tình huống tự kiểm tra

**Tình huống A.** Client gửi ba GET trên một QUIC connection với client bidi stream IDs 0, 4 và 8. Có bao nhiêu HTTP requests? Có bao nhiêu TCP connections?

**Tình huống B.** Một QUIC packet mang STREAM bytes của stream 0 bị mất. Stream 4 đã nhận đủ bytes để decode và xử lý. Stream 4 có bắt buộc chờ stream 0 được retransmit chỉ vì packet 0 bị mất không?

**Tình huống C.** HTTP/3 HEADERS của một stream đã nhận được nhưng decoder QPACK chưa có dynamic entry cần dùng. Đây là lỗi HTTP 504 hay trạng thái khác?

**Tình huống D.** Dữ liệu TLS ClientHello của HTTP/3 đi qua frame nào ở QUIC? Có phải một TLS record bọc TCP không?

**Tình huống E.** QUIC Initial packet có bảo vệ bằng khóa. Có thể kết luận nội dung Initial bí mật với người quan sát thụ động không?

**Tình huống F.** Client và server hỗ trợ QUIC, nhưng ALPN không chọn `h3`. Có thể nói đó là HTTP/3 connection không?

**Tình huống G.** Server thông báo `Alt-Svc: h3=":443"; ma=86400`. Đây là redirect? Client có bắt buộc lập tức chuyển sang h3?

**Tình huống H.** `curl --http3-only` thất bại nhưng `curl --http2` thành công. Có thể khẳng định REST API không hoạt động không? Ba hướng kiểm tra đầu tiên là gì?

**Tình huống I.** Java 17 `HttpClient.Version.HTTP_2` gửi request tới một domain mà browser dùng h3. Java có tự chuyển sang HTTP/3 không?

**Tình huống J.** Một response HTTP/3 có `:status=200`, `content-length=9` nhưng client chỉ nhận 5 body bytes trước stream reset. Response có hoàn chỉnh không?

**Tình huống K.** Một QUIC connection đi từ Wi-Fi sang mạng di động. Connection ID/path validation có thể giúp gì? Vì sao vẫn không bảo đảm thành công?

**Tình huống L.** QUIC server chưa validate client address, đã nhận 1.200 bytes. Anti-amplification limit 3× có ý nghĩa gì? Nó có giới hạn kích thước HTTP body không?

**Tình huống M.** HTTP/3 POST gửi trong 0-RTT tạo payment. Tác động của replay và cách phòng tránh ở API là gì?

**Tình huống N.** Endpoint trả `425 Too Early` cho early data. Đó là HTTP status hay QUIC error code?

**Tình huống O.** Một HTTP/3 control stream gửi SETTINGS. Nó có phải HTTP request `GET` trên stream 0 không?

**Tình huống P.** Gateway nhận h3/QPACK từ browser nhưng forward h2/HPACK tới origin. Dynamic tables của QPACK và HPACK có dùng chung không?

**Tình huống Q.** Browser gửi conditional GET với `If-None-Match`, origin trả `304`. HTTP/3 có làm `304` chứa JSON body không?

**Tình huống R.** CDN cache HIT khi browser gọi HTTP/3 GET. Có thể kết luận origin cũng vừa nhận request HTTP/3 không?

**Tình huống S.** QUIC connection có hai streams; một stream bị RESET_STREAM, stream kia hoàn tất. Có cần xem cả connection thất bại không?

**Tình huống T.** HTTP/3 server gửi GOAWAY và chuẩn bị shutdown. Có phải mọi request đang xử lý đều nhận HTTP 503 không?

**Tình huống U.** Gateway trả `504 Gateway Timeout` cho browser dùng h3. Có thể khẳng định đây là QUIC handshake failure không?

**Tình huống V.** Client nhận HTTP/3 `308` kèm `Location`. Việc theo redirect thuộc về QUIC transport hay HTTP client semantics?

**Tình huống W.** HTTP/3 stream của một response chứa `content-encoding=br` và field section QPACK. Cơ chế nào nén body, cơ chế nào nén header?

**Tình huống X.** Client nhận status `201 Created` từ gateway cho POST tạo đơn, sau đó connection đóng. Điều đó có tự làm `201` trở thành lỗi không?

**Tình huống Y.** Client POST tạo đơn được gửi tới origin; origin commit nhưng client không nhận response do path failure. Có được retry nguyên request không kiểm tra gì không?

**Tình huống Z.** Client dùng cùng QUIC connection cho hai request với `accept-language=vi` và `en`. Server có thể trả ngôn ngữ khác nhau không? Cache cần chú ý gì?

### Gợi ý đáp án

1. **A:** Ba HTTP requests trên ba bidirectional QUIC streams, chia sẻ **một QUIC connection qua UDP**, không cần TCP connection cho chặng h3 đó.
2. **B:** Không bắt buộc. QUIC reassembly theo stream, nên stream 4 có thể tiến triển nếu đã có dữ liệu hợp lệ, dù các stream vẫn chia sẻ congestion/flow limits.
3. **C:** Có thể là **QPACK blocked header decode** chờ insert, không tự là HTTP `504`.
4. **D:** QUIC **CRYPTO frames** theo encryption levels, không phải TLS record layer trên TCP.
5. **E:** Không. QUIC v1 Initial protection có keys suy ra từ thông tin công khai, không như confidentiality của protected 1-RTT application data.
6. **F:** Không đủ điều kiện kết luận h3; cần ALPN `h3` và HTTP/3 semantics/frames trên QUIC.
7. **G:** Không phải redirect. Client có thể chọn thử alternative service theo policy; không bắt buộc chuyển lập tức.
8. **H:** Không. Kiểm tra curl build HTTP3, UDP/network và h3 endpoint/ALPN/certificate.
9. **I:** Không. API chuẩn Java 17 chỉ hỗ trợ h1/h2; browser có thể dùng h3 qua stack khác.
10. **J:** Không. Body thiếu so với metadata/framing và reset trước hoàn chỉnh.
11. **K:** Connection ID/path validation hỗ trợ duy trì connection khi path đổi, nhưng phụ thuộc server policy, network, NAT, transport state.
12. **L:** Giới hạn server gửi quá nhiều bytes tới địa chỉ chưa validate; không phải giới hạn dung lượng HTTP response body cả phiên.
13. **M:** Early data có thể bị replay, dẫn tới payment lặp. Không nhận thao tác không safe vào 0-RTT bừa bãi; cần chống replay/idempotency/đối soát.
14. **N:** `425 Too Early` là HTTP response status.
15. **O:** Không. Control stream là QUIC uni stream dành cho HTTP/3 SETTINGS/GOAWAY, không phải HTTP request.
16. **P:** Không. Mỗi chặng/hướng có contexts nén riêng; proxy giải mã và mã hóa lại.
17. **Q:** Không. `304` không có response body; cache dùng representation đã lưu.
18. **R:** Không. CDN có thể trả từ cache và không forward origin.
19. **S:** Không nhất thiết. QUIC có thể hủy một stream mà những streams khác vẫn hoạt động.
20. **T:** Không. GOAWAY liên quan drain/tiếp nhận streams mới, không tự tạo HTTP `503` cho tất cả requests.
21. **U:** Không. `504` là HTTP response do gateway tạo vì upstream timeout; handshake failure có thể không có HTTP status.
22. **V:** Theo redirect thuộc HTTP client semantics; một request mới tới Location, có thể dùng connection phù hợp.
23. **W:** `br` nén representation/body; QPACK nén field section.
24. **X:** Không. Khi response `201` đã hoàn chỉnh, đóng connection sau đó có thể bình thường.
25. **Y:** Không. Server có thể đã commit; cần idempotency key/đối soát transaction trước retry.
26. **Z:** Có. Header fields thuộc từng request/stream; cache cần `Vary: Accept-Language` nếu variant phụ thuộc ngôn ngữ.

---

**Ghi nhớ:** **HTTP/3 giữ nguyên HTTP semantics** nhưng truyền thông điệp bằng **HEADERS/DATA frames trên QUIC streams**. **QUIC chạy trên UDP**, cung cấp reliability, flow/congestion control, connection IDs/path validation và sử dụng **TLS 1.3 tích hợp** qua CRYPTO frames, thường thương lượng **ALPN `h3`**; nó không phải TLS records bọc TCP. **Bidirectional request streams** cho phép nhiều response tiến triển trên một connection mà không bị ràng buộc bởi thứ tự byte TCP chung, nhưng **QPACK, flow control, congestion và backend** vẫn tạo điểm chờ. **0-RTT có replay risk**, migration không bảo đảm mọi path và đóng một stream không đồng nghĩa đóng cả connection. Khi đọc lỗi, hãy xác định **HTTP status hay QUIC/TLS error, request đã hoàn chỉnh chưa, protocol ở chặng nào và side effect nghiệp vụ có thể đã xảy ra chưa** trước khi retry.
