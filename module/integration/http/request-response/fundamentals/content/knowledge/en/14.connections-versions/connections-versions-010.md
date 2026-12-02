# Điều khiển luồng và giới hạn số luồng đồng thời

Một ứng dụng đang tải báo cáo 80 MB, đồng thời cần trả kết quả `GET /v1/notifications/count` chỉ vài chục byte. Hai request có thể đi trên **hai HTTP/2 streams cùng một TCP connection**, hoặc **hai HTTP/3 request streams cùng một QUIC connection**. Nhưng nếu phía nhận xử lý body chậm, cửa sổ điều khiển luồng cạn, hoặc số stream đang hoạt động đã đạt giới hạn, request nhỏ vẫn có thể phải chờ. **Multiplexing không đồng nghĩa với vô hạn stream, bộ nhớ hay băng thông.**

Trong chủ đề này cần phân biệt **hai câu hỏi độc lập**:

1. **Concurrency / stream limit:** *Được phép mở hoặc duy trì bao nhiêu streams cùng lúc?* Một request mới có được cấp stream không?
2. **Flow control:** *Một stream đang tồn tại còn được phép gửi thêm bao nhiêu byte trước khi bên nhận cấp thêm hạn mức?* Có thể mở stream nhưng vẫn chưa gửi tiếp body.

Bên cạnh đó còn **congestion control**, giới hạn kết nối của client/gateway, số worker ở server, DB connection pool, HTTP cache và timeout. Những cơ chế này có thể khiến một request chậm, nhưng **không phải cùng một giới hạn**.

Bài thuộc chương **Kết nối và phiên bản**, module **HTTP request–response fundamentals**. Ta sẽ liên hệ flow control với URL, method, HTTP status, headers, body, cache, redirect, content negotiation và các lỗi truyền tải để chẩn đoán đúng khi một request–response không tiến triển.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **stream**, **connection**, **request**, **response**, **user session** và **in-flight data**.
2. Giải thích **receiver-driven flow control**, **backpressure** và cơ chế cấp thêm hạn mức.
3. Đọc cơ chế của HTTP/2: **per-stream window**, **connection window**, `WINDOW_UPDATE`, `SETTINGS_INITIAL_WINDOW_SIZE`.
4. Giải thích `SETTINGS_MAX_CONCURRENT_STREAMS` khác window bytes như thế nào.
5. Phân biệt HTTP/2 flow control chỉ áp lên **DATA frames**, không phải mọi loại frame.
6. Giải thích QUIC/HTTP/3 dùng `MAX_STREAM_DATA`, `MAX_DATA`, `MAX_STREAMS` và transport parameters ban đầu.
7. Biết rằng **QUIC MAX_STREAMS giới hạn số streams được khởi tạo theo hạn mức lũy tiến**, không phải một “counter số stream active” giống hệt HTTP/2.
8. Phân biệt **flow-control blocking**, **stream-limit blocking**, **congestion**, **TCP HOL**, **QPACK blocking** và **backend queueing**.
9. Viết Java 17 client dùng HTTP/2 ưu tiên, tiêu thụ body streaming và **bounded application concurrency**.
10. Chẩn đoán timeout, stream reset, `429`/`503`/`504`, proxy conversion và retry an toàn theo HTTP semantics.

## 2. Bản đồ các tầng giới hạn

```mermaid
flowchart TB
    A["Ứng dụng tạo nhiều HTTP requests"] --> B["Client concurrency policy\nSemaphore / task queue"]
    B --> C["HTTP connection pool\nConnection reuse / queue"]
    C --> D["HTTP/2 stream concurrency\nSETTINGS_MAX_CONCURRENT_STREAMS"]
    C --> E["HTTP/3 QUIC stream credits\nMAX_STREAMS"]
    D --> F["HTTP/2 DATA flow control\nStream window + connection window"]
    E --> G["QUIC STREAM flow control\nMAX_STREAM_DATA + MAX_DATA"]
    F --> H["TCP receive window / congestion control"]
    G --> I["QUIC congestion control / path"]
    H --> J["Gateway + origin + DB"]
    I --> J
```

Sơ đồ là **mô hình nguyên nhân**, không phải một stack trong đó HTTP/2 và HTTP/3 chạy đồng thời trên cùng connection.

| Cơ chế | Câu hỏi được trả lời | Đơn vị/công cụ thường gặp |
| --- | --- | --- |
| **Stream concurrency limit** | Có được mở thêm stream mới không? | Số streams, `SETTINGS_MAX_CONCURRENT_STREAMS` (h2); stream credits/`MAX_STREAMS` (QUIC) |
| **Flow control** | Sender còn được gửi bao nhiêu **bytes**? | Windows/offsets, `WINDOW_UPDATE`, `MAX_DATA`, `MAX_STREAM_DATA` |
| **Congestion control** | Đường mạng chịu được bao nhiêu bytes đang bay? | RTT, ACK, loss, congestion window |
| **TCP receive window** | TCP receiver còn nhận được bao nhiêu byte? | TCP advertised window |
| **HTTP connection pool** | Client/gateway còn connection phù hợp không? | Pool max/active/idle/waiters |
| **Thread/DB pool** | Backend có tài nguyên thực thi không? | Worker slots, DB connections, queue wait |
| **Rate limiting** | Chính sách cho phép bao nhiêu requests theo thời gian? | Quota/rate, HTTP `429` nếu có response |
| **Business dependency** | Request B có phải đợi kết quả A không? | Transaction, lock, điều kiện nghiệp vụ |

**Một stream có thể đã mở thành công nhưng bị chặn gửi DATA.** Ngược lại, **connection window còn dư nhưng client vẫn không được mở stream mới** khi đạt stream/concurrency limit.

## 3. Request, stream và connection không phải cùng một thứ

Một HTTP request là một thông điệp có method, target URI, headers và có thể có body; response có status, metadata và có thể có body.

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
Accept: application/json

```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, max-age=30

{"id":42}
```

Trong HTTP/1.1, không có HTTP/2 stream ID hoặc QUIC stream IDs. Client có thể **tái sử dụng TCP connection tuần tự** hay dùng nhiều connections. HTTP/1.1 pipelining cho phép nhiều requests outstanding trên một connection nhưng yêu cầu final responses theo thứ tự request.

Trong HTTP/2, một HTTP request–response thông thường được map lên một **HTTP/2 stream** có ID. Trong HTTP/3, request–response thông thường được map lên một **client-initiated bidirectional QUIC stream**.

### 3.1. Hai request trên cùng một HTTP/2 connection

```mermaid
sequenceDiagram
    participant C as HTTP/2 Client
    participant S as HTTP/2 Server

    Note over C,S: Một TCP/TLS connection
    C->>S: Stream 1 HEADERS GET /v1/reports/7
    C->>S: Stream 3 HEADERS GET /v1/notifications/count
    S-->>C: Stream 3 HEADERS :status=200
    S-->>C: Stream 3 DATA + END_STREAM
    S-->>C: Stream 1 HEADERS :status=200
    S-->>C: Stream 1 DATA part A
    S-->>C: Stream 1 DATA part B + END_STREAM
```

HTTP/2 cho phép response stream 3 hoàn tất trước stream 1. Nhưng nếu **connection-level flow-control window** hết hạn mức, server có thể tạm thời **không gửi được DATA** cho bất kỳ stream nào trên connection, dù đã tạo headers hợp lệ.

### 3.2. Một stream không phải một user session

- TCP connection hoặc QUIC connection nhận diện một **đường vận chuyển**, không phải user.
- Stream ID nhận diện một **giao dịch logic trên connection**, không phải orderId hay sessionId.
- Cookie, bearer token, authentication và authorization được xử lý theo **từng HTTP request**.
- CDN/gateway có thể chuyển request sang connection/stream ID khác ở upstream.
- Không suy rằng hai streams cùng connection phải có cùng `Authorization` hoặc quyền truy cập.

## 4. Flow control là gì?

**Flow control** là cơ chế phía nhận quy định sender có thể truyền thêm bao nhiêu dữ liệu để tránh vượt quá khả năng **tiếp nhận/buffer/tiêu thụ** của receiver.

Hãy nghĩ đến một hệ thống có:

- Sender có dữ liệu muốn gửi.
- Receiver chỉ có bộ đệm giới hạn.
- Receiver thông báo một **hạn mức nhận**.
- Sender theo dõi số bytes đã gửi so với hạn mức.
- Receiver **cấp thêm hạn mức** khi có cơ sở để nhận tiếp.

```mermaid
sequenceDiagram
    participant S as Sender
    participant R as Receiver

    Note over S,R: Receiver cấp window 64 KiB
    S->>R: Gửi DATA/STREAM bytes trong window
    Note over S: Hạn mức còn 0 → ngừng gửi thêm dữ liệu chịu flow control
    Note over R: Ứng dụng đọc/tiêu thụ bytes, giải phóng capacity
    R-->>S: Cấp thêm flow-control credit
    S->>R: Tiếp tục gửi DATA/STREAM bytes
```

### 4.1. Flow control không phải rate limiting

| Flow control | Rate limiting |
| --- | --- |
| Bảo vệ receiver khỏi bị ngập **bytes in flight/buffered** | Giới hạn **tần suất/khối lượng requests** theo policy |
| Thường theo stream và connection | Thường theo user, API key, IP, tenant, route |
| Receiver cập nhật hạn mức động | Policy có thể theo giây/phút/cửa sổ |
| Stall chưa cần HTTP response status | Có thể trả HTTP `429 Too Many Requests` |
| Không tự nói request được phép theo nghiệp vụ | Không thay transport flow control |

Ví dụ rate limit “100 requests/phút” không hề nói rằng sender còn được gửi bao nhiêu byte DATA của một response 80 MB.

### 4.2. Flow control không phải congestion control

**Flow control** trả lời “receiver có chỗ nhận không?”. **Congestion control** trả lời “đường mạng có chịu nổi tốc độ gửi không?”.

Receiver có thể đọc dữ liệu cực nhanh nên flow-control window rộng, nhưng mạng packet loss nhiều khiến congestion control giảm tốc. Ngược lại, đường mạng rất khỏe nhưng client không đọc response body, khiến flow-control window cạn.

### 4.3. Backpressure là hành vi xuyên các lớp

**Backpressure** là cơ chế để bên tiêu thụ chậm báo/ngăn bên sản xuất phát dữ liệu quá nhanh. Flow control ở protocol có thể là một phần của chuỗi backpressure:

```mermaid
flowchart LR
    A["Database / file producer"] --> B["Server response writer"]
    B --> C["HTTP flow control"]
    C --> D["Network transport"]
    D --> E["Client buffer / stream reader"]
    E --> F["JSON parser / consumer"]
    F -->|"Đọc chậm"| E
    E -->|"Credit tăng chậm"| C
    C -->|"Không cho gửi thêm DATA"| B
    B -->|"Cần tạm dừng producer"| A
```

Nếu ứng dụng server cứ đọc toàn bộ file 2 GB vào RAM dù HTTP stack đã bị backpressure, protocol flow control **không đủ** để bảo vệ memory ở tầng ứng dụng.

## 5. HTTP/2 có hai cửa sổ flow control

HTTP/2 dùng binary framing trên một TCP connection. **DATA frames** chịu hai hạn mức đồng thời:

1. **Stream-level flow-control window:** lượng DATA payload tối đa sender được phép gửi tiếp cho stream đó.
2. **Connection-level flow-control window:** tổng lượng DATA payload tối đa sender được phép gửi tiếp trên **mọi streams của connection**.

```mermaid
flowchart TD
    C["HTTP/2 connection A\nConnection window"] --> S1["Stream 1 window\nGET /large"]
    C --> S3["Stream 3 window\nGET /fast"]
    C --> S5["Stream 5 window\nGET /events"]
    S1 --> D1["DATA của /large"]
    S3 --> D3["DATA của /fast"]
    S5 --> D5["DATA của /events"]
```

Sender chỉ có thể gửi DATA cho stream 3 nếu **cả stream-3 window và connection window còn đủ credit** cho DATA payload định gửi.

### 5.1. Giá trị ban đầu

Trong HTTP/2, cửa sổ flow control khởi tạo mặc định:

- **65.535 octets** cho mỗi stream.
- **65.535 octets** cho connection.

Kích thước **stream window ban đầu** có thể được thay đổi qua `SETTINGS_INITIAL_WINDOW_SIZE`; kích thước connection window được tăng bằng `WINDOW_UPDATE` ở **stream 0**. Không suy rằng chỉnh stream initial window cũng tự tăng connection window.

**Đây là hạn mức dữ liệu đang được phép gửi chưa được cấp thêm credit, không phải giới hạn tổng body tối đa.** Response 80 MB vẫn có thể được gửi qua nhiều chu kỳ update.

### 5.2. Một phép tính minh họa

Giả sử sender có ba HTTP/2 streams muốn gửi DATA. Tại thời điểm quan sát:

