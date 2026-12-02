# ChannelInboundHandler và ChannelOutboundHandler

> **Chương:** Pipeline  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — xây dựng client/server bất đồng bộ với Netty, vận dụng EventLoop, Channel, pipeline handler, codec và các transport TCP/UDP; quản lý ByteBuf, reference counting, backpressure, TLS, kiểm thử EmbeddedChannel và tránh chặn EventLoop.

Trong Netty, `ChannelPipeline` là chuỗi xử lý gắn với một `Channel`. Những dữ liệu đọc từ socket đi **vào** pipeline; những thao tác gửi dữ liệu hoặc điều khiển socket đi **ra** pipeline. Hai giao diện cốt lõi đại diện cho hai hướng đó là **`ChannelInboundHandler`** và **`ChannelOutboundHandler`**.

Phân biệt đúng chúng không chỉ giúp chọn chỗ đặt decoder hoặc encoder. Nó còn quyết định **handler nào được gọi, lúc nào cần chuyển tiếp sự kiện, ai sở hữu `ByteBuf`, write và flush khác nhau thế nào**, vì sao một số callback làm nghẽn EventLoop và cách kiểm thử những tình huống này mà không mở kết nối mạng.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích sự khác nhau giữa sự kiện **inbound** và thao tác **outbound**, cùng hướng đi của chúng trong `ChannelPipeline`.
2. Nhận biết callback chính của `ChannelInboundHandler`: `channelRegistered`, `channelActive`, `channelRead`, `channelReadComplete`, `channelWritabilityChanged`, `userEventTriggered` và `channelInactive`.
3. Nhận biết các thao tác của `ChannelOutboundHandler`: `bind`, `connect`, `disconnect`, `close`, `deregister`, `read`, `write` và `flush`.
4. Phân biệt `ChannelInboundHandlerAdapter`, `ChannelOutboundHandlerAdapter`, `ChannelDuplexHandler` và `SimpleChannelInboundHandler<I>`.
5. Dùng `ChannelHandlerContext` để forward đúng sự kiện, hiểu khác biệt giữa `ctx.writeAndFlush(...)` và `channel.writeAndFlush(...)`.
6. Chuyển quyền sở hữu `ByteBuf` an toàn, xử lý `ChannelPromise`, write bất đồng bộ và backpressure.
7. Xây dựng pipeline có framing, decoder, encoder, business handler và kiểm thử bằng `EmbeddedChannel`.

## 2. Hai hướng đi trong một pipeline

Giả sử các handler được thêm theo thứ tự:

~~~text
HEAD -> [FrameDecoder] -> [StringDecoder] -> [StringEncoder]
     -> [OutboundDecorator] -> [BusinessHandler] -> TAIL
~~~

- **Inbound:** dữ liệu do transport đọc từ socket đi từ **HEAD sang TAIL**; Netty tìm các context có khả năng xử lý inbound. Trong ví dụ, `FrameDecoder` xử lý khung, `StringDecoder` đổi byte thành chuỗi, `BusinessHandler` nhận chuỗi; `StringEncoder` và `OutboundDecorator` không xử lý inbound chỉ vì chúng đứng giữa.
- **Outbound:** thao tác được khởi phát từ một vị trí pipeline đi từ **TAIL ngược về HEAD**. Nếu gọi `ctx.writeAndFlush(String)` trong `BusinessHandler`, Netty đi ngược qua `OutboundDecorator` rồi `StringEncoder` trước khi gửi dữ liệu xuống socket.

~~~mermaid
flowchart TB
    SOCKET["Socket / Transport"]
    FRAME["FrameDecoder (inbound)"]
    DECODE["StringDecoder (inbound)"]
    ENCODE["StringEncoder (outbound)"]
    DECORATE["OutboundDecorator (outbound)"]
    BUSINESS["BusinessHandler (inbound)"]
    SOCKET -->|ByteBuf inbound| FRAME
    FRAME -->|Frame ByteBuf| DECODE
    DECODE -->|String| BUSINESS
    BUSINESS -->|ctx.writeAndFlush String| DECORATE
    DECORATE -->|String biến đổi| ENCODE
    ENCODE -->|ByteBuf outbound| SOCKET
~~~

**Không phải mọi event đi qua mọi handler.** Pipeline có thể chứa handler chỉ inbound, chỉ outbound hoặc **duplex** (cả hai); Netty chọn những context phù hợp với loại thao tác đang được lan truyền.

### Inbound và outbound không đồng nghĩa đọc hay ghi đồng bộ

| Hướng | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Inbound | `channelRead(ctx, msg)` | Có message từ transport hoặc handler trước đẩy tới; callback đang chạy trong pipeline. |
| Inbound | `channelActive(ctx)` | Channel được báo hoạt động; không đồng nghĩa TLS handshake đã hoàn tất. |
| Inbound | `channelWritabilityChanged(ctx)` | Netty báo sự thay đổi khả năng ghi, dù sự kiện này liên quan dữ liệu outbound. |
| Outbound | `write(ctx, msg, promise)` | Yêu cầu ghi message; có thể chưa flush hoặc chưa chuyển ngay xuống kernel. |
| Outbound | `flush(ctx)` | Yêu cầu đẩy các write đã tích lũy qua các outbound handler xuống transport. |
| Outbound | `connect(ctx, address, local, promise)` | Yêu cầu thiết lập kết nối; **kết quả** được thông báo qua future. |
| Outbound | `read(ctx)` | Yêu cầu thực hiện một lượt đọc qua pipeline; tuy tên là “read”, đây là một **outbound operation**. |

Điểm dễ nhầm là `channelRead` là **inbound event**, trong khi `ctx.read()` khởi tạo **outbound operation** yêu cầu transport đọc tiếp. Cũng như vậy, `channelWritabilityChanged` là **inbound notification**, còn `write` là outbound operation.

## 3. ChannelInboundHandler: phản ứng với điều gì?

`ChannelInboundHandler` mở rộng `ChannelHandler` để xử lý các sự kiện được Netty gửi từ nguồn I/O hoặc các handler trước.

