# MessageToMessageDecoder, encoder và quản lý dữ liệu đầu vào

## 1. Khi decoder tạo message mới, ai giải phóng ByteBuf cũ?

Trong một TCP server Netty, dữ liệu thường đi qua nhiều tầng: socket nhận byte, framing decoder xác định ranh giới bản tin, message decoder biến payload thành đối tượng Java, rồi business handler xử lý và phản hồi. Một pipeline có thể trông như sau:

```text
TCP socket
    ↓ ByteBuf thô, có thể chứa một phần hoặc nhiều frame
LengthFieldBasedFrameDecoder
    ↓ ByteBuf của một frame hoàn chỉnh
MessageToMessageDecoder<ByteBuf>
    ↓ Command (đối tượng nghiệp vụ)
BusinessHandler
    ↓ Response
MessageToMessageEncoder<Response>
    ↓ ByteBuf đã mã hóa
TCP socket
```

Vấn đề đặt ra: khi `MessageToMessageDecoder<ByteBuf>` chuyển một buffer thành `Command`, **ai release buffer đầu vào**? Khi decoder muốn chuyển tiếp chính buffer đó, có được viết `out.add(msg)` không? Khi encoder nhận `ByteBuf` rồi tạo buffer mới, buffer cũ có phải do encoder release thủ công không?

Những câu hỏi này liên quan trực tiếp đến hai lỗi:

- **Memory leak:** input hoặc output không còn người sử dụng nhưng không có owner nào release.
- **Premature/double release:** input hoặc output được release trước khi downstream hoàn tất, dẫn tới `IllegalReferenceCountException` hoặc dữ liệu không hợp lệ.

Bài học **“MessageToMessageDecoder, encoder và quản lý dữ liệu đầu vào”** thuộc chương **Quản lý tham chiếu** trong mô-đun `RUNTIME_NETWORK_ENGINE_NETTY`. Nó làm rõ hợp đồng ownership khi dùng codec Netty 4.x, từ framing TCP/UDP, `ByteBuf`, `ChannelPipeline`, `EventLoop` tới TLS, backpressure và kiểm thử bằng `EmbeddedChannel`.

**Ý chính:** `MessageToMessageDecoder` và `MessageToMessageEncoder` thông thường **tự release input được chúng chấp nhận**, kể cả khi bạn không gọi `release()` trong method `decode/encode`. Nhưng **output là trách nhiệm riêng**: output đã đưa vào `out` được chuyển tiếp theo contract codec, còn object mới tạo mà chưa được chuyển giao phải được dọn nếu có lỗi.

## 2. Phân biệt hai nhóm codec trong Netty

Tên lớp khá giống nhau nhưng đối tượng đầu vào và ranh giới xử lý khác nhau.

| Codec | Input thường gặp | Output thường gặp | Trách nhiệm chính |
| --- | --- | --- | --- |
| `ByteToMessageDecoder` | Các đoạn `ByteBuf` từ TCP | Frame hoàn chỉnh hoặc object message | **Cumulation**, nhận partial read, tách frame |
| `MessageToMessageDecoder<I>` | **Một message đã có** kiểu `I` | Một hoặc nhiều message mới | Biến đổi message, có thể lọc hoặc tách |
| `MessageToByteEncoder<I>` | Object message kiểu `I` | Byte được ghi vào một `ByteBuf` output | Serialize object thành byte |
| `MessageToMessageEncoder<I>` | Object message kiểu `I` | Một hoặc nhiều outbound objects | Biến đổi outbound message |
| `MessageToMessageCodec<INBOUND_IN, OUTBOUND_IN>` | Inbound và outbound message | Hai chiều | Gom hai vai trò message-to-message |

**Không dùng `MessageToMessageDecoder<ByteBuf>` như thể nó tự có khả năng ghép TCP frame dở dang.** Khi `channelRead` đưa tới nửa frame, decoder kiểu message-to-message sẽ nhận ngay đối tượng `ByteBuf` đó. Nếu giao thức cần đủ length-prefix hoặc delimiter, phải có tầng framing trước hoặc một decoder tự quản lý cumulation.

Ví dụ thứ tự phù hợp với giao thức length-prefix:

```java
ch.pipeline().addLast(
    new LengthFieldBasedFrameDecoder(
        4 + MAX_FRAME_PAYLOAD_BYTES, 0, 4, 0, 4),
    new CommandDecoder(),
    new CommandEncoder(),
    new CommandHandler()
);
```

Ở đây `LengthFieldBasedFrameDecoder` nhận byte stream và phát ra đúng payload của từng frame; `CommandDecoder` mới chuyển payload thành object. `CommandEncoder` đứng **trước business handler** để các lời `ctx.writeAndFlush(command)` từ business đi ngược outbound qua encoder.

## 3. Hợp đồng auto-release input của MessageToMessageDecoder

`MessageToMessageDecoder<I>` được xây trên xử lý inbound. Trong Netty 4.x, một message được lớp codec **chấp nhận** sẽ được đưa vào `decode(ctx, msg, out)`. Sau đó lớp cơ sở thực hiện việc release input theo hợp đồng thông qua cơ chế reference counting, kể cả khi bạn không gọi `msg.release()`.

Ví dụ đơn giản:

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.MessageToMessageDecoder;

import java.nio.charset.StandardCharsets;
import java.util.List;

