# ChannelHandler và ChannelHandlerContext

> **Chương:** Kiến trúc Netty  
> **Phạm vi module:** `RUNTIME_NETWORK_ENGINE_NETTY` — xây dựng client/server mạng bất đồng bộ với Netty, hiểu EventLoop, Channel, pipeline handler, codec, TCP/UDP; quản lý ByteBuf, reference counting, backpressure, TLS, kiểm thử EmbeddedChannel và tránh chặn EventLoop.

Trong Netty, `Channel` đại diện cho một điểm cuối I/O, còn `ChannelPipeline` là chuỗi xử lý gắn với Channel đó. **`ChannelHandler` định nghĩa hành vi xử lý** (đọc dữ liệu, mã hóa, xác thực, ghi dữ liệu, xử lý lỗi); **`ChannelHandlerContext` là ngữ cảnh của *một vị trí handler trong pipeline***. Phân biệt hai thành phần này giúp ta định tuyến sự kiện chính xác, không làm mất bản tin, không release `ByteBuf` sai và không chặn luồng I/O.

Một handler nghiệp vụ có thể rất ngắn:

~~~java
final class EchoHandler extends SimpleChannelInboundHandler<String> {
    @Override
    protected void channelRead0(ChannelHandlerContext ctx, String msg) {
        ctx.writeAndFlush(msg + "\n");
    }
}
~~~

Nhưng đoạn mã này chỉ hoạt động đúng khi ta hiểu: `msg` được handler phía trước giải mã thế nào, `ctx.writeAndFlush(...)` đi qua những outbound handler nào, ai chịu trách nhiệm giải phóng thông điệp và callback đang chạy trên executor nào.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt `Channel`, `ChannelPipeline`, `ChannelHandler` và `ChannelHandlerContext`.
2. Giải thích luồng sự kiện **inbound (head → tail)** và **outbound (tail → head)**, cũng như cách `ctx` thay đổi điểm bắt đầu lan truyền.
3. Sử dụng `ChannelInboundHandler`, `ChannelOutboundHandler`, `ChannelDuplexHandler` và các lớp adapter đúng mục đích.
4. Biết khi nào gọi `ctx.fireChannelRead(msg)`, `ctx.write(...)`, `ctx.writeAndFlush(...)` và `ctx.close()`.
5. Quản lý vòng đời handler, trạng thái theo kết nối, `@Sharable` và quyền sở hữu `ByteBuf`.
6. Xử lý write bất đồng bộ, lỗi và backpressure; kiểm thử pipeline bằng `EmbeddedChannel`.

## 2. Bốn đối tượng trong kiến trúc pipeline

| Đối tượng | Chức năng | Phạm vi / lưu ý |
| --- | --- | --- |
| `Channel` | Đại diện kết nối TCP, listening socket, UDP socket hoặc kênh vận chuyển khác; có `id()`, `eventLoop()`, `config()` và `pipeline()`. | Một Channel thường sở hữu **một** pipeline. |
| `ChannelPipeline` | Chuỗi có thứ tự các vị trí handler; điều phối sự kiện inbound/outbound. | Có thể `addFirst`, `addLast`, `addBefore`, `replace`, `remove`. |
| `ChannelHandler` | Thành phần xử lý dữ liệu, sự kiện hoặc thao tác I/O. | Một đối tượng handler có thể chỉ dùng cho một Channel, hoặc được chia sẻ nếu được thiết kế an toàn. |
| `ChannelHandlerContext` (gọi tắt `ctx`) | Ngữ cảnh gắn với **một lần thêm handler vào pipeline**; biết handler, Channel, pipeline và executor liên quan. | Là điểm định tuyến sự kiện và thao tác outbound **từ vị trí hiện tại**. |

Hãy hình dung `ChannelPipeline` là dây chuyền xử lý, `ChannelHandler` là một công đoạn, còn `ChannelHandlerContext` là **vị trí đã lắp công đoạn ấy** trong dây chuyền. Một `ChannelHandler` có thể được tái sử dụng giữa nhiều pipeline nếu được thiết kế cho việc chia sẻ; mỗi vị trí vẫn có `ctx` riêng.

~~~mermaid
flowchart LR
    S["Socket / Transport"] --> HEAD["Head context"]
    HEAD --> F["FrameDecoder<br/>inbound"]
    F --> D["StringDecoder<br/>inbound"]
    D --> B["BusinessHandler<br/>inbound"]
    B --> TAIL["Tail context"]
    TAIL -. "Outbound từ tail" .-> E["StringEncoder<br/>outbound"]
    E -. "Ghi ra transport" .-> HEAD
~~~

Sơ đồ trên mô tả **hai hướng tìm handler**, không có nghĩa dữ liệu luôn chạy qua tất cả node theo thứ tự vẽ. Netty bỏ qua handler không xử lý loại sự kiện tương ứng. Trong pipeline có thể cùng tồn tại handler inbound, outbound và duplex.

### Phân biệt handler và context bằng ví dụ

~~~java
ChannelPipeline pipeline = channel.pipeline();
pipeline.addLast("decoder", new StringDecoder(StandardCharsets.UTF_8));
pipeline.addLast("business", new BusinessHandler());

ChannelHandlerContext businessCtx = pipeline.context("business");
ChannelHandler installedHandler = businessCtx.handler();
Channel owner = businessCtx.channel();
~~~

`businessCtx` gắn với vị trí tên `business` của pipeline này; `businessCtx.channel()` trả về Channel sở hữu pipeline. `ctx.handler()` trả về handler ở vị trí đó; `ctx.name()` trả về tên vị trí. Khi tháo handler khỏi pipeline, không nên tiếp tục coi `ctx` cũ là điểm xử lý đang hoạt động.

## 3. ChannelHandler: inbound, outbound và duplex

`ChannelHandler` là giao diện gốc; cách thuận tiện nhất là kế thừa các adapter tương ứng hoặc handler chuyên dụng của Netty.

