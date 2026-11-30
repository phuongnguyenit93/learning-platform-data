# Điều khiển luồng ở cấp kết nối và cấp stream

HTTP/2 cho phép nhiều luồng logic (**stream**) cùng hoạt động trên một kết nối TCP. Một client có thể gửi request tải tệp lớn trên stream 1, request tìm kiếm trên stream 3 và một số request API ngắn trên stream 5. Nếu mọi bên cứ gửi DATA liên tục mà không biết phía nhận đã xử lý đến đâu, buffer của server hoặc client có thể tăng đến mức cạn bộ nhớ. Vì vậy HTTP/2 có cơ chế **flow control** để bên nhận giới hạn số byte dữ liệu mà bên gửi được phép đưa vào đường truyền.

Điểm dễ nhầm nhất là HTTP/2 **không chỉ có một cửa sổ (window)**. Mỗi DATA frame phải đồng thời nằm trong ngân sách của **cửa sổ cấp kết nối** và **cửa sổ của chính stream đó**. Stream còn cửa sổ nhưng connection đã hết thì tất cả DATA đều phải chờ; connection còn cửa sổ nhưng một stream hết thì stream đó phải chờ, dù những stream khác vẫn có thể tiếp tục.

Bài thuộc chương **HTTP/2 và mở rộng** của module `RUNTIME_NETWORK_ENGINE_NETTY`. Module xây dựng client/server bất đồng bộ với Netty, học EventLoop, Channel, pipeline handler, codec và TCP/UDP; quản lý ByteBuf, reference counting, backpressure, TLS và kiểm thử EmbeddedChannel. Trong bài này ta đi từ nguyên lý HTTP/2 tới cách tổ chức xử lý DATA frame bằng Netty 4.x, đo flow-control stalls và kiểm thử mà không chặn EventLoop.

## 1. Flow control giải quyết vấn đề gì?

Giả sử một ứng dụng di động tải về video, đồng thời gửi telemetry và gọi API nhỏ. Dữ liệu đều đi trên **một kết nối TCP**:

~~~text
                  ONE TCP CONNECTION
 Client                                          Server
   |                                               |
   |<-- DATA stream=1  video chunk ----------------|
   |<-- DATA stream=1  video chunk ----------------|
   |<-- DATA stream=3  API response ---------------|
   |<-- DATA stream=1  video chunk ----------------|
   |<-- DATA stream=5  telemetry ACK --------------|
   |                                               |

 Các stream độc lập về request/response semantics,
 nhưng chia sẻ cùng transport và connection window.
~~~

Nếu client đang decode video chậm hơn tốc độ server gửi, việc đọc TCP có thể chậm lại. TCP flow control cuối cùng sẽ tạo áp lực lên cả kết nối, nhưng không biết rằng stream 3 là API nhỏ cần ưu tiên. HTTP/2 bổ sung các cửa sổ ở tầng giao thức để bên nhận nói rõ còn bao nhiêu byte DATA được phép gửi ở **từng stream** và **trên cả connection**.

Các mục tiêu:

- Ngăn một stream nhanh buộc phía nhận giữ quá nhiều DATA chưa xử lý.
- Giới hạn tổng DATA in-flight trong cùng kết nối HTTP/2.
- Cho phép các stream tiêu thụ dữ liệu ở tốc độ khác nhau.
- Phối hợp với queue, allocator, EventLoop và backend để kiểm soát bộ nhớ.
- Tạo cơ sở cho backpressure, thay vì chờ đến lúc heap/direct memory cạn.

**HTTP/2 flow control là điều khiển số byte, không phải số request, không phải xác thực và không phải congestion control của mạng.** Nó không thay thế TCP congestion control hoặc giới hạn tài nguyên trong ứng dụng.

## 2. Hai cửa sổ độc lập: connection và stream

Khi gửi DATA frame của stream `s`, phía gửi phải có hai loại credit:

1. **Connection send window:** còn được gửi bao nhiêu byte DATA trên **toàn bộ** kết nối theo quota mà peer đã cấp.
2. **Stream send window:** còn được gửi bao nhiêu byte DATA trên **stream s** theo quota mà peer đã cấp.

~~~text
HTTP/2 sender

               Connection window = 20 KiB
                    |
        +-----------+------------+
        |           |            |
  Stream 1      Stream 3      Stream 5
  window 8 KiB  window 0      window 12 KiB
        |           |            |
        v           X            v
   Có thể DATA   Không DATA    Có thể DATA
   <= 8 KiB      stream 3      <= 12 KiB

Tổng DATA được gửi đồng thời vẫn
không được vượt connection window 20 KiB.
~~~

Với một lần quyết định gửi, ngân sách tại thời điểm đó bị chặn bởi:

\[
\text{DATA bytes} \le
\min\big(
  W_{\mathrm{connection}},
  W_{\mathrm{stream}},
  \text{MAX\_FRAME\_SIZE},
  \text{bytes pending}
\big)
\]

Đây là **giới hạn trên** cho phần DATA có thể phát ngay, không có nghĩa một lời gọi write của ứng dụng tự động tạo đúng một frame có kích thước bằng giá trị đó. Netty có thể chia nhỏ, xếp lịch hoặc đệm DATA theo cửa sổ, kích thước frame, writability và lifecycle stream.

### Trạng thái sender và receiver là hai chiều riêng biệt

Mỗi endpoint đồng thời đóng vai trò người gửi và người nhận. Vì vậy một HTTP/2 connection có **hai hướng flow control**:

~~~text
               A  <====================>  B

Hướng A -> B:
  A giữ send-window theo credit B cấp.
  B giữ receive-window và gửi WINDOW_UPDATE cho A.

Hướng B -> A:
  B giữ send-window theo credit A cấp.
  A giữ receive-window và gửi WINDOW_UPDATE cho B.
~~~

Không dùng một biến `windowSize` chung cho cả upload và download. Một client có thể hết credit upload trong khi vẫn nhận download bình thường, và ngược lại.

| Cửa sổ | Thuộc về dữ liệu nào? | Ai cấp thêm credit? |
|---|---|---|
| Sender connection window | Tổng DATA gửi theo một hướng trên kết nối | Peer nhận qua WINDOW_UPDATE stream 0 |
| Sender stream window | DATA gửi theo một hướng trên stream cụ thể | Peer nhận qua WINDOW_UPDATE của stream |
| Receiver connection window | Tổng DATA peer được phép gửi tới endpoint này | Endpoint nhận |
| Receiver stream window | DATA peer được phép gửi trên một stream | Endpoint nhận |

## 3. Mặc định ban đầu: 65.535 byte

Theo HTTP/2, cửa sổ flow control **ban đầu** ở mức protocol là:

~~~text
Connection initial window: 65,535 octets
Stream initial window:     65,535 octets
~~~

Đây là kích thước mặc định cho luồng DATA ở mỗi hướng trong trường hợp chưa được cập nhật; không phải giới hạn kích thước toàn request hay toàn response. `SETTINGS_INITIAL_WINDOW_SIZE` có mặc định 65.535 và có thể thay đổi initial window của stream. Connection window bắt đầu ở 65.535 và được tăng trực tiếp bằng `WINDOW_UPDATE` có stream identifier bằng 0.

Giả sử:

~~~text
Connection sendWindow = 65,535
Stream 1 sendWindow   = 65,535
Stream 3 sendWindow   = 65,535

Sender gửi DATA stream 1, payload flow-controlled = 16,000

Connection sendWindow = 49,535
Stream 1 sendWindow   = 49,535
Stream 3 sendWindow   = 65,535

Sender gửi DATA stream 3, payload flow-controlled = 8,000

Connection sendWindow = 41,535
Stream 1 sendWindow   = 49,535
Stream 3 sendWindow   = 57,535
~~~

DATA của mỗi stream **luôn** tiêu thụ connection window, nhưng chỉ tiêu thụ stream window của chính nó.

### Connection window không phải tổng các stream windows

Nếu có 100 stream, mỗi stream có window 65.535, không có nghĩa connection được gửi 100 × 65.535 byte DATA ngay lập tức. Connection window vẫn là giới hạn tổng độc lập. Ngược lại, tăng connection window lớn không tự tăng stream window; một stream chậm vẫn bị hạn chế riêng.

## 4. Frame nào chịu flow control?

**HTTP/2 flow control áp dụng cho DATA frames.** Header của DATA frame (9 byte frame header) không tính vào flow-controlled payload; các byte padding bên trong DATA frame lại được tính.

