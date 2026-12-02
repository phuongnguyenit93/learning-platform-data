# Nén WebSocket và chi phí bộ nhớ

Một WebSocket connection có thể tồn tại hàng giờ và mang hàng nghìn thông điệp nhỏ: sự kiện chat, giá chứng khoán, telemetry IoT, dashboard, JSON API hoặc payload nhị phân. Khi dữ liệu chứa nhiều ký tự lặp lại, **nén WebSocket** giúp giảm byte trên mạng, nhưng không miễn phí: compressor/decompressor cần trạng thái, buffer và CPU; mỗi kết nối có thể duy trì context trong suốt vòng đời socket. Nếu triển khai cho hàng chục nghìn Channel, một lựa chọn compression tưởng như đơn giản có thể làm tăng đáng kể heap/direct/native memory, EventLoop latency và queue backlog.

Extension được sử dụng phổ biến là **`permessage-deflate`** (RFC 7692). Hai bên thương lượng extension trong HTTP/1.1 Upgrade handshake qua `Sec-WebSocket-Extensions`. Chỉ sau khi chấp nhận extension, codec mới được quyền đánh dấu và giải nén message theo quy tắc WebSocket. Ứng dụng **không được** tự giải nén tất cả frame mà không biết kết quả thương lượng, cũng không được coi `maxFramePayloadLength` là giới hạn tuyệt đối của dữ liệu sau giải nén.

Bài thuộc chương **WebSocket** của module `RUNTIME_NETWORK_ENGINE_NETTY`. Module học xây dựng client/server mạng bất đồng bộ với Netty, EventLoop, Channel, pipeline handler, codec và TCP/UDP, kết hợp `ByteBuf`, reference counting, backpressure, TLS và `EmbeddedChannel`. Chủ đề bài này là **nén WebSocket và chi phí bộ nhớ**: nắm đúng wire format, điều khoản negotiation, trade-off context takeover, giới hạn decompression, thiết kế pipeline Netty 4.x, chiến lược vận hành và kiểm thử.

## 1. WebSocket compression giải quyết việc gì?

WebSocket framing chuẩn truyền các message dưới dạng `TextWebSocketFrame`, `BinaryWebSocketFrame` hoặc các frame continuation. Một thông điệp JSON thường có cấu trúc lặp lại:

~~~json
{"type":"sensor","device":"s-42","temperature":24.1}
{"type":"sensor","device":"s-42","temperature":24.2}
{"type":"sensor","device":"s-42","temperature":24.3}
~~~

DEFLATE có thể tận dụng chuỗi ký tự lặp để giảm kích thước. Lợi ích dễ thấy trong những trường hợp gửi nhiều message có redundancy; lợi ích thấp hơn với ảnh JPEG, video, ZIP hay dữ liệu đã được nén.

