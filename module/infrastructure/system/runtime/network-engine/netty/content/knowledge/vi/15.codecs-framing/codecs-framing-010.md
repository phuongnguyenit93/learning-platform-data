# MessageToByteEncoder và dựng thông điệp outbound

> **Chương:** Codec và định khung  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — xây dựng client/server mạng bất đồng bộ với Netty, hiểu EventLoop, Channel, pipeline handler, codec và các transport TCP/UDP; quản lý ByteBuf, reference counting, backpressure, TLS, kiểm thử EmbeddedChannel và tránh chặn EventLoop.

Một business handler Netty thường làm việc với object có kiểu như `Response`, `CommandResult` hoặc `Event`. Transport TCP lại chỉ gửi byte. Giữa hai thế giới đó cần một bước **encode outbound**: chuyển object thành một chuỗi byte theo wire protocol, thêm trường version/opcode/request ID, xác định độ dài và chuyển buffer tới transport.

`MessageToByteEncoder<I>` là base class của Netty dành cho nhiệm vụ này. Handler nhận một message thuộc kiểu `I`, ghi bytes vào `ByteBuf out` do Netty cấp, rồi để framework chuyển buffer đó tiếp tục qua pipeline. Base class còn quản lý các phần quan trọng của vòng đời message và buffer; vì vậy encoder thường chỉ cần tập trung vào **định dạng byte chính xác**.

Bài này xây dựng một encoder length-prefix cho response TCP, phân tích chiều outbound của `ChannelPipeline`, cách tính độ dài UTF-8, quyền sở hữu `ByteBuf`, xử lý lỗi qua `ChannelPromise` và kiểm thử bằng `EmbeddedChannel`.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vai trò của `MessageToByteEncoder<I>` và phương thức `encode(ctx,msg,out)`.
2. Phân biệt encoder tạo một `ByteBuf` với `MessageToMessageEncoder` tạo một hoặc nhiều message.
3. Viết encoder cho DTO bất biến, header, opcode, request ID và payload.
4. Tính length theo **số byte thực tế**, đặc biệt với UTF-8, không dùng `String.length()`.
5. Đặt encoder đúng vị trí trong pipeline khi outbound đi từ TAIL về HEAD.
6. Hiểu vì sao `encode` chỉ ghi vào `out`, không tự gọi `ctx.write` hoặc tự release buffer output.
7. Nắm ownership: base encoder xử lý input được chấp nhận; buffer output được chuyển cho outbound pipeline.
8. Xử lý validation, giới hạn kích thước, encode failure và kết quả `ChannelPromise`.
9. Kết hợp encoder với `LengthFieldPrepender` mà không thêm length prefix hai lần.
10. Kiểm thử byte order, format, Unicode, message không đúng kiểu và lỗi encode bằng `EmbeddedChannel`.
11. Hiểu ảnh hưởng của TLS, UDP, backpressure, direct memory và EventLoop đến outbound encoding.

## 2. Vị trí của encoder trong kiến trúc Netty

Business handler nên tạo response ở mức ứng dụng:

```java
Response response = new Response(42, "PONG");
ctx.writeAndFlush(response);
```

Transport không biết `Response` là gì. `MessageToByteEncoder<Response>` chuyển nó thành bytes; sau đó các handler khác có thể đóng gói frame, mã hóa TLS hoặc quan sát dữ liệu trước khi socket gửi.

```mermaid
flowchart LR
    A["Business handler<br/>Response object"] --> B["MessageToByteEncoder<br/>Response → ByteBuf"]
    B --> C["Framing / length prefix"]
    C --> D["TLS SslHandler"]
    D --> E["TCP transport"]
```

Một encoder outbound là một `ChannelOutboundHandler`. Khi business gọi `ctx.writeAndFlush(response)`, Netty đi ngược qua các handler outbound nằm **trước context gọi write**. Đây là lý do thứ tự thêm handler có vẻ ngược với thứ tự thực thi khi gửi.

### Ranh giới trách nhiệm

| Thành phần | Nhận | Tạo | Trách nhiệm |
| --- | --- | --- | --- |
| Business handler | Request/DTO | Response/DTO | Quyết định nội dung phản hồi |
| `MessageToByteEncoder` | Object có kiểu | Một ByteBuf | Serialize object thành bytes |
| Framing encoder | Payload ByteBuf | Wire frame | Thêm length/delimiter/header transport-level |
| `SslHandler` | Plaintext ByteBuf | TLS records | Mã hóa/giải mã TLS |
| Transport | ByteBuf | I/O result | Ghi bytes qua socket/datagram |

Không đưa logic nghiệp vụ như kiểm tra quyền user hoặc truy vấn database vào `encode`. Encoder phải có thể được kiểm thử độc lập bằng một object và kết quả bytes mong đợi.

## 3. `MessageToByteEncoder<I>` làm gì?

`MessageToByteEncoder<I>` kế thừa cơ chế outbound handler của Netty. Base class thực hiện các bước khái quát:

1. Kiểm tra message outbound có được encoder chấp nhận theo kiểu `I` hay không.
2. Nếu không khớp kiểu, chuyển message qua handler outbound tiếp theo.
3. Nếu khớp, cấp một `ByteBuf` output từ allocator.
4. Gọi `encode(ctx, msg, out)` để encoder ghi bytes.
5. Khi encode hoàn tất, chuyển output buffer tới handler outbound tiếp theo cùng promise của write.
6. Nếu encode thất bại, giải phóng buffer output chưa bàn giao và báo lỗi cho promise.
7. Quản lý release input message đã được encoder chấp nhận theo hợp đồng của base class.

Phần cốt lõi mà bạn override:

```java
@Override
protected void encode(ChannelHandlerContext ctx,
                      MyMessage msg,
                      ByteBuf out) throws Exception {
    // Ghi wire bytes vào out.
}
```

### Không có `List<Object> out`

Đây là khác biệt quan trọng với `MessageToMessageEncoder<I>`:

| Base class | Chữ ký encode | Kết quả |
| --- | --- | --- |
| `MessageToByteEncoder<I>` | `encode(ctx,msg,ByteBuf out)` | Ghi bytes vào một ByteBuf |
| `MessageToMessageEncoder<I>` | `encode(ctx,msg,List<Object> out)` | Phát một hoặc nhiều outbound message |

