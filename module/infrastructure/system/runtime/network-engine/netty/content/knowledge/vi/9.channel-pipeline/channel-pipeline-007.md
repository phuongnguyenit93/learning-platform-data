# fireChannelRead và trách nhiệm chuyển tiếp inbound

## 1. Vấn đề: handler đọc được dữ liệu nhưng handler phía sau không bao giờ chạy

Trong một TCP server dùng Netty, bạn cấu hình pipeline:

```text
FrameDecoder → StringDecoder → LoggingHandler → BusinessHandler
```

Server nhận được dữ liệu; log ở `LoggingHandler` hiển thị message hợp lệ, nhưng `BusinessHandler` không được gọi. Mã của handler quan sát có thể trông như sau:

```java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    System.out.println("Received message: " + msg);
    // Quên chuyển tiếp thông điệp.
}
```

Đây không nhất thiết là lỗi của socket, `EventLoop`, TCP framing hay decoder. **Khi ghi đè `channelRead`, handler chịu trách nhiệm quyết định thông điệp inbound có được chuyển tiếp cho handler phía sau hay không.** Nếu không chuyển tiếp, sự kiện dừng ở handler hiện tại.

Sửa đúng:

```java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    System.out.println("Received message: " + msg);
    ctx.fireChannelRead(msg); // Chuyển tới inbound handler tiếp theo.
}
```

Mặc dù chỉ thêm một dòng, thay đổi này liên quan tới những quyết định kiến trúc rất quan trọng: quyền sở hữu `ByteBuf`, việc loại bỏ message không hợp lệ, cách phát tán các sự kiện inbound và tránh gửi lặp cùng một reference.

Trong học phần `RUNTIME_NETWORK_ENGINE_NETTY`, chủ đề **“fireChannelRead và trách nhiệm chuyển tiếp inbound”** thuộc chương **Pipeline**. Bạn sẽ sử dụng kiến thức này khi xây dựng client/server bất đồng bộ, sắp xếp `ChannelHandler`, thực hiện codec, TLS, TCP/UDP, quản lý reference counting và backpressure, đồng thời kiểm thử hành vi bằng `EmbeddedChannel` mà không chặn event loop.

## 2. Mô hình cơ bản: ChannelPipeline và ChannelHandlerContext

Mỗi `Channel` có một `ChannelPipeline`. Pipeline chứa những `ChannelHandlerContext` theo thứ tự đã đăng ký; mỗi context liên kết tới một handler và giúp Netty điều phối sự kiện.

Các khái niệm cần phân biệt:

| Thành phần | Trách nhiệm |
| --- | --- |
| `Channel` | Đại diện kết nối TCP, endpoint UDP hoặc một dạng kênh I/O |
| `ChannelPipeline` | Duy trì chuỗi các handler và đường đi của sự kiện |
| `ChannelHandler` | Thành phần xử lý những sự kiện inbound, outbound hoặc cả hai |
| `ChannelHandlerContext` | Ngữ cảnh vị trí một handler trong pipeline; cho phép chuyển sự kiện, ghi phản hồi và truy cập executor/channel |
| `channelRead(ctx, msg)` | Callback inbound khi một message được chuyển tới handler |
| `ctx.fireChannelRead(msg)` | Chuyển message tới inbound handler **tiếp theo sau context hiện tại** |

### 2.1. Inbound và outbound đi ngược hướng

```mermaid
flowchart LR
    H["HEAD<br/>transport"] --> D["FrameDecoder<br/>inbound"]
    D --> S["StringDecoder<br/>inbound"]
    S --> L["LoggingHandler<br/>inbound"]
    L --> B["BusinessHandler<br/>inbound"]
    B --> T["TAIL"]

    T -. "outbound write / flush" .-> B
    B -.-> E["StringEncoder<br/>outbound"]
    E -.-> H
```

Sơ đồ biểu diễn hướng logic. Khi ứng dụng ghi phản hồi bằng `ctx.writeAndFlush(...)`, điểm xuất phát và những outbound handler được duyệt phụ thuộc **vị trí context** trong pipeline, không phải chỉ phụ thuộc tên method.

**Inbound:** thông thường đi từ **HEAD về TAIL**. Khi handler gọi `ctx.fireChannelRead(msg)`, Netty tìm inbound handler kế tiếp ở phía TAIL.

**Outbound:** đi từ **TAIL về HEAD** hoặc bắt đầu từ context hiện tại rồi đi về HEAD, tùy gọi qua `Channel`/`ChannelPipeline` hay `ChannelHandlerContext`.

Vì vậy, `fireChannelRead` **không có nghĩa gửi message sang mạng**. Nó chuyển một sự kiện đã nhận **bên trong pipeline của cùng channel**.

### 2.2. Ví dụ thứ tự nhận message

Pipeline:

```text
HEAD
  → A: FrameDecoder
  → B: AuthenticationHandler
  → C: MetricsHandler
  → D: BusinessHandler
TAIL
```

Khi `A` phát một frame:

1. `A` gọi cơ chế chuyển message tới handler sau, thường qua `ctx.fireChannelRead(frame)` hoặc decoder đã tích hợp sẵn.
2. `B` nhận message, kiểm tra trạng thái xác thực.
3. Nếu hợp lệ, `B` gọi `ctx.fireChannelRead(frame)`.
4. `C` ghi nhận metric rồi gọi `ctx.fireChannelRead(frame)`.
5. `D` nhận message hoàn chỉnh và xử lý nghiệp vụ.

Nếu `B` quyết định không cho phép message đi tiếp, nó có thể **chủ động chặn message**, nhưng phải xử lý quyền sở hữu tài nguyên của message đúng cách. Việc quên chuyển tiếp vì sơ suất và chủ động chặn có kiểm soát là hai tình huống khác nhau.

## 3. `fireChannelRead` chính xác làm gì?

Khi gọi:

```java
ctx.fireChannelRead(msg);
```

Netty chuyển `msg` cho **inbound handler tiếp theo tính từ context `ctx`**. Nếu có các handler không triển khai inbound trên đường đi, Netty bỏ qua chúng để tìm handler phù hợp.

Các điểm cần nhớ:

- **Không đọc thêm từ socket.** `fireChannelRead` chuyển tiếp dữ liệu *đang có*, khác với `ctx.read()` yêu cầu tiếp tục đọc theo cơ chế channel.
- **Không gửi dữ liệu ra peer.** Để gửi phản hồi, dùng `ctx.write(...)`, `ctx.flush()` hoặc `ctx.writeAndFlush(...)`.
- **Không tự copy dữ liệu.** Thông thường, cùng một đối tượng `msg` được chuyển cho handler kế tiếp. Với `ByteBuf`, đó có thể là cùng một reference-counted object.
- **Không tự giải phóng `msg` tại điểm gọi.** Sau khi chuyển quyền xử lý, handler gửi cần tránh giải phóng hoặc sửa dữ liệu như thể mình vẫn sở hữu độc quyền.
- **Không nhất thiết đi tới handler cuối.** Bất kỳ inbound handler nào phía sau đều có thể xử lý, thay đổi, chuyển tiếp hoặc tiêu thụ message.
- **Không bảo đảm mỗi socket read tạo đúng một lần `channelRead` ở business handler.** Codec có thể tích lũy byte, phát nhiều frame hoặc không phát frame nào.

Một cách viết dễ hiểu:

```java
public final class TraceInboundHandler extends ChannelInboundHandlerAdapter {
    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        // Quan sát nhưng không giữ ownership của message.
        recordMetric(msg);
        ctx.fireChannelRead(msg);
    }

    private void recordMetric(Object msg) {
        // Tránh log toàn bộ payload chứa thông tin nhạy cảm.
        System.out.println("Inbound type = " + msg.getClass().getSimpleName());
    }
}
```

Ở đây `TraceInboundHandler` có trách nhiệm *quan sát và chuyển tiếp*. Nó **không** nhận nhiệm vụ giải phóng message, vì đã giao message cho pipeline phía sau.

## 4. Ba quyết định khi nhận một inbound message

Đối với một handler nhận `msg`, về mặt thiết kế có ba lựa chọn chính:

| Lựa chọn | Hành động | Trách nhiệm tài nguyên |
| --- | --- | --- |
| **Forward (chuyển tiếp)** | `ctx.fireChannelRead(msg)` | Giao ownership cho phần xử lý phía sau; không release tại handler gửi |
| **Consume (tiêu thụ)** | Xử lý message ở handler hiện tại, không forward | Nếu là reference-counted, phải giải phóng theo hợp đồng handler |
| **Transform (chuyển đổi)** | Tạo message mới, chuyển tiếp message mới | Giải phóng input nếu mình sở hữu, chuyển ownership output phù hợp |

### 4.1. Forward: giữ nguyên message

```java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    // Ví dụ ghi nhận thời điểm nhưng không giữ msg.
    lastSeenNanos = System.nanoTime();
    ctx.fireChannelRead(msg);
}
```

Nếu dùng `ChannelInboundHandlerAdapter`, việc ghi đè `channelRead` như trên đòi hỏi **tự chuyển tiếp**, vì callback mặc định không còn được gọi khi bạn ghi đè nó.

### 4.2. Consume: chặn message có chủ đích

Ví dụ gate nhận một `ByteBuf` chưa qua decoder và từ chối payload quá lớn:

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.util.ReferenceCountUtil;

public final class RawPayloadGate extends ChannelInboundHandlerAdapter {
    private static final int MAX_CHUNK_BYTES = 8192;

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        if (msg instanceof ByteBuf
                && ((ByteBuf) msg).readableBytes() > MAX_CHUNK_BYTES) {
            ReferenceCountUtil.release(msg); // Không forward: mình phải release.
            ctx.close();
            return;
        }

        ctx.fireChannelRead(msg); // Đúng quyền sở hữu: chỉ forward.
    }
}
```

**Giới hạn của ví dụ:** đây chỉ là giới hạn **một message inbound đã được phát tới gate**, không phải giới hạn kích thước frame TCP trên toàn bộ nhiều lượt đọc. Để giới hạn frame thật, cần framing decoder với `maxFrameLength` và quy tắc timeout/bộ nhớ. Mã minh họa giúp thấy cách **release khi không forward**.

### 4.3. Transform: tạo đối tượng mới

Ví dụ một handler nhận `ByteBuf`, đọc nội dung rồi tạo ra một `String` mới để chuyển tiếp:

```java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    if (!(msg instanceof ByteBuf)) {
        ctx.fireChannelRead(msg);
        return;
    }

    ByteBuf bytes = (ByteBuf) msg;
    try {
        String text = bytes.toString(StandardCharsets.UTF_8);
        ctx.fireChannelRead(text);
    } finally {
        bytes.release(); // Input đã tiêu thụ; output là String mới.
    }
}
```

Đây là minh họa ownership, **không phải decoder UTF-8 chuẩn cho TCP stream**. Nếu một ký tự UTF-8 bị chia qua hai lần đọc, chuyển từng `ByteBuf` thành `String` trước khi framing có thể giải mã sai. Trong hệ thống thật, dùng `ByteToMessageDecoder`/`StringDecoder` sau một framing decoder phù hợp.

## 5. Khác biệt giữa ChannelInboundHandlerAdapter và SimpleChannelInboundHandler

Hai lớp có hành vi về ownership khác nhau, đặc biệt với `ByteBuf`.

| Khía cạnh | `ChannelInboundHandlerAdapter` | `SimpleChannelInboundHandler<I>` |
| --- | --- | --- |
| Callback thường ghi đè | `channelRead(ctx, Object msg)` | `channelRead0(ctx, I msg)` |
| Lọc kiểu message | Lập trình viên tự kiểm tra | Chỉ xử lý message khớp kiểu/`acceptInboundMessage` |
| Tự giải phóng message được chấp nhận | **Không** | **Có mặc định** với `autoRelease=true` |
| Forward message | `ctx.fireChannelRead(msg)` | Nếu forward reference-counted input, thường cần `retain()` trước |
| Thích hợp | Handler quan sát, chuyển tiếp, hoặc quản lý ownership thủ công | Terminal handler tiêu thụ message một lần với ownership tự động |

### 5.1. ChannelInboundHandlerAdapter: không tự release

```java
public final class PassThrough extends ChannelInboundHandlerAdapter {
    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        ctx.fireChannelRead(msg);
    }
}
```

Một `ByteBuf` tới handler này sẽ đi tiếp mà không bị release tại đây. Nếu không forward, handler phải release/copy/quản lý riêng theo hợp đồng.

### 5.2. SimpleChannelInboundHandler: thường tự release sau channelRead0

```java
public final class DiscardBytes
        extends SimpleChannelInboundHandler<ByteBuf> {
    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
        System.out.println("Consumed " + msg.readableBytes() + " bytes");
        // Mặc định autoRelease=true: không cần release msg bằng tay.
    }
}
```

Sau khi `channelRead0` kết thúc, lớp cơ sở thực hiện auto-release đối với message được chấp nhận. Nếu tự gọi `msg.release()` trong callback trên rồi vẫn để auto-release, có nguy cơ **double release**.

### 5.3. Forward từ SimpleChannelInboundHandler: cần giữ thêm reference

**Sai với message reference-counted:**

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    ctx.fireChannelRead(msg);
    // Sau callback, SimpleChannelInboundHandler có thể auto-release msg,
    // trong khi handler phía sau vẫn được xem là đang sở hữu nó.
}
```