~~~text
Ứng dụng phía gửi                    Ứng dụng phía nhận
        |                                    ^
        v                                    |
  text / binary                        text / binary
        |                                    ^
        v                                    |
  Compression encoder                  Decompression decoder
  (khi đã thương lượng)                (khi đã thương lượng)
        |                                    ^
        v                                    |
  WebSocket framing ----------------> WebSocket framing
        |                                    ^
        v                                    |
  TLS (nếu wss://) ==================> TLS (nếu wss://)
        |                                    ^
        v                                    |
              TCP connection
~~~

Nén có hai mặt:

| Lợi ích tiềm năng | Chi phí / rủi ro |
|---|---|
| Ít payload bytes trên network | CPU chạy DEFLATE/inflate |
| Giảm bandwidth cho message lặp | Memory cho context, zlib và output buffers |
| Có thể giảm thời gian chuyển tải qua mạng chậm | Tăng latency với message ngắn/CPU bận |
| Giảm lượng byte cần ghi qua socket | Compressed message có thể phình to khi decode |
| Context takeover cải thiện tỷ lệ nén xuyên message | Giữ lịch sử lâu hơn, tăng trạng thái per-connection và rủi ro side-channel |
| Hợp với dữ liệu text có lặp | Ít hoặc không lợi với dữ liệu entropy cao |

**Bật compression không tự động tối ưu hiệu năng.** Mục tiêu là giảm tổng chi phí hệ thống ở workload thực, không phải đạt tỷ lệ nén cao nhất bằng mọi giá.

## 2. Phân biệt WebSocket frame, message và phần dữ liệu được nén

WebSocket protocol cho phép một **message** bị phân mảnh thành nhiều frame. `permessage-deflate` là extension định nghĩa cách nén **toàn message**, không phải mỗi frame là một gzip file độc lập.

~~~text
Message M: "abcdef ... xyz"

Không phân mảnh:
  [TEXT FIN=1] payload = compressed bytes

Có phân mảnh:
  [TEXT FIN=0 RSV1=1] compressed bytes part 1
  [CONT FIN=0 RSV1=0] compressed bytes part 2
  [CONT FIN=1 RSV1=0] compressed bytes part 3

Control frame có thể xen giữa:
  [PING FIN=1 RSV1=0] không nén
~~~

Ở message được nén:

- Bit **`RSV1`** báo message sử dụng extension compression, thường xuất hiện trên **frame dữ liệu đầu tiên** của message.
- Continuation frames của cùng message không tự bật lại `RSV1`.
- Control frames (`Ping`, `Pong`, `Close`) **không được nén** bằng permessage-deflate.
- Các trường opcode, FIN, masking và payload length của WebSocket vẫn phải hợp lệ.
- Không gửi frame với `RSV1=1` cho một peer **chưa thương lượng** compression.

Nếu chỉ nhìn một continuation frame rồi đưa riêng payload đó vào một `Inflater` mới, parser có thể lỗi vì context và ranh giới message không đúng. Netty extension decoder phải quản lý đủ trạng thái framing.

### Raw DEFLATE không phải ZIP hay gzip

`permessage-deflate` dựa trên DEFLATE với quy tắc extension riêng cho message boundaries và trailer. Nó **không** thêm ZIP archive container hay gzip header/trailer vào WebSocket message. Đừng tạo output từ `GZIPOutputStream` rồi đánh dấu `RSV1` và gọi đó là permessage-deflate hợp lệ.

Việc xử lý các byte kết thúc DEFLATE stream, context reset và flush mode là trách nhiệm implementation compression theo RFC 7692; ứng dụng nên dùng codec Netty thay vì tự nối/cắt magic bytes theo suy đoán.

### Text và binary đều có thể được nén

Compression không dành riêng cho text. `BinaryWebSocketFrame` cũng có thể được nén nếu dữ liệu hưởng lợi. Ngược lại, nhiều frame text ngắn có thể **tăng kích thước** sau nén vì overhead. Nên xây chính sách compression bằng phép đo, không chỉ dựa vào class `TextWebSocketFrame`.

## 3. Thương lượng Sec-WebSocket-Extensions trong HTTP Upgrade

Client đề xuất extension trong request, server trả về cấu hình thực sự được chấp nhận:

~~~http
GET /ws HTTP/1.1
Host: example.test
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==
Sec-WebSocket-Version: 13
Sec-WebSocket-Extensions: permessage-deflate; client_no_context_takeover; server_no_context_takeover

~~~

Response khi server chấp nhận:

~~~http
HTTP/1.1 101 Switching Protocols
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Accept: s3pPLMBiTxaQ9kYGzzhZRbK+xOo=
Sec-WebSocket-Extensions: permessage-deflate; client_no_context_takeover; server_no_context_takeover

~~~

Đây là **ví dụ về kết quả negotiation**, không có nghĩa server phải chọn đúng tham số trên với mọi client. Kết quả thực tế phụ thuộc đề xuất hợp lệ, policy server và khả năng codec.

Nếu không chấp nhận compression, server có thể hoàn tất handshake WebSocket **mà không** trả `permessage-deflate`. Khi đó message đi qua WebSocket framing bình thường, các bit RSV phải được kiểm tra theo protocol không có extension.

**Tuyệt đối không phản hồi chấp nhận một extension/parameter bất hợp lệ hoặc không phù hợp offer.** RFC 7692 có quy tắc cụ thể cho những tham số client/server được phép đề xuất và xác nhận. Với WebSocket client/server của Netty, để extension handler thực hiện negotiation thay vì nối chuỗi response header tùy tiện.

### Các tham số quan trọng

| Tham số | Áp dụng cho hướng nào? | Tác dụng |
|---|---|---|
| `server_no_context_takeover` | Server → client | Server không dùng lại lịch sử nén từ message trước |
| `client_no_context_takeover` | Client → server | Client không dùng lại lịch sử nén từ message trước |
| `server_max_window_bits=N` | Server → client | Đàm phán giới hạn sliding-window bits theo rule RFC |
| `client_max_window_bits=N` | Client → server | Đàm phán giới hạn sliding-window bits theo rule RFC |
| Không có no-context-takeover | Tùy chiều | Cho phép tái sử dụng context khi negotiation hợp lệ |

Với `window_bits`, giá trị theo protocol nằm trong khoảng **8–15**, nhưng support thực tế phụ thuộc codec/underlying zlib implementation và Netty version. Đừng tự giả định mọi mức đều được hỗ trợ hoặc handler tự nhận mọi chuỗi extension client gửi. `client_max_window_bits` ở client offer có thể có trường hợp không kèm giá trị theo RFC; response phải đáp ứng cú pháp và quy tắc negotiation tương ứng.

### Không được suy luận quyền từ extension header

`Sec-WebSocket-Extensions` là negotiation **transport encoding**, không phải authentication:

- Bên gửi header không tự chứng minh người dùng đã đăng nhập.
- `permessage-deflate` không phải encryption.
- Server vẫn phải xác thực Origin, cookie/token/session và authorization phù hợp.
- `wss://` bảo vệ transport bằng TLS, nhưng payload sau decrypt/decompress vẫn phải được xác thực và validate.

Nếu hai bên không thống nhất extension, **đừng cố nhận message với RSV1 bật** để “tương thích”. Việc nới lỏng protocol validation có thể khiến frame decoder và security boundary không nhất quán.

## 4. Context takeover là gì?

DEFLATE dùng dictionary/sliding-window history để tìm chuỗi lặp. Nếu **context takeover** được cho phép, compressor có thể dùng lịch sử từ message trước để nén message sau cùng chiều; decompressor đối ứng cũng phải giữ state phù hợp.

~~~text
CÓ context takeover (hướng server -> client):

Message 1: {"type":"sensor","device":"alpha",...}
         |
         v
History H1 được giữ lại
         |
         v
Message 2: {"type":"sensor","device":"alpha",...}
         |
         +--> tận dụng nội dung giống H1
              -> có thể nén nhỏ hơn

KHÔNG context takeover:

Message 1 -> nén -> reset context cho message kế tiếp
Message 2 -> nén với lịch sử mới -> reset tiếp
~~~

**Context takeover là theo chiều.** Server và client có thể đồng ý điều khoản khác nhau cho hai hướng. `server_no_context_takeover` không tự buộc client phải không takeover; `client_no_context_takeover` không tự buộc server phải không takeover.

### Trade-off

| Cấu hình | Lợi ích | Chi phí |
|---|---|---|
| Cho context takeover | Có thể nén tốt hơn với nhiều message giống nhau | Lịch sử/codec state kéo dài và tăng khả năng rò rỉ qua tỷ lệ nén |
| Không takeover | Cô lập lịch sử giữa các message, dễ phân tích memory/lifetime | Có thể giảm hiệu quả nén, phải reset context thường xuyên |
| Sliding window nhỏ hơn | Giảm yêu cầu lịch sử trong một số implementation | Ít mẫu lặp xa, hỗ trợ phụ thuộc codec |
| Giảm compression level | Ít CPU hơn trong nhiều workload | Tỷ lệ nén thấp hơn |
| Không bật compression | Đơn giản, ít CPU/codec state và loại bỏ side-channel từ compression đó | Tốn băng thông hơn cho payload dễ nén |

**Không context takeover không có nghĩa bộ nhớ nén bằng 0.** Codec vẫn có đối tượng, working buffers, bookkeeping và có thể giữ allocation giữa các message. Muốn biết con số thật phải đo theo Netty/zlib version và allocator.

## 5. Chi phí bộ nhớ không chỉ là sliding-window 32 KiB

Một định nghĩa sơ lược:

~~~text
Một WebSocket connection khi có compression:

Channel / pipeline / session state
   |
   +-- WebSocket decoder/encoder
   |
   +-- Deflate compressor state (outbound)
   |      +-- history, tables, working buffers
   |
   +-- Inflate decompressor state (inbound)
   |      +-- history, internal buffers
   |
   +-- Compressed inbound ByteBuf(s)
   +-- Expanded/decompressed ByteBuf(s)
   +-- Fragment aggregator buffers
   +-- Business DTO/cache/queue
   +-- Pending outbound WebSocket frames
   +-- TLS buffers (nếu WSS)
~~~

Ngay cả khi DEFLATE dictionary window tối đa thường được nhắc đến như `2^15 = 32 KiB`, **tổng native/heap memory của compressor và decompressor không có nghĩa luôn đúng 32 KiB**. Zlib có hash tables, state, input/output buffers và overhead; phiên bản codec, compression level, window bits, context takeover, allocator và cách Netty chia frame đều ảnh hưởng số đo.

Giả sử tải giả định có **20.000 WebSocket connections**, mỗi connection tăng trung bình **100 KiB memory** do compression state + buffer/queue phát sinh:

\[
20\,000 \times 100\ \mathrm{KiB}
  = 1\,953.125\ \mathrm{MiB}
  \approx 1.91\ \mathrm{GiB}
\]

100 KiB **chỉ là con số giả định để minh họa quy mô**, không phải spec của Netty. Nếu mỗi Channel tăng 30, 100 hoặc 250 KiB, ngân sách tổng khác nhau rất lớn. Hãy đo chênh lệch thực khi bật/tắt compression dưới cùng workload.

### Ước tính capacity đúng phạm vi

Một mô hình ngân sách:

\[
M_{\mathrm{process}} \approx
N \times
  (M_{\mathrm{channel}} +
   M_{\mathrm{compression}} +
   M_{\mathrm{application}} +
   M_{\mathrm{queued}})
+ M_{\mathrm{shared}}
\]

Trong đó:

- `N`: số Channel đồng thời đang tồn tại.
- `M_channel`: object Channel, pipeline, TLS state, handler/session metadata.
- `M_compression`: codec state + working buffers và history.
- `M_application`: business state, subscription, message processing.
- `M_queued`: inbound aggregate, outbound pending, executor/task buffers.
- `M_shared`: allocator arenas, thread stacks, event loops và các pool dùng chung.

Không coi `M_queued` là hằng số. Nó thường tăng mạnh khi client đọc chậm, fan-out lớn hoặc backend chậm. Bộ nhớ này có thể lấn át chi phí codec state.

### Heap, direct và native memory

Trong Netty:

- Java objects và `byte[]` có thể nằm trên heap.
- Pooled/unpooled `ByteBuf` có thể dùng heap hoặc direct memory.
- JDK/zlib native implementation có thể dùng native resources ngoài Java heap.
- TLS có thêm working buffers và trạng thái handshake/session.
- Temporary copies/aggregation có thể khiến compressed và decompressed payload cùng tồn tại một lúc.

Do đó JVM `-Xmx` không phải ranh giới cứng cho tổng RSS của process. Theo dõi cả heap, direct memory, JVM native memory, buffer allocator, GC và OS/container RSS.

## 6. Kích thước trên wire khác kích thước sau giải nén

Một message có thể dễ nén vì chứa dữ liệu lặp lại. Ví dụ:

~~~text
Input trước nén:        1 MiB ký tự lặp
WebSocket compressed:   4 KiB (chỉ ví dụ)
Sau giải nén:           1 MiB

Tỷ lệ expansion ví dụ:
  1 MiB / 4 KiB = 256 lần
~~~

Tỷ lệ này có thể lớn hơn trong một số payload do attacker tạo. **Compression bomb** khai thác điều đó: gửi một frame nhỏ (dễ vượt qua max compressed frame check), rồi khiến decoder tạo output lớn hoặc tốn CPU.

Phân biệt rõ:

| Giới hạn | Đơn vị kiểm soát | Đặt ở đâu? |
|---|---|---|
| Max inbound WebSocket **frame payload** | Byte đã được đóng frame trên wire | Frame decoder / `WebSocketServerProtocolHandler` |
| Max **expanded message** | Byte sau extension decompression và reassembly | Sau decompression, trước business allocations |
| Max **fragment count** | Số continuation frames | Protocol/business state nếu cần |
| Max **compression ratio** | Expanded bytes / compressed bytes | Logic/thành phần quan sát ở codec boundary |
| Max **CPU/time** | Thời gian inflate/deflate | Circuit breaker, profiling, protocol design |
| Max **concurrent inflations** | Số tác vụ/state active | Admission/worker model |
| Max **outbound queue bytes** | Byte waiting before socket/codec | Per-Channel bounded producer |

`WebSocketFrameAggregator(maxContentLength)` giới hạn message tổng hợp mà nó nhìn thấy. Nhưng nếu decompressor đã phình một frame rất lớn **trước khi** aggregator kiểm tra giới hạn, cấp phát đỉnh có thể vẫn xảy ra. Vì vậy **phải xác minh thứ tự extension decoder và aggregator trong pipeline thực tế**; với workload không đáng tin, cần giới hạn expansion tại hoặc trước tầng inflater khi thư viện hỗ trợ, không chỉ kiểm tra độ dài sau decode.

### Vì sao maxFramePayloadLength không phải max file size?

`maxFramePayloadLength` giới hạn một frame, không giới hạn tổng số frames trong một message hoặc số messages trên một connection. Một client có thể gửi nhiều fragments nhỏ cho một message rất lớn. Compression khiến sự khác biệt giữa wire-size và decoded-size còn lớn hơn.

Muốn bảo vệ tốt cần kiểm tra:

1. Wire-level max frame.
2. Post-inflate max message.
3. Business-level max request.
4. Tổng in-flight bytes và số message/connection.
5. Timeout và rate limits.
6. Hành vi khi frame/message vượt ngưỡng (thường Close 1009 hoặc policy reset/close).

## 7. CPU của DEFLATE chạy ở đâu trong Netty?

WebSocket compression handlers được gắn vào `ChannelPipeline`. Khi inbound/outbound WebSocket frames đi qua codec, công việc compression/decompression thường được thực hiện trên **EventLoop của Channel** trong pipeline thông thường.

~~~text
NioEventLoop thread
      |
      +--> Read TCP bytes
      +--> TLS decrypt (nếu có)
      +--> WebSocket frame decode
      +--> Inflate compressed message
      +--> WebSocket business handler
      +--> Encode/deflate outbound frames
      +--> Flush socket
      |
      +--> Các Channel khác cùng EventLoop cũng cần thời gian
~~~

Nếu một client ép server inflate nhiều message có expansion cao, EventLoop có thể bị chiếm thời gian và làm chậm các Channel **không liên quan** cùng loop. Tương tự, server có thể block EventLoop khi cố nén hàng nghìn response lớn trong một callback.

Không dùng `Thread.sleep()`, JDBC, `Future.get()`, `CompletableFuture.join()` hoặc file I/O blocking trong handler để “đợi nén xong”. Nếu cần chuyển compression custom/CPU-heavy sang executor, phải giữ thứ tự frames/messages, ownership của `ByteBuf`, deadlines, bounded queue và callback quay về đúng EventLoop; không sửa protocol codec state tùy tiện từ worker thread.

### Vì sao nén chưa chắc giảm latency?

Độ trễ tổng quát có thể xem là:

\[
T_{\mathrm{total}} =
T_{\mathrm{encode}} +
T_{\mathrm{network}} +
T_{\mathrm{decode}} +
T_{\mathrm{application}}
\]

Nếu payload rất nhỏ, giảm `T_network` không bù được `T_encode` và `T_decode`, nhất là trong mạng LAN. Với kết nối chậm và JSON lớn, nén có thể mang lại lợi ích rõ hơn. Cách đúng là benchmark **không nén / context takeover / no-context takeover** ở các mức tải, kích thước và entropy payload.

## 8. Bảo mật compression: side channel và dữ liệu bí mật

Các tấn công kiểu CRIME/BREACH khai thác việc kích thước ciphertext/packet sau nén tiết lộ một phần thông tin về plaintext có cấu trúc. Tương tự, nếu một attacker có thể điều khiển một phần dữ liệu được nén chung với **secret** (token, CSRF token, private account data), sự thay đổi kích thước message có thể tạo side channel trong một số threat models.

Ví dụ:

~~~text
Message payload trước nén:
  session_secret = [SECRET]
  attacker_echo = [ATTACKER_CONTROLLED_TEXT]

Cùng compression context:
  kích thước sau nén có thể phụ thuộc vào
  sự trùng lặp giữa dữ liệu attacker và secret.
~~~

Biện pháp:

- **Không nén thông điệp chứa secret nhạy cảm** khi có dữ liệu do attacker kiểm soát trong cùng compression context.
- Tránh echo dữ liệu không tin cậy cạnh secret/credential.
- Tách session/connection/stream theo security boundary nếu cần.
- Cân nhắc tắt compression cho kênh authentication hoặc dữ liệu nhạy cảm.
- `server_no_context_takeover`/`client_no_context_takeover` giúp giảm tái sử dụng lịch sử xuyên message, nhưng **không loại bỏ nguy cơ trong cùng một message**.
- Không coi TLS là cách chữa compression side channel; attacker có thể quan sát kích thước dữ liệu đã mã hóa ở một số mô hình tấn công.
- Áp dụng Origin/authentication/authorization và tránh lộ kích thước phản hồi bí mật trong API.

**Compression không thay TLS**; TLS không thay input validation; WebSocket handshake 101 không thay application authentication. Đây là các lớp bảo vệ khác nhau.

## 9. Bảng lựa chọn chính sách cho từng workload

| Workload | Đặc điểm | Chính sách gợi ý |
|---|---|---|
| Chat text/JSON lặp | Message vừa/nhỏ, pattern lặp | Thử permessage-deflate, đo CPU/RSS và p99 |
| WebSocket telemetry nhỏ, tần suất cao | Nhiều frame bé, CPU quan trọng | Có thể tắt nén để giảm overhead |
| Dashboard gửi JSON lớn | Lặp field names, bandwidth có giá | Thử nén với quota expanded bytes |
| Transfer ảnh JPEG/MP4/ZIP | Đã nén | Thường tắt WebSocket compression |
| Message chứa token/secret trộn user input | Side-channel nhạy cảm | Ưu tiên tắt compression hoặc tách luồng dữ liệu |
| 50.000–100.000 active sockets | Per-connection state nhân lên lớn | Đo memory trước/sau, cân nhắc no-context hoặc no-compression |
| Backend CPU-bound | EventLoop latency cao | Không bật nén mặc định; benchmark isolation |
| Mạng mobile RTT cao, băng thông nhỏ | Chi phí network đáng kể | Cân nhắc nén sau khi đo bandwidth/CPU |
| Client không hỗ trợ compression | Không có extension offer | WebSocket hoạt động không nén |

Không chọn chỉ theo “text vs binary”. Hãy dựa trên **kích thước, entropy, tốc độ gửi, số kết nối, thiết bị client, bảo mật và giới hạn tài nguyên**.

## 10. Cài compression vào ServerBootstrap Netty 4.x

Netty 4.x cung cấp `WebSocketServerCompressionHandler` trong package `io.netty.handler.codec.http.websocketx.extensions.compression`. Handler này tham gia negotiation `permessage-deflate` và phối hợp cài codec extension phù hợp. `WebSocketServerProtocolHandler` được cấu hình **allowExtensions = true** để cho phép các RSV bits đã thương lượng.

Pipeline mẫu HTTP/1.1 → WebSocket:

~~~text
[Socket/TLS]
      |
      v
HttpServerCodec
      |
      v
HttpObjectAggregator (bounded HTTP handshake body)
      |
      v
Origin/Auth/RateLimit HTTP guard (nếu có)
      |
      v
WebSocketServerCompressionHandler   <- negotiation
      |
      v
WebSocketServerProtocolHandler      <- Upgrade + WebSocket codec
      |
      v
WebSocketFrameAggregator            <- bounded fragmented message
      |
      v
BoundedWebSocketHandler             <- post-decode app payload
~~~

**Thứ tự quan trọng:** extension negotiation handler phải nhìn thấy HTTP Upgrade handshake tại đúng vị trí. Không tự chèn một `Deflater`/`Inflater` hoặc `WebSocketDeflateDecoder` ở vị trí tùy ý rồi hy vọng chúng tự nhận ra kết quả `Sec-WebSocket-Extensions`. Netty handshaker/extension handler sẽ thay đổi pipeline theo version và handshake.

### Java 17: khởi động server có permessage-deflate

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.http.HttpObjectAggregator;
import io.netty.handler.codec.http.HttpServerCodec;
import io.netty.handler.codec.http.websocketx.WebSocketFrameAggregator;
import io.netty.handler.codec.http.websocketx.WebSocketServerProtocolHandler;
import io.netty.handler.codec.http.websocketx.extensions.compression.WebSocketServerCompressionHandler;

public final class CompressedWebSocketServer {
    private CompressedWebSocketServer() {}

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();

        try {
            Channel server = new ServerBootstrap()
                    .group(boss, workers)
                    .channel(NioServerSocketChannel.class)
                    .childOption(ChannelOption.TCP_NODELAY, true)
                    .childOption(ChannelOption.WRITE_BUFFER_WATER_MARK,
                            new WriteBufferWaterMark(32 * 1024, 64 * 1024))
                    .childHandler(new ChannelInitializer<SocketChannel>() {
                        @Override
                        protected void initChannel(SocketChannel ch) {
                            ChannelPipeline p = ch.pipeline();

                            // Demo ws:// loopback. Với wss://, SslHandler
                            // phải nằm trước HTTP codec.
                            p.addLast("httpCodec",
                                    new HttpServerCodec(4096, 8192, 8192));
                            p.addLast("httpAggregate",
                                    new HttpObjectAggregator(8192));

                            // Production: đặt HTTP Origin/auth guard
                            // trước bước chấp nhận handshake 101.

                            p.addLast("compression",
                                    new WebSocketServerCompressionHandler());

                            p.addLast("wsProtocol",
                                    new WebSocketServerProtocolHandler(
                                            "/ws",
                                            null,        // Không chọn subprotocol
                                            true,        // allowExtensions
                                            16 * 1024)); // max frame payload

                            p.addLast("wsAggregate",
                                    new WebSocketFrameAggregator(
                                            64 * 1024)); // message cap

                            p.addLast("app",
                                    new BoundedWebSocketHandler());
                        }
                    })
                    .bind("127.0.0.1", 8080)
                    .sync() // Chỉ chờ trên startup thread.
                    .channel();

            System.out.println("ws://127.0.0.1:8080/ws");
            server.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }
}
~~~

Đây là demo chỉ bind **loopback**. Nó thiếu authentication, per-principal quota, global connection cap, compression-disable policy cho dữ liệu nhạy cảm và circuit breakers theo workload. **Không mở công khai chỉ bằng cách đổi bind sang `0.0.0.0`.**

### allowExtensions=true không có nghĩa luôn dùng nén

`allowExtensions=true` cho phép protocol handler xử lý extension được thương lượng. Nếu client **không** đề xuất `permessage-deflate`, connection vẫn có thể sử dụng WebSocket **không nén**. Nếu client đề xuất nhưng server không chấp nhận, response phải bỏ extension header tương ứng.

`WebSocketServerCompressionHandler` phụ trách offer/answer, còn application cần biết policy sẽ bật nén cho endpoint nào. Nếu một route chứa dữ liệu nhạy cảm, **không lắp handler nén** trên route đó hoặc dùng pipeline/handshaker configuration bảo đảm không nhận offer. Chỉ “đừng gọi Deflater trong business handler” là không đủ khi codec đã tự động nén WebSocket frames outbound.

### Cẩn thận với constructor và phiên bản thư viện

Netty 4.x có nhiều minor versions và option constructors khác nhau cho extension handler/handshaker. Ví dụ dùng các API phổ biến ở Netty 4.1. Trong dự án thực cần xác nhận đúng version, lựa chọn compression level/context takeover/window bits và semantic của server/client extension negotiators. Không tùy tiện bổ sung tham số advanced chỉ vì xuất hiện trong RFC nếu backend compressor không hỗ trợ.

## 11. Business handler giới hạn payload đã giải nén

Trong pipeline ở mục 10, `BoundedWebSocketHandler` nhận WebSocket frames sau các extension codecs phù hợp. Mục tiêu của handler là:

- **Không tin compressed wire size** làm kích thước ứng dụng.
- Kiểm tra `frame.content().readableBytes()` trước khi giải mã String hoặc copy payload.
- Chỉ cho phép một số message types; không diễn giải tất cả frame là JSON.
- Giữ outbound queue theo ngân sách thay vì cứ ghi vô hạn.
- Không tự giải nén lại một frame đã qua extension decoder.
- Giải phóng inbound references đúng ownership.

Ví dụ này giới hạn message business 32 KiB và đơn giản hóa response thành một chuỗi `ack:...`; nó **không** lưu secret bên trong response. Không dùng echo dữ liệu attacker bên cạnh secret trên một connection đã bật compression vì nguy cơ side-channel.

### 11.1. Per-Channel outbound budget

Netty `WriteBufferWaterMark` là chỉ báo writability của Channel, nhưng ứng dụng nên có một ngân sách riêng cho **dữ liệu outbound đã tạo và đang chờ hoàn tất**.

~~~java
final class PendingOutboundBudget {
    private final long maxPendingBytes;
    private long pendingBytes;

    PendingOutboundBudget(long maxPendingBytes) {
        if (maxPendingBytes <= 0) {
            throw new IllegalArgumentException("invalid outbound limit");
        }
        this.maxPendingBytes = maxPendingBytes;
    }

    // Các lời gọi chỉ chạy trên cùng Channel EventLoop.
    boolean tryReserve(long bytes) {
        if (bytes < 0 || bytes > maxPendingBytes - pendingBytes) {
            return false;
        }
        pendingBytes += bytes;
        return true;
    }

    void release(long bytes) {
        if (bytes < 0 || bytes > pendingBytes) {
            throw new IllegalStateException("invalid budget release");
        }
        pendingBytes -= bytes;
    }

    long pendingBytes() {
        return pendingBytes;
    }
}
~~~

Đây là bộ đếm **application UTF-8 bytes đã gửi vào outbound pipeline nhưng future chưa hoàn tất**. Nó không đo được chính xác số byte đã nén hoặc số bytes nằm trong kernel socket, và không thay `Channel.isWritable()` hay global memory quota. Với nhiều concurrent writes, listener phải trả ngân sách đúng một lần kể cả khi write fail. Nếu async tasks gọi budget từ worker thread, phải schedule về EventLoop; mẫu này không dùng atomics và không thread-safe khi bị gọi tùy ý.

### 11.2. Session handler có giới hạn

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.codec.http.websocketx.*;

import java.nio.charset.StandardCharsets;

public final class BoundedWebSocketHandler
        extends SimpleChannelInboundHandler<WebSocketFrame> {

    private static final int MAX_APP_MESSAGE_BYTES = 32 * 1024;
    private final PendingOutboundBudget outbound =
            new PendingOutboundBudget(128 * 1024);

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx,
            WebSocketFrame frame) {

        if (frame instanceof TextWebSocketFrame text) {
            // ByteBuf ở vị trí business handler là decoded content
            // nếu extension decoder đã hoạt động ở upstream.
            int decodedBytes = text.content().readableBytes();

            if (decodedBytes > MAX_APP_MESSAGE_BYTES) {
                closeMessageTooBig(ctx);
                return;
            }

            // text.text() tạo String, chỉ thực hiện sau size check.
            String reply = "ack:" + text.text();
            byte[] utf8 = reply.getBytes(StandardCharsets.UTF_8);

            if (!ctx.channel().isWritable()
                    || !outbound.tryReserve(utf8.length)) {
                closeSlowConsumer(ctx);
                return;
            }

            ByteBuf bytes = Unpooled.wrappedBuffer(utf8);
            TextWebSocketFrame response =
                    new TextWebSocketFrame(bytes);

            // Ownership response/bytes chuyển cho Netty outbound.
            ChannelFuture write = ctx.writeAndFlush(response);
            write.addListener(future -> {
                // Listener thông thường chạy trên Channel EventLoop.
                outbound.release(utf8.length);

                if (!future.isSuccess()) {
                    ctx.close();
                }
            });
            return;
        }

        if (frame instanceof BinaryWebSocketFrame) {
            // Demo này chỉ chấp nhận text command.
            ctx.writeAndFlush(
                    new CloseWebSocketFrame(
                            1003, "unsupported data"))
                    .addListener(ChannelFutureListener.CLOSE);
            return;
        }

        if (frame instanceof CloseWebSocketFrame) {
            // Thông thường WS protocol handler xử lý close
            // trước business handler; chỉ là fallback.
            ctx.close();
            return;
        }

        // Ping/Pong thường do WebSocketServerProtocolHandler
        // xử lý tùy cấu hình; không phản hồi lại lần thứ hai.
    }

    private static void closeMessageTooBig(
            ChannelHandlerContext ctx) {
        ctx.writeAndFlush(new CloseWebSocketFrame(
                1009, "message too big"))
                .addListener(ChannelFutureListener.CLOSE);
    }

    private static void closeSlowConsumer(
            ChannelHandlerContext ctx) {
        ctx.writeAndFlush(new CloseWebSocketFrame(
                1013, "server overloaded"))
                .addListener(ChannelFutureListener.CLOSE);
    }

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {
        // Production: phân loại decoder exception,
        // increment metric và log có sampling.
        ctx.close();
    }
}
~~~

