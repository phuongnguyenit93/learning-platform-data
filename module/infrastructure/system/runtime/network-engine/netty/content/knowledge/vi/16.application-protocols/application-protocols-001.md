# Xác định ranh giới thông điệp và trạng thái phiên giao thức

Netty xây dựng client/server trên các sự kiện I/O bất đồng bộ. Tuy nhiên, một lần socket đọc được dữ liệu **không đồng nghĩa** ứng dụng đã nhận đủ một thông điệp. Với TCP, luồng byte có thứ tự nhưng không giữ ranh giới giữa các lần `write()` của bên gửi: một thông điệp có thể đến thành nhiều mảnh, còn nhiều thông điệp có thể được gộp trong cùng một lần đọc.

Bên cạnh việc xác định **ranh giới thông điệp** (framing), server còn phải biết connection đang ở **trạng thái giao thức** nào: mới kết nối, đang thương lượng phiên bản, chờ xác thực, đã hoạt động hay đang đóng. Nếu nhận một lệnh dữ liệu trước khi handshake hoàn tất, hoặc xử lý một response không khớp request đang chờ, server có thể vi phạm hợp đồng protocol dù codec vẫn giải mã byte thành công.

Bài thuộc chương **Giao thức ứng dụng** của module `RUNTIME_NETWORK_ENGINE_NETTY`. Module tập trung xây dựng client/server mạng bất đồng bộ với Netty, hiểu EventLoop, Channel, pipeline handler, codec và TCP/UDP; đồng thời quản lý ByteBuf, reference counting, backpressure, TLS và kiểm thử EmbeddedChannel. Bài này kết nối các kiến thức đó thành hai phần của một giao thức ứng dụng: **framing để biết một message kết thúc ở đâu** và **state machine để biết message đó có hợp lệ ở thời điểm hiện tại hay không**.

## 1. TCP là byte stream, không phải message transport

TCP bảo đảm byte được truyền theo thứ tự trong một kết nối, nhưng không bảo toàn ranh giới giữa các lần ghi của ứng dụng. Giả sử client gọi ba lần:

~~~java
channel.writeAndFlush("HELLO\n");
channel.writeAndFlush("PING\n");
channel.writeAndFlush("BYE\n");
~~~

Server có thể nhận dữ liệu theo nhiều cách hợp lệ:

~~~text
Ứng dụng client gọi write:
  write #1: "HELLO\n"
  write #2: "PING\n"
  write #3: "BYE\n"

Các lần đọc phía server có thể là:

Trường hợp A:   "HEL" | "LO\nPI" | "NG\nBY" | "E\n"
Trường hợp B:   "HELLO\nPING\nBYE\n"
Trường hợp C:   "HELLO\n" | "PING\nBYE\n"
Trường hợp D:   "H" | "E" | "L" | "L" | "O" | "\n" | ...

Tất cả đều có thể biểu diễn cùng một byte stream TCP.
~~~

Vì vậy, không viết handler theo giả định:

~~~java
// Sai: một channelRead tương ứng một application message.
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    ByteBuf buf = (ByteBuf) msg;
    processOneRequest(buf);
}
~~~

`channelRead()` chỉ cho biết pipeline nhận được một message inbound từ transport/handler trước đó. Nếu chưa có frame decoder, message đó thường chỉ là một đoạn byte hiện có, không phải toàn bộ request theo protocol.

**Framing** là quy tắc để xác định điểm bắt đầu và kết thúc của từng thông điệp. Khi frame decoder phát ra một frame hoàn chỉnh, parser phía sau mới có thể diễn giải header, loại message, request ID và payload.

### TCP và UDP khác nhau ở ranh giới nào?

| Thuộc tính | TCP | UDP |
| --- | --- | --- |
| Mô hình transport | Byte stream có thứ tự | Datagram/message có ranh giới |
| Ranh giới ghi của ứng dụng | Không được bảo toàn | Mỗi datagram giữ ranh giới khi nhận đủ datagram |
| Đảm bảo giao hàng | Reliable theo kết nối, có retransmission | Không bảo đảm giao hàng |
| Thứ tự | Byte stream được giao theo thứ tự | Datagram có thể mất hoặc đến sai thứ tự |
| Framing ứng dụng | Bắt buộc định nghĩa trên stream | Có thể dùng một datagram cho một message hoặc định nghĩa format riêng |
| Kích thước | Stream không có giới hạn message cố định | Datagram có giới hạn kích thước; fragmentation ở IP có thể gây rủi ro |
| Netty inbound thường gặp | `ByteBuf` qua `SocketChannel` | `DatagramPacket` qua `DatagramChannel` |

Với UDP, transport giữ ranh giới datagram, nhưng ứng dụng vẫn cần xác định format bên trong: version, type, sequence number, payload length, checksum/authentication tag và giới hạn payload. Datagram quá lớn có thể bị phân mảnh ở IP hoặc bị cắt nếu buffer nhận không đủ; không nên dựa vào fragmentation để gửi message lớn.

## 2. Các chiến lược xác định ranh giới thông điệp

Có bốn chiến lược phổ biến. Không có chiến lược nào phù hợp cho mọi protocol; hãy chọn theo định dạng dữ liệu, khả năng tương thích và giới hạn bảo mật.

### 2.1. Fixed-length framing

Mọi frame có độ dài cố định, ví dụ 16 byte header + 32 byte body:

~~~text
Frame 1: [ 48 bytes ]
Frame 2: [ 48 bytes ]
Frame 3: [ 48 bytes ]
...
~~~

Ưu điểm:

- Decoder đơn giản, dễ xác định frame tiếp theo.
- Không cần delimiter hoặc trường length trong từng message.
- Có thể phù hợp với giao thức thiết bị nhúng hoặc record có cấu trúc cố định.

Nhược điểm:

- Không linh hoạt với payload có độ dài khác nhau.
- Có thể lãng phí băng thông nếu phải padding.
- Khi protocol cần mở rộng, phải định nghĩa rõ version và vùng reserved.

Netty cung cấp `FixedLengthFrameDecoder`:

~~~java
pipeline.addLast("fixedFrame",
        new FixedLengthFrameDecoder(48));
~~~

Handler phía sau nhận mỗi frame 48 byte. Vẫn cần parser xác thực field, version và loại message; decoder chỉ xác định kích thước.

### 2.2. Delimiter-based framing

Message kết thúc bằng ký tự phân cách như newline, CRLF hoặc byte đặc biệt:

~~~text
PING\n
ECHO hello\n
QUIT\n
~~~

Netty có `LineBasedFrameDecoder` cho giao thức dòng và `DelimiterBasedFrameDecoder` cho delimiter tùy chọn.

~~~java
pipeline.addLast("lineFrame",
        new LineBasedFrameDecoder(
                1024,   // giới hạn frame
                true,   // bỏ delimiter khỏi frame trả ra
                true)); // báo lỗi ngay khi vượt giới hạn
~~~

Ưu điểm là dễ đọc, dễ debug và phù hợp CLI/text protocol. Nhược điểm là delimiter có thể xuất hiện trong payload. Khi đó protocol phải quy định escaping, quoting, length hoặc một quy tắc phân tích khác. Cần thống nhất `\n` và `\r\n`, charset, giới hạn dòng và hành vi với dòng cuối không có delimiter.