**Đúng khi vẫn để autoRelease mặc định:**

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    ctx.fireChannelRead(msg.retain());
    // retain(): +1 ref; auto-release ở handler hiện tại: -1 ref.
    // Phần pipeline phía sau vẫn giữ một reference hợp lệ.
}
```

Có thể dùng `retainedDuplicate()` hoặc `retainedSlice()` khi muốn chuyển một view phù hợp, nhưng phải hiểu rằng chúng có thể **chia sẻ vùng nhớ** với buffer gốc. Nếu downstream biến đổi nội dung trong khi upstream còn dùng, nên tạo bản sao độc lập khi cần.

Trường hợp message là `String` hoặc object không triển khai `ReferenceCounted`, auto-release thông thường không có tác động lên bộ nhớ của object đó. Tuy vậy, quy tắc chuyển tiếp một lần và không sửa object sau khi giao ownership vẫn hữu ích.

### 5.4. SimpleChannelInboundHandler không nhận kiểu phù hợp thì sao?

Handler kiểu `SimpleChannelInboundHandler<String>` không nhận mọi object trong callback `channelRead0`. Theo cơ chế lọc của lớp cơ sở, những message không được chấp nhận sẽ được chuyển tiếp cho handler sau. Đây là chi tiết quan trọng khi pipeline có nhiều kiểu message như HTTP request/chunk hoặc một protocol có cả control frame và data frame.

Không dùng `SimpleChannelInboundHandler<T>` với giả định sai rằng mọi object qua pipeline đều tự động bị handler này giải phóng.

## 6. Quá trình inbound qua decoder và pipeline

Trong TCP, những byte nhận được có thể bị chia/gộp khác ranh giới message. `ByteToMessageDecoder` và decoder triển khai trên nó có thể tích lũy inbound bytes rồi phát ra các message hoàn chỉnh; mỗi message thường được phát về phía pipeline qua cơ chế tương tự `fireChannelRead`.

Ví dụ pipeline:

```java
ch.pipeline().addLast(
    new LineBasedFrameDecoder(8192),
    new StringDecoder(StandardCharsets.UTF_8),
    new InboundMetricsHandler(),
    new CommandGateHandler(),
    new ReplyHandler(),
    new StringEncoder(StandardCharsets.UTF_8)
);
```

**Lưu ý về thứ tự:** nếu `ReplyHandler` gọi `ctx.writeAndFlush(String)`, `StringEncoder` cần nằm **phía trước ReplyHandler trên đường outbound** để được duyệt. Đoạn ở trên có encoder sau ReplyHandler và sẽ bị bỏ qua khi gọi từ context; đó là cách sắp xếp **không phù hợp**. Pipeline đúng:

```java
ch.pipeline().addLast(
    new LineBasedFrameDecoder(8192),            // Inbound: ByteBuf -> frame
    new StringDecoder(StandardCharsets.UTF_8),  // Inbound: frame -> String
    new StringEncoder(StandardCharsets.UTF_8),  // Outbound: String -> ByteBuf
    new InboundMetricsHandler(),                 // Inbound: quan sát và forward
    new CommandGateHandler(),                    // Inbound: chặn/forward
    new ReplyHandler()                           // Inbound: consume và trả lời
);
```

Với cách này, các luồng logic như sau:

```mermaid
sequenceDiagram
    participant S as TCP Socket
    participant F as LineBasedFrameDecoder
    participant D as StringDecoder
    participant M as MetricsHandler
    participant G as CommandGate
    participant B as ReplyHandler
    participant E as StringEncoder
    S->>F: ByteBuf "PING\\n"
    F->>D: ByteBuf frame "PING"
    D->>M: String "PING"
    M->>G: ctx.fireChannelRead("PING")
    G->>B: ctx.fireChannelRead("PING")
    B->>E: ctx.writeAndFlush("PONG\\n") - outbound
    E-->>S: ByteBuf bytes to socket
```

`LineBasedFrameDecoder` đảm nhận ranh giới frame; `StringDecoder` xử lý UTF-8 **sau framing**; các handler tiếp theo xử lý `String`, không còn phụ thuộc vào số lượt `channelRead` từ socket.

### Thứ tự handler thể hiện hợp đồng về kiểu

Nếu `CommandGateHandler` đòi nhận `String` mà được đặt **trước `StringDecoder`**, message thực tế có thể là `ByteBuf`. Nếu code ép kiểu không kiểm tra, nó có thể ném `ClassCastException` hoặc xử lý sai.

Thiết kế pipeline tốt cần tài liệu hóa:

- Handler đầu vào nhận kiểu gì?
- Handler phát ra kiểu gì?
- Có giữ ownership buffer hay chuyển tiếp không?
- Điều kiện nào được phép chặn message?
- Ai xử lý `exceptionCaught`, `channelReadComplete` và đóng kết nối?

## 7. Ví dụ Netty 4.x: quan sát, lọc lệnh rồi xử lý

Đây là một ví dụ đầy đủ về TCP server theo giao thức **mỗi lệnh một dòng UTF-8**. Bộ lọc chỉ chấp nhận lệnh `PING` và `ECHO <text>`. Thông điệp hợp lệ được chuyển tiếp tới business handler; thông điệp khác được tiêu thụ để trả lỗi, không đi tới business handler.

### 7.1. InboundMetricsHandler: quan sát và chuyển tiếp

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;

public final class InboundMetricsHandler
        extends ChannelInboundHandlerAdapter {
    private long forwardedMessages; // Mỗi channel có instance riêng.

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        forwardedMessages++;
        ctx.fireChannelRead(msg);
    }

    @Override
    public void channelReadComplete(ChannelHandlerContext ctx) {
        // Không nuốt mất sự kiện hoàn tất đợt đọc.
        ctx.fireChannelReadComplete();
    }

    public long count() {
        return forwardedMessages;
    }
}
```

