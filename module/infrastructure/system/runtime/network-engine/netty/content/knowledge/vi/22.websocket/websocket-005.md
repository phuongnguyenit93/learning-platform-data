# Continuation frame và thông điệp bị chia nhỏ

## 1. Bối cảnh: một WebSocket message không nhất thiết nằm trong một frame

Một ứng dụng chat, truyền sự kiện hoặc cập nhật realtime dùng WebSocket qua Netty. Client gửi một thông điệp văn bản lớn; server có thể nhận nhiều WebSocket data frames liên tiếp trước khi toàn bộ thông điệp hoàn thành:

```text
Client → Server:
  TEXT          FIN=0  payload="Xin chào, "
  CONTINUATION  FIN=0  payload="hệ thống "
  PING          FIN=1  payload="hb"
  CONTINUATION  FIN=1  payload="Netty!"

Thông điệp văn bản cuối cùng:
  "Xin chào, hệ thống Netty!"
```

Một lỗi phổ biến là coi **mỗi frame** là một thông điệp nghiệp vụ hoàn chỉnh. Khi đó server có thể gửi riêng ba đoạn vào business handler, parse JSON chưa hoàn chỉnh hoặc kết luận nhầm rằng dữ liệu của client bị lỗi. Một lỗi khác là chờ tất cả mảnh nhưng **không xử lý PING**, khiến kết nối bị đánh giá là mất phản hồi dù dữ liệu vẫn đang được truyền.

Bài **“Continuation frame và thông điệp bị chia nhỏ”** thuộc chương **WebSocket** của mô-đun **RUNTIME_NETWORK_ENGINE_NETTY**, hướng đến client/server mạng bất đồng bộ với Netty, EventLoop, Channel, pipeline handler, codec và transport TCP/UDP; đồng thời rèn quản lý ByteBuf, reference counting, backpressure, TLS, EmbeddedChannel và tránh chặn EventLoop.

**Kết quả học tập:** hiểu FIN và opcode=0, phân biệt frame/message/transport segmentation, xử lý control frames xen giữa, giải mã UTF-8 xuyên mảnh, chọn `WebSocketFrameAggregator` hoặc streaming handler, bảo vệ bộ nhớ và kiểm thử đúng lifecycle.

## 2. Ba ranh giới phải phân biệt

| Ranh giới | Đơn vị | Ai xác định? | Ý nghĩa |
| --- | --- | --- | --- |
| TCP segment / socket read | Một phần byte stream | TCP, OS, network | Không có ranh giới WebSocket message |
| WebSocket frame | FIN, opcode, payload length, masking... | WebSocket framing codec | Một frame dữ liệu hoặc điều khiển |
| WebSocket message | Text/binary message, có thể nhiều frames | WebSocket protocol | Đơn vị nội dung mà nghiệp vụ muốn xử lý |

Một WebSocket frame có thể bị chia qua nhiều TCP reads; ngược lại nhiều WebSocket frames có thể đến trong cùng một TCP read. Netty WebSocket frame decoder sẽ xử lý byte framing này trước khi business handler nhận được các `WebSocketFrame` objects.

**Không suy từ số lần `channelRead` về số frames hoặc số messages.** Ví dụ một message duy nhất có thể trải qua nhiều frames và hàng chục TCP reads.

### 2.1. WebSocket message có hai kiểu dữ liệu chính

- **Text message:** nội dung là UTF-8 hợp lệ theo toàn bộ message.
- **Binary message:** nội dung là dãy byte bất kỳ do ứng dụng quy định.

WebSocket không tự định nghĩa JSON, Protobuf, text command hay schema nghiệp vụ. Message kiểu text có thể chứa JSON, nhưng parse JSON chỉ nên diễn ra khi message đủ hoặc khi parser incremental thật sự hiểu dữ liệu từng chunk.

### 2.2. Data frame và control frame

Data frames dùng opcode `0x1` (text) hoặc `0x2` (binary) cho frame đầu tiên, tiếp theo có thể là continuation frames opcode `0x0`. Control frames dùng opcode `0x8` (close), `0x9` (ping) và `0xA` (pong); chúng có quy tắc khác với data fragments.

## 3. RFC 6455: FIN, opcode và payload length

WebSocket frame header chứa các trường quan trọng:

```text
Byte 0:
  FIN (1 bit) | RSV1 | RSV2 | RSV3 | opcode (4 bits)

Byte 1:
  MASK (1 bit) | payload length (7 bits)
                  126 → thêm 16-bit length
                  127 → thêm 64-bit length theo giới hạn RFC

Optional:
  masking key 4 B (khi MASK=1)
  payload bytes
```

| Trường | Vai trò | Quy tắc cần nhớ |
| --- | --- | --- |
| `FIN` | Frame này kết thúc message hiện tại hay chưa | `FIN=1` ở frame cuối của một message |
| `opcode` | Loại frame | Text=1, Binary=2, Continuation=0, Close=8, Ping=9, Pong=10 |
| `RSV1/2/3` | Extension bits | Bằng 0 nếu không có extension được thương lượng |
| `MASK` | Client-to-server masking | Client phải mask frames gửi tới server; server không mask frames gửi xuống client |
| Payload length | Số byte payload trong **frame này** | Không tự biểu diễn tổng message length |
| Masking key | 4-byte XOR mask | Chống một lớp vấn đề với intermediaries, **không phải encryption** |

### 3.1. FIN không phải TCP FIN

`FIN` của WebSocket **không phải** TCP FIN. WebSocket FIN đánh dấu kết thúc **một message** ở cấp protocol; TCP FIN là tín hiệu kết thúc chiều truyền của TCP connection. Một WebSocket connection có thể gửi hàng nghìn messages với FIN=1 mà không đóng socket.

### 3.2. FIN=1 không đồng nghĩa connection close

Một unfragmented text frame thường có `opcode=0x1, FIN=1`. Message hoàn thành, nhưng WebSocket connection vẫn tiếp tục dùng cho những messages khác.

### 3.3. Mã payload length không định nghĩa giới hạn an toàn

RFC cho phép frame payload length lớn, nhưng ứng dụng phải áp đặt giới hạn frame và **giới hạn tổng message** theo tài nguyên. Không dùng lý do wire format có trường length lớn để cấp phát object hàng GB.

## 4. Quy tắc tạo fragmented message

Một fragmented message hợp lệ có cấu trúc:

```text
TEXT or BINARY frame: FIN=0
  → zero or more CONTINUATION frames: FIN=0
  → final CONTINUATION frame: FIN=1
```

Message không chia mảnh:

```text
TEXT or BINARY frame: FIN=1
```

Ví dụ binary:

```text
BINARY       opcode=0x2 FIN=0  data: [01 02]
CONTINUATION opcode=0x0 FIN=0  data: [03 04]
CONTINUATION opcode=0x0 FIN=1  data: [05]
=> Binary message bytes: 01 02 03 04 05
```

Continuation frame **không có message type riêng**. Nó tiếp tục loại message do data frame đầu tiên xác định. Vì vậy cùng opcode=0x0 có thể tiếp tục text message hoặc binary message, nhưng không tạo message mới.

### 4.1. Một mảnh đầu không có quyền kết thúc trước mảnh cuối

Khi `TEXT FIN=0` hoặc `BINARY FIN=0` đã được nhận, message vẫn còn mở cho đến khi một continuation mang `FIN=1`, hoặc connection/stream bị đóng vì lỗi.

### 4.2. Continuation có payload rỗng

Payload của continuation có thể rỗng nếu framing hợp lệ. Một final continuation rỗng vẫn có thể kết thúc message. Không tự giả định `readableBytes()==0` nghĩa là “không phải frame thật” hoặc “bỏ qua FIN”.

### 4.3. Frame segmentation không tạo nhiều messages

Message semantics áp dụng trên **tổng** payload các data fragments theo đúng thứ tự; metadata do ứng dụng tự gắn bên trong payload cũng cần được parse theo message, không theo từng frame.

## 5. State machine bên nhận

Một parser/handler cần biết đang ở trạng thái nào:

```mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> Idle: TEXT/BINARY FIN=1 (message hoàn chỉnh)
    Idle --> FragmentingText: TEXT FIN=0
    Idle --> FragmentingBinary: BINARY FIN=0
    FragmentingText --> FragmentingText: CONT FIN=0
    FragmentingText --> Idle: CONT FIN=1
    FragmentingBinary --> FragmentingBinary: CONT FIN=0
    FragmentingBinary --> Idle: CONT FIN=1
    Idle --> ProtocolError: CONT bất ngờ
    FragmentingText --> ProtocolError: TEXT/BINARY mới
    FragmentingBinary --> ProtocolError: TEXT/BINARY mới
    ProtocolError --> [*]
```

Mô hình trên lược bỏ các control frames để dễ nhìn; PING/PONG/CLOSE có thể xuất hiện trong khi một fragmented message đang mở theo quy tắc RFC.

**Chủ sở hữu state:** trong Netty, state phân mảnh nên thuộc một WebSocket Channel/connection riêng, không dùng một biến static chung cho nhiều clients. Nếu dùng `WebSocketFrameAggregator`, nó đã giữ state aggregation tương ứng với inbound stream.

### 5.1. Không mở một data message mới trong khi message trước chưa kết thúc

Ví dụ không hợp lệ:

```text
TEXT          FIN=0  "part one"
BINARY        FIN=1  [01 02]     ← sai khi fragmented text chưa kết thúc
CONTINUATION  FIN=1  "part two"
```