```text
Connection window:  65.535 bytes
Stream 1 window:    65.535 bytes
Stream 3 window:    65.535 bytes
Stream 5 window:    65.535 bytes

Sender phát DATA stream 1: 40.000 bytes

Còn:
  Connection window: 25.535 bytes
  Stream 1 window:   25.535 bytes
  Stream 3 window:   65.535 bytes
  Stream 5 window:   65.535 bytes
```

Sau đó stream 3 muốn gửi 30.000 bytes. Tuy stream 3 còn 65.535 bytes credit, **connection chỉ còn 25.535 bytes**. Sender không được phát DATA 30.000 bytes trong một lần theo cửa sổ hiện tại; phải chia/gửi phần được phép và **chờ connection WINDOW_UPDATE** cho phần tiếp.

Nếu stream 1 được tăng thêm 50.000 bytes credit **chỉ ở cấp stream 1**, nhưng connection window vẫn cạn, việc gửi DATA cho stream 1 và 3 vẫn chịu connection limit.

### 5.3. Bảng kết quả theo loại window

| Trạng thái | Stream 1 | Connection | Có thể gửi DATA stream 1? |
| --- | ---: | ---: | --- |
| Còn credit cả hai | 20 KB | 30 KB | Có, tối đa phần phù hợp frame/window |
| Hết stream credit | 0 | 30 KB | **Không** |
| Hết connection credit | 20 KB | 0 | **Không** |
| Cả hai bằng 0 | 0 | 0 | **Không** |
| Chỉ stream 1 được UPDATE | Tăng | Vẫn 0 | **Chưa** |
| Connection được UPDATE, stream 1 vẫn 0 | 0 | Tăng | **Chưa** |

Bảng nói về **DATA payload chịu flow control**, không có nghĩa ứng dụng không thể xử lý control frames, nhận HEADERS hoặc cập nhật protocol state.

## 6. HTTP/2 WINDOW_UPDATE: cấp thêm byte credit

**`WINDOW_UPDATE`** là HTTP/2 control frame dùng để tăng flow-control window mà phía gửi được phép sử dụng.

- `WINDOW_UPDATE` với **stream ID cụ thể** cập nhật cửa sổ của stream ấy.
- `WINDOW_UPDATE` với **stream ID = 0** cập nhật cửa sổ **connection**.
- Window increment phải hợp lệ, không được là 0 và không được làm window vượt giới hạn giao thức.
- Receiver phải quản lý memory và tiến độ xử lý để tránh cấp thêm credit bừa bãi.
- Đây là **frame điều khiển**, không phải một HTTP response `200`.

### 6.1. Một response 100 KiB

Giả sử response DATA dài 102.400 bytes; server ban đầu có 65.535 bytes stream credit và connection credit:

```mermaid
sequenceDiagram
    participant S as HTTP/2 Server
    participant C as HTTP/2 Client

    S-->>C: HEADERS stream 1: :status=200
    S-->>C: DATA stream 1 tổng 65.535 bytes (chia nhiều frames)
    Note over S: Stream + connection credit ban đầu cạn
    Note over C: Client đọc/tiêu thụ body
    C->>S: WINDOW_UPDATE stream 1: +36.865
    C->>S: WINDOW_UPDATE stream 0: +36.865
    S-->>C: DATA stream 1: 36.865 bytes còn lại + END_STREAM
```

Các con số được chọn để **tổng DATA là 102.400 bytes**; framing thực cần chia DATA thành frames không vượt `SETTINGS_MAX_FRAME_SIZE` và tôn trọng đồng thời cả hai cửa sổ. Trong triển khai thật, receiver **không bắt buộc chờ cạn cửa sổ** mới gửi updates và có thể cập nhật với các increments/nhịp khác.

### 6.2. HEADERS không chịu HTTP/2 DATA flow control

Điểm hay bị bỏ sót: trong HTTP/2, **flow control áp dụng DATA frames**, không phải HEADERS, CONTINUATION, SETTINGS, PING, RST_STREAM, GOAWAY hay WINDOW_UPDATE.

Điều đó **không** có nghĩa headers có thể lớn vô hạn hoặc các control frames có thể spam không giới hạn. Chúng vẫn bị:

- Quy tắc framing/stream state.
- Header-list size, HPACK decoder limits.
- Memory/CPU và chính sách chống lạm dụng.
- TCP congestion/network capacity.
- Các giới hạn control/frame khác của giao thức/implementation.

### 6.3. Padding trong DATA cũng được tính

HTTP/2 flow-control accounting tính **toàn bộ DATA frame payload**, gồm các bytes padding và độ dài padding khi được dùng, chứ không chỉ phần application body. Vì vậy quan sát body có 10.000 bytes nhưng cửa sổ giảm nhiều hơn không nhất thiết là bug.

### 6.4. Mỗi chiều truyền có window riêng

HTTP/2 stream là **hai chiều**:

- Client gửi DATA của request body lớn → phải tôn trọng **server receive windows**.
- Server gửi DATA của response body lớn → phải tôn trọng **client receive windows**.
- Trong một connection, mỗi bên đóng vai sender/receiver tùy chiều.
- **Request upload** và **response download** có thể bị flow-control stall khác nhau.

Không dùng số liệu window ở chiều server→client để khẳng định vấn đề upload client→server.

## 7. HTTP/2 SETTINGS_INITIAL_WINDOW_SIZE khác WINDOW_UPDATE

`SETTINGS_INITIAL_WINDOW_SIZE` cho peer biết **giá trị cửa sổ ban đầu áp cho streams**. Nó ảnh hưởng tới các stream hiện có theo cơ chế điều chỉnh của giao thức cũng như các streams tiếp theo.

```text
Ban đầu mỗi stream receive window:
  65.535

Server thông báo SETTINGS_INITIAL_WINDOW_SIZE = 131.072

Peer điều chỉnh stream windows theo chênh lệch phù hợp.
Connection window không tự đổi chỉ vì setting này.
```

Có một chi tiết nâng cao: khi setting bị giảm, cửa sổ stream sau điều chỉnh có thể **tạm thời âm**. Sender **không được gửi DATA mới** làm vượt hạn mức; đợi WINDOW_UPDATE/diễn tiến window hợp lệ để gửi tiếp. Đừng coi giá trị âm sau thay đổi SETTINGS luôn là parser bug.

### 7.1. Các settings/frames liên quan nhưng khác mục đích

| Tên | Là gì? | Ảnh hưởng |
| --- | --- | --- |
| `SETTINGS_INITIAL_WINDOW_SIZE` | HTTP/2 SETTINGS parameter | Stream flow-control initial window |
| `WINDOW_UPDATE` | HTTP/2 frame | Tăng một stream hoặc connection window |
| `SETTINGS_MAX_CONCURRENT_STREAMS` | HTTP/2 SETTINGS parameter | Giới hạn streams đồng thời do peer mở |
| `SETTINGS_MAX_FRAME_SIZE` | HTTP/2 SETTINGS parameter | Kích thước **payload mỗi frame** peer chấp nhận |
| `SETTINGS_MAX_HEADER_LIST_SIZE` | HTTP/2 SETTINGS parameter | Kích thước header field section được gợi ý/giới hạn theo ngữ cảnh |
| `SETTINGS_HEADER_TABLE_SIZE` | HTTP/2 SETTINGS parameter | Kích thước HPACK dynamic table encoder dùng theo quy tắc |
| TCP receive window | TCP | Luồng bytes ở transport layer |
| TCP congestion window | TCP | In-flight data phù hợp congestion state |

**Giới hạn một DATA frame mặc định là 16.384 bytes payload**; nó khác với initial flow-control window 65.535 bytes. Một stream có thể gửi **nhiều DATA frames** trước khi cần thêm credit.

### 7.2. Không nhầm giới hạn frame với body

`SETTINGS_MAX_FRAME_SIZE = 16.384` **không có nghĩa response body chỉ được 16 KB**. Tương tự `INITIAL_WINDOW_SIZE = 65.535` không có nghĩa body tối đa 64 KiB. Với streaming và credit updates, body có thể lớn hơn rất nhiều.

## 8. HTTP/2 SETTINGS_MAX_CONCURRENT_STREAMS: giới hạn số luồng hoạt động

`SETTINGS_MAX_CONCURRENT_STREAMS` giới hạn **số streams đồng thời do peer khởi tạo** mà endpoint sẵn sàng hỗ trợ trên một connection.

Đây là **số lượng streams**, không phải bytes, không phải requests/giây, không phải số HTTP connections và không phải tổng stream IDs từng xuất hiện.

### 8.1. Ví dụ giới hạn 2 streams

```mermaid
sequenceDiagram
    participant C as HTTP/2 Client
    participant S as HTTP/2 Server

    S-->>C: SETTINGS_MAX_CONCURRENT_STREAMS = 2
    C->>S: Stream 1 GET /large (đang open)
    C->>S: Stream 3 GET /slow (đang open)
    Note over C: Có request thứ ba nhưng đã đủ 2 streams concurrent
    Note over C: Queue request thứ ba ở client theo policy
    S-->>C: Stream 3 response + END_STREAM
    C->>S: Stream 5 GET /fast (được mở khi có slot)
    S-->>C: Stream 5 response + END_STREAM
```

Sơ đồ minh họa **client tuân thủ giới hạn quảng bá**. Một HTTP stack không nên cố mở thêm stream vượt hạn mức rồi coi phản ứng từ server là lỗi business.

### 8.2. Giới hạn “concurrent” khác giới hạn “cả đời connection”

Giả sử `MAX_CONCURRENT_STREAMS=2`, connection vẫn có thể phục vụ **hàng nghìn HTTP requests theo thời gian**, miễn thời điểm nào số streams active thuộc phạm vi đếm không vượt giới hạn.

```text
Lượt 1: streams 1, 3 active
Stream 1 closed

Lượt 2: streams 3, 5 active
Stream 3 closed

Lượt 3: streams 5, 7 active
...
```

Stream IDs **không tái sử dụng** trên cùng connection, nhưng việc một stream đóng giải phóng chỗ trong **concurrency budget**.

### 8.3. Giới hạn được công bố và giới hạn nội bộ

HTTP/2 initial state không hàm ý một số lượng concurrent streams cố định bắt buộc như “mọi server mặc định là 100”. Khi SETTINGS chưa cung cấp giá trị, giao thức không đặt một con số mặc định chung cho `MAX_CONCURRENT_STREAMS`; implementation vẫn có thể có policy/resource limits.

Thực tế server, proxy và HTTP client thường đặt ngưỡng riêng để chống quá tải. Hãy **quan sát SETTINGS thực nhận, queue metrics và cấu hình runtime**, không áp một con số từ ví dụ cho mọi hệ thống.

### 8.4. Giảm setting khi đang có streams

Peer có thể thay đổi SETTINGS trong đời connection theo quy tắc. Giới hạn mới ảnh hưởng việc **mở thêm streams** và chính sách xử lý, nhưng không có nghĩa phải tự động cắt tất cả streams đã được tạo hợp lệ chỉ vì cấu hình bị giảm.

Không tự kết luận mọi stream đang có là vi phạm chỉ dựa trên một log “limit vừa giảm”.

### 8.5. Concurrency limit khác rate limit

| Quan sát | Concurrency limit | Rate limit |
| --- | --- | --- |
| 100 requests đã hoàn tất trong một phút | Có thể bình thường dù limit active = 2 | Có thể vượt quota 50/phút |
| Hai streams còn open lâu | Đã chiếm 2 concurrency slots | Không nhất thiết vượt requests/phút |
| Request thứ ba đợi trong client queue | Có thể do max concurrent streams | Cũng có thể client policy |
| HTTP `429` | Không tự sinh từ SETTINGS | Có thể do rate limit ở application/gateway |

`SETTINGS_MAX_CONCURRENT_STREAMS=2` **không đồng nghĩa** server chỉ cho 2 requests mỗi giây.

## 9. Stream states và cách một stream giữ slot

HTTP/2 stream có các states như `idle`, `open`, `half-closed (local)`, `half-closed (remote)` và `closed`; một số reserved states phục vụ push theo cơ chế cũ.

```mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> Open: HEADERS
    Open --> HalfClosedLocal: Local END_STREAM
    Open --> HalfClosedRemote: Remote END_STREAM
    HalfClosedLocal --> Closed: Remote END_STREAM
    HalfClosedRemote --> Closed: Local END_STREAM
    Open --> Closed: RST_STREAM / lỗi phù hợp
    Closed --> [*]
```

Sơ đồ **giản lược** không thể hiện mọi trường hợp server push hoặc trạng thái reset/trailers, nhưng đủ giúp nhận ra:

- Client có thể gửi `GET` không body với `END_STREAM` ở HEADERS → **chiều request đã kết thúc**, stream vẫn có thể đang chờ response.
- Server có thể gửi response HEADERS trước khi hoàn tất body → **stream chưa đóng**.
- Một stream có thể vẫn chiếm concurrency slot khi một chiều đã half-closed.
- Một response streaming vô hạn như SSE có thể giữ stream active rất lâu.
- Client bỏ đọc body hoặc không hủy stream đúng cách có thể làm giảm capacity cho requests khác.

