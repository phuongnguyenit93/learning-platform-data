# Ping, pong và phát hiện kết nối không còn phản hồi

> **Chương:** WebSocket  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — xây dựng client/server mạng bất đồng bộ với Netty, hiểu EventLoop, Channel, pipeline handler, codec và các transport TCP/UDP; rèn luyện quản lý ByteBuf, reference counting, backpressure, TLS, kiểm thử EmbeddedChannel và tránh chặn EventLoop.

Một WebSocket đã nâng cấp thành công từ HTTP có thể tồn tại hàng phút hoặc hàng giờ để truyền dữ liệu hai chiều. Tuy nhiên, việc `Channel.isActive()` vẫn bằng `true` **không chứng minh đầu bên kia còn sống hoặc còn xử lý dữ liệu**. Máy khách có thể tắt Wi-Fi, NAT hết hạn, proxy đóng một chiều, đường mạng bị blackhole hoặc EventLoop bị chặn mà TCP chưa kịp báo lỗi.

WebSocket định nghĩa **Ping (opcode 0x9)** và **Pong (opcode 0xA)** là *control frames* để kiểm tra khả năng phản hồi và hỗ trợ giữ hoạt động của kết nối. Sau khi gửi Ping chứa một payload xác định, bên gửi có thể đợi **Pong với cùng payload** trong một khoảng thời gian giới hạn. Nếu phản hồi không đến, ứng dụng đánh dấu connection không còn đáp ứng kỳ vọng và chủ động cleanup.

Bài này thiết kế một heartbeat đúng phạm vi **WebSocket protocol** trong Netty 4.1.x: chỉ bắt đầu sau handshake, cho phép Netty tự xử lý Ping inbound, bật chuyển tiếp Pong bằng `dropPongFrames(false)`, định kỳ gửi Ping có nonce, theo dõi một outstanding challenge, timeout có giới hạn và giải phóng timer/ByteBuf khi connection đóng. Các ví dụ dùng `EmbeddedChannel` để kiểm thử mà không cần chờ thời gian thực.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt Ping, Pong, application heartbeat, TCP keepalive và `IdleStateHandler`.
2. Giải thích vì sao `Channel.isActive()`, TCP write success và dữ liệu inbound gần đây không tự chứng minh một Ping đã được trả lời.
3. Trình bày RFC 6455: opcode, FIN, giới hạn payload, masking, nghĩa vụ trả Pong và unsolicited Pong.
4. Hiểu Ping/Pong có thể xen vào giữa các frame của một message đang bị fragmentation.
5. Giải thích Pong phản hồi phải mang **đúng payload** của Ping.
6. Phân biệt liveness qua protocol với readiness/health nghiệp vụ.
7. Biết khi nào Netty tự xử lý Ping và tại sao `dropPongFrames(false)` quan trọng với heartbeat.
8. Chọn nơi đặt `WebSocketServerProtocolHandler` và heartbeat handler trong pipeline.
9. Không gửi Ping trước khi WebSocket handshake hoàn tất.
10. Thiết kế state machine IDLE → WAITING_PONG → ALIVE/TIMED_OUT → CLOSED.
11. Dùng nonce/challenge để bỏ qua Pong lạ, Pong trễ hoặc Pong không khớp.
12. Giới hạn một Ping đang chờ, chu kỳ, timeout và tài nguyên được giữ.
13. Triển khai heartbeat bằng EventLoop scheduler mà không `Thread.sleep` hoặc `Future.sync` trong handler.
14. Hủy scheduled tasks khi `channelInactive` và `handlerRemoved`.
15. Giữ đúng ownership của `PingWebSocketFrame`/`PongWebSocketFrame` và `ByteBuf`.
16. Phân biệt silent close khi peer không phản hồi với close handshake bình thường.
17. Dùng `EmbeddedChannel.freezeTime/advanceTimeBy/runScheduledPendingTasks` để kiểm thử Ping/Pong/timeout.
18. Thiết kế metrics, cảnh báo, proxy idle timeout và chiến lược reconnect có backoff.
19. Nhận diện giới hạn browser WebSocket API, TLS, masking, rate limiting và authentication.
20. Chọn khi nào ứng dụng cần thêm heartbeat nghiệp vụ thay vì chỉ Ping/Pong transport-level.

## 2. Vì sao WebSocket có thể “trông còn sống” dù peer đã biến mất?

Một TCP connection là một abstraction của hai endpoint. Kernel có thể chưa phát hiện peer biến mất nếu không có hoạt động truyền/nhận đủ để lộ lỗi. Trong các trường hợp NAT, firewall hoặc load balancer cắt session âm thầm, ứng dụng có thể nhìn thấy Channel `active` trong khi mọi gói tiếp theo không được peer nhận.

Một số tình huống:

| Hiện tượng | `Channel.isActive()` có thể ra sao? | Rủi ro |
| --- | --- | --- |
| Client di chuyển sang mạng khác | Vẫn `true` trong một khoảng | Server tiếp tục giữ session cũ |
| Proxy đóng mapping idle | Vẫn `true` nếu không có FIN/RST tới server | Message mới gửi không có phản hồi |
| Client process crash | Có thể sớm nhận close/reset, có thể chậm | Pending requests/notifications treo |
| EventLoop bị chặn 20 giây | Channel có thể active | Ping/Pong bị xử lý muộn dù network khỏe |
| Peer đọc TCP nhưng application logic treo | WebSocket stack có thể trả Pong | Protocol alive nhưng nghiệp vụ chưa ready |
| TCP socket writable tại local | Write future có thể thành công | Không chứng minh peer nhận/xử lý dữ liệu |

**Failure detector dựa trên timeout chỉ đưa ra quyết định theo chính sách**, không chứng minh tuyệt đối peer đã chết. Network có thể chậm, scheduler có thể stall hoặc peer vẫn chạy nhưng không phản hồi kịp trong SLA.

### Ba câu hỏi khác nhau

- **Socket/transport còn usable?** TCP và Netty Channel lifecycle trả lời một phần.
- **WebSocket endpoint còn phản hồi control frame?** Ping → matching Pong theo deadline.
- **Business application có thực hiện công việc đúng hạn?** Cần request deadline, application ACK hoặc health check riêng.

Không dùng một tín hiệu duy nhất thay cho cả ba câu hỏi.

## 3. Ping/Pong là WebSocket control frames

Theo RFC 6455, control frames hiện có:

| Frame | Opcode | Mục đích |
| --- | --- | --- |
| Close | `0x8` | Bắt đầu/hoàn tất đóng WebSocket connection |
| Ping | `0x9` | Kiểm tra khả năng phản hồi, keepalive |
| Pong | `0xA` | Phản hồi Ping hoặc heartbeat một chiều không được yêu cầu |

Các control frames có các ràng buộc:

- **FIN phải bằng 1**: control frame **không được fragmentation**.
- Payload dài **tối đa 125 byte**, bao gồm cả dữ liệu Ping/Pong.
- Các control frames **có thể xen vào giữa** các fragments của một data message.
- Sau khi nhận Ping, endpoint **phải** gửi Pong trừ khi đã nhận Close; RFC khuyến nghị phản hồi sớm.
- Pong trả lời Ping **phải giữ nguyên application data** của Ping, không đổi mã hóa/bytes.
- Endpoint có thể gửi **unsolicited Pong** (Pong không có Ping tương ứng); bên nhận **không** phải gửi lại Pong cho nó.

### Ví dụ

```text
Client → Server: Ping payload = [0x01, 0x02, 0x03]
Server → Client: Pong payload = [0x01, 0x02, 0x03]
```

Đáp án Pong có payload `[0x03,0x02,0x01]` là không khớp challenge và **không nên hoàn tất** heartbeat đã gửi.

### Pong “trống” có hợp lệ không?

Có. Ping không có payload có thể được trả bằng Pong không có payload. Nhưng nếu ứng dụng muốn ghép một Pong với một Ping cụ thể và loại bỏ phản hồi cũ, **nên dùng payload challenge riêng** thay vì chỉ đợi “một Pong bất kỳ”.

## 4. Ping và Pong trên wire: FIN, opcode, masking

WebSocket frame có phần đầu gồm FIN/RSV/opcode, MASK bit, payload length và tùy chọn masking key. Với frame nhỏ, trường payload length thường nằm trong 7 bits cuối của byte thứ hai.

```text
Byte 0: FIN | RSV1 RSV2 RSV3 | opcode
Byte 1: MASK | payload length (7 bits)
[Extended length nếu cần, nhưng control <=125]
[Masking key 4 byte nếu MASK=1]
[Payload bytes]
```

Với Ping server → client mang 8 byte payload (server không mask):

```text
89 08 <8 payload bytes>
│  │
│  └─ MASK=0, payload length=8
└──── FIN=1, opcode=9 (Ping)
```

Với Ping client → server, **client bắt buộc mask frame**:

```text
89 88 [4-byte masking key] [8 masked payload bytes]
│  │
│  └─ MASK=1, payload length=8
└──── FIN=1, opcode=9
```

WebSocket masking của client **không phải encryption hay authentication**. Server gửi frames **không mask**; TLS của `wss://` mới bảo vệ tính bí mật/toàn vẹn kênh theo cấu hình TLS.

### Cấm fragmented control frame

Một Text/Binary message dài có thể dùng các Continuation frames. Ping/Pong vẫn là frame độc lập với FIN=1, tối đa 125 byte; không được chia một Ping 200 byte thành nhiều control fragments.

