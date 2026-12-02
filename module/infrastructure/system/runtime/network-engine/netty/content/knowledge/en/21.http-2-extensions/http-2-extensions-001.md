# Connection, stream và frame trong HTTP/2

> **Chương:** HTTP/2 và mở rộng  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — xây dựng client/server mạng bất đồng bộ bằng Netty, hiểu EventLoop, Channel, pipeline handler, codec và transport TCP/UDP; thực hành quản lý ByteBuf, reference counting, backpressure, TLS, kiểm thử EmbeddedChannel và tránh chặn EventLoop.

HTTP/2 giữ nguyên nhiều khái niệm HTTP quen thuộc như phương thức `GET`, mã trạng thái `200`, header fields và body, nhưng thay cách trao đổi chúng trên kết nối. Thay vì gửi một HTTP/1.1 message dưới dạng các dòng text liên tục, HTTP/2 sử dụng **binary framing**, trong đó nhiều **stream** độc lập được ghép chung trên một **connection** TCP/TLS. Mỗi stream được tạo bởi chuỗi các **frame** có cùng stream ID.

Ba khái niệm dễ nhầm này có mức sống và phạm vi khác nhau:

- **Connection:** Một kênh vận chuyển HTTP/2 giữa hai endpoint, thường là một TCP connection có TLS. Connection có SETTINGS, HPACK state, connection-level flow-control window và nhiều streams.
- **Stream:** Một chuỗi frame logic **hai chiều**, mang một request/response exchange hoặc phần việc do protocol xác định. Stream có ID, lifecycle, timeout, flow-control window và state riêng.
- **Frame:** Một đơn vị binary của HTTP/2, gồm header cố định 9 byte và payload tùy loại. Frame có thể phục vụ một stream (HEADERS/DATA/RST_STREAM) hoặc toàn connection (SETTINGS/PING/GOAWAY).

Hiểu đúng ranh giới này là nền tảng để cấu hình `Http2FrameCodec`, `Http2MultiplexHandler`, `Http2StreamChannel` trong Netty, xây handler không block EventLoop và tránh trộn response giữa nhiều request đồng thời.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả chính xác quan hệ một connection – nhiều streams – nhiều frames trong HTTP/2.
2. So sánh HTTP/2 multiplexing với HTTP/1.1 keep-alive và pipelining.
3. Đọc header binary 9 byte của một HTTP/2 frame, xác định length, type, flags và stream ID.
4. Phân biệt frame có stream ID bằng 0 với frame thuộc một stream cụ thể.
5. Hiểu client-initiated stream IDs lẻ, server-initiated stream IDs chẵn và quy tắc không tái sử dụng ID.
6. Giải thích các trạng thái idle, open, half-closed, reserved và closed.
7. Hiểu HEADERS, DATA, CONTINUATION và ý nghĩa END_HEADERS khác END_STREAM.
8. Biết HTTP/2 dùng HPACK để mã hóa header blocks và không dùng HTTP/1.1 chunked transfer coding.
9. Hiểu hai tầng flow control: stream window và connection window; phân biệt với TCP flow control.
10. Phân biệt SETTINGS_MAX_CONCURRENT_STREAMS, SETTINGS_INITIAL_WINDOW_SIZE và SETTINGS_MAX_FRAME_SIZE.
11. Hiểu PING, RST_STREAM, GOAWAY và cách chúng ảnh hưởng tới retry, shutdown.
12. Xây HTTP/2 h2c prior-knowledge server bằng `Http2FrameCodecBuilder` + `Http2MultiplexHandler`.
13. Mở outbound stream từ client bằng `Http2StreamChannelBootstrap`.
14. Dùng `Http2HeadersFrame`/`Http2DataFrame` đúng ownership và end-of-stream semantics.
15. Thiết kế hạn mức bộ nhớ, in-flight streams, timeout, backpressure và chống lạm dụng.
16. Kiểm thử stream handler với `EmbeddedChannel` và nêu rõ cần thêm integration test cho wire protocol, TLS ALPN và multiplexing.

## 2. Sơ đồ tổng quan: một connection, nhiều streams

```text
                         HTTP/2 CONNECTION
               TCP socket (+ TLS trong triển khai HTTPS)
      ┌───────────────────────────────────────────────────┐
      │  Connection state: SETTINGS, HPACK, flow window   │
      │                                                   │
      │  Stream 1: HEADERS → DATA → DATA(END_STREAM)       │
      │  Stream 3: HEADERS(END_STREAM) ← HEADERS → DATA    │
      │  Stream 5: HEADERS → DATA ← HEADERS → DATA         │
      │                                                   │
      │  Các frame của các stream có thể xen kẽ trên wire │
      └───────────────────────────────────────────────────┘
```

Có thể gửi request A (stream 1), B (stream 3), C (stream 5) trước khi nhận đầy đủ response A. Khi server hoàn tất B trước A, các frame response của B được gắn đúng stream ID 3. Client không cần giả định “response tiếp theo là response của request đầu tiên”.

### Những gì dùng chung trên connection

- TCP socket, địa chỉ local/remote, TLS session và cipher suite;
- Hệ thống EventLoop và pipeline của Channel vật lý;
- Connection preface, SETTINGS và GOAWAY lifecycle;
- HPACK compression context theo chiều truyền;
- Connection-level flow-control window;
- Bộ nhớ/queue outbound và giới hạn tài nguyên của một connection.

### Những gì thuộc mỗi stream

- Stream ID và state machine;
- HEADERS/DATA của request và response đó;
- Trạng thái end-of-stream từng hướng;
- Stream-level flow-control window;
- Deadline, cancellation, response aggregator/promise;
- Trong Netty multiplex mode: một child `Http2StreamChannel` với pipeline stream riêng.

**Stream là đơn vị multiplexing của HTTP/2, không phải một TCP socket mới.** Mở 100 streams trên một connection không tương đương tạo 100 TCP sockets.

## 3. HTTP/1.1 và HTTP/2 khác nhau ở đâu?

| Khía cạnh | HTTP/1.1 | HTTP/2 |
| --- | --- | --- |
| Framing | Text start-line/headers + body framing | Binary frames |
| Đơn vị chạy đồng thời | Connection, có pipelining giới hạn | Nhiều streams trong cùng connection |
| Ghép response với request | Thứ tự response trên một connection theo HTTP/1.1 | Stream ID |
| Headers | Text field lines | HPACK-compressed header block |
| Ranh giới kết thúc body | Content-Length, chunked hoặc close-delimited | END_STREAM trên DATA/HEADERS |
| Flow control ứng dụng | Không có HTTP stream window chuẩn | Stream-level và connection-level |
| Lỗi ở một trao đổi | Thường ảnh hưởng socket/pipeline | Có thể reset một stream |
| Server shutdown | Connection close/keep-alive policy | GOAWAY + drain streams |
| TLS | Có hoặc không tùy URI | HTTPS thường đàm phán ALPN h2 |
| TCP head-of-line | Có | Vẫn có **TCP-level HOL** nếu một packet bị mất |

HTTP/2 multiplexing giảm head-of-line blocking do request/response serialization ở tầng HTTP/1.1. Nhưng vì nhiều streams cùng nằm trên **một TCP byte stream**, mất TCP segment vẫn có thể cản dữ liệu phía sau ở tất cả streams đến khi TCP phục hồi. HTTP/2 **không xóa TCP-level head-of-line blocking**.

HTTP/3 giải quyết vấn đề khác bằng nhiều QUIC streams, không phải chỉ “HTTP/2 bật UDP”.

## 4. Connection trong HTTP/2 là gì?

Theo RFC 9113, connection là một transport connection giữa hai endpoint sử dụng HTTP/2. Trong thực tế:

```text
TCP connect
   ↓
TLS handshake (nếu HTTPS), ALPN chọn "h2"
   ↓
HTTP/2 connection preface + SETTINGS
   ↓
Nhiều HEADERS/DATA streams đồng thời
   ↓
GOAWAY / connection close
```

Một connection có thể tồn tại lâu và phục vụ hàng nghìn request **theo thời gian**, nhưng số streams *đang mở đồng thời* bị giới hạn bởi SETTINGS và tài nguyên ứng dụng.

### H2 qua TLS và h2c

- `h2`: HTTP/2 qua TLS, thông thường negotiated bằng ALPN với protocol identifier `"h2"`.
- `h2c`: HTTP/2 không TLS, thường dùng trong môi trường tin cậy/kiểm thử; có cơ chế **prior knowledge** và **HTTP/1.1 Upgrade**.
- Server chỉ hỗ trợ h2c prior knowledge sẽ **không** tự hỗ trợ HTTP/1.1 Upgrade nếu chưa cài codec/upgrade handling tương ứng.
- Dịch vụ public HTTP/2 nên dùng TLS theo yêu cầu bảo mật/triển khai và xác minh certificate/hostname; không đưa h2c demo vào Internet mà không có trust boundary.

### Một TCP Channel nhưng hai cấp pipeline

Trong Netty multiplex mode, parent `SocketChannel` giữ HTTP/2 connection. Stream child channels do `Http2MultiplexHandler` tạo khi stream mới xuất hiện. Đừng cấu hình SSL mới cho **mỗi child stream**: TLS thuộc parent transport connection.

## 5. Connection preface và SETTINGS đầu tiên