### 9.1. Cần tiêu thụ hoặc hủy response body

Với HTTP client, chỉ đọc `statusCode()` mà không xử lý body có thể làm:

- Buffer/body tồn đọng.
- Flow-control window không được cấp thêm như mong đợi.
- Stream vẫn active.
- Connection pool trở nên kém hiệu quả.
- Request khác chờ slot hoặc tiến độ data.

Chính xác mỗi library xử lý cancel/close thế nào tùy implementation; nguyên tắc là **sử dụng body handler phù hợp, đóng/hủy khi không cần và áp deadline rõ ràng**.

## 10. Một tình huống kết hợp: slot còn nhưng window hết

Giả sử HTTP/2 server quảng bá:

```text
SETTINGS_MAX_CONCURRENT_STREAMS = 10
SETTINGS_INITIAL_WINDOW_SIZE    = 65535
```

Hiện client chỉ có 2 streams active; rõ ràng **chưa chạm giới hạn 10**. Nhưng response stream 1 đang tải file lớn, sử dụng gần hết connection-level DATA window. Nếu client chưa cấp thêm `WINDOW_UPDATE stream 0`, server có thể **chưa gửi tiếp DATA stream 3**, dù stream 3 mở hợp lệ và body chỉ 1 KB.

```mermaid
flowchart TD
    A["Active streams = 2 < concurrency limit 10"] --> B["Stream 3 đã được mở hợp lệ"]
    B --> C{"Connection DATA window còn credit?"}
    C -->|"Không"| D["Body stream 3 đợi WINDOW_UPDATE ở stream 0"]
    C -->|"Có"| E{"Stream 3 window còn credit?"}
    E -->|"Không"| F["Đợi WINDOW_UPDATE stream 3"]
    E -->|"Có"| G["Có thể gửi DATA trong giới hạn frame/window"]
```

**Không tăng MAX_CONCURRENT_STREAMS từ 10 lên 100 để sửa stall do connection window cạn.** Ngược lại, tăng window từ 64 KiB lên 1 MiB **không giải phóng slot** khi tất cả streams đang open và server không cho mở mới.

## 11. Ngược lại: window còn nhiều nhưng không có slot

Giả sử:

```text
SETTINGS_MAX_CONCURRENT_STREAMS = 2
Connection window còn          = 2 MiB
Stream windows còn             = 1 MiB/stream

Active streams:
  1. GET /events (SSE lâu dài)
  3. GET /large-download (download lâu dài)

Client muốn mở:
  5. GET /notifications/count
```

Request 5 có thể **đợi được cấp stream slot**, mặc dù rất nhiều flow-control credit còn sẵn. Điều cần xử lý là concurrency policy, stream lifetime hoặc bổ sung connection theo chính sách client/server, **không phải WINDOW_UPDATE**.

### 11.1. SSE, download và long-lived streams

Một số endpoints tạo **long-lived responses**:

- Server-Sent Events (SSE), `text/event-stream`.
- Download file lớn.
- Streaming JSON/log.
- Reverse proxy streaming response theo upstream.
- HTTP/2 CONNECT tunnel trong trường hợp được hỗ trợ.

Mỗi stream sống lâu có thể giữ một slot, và việc tiêu thụ body chậm có thể thêm flow-control stall. Cần thiết kế capacity cho **mix of short-lived và long-lived requests**, không chỉ tổng requests/giây.

### 11.2. Một request chờ slot chưa chắc đã ra network

Nếu client queue request mới trước khi mở stream, server có thể **chưa nhận HEADERS của request đó**. Không tìm mã `429` hay handler log trên origin cho một request chưa được gửi.

## 12. HTTP/2 và TCP: hai tầng nhận dữ liệu khác nhau

HTTP/2 flow-control windows hoạt động **trên TCP**, nhưng TCP cũng có flow/congestion controls riêng.

```mermaid
flowchart TB
    A["Server app có JSON body để gửi"] --> B["HTTP/2 stream DATA window"]
    B --> C["HTTP/2 connection DATA window"]
    C --> D["TLS/TCP send buffers"]
    D --> E["TCP receive window"]
    E --> F["TCP congestion control / network"]
    F --> G["Client HTTP/2 decoder + body reader"]
```

Đây là **sơ đồ ý tưởng** chứ không phải thứ tự code path chính xác ở mọi stack; flow/congestion controls cùng ràng buộc lượng dữ liệu được phát.

### 12.1. TCP receive window

TCP receive window nói về buffer bytes mà TCP receiver có thể chấp nhận. Nó **không đọc HTTP stream IDs**, không biết đâu là JSON của `/reports` hay `/notifications`.

HTTP/2 connection window lại là hạn mức nhận **DATA payload** ở tầng HTTP/2. Hai giá trị không buộc bằng nhau và được cập nhật theo cơ chế khác nhau.

### 12.2. TCP congestion control

TCP congestion control giới hạn in-flight traffic tùy ACK, RTT, loss và thuật toán. Nó bảo vệ đường mạng; không được “sửa” bằng cách tăng `SETTINGS_INITIAL_WINDOW_SIZE` nếu packet loss/congestion mới là nút thắt.

### 12.3. TCP head-of-line blocking

Nếu một TCP segment bị mất, các bytes phía sau có thể phải chờ lỗ hổng được khôi phục trước khi TCP giao dữ liệu liên tục cho HTTP/2/TLS stack. Nhiều HTTP/2 streams chia sẻ một ordered TCP byte stream nên có thể cùng bị chậm.

```mermaid
sequenceDiagram
    participant S as H2 sender
    participant N as TCP network
    participant R as H2 receiver

    S->>N: TCP segment có DATA stream 1
    Note over N: Segment bị mất
    S->>N: Segment sau chứa DATA stream 3
    N-->>R: Bytes tới nhưng TCP còn lỗ hổng trước đó
    Note over R: H2 parser có thể chưa nhận bytes phía sau
    S->>N: Retransmission bytes bị thiếu
    N-->>R: Khôi phục chuỗi TCP bytes
    Note over R: Stream 1 và stream 3 có thể tiến triển tiếp
```

**Đó là transport HOL, không phải HTTP/2 `WINDOW_UPDATE` hết credit.** Hai hiện tượng có thể đồng thời tồn tại; phải xem TCP retransmission và HTTP flow-control counters.

## 13. HTTP/3: flow control chuyển xuống QUIC

HTTP/3 đặt HTTP HEADERS/DATA frames trong **QUIC streams**. QUIC vận chuyển dữ liệu tin cậy qua UDP, có **flow control per stream và per connection** ở tầng QUIC.

Các frame/giá trị quan trọng:

- **`MAX_STREAM_DATA`:** peer cấp thêm giới hạn offset dữ liệu có thể gửi trên một stream.
- **`MAX_DATA`:** peer cấp thêm giới hạn tổng dữ liệu STREAM được gửi trên toàn connection theo quy tắc accounting.
- **`MAX_STREAMS`:** peer tăng giới hạn số streams được khởi tạo, tách cho bidirectional/unidirectional.
- **`STREAM_DATA_BLOCKED`, `DATA_BLOCKED`:** thông báo sender đang bị flow control chặn theo tình huống thích hợp.
- **`STREAMS_BLOCKED`:** thông báo sender chưa mở được thêm streams do stream-count limit.
- **Transport parameters ban đầu:** xác định giới hạn gửi dữ liệu/streams trước khi có cập nhật.

**HTTP/3 không sử dụng `WINDOW_UPDATE` của HTTP/2.** QUIC có các frames điều khiển transport của riêng mình.

### 13.1. QUIC bytes khác HTTP/2 DATA bytes

Trong HTTP/2, flow control đếm payload của **DATA frames**, không đếm HEADERS frames. Trong HTTP/3, QUIC flow control áp dụng **STREAM data bytes**, tức dòng bytes trên QUIC streams chứa cả:

- HTTP/3 `HEADERS` frame bytes (header field section QPACK).
- HTTP/3 `DATA` frame bytes và body.
- HTTP/3 control-stream bytes.
- QPACK encoder/decoder-stream bytes.

Các loại thông tin này có thể được vận chuyển bằng QUIC STREAM frames trên những streams khác nhau. **Không thể nói “HTTP/3 chỉ flow-control DATA body như HTTP/2”**. Quy tắc accounting của QUIC làm việc với **stream offsets và tổng bytes**, không phải chỉ một loại HTTP frame.

### 13.2. Một mô hình hai cửa sổ QUIC

```mermaid
flowchart TD
    C["QUIC connection A\nMAX_DATA (tổng stream bytes)"] --> S0["Bidi stream 0\nMAX_STREAM_DATA"]
    C --> S4["Bidi stream 4\nMAX_STREAM_DATA"]
    C --> Q["Unidirectional streams\nHTTP/3 control + QPACK"]
    S0 --> A["HEADERS/DATA /large"]
    S4 --> B["HEADERS/DATA /fast"]
    Q --> D["SETTINGS và QPACK instructions"]
```

Một connection-level limit được chia sẻ bởi nhiều streams, kể cả những uni streams quan trọng cho protocol. Thiếu tài nguyên/credit có thể ảnh hưởng **control/QPACK tiến triển** tùy tình huống và scheduling.

### 13.3. QUIC flow control dùng giới hạn offset, không phải “cửa sổ âm”

Trong QUIC, `MAX_STREAM_DATA` quy định một **maximum allowed stream offset** mà sender không được vượt. Receiver tăng giá trị được phép khi có capacity; không nên suy mô hình QUIC có các số window âm do `SETTINGS_INITIAL_WINDOW_SIZE` như HTTP/2.

Tương tự, `MAX_DATA` là connection-wide limit theo cơ chế tổng các stream offsets/bytes; dữ liệu được retransmit **không tự tiêu thụ thêm toàn bộ hạn mức như dữ liệu mới** nếu đó là cùng các offsets đã được accounting.

### 13.4. Đếm chiều truyền

Một QUIC bidirectional stream có dữ liệu theo **hai hướng**:

- Client gửi request headers/body → tôn trọng **server-advertised** limits theo chiều client→server.
- Server gửi response headers/body → tôn trọng **client-advertised** limits theo chiều server→client.
- Các mức `initial_max_stream_data_bidi_local`/`initial_max_stream_data_bidi_remote`/`initial_max_stream_data_uni` liên quan quyền gửi trên từng loại stream theo phía khởi tạo và loại stream.
- Đừng dùng server response limit để suy client request upload limit.

## 14. HTTP/3: giới hạn stream count nằm ở QUIC, không phải h2 SETTINGS

HTTP/3 **không dùng** `SETTINGS_MAX_CONCURRENT_STREAMS` của HTTP/2. QUIC giới hạn streams thông qua:

- Transport parameters `initial_max_streams_bidi` và `initial_max_streams_uni`.
- Các frame `MAX_STREAMS` để cập nhật hạn mức.
- `STREAMS_BLOCKED` để báo thiếu stream credit khi phù hợp.

### 14.1. Bốn loại QUIC streams

Trong QUIC v1, stream IDs chứa bit xác định **bên mở** và **chiều truyền**:

| Loại stream | Dãy stream ID ví dụ | Liên quan HTTP/3 |
| --- | --- | --- |
| Client-initiated bidirectional | `0, 4, 8, 12, ...` | **HTTP/3 request–response thông thường** |
| Server-initiated bidirectional | `1, 5, 9, ...` | QUIC hỗ trợ nhưng không phải HTTP/3 request stream thông thường |
| Client-initiated unidirectional | `2, 6, 10, ...` | Client control/QPACK streams |
| Server-initiated unidirectional | `3, 7, 11, ...` | Server control/QPACK/push streams khi dùng |

**QUIC stream 0 có thể là HTTP/3 request stream hợp lệ**. Không nhầm với **HTTP/2 stream ID 0** dùng cho connection control frames.

### 14.2. Vì sao MAX_STREAMS không giống hệt “active stream count”?

QUIC `MAX_STREAMS` cho peer biết **số streams được phép khởi tạo** của một loại, dựa trên số lượng/ID stream đã mở theo thời gian. Credit có thể tăng sau khi các streams cũ đóng để cho phép tạo streams mới.

Điều này không phải một field “bây giờ có đúng N active requests” hoặc đồng nghĩa `SETTINGS_MAX_CONCURRENT_STREAMS` h2.

```text
Ví dụ đơn giản:
  MAX_STREAMS bidi = 2
  Client có thể khởi tạo bidi stream 0 và 4.

Khi stream 0 hoàn thành:
  Server có thể cấp thêm quota:
  MAX_STREAMS bidi = 3

Client được phép khởi tạo stream 8.
Stream IDs cũ không được tái sử dụng.
```

Nếu quota không được tăng, việc stream cũ đóng **không mặc nhiên cho phép client vượt số streams lũy tiến đã được quảng bá**. Đây là chi tiết quan trọng khi giải thích vì sao một QUIC client vẫn đợi `MAX_STREAMS` dù đã từng kết thúc request.

### 14.3. Uni streams cũng tiêu thụ credit