| Callback | Khi nào xuất hiện / mục đích | Lưu ý khi override |
| --- | --- | --- |
| `channelRegistered(ctx)` | Channel được đăng ký vào EventLoop. | Không suy rằng socket đã connect; thường forward. |
| `channelUnregistered(ctx)` | Channel không còn đăng ký với EventLoop. | Không đồng nghĩa mọi kết nối đã đóng hoặc group đã shutdown. |
| `channelActive(ctx)` | Channel chuyển sang active theo transport. | Thường bắt đầu công việc cần kết nối; với TLS phải đợi handshake nếu cần bảo mật. |
| `channelInactive(ctx)` | Channel chuyển sang inactive. | Cleanup state gắn với kết nối, xử lý task/cancel có kiểm soát. |
| `channelRead(ctx, msg)` | Nhận một message inbound. | **Phải quyết định forward, tiêu thụ hay giải phóng message.** |
| `channelReadComplete(ctx)` | Netty kết thúc một đợt đọc. | **Không có nghĩa** kết thúc một message TCP nghiệp vụ. |
| `channelWritabilityChanged(ctx)` | `Channel.isWritable()` thay đổi. | Dùng theo dõi backpressure; mặc định nên forward. |
| `userEventTriggered(ctx, evt)` | Nhận sự kiện tùy chỉnh, chẳng hạn `IdleStateEvent` hoặc sự kiện TLS. | Quyết định xử lý tại chỗ hay forward. |
| `exceptionCaught(ctx, cause)` | Thông báo lỗi được lan truyền trong pipeline; callback này thuộc hợp đồng `ChannelHandler` dùng chung. | Xử lý lỗi có chủ đích; không nuốt và bỏ mặc tài nguyên. |

Tên các callback có chữ "channel" nhưng không có nghĩa cần viết toàn bộ logic vận hành bên trong callback. **Handler nên xử lý ngắn**, không gọi API blocking, vì nó thường chạy trên một EventLoop đang phục vụ nhiều Channel.

### Ví dụ inbound handler chỉ quan sát, không tiêu thụ

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;

final class InboundLoggingHandler extends ChannelInboundHandlerAdapter {
    @Override
    public void channelActive(ChannelHandlerContext ctx) {
        System.out.println("Channel active: " + ctx.channel().id());
        ctx.fireChannelActive();
    }

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        if (msg instanceof ByteBuf) {
            ByteBuf bytes = (ByteBuf) msg;
            System.out.println("Inbound bytes: " + bytes.readableBytes());
        }
        ctx.fireChannelRead(msg); // Chuyển quyền xử lý về phía tail.
    }

    @Override
    public void channelReadComplete(ChannelHandlerContext ctx) {
        ctx.fireChannelReadComplete();
    }

    @Override
    public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
        ctx.fireExceptionCaught(cause);
    }
}
~~~

Trong ví dụ này, handler **không gọi `release()`** vì đã chuyển message cho context kế tiếp. Callback của adapter thường đã forward theo mặc định; khi override, có thể gọi `super.channelRead(ctx, msg)` **hoặc** `ctx.fireChannelRead(msg)`, **không gọi cả hai** nếu không muốn phát lại cùng một message hai lần.

## 4. ChannelOutboundHandler: can thiệp vào thao tác gửi

`ChannelOutboundHandler` không nhận message từ socket theo đường inbound. Nó chặn các lệnh outbound để mã hóa, điều chỉnh, ghi metric, từ chối hay chuyển tiếp.

| Phương thức | Vai trò | Nguyên tắc |
| --- | --- | --- |
| `bind(ctx, localAddress, promise)` | Yêu cầu bind địa chỉ local. | Forward `ctx.bind(localAddress, promise)` nếu không chủ động xử lý. |
| `connect(ctx, remote, local, promise)` | Yêu cầu TCP connect. | Forward đủ tham số/promise; kết nối có thể thất bại bất đồng bộ. |
| `disconnect(ctx, promise)` | Yêu cầu disconnect Channel hỗ trợ thao tác đó. | Semantics khác nhau theo transport. |
| `close(ctx, promise)` | Yêu cầu đóng Channel. | Không chặn event loop để đợi hoàn tất. |
| `deregister(ctx, promise)` | Yêu cầu hủy đăng ký EventLoop. | Khác `close()` và khác inbound `channelUnregistered`. |
| `read(ctx)` | Yêu cầu transport đọc; hữu ích với manual-read mode. | Forward khi handler không có lý do kiểm soát đọc. |
| `write(ctx, msg, promise)` | Nhận message outbound, có thể biến đổi hoặc chặn. | **Không làm mất message hay để promise treo.** |
| `flush(ctx)` | Đẩy các write đã được xếp qua các handler. | Quên forward có thể khiến dữ liệu không ra socket. |

`ChannelOutboundHandlerAdapter` đã cung cấp cách triển khai forwarding mặc định. Bạn thường chỉ override `write`, `flush` hoặc `connect` đúng mục đích, thay vì triển khai mọi callback từ đầu.

### Ví dụ outbound handler quan sát write/flush

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelOutboundHandlerAdapter;
import io.netty.channel.ChannelPromise;

final class OutboundMetricsHandler extends ChannelOutboundHandlerAdapter {
    @Override
    public void write(
            ChannelHandlerContext ctx, Object msg, ChannelPromise promise) {
        System.out.println("Write: " + msg.getClass().getSimpleName());
        ctx.write(msg, promise); // Giữ nguyên message và promise.
    }

    @Override
    public void flush(ChannelHandlerContext ctx) {
        System.out.println("Flush");
        ctx.flush();
    }
}
~~~

Nếu override `write(...)` rồi chỉ ghi log mà **quên `ctx.write(msg, promise)`**, request ghi bị mắc tại handler. Với message có reference count, điều đó có thể gây leak; với promise, caller có thể chờ mãi. Nếu từ chối ghi một cách có chủ ý, phải **release message nếu còn sở hữu** và **hoàn tất promise thất bại**.

## 5. Adapter, SimpleChannelInboundHandler và ChannelDuplexHandler

