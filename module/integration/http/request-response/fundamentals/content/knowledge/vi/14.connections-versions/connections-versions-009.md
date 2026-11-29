# Nghẽn đầu hàng (head-of-line blocking) ở cấp HTTP và cấp truyền tải

Một trang thương mại điện tử cần đồng thời tải danh sách sản phẩm, ảnh minh họa và thông báo. Endpoint `GET /v1/recommendations` mất khoảng 800 ms để truy vấn dữ liệu; `GET /v1/notifications/count` chỉ cần khoảng 20 ms. Nếu request nhanh **đã sẵn sàng nhưng vẫn phải đợi request chậm đứng trước**, người ta thường nói đến **nghẽn đầu hàng — head-of-line blocking (HOL)**.

Tuy nhiên, cụm từ này chỉ đúng và hữu ích khi nói rõ **đang có hàng đợi nào, thứ tự nào phải được giữ và tài nguyên nào bị chia sẻ**. HTTP/1.1 pipelining có vấn đề HOL do **thứ tự final responses ở tầng HTTP**. HTTP/2 cho phép multiplexing nên gỡ ràng buộc đó giữa các streams, nhưng tất cả HTTP/2 streams lại đi qua **một TCP byte stream có thứ tự**; mất dữ liệu TCP có thể trì hoãn nhiều streams. HTTP/3 dùng QUIC với **tái dựng dữ liệu riêng theo từng stream**, làm giảm loại HOL liên stream do TCP byte ordering, nhưng **không xóa** các dạng chờ do congestion, flow control, QPACK, connection pool hoặc backend.

Bài học thuộc chương **Kết nối và phiên bản** của module **HTTP request–response fundamentals**. Ta sẽ phân tích hành trình client → proxy → origin, kết nối với URL, method, status code, header, body, caching, redirect, content negotiation và lỗi truyền tải để phân biệt **lỗi giao thức**, **phản hồi chậm**, **mất gói**, **timeout** và **tác dụng phụ của nghiệp vụ**.

> **Câu hỏi dẫn đường:** “Response B chậm vì **không được phép vượt A**, vì **bytes của nó chưa được transport giao lên**, hay vì **backend chưa xử lý xong B**?” Ba câu trả lời dẫn đến ba phương án xử lý rất khác nhau.

## 1. Mục tiêu học tập

Sau khi hoàn thành bài, bạn có thể:

1. Định nghĩa HOL với các yếu tố **hàng đợi**, **phần tử đứng đầu**, **thứ tự/phụ thuộc** và **tác động tới phần tử phía sau**.
2. Phân biệt **HTTP/1.1 sequential reuse**, **HTTP/1.1 pipelining** và **nhiều HTTP/1.1 connections song song**.
3. Giải thích vì sao HTTP/1.1 pipelining yêu cầu **final responses theo thứ tự request** trên cùng connection.
4. Phân biệt HTTP/2 **stream multiplexing** với **TCP in-order byte delivery**; mô tả tình huống packet loss làm nhiều streams bị chờ.
5. Giải thích cách QUIC/HTTP/3 **tránh chặn giữa các stream do TCP byte order**, nhưng vẫn chịu các giới hạn chia sẻ.
6. Nhận diện **QPACK blocked-stream dependency**, **HTTP/2/QUIC flow control**, congestion và queueing trong ứng dụng.
7. Phân tích timeout, reset, retry và idempotency theo **phạm vi stream, connection và transaction**.
8. Đánh giá ảnh hưởng của **CDN, proxy, gateway, origin, cache HIT/MISS, redirect và content negotiation**.
9. Thực hành tạo hai endpoint chậm/nhanh bằng Java 17, so sánh gọi tuần tự và đồng thời mà không ngộ nhận `sendAsync` là pipelining.
10. Đọc DevTools, `curl` và log/trace để chẩn đoán bằng **bằng chứng thời gian/thứ tự**, không quy mọi hiện tượng chậm thành HOL.

## 2. HOL là gì? Phải chỉ ra cấp xảy ra

Hình dung một hàng người chờ đi qua cửa hẹp. Người đầu bị kiểm tra lâu; người phía sau đã chuẩn bị đầy đủ nhưng **không được vượt**, dù phần xử lý của họ ngắn hơn. Đó là ví dụ trực quan của HOL.

Trong mạng máy tính, “hàng người” có thể là:

- **Các HTTP responses** trên cùng HTTP/1.1 pipelined connection: final response phải theo thứ tự requests.
- **Các bytes** trong TCP receive stream: không thể cung cấp bytes phía sau lỗ hổng thứ tự theo cách một TCP stream thông thường cung cấp cho ứng dụng.
- **Các HTTP/2 streams** cùng dùng một TCP connection: dữ liệu HTTP frame của stream B có thể nằm sau bytes TCP còn thiếu thuộc stream A.
- **Các HTTP/3 field sections** phụ thuộc **QPACK dynamic entry** chưa được decoder nhận.
- **Các tasks của ứng dụng** đang xếp hàng trong thread pool, database connection pool, API gateway queue hoặc rate-limiter.
- **Các requests** phải chờ một business transaction trước để có dữ liệu đầu vào hợp lệ.

### 2.1. Định nghĩa thao tác

Có thể gọi một hiện tượng là HOL khi:

1. Tồn tại **các tác vụ/thông điệp/phần dữ liệu cùng chia sẻ một hàng đợi hoặc quy tắc thứ tự**.
2. Phần tử **ở trước** bị chậm, mất dữ liệu, chưa được xử lý hoặc chưa được giải mã.
3. Phần tử **phía sau** đáng lẽ có thể tiến triển nếu không bị ràng buộc thứ tự/tài nguyên đó.
4. Hệ thống buộc phần tử phía sau **chờ sự kiện ở đầu**.

**Không phải mọi request chậm đều là HOL.** Nếu `GET /slow` tự chạy SQL mất 800 ms nhưng `GET /fast` hoàn tất trong 20 ms trên một stream khác, request chậm chỉ chậm **ở chính nó**; chưa có bằng chứng request nhanh bị chặn.

### 2.2. Phân biệt ba lời nhận xét

| Lời nhận xét | Đã đủ để gọi HOL? | Cần bằng chứng nào? |
| --- | --- | --- |
| “Request A mất 800 ms.” | **Chưa** | Có request nào bị buộc chờ A không? |
| “Request B chỉ xử lý 20 ms nhưng client đợi A xong mới thấy B.” | **Có thể** | B chờ theo HTTP FIFO, TCP bytes, pool hay ứng dụng? |
| “Một TCP segment bị mất; các HTTP/2 streams cùng chậm.” | **Khả năng cao ở transport**, chưa đủ để kết luận tuyệt đối | Retransmission, missing offset, timing và stalls |
| “Browser tải trang nhiều URL nhưng có một file lớn.” | **Chưa** | Waterfall, version, connection/stream IDs và scheduling |
| “HTTP/3 cũng có 504.” | **Không** | `504` do gateway tạo; phải tìm timeout ở chặng nào |

### 2.3. Cùng là “đợi” nhưng cách sửa khác nhau

```mermaid
flowchart TD
    A["Response nhanh bị chậm"] --> B{"Phần nào đang chờ?"}
    B -->|"HTTP/1.1 final response order"| C["FIFO ở HTTP/1.1 pipeline"]
    B -->|"TCP thiếu bytes theo thứ tự"| D["Transport HOL ở HTTP/2/TCP"]
    B -->|"QPACK dynamic entry chưa tới"| E["Header-decompression blocking ở HTTP/3"]
    B -->|"Connection/thread/DB pool"| F["Application / resource queueing"]
    B -->|"Chờ dependency nghiệp vụ"| G["Business dependency"]
    C --> H["Cân nhắc h2/h3, thêm h1 connections, tránh pipeline"]
    D --> I["Đánh giá loss, RTT, h3/QUIC, network"]
    E --> J["Quan sát QPACK settings, encoder-stream tiến triển"]
    F --> K["Đo queue/pool, sửa capacity và workload"]
    G --> L["Thiết kế luồng nghiệp vụ và timeout/retry đúng"]
```

Sơ đồ là **bản đồ giả thuyết**, không phải chẩn đoán tự động chỉ dựa trên một triệu chứng.

## 3. Một ví dụ cố định để so sánh các phiên bản

Ta dùng hai request **độc lập**, giả định server có đủ worker để xử lý đồng thời:

```http
GET /slow HTTP/1.1
Host: api.example.test

```

```http
GET /fast HTTP/1.1
Host: api.example.test

```

Giả sử trong một bài lab:

- `/slow` cần **800 ms** để tính toán response.
- `/fast` cần **20 ms**.
- Body của mỗi response đủ nhỏ, chi phí truyền body trong ví dụ được xem là không đáng kể.
- Hai request có thể chạy độc lập, không có dependency về authentication/transaction.
- Mọi thời gian trong bài là **số liệu minh họa**, không phải benchmark công bố.

Nếu cả hai được server bắt đầu xử lý gần như đồng thời, `/fast` có thể sẵn sàng sớm hơn `/slow`. **Nhưng client có nhìn thấy `/fast` sớm không?** Câu trả lời phụ thuộc cách tổ chức connection, HTTP version, framing, transport và các trung gian.

### 3.1. Hai khái niệm thời gian quan trọng

- **Server processing completion:** lúc handler/upstream có thể tạo final response.
- **Client response completion:** lúc client nhận đủ response headers/body theo framing và coi request hoàn tất.

Hai mốc không luôn gần nhau: response có thể bị **buffer ở proxy**, **chờ thông điệp trước**, **kẹt TCP retransmission**, **kẹt flow control** hoặc **streaming chậm**.

Để biết HOL nằm ở đâu, **phải đo cả hai** thay vì chỉ đo duration từ client.

## 4. HTTP/1.1 sequential reuse: có chờ nhưng chưa phải pipelining

Trong HTTP/1.1, một TCP connection có thể **tái sử dụng** cho nhiều request–response sau khi hoàn tất thông điệp trước (persistent connection).

```mermaid
sequenceDiagram
    autonumber
    participant C as HTTP/1.1 Client
    participant S as HTTP/1.1 Server

    Note over C,S: Một TCP connection A
    C->>S: GET /slow
    Note over S: Xử lý /slow trong 800 ms
    S-->>C: 200 + body /slow hoàn chỉnh
    Note over C: Chỉ bây giờ mới gửi request tiếp
    C->>S: GET /fast
    Note over S: Xử lý /fast trong 20 ms
    S-->>C: 200 + body /fast hoàn chỉnh
```

Đây là **sequential reuse**: request B **chưa được gửi** khi request A đang chờ response. Client tạo ra sự tuần tự, có thể vì code dùng `send()` theo vòng lặp hoặc HTTP client chỉ cho một outstanding request trên connection.

**Không gọi nhầm đây là HTTP/1.1 pipelining.** Pipelining là trường hợp client gửi request thứ hai **trước khi nhận final response thứ nhất** trên cùng connection.

### 4.1. Keep-alive khác pipelining

```http
GET /slow HTTP/1.1
Host: api.example.test

```

Mặc định HTTP/1.1 có thể giữ connection mở sau một response đủ framing hợp lệ. Việc socket được reuse **không chứng minh pipelining**.

- **Persistent connection:** một connection phục vụ nhiều lượt request–response.
- **Sequential reuse:** lượt sau đợi lượt trước hoàn thành.
- **Pipelining:** có **nhiều requests outstanding** trên một HTTP/1.1 connection.
- **Multiplexing:** các streams riêng có thể tiến triển/xen kẽ độc lập hơn ở tầng HTTP/2/HTTP/3.

### 4.2. Client code tự tạo queue cũng gây chậm

Giả sử:

```java
fetch("/slow");
fetch("/fast");
```