## 5. Ping/Pong có thể xen vào giữa message bị phân mảnh

Giả sử client gửi một message text lớn dưới dạng:

```text
TextWebSocketFrame(FIN=false, "Hello ")
PingWebSocketFrame(FIN=true, nonce 8 byte)
ContinuationWebSocketFrame(FIN=true, "world")
```

Server cần trả Pong đúng nonce mà **không phải đợi toàn bộ message text hoàn tất**. Nếu WebSocket protocol chỉ xử lý Ping sau khi ghép cả message lớn, latency heartbeat có thể rất cao và vi phạm mục đích control frames.

### Ranh giới Netty

`WebSocketFrameAggregator` (nếu dùng) gom data frames theo chính sách, nhưng protocol control frames cần được xử lý đúng quy tắc. Đừng viết custom decoder “gom tất cả frames tới FIN cuối” mà bỏ qua Ping nằm giữa một message fragmented.

## 6. Khi nào được gửi Ping?

RFC cho phép gửi Ping **sau khi WebSocket connection được thiết lập** và trước khi đóng. Với server dùng HTTP/1.1 Upgrade:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Netty Server
    C->>S: GET /ws + Upgrade: websocket
    S-->>C: HTTP 101 Switching Protocols
    Note over S: WebSocket handshake complete
    S-->>C: Ping(nonce=42)
    C-->>S: Pong(nonce=42)
    C->>S: Text/Binary data
    Note over S: Periodic Ping / response deadline
```

**Không gửi Ping tại `channelActive()`** của `NioSocketChannel`, vì TCP active không có nghĩa HTTP Upgrade đã xong. Nếu gửi WebSocket control bytes trước response HTTP 101, client vẫn đang đọc HTTP headers và có thể coi connection malformed.

### Bắt đầu sau handshake event của Netty

Server protocol handler cung cấp:

```java
if (evt instanceof WebSocketServerProtocolHandler.HandshakeComplete) {
    // HTTP Upgrade thành công; giờ mới bật heartbeat.
}
```

Sự kiện cũ `ServerHandshakeStateEvent.HANDSHAKE_COMPLETE` có thể còn xuất hiện, nhưng API Netty 4.1 khuyến nghị dùng `HandshakeComplete` object mới để có thêm metadata. Bài demo bên dưới dùng loại mới.

## 7. Netty xử lý Ping tự động, nhưng Pong có thể bị ẩn

`WebSocketServerProtocolHandler` phụ trách HTTP handshake và các control frames. Trong implementation Netty 4.1 `WebSocketProtocolHandler`:

- Nhận `PingWebSocketFrame` → retain payload và gửi `PongWebSocketFrame` tương ứng.
- Nhận `PongWebSocketFrame` → có thể **drop** (không forward) theo cấu hình.
- Các `TextWebSocketFrame`/`BinaryWebSocketFrame` được chuyển cho application handler.

Vì vậy, khi đặt custom heartbeat **sau** `WebSocketServerProtocolHandler`:

```java
WebSocketServerProtocolConfig config =
    WebSocketServerProtocolConfig.newBuilder()
        .websocketPath("/ws")
        .dropPongFrames(false) // RẤT QUAN TRỌNG
        .build();

ch.pipeline()
  .addLast("http", new HttpServerCodec())
  .addLast("aggregator", new HttpObjectAggregator(65536))
  .addLast("websocket", new WebSocketServerProtocolHandler(config))
  .addLast("heartbeat", new WsHeartbeatHandler())
  .addLast("business", new MyBusinessHandler());
```

Nếu bỏ `dropPongFrames(false)` trong cấu hình thông thường, protocol handler có thể tiêu thụ Pong trước khi custom handler nhìn thấy. Kết quả: client trả Pong đúng chuẩn nhưng server **vẫn báo timeout giả**.

### Ai trả lời Ping inbound?

**Chỉ cần một tầng làm việc đó.** Khi đã dùng `WebSocketServerProtocolHandler`, không cần đặt một handler sau nó để tự gửi Pong cho mọi Ping; Ping đã được protocol handler xử lý. Nếu bạn tự xây pipeline chỉ gồm WebSocket frame encoder/decoder mà **không** dùng protocol handler, thì application chịu trách nhiệm trả Pong đúng RFC.

### Cẩn thận với pipeline order

Một handler nhận `channelRead` trước `WebSocketServerProtocolHandler` có thể thấy Ping/Pong nhưng phải tôn trọng ownership/forwarding; nếu vô tình release frame hoặc nuốt event, protocol handler không thể trả Pong. Cách dạy học rõ nhất là **protocol handler trước, heartbeat sau**, với `dropPongFrames(false)`.

## 8. `IdleStateHandler` hỗ trợ phát hiện idle, không phải Ping protocol

`IdleStateHandler` phát `IdleStateEvent` dựa trên hoạt động read/write Channel. Nó không tự tạo `PingWebSocketFrame` và không xác nhận Pong.

| Idle state | Sự kiện được kích hoạt khi | Ý nghĩa |
| --- | --- | --- |
| `READER_IDLE` | Không có read trong thời gian cấu hình | Không có dữ liệu inbound được ghi nhận |
| `WRITER_IDLE` | Không có write trong thời gian cấu hình | Không có outbound write được ghi nhận |
| `ALL_IDLE` | Không có read và write | Không có traffic theo metric của handler |

Ví dụ chỉ gửi Ping khi không có outbound traffic:

```java
ch.pipeline()
  .addLast("ws", new WebSocketServerProtocolHandler(config))
  .addLast("idle", new IdleStateHandler(0, 30, 0))
  .addLast("heartbeat", new WsIdleHeartbeatHandler());
```

Trong `userEventTriggered` của custom handler, xử lý `IdleStateEvent` với `IdleState.WRITER_IDLE` rồi gửi Ping. Nếu cũng đặt policy reader idle, phải hiểu inbound text frames và Pong đều có thể reset read-idle tùy vị trí `IdleStateHandler` trong pipeline.

### Hai thiết kế khác nhau

- **Idle-triggered heartbeat:** Gửi Ping khi quá lâu không có write. Tốt cho idle keepalive.
- **Periodic challenge heartbeat:** Gửi Ping theo nhịp, **kể cả khi có text/binary traffic**. Tốt hơn khi mục tiêu là chứng minh peer vẫn trả lời control frame.

Nếu server đang gửi message liên tục, `WRITER_IDLE` có thể **không bao giờ xảy ra**. Đó không phải lỗi Netty, nhưng đồng nghĩa idle-triggered heartbeat **không kiểm tra Pong trong lúc đang có nhiều traffic**. Bài demo chọn periodic challenge, còn `IdleStateHandler` được giải thích như công cụ bổ trợ.

## 9. Không đồng nhất reader idle với không nhận Pong

Nếu đặt `ReadTimeoutHandler(60)` hoặc `IdleStateHandler(60,0,0)`, bất kỳ dữ liệu inbound nào theo tầng được quan sát đều có thể làm reset bộ đếm read-idle.

Ví dụ:

```text
t=0     Server gửi Ping(42)
t=1     Client gửi Text("hello"), không gửi Pong
t=20    Client gửi Binary(...)
t=40    Client gửi Text("still here")
t=61    Không có Pong(42)
```

Nếu chỉ dựa vào READER_IDLE thì dữ liệu inbound thường xuyên khiến connection vẫn được xem là hoạt động. Nhưng challenge Ping **chưa hề được trả lời**. Nếu bạn cần phát hiện khả năng xử lý Ping/Pong, phải giữ **per-challenge deadline**.

Ngược lại, một ứng dụng có thể coi bất kỳ authenticated traffic hợp lệ nào là liveness đủ tốt, không cần Ping riêng. Chọn chính sách theo nhu cầu, không biến mọi READER_IDLE thành `ctx.close()` mà bỏ qua tải/latency thực tế.

## 10. State machine heartbeat một outstanding Ping

Một state machine đơn giản, dễ kiểm chứng:

```mermaid
flowchart TD
    H["HTTP Upgrade thành công"] --> R["READY: chưa có Ping chờ"]
    R --> T["Đến kỳ heartbeat"]
    T --> W["WAITING_PONG: tạo nonce, gửi Ping, arm deadline"]
    W --> V{"Có Pong đúng nonce trước hạn?"}
    V -->|Có| A["ALIVE: hủy deadline, ghi RTT"]
    A --> R
    V -->|Pong sai/unsolicited| W
    V -->|Quá deadline hoặc write fail| C["TIMEOUT / CLOSING"]
    C --> D["Đóng Channel, hủy timers, cleanup"]
    R -->|Channel inactive| D
    W -->|Channel inactive| D
```

### Bất biến quan trọng

1. Không có Ping trước `HandshakeComplete`.
2. Có nhiều nhất **một** Ping còn đang chờ Pong.
3. Mỗi Ping có nonce riêng, không dùng kết quả của một Pong trễ cho challenge mới.
4. Chỉ **matching Pong** trong deadline mới hoàn tất liveness challenge.
5. Nếu Ping write fail, đóng connection/record failure theo policy.
6. Nếu Pong timeout, không tiếp tục gửi Ping vô hạn trên cùng connection.
7. Timer bị hủy khi nhận đúng Pong hoặc Channel đóng/handler bị gỡ.
8. Mọi state mutable thuộc **một EventLoop**; không cần `synchronized` nếu tuân thread confinement.
9. Sau khi đã chuyển sang trạng thái terminal, callback cũ không được tạo Ping mới.
10. Một Pong không hủy business request deadline của các requests đang chạy.

## 11. Tạo payload Ping bằng nonce 8 byte

Một nonce/challenge 64 bit đủ nhỏ để nằm trong control-frame payload (8 byte so với giới hạn 125 byte). Ví dụ:

```java
long nonce = ThreadLocalRandom.current().nextLong();