| Loại handler | Sử dụng khi | Quy tắc đáng chú ý |
| --- | --- | --- |
| `ChannelInboundHandlerAdapter` | Cần quan sát/xử lý inbound callbacks và tự kiểm soát message. | `channelRead` mặc định forward; override phải chọn forward hoặc release. |
| `ChannelOutboundHandlerAdapter` | Cần chặn outbound `write/flush/connect/close`. | Mặc định forward; override phải duy trì `promise` và ownership. |
| `SimpleChannelInboundHandler<I>` | Cần **tiêu thụ** message thuộc một kiểu, ví dụ `String` hoặc `ByteBuf`. | Mặc định **auto-release** message được chấp nhận sau `channelRead0`. |
| `ChannelDuplexHandler` | Cùng handler cần quan sát hoặc điều phối inbound **và** outbound. | Vẫn phải forward đúng hướng và quản lý state đúng phạm vi. |
| `ByteToMessageDecoder`, `MessageToByteEncoder`, `MessageToMessageCodec` | Chuyển đổi giao thức và framing. | Là các handler chuyên dụng; đọc hợp đồng buffer ownership trước khi tự release. |

Ví dụ một duplex handler đo lưu lượng hai chiều có thể override `channelRead` và `write` trong cùng class. Nhưng **duplex không bắt buộc**: tách logging, framing, TLS, authentication và business logic thành handler riêng thường dễ kiểm thử, thay đổi thứ tự và tái sử dụng hơn.

### Handler là hành vi, context là vị trí

Một instance `ChannelHandler` là mã xử lý; `ChannelHandlerContext` (`ctx`) biểu thị **một vị trí cụ thể** của instance đó trong pipeline một Channel. Dù cùng object handler được chia sẻ giữa nhiều Channel khi thật sự `@Sharable`, mỗi vị trí vẫn có context riêng. Vì thế, `ctx.write(...)` bắt đầu outbound traversal từ context hiện tại, không từ toàn pipeline.

## 6. Đường truyền sự kiện và khác biệt ctx/channel

Xét pipeline có các context theo thứ tự:

~~~text
HEAD -> A: inbound -> B: outbound -> C: inbound
     -> D: outbound -> E: inbound -> TAIL
~~~

**Inbound từ socket** sẽ đi qua `A → C → E`. **Outbound bắt đầu từ Channel/pipeline (tail)** sẽ đi qua `D → B`.

Nếu `C` gọi `ctx.writeAndFlush(response)` thì outbound chỉ đi **ngược từ C** qua `B` rồi tới head: `D` **không được gọi**.

Nếu `E` gọi `ctx.writeAndFlush(response)`, outbound đi qua `D → B`. Nếu gọi `ctx.channel().writeAndFlush(response)`, Netty khởi hành từ tail và đi qua `D → B` dù lời gọi được khởi phát ở C hay E.

| Lệnh | Hướng bắt đầu | Khi nào sử dụng |
| --- | --- | --- |
| `ctx.fireChannelRead(msg)` | Handler inbound **sau context hiện tại**. | Forward dữ liệu vào pipeline. |
| `ctx.fireChannelActive()` | Handler inbound sau context hiện tại. | Forward sự kiện active. |
| `ctx.fireUserEventTriggered(evt)` | Handler inbound sau context hiện tại. | Forward event tùy chỉnh khi chưa tiêu thụ. |
| `ctx.writeAndFlush(msg)` | Handler outbound **trước context hiện tại**. | Response từ handler nghiệp vụ sau encoder. |
| `ctx.channel().writeAndFlush(msg)` | Bắt đầu từ tail pipeline. | Chủ động muốn qua toàn bộ outbound chain. |
| `ctx.pipeline().writeAndFlush(msg)` | Bắt đầu từ tail pipeline. | Tương tự ở cấp pipeline. |
| `ctx.read()` | Yêu cầu read theo hướng outbound từ context hiện tại. | Đọc thủ công hoặc điều tiết inbound. |

**Đừng dùng `ctx.pipeline().fireChannelRead(msg)` trong chính callback `channelRead` để forward bình thường.** Nó bắt đầu lại từ đầu pipeline; handler hiện tại có thể lại nhận cùng message và tạo vòng lặp. Dùng `ctx.fireChannelRead(msg)`.

## 7. Thứ tự codec: vì sao encoder thường nằm trước business handler?

Pipeline TCP dạng dòng có thể cấu hình:

~~~java
channel.pipeline()
    .addLast("frame", new LineBasedFrameDecoder(4096))
    .addLast("decode", new StringDecoder(StandardCharsets.UTF_8))
    .addLast("encode", new StringEncoder(StandardCharsets.UTF_8))
    .addLast("business", new BusinessHandler());
~~~

Đầu vào từ socket là `ByteBuf`, `LineBasedFrameDecoder` tách frame theo `\n`, `StringDecoder` tạo `String`, và `BusinessHandler` xử lý chuỗi. Khi `BusinessHandler` gọi `ctx.writeAndFlush("OK\n")`, outbound traversal đi ngược qua `StringEncoder` để biến `String` thành `ByteBuf`, rồi đến transport.

Nếu đặt `StringEncoder` **sau** `BusinessHandler`, lời gọi `ctx.writeAndFlush(String)` trong business sẽ **bỏ qua encoder**, vì outbound chỉ đi ngược về head. Kết quả có thể là outbound message sai kiểu. Bạn có thể chủ ý gọi `channel.writeAndFlush(...)` để bắt đầu từ tail, nhưng thiết kế pipeline nên làm rõ vị trí handler và đường đi của dữ liệu thay vì trộn hai quy tắc.

### TCP không có ranh giới message

TCP là luồng byte. Một lần `channelRead` có thể nhận nửa request, nhiều request gộp hoặc một phần frame dài. `channelReadComplete` chỉ báo kết thúc **một đợt đọc**, không bảo đảm message nghiệp vụ kết thúc. Bởi vậy:

- Giao thức theo dòng dùng `LineBasedFrameDecoder` và giới hạn độ dài.
- Giao thức có length field dùng `LengthFieldBasedFrameDecoder` với max frame length hợp lý.
- Giao thức HTTP dùng codec HTTP thích hợp; không tự tách theo số lần socket read.
- UDP dùng `DatagramPacket` với semantics gói tin, không tự dùng TCP stream frame decoder cho datagram.