| Loại | Vai trò | Callback thường dùng |
| --- | --- | --- |
| `ChannelInboundHandler` | Nhận các sự kiện từ transport hoặc từ handler inbound phía trước. | `channelRegistered`, `channelActive`, `channelRead`, `channelReadComplete`, `channelInactive`, `channelWritabilityChanged`, `userEventTriggered`. |
| `ChannelOutboundHandler` | Chặn/xử lý các thao tác outbound trước khi đến transport. | `bind`, `connect`, `disconnect`, `close`, `deregister`, `read`, `write`, `flush`. |
| `ChannelDuplexHandler` | Vừa nhận sự kiện inbound, vừa tham gia các thao tác outbound. | Có thể ghi log hai hướng, quản lý flow control hoặc biến đổi thông điệp. |
| `ChannelInboundHandlerAdapter` | Adapter cơ sở cho handler inbound; các callback mặc định thường chuyển tiếp sự kiện. | Phù hợp khi xử lý nhiều loại inbound event hoặc muốn tự kiểm soát giải phóng message. |
| `ChannelOutboundHandlerAdapter` | Adapter cơ sở cho handler outbound; các phương thức mặc định chuyển tiếp thao tác. | Phù hợp để kiểm tra, sửa, chặn hoặc thống kê outbound write. |
| `SimpleChannelInboundHandler<I>` | Xử lý message thuộc kiểu `I` và **tự release message đã nhận theo mặc định** sau callback. | Phù hợp với handler tiêu thụ message, nhất là sau codec. |
| `ChannelInitializer<C>` | Cấu hình pipeline của Channel mới rồi tự gỡ khỏi pipeline. | Thường đặt trong `ServerBootstrap.childHandler(...)` hoặc `Bootstrap.handler(...)`. |

**Lưu ý:** `ChannelHandlerContext` không thay đổi loại handler. Khi một context nằm cạnh một outbound handler, gọi `ctx.fireChannelRead(...)` vẫn tìm **inbound handler kế tiếp**, chứ không ép outbound handler phải nhận event inbound.

### Sự kiện inbound đến từ đâu?

- `channelRegistered`: Channel đã đăng ký với EventLoop; chưa đồng nghĩa TCP đã kết nối.
- `channelActive`: Channel chuyển sang trạng thái hoạt động; thường ứng với kết nối TCP được thiết lập.
- `channelRead`: có một đối tượng dữ liệu inbound, chẳng hạn `ByteBuf`, `DatagramPacket`, `HttpRequest` hoặc POJO sau codec.
- `channelReadComplete`: kết thúc một đợt đọc do transport/handler phát ra; không có nghĩa đã nhận đủ một message nghiệp vụ.
- `userEventTriggered`: sự kiện tùy chỉnh, ví dụ một `IdleStateEvent` từ `IdleStateHandler`.
- `channelWritabilityChanged`: trạng thái `Channel.isWritable()` thay đổi, thường liên quan giới hạn hàng đợi ghi.
- `channelInactive` và `channelUnregistered`: Channel ngừng hoạt động hoặc không còn đăng ký với EventLoop; xử lý dọn tài nguyên nên chịu được callback đến trong các kịch bản đóng/lỗi khác nhau.
- `exceptionCaught`: xử lý lỗi được lan truyền trong pipeline; cần quyết định ghi log, gửi phản hồi lỗi, chuyển tiếp hay đóng kết nối.

Với outbound, lời gọi `ctx.write(msg)` là thao tác **xếp dữ liệu vào đường ghi**, còn `flush()` yêu cầu đẩy dữ liệu đã ghi xuống các handler/transport. `writeAndFlush(msg)` kết hợp cả hai. Ghi trả về `ChannelFuture` để theo dõi bất đồng bộ; nó không bảo đảm peer đã xử lý message.

## 4. Hai chiều lan truyền sự kiện: inbound và outbound

Một pipeline đơn giản có thứ tự:

~~~text
HEAD -> [A: inbound] -> [B: outbound] -> [C: inbound] -> [D: outbound] -> TAIL

Inbound sự kiện channelRead từ transport:
HEAD  --->  A  --------->  C  ----------------------->  TAIL

Outbound channel.write(...) bắt đầu tại TAIL:
HEAD  <--------------  B  <----------------  D  <---  TAIL

Outbound ctx.write(...) gọi bên trong handler C:
HEAD  <--------------  B  <----------------  C
                                        (D bị bỏ qua)
~~~

**Quy tắc cần nhớ:**

1. **Inbound** di chuyển từ **head về tail**. Handler inbound đang nhận `channelRead` muốn chuyển tiếp phải gọi `ctx.fireChannelRead(msg)` (hoặc adapter làm việc này theo mặc định).
2. **Outbound** di chuyển từ **tail về head**. Khi gọi `channel.writeAndFlush(msg)` hoặc `pipeline.writeAndFlush(msg)`, Netty bắt đầu tìm outbound handler từ phía tail.
3. Khi gọi **`ctx.writeAndFlush(msg)`**, Netty bắt đầu tìm outbound handler từ **context hiện tại**, đi ngược về head. Các outbound handler **nằm sau** context hiện tại bị bỏ qua.
4. `ctx.fireExceptionCaught(cause)` đưa lỗi tới handler phù hợp **phía sau** context hiện tại (hướng inbound); `ctx.fireUserEventTriggered(...)` cũng đi theo hướng inbound.

Phân biệt hai kiểu write rất quan trọng khi đặt encoder:

~~~java
// Trong một inbound handler "business":
ctx.writeAndFlush(response);         // Outbound đi ngược từ "business" về head.
ctx.channel().writeAndFlush(response); // Outbound bắt đầu từ tail.
~~~

