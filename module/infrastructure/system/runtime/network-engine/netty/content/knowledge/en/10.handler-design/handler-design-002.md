# SimpleChannelInboundHandler và kiểu thông điệp nhận

## 1. Vì sao kiểu thông điệp quyết định thiết kế Handler?

Trong chương **Thiết kế Handler**, một câu hỏi rất thực tế khi xây dựng server Netty là: *“Nếu handler chỉ xử lý `String`, tại sao trên đường truyền lại là `ByteBuf`? Handler có tự giải mã không? Và khi xử lý xong ai giải phóng dữ liệu?”*

`SimpleChannelInboundHandler<I>` là một lớp cơ sở cho **inbound handler chỉ quan tâm tới kiểu message `I`**. Nó hỗ trợ hai hành vi quan trọng:

1. **Lọc kiểu nhận:** message phù hợp kiểu `I` được chuyển tới `channelRead0(ctx, I msg)`; message **không phù hợp** được chuyển tiếp tới inbound handler kế tiếp.
2. **Quản lý vòng đời input được chấp nhận:** theo cấu hình mặc định, sau khi `channelRead0` kết thúc, handler tự gọi cơ chế release cho message đầu vào đã được nó xử lý.

Trong module **RUNTIME_NETWORK_ENGINE_NETTY**, điều này liên kết trực tiếp với `EventLoop`, `Channel`, `ChannelPipeline`, codec cho TCP/UDP, `ByteBuf`, reference counting, TLS, backpressure và kiểm thử `EmbeddedChannel`. Một handler chọn đúng kiểu và quản lý ownership đúng sẽ giúp tránh lỗi *message chưa decode*, *memory leak* và *use-after-release*.

Sau khi học, bạn cần:

- Giải thích chính xác `SimpleChannelInboundHandler<String>` nhận gì và **không** nhận gì.
- Phân biệt `SimpleChannelInboundHandler<I>` với `ChannelInboundHandlerAdapter`.
- Dự đoán sự kiện `channelRead` khi message khớp hoặc không khớp kiểu.
- Sử dụng `autoRelease`, `retain()`, `copy()` và `ReferenceCountUtil.release()` đúng vòng đời.
- Thiết kế pipeline TCP, UDP, HTTP và WebSocket với kiểu message ở mỗi tầng.
- Kiểm thử dispatch, forwarding và reference count bằng `EmbeddedChannel`.

## 2. `SimpleChannelInboundHandler<I>` hoạt động ở tầng nào?

### 2.1. Kiểu Java của message khác với byte trên đường truyền

TCP chỉ cung cấp **luồng byte**. Khi Netty nhận dữ liệu, message ban đầu thường là `ByteBuf`. Muốn nghiệp vụ nhận `String`, ta cần một decoder đặt trước handler:

```mermaid
flowchart LR
    A["TCP socket<br/>byte stream"] --> B["ByteBuf thô"]
    B --> C["LineBasedFrameDecoder"]
    C --> D["ByteBuf của một frame"]
    D --> E["StringDecoder UTF-8"]
    E --> F["String"]
    F --> G["SimpleChannelInboundHandler<String>"]
    G --> H["Xử lý nghiệp vụ và phản hồi"]
```

`SimpleChannelInboundHandler<String>` **không tự biến `ByteBuf` thành `String`**. Nó chỉ kiểm tra **đối tượng Java đã đến vị trí của nó**. Nếu pipeline thiếu `StringDecoder` hoặc đặt sai thứ tự, message vẫn có thể là `ByteBuf` và **không được xử lý** bởi `channelRead0(ctx, String)`.

Với UDP, message có thể là `DatagramPacket`. Với HTTP, sau codec/aggregator, message có thể là `HttpRequest`, `HttpContent` hoặc `FullHttpRequest`. Với WebSocket, message có thể là `TextWebSocketFrame` hay `BinaryWebSocketFrame`. **Kiểu generic phải khớp với kiểu phát ra từ các handler phía trước.**

### 2.2. Cú pháp và vai trò

Ví dụ handler chỉ xử lý chuỗi:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

public final class EchoStringHandler
        extends SimpleChannelInboundHandler<String> {

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, String message) {
        ctx.writeAndFlush("ECHO:" + message + "\n");
    }
}
```

Ở đây:

- `<String>` là **kiểu message được handler chấp nhận**, không phải kiểu của Channel.
- `channelRead0(...)` chỉ chạy khi input được `acceptInboundMessage(...)` chấp nhận.
- Vì handler xử lý `String` (không triển khai `ReferenceCounted`), tác động của auto-release lên String về cơ bản không có gì để giải phóng.
- Lệnh `ctx.writeAndFlush(String)` cần **outbound encoder** như `StringEncoder` ở phía HEAD so với context của handler, nếu gửi lên TCP socket thật.
- Handler chạy trên executor gắn với context; khi không gán executor khác, với NIO server thường là `EventLoop` của Channel. Không gọi blocking JDBC, `Thread.sleep()` hay `Future.get()` tại đây.

### 2.3. Đặc điểm của kiểu `I`

Kiểu `I` quyết định **phạm vi nhận của handler**:

| Handler | Một số message được chấp nhận | Message không khớp |
| --- | --- | --- |
| `SimpleChannelInboundHandler<String>` | `String` | `ByteBuf`, `Integer`, `DatagramPacket` |
| `SimpleChannelInboundHandler<ByteBuf>` | Các đối tượng implement `ByteBuf` | `String`, `FullHttpRequest` |
| `SimpleChannelInboundHandler<FullHttpRequest>` | `FullHttpRequest` và lớp triển khai phù hợp | `HttpRequest` thường, `HttpContent` rời |
| `SimpleChannelInboundHandler<DatagramPacket>` | `DatagramPacket` phù hợp | `ByteBuf` trần, `String` |
| `SimpleChannelInboundHandler<WebSocketFrame>` | Các subtype của `WebSocketFrame` | `HttpRequest`, `String` |
| `SimpleChannelInboundHandler<TextWebSocketFrame>` | `TextWebSocketFrame` | `BinaryWebSocketFrame` |

Netty kiểm tra **quan hệ kiểu lúc runtime**, không đối chiếu tên class thành chuỗi. Khi `I` là interface hoặc superclass, đối tượng là subtype phù hợp vẫn được chấp nhận. Chẳng hạn, một handler nhận `WebSocketFrame` có thể nhận nhiều loại frame; một handler nhận riêng `TextWebSocketFrame` sẽ không mặc nhiên nhận frame nhị phân.

## 3. Cơ chế dispatch: `channelRead`, `acceptInboundMessage` và `channelRead0`

### 3.1. Luồng xử lý trong lớp cơ sở

Về mặt ý tưởng, `SimpleChannelInboundHandler<I>` thực hiện logic tương đương:

```java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg)
        throws Exception {
    boolean release = true;
    try {
        if (acceptInboundMessage(msg)) {
            // Chuyển msg đã khớp sang I và gọi callback nghiệp vụ.
            channelRead0(ctx, (I) msg);
        } else {
            // Handler này không nhận: đưa cho inbound handler kế tiếp.
            release = false;
            ctx.fireChannelRead(msg);
        }
    } finally {
        if (autoRelease && release) {
            ReferenceCountUtil.release(msg);
        }
    }
}
```

Đây là **mã giải thích nguyên lý**, không sao chép nguyên văn implementation của một phiên bản Netty. Cơ chế đáng nhớ:

1. Netty gọi `channelRead(ctx, Object msg)` theo luồng inbound.
2. `acceptInboundMessage(msg)` xem handler có nhận kiểu object hay không.
3. **Nếu khớp:** chạy `channelRead0(ctx, I msg)`.
4. **Nếu không khớp:** gọi `ctx.fireChannelRead(msg)`, để handler sau có cơ hội xử lý; handler này **không release** message vừa forward.
5. **Nếu khớp và bật auto-release:** sau callback (kể cả đường exception), giải phóng reference đầu vào theo quy tắc `ReferenceCountUtil.release`.

**Điểm dễ nhầm nhất:** message không khớp **không bị SimpleChannelInboundHandler tự động drop hay release**. Nó được chuyển tiếp. Nếu đến tận cuối pipeline mà không ai xử lý, Netty có thể báo message không được xử lý và giải phóng nếu reference-counted theo cơ chế pipeline; điều đó vẫn là lỗi thiết kế luồng dữ liệu nếu ứng dụng mong handler nhận message này.

### 3.2. Sơ đồ quyết định

```mermaid
flowchart TD
    A["channelRead(ctx, Object msg)"] --> B{"acceptInboundMessage(msg)?"}
    B -->|Có| C["channelRead0(ctx, I msg)"]
    C --> D{"autoRelease?"}
    D -->|true, mặc định| E["ReferenceCountUtil.release(msg)"]
    D -->|false| F["Handler/consumer tự quản lý ownership"]
    B -->|Không| G["ctx.fireChannelRead(msg)"]
    G --> H["Inbound handler kế tiếp"]