public final class Utf8FrameDecoder
        extends MessageToMessageDecoder<ByteBuf> {

    @Override
    protected void decode(
            ChannelHandlerContext ctx,
            ByteBuf msg,
            List<Object> out) {

        // Chỉ đúng nếu tầng trước đã phát một frame hoàn chỉnh.
        String value = msg.toString(StandardCharsets.UTF_8);
        out.add(value);

        // KHÔNG msg.release(): lớp MessageToMessageDecoder
        // tự giải phóng input ByteBuf được chấp nhận.
    }
}
```

Nếu `msg.refCnt() == 1` trước khi decoder được gọi và không còn owner nào khác, thông thường sau khi `decode` kết thúc, input sẽ về `refCnt() == 0`. `String` output là object Java không reference-counted, nên `ReferenceCountUtil.release(value)` không có tác dụng lên vùng ByteBuf.

### 3.1. Auto-release áp dụng cho message được chấp nhận

`MessageToMessageDecoder<I>` dựa vào cơ chế chấp nhận input message, có thể tùy biến qua `acceptInboundMessage(msg)`.

- **Input được chấp nhận:** decoder chạy và lớp cơ sở giải phóng reference input theo hợp đồng.
- **Input không được chấp nhận:** decoder không chạy trên object đó; nó được chuyển tiếp để handler tiếp theo quyết định xử lý. Không được giả định mọi `Object` xuất hiện trên pipeline sẽ bị decoder này release.
- Khi input không phải `ReferenceCounted`, một lời gọi utility release theo hợp đồng không biến nó thành reference-counted.

```java
// Decoder xử lý ByteBuf nhưng không tự nhận String:
new MessageToMessageDecoder<ByteBuf>() {
    @Override
    protected void decode(
            ChannelHandlerContext ctx, ByteBuf msg, List<Object> out) {
        out.add(msg.copy());
    }
}
```

Nếu phía trước có một handler bất ngờ phát `String`, input không khớp kiểu có thể đi tiếp tới downstream. Vì vậy, một pipeline nên tài liệu hóa chính xác **kiểu đầu vào/đầu ra** của từng codec, không chỉ thứ tự tên lớp.

### 3.2. Không gọi release thêm khi đã được lớp cơ sở quản lý

**Sai:**

```java
@Override
protected void decode(
        ChannelHandlerContext ctx, ByteBuf msg, List<Object> out) {
    try {
        out.add(msg.toString(StandardCharsets.UTF_8));
    } finally {
        msg.release(); // SAI: lớp cơ sở còn auto-release input.
    }
}
```

Nếu input được giải phóng tại đây, lớp cơ sở có thể tiếp tục release lần nữa và ném `IllegalReferenceCountException`. Để trả reference thuộc về decoder, **chỉ cần để method kết thúc**; không tự release input mà codec đang sở hữu.

## 4. out.add(...): chuyển ownership của output

Trong `decode(ctx, msg, out)`, danh sách `out` dùng để cung cấp những output message sẽ được codec chuyển cho inbound handler tiếp theo.

```java
@Override
protected void decode(
        ChannelHandlerContext ctx, ByteBuf msg, List<Object> out) {
    String content = msg.toString(StandardCharsets.UTF_8);

    out.add(content); // Output được phát tiếp vào inbound pipeline.
}
```

Một lời `out.add(output)` là **điểm bàn giao**. Trong logic codec thông thường:

1. Decoder xử lý input được chấp nhận.
2. Decoder đưa một hoặc nhiều output vào `out`.
3. Lớp cơ sở phát từng output theo thứ tự qua cơ chế inbound pipeline.
4. Handler nhận tiếp quyết định consume/forward/release output nếu nó reference-counted.

**Không đồng thời thêm một output vào `out` rồi tự release nó sau khi method trở về.** Nếu output có ref count, downstream có thể cần tiếp tục sử dụng.

### 4.1. Không có output: lọc message có chủ đích

Decoder có thể lọc hoặc loại bỏ một loại message:

```java
@Override
protected void decode(
        ChannelHandlerContext ctx, ByteBuf msg, List<Object> out) {
    if (msg.readableBytes() == 0) {
        return; // Chủ động drop: input vẫn được auto-release.
    }

    out.add(msg.copy());
}
```

Ở đây `return` mà không `out.add` là một hành vi có chủ đích: không có message được chuyển tiếp. Không cần release input thêm. Tuy nhiên, việc lọc này khác với **quên output do bug**; phải có quy tắc logging/metrics và protocol rõ ràng.

### 4.2. Nhiều output từ một input

```java
@Override
protected void decode(
        ChannelHandlerContext ctx, ByteBuf msg, List<Object> out) {
    // Ví dụ một frame chứa hai byte định danh riêng.
    if (msg.readableBytes() != 2) {
        throw new CorruptedFrameException("Expected exactly 2 bytes");
    }

    out.add(Integer.valueOf(msg.readUnsignedByte()));
    out.add(Integer.valueOf(msg.readUnsignedByte()));
}
```

Một input có thể phát nhiều message cho downstream. Đây là lý do `out` là danh sách chứ không chỉ một đối tượng. Nếu output là reference-counted, mỗi entry phải có **một reference hợp lệ** của nó; không thêm cùng một `ByteBuf` vào hai vị trí mà không có ownership bổ sung.

### 4.3. Không gọi fireChannelRead thủ công cho cùng output

Trong `MessageToMessageDecoder` thông thường, dùng `out.add(message)` để lớp cơ sở phát message. Không vừa gọi:

```java
out.add(message);
ctx.fireChannelRead(message); // SAI: có thể phát cùng một message hai lần.
```

Với `ByteBuf`, hai consumer có thể release hai lần cùng reference; với command có side effect, business handler có thể thực thi trùng lặp.

## 5. Tại sao out.add(msg) nguy hiểm?

Trong `MessageToMessageDecoder<ByteBuf>`, code sau rất dễ gây lỗi:

```java
@Override
protected void decode(
        ChannelHandlerContext ctx, ByteBuf msg, List<Object> out) {
    out.add(msg); // SAI nếu input được auto-release sau decode().
}
```

Lớp cơ sở sẽ release reference input sau `decode`. Nếu bạn đưa **chính input** vào `out` mà không tạo thêm reference, consumer phía sau có thể nhận một object có ref count bằng 0.

Cách đúng phụ thuộc mục tiêu.

| Mục tiêu | Cách thực hiện | Chi phí và ownership |
| --- | --- | --- |
| Forward chính input | `out.add(msg.retain())` | Giữ thêm một reference; downstream release |
| Forward một phần byte | `out.add(msg.readRetainedSlice(n))` | Không cần copy payload; có retained ownership |
| Forward một view cùng vùng nhớ | `out.add(msg.retainedDuplicate())` | Alias nội dung; downstream release |
| Tạo snapshot độc lập | `out.add(msg.copy())` | Copy dữ liệu; buffer mới có owner riêng |
| Decode thành object Java | `out.add(new Command(...))` | Input auto-release; object đầu ra không buộc là ByteBuf |
| Drop input | Không thêm output | Input auto-release |

**Ví dụ forward không copy:**

```java
public final class RetainingPassThroughDecoder
        extends MessageToMessageDecoder<ByteBuf> {

    @Override
    protected void decode(
            ChannelHandlerContext ctx, ByteBuf msg, List<Object> out) {
        out.add(msg.retain());
    }
}
```

Chuỗi reference:

```text
Input ByteBuf ban đầu:        refCnt = 1
msg.retain():                 refCnt = 2
MessageToMessageDecoder tự release: refCnt = 1
Downstream nhận output:       refCnt = 1
Downstream release cuối:      refCnt = 0
```

Khi dùng view chia sẻ vùng nhớ, reference count giữ **vòng đời** chứ không bảo đảm dữ liệu bất biến. Nếu phần nguồn có thể bị compact/thay đổi trong khi consumer vẫn dùng, cần copy hoặc thiết kế owner đồng bộ.

## 6. MessageToMessageEncoder: input outbound cũng có ownership

`MessageToMessageEncoder<I>` xử lý sự kiện **outbound**, chuyển một message loại `I` thành một hoặc nhiều output outbound. Mẫu quen thuộc:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.MessageToMessageEncoder;

import java.util.List;

public final class CommandToTextEncoder
        extends MessageToMessageEncoder<Command> {

    @Override
    protected void encode(
            ChannelHandlerContext ctx,
            Command msg,
            List<Object> out) {

        out.add(msg.text()); // Object Java mới hoặc String immutable.
    }
}
```

Giả sử `Command` là class ứng dụng không reference-counted. Lớp encoder xử lý việc release input nếu input là reference-counted; đối với `Command` thông thường, release utility không làm gì.

Cần phân biệt:

- **Decoder:** inbound → `out.add(...)` → handler inbound tiếp theo.
- **Encoder:** outbound → `out.add(...)` → outbound handler tiếp theo về phía transport.
- Khi encoder biến một `ByteBuf` thành `ByteBuf` khác, lớp encoder **cũng có thể auto-release input được chấp nhận**.
- Encoder phải tạo **ít nhất một** output hợp lệ cho một input đã chấp nhận theo hợp đồng triển khai Netty 4.x thông dụng; không dùng encoder như cơ chế drop message một cách tùy tiện. Nếu cần lọc outbound, hãy thiết kế handler phù hợp và hoàn tất/fail promise đúng cách.
- `ctx.writeAndFlush(msg)` từ business handler sẽ chỉ đi qua encoder nằm **phía trước business context** trên đường outbound.