## 8. Quyền sở hữu ByteBuf: forward, consume và release

`ByteBuf` là đối tượng thường có **reference count**. Trong pipeline, mọi handler phải có hợp đồng ownership rõ ràng.

| Tình huống | Handler nên làm | Điều không được làm |
| --- | --- | --- |
| Chỉ quan sát inbound rồi chuyển tiếp | `ctx.fireChannelRead(msg)`. | Không `release(msg)` sau khi forward. |
| Tiêu thụ `ByteBuf`, không forward | Sử dụng dữ liệu rồi `release()` trong `finally`. | Không để buffer mất tham chiếu mà chưa release. |
| Dùng `SimpleChannelInboundHandler<ByteBuf>` để echo cùng buffer | `ctx.writeAndFlush(msg.retain())`. | Không thêm `msg.release()` thủ công trong `channelRead0` khi auto-release đang bật. |
| Chuyển message sang handler/task bất đồng bộ | Copy hoặc `retain` trước; release đúng lúc không còn dùng. | Không dùng `ByteBuf` đã bị auto-release sau callback. |
| Outbound handler chặn `write`, không forward | Release message đang sở hữu và fail `ChannelPromise`. | Không return lặng lẽ khiến promise treo. |

### Adapter tiêu thụ dữ liệu: release thủ công

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;

final class ConsumingHandler extends ChannelInboundHandlerAdapter {
    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        if (!(msg instanceof ByteBuf)) {
            ctx.fireChannelRead(msg); // Chuyển tiếp kiểu không xử lý.
            return;
        }

        ByteBuf data = (ByteBuf) msg;
        try {
            System.out.println("Nhận " + data.readableBytes() + " byte");
            // Xử lý đầy đủ tại đây; không forward ByteBuf.
        } finally {
            data.release();
        }
    }
}
~~~

### SimpleChannelInboundHandler: auto-release

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

final class ByteBufEchoHandler extends SimpleChannelInboundHandler<ByteBuf> {
    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
        // Sau callback, SimpleChannelInboundHandler tự release msg.
        // Outbound cần giữ reference cho tới khi ghi xong.
        ctx.writeAndFlush(msg.retain());
    }
}
~~~

Với `refCnt=1` ban đầu, `retain()` tăng lên 2; auto-release sau callback giảm xuống 1; phía outbound sở hữu reference còn lại và sẽ giải phóng theo hợp đồng Netty. Nếu chuyển message cho một thành phần tự viết, phải kiểm tra nó có release đúng hay không. Với `SimpleChannelInboundHandler<String>`, `String` không reference-counted nên phần tự release không giải phóng bộ nhớ native, nhưng vẫn cần hiểu ownership khi thay đổi kiểu message.

### Outbound handler từ chối một message

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelOutboundHandlerAdapter;
import io.netty.channel.ChannelPromise;
import io.netty.util.ReferenceCountUtil;

final class RejectLargeBuffers extends ChannelOutboundHandlerAdapter {
    private static final int MAX_BYTES = 64 * 1024;

    @Override
    public void write(
            ChannelHandlerContext ctx, Object msg, ChannelPromise promise) {
        if (msg instanceof ByteBuf
                && ((ByteBuf) msg).readableBytes() > MAX_BYTES) {
            ReferenceCountUtil.release(msg); // Không còn forward.
            promise.tryFailure(new IllegalArgumentException(
                "Outbound buffer vượt " + MAX_BYTES + " byte"));
            return;
        }
        ctx.write(msg, promise);
    }
}
~~~

Đây là ví dụ **giới hạn kích thước của một message** khi đi ngang handler, **không thay thế** giới hạn tổng outbound queue. Trong decoder/encoder thật, thông điệp có thể đổi kiểu trước hoặc sau handler; xác định điểm đặt giới hạn cho đúng loại dữ liệu, và không release lại buffer đã chuyển quyền sở hữu.

## 9. Write, flush và ChannelPromise

`write` xếp một thao tác ghi vào đường outbound; `flush` thúc đẩy dữ liệu pending đi tiếp. `writeAndFlush` kết hợp cả hai. Các thao tác trả về `ChannelFuture` để quan sát **kết quả bất đồng bộ**, không phải xác nhận rằng peer đã xử lý request.

~~~java
// Trong handler hoặc đoạn mã quản lý Channel:
ctx.write(part1);
ctx.write(part2);

ChannelFuture future = ctx.writeAndFlush(part3);
future.addListener(result -> {
    if (!result.isSuccess()) {
        System.err.println("Ghi thất bại: " + result.cause());
        result.channel().close();
    }
});
~~~

Mã này giả sử `part1`, `part2` và `part3` là các message hợp lệ của outbound pipeline, ví dụ `String` khi có `StringEncoder` đúng vị trí. Các dữ liệu được viết trước `writeAndFlush(part3)` cũng được flush theo thứ tự mà pipeline/transport áp dụng.

`ChannelPromise` là future **có thể được hoàn tất** bởi pipeline hoặc transport, được truyền vào các outbound callback:

~~~java
@Override
public void write(
        ChannelHandlerContext ctx, Object msg, ChannelPromise promise) {
    ctx.write(msg, promise); // Chuyển nguyên promise của caller.
}
~~~

**Hai trường hợp quan trọng:**

1. **Forward thành công:** chuyển `msg` và `promise` tiếp cho outbound handler trước. Không tự gọi `promise.setSuccess()` khi dữ liệu còn đang được ghi.
2. **Từ chối một cách có chủ ý:** giải phóng message chưa chuyển quyền sở hữu và gọi `promise.tryFailure(cause)` để caller quan sát lỗi.

Không dùng `future.sync()`, `future.await()` hoặc `Thread.sleep(...)` trong handler của chính EventLoop; một lời chờ có thể làm tắc các Channel khác, thậm chí gây deadlock/`BlockingOperationException`.

### Thay đổi message trong outbound handler

Khi outbound handler biến `String` thành `String` mới, ví dụ thêm prefix, nó có thể forward object mới và cùng promise mà không cần giải phóng `String` cũ. Khi biến đổi `ByteBuf` hoặc `DatagramPacket` reference-counted, phải đọc kỹ hợp đồng encoder và xử lý buffer cũ đúng cách để tránh leak hoặc double-release.