Nếu `ChannelInitializer` tạo handler mới cho mỗi channel, biến `forwardedMessages` không bị lẫn giữa nhiều kết nối. Handler chạy trên event loop thông thường nên thao tác tăng biến trong callback không đòi hỏi `AtomicLong` trong chính luồng đó; nếu một thread khác cần đọc/ghi biến, phải có quy tắc thread-safety.

### 7.2. CommandGateHandler: lọc và quyết định forward

```java
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

public final class CommandGateHandler
        extends SimpleChannelInboundHandler<String> {
    @Override
    protected void channelRead0(ChannelHandlerContext ctx, String line) {
        boolean accepted =
            "PING".equals(line) || line.startsWith("ECHO ");

        if (!accepted) {
            // Chủ động consume một String, không forward xuống business.
            ctx.writeAndFlush("ERR: unsupported command\n")
               .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
            return;
        }

        ctx.fireChannelRead(line); // String không phải ReferenceCounted.
    }
}
```

Trong snippet trên, `line` là `String`. Dùng `SimpleChannelInboundHandler<String>` và chuyển tiếp `String` là hợp lý vì `String` không phải `ByteBuf` reference-counted. **Nếu `line` được thay bằng `ByteBuf`, phải thay đổi ownership**, ví dụ `ctx.fireChannelRead(msg.retain())`.

### 7.3. ReplyHandler: terminal consumer

```java
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

public final class ReplyHandler
        extends SimpleChannelInboundHandler<String> {
    @Override
    protected void channelRead0(ChannelHandlerContext ctx, String line) {
        String reply;
        if ("PING".equals(line)) {
            reply = "PONG\n";
        } else {
            reply = line.substring("ECHO ".length()) + "\n";
        }

        ctx.writeAndFlush(reply)
           .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        // Đã consume: không gọi fireChannelRead(line) nữa.
    }

    @Override
    public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
        // Đây là chính sách ví dụ: log rồi đóng kết nối.
        cause.printStackTrace();
        ctx.close();
    }
}
```

Handler cuối xử lý lệnh và **không chuyển tiếp inbound message nữa**. Điều đó khác với InboundMetricsHandler và CommandGateHandler.

### 7.4. Lắp các handler vào server

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;

public final class CommandServer {
    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();

        try {
            ServerBootstrap server = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline().addLast(
                            new LineBasedFrameDecoder(8192),
                            new StringDecoder(StandardCharsets.UTF_8),
                            new StringEncoder(StandardCharsets.UTF_8),
                            new InboundMetricsHandler(),
                            new CommandGateHandler(),
                            new ReplyHandler()
                        );
                    }
                });

            Channel listener = server.bind(9000).sync().channel();
            System.out.println("Server listening on port 9000");
            listener.closeFuture().sync();
        } finally {
            boss.shutdownGracefully();
            workers.shutdownGracefully();
        }
    }
}
```

Bài chạy với Netty 4.x tương thích, khi dự án khai báo dependency `netty-transport`, `netty-codec` và `netty-handler` cần thiết cho các class sử dụng.

Ví dụ khi một TCP client gửi ba dòng liên tiếp:

```text
PING
ECHO hello
DELETE everything
```

Server phản hồi dự kiến:

```text
PONG
hello
ERR: unsupported command
```

Bộ decoder có thể phát ba message `String` từ **một** lượt đọc socket hoặc từ nhiều lượt đọc khác nhau. Logic ở gate và business vẫn hoạt động theo từng message hoàn chỉnh do decoder phát ra.

**Phạm vi ví dụ:** lọc lệnh ở đây chỉ minh họa trách nhiệm chuyển tiếp/consume; không phải cơ chế xác thực hoặc phân quyền thực tế. Nếu có lệnh nhạy cảm, phải dùng authentication, authorization, TLS và kiểm tra đầu vào phù hợp.

## 8. Đừng gọi fireChannelRead hai lần cho cùng message

Một lỗi phổ biến khi ghi đè `ChannelInboundHandlerAdapter.channelRead`:

```java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg)
        throws Exception {
    ctx.fireChannelRead(msg);
    super.channelRead(ctx, msg); // SAI: mặc định lại forward thêm lần nữa.
}
```

Ở `ChannelInboundHandlerAdapter`, triển khai mặc định của `channelRead` chính là chuyển tiếp sự kiện. Vì thế lời gọi ở trên có thể gửi **cùng một message hai lần** tới downstream.

Hậu quả có thể là:

- Business handler thực hiện nghiệp vụ hai lần.
- Cùng một `ByteBuf` được downstream tiêu thụ/release hai lần, dẫn tới `IllegalReferenceCountException`.
- Request có side effect như thanh toán, ghi log nghiệp vụ, cập nhật trạng thái thiết bị bị xử lý trùng.
- Số lượt `channelRead` quan sát bị phóng đại, khiến việc chẩn đoán khó hơn.

Cách đúng là **chọn một trong hai**:

```java
// Cách 1: chủ động forward.
ctx.fireChannelRead(msg);