**Scope của ví dụ:** đây là app-level guard, không tự tạo codec hạn chế inflated bytes **trong** `Inflater`. Nếu inflater có thể cấp phát output khổng lồ trước handler, check `decodedBytes` là **quá muộn cho peak memory**. Bảo vệ production cần chọn API/version compression có giới hạn decode ở tầng phù hợp hoặc tắt compression cho endpoint không thể bảo đảm giới hạn expansion.

### Ownership cần kiểm tra

- `SimpleChannelInboundHandler<WebSocketFrame>` auto-release inbound frame sau `channelRead0()` theo mặc định.
- `TextWebSocketFrame(bytes)` outbound sở hữu ByteBuf và được chuyển cho pipeline qua `writeAndFlush`.
- Không gọi `bytes.release()` ngay sau write.
- Future listener trong ví dụ trả **ngân sách application bytes**, **không** release outbound frame thêm lần nữa.
- Nếu code tạo response rồi phát sinh exception **trước khi chuyển ownership**, cần release frame/ByteBuf và trả reservation; demo giả định construction/write hoạt động bình thường.
- `PendingOutboundBudget` chỉ đo một nhánh producer; ứng dụng có nhiều producer phải dùng cùng bộ admission/session accounting.
- Một Close frame outbound cũng dùng chút memory; khi overload nghiêm trọng có thể cần đóng Channel ngay thay vì tiếp tục enqueue dữ liệu.