Với pipeline `frame → decode → encode → business`, đặt encoder **trước business** bảo đảm `ctx.writeAndFlush` ở business đi qua encoder. Nếu encoder đặt **sau business**, `ctx.writeAndFlush` sẽ bỏ qua encoder và dữ liệu String có thể đi tới transport dưới dạng message không được hỗ trợ, dẫn đến lỗi như `UnsupportedOperationException` hoặc bị loại bỏ trong quá trình xử lý outbound.

### Mô hình chi tiết cho một TCP protocol

~~~mermaid
flowchart TB
    IO["TCP Socket / EventLoop"] --> FD["LineBasedFrameDecoder<br/>ByteBuf -> frame ByteBuf"]
    FD --> SD["StringDecoder<br/>ByteBuf -> String"]
    SD --> APP["BusinessHandler<br/>channelRead0(ctx, String)"]
    APP --> |"ctx.writeAndFlush(String)"| SE["StringEncoder<br/>String -> ByteBuf"]
    SE --> IO
~~~

Trong ví dụ này, frame decoder và string decoder xử lý inbound; string encoder xử lý outbound. Handler nghiệp vụ nhận `String` nên không cần tự chuyển byte sang UTF-8, nhưng vẫn phải quyết định framing cho phản hồi (ví dụ thêm `\n`).

## 5. ChannelHandlerContext cung cấp những gì?

`ctx` là API quan trọng nhất bên trong callback của handler. Có thể nhóm phương thức theo mục đích:

| API | Công dụng | Điểm dễ sai |
| --- | --- | --- |
| `ctx.channel()` | Lấy Channel đang xử lý. | Dùng Channel cho thao tác bắt đầu từ toàn pipeline khi thật sự cần. |
| `ctx.pipeline()` | Truy cập pipeline và chỉnh sửa handler tại runtime. | Thay đổi thứ tự handler có thể thay đổi hướng xử lý/đường encode. |
| `ctx.name()` / `ctx.handler()` | Lấy tên context và handler tương ứng. | Handler instance không đồng nghĩa context trong mọi pipeline. |
| `ctx.executor()` | Lấy `EventExecutor` gắn với context. | Có thể là executor được gán riêng, không nhất thiết là I/O EventLoop. |
| `ctx.alloc()` | Lấy `ByteBufAllocator` phù hợp với Channel. | Cấp phát buffer phải có chiến lược `release`/chuyển quyền sở hữu. |
| `ctx.fireChannelRead(msg)` | Tiếp tục lan truyền message inbound tới handler kế tiếp. | Không được vừa forward vừa `release()` như thể mình còn sở hữu buffer. |
| `ctx.fireChannelActive()` / `ctx.fireUserEventTriggered(evt)` | Lan truyền inbound event tới handler kế tiếp. | Quên forward có thể làm event không đến handler phía sau. |
| `ctx.write(msg)` | Bắt đầu thao tác outbound từ context hiện tại, chưa flush. | Dữ liệu có thể vẫn ở outbound queue đến khi flush. |
| `ctx.flush()` / `ctx.writeAndFlush(msg)` | Flush dữ liệu outbound hoặc write rồi flush. | Không được suy ra remote peer đã xử lý dữ liệu. |
| `ctx.read()` | Yêu cầu một lượt đọc qua đường outbound, hữu ích khi điều khiển đọc thủ công. | Không có nghĩa gọi `SocketChannel.read` đồng bộ ngay trong handler. |
| `ctx.close()` / `ctx.disconnect()` | Gửi thao tác đóng/ngắt kết nối theo outbound path. | Xem kết quả qua future và giữ thứ tự flush/close phù hợp. |

**Về executor:** thông thường handler không được offload sẽ chạy trên EventLoop của Channel. Nếu thêm handler qua một `EventExecutorGroup` riêng, `ctx.executor()` có thể trả executor của nhóm đó. Khi cần cập nhật state gắn với handler, gửi công việc về `ctx.executor()`; khi cần ràng buộc cụ thể với I/O EventLoop, xác định rõ `ctx.channel().eventLoop()`. Không mặc định chúng luôn là cùng một thread.

## 6. Viết một inbound handler đúng cách

Đây là adapter ghi nhận kích thước message rồi **chuyển tiếp** để decoder hoặc business handler phía sau tiếp tục xử lý:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;

final class InboundMetricsHandler extends ChannelInboundHandlerAdapter {
    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        if (msg instanceof ByteBuf) {
            int bytes = ((ByteBuf) msg).readableBytes();
            System.out.println("Nhận " + bytes + " byte");
        }
        ctx.fireChannelRead(msg); // Chuyển quyền xử lý xuống handler tiếp theo.
    }

    @Override
    public void channelReadComplete(ChannelHandlerContext ctx) {
        ctx.fireChannelReadComplete();
    }

    @Override
    public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
        ctx.fireExceptionCaught(cause); // Cho handler lỗi phía sau xử lý.
    }
}
~~~

Ở đây **không gọi `ReferenceCountUtil.release(msg)`**, vì message được chuyển tiếp. Handler phía sau (hoặc tail của pipeline khi không có handler tiêu thụ) sẽ nhận trách nhiệm tiếp theo. Nếu chủ động **tiêu thụ** một message là `ByteBuf` và không forward, handler phải release nó:

~~~java
import io.netty.util.ReferenceCountUtil;

@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    try {
        inspectAndConsume(msg); // Tự xử lý, không forward.
    } finally {
        ReferenceCountUtil.release(msg);
    }
}
~~~

Đoạn thứ hai là minh họa **thay thế** phương thức `channelRead` trong handler khác, không dùng đồng thời hai phương thức trong cùng một lớp. `ReferenceCountUtil.release` an toàn cho các message không reference-counted (không giải phóng gì) và giải phóng reference-counted message khi đúng quyền sở hữu. Nếu cần giữ message để xử lý bất đồng bộ, phải sao chép dữ liệu hoặc `retain()` có chủ đích rồi `release()` đúng một lần sau khi dùng xong.