// Cách 2: dùng triển khai mặc định của lớp cha.
super.channelRead(ctx, msg);
```

Không gọi cả hai cho cùng một event. Cũng không vừa gọi `ctx.fireChannelRead(msg)` vừa gọi `ctx.pipeline().fireChannelRead(msg)`.

### Vì sao pipeline.fireChannelRead khác ctx.fireChannelRead?

- `ctx.fireChannelRead(msg)` tiếp tục từ **context hiện tại**, tới inbound handler kế tiếp.
- `ctx.pipeline().fireChannelRead(msg)` kích hoạt lại sự kiện inbound **từ đầu pipeline**.

Gọi phương thức thứ hai bên trong một handler đang xử lý `channelRead` có thể khiến chính handler đó nhận lại message, tạo vòng lặp/đệ quy hoặc xử lý trùng. `pipeline.fireChannelRead` hữu ích khi một thành phần bên ngoài cần **chủ động phát một inbound event từ HEAD**, ví dụ một số trường hợp kiểm thử hoặc tích hợp đặc biệt; nó không phải cách chuyển tiếp thông thường trong handler.

## 9. Ai release ByteBuf khi message dừng ở giữa pipeline?

Đây là câu hỏi thiết yếu vì Netty sử dụng `ByteBuf` theo **reference counting** trong nhiều transport và codec.

### 9.1. Bảng trách nhiệm

| Handler làm gì? | Với `ChannelInboundHandlerAdapter` | Với `SimpleChannelInboundHandler<ByteBuf>` mặc định |
| --- | --- | --- |
| Chỉ kiểm tra rồi chuyển tiếp | `ctx.fireChannelRead(msg)`; không release | `ctx.fireChannelRead(msg.retain())` để cân bằng auto-release |
| Tiêu thụ và bỏ message | `ReferenceCountUtil.release(msg)` | Thường không release bằng tay |
| Trả về payload mới | Release input mà handler sở hữu, forward output | Cần retain input nếu chuyển chính nó; hoặc tạo output mới |
| Giữ message để xử lý bất đồng bộ | Retain/copy nếu lifetime vượt ownership hiện tại, có đường release xác định | Retain/copy trước khi callback kết thúc; release khi tác vụ hoàn tất |

**Không nên dùng quy tắc “cứ gọi release trong finally ở mọi handler”.** Nếu handler đã chuyển tiếp đúng cùng `ByteBuf` cho downstream, release ở upstream khiến downstream có thể nhận buffer đã bị giải phóng.

### 9.2. Chặn và đóng connection

```java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    if (shouldReject(msg)) {
        ReferenceCountUtil.release(msg);
        ctx.close();
        return;
    }
    ctx.fireChannelRead(msg);
}
```

`shouldReject` là hàm policy do ứng dụng tự định nghĩa. Nếu handler nhận `ByteBuf` chưa đủ frame, việc reject dựa trên số byte một `channelRead` là chưa đủ cho an ninh; cần decoder giới hạn kích thước tổng frame và timeout.

### 9.3. Truyền message sang xử lý bất đồng bộ

Nếu phải xử lý `ByteBuf` trong thread pool khác:

```java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    if (!(msg instanceof ByteBuf)) {
        ctx.fireChannelRead(msg);
        return;
    }

    ByteBuf inbound = (ByteBuf) msg;
    // Handler này đang sở hữu inbound vì không forward.
    // Chuyển ownership vào task khác và bảo đảm release ở task đó.
    executor.execute(() -> {
        try {
            processWithoutBlockingEventLoop(inbound);
        } finally {
            inbound.release();
        }
    });
}
```

Đoạn này minh họa việc **chuyển quyền sở hữu** thay vì giữ để đọc trong callback. Cần xử lý trường hợp `executor.execute(...)` ném `RejectedExecutionException`: nếu task không được nhận, handler vẫn phải giải phóng `inbound`. Đồng thời không truy cập `ByteBuf` từ hai thread nếu không kiểm soát đồng bộ và reader/writer indices.

Trong hệ thống thực tế, không nên chuyển mọi message sang executor không giới hạn. Hãy dùng queue có quota, chính sách quá tải và gửi kết quả về event loop đúng cách để tránh race với vòng đời channel.

## 10. fireChannelReadComplete là sự kiện riêng

Netty có callback `channelReadComplete` cho một đợt xử lý đọc trên channel. Đây là **một inbound event riêng**, không phải message và không phải dấu kết thúc frame TCP.

```java
@Override
public void channelReadComplete(ChannelHandlerContext ctx) {
    recordReadBatchCompleted();
    ctx.fireChannelReadComplete();
}
```

Nếu ghi đè mà quên gọi `ctx.fireChannelReadComplete()`, handler phía sau có thể không nhận được sự kiện hoàn tất đợt đọc. Một ứng dụng dùng `write(...)` trong `channelRead` và chỉ `flush()` ở `channelReadComplete` có thể gặp tình trạng response chưa được đẩy như kỳ vọng.

### Một số sự kiện inbound khác

| Callback | Phương thức chuyển tiếp tương ứng |
| --- | --- |
| `channelRegistered` | `ctx.fireChannelRegistered()` |
| `channelActive` | `ctx.fireChannelActive()` |
| `channelRead` | `ctx.fireChannelRead(msg)` |
| `channelReadComplete` | `ctx.fireChannelReadComplete()` |
| `userEventTriggered` | `ctx.fireUserEventTriggered(evt)` |
| `channelWritabilityChanged` | `ctx.fireChannelWritabilityChanged()` |
| `channelInactive` | `ctx.fireChannelInactive()` |
| `channelUnregistered` | `ctx.fireChannelUnregistered()` |
| `exceptionCaught` | `ctx.fireExceptionCaught(cause)` nếu muốn chuyển tiếp lỗi |

`ChannelInboundHandlerAdapter` mặc định forward nhiều sự kiện inbound này. Khi ghi đè một callback, cần quyết định xem có chuyển tiếp hay chủ động consume.

Không phải mọi sự kiện đều buộc phải được forward trong mọi thiết kế. Chẳng hạn, một handler có thể cố ý xử lý lỗi rồi đóng channel; nhưng phải nêu rõ trách nhiệm và tác động tới các handler phía sau.

## 11. exceptionCaught và pipeline có nhiều handler

Một pipeline có decoder, xác thực, metric và nghiệp vụ có thể phát sinh lỗi ở nhiều tầng. Handler có thể xử lý lỗi tại nơi nó xuất hiện hoặc chuyển tiếp cho handler sau:

```java
@Override
public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
    // Log có ngữ cảnh, không nuốt lỗi một cách âm thầm.
    logFailure(cause);
    ctx.fireExceptionCaught(cause);
}
```

Hoặc nếu đây là handler chịu trách nhiệm cuối cùng về lỗi:

```java
@Override
public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
    cause.printStackTrace();
    ctx.close(); // Chủ động xử lý thay vì forward.
}
```

Hai phương án đều hợp lệ nếu phù hợp chính sách. Điều quan trọng là không chuyển tiếp lỗi nhiều lần hoặc nuốt lỗi mà không có hành động/quan sát nào.

**Ngoại lệ và ownership:** nếu handler đã nhận `ByteBuf` mà quyết định bỏ message do phát hiện lỗi, nó vẫn phải release buffer nếu không chuyển giao. Việc gọi `ctx.fireExceptionCaught(cause)` không tự thay thế việc xử lý ownership của inbound `msg`.

### Các lỗi decoder đặc biệt

`LineBasedFrameDecoder` có thể báo lỗi khi một dòng vượt giới hạn, còn `LengthFieldBasedFrameDecoder` có thể từ chối độ dài không hợp lệ. Lỗi framing nên được xử lý gần ranh giới giao thức, thường với chính sách ghi log ngắn gọn, đóng channel hoặc phản hồi lỗi có giới hạn.

Không giải quyết lỗi bằng cách nuốt exception rồi tiếp tục chuyển một frame đã bị phân tích sai sang business handler.

## 12. TLS và vị trí handler trong inbound pipeline

Khi client kết nối qua TLS, thường cần đặt `SslHandler` ở đầu đường inbound để chuyển ciphertext thành dữ liệu ứng dụng trước khi framing/decoding:

```java
ch.pipeline().addLast(
    sslContext.newHandler(ch.alloc()),
    new LineBasedFrameDecoder(8192),
    new StringDecoder(StandardCharsets.UTF_8),
    new StringEncoder(StandardCharsets.UTF_8),
    new InboundMetricsHandler(),
    new CommandGateHandler(),
    new ReplyHandler()
);
```

Ở chiều inbound, sơ đồ logic:

```text
TCP encrypted bytes
    ↓