Với HTTP/2, client gửi connection preface có chuỗi bytes xác định:

```text
PRI * HTTP/2.0\r\n\r\nSM\r\n\r\n
```

Đây là **24 octets**, không phải một HTTP/1.1 request hợp lệ cần xử lý như ứng dụng thông thường. Theo preface, client gửi một SETTINGS frame; server gửi SETTINGS frame của mình làm phần đầu connection preface phía server.

### Hai nguyên tắc

1. Connection preface/SETTINGS là việc của HTTP/2 codec, **không** do business handler tự ghép string rồi `writeAndFlush` nếu đã dùng Netty codec.
2. SETTINGS **đi theo từng chiều**: các tham số mỗi endpoint công bố thường mô tả giới hạn/khả năng khi endpoint ấy **nhận** frame/streams; hai phía không nhất thiết dùng cùng giá trị.

Ví dụ server công bố `SETTINGS_MAX_CONCURRENT_STREAMS=100` nghĩa là **client không nên mở hơn 100 streams đang active đồng thời tới server** theo quy tắc SETTINGS; nó không có nghĩa server được phép mở tùy ý 1000 streams tới client.

## 6. Frame: đơn vị binary cơ bản

Mỗi HTTP/2 frame có **header đúng 9 byte** (72 bit), tiếp theo là payload có độ dài được header khai báo.

```text
  0                   1                   2                   3
  +-----------------------------------------------+---------------+
  | Length (24 bits)                              | Type (8 bits) |
  +---------------+-------------------------------+---------------+
  | Flags (8 bit) | R (1) + Stream ID (31 bits)                    |
  +---------------+-----------------------------------------------+
  | Frame payload (0..Length bytes)                               |
  +---------------------------------------------------------------+
```

| Trường | Kích thước | Ý nghĩa |
| --- | --- | --- |
| `Length` | 24 bit | Số bytes **payload**, không tính header 9 byte |
| `Type` | 8 bit | HEADERS, DATA, SETTINGS, PING... |
| `Flags` | 8 bit | Ý nghĩa phụ thuộc frame type |
| `R` | 1 bit | Reserved bit |
| `Stream Identifier` | 31 bit | Stream ID; `0` dành cho connection-scoped frames |

**Không dùng TCP segmentation để tìm ranh giới frame.** HTTP/2 decoder phải đọc đủ 9-byte header và đúng `Length` payload dù bytes được TCP chia thành các lần nhận bất kỳ.

### Ví dụ frame DATA với 2 bytes payload

Giả sử stream 1 đã được mở trước đó bằng HEADERS. DATA frame với nội dung `OK` và cờ `END_STREAM`:

```text
00 00 02       Length = 2
00             Type = DATA (0x00)
01             Flags = END_STREAM (0x01)
00 00 00 01    Reserved=0, Stream ID=1
4F 4B          Payload = "OK"
```

Đây là **11 bytes trên wire**: 9 bytes header + 2 bytes payload. Nhưng DATA không được tự mở một stream còn ở trạng thái idle; phải có HEADERS hợp lệ trước đó.

### Max frame size

Giá trị khởi đầu của `SETTINGS_MAX_FRAME_SIZE` là **16.384 bytes payload**; receiver có thể quảng bá giá trị từ 16.384 đến 16.777.215 bytes. Một số frame types còn có giới hạn cụ thể chặt hơn; không đặt mọi frame payload là 16 MiB chỉ vì trường length có 24 bit.

## 7. Những frame types thường gặp

| Frame | Type code | Phạm vi | Vai trò |
| --- | --- | --- | --- |
| DATA | `0x0` | Stream | Mang content bytes, chịu flow control |
| HEADERS | `0x1` | Stream | Mở stream hoặc gửi headers/trailers |
| PRIORITY (legacy) | `0x2` | Stream-related | Priority cũ; không nên nhầm với Extensible Priorities |
| RST_STREAM | `0x3` | Stream | Hủy/đóng stream do lỗi hoặc cancellation |
| SETTINGS | `0x4` | Connection, ID 0 | Quảng bá cấu hình, ACK settings |
| PUSH_PROMISE | `0x5` | Stream | Server push (hỗ trợ/triển khai bị giới hạn) |
| PING | `0x6` | Connection, ID 0 | Kiểm tra liveness/RTT, ACK |
| GOAWAY | `0x7` | Connection, ID 0 | Báo ngừng chấp nhận streams mới/drain |
| WINDOW_UPDATE | `0x8` | Stream hoặc connection | Bổ sung flow-control credit |
| CONTINUATION | `0x9` | Stream | Phần tiếp theo của HPACK header block |

HTTP/2 được thiết kế mở rộng bằng frame types/settings mới. Receiver cần theo quy tắc xử lý frame type không biết, thay vì tùy tiện coi tất cả unknown frames là request hỏng.

### Frame type không tự chỉ ra HTTP method

Một HEADERS frame không có nghĩa đây là GET. Method và path nằm trong **HPACK-decoded header fields** như `:method` và `:path`.

## 8. HEADERS và DATA: dựng request/response

Ví dụ request `GET /items` trên stream 1:

```text
Client → Server: HEADERS(stream=1, :method=GET,
                                  :scheme=https,
                                  :authority=api.example,
                                  :path=/items,
                                  END_STREAM=true)
```

GET không body có thể kết thúc request ngay bằng `HEADERS END_STREAM`.

Server trả response theo stream ấy:

```text
Server → Client: HEADERS(stream=1, :status=200, END_STREAM=false)
Server → Client: DATA(stream=1, "part A", END_STREAM=false)
Server → Client: DATA(stream=1, "part B", END_STREAM=true)
```

Ứng dụng client biết response đã xong khi nhận end-of-stream đúng phía response, **không** vì TCP socket đóng.

### Hai cờ hay bị nhầm

- **`END_HEADERS`**: toàn bộ một header block đã được truyền đủ trên HEADERS/CONTINUATION; không có nghĩa body hoặc stream kết thúc.
- **`END_STREAM`**: endpoint phát frame đã gửi hết dữ liệu **ở hướng đó** của stream; vẫn có thể nhận từ peer nếu peer chưa kết thúc hướng ngược.

Ví dụ `HEADERS END_HEADERS` không có `END_STREAM` có thể được theo sau bởi nhiều DATA frames.

## 9. HEADERS, CONTINUATION và HPACK

HTTP/2 không truyền các header lines dưới dạng text HTTP/1.1. Nó dùng **HPACK** (RFC 7541) để mã hóa header field section thành binary header block, có thể tham chiếu bảng tĩnh/động.

Một header block quá lớn để vừa một frame có thể được chia:

```text
HEADERS(stream 1, END_HEADERS=0)
CONTINUATION(stream 1, END_HEADERS=0)
CONTINUATION(stream 1, END_HEADERS=1)
```

Những frame CONTINUATION này phục vụ **cùng một header block**. Không tùy tiện xen frame của stream 3 giữa một HEADERS và chuỗi CONTINUATION chưa kết thúc. Quy tắc này bảo vệ decoder state HPACK khỏi không nhất quán.

### HPACK state có phạm vi connection

- Dynamic table được duy trì theo **mỗi hướng mã hóa/giải mã** của một connection.
- Nhiều streams cùng connection có thể làm thay đổi state compression liên quan.
- Application không được tái sử dụng HPACK decoder state giữa hai connection độc lập.
- Header size phải giới hạn theo **độ dài sau giải nén**, không chỉ theo số bytes wire.
- Không log cookie/authorization hoặc nhầm header compression với encryption.

Netty `Http2HeadersFrame` cung cấp **danh sách headers đã decode**; application child-stream handler không phải tự parse CONTINUATION hoặc HPACK.

## 10. Pseudo-header fields và HTTP semantics

HTTP/2 dùng pseudo-headers bắt đầu bằng dấu hai chấm:

| Field | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `:method` | HTTP method | `GET` |
| `:scheme` | URI scheme | `https` |
| `:authority` | Authority/host | `api.example.net` |
| `:path` | Path + query | `/items?page=1` |
| `:status` | Mã response | `200` |

Các pseudo-headers phải đứng trước regular header fields trong field section. Header names dùng lowercase. Những header hop-by-hop như `connection` và `transfer-encoding` không được dùng như HTTP/1.1; `TE` trong HTTP/2 chỉ có trường hợp giá trị `trailers` theo quy định.

### HTTP/2 không dùng Transfer-Encoding: chunked

Một response có thể có nhiều DATA frames, nhưng **DATA frames không phải HTTP/1.1 chunks**. Không tự ghi `4\r\nWiki\r\n0\r\n\r\n` lên HTTP/2 DATA payload để “chunk” body, trừ khi đó thật sự là literal application content theo hợp đồng của ứng dụng.

HTTP/2 biết body kết thúc qua `END_STREAM`. `Content-Length` vẫn có thể hiện diện như metadata về số octets content và phải nhất quán với tổng DATA content khi được gửi, nhưng không làm khung dữ liệu TCP/HTTP2 hoạt động như HTTP/1.1.

## 11. Stream ID: phạm vi tương quan request/response

Stream ID là số nguyên **31 bit dương** và duy nhất trong một HTTP/2 connection:

- Client-initiated streams có ID **lẻ**: 1, 3, 5, ...
- Server-initiated streams có ID **chẵn**: 2, 4, 6, ... (gắn với cơ chế server push/extension, không phải server tự tạo request bất kỳ tới client).
- **Stream ID 0** dành cho frames ở scope connection, không được mở stream 0.
- Endpoint mở stream mới phải dùng ID **lớn hơn các IDs trước đó do endpoint ấy mở hoặc reserve**.
- **Không tái sử dụng** stream ID trong cùng connection sau khi stream closed.
- Khi hết khoảng ID hợp lệ, tạo connection mới để phục vụ thêm streams.

### Stream ID khác request ID của custom RPC

Trong HTTP/2, stream ID đủ để tách response A/B trên một connection. Nhưng một HTTP business request vẫn có thể cần request/correlation ID riêng để trace qua proxies/services hoặc idempotency key để retry an toàn.

Đặc biệt, sau reconnect, stream 1 trên connection mới **khác** stream 1 trên connection cũ. Nếu dùng global pending map, khóa phải bao gồm connection identity hoặc sử dụng child-channel per-stream state.

## 12. Stream lifecycle: half-closed rất quan trọng

HTTP/2 stream là hai chiều. Khi một phía gửi `END_STREAM`, **chỉ hướng gửi của phía đó** kết thúc. Phía kia vẫn có thể gửi response.

```text
idle
  └─ HEADERS ──► open
                 ├─ local END_STREAM ──► half-closed (local)
                 ├─ remote END_STREAM ─► half-closed (remote)
                 └─ RST_STREAM ───────► closed

half-closed(local)  ─ remote END_STREAM ─► closed
half-closed(remote) ─ local END_STREAM  ─► closed

PUSH_PROMISE (nếu hỗ trợ):
idle → reserved(local/remote) → half-closed → closed
```

### Trạng thái phổ biến

| State | Ý nghĩa | Ứng dụng cần chú ý |
| --- | --- | --- |
| Idle | Chưa có stream HEADERS/PUSH_PROMISE hợp lệ | DATA không được tự mở stream |
| Reserved (local/remote) | Stream được reserve theo push | Không dùng cho GET bình thường |
| Open | Hai hướng có thể gửi frame hợp lệ | Quản lý in-flight body + response |
| Half-closed (local) | Ta đã kết thúc gửi | Vẫn nhận peer response |
| Half-closed (remote) | Peer đã kết thúc gửi | Ta có thể còn phải trả response |
| Closed | Cả hai hướng xong hoặc reset | Dọn stream state/promise/timer |

Ở phía client, request GET không body thường gửi `HEADERS END_STREAM` và chuyển về **half-closed (local)** nhưng vẫn chờ response. Nếu code đóng toàn bộ parent TCP Channel ngay khi request END_STREAM, tất cả responses có thể bị mất.

## 13. Multiplexing: frames của các streams có thể xen nhau

Ví dụ:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: HEADERS stream 1 GET /slow END_STREAM
    C->>S: HEADERS stream 3 GET /fast END_STREAM
    C->>S: HEADERS stream 5 GET /other END_STREAM
    S-->>C: HEADERS stream 3 :status 200
    S-->>C: DATA stream 3 END_STREAM
    S-->>C: HEADERS stream 1 :status 200
    S-->>C: HEADERS stream 5 :status 200
    S-->>C: DATA stream 5 END_STREAM
    S-->>C: DATA stream 1 part A
    S-->>C: DATA stream 1 part B END_STREAM
```

Các frame xen kẽ nhưng **trật tự trong từng stream** vẫn có ý nghĩa. Client nhận response stream 3 trước stream 1 là hoàn toàn hợp lệ.

### Không phải mọi frame đều xen kẽ tùy ý

- HEADERS + chuỗi CONTINUATION phải bảo toàn quy tắc field-section completion.
- Điều kiện flow control có thể tạm ngừng DATA ở stream này.
- Stream reset/closed không được tiếp tục gửi DATA tùy tiện.
- Connection-level frames như SETTINGS/PING ảnh hưởng toàn connection.

Đừng trộn body bytes của streams khác nhau vào một `ByteBuf` ứng dụng mà không có thông tin stream identity.

## 14. Flow control: hai cửa sổ tín dụng đồng thời

HTTP/2 có **flow control ở hai cấp** cho DATA frames:

1. **Per-stream flow-control window:** receiver cho phép sender gửi bao nhiêu bytes DATA trên một stream.
2. **Per-connection flow-control window:** tổng DATA bytes được phép gửi trên toàn connection.

Một DATA frame cần còn credit ở cả hai cửa sổ. Quy tắc này là **một lớp bổ sung** trên TCP flow control, không thay thế TCP congestion control.

```text
Connection window = 65,535 bytes
    ├── Stream 1 window = 65,535
    ├── Stream 3 window = 65,535
    └── Stream 5 window = 65,535

Sender phải tuân thủ cả connection + stream windows.
Một stream còn credit không có nghĩa connection còn credit.
```

### Những con số mặc định

- Cửa sổ khởi tạo cho stream mới: **65.535 octets**.
- Cửa sổ khởi tạo cho connection: **65.535 octets**.
- `SETTINGS_INITIAL_WINDOW_SIZE` đổi initial stream window của peer (và ảnh hưởng các active streams theo RFC), **không trực tiếp đổi connection window**.
- Connection window có thể tăng nhờ `WINDOW_UPDATE` với stream ID 0.
- Flow-control window tối đa biểu diễn hiệu lực theo RFC là `2^31-1`; invalid updates dẫn tới lỗi.

### Chỉ DATA chịu HTTP/2 flow control

Theo RFC 9113, trong các frame types được đặc tả tại đó, **chỉ DATA** tiêu tốn HTTP/2 flow-control credit; HEADERS/PING/SETTINGS không. Padding của DATA cũng tính vào flow-controlled bytes, không chỉ số bytes ứng dụng nhìn thấy.

Tuy nhiên, HEADERS không tiêu tốn flow window **không** có nghĩa có thể gửi header vô hạn: còn các giới hạn size, compression, buffers và CPU.

## 15. WINDOW_UPDATE và backpressure ứng dụng

Khi receiver đã tiêu thụ DATA và sẵn sàng nhận thêm, nó cấp credit bằng `WINDOW_UPDATE`. Receiver có thể cập nhật window cho một stream hoặc cho cả connection.

### Vì sao backpressure không thể chỉ dựa vào TCP

Nếu một service nhận 100 streams và giữ toàn bộ DATA chunks trong RAM, nó có thể OOM dù transport còn hoạt động bình thường. Cần:

- Giới hạn số streams đồng thời và bytes đang giữ;
- Bound queue cho disk/worker processing;
- Chỉ báo tiêu thụ dữ liệu theo cơ chế flow-control của codec khi dữ liệu thực sự được chấp nhận;
- Dùng child `Channel.isWritable()` như một tín hiệu, không phải toàn bộ flow-control policy;
- Không chặn EventLoop bằng I/O, blocking database hoặc `Future.sync()`.

### Netty có nhiều mức API

Ở cấp thấp `Http2FrameCodec`, việc trả inbound flow-control credit có API/contract riêng như `Http2WindowUpdateFrame`. Khi dùng `Http2MultiplexHandler`, codec điều phối child streams và writability ở cấp stream; hãy kiểm tra đúng version Netty và không viết thêm WINDOW_UPDATE tùy tiện khi API tầng cao đã quản lý credit, tránh đếm hai lần.

**Lưu ý tài liệu Netty:** Child stream writability phản ánh remote stream flow control, nhưng **không tự biểu diễn toàn bộ connection-level window**. Nếu bỏ qua writability, ứng dụng có thể tạo outbound queue lớn trên parent.

## 16. SETTINGS_MAX_CONCURRENT_STREAMS khác flow-control window

Hai giới hạn thường bị nhầm:

| Giới hạn | Đếm theo | Ví dụ ảnh hưởng |
| --- | --- | --- |
| `SETTINGS_MAX_CONCURRENT_STREAMS` | Số stream đang active | Không thể mở thêm streams khi đã đạt ngưỡng |
| `SETTINGS_INITIAL_WINDOW_SIZE` | Số bytes DATA được gửi trước khi được credit thêm trên mỗi stream | Stream lớn có thể pause giữa body |
| Connection window | Số bytes DATA tổng đang flow-controlled | Nhiều streams cùng cạnh tranh credit |
| `SETTINGS_MAX_FRAME_SIZE` | Payload bytes của mỗi frame | Một body lớn cần nhiều DATA frames |
| `SETTINGS_MAX_HEADER_LIST_SIZE` | Kích thước header field section chưa nén được quảng bá theo chính sách | Giảm rủi ro header bloat |
| Application pending quota | Số request/bytes/CPU tasks của service | Chặn OOM dù SETTINGS vẫn còn chỗ |

`SETTINGS_MAX_CONCURRENT_STREAMS=100` **không** nghĩa có 100 TCP sockets hay 100 threads. Stream có thể vẫn dùng chung một parent EventLoop, dù application offload work sang worker pool.

### Khi peer giới hạn streams

Ứng dụng cần queue hoặc reject việc mở streams mới theo một policy bounded. Netty `Http2FrameCodecBuilder.encoderEnforceMaxConcurrentStreams(boolean)` có tùy chọn buffer outbound streams trong điều kiện nhất định, nhưng **buffer không đồng nghĩa không giới hạn**: cần deadline, quota và xử lý GOAWAY/connection close.

## 17. SETTINGS, PING, GOAWAY và RST_STREAM

| Control frame | Phạm vi | Hành vi quan trọng |
| --- | --- | --- |
| SETTINGS | Connection | Quảng bá thay đổi cấu hình; peer ACK |
| PING | Connection | 8-byte opaque payload, tùy flag ACK; đo liveness/RTT |
| WINDOW_UPDATE | Connection hoặc stream | Cấp credit mới |
| RST_STREAM | Stream | Reset một stream; connection khác streams có thể tiếp tục |
| GOAWAY | Connection | Báo kết thúc/drain, ngăn mở streams mới trên connection đó |

### SETTINGS là theo chiều

Mỗi bên công bố settings của chính mình. Nếu client nhận `SETTINGS_MAX_FRAME_SIZE=32768` từ server, client có thể gửi frame payload đến server với giới hạn phù hợp giá trị đã nhận; chiều ngược vẫn theo settings mà client đã quảng bá.

SETTINGS ACK xác nhận đã tiếp nhận/áp dụng settings, **không** phải ACK của một business request.

### PING không thay application readiness

PING có thể cho biết peer HTTP/2 stack còn phản hồi và giúp đo RTT, nhưng không chứng minh backend database hoặc business dependency khỏe. Dùng health checks cấp ứng dụng theo nhu cầu riêng; tránh ping quá dày gây tải.

## 18. RST_STREAM: lỗi cục bộ không buộc đóng cả TCP

Giả sử request A trên stream 1 bị cancel vì client không cần kết quả nữa. Client có thể gửi `RST_STREAM` cho stream 1, trong khi stream 3 và 5 tiếp tục.

```text
Connection X
    Stream 1 ── RST_STREAM (CANCEL) ──► closed
    Stream 3 ── HEADERS / DATA ───────► vẫn hoạt động
    Stream 5 ── HEADERS / DATA ───────► vẫn hoạt động