ByteBuf bytes = ctx.alloc().buffer(8);
bytes.writeLong(nonce);

ctx.writeAndFlush(new PingWebSocketFrame(bytes));
```

Pong trả lời phải chứa **cùng tám bytes**. Ở bên nhận:

```java
ByteBuf content = pong.content();

if (content.readableBytes() == 8 &&
    content.getLong(content.readerIndex()) == expectedNonce) {
    // Đúng challenge.
}
```

Dùng `getLong` thay vì `readLong` khi không cần thay reader index. Không decode nonce bằng `toString(UTF_8)` vì payload Ping/Pong là **binary tùy ý**, không phải text.

### Nonce không thay authentication

`ThreadLocalRandom` phù hợp để tạo challenge đơn giản và phân biệt late Pong trong một connection, **không phải bí mật xác thực mật mã**. Nếu threat model gồm attacker có thể giả mạo traffic, phải dùng `wss://`, authentication và replay protection phù hợp; không dựa vào một số 64 bit như token đăng nhập.

## 12. Chọn chu kỳ và thời hạn phản hồi

Một cấu hình minh họa:

| Tham số | Giá trị ví dụ | Mục đích |
| --- | --- | --- |
| Ping interval | 30 giây | Cứ khoảng 30 giây tạo một challenge |
| Pong timeout | 10 giây | Giới hạn thời gian từ lúc bắt đầu gửi tới matching Pong |
| Outstanding Ping | 1 | Tránh memory/race và chồng challenges |
| Payload | 8 bytes | Nonce để correlate |
| Max WebSocket frame payload | 64 KiB | Bảo vệ từ data frames lớn |
| Handshake timeout | 10 giây | Không giữ kết nối Upgrade chưa hoàn tất mãi |
| Forced close sau timeout | Ngay theo policy demo | Ngăn giữ socket “zombie” |

Các số trên **không phải mặc định bắt buộc của RFC/Netty**. Cần đo RTT p95/p99, độ trễ GC/EventLoop, NAT/proxy idle timeout, mobile network và tiêu thụ pin trước khi áp dụng.

### Hai giới hạn thời gian

- **Interval:** Bao lâu bắt đầu gửi một Ping mới nếu còn hoạt động.
- **Deadline:** Bao lâu cho phép một Ping chờ Pong; quá hạn phải có hành động.

Đặt interval 30 giây mà không có deadline là **keepalive phát ra nhưng không có failure detection**.

## 13. Khi nào đồng hồ bắt đầu đếm timeout?

Có hai policy:

1. Bắt đầu deadline khi **enqueue Ping vào outbound pipeline**; giới hạn cả tình huống outbound bị nghẽn. Đây là policy demo.
2. Bắt đầu đo Pong RTT sau khi Ping write future hoàn tất; cần **một write timeout riêng** cho giai đoạn trước đó, nếu không write bị kẹt có thể chờ mãi.

Điều quan trọng: `ChannelFuture` write success **không chứng minh peer đã nhận Ping**, chỉ là mốc local Netty/transport. Nếu tính từ write callback, gọi đó là thời gian quan sát ACK/Pong sau local write, không tự nhận là độ trễ peer thuần túy.

### Nếu EventLoop bị block

Timer và inbound event chạy trên EventLoop. Nếu EventLoop bị block 15 giây, timeout callback/Pong callback có thể đến muộn và thứ tự quan sát thay đổi. Nên dùng `System.nanoTime()` cho elapsed wall-clock monotonic và đo EventLoop lag. Timeout là quyết định theo deadline, không phải chứng cứ chắc chắn peer chết.

## 14. Ví dụ đầy đủ: WsHeartbeatHandler dùng nonce, deadline và cleanup

**File:** `WsHeartbeatHandler.java`. Đây là custom handler có state riêng cho **mỗi WebSocket Channel**, không đánh dấu `@Sharable`. Handler đặt **sau** `WebSocketServerProtocolHandler` đã cấu hình `dropPongFrames(false)`.

Thiết kế: cứ 30 giây tạo Ping nếu chưa có Ping chờ; nếu Pong khớp trong 10 giây thì ghi RTT và hủy deadline; nếu write thất bại hoặc hết deadline thì đóng Channel. Ping/Pong inbound khác được xử lý bởi WebSocket protocol handler phía trước.

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.handler.codec.http.websocketx.PingWebSocketFrame;
import io.netty.handler.codec.http.websocketx.PongWebSocketFrame;
import io.netty.handler.codec.http.websocketx.WebSocketServerProtocolHandler;
import io.netty.util.ReferenceCountUtil;
import io.netty.util.concurrent.ScheduledFuture;

import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;