## 10. Handler nhận sự kiện và chủ động phát sự kiện

`ChannelInboundHandlerAdapter` thường tự forward callback nếu không override. Khi override, trách nhiệm của người viết là **tiếp tục**, **tiêu thụ** hoặc **chặn hợp lệ**:

~~~java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx) {
    boolean canWrite = ctx.channel().isWritable();
    System.out.println("Writable = " + canWrite);
    ctx.fireChannelWritabilityChanged();
}

@Override
public void userEventTriggered(ChannelHandlerContext ctx, Object evt) {
    // Ví dụ: IdleStateEvent, SslHandshakeCompletionEvent, protocol custom event.
    ctx.fireUserEventTriggered(evt);
}

@Override
public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
    ctx.fireExceptionCaught(cause);
}
~~~

Ba phương thức trên là các **đoạn minh họa bên trong một handler**, không phải một class Java độc lập. Khi lỗi đã được một handler xử lý triệt để (ví dụ trả response lỗi và đóng), có thể không cần forward nữa. Nếu chưa xử lý, phải forward để handler chuyên quản lý lỗi phía sau có cơ hội phản ứng.

**Không gọi `ctx.pipeline().fireExceptionCaught(...)` để forward bình thường từ một handler đang xử lý lỗi**. Nên dùng `ctx.fireExceptionCaught(...)` để tránh khởi động lại event từ head và lặp lại chuỗi lỗi không mong muốn.

## 11. Một ví dụ end-to-end với EmbeddedChannel

Ví dụ dưới đây có thể kiểm tra **cả hai chiều** mà không bind TCP port:

- Inbound: ghép hai nửa `"pi"` và `"ng\n"`, frame decoder nhận đúng một dòng, StringDecoder tạo `"ping"`.
- Business handler tạo `"OK:PING\n"`.
- Outbound decorator thêm `"[netty] "`, StringEncoder tạo `ByteBuf`.
- Bài kiểm tra lấy `ByteBuf` outbound, so sánh nội dung rồi release.

### Mã minh họa Java (Netty 4.x)

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelOutboundHandlerAdapter;
import io.netty.channel.ChannelPromise;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.util.ReferenceCountUtil;

import java.nio.charset.StandardCharsets;
import java.util.Locale;

public final class InboundOutboundPipelineDemo {
    static final class ReplyHandler extends SimpleChannelInboundHandler<String> {
        @Override
        protected void channelRead0(ChannelHandlerContext ctx, String line) {
            String response = "OK:" + line.toUpperCase(Locale.ROOT) + "\n";
            ctx.writeAndFlush(response);
        }
    }

    static final class OutboundDecorator extends ChannelOutboundHandlerAdapter {
        @Override
        public void write(
                ChannelHandlerContext ctx, Object msg, ChannelPromise promise) {
            if (msg instanceof String) {
                ctx.write("[netty] " + msg, promise);
            } else {
                ctx.write(msg, promise); // Forward kiểu không xử lý.
            }
        }
    }

    static void expectOutbound(EmbeddedChannel ch, String expected) {
        ByteBuf out = ch.readOutbound();
        if (out == null) {
            throw new AssertionError("Không có phản hồi outbound");
        }
        try {
            String actual = out.toString(StandardCharsets.UTF_8);
            if (!expected.equals(actual)) {
                throw new AssertionError(
                    "Expected: " + expected + ", actual: " + actual);
            }
        } finally {
            out.release(); // Người gọi readOutbound() nhận quyền sở hữu.
        }
    }