SslHandler (giải mã TLS)
    ↓
LineBasedFrameDecoder (lắp đủ một dòng)
    ↓
StringDecoder (frame UTF-8 thành String)
    ↓
Metrics/Gate (quan sát và forward nếu hợp lệ)
    ↓
Business (consume message)
```

Trong chiều outbound, reply dạng `String` đi ngược qua `StringEncoder` và `SslHandler` phù hợp để được mã hóa.

Không đọc một đoạn byte TLS chưa giải mã rồi chuyển trực tiếp tới handler nghiệp vụ. Ngược lại, cũng không được coi ranh giới TLS record là ranh giới message ứng dụng; vẫn cần framing.

`SslHandler` có trạng thái phiên riêng theo channel. Nếu thêm handler động sau handshake hoặc thay đổi giao thức, cần bảo đảm pipeline được cấu hình trước khi những message liên quan đi qua; không dùng `pipeline.fireChannelRead` để tự “phát lại” ciphertext bừa bãi.

## 13. TCP, UDP và sự khác nhau của message inbound

### Với TCP

- Một `channelRead` tầng transport có thể chứa một phần, một hoặc nhiều logical messages.
- Framing decoder tích lũy hoặc tách byte, sau đó phát từng message xuống pipeline.
- Business handler nên nhận message đã qua decoder, không dựa vào từng lượt TCP read.

### Với UDP

- `DatagramChannel` thường phát `DatagramPacket` tới pipeline.
- Một datagram có ranh giới riêng; `DatagramPacket` chứa nội dung `ByteBuf` và metadata địa chỉ.
- Handler có thể chuyển tiếp toàn bộ `DatagramPacket` bằng `ctx.fireChannelRead(packet)` hoặc tiêu thụ và release phù hợp.
- UDP không bảo đảm gói đến nơi, thứ tự hay không trùng lặp. `fireChannelRead` không thay đổi những đặc tính đó.

Ví dụ handler quan sát UDP sender:

```java
public final class UdpTraceHandler extends ChannelInboundHandlerAdapter {
    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        if (msg instanceof DatagramPacket) {
            DatagramPacket p = (DatagramPacket) msg;
            System.out.println("Datagram from " + p.sender());
        }
        ctx.fireChannelRead(msg); // Forward cả DatagramPacket và ownership.
    }
}
```

`DatagramPacket` trong ví dụ là `io.netty.channel.socket.DatagramPacket`. Nếu đổi thành `SimpleChannelInboundHandler<DatagramPacket>`, cần chú ý auto-release của `DatagramPacket` và retain trước khi forward nếu muốn chuyển cùng packet tới downstream.

## 14. EventLoop, thread-safety và backpressure

### 14.1. fireChannelRead không tự tạo thread mới

Khi một inbound handler gọi `ctx.fireChannelRead(msg)` trên event loop, việc chuyển tiếp thông thường tiếp tục đi theo các context executor mà pipeline cấu hình. Đối với pipeline thông thường cùng event loop, đây là các callback tuần tự và cần chạy nhanh.

Nếu một handler được gắn với `EventExecutorGroup` khác, Netty có thể chuyển sự kiện sang executor đó, ảnh hưởng đến lịch thực thi và yêu cầu ownership. Không nên giả định mọi callback ở mọi context luôn chạy trên cùng một thread khi đã cấu hình offload.

**Không dùng `Thread.sleep()`, gọi JDBC đồng bộ hoặc thực hiện vòng lặp CPU lớn trong `channelRead`.** Việc đó làm chậm các channel khác trên event loop và ảnh hưởng latency, timeout, TLS handshake và backpressure.

### 14.2. Không forward khác với tạm ngừng đọc

Khi handler **consume** message bằng cách không gọi `fireChannelRead`, nó chỉ chặn message hiện tại đi tới downstream. Điều đó **không** đồng nghĩa đã ra lệnh cho socket ngừng nhận thêm dữ liệu.

Muốn điều tiết inbound khi downstream chậm, có thể cân nhắc:

- Kiểm tra queue ứng dụng, byte pending, số tác vụ đang chạy.
- Điều chỉnh `ChannelConfig.setAutoRead(false)` trên channel và chủ động đọc lại bằng `ctx.read()`/`channel.read()` theo chính sách.
- Duy trì giới hạn kích thước frame, tốc độ request và thời gian chờ.
- Khi gửi response, quan sát `isWritable()` và write buffer watermarks để không đẩy vô hạn byte ra kênh chậm.

**`ctx.fireChannelRead` và `ctx.read()` là hai việc khác nhau.** Một cái chuyển tiếp message đã có, cái kia yêu cầu đọc thêm theo cơ chế I/O. Khi `AUTO_READ=false`, cần thiết kế rõ khi nào tiếp tục `read()`; nếu không, kết nối có thể dừng tiến triển.

### 14.3. Đừng biến pipeline thành hàng đợi không giới hạn

Nếu một handler giữ hàng nghìn `ByteBuf` chờ xử lý mà không giới hạn, việc không forward chúng ngay không loại bỏ áp lực bộ nhớ. Mọi message được giữ phải có owner, quota, timeout và cơ chế release khi channel đóng.

Đối với một kết nối có nhiều request pending, không nên dùng `fireChannelRead` để tự phát lại cùng message chỉ vì downstream chưa kịp xử lý. Hãy thiết kế flow control/queue có trạng thái rõ ràng.

## 15. Kiểm thử fireChannelRead bằng EmbeddedChannel

`EmbeddedChannel` cho phép đưa inbound message qua pipeline **không cần socket thật**, hữu ích để kiểm tra thứ tự handler, số lượt chuyển tiếp và reference count.

### 15.1. Kiểm tra một frame được forward đúng một lần

Ví dụ JUnit 5 dưới đây gửi một dòng bị chia thành hai lượt inbound. `LineBasedFrameDecoder` chỉ phát `String` khi nhận đủ delimiter; handler đo metric chuyển tiếp một lần; terminal consumer nhận đúng một lệnh.

```java
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;