HTTP/3 endpoint cần các **unidirectional streams** cho control và QPACK (encoder/decoder), thường ít nhất ba loại cần thiết theo thiết lập HTTP/3. Nếu QUIC uni stream quota quá thấp, HTTP/3 có thể **không khởi tạo được đầy đủ các streams giao thức**.

Không lấy tổng số uni streams còn trống và giả định tất cả đều dùng cho GET requests. GET thông thường đi trên **client-initiated bidirectional streams**.

### 14.4. MAX_STREAMS khác MAX_DATA và MAX_STREAM_DATA

| QUIC limit | Đơn vị | Nếu cạn |
| --- | --- | --- |
| `MAX_STREAMS` bidi | **Số streams được khởi tạo** | Không mở thêm bidi stream mới |
| `MAX_STREAMS` uni | **Số streams được khởi tạo** | Không mở thêm uni stream mới |
| `MAX_STREAM_DATA` | **Bytes/offset** của một stream | Stream đó chưa gửi thêm STREAM data |
| `MAX_DATA` | **Tổng stream-data bytes** của connection | Không gửi thêm dữ liệu mới trên streams nếu vượt limit |
| Congestion window | **In-flight data theo mạng** | Sender chờ ACK hoặc điều chỉnh tốc độ |
| HTTP rate limit | **Requests/time** | Policy HTTP có thể trả `429` |

Tăng `MAX_DATA` không giúp khi thiếu quota **mở stream mới**; tăng `MAX_STREAMS` không giúp khi một stream bị **MAX_STREAM_DATA** chặn.

## 15. Một HTTP/3 request đã mở nhưng body chưa tới

Ví dụ client upload 1 MiB theo `POST /v1/uploads` trên QUIC request stream 0. Server cho phép tạo bidi stream, nhưng **server receive stream-data limit** hiện tại chỉ còn một phần nhỏ.

```mermaid
sequenceDiagram
    participant C as HTTP/3 Client
    participant S as HTTP/3 Server

    Note over C,S: Bidi stream 0 đã được mở
    C->>S: HEADERS POST /v1/uploads
    C->>S: DATA bytes trong MAX_STREAM_DATA và MAX_DATA
    Note over C: Chạm stream-data limit → chưa gửi tiếp bytes mới
    Note over S: Ứng dụng đọc/tiêu thụ dữ liệu và có capacity
    S-->>C: QUIC MAX_STREAM_DATA tăng hạn mức stream 0
    S-->>C: QUIC MAX_DATA nếu cần tăng hạn mức connection
    C->>S: DATA bytes còn lại rồi FIN
    S-->>C: HEADERS :status=201 + DATA response + FIN
```

Đây là mô hình logic: thực tế **HTTP/3 DATA nằm trong QUIC STREAM data bytes**, còn `MAX_STREAM_DATA` và `MAX_DATA` là **QUIC frames** ở tầng transport. Các thông báo có thể đến trước khi cạn hạn mức; không bắt buộc server chỉ cấp khi buffer trống hoàn toàn.

### 15.1. Có body bytes không đồng nghĩa body đã hoàn chỉnh

Một HTTP/3 stream có HEADERS và một phần DATA không đảm bảo request đã hoàn tất. Cần nhận đủ stream data và FIN hợp lệ (hoặc thông tin kết thúc theo cơ chế tương ứng).

Tương tự ở HTTP/2, `END_HEADERS` không phải `END_STREAM`. Trước khi ghi dữ liệu vào DB, ứng dụng phải kiểm soát kích thước body, schema và completeness theo hợp đồng.

## 16. Flow-control stall khác QPACK blocking

HTTP/3 dùng **QPACK** để nén header fields. Một HEADERS field section có thể tham chiếu dynamic entry chưa đến decoder trên encoder stream.

```mermaid
sequenceDiagram
    participant E as QPACK Encoder
    participant R as HTTP/3 Request Stream
    participant D as QPACK Decoder
    E->>D: Encoder instruction INSERT entry A (đang truyền)
    E->>R: HEADERS field section tham chiếu A
    R->>D: HEADERS đến trước INSERT A
    Note over D: Chờ entry A → QPACK blocked
    E->>D: INSERT A đến đầy đủ
    Note over D: Header decode tiến triển
```

Đây là **dependency của header compression**, không trực tiếp là thiếu `MAX_STREAM_DATA` hay `MAX_STREAMS`. QPACK có `SETTINGS_QPACK_BLOCKED_STREAMS` giới hạn các streams có thể bị blocked theo cơ chế của nó.

| Vấn đề | Stream có mở? | Có thể gửi bytes transport? | Cái gì đang thiếu? |
| --- | --- | --- | --- |
| QUIC `MAX_STREAMS` limit | **Chưa mở stream mới** | Chưa gửi data trên stream mới | Stream-opening credit |
| QUIC `MAX_STREAM_DATA` limit | Đã mở | Không gửi thêm bytes vượt per-stream limit | Stream-data credit |
| QUIC `MAX_DATA` limit | Đã mở | Không gửi thêm bytes mới vượt connection limit | Connection-data credit |
| QPACK blocked HEADERS | Đã mở và bytes HEADERS có thể đã đến | Có thể nhận STREAM bytes, nhưng **chưa decode được field section** | Dynamic table insertion state |
| Congestion window hạn chế | Có thể đã mở | Giới hạn phát packet trên network | ACK/congestion capacity |
| Backend queue | Đã nhận/giải mã request | Transport có thể bình thường | Worker/DB/other resource |

Không sửa QPACK blocked bằng cách tăng `MAX_STREAMS` không có căn cứ.

## 17. HTTP/2 vs HTTP/3: so sánh chính xác

| Khía cạnh | HTTP/2 | HTTP/3 trên QUIC |
| --- | --- | --- |
| Transport | TCP | QUIC/UDP |
| Request stream ID | Client thường 1,3,5... | Client bidi thường 0,4,8... |
| Request–response framing | HEADERS/DATA, `END_STREAM` | HEADERS/DATA trên QUIC stream, FIN |
| Header compression | HPACK | QPACK |
| Giới hạn stream concurrency | `SETTINGS_MAX_CONCURRENT_STREAMS` | QUIC initial stream limits/`MAX_STREAMS` |
| Mô hình stream limit | Active streams do peer mở trên connection | Khả năng khởi tạo streams theo quota tăng dần |
| Flow control | HTTP/2 stream/connection windows | QUIC per-stream/connection limits |
| Cấp thêm DATA credit | `WINDOW_UPDATE` | `MAX_STREAM_DATA`, `MAX_DATA` |
| Đơn vị flow control | DATA frame payload (cả padding) | QUIC STREAM bytes/offsets, gồm HTTP/3 headers/body/control streams |
| Điều chỉnh initial limit | `SETTINGS_INITIAL_WINDOW_SIZE` | QUIC transport parameters + MAX_* frames |
| Stream-count blocked indicator | Không có QUIC `STREAMS_BLOCKED` | QUIC `STREAMS_BLOCKED` |
| Transport congestion | TCP | QUIC |
| Transport HOL do single TCP ordered bytes | Có thể ảnh hưởng nhiều streams | Không có dạng TCP cross-stream HOL đó |
| Chờ do nén header | HPACK context theo thứ tự | QPACK dynamic ref có thể blocked |
| Lỗi/hủy request | `RST_STREAM` HTTP/2 | QUIC `RESET_STREAM`/`STOP_SENDING`, H3 errors |
| Connection shutdown | `GOAWAY` HTTP/2 | `GOAWAY` HTTP/3 và QUIC close |
| Body JSON semantics | Không đổi | Không đổi |

**Điều giống nhau:** cả hai đều cần **bounded resources**. Không nên tuyên bố “HTTP/3 đã bỏ flow control” vì QUIC giải quyết một số vấn đề TCP HOL.

## 18. Window sizing và băng thông: ví dụ có số liệu

Flow-control window quá nhỏ so với **bandwidth-delay product (BDP)** có thể hạn chế throughput khi sender cần đợi feedback để nhận thêm credit.

Giả sử một đường truyền lab có:

- Băng thông lý tưởng **100 Mbit/s**.
- RTT **50 ms**.
- Không có lỗi packet đáng kể trong ví dụ.
- Không xét các overhead khác để giữ phép tính dễ hiểu.

BDP xấp xỉ:

\[
100{,}000{,}000\ \text{bit/s}\times 0.05\ \text{s}\div8
=625{,}000\ \text{bytes}
\]

Tức khoảng **610 KiB**. Cửa sổ ứng dụng/HTTP cho phép chỉ khoảng 64 KiB có thể quá nhỏ để duy trì tốc độ đường truyền này **nếu sender liên tục phải đợi cập nhật credit**.

### 18.1. Vì sao đây không phải cấu hình “phải đặt 625 KB”?

Kết quả phụ thuộc:

- RTT thực (thay đổi theo đường mạng).
- Congestion window, packet loss và throughput thực.
- Kích thước body và cách receiver consume.
- Số streams cùng chia sẻ connection window.
- Timing/window auto-tuning của HTTP/QUIC implementation.
- Memory budget và số connections đồng thời.
- Trình tự SETTINGS/updates ở từng chiều.

Tăng window có thể cải thiện throughput trong một số workload **nhưng tăng khả năng dữ liệu outstanding/buffered**, nhất là khi có hàng nghìn streams/connections. Không dùng phép tính BDP như lý do bật cửa sổ vô hạn.

### 18.2. Ví dụ đánh đổi memory

Giả sử server cho phép 200 concurrent streams và mỗi stream có receive credit vài MiB. Tổng *potentially in-flight* data across streams có thể lớn, dù connection window còn đặt giới hạn bổ sung.

**Không nhân đơn giản 200 × stream window rồi khẳng định RAM chắc chắn đã cấp phát toàn bộ.** Đây là **trần khả năng dữ liệu được phép chảy**, còn memory thực phụ thuộc connection window, buffering strategy, tiêu thụ body và stack. Nhưng việc nâng cao limits **phải được đánh giá rủi ro memory**.

## 19. Tránh deadlock và stall khi hai chiều đều streaming

Một client vừa upload body lớn vừa chờ server response; server lại đợi toàn bộ upload trước khi trả. Nếu client/server ứng dụng đều **không đọc dữ liệu đến**, không giải phóng buffer hoặc không mở rộng window, cả hai có thể bị kẹt ở tầng ứng dụng dù TCP/QUIC vẫn còn kết nối.

```mermaid
sequenceDiagram
    participant C as Client app
    participant S as Server app

    C->>S: POST headers + một phần request DATA
    Note over C: Chờ response trước khi tiếp tục producer
    Note over S: Chờ đủ request body trước khi trả response
    Note over C,S: Có thể stall/deadlock do chính sách đọc/ghi, window và app dependency
```

Đây chỉ là **một mẫu có nguy cơ**, không khẳng định mọi client upload/response full-duplex đều deadlock. Cách xử lý:

1. Đọc/tiêu thụ request body theo hợp đồng trước khi cần toàn bộ dữ liệu.
2. Cho producer tôn trọng backpressure của network/HTTP library.
3. Không giữ lock nghiệp vụ lâu trong lúc chờ bên kia gửi vô hạn.
4. Đặt deadline, tối đa body size và cancellation.
5. Nếu protocol cho phép streaming hai chiều, thiết kế state machine rõ ràng.
6. Khi hủy request, giải phóng stream/response body/resources phù hợp.

### 19.1. Flow control bảo vệ receiver, không sửa producer thiếu backpressure

Nếu server tạo ra 2 GB dữ liệu vào một in-memory queue rồi giao dần cho HTTP stack, HTTP flow control chỉ ngăn DATA truyền quá mức, **không ngăn queue ứng dụng tăng tới 2 GB** nếu producer vẫn chạy.

Cần **bounded queue**, streaming reads, chunking và cancellation ở cả tầng application.

## 20. HTTP/1.1: không có SETTINGS_MAX_CONCURRENT_STREAMS

HTTP/1.1 có persistent connections, request pipelining lịch sử và cơ chế framing body, nhưng **không có HTTP/2 stream IDs**. Concurrency thường được giới hạn bằng:

- Số TCP connections per origin của client.
- Connection pool của gateway.
- Số requests in flight trong ứng dụng.
- Worker threads / event-loop scheduling.
- Backend queue/capacity.
- Network TCP flow/congestion control.

### 20.1. HTTP/1.1 pipelining không phải multiplexing

Trên một HTTP/1.1 pipelined connection, các final responses phải theo thứ tự requests. Nếu request đầu có response lớn/chậm, response sau có thể bị **HTTP head-of-line blocking**.

HTTP/2/3 giải quyết ràng buộc FIFO giữa các streams ở tầng HTTP, nhưng có các giới hạn stream/flow mới. Không khẳng định “chuyển h1 → h2 sẽ tự tăng số request đồng thời tới vô hạn”.

### 20.2. Nhiều h1 connections khác nhiều h2 streams