**Không** dùng `readLine()` hoặc tìm newline trong từng lần `channelRead` thủ công mà không có cơ chế tích lũy byte qua nhiều lần đọc.

### 2.3. Length-prefixed framing

Header chứa độ dài payload hoặc toàn frame:

~~~text
+--------------------+----------------------------+
| Length: 4 bytes    | Payload: N bytes           |
+--------------------+----------------------------+
        0..3                     4..(4+N-1)

Ví dụ:
00 00 00 04 50 49 4E 47
| length=4 |  "PING"     |
~~~

Ưu điểm:

- Payload có thể chứa mọi byte, kể cả newline hoặc byte delimiter.
- Phù hợp với binary protocol và message có kích thước thay đổi.
- Decoder biết cần chờ thêm bao nhiêu byte trước khi phát frame.

Nhược điểm:

- Phải xác định byte order, độ rộng trường length và ý nghĩa length.
- Length không hợp lệ có thể khiến server tích lũy hoặc cấp phát quá nhiều memory.
- Header phải đủ byte trước khi đọc length.

Netty cung cấp `LengthFieldBasedFrameDecoder` và `LengthFieldPrepender`. Khi dùng decoder, phải đặt max frame length phù hợp với protocol và kiểm tra lại độ dài payload ở tầng message decoder.

### 2.4. Self-describing hoặc cấu trúc nhiều tầng

Một message có thể chứa version, type, flags, request ID, length và payload:

~~~text
+--------+---------+------+-----------+---------------+---------+
| Magic  | Version | Type | RequestId | PayloadLength | Payload|
+--------+---------+------+-----------+---------------+---------+
  2 byte   1 byte   1 byte   4 bytes      4 bytes        N bytes
~~~

Framing vẫn cần một quy tắc đủ tin cậy để xác định tổng chiều dài. Sau đó parser mới xác thực magic/version/type và diễn giải nội dung. Không nhầm “có header tự mô tả” với “không cần framing”: nếu message chứa payload biến độ dài thì decoder vẫn cần biết khi nào toàn bộ payload đã đến.

### Chọn chiến lược nào?

| Protocol | Chiến lược thường phù hợp | Điểm cần kiểm soát |
| --- | --- | --- |
| Telnet/CLI đơn giản | Delimiter/newline | Charset, escaping, max line |
| Message sensor kích thước cố định | Fixed length | Version, padding, reserved bytes |
| Binary request/response | Length prefix | Byte order, max length, overflow |
| Datagram UDP | Một datagram một message hoặc format nội bộ | MTU, sequence, loss, authentication |
| Protocol có payload lồng nhau | Outer length prefix + parser nội bộ | Giới hạn từng tầng, nesting depth |
| File/stream transfer lớn | Chunked framing hoặc streaming protocol | Backpressure, quota, checksum, resume |

## 3. Công thức của LengthFieldBasedFrameDecoder

`LengthFieldBasedFrameDecoder` tính frame length từ giá trị trong length field. Công thức khái niệm:

\[
frameLength = lengthFieldValue + lengthAdjustment + lengthFieldEndOffset
\]

Trong đó:

- `lengthFieldOffset`: vị trí bắt đầu trường length tính từ đầu frame.
- `lengthFieldLength`: số byte của trường length.
- `lengthFieldEndOffset` = `lengthFieldOffset + lengthFieldLength`.
- `lengthAdjustment`: số byte điều chỉnh thêm/bớt khi giá trị length không mô tả phần còn lại theo cách mặc định.
- `initialBytesToStrip`: số byte đầu frame bỏ đi trước khi phát frame cho handler sau.
- `maxFrameLength`: giới hạn tổng chiều dài frame decoder chấp nhận.

Ví dụ protocol có header:

~~~text
offset 0..1 : magic        (2 bytes)
offset 2    : version      (1 byte)
offset 3    : type         (1 byte)
offset 4..7 : requestId    (4 bytes)
offset 8..11: payloadSize  (4 bytes, big-endian)
offset 12.. : payload      (N bytes)
~~~

Giá trị length chỉ biểu diễn số byte payload. Vì trường length kết thúc tại offset 12:

- `lengthFieldOffset = 8`
- `lengthFieldLength = 4`
- `lengthAdjustment = 0`
- `lengthFieldEndOffset = 12`
- `initialBytesToStrip = 0` nếu parser phía sau cần cả header.
- `maxFrameLength = 12 + MAX_PAYLOAD_BYTES`.

~~~java
private static final int HEADER_BYTES = 12;
private static final int MAX_PAYLOAD_BYTES = 64 * 1024;

pipeline.addLast("frameDecoder",
        new LengthFieldBasedFrameDecoder(
                HEADER_BYTES + MAX_PAYLOAD_BYTES,
                8,  // payload length bắt đầu ở byte 8
                4,  // trường length rộng 4 byte
                0,  // length chỉ tính payload
                0,  // giữ lại header cho message decoder
                true)); // fail fast khi frame quá dài
~~~

Nếu đặt `initialBytesToStrip = 12`, parser sau sẽ chỉ nhận payload; cách đó phù hợp khi handler không cần magic/version/type/request ID. Nếu parser cần xác thực các trường header, hãy giữ header lại.

**Điểm an toàn:** decoder phải giới hạn frame trước khi ứng dụng cấp phát buffer theo length từ client. Trường length cần được diễn giải unsigned/signed theo đúng protocol; không ép giá trị lớn vào `int` trước khi kiểm tra giới hạn. Tránh integer overflow khi tính `header + payloadLength`.

## 4. Pipeline framing và message decoding

Một pipeline binary protocol thường tách nhiệm vụ thành hai tầng:

~~~text
Inbound TCP bytes
       |
       v
[LengthFieldBasedFrameDecoder]
       |
       | ByteBuf chứa đúng một frame hoàn chỉnh
       v
[ProtocolMessageDecoder]
       |
       | Message DTO: type, requestId, payload
       v
[SessionStateHandler]
       |
       | kiểm tra message có hợp lệ trong state hiện tại
       v
[BusinessHandler / Application Service]

Outbound:
Session / Business
       |
       v
[ProtocolMessageEncoder]
       |
       v
ByteBuf frame
       |
       v
TCP transport
~~~

- **Frame decoder** giải quyết việc chờ byte, chia/gộp TCP stream và giới hạn kích thước.
- **Message decoder** kiểm tra magic, version, type, length và chuyển frame thành DTO.
- **Session handler** xác định message có được phép xuất hiện ở state hiện tại không.
- **Business handler** xử lý nghiệp vụ sau khi protocol/session hợp lệ.
- **Message encoder** tạo header/length và serialize response.

Tách hai tầng giúp test framing độc lập với state machine. Nếu message decoder tự giữ một buffer qua callback hoặc parser phía sau, cần có ownership rõ ràng; thường nên chuyển payload thành DTO hoặc copy đúng phần cần giữ.

### Không parse message khi frame chưa hoàn chỉnh