Nếu `fetch` là hàm **đồng bộ chờ toàn bộ response**, người viết chương trình đã chủ động đẩy `/fast` ra sau. Chuyển HTTP version có thể không giúp gì nếu application vẫn bắt buộc gọi nối tiếp.

Vì vậy bước đầu tiên khi phân tích HOL là hỏi: **request B đã thực sự được gửi sớm chưa?**

## 5. HTTP/1.1 pipelining: HOL ở cấp HTTP

**Pipelining** cho phép client gửi nhiều HTTP/1.1 requests trên cùng persistent connection **mà không đợi final response cho request trước**.

```text
Một TCP connection từ client đến server:

GET /slow HTTP/1.1\r\n
Host: api.example.test\r\n
\r\n
GET /fast HTTP/1.1\r\n
Host: api.example.test\r\n
\r\n

Client gửi cả hai requests trước khi đọc final response đầu.
```

Ký hiệu `\r\n` là CRLF của HTTP/1.1. Đây là **một dòng byte trên một connection**, không phải hai TCP connections.

### 5.1. Quy tắc cốt lõi: final responses đúng thứ tự

```mermaid
sequenceDiagram
    participant C as HTTP/1.1 Client
    participant S as HTTP/1.1 Server
    participant A as Handler /slow
    participant B as Handler /fast

    C->>S: GET /slow (request 1)
    C->>S: GET /fast (request 2)
    S->>A: Xử lý /slow
    S->>B: Xử lý /fast
    B-->>S: /fast sẵn sàng sau 20 ms
    Note over S: Chưa được gửi final response /fast trước /slow
    A-->>S: /slow sẵn sàng sau 800 ms
    S-->>C: Final response /slow
    S-->>C: Final response /fast
```

Server **có thể** xử lý hai handlers theo cách song song nếu implementation cho phép, nhưng các **final responses trên cùng pipelined HTTP/1.1 connection phải được phát theo thứ tự requests tương ứng**. Server không thể xen một phần body response B vào giữa body A rồi hy vọng client tự đoán.

Đây là **application-protocol-level HOL**: request B đã có kết quả nhưng **final response B bị chặn bởi final response A ở vị trí đầu**.

### 5.2. Vì sao FIFO bắt buộc?

HTTP/1.1 không có **stream ID** độc lập được gắn với mỗi final response. Client ghép request ↔ response theo **thứ tự thông điệp** trên connection.

```text
Request order:
  1. GET /slow
  2. GET /fast

Hợp lệ trên connection:
  Response #1 cho /slow
  Response #2 cho /fast

Không hợp lệ:
  Response #2 cho /fast
  Response #1 cho /slow
```

Nếu server đảo thứ tự, client sẽ gán response sai request. Vấn đề không phải do `Content-Length` không đọc được, mà do **không có cơ chế stream ID để ghép response khác thứ tự**.

### 5.3. Một timeline minh họa

| Mốc tương đối (giả định) | `/slow` | `/fast` |
| --- | --- | --- |
| 0 ms | Request đã tới server | Request đã tới server |
| 20 ms | Vẫn xử lý | Handler xử lý xong |
| 800 ms | Handler xử lý xong | Vẫn chờ quyền gửi final response |
| Sau 800 ms | Final response A được gửi hoàn chỉnh | Response B mới có thể phát tiếp |

Giả định bỏ qua RTT, scheduling và thời gian truyền body. Thời gian thực tế có thể lớn hơn nếu response A còn **streaming lớn**.

### 5.4. Response lớn cũng chặn response phía sau

Ngay cả khi handler A không tốn nhiều CPU, nhưng trả file rất lớn:

```text
/large: final response headers rồi body 100 MB
/small: response JSON 30 bytes đã sẵn sàng

Trên một HTTP/1.1 pipelined connection:
  Phải hoàn tất việc gửi response /large theo framing
  trước khi bắt đầu final response /small.
```

Do đó, **HOL không chỉ xảy ra với handler chậm**; một response dài/streaming hoặc khách hàng đọc chậm cũng có thể chiếm đường phát response.

### 5.5. Informational responses và no-body responses

Pipelining parser phải hiểu:

- `100 Continue`, `103 Early Hints` là **informational responses**, không phải final response.
- Response cho `HEAD` không có body, dù metadata có thể chứa `Content-Length`.
- `204 No Content` và `304 Not Modified` không có body.
- Body có `Content-Length` phải đọc đúng số **byte**.
- HTTP/1.1 `Transfer-Encoding: chunked` phải được parse đến chunk cuối/trailers đúng quy tắc.

Ví dụ:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 11

{"ok":true}
```

Body ASCII `{"ok":true}` có 11 byte. Sau khi đọc đủ 11 byte, parser mới nhận bytes tiếp theo là response mới. **Framing đúng giúp biết ranh giới**, nhưng **không bỏ yêu cầu response order**.

### 5.6. Close-delimited body và pipelining

Một HTTP/1.x response được phân định kết thúc body **bằng việc đóng connection** thì connection đó **không còn cơ hội mang final responses tiếp theo**. Các pipelined requests chưa được trả lời có thể rơi vào trạng thái không chắc chắn.

Đây là một nguyên nhân làm pipelining khó triển khai vững chắc khi gặp server/proxy hỗn hợp và connection closure.

## 6. Nhiều HTTP/1.1 connections song song: cách tránh FIFO cục bộ

HTTP/1.1 có thể dùng **nhiều TCP connections** tới cùng endpoint để xử lý các requests đồng thời. Quy tắc response order trên một pipelined connection **không tạo ra một thứ tự bắt buộc toàn cục giữa các connections khác nhau**.

```mermaid
sequenceDiagram
    participant C as HTTP/1.1 Client
    participant S as Server

    Note over C,S: TCP connection A
    C->>S: A: GET /slow
    Note over C,S: TCP connection B
    C->>S: B: GET /fast
    S-->>C: B: /fast 200 hoàn tất trước
    S-->>C: A: /slow 200 hoàn tất sau
```

Đây **không phải pipelining**. Mỗi connection có request–response sequence riêng; response B có thể vượt A vì B nằm trên **connection khác**.

### 6.1. Đánh đổi của nhiều TCP connections

- Tăng chi phí socket/file descriptors, buffers, TLS handshakes nếu cần.
- Có thể tăng tổng congestion/connection overhead và tải lên server.
- Load balancer có thể phân phối từng connection tới backend khác nhau.
- Browser/HTTP client có chính sách giới hạn số connections theo origin/endpoint.
- Nếu backend có một queue chung, nhiều connections **vẫn có thể chờ ở application**.
- Quá nhiều connections gây contention và khiến latency p95/p99 tăng.

**Không dùng số connection càng cao càng tốt** như quy tắc tối ưu. Tối ưu cần đo hiệu quả trên workload thực và giới hạn tài nguyên.

### 6.2. Ba cách gửi GET nhanh/chậm

| Cách | Request B có thể gửi trước khi A xong? | Final response B có thể hoàn tất trước A? | Điểm nghẽn |
| --- | --- | --- | --- |
| H1 sequential reuse, 1 connection | Không | Không trong code tuần tự đó | Client/app serialization |
| H1 pipelining, 1 connection | Có | **Không** theo HTTP/1.1 FIFO | HTTP-level HOL |
| H1 với 2 connections | Có | **Có** | Chi phí nhiều TCP connections và backend |

Đây là phân biệt bắt buộc trước khi bàn về HTTP/2 và HTTP/3.

## 7. HTTP/2: streams, frames và multiplexing gỡ FIFO ở cấp HTTP

HTTP/2 truyền request/response trên các **streams có ID riêng**, với **binary HEADERS/DATA frames**. Các frames của nhiều streams có thể xen kẽ theo quy tắc, nên final response stream B **không cần đợi** final response stream A.

### 7.1. Một connection, nhiều streams

```mermaid
sequenceDiagram
    participant C as HTTP/2 Client
    participant S as HTTP/2 Server

    Note over C,S: Một TCP/TLS connection
    C->>S: Stream 1: HEADERS GET /slow
    C->>S: Stream 3: HEADERS GET /fast
    S-->>C: Stream 3: HEADERS :status=200
    S-->>C: Stream 3: DATA JSON + END_STREAM
    S-->>C: Stream 1: HEADERS :status=200
    S-->>C: Stream 1: DATA JSON + END_STREAM
```

Trên cùng connection, `/fast` ở stream 3 có thể **hoàn tất trước** `/slow` ở stream 1 mà không vi phạm giao thức.

### 7.2. HTTP/2 frame header và stream ID

HTTP/2 frames có **frame header 9 byte** bao gồm length, type, flags và stream identifier. Một HTTP message có thể dùng nhiều frames:

```text
TCP connection A:
  HEADERS(stream 1, GET /slow)
  HEADERS(stream 3, GET /fast)
  HEADERS(stream 3, :status=200)
  DATA(stream 3, JSON, END_STREAM)
  HEADERS(stream 1, :status=200)
  DATA(stream 1, JSON, END_STREAM)
```

Stream IDs giúp client ghép response vào request đúng, **không dựa vào thứ tự các final responses** như HTTP/1.1.

### 7.3. Điều multiplexing làm được và không làm được

Làm được:

- Gửi nhiều requests trên **một HTTP/2 connection**.
- Xen kẽ frames các streams theo quy tắc.
- Response ngắn có thể hoàn tất trước response dài dù request tới sau.
- Dùng **HPACK** giảm overhead của header field sections.

Không tự làm được:

- Đảm bảo mọi request có backend nhanh.
- Ngăn TCP packet loss ảnh hưởng nhiều streams.
- Tạo thêm bandwidth vượt giới hạn mạng.
- Bỏ qua connection/stream flow control.
- Biến `POST` thành safe/idempotent.
- Tự biết HTTP cache response nào của người dùng nào được phép share.

### 7.4. Không nhầm END_HEADERS với END_STREAM

- `END_HEADERS`: header block HTTP/2 đã hoàn chỉnh.
- `END_STREAM`: chiều gửi trên stream đã kết thúc theo framing.
- Một response có thể có `:status=200` trong HEADERS nhưng vẫn **đang truyền body**.
- Response body có thể bị reset/truncated trước `END_STREAM`.

Một HTTP/2 stream hoạt động độc lập ở **tầng HTTP** không chứng minh transport luôn giao đủ bytes để stream đó tiến triển.

## 8. TCP head-of-line blocking: điểm hạn chế của HTTP/2

HTTP/2 thường chạy trên **một TCP byte stream** (thường qua TLS với HTTPS). TCP cung cấp **một chuỗi bytes có thứ tự** cho ứng dụng.

Giả sử một HTTP/2 connection có frames:

```text
Dòng bytes logic trên TCP:
  [HEADERS stream 1]
  [DATA stream 1 phần A]
  [DATA stream 3 phần A]
  [DATA stream 1 phần B]
  [DATA stream 3 phần B]
```

Nếu một TCP segment chứa byte ở vị trí trước bị mất, TCP vẫn có thể nhận những segments có bytes ở vị trí sau và buffer chúng, nhưng **thông thường chưa giao phần bytes phía sau lỗ hổng đó theo thứ tự cho TLS/HTTP/2**. Bởi vậy DATA của stream 3, dù đã tới mạng, **có thể bị chặn** đến khi dữ liệu TCP còn thiếu được retransmit/khôi phục.

### 8.1. Minh họa packet loss làm nhiều streams chờ

```mermaid
sequenceDiagram
    participant C as HTTP/2 Sender
    participant N as Network / TCP
    participant R as HTTP/2 Receiver

    C->>N: TCP segment S1 chứa bytes của stream 1
    Note over N: S1 bị mất
    C->>N: TCP segment S2 chứa bytes của stream 3
    N-->>R: S2 tới TCP receiver nhưng có lỗ hổng trước nó
    Note over R: TCP chưa giao liên tục các bytes S2 tới HTTP/2 parser
    C->>N: Retransmission dữ liệu của S1
    N-->>R: S1 được khôi phục
    Note over R: TCP giao chuỗi bytes đầy đủ theo thứ tự
    R-->>R: HTTP/2 xử lý stream 1 và stream 3 theo frames đã nhận
