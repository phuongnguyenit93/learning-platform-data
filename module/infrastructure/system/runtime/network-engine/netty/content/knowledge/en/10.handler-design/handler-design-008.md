# Phân tách handler định khung, giao thức và nghiệp vụ

> **Chương:** Thiết kế Handler  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — xây dựng client/server mạng bất đồng bộ bằng Netty; hiểu `EventLoop`, `Channel`, `ChannelPipeline`, codec và các transport TCP/UDP; quản lý `ByteBuf`, reference counting, backpressure, TLS, kiểm thử `EmbeddedChannel` và tránh chặn EventLoop.

Khi viết một server TCP, giải pháp có vẻ đơn giản là đưa mọi việc vào một `channelRead(...)`: lấy byte, tìm ranh giới lệnh, giải mã chuỗi, kiểm tra lệnh, truy vấn dữ liệu và ghi phản hồi. Cách làm đó nhanh chóng khó bảo trì: TCP có thể chia/gộp các lần gửi; decoder cần tích lũy byte; logic nghiệp vụ có thể chạy chậm; bộ đệm có reference counting; một lỗi format không nhất thiết là một lỗi nghiệp vụ.

Trong Netty, thiết kế phù hợp hơn là **phân tách handler theo ranh giới trách nhiệm**:

1. **Handler định khung (framing):** Xác định đâu là *một thông điệp hoàn chỉnh* trong luồng byte TCP.
2. **Handler giao thức (protocol codec/validation):** Biến một khung thành request có kiểu, kiểm tra cú pháp và biến response có kiểu thành payload theo định dạng trên dây.
3. **Handler nghiệp vụ (application/business):** Thực thi ý nghĩa của request, phối hợp service, tạo response và quản lý trạng thái phiên.

Ba tầng có thể cùng chạy trên một EventLoop; **phân tầng trách nhiệm không đồng nghĩa tạo ba thread**. Mục đích là khiến mỗi tầng có đầu vào, đầu ra, quyền sở hữu tài nguyên và chính sách lỗi rõ ràng.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Nêu chính xác trách nhiệm của framing decoder, protocol decoder/encoder và business handler.
2. Mô tả dữ liệu di chuyển qua `ChannelPipeline` theo **inbound HEAD → TAIL** và **outbound TAIL → HEAD**.
3. Thiết kế một giao thức length-prefix TCP, phân biệt **độ dài theo byte** với độ dài `String`.
4. Xây server Netty 4.x dùng `LengthFieldBasedFrameDecoder`, `MessageToMessageDecoder<ByteBuf>`, `MessageToMessageEncoder<Response>`, `LengthFieldPrepender` và `SimpleChannelInboundHandler<Request>`.
5. Giữ logic xử lý lệnh trong service không phụ thuộc API của Netty; kiểm thử từng tầng riêng.
6. Quản lý `ByteBuf`, message auto-release và việc chuyển ownership qua encoder/decoder/worker thread.
7. Chọn chính sách lỗi phù hợp cho frame quá dài, UTF-8 sai, lệnh không hợp lệ, lỗi nghiệp vụ và I/O.
8. Đảm bảo handler không blocking EventLoop, kiểm soát số request đang chờ và thứ tự phản hồi.
9. Dùng `EmbeddedChannel` kiểm thử phân mảnh/gộp frame và phản hồi mà không nhầm với kiểm thử socket/TLS thật.

## 2. Trách nhiệm của ba lớp

Giả sử client gửi lệnh `PING` và server phải trả `PONG`. TCP chỉ cung cấp **byte stream**, không cung cấp khái niệm `PING` là một message. Một giao thức cần mô tả cách xác định ranh giới, cú pháp và ý nghĩa.

```mermaid
flowchart LR
    A["TCP ByteBuf từ Channel"] --> B["Framing handler"]
    B -->|"ByteBuf chứa một frame"| C["Protocol decoder"]
    C -->|"Request có kiểu"| D["Business handler"]
    D -->|"Response có kiểu"| E["Protocol encoder"]
    E -->|"ByteBuf payload"| F["Frame encoder"]
    F --> G["TCP transport"]
```

| Tầng | Đầu vào | Đầu ra | Điều được phép quyết định | Điều không nên làm |
| --- | --- | --- | --- | --- |
| **Framing inbound** | Các mảnh byte từ TCP | Một hoặc nhiều frame `ByteBuf` | Frame đã đủ chưa, length/delimiter có hợp lệ và nằm trong giới hạn không | Giải nghĩa `PING`, truy vấn DB |
| **Protocol decoder** | Một frame hoàn chỉnh | DTO/request có kiểu | Charset, cú pháp, trường bắt buộc, phiên bản, mã loại message | Chờ network/database, làm logic nghiệp vụ |
| **Business handler** | Request đã có cấu trúc | Response hoặc hành động nghiệp vụ | Quy tắc xử lý, quyền, session, gọi service | Tự ghép byte TCP, tự đọc 4 byte length |
| **Protocol encoder** | Response có kiểu | ByteBuf payload | Format response, charset, serialization | Chọn kết quả business hoặc tự ý retry network |
| **Framing outbound** | ByteBuf payload | ByteBuf đã thêm length/header | Tính độ dài byte và thêm header | Mã hóa lại DTO hoặc xác nhận peer đã xử lý |

Trong hệ thống lớn, **protocol handler** còn có thể gồm bước authentication, state machine, version negotiation, routing và mapping lỗi. Tùy độ phức tạp, các bước đó có thể được tách thành handler riêng. Ranh giới quan trọng là framing không chứa nghiệp vụ, và nghiệp vụ không phụ thuộc cách TCP chia byte.

### Ba loại câu hỏi cần giải đáp riêng

- **Định khung:** “Cần thêm bao nhiêu byte nữa trước khi có một message hoàn chỉnh?”
- **Giao thức:** “Đây là request loại gì, các trường có đúng wire format không?”
- **Nghiệp vụ:** “Request hợp lệ này có được phép thực hiện và kết quả là gì?”

Một yêu cầu có thể **đủ frame nhưng sai cú pháp**; hoặc **đúng cú pháp nhưng không được phép**. Nếu trộn mọi thứ vào một handler, rất khó áp dụng chính sách lỗi và đo metric cho từng nhóm.

## 3. Chọn ví dụ: TCP length-prefix với command có kiểu

Để minh họa, ta quy ước một giao thức văn bản nhỏ chạy trên TCP:

```text
+----------------------+-----------------------------------+
| 4-byte length (BE)   | Payload UTF-8 (length bytes)      |
+----------------------+-----------------------------------+
   0 .. MAX_PAYLOAD       "PING" hoặc "ECHO:<nội dung>"
```

Các quy tắc:

- Header gồm **4 byte số nguyên không dấu theo big-endian**, mô tả **số byte của payload**, không bao gồm header.
- Payload dùng UTF-8; giới hạn request **8 KiB** ở ví dụ.
- Hai request hợp lệ: `PING` và `ECHO:<text>`; phần `<text>` có thể rỗng.
- Sau khi parse, giao thức tạo `Request{kind, text}`. Handler nghiệp vụ không cần biết wire bytes.
- Nghiệp vụ trả `Response{payload}`; `PING → PONG`, `ECHO:abc → ECHO:abc`.
- Response cũng được encode UTF-8 rồi thêm 4 byte length.
- Đây là giao thức đào tạo, chưa có request ID, authentication, version field, checksum hay chính sách multiplex.

Ví dụ request `PING`:

```text
Hex header:      00 00 00 04
Hex UTF-8:       50 49 4E 47
Gửi trên TCP:    00 00 00 04 50 49 4E 47
                              P  I  N  G
```

Khi nhận request này, framing decoder phải chuyển từ các byte bất kỳ thành **một frame payload gồm bốn byte `PING`**; protocol decoder tạo typed `Request`; business service tạo `PONG`; chiều outbound làm ngược lại.

### Vì sao phải tính length theo byte?

`String.length()` trả về số đơn vị UTF-16 của Java, **không phải số byte UTF-8**. Một số ký tự Unicode chiếm nhiều byte. Nếu viết header length bằng `String.length()`, client sẽ đọc thiếu hoặc thừa payload, làm lệch toàn bộ các frame phía sau.

Giải pháp: protocol encoder mã hóa `String` thành `ByteBuf` trước; **sau đó** `LengthFieldPrepender` tính `readableBytes()` của payload và thêm length prefix. Thứ tự outbound này được thể hiện tại mục 6–7.

## 4. Tầng định khung inbound: xử lý TCP byte stream

TCP giữ thứ tự byte nhưng **không giữ ranh giới các lần `write` của client**. Một frame 8 byte có thể đến thành ba mảnh hoặc nhiều frame có thể đến cùng một lần đọc:

```text
Trường hợp A — chia mảnh:
  read 1: 00 00
  read 2: 00 04 50
  read 3: 49 4E 47
→ Đủ một frame: PING

Trường hợp B — gộp:
  read 1: [PING frame đầy đủ] [ECHO:abc frame đầy đủ]
→ Decoder phải phát hai frame riêng.
```

Handler `LengthFieldBasedFrameDecoder` đọc header, chờ đủ payload và phát frame theo cấu hình:

```java
int maxPayloadBytes = 8 * 1024;
new LengthFieldBasedFrameDecoder(
    maxPayloadBytes + 4, // maxFrameLength tính cả header 4 byte
    0,                   // lengthFieldOffset
    4,                   // lengthFieldLength
    0,                   // lengthAdjustment: header chỉ đếm payload
    4                    // initialBytesToStrip: bỏ header đầu ra
);
```

Sau đó protocol decoder chỉ nhìn thấy **payload ByteBuf hoàn chỉnh**. Không cần quan tâm dữ liệu tới từ mấy `channelRead` trước đó.

### Framing có những lựa chọn nào?

| Kiểu | Handler | Dùng khi | Rủi ro cần xử lý |
| --- | --- | --- | --- |
| Newline/delimiter | `LineBasedFrameDecoder` / `DelimiterBasedFrameDecoder` | Protocol dạng dòng | Escape delimiter, max frame |
| Length-prefix | `LengthFieldBasedFrameDecoder` | Message dài biến thiên, binary/text | Byte order, length width, max length |
| Fixed-length | `FixedLengthFrameDecoder` | Bản ghi độ dài cố định | Dữ liệu thực tế phải đúng N byte |
| Custom | `ByteToMessageDecoder` | Header, state machine phức tạp | Partial input, reset reader index, giải phóng buffer |

**Framing decoder không quyết định `PING` có được phép không.** Nó chỉ bảo đảm bytes tạo thành một frame theo wire format đã thống nhất. Lỗi `TooLongFrameException` thuộc nhóm framing, khác với lỗi service không tìm thấy dữ liệu.

### Tại sao cần giới hạn frame từ đầu?

Một client có thể gửi length khai báo hàng trăm MB, sau đó gửi byte rất chậm. Nếu không giới hạn, decoder có thể giữ vùng nhớ lớn hoặc giữ connection lâu. Tối thiểu cần max frame, timeout/idle policy và giới hạn kết nối; không được tự động tin trường length do client cung cấp.

Framing max length là **giới hạn cho một frame**, không tự giới hạn tổng số frame đang chờ, số task nghiệp vụ hoặc tổng bộ nhớ trên toàn server.

## 5. Tầng giao thức: chuyển frame thành request có kiểu

Sau khi có frame payload, giao thức cần:

- Giải mã UTF-8; lựa chọn chấp nhận hay từ chối chuỗi mã hóa lỗi.
- Xác định message type: `PING` hay `ECHO:`.
- Kiểm tra cú pháp và giới hạn trường.
- Tạo một object immutable mô tả request có nghĩa đối với ứng dụng.

Đây là nơi `MessageToMessageDecoder<ByteBuf>` thích hợp: handler tiêu thụ một message `ByteBuf` hoàn chỉnh và đưa vào `out` một hoặc nhiều request có kiểu.

```text
ByteBuf("ECHO:xin chào")
       │ MessageToMessageDecoder<ByteBuf>
       ▼
Request(kind=ECHO, text="xin chào")
```

**Giải mã UTF-8 theo chính sách nghiêm ngặt:** `StringDecoder` mặc định tùy cách cấu hình có thể sử dụng hành vi thay thế ký tự đối với malformed bytes. Nếu wire protocol cần từ chối input sai encoding, hãy dùng `CharsetDecoder` với `CodingErrorAction.REPORT` hoặc decoder tương đương. Ví dụ đầy đủ bên dưới thực hiện kiểm tra nghiêm ngặt này.

### Protocol validation khác business validation

| Input | Thuộc bước nào? | Chính sách minh họa |
| --- | --- | --- |
| Header length vượt 8 KiB | Framing | Reject/đóng child |
| Payload không phải UTF-8 hợp lệ | Protocol decoding | Reject/đóng child |
| Payload `"WHAT"` không thuộc grammar | Protocol decoding | Reject/đóng hoặc trả lỗi syntax nếu thiết kế |
| Request `ECHO:hello` nhưng user không có quyền | Business authorization | Trả lỗi quyền theo protocol |
| Service phụ thuộc timeout | Business/infrastructure | Timeout, retry có giới hạn hoặc trả lỗi tạm thời |
| Response có format vượt protocol | Protocol encoding | Xử lý lỗi encode; không silently truncate |

Đừng biến mọi lỗi business thành `CorruptedFrameException`. Lỗi wire format và lỗi domain có cơ chế xử lý, metric và mức độ nghiêm trọng khác nhau.

### Không nhét trạng thái phiên vào decoder tùy tiện

Protocol decoder có thể cần state cho handshake/version, nhưng nếu một state là **quy tắc nghiệp vụ**, ví dụ “mỗi user được gửi tối đa 5 giao dịch đang xử lý”, nó nên nằm trong service/session manager hoặc handler điều phối chuyên biệt. Phân định rõ để không phải sửa framing khi đổi quy tắc nghiệp vụ.