Với WebSocket protocol thông thường, các fragments của hai data messages **không được interleave**, trừ khi một extension cho phép interleaving và được thương lượng rõ. RFC 6455 không mặc định cho phép điều đó.

### 5.2. Continuation đầu tiên không có opener

Ví dụ:

```text
CONTINUATION FIN=1  "hello"
```

Nếu chưa có text/binary frame `FIN=0` trước đó, continuation này không hợp lệ. Handler hoặc WebSocket decoder phải đóng với protocol error phù hợp, không “đoán” thành text message.

### 5.3. Đừng dựa vào số fragment để đo độ hoàn chỉnh

Một message có thể có 2, 3, 100 fragments hoặc các continuation rỗng. Dấu kết thúc chuẩn là FIN trên mảnh cuối, không phải số fragment cố định trừ khi ứng dụng tự định nghĩa envelope khác.

## 6. Control frames có thể xen giữa data fragments

RFC 6455 cho phép các control frames xuất hiện giữa các frames của một fragmented message:

```mermaid
sequenceDiagram
    participant C as WebSocket client
    participant S as Netty server
    C->>S: TEXT FIN=0 ("long-")
    C->>S: CONT FIN=0 ("message-")
    C->>S: PING FIN=1 ("heartbeat")
    S-->>C: PONG FIN=1 ("heartbeat")
    C->>S: CONT FIN=1 ("done")
    Note over S: Text message hoàn chỉnh: long-message-done
```

Control frame có **quy tắc riêng**:

- Không được phân mảnh: control frames phải có `FIN=1`.
- Payload length tối đa **125 byte**.
- Có thể xen giữa các data fragments.
- Ping cần được xử lý kịp thời, không phải đợi cả message lớn hoàn chỉnh.
- Pong là control frame, không phải phần của text/binary message.
- Close yêu cầu xử lý lifecycle; không chờ continuation kế tiếp để kết thúc nghiệp vụ.

### 6.1. Vì sao PING xen giữa quan trọng?

Nếu phải chờ download/upload message lớn hoàn tất rồi mới đáp PING, ứng dụng có thể bị coi là “mất kết nối” trong khi byte stream còn truyền. Control frames cho phép duy trì responsiveness ở giữa fragmented messages.

### 6.2. Control frame không đóng góp vào body message

Nếu nhận TEXT("A", FIN=0), PING("x"), CONT("B", FIN=1), body text cuối cùng là `"AB"`. Payload `"x"` của PING không được nối vào message.

### 6.3. Không tự phân mảnh PING hay CLOSE

Sai:

```text
PING FIN=0
CONT FIN=1
```

Control frames không thể là opener cho fragmented message. Nếu cần thông điệp nghiệp vụ heartbeat dài, gửi một text/binary message khác có schema riêng; không thay đổi quy tắc Ping/Pong.

## 7. Các chuỗi frame hợp lệ và không hợp lệ

| Chuỗi (giản lược) | Hợp lệ? | Giải thích |
| --- | --- | --- |
| TEXT(FIN=1) | Có | Một text message không chia mảnh |
| BINARY(FIN=1) | Có | Một binary message không chia mảnh |
| TEXT(FIN=0), CONT(FIN=1) | Có | Text gồm hai frames |
| BINARY(0), CONT(0), CONT(1) | Có | Binary gồm ba frames |
| TEXT(0), PING(1), CONT(1) | Có | Ping xen giữa |
| TEXT(0), PONG(1), CONT(1) | Có | Pong xen giữa |
| CONT(1) khi đang idle | **Không** | Không có opener |
| TEXT(0), TEXT(1) | **Không** | Mở data message mới khi message trước còn dở |
| BINARY(0), TEXT(1) | **Không** | Hai data messages interleave |
| PING(FIN=0) | **Không** | Control frames không được fragment |
| PING với 126 B payload | **Không** | Control frame vượt 125 byte |
| TEXT(0), CLOSE(1) | Có thể nhận CLOSE | Close kết thúc session; không ghép message chưa hoàn chỉnh |

Khi gặp protocol error, thường sử dụng WebSocket Close status code **1002 (protocol error)** và đóng kết nối theo quy trình phù hợp. Với text UTF-8 sai, code **1007 (invalid frame payload data)** có thể phù hợp hơn; vượt giới hạn message có thể dùng **1009 (message too big)**. Không ghi một code cho mọi loại lỗi mà không phân loại.

## 8. UTF-8 của text message có thể bị cắt giữa hai frames

Text message WebSocket phải là UTF-8 hợp lệ **sau khi ghép toàn bộ payload**. Không yêu cầu mỗi fragment chứa một chuỗi UTF-8 hoàn chỉnh độc lập.

Ví dụ ký tự `€` có UTF-8 bytes `E2 82 AC`, có thể bị chia:

```text
TEXT FIN=0:         E2 82
CONTINUATION FIN=1: AC

Combined message bytes: E2 82 AC
UTF-8 decoded text:  €
```

**Sai:** gọi `TextWebSocketFrame.text()` ngay trên frame đầu có hai byte `E2 82` rồi parse text fragment như message hoàn chỉnh. Có thể tạo ký tự thay thế hoặc mất ngữ nghĩa Unicode.

**Đúng:** ghép bytes rồi decode/validate UTF-8, hoặc dùng **incremental UTF-8 decoder** giữ trạng thái qua fragments.

### 8.1. Không parse JSON theo frame boundary

JSON text `{"name":"An","count":2}` có thể được chia ở bất kỳ byte boundary hợp lệ của WebSocket frame; thậm chí giữa byte UTF-8 đa byte. Parse JSON khi nhận một `TextWebSocketFrame(fin=false)` có thể báo lỗi dù message cuối cùng hoàn toàn hợp lệ.

### 8.2. Utf8FrameValidator trong Netty

Netty có `Utf8FrameValidator` để kiểm tra tính hợp lệ UTF-8 cho WebSocket text frames, kể cả dữ liệu bị chia mảnh theo state của handler. Đặt nó tại vị trí thấy frames theo đúng protocol/extension pipeline. Nếu đã aggregate thành một TextWebSocketFrame hoàn chỉnh, vẫn cần validator phù hợp nếu dữ liệu text đến từ client không tin cậy.

Không cho rằng `ByteBuf.toString(StandardCharsets.UTF_8)` tự động **reject** mọi malformed byte sequence; decoding mặc định có thể thay thế byte sai. Với contract đòi strict UTF-8, cần validation rõ ràng trước business parsing.

### 8.3. Không áp UTF-8 cho binary message

Binary message là bytes bất kỳ. Không bắt nó thành String UTF-8 trừ khi business protocol xác định payload chính là encoded text.

## 9. Fragment size khác message size

Một frame được phép nhỏ nhưng một message có thể rất lớn vì chứa nhiều fragments.

Ví dụ:

```text
Max frame payload:   64 KiB
100 fragments × 60 KiB ≈ 6 MiB một message
```

Chỉ đặt `maxFramePayloadLength` trên frame decoder **không đủ** bảo vệ hệ thống khỏi một message có hàng nghìn fragments, mỗi fragment hợp lệ.

Các giới hạn nên có:

- Max frame payload bytes: tránh frame đơn quá lớn.
- Max **total message bytes**: tổng byte của tất cả data fragments.
- Max fragments per message: hạn chế overhead của tiny fragments.
- Max thời gian nhận một incomplete message.
- Max pending application work per connection.
- Max aggregate memory trên toàn server.
- Max concurrent connections và worker queue.
- Max CPU per message khi decode/decompress/parse.

### 9.1. Kiểm tra trước khi cộng để tránh overflow

```java
long chunkBytes = frame.content().readableBytes();

if (chunkBytes > maxMessageBytes - bytesSeen) {
    // Tổng vượt giới hạn; không cộng rồi mới kiểm tra overflow.
    closeForMessageTooBig();
} else {
    bytesSeen += chunkBytes;
}
```

Kiểm tra `bytesSeen <= maxMessageBytes` như một invariant. Với `long` có miền rất lớn nhưng vẫn nên tránh cộng không kiểm soát; nếu giới hạn được chọn quá lớn, bất kỳ flow nào cũng có thể dẫn tới OOM.

### 9.2. Quota không thay thế flow control/backpressure

Sender có thể gửi nhanh hơn consumer, làm ByteBuf và task queue tăng dù từng message dưới max limit. Cần rate limit, outbound writability signals, bounded application queue và streaming/cancel khi cần.

## 10. Các class WebSocket frame trong Netty

Netty 4.x cung cấp các frame types trong `io.netty.handler.codec.http.websocketx`:

| Class | Vai trò | Có thể là phần của data message phân mảnh? |
| --- | --- | --- |
| `TextWebSocketFrame` | Frame đầu kiểu text | Có, FIN có thể false |
| `BinaryWebSocketFrame` | Frame đầu kiểu binary | Có, FIN có thể false |
| `ContinuationWebSocketFrame` | Các frame tiếp theo | Có, cho đến FIN=true |
| `PingWebSocketFrame` | Control ping | Không nối vào message |
| `PongWebSocketFrame` | Control pong | Không nối vào message |
| `CloseWebSocketFrame` | Control close | Dừng/đóng theo handshake |
| `WebSocketFrame` | Lớp cơ sở | `content()`, `isFinalFragment()`, `rsv()` |