    public static void main(String[] args) {
        EmbeddedChannel ch = new EmbeddedChannel(
            new LineBasedFrameDecoder(4096),
            new StringDecoder(StandardCharsets.UTF_8),
            new StringEncoder(StandardCharsets.UTF_8),
            new OutboundDecorator(),
            new ReplyHandler()
        );

        try {
            // TCP có thể chia message làm nhiều phần.
            ch.writeInbound(Unpooled.copiedBuffer(
                "pi", StandardCharsets.UTF_8));
            Object early = ch.readOutbound();
            if (early != null) {
                ReferenceCountUtil.release(early);
                throw new AssertionError("Phản hồi quá sớm khi frame chưa đủ");
            }

            ch.writeInbound(Unpooled.copiedBuffer(
                "ng\n", StandardCharsets.UTF_8));
            expectOutbound(ch, "[netty] OK:PING\n");

            // Một lần nhận có thể chứa nhiều frame.
            ch.writeInbound(Unpooled.copiedBuffer(
                "hello\nworld\n", StandardCharsets.UTF_8));
            expectOutbound(ch, "[netty] OK:HELLO\n");
            expectOutbound(ch, "[netty] OK:WORLD\n");

            Object unexpected = ch.readOutbound();
            if (unexpected != null) {
                ReferenceCountUtil.release(unexpected);
                throw new AssertionError("Có phản hồi ngoài dự kiến");
            }
            System.out.println("Pipeline inbound/outbound PASS");
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
~~~

**Cách đọc thứ tự handler trong ví dụ:** `StringEncoder` **đứng trước** `OutboundDecorator` và `ReplyHandler`. Khi `ReplyHandler` gọi `ctx.writeAndFlush(String)`, outbound traversal đi ngược qua decorator để thêm prefix, rồi encoder biến String thành `ByteBuf`. Nếu đổi thứ tự encoder/decorator, decorator có thể nhận `ByteBuf` thay vì `String` và không thêm được prefix.

Mã được viết để minh họa pipeline, không cần import `ServerBootstrap` hoặc khởi tạo một EventLoopGroup mạng. `EmbeddedChannel` vẫn cần được đóng và release các message đang tồn khi test kết thúc. Việc gọi `readOutbound()` khiến test trở thành bên sở hữu `ByteBuf` được lấy ra, vì vậy phải gọi `release()` ngay cả khi phép so sánh thất bại.

### Điều gì cần kiểm tra khi test thất bại?

1. **Không có phản hồi:** kiểm tra business handler có nhận `String` chưa; codec có đúng thứ tự và frame đã kết thúc bằng `\n` chưa.
2. **Phản hồi chưa encode:** kiểm tra `StringEncoder` có nằm **trước** context gọi `ctx.writeAndFlush` không.
3. **Sai prefix:** kiểm tra vị trí outbound decorator so với encoder và business handler.
4. **Leak buffer:** kiểm tra mọi message lấy từ `readOutbound()` có release; không giữ `ByteBuf` từ callback sau khi auto-release.
5. **Hai phản hồi thiếu/mất:** kiểm tra logic frame decoder và số lượng outbound message, không giả định một socket read bằng một message.

## 12. Đưa pipeline vào TCP server thật

Khi đưa pipeline của `EmbeddedChannel` vào ứng dụng TCP, đặt handler trong `ChannelInitializer<SocketChannel>` ở `ServerBootstrap.childHandler(...)`. Ví dụ:

~~~java
import io.netty.channel.ChannelInitializer;
import io.netty.channel.socket.SocketChannel;

new ChannelInitializer<SocketChannel>() {
    @Override
    protected void initChannel(SocketChannel ch) {
        ch.pipeline()
            .addLast("frame", new LineBasedFrameDecoder(4096))
            .addLast("decode", new StringDecoder(StandardCharsets.UTF_8))
            .addLast("encode", new StringEncoder(StandardCharsets.UTF_8))
            .addLast("decorate",
                new InboundOutboundPipelineDemo.OutboundDecorator())
            .addLast("business",
                new InboundOutboundPipelineDemo.ReplyHandler())
            .addLast("errors", new CloseOnExceptionHandler());
    }
};
~~~

`CloseOnExceptionHandler` là handler do ứng dụng tự viết, ví dụ kế thừa `ChannelInboundHandlerAdapter`, log lỗi ở mức phù hợp rồi gọi `ctx.close()`. Trên TCP server thật còn cần chọn đúng `EventLoopGroup`, transport (NIO/epoll/kqueue/io_uring), bind port và graceful shutdown group. **Những phần đó không làm thay đổi hợp đồng inbound/outbound** của pipeline.

### Gắn TLS ở đâu?

Nếu dùng TLS, `SslHandler` phải tham gia luồng **mã hóa trước khi byte đi ra socket**, và **giải mã trước khi dữ liệu mã hóa đến application codec**. Thông thường đặt `SslHandler` gần đầu pipeline, trước các framing/codec ứng dụng. Bước bắt tay TLS, SNI, ALPN và hostname verification có chính sách riêng; `channelActive` của TCP không chứng minh TLS đã hoàn tất.

~~~text
HEAD -> [SslHandler] -> [FrameDecoder] -> [StringDecoder]
     -> [StringEncoder] -> [BusinessHandler] -> TAIL
~~~

Sơ đồ giả sử giao thức dòng chạy *bên trong TLS*. Khi gửi response, outbound từ business đi qua StringEncoder rồi SslHandler để mã hóa trước transport. Tương tự, inbound encrypted bytes đến SslHandler trước khi được giải mã thành dữ liệu mà frame decoder hiểu.

## 13. Backpressure và không chặn EventLoop

Netty có thể nhận dữ liệu nhanh hơn phía peer đọc hoặc nhanh hơn tầng business xử lý. Trong tình huống này, chỉ tăng số handler không giải quyết vấn đề. Hai tín hiệu hữu ích:

- `Channel.isWritable()`: trạng thái writable dựa trên pending outbound bytes/watermarks và các yếu tố điều khiển khác.
- `channelWritabilityChanged(ctx)`: **inbound event** khi writable state thay đổi; handler có thể tạm dừng producer hoặc giảm tốc đọc.

~~~java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx) {
    boolean writable = ctx.channel().isWritable();
    if (!writable) {
        pauseUpstream(ctx.channel()); // Hàm do ứng dụng cài.
    } else {
        resumeUpstream(ctx.channel()); // Hàm do ứng dụng cài.
    }
    ctx.fireChannelWritabilityChanged();
}
~~~

Đoạn này là minh họa nằm trong một handler; `pauseUpstream` và `resumeUpstream` không phải API của Netty. Có thể cân nhắc `Channel.config().setAutoRead(false)` để ngừng đọc tự động và bật lại khi đã giảm nghẽn, nhưng phải xem xét giao thức: nếu tạm dừng đọc toàn bộ làm mất khả năng nhận ACK/control message cần thiết, ứng dụng có thể tự gây deadlock. Watermark của Netty **không giới hạn** mọi queue tùy biến do ứng dụng tạo ra.

### Không làm việc blocking trong channelRead hoặc write

Những thao tác sau nên tránh trong EventLoop:

~~~java
// Anti-pattern bên trong một handler I/O:
Thread.sleep(2_000);
blockingDatabaseCall();
blockingHttpClient.send(request);
ctx.writeAndFlush(response).sync();  // Đợi kết quả ngay trong EventLoop.
~~~

Thay bằng API bất đồng bộ hoặc executor riêng có giới hạn số tác vụ/hàng đợi. Nếu cần xử lý `ByteBuf` sau khi callback kết thúc, sao chép hoặc `retain` một reference có chủ đích; worker phải release trong mọi nhánh (thành công, lỗi, hủy). Khi gửi kết quả về Channel, dùng `ctx.executor()`/`channel.eventLoop()` để bảo đảm state theo handler/Channel được xử lý đúng thứ tự.

## 14. Khi nào dùng ChannelDuplexHandler?

`ChannelDuplexHandler` gộp inbound và outbound callback vào một handler. Nó phù hợp với logic cần quan sát **hai chiều cho cùng một Channel**, chẳng hạn đo số message đã đọc và đã ghi:

~~~java
import io.netty.channel.ChannelDuplexHandler;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelPromise;

final class PerChannelTrafficMetrics extends ChannelDuplexHandler {
    private long inboundMessages;
    private long outboundMessages;

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        inboundMessages++;
        ctx.fireChannelRead(msg);
    }

    @Override
    public void write(
            ChannelHandlerContext ctx, Object msg, ChannelPromise promise) {
        outboundMessages++;
        ctx.write(msg, promise);
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) {
        System.out.printf("Read=%d, write=%d%n",
            inboundMessages, outboundMessages);
        ctx.fireChannelInactive();
    }
}
~~~

Handler này có mutable state theo Channel nên **tạo instance riêng cho mỗi Channel**, không đánh dấu `@Sharable` rồi tái sử dụng trên nhiều EventLoop. Đối với metric dùng chung giữa nhiều Channel, có thể dùng một shared stateless handler và cấu trúc đếm thread-safe (ví dụ `LongAdder`), hoặc lưu trạng thái trên `Channel.attr(...)`.

**Không nhầm số lần write với số byte đã ra mạng.** `write(...)` là một thao tác trong pipeline, có thể bị encoder tách thành nhiều buffer hoặc bị chặn trước transport. Muốn đo thông lượng thực, phải chọn vị trí quan sát hợp lý và kết hợp metrics của transport.

## 15. Handler lifecycle, ngoại lệ và cleanup

`handlerAdded(ctx)` và `handlerRemoved(ctx)` thuộc vòng đời **vị trí handler trong pipeline**. Chúng khác với `channelRegistered`, `channelUnregistered`, `channelActive` và `channelInactive`, vốn thuộc các trạng thái của Channel.

Ví dụ:

~~~text
Tạo Channel + pipeline
  |
  +-- addLast(handler)        → handlerAdded
  +-- register EventLoop     → channelRegistered
  +-- TCP connect / bind     → channelActive
  +-- nhận/ghi dữ liệu       → channelRead / write / flush
  +-- remove(handler)        → handlerRemoved (có thể khi Channel vẫn active)
  +-- Channel inactive       → channelInactive
  +-- deregister EventLoop   → channelUnregistered
~~~

Đây là **diễn tiến điển hình**, không phải thứ tự bất biến trong mọi trường hợp (chẳng hạn handler thêm vào sau khi kết nối active, connect thất bại hoặc Channel đóng trước khi active).

Nếu handler giữ buffer tích lũy, timer, subscription hoặc task bất đồng bộ, cleanup nên được tổ chức rõ ràng ở `channelInactive`, `handlerRemoved` hoặc cả hai theo ownership, và phải **idempotent** (gọi hai lần không release buffer hai lần). `channelUnregistered` không tự chứng minh toàn bộ outbound message đã tới peer.

### Xử lý lỗi trong pipeline

~~~java
final class CloseOnExceptionHandler extends ChannelInboundHandlerAdapter {
    @Override
    public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
        System.err.println("Lỗi pipeline: " + cause);
        ctx.close();
    }
}
~~~