| HTTP/2 frame | Có tiêu thụ DATA flow-control window? | Lưu ý |
|---|---|---|
| DATA | Có | Toàn bộ frame payload, gồm các byte padding được mã hóa |
| HEADERS | Không | Vẫn chịu giới hạn header size/HPACK/CPU |
| CONTINUATION | Không | Vẫn cần giới hạn chuỗi header fragments |
| SETTINGS | Không | Có thể thay đổi initial stream window |
| WINDOW_UPDATE | Không | Bổ sung credit; không được gửi sai increment |
| PING | Không | Có thể bị lạm dụng; cần rate limit |
| RST_STREAM | Không | Hủy stream, cần dọn state |
| GOAWAY | Không | Báo ngừng nhận stream mới |
| PRIORITY / PRIORITY_UPDATE | Không | Liên quan scheduling, không cấp credit |

### Padding được tính như thế nào?

Khi DATA frame có flag PADDED, payload bao gồm byte `Pad Length`, dữ liệu ứng dụng và padding. Flow-control accounting tính **toàn bộ DATA frame payload**, không chỉ `data.readableBytes()` mà application thấy.

Ví dụ minh họa:

~~~text
DATA frame:
  9-byte HTTP/2 frame header   -> KHÔNG trừ flow-control window
  1-byte Pad Length            -> CÓ trừ
  1,024 bytes application data -> CÓ trừ
  5 padding bytes              -> CÓ trừ

Flow-controlled length = 1 + 1,024 + 5 = 1,030 bytes.
~~~

Đây là chi tiết rất dễ dẫn tới lỗi nếu tự viết frame listener và trả về số byte “đã tiêu thụ” chỉ bằng `data.readableBytes()` rồi bỏ quên `padding`. Trong `Http2FrameListener.onDataRead(...)`, Netty truyền `padding` để code tính đúng flow-controlled bytes.

**Không nhầm HTTP/2 9-byte frame header với DATA payload length.** Cũng không lấy số ByteBuf capacity làm lượng DATA thực sự gửi. Dùng số byte theo wire/data contract của API.

### Header frames không được flow-controlled bằng WINDOW_UPDATE

Một client có thể gửi rất nhiều HEADERS hoặc PING dù DATA window đang bằng 0. Vì vậy phải có:

- Max header list size và header validation.
- Max concurrent streams.
- Giới hạn độ dài request URI, metadata, HPACK state phù hợp.
- Rate limit PING/SETTINGS bất thường và resource budgets.
- Timeout, authentication và chống slow client.

**Flow control không phải cơ chế chống DoS đầy đủ.** Nó chỉ điều tiết DATA bytes, không điều tiết mọi loại frame và chi phí xử lý.

## 5. WINDOW_UPDATE: bên nhận trả lại credit

`WINDOW_UPDATE` là frame dùng để **tăng** flow-control window. Nó mang một trường increment 31-bit phải khác 0. Nếu increment là 0 hoặc cập nhật làm window vượt giới hạn cho phép thì đó là protocol/flow-control error theo phạm vi stream hoặc connection tương ứng.

Hai phạm vi:

- `WINDOW_UPDATE(streamId=0, increment=N)` tăng **connection send window** của peer nhận frame.
- `WINDOW_UPDATE(streamId=s, increment=N)` tăng **send window của stream s**.

~~~text
A đang gửi DATA cho B

A                                     B
|--- DATA(stream=1, 10 KiB) --------->|
|                                     |
|    B xử lý/tiêu thụ dữ liệu         |
|                                     |
|<-- WINDOW_UPDATE(stream=1, +10KiB)--|
|<-- WINDOW_UPDATE(stream=0, +10KiB)--|
|                                     |
|--- DATA stream=1 tiếp ------------->|
~~~

Không nhất thiết có **một WINDOW_UPDATE cho mỗi DATA**; implementation có thể gom credit để giảm overhead. Sơ đồ cho thấy nguyên tắc cả hai cửa sổ đều cần được phục hồi, không quy định số lượng hay thứ tự frame thực tế.

### Vì sao cần cập nhật cả hai?

Giả sử connection window còn 0 nhưng stream 1 đã được tăng thêm 32 KiB. Stream 1 **vẫn không gửi được DATA**, vì connection là giới hạn chung. Ngược lại, cập nhật connection mà không cập nhật stream 1 cũng không mở khóa DATA của stream 1 nếu window riêng bằng 0.

| Connection send window | Stream send window | DATA trên stream đó |
|---:|---:|---|
| > 0 | > 0 | Có thể gửi tới min hai cửa sổ |
| 0 | > 0 | Bị chặn bởi connection |
| > 0 | 0 | Bị chặn bởi stream |
| 0 | 0 | Bị chặn bởi cả hai |
| > 0 | < 0 sau SETTINGS giảm window | Phải chờ credit stream trở lại dương |

Phía nhận chỉ nên quảng bá credit khi có ngân sách để tiếp nhận dữ liệu thêm. Nếu application chậm xử lý mà Netty/handler liên tục trả credit ngay, TCP peer có thể tiếp tục gửi và dữ liệu sẽ dồn vào buffer/queue ứng dụng thay vì bị backpressure đúng chỗ.

### WINDOW_UPDATE không phải ACK nghiệp vụ

WINDOW_UPDATE chỉ liên quan số byte DATA được cho phép gửi. Nó **không** chứng minh business transaction đã commit, file upload đã lưu xong hay ứng dụng đã gửi response thành công. Trong một ứng dụng cần exactly-once hoặc đảm bảo durability, vẫn cần response/ack/idempotency ở tầng nghiệp vụ.

## 6. SETTINGS_INITIAL_WINDOW_SIZE áp dụng cho stream

`SETTINGS_INITIAL_WINDOW_SIZE` cho peer biết initial flow-control window **của stream**, có thể trong khoảng từ 0 đến `2^31 - 1` byte.

Ví dụ server thông báo:

~~~text
SETTINGS_INITIAL_WINDOW_SIZE = 262,144  (256 KiB)
~~~

Client sau khi áp dụng setting phải điều chỉnh các stream send windows theo **chênh lệch**:

\[
\Delta = W_{\text{new initial}} - W_{\text{old initial}}
\]

\[
W_{\text{stream,new}} = W_{\text{stream,old}} + \Delta
\]

Điều này áp dụng cho các stream liên quan đang mở, không đơn giản “reset cửa sổ mỗi stream về 256 KiB”. Connection window **không** được cập nhật bởi setting này.

### Ví dụ tăng initial window

~~~text
Old SETTINGS_INITIAL_WINDOW_SIZE = 65,535
New SETTINGS_INITIAL_WINDOW_SIZE = 131,071
Delta = +65,536

Stream 1 send window trước: 20,000
Stream 1 send window sau:   85,536

Stream 3 send window trước: 0
Stream 3 send window sau:   65,536

Connection send window: không đổi
~~~

### Ví dụ giảm initial window, cửa sổ có thể âm

~~~text
Old SETTINGS_INITIAL_WINDOW_SIZE = 65,535
New SETTINGS_INITIAL_WINDOW_SIZE = 16,384
Delta = -49,151

Stream 1 send window trước: 20,000
Stream 1 send window sau:  -29,151
~~~

**Cửa sổ stream âm sau thay đổi SETTINGS có thể là trạng thái hợp lệ tạm thời.** Sender không được tiếp tục gửi DATA trên stream đó cho đến khi window trở lại dương nhờ WINDOW_UPDATE hoặc điều chỉnh setting mới. Không tự coi giá trị âm sau giảm setting là “corrupted” trong mọi tình huống.

Ngược lại, window update khiến giá trị vượt `2^31 - 1` phải bị xem là flow-control error. Đừng cast/cộng integer tùy tiện mà không kiểm tra overflow.

### SETTINGS ACK và thứ tự sự kiện

HTTP/2 SETTINGS có cơ chế ACK để xác nhận đã áp dụng. Khi cấu hình trong Netty, phải biết bên nào đã gửi setting, bên nào áp dụng và khi nào nó có hiệu lực. Thay đổi initial window không sửa retroactively các DATA đã gửi; mỗi bên duy trì state và xử lý các frame theo thứ tự trên connection.

**Không dùng SETTINGS_INITIAL_WINDOW_SIZE để tăng connection window.** Đây là lỗi cấu hình phổ biến khiến throughput không tăng như kỳ vọng khi nhiều stream đang cùng tải.

## 7. Giới hạn kích thước frame khác giới hạn cửa sổ

HTTP/2 có `SETTINGS_MAX_FRAME_SIZE`, mặc định DATA frame payload tối đa 16.384 byte; setting hợp lệ có giới hạn theo protocol. Kích thước frame và flow-control window là hai cơ chế khác nhau:

- **Max frame size:** một DATA frame có thể lớn nhất bao nhiêu.
- **Stream window:** tổng DATA chưa được trả credit trên một stream.
- **Connection window:** tổng DATA chưa được trả credit trên toàn connection.
- **Application quota:** tổng bytes/request/tasks mà ứng dụng sẵn sàng giữ.

Ví dụ connection window 65.535 và stream window 65.535, max frame 16.384: sender có thể phát nhiều DATA frames nối tiếp, nhưng tổng bytes trước WINDOW_UPDATE không vượt cửa sổ.

~~~text
MAX_FRAME_SIZE = 16,384
stream window = 40,000
connection window = 25,000

DATA frame #1 = 16,384
Remaining stream = 23,616
Remaining conn   = 8,616

DATA frame #2 = 8,616
Remaining stream = 15,000
Remaining conn   = 0

Stream vẫn còn 15,000 nhưng connection đã hết.
~~~

Đó chỉ là một cách chia frame hợp lệ, không phải scheduler bắt buộc. Có thể tạo nhiều frame nhỏ hơn, và ứng dụng nên tránh tự xây logic “một write luôn tương ứng một frame”.

## 8. Ví dụ có nhiều stream: vì sao connection là nút thắt?

Giả sử server gửi response trên ba stream và peer quảng bá:

~~~text
Connection send window = 48 KiB
Stream 1 send window   = 48 KiB
Stream 3 send window   = 24 KiB
Stream 5 send window   = 48 KiB
~~~

Server cấp lượt gửi:

~~~text
Bước 1: stream 1 gửi 16 KiB
  connection = 32 KiB
  stream 1   = 32 KiB

Bước 2: stream 3 gửi 16 KiB
  connection = 16 KiB
  stream 3   = 8 KiB

Bước 3: stream 5 gửi 16 KiB
  connection = 0
  stream 5   = 32 KiB

Bây giờ không stream nào được gửi DATA,
dù stream 1/3/5 vẫn còn individual window.
~~~

Nếu peer không gửi WINDOW_UPDATE ở cấp kết nối, toàn bộ response body có thể đứng im. Nhưng HEADERS, PING hoặc các control frames phù hợp vẫn có thể được xử lý.

### Head-of-line blocking ở đâu?

HTTP/2 multiplexing giúp các stream trao đổi frame trên cùng TCP connection, nhưng vẫn chịu:

- **Connection-level flow control:** connection window bằng 0 có thể chặn DATA của mọi stream.
- **TCP loss:** mất một đoạn byte TCP chặn việc giao các byte phía sau cho HTTP/2 parser.
- **EventLoop/backend overload:** một handler blocking có thể trì hoãn mọi Channel/stream cùng EventLoop.
- **Application queue:** một stream chậm có thể chiếm bộ nhớ nếu app không có per-stream quota.

HTTP/2 không loại bỏ mọi dạng head-of-line blocking. Flow control giúp quản lý memory/receiver capacity; nó không biến TCP thành nhiều kết nối vận chuyển độc lập.

## 9. Tại sao window rất lớn không phải lúc nào cũng tốt?

Tăng cửa sổ có thể cải thiện throughput khi network latency cao hoặc bandwidth-delay product lớn. Nhưng nếu tăng quá cao trên hàng trăm stream, bên nhận có thể phải giữ lượng dữ liệu lớn trước khi ứng dụng tiêu thụ.

~~~text
Nhận dữ liệu lớn, nhiều stream:

100 streams × 1 MiB stream credit
  = 100 MiB khả năng DATA in-flight theo cửa sổ stream

Connection credit = 8 MiB
  => giới hạn DATA chung vẫn thấp hơn tổng 100 MiB

Nhưng nếu connection credit cũng tăng mạnh:
  => app phải có ngân sách memory/queue đủ lớn,
     hoặc flow credit được trả theo tiến độ thật.
~~~

Ước lượng theo capacity:

\[
B_{\text{potential}} =
\min\left(
W_{\text{connection}},
\sum_{s \in \text{active streams}} W_s
\right)
\]

Đây là mô hình **số DATA bytes đồng thời được protocol cho phép gửi**, không phải con số chính xác của heap/direct memory. Một upload có thể được copy, decompress hoặc xếp hàng thêm ở ứng dụng; buffers TLS, TCP và object overhead cũng tiêu thụ tài nguyên riêng.

### Bandwidth-delay product

Nếu connection có round-trip time `RTT` và tốc độ nhận mục tiêu `R` byte/giây, dữ liệu in-flight để tận dụng kết nối thường liên quan tới:

\[
\mathrm{BDP} = R \times RTT
\]

Ví dụ 10 MiB/s và RTT 0,1 s cho BDP khoảng 1 MiB. Cửa sổ connection 65.535 byte có thể nhỏ hơn đáng kể BDP và giới hạn throughput khi update/latency không kịp.

**Không tự tăng hàng trăm MiB chỉ vì phép tính BDP.** Cần đo flow stalls, RTT, CPU, allocator pressure, per-stream pending bytes, connection memory và số stream đồng thời. Cũng phải nhớ TCP congestion control, receiver bandwidth và server backend đều có giới hạn khác.

## 10. Flow control ở tầng HTTP/2 khác Netty Channel writability

Một lỗi triển khai là kiểm tra `ctx.channel().isWritable()` rồi kết luận “HTTP/2 window còn credit” hoặc ngược lại.

| Cơ chế | Ai kiểm soát? | Nó báo hiệu gì? |
|---|---|---|
| HTTP/2 stream window | Peer nhận thông qua protocol | Có thể gửi DATA trên một stream không |
| HTTP/2 connection window | Peer nhận thông qua protocol | Tổng DATA đang được cho phép gửi trên kết nối |
| `Channel.isWritable()` | Netty outbound buffering/watermark và transport state | Channel có thể nhận thêm writes theo tiêu chí writability hiện tại |
| `WriteBufferWaterMark` | Ứng dụng cấu hình Netty | Ngưỡng pending outbound bytes |
| TCP receive window | TCP stack của peer | TCP transport flow control |
| TCP congestion window | TCP sender/đường mạng | Lượng data có thể đưa vào mạng mà không quá congestion |

Một Channel có thể writable trong khi HTTP/2 stream window đã hết. Netty có thể giữ `Http2DataFrame` chờ credit. Nếu application tiếp tục tạo vô hạn response frames, bộ nhớ tăng dù `isWritable()` từng trả true. Ngược lại, stream có credit nhưng parent Channel non-writable thì dữ liệu vẫn có thể phải đợi.

**Giải pháp:** dùng flow-control mechanism của Netty, cộng với **bounded producer queues**, per-stream in-flight limits, connection-level memory quota và signal writability/backpressure. Không tự queue mọi response trong một `ArrayList` lớn chờ WINDOW_UPDATE.

## 11. Netty 4.x có những abstraction HTTP/2 nào?

Có hai kiểu API hữu ích:

### 11.1. Low-level connection/frame listener

Các lớp tiêu biểu:

- `Http2ConnectionHandler` xử lý state và lifecycle HTTP/2 connection.
- `Http2ConnectionHandlerBuilder` hỗ trợ xây dựng handler.
- `Http2FrameListener`/`Http2FrameAdapter` nhận callback cho DATA, HEADERS, SETTINGS, WINDOW_UPDATE.
- `Http2ConnectionEncoder` và `Http2ConnectionDecoder` viết/đọc frame.
- `Http2LocalFlowController` điều phối credit của DATA inbound.
- `Http2RemoteFlowController` điều phối việc phát DATA outbound theo credit của remote peer.
- `Http2Settings` chứa settings như `initialWindowSize`.

Mức API này phù hợp khi cần hiểu trực tiếp flow credit, tích hợp HTTP/2 vào proxy hoặc kiểm soát tiêu thụ DATA thật sự. Nhưng đừng can thiệp thủ công vào local controller khi vẫn dùng abstraction cấp cao quản lý credit, nếu không dễ double-credit hoặc vi phạm state machine.

### 11.2. Frame codec + multiplexing

Các lớp tiêu biểu:

- `Http2FrameCodecBuilder.forServer().build()` tạo handler xử lý HTTP/2 frame-level.
- `Http2MultiplexHandler` tạo một child `Http2StreamChannel` cho mỗi stream.
- `Http2HeadersFrame` mang HTTP/2 headers.
- `Http2DataFrame` mang DATA payload/reference-counted.
- `DefaultHttp2HeadersFrame`/`DefaultHttp2DataFrame` phục vụ outbound.
- `Http2SettingsFrame`, `Http2WindowUpdateFrame` phản ánh control frames khi pipeline API hỗ trợ.