Dùng `MessageToByteEncoder` khi message được serialize thành **một chuỗi bytes liên tục**. Dùng `MessageToMessageEncoder` khi cần tạo nhiều message outbound, hoặc chuyển object sang kiểu message khác mà không nhất thiết tự ghi vào một buffer.

### Encoder chỉ xử lý chiều outbound

`MessageToByteEncoder` không phải inbound decoder. Khi pipeline nhận bytes từ socket, handler này bị bỏ qua trong quá trình tìm inbound handler. Phía inbound cần `ByteToMessageDecoder`, `MessageToMessageDecoder` hoặc decoder phù hợp với wire protocol.

## 4. Wire protocol thực hành: length-prefix và response có kiểu

Ta định nghĩa một response TCP có cấu trúc:

```text
+----------------------+------------------------------------------+
| 4-byte body length   | Body                                     |
| big-endian           |                                          |
+----------------------+------------------------------------------+
                       | 1 byte | 1 byte | 4 bytes | N bytes |
                       | version| opcode | requestId| payload |
```

Quy tắc:

- Prefix là số nguyên 4 byte **big-endian**, mô tả số byte của body và không tính chính prefix.
- Body có header cố định 6 byte: version 1 byte, opcode 1 byte, request ID 4 byte.
- Payload là UTF-8.
- Tổng body không vượt quá 8192 byte.
- Version hiện tại là `1`.
- Opcode `0x02` biểu thị response PONG; `0x7F` biểu thị response lỗi/không hỗ trợ trong ví dụ.
- Request ID được giữ để client ghép response với request tương ứng.

Ví dụ response `PONG` với request ID 42:

```text
00 00 00 0A    ← body length = 10 bytes
01             ← version = 1
02             ← opcode = PONG
00 00 00 2A    ← requestId = 42
50 4F 4E 47    ← UTF-8 "PONG"
```

Body length là `1 + 1 + 4 + 4 = 10` bytes. Toàn bộ wire frame dài 14 byte vì có thêm prefix 4 byte.

### Vì sao phải tính theo byte?

`String.length()` đếm đơn vị UTF-16 trong Java; nó không phải số byte UTF-8. Một ký tự Unicode có thể chiếm nhiều byte. Nếu header length dựa trên số ký tự, bên nhận sẽ cắt payload sai và mất đồng bộ frame.

Mẫu đúng:

```java
byte[] payload = response.payload.getBytes(StandardCharsets.UTF_8);
int payloadBytes = payload.length;
```

Sau đó tính độ dài body từ **các byte đã mã hóa**, không từ độ dài ký tự.

## 5. DTO outbound nên rõ ràng và ổn định

Encoder nên nhận một object mô tả response, không nhận các tham số rời rạc từ nhiều tầng:

```java
public final class Response {
    final int requestId;
    final int opcode;
    final String payload;

    public Response(int requestId, int opcode, String payload) {
        if (payload == null) {
            throw new IllegalArgumentException("payload is required");
        }
        if (opcode < 0 || opcode > 255) {
            throw new IllegalArgumentException("opcode must fit in one byte");
        }
        this.requestId = requestId;
        this.opcode = opcode;
        this.payload = payload;
    }
}
```

Đây là DTO minh họa. Trong ứng dụng thực tế, có thể dùng record nếu phiên bản Java hỗ trợ; với Java 8, class immutable đơn giản vẫn phù hợp.

Một DTO tốt giúp:

- Business handler không phải tự tạo buffer và ghi từng byte.
- Unit test encode không cần khởi động socket.
- Thay đổi wire format tập trung ở codec.
- Không để handler nghiệp vụ phụ thuộc vào byte order hoặc vị trí từng trường.
- Tránh chia sẻ một `ByteBuf` mutable giữa nhiều tầng chỉ để chuyển dữ liệu.

Payload trong ví dụ là `String` bất biến. Nếu DTO giữ `byte[]`, cần quyết định có defensive copy trong constructor/getter hay không, vì mảng byte có thể bị sửa từ bên ngoài.

## 6. Viết encoder bằng `MessageToByteEncoder<Response>`

Encoder sẽ ghi prefix, version, opcode, request ID và payload vào đúng một output buffer:

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.EncoderException;
import io.netty.handler.codec.MessageToByteEncoder;

import java.nio.charset.StandardCharsets;