```

Không suy từ việc handler khai báo `<String>` rằng **mọi message được đưa qua pipeline đều là String**. Kiểu `Object` là giao diện đầu vào chung của `channelRead`; handler chỉ lựa chọn một tập message nhất định.

### 3.3. Khi nào cần can thiệp `acceptInboundMessage`?

Phần lớn trường hợp **không cần override**: generic `I` đã biểu diễn kiểu muốn xử lý. Nếu handler cần lọc thêm điều kiện ứng dụng, có thể override và kết hợp phép lọc kiểu ban đầu:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

public final class CommandHandler
        extends SimpleChannelInboundHandler<String> {

    @Override
    public boolean acceptInboundMessage(Object msg) throws Exception {
        return super.acceptInboundMessage(msg)
                && ((String) msg).startsWith("CMD:");
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, String cmd) {
        ctx.writeAndFlush("ACCEPTED:" + cmd + "\n");
    }
}
```

Nếu input là `String` nhưng **không** bắt đầu bằng `CMD:`, handler sẽ forward input như một message không được chấp nhận. Do đó, phải **có handler phía sau xử lý message còn lại** hoặc chủ ý kết thúc xử lý ở một nơi xác định. Nếu muốn **từ chối và hủy** một request sai định dạng, hãy chọn chiến lược tiêu thụ, báo lỗi và giải phóng phù hợp; đơn thuần return `false` không đồng nghĩa gửi lỗi cho client.

Không override `acceptInboundMessage` để luôn trả true mà không kiểm tra kiểu, vì `channelRead0(ctx, String)` có thể nhận đối tượng không thực sự là String qua cast, dẫn đến `ClassCastException`. Phép lọc phải giữ đúng contract kiểu `I`.

### 3.4. Generic ở runtime: những điều cần thận trọng

Netty sử dụng cơ chế matcher kiểu để tìm tham số generic của handler cụ thể. Cách đơn giản và dễ dự đoán nhất là khai báo **subclass cụ thể**:

```java
public final class PingHandler
        extends SimpleChannelInboundHandler<String> {
    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, String msg) {
        // Chỉ nhận String.
    }
}
```

Dùng anonymous class với generic cụ thể cũng rõ ràng:

```java
new SimpleChannelInboundHandler<ByteBuf>() {
    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, ByteBuf msg) {
        // Xử lý ByteBuf.
    }
};
```

Ngược lại, cấu trúc `class GenericHandler<T> extends SimpleChannelInboundHandler<T>` rồi khởi tạo `new GenericHandler<String>()` có thể khiến việc suy ra `T` ở runtime không đúng như kỳ vọng vì **type erasure**. Hãy sử dụng subclass đóng kiểu cụ thể hoặc constructor/matcher phù hợp API của phiên bản Netty khi cần thiết kế generic sâu hơn. Không dùng raw type `SimpleChannelInboundHandler` vì dễ đánh mất tính an toàn kiểu.

## 4. Phân biệt với `ChannelInboundHandlerAdapter`

Hai lớp thường dùng nhưng **không thay thế lẫn nhau một cách máy móc**.

| Tiêu chí | `SimpleChannelInboundHandler<I>` | `ChannelInboundHandlerAdapter` |
| --- | --- | --- |
| Cách nhận message | Lọc kiểu `I` và gọi `channelRead0`. | Nhận `Object` trong `channelRead`. |
| Khi không khớp kiểu | Tự forward bằng `fireChannelRead`. | Handler tự quyết định logic; mặc định của adapter là forward. |
| Khi đã nhận và xử lý | Có thể tự release input (mặc định true). | **Không** tự release input đã bị override và tiêu thụ. |
| Chuyển tiếp message | Cần chú ý retain nếu accepted input reference-counted sẽ auto-release. | Nếu forward ownership bằng `fireChannelRead(msg)`, không tự release lại. |
| Phù hợp | Terminal consumer của một kiểu message cụ thể, protocol handler. | Logging/filter tổng quát, handler muốn quản lý mọi kiểu và ownership. |
| Rủi ro điển hình | Use-after-release khi giữ `ByteBuf` sang async task. | Memory leak khi tiêu thụ `ByteBuf` mà quên release. |

Ví dụ observer chỉ ghi metric và forward:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;

public final class MessageCountHandler
        extends ChannelInboundHandlerAdapter {

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        // Đếm/instrument nhẹ, không giữ reference đến msg.
        ctx.fireChannelRead(msg); // Chuyển ownership, không release lại.
    }
}
```

Ví dụ handler chủ đích tiêu thụ mọi input và không forward:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.util.ReferenceCountUtil;

public final class ConsumeAndDropHandler
        extends ChannelInboundHandlerAdapter {

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        try {
            // Chính sách minh họa: không forward msg.
            // Xử lý nhẹ hoặc đếm loại message được hủy.
        } finally {
            ReferenceCountUtil.release(msg);
        }
    }
}
```

Nếu quên `ReferenceCountUtil.release(msg)` trong ví dụ thứ hai, dữ liệu có reference counting có thể bị leak. Nếu thêm release vào ví dụ thứ nhất sau `fireChannelRead`, consumer phía sau có thể nhận dữ liệu đã bị giải phóng.

## 5. Ví dụ TCP server: từ ByteBuf sang String rồi xử lý theo kiểu

### 5.1. Mô hình pipeline

Với TCP line protocol, mỗi message được kết thúc bằng newline `\n`:

```text
HEAD
  LineBasedFrameDecoder(8192)       ByteBuf -> ByteBuf một dòng
  StringDecoder(UTF-8)             ByteBuf -> String
  StringEncoder(UTF-8)             String  -> ByteBuf (outbound)
  EchoStringHandler                nhận String, trả String
TAIL
```

**Inbound** đi từ HEAD tới TAIL; **outbound** đi từ vị trí write ngược về HEAD. Ở đây `StringEncoder` nằm trước `EchoStringHandler`, vì vậy `ctx.writeAndFlush(String)` từ handler sẽ gặp encoder khi đi ngược pipeline.

### 5.2. Code TCP echo hoàn chỉnh

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import java.nio.charset.StandardCharsets;

public final class TypedEchoServer {

    static final class EchoHandler
            extends SimpleChannelInboundHandler<String> {

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, String message) {
            ctx.writeAndFlush("ACK:" + message + "\n")
               .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            cause.printStackTrace();
            ctx.close();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        NioEventLoopGroup boss = new NioEventLoopGroup(1);
        NioEventLoopGroup workers = new NioEventLoopGroup(2);
        Channel listener = null;

        try {
            listener = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 128)
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline().addLast(
                            new LineBasedFrameDecoder(8192)
                        );
                        ch.pipeline().addLast(
                            new StringDecoder(StandardCharsets.UTF_8)
                        );
                        ch.pipeline().addLast(
                            new StringEncoder(StandardCharsets.UTF_8)
                        );
                        ch.pipeline().addLast(new EchoHandler());
                    }
                })
                .bind("127.0.0.1", 8080)
                .sync()               // Chỉ trong main thread.
                .channel();

            System.out.println("Listening on 127.0.0.1:8080");
            listener.closeFuture().sync();
        } finally {
            if (listener != null) listener.close().sync();
            workers.shutdownGracefully().sync();
            boss.shutdownGracefully().sync();
        }
    }
}
```

Với một TCP client gửi byte UTF-8 `hi\n`, pipeline tạo `String "hi"` cho `EchoHandler`, rồi gửi `ACK:hi\n`. Nếu client gửi `h`, sau đó `i\n` thành hai chunk TCP, `LineBasedFrameDecoder` đợi đủ delimiter trước khi `StringDecoder` phát ra chuỗi.

**Giới hạn demo:** chỉ chạy trên loopback, chưa có TLS, xác thực, giới hạn request in-flight, idle timeout hoặc chính sách bảo vệ khi producer/consumer quá tải. `LineBasedFrameDecoder(8192)` giới hạn kích thước frame theo điều kiện của codec, nhưng không thay thế quota connection, queue và memory. Không đặt JDBC blocking, `Thread.sleep()` hay `ChannelFuture.sync()` trong `EchoHandler`.

### 5.3. Điều gì xảy ra khi thiếu StringDecoder?

Xóa `StringDecoder` nhưng vẫn giữ `EchoHandler extends SimpleChannelInboundHandler<String>`:

```text
TCP bytes -> LineBasedFrameDecoder -> ByteBuf
                                    |
                                    +-> EchoHandler<String>
                                            Không khớp kiểu.
                                            Forward tới handler sau.
```

Khi đó `channelRead0(ctx, String)` **không chạy**. Đây không phải lỗi do UTF-8, cũng không phải bằng chứng TCP chưa nhận byte; là **sai kiểu Java tại điểm vào handler**. Nếu không có handler phía sau, tail pipeline sẽ xử lý message không được tiêu thụ theo chính sách Netty. Cần **thêm decoder hoặc đổi kiểu generic và logic handler**, không ép cast `(String) msg`.

## 6. Auto-release và ReferenceCounted: quy tắc sở hữu đầu vào

### 6.1. Mặc định `autoRelease = true`

Constructor thông thường của `SimpleChannelInboundHandler<I>` dùng auto-release. Sau khi handler **chấp nhận** message và `channelRead0` kết thúc, Netty thực hiện tương đương `ReferenceCountUtil.release(msg)`.

- Với `String`, lệnh release không có tác dụng vì String không implement `ReferenceCounted`.
- Với `ByteBuf`, nếu không có reference khác đang giữ hợp lệ, `refCnt` giảm về 0 và buffer **không còn được truy cập**.
- Với `DatagramPacket`, `FullHttpRequest`, `WebSocketFrame` có nội dung reference-counted, việc release wrapper có thể giải phóng nội dung byte bên trong theo contract của loại message.
- Nếu `channelRead0` ném exception, auto-release input đã được chấp nhận vẫn được thực hiện qua đường `finally` của lớp cơ sở.

Vì thế, **auto-release là hành vi theo đối tượng được chấp nhận**, không đồng nghĩa tự đóng Channel, đóng TCP connection hay release tất cả buffer ứng dụng đã cấp phát.

### 6.2. Sơ đồ quyền sở hữu

```mermaid
sequenceDiagram
    participant P as Pipeline
    participant H as SimpleChannelInboundHandler<ByteBuf>
    participant N as Handler tiếp theo / outbound
    P->>H: channelRead(ByteBuf refCnt=1)
    H->>H: acceptInboundMessage = true
    H->>H: channelRead0(ctx, msg)
    alt chỉ tiêu thụ tại H
        H->>H: xử lý trong callback
        Note over H: Callback kết thúc
        H->>H: autoRelease -> refCnt=0
    else chuyển msg sang N
        H->>H: msg.retain() -> refCnt=2
        H->>N: fireChannelRead(msg) hoặc writeAndFlush(msg)
        Note over H: Callback kết thúc
        H->>H: autoRelease -> refCnt=1
        Note over N: N có trách nhiệm chuyển tiếp/giải phóng reference còn lại
    end
```

**Một biến Java giữ `ByteBuf` không đồng nghĩa giữ một reference count mới.** `ByteBuf other = msg` không tăng `refCnt`; nếu cần message sống sau callback, phải copy hoặc retain theo thiết kế ownership.

### 6.3. Bảng contract theo trường hợp

| Handler nhận message | Xử lý | Ai release? |
| --- | --- | --- |
| `SimpleChannelInboundHandler<String>` chấp nhận String | Chỉ đọc chuỗi và trả lời | Auto-release là no-op cho String. |
| `SimpleChannelInboundHandler<ByteBuf>` chấp nhận ByteBuf, chỉ đọc trong callback | Không forward | Lớp cơ sở auto-release input sau callback. |
| `SimpleChannelInboundHandler<ByteBuf>` chấp nhận và forward cùng buffer | `ctx.fireChannelRead(msg.retain())` | Lớp cơ sở release reference ban đầu; consumer sau release reference đã retain. |
| `SimpleChannelInboundHandler<ByteBuf>` chấp nhận và echo cùng buffer | `ctx.writeAndFlush(msg.retain())` | Lớp cơ sở release inbound; outbound pipeline/receiver tiếp quản reference còn lại. |
| `SimpleChannelInboundHandler<String>` nhận ByteBuf không khớp | Tự forward không gọi `channelRead0` | Handler sau hoặc tail chịu ownership; handler hiện tại **không** release. |
| `ChannelInboundHandlerAdapter` tiêu thụ ByteBuf, không forward | Xử lý rồi bỏ | Handler hiện tại phải release bằng `ReferenceCountUtil.release`. |
| `SimpleChannelInboundHandler<ByteBuf>(false)` tiêu thụ ByteBuf | Đã tắt auto-release | Chính handler có trách nhiệm release hoặc chuyển ownership đúng contract. |

### 6.4. Tắt autoRelease khi thực sự cần

Constructor cho phép lựa chọn `false`:

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

public final class ManuallyReleasingHandler
        extends SimpleChannelInboundHandler<ByteBuf> {

    public ManuallyReleasingHandler() {
        super(false); // Không tự release input đã chấp nhận.
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, ByteBuf msg) {
        try {
            int size = msg.readableBytes();
            // Xử lý ByteBuf hoàn toàn trong callback.
        } finally {
            msg.release();
        }
    }
}
```