## 7. SimpleChannelInboundHandler và quyền sở hữu ByteBuf

`SimpleChannelInboundHandler<I>` hữu ích với handler chỉ cần xử lý kiểu `I`. Mặc định nó **tự gọi release sau `channelRead0`** cho message phù hợp. Đối với `String`, release không có tác dụng; đối với `ByteBuf`, đây là quy tắc sống còn.

### Ví dụ an toàn: echo bằng ByteBuf

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

final class ByteBufEchoHandler extends SimpleChannelInboundHandler<ByteBuf> {
    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
        // Handler sẽ auto-release msg sau callback.
        // Giữ thêm một reference cho luồng ghi bất đồng bộ.
        ctx.writeAndFlush(msg.retain());
    }
}
~~~

Luồng sở hữu trong ví dụ:

~~~text
ByteBuf inbound ban đầu: refCnt = 1
            |
            | msg.retain()
            v
            refCnt = 2
            |
            +--> auto-release của SimpleChannelInboundHandler: -1
            |
            +--> outbound transport/handler tiêu thụ và release: -1
            v
          refCnt = 0
~~~

**Không gọi `msg.release()` thêm trong `channelRead0`** ở ví dụ này. Nếu dùng `ChannelInboundHandlerAdapter` thay vì `SimpleChannelInboundHandler`, cách chuyển quyền sở hữu sẽ khác: sau khi `ctx.writeAndFlush(msg)`, transport/handler outbound tiếp tục quản lý message, và adapter không tự động release.

### Xử lý bất đồng bộ: copy hoặc retain

Nếu muốn tính toán trên một `ByteBuf` bằng worker pool, không nên giữ một tham chiếu `msg` rồi dùng sau khi `channelRead0` trả về:

~~~java
// Trong channelRead0(ctx, ByteBuf msg):
byte[] bytes = new byte[msg.readableBytes()];
msg.getBytes(msg.readerIndex(), bytes); // Bản sao độc lập; không đổi readerIndex.

workerExecutor.execute(() -> {
    String result = doCpuIntensiveWork(bytes);
    ctx.executor().execute(() -> {
        if (ctx.channel().isActive()) {
            ctx.writeAndFlush(result);
        }
    });
});
~~~

Đây là đoạn **minh họa trong một handler**: `workerExecutor`, `doCpuIntensiveWork` và encoder cho `String` là các thành phần phải được ứng dụng cung cấp. Sao chép giúp worker không giữ `ByteBuf` có reference count; đổi lại phải quản lý số công việc đang xếp hàng và kích thước bản sao.

Nếu không muốn copy, có thể `retain()` trước khi chuyển sang thread khác, sau đó `release()` trong `finally` của worker; đồng thời phải xử lý khả năng không nhận được task, callback lỗi hoặc channel đóng. Với dữ liệu nhạy cảm, cân nhắc chính sách xóa bộ đệm và tránh log payload.

## 8. Outbound handler: xử lý write và ChannelPromise

Trong `ChannelOutboundHandlerAdapter`, override `write(...)` cần **chuyển tiếp cả message và promise**. Promise sẽ hoàn tất khi thao tác outbound tương ứng hoàn tất hoặc thất bại. Không tự ý tạo promise mới rồi bỏ promise gốc.

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelOutboundHandlerAdapter;
import io.netty.channel.ChannelPromise;

final class OutboundMetricsHandler extends ChannelOutboundHandlerAdapter {
    @Override
    public void write(ChannelHandlerContext ctx, Object msg,
                      ChannelPromise promise) throws Exception {
        System.out.println("Outbound type = " + msg.getClass().getSimpleName());
        ctx.write(msg, promise); // Chuyển tiếp đúng message/promise.
    }

    @Override
    public void flush(ChannelHandlerContext ctx) throws Exception {
        ctx.flush(); // Không nuốt lệnh flush.
    }
}
~~~

Khi handler cần **từ chối** một outbound message, không chỉ return:

~~~java
if (rejected) {
    ReferenceCountUtil.release(msg);
    promise.tryFailure(new IllegalArgumentException("Message bị từ chối"));
    return;
}
ctx.write(msg, promise);
~~~

Đây là nhánh ví dụ trong phương thức `write(...)`, với `rejected` do chính sách ứng dụng quyết định. Phải xử lý **cả** tài nguyên message lẫn trạng thái promise; nếu không, lời gọi phía trên có thể chờ future mãi hoặc rò rỉ `ByteBuf`. Nếu encoder tạo `ByteBuf` mới từ message đầu vào, cần hiểu rõ codec sở hữu và release message cũ thế nào trước khi thêm release thủ công.

### Write không đồng nghĩa flush, future không đồng nghĩa ACK

~~~java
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

Ví dụ ghép ba write trước một lần flush. `ChannelFuture` cho biết kết quả của thao tác write ở phía Netty, **không chứng minh** peer đã nhận, giải mã hoặc xử lý nghiệp vụ thành công. Nếu cần bảo đảm nhận ở tầng ứng dụng, thiết kế response/ack, timeout và retry phù hợp; việc retry phải tính đến nguy cơ gửi trùng.

Không gọi `future.sync()`, `future.await()` hoặc `Thread.sleep(...)` trong callback EventLoop; các thao tác chờ này có thể chặn I/O cho nhiều Channel.

## 9. Handler, context và vòng đời của Channel

Các callback quan trọng:

~~~text
pipeline.addLast(handler)
    |
    v
handlerAdded(ctx)
    |
    v
channelRegistered(ctx) / channelActive(ctx)
    |
    v
channelRead(ctx, msg) / channelReadComplete(ctx) / ...
    |
    v
channelInactive(ctx) / channelUnregistered(ctx)
    |
    v
handlerRemoved(ctx) khi tháo handler
~~~