Kiểu này gần với cách viết handler riêng cho từng request, dễ tổ chức per-stream state và logic ứng dụng. Tuy nhiên mỗi stream vẫn chia sẻ **connection-level window** và parent connection. Child Channel không phải một TCP socket mới.

~~~text
TLS / ALPN h2
      |
      v
SslHandler
      |
      v
Http2FrameCodec (connection-level flow/control)
      |
      v
Http2MultiplexHandler
      |
      +--> Http2StreamChannel #1 -> stream handler #1
      +--> Http2StreamChannel #3 -> stream handler #3
      +--> Http2StreamChannel #5 -> stream handler #5
      |
      +--> All share same TCP Channel, HTTP/2 connection window
~~~

## 12. Ví dụ low-level: onDataRead và credit được tiêu thụ

`Http2FrameListener.onDataRead` trả về **số flow-controlled bytes đã được tiêu thụ bởi listener**. Trong Netty 4.x, lượng trả về được flow controller sử dụng để cập nhật receive-side accounting. Nếu handler thực sự xử lý xong dữ liệu đồng bộ và không giữ buffer để xử lý sau, có thể trả về toàn bộ `data.readableBytes() + padding`.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.http2.Http2ConnectionHandler;
import io.netty.handler.codec.http2.Http2ConnectionHandlerBuilder;
import io.netty.handler.codec.http2.Http2Exception;
import io.netty.handler.codec.http2.Http2FrameAdapter;

public final class AccountingListener extends Http2FrameAdapter {

    private long acceptedBodyBytes;
    private final long maxTotalBodyBytes;

    public AccountingListener(long maxTotalBodyBytes) {
        if (maxTotalBodyBytes <= 0) {
            throw new IllegalArgumentException("body cap must be positive");
        }
        this.maxTotalBodyBytes = maxTotalBodyBytes;
    }

    @Override
    public int onDataRead(
            ChannelHandlerContext ctx,
            int streamId,
            ByteBuf data,
            int padding,
            boolean endOfStream) throws Http2Exception {

        int payloadBytes = data.readableBytes();
        int accounted = Math.addExact(payloadBytes, padding);

        // Ví dụ đếm bytes, không giữ ByteBuf và không làm I/O.
        // Đây là tổng trên handler/connection; production cần per-stream
        // state, quota và stream reset policy.
        if (payloadBytes > maxTotalBodyBytes - acceptedBodyBytes) {
            // Data đã tới và phải được quản lý qua flow controller.
            // Application nên reset stream phù hợp và dọn state.
            return accounted; // Đã discard bytes, trả credit.
        }

        acceptedBodyBytes += payloadBytes;

        if (endOfStream) {
            // Kết thúc body của stream, không đồng nghĩa business commit.
            // Tổ chức response/status trên stream phù hợp.
        }

        return accounted; // Xử lý đồng bộ xong, có thể trả receive credit.
    }

    public static Http2ConnectionHandler newHandler(
            AccountingListener listener) {

        return new Http2ConnectionHandlerBuilder()
                .server(true)
                .frameListener(listener)
                .build();
    }
}
~~~

**Phạm vi mẫu:** handler này minh họa accounting và không phải server HTTP/2 hoàn chỉnh. Nó chưa gửi HEADERS/response, chưa lưu body hoặc reset stream khi vượt ngưỡng, chưa thiết kế full request lifecycle. Khi triển khai, mỗi stream phải có `bodyBytes` riêng; nếu dùng một biến tổng, một stream có thể làm request khác bị reject và state sẽ khó dọn.

### Vì sao không chỉ return data.readableBytes()?

API nhận `padding` để account số byte flow-controlled bên cạnh nội dung ứng dụng. Nếu DATA frame padded, trả quá ít byte sẽ giữ credit không cần thiết, có thể khiến peer bị block và throughput giảm; trả quá nhiều so với byte thực sự consumed có thể tăng receive window quá sớm.

### Return credit có đồng nghĩa dữ liệu đã được lưu?

Không. Trong ví dụ, “tiêu thụ” có nghĩa callback đã xử lý/discard phần dữ liệu và không giữ nó trong queue. Nếu ứng dụng chuyển dữ liệu sang worker và phải giữ đến khi worker xử lý, phải thiết kế **delayed consumption** với `Http2LocalFlowController` hoặc backpressure tương đương theo chính API Netty đang dùng, thay vì cứ trả toàn bộ credit ngay.

### Trường hợp không xử lý được payload

Không nên âm thầm trả toàn bộ credit rồi nhận tiếp vô hạn khi backend quá tải. Cần kết hợp:

- Giới hạn bytes mỗi request/stream.
- Bounded admission cho work-in-flight.
- `RST_STREAM`/HTTP error phù hợp khi một request vượt policy.
- Không giữ buffer sau callback mà thiếu retain/copy.
- Cleanup và hủy tác vụ pending khi stream đóng.

Cách reset/HTTP status phụ thuộc trạng thái stream và loại lỗi; không phải mọi flow-control stall đều là protocol error.

## 13. Delayed consumption: chỉ trả credit khi đã giải phóng ngân sách

Một ứng dụng upload tệp lên storage có thể đọc DATA nhanh nhưng backend file writer chậm. Nếu `onDataRead` luôn trả `payloadBytes + padding` ngay sau khi xếp task vào queue, sender được tiếp tục gửi và queue có nguy cơ tăng vô hạn.

~~~text
Peer sending DATA
       |
       v
Netty HTTP/2 decoder
       |
       v
Bounded staging/queue
       |
       +--> Queue có chỗ
       |      -> giữ/copy bytes
       |      -> worker ghi/consume
       |      -> trên EventLoop: trả flow credit
       |
       +--> Queue đầy
              -> không nhận thêm application work;
                 reset/close/pause according to protocol
~~~

Với low-level `Http2ConnectionHandler`, cơ chế khái niệm là:

1. Callback `onDataRead` kiểm tra kích thước và quota.
2. Nếu dữ liệu chưa được consume, listener có thể báo **0 bytes consumed** theo contract.
3. Worker xử lý payload đã **copy hoặc retain đúng** (không dùng trực tiếp `ByteBuf` đã hết callback).
4. Khi đã giải phóng ngân sách, quay về Channel EventLoop để gọi logic consumption tương ứng với `Http2LocalFlowController`.
5. Controller điều phối WINDOW_UPDATE cho stream/connection theo ngưỡng và trạng thái hiện tại.
6. Nếu stream đã bị reset/close trước khi worker xong, xử lý completion theo API và accounting của Netty; không tùy tiện cấp credit cho stream đã mất.

Pseudo-code minh họa một giao thức tự định nghĩa; **không phải snippet có thể dán độc lập để chạy**:

~~~java
// PSEUDO-CODE: cần wiring Http2Connection, Http2LocalFlowController,
// Http2Stream và work queue cụ thể của Netty version đang dùng.

int onDataRead(ctx, streamId, data, padding, endOfStream) {
    int flowBytes = data.readableBytes() + padding;

    if (!queue.hasCapacityFor(flowBytes)) {
        resetStreamOrRejectRequest(streamId);
        return flowBytes; // Drop data, không giữ queue/buffer.
    }

    byte[] copiedPayload = copyOnlyReadableBytes(data);
    queue.submit(() -> {
        try {
            process(copiedPayload);
        } finally {
            ctx.executor().execute(() -> {
                // Dựa trên state/stream còn hợp lệ và connection controller.
                localFlowController.consumeBytes(stream, flowBytes);
            });
        }
    });

    return 0; // Deferred accounting, tránh trả credit quá sớm.
}
~~~

Không gọi `consumeBytes` đồng thời trên thread worker khác EventLoop nếu controller/connection state được gắn với EventLoop. Cần có transaction rõ cho **queue reject**, **stream reset**, **worker exception**, **timeout** và **EventLoop shutdown**. Nếu queue đã copy mà submit thất bại, phải dọn copy và trả/khép credit theo logic controller phù hợp; không để một stream vĩnh viễn đứng.

**Cảnh báo quan trọng:** Tùy API Netty, abstraction như `Http2FrameCodec`/`Http2MultiplexHandler` có đường quản lý window và release frame riêng. Không vừa trả credit tự động theo abstraction đó vừa gọi `consumeBytes` thủ công; có thể double-credit, làm sai flow-control windows. Đọc contract của API đang dùng và kiểm chứng bằng test gửi WINDOW_UPDATE thực tế.

## 14. Ví dụ frame-codec: pipeline nhiều stream trên Netty 4.x

Mẫu sau cấu hình HTTP/2 cleartext ở tầng protocol để minh họa. Khi triển khai HTTPS ngoài Internet, thường dùng `SslHandler` và ALPN chọn `h2`; `Http2FrameCodec` được cài sau khi đã chọn đúng protocol.