import static org.junit.jupiter.api.Assertions.*;

class InboundForwardingTest {
    @Test
    void forwardsOneDecodedMessageExactlyOnce() {
        AtomicInteger forwarded = new AtomicInteger();
        List<String> received = new ArrayList<>();

        EmbeddedChannel channel = new EmbeddedChannel(
            new LineBasedFrameDecoder(1024),
            new StringDecoder(StandardCharsets.UTF_8),
            new ChannelInboundHandlerAdapter() {
                @Override
                public void channelRead(
                        ChannelHandlerContext ctx, Object msg) {
                    forwarded.incrementAndGet();
                    ctx.fireChannelRead(msg);
                }
            },
            new SimpleChannelInboundHandler<String>() {
                @Override
                protected void channelRead0(
                        ChannelHandlerContext ctx, String msg) {
                    received.add(msg); // Consume, không forward nữa.
                }
            }
        );

        try {
            channel.writeInbound(
                Unpooled.copiedBuffer("PI", StandardCharsets.UTF_8));
            assertTrue(received.isEmpty());

            channel.writeInbound(
                Unpooled.copiedBuffer("NG\n", StandardCharsets.UTF_8));

            assertEquals(1, forwarded.get());
            assertEquals(1, received.size());
            assertEquals("PING", received.get(0));

            // Terminal handler đã consume; không có message còn dư.
            assertNull(channel.readInbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
```

Trong test, số lượt `writeInbound()` là **hai**, còn business nhận **một** logical message. `fireChannelRead` không bị gọi hai lần từ handler metric và không làm phát lại byte khi chưa đủ frame.

### 15.2. Kiểm tra forwarding ByteBuf khi autoRelease

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class RetainedForwardingTest {
    @Test
    void retainedForwardIsValidAfterChannelRead0() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new SimpleChannelInboundHandler<ByteBuf>() {
                @Override
                protected void channelRead0(
                        ChannelHandlerContext ctx, ByteBuf msg) {
                    ctx.fireChannelRead(msg.retain());
                }
            }
        );

        try {
            ByteBuf input = Unpooled.wrappedBuffer(new byte[] {1, 2, 3});
            assertTrue(channel.writeInbound(input));

            ByteBuf forwarded = channel.readInbound();
            try {
                assertNotNull(forwarded);
                assertEquals(1, forwarded.refCnt());
                assertEquals(3, forwarded.readableBytes());
                assertEquals(1, forwarded.readUnsignedByte());
                assertNull(channel.readInbound());
            } finally {
                if (forwarded != null) {
                    forwarded.release();
                }
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
```

Giải thích reference count:

1. `input` ban đầu có ref count bằng 1.
2. `msg.retain()` tăng ref count lên 2 trước khi chuyển tiếp.
3. `SimpleChannelInboundHandler` tự release một reference khi `channelRead0` kết thúc; còn 1 reference.
4. Test đọc message từ inbound queue, kiểm tra và release reference cuối cùng.

Nếu bỏ `retain()`, `ByteBuf` chuyển tới inbound queue có thể bị auto-release trước khi test dùng nó.

**Giới hạn kiểm thử:** `EmbeddedChannel` kiểm tra pipeline, không xác minh TCP packetization, DNS, TLS handshake thực, socket-level backpressure hoặc thời gian thực thi event loop khi có nhiều kết nối. Các tình huống đó cần kiểm thử tích hợp và đo tải.

### 15.3. Bảng tình huống nên có

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Handler quan sát gọi `fireChannelRead` đúng một lần | Terminal handler nhận đúng một message |
| Handler không forward | Downstream không được gọi; nếu consume `ByteBuf` thì release đúng |
| Handler gọi `fireChannelRead` và `super.channelRead` | Test phát hiện xử lý trùng, sửa lỗi trước khi deploy |
| SimpleChannelInboundHandler<ByteBuf> forward không retain | Test lộ lỗi ref count/ownership |
| SimpleChannelInboundHandler<ByteBuf> forward có retain | Ref count hợp lệ tới consumer cuối |
| Một dòng TCP bị chia qua hai inbound chunks | Decoder chỉ phát message sau khi đủ delimiter |
| Hai dòng trong một chunk TCP | Handler nhận hai message theo thứ tự |
| Handler chuyển `ByteBuf` sang `String` | Input release, output được forward chính xác |
| Handler nuốt `channelReadComplete` | Test cho thấy downstream thiếu sự kiện read complete |
| Handler ném exception | Error handler nhận hoặc xử lý lỗi đúng chính sách |
| Channel đóng trước khi task async xử lý xong | Buffer còn giữ được release và promise được hoàn tất |
| UDP inbound `DatagramPacket` | Sender/recipient metadata giữ nguyên khi forward |

## 16. Các lỗi phổ biến và cách sửa

**Lỗi 1 — Ghi đè `channelRead` mà không forward.** Downstream không nhận message. Nếu chỉ quan sát, gọi `ctx.fireChannelRead(msg)` đúng một lần.

**Lỗi 2 — Forward hai lần.** Gọi cả `ctx.fireChannelRead(msg)` và `super.channelRead(ctx, msg)` tạo xử lý lặp. Chọn một đường.

**Lỗi 3 — Gọi `pipeline.fireChannelRead` bên trong handler.** Sự kiện đi từ HEAD và có thể quay lại chính handler đang xử lý. Dùng `ctx.fireChannelRead` để đi tiếp.

**Lỗi 4 — Release ByteBuf ngay sau khi forward.** Downstream có thể nhận buffer đã mất reference hợp lệ. Forward là chuyển quyền sở hữu, không release ở upstream.

**Lỗi 5 — Forward ByteBuf từ SimpleChannelInboundHandler mà không retain.** Auto-release xảy ra khi callback kết thúc. Cần retain hoặc dùng thiết kế ownership khác.

**Lỗi 6 — Consume ByteBuf trong ChannelInboundHandlerAdapter nhưng không release.** Tích lũy direct memory/heap buffer, có thể gây leak. Nếu consume, phải release theo hợp đồng.

**Lỗi 7 — Handler nhận sai kiểu message.** Lỗi cast do đặt handler trước decoder hoặc sắp xếp codec sai. Định nghĩa rõ input/output type cho từng tầng.

**Lỗi 8 — Quên forward channelReadComplete.** Handler phía sau không thấy read complete, một batch write/flush có thể bị chậm. Chuyển event tiếp nếu không chủ động consume.

**Lỗi 9 — Nuốt exception không log hoặc xử lý.** Lỗi decoder/auth không tới error handler. Thiết kế exception policy và điều kiện đóng rõ ràng.

**Lỗi 10 — Nghĩ fireChannelRead làm socket đọc tiếp.** Nó chỉ phát message trong pipeline. Muốn đọc thêm, sử dụng cơ chế read/AUTO_READ phù hợp.

**Lỗi 11 — Làm việc blocking trong handler.** Khi event loop bị chặn, các channel khác chậm, timer trễ và timeout tăng. Offload đúng chỗ, giới hạn queue.

**Lỗi 12 — Dùng chung handler có mutable per-connection state.** Các kết nối có thể dùng chung counter/auth state ngoài ý muốn. Tạo instance riêng hoặc kiểm soát `@Sharable` chặt chẽ.

**Lỗi 13 — Giữ ByteBuf trong task async mà không bảo đảm release nếu executor từ chối.** Phải xử lý cả nhánh queue đầy và channel đóng.

**Lỗi 14 — Dựa vào kích thước từng ByteBuf để giới hạn message TCP.** Một frame có thể trải qua nhiều read; giới hạn phải nằm tại decoder/framing.

## 17. Câu hỏi tự kiểm tra

1. `ctx.fireChannelRead(msg)` tìm handler nào và bắt đầu ở vị trí nào trong pipeline?
2. Khác biệt cốt lõi giữa `ctx.fireChannelRead(msg)`, `ctx.read()` và `ctx.writeAndFlush(msg)` là gì?
3. Vì sao một handler log được message nhưng business handler phía sau không thấy?
4. Khi nào **cố ý** không gọi `fireChannelRead` là đúng? Khi đó phải làm gì với `ByteBuf`?
5. Vì sao gọi `super.channelRead(ctx, msg)` sau `ctx.fireChannelRead(msg)` gây nguy cơ xử lý trùng?
6. Với `SimpleChannelInboundHandler<ByteBuf>` mặc định, tại sao cần `retain()` khi forward chính `msg`?
7. Tại sao đặt `StringDecoder` sau một handler chỉ xử lý `String` thường là sai?
8. Trong pipeline có `SslHandler` và `LineBasedFrameDecoder`, hai handler này nên được sắp xếp thế nào cho inbound?
9. `channelReadComplete` có phải dấu kết thúc một message TCP không? Tại sao vẫn có thể quan trọng với batching outbound?
10. Nếu một inbound handler chuyển message qua một executor riêng, cần bảo đảm điều gì về ownership và thread-safety?
11. Một `DatagramPacket` UDP được forward qua pipeline sẽ mang theo những metadata nào?
12. Vì sao `EmbeddedChannel` giúp bắt lỗi forward/release nhưng không kiểm tra được packet loss TCP/UDP của hệ thống mạng?
13. Nếu một handler đã consume một `ByteBuf` và muốn báo lỗi, tại sao `fireExceptionCaught` không thay thế được `release()`?
14. Khi một handler gọi `ctx.pipeline().fireChannelRead(msg)` thay vì `ctx.fireChannelRead(msg)`, rủi ro lớn nhất là gì?

**Bài tập thực hành:** dùng `EmbeddedChannel` xây dựng pipeline gồm `LineBasedFrameDecoder`, `StringDecoder`, một handler đếm, một gate nhận `PING`/`ECHO` và business handler. Viết test chứng minh message bị chia qua nhiều lần `writeInbound` chỉ được xử lý đúng một lần. Thử cố tình bỏ `ctx.fireChannelRead` và quan sát test thất bại; sửa lại. Sau đó đổi input thành `ByteBuf`, so sánh `ChannelInboundHandlerAdapter` với `SimpleChannelInboundHandler<ByteBuf>` để kiểm tra reference count trước/sau `retain()` và `release()`. Cuối cùng, triển khai server TCP thật và xác minh pipeline hoạt động khi có nhiều kết nối.

## 18. Ghi nhớ

**`ctx.fireChannelRead(msg)` chuyển một inbound message tới handler inbound tiếp theo sau context hiện tại.** Khi ghi đè `channelRead`, mỗi handler phải chọn rõ: chuyển tiếp, tiêu thụ hoặc biến đổi. Nếu chuyển tiếp một `ByteBuf`, không release ở upstream; nếu tiêu thụ, phải giải phóng theo hợp đồng. `ChannelInboundHandlerAdapter` không auto-release, trong khi `SimpleChannelInboundHandler` mặc định auto-release message được chấp nhận và cần `retain()` khi chuyển tiếp cùng reference-counted message. Đừng forward hai lần, đừng dùng `pipeline.fireChannelRead` để “đi tiếp”, và đừng lẫn `fireChannelRead` với đọc socket hoặc gửi outbound. Kiểm thử bằng `EmbeddedChannel` giúp xác minh thứ tự handler, số lượt xử lý và ownership trước khi chạy server TCP/UDP thực tế.