Sơ đồ là **diễn tiến thông thường**, không phải một thứ tự bất biến trong mọi đường lỗi, việc thêm handler sau khi Channel active hay thay handler động. `handlerAdded` được gọi khi context được đưa vào pipeline theo quy tắc đăng ký/executor của Netty; `handlerRemoved` khi context bị tháo. Các handler có thể được thêm, thay, gỡ trong lúc Channel còn hoạt động.

Ví dụ thêm decoder sau khi xác định giao thức:

~~~java
// Chỉ minh họa khi đã xác định kết nối đang dùng giao thức line-based.
ChannelPipeline p = ctx.pipeline();
if (p.get("lineDecoder") == null) {
    p.addBefore(ctx.name(), "lineDecoder", new LineBasedFrameDecoder(4096));
}
~~~

Trong hệ thống thật, cần bảo đảm không có byte đã bị đọc trước khi cài decoder mà chưa được xử lý, và không làm thay đổi pipeline giữa lúc các callback phụ thuộc nhau đang thực thi. Đừng coi `handlerAdded` là sự kiện đồng nghĩa với kết nối đã active: nếu cần gửi dữ liệu sau khi kết nối hoàn tất, xử lý qua `channelActive`.

### handlerRemoved và cleanup

Tài nguyên gắn riêng với Channel (buffer tạm, bộ đếm, tiến trình xác thực, subscription) nên được dọn khi kết nối đóng hoặc handler bị gỡ, với logic **idempotent** (gọi nhiều lần cũng an toàn). Việc gọi `ctx.close()` yêu cầu đóng Channel bất đồng bộ, không nhất thiết giải phóng ngay mọi tài nguyên trong cùng dòng lệnh.

## 10. @Sharable và trạng thái theo kết nối

Một handler có mutable state ví dụ:

~~~java
final class BadSharedCounter extends ChannelInboundHandlerAdapter {
    private int bytesReceived; // Sẽ là dữ liệu dùng chung nếu tái sử dụng instance!
}
~~~

Nếu cùng một instance này được đặt trong nhiều pipeline, `bytesReceived` không còn là số byte theo **mỗi** kết nối; việc cập nhật từ nhiều EventLoop còn có rủi ro race condition.

Chỉ gắn `@ChannelHandler.Sharable` cho handler thực sự an toàn khi dùng trên nhiều Channel. Bản thân annotation **không tạo ra thread safety**:

~~~java
import io.netty.channel.ChannelHandler;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import java.util.concurrent.atomic.LongAdder;

@ChannelHandler.Sharable
final class SharedMetricsHandler extends ChannelInboundHandlerAdapter {
    private final LongAdder messages = new LongAdder();

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        messages.increment();
        ctx.fireChannelRead(msg);
    }

    long totalMessages() {
        return messages.sum();
    }
}
~~~

Ví dụ trên đếm **tổng số message của tất cả Channel** và dùng `LongAdder` an toàn với nhiều EventLoop. Với trạng thái theo kết nối (đang xác thực hay chưa, frame chưa hoàn chỉnh, byte pending), có thể:

- Tạo **handler instance mới cho mỗi child Channel** bên trong `ChannelInitializer`.
- Dùng `Channel.attr(AttributeKey<T>)` để gắn state theo Channel nếu một shared handler phải tra cứu nó.
- Sử dụng handler/codec có sẵn vốn đã quản lý trạng thái theo Channel, đọc hợp đồng `@Sharable` trước khi tái sử dụng.

Không chia sẻ tùy tiện `ByteToMessageDecoder` có trạng thái tích lũy giữa nhiều kết nối. Một decoder giữ dữ liệu chưa đủ frame thuộc về từng luồng byte riêng; trộn trạng thái sẽ gây lỗi giao thức, leak hoặc lộ dữ liệu giữa các client.

## 11. Ví dụ thực tế: TCP line server với decoder, encoder và business handler

Đoạn sau minh họa một server chạy Netty **4.2** bằng Java NIO transport: client gửi dòng kết thúc bằng `\n`, server phản hồi dòng chữ hoa. Dùng `LineBasedFrameDecoder` tránh giả định TCP read khớp với ranh giới message, `StringDecoder` chuyển `ByteBuf` thành `String`, `StringEncoder` xử lý outbound. `ChannelInitializer` cài các handler riêng cho mỗi kết nối.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.MultiThreadIoEventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioIoHandler;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;
import java.util.Locale;

public final class LineServer {
    static final class UppercaseHandler extends SimpleChannelInboundHandler<String> {
        @Override
        protected void channelRead0(ChannelHandlerContext ctx, String line) {
            ctx.writeAndFlush(line.toUpperCase(Locale.ROOT) + "\n");
        }
    }

    static final class ErrorHandler extends ChannelInboundHandlerAdapter {
        @Override
        public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
            System.err.println("Client error: " + cause);
            ctx.close();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss =
            new MultiThreadIoEventLoopGroup(1, NioIoHandler.newFactory());
        EventLoopGroup workers =
            new MultiThreadIoEventLoopGroup(NioIoHandler.newFactory());

        try {
            ServerBootstrap server = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast("frame", new LineBasedFrameDecoder(4096))
                            .addLast("decode",
                                new StringDecoder(StandardCharsets.UTF_8))
                            .addLast("encode",
                                new StringEncoder(StandardCharsets.UTF_8))
                            .addLast("business", new UppercaseHandler())
                            .addLast("errors", new ErrorHandler());
                    }
                });

            // sync() ở main thread; không gọi trong callback EventLoop.
            Channel serverChannel = server.bind(9001).sync().channel();
            System.out.println("Line server đang nghe ở :9001");
            serverChannel.closeFuture().sync();
        } finally {
            boss.shutdownGracefully();
            workers.shutdownGracefully();
        }
    }
}
~~~