```

**Không gọi `parentChannel.close()` chỉ vì một stream timeout** nếu protocol/connection còn khỏe. Với Netty child stream, cancellation/failure thường phải gắn vào đúng child stream hoặc `Http2ResetFrame`, không nhầm parent Channel với một request.

### RST_STREAM không đảo ngược side effect

Server có thể đã nhận request và bắt đầu nghiệp vụ trước khi RST_STREAM đến. Reset stream không bảo đảm rollback. Với POST/side-effect, retry phải có idempotency key/semantics rõ.

### Lỗi stream vs lỗi connection

- Stream-level: một stream vi phạm protocol, canceled, refused; cố gắng reset đúng stream.
- Connection-level: HTTP/2 preface/frame serialization/HPACK/flow-control state hỏng nghiêm trọng; có thể cần GOAWAY và đóng connection.

Netty codec sẽ xử lý nhiều protocol errors; business handler không nên tự “nuốt” lỗi framing và tái sử dụng connection đã mất đồng bộ.

## 19. GOAWAY: drain trước khi đóng connection

`GOAWAY` chứa **last-stream-id**: stream ID cao nhất do peer mở mà sender **đã hoặc có thể đã xử lý**. Nó cho phép bên nhận xác định streams mới hơn last-stream-id chưa bị xử lý, từ đó có thể retry an toàn hơn theo protocol.

Nhưng các streams có ID **nhỏ hơn hoặc bằng** last-stream-id **có thể đã có side effects**, nên không tự động retry non-idempotent business operations.

### Quy trình shutdown hợp lý

1. Ngừng nhận/tạo new streams trên connection đang drain.
2. Phát GOAWAY phù hợp (Netty codec/graceful shutdown policy).
3. Cho streams đã được chấp nhận tiếp tục đến deadline.
4. Fail/cancel streams quá thời gian; không giữ ByteBuf/promise vô hạn.
5. Đóng parent Channel khi không còn active streams hoặc hết bounded shutdown deadline.
6. Tạo connection mới cho các request mới, không mở thêm stream trên connection đã GOAWAY.

### Retry và GOAWAY không phải “an toàn mọi POST”

Stream ID lớn hơn last-stream-id có bảo đảm mạnh hơn về việc phía gửi GOAWAY chưa xử lý stream đó. Nhưng với mọi request khác (đặc biệt đã có side effect), chỉ retry khi operation idempotent hoặc có idempotency key và dedup/transaction semantics thích hợp.

## 20. Header compression, ưu tiên và giới hạn tài nguyên

### HPACK

HPACK giảm lặp header fields nhờ bảng tĩnh/động, nhưng dùng state theo connection, nên **không thể decode header blocks tùy tiện không theo đúng thứ tự wire**. Compression có thể tiết kiệm bandwidth nhưng gây thêm chi phí CPU/memory và các lưu ý về dữ liệu nhạy cảm.

### Priority

HTTP/2 có cơ chế PRIORITY cũ và có các mở rộng về ưu tiên (ví dụ Extensible Priorities theo RFC 9218). Không hiểu “stream ID thấp hơn” là luôn được xử lý trước. Scheduling thực tế phụ thuộc implementation và chính sách server; priority không phải bảo đảm latency/SLA.

### Giới hạn phòng DoS

- Max concurrent streams;
- Max header list size **sau khi giải nén**;
- Max frame size và decoding checks;
- Max body bytes mỗi stream và tổng bytes in-flight;
- Max connection count per source/tenant;
- Bounded producer/worker queues và EventLoop CPU budget;
- Chặn quá nhiều PING/SETTINGS/RESET/empty DATA gây tải;
- Timeout header/body/stream deadline, idle và graceful close.

Một connection có thể có nhiều streams, nên giới hạn theo **connection** chưa đủ để ngăn một peer giữ quá nhiều state.

## 21. Netty 4.x: parent pipeline và child stream pipeline

Netty cung cấp hai abstraction phối hợp:

- `Http2FrameCodec`: parse/encode HTTP/2 frames, xử lý protocol state.
- `Http2MultiplexHandler`: tạo `Http2StreamChannel` child cho từng stream.
- `Http2StreamChannelBootstrap`: mở một outbound child stream từ phía client.
- `Http2HeadersFrame` / `Http2DataFrame`: các objects truyền qua child stream pipeline.
- `Http2StreamFrameToHttpObjectCodec`: adapter khi muốn xử lý từng stream bằng kiểu `HttpObject` quen thuộc.

### Parent pipeline

```java
ch.pipeline()
  // .addLast("ssl", sslHandler) nếu HTTPS/h2.
  .addLast("h2FrameCodec",
      Http2FrameCodecBuilder.forServer().build())
  .addLast("h2Multiplex", new Http2MultiplexHandler(
      new ChannelInitializer<Channel>() {
          @Override
          protected void initChannel(Channel stream) {
              stream.pipeline().addLast(new H2StreamHandler());
          }
      }));
```

### Child pipeline

```text
SocketChannel (parent)
  ├─ [SslHandler nếu h2/TLS]
  ├─ [Http2FrameCodec]
  └─ [Http2MultiplexHandler]
       ├─ Http2StreamChannel stream 1 → H2StreamHandler
       ├─ Http2StreamChannel stream 3 → H2StreamHandler
       └─ Http2StreamChannel stream 5 → H2StreamHandler