### 6.1. Sai lầm khi encoder trả lại cùng ByteBuf

```java
public final class BadByteBufEncoder
        extends MessageToMessageEncoder<ByteBuf> {
    @Override
    protected void encode(
            ChannelHandlerContext ctx, ByteBuf msg, List<Object> out) {
        out.add(msg); // SAI: input sẽ được auto-release bởi encoder.
    }
}
```

Đúng nếu thực sự muốn pass-through cùng byte:

```java
public final class RetainedByteBufEncoder
        extends MessageToMessageEncoder<ByteBuf> {
    @Override
    protected void encode(
            ChannelHandlerContext ctx, ByteBuf msg, List<Object> out) {
        out.add(msg.retain()); // Output giữ một reference riêng.
    }
}
```

Thông thường, nếu mục tiêu chỉ pass-through, **không cần tạo encoder mới**. Hãy bỏ codec thừa để giảm overhead và giảm khả năng xử lý ownership sai.

### 6.2. Không gọi ctx.write(...) rồi vừa out.add(...)

Trong implementation `MessageToMessageEncoder`, lớp cơ sở sẽ gửi output được thêm vào `out`. Tự gọi `ctx.write(output)` cho cùng output rồi lại `out.add(output)` có thể tạo hai lần ghi, lẫn thứ tự và double-release.

```java
@Override
protected void encode(
        ChannelHandlerContext ctx, Command msg, List<Object> out) {
    ByteBuf encoded = encodeToByteBuf(ctx.alloc(), msg);
    out.add(encoded);             // Chọn đường này.
    // ctx.write(encoded);        // KHÔNG ghi thêm lần nữa.
    // ctx.flush();               // Không tự can thiệp flush tùy tiện.
}
```

Hãy để business layer quyết định `write/flush/writeAndFlush`, còn encoder chỉ làm công việc mã hóa message.

## 7. Ví dụ thực tế: giao thức TCP length-prefix và Command

Thiết kế một protocol đơn giản để minh họa trách nhiệm của từng lớp:

```text
| Length (4 byte) | Version (1 byte) | Text length (2 byte) | UTF-8 text |
|<-------------- frame length bao gồm prefix --------------------->|

Length: số byte tính từ Version đến cuối UTF-8 text.
Version: 1.
Text length: số byte UTF-8 thực tế, không phải số ký tự Java.
Max text: 4096 byte.
```

Lưu ý một ký tự Unicode có thể chiếm nhiều byte khi mã hóa UTF-8. Giới hạn chiều dài cần được kiểm tra ở mức **byte**, không chỉ dùng `String.length()`.

### 7.1. Object nghiệp vụ không chứa ByteBuf

```java
import java.util.Objects;

public final class Command {
    private final String text;

    public Command(String text) {
        this.text = Objects.requireNonNull(text, "text");
    }

    public String text() {
        return text;
    }
}
```

`Command` là object immutable đơn giản. Nó không cần `retain()/release()`, giúp phần business không giữ trực tiếp vùng nhớ của inbound frame lâu hơn cần thiết.

### 7.2. Decoder nhận đúng một frame payload

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.CorruptedFrameException;
import io.netty.handler.codec.MessageToMessageDecoder;

import java.nio.charset.StandardCharsets;
import java.util.List;

public final class CommandDecoder
        extends MessageToMessageDecoder<ByteBuf> {

    public static final int MAX_TEXT_BYTES = 4096;
    public static final int MAX_PAYLOAD_BYTES = 1 + 2 + MAX_TEXT_BYTES;

    @Override
    protected void decode(
            ChannelHandlerContext ctx, ByteBuf frame, List<Object> out) {

        // ByteBuf đã qua LengthFieldBasedFrameDecoder.
        // Đây là MỘT payload, không phải đoạn TCP tùy ý.
        if (frame.readableBytes() < 3) {
            throw new CorruptedFrameException("Incomplete command header");
        }

        int version = frame.readUnsignedByte();
        if (version != 1) {
            throw new CorruptedFrameException("Unsupported version");
        }

        int textLength = frame.readUnsignedShort();
        if (textLength > MAX_TEXT_BYTES
                || textLength != frame.readableBytes()) {
            throw new CorruptedFrameException("Invalid text length");
        }

        String text = frame.toString(
            frame.readerIndex(),
            textLength,
            StandardCharsets.UTF_8
        );

        out.add(new Command(text));

        // Không frame.release(): MessageToMessageDecoder
        // tự release input ByteBuf kể cả khi decode thất bại.
    }
}
```

Quy trình:

1. Framing decoder chỉ phát một payload hoàn chỉnh.
2. `CommandDecoder` đọc header và xác minh version/length.
3. Nó tạo object `Command` mới, thêm vào `out`.
4. Lớp `MessageToMessageDecoder` giải phóng reference input `ByteBuf` đã được chấp nhận.
5. Business handler nhận `Command`, không cần biết reference count của frame nguồn.

**Giới hạn ví dụ:** `ByteBuf.toString(..., UTF_8)` có thể thay thế chuỗi byte UTF-8 sai bằng ký tự thay thế theo hành vi decoder charset. Nếu giao thức yêu cầu từ chối byte UTF-8 không hợp lệ, cần bộ giải mã charset với `CodingErrorAction.REPORT` hoặc bước validation riêng. Không coi phép giải mã chuỗi thông thường là kiểm tra UTF-8 nghiêm ngặt.

### 7.3. Encoder tạo một frame ByteBuf

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.EncoderException;
import io.netty.handler.codec.MessageToMessageEncoder;

import java.nio.charset.StandardCharsets;
import java.util.List;

public final class CommandEncoder
        extends MessageToMessageEncoder<Command> {

    @Override
    protected void encode(
            ChannelHandlerContext ctx, Command msg, List<Object> out) {

        byte[] textBytes = msg.text().getBytes(StandardCharsets.UTF_8);
        if (textBytes.length > CommandDecoder.MAX_TEXT_BYTES) {
            throw new EncoderException("Command text too long");
        }

        int payloadLength = 1 + 2 + textBytes.length;
        int totalLength = Integer.BYTES + payloadLength;

        ByteBuf frame = ctx.alloc().buffer(totalLength, totalLength);
        try {
            frame.writeInt(payloadLength);
            frame.writeByte(1);
            frame.writeShort(textBytes.length);
            frame.writeBytes(textBytes);

            out.add(frame); // Chuyển ownership của frame cho codec.
        } catch (RuntimeException | Error error) {
            // Nếu chưa chuyển ownership do lỗi encode, dọn frame.
            frame.release();
            throw error;
        }
    }
}
```

Trong ví dụ này, `Command` **không** reference-counted; `MessageToMessageEncoder` không cần release một object Java immutable có buffer riêng. Output `ByteBuf` mới được tạo bằng allocator của context, sau đó chuyển ownership qua `out.add(frame)` cho đường outbound.

**Đường lỗi:** nếu thao tác ghi frame thất bại trước khi `out.add` thành công, ta release frame vừa cấp phát. Đặt `out.add` ở bước cuối để không có code nào sau đó có thể ném lỗi và khiến phần catch release một output đã chuyển giao. Với encoder phức tạp phát nhiều output, cần track từng output đã được chuyển giao thay vì release tất cả bằng một `finally` chung.

### 7.4. Pipeline đầy đủ cho server TCP