```

Đây là sơ đồ khái niệm, bỏ qua ACK/SACK, TLS records và khác biệt chi tiết của TCP stack. Không khẳng định mọi packet loss đều tạo độ trễ dài như nhau; tùy loss detection, RTT, congestion và trạng thái buffer.

### 8.2. Tại sao stream ID không giải quyết chuyện này?

HTTP/2 stream ID có trong **HTTP/2 frame**, nhưng TCP receiver phải cung cấp **dòng byte liên tục** cho tầng phía trên. Khi các bytes cần thiết chưa được giao, HTTP/2 parser có thể **chưa thấy** frame header/stream ID của phần dữ liệu phía sau.

Vấn đề nằm ở **transport in-order delivery**, không phải HTTP/2 yêu cầu response FIFO.

### 8.3. Phân biệt transport HOL với backend chậm

| Quan sát | Gợi ý transport HOL | Gợi ý backend chậm |
| --- | --- | --- |
| TCP retransmission/loss tăng cùng thời điểm stalls | Có | Không đủ |
| Nhiều HTTP/2 streams đứng gần như đồng thời | Có thể | Cũng có thể do shared backend/pool |
| Server handler log đã hoàn tất sớm nhưng client nhận muộn | Có thể | Có thể là proxy buffer/flow control |
| Server SQL query vẫn chưa xong | Không phải bằng chứng transport HOL | Có |
| Chuyển h2 sang h3 cùng workload làm stalls giảm trong mạng loss cao | Hỗ trợ giả thuyết | Cần kiểm soát điều kiện so sánh |
| Cache HIT không gọi origin nhưng response vẫn chậm | Cần xem edge/client/network | Origin handler không liên quan lượt đó |

**Nhiều streams cùng chậm chưa đủ để khẳng định TCP HOL.** Cần kết hợp timestamps, retransmission/RTT metrics và trace từng chặng.

### 8.4. TCP cấp dữ liệu đáng tin cậy nhưng phải giữ thứ tự

Một suy luận sai là “TCP retransmit nên HTTP/2 sẽ mất request hoặc nhận JSON sai”. TCP thường khôi phục dữ liệu và cung cấp bytes **đúng thứ tự** nếu connection duy trì được. Chính việc **bảo đảm thứ tự** đó có thể khiến streams khác phải chờ.

Nếu connection thật sự bị reset hoặc hết deadline, hậu quả khác: có thể **không có HTTP final response hoàn chỉnh**, phải xử lý transport error và cân nhắc retry/idempotency.

## 9. TCP HOL khác HTTP/1.1 pipeline HOL thế nào?

| Tiêu chí | HTTP/1.1 pipelining HOL | HTTP/2 over TCP HOL |
| --- | --- | --- |
| Tầng gây chờ | **HTTP message ordering** | **TCP byte ordering** |
| Client có thể gửi nhiều requests trước response? | Có (pipelining) | Có (multiplexing) |
| Responses có thể hoàn tất khác thứ tự request trên cùng connection? | **Không** | **Có**, nếu dữ liệu được giao tới HTTP/2 stack |
| Có cần mất gói để tạo HOL? | **Không** | Tình huống điển hình liên quan packet loss/missing bytes; còn các kiểu delay transport khác |
| Bị chặn bởi response đầu chậm/lớn? | Có, do FIFO on wire | Không do FIFO HTTP; có thể do tài nguyên/transport chung |
| Cách giảm chính | Tránh pipeline, dùng nhiều connections hoặc h2/h3 | Tối ưu network/RTT, cân nhắc h3/QUIC và hạn chế shared stalls |
| Lỗi có tự tạo HTTP status? | Không | Không |
| Thứ tự dựa trên | Request ordinal trên connection | TCP sequence/byte position |

**Thông điệp:** HTTP/2 đã giải quyết **một dạng HOL**; nói “HTTP/2 không còn HOL” là không chính xác, và nói “HTTP/2 vẫn bắt buộc trả responses theo FIFO” cũng sai.

## 10. HTTP/3 và QUIC: loại bỏ ràng buộc byte-order chung giữa streams

HTTP/3 dùng **QUIC trên UDP**, với **các QUIC streams có offset và reassembly riêng**. Một HTTP/3 request–response thông thường đi trên **client-initiated bidirectional QUIC stream**; server trả response ở chiều ngược của cùng stream.

### 10.1. QUIC stream IDs khác HTTP/2

```text
HTTP/2 client-initiated streams trên một TCP connection:
  1, 3, 5, 7, ...

QUIC client-initiated bidirectional streams trên một connection:
  0, 4, 8, 12, ...

HTTP/3 request:
  request headers/body trên chiều client→server của một QUIC bidi stream
  response headers/body trên chiều server→client của cùng bidi stream
```

Không xem stream ID là user ID, trace ID hoặc bằng chứng request đã commit.

### 10.2. QUIC retransmit stream data theo offset

Giả sử:

- Một QUIC packet chứa một đoạn STREAM data của stream 0 bị mất.
- Một packet khác chứa đủ STREAM data để stream 4 hoàn chỉnh lại đến được.

Receiver QUIC có thể **giao bytes đã nhận đủ của stream 4** cho HTTP/3 decoder, ngay cả khi stream 0 vẫn thiếu dữ liệu ở offset khác.

```mermaid
sequenceDiagram
    participant S as QUIC Sender
    participant N as Network
    participant R as QUIC Receiver

    S->>N: Packet P1: STREAM stream 0, offset đầu
    N-->>R: P1 được nhận
    S->>N: Packet P2: STREAM stream 0, offset tiếp
    Note over N: P2 bị mất
    S->>N: Packet P3: STREAM stream 4, bytes đủ cho HEADERS/DATA
    N-->>R: P3 được nhận
    Note over R: Stream 4 có thể tiến triển độc lập với lỗ hổng stream 0
    R-->>R: Giao bytes stream 4 cho HTTP/3
    S->>N: Packet mới truyền lại bytes stream 0 cần khôi phục
    N-->>R: Stream 0 hoàn chỉnh về sau
```

Đây là **khác biệt transport quan trọng giữa HTTP/2/TCP và HTTP/3/QUIC**.

### 10.3. QUIC không có nghĩa “packet loss không ảnh hưởng stream khác”

- Một QUIC packet **có thể chứa STREAM data của nhiều streams**; mất packet ấy có thể làm **cả hai streams thiếu dữ liệu của chính chúng**.
- Các streams chia sẻ **connection-level congestion control**; loss có thể giảm tổng tốc độ gửi.
- Các streams có thể chia sẻ **connection flow-control limit**.
- Tầng HTTP/3/QPACK có thể có phụ thuộc header decode.
- Server có thể có một queue chung, DB pool chung hoặc CPU bị bão hòa.

Vì thế nói chính xác: **QUIC tránh một dạng cross-stream HOL do buộc tái dựng một dòng byte chung của TCP**, không phải “stream HTTP/3 không bao giờ ảnh hưởng nhau”.

### 10.4. HTTP/3 không dùng HTTP/2 END_STREAM bit

Ở HTTP/3, body gửi trong HTTP/3 `DATA` frames trên QUIC stream; khi phía gửi kết thúc chiều stream, QUIC dùng **FIN** theo transport framing. Không đọc HTTP/3 bằng cách tìm `END_STREAM` bit của HTTP/2.

HTTP/3 dùng **QPACK** cho header field sections, không phải **HPACK**. Các chi tiết này quan trọng khi tìm xem chậm xảy ra tại **header decode** hay **transport reassembly**.

## 11. QPACK tạo một dạng chờ mới ở tầng giải mã header

Trong HTTP/3, **QPACK** nén header fields bằng static/dynamic tables. Vì dữ liệu của các QUIC streams có thể đến không cùng thứ tự, field section trên request stream có thể **tham chiếu dynamic table entry chưa đến decoder**.

```mermaid
sequenceDiagram
    participant E as QPACK Encoder
    participant ES as Encoder Uni Stream
    participant RS as HTTP/3 Request Stream
    participant D as QPACK Decoder

    E->>ES: INSERT entry A
    E->>RS: HEADERS tham chiếu A
    RS->>D: HEADERS tới trước instruction INSERT A
    Note over D: Field section chưa giải mã được → blocked
    ES->>D: INSERT A tới sau
    Note over D: Có entry A → tiếp tục giải mã HEADERS
```

Ở đây **độ trễ do phụ thuộc giải mã**, không phải TCP byte-order HOL (HTTP/3 không dùng TCP) và không nhất thiết do database.

### 11.1. SETTINGS_QPACK_BLOCKED_STREAMS

QPACK có `SETTINGS_QPACK_BLOCKED_STREAMS` để giới hạn số streams có thể bị blocked bởi các tham chiếu dynamic table chưa được decoder biết.

- Encoder có thể chọn static references hoặc literals để giảm nguy cơ blocked.
- Decoder có thể cần đợi encoder-stream instructions hợp lệ.
- Blocked-stream limit và dynamic-table capacity phải được tuân thủ theo SETTINGS.
- **Một field section bị blocked tạm thời không tự động là HTTP `504`**.

### 11.2. Static/literal encoding là đánh đổi hợp lý

Dùng fewer dynamic references chưa được xác nhận có thể tốn thêm header bytes, nhưng giúp giảm latency tail do chờ dynamic entries trên những đường mạng đặc biệt.

Đó là ví dụ điển hình của đánh đổi **compression ratio ↔ khả năng tiến triển**. Bật HTTP/3 không có nghĩa QPACK luôn compress tối đa.

### 11.3. Đừng nhầm QPACK với HTTP cache

| QPACK table | HTTP cache |
| --- | --- |
| Lưu field entries để **nén metadata** | Lưu response representation |
| Sống trong context nén theo connection/hướng | Sống theo cache policy, key, TTL/validator |
| Có thể khiến HEADERS chờ dynamic insert | Cache HIT có thể **bỏ hẳn request tới origin** |
| Không quyết định `304` | `ETag`/`If-None-Match` giúp revalidation |
| Không xác thực user | Cache private/public và authorization cần policy riêng |

## 12. Flow control và congestion control: một dạng chia sẻ khác

Dù HTTP/2 đã có streams và HTTP/3 có QUIC streams, chúng **vẫn chia sẻ tài nguyên của một connection**.

### 12.1. HTTP/2 stream và connection windows

HTTP/2 dùng:

- **Stream-level flow control** cho DATA của từng stream.
- **Connection-level flow control** cho tổng DATA của connection.
- **`WINDOW_UPDATE`** để tăng window.
- **`SETTINGS_INITIAL_WINDOW_SIZE`** để cấu hình stream window ban đầu theo protocol.

Nếu client **không đọc body** của stream A, stream window của A có thể cạn; nếu connection window cũng không được tăng phù hợp, **stream B có thể bị ảnh hưởng**.

```mermaid
flowchart TD
    C["HTTP/2 connection window"] --> A["Stream 1 window\n/large-download"]
    C --> B["Stream 3 window\n/fast"]
    C --> D["Stream 5 window\n/notifications"]
    A --> X["Ứng dụng đọc body chậm"]
    X --> Y["Nếu window không tăng,\nDATA có thể bị chặn"]