~~~java
import io.netty.channel.Channel;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelPipeline;
import io.netty.handler.codec.http2.Http2FrameCodec;
import io.netty.handler.codec.http2.Http2FrameCodecBuilder;
import io.netty.handler.codec.http2.Http2MultiplexHandler;
import io.netty.handler.codec.http2.Http2Settings;

public final class H2Pipeline {
    private H2Pipeline() {}

    public static void install(ChannelPipeline pipeline) {

        Http2Settings settings = new Http2Settings();
        settings.initialWindowSize(256 * 1024); // Per-stream receive window.
        settings.maxConcurrentStreams(100L);

        Http2FrameCodec codec = Http2FrameCodecBuilder
                .forServer()
                .initialSettings(settings)
                .build();

        pipeline.addLast("h2FrameCodec", codec);

        pipeline.addLast("h2Multiplex",
                new Http2MultiplexHandler(
                        new ChannelInitializer<Channel>() {
                            @Override
                            protected void initChannel(Channel streamChannel) {
                                streamChannel.pipeline().addLast(
                                        "streamHandler",
                                        new BodySummaryStreamHandler());
                            }
                        }));
    }
}
~~~

Giải thích:

- `initialWindowSize(256 * 1024)` quảng bá ngân sách nhận DATA **cấp stream** trong HTTP/2 SETTINGS. Nó **không tăng connection-level window**.
- `maxConcurrentStreams(100L)` là giới hạn số stream đồng thời mà peer được phép khởi tạo; nó không phải số bytes hoặc số Channel TCP.
- `Http2MultiplexHandler` tạo child stream Channels để xử lý request riêng, nhưng các stream vẫn chung parent HTTP/2 connection và flow controller.
- Nếu đã có `SslHandler` trước đó, nó xử lý TLS record và ALPN trước khi các HTTP/2 frames được decode.
- Khi dùng h2c/upgrade, pipeline cần bootstrap negotiation khác; không cài mù một HTTP/2 codec vào mọi HTTP/1.1 connection.

### 14.1. Một handler xử lý DATA trong stream

Ví dụ handler sau chỉ đếm DATA bytes, không giữ payload và không block. Nó trả response khi request đã hết body.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.codec.http2.*;

import java.nio.charset.StandardCharsets;

public final class BodySummaryStreamHandler
        extends SimpleChannelInboundHandler<Http2StreamFrame> {

    private static final long MAX_BODY_BYTES = 1L * 1024 * 1024;

    private long bodyBytes;
    private boolean finished;

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, Http2StreamFrame frame) {

        if (finished) {
            return;
        }

        if (frame instanceof Http2HeadersFrame headers) {
            if (headers.isEndStream()) {
                finished = true;
                sendSummary(ctx);
            }
            return;
        }

        if (frame instanceof Http2DataFrame dataFrame) {
            int readable = dataFrame.content().readableBytes();

            if (readable > MAX_BODY_BYTES - bodyBytes) {
                finished = true;
                // Demo: response lỗi thay vì cố giữ body không giới hạn.
                sendError(ctx, "request too large");
                return;
            }

            bodyBytes += readable;

            // Chỉ đếm, không giữ reference sau callback.
            // SimpleChannelInboundHandler auto-release DATA frame.
            if (dataFrame.isEndStream()) {
                finished = true;
                sendSummary(ctx);
            }
        }
    }

    private void sendSummary(ChannelHandlerContext ctx) {
        sendResponse(ctx, "200", "received=" + bodyBytes);
    }

    private void sendError(
            ChannelHandlerContext ctx, String reason) {
        sendResponse(ctx, "413", reason);
    }

    private void sendResponse(
            ChannelHandlerContext ctx, String status, String text) {

        Http2Headers headers = new DefaultHttp2Headers()
                .status(status)
                .add("content-type", "text/plain; charset=utf-8");

        byte[] bytes = text.getBytes(StandardCharsets.UTF_8);
        ByteBuf payload = Unpooled.wrappedBuffer(bytes);

        ctx.write(new DefaultHttp2HeadersFrame(headers, false));
        ctx.writeAndFlush(new DefaultHttp2DataFrame(payload, true))
                .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
    }
}
~~~

**Giới hạn của ví dụ:** handler dùng một counter `bodyBytes` theo từng `Http2StreamChannel`. Nó không giữ toàn bộ body. Với request vượt ngưỡng, production cần chọn chính sách `RST_STREAM` hoặc HTTP 413 và quyết định có consume/discard các DATA tới sau, phối hợp HTTP/2 stream lifecycle, tránh gửi response nhiều lần hay giữ flow credit sai. Khi handler gửi response lỗi sớm, peer vẫn có thể đang gửi body; phải bảo đảm khép stream và xử lý phần còn lại đúng protocol.

### 14.2. Writability và producer không giới hạn

Trong ứng dụng thực có thể streaming response từ database/file. Đừng:

~~~java
// Sai về backpressure: một vòng lặp đẩy vô hạn DATA.
while (fileHasMoreBytes()) {
    ByteBuf chunk = readNextChunkIntoByteBuf();
    ctx.write(new DefaultHttp2DataFrame(chunk, false));
}
ctx.flush();
~~~

Ngay cả khi codec biết HTTP/2 window, application loop đã tạo rất nhiều ByteBuf trước khi peer cấp credit. Nên dùng một producer có giới hạn:

- Không tạo chunk tiếp theo khi backlog hiện tại đã vượt byte budget.
- Theo dõi futures/writability và protocol flow-control progress ở mức API phù hợp.
- Chỉ đọc file hoặc fetch backend khi có headroom.
- Dừng/tiêu hủy producer khi stream reset, timeout hoặc Channel inactive.
- Chuyển I/O blocking sang executor có giới hạn.
- Dùng một hoặc vài chunks pending mỗi stream theo ngân sách đã định.

`ChannelFuture` của write không phải HTTP acknowledgment. Nó chỉ phản ánh outbound processing theo Netty; không bảo đảm remote application đã đọc/commit DATA.

## 15. EmbeddedChannel: kiểm thử lifecycle của DATA frame và stream handler

`EmbeddedChannel` giúp kiểm tra handler nhận `Http2HeadersFrame`/`Http2DataFrame` mà không mở socket. Test sau xác minh mỗi stream có counter riêng và inbound `Http2DataFrame` được release.

~~~java
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http2.*;
import io.netty.util.ReferenceCountUtil;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class BodySummaryStreamHandlerTest {

    @Test
    void traVeTongBytesVaReleaseDataFrame() {
        EmbeddedChannel stream = new EmbeddedChannel(
                new BodySummaryStreamHandler());

        Http2DataFrame first = new DefaultHttp2DataFrame(
                Unpooled.copiedBuffer("abc", StandardCharsets.US_ASCII),
                false);

        Http2DataFrame last = new DefaultHttp2DataFrame(
                Unpooled.copiedBuffer("de", StandardCharsets.US_ASCII),
                true);

        try {
            stream.writeInbound(new DefaultHttp2HeadersFrame(
                    new DefaultHttp2Headers()
                            .method("POST")
                            .path("/sum"),
                    false));

            stream.writeInbound(first);
            stream.writeInbound(last);

            Http2HeadersFrame responseHeaders = stream.readOutbound();
            Http2DataFrame responseData = stream.readOutbound();

            assertNotNull(responseHeaders);
            assertNotNull(responseData);

            try {
                assertEquals("200",
                        responseHeaders.headers().status().toString());
                assertEquals("received=5",
                        responseData.content().toString(
                                StandardCharsets.UTF_8));
                assertTrue(responseData.isEndStream());
            } finally {
                ReferenceCountUtil.release(responseHeaders);
                ReferenceCountUtil.release(responseData);
            }

            // Handler đã auto-release inbound DATA frames.
            assertEquals(0, first.refCnt());
            assertEquals(0, last.refCnt());
        } finally {
            stream.finishAndReleaseAll();
        }
    }
}
~~~

**Lưu ý cho việc tích hợp thực tế:** một số frame metadata như `Http2HeadersFrame` không expose reference-counting giống DATA frame trong tất cả Netty API/versions. Test dùng `ReferenceCountUtil.release(...)` để cleanup an toàn với các message có hoặc không có reference-counting; DATA frame luôn mang `ByteBuf` cần release đúng ownership.

Ví dụ kiểm thử child handler riêng biệt **không tạo HTTP/2 connection window thật**, vì chưa đặt `Http2FrameCodec`, chưa chạy preface/SETTINGS/WINDOW_UPDATE. Muốn kiểm thử flow windows thực tế, phải dùng frame codec và hai endpoint HTTP/2 mô phỏng (hoặc integration test loopback) rồi kiểm tra số DATA bytes trên wire và WINDOW_UPDATE events.