### Compression không nên tạo hai bản payload tùy tiện

Nếu ứng dụng đã có `ByteBuf`, đừng bắt buộc chuyển thành String, chuyển lại thành `byte[]` và tạo thêm một `ByteBuf` trừ khi protocol thật sự cần. Mỗi copy có thể tạo thêm memory peak. Với binary message, ưu tiên schema parser đọc trực tiếp ByteBuf dưới quota, nhưng phải tuân thủ reference counting và không giữ slice chưa retained sang executor.

## 12. Phân mảnh, aggregator và giới hạn sau inflate

Một message có thể có:

- Một compressed Text frame.
- Một compressed Binary frame.
- Nhiều continuation frames của cùng message.
- Ping/Pong xen giữa các data fragments.
- Đầu ra inflate dài hơn nhiều lần wire payload.

Thứ tự trách nhiệm mong muốn:

~~~text
TCP + (TLS nếu WSS)
   |
   v
WebSocketFrameDecoder (masking, RSV/opcode, frame size)
   |
   v
Negotiated permessage-deflate decoder
   |
   v
WebSocketFrameAggregator (decoded message length cap)
   |
   v
BoundedWebSocketHandler (application decoded size cap)
~~~

Đây là **thứ tự logic**, không phải khẳng định tên handler Netty nhất định xuất hiện y hệt. `WebSocketServerCompressionHandler` có thể tự thêm/thay handler trong quá trình upgrade. Hãy kiểm tra `ctx.pipeline().names()` sau `HandshakeComplete` và test **dữ liệu compressed thật** để biết output nào chảy tới aggregator.