```

**Không gọi mọi flow-control stall là TCP HOL**. Đây là giới hạn do phía nhận quy định ở HTTP/2, khác với TCP in-order byte delivery khi packet loss.

### 12.2. QUIC stream và connection flow control

QUIC dùng các tín hiệu như:

- `MAX_STREAM_DATA`: hạn mức data của một stream.
- `MAX_DATA`: hạn mức data toàn connection.
- `MAX_STREAMS`: giới hạn số streams được mở.
- `DATA_BLOCKED`/`STREAM_DATA_BLOCKED`: các chỉ báo tình trạng bị chặn bởi flow-control limit theo quy tắc.

Độc lập giữa các stream về **reassembly** không có nghĩa các stream có hạn mức connection vô tận.

### 12.3. Congestion control

HTTP/2/TCP và HTTP/3/QUIC đều cần **congestion control**. Khi packet loss/RTT cho thấy nghẽn, transport giảm hoặc điều chỉnh lượng dữ liệu được gửi trong mạng.

Một connection QUIC có nhiều streams nhưng vẫn có **congestion budget chung** theo thiết kế triển khai. Stream nhỏ có thể bị chậm do shared congestion, dù không bị chặn bởi missing bytes của stream lớn.

### 12.4. Khi nào “hội chứng một connection” thực sự là vấn đề?

| Hạn chế | H2/TCP | H3/QUIC | Dấu hiệu |
| --- | --- | --- | --- |
| Thiếu bytes trước trong một ordered byte stream chung | Có | Tránh dạng cross-stream HOL này | TCP retransmissions cùng stalls |
| Stream flow control | Có | Có | Window cạn, receiver không tiêu thụ |
| Connection flow control | Có | Có | Nhiều streams đồng thời không phát DATA |
| Connection congestion | TCP | QUIC | RTT/loss và bytes-in-flight giới hạn |
| HTTP-layer response FIFO | Không giữa h2 streams | Không giữa h3 request streams | Không nên xuất hiện chỉ do request order |
| Header compression dependency | HPACK ordered header context | QPACK dynamic entry blocked có giới hạn | HEADERS decode chờ |
| Shared backend queue | Có thể | Có thể | Handler chưa bắt đầu, DB/thread pool đầy |

**Cùng một triệu chứng có nhiều tầng nguyên nhân**; cần metric đúng tầng.

## 13. Prioritization và scheduling: ai được gửi trước?

HTTP/2/HTTP/3 có các cơ chế biểu đạt ưu tiên/tổ chức truyền tải; tùy protocol version và implementation, ứng dụng có thể dùng **Priority** thông tin để gợi ý độ khẩn cấp. Nhưng priority **không phải cam kết** mọi frame của request ưu tiên sẽ luôn được gửi trước.

### 13.1. Ưu tiên không xóa ràng buộc thứ tự bên dưới

- **HTTP/1.1 pipelining:** server không được đảo final responses trên connection chỉ vì B ưu tiên hơn A.
- **HTTP/2:** có thể lên lịch frames từ streams khác nhau, nhưng TCP packet loss vẫn có thể làm stall phần bytes sau.
- **HTTP/3:** có thể ưu tiên streams, nhưng shared congestion/flow limits và QPACK dependencies vẫn áp dụng.
- **Gateway/application:** priority chỉ có ích nếu scheduler/rate limiter/pool thực sự tôn trọng theo chính sách.

### 13.2. Ví dụ nhóm tài nguyên

Một trang có thể muốn:

- HTML/CSS quan trọng hiển thị trước.
- Ảnh ngoài viewport tải sau.
- Video streaming không chiếm hết shared bandwidth.
- API tương tác người dùng có deadline phù hợp.
- Telemetry gửi với ưu tiên thấp.

Trước khi điều chỉnh priority, thường cần tránh **tải quá nhiều nội dung không cần thiết**, dùng cache và giới hạn concurrency. Một priority field không sửa được SQL N+1 hay slow dependency.

### 13.3. Cẩn thận với “HTTP/2 priority tree”

HTTP/2 có mô hình ưu tiên ban đầu, nhưng hệ sinh thái đã có cơ chế **extensible priorities** trong tiêu chuẩn bổ sung. Không khẳng định mọi browser/server hiện tại dùng đúng một priority tree cũ hoặc đảm bảo thực hiện scheduling giống nhau.

Khi đo, nên xác minh **implementation/client/gateway thực tế** có sử dụng và tôn trọng tín hiệu ưu tiên nào.

## 14. Queueing ở application: HOL dù HTTP/3 vẫn khỏe

Một HTTP/3 connection có thể hoàn toàn khỏe nhưng tất cả requests được forward tới **một backend worker hoặc DB connection** đang xử lý một truy vấn lâu.

```mermaid
sequenceDiagram
    participant C as HTTP/3 Client
    participant G as Gateway
    participant P as Backend worker pool (1 slot)
    participant D as Database

    C->>G: Stream 0 GET /slow
    C->>G: Stream 4 GET /fast
    G->>P: Dispatch /slow
    G->>P: Queue /fast
    P->>D: SQL query /slow
    Note over P: Slot duy nhất đang bận
    D-->>P: /slow complete
    P-->>G: /slow response
    P->>D: Query /fast
    D-->>P: /fast complete
    P-->>G: /fast response
    G-->>C: Responses theo tiến triển ứng dụng
```

Ở đây delay của `/fast` đến từ **worker pool**. Chuyển HTTP/2 sang HTTP/3 **không giải quyết** nếu pool vẫn chỉ có một slot.

### 14.1. Những queue nên đo riêng

1. **Client-side queue:** request chờ connection/stream slot trong client pool.
2. **CDN/gateway queue:** chờ upstream connection, route limit, rate limit hoặc circuit breaker.
3. **Server accept/worker queue:** chờ thread/event loop/worker capacity.
4. **DB connection pool:** chờ một connection tới database.
5. **DB lock/query queue:** chờ transaction lock hoặc query execution.
6. **External API queue:** chờ downstream service bị rate limited.
7. **Application dependency:** phải nhận kết quả A rồi mới biết cách tạo request B.

Nếu gộp tất cả vào “network latency”, phương án tối ưu sẽ lệch hướng.

### 14.2. Amdahl và bottleneck chuyển chỗ

Khi giảm chi phí transport hoặc header compression, bottleneck có thể **chuyển sang backend**. Ví dụ tốc độ mạng cải thiện nhưng DB connection pool vẫn có 10 slots; tăng concurrency của client có thể làm queue lớn hơn và p99 chậm hơn.

Không tối ưu riêng HTTP version mà bỏ qua end-to-end service capacity.

## 15. Proxy, CDN và load balancer: HOL có thể xuất hiện ở từng chặng

Trong thực tế, client không nhất thiết nói trực tiếp với origin. Một hệ thống có thể:

```mermaid
flowchart LR
    B["Browser"] -->|"HTTP/3 trên QUIC"| E["CDN Edge"]
    E -->|"HTTP/2 trên TCP"| G["API Gateway"]
    G -->|"HTTP/1.1 pool"| O["Java Origin"]
    O --> DB["Database"]
```

Một browser thấy `h3` **không có nghĩa origin dùng h3**. Ở ví dụ này:

- **B → E:** không có TCP HOL; có thể gặp QUIC congestion/QPACK/application delay.
- **E → G:** HTTP/2 multiplexing có thể bị TCP HOL khi packet loss trên chặng đó.
- **G → O:** nếu gateway dùng HTTP/1.1 connections với request ordering hoặc giới hạn pool, có thể xuất hiện tuần tự/queue.
- **O → DB:** lock/query/pool bottleneck hoàn toàn độc lập HTTP version.

### 15.1. Bị chặn ở một hop nhưng không ở hop khác

```mermaid
sequenceDiagram
    participant B as Browser (h3)
    participant E as CDN (h3 client)
    participant G as Gateway (h2 upstream)
    participant O as Origin

    B->>E: Stream 0: GET /slow
    B->>E: Stream 4: GET /fast
    E->>G: HTTP/2 stream 1: GET /slow
    E->>G: HTTP/2 stream 3: GET /fast
    Note over E,G: TCP mất đoạn dữ liệu upstream
    G-->>E: Data bị chậm do TCP retransmission
    Note over E: Browser không có TCP nhưng vẫn chờ CDN upstream
    E-->>B: Responses khi có đủ dữ liệu upstream
```

Đây là lời giải thích vì sao **HTTP/3 ở browser không bảo đảm end-to-end không có TCP HOL**: chặng nội bộ của CDN/gateway vẫn có thể dùng TCP.

### 15.2. L4 và L7 load balancing

- **L4 load balancer:** định tuyến theo flow/socket/transport, không nhất thiết hiểu URL, method hay HTTP stream ID.
- **L7 proxy/gateway:** hiểu HTTP requests, có thể route khác nhau theo method/authority/path, tạo cache response hoặc limit từng request.
- Một upstream HTTP/1.1 connection có thể được reuse cho requests của nhiều người dùng; không nên gắn một connection với một user session.
- Nếu L7 gateway chọn cùng một backend nghẽn cho nhiều requests, hiệu năng vẫn có thể bị HOL ở backend dù frontend dùng multiplexing.

### 15.3. Đổi HTTP version tại proxy phải giữ semantics

Khi proxy đổi h3 ↔ h2 ↔ h1:

| Thông tin | Phải giữ/biến đổi đúng |
| --- | --- |
| Method/URI/authority | `:method`, `:scheme`, `:authority`, `:path` ↔ request line/Host |
| Response status | `:status` ↔ HTTP/1.1 status line |
| Body | H3 DATA/QUIC stream ↔ H2 DATA/END_STREAM ↔ h1 Content-Length/chunked |
| Headers | QPACK/HPACK decode và encode theo chặng |
| Hop-by-hop fields | Không copy `Connection`/`Transfer-Encoding: chunked` vào h2/h3 |
| Cache/redirect | Theo HTTP semantics, không đổi vì wire framing |
| Retry/errors | Không giả định stream reset = HTTP 500; áp policy và idempotency |

**Không có một stream ID hay compression table end-to-end chung** qua các proxies. Dùng `traceparent`/request ID nếu cần correlation.

## 16. Caching: cache HIT có thể loại bỏ hoàn toàn hàng đợi upstream

HOL của một connection chỉ ảnh hưởng **những requests thực sự đi qua connection/chặng đó**. Cache có thể làm một số requests không cần đi qua upstream.

### 16.1. Browser, CDN và application cache

| Cache | Nằm ở đâu? | Lợi ích liên quan HOL |
| --- | --- | --- |
| Browser HTTP cache | Client | Fresh HIT có thể bỏ request mạng |
| Service Worker Cache Storage | Client theo logic ứng dụng | Có thể trả response không chờ network, nhưng phải quản lý freshness riêng |
| CDN/reverse proxy shared HTTP cache | Edge | HIT giảm requests tới gateway/origin |
| Application/Redis data cache | Origin hoặc backend | Giảm DB/processing time nếu hit |
| HPACK/QPACK table | Protocol encoder/decoder | **Không cache response**; chỉ nén header fields |

Nếu `GET /fast` là CDN HIT, nó có thể hoàn tất sớm không phụ thuộc một origin query `/slow`. Nhưng nếu edge cũng bão hòa CPU/connection hoặc gặp network congestion ở chặng browser, **HIT cũng có thể bị chậm**.

### 16.2. ETag/304 và body không cần truyền lại

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
If-None-Match: "v7"

```

Nếu representation chưa thay đổi, origin có thể trả:

```http
HTTP/1.1 304 Not Modified
ETag: "v7"
Cache-Control: public, max-age=60

```

`304` **không có body**. Cache có thể dùng representation đã lưu để phục vụ request. Điều này giảm bytes body phải truyền và có thể giảm cạnh tranh trên đường mạng, nhưng **không biến HTTP/1.1 pipelining thành multiplexing**.

### 16.3. Cache key và content negotiation

Một API có thể trả tiếng Việt hay tiếng Anh tùy `Accept-Language`:

```http
GET /v1/help HTTP/1.1
Host: api.example.test
Accept-Language: vi

```

Nếu response có `Vary: Accept-Language`, cache cần phân biệt những variants liên quan. Cache key sai có thể trả dữ liệu ngôn ngữ khác và bị nhầm là “sự cố HTTP/3”.