## 16. Mô hình hai cửa sổ để test thuật toán cấp credit

Trước khi debug một pipeline phức tạp, có thể tạo model thuần Java cho việc reserve bytes. Model không thay `Http2RemoteFlowController` của Netty; nó chỉ làm rõ tại sao hai cửa sổ cùng phải đủ.

~~~java
final class WindowPairModel {
    static final long MAX_WINDOW = (1L << 31) - 1;

    private long connectionWindow;
    private long streamWindow;

    WindowPairModel(long connectionWindow, long streamWindow) {
        if (connectionWindow < 0 || streamWindow < 0
                || connectionWindow > MAX_WINDOW
                || streamWindow > MAX_WINDOW) {
            throw new IllegalArgumentException("invalid initial window");
        }
        this.connectionWindow = connectionWindow;
        this.streamWindow = streamWindow;
    }

    long allowedNow(long pending, long maxFrameSize) {
        if (pending < 0 || maxFrameSize <= 0) {
            throw new IllegalArgumentException("invalid request");
        }
        return Math.max(0, Math.min(
                Math.min(connectionWindow, streamWindow),
                Math.min(pending, maxFrameSize)));
    }

    void send(long bytes) {
        if (bytes < 0 || bytes > allowedNow(bytes, Long.MAX_VALUE)) {
            throw new IllegalStateException("insufficient window");
        }
        connectionWindow -= bytes;
        streamWindow -= bytes;
    }

    void updateConnection(long increment) {
        connectionWindow = checkedWindowIncrease(
                connectionWindow, increment);
    }

    void updateStream(long increment) {
        streamWindow = checkedWindowIncrease(
                streamWindow, increment);
    }

    void applyInitialStreamDelta(long delta) {
        // SETTINGS có thể làm stream window âm.
        long next = Math.addExact(streamWindow, delta);
        if (next > MAX_WINDOW) {
            throw new IllegalStateException("stream window overflow");
        }
        streamWindow = next;
    }

    long connectionWindow() {
        return connectionWindow;
    }

    long streamWindow() {
        return streamWindow;
    }

    private static long checkedWindowIncrease(
            long current, long increment) {
        if (increment <= 0 || increment > MAX_WINDOW) {
            throw new IllegalArgumentException("invalid WINDOW_UPDATE");
        }
        long next = Math.addExact(current, increment);
        if (next > MAX_WINDOW) {
            throw new IllegalStateException("flow-control overflow");
        }
        return next;
    }
}
~~~

Model sử dụng `long` để tránh overflow trong phép cộng, dù wire HTTP/2 window field bị giới hạn theo chuẩn. Trong flow controller thật, window cấp connection và window cấp mỗi stream là các state object riêng; một model `WindowPairModel` chỉ mô tả **một stream cụ thể** cùng connection window chia sẻ.

### JUnit 5 test

~~~java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class WindowPairModelTest {

    @Test
    void connectionHetThiStreamConCreditVanBiChan() {
        WindowPairModel model = new WindowPairModel(10, 100);

        model.send(10);

        assertEquals(0, model.connectionWindow());
        assertEquals(90, model.streamWindow());
        assertEquals(0, model.allowedNow(20, 16_384));

        model.updateConnection(5);
        assertEquals(5, model.allowedNow(20, 16_384));
    }

    @Test
    void streamHetThiConnectionConCreditVanBiChan() {
        WindowPairModel model = new WindowPairModel(100, 10);

        model.send(10);

        assertEquals(90, model.connectionWindow());
        assertEquals(0, model.streamWindow());
        assertEquals(0, model.allowedNow(20, 16_384));

        model.updateStream(7);
        assertEquals(7, model.allowedNow(20, 16_384));
    }

    @Test
    void giamInitialWindowCoTheLamStreamAm() {
        WindowPairModel model = new WindowPairModel(65_535, 20_000);

        model.applyInitialStreamDelta(-49_151);

        assertEquals(-29_151, model.streamWindow());
        assertEquals(0, model.allowedNow(10, 16_384));

        model.updateStream(30_000);
        assertEquals(849, model.allowedNow(10_000, 16_384));
    }

    @Test
    void windowUpdateKhongDuocBangKhongHoacOverflow() {
        WindowPairModel model =
                new WindowPairModel(WindowPairModel.MAX_WINDOW, 10);

        assertThrows(IllegalArgumentException.class,
                () -> model.updateStream(0));
        assertThrows(IllegalStateException.class,
                () -> model.updateConnection(1));
    }
}
~~~

Test model tốt cho invariant cơ bản, nhưng không kiểm chứng parser HTTP/2, DATA padding, SETTINGS ACK hay auto WINDOW_UPDATE của Netty. Với production, cần test ở mức frame codec và wire.

## 17. Cách kiểm thử flow-control thực tế với hai HTTP/2 endpoint

Một integration test có thể dùng client/server loopback hoặc ghép hai `EmbeddedChannel` codec, chuyển outbound byte buffers của endpoint này thành inbound của endpoint kia. Với HTTP/2 phải chạy đúng preface, SETTINGS và các ACK trước khi kiểm thử.

Kịch bản:

1. Server cấu hình `SETTINGS_INITIAL_WINDOW_SIZE=32 KiB`.
2. Client tạo một stream và cố gửi 128 KiB DATA.
3. Tạm giữ server-side application consumption theo cơ chế flow controller.
4. Quan sát client chỉ có thể phát DATA theo mức credit stream và connection.
5. Server consume 16 KiB, Netty có thể phát WINDOW_UPDATE khi đủ ngưỡng.
6. Chuyển WINDOW_UPDATE về client, xác nhận DATA có thể tiếp tục.
7. Tạo stream thứ hai, cho stream đầu tiên còn credit riêng nhưng làm connection window bằng 0.
8. Xác nhận cả hai stream bị chặn bởi connection window.
9. Gửi connection-level WINDOW_UPDATE (`streamId=0`), xác nhận stream còn credit được giải phóng.
10. Giảm `SETTINGS_INITIAL_WINDOW_SIZE` để window stream trở thành âm; xác nhận sender không tạo DATA vượt credit.
11. Reset stream khi còn queued writes và kiểm tra ByteBuf release/future result.
12. Thử malformed WINDOW_UPDATE increment 0 và window overflow, xác minh lỗi theo phạm vi stream/connection.

**Không khẳng định đã có WINDOW_UPDATE chỉ vì application callback chạy.** Phải kiểm tra Netty API/version điều phối consumption thực tế và quan sát outbound HTTP/2 frames hoặc hiệu ứng được phép gửi thêm DATA.

### Một số assertion hữu ích

| Tình huống | Kết quả mong đợi |
|---|---|
| Stream window = 0, connection > 0 | Không DATA mới cho stream đó |
| Connection window = 0, stream > 0 | Không DATA mới cho mọi stream |
| WINDOW_UPDATE stream 0 | Chỉ tăng connection window |
| WINDOW_UPDATE stream s | Chỉ tăng window stream s |
| SETTINGS_INITIAL_WINDOW_SIZE đổi | Stream windows điều chỉnh theo delta |
| Initial window giảm làm window âm | Stream ngừng DATA đến khi credit dương |
| DATA có padding | Tính đủ flow-controlled bytes |
| WINDOW_UPDATE increment = 0 | Protocol error |
| WINDOW_UPDATE làm window vượt giới hạn | Flow-control error |
| App queue đầy | Không tạo backlog ByteBuf vô hạn |
| Stream reset khi còn pending writes | Future thất bại/hủy theo API, payload được release |
| HEADERS khi DATA window = 0 | Không bị DATA flow control chặn, vẫn chịu limits riêng |

## 18. Application backpressure: cửa sổ không thay queue quota

Một server upload HTTP/2 thường nhận nhiều stream. Nếu mỗi stream có window 256 KiB và connection window 2 MiB, ứng dụng vẫn có thể:

- Copy mỗi DATA frame thêm một lần sang byte array.
- Enqueue nhiều backend jobs giữ dữ liệu đó.
- Chạy checksum/virus scan.
- Ghi tệp lớn vào filesystem có latency cao.
- Đồng thời giữ response ByteBuf cho slow clients.

Vì vậy cần các ngân sách độc lập:

| Scope | Ví dụ resource budget | Khi vượt |
|---|---|---|
| Per-stream DATA bytes | Max request/file bytes | Trả 413/reset stream theo protocol |
| Per-stream pending work | Max 2 worker chunks | Không đọc thêm từ backend, pause/admission |
| Per-connection in-flight | Tổng payload đang giữ | Bóp credit/giảm producer workload |
| Global upload concurrency | Max active uploads | Từ chối request mới có kiểm soát |
| Global temp storage | Disk quota/tenant quota | Reject trước khi ghi thêm |
| Outbound pending bytes | Watermarks và app backlog | Pause producer/timeout |
| CPU-intensive tasks | Bounded executor | Reject/load shed |

Không dùng hàng đợi vô hạn để tránh stream flow-control stalls. Làm vậy chỉ di chuyển dữ liệu từ cửa sổ transport vào heap/direct memory ứng dụng.

### Điều phối credit theo tiến độ thật

Với pipeline upload:

~~~text
HTTP/2 DATA (stream s)
      |
      v
Check request size and memory budget
      |
      v
Bounded staging buffer
      |
      v
File-I/O or storage worker
      |
      v
Worker reports bytes durably consumed / capacity freed
      |
      v
Flow credit consumption on correct EventLoop/API
      |
      v
WINDOW_UPDATE emitted when appropriate
~~~

“Durably consumed” khác với “đã copy vào queue”. Tùy mục tiêu, có thể trả flow credit khi bytes đã rời buffer bị giới hạn, không nhất thiết chờ fsync, nhưng cần bảo đảm không có queue khác tăng không giới hạn. Đặt ranh giới capacity **một lần và nhất quán**.

## 19. Fairness, starvation và scheduling

Flow control chỉ nói **được phép gửi bao nhiêu**, không bảo đảm **stream nào được gửi trước** khi connection window khan hiếm.

Ví dụ stream 1 truyền file lớn, stream 3 là request API cần phản hồi nhanh. Cả hai có stream window dương, connection chỉ còn 4 KiB. Nếu producer của stream 1 luôn ghi trước, stream 3 có thể phải đợi connection WINDOW_UPDATE.

Các cơ chế bổ sung:

- Chia nhỏ DATA để có cơ hội interleave.
- Bounded queues theo stream và limit tổng connection.
- Scheduling có fairness hoặc priority theo protocol/Netty capability thực tế.
- Không cho một stream vượt quota CPU/bandwidth khi hàng trăm stream đang hoạt động.
- Đo stream stall duration và per-stream pending bytes.
- Tách workload rất lớn hoặc low-priority vào connection riêng khi cần isolation.

HTTP/2 có lịch sử cơ chế stream priority và các mở rộng ưu tiên mới hơn; không mặc định mọi runtime hay client đều thực thi cùng một thuật toán ưu tiên. Tương thích và fairness phải được đo ở phiên bản Netty/client thực tế.

### Ví dụ một stream chậm

Nếu client đọc response stream 7 rất chậm, phía server có thể giữ DATA pending cho stream đó. Không cho stream 7 chiếm toàn bộ memory và outbound queue. HTTP/2 stream window có thể hạn chế số DATA in-flight trên wire, nhưng dữ liệu đã tạo ở ứng dụng cần per-stream bounded producer.

Cần phân biệt **flow-control stall** (chờ WINDOW_UPDATE) với **slow backend** (chưa có bytes để gửi) và **TCP congestion** (network chậm). Ba tình huống đều làm response mất thời gian nhưng có biện pháp xử lý khác nhau.

## 20. Observability: đo điều gì để biết đã nghẽn flow control?

Dữ liệu quan trọng hơn một chỉ số throughput trung bình. Một service cần biết stream nào thiếu credit, connection nào cạn window và backlog nào vẫn tăng.

| Metric gợi ý | Loại | Ý nghĩa |
|---|---|---|
| `h2_active_connections` | Gauge | Kết nối HTTP/2 đang sống |
| `h2_active_streams` | Gauge | Số stream đang hoạt động |
| `h2_stream_send_window_bytes` | Gauge có aggregate | Remaining credit theo stream |
| `h2_connection_send_window_bytes` | Gauge | Remaining connection credit |
| `h2_stream_flow_stall_seconds` | Histogram | Thời gian stream chờ credit |
| `h2_connection_flow_stall_seconds` | Histogram | Thời gian connection window bằng 0 |
| `h2_window_update_total{scope}` | Counter | WINDOW_UPDATE của stream/connection |
| `h2_data_bytes_sent_total` | Counter | DATA bytes đã emit theo accounting |
| `h2_data_bytes_received_total` | Counter | DATA bytes đã nhận |
| `h2_queued_outbound_bytes` | Gauge | Data đang chờ write |
| `h2_stream_reset_total{reason}` | Counter | RST_STREAM do timeout/limit/peer |
| `h2_eventloop_lag_seconds` | Gauge/histogram | EventLoop chậm |
| `h2_offload_queue_depth` | Gauge | Backend/executor backlog |
| `h2_allocator_used_direct_bytes` | Gauge | Direct buffer use |

Nên lấy metric từ HTTP/2 flow controllers/handlers khi version cho phép, không tự suy window bằng cách đếm `writeAndFlush()` rồi trừ bytes. Codec có thể split frames, retransmit ở TCP, chịu SETTINGS và queue, nên số byte “đã yêu cầu write” khác “đã phát DATA”.

Không dùng stream ID/connection ID/user ID làm metric label vô hạn. Ghi trace sampled theo stream khi điều tra, còn dashboard tổng hợp theo scope/reason hữu hạn.

### Phân biệt ba dấu hiệu nghẽn

| Dấu hiệu | Nghi vấn chính | Hành động |
|---|---|---|
| Connection window thường bằng 0, nhiều streams chờ | Tổng receive credit quá nhỏ hoặc peer tiêu thụ chậm | Đo peer consumption, BDP và connection budget |
| Một stream window bằng 0, stream khác chạy | Bottleneck riêng stream | Đo request body parser/storage/consumer |
| Window còn nhiều, Channel non-writable/RTT cao | TCP/outbound/network/backpressure | Xem TCP, watermark, pending writes |
| Window còn nhiều, backend queue lớn | Application production/consumption không đồng bộ | Bounded executor, admission và worker latency |
| WINDOW_UPDATE rất dày nhưng throughput thấp | Overhead/nhỏ chunk/CPU | Kiểm tra batching, chunk sizing, EventLoop |
| Tăng window làm direct memory tăng mạnh | Credit cấp nhanh hơn consumer | Giảm window hoặc thiết kế consumption/backpressure lại |

## 21. Bảo mật và tình huống lỗi đặc biệt

### 21.1. Flow-control deadlock

Nếu cả hai bên chờ nhau theo state machine không đúng, một stream có thể đứng vô thời hạn:

~~~text
Client chờ response hoàn chỉnh
Server chờ client gửi thêm DATA
Client stream window = 0
Server không trả WINDOW_UPDATE vì app chưa consume queued bytes
~~~

Giải pháp không phải luôn tăng window. Cần xác định đâu là bước đã giữ credit nhưng không thể tiến tiếp: queue đầy, callback chưa được gọi, ByteBuf bị giữ quá lâu, stream đã reset nhưng accounting chưa dọn, hoặc policy vừa dừng đọc vừa chờ dữ liệu.

Dùng timeout theo request/stream và log trạng thái flow-control, nhưng không kill toàn HTTP/2 connection chỉ vì một stream bị chậm trừ khi policy cần. Một stream bị lỗi thường có thể reset độc lập.

### 21.2. WINDOW_UPDATE bất hợp lệ

Increment bằng 0 là lỗi. Increment quá lớn làm connection/stream window vượt giới hạn cũng là lỗi. Phân loại stream-specific vs connection-wide cần theo chuẩn và Netty state machine. Không tự bắt mọi `Http2Exception` rồi “recover” bằng cách reset window về 65.535 — thao tác đó có thể che một peer không tuân thủ protocol và gây lỗi accounting nghiêm trọng.

### 21.3. Stream reset khi đang giữ DATA

Khi nhận `RST_STREAM` hoặc peer đóng connection:

- Dừng producer và hủy futures/callbacks liên quan.
- Release tất cả `ByteBuf` thuộc app, kể cả queued retained buffers.
- Dọn state theo stream và timers.
- Không tiếp tục gửi DATA cho stream đã reset.
- Không gọi consumption trên stream đã không còn tồn tại nếu API không cho phép.
- Ghi metrics và tránh leak connection credit.

Flow-control accounting sau reset phải tuân theo Netty API và lifecycle; không làm thủ công bằng các counter bất đồng bộ ngoài state controller.

### 21.4. DATA flow control không bảo vệ decompression