```

Một child Channel **không** là TCP socket riêng. Child thường dùng EventLoop của parent và có writability semantics theo stream.

### Lưu ý API

- `Http2MultiplexCodec`/`Http2MultiplexCodecBuilder` đã deprecated trong các bản Netty 4.1 mới; ưu tiên `Http2FrameCodecBuilder` + `Http2MultiplexHandler`.
- Child channel trở thành `active` khi đăng ký EventLoop, **không đồng nghĩa stream HTTP/2 đã mở thành công**; stream chỉ trở nên active theo HTTP/2 khi HEADERS được gửi/nhận hợp lệ.
- Outbound trên child phải là `Http2StreamFrame` hoặc đi qua adapter đúng kiểu; không gửi raw `ByteBuf` trực tiếp tới đầu pipeline của child và mong tự biến thành DATA frame.

## 22. Ví dụ server h2c prior-knowledge bằng Netty 4.1

Ví dụ server HTTP/2 **không TLS** để thấy parent/child rõ ràng. Server phục vụ `GET /hello` và trả `200` cùng body `Hello over HTTP/2`; request khác trả 404. Demo chỉ chấp nhận GET không body (`HEADERS END_STREAM`); yêu cầu có body bị reset stream.

**File:** `H2PriorKnowledgeServer.java`, yêu cầu Netty 4.1.x và JDK 8+.

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.Unpooled;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.http2.DefaultHttp2DataFrame;
import io.netty.handler.codec.http2.DefaultHttp2Headers;
import io.netty.handler.codec.http2.DefaultHttp2HeadersFrame;
import io.netty.handler.codec.http2.DefaultHttp2ResetFrame;
import io.netty.handler.codec.http2.Http2DataFrame;
import io.netty.handler.codec.http2.Http2Error;
import io.netty.handler.codec.http2.Http2FrameCodecBuilder;
import io.netty.handler.codec.http2.Http2Headers;
import io.netty.handler.codec.http2.Http2HeadersFrame;
import io.netty.handler.codec.http2.Http2MultiplexHandler;
import io.netty.handler.codec.http2.Http2ResetFrame;
import io.netty.handler.codec.http2.Http2Settings;
import io.netty.handler.codec.http2.Http2StreamFrame;

import java.nio.charset.StandardCharsets;

public final class H2PriorKnowledgeServer {

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup worker = new NioEventLoopGroup();

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, worker)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        Http2Settings settings = new Http2Settings()
                            .maxConcurrentStreams(100)
                            .initialWindowSize(65_535)
                            .maxHeaderListSize(8 * 1024);

                        ch.pipeline().addLast("frameCodec",
                            Http2FrameCodecBuilder.forServer()
                                .initialSettings(settings)
                                .build());

                        ch.pipeline().addLast("multiplex",
                            new Http2MultiplexHandler(
                                new ChannelInitializer<Channel>() {
                                    @Override
                                    protected void initChannel(Channel stream) {
                                        stream.pipeline().addLast(
                                            "app", new HelloStreamHandler());
                                    }
                                }));
                    }
                });

            Channel server = bootstrap.bind(8080).sync().channel();
            System.out.println("h2c prior-knowledge on :8080");
            server.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            worker.shutdownGracefully().sync();
        }
    }

    // Một instance per child stream, KHÔNG per parent connection.
    static final class HelloStreamHandler
            extends SimpleChannelInboundHandler<Http2StreamFrame> {

        private boolean receivedRequestHeaders;

        @Override
        protected void channelRead0(ChannelHandlerContext ctx,
                                    Http2StreamFrame frame) {
            if (frame instanceof Http2HeadersFrame) {
                Http2HeadersFrame headersFrame =
                    (Http2HeadersFrame) frame;

                if (receivedRequestHeaders) {
                    ctx.writeAndFlush(new DefaultHttp2ResetFrame(
                        Http2Error.PROTOCOL_ERROR));
                    return;
                }
                receivedRequestHeaders = true;

                // Demo chỉ nhận request không có body.
                if (!headersFrame.isEndStream()) {
                    ctx.writeAndFlush(new DefaultHttp2ResetFrame(
                        Http2Error.CANCEL));
                    return;
                }

                Http2Headers request = headersFrame.headers();
                CharSequence method = request.method();
                CharSequence path = request.path();

                if (method != null && path != null
                    && "GET".contentEquals(method)
                    && "/hello".contentEquals(path)) {
                    sendText(ctx, "200", "Hello over HTTP/2");
                } else {
                    sendText(ctx, "404", "Not Found");
                }
            } else if (frame instanceof Http2DataFrame) {
                // Demo không có request-body reader.
                // Không chuyển DATA vào handler khác vô tội vạ.
                ctx.writeAndFlush(new DefaultHttp2ResetFrame(
                    Http2Error.CANCEL));
            } else if (frame instanceof Http2ResetFrame) {
                // Peer đã reset; dọn per-stream application state.
            }
            // SimpleChannelInboundHandler auto-release DATA ByteBuf.
        }

        private static void sendText(ChannelHandlerContext ctx,
                                     String status,
                                     String body) {
            Http2Headers headers = new DefaultHttp2Headers()
                .status(status);
            headers.add("content-type", "text/plain; charset=utf-8");

            // Chưa END_STREAM: còn một DATA frame phía sau.
            ctx.write(new DefaultHttp2HeadersFrame(headers, false));

            ChannelFuture sent = ctx.writeAndFlush(
                new DefaultHttp2DataFrame(
                    Unpooled.copiedBuffer(
                        body, StandardCharsets.UTF_8),
                    true)); // END_STREAM ở hướng response.

            sent.addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            // Lỗi riêng stream: đóng child stream.
            cause.printStackTrace();
            ctx.close();
        }
    }
}
```

### Những chỗ quan trọng trong server

1. `ServerBootstrap` tạo một TCP Channel cho mỗi peer.
2. Parent `SocketChannel.pipeline()` chứa `Http2FrameCodec` rồi `Http2MultiplexHandler` theo đúng thứ tự.
3. `initialSettings` quảng bá max concurrent streams và header-list limit mà server muốn áp dụng khi nhận.
4. Khi client mở stream mới hợp lệ, Netty tạo một `Http2StreamChannel` và gọi child initializer.
5. Mỗi child có `HelloStreamHandler` riêng, không chia state của stream A/B.
6. `HEADERS END_STREAM` từ client kết thúc **phía gửi request**, nhưng server vẫn được phép gửi response.
7. `DefaultHttp2HeadersFrame(headers,false)` báo response headers còn body.
8. `DefaultHttp2DataFrame(bytes,true)` phát body và đóng hướng gửi response.
9. Nếu một stream có lỗi, demo gửi RST_STREAM/đóng child mà không cố tình đóng tất cả sibling streams.
10. `SimpleChannelInboundHandler` tự release `Http2DataFrame` inbound sau callback.

### Thử với client hỗ trợ prior-knowledge h2c

```bash
curl --http2-prior-knowledge -v http://127.0.0.1:8080/hello
```

`curl` cần build có hỗ trợ HTTP/2. Lệnh `--http2` thường không tương đương `--http2-prior-knowledge` trên cleartext. Vì server này không có HTTP/1.1 upgrade handler, không gửi HTTP/1.1 thông thường tới cổng 8080.

### Giới hạn chủ đích

- Không có TLS, authentication, graceful GOAWAY shutdown hay application request deadlines.
- Không xử lý streaming request body, trailers hoặc push.
- Không triển khai quotas trên tổng bytes across active streams.
- Không dùng kiểm thử đơn lẻ này làm bằng chứng protection trước HPACK bombs/slow clients.
- Với production, bổ sung observability, timeout, rate limiting, TLS ALPN và bounded offload cho I/O blocking.

## 23. Ví dụ client: mở outbound stream trên parent HTTP/2 connection

Phía client cần phân biệt:

- **Parent Channel:** kết nối TCP đã thiết lập, có client-side frame codec + multiplex handler.
- **Child stream:** được mở qua `Http2StreamChannelBootstrap(parent).open()` rồi gửi HEADERS/DATA trên chính child.

Mỗi outgoing request nên có state/future riêng theo child, không dùng một shared response buffer cho mọi streams.

**File:** `H2PriorKnowledgeClient.java` — demo một request, Netty 4.1.x.

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.handler.codec.http2.DefaultHttp2Headers;
import io.netty.handler.codec.http2.DefaultHttp2HeadersFrame;
import io.netty.handler.codec.http2.Http2DataFrame;
import io.netty.handler.codec.http2.Http2FrameCodecBuilder;
import io.netty.handler.codec.http2.Http2Headers;
import io.netty.handler.codec.http2.Http2HeadersFrame;
import io.netty.handler.codec.http2.Http2MultiplexHandler;
import io.netty.handler.codec.http2.Http2StreamChannel;
import io.netty.handler.codec.http2.Http2StreamChannelBootstrap;
import io.netty.handler.codec.http2.Http2StreamFrame;
import io.netty.util.concurrent.Future;
import io.netty.util.concurrent.FutureListener;

import java.nio.charset.StandardCharsets;

public final class H2PriorKnowledgeClient {
    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup group = new NioEventLoopGroup(1);

        try {
            Channel parent = new Bootstrap()
                .group(group)
                .channel(NioSocketChannel.class)
                .handler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                          .addLast("frameCodec",
                              Http2FrameCodecBuilder.forClient().build())
                          .addLast("multiplex", new Http2MultiplexHandler(
                              new ChannelInitializer<Channel>() {
                                  @Override
                                  protected void initChannel(Channel stream) {
                                      // Demo không sử dụng server push.
                                      stream.close();
                                  }
                              }));
                    }
                })
                .connect("127.0.0.1", 8080)
                .sync()
                .channel();

            Future<Http2StreamChannel> opened =
                new Http2StreamChannelBootstrap(parent)
                    .handler(new ClientResponseHandler(parent))
                    .open();

            opened.addListener(
                (FutureListener<Http2StreamChannel>) done -> {
                    if (!done.isSuccess()) {
                        System.err.println("Open stream failed: " +
                            done.cause());
                        parent.close();
                        return;
                    }

                    Http2StreamChannel stream = done.getNow();
                    Http2Headers headers = new DefaultHttp2Headers()
                        .method("GET")
                        .scheme("http")
                        .authority("127.0.0.1:8080")
                        .path("/hello");

                    // END_STREAM=true: request GET không có body.
                    stream.writeAndFlush(
                        new DefaultHttp2HeadersFrame(headers, true))
                        .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
                });

            // Main đợi demo kết thúc; không block EventLoop.
            parent.closeFuture().sync();
        } finally {
            group.shutdownGracefully().sync();
        }
    }

    static final class ClientResponseHandler
            extends SimpleChannelInboundHandler<Http2StreamFrame> {

        private final Channel parent;

        ClientResponseHandler(Channel parent) {
            this.parent = parent;
        }

        @Override
        protected void channelRead0(ChannelHandlerContext ctx,
                                    Http2StreamFrame frame) {
            if (frame instanceof Http2HeadersFrame) {
                Http2HeadersFrame h = (Http2HeadersFrame) frame;
                System.out.println("status=" + h.headers().status());
                if (h.isEndStream()) {
                    finish(ctx);
                }
            } else if (frame instanceof Http2DataFrame) {
                Http2DataFrame data = (Http2DataFrame) frame;
                System.out.println("data=" + data.content().toString(
                    StandardCharsets.UTF_8));
                if (data.isEndStream()) {
                    finish(ctx);
                }
            }
        }

        private void finish(ChannelHandlerContext ctx) {
            ctx.close();    // Chỉ child stream.
            parent.close(); // Demo chỉ có 1 request: đóng parent.
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            System.err.println("Response failed: " + cause);
            finish(ctx);
        }
    }
}
```

### Chi tiết dễ sai trong client

- `open()` trả `Future<Http2StreamChannel>`; mở child channel xong chưa đảm bảo HTTP/2 stream đã được gán ID trên wire.
- Frame HEADERS đầu tiên mở logical stream; nó có `:method`, `:scheme`, `:authority`, `:path`.
- Không gọi `parent.writeAndFlush(new DefaultHttp2HeadersFrame(...))` như thể parent chính là request stream khi dùng multiplex child mode.
- Handler response **phải chờ END_STREAM**, không tự kết thúc ở HEADERS đầu tiên hoặc DATA đầu tiên.
- Mỗi `Http2DataFrame` giữ `ByteBuf` reference-counted; `SimpleChannelInboundHandler` đã auto-release sau callback.
- Body UTF-8 có thể bị cắt giữa nhiều DATA frames; production cần incremental charset decoder hoặc ghép bytes có quota, không `toString` từng chunk rồi coi chắc chắn nguyên ký tự.
- Demo đóng parent sau một response; production client **giữ parent** cho các streams khác và chỉ đóng child hoàn tất.

## 24. TLS ALPN: h2 không tự bật chỉ vì cài frame codec

Khi triển khai HTTPS:

```text
TCP connect
  ↓