**Đừng dùng `Cache-Control: public` cho response riêng tư chỉ để giảm HOL.** Đúng semantics và an toàn dữ liệu quan trọng hơn vài mili giây.

## 17. Redirect: tạo request mới và có thể đổi connection

Redirect là một **HTTP response `3xx` với `Location`**, không phải transport packet retry.

```http
HTTP/1.1 308 Permanent Redirect
Location: https://static.example.test/v2/product/42
Content-Length: 0

```

Nếu client theo redirect:

1. Kết thúc xử lý response redirect hiện tại.
2. Tạo **request HTTP mới** tới `Location`.
3. Đánh giá method/body semantics của status redirect.
4. Kiểm tra origin/credential scope và lựa chọn connection/version phù hợp.
5. Có thể dùng một connection khác vì authority/endpoint thay đổi.

### 17.1. Redirect khác HOL

Nếu request B chờ redirect A vì **B chỉ được tạo khi biết Location của A**, đó là **dependency của ứng dụng/protocol flow**, không nhất thiết là HOL của TCP hoặc HTTP pipeline.

Một waterfall có nhiều requests tuần tự sau `301`/`302` không tự chứng minh HTTP/1.1 FIFO HOL.

### 17.2. Method retention

- `307`/`308`: khi tự theo redirect, giữ method/body.
- `303`: thường chuyển thành GET trừ HEAD.
- `301`/`302`: có hành vi tương thích lịch sử với một số POST.
- Khi chuyển sang authority khác, tránh chuyển bearer token/cookie không phù hợp.

HTTP/2/3 stream multiplexing không cho phép bỏ qua logic method/credential này.

## 18. Content negotiation: nhiều representations, nhiều kích thước body

Hai requests cùng URL có thể chọn representations khác nhau:

```text
Request A:
  GET /v1/reports/7
  Accept: application/pdf
  Accept-Language: vi

Request B:
  GET /v1/reports/7
  Accept: application/json
  Accept-Language: en
```

Response A có thể là PDF lớn, response B có thể là JSON rất nhỏ. Trong HTTP/1.1 **pipelining trên cùng connection**, nếu A đi trước và body PDF cần truyền lâu, response JSON của B phải đợi. Với HTTP/2/3 streams riêng, **scheduler có thể xen kẽ/ưu tiên** bytes của B, dù transport và pool vẫn có giới hạn.

### 18.1. Content coding khác HTTP version

`Accept-Encoding: gzip, br`/`Content-Encoding: gzip` hoặc `br` liên quan **nén representation body**. Nó có thể giảm bytes truyền, gián tiếp làm ngắn một response lớn và giảm contention.

- **HTTP/2 HPACK:** nén header field sections.
- **HTTP/3 QPACK:** nén header field sections.
- **gzip/br:** nén body.
- **HTTP cache:** lưu representation.
- **Flow control:** giới hạn bytes được gửi/nhận.

Chúng không phải cùng một tính năng.

### 18.2. Chọn media type đúng

`Accept: application/pdf` không làm endpoint trở thành HTTP/2 hay HTTP/3. `Content-Type: application/pdf` nói về representation; `406 Not Acceptable`, `415 Unsupported Media Type` là HTTP statuses theo semantics.

Nếu API trả response quá lớn/chậm, việc dùng pagination, fields projection, streaming, cache hoặc nén phù hợp có thể quan trọng hơn việc đổi transport.

## 19. Transport timeout và HTTP status: phân biệt trước khi chẩn đoán

Đôi khi client nói “request timeout”, nhưng **chưa chắc có HTTP response**.

| Tín hiệu quan sát | Có nhất thiết HTTP response không? | Ý nghĩa |
| --- | --- | --- |
| `200 OK`/`:status=200` và body hoàn chỉnh | Có | Request thành công theo response |
| `408 Request Timeout` | Có, nếu server đã gửi | Server timeout theo HTTP semantics |
| `425 Too Early` | Có | Liên quan xử lý early data có nguy cơ replay |
| `429 Too Many Requests` | Có | Quota/rate limiting |
| `502 Bad Gateway` | Có nếu gateway gửi | Gateway gặp upstream response không hợp lệ |
| `503 Service Unavailable` | Có nếu server/gateway gửi | Tạm không phục vụ theo policy |
| `504 Gateway Timeout` | Có nếu gateway gửi | Gateway không nhận upstream response kịp |
| TCP retransmission | **Không** | Transport khôi phục bytes |
| TCP RST/EOF trước khi đủ response | **Không bắt buộc** | Connection bị cắt/chấm dứt |
| HTTP/2 `RST_STREAM` | **Không bắt buộc** | Stream bị hủy/lỗi theo protocol |
| HTTP/2 `GOAWAY` | **Không** | Connection drain/lifecycle signal |
| HTTP/3 QUIC `RESET_STREAM` | **Không bắt buộc** | Một QUIC stream bị reset |
| HTTP/3 `GOAWAY` | **Không** | Graceful drain ở HTTP/3 |
| QUIC `CONNECTION_CLOSE` | **Không bắt buộc** | Đóng transport connection |
| QPACK blocked field section | **Chưa thể kết luận** | HEADERS chờ dynamic insert |
| TLS handshake failure | **Không** | Thất bại trước HTTP response |

**Một response có status `200` nhưng body chưa đầy đủ** vẫn có thể bị lỗi nếu stream bị reset giữa chừng. HTTP success phải được đánh giá theo **response hoàn chỉnh** và yêu cầu integrity của ứng dụng.

### 19.1. “HTTP status 0” không phải chuẩn

Một số SDK dùng `status=0` để biểu diễn network failure. Đó là quy ước nội bộ; **HTTP không định nghĩa status code 0**. Khi phân tích HOL hoặc timeout, cần phân loại **no response** khác **`504` thật**.

### 19.2. Lỗi transport không nhất thiết là HOL

Một TCP reset có thể chấm dứt tất cả HTTP/2 streams trên connection. Đây là **connection failure**, không đồng nghĩa có một phần tử đứng đầu hàng đang làm các phần tử khác chờ. Một TCP segment mất nhưng được khôi phục thành công có thể gây **transport HOL tạm thời** mà không làm request fail.

Tách hai loại sự kiện: **stall có phục hồi** và **failure không có response hoàn chỉnh**.

## 20. Retry, idempotency và side effect khi response bị mất

HOL có thể khiến request đến hạn timeout. Nhưng retry khi không biết server đã xử lý đến đâu có thể gây vấn đề nghiệp vụ nghiêm trọng.

### 20.1. Một POST commit rồi connection bị lỗi

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant O as Order Service
    participant D as Database

    C->>G: POST /v1/orders
    G->>O: Forward POST
    O->>D: COMMIT order #123
    D-->>O: Đã commit
    Note over C,G: TCP/QUIC connection lỗi hoặc deadline hết
    O-->>G: 201 Created + Location
    Note over C: Chưa biết kết quả transaction
```

Client **không nhận `201`** không chứng minh đơn **chưa** được tạo. Dù connection lỗi là do HOL, packet loss hay proxy timeout, logic retry vẫn phải đúng.

### 20.2. Method semantics

| Method | Thuộc tính HTTP cơ bản | Cân nhắc retry |
| --- | --- | --- |
| `GET`/`HEAD` | Safe, idempotent | Thường retry có kiểm soát nếu lỗi tạm thời và app triển khai đúng |
| `PUT` | Idempotent về intended effect | Cần xét preconditions, version tài nguyên và side effects |
| `DELETE` | Idempotent về intended effect | Retry có thể nhận status khác, không nhất thiết sai |
| `POST` | Không idempotent mặc định | Cần idempotency key được server hỗ trợ hoặc đối soát |
| `PATCH` | Không idempotent mặc định | Tùy patch semantics và hợp đồng |

Đừng nghĩ HTTP/2/3 tự biến `POST` thành safe chỉ vì stream có ID riêng hoặc QUIC hỗ trợ loss recovery.

### 20.3. Idempotency-Key

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: order-req-abc123

{"productId":42,"quantity":1}
```

HTTP/2/3 cũng có thể mang field này trong header field section tương ứng. Tuy nhiên:

- `Idempotency-Key` chỉ hiệu quả khi **server thực sự triển khai** hợp đồng.
- Server cần ràng buộc key với payload/operation, lưu outcome và xử lý concurrent duplicate.
- Client vẫn phải xét timeout/retry budget/backoff.
- Một `504` do gateway tạo có thể xảy ra **sau khi origin commit**.

### 20.4. Retry amplification

Nếu client retry 3 lần, gateway retry 3 lần và backend adapter retry 3 lần, một lỗi có thể khuếch đại tải rất nhanh, khiến queue/latency tệ hơn. Cần chọn layer retry, tổng deadline, jitter và giới hạn attempts.

**Giảm HOL không thay yêu cầu transaction safety.**

## 21. Khi nào HTTP/3 cải thiện so với HTTP/2?

HTTP/3 thường đáng xem xét khi:

- Client có nhiều concurrent HTTP requests trên cùng origin.
- Mạng có packet loss/jitter khiến **TCP transport HOL** đáng kể.
- Hạ tầng/CDN hỗ trợ QUIC tốt, UDP path ổn định.
- Connection được tái sử dụng đủ lâu để lợi ích bù chi phí setup.
- Server/edge có đủ capacity, không bị DB/worker queue thống trị.
- QPACK/flow-control settings hợp lý, không tạo stalls mới.

Nhưng HTTP/3 **không mặc nhiên tốt hơn** khi:

- Network loss thấp và HTTP/2/TCP đã ổn định.
- Backend là bottleneck chiếm phần lớn latency.
- UDP 443 bị chặn hoặc middlebox gây fallback.
- Connection mới, handshake/resumption chưa có lợi thế.
- Workload chỉ một request nhỏ, ít concurrency.
- Header fields có nhiều QPACK blocked references.
- H3 implementation/config chưa được tune hoặc quan sát đủ.
- Cache/route/auth gây chi phí cao bất kể protocol.

### 21.1. So sánh phải kiểm soát biến

Để kết luận h3 tốt hơn h2 về HOL, so sánh cần cùng:

1. URL/method/request body và response size.
2. Cache state (HIT/MISS, warm/cold), content negotiation và compression.
3. Network RTT/loss/bandwidth.
4. Backend workload, DB/query state và worker pool.
5. Keep-alive/warm connection vs cold handshake.
6. Number of concurrent requests và deadlines.
7. Percentiles (p50/p95/p99), không chỉ trung bình.
8. Actual protocol per hop; h3 ở browser không chứng minh upstream không có TCP.
9. Retry/fallback attempts và các request không hoàn tất.

Nếu không kiểm soát, một `/fast` nhanh hơn trong thử nghiệm có thể do **cache HIT**, không phải QUIC.

## 22. Java 17 thực hành: tạo server chậm/nhanh để quan sát queueing

Bài lab dùng **JDK 17** và module `jdk.httpserver` để tạo hai endpoint HTTP/1.1 local. Nó giúp phân biệt **gọi tuần tự ở client** với **gọi đồng thời qua nhiều connection**. Nó **không tự là server HTTP/2/HTTP/3** và **không chứng minh pipelining**.

**Không cần chạy bất kỳ code nào trong bước soạn tài liệu này.** Người học có thể tự chạy trong môi trường Java 17 sau khi đọc và hiểu các giới hạn.

### 22.1. HTTP/1.1 local server với hai handlers

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;

import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.Executors;