public final class ResponseEncoder
        extends MessageToByteEncoder<Response> {

    private static final int MAX_BODY_BYTES = 8192;
    private static final int FIXED_BODY_BYTES = 6;
    private static final int PROTOCOL_VERSION = 1;

    public ResponseEncoder() {
        super(Response.class);
    }

    @Override
    protected void encode(ChannelHandlerContext ctx,
                          Response response,
                          ByteBuf out) {
        // Serialize trước khi ghi để validate toàn bộ kích thước.
        byte[] payload = response.payload.getBytes(StandardCharsets.UTF_8);

        if (payload.length > MAX_BODY_BYTES - FIXED_BODY_BYTES) {
            throw new EncoderException("Response payload is too large");
        }

        int bodyLength = FIXED_BODY_BYTES + payload.length;

        // ByteBuf mặc định dùng byte order big-endian.
        out.writeInt(bodyLength);
        out.writeByte(PROTOCOL_VERSION);
        out.writeByte(response.opcode);
        out.writeInt(response.requestId);
        out.writeBytes(payload);
    }
}
```

`Response` là DTO ở mục 5. Các import được thể hiện đầy đủ cho encoder; hai class có thể đặt cùng package. `super(Response.class)` giới hạn encoder ở message kiểu `Response` và subtype tương thích.

### Tại sao không tự cấp buffer trong encode?

Base class đã truyền `out` được cấp qua allocator của Channel. Hãy ghi trực tiếp vào buffer đó. Nếu tự gọi `ctx.alloc().buffer()` rồi lại copy vào `out`, bạn tạo thêm cấp phát và thêm một vòng copy không cần thiết.

### Tại sao không gọi `ctx.write(out)` trong encode?

Base class sẽ chuyển output buffer tiếp tục sau khi `encode` hoàn tất và quản lý promise/ownership. Nếu tự gọi `ctx.write` bên trong `encode`, bạn có thể:

- Tạo write lồng nhau và sai thứ tự;
- Bỏ qua promise của write ban đầu;
- Khiến base class tiếp tục gửi buffer output rỗng hoặc hoàn tất promise không đúng kỳ vọng;
- Gây lỗi ownership nếu buffer bị bàn giao hai lần.

**Hợp đồng:** `encode` chỉ ghi vào `out` hoặc ném lỗi; base class chịu trách nhiệm đưa kết quả ra pipeline.

## 7. Cách ghi các trường vào ByteBuf

`ByteBuf` cung cấp các phương thức ghi theo kiểu dữ liệu:

| Phương thức | Số byte ghi | Dùng cho |
| --- | ---: | --- |
| `writeByte(value)` | 1 | Version, opcode, flags |
| `writeShort(value)` | 2 | Port, type, length ngắn |
| `writeInt(value)` | 4 | Length, request ID |
| `writeLong(value)` | 8 | Timestamp, sequence 64-bit |
| `writeBytes(byte[])` | Số byte mảng | Payload đã serialize |
| `writeCharSequence(seq,charset)` | Theo charset | Chuỗi, nếu muốn ghi trực tiếp |

Các phương thức `write...` tăng `writerIndex` của output. Trong ví dụ, `out.writeInt(bodyLength)` ghi bốn byte big-endian; `writeByte` ghi một byte cho version/opcode; `writeInt(requestId)` ghi request ID bốn byte; `writeBytes(payload)` ghi đúng bytes UTF-8.

### Đừng phụ thuộc vào giá trị mặc định nếu protocol khác byte order

Netty `ByteBuf` thông thường dùng big-endian mặc định. Nếu wire protocol quy định little-endian, dùng các phương thức rõ ràng như `writeIntLE(value)` và decoder đối xứng `getIntLE(index)`. Encoder và decoder phải thống nhất; sai byte order thường làm length thành một số cực lớn hoặc âm.

### Validate trước khi ghi

Nên tính và kiểm tra length trước khi ghi bất kỳ trường nào. Nếu code ghi header trước rồi mới phát hiện payload vượt giới hạn, base class sẽ xử lý encode failure và loại bỏ buffer chưa bàn giao, nhưng validate trước làm logic rõ hơn và tránh tạo trạng thái nửa chừng.

## 8. Encoder xử lý message không đúng kiểu như thế nào?

`MessageToByteEncoder<I>` có cơ chế kiểm tra message outbound có được chấp nhận không. Ví dụ `ResponseEncoder` nhận `Response`; nếu outbound message là `String` hoặc `ByteBuf` khác kiểu, nó sẽ được chuyển tiếp mà không chạy `encode`.

```java
ctx.writeAndFlush(new Response(42, 0x02, "PONG"));
ctx.writeAndFlush("already encoded text");
```

Write đầu tiên đi qua `ResponseEncoder`. Write thứ hai không được encode bởi `ResponseEncoder`; nó tiếp tục đi tới outbound handler phù hợp tiếp theo.

Điều này hữu ích khi pipeline có nhiều encoder theo kiểu message khác nhau, nhưng phải tránh thiết kế mơ hồ:

- Đặt đúng handler để từng kiểu message có encoder tương ứng.
- Không giả định mọi message đi qua encoder đều đã thành ByteBuf.
- Nếu không có handler nào xử lý message, có thể xảy ra lỗi kiểu outbound message không hỗ trợ ở tầng transport.
- Có thể override `acceptOutboundMessage` cho quy tắc type phức tạp, nhưng chỉ làm khi generic type mặc định không đủ.

## 9. Đặt encoder đúng vị trí trong ChannelPipeline

Giả sử pipeline:

```text
HEAD
  |
  v
[frameDecoder]       inbound: bytes → frame
  |
  v
[requestDecoder]     inbound: frame → Request
  |
  v
[responseEncoder]    outbound: Response → bytes
  |
  v
[businessHandler]    inbound: Request → Response
  |
  v
TAIL
```

Khi `businessHandler` gọi `ctx.writeAndFlush(response)`, outbound đi ngược:

```mermaid
flowchart BT
    B["Business handler<br/>ctx.writeAndFlush(Response)"] --> E["ResponseEncoder<br/>MessageToByteEncoder"]
    E --> T["Transport"]
```

Các inbound-only handler như `frameDecoder`/`requestDecoder` bị bỏ qua khi Netty tìm outbound handler thích hợp.

**Quy tắc quan trọng:** encoder phải nằm **trước context gọi write** trong thứ tự pipeline (thường addLast encoder trước business handler). Nếu đặt encoder sau business handler, `ctx.writeAndFlush` có thể bỏ qua encoder.

### `ctx.writeAndFlush` khác `channel.writeAndFlush`

- `ctx.writeAndFlush(msg)` bắt đầu outbound từ **trước ChannelHandlerContext hiện tại**.
- `ctx.channel().writeAndFlush(msg)` bắt đầu outbound từ **TAIL** của pipeline.
- Cùng một encoder có thể được nhìn thấy từ hai điểm bắt đầu khác nhau.

Khi debug message chưa encode, luôn xác định chính xác handler nào phát write và encoder nằm ở phía nào của context đó.

## 10. Pipeline server Netty 4.x hoàn chỉnh

Server demo nhận request dạng length-prefix UTF-8. Inbound frame decoder bỏ header 4 byte; `StringDecoder` chuyển payload thành String; business handler tạo DTO `Response`; `ResponseEncoder` tạo wire response có length-prefix, version, opcode, request ID và payload.

### 10.1. Cấu hình child pipeline

```java
import io.netty.channel.ChannelPipeline;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;

import java.nio.charset.StandardCharsets;

static final int MAX_BODY_BYTES = 8192;

static void installChildPipeline(ChannelPipeline p) {
    p.addLast("frameDecoder",
              new LengthFieldBasedFrameDecoder(
                  MAX_BODY_BYTES + 4,
                  0,
                  4,
                  0,
                  4))
     .addLast("requestDecoder",
              new StringDecoder(StandardCharsets.UTF_8))
     .addLast("responseEncoder", new ResponseEncoder())
     .addLast("business", new CommandHandler());
}
```

`ResponseEncoder` được thêm trước `business` để outbound có thể tìm thấy encoder khi write bắt đầu từ context của business handler. Inbound đi qua frame decoder, request decoder rồi business handler.

### 10.2. Business handler

```java
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