SslHandler (TLS + ALPN)
  ↓ chọn protocol "h2"
Http2FrameCodec
Http2MultiplexHandler
  ↓
child stream handlers
```

`ApplicationProtocolNegotiationHandler` có thể cài HTTP/2 pipeline khi `SslHandler` hoàn thành negotiation và trả protocol `"h2"`. Nếu ALPN chọn `http/1.1`, phải dùng HTTP/1.1 codec/pipeline khác, không gửi HTTP/2 connection preface vào HTTP/1.1 peer.

### Pseudocode thiết kế

```java
// Trong ChannelInitializer<SocketChannel>:
ch.pipeline().addLast("tls",
    sslContext.newHandler(ch.alloc()));
ch.pipeline().addLast("alpn",
    new ApplicationProtocolNegotiationHandler(
        ApplicationProtocolNames.HTTP_1_1) {
        @Override
        protected void configurePipeline(
                ChannelHandlerContext ctx, String protocol) {
            if (ApplicationProtocolNames.HTTP_2.equals(protocol)) {
                ctx.pipeline().addLast("h2",
                    Http2FrameCodecBuilder.forServer().build());
                ctx.pipeline().addLast("multiplex",
                    new Http2MultiplexHandler(streamInitializer));
            } else if (ApplicationProtocolNames.HTTP_1_1.equals(protocol)) {
                ctx.pipeline().addLast(new HttpServerCodec());
                ctx.pipeline().addLast(http1Handler);
            } else {
                ctx.close();
            }
        }
    });
```

Đoạn này là **pseudocode ghép nối**: `sslContext` phải được tạo với certificate/key và ALPN config hợp lệ; `streamInitializer`/`http1Handler` là thành phần ứng dụng. Không dùng TLS handler với trust-all/certificate giả trên production. Với client, hostname verification/SNI và ALPN cũng phải được cấu hình đúng.

## 25. Http2StreamFrameToHttpObjectCodec: bridge HTTP objects

Nếu ứng dụng đã có handler xử lý `HttpObject` từ HTTP/1.1, Netty có `Http2StreamFrameToHttpObjectCodec(boolean isServer)` để chuyển đổi giữa `Http2StreamFrame` và các objects tương thích HTTP/1.x.

```java
new ChannelInitializer<Channel>() {
    @Override
    protected void initChannel(Channel stream) {
        stream.pipeline()
          .addLast("h2ToHttp", new Http2StreamFrameToHttpObjectCodec(true))
          .addLast("aggregate", new HttpObjectAggregator(64 * 1024))
          .addLast("app", new MyFullHttpRequestHandler());
    }
}
```

### Giới hạn của adapter

- Nó là **adapter object model**, không biến HTTP/2 stream thành TCP connection/HTTP/1.1 wire thật.
- Nó có thể đánh dấu HTTP objects theo semantics tương thích chunked để stream body; đó **không** có nghĩa HTTP/2 vận chuyển `Transfer-Encoding: chunked`.
- Aggregator đặt **per child stream**, tránh trộn body của streams khác nhau.
- `HttpObjectAggregator(64*1024)` chỉ nên áp dụng cho messages nhỏ; upload lớn cần streaming và total-body quota.
- Đừng mặc định mọi HTTP/1.1 handler đều thích hợp khi tái sử dụng: connection-specific state, pipelining assumptions, `Host`/pseudo headers, reset/trailers khác nhau.

Khi cần tối ưu hóa flow control hoặc server push/HTTP2 semantics, handler xử lý trực tiếp `Http2StreamFrame` thường rõ ràng hơn.

## 26. Reference counting trong child stream

`Http2DataFrame` implements `ByteBufHolder` và `ReferenceCounted`. Receiver phải tuân ownership:

```java
final class DataHandler
        extends SimpleChannelInboundHandler<Http2StreamFrame> {

    @Override
    protected void channelRead0(ChannelHandlerContext ctx,
                                Http2StreamFrame frame) {
        if (frame instanceof Http2DataFrame) {
            Http2DataFrame data = (Http2DataFrame) frame;
            int n = data.content().readableBytes();
            // Sử dụng đồng bộ trong callback.
            // Base handler auto-release sau khi return.
        }
    }
}
```

### Không retain ByteBuf vô tình

Nếu đưa DATA sang worker thread:

```java
Http2DataFrame data = (Http2DataFrame) frame;
ByteBuf in = data.content();

byte[] snapshot = new byte[in.readableBytes()];
in.getBytes(in.readerIndex(), snapshot);

// snapshot không dùng reference-counted ByteBuf.
boundedWorker.execute(() -> process(snapshot));
```

`boundedWorker` và `process` là thành phần ứng dụng; cần xử lý trường hợp executor từ chối để không mất trạng thái/làm nghẽn EventLoop. Nếu phải dùng `retain()` để tránh copy, consumer phải `release()` đúng một lần ở mọi nhánh.

### Outbound

```java
ctx.writeAndFlush(new DefaultHttp2DataFrame(
    Unpooled.copiedBuffer("OK", StandardCharsets.UTF_8),
    true));
```

Outbound pipeline nhận ownership của frame/content theo quy tắc Netty. Không release trực tiếp buffer đó sau `writeAndFlush`. Nếu write future fail, báo lỗi giao dịch; không tái sử dụng đã chuyển ownership ByteBuf.

## 27. Thời hạn của stream khác thời hạn connection

Một parent HTTP/2 connection có thể còn khỏe, nhưng stream A bị timeout vì backend chậm. Các giới hạn nên phân biệt:

| Deadline/timer | Phạm vi |
| --- | --- |
| TCP connect timeout | Tạo parent socket |
| TLS handshake timeout | Thiết lập TLS parent |
| HTTP/2 connection preface / SETTINGS deadline | Đưa connection vào trạng thái protocol ready |
| Stream request deadline | Một request/response exchange |
| Stream read idle timeout | Không có DATA/HEADERS của stream trong khoảng |
| Connection idle timeout | Parent không còn stream/traffic hợp lệ theo chính sách |
| Graceful drain timeout | Chờ streams còn active sau GOAWAY |

Khi stream A timeout:

1. Fail application promise của A;
2. Cancel per-stream timers/bounded worker tasks;
3. Reset/close child stream A theo policy;
4. Giải phóng retained ByteBuf, aggregator và business state;
5. **Không** tự đóng parent làm thất bại streams B/C trừ khi có connection-level error.

### END_STREAM và stream close không đồng nhất hoàn toàn

`END_STREAM` đánh dấu kết thúc **một hướng**. Stream ở trạng thái half-closed vẫn có thể nhận frame theo hướng còn lại. Đừng xử lý `END_STREAM` của outbound GET như “client đã nhận xong response”.

## 28. Pooling và giới hạn đồng thời khi dùng HTTP/2

Với HTTP/1.1, pool thường cho mượn một TCP Channel rồi dùng cho một request–response tuần tự. Trong HTTP/2, nhiều requests được phục vụ qua **một parent Channel** với nhiều child streams.

Vì vậy:

- Pool số lượng **parent HTTP/2 connections** và hạn mức **streams per connection** là hai bài toán khác nhau.
- Không `ChannelPool.release(parent)` ngay khi một child stream hoàn tất nếu parent còn các streams khác.
- Quản lý active stream count, pending-open queue và deadline per request.
- Một parent có thể bị nghẽn connection-level flow window hoặc TCP packet loss, khiến nhiều streams bị ảnh hưởng.
- Khi service thực sự cần throughput/fault isolation cao, có thể có nhiều parent connections nhưng phải giới hạn socket và tổng request bytes.

### Đơn giản hóa nhầm lẫn

```text
Sai: 1 request = 1 TCP Channel = 1 HTTP/2 stream.