```java
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.socket.SocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;

public final class CommandInitializer
        extends ChannelInitializer<SocketChannel> {

    @Override
    protected void initChannel(SocketChannel ch) {
        ch.pipeline().addLast(
            "frameDecoder",
            new LengthFieldBasedFrameDecoder(
                4 + CommandDecoder.MAX_PAYLOAD_BYTES,
                0, 4, 0, 4
            )
        );

        ch.pipeline().addLast("commandDecoder", new CommandDecoder());
        ch.pipeline().addLast("commandEncoder", new CommandEncoder());

        ch.pipeline().addLast("business",
            new SimpleChannelInboundHandler<Command>() {
                @Override
                protected void channelRead0(
                        ChannelHandlerContext ctx, Command command) {
                    String reply = "PING".equals(command.text())
                        ? "PONG" : "ACK";

                    ctx.writeAndFlush(new Command(reply))
                        .addListener(
                            ChannelFutureListener.CLOSE_ON_FAILURE);
                }

                @Override
                public void exceptionCaught(
                        ChannelHandlerContext ctx,
                        Throwable cause) {
                    cause.printStackTrace();
                    ctx.close();
                }
            }
        );
    }
}
```

Server bootstrap có thể sử dụng:

```java
EventLoopGroup boss = new NioEventLoopGroup(1);
EventLoopGroup workers = new NioEventLoopGroup();

try {
    Channel server = new ServerBootstrap()
        .group(boss, workers)
        .channel(NioServerSocketChannel.class)
        .childHandler(new CommandInitializer())
        .bind(9000)
        .sync() // Chỉ trong main thread, không trong event loop handler.
        .channel();

    server.closeFuture().sync();
} finally {
    boss.shutdownGracefully();
    workers.shutdownGracefully();
}
```

Đoạn bootstrap giả định import các lớp Netty tương ứng và nằm trong `main` có xử lý `InterruptedException`. Bộ ví dụ cần có cùng các class `Command`, `CommandDecoder`, `CommandEncoder` và `CommandInitializer` trên classpath. Mục tiêu là minh họa ranh giới trách nhiệm của codec, không phải một production server hoàn chỉnh.

Luồng inbound và outbound:

```mermaid
sequenceDiagram
    participant N as TCP / Channel
    participant F as LengthFieldBasedFrameDecoder
    participant D as CommandDecoder
    participant B as Business Handler
    participant E as CommandEncoder
    N->>F: ByteBuf TCP fragments
    F->>D: ByteBuf frame hoàn chỉnh
    Note over D: validate + tạo Command<br/>input ByteBuf auto-release
    D->>B: Command("PING")
    B->>E: ctx.writeAndFlush(Command("PONG"))
    E->>N: ByteBuf có length prefix
    Note over E: Command input được xử lý<br/>Output ByteBuf chuyển ownership outbound
```

### 7.5. Vì sao encoder nằm trước business handler?

Outbound event từ `ctx.writeAndFlush(...)` đi **ngược về phía HEAD** từ context hiện tại. Nếu `CommandEncoder` nằm **sau** business handler trên pipeline, nó có thể bị bỏ qua; Netty có thể không biết cách ghi thẳng object `Command` xuống socket.

Dùng `channel.writeAndFlush(...)` bắt đầu outbound từ phía tail; nó có thể đi qua nhiều outbound handler hơn. Nhưng thiết kế pipeline phải đúng cho cách ghi thực tế, không dựa vào việc đổi API để che lỗi thứ tự.

## 8. So sánh trực tiếp với ByteToMessageDecoder và MessageToByteEncoder

Để tránh dùng sai lớp, xét ba câu hỏi:

### 8.1. Input đã là một frame hoàn chỉnh chưa?

- **Chưa:** cần `ByteToMessageDecoder` hoặc framing decoder có sẵn để tích lũy byte.
- **Đã:** `MessageToMessageDecoder<ByteBuf>` phù hợp để parse frame thành object.

Một TCP read có thể chứa nửa frame hoặc nhiều frame. Không thể chỉ nhìn `msg.readableBytes()` của một callback rồi suy ra đúng một message ở tầng ứng dụng.

### 8.2. Outbound có cần tạo ByteBuf trực tiếp không?

- `MessageToByteEncoder<Command>` cho phép method `encode(ctx, Command, ByteBuf out)` ghi byte trực tiếp vào output buffer do framework quản lý theo contract.
- `MessageToMessageEncoder<Command>` cho phép tạo một hoặc nhiều outbound objects và thêm vào `List<Object> out`. Nếu output là `ByteBuf`, ứng dụng tạo và chuyển ownership rõ ràng.
- Với nhiều outbound messages (ví dụ tách thành nhiều packet), message-to-message tiện hơn.
- Với một cấu trúc byte duy nhất đơn giản, message-to-byte có thể dễ đọc hơn; chọn dựa vào contract và chi phí thật, không chỉ tên.

### 8.3. Muốn ghép cả decoder/encoder vào một class?

`MessageToMessageCodec<INBOUND_IN, OUTBOUND_IN>` có thể gộp logic hai chiều khi thực sự cần. Nhưng việc gộp codec **không thay đổi** quy tắc ownership: các input reference-counted được xử lý theo hợp đồng auto-release, output cần reference hợp lệ và lifecycle rõ ràng.

Với người mới, tách `CommandDecoder` và `CommandEncoder` thường giúp debug và kiểm thử dễ hơn, nhất là khi pipeline có TLS, compression, validation hoặc các protocol message type phức tạp.

## 9. Xử lý lỗi: input auto-release nhưng output chưa bàn giao thì sao?

Giả sử encoder tạo một `ByteBuf`, bắt đầu ghi header rồi phát hiện dữ liệu không hợp lệ. Input đã được framework quản lý, nhưng output mới tạo chưa được thêm vào `out` cần được giải phóng.

**Sai:**

```java
@Override
protected void encode(
        ChannelHandlerContext ctx, Command input, List<Object> out) {
    ByteBuf frame = ctx.alloc().buffer();
    frame.writeInt(100);
    validate(input); // Nếu ném lỗi, frame bị mất owner -> leak.
    out.add(frame);
}
```

**Đúng:**

```java
@Override
protected void encode(
        ChannelHandlerContext ctx, Command input, List<Object> out) {
    validate(input); // Xác minh trước khi cấp phát nếu có thể.

    ByteBuf frame = ctx.alloc().buffer();
    try {
        frame.writeInt(input.text().length());
        // Các bước ghi khác theo protocol cụ thể...
        out.add(frame); // Ownership đi vào out ở bước cuối.
    } catch (RuntimeException | Error error) {
        frame.release();
        throw error;
    }
}
```

Đoạn code dùng `validate` là một hàm ứng dụng tự định nghĩa, chỉ minh họa trình tự dọn tài nguyên. `String.length()` ở đây không phù hợp làm length prefix UTF-8 thực tế; ở ví dụ protocol hoàn chỉnh phía trên, length được tính từ số byte UTF-8.

### 9.1. Decoder ném exception thì input ra sao?

Với input được `MessageToMessageDecoder` chấp nhận, **lớp cơ sở vẫn xử lý release input theo cơ chế finally**, kể cả khi `decode` ném exception. Do đó, bên trong `decode` không thêm `msg.release()` ở catch để “chắc chắn dọn input”.