Tắt auto-release **không giúp một ByteBuf tự sống mãi**; nó chuyển hoàn toàn trách nhiệm release sang code ứng dụng. Khi đã dùng `super(false)`, phải quyết định rõ mọi nhánh success, exception, task rejection và forwarding. Không tắt chế độ này chỉ vì không hiểu vì sao buffer bị giải phóng: trước tiên hãy xác định đúng ownership.

## 7. Forward message từ `channelRead0`: khi nào cần retain?

Một `SimpleChannelInboundHandler<I>` thường được dùng làm terminal consumer. Nhưng đôi khi handler muốn quan sát rồi chuyển một message đã nhận đến handler kế tiếp.

### 7.1. Forward sai: thông điệp có thể bị release sau callback

```java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf msg) {
    // SAI: lớp cơ sở sẽ auto-release input khi callback kết thúc.
    ctx.fireChannelRead(msg);
}
```

Nếu handler sau nhận message một cách bất đồng bộ, nó có thể đụng vào buffer đã về `refCnt=0`. Ngay cả khi có vẻ chạy được khi test đơn giản, đây là **vi phạm contract ownership**, dễ tạo bug phụ thuộc lịch thực thi.

### 7.2. Forward đúng: giữ một reference cho người nhận tiếp

```java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf msg) {
    ctx.fireChannelRead(msg.retain());
}
```

- `retain()` tăng `refCnt` từ 1 lên 2 trong trường hợp thông thường.
- `fireChannelRead(...)` đưa ownership của reference bổ sung tới handler inbound kế tiếp.
- Sau callback, lớp cơ sở auto-release reference đầu vào, đưa `refCnt` về 1.
- Handler nhận tiếp phải forward, consume và release, hoặc chuyển ownership hợp lệ; nếu không sẽ leak.

**Khác biệt quan trọng:** khi message **không khớp `I`**, `SimpleChannelInboundHandler` đã tự forward mà **không auto-release nó**; vì vậy không cần tự retain chỉ để “sửa” đường chuyển tiếp mặc định này.

### 7.3. Echo ByteBuf ra outbound

```java
public final class EchoBytesHandler
        extends SimpleChannelInboundHandler<ByteBuf> {

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, ByteBuf inbound) {
        // Một reference sống cho outbound.
        ctx.writeAndFlush(inbound.retain());
    }
}
```

Ở đây `ctx.writeAndFlush` gửi dữ liệu từ context hiện tại **về phía HEAD** qua các outbound encoder phía trước. Nếu cần encoder hoặc `SslHandler`, hãy bảo đảm chúng thực sự nằm trên đường outbound; `ctx.channel().writeAndFlush` lại bắt đầu từ TAIL và có thể đi qua thêm outbound handler phía sau context.

Không gọi `inbound.release()` thêm một lần trong callback mặc định, vì lớp cơ sở sẽ tự release reference inbound. Với `EmbeddedChannel`, khi test đọc buffer outbound bằng `readOutbound()`, chính test phải release buffer đó sau khi sử dụng.

## 8. Giữ message cho công việc bất đồng bộ: copy hoặc retain

Đây là nơi lỗi `IllegalReferenceCountException` xuất hiện thường xuyên nhất.

### 8.1. Anti-pattern: đưa input vào executor mà không giữ ownership

```java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf msg) {
    executor.execute(() -> parseAndStore(msg)); // SAI!
}
```

Callback trả về nhanh, lớp cơ sở release message đã được chấp nhận. Worker có thể chạy muộn và truy cập bộ nhớ không còn thuộc nó.

### 8.2. Cách đơn giản: copy dữ liệu có lifetime riêng

```java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf msg) {
    byte[] snapshot = new byte[msg.readableBytes()];
    msg.getBytes(msg.readerIndex(), snapshot); // Không dịch readerIndex.

    try {
        workers.execute(() -> {
            // Snapshot độc lập với vòng đời ByteBuf inbound.
            // Công việc này chạy trên bounded worker executor.
            try {
                String result = blockingLookup(snapshot);
                ctx.executor().execute(() -> {
                    if (ctx.channel().isActive()) {
                        ctx.writeAndFlush(result + "\n");
                    }
                });
            } catch (Exception error) {
                ctx.executor().execute(() -> {
                    if (ctx.channel().isActive()) {
                        ctx.writeAndFlush("ERROR\n");
                    }
                });
            }
        });
    } catch (java.util.concurrent.RejectedExecutionException overloaded) {
        ctx.close();
    }
}
```

Đây là **snippet phương pháp**: `workers` là executor **có queue hữu hạn**, `blockingLookup(byte[])` và encoder phản hồi `String` phải được ứng dụng cung cấp. Code production còn cần xử lý executor shutdown, request deadline, timeout, kết quả hoàn thành sai thứ tự, queue giới hạn theo client và lỗi write. Các lệnh `ctx.executor().execute` nên được bảo vệ khi executor đang shutting down. Không dùng `Thread.sleep()` hoặc `Future.get()` trong `channelRead0`.

Ưu điểm: không cần giữ `ByteBuf` qua callback; nhược điểm: tốn bộ nhớ heap và chi phí sao chép. Cần đặt **frame size limit** trước khi copy.

### 8.3. Retain để tránh copy khi ownership đã rõ

```java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf msg) {
    ByteBuf owned = msg.retainedDuplicate();
    try {
        workers.execute(() -> {
            try {
                processReadOnly(owned);
            } finally {
                owned.release();
            }
        });
    } catch (java.util.concurrent.RejectedExecutionException rejected) {
        owned.release();
        ctx.close();
    }
}
```

`retainedDuplicate()` tạo một view có chỉ số riêng, **chia sẻ vùng nhớ** và tăng reference count. Nó không bảo đảm an toàn khi nhiều thread cùng sửa vùng byte chung. Bên nhận phải release đúng một lần theo ownership đã nhận, kể cả nhánh lỗi. Nếu xử lý nhiều request trên một connection bằng executor song song, phải giải quyết **thứ tự phản hồi** khi protocol yêu cầu.

### 8.4. Không nên dùng auto-release làm cơ chế backpressure

Auto-release chỉ giải phóng **input mà handler đã xử lý**; nó không giới hạn queue công việc, số message đang chờ, số byte outbound hay bộ nhớ do application tự copy. Khi producer nhanh hơn consumer, cần admission control, bounded queue, in-flight limit, timeout và phản ứng với `Channel.isWritable()`.

## 9. Các kiểu message cụ thể trong TCP, UDP, HTTP và WebSocket

### 9.1. TCP: ByteBuf và message framing

Trong pipeline TCP:

```text
TCP socket
  -> ByteBuf từ transport
  -> LengthFieldBasedFrameDecoder
  -> ByteBuf một frame (đã loại header nếu cấu hình)
  -> MessageToMessageDecoder<ByteBuf> hoặc StringDecoder
  -> String / Request object
  -> SimpleChannelInboundHandler<Request>
```

TCP **không giữ ranh giới message**. Một lần `channelRead` có thể nhận nửa frame hoặc hai frame nối liền; vì vậy handler kiểu `String`, `Request` không nên tự suy ranh giới chỉ từ chunk byte thô. Decoder đặt trước giúp tránh đọc thiếu header, vượt `readableBytes` và cấp phát không giới hạn.

Đối với một protocol nhị phân, có thể viết một `MessageToMessageDecoder<ByteBuf>` chuyển frame thành `Request` và tiếp theo là `SimpleChannelInboundHandler<Request>`. Nếu `Request` chứa giữ lại `ByteBuf` thay vì copy payload, decoder phải chuyển ownership đúng; tránh release input của decoder rồi để `Request` trỏ vào vùng dữ liệu đã giải phóng.

### 9.2. UDP: nhận DatagramPacket, không phải String tự động

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.socket.DatagramPacket;
import java.nio.charset.StandardCharsets;

public final class UdpEchoHandler
        extends SimpleChannelInboundHandler<DatagramPacket> {

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, DatagramPacket packet) {
        String message = packet.content()
            .toString(StandardCharsets.UTF_8);

        // Response có buffer ĐỘC LẬP để auto-release input an toàn.
        ByteBuf response = ctx.alloc().buffer();
        response.writeCharSequence("ACK:" + message,
                                   StandardCharsets.UTF_8);
        ctx.writeAndFlush(
            new DatagramPacket(response, packet.sender())
        );
    }
}
```

`DatagramPacket` gồm `content(): ByteBuf` và địa chỉ. Input packet được handler mặc định auto-release sau callback; response sử dụng buffer mới, chuyển ownership cho outbound. UDP không có TCP accept/stream framing; các datagram có ranh giới riêng nhưng **không bảo đảm đến nơi, đúng thứ tự hay không bị lặp**.

Nếu chỉ khai báo `SimpleChannelInboundHandler<String>` cho một UDP channel chưa có decoder tương ứng, nó sẽ không tự đọc chuỗi từ `DatagramPacket`.

### 9.3. HTTP: FullHttpRequest cần codec/aggregator phù hợp

```text
TCP socket -> HttpServerCodec -> HttpRequest + HttpContent chunks
           -> HttpObjectAggregator(maxContentLength)
           -> FullHttpRequest
           -> SimpleChannelInboundHandler<FullHttpRequest>
```

Một handler `SimpleChannelInboundHandler<FullHttpRequest>` chỉ nhận **full request** khi pipeline đã tạo kiểu đó; nó không tự tập hợp các chunk. `HttpObjectAggregator` giúp đơn giản hóa API nhưng có thể tăng lượng bộ nhớ giữ theo connection; phải đặt `maxContentLength` hợp lý. Với body lớn hoặc streaming, nên thiết kế handler xử lý `HttpContent` theo từng chunk và quản lý reference count tương ứng.

`FullHttpRequest` là message reference-counted. Đoạn code sau chỉ đọc body **trong callback**, nên không cần retain:

```java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, FullHttpRequest request) {
    int bodyBytes = request.content().readableBytes();
    // Parse và validate có giới hạn; tạo FullHttpResponse riêng.
    // Không giữ request.content() để chạy sau callback khi chưa retain/copy.
}
```

Khi tạo `FullHttpResponse` mới có `ByteBuf` body, response chuyển ownership cho outbound pipeline qua `writeAndFlush`. Nếu cần offload nội dung request, phải xử lý lifetime của `request` hoặc `request.content()` trước khi callback kết thúc.

### 9.4. WebSocket: subtype frame quyết định handler nhận

Sau HTTP upgrade, pipeline có thể tạo các `WebSocketFrame`:

- `TextWebSocketFrame` chứa payload văn bản.
- `BinaryWebSocketFrame` chứa byte nhị phân.
- `PingWebSocketFrame`, `PongWebSocketFrame`, `CloseWebSocketFrame` mang semantics điều khiển.
- Một số handler WebSocket của Netty xử lý/control frame hoặc fragmentation theo pipeline; ứng dụng phải tuân contract protocol chứ không giả định mọi frame đều là text.

Ví dụ handler chỉ xử lý text:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.codec.http.websocketx.TextWebSocketFrame;

public final class TextFrameHandler
        extends SimpleChannelInboundHandler<TextWebSocketFrame> {

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, TextWebSocketFrame frame) {
        // frame.text() sử dụng nội dung của frame trong callback.
        ctx.writeAndFlush(new TextWebSocketFrame(
            "ACK:" + frame.text()
        ));
        // Input frame được auto-release sau callback.
    }
}
```

Handler này không xử lý trực tiếp `BinaryWebSocketFrame`; message không khớp sẽ được forward qua pipeline. Đừng để control frame không có đường xử lý phù hợp. Nếu giữ `frame.content()` cho một tác vụ async, cần retain/copy và release đúng.

### 9.5. TLS không làm handler tự nhận sai kiểu

`SslHandler` giải mã TLS và đưa plaintext byte vào các tầng tiếp theo trên inbound, nhưng **không tự biến byte ứng dụng thành `String` hay `FullHttpRequest`**. Vẫn phải có decoder protocol tương ứng. `channelActive` phản ánh vòng đời transport, không tự chứng minh TLS handshake đã thành công; nếu cần gửi dữ liệu sau handshake, xử lý `SslHandler.handshakeFuture()` hoặc state ứng dụng đúng cách.

## 10. Cách bố trí Pipeline để không bỏ nhầm kiểu

### 10.1. Thứ tự codec là một phần của contract kiểu

Một pipeline length-prefixed TCP có thể được thiết kế như sau:

```java
// Giả định ch là SocketChannel đang được init.
ch.pipeline().addLast(
    new LengthFieldBasedFrameDecoder(
        65_540, 0, 4, 0, 4
    )
);
ch.pipeline().addLast(
    new StringDecoder(StandardCharsets.UTF_8)
);
ch.pipeline().addLast(
    new LengthFieldPrepender(4)
);
ch.pipeline().addLast(
    new StringEncoder(StandardCharsets.UTF_8)
);
ch.pipeline().addLast(
    new SimpleChannelInboundHandler<String>() {
        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, String request) {
            ctx.writeAndFlush("ACK:" + request);
        }
    }
);
```

Inbound: `ByteBuf` → `LengthFieldBasedFrameDecoder` → `ByteBuf` payload → `StringDecoder` → `String`.

Outbound từ context handler: `String` → `StringEncoder` → `ByteBuf` → `LengthFieldPrepender` → bytes có header → socket.

**Chú ý hai điểm độc lập:**

1. `SimpleChannelInboundHandler<String>` lọc kiểu inbound, **không** quyết định outbound encoder có nhận `String` hay không.
2. `ctx.writeAndFlush` đi **ngược về HEAD từ context hiện tại**; các outbound handler đặt về phía TAIL so với context bị bỏ qua. `channel.writeAndFlush` bắt đầu từ TAIL, có thể đi qua tập handler khác.