final class CommandHandler extends SimpleChannelInboundHandler<String> {
    private int nextRequestId;

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, String command) {
        final Response response;

        if ("PING".equals(command)) {
            response = new Response(++nextRequestId, 0x02, "PONG");
        } else {
            response = new Response(
                ++nextRequestId, 0x7F, "ERR unknown command");
        }

        ctx.writeAndFlush(response)
           .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
    }

    @Override
    public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
        ctx.close();
    }
}
```

`nextRequestId` là state của mỗi Channel; vì handler được tạo cho từng child, ví dụ không chia sẻ counter giữa các kết nối. Protocol thật nên lấy request ID từ request tương ứng thay vì tự tăng nếu client cần ghép request/response qua reconnect hoặc multiplexing.

### 10.3. Server bootstrap

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.channel.nio.NioEventLoopGroup;

public final class MessageEncoderServer {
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
                        installChildPipeline(ch.pipeline());
                    }
                });

            Channel server = bootstrap.bind(9000).sync().channel();
            System.out.println("MessageToByteEncoder server on TCP :9000");
            server.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }
}
```

Các class `Response`, `ResponseEncoder`, `CommandHandler` và hàm `installChildPipeline` ở các mục trên cần được đặt trong cùng package hoặc tổ chức thành file riêng với visibility tương ứng. Mỗi child Channel có instance decoder và business handler riêng.

## 11. Ownership: ai release input và output?

Base class `MessageToByteEncoder` quản lý vòng đời cho message **được encoder chấp nhận** và buffer output mà nó tạo.

Luồng ownership điển hình:

```text
Business handler tạo Response DTO
       |
       v
ctx.writeAndFlush(response)
       |
       v
MessageToByteEncoder nhận Response
       |
       +--> allocate ByteBuf out
       |
       +--> encode(response, out)
       |
       +--> release input nếu message là ReferenceCounted
       |
       v
ctx.write(out, originalPromise)
       |
       v
Outbound pipeline/transport sở hữu output
```

### Input message được chấp nhận

- Nếu `Response` là DTO thông thường, nó không có reference count nên không cần release.
- Nếu encoder nhận một loại message có `ReferenceCounted`, base class sẽ release message đã được chấp nhận theo hợp đồng của `MessageToByteEncoder`.
- **Không tự release message input trong `encode`** nếu base class chịu trách nhiệm đó; có thể gây double release.
- Nếu message không được encoder chấp nhận, base class forward nguyên message; encoder không được release nó.

### Output ByteBuf

- `out` do Netty cấp và thuộc trách nhiệm của base encoder trong lúc encode.
- Sau khi encode thành công và output có bytes, base class bàn giao output cho outbound pipeline.
- Không gọi `out.release()` sau khi đã được chuyển tiếp.
- Nếu encode ném exception, base class xử lý buffer output chưa bàn giao.
- Không lưu `out` vào field hoặc dùng sau khi `encode` return.

**Không giữ buffer output qua callback**. Nếu cần trì hoãn, hãy dùng một cơ chế outbound queue riêng với ownership rõ ràng, nhưng encoder thông thường không cần giữ state.

## 12. Vì sao encode chỉ ghi vào out?

Đây là mẫu đúng:

```java
@Override
protected void encode(ChannelHandlerContext ctx,
                      Response msg,
                      ByteBuf out) {
    out.writeInt(6);
    out.writeByte(1);
    out.writeByte(msg.opcode);
    out.writeInt(msg.requestId);
}
```

Mẫu sai:

```java
@Override
protected void encode(ChannelHandlerContext ctx,
                      Response msg,
                      ByteBuf out) {
    ByteBuf another = ctx.alloc().buffer();
    another.writeInt(msg.requestId);
    ctx.writeAndFlush(another); // SAI: write lồng trong encode.
}
```

Mẫu sai tạo một buffer thứ hai, bỏ qua output buffer mà base class đang quản lý, và có thể khiến promise gốc không đại diện đúng kết quả. Nếu encode thất bại sau khi đã phát một write lồng, thao tác đã phát có thể vẫn tiếp tục dù thao tác gốc bị fail.

Hãy coi `encode` là hàm **serialize đồng bộ, ngắn và không có side effect I/O**. Nó không gọi service, không chờ future, không flush và không thay đổi state của Channel.

## 13. Encode failure và ChannelPromise

`writeAndFlush(response)` trả về `ChannelFuture`. Khi encoder thành công, future đại diện cho thao tác outbound được tiếp tục tới transport. Khi encoder ném lỗi (ví dụ payload vượt giới hạn), Netty báo thất bại cho promise của write.

```java
ChannelFuture future = ctx.writeAndFlush(response);
future.addListener(result -> {
    if (result.isSuccess()) {
        metrics.writeSucceeded();
    } else {
        metrics.writeFailed(result.cause());
    }
});
```

`metrics` là thành phần ứng dụng. Listener nên ngắn và không blocking vì callback có thể chạy trên EventLoop.

### Phân biệt lỗi encoding và lỗi nghiệp vụ

| Tình huống | Tầng | Kết quả |
| --- | --- | --- |
| User không có quyền thực hiện lệnh | Business | Tạo response lỗi hợp lệ rồi encode |
| Opcode không được protocol hỗ trợ | Protocol/business | Tạo lỗi protocol theo hợp đồng hoặc đóng |
| Payload vượt max bytes | Encoder/protocol | Encode fail, promise thất bại |
| Charset/serialization không thể biểu diễn | Encoder | Promise thất bại, cleanup output |
| Socket đóng khi ghi | Transport | Promise thất bại |
| Peer chưa ACK | Application protocol | Write future không thể tự biết; cần ACK riêng |

Không chuyển lỗi business đã được xử lý thành exception encode. Encoder chỉ chịu trách nhiệm tạo bytes hợp lệ theo DTO và wire format.

### Đừng block chờ future trong encoder