Các method quan trọng:

```java
boolean finalFrame = frame.isFinalFragment();
int extensionBits = frame.rsv();
int payloadBytes = frame.content().readableBytes();
ByteBuf payload = frame.content();
```

`WebSocketFrame.content()` sở hữu `ByteBuf` theo reference-counting. Nếu handler nhận frame trong `SimpleChannelInboundHandler<WebSocketFrame>` với autoRelease, buffer có thể không còn hợp lệ sau callback.

### 10.1. Tạo data fragments outbound

```java
import io.netty.buffer.Unpooled;
import io.netty.handler.codec.http.websocketx.TextWebSocketFrame;
import io.netty.handler.codec.http.websocketx.ContinuationWebSocketFrame;
import java.nio.charset.StandardCharsets;

TextWebSocketFrame opener = new TextWebSocketFrame(
    false, 0,
    Unpooled.copiedBuffer("Xin ", StandardCharsets.UTF_8));

ContinuationWebSocketFrame middle = new ContinuationWebSocketFrame(
    false, 0,
    Unpooled.copiedBuffer("chào ", StandardCharsets.UTF_8));

ContinuationWebSocketFrame closer = new ContinuationWebSocketFrame(
    true, 0,
    Unpooled.copiedBuffer("Netty!", StandardCharsets.UTF_8));
```

Tổng payload là `"Xin chào Netty!"`; opener quyết định đây là text message, continuation không có text opcode riêng. Ví dụ dùng fragment boundaries trùng với chuỗi hoàn chỉnh cho dễ nhìn; protocol không yêu cầu mỗi fragment là UTF-8 string riêng.

### 10.2. RSV bits và extension negotiation

Tham số `rsv=0` là phù hợp khi không sử dụng extension cần RSV. Nếu handshake thương lượng compression/extension, RSV semantics phải theo extension đó; không tự đặt RSV bits hoặc assume tất cả fragments đều dùng cùng giá trị RSV tùy ý.

## 11. Hai chiến lược xử lý fragmented messages trong Netty

**Chiến lược A — Aggregate:** dùng `WebSocketFrameAggregator` để biến nhiều data fragments thành một frame hoàn chỉnh, rồi business handler parse một lần. Dễ xây dựng, phù hợp text/JSON hoặc binary message nhỏ, có cap.

**Chiến lược B — Streaming/incremental:** xử lý mỗi `TextWebSocketFrame`/`BinaryWebSocketFrame`/`ContinuationWebSocketFrame` theo state machine, có message budget và lifecycle riêng. Phù hợp payload lớn, streaming parser hay xử lý binary theo chunk.

| Tiêu chí | WebSocketFrameAggregator | Handler streaming tự quản lý |
| --- | --- | --- |
| Business handler thấy gì? | Message đã gộp | Từng fragment + events |
| Độ phức tạp | Thấp | Cao hơn |
| Memory | Giữ toàn bộ message tới khi xong | Có thể xử lý chunks không giữ cả body |
| UTF-8 | Validate sau khi gộp hoặc validator trước | Incremental UTF-8 validator cần state |
| Max message bytes | Max content length của aggregator | Tự kiểm tra tổng |
| Incomplete message deadline | Cần chính sách timeout riêng | Cần chính sách timeout riêng |
| PING/PONG/CLOSE | Control path riêng theo pipeline | Phải xử lý/forward đúng |
| Phù hợp | API/event messages nhỏ | Large binary/upload/streaming |

**Lưu ý:** aggregator giải quyết *reassembly*, không biến WebSocket thành protocol reliable messaging ở cấp ứng dụng, không cung cấp ACK nghiệp vụ và không thay thế auth/quota.

## 12. Handshake và pipeline server WebSocket

WebSocket truyền thông điệp sau khi HTTP handshake thành công. Một pipeline HTTP/1.1 Upgrade phổ biến trong Netty 4.x:

```java
import io.netty.channel.ChannelInitializer;
import io.netty.channel.socket.SocketChannel;
import io.netty.handler.codec.http.HttpServerCodec;
import io.netty.handler.codec.http.HttpObjectAggregator;
import io.netty.handler.codec.http.websocketx.WebSocketServerProtocolHandler;
import io.netty.handler.codec.http.websocketx.WebSocketFrameAggregator;
import io.netty.handler.codec.http.websocketx.Utf8FrameValidator;

public final class WebSocketServerInitializer
        extends ChannelInitializer<SocketChannel> {

    private static final int MAX_HTTP_HANDSHAKE_BYTES = 16 * 1024;
    private static final int MAX_AGGREGATED_MESSAGE_BYTES = 256 * 1024;

    @Override
    protected void initChannel(SocketChannel ch) {
        ch.pipeline().addLast(
            new HttpServerCodec(),
            new HttpObjectAggregator(MAX_HTTP_HANDSHAKE_BYTES),
            new WebSocketServerProtocolHandler(
                "/ws", null, true, 64 * 1024),
            new Utf8FrameValidator(),
            new WebSocketFrameAggregator(MAX_AGGREGATED_MESSAGE_BYTES),
            new CompleteMessageHandler()
        );
    }
}
```

**Vai trò:**

1. `HttpServerCodec` decode HTTP/1.1 Upgrade handshake.
2. `HttpObjectAggregator` gom HTTP request cho handshake, không gom WebSocket messages.
3. `WebSocketServerProtocolHandler` thực hiện protocol handshake/chuyển mode và quản lý một số control frames.
4. `Utf8FrameValidator` kiểm tra text frames hợp lệ.
5. `WebSocketFrameAggregator` gom fragmented data messages thành frame hoàn chỉnh và giới hạn tổng payload.
6. `CompleteMessageHandler` nhận message hoàn chỉnh.

Đây là ví dụ cho WebSocket over HTTP/1.1 Upgrade. WebSocket over HTTP/2 (extended CONNECT) là cách thiết lập khác, **không** lấy nguyên HTTP/1.1 Upgrade pipeline này rồi áp cho h2 stream.

### 12.1. Hai giới hạn 64 KiB và 256 KiB không giống nhau

Tham số frame payload limit của protocol handler áp dụng cho **frame**, còn `WebSocketFrameAggregator(MAX_AGGREGATED_MESSAGE_BYTES)` giới hạn **message sau khi gộp**. Đừng chỉ chỉnh một giá trị rồi tưởng đã bảo vệ cả hai cấp.

### 12.2. Những control frames được handler nào xử lý?

Tùy `WebSocketServerProtocolHandler` và cấu hình phiên bản Netty, PING có thể được xử lý/đáp PONG tự động, CLOSE được xử lý theo close handshake trước business handler; PONG có thể bị chuyển tiếp hoặc bị drop theo cấu hình. **Không mặc định mọi control frame đều tới `CompleteMessageHandler`.** Nếu cần metrics riêng cho ping/close, lắp handler quan sát đúng vị trí hoặc bắt lifecycle events được công bố.

### 12.3. HttpObjectAggregator khác WebSocketFrameAggregator

`HttpObjectAggregator` gom các `HttpContent` ở giai đoạn HTTP handshake/HTTP traffic; nó **không** gom `ContinuationWebSocketFrame`. Cần `WebSocketFrameAggregator` hoặc custom state machine nếu muốn xử lý fragmented WebSocket messages.

## 13. Handler chỉ nhận message hoàn chỉnh sau aggregation

Một business handler đơn giản phù hợp JSON/text event nhỏ:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.codec.http.websocketx.TextWebSocketFrame;
import io.netty.handler.codec.http.websocketx.BinaryWebSocketFrame;
import io.netty.handler.codec.http.websocketx.WebSocketFrame;
import io.netty.handler.codec.http.websocketx.CloseWebSocketFrame;
import io.netty.handler.codec.http.websocketx.PingWebSocketFrame;
import io.netty.handler.codec.http.websocketx.PongWebSocketFrame;

import java.nio.charset.StandardCharsets;