Đúng:
  1 HTTP/2 parent Channel
      ├─ request A → stream child 1
      ├─ request B → stream child 3
      └─ request C → stream child 5
```

Nếu một server quảng bá `MAX_CONCURRENT_STREAMS=50`, nó không có nghĩa bạn được gửi vô hạn request mới và để Netty tự buffer mãi. Cần bounded queue và backpressure từ producer.

## 29. EmbeddedChannel test cho per-stream handler

`EmbeddedChannel` giúp kiểm thử **handler logic xử lý Http2StreamFrame objects** mà không cần socket thật. Nó không tự kiểm chứng việc connection preface, HPACK, ALPN và stream ID được mã hóa đúng trên wire nếu bạn chỉ inject objects.

### JUnit test: HEADERS → response HEADERS + DATA

**File:** `H2StreamHandlerTest.java`. Đặt trong cùng Java package để truy cập `HelloStreamHandler` của demo.

```java
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http2.DefaultHttp2Headers;
import io.netty.handler.codec.http2.DefaultHttp2HeadersFrame;
import io.netty.handler.codec.http2.Http2DataFrame;
import io.netty.handler.codec.http2.Http2HeadersFrame;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class H2StreamHandlerTest {
    @Test
    void returnsResponseOnSameChildStream() {
        EmbeddedChannel child = new EmbeddedChannel(
            new H2PriorKnowledgeServer.HelloStreamHandler());

        try {
            child.writeInbound(new DefaultHttp2HeadersFrame(
                new DefaultHttp2Headers()
                    .method("GET")
                    .scheme("http")
                    .authority("localhost:8080")
                    .path("/hello"),
                true));

            Http2HeadersFrame headers = child.readOutbound();
            Http2DataFrame data = child.readOutbound();

            try {
                assertNotNull(headers);
                assertEquals("200", headers.headers().status().toString());
                assertFalse(headers.isEndStream());

                assertNotNull(data);
                assertEquals("Hello over HTTP/2",
                    data.content().toString(StandardCharsets.UTF_8));
                assertTrue(data.isEndStream());
            } finally {
                if (data != null) data.release();
            }

            assertNull(child.readOutbound());
        } finally {
            child.finishAndReleaseAll();
        }
    }

    @Test
    void rejectsUnknownPathWithoutKillingParentConnection() {
        EmbeddedChannel child = new EmbeddedChannel(
            new H2PriorKnowledgeServer.HelloStreamHandler());

        try {
            child.writeInbound(new DefaultHttp2HeadersFrame(
                new DefaultHttp2Headers()
                    .method("GET")
                    .scheme("http")
                    .authority("localhost:8080")
                    .path("/unknown"),
                true));

            Http2HeadersFrame headers = child.readOutbound();
            Http2DataFrame data = child.readOutbound();

            try {
                assertNotNull(headers);
                assertEquals("404", headers.headers().status().toString());
                assertNotNull(data);
                assertTrue(data.isEndStream());
            } finally {
                if (data != null) data.release();
            }
        } finally {
            child.finishAndReleaseAll();
        }
    }
}
```

### Kết quả mà test này thực sự chứng minh

- Handler nhận `Http2HeadersFrame` và đọc `:method`/`:path`;
- Logic trả đúng status 200/404;
- Headers response chưa end stream, DATA cuối có `END_STREAM=true`;
- Test lấy ownership outbound DATA sau `readOutbound` và release ByteBuf;
- Test không cần mở socket.

Test **không** chứng minh parent vẫn khỏe sau một lỗi thực tế, vì nó chưa có real parent `Http2MultiplexHandler`. Điều đó phải test ở tầng integration.

## 30. Kiểm thử header frame binary 9 byte

Một test độc lập có thể xác nhận bạn hiểu wire frame header bằng `ByteBuf`. Nó **không** tự xây HTTP/2 parser production:

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class Http2FrameHeaderTest {
    @Test
    void parsesLengthTypeFlagsAndStreamId() {
        ByteBuf wire = Unpooled.wrappedBuffer(new byte[] {
            0x00, 0x00, 0x02,       // DATA payload length = 2
            0x00,                   // DATA frame type
            0x01,                   // END_STREAM
            0x00, 0x00, 0x00, 0x01, // Stream ID 1
            0x4F, 0x4B              // "OK"
        });

        try {
            int length = wire.readUnsignedMedium();
            int type = wire.readUnsignedByte();
            int flags = wire.readUnsignedByte();
            int streamId = wire.readInt() & 0x7fffffff;

            assertEquals(2, length);
            assertEquals(0, type);       // DATA
            assertEquals(1, flags);      // END_STREAM
            assertEquals(1, streamId);
            assertEquals("OK", wire.readCharSequence(
                length, java.nio.charset.StandardCharsets.US_ASCII)
                .toString());
            assertEquals(0, wire.readableBytes());
        } finally {
            wire.release();
        }
    }
}
```

**Điều kiện protocol:** DATA frame chỉ hợp lệ sau khi stream đã được mở bằng HEADERS. ByteBuf test chỉ phân tích bits, không validate state machine đầy đủ. Netty `Http2FrameCodec` thực hiện parsing/validation tại tầng protocol.

## 31. Integration tests bắt buộc cho multiplexing và TLS

| Tình huống | Thiết lập | Kỳ vọng |
| --- | --- | --- |
| h2c prior knowledge | Client thật gửi preface + SETTINGS | Server chấp nhận và trả response |
| HTTP/1.1 sai protocol | Gửi HTTP/1.1 tới port h2c-only | Không “giải mã nhầm” là h2 request |
| Hai concurrent streams | GET A/B cùng parent | Responses đi đúng child stream |
| Out-of-order responses | Server làm B nhanh hơn A | A/B nhận đúng nội dung |
| One stream reset | RST_STREAM A | B tiếp tục, parent còn khỏe |
| Parent TCP close | Đóng socket đang có A/B | Fail cả hai, cleanup |
| GOAWAY drain | Server gửi GOAWAY | Không tạo stream mới, drain hợp lệ |
| Stream limit | SETTINGS maxConcurrentStreams nhỏ | Reject/queue bounded |
| Flow-control stall | Consumer không đọc DATA | Sender pause, không OOM |
| HPACK header block | Headers lớn/trùng | Decoder giữ đúng state, áp quota |
| Header bomb | Excessive decompressed size | Reject theo limit |
| TLS ALPN h2 | TLS handshake đàm phán `h2` | Chạy đúng HTTP/2 pipeline |
| TLS ALPN http/1.1 | Fallback nếu cho phép | Không gửi h2 preface |
| Frame fragmentation | TCP chia 9-byte frame header | Parser vẫn đúng |
| Ping flood/empty DATA | Peer gửi nhiều control frames | Rate/CPU limits |
| ByteBuf leak | Hủy stream giữa DATA | Release đúng resources |

Đối với wire-level tests, có thể dùng client HTTP/2 thực, packet capture sau TLS termination, HTTP/2 conformance tools hoặc một fixture điều khiển TCP bytes. `EmbeddedChannel` của **application child handler** chỉ test phần logic, không thay full h2 codec interoperability test.

## 32. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Coi một HTTP/2 stream là một TCP socket | Thừa kết nối, hiểu sai lifecycle | Một parent Channel, nhiều child streams |
| Coi DATA frame là một TCP segment | Sai parser khi TCP split | Dùng HTTP/2 codec |
| Coi HTTP/2 DATA frame là chunked HTTP/1.1 | Double framing, sai protocol | Dùng END_STREAM, không chunked TE |
| Coi stream ID 0 là request | Nhầm control frames | ID 0 dành connection |
| Reuse stream ID sau close | Protocol error | ID tăng, tạo connection mới khi hết |
| Gửi HEADERS mà không pseudo-headers cần thiết | Invalid request | Validate `:method`/`:scheme`/`:path`... |
| Gửi uppercase HTTP/2 header names | Protocol error | Lowercase header names |
| Tự giải mã HPACK per stream độc lập | Compression state sai | HPACK per direction/connection |
| Cho CONTINUATION xen tùy ý | Header block lỗi | Để codec xử lý framing |
| Nhầm END_HEADERS với END_STREAM | Kết thúc request sớm | Theo dõi end của mỗi hướng |
| Đóng parent sau khi một stream hoàn tất | Làm hỏng sibling streams | Đóng/reset đúng child |
| Stream timeout rồi retry POST không dedup | Side effect trùng | Idempotency key/transaction |
| Coi RST_STREAM rollback business | Kết luận sai | Cancellation là best-effort |
| Coi GOAWAY là mọi request chắc chắn chưa xử lý | Retry không an toàn | Xem last-stream-id/semantics |
| Coi SETTINGS_MAX_CONCURRENT_STREAMS là số threads | Sai capacity planning | Stream count, EventLoop riêng |
| Coi maxFrameSize là total body limit | OOM | Body/header quotas riêng |
| Tưởng flow control window = CPU backpressure | Task queue phình to | Bounded worker queue và deadlines |
| Tưởng child isWritable phản ánh mọi window | Parent queue đầy | Kiểm soát thêm connection budget |
| Chặn EventLoop bằng `sync()` | Stall tất cả streams trong parent | Async listeners/worker offload |
| Giữ DATA ByteBuf qua callback không retain | Use-after-release | Copy/retain và release rõ |
| Release DATA hai lần | IllegalReferenceCountException | Đúng owner của message |
| Đóng TLS theo từng child stream | Lỗi pipeline/lifecycle | TLS chỉ ở parent |
| Dùng `Http2MultiplexCodec` deprecated | Phụ thuộc API cũ | FrameCodec + MultiplexHandler |
| Tin EmbeddedChannel child test là ALPN test | Không kiểm chứng wire/TLS | Integration h2/h2c thật |
| Chỉ giới hạn số parent sockets | Một socket chứa quá nhiều streams | Stream + byte quotas |
| Không có drain deadline sau GOAWAY | Shutdown treo | Bounded graceful shutdown |