**Yêu cầu dependency:** ít nhất các artifact Netty cho transport, handler và codec string/line tương ứng; cấu hình bằng `netty-bom` và các artifact cụ thể, tránh trộn Netty 4.1/4.2 trong cùng runtime. Mã mẫu dùng `MultiThreadIoEventLoopGroup` / `NioIoHandler` của Netty 4.2; với Netty 4.1, cách khởi tạo EventLoopGroup có thể khác, nhưng khái niệm `ChannelHandler` và `ChannelHandlerContext` giữ nguyên.

Thử gửi từ terminal khác (khi có `nc`):

~~~bash
printf 'hello world\n' | nc 127.0.0.1 9001
~~~

Kết quả kỳ vọng trên TCP stream là `HELLO WORLD\n`. Tùy bản netcat, chương trình có thể tiếp tục chờ sau khi hiển thị phản hồi; có thể đóng kết nối bằng tùy chọn phù hợp với biến thể `nc` đang dùng.

### Luồng chạy của một bản tin

1. Socket nhận byte `hello world\n`; inbound `ByteBuf` tới `LineBasedFrameDecoder`.
2. Frame decoder phát ra frame không chứa `\n` (với cấu hình mặc định bỏ delimiter).
3. `StringDecoder` chuyển frame thành `"hello world"`.
4. `UppercaseHandler.channelRead0(...)` nhận `String` và gọi `ctx.writeAndFlush("HELLO WORLD\n")`.
5. Outbound traversal bắt đầu từ context `business`, đi ngược đến `StringEncoder`, tạo `ByteBuf` và chuyển về transport.
6. `ErrorHandler` ở phía sau nhận sự kiện lỗi được forward đến nó; nếu muốn ghi log ở nhiều điểm cần cấu hình vị trí handler rõ ràng.

Đặt `StringEncoder` **sau** `business` và tiếp tục gọi `ctx.writeAndFlush(String)` là lỗi dễ gặp: outbound event sẽ bỏ qua encoder đó.

## 12. EmbeddedChannel: kiểm thử cả hai hướng mà không mở socket

`EmbeddedChannel` chạy các handler trong bộ nhớ, cho phép đẩy inbound/outbound message và đọc kết quả để kiểm tra framing, codec, nghiệp vụ và ownership của `ByteBuf`. Có thể tái sử dụng `UppercaseHandler` từ `LineServer`:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import java.nio.charset.StandardCharsets;

public final class PipelineSmokeTest {
    public static void main(String[] args) {
        EmbeddedChannel ch = new EmbeddedChannel(
            new LineBasedFrameDecoder(4096),
            new StringDecoder(StandardCharsets.UTF_8),
            new StringEncoder(StandardCharsets.UTF_8),
            new LineServer.UppercaseHandler()
        );

        try {
            // Ownership của ByteBuf inbound chuyển sang pipeline khi writeInbound().
            ch.writeInbound(Unpooled.copiedBuffer(
                "hello world\n", StandardCharsets.UTF_8));

            ByteBuf out = ch.readOutbound();
            if (out == null) {
                throw new AssertionError("Thiếu phản hồi outbound");
            }
            try {
                String actual = out.toString(StandardCharsets.UTF_8);
                if (!"HELLO WORLD\n".equals(actual)) {
                    throw new AssertionError("Unexpected: " + actual);
                }
                System.out.println("Pipeline OK: " + actual.trim());
            } finally {
                out.release(); // Bên đọc outbound sở hữu ByteBuf này.
            }
        } finally {
            ch.finishAndReleaseAll(); // Thu hồi message còn tồn trong EmbeddedChannel.
        }
    }
}
~~~

Ví dụ không khẳng định `writeInbound(...)` phải trả `true`: handler nghiệp vụ đã **tiêu thụ** message inbound và đưa kết quả vào outbound queue, nên queue inbound có thể rỗng. Điều cần kiểm tra là `readOutbound()` trả về frame chính xác.

**Các test tiếp theo nên có:**

- Đẩy hai nửa của một dòng, ví dụ `"hel"` và `"lo\n"`, rồi kiểm tra chỉ sinh một phản hồi hoàn chỉnh.
- Đẩy hai dòng trong một buffer, kiểm tra có hai phản hồi.
- Đẩy frame vượt giới hạn `LineBasedFrameDecoder(4096)`, xác minh đường lỗi và đóng Channel.
- Dùng `ByteBuf` reference-counted làm input, kiểm tra không còn buffer chưa được release sau khi hoàn tất.
- Thêm `OutboundMetricsHandler` vào các vị trí khác nhau, so sánh sự khác nhau giữa `ctx.writeAndFlush` và `channel.writeAndFlush`.

`EmbeddedChannel` không chứng minh được behavior của TCP thật, TLS handshake hay backpressure của kernel send buffer. Các phần đó cần integration test trên transport thật.

## 13. Điều phối EventLoop, việc nặng và backpressure

### Không làm tắc EventLoop

Mặc định callback của handler thường chạy trên EventLoop của Channel. Nếu `channelRead(...)` làm JDBC blocking, gọi HTTP đồng bộ, chạy tính toán nặng, `Thread.sleep(...)` hoặc `future.sync()`, các Channel cùng EventLoop sẽ bị trì hoãn đọc/ghi. Netty không tự chuyển những công việc đó sang luồng khác.

Có thể đưa một handler chuyên làm tác vụ tốn thời gian sang `DefaultEventExecutorGroup`:

~~~java
// Đoạn cấu hình minh họa, executorGroup phải được quản lý vòng đời:
EventExecutorGroup executorGroup = new DefaultEventExecutorGroup(4);
pipeline.addLast(executorGroup, "heavyBusiness", new HeavyBusinessHandler());
~~~

Nhóm này giúp tách callback của `HeavyBusinessHandler` khỏi I/O EventLoop nhưng có **hàng đợi và giới hạn tài nguyên riêng**. Nếu chậm và message đến vô hạn, queue vẫn có thể phình ra; cần giới hạn đồng thời, timeout, đo độ trễ và dừng nhận theo backpressure. Khi ứng dụng dừng, phải `executorGroup.shutdownGracefully()`.