public final class WsHeartbeatHandler
        extends ChannelInboundHandlerAdapter {

    private static final long INTERVAL_SECONDS = 30;
    private static final long PONG_TIMEOUT_SECONDS = 10;
    private static final long TIMEOUT_NANOS =
        TimeUnit.SECONDS.toNanos(PONG_TIMEOUT_SECONDS);

    private boolean upgraded;  // Chỉ sau WebSocket handshake.
    private boolean waiting;   // Có Ping đang chờ matching Pong.
    private boolean stopped;
    private long outstandingNonce;
    private long pingStartNanos;
    private long lastRttNanos = -1;

    private ScheduledFuture<?> periodicTask;
    private ScheduledFuture<?> timeoutTask;

    @Override
    public void userEventTriggered(ChannelHandlerContext ctx, Object evt)
            throws Exception {
        if (evt instanceof WebSocketServerProtocolHandler.HandshakeComplete
                && !upgraded && !stopped) {
            upgraded = true;
            try {
                periodicTask = ctx.executor().scheduleAtFixedRate(
                    () -> tick(ctx),
                    INTERVAL_SECONDS,
                    INTERVAL_SECONDS,
                    TimeUnit.SECONDS);
            } catch (RejectedExecutionException rejected) {
                stopAndClose(ctx);
            }
        }

        // Cho business/observability handlers tiếp tục thấy event.
        ctx.fireUserEventTriggered(evt);
    }

    private void tick(ChannelHandlerContext ctx) {
        if (!upgraded || stopped || !ctx.channel().isActive()) {
            return;
        }
        if (waiting) {
            return; // Không gửi chồng Ping, deadline sẽ quyết định.
        }

        long nonce = ThreadLocalRandom.current().nextLong();
        ByteBuf payload = ctx.alloc().buffer(Long.BYTES);
        payload.writeLong(nonce);

        waiting = true;
        outstandingNonce = nonce;
        pingStartNanos = System.nanoTime();

        try {
            timeoutTask = ctx.executor().schedule(() -> {
                if (waiting && !stopped &&
                        outstandingNonce == nonce) {
                    stopAndClose(ctx);
                }
            }, PONG_TIMEOUT_SECONDS, TimeUnit.SECONDS);
        } catch (RejectedExecutionException rejected) {
            // Chưa chuyển payload cho Netty: chúng ta vẫn là owner.
            payload.release();
            stopAndClose(ctx);
            return;
        }

        // Từ đây outbound Netty sở hữu frame/payload.
        ChannelFuture write = ctx.writeAndFlush(
            new PingWebSocketFrame(payload));

        write.addListener((ChannelFutureListener) result -> {
            // Tránh callback write cũ đóng session sau Pong hợp lệ.
            if (!result.isSuccess() && waiting && !stopped &&
                    outstandingNonce == nonce) {
                stopAndClose(ctx);
            }
        });
    }

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg)
            throws Exception {
        if (msg instanceof PongWebSocketFrame) {
            try {
                receivePong(ctx, (PongWebSocketFrame) msg);
            } finally {
                // Terminal consumer của Pong, không forward.
                ReferenceCountUtil.release(msg);
            }
            return;
        }

        // Chuyển ownership text/binary/frames khác cho handler sau.
        ctx.fireChannelRead(msg);
    }

    private void receivePong(ChannelHandlerContext ctx,
                             PongWebSocketFrame pong) {
        if (!upgraded || stopped || !waiting) {
            return; // Unsolicited/late Pong không tạo liveness success.
        }

        ByteBuf content = pong.content();
        if (content.readableBytes() != Long.BYTES ||
                content.getLong(content.readerIndex()) !=
                    outstandingNonce) {
            return; // Payload lạ: không hủy timeout.
        }

        long elapsed = System.nanoTime() - pingStartNanos;
        if (elapsed >= TIMEOUT_NANOS) {
            // Callback deadline có thể chưa chạy do EventLoop stall.
            stopAndClose(ctx);
            return;
        }

        waiting = false;
        lastRttNanos = elapsed;
        cancelTimeout();
        // Metrics: heartbeat.rtt, heartbeat.matched_pong.
    }

    private void cancelTimeout() {
        if (timeoutTask != null) {
            timeoutTask.cancel(false);
            timeoutTask = null;
        }
    }

    private void cleanup() {
        stopped = true;
        upgraded = false;
        waiting = false;
        cancelTimeout();
        if (periodicTask != null) {
            periodicTask.cancel(false);
            periodicTask = null;
        }
    }

    private void stopAndClose(ChannelHandlerContext ctx) {
        if (stopped) return;
        cleanup();
        // Peer không đáp ứng hoặc local write lỗi:
        // đóng transport để ngừng giữ zombie session.
        ctx.close();
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx)
            throws Exception {
        cleanup();
        ctx.fireChannelInactive();
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext ctx)
            throws Exception {
        cleanup();
    }

    @Override
    public void exceptionCaught(ChannelHandlerContext ctx,
                                Throwable cause) {
        stopAndClose(ctx);
    }

    // Dành cho quan sát/test khi chạy trên đúng EventLoop.
    public boolean isWaitingForPong() {
        return waiting;
    }

    public long lastRttNanos() {
        return lastRttNanos;
    }
}
```

### Những bảo đảm của ví dụ

1. Không tạo scheduled task khi socket chỉ mới active; đợi `HandshakeComplete`.
2. Một Channel có một handler/state; không reuse chung giữa các Channel.
3. Có nhiều nhất một Ping outstanding.
4. Ping payload là 8 byte; đối chiếu nguyên vẹn, không dùng Pong tùy ý.
5. Mỗi challenge có timeout 10 giây; không treo vĩnh viễn nếu peer im lặng.
6. Outbound Ping sử dụng ByteBuf mới; không release thủ công sau khi đã giao cho Netty.
7. Inbound Pong được tiêu thụ và release đúng một lần.
8. Frames không phải Pong được forward, không vô tình nuốt text/binary data.
9. Timeout và periodic task bị hủy ở `channelInactive` và `handlerRemoved`.
10. Không dùng `Thread.sleep`, `sync` hay blocking I/O trong EventLoop.

### Giới hạn cần biết

- `System.nanoTime()` đo từ lúc Ping được enqueue, không phải một RTT đo bằng packet capture.
- Code đóng Channel ngay khi timeout. Production có thể ghi reason, phát Close frame có bounded deadline, rồi force close; đừng chờ close handshake vô hạn với peer không phản hồi.
- Không có adaptive timeout/jitter, multi-region network policy hay application-level readiness probes.
- `scheduleAtFixedRate` đơn giản nhưng có thể tạo các lượt chạy liên tiếp sau một EventLoop stall dài; production có thể dùng one-shot reschedule với jitter/lag awareness.
- Hàm đọc `isWaitingForPong()`/`lastRttNanos()` **không được gọi tùy tiện từ thread lạ**; với metrics production, publish snapshot thread-safe hoặc query trên EventLoop.
- Nếu ứng dụng cần đóng bằng close handshake hợp lệ, phải điều phối với `WebSocketServerProtocolHandler` và bounded force-close timeout của Netty version đang dùng.

## 15. Tại sao dùng ChannelInboundHandlerAdapter, không dùng SimpleChannelInboundHandler<...> ở đây?

`ChannelInboundHandlerAdapter` cho phép heartbeat handler chủ động chọn **chỉ tiêu thụ Pong**:

```java
if (msg instanceof PongWebSocketFrame) {
    try {
        handlePong((PongWebSocketFrame) msg);
    } finally {
        ReferenceCountUtil.release(msg);
    }
    return;
}
ctx.fireChannelRead(msg);
```

Nếu dùng `SimpleChannelInboundHandler<WebSocketFrame>` mà quên forward `TextWebSocketFrame`/`BinaryWebSocketFrame` với `retain()`, handler có thể auto-release và **nuốt mọi business message**.

### Khi nào SimpleChannelInboundHandler phù hợp?

Một terminal handler chỉ xử lý `PongWebSocketFrame` có thể dùng `SimpleChannelInboundHandler<PongWebSocketFrame>`; những WebSocketFrame loại khác tự được forward nếu type không match. Nhưng với ví dụ muốn minh họa ownership từng nhánh rõ ràng, `ChannelInboundHandlerAdapter` dễ kiểm tra.

### Vì sao phải copy/retain khi xử lý async?

Inbound `PongWebSocketFrame.content()` là reference-counted. Nếu cần log/metrics ngoài EventLoop, nên copy giá trị primitive `long nonce` và RTT, không giữ `ByteBuf` sang worker mà chưa `retain()`/release đúng lifecycle.

## 16. Gắn heartbeat vào server WebSocket Netty 4.1

**File:** `WsHeartbeatServer.java`. Server phục vụ `ws://127.0.0.1:8080/ws`, nhận text và echo lại; protocol Ping/Pong do Netty xử lý, ứng dụng theo dõi matching Pong. Java 8+ và Netty 4.1.x.

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.http.HttpObjectAggregator;
import io.netty.handler.codec.http.HttpServerCodec;
import io.netty.handler.codec.http.websocketx.TextWebSocketFrame;
import io.netty.handler.codec.http.websocketx.WebSocketFrame;
import io.netty.handler.codec.http.websocketx.WebSocketServerProtocolConfig;
import io.netty.handler.codec.http.websocketx.WebSocketServerProtocolHandler;

public final class WsHeartbeatServer {

    public static void main(String[] args)
            throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();

        try {
            WebSocketServerProtocolConfig wsConfig =
                WebSocketServerProtocolConfig.newBuilder()
                    .websocketPath("/ws")
                    .dropPongFrames(false)
                    .maxFramePayloadLength(64 * 1024)
                    .handshakeTimeoutMillis(10_000)
                    .build();

            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                          .addLast("http", new HttpServerCodec())
                          .addLast("httpAggregator",
                              new HttpObjectAggregator(65536))
                          .addLast("websocket",
                              new WebSocketServerProtocolHandler(wsConfig))
                          .addLast("heartbeat",
                              new WsHeartbeatHandler())
                          .addLast("business", new EchoHandler());
                    }
                });

            Channel server = bootstrap.bind(8080)
                .sync() // Main thread, không phải EventLoop.
                .channel();

            System.out.println("WebSocket ws://127.0.0.1:8080/ws");
            server.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }

    private static final class EchoHandler
            extends SimpleChannelInboundHandler<WebSocketFrame> {

        @Override
        protected void channelRead0(ChannelHandlerContext ctx,
                                    WebSocketFrame frame) {
            if (frame instanceof TextWebSocketFrame) {
                String text = ((TextWebSocketFrame) frame).text();
                ctx.writeAndFlush(new TextWebSocketFrame(text))
                    .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
            }
            // Ví dụ không cung cấp binary application protocol.
            // Base handler auto-release inbound frame.
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            cause.printStackTrace();
            ctx.close();
        }
    }
}
```

### Kiểm tra đường đi inbound

```text
TCP bytes
  → HttpServerCodec
  → HttpObjectAggregator (cho HTTP Upgrade request)
  → WebSocketServerProtocolHandler
       ├─ HTTP Upgrade/Close
       ├─ Ping: tự Pong đúng payload
       └─ Pong: forward vì dropPongFrames(false)
  → WsHeartbeatHandler
       ├─ matching Pong: cancel timer
       └─ Text/Binary: forward
  → EchoHandler
```

### Kiểm tra đường đi outbound

`ctx.writeAndFlush(new PingWebSocketFrame(...))` từ heartbeat đi qua các outbound handlers theo chiều ngược pipeline, được WebSocket encoder/transport mã hóa và gửi. Không tự viết raw bytes `89 08` vào ByteBuf body khi đã có WebSocket codec.

### Một giới hạn của server demo

Đây là server `ws://` cho localhost/test. Với Internet production, dùng `wss://` với `SslHandler`, authentication/origin policy, limits theo người dùng, quản lý sessions/queues và bảo vệ khỏi Ping floods. Demo echo text không triển khai business message protocol, authorization, broadcast hay persistence.

## 17. Thực hành bằng client: Ping/Pong có thể bị WebSocket library xử lý ngầm

Để kết nối test, có thể dùng một WebSocket client hỗ trợ RFC 6455. Ví dụ trong browser:

```javascript
const ws = new WebSocket("ws://127.0.0.1:8080/ws");

ws.onopen = () => ws.send("hello");
ws.onmessage = event => console.log("message:", event.data);
ws.onclose = event => console.log("closed:", event.code, event.reason);
ws.onerror = error => console.error("websocket error", error);
```

Browser WebSocket API thông thường **không cung cấp phương thức gửi/nhận Ping/Pong control frames trực tiếp cho JavaScript**. WebSocket stack của browser tự xử lý protocol control frames, nên JS không nhìn thấy một sự kiện `onpong`.

Nếu muốn test nội dung challenge byte-for-byte, hãy dùng một client Netty/WebSocket library có API Ping/Pong ở tầng thấp hoặc integration fixture có quyền điều khiển control frames.

### Nếu server không nhận Pong dù browser hoạt động?

Kiểm tra `dropPongFrames(false)` và pipeline order. Một WebSocket library có thể tự trả Pong đúng chuẩn nhưng custom Netty heartbeat handler không nhận vì protocol layer đã drop trước nó. Đừng vội kết luận browser không phản hồi.

## 18. Client Netty cũng có Ping/Pong, nhưng handshake event khác

Với Netty `WebSocketClientProtocolHandler`, client cũng có thể dùng heartbeat challenge. Tuy nhiên:

- Client protocol handler có handshake events kiểu `WebSocketClientProtocolHandler.ClientHandshakeStateEvent.HANDSHAKE_COMPLETE`.
- Để custom handler sau protocol nhận Pong, cần cấu hình `WebSocketClientProtocolConfig.newBuilder().dropPongFrames(false)`.
- Outbound client control frames **phải được mask** đúng RFC; Netty WebSocket encoder xử lý khi cấu hình đúng client role.
- Client không nên gửi Ping trước khi upgrade handshake thành công.
- `wss://` cần SNI, hostname verification và TLS trust policy đúng.