public final class LocalHolLabServer {
    static void handle(HttpExchange exchange, long millis) throws IOException {
        try {
            // Giới hạn lab ở GET, không có auth/transaction thật.
            if (!"GET".equals(exchange.getRequestMethod())) {
                exchange.getResponseHeaders().set("Allow", "GET");
                exchange.sendResponseHeaders(405, -1);
                return;
            }

            try {
                Thread.sleep(millis);
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                exchange.sendResponseHeaders(503, -1);
                return;
            }

            String json = "{\"path\":\"" +
                exchange.getRequestURI().getPath() +
                "\",\"delayMs\":" + millis + "}";
            byte[] body = json.getBytes(StandardCharsets.UTF_8);

            exchange.getResponseHeaders().set(
                "Content-Type", "application/json; charset=utf-8");
            exchange.getResponseHeaders().set(
                "Cache-Control", "no-store");
            exchange.sendResponseHeaders(200, body.length);

            try (OutputStream out = exchange.getResponseBody()) {
                out.write(body);
            }
        } finally {
            exchange.close();
        }
    }

    public static void main(String[] args) throws IOException {
        HttpServer server = HttpServer.create(
            new InetSocketAddress("127.0.0.1", 8080), 0);

        server.createContext("/slow",
            exchange -> handle(exchange, 800));
        server.createContext("/fast",
            exchange -> handle(exchange, 20));

        // Nhiều workers để hai handlers có thể chạy đồng thời.
        server.setExecutor(Executors.newFixedThreadPool(8));
        server.start();
        System.out.println("Lab: http://127.0.0.1:8080");
    }
}
```

Giải thích:

- `/slow` và `/fast` **giả lập** thời gian xử lý bằng `Thread.sleep`.
- Server có thread pool để không cố ý đặt toàn bộ handlers vào một worker duy nhất.
- `Cache-Control: no-store` giúp tránh nhầm browser/client HTTP cache HIT với thời gian xử lý.
- `Content-Length` được server quản lý dựa trên `body.length`, **không phải String.length()**.
- Chỉ bind `127.0.0.1`, không mở endpoint lab ra mạng công cộng.
- `HttpServer` của JDK minh họa HTTP/1.x local; không dùng nó để đo HTTP/2/TCP HOL hoặc QUIC.

### 22.2. Biên dịch và chạy trong thư mục lab

```bash
# Tại thư mục chỉ chứa LocalHolLabServer.java của bài lab:
javac --add-modules jdk.httpserver LocalHolLabServer.java
java --add-modules jdk.httpserver LocalHolLabServer
```

Nếu port 8080 đã bị ứng dụng khác chiếm, đổi port một cách nhất quán trong server và client. Đây là ví dụ **dành cho môi trường người học**, không phải lệnh worker cần thực thi trong repository.

### 22.3. Client gọi tuần tự bằng Java HttpClient

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class SequentialHolDemo {
    static final HttpClient CLIENT = HttpClient.newBuilder()
        .version(HttpClient.Version.HTTP_1_1)
        .connectTimeout(Duration.ofSeconds(3))
        .build();

    static void get(String path) throws Exception {
        long start = System.nanoTime();
        var request = HttpRequest.newBuilder()
            .uri(URI.create("http://127.0.0.1:8080" + path))
            .timeout(Duration.ofSeconds(5))
            .GET()
            .build();

        var response = CLIENT.send(
            request, HttpResponse.BodyHandlers.ofString());

        long ms = (System.nanoTime() - start) / 1_000_000;
        System.out.println(path + " status=" + response.statusCode()
            + " elapsedMs=" + ms
            + " version=" + response.version());
    }

    public static void main(String[] args) throws Exception {
        get("/slow");
        get("/fast");
    }
}
```

Khi chạy, thời gian **tổng** của hai requests có thể gần mức `800 + 20 ms` cộng overhead. Điều này minh họa **client serialization**; chưa chứng minh server xử lý pipeline hay có transport HOL.

### 22.4. Client gọi đồng thời bằng sendAsync

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;

public final class ConcurrentHolDemo {
    static HttpRequest request(String path) {
        return HttpRequest.newBuilder()
            .uri(URI.create("http://127.0.0.1:8080" + path))
            .timeout(Duration.ofSeconds(5))
            .GET()
            .build();
    }

    public static void main(String[] args) {
        HttpClient client = HttpClient.newBuilder()
            .version(HttpClient.Version.HTTP_1_1)
            .connectTimeout(Duration.ofSeconds(3))
            .build();

        long start = System.nanoTime();
        CompletableFuture<HttpResponse<String>> slow =
            client.sendAsync(request("/slow"),
                HttpResponse.BodyHandlers.ofString());

        CompletableFuture<HttpResponse<String>> fast =
            client.sendAsync(request("/fast"),
                HttpResponse.BodyHandlers.ofString());

        slow.whenComplete((res, err) -> System.out.println(
            "slow completed after " +
            ((System.nanoTime() - start) / 1_000_000) + " ms"));
        fast.whenComplete((res, err) -> System.out.println(
            "fast completed after " +
            ((System.nanoTime() - start) / 1_000_000) + " ms"));

        CompletableFuture.allOf(slow, fast).join();
        System.out.println("slow status=" + slow.join().statusCode());
        System.out.println("fast status=" + fast.join().statusCode());
    }
}
```

Điều cần quan sát:

1. Cả hai `sendAsync` được gọi trước khi chờ `allOf`.
2. `fast` **có thể hoàn tất trước** `slow` khi server đủ workers.
3. Với HTTP/1.1, client **có thể dùng hai TCP connections** cho requests đồng thời.
4. **`sendAsync` không tự chứng minh HTTP/1.1 pipelining** hoặc HTTP/2 multiplexing.
5. Thời gian đo có overhead của Java scheduling, connection setup và local runtime.
6. `allOf` đợi cả hai; việc in kết quả sau `allOf` theo thứ tự lập trình **không phải thứ tự wire**.
7. `whenComplete` minh họa hoàn tất tương đối, nhưng in từ threads khác có thể không có thứ tự chính xác tới từng nanosecond.

### 22.5. Muốn kiểm chứng pipelining thật thì sao?

Bạn cần chứng minh trên **một HTTP/1.1 TCP connection** rằng:

```text
t0: GET /slow được gửi
t1: GET /fast được gửi
t2: Final response /slow bắt đầu/hoàn tất
t3: Final response /fast bắt đầu/hoàn tất

Điều kiện pipeline:
  t1 < thời điểm nhận final response /slow.
```

Một raw-socket client có thể gửi hai GET trước khi đọc response, nhưng server/proxy phải hỗ trợ tình huống đó đúng cách. Không dùng kết quả của `sendAsync`, “connection reused” hoặc hai `CompletableFuture` làm bằng chứng pipeline.

**Trong lab production-like, đo theo HTTP/2 server hoặc HTTP/3 server có hỗ trợ thực**, không “ép” JDK local `HttpServer` thành h2/h3 bằng việc thêm header.

## 23. curl: quan sát version và thời gian, không coi cờ là kết quả

### 23.1. Kiểm tra công cụ

```bash
curl --version
```

Các bản `curl` có thể được build khác nhau về hỗ trợ HTTP2/HTTP3. Nếu binary thiếu HTTP/3/QUIC, `--http3` hoặc `--http3-only` không phải lệnh hợp lệ để kết luận endpoint không hỗ trợ.

### 23.2. Đo endpoint lab HTTP/1.1

```bash
# Local server của bài lab:
curl --verbose --http1.1 \
  http://127.0.0.1:8080/slow

curl --verbose --http1.1 \
  http://127.0.0.1:8080/fast

# Hai URLs trong cùng phiên curl có thể được request tuần tự
# và có thể reuse TCP connection; KHÔNG tự chứng minh pipelining.
curl --verbose --http1.1 \
  http://127.0.0.1:8080/slow \
  http://127.0.0.1:8080/fast
```

Nếu muốn đo chính xác gửi request B trước hay sau nhận response A, phải nhìn **thời điểm request bytes được gửi trên cùng socket**. Verbose log về reuse chỉ nói về **connection reuse**, không đủ chứng minh pipelining.

### 23.3. Quan sát HTTP/2/3 ở endpoint hỗ trợ

```bash
# Host ví dụ: thay bằng HTTPS endpoint thật được phép kiểm thử.
curl --verbose --http1.1 \
  'https://api.example.test/v1/products/42'

curl --verbose --http2 \
  'https://api.example.test/v1/products/42'

# Chỉ nếu curl build hỗ trợ HTTP/3/QUIC:
curl --verbose --http3 \
  'https://api.example.test/v1/products/42'

# Cần HTTP/3, không fallback theo chế độ công cụ:
curl --verbose --http3-only \
  'https://api.example.test/v1/products/42'
```

- `--http2` có thể thương lượng h2 qua ALPN với HTTPS nhưng không đảm bảo server chọn h2.
- `--http3` có thể dùng cơ chế fallback phù hợp của curl; `--http3-only` là chế độ nghiêm ngặt hơn.
- **Cần nhìn version thực tế**, không chỉ nhìn cờ dòng lệnh.
- Một request đơn lẻ không chứng minh việc giảm HOL giữa nhiều concurrent streams.

### 23.4. Tách thời gian trong curl

```bash
curl --silent --show-error --output /dev/null \
  --write-out 'version=%{http_version} status=%{http_code} dns=%{time_namelookup} connect=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total}\n' \
  --http2 'https://api.example.test/v1/products/42'
```

Dòng lệnh trên có các dấu xuống dòng chỉ để dễ đọc. Những mốc như `time_starttransfer` là **thời gian theo góc nhìn curl**, không tách được hoàn toàn queueing/backend/TCP HOL chỉ bằng một request. Với concurrent requests, cần kết hợp timestamps và connection/stream metadata.

**Không tạo “benchmark” dựa vào một lần curl trên mạng ngẫu nhiên.** Cần nhiều lần, cùng điều kiện, percentiles và phân tích cache.

### 23.5. `--compressed` không phải bật HPACK

```bash
curl --include --compressed --http2 \
  'https://api.example.test/v1/products/42'
```

`--compressed` đề cập **content encoding** của response. HPACK đi cùng HTTP/2 framing; QPACK đi cùng HTTP/3. Việc giảm body size bằng gzip/br có thể ảnh hưởng latency, nhưng không chứng minh loại HOL nào đang tồn tại.

## 24. Browser Network waterfall: cách đọc tránh kết luận sai

Một waterfall có thể cho thấy requests chờ trong các giai đoạn khác nhau. Tên cột/giai đoạn phụ thuộc trình duyệt và phiên bản; không nên suy một chẩn đoán duy nhất chỉ từ màu sắc thanh.

### 24.1. Những thứ nên mở trong DevTools

- **Protocol:** `http/1.1`, `h2`, `h3` nếu UI có hiển thị.
- **Initiator / dependency:** request được JavaScript tạo sau response trước hay tạo đồng thời?
- **Queued/Stalled:** client-side scheduler/pool/priority.
- **DNS/Connect/SSL:** chi phí thiết lập kết nối nếu có.
- **Waiting (TTFB):** thời gian chờ byte đầu; gồm nhiều yếu tố.
- **Content download:** thời gian tải body.
- **Transferred / cache / Service Worker:** request có thực sự đi qua network hay không.
- **Size, Content-Length, Content-Encoding:** response có lớn hoặc streaming không.
- **Waterfall timestamps:** request start/end, thời gian chồng lấn.

### 24.2. Vì sao “Stalled” không đồng nghĩa TCP HOL?

Một trình duyệt có thể hiển thị “Stalled/Queued” khi:

- Đang chờ connection slot HTTP/1.1.
- Đang chờ scheduling/priority.
- Đang chờ HTTP/2 max concurrent streams.
- Resource bị cache/Service Worker/extension ảnh hưởng.
- Client app chưa thật sự gửi request.
- Network stack đang chờ một điều kiện khác.

**TCP HOL là giả thuyết cụ thể**; muốn khẳng định cần dấu hiệu missing TCP bytes/retransmission cùng thời điểm, không chỉ một nhãn UI.

### 24.3. HTTP/3 ở browser chỉ nói về chặng browser

Một request được hiển thị `h3` có thể nhận response từ CDN, còn CDN dùng `h2`/TCP tới origin. Nếu origin chậm do TCP packet loss ở upstream, browser vẫn thấy response muộn dù **không dùng TCP ở chặng đầu**.

## 25. Distributed tracing: tách “đến server”, “xử lý” và “trả về”

Một trace hữu ích nên thể hiện các chặng:

```text
Client:
  request_created
  connection_or_stream_acquired
  request_sent
  first_response_headers
  response_body_complete / failed