`ByteToMessageDecoder` của Netty quản lý cumulation để tích lũy dữ liệu qua các lần đọc. Khi chưa đủ frame, decoder chưa phát message cho handler sau. Khi có nhiều frame trong cumulation, decoder có thể phát nhiều message.

Không tự giữ `ByteBuf` đầu vào trong field rồi chờ lần đọc tiếp theo nếu decoder chuẩn đã làm việc đó. Với custom decoder:

- Chỉ đọc khi có đủ byte tối thiểu của header.
- Xác định length và kiểm tra max trước khi chờ payload.
- Nếu chưa đủ frame, trả về mà không tiêu thụ một phần header theo cách làm mất khả năng parse lần sau.
- Khi đủ frame, đọc/skip đúng số byte và đưa kết quả vào `out`.
- Không giữ buffer nội bộ sau khi callback kết thúc nếu chưa retain/copy.
- Không dùng chung instance decoder stateful giữa nhiều Channel.

## 5. Định nghĩa một wire protocol có kiểm soát

Để minh họa, ta dùng binary protocol có header 12 byte:

| Trường | Offset | Độ dài | Ý nghĩa |
| --- | ---: | ---: | --- |
| Magic | 0 | 2 | Nhận diện định dạng frame |
| Version | 2 | 1 | Phiên bản wire protocol |
| Type | 3 | 1 | Loại message |
| Request ID | 4 | 4 | Liên kết response với request |
| Payload length | 8 | 4 | Số byte payload, big-endian |
| Payload | 12 | N | Nội dung theo message type |

Các loại message demo:

| Type | Tên | Hướng | Ý nghĩa |
| ---: | --- | --- | --- |
| 1 | HELLO | Client → Server | Bắt đầu handshake |
| 2 | CHALLENGE | Server → Client | Thử thách xác thực |
| 3 | AUTH | Client → Server | Bằng chứng xác thực |
| 4 | AUTH_OK | Server → Client | Xác thực thành công |
| 5 | PING | Hai chiều | Kiểm tra phiên còn hoạt động |
| 6 | PONG | Hai chiều | Trả lời PING |
| 7 | DATA | Hai chiều | Payload ứng dụng |
| 8 | CLOSE | Hai chiều | Yêu cầu đóng phiên có trật tự |
| 127 | ERROR | Server → Client | Mã lỗi protocol công khai |

Ví dụ frame HELLO có nonce 16 byte:

~~~text
4E 54 | 01 | 01 | 00 00 00 2A | 00 00 00 10 | [16-byte nonce]
 magic  ver  type   requestId       payloadLen       payload
~~~

`requestId` giúp ghép response với request. Nó không tự bảo đảm request được xử lý đúng thứ tự hoặc không bị gửi lặp. Với protocol có nhiều request in-flight, cần quy tắc về request ID duy nhất trong phạm vi phiên, cách xử lý duplicate, timeout và response đến sai thứ tự.

## 6. Trạng thái phiên giao thức là một state machine

Một connection có thể đang ở nhiều giai đoạn. Nếu chỉ kiểm tra message type mà không kiểm tra state, client có thể gửi DATA trước khi xác thực hoặc gửi AUTH sau khi phiên đã active.

Ví dụ state machine:

~~~text
                  +------------------+
                  |   AWAIT_HELLO    |
                  +------------------+
                           |
                    HELLO hợp lệ
                           v
                  +------------------+
                  |   AWAIT_AUTH     |
                  +------------------+
                           |
                    AUTH hợp lệ
                           v
                  +------------------+
                  |      ACTIVE      |
                  +------------------+
                    |            |
              DATA/PING       CLOSE hợp lệ
                    |            v
                    |    +------------------+
                    +--->|     CLOSING      |
                         +------------------+
                                  |
                              Channel close

Sai message / timeout / protocol error:
    bất kỳ state nào ---------------------> CLOSING
~~~

### Hợp đồng cho từng state

| State | Message được phép | Chuyển trạng thái | Hành động khi sai |
| --- | --- | --- | --- |
| `AWAIT_HELLO` | HELLO | `AWAIT_AUTH` | ERROR hoặc close |
| `AWAIT_AUTH` | AUTH | `ACTIVE` nếu xác thực thành công | ERROR, close hoặc giới hạn retry |
| `ACTIVE` | PING, DATA, CLOSE | ACTIVE hoặc CLOSING | Từ chối theo protocol |
| `CLOSING` | Không nhận request mới | Kết thúc | Bỏ qua/đóng theo lifecycle |

State machine cần xác định rõ:

- Message đầu tiên bắt buộc là gì?
- Phiên bản và capability được thương lượng ra sao?
- Có cho phép retry authentication không? Tối đa bao nhiêu lần?
- Message có thể xuất hiện trước khi handshake xong không?
- Khi peer đóng hoặc timeout, state và tài nguyên nào cần cleanup?
- Request ID có được tái sử dụng không?
- Có giới hạn số request đồng thời và số byte pending không?
- Khi nâng cấp protocol, state cũ có còn hợp lệ không?

**State là dữ liệu theo Channel/phiên**, không phải biến static dùng chung toàn server. Trong Netty, có thể lưu trong handler instance riêng từng Channel hoặc `Channel.attr(AttributeKey)`. Handler có state không được đánh dấu `@Sharable` tùy tiện.

## 7. Ví dụ Netty 4.x: frame decoder, message codec và session handler

Đoạn code sau minh họa một protocol tối giản nhưng có các ranh giới rõ ràng:

- Header 12 byte, length field 4 byte big-endian tại offset 8.
- Payload tối đa 64 KiB.
- Frame decoder xử lý fragmentation/coalescing và giới hạn frame.
- Message decoder kiểm tra magic, version, type, request ID và payload length.
- Session handler thực thi HELLO → AUTH → ACTIVE → CLOSE.
- Encoder chuyển message DTO thành ByteBuf outbound.
- Idle timeout đóng kết nối chưa hoàn tất handshake.

Đây là **khung tích hợp giao thức**; ứng dụng phải cung cấp `HandshakeVerifier` phù hợp với cơ chế xác thực thật. Không dùng verifier giả lập hoặc token hard-code cho production.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.codec.CorruptedFrameException;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.MessageToMessageDecoder;
import io.netty.handler.codec.MessageToMessageEncoder;
import io.netty.handler.timeout.IdleState;
import io.netty.handler.timeout.IdleStateEvent;
import io.netty.handler.timeout.IdleStateHandler;

import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.List;
import java.util.concurrent.TimeUnit;

public final class ProtocolComponents {
    static final int MAGIC = 0x4E54;
    static final int VERSION = 1;
    static final int HEADER_BYTES = 12;
    static final int MAX_PAYLOAD_BYTES = 64 * 1024;
    static final int MAX_FRAME_BYTES = HEADER_BYTES + MAX_PAYLOAD_BYTES;

    static final int HELLO = 1;
    static final int CHALLENGE = 2;
    static final int AUTH = 3;
    static final int AUTH_OK = 4;
    static final int PING = 5;
    static final int PONG = 6;
    static final int DATA = 7;
    static final int CLOSE = 8;
    static final int ERROR = 127;

    private ProtocolComponents() {}