public final class CompleteMessageHandler
        extends SimpleChannelInboundHandler<WebSocketFrame> {

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, WebSocketFrame frame) {

        if (frame instanceof TextWebSocketFrame) {
            TextWebSocketFrame text = (TextWebSocketFrame) frame;

            // Sau WebSocketFrameAggregator: text là message đã ghép.
            if (!text.isFinalFragment()) {
                throw new IllegalStateException(
                    "Expected aggregated text message");
            }

            String payload = text.text();
            handleTextMessage(ctx, payload);
            return;
        }

        if (frame instanceof BinaryWebSocketFrame) {
            BinaryWebSocketFrame binary = (BinaryWebSocketFrame) frame;

            if (!binary.isFinalFragment()) {
                throw new IllegalStateException(
                    "Expected aggregated binary message");
            }

            // Copy nếu nghiệp vụ xử lý bất đồng bộ.
            byte[] bytes = new byte[binary.content().readableBytes()];
            binary.content().getBytes(
                binary.content().readerIndex(), bytes);
            handleBinaryMessage(ctx, bytes);
            return;
        }

        if (frame instanceof PingWebSocketFrame
                || frame instanceof PongWebSocketFrame
                || frame instanceof CloseWebSocketFrame) {
            // Control path thường được protocol handler xử lý.
            // Tùy pipeline mà chúng có thể tới đây hoặc không.
            return;
        }

        // Continuation không nên lọt vào business handler đã aggregate.
        throw new IllegalStateException(
            "Unexpected frame type: " + frame.getClass());
    }

    private void handleTextMessage(
            ChannelHandlerContext ctx, String payload) {
        // Validate schema và dispatch bất đồng bộ theo ứng dụng.
        System.out.println("Text message chars=" + payload.length());
    }

    private void handleBinaryMessage(
            ChannelHandlerContext ctx, byte[] bytes) {
        System.out.println("Binary message bytes=" + bytes.length);
    }
}
```

Handler này minh họa data ownership và frame types. Production không nên log payload thô hoặc dùng `System.out` trên hot path; cần bounded async processing và validation.

### 13.1. Tại sao không cần tự release inbound frame trong channelRead0?

`SimpleChannelInboundHandler<WebSocketFrame>` mặc định auto-release message sau callback; `WebSocketFrame` giữ ByteBuf. Nếu gọi `frame.release()` thủ công, sau callback Netty còn auto-release một lần nữa và có thể gây double release.

### 13.2. Content có thể ở dạng composite buffer

Aggregator có thể tạo buffer biểu diễn tổng hợp nhiều fragments. Không giả định `frame.content().array()` luôn hợp lệ hoặc buffer có backing array liên tục; dùng `readableBytes()`, `getBytes()`, `ByteBufInputStream` hoặc API truy cập không phụ thuộc cấu trúc buffer.

### 13.3. Kiểm tra decoderResult và error path

Một lỗi protocol có thể bị phát hiện trước business handler bởi decoder/validator. Khi handler nhận được message, vẫn cần schema validation (JSON shape, binary envelope, auth rules), giới hạn CPU và xử lý exception theo close-code policy.

## 14. Kiểm thử việc ghép message bằng EmbeddedChannel

Bản nháp ban đầu có một ví dụ kiểm thử quan trọng cần giữ lại: một message text gồm hai frames phải trở thành **một** TextWebSocketFrame hoàn chỉnh. EmbeddedChannel giúp xác minh hành vi aggregator và reference counting mà không mở TCP socket thật.

### 14.1. Hai fragments tạo một message

```java
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http.websocketx.ContinuationWebSocketFrame;
import io.netty.handler.codec.http.websocketx.TextWebSocketFrame;
import io.netty.handler.codec.http.websocketx.WebSocketFrameAggregator;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class WebSocketFragmentAggregationTest {
    @Test
    void aggregatesTextFragmentsIntoOneMessage() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new WebSocketFrameAggregator(1024));

        try {
            boolean firstProducedOutput = channel.writeInbound(
                new TextWebSocketFrame(
                    false, 0,
                    Unpooled.copiedBuffer(
                        "Xin ", StandardCharsets.UTF_8)));

            assertFalse(firstProducedOutput);
            assertNull(channel.readInbound());

            boolean finalProducedOutput = channel.writeInbound(
                new ContinuationWebSocketFrame(
                    true, 0,
                    Unpooled.copiedBuffer(
                        "chào", StandardCharsets.UTF_8)));

            assertTrue(finalProducedOutput);

            TextWebSocketFrame message = channel.readInbound();
            assertNotNull(message);

            try {
                assertTrue(message.isFinalFragment());
                assertEquals("Xin chào", message.text());
                assertEquals(0, message.rsv());
            } finally {
                // readInbound chuyển ownership output cho test.
                message.release();
            }

            assertNull(channel.readInbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
```

Điểm cần kiểm tra: sau opener `FIN=false` không có message hoàn chỉnh đi xuống business handler; sau continuation `FIN=true` mới có output. Aggregator nhận ownership các inbound frames, còn test phải release frame đã lấy ra bằng `readInbound()`.

### 14.2. UTF-8 bị chia giữa hai frames

Một bài test sâu hơn dùng `Utf8FrameValidator` trước aggregator, và cố tình cắt ký tự euro U+20AC thành hai fragments.

```java
@Test
void utf8CodePointCanSpanTwoFrames() {
    EmbeddedChannel channel = new EmbeddedChannel(
        new io.netty.handler.codec.http.websocketx.Utf8FrameValidator(),
        new WebSocketFrameAggregator(1024));

    try {
        channel.writeInbound(new TextWebSocketFrame(
            false, 0,
            Unpooled.wrappedBuffer(
                new byte[] {(byte) 0xE2, (byte) 0x82})));

        assertNull(channel.readInbound());

        channel.writeInbound(new ContinuationWebSocketFrame(
            true, 0,
            Unpooled.wrappedBuffer(
                new byte[] {(byte) 0xAC})));

        TextWebSocketFrame completed = channel.readInbound();
        assertNotNull(completed);

        try {
            assertEquals("€", completed.text());
        } finally {
            completed.release();
        }
    } finally {
        channel.finishAndReleaseAll();
    }
}
```

Hai method test trên thuộc cùng class và chia sẻ imports. Không chuyển từng fragment thành String rồi ghép: nếu decoder thay thế một phần chuỗi byte lỗi, bạn không thể khôi phục nguyên ký tự sau đó.

### 14.3. Test nào không thể làm bằng chỉ aggregator?

`EmbeddedChannel(new WebSocketFrameAggregator(...))` nhận **objects đã được decode**, nên không xác minh được masking key, RSV bits, control opcode length hay malformed raw frame headers. Với các trường hợp wire-level, phải đưa **bytes qua WebSocket frame decoder** phù hợp hoặc kiểm thử client/server loopback sau handshake.

## 15. Binary echo: giữ ownership bằng retainedDuplicate

Ví dụ độc lập hữu ích từ bản nháp trước là echo binary message mà **không giữ raw inbound ByteBuf sau khi handler tự release**. Đặt handler này **sau WebSocketFrameAggregator** nếu chỉ chấp nhận binary messages đã hoàn chỉnh.

```java
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.codec.http.websocketx.BinaryWebSocketFrame;

public final class BinaryEchoHandler
        extends SimpleChannelInboundHandler<BinaryWebSocketFrame> {

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, BinaryWebSocketFrame frame) {

        if (!frame.isFinalFragment()) {
            throw new IllegalStateException(
                "Expected complete binary message");
        }

        // Buffer view giữ một reference riêng cho outbound path.
        BinaryWebSocketFrame reply = new BinaryWebSocketFrame(
            frame.content().retainedDuplicate());

        ctx.writeAndFlush(reply)
            .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);

        // Không release frame thủ công: autoRelease=true.
    }
}
```

`retainedDuplicate()` tạo view cùng vùng dữ liệu nhưng **tăng refCnt** để outbound frame vẫn sống sau khi inbound frame được auto-release. Điều này không sao chép nội dung; không được sửa bytes gốc trong lúc outbound còn dùng cùng memory.

Khác biệt giữa các cách làm:

| Cách làm | Memory/ownership | Hành vi |
| --- | --- | --- |
| `frame.content()` đưa thẳng outbound | Dễ dùng sau auto-release, không tách ownership | **Sai** nếu không retain |
| `retainedDuplicate()` | Chia sẻ bytes, tăng reference | Hiệu quả nếu bytes immutable trong thời gian ghi |
| `copy()` | Cấp buffer mới và sao chép bytes | Độc lập dữ liệu, tốn copy |
| `frame.retain()` và forward chính frame | Tăng refCnt cả frame | Cần chỉ một owner cho mỗi reference; cân nhắc pipeline |

Nếu outbound write ném exception đồng bộ trước khi nhận ownership, cần xử lý release theo contract cụ thể. Khi message đã được Netty chấp nhận, không tự release thêm trong write listener chỉ vì future fail.

## 16. Khi nào nên xử lý fragments theo luồng thay vì aggregate?

Aggregation cần giữ toàn bộ message trong RAM cho tới frame cuối. Điều này tiện cho command/JSON nhỏ nhưng có chi phí nếu:

- Binary upload lớn, audio/video chunks hoặc live data.
- Có hàng nghìn connections cùng giữ incomplete messages.
- Muốn streaming hash/checksum hoặc parse incremental.
- Muốn tiêu thụ chunk sớm rồi trả lại bộ nhớ.
- Peer có thể truyền message chậm hoặc không bao giờ gửi FIN=true.
- Phải giới hạn worker queue và byte pressure theo thời gian.

Ví dụ, 10.000 connections mỗi connection giữ 128 KiB chưa hoàn chỉnh sẽ tiêu thụ xấp xỉ 1,22 GiB payload memory, chưa tính allocator, Java objects và network buffers.

### 16.1. Contract consumer: mượn bytes, không tự ý giữ

Để tránh giữ toàn bộ message, handler có thể đẩy từng chunk cho một consumer **đồng bộ, ngắn gọn, không blocking**:

```java
import io.netty.buffer.ByteBuf;

public interface BinaryChunkConsumer {
    void onBegin();
    void onChunk(ByteBuf borrowedBytes);
    void onComplete();
    void onAbort(Throwable cause);
}
```

`borrowedBytes` chỉ hợp lệ trong lời gọi `onChunk`. Consumer không được giữ reference sau callback trừ khi copy hoặc retain có ownership riêng. Nếu cần ghi disk/database, offload sang bounded queue với copy/retain/release rõ ràng; tuyệt đối không gọi blocking I/O trên EventLoop.

### 16.2. State cần quản lý theo từng connection

```text
state:
  open = false
  bytesSeen = 0
  fragmentsSeen = 0
  timeoutTask = null
  closing = false

BINARY opener (không có message đang mở):
  begin message, set deadline, consume payload
  if FIN=1 → complete; else await CONT