Gateway:
  request_received
  cache_lookup
  upstream_wait
  upstream_request_sent
  upstream_headers_received
  response_forward_complete

Origin:
  handler_queued
  handler_started
  db_connection_wait
  db_query_start/end
  response_headers_written
  response_body_complete
```

Không nhất thiết mọi hạ tầng đều hỗ trợ tất cả timestamps. Nhưng nếu **handler /fast kết thúc sau 20 ms, gateway đã nhận response nhưng client chờ 800 ms**, hãy tìm **outbound queue/framing/TCP/flow-control**. Nếu handler /fast **chưa được khởi động** cho tới khi /slow xong, hãy tìm **worker/pool/application queue**.

### 25.1. Ghi connection ID và stream ID đúng phạm vi

- **TCP connection ID**: chỉ có ý nghĩa trên một chặng/implementation.
- **HTTP/2 stream ID**: chỉ có ý nghĩa trên một HTTP/2 connection.
- **QUIC stream ID**: chỉ có ý nghĩa trên QUIC connection tương ứng.
- **QUIC connection ID**: transport identifier, không phải identity của user.
- **Request trace ID**: dùng để correlation nhiều chặng, với chính sách trust và privacy phù hợp.

Một proxy đổi h3 → h2 → h1 làm stream IDs thay đổi; đừng cố match chúng như một ID end-to-end.

### 25.2. Ví dụ điều tra hai requests

```text
Client:
  t=0 ms    /slow request được gửi
  t=1 ms    /fast request được gửi
  t=850 ms  /slow response hoàn chỉnh
  t=860 ms  /fast response hoàn chỉnh

Server:
  t=0 ms    /slow handler start
  t=1 ms    /fast handler start
  t=21 ms   /fast handler done
  t=800 ms  /slow handler done