Nhưng các output tự cấp phát **chưa** thêm vào `out` vẫn là trách nhiệm của decoder. Ví dụ nếu bạn tạo `ByteBuf transformed = msg.copy()` rồi validation tiếp theo ném lỗi trước `out.add(transformed)`, phải release `transformed` trong nhánh lỗi.

### 9.2. Đã thêm một phần output rồi ném lỗi

Một decoder có thể tạo nhiều output. Nếu sau khi thêm output thứ nhất vào `out` lại ném lỗi khi làm output thứ hai, một số cơ chế codec sẽ vẫn chuyển các output đã thu thập hoặc thực hiện cleanup theo hợp đồng của phiên bản cụ thể. **Không tự suy đoán rằng toàn bộ output bị rollback**.

Thiết kế an toàn:

1. Validate toàn bộ cấu trúc khi có thể trước khi phát output.
2. Với multi-output, xác định rõ output nào đã được chuyển giao.
3. Nếu một object mới chưa được thêm vào `out`, release trong nhánh lỗi.
4. Không release lại output đã giao vào `out` chỉ vì lỗi phát sinh ở bước sau.
5. Kiểm thử case invalid message và case exception ở giữa quá trình chuyển đổi.

### 9.3. Khi input không khớp kiểu

Nếu decoder/encoder **không nhận** message theo bộ lọc type, framework có thể chuyển tiếp message nguyên bản thay vì tự giải phóng. Vì vậy, đừng dùng `MessageToMessageDecoder<SpecificType>` như một “bộ thu gom rác” cho mọi loại input.

Lỗi type mismatch nên được phát hiện qua hợp đồng pipeline, test và handler cuối xử lý kiểu không mong muốn, thay vì thả rơi object reference-counted.

## 10. Ownership khi truyền ByteBuf từ decoder qua nhiều handler

Trong một pipeline có nhiều tầng, reference count cần được theo dõi theo **ownership**, không theo số handler.

```text
[Framing Decoder]
   phát ByteBuf frame (refCnt=1, ownership chuyển downstream)
        |
        v
[MessageToMessageDecoder<ByteBuf>]
   parse frame, out.add(new Command(...))
   auto-release ByteBuf input -> refCnt=0
        |
        v
[BusinessHandler<Command>]
   xử lý Command; không có ByteBuf để release
        |
        v
[MessageToMessageEncoder<Command>]
   tạo ByteBuf response và out.add(response)
        |
        v
[Outbound/transport]
   nhận ownership response ByteBuf
   release khi hoàn tất ghi hoặc loại bỏ
```

Nếu decoder thay vì object Java tạo `retainedSlice`, ownership khác:

```text
ByteBuf frame input refCnt=1
    |
MessageToMessageDecoder:
    out.add(frame.retainedSlice(...)) -> refCnt=2
    |
framework auto-release input      -> refCnt=1
    |
consumer nhận slice               -> refCnt=1
    |
consumer release slice            -> refCnt=0
```

**Lưu ý:** một số implementation view có counter được chia sẻ thông qua reference gốc hoặc wrapper; không nên kiểm tra `refCnt()` của hai wrapper để suy diễn rằng đó là hai vùng nhớ tách biệt. Lời retain/release phải cân bằng theo ownership được chuyển giao.

## 11. SimpleChannelInboundHandler ở cuối pipeline

Sau một `MessageToMessageDecoder<ByteBuf>`, business handler thường nhận object `Command`. Có thể dùng:

```java
public final class CommandBusinessHandler
        extends SimpleChannelInboundHandler<Command> {

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, Command command) {
        ctx.writeAndFlush(new Command("ACK"));
        // Command không ReferenceCounted, không cần release.
    }
}
```

Với output vẫn là `ByteBuf`, `SimpleChannelInboundHandler<ByteBuf>` mặc định **auto-release** message mà nó chấp nhận sau `channelRead0`.

```java
public final class ConsumePayloadHandler
        extends SimpleChannelInboundHandler<ByteBuf> {

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, ByteBuf payload) {
        System.out.println("bytes=" + payload.readableBytes());
        // Không release thủ công: handler mặc định auto-release.
    }
}
```

Nếu business handler muốn giữ buffer qua callback bất đồng bộ, phải `retain/copy` trước khi callback kết thúc. Không đưa `payload` thẳng vào worker queue rồi để auto-release diễn ra như thường.

## 12. Async handoff: dữ liệu đi qua EventLoop và worker pool

Netty hướng đến callback ngắn, không chặn `EventLoop`. Một message decoder có thể tạo một object nghiệp vụ nhỏ để đưa sang worker, thay vì giữ nguyên `ByteBuf`. Đây thường là lựa chọn dễ quản lý:

```java
@Override
protected void decode(
        ChannelHandlerContext ctx, ByteBuf frame, List<Object> out) {
    // Chuyển payload về String immutable nhỏ.
    String text = frame.toString(StandardCharsets.UTF_8);
    out.add(new Command(text));

    // Input được auto-release, không giữ ByteBuf sang worker.
}
```

Nếu cần giữ một vùng byte lớn sang executor khác, hãy xác định owner và deadline.

### 12.1. Bàn giao một retained view cho consumer khác

```java
public final class PayloadViewDecoder
        extends MessageToMessageDecoder<ByteBuf> {

    @Override
    protected void decode(
            ChannelHandlerContext ctx, ByteBuf frame, List<Object> out) {
        if (frame.readableBytes() < 4) {
            throw new CorruptedFrameException("Missing payload header");
        }

        int magic = frame.readInt();
        if (magic != 0x01020304) {
            throw new CorruptedFrameException("Invalid magic");
        }

        // Chỉ phần payload được chuyển tiếp.
        out.add(frame.readRetainedSlice(frame.readableBytes()));
    }
}
```

Ở đây output là một retained view; decoder auto-release input, nhưng view vẫn giữ một reference sống. Consumer nhận view phải release sau khi xử lý. Nếu view đi vào worker queue, phải giải phóng ngay cả khi task bị hủy hoặc executor từ chối.

### 12.2. Tránh unbounded queue giữ ByteBuf

Một server có thể quản lý reference count đúng nhưng vẫn cạn bộ nhớ nếu `retainedSlice` bị giữ trong một hàng đợi dài hơn tốc độ xử lý downstream.

| Tầng | Cần giới hạn |
| --- | --- |
| Decoder frame | `maxFrameLength` và thời gian chờ frame |
| Message conversion | Kích thước output, số message phát từ một input |
| Worker queue | Số task, tổng byte giữ, timeout/cancellation |
| Mỗi channel | Số request pending và quota bộ nhớ |
| Outbound | `isWritable()`, write-buffer watermark và quota |
| JVM/container | Heap, direct memory, memory limit và leak detection |

Không dùng `retain()` để “khắc phục” backpressure. Retain chỉ kéo dài lifetime hợp lệ; **không làm downstream tiêu thụ nhanh hơn**.

### 12.3. Handoff và owner executor

Nếu một worker thread nhận kết quả và cần cập nhật trạng thái của channel:

```java
workerFuture.whenComplete((command, failure) -> {
    try {
        ctx.executor().execute(() -> {
            if (!ctx.channel().isActive()) {
                return;
            }
            if (failure != null) {
                ctx.fireExceptionCaught(failure);
                return;
            }
            ctx.writeAndFlush(command);
        });
    } catch (RejectedExecutionException shuttingDown) {
        // Dọn kết quả/resource mà worker còn sở hữu.
    }
});
```