```mermaid
flowchart TB
    C["Client có 3 requests"]
    C --> H1A["H1 TCP connection A"]
    C --> H1B["H1 TCP connection B"]
    C --> H1C["H1 TCP connection C"]
    C --> H2["Một H2 TCP connection\nStreams 1,3,5"]
    C --> H3["Một H3 QUIC connection\nBidi streams 0,4,8"]
```

Sơ đồ chỉ so sánh **những cách triển khai có thể có**. HTTP client thực tế có thể chọn nhiều h2/h3 connections, queue requests hoặc đổi connection khi policy, origin và resource limits yêu cầu.

## 21. Các chặng proxy có thể áp giới hạn khác nhau

Một ứng dụng có thể có đường đi:

```mermaid
flowchart LR
    B["Browser"] -->|"HTTP/3 / QUIC"| E["CDN Edge"]
    E -->|"HTTP/2 / TCP"| G["API Gateway"]
    G -->|"HTTP/1.1 pool"| O["Java Origin"]
    O --> DB["Database"]
```

Giới hạn ở từng chặng:

| Chặng | Concurrency/flow control | Triệu chứng |
| --- | --- | --- |
| Browser → CDN h3 | QUIC stream credits, flow control, congestion, QPACK | Browser queue, h3 streams stalled |
| CDN → Gateway h2 | `MAX_CONCURRENT_STREAMS`, `WINDOW_UPDATE`, TCP | Gateway chưa nhận request hoặc response DATA đứng |
| Gateway → Origin h1 | Upstream connection pool, server workers | Requests queue chờ connection |
| Origin → DB | DB connection pool/locks/query | Handler chờ tài nguyên dù network tốt |

**HTTP/3 ở browser không chứng minh HTTP/3 tới origin.** Một GET có thể bị chậm do pool HTTP/1.1 từ gateway tới origin, trong khi QUIC stream frontend không hề flow-control blocked.

### 21.1. Phiên bản và flow limits là theo connection/hop

- HTTP/2 WINDOW_UPDATE chỉ liên quan **connection HTTP/2 đó**.
- QUIC MAX_DATA chỉ liên quan **QUIC connection đó**.
- Proxy có thể đọc DATA từ frontend, buffer hoặc streaming qua upstream.
- Proxy phải thực hiện **backpressure giữa hai chặng** để không tích lũy buffer vô hạn.
- Stream IDs và flow-control windows **không mang nguyên end-to-end** qua proxy conversion.

### 21.2. Proxy chưa nhận upstream response có thể giữ frontend stream

Gateway đang chờ upstream DB/HTTP connection vẫn có thể đã nhận **HEADERS** từ browser và giữ frontend request stream open. Client thấy stream active lâu, nhưng nguyên nhân thật là **upstream queue**, không phải per-stream flow window.

Chỉ có per-hop tracing mới tách được.

### 21.3. Mã HTTP do gateway tự tạo

Gateway có thể trả `502`, `503` hoặc `504` khi không lấy được upstream response. Những status này là **HTTP response** nếu gateway thật sự tạo chúng; chúng **không được tự phát ra** chỉ vì `MAX_STREAMS`, `WINDOW_UPDATE` hoặc `MAX_DATA` bị chặn.

## 22. Cache và conditional requests ảnh hưởng tải

HTTP cache có thể **giảm số requests phải chảy tới backend**, nhờ đó giảm áp lực queue/streams, nhưng cache không thay đổi cách flow control của một connection hoạt động.

### 22.1. CDN HIT và MISS

```mermaid
sequenceDiagram
    participant C as Client
    participant E as CDN Cache
    participant O as Origin

    C->>E: GET /v1/products/42
    alt Fresh cache HIT
        E-->>C: 200 + body từ cache
        Note over O: Không nhận request lượt này
    else Cache MISS
        E->>O: GET /v1/products/42
        O-->>E: 200 + representation
        E-->>C: 200 + body
    end
```

Browser có thể thấy `h3` trên lượt cache HIT nhưng origin **không nhận request**. Đừng tính cả requests được cache serve vào active-stream concurrency của upstream nếu chúng không đi qua upstream.

### 22.2. ETag và 304

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
If-None-Match: "p42-v7"

```

```http
HTTP/1.1 304 Not Modified
ETag: "p42-v7"
Cache-Control: public, max-age=60

```

`304` **không mang response body**, nên không cần truyền lại representation và giúp giảm bytes cần flow control. CDN có thể dùng bản cache đã lưu để trả `200` cùng body cho client không gửi precondition.

Tuy nhiên, `304` vẫn là **một HTTP response logic** với headers/status; không có nghĩa giao thức tự giải phóng mọi stream slot trước khi stream được kết thúc đúng framing.

### 22.3. Cache policy và dữ liệu riêng

- `Cache-Control: private` hạn chế shared cache dùng representation của người dùng.
- `Cache-Control: no-store` chỉ thị HTTP cache không lưu theo quy tắc.
- `Cache-Control: no-cache` thường cho phép lưu nhưng phải revalidate trước reuse.
- `ETag`/`If-None-Match` cung cấp validator cho representation.
- `Vary` ảnh hưởng cache key theo request fields.
- HPACK/QPACK dynamic table **không phải HTTP cache**.

**Đừng làm rò dữ liệu tài khoản bằng cache công khai chỉ để giảm số streams upstream.**

## 23. Content negotiation và body size: tác động gián tiếp lên flow

HTTP method/URI/status vẫn giữ ngữ nghĩa dù phiên bản và flow-control policy thay đổi.

Ví dụ hai requests cùng endpoint:

```text
GET /v1/reports/7
Accept: application/pdf
Accept-Language: vi

GET /v1/reports/7
Accept: application/json
Accept-Language: en
```

Response PDF 20 MB và JSON 2 KB gây nhu cầu **DATA/STREAM bytes** rất khác nhau. Nếu body lớn chiếm connection window/congestion budget, response nhỏ có thể bị ảnh hưởng tùy scheduler/backpressure.

### 23.1. Giảm bytes body có thể giảm áp lực

- Pagination hoặc range requests hợp lệ nếu ứng dụng hỗ trợ.
- Fields projection khi contract cho phép.
- Nén representation qua `Content-Encoding: gzip` hoặc `br` khi client thương lượng `Accept-Encoding`.
- Cache những responses được phép lưu.
- Phân chia streaming/short-lived traffic theo capacity policy.
- Xem xét ưu tiên scheduling, nhưng không vi phạm flow-control limits.

**`gzip`/`br` nén body; HPACK/QPACK nén header fields.** `Content-Type` là media type, còn `Content-Encoding` là content coding; không dùng hai khái niệm thay nhau.

### 23.2. Vary tránh sai bản cached representation

Nếu `Accept-Language` hoặc `Accept` ảnh hưởng representation, cache có thể cần `Vary: Accept-Language, Accept` để dùng lại đúng variant. Chuyển h2 sang h3 không thay quy tắc này.

### 23.3. Status code liên quan HTTP semantics

`406 Not Acceptable`, `415 Unsupported Media Type`, `206 Partial Content`, `304 Not Modified` đều có ý nghĩa HTTP riêng; không phải flow-control signal. Một response `206` dùng với Range phải có Content-Range/representation semantics thích hợp và không được tạo chỉ vì server đang cạn stream window.

## 24. Redirect: request mới có thể cần stream slot mới

Server có thể trả:

```http
HTTP/1.1 308 Permanent Redirect
Location: /v2/products/42
Content-Length: 0

```

Khi client theo redirect, nó tạo **request HTTP mới** tới `Location`. Trên h2/h3, request mới thường cần **một stream khác** hoặc connection khác tùy origin/policy.

- `307`/`308` yêu cầu giữ method/body khi client tự theo.
- `303` thường chuyển sang GET, trừ HEAD.
- `301`/`302` có hành vi lịch sử đối với POST ở nhiều client.
- Redirect sang host khác phải bảo vệ Authorization/cookie scope.
- Nhiều redirects tăng số requests và có thể tạo dependency/wait, nhưng **không tự chứng minh flow-control stall**.

`Alt-Svc` quảng bá alternative service HTTP/3 **không phải** redirect `3xx`, và QUIC Retry trong handshake **không phải** HTTP redirect.

## 25. Flow-control stall có trả HTTP status không?

**Không nhất thiết.** Khi flow-control credit hết, stack thông thường **đợi thêm credit**. Nó không tự động chuyển thành `429` hay `503`. Nếu timeout/policy được kích hoạt, kết quả phụ thuộc client, gateway và protocol.

| Tín hiệu | Là HTTP response status? | Diễn giải |
| --- | --- | --- |
| `:status=200` với body hoàn chỉnh | **Có** | HTTP success theo response |
| `:status=429` | **Có** | Quota/rate limit theo API policy |
| `:status=503` | **Có** | Server/gateway tạm không phục vụ |
| `:status=504` | **Có** | Gateway timeout upstream |
| HTTP/2 `WINDOW_UPDATE` | **Không** | Tăng DATA flow-control window |
| HTTP/2 `SETTINGS_MAX_CONCURRENT_STREAMS` | **Không** | Giới hạn concurrent streams |
| HTTP/2 `RST_STREAM` | **Không tự có status** | Stream bị reset/hủy, có thể chưa có HTTP response |
| QUIC `MAX_STREAM_DATA`/`MAX_DATA` | **Không** | Tăng data limits |
| QUIC `MAX_STREAMS` | **Không** | Tăng stream-initiation credits |
| QUIC `STREAMS_BLOCKED` | **Không** | Sender báo chặn mở streams |
| HTTP/3 QPACK blocked field section | **Không** | Decoder chờ dynamic entry |
| QUIC `CONNECTION_CLOSE` | **Không tự có status** | Transport connection bị đóng |
| TCP reset/TLS handshake failure | **Không tự có status** | Network/security failure |

Nếu client hiển thị `status=0` trong SDK khi network lỗi, đó là **quy ước của SDK**, không phải HTTP status code chuẩn.

### 25.1. Có :status=200 chưa bảo đảm body hoàn chỉnh

Client có thể nhận response HEADERS `:status=200`, sau đó data flow đứng do window cạn rồi stream bị reset hoặc connection đóng trước khi body đủ.

Để kết luận response hoàn chỉnh, cần kiểm tra:

- HTTP/2 đã kết thúc response bằng `END_STREAM` hợp lệ?
- HTTP/3 đã kết thúc chiều response bằng QUIC FIN hợp lệ?
- Body bytes có khớp `Content-Length` nếu field này được gửi và áp dụng?
- Ứng dụng đã parse/validate representation tới cuối?
- Có checksum/integrity requirements riêng không?

Một HTTP status thành công **không tự cứu body bị cắt nửa chừng**.

### 25.2. Lỗi nghiêm trọng khi vượt window

Sender gửi vượt hạn mức flow-control có thể tạo **protocol error**:

- HTTP/2 có thể báo `FLOW_CONTROL_ERROR` theo phạm vi phù hợp.
- QUIC có `FLOW_CONTROL_ERROR` ở transport khi peer vượt data limits.
- QUIC vượt stream count limit có thể tạo `STREAM_LIMIT_ERROR` theo quy tắc.
- HTTP/3 malformed frame/message có thể tạo H3 protocol error riêng.

**Đừng đồng nhất error code giao thức với HTTP `500`.** Có thể không có HTTP response body/status nào nếu decoder/transport từ chối trước khi ứng dụng nhận request.

## 26. Timeout, cancellation và graceful shutdown

Một request có thể bị chờ **slot**, **window**, **network** hoặc **backend**. Timeout phải được hiểu theo đúng phạm vi:

| Timer/deadline | Phạm vi | Khi hết hạn |
| --- | --- | --- |
| HTTP client total request deadline | Một request | Cancel/fail request; side effect có thể đã xảy ra |
| Pool-acquire timeout | Client/gateway | Request có thể chưa được gửi |
| Connect/TLS/QUIC handshake timeout | Connection setup | Chưa chắc HTTP request tới endpoint |
| Idle timeout | Connection/transport | Connection có thể đóng khi thiếu hoạt động hợp lệ |
| Upstream response timeout | Gateway tới origin | Gateway có thể tạo `504` |
| Server handler deadline | Business processing | Handler hủy/timeout theo policy |
| Flow-control progress timeout | Stack/application policy | Có thể reset stream/connection theo tình huống |
| QPACK blocked/decode timeout | HTTP/3 stack policy | Có thể gây error/cancel, không mặc định `504` |

### 26.1. Cancel phải giải phóng resource

Khi người dùng đóng màn hình tải báo cáo, client có thể hủy request:

- HTTP/2 có `RST_STREAM` phù hợp.
- QUIC/HTTP/3 có `RESET_STREAM`/`STOP_SENDING` tùy chiều và lý do.
- Application cần hủy/giải phóng file reader, DB cursor, subscription và buffers.
- Không nên giữ stream open vô hạn chỉ vì request đã được ứng dụng “không quan tâm”.

### 26.2. RST_STREAM không nhất thiết đóng HTTP/2 connection

Một stream reset có thể giải phóng nghiệp vụ/stream slot, nhưng connection vẫn tiếp tục phục vụ streams khác. Tương tự, QUIC stream reset không đồng nghĩa QUIC connection phải đóng.

`GOAWAY` ở HTTP/2 hoặc HTTP/3 là cơ chế **drain/graceful shutdown**, khác `503` và không tự trả HTTP status cho mọi request đang chạy.

### 26.3. Nhận DATA sau reset vẫn phải tính đúng

Khi HTTP/2 stream bị reset, các DATA frames **đã nằm trong đường truyền** vẫn có thể tới sau. Implementation phải tiếp tục xử lý accounting/connection state theo quy tắc; không đơn giản “restore toàn bộ window” một cách làm sai dữ liệu in flight.

Đó là lý do việc tự triển khai raw HTTP/2 framing/flow control mà thiếu state machine có thể dẫn tới lỗi connection.

## 27. Retry: đừng dùng timeout làm bằng chứng request chưa xử lý

Một `POST /v1/orders` có thể đã được origin commit trước khi client nhận response, nhưng client timeout do flow-control stall, gateway queue hoặc network reset.

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant O as Order Service
    participant D as Database

    C->>G: POST /v1/orders
    G->>O: Forward POST
    O->>D: COMMIT order #123
    D-->>O: Ghi thành công
    Note over C,G: Response tới client bị chậm/mất
    O-->>G: 201 Created + Location
    Note over C: Không biết chắc operation đã commit
```