Không gọi `sync()`, `await()`, `Future.get()` hoặc truy vấn database bên trong `encode`. Encode chạy trong outbound path, thường trên EventLoop; blocking có thể làm chậm mọi Channel dùng chung EventLoop.

## 14. Dựng frame trong một encoder hay tách framing encoder?

Có hai thiết kế hợp lệ, tùy ranh giới codec.

### Phương án A — Một MessageToByteEncoder tạo toàn bộ wire frame

Ví dụ ở mục 6 ghi trực tiếp:

```text
[length: 4][version: 1][opcode: 1][requestId: 4][payload: N]
```

Ưu điểm:

- Một encoder nắm toàn bộ layout wire format.
- Một output ByteBuf liên tục.
- Dễ kiểm thử chính xác toàn bộ bytes.
- Không có nguy cơ thêm length prefix hai lần do nhầm vị trí encoder.

Nhược điểm:

- Encoder gắn với framing cụ thể.
- Nếu nhiều message type dùng cùng framing, có thể lặp logic length.

### Phương án B — Encoder tạo body, LengthFieldPrepender thêm prefix

```java
// BodyEncoder chỉ ghi body, KHÔNG ghi length prefix.
final class ResponseBodyEncoder
        extends MessageToByteEncoder<Response> {
    @Override
    protected void encode(ChannelHandlerContext ctx,
                          Response msg,
                          ByteBuf out) {
        byte[] payload = msg.payload.getBytes(StandardCharsets.UTF_8);
        out.writeByte(1);
        out.writeByte(msg.opcode);
        out.writeInt(msg.requestId);
        out.writeBytes(payload);
    }
}
```

Pipeline thêm theo thứ tự:

```java
p.addLast("lengthPrepender", new LengthFieldPrepender(4))
 .addLast("responseBodyEncoder", new ResponseBodyEncoder())
 .addLast("business", new CommandHandler());
```

Outbound từ business chạy ngược: `ResponseBodyEncoder` tạo body ByteBuf, sau đó `LengthFieldPrepender` thêm prefix. Cách này tách rõ application serialization và framing.

**Không dùng đồng thời** encoder đã ghi prefix ở mục 6 với `LengthFieldPrepender`, nếu không wire frame sẽ có hai header length. Chọn một trong hai thiết kế và viết test wire bytes cho nó.

### Khi nào tách encoder?

Tách khi:

- Nhiều response type cùng dùng một framing format;
- Muốn thay delimiter/length prefix mà giữ body codec;
- Protocol có nhiều tầng header độc lập;
- Cần test body encoding và frame encoding riêng.

Giữ một encoder khi protocol nhỏ, format cố định và một output buffer giúp giảm độ phức tạp.

## 15. Kiểm thử encoder riêng bằng EmbeddedChannel

`EmbeddedChannel` cho phép test outbound handler mà không mở TCP socket. Kiểm tra bytes chính xác là cách tốt nhất để phát hiện sai byte order, length và encoding.