Đây là snippet workflow; `workerFuture` là future của tác vụ ngoài event loop, `command` phải hợp lệ với outbound encoder, và `RejectedExecutionException` cần được import. Nếu kết quả chứa `ByteBuf`, nhánh channel inactive và executor rejection còn phải release reference chưa được chuyển vào outbound. Đừng tự release buffer đã được `ctx.writeAndFlush` tiếp nhận.

## 13. UDP và ByteBufHolder: auto-release không chỉ áp dụng ByteBuf

Với UDP, Netty có `io.netty.channel.socket.DatagramPacket`, chứa payload `ByteBuf` cùng địa chỉ sender/recipient. DatagramPacket là một dạng `ByteBufHolder` reference-counted.

`MessageToMessageDecoder<DatagramPacket>` có thể biến datagram thành object ứng dụng:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.socket.DatagramPacket;
import io.netty.handler.codec.MessageToMessageDecoder;

import java.net.InetSocketAddress;
import java.util.List;

public final class DatagramTextDecoder
        extends MessageToMessageDecoder<DatagramPacket> {

    @Override
    protected void decode(
            ChannelHandlerContext ctx,
            DatagramPacket packet,
            List<Object> out) {

        int length = packet.content().readableBytes();
        if (length > 1400) {
            // Input holder được auto-release, kể cả khi throw.
            throw new CorruptedFrameException("Oversized datagram");
        }

        byte[] copy = new byte[length];
        packet.content().getBytes(
            packet.content().readerIndex(), copy);

        out.add(new ReceivedDatagram(packet.sender(), copy));
    }
}

public final class ReceivedDatagram {
    private final InetSocketAddress sender;
    private final byte[] bytes;

    public ReceivedDatagram(InetSocketAddress sender, byte[] bytes) {
        this.sender = sender;
        this.bytes = bytes.clone(); // Giữ dữ liệu độc lập.
    }

    public InetSocketAddress sender() {
        return sender;
    }

    public byte[] bytes() {
        return bytes.clone(); // Tránh lộ dữ liệu mutable nội bộ.
    }
}
```

Hai class có thể nằm trong hai file Java riêng trong dự án thật. Đoạn code trên minh họa ownership; các import `CorruptedFrameException` và những dependency Netty tương ứng cần có.

Ở đây:

- `DatagramTextDecoder` nhận packet được chấp nhận.
- Nó copy nội dung thành mảng để output **không phụ thuộc lifetime ByteBuf**.
- Lớp cơ sở auto-release `DatagramPacket`, bao gồm content theo contract holder.
- Nếu muốn chuyển tiếp nguyên packet, phải `out.add(packet.retain())` hoặc dùng retained duplicate/holder API phù hợp.
- **Không gọi `packet.content().release()` rồi lại `packet.release()`** cho cùng ownership. Đó có thể là double-release.

UDP giữ ranh giới datagram, khác TCP byte stream, nhưng vẫn phải có giới hạn payload và xử lý loss/duplicate/reordering nếu protocol yêu cầu.

## 14. TLS, nén và thứ tự handler ảnh hưởng dữ liệu đầu vào

Trong pipeline TLS, `SslHandler` cần xử lý ciphertext và giải mã thành byte ứng dụng trước khi framing. Một cấu hình hợp lý:

```java
ch.pipeline().addLast(
    sslContext.newHandler(ch.alloc()),
    new LengthFieldBasedFrameDecoder(
        4 + CommandDecoder.MAX_PAYLOAD_BYTES, 0, 4, 0, 4),
    new CommandDecoder(),
    new CommandEncoder(),
    new CommandBusinessHandler()
);
```

Luồng inbound:

```text
TLS ciphertext
   → SslHandler giải mã
   → byte stream plaintext
   → framing thành ByteBuf message hoàn chỉnh
   → MessageToMessageDecoder<ByteBuf>
   → Command object
   → business logic
```

Luồng outbound đi ngược:

```text
Command object
   → MessageToMessageEncoder<Command>
   → ByteBuf có length prefix
   → SslHandler mã hóa thành TLS records
   → TCP transport
```

**Không release internal buffer của SslHandler** nếu ứng dụng không sở hữu reference đó. Application chỉ xử lý ownership của message đã được gửi đến handler của mình hoặc output chính nó tạo ra theo contract codec.

TLS có thể bổ sung các bước copy/transform, nên việc dùng retained view ở ứng dụng **không đồng nghĩa zero-copy end-to-end**. Tương tự, compression codec thường biến một input thành output mới và có lifecycle riêng; cần đọc hợp đồng của codec cụ thể, không tự suy luận rằng mọi codec đều có cùng quy tắc như MessageToMessageDecoder.

## 15. Kiểm thử bằng EmbeddedChannel: input được auto-release

`EmbeddedChannel` chạy pipeline trong bộ nhớ và cho phép kiểm tra input/output/reference count mà không mở socket thật. Trong các test sau, ta cố ý dùng `ByteBuf` để kiểm tra ownership sau khi decoder hoặc encoder chạy.

### 15.1. Decoder chuyển ByteBuf thành Command

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class CommandDecoderTest {
    @Test
    void decoderReleasesAcceptedInputAndEmitsCommand() {
        EmbeddedChannel channel =
            new EmbeddedChannel(new CommandDecoder());

        ByteBuf input = Unpooled.buffer();
        input.writeByte(1);
        input.writeShort(4);
        input.writeBytes("PING".getBytes(StandardCharsets.UTF_8));

        try {
            assertTrue(channel.writeInbound(input));

            // Input ByteBuf đã thuộc codec, lớp cơ sở auto-release.
            assertEquals(0, input.refCnt());

            Command output = channel.readInbound();
            assertNotNull(output);
            assertEquals("PING", output.text());
            assertNull(channel.readInbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
```

Test này gọi thẳng `CommandDecoder`, nên input là **payload của một frame hoàn chỉnh**, không có 4 byte length prefix ở ngoài. Bài kiểm thử end-to-end pipeline cần có framing decoder và đưa frame đầy đủ vào.

### 15.2. RetainedSlice còn hợp lệ sau auto-release input

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.MessageToMessageDecoder;
import org.junit.jupiter.api.Test;

import java.util.List;

import static org.junit.jupiter.api.Assertions.*;