Pseudocode client:

```java
WebSocketClientProtocolConfig wsConfig =
    WebSocketClientProtocolConfig.newBuilder()
        .webSocketUri("wss://example.net/ws")
        .dropPongFrames(false)
        .build();

pipeline.addLast("wsClient",
    new WebSocketClientProtocolHandler(wsConfig));
pipeline.addLast("heartbeat", new ClientHeartbeatHandler());
```

`ClientHeartbeatHandler` là thành phần ứng dụng phải triển khai tương tự server handler nhưng nhận **client handshake event**; không dùng nguyên `WsHeartbeatHandler` ở mục 14 vì nó chờ `WebSocketServerProtocolHandler.HandshakeComplete`.

## 19. Matching Pong: late, unsolicited và duplicate

Có ba loại Pong cần phân biệt:

```text
Ping(101) → Pong(101)       Đúng challenge hiện tại.
Ping(102) → Pong(101)       Pong cũ, không complete challenge 102.
Không gửi Ping → Pong(7)   Unsolicited Pong, không chứng minh challenge.
```

Một Pong có payload ngẫu nhiên hoặc rỗng không phải protocol violation mặc nhiên, vì RFC cho phép unsolicited Pong. Tuy nhiên, **nó không phải bằng chứng** challenge hiện tại đã được trả lời.

### Vì sao chỉ giữ một outstanding Ping?

RFC cho phép nhiều Ping, và peer có thể chỉ trả lời **Ping mới nhất** nếu đang còn nhiều Ping trước chưa trả lời. Nếu client gửi nhiều challenges và đòi Pong cho từng cái, client có thể timeout sai dù peer tuân RFC.

Do đó một Ping outstanding với deadline rõ ràng là mô hình đơn giản, tránh chồng challenges và giảm nguy cơ lệch state. Nếu ứng dụng chủ động gửi Ping khác, hãy định nghĩa lại deadline/matching cho challenge mới, không coi thiếu Pong cũ là lỗi bắt buộc.

### Replay/challenge collision

Nonce 64-bit có xác suất trùng rất thấp nhưng không tuyệt đối; không nên dựa vào nó làm identity toàn hệ thống. Trong production, matching thêm **connection/session generation** ở state local để callback cũ không tác động tới Channel mới sau reconnect.

## 20. Khi nào nên Close frame, khi nào đóng TCP ngay?

WebSocket định nghĩa **Close control frame** và close handshake. Trong trường hợp graceful shutdown khi peer vẫn phản hồi, thông thường nên:

1. Ngừng tạo business messages mới.
2. Gửi `CloseWebSocketFrame` với code/reason phù hợp.
3. Đợi peer Close response trong **bounded deadline**.
4. Đóng TCP/TLS transport và dọn resources.

Nếu peer đã **không trả Pong** trong nhiều giây hoặc local write bị kẹt, tiếp tục chờ close handshake vô hạn là vô nghĩa. Demo dùng `ctx.close()` trực tiếp để tránh zombie session. Có thể dùng `forceCloseTimeoutMillis` của Netty protocol config hoặc chính sách application shutdown tương ứng để không giữ socket mãi.

### Close code không thay business error

`1000 NORMAL_CLOSURE` là kết thúc bình thường; `1001 GOING_AWAY` có thể dùng khi server restart/away. Những code như `1006` là **reserved/not to be sent** trong Close frame, nhưng có thể được WebSocket API báo cho ứng dụng khi transport đóng bất thường.

Không gửi control frame Close với một status code không hợp lệ chỉ để báo “Pong timeout”. Trong metrics, nên ghi lý do nội bộ như `heartbeat_timeout` và cách transport kết thúc, không dựa duy nhất vào WebSocket close code.

## 21. Heartbeat timeout khác TCP keepalive và application ACK

| Cơ chế | Tầng | Phát hiện điều gì? | Không chứng minh điều gì? |
| --- | --- | --- | --- |
| TCP keepalive | OS/TCP | Peer TCP/socket còn trả lời theo transport policy | WebSocket handler/logic nghiệp vụ đang khỏe |
| WebSocket Ping/Pong | WebSocket protocol | WebSocket endpoint xử lý control frame | Business request đã hoàn thành |
| `IdleStateHandler` | Netty event timing | Không có read/write theo quan sát của handler | Peer chắc chắn chết |
| Application `{"type":"PING"}` | Business protocol | Client/server application event loop có thể xử lý message | Network/DB/transaction luôn khỏe |
| Request/response ACK | Business protocol | Đáp ứng contract riêng | Những tác vụ tương lai chắc chắn thành công |

TCP keepalive thường có cấu hình OS với chu kỳ dài và không nhất thiết phù hợp SLA 10–30 giây. WebSocket Ping/Pong có tính portable qua các WebSocket implementations, nhưng không thay TLS, auth hay business health checks.

### Nếu cần chứng minh database/service dependency còn khỏe

Thêm **application heartbeat** được handler nghiệp vụ xử lý:

```json
{"type":"PING","requestId":"r-1234"}
{"type":"PONG","requestId":"r-1234","status":"ready"}
```

Đây là **TextWebSocketFrame chứa JSON theo giao thức do ứng dụng định nghĩa**, không phải RFC Ping/Pong control frame. Business PONG có thể được trả muộn do hàng đợi, authentication hoặc worker, nên semantics phù hợp hơn để đánh giá application readiness.

## 22. WebSocket heartbeat với proxy, load balancer và NAT

Đường đi thực tế:

```text
Mobile/Browser WebSocket
   ↕
NAT / firewall
   ↕
Reverse proxy / load balancer
   ↕
Netty WebSocket backend
```

Các tầng trung gian có thể có **idle timeout** riêng và không nhất thiết gửi TCP FIN/RST tới mọi phía khi cắt kết nối.

### Chọn Ping interval như thế nào?

- Kiểm tra idle timeout của proxy/LB thực tế.
- Chọn Ping interval đủ ngắn hơn hạn mức idle tương ứng, có margin.
- Đặt Pong timeout theo RTT tail và EventLoop/GC pauses.
- Cân nhắc pin/bandwidth của mobile clients.
- Đối với hàng triệu connections, thêm jitter cho lịch Ping để tránh tất cả peers gửi cùng lúc.
- Thử tính năng keepalive của proxy và thống nhất bên nào gửi Ping để tránh chồng heartbeat không cần thiết.

Ví dụ proxy idle timeout 60 giây, Ping interval 30 giây có thể giữ hoạt động tốt trong nhiều môi trường, nhưng **không có bảo đảm chung**: một số proxy chỉ đếm lưu lượng theo hướng, có các giới hạn khác hoặc có policy đóng connection dài hạn độc lập với traffic.

### Thời gian phục hồi

Giảm timeout quá thấp có thể tạo false positives và reconnect storm. Hãy đo và cân bằng giữa **thời gian phát hiện peer không đáp ứng** với **tỷ lệ timeout giả** dưới tải.

## 23. Backpressure: Ping không được tạo bão writes

Một Ping thường chỉ 8 bytes payload, nhưng với 200.000 active connections, một Ping mỗi 30 giây vẫn tạo trung bình khoảng 6.667 Ping/giây, chưa tính HTTP/TCP/TLS overhead và Pong responses.

Cần cân nhắc:

- Không có nhiều Ping outstanding per Channel.
- Giới hạn số connections per user/IP/tenant.
- Theo dõi `Channel.isWritable()`, write queue và `WRITE_BUFFER_WATER_MARK`.
- Nếu outbound bị nghẽn, áp write deadline hoặc đóng connection theo policy; không xếp Ping vô hạn vào queue.
- Không tạo `ScheduledFuture` mới mỗi tick nếu challenge trước còn pending.
- Dọn timers khi Channel inactive để tránh task retention.
- Dùng event loop group và monitoring phù hợp, không chia sẻ một handler stateful giữa nhiều Channels.
- Tránh blocking handler khác: một EventLoop bị nghẽn sẽ ảnh hưởng heartbeat của nhiều Channels chung loop.

### `isWritable()` không phải liveness check

`isWritable()` chỉ phản ánh trạng thái outbound buffer của Netty; nó không chứng minh peer đã nhận Pong. Ngược lại, một Channel tạm không writable không nhất thiết peer chết; nó có thể chỉ bị backpressure bình thường. Policy timeout cần phân biệt nguyên nhân và metrics.

## 24. EventLoop stall, GC pause và false timeout

Heartbeat dựa trên timers trong EventLoop. Nếu EventLoop bị chặn bởi:

- `Thread.sleep` trong handler;
- JDBC/HTTP blocking call;
- JSON parse khổng lồ;
- Crypto/cpu-heavy task không offload;
- GC stop-the-world dài;
- Worker queue contention;

thì cả Ping send, Pong receive và timeout callback có thể bị trì hoãn. Khi đó hệ thống có thể đóng hàng nghìn healthy connections vì không xử lý được Pong đúng hạn.

### Cách giảm false timeout