```

Dữ liệu giả định này **phù hợp với một ràng buộc sau khi handler hoàn tất**, nhưng **chưa đủ để kết luận do HTTP/1.1 pipeline FIFO** nếu chưa biết version, connection mapping, gateway buffering và transport state.

Một chẩn đoán tốt là **nêu giả thuyết + dữ liệu cần thêm**, không tự nhảy từ hai timestamps tới một kết luận duy nhất.

## 26. Các tình huống thường bị nhầm với HOL

| Tình huống | Có phải HOL theo nghĩa cụ thể nào? | Cách phân biệt |
| --- | --- | --- |
| Một GET chạy SQL 5 giây, không ảnh hưởng GET khác | Không nhất thiết | Kiểm tra request khác có bị buộc chờ không |
| GET B bị gửi sau khi JS await GET A | App sequencing/dependency | Xem request creation time |
| HTTP/1.1 pipelining A trước B, B sẵn sàng nhưng không được gửi | **HTTP protocol-level HOL** | Cùng TCP connection, request B gửi sớm, final response B chờ A |
| H1 A/B đi qua hai TCP connections | Không có FIFO chung ở HTTP | Connection IDs |
| HTTP/2 B chậm đúng lúc TCP retransmission | Có thể **transport HOL** | TCP loss/sequence, frame timing |
| H2 DATA đứng vì WINDOW_UPDATE thiếu | Flow-control blocking | Flow-control counters |
| H3 B chờ QPACK insert | Header-decompression dependency | Encoder stream và blocked counters |
| H3 nhiều streams chậm cùng RTT tăng | Shared congestion hoặc backend | Loss/RTT, queue metrics |
| Gateway upstream pool hết slot | Pool queueing/HOL tài nguyên | Wait time, active connections |
| CDN trả cache HIT nhanh | Không cần origin queue | HIT/MISS logs |
| 308 → request mới tới host khác | Redirect dependency | Location và request chain |
| 504 từ gateway | HTTP timeout response | Upstream logs, deadline, không tự suy transport HOL |
| 200 headers nhưng body bị reset | Transfer failure | Content framing, stream reset |
| POST retry tạo hai đơn | Idempotency/business issue | Transaction and idempotency logs |

## 27. Cách cải thiện theo nguyên nhân

### 27.1. Nếu là HTTP/1.1 pipelining FIFO

- Tránh pipelining sâu khi responses có latency/body size rất khác nhau.
- Nếu client vẫn dùng HTTP/1.1, cân nhắc concurrency bằng **một lượng connection hợp lý** thay vì phụ thuộc pipeline.
- Khi được hỗ trợ, ưu tiên HTTP/2/HTTP/3 để có **multiplexing**.
- Tránh response streaming cực dài chung pipeline với request tương tác cần latency thấp.
- Giới hạn outstanding requests và xử lý close/retry an toàn.

### 27.2. Nếu là HTTP/2 TCP loss HOL

- Kiểm tra packet loss/retransmissions, RTT, MTU, middleboxes và connection health.
- Cân nhắc HTTP/3/QUIC khi client/edge/network hỗ trợ ổn định.
- Đo lại p95/p99 trong môi trường loss và concurrency thực.
- Xem congestion/bandwidth cùng với CPU/flow-control metrics.
- Không tăng số TCP connections vô điều kiện; điều đó có thể tạo tải mới.

### 27.3. Nếu là QPACK blocking trong HTTP/3

- Theo dõi QPACK encoder/decoder stream health và blocked-stream budget.
- Cân nhắc static/literal encoding hoặc tránh dynamic refs chưa được decoder xác nhận khi phù hợp.
- Giới hạn dynamic table size/field list size theo nhu cầu và tài nguyên.
- Đừng đưa secret vào shared compression state tùy tiện.
- Phân biệt HEADERS decoder wait với request đã tới business handler.

### 27.4. Nếu là connection/stream flow control

- Đảm bảo ứng dụng **tiêu thụ/đóng response bodies** đúng cách.
- Xem stream/connection windows và hành vi WINDOW_UPDATE/MAX_DATA phù hợp.
- Giới hạn số streaming responses đồng thời.
- Áp backpressure, bounded buffers và cancellation.
- Không cho một client giữ vô hạn requests/body trong memory.

### 27.5. Nếu là backend queueing

- Tối ưu query/index/N+1 và giao dịch giữ lock lâu.
- Đo worker/thread pool, DB pool, upstream pool **wait time**.
- Đặt concurrency limits/admission control hợp lý.
- Cache đúng semantics, batch hoặc paginate nếu hợp đồng cho phép.
- Thêm request budgets và graceful degradation, không retry ồ ạt.
- Tách workload lớn/nhỏ theo service hoặc scheduling policy nếu có bằng chứng.

### 27.6. Không “tối ưu” bằng cách vi phạm correctness

- Không chuyển `POST` sang GET để dễ cache/0-RTT.
- Không công khai cache response của tài khoản riêng.
- Không bỏ TLS certificate validation để giảm handshake.
- Không loại bỏ auth/rate limit vì chúng có thời gian xử lý.
- Không tắt TCP/QUIC congestion control.
- Không dùng connection/stream ID làm bằng chứng user đã được xác thực.

**Mục tiêu là giảm chờ không cần thiết nhưng giữ nguyên ngữ nghĩa và an toàn hệ thống.**

## 28. Một kế hoạch đo kiểm có thể lặp lại

**Giả thuyết:** trên mạng có packet loss, HTTP/2/TCP gây cross-stream HOL khiến request nhỏ chậm; HTTP/3/QUIC có thể giảm tail latency.

### 28.1. Chuẩn bị

- Hai HTTP endpoints độc lập: `/slow` và `/fast`.
- Server/proxy hỗ trợ h2 và h3 thực sự (không dùng JDK local HttpServer giả làm h3).
- Một môi trường mạng lab được phép điều khiển **RTT/loss/bandwidth**.
- Khả năng đọc actual negotiated version, connection/stream IDs, loss/retransmission metrics.
- Cache bypass/fix cache state; cùng representation size và server workload.

### 28.2. Chạy các kịch bản

| Kịch bản | Mục đích |
| --- | --- |
| H1 tuần tự | Baseline của client serialization |
| H1 hai connections | Minh họa h1 concurrency không có global FIFO |
| H1 pipeline thực sự nếu stack hỗ trợ | Quan sát HTTP-level FIFO HOL |
| H2 concurrent streams trên một connection, loss thấp | Baseline h2 multiplexing |
| H2 concurrent streams, loss giả lập có kiểm soát | Quan sát TCP loss và stalls |
| H3 concurrent streams, cùng điều kiện loss | Quan sát QUIC stream reassembly và shared congestion |
| H3 với QPACK dynamic references/blocked scenario nếu có tooling | Tách QPACK delay khỏi transport |
| Các kịch bản backend pool 1 vs pool đủ worker | Tách app queueing khỏi protocol |

### 28.3. Các số đo cần thu thập

- Client request start, headers received, body complete.
- Handler queued/start/complete tại origin.
- Cache HIT/MISS và đường đi qua proxy.
- Actual version per hop.
- TCP retransmissions/RTT hoặc QUIC packet loss/RTT.
- Connection/stream flow-control stalls.
- QPACK blocked stream metrics.
- Số HTTP responses hoàn chỉnh, resets/timeouts.
- p50/p95/p99 latency của `/fast` dưới các mức concurrency.
- Retry attempts và duplicate business operations (phải bằng 0 khi test thiết kế đúng).

### 28.4. Diễn giải

Nếu h3 có p99 thấp hơn h2 **đặc biệt khi loss tăng**, và metrics h2 xác nhận TCP retransmission + cross-stream stalls, giả thuyết transport HOL được củng cố. Nhưng nếu h3 và h2 đều chậm khi DB pool chỉ có 1 connection, **tối ưu pool/query** mới là ưu tiên.

**Không dùng một lần đo làm căn cứ thay đổi kiến trúc production.** Phải tách warm/cold connections và đo trên nhiều điều kiện mạng.

## 29. Các lỗi tư duy thường gặp

- **“HOL đơn giản là request nào đó chậm.”** Sai. HOL cần một ràng buộc khiến phần tử sau phải chờ phần tử trước.
- **“HTTP/1.1 keep-alive chính là pipelining.”** Sai. Sequential reuse có thể chỉ gửi request B sau khi response A xong.
- **“H1 pipelining trả response theo thời điểm handler hoàn tất.”** Sai. Final responses phải theo request order trên cùng connection.
- **“H1 có hai TCP connections vẫn bị một FIFO chung bắt buộc.”** Sai. Mỗi connection độc lập về response ordering.
- **“HTTP/2 không thể trả response B trước A.”** Sai. HTTP/2 có stream IDs và multiplexing.
- **“HTTP/2 đã gỡ mọi HOL.”** Sai. TCP byte-order HOL và shared queues vẫn tồn tại.
- **“TCP packet loss nghĩa là HTTP/2 response sẽ sai thứ tự.”** Sai. TCP bảo đảm ordered bytes khi phục hồi, nhưng gây chờ.
- **“Mỗi HTTP/2 stream là một TCP connection.”** Sai. Nhiều streams có thể dùng chung một connection.
- **“H2 HEADERS có END_HEADERS thì body đã xong.”** Sai. END_STREAM mới đóng chiều stream.
- **“HTTP/3 dùng TCP nên cũng chờ cùng TCP byte stream.”** Sai. H3 dùng QUIC trên UDP.
- **“HTTP/3 không reliable vì UDP.”** Sai. QUIC cung cấp stream reliability/loss recovery.
- **“QUIC packet loss không ảnh hưởng bất kỳ stream khác.”** Sai. Shared congestion/flow control, packet có thể mang data nhiều streams.
- **“HTTP/3 không thể có HOL.”** Sai. QPACK dependency, application queue và các shared limits có thể gây chờ.
- **“QPACK blocked stream là HTTP 504.”** Sai. Một là header decode wait, một là HTTP response status khi gateway timeout.
- **“HPACK là gzip cho body.”** Sai. HPACK nén HTTP/2 header fields, gzip/br nén body.
- **“QPACK table là cache của ETag.”** Sai. QPACK table là metadata compression state.
- **“Dùng HTTP/3 khiến database query 800 ms biến thành 20 ms.”** Sai. Transport không sửa business logic.
- **“Tăng số connections vô hạn sẽ giảm latency.”** Sai. Có thể làm contention nặng hơn.
- **“DevTools ghi Stalled tức có TCP HOL.”** Không đủ bằng chứng. Có thể là client queue/pool/priority.
- **“Thấy h3 trong browser thì origin cũng dùng h3.”** Sai. CDN/gateway có thể dùng h2/h1 upstream.
- **“Chậm vì redirect là chậm vì transport HOL.”** Không nhất thiết. Redirect tạo request mới và dependency.
- **“Có Cache-Control max-age thì mọi response được share giữa users.”** Sai. Cacheability còn phụ thuộc policy/private/auth.
- **“ETag là stream ID.”** Sai. ETag là validator của representation.
- **“200 OK trong headers chứng minh response body đã đủ.”** Sai. Body có thể truncated/reset.
- **“TCP RST luôn trả status 500.”** Sai. Transport error có thể không có HTTP status.
- **“504 nghĩa là QUIC có lỗi.”** Sai. Gateway timeout có nhiều nguyên nhân.
- **“Java sendAsync với HTTP_1_1 chứng minh pipelining.”** Sai. Có thể dùng nhiều TCP connections.
- **“AllOf in theo thứ tự nào thì wire cũng hoàn tất theo thứ tự đó.”** Sai. Code in output không chứng minh wire ordering.
- **“HTTP/3 luôn nhanh hơn h2 ở mọi mạng.”** Sai. Cần benchmark theo network/workload/fallback.
- **“Một stream reset buộc hủy mọi stream khác.”** Không nhất thiết. Phạm vi reset/connection error khác nhau.
- **“Nếu không nhận POST response thì chắc chắn server chưa commit.”** Sai. Cần idempotency và đối soát.

## 30. Bài tập tự kiểm tra

**Tình huống A.** Client gửi `GET /slow` và đợi response hoàn chỉnh rồi mới gửi `GET /fast` trên cùng TCP connection. Đây là pipelining hay sequential reuse? Có thể kết luận server có HTTP-level HOL không?

**Tình huống B.** Hai GET được gửi liên tiếp trên **cùng HTTP/1.1 connection trước khi nhận response đầu**. Handler B xong trước A. Final response B có thể phát trước response A không?

**Tình huống C.** Hai HTTP/1.1 GET gửi trên **hai TCP connections**. Response B tới trước A. Có vi phạm quy tắc FIFO pipelining không?

**Tình huống D.** HTTP/2 dùng streams 1 và 3. Stream 3 nhận `200` và body hoàn chỉnh trước stream 1. Có vi phạm HTTP/2 không?

**Tình huống E.** Một HTTP/2 frame của stream 3 nằm trong TCP bytes sau một segment bị mất chứa data stream 1. Vì sao stream 3 có thể phải chờ dù HTTP/2 cho multiplexing?

**Tình huống F.** Server xử lý xong cả hai HTTP/2 requests, nhưng client chờ trong lúc retransmissions tăng mạnh. Có thể nghi transport HOL không? Cần thêm bằng chứng gì?

**Tình huống G.** HTTP/3 stream 0 mất STREAM bytes ở offset 1000, còn stream 4 có đủ bytes hợp lệ. Stream 4 có bắt buộc chờ stream 0 khôi phục không?

**Tình huống H.** Một QUIC packet chứa data của cả stream 0 và 4 bị mất. Có thể nói stream 4 hoàn toàn không ảnh hưởng không?

**Tình huống I.** HTTP/3 HEADERS của stream 4 tham chiếu QPACK dynamic entry chưa đến decoder. Đây là TCP HOL hay QPACK dependency blocking?

**Tình huống J.** H2 DATA không được gửi tiếp vì connection-level flow-control window đã cạn. Đây có phải TCP byte-order HOL do packet loss không?

**Tình huống K.** Browser dùng h3 đến CDN; CDN dùng h2 qua TCP đến gateway. Browser thấy một số responses chậm khi upstream có packet loss. Điều này có mâu thuẫn với ưu điểm QUIC không?

**Tình huống L.** Một Java app dùng `HttpClient.Version.HTTP_1_1` và `sendAsync` để gửi hai requests đồng thời. Có thể kết luận app dùng pipelining trên một connection không?

**Tình huống M.** Một HTTP/1.1 response A trả PDF 100 MB, response B trả JSON 30 bytes và pipeline B sau A. B có thể hoàn tất trước khi body A kết thúc trên cùng connection không?

**Tình huống N.** Client thấy response header `:status=200` rồi nhận một phần body trước khi stream bị reset. Request có thành công hoàn chỉnh không?

**Tình huống O.** Client gặp TCP RST trước final response. Đây có nhất thiết là HTTP status `500` hoặc `504` không?

**Tình huống P.** Một `GET /v1/products/42` được CDN cache HIT. Có bắt buộc request đi qua origin connection đang nghẽn không?

**Tình huống Q.** Origin trả `304 Not Modified` cho revalidation. Nó có JSON body không? Caching có thể giảm lượng truyền như thế nào?

**Tình huống R.** Client nhận `308 Location: /v2/items/42` rồi thực hiện GET URL mới. Bước gọi mới có phải do TCP retransmission không?

**Tình huống S.** Hai requests cùng URL nhưng `Accept-Language` là `vi` và `en`. Cần dùng field nào để shared cache chọn representation đúng?

**Tình huống T.** `/fast` handler chỉ mất 20 ms, nhưng chờ DB connection pool 800 ms trước khi handler thực hiện query. Đó là HOL ở tầng nào?

**Tình huống U.** Một HTTP/3 connection bị shared congestion nghiêm trọng; mọi streams đều chậm dù không có TCP byte stream chung. Đây có mâu thuẫn với QUIC không?

**Tình huống V.** Gateway trả HTTP `504` cho browser dùng h3. Vì sao chưa thể khẳng định QUIC có transport HOL?

**Tình huống W.** API POST tạo đơn commit thành công, nhưng client timeout trước khi nhận `201`. Retry ngay có nguy cơ gì?

**Tình huống X.** Một nhóm HTTP/2 responses có p99 tăng khi loss cao. HTTP/3 có thể giúp nhưng backend vẫn có pool 1 worker. Nên đo những gì để tách nguyên nhân?

**Tình huống Y.** Client gặp HTTP/3 `GOAWAY`. Có phải mọi request đã nhận status `503` không?

**Tình huống Z.** Một developer giải thích “HTTP/2 vẫn có HOL nên nó cũng phải trả responses theo đúng thứ tự request”. Câu nào đúng, câu nào sai?

### Gợi ý đáp án

1. **A:** Sequential reuse, không phải pipelining. Code chờ A trước khi gửi B; chưa chứng minh có HTTP pipeline FIFO HOL ở server.
2. **B:** Không. HTTP/1.1 pipelining yêu cầu final responses theo thứ tự requests trên cùng connection.
3. **C:** Không. Hai connections có thứ tự response riêng; không có ràng buộc FIFO toàn cục.
4. **D:** Không. HTTP/2 streams được ghép bằng stream IDs, có thể hoàn tất khác thứ tự.
5. **E:** TCP cung cấp ordered bytes; bytes phía sau lỗ hổng chưa được giao lên TLS/HTTP/2 để parse frames, nên nhiều streams có thể chờ.
6. **F:** Có thể; cần TCP sequence/retransmissions cùng timestamps, connection mapping, client/server spans và loại trừ flow-control/proxy buffering.
7. **G:** Không bắt buộc. QUIC reassembly theo từng stream, nên stream 4 có thể tiến triển khi có đủ dữ liệu riêng.
8. **H:** Không. Nếu packet mang data của cả hai streams bị mất, mỗi stream có thể thiếu bytes của chính nó; còn shared congestion nữa.
9. **I:** QPACK header-decompression dependency blocking, không phải TCP HOL.
10. **J:** Không. Đây là HTTP/2 flow-control stall; nguyên nhân có thể receiver không tiêu thụ/cấp window, không cần packet loss.
11. **K:** Không. HTTP/3 chỉ có ở browser → CDN; CDN → gateway vẫn là h2/TCP và có thể chịu TCP HOL.
12. **L:** Không. `sendAsync` thể hiện concurrency phía client; HTTP/1.1 stack có thể dùng nhiều sockets.
13. **M:** Không. Response A phải hoàn chỉnh theo framing trước khi final response B trên cùng pipelined connection được gửi.
14. **N:** Không. Có status chưa chứng minh body đủ; cần stream completion và integrity.
15. **O:** Không. TCP RST là transport error, có thể xảy ra trước bất kỳ HTTP status nào.
16. **P:** Không. CDN cache HIT có thể trả response mà không cần gửi request upstream tới origin.
17. **Q:** `304` không có response body; cache có thể dùng representation cũ sau revalidation, giảm bytes truyền.
18. **R:** Không. Redirect là HTTP semantics; client tạo request mới tới Location.
19. **S:** `Vary: Accept-Language` nếu nội dung khác theo ngôn ngữ.
20. **T:** Application/backend resource queueing, cụ thể DB connection pool wait.
21. **U:** Không. QUIC tránh TCP byte-order cross-stream HOL, nhưng streams chia sẻ congestion/connection flow limits.
22. **V:** `504` là HTTP response gateway timeout; cần upstream trace để xác định DB/queue/network/transport.
23. **W:** Có thể tạo đơn trùng; cần idempotency key/đối soát transaction và retry policy an toàn.
24. **X:** Đo h2 retransmissions, h3 loss/RTT, worker queue time, handler duration, DB pool, protocol thực tế per hop, client p95/p99 và cache state.
25. **Y:** Không. `GOAWAY` báo trạng thái drain, không tự tạo HTTP `503` cho tất cả requests.
26. **Z:** Đúng là HTTP/2 có thể chịu transport-level HOL do TCP; sai khi nói HTTP/2 bắt buộc giữ final response FIFO giữa các streams. Multiplexing cho phép response B hoàn tất trước A.

---

**Ghi nhớ:** **Head-of-line blocking không phải tên khác của “request chậm”**. Ở **HTTP/1.1 pipelining**, final response sau phải **chờ final response trước vì quy tắc FIFO của HTTP**, dù handler có thể hoàn tất sớm. **HTTP/2** dùng stream IDs/multiplexing để gỡ FIFO **giữa các HTTP streams**, nhưng chạy trên **một TCP byte stream có thứ tự**, nên packet loss có thể tạo **transport-level HOL** giữa nhiều streams. **HTTP/3/QUIC** tái dựng dữ liệu theo từng stream, giảm loại HOL do thiếu bytes của stream khác, nhưng không xóa **QPACK header blocking, shared congestion/flow control, connection/pool queueing hoặc backend dependencies**. Khi điều tra, hãy xác minh **request có được gửi sớm không, connection/protocol nào, response nào đã hoàn chỉnh, bytes nào đang chờ ở tầng nào, và trạng thái nghiệp vụ có thể đã commit chưa** trước khi đổi HTTP version, tăng concurrency hoặc retry.