### 15.1. Test response PONG

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class ResponseEncoderTest {
    @Test
    void encodesLengthVersionOpcodeIdAndPayload() {
        EmbeddedChannel ch = new EmbeddedChannel(
            new ResponseEncoder());

        try {
            ch.writeOutbound(new Response(42, 0x02, "PONG"));

            ByteBuf wire = ch.readOutbound();
            try {
                assertNotNull(wire);
                assertEquals(10, wire.readInt()); // Body length
                assertEquals(1, wire.readUnsignedByte());
                assertEquals(0x02, wire.readUnsignedByte());
                assertEquals(42, wire.readInt());

                byte[] payload = new byte[4];
                wire.readBytes(payload);
                assertEquals("PONG",
                    new String(payload, StandardCharsets.UTF_8));
                assertEquals(0, wire.readableBytes());
            } finally {
                if (wire != null) {
                    wire.release();
                }
            }

            assertNull(ch.readOutbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

Test xác nhận body length 10, version, opcode, request ID và payload đúng thứ tự. Vì encoder này tự ghi length prefix, test đọc **một** ByteBuf wire output.

### 15.2. Test Unicode: length là số byte UTF-8

```java
@Test
void lengthUsesUtf8ByteCountRatherThanStringLength() {
    EmbeddedChannel ch = new EmbeddedChannel(new ResponseEncoder());
    String payload = "xin chào 🌱";

    try {
        ch.writeOutbound(new Response(7, 0x02, payload));

        ByteBuf wire = ch.readOutbound();
        try {
            assertNotNull(wire);
            int bodyLength = wire.readInt();
            byte[] encoded = payload.getBytes(StandardCharsets.UTF_8);

            assertEquals(6 + encoded.length, bodyLength);
            wire.skipBytes(1 + 1 + 4); // version + opcode + requestId

            byte[] actual = new byte[wire.readableBytes()];
            wire.readBytes(actual);
            assertArrayEquals(encoded, actual);
        } finally {
            if (wire != null) wire.release();
        }
    } finally {
        ch.finishAndReleaseAll();
    }
}
```

Method này nằm trong test class có các import JUnit/Netty tương ứng. Nó phát hiện lỗi phổ biến khi code dùng `payload.length()` để tính header thay vì `payload.getBytes(UTF_8).length`.

### 15.3. Test payload vượt giới hạn làm promise thất bại

```java
import io.netty.channel.ChannelPromise;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import java.util.Arrays;

import static org.junit.jupiter.api.Assertions.*;

class ResponseEncoderFailureTest {
    @Test
    void oversizedPayloadFailsWritePromise() {
        EmbeddedChannel ch = new EmbeddedChannel(new ResponseEncoder());
        char[] chars = new char[8192];
        Arrays.fill(chars, 'x');
        String oversized = new String(chars);

        ChannelPromise promise = ch.newPromise();

        try {
            ch.writeAndFlush(
                new Response(9, 0x02, oversized), promise);
            ch.runPendingTasks();

            assertTrue(promise.isDone());
            assertFalse(promise.isSuccess());
            assertNotNull(promise.cause());
            assertNull(ch.readOutbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

Với `MAX_BODY_BYTES=8192` và header cố định 6 byte, payload tối đa là 8186 bytes. Payload ASCII 8192 ký tự vượt giới hạn; encoder phải báo lỗi thay vì gửi frame vượt giới hạn. Promise thất bại đại diện cho write không thể encode; không có outbound buffer được phát.

### 15.4. Test message không khớp type được forward

```java
@Test
void nonResponseMessagePassesThrough() {
    EmbeddedChannel ch = new EmbeddedChannel(new ResponseEncoder());

    try {
        ch.writeOutbound("raw-message");
        Object outbound = ch.readOutbound();

        assertEquals("raw-message", outbound);
        assertNull(ch.readOutbound());
    } finally {
        ch.finishAndReleaseAll();
    }
}
```

`MessageToByteEncoder<Response>` chỉ encode `Response`. Message không khớp type đi tiếp mà không bị biến đổi. Nếu không có encoder/transport phù hợp phía sau, write thực tế có thể thất bại; test này chỉ kiểm tra semantics type filtering của encoder.

## 16. Test toàn pipeline bằng EmbeddedChannel

Một test pipeline xác nhận business tạo DTO và encoder serialize DTO thành wire bytes:

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class MessageEncoderPipelineTest {
    @Test
    void pingRequestProducesEncodedPongFrame() {
        EmbeddedChannel ch = new EmbeddedChannel();
        installChildPipeline(ch.pipeline());

        try {
            ByteBuf request = Unpooled.buffer();
            request.writeInt(4);
            request.writeBytes("PING".getBytes(StandardCharsets.UTF_8));
            ch.writeInbound(request);

            ByteBuf wire = ch.readOutbound();
            try {
                assertNotNull(wire);
                assertEquals(10, wire.readInt());
                assertEquals(1, wire.readUnsignedByte());
                assertEquals(0x02, wire.readUnsignedByte());
                assertEquals(1, wire.readInt());

                byte[] payload = new byte[4];
                wire.readBytes(payload);
                assertEquals("PONG",
                    new String(payload, StandardCharsets.UTF_8));
                assertEquals(0, wire.readableBytes());
            } finally {
                if (wire != null) wire.release();
            }
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

Trong test class thực tế, `installChildPipeline` phải được truy cập trong cùng package hoặc thông qua factory test. Test cần import hàm và các class `ResponseEncoder`/`CommandHandler` tương ứng.

### `EmbeddedChannel` chứng minh được gì?

- Encoder ghi đúng thứ tự trường và byte order.
- Message đúng kiểu được encode; message khác kiểu được forward.
- Promise thất bại khi encode bị từ chối.
- Business response đi qua encoder đúng vị trí trong pipeline.
- Buffer output test lấy ra được release sau khi kiểm tra.

Nó **không** chứng minh TCP kernel đã gửi bytes, peer đã đọc, TLS handshake thành công, partial socket writes được xử lý đúng hay throughput dưới tải. Cần integration test TCP/TLS thật cho các thuộc tính đó.

## 17. MessageToByteEncoder và ByteBuf ownership

Đây là phần dễ gây leak hoặc double-release nhất khi tự viết codec.

### Input message

Base class chỉ auto-release message khi nó **được chấp nhận để encode**. Nếu input là một DTO bình thường, release không có tác động vì DTO không reference-counted. Nếu input là `ReferenceCounted`, không gọi release lần nữa trong `encode` nếu base class chịu trách nhiệm.

### Output buffer

`out` được cấp bởi Netty và do base encoder quản lý:

- Ghi bytes vào `out`.
- Không release `out` trong đường thành công.
- Không giữ `out` trong field để dùng sau callback.
- Không tự bàn giao `out` bằng một write lồng.
- Khi encoder throw, base class xử lý output buffer chưa bàn giao và báo lỗi write.

### Bảng ownership

| Tình huống | Quy tắc |
| --- | --- |
| Encode DTO không reference-counted | Base class xử lý message; không cần release DTO |
| Encode input là ReferenceCounted | Để base class quản lý release của message được chấp nhận |
| Input không đúng kiểu | Forward nguyên input; encoder không release |
| Encode thành công, out có bytes | Base class chuyển output tới outbound pipeline |
| Encode thất bại | Buffer output chưa bàn giao được cleanup; promise thất bại |
| Test lấy ByteBuf qua `readOutbound()` | Test sở hữu buffer và phải release |
| Encoder tự tạo buffer phụ | Encoder phải cleanup buffer phụ nếu chưa bàn giao; tốt hơn tránh cấp phát phụ |

### Không nhầm với MessageToMessageEncoder

Hai base class đều có hợp đồng ownership riêng. Nếu chuyển sang `MessageToMessageEncoder`, output nằm trong `List<Object> out` và base class quản lý những message output theo API của nó. Không bê nguyên quy tắc thủ công của một custom `ChannelOutboundHandlerAdapter` vào encoder base class mà không đọc đúng contract.

## 18. Xử lý lỗi trong encode

Lỗi encode nên xảy ra **trước khi message được gửi**, khi có thể xác định wire bytes không hợp lệ:

- Payload vượt giới hạn;
- Opcode nằm ngoài phạm vi một byte;
- Trường bắt buộc bị null;
- Version không hỗ trợ;
- Serialization gặp dữ liệu không thể biểu diễn theo protocol.

Ví dụ:

```java
if (payload.length > MAX_BODY_BYTES - FIXED_BODY_BYTES) {
    throw new EncoderException("Payload exceeds protocol limit");
}
```

Không nên silently truncate payload, vì bên nhận có thể parse sai hoặc chấp nhận một message khác với business intent.

### Encode failure khác write failure

- **Encode failure:** Không tạo được wire message hợp lệ; transport có thể chưa nhận output buffer.
- **Write failure:** Encode đã qua nhưng transport không hoàn tất thao tác ghi.
- **Peer/application failure:** Peer có thể nhận bytes nhưng từ chối hoặc xử lý lỗi; cần giao thức ACK/response để biết.

Không dùng một exception chung cho tất cả nếu hệ thống cần metric hoặc chính sách retry khác nhau.

### Có nên đóng Channel khi encode fail?

Tùy nguyên nhân và protocol. Payload vượt giới hạn do bug của server có thể là lỗi nội bộ cần log/alert; response không hợp lệ do dữ liệu client ảnh hưởng có thể cần đóng child. Không nhất thiết đóng toàn bộ ServerChannel. Listener của write future có thể thực hiện chính sách phù hợp, nhưng nên phân loại exception thay vì đóng mọi kết nối khi một response lỗi.

## 19. `MessageToByteEncoder` với framing encoder riêng

Khi muốn tái sử dụng body encoder, có thể để `MessageToByteEncoder<Response>` chỉ serialize phần body, rồi dùng `LengthFieldPrepender` ở phía trước nó trong pipeline.

```java
final class ResponseBodyEncoder
        extends MessageToByteEncoder<Response> {
    ResponseBodyEncoder() {
        super(Response.class);
    }

    @Override
    protected void encode(ChannelHandlerContext ctx,
                          Response msg,
                          ByteBuf out) {
        byte[] payload = msg.payload.getBytes(StandardCharsets.UTF_8);
        out.writeByte(1);
        out.writeByte(msg.opcode);
        out.writeInt(msg.requestId);
        out.writeBytes(payload);
    }
}
```

Cấu hình:

```java
pipeline.addLast("lengthPrepender", new LengthFieldPrepender(4))
        .addLast("responseBodyEncoder", new ResponseBodyEncoder())
        .addLast("business", new CommandHandler());
```

Outbound từ business:

1. `ResponseBodyEncoder` nhận Response và tạo body ByteBuf.
2. `LengthFieldPrepender` nhận ByteBuf body và thêm prefix.
3. Transport nhận frame bytes.

Nếu `ResponseBodyEncoder` cũng ghi length, `LengthFieldPrepender` sẽ thêm một length nữa. Hãy quyết định rõ **tầng nào sở hữu framing** và test wire format.

## 20. Hiệu năng, allocator và cấp phát ByteBuf

`MessageToByteEncoder` nhận `out` do Netty allocator cung cấp. Không cần tự tạo một buffer thứ hai rồi copy. Tuy vậy, việc serialize vẫn có thể tạo allocation phụ, ví dụ `String.getBytes(UTF_8)` tạo `byte[]` mới.

### Chọn direct hay heap

Base class có constructor cho phép cấu hình `preferDirect`; Netty có thể dùng allocator phù hợp. Ví dụ:

```java
super(Response.class);       // Dùng lựa chọn mặc định của base class.
super(Response.class, false); // Ưu tiên heap buffer.
```

Chọn loại buffer dựa trên đường đi tiếp theo, transport và profiling; không mặc định direct luôn nhanh hơn hoặc heap luôn dễ tối ưu hơn. TLS, compression, native transport và thư viện bên ngoài có thể tạo thêm copy.

### Giảm allocation payload khi cần

Với payload lớn, có thể cân nhắc serialize trực tiếp từ nguồn dữ liệu vào `out` thay vì tạo mảng byte trung gian. Tuy nhiên, cần bảo đảm API nguồn không blocking và không giữ state mutable ngoài ownership. Với `String`, mảng UTF-8 rõ ràng và dễ kiểm tra; tối ưu bằng `CharsetEncoder`/buffer trung gian chỉ nên làm sau khi đo.

### ByteBuf capacity

Không cấp buffer với capacity khổng lồ chỉ để tránh mở rộng cho một response hiếm gặp. Giới hạn kích thước, ghi đúng lượng bytes và để allocator quản lý phù hợp. Nếu override `allocateBuffer`, phải đảm bảo max capacity và ownership đúng; đa số encoder có thể dùng mặc định.

## 21. EventLoop, TLS, UDP và backpressure

### Không block trong encode

`encode` thường chạy trên EventLoop của Channel. Nó nên là phép serialize đồng bộ, ngắn:

- Không truy vấn database;
- Không gọi HTTP blocking;
- Không chờ `Future.get()` hoặc `sync()`;
- Không `Thread.sleep()`;
- Không thực hiện nén/mã hóa CPU nặng không có giới hạn trên payload khổng lồ.

Nếu phải làm công việc nặng, thực hiện trước ở service/worker bounded rồi gửi một DTO đã sẵn sàng về executor sở hữu Channel để write. Không chuyển một `ByteBuf` chưa có ownership rõ ràng qua thread.

### TLS

Khi có `SslHandler`, outbound thường đi:

```text
Business Response
    → MessageToByteEncoder
    → Framing (nếu tách riêng)
    → SslHandler mã hóa
    → TCP transport
```

`SslHandler` cần được đặt sao cho application bytes đi qua TLS trước khi tới socket. TLS record format khác application frame; encoder vẫn tạo wire format **ở tầng ứng dụng**. Write future success không phải bằng chứng peer đã giải mã hay xử lý response.

### UDP

Với `DatagramChannel`, outbound thường là `DatagramPacket` chứa payload ByteBuf và địa chỉ đích. `MessageToByteEncoder` có thể mã hóa DTO thành payload ByteBuf; một handler tiếp theo có thể bọc payload thành DatagramPacket theo địa chỉ phiên. Không áp dụng length-prefix TCP một cách máy móc nếu mỗi datagram đã có ranh giới ở transport.

### Backpressure

Encoder có thể tạo bytes nhanh hơn tốc độ peer đọc. Khi đó outbound buffer và pending write futures tích lũy. Cần:

- Giới hạn response size;
- Giới hạn số request in-flight và số bytes đang chờ;
- Theo dõi `Channel.isWritable()`;
- Dùng `WRITE_BUFFER_WATER_MARK` và `channelWritabilityChanged` để điều tiết producer;
- Xử lý write future failure;
- Không giữ ByteBuf trong queue vô hạn;
- Có deadline và chính sách drop/reject rõ.

Một encoder chỉ nên encode **message đã được chấp nhận**; nó không phải nơi duy nhất để giải quyết overload toàn hệ thống.

## 22. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Business write Response nhưng client không nhận bytes | Encoder nằm sau context phát write | Đặt encoder trước business trong pipeline |
| Client đọc length sai | Dùng String.length thay byte count hoặc sai byte order | Encode payload trước, tính byte length, thống nhất endian |
| Frame có hai length prefix | Encoder tự ghi length và còn dùng LengthFieldPrepender | Chỉ một tầng sở hữu prefix |
| `EncoderException` | Payload vượt giới hạn hoặc serialize lỗi | Validate DTO, log loại lỗi, không truncate |
| Promise không hoàn tất | Custom handler nuốt write hoặc sai promise | Giữ pipeline forwarding và promise |
| `IllegalReferenceCountException` | Release input/output sai owner | Theo hợp đồng MessageToByteEncoder |
| Direct memory tăng | Output không được chuyển/release đúng hoặc queue giữ quá lâu | Kiểm tra ownership, pending writes, leak detection |
| Encoder không chạy | Message không khớp type `I` | Kiểm tra kiểu runtime và thứ tự pipeline |
| Outbound message type unsupported | Không có encoder cho message đó | Thêm codec phù hợp hoặc chỉ gửi kiểu được hỗ trợ |
| Response bị cắt với Unicode | Tính length theo ký tự | Tính length sau UTF-8 encoding |
| Latency tăng khi response lớn | Encode/copy CPU nặng trên EventLoop | Giới hạn kích thước, profiling, offload công việc nặng |
| EmbeddedChannel test pass, TCP thật lỗi | Chưa kiểm tra transport/TLS/backpressure | Thêm integration test socket thật |

### Quy trình debug

1. Xác định chính xác object được business ghi ra.
2. Kiểm tra encoder có chấp nhận kiểu object đó không.
3. Vẽ outbound chain từ context gọi write về HEAD.
4. Kiểm tra từng trường và byte order trong `encode`.
5. Đối chiếu length với số bytes thực tế.
6. Kiểm tra encode failure và `ChannelPromise.cause()`.
7. Xem có framing encoder khác thêm header lần nữa không.
8. Kiểm tra ownership của input/output và các buffer test lấy ra.
9. Kiểm tra `isWritable`, pending bytes và slow consumer.
10. Chạy integration test TCP/TLS sau khi unit test codec pass.

Không log payload nhạy cảm chỉ để debug encoder. Dùng hex dump có giới hạn và sampling trong môi trường kiểm soát.

## 23. Bài tập thực hành

### Bài A — Tự xây ResponseEncoder

Tạo DTO `Response(requestId, opcode, payload)` và encoder ghi:

```text
[length: 4 BE][version: 1][opcode: 1][requestId: 4 BE][UTF-8 payload]
```

Viết test cho PONG, payload rỗng, payload Unicode, request ID âm/dương theo quy ước protocol và payload vượt max.

### Bài B — Đảo thứ tự pipeline

Đặt `ResponseEncoder` sau `CommandHandler`. Quan sát outbound có được encode không. Vẽ đường đi từ context của business về HEAD, sau đó chuyển encoder tới vị trí đúng và chạy lại test.

### Bài C — Tách framing khỏi body encoder

Viết `ResponseBodyEncoder` chỉ tạo body, kết hợp `LengthFieldPrepender(4)`. So sánh wire bytes với encoder tích hợp ở mục 6. Đảm bảo không có hai prefix length.

### Bài D — Test message không khớp type

Gửi một `String` qua `ResponseEncoder`. Xác nhận encoder không encode nó và message tiếp tục đi qua pipeline. Thêm handler phù hợp nếu muốn transport thật gửi kiểu message đó.

### Bài E — Encode failure và Promise

Gửi payload vượt giới hạn với `ChannelPromise` riêng. Xác nhận promise thất bại, có nguyên nhân và không có outbound buffer. Bảo đảm handler business không đánh dấu success thủ công.

### Bài F — Kiểm tra allocator

So sánh `preferDirect=true` và `preferDirect=false` với payload 64 B, 1 KiB, 64 KiB. Đo throughput, allocation, p95/p99 và direct memory. Không chọn cấu hình chỉ dựa trên một lần chạy.

### Bài G — TLS và slow consumer

Đặt `SslHandler` sau encoder, gửi response lớn tới client đọc chậm. Theo dõi `isWritable`, pending write và promise completion. Thêm giới hạn response và điều tiết producer; kiểm tra Channel close khi write fail.

### Câu hỏi tự đánh giá

1. `MessageToByteEncoder<I>` nhận và tạo loại dữ liệu nào?
2. Vì sao `encode` nhận sẵn `ByteBuf out`?
3. Khi message không khớp kiểu `I`, base encoder làm gì?
4. Ai quản lý release của input message được chấp nhận?
5. Ai quản lý output ByteBuf sau khi encode thành công?
6. Vì sao không gọi `ctx.write` bên trong `encode`?
7. `String.length()` khác số byte UTF-8 như thế nào?
8. Encoder phải nằm ở đâu so với handler gọi `ctx.writeAndFlush`?
9. Khi nào cần `LengthFieldPrepender` riêng?
10. Vì sao không dùng cả prefix trong MessageToByteEncoder lẫn LengthFieldPrepender?
11. Encode failure ảnh hưởng `ChannelPromise` ra sao?
12. Write future success có chứng minh peer đã xử lý message không?
13. `MessageToByteEncoder` và `MessageToMessageEncoder` khác nhau ở đâu?
14. Vì sao test phải release ByteBuf lấy từ `readOutbound`?
15. TLS có thay thế framing ở tầng application không?
16. Khi outbound buffer đầy, encoder cần phối hợp cơ chế backpressure nào?
17. Vì sao không block EventLoop trong `encode`?
18. Khi nào nên benchmark direct/heap và allocation strategy?

## 24. Ghi nhớ

**`MessageToByteEncoder<I>` nhận một outbound message có kiểu và ghi wire bytes vào `ByteBuf out` do Netty cấp.** Hãy validate dữ liệu trước khi ghi, tính độ dài theo **số byte đã encode**, ghi các trường theo đúng byte order và để base class chuyển output qua pipeline cùng promise. Base class quản lý input được chấp nhận và output buffer; encoder không tự release, tự write hoặc flush trong `encode`. Đặt encoder **trước context gọi write** vì outbound đi ngược về HEAD; nếu tách framing, chỉ một tầng được thêm length prefix. Kiểm thử bytes, Unicode, type filtering, lỗi và ownership bằng `EmbeddedChannel`, sau đó xác minh TCP/TLS, backpressure và slow consumer bằng integration test.