Giới hạn `65_540` ở ví dụ bằng header 4 byte + payload tối đa 65.536 byte; cần thêm kiểm tra outbound payload để không gửi vượt chính sách protocol.

### 10.2. Một pipeline có thể có nhiều typed handlers

```text
HEAD
  ProtocolFrameDecoder                  ByteBuf -> Command / Event
  SimpleChannelInboundHandler<Command>  xử lý Command
  SimpleChannelInboundHandler<Event>    xử lý Event
  FallbackInboundHandler                xử lý/trả lỗi kiểu chưa hỗ trợ
TAIL
```

Nếu đầu vào là `Command`, handler thứ nhất chấp nhận và mặc định tiêu thụ message; handler `Event` **không nhận** trừ khi handler `Command` chủ động forward. Nếu là `Event`, handler `Command` forward và handler `Event` nhận.

**Thứ tự có tác dụng.** Một handler kiểu rộng như `SimpleChannelInboundHandler<Object>` đặt trước những handler chuyên biệt có thể chấp nhận gần như mọi message và chặn chúng lại, khiến các handler phía sau không bao giờ được gọi. Nên đặt handler **chuyên biệt trước**, fallback cuối, và quy định rõ message nào được tiêu thụ/forward.

### 10.3. Không ép kiểu trực tiếp khi Netty đã lọc kiểu

Không làm điều này:

```java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    String request = (String) msg; // Dễ ClassCastException.
}
```

Thay bằng typed handler, hoặc dùng `instanceof` với `ChannelInboundHandlerAdapter` khi cần xử lý nhiều kiểu và kiểm soát ownership. Nếu override `channelRead` trong một lớp kế thừa `SimpleChannelInboundHandler`, có thể **bỏ qua toàn bộ logic lọc kiểu và auto-release của lớp cơ sở**; không override trừ khi nắm rõ contract, và nếu thực sự cần thì phải gọi/duy trì đúng hành vi của `super.channelRead`.

## 11. Thiết kế handler an toàn với EventLoop và trạng thái dùng chung

### 11.1. Typed handler không tạo thread riêng

`SimpleChannelInboundHandler<String>` chỉ lọc message; nó **không cấp thread riêng cho từng message**. Callback thường chạy trên `EventLoop` của Channel. Một EventLoop có thể phục vụ hàng trăm hoặc hàng nghìn Channel, nên callback phải ngắn và không blocking.

Tránh:

- `Thread.sleep()`, `Future.get()`, `CompletableFuture.join()` hoặc `ChannelFuture.sync()` trong callback.
- JDBC/HTTP client đồng bộ hoặc I/O file chậm trên EventLoop.
- Vòng lặp CPU dài, log synchronous quá nhiều, lock tranh chấp.
- Queue unbounded cho worker hoặc outbound khi downstream chậm.

Dùng API async thật sự hoặc executor **có giới hạn** cho việc buộc phải blocking, kèm deadline, admission control và xử lý kết quả về đúng context khi cần duy trì trạng thái per-channel.

### 11.2. Một instance handler có thể bị dùng bởi nhiều Channel không?

Mỗi `Channel` có `ChannelPipeline` riêng. Thông thường, tạo handler mới trong `ChannelInitializer.initChannel` giúp state theo connection tách biệt:

```java
@Override
protected void initChannel(SocketChannel ch) {
    ch.pipeline().addLast(new SessionHandler());
}
```

Nếu handler chứa mutable state theo session (ví dụ `StringBuilder`, request count từng client, pending request map), **không chia sẻ cùng một instance** giữa nhiều pipeline.

Netty hỗ trợ `@ChannelHandler.Sharable` cho handler thực sự có thể dùng chung; annotation này **không tự làm code thread-safe**. Khi đánh dấu sharable, handler phải không giữ mutable per-channel state hoặc phải quản lý chia sẻ state an toàn. Nhiều Channel có thể chạy trên nhiều EventLoop thread. Generic type matching và auto-release **không** giải quyết race condition trong fields.

### 11.3. Ordering khi offload

Nếu request A và B trên cùng TCP Channel được xử lý qua worker pool song song, B có thể hoàn thành trước A. Nếu giao thức yêu cầu thứ tự, dùng request ID, per-channel sequential queue hoặc reorder buffer có giới hạn. Thêm executor không tự bảo đảm thứ tự kết quả, ngay cả khi inbound `channelRead0` trên EventLoop ban đầu có thứ tự.

## 12. Backpressure, giới hạn tài nguyên và xử lý lỗi

### 12.1. Auto-release không phải giới hạn bộ nhớ

Một handler có thể auto-release `ByteBuf` ngay sau callback nhưng vẫn tạo hàng chục nghìn `String`, copy payload vào `byte[]` hoặc tạo outbound `ByteBuf` giữ trong pending queue. Vẫn phải có:

- Giới hạn frame/HTTP body và số request đang xử lý.
- Executor bounded khi offload nghiệp vụ.
- `WriteBufferWaterMark`, `isWritable()` và `channelWritabilityChanged()` khi peer đọc chậm.
- Timeout/idle handling và cleanup per-channel, cả trên nhánh lỗi.
- Giám sát heap/direct memory, pending writes, event loop lag, p95/p99 và error rate.

```mermaid
flowchart LR
    A["Inbound ByteBuf"] --> B["Frame / codec"]
    B --> C["Typed handler"]
    C --> D{"Worker/producer còn khả năng?"}
    D -->|Có| E["Xử lý và tạo response"]
    D -->|Không| F["Giảm đọc / từ chối / timeout"]
    E --> G["Outbound Buffer"]
    G --> H{"Channel writable?"}
    H -->|Có| I["Flush / socket"]
    H -->|Không| J["Điều tiết producer, bounded queue"]
```

`WriteBufferWaterMark` chỉ phát tín hiệu dựa trên pending outbound, **không** tự chặn mọi write hoặc giới hạn tổng direct memory. Nếu dùng `AUTO_READ=false` để điều tiết TCP inbound, phải có cơ chế bật lại an toàn. Với UDP, cần rate limit/drop/feedback ở tầng protocol vì không có TCP flow control.

### 12.2. Exception trong `channelRead0`

Nếu logic nghiệp vụ ném exception:

- Input đã được handler chấp nhận vẫn thường được auto-release nhờ đường `finally` của lớp cơ sở.
- Exception được chuyển theo cơ chế xử lý ngoại lệ của pipeline, có thể tới `exceptionCaught`.
- **Netty không mặc nhiên bảo đảm mọi exception sẽ đóng Channel**; ứng dụng cần định nghĩa policy: response lỗi, close, retry có giới hạn hoặc báo metrics.
- Không giữ reference đến input đã release trong callback lỗi hoặc logging async nếu chưa copy dữ liệu cần giữ.

Ví dụ chính sách đơn giản:

```java
@Override
public void exceptionCaught(
        ChannelHandlerContext ctx, Throwable cause) {
    // Log có kiểm soát, không gửi thông tin nội bộ nhạy cảm cho client.
    cause.printStackTrace();
    ctx.close(); // Chính sách demo: kết thúc connection lỗi.
}
```