## 6. Tầng nghiệp vụ: xử lý request, không thao tác ByteBuf thô

Một business handler tốt nên nhận `Request` và tạo `Response` có kiểu. Nó không:

- Gọi `SocketChannel.read()` để tìm frame tiếp theo;
- Đọc 4 byte length prefix từ `ByteBuf`;
- Tự tính chiều dài UTF-8 cho response;
- Dựa vào số lần client gọi `write` để xác định số request.

Đối với logic nhỏ, service có thể là pure function:

```java
Response handle(Request request) {
    switch (request.kind()) {
        case PING:
            return new Response("PONG");
        case ECHO:
            return new Response("ECHO:" + request.text());
        default:
            throw new IllegalArgumentException("Unsupported kind");
    }
}
```

Đây là mã minh họa ý tưởng; class đầy đủ dùng Java tương thích Netty 4.x ở mục 7. Trong service thật có thể còn xác thực, quyền hạn, kiểm tra idempotency, lưu trạng thái và gọi hệ thống ngoài.

### Thời gian xử lý và EventLoop

Business handler trên child TCP Channel thường chạy trên worker `EventLoop` của Netty. Một EventLoop phục vụ **nhiều Channel**. Vì vậy:

- Logic CPU ngắn có thể chạy trực tiếp trên EventLoop.
- Truy vấn JDBC đồng bộ, gọi HTTP client blocking hoặc `Thread.sleep` **không nên thực hiện trên EventLoop**.
- Với I/O bên ngoài, dùng API async hoặc offload sang executor **có giới hạn thread/queue**.
- Khi callback bên ngoài hoàn thành, đưa phần cập nhật state phiên về `ctx.executor()` (hoặc executor thật sự sở hữu state của handler) và kiểm tra Channel còn active.
- Không giữ `ByteBuf` đã auto-release khi đưa request sang worker; chuyển thành DTO độc lập hoặc quản lý retain/release chính xác.

**Phân chia ba tầng chỉ giải quyết trách nhiệm mã nguồn**. Nó không tự giới hạn request in-flight, timeout, backpressure hoặc thứ tự phản hồi; cần thiết kế thêm những yếu tố này.

## 7. Ví dụ Java Netty 4.x hoàn chỉnh: frame → request → business → response → frame

Đây là server demo có cấu trúc rõ theo ba tầng. File Java duy nhất `LayeredCommandServer.java` chứa các kiểu lồng nhau để ví dụ tự chứa. Dự án cần dependency Netty 4.x. Giới hạn request payload là 8 KiB.

### 7.1. Mã server

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.CorruptedFrameException;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.handler.codec.MessageToMessageDecoder;
import io.netty.handler.codec.MessageToMessageEncoder;

import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.util.List;

public final class LayeredCommandServer {
    static final int MAX_PAYLOAD = 8 * 1024;

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 128)
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        installPipeline(ch.pipeline());
                    }
                });

            Channel server = bootstrap.bind(9000).sync().channel();
            System.out.println("Listening on TCP port 9000");
            server.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }

    // Tạo handler mới cho mỗi Channel để không chia sẻ decoder có state.
    static void installPipeline(ChannelPipeline p) {
        p.addLast("frameDecoder",
                new LengthFieldBasedFrameDecoder(
                    MAX_PAYLOAD + 4, 0, 4, 0, 4))
         .addLast("requestDecoder", new RequestDecoder())
         .addLast("frameEncoder", new LengthFieldPrepender(4))
         .addLast("responseEncoder", new ResponseEncoder())
         .addLast("business",
                new BusinessHandler(new CommandService()));
    }

    enum Kind { PING, ECHO }

    // Các message là object độc lập với ByteBuf gốc.
    static final class Request {
        final Kind kind;
        final String text;

        Request(Kind kind, String text) {
            this.kind = kind;
            this.text = text;
        }
    }

    static final class Response {
        final String payload;

        Response(String payload) {
            this.payload = payload;
        }
    }

    // TẦNG GIAO THỨC INBOUND: payload bytes -> typed Request.
    static final class RequestDecoder
            extends MessageToMessageDecoder<ByteBuf> {

        @Override
        protected void decode(ChannelHandlerContext ctx,
                              ByteBuf frame,
                              List<Object> out) {
            // Copy có giới hạn (frame <= MAX_PAYLOAD).
            // getBytes không thay đổi readerIndex của frame.
            byte[] bytes = new byte[frame.readableBytes()];
            frame.getBytes(frame.readerIndex(), bytes);

            final String command;
            try {
                command = StandardCharsets.UTF_8.newDecoder()
                    .onMalformedInput(CodingErrorAction.REPORT)
                    .onUnmappableCharacter(CodingErrorAction.REPORT)
                    .decode(ByteBuffer.wrap(bytes))
                    .toString();
            } catch (CharacterCodingException malformed) {
                throw new CorruptedFrameException(
                    "Invalid UTF-8 payload", malformed);
            }

            if (command.equals("PING")) {
                out.add(new Request(Kind.PING, ""));
            } else if (command.startsWith("ECHO:")) {
                out.add(new Request(Kind.ECHO, command.substring(5)));
            } else {
                throw new CorruptedFrameException(
                    "Unsupported request syntax");
            }

            // MessageToMessageDecoder quản lý release input frame
            // đã được chấp nhận theo hợp đồng của Netty.
        }
    }

    // TẦNG NGHIỆP VỤ: service không cần biết Netty/ByteBuf/socket.
    static final class CommandService {
        Response handle(Request request) {
            if (request.kind == Kind.PING) {
                return new Response("PONG");
            }
            if (request.kind == Kind.ECHO) {
                return new Response("ECHO:" + request.text);
            }
            throw new IllegalArgumentException("Unsupported kind");
        }
    }

    // Handler chỉ điều phối message typed tới service và gửi response.
    static final class BusinessHandler
            extends SimpleChannelInboundHandler<Request> {
        private final CommandService service;

        BusinessHandler(CommandService service) {
            this.service = service;
        }

        @Override
        protected void channelRead0(ChannelHandlerContext ctx,
                                    Request request) {
            // Service rất ngắn, không block EventLoop.
            Response response = service.handle(request);

            // Outbound đi ngược qua ResponseEncoder rồi FrameEncoder.
            ctx.writeAndFlush(response)
                .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            // Demo: lỗi framing/protocol/I/O thì đóng child.
            // Production: phân loại exception, metric, log có giới hạn.
            System.err.println("Connection error: " + cause);
            ctx.close();
        }
    }

    // TẦNG GIAO THỨC OUTBOUND: typed Response -> UTF-8 ByteBuf.
    static final class ResponseEncoder
            extends MessageToMessageEncoder<Response> {

        @Override
        protected void encode(ChannelHandlerContext ctx,
                              Response response,
                              List<Object> out) {
            byte[] bytes = response.payload.getBytes(
                StandardCharsets.UTF_8);

            // Với giao thức đào tạo này, response không lớn hơn
            // payload request nếu service tuân thủ quy tắc PING/ECHO.
            if (bytes.length > MAX_PAYLOAD) {
                throw new IllegalArgumentException(
                    "Response exceeds protocol limit");
            }

            ByteBuf encoded = ctx.alloc().buffer(bytes.length);
            encoded.writeBytes(bytes);
            out.add(encoded);
        }
    }
}
```

### 7.2. Mỗi handler chỉ làm một nhiệm vụ

| Handler | Kiểu vào → ra | Hợp đồng |
| --- | --- | --- |
| `LengthFieldBasedFrameDecoder` | TCP fragments `ByteBuf → framed ByteBuf` | Không phát frame thiếu bytes, giới hạn kích thước |
| `RequestDecoder` | Framed `ByteBuf → Request` | UTF-8 strict, grammar rõ, loại bỏ input không hợp lệ |
| `BusinessHandler` | `Request → Response` | Xử lý command, không parse bytes |
| `ResponseEncoder` | `Response → payload ByteBuf` | UTF-8, giới hạn response |
| `LengthFieldPrepender` | `payload ByteBuf → length-prefixed ByteBuf` | Thêm header 4 byte đúng kích thước payload |

**Lưu ý về hướng:** Bảng liệt kê theo trách nhiệm; thứ tự của outbound handler trong pipeline được chọn để phù hợp với việc `BusinessHandler` gọi `ctx.writeAndFlush(...)`. Xem mục 8 để tránh mắc lỗi phổ biến này.

### 7.3. Vì sao không thêm `StringDecoder` rồi parse trong business handler?

Cách đó có thể hợp lý với giao thức cực đơn giản. Nhưng khi cần phiên bản message, opcode, request ID, validation và các loại DTO, protocol decoder riêng giúp:

- Centralize parsing và xử lý syntax lỗi.
- Unit test request hợp lệ/sai format độc lập với service.
- Không làm business handler phải biết byte order hay quy ước ngăn cách trường.
- Thay JSON/Protobuf/binary representation mà giữ lại phần lớn xử lý nghiệp vụ.
- Cho phép handler nghiệp vụ nhận một kiểu dữ liệu rõ ràng thay vì chuỗi tùy ý.

Ngược lại, **không tách thêm nhiều handler không cần thiết**. Mục tiêu là hợp đồng dễ hiểu, không phải số lượng class càng nhiều càng tốt.

### 7.4. Đặt giới hạn ở cả hai chiều

`MAX_PAYLOAD` chặn inbound frame lớn. Outbound `ResponseEncoder` cũng có kiểm tra kích thước. Trong production, còn cần giới hạn per-connection queue, số request đồng thời, thời gian chờ, rate limit và tổng direct memory. Hai giới hạn của một frame **không** bảo đảm hệ thống an toàn khi có rất nhiều frame/kết nối cùng lúc.

## 8. Thứ tự pipeline: inbound xuôi, outbound ngược

Pipeline được tạo theo thứ tự:

```text
HEAD
  |
  v