Nếu client retry `POST` ngay, có thể tạo **đơn trùng**.

### 27.1. Bảng retry theo method

| Method | Ngữ nghĩa HTTP | Retry sau timeout/stream reset |
| --- | --- | --- |
| `GET`, `HEAD` | Safe/idempotent | Có thể retry có giới hạn nếu endpoint đúng semantics |
| `PUT` | Idempotent theo intended effect | Xét conditional request/ETag và side effects |
| `DELETE` | Idempotent theo intended effect | Status lần sau có thể khác; kiểm tra contract |
| `POST` | Không idempotent mặc định | Cần idempotency key được server hỗ trợ hoặc đối soát |
| `PATCH` | Không idempotent mặc định | Tùy patch semantics và business contract |

`Idempotency-Key` là **HTTP header field theo hợp đồng ứng dụng**, không phải HTTP/2 WINDOW_UPDATE, QUIC MAX_STREAMS hay giải pháp tự động của protocol.

### 27.2. Cần deadline và retry budget

- Giới hạn số attempts.
- Total deadline thay vì vô hạn retry.
- Exponential backoff và jitter phù hợp.
- Không để client, gateway và service đều retry một cách nhân bội.
- Ghi correlation ID/idempotency key an toàn, không lộ credentials.
- Với thao tác ghi, ưu tiên **đối soát trạng thái** nếu không rõ kết quả.

**Thay đổi flow-control window không thay đổi tính idempotent của POST.**

## 28. Java 17 HttpClient: quan sát HTTP/2 và đọc body đúng cách

JDK 17 `java.net.http.HttpClient` hỗ trợ HTTP/1.1 và HTTP/2. Nó **không cung cấp HTTP/3 trong API chuẩn JDK 17**. HTTP/2 framing, HPACK, windows và stream IDs do HTTP stack quản lý, không đặt thủ công từ `HttpRequest.header`.

Hostname `api.example.test` trong code là **minh họa**; khi thực hành, dùng endpoint HTTPS thật mà bạn có quyền kiểm thử.

### 28.1. Ưu tiên HTTP/2 và quan sát negotiated version

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class H2VersionProbe {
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

        System.out.println("Actual version: " + response.version());
        System.out.println("Status: " + response.statusCode());
        System.out.println("Content-Type: " +
            response.headers().firstValue("Content-Type")
                .orElse("(none)"));
        System.out.println("Body: " + response.body());
    }
}
```

**Lưu ý:**

1. `Version.HTTP_2` là version mong muốn/ưu tiên, **không đảm bảo** peer đã chọn HTTP/2.
2. `response.version()` cho biết version Java client sử dụng **ở chặng client**, không phải upstream gateway→origin.
3. `response.statusCode()` là HTTP status, **không cho biết stream window còn bao nhiêu**.
4. `BodyHandlers.ofString()` tiện cho body nhỏ; với response lớn cần streaming/bounded memory.
5. Không thêm custom `WINDOW_UPDATE` vào headers; đây là **control frame** do library quản lý.
6. Không dùng `Host` giả để vượt chính sách authority/TLS; sử dụng URI hợp lệ và cấu hình client phù hợp.

### 28.2. Đọc response bằng InputStream để tránh gom body vào RAM

```java
import java.io.IOException;
import java.io.InputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class StreamingBodyClient {
    public static void main(String[] args)
            throws IOException, InterruptedException {

        HttpClient client = HttpClient.newBuilder()
            .version(HttpClient.Version.HTTP_2)
            .connectTimeout(Duration.ofSeconds(3))
            .build();

        HttpRequest req = HttpRequest.newBuilder()
            .uri(URI.create(
                "https://api.example.test/v1/reports/7"))
            .timeout(Duration.ofSeconds(30))
            .GET()
            .build();

        HttpResponse<InputStream> res = client.send(
            req, HttpResponse.BodyHandlers.ofInputStream());

        System.out.println(res.version() + " " + res.statusCode());

        // Đọc body theo lô; không tạo String/file khổng lồ trong memory.
        try (InputStream in = res.body()) {
            byte[] buf = new byte[8192];
            long totalBytes = 0;
            int n;
            while ((n = in.read(buf)) != -1) {
                totalBytes += n;
                // Production: ghi ra file/consumer có backpressure,
                // checksum/validate và giới hạn kích thước phù hợp.
            }
            System.out.println("Received body bytes=" + totalBytes);
        }
    }
}
```

**Bài học về flow control:** consumer đọc body theo từng lô, thay vì giữ toàn bộ representation trong RAM. HTTP stack có thể gắn tiến độ đọc với backpressure/window updates tùy implementation. **Không suy chính xác mỗi lần `read(8192)` sẽ sinh một `WINDOW_UPDATE(+8192)`**; thư viện có batching/buffer policy.

Nếu không cần body nữa, **đóng/cancel đúng cách** để giải phóng tài nguyên. Đọc chậm có thể là hành vi mong muốn, nhưng phải hiểu nó ảnh hưởng stream/connection capacity.

### 28.3. Bounded application concurrency bằng Semaphore

Đoạn code sau giới hạn **4 HTTP requests đang được thực hiện** bởi ứng dụng, độc lập với HTTP/2 SETTINGS của server.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Semaphore;

public final class BoundedRequestsDemo {
    public static void main(String[] args) {
        HttpClient client = HttpClient.newBuilder()
            .version(HttpClient.Version.HTTP_2)
            .connectTimeout(Duration.ofSeconds(3))
            .build();

        List<String> paths = List.of(
            "/v1/products/41",
            "/v1/products/42",
            "/v1/products/43",
            "/v1/products/44",
            "/v1/products/45",
            "/v1/products/46"
        );

        Semaphore slots = new Semaphore(4);
        ExecutorService workers = Executors.newFixedThreadPool(6);

        try {
            List<CompletableFuture<String>> results =
                paths.stream().map(path -> CompletableFuture.supplyAsync(() -> {
                    boolean acquired = false;
                    try {
                        slots.acquire();
                        acquired = true;

                        HttpRequest request = HttpRequest.newBuilder()
                            .uri(URI.create(
                                "https://api.example.test" + path))
                            .timeout(Duration.ofSeconds(8))
                            .GET()
                            .build();

                        HttpResponse<String> res = client.send(
                            request,
                            HttpResponse.BodyHandlers.ofString());

                        return path + " -> " + res.statusCode()
                            + " via " + res.version();
                    } catch (InterruptedException ex) {
                        Thread.currentThread().interrupt();
                        throw new CompletionException(ex);
                    } catch (IOException ex) {
                        throw new CompletionException(ex);
                    } finally {
                        if (acquired) slots.release();
                    }
                }, workers)).toList();

            CompletableFuture.allOf(
                results.toArray(new CompletableFuture[0])
            ).join();

            results.forEach(f -> System.out.println(f.join()));
        } finally {
            workers.shutdown();
        }
    }
}
```

Diễn giải quan trọng:

- `Semaphore(4)` giới hạn số tasks đã qua cổng **ứng dụng**, **không thay** `SETTINGS_MAX_CONCURRENT_STREAMS` của server.
- `workers` là thread pool local; task chờ semaphore **chưa gọi `client.send`**, nên request ấy có thể chưa đi ra mạng.
- `HttpClient` có thể chọn một hoặc nhiều connections; không chứng minh 4 requests chắc chắn cùng H2 connection.
- `BodyHandlers.ofString()` dành cho **body nhỏ** trong demo; với response lớn dùng streaming hoặc file handler.
- `CompletableFuture.allOf` chỉ chờ tổng kết; **thứ tự in sau khi chờ không phải thứ tự hoàn tất trên wire**.
- Production cần thiết kế cancellation, tổng deadline, error collection, metrics và bounded queues chi tiết hơn.

### 28.4. Có thể thay Semaphore bằng HTTP/2 SETTINGS không?

Không. Hai giới hạn khác phạm vi:

- **Client Semaphore:** policy ứng dụng, có thể áp tổng requests tới nhiều origins, DB và service.
- **H2 SETTINGS:** limit của một peer trên **một HTTP/2 connection**, do endpoint quảng bá.
- **Server capacity:** pool/worker/DB limits riêng.
- **HTTP rate limiter:** quota theo identity/API key/tenant.

Có thể cần **cả bốn** để hệ thống vững.

## 29. Server Spring Boot: trả body streaming nhưng vẫn cần backpressure

Một controller Spring MVC có thể stream response theo API thích hợp. Ví dụ khái niệm với `StreamingResponseBody`:

```java
import java.nio.charset.StandardCharsets;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.servlet.mvc.method.annotation.StreamingResponseBody;

@RestController
class StreamingReportController {

    @GetMapping("/v1/reports/demo-stream")
    ResponseEntity<StreamingResponseBody> report() {
        StreamingResponseBody stream = output -> {
            byte[] part = "row,value\n".getBytes(StandardCharsets.UTF_8);

            for (int i = 0; i < 100; i++) {
                // Không tạo toàn bộ body trước khi bắt đầu gửi.
                output.write(part);
                // Production: áp cancellation, timeouts, auth, file/DB
                // streaming và policy flush/backpressure phù hợp.
            }
        };

        return ResponseEntity.ok()
            .contentType(MediaType.parseMediaType("text/csv"))
            .body(stream);
    }
}
```

**Điều cần hiểu:**

1. Controller làm việc với **HTTP semantics**; HTTP runtime/connector lo HTTP/1.1/2 framing và flow control.
2. `StreamingResponseBody` là mô hình ghi body qua output stream, không tự bảo đảm non-blocking end-to-end ở mọi deployment.
3. Cần cấu hình **async executor**, servlet/container capacity và timeout phù hợp; không mặc định thread pool vô hạn.
4. Nếu reverse proxy phục vụ HTTP/3 rồi forward HTTP/2 hoặc HTTP/1.1, backpressure phải được truyền qua các chặng theo thiết kế.
5. Để lab flow control đúng, cần HTTP/2-capable endpoint/proxy và metrics thực; annotation/controller **không tự bật H2 hoặc H3**.
6. Trong production phải validate và phân quyền request; ví dụ tập trung streaming mechanics, không phải một report API hoàn chỉnh.

## 30. curl: kiểm tra version và concurrency thực tế

### 30.1. Kiểm tra khả năng công cụ

```bash
curl --version
```

Xem danh sách Features có `HTTP2`/`HTTP3` (nếu cần). Nếu binary thiếu HTTP/3/QUIC, `--http3` có thể báo lỗi **do công cụ**, không đủ chứng minh server không hỗ trợ.

### 30.2. Xác minh protocol trên chặng client

```bash
# Thay URL minh họa bằng HTTPS endpoint có thật, được phép kiểm thử.
curl --verbose --http1.1 \
  'https://api.example.test/v1/products/42'

curl --verbose --http2 \
  'https://api.example.test/v1/products/42'

# Chỉ khi curl build hỗ trợ HTTP3/QUIC:
curl --verbose --http3 \
  'https://api.example.test/v1/products/42'

curl --silent --show-error --output /dev/null \
  --write-out 'status=%{http_code} version=%{http_version}\n' \
  --http2 'https://api.example.test/v1/products/42'
```

`--http2` thể hiện mong muốn thương lượng HTTP/2 trên chặng phù hợp; cần xem **`%{http_version}` hoặc verbose logs** để biết kết quả thật. HTTP/3 curl cũng có fallback policy tùy tùy chọn/stack.

### 30.3. Gửi nhiều URLs song song

```bash
# Curl có --parallel ở các bản hiện đại.
# Hai URLs chỉ minh họa; thay endpoint thật.
curl --parallel --parallel-max 2 --http2 \
  --output /dev/null 'https://api.example.test/v1/products/42' \
  --output /dev/null 'https://api.example.test/v1/products/43'
```