### Vì sao test fragmented compressed message khó hơn fragmented uncompressed?

WebSocket frame decoder chỉ nhìn thấy fragments và các RSV bits. Decompressor phải giữ đúng context của message trên nhiều fragments, biết khi nào message kết thúc, phân biệt control frames và không nhầm EOF của frame với EOF của compressed message. `WebSocketFrameAggregator` ghép message theo WebSocket semantics, nhưng **không** thay chức năng DEFLATE codec.

Không gọi `new Inflater()` cho mỗi continuation frame, và không tự cộng `frame.content().readableBytes()` trước inflater rồi gọi đó là decoded message length.

### Những hạn mức cần phối hợp

~~~text
Wire frame limit             <= 16 KiB     (demo)
Aggregated decoded message   <= 64 KiB     (demo)
Application accepted message <= 32 KiB     (demo)
Per-session pending outbound <= 128 KiB    (demo)
Global active connections    <= theo resource budget
Global direct/RSS memory     <= theo container budget
~~~

Các số chỉ là **demo**, không phải default an toàn chung cho mọi API. Với payload sau inflate, phải chứng minh giới hạn nào được áp dụng **trước** allocation lớn; nếu không chứng minh được, endpoint có nguy cơ memory exhaustion dù business handler trả 1009.

## 13. Context takeover và lifecycle của Channel

Một WebSocket connection sống lâu có thể có compressor/decompressor state sống lâu tương ứng. Với context takeover được thương lượng, codec giữ lịch sử từ message này sang message khác; nếu disable takeover, codec reset lịch sử giữa messages theo contract. **Cả hai vẫn cần cleanup khi Channel đóng.**

~~~text
Channel active
    |
    v
HTTP Upgrade + extension negotiation
    |
    v
Install extension encoder/decoder
    |
    v
Messages #1 .. #N
    |
    +-- context/history (tùy negotiation)
    +-- pending outbound ByteBuf
    +-- fragmented inbound state
    |
    v
Close handshake / Channel inactive
    |
    v
Remove/close handlers, release buffers,
cancel business tasks, release connection quota
~~~

Không giữ `WebSocketFrame` hoặc `ByteBuf` trong singleton cache sau khi Channel đã đóng. Nếu có executor xử lý inbound data, copy DTO hoặc `retain()` và release đúng mọi nhánh. Compression codec có thể giải phóng native resources khi handler bị remove/Channel close theo implementation; ứng dụng phải xác minh qua đo memory, không dựa vào GC ngay lập tức.

### Tránh chia sẻ compression state giữa người dùng

Không tạo một `Deflater` singleton dùng cho nhiều Channel để “tiết kiệm memory”. DEFLATE context có state, không thread-safe tùy implementation và có thể làm trộn dữ liệu giữa các security principals. Netty extension handler tổ chức state theo negotiated connection; không bypass bằng shared mutable compressor không kiểm soát.

Với multi-tenant WebSocket, nên tránh nén chung dữ liệu nhạy cảm của hai người dùng vào cùng compression history. Tenant/connection isolation là biện pháp quan trọng cả về correctness lẫn side channel.

## 14. Giảm CPU và peak memory bằng chính sách có điều kiện

Các ý tưởng hiệu quả:

1. **Không nén message đã compressed** như JPEG/MP4/ZIP.
2. **Không nén message cực ngắn** nếu overhead nhiều hơn lợi ích.
3. **Tắt compression trên endpoint nhạy cảm**, nhất là nơi response chứa secret và dữ liệu attacker điều khiển.
4. **Cân nhắc no-context-takeover** cho kênh có nhiều long-lived connections nếu tỷ lệ nén vẫn đủ tốt.
5. **Giới hạn number of active sockets**, không chỉ số message/s.
6. **Đo peak inflated bytes và queue memory**, không chỉ compressed outbound bandwidth.
7. **Giảm burst fan-out** tới hàng nghìn clients, dùng batching hoặc coalescing có giới hạn.
8. **Chỉ cấp phát message outbound khi producer được phép tạo thêm**.
9. **Không nén cùng message hai lần** ở business layer và WebSocket extension layer.
10. **Chọn compression level có cơ sở benchmark**, không mặc định max level là tối ưu.

### Bảng quyết định đơn giản

| Tình trạng đo được | Hướng điều chỉnh |
|---|---|
| CPU EventLoop cao, bandwidth dư | Tắt nén hoặc giảm compression level |
| Bandwidth nghẽn, CPU/RSS dư | Thử bật nén trên messages lặp, đo p99 |
| RSS tăng mạnh theo connection count | Tắt context takeover hoặc compression ở nhóm phù hợp |
| Compression ratio thấp | Tắt nén cho loại payload đó |
| GC/direct memory tăng trong các đợt burst | Hạn chế in-flight/queued payload, đo inflater allocations |
| Message chứa secret trộn dữ liệu ngoài | Tắt compression trên đường dữ liệu đó |
| Client đa dạng nhiều phiên bản | Bật fallback no-extension, test negotiation matrix |
| Handler chặn EventLoop khi nén dữ liệu lớn | Giới hạn payload, giảm CPU work hoặc đổi kiến trúc |

Netty extension negotiation chủ yếu gắn với **connection handshake**. Đổi feature flag trong server **không tự đổi extension của WebSocket connections đã tồn tại**. Khi rollout policy nén mới, thường chỉ áp dụng cho connection mới, hoặc drain/close có kiểm soát những connection cũ.

### Chú ý threshold theo message

Một ngưỡng “chỉ nén khi payload lớn hơn X byte” có thể giúp giảm overhead. Tuy nhiên khả năng cấu hình threshold theo từng message phụ thuộc Netty codec/version và cách negotiated encoder hoạt động. Không tự thêm handler thứ hai để áp threshold mà không giữ đúng RSV1/context takeover semantics. Nếu muốn chính sách rất phức tạp, cân nhắc thiết kế riêng per-endpoint hoặc codec tùy biến có kiểm thử tương thích RFC 7692.

## 15. Quan sát memory và hiệu năng trong môi trường thực

Chỉ đo network bytes là chưa đủ. Cần ít nhất ba môi trường so sánh:

- **A:** compression disabled.
- **B:** compression enabled, context takeover theo negotiation.
- **C:** compression enabled, no-context-takeover ở hướng phù hợp.

Giữ cùng số connection, message mix, payload entropy, RTT, bandwidth, allocator config, TLS và CPU limits. Chạy đủ lâu để context, pools và GC ổn định.