### Backpressure với ChannelHandlerContext

`Channel.isWritable()` phản ánh trạng thái write buffer theo cấu hình watermark và một số yếu tố pending khác. `channelWritabilityChanged(...)` là sự kiện inbound để ứng dụng giảm tốc độ sản xuất outbound:

~~~java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx) {
    if (!ctx.channel().isWritable()) {
        pauseUpstreamProducer(ctx.channel()); // API của ứng dụng.
    } else {
        resumeUpstreamProducer(ctx.channel()); // API của ứng dụng.
    }
    ctx.fireChannelWritabilityChanged();
}
~~~

Đây là đoạn minh họa trong handler, hai hàm điều khiển upstream do ứng dụng cài đặt. Nếu không có upstream riêng, có thể cân nhắc `ctx.channel().config().setAutoRead(false)` để tạm dừng nhận và bật lại khi đã thoát ngưỡng nghẽn; cần test theo loại transport và không quên khôi phục đọc. `isWritable()` **không phải** lời đảm bảo byte đã được truyền đến peer.

Với `ByteBuf`, luôn tôn trọng khả năng write bất đồng bộ: sau khi chuyển ownership sang `ctx.write(...)`, không được sử dụng lại hoặc giải phóng buffer tùy tiện. Với UDP, handler thường nhận `DatagramPacket` thay vì stream `ByteBuf`; việc định tuyến inbound/outbound vẫn theo pipeline nhưng xử lý địa chỉ người gửi, giới hạn datagram và release phải phù hợp với kiểu message.

## 14. Xử lý lỗi và truyền sự kiện có trách nhiệm

Một lỗi trong decoder, TLS handler hoặc business handler có thể phát sinh `exceptionCaught(...)` ở context phù hợp. Handler có thể giải quyết lỗi tại chỗ hoặc lan truyền:

~~~java
@Override
public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
    if (cause instanceof TooLongFrameException) {
        // Cân nhắc phản hồi lỗi giao thức nếu kết nối còn hợp lệ.
        ctx.close();
    } else {
        ctx.fireExceptionCaught(cause); // Handler lỗi phía sau quyết định.
    }
}
~~~

Không nên nuốt lỗi rồi tiếp tục xử lý như thể trạng thái giao thức vẫn hợp lệ. Đồng thời tránh ghi log đầy đủ payload, token xác thực hay nội dung TLS đã giải mã vì có thể lộ dữ liệu nhạy cảm.

Khi override callback từ adapter, phải tự quyết định sự kiện có cần chuyển tiếp hay không. Ví dụ `channelActive` xử lý khởi tạo nhưng **quên `ctx.fireChannelActive()`** có thể khiến handler phía sau không nhận event. Ngược lại, gọi `ctx.pipeline().fireChannelRead(msg)` từ bên trong `channelRead` có thể khởi động lại chuỗi từ head, làm cùng handler nhận lại message và tạo vòng lặp vô hạn. Dùng `ctx.fireChannelRead(msg)` để đi tiếp từ context hiện tại.

### Khi nào có thể chủ động dừng lan truyền?

- Handler xác thực nhận message chưa hợp lệ và **tiêu thụ** nó (đúng quy tắc release) trước khi tới business.
- Handler điều khiển protocol xử lý một user event chỉ dành cho nó.
- Handler nghiệp vụ nhận `String` đã được giải mã và tạo phản hồi, không cần đẩy message tiếp.
- Handler lỗi đóng kết nối theo chính sách, không lan truyền thêm lỗi đã được xử lý.

Dừng lan truyền có chủ đích là hợp lệ; dừng do quên forward thường gây mất event hoặc leak message.

## 15. Bảng chẩn đoán những lỗi thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Cách kiểm tra và sửa |
| --- | --- | --- |
| `UnsupportedMessageTypeException` hoặc không có dữ liệu ghi ra | `ctx.write(...)` bỏ qua encoder đặt sau business; message gửi ra chưa chuyển thành `ByteBuf`. | Kiểm tra thứ tự pipeline; đặt encoder phía trước handler gọi `ctx.write` hoặc chủ đích gửi từ `channel.write`. |
| Inbound không đến handler sau | Handler override `channelRead` nhưng không gọi `ctx.fireChannelRead(msg)`. | Bổ sung forwarding hoặc xử lý/giải phóng message một cách có chủ đích. |
| `IllegalReferenceCountException` | Release trùng, dùng `ByteBuf` sau auto-release, hoặc chuyển async mà quên `retain()`. | Kiểm tra `SimpleChannelInboundHandler`, reference count và quyền sở hữu buffer. |
| Cảnh báo `LEAK: ByteBuf.release() was not called` | Handler nhận và giữ `ByteBuf` mà không forward/release; task async bị bỏ dở. | Theo dõi pipeline, có `finally` hoặc hợp đồng cleanup rõ ràng. |
| Client bị đóng nhưng future vẫn chưa xong | Outbound handler nuốt `write` mà không forward, không fail promise. | Chuyển tiếp `ctx.write(msg,promise)` hoặc release message và hoàn tất promise thất bại. |
| Handler state của client A ảnh hưởng client B | Chia sẻ handler có mutable state không an toàn. | Tạo handler riêng từng Channel hoặc dùng `@Sharable` đúng chuẩn với state thread-safe. |
| CPU thấp nhưng tất cả kết nối phản hồi chậm | Handler chặn EventLoop khi chờ I/O ngoài hoặc long-running work. | Đo thời gian callback, offload blocking work, giới hạn queue và điều tiết đọc. |
| `channelActive` không tới business | Handler ở trước đã nuốt event. | Kiểm tra forwarding `ctx.fireChannelActive()` và vị trí handler. |
| Lỗi chỉ xuất hiện sau khi đổi thứ tự pipeline | Inbound/outbound đi qua tập handler khác; codec thiếu hoặc chạy sai hướng. | Vẽ thứ tự thực tế bằng `pipeline.names()` và kiểm tra từ điểm phát sự kiện. |
| Không nhận phản hồi dù inbound test thành công | `EmbeddedChannel` đọc sai queue hoặc chưa flush. | Kiểm tra `readOutbound()`, `writeAndFlush()` và handler encoder. |