Đặt handler xử lý lỗi ở vị trí downstream phù hợp để nhận các lỗi được forward tới nó. Một handler có thể giải quyết một loại lỗi nhất định tại chỗ, hoặc gọi `ctx.fireExceptionCaught(cause)` để chuyển tiếp. Không mặc định chỉ cần `exceptionCaught` là mọi future outbound tự hoàn tất theo ý ứng dụng; thao tác write/connect vẫn cần listener để xử lý thất bại.

## 16. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Hướng kiểm tra và sửa |
| --- | --- | --- |
| Không có response outbound sau khi business gọi `ctx.writeAndFlush(String)` | Encoder đặt **sau** context business nên bị bỏ qua. | In `pipeline.names()`; đặt encoder trước business hoặc cố ý write từ tail. |
| Handler phía sau không nhận `channelRead` | Handler trước override nhưng quên `ctx.fireChannelRead(msg)`. | Forward hoặc tiêu thụ/release có chủ đích. |
| Callback inbound chạy hai lần | Vừa gọi `super.channelRead(...)` vừa `ctx.fireChannelRead(...)`. | Chỉ chọn một cách forward. |
| `IllegalReferenceCountException` | Auto-release trong `SimpleChannelInboundHandler` nhưng vẫn dùng `ByteBuf` sau callback, hoặc release trùng. | Xác định ownership, copy/retain đúng thời điểm, test refCnt. |
| Cảnh báo ByteBuf leak | Handler chặn message mà không forward/release; task bất đồng bộ bỏ quên buffer. | Dùng `ReferenceCountUtil.release(...)` khi không forward; cleanup mọi nhánh. |
| Outbound future không hoàn tất | Override `write(...)` nhưng không forward hoặc fail promise. | Chuyển `ctx.write(msg, promise)` hoặc release và `promise.tryFailure(...)`. |
| Ghi có vẻ thành công nhưng peer không nhận | Có thể chưa flush, peer chậm/đã đóng hoặc application-level ACK chưa có. | Kiểm tra flush, future, timeout, TCP peer và protocol ACK. |
| Không giải mã được một message dài | Coi một `channelRead` là một message TCP hoàn chỉnh. | Dùng frame decoder giới hạn kích thước và codec đúng giao thức. |
| CPU cao/latency bất thường | Blocking call ở handler, busy loop hoặc outbound queue không kiểm soát. | Đo thời gian callback, offload work, giới hạn queue và áp dụng backpressure. |
| TLS lỗi khi đổi vị trí handler | `SslHandler` không còn nằm đúng chỗ trước codec ứng dụng. | Vẽ inbound/outbound, xác minh TLS handshake và dữ liệu mã hóa. |
| Handler nhận outbound sai kiểu | Đặt decorator sau/before encoder chưa đúng với kiểu message kỳ vọng. | Xác định kiểu tại mỗi vị trí, kiểm thử bằng EmbeddedChannel. |
| Một kết nối làm sai state của kết nối khác | Tái sử dụng handler có mutable state và gắn `@Sharable` không an toàn. | Tạo handler mỗi Channel hoặc dùng shared state thread-safe có chủ đích. |
| Close trên child làm toàn bộ service dừng | Handler gọi shutdown `EventLoopGroup` dùng chung. | Chỉ đóng Channel hiện tại; owner ứng dụng mới dừng group. |

## 17. Bài tập thực hành và tình huống ứng dụng

**Bài tập 1 — đọc hướng lan truyền.** Với pipeline `A: inbound → B: outbound → C: inbound → D: outbound → E: inbound`, xác định handler nhận (a) dữ liệu inbound, (b) `channel.writeAndFlush(...)`, (c) `ctx.writeAndFlush(...)` gọi từ C, (d) `ctx.fireChannelRead(...)` gọi từ A. Giải thích vì sao D không nhận trường hợp (c).