1. Đo `eventloop.lag` riêng.
2. Offload tác vụ blocking/cpu-heavy đúng bounded executor.
3. Chọn deadline dựa trên RTT p99 và scheduler pause budget.
4. Không đặt timeout ngắn hơn thời gian pause hợp lý của môi trường.
5. Nếu EventLoop lag quá lớn, tăng khả năng quan sát trước khi đổ lỗi “client chết”.
6. Chỉ ứng dụng có yêu cầu đặc biệt mới dùng adaptive deadline; không biến timeout thành vô hạn.

**Sự thật khó tránh:** Nếu EventLoop bị block, chính heartbeat handler cũng không thể chạy đúng hạn. Monitoring phải nhìn cả network lẫn runtime.

## 25. JUnit EmbeddedChannel: mô phỏng thời gian để kiểm thử Ping/Pong

`EmbeddedChannel` chạy handlers trong bộ nhớ. Netty 4.1 cung cấp `freezeTime()`, `advanceTimeBy(duration, unit)` và `runScheduledPendingTasks()` để điều khiển scheduled tasks mà không phải `Thread.sleep(30000)`.

Chúng ta kiểm thử riêng `WsHeartbeatHandler`: trực tiếp phát handshake event thay vì thực hiện HTTP Upgrade thật. Vì không đặt `WebSocketServerProtocolHandler` vào test, Pong test được inject trực tiếp vào heartbeat handler; integration test với pipeline thật sẽ xác minh `dropPongFrames(false)`.

**File:** `WsHeartbeatHandlerTest.java`.

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http.DefaultHttpHeaders;
import io.netty.handler.codec.http.websocketx.PingWebSocketFrame;
import io.netty.handler.codec.http.websocketx.PongWebSocketFrame;
import io.netty.handler.codec.http.websocketx.WebSocketServerProtocolHandler;
import org.junit.jupiter.api.Test;

import java.util.concurrent.TimeUnit;

import static org.junit.jupiter.api.Assertions.*;

class WsHeartbeatHandlerTest {

    private static void handshake(EmbeddedChannel ch) {
        ch.pipeline().fireUserEventTriggered(
            new WebSocketServerProtocolHandler.HandshakeComplete(
                "/ws", new DefaultHttpHeaders(), null));
    }