    // DTO không chứa ByteBuf; payload có ownership độc lập.
    public record ProtocolMessage(
            int type, int requestId, byte[] payload) {
        public ProtocolMessage {
            payload = payload == null ? new byte[0] : payload.clone();
        }

        @Override
        public byte[] payload() {
            return payload.clone();
        }
    }

    public interface HandshakeVerifier {
        byte[] createChallenge(byte[] clientNonce);
        boolean verify(
                byte[] clientNonce, byte[] challenge, byte[] proof);
    }

    static void installPipeline(
            ChannelPipeline pipeline, HandshakeVerifier verifier) {

        pipeline.addLast("frameDecoder",
                new LengthFieldBasedFrameDecoder(
                        MAX_FRAME_BYTES,
                        8,  // payload length offset
                        4,  // payload length field width
                        0,  // length counts payload only
                        0,  // keep complete header for message decoder
                        true));

        pipeline.addLast("messageDecoder", new ProtocolMessageDecoder());
        // Outbound từ SessionHandler đi ngược qua encoder.
        pipeline.addLast("messageEncoder", new ProtocolMessageEncoder());
        pipeline.addLast("handshakeIdle",
                new IdleStateHandler(10, 0, 0, TimeUnit.SECONDS));
        pipeline.addLast("session", new SessionHandler(verifier));
        pipeline.addLast("errors", new ProtocolErrorHandler());
    }

    static boolean isKnownType(int type) {
        return type == HELLO || type == CHALLENGE
                || type == AUTH || type == AUTH_OK
                || type == PING || type == PONG
                || type == DATA || type == CLOSE
                || type == ERROR;
    }

    static final class ProtocolMessageDecoder
            extends MessageToMessageDecoder<ByteBuf> {

        @Override
        protected void decode(
                ChannelHandlerContext ctx,
                ByteBuf frame,
                List<Object> out) {

            if (frame.readableBytes() < HEADER_BYTES) {
                throw new CorruptedFrameException("short header");
            }

            int start = frame.readerIndex();
            int magic = frame.getUnsignedShort(start);
            int version = frame.getUnsignedByte(start + 2);
            int type = frame.getUnsignedByte(start + 3);
            int requestId = frame.getInt(start + 4);
            long payloadLength = frame.getUnsignedInt(start + 8);

            if (magic != MAGIC) {
                throw new CorruptedFrameException("bad magic");
            }
            if (version != VERSION) {
                throw new CorruptedFrameException("unsupported version");
            }
            if (!isKnownType(type)) {
                throw new CorruptedFrameException("unknown message type");
            }
            if (requestId < 0) {
                throw new CorruptedFrameException("invalid request id");
            }
            if (payloadLength > MAX_PAYLOAD_BYTES) {
                throw new CorruptedFrameException("payload too large");
            }

            int actualPayloadLength = frame.readableBytes() - HEADER_BYTES;
            if (payloadLength != actualPayloadLength) {
                throw new CorruptedFrameException("length mismatch");
            }

            byte[] payload = new byte[actualPayloadLength];
            frame.getBytes(start + HEADER_BYTES, payload);

            // MessageToMessageDecoder quản lý release frame đầu vào;
            // DTO chỉ giữ byte[] độc lập.
            out.add(new ProtocolMessage(type, requestId, payload));
        }
    }

    static final class ProtocolMessageEncoder
            extends MessageToMessageEncoder<ProtocolMessage> {

        @Override
        protected void encode(
                ChannelHandlerContext ctx,
                ProtocolMessage message,
                List<Object> out) {

            byte[] payload = message.payload();
            if (payload.length > MAX_PAYLOAD_BYTES) {
                throw new IllegalArgumentException("payload too large");
            }

            ByteBuf frame = ctx.alloc().buffer(
                    HEADER_BYTES + payload.length);

            frame.writeShort(MAGIC);
            frame.writeByte(VERSION);
            frame.writeByte(message.type());
            frame.writeInt(message.requestId());
            frame.writeInt(payload.length);
            frame.writeBytes(payload);

            out.add(frame); // Ownership chuyển theo outbound pipeline.
        }
    }

    static final class SessionHandler
            extends SimpleChannelInboundHandler<ProtocolMessage> {

        private enum State {
            AWAIT_HELLO, AWAIT_AUTH, ACTIVE, CLOSING
        }

        private final HandshakeVerifier verifier;
        // Handler instance riêng cho từng Channel.
        private State state = State.AWAIT_HELLO;
        private byte[] clientNonce;
        private byte[] challenge;
        private int handshakeRequestId;

        SessionHandler(HandshakeVerifier verifier) {
            this.verifier = verifier;
        }

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, ProtocolMessage message) {

            switch (state) {
                case AWAIT_HELLO -> onHello(ctx, message);
                case AWAIT_AUTH -> onAuth(ctx, message);
                case ACTIVE -> onActiveMessage(ctx, message);
                case CLOSING -> ctx.close();
            }
        }

        private void onHello(
                ChannelHandlerContext ctx, ProtocolMessage message) {

            byte[] nonce = message.payload();
            if (message.type() != HELLO
                    || nonce.length != 16) {
                reject(ctx, message.requestId(), "HELLO_REQUIRED");
                return;
            }

            clientNonce = nonce;
            handshakeRequestId = message.requestId();
            challenge = verifier.createChallenge(clientNonce.clone());

            if (challenge == null
                    || challenge.length < 16
                    || challenge.length > 64) {
                reject(ctx, message.requestId(), "HANDSHAKE_FAILED");
                return;
            }

            state = State.AWAIT_AUTH;
            write(ctx, new ProtocolMessage(
                    CHALLENGE, handshakeRequestId, challenge));
        }

        private void onAuth(
                ChannelHandlerContext ctx, ProtocolMessage message) {

            if (message.type() != AUTH
                    || message.requestId() != handshakeRequestId) {
                reject(ctx, message.requestId(), "AUTH_REQUIRED");
                return;
            }

            boolean accepted = verifier.verify(
                    clientNonce.clone(),
                    challenge.clone(),
                    message.payload());

            if (!accepted) {
                reject(ctx, message.requestId(), "AUTH_FAILED");
                return;
            }

            state = State.ACTIVE;
            clearHandshakeMaterial();

            write(ctx, new ProtocolMessage(
                    AUTH_OK, message.requestId(), new byte[0]));
        }

        private void onActiveMessage(
                ChannelHandlerContext ctx, ProtocolMessage message) {

            switch (message.type()) {
                case PING -> {
                    if (message.payload().length != 0) {
                        reject(ctx, message.requestId(), "BAD_PING");
                        return;
                    }
                    write(ctx, new ProtocolMessage(
                            PONG, message.requestId(), new byte[0]));
                }
                case DATA -> {
                    // Demo echo. Business production có thể chuyển DTO
                    // sang service async và trả kết quả về EventLoop.
                    write(ctx, new ProtocolMessage(
                            DATA, message.requestId(), message.payload()));
                }
                case CLOSE -> {
                    state = State.CLOSING;
                    writeAndClose(ctx, new ProtocolMessage(
                            CLOSE, message.requestId(), new byte[0]));
                }
                default -> reject(
                        ctx, message.requestId(), "MESSAGE_NOT_ALLOWED");
            }
        }