Câu lệnh có thể thực hiện concurrent transfers **nếu client/endpoint hỗ trợ**, nhưng **không tự chứng minh cả hai đi trên cùng H2 connection** hay nhìn thấy chính xác window/stream IDs. Kiểm tra verbose/trace và server HTTP/2 metrics để xác nhận.

### 30.4. Các mốc thời gian của curl

```bash
curl --silent --show-error --output /dev/null \
  --write-out 'version=%{http_version} status=%{http_code} dns=%{time_namelookup} connect=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total}\n' \
  --http2 'https://api.example.test/v1/reports/7'
```

Những mốc DNS/connect/TLS/TTFB/total **không đủ để quy một request chậm cho flow control**. Cần logs/metrics cho stream windows, active streams, pool queue, server processing, cache HIT/MISS và transport loss.

### 30.5. Đừng lộ token trong debug

`curl --verbose`/trace có thể in Authorization, cookies và query string. Hãy dùng dữ liệu giả cho lab hoặc che secret trước khi chia sẻ. Không bật logs raw frames/headers chứa credentials trên production không có kiểm soát.

## 31. Browser DevTools: “Queued” và “Stalled” chưa nói rõ nguyên nhân

Browser Network panel có thể hiển thị:

- **Protocol:** `h2`, `h3` hoặc `http/1.1`.
- **Queued/Stalled:** client scheduling, connection/stream slot hoặc điều kiện khác.
- **Waiting (TTFB):** chờ response headers/byte đầu, gồm cả network và backend.
- **Content download:** đọc body, có thể kéo dài vì flow, congestion, body size.
- **Transferred size:** có thể phản ánh cache/compression.
- **Initiator:** request có thực sự được tạo đồng thời hay JS await tuần tự.
- **Cache/Service Worker:** request có đi tới network hay không.

Không suy **`Stalled = SETTINGS_MAX_CONCURRENT_STREAMS`** hoặc **`TTFB dài = MAX_DATA cạn`**. Đây chỉ là **gợi ý chẩn đoán**.

### 31.1. Hãy hỏi request đã gửi HEADERS chưa

Nếu client queue vì stream slots:

- Request có thể **chưa có stream ID**.
- CDN/origin có thể **chưa thấy request**.
- Không có HTTP `429`, `503` hoặc handler trace.
- Thời gian chờ nằm ở **client-side queue**.

Nếu request đã có stream ID và HEADERS được nhận, nhưng response body dừng:

- Kiểm tra DATA flow-control windows.
- Kiểm tra TCP/QUIC loss/congestion.
- Kiểm tra body consumer/backpressure.
- Kiểm tra upstream response/body production.

Đây là hai hướng điều tra khác nhau.

## 32. Observability: các chỉ số nên có

| Lớp | Metric/log hữu ích | Dấu hiệu cần xem |
| --- | --- | --- |
| HTTP client | Requests created/queued/sent, active streams | Đợi slot hay đã gửi? |
| H2 connection | Peer `SETTINGS_MAX_CONCURRENT_STREAMS`, active streams | Đạt concurrency limit chưa? |
| H2 flow | Stream/connection send window, `WINDOW_UPDATE` | Window về 0 lâu không? |
| H2 frames | DATA bytes, END_STREAM, RST_STREAM | Body hoàn chỉnh hay reset? |
| TCP | RTT, retransmissions, receive/congestion window | Transport loss/HOL hay nghẽn? |
| H3/QUIC streams | `MAX_STREAMS` bidi/uni, active/started counts | Thiếu stream-opening credit? |
| H3/QUIC flow | `MAX_STREAM_DATA`, `MAX_DATA`, blocked notifications | Credit trên stream/connection còn không? |
| QUIC network | Packet loss, RTT, bytes-in-flight | Shared congestion? |
| QPACK | Blocked-stream count, insert/ack progress | HEADERS chờ dynamic entry? |
| Client consumption | Bytes read, body close/cancel, buffer size | Receiver có thực sự tiêu thụ dữ liệu? |
| CDN/gateway | Cache status, pool waits, upstream durations | Có tới origin? |
| Origin | Handler queue time, processing duration, response bytes | Business chậm hay network? |
| DB | Pool wait, lock wait, query duration | Nút thắt backend? |
| Error/retry | HTTP status vs stream/connection error, attempts | Có retry amplification hay duplicate? |

### 32.1. Ví dụ trace tách các khoảng thời gian

```text
Tất cả mốc đều minh họa:

Client:
  t=0 ms     Request B created
  t=100 ms   Request B assigned HTTP/2 stream 5
  t=105 ms   Request B HEADERS sent
  t=150 ms   Response B HEADERS :status=200
  t=180 ms   Response B DATA đầu tiên
  t=930 ms   Response B END_STREAM

Server:
  t=108 ms   Request B received
  t=130 ms   Handler B started
  t=145 ms   Handler B produced 2 KB body
  t=150 ms   Response headers queued
  t=900 ms   Last body bytes sent

Flow/network:
  t=160 ms   Connection window gần 0
  t=880 ms   Connection WINDOW_UPDATE arrived
```

Dữ liệu **phù hợp giả thuyết connection-level flow-control stall** từ t=160 đến 880 ms. Nhưng cần xác minh việc window cạn là do client đọc chậm, proxy buffering, không gửi WINDOW_UPDATE hay bug runtime; không chỉ nhìn một dòng log rồi quy kết.

### 32.2. Trace cũng phải biết khi không có request trên server

```text
Client:
  request created t=0
  queued waiting for H2 stream slot until t=800
  HEADERS sent t=805

Origin:
  request received t=808
  handler done t=830
```

Ở đây origin xử lý nhanh; phần chờ chủ yếu **trước khi request được gửi**. Tăng DB pool không phải cách sửa trực tiếp. Cần xem client queue, h2 peer concurrency setting và long-lived streams đang chiếm slot.

## 33. Một playbook chẩn đoán từng bước

1. **Xác nhận symptom:** request bị queue trước khi gửi, stall giữa body hay timeout ở upstream?
2. **Xác minh actual protocol:** browser/client ↔ CDN dùng h1/h2/h3 nào? Upstream có thể khác.
3. **Xác định connection/stream:** request có stream ID chưa, thuộc connection nào?
4. **Đếm concurrency:** active streams và peer SETTINGS/QUIC stream credits có chạm limit?
5. **Đọc credit:** per-stream và connection flow-control windows/offset limits còn không?
6. **Phân biệt chiều:** đang upload request hay download response?
7. **Quan sát body reader:** application có đọc/đóng/cancel body đúng cách không?
8. **Xem transport:** TCP retransmission/HOL, QUIC loss, RTT, congestion window.
9. **Xem QPACK/HPACK:** HTTP/3 HEADERS có blocked dynamic reference không? HTTP/2 header parser có lỗi không?
10. **Xem client/gateway pool:** request có chờ connection/thread/worker không?
11. **Xem CDN/cache:** HIT/MISS/revalidation; origin có nhận request không?
12. **Xem content negotiation:** response body có kích thước khác vì `Accept`/`Vary` không?
13. **Xem HTTP status vs errors:** đã nhận `:status` thật hay chỉ stream/connection reset?
14. **Xem transaction state:** POST/PATCH đã commit chưa trước khi retry?
15. **Kiểm tra chính sách:** deadline, rate limits, backpressure, max body size và memory.
16. **Đo lại sau thay đổi:** p50/p95/p99, throughput, error rate và buffer footprint.

### 33.1. Bảng phân loại triệu chứng

| Triệu chứng | Nghi vấn ban đầu | Không nên sửa ngay bằng |
| --- | --- | --- |
| New GET không có stream ID trong 700 ms | Client queue/stream limit | Tăng flow window |
| H2 stream open, DATA ngừng khi conn window=0 | Connection flow-control stall | Tăng concurrent stream count |
| Một H2 stream window=0, các streams khác vẫn chạy | Per-stream flow control | Thay toàn bộ network protocol |
| H2 nhiều streams đứng cùng packet loss | TCP transport HOL/congestion | Tăng `WINDOW_UPDATE` không có căn cứ |
| H3 request chưa mở vì stream credit hết | `MAX_STREAMS`/pool | Tăng `MAX_DATA` |
| H3 HEADERS tới nhưng chờ QPACK insert | Compression dependency | Tăng `MAX_STREAMS` |
| H3 stream bytes chờ `MAX_STREAM_DATA` | Per-stream transport flow control | Nâng QPACK table size |
| H3 stream đủ credit nhưng network chậm/loss | Congestion/path | Mở vô hạn streams |
| Server xử lý nhanh, gateway chờ DB/upstream pool | Resource queue | Chỉ đổi h2 sang h3 |
| HTTP `429` | Application quota | Tăng stream window |
| HTTP `504` | Gateway upstream timeout | Kết luận lỗi QUIC luôn đúng |
| Client nhận `200` rồi body truncated | Stream/transport failure | Coi request hoàn tất chỉ vì status |

## 34. Cách điều chỉnh an toàn theo đúng nút thắt

### 34.1. Khi thiếu HTTP/2 concurrent stream slots

- Xem streams active quá lâu vì download/SSE/response body không được tiêu thụ.
- Kiểm tra `SETTINGS_MAX_CONCURRENT_STREAMS` **peer thực quảng bá**.
- Bounded application concurrency và request queuing để tránh overload.
- Nếu phù hợp, điều chỉnh server/gateway limit, đo memory/CPU/latency sau đổi.
- Cân nhắc chiến lược connection pool hợp lý nếu client/server hỗ trợ; không mở vô hạn.
- Tách long-lived workloads với short-lived API khi có căn cứ capacity.

### 34.2. Khi thiếu HTTP/2 DATA flow credit

- Kiểm tra cả **stream window** và **connection window**.
- Xác minh receiver thực sự tiêu thụ body.
- Xem `WINDOW_UPDATE` có tới sender và được áp dụng đúng không.
- Cân nhắc tuning window sizes/auto-tuning dựa trên BDP và memory budget.
- Tránh producer ứng dụng tự gom toàn bộ body vào RAM.
- Không bỏ flow control hoặc phát DATA vượt hạn mức.

### 34.3. Khi thiếu QUIC stream credits

- Kiểm tra bidi/uni limits và số streams đã khởi tạo.
- Xem peer có gửi `MAX_STREAMS` updates khi thích hợp.
- Bảo đảm uni control/QPACK streams có capacity.
- Kiểm tra client library queue/pool và cancellation.
- Đừng tăng `MAX_DATA` chỉ vì stream opening bị chặn.

### 34.4. Khi QUIC DATA flow bị chặn

- Xem `MAX_STREAM_DATA` và `MAX_DATA` riêng.
- Kiểm tra receiver consumption và stream offsets.
- Quan sát `DATA_BLOCKED`/`STREAM_DATA_BLOCKED` signals nếu có.
- Đo congestion/packet loss để phân biệt flow vs network.
- Tuning transport parameters phù hợp với app buffer budgets.
- Không coi retransmission cùng offsets là body mới phải tính quota lại như một upload khác.

### 34.5. Khi backend queue mới là bottleneck

- Đo server worker/DB pool wait.
- Tối ưu query, index, N+1, lock contention.
- Thêm caching/pagination đúng semantics.
- Hạn chế concurrency ở nguồn; queue có giới hạn.
- Dùng admission control/circuit breaker phù hợp, tránh retry storm.
- Không nâng stream/flow limits trước khi biết backend có nhận thêm tải được không.

## 35. Những ngộ nhận phổ biến