[frameDecoder]     inbound: byte stream -> frame ByteBuf
  |
  v
[requestDecoder]   inbound: frame ByteBuf -> Request
  |
  v
[frameEncoder]     outbound: thêm 4-byte length vào payload
  |
  v
[responseEncoder]  outbound: Response -> payload ByteBuf
  |
  v
[business]         inbound: Request -> quyết định Response
  |
  v
TAIL
```

Khi Netty nhận request, các inbound handlers được tìm theo hướng **HEAD → TAIL**. Outbound từ `business` với `ctx.writeAndFlush(Response)` sẽ đi ngược qua các outbound handlers **nằm phía trước business context**:

```mermaid
sequenceDiagram
    participant T as TCP Transport
    participant F as frameDecoder
    participant D as requestDecoder
    participant B as business
    participant E as responseEncoder
    participant L as frameEncoder

    T->>F: byte stream
    F->>D: framed ByteBuf
    D->>B: Request
    B->>E: ctx.writeAndFlush(Response)
    E->>L: UTF-8 ByteBuf
    L->>T: 4-byte length + payload
```

**Tại sao `frameEncoder` đứng trước `responseEncoder` trong thứ tự `addLast`?** Vì outbound chạy theo chiều ngược. Response phải được mã hóa **trước**, rồi frame encoder mới tính số byte và thêm header. Nếu đảo sai thứ tự, length encoder có thể nhận `Response` chưa được mã hóa hoặc tạo wire bytes không hợp lệ.

### `ctx.writeAndFlush` khác `ctx.channel().writeAndFlush`

- `ctx.writeAndFlush(msg)` tìm outbound handlers bắt đầu **trước context hiện tại**.
- `ctx.channel().writeAndFlush(msg)` bắt đầu từ **TAIL của toàn pipeline**.
- Nếu đặt encoder sau `business` và chỉ gọi `ctx.writeAndFlush`, encoder đó có thể bị bỏ qua.
- Đừng thay đổi điểm phát write khi chưa xem lại thứ tự handler và inbound/outbound flow.

Một handler inbound-only được Netty bỏ qua khi tìm outbound handler phù hợp; vì thế `frameDecoder` không phải bộ mã hóa ở chiều gửi.

## 9. Minh họa từng bước cho request PING

Client gửi:

```text
00 00 00 04 50 49 4E 47
```

Luồng xử lý:

1. **Transport:** ByteBuf có thể chứa cả frame, hoặc mới có một vài byte.
2. **Framing:** `LengthFieldBasedFrameDecoder` chờ đủ 4 byte header + 4 byte body, bỏ header và phát `ByteBuf` có bytes `50 49 4E 47`.
3. **Protocol decode:** `RequestDecoder` kiểm tra UTF-8, nhận `"PING"`, phát `Request(Kind.PING, "")`.
4. **Business:** `CommandService.handle` trả `Response("PONG")`; handler không gọi `fireChannelRead` vì request đã tiêu thụ.
5. **Protocol encode:** `ResponseEncoder` tạo `ByteBuf` UTF-8 `50 4F 4E 47`.
6. **Frame encode:** `LengthFieldPrepender(4)` thêm header `00 00 00 04`.
7. **Transport:** Netty đưa bytes vào outbound pipeline/socket để gửi.

**Không có bảo đảm** một frame tương ứng một TCP packet, một kernel `read`, một lần `channelRead` hoặc một syscall `write`. Framing che sự phân mảnh đó khỏi protocol/business logic.

### Ví dụ Unicode

Với `ECHO:xin chào`, bytes UTF-8 của các chữ có dấu dài hơn số ký tự hiển thị. Encoder dùng `getBytes(StandardCharsets.UTF_8)` trước khi thêm length prefix, vì vậy byte count đúng. Client phải dùng cùng charset, thứ tự byte của header và framing specification.

## 10. Kiểm thử từng tầng bằng EmbeddedChannel

`EmbeddedChannel` cho phép chạy handler/pipeline trong bộ nhớ, không mở socket thật. Có thể xây test cho từng tầng hoặc test tích hợp logic cả pipeline; hai loại test có mục tiêu khác nhau.

### 10.1. Test full pipeline: frame bị chia thành hai mảnh

Ví dụ JUnit Jupiter, đặt cùng package với `LayeredCommandServer`:

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import static org.junit.jupiter.api.Assertions.*;

class LayeredCommandServerTest {
    @Test
    void fragmentedPingIsDecodedAndReencoded() {
        EmbeddedChannel ch = new EmbeddedChannel();
        LayeredCommandServer.installPipeline(ch.pipeline());

        try {
            // Hai byte đầu tiên của 4-byte length.
            ch.writeInbound(Unpooled.wrappedBuffer(
                new byte[]{0, 0}));
            assertNull(ch.readOutbound());

            // Hai byte length còn lại + payload "PING".
            ch.writeInbound(Unpooled.wrappedBuffer(
                new byte[]{0, 4, 'P', 'I', 'N', 'G'}));

            ByteBuf response = ch.readOutbound();
            try {
                assertNotNull(response);
                assertEquals(4, response.readInt());
                assertEquals("PONG",
                    response.toString(StandardCharsets.UTF_8));
            } finally {
                if (response != null) {
                    response.release();
                }
            }

            assertNull(ch.readInbound());
            assertNull(ch.readOutbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

Test chứng minh framing chưa phát message khi header chưa đủ, decoder tạo request khi đủ bytes và response được mã hóa/định khung đúng. Test không phụ thuộc packetization của TCP thật.

### 10.2. Test business riêng, không cần socket hoặc codec

Vì `BusinessHandler` nhận `Request` đã có kiểu, ta có thể tạo `EmbeddedChannel` chỉ chứa handler đó:

```java
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class BusinessHandlerTest {
    @Test
    void typedRequestProducesTypedResponse() {
        EmbeddedChannel ch = new EmbeddedChannel(
            new LayeredCommandServer.BusinessHandler(
                new LayeredCommandServer.CommandService())
        );

        try {
            ch.writeInbound(new LayeredCommandServer.Request(
                LayeredCommandServer.Kind.PING, ""));

            LayeredCommandServer.Response response = ch.readOutbound();
            assertNotNull(response);
            assertEquals("PONG", response.payload);
            assertNull(ch.readInbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

Test này không chứa frame decoder hay response encoder: nó kiểm tra **business contract** đơn thuần. Nếu đổi wire format từ length-prefix sang newline, test business vẫn nên giữ nguyên.

### 10.3. Test hai frame gộp trong một buffer

Một client có thể gửi hai message nối nhau mà server nhận chúng trong một `ByteBuf`. Ví dụ payload `PING` nối `ECHO:hi`:

```text
00 00 00 04 50 49 4E 47
00 00 00 07 45 43 48 4F 3A 68 69
```

Các bước test:

1. Tạo một `ByteBuf` chứa cả hai frame, gửi bằng một `writeInbound(...)`.
2. Xác nhận có hai response outbound, thứ tự đúng khi service là đồng bộ: `PONG` và `ECHO:hi`.
3. Đọc header length và nội dung từ mỗi buffer.
4. Release mọi `ByteBuf` lấy qua `readOutbound()`.
5. Với payload dài hơn max, xác nhận decoder phát exception và chính sách đóng Channel phù hợp.

**Không có quan hệ một-lần-`writeInbound` bằng một-message**. Các decoder có thể phát nhiều message trong một lần xử lý inbound.

### 10.4. Test protocol decoder độc lập

Một `EmbeddedChannel` chỉ có `RequestDecoder` có thể nhận `ByteBuf` payload:

```java
EmbeddedChannel decoder = new EmbeddedChannel(
    new LayeredCommandServer.RequestDecoder());

try {
    decoder.writeInbound(
        Unpooled.copiedBuffer("ECHO:hi", StandardCharsets.UTF_8));

    LayeredCommandServer.Request request = decoder.readInbound();
    assertNotNull(request);
    assertEquals(LayeredCommandServer.Kind.ECHO, request.kind);
    assertEquals("hi", request.text);
} finally {
    decoder.finishAndReleaseAll();
}
```

Kiểm thử các nhánh invalid UTF-8, syntax sai và chuỗi `ECHO:` trống; lỗi format nên được kiểm tra riêng với lỗi service.

### EmbeddedChannel không kiểm tra được gì?

- Không dùng socket TCP thật, không mô phỏng đầy đủ `Selector`/epoll/kqueue và khả năng chia packet từ kernel.
- Không chứng minh TLS handshake, certificate verification hoặc socket send/receive buffers hoạt động đúng.
- Không đo p95/p99 latency, throughput, memory pressure hoặc backpressure thực tế với slow client.
- Không kiểm tra chính sách shutdown listener và các kết nối khác sau lỗi một child.

Vì vậy thêm **integration test** với server/client TCP thật để kiểm tra wire compatibility, half-close, timeout, slow consumer, TLS và concurrency.

## 11. Ownership của ByteBuf tại ranh giới các handler

Trong Netty, `ByteBuf` thường dùng **reference counting**. Việc phân tách handler giúp nhìn rõ **khi nào quyền sở hữu dữ liệu đổi tầng**.

### 11.1. Ở chiều inbound

- Transport đưa buffer vào pipeline.
- `LengthFieldBasedFrameDecoder` tích lũy/tách frame và quản lý các buffer nội bộ theo API Netty.
- `RequestDecoder extends MessageToMessageDecoder<ByteBuf>` nhận một payload `ByteBuf` hoàn chỉnh. Với message phù hợp, base class quản lý giải phóng đầu vào sau khi `decode` kết thúc; decoder phát `Request` mới qua `out`.
- `BusinessHandler extends SimpleChannelInboundHandler<Request>` tiêu thụ `Request`. `Request` không phải `ReferenceCounted` nên không có `release()`.
- Business service được truyền DTO, không giữ `ByteBuf`.

Không làm việc này trong decoder:

```java
@Override
protected void decode(ChannelHandlerContext ctx,
                      ByteBuf frame,
                      List<Object> out) {
    out.add(parse(frame));
    frame.release(); // SAI nếu base MessageToMessageDecoder đã sở hữu việc release.
}
```

Điều đó có thể gây **double release**. Ngược lại, một handler tự viết kế thừa `ChannelInboundHandlerAdapter` mà tiêu thụ `ByteBuf` không forward phải tự quản lý release.

### 11.2. Ở chiều outbound

- `BusinessHandler` tạo `Response` object và gọi `ctx.writeAndFlush(response)`.
- `ResponseEncoder` tạo `ByteBuf` payload và thêm vào `out`.
- `LengthFieldPrepender` tạo/bọc frame mang length prefix; Netty transport tiếp nhận buffer để ghi.
- Khi message outbound được bàn giao thành công, không tự release thêm vùng nhớ mà Netty đã nhận ownership. Nếu bạn giữ reference cho xử lý async, hợp đồng ownership phải được xác định riêng.

Nhớ rằng **write future hoàn tất không phải ACK tầng nghiệp vụ**: nó không chứng minh bên nhận đã xử lý request.

### 11.3. Bảng quản lý tài nguyên

| Trường hợp | Quy tắc |
| --- | --- |
| Observer chỉ nhìn `ByteBuf` rồi `fireChannelRead(msg)` | Không release; chuyển ownership cho handler sau |
| `MessageToMessageDecoder<ByteBuf>` tiêu thụ input | Để base class quản lý release của message được chấp nhận |
| `SimpleChannelInboundHandler<ByteBuf>` mặc định | Auto-release sau `channelRead0`, không forward buffer chưa retain |
| Handler giữ `ByteBuf` để gọi worker async | Copy dữ liệu hoặc retain/release đúng số lần |
| Tạo outbound `ByteBuf` rồi chuyển qua `out`/`ctx.write` | Không release sau khi đã bàn giao; xử lý lỗi trước bàn giao |
| Decoder cần giữ byte chưa đủ frame | Dùng decoder tích lũy có giới hạn, xử lý close/error đúng cách |

### Dữ liệu dùng chung giữa nhiều thread

Ví dụ nếu business xử lý chậm trên executor khác, **đừng truyền payload ByteBuf từ decoder đã auto-release vào worker**. Thay vào đó, decoder phát `Request` độc lập (chuỗi immutable, enum...) để worker xử lý. Với payload nhị phân lớn, có thể dùng ownership bằng `retain()`/`retainedDuplicate()` nhưng phải release cả nhánh thành công, lỗi, executor từ chối, timeout và Channel đóng.

## 12. Phân loại lỗi theo tầng và chính sách phản hồi

Không nên xử lý mọi exception theo một cách trong toàn pipeline. Hãy xác định lỗi xuất phát ở đâu, có thể trả lỗi protocol hay phải đóng kết nối.

| Tầng | Ví dụ lỗi | Hành vi gợi ý |
| --- | --- | --- |
| Framing | `TooLongFrameException`, header length sai | Ghi metric, từ chối/đóng child để tránh lệch stream |
| Protocol decode | Malformed UTF-8, thiếu field, opcode không hỗ trợ | Trả lỗi syntax nếu protocol định nghĩa và trạng thái còn đồng bộ; nếu không, đóng child |
| Business validation | Không có quyền, tham số hợp lệ về format nhưng sai domain | Trả `Response` lỗi typed, không phá cấu trúc stream |
| Dependency | Timeout, DB lỗi, service không khả dụng | Timeout có giới hạn, error response hoặc circuit breaker |
| Protocol encode | Response vượt kích thước/không serialize được | Ghi lỗi, quyết định đóng hoặc thay đổi message lỗi an toàn |
| Transport | Connection reset, socket đóng, write thất bại | Cleanup per-Channel và resource |
| Security/TLS | Handshake thất bại, peer không được tin cậy | Đóng connection, không xử lý plaintext application request |

Trong demo mục 7, `BusinessHandler.exceptionCaught` đóng child nếu exception lan đến đó: đủ cho minh họa, **không phải error policy production**. Ví dụ production cần đo và map lỗi, xác định khi nào có thể tiếp tục với frame tiếp theo, giới hạn thông tin lỗi gửi cho client và tránh lộ nội dung nội bộ.

### Vì sao syntax error và business error nên khác nhau?

Một request `ECHO:hello` có cú pháp hợp lệ nhưng user chưa xác thực là **domain/security error**. Protocol decoder vẫn phải tạo `Request` để auth/business layer quyết định quyền. Ngược lại, các byte không decode được UTF-8 là lỗi wire representation; business handler không có dữ liệu đủ đáng tin cậy để xử lý.

### Không nuốt exception ngoài chủ đích

Một handler chỉ quan sát nên `ctx.fireExceptionCaught(cause)` để handler quản lý lỗi phía sau có cơ hội xử lý. Một terminal handler đã đóng Channel có thể không forward nếu lỗi đã được xử lý. Đừng log cùng exception ở mọi handler gây trùng metric và chậm EventLoop.

## 13. Thiết kế stateful protocol mà không làm bẩn business

Giao thức thực tế có thể có handshake, phiên bản, authentication hoặc session state:

```text
CONNECTED
  ↓ handshake/version
NEGOTIATED
  ↓ authentication
AUTHENTICATED
  ↓ command requests
ACTIVE
  ↓ close/timeout
CLOSED
```

Phân chia trách nhiệm hợp lý:

- **Framing handler:** vẫn chỉ lấy frame hoàn chỉnh, không biết user đã authenticated chưa.
- **Protocol/session handler:** hiểu message type, trạng thái phiên, request ID, thứ tự message và handshake. Có thể từ chối lệnh trước khi auth.
- **Business service:** áp dụng quyền và quy tắc domain, truy xuất tài nguyên theo user/tenant.
- **Transport:** giữ connection, EventLoop, read/write.

Session state cần thuộc về **từng Channel hoặc một đối tượng phiên được quản lý rõ ràng**. Một handler có field `authenticated` không nên được chia sẻ giữa nhiều Channel trừ khi cách dùng state được thiết kế đặc biệt.

### `@Sharable` không phải công cụ chữa mọi vấn đề

- `ByteToMessageDecoder`/framing decoder thường **có state tích lũy**, hãy tạo mới cho mỗi Channel.
- Protocol decoder có state phiên cũng phải độc lập theo Channel.
- Stateless encoder/service có thể được chia sẻ nếu thực sự thread-safe và Netty handler cho phép reuse, nhưng **đừng đánh dấu `@Sharable` cho handler có mutable per-connection state**.
- `ChannelInitializer` thường tạo handler mới trong `initChannel` cho mỗi child.

### Phạm vi của handler và scope của service

Một business service stateless có thể được dùng chung cho nhiều Channel. Handler điều phối per-Channel có thể giữ metadata phiên. Phân tách này vừa giảm coupling vừa tránh lẫn state của các client.

## 14. Khi nghiệp vụ bất đồng bộ: vẫn giữ ba tầng tách rời

Giả sử một request cần gọi database. Cách tổ chức:

```mermaid
sequenceDiagram
    participant C as Client TCP
    participant F as Frame decoder
    participant D as Protocol decoder
    participant H as Business handler / EventLoop
    participant W as Business executor/service
    participant E as Protocol + frame encoders

    C->>F: TCP bytes
    F->>D: Complete frame ByteBuf
    D->>H: Request DTO
    H->>W: Submit bounded async work
    Note over H: EventLoop quay lại I/O khác
    W-->>H: Post completion về executor sở hữu Channel
    H->>H: Kiểm tra active/session/deadline
    H->>E: ctx.writeAndFlush(Response)
    E-->>C: Length-prefixed TCP bytes
```

Các nguyên tắc:

1. Decode request thành DTO độc lập trước khi rời EventLoop; không giữ ByteBuf đã bị decoder release.
2. Giới hạn `businessExecutor`/in-flight requests; không tạo queue vô hạn.
3. Callback nghiệp vụ có thể chạy trên thread khác, không tự suy rằng nó chạy trên EventLoop.
4. Gửi bước cập nhật state và write về executor phù hợp; `ctx.executor()` thường là EventLoop nếu handler không có custom `EventExecutorGroup`.
5. Kiểm tra Channel vẫn active và request chưa timeout/cancel trước khi ghi.
6. Hai request xử lý song song có thể **trả kết quả ngược thứ tự nhận**. Nếu protocol yêu cầu ordering, cần serial execution, request ID hoặc reorder buffer có giới hạn.
7. `Channel.isWritable()`/`channelWritabilityChanged` cung cấp tín hiệu outbound backpressure, không thay cho giới hạn queue nghiệp vụ.
8. Các lỗi async nên được đổi thành **Response lỗi typed** hoặc được xử lý theo chính sách riêng, không đưa exception tùy ý qua encoder như message hợp lệ.

**Đừng đưa thao tác blocking sang `EventLoop.execute(...)`**; phương thức đó chỉ đặt việc vào chính EventLoop. Công việc blocking phải ở executor khác hoặc dùng API thật sự bất đồng bộ.

## 15. TLS, UDP và khả năng tái sử dụng các tầng

### 15.1. TLS trên TCP

Khi bổ sung TLS, `SslHandler` thường đứng trước framing decoder trong inbound:

```text
HEAD
  → SslHandler
  → frameDecoder
  → requestDecoder
  → frameEncoder
  → responseEncoder
  → business
TAIL
```

Inbound: **ciphertext → TLS plaintext bytes → frame → Request → business**. Outbound đi ngược: **Response → payload bytes → length prefix → SslHandler mã hóa → socket**.

TLS có handshake, records và thêm overhead; nó **không thay thế application framing**. Không parse command từ encrypted bytes. Cần cấu hình `SslContext`, chứng chỉ/khóa, handshake timeout và chỉ xử lý lệnh yêu cầu bảo mật sau khi handshake hợp lệ.

Với `SslHandler`, các kỹ thuật truyền file zero-copy kiểu plaintext `sendfile` có thể không áp dụng nguyên vẹn. Số bytes TLS trên wire cũng khác độ dài payload ứng dụng.

### 15.2. UDP không cần framing TCP giống hệt

UDP giữ **ranh giới datagram** tại transport. Netty `DatagramChannel` thường đưa inbound `DatagramPacket` chứa payload và sender/recipient; không sinh child TCP `SocketChannel` cho mỗi peer.

Có thể tái sử dụng:

- Model `Request`/`Response`;
- Logic `CommandService`;
- Một phần protocol parsing/serialization nếu datagram payload trùng wire format.

Thường phải thay:

- Transport/`Bootstrap` và codec bóc `DatagramPacket`;
- Cách định tuyến response tới địa chỉ client;
- Chính sách kích thước packet, mất gói, trùng/đảo thứ tự, timeout/retry.

Không copy nguyên `LengthFieldBasedFrameDecoder` của TCP vào UDP rồi mặc định một datagram sẽ được ghép tiếp với datagram sau. Nếu một protocol UDP tự định nghĩa header length, đó là kiểm tra cấu trúc trong **từng datagram**, không phải cơ chế ghép TCP stream.

## 16. Backpressure: ba tầng không giải quyết được overload nếu thiếu hạn mức

Giữ framing/protocol/business tách nhau giúp đặt giới hạn đúng chỗ:

```mermaid
flowchart LR
    K["TCP kernel receive buffer"] --> F["Framing: max frame"]
    F --> P["Protocol: valid request"]
    P --> Q["Business: bounded in-flight/queue"]
    Q --> O["Outbound: Channel watermarks"]
    O --> S["TCP kernel send buffer / slow peer"]
```

| Điểm nghẽn | Chỉ số/giới hạn thích hợp |
| --- | --- |
| Frame lớn | `maxFrameLength`, timeout đọc frame |
| Quá nhiều request hợp lệ | Max in-flight theo Channel/user, bounded executor |
| Parse tốn CPU | Frame/field caps, codec metrics, CPU profiler |
| Service chậm | Deadline, queue time, circuit breaker, thread pool giới hạn |
| Client đọc response chậm | `isWritable()`, `WRITE_BUFFER_WATER_MARK`, giới hạn producer |
| Quá nhiều TCP clients | Connection limits, idle timeout, accept rate controls |
| Direct memory tăng | ByteBuf ownership, pooled allocator metrics, leak detection |

`AUTO_READ=false` có thể được dùng để tạm dừng yêu cầu đọc từ child Channel khi hết capacity, nhưng **không bảo đảm mỗi lần `read()` chỉ đưa một message**. Một read cycle có thể phát nhiều frame; cần kiểm soát tại message boundary và không được quên bật đọc lại. Với protocol cần thêm byte để hoàn thành frame hoặc TLS handshake, chính sách pause phải tránh tự gây deadlock.

## 17. Quy trình thiết kế một handler mới

Trước khi viết class, hãy trả lời:

1. **Đầu vào là gì?** `ByteBuf` fragment, framed `ByteBuf`, DTO hay event khác?
2. **Đầu ra là gì?** Message forwarded nguyên trạng, message mới, side effect hay response?
3. **Handler là inbound, outbound hay duplex?** Đường đi thực sự qua context nào?
4. **Ai sở hữu dữ liệu?** Auto-release, retain, copy, release khi lỗi?
5. **Có state từng Channel?** Nếu có, tạo instance riêng hay quản lý `Channel.attr` phù hợp?
6. **Có làm việc blocking không?** Nếu có, tách service/worker ra EventLoop.
7. **Có giới hạn dữ liệu và queue không?** Max frame, max field, in-flight, pending writes.
8. **Lỗi đi đâu?** Frame error, syntax error, business error, connection error có cùng chính sách không?
9. **Có thể kiểm thử bằng `EmbeddedChannel` riêng không?** Input/output contract có đủ rõ?
10. **Có bị phụ thuộc vào transport không?** Nếu đổi NIO sang epoll, hoặc TCP sang UDP, tầng nào phải sửa?

### Một ví dụ cấu trúc package theo trách nhiệm

```text
com.example.network
  ├── bootstrap/
  │   └── ServerLauncher.java          # ServerBootstrap, EventLoop, bind
  ├── framing/
  │   └── FramingConfiguration.java    # frame decoder, prepender
  ├── protocol/
  │   ├── Request.java
  │   ├── Response.java
  │   ├── RequestDecoder.java
  │   └── ResponseEncoder.java
  ├── application/
  │   ├── CommandHandler.java          # glue Netty ↔ service
  │   └── CommandService.java          # xử lý nghiệp vụ
  └── tests/
      ├── FramingTest.java
      ├── ProtocolCodecTest.java
      ├── BusinessHandlerTest.java
      └── TcpIntegrationTest.java
```

Đây là cấu trúc gợi ý, không phải yêu cầu số package cố định. Điều quan trọng là **logic nghiệp vụ không import Netty** nếu không thật sự cần, còn framing không import service nghiệp vụ.

## 18. Các lỗi thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Gộp đọc TCP, parse request và gọi DB trong `channelRead` | Khó test, lỗi partial read, block EventLoop | Tách framing → protocol → business |
| Coi mỗi `channelRead` là một request | TCP có thể chia/gộp bytes | Dùng frame decoder có giới hạn |
| Decoder quyết định user có được phép hay không | Coupling protocol với domain | Chuyển authorization sang session/business |
| Business tự tính header length bằng `String.length()` | Sai length với Unicode | Serialize thành bytes trước khi framing outbound |
| Đặt `LengthFieldPrepender` sau `ResponseEncoder` nhưng gọi `ctx.writeAndFlush` từ business không đúng vị trí | Sai thứ tự xử lý outbound hoặc bỏ qua encoder | Vẽ chiều TAIL→HEAD và đặt encoder phù hợp |
| Quên `ctx.fireChannelRead(msg)` ở observer | Handler sau không nhận message | Forward nếu chỉ quan sát |
| Forward buffer đã release | `IllegalReferenceCountException`/use-after-release | Nắm ownership và auto-release |
| Tự release trong `MessageToMessageDecoder` rồi để base release thêm | Double release | Tuân thủ hợp đồng decoder |
| Dùng chung một stateful frame decoder cho nhiều Channel | Trộn/corrupt stream hoặc Netty từ chối handler | Tạo instance mới theo Channel |
| Gọi JDBC blocking trên EventLoop | Mọi Channel cùng EventLoop có thể trễ | Async I/O hoặc bounded offload |
| Chỉ giới hạn frame, không giới hạn số request | Queue/service bị quá tải | In-flight limit, bounded queue, timeout |
| Dùng `EmbeddedChannel` làm bằng chứng kernel TCP đúng | Chưa test I/O socket, TLS, flow control | Thêm integration test |
| Bỏ qua malformed UTF-8 | Command bị thay ký tự, khác kỳ vọng protocol | CharsetDecoder strict nếu wire contract yêu cầu |
| Response ghi thành công được hiểu peer đã xử lý | Xác nhận nghiệp vụ sai | Application ACK/request ID nếu cần |

## 19. Bài tập thực hành

### Bài A — Vẽ lại luồng PING

Với bytes `00 00 00 04 50 49 4E 47`, hãy ghi kiểu dữ liệu và nội dung ở từng bước:

1. Sau TCP transport;
2. Sau `LengthFieldBasedFrameDecoder`;
3. Sau `RequestDecoder`;
4. Sau `CommandService`;
5. Sau `ResponseEncoder`;
6. Sau `LengthFieldPrepender`.

Giải thích vì sao kết quả giống nhau nếu TCP chia header và body thành bốn lần đọc.

### Bài B — Thêm phiên bản giao thức

Thay payload thành `v1|PING` hoặc `v1|ECHO:<text>`. Chỉ rõ:

- Framing có cần sửa không?
- Protocol decoder và encoder cần thay gì?
- Business service có cần biết chuỗi `v1|` không?
- Khi client gửi `v2` chưa hỗ trợ, nên trả lỗi hay đóng kết nối theo hợp đồng nào?

Viết test cho request đúng phiên bản và request có version lạ.

### Bài C — So sánh thay đổi wire format

Đổi length-prefix sang newline-delimited protocol (có cơ chế escape khi payload chứa newline). Giữ `Request`/`Response` và `CommandService` càng độc lập càng tốt. Xác định chính xác những test nào phải sửa và test nào vẫn xanh.

### Bài D — Phân loại lỗi

Thiết kế kiểm thử cho:

- Header khai báo payload vượt 8 KiB;
- Payload có byte UTF-8 invalid;
- Payload `WHAT` sai grammar;
- `ECHO:` với text rỗng nhưng hợp lệ;
- Service trả lỗi domain;
- Client đóng kết nối trước khi response ghi xong.

Xem từng lỗi đi qua handler nào và ai chịu trách nhiệm cleanup.

### Bài E — Thêm executor nghiệp vụ có giới hạn

Giả sử `CommandService` gọi database blocking. Tách sang executor có tối đa `N` job đang chạy và queue dài `M`; callback kết quả phải quay về executor sở hữu Channel. Viết test worker hoàn thành ngược thứ tự, executor từ chối task và client đóng trước khi job kết thúc.

### Câu hỏi tự đánh giá

1. Framing handler làm gì mà protocol decoder không nên làm?
2. Protocol validation và business validation khác nhau như thế nào?
3. Vì sao phải dùng `LengthFieldBasedFrameDecoder` trước `MessageToMessageDecoder<ByteBuf>`?
4. Độ dài message trong header nên tính từ `String.length()` hay số byte UTF-8?
5. Khi `BusinessHandler` gọi `ctx.writeAndFlush(Response)`, hai outbound handlers nào chạy và theo thứ tự gì?
6. `MessageToMessageDecoder<ByteBuf>` quản lý release input thế nào?
7. Vì sao decoder có state không nên chia sẻ giữa nhiều child Channel?
8. Khi business gọi service chặn 200 ms, tại sao nhiều Channel cùng EventLoop chịu ảnh hưởng?
9. Lỗi command chưa được cấp quyền thuộc framing, protocol hay business?
10. Vì sao có thể test business với `EmbeddedChannel` mà không cần codec?
11. Khi thêm TLS, `SslHandler` nên đứng ở đâu?
12. Điều gì đổi khi chuyển từ TCP sang UDP nhưng muốn giữ logic lệnh `PING/ECHO`?
13. Khi peer đọc chậm, cần giới hạn hàng đợi nào ngoài frame length?
14. Nếu hai request hoàn tất ngoài thứ tự, thiết kế protocol cần gì?

## 20. Ghi nhớ

**Tầng định khung** biến byte stream TCP thành các frame hoàn chỉnh và giới hạn kích thước; **tầng giao thức** kiểm tra wire format, chuyển frame ↔ request/response có kiểu; **tầng nghiệp vụ** áp dụng ý nghĩa của command và tạo kết quả mà không cần biết `ByteBuf` hay TCP packet. Trong Netty, inbound đi **HEAD → TAIL**, còn outbound từ `ctx.writeAndFlush` đi **ngược về HEAD**: vì vậy encoder phải được bố trí theo đúng đường đi. Ranh giới rõ ràng giúp test từng tầng bằng `EmbeddedChannel`, bảo vệ ownership của `ByteBuf`, cô lập lỗi format với lỗi domain và thay đổi transport/codec ít ảnh hưởng nghiệp vụ. Khi triển khai thật còn cần TLS, hạn mức request/backpressure, timeout, shutdown và tránh chặn EventLoop.