| Metric gợi ý | Loại | Ý nghĩa |
|---|---|---|
| `ws_active_connections` | Gauge | Số Channel WebSocket sống |
| `ws_compression_negotiated_total{mode}` | Counter | Bao nhiêu handshake bật/tắt permessage-deflate |
| `ws_inbound_wire_payload_bytes_total` | Counter | Byte sau framing/trước inflate theo instrumentation thực tế |
| `ws_inbound_decoded_bytes_total` | Counter | Byte sau decompression |
| `ws_outbound_app_bytes_total` | Counter | Byte ứng dụng tạo trước nén |
| `ws_outbound_wire_payload_bytes_total` | Counter | Byte sau encoder theo instrumentation |
| `ws_compression_ratio` | Derived | App bytes / compressed payload bytes cùng scope |
| `ws_inflate_duration_seconds` | Histogram | Thời gian giải nén |
| `ws_deflate_duration_seconds` | Histogram | Thời gian nén |
| `ws_inflate_rejected_total{reason}` | Counter | Size, time/CPU budget, invalid stream |
| `ws_pending_outbound_bytes` | Gauge | Queue ứng dụng/Netty cần đo riêng |
| `ws_eventloop_lag_seconds` | Gauge/histogram | Độ trễ EventLoop |
| `ws_messages_inflight` | Gauge | Số message chưa xử lý xong |
| `ws_compression_errors_total{reason}` | Counter | Lỗi codec/protocol |
| `jvm_memory_used_bytes` | Gauge | Heap, non-heap theo exporter |
| `netty_allocator_used_direct_bytes` | Gauge/estimate | Direct buffer use nếu metric hỗ trợ |
| `process_resident_memory_bytes` | Gauge | RSS thật trong OS/container |

Không dùng raw `sessionId`, user ID, IP hoặc WebSocket URI có dữ liệu cá nhân làm metric label vô hạn. Mã reason/mode nên hữu hạn. Với user-specific diagnostics, dùng structured logs/traces có sampling và kiểm soát truy cập.

### Đo đúng trước và sau codec

Để tính tỷ lệ nén phải có hai điểm đo nằm ở hai bên **compression encoder/decoder thực tế**. Nếu đặt một handler chỉ ở phía business, dữ liệu inbound có thể đã được inflate và outbound còn chưa được deflate. Đếm `frame.content().readableBytes()` ở đó không cho biết bao nhiêu byte ra mạng.

~~~text
Inbound:
  HTTP/TCP wire bytes
        |
        v
  WS frame decoding (compressed bytes)
        |
        v
  Deflate extension decoding
        |
        v
  Business handler (expanded bytes)

Outbound:
  Business handler (uncompressed payload)
        |
        v
  Deflate extension encoding
        |
        v
  WS framing + TLS + TCP bytes
~~~

Network interface bytes còn gồm HTTP/WS/TCP/TLS overhead; đừng so raw interface bytes với plaintext payload mà gọi đó là permessage-deflate ratio. Thống nhất phạm vi đo.

### Thử nghiệm mô hình capacity

Ví dụ số liệu đo được **giả định** cho 10.000 connections:

| Mode | Extra memory/connection | Tổng extra memory ước tính |
|---|---:|---:|
| Không nén | 0 KiB baseline | 0 |
| No-context takeover | 40 KiB | Khoảng 391 MiB |
| Context takeover | 120 KiB | Khoảng 1.14 GiB |

Đây **không phải benchmark thực**. Các số minh họa cách nhân chi phí mỗi connection để ra capacity; bản thân Netty/zlib/allocator có thể cho kết quả rất khác. Nếu nén chỉ giảm bandwidth 5% nhưng tăng RSS hàng GiB trên host giới hạn RAM, quyết định bật toàn cục có thể không hợp lý.

### Leak detector và native memory

`ResourceLeakDetector` của Netty giúp phát hiện một số trường hợp `ByteBuf` chưa được release. Chọn mức sampling phù hợp với test/staging, không bật mức kiểm tra nặng nhất vô thời hạn cho traffic production rất lớn. Nhưng **không có leak warning không chứng minh không có memory pressure**: memory có thể bị giữ hợp lệ trong queue, compressor contexts, session state hoặc allocator pools.

Đọc cùng lúc JVM heap metrics, allocator metrics, RSS/container working set, EventLoop lag và số Channel. Đặc biệt so sánh memory **sau khi đóng toàn bộ WebSocket connections**, cho GC/allocator có cơ hội thu hồi, và phân biệt reuse pool với live objects.

## 16. Kiểm thử handler với EmbeddedChannel: ByteBuf và quota

`EmbeddedChannel` phù hợp để test logic business handler nhận các `WebSocketFrame` **đã giải nén**. Nó không tự kiểm chứng rằng RFC 7692 handshake/codec đã nén đúng wire bytes, nếu ta không lắp codec extension và mô phỏng handshake.

### 16.1. Một text message hợp lệ có response và inbound được release