- **“Multiplexing nghĩa là số stream vô hạn.”** Sai. Có limits từ giao thức và implementation.
- **“Flow control và max concurrent streams là cùng một setting.”** Sai. Một cái tính bytes, một cái tính số streams.
- **“Có 64 KiB stream window nghĩa là file không thể quá 64 KiB.”** Sai. WINDOW_UPDATE cho phép truyền tiếp.
- **“`SETTINGS_INITIAL_WINDOW_SIZE` tăng connection window.”** Không tự động. Stream/connection window được điều chỉnh khác nhau.
- **“`WINDOW_UPDATE` dùng để mở stream mới.”** Sai. Nó cấp DATA byte credit.
- **“`SETTINGS_MAX_CONCURRENT_STREAMS` là requests/giây.”** Sai. Nó là concurrency budget của streams.
- **“`SETTINGS_MAX_FRAME_SIZE` là response body size limit.”** Sai. Giới hạn frame payload.
- **“HTTP/2 flow control áp cho HEADERS và DATA như nhau.”** Sai. HTTP/2 chỉ flow-control DATA frame payload.
- **“HTTP/2 DATA padding không chiếm window.”** Sai. DATA payload bao gồm padding accounting.
- **“HTTP/2 flow control thay TCP congestion control.”** Sai. Hai cơ chế cùng tồn tại.
- **“TCP packet loss đồng nghĩa `WINDOW_UPDATE` bị lỗi.”** Không đủ bằng chứng.
- **“Stream half-closed nghĩa là không thể còn chờ response.”** Sai. Chiều kia có thể còn hoạt động.
- **“Đọc status code là đã giải phóng stream.”** Sai. Cần tiêu thụ/đóng/cancel body đúng.
- **“Mỗi request HTTP/2 có một TCP socket.”** Sai. Nhiều streams chia sẻ connection.
- **“HTTP/3 dùng `WINDOW_UPDATE` của HTTP/2.”** Sai. QUIC dùng `MAX_DATA`/`MAX_STREAM_DATA`.
- **“QUIC flow control chỉ đếm HTTP/3 DATA body.”** Sai. Nó đếm QUIC STREAM data bytes, gồm HEADERS/control/QPACK streams.
- **“QUIC MAX_STREAMS chính là active stream count bất biến.”** Sai. Nó cấp hạn mức số streams được khởi tạo, có thể tăng.
- **“Stream ID 0 trong HTTP/3 dành cho connection control như HTTP/2.”** Sai. QUIC client bidi stream 0 là request stream hợp lệ.
- **“Đóng QUIC stream cũ thì MAX_STREAMS tự tăng ngay.”** Sai. Cần peer quảng bá hạn mức mới phù hợp.
- **“QUIC connection có đủ MAX_DATA nên không cần MAX_STREAM_DATA.”** Sai. Cả hai giới hạn cùng áp.
- **“QPACK blocked HEADERS là hết connection window.”** Không nhất thiết. Chờ dynamic entry là nguyên nhân khác.
- **“HTTP/3 bỏ congestion control vì chạy UDP.”** Sai. QUIC có congestion control.
- **“Một window lớn luôn giảm p99.”** Sai. Có thể tăng memory/queueing và contention.
- **“Browser ghi Stalled là server chắc chắn cạn stream slots.”** Không đủ bằng chứng; nhiều loại queue.
- **“Có h3 ở browser nghĩa là origin cũng dùng h3.”** Sai. Proxy có thể chuyển h3→h2→h1.
- **“HTTP `429` là flow-control frame.”** Sai. Đây là HTTP status theo quota policy.
- **“HTTP `504` chứng minh WINDOW_UPDATE mất.”** Không. Nhiều nguyên nhân upstream timeout.
- **“`RST_STREAM` tự tạo HTTP 500.”** Sai. Stream reset có thể không có HTTP response.
- **“`:status=200` nghĩa là body đã đến đủ.”** Sai. Cần stream completion.
- **“`gzip` và HPACK/QPACK là cùng nén body.”** Sai. Nén representation vs header compression.
- **“Cache-Control tự tăng flow windows.”** Sai. Cache giảm workload nếu HIT, không thay protocol windows.
- **“Retry POST sau timeout là an toàn vì HTTP/2/3 đáng tin cậy.”** Sai. Có thể đã commit.
- **“Chỉ cần tăng concurrency là giải quyết backend chậm.”** Sai. Có thể làm queue nặng hơn.
- **“Dùng Java `sendAsync` chứng minh tất cả requests ở một HTTP/2 connection.”** Sai. Cần xác minh actual connection/protocol.

## 36. Bài tập tự kiểm tra

**Tình huống A.** Server h2 quảng bá `SETTINGS_MAX_CONCURRENT_STREAMS=2`, client đang có hai streams open. Connection-level window còn 1 MiB. Client muốn gửi GET thứ ba. Đang chạm giới hạn nào?

**Tình huống B.** H2 có 2 streams open, `MAX_CONCURRENT_STREAMS=100`. Stream 1 window còn 20 KB, connection window = 0. Stream 1 có thể gửi tiếp DATA không?

**Tình huống C.** H2 stream 3 window = 0, connection window còn 40 KB. `WINDOW_UPDATE stream 0 +60 KB` có đủ giúp stream 3 gửi DATA không?

**Tình huống D.** H2 server gửi `WINDOW_UPDATE` trên stream 3. Nó cấp thêm concurrency slot, connection credit hay stream-3 DATA credit?

**Tình huống E.** H2 server tăng `SETTINGS_INITIAL_WINDOW_SIZE`. Connection window có tự tăng cùng số bytes không?

**Tình huống F.** Một HTTP/2 response 1 MB chia nhiều DATA frames, initial stream window 65.535 bytes. Có bị cấm truyền body lớn hơn 65.535 bytes không?

**Tình huống G.** Một HTTP/2 DATA frame có padding. Flow control chỉ đếm application JSON bytes hay toàn DATA payload?

**Tình huống H.** Client đã nhận `:status=200` và chưa đọc body download lớn. Stream có nhất thiết đã được giải phóng chưa?

**Tình huống I.** HTTP/2 client mở GET nhưng gửi `END_STREAM` ngay trên request HEADERS. Server vẫn đang gửi response. Stream đã hoàn toàn closed chưa?

**Tình huống J.** HTTP/2 có TCP retransmissions tăng mạnh, các streams chậm. Có thể khẳng định chậm là vì `MAX_CONCURRENT_STREAMS` không?

**Tình huống K.** QUIC client đã dùng hết quota `MAX_STREAMS bidi=2` để mở streams 0 và 4, dù stream 0 đã closed. Có mặc nhiên được mở stream 8 khi chưa có `MAX_STREAMS` mới không?

**Tình huống L.** QUIC `MAX_DATA` còn nhiều nhưng stream 4 chạm `MAX_STREAM_DATA`. Có gửi thêm STREAM bytes trên stream 4 ngay được không?

**Tình huống M.** QUIC `MAX_STREAM_DATA` còn nhiều ở mỗi stream, nhưng `MAX_DATA` connection đã cạn. Những streams đó có thể gửi thêm dữ liệu mới vượt connection limit không?

**Tình huống N.** HTTP/3 control và QPACK streams thuộc loại bidi request streams hay unidirectional streams? Chúng có tốn QUIC stream credits không?

**Tình huống O.** HTTP/3 HEADERS bị QPACK decoder blocked chờ insert. Tăng `MAX_STREAMS` có tự giải quyết không?

**Tình huống P.** HTTP/3 QUIC packet loss khiến congestion window giảm. Đây là flow control của receiver hay congestion control của transport?

**Tình huống Q.** Trong h2, receiver gửi WINDOW_UPDATE rất sớm dù không đọc/consume body. Điều gì có thể xảy ra với buffering/memory?

**Tình huống R.** Gateway frontend h3 nhưng upstream h2 đã chạm `MAX_CONCURRENT_STREAMS`. Browser có thể chờ dù QUIC frontend còn stream credits không?

**Tình huống S.** Một CDN trả cache HIT cho `GET /v1/products/42`. Có bắt buộc tiêu tốn stream slot upstream tới origin cho request đó không?

**Tình huống T.** Origin trả `304 Not Modified`. Body có JSON không? Cơ chế này giúp tải data như thế nào?

**Tình huống U.** Client theo `308` sang URL mới. Có tạo HTTP request khác không và nó có thể cần stream slot không?

**Tình huống V.** Hai GET cùng URL nhưng `Accept-Language` là `vi` và `en`. Flow control có tự biết chọn representation hay cần HTTP negotiation/`Vary`?

**Tình huống W.** Gateway trả `429 Too Many Requests`. Có thể kết luận đó là QUIC `MAX_STREAMS` limit không?

**Tình huống X.** Client nhận `:status=200` rồi QUIC stream reset trước FIN với body thiếu. Có thể coi response hoàn chỉnh không?

**Tình huống Y.** Java `BodyHandlers.ofInputStream` có thể giúp tránh gom một download lớn vào RAM như thế nào? Có phải mỗi `read(8192)` chắc chắn tạo đúng một WINDOW_UPDATE?

**Tình huống Z.** Client POST đơn hàng, origin commit rồi response bị mất do timeout/network. Có được retry POST chỉ vì flow control đã được bật không?

**Tình huống AA.** Server có nhiều HTTP/2 stream slots nhưng DB pool chỉ có một connection, các handlers phải queue. Tăng stream slots có chữa đúng nguyên nhân không?

**Tình huống AB.** Một QUIC connection cần HTTP/3 control/QPACK uni streams nhưng `MAX_STREAMS uni` quá thấp. Điều gì có thể xảy ra?

**Tình huống AC.** Server thấy active H2 streams nhỏ hơn limit nhưng response DATA đứng. Nêu ít nhất bốn nguyên nhân khác ngoài concurrency slot.

**Tình huống AD.** Ở môi trường bandwidth 100 Mbit/s, RTT 50 ms, BDP khoảng 625 KB. Có được kết luận luôn phải đặt flow-control window 625 KB và không kiểm tra memory không?

### Gợi ý đáp án

1. **A:** Thiếu **HTTP/2 concurrent stream slot**, không phải thiếu connection DATA window.
2. **B:** Không. Connection window = 0 chặn DATA dù stream còn credit.
3. **C:** Chưa. Stream 3 window vẫn = 0; cần `WINDOW_UPDATE stream 3`.
4. **D:** Tăng **stream-3 flow-control window**, không cấp slot hoặc connection credit.
5. **E:** Không. Initial stream window setting khác connection WINDOW_UPDATE.
6. **F:** Không. Gửi tiếp khi receiver cấp thêm WINDOW_UPDATE và tôn trọng frame/window limits.
7. **G:** Toàn DATA frame payload, kể cả padding theo quy tắc, không chỉ JSON bytes.
8. **H:** Không. Body chưa được consume/closed; stream có thể vẫn active và flow blocked.
9. **I:** Chưa. Client đã half-close chiều request, còn chiều response có thể đang mở.
10. **J:** Không. TCP loss/HOL, congestion, flow control hoặc backend cũng có thể gây chậm.
11. **K:** Không. MAX_STREAMS giới hạn số streams được khởi tạo; cần peer tăng quota phù hợp.
12. **L:** Không. Stream-level limit phải tăng.
13. **M:** Không. Connection-level limit cũng bắt buộc.
14. **N:** Unidirectional streams; chúng dùng QUIC uni stream credits và stream data flow control.
15. **O:** Không. Thiếu QPACK dynamic insert là nguyên nhân khác, không phải stream-opening credits.
16. **P:** Congestion control của transport, không phải receiver-advertised flow-control limit.
17. **Q:** Receiver có thể bị ngập buffer/memory vì credit được cấp trước khi có capacity thực.
18. **R:** Có. Mỗi hop có connection/stream limits riêng.
19. **S:** Không. CDN HIT có thể trả mà không gọi origin, nên không cần upstream stream.
20. **T:** `304` không có body; cache dùng representation đã lưu, giảm body bytes truyền.
21. **U:** Có. Redirect tạo request mới, có thể cần stream/connection mới tùy origin/policy.
22. **V:** HTTP semantics của `Accept-Language`/`Vary` chọn representation/cache variant; flow control không chọn media/ngôn ngữ.
23. **W:** Không. `429` là HTTP quota/rate-limit response, không phải QUIC MAX_STREAMS frame.
24. **X:** Không. Status 200 không chứng minh body hoàn chỉnh; kiểm tra FIN/length/integrity.
25. **Y:** Đọc theo lô, bounded memory và đóng stream khi xong; HTTP stack có buffering nên không có mapping 1:1 read ↔ WINDOW_UPDATE.
26. **Z:** Không. POST không idempotent mặc định; cần key được server hỗ trợ hoặc đối soát transaction.
27. **AA:** Không trực tiếp. Bottleneck là DB pool/queue, nâng concurrency có thể làm queue tệ hơn.
28. **AB:** Không mở đủ control/QPACK streams, có thể gây HTTP/3 protocol/connection issue.
29. **AC:** Hết stream/connection flow windows, TCP loss/HOL, congestion, client đọc body chậm, gateway queue hoặc backend chưa tạo body.
30. **AD:** Không. BDP là gợi ý định lượng; cần đo RTT/loss, actual throughput, memory, số streams/connections và auto-tuning.

---

**Ghi nhớ:** **Giới hạn số luồng đồng thời** trả lời *“được mở/duy trì bao nhiêu streams?”*, còn **điều khiển luồng** trả lời *“stream đã mở còn được gửi bao nhiêu bytes?”*. Trong **HTTP/2**, `SETTINGS_MAX_CONCURRENT_STREAMS` giới hạn active streams, còn **per-stream/connection DATA windows** được điều chỉnh bằng `SETTINGS_INITIAL_WINDOW_SIZE` và `WINDOW_UPDATE`; flow control **chỉ áp DATA frames**. Trong **HTTP/3**, QUIC dùng **`MAX_STREAMS` để cấp credit khởi tạo streams** và **`MAX_STREAM_DATA`/`MAX_DATA` cho QUIC STREAM bytes**, gồm HTTP/3 headers/body/control/QPACK streams; không dùng HTTP/2 WINDOW_UPDATE. Cả hai vẫn chịu **congestion control, queueing, backend capacity và HTTP semantics**. Khi request chậm, hãy xác minh **đã mở stream chưa, đã gửi HEADERS chưa, credit nào cạn, chiều truyền nào, protocol ở chặng nào, body đã được tiêu thụ/hoàn chỉnh chưa và nghiệp vụ có thể đã commit chưa** trước khi tăng limits hoặc retry.