        private void write(
                ChannelHandlerContext ctx, ProtocolMessage message) {
            ctx.writeAndFlush(message)
                    .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }

        private void reject(
                ChannelHandlerContext ctx, int requestId, String code) {
            if (state == State.CLOSING) {
                ctx.close();
                return;
            }
            state = State.CLOSING;
            byte[] payload = code.getBytes(StandardCharsets.UTF_8);
            ctx.writeAndFlush(new ProtocolMessage(
                    ERROR, Math.max(0, requestId), payload))
                    .addListener(ChannelFutureListener.CLOSE);
        }

        private void writeAndClose(
                ChannelHandlerContext ctx, ProtocolMessage message) {
            ctx.writeAndFlush(message)
                    .addListener(ChannelFutureListener.CLOSE);
        }

        private void clearHandshakeMaterial() {
            if (clientNonce != null) {
                Arrays.fill(clientNonce, (byte) 0);
                clientNonce = null;
            }
            if (challenge != null) {
                Arrays.fill(challenge, (byte) 0);
                challenge = null;
            }
        }

        @Override
        public void userEventTriggered(
                ChannelHandlerContext ctx, Object event) throws Exception {
            if (event instanceof IdleStateEvent idle
                    && idle.state() == IdleState.READER_IDLE
                    && state != State.ACTIVE) {
                state = State.CLOSING;
                ctx.close();
                return;
            }
            ctx.fireUserEventTriggered(event);
        }

        @Override
        public void channelInactive(ChannelHandlerContext ctx)
                throws Exception {
            state = State.CLOSING;
            clearHandshakeMaterial();
            ctx.fireChannelInactive();
        }
    }

    static final class ProtocolErrorHandler
            extends ChannelInboundHandlerAdapter {
        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            // Lỗi framing/codec không được tiếp tục parse trên stream sai.
            ctx.close();
        }
    }
}
~~~

### Phân tích các quyết định trong ví dụ

**Framing xảy ra trước message parsing.** `LengthFieldBasedFrameDecoder` tích lũy dữ liệu và chỉ phát frame hoàn chỉnh. Length field nằm ở offset 8, rộng 4 byte, biểu diễn payload; tổng frame bằng 12 byte header cộng payload. `maxFrameLength` ngăn client khai báo frame lớn vượt giới hạn.

**Message decoder xác thực cấu trúc.** Decoder kiểm tra magic, version, type, request ID và so sánh length trong header với số byte payload thực tế. Nó copy payload sang `byte[]` trong DTO để message không giữ `ByteBuf` reference-counted sau callback. `MessageToMessageDecoder` quản lý release frame đầu vào theo contract của decoder.

**Encoder đứng trước session handler trong thứ tự pipeline.** Outbound event từ `ctx.writeAndFlush(message)` đi ngược về head. Vì vậy `ProtocolMessageEncoder` phải nằm trước `SessionHandler` để nhận DTO và biến thành `ByteBuf`.

**State thuộc từng Channel.** `SessionHandler` không có `@Sharable` và được tạo mới trong mỗi `ChannelInitializer.initChannel()`. Mỗi connection có state, nonce và challenge riêng. Không dùng static mutable state để lưu phiên người dùng.

**Handshake có deadline.** `IdleStateHandler` phát `READER_IDLE` sau 10 giây không có dữ liệu; nếu phiên chưa active thì đóng. Khi dùng trong production, hãy đặt deadline riêng cho handshake, giới hạn số lần AUTH thất bại và chính sách idle/heartbeat cho ACTIVE.

**Verifier là dependency của ứng dụng.** `HandshakeVerifier` phải tạo challenge đủ ngẫu nhiên và xác minh proof theo protocol đã thiết kế. Ví dụ không cung cấp thuật toán mật mã cụ thể. Production nên dùng TLS và cơ chế xác thực được đánh giá; không tự thiết kế phép so sánh token đơn giản hoặc lưu secret trong log. Nếu verify cần database/network hoặc tính toán lâu, offload sang executor có giới hạn rồi đưa kết quả về EventLoop để đổi state; không block trong handler.

**Lỗi framing dẫn tới đóng.** Nếu length hoặc header không hợp lệ, stream có thể mất đồng bộ. Error handler đóng Channel thay vì cố đoán byte tiếp theo. Lỗi ứng dụng có thể phục hồi thì xử lý ở state/business layer theo mã lỗi protocol.

## 8. Gắn pipeline vào ServerBootstrap

Một child Channel cần pipeline riêng. Ví dụ cấu hình server:

~~~java
EventLoopGroup boss = new NioEventLoopGroup(1);
EventLoopGroup workers = new NioEventLoopGroup();

HandshakeVerifier verifier = applicationHandshakeVerifier;

ServerBootstrap bootstrap = new ServerBootstrap()
        .group(boss, workers)
        .channel(NioServerSocketChannel.class)
        .childHandler(new ChannelInitializer<SocketChannel>() {
            @Override
            protected void initChannel(SocketChannel ch) {
                ProtocolComponents.installPipeline(
                        ch.pipeline(), verifier);
            }
        });

Channel server = bootstrap.bind("127.0.0.1", 9000)
        .sync() // Chỉ chờ trên thread khởi động.
        .channel();
~~~

Đoạn code giả định `applicationHandshakeVerifier` được ứng dụng cung cấp và `ProtocolComponents` nằm trong cùng package hoặc được mở API phù hợp. Production cần quản lý shutdown boss/worker groups, server channel, child connections và verifier resources theo lifecycle. Không gọi `sync()`/`await()` từ EventLoop callback.

## 9. Trạng thái phiên không thay thế trạng thái transport

Protocol state và Channel lifecycle liên quan nhưng không phải một:

| Sự kiện Channel | Ý nghĩa transport | Phản ứng protocol |
| --- | --- | --- |
| `channelActive` | Connection đã active ở tầng Netty | Khởi tạo state `AWAIT_HELLO` |
| HELLO hợp lệ | Nhận message ứng dụng đầu tiên | Chuyển `AWAIT_AUTH` |
| AUTH hợp lệ | Xác thực phiên | Chuyển `ACTIVE` |
| `channelReadComplete` | Một lượt đọc hiện tại hoàn tất | Không đồng nghĩa message/session hoàn tất |
| `channelWritabilityChanged` | Khả năng ghi thay đổi theo outbound buffer | Điều tiết producer, không tự đổi session state |
| `channelInactive` | Channel đã inactive | Cleanup state, timeout và tài nguyên |
| `exceptionCaught` | Pipeline nhận exception event | Phân loại lỗi, close hoặc chuyển tiếp |
| `IdleStateEvent` | Không có read/write trong thời gian cấu hình | Heartbeat, timeout hoặc close theo state |

Một client có thể đã xác thực thành công (`ACTIVE`) nhưng socket vẫn đóng bất ngờ. Ngược lại, `channelActive` chỉ nói connection transport đã được thiết lập; nó không có nghĩa client đã gửi HELLO hoặc hoàn thành authentication.