CONTINUATION (đang có message mở):
  consume payload, kiểm tra budget
  if FIN=1 → complete; else await CONT

PING / PONG:
  xử lý độc lập, không thay đổi bytesSeen

CLOSE / timeout / Channel inactive / handler removed:
  abort incomplete message, cancel timer, cleanup
```

Không dùng một biến static cho nhiều WebSocket clients. Nếu handler giữ fields như trên, mỗi Channel cần một instance handler mới; không đánh dấu `@Sharable`.

## 17. Ví dụ Netty: streaming binary với quota và deadline

Đoạn code dưới đây dành cho pipeline **không có WebSocketFrameAggregator**, để handler thấy từng frame. Nó chỉ hỗ trợ **binary message**, từ chối text message và áp dụng giới hạn trên tổng bytes, số fragments và tổng thời gian chờ hoàn tất.

```java
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.codec.http.websocketx.BinaryWebSocketFrame;
import io.netty.handler.codec.http.websocketx.CloseWebSocketFrame;
import io.netty.handler.codec.http.websocketx.ContinuationWebSocketFrame;
import io.netty.handler.codec.http.websocketx.PingWebSocketFrame;
import io.netty.handler.codec.http.websocketx.PongWebSocketFrame;
import io.netty.handler.codec.http.websocketx.TextWebSocketFrame;
import io.netty.handler.codec.http.websocketx.WebSocketFrame;
import io.netty.util.concurrent.ScheduledFuture;

import java.nio.channels.ClosedChannelException;
import java.util.concurrent.TimeUnit;

public final class FragmentedBinaryStreamHandler
        extends SimpleChannelInboundHandler<WebSocketFrame> {

    private static final long MAX_MESSAGE_BYTES = 1024L * 1024;
    private static final int MAX_FRAGMENTS = 512;
    private static final int MESSAGE_TIMEOUT_SECONDS = 30;

    private final BinaryChunkConsumer sink;
    private boolean open;
    private boolean closing;
    private long bytesSeen;
    private int fragmentsSeen;
    private ScheduledFuture<?> timer;

    public FragmentedBinaryStreamHandler(BinaryChunkConsumer sink) {
        this.sink = sink;
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, WebSocketFrame frame) {

        if (closing) {
            return;
        }

        if (frame instanceof PingWebSocketFrame) {
            // Chỉ dùng nhánh này nếu upstream chưa tự đáp Ping.
            ctx.writeAndFlush(
                new PongWebSocketFrame(frame.content().retain()));
            return;
        }

        if (frame instanceof PongWebSocketFrame) {
            return; // Không cộng Pong vào data message.
        }

        if (frame instanceof CloseWebSocketFrame) {
            abort(new ClosedChannelException());
            closing = true;
            ctx.close();
            return;
        }

        if (frame instanceof BinaryWebSocketFrame) {
            if (open) {
                reject(ctx, 1002, "Interleaved data message");
                return;
            }

            open = true;
            bytesSeen = 0;
            fragmentsSeen = 0;
            sink.onBegin();

            timer = ctx.executor().schedule(
                () -> {
                    if (open && !closing) {
                        reject(ctx, 1008, "Incomplete message timeout");
                    }
                },
                MESSAGE_TIMEOUT_SECONDS, TimeUnit.SECONDS);

            consume(ctx, frame);
            return;
        }

        if (frame instanceof ContinuationWebSocketFrame) {
            if (!open) {
                reject(ctx, 1002, "Orphan continuation");
                return;
            }
            consume(ctx, frame);
            return;
        }

        if (frame instanceof TextWebSocketFrame) {
            reject(ctx,
                open ? 1002 : 1003,
                open ? "Unexpected data opener" : "Binary only");
            return;
        }

        reject(ctx, 1002, "Unexpected frame");
    }

    private void consume(
            ChannelHandlerContext ctx, WebSocketFrame frame) {

        int size = frame.content().readableBytes();

        if (fragmentsSeen >= MAX_FRAGMENTS
                || size > MAX_MESSAGE_BYTES - bytesSeen) {
            reject(ctx, 1009, "Message exceeds limits");
            return;
        }

        fragmentsSeen++;
        bytesSeen += size;

        // sink được mượn ByteBuf trong callback, không giữ reference.
        sink.onChunk(frame.content());

        if (frame.isFinalFragment()) {
            open = false;
            cancelTimer();
            bytesSeen = 0;
            fragmentsSeen = 0;
            sink.onComplete();
        }
    }

    private void cancelTimer() {
        if (timer != null) {
            timer.cancel(false);
            timer = null;
        }
    }

    private void abort(Throwable cause) {
        cancelTimer();
        if (open) {
            open = false;
            bytesSeen = 0;
            fragmentsSeen = 0;
            sink.onAbort(cause);
        }
    }

    private void reject(
            ChannelHandlerContext ctx, int code, String reason) {
        if (closing) return;
        closing = true;
        abort(new IllegalStateException(reason));

        ctx.writeAndFlush(new CloseWebSocketFrame(code, reason))
            .addListener(ChannelFutureListener.CLOSE);
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx)
            throws Exception {
        abort(new ClosedChannelException());
        super.channelInactive(ctx);
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext ctx)
            throws Exception {
        abort(new ClosedChannelException());
        super.handlerRemoved(ctx);
    }

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {
        abort(cause);
        ctx.close();
    }
}
```

### 17.1. Tại sao callback không giữ full message?

Handler đẩy từng `ByteBuf` cho sink ngay khi frame nhận được rồi auto-release inbound frame sau callback. Sink có thể cập nhật digest hoặc parser incremental nhanh, không cần tích lũy toàn bộ binary content. Đó là lợi thế chính so với aggregator.

### 17.2. PING và CLOSE trong pipeline thực

Ví dụ tự trả PONG để test **handler độc lập**. Trong pipeline chứa `WebSocketServerProtocolHandler`, PING/CLOSE thường được xử lý trước khi tới business handler. Không lắp thêm logic trả PONG trùng lặp nếu upstream đã đảm nhiệm.

### 17.3. Deadline không được gia hạn bởi PING

Timer bắt đầu khi nhận opener và dừng sau FIN cuối. Client gửi PING liên tục không được dùng để duy trì vĩnh viễn một message dang dở. `IdleStateHandler` cũng chưa đủ vì client có thể gửi tiny continuations để tránh idle.

### 17.4. Giới hạn của code mẫu

Code này là khung học tập, **không** phải streaming service hoàn chỉnh: consumer callback phải không block và không giữ ByteBuf; production phải xử lý thêm callback ném exception, event-loop shutdown, việc schedule timer bị từ chối, graceful close handshake, quota toàn dịch vụ, error metrics, bounded offload và cancellation của worker tasks.

Nếu `sink.onBegin` hoặc `sink.onComplete` có side effect và ném exception, cần quy ước rollback/abort phù hợp với nghiệp vụ. WebSocket framing không tự quyết định transaction semantics.

## 18. Gửi một message phân mảnh ở chiều outbound

Một message text có thể được chia thành opener và nhiều continuation frames:

```java
import io.netty.buffer.Unpooled;
import io.netty.channel.Channel;
import io.netty.handler.codec.http.websocketx.TextWebSocketFrame;
import io.netty.handler.codec.http.websocketx.ContinuationWebSocketFrame;

import java.nio.charset.StandardCharsets;

public final class FragmentedTextSender {
    public static void sendOneMessage(Channel channel) {
        channel.write(new TextWebSocketFrame(
            false, 0,
            Unpooled.copiedBuffer("hello-", StandardCharsets.UTF_8)));

        channel.write(new ContinuationWebSocketFrame(
            false, 0,
            Unpooled.copiedBuffer("large-", StandardCharsets.UTF_8)));

        channel.writeAndFlush(new ContinuationWebSocketFrame(
            true, 0,
            Unpooled.copiedBuffer("message", StandardCharsets.UTF_8)));
    }