~~~java
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http.websocketx.TextWebSocketFrame;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class BoundedWebSocketHandlerTest {

    @Test
    void textMessageNhanAckVaGiaiPhongInbound() {
        EmbeddedChannel channel =
                new EmbeddedChannel(new BoundedWebSocketHandler());

        TextWebSocketFrame inbound = new TextWebSocketFrame("ping");
        try {
            channel.writeInbound(inbound);

            TextWebSocketFrame outbound = channel.readOutbound();
            assertNotNull(outbound);

            try {
                assertEquals("ack:ping", outbound.text());
            } finally {
                outbound.release();
            }

            assertEquals(0, inbound.refCnt());
            assertNull(channel.readOutbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }

    @Test
    void pendingBudgetKhongDuocVuotLimit() {
        PendingOutboundBudget budget =
                new PendingOutboundBudget(100);

        assertTrue(budget.tryReserve(80));
        assertFalse(budget.tryReserve(21));
        assertEquals(80L, budget.pendingBytes());

        budget.release(80);
        assertEquals(0L, budget.pendingBytes());
        assertTrue(budget.tryReserve(100));
    }
}
~~~

Test chưa có compressor, nên `TextWebSocketFrame` outbound vẫn là object frame. Trong pipeline production, sau khi outbound qua extension encoder và WebSocket frame encoder, nó mới trở thành bytes được nén/framed theo protocol.

### 16.2. Payload đã decode quá lớn bị từ chối

~~~java
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http.websocketx.*;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class BoundedWebSocketSizeTest {

    @Test
    void expandedMessageTren32KiBBiTuChoi() {
        EmbeddedChannel channel =
                new EmbeddedChannel(new BoundedWebSocketHandler());

        TextWebSocketFrame oversized =
                new TextWebSocketFrame("x".repeat(32 * 1024 + 1));

        try {
            channel.writeInbound(oversized);

            CloseWebSocketFrame closeFrame = channel.readOutbound();
            assertNotNull(closeFrame);

            try {
                assertEquals(1009, closeFrame.statusCode());
            } finally {
                closeFrame.release();
            }

            assertEquals(0, oversized.refCnt());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

Với `CloseWebSocketFrame`, listener có thể đóng EmbeddedChannel ngay sau flush; test vẫn cần cleanup outbound object đã đọc. Nếu implementation/version thực tế hoàn tất close khác thứ tự, điều chỉnh test theo close-future behavior được quan sát; không coi trạng thái Channel active sau close là điều kiện của logic size guard.

### 16.3. Fragmented message được gộp trước handler

~~~java
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http.websocketx.*;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class BoundedWebSocketFragmentTest {

    @Test
    void aggregatorGhepFragmentsTruocBusinessHandler() {
        EmbeddedChannel channel = new EmbeddedChannel(
                new WebSocketFrameAggregator(64 * 1024),
                new BoundedWebSocketHandler());

        try {
            channel.writeInbound(new TextWebSocketFrame(
                    false, 0, Unpooled.copiedBuffer(
                            "ab", StandardCharsets.UTF_8)));

            assertNull(channel.readOutbound());

            channel.writeInbound(new ContinuationWebSocketFrame(
                    true, 0, Unpooled.copiedBuffer(
                            "cd", StandardCharsets.UTF_8)));

            TextWebSocketFrame response = channel.readOutbound();
            assertNotNull(response);

            try {
                assertEquals("ack:abcd", response.text());
            } finally {
                response.release();
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

Test này xác minh message aggregation của WebSocket frames đã được decoder đưa lên. Nó **không** thực hiện permessage-deflate. Khi test compressed fragments, cần tạo đúng extension negotiation, RSV1 bit và compressed payload theo RFC, thay vì đổi thủ công `RSV1` trên plaintext frame.

## 17. Integration test: kiểm chứng negotiation và inflate thật

Để chứng minh pipeline hỗ trợ `permessage-deflate` chính xác, cần thêm test ở mức HTTP handshake/wire với **client và server Netty hoặc WebSocket client tương thích**:

1. Khởi động server loopback với `WebSocketServerCompressionHandler` trước `WebSocketServerProtocolHandler`.
2. Client gửi WebSocket HTTP/1.1 Upgrade request kèm `Sec-WebSocket-Extensions: permessage-deflate`.
3. Kiểm tra response `101` có extension header hợp lệ hoặc không có header nếu server từ chối.
4. Gửi một message text lặp và xác minh end-to-end content sau decompress bằng đúng bản gốc.
5. Quan sát RSV1 và wire payload bằng một điểm đo **trước extension decoder**, không đo ở business handler.
6. Gửi nhiều messages liên tiếp với/không context takeover theo negotiation; kiểm tra decoder reset đúng.
7. Gửi compressed message bị fragment thành nhiều frames và xen Ping ở giữa; verify nội dung cuối cùng.
8. Gửi control frame với RSV1 không hợp lệ; xác minh parser đóng connection theo protocol.
9. Gửi frame RSV1=1 **khi không negotiate extension**; không được decode như message hợp lệ.
10. Gửi compressed message rất nhỏ nhưng inflated output vượt quota; bảo đảm resource budget và close policy được thực thi.
11. Gửi malformed/truncated DEFLATE payload; không gây leak hoặc unbounded CPU.
12. Ngắt client giữa compressed fragments, đo sau close không còn retained ByteBuf/task/session state.
13. Thử trên cả `ws://` và `wss://`/ALPN phù hợp với topology.
14. Gửi inbound burst từ nhiều clients và đo EventLoop lag, RSS, outbound queue bytes.

### Client pipeline có compression

Netty có `WebSocketClientCompressionHandler` cho phía client, thường tham gia với HTTP codec, aggregator và WebSocket client handshaker/protocol handler:

~~~java
// PSEUDO-WIRING: đoạn mã minh họa thứ tự handler.
// Cần setup handshaker URI, ChannelInitializer,
// TLS (nếu wss://) và client application handler.

pipeline.addLast("httpClientCodec", new HttpClientCodec());
pipeline.addLast("httpAggregate", new HttpObjectAggregator(8192));

pipeline.addLast("compression",
        WebSocketClientCompressionHandler.INSTANCE);

pipeline.addLast("wsClientProtocol",
        new WebSocketClientProtocolHandler(handshaker));

pipeline.addLast("app", new ClientWebSocketHandler());
~~~

`WebSocketClientCompressionHandler` hỗ trợ tạo offer và xử lý negotiated extension theo API Netty. Không cài đồng thời một manual `PerMessageDeflateEncoder` nếu compression handler đã quản lý extension, trừ khi thiết kế custom handshake/codec có trách nhiệm rõ ràng.

**Test cần assert response extension được chọn** chứ không chỉ assert client có gửi offer. Khi server bỏ qua offer, connection vẫn đúng WebSocket nhưng không được tự dùng `RSV1=1`.

### Kiểm tra thứ tự handler sau handshake

Trong môi trường test, in `ctx.pipeline().names()` ở những thời điểm trước handshake, trong success event và sau handshake:

~~~java
@Override
public void userEventTriggered(
        ChannelHandlerContext ctx, Object event) throws Exception {

    if (event instanceof
            WebSocketServerProtocolHandler.HandshakeComplete) {

        // Chỉ dùng trong test để xem extension handlers/WS codecs
        // thực sự nằm ở đâu trên phiên bản Netty đang chạy.
        System.out.println(ctx.pipeline().names());
    }

    ctx.fireUserEventTriggered(event);
}
~~~

`names()` chỉ cho biết thứ tự handler, không xác nhận frame đã được nén đúng hay extension decoder có giới hạn output trước allocation. Phải kết hợp với wire-level tests và đo resource usage thực tế.

### Tập test matrix nhỏ nhưng đủ sức phát hiện sai lầm

| Case | Điều cần xác minh |
|---|---|
| Client không offer compression | Không có extension, frame không bật RSV1 |
| Client offer hợp lệ và server chấp nhận | Response extension hợp lệ, payload được decode |
| Client đề nghị tham số không hỗ trợ | Server chọn hợp lệ hoặc không negotiate |
| `server_no_context_takeover` được negotiate | Encoder không tái sử dụng lịch sử giữa message theo contract |
| `client_no_context_takeover` được negotiate | Decoder phía server chấp nhận client reset context đúng |
| Fragmented compressed text | Chỉ first data frame đánh RSV1, nội dung được ghép đúng |
| Ping xen compressed fragments | Control frame hợp lệ và không compressed |
| Invalid RSV1 không negotiation | Protocol error/close |
| Invalid DEFLATE stream | Không crash EventLoop, cleanup buffers |
| High compression ratio | Bị giới hạn tại đúng tầng memory/decoded size |
| Short high-frequency messages | Đo CPU/latency thay vì giả định nén luôn tốt |
| Channel close giữa message | Không giữ codec state / ByteBuf references |
| 10k concurrent connections | RSS/direct/native/GC gần budget, không degrade bất thường |

## 18. Slow client, fan-out và outbound compression

Một WebSocket server thường broadcast cùng một message tới nhiều người nghe. Dù payload gốc giống nhau, mỗi connection có thể đã thương lượng:

- Nén hoặc không nén.
- Context takeover hoặc no-context.
- Window bits/compression parameters khác nhau.
- Subprotocol khác nhau.
- Message order/context history khác nhau.

Không nén một payload một lần rồi gửi nguyên compressed bytes tới mọi Channel mà không xét state của từng extension encoder. **Context takeover tạo dependency vào lịch sử message của riêng connection**, nên compressed bytes từ Channel A không mặc nhiên hợp lệ cho Channel B.

~~~text
Business broadcast event
           |
           v
    Immutable data / DTO
           |
     +-----+------+----------------+
     |            |                |
     v            v                v
 Session A      Session B        Session C
 compress on    compress off     compress on
 context A      plain WS         context C
     |            |                |
     v            v                v
 Own bounded outbound queues & Channel futures
~~~

### Ownership khi fan-out

- Không write cùng một mutable `ByteBuf` vào nhiều Channel rồi release tùy tiện.
- Nếu dùng shared payload, cần `retainedDuplicate()`/`retainedSlice()` hoặc copy theo thiết kế, với đúng một owner cho mỗi reference.
- Khi một Channel không writable, không giữ mãi message cho Channel đó chỉ vì các Channel khác vẫn đọc nhanh.
- Per-session pending queue phải có giới hạn count **và** bytes.
- Nếu nhiều client đã mất kết nối, hủy subscriptions/callbacks và release queued messages.
- Không thực hiện vòng lặp nén vô hạn cho hàng nghìn Channel trên cùng EventLoop turn; chia batch theo quota.

**Một write future hoàn tất không chứng minh peer đã tiêu thụ message ở application layer.** Nó là tín hiệu xử lý outbound trong Netty; nếu cần reliable application delivery, phải dùng ACK/message ID ở tầng nghiệp vụ.

## 19. Các lỗi thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Bật `allowExtensions=true` nhưng không kiểm tra offer/answer | Tưởng mọi connection đều được nén | Quan sát `Sec-WebSocket-Extensions` negotiated |
| Thêm compression handler sau khi handshake đã xong | Không còn negotiation hợp lệ | Cài handler trước WebSocket protocol handler |
| Tự chạy gzip cho permessage-deflate | Wire format không tương thích | Dùng Netty extension codec theo RFC 7692 |
| Nén Ping/Pong/Close | Control frame không hợp lệ | Chỉ nén data messages theo extension |
| Bật RSV1 cho continuation frames | Protocol error | RSV1 trên first data frame đúng rule |
| Bật RSV1 khi peer không negotiate | Peer phải từ chối frame | Chỉ dùng extension khi đã thương lượng |
| Tin maxFramePayloadLength bảo vệ decoded bytes | Inflate bomb có thể qua mặt | Giới hạn expansion tại decoder và after inflate |
| Để context takeover giữa các user/session | Rò dữ liệu và state không cách ly | Per-connection codec, tách security boundary |
| Tin no-context takeover loại bỏ mọi side channel | Cùng message vẫn có thể tiết lộ qua size | Tách secret/attacker data hoặc tắt compression |
| Dùng 32 KiB làm tổng bộ nhớ cố định/connection | Ước tính RAM sai | Benchmark heap/direct/native + allocator pools |
| Chỉ đo ByteBuf direct memory | Bỏ sót zlib native state và app heap | Đo RSS, heap, direct, CPU |
| Bật max compression level trên EventLoop | CPU spike, EventLoop stalls | Benchmark level/threshold, giảm CPU |
| Queue message vô hạn vì chờ Channel writable | Memory tăng dù compression hoạt động | Bounded producer/backpressure |
| Nén media đã compressed | Tốn CPU, lợi ích thấp | Tắt compression cho MIME/type phù hợp |
| Echo user text cạnh auth token trong cùng context | Compression side channel | Không nén dữ liệu nhạy cảm hoặc tách |
| Quên release retained buffer khi executor reject | ByteBuf leak | Cleanup trong mọi nhánh |
| Test chỉ bằng plain WebSocketFrame | Bỏ sót RFC negotiation/RSV1/DEFLATE | Integration/wire tests |
| Dùng một compressed payload cho mọi session có context riêng | Decoder history mismatch | Per-session compression hoặc đúng stateless format |
| Coi HTTP 101 là authentication | Bỏ qua quyền hạn business | AuthN/AuthZ và quota riêng |
| Tăng outgoing compression mà không đo p99 | Tăng latency và memory | Canary/benchmark với workload thật |

## 20. Case study: gateway có 30.000 WebSocket connections

Một hệ thống IoT gateway dùng WebSocket để gửi 60-byte telemetry 5 lần/giây từ thiết bị. Trước đó server không nén. Một lần deploy bật `permessage-deflate` cho mọi connection vì dashboard bandwidth cho thấy outbound traffic đáng kể.

Một tuần sau, người vận hành nhận thấy:

- RSS của các pod tăng gần tuyến tính với số WebSocket connections.
- EventLoop p99 latency tăng, dù inbound business traffic không đổi.
- Tỷ lệ nén trung bình không cao như kỳ vọng vì message rất nhỏ.
- Khi network client chậm, queued outbound frames tiếp tục tăng.
- Sau client reconnect storm, CPU dùng cho handshake/codec state tăng mạnh.

### Chẩn đoán

1. **Per-connection context:** nhiều Channel giữ compressor/decompressor state trong suốt vòng đời.
2. **Message size nhỏ:** overhead và CPU có thể lớn hơn lợi ích bandwidth.
3. **No outbound quota:** nén ít byte hơn không ngăn business tạo nhiều pending frames.
4. **Thống kê ratio chưa đúng:** đo byte sau business handler có thể chưa phản ánh wire bytes.
5. **Không có canary:** rollout cùng lúc 30.000 Channel che mất quan hệ với version/config mới.

### Kế hoạch khắc phục

- Giữ nhóm A không nén làm baseline.
- Đưa nhóm B compression với no-context-takeover để đo memory/ratio.
- Đo raw payload, wire bytes, zlib/allocator memory, RSS, CPU và latency.
- Đặt per-session pending bytes cap và global outbound budget.
- Coalesce telemetry events khi client chậm theo policy; không enqueue vô hạn.
- Giảm message rate và cân nhắc gộp nhiều samples vào một message nếu latency cho phép.
- Không nén những message ngắn/entropy cao qua chính sách hỗ trợ của codec hoặc tắt compression ở endpoint đó.
- Tách luồng chứa credential/private data khỏi message compression.
- Chỉ bật trên connections mới và drain có kiểm soát khi thay policy.
- Đưa regression tests về negotiation, malformed compressed payload, fragmented messages và leak memory vào CI của bước kiểm thử thích hợp.

**Bài học:** tỷ lệ nén cao nhất chưa chắc tạo service ổn định nhất. Ở workload có rất nhiều kết nối sống dài, **memory per connection và CPU mỗi message** thường quyết định capacity hơn vài phần trăm băng thông tiết kiệm được.

## 21. Checklist trước khi bật WebSocket compression

- Đã biết chắc endpoint dùng `permessage-deflate`, không phải gzip/ZIP tùy biến?
- Server chỉ trả `Sec-WebSocket-Extensions` khi client offer hợp lệ?
- `WebSocketServerCompressionHandler` đặt đúng thứ tự và `allowExtensions=true`?
- Có fallback không nén khi client không đề xuất hoặc server từ chối?
- Có chọn chính sách server/client context takeover riêng cho từng hướng?
- Có hiểu `window bits` không đồng nghĩa toàn memory footprint?
- Có kiểm tra frame RSV1, continuation và control-frame rules?
- Có max compressed frame payload và **max expanded message**?
- Có bảo vệ peak allocations **trong** decompression, không chỉ sau decode?
- Có max message rate, concurrent inflations và business work-in-flight?
- Có bounded outbound queue tính cả message count và bytes?
- Có xem xét compressed payload đã được nén (ảnh/video/ZIP)?
- Có cân nhắc side channel khi chứa secret và attacker-controlled data?
- Có tránh chạy CPU-intensive compression quá nhiều trên một EventLoop?
- Có đúng ByteBuf reference counting ở inbound, outbound, fan-out và async?
- Có cleanup codec/session/queued messages khi Channel đóng?
- Có đo heap, direct/native, RSS, allocator pools và EventLoop p99?
- Có đo compression ratio với instrumentation đúng hai bên codec?
- Có test handshake offer/answer, RSV1, fragmented compressed messages và malformed DEFLATE?
- Có stress test số connection cực đại, burst và slow clients?
- Có canary/rollback strategy và phân biệt config mới với connections cũ?
- Có kiểm soát Origin/authentication, authorization, TLS và rate limit?
- Có tách compression policy theo endpoint hoặc security boundary?
- Có quy định cách trả 1009/close khi size policy bị vượt?
- Có kiểm tra Netty minor version thực tế trước khi dùng advanced parameters?

### Câu hỏi tự kiểm tra

1. **`permessage-deflate` được thương lượng khi nào?** Trong HTTP/1.1 WebSocket Upgrade handshake qua `Sec-WebSocket-Extensions`.
2. **Nếu client không offer compression, server có thể tự gửi RSV1=1 không?** Không.
3. **Nén WebSocket là gzip hay ZIP không?** Không; RFC 7692 định nghĩa DEFLATE message extension riêng.
4. **Đâu là sự khác biệt giữa frame và message?** Một message có thể gồm nhiều frames; compression áp dụng theo message semantics.
5. **RSV1 thường nằm ở đâu trong compressed fragmented message?** Ở data frame đầu tiên, không đặt lại trên continuation.
6. **Control Ping/Pong/Close có được nén permessage-deflate không?** Không.
7. **Context takeover nghĩa là gì?** Compressor/decompressor có thể giữ lịch sử giữa messages cùng chiều.
8. **`server_no_context_takeover` ảnh hưởng hướng nào?** Server → client.
9. **`client_no_context_takeover` ảnh hưởng hướng nào?** Client → server.
10. **No-context có làm memory compression bằng 0 không?** Không; codec vẫn cần working buffers/state.
11. **Vì sao 32 KiB window không phải memory/connection thực tế?** Có tables, codec native state, buffers, queue và allocator overhead.
12. **Vì sao frame 4 KiB vẫn có thể gây memory pressure lớn?** Nó có thể giải nén thành message rất lớn.
13. **MaxFramePayloadLength có chặn mọi decompression bomb không?** Không.
14. **`WebSocketFrameAggregator` giúp gì và có giới hạn gì?** Giới hạn tổng message nó nhận, nhưng allocation có thể xảy ra trước nếu inflater phình output.
15. **Bật compression luôn làm p99 latency tốt hơn không?** Không; CPU nén/giải nén có thể chiếm EventLoop.
16. **Compression thay thế TLS không?** Không.
17. **TLS có tự chặn side channel từ kích thước dữ liệu nén không?** Không trong mọi threat model.
18. **Khi dùng `SimpleChannelInboundHandler<WebSocketFrame>`, inbound frame có auto-release không?** Có, theo mặc định.
19. **Tại sao write future listener trả ngân sách chứ không release outbound frame thêm?** Ownership frame đã chuyển sang Netty outbound.
20. **Khi client không writable, có nên cứ enqueue message để chờ?** Không, cần bounded queue và slow-client policy.
21. **Có thể gửi một compressed byte array dùng context A sang Channel B không?** Không mặc nhiên; histories/negotiated parameters có thể khác.
22. **Đo `frame.content().readableBytes()` ở business handler là wire size hay decoded size?** Thường là decoded size nếu decompressor đã chạy upstream.
23. **Unit test handler với plain WebSocket frames có chứng minh compression protocol đúng không?** Không; cần negotiated wire-level test.
24. **Khi đổi compression policy, connection đã mở tự thay negotiation không?** Không, extension gắn với handshake của connection đó.
25. **Vì sao phải đo RSS ngoài heap?** Compressor/TLS/direct/native memory có thể không phản ánh đầy đủ trong `-Xmx`.
26. **Khi nào nên tắt nén?** Payload ngắn/đã nén, CPU-bound workload, rất nhiều connections hoặc risk side-channel không chấp nhận được.

**Ghi nhớ:** `permessage-deflate` có thể tiết kiệm bandwidth, nhưng mỗi WebSocket connection có thêm CPU, codec state và buffers, nhất là khi context takeover được duy trì lâu. Compression negotiation quyết định cách xử lý RSV1 và hướng nén; không bao giờ tự sử dụng extension khi chưa được chấp nhận. **Giới hạn compressed frame không thay giới hạn decompressed message**, và cả hai không thay quota tổng memory/CPU/queue. Trong Netty 4.x, phối hợp `WebSocketServerCompressionHandler` với `WebSocketServerProtocolHandler`, quản lý `ByteBuf` đúng ownership, đo heap/direct/native/RSS, bảo vệ khỏi compression bomb/side channel và kiểm thử cả `EmbeddedChannel` lẫn handshake/wire-level thực tế.