Khi reconnect, thông thường là **Channel mới và session state mới**. Không mang state ACTIVE từ connection cũ sang connection mới nếu protocol không có cơ chế resume/session ticket được thiết kế rõ ràng.

## 10. Quản lý request ID, sequence và message ordering

Khi nhiều request được gửi trên một connection, response có thể hoàn tất không theo thứ tự request nếu server xử lý bất đồng bộ:

~~~text
Client gửi:       Request A (id=101) ---- Request B (id=102)
Server bắt đầu:      A                       B
Backend hoàn tất:                       B -------- A
Server trả:                            Response B -- Response A
~~~

Nếu protocol cho phép out-of-order response, client cần ghép bằng `requestId`. Nếu yêu cầu response đúng thứ tự, server cần một cơ chế ordering có giới hạn hoặc chỉ cho một request in-flight tại một thời điểm.

Các quy tắc cần định nghĩa:

- Request ID có duy nhất trong toàn phiên, trong một cửa sổ hay chỉ trong các request đang chờ?
- ID có được tái sử dụng sau timeout không?
- Response không có request đang chờ phải bị bỏ, log hay xem là protocol violation?
- Duplicate request có được xử lý idempotently không?
- Sequence number có wrap-around không và cách so sánh thế nào?
- Client reconnect có tiếp tục sequence cũ không?
- Server có lưu response để retry khi client không nhận được ACK không?

**Không coi TCP ordered bytes là application-level exactly-once.** TCP bảo đảm thứ tự byte trong connection; nó không bảo đảm một request chỉ được thực thi một lần khi client retry sau timeout hoặc reconnect. Các thao tác ghi dữ liệu/thu tiền/điều khiển thiết bị cần idempotency key và hợp đồng ACK riêng.

## 11. State machine và bất đồng bộ: giữ EventLoop làm nơi điều phối state

Một `Channel` thường được gắn với một `EventLoop` trong suốt vòng đời. Đây là lợi thế để quản lý state theo Channel mà không phải khóa mọi field, miễn là chỉ sửa state đó từ EventLoop tương ứng.

Nếu xác thực cần truy vấn database:

~~~text
EventLoop:
  nhận AUTH
  kiểm tra state == AWAIT_AUTH
  chuyển state = AUTHENTICATING
  submit tác vụ có giới hạn
         |
         v
Business executor:
  truy vấn/verify
  hoàn tất CompletionStage
         |
         v
EventLoop:
  kiểm tra Channel còn active
  kiểm tra state vẫn là AUTHENTICATING
  kiểm tra deadline/request identity
  thành công -> ACTIVE
  thất bại -> CLOSING hoặc AWAIT_AUTH theo policy
~~~

Không chạy `Future.get()`, `CompletableFuture.join()`, JDBC blocking hoặc HTTP blocking trong `channelRead0()`. Khi callback hoàn tất trên thread khác, dùng `ctx.executor().execute(...)` để cập nhật state và gửi response trên EventLoop. EventLoop vẫn không được chạy công việc nặng trong lambda; nó chỉ điều phối kết quả.

Cần xử lý race giữa timeout và auth result đến muộn. Chỉ một nhánh được phép chuyển state; khi Channel đã đóng hoặc state đã đổi, callback muộn phải bỏ kết quả và cleanup tài nguyên. Với nhiều request in-flight, lưu request ID và deadline cho từng request, không dùng một biến state toàn cục cho mọi request.

## 12. Giới hạn frame và chống cạn bộ nhớ

Một length field do client gửi là **dữ liệu không đáng tin cậy**. Nếu server chấp nhận length vô hạn, client có thể gửi header báo payload vài GB rồi gửi từng byte rất chậm, khiến decoder giữ cumulation và tài nguyên connection lâu.

Các lớp bảo vệ:

1. **Max frame length:** giới hạn kích thước tối đa ở frame decoder trước khi tích lũy quá mức.
2. **Header validation:** kiểm tra magic/version/type và độ dài ngay khi đủ header.
3. **Handshake timeout:** client không hoàn tất HELLO/AUTH trong deadline thì đóng.
4. **Read/idle timeout:** tránh giữ connection không hoạt động vô hạn theo policy.
5. **Quota per connection:** giới hạn request in-flight, byte pending và số lần authentication thất bại.
6. **Global quota:** giới hạn tổng connection, tổng in-flight và queue của backend.
7. **Backpressure:** theo dõi `Channel.isWritable()`/`WriteBufferWaterMark` và thực sự điều tiết producer.
8. **No blocking EventLoop:** tránh làm decoder/handler giữ worker thread trong khi cumulation và outbound data đang chờ.

Frame decoder giới hạn kích thước **một frame**, không tự giới hạn tổng lượng dữ liệu mà hàng nghìn Channel có thể giữ đồng thời. Cần tính ngân sách tổng:

\[
memoryBudget \approx activeConnections \times perConnectionBudget
+ globalQueues + allocatorOverhead
\]

Đây là mô hình ước lượng; payload, TLS, allocator pooling, object metadata và OS memory có thể làm tổng thực tế khác. Dùng phép đo và quota thay vì dựa vào công thức này như giới hạn chính xác.

### Khi Channel không writable

`WriteBufferWaterMark` phát tín hiệu khi pending outbound bytes vượt ngưỡng. Ứng dụng nên dừng đọc thêm công việc từ producer, giảm tốc hoặc từ chối request mới theo protocol. Không tạo một queue vô hạn các `ByteBuf` chỉ vì `writeAndFlush` là bất đồng bộ.

Nếu tạm dừng `AUTO_READ`, cần có quy tắc bật lại hoặc gọi `read()` khi tải giảm; nếu quên resume, hai phía có thể chờ nhau và connection bị kẹt. Backpressure là chính sách xuyên suốt từ socket tới backend queue.

## 13. UDP: datagram boundary có sẵn nhưng protocol state vẫn cần

Với Netty UDP, inbound message thường là `DatagramPacket` chứa `ByteBuf` và địa chỉ sender. Một datagram là một đơn vị nhận, nhưng ứng dụng vẫn phải parse nội dung:

~~~text
DatagramPacket
+----------------------+-------------------------+
| sender address       | ByteBuf content         |
+----------------------+-------------------------+
                              |
                              v
                    UDP application decoder
                              |
                    version / type / sequence
                    length / payload / auth tag
                              |
                              v
                       session or peer state
~~~

UDP không cung cấp connection-oriented session như TCP. Nếu ứng dụng cần session, phải định nghĩa khóa peer (địa chỉ/port hoặc session ID), handshake, expiry, sequence/replay protection và cách xử lý NAT rebinding. Không dùng địa chỉ IP/port đơn thuần làm danh tính xác thực.

Một datagram có thể bị mất, lặp hoặc đến sai thứ tự. Nếu protocol cần reliable delivery, ứng dụng phải có ACK/retry/sequence hoặc dùng transport phù hợp. Cần giới hạn datagram size để tránh IP fragmentation và amplification attack; response không được lớn hơn nhiều lần request nhỏ nếu chưa có cơ chế chống lạm dụng.

## 14. TLS nằm trước framing ứng dụng