    private FragmentedTextSender() {}
}
```

Receiver thấy **một** text message: `hello-large-message`. Mỗi frame có own FIN/RSV/payload; opcode text chỉ xuất hiện ở opener. Không nhầm `writeAndFlush()` thành dấu kết thúc WebSocket message: **FIN** mới xác định ranh giới message.

### 18.1. Nhiều producer không được interleave hai data messages

Một lỗi dễ gặp:

```text
Task A: TEXT FIN=0 "A-"
Task B: TEXT FIN=1 "B"  ← opener mới chen vào message A
Task A: CONT FIN=1 "end"
```

Đây là frame sequence sai khi không có extension cho phép interleaving. Các producer dùng cùng Channel cần outbound message coordinator/queue để enqueue trọn sequence của từng logical data message theo đúng order; control frames vẫn có thể xen giữa theo RFC.

### 18.2. ChannelFuture không xác nhận business ACK

Write future success cho biết data đi qua Netty/OS theo contract, không chứng minh remote application đã parse hoặc commit. Nếu ứng dụng cần delivery semantics, thiết kế message ID và acknowledgment nghiệp vụ tách khỏi WebSocket FIN/opcode.

### 18.3. Outbound ByteBuf ownership

Khi write đã được Netty chấp nhận, outbound pipeline sở hữu frame/ByteBuf. Nếu producer giữ các frames trong queue chưa write, producer phải release chúng khi cancel, deadline hoặc Channel đóng. Không tự giải phóng lần hai trong write listener.

## 19. Compression extension và fragmented message

Nếu handshake thương lượng `permessage-deflate` hoặc extension liên quan:

- RSV bits mang ý nghĩa theo extension; không tự đặt bừa.
- Một compressed message có thể trải qua nhiều continuation frames.
- Compression state của message không nhất thiết reset sau mỗi frame.
- Không tự decompress từng continuation như một message riêng.
- Control frames vẫn không được phân mảnh và không là phần của data message.
- Small compressed payload có thể inflate thành lượng bytes rất lớn.

### 19.1. Giới hạn cả compressed và decompressed size

Đặt cap trên total bytes sau giải nén, tổng ByteBuf retained, CPU/time và số fragments. Thứ tự WebSocket extension decoder, UTF-8 validator và aggregator **ảnh hưởng** ngưỡng được áp dụng ở tầng nào; không mặc định aggregator luôn chống được decompression bomb trong mọi pipeline.

### 19.2. allowExtensions không tự hoàn tất extension negotiation

Cấu hình `allowExtensions=true` ở handshaker/decoder không tự đảm bảo đã có `permessage-deflate` negotiation, encoder/decoder phù hợp và security policy. Khi dùng compression, lắp extension handlers được Netty hỗ trợ và test các trường hợp fragmented compressed message.

### 19.3. Compression side channels

Nén bí mật chung context với input do attacker điều khiển có thể làm lộ thông tin qua kích thước. Đánh giá risk trước khi bật compression/context takeover cho token/secret hoặc data nhạy cảm.

## 20. Masking áp dụng theo từng frame

Theo RFC 6455, mọi frame **client gửi tới server** phải mask riêng, kể cả continuation và control; **server gửi tới client** không mask:

```text
Client → Server:
  TEXT FIN=0 MASK=1 key_A
  PING FIN=1 MASK=1 key_B
  CONT FIN=1 MASK=1 key_C

Server → Client:
  PONG FIN=1 MASK=0
```

Masking key là phần của frame encoding, không phải encryption hay authentication. Netty WebSocket encoder/decoder xử lý masking theo vai trò client/server; ứng dụng không XOR lại payload đã decode.

### 20.1. Kiểm thử wire-level khác kiểm thử message aggregation

Một unit test chỉ tạo `new ContinuationWebSocketFrame(...)` bỏ qua MASK bit, raw opcode và extended payload length header. Kiểm thử malformed masking, control frames với `FIN=0`, RSV không hợp lệ, invalid length cần đi qua WebSocket frame decoder hoặc socket integration sau handshake.

## 21. CLOSE, incomplete message và Channel lifecycle

Khi WebSocket connection nhận CLOSE trong lúc một text/binary message đang phân mảnh, logical message chưa đủ **không được dispatch** như message thành công.

Một đường cleanup đúng gồm:

1. Ngừng tiếp nhận data frames mới theo connection state.
2. Hủy timeout task dành cho partial message.
3. Báo consumer rằng operation chưa hoàn tất, nếu có.
4. Release mọi ByteBuf do application đang giữ (không release những frame đã do Netty quản lý).
5. Thực hiện close handshake theo protocol handler/policy.
6. Không tiếp tục gửi continuation của message cũ.
7. Fail các application promises đang đợi message ACK/response trên connection đó.

### 21.1. channelInactive khác CloseWebSocketFrame

CloseWebSocketFrame là tín hiệu protocol, còn `channelInactive` có thể xảy ra do TCP reset, timeout hoặc lỗi transport trước khi nhận CLOSE. Cần cleanup trong cả hai đường. `handlerRemoved` cũng phải cleanup nếu handler có pending state, dù Channel vẫn active.

### 21.2. Close status codes thường gặp

| Code | Ý nghĩa | Cách dùng trong bài |
| --- | --- | --- |
| 1000 | Normal closure | Đóng phiên bình thường |
| 1002 | Protocol error | CONT cô lập, data frames interleave sai |
| 1003 | Unsupported data | Binary-only endpoint nhận text |
| 1007 | Invalid frame payload data | UTF-8 text message không hợp lệ |
| 1008 | Policy violation | Message timeout, rate/policy constraints theo lựa chọn ứng dụng |
| 1009 | Message too big | Tổng message vượt max bytes |
| 1011 | Unexpected condition | Lỗi xử lý phía server phù hợp |
| 1005/1006 | Reserved semantic values | Không gửi làm Close status trên wire |

Các code cần được chọn theo chính sách rõ ràng; không lấy 1002 cho mọi error. Không gửi status 1005/1006 trong Close frame vì chúng được dành riêng cho mô tả tình huống, không phải frame payload code hợp lệ.

### 21.3. Reconnect không nối tiếp fragmented message cũ

Nếu TCP/WebSocket connection cũ đã đóng sau TEXT FIN=0, connection mới **không được** bắt đầu bằng CONT của message cũ. Application nếu cần resume phải định nghĩa protocol riêng như uploadId/offset/messageId và gửi message mới hợp lệ trên connection mới.

## 22. Timeout cho incomplete messages và slow-fragment attack

Một peer có thể gửi opener rồi vài byte mỗi 20 giây nhưng không bao giờ phát frame cuối:

```text
t=0s    BINARY FIN=0, payload nhỏ
t=20s   CONT FIN=0, payload 1 byte
t=40s   CONT FIN=0, payload 1 byte
t=60s   CONT FIN=0, payload 1 byte
...
không có FIN=1
```

Nếu server chờ vô hạn, từng connection giữ timeout state, parser state và có thể nhiều retained buffers. Hàng nghìn connections cùng làm vậy có thể gây memory/resource exhaustion.

### 22.1. Deadline từ opener không giống IdleStateHandler

`IdleStateHandler` có thể không phát hiện vì socket vẫn nhận bytes thường xuyên. Một **total incomplete-message deadline** cần được tính từ opener, không reset tự động khi PING hoặc tiny continuation xuất hiện.

```java
ScheduledFuture<?> timer = ctx.executor().schedule(
    () -> abortPartialMessageAndClose(),
    30, TimeUnit.SECONDS);
```

Đây là pseudocode: hàm abort phải xóa state/hủy task và gửi Close frame phù hợp. Trong ví dụ streaming ở mục 17, timer được schedule trên owning EventLoop và hủy sau FIN=true. Không tạo Thread.sleep cho từng connection.

### 22.2. Giới hạn số fragments dù tổng bytes nhỏ

Một peer có thể gửi 100.000 fragments, mỗi fragment 1 byte. Tổng dữ liệu chỉ khoảng 100 KiB nhưng số decode/callback/allocations rất lớn. Vì vậy đặt max fragments per message độc lập với max total bytes.

### 22.3. Control frames phải được xử lý kịp thời

Trong khi message đang mở, PING/PONG/CLOSE không bị chặn bởi việc application đợi FIN. Tuy nhiên nếu application tự tắt autoRead quá lâu, control frames cũng bị trễ vì Netty không đọc bytes mới; cần cân bằng liveness và backpressure.

## 23. Backpressure khi gửi và nhận fragmented messages

WebSocket chạy trên TCP nhưng application queues có thể tăng nhanh hơn khả năng xử lý:

- Channel outbound write buffer.
- Inbound chunks retain/copy đưa sang worker.
- Worker queue và database/storage writes.
- Partial aggregated message ByteBuf.
- Compression/decompression buffers.
- Application-level ACK/retry promises.

### 23.1. Xem Channel writability

```java
@Override
public void channelWritabilityChanged(
        ChannelHandlerContext ctx) throws Exception {

    if (ctx.channel().isWritable()) {
        resumeBoundedProducer();
    } else {
        pauseBoundedProducer();
    }

    ctx.fireChannelWritabilityChanged();
}
```

Hai hàm producer là logic ứng dụng. `isWritable()` là tín hiệu local Netty write buffer, không bảo đảm phía client đã xử lý xong message. Tránh enqueuing hàng nghìn frames trước khi quan sát writability.

### 23.2. setAutoRead(false) không phải giải pháp duy nhất

Tạm dừng đọc từ socket có thể bảo vệ application queue trong một số kiến trúc, nhưng không loại bỏ bytes đã được giải mã/đã queue; đồng thời có thể trì hoãn PING/CLOSE. Nếu sử dụng, phải có policy rõ để bật lại, bounded worker queue, timeout và cleanup.

### 23.3. Không block EventLoop

Tránh `Future.get()`, `sync()`, `Thread.sleep()`, file/database synchronous writes và decompress/parse nặng trong `channelRead0`. Dùng bounded executor hoặc asynchronous storage API; copy/retain data theo ownership contract và release trong mọi nhánh kết quả.

### 23.4. Quota trên toàn service

Ngay cả khi per-message cap=1 MiB, 10.000 connections đồng thời có thể tiêu thụ nhiều GiB memory. Cần max active connections, aggregate retained bytes, per-tenant quotas, rate limit và metrics. Đừng coi frame decoder limit là memory bound cho toàn server.

## 24. Kiểm thử streaming handler bằng EmbeddedChannel

Bài test sau kiểm tra một binary message chia mảnh, xen PING, và consumer nhận đúng bytes trong **một logical message**. Test sử dụng `FragmentedBinaryStreamHandler` từ mục 17, không có protocol handler phía trước để nhánh đáp PONG được quan sát rõ.

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http.websocketx.BinaryWebSocketFrame;
import io.netty.handler.codec.http.websocketx.ContinuationWebSocketFrame;
import io.netty.handler.codec.http.websocketx.PingWebSocketFrame;
import io.netty.handler.codec.http.websocketx.PongWebSocketFrame;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;

import static org.junit.jupiter.api.Assertions.*;

class WebSocketStreamingTest {

    static final class CollectingSink implements BinaryChunkConsumer {
        int begun;
        int completed;
        int aborted;
        final List<byte[]> chunks = new ArrayList<>();

        @Override
        public void onBegin() { begun++; }

        @Override
        public void onChunk(ByteBuf borrowedBytes) {
            byte[] copy = new byte[borrowedBytes.readableBytes()];
            borrowedBytes.getBytes(
                borrowedBytes.readerIndex(), copy);
            chunks.add(copy);
        }

        @Override
        public void onComplete() { completed++; }

        @Override
        public void onAbort(Throwable cause) { aborted++; }
    }

    @Test
    void fragmentedBinaryMessageSurvivesInterleavedPing() {
        CollectingSink sink = new CollectingSink();
        EmbeddedChannel channel = new EmbeddedChannel(
            new FragmentedBinaryStreamHandler(sink));

        try {
            assertFalse(channel.writeInbound(
                new BinaryWebSocketFrame(
                    false, 0,
                    Unpooled.wrappedBuffer(new byte[] {1, 2}))));

            assertEquals(1, sink.begun);
            assertEquals(0, sink.completed);

            assertFalse(channel.writeInbound(
                new PingWebSocketFrame(
                    Unpooled.copiedBuffer(
                        "hi", StandardCharsets.UTF_8))));

            PongWebSocketFrame pong = channel.readOutbound();
            assertNotNull(pong);
            try {
                assertEquals("hi",
                    pong.content().toString(StandardCharsets.UTF_8));
            } finally {
                pong.release();
            }

            assertFalse(channel.writeInbound(
                new ContinuationWebSocketFrame(
                    true, 0,
                    Unpooled.wrappedBuffer(new byte[] {3}))));

            assertEquals(1, sink.completed);
            assertEquals(0, sink.aborted);
            assertEquals(2, sink.chunks.size());
            assertArrayEquals(new byte[] {1, 2}, sink.chunks.get(0));
            assertArrayEquals(new byte[] {3}, sink.chunks.get(1));
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
```