## 16. Thực hành và câu hỏi tự đánh giá

**Tình huống A — hai vị trí encoder:** Pipeline có thứ tự `decoder → business → encoder`. Trong business gọi `ctx.writeAndFlush("ok\n")` và gặp lỗi gửi `String`. Hãy giải thích vì sao và sửa thứ tự thành `decoder → encoder → business`, rồi dùng `EmbeddedChannel` chứng minh outbound là `ByteBuf` chứa `ok\n`.

**Tình huống B — broadcast ByteBuf:** Một message inbound phải được gửi cho 3 Channel. Không thể tái sử dụng một `ByteBuf` có `refCnt=1` mà không có quy tắc sở hữu rõ ràng. Hãy chọn cách cấp phát/copy hoặc `retainedDuplicate()`/`retain()` phù hợp cho từng write, và kiểm tra mọi reference được giải phóng kể cả khi một Channel đóng trước.

**Tình huống C — handler xác thực có trạng thái:** Với mỗi kết nối, có cờ `authenticated`, thời hạn timeout và mã client. Thiết kế tạo handler mới cho từng Channel hoặc lưu state trên `Channel.attr`, đồng thời chỉ chuyển `channelRead` sang business khi xác thực thành công. Bản tin bị chặn phải được release nếu reference-counted.

**Tình huống D — báo writable:** Server nhận `channelWritabilityChanged` và `isWritable()==false`. Hãy mô tả cách tạm dừng producer hoặc tạm dừng đọc, giới hạn hàng đợi nghiệp vụ và cách bật lại sau khi write buffer giảm, tránh mất event do quên `ctx.fireChannelWritabilityChanged()`.

**Câu hỏi kiểm tra:**

1. **`ChannelHandler` khác `ChannelHandlerContext` ở điểm nào?** Handler là hành vi xử lý; context là một vị trí cụ thể của handler trong pipeline, mang Channel, executor và API truyền sự kiện.
2. **Vì sao `ctx.writeAndFlush(...)` có thể khác `ctx.channel().writeAndFlush(...)`?** Vì chúng bắt đầu outbound traversal ở vị trí khác nhau.
3. **Khi handler inbound forward `ByteBuf`, ai release?** Handler nhận và tiêu thụ cuối cùng, hoặc cơ chế codec/tail phù hợp; handler forward không được tự release thêm.
4. **Vì sao `SimpleChannelInboundHandler<ByteBuf>` thường cần `retain()` khi echo cùng message?** Vì nó auto-release inbound sau callback trong khi outbound còn cần giữ reference.
5. **`@Sharable` có tự làm handler thread-safe không?** Không; tác giả phải bảo đảm mutable state và tài nguyên chia sẻ an toàn.
6. **Có được gọi `ChannelFuture.sync()` trong `channelRead` không?** Không nên; có thể chặn hoặc làm lỗi EventLoop, hãy dùng listener/callback.
7. **`EmbeddedChannel` kiểm chứng điều gì?** Logic pipeline, codec, handler và ownership mà không mở socket; không thay thế integration test transport, TLS hoặc tải thật.

**Tiêu chí hoàn thành:** Bạn tự vẽ đúng hai hướng inbound/outbound, chỉ ra handler nào nhận một thao tác `ctx.writeAndFlush(...)`, xây dựng được pipeline có codec, chứng minh kết quả qua `EmbeddedChannel` và giải thích rõ ai chịu trách nhiệm release dữ liệu ở mỗi bước.

## 17. Tài liệu tham khảo

- [Netty — `ChannelHandler`](https://netty.io/4.2/api/io/netty/channel/ChannelHandler.html): hợp đồng handler, callback vòng đời và cách chia sẻ.
- [Netty — `ChannelHandlerContext`](https://netty.io/4.2/api/io/netty/channel/ChannelHandlerContext.html): phương thức truy cập context, lan truyền sự kiện và thao tác outbound.
- [Netty — `ChannelPipeline`](https://netty.io/4.2/api/io/netty/channel/ChannelPipeline.html): thứ tự inbound/outbound, `addLast`, `replace` và `remove`.
- [Netty — `ChannelInboundHandler`](https://netty.io/4.2/api/io/netty/channel/ChannelInboundHandler.html) và [`ChannelOutboundHandler`](https://netty.io/4.2/api/io/netty/channel/ChannelOutboundHandler.html): các loại event.
- [Netty — `SimpleChannelInboundHandler`](https://netty.io/4.2/api/io/netty/channel/SimpleChannelInboundHandler.html), [`ByteBuf`](https://netty.io/4.2/api/io/netty/buffer/ByteBuf.html): auto-release và reference counting.
- [Netty — `EmbeddedChannel`](https://netty.io/4.2/api/io/netty/channel/embedded/EmbeddedChannel.html): kiểm thử pipeline không cần kết nối mạng.
- [Netty User Guide for 4.x](https://netty.io/wiki/user-guide-for-4.x.html): ví dụ pipeline, handler và TCP server.

Hiểu `ChannelHandler` và `ChannelHandlerContext` là nền tảng để mở rộng Netty an toàn: codec đảm bảo ranh giới thông điệp, pipeline điều hướng xử lý, context xác định hướng lan truyền, EventLoop bảo đảm tiến độ I/O, còn ứng dụng chịu trách nhiệm về trạng thái, tài nguyên, TLS và backpressure.