Khi sử dụng TLS trên TCP, `SslHandler` xử lý TLS record trước khi frame decoder ứng dụng nhìn thấy plaintext. Thứ tự pipeline inbound thường là:

~~~text
TCP bytes
   |
   v
SslHandler
   |
   v
LengthFieldBasedFrameDecoder
   |
   v
ProtocolMessageDecoder
   |
   v
SessionStateHandler
   |
   v
BusinessHandler
~~~

Handshake TLS và handshake của **application protocol** là hai giai đoạn khác nhau. TLS có thể xác thực server/client theo certificate; protocol ứng dụng vẫn có thể cần thương lượng version, capability, account hoặc quyền truy cập.

Không gửi thông tin lỗi plaintext qua socket khi TLS handshake chưa hoàn tất. Theo dõi `SslHandshakeCompletionEvent`/handshake future, đóng khi thất bại và chỉ cho phép message ứng dụng sau khi TLS đã sẵn sàng theo policy.

TLS không thay thế framing, request ID hoặc state machine; nó bảo vệ kênh và xác thực theo cấu hình, còn ứng dụng vẫn phải xác định message hợp lệ ở từng state.

## 15. Kiểm thử bằng EmbeddedChannel

`EmbeddedChannel` giúp kiểm tra decoder, encoder và state machine mà không cần mở TCP socket. Test framing phải mô phỏng **fragmentation** và **coalescing**; test state phải gửi message sai thứ tự để xác minh protocol từ chối đúng.

### 15.1. Tạo frame test và kiểm tra fragmentation

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.ByteBufUtil;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import org.junit.jupiter.api.Test;

import java.util.Arrays;

import static org.junit.jupiter.api.Assertions.*;

class ProtocolFramingTest {

    private static byte[] wire(
            int type, int requestId, byte[] payload) {
        ByteBuf out = Unpooled.buffer(
                ProtocolComponents.HEADER_BYTES + payload.length);
        try {
            out.writeShort(ProtocolComponents.MAGIC);
            out.writeByte(ProtocolComponents.VERSION);
            out.writeByte(type);
            out.writeInt(requestId);
            out.writeInt(payload.length);
            out.writeBytes(payload);
            return ByteBufUtil.getBytes(out);
        } finally {
            out.release();
        }
    }