    @Test
    void matchingPongCancelsDeadline() {
        WsHeartbeatHandler heartbeat = new WsHeartbeatHandler();
        EmbeddedChannel ch = new EmbeddedChannel(heartbeat);
        ch.freezeTime();

        try {
            handshake(ch);
            ch.advanceTimeBy(30, TimeUnit.SECONDS);
            ch.runScheduledPendingTasks();

            PingWebSocketFrame ping = ch.readOutbound();
            assertNotNull(ping);
            assertEquals(8, ping.content().readableBytes());
            assertTrue(heartbeat.isWaitingForPong());

            // Test là owner của outbound Ping sau readOutbound().
            ByteBuf echo = ping.content().copy();
            ping.release();

            // Giả lập peer trả Pong y hệt payload.
            ch.writeInbound(new PongWebSocketFrame(echo));
            assertFalse(heartbeat.isWaitingForPong());
            assertTrue(ch.isActive());

            // Vượt 10 giây của Ping trước; deadline đã bị hủy.
            ch.advanceTimeBy(10, TimeUnit.SECONDS);
            ch.runScheduledPendingTasks();
            assertTrue(ch.isActive());
            assertNull(ch.readOutbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void noPongClosesChannelAfterDeadline() {
        WsHeartbeatHandler heartbeat = new WsHeartbeatHandler();
        EmbeddedChannel ch = new EmbeddedChannel(heartbeat);
        ch.freezeTime();

        try {
            handshake(ch);
            ch.advanceTimeBy(30, TimeUnit.SECONDS);
            ch.runScheduledPendingTasks();

            PingWebSocketFrame ping = ch.readOutbound();
            assertNotNull(ping);
            ping.release();

            assertTrue(ch.isActive());
            ch.advanceTimeBy(10, TimeUnit.SECONDS);
            ch.runScheduledPendingTasks();

            assertFalse(ch.isActive());
            assertFalse(heartbeat.isWaitingForPong());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

### Vì sao test không cần 40 giây?

`advanceTimeBy` dịch chuyển **clock của EmbeddedEventLoop**, còn `runScheduledPendingTasks()` thực thi tasks tới hạn. Vì vậy bài test không đợi theo thời gian thực. `System.nanoTime()` trong code handler vẫn là clock thật để đo elapsed; riêng deadline closure trong test được kích hoạt bởi scheduler ảo.

### Ghi chú bất đồng bộ

`ChannelFuture` outbound của EmbeddedChannel thường hoàn tất ngay trong test; ở TCP thật, write có thể chờ hoặc fail. Vì vậy cần thêm integration test cho write stalls, TCP close, TLS và large outbound buffers. `EmbeddedChannel` không giả lập socket kernel hoặc proxy.

## 26. Test Pong sai nonce, unsolicited Pong và cleanup

Mở rộng cùng class test; kiểm tra Pong không tương quan **không** hủy timeout.

```java
@Test
void wrongPongDoesNotProveLiveness() {
    WsHeartbeatHandler heartbeat = new WsHeartbeatHandler();
    EmbeddedChannel ch = new EmbeddedChannel(heartbeat);
    ch.freezeTime();

    try {
        // Unsolicited Pong trước handshake không được kích hoạt timer.
        ByteBuf unsolicited = ch.alloc().buffer(8).writeLong(123);
        ch.writeInbound(new PongWebSocketFrame(unsolicited));
        assertNull(ch.readInbound());

        handshake(ch);
        ch.advanceTimeBy(30, TimeUnit.SECONDS);
        ch.runScheduledPendingTasks();

        PingWebSocketFrame ping = ch.readOutbound();
        assertNotNull(ping);
        long token = ping.content().getLong(
            ping.content().readerIndex());
        ping.release();

        // Bảo đảm khác token đã gửi.
        ByteBuf wrong = ch.alloc().buffer(8).writeLong(token ^ 1L);
        ch.writeInbound(new PongWebSocketFrame(wrong));

        assertTrue(heartbeat.isWaitingForPong());

        ch.advanceTimeBy(10, TimeUnit.SECONDS);
        ch.runScheduledPendingTasks();
        assertFalse(ch.isActive());
    } finally {
        ch.finishAndReleaseAll();
    }
}

@Test
void noPingBeforeHandshakeAndNoTimerAfterClose() {
    WsHeartbeatHandler heartbeat = new WsHeartbeatHandler();
    EmbeddedChannel ch = new EmbeddedChannel(heartbeat);
    ch.freezeTime();

    try {
        ch.advanceTimeBy(60, TimeUnit.SECONDS);
        ch.runScheduledPendingTasks();
        assertNull(ch.readOutbound()); // Chưa WebSocket handshake.

        handshake(ch);
        ch.close(); // Hủy periodic task và outstanding state.

        ch.advanceTimeBy(120, TimeUnit.SECONDS);
        ch.runScheduledPendingTasks();
        assertNull(ch.readOutbound());
        assertFalse(heartbeat.isWaitingForPong());
    } finally {
        ch.finishAndReleaseAll();
    }
}
```

**Quan trọng:** Kết quả `finishAndReleaseAll()` phải được gọi trong `finally` để release mọi Ping/Pong/ByteBuf còn nằm trong EmbeddedChannel queues. Các test này không chứng minh server protocol handler đã forward Pong — việc đó cần test pipeline thật với `dropPongFrames(false)`.

## 27. Kiểm thử HTTP Upgrade, masking và control frames thực

Một integration test nên mở TCP/WebSocket connection qua Netty client hoặc WebSocket library thật, thay vì chỉ inject object `PongWebSocketFrame`:

| Kịch bản | Thiết lập | Kết quả mong muốn |
| --- | --- | --- |
| HTTP Upgrade thành công | GET /ws + Upgrade | Bắt đầu heartbeat **sau** 101 |
| Không Upgrade | HTTP request thường | Không gửi WebSocket Ping trên HTTP |
| Client tự trả Pong | Client RFC 6455 chuẩn | Server nhận đúng Pong khi `dropPongFrames(false)` |
| Ping từ client | Client gửi Ping 8 bytes | Netty tự gửi Pong mang payload giống hệt |
| Pong unsolicited | Client gửi Pong không có Ping | Không hoàn tất outstanding challenge |
| Pong sai payload | Đổi một byte | Không hủy deadline |
| Pong trễ | Delay quá deadline | Connection timeout theo policy |
| Không phản hồi Ping | Drop Pong | Channel đóng sau timeout |
| Text traffic liên tục | Không dừng outbound writes | Periodic challenge vẫn hoạt động |
| Fragmented text + Ping xen giữa | Data message bị chia | Pong được xử lý ngay |
| Client Ping bị mask | Client → server | RFC masking hợp lệ |
| Server Ping không mask | Server → client | Client decode bình thường |
| Control frame 126 bytes | Malformed frame | Protocol decoder reject |
| Control frame FIN=0 | Fragmented control | Protocol decoder reject |
| Channel đóng giữa timeout | TCP close trước deadline | Cancel tasks, không leak |
| WebSocket Close handshake | Peer gửi Close | Không tạo thêm Ping |
| TLS `wss://` | ALPN/TLS policy, auth | Không dùng heartbeat để thay verify |
| Proxy idle timeout | LB đóng idle connection | Heartbeat/cleanup/reconnect đúng |
| EventLoop stall | Chặn thử có kiểm soát trong load test | Quan sát lag/false positive |
| Ping flood | Client gửi Ping dồn | Bounded resources/rate policy |
| 10.000 connections idle | Load test | Không tạo spike CPU/memory bất thường |

Khi kiểm thử masking, không bật các tùy chọn `allowMaskMismatch` hoặc bỏ strict validation chỉ để làm test “đi qua”; production cần tuân thủ RFC 6455.

## 28. Liveness check và application timeout không thay nhau

Một WebSocket server có thể có heartbeat thành công nhưng business request đang chờ:

```text
t=0  Client gửi SUBSCRIBE /prices
t=1  Server parse, backend stream không ready
t=2  Server gửi Ping → client trả Pong
t=12 Client vẫn chưa có dữ liệu giá
t=32 Ping/Pong tiếp tục thành công
```

Heartbeat chỉ chứng minh WebSocket stack vẫn có thể phản hồi. Nó **không** giải quyết:

- Request acknowledgement;
- Backpressure nghiệp vụ;
- Deadlines của một command;
- Authorization/session refresh;
- Exactly-once delivery;
- Business data consistency;
- Commit/persistence;
- Re-subscription/replay sau reconnect.

Mỗi business request cần correlation ID, promise/deadline và retry/idempotency policy riêng. Sau reconnect, application cần resume/reconcile subscriptions và dữ liệu theo protocol; một Pong mới không làm “sống lại” requests trên Channel cũ.

## 29. Reconnect sau heartbeat timeout

Khi server hoặc client đóng một WebSocket do liveness timeout, reconnect là **quy trình mới**:

1. Ngừng gửi trên Channel cũ và fail pending tasks.
2. Dọn request promises, retained ByteBuf, timeout tasks, per-session state.
3. Đóng socket/TLS và remove connection khỏi registry.
4. Lập lại kết nối mới theo exponential backoff có jitter.
5. Re-authenticate/session negotiation; không giả định context cũ còn hợp lệ.
6. Replay/resubscribe theo idempotency và last-processed sequence nếu protocol hỗ trợ.
7. Gắn một connection generation mới; bỏ callbacks/ACK từ session cũ.
8. Giám sát reconnect rate để tránh retry storm.

### Đừng reconnect trong vòng lặp tight

```java
// SAI trên EventLoop:
while (!connected) {
    bootstrap.connect(remote).sync();
}
```

Dùng scheduled reconnect với giới hạn attempts/deadline, không block EventLoop. Mất mạng của một nhóm mobile users có thể khiến hàng nghìn clients reconnect cùng lúc; jitter bảo vệ hệ thống khỏi thundering herd.

## 30. Security: Ping/Pong vẫn cần TLS, authentication và quota

Ping/Pong không có cơ chế xác thực riêng ngoài transport/session hiện có. Trong môi trường không tin cậy:

- Dùng `wss://` và xác thực certificate/hostname ở client;
- Kiểm tra authentication/origin/cookie/session đúng handshake policy;
- Giới hạn active sessions per principal/IP;
- Validate WebSocket control frame payload length ≤125 và masking đúng role;
- Không cho peer gửi lượng Ping lớn không kiểm soát khiến server tạo Pong liên tục;
- Không đưa thông tin nhạy cảm vào Ping payload; dùng nonce nhỏ thay vì token;
- Rate limit logs của Pong sai/unsolicited để tránh log flooding;
- Nếu application heartbeat chứa dữ liệu auth, xác minh trong business handler;
- Không dùng Pong payload làm authorization proof;
- Dọn state của các session bị revoke/expired, không để kết nối có Pong khỏe vượt qua policy auth.

### Browser keepalive có hạn chế

Browser WebSocket API không cho JavaScript kiểm soát native Ping/Pong; ứng dụng web cần app-level heartbeat qua text/binary messages nếu muốn bản thân JS xác minh response deadline. Server vẫn có thể gửi native Ping và trông cậy browser WebSocket stack xử lý Pong theo RFC.

## 31. Metrics và cảnh báo

| Metric | Ý nghĩa | Dấu hiệu cần điều tra |
| --- | --- | --- |
| `ws.connection.active` | Số Channel WebSocket active | Tăng bất thường, cleanup thiếu |
| `ws.handshake.duration` | Thời gian Upgrade | Tăng do auth/proxy/tải |
| `ws.ping.sent` | Ping frames gửi đi | Không tương ứng schedule/active |
| `ws.pong.matched` | Matching Pong | Tỷ lệ giảm |
| `ws.pong.unexpected` | Pong sai/trễ/unsolicited | Protocol bug, late callbacks, abuse |
| `ws.heartbeat.timeout` | Quá deadline chưa có Pong | Network, EventLoop lag, backpressure |
| `ws.heartbeat.rtt` | Elapsed từ Ping enqueue đến Pong | p99 tăng cao |
| `ws.channel.write_failure` | Outbound frame write lỗi | Slow client/network/close |
| `ws.channel.inactive` | Kết nối đóng | Theo reason/close path |
| `ws.eventloop.lag` | Độ trễ scheduler | Phân biệt false timeout |
| `ws.reconnect.attempt` | Reconnect mỗi phiên | Storm sau deploy/outage |
| `ws.outbound.pending_bytes` | Queue bytes | Backpressure |
| `ws.app.request.timeout` | Timeout nghiệp vụ | Có thể xảy ra dù Pong khỏe |

### Tránh high cardinality

Không gắn raw nonce, user ID, IP, Channel ID làm metric labels có cardinality vô hạn. Chỉ đưa IDs đã kiểm soát vào traces/logs, có redaction và sampling. Chỉ số RTT nên tách theo datacenter/network class nếu có đủ dữ liệu, không đo chỉ bằng trung bình tổng.

## 32. Troubleshooting theo triệu chứng

**Triệu chứng: browser nhận message bình thường nhưng server liên tục đóng sau 10 giây chờ Pong.** Kiểm tra `dropPongFrames(false)`, vị trí heartbeat sau protocol handler, và sự kiện handshake đã tới custom handler.

**Triệu chứng: server gửi Ping trước HTTP 101, client báo handshake lỗi.** Bạn đã khởi động timer ở `channelActive` thay vì `HandshakeComplete`.

**Triệu chứng: heartbeat thành công nhưng subscription không nhận dữ liệu.** WebSocket protocol vẫn alive, nhưng business dependency hoặc subscription processor có thể lỗi; cần application-level status/timeout riêng.

**Triệu chứng: timeout hàng loạt khi CPU/GC tăng.** Kiểm tra EventLoop lag, blocking handlers và timer deadline quá ngắn trước khi kết luận network chết.

**Triệu chứng: Pong đôi khi không được match.** Kiểm tra payload nonce, ByteBuf readerIndex, duplicate/late Pong, handler order và việc có hai heartbeat implementations cùng gửi Ping hay không.

**Triệu chứng: nhiều ScheduledFuture tồn tại sau disconnect.** Kiểm tra `channelInactive`/`handlerRemoved`, hủy periodic và outstanding deadline, và không giữ Channel trong registry sau close.

**Triệu chứng: server tạo ra Pong liên tục khi client flood Ping.** Áp per-connection/global rate limits, strict decoder config, authentication và abuse monitoring.

**Triệu chứng: client reconnect rồi thấy response của phiên cũ.** Đặt generation/session ID rõ, fail pending của old Channel, không chấp nhận callback/ACK của session cũ cho request mới.

## 33. Các sai lầm thường gặp

| Sai lầm | Vì sao sai? | Cách sửa |
| --- | --- | --- |
| `Channel.isActive() == true` nghĩa peer khỏe | Kernel có thể chưa phát hiện peer mất | Matching Pong theo deadline |
| TCP write future success = peer đã nhận Ping | Chỉ local write semantics | Đợi matching Pong |
| Khởi động Ping trong `channelActive` | TCP chưa nâng cấp HTTP | Đợi WebSocket handshake complete |
| Bỏ `dropPongFrames(false)` | Protocol handler có thể nuốt Pong | Forward Pong tới custom handler |
| Tự trả Pong khi protocol handler đã làm | Dễ trùng control responses | Để đúng một tầng xử lý |
| Gửi Ping liên tục dù đang chờ | Nhiều outstanding challenge/race | Chỉ một challenge |
| Nhận bất kỳ Pong là success | Unsolicited/late Pong có thể nhầm | Match payload nonce |
| Chỉ dùng WRITER_IDLE để chứng minh liveness | Có outbound liên tục thì không Ping | Periodic challenge nếu cần |
| Chỉ dùng READER_IDLE để kiểm tra Pong | Text traffic che Pong missing | Deadline per challenge |
| Gửi payload Ping >125 bytes | Vi phạm RFC 6455 | Giới hạn control payload |
| Fragment Ping/Pong | Vi phạm control-frame FIN rule | Một frame FIN=1 |
| Dùng String để match binary nonce | Encoding làm đổi bytes | `ByteBuf.getLong`/byte comparison |
| Gửi Ping client không mask | Sai RFC role | Dùng Netty client encoder đúng |
| Mask server frames | Sai RFC role | Server không mask |
| Coi masking như encryption | Không bảo mật payload | TLS `wss://` |
| Release outbound Ping ByteBuf ngay sau write | Double release/use-after-release | Chuyển ownership cho Netty |
| Giữ inbound Pong ByteBuf sau callback | Dangling reference | Copy/retain và cleanup |
| `SimpleChannelInboundHandler<WebSocketFrame>` nuốt data | Matched frame auto-release | Forward với retain hoặc dùng adapter |
| Timeout task không cancel sau Pong | Đóng nhầm healthy Channel | Cancel deadline |
| Quên cancel periodic task sau close | Leak/retry trên Channel chết | Cleanup ở inactive/removed |
| Pong timeout được xem là chắc chắn peer chết | Network/runtime có false positives | Metrics/RTT/lag-aware policy |
| Heartbeat khỏe = business khỏe | Chỉ control frame phản hồi | App-level health và request SLA |
| Gọi `Thread.sleep` trong EventLoop | Chặn cả nhóm Channels | Scheduled tasks |
| Tái sử dụng stateful handler giữa Channels | Lẫn nonce/timer | Mỗi Channel một instance |
| Không giới hạn Ping rate từ peer | Amplification/CPU overhead | Rate limits/abuse policy |
| Không có retry jitter | Reconnect storm | Exponential backoff + jitter |
| Chỉ test bằng `Thread.sleep(30000)` | CI chậm/flaky | `EmbeddedChannel.advanceTimeBy` |
| Coi EmbeddedChannel là test proxy/TLS | Không có network thực | Integration tests |

## 34. Bài tập thực hành

### Bài A — Vẽ state machine

Vẽ trạng thái `NOT_UPGRADED`, `READY`, `WAITING_PONG`, `CLOSING` và `CLOSED`. Chỉ rõ events handshake success, interval tick, matching Pong, unexpected Pong, timeout, Channel inactive.

### Bài B — Giải thích Ping/Pong wire

Cho một Ping server → client với nonce 8 bytes. Viết hai header bytes; so sánh frame tương tự client → server có MASK=1 và 4-byte masking key. Giải thích vì sao masking không thay TLS.

### Bài C — Kiểm thử dropPongFrames

Bật/tắt `dropPongFrames(false)` trong pipeline đầy đủ của `WsHeartbeatServer`. Khi dùng client chuẩn, quan sát handler có nhận Pong không và đo tỷ lệ false timeout.

### Bài D — Một outstanding challenge

Giả lập interval 5 giây, timeout 20 giây. Chạy ba ticks liên tiếp khi chưa có Pong; kiểm tra chỉ có một Ping outbound. Giải thích vì sao chồng Ping có thể gây sai khi peer chỉ phản hồi Ping mới nhất.

### Bài E — Nonce và late Pong

Gửi Ping A, nhận matching Pong A, sau đó gửi Ping B. Gửi lại Pong A trước Pong B. Chứng minh timeout B chỉ hủy khi nhận đúng B.

### Bài F — EventLoop stall

Chạy load test có giới hạn, làm một handler chậm EventLoop; đo heartbeat RTT và lag. Sửa blocking code bằng bounded worker executor và so sánh false timeout.

### Bài G — Keepalive qua proxy

Giả lập proxy idle timeout 45 giây; thử Ping interval 60, 30 và 15 giây. Phân tích overhead, khả năng giữ mapping và chọn margin phù hợp.

### Bài H — Application heartbeat

Thiết kế JSON message `APP_PING(requestId)`/`APP_PONG(requestId,ready)` và business deadline. So sánh phát hiện “client còn xử lý event loop JS” với native WebSocket Ping/Pong.

### Bài I — Graceful close

Khi service deploy: ngừng business messages mới, gửi Close 1001, chờ bounded close handshake, force-close nếu peer im lặng và dọn periodic/timeout tasks. Phân biệt đóng graceful với heartbeat timeout.

### Bài J — Reconnect/backoff

Mô phỏng 5.000 clients đồng thời timeout. Thiết kế exponential backoff+jitter, max concurrent reconnect và session generation để tránh stale callbacks và traffic spike.

### Bài K — ByteBuf ownership

Với pipeline gồm protocol handler, heartbeat adapter và text handler, xác định ai giữ/release inbound Pong, outbound Ping, inbound Text và outbound Text. Chứng minh không có double release bằng `EmbeddedChannel.finishAndReleaseAll()` và leak detector khi integration.

### Câu hỏi tự đánh giá

1. Opcode Ping và Pong trong WebSocket là bao nhiêu?
2. Control frames có được fragmented không?
3. Payload Ping/Pong tối đa bao nhiêu byte?
4. Ping và Pong có thể xen vào giữa fragmented text message không?
5. Pong trả lời Ping phải giữ nguyên dữ liệu nào?
6. Unsolicited Pong có hợp lệ không?
7. Có bắt buộc trả Pong cho unsolicited Pong không?
8. Tại sao `Channel.isActive()` chưa đủ để xác nhận liveness?
9. Vì sao không gửi Ping ở `channelActive` trước HTTP Upgrade?
10. Cách biết handshake WebSocket server hoàn tất trong Netty?
11. `WebSocketServerProtocolHandler` có tự trả Pong khi nhận Ping không?
12. `dropPongFrames(false)` có tác dụng gì?
13. Vì sao chỉ giữ một outstanding Ping trong demo?
14. Làm thế nào phân biệt matching Pong với late Pong?
15. `IdleStateHandler` có tự gửi WebSocket Ping không?
16. `WRITER_IDLE` có xảy ra khi server gửi text mỗi giây không?
17. `READER_IDLE` có chứng minh Ping chưa có Pong không?
18. Heartbeat interval và Pong timeout khác nhau ra sao?
19. `ChannelFuture` Ping write success có nghĩa peer đã đọc chưa?
20. Khi Pong timeout, code phải cleanup những gì?
21. Vì sao không giữ `PongWebSocketFrame.content()` sang worker không retain?
22. Browser JavaScript có API native WebSocket Ping không?
23. TCP keepalive khác WebSocket heartbeat thế nào?
24. WebSocket Pong có chứng minh database sẵn sàng không?
25. Vì sao TLS vẫn cần thiết dù Ping/Pong có nonce?
26. Client → server có bắt buộc mask WebSocket Ping không?
27. Những metric nào giúp phân biệt network mất với EventLoop lag?
28. Vì sao `advanceTimeBy` làm test timeout nhanh hơn sleep?
29. Khi reconnect, old pending requests có tự chạy trên Channel mới không?
30. Vì sao một heartbeat handler không được `@Sharable` nếu giữ per-Channel state?

## 35. Ghi nhớ

**Ping/Pong của WebSocket là protocol-level liveness check, không phải application ACK.** Theo RFC 6455, Ping opcode 0x9, Pong opcode 0xA, control frames FIN=1, payload ≤125 bytes, và Pong phản hồi phải chứa đúng payload của Ping. Unsolicited Pong là hợp lệ nên không được coi mọi Pong là ACK cho challenge đang chờ.

Trong Netty 4.1, `WebSocketServerProtocolHandler` tự xử lý Ping; để custom handler **sau** nó nhìn thấy Pong, cấu hình `dropPongFrames(false)`. Bắt đầu heartbeat sau `HandshakeComplete`, chỉ có **một Ping outstanding**, đối chiếu nonce và đặt timeout rõ. Khi timeout/Channel inactive, dừng scheduler, fail work liên quan, release ByteBuf và đóng Channel theo policy mà không block EventLoop.

`IdleStateHandler` phát sự kiện idle nhưng không thay Ping/Pong matching. Một connection có Pong đúng vẫn có thể có nghiệp vụ hỏng, vì vậy request deadlines và application health cần được thiết kế riêng. Kiểm thử state machine bằng `EmbeddedChannel` với thời gian giả lập, sau đó kiểm thử thật qua WebSocket client, TLS, proxy, load balancer, NAT và fault injection.

## 36. Tài liệu tham khảo

- RFC 6455 — The WebSocket Protocol, Section 5.5 Control Frames và 5.5.2–5.5.3 Ping/Pong: https://www.rfc-editor.org/rfc/rfc6455.html
- Netty 4.1 `WebSocketServerProtocolHandler`: https://netty.io/4.1/api/io/netty/handler/codec/http/websocketx/WebSocketServerProtocolHandler.html
- Netty 4.1 `WebSocketServerProtocolConfig`: https://netty.io/4.1/api/io/netty/handler/codec/http/websocketx/WebSocketServerProtocolConfig.html
- Netty 4.1 `WebSocketClientProtocolConfig`: https://netty.io/4.1/api/io/netty/handler/codec/http/websocketx/WebSocketClientProtocolConfig.html
- Netty 4.1 `PingWebSocketFrame`: https://netty.io/4.1/api/io/netty/handler/codec/http/websocketx/PingWebSocketFrame.html
- Netty 4.1 `PongWebSocketFrame`: https://netty.io/4.1/api/io/netty/handler/codec/http/websocketx/PongWebSocketFrame.html
- Netty 4.1 `IdleStateHandler`: https://netty.io/4.1/api/io/netty/handler/timeout/IdleStateHandler.html
- Netty 4.1 `EmbeddedChannel` (freezeTime/advanceTimeBy): https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html
- Netty 4.1 nguồn `WebSocketProtocolHandler` (cơ chế Ping/Pong): https://netty.io/4.1/xref/io/netty/handler/codec/http/websocketx/WebSocketProtocolHandler.html

Ví dụ sử dụng họ API **Netty 4.1.x**. Khi đưa vào production, cần khóa phiên bản phụ thuộc, xác minh control-frame behavior và cấu hình TLS/authentication, đặt hạn mức tài nguyên, theo dõi EventLoop lag và chạy integration tests dưới điều kiện network thực tế. Bài là nội dung đào tạo, chưa thay thế QA chuyên môn riêng của STEP 6 hoặc quy trình kiểm định security.