## 33. Bài tập thực hành

### Bài A — Vẽ phạm vi state

Vẽ parent connection có ba streams 1, 3, 5. Gán đối tượng `Http2FrameCodec`, `Http2MultiplexHandler`, stream handler, HPACK table, flow windows, TLS session, request timeout vào đúng cấp connection hoặc stream.

### Bài B — Phân tích wire frame

Với bytes:

```text
00 00 02 00 01 00 00 00 01 4F 4B
```

Xác định `Length`, `Type`, `Flags`, `Stream ID` và payload. Giải thích tại sao frame này không được gửi đầu tiên trên một stream idle.

### Bài C — Out-of-order responses

Client mở GET streams 1, 3 và 5. Server trả 5, 1, 3. Kiểm thử tất cả result futures được hoàn tất đúng stream, không theo thứ tự nhận trên parent connection.

### Bài D — Half-closed stream

Client gửi HEADERS END_STREAM, server chưa trả DATA. Vẽ trạng thái stream ở mỗi bên. Giải thích vì sao không được đóng parent chỉ vì client đã gửi END_STREAM.

### Bài E — Reset một stream

Tạo hai child streams A/B. Cancel A bằng RST_STREAM và bảo đảm B vẫn hoàn tất. Quan sát pending tasks/ByteBuf/Promise của A được cleanup.

### Bài F — Flow control

Giả lập connection window còn 20 KiB và stream A window còn 60 KiB. Giải thích vì sao sender không thể gửi DATA 32 KiB ngay dù stream A có credit. Thiết kế cách consumer trả credit khi đã chấp nhận bytes.

### Bài G — SETTINGS

Server quảng bá `MAX_CONCURRENT_STREAMS=2`. Client gửi ba requests cùng parent. Chọn một chính sách bounded queue, kiểm tra stream thứ ba không vượt limit và có deadline riêng.

### Bài H — HPACK và header list

Tạo nhiều headers lặp lại và header rất lớn. Kiểm tra compression state cùng connection, header-list limit, memory và cách xử lý khi peer vi phạm.

### Bài I — TLS ALPN

Cấu hình server HTTPS chọn `h2` hoặc `http/1.1`. Dùng client hỗ trợ HTTP/2 và kiểm tra đúng pipeline được cài. Xác minh certificate hostname, không dùng trust-all để che lỗi.

### Bài J — GOAWAY và retry

Server gửi GOAWAY có last-stream-id=3 trong lúc client có streams 1, 3, 5. Xác định request nào chắc chắn chưa được server xử lý, request nào có thể đã có side effect và điều kiện retry an toàn.

### Bài K — Kết hợp HTTP/1.1 adapter

Dùng `Http2StreamFrameToHttpObjectCodec(true)` để tái sử dụng một handler `FullHttpRequest`. So sánh overhead aggregation/memory và giải thích vì sao output thực tế vẫn là HTTP/2 frames, không phải HTTP/1.1 chunked trên wire.

### Câu hỏi tự đánh giá

1. Connection, stream và frame trong HTTP/2 khác nhau như thế nào?
2. Có thể mở bao nhiêu streams trên một TCP socket?
3. Vì sao HTTP/2 giảm HTTP-level HOL nhưng vẫn có TCP-level HOL?
4. HTTP/2 frame header dài bao nhiêu bytes?
5. Trường Length 24-bit có bao gồm header 9 byte không?
6. Stream ID bằng 0 dùng cho loại frame nào?
7. Client-initiated streams dùng ID lẻ hay chẵn?
8. Stream ID đã đóng có được reuse trên cùng connection không?
9. END_HEADERS khác END_STREAM ở đâu?
10. Vì sao GET không body có thể gửi HEADERS END_STREAM?
11. HPACK table thuộc connection hay stream?
12. Vì sao CONTINUATION không được xen frame bất kỳ trong cùng header block?
13. Pseudo-headers của GET và response gồm những field nào?
14. HTTP/2 có dùng Transfer-Encoding: chunked không?
15. Hai loại flow-control window mặc định có bao nhiêu bytes?
16. Những HTTP/2 frames nào chịu flow control?
17. SETTINGS_INITIAL_WINDOW_SIZE có trực tiếp tăng connection window không?
18. SETTINGS_MAX_CONCURRENT_STREAMS có đồng nghĩa số thread không?
19. RST_STREAM và GOAWAY khác scope thế nào?
20. GOAWAY last-stream-id ảnh hưởng retry ra sao?
21. HTTP/2 server có thể nhận TCP fragments chia giữa frame header không?
22. Http2FrameCodec và Http2MultiplexHandler có nhiệm vụ gì khác nhau?
23. Child Http2StreamChannel có mở TCP socket mới không?
24. Khi nào một outbound child được xem đã mở stream HTTP/2 thật?
25. Vì sao không gửi raw ByteBuf trực tiếp đến đầu child pipeline?
26. Ai quản lý reference count của inbound Http2DataFrame?
27. Tại sao timeout một stream không nên đóng parent?
28. ALPN h2 và h2c prior knowledge khác nhau ra sao?
29. EmbeddedChannel test child handler không chứng minh được điều gì?
30. Những quota nào cần để chống quá nhiều concurrent streams và header bombs?

## 34. Ghi nhớ

**Connection là transport/session HTTP/2; stream là đơn vị trao đổi logic hai chiều; frame là đơn vị binary trên wire.** Một connection TCP/TLS có thể chứa nhiều streams đồng thời, mỗi stream có ID/lifecycle riêng. Frame có header 9 byte, và cùng một stream được nhận diện qua stream ID — TCP fragmentation không làm thay đổi khái niệm frame.

HTTP/2 dùng **HEADERS/DATA + END_STREAM**, **không** dùng HTTP/1.1 chunked transfer coding. HPACK dùng compression state theo connection. DATA chịu flow control ở cả cấp stream và connection; `MAX_CONCURRENT_STREAMS` giới hạn số streams, không phải bytes hay threads. RST_STREAM chỉ kết thúc một stream, còn GOAWAY ảnh hưởng toàn connection và cần xử lý last-stream-id/retry đúng semantics.

Trong Netty 4.x, parent pipeline dùng `Http2FrameCodec` + `Http2MultiplexHandler`; child `Http2StreamChannel` xử lý từng request/response bằng `Http2HeadersFrame` và `Http2DataFrame`. Giữ state/timer/Promise per stream, quản lý ByteBuf ownership, không block EventLoop, bound queues/bytes, cấu hình TLS ALPN và kiểm thử nhiều streams có response out-of-order bằng integration h2/h2c thật.

## 35. Tài liệu tham khảo

- RFC 9113 — HTTP/2: https://www.rfc-editor.org/rfc/rfc9113.html
- RFC 7541 — HPACK: https://www.rfc-editor.org/rfc/rfc7541.html
- RFC 9218 — Extensible Priorities for HTTP: https://www.rfc-editor.org/rfc/rfc9218.html
- Netty 4.1 `Http2FrameCodec`: https://netty.io/4.1/api/io/netty/handler/codec/http2/Http2FrameCodec.html
- Netty 4.1 `Http2FrameCodecBuilder`: https://netty.io/4.1/api/io/netty/handler/codec/http2/Http2FrameCodecBuilder.html
- Netty 4.1 `Http2MultiplexHandler`: https://netty.io/4.1/api/io/netty/handler/codec/http2/Http2MultiplexHandler.html
- Netty 4.1 `Http2StreamChannelBootstrap`: https://netty.io/4.1/api/io/netty/handler/codec/http2/Http2StreamChannelBootstrap.html
- Netty 4.1 `Http2HeadersFrame`: https://netty.io/4.1/api/io/netty/handler/codec/http2/Http2HeadersFrame.html
- Netty 4.1 `Http2DataFrame`: https://netty.io/4.1/api/io/netty/handler/codec/http2/Http2DataFrame.html
- Netty 4.1 `Http2Settings`: https://netty.io/4.1/api/io/netty/handler/codec/http2/Http2Settings.html
- Netty 4.1 `Http2StreamFrameToHttpObjectCodec`: https://netty.io/4.1/api/io/netty/handler/codec/http2/Http2StreamFrameToHttpObjectCodec.html

Những ví dụ sử dụng họ API Netty **4.1.x** và tập trung vào cấu trúc connection/stream/frame cùng ownership. Trước khi áp dụng trong production, cần đối chiếu JavaDoc đúng dependency version, test HTTP/2 interoperability/TLS ALPN, flow control dưới tải và security policy. Nội dung này không thay thế QA chuyên môn riêng của hệ thống đào tạo.