Một DATA payload 64 KiB có thể giải nén thành nhiều MiB ở tầng ứng dụng. HTTP/2 window tính **wire DATA payload**, không phải decompressed bytes. Nếu dùng content-encoding, phải giới hạn expansion ratio, output bytes, thời gian CPU và depth của định dạng nén.

### 21.5. TLS không thay thế flow control

`SslHandler` bảo vệ kênh truyền, HTTP/2 frame codec quản lý DATA flow control, TCP quản lý truyền byte ở transport. Cả ba đều có thể có buffer. Sử dụng TLS và ALPN đúng không loại bỏ rủi ro memory exhaustion từ app queue hoặc body không giới hạn.

## 22. Anti-pattern thường gặp

| Anti-pattern | Vì sao sai | Cách sửa |
|---|---|---|
| Chỉ kiểm tra stream window | Connection window có thể bằng 0 | Luôn xét cả hai |
| Chỉ kiểm tra connection window | Stream riêng có thể bằng 0/âm | Theo dõi stream windows |
| Dùng SETTINGS_INITIAL_WINDOW_SIZE để tăng connection window | Setting chỉ thay initial window của stream | Dùng connection-level WINDOW_UPDATE theo protocol |
| Tính flow bytes bằng payload mà bỏ padding | Credit bị account sai | Bao gồm padding đúng contract |
| Trừ 9-byte frame header khỏi flow window | HTTP/2 frame header không flow-controlled | Chỉ DATA payload theo chuẩn |
| Coi isWritable = có HTTP/2 credit | Hai cơ chế độc lập | Dùng codec/controller và bounded queue |
| Trả credit ngay khi enqueue bất kể queue capacity | Backpressure không tới sender | Chỉ credit theo ngân sách đã giải phóng |
| Không trả credit khi đã discard DATA | Peer có thể stall | Return/consume đúng số bytes |
| Gọi consumeBytes hai lần | Flow controller có thể overflow/sai cửa sổ | Một owner accounting duy nhất |
| Dùng shared body counter cho mọi stream | Stream này ảnh hưởng stream khác | Per-stream state/handler |
| Một vòng lặp read file và write mọi chunk | Tạo ByteBuf vô hạn trước khi có credit | Demand-driven bounded producer |
| Tăng window vô hạn để chữa throughput | Memory pressure, không chữa backend chậm | Đo BDP và consumption |
| Tưởng HEADERS/PING bị DATA flow-control | Bỏ sót flood controls | Header limits, concurrent streams, rate limit |
| Chặn EventLoop để đợi WINDOW_UPDATE | Làm đình trệ chính window processing | Async callbacks, không block |
| Quên release DATA frame sau handler | Direct memory leak | Netty ownership/ReferenceCountUtil |
| Coi WINDOW_UPDATE là ACK ghi file thành công | Sai semantics | Application-level commit/response |
| Dùng WINDOW_UPDATE của stream 0 cho mọi stream | Không mở khóa stream window riêng | Stream-specific credit cũng cần |
| Giữ state sau RST_STREAM | Leak và write lên stream đóng | Cleanup theo lifecycle |
| Test model thuần Java rồi tuyên bố codec đã đúng | Không kiểm tra wire/SETTINGS/padding | Integration test HTTP/2 thực |

## 23. Checklist triển khai HTTP/2 flow control

Trước khi phát hành một server hoặc client HTTP/2 có streaming payload:

- Đã phân biệt send/receive windows và hai hướng của kết nối?
- Đã hiểu connection window khác stream window?
- Đã kiểm tra `WINDOW_UPDATE` với stream ID 0 và stream ID cụ thể?
- Có biết `SETTINGS_INITIAL_WINDOW_SIZE` không cập nhật connection window?
- Có xử lý stream window âm khi initial size giảm?
- Đã tính đúng DATA padding và 9-byte frame header?
- Có max frame/body size và giới hạn stream concurrency độc lập?
- Có per-stream state và quota, không shared mutable state sai?
- DATA frames/ByteBuf có được release đúng ownership?
- Có delayed consumption/backpressure khi backend chậm?
- Có bounded outbound queues và demand-driven producer?
- Có xử lý RST_STREAM, GOAWAY, timeout, connectionInactive và cancellation?
- Có tránh blocking file/DB/HTTP calls trên EventLoop?
- Có phân biệt Netty isWritable, HTTP/2 credit và TCP congestion?
- Có metrics cho connection/stream stalls, WINDOW_UPDATE và queue bytes?
- Đã test hai stream đồng thời, một stream stall và connection window cạn?
- Có test SETTINGS update âm, WINDOW_UPDATE zero/overflow và padding?
- Có integration test với hai HTTP/2 endpoints, preface/SETTINGS/ACK thật?
- Có đánh giá memory/disk ngân sách khi tăng flow windows?
- Có giới hạn HEADERS/SETTINGS/PING ngoài DATA flow control?

### Câu hỏi tự kiểm tra

1. **Vì sao HTTP/2 có hai cấp flow control?** Để giới hạn DATA ở cả từng stream và tổng kết nối cùng lúc.
2. **Một stream còn 32 KiB window, connection còn 0, có gửi DATA được không?** Không.
3. **Connection còn 64 KiB, stream window 0 thì sao?** Stream đó không gửi DATA; stream khác còn window có thể gửi.
4. **Connection initial window mặc định là bao nhiêu?** 65.535 octets.
5. **`SETTINGS_INITIAL_WINDOW_SIZE` thay cửa sổ nào?** Initial window của stream, không phải connection.
6. **Giảm SETTINGS có thể tạo window stream âm không?** Có; sender phải chờ credit trở lại dương.
7. **`WINDOW_UPDATE(streamId=0)` tăng gì?** Connection window của phía nhận frame.
8. **`WINDOW_UPDATE(streamId=7)` tăng gì?** Stream 7 window, không tự tăng connection.
9. **WINDOW_UPDATE increment=0 có hợp lệ không?** Không.
10. **Giới hạn window tối đa theo protocol?** `2^31 - 1`.
11. **HEADERS có tiêu thụ DATA flow-control credit không?** Không, vẫn phải có giới hạn riêng.
12. **Padding của DATA có bị tính vào flow control không?** Có, gồm payload padding theo chuẩn.
13. **9-byte HTTP/2 frame header có bị trừ vào DATA window không?** Không.
14. **`isWritable() == true` có chứng minh stream window dương không?** Không.
15. **WINDOW_UPDATE có nghĩa file upload đã commit không?** Không.
16. **Nếu listener chỉ enqueue dữ liệu mà trả full credit ngay thì rủi ro gì?** Queue có thể tăng vô hạn và làm mất tác dụng backpressure.
17. **Vì sao phải tránh chặn EventLoop?** Vì cùng EventLoop cần xử lý DATA, WINDOW_UPDATE và nhiều Channel/stream khác.
18. **Một `Http2StreamChannel` có TCP socket riêng không?** Không; các stream chia sẻ parent HTTP/2 connection.
19. **Tăng stream window mà không tăng connection window có thể không tăng throughput?** Có, nếu connection window đang là bottleneck.
20. **EmbeddedChannel của một stream handler có tự test HTTP/2 flow-control wire không?** Không; cần tích hợp frame codec và trao đổi WINDOW_UPDATE/SETTINGS thật.
21. **Tại sao tăng window làm tăng rủi ro memory?** Peer có thể gửi nhiều DATA trước khi app thực sự giải phóng buffers.
22. **Nếu gửi RST_STREAM khi còn pending ByteBuf thì phải làm gì?** Hủy producer và release theo ownership.
23. **Flow control và TCP congestion control có giống nhau không?** Không; một cái quản lý receive capacity ở HTTP/2, một cái quản lý transport/network congestion.
24. **Có được dùng cùng một counter bodyBytes cho mọi stream không?** Không nếu đó là quota per-request; cần per-stream state.

**Ghi nhớ:** Khi gửi một HTTP/2 DATA frame, phía gửi phải có **đồng thời connection credit và stream credit**. DATA tiêu thụ cả hai; `WINDOW_UPDATE(streamId=0)` bổ sung connection credit còn `WINDOW_UPDATE(streamId=s)` bổ sung stream credit. `SETTINGS_INITIAL_WINDOW_SIZE` chỉ điều chỉnh stream windows, có thể khiến một stream window âm khi bị giảm. Flow control quản lý DATA bytes, không bảo đảm request đã commit hoặc bảo vệ mọi frame. Trong Netty, kết hợp `Http2FrameCodec`/`Http2MultiplexHandler` hoặc low-level `Http2FrameListener` với ByteBuf ownership, producer có giới hạn, EventLoop non-blocking và test wire-level để đạt backpressure thật sự mà không dồn dữ liệu sang hàng đợi vô hạn.