**Bài tập 2 — thay đổi thứ tự codec.** Chạy `InboundOutboundPipelineDemo`, sau đó đặt `StringEncoder` **sau** `ReplyHandler`. Quan sát kiểu message outbound hoặc lỗi; giải thích nguyên nhân và khôi phục đúng thứ tự.

**Bài tập 3 — quyền sở hữu ByteBuf.** Viết một `SimpleChannelInboundHandler<ByteBuf>` echo lại cùng buffer; thử bỏ `retain()` và dùng leak detector/`EmbeddedChannel` để tìm lỗi. Khôi phục phiên bản đúng, bảo đảm buffer outbound được release trong mọi nhánh.

**Bài tập 4 — write promise.** Thêm `RejectLargeBuffers` vào pipeline ở vị trí nhận được `ByteBuf` outbound. Gửi message vượt giới hạn, dùng listener kiểm tra future thất bại, rồi xác nhận buffer đã được release.

**Bài tập 5 — backpressure.** Tạo handler theo dõi `channelWritabilityChanged`; thiết lập `WRITE_BUFFER_WATER_MARK` thích hợp và mô phỏng client nhận chậm trên TCP thật. Khi isWritable chuyển false, tạm dừng upstream producer. Không dựa vào `EmbeddedChannel` để kết luận send buffer kernel đã đầy.

**Bài tập 6 — giao thức UDP/TLS.** So sánh việc nhận `DatagramPacket` với TCP `ByteBuf` qua decoder; mô tả vì sao UDP không cần length-field framing cho ranh giới datagram nhưng vẫn cần kiểm tra độ dài/giao thức. Vẽ pipeline TLS đúng hướng từ `SslHandler` tới decoder ứng dụng rồi ngược về encoder/TLS.

### Câu hỏi đánh giá nhanh

1. **Inbound đi theo hướng nào?** HEAD → TAIL, qua các context hỗ trợ inbound.
2. **Outbound đi theo hướng nào?** Từ điểm phát thao tác ngược về HEAD, qua các context hỗ trợ outbound.
3. **`channelWritabilityChanged` thuộc hướng nào?** Là inbound event, dù nó nói về khả năng ghi.
4. **`ctx.read()` thuộc hướng nào?** Outbound operation yêu cầu đọc.
5. **`ctx.writeAndFlush` và `channel.writeAndFlush` khác gì?** Khác điểm bắt đầu tìm outbound handler: context hiện tại so với tail.
6. **Vì sao phải gọi `ctx.fireChannelRead(msg)`?** Khi handler không tiêu thụ message, phải tiếp tục inbound chain để handler sau xử lý.
7. **Trong `SimpleChannelInboundHandler<ByteBuf>`, khi echo nguyên buffer cần làm gì?** `retain()` trước khi write, vì inbound được auto-release sau callback theo mặc định.
8. **Override `write(...)` nhưng không forward thì phải làm gì?** Release message mình còn sở hữu và fail promise.
9. **`ChannelFuture` ghi thành công có bảo đảm peer xử lý request không?** Không; cần xác nhận ở giao thức ứng dụng nếu có yêu cầu.
10. **Có nên thực hiện blocking JDBC/HTTP trong `channelRead` không?** Không; offload hoặc dùng API bất đồng bộ, quản lý giới hạn queue và ownership.

**Tiêu chí hoàn thành:** Bạn xác định chính xác đường đi inbound/outbound trên pipeline bất kỳ, cài một handler quan sát và một handler biến đổi outbound đúng contract, đọc được future write/flush, biết ai release `ByteBuf` và có test `EmbeddedChannel` bao phủ fragmented input cùng outbound encoding.

## 18. Tài liệu tham khảo

- [Netty 4.2 — `ChannelInboundHandler`](https://netty.io/4.2/api/io/netty/channel/ChannelInboundHandler.html): callback inbound và hợp đồng chuyển tiếp event.
- [Netty 4.2 — `ChannelOutboundHandler`](https://netty.io/4.2/api/io/netty/channel/ChannelOutboundHandler.html): thao tác outbound, `write` và `ChannelPromise`.
- [Netty 4.2 — `ChannelPipeline`](https://netty.io/4.2/api/io/netty/channel/ChannelPipeline.html): hướng inbound/outbound và cách gọi từ context.
- [Netty 4.2 — `ChannelHandlerContext`](https://netty.io/4.2/api/io/netty/channel/ChannelHandlerContext.html): `fireChannelRead`, `write`, `flush`, `read` và các cách khởi phát.
- [Netty 4.2 — `ChannelInboundHandlerAdapter`](https://netty.io/4.2/api/io/netty/channel/ChannelInboundHandlerAdapter.html), [`ChannelOutboundHandlerAdapter`](https://netty.io/4.2/api/io/netty/channel/ChannelOutboundHandlerAdapter.html) và [`ChannelDuplexHandler`](https://netty.io/4.2/api/io/netty/channel/ChannelDuplexHandler.html).
- [Netty 4.2 — `SimpleChannelInboundHandler`](https://netty.io/4.2/api/io/netty/channel/SimpleChannelInboundHandler.html), [`ByteBuf`](https://netty.io/4.2/api/io/netty/buffer/ByteBuf.html) và [`ReferenceCountUtil`](https://netty.io/4.2/api/io/netty/util/ReferenceCountUtil.html).
- [Netty 4.2 — `EmbeddedChannel`](https://netty.io/4.2/api/io/netty/channel/embedded/EmbeddedChannel.html) và [Netty User Guide for 4.x](https://netty.io/wiki/user-guide-for-4.x.html): kiểm thử pipeline và các ví dụ handler.

> **Kết luận:** `ChannelInboundHandler` giúp nhận và xử lý sự kiện từ transport đi vào ứng dụng; `ChannelOutboundHandler` giúp kiểm soát các thao tác từ ứng dụng đi ra transport. Chọn đúng loại handler, giữ thứ tự codec hợp lý, forward/release đúng message và không chặn EventLoop là nền tảng cho Netty TCP/UDP an toàn, dễ kiểm thử và mở rộng.