Producer/consumer test copy bytes trong `onChunk` vì inbound frame sẽ được auto-release. Ping không làm tăng fragment count hoặc kết thúc message. Outbound Pong giữ một retained reference tới payload của Ping và test phải release sau khi `readOutbound()`.

### 24.1. Test orphan continuation và interleaved opener

Gửi `ContinuationWebSocketFrame(FIN=true)` khi handler không có message đang mở; mong handler phát Close 1002 hoặc biểu hiện protocol failure theo cấu hình. Sau một Binary(FIN=false), gửi Text(FIN=true); phải reject, không coi text là một message độc lập.

Nếu test trực tiếp objects qua EmbeddedChannel, đây là **business handler validation**. Muốn xác minh raw wire decoder, cần frame decoder test riêng.

### 24.2. Test max frame, max message và max fragments

Để test hiệu quả, inject limits thay vì thật sự tạo message 1 MiB/512 fragments cho mọi unit test. Các boundary cases gồm: đúng giới hạn, vượt 1 byte, vượt 1 fragment, zero-length final continuation, incomplete message timeout và close cleanup.

### 24.3. Test incomplete-message deadline

Với bản Netty có hỗ trợ `EmbeddedChannel.advanceTimeBy` và `runScheduledPendingTasks()`, có thể tiến virtual time thay vì ngủ thật:

```java
// Pseudocode test bổ sung:
channel.writeInbound(binaryOpenerWithFinFalse());
channel.advanceTimeBy(31, TimeUnit.SECONDS);
channel.runScheduledPendingTasks();

assertEquals(1, sink.aborted);
assertFalse(channel.isActive());
```

`binaryOpenerWithFinFalse()` là fixture cần tự định nghĩa. Kiểm tra Netty version cụ thể; nếu không có virtual-time API, inject clock/scheduler giả. Đừng block EventLoop bằng Thread.sleep để giả lập thời gian.

## 25. Kiểm thử protocol wire-level và tích hợp socket

Unit test aggregator/streaming handler không thay thế kiểm thử WebSocket frame decoder, handshake hoặc TCP/TLS. Kiểm thử integration cần xác minh:

| Test | Yêu cầu |
| --- | --- |
| HTTP/1.1 Upgrade handshake | Chỉ gửi WebSocket frames sau 101 Switching Protocols hợp lệ |
| Text/Binary opener và CONT | Đúng type/message boundary |
| TEXT FIN=0, PING, CONT FIN=1 | PONG phản hồi, message không bị phá |
| CONT ở trạng thái idle | Protocol error/close policy |
| BINARY opener rồi TEXT mới | Không interleave data messages |
| Invalid control frame FIN=0 | Decoder reject |
| Control payload dài hơn 125 B | Decoder reject |
| Client thiếu MASK | Server reject raw frame |
| Server gửi MASK=1 sai | Client reject raw frame |
| RSV bits không thương lượng | Decoder/protocol reject |
| UTF-8 split qua hai frames | Message hợp lệ khi bytes tổng đúng |
| UTF-8 malformed | Reject theo close 1007 / configured policy |
| Per-frame cap | Frame quá lớn bị từ chối |
| Per-message cap | Chuỗi fragments nhỏ không vượt quota |
| Compression và fragmented message | Decode/limit theo extension đã thương lượng |
| Slow-fragment / timeout | Partial state và ByteBuf cleanup |
| TCP reset giữa message | Không dispatch incomplete message |
| Outbound nhiều producers | Data messages không bị interleave |
| High-load/backpressure | Không queue buffer vô hạn |

### 25.1. Phân biệt packet capture với frame/message semantics

Một TCP segment có thể chứa nhiều WebSocket frames hoặc chỉ một phần header/frame; packet capture từ OS có thể bị ảnh hưởng bởi segmentation/offload. Đừng viết parser business dựa trên TCP packet boundaries.

### 25.2. Text và binary payload validation

Text có thể chứa JSON nhưng không có nghĩa mọi UTF-8 text đều là JSON hợp lệ. Binary có thể là Protobuf hoặc custom envelope; validate message length, version, auth và schema sau khi message hoàn chỉnh hoặc incremental parser được thiết kế đúng.

## 26. Protocol error khác business error

| Tình huống | Phân loại | Hành động gợi ý |
| --- | --- | --- |
| CONT không có opener | Protocol violation | Close 1002 |
| PING FIN=0 | Protocol violation | Decoder reject/close 1002 |
| Text UTF-8 không hợp lệ | Invalid text data | Close 1007 |
| Message vượt size budget | Message too big | Close 1009 |
| Binary gửi tới binary-only endpoint đúng format | Hợp lệ | Xử lý |
| Text gửi tới binary-only endpoint | Unsupported data policy | Close 1003 |
| JSON text hợp lệ UTF-8 nhưng schema sai | Business validation | Response lỗi nghiệp vụ hoặc close theo contract |
| Token/permission không hợp lệ | Authorization | Deny request/close theo policy |
| Backend exception | Application error | Metrics và response/error theo semantics |
| TCP reset giữa message | Transport interruption | Cleanup incomplete state |

Cần phân biệt telemetry của từng tầng; không ghi một metric “WebSocket decoder failed” cho mọi lỗi.

### 26.1. CLOSE giữa message không phải “mảnh cuối”

Nếu nhận TEXT FIN=0 rồi CLOSE, frame CLOSE không có vai trò tổng hợp TEXT thành message hoàn chỉnh. Hủy partial message và cleanup.

### 26.2. Masking không thay authentication

Masking chỉ là biến đổi payload ở wire frame. Nó không mã hóa bí mật, xác minh sender hay ngăn replay. Dùng WSS/TLS cho transport confidentiality/integrity và application authorization theo endpoint/data model.

## 27. Quan sát production

Những metric hữu ích:

| Metric | Ý nghĩa |
| --- | --- |
| websocket_frames_received_total | Frames nhận theo opcode |
| websocket_messages_completed_total | Logical messages hoàn chỉnh theo type |
| websocket_fragmented_messages_total | Messages gồm nhiều frames |
| websocket_fragments_per_message | Distribution số fragments |
| websocket_message_bytes | Tổng bytes mỗi message |
| websocket_incomplete_message_count | Bao nhiêu connections còn partial message |
| websocket_incomplete_message_age_seconds | Thời gian partial message sống |
| websocket_message_timeouts_total | Deadline vượt quá |
| websocket_close_total | Close code categories |
| websocket_invalid_utf8_total | Payload text sai |
| websocket_protocol_errors_total | FIN/opcode/masking/RSV violations |
| websocket_aggregator_rejects_total | Max message length exceeded |
| websocket_pending_outbound_bytes | Local buffered bytes |
| websocket_worker_queue_depth | Backpressure phía application |
| event_loop_lag_seconds | Handler/timer bị chậm |

### 27.1. Đừng đưa payload hoặc connection ID vào metric labels

Raw message payload, user ID, full URL, token và arbitrary connection ID gây cardinality cao và có thể rò dữ liệu. Dùng labels bounded như endpoint name, message type, error category; correlation ID có thể đặt trong trace/log có masking.