    @Test
    void motFrameDenQuaNhieuLanRead() {
        EmbeddedChannel ch = new EmbeddedChannel(
                new LengthFieldBasedFrameDecoder(
                        ProtocolComponents.MAX_FRAME_BYTES,
                        8, 4, 0, 0, true),
                new ProtocolComponents.ProtocolMessageDecoder());

        byte[] frame = wire(
                ProtocolComponents.HELLO, 42, new byte[16]);

        try {
            ch.writeInbound(Unpooled.wrappedBuffer(
                    Arrays.copyOfRange(frame, 0, 5)));
            assertNull(ch.readInbound());

            ch.writeInbound(Unpooled.wrappedBuffer(
                    Arrays.copyOfRange(frame, 5, frame.length)));

            ProtocolComponents.ProtocolMessage decoded =
                    ch.readInbound();
            assertNotNull(decoded);
            assertEquals(ProtocolComponents.HELLO, decoded.type());
            assertEquals(42, decoded.requestId());
            assertEquals(16, decoded.payload().length);
            assertNull(ch.readInbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void nhieuFrameTrongMotLanRead() {
        EmbeddedChannel ch = new EmbeddedChannel(
                new LengthFieldBasedFrameDecoder(
                        ProtocolComponents.MAX_FRAME_BYTES,
                        8, 4, 0, 0, true),
                new ProtocolComponents.ProtocolMessageDecoder());

        byte[] first = wire(ProtocolComponents.PING, 1, new byte[0]);
        byte[] second = wire(ProtocolComponents.PING, 2, new byte[0]);
        byte[] combined = new byte[first.length + second.length];

        System.arraycopy(first, 0, combined, 0, first.length);
        System.arraycopy(second, 0, combined, first.length, second.length);

        try {
            ch.writeInbound(Unpooled.wrappedBuffer(combined));

            ProtocolComponents.ProtocolMessage a = ch.readInbound();
            ProtocolComponents.ProtocolMessage b = ch.readInbound();

            assertNotNull(a);
            assertNotNull(b);
            assertEquals(1, a.requestId());
            assertEquals(2, b.requestId());
            assertNull(ch.readInbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
~~~

Hai test này xác minh decoder không phụ thuộc ranh giới `channelRead`. Test đầu gửi một frame thành nhiều mảnh; test sau gửi nhiều frame liền nhau trong một buffer.

### 15.2. Kiểm tra state machine và message order

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import java.util.Arrays;

import static org.junit.jupiter.api.Assertions.*;

class ProtocolSessionTest {

    private static int takeOutboundType(EmbeddedChannel ch) {
        ByteBuf frame = ch.readOutbound();
        assertNotNull(frame);
        try {
            return frame.getUnsignedByte(frame.readerIndex() + 3);
        } finally {
            frame.release();
        }
    }

    @Test
    void handshakeSauDoPingDuocChapNhan() {
        byte[] expectedProof = new byte[] {1, 2, 3};

        ProtocolComponents.HandshakeVerifier verifier =
                new ProtocolComponents.HandshakeVerifier() {
                    @Override
                    public byte[] createChallenge(byte[] clientNonce) {
                        return new byte[16]; // Chỉ dùng trong test.
                    }

                    @Override
                    public boolean verify(
                            byte[] nonce, byte[] challenge, byte[] proof) {
                        return Arrays.equals(expectedProof, proof);
                    }
                };

        EmbeddedChannel ch = new EmbeddedChannel(
                new ProtocolComponents.ProtocolMessageEncoder(),
                new ProtocolComponents.SessionHandler(verifier));

        try {
            ch.writeInbound(new ProtocolComponents.ProtocolMessage(
                    ProtocolComponents.HELLO, 7, new byte[16]));
            assertEquals(ProtocolComponents.CHALLENGE,
                    takeOutboundType(ch));

            ch.writeInbound(new ProtocolComponents.ProtocolMessage(
                    ProtocolComponents.AUTH, 7, expectedProof));
            assertEquals(ProtocolComponents.AUTH_OK,
                    takeOutboundType(ch));

            ch.writeInbound(new ProtocolComponents.ProtocolMessage(
                    ProtocolComponents.PING, 8, new byte[0]));
            assertEquals(ProtocolComponents.PONG,
                    takeOutboundType(ch));
            assertTrue(ch.isActive());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void tuChoiPingTruocHandshake() {
        ProtocolComponents.HandshakeVerifier verifier =
                new ProtocolComponents.HandshakeVerifier() {
                    @Override
                    public byte[] createChallenge(byte[] nonce) {
                        return new byte[16];
                    }

                    @Override
                    public boolean verify(
                            byte[] nonce, byte[] challenge, byte[] proof) {
                        return false;
                    }
                };

        EmbeddedChannel ch = new EmbeddedChannel(
                new ProtocolComponents.ProtocolMessageEncoder(),
                new ProtocolComponents.SessionHandler(verifier));

        try {
            ch.writeInbound(new ProtocolComponents.ProtocolMessage(
                    ProtocolComponents.PING, 99, new byte[0]));

            assertEquals(ProtocolComponents.ERROR,
                    takeOutboundType(ch));
            ch.runPendingTasks();
            assertFalse(ch.isActive());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
~~~

Verifier trong test dùng challenge/proof cố định để xác định kết quả. Đây **không phải** thuật toán xác thực production. Mục đích là chứng minh state machine chỉ chấp nhận PING sau khi HELLO và AUTH hợp lệ.

### 15.3. Các trường hợp cần test bổ sung

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| Header chưa đủ byte | Chưa phát frame |
| Payload đến từng mảnh | Chỉ phát message sau khi đủ length |
| Nhiều frame cùng lần đọc | Phát đủ từng message theo thứ tự byte |
| Length âm/quá lớn/overflow theo protocol | Từ chối hoặc đóng, không cấp phát theo giá trị không tin cậy |
| Magic/version/type sai | Protocol error và close theo policy |
| DATA trước AUTH | ERROR/close |
| AUTH sai request ID | Từ chối |
| Handshake timeout | Close và cleanup |
| Client đóng khi auth đang chạy | Bỏ kết quả muộn, release tài nguyên |
| Duplicate request ID | Áp dụng quy tắc duplicate/idempotency |
| Outbound peer chậm | Backpressure, queue có giới hạn |
| TLS handshake fail | Không xử lý application frame |
| UDP datagram mất/lặp/sai thứ tự | Sequence/replay policy hoạt động |

`EmbeddedChannel` không thay thế integration test với TCP/UDP socket thật, TLS, NAT, packet loss, nhiều EventLoop và áp lực bộ nhớ. Nó giúp kiểm tra logic decoder/state machine nhanh và có tính lặp lại.

## 16. Những anti-pattern thường gặp

| Anti-pattern | Hậu quả | Cách sửa |
| --- | --- | --- |
| Coi một `channelRead` là một message TCP | Parse thiếu hoặc gộp nhiều request sai | Dùng frame decoder |
| Đọc length rồi cấp phát ngay mà không kiểm tra max | Cạn heap/direct memory | Giới hạn frame trước khi tích lũy/cấp phát |
| Delimiter có thể xuất hiện trong payload nhưng không escaping | Tách message sai | Định nghĩa escaping hoặc chuyển length-prefix |
| Dùng `capacity()` làm payload length | Đọc byte chưa ghi/đã tiêu thụ | Dùng readable region và contract frame |
| State phiên lưu trong static field | Client này ảnh hưởng client khác | Handler instance per Channel hoặc Channel attribute |
| Đánh dấu handler stateful là `@Sharable` | Race giữa nhiều connection | Không sharable hoặc tách state per Channel |
| Cho DATA trước AUTH | Bỏ qua chính sách session | State machine kiểm tra mọi message |
| Dùng `channelActive` như AUTH thành công | Nhầm transport với application state | Handshake/application authentication riêng |
| Blocking auth trong EventLoop | Chậm tất cả Channel cùng EventLoop | Offload có giới hạn, quay về EventLoop để đổi state |
| Không cleanup khi `channelInactive` | Giữ nonce, queue, pending request và reference | Cleanup idempotent theo lifecycle |
| Dựa vào TCP để đảm bảo exactly-once | Retry có thể thực thi nghiệp vụ lặp | Request ID, idempotency key, ACK |
| Bỏ giới hạn UDP datagram | Fragmentation, amplification, memory/CPU abuse | Giới hạn kích thước, rate và xác thực |
| Dùng TLS thay cho framing | Vẫn không biết message boundary | TLS trước codec, framing ở tầng ứng dụng |

## 17. Checklist thiết kế protocol trước khi triển khai

Trước khi viết decoder/handler, hãy ghi rõ các quyết định:

- Wire format có magic/version/type không?
- Framing dùng fixed length, delimiter hay length prefix?
- Length field có signed/unsigned, byte order và đơn vị nào?
- Max frame và max payload là bao nhiêu?
- Có kiểm tra overflow, nesting depth và invalid encoding không?
- Message type nào được phép ở mỗi state?
- Handshake có deadline, retry limit và authentication policy nào?
- TLS có bắt buộc không? Server/client xác thực certificate ra sao?
- Request ID/sequence được tạo, tái sử dụng và kiểm tra duplicate thế nào?
- Có cho nhiều request in-flight và out-of-order response không?
- Channel close/timeout/reconnect sẽ cleanup những tài nguyên nào?
- Queue, frame, in-flight request và pending outbound được giới hạn ra sao?
- Có backpressure khi Channel không writable không?
- Có test fragmentation, coalescing, invalid frame, invalid state, timeout và close không?

### Câu hỏi tự kiểm tra

1. **Vì sao một lần TCP read không tương đương một application message?** TCP cung cấp byte stream; một message có thể bị chia và nhiều message có thể gộp.
2. **Length-prefix giúp gì?** Cho decoder biết số byte cần chờ để xác định frame hoàn chỉnh.
3. **Vì sao phải có maxFrameLength?** Ngăn length không tin cậy khiến server tích lũy hoặc cấp phát quá nhiều memory.
4. **`LengthFieldBasedFrameDecoder` có xác thực message type không?** Không. Nó chỉ xác định frame; message decoder phải kiểm tra header.
5. **`channelActive` có nghĩa phiên đã authenticated?** Không. Đó chỉ là lifecycle transport.
6. **Vì sao state machine cần theo Channel?** Mỗi connection có handshake, identity, sequence và lifecycle riêng.
7. **Có nên dùng chung stateful handler với `@Sharable`?** Không, trừ khi state được thiết kế tách biệt và thread-safe rõ ràng.
8. **Khi auth phải truy vấn DB, có được gọi trực tiếp trong handler không?** Không chặn EventLoop; offload và đưa kết quả về EventLoop.
9. **TCP bảo đảm request chỉ thực thi một lần?** Không. Retry/reconnect có thể lặp request; cần idempotency.
10. **UDP có cần protocol state không?** Có nếu ứng dụng cần session, auth, sequence hoặc replay protection.
11. **TLS có thay thế framing không?** Không. TLS bảo vệ kênh; framing và application state vẫn là trách nhiệm protocol.
12. **`EmbeddedChannel` kiểm tra được điều gì?** Logic framing, codec, state transition và outbound ownership; không thay integration test mạng thật.

**Ghi nhớ:** Một giao thức ứng dụng đúng phải trả lời hai câu hỏi theo thứ tự: **“Đã nhận đủ một message chưa?”** và **“Message này có hợp lệ trong state hiện tại không?”**. Dùng frame decoder để xử lý byte stream và giới hạn kích thước; dùng message decoder để xác thực cấu trúc; dùng state machine theo Channel để điều phối handshake, authentication, request/response và close. Kết hợp EventLoop non-blocking, ByteBuf ownership, timeout, TLS, backpressure và kiểm thử fragmentation/coalescing để protocol hoạt động đúng khi mạng chia nhỏ, gộp dữ liệu, client chậm hoặc connection bị đóng bất ngờ.