class RetainedSliceDecoderTest {
    @Test
    void downstreamOwnsRetainedSlice() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new MessageToMessageDecoder<ByteBuf>() {
                @Override
                protected void decode(
                        ChannelHandlerContext ctx,
                        ByteBuf msg,
                        List<Object> out) {
                    out.add(msg.readRetainedSlice(2));
                }
            }
        );

        ByteBuf input = Unpooled.wrappedBuffer(
            new byte[] {7, 8, 9});

        try {
            assertTrue(channel.writeInbound(input));

            // Lớp decoder auto-release input ref ban đầu;
            // retained slice vẫn giữ một reference.
            assertEquals(1, input.refCnt());

            ByteBuf slice = channel.readInbound();
            assertNotNull(slice);
            try {
                assertEquals(2, slice.readableBytes());
                assertEquals(7, slice.readUnsignedByte());
                assertEquals(8, slice.readUnsignedByte());
            } finally {
                slice.release();
            }

            assertEquals(0, input.refCnt());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
```

Không tự release `input` trong test sau khi đã truyền vào `writeInbound()`, vì quyền sở hữu ban đầu đã được bàn giao cho pipeline. Test chỉ release retained output mà nó lấy từ inbound queue.

### 15.3. Encoder phát ByteBuf với length prefix

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class CommandEncoderTest {
    @Test
    void encodesCommandIntoOneLengthPrefixedFrame() {
        EmbeddedChannel channel =
            new EmbeddedChannel(new CommandEncoder());

        try {
            assertTrue(channel.writeOutbound(new Command("PING")));

            ByteBuf frame = channel.readOutbound();
            assertNotNull(frame);
            try {
                assertEquals(7, frame.readInt()); // 1 + 2 + 4
                assertEquals(1, frame.readUnsignedByte());
                assertEquals(4, frame.readUnsignedShort());
                assertEquals("PING",
                    frame.toString(
                        frame.readerIndex(), 4,
                        StandardCharsets.UTF_8));
                assertNull(channel.readOutbound());
            } finally {
                frame.release();
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
```

Vì `EmbeddedChannel.writeOutbound(...)` là helper có thể thực hiện write+flush, test này kiểm tra encoder output và ownership sau khi đọc message khỏi outbound queue. Nó không chứng minh cách kernel gửi TCP segments trong production.

### 15.4. Test validation failure vẫn release input

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class DecoderFailureOwnershipTest {
    @Test
    void invalidFrameDoesNotLeakInput() {
        EmbeddedChannel channel =
            new EmbeddedChannel(new CommandDecoder());

        ByteBuf invalid = Unpooled.buffer();
        invalid.writeByte(9);   // Version không được hỗ trợ.
        invalid.writeShort(0);

        try {
            assertThrows(RuntimeException.class,
                () -> channel.writeInbound(invalid));
            assertEquals(0, invalid.refCnt());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
```

Netty thường bọc lỗi codec vào `DecoderException` hoặc ném loại exception liên quan; ví dụ test bắt lớp cha `RuntimeException` để tập trung vào ownership, còn test chẩn đoán nên kiểm tra rõ nguyên nhân/frame validation theo version của ứng dụng.

### 15.5. Ma trận kiểm thử cần có

| Tình huống | Kỳ vọng |
| --- | --- |
| Accepted ByteBuf → Command | Input được auto-release, Command đi tiếp |
| Input không khớp type | Được chuyển tiếp theo contract, không auto-release sai |
| Decoder drop message | Input vẫn được release, không có output |
| Decoder phát hai output | Downstream nhận đúng thứ tự; ownership độc lập |
| Decoder gọi `out.add(msg)` không retain | Test phát hiện invalid ref-count |
| Decoder dùng `retainedSlice` | Output hợp lệ sau auto-release input |
| Decoder dùng `copy()` | Output độc lập khi nguồn thay đổi |
| Encoder ByteBuf → ByteBuf | Input auto-release, output có reference hợp lệ |
| Encoder phát frame theo protocol | Header, length, content đúng |
| Lỗi validation trong decoder | Input release, không có output không hợp lệ |
| Exception sau khi cấp phát output | Output chưa bàn giao được release |
| Channel đóng giữa quá trình async | Buffer trong queue ứng dụng được dọn |
| DatagramPacket không hợp lệ | Holder được auto-release |
| TCP fragment qua nhiều lần đọc | Framing decoder đợi đủ frame trước message decode |
| Pipeline bật TLS | Codec chỉ thấy plaintext sau khi TLS giải mã |
| Outbound write fail | Future phản ánh lỗi, Netty quản lý message đã nhận |

## 16. Các lỗi thường gặp và cách khắc phục

### Lỗi 1 — Release input thủ công trong decode/encode

```java
protected void decode(..., ByteBuf msg, List<Object> out) {
    ...
    msg.release(); // Sai nếu lớp codec tự release accepted input.
}
```

**Cách sửa:** xóa release trùng; chỉ release những tài nguyên riêng do chính method tạo ra và chưa chuyển ownership.

### Lỗi 2 — out.add(msg) mà không retain

```java
out.add(msg); // Input ByteBuf sẽ bị auto-release.
```

**Cách sửa:** `out.add(msg.retain())` khi forward cùng input; hoặc `out.add(msg.retainedSlice(...))` / `msg.copy()` theo lifetime mong muốn.

### Lỗi 3 — Không phân biệt framing và message decoding

Một TCP read mang nửa frame nhưng codec cố parse luôn rồi ném lỗi.

**Cách sửa:** thêm `LengthFieldBasedFrameDecoder`, `LineBasedFrameDecoder` hoặc parser có cumulation trước tầng message-to-message.

### Lỗi 4 — Encoder cấp output rồi ném exception

Output ByteBuf chưa vào `out`, không có owner release.

**Cách sửa:** validate sớm, dùng try/catch release object chưa bàn giao, đưa `out.add` ở cuối nhánh thành công.

### Lỗi 5 — Giải phóng output sau out.add

Downstream nhận buffer đã invalid.

**Cách sửa:** coi `out.add` là điểm giao ownership, không release output đó lần nữa.

### Lỗi 6 — Chuyển output hai lần

Codec thêm output vào `out` và tự gọi `ctx.fireChannelRead` hoặc `ctx.write` cho cùng object.

**Cách sửa:** chọn một cơ chế chuyển tiếp do codec quản lý; tránh duplicate message/side effect.

### Lỗi 7 — Giữ ByteBuf trong task async không retain

Callback kết thúc, decoder auto-release input; worker sau đó đọc buffer refCnt=0.

**Cách sửa:** trả object immutable đã giải mã, hoặc tạo retained view/copy và release trong worker ở mọi nhánh.

### Lỗi 8 — Không có giới hạn payload và số output

Một input độc hại có thể tạo quá nhiều message, ByteBuf hoặc task, làm quá tải executor.

**Cách sửa:** đặt maxFrameLength, giới hạn số message emitted, timeout, quotas per-channel/global và backpressure.

### Lỗi 9 — Dùng encoder để drop message mà không xử lý promise

Một input được encoder chấp nhận nhưng encoder không phát output, khiến thao tác ghi có thể thất bại theo contract Netty.

**Cách sửa:** chuyển chính sách lọc outbound thành handler được thiết kế rõ về promise và ownership; chỉ dùng encoder để chuyển đổi message hợp lệ.

### Lỗi 10 — Double-release DatagramPacket/content

Release `packet.content()` rồi release `packet`, hoặc release packet sau khi codec đã auto-release.

**Cách sửa:** tuân theo contract `ByteBufHolder`, chỉ release reference mà handler thực sự đang sở hữu.

### Lỗi 11 — Đặt encoder sai phía trong pipeline

Business handler gọi `ctx.writeAndFlush(Command)` nhưng encoder nằm sau business handler và không được duyệt.

**Cách sửa:** đặt encoder trước business handler theo hướng outbound, kiểm tra bằng `EmbeddedChannel`.

### Lỗi 12 — Chặn EventLoop khi chuyển đổi message

Trong `decode/encode`, gọi JDBC đồng bộ hoặc `Future.sync()` làm chậm mọi channel dùng chung loop.

**Cách sửa:** codec chỉ làm parsing/serialization nhanh, tác vụ nặng được offload có quota; callback chuyển kết quả về owner executor.

## 17. Quan sát memory và reference counting trong production

Không nên đợi tới khi gặp `OutOfDirectMemoryError` mới phát hiện lỗi ownership. Những tín hiệu đáng theo dõi:

| Tín hiệu | Điều cần chú ý |
| --- | --- |
| Netty resource leak warning | Có accepted input hoặc output bỏ quên release không? |
| Pooled/direct memory tăng | Buffer có bị giữ trong queue hoặc retained view quá lâu? |
| Số request pending | Có chặn producer khi downstream chậm? |
| Frame size distribution | Nhiều frame gần ngưỡng maxFrameLength? |
| Decoder exceptions | Input không hợp lệ, protocol desync, sai version/length |
| Encoder exceptions | Dữ liệu outbound không hợp lệ hoặc output không được phát |
| EventLoop latency | Codec parse/copy làm việc quá nặng? |
| Outbound pending bytes | Client chậm khiến message đã encode bị giữ lâu? |
| Handler/connection count | Cleanup resource khi channelInactive/handlerRemoved? |

Netty có `ResourceLeakDetector` với các mức như `SIMPLE`, `ADVANCED`, `PARANOID`. Có thể bật mức phù hợp trong test/staging, ví dụ:

```bash
java -Dio.netty.leakDetection.level=advanced -jar app.jar
```

Leak detector không bảo đảm phát hiện mọi leak ngay lập tức. Nếu một queue/static map còn giữ `ByteBuf`, wrapper vẫn reachable nên việc phát hiện có thể chậm hoặc không xuất hiện theo cơ chế lấy mẫu. Vì vậy vẫn cần đo bộ nhớ, queue, lifetime và viết test ownership.

## 18. Một phương pháp review codec theo quyền sở hữu

Khi review `MessageToMessageDecoder` hoặc `MessageToMessageEncoder`, kiểm tra theo trình tự:

1. **Input type:** codec nhận `ByteBuf`, `DatagramPacket`, object Java hay loại khác?
2. **Accepted input:** message có qua `acceptInboundMessage/acceptOutboundMessage` không? Nếu không, ai tiếp tục xử lý?
3. **Auto-release:** input được chấp nhận đã do lớp cơ sở release chưa? Có lời release trùng trong `decode/encode` không?
4. **Framing:** message đến đã hoàn chỉnh chưa? TCP partial read có được xử lý ở tầng trước không?
5. **Validation:** length, version, charset và quota được kiểm tra trước khi cấp phát/copy chưa?
6. **Output ownership:** mọi ByteBuf mới có được add vào `out` đúng một lần không? Nếu lỗi trước khi add, có cleanup không?
7. **Retained views:** output có dùng cùng storage input không? Có `retain()`/`retainedSlice()` khi cần không?
8. **Downstream:** ai consume và release output cuối? Có SimpleChannelInboundHandler autoRelease hay custom handler tương ứng không?
9. **Exception paths:** decoder/encoder thất bại ở giữa có leak hay phát output một phần gây sai protocol không?
10. **Async boundary:** có giữ reference-counted message sang worker pool hoặc timer không? Ai cleanup khi hủy/close?
11. **EventLoop:** codec có thao tác blocking/CPU nặng bất hợp lý không?
12. **Tests:** có chứng minh input refCnt đúng, output hợp lệ, error path và packetized TCP fragmented không?

### Các mẫu thiết kế nên nhớ

```text
ByteBuf -> Command:
  out.add(new Command(...))
  (input ByteBuf được codec auto-release)

ByteBuf -> retained view:
  out.add(msg.retainedSlice(...))
  (input auto-release, output giữ ref riêng)

ByteBuf -> copy:
  out.add(msg.copy())
  (input auto-release, copy có lifetime độc lập)

Command -> ByteBuf:
  create output; validate/write; out.add(output)
  (output chuyển ownership outbound)

DatagramPacket -> object:
  copy/decode content + metadata; out.add(object)
  (holder accepted input được codec auto-release)
```

## 19. Câu hỏi tự kiểm tra và bài thực hành

1. `MessageToMessageDecoder<ByteBuf>` có tự release input được chấp nhận không? Còn output được thêm vào `out` do ai sở hữu?
2. Vì sao `out.add(msg)` thường sai khi `msg` là ByteBuf được decoder/encoder auto-release?
3. Khi nào chọn `retain()`, `retainedSlice()` hoặc `copy()` để phát output?
4. `MessageToMessageDecoder` có tự lắp TCP frame bị chia qua nhiều read không? Cần lớp nào xử lý framing?
5. `MessageToMessageEncoder<Command>` và `MessageToByteEncoder<Command>` khác nhau ở kiểu output và trách nhiệm cấp phát như thế nào?
6. Nếu encoder tạo một ByteBuf rồi validation thất bại trước khi `out.add`, ai phải release ByteBuf đó?
7. Một decoder phát hai output từ một input. Tại sao không được thêm cùng một ByteBuf vào `out` hai lần mà không giữ thêm ownership?
8. Nếu decoder nhận message không khớp generic type, message đó có luôn bị auto-release không?
9. Vì sao business handler gọi `ctx.writeAndFlush(Command)` mà encoder đặt sau nó có thể bị bỏ qua?
10. Sau khi `CommandDecoder` tạo object Java từ ByteBuf và input được release, object Java có cần release không?
11. `DatagramPacket` khác ByteBuf thuần ở metadata và ownership như thế nào?
12. Có thể dùng `SimpleChannelInboundHandler<ByteBuf>` để giữ output qua worker thread không? Cần thực hiện điều gì?
13. Tại sao retainedSlice giữ lifetime nhưng không bảo đảm dữ liệu là snapshot bất biến?
14. Với pipeline TLS, `MessageToMessageDecoder<ByteBuf>` của ứng dụng nên nằm trước hay sau `SslHandler`?
15. Vì sao reference counting đúng không đủ khi hàng đợi worker không có giới hạn?
16. `EmbeddedChannel` kiểm tra được gì về auto-release và encode/decode, còn những điều gì cần TCP integration test?

**Bài tập thực hành:** triển khai giao thức length-prefix với `CommandDecoder`/`CommandEncoder`. Viết test `EmbeddedChannel` xác minh input ByteBuf được release sau khi decoder phát object, encoder phát đúng prefix và content, error path vẫn giải phóng input, và retainedSlice sống được qua bước auto-release. Thử cố tình viết `out.add(msg)` không retain để thấy lỗi ref count. Sau đó gắn framing decoder và thử đưa cùng một TCP frame thành nhiều mảnh inbound khác nhau; cuối cùng kiểm thử kết nối TCP thật, TLS khi phù hợp và một producer có quota để tránh quá tải.

## 20. Ghi nhớ

**`MessageToMessageDecoder` và `MessageToMessageEncoder` quản lý việc release input reference-counted mà chúng chấp nhận; `decode/encode` quản lý nội dung output và ownership của các object mới tạo.** Với `ByteBuf`, không tự release input thêm trong codec; muốn đưa chính input hoặc một view của nó vào `out` phải giữ reference hợp lệ bằng `retain()/retainedSlice()/retainedDuplicate()`, còn `copy()` tạo dữ liệu độc lập. Output đã được thêm vào `out` không được release lại bởi producer. Tách framing TCP khỏi chuyển đổi message, đặt encoder đúng vị trí outbound, xử lý lỗi/timeout/async cleanup và kiểm thử ref count bằng `EmbeddedChannel`. Khi kết hợp codec với TLS, UDP, backpressure và quản lý `EventLoop`, chính hợp đồng ownership rõ ràng giúp ứng dụng Netty xử lý dữ liệu ổn định mà không rò rỉ hoặc dùng lại vùng nhớ đã giải phóng.