Khi phục vụ public API, giới hạn khối lượng log và lỗi từ client (frame quá dài, input malformed) để tránh log flooding. Không trộn lỗi parse/cấu trúc protocol với lỗi downstream một cách thiếu kiểm soát.

## 13. Kiểm thử loại message và auto-release bằng EmbeddedChannel

`EmbeddedChannel` cho phép chạy pipeline in-memory, đẩy inbound message và đọc outbound/inbound ở cuối pipeline mà không mở port mạng. Điều này phù hợp để kiểm tra **handler nào nhận message** và **refCnt trước/sau callback**.

### 13.1. Kiểm thử loại String được xử lý, ByteBuf được forward

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertSame;

public class TypedHandlerTest {
    @Test
    void stringIsHandledButByteBufIsForwarded() {
        AtomicInteger accepted = new AtomicInteger();

        EmbeddedChannel channel = new EmbeddedChannel(
            new SimpleChannelInboundHandler<String>() {
                @Override
                protected void channelRead0(
                        ChannelHandlerContext ctx, String value) {
                    accepted.incrementAndGet();
                    ctx.writeAndFlush("ACK:" + value);
                }
            }
        );

        ByteBuf raw = Unpooled.copiedBuffer(
            "raw", StandardCharsets.UTF_8
        );

        try {
            channel.writeInbound("hello");
            assertEquals(1, accepted.get());
            assertEquals("ACK:hello", channel.readOutbound());
            assertNull(channel.readInbound()); // String đã được tiêu thụ.

            channel.writeInbound(raw); // Không khớp <String>.
            assertEquals(1, accepted.get()); // channelRead0 không tăng.
            ByteBuf forwarded = channel.readInbound(); // Đến TAIL.
            try {
                assertSame(raw, forwarded); // Không bị decoder tự biến đổi.
                assertEquals(1, forwarded.refCnt());
            } finally {
                forwarded.release(); // Test sở hữu object readInbound().
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
```

Giải thích:

- `String` khớp kiểu nên được xử lý bởi `channelRead0` và response được đưa vào outbound queue.
- `ByteBuf` không khớp nên `SimpleChannelInboundHandler<String>` gọi `fireChannelRead`; cuối cùng test có thể đọc `ByteBuf` trong inbound queue.
- Input `ByteBuf` **chưa bị SimpleChannelInboundHandler tự release**, vì handler đã forward. Test phải release reference đã nhận qua `readInbound()`.
- Không có socket/codec: `EmbeddedChannel` cho phép outbound `String` được giữ như object; với TCP thật, cần `StringEncoder`.

### 13.2. Kiểm thử auto-release với ByteBuf đã được chấp nhận

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;

class ByteBufAutoReleaseTest {
    @Test
    void acceptedByteBufIsAutoReleasedAfterCallback() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new SimpleChannelInboundHandler<ByteBuf>() {
                @Override
                protected void channelRead0(
                        ChannelHandlerContext ctx, ByteBuf msg) {
                    // Chỉ đọc trong callback, không forward.
                    assertEquals(3, msg.readableBytes());
                }
            }
        );

        ByteBuf input = Unpooled.wrappedBuffer(
            new byte[] { 1, 2, 3 }
        );

        try {
            channel.writeInbound(input);
            assertNull(channel.readInbound());
            assertEquals(0, input.refCnt()); // Đã auto-release.
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
```

Test không release input thêm lần nữa, vì sau callback `refCnt=0`. Với `SimpleChannelInboundHandler<ByteBuf>(false)`, test phải tự release hoặc kiểm tra việc handler đã release để không tạo leak.

### 13.3. Kiểm thử retained forwarding an toàn

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertSame;

class RetainForwardTest {
    @Test
    void retainedReferenceSurvivesFirstHandlerAutoRelease() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new SimpleChannelInboundHandler<ByteBuf>() {
                @Override
                protected void channelRead0(
                        ChannelHandlerContext ctx, ByteBuf msg) {
                    ctx.fireChannelRead(msg.retain());
                }
            }
        );

        ByteBuf input = Unpooled.wrappedBuffer(new byte[] { 4, 5 });
        try {
            channel.writeInbound(input);
            ByteBuf forwarded = channel.readInbound();
            try {
                assertSame(input, forwarded);
                assertEquals(1, forwarded.refCnt());
                assertEquals(2, forwarded.readableBytes());
            } finally {
                forwarded.release();
            }
            assertEquals(0, input.refCnt());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
```

Nếu test bỏ `retain()` ở handler đầu, reference còn lại có thể đã về 0 trước khi consumer nhận message. Nếu test bỏ `forwarded.release()`, nó để lại reference gây leak.

### 13.4. Những test khác nên bổ sung

| Ca kiểm thử | Điều xác minh |
| --- | --- |
| Pipeline nhận hai TCP chunk của cùng frame | Framing decoder tích lũy đủ rồi mới phát message đúng kiểu. |
| Một chunk chứa hai frame | Handler typed được gọi hai lần với hai message. |
| Input sai kiểu, có handler kế tiếp | Message được chuyển tiếp không mất hoặc release sớm. |
| Input sai kiểu, không handler nào xử lý | Quan sát cảnh báo/hành vi tail, tránh leak và sai kỳ vọng. |
| Accepted input autoRelease true/false | Reference count theo contract mong muốn. |
| Handler nhận `FullHttpRequest`/`DatagramPacket` | Wrapper và `content()` được giải phóng hợp lý. |
| Async executor reject/timeout | Không để retained/copy buffer tồn tại vô hạn. |
| Outbound encoder bị đặt sai vị trí | Phát hiện write failure hoặc message chưa encode. |
| Channel đóng trước khi async result hoàn tất | Không gửi response sai và cleanup idempotent. |
| EventLoop có tải | Không có blocking callback, p99 và pending queue được đo. |

`EmbeddedChannel` không thay thế socket integration test: nó không mô phỏng đầy đủ NIO selector, TCP packet fragmentation thực tế từ OS, retransmission, UDP loss, TLS handshake hoặc backpressure ở NIC. Khi cần xác minh tính đúng đắn với hệ thống mạng thật, bổ sung loopback/integration test và kiểm thử tải.

## 14. Những lỗi thiết kế thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Hướng sửa |
| --- | --- | --- |
| `channelRead0(String)` không bao giờ chạy | Input thực tế là `ByteBuf`, thiếu `StringDecoder` hoặc decoder sai thứ tự. | Vẽ kiểu message tại từng handler; thêm framing + decoder phù hợp. |
| Handler nhận kiểu rộng nuốt mất message chuyên biệt | `SimpleChannelInboundHandler<Object>` đặt trước handler hẹp. | Sắp xếp chuyên biệt trước hoặc forward có chủ đích. |
| Input `ByteBuf` bị leak | Handler adapter consume nhưng không release hoặc `super(false)` quên xử lý. | Dùng `ReferenceCountUtil.release` đúng ownership. |
| `IllegalReferenceCountException` sau callback | Lưu ByteBuf trong async task hoặc forward mà không retain/copy. | Giữ reference hợp lệ trước khi callback kết thúc. |
| Double-release | Đã auto-release còn tự release input trong `channelRead0`. | Chỉ một chủ sở hữu giải phóng mỗi reference; không release trùng. |
| Input wrapper HTTP/UDP còn data sau callback bị hỏng | Lưu `request.content()` hoặc `packet.content()` mà không retain/copy. | Copy/retain trước, release ở consumer. |
| Không gửi response dù handler có chạy | Thiếu outbound encoder; `ctx.write` bỏ qua encoder phía TAIL; quên flush. | Kiểm tra pipeline HEAD/TAIL, type outbound và future failure. |
| Exception xảy ra, Channel vẫn mở | Chưa định nghĩa `exceptionCaught`/policy close. | Xử lý lỗi phù hợp protocol, timeout và metrics. |
| Một handler dùng chung gây lẫn session | Instance có mutable state được share qua nhiều Channel. | Tạo handler mới per-channel hoặc bảo đảm sharable/thread-safe. |
| Latency p99 cao | Handler typed có blocking I/O, CPU work hoặc queue quá lớn. | Profile EventLoop lag, offload bounded, thêm backpressure. |
| Dữ liệu xử lý sai thứ tự sau offload | Worker tasks hoàn tất không theo thứ tự nhận. | Request ID, per-channel sequencing/reorder có giới hạn. |
| UDP string handler không nhận packet | Input là `DatagramPacket` chứ không phải String. | Dùng handler đúng kiểu hoặc decoder UDP rõ ràng. |

Một quy trình debug ngắn nhưng hiệu quả:

1. In/quan sát **kiểu Java** message tại điểm vào pipeline (có giới hạn logging).
2. Kiểm tra vị trí các decoder inbound trước `SimpleChannelInboundHandler<I>`.
3. Kiểm tra `acceptInboundMessage` và generic `I` cụ thể.
4. Quan sát message có được forward hay đã bị handler tiêu thụ.
5. Đối với reference-counted, kiểm tra `refCnt()` tại điểm nhận/chuyển giao/release.
6. Kiểm tra code offload, exception, shutdown và thời điểm Channel đóng.
7. Kiểm tra kiểu outbound, đường `ctx.write`, encoder, TLS và future.
8. Dùng `EmbeddedChannel` viết lại một test nhỏ tái hiện hành vi, sau đó mới benchmark qua socket thật.

## 15. Bài thực hành và câu hỏi tự kiểm tra

### 15.1. Bài tập A — phân luồng nhiều kiểu message

Giả sử một decoder đưa ra hai loại object `Command` và `Event`. Tạo pipeline gồm:

```text
HEAD
  ProtocolDecoder
  SimpleChannelInboundHandler<Command>
  SimpleChannelInboundHandler<Event>
  FallbackHandler
TAIL
```

Yêu cầu:

1. Khi decoder phát `Command`, chỉ handler Command tăng counter và tiêu thụ message.
2. Khi decoder phát `Event`, handler Command tự động forward; handler Event nhận.
3. Khi decoder phát một kiểu không hỗ trợ, fallback quyết định trả lỗi hoặc drop với cleanup đúng.
4. Thử đảo thứ tự và thêm handler kiểu `Object` đầu pipeline; giải thích vì sao handler hẹp phía sau có thể không nhận message.

### 15.2. Bài tập B — chứng minh reference counting

Tạo `SimpleChannelInboundHandler<ByteBuf>` với ba chế độ:

- Chế độ 1: đọc xong, không forward — xem `refCnt=0` sau callback.
- Chế độ 2: `ctx.fireChannelRead(msg.retain())` — handler sau nhận reference còn sống.
- Chế độ 3: `super(false)` và release thủ công — xác nhận không double-release.

Thử thêm async task nhận buffer. So sánh trường hợp sai không retain/copy với trường hợp đúng bằng `retainedDuplicate()` hoặc `copy()`. **Chỉ chạy các lỗi cố ý trong unit test**, không triển khai leak ở production.

### 15.3. Bài tập C — TCP, HTTP và UDP

Thiết kế một handler nhận `String` cho TCP line protocol, một handler nhận `FullHttpRequest` cho HTTP request có body nhỏ và một handler nhận `DatagramPacket` cho UDP. Với mỗi handler, ghi rõ **decoder/aggregator đứng trước, kiểu Java đầu vào, kiểu outbound, chỗ release input và quy tắc giới hạn payload**. Dùng `EmbeddedChannel` kiểm tra từng kiểu và integration test khi cần socket thật.

### 15.4. Bài tập D — overload và EventLoop

Tạo server nhận nhiều connection, mỗi request gọi một service có độ trễ giả lập. So sánh:

1. Handler chặn EventLoop bằng `Thread.sleep()` (chỉ trong thí nghiệm).
2. Handler copy dữ liệu, gửi sang executor bounded rồi xử lý kết quả bất đồng bộ.
3. Thêm request in-flight limit, timeout và phản ứng với `isWritable()`.

Đo success throughput, p50/p95/p99, EventLoop lag, queue depth, memory và tỷ lệ lỗi. Giải thích vì sao **chọn đúng generic `I` và auto-release vẫn không thay thế backpressure**.

### 15.5. Câu hỏi tự kiểm tra

1. `SimpleChannelInboundHandler<String>` có tự decode `ByteBuf` thành String không?
2. Handler có gọi `channelRead0` khi nhận kiểu không tương thích không? Message đó đi đâu?
3. `acceptInboundMessage` đóng vai trò gì? Override sai có thể gây lỗi nào?
4. Vì sao `SimpleChannelInboundHandler<ByteBuf>` mặc định auto-release input sau callback?
5. Khi input là `String`, auto-release có giải phóng bộ nhớ String như `ByteBuf` không?
6. `ChannelInboundHandlerAdapter` tiêu thụ `ByteBuf` mà không forward thì ai release?
7. Vì sao `ctx.fireChannelRead(msg)` từ `channelRead0` không đủ an toàn với `ByteBuf` nếu auto-release đang bật?
8. `retain()` và `copy()` khác nhau thế nào về bộ nhớ, chi phí và ownership?
9. Vì sao không được giữ `FullHttpRequest.content()` sau callback mà không giữ reference?
10. Một `DatagramPacket` gồm dữ liệu và metadata gì? Nó có phải String không?
11. Tại sao `SimpleChannelInboundHandler<TextWebSocketFrame>` không tự xử lý `BinaryWebSocketFrame`?
12. `@Sharable` có làm mutable state của handler tự động thread-safe không?
13. Vì sao `ctx.writeAndFlush(String)` còn phụ thuộc vị trí `StringEncoder` outbound?
14. Nếu decoder phát `Command` và `Event`, thứ tự các typed handler ảnh hưởng ra sao?
15. Vì sao `EmbeddedChannel` rất hữu ích để test reference count nhưng không chứng minh latency TCP thật?

**Kết luận:** `SimpleChannelInboundHandler<I>` đơn giản hóa thiết kế vì **chỉ nhận các message phù hợp kiểu `I`** rồi thực thi `channelRead0`. Tuy nhiên, sự đơn giản đó dựa trên một hợp đồng quan trọng: **message phải được decoder đưa về đúng kiểu, input được chấp nhận thường bị auto-release, input không khớp được forward, và mọi reference giữ lại phải có người sở hữu/release rõ ràng**. Kết hợp typed handler với pipeline đúng thứ tự, EventLoop không chặn và backpressure có giới hạn là nền tảng để xây dựng dịch vụ Netty an toàn, dễ kiểm thử và ổn định.