### 27.2. Chẩn đoán đúng tầng

- Nhiều opener nhưng ít final continuation → slow clients, timeout hoặc transport issues.
- UTF-8 failures tăng → encoding bug hoặc input không tin cậy.
- Aggregator rejects tăng → message size distribution vượt cap hoặc abuse.
- ByteBuf direct memory tăng theo partial message → quota/cleanup vấn đề.
- EventLoop lag tăng → blocking handler hoặc CPU load, gây PING/PONG trễ.
- Write future success nhưng client không ACK nghiệp vụ → cần application-level confirmation, không thể dựa vào FIN.

## 28. Lỗi triển khai thường gặp và cách khắc phục

**Lỗi 1 — Coi mỗi WebSocket frame là một message.** Xử lý theo FIN/continuation hoặc đặt aggregator.

**Lỗi 2 — Dựa vào mỗi TCP read để xác định frame.** Dùng WebSocket decoder chuẩn.

**Lỗi 3 — Nhầm FIN với TCP FIN hoặc Connection close.** FIN của WebSocket chỉ kết thúc message.

**Lỗi 4 — Nhận CONT trong trạng thái idle như text mới.** Đây là protocol error.

**Lỗi 5 — Gửi TEXT mới khi message cũ chưa FIN=true.** Serialize data message fragments.

**Lỗi 6 — Ghép Ping payload vào body.** Control frames riêng và có thể xen giữa.

**Lỗi 7 — Gửi control frame FIN=false hoặc >125 byte.** Không được phân mảnh control frames.

**Lỗi 8 — Decode UTF-8 riêng từng fragment.** Dùng incremental validator hoặc aggregate rồi decode.

**Lỗi 9 — Chỉ giới hạn từng frame.** Giới hạn tổng message bytes, fragments count và deadline.

**Lỗi 10 — Không giới hạn decompressed payload.** Compression bomb có thể vượt cap trên wire.

**Lỗi 11 — Đặt HttpObjectAggregator để ghép WebSocket frames.** Phải dùng WebSocketFrameAggregator hoặc custom state.

**Lỗi 12 — Không kiểm tra ByteBuf auto-release.** Có thể use-after-release hoặc double release.

**Lỗi 13 — Retain buffer nhưng không release khi timeout/close.** Dễ rò direct memory.

**Lỗi 14 — Block EventLoop trong fragment callback.** Gây tăng latency trên toàn Channel group.

**Lỗi 15 — Không dọn partial message khi Channel inactive.** Hệ thống giữ stale state.

**Lỗi 16 — Reset deadline mỗi khi PING.** Cho phép slow-message sống mãi.

**Lỗi 17 — Dùng một stateful handler @Sharable trên mọi Channel.** Có thể trộn data giữa clients.

**Lỗi 18 — Tin masking là encryption/authentication.** Cần WSS và authz riêng.

**Lỗi 19 — Unit test object-level rồi tin đã kiểm thử raw wire.** Cần decoder/handshake/integration tests.

**Lỗi 20 — Dùng WebSocket FIN như application ACK.** FIN không nói remote business handler đã xử lý thành công.

## 29. Checklist trước khi phát hành

1. Endpoint xác định được text, binary hay cả hai không?
2. Pipeline đã có WebSocket frame decoder/handshake đúng chưa?
3. Đã quyết định dùng aggregator hay streaming state machine chưa?
4. Có giới hạn riêng từng frame và tổng message không?
5. Có max fragments/message và total incomplete deadline không?
6. Có chấp nhận Ping/Pong xen giữa data fragments không?
7. UTF-8 text được validate across frames không?
8. Control frames được bảo đảm FIN=1, payload <=125 B không?
9. Masking client/server và RSV extension validation đúng không?
10. Với compression, đã giới hạn decompressed bytes/time chưa?
11. Có cleanup khi CLOSE, channelInactive, handlerRemoved và exception không?
12. `ByteBuf` retain/copy/release có ownership rõ không?
13. Có tránh blocking EventLoop và worker queue unbounded không?
14. Có giới hạn aggregate pending bytes trên toàn server không?
15. Có outbound coordinator nếu nhiều tasks gửi fragments cùng Channel không?
16. Có phân biệt protocol errors với business schema/auth errors không?
17. Có application ACK nếu nghiệp vụ cần delivery confirmation không?
18. Có test EmbeddedChannel cho fragments, UTF-8, Ping và timeout không?
19. Có socket integration test cho raw opcode/mask/RSV/close handshake không?
20. Có quan sát incomplete-message age, reject rate và direct memory pressure không?

## 30. Câu hỏi tự kiểm tra và bài tập

**Câu hỏi kiến thức:**

1. WebSocket frame khác WebSocket message ở điểm nào?
2. Opcode 0x0 có tự định nghĩa message type không?
3. Tại sao TEXT FIN=0 phải theo sau bởi continuation frames?
4. Một PING ở giữa hai data fragments ảnh hưởng body message thế nào?
5. Vì sao control frames không được fragment?
6. Ký tự UTF-8 nhiều bytes bị cắt giữa frames cần validate ra sao?
7. Vì sao per-frame max payload chưa đủ giới hạn tổng message?
8. Khi nào nên chọn WebSocketFrameAggregator?
9. Aggregator khác HttpObjectAggregator thế nào?
10. Vì sao `SimpleChannelInboundHandler` có thể auto-release frame?
11. `retainedDuplicate()` khác `copy()` thế nào?
12. Vì sao lưu ByteBuf vào worker queue cần quota/cancel cleanup?
13. Close frame khi message chưa hoàn tất nên xử lý thế nào?
14. Slow-fragment attack khác connection idle như thế nào?
15. Masking có phải encryption không?
16. permessage-deflate ảnh hưởng fragmentation và size limits ra sao?
17. EmbeddedChannel business test kiểm tra được gì, không kiểm tra được gì?
18. Khi một write future thành công, điều đó có chứng minh application ACK không?

**Bài tập A — Aggregation:** gửi TEXT FIN=0 và CONT FIN=1 qua EmbeddedChannel + WebSocketFrameAggregator. Xác minh chỉ một message hoàn chỉnh và release output.

**Bài tập B — UTF-8:** chia ba bytes của ký tự euro thành hai frames rồi validate bằng Utf8FrameValidator; thử thêm malformed byte sequence và quan sát error.

**Bài tập C — Control frame:** đặt PING giữa binary opener/continuation; xác minh PONG được trả, consumer nhận đúng total bytes, không cộng PING vào body.

**Bài tập D — Resource quotas:** thiết lập message cap nhỏ, giới hạn max fragments và timeout. Thử oversized message, tiny fragments, opener không có FIN cuối và cleanup khi Channel đóng.

**Bài tập E — Outbound messages:** viết per-Channel queue để hai producers không interleave fragments, đồng thời hỗ trợ control PING và writability-driven sending.

**Bài tập F — Ownership:** echo binary bằng retainedDuplicate, sau đó viết phiên bản copy; dùng leak detection và test refCnt trong success/failure/close.

**Bài tập G — Compression:** dựng test handshake với permessage-deflate, gửi compressed fragmented message rồi xác minh payload sau inflate không vượt quota.

**Bài tập H — Production scenario:** thiết kế binary upload qua WebSocket với bounded workers, total message deadline, streaming checksum, rate limiting, overall resource budget và application-level ACK.

## 31. Tài liệu tham khảo

- **RFC 6455**, đặc biệt mục 5.2–5.5 (data framing, fragmentation và control frames), mục 7 (closing handshake), mục 8.1 (UTF-8), mục 10 (security considerations): https://www.rfc-editor.org/rfc/rfc6455
- **Netty 4.1 API**, các lớp `WebSocketFrame`, `ContinuationWebSocketFrame`, `WebSocketFrameAggregator`, `WebSocketServerProtocolHandler`, `Utf8FrameValidator`: https://netty.io/4.1/api/io/netty/handler/codec/http/websocketx/package-summary.html
- **Netty 4.1 API**, `SimpleChannelInboundHandler`: https://netty.io/4.1/api/io/netty/channel/SimpleChannelInboundHandler.html
- **Netty 4.1 API**, `EmbeddedChannel`: https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html

Phiên bản Netty cần được kiểm tra theo dependencies thực tế. Những đoạn code được viết theo API Netty 4.1/Java 17+ làm tài liệu học; tính chính xác runtime/integration sẽ được kiểm tra trong bước Content QA chuyên môn của dự án.

## 32. Ghi nhớ

**Một WebSocket message có thể nằm trong một data frame hoặc nhiều frames, bắt đầu bằng Text/Binary và tiếp tục qua opcode=0x0 cho đến FIN=true.** Control frames như PING/PONG/CLOSE có thể xuất hiện giữa fragments nhưng không góp vào payload và không được fragment. UTF-8 text phải hợp lệ trên toàn message, không nhất thiết từng frame. Với Netty, chọn `WebSocketFrameAggregator` khi message nhỏ/có cap hoặc streaming handler khi cần xử lý incremental; ở cả hai cách phải quản lý max frame, max message, số fragments, incomplete-message deadline, extension decompression, ByteBuf ownership và backpressure. Không chặn EventLoop, không quên dọn state khi CLOSE/channelInactive, và dùng EmbeddedChannel cùng socket tests để xác minh cả message assembly lẫn wire protocol. **FIN hoàn tất WebSocket message, không đóng TCP connection và không phải application ACK.**
